# `textarea` cho văn bản nhiều dòng

Trong chương **Điều khiển biểu mẫu** của học phần **WEB_HTML**, phần tử `<textarea>` dùng để người dùng **nhập hoặc chỉnh sửa văn bản thuần gồm nhiều dòng**: nội dung liên hệ, nhận xét, mô tả sự cố, yêu cầu hỗ trợ, câu trả lời tự luận hoặc phản hồi cho bài học. Nó là một điều khiển biểu mẫu HTML có sẵn hành vi bàn phím, quản lý focus, tham gia kiểm tra hợp lệ và gửi dữ liệu mà không phải tự xây dựng bằng JavaScript.

Tuy nhiên, `textarea` không chỉ là “`input` cao hơn”. Giá trị ban đầu của nó nằm **giữa thẻ mở và thẻ đóng**, không nằm trong `value="..."`. Thuộc tính `rows` và `cols` biểu thị kích thước gợi ý; các quy tắc `required`, `minlength`, `maxlength`, `disabled`, `readonly` và `wrap` ảnh hưởng đến cách người dùng nhập hoặc gửi dữ liệu. Một biểu mẫu đúng còn cần `label`, hướng dẫn dễ hiểu và phương án xử lý phía máy chủ.

Mục tiêu của **WEB_HTML** là tạo tài liệu đúng ngữ nghĩa, dễ tiếp cận, và hiểu cách trình duyệt phân tích HTML, tạo DOM, tải tài nguyên. Vì vậy bài học ưu tiên khả năng **nhập và gửi văn bản ngay cả khi CSS hoặc JavaScript không tải**, chứ không phụ thuộc vào một trình soạn thảo tùy biến.

Sau bài học, bạn có thể:

- Chọn `textarea` thay cho `input` khi cần văn bản nhiều dòng; phân biệt văn bản thuần với trình soạn thảo rich text.
- Tạo nhãn đúng, hướng dẫn nhập và thông báo giới hạn độ dài dễ tiếp cận.
- Viết giá trị ban đầu, đọc `.value`/`.defaultValue` và tránh sai lầm với `value` dưới dạng thuộc tính HTML.
- Sử dụng `rows`, `cols`, CSS responsive, `wrap` và xử lý xuống dòng khi gửi biểu mẫu.
- Phân biệt `required`, `minlength`, `maxlength`, `readonly`, `disabled` và cách chúng ảnh hưởng tới dữ liệu.
- Kiểm tra bằng `FormData`, DevTools và các tình huống bàn phím, màn hình nhỏ hoặc mạng lỗi.

## 1. Khi nào dùng `textarea`, khi nào dùng `input`?

Một biểu mẫu có thể cần các loại nội dung khác nhau:

| Nhu cầu | Phần tử phù hợp | Vì sao? |
| --- | --- | --- |
| Họ tên, mã xác nhận, tên ngắn | `<input type="text">` | Trường văn bản một dòng. |
| Email | `<input type="email">` | Có ý nghĩa địa chỉ email và hỗ trợ kiểm tra cú pháp cơ bản. |
| Tìm kiếm | `<input type="search">` | Điều khiển chuyên cho truy vấn tìm kiếm. |
| Nội dung liên hệ gồm nhiều câu | **`<textarea>`** | Cho phép nhập xuống dòng tự nhiên. |
| Mô tả chi tiết lỗi và các bước tái hiện | **`<textarea>`** | Người dùng có thể viết nhiều đoạn, nhiều dòng. |
| Chọn một trong vài lựa chọn có sẵn | `<select>`, radio | Không nên yêu cầu người dùng gõ lại lựa chọn chuẩn. |
| Soạn văn bản có định dạng đậm, bảng, liên kết | Trình biên tập rich text được thiết kế riêng khi thật sự cần | `textarea` lưu **văn bản thuần**, không tự tạo HTML có định dạng. |

Ví dụ `input` và `textarea` trong cùng một biểu mẫu:

```html
<form action="/lien-he" method="post">
  <label for="tieu-de">Tiêu đề yêu cầu</label>
  <input id="tieu-de" name="tieu-de" type="text" required>

  <label for="noi-dung">Mô tả chi tiết</label>
  <textarea id="noi-dung" name="noi-dung" rows="6" cols="40" required></textarea>

  <button type="submit">Gửi yêu cầu</button>
</form>
```

Phần tử `textarea` hỗ trợ **Enter để chèn dòng mới**; trong khi `input type="text"` là trường một dòng. Hai điều khiển đều cần `name` để có tên trường trong dữ liệu biểu mẫu gửi đi.

**Đường dẫn `/lien-he` chỉ dùng minh họa.** Để form thật sự xử lý yêu cầu, máy chủ cần endpoint tương ứng, xác minh dữ liệu đầu vào và trả kết quả dễ hiểu. Việc HTML hiển thị nút **Gửi** không có nghĩa hệ thống đã có dịch vụ tiếp nhận.

## 2. Cấu trúc tối thiểu và vai trò từng thuộc tính

Mẫu cơ bản:

```html
<label for="phan-hoi">Ý kiến của bạn</label>
<textarea
  id="phan-hoi"
  name="phan-hoi"
  rows="5"
  cols="40"></textarea>
```

| Thành phần | Vai trò |
| --- | --- |
| `<textarea> ... </textarea>` | Điều khiển soạn **văn bản thuần nhiều dòng**; cần cặp thẻ mở và đóng. |
| `id="phan-hoi"` | Định danh duy nhất trong trang để `label for`, CSS hoặc JavaScript trỏ đến. |
| `name="phan-hoi"` | Tên trường khi form gửi dữ liệu; `id` không tự thay cho `name`. |
| `rows="5"` | Gợi ý số hàng văn bản được hiển thị ban đầu. |
| `cols="40"` | Gợi ý chiều rộng tương ứng khoảng 40 cột ký tự; không phải giới hạn độ dài nội dung. |
| `<label for="phan-hoi">` | Nhãn có ý nghĩa, liên kết trực tiếp với điều khiển để người dùng biết cần nhập gì. |

Về mặt nội dung HTML, `textarea` thuộc nhóm phần tử có thể liên kết với biểu mẫu (*form-associated element*). Nó có thể đặt trong `form` hoặc liên kết đến một form ở nơi khác bằng thuộc tính `form`.

Trình duyệt không cần thư viện JavaScript để người dùng nhấp vào ô, nhập chữ, di chuyển con trỏ, chọn đoạn hoặc nhấn Enter. Nếu CSS bị lỗi, một `textarea` có nhãn vẫn hoạt động theo giao diện mặc định của trình duyệt.

### Không có `type="textarea"`

Đây là cú pháp sai mục đích:

```html
<!-- Không tạo trường nhiều dòng -->
<input type="textarea" name="noi-dung">
```

`textarea` là **một phần tử riêng**, không phải giá trị của thuộc tính `type` trên `input`. Trình duyệt xử lý `input` với giá trị `type` không được nhận biết theo quy tắc dự phòng của input, thường là một trường văn bản một dòng.

Hãy viết:

```html
<textarea name="noi-dung" rows="5"></textarea>
```

## 3. Giá trị ban đầu nằm giữa hai thẻ, không phải trong `value` HTML

Điểm khác biệt quan trọng nhất với `input`:

```html
<!-- Đúng: nội dung ban đầu ở giữa thẻ mở và đóng -->
<textarea name="mo-ta" rows="4">Tôi gặp lỗi khi lưu bài.</textarea>
```

So sánh:

```html
<!-- Không đúng cách đặt giá trị ban đầu cho textarea -->
<textarea name="mo-ta" value="Tôi gặp lỗi"></textarea>
```

Thuộc tính `value` không phải thuộc tính nội dung HTML dùng để đặt giá trị mặc định cho `textarea`. Nếu viết theo cách thứ hai, không nên kỳ vọng ô hiển thị “Tôi gặp lỗi” như nội dung nhập sẵn.

Tuy nhiên, **thuộc tính DOM `.value` có tồn tại trong JavaScript**:

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="ghi-chu">Dòng ban đầu</textarea>
```

```js
const area = document.querySelector("#ghi-chu");

console.log(area.value);        // Giá trị nhập hiện tại
console.log(area.defaultValue); // Giá trị mặc định

area.value = "Dòng 1\nDòng 2"; // Thay giá trị hiện tại
```

`.value` và `.defaultValue` phục vụ hai mục đích:

| Thuộc tính DOM | Ý nghĩa |
| --- | --- |
| `textarea.value` | Văn bản **hiện tại** mà người dùng hoặc script đang chỉnh sửa; đây thường là giá trị được xét khi gửi form. |
| `textarea.defaultValue` | Văn bản **mặc định** được biểu đạt bởi nội dung ban đầu của `textarea`; có vai trò khi đặt lại form. |
| `textarea.textContent` | Văn bản con của phần tử trong DOM; không nhất thiết cập nhật theo từng lần người dùng gõ vào ô. |

Ví dụ: người dùng sửa “Dòng ban đầu” thành “Đã kiểm tra”. Khi đó `.value` thay đổi, còn `.defaultValue` thường vẫn là “Dòng ban đầu”, trừ khi mã của bạn chủ động thay đổi giá trị mặc định.

### Nội dung ban đầu có thể nhiều dòng

```html
<textarea name="thong-tin" rows="5" cols="40">Bước 1: Mở trang bài học.
Bước 2: Chọn Lưu.
Bước 3: Kiểm tra thông báo kết quả.</textarea>
```

Các lần xuống dòng là **một phần của giá trị văn bản**. Để dự đoán chính xác nội dung mặc định, hãy kiểm tra vị trí dấu xuống dòng và khoảng trắng ngay trong mã nguồn.

HTML parser có một chi tiết đáng chú ý: **một ký tự xuống dòng ngay sau thẻ mở `<textarea>` được xử lý đặc biệt và có thể bị bỏ qua** khi phân tích HTML. Ngoài ra, khoảng trắng thụt lề bên trong cặp thẻ có thể trở thành một phần của văn bản mặc định.

```html
<!-- Dễ vô tình có dấu cách đầu dòng trong giá trị -->
<textarea name="ghi-chu">
    Nội dung thụt lề.
</textarea>
```

Nếu cần kiểm soát chính xác các ký tự ban đầu, đừng định dạng nội dung bên trong `textarea` như một khối HTML tùy tiện; thử kiểm tra `.defaultValue` và `.value` trong trình duyệt.

### Văn bản có ký tự giống HTML

`textarea` là điều khiển văn bản **thuần**, không phân tích các thẻ HTML bên trong thành phần tử con hiển thị:

```html
<textarea name="vi-du" rows="4">&lt;p&gt;Xin chào&lt;/p&gt;
&lt;strong&gt;Quan trọng&lt;/strong&gt;</textarea>
```

Khi người dùng xem ô, họ thấy chuỗi ký tự giống mã HTML, không thấy một đoạn văn hoặc chữ đậm. Khi tạo HTML từ dữ liệu người dùng ở phía máy chủ, **phải escape dữ liệu trong ngữ cảnh HTML thích hợp**, đặc biệt chuỗi có thể tạo thẻ đóng `</textarea>`; nếu không, dữ liệu không đáng tin có thể phá vỡ cấu trúc trang và dẫn tới lỗ hổng chèn mã.

Không chèn trực tiếp chuỗi người dùng vào nội dung HTML chưa được mã hóa. Với JavaScript, khi muốn cập nhật văn bản trong ô, đặt `textarea.value` phù hợp hơn việc ghép chuỗi HTML vào `innerHTML`.

## 4. `label`, hướng dẫn nhập và `placeholder`

Một điều khiển có ngữ nghĩa cần **nhãn rõ ràng và có thể xác định bằng chương trình**. Người dùng không nên phải đoán nội dung cần nhập chỉ từ vị trí trên màn hình.

```html
<label for="mo-ta-loi">Mô tả sự cố</label>
<p id="goi-y-loi">
  Cho biết điều bạn muốn làm, bước đã thực hiện
  và thông báo lỗi nếu có.
</p>
<textarea
  id="mo-ta-loi"
  name="mo-ta-loi"
  rows="6"
  cols="45"
  aria-describedby="goi-y-loi"></textarea>
```

Ở đây:

1. `label for="mo-ta-loi"` liên kết với `id="mo-ta-loi"`.
2. Đoạn `p` cung cấp **hướng dẫn nhìn thấy được**.
3. `aria-describedby` nối hướng dẫn với `textarea` để công nghệ hỗ trợ có thể công bố mô tả khi điều khiển nhận focus.
4. `name` xác định tên dữ liệu được gửi.

`aria-describedby` không thay thế `label`: nhãn trả lời **“Đây là trường gì?”**, mô tả trả lời **“Cần nhập như thế nào?”**.

### `placeholder` là gợi ý, không phải nhãn

```html
<label for="loi-nhan">Lời nhắn</label>
<textarea
  id="loi-nhan"
  name="loi-nhan"
  placeholder="Ví dụ: Tôi cần hỗ trợ mở bài học..."
  rows="5"></textarea>
```

`placeholder` thường xuất hiện khi ô chưa có nội dung, giúp đưa ví dụ ngắn. Khi người dùng bắt đầu nhập, gợi ý có thể biến mất; cách trình bày phụ thuộc trình duyệt. Vì vậy:

- **Không bỏ `label` rồi chỉ giữ `placeholder`.**
- Không đặt hướng dẫn quan trọng chỉ trong `placeholder`.
- Không viết `placeholder` như giá trị mặc định thật: nếu người dùng chưa nhập, văn bản placeholder **không được gửi**.
- Không đặt toàn bộ quy định dài trong placeholder; dùng đoạn văn mô tả ổn định.

Để tăng khả năng sử dụng, nhãn nên mô tả mục tiêu ngắn gọn: “Mô tả sự cố”, “Lời nhắn cho người nhận”, “Nội dung phản hồi”. Các nhãn chung như “Thông tin” hoặc “Nhập ở đây” ít giúp người đọc hiểu yêu cầu.

### Nhiều trường văn bản dài cùng một form

Một form đánh giá có thể hỏi cả **điểm tốt** lẫn **vấn đề cần cải thiện**. Mỗi `textarea` phải có `id`, `name` và nhãn riêng:

```html
<fieldset>
  <legend>Đánh giá bài học</legend>

  <label for="diem-tot">Điều hữu ích nhất</label>
  <textarea id="diem-tot" name="diem-tot" rows="4"></textarea>

  <label for="can-cai-thien">Điều cần cải thiện</label>
  <textarea id="can-cai-thien" name="can-cai-thien" rows="4"></textarea>
</fieldset>
```

`fieldset` và `legend` nhóm các điều khiển thuộc một chủ đề, còn từng `label` vẫn đặt tên cụ thể cho mỗi ô. Đừng dùng cùng một `id` cho hai `textarea`, vì điều đó phá vỡ quan hệ nhãn và có thể làm mã DOM chọn sai phần tử.

## 5. Kích thước: `rows`, `cols` và CSS responsive

`rows` và `cols` là **gợi ý kích thước hiển thị ban đầu**, không phải giới hạn số dòng hoặc số ký tự được phép nhập:

```html
<textarea name="nhat-ky" rows="6" cols="50"></textarea>
```

Người dùng vẫn có thể nhập hơn 6 dòng và dòng dài hơn 50 ký tự. Khi nội dung vượt khung, trình duyệt thường cho cuộn trong điều khiển hoặc thay đổi cách bọc dòng theo thiết lập.

| Thuộc tính | Có ý nghĩa gì? | Không có nghĩa gì? |
| --- | --- | --- |
| `rows="6"` | Gợi ý chiều cao khoảng 6 hàng văn bản. | Không cấm dòng thứ 7. |
| `cols="50"` | Gợi ý chiều rộng dựa trên khoảng 50 cột ký tự. | Không giới hạn giá trị ở 50 ký tự. |
| `maxlength="500"` | Giới hạn độ dài nhập theo quy tắc của textarea. | Không tự làm khung hiển thị có chiều rộng 500 ký tự. |
| CSS `width`/`min-height` | Điều chỉnh kích thước hiển thị. | Không quyết định số ký tự được gửi. |

Khi cần bố cục linh hoạt trên điện thoại:

```html
<label for="noi-dung">Nội dung phản hồi</label>
<textarea id="noi-dung" name="noi-dung"
          rows="7" cols="40"
          class="truong-dai"></textarea>
```

```css
.truong-dai {
  display: block;
  box-sizing: border-box;
  width: 100%;
  max-width: 42rem;
  min-height: 9rem;
  padding: 0.75rem;
  font: inherit;
  line-height: 1.5;
}
```

`box-sizing: border-box` tính padding và viền trong chiều rộng được đặt, giảm nguy cơ tràn khung. `font: inherit` giúp chữ trong điều khiển phù hợp với văn bản trang. Trên màn hình hẹp, `width: 100%` có thể cho ô co theo vùng chứa; `max-width` tránh ô quá rộng trên màn hình lớn.

### Có nên cho phép người dùng kéo thay đổi kích thước?

Trình duyệt thường cho phép thay đổi kích thước `textarea`, nhưng cách thể hiện khác nhau theo môi trường. CSS có thể giới hạn hướng kéo:

```css
textarea {
  resize: vertical;
}
```

`resize: vertical` thường cho phép người dùng tăng chiều cao mà không kéo ngang phá bố cục. Không vội dùng `resize: none` khi chưa có lý do vì người dùng có thể cần mở rộng vùng nhập để kiểm tra đoạn văn dài.

Nếu thiết kế yêu cầu ô tự nở theo nội dung, có thể nghiên cứu các tính năng CSS mới như `field-sizing: content` hoặc bổ sung JavaScript khi thật sự cần, **nhưng hãy kiểm tra hỗ trợ trình duyệt và luôn có kích thước cơ bản dùng được**. `rows` cùng CSS đơn giản vẫn là nền tảng tương thích tốt.

## 6. Xuống dòng hiển thị khác với xuống dòng trong dữ liệu gửi

`textarea` cho phép người dùng nhập nhiều dòng. Nhưng cần phân biệt:

1. **Xuống dòng thật:** người dùng nhấn Enter, tạo ký tự xuống dòng trong giá trị.
2. **Bọc dòng trực quan:** một dòng văn bản quá dài tự hiển thị thành hai dòng do chiều rộng ô; điều đó không nhất thiết chèn ký tự xuống dòng vào giá trị.

Ví dụ người dùng gõ một câu dài không nhấn Enter. Khi ô hẹp, câu có thể chia thành ba dòng trên màn hình, nhưng dữ liệu vẫn chứa **một dòng logic**.

Thuộc tính `wrap` điều khiển một phần hành vi này:

| Giá trị | Ý nghĩa |
| --- | --- |
| `wrap="soft"` | Mặc định: bọc dòng trực quan khi cần, nhưng không chủ động thêm các ngắt dòng do bọc mềm vào giá trị gửi. |
| `wrap="hard"` | Khi gửi biểu mẫu, trình duyệt bổ sung ngắt dòng do bọc theo chiều rộng quy định; cần khai báo `cols` để xác định số cột. |

Ví dụ:

```html
<label for="thong-diep">Thông điệp</label>
<textarea id="thong-diep"
          name="thong-diep"
          rows="5"
          cols="30"
          wrap="soft"></textarea>
```

Nếu cần hệ thống tự ngắt dòng theo số cột khi gửi:

```html
<textarea name="van-ban"
          rows="5"
          cols="30"
          wrap="hard"></textarea>
```

**Chỉ dùng `wrap="hard"` khi nghiệp vụ thật sự cần những ngắt dòng được chèn theo chiều rộng**; với nội dung như mô tả sự cố hoặc nhận xét, giữ các ngắt dòng do người dùng chủ động nhập thường dễ hiểu hơn.

### Chuẩn hóa ký tự xuống dòng

Trong DOM và JavaScript, các ký tự xuống dòng của `textarea.value` thường được chuẩn hóa thành `\n` (LF). Khi xây dựng dữ liệu để gửi, HTML có quy tắc chuẩn hóa xuống dòng, và trong các cách mã hóa form thông thường nó có thể được biểu diễn thành cặp `\r\n` (CRLF) trước khi mã hóa.

Ví dụ biểu diễn logic:

```text
Giá trị người dùng nhập:
Xin chào
Tôi cần hỗ trợ

Giá trị URL-encoded minh họa:
noi-dung=Xin+ch%C3%A0o%0D%0AT%C3%B4i+c%E1%BA%A7n+h%E1%BB%97+tr%E1%BB%A3
```

Điều đáng học ở đây là `%0D%0A` biểu diễn ngắt dòng CRLF trong URL-encoded; các byte khác có thể được mã hóa từ UTF-8. **Không nên tự chèn mã URL vào văn bản trước khi gửi bằng form thông thường**: trình duyệt sẽ thực hiện bước mã hóa. Máy chủ phải giải mã yêu cầu theo đúng `Content-Type` và mã hóa ký tự.

Đừng dùng `<br>` để biểu diễn Enter trong giá trị textarea; `<br>` là phần tử HTML và không phải ký tự xuống dòng văn bản thuần.

## 7. `required`, `minlength` và `maxlength`

Ba thuộc tính này giải quyết ba việc khác nhau:

```html
<label for="phan-hoi">Phản hồi chi tiết</label>
<textarea id="phan-hoi"
          name="phan-hoi"
          rows="6"
          cols="45"
          required
          minlength="15"
          maxlength="1000"></textarea>
```

| Thuộc tính | Quy tắc |
| --- | --- |
| `required` | Người dùng phải cung cấp giá trị không rỗng để form vượt kiểm tra bắt buộc theo hành vi HTML. |
| `minlength="15"` | Kiểm tra độ dài tối thiểu đối với nội dung người dùng nhập theo thuật toán của HTML. |
| `maxlength="1000"` | Đặt giới hạn độ dài tối đa cho nội dung được nhập qua điều khiển theo quy tắc HTML. |

Ví dụ `required` không tự bảo đảm ý kiến **có nghĩa**. Một chuỗi chỉ chứa dấu cách có thể không rỗng, nên nếu nghiệp vụ yêu cầu nội dung thực, cần xử lý `trim` và quy tắc phía máy chủ thích hợp.

### Độ dài không nhất thiết bằng số ký tự người nhìn thấy

Các phép đo độ dài của `textarea` trong HTML/JavaScript liên quan tới **đơn vị mã UTF-16**, nên một số ký tự Unicode, chẳng hạn emoji ngoài BMP, có thể chiếm nhiều đơn vị mã hơn số ký tự hình ảnh mà người dùng nhìn thấy.

```js
const area = document.querySelector("#phan-hoi");
console.log(area.value.length);
```

`area.value.length` là số **UTF-16 code units**, không phải bộ đếm từ, không phải số byte UTF-8, cũng không phải lúc nào bằng số *grapheme clusters* trên màn hình. Vì vậy khi hiển thị giới hạn “1000 ký tự”, nên hiểu rõ quy tắc đếm của hệ thống và kiểm thử nội dung tiếng Việt, dấu kết hợp, emoji.

### Constraint validation và giá trị đặt bằng script

Các giới hạn của trình duyệt là một lớp hỗ trợ người dùng, **không phải xác thực bảo mật**. Cần nhớ:

- `required` có thể chặn gửi form thông thường khi giá trị rỗng.
- Các ràng buộc `minlength`/`maxlength` có chi tiết về **thời điểm/nguồn thay đổi giá trị**, nên không nên giả định mọi thay đổi bằng script đều cho kết quả validation giống thao tác gõ của người dùng.
- Form có `novalidate`, nút có `formnovalidate`, hoặc lệnh gửi trực tiếp `form.submit()` có thể bỏ qua một phần quy trình validation phía trình duyệt.
- Backend phải xác minh nội dung và độ dài sau khi nhận yêu cầu; kẻ gửi yêu cầu không bắt buộc dùng giao diện HTML chính thức.

Nếu dữ liệu có quy tắc đặc biệt (ví dụ chỉ chấp nhận JSON hợp lệ), `textarea` không có thuộc tính `pattern` theo cách `input type=text` có. Bạn phải thiết kế hướng dẫn, kiểm tra bổ sung và thông báo lỗi phù hợp; không tự suy rằng thêm `pattern` lên `textarea` sẽ cung cấp kiểm tra biểu thức chính quy chuẩn.

### Thông báo giới hạn phải đọc được

```html
<label for="mo-ta">Mô tả yêu cầu</label>
<p id="quy-dinh-mo-ta">
  Bắt buộc; từ 15 đến 1000 đơn vị độ dài theo quy tắc biểu mẫu.
  Không nhập mật khẩu hoặc mã xác thực.
</p>
<textarea id="mo-ta"
          name="mo-ta"
          rows="6"
          required
          minlength="15"
          maxlength="1000"
          aria-describedby="quy-dinh-mo-ta"></textarea>
```

Không bắt người dùng đoán giới hạn chỉ từ việc trình duyệt ngừng cho nhập ở độ dài tối đa; thông báo điều kiện ngay trước khi nhập giúp họ viết nội dung phù hợp hơn.

## 8. `disabled` và `readonly`: đều không cho sửa như bình thường, nhưng khác khi gửi

Hai thuộc tính có tác động khác nhau tới tương tác và dữ liệu:

```html
<label for="nhan-xet-khoa">Nhận xét đang khóa</label>
<textarea id="nhan-xet-khoa" name="nhan-xet-khoa"
          readonly>Đã được duyệt.</textarea>

<label for="nhan-xet-tat">Nhận xét không áp dụng</label>
<textarea id="nhan-xet-tat" name="nhan-xet-tat"
          disabled>Không cần gửi trường này.</textarea>
```

| Tính chất | `readonly` | `disabled` |
| --- | --- | --- |
| Người dùng nhập/sửa bằng cách thông thường | Không | Không |
| Nhận focus bằng bàn phím | Thông thường có thể | Thông thường không |
| Có thể chọn/sao chép văn bản | Có thể, tùy giao diện | Có thể hạn chế tùy trình duyệt |
| Có được gửi nếu thuộc form, có `name` phù hợp? | **Có** | **Không** |
| Tham gia kiểm tra bắt buộc như trường đang nhập? | Không theo cách trường chỉnh sửa bình thường | Không |

Trong ví dụ, nếu chúng thuộc về form đang gửi:

```text
nhan-xet-khoa = Đã được duyệt.
```

`nhan-xet-tat` không tạo mục dữ liệu do `disabled`. Tuy nhiên, **`readonly` không bảo vệ giá trị trước kẻ sửa yêu cầu HTTP** và `disabled` cũng không phải cơ chế phân quyền: máy chủ phải xác minh dữ liệu quan trọng.

Với một `fieldset disabled`, các điều khiển hậu duệ bị ảnh hưởng theo quy tắc HTML (có ngoại lệ liên quan tới `legend` đầu tiên). Một `textarea` không ghi `disabled` trực tiếp vẫn có thể bị vô hiệu hóa vì nằm trong fieldset như vậy.

### Phần tử chỉ hiển thị văn bản có nhất thiết phải là textarea readonly?

Không. Nếu người dùng **không cần chỉnh sửa hay gửi giá trị trường này**, một đoạn `<p>`, `<pre>` hoặc phần tử nội dung khác có thể phù hợp và ít gây hiểu lầm hơn. Dùng `textarea readonly` khi việc hiển thị văn bản như nội dung biểu mẫu và khả năng chọn/sao chép hoặc gửi giá trị là mục tiêu thật sự.

## 9. `name`, `form` và các trường hợp không có dữ liệu

Giống nhiều điều khiển form khác, `textarea` cần **tên gửi dữ liệu**. Ví dụ:

```html
<form action="/ghi-nhan" method="post">
  <label for="van-ban">Nội dung</label>
  <textarea id="van-ban" name="van-ban"></textarea>
  <button type="submit">Gửi</button>
</form>
```

Nếu người dùng không nhập và không có `required`, trường có `name` hợp lệ và không bị disabled thường có thể tạo:

```text
van-ban = ""
```

Tức là **mục dữ liệu có mặt nhưng giá trị rỗng**. Điều này khác với `textarea` bị disabled hoặc không có `name`, khi mục dữ liệu thường **không xuất hiện**.

| Tình trạng của `textarea` | Kết quả dự đoán khi gửi form |
| --- | --- |
| Có `name="ghi-chu"`, rỗng, không disabled | Có mục `ghi-chu` với giá trị rỗng, nếu không bị validation chặn. |
| Có `name="ghi-chu"`, nhập “Xin chào” | Có mục `ghi-chu=Xin chào`. |
| Có `name="ghi-chu"`, `disabled` | Không có mục `ghi-chu`. |
| Có `id="ghi-chu"` nhưng thiếu `name` | Không tạo mục `ghi-chu` chỉ từ `id`. |
| Có `name="ghi-chu"`, `readonly` | Vẫn có mục với giá trị hiện tại. |
| Có `required` và rỗng | Lần gửi thông thường bị chặn bởi constraint validation; không có yêu cầu gửi thành công. |

### `textarea` nằm ngoài thẻ `form` nhưng vẫn thuộc form

```html
<form id="form-phan-hoi" action="/phan-hoi" method="post">
  <button type="submit">Gửi phản hồi</button>
</form>

<label for="noi-dung-ngoai">Nội dung phản hồi</label>
<textarea
  id="noi-dung-ngoai"
  name="noi-dung"
  form="form-phan-hoi"
  rows="5"></textarea>
```

Thuộc tính `form="form-phan-hoi"` trỏ tới `id` của form sở hữu, nên textarea vẫn có thể tham gia dữ liệu của form đó, dù không lồng trực tiếp trong phần tử `form`.

Đây là tính năng có chủ đích; không nên dùng để tạo bố cục rối khó theo dõi. Khi có thể, đặt điều khiển cùng khu vực với nhãn, hướng dẫn và nút gửi để người dùng hiểu luồng tương tác.

## 10. Tương tác bàn phím và các thuộc tính hỗ trợ nhập

`textarea` là điều khiển đa dòng gốc, nên người dùng có thể:

- Nhấn **Tab** để chuyển focus theo thứ tự điều hướng của trang.
- Nhấn **Enter** trong `textarea` để xuống dòng, khác với hành vi gửi form ngầm có thể xảy ra trong một số trường `input` một dòng.
- Dùng phím mũi tên, Home/End và tổ hợp chọn văn bản theo quy tắc của thiết bị/trình duyệt.
- Dán, cắt, sao chép và dùng công cụ nhập liệu của hệ điều hành.

Không cần chặn phím Enter bằng script chỉ để khiến textarea “giống input”. Nếu ứng dụng muốn tổ hợp **Ctrl+Enter** để gửi, đó là tính năng bổ sung cần thiết kế thông báo và kiểm thử; người dùng vẫn phải có nút gửi HTML thật, sử dụng được bằng bàn phím và không cần JavaScript.

### `autocomplete`, `spellcheck` và `inputmode`

Ví dụ:

```html
<label for="yeu-cau">Nội dung yêu cầu</label>
<textarea id="yeu-cau"
          name="yeu-cau"
          rows="5"
          autocomplete="off"
          spellcheck="true"></textarea>
```

Một số thuộc tính giúp **gợi ý hành vi nhập**, nhưng kết quả tùy trình duyệt và thiết bị:

| Thuộc tính | Vai trò |
| --- | --- |
| `autocomplete` | Đưa ra chỉ dẫn liên quan đến điền lại giá trị hoặc xử lý tự động; không bảo đảm mọi trình duyệt đều tuân theo tuyệt đối. |
| `spellcheck="true"` / `"false"` | Gợi ý bật/tắt kiểm tra chính tả; không thay thế kiểm tra nội dung nghiệp vụ. |
| `inputmode` | Gợi ý loại bàn phím ảo, chủ yếu hữu ích trên thiết bị cảm ứng. |
| `dir="auto"` | Cho trình duyệt xác định hướng văn bản phù hợp khi có nội dung nhiều ngôn ngữ hoặc chữ viết từ phải sang trái. |
| `autofocus` | Yêu cầu focus ngay khi tải trang; cần cân nhắc vì có thể làm người dùng công nghệ hỗ trợ bị chuyển vị trí ngoài ý muốn. |

Với ứng dụng tiếng Việt, thường chỉ cần nhãn rõ ràng và hành vi nhập mặc định. Không tắt kiểm tra chính tả hoặc tính năng hỗ trợ nhập chỉ vì muốn giao diện trông giống nhau trên mọi thiết bị. Các tùy chọn nâng cao cần được kiểm thử với ngôn ngữ và nền tảng mục tiêu.

## 11. Form hoàn chỉnh: mô tả sự cố có thể gửi khi JavaScript bị lỗi

Mẫu dưới đây thể hiện một biểu mẫu hỗ trợ với `textarea` nhiều dòng. Bạn có thể lưu thành `index.html` và mở trong trình duyệt để thử thao tác nhập, kiểm tra nhãn, giới hạn độ dài và phóng to giao diện. **Để gửi yêu cầu thực**, cần máy chủ xử lý `/ho-tro`; mã HTML không tự tạo một hệ thống tiếp nhận.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gửi yêu cầu hỗ trợ</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 50rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    label {
      display: block;
      font-weight: 600;
      margin-top: 1rem;
    }

    input, textarea, button {
      font: inherit;
    }

    input, textarea {
      display: block;
      box-sizing: border-box;
      width: 100%;
      max-width: 42rem;
      padding: 0.65rem;
      border: 1px solid #777;
      border-radius: 0.3rem;
    }

    textarea {
      min-height: 10rem;
      resize: vertical;
      line-height: 1.5;
    }

    button { margin-top: 1rem; padding: 0.6rem 1rem; }

    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Liên hệ bộ phận hỗ trợ</h1>
    <p>
      Mô tả sự cố bạn gặp khi sử dụng tài liệu HTML.
      Không gửi mật khẩu hoặc mã đăng nhập.
    </p>
  </header>

  <main>
    <form action="/ho-tro" method="post" accept-charset="UTF-8">
      <label for="chu-de">Chủ đề</label>
      <input id="chu-de"
             name="chu-de"
             type="text"
             maxlength="100"
             required>

      <label for="chi-tiet">Mô tả chi tiết</label>
      <p id="huong-dan-chi-tiet">
        Bắt buộc. Viết ít nhất 15 và tối đa 1500 đơn vị độ dài.
        Hãy nêu điều đã thực hiện và thông báo lỗi nếu có.
      </p>
      <textarea
        id="chi-tiet"
        name="chi-tiet"
        rows="8"
        cols="45"
        required
        minlength="15"
        maxlength="1500"
        aria-describedby="huong-dan-chi-tiet"
        placeholder="Ví dụ: Tôi mở bài học nhưng nút Lưu không phản hồi..."></textarea>

      <label for="ket-qua-mong-doi">Kết quả mong đợi (không bắt buộc)</label>
      <textarea
        id="ket-qua-mong-doi"
        name="ket-qua-mong-doi"
        rows="4"
        cols="45"></textarea>

      <button type="submit">Gửi yêu cầu hỗ trợ</button>
    </form>
  </main>
</body>
</html>
```

Phân tích mẫu:

1. Các trường có **`label`**, `id` và `name` riêng; người dùng biết từng ô dùng để làm gì.
2. Nội dung hướng dẫn `aria-describedby` luôn nằm trong HTML, không mất khi người dùng bắt đầu gõ như placeholder.
3. `rows`/`cols` cung cấp kích thước cơ sở; CSS tạo chiều rộng co theo màn hình và cho phép kéo tăng chiều cao.
4. `required`/`minlength`/`maxlength` giúp kiểm tra cơ bản ở trình duyệt; máy chủ vẫn cần kiểm tra độ dài và nội dung theo nghiệp vụ.
5. `method="post"` phù hợp hơn GET cho mô tả có thể dài hoặc chứa thông tin cá nhân, dù **POST không tự bảo mật dữ liệu** nếu không dùng HTTPS, kiểm soát truy cập và quy trình lưu trữ phù hợp.
6. Không cần JavaScript để `textarea` nhập văn bản và nút `submit` hoạt động theo HTML gốc. Điều kiện duy nhất để hoàn tất gửi thật là có endpoint xử lý và mạng hoạt động.

Nếu CSS chưa tải, trình duyệt vẫn hiển thị tiêu đề, nhãn và ô nhập. Nếu tài nguyên hình ảnh khác trên trang không tải, điều đó không nên chặn người dùng gửi nội dung. Một ứng dụng dùng JavaScript để làm đẹp biểu mẫu cũng cần giữ nguyên khả năng đọc và nhập liệu cơ bản.

## 12. Dùng `FormData` để kiểm tra dữ liệu hiện tại

Giả sử form có:

```html
<form id="bieu-mau" action="/ghi-nhan" method="post">
  <label for="nhan-xet">Nhận xét</label>
  <textarea id="nhan-xet" name="nhan-xet" rows="4">Dòng 1
Dòng 2</textarea>
  <button type="submit" name="hanh-dong" value="gui">Gửi</button>
</form>
```

Mở DevTools Console rồi thử:

```js
const form = document.querySelector("#bieu-mau");
const area = document.querySelector("#nhan-xet");

console.log(area.value);        // Giá trị hiện tại, có thể có \n
console.log(area.defaultValue); // Giá trị mặc định

const data = new FormData(form);
console.log(data.get("nhan-xet"));
```

`FormData.get("nhan-xet")` trả lại giá trị của mục có tên `nhan-xet` khi nó tồn tại. `new FormData(form)` **không tự giả định một nút submit đã được bấm**, nên không nên đòi hỏi mục `hanh-dong=gui` phải có trong đoạn thử này. Khi kiểm tra một lần gửi có nút xác định, trong môi trường hỗ trợ có thể dùng `new FormData(form, submitter)`.

### Kiểm tra khác biệt giữa trường rỗng, disabled và thiếu name

```html
<form id="mau-thu" action="/ghi-nhan" method="post">
  <label for="a">Trường A (rỗng)</label>
  <textarea id="a" name="a"></textarea>

  <label for="b">Trường B (disabled)</label>
  <textarea id="b" name="b" disabled>Không gửi</textarea>

  <label for="c">Trường C (thiếu name)</label>
  <textarea id="c">Không có tên gửi</textarea>
</form>
```

```js
const f = document.querySelector("#mau-thu");
console.log([...new FormData(f).entries()]);
// Dự kiến: [["a", ""]]
```

Lưu ý form này **không có nút gửi** vì chỉ nhằm quan sát `FormData`; việc tạo một đối tượng `FormData` không yêu cầu phải có nút submit. Trong ứng dụng thật, có thể thêm nút rõ ràng và endpoint phù hợp.

### Đếm ký tự bằng JavaScript chỉ là cải tiến bổ sung

Nếu muốn hiển thị bộ đếm:

```html
<label for="noi-dung-dem">Phản hồi</label>
<p id="gioi-han-dem">Tối đa 500 đơn vị độ dài.</p>
<textarea id="noi-dung-dem"
          name="noi-dung-dem"
          maxlength="500"
          rows="5"
          aria-describedby="gioi-han-dem bo-dem"></textarea>
<p id="bo-dem">Đã nhập: 0 / 500</p>
```

```js
const area = document.querySelector("#noi-dung-dem");
const boDem = document.querySelector("#bo-dem");

function capNhatDem() {
  boDem.textContent = "Đã nhập: " + area.value.length + " / 500";
}

area.addEventListener("input", capNhatDem);
capNhatDem();
```

Bộ đếm dùng `value.length` (UTF-16 code units), gần với cách giới hạn của điều khiển. Không cần tự tạo bộ đếm để `maxlength` hoạt động; nếu script lỗi, thông tin “Tối đa 500 đơn vị độ dài” vẫn hiện trong HTML. Với bộ đếm cập nhật liên tục, tránh thiết lập vùng `aria-live` phát thông báo cho **mọi phím gõ**, vì có thể làm người dùng trình đọc màn hình bị ngắt lời liên tiếp.

## 13. Bảo mật, quyền riêng tư và xử lý ở máy chủ

`textarea` tiếp nhận **văn bản do người dùng kiểm soát**. Việc có `maxlength` và `required` trong HTML không khiến dữ liệu trở nên an toàn hoặc đáng tin.

Những điều nên thực hiện khi tích hợp:

- **Xác minh phía máy chủ:** độ dài, nội dung bắt buộc, quy tắc kinh doanh và định dạng được cho phép; không giả định người gửi luôn dùng form chính thức.
- **Escape khi hiển thị lại:** khi đưa nội dung người dùng vào HTML, phải mã hóa ký tự theo **đúng ngữ cảnh đầu ra**; không nối thẳng dữ liệu vào HTML hoặc script.
- **Không coi văn bản là HTML đáng tin:** một đoạn có `<script>` hoặc `</textarea>` do người dùng nhập vẫn chỉ là văn bản ở bước tiếp nhận; nếu render sai cách, nó có thể trở thành mã HTML gây hại.
- **Chống CSRF và kiểm soát quyền:** với thao tác thay đổi dữ liệu, ứng dụng cần các biện pháp xác thực và chống giả mạo yêu cầu thích hợp; HTML form không tự xử lý toàn bộ.
- **Giới hạn kích thước thực tế:** phía backend có thể cần giới hạn số byte, tốc độ gửi và dung lượng lưu trữ, không chỉ đếm `value.length`.
- **Bảo vệ nội dung nhạy cảm:** không yêu cầu người dùng dán mật khẩu, token, dữ liệu thanh toán hoặc thông tin cá nhân không cần thiết vào mô tả sự cố; cung cấp hướng dẫn loại bỏ dữ liệu bí mật.
- **Dùng HTTPS** cho form thực tế và chính sách lưu giữ/xóa dữ liệu phù hợp.

Ví dụ sai khi hiển thị nội dung do người dùng nhập:

```js
// Không dùng với dữ liệu chưa được xử lý an toàn.
ketQua.innerHTML = noiDungNguoiDung;
```

Khi chỉ cần hiển thị **văn bản thuần**, một hướng an toàn hơn là:

```js
ketQua.textContent = noiDungNguoiDung;
```

`textContent` giúp hiển thị dữ liệu như chữ thay vì phân tích thành thẻ HTML. Nếu ứng dụng có yêu cầu rich text, cần một quy trình cho phép/sanitization phù hợp, không mở quyền chèn HTML tùy ý chỉ vì nguồn ban đầu là `textarea`.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai hoặc chưa phù hợp | Cách sửa |
| --- | --- | --- |
| Viết `<input type="textarea">` | `textarea` là phần tử độc lập, không phải loại input. | Dùng `<textarea>...</textarea>`. |
| Viết `<textarea value="Xin chào">` để đặt nội dung ban đầu | Không phải cú pháp giá trị mặc định của textarea. | Đặt văn bản **giữa hai thẻ** hoặc dùng `.value` trong JS khi cần. |
| Chỉ dùng `placeholder` mà không có `label` | Gợi ý có thể biến mất, người dùng thiếu tên trường rõ ràng. | Thêm `label for` và `id` tương ứng. |
| Chỉ đặt `id`, quên `name` | Trường có thể nhập bình thường nhưng không có tên trong dữ liệu gửi. | Thêm `name` phù hợp. |
| Nhầm `rows="3"` là giới hạn tối đa ba dòng | `rows` chỉ điều chỉnh kích thước ban đầu. | Dùng điều kiện nghiệp vụ/validation nếu cần giới hạn nội dung. |
| Nhầm `cols="40"` là chỉ được gửi 40 ký tự | `cols` không phải maxlength. | Dùng `maxlength` cho giới hạn độ dài nếu thích hợp. |
| Nghĩ bọc dòng do CSS sẽ thêm ký tự Enter | Xuống dòng nhìn thấy không nhất thiết là xuống dòng dữ liệu. | Phân biệt soft wrap với ngắt dòng thật, xét `wrap` khi cần. |
| Dùng `wrap="hard"` không hiểu tác động gửi dữ liệu | Có thể thêm ngắt dòng không phải do người dùng nhấn Enter. | Dùng `soft` mặc định nếu không cần bọc cứng khi submit. |
| Dùng `disabled` rồi mong giá trị được gửi | Disabled loại điều khiển khỏi dữ liệu gửi. | Dùng `readonly` nếu muốn không sửa nhưng vẫn gửi và loại control có hỗ trợ. |
| Dùng `readonly` để “bảo vệ” dữ liệu | Người dùng vẫn có thể thay đổi yêu cầu gửi ngoài trình duyệt. | Kiểm tra ở máy chủ, không tin dữ liệu client. |
| Dùng `pattern` để xác minh regex cho textarea | `pattern` không phải ràng buộc có hiệu lực chuẩn của textarea. | Kiểm tra phù hợp bằng server-side hoặc validation JS bổ sung. |
| Dùng `innerHTML` để chèn nguyên văn người dùng nhập | Dữ liệu có thể bị diễn giải thành HTML nguy hiểm. | Dùng `textContent` khi hiển thị chữ, escape theo ngữ cảnh khi render. |
| Không kiểm thử với Enter, emoji và dấu tiếng Việt | Lỗi dòng mới/đếm độ dài có thể xuất hiện. | Thử nhiều dòng, Unicode, giới hạn độ dài và giá trị rỗng. |
| Chỉ đưa lỗi gửi trong script hoặc ảnh | Khi JS/ảnh lỗi, người dùng không biết cách sửa. | Trả lỗi và hướng dẫn bằng chữ, gắn với trường tương ứng. |

## 15. Bài tập tự kiểm tra

### Bài 1: Chọn `input` hay `textarea`

Cho bốn yêu cầu:

1. Nhập mã bài học gồm 8 ký tự.
2. Nhập báo cáo sự cố gồm các bước đã làm, kết quả mong đợi và kết quả thực tế.
3. Nhập địa chỉ email.
4. Viết phản hồi tự luận 200–500 ký tự.

Hãy chọn điều khiển thích hợp cho từng mục và giải thích vì sao.

### Bài 2: Sửa giá trị ban đầu

Đoạn HTML:

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="ghi-chu"
          value="Tôi đã kiểm tra bước 1"
          rows="4"></textarea>
```

Hãy sửa để khi tải trang, nội dung “Tôi đã kiểm tra bước 1” thực sự có trong ô. Phân biệt HTML ban đầu với `textarea.value` khi người dùng thay đổi nội dung.

### Bài 3: Dự đoán dữ liệu được gửi

```html
<form action="/ghi-nhan" method="post">
  <label for="a">A</label>
  <textarea id="a" name="a"></textarea>

  <label for="b">B</label>
  <textarea id="b" name="b" readonly>Đã duyệt</textarea>

  <label for="c">C</label>
  <textarea id="c" name="c" disabled>Không áp dụng</textarea>

  <label for="d">D</label>
  <textarea id="d">Không có name</textarea>

  <button type="submit">Gửi</button>
</form>
```

Giả sử không có ràng buộc khác và người dùng không sửa dữ liệu. Hãy liệt kê **mọi cặp tên–giá trị** do form tạo.

### Bài 4: Phân biệt xuống dòng thật và soft wrap

Người dùng nhập một đoạn dài liên tục vào `<textarea rows="3" cols="20" wrap="soft">`. Trên màn hình, đoạn đó hiển thị thành bốn dòng dù người dùng **chưa nhấn Enter**.

1. Giá trị gửi có chắc chứa bốn dòng không?
2. Nếu thay bằng `wrap="hard"` và khai báo `cols="20"`, điều gì có thể thay đổi khi form được gửi?
3. Để giữ nguyên các ngắt dòng người dùng chủ động nhập, lựa chọn nào thường phù hợp hơn?

### Bài 5: Tạo trường phản hồi có nhãn và hướng dẫn

Viết `textarea` tên `noi-dung`, bắt buộc, từ 20 đến 800 đơn vị độ dài, hiển thị ban đầu khoảng 6 dòng. Đặt nhãn “Nội dung phản hồi”, một đoạn hướng dẫn nhìn thấy được và liên kết đoạn ấy bằng `aria-describedby`. Không dùng placeholder thay nhãn.

### Bài 6: Kiểm tra độ dài và tính an toàn

Một người dùng nhập chuỗi có chứa `<strong>Chào</strong>` và một emoji vào textarea. Một nhóm phát triển muốn đưa toàn bộ giá trị vào `innerHTML` của một thẻ `div` để hiển thị kết quả, đồng thời dùng `maxlength` làm bằng chứng rằng chuỗi an toàn.

Hãy chỉ ra các vấn đề và đề xuất cách hiển thị văn bản thuần an toàn hơn. Giải thích vì sao `.length` không phải lúc nào bằng số ký tự người dùng nhìn thấy.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) `input type="text"` với giới hạn khi cần; (2) `textarea` vì nhiều câu/dòng; (3) `input type="email"`; (4) `textarea` vì nội dung tự luận nhiều dòng và có thể cần `minlength`/`maxlength`.

**Bài 2:** Ví dụ đúng:

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="ghi-chu" rows="4">Tôi đã kiểm tra bước 1</textarea>
```

Khi người dùng chỉnh sửa, `.value` thể hiện giá trị hiện tại; giá trị ban đầu có thể được đọc qua `.defaultValue`.

**Bài 3:** `a=""` (có mục nhưng rỗng) và `b="Đã duyệt"`. Không có `c` vì disabled; không có `d` vì thiếu `name`. Nút Gửi không có `name` nên không thêm một cặp tên–giá trị riêng.

**Bài 4:** (1) Không; soft wrap là bọc dòng trực quan, không tự chèn newline cho các chỗ bọc mềm; (2) hard wrap có thể thêm ngắt dòng khi tạo dữ liệu gửi dựa theo `cols`; (3) `soft` mặc định thường phù hợp cho nhận xét tự do.

**Bài 5:** Một lời giải:

```html
<label for="noi-dung">Nội dung phản hồi</label>
<p id="huong-dan">Bắt buộc. Từ 20 đến 800 đơn vị độ dài.</p>
<textarea id="noi-dung" name="noi-dung"
          rows="6" cols="40"
          minlength="20" maxlength="800" required
          aria-describedby="huong-dan"></textarea>
```

**Bài 6:** Không được đưa dữ liệu người dùng chưa được xử lý vào `innerHTML`; chuỗi dạng thẻ có thể bị hiểu là HTML thay vì văn bản, tạo rủi ro chèn mã. Khi chỉ muốn hiển thị nguyên văn, dùng `ketQua.textContent = area.value`. `maxlength` chỉ giới hạn độ dài nhập theo quy tắc của điều khiển, không xác minh độ an toàn. `.value.length` đếm đơn vị mã UTF-16 nên emoji hoặc một số tổ hợp Unicode có thể không tương ứng 1–1 với ký tự hiển thị.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — The textarea element](https://html.spec.whatwg.org/multipage/form-elements.html#the-textarea-element): mô hình nội dung, thuộc tính, giá trị và xử lý xuống dòng.
- [MDN — `<textarea>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/textarea): ví dụ, thuộc tính và hành vi trình duyệt.
- [MDN — `HTMLTextAreaElement`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement): `.value`, `.defaultValue` và các API liên quan.
- [W3C WAI — Form Labels](https://www.w3.org/WAI/tutorials/forms/labels/): gắn nhãn cho điều khiển biểu mẫu.
- [W3C WAI — Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/): hướng dẫn nhập, yêu cầu bắt buộc và thông báo lỗi.

## Ghi nhớ

- **`textarea` dành cho văn bản thuần nhiều dòng**; không phải `<input type="textarea">` và không tự hỗ trợ định dạng rich text.
- **Giá trị mặc định đặt giữa hai thẻ**. Trong JavaScript, `.value` là giá trị hiện tại; `.defaultValue` là giá trị mặc định.
- **`label` cho biết tên trường**, `aria-describedby` kết nối hướng dẫn; `placeholder` chỉ là gợi ý và không thay cho nhãn.
- **`rows` và `cols` gợi ý kích thước**, `maxlength`/ `minlength` giới hạn/kiểm tra độ dài; bọc dòng mềm khác với ngắt dòng thật, còn `wrap="hard"` có thể ảnh hưởng dữ liệu gửi.
- **`disabled` không gửi**, còn `readonly` thường vẫn gửi; `name` cần để tạo mục dữ liệu và `id` không thay thế được.
- Giữ form hoạt động theo HTML gốc, kiểm tra dữ liệu ở máy chủ, hiển thị dữ liệu người dùng dưới dạng văn bản an toàn và thử nghiệm khi CSS/JavaScript/mạng không ổn định.

Một trường `textarea` được thiết kế tốt giúp người dùng diễn đạt nội dung đầy đủ mà không phải phụ thuộc vào trình soạn thảo phức tạp. Khi nhãn rõ ràng, hành vi xuống dòng đúng kỳ vọng, dữ liệu được xử lý an toàn và biểu mẫu vẫn dùng được trong điều kiện tải chậm, trang **WEB_HTML** đáp ứng tốt cả yêu cầu ngữ nghĩa lẫn khả năng tiếp cận.
