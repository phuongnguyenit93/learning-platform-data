# Xác định trường nào được gửi khi có checkbox chưa chọn, trường bị vô hiệu hóa và nhiều nút submit

Trong chương **Nền tảng biểu mẫu** của học phần **WEB_HTML**, chúng ta cần phân biệt hai câu hỏi:

1. **Trên trang có những điều khiển nào?** — Câu trả lời nằm ở cấu trúc HTML và DOM.
2. **Khi gửi biểu mẫu, trình duyệt tạo ra những cặp tên–giá trị nào?** — Câu trả lời phụ thuộc vào thuộc tính `name`, trạng thái của điều khiển, loại điều khiển và **nút nào kích hoạt việc gửi**.

Hai tập này **không giống nhau**. Một checkbox hiển thị bình thường nhưng chưa chọn sẽ không có cặp dữ liệu tương ứng. Một ô nhập có giá trị nhưng `disabled` cũng không được gửi. Khi form có nút **Xem trước** và **Lưu**, tên và giá trị của nút thực sự kích hoạt thường giúp máy chủ biết người dùng đã chọn thao tác nào.

Trong HTML, quá trình xây dựng dữ liệu gửi biểu mẫu thường được diễn giải bằng khái niệm **các điều khiển có thể đóng góp mục dữ liệu** (*successful controls* trong cách gọi truyền thống). Bài này tập trung vào việc **dự đoán chính xác dữ liệu được gửi**, không chỉ vào việc làm biểu mẫu trông đẹp. Chúng ta cũng giữ nhãn, nhóm nhập liệu và nội dung hướng dẫn có ngữ nghĩa để biểu mẫu dễ tiếp cận, kể cả khi CSS hoặc JavaScript không hoạt động.

Sau bài học, bạn có thể:

- Dự đoán cặp `name=value` được gửi từ checkbox đã chọn/chưa chọn, kể cả trường hợp không có thuộc tính `value`.
- Giải thích vì sao `disabled` làm mất trường khỏi dữ liệu gửi, trong khi `readonly` trên điều khiển hỗ trợ nó thường **không** làm vậy.
- Xác định dữ liệu của từng nút `submit` khi một form có nhiều nút.
- Phân biệt `id`, `name`, `value`, `checked`, `disabled`, `required` và `type`.
- Kiểm tra danh sách cặp dữ liệu bằng `FormData` và DevTools, đồng thời biết các giới hạn khi mô phỏng sự kiện gửi bằng JavaScript.
- Thiết kế biểu mẫu có nhãn rõ ràng, hoạt động bằng bàn phím và có phương án xử lý phía máy chủ thích hợp.

## 1. Mô hình tư duy: trình duyệt không gửi “mọi ô đang có trên màn hình”

Hãy xem một form đơn giản:

```html
<form action="/ghi-nhan" method="get">
  <label for="ten">Tên</label>
  <input id="ten" name="ten" value="An">

  <label>
    <input type="checkbox" name="nhan-tin" value="co">
    Nhận bản tin
  </label>

  <label for="ma">Mã nội bộ</label>
  <input id="ma" name="ma" value="A-17" disabled>

  <button type="submit" name="hanh-dong" value="luu">
    Lưu
  </button>
</form>
```

Giả sử người dùng **chưa chọn** checkbox rồi bấm **Lưu**. Biểu mẫu dùng phương thức GET nên các cặp dữ liệu gửi được mã hóa trong query của URL đích. Danh sách dữ liệu có ý nghĩa là:

```text
ten       = An
hanh-dong = luu
```

**Không có** `nhan-tin=co` vì checkbox chưa chọn. **Không có** `ma=A-17` vì ô nhập bị vô hiệu hóa. `hanh-dong=luu` xuất hiện vì người dùng bấm chính nút Lưu.

Đây là điều cần nhớ ngay từ đầu: một thuộc tính `value` trong HTML **không bảo đảm** giá trị đó sẽ trở thành dữ liệu gửi.

### Từ DOM tới danh sách dữ liệu

Ở mức khái quát, trình duyệt:

1. Xác định **biểu mẫu đang được gửi** và **nút gửi đã kích hoạt**, nếu có.
2. Xác định các điều khiển **thuộc về biểu mẫu** (không nhất thiết phải nằm bên trong thẻ `form`).
3. Xét loại và trạng thái của từng điều khiển để biết nó có đóng góp dữ liệu hay không.
4. Tạo danh sách các **mục tên–giá trị**, có thể có **nhiều mục cùng tên**.
5. Mã hóa và gửi danh sách theo phương thức, kiểu mã hóa và URL đích của lần gửi.

Ví dụ, với GET, danh sách có thể tạo URL:

```text
/ghi-nhan?ten=An&hanh-dong=luu
```

Với POST, các mục thường nằm trong phần thân yêu cầu thay vì query URL, tùy `enctype`. **Quy tắc checkbox/disabled/nút submit vẫn phải được xét trước khi lựa chọn cách mã hóa.** Không coi chuỗi query minh họa trên là địa chỉ máy chủ thật: ứng dụng cần có endpoint xử lý.

## 2. Checklist xác định một trường có được gửi hay không

Với mỗi phần tử điều khiển, hãy lần lượt hỏi:

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Điều khiển có **thuộc về form** đang gửi không? | Một điều khiển ngoài form có thể thuộc về form nhờ thuộc tính `form`, còn điều khiển thuộc form khác không tự được gửi chung. |
| Điều khiển có **`name` phù hợp và không rỗng** không? | Phần lớn điều khiển cần tên để tạo mục dữ liệu. `id` chỉ phục vụ định danh DOM/nhãn; nó không thay `name`. |
| Điều khiển có bị **`disabled`** không? | Điều khiển bị vô hiệu hóa không đóng góp dữ liệu vào form. |
| Nếu là checkbox hoặc radio, nó **đang được chọn** không? | Checkbox/radio chưa chọn không tạo mục dữ liệu. |
| Nếu là nút submit, nó có phải **nút đã kích hoạt lần gửi** không? | Thông thường chỉ nút submitter góp tên–giá trị của chính nó; nút submit khác bị bỏ qua. |
| Loại điều khiển có quy tắc đặc biệt không? | `select`, `input type=file`, `input type=image` và một số điều khiển có cách tạo mục dữ liệu riêng. |

Một bảng tham chiếu nhanh, giả định các điều khiển đều thuộc cùng form và có `name` hợp lệ:

| Điều khiển và trạng thái | Có mục dữ liệu trong lần gửi? | Ghi chú |
| --- | --- | --- |
| `input type=text` đang bật | Có | Gửi giá trị hiện tại; **chuỗi rỗng cũng là giá trị**. |
| `input type=hidden` đang bật | Có | Dù không hiển thị trên giao diện. |
| Checkbox đã chọn | Có | Gửi `value`, mặc định `"on"` nếu không khai báo giá trị. |
| Checkbox chưa chọn | **Không** | Không tự gửi `false`, `off` hay `0`. |
| Radio đã chọn trong nhóm | Có | Nhóm thường có chung `name`. |
| Radio chưa chọn | Không | Nếu không nút nào trong nhóm được chọn, nhóm không có mục dữ liệu. |
| Điều khiển `disabled` | **Không** | Ngay cả khi đang có `value` hoặc `checked`. |
| Text input `readonly`, không disabled | Có | Vẫn đóng góp giá trị; `readonly` không dùng cho mọi loại control. |
| Nút submit có tên, **đã kích hoạt** | Có | Gửi tên và giá trị của submitter (ngoại trừ quy tắc riêng của image submit). |
| Nút submit có tên nhưng **không kích hoạt** | Không | Không phải mọi nút submit trong form đều được gửi cùng nhau. |
| Nút `type=button` hoặc `type=reset` | Không như một submitter | Chúng không phải nút gửi form thông thường. |

**Lưu ý:** `required` điều khiển việc **kiểm tra hợp lệ** trước khi gửi, không phải quy tắc thêm một cặp dữ liệu. Nếu form bị chặn bởi validation thì không có yêu cầu gửi hợp lệ xảy ra trong lần thao tác đó; điều này khác với việc một control bị loại riêng khỏi danh sách dữ liệu.

## 3. Checkbox chưa chọn: **không có mục dữ liệu**

Với checkbox:

```html
<label>
  <input
    type="checkbox"
    name="dong-y"
    value="co">
  Tôi đồng ý nhận thông báo
</label>
```

Nếu **chưa chọn**, trình duyệt không tạo `dong-y` trong dữ liệu gửi. Nếu **đã chọn**, mục dữ liệu là:

```text
dong-y = co
```

Điều này khác với việc trình duyệt tự gửi:

```text
dong-y = false
```

hoặc:

```text
dong-y =
```

Hai dòng trên **không phải** hành vi mặc định của checkbox chưa chọn.

### Nếu bỏ `value`: mặc định là `on`

```html
<label>
  <input type="checkbox" name="nhan-email" checked>
  Nhận email
</label>
```

Vì checkbox được chọn nhưng **không có `value`**, mục dữ liệu sẽ là:

```text
nhan-email = on
```

`on` là chuỗi giá trị mặc định khi checkbox được gửi, **không phải boolean JavaScript `true`**. Nếu người dùng bỏ chọn, mục `nhan-email` hoàn toàn vắng mặt.

Để máy chủ dễ xử lý, nên khai báo giá trị rõ nghĩa:

```html
<input type="checkbox" name="nhan-email" value="co">
```

Máy chủ vẫn phải phân biệt tình huống **không có trường** với tình huống **có trường và giá trị `co`**.

### `checked` trong HTML và trạng thái hiện tại

Thuộc tính `checked` trong mã nguồn xác định **trạng thái chọn mặc định ban đầu**:

```html
<input type="checkbox" name="goi" value="nang-cao" checked>
```

Người dùng có thể bỏ chọn checkbox này trước khi gửi. Trình duyệt căn cứ vào **trạng thái chọn hiện tại**, không máy móc lấy thuộc tính `checked` ban đầu trong chuỗi HTML.

Trong JavaScript:

```js
const checkbox = document.querySelector('input[name="goi"]');
console.log(checkbox.checked);        // Trạng thái hiện tại: true hoặc false
console.log(checkbox.defaultChecked); // Trạng thái mặc định từ HTML
```

Đừng nhầm `input.checked` với `input.value`. Một checkbox chưa chọn vẫn có thể có `value="nang-cao"` trong DOM, nhưng **không gửi** mục dữ liệu ấy.

### Nhiều checkbox cùng `name`

Để người dùng chọn nhiều chủ đề:

```html
<fieldset>
  <legend>Chủ đề quan tâm</legend>

  <label>
    <input type="checkbox" name="chu-de" value="html" checked>
    HTML
  </label>

  <label>
    <input type="checkbox" name="chu-de" value="css">
    CSS
  </label>

  <label>
    <input type="checkbox" name="chu-de" value="a11y" checked>
    Khả năng truy cập
  </label>
</fieldset>
```

Với trạng thái như trên, trình duyệt tạo **hai mục cùng tên**:

```text
chu-de = html
chu-de = a11y
```

CSS không xuất hiện vì chưa được chọn. **Không tự cộng các giá trị thành một chuỗi** `"html,a11y"` theo mặc định. Tùy ngôn ngữ máy chủ/framework, việc đọc nhiều mục cùng tên cần API dành cho mảng/danh sách.

Với `FormData`, dùng:

```js
const form = document.querySelector("form");
const data = new FormData(form);
console.log(data.getAll("chu-de")); // ["html", "a11y"] nếu trạng thái đúng như mẫu
```

`FormData.get("chu-de")` chỉ trả về mục đầu tiên khớp tên, nên không thích hợp khi cần lấy **tất cả checkbox cùng tên**.

## 4. `disabled`: hiển thị giá trị nhưng **không gửi**

Xét:

```html
<label for="ma">
  Mã áp dụng
</label>
<input
  id="ma"
  name="ma"
  value="UU-DAI-10"
  disabled>
```

Mặc dù trường có `name="ma"` và `value="UU-DAI-10"`, nó **không tạo mục `ma=UU-DAI-10`** khi gửi biểu mẫu.

`disabled` là thuộc tính boolean: chỉ cần **có thuộc tính** là điều khiển bị vô hiệu hóa. Chẳng hạn `disabled="false"` trên HTML cũng không có nghĩa là bật lại:

```html
<!-- Vẫn bị vô hiệu hóa vì thuộc tính disabled hiện diện -->
<input name="ma" value="UU-DAI-10" disabled="false">
```

Muốn bật lại một điều khiển, phải loại bỏ thuộc tính `disabled` hoặc đặt thuộc tính DOM `disabled` thành `false` bằng JavaScript khi thích hợp.

### `disabled` và `readonly` không giống nhau

```html
<label for="ma-dong">
  Mã đã khóa
</label>
<input
  id="ma-dong"
  name="ma-dong"
  value="VIP-2026"
  readonly>
```

Với một ô nhập văn bản **`readonly`**, người dùng không sửa trực tiếp giá trị bằng thao tác thông thường, nhưng trường **vẫn được gửi** nếu đáp ứng những điều kiện khác:

```text
ma-dong = VIP-2026
```

| Khía cạnh | `disabled` | `readonly` trên input văn bản hỗ trợ |
| --- | --- | --- |
| Người dùng chỉnh sửa trực tiếp? | Không | Không |
| Nhận focus bằng bàn phím? | Thông thường không | Có thể nhận focus |
| Có được gửi theo form? | **Không** | **Có**, nếu có `name` và thuộc form |
| Tham gia constraint validation? | Không | Không theo cách điều khiển nhập có thể chỉnh sửa |
| Dùng cho checkbox/radio? | Có | `readonly` không áp dụng theo ý nghĩa đó |

Không dùng `readonly` để cố “khóa” checkbox hoặc `select`, vì nó không có cùng ngữ nghĩa/hành vi ở các loại điều khiển ấy. Và **không coi giá trị readonly là đáng tin**: người gửi yêu cầu vẫn có thể thay đổi dữ liệu bằng công cụ phát triển hoặc yêu cầu HTTP thủ công.

### `disabled` khác việc ẩn bằng CSS

```html
<input type="hidden" name="nguon" value="bai-hoc">

<input name="noi-bo" value="du-lieu"
       style="display: none">
```

Cả hai điều khiển trên **vẫn có thể được gửi** nếu không bị disabled và đáp ứng quy tắc khác, dù người dùng không nhìn thấy. Thuộc tính `hidden` hoặc CSS `display: none` cũng **không tự động thay thế `disabled`** trong cơ chế gửi.

Ngược lại, một ô `disabled` có thể còn hiển thị rõ trên màn hình nhưng **không** được gửi. Đừng suy dữ liệu gửi từ việc phần tử có nhìn thấy được hay không.

### `fieldset disabled` và ngoại lệ của `legend` đầu tiên

Khi một `fieldset` bị disabled, phần lớn các điều khiển **hậu duệ** của nó cũng bị vô hiệu hóa theo quy tắc HTML:

```html
<form action="/ghi-nhan" method="get">
  <fieldset disabled>
    <legend>Thông tin nâng cao đang khóa</legend>

    <label for="thong-so">Thông số</label>
    <input id="thong-so" name="thong-so" value="cao">

    <label>
      <input type="checkbox" name="bao-cao" value="co" checked>
      Gửi báo cáo
    </label>
  </fieldset>

  <button type="submit">Gửi thông tin</button>
</form>
```

Ở đây cả `thong-so=cao` và `bao-cao=co` đều **không được gửi**, dù từng input không có thuộc tính `disabled` viết trực tiếp trên nó.

HTML có một ngoại lệ quan trọng: những điều khiển nằm bên trong **phần tử `legend` con đầu tiên** của fieldset bị disabled không bị vô hiệu hóa **chỉ vì fieldset đó**. Ví dụ:

```html
<fieldset disabled>
  <legend>
    Thiết lập nâng cao
    <label>
      <input type="checkbox" name="cho-phep" value="co" checked>
      Yêu cầu mở khóa
    </label>
  </legend>
  <input name="muc" value="2">
</fieldset>
```

Với ví dụ này, checkbox `cho-phep` **có thể đóng góp** `cho-phep=co` nếu thuộc về form và không bị disabled do nguyên nhân khác, trong khi `muc=2` bị loại. Đây là ngoại lệ của thuật toán, **không phải lời khuyên đặt mọi điều khiển trong legend**. Hãy đặt `legend` chủ yếu để làm tên nhóm nhập liệu và kiểm tra chức năng thực tế khi cần bật/tắt các phần của form.

## 5. Nhiều nút submit: chỉ **submitter** đóng góp dữ liệu

Một form có thể cho người dùng nhiều cách xử lý cùng bộ dữ liệu:

```html
<form action="/xu-ly" method="post">
  <label for="tieu-de">Tiêu đề</label>
  <input id="tieu-de" name="tieu-de" value="Bài HTML">

  <button type="submit" name="hanh-dong" value="xem-truoc">
    Xem trước
  </button>
  <button type="submit" name="hanh-dong" value="luu">
    Lưu
  </button>
</form>
```

Khi **bấm Xem trước**, danh sách dữ liệu có:

```text
tieu-de  = Bài HTML
hanh-dong = xem-truoc
```

Khi **bấm Lưu**, danh sách có:

```text
tieu-de  = Bài HTML
hanh-dong = luu
```

Hai giá trị `xem-truoc` và `luu` **không được gửi cùng lúc** chỉ vì hai nút cùng có `name="hanh-dong"`. Trong lần gửi thông thường, **nút submit thực sự kích hoạt** (gọi là *submitter*) được tính đến; nút còn lại không đóng góp dữ liệu.

Nhờ đó, máy chủ có thể đọc `hanh-dong` rồi chọn hành vi thích hợp. Tuy nhiên, máy chủ không được tin tuyệt đối giá trị người dùng gửi; nó vẫn phải kiểm tra quyền, tính hợp lệ và danh sách hành động cho phép.

### Khi nút submit không có `name`

```html
<button type="submit">Lưu</button>
```

Nút này **vẫn có thể gửi form**, nhưng nếu không có `name`, nó **không thêm mục tên–giá trị của riêng nó**. Do đó, form có thể được gửi mà không có trường `hanh-dong`.

Ngược lại:

```html
<button type="submit" name="hanh-dong" value="luu">Lưu</button>
```

sẽ có `hanh-dong=luu` khi chính nút ấy là submitter.

Với `<button>`, giá trị gửi lấy từ **thuộc tính `value`**, không phải toàn bộ đoạn chữ hiển thị giữa hai thẻ. Một nút có thể hiển thị “Lưu bản nháp” nhưng gửi `value="draft"`; hai mục đích đó không mâu thuẫn.

### `<button>` mặc định có thể là nút submit

Đặt trong form:

```html
<button name="hanh-dong" value="luu">Lưu</button>
```

nút `button` thường có **kiểu submit mặc định** nếu không khai báo `type`. Điều này dễ gây lỗi khi nhà phát triển định tạo một nút chỉ mở gợi ý:

```html
<!-- Nút thao tác trên giao diện, KHÔNG gửi form -->
<button type="button" id="hien-goi-y">Hiện gợi ý</button>
```

Nên viết `type="submit"` cho nút gửi và `type="button"` cho nút thao tác không gửi để mã dễ đọc và tránh gửi form ngoài ý muốn. `type="reset"` dùng để đặt lại các điều khiển theo giá trị mặc định, không phải một submitter.

### `input type="submit"` cũng có `name` và `value`

```html
<input type="submit" name="hanh-dong" value="luu">
```

Khi nút input này được kích hoạt, mục dữ liệu là `hanh-dong=luu`. Trong khi đó, `input type="image"` có **quy tắc riêng**: khi được dùng làm submitter, nó gửi tọa độ nhấp, thường là các mục như `toa-do.x` và `toa-do.y` nếu có `name="toa-do"`; không nên dự đoán nó hành xử y hệt một nút `input type=submit` thông thường.

## 6. Khi mỗi nút submit sử dụng một cách gửi khác nhau

Các nút gửi có thể **ghi đè** một số thuộc tính của form cho **lần gửi do chính nút đó kích hoạt**:

```html
<form action="/luu" method="post">
  <label for="noi-dung">Nội dung bài</label>
  <textarea id="noi-dung" name="noi-dung">Ví dụ HTML</textarea>

  <button
    type="submit"
    name="hanh-dong"
    value="xem-truoc"
    formaction="/xem-truoc"
    formmethod="get">
    Xem trước
  </button>

  <button
    type="submit"
    name="hanh-dong"
    value="luu">
    Lưu bài
  </button>
</form>
```

Hai nút **dùng chung các điều khiển dữ liệu** nhưng khác điểm đến:

| Nút được bấm | URL đích | Phương thức | Mục hành động được gửi |
| --- | --- | --- | --- |
| Xem trước | `/xem-truoc` | `GET` do `formmethod` | `hanh-dong=xem-truoc` |
| Lưu bài | `/luu` | `POST` của form | `hanh-dong=luu` |

Đây là ví dụ về cách **submitter ảnh hưởng cả nội dung và đích gửi**. `formaction`, `formmethod`, `formenctype`, `formtarget` và `formnovalidate` là các thuộc tính có thể dùng để điều chỉnh hành vi **theo nút gửi** trong những trường hợp phù hợp.

**Cẩn trọng với dữ liệu nhạy cảm:** GET đưa dữ liệu biểu mẫu vào URL, có thể xuất hiện trong lịch sử duyệt và log. Không chuyển thao tác chứa mật khẩu, mã bí mật hoặc dữ liệu cần bảo mật sang GET chỉ vì muốn “Xem trước”. Dùng phương thức phù hợp, HTTPS và kiểm tra máy chủ.

### `formnovalidate` không có nghĩa là trường disabled sẽ được gửi

Một nút như:

```html
<button type="submit" formnovalidate>
  Lưu bản nháp chưa hoàn chỉnh
</button>
```

có thể yêu cầu **bỏ qua kiểm tra ràng buộc ở phía trình duyệt** cho lần gửi đó. Nhưng nó **không biến checkbox chưa chọn thành mục dữ liệu** và **không làm điều khiển disabled được gửi**. Những quy tắc này thuộc về việc xây dựng dữ liệu, không phải constraint validation.

## 7. Trường hợp gửi bằng Enter, JavaScript và submitter

Không phải lần gửi nào cũng bắt đầu từ cú nhấp chuột vào nút. Người dùng có thể nhấn **Enter** trong một trường nhập, hoặc mã JavaScript có thể yêu cầu gửi form.

### Enter và nút mặc định

Với một biểu mẫu có nhiều nút submit, thao tác Enter trong trường phù hợp **có thể kích hoạt nút submit mặc định** theo quy tắc gửi ngầm của HTML. Trong nhiều trường hợp, đó là **nút submit đầu tiên theo thứ tự cây** gắn với form; kết quả thực tế còn phụ thuộc cấu trúc form, loại điều khiển và cách trình duyệt triển khai.

Vì vậy **không nên giả định Enter luôn đồng nghĩa với nút “Lưu”**. Nếu có hai nút Xem trước và Lưu, hãy đặt nút mặc định và thứ tự DOM có chủ đích, đồng thời kiểm thử bằng bàn phím.

### `requestSubmit()` và `submit()` khác nhau

Giả sử:

```html
<form id="bieu-mau" action="/xu-ly" method="post">
  <input name="ten" value="An">
  <button id="nut-luu" type="submit"
          name="hanh-dong" value="luu">Lưu</button>
</form>
```

Trong JavaScript:

```js
const form = document.querySelector("#bieu-mau");
const nutLuu = document.querySelector("#nut-luu");

// Yêu cầu gửi như khi nút này được kích hoạt.
form.requestSubmit(nutLuu);
```

`requestSubmit(nutLuu)` yêu cầu quy trình gửi form có kiểm tra hợp lệ và sự kiện `submit` thông thường; nó xác định **nút Lưu** là submitter, nên `hanh-dong=luu` được tính đến nếu form được gửi thành công.

Ngược lại:

```js
form.submit();
```

là API gửi trực tiếp kiểu cũ, **không phát sự kiện `submit` như một lần gửi tương tác**, bỏ qua constraint validation của trình duyệt và không có nút submitter được kích hoạt theo cách thông thường. Do đó, không nên thay `requestSubmit()` bằng `submit()` rồi kỳ vọng kết quả giống khi người dùng bấm một nút.

Nếu gọi `form.requestSubmit()` **không truyền nút**, cũng không được tự giả định một nút cụ thể sẽ góp cặp `hanh-dong` như khi người dùng nhấp nút đó.

### Kiểm tra `event.submitter`

Trong trình duyệt hỗ trợ, sự kiện `submit` có thuộc tính `submitter` cho biết phần tử đã kích hoạt lần gửi:

```js
const form = document.querySelector("#bieu-mau");

form.addEventListener("submit", (event) => {
  console.log(event.submitter);
});
```

Nếu người dùng nhấn nút Lưu, `event.submitter` thường là chính nút đó. Điều này giúp ứng dụng đọc đúng hành động thay vì đoán từ nút đang có focus. **Focus và submitter không phải lúc nào cũng là một**.

## 8. Đừng nhầm `name` và `id`: ví dụ trường ngoài form

`id` xác định phần tử trong DOM và liên kết nó với `label for`. `name` là tên được dùng khi tạo dữ liệu form.

```html
<form id="dang-ky" action="/dang-ky" method="post">
  <label for="ho-ten">Họ tên</label>
  <input id="ho-ten" name="ho-ten" value="An">

  <button type="submit" name="hanh-dong" value="gui">
    Gửi
  </button>
</form>
```

Ô `ho-ten` được gửi vì có `name`, không phải vì `id` trùng một chuỗi bất kỳ.

Một điều khiển còn có thể **nằm ngoài phần tử `form`** nhưng thuộc về form nhờ thuộc tính `form` trỏ đến `id` của form:

```html
<form id="tim-kiem" action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" name="q" value="HTML">
</form>

<button type="submit"
        form="tim-kiem"
        name="hanh-dong"
        value="tim">
  Tìm kiếm
</button>
```

Khi bấm nút bên ngoài, nó **vẫn là submitter của form `tim-kiem`**, nên dữ liệu có thể chứa:

```text
q         = HTML
hanh-dong = tim
```

Điều khiển còn phải đáp ứng các quy tắc khác, ví dụ không bị disabled. **Vị trí ngoài thẻ form không tự loại nó khỏi dữ liệu gửi**; cần xét quan hệ sở hữu form.

## 9. Ví dụ hoàn chỉnh và ma trận dự đoán dữ liệu

Mẫu sau kết hợp các trạng thái trong cùng một form. Dùng **GET** chỉ để dễ nhìn query trên thanh địa chỉ khi thực hành; tất cả tên và dữ liệu đều là giả định, không chứa thông tin nhạy cảm.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử gửi dữ liệu biểu mẫu</title>
  <style>
    body {
      max-width: 44rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    label { display: block; margin-block: 0.5rem; }
    fieldset { margin-block: 1rem; }
    button { margin-inline-end: 0.5rem; }
    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 2px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Gửi biểu mẫu có nhiều nút</h1>
    <p>
      Hãy chọn hoặc bỏ chọn các ô rồi bấm một trong hai nút.
      Chỉ một số điều khiển đóng góp dữ liệu cho lần gửi.
    </p>

    <form action="/ket-qua" method="get">
      <label for="ten">Tên hiển thị</label>
      <input id="ten" name="ten" value="An">

      <fieldset>
        <legend>Tùy chọn</legend>

        <label>
          <input type="checkbox" name="nhan-tin" value="co">
          Nhận tin
        </label>

        <label>
          <input type="checkbox" name="goi" value="nang-cao" checked>
          Chọn gói nâng cao
        </label>

        <label>
          <input type="checkbox" name="xac-nhan" checked>
          Xác nhận (không khai báo value)
        </label>
      </fieldset>

      <label for="ma-khuyen-mai">Mã khuyến mãi (đang khóa)</label>
      <input id="ma-khuyen-mai"
             name="ma" value="VIP-10" disabled>

      <label for="ma-truy-van">Mã truy vấn chỉ đọc</label>
      <input id="ma-truy-van"
             name="ma-truy-van" value="X42" readonly>

      <input type="hidden" name="nguon" value="bai-hoc">

      <button type="submit"
              name="hanh-dong" value="xem">
        Xem trước
      </button>
      <button type="submit"
              name="hanh-dong" value="luu">
        Lưu
      </button>
    </form>

    <p>
      Đây là form minh họa. URL
      <code>/ket-qua</code> cần có máy chủ xử lý nếu muốn
      xem phản hồi; có thể kiểm tra danh sách mục dữ liệu
      bằng DevTools ngay cả khi chưa triển khai endpoint.
    </p>
  </main>
</body>
</html>
```

### Trạng thái mặc định khi vừa mở trang

- `ten` có giá trị **An**.
- `nhan-tin` **chưa được chọn**.
- `goi` được chọn, giá trị `nang-cao`.
- `xac-nhan` được chọn nhưng không có `value`, nên có giá trị **`on`** khi gửi.
- `ma` bị `disabled`, nên **không được gửi**.
- `ma-truy-van` là input văn bản `readonly`, nên **vẫn được gửi** với giá trị **X42**.
- `nguon` là `hidden` và không disabled, nên **vẫn được gửi**.

Nếu người dùng bấm **Xem trước** mà không sửa gì:

```text
ten         = An
goi         = nang-cao
xac-nhan    = on
ma-truy-van = X42
nguon       = bai-hoc
hanh-dong   = xem
```

Nếu bấm **Lưu** ở cùng trạng thái, **chỉ thay `hanh-dong=xem` thành `hanh-dong=luu`**. `nhan-tin` vẫn vắng mặt, `ma` vẫn vắng mặt.

Nếu trước khi bấm Lưu, người dùng **chọn Nhận tin, bỏ chọn Gói nâng cao và bỏ chọn Xác nhận**:

```text
ten         = An
nhan-tin    = co
ma-truy-van = X42
nguon       = bai-hoc
hanh-dong   = luu
```

Không có `goi` và `xac-nhan` vì đã bỏ chọn; không có `ma` vì disabled. Trình duyệt không tự gửi những mục `goi=false` hoặc `xac-nhan=off`.

### Bảng tổng hợp kết quả

| Trường | Mặc định + Xem trước | Mặc định + Lưu | Đổi 3 checkbox + Lưu |
| --- | --- | --- | --- |
| `ten` | `An` | `An` | `An` |
| `nhan-tin` | Vắng mặt | Vắng mặt | `co` |
| `goi` | `nang-cao` | `nang-cao` | Vắng mặt |
| `xac-nhan` | `on` | `on` | Vắng mặt |
| `ma` (`disabled`) | Vắng mặt | Vắng mặt | Vắng mặt |
| `ma-truy-van` (`readonly`) | `X42` | `X42` | `X42` |
| `nguon` (`hidden`) | `bai-hoc` | `bai-hoc` | `bai-hoc` |
| `hanh-dong` | `xem` | `luu` | `luu` |

**Quan trọng:** các mục tên–giá trị là một **danh sách**, không phải một object bắt buộc có mỗi tên duy nhất. Nếu có nhiều checkbox cùng tên, cần giữ được nhiều mục. Khi mã hóa URL, ký tự đặc biệt và dấu cách được mã hóa theo quy tắc phương thức/kiểu dữ liệu; bảng trên hiển thị giá trị đọc được để tập trung vào ý nghĩa.

## 10. Xem dữ liệu bằng `FormData` và sự kiện `submit`

Bạn có thể thực hành bằng công cụ dành cho nhà phát triển mà **không cần viết thêm file thử nghiệm**. Với form mẫu, chọn thẻ `form` trong Elements rồi dùng Console để kiểm tra:

```js
const form = document.querySelector("form");
const data = new FormData(form);

for (const [name, value] of data) {
  console.log(name, value);
}
```

`new FormData(form)` tập hợp dữ liệu của các điều khiển phù hợp nhưng **không tự chọn một nút submit**. Bởi vậy, trong ví dụ có hai nút, danh sách này không nhất thiết chứa `hanh-dong`. Đây là điểm thường làm người mới học kết luận sai rằng nút submit “không bao giờ được gửi”.

Để kiểm tra **chính lần gửi có submitter**, có thể dùng `event.submitter` và `FormData(form, submitter)` trong các trình duyệt hỗ trợ:

```js
const form = document.querySelector("form");

form.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ để xem dữ liệu trong bài thực hành.

  const submitter = event.submitter;
  const data = submitter
    ? new FormData(form, submitter)
    : new FormData(form);

  console.table([...data.entries()].map(([name, value]) => ({
    name,
    value
  })));
});
```

Giải thích:

1. `event.preventDefault()` được dùng **chỉ để giữ trang không điều hướng** trong lúc kiểm tra; nếu cần gửi thật, không được chặn mặc định mà không có quy trình thay thế.
2. `event.submitter` xác định nút gửi đã kích hoạt sự kiện.
3. `new FormData(form, submitter)` đưa dữ liệu của submitter hợp lệ vào danh sách; còn `new FormData(form)` không giả định có nút nào được nhấn.
4. `console.table` cho thấy những mục thực sự có mặt, bao gồm **nhiều mục cùng tên** nếu có.
5. Nếu kiểm tra không gửi được vì một ô `required` chưa hợp lệ, trình duyệt có thể chặn trước khi phát sự kiện `submit`; cần phân biệt lỗi validation với việc trường bị loại khỏi FormData.

Nếu thử bằng Network, hãy bỏ listener chặn gửi hoặc dùng một form thử có endpoint phù hợp. Với form GET, xem query URL; với form POST, xem phần Payload/Form Data của yêu cầu. Khi có `formaction`/`formmethod` trên nút, xác nhận **URL và phương thức thực tế** của lần gửi, không chỉ nhìn `action` trên `form`.

## 11. Tại sao `checked`, `required`, `aria-disabled` và CSS không thay thế quy tắc gửi?

Những thuộc tính này phục vụ các mục đích khác nhau:

| Thuộc tính/cơ chế | Mục đích | Có tự quyết định “không gửi” không? |
| --- | --- | --- |
| `checked` | Đặt trạng thái chọn mặc định của checkbox/radio. | Trạng thái **chọn hiện tại** quyết định checkbox/radio có mục dữ liệu. |
| `required` | Yêu cầu nhập/chọn trước khi gửi theo constraint validation. | Không loại riêng mục dữ liệu; có thể chặn **toàn bộ lần gửi** khi không hợp lệ. |
| `disabled` | Vô hiệu hóa điều khiển theo HTML. | **Có:** điều khiển disabled không gửi mục dữ liệu. |
| `readonly` | Không cho sửa trực tiếp ở các loại điều khiển hỗ trợ. | **Không:** thường vẫn gửi giá trị. |
| `aria-disabled="true"` | Thông báo trạng thái vô hiệu hóa cho công nghệ hỗ trợ. | **Không tự làm điều khiển HTML bị disabled**; ứng dụng phải xử lý hành vi. |
| `display: none` / `hidden` | Ẩn nội dung khỏi giao diện. | Không tự loại điều khiển khỏi cơ chế gửi. |
| `id` | Định danh phần tử cho label/DOM/liên kết fragment. | Không thay thế tên `name` trong dữ liệu gửi. |
| `name` | Tên của mục dữ liệu hoặc tên nhóm điều khiển. | Cần cho phần lớn mục dữ liệu nhưng **chưa đủ** nếu control không đủ điều kiện. |

Ví dụ:

```html
<input type="checkbox"
       name="chinh-sach"
       value="dong-y"
       required>
```

Nếu checkbox bắt buộc chưa chọn, người dùng bấm nút gửi bình thường sẽ bị trình duyệt yêu cầu chọn trước. Điều đó **không đồng nghĩa** với việc trình duyệt gửi `chinh-sach=false`.

Nếu ứng dụng dùng `formnovalidate` hoặc một API bỏ qua kiểm tra ràng buộc để gửi, checkbox chưa chọn **vẫn không có mục dữ liệu**. Mỗi quy tắc cần được xem xét riêng.

## 12. Mã hóa phía máy chủ: vắng mặt không đồng nghĩa với giá trị `false`

Giả sử ứng dụng nhận ba kết quả khác nhau:

```text
Trường hợp A: không có khóa nhan-tin
Trường hợp B: nhan-tin=
Trường hợp C: nhan-tin=co
```

Ba trạng thái này **không giống nhau ở cấp dữ liệu yêu cầu**:

- **A:** Không có mục mang tên `nhan-tin`.
- **B:** Có mục `nhan-tin` nhưng giá trị là chuỗi rỗng (có thể đến từ một loại control khác hoặc yêu cầu tạo thủ công).
- **C:** Có mục `nhan-tin` với giá trị `co`.

Với checkbox HTML thông thường có `value="co"`, trường hợp **chưa chọn** tạo tình huống A; trường hợp **đã chọn** tạo tình huống C. Phía máy chủ có thể **diễn giải** A thành boolean `false` theo nghiệp vụ, nhưng đó là **quy tắc ứng dụng**, không phải một cặp dữ liệu trình duyệt đã gửi.

### Nếu nghiệp vụ yêu cầu có một giá trị ngay cả khi checkbox chưa chọn

Một cách thiết kế ứng dụng là đưa ra quy ước mặc định ở máy chủ: **không có `nhan-tin` thì coi như không đồng ý nhận tin**. Đây thường là cách đơn giản và dễ kiểm tra.

Đôi khi có người dùng thêm trường ẩn cùng tên:

```html
<input type="hidden" name="nhan-tin" value="khong">
<label>
  <input type="checkbox" name="nhan-tin" value="co">
  Nhận tin
</label>
```

Khi checkbox chưa chọn, chỉ có `nhan-tin=khong`. Khi đã chọn, **có hai mục cùng tên**:

```text
nhan-tin = khong
nhan-tin = co
```

Một số framework có quy ước diễn giải các mục này, nhưng **HTML không bảo đảm máy chủ sẽ “tự lấy giá trị cuối”**. Nếu dùng mẫu này, phải xác định rõ cách backend đọc nhiều giá trị, thứ tự và kiểm thử. Với form không cần quy ước đặc biệt, xử lý trạng thái thiếu khóa ở máy chủ thường dễ hiểu hơn.

### `disabled` không phải cơ chế bảo mật

Nếu một ô giá bị disabled:

```html
<input name="gia" value="100" disabled>
```

trình duyệt thông thường sẽ không gửi `gia`. Nhưng người dùng hoàn toàn có thể tự gửi một yêu cầu HTTP chứa `gia=1` bằng công cụ khác. **Máy chủ phải tự tính và xác minh giá trị quan trọng**, không dựa vào `disabled` để bảo vệ dữ liệu.

Tương tự, không coi `hidden` hay `readonly` là rào chắn bảo mật; mọi giá trị nhận từ phía trình duyệt đều cần được kiểm tra theo ngữ cảnh nghiệp vụ.

## 13. Những sai lầm thường gặp

| Nhầm lẫn | Hệ quả | Cách hiểu/sửa đúng |
| --- | --- | --- |
| Checkbox chưa chọn tự gửi `false` | Backend đọc sai sự hiện diện của khóa. | Checkbox chưa chọn **không đóng góp mục dữ liệu**. |
| Checkbox có `checked` trong HTML chắc chắn được gửi | Bỏ qua việc người dùng có thể thay đổi trạng thái. | Xét trạng thái `checked` **hiện tại** tại thời điểm gửi. |
| Checkbox không có `value` sẽ gửi chuỗi rỗng | Dự đoán sai payload. | Checkbox đã chọn mà thiếu `value` thường gửi `"on"`. |
| Input `disabled` vẫn gửi vì có `name` và `value` | Backend kỳ vọng một khóa không tồn tại. | `disabled` loại điều khiển khỏi danh sách gửi. |
| Dùng `readonly` cho checkbox để khóa nhưng vẫn gửi | `readonly` không hỗ trợ hành vi đó cho checkbox. | Chọn thiết kế nghiệp vụ rõ ràng; nếu disabled, backend cần tự biết giá trị cố định. |
| Hai nút submit cùng `name` luôn gửi cả hai giá trị | Backend không phân biệt được thao tác thực tế. | Chỉ submitter của lần gửi đóng góp mục dữ liệu. |
| Nút có chữ “Lưu” sẽ gửi `hanh-dong=Lưu` | Chữ hiển thị không phải giá trị gửi của `button`. | Đặt `name` và `value` rõ ràng. |
| Nút `<button>` không có `type` là nút không gửi | Form bị submit ngoài ý muốn. | Đặt `type="button"` cho nút không gửi. |
| `new FormData(form)` luôn chứa giá trị nút đã bấm | Mô phỏng thiếu submitter. | Dùng `event.submitter` và `FormData(form, submitter)` khi phù hợp. |
| `form.submit()` giống thao tác nhấp nút | Bỏ qua validation/sự kiện và không có submitter như mong đợi. | Dùng `requestSubmit(nut)` khi cần mô phỏng quy trình thông thường. |
| `display:none` tương đương `disabled` | Trường ẩn vẫn có thể được gửi. | Phân biệt hiển thị với tính đủ điều kiện tham gia dữ liệu. |
| Tin mọi giá trị có trong request đều do giao diện chuẩn tạo ra | Có thể bị sửa request, bỏ qua kiểm tra hoặc giả danh hành động. | Kiểm tra quyền và tính hợp lệ ở máy chủ. |

## 14. Khả năng truy cập và sử dụng khi tài nguyên lỗi

Các quy tắc gửi dữ liệu không làm giảm yêu cầu viết form có ngữ nghĩa:

- Dùng **`<label for>` nối với `id`** hoặc nhãn bao input để người dùng biết trường dùng làm gì và có thể nhấp vào nhãn checkbox.
- Nhóm nhiều checkbox liên quan trong **`<fieldset>` và `<legend>`**, chẳng hạn “Chủ đề quan tâm”.
- Dùng tên nút rõ ràng như **Xem trước** và **Lưu**, không chỉ dựa vào biểu tượng hoặc màu sắc để phân biệt hành động.
- Nếu có trường disabled, cung cấp **lời giải thích vì sao bị khóa**, thay vì khiến người dùng nghĩ đó là lỗi trình duyệt; cân nhắc liệu `readonly` có hợp lý hơn khi người dùng cần focus/đọc và gửi giá trị.
- Đừng dựa hoàn toàn vào JavaScript để gắn `name`, `value`, nhãn hoặc hành vi gửi cốt lõi. Form gốc nên có `action`, `method` và các control hợp lệ khi có thể.
- Với thông báo lỗi từ máy chủ, hiển thị nội dung bằng chữ và gắn với trường thích hợp; không chỉ đổi viền đỏ.

### Tải chậm và tương tác bàn phím

Trình duyệt phân tích HTML tạo DOM và xác định các form-associated controls. Người dùng có thể dùng **Tab** để chuyển qua các điều khiển đang hoạt động, **Space** để chọn/bỏ checkbox có focus và **Enter** hoặc **Space** để kích hoạt nút tùy loại điều khiển. Những hành vi gốc này không cần thư viện JavaScript.

Nếu tệp CSS không tải, form với label, fieldset, legend, checkbox và nút vẫn có ý nghĩa. Nếu JavaScript không chạy, form có `action`/`method` hợp lệ vẫn có thể gửi yêu cầu theo hành vi HTML mặc định. **Máy chủ cần có endpoint xử lý thực sự** để quy trình hoàn tất; nội dung ví dụ không tự cung cấp dịch vụ đó.

Khi form có nhiều nút gửi, hãy thử cả bàn phím lẫn chuột: trình tự focus, nút mặc định khi nhấn Enter, trạng thái disabled, tên nút và phản hồi từ máy chủ đều phải nhất quán. Không đoán dữ liệu gửi chỉ dựa vào phần tử đang được tô màu hoặc có con trỏ chuột.

## 15. Bài tập thực hành

### Bài 1: Checkbox mặc định và checkbox chưa chọn

Cho form:

```html
<form action="/kq" method="get">
  <input name="ten" value="Mai">

  <label>
    <input type="checkbox" name="a" value="1">
    Tùy chọn A
  </label>
  <label>
    <input type="checkbox" name="b" checked>
    Tùy chọn B
  </label>

  <button type="submit" name="hanh-dong" value="gui">Gửi</button>
</form>
```

Không chỉnh gì, người dùng bấm Gửi. Hãy liệt kê **toàn bộ tên–giá trị** có trong dữ liệu, giải thích vì sao `a` vắng mặt và `b` có giá trị nào.

### Bài 2: `disabled`, `readonly` và `hidden`

```html
<form action="/kq" method="get">
  <input name="x" value="10" disabled>
  <input name="y" value="20" readonly>
  <input type="hidden" name="z" value="30">
  <button type="submit">Gửi</button>
</form>
```

Những trường nào được gửi? Nút Gửi có đóng góp một cặp riêng không? Giải thích.

### Bài 3: Hai nút submit

```html
<form action="/kq" method="post">
  <input name="ten" value="An">
  <button type="submit" name="thao-tac" value="xem">
    Xem trước
  </button>
  <button type="submit" name="thao-tac" value="luu">
    Lưu
  </button>
</form>
```

Liệt kê các mục được gửi khi bấm **Xem trước** và khi bấm **Lưu**. Giải thích vì sao không có cả `thao-tac=xem` và `thao-tac=luu` cùng lúc.

### Bài 4: Nhiều checkbox cùng tên

Có ba checkbox `name="mon"` với `value` lần lượt là `html`, `css`, `js`. Người dùng chọn HTML và JS, không chọn CSS. Hãy viết đoạn HTML có nhãn và fieldset, dự đoán danh sách mục gửi và nêu API JavaScript để đọc tất cả giá trị.

### Bài 5: Kiểm tra một chuỗi dữ liệu sai

Nhà phát triển dự đoán form sau sẽ gửi `dong-y=false&ma=ABC&hanh-dong=xem&hanh-dong=luu`:

```html
<form action="/kq" method="get">
  <label>
    <input type="checkbox" name="dong-y" value="co">
    Đồng ý
  </label>
  <input name="ma" value="ABC" disabled>
  <button type="submit" name="hanh-dong" value="xem">Xem</button>
  <button type="submit" name="hanh-dong" value="luu">Lưu</button>
</form>
```

Nếu checkbox chưa chọn và người dùng bấm **Lưu**, hãy tìm tất cả chỗ sai trong dự đoán và viết danh sách dữ liệu đúng.

### Bài 6: Phân biệt quy trình gửi

Trong form có nút `<button id="luu" type="submit" name="hanh-dong" value="luu">`, hãy so sánh:

1. Người dùng nhấp trực tiếp vào nút.
2. JavaScript gọi `form.requestSubmit(nutLuu)`.
3. JavaScript gọi `form.submit()`.
4. JavaScript tạo `new FormData(form)` mà không truyền submitter.

Trường hợp nào dự kiến có mục `hanh-dong=luu`? Trường hợp nào kích hoạt quy trình validation và sự kiện submit thông thường?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `ten=Mai`, `b=on`, `hanh-dong=gui`. Checkbox `a` chưa chọn nên vắng mặt. Checkbox `b` được chọn và không có `value` nên gửi chuỗi `on`.

**Bài 2:** `y=20` và `z=30` được gửi. `x=10` bị loại vì disabled; ô readonly vẫn gửi, ô hidden vẫn gửi. Nút không có `name` nên không thêm mục tên–giá trị của riêng nó.

**Bài 3:** Bấm Xem trước: `ten=An`, `thao-tac=xem`. Bấm Lưu: `ten=An`, `thao-tac=luu`. Chỉ nút đóng vai trò submitter của lần gửi được tính.

**Bài 4:** Ví dụ:

```html
<fieldset>
  <legend>Môn học</legend>
  <label><input type="checkbox" name="mon" value="html" checked>HTML</label>
  <label><input type="checkbox" name="mon" value="css">CSS</label>
  <label><input type="checkbox" name="mon" value="js" checked>JavaScript</label>
</fieldset>
```

Trong form, dữ liệu có hai mục `mon=html`, `mon=js`. Dùng `new FormData(form).getAll("mon")` để lấy toàn bộ.

**Bài 5:** Không có `dong-y=false` vì checkbox chưa chọn; không có `ma=ABC` vì disabled; không có `hanh-dong=xem` vì nút Xem không kích hoạt. Chỉ có **`hanh-dong=luu`** (giả sử không có điều khiển nào khác thuộc form).

**Bài 6:** (1) và (2) thường gửi `hanh-dong=luu` nếu form vượt validation và thực sự được gửi. Cả hai đi qua quy trình gửi thông thường, bao gồm sự kiện `submit`. (3) bỏ qua quy trình đó và không có submitter cụ thể; (4) chỉ tạo danh sách từ các control thích hợp, không tự chọn nút Lưu nên không thêm `hanh-dong`. Có thể dùng `new FormData(form, nutLuu)` khi cần mô phỏng danh sách có nút Lưu trong trình duyệt hỗ trợ.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): mô hình biểu mẫu, quy tắc tạo dữ liệu và hành vi của các điều khiển.
- [MDN — `<input type="checkbox">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/checkbox): trạng thái checked, `value` và việc checkbox chưa chọn không tạo mục dữ liệu.
- [MDN — `disabled` attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/disabled): hiệu lực của disabled và khác biệt với readonly.
- [MDN — `<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): các loại nút, tên–giá trị và thuộc tính ghi đè khi gửi.
- [MDN — `FormData`](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData): tạo danh sách dữ liệu và tham số submitter.

## Ghi nhớ

- **Checkbox chưa chọn → không có mục dữ liệu.** Checkbox đã chọn → gửi `name=value`; nếu thiếu `value`, giá trị mặc định là `on`.
- **Điều khiển disabled → không gửi**, kể cả khi có `value` hoặc được đánh dấu `checked`. Input văn bản `readonly` vẫn có thể gửi giá trị.
- **Nhiều nút submit → chỉ submitter của lần gửi đóng góp mục dữ liệu của nó**. Nút không có `name` vẫn có thể gửi form nhưng không tạo mục riêng.
- `id` phục vụ nhãn/DOM; `name` phục vụ dữ liệu gửi. `hidden` hoặc CSS ẩn không đồng nghĩa với disabled.
- `new FormData(form)` không tự mang theo nút submit đã được nhấp; hãy xét `event.submitter` và `FormData(form, submitter)` khi cần kiểm tra chính lần gửi đó.
- Kiểm tra dữ liệu ở cả **trình duyệt lẫn máy chủ**; HTML validation, disabled và readonly không thay thế xác thực nghiệp vụ hoặc bảo mật ở backend.

Khi xây dựng biểu mẫu trong **WEB_HTML**, hãy luôn suy luận theo **trạng thái hiện tại của từng điều khiển và submitter của chính lần gửi**. Nhờ đó, bạn có thể dự đoán đúng dữ liệu mà trình duyệt gửi đi, thiết kế các thao tác rõ ràng cho người dùng và giữ biểu mẫu có ngữ nghĩa, dễ tiếp cận ngay cả khi tài nguyên tải chậm hoặc JavaScript bị lỗi.
