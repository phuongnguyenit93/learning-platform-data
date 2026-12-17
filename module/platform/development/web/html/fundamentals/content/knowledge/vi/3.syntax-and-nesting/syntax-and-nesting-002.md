# Thuộc tính boolean và ý nghĩa của việc có hoặc không có thuộc tính

Trong HTML, nhiều thuộc tính có giá trị dạng chuỗi, chẳng hạn `type="email"` hay `lang="vi"`. Nhưng một nhóm thuộc tính hoạt động theo quy tắc khác: **thuộc tính boolean (boolean attributes)**. Với nhóm này, trình duyệt xác định trạng thái theo **việc thuộc tính có xuất hiện trên phần tử hay không**, thay vì đọc chữ `true` hoặc `false` bên trong giá trị.

Ví dụ:

```html
<button type="button" disabled>Chưa thể tiếp tục</button>
<button type="button">Có thể tiếp tục</button>
```

Nút thứ nhất bị vô hiệu hóa vì có thuộc tính `disabled`. Nút thứ hai không có `disabled` nên không bị thuộc tính này vô hiệu hóa.

Đây là kiến thức nền tảng của chương **Cú pháp và lồng phần tử** trong mô-đun **WEB_HTML**: viết cú pháp HTML đúng, hiểu cách trình duyệt phân tích mã nguồn thành DOM, sử dụng phần tử có ngữ nghĩa và bảo đảm biểu mẫu hay giao diện vẫn hoạt động hợp lý khi CSS hoặc JavaScript chưa tải xong.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện thuộc tính boolean và viết đúng các dạng cú pháp hợp lệ trong HTML.
- Giải thích tại sao `disabled="false"` hoặc `checked="false"` **vẫn bật** thuộc tính.
- Biết khi nào cần **thêm** và khi nào cần **xóa** thuộc tính để đổi trạng thái.
- Áp dụng `required`, `checked`, `selected`, `readonly`, `disabled`, `multiple` và những thuộc tính boolean phổ biến đúng ngữ cảnh.
- Phân biệt thuộc tính boolean HTML với thuộc tính có giá trị chuỗi như `aria-expanded="false"` hay `contenteditable="false"`.
- Kiểm tra thuộc tính trong DOM và tránh nhầm trạng thái ban đầu với trạng thái người dùng đã thay đổi.

## 2. Quy tắc cốt lõi: có là bật, không có là tắt

Xét hai phần tử nhập liệu:

```html
<input type="email" name="email" required>
<input type="email" name="email-phu">
```

Với loại nhập liệu hỗ trợ `required`:

- Ở ô thứ nhất, `required` **có mặt**, vì vậy ô bắt buộc nhập dữ liệu hợp lệ khi cơ chế kiểm tra ràng buộc của biểu mẫu được áp dụng.
- Ở ô thứ hai, `required` **vắng mặt**, vì vậy ô không bắt buộc chỉ bởi thuộc tính `required`.

Trình duyệt không tìm chuỗi `true` trong thuộc tính. Bản thân **sự hiện diện** đã biểu thị trạng thái đúng (true) theo nghĩa của thuộc tính đó.

### Các cách viết hợp lệ

Ba cách viết sau là tương đương đối với một thuộc tính boolean trong cú pháp **HTML**:

```html
<input type="text" disabled>
<input type="text" disabled="">
<input type="text" disabled="disabled">
```

Dùng dạng ngắn `disabled` thường dễ đọc nhất. Giá trị rỗng hoặc lặp lại đúng tên thuộc tính cũng là cách viết hợp lệ.

Lưu ý quan trọng: `disabled` là một thuộc tính boolean được định nghĩa trong HTML. Không phải cứ viết một thuộc tính bất kỳ mà không có giá trị thì thuộc tính ấy tự trở thành boolean.

### Vì sao `disabled="false"` không tắt được thuộc tính?

```html
<!-- Nút vẫn bị vô hiệu hóa -->
<button disabled="false">Lưu</button>

<!-- Nút vẫn bị vô hiệu hóa -->
<button disabled="0">Lưu</button>

<!-- Nút vẫn bị vô hiệu hóa -->
<button disabled="true">Lưu</button>

<!-- Nút không bị disabled -->
<button>Lưu</button>
```

Giá trị `"false"`, `"0"` hoặc `"true"` **không phải cách ghi chuẩn hợp lệ** cho thuộc tính boolean `disabled`, nhưng khi trình duyệt phân tích HTML, thuộc tính vẫn tồn tại và hiệu lực boolean vẫn được bật. Vì thế, nếu muốn tắt `disabled`, phải **bỏ thuộc tính khỏi thẻ**, chứ không thay nó bằng chuỗi `false`.

Bảng sau giúp phân biệt rõ:

| Mã HTML | Có thuộc tính `disabled`? | Kết quả |
| --- | --- | --- |
| `<button>Lưu</button>` | Không | Nút không bị vô hiệu hóa bởi `disabled`. |
| `<button disabled>Lưu</button>` | Có | Nút bị vô hiệu hóa. |
| `<button disabled="">Lưu</button>` | Có | Nút bị vô hiệu hóa. |
| `<button disabled="disabled">Lưu</button>` | Có | Nút bị vô hiệu hóa. |
| `<button disabled="false">Lưu</button>` | Có | Nút **vẫn** bị vô hiệu hóa; cách viết giá trị không hợp lệ. |

**Quy tắc ghi nhớ:** Với thuộc tính boolean HTML, hãy nghĩ theo hai thao tác **thêm thuộc tính** và **xóa thuộc tính**, không theo hai chuỗi ký tự `"true"` và `"false"`.

## 3. Những thuộc tính boolean thường gặp

Mỗi thuộc tính có ngữ nghĩa và phạm vi phần tử được phép sử dụng riêng. Bảng dưới đây mô tả các trường hợp phổ biến:

| Thuộc tính | Phần tử thường dùng | Ý nghĩa khi có mặt |
| --- | --- | --- |
| `disabled` | `input`, `button`, `select`, `textarea`, `fieldset`, `option`, `optgroup` | Vô hiệu hóa điều khiển hoặc nhóm điều khiển theo quy tắc của từng phần tử. |
| `required` | Các kiểu `input` được hỗ trợ, `select`, `textarea` | Yêu cầu đáp ứng ràng buộc nhập liệu trước khi biểu mẫu hợp lệ. |
| `readonly` | `input` ở các kiểu được hỗ trợ và `textarea` | Người dùng không thể tự sửa giá trị trực tiếp. |
| `checked` | `input type="checkbox"`, `input type="radio"` | Xác định trạng thái chọn **ban đầu**. |
| `selected` | `option` | Đánh dấu lựa chọn mặc định. |
| `multiple` | `select`, `input type="file"`, `input type="email"` | Cho phép nhiều giá trị theo quy tắc của điều khiển. |
| `autofocus` | Phần tử có thể được lấy tiêu điểm | Yêu cầu trình duyệt tự lấy tiêu điểm khi điều kiện cho phép. |
| `novalidate` | `form` | Bỏ qua bước kiểm tra ràng buộc tương tác mặc định khi gửi biểu mẫu. |
| `formnovalidate` | Nút gửi hoặc đầu vào kiểu gửi hỗ trợ thuộc tính này | Bỏ qua kiểm tra ràng buộc khi gửi bằng nút đó. |
| `open` | `details`, `dialog` | Cho biết nội dung đang được mở theo quy tắc của từng phần tử. |
| `controls` | `audio`, `video` | Yêu cầu hiển thị bộ điều khiển phát đa phương tiện. |
| `autoplay`, `loop` | `audio`, `video` | Yêu cầu tự phát hoặc lặp lại khi trình duyệt cho phép. |
| `muted`, `playsinline` | `video` | Tắt âm mặc định; hoặc ưu tiên phát nội tuyến trên thiết bị hỗ trợ. |
| `reversed` | `ol` | Đánh số thứ tự danh sách theo chiều giảm. |
| `inert` | Phần tử HTML và cây con của nó | Làm vùng nội dung không tương tác và không được lấy tiêu điểm theo cơ chế inert. |

Không suy ra rằng một thuộc tính có thể gắn lên **mọi** phần tử. Ví dụ, `disabled` không phải thuộc tính toàn cục để vô hiệu hóa bất kỳ `div` hay `a` nào.

### `disabled` và `required` trong biểu mẫu

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <label for="ma">Mã giới thiệu (nếu có)</label>
  <input id="ma" name="ma" type="text">

  <button type="submit">Đăng ký</button>
</form>
```

Ô email bắt buộc theo `required`, còn mã giới thiệu là tùy chọn. Nút gửi không bị vô hiệu hóa bởi `disabled`, nên người dùng có thể thực hiện gửi biểu mẫu theo hành vi mặc định của trình duyệt.

Không nên đặt `disabled` sẵn trên nút gửi rồi phụ thuộc hoàn toàn vào JavaScript để mở lại nếu biểu mẫu cần hoạt động ngay cả khi script tải chậm hoặc lỗi.

### `readonly` không đồng nghĩa với `disabled`

```html
<form action="/xac-nhan" method="post">
  <label for="ma-don">Mã đơn hàng</label>
  <input id="ma-don" name="maDon" value="DH-204" readonly>

  <label for="ghi-chu">Ghi chú</label>
  <input id="ghi-chu" name="ghiChu" value="Nội dung cũ" disabled>

  <button type="submit">Xác nhận</button>
</form>
```

Sự khác nhau quan trọng:

| Tính chất | `readonly` | `disabled` |
| --- | --- | --- |
| Cho phép người dùng sửa trực tiếp? | Không | Không |
| Thường cho phép nhận tiêu điểm? | Có, với điều khiển phù hợp | Không theo tương tác thông thường |
| Giá trị có được gửi cùng biểu mẫu? | Có, nếu điều khiển có tên và đáp ứng điều kiện gửi | Không |
| Tham gia kiểm tra ràng buộc biểu mẫu? | Không được kiểm tra như đầu vào cần nhập | Không tham gia |

Ở ví dụ, `maDon=DH-204` vẫn có thể được gửi, còn `ghiChu` bị vô hiệu hóa nên không được gửi. Việc máy chủ chấp nhận giá trị nào vẫn cần kiểm tra ở phía máy chủ: `readonly` không phải cơ chế bảo mật chống sửa dữ liệu.

Một điểm cần nhớ: nếu một điều khiển có `required` nhưng bị `disabled`, nó không chặn việc gửi biểu mẫu chỉ vì đang để trống. Đồng thời, `readonly` chỉ dùng trên các phần tử/kiểu điều khiển được HTML hỗ trợ; không thể dùng để biến `select` thành danh sách chỉ đọc.

## 4. `checked` và `selected`: trạng thái ban đầu

Với ô đánh dấu và nút radio, `checked` mô tả lựa chọn ban đầu trong HTML:

```html
<form action="/cai-dat" method="post">
  <label>
    <input type="checkbox" name="nhanEmail" checked>
    Nhận bản tin qua email
  </label>

  <fieldset>
    <legend>Chế độ hiển thị</legend>

    <label>
      <input type="radio" name="giaoDien" value="sang" checked>
      Sáng
    </label>

    <label>
      <input type="radio" name="giaoDien" value="toi">
      Tối
    </label>
  </fieldset>
</form>
```

Khi mới tải trang, ô nhận email và lựa chọn “Sáng” được đánh dấu theo markup. Nhưng người dùng có thể thay đổi lựa chọn trong lúc tương tác. Vì vậy:

- **Thuộc tính `checked` trong HTML** cho biết trạng thái mặc định được khai báo.
- **Thuộc tính DOM `element.checked`** cho biết trạng thái chọn **hiện tại** của ô đánh dấu hoặc radio.
- **Thuộc tính DOM `element.defaultChecked`** phản ánh giá trị mặc định tương ứng với thuộc tính HTML `checked`.

Với `<option>`, thuộc tính `selected` có vai trò tương tự trong lựa chọn mặc định:

```html
<label for="ngon-ngu">Ngôn ngữ giao diện</label>
<select id="ngon-ngu" name="ngonNgu">
  <option value="vi" selected>Tiếng Việt</option>
  <option value="en">English</option>
</select>
```

`option.defaultSelected` phản ánh thuộc tính `selected`, còn `option.selected` biểu thị trạng thái chọn hiện tại. Trình duyệt cũng có thể chọn một lựa chọn mặc định theo quy tắc của `select` ngay cả khi không có thuộc tính `selected`; đừng xem việc thiếu thuộc tính này là bằng chứng chắc chắn rằng không có lựa chọn nào đang được chọn.

### Lỗi dễ gặp

```html
<!-- Sai kỳ vọng: checkbox vẫn được đánh dấu ban đầu -->
<input type="checkbox" checked="false">

<!-- Đúng: không đánh dấu ban đầu -->
<input type="checkbox">
```

Muốn ô không được chọn khi trang khởi tạo, hãy bỏ `checked` khỏi HTML (trong tình huống thông thường, không có cơ chế khác đặt trạng thái).

## 5. Các ví dụ ngoài ô nhập liệu

### Cho phép chọn nhiều tệp

```html
<label for="tep">Đính kèm tệp</label>
<input id="tep" name="tep" type="file" multiple>
```

Có `multiple` nghĩa là người dùng có thể chọn nhiều tệp. Khi bỏ `multiple`, điều khiển trở về chế độ chọn một tệp theo hành vi chuẩn.

Với `select`, `multiple` cho phép lựa chọn nhiều mục:

```html
<label for="chu-de">Chọn các chủ đề quan tâm</label>
<select id="chu-de" name="chuDe" multiple>
  <option value="html">HTML</option>
  <option value="css">CSS</option>
  <option value="js">JavaScript</option>
</select>
```

Giao diện chọn nhiều mục tùy trình duyệt và nền tảng. Khi xử lý phía máy chủ, cần tính đến việc trường có thể gửi nhiều giá trị với cùng tên.

### Mở sẵn phần nội dung `details`

```html
<details open>
  <summary>Điều kiện tham gia</summary>
  <p>Người học nên biết cách tạo một tài liệu HTML cơ bản.</p>
</details>
```

`open` cho biết phần nội dung chi tiết đang mở. Viết `open="false"` vẫn khiến phần `details` ở trạng thái mở, vì thuộc tính vẫn có mặt.

### Hiển thị bộ điều khiển video

```html
<video controls width="480" preload="metadata">
  <source src="/media/huong-dan.mp4" type="video/mp4">
  Trình duyệt của bạn không phát được video này.
</video>
```

`controls` yêu cầu trình duyệt cung cấp điều khiển phát video. Đây cũng là ví dụ thiết kế có tính phục hồi: người dùng vẫn có thể điều khiển khi JavaScript không hoạt động. Các thuộc tính `autoplay`, `muted` hay `loop` cũng có ngữ nghĩa boolean, nhưng trình duyệt có thể hạn chế tự phát media theo chính sách riêng; sự có mặt của `autoplay` không bảo đảm nội dung sẽ tự chạy.

## 6. Cách trình duyệt đưa thuộc tính vào DOM

HTML được trình duyệt phân tích thành DOM. Khi nhìn thấy một thuộc tính boolean trên phần tử hỗ trợ nó, DOM lưu thuộc tính đó như một thuộc tính **đang hiện diện**. Bạn có thể kiểm tra điều này trong DevTools:

```html
<button id="nut-luu" type="button" disabled>Lưu thay đổi</button>
```

```js
const nut = document.querySelector("#nut-luu");

nut.hasAttribute("disabled");        // true
nut.getAttribute("disabled");        // "" nếu viết dạng ngắn như ví dụ
nut.disabled;                        // true

nut.removeAttribute("disabled");

nut.hasAttribute("disabled");        // false
nut.getAttribute("disabled");        // null
nut.disabled;                        // false
```

Ý nghĩa của từng API:

| API | Công dụng |
| --- | --- |
| `element.hasAttribute("disabled")` | Kiểm tra thuộc tính có tồn tại hay không, trả về boolean JavaScript. |
| `element.getAttribute("disabled")` | Đọc giá trị chuỗi của thuộc tính; trả về `null` khi không có thuộc tính. |
| `element.setAttribute("disabled", "")` | Thêm thuộc tính và bật trạng thái boolean. |
| `element.removeAttribute("disabled")` | Xóa thuộc tính và tắt trạng thái boolean. |
| `element.toggleAttribute("disabled", true)` | Đảm bảo thuộc tính có mặt. |
| `element.toggleAttribute("disabled", false)` | Đảm bảo thuộc tính vắng mặt. |
| `element.disabled = true/false` | Thay đổi thuộc tính boolean thông qua thuộc tính DOM phản chiếu của điều khiển được hỗ trợ. |

### Sai lầm khi thay đổi trạng thái bằng JavaScript

```js
const nut = document.querySelector("#nut-luu");

// SAI: chuỗi "false" vẫn khiến thuộc tính disabled có mặt.
nut.setAttribute("disabled", "false");

// ĐÚNG: xóa thuộc tính.
nut.removeAttribute("disabled");

// Hoặc dùng thuộc tính DOM boolean được hỗ trợ.
nut.disabled = false;
```

Có thể viết logic bật/tắt theo một điều kiện boolean của JavaScript:

```js
const dangXuLy = true;
const nut = document.querySelector("#nut-luu");

// Khi dangXuLy là true, nút bị disabled.
nut.disabled = dangXuLy;

// Khi điều kiện đổi thành false, nút được mở lại.
nut.disabled = false;
```

Trên các phần tử thích hợp, thuộc tính DOM phản chiếu như `.disabled` nhận giá trị `true`/`false` **thật của JavaScript**. Không nhầm các giá trị này với các chuỗi ký tự trong mã HTML như `disabled="false"`.

### Thuộc tính HTML và trạng thái hiện tại có thể khác nhau

Hãy xét:

```html
<input id="dong-y" type="checkbox" checked>
```

```js
const o = document.querySelector("#dong-y");

o.hasAttribute("checked"); // true: thuộc tính mặc định tồn tại
o.defaultChecked;          // true: mặc định là được chọn
o.checked;                 // true lúc đầu

// Giả sử người dùng bỏ dấu chọn:
o.checked = false;

o.hasAttribute("checked"); // vẫn là true
o.defaultChecked;          // vẫn là true
o.checked;                 // false: trạng thái hiện tại
```

Đây không phải lỗi của trình duyệt. `checked` là thuộc tính HTML xác định **mặc định ban đầu**, còn `.checked` phản ánh lựa chọn hiện tại. Khi điều tra lỗi biểu mẫu, cần xác định bạn đang đọc **markup mặc định** hay **giá trị hiện tại**.

## 7. Những thuộc tính giống boolean nhưng không phải boolean HTML

Không thể áp dụng quy tắc “có là bật” cho tất cả thuộc tính nhìn như chỉ có hai trạng thái.

| Thuộc tính | Nhóm giá trị | Ví dụ và cách hiểu |
| --- | --- | --- |
| `disabled` | Boolean HTML | `disabled="false"` vẫn vô hiệu hóa vì thuộc tính có mặt. |
| `aria-expanded` | Thuộc tính ARIA dùng giá trị dạng chuỗi | `aria-expanded="false"` mô tả trạng thái chưa mở cho công nghệ hỗ trợ. |
| `aria-hidden` | Thuộc tính ARIA dùng giá trị dạng chuỗi | `aria-hidden="false"` không có nghĩa là “ẩn nội dung”; giá trị mô tả nội dung không bị ẩn khỏi cây trợ năng bởi thuộc tính này. |
| `contenteditable` | Thuộc tính liệt kê giá trị (enumerated) | `contenteditable="false"` có ý nghĩa: vùng không cho chỉnh sửa. |
| `draggable` | Thuộc tính liệt kê giá trị | `draggable="false"` có ý nghĩa: phần tử không được kéo bằng hành vi kéo HTML mặc định. |
| `spellcheck` | Thuộc tính liệt kê giá trị | `spellcheck="false"` biểu thị không yêu cầu kiểm tra chính tả. |
| `autocomplete` | Thuộc tính chuỗi/từ khóa | `autocomplete="off"` là một giá trị có ý nghĩa, không phải tắt thuộc tính bằng cách xóa. |

Ví dụ:

```html
<!-- Boolean HTML: có disabled nghĩa là vô hiệu hóa -->
<button disabled>Không thể bấm</button>

<!-- ARIA: "false" là giá trị có nghĩa -->
<button type="button" aria-expanded="false">Câu hỏi thường gặp</button>

<!-- Enumerated: "false" có nghĩa riêng -->
<div contenteditable="false">Đoạn văn không chỉnh sửa tại chỗ</div>
```

`aria-expanded="false"` chỉ truyền đạt trạng thái cho công nghệ hỗ trợ; bản thân thuộc tính này **không tự triển khai** logic mở/đóng nội dung. Tương tự, `aria-disabled="true"` không tự vô hiệu hóa hành vi tương tác như `disabled` trên điều khiển HTML hỗ trợ. Cần kết hợp đúng ngữ nghĩa và hành vi.

**Lưu ý về `hidden`:** Trong HTML hiện đại, `hidden` là thuộc tính có các trạng thái, bao gồm `hidden` và `until-found`; vì vậy không nên xem nó là ví dụ đơn giản nhất của nhóm boolean thuần. Chẳng hạn, `hidden="until-found"` có cách hoạt động đặc thù khác `hidden` thông thường.

## 8. Cú pháp đúng chưa đủ: phải đặt thuộc tính đúng phần tử

Trình duyệt có thể chấp nhận một thuộc tính lạ trong cây DOM mà không cấp cho nó hành vi mong muốn.

```html
<!-- Không có cơ chế HTML chuẩn làm div bị disabled như button -->
<div disabled>Thông tin quan trọng</div>

<!-- Không thể vô hiệu hóa liên kết chỉ bằng disabled -->
<a href="/thanh-toan" disabled>Thanh toán</a>

<!-- Đúng: nút hỗ trợ disabled -->
<button type="button" disabled>Thanh toán</button>
```

Nếu một hành động bị vô hiệu hóa về mặt nghiệp vụ, hãy chọn **phần tử phù hợp với hành động**. Nút tương tác thường nên là `button`; liên kết điều hướng thường nên là `a` với `href`. Nếu giao diện phải giữ liên kết nhưng muốn chặn hành động tạm thời, cần thiết kế trạng thái và xử lý tương tác phù hợp, không chỉ gắn `disabled` tùy ý lên `a`.

### Ảnh hưởng đến khả năng tiếp cận và gửi biểu mẫu

Với điều khiển biểu mẫu hỗ trợ `disabled`:

- Trình duyệt thường loại điều khiển khỏi thứ tự lấy tiêu điểm và ngăn tương tác trực tiếp.
- Giá trị của điều khiển **không được gửi** trong dữ liệu biểu mẫu.
- Điều khiển không tham gia bước kiểm tra ràng buộc.
- Người dùng cần được cung cấp hướng dẫn rõ ràng nếu một thao tác chưa có sẵn; màu xám đơn thuần không luôn đủ để giải thích nguyên nhân.

`disabled` trên `fieldset` còn có thể ảnh hưởng đến các điều khiển con, ngoại trừ trường hợp đặc biệt của phần tử `legend` đầu tiên. Vì thế, khi một điều khiển bất ngờ không tương tác được, hãy kiểm tra cả cấu trúc phần tử tổ tiên.

Đối với điều khiển có giá trị quan trọng cần được gửi dù người dùng không được sửa, hãy cân nhắc `readonly` trên kiểu đầu vào được hỗ trợ hoặc thiết kế cách gửi dữ liệu tương ứng. Bất kể giao diện dùng cách nào, máy chủ phải tự xác thực dữ liệu nhận được.

## 9. Bốn lỗi thường gặp và cách sửa

### Lỗi 1: Viết `checked="false"` để bỏ chọn

```html
<!-- Sai: checkbox vẫn được chọn mặc định -->
<input type="checkbox" name="dongY" checked="false">

<!-- Đúng: không chọn mặc định -->
<input type="checkbox" name="dongY">
```

### Lỗi 2: Gắn `required="false"` khi muốn trường tùy chọn

```html
<!-- Sai: email vẫn được yêu cầu -->
<input type="email" name="email" required="false">

<!-- Đúng: email là trường tùy chọn -->
<input type="email" name="email">
```

### Lỗi 3: Nhầm các chuỗi thuộc tính với boolean JavaScript

```js
// Sai: đối số thứ hai được chuyển thành chuỗi "false".
input.setAttribute("required", false);

// Đúng: bỏ thuộc tính.
input.removeAttribute("required");

// Hoặc dùng thuộc tính DOM:
input.required = false;
```

### Lỗi 4: Giả định thiếu thuộc tính luôn đồng nghĩa với một trạng thái giao diện cố định

Ví dụ, `<input type="checkbox">` không có `checked` xác định trạng thái mặc định ban đầu là không chọn, nhưng sau đó người dùng có thể tự chọn. Với `<select>`, trình duyệt có thể tự xác định mục đang chọn khi markup không có `selected`. Luôn phân biệt **mặc định trong HTML**, **trạng thái DOM hiện tại**, và những quy tắc riêng của từng loại điều khiển.

## 10. Bài thực hành: sửa biểu mẫu đăng ký

**Bối cảnh.** Một trang tiếng Việt cần biểu mẫu đăng ký nhận thông tin:

- Email là trường **bắt buộc**.
- Ô “Nhận bản tin” **không được chọn sẵn**, để người dùng tự quyết định.
- Nút “Đăng ký” phải **có thể bấm ngay**; trang vẫn dùng được khi JavaScript chưa chạy.

Mã hiện tại có ba lỗi về thuộc tính boolean:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Đăng ký</title>
</head>
<body>
  <main>
    <h1>Đăng ký tài khoản</h1>

    <form action="/dang-ky" method="post">
      <label for="email">Email</label>
      <input id="email" name="email" type="email" required="false">

      <label>
        <input type="checkbox" name="nhanBanTin" checked="false">
        Nhận bản tin
      </label>

      <button type="submit" disabled="false">Đăng ký</button>
    </form>
  </main>
</body>
</html>
```

**Yêu cầu:**

1. Sửa markup để đáp ứng đúng ba điều kiện nghiệp vụ.
2. Giải thích vì sao mỗi thuộc tính có giá trị `"false"` trong mã cũ không tạo ra trạng thái mong muốn.
3. Nêu cách kiểm tra nút gửi bằng DevTools để biết nó có thuộc tính `disabled` hay không.

<details>
<summary>Đáp án để tự đối chiếu</summary>

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Đăng ký</title>
</head>
<body>
  <main>
    <h1>Đăng ký tài khoản</h1>

    <form action="/dang-ky" method="post">
      <label for="email">Email</label>
      <input id="email" name="email" type="email" required>

      <label>
        <input type="checkbox" name="nhanBanTin">
        Nhận bản tin
      </label>

      <button type="submit">Đăng ký</button>
    </form>
  </main>
</body>
</html>
```

Giải thích:

- Giữ `required` ở ô email vì trường này bắt buộc. Viết ngắn gọn `required` là đủ.
- Xóa `checked` ở ô nhận bản tin vì người dùng chưa đồng ý từ mặc định.
- Xóa `disabled` ở nút gửi để nút có thể được sử dụng.
- Cả ba giá trị `"false"` trong mã cũ đều không “tắt” thuộc tính boolean: chúng vẫn tạo ra thuộc tính **có mặt**.

Có thể kiểm tra nút trong Console bằng cách chọn nút của biểu mẫu rồi gọi:

```js
const nutGui = document.querySelector('button[type="submit"]');
nutGui.hasAttribute("disabled"); // false
nutGui.disabled;                 // false
```

</details>

## 11. Ghi nhớ

- Với thuộc tính boolean HTML, **có mặt là bật, vắng mặt là tắt** theo nghĩa của thuộc tính đó.
- Các dạng `disabled`, `disabled=""` và `disabled="disabled"` là những cách viết hợp lệ, tương đương trong HTML.
- `disabled="false"`, `required="false"` hay `checked="false"` **không tắt** thuộc tính; hãy **xóa thuộc tính**.
- Dùng thuộc tính đúng loại phần tử và đúng ý nghĩa: `disabled` khác `readonly`; `checked` và `selected` mô tả mặc định, không luôn phản ánh trạng thái hiện tại.
- Phân biệt boolean HTML với thuộc tính nhận chuỗi `"true"`/`"false"` như `aria-expanded` hoặc `contenteditable`.
- Khi thay đổi giao diện bằng JavaScript, dùng API DOM như `removeAttribute()`, `toggleAttribute()` hoặc thuộc tính boolean phù hợp như `.disabled`.
- Viết HTML đúng cú pháp và ngữ nghĩa giúp biểu mẫu, điều khiển và nội dung đa phương tiện hoạt động ổn định ngay cả khi tài nguyên khác tải chậm hoặc gặp lỗi.
