# `required`, `minlength`, `maxlength` và giới hạn cơ bản

Trong chương **Thiết kế dữ liệu nhập** của học phần **WEB_HTML**, chúng ta tìm hiểu cách diễn đạt các yêu cầu cơ bản đối với dữ liệu người dùng nhập ngay trong HTML. Ba thuộc tính thường gặp là **`required`** (bắt buộc có giá trị), **`minlength`** (độ dài tối thiểu) và **`maxlength`** (độ dài tối đa). Chúng giúp trình duyệt hướng dẫn người dùng nhập liệu và thực hiện **constraint validation** — kiểm tra ràng buộc trước khi gửi một biểu mẫu theo luồng thông thường.

Tuy nhiên, các thuộc tính này **không phải một hệ thống xác thực dữ liệu đầy đủ**. `required` không đảm bảo người dùng nhập nội dung có ý nghĩa; giới hạn độ dài không tương đương giới hạn số hay ngày; và bất kỳ điều kiện nào ở phía trình duyệt cũng có thể bị bỏ qua khi gửi yêu cầu trực tiếp tới máy chủ. Việc hiểu đúng phạm vi của từng thuộc tính giúp chúng ta tạo biểu mẫu có ngữ nghĩa, dễ tiếp cận và hoạt động được ngay cả khi JavaScript tải chậm hoặc bị lỗi.

Sau bài học, bạn có thể:

- Phân biệt **bắt buộc nhập**, **độ dài văn bản** và **khoảng giá trị** của số/ngày.
- Sử dụng `required`, `minlength`, `maxlength` đúng cho các loại điều khiển hỗ trợ.
- Dự đoán kết quả kiểm tra đối với ô rỗng, chuỗi dấu cách, checkbox, radio, `select` và `textarea`.
- Giải thích cách HTML tính độ dài theo **đơn vị mã UTF-16**, không đơn giản bằng số ký tự nhìn thấy.
- Nhận biết tác động của `disabled`, `readonly`, `novalidate`, `formnovalidate` và các API gửi form.
- Viết hướng dẫn, nhãn và thông báo lỗi phù hợp với người dùng bàn phím và công nghệ hỗ trợ.
- Tạo biểu mẫu HTML hữu dụng không cần JavaScript, đồng thời kiểm tra dữ liệu lại ở máy chủ.

## 1. Ba yêu cầu khác nhau: có dữ liệu, đủ dài và không quá dài

Xét một biểu mẫu phản hồi cần người dùng ghi tên và mô tả:

```html
<form action="/phan-hoi" method="post">
  <label for="ho-ten">Họ tên</label>
  <input id="ho-ten"
         name="ho-ten"
         type="text"
         required
         minlength="2"
         maxlength="60">

  <label for="noi-dung">Nội dung phản hồi</label>
  <textarea id="noi-dung"
            name="noi-dung"
            rows="6"
            required
            minlength="20"
            maxlength="1000"></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

Ý nghĩa từng ràng buộc:

| Thuộc tính | Câu hỏi nó giải quyết | Ví dụ |
| --- | --- | --- |
| `required` | Trường có bắt buộc phải có giá trị hoặc lựa chọn phù hợp không? | Nội dung phản hồi không được bỏ trống. |
| `minlength="20"` | Nội dung người dùng nhập có đủ **20 đơn vị độ dài** hay chưa? | Một đoạn tự luận quá ngắn có thể chưa đạt yêu cầu. |
| `maxlength="1000"` | Nội dung có vượt quá **1000 đơn vị độ dài** cho phép không? | Giới hạn độ dài bài phản hồi. |

**Không phải cứ có `minlength` là trường tự động bắt buộc.** Nếu một trường là tùy chọn, giá trị rỗng có thể hợp lệ mặc dù nó có `minlength="20"`. `minlength` kiểm tra độ dài khi có nội dung thuộc phạm vi kiểm tra; còn `required` mới thể hiện yêu cầu không được bỏ trống.

Trong ví dụ, cả hai trường đều có `name` để gửi dữ liệu và `label` để người dùng nhận biết nội dung cần nhập. `id` nối trường với nhãn; **`id` không thay cho `name`** khi tạo dữ liệu form.

## 2. `required`: trường phải có giá trị hoặc một lựa chọn

`required` là **thuộc tính boolean**. Chỉ cần thuộc tính xuất hiện là yêu cầu được bật:

```html
<input name="ten" type="text" required>
```

Viết `required="required"` cũng có cùng ý nghĩa. **Không** dùng `required="false"` để tắt yêu cầu: trong HTML, sự hiện diện của thuộc tính boolean vẫn có nghĩa là bật.

```html
<!-- Vẫn là trường bắt buộc -->
<input name="ten" type="text" required="false">
```

Muốn tắt yêu cầu, bỏ thuộc tính `required` hoặc thao tác thuộc tính DOM `.required = false` khi ứng dụng có lý do thay đổi trạng thái.

### `required` áp dụng cho loại điều khiển nào?

Một số loại thường dùng:

| Điều khiển | `required` có tác dụng cơ bản? | Ví dụ |
| --- | --- | --- |
| `input type="text"`, `search`, `email`, `url`, `tel`, `password` | Có | Nhập họ tên hoặc email bắt buộc. |
| `input type="number"`, `date`, `time` và các kiểu nhập giá trị tương tự có hỗ trợ | Có | Chọn số lượng hoặc ngày bắt buộc. |
| `<textarea>` | Có | Yêu cầu người dùng viết mô tả. |
| `<select>` | Có | Buộc chọn một phương án hợp lệ. |
| `input type="checkbox"` | Có | Buộc **checkbox cụ thể** được chọn. |
| Nhóm `input type="radio"` cùng tên | Có | Buộc nhóm có một lựa chọn. |
| `input type="file"` | Có | Buộc chọn tệp trong trường hợp thích hợp. |
| `input type="hidden"`, nút bấm | Không theo nghĩa bắt buộc nhập liệu | Trường ẩn không phải ô người dùng cần điền. |
| Một số kiểu luôn có giá trị như `range` hoặc `color` | Không dùng `required` để buộc thao tác chọn | Những kiểu này thường đã có giá trị. |

Không cần thuộc mọi loại input trước khi thực hành, nhưng phải kiểm tra **thuộc tính có ý nghĩa trên loại điều khiển đang dùng hay không**. Viết thuộc tính HTML không phù hợp không bảo đảm trình duyệt thực hiện ràng buộc mong muốn.

### Trường văn bản rỗng và trường chỉ có dấu cách

```html
<label for="ten-day-du">Họ tên</label>
<input id="ten-day-du" name="ten-day-du" required>
```

Đối với trường văn bản thông thường, giá trị **rỗng** sẽ không đạt kiểm tra bắt buộc. Nhưng `required` **không phải quy tắc tự loại bỏ khoảng trắng**: chuỗi gồm một số dấu cách có thể được xem là không rỗng theo kiểm tra cơ bản, mặc dù không có tên có ý nghĩa.

```text
""        → rỗng, không đạt required
"An"      → có giá trị, đạt phần kiểm tra required
"   "     → có ký tự dấu cách; không nên xem required là đủ để bảo đảm tên hợp lệ
```

Nếu nghiệp vụ yêu cầu tên thật sự có ký tự có nghĩa, cần kiểm tra bổ sung, chẳng hạn xử lý khoảng trắng theo chính sách ở **máy chủ** rồi xác định giá trị có hợp lệ hay không. Không nên xóa khoảng trắng giữa các từ hoặc thay đổi văn bản người dùng một cách tùy tiện.

### `required` không đảm bảo mọi điều kiện nghiệp vụ

```html
<input type="email" name="email" required>
```

Với `type="email"`, trình duyệt có thể kiểm tra cả yêu cầu có giá trị và một phần cú pháp email, nhưng **không xác minh địa chỉ đó tồn tại hoặc thuộc về người dùng**.

Tương tự, `required` trên trường mật khẩu không tự đánh giá độ mạnh; trên `date` không tự bảo đảm ngày nằm trong tương lai; trên textarea không đảm bảo nội dung phản hồi hữu ích. Đây là những yêu cầu nghiệp vụ khác cần diễn đạt và kiểm tra riêng.

## 3. Checkbox và radio: quy tắc `required` không giống văn bản

### Checkbox: bắt buộc chọn chính ô đó

```html
<label>
  <input type="checkbox"
         name="da-doc"
         value="co"
         required>
  Tôi xác nhận đã đọc hướng dẫn
</label>
```

Nếu checkbox **chưa chọn**, form thông thường không đạt ràng buộc này. Nếu đã chọn, checkbox có thể đóng góp `da-doc=co` vào danh sách dữ liệu gửi.

Điểm quan trọng: **checkbox chưa chọn không tự gửi `false`, `off` hoặc chuỗi rỗng**. Khi form có thể gửi đi, checkbox không được chọn không tạo mục dữ liệu mang tên đó.

Không đặt `required` lên một ô xác nhận chỉ để ép người dùng đồng ý với điều khoản không bắt buộc. Yêu cầu nhập liệu phải phản ánh một lựa chọn nghiệp vụ hợp lý và được giải thích rõ ràng.

### Nhiều checkbox: `required` không tự hiểu “chọn ít nhất một”

Giả sử muốn cho người học chọn **một hoặc nhiều** lĩnh vực quan tâm:

```html
<fieldset>
  <legend>Lĩnh vực quan tâm</legend>
  <label>
    <input type="checkbox" name="linh-vuc" value="html">
    HTML
  </label>
  <label>
    <input type="checkbox" name="linh-vuc" value="css">
    CSS
  </label>
  <label>
    <input type="checkbox" name="linh-vuc" value="a11y">
    Khả năng truy cập
  </label>
</fieldset>
```

Nếu thêm `required` vào **cả ba checkbox**, trình duyệt sẽ yêu cầu **cả ba ô** được chọn, không phải “ít nhất một trong ba”. Nếu thêm `required` vào một ô duy nhất, yêu cầu đó áp dụng cho **ô ấy**, không phải nhóm.

Để kiểm tra “chọn ít nhất một trong nhiều checkbox” mà không ép một lựa chọn cụ thể, ứng dụng cần giải pháp khác, chẳng hạn kiểm tra bằng JavaScript có thông báo lỗi dễ tiếp cận **và xác minh lại ở máy chủ**. Không có thuộc tính HTML đơn lẻ tương đương ràng buộc nhóm tùy ý này cho checkbox.

### Radio: một lựa chọn trong nhóm

```html
<fieldset>
  <legend>Hình thức học</legend>
  <label>
    <input type="radio" name="hinh-thuc" value="truc-tuyen" required>
    Trực tuyến
  </label>
  <label>
    <input type="radio" name="hinh-thuc" value="truc-tiep">
    Trực tiếp
  </label>
</fieldset>
```

Với các radio **cùng `name` và cùng form**, việc có một thành viên yêu cầu `required` có thể khiến nhóm phải có **một radio được chọn** trước khi gửi. Người dùng không bắt buộc chọn chính radio mang `required`; chọn radio khác trong nhóm cũng đáp ứng yêu cầu lựa chọn.

Để mã dễ đọc và bảo trì, nhiều nhóm chọn cách khai báo `required` nhất quán trên tất cả radio trong nhóm khi tất cả cùng thuộc một câu hỏi bắt buộc. `<fieldset>` và `<legend>` tạo ngữ cảnh cho cả nhóm, còn từng nhãn đặt tên phương án.

**Đừng nhầm radio với checkbox:** radio cùng tên thể hiện **một lựa chọn trong nhóm**, còn checkbox cùng tên có thể tạo **nhiều mục dữ liệu** nếu nhiều ô được chọn.

## 4. `select required`: giá trị lựa chọn và phương án giữ chỗ

Với dropdown một lựa chọn, mẫu thường gặp là một phương án giữ chỗ có **`value=""`**:

```html
<label for="muc-do">Mức độ ưu tiên</label>
<select id="muc-do" name="muc-do" required>
  <option value="" selected>-- Chọn mức độ --</option>
  <option value="thap">Thấp</option>
  <option value="vua">Vừa</option>
  <option value="cao">Cao</option>
</select>
```

Khi lựa chọn giữ chỗ vẫn được chọn, form không đạt `required` trong tình huống này. Người dùng phải chọn một phương án có giá trị phù hợp.

Các sai lầm cần tránh:

- Dùng `<option>-- Chọn mức độ --</option>` nhưng quên `value=""`; khi đó văn bản của option có thể trở thành giá trị gửi, không còn là lựa chọn rỗng.
- Chỉ đặt nhãn “Mức độ ưu tiên” dưới dạng option giữ chỗ và bỏ `<label>`; sau khi chọn, người dùng có thể quên mục đích của trường.
- Dùng `selected` như bằng chứng người dùng đã chủ động chọn; đó có thể chỉ là trạng thái khởi tạo.

Đối với `select multiple required`, yêu cầu thường là có **ít nhất một option được chọn**. Loại điều khiển này có cách thao tác riêng; phải ghi hướng dẫn lựa chọn rõ ràng và kiểm tra bàn phím, màn hình cảm ứng.

## 5. `minlength`: độ dài tối thiểu khi có văn bản

`minlength` quy định số đơn vị độ dài **ít nhất** cho các điều khiển văn bản được hỗ trợ. Những loại thường dùng bao gồm `input type="text"`, `search`, `url`, `tel`, `email`, `password` và `textarea`.

```html
<label for="ly-do">Lý do đề xuất</label>
<textarea
  id="ly-do"
  name="ly-do"
  rows="5"
  minlength="20"></textarea>
```

Vì **không có `required`**, trường này có thể bỏ trống. Nếu người dùng **nhập nội dung** nhưng quá ngắn, trình duyệt có thể đánh dấu không hợp lệ theo kiểm tra độ dài tối thiểu.

Để yêu cầu vừa **bắt buộc** vừa **đủ dài**, kết hợp:

```html
<textarea
  name="ly-do"
  rows="5"
  required
  minlength="20"></textarea>
```

Các trạng thái tham khảo cho trường văn bản khi có `required minlength="5"`:

| Giá trị người dùng nhập | Kết quả theo nguyên tắc |
| --- | --- |
| `""` | Không đạt `required`. |
| `"An"` | Có nội dung nhưng chưa đạt độ dài tối thiểu. |
| `"Thanh"` | Đạt yêu cầu có giá trị và đủ 5 đơn vị mã. |
| `"     "` | Có thể đủ 5 đơn vị độ dài, nhưng **không chứng tỏ có nội dung có nghĩa**. |

`minlength` không phải cách đáng tin để xác định “ít nhất 5 từ” hay “ít nhất 5 ký tự thực người đọc nhìn thấy”. Nó cũng không đảm bảo nội dung có liên quan đến chủ đề.

### Một lưu ý về thời điểm kiểm tra

Trong HTML, các ràng buộc độ dài có những quy tắc liên quan tới **giá trị do người dùng thay đổi**. Một giá trị ngắn đặt sẵn bởi HTML hoặc được script gán không phải lúc nào cũng dẫn đến thông báo `tooShort` giống như khi người dùng nhập trực tiếp.

Vì vậy, đừng chỉ đặt một giá trị mặc định ngắn rồi nhìn trạng thái ban đầu để kết luận `minlength` bị hỏng. Hãy thử **gõ, xóa hoặc thay đổi nội dung bằng thao tác người dùng**, dùng DevTools quan sát validity, và **xác minh lại trên máy chủ**. Nếu giá trị đến từ script hoặc nguồn dữ liệu khác, máy chủ vẫn phải áp dụng quy tắc độ dài.

## 6. `maxlength`: độ dài tối đa của trường văn bản

`maxlength` quy định số đơn vị độ dài **tối đa** trong các điều khiển văn bản được hỗ trợ:

```html
<label for="tieu-de">Tiêu đề</label>
<input
  id="tieu-de"
  name="tieu-de"
  type="text"
  maxlength="80">
```

Hoặc với nhiều dòng:

```html
<label for="mo-ta">Mô tả</label>
<textarea
  id="mo-ta"
  name="mo-ta"
  rows="6"
  maxlength="500"></textarea>
```

Trình duyệt thường ngăn người dùng **gõ thêm** khi đã đến giới hạn tối đa, nhưng hành vi trong những tình huống như dán nội dung, dùng bộ gõ, tự động điền hoặc thay đổi bằng script có thể khác. Không coi giới hạn phía trình duyệt là chứng cứ rằng một yêu cầu HTTP không thể chứa nội dung dài hơn.

Một số quy tắc:

- `maxlength` nhận **số nguyên không âm**. Ví dụ `maxlength="0"` đặt giới hạn tối đa bằng 0, gần như không phù hợp với ô muốn nhận văn bản tự do.
- Nếu kết hợp `minlength` và `maxlength`, độ dài tối thiểu không nên lớn hơn độ dài tối đa; hãy đảm bảo thiết kế có **khoảng hợp lệ tồn tại**.
- `maxlength` không tự buộc người dùng nhập. Muốn bắt buộc, thêm `required`.
- `maxlength` không đặt chiều rộng trực quan cho ô; dùng `size` (khi hỗ trợ), `rows`/`cols` hoặc CSS cho kích thước giao diện.
- Khi dùng `textarea`, tránh nhầm **dòng xuống do người dùng nhập** với **dòng chỉ bị bọc vì khung hiển thị hẹp**.

### So sánh `minlength`, `maxlength` với `rows` và `cols`

| Thuộc tính | Kiểm soát điều gì? | Không kiểm soát điều gì? |
| --- | --- | --- |
| `minlength="20"` | Độ dài tối thiểu của giá trị văn bản trong phạm vi áp dụng. | Không tự bắt buộc ô có nội dung. |
| `maxlength="500"` | Độ dài tối đa của giá trị văn bản trong phạm vi áp dụng. | Không đặt chiều rộng/chiều cao ô. |
| `rows="6"` trên textarea | Chiều cao gợi ý khoảng 6 dòng hiển thị. | Không giới hạn chỉ được nhập 6 dòng. |
| `cols="40"` trên textarea | Chiều rộng gợi ý khoảng 40 cột ký tự. | Không giới hạn chỉ được nhập 40 ký tự. |

## 7. Độ dài được tính như thế nào với tiếng Việt và emoji?

Đây là lỗi dễ xuất hiện khi nói “10 ký tự” nhưng chưa xác định cách đếm. Đối với các điều khiển văn bản của HTML, ràng buộc `minlength`/`maxlength` dựa trên **số đơn vị mã UTF-16**, không phải số byte UTF-8, số từ hay số ký tự hiển thị (*grapheme clusters*).

Ví dụ JavaScript:

```js
console.log("A".length);       // 1
console.log("đ".length);       // 1
console.log("😀".length);      // 2 (một emoji, hai đơn vị mã UTF-16)
console.log("a\u0301".length); // 2 (a + dấu sắc kết hợp)
```

Nhìn trên màn hình, `😀` thường trông như **một ký tự**, nhưng `.length` là 2. Tổ hợp `a` + dấu sắc kết hợp có thể hiển thị gần giống **á**, nhưng vẫn gồm hai đơn vị mã; trong khi ký tự `á` dạng dựng sẵn thường dài 1 đơn vị mã.

Điều này quan trọng với:

- Nội dung tiếng Việt có dấu được tạo bằng các cách chuẩn hóa Unicode khác nhau.
- Emoji đơn hoặc emoji gồm nhiều ký tự ghép.
- Trường bắt buộc giới hạn chính xác số đơn vị độ dài.
- Bộ đếm số ký tự được hiển thị bên cạnh textarea.

Ví dụ đơn giản:

```html
<label for="thong-diep">Thông điệp (tối đa 10 đơn vị độ dài)</label>
<textarea id="thong-diep" name="thong-diep"
          rows="3" maxlength="10"></textarea>
```

Không nên viết “tối đa 10 chữ cái” nếu quy tắc thực chất đếm code units. Khi sản phẩm cần giới hạn theo số *ký tự hiển thị* hoặc số từ, phải thiết kế một quy tắc khác, kiểm tra nhất quán ở cả frontend và backend, thay vì mặc định `maxlength` thực hiện được yêu cầu ấy.

### `length` của JS và byte khi gửi mạng

```js
const area = document.querySelector("#thong-diep");
console.log(area.value.length);
```

Giá trị này thường hữu ích để minh họa số đơn vị mã, nhưng **không cho biết chính xác số byte UTF-8** mà máy chủ sẽ nhận. Khi gửi biểu mẫu, ký tự có thể được mã hóa theo kiểu dữ liệu và phương thức; xuống dòng cũng có quy tắc chuẩn hóa. Giới hạn dung lượng request trên máy chủ cần xử lý riêng, không nên suy ra chỉ từ `maxlength`.

## 8. `min`/`max` không phải `minlength`/`maxlength`

**Độ dài văn bản** và **giá trị số** là hai vấn đề hoàn toàn khác:

```html
<label for="so-luong">Số lượng (1 đến 20)</label>
<input id="so-luong"
       type="number"
       name="so-luong"
       min="1"
       max="20"
       step="1"
       required>
```

Đoạn này kiểm tra người dùng nhập **giá trị số** trong khoảng 1–20 theo những ràng buộc áp dụng. Không nên viết:

```html
<!-- Sai mục đích: minlength/maxlength không giới hạn giá trị số -->
<input type="number" name="so-luong"
       minlength="1" maxlength="20">
```

Một số ví dụ đối chiếu:

| Mục tiêu | Thuộc tính thích hợp | Ví dụ |
| --- | --- | --- |
| Tiêu đề dài tối đa 80 đơn vị mã | `maxlength` trên input văn bản | `<input type="text" maxlength="80">` |
| Mô tả dài ít nhất 30 đơn vị mã khi nhập | `minlength` trên textarea | `<textarea minlength="30">` |
| Tuổi hoặc số lượng trong khoảng cho phép | `min`/`max` trên input số hỗ trợ | `<input type="number" min="1" max="20">` |
| Ngày không trước một mốc xác định | `min` trên input date | `<input type="date" min="2026-01-01">` |
| Bước nhảy của số lượng | `step` | `<input type="number" min="0" max="10" step="2">` |

Mốc ngày trên là dữ liệu ví dụ, không phải chính sách thực tế của một hệ thống. `step` cũng ảnh hưởng đến việc giá trị có phù hợp tập giá trị cho phép hay không, nên số nằm giữa min/max chưa chắc hợp lệ nếu không khớp bước nhảy.

Với mã bưu chính, mã sinh viên hoặc số điện thoại, **không nên tự dùng `type="number"` chỉ vì chuỗi gồm chữ số**: các mã định danh có thể có số 0 đầu, dấu cộng hoặc quy tắc định dạng đặc thù. Trong trường hợp đó, `type="text"`, `inputmode` và các quy tắc xác minh phù hợp thường là hướng tốt hơn.

## 9. Trạng thái `disabled`, `readonly` và ràng buộc bắt buộc

Hai trạng thái này đều hạn chế chỉnh sửa nhưng **không có cùng ý nghĩa**:

```html
<label for="ma-duyet">Mã đã duyệt</label>
<input id="ma-duyet"
       name="ma-duyet"
       value="ABC-12"
       readonly>

<label for="ma-khoa">Mã đang khóa</label>
<input id="ma-khoa"
       name="ma-khoa"
       value="XYZ-99"
       disabled>
```

| Trạng thái | Có thể chỉnh trực tiếp? | Tham gia constraint validation? | Có thể được gửi? |
| --- | --- | --- | --- |
| Trường văn bản đang bật | Có | Có, theo các ràng buộc áp dụng. | Có nếu có `name` phù hợp. |
| `readonly` trên trường hỗ trợ | Không | Không theo cách của trường chỉnh sửa thông thường. | **Có**, nếu có `name` và không bị disabled. |
| `disabled` | Không | Không. | **Không**. |

Vì vậy, đặt `required` trên một input **đang `disabled`** không làm người dùng phải nhập giá trị cho trường ấy; nó đã bị loại khỏi khả năng tương tác và dữ liệu gửi theo quy tắc disabled. Với trường hỗ trợ `readonly`, cũng không nên dùng `required` để yêu cầu người dùng chỉnh một giá trị mà họ không thể chỉnh.

`disabled` có thể kế thừa theo quy tắc từ `<fieldset disabled>` chứa điều khiển, với ngoại lệ liên quan tới `legend` đầu tiên. Điều này có nghĩa một trường không ghi chữ `disabled` trực tiếp vẫn có thể bị vô hiệu hóa bởi ngữ cảnh form.

**Không coi `disabled` hoặc `readonly` là cơ chế bảo mật**. Một người gửi request thủ công có thể thay đổi cả những tên–giá trị vốn không được giao diện cho phép chỉnh. Backend luôn phải kiểm tra quyền và dữ liệu.

## 10. Khi nào trình duyệt kiểm tra và chặn gửi form?

Trong quy trình gửi biểu mẫu thông thường, trình duyệt có thể chạy **constraint validation** trước khi tiếp tục gửi yêu cầu. Một control không hợp lệ có thể khiến toàn form không được gửi và trình duyệt hiển thị hướng dẫn sửa trường.

```html
<form action="/dang-ky" method="post">
  <label for="ten-dang-ky">Tên đăng ký</label>
  <input id="ten-dang-ky"
         name="ten-dang-ky"
         type="text"
         required
         minlength="3"
         maxlength="30">
  <button type="submit">Đăng ký</button>
</form>
```

Những tình huống cần phân biệt:

1. **Rỗng + required:** trình duyệt nhận ra `valueMissing`.
2. **Người dùng nhập quá ngắn:** có thể phát sinh `tooShort`.
3. **Dữ liệu dài hơn giới hạn được phép:** có thể phát sinh `tooLong`, tùy trạng thái và cách giá trị được tạo.
4. **Tất cả điều kiện hợp lệ:** lần gửi có thể tiếp tục tới endpoint, nhưng **không có nghĩa máy chủ đã chấp nhận dữ liệu**.

Nếu form không hợp lệ, lần gửi bình thường bị chặn; với sự kiện `submit` của form, điều này có thể nghĩa là **listener `submit` không chạy** vì validation thất bại. Đừng nhầm tình huống đó với việc JavaScript “không nhận sự kiện”.

### `novalidate` và `formnovalidate`

HTML cho phép bỏ qua kiểm tra ràng buộc tương tác trong một số luồng:

```html
<form action="/luu" method="post">
  <label for="ban-thao">Bản thảo</label>
  <textarea id="ban-thao" name="ban-thao"
            minlength="30" required></textarea>

  <button type="submit" name="hanh-dong" value="xuat-ban">
    Xuất bản
  </button>

  <button type="submit" name="hanh-dong" value="nhap"
          formnovalidate>
    Lưu bản nháp
  </button>
</form>
```

Nút **Xuất bản** yêu cầu kiểm tra hợp lệ theo ràng buộc HTML. Nút **Lưu bản nháp** dùng `formnovalidate` để bỏ qua constraint validation của trình duyệt cho lần gửi do chính nút này kích hoạt. `novalidate` trên **`form`** sẽ áp dụng ở cấp form.

Điểm cần phân biệt:

- Bỏ qua validation **không** làm dữ liệu tự trở nên hợp lệ.
- Bỏ qua validation **không** làm trường `disabled` được gửi.
- Bỏ qua validation **không** làm checkbox chưa chọn tự gửi `false`.
- Máy chủ cần đọc hành động và áp dụng quy tắc riêng: có thể cho phép bản nháp rỗng nhưng **không** cho phép xuất bản nội dung chưa đạt yêu cầu.

### `requestSubmit()` và `submit()`

Trong JavaScript:

```js
const form = document.querySelector("form");

// Quy trình gần với một lần người dùng gửi; có validation.
form.requestSubmit();

// Gửi trực tiếp kiểu cũ: không chạy constraint validation
// và không phát sự kiện submit như một lần gửi thông thường.
form.submit();
```

Nếu cần mô phỏng người dùng bấm một nút submit cụ thể:

```js
const nutXuatBan = document.querySelector('button[value="xuat-ban"]');
form.requestSubmit(nutXuatBan);
```

`requestSubmit(submitter)` sử dụng nút đã chỉ định và các thuộc tính liên quan của nó, trong khi `form.submit()` không có submitter theo cách tương tác thông thường. Không dùng `form.submit()` rồi kỳ vọng `required` bảo đảm dữ liệu đã được kiểm tra.

## 11. Kiểm tra trạng thái qua Constraint Validation API

Trình duyệt cung cấp các thuộc tính và phương thức để kiểm tra tình trạng hợp lệ của điều khiển. Chúng hữu ích khi bạn muốn làm giao diện thông báo lỗi **nâng cao**, nhưng không phải điều kiện bắt buộc để HTML form cơ bản hoạt động.

Ví dụ:

```html
<label for="ma-bai">Mã bài học (3–10 đơn vị độ dài)</label>
<input id="ma-bai" name="ma-bai" type="text"
       required minlength="3" maxlength="10">
```

```js
const truong = document.querySelector("#ma-bai");

console.log(truong.willValidate);      // Điều khiển có là đối tượng cần validation?
console.log(truong.validity.valid);    // Trạng thái hợp lệ hiện tại
console.log(truong.validity.valueMissing);
console.log(truong.validity.tooShort);
console.log(truong.validity.tooLong);
console.log(truong.validationMessage); // Thông báo theo trình duyệt/ngôn ngữ

console.log(truong.checkValidity());   // Kiểm tra, trả boolean
```

Một số cờ cần biết:

| API | Ý nghĩa |
| --- | --- |
| `validity.valueMissing` | Thiếu giá trị/lựa chọn bắt buộc. |
| `validity.tooShort` | Giá trị người dùng nhập chưa đạt `minlength` trong trường hợp áp dụng. |
| `validity.tooLong` | Giá trị vượt `maxlength` trong trường hợp áp dụng. |
| `validity.typeMismatch` | Giá trị không phù hợp kiểu điều khiển, ví dụ cú pháp email. |
| `validity.rangeUnderflow` / `rangeOverflow` | Giá trị số/ngày thấp hơn `min` hoặc cao hơn `max`. |
| `validity.stepMismatch` | Giá trị không khớp bước nhảy `step` khi có ràng buộc này. |
| `validity.customError` | Lỗi do ứng dụng khai báo bằng `setCustomValidity`. |
| `validity.valid` | Tổng hợp trạng thái hợp lệ, không chỉ một loại lỗi. |

`checkValidity()` kiểm tra và trả `true` hoặc `false`; `reportValidity()` cũng kiểm tra và yêu cầu hiển thị phản hồi lỗi qua cơ chế trình duyệt khi phù hợp. Tùy môi trường, lời nhắn và cách hiển thị khác nhau; không dựa vào câu chữ cụ thể của trình duyệt để giải thích nghiệp vụ quan trọng.

### Lỗi tùy chỉnh phải được xóa khi đã sửa

Ví dụ kiểm tra bổ sung “không chấp nhận toàn dấu cách”:

```js
const area = document.querySelector("#noi-dung");

function kiemTraNoiDung() {
  if (area.value.trim().length === 0) {
    area.setCustomValidity("Hãy nhập nội dung có ý nghĩa.");
  } else {
    area.setCustomValidity("");
  }
}

area.addEventListener("input", kiemTraNoiDung);
kiemTraNoiDung();
```

Vì `setCustomValidity("...")` đặt trạng thái lỗi do ứng dụng tạo, bạn phải đặt lại thành **chuỗi rỗng** khi nội dung đạt yêu cầu. Nếu không, biểu mẫu có thể tiếp tục không hợp lệ dù người dùng đã sửa.

Đây là **lớp cải tiến bằng JavaScript**. Không để toàn bộ hướng dẫn nhập hoặc thông báo quan trọng chỉ tồn tại trong script; phải có nhãn, mô tả và quy tắc phía máy chủ. Nếu không có JavaScript, form gốc vẫn cần hoạt động trong phạm vi khả thi.

## 12. Nhãn, hướng dẫn và thông báo lỗi dễ tiếp cận

Viết HTML đúng ngữ nghĩa không dừng ở ba thuộc tính validation. Người dùng cần biết **cần nhập gì**, **giới hạn ra sao** và **phải sửa thế nào** khi không hợp lệ.

Ví dụ:

```html
<label for="mo-ta-su-co">Mô tả sự cố (bắt buộc)</label>
<p id="quy-tac-mo-ta">
  Viết từ 20 đến 1000 đơn vị độ dài. Nêu những bước đã thực hiện
  và thông báo lỗi nếu có. Không nhập mật khẩu hoặc mã truy cập.
</p>
<textarea id="mo-ta-su-co"
          name="mo-ta-su-co"
          rows="6"
          required
          minlength="20"
          maxlength="1000"
          aria-describedby="quy-tac-mo-ta"></textarea>
```

Điều tốt ở mẫu này:

1. `label` đặt tên ô nhập rõ ràng; `for` trỏ đến `id` của textarea.
2. Chữ **“bắt buộc”** xuất hiện với người nhìn thấy, không chỉ thông qua một thuộc tính không hiển thị.
3. Hướng dẫn có thể đọc ngay cả khi người dùng đã bắt đầu gõ; nó không bị biến mất như `placeholder`.
4. `aria-describedby` cho phép công nghệ hỗ trợ liên kết hướng dẫn với trường.
5. Giới hạn là một phần của HTML gốc, không yêu cầu phải tải script đếm ký tự.

### `placeholder` không phải nhãn hay hướng dẫn cố định

```html
<!-- Không nên chỉ dựa vào placeholder -->
<textarea name="mo-ta"
          placeholder="Nhập ít nhất 20 ký tự..."
          required minlength="20"></textarea>
```

Khi người dùng nhập, placeholder có thể biến mất. Người dùng trình đọc màn hình cũng không nên buộc phải dựa vào placeholder để biết tên trường. Hãy dùng `label` thật và phần mô tả nhìn thấy.

### Khi gửi không hợp lệ

Trình duyệt có thể tự đánh dấu trường và hiển thị thông báo. Nếu ứng dụng có cơ chế lỗi riêng, cần:

- Viết lỗi **bằng chữ**: “Mô tả cần ít nhất 20 đơn vị độ dài”, thay vì chỉ viền đỏ.
- Liên kết lỗi với trường, có thể dùng `aria-describedby` trỏ đến phần tử thông báo lỗi.
- Chỉ đặt `aria-invalid="true"` khi điều khiển thực sự đang không hợp lệ theo quy tắc hiện hành; cập nhật lại khi lỗi được sửa.
- Giữ thứ tự focus hợp lý. Nếu có danh sách lỗi đầu trang, mỗi liên kết lỗi cần dẫn được đến trường tương ứng.
- Không chỉ dựa vào thay đổi màu; người dùng không nhìn màu phải hiểu cùng thông điệp.

Ví dụ trường được máy chủ đánh dấu có lỗi:

```html
<label for="noi-dung-loi">Nội dung phản hồi (bắt buộc)</label>
<p id="huong-dan-noi-dung">Tối thiểu 20, tối đa 1000 đơn vị độ dài.</p>
<p id="loi-noi-dung">Vui lòng viết nội dung chi tiết hơn.</p>
<textarea id="noi-dung-loi"
          name="noi-dung-loi"
          rows="6"
          required minlength="20" maxlength="1000"
          aria-invalid="true"
          aria-describedby="huong-dan-noi-dung loi-noi-dung"></textarea>
```

Ví dụ này thể hiện **trạng thái đang có lỗi**. Không gắn `aria-invalid="true"` cố định vào mọi form ngay từ đầu, vì khi người dùng nhập đúng mà thuộc tính vẫn ở đó, thông tin công bố sẽ sai.

## 13. Ví dụ HTML hoàn chỉnh, hoạt động cơ bản không cần JavaScript

Trang sau là một bài tập gửi phản hồi cho tài liệu HTML. Bạn có thể lưu thành `index.html` để kiểm tra hành vi nhập liệu, chọn radio, checkbox bắt buộc và kiểm tra độ dài trong trình duyệt. **Các đường dẫn `/gui-phan-hoi` là ví dụ**; cần có máy chủ xử lý nếu muốn gửi dữ liệu thật.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gửi phản hồi về bài học HTML</title>
  <style>
    * { box-sizing: border-box; }
    body {
      max-width: 52rem;
      margin: 0 auto;
      padding: 1rem;
      color: #222;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    label {
      display: block;
      margin-block-start: 0.75rem;
    }
    input, textarea, select, button { font: inherit; }
    input[type="text"],
    input[type="email"],
    textarea,
    select {
      box-sizing: border-box;
      display: block;
      width: 100%;
      max-width: 42rem;
      padding: 0.65rem;
      border: 1px solid #777;
      border-radius: 0.25rem;
    }
    textarea { min-height: 9rem; resize: vertical; }
    fieldset { margin-block: 1rem; }
    fieldset label { margin-block: 0.5rem; }
    button { padding: 0.65rem 1rem; }
    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Phản hồi về tài liệu HTML</h1>
    <p>
      Các trường có ghi “bắt buộc” cần được hoàn thành.
      Biểu mẫu có thể được sử dụng bằng bàn phím.
    </p>
  </header>

  <main>
    <form action="/gui-phan-hoi" method="post">
      <label for="ho-ten">Họ tên (bắt buộc)</label>
      <p id="huong-dan-ten">Từ 2 đến 60 đơn vị độ dài.</p>
      <input id="ho-ten"
             name="ho-ten"
             type="text"
             autocomplete="name"
             required minlength="2" maxlength="60"
             aria-describedby="huong-dan-ten">

      <label for="email">Email liên hệ (bắt buộc)</label>
      <input id="email"
             name="email"
             type="email"
             autocomplete="email"
             required>

      <label for="chu-de">Chủ đề phản hồi (bắt buộc)</label>
      <select id="chu-de" name="chu-de" required>
        <option value="" selected>-- Chọn chủ đề --</option>
        <option value="noi-dung">Nội dung bài học</option>
        <option value="vi-du">Ví dụ thực hành</option>
        <option value="khac">Khác</option>
      </select>

      <fieldset>
        <legend>Hình thức học (bắt buộc)</legend>
        <label>
          <input type="radio" name="hinh-thuc"
                 value="tu-hoc" required>
          Tự học
        </label>
        <label>
          <input type="radio" name="hinh-thuc"
                 value="co-huong-dan">
          Có người hướng dẫn
        </label>
      </fieldset>

      <label for="noi-dung">Nội dung phản hồi (bắt buộc)</label>
      <p id="mo-ta-gioi-han">
        Từ 20 đến 1000 đơn vị độ dài.
        Nêu vấn đề và kết quả mong đợi. Không gửi dữ liệu bí mật.
      </p>
      <textarea id="noi-dung"
                name="noi-dung"
                rows="7"
                cols="40"
                required
                minlength="20"
                maxlength="1000"
                aria-describedby="mo-ta-gioi-han"></textarea>

      <label>
        <input type="checkbox"
               name="da-doc"
               value="co"
               required>
        Tôi xác nhận đã đọc hướng dẫn gửi phản hồi (bắt buộc)
      </label>

      <button type="submit">Gửi phản hồi</button>
    </form>
  </main>
</body>
</html>
```

### Đọc form theo từng điều kiện

1. **Họ tên:** `required` yêu cầu giá trị; `minlength`/`maxlength` giới hạn độ dài được hỗ trợ cho input văn bản.
2. **Email:** `type="email"` có thêm kiểm tra cú pháp cơ bản, nhưng không xác minh sở hữu hộp thư.
3. **Chủ đề:** option `value=""` làm trạng thái giữ chỗ không thỏa mãn `required`.
4. **Hình thức học:** các radio cùng `name` tạo một nhóm; form cần một lựa chọn.
5. **Nội dung phản hồi:** textarea có hướng dẫn cố định, giới hạn cơ bản, chiều cao hợp lý trên màn hình nhỏ.
6. **Checkbox xác nhận:** yêu cầu chọn **chính checkbox này**; không dùng làm mẫu để ép chọn tất cả các tùy chọn trong một nhóm.
7. **Nút gửi:** `type="submit"` dùng hành vi HTML gốc; khi form chưa hợp lệ, trình duyệt có thể chặn gửi mà không cần JavaScript.

Nếu CSS không tải, các `label`, `fieldset`, `legend`, `select` và `textarea` vẫn có cấu trúc HTML. Nếu JavaScript không chạy, kiểm tra ràng buộc cơ bản và hành vi gửi theo form vẫn có thể hoạt động. Nếu máy chủ chưa có endpoint, yêu cầu sẽ không được xử lý thành công — đó là vấn đề triển khai phía máy chủ, không phải thiếu tính năng validation HTML.

## 14. Kiểm thử bằng DevTools và bàn phím

Trước khi kết luận biểu mẫu đã đúng, hãy thử **những dữ liệu nằm trên ranh giới**:

| Tình huống thử | Điều cần quan sát |
| --- | --- |
| Để trống họ tên và bấm Gửi | `required` ngăn lần gửi thông thường. |
| Gõ tên một đơn vị độ dài | `minlength="2"` có thể báo quá ngắn sau thao tác nhập. |
| Gõ tên đúng 2 đơn vị độ dài | Đạt ranh giới tối thiểu nếu không có ràng buộc khác. |
| Nhập văn bản dài quá `maxlength` bằng bàn phím | Trình duyệt có thể ngăn nhập thêm, tùy phương thức nhập. |
| Nhập chỉ dấu cách | Kiểm tra xem ràng buộc cơ bản có đủ đáp ứng yêu cầu nghiệp vụ không (thường là không). |
| Gõ emoji và dấu tiếng Việt | So sánh số đơn vị UTF-16 với số ký tự hiển thị. |
| Không chọn radio | Nhóm có thể không hợp lệ do `required`. |
| Không chọn checkbox xác nhận | Checkbox bắt buộc không hợp lệ. |
| Giữ option `value=""` trong `select required` | Form không thỏa mãn yêu cầu chọn. |
| Bật `novalidate` trong bản thử nghiệm | Phân biệt hành vi bỏ qua validation khỏi quy tắc gửi dữ liệu. |
| Tắt CSS/JS hoặc làm chậm mạng | Nhãn, hướng dẫn và điều khiển cốt lõi vẫn dùng được không? |

### Quan sát cờ validity

Trong Console trên trang ví dụ:

```js
const ten = document.querySelector("#ho-ten");
console.log({
  value: ten.value,
  valueMissing: ten.validity.valueMissing,
  tooShort: ten.validity.tooShort,
  tooLong: ten.validity.tooLong,
  valid: ten.validity.valid
});
```

Thử gõ `A`, rồi `An`, sau đó quan sát lại. Có thể dùng:

```js
const form = document.querySelector("form");
console.log(form.checkValidity());
```

`checkValidity()` không phải một lệnh gửi dữ liệu. Nó giúp quan sát trạng thái hiện tại. Khi form hợp lệ, người dùng vẫn cần kích hoạt nút gửi hoặc một cơ chế gửi thích hợp.

### Kiểm thử bàn phím và công nghệ hỗ trợ

Di chuyển bằng **Tab** qua các trường và nút gửi; dùng phím mũi tên trong nhóm radio, **Space** với checkbox và điều khiển được hỗ trợ. Kiểm tra:

- Nhãn có được đọc đúng khi focus vào trường?
- Hướng dẫn độ dài có được liên kết bằng `aria-describedby`?
- Khi báo lỗi, có chữ giải thích cụ thể chứ không chỉ màu đỏ?
- Có thể quay lại sửa trường mà không mất nội dung đã nhập?
- Trên điện thoại hoặc khi phóng to, trường có bị tràn hay bị lớp phủ che mất không?

Các tổ hợp phím cụ thể khác nhau theo trình duyệt, hệ điều hành và công nghệ hỗ trợ; cần thử trong môi trường mục tiêu thay vì chỉ suy luận từ giao diện.

## 15. Kiểm tra tại máy chủ và bảo vệ dữ liệu

**HTML validation là hỗ trợ người dùng, không phải ranh giới bảo mật.** Một người gửi yêu cầu có thể sửa DOM, dùng `form.submit()`, bật `novalidate`, hoặc gửi HTTP trực tiếp mà không dùng giao diện trang.

Phía máy chủ cần:

1. **Kiểm tra trường bắt buộc**: phân biệt khóa vắng mặt, chuỗi rỗng, chuỗi chỉ có dấu cách và giá trị hợp lệ.
2. **Kiểm tra độ dài theo quy tắc thống nhất**: biết ứng dụng muốn giới hạn UTF-16 code units, byte UTF-8, Unicode code points hay ký tự hiển thị.
3. **Kiểm tra cú pháp và nghiệp vụ**: email, mã định danh, giá trị lựa chọn, quyền thao tác và giới hạn số/ngày.
4. **Đặt giới hạn request và lưu trữ**: chặn payload quá lớn kể cả khi frontend có `maxlength`.
5. **Bảo vệ dữ liệu**: dùng HTTPS, kiểm soát truy cập, chống CSRF khi thích hợp, không lưu thông tin bí mật không cần thiết.
6. **Hiển thị lỗi an toàn**: escape dữ liệu người dùng theo ngữ cảnh đầu ra, không đưa trực tiếp vào HTML/JavaScript bằng nối chuỗi.
7. **Cho phép sửa và gửi lại**: trả hướng dẫn cụ thể, giữ những giá trị không nhạy cảm theo chính sách phù hợp để người dùng không phải nhập lại từ đầu.

Ví dụ, nếu yêu cầu “tên không chỉ gồm khoảng trắng” là bắt buộc, `required` cùng `minlength` chỉ kiểm tra **một phần** yêu cầu. Backend có thể kiểm tra chuỗi sau khi chuẩn hóa khoảng trắng theo quy định nghiệp vụ, nhưng phải tránh làm mất ý nghĩa của tên người dùng nhiều từ hoặc chữ viết đặc biệt.

Không nên tin `minlength="8"` là kiểm tra sức mạnh mật khẩu đầy đủ; một mật khẩu dài nhưng dễ đoán vẫn có thể không an toàn. Việc xác thực tài khoản và bảo vệ mật khẩu có yêu cầu độc lập với các ràng buộc HTML đơn giản.

## 16. Những lỗi thường gặp

| Lỗi hoặc hiểu nhầm | Hậu quả | Cách xử lý đúng |
| --- | --- | --- |
| Viết `required="false"` để tắt bắt buộc | Thuộc tính boolean vẫn được bật. | Bỏ thuộc tính hoặc đặt `.required = false` bằng JS khi thích hợp. |
| Chỉ có `minlength` nhưng mong ô luôn bắt buộc | Trường tùy chọn có thể bỏ trống. | Kết hợp `required` nếu muốn buộc nhập. |
| Dùng `maxlength="20"` để giới hạn số lượng ở 20 | `maxlength` không giới hạn giá trị số. | Dùng `min`/`max` và `step` trên loại điều khiển phù hợp. |
| Dùng `minlength`/`maxlength` trên `type="number"` | Không có hiệu lực độ dài như mong muốn. | Xét mục tiêu là giá trị số hay mã dạng chuỗi. |
| Nghĩ dấu cách không đạt `required` | Có thể chấp nhận dữ liệu rỗng về mặt ngữ nghĩa. | Bổ sung kiểm tra nội dung sau khi xử lý khoảng trắng. |
| Nghĩ `maxlength` đếm số chữ cái hiển thị | Sai với emoji, dấu tổ hợp và nhiều ký tự Unicode. | Hiểu quy tắc UTF-16, thiết kế bộ đếm phù hợp. |
| Cho `required` vào mọi checkbox khi chỉ cần chọn một | Buộc tất cả ô được chọn. | Kiểm tra nhóm theo nghiệp vụ, không lạm dụng required từng checkbox. |
| Bỏ `value=""` ở option giữ chỗ của select | Option có thể gửi văn bản thay vì được xem là giá trị rỗng. | Thiết kế option giữ chỗ có giá trị rỗng khi phù hợp. |
| Chỉ dùng `placeholder` để nói “bắt buộc” | Hướng dẫn có thể mất khi nhập. | Dùng `label` và hướng dẫn nhìn thấy, thêm `aria-describedby`. |
| Dùng `required` cho input `disabled` rồi mong form chặn gửi | Trường disabled không tham gia validation. | Xét trạng thái điều khiển và yêu cầu thực tế. |
| Nghĩ `novalidate` làm checkbox chưa chọn gửi giá trị | Nhầm validation với xây dựng dữ liệu. | Tách kiểm tra hợp lệ khỏi quy tắc successful controls. |
| Chỉ kiểm tra bằng JavaScript phía trình duyệt | Request thủ công có thể vượt qua. | Luôn xác minh đầu vào ở backend. |
| Dựa hoàn toàn vào viền đỏ khi có lỗi | Người không nhận biết màu không biết cần sửa gì. | Có thông báo lỗi bằng chữ và liên kết với trường. |
| Tự nối dữ liệu người dùng vào `innerHTML` khi hiển thị lỗi | Có thể biến văn bản nhập thành HTML không an toàn. | Escape theo ngữ cảnh hoặc dùng `textContent` cho văn bản thuần. |

## 17. Bài tập tự kiểm tra

### Bài 1: Dự đoán kết quả `required` và `minlength`

Một input văn bản có:

```html
<input type="text" name="ma" required minlength="4" maxlength="8">
```

Người dùng lần lượt thử: `""`, `"AB"`, `"ABCD"`, `"ABCDEFGH"`. Với các giá trị do người dùng nhập và không có ràng buộc khác, hãy xác định trường hợp nào không đạt bắt buộc, quá ngắn, đạt đúng ranh giới hoặc đạt giới hạn tối đa.

### Bài 2: Trường tùy chọn có độ dài tối thiểu

```html
<textarea name="ghi-chu" minlength="20" rows="4"></textarea>
```

Nếu người dùng bỏ trống, trường có bắt buộc nhập không? Nếu người dùng nhập 10 đơn vị độ dài, vấn đề phát sinh là gì? Bạn sẽ thay đổi gì nếu yêu cầu nghiệp vụ là **phải có ít nhất 20 đơn vị độ dài**?

### Bài 3: Checkbox, radio và select

Một form có ba checkbox `so-thich` (HTML, CSS, JavaScript), hai radio `hinh-thuc` (trực tuyến, trực tiếp) và một `select` bắt buộc có option giữ chỗ.

Hãy giải thích:

1. Nếu cần chọn **ít nhất một checkbox**, đặt `required` trên cả ba checkbox có đúng không?
2. Nếu cần chọn đúng một hình thức học, `required` nên được thiết kế như thế nào trên nhóm radio?
3. Option giữ chỗ cần có giá trị gì để `select required` không chấp nhận nó như một phương án thật?

### Bài 4: Giới hạn độ dài và số

Chọn cú pháp cho hai trường:

1. Mã người học dài tối đa 10 đơn vị độ dài, có thể bắt đầu bằng số 0.
2. Số lượng tài liệu đặt in là một số nguyên từ 1 đến 50.

Hãy giải thích tại sao không nên dùng `input type=number maxlength=10` cho cả hai.

### Bài 5: Độ dài Unicode

Một `textarea` có `maxlength="3"`. Hãy so sánh các chuỗi `"ABC"`, `"😀"` và `"A😀"` theo số đơn vị mã UTF-16. Chuỗi nào ở đúng giới hạn 3 đơn vị? Vì sao đếm “ký tự nhìn thấy” có thể gây hiểu nhầm?

### Bài 6: Luồng lưu bản nháp và xuất bản

Một biểu mẫu có `textarea required minlength="30"`, nút **Lưu bản nháp** dùng `formnovalidate` và nút **Xuất bản** không có thuộc tính đó. Người dùng nhập nội dung ngắn.

Hãy mô tả khác biệt khi kích hoạt hai nút. Máy chủ phải làm gì để ngăn người dùng xuất bản bằng cách gửi HTTP trực tiếp mà không qua trình duyệt?

### Bài 7: Tìm và sửa lỗi khả năng truy cập

```html
<textarea name="phan-hoi"
          placeholder="Bắt buộc, 20–200 ký tự"
          minlength="20"
          maxlength="200"></textarea>
```

Hãy bổ sung những gì còn thiếu để trường **thực sự bắt buộc**, có nhãn, hướng dẫn nhìn thấy và có thể được công nghệ hỗ trợ liên kết mô tả.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `""` không đạt `required`. `"AB"` có dữ liệu nhưng ngắn hơn 4. `"ABCD"` đạt đúng mức tối thiểu. `"ABCDEFGH"` đạt đúng mức tối đa 8. Các giá trị được xét theo độ dài do người dùng nhập.

**Bài 2:** Không có `required` nên trường tùy chọn có thể rỗng. Khi người dùng nhập 10 đơn vị độ dài, nó không đạt `minlength="20"` trong trường hợp kiểm tra áp dụng. Nếu nghiệp vụ bắt buộc, thêm `required` và hướng dẫn rõ ràng.

**Bài 3:** (1) Không: `required` trên cả ba checkbox buộc cả ba được chọn. Cần cơ chế xác minh điều kiện nhóm riêng và kiểm tra ở server. (2) Dùng radio cùng `name` và `required` thể hiện nhóm phải có một lựa chọn; có thể ghi nhất quán trên các thành viên. (3) Dùng option giữ chỗ với `value=""`, ví dụ `<option value="" selected>-- Chọn --</option>`.

**Bài 4:** Mã người học:

```html
<label for="ma">Mã người học</label>
<input id="ma" type="text" name="ma" maxlength="10">
```

Số lượng:

```html
<label for="so-luong">Số lượng</label>
<input id="so-luong" type="number" name="so-luong"
       min="1" max="50" step="1" required>
```

Mã định danh là chuỗi có thể cần giữ số 0 đầu; số lượng là giá trị số trong khoảng.

**Bài 5:** `"ABC"` dài 3 đơn vị mã; `"😀"` dài 2; `"A😀"` dài 3. Chuỗi `ABC` và `A😀` ở đúng ranh giới 3, mặc dù số ký tự hình ảnh nhìn thấy khác nhau.

**Bài 6:** Nút Lưu bản nháp có thể bỏ qua kiểm tra ràng buộc của trình duyệt; nút Xuất bản có thể bị chặn vì nội dung quá ngắn. Backend phải xác định hành động và **kiểm tra điều kiện xuất bản trên máy chủ**, không tin giá trị client hay `formnovalidate`.

**Bài 7:** Một cách sửa:

```html
<label for="phan-hoi">Phản hồi (bắt buộc)</label>
<p id="huong-dan-phan-hoi">
  Viết từ 20 đến 200 đơn vị độ dài.
</p>
<textarea id="phan-hoi"
          name="phan-hoi"
          rows="5"
          required
          minlength="20"
          maxlength="200"
          aria-describedby="huong-dan-phan-hoi"></textarea>
```

Nhãn vẫn hiện khi người dùng gõ; hướng dẫn được liên kết bằng `aria-describedby`; `required` thể hiện yêu cầu bắt buộc.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): mô hình ràng buộc, kiểm tra hợp lệ, thuộc tính điều khiển và gửi form.
- [MDN — Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation): tổng quan kiểm tra biểu mẫu và thông báo lỗi.
- [MDN — `required`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/required): các loại điều khiển áp dụng và tương tác với trạng thái.
- [MDN — `minlength`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/minlength): độ dài tối thiểu và phạm vi hỗ trợ.
- [MDN — `maxlength`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/maxlength): độ dài tối đa và đơn vị UTF-16.
- [W3C WAI — Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/): cách trình bày yêu cầu nhập liệu.
- [W3C WAI — Form Validation](https://www.w3.org/WAI/tutorials/forms/validation/): cách thông báo và gắn lỗi với trường.

## Ghi nhớ

- **`required`** yêu cầu trường có giá trị hoặc một lựa chọn; nó **không** tự xác minh ý nghĩa của nội dung và không tự loại dấu cách.
- **`minlength` và `maxlength`** là ràng buộc **độ dài văn bản** cho những điều khiển có hỗ trợ; `minlength` không tự buộc trường tùy chọn phải nhập.
- **Độ dài HTML dùng đơn vị mã UTF-16**; emoji và ký tự kết hợp có thể không tương ứng một-một với số ký tự người dùng nhìn thấy.
- Với giá trị số/ngày, dùng **`min`, `max`, `step`** thích hợp, không dùng `minlength`/`maxlength` để giới hạn giá trị số.
- Checkbox `required` buộc chọn chính ô đó; radio cùng tên tạo nhóm lựa chọn; `select required` cần phương án rỗng hợp lý nếu có placeholder.
- `disabled`, `readonly`, `novalidate` và `formnovalidate` ảnh hưởng khác nhau tới validation và việc gửi dữ liệu; không thể đánh đồng.
- Viết **nhãn và hướng dẫn nhìn thấy**, liên kết lỗi bằng ngữ nghĩa, và luôn **xác minh lại dữ liệu phía máy chủ**.

Thiết kế dữ liệu nhập tốt trong **WEB_HTML** là sự kết hợp giữa **ràng buộc đúng nghĩa**, lời hướng dẫn dễ hiểu và kiểm tra đáng tin cậy. Khi cấu trúc form, nhãn, nút gửi và yêu cầu cơ bản đã có trong HTML, người dùng vẫn thao tác được khi giao diện tải chậm hoặc JavaScript gặp lỗi; còn máy chủ chịu trách nhiệm cuối cùng về dữ liệu được chấp nhận.
