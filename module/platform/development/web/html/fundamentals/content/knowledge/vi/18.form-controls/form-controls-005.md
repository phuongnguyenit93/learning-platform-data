# Checkbox, radio và quy tắc nhóm lựa chọn

Một biểu mẫu đăng ký khóa học HTML có thể hỏi hai câu rất khác nhau: “Bạn muốn học theo hình thức nào?” và “Bạn muốn nhận những tài liệu bổ trợ nào?”. Câu đầu thường chỉ nhận **một** đáp án trong nhiều lựa chọn, còn câu thứ hai có thể nhận **nhiều** đáp án cùng lúc. Nếu chọn sai loại điều khiển hoặc đặt thuộc tính `name` không nhất quán, biểu mẫu có thể gửi thiếu dữ liệu, vô tình bỏ chọn một câu trả lời khác, hoặc khiến người dùng công nghệ hỗ trợ không hiểu các lựa chọn đang trả lời câu hỏi nào.

HTML giải quyết hai nhu cầu này bằng `<input type="radio">` và `<input type="checkbox">`. Chúng đều là điều khiển biểu mẫu có trạng thái được chọn, nhưng **quy tắc chọn, kiểm tra bắt buộc và dữ liệu gửi đi khác nhau**.

Bài học thuộc chương **Điều khiển biểu mẫu** của module **WEB_HTML**. Mục tiêu là viết biểu mẫu đúng ngữ nghĩa, dễ tiếp cận và vẫn dùng được khi CSS/JavaScript chậm hoặc gặp lỗi. Bạn sẽ học từ cấu trúc HTML cơ bản đến kiểm tra bằng DOM và `FormData`, qua các tình huống gần với biểu mẫu trong sản phẩm thực tế.

Sau bài học, bạn có thể:

- Chọn radio khi câu hỏi cần **một đáp án trong một nhóm** và checkbox khi các đáp án **độc lập hoặc chọn nhiều**.
- Hiểu vai trò của `type`, `name`, `value`, `checked`, `required` và `disabled`.
- Phân biệt **nhóm hành vi của radio** với **nhóm ngữ nghĩa** do `<fieldset>` và `<legend>` biểu diễn.
- Dùng `<label>` để đặt tên từng lựa chọn và hỗ trợ thao tác bằng chuột, cảm ứng, bàn phím.
- Đọc dữ liệu được gửi bằng `FormData.get()` và `FormData.getAll()`.
- Xử lý trạng thái mặc định, lỗi kiểm tra và cập nhật động mà không làm mất hành vi HTML gốc.

## 1. Checkbox và radio giải quyết hai câu hỏi khác nhau

| Tiêu chí | `type="radio"` | `type="checkbox"` |
| --- | --- | --- |
| Loại câu hỏi | Chọn **một** phương án trong các phương án loại trừ nhau. | Chọn **một, nhiều hoặc không chọn** mục nào, tùy yêu cầu. |
| Tương tác trong nhóm | Chọn một radio có thể bỏ chọn radio khác **cùng nhóm**. | Chọn/bỏ chọn từng checkbox **độc lập**. |
| Cách hình dung mặc định | Thường là vòng tròn. | Thường là ô vuông có dấu chọn. |
| Điều gì tạo nhóm hành vi? | Các radio cùng `name` và cùng phạm vi nhóm theo quy tắc HTML. | Không có cơ chế loại trừ dựa vào `name`; cùng tên có thể gửi nhiều giá trị. |
| Dữ liệu khi được chọn | Một cặp tên–giá trị cho radio được chọn trong nhóm. | Một cặp tên–giá trị cho **mỗi checkbox được chọn**. |
| Dữ liệu khi không chọn | Thường không có cặp tên–giá trị của nhóm. | Checkbox không được chọn không đóng góp cặp tên–giá trị. |
| `required` | Một radio bắt buộc trong nhóm làm nhóm cần có đáp án. | Áp dụng **riêng từng checkbox** được đánh dấu bắt buộc. |

Ví dụ về **radio**:

```html
<p>Chọn một hình thức học:</p>
<label>
  <input type="radio" name="hinh-thuc" value="online">
  Trực tuyến
</label>
<label>
  <input type="radio" name="hinh-thuc" value="offline">
  Trực tiếp
</label>
```

Ví dụ về **checkbox**:

```html
<p>Có thể chọn nhiều tài liệu:</p>
<label>
  <input type="checkbox" name="tai-lieu" value="slide">
  Slide
</label>
<label>
  <input type="checkbox" name="tai-lieu" value="bai-tap">
  Bài tập
</label>
```

Hai ví dụ cho thấy hình thức cơ bản, nhưng phần câu hỏi chung mới là `<p>`. Khi xuất bản biểu mẫu có nhiều điều khiển liên quan, nên dùng `<fieldset>` và `<legend>` để đặt tên nhóm đúng ngữ nghĩa, như các phần tiếp theo.

## 2. Cú pháp HTML cơ bản của mỗi điều khiển

Radio và checkbox đều là các biến thể của phần tử rỗng `<input>`; không có thẻ đóng `</input>` trong HTML.

```html
<input type="radio" name="ca-hoc" value="sang">
<input type="checkbox" name="tai-lieu" value="slide">
```

Bốn thuộc tính quan trọng lúc bắt đầu:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `type` | Xác định loại điều khiển và quy tắc tương tác. | `type="radio"`, `type="checkbox"` |
| `name` | Tên trường khi gửi biểu mẫu; với radio còn ảnh hưởng đến nhóm chọn một. | `name="ca-hoc"` |
| `value` | Giá trị gửi đi khi điều khiển được chọn. | `value="sang"` |
| `checked` | Thuộc tính Boolean quy định trạng thái được chọn mặc định. | `checked` |

Ví dụ có giá trị mặc định:

```html
<label>
  <input type="radio" name="ca-hoc" value="sang" checked>
  Buổi sáng
</label>
<label>
  <input type="radio" name="ca-hoc" value="toi">
  Buổi tối
</label>
```

Khi tài liệu khởi tạo theo markup này, “Buổi sáng” là lựa chọn mặc định. Người dùng vẫn có thể chuyển sang “Buổi tối”.

`checked` là thuộc tính **Boolean**. Sự có mặt của nó có ý nghĩa bật trạng thái mặc định; `checked="false"` **không** có nghĩa bỏ chọn:

```html
<!-- Sai kỳ vọng: vẫn mang thuộc tính checked -->
<input type="checkbox" name="nhan-tin" value="yes" checked="false">

<!-- Không chọn mặc định: bỏ hẳn checked -->
<input type="checkbox" name="nhan-tin" value="yes">
```

Đừng nhầm giá trị `value` với trạng thái `checked`: một checkbox có `value="yes"` vẫn có thể **chưa được chọn** và vì thế không được gửi.

## 3. Một biểu mẫu HTML hoàn chỉnh

Ví dụ biểu mẫu đăng ký có một nhóm chọn duy nhất và một nhóm có thể chọn nhiều:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký học HTML</title>
</head>
<body>
  <main>
    <h1>Đăng ký lớp HTML cơ bản</h1>
    <p>Chọn hình thức học và các tài liệu muốn nhận.</p>

    <form action="/dang-ky" method="post">
      <fieldset>
        <legend>Hình thức học (chọn một, bắt buộc)</legend>

        <div>
          <input id="hoc-online" type="radio"
                 name="hinh-thuc" value="online" required>
          <label for="hoc-online">Trực tuyến</label>
        </div>

        <div>
          <input id="hoc-offline" type="radio"
                 name="hinh-thuc" value="offline" required>
          <label for="hoc-offline">Trực tiếp</label>
        </div>
      </fieldset>

      <fieldset>
        <legend>Tài liệu bổ trợ (có thể chọn nhiều)</legend>

        <div>
          <input id="nhan-slide" type="checkbox"
                 name="tai-lieu" value="slide">
          <label for="nhan-slide">Slide bài giảng</label>
        </div>

        <div>
          <input id="nhan-bai-tap" type="checkbox"
                 name="tai-lieu" value="bai-tap">
          <label for="nhan-bai-tap">Bài tập thực hành</label>
        </div>
      </fieldset>

      <button type="submit">Gửi đăng ký</button>
    </form>
  </main>
</body>
</html>
```

Mã này đã có:

1. `<form>` với địa chỉ tiếp nhận minh họa `/dang-ky` và phương thức `post`.
2. Hai nhóm `<fieldset>` có `<legend>` nêu rõ câu hỏi và cách chọn.
3. Một cặp `<input>`–`<label>` cho mỗi lựa chọn; ID không bị trùng.
4. Hai radio dùng cùng `name="hinh-thuc"` và khác `value`.
5. Hai checkbox cùng `name="tai-lieu"` để có thể gửi nhiều giá trị.
6. Nút `<button type="submit">` thực hiện gửi biểu mẫu bằng cơ chế trình duyệt.

Ví dụ giả định máy chủ có endpoint `/dang-ky`. **HTML đúng cú pháp không tự tạo máy chủ** để xử lý dữ liệu đã gửi; cần kiểm thử endpoint khi triển khai.

## 4. Quy tắc nhóm radio: cùng `name`, cùng form owner và phạm vi phù hợp

Đối với radio, thuộc tính `name` không chỉ tạo tên trường dữ liệu. Nó còn tham gia xác định **nhóm các lựa chọn loại trừ nhau**.

Các radio thuộc cùng nhóm khi đáp ứng quy tắc nhóm của HTML, bao gồm:

- Cùng `type="radio"`.
- Có cùng giá trị `name` **không rỗng**.
- Thuộc cùng **form owner**: cùng biểu mẫu liên kết đến, hoặc cùng trạng thái không có form owner.
- Nằm trong cùng phạm vi cây DOM liên quan theo quy tắc của HTML.

Trong trường hợp thông thường là các input cùng bên trong một `<form>` và cùng `name`, việc chọn một radio làm radio đã chọn trước trong nhóm bị bỏ chọn.

```html
<form action="/dang-ky" method="post">
  <label>
    <input type="radio" name="ca-hoc" value="sang">
    Sáng
  </label>
  <label>
    <input type="radio" name="ca-hoc" value="chieu">
    Chiều
  </label>
  <label>
    <input type="radio" name="ca-hoc" value="toi">
    Tối
  </label>
</form>
```

Người dùng chỉ chọn một trong ba ca tại cùng thời điểm.

### Hai `<fieldset>` không tự tạo hai nhóm radio độc lập

Đây là lỗi dễ gặp:

```html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Hình thức học</legend>
    <label>
      <input type="radio" name="lua-chon" value="online">
      Trực tuyến
    </label>
    <label>
      <input type="radio" name="lua-chon" value="offline">
      Trực tiếp
    </label>
  </fieldset>

  <fieldset>
    <legend>Ca học</legend>
    <label>
      <input type="radio" name="lua-chon" value="sang">
      Sáng
    </label>
    <label>
      <input type="radio" name="lua-chon" value="toi">
      Tối
    </label>
  </fieldset>
</form>
```

Vì cả bốn radio có cùng `name="lua-chon"` trong cùng biểu mẫu, chúng có thể **loại trừ nhau** dù được bọc bởi hai fieldset. Người dùng chọn “Sáng” có thể làm mất lựa chọn “Trực tuyến”.

Cách sửa là dùng tên khác nhau:

```html
<!-- Radio thuộc câu hỏi thứ nhất -->
<input type="radio" name="hinh-thuc" value="online">
<input type="radio" name="hinh-thuc" value="offline">

<!-- Radio thuộc câu hỏi thứ hai -->
<input type="radio" name="ca-hoc" value="sang">
<input type="radio" name="ca-hoc" value="toi">
```

**`<fieldset>` mô tả nhóm về mặt ngữ nghĩa; `name` và quy tắc nhóm radio quyết định cơ chế chọn một.** Hai vai trò này bổ sung cho nhau, không thay thế nhau.

### Radio không có `name` sẽ ra sao?

Đừng bỏ `name` với kỳ vọng trình duyệt sẽ tự nhóm các radio ở gần nhau. Không có tên nhóm không rỗng, các radio không hình thành nhóm chọn một chỉ nhờ nằm cạnh nhau; chúng cũng không đóng góp cặp tên–giá trị hữu ích khi gửi biểu mẫu.

Với biểu mẫu thu thập dữ liệu, hãy khai báo `name` rõ ràng cho từng nhóm radio.

## 5. Cùng `name` nhưng ở hai biểu mẫu khác nhau

Quy tắc nhóm radio còn phụ thuộc **form owner**. Hai biểu mẫu độc lập có thể dùng cùng tên trường mà không buộc các radio ở biểu mẫu này loại trừ radio ở biểu mẫu kia:

```html
<form id="dang-ky-a" action="/dang-ky-a" method="post">
  <fieldset>
    <legend>Ca học của người A</legend>
    <label><input type="radio" name="ca-hoc" value="sang"> Sáng</label>
    <label><input type="radio" name="ca-hoc" value="toi"> Tối</label>
  </fieldset>
  <button type="submit">Gửi A</button>
</form>

<form id="dang-ky-b" action="/dang-ky-b" method="post">
  <fieldset>
    <legend>Ca học của người B</legend>
    <label><input type="radio" name="ca-hoc" value="sang"> Sáng</label>
    <label><input type="radio" name="ca-hoc" value="toi"> Tối</label>
  </fieldset>
  <button type="submit">Gửi B</button>
</form>
```

Mỗi form có nhóm radio `ca-hoc` của riêng mình.

Điều khiển cũng có thể được liên kết với một form thông qua thuộc tính `form` ngay cả khi nó nằm bên ngoài phần tử `<form>` trong DOM:

```html
<form id="form-dang-ky" action="/dang-ky" method="post">
  <button type="submit">Gửi đăng ký</button>
</form>

<fieldset>
  <legend>Ca học</legend>
  <label>
    <input type="radio" form="form-dang-ky"
           name="ca-hoc" value="sang">
    Sáng
  </label>
  <label>
    <input type="radio" form="form-dang-ky"
           name="ca-hoc" value="toi">
    Tối
  </label>
</fieldset>
```

Hai input ngoài form vẫn được gắn với biểu mẫu `form-dang-ky` nhờ `form="form-dang-ky"`, và sẽ được xét khi gửi form này.

Trong hầu hết trường hợp học tập, **đặt các điều khiển bên trong `<form>` trực tiếp sẽ dễ đọc và bảo trì hơn**. Ví dụ ngoài form chỉ giúp bạn hiểu rằng cấu trúc bao bọc bằng mắt chưa đủ để xác định form owner.

## 6. Checkbox: độc lập về lựa chọn, có thể chung tên dữ liệu

Khác với radio, **checkbox không loại trừ nhau** khi có cùng `name`.

```html
<fieldset>
  <legend>Chọn các tài liệu muốn nhận</legend>

  <label>
    <input type="checkbox" name="tai-lieu" value="slide">
    Slide bài giảng
  </label>

  <label>
    <input type="checkbox" name="tai-lieu" value="bai-tap">
    Bài tập
  </label>

  <label>
    <input type="checkbox" name="tai-lieu" value="video">
    Video hướng dẫn
  </label>
</fieldset>
```

Người dùng có thể chọn cả ba, chỉ một hoặc không chọn mục nào.

Nếu chọn Slide và Video, dữ liệu biểu mẫu sẽ chứa **hai cặp cùng tên**:

```text
tai-lieu=slide
tai-lieu=video
```

Việc có cùng tên `tai-lieu` là lựa chọn hợp lý khi phía máy chủ muốn nhận **nhiều giá trị của một trường**. Một số framework sử dụng tên `tai-lieu[]` để biểu diễn mảng; đây là **quy ước của framework/backend**, không phải yêu cầu của phần tử checkbox trong HTML.

### Checkbox có tên khác nhau cho các cài đặt độc lập

Hai lựa chọn “Nhận email” và “Nhận SMS” có thể là hai trường Boolean độc lập:

```html
<fieldset>
  <legend>Phương thức nhận thông báo</legend>

  <label>
    <input type="checkbox" name="nhan-email" value="yes">
    Nhận thông báo qua email
  </label>

  <label>
    <input type="checkbox" name="nhan-sms" value="yes">
    Nhận thông báo qua SMS
  </label>
</fieldset>
```

Nếu người dùng chỉ chọn Email, dữ liệu có `nhan-email=yes` mà không có `nhan-sms`. Backend cần hiểu việc **thiếu trường** theo hợp đồng dữ liệu của ứng dụng, thay vì giả định lúc nào cũng có `nhan-sms=false`.

### Một checkbox đơn lẻ có cần fieldset không?

Không phải lúc nào cũng cần. Chẳng hạn:

```html
<label>
  <input type="checkbox" name="nhan-cap-nhat" value="yes">
  Nhận email cập nhật bài học
</label>
```

Đây là một điều khiển độc lập với nhãn tự giải thích đầy đủ. Thêm `<fieldset>` chỉ để bọc đúng một checkbox có thể tạo cấu trúc dư thừa. Hãy dùng fieldset khi có **câu hỏi chung cần nhóm nhiều điều khiển** hoặc một mối quan hệ thực sự cần diễn đạt.

## 7. `value`: nhãn hiển thị không phải giá trị gửi đi

Một input có thể hiển thị nhãn tiếng Việt nhưng gửi mã dữ liệu ngắn, ổn định:

```html
<label>
  <input type="radio" name="ca-hoc" value="toi">
  Buổi tối (18:00–20:00)
</label>
```

Trong trường hợp được chọn:

- Tên trường: `ca-hoc`.
- Giá trị gửi: `toi`.
- Nhãn giúp người dùng hiểu: “Buổi tối (18:00–20:00)”.

Một lựa chọn không có `value`:

```html
<label>
  <input type="checkbox" name="nhan-tin">
  Nhận tin mới
</label>
```

Khi được chọn, mặc định thường được gửi dưới dạng `nhan-tin=on`. Điều đó hợp lệ, nhưng nếu một ứng dụng cần giá trị `yes` hoặc `true` cụ thể, hãy **khai báo `value`**.

Nếu ba checkbox cùng tên `tai-lieu` đều thiếu `value`, các giá trị được chọn có thể cùng là `on`, khiến máy chủ không phân biệt được chúng tương ứng Slide, Bài tập hay Video. Vì thế, **luôn đặt giá trị riêng khi mỗi phương án mang ý nghĩa khác nhau**.

`value` không xác nhận người dùng đã chọn; muốn đọc trạng thái hiện tại, dùng thuộc tính DOM `checked` hoặc dữ liệu FormData thực tế.

## 8. `checked`, trạng thái hiện tại và trạng thái mặc định

Có hai thứ cần phân biệt:

- **Thuộc tính HTML `checked`** chỉ trạng thái được chọn **mặc định** khi điều khiển được khởi tạo hoặc khôi phục theo cơ chế biểu mẫu.
- **Thuộc tính DOM `input.checked`** cho biết trạng thái được chọn **hiện tại**, sau khi người dùng tương tác hoặc JavaScript thay đổi.
- **Thuộc tính DOM `input.defaultChecked`** phản ánh trạng thái mặc định tương ứng với thuộc tính HTML `checked`.

Ví dụ:

```html
<label>
  <input id="nhan-tai-lieu" type="checkbox"
         name="nhan-tai-lieu" value="yes" checked>
  Nhận tài liệu sau khóa học
</label>
```

Trong Console trước khi người dùng thao tác:

```javascript
const checkbox = document.querySelector("#nhan-tai-lieu");

checkbox.hasAttribute("checked");
// true

checkbox.defaultChecked;
// true

checkbox.checked;
// true
```

Nếu người dùng bỏ chọn, hoặc JavaScript thay đổi:

```javascript
checkbox.checked = false;

checkbox.checked;
// false

checkbox.defaultChecked;
// true

checkbox.hasAttribute("checked");
// true
```

Việc `checked` hiện tại thay đổi không nhất thiết cập nhật thuộc tính HTML `checked` ban đầu. Đó là lý do không nên dùng `getAttribute("checked")` để quyết định người dùng **đang** chọn gì.

Trình duyệt cũng có thể khôi phục trạng thái biểu mẫu trong một số thao tác điều hướng hoặc tải lại tùy môi trường. Đừng xem mặc định trong mã nguồn là giá trị chắc chắn tại mọi thời điểm.

### Cẩn thận với lựa chọn mặc định trong các câu hỏi quan trọng

Đối với một câu hỏi tiện ích như “Chọn ca học thường dùng”, mặc định có thể hợp lý. Nhưng với câu hỏi chấp thuận nhận quảng cáo hoặc chia sẻ dữ liệu, không nên chọn sẵn một checkbox thay người dùng chỉ để dễ gửi hơn. Hãy để quyết định phản ánh hành động thực của họ, đồng thời kiểm tra quy định sản phẩm/pháp luật áp dụng khi cần.

## 9. `<label>`: tên và vùng tương tác cho từng lựa chọn

Một nhóm radio dù có `<legend>` vẫn cần `<label>` cho **từng** điều khiển. Có hai cách viết thông dụng.

**Cách liên kết bằng `for` và `id`:**

```html
<input id="khoa-co-ban" type="radio"
       name="cap-do" value="co-ban">
<label for="khoa-co-ban">Cơ bản</label>
```

**Cách bọc trực tiếp input:**

```html
<label>
  <input type="radio" name="cap-do" value="nang-cao">
  Nâng cao
</label>
```

Khi nhấp phần chữ nhãn, trình duyệt thường kích hoạt điều khiển tương ứng. Cả hai cách giúp mở rộng vùng tương tác so với chỉ nhấp một ô hoặc vòng tròn nhỏ.

Không được dùng cùng một `id` cho nhiều input trong một tài liệu:

```html
<!-- Không đúng: trùng id -->
<input id="tuy-chon" type="checkbox" name="slide" value="yes">
<input id="tuy-chon" type="checkbox" name="video" value="yes">
```

Với cách liên kết tường minh, `for` phải trỏ tới **một `id` hợp lệ, duy nhất** của điều khiển cần gắn nhãn.

Tên trong label phải nói rõ lựa chọn như “Trực tuyến”, “Bài tập”, không chỉ “Có” hoặc “Không” khi đứng riêng thiếu ngữ cảnh.

## 10. `<fieldset>` và `<legend>`: ngữ nghĩa nhóm, không phải quy tắc loại trừ

Hai phần tử này giúp một câu hỏi có nhiều lựa chọn được hiểu như **một nhóm có tên**:

```html
<fieldset>
  <legend>Chọn một ca học (bắt buộc)</legend>

  <label>
    <input type="radio" name="ca-hoc" value="sang" required>
    Sáng
  </label>

  <label>
    <input type="radio" name="ca-hoc" value="toi" required>
    Tối
  </label>
</fieldset>
```

`<legend>` nên nằm ở đầu `<fieldset>` để trình duyệt và công nghệ hỗ trợ có thể nhận biết tên nhóm. Nó bổ sung ngữ cảnh cho các lựa chọn khi người dùng di chuyển bằng bàn phím/trình đọc màn hình.

So sánh vai trò:

| Yếu tố | Quyết định điều gì? |
| --- | --- |
| `<fieldset>` | Các điều khiển có quan hệ được nhóm về cấu trúc/ý nghĩa. |
| `<legend>` | Tên hoặc câu hỏi của nhóm. |
| `<label>` | Tên của **một** radio hoặc checkbox. |
| `name` trên radio | Phạm vi **loại trừ nhau** theo quy tắc nhóm radio và là tên dữ liệu gửi. |
| `name` trên checkbox | Tên dữ liệu; các checkbox vẫn chọn độc lập. |

Không thay toàn bộ fieldset bằng `<div>` chỉ để tạo đường viền. `<div>` không tự mô tả nhóm lựa chọn; CSS cũng không thay thế được ý nghĩa của legend.

Mặt khác, không phải mọi điều khiển trên một trang đều cần nằm trong fieldset. Hãy nhóm những lựa chọn trả lời **cùng một câu hỏi** hoặc thật sự có quan hệ.

## 11. `required`: radio bắt buộc theo nhóm, checkbox bắt buộc từng cái

### Với radio: ít nhất một trong nhóm phải được chọn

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

  <button type="submit">Tiếp tục</button>
</form>
```

Khi một nhóm radio có điều khiển thuộc diện `required`, việc gửi sẽ không hợp lệ nếu **không có radio nào trong nhóm được chọn**. Vì vậy, cùng nhóm chỉ cần có điều khiển bắt buộc là có tác dụng ở cấp nhóm; đánh dấu `required` trên tất cả radio trong nhóm giúp chủ đích dễ nhìn hơn khi đọc mã.

Trình duyệt thường hiển thị thông báo kiểm tra nếu người dùng gửi mà chưa chọn, theo ngôn ngữ và giao diện trình duyệt.

### Với checkbox: `required` áp dụng riêng từng ô

```html
<label>
  <input type="checkbox" name="xac-nhan" value="yes" required>
  Tôi xác nhận đã đọc hướng dẫn đăng ký
</label>
```

Điều khiển này cần được chọn trước khi biểu mẫu vượt qua kiểm tra tích hợp. Nhưng nếu bạn có ba checkbox “Slide”, “Bài tập”, “Video” và đặt `required` trên **cả ba**, trình duyệt yêu cầu **chọn đủ ba**, không phải “chọn ít nhất một”.

| Yêu cầu nghiệp vụ | Có thể làm bằng `required` đơn thuần? |
| --- | --- |
| Chọn một hình thức học trong nhóm radio | Có. |
| Một checkbox xác nhận cụ thể phải được chọn | Có. |
| Trong ba checkbox, chọn ít nhất một | Không có ràng buộc nhóm tương đương trực tiếp bằng `required`. |
| Trong năm checkbox, chọn đúng hai | Cần kiểm tra nghiệp vụ bổ sung. |

Với yêu cầu “chọn ít nhất một checkbox”, có thể kiểm tra bằng JavaScript để thông báo sớm, nhưng **phía máy chủ vẫn phải xác thực**. Không nên tạo ra luật kiểm tra phức tạp rồi chỉ dựa vào JavaScript của trình duyệt để bảo vệ hệ thống.

### `required` không áp dụng thay cho toàn fieldset

```html
<!-- Sai kỳ vọng: required trên fieldset không bắt tất cả input chọn -->
<fieldset required>
  <legend>Tài liệu</legend>
  <label><input type="checkbox" name="slide"> Slide</label>
</fieldset>
```

Đặt ràng buộc đúng trên những điều khiển hỗ trợ; fieldset chủ yếu cung cấp ngữ nghĩa nhóm và có một số hành vi khác như `disabled`.

## 12. `disabled` và sự khác biệt với không được chọn

`disabled` là thuộc tính Boolean làm điều khiển không thể tương tác theo cách thông thường, đồng thời loại nó khỏi dữ liệu gửi và kiểm tra ràng buộc.

```html
<fieldset>
  <legend>Ca học</legend>

  <label>
    <input type="radio" name="ca-hoc"
           value="sang" checked>
    Buổi sáng
  </label>

  <label>
    <input type="radio" name="ca-hoc"
           value="toi" disabled>
    Buổi tối (đã hết chỗ)
  </label>
</fieldset>
```

Điều khiển “Buổi tối” bị vô hiệu hóa; người dùng không thể chọn nó theo cách thông thường. Nhãn giải thích “đã hết chỗ” giúp người dùng hiểu nguyên nhân, không chỉ nhìn màu xám.

Phân biệt:

| Trạng thái | Có thể tương tác? | Có được gửi nếu có tên? |
| --- | --- | --- |
| Checkbox/radio **được chọn**, không disabled | Có | Thường có một cặp tên–giá trị. |
| Checkbox/radio **không được chọn**, không disabled | Có | Không có cặp tên–giá trị. |
| Checkbox/radio **disabled**, dù có `checked` | Không theo cơ chế bình thường | Không tham gia dữ liệu gửi. |

Nếu đặt `disabled` trên cả `<fieldset>`, các điều khiển biểu mẫu bên trong thường bị vô hiệu hóa theo quy tắc của HTML. Có **ngoại lệ đối với các điều khiển trong `<legend>` đầu tiên** của fieldset; đừng giả định mọi hậu duệ đều luôn bị tắt.

Ví dụ:

```html
<fieldset disabled>
  <legend>Gói nâng cao (chưa khả dụng)</legend>
  <label>
    <input type="checkbox" name="goi" value="nang-cao">
    Chọn gói nâng cao
  </label>
</fieldset>
```

Checkbox bên trong fieldset bị vô hiệu hóa và sẽ không được gửi như lựa chọn đã chọn. Nếu ứng dụng cần lưu một trạng thái không thể chỉnh sửa, hãy xác định hợp đồng dữ liệu phía máy chủ; **không dựa vào giá trị disabled như dữ liệu sẽ được gửi**.

Thuộc tính `readonly` không phải cách thay thế cho radio/checkbox: các điều khiển này **không hỗ trợ readonly** như một số input văn bản.

## 13. Dữ liệu submit: điều khiển nào có mặt trong `FormData`?

Một phần quan trọng của HTML forms là **chỉ những điều khiển thỏa điều kiện tham gia gửi** mới tạo cặp tên–giá trị. Với radio/checkbox, điều kiện then chốt là điều khiển **được chọn**, có `name` phù hợp, gắn với form và không bị disabled.

Ví dụ:

```html
<form id="dang-ky" action="/dang-ky" method="post">
  <fieldset>
    <legend>Hình thức học</legend>
    <label>
      <input type="radio" name="hinh-thuc"
             value="online" checked>
      Trực tuyến
    </label>
    <label>
      <input type="radio" name="hinh-thuc"
             value="offline">
      Trực tiếp
    </label>
  </fieldset>

  <fieldset>
    <legend>Tài liệu bổ trợ</legend>
    <label>
      <input type="checkbox" name="tai-lieu"
             value="slide" checked>
      Slide
    </label>
    <label>
      <input type="checkbox" name="tai-lieu"
             value="bai-tap" checked>
      Bài tập
    </label>
    <label>
      <input type="checkbox" name="tai-lieu"
             value="video">
      Video
    </label>
  </fieldset>

  <button type="submit">Đăng ký</button>
</form>
```

`FormData` đọc dữ liệu hiện tại từ form:

```javascript
const form = document.querySelector("#dang-ky");
const data = new FormData(form);

data.get("hinh-thuc");
// "online"

data.get("tai-lieu");
// "slide" (giá trị đầu tiên của tên tai-lieu)

data.getAll("tai-lieu");
// ["slide", "bai-tap"]

data.has("tai-lieu");
// true
```

Nếu người dùng bỏ chọn tất cả checkbox `tai-lieu`:

```javascript
const data = new FormData(form);

data.getAll("tai-lieu");
// []

data.has("tai-lieu");
// false
```

Nếu không có radio nào được chọn, `data.get("hinh-thuc")` trả về `null`. Khi gửi biểu mẫu bằng cơ chế HTML thông thường, dữ liệu của radio/checkbox được chọn được mã hóa theo phương thức và `enctype` của form.

### Vì sao `getAll()` quan trọng với checkbox?

Các checkbox cùng `name` có thể tạo **nhiều cặp tên–giá trị**. `get("tai-lieu")` chỉ trả về giá trị đầu tiên; nó không cho biết tất cả lựa chọn của người dùng. Dùng `getAll("tai-lieu")` khi API của ứng dụng chấp nhận nhiều giá trị.

Thứ tự các giá trị trong FormData thường theo thứ tự điều khiển được thu thập từ biểu mẫu. Không nên dựa vào thứ tự này để biểu diễn **mức ưu tiên** nếu câu hỏi không nêu yêu cầu sắp xếp; checkbox chỉ cho biết mục được chọn.

### Không nhầm thiếu dữ liệu với câu trả lời “Không”

Nếu một checkbox không được chọn, tên của nó thường **không xuất hiện** trong dữ liệu gửi. Backend có thể ánh xạ “thiếu khóa nhan-tin” thành false theo hợp đồng dữ liệu, nhưng đây là **quy tắc của ứng dụng**, không phải trình duyệt tự gửi `false`.

Điều này đặc biệt quan trọng khi biểu mẫu có dữ liệu đang được sửa: thiếu một trường có thể mang nghĩa “không chọn” hoặc “không thay đổi”, tùy API. Hãy thống nhất cách giải thích ở máy chủ.

## 14. Trạng thái `indeterminate`: checkbox ba trạng thái về giao diện

Checkbox có thuộc tính DOM `indeterminate` để hiển thị trạng thái **không xác định/một phần được chọn**, ví dụ một ô “Chọn tất cả” khi mới chỉ có hai trong ba mục được chọn.

`indeterminate` khác với `checked`:

- `checked` là trạng thái Boolean xác định checkbox được chọn hay không.
- `indeterminate` là **trạng thái hiển thị đặc biệt**, được đặt bằng JavaScript và không được khai báo bằng một thuộc tính HTML tương đương.
- Trạng thái `indeterminate` **không tự tạo giá trị gửi thứ ba**. Dữ liệu submit vẫn phụ thuộc `checked` và các quy tắc gửi form.

Ví dụ:

```html
<label>
  <input id="chon-tat-ca" type="checkbox">
  Chọn tất cả tài liệu
</label>
```

```javascript
const selectAll = document.querySelector("#chon-tat-ca");

selectAll.checked = false;
selectAll.indeterminate = true;
// Giao diện có thể hiển thị dấu gạch ngang hoặc trạng thái pha trộn.
```

Đây là ví dụ **chỉ biểu diễn trạng thái**, chưa cài đặt chức năng chọn tất cả. Nếu xây dựng chức năng thật, cần cập nhật trạng thái của checkbox con, trạng thái của checkbox tổng và thông báo phù hợp cho người dùng công nghệ hỗ trợ.

Không viết `indeterminate` trong HTML và kỳ vọng trình duyệt tự kích hoạt:

```html
<!-- Không có thuộc tính indeterminate HTML chuẩn mang ý nghĩa này -->
<input type="checkbox" indeterminate>
```

Tránh dùng trạng thái pha trộn cho các câu hỏi cần người dùng chọn **Có/Không rõ ràng**, vì nó có thể làm người dùng hiểu sai rằng đã có một câu trả lời thứ ba được ghi lại.

## 15. Sự kiện `change` và cập nhật lựa chọn bằng JavaScript

Với điều khiển gốc, trình duyệt đã xử lý việc chọn/bỏ chọn. JavaScript chỉ nên bổ sung chức năng như cập nhật tóm tắt hoặc hiển thị phần thông tin liên quan.

Ví dụ:

```html
<fieldset id="nhom-tai-lieu">
  <legend>Tài liệu bổ trợ</legend>
  <label><input type="checkbox" name="tai-lieu" value="slide"> Slide</label>
  <label><input type="checkbox" name="tai-lieu" value="video"> Video</label>
  <label><input type="checkbox" name="tai-lieu" value="bai-tap"> Bài tập</label>
</fieldset>

<p id="tom-tat-lua-chon" role="status">
  Bạn chưa chọn tài liệu nào.
</p>

<script>
  const group = document.querySelector("#nhom-tai-lieu");
  const summary = document.querySelector("#tom-tat-lua-chon");

  function updateSummary() {
    const checkedItems = group.querySelectorAll(
      'input[type="checkbox"]:checked'
    );
    const count = checkedItems.length;
    summary.textContent = count === 0
      ? "Bạn chưa chọn tài liệu nào."
      : "Bạn đã chọn " + count + " loại tài liệu.";
  }

  group.addEventListener("change", updateSummary);
  updateSummary();
</script>
```

Ở đây:

- `:checked` là pseudo-class CSS/selector dùng để chọn radio/checkbox **đang được chọn**.
- Sự kiện `change` xảy ra khi người dùng thay đổi giá trị lựa chọn theo cơ chế tương tác thông thường.
- `textContent` dùng để cập nhật văn bản, không đưa dữ liệu không đáng tin qua `innerHTML`.
- Nếu script không chạy, các checkbox và label **vẫn chọn được**; phần tóm tắt tĩnh có thể không cập nhật nhưng chức năng biểu mẫu cơ bản không bị mất.

### Khi script đặt `checked`

JavaScript có thể thay đổi trạng thái:

```javascript
const radio = document.querySelector(
  'input[name="hinh-thuc"][value="online"]'
);

radio.checked = true;
```

Khi radio có nhóm hợp lệ, việc chọn nó sẽ làm radio khác trong nhóm không còn được chọn theo quy tắc của trình duyệt. Tuy nhiên, việc đổi `checked` **bằng mã** không tự bảo đảm phát sinh sự kiện `change` như khi người dùng thao tác. Nếu một ứng dụng cần đồng bộ phần tóm tắt, hãy chủ động gọi hàm cập nhật trạng thái phù hợp.

Đừng tự thay radio/checkbox bằng `<div>` có click handler nếu không có nhu cầu thực sự; việc đó buộc bạn phải tự xây lại vai trò ngữ nghĩa, bàn phím, focus, thông báo trạng thái và quy tắc biểu mẫu.

## 16. Khả năng tiếp cận và thao tác bàn phím

Radio và checkbox là điều khiển HTML chuẩn, được trình duyệt cung cấp hành vi cơ bản:

- **Tab** thường đưa focus đến điều khiển hoặc nhóm điều khiển theo thứ tự điều hướng.
- **Space** thường dùng để chọn/bỏ chọn checkbox, hoặc chọn radio đang được focus.
- **Các phím mũi tên** thường cho phép di chuyển giữa radio trong cùng nhóm; cách cụ thể phụ thuộc trình duyệt/hệ điều hành.
- Khi nhóm radio đã có lựa chọn, các radio còn lại không nhất thiết mỗi cái đều là một điểm Tab riêng trong mọi môi trường.
- `<label>` giúp người dùng nhấp vào văn bản thay vì vùng điều khiển nhỏ.

Ví dụ nhóm đủ ngữ nghĩa:

```html
<fieldset>
  <legend>Chọn cấp độ HTML (chọn một)</legend>

  <label>
    <input type="radio" name="cap-do" value="co-ban">
    Cơ bản
  </label>

  <label>
    <input type="radio" name="cap-do" value="trung-cap">
    Trung cấp
  </label>
</fieldset>
```

Khi người dùng công nghệ hỗ trợ di chuyển đến một radio, họ cần hiểu **đang trả lời câu hỏi nào** và **đáp án hiện tại là gì**. Một số trình đọc màn hình có thể thông báo legend và trạng thái theo cách khác nhau; phải kiểm tra trên môi trường người học thực sự dùng.

Nguyên tắc:

1. Giữ `<fieldset>`/`<legend>` cho nhóm có câu hỏi chung.
2. Dùng `<label>` riêng cho từng radio/checkbox; tránh nhãn mơ hồ như “Có” khi tách khỏi câu hỏi.
3. Không phụ thuộc **màu sắc** là dấu hiệu duy nhất của trạng thái.
4. Giữ focus outline hoặc dấu hiệu focus có độ tương phản đủ tốt.
5. Không chèn các nhóm điều khiển vào thứ tự DOM khác với thứ tự được hiển thị và đọc.
6. Giải thích trạng thái disabled, điều kiện bắt buộc và lỗi bằng chữ dễ hiểu.
7. Không lạm dụng ARIA để thay HTML gốc khi HTML chuẩn đã diễn đạt được ý nghĩa.

### Đánh dấu nhóm bắt buộc và lỗi rõ ràng

Viết `required` giúp trình duyệt kiểm tra nhưng người dùng còn cần biết **từ trước** rằng phải chọn. Hãy ghi trong legend “(bắt buộc)” và cung cấp thông báo lỗi có nội dung cụ thể khi gửi không hợp lệ. Nếu dùng hệ thống lỗi riêng, đặt thông báo gần nhóm và liên kết với nhóm/điều khiển bằng ARIA khi phù hợp, sau đó kiểm thử kết quả thông báo.

Tránh ẩn toàn bộ nhóm lỗi bằng CSS không phù hợp khiến người dùng không thể nhận biết lý do gửi thất bại.

## 17. Giao diện, CSS và tính ổn định khi tải chậm

CSS có thể cải thiện khoảng cách hoặc màu nhấn cho các điều khiển gốc, nhưng không nên phá vỡ hành vi HTML.

```html
<fieldset class="nhom-lua-chon">
  <legend>Cách học mong muốn</legend>

  <label>
    <input type="radio" name="cach-hoc" value="doc">
    Đọc tài liệu
  </label>

  <label>
    <input type="radio" name="cach-hoc" value="xem">
    Xem video
  </label>
</fieldset>
```

```css
.nhom-lua-chon {
  border: 1px solid #777;
  border-radius: 0.5rem;
  padding: 1rem;
  margin-block: 1rem;
}

.nhom-lua-chon legend {
  font-weight: 700;
}

.nhom-lua-chon label {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-block: 0.5rem;
}

.nhom-lua-chon input {
  accent-color: #1254a1;
}

.nhom-lua-chon input:focus-visible {
  outline: 2px solid #1254a1;
  outline-offset: 3px;
}
```

`accent-color` thay đổi màu nhấn của một số điều khiển gốc trên trình duyệt hỗ trợ. **Nó không thay đổi dữ liệu gửi đi hoặc hành vi chọn nhóm.**

Nếu CSS không tải:

- Radio vẫn có cơ chế chọn một dựa trên `name`.
- Checkbox vẫn chọn/bỏ chọn độc lập.
- Legend và label vẫn nằm trong HTML để đọc.
- Biểu mẫu vẫn có nút submit chuẩn.

Nếu một nhóm lựa chọn là phần thiết yếu của trang, đừng chỉ tạo nó sau khi tải JavaScript từ mạng. Nội dung chính cần có trong HTML ban đầu hoặc có phương án phục hồi rõ ràng.

## 18. Lỗi thường gặp và cách xử lý

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng checkbox cho câu hỏi chỉ cho chọn một trong ba. | Người dùng có thể chọn đồng thời ba đáp án trái nghiệp vụ. | Dùng nhóm radio cùng `name`. |
| Dùng radio cho ba tài liệu có thể nhận đồng thời. | Người dùng không chọn được nhiều loại tài liệu. | Dùng checkbox. |
| Hai câu hỏi radio độc lập dùng cùng `name` trong một form. | Chọn đáp án câu này bỏ chọn câu kia. | Đặt `name` riêng theo câu hỏi. |
| Radio cùng câu hỏi có `name` khác nhau. | Không hoạt động như nhóm chọn một. | Dùng cùng `name` cho toàn nhóm. |
| Cho rằng hai `<fieldset>` tự tách nhóm radio trùng tên. | Có thể vẫn xảy ra loại trừ xuyên fieldset. | Đặt tên radio đúng, hiểu form owner. |
| Bỏ `value` trên các lựa chọn khác nhau. | Giá trị mặc định `on` không nhận diện được đáp án. | Đặt `value` riêng và ổn định. |
| Đặt `checked="false"` để bỏ mặc định. | Boolean attribute vẫn hiện diện, nên trạng thái mặc định bật. | Bỏ thuộc tính `checked`. |
| Đọc `getAttribute("checked")` để xác định người dùng đã chọn gì. | Chỉ đọc mặc định trong markup, không phản ánh chắc chắn hiện tại. | Đọc DOM `.checked` hoặc `FormData`. |
| Chỉ gọi `FormData.get()` cho nhiều checkbox cùng tên. | Chỉ nhận một giá trị, mất các lựa chọn khác. | Dùng `getAll()`. |
| Giả định checkbox không chọn sẽ gửi `false`. | Thường không có trường được gửi. | Xử lý thiếu trường theo hợp đồng backend. |
| Gắn `required` lên mọi checkbox để bắt chọn ít nhất một. | Người dùng phải chọn toàn bộ checkbox `required`. | Dùng kiểm tra đếm riêng và xác thực máy chủ. |
| Gán `disabled` nhưng mong giá trị vẫn được gửi. | Điều khiển disabled không tham gia FormData. | Xem lại logic gửi và xác thực. |
| Thiếu label hoặc dùng ID trùng nhau. | Khó hiểu/nhấp đúng điều khiển, gây lỗi tên truy cập. | Viết label đúng, ID duy nhất. |
| Tạo nút giả bằng `<div>` và chỉ thêm sự kiện click. | Thiếu hành vi bàn phím và ngữ nghĩa gốc. | Dùng input HTML chuẩn. |
| Dùng `indeterminate` như một giá trị submit thứ ba. | Dữ liệu vẫn phụ thuộc `checked`, không có “mixed” tự gửi. | Xây hợp đồng dữ liệu rõ ràng khi cần nhiều trạng thái. |
| Chỉ kiểm tra `required` trên trình duyệt. | Backend vẫn có thể nhận dữ liệu thiếu hoặc bị sửa. | Xác thực phía máy chủ. |

## 19. Bài thực hành: chọn đúng điều khiển và dữ liệu gửi

Giả sử website **WEB_HTML** có biểu mẫu đăng ký, với các dữ kiện minh họa sau:

| Câu hỏi | Lựa chọn và mã dữ liệu | Quy tắc |
| --- | --- | --- |
| Hình thức học | Trực tuyến (`online`), Trực tiếp (`offline`) | Bắt buộc chọn **một**. |
| Ca học | Sáng (`sang`), Tối (`toi`) | Bắt buộc chọn **một**. |
| Tài liệu bổ trợ | Slide (`slide`), Bài tập (`bai-tap`), Video (`video`) | Có thể chọn **nhiều**, không bắt buộc. |
| Nhận bản tin | Đồng ý (`yes`) | Checkbox độc lập, mặc định **không chọn**. |

Biểu mẫu gửi tới `/dang-ky` bằng `method="post"`. Hãy làm lần lượt:

**Bài A — Viết HTML:** Tạo một `<form>` gồm hai nhóm radio và một nhóm checkbox có `<fieldset>`/`<legend>`, cộng một checkbox bản tin độc lập. Mỗi lựa chọn phải có `<label>` và `value` hợp lệ. Không có radio nào được chọn sẵn.

**Bài B — Dự đoán dữ liệu:** Người dùng chọn Trực tuyến, Tối, Slide, Video và **không** chọn bản tin. Hãy liệt kê các cặp tên–giá trị mà form gửi.

**Bài C — Sửa nhóm radio:** Điều gì sai trong đoạn mã dưới đây nếu hai câu hỏi thuộc cùng một form? Hãy nêu cách sửa.

```html
<fieldset>
  <legend>Hình thức</legend>
  <label><input type="radio" name="chon" value="online"> Trực tuyến</label>
  <label><input type="radio" name="chon" value="offline"> Trực tiếp</label>
</fieldset>

<fieldset>
  <legend>Ca học</legend>
  <label><input type="radio" name="chon" value="sang"> Sáng</label>
  <label><input type="radio" name="chon" value="toi"> Tối</label>
</fieldset>
```

**Bài D — Checkbox bắt buộc:** Nếu yêu cầu “chọn ít nhất một trong ba tài liệu”, có thể gắn `required` lên cả ba checkbox không? Vì sao?

**Bài E — FormData:** Với hai checkbox `name="tai-lieu"` có giá trị `slide` và `video` cùng được chọn, `get()` và `getAll()` cho tên đó khác nhau thế nào?

**Bài F — DOM:** Một checkbox có `checked` trong HTML, sau đó người dùng bỏ chọn. Khi đọc `element.checked` và `element.defaultChecked`, hai kết quả có thể khác nhau thế nào? Để xem trạng thái **hiện tại**, nên dùng giá trị nào?

**Bài G — Vô hiệu hóa:** Một radio có `disabled checked`. Nó có được gửi trong biểu mẫu không? Nếu backend vẫn phải biết một giá trị cố định, có thể dựa vào radio disabled trên client hay không?

### Đáp án tự đối chiếu

**Bài A — Một phương án hợp lệ:**

```html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Hình thức học (bắt buộc)</legend>
    <label>
      <input type="radio" name="hinh-thuc" value="online" required>
      Trực tuyến
    </label>
    <label>
      <input type="radio" name="hinh-thuc" value="offline" required>
      Trực tiếp
    </label>
  </fieldset>

  <fieldset>
    <legend>Ca học (bắt buộc)</legend>
    <label>
      <input type="radio" name="ca-hoc" value="sang" required>
      Sáng
    </label>
    <label>
      <input type="radio" name="ca-hoc" value="toi" required>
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
    <label>
      <input type="checkbox" name="tai-lieu" value="video">
      Video
    </label>
  </fieldset>

  <label>
    <input type="checkbox" name="nhan-ban-tin" value="yes">
    Tôi đồng ý nhận bản tin
  </label>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Trong phương án này, hai nhóm radio có tên riêng; không có `checked` mặc định; mỗi checkbox chọn độc lập.

**Bài B — Các cặp dữ liệu:**

```text
hinh-thuc=online
ca-hoc=toi
tai-lieu=slide
tai-lieu=video
```

Không có `nhan-ban-tin` vì checkbox đó không được chọn. Không có `tai-lieu=bai-tap` vì người dùng không chọn Bài tập.

**Bài C:** Cả bốn radio chia sẻ `name="chon"` cùng form owner nên chúng có thể loại trừ nhau. Cần dùng `name="hinh-thuc"` ở fieldset thứ nhất và `name="ca-hoc"` ở fieldset thứ hai, đồng thời giữ cùng tên trong **mỗi** nhóm.

**Bài D:** Không. `required` trên từng checkbox khiến **mỗi checkbox đó** phải được chọn. Điều kiện “ít nhất một trong ba” cần kiểm tra logic bổ sung khi cần, thông báo lỗi dễ hiểu và xác thực ở máy chủ.

**Bài E:**

```javascript
const data = new FormData(form);

data.get("tai-lieu");
// "slide" nếu Slide đứng trước trong thứ tự thu thập

data.getAll("tai-lieu");
// ["slide", "video"]
```

`get()` không thể đại diện cho tất cả các giá trị của checkbox cùng tên.

**Bài F:** Sau khi người dùng bỏ chọn, `element.checked` có thể là `false`, trong khi `element.defaultChecked` vẫn là `true` vì markup đã có `checked`. Muốn biết trạng thái **đang được chọn**, dùng `element.checked`.

**Bài G:** Radio bị `disabled` không tham gia dữ liệu gửi, ngay cả khi có `checked`. Không được dựa vào một điều khiển disabled trên client như nguồn dữ liệu bảo đảm; backend phải xác định giá trị cố định theo trạng thái đáng tin và quy tắc ứng dụng.

## 20. Checklist trước khi xuất bản

- Câu hỏi cần **một phương án** đã dùng radio; câu hỏi có thể chọn **nhiều phương án** đã dùng checkbox?
- Các radio cùng câu hỏi có cùng `name`; các câu hỏi radio khác nhau có tên khác nhau trong cùng biểu mẫu?
- `name`, `value` được khai báo rõ ràng để dữ liệu gửi đi không mơ hồ?
- Mỗi lựa chọn có `<label>`; các `id`/`for` nếu có đều khớp và không trùng?
- Nhóm lựa chọn có tên `<legend>` rõ ràng và được bọc trong `<fieldset>` khi cần?
- `required` của radio và checkbox có đúng với quy tắc nghiệp vụ; yêu cầu đếm checkbox có kiểm tra bổ sung và xác thực máy chủ?
- `checked` mặc định có phù hợp, đặc biệt với các lựa chọn liên quan chấp thuận?
- Các điều khiển `disabled` đã được giải thích, và dữ liệu phía máy chủ không phụ thuộc vào giá trị chúng gửi?
- Ứng dụng có phân biệt `checked` hiện tại với `defaultChecked` từ markup khi xử lý DOM?
- Khi nhiều checkbox cùng tên, đã dùng `FormData.getAll()` thay vì chỉ `get()`?
- Giao diện có thể điều hướng bằng Tab/Space/mũi tên, có dấu hiệu focus và tên truy cập dễ hiểu?
- CSS chỉ thay giao diện, không phá hỏng điều khiển gốc hoặc dùng màu sắc làm tín hiệu duy nhất?
- Các lựa chọn quan trọng đã nằm trong HTML để form vẫn dùng được khi JavaScript tải chậm hoặc lỗi?
- Đã kiểm tra dữ liệu gửi bằng form thử nghiệm, xác thực trên máy chủ và giải thích rõ lỗi cho người dùng?

**Ghi nhớ:** **Radio** dùng cho những phương án loại trừ nhau, và quy tắc nhóm phụ thuộc vào `name` cùng phạm vi form; **checkbox** cho phép chọn độc lập, có thể gửi nhiều giá trị cùng tên. `<fieldset>`/`<legend>` mô tả câu hỏi chung, `<label>` mô tả từng đáp án. `checked` đặt mặc định, `required` kiểm tra theo quy tắc riêng của từng loại, `disabled` loại điều khiển khỏi gửi dữ liệu. Dùng đúng HTML gốc và kiểm tra dữ liệu thực tế giúp biểu mẫu dễ tiếp cận và vẫn hoạt động khi mạng chậm hoặc script gặp lỗi.
