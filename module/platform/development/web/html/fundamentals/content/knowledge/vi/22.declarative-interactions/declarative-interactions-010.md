# Điều khiển `dialog` và `popover` bằng `command`, `commandfor` và nút có `type` phù hợp

Một trang học HTML có thể có nút **“Xem gợi ý”** mở khung thông tin nhỏ và nút **“Xác nhận nộp bài”** mở hộp thoại yêu cầu người học kiểm tra lại quyết định. Trước đây, các thao tác này thường cần JavaScript gọi `showModal()`, `close()`, `showPopover()` hoặc `hidePopover()`. HTML hiện có thể biểu đạt nhiều thao tác tương ứng **ngay bằng thuộc tính trên `<button>`**.

Hai thuộc tính chính:

- `commandfor`: xác định **phần tử đích** bằng `id`, ví dụ `commandfor="hop-xac-nhan"`.
- `command`: xác định **lệnh** áp dụng cho đích, ví dụ `command="show-modal"`.

Ví dụ ngắn:

```html
<button type="button"
        commandfor="hop-thoai"
        command="show-modal">
  Mở hộp thoại
</button>

<dialog id="hop-thoai" aria-labelledby="tieu-de-hop">
  <h2 id="tieu-de-hop">Xem trước nội dung</h2>
  <p>Hãy kiểm tra bài thực hành trước khi gửi.</p>

  <button type="button"
          commandfor="hop-thoai"
          command="request-close">
    Đóng
  </button>
</dialog>
```

Trong trình duyệt hỗ trợ **Invoker Commands API**, nút “Mở hộp thoại” có thể mở `dialog` ở chế độ **modal** mà không cần tác giả viết listener JavaScript chỉ để mở/đóng. Nút “Đóng” gửi một **yêu cầu đóng**, cho phép quy trình `cancel` được xử lý trước khi hộp thoại thực sự đóng.

**Chi tiết đặc biệt quan trọng của bài này:** nên khai báo `type="button"` trên **mọi nút chuyên dùng để điều khiển dialog/popover**. `type="submit"` dành cho gửi biểu mẫu; `type="reset"` dành cho đặt lại biểu mẫu. Nút thiếu `type` có quy tắc mặc định phức tạp, và khi nằm trong một form, nút có `command`/`commandfor` nhưng để `type` tự động có thể **không thực thi lệnh**. Chỉ “thêm `commandfor`” không thay thế được việc chọn đúng loại nút.

Bài thuộc chương **Tương tác khai báo** của mô-đun **WEB_HTML**: xây dựng trang đúng ngữ nghĩa, dễ tiếp cận, phân tích thành DOM và tiếp tục cung cấp nội dung cốt lõi khi JavaScript hoặc tài nguyên khác không tải được.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết nút `commandfor` + `command` để điều khiển `<dialog>` và phần tử có thuộc tính `popover`.
2. Giải thích chính xác vai trò của `id` trên đích và giá trị `commandfor` trên nút.
3. Phân biệt các lệnh `show-modal`, `close`, `request-close`, `show-popover`, `hide-popover` và `toggle-popover`.
4. Chọn `type="button"`, `type="submit"`, `type="reset"` đúng mục đích, đặc biệt khi nút nằm trong `form`.
5. Hiểu **Auto state** của nút thiếu `type` và vì sao nút command bên trong form có thể không chạy lệnh.
6. Phân biệt `dialog` modal với `popover="auto"` và `popover="manual"` về focus, nền trang và cách đóng.
7. Biết tác dụng của `cancel`, `close`, `returnValue` và `CommandEvent`; hiểu lệnh tùy biến `--...` **cần JavaScript để xử lý**.
8. Giữ chức năng tìm hiểu thông tin bằng liên kết hoặc `details` khi trình duyệt cũ không hỗ trợ command.
9. Kiểm thử bằng bàn phím, công nghệ hỗ trợ, DevTools và chế độ tắt JavaScript.
10. Tránh nhầm **đóng dialog** với **gửi dữ liệu thật hoặc thực hiện một thao tác quan trọng ở máy chủ**.

## 2. Tương tác khai báo: HTML diễn đạt hành động ở đâu?

Một cặp nút–đích có thể mô tả bằng HTML:

```text
button
├── type="button"           → Nút điều khiển, không gửi form
├── commandfor="tro-giup"   → ID của phần tử đích
└── command="toggle-popover"→ Hành động cần thực hiện
               │
               ▼
div id="tro-giup" popover="auto"
└── Nội dung trợ giúp hiển thị khi mở
```

Ví dụ:

```html
<button type="button"
        commandfor="tro-giup"
        command="toggle-popover">
  Xem gợi ý
</button>

<div id="tro-giup" popover="auto">
  <p>Hãy đặt nhãn <code>label</code> cho trường nhập.</p>
</div>
```

Trình duyệt hỗ trợ chuẩn sẽ biết **nút nào** điều khiển **phần tử nào** và **thao tác nào** cần thực hiện khi người dùng kích hoạt nút.

So với đoạn JavaScript tương đương:

```js
const button = document.querySelector("#nut-goi-y");
const popover = document.querySelector("#tro-giup");

button.addEventListener("click", () => {
  popover.togglePopover();
});
```

cách khai báo thường có lợi ở những tác vụ tích hợp sẵn vì trình duyệt xử lý liên kết và hành vi mà không cần chờ đoạn script tải và thực thi. Tuy nhiên, **không phải mọi tác vụ đều là lệnh tích hợp**. Lưu dữ liệu, thanh toán, gọi API hay lệnh tùy biến vẫn cần xử lý thực tế thích hợp.

## 3. Cú pháp `commandfor` và `command`

Cấu trúc tổng quát:

```html
<button type="button"
        commandfor="id-cua-dich"
        command="ten-lenh">
  Tên hành động
</button>

<!-- Đích phải có đúng id ở cùng cây với nút -->
<dialog id="id-cua-dich">
  ...
</dialog>
```

Quy tắc:

- `commandfor` chứa **giá trị ID**, **không có dấu `#`**.
- Phần tử đích phải tồn tại, có `id` phù hợp và nằm trong **cùng cây DOM** với nút.
- `command` chọn lệnh tích hợp hợp lệ, hoặc chuỗi tùy biến bắt đầu bằng `--`.
- Lệnh phải phù hợp với loại đích: `show-modal` áp dụng cho `dialog`, còn `toggle-popover` nhắm đến phần tử dùng cơ chế popover.
- Nút không bị `disabled` và có hành vi kích hoạt phù hợp.
- Nếu ID bị trùng hoặc nút trỏ nhầm phần tử, kết quả có thể sai hoặc không có hành động.
- Với các trường hợp thông thường, mỗi nút chỉ nên có **một đích và một ý định rõ ràng**.

Ví dụ sai:

```html
<!-- Sai: commandfor không dùng cú pháp CSS selector -->
<button type="button"
        commandfor="#hop"
        command="show-modal">
  Mở
</button>

<dialog id="hop">Nội dung</dialog>
```

Sửa thành:

```html
<button type="button"
        commandfor="hop"
        command="show-modal">
  Mở
</button>
```

### `commandfor` khác `aria-controls`

`commandfor` là một thuộc tính **hành vi**: trình duyệt dùng nó để xác định phần tử nhận lệnh. `aria-controls` chỉ diễn đạt mối quan hệ tiếp cận, **không tự mở/đóng** một phần tử. Không nên thay thế `commandfor` bằng `aria-controls` rồi mong có hành vi command.

## 4. Sáu lệnh tích hợp cần biết

| Giá trị `command` | Loại đích phù hợp | Hành vi chính |
| --- | --- | --- |
| `show-modal` | `dialog` | Mở hộp thoại ở chế độ modal. |
| `close` | `dialog` | Đóng hộp thoại, không thực hiện chuỗi “yêu cầu đóng có thể bị hủy” như `request-close`. |
| `request-close` | `dialog` | Yêu cầu đóng; có thể phát `cancel` và cho phép ngăn đóng khi điều kiện áp dụng. |
| `show-popover` | Phần tử có `popover` | Hiển thị nếu đang ẩn. |
| `hide-popover` | Phần tử có `popover` | Ẩn nếu đang hiển thị. |
| `toggle-popover` | Phần tử có `popover` | Đảo giữa hiện và ẩn. |

Ngoài ra, có **custom command**, ví dụ `command="--toggle-hint"`. Lệnh tùy biến phát sự kiện `command` trên phần tử đích để **mã JavaScript xử lý**; nó không có một hành động mặc định như mở dialog hay popover.

### Một lệnh không hợp lệ không biến thành lệnh khác

```html
<!-- Không đúng: show-modal không phải lệnh chung để mở div -->
<button type="button"
        commandfor="hop-thong-tin"
        command="show-modal">
  Mở
</button>

<div id="hop-thong-tin">Thông tin</div>
```

`div` không phải `dialog`; lệnh `show-modal` không phù hợp. Nếu muốn modal, dùng `<dialog>`. Nếu chỉ muốn một popover không modal, đặt `popover` lên phần tử đích và dùng `show-popover` hoặc `toggle-popover`.

## 5. Chọn `type` đúng: phần quan trọng nhất khi dùng command

Một nút HTML có thể thuộc các loại:

- `type="button"`: nút hành động tại giao diện, thích hợp để gửi lệnh cho dialog/popover.
- `type="submit"`: gửi dữ liệu của form có liên kết với nút.
- `type="reset"`: đặt lại các điều khiển của form.

Cần phân biệt **thuộc tính `type` vắng mặt** và **giá trị `type` được khai báo rõ**.

### Trường hợp A — Nút command nằm ngoài form

```html
<button commandfor="chi-tiet" command="toggle-popover">
  Chi tiết
</button>

<div id="chi-tiet" popover>
  Nội dung chi tiết
</div>
```

Khi nút **không có form owner** và trình duyệt hỗ trợ API, nút ở trạng thái `type` tự động có thể thực thi command. Nhưng vẫn nên viết `type="button"` cho rõ ý định và bảo vệ mã nếu nút được chuyển vào form trong tương lai.

### Trường hợp B — Nút command nằm trong form

```html
<form action="/tai-lieu" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q">

  <!-- Có rủi ro không thực thi command do type ở Auto state -->
  <button commandfor="meo" command="toggle-popover">
    Xem mẹo
  </button>

  <button type="submit">Tìm kiếm</button>
</form>

<div id="meo" popover>
  Dùng từ khóa ngắn, rõ nghĩa.
</div>
```

**Điểm tinh tế của HTML Standard hiện hành:** nút thiếu `type` có **Auto state**. Sự hiện diện của `command` hoặc `commandfor` khiến nút **không được phân loại là submit button** trong nhánh mặc định này; tuy nhiên, khi nút có **form owner**, thuật toán kích hoạt **trả về sớm với Auto state**, nên **command cũng không chạy**. Kết quả có thể là “nhấn Xem mẹo mà không xảy ra gì”, không phải luôn là gửi form.

Sửa:

```html
<form action="/tai-lieu" method="get">
  <label for="q2">Từ khóa</label>
  <input id="q2" name="q">

  <button type="button"
          commandfor="meo2"
          command="toggle-popover">
    Xem mẹo
  </button>

  <button type="submit">Tìm kiếm</button>
</form>

<div id="meo2" popover>
  Dùng từ khóa ngắn, rõ nghĩa.
</div>
```

Cách này diễn đạt tường minh: nút thứ nhất **điều khiển popover**, nút thứ hai **gửi form**.

### Trường hợp C — Lỡ viết `type="submit"` cùng command

```html
<form action="/dang-ky" method="post">
  <input name="email" type="email">

  <!-- Sai mục đích: đây là nút submit -->
  <button type="submit"
          commandfor="xac-nhan"
          command="show-modal">
    Xem xác nhận
  </button>
</form>

<dialog id="xac-nhan">Kiểm tra trước khi gửi.</dialog>
```

Vì nút có `type="submit"` và form owner, **hành vi gửi form được ưu tiên**; không nên mong nó thực hiện lệnh mở dialog. Đây là lỗi đáng chú ý vì có thể gây **gửi dữ liệu khi người dùng chỉ muốn xem trước**.

### Trường hợp D — Lỡ viết `type="reset"`

```html
<form>
  <input name="email" value="hocvien@example.org">

  <!-- Có thể đặt lại form, không phải mở popover -->
  <button type="reset"
          commandfor="help"
          command="show-popover">
    Hướng dẫn
  </button>
</form>
```

Nếu nút gắn form và là reset button, kích hoạt sẽ **đặt lại form**, thay vì điều khiển popover theo ý định. Đừng dùng `reset` cho các nút thuần giao diện.

### Bảng quyết định nhanh

| Tình huống | `type` nên dùng |
| --- | --- |
| Mở/đóng dialog | `button` |
| Hiện/ẩn/toggle popover | `button` |
| Lưu dữ liệu trên máy chủ qua form | `submit` |
| Đặt lại trường nhập khi người dùng chủ động chọn | `reset`, nhưng phải cân nhắc |
| Nút chỉ chạy một đoạn JS tại chỗ | `button` |
| Nút command ở ngoài form | Vẫn nên `button` để mã rõ ràng |
| Nút command ở trong form hoặc dùng `form="id"` | **Bắt buộc chọn `button` tường minh nếu muốn hành vi command đáng tin cậy** |

**Nguyên tắc thiết kế:** không dùng nút có `command` như một cách “vừa mở dialog vừa nộp form” trong một lần kích hoạt. Hãy tách **xem/xác nhận** khỏi **gửi dữ liệu thật**.

## 6. Ví dụ cơ bản: mở và đóng `<dialog>` không cần script

```html
<button type="button"
        commandfor="huong-dan"
        command="show-modal">
  Đọc hướng dẫn
</button>

<dialog id="huong-dan" aria-labelledby="tieu-de-hd">
  <h2 id="tieu-de-hd">Hướng dẫn nộp bài</h2>
  <p>
    Chuẩn bị tệp HTML, kiểm tra cấu trúc tài liệu
    rồi sử dụng nút Gửi bài ở trang chính.
  </p>

  <button type="button"
          commandfor="huong-dan"
          command="close">
    Đã hiểu
  </button>
</dialog>
```

Khi được hỗ trợ:

1. Người dùng kích hoạt **Đọc hướng dẫn**.
2. Trình duyệt nhận `show-modal` và mở `dialog#huong-dan`.
3. Dialog được hiển thị trên **top layer**; nền bên ngoài được hạn chế tương tác khi dialog ở modal.
4. Người dùng có thể kích hoạt **Đã hiểu**, sử dụng `close` để đóng.
5. Trình duyệt xử lý phần lớn cơ chế modal/focus theo chuẩn, nhưng vẫn cần kiểm tra nội dung và thứ tự tiêu điểm của ứng dụng.

### Vì sao dùng `aria-labelledby`?

`dialog` nên có **tên dễ tiếp cận**. Ở ví dụ, tiêu đề `h2` có `id`, còn `aria-labelledby` cho trình đọc màn hình cơ sở xác định tên hộp thoại. Chỉ có câu “Đây là một cửa sổ” không phải tên đủ rõ cho mọi tình huống.

### Vì sao không thêm `open` ngay từ đầu?

```html
<!-- Không dùng open như cách thay show-modal -->
<dialog open>Thông tin</dialog>
```

`open` làm dialog hiển thị ở trạng thái **không modal** theo cách khai báo. Nó không tương đương với việc gọi `showModal()` hoặc dùng `command="show-modal"`: không có các đảm bảo modal tương ứng về nền và tương tác. Muốn mở modal đúng cách, hãy dùng lệnh hoặc phương thức modal của dialog.

## 7. `close` và `request-close` không giống nhau

Hai lệnh đều có thể khiến dialog đóng nhưng **con đường xử lý khác nhau**:

```html
<dialog id="kiem-tra" aria-labelledby="tieu-de-kt">
  <h2 id="tieu-de-kt">Kiểm tra thay đổi</h2>
  <p>Hãy xem lại nội dung trước khi rời hộp thoại.</p>

  <button type="button"
          commandfor="kiem-tra"
          command="close"
          value="done">
    Đóng ngay
  </button>

  <button type="button"
          commandfor="kiem-tra"
          command="request-close"
          value="cancel">
    Yêu cầu đóng
  </button>
</dialog>
```

| Lệnh | Hành vi |
| --- | --- |
| `close` | Đóng dialog trực tiếp theo thuật toán đóng; phát `close` khi dialog thực sự đóng. |
| `request-close` | Gửi yêu cầu đóng, có thể phát `cancel` trước; nếu không bị ngăn, tiếp tục đóng và phát `close`. |
| Esc / thao tác đóng của nền tảng | Thường đi qua cơ chế yêu cầu đóng tương ứng, nhưng khả năng hủy `cancel` còn tùy ngữ cảnh và user activation. |

### Khi nào nên chọn `request-close`?

Khi có thể cần **hỏi lại hoặc ngăn việc rời dialog do chưa lưu dữ liệu**. Ví dụ, nếu người dùng đang sửa bài nháp, mã ứng dụng có thể lắng nghe `cancel` và ngăn đóng khi việc đóng sẽ làm mất nội dung.

```js
const dialog = document.querySelector("#kiem-tra");
let changesNotSaved = false;

dialog.addEventListener("cancel", (event) => {
  if (changesNotSaved && event.cancelable) {
    event.preventDefault();
    // Ứng dụng thật cần thông báo cho người dùng
    // cách lưu hoặc bỏ các thay đổi.
  }
});
```

`request-close` là **lệnh tích hợp không cần JS** khi bạn chỉ muốn đóng. Script ở đây chỉ thêm quy tắc nghiệp vụ khi thật sự cần ngăn đóng.

**Không gắn `preventDefault()` một cách vô điều kiện** rồi khiến người dùng không có lối ra khỏi modal. Hãy cung cấp nút hoặc quy trình rõ ràng cho việc lưu, bỏ thay đổi và rời hộp thoại.

## 8. `value` của nút đóng và `dialog.returnValue`

Một nút có lệnh `close` hoặc `request-close` có thể truyền giá trị của chính nó làm `returnValue` của dialog khi thao tác đóng diễn ra.

```html
<button type="button"
        commandfor="ket-qua"
        command="show-modal">
  Chọn phản hồi
</button>

<dialog id="ket-qua" aria-labelledby="tieu-de-kq">
  <h2 id="tieu-de-kq">Bạn đã xem hướng dẫn chưa?</h2>

  <button type="button"
          commandfor="ket-qua"
          command="close"
          value="later">
    Để sau
  </button>

  <button type="button"
          commandfor="ket-qua"
          command="close"
          value="read">
    Đã xem
  </button>
</dialog>
```

Nếu có JS theo dõi kết quả:

```js
const dialog = document.querySelector("#ket-qua");

dialog.addEventListener("close", () => {
  console.log("returnValue:", dialog.returnValue);
});
```

Giá trị có thể là `"later"` hoặc `"read"` khi người dùng chọn các nút tương ứng.

**Cảnh báo:** `returnValue` chỉ mô tả cách dialog kết thúc tại **trình duyệt**. Nó **không đồng nghĩa một bản ghi đã được lưu**, không gửi POST và không tự cập nhật dữ liệu server. Với tác vụ quan trọng, kết quả đóng dialog không phải bằng chứng thành công ở backend.

Nếu dialog được đóng bằng Esc hoặc một cơ chế khác, đừng giả định `returnValue` chắc chắn có một trong các giá trị vừa nêu; cần thiết kế trạng thái mặc định và xử lý đúng đường đóng.

## 9. Phân biệt `command="close"` với `form method="dialog"`

HTML còn có một cách đóng dialog qua biểu mẫu:

```html
<dialog id="bo-loc">
  <form method="dialog">
    <p>Chọn một phương án:</p>
    <button type="submit" value="ok">Xong</button>
  </form>
</dialog>
```

Form có `method="dialog"` đóng dialog theo cơ chế biểu mẫu đặc biệt; **không gửi HTTP POST hoặc GET tới máy chủ**. Nó phù hợp với một số tương tác kết thúc hội thoại trong trình duyệt.

So sánh:

- `<button type="button" command="close" commandfor="...">`: gửi **lệnh đóng** đến dialog chỉ định.
- `<form method="dialog"><button type="submit">`: submit form theo **chế độ dialog**, không thực hiện HTTP request thông thường.
- `<form method="post"><button type="submit">`: gửi dữ liệu tới máy chủ; **không mặc định chỉ là thao tác đóng dialog**.

Khi một dialog chứa form để **lưu dữ liệu thật**, đừng đổi tất cả nút sang `command="close"` rồi kỳ vọng dữ liệu sẽ được gửi. Dùng nút submit cho hành động lưu và nút command `type="button"` cho hành động đóng/hủy.

## 10. Dialog có form: nút hủy và nút gửi phải tách rõ

Một ví dụ điển hình:

```html
<button type="button"
        commandfor="dang-ky"
        command="show-modal">
  Mở đăng ký
</button>

<dialog id="dang-ky" aria-labelledby="dang-ky-title">
  <h2 id="dang-ky-title">Đăng ký bài học</h2>

  <form action="/dang-ky-bai-hoc" method="post">
    <label for="email">Email</label>
    <input id="email"
           name="email"
           type="email"
           required>

    <button type="button"
            commandfor="dang-ky"
            command="request-close">
      Hủy
    </button>

    <button type="submit">
      Gửi đăng ký
    </button>
  </form>
</dialog>
```

Kết quả:

| Nút | Loại | Tác dụng |
| --- | --- | --- |
| Mở đăng ký | `button` | Mở modal. |
| Hủy | `button` | Yêu cầu đóng dialog; **không gửi form**. |
| Gửi đăng ký | `submit` | Kiểm tra ràng buộc và yêu cầu gửi form POST; máy chủ xử lý. |

Nếu người dùng nhấn **Enter** trong trường email, trình duyệt có thể gửi form theo quy tắc implicit submission, thông qua nút submit hợp lệ theo thứ tự của form. Nút Hủy không phải submit button, nên không được dùng làm default submit button chỉ vì nó xuất hiện trước trong DOM.

### Vấn đề thực tế: lỗi mạng và phản hồi máy chủ

Nếu nút **Gửi đăng ký** tạo POST, không nên coi dialog đã đóng hay `returnValue` có giá trị là bằng chứng lưu thành công. Phía máy chủ cần xác thực email, quyền đăng ký và bảo vệ phù hợp; phản hồi hoặc chuyển hướng phải nêu rõ thành công/lỗi.

### Liên kết dự phòng

Nếu ứng dụng phải phục vụ trình duyệt cũ chưa có `command`/`commandfor`, nên có **một trang đăng ký độc lập**:

```html
<p>
  <a href="/dang-ky-bai-hoc">
    Mở trang đăng ký riêng
  </a>
</p>
```

Đường dẫn minh họa cần được máy chủ triển khai cho GET để render form và POST để xử lý. Liên kết này còn hữu ích khi người dùng muốn mở chức năng trong tab khác.

## 11. Popover là gì và khác dialog modal ở đâu?

`popover` là thuộc tính toàn cục của HTML cho phép phần tử hiển thị tạm thời trên **top layer**. Nó phù hợp với thông tin bổ trợ, một bảng chọn nhỏ, bộ lọc phụ hoặc khung trợ giúp.

```html
<button type="button"
        commandfor="meo-hoc"
        command="toggle-popover">
  Mẹo học nhanh
</button>

<div id="meo-hoc" popover="auto">
  <p>Hãy dùng DevTools để kiểm tra cấu trúc DOM.</p>
</div>
```

**Popover không tự biến trang thành modal.** Khác biệt:

- Với **dialog modal**, nền thường bị chặn tương tác; người dùng cần hoàn thành hoặc đóng hộp thoại.
- Với **popover auto**, nền vẫn có thể tương tác; nhấp bên ngoài hoặc dùng Esc thường đóng popover.
- Với **popover manual**, trình duyệt không tự light-dismiss như auto; tác giả cần cung cấp nút hoặc cơ chế đóng phù hợp.

Không phải “mọi thứ xuất hiện nổi” đều nên là modal. Chọn theo **tác vụ của người dùng**: một mẹo nhỏ không cần chặn toàn bộ trang, còn bước xác nhận quan trọng có thể cần dialog.

## 12. `show-popover`, `hide-popover` và `toggle-popover`

### Toggle bằng cùng một nút

```html
<button type="button"
        commandfor="goi-y"
        command="toggle-popover">
  Hiện hoặc ẩn gợi ý
</button>

<div id="goi-y" popover="auto">
  <p>Luôn thêm <code>lang="vi"</code> cho tài liệu tiếng Việt.</p>
</div>
```

Khi kích hoạt lần đầu, popover đang ẩn có thể hiện. Kích hoạt lần sau, popover có thể ẩn.

### Nút hiện và ẩn riêng

```html
<button type="button"
        commandfor="bo-loc"
        command="show-popover">
  Mở bộ lọc
</button>

<section id="bo-loc" popover="auto" aria-labelledby="bo-loc-title">
  <h2 id="bo-loc-title">Lọc theo chủ đề</h2>
  <p>Chọn một chủ đề từ danh sách ở trang.</p>

  <button type="button"
          commandfor="bo-loc"
          command="hide-popover">
    Đóng bộ lọc
  </button>
</section>
```

### Khi gửi lệnh vào trạng thái đã có

- `show-popover` trên popover đang hiển thị thường không làm gì thêm.
- `hide-popover` trên popover đang ẩn thường không làm gì thêm.
- `toggle-popover` thay đổi trạng thái phù hợp.

Dù có `commandfor` hợp lệ, **phần tử đích cũng phải có `popover`** để cơ chế hiển thị popover thực sự áp dụng. Một `div` không có `popover` sẽ không trở thành popover chỉ nhờ nút gửi lệnh.

## 13. `popover="auto"` và `popover="manual"`

| Trạng thái | Hành vi | Khi nên dùng |
| --- | --- | --- |
| `popover` hoặc `popover="auto"` | Thường hỗ trợ light dismiss (nhấp bên ngoài, Esc), quản lý quan hệ với các auto popover khác | Trợ giúp ngắn, bảng phụ thường mở tạm |
| `popover="manual"` | Không tự đóng chỉ vì nhấp bên ngoài hoặc Esc theo cơ chế auto; tác giả cần điều khiển đóng | Bảng thông tin cần duy trì cho tới khi người dùng chọn đóng |
| `popover="hint"` | Phục vụ một số mẫu gợi ý/tooltip ở nền tảng hỗ trợ | Chỉ dùng khi đã kiểm thử đúng nhu cầu, không thay cho nội dung thiết yếu |

Một popover manual:

```html
<button type="button"
        commandfor="ghi-nho"
        command="show-popover">
  Mở bảng ghi nhớ
</button>

<aside id="ghi-nho" popover="manual"
       aria-labelledby="ghi-nho-title">
  <h2 id="ghi-nho-title">Ghi nhớ</h2>
  <p>`main` nên là vùng nội dung chính của tài liệu.</p>

  <button type="button"
          commandfor="ghi-nho"
          command="hide-popover">
    Đóng bảng ghi nhớ
  </button>
</aside>
```

Với manual, **nút đóng rõ ràng là rất quan trọng**. Đừng tạo một bảng nổi che nội dung mà người dùng không biết cách đóng.

## 14. So sánh `dialog` modal, `popover` và `details`

| Tiêu chí | `dialog` modal | `popover` auto | `details` |
| --- | --- | --- | --- |
| Mục đích | Hội thoại cần người dùng xử lý trước khi tiếp tục | Nội dung bổ trợ xuất hiện tạm | Hiện/ẩn thông tin ngay trong dòng nội dung |
| Có top layer khi mở theo cơ chế phù hợp | Có | Có | Không |
| Nền bên ngoài bị chặn tương tác | Có ở modal | Không mặc định | Không |
| Cần nút điều khiển riêng | Thường có | Thường có | Có `summary` |
| Đóng khi nhấp ngoài | Phụ thuộc cơ chế dialog/thuộc tính khác; không giả định | Auto thường light-dismiss | Không tự đóng như popover |
| Gửi dữ liệu máy chủ | Không tự gửi | Không tự gửi | Không tự gửi |
| Phù hợp cho nội dung hướng dẫn đơn giản | Chỉ khi thực sự cần modal | Có thể | **Rất phù hợp nếu nội dung nên có fallback rộng** |
| Yêu cầu JS cho hành vi gốc | Không khi dùng lệnh có hỗ trợ | Không khi dùng lệnh có hỗ trợ | Không |

### Vì sao `details` là fallback tốt?

```html
<details>
  <summary>Xem giải thích về thuộc tính lang</summary>
  <p>
    Thuộc tính <code>lang</code> giúp xác định ngôn ngữ
    của nội dung để trình duyệt và công nghệ hỗ trợ
    xử lý phù hợp.
  </p>
</details>
```

`details`/`summary` là cơ chế khai báo lâu đời hơn và không cần lệnh invoker mới. Nếu chỉ cần giấu/hiện một đoạn giải thích **ngay tại vị trí đó**, `details` thường đơn giản, tương thích rộng và hợp ngữ nghĩa hơn cả dialog/popover.

## 15. `commandfor` và `popovertarget`: nên chọn cách nào?

Popover API trước đây đã có cơ chế khai báo riêng:

```html
<button type="button" popovertarget="meo">
  Hiện/ẩn mẹo
</button>

<div id="meo" popover>
  Hãy kiểm tra tên trường nhập.
</div>
```

Nút có `popovertarget` mặc định thực hiện **toggle** khi không chỉ rõ `popovertargetaction`.

Phiên bản dùng Invoker Commands API:

```html
<button type="button"
        commandfor="meo"
        command="toggle-popover">
  Hiện/ẩn mẹo
</button>

<div id="meo" popover>
  Hãy kiểm tra tên trường nhập.
</div>
```

Hai cơ chế tương tự về mục tiêu điều khiển popover, nhưng:

- `popovertarget` / `popovertargetaction` dành riêng cho popover; được hỗ trợ trên nhiều trình duyệt hơn từ trước.
- `commandfor` / `command` là cơ chế **tổng quát hơn**, dùng cho dialog, popover và các lệnh tùy biến.
- Nên chọn **một cơ chế rõ ràng cho mỗi nút**. Tránh đặt cả `commandfor` và `popovertarget` để trỏ đến hai đích khác nhau; trong thuật toán hiện hành, khi `commandfor` trỏ được đích, xử lý command có thể chiếm nhánh ưu tiên, dẫn đến kết quả khó đoán đối với người bảo trì.
- Dù dùng cách nào, nút trong form điều khiển popover nên khai báo `type="button"` rõ ràng.

Nếu cần hỗ trợ một trình duyệt có Popover API nhưng chưa hỗ trợ `commandfor`, **`popovertarget` có thể là lựa chọn phù hợp hơn**. Nếu sản phẩm cần nhóm lệnh dialog và popover nhất quán trên các trình duyệt đã hỗ trợ Invoker Commands API, `commandfor` thường biểu đạt rõ ý định.

## 16. Nút, tên dễ tiếp cận và quản lý focus

Các nút phải có **tên hành động dễ hiểu**:

```html
<button type="button"
        commandfor="xem-ma"
        command="show-modal">
  Xem mã HTML mẫu
</button>

<dialog id="xem-ma" aria-labelledby="xem-ma-title">
  <h2 id="xem-ma-title">Mã HTML mẫu</h2>
  <pre><code>&lt;main&gt;Nội dung chính&lt;/main&gt;</code></pre>

  <button type="button"
          commandfor="xem-ma"
          command="request-close">
    Đóng mã mẫu
  </button>
</dialog>
```

**Nguyên tắc khả năng tiếp cận:**

1. Dùng `button` thực sự thay vì `div` gắn listener click.
2. Đặt tên nút phù hợp với kết quả: “Mở hướng dẫn”, “Đóng hướng dẫn”, “Gửi đăng ký”.
3. `dialog` có tên dễ tiếp cận, thường bằng `aria-labelledby` tới heading.
4. Tổ chức nội dung dialog có thứ tự đọc và điều khiển hợp lý.
5. Tránh tự gắn `aria-modal="true"` cho một popover không modal.
6. Không đặt `tabindex` dương để điều khiển thứ tự focus một cách tùy tiện.
7. Giữ dấu focus hiển thị rõ ràng bằng CSS.
8. Kiểm tra focus khi mở và sau khi đóng dialog trên thiết bị/trình duyệt mục tiêu.
9. Đối với popover, quan hệ invoker/target hỗ trợ trình duyệt thiết lập trật tự điều hướng bàn phím và thông tin trạng thái phù hợp; nhưng **đừng tự cho rằng mọi phần tử bên trong popover đều là menu đúng vai trò**.
10. Nếu nội dung dài hoặc có form, cung cấp heading, label và hướng dẫn cụ thể.

### Popover không tự trở thành widget `menu` hay `dialog`

`popover` là cơ chế hiển thị, không phải một role ARIA tùy ý. Với `div popover`, trình duyệt có ánh xạ trợ năng phù hợp với nhóm nội dung, nhưng **không tự định nghĩa cấu trúc menu/listbox** theo mọi mẫu ứng dụng.

Đừng đặt `role="menu"` chỉ vì bên trong có vài liên kết thông thường; role đó kéo theo kỳ vọng tương tác bàn phím riêng. Nếu chỉ là một hộp gợi ý, một `section` hoặc `div` có heading rõ nghĩa thường đủ.

## 17. Bàn phím, Esc và vùng nền

### Với dialog modal

Thông thường:

- Nút mở có thể được kích hoạt bằng các phím dành cho `button`.
- Modal đưa nội dung lên top layer.
- Nội dung ngoài dialog bị hạn chế tương tác trong lúc modal mở.
- Người dùng có thể dùng nút Đóng/Hủy.
- Esc hoặc hành vi tương đương của nền tảng có thể yêu cầu đóng theo quy tắc dialog.
- Khi đóng, trình duyệt thường giúp quay lại luồng focus phù hợp; vẫn cần kiểm tra.

### Với popover auto

Thông thường:

- Nút invoker mở popover và nút bên trong có thể tham gia trật tự bàn phím.
- Nhấp bên ngoài hoặc Esc có thể đóng (light dismiss).
- Nền trang **không trở thành inert** như một modal.
- Một popover mới có thể ảnh hưởng đến popover auto khác theo quy tắc của API.

### Với popover manual

- Không trông đợi Esc/light dismiss tự động giống `auto`.
- Cần nút hide hoặc cơ chế đóng trực tiếp rõ ràng.

### Kiểm thử thực hành

Dùng bàn phím, không chạm chuột:

1. `Tab` đến nút mở.
2. Kích hoạt nút theo quy tắc bàn phím.
3. Xác định tiêu điểm hiện ở đâu và có nhìn thấy dấu focus không.
4. Di chuyển qua các điều khiển trong dialog/popover.
5. Thử Esc; ghi nhận hành vi của loại thành phần đang dùng.
6. Đóng bằng nút được cung cấp.
7. Kiểm tra tiêu điểm sau khi đóng có trở về vị trí hợp lý không.
8. Với dialog modal, thử dùng `Tab` để tới điều khiển ở nền: **không được tương tác với nền khi modal vẫn mở**.
9. Với popover, thử tương tác nội dung bên ngoài để nhận biết tính không modal.

Đừng xóa `outline` mà không thay bằng chỉ báo focus đủ rõ.

## 18. CSS: `::backdrop`, `:modal` và `:popover-open`

Mặc định trình duyệt cung cấp một phần giao diện. Bạn có thể bổ sung CSS mà không làm mất ngữ nghĩa:

```css
dialog {
  border: 1px solid #43556a;
  border-radius: 0.75rem;
  padding: 1.25rem;
  max-width: min(90vw, 36rem);
  color: #17212b;
  background: #ffffff;
}

dialog::backdrop {
  background: rgb(0 0 0 / 55%);
}

[popover] {
  border: 1px solid #43556a;
  border-radius: 0.75rem;
  padding: 1rem;
  max-width: min(90vw, 24rem);
  background: #ffffff;
  color: #17212b;
}

:popover-open {
  box-shadow: 0 0.4rem 1.2rem rgb(0 0 0 / 20%);
}

button:focus-visible {
  outline: 3px solid #2459a4;
  outline-offset: 3px;
}
```

- `dialog::backdrop` tạo kiểu nền sau một dialog modal.
- `:popover-open` chỉ khớp phần tử popover đang ở trạng thái hiển thị.
- `:modal` có thể dùng để nhắm tới phần tử đang ở trạng thái modal khi cần kiểu riêng.
- `position`, `margin` và cơ chế bố cục của top layer cần được kiểm thử ở màn hình nhỏ.

**Không dùng `display: none` vô điều kiện trên dialog/popover** mà không có quy tắc đúng cho trạng thái mở, vì CSS có thể làm vùng hiển thị không xuất hiện dù lệnh đã chạy. Đừng dùng `z-index` cực lớn để cố mô phỏng top layer; top layer là cơ chế riêng của trình duyệt.

## 19. Sự kiện `command`: lúc nào cần JavaScript?

Các lệnh tích hợp có thể thực thi mà không cần listener. Tuy vậy, trình duyệt còn phát sự kiện `command` tại đích, cho phép tác giả **theo dõi hoặc can thiệp** khi cần.

```html
<button type="button"
        commandfor="huong-dan-command"
        command="show-modal">
  Mở hướng dẫn
</button>

<dialog id="huong-dan-command">
  <p>Hãy viết HTML có ngữ nghĩa.</p>
  <button type="button"
          commandfor="huong-dan-command"
          command="request-close">
    Đóng
  </button>
</dialog>
```

```js
const dialog = document.querySelector("#huong-dan-command");

dialog.addEventListener("command", (event) => {
  console.log("Lệnh:", event.command);
  console.log("Nút nguồn:", event.source);
});
```

`CommandEvent.command` cho biết chuỗi lệnh; `CommandEvent.source` tham chiếu tới nút đã phát lệnh. Sự kiện xảy ra **trước khi hành vi lệnh tích hợp được thực hiện**; việc hủy sự kiện khi được phép có thể chặn hành vi mặc định.

### Chặn một lệnh tích hợp có điều kiện

```js
let lockOpen = false;

dialog.addEventListener("command", (event) => {
  if (event.command === "show-modal" && lockOpen) {
    event.preventDefault();
  }
});
```

Chỉ dùng cách chặn này khi có lý do giao diện rõ ràng, đồng thời cung cấp thông báo tại sao không mở được. Đừng dùng `preventDefault()` chỉ để “đỡ phải đóng” hoặc tạo trạng thái không có lối thoát.

### Khác biệt `command` và `cancel`

- `command`: sự kiện nhận lệnh của nút trên **đích**.
- `cancel`: sự kiện liên quan **yêu cầu đóng dialog**, có thể được hủy theo điều kiện.
- `close`: sự kiện báo dialog **đã đóng**.

Ba sự kiện này không thay nhau; kiểm thử phải ghi đúng sự kiện và giai đoạn.

## 20. Lệnh tùy biến `--...`: có JS mới có tác dụng nghiệp vụ

Có thể tạo một lệnh bắt đầu bằng hai dấu gạch ngang:

```html
<button type="button"
        commandfor="vi-du-ma"
        command="--highlight">
  Tô sáng mã
</button>

<pre id="vi-du-ma"><code>&lt;main&gt;Bài học HTML&lt;/main&gt;</code></pre>
```

```js
const code = document.querySelector("#vi-du-ma");

code.addEventListener("command", (event) => {
  if (event.command === "--highlight") {
    code.classList.toggle("highlighted");
  }
});
```

```css
.highlighted {
  background: #fff3b0;
}
```

**Lưu ý:**

- `--highlight` là lệnh tùy biến; trình duyệt **chỉ phát sự kiện**, không tự biết cần thêm class nào.
- Nếu JavaScript không tải, nút không có hành vi tùy biến; phải bảo đảm thông tin cốt lõi vẫn có mặt trong HTML.
- `commandfor` phải trỏ đến phần tử đích đúng.
- Nên dùng tên lệnh tùy biến dễ hiểu, tránh trùng với lệnh tích hợp có thể được bổ sung về sau.
- Không dùng lệnh tùy biến để ngầm thực hiện một hành động quan trọng trên máy chủ khi người dùng chưa hiểu ý định hoặc chưa có các bước bảo vệ tương ứng.

## 21. Dialog/popover không tự gửi dữ liệu hay thực hiện giao dịch

Một lỗi nguy hiểm là hiểu sai nút đóng dialog thành nút xác nhận tác vụ:

```html
<!-- Đóng dialog chỉ là thao tác giao diện -->
<button type="button"
        commandfor="xac-nhan-xoa"
        command="close"
        value="delete">
  Xóa dữ liệu
</button>
```

Nút trên **không tự gửi request DELETE/POST**, dù `value="delete"`. Nếu người dùng bấm nút, chỉ có hành vi đóng dialog tương ứng.

Đối với một yêu cầu có tác động máy chủ:

- Dùng `form action="..." method="post"` với `button type="submit"` khi phù hợp.
- Kiểm tra quyền, CSRF, dữ liệu và trạng thái phía máy chủ.
- Cân nhắc chống gửi trùng với thao tác có hậu quả cao.
- Phản hồi kết quả từ máy chủ phải rõ ràng.
- Không coi sự kiện `close` của dialog là xác nhận dữ liệu đã lưu.

### Mẫu ý định rõ ràng

```html
<dialog id="xac-nhan-xoa" aria-labelledby="xac-nhan-xoa-title">
  <h2 id="xac-nhan-xoa-title">Xóa bản nháp?</h2>
  <p>Thao tác này có thể không thể hoàn tác.</p>

  <form action="/ban-nhap/xoa" method="post">
    <!-- Mã xác thực/CSRF cần được máy chủ sinh và kiểm tra. -->
    <button type="submit">Xác nhận xóa trên máy chủ</button>

    <button type="button"
            commandfor="xac-nhan-xoa"
            command="request-close">
      Hủy
    </button>
  </form>
</dialog>
```

Đường dẫn chỉ là minh họa. Máy chủ **phải triển khai và kiểm tra quyền**; form chưa có các trường bảo vệ thực trong ví dụ tối giản này. Đừng dùng mã này trực tiếp cho dữ liệu quan trọng mà không hoàn thiện phía máy chủ.

## 22. Hỗ trợ trình duyệt và phương án không phụ thuộc công nghệ mới

`command`/`commandfor` là một tính năng web tương đối mới so với `details`, `dialog` gốc và các nút HTML. Các trình duyệt hiện đại có thể hỗ trợ, nhưng bản cũ, webview nhúng hoặc môi trường hạn chế có thể không có hành vi như mong muốn.

Cần tách hai tình huống:

| Môi trường | Hành vi có thể xảy ra | Phương án cần tính |
| --- | --- | --- |
| Trình duyệt có Invoker Commands API | Nút command có thể hoạt động không cần JS | Kiểm tra focus, Esc, đúng đích |
| Trình duyệt có dialog nhưng chưa có command | Dialog tồn tại nhưng nút command có thể không mở được | Link đến trang tương đương hoặc JS hỗ trợ có kiểm soát |
| Trình duyệt có Popover API nhưng chưa có command | `popovertarget` có thể khả dụng hơn | Cân nhắc chọn cơ chế phù hợp |
| Trình duyệt cũ không hỗ trợ cả hai | Vùng nội dung có thể không mở theo cách mong muốn | `details`, nội dung hiển thị hoặc liên kết trang riêng |
| JavaScript bị tắt nhưng command được hỗ trợ | Lệnh tích hợp vẫn có thể hoạt động | Không dùng JS cho thao tác vốn đã có sẵn |
| JavaScript bị tắt và command không được hỗ trợ | Nút command có thể không làm gì | **Nội dung thiết yếu phải có đường truy cập khác** |

### Fallback bằng liên kết nội dung độc lập

```html
<button type="button"
        commandfor="ho-tro"
        command="show-modal">
  Xem hỗ trợ nhanh
</button>

<p>
  <a href="/ho-tro/html">
    Đọc toàn bộ hướng dẫn trên một trang riêng
  </a>
</p>

<dialog id="ho-tro" aria-labelledby="ho-tro-title">
  <h2 id="ho-tro-title">Hỗ trợ HTML</h2>
  <p>Nhập từ khóa, chọn chủ đề rồi nhấn Tìm kiếm.</p>
  <button type="button"
          commandfor="ho-tro"
          command="close">
    Đóng
  </button>
</dialog>
```

Nếu command không khả dụng, người dùng vẫn có **liên kết HTML thực** để lấy nội dung. Trang `/ho-tro/html` cần thật sự được triển khai. Không dùng `<noscript>` làm phương án duy nhất: trường hợp trình duyệt chạy JavaScript nhưng **không hỗ trợ command** vẫn có thể tồn tại.

### Fallback bằng `details`

Đối với một mẹo học không cần modal:

```html
<details>
  <summary>Gợi ý viết HTML có ngữ nghĩa</summary>
  <p>Chọn phần tử theo ý nghĩa nội dung, không chỉ theo kiểu CSS.</p>
</details>
```

Đây thường là giải pháp phù hợp nhất nếu nhu cầu chỉ là hiển thị một đoạn giải thích trên trang, không cần top layer.

## 23. Kiểm tra DOM, sự kiện và trạng thái trong DevTools

Giả sử có:

```html
<button id="open-guide"
        type="button"
        commandfor="guide"
        command="show-modal">
  Mở
</button>

<dialog id="guide">
  <p>Hướng dẫn</p>
  <button type="button"
          commandfor="guide"
          command="request-close">
    Đóng
  </button>
</dialog>
```

### Kiểm tra liên kết đích

```js
const trigger = document.querySelector("#open-guide");
const dialog = document.querySelector("#guide");

console.log(trigger.getAttribute("type"));       // "button"
console.log(trigger.getAttribute("command"));    // "show-modal"
console.log(trigger.getAttribute("commandfor")); // "guide"
console.log(trigger.type);                       // "button"
console.log(dialog instanceof HTMLDialogElement); // true nếu có API dialog
```

Nếu trình duyệt hỗ trợ IDL liên quan:

```js
console.log("command API:", "command" in trigger);
console.log("commandForElement API:", "commandForElement" in trigger);
console.log("Target:", trigger.commandForElement);
```

Trong môi trường hỗ trợ, `trigger.commandForElement` có thể tham chiếu đến `dialog#guide`. Đây là **kiểm tra bề mặt API**, không thay thế thử hành vi mở/đóng thật.

### Kiểm tra trạng thái dialog

```js
console.log("open trước khi mở:", dialog.open);

// Người dùng bấm nút mở trong trang.

console.log("open sau khi mở:", dialog.open);
```

`dialog.open` cho biết dialog đang hiển thị theo trạng thái mở, nhưng **không đủ một mình để xác định nó đã được mở modal**. Với tác vụ kiểm thử, hãy quan sát xem nền có bị khóa, focus ra sao và `dialog.matches(":modal")` trên môi trường hỗ trợ.

### Ghi sự kiện

```js
dialog.addEventListener("command", (event) => {
  console.log("command", event.command, event.source);
});

dialog.addEventListener("cancel", (event) => {
  console.log("cancel", event.cancelable);
});

dialog.addEventListener("close", () => {
  console.log("close", dialog.returnValue);
});
```

Thử các nút `close` và `request-close` rồi so sánh log. Không nên khẳng định mọi nền tảng có chuỗi sự kiện giống hệt khi người dùng nhấn Esc; hành vi của nền tảng có thể làm khác khả năng hủy `cancel`.

### Kiểm tra popover

```js
const popover = document.querySelector("#meo-hoc");

if (popover) {
  console.log(popover.matches(":popover-open"));
}
```

Với môi trường hỗ trợ, biểu thức phản ánh popover đang mở hay đóng. Nếu CSS đã ẩn phần tử một cách không phù hợp, hãy kiểm tra thêm Computed Styles và sự hiện diện của `popover`.

## 24. Ví dụ HTML hoàn chỉnh: gợi ý, xem trước và đăng ký

Mẫu sau có hai tác vụ:

1. Xem một popover chứa mẹo nhập liệu.
2. Mở dialog đăng ký có **nút Hủy dùng command** và **nút Gửi là submit thật**.

Người dùng còn có liên kết tới trang đăng ký riêng và một `details` cung cấp nội dung hướng dẫn ngay cả khi command không được hỗ trợ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký bài học HTML</title>
  <style>
    body {
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.5 system-ui, sans-serif;
    }

    button, input {
      font: inherit;
    }

    button {
      padding: 0.55rem 0.9rem;
      margin: 0.25rem 0.25rem 0.25rem 0;
    }

    button:focus-visible,
    input:focus-visible,
    a:focus-visible {
      outline: 3px solid #2459a4;
      outline-offset: 2px;
    }

    dialog, [popover] {
      max-width: min(90vw, 32rem);
      padding: 1.25rem;
      border: 1px solid #43556a;
      border-radius: 0.75rem;
      background: white;
      color: #17212b;
    }

    dialog::backdrop {
      background: rgb(0 0 0 / 55%);
    }

    #meo:popover-open {
      box-shadow: 0 0.4rem 1rem rgb(0 0 0 / 20%);
    }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký bài học HTML</h1>

    <p>
      Xem mẹo về biểu mẫu hoặc mở hộp thoại đăng ký.
    </p>

    <button type="button"
            commandfor="meo"
            command="toggle-popover">
      Xem mẹo nhập liệu
    </button>

    <section id="meo" popover="auto"
             aria-labelledby="meo-title">
      <h2 id="meo-title">Mẹo nhập liệu</h2>
      <p>
        Trường email nên có nhãn rõ ràng và
        thuộc tính <code>type="email"</code>.
      </p>

      <button type="button"
              commandfor="meo"
              command="hide-popover">
        Đóng mẹo
      </button>
    </section>

    <button type="button"
            commandfor="hop-dang-ky"
            command="show-modal">
      Mở hộp thoại đăng ký
    </button>

    <p>
      <a href="/bai-hoc/html/dang-ky">
        Mở trang đăng ký độc lập
      </a>
    </p>

    <details>
      <summary>Đọc hướng dẫn đăng ký ngay trên trang</summary>
      <p>
        Nhập email hợp lệ, kiểm tra thông tin và
        nhấn Gửi đăng ký để nộp form.
      </p>
    </details>

    <dialog id="hop-dang-ky"
            aria-labelledby="hop-title"
            aria-describedby="hop-desc">
      <h2 id="hop-title">Đăng ký bài học HTML</h2>
      <p id="hop-desc">
        Điền email để gửi yêu cầu đến hệ thống.
      </p>

      <form action="/bai-hoc/html/dang-ky"
            method="post">
        <div>
          <label for="email">Email</label>
          <input id="email"
                 name="email"
                 type="email"
                 autocomplete="email"
                 required>
        </div>

        <button type="button"
                commandfor="hop-dang-ky"
                command="request-close">
          Hủy
        </button>

        <button type="submit">
          Gửi đăng ký
        </button>
      </form>
    </dialog>
  </main>
</body>
</html>
```

### Vì sao mẫu hoạt động theo hướng tăng cường dần?

- Nếu trình duyệt hỗ trợ command và popover, nút mở mẹo và dialog hoạt động **không cần JS**.
- Nếu JavaScript bị tắt nhưng trình duyệt hỗ trợ command, các lệnh tích hợp vẫn hoạt động.
- Nếu command không được hỗ trợ, **liên kết đăng ký riêng** và `details` vẫn cung cấp đường truy cập nội dung và tác vụ.
- Khi mở dialog, nút **Hủy** có `type="button"` nên không gửi POST.
- Nút **Gửi đăng ký** có `type="submit"` để form gửi thật đến endpoint.
- `required` và `type="email"` cải thiện trải nghiệm nhập; phía máy chủ vẫn phải kiểm tra lại.
- Popover là trợ giúp **không modal**; dialog đăng ký là **modal**.
- Trang đăng ký độc lập phải tồn tại và được xây dựng đúng; đây là trách nhiệm triển khai ứng dụng.

### Những gì mẫu không tự giải quyết

Mã HTML **không tự tạo endpoint**, không xác thực người dùng, không gửi email xác nhận và không tự lưu bản ghi. Việc dùng command **không thay thế** logic phía máy chủ hoặc các biện pháp phòng vệ với dữ liệu người dùng.

## 25. Các lỗi thường gặp và cách sửa

### Lỗi 1: Quên `type="button"` cho command trong form

```html
<form>
  <button commandfor="huong-dan"
          command="show-modal">
    Hướng dẫn
  </button>
</form>
```

**Sai kỳ vọng:** nhấn nút chắc chắn mở dialog. Theo nhánh kích hoạt hiện hành, Auto state của nút có form owner có thể làm command **không chạy**. Sửa:

```html
<button type="button"
        commandfor="huong-dan"
        command="show-modal">
  Hướng dẫn
</button>
```

### Lỗi 2: Đặt `type="submit"` trên nút chỉ để mở dialog

```html
<form action="/dang-ky" method="post">
  <button type="submit"
          commandfor="hop"
          command="show-modal">
    Xem trước
  </button>
</form>
```

**Sửa:** dùng `type="button"` cho Xem trước; dùng nút submit **riêng** cho Đăng ký. Một nút submit không nên đồng thời làm nút mở modal.

### Lỗi 3: Đặt `type="reset"` lên nút mở trợ giúp

```html
<form>
  <input name="q" value="HTML">
  <button type="reset"
          commandfor="meo"
          command="toggle-popover">
    Xem mẹo
  </button>
</form>
```

**Sửa:** `type="button"`; nếu không, nút có thể xóa thay đổi ở các trường nhập khi người dùng chỉ muốn đọc mẹo.

### Lỗi 4: Viết `commandfor="#id"`

```html
<button type="button"
        commandfor="#help"
        command="show-modal">
  Mở
</button>
```

**Sửa:** `commandfor="help"`; đó là ID literal, không phải CSS selector.

### Lỗi 5: Trỏ `show-modal` vào `div`

```html
<button type="button"
        commandfor="help"
        command="show-modal">
  Mở
</button>
<div id="help">Nội dung</div>
```

**Sửa:** dùng `<dialog id="help">` nếu muốn modal, hoặc `<div id="help" popover>` cùng lệnh popover nếu muốn khung không modal.

### Lỗi 6: Quên thuộc tính `popover` trên đích

```html
<button type="button"
        commandfor="hint"
        command="toggle-popover">
  Mẹo
</button>
<section id="hint">Thông tin</section>
```

**Sửa:** thêm `popover="auto"` hoặc `popover="manual"` tùy nhu cầu.

### Lỗi 7: Dùng `open` để giả lập dialog modal

```html
<dialog open>Đây là hộp thoại.</dialog>
```

**Sửa:** để dialog đóng ban đầu và mở bằng `show-modal` nếu muốn hành vi modal; `open` một mình không cung cấp cơ chế modal đó.

### Lỗi 8: Đặt tên ARIA nhưng không có nút đóng

Một modal có tên tốt vẫn khó dùng nếu người dùng không thể tìm thấy lối đóng. **Sửa:** cung cấp nút Đóng/Hủy có `type="button"`; kiểm tra Esc và quy trình focus.

### Lỗi 9: Dùng `close` cho tác vụ phải kiểm tra trước khi rời

`close` đi theo nhánh đóng trực tiếp. Nếu cần cơ chế `cancel` để cho phép người dùng quyết định về thay đổi chưa lưu, dùng `request-close` và xử lý điều kiện cần thiết có kiểm thử.

### Lỗi 10: Chỉ dùng `returnValue` làm bằng chứng đã lưu

`dialog.returnValue === "saved"` chỉ là dữ liệu trong trình duyệt. **Sửa:** thực hiện yêu cầu lưu thật, kiểm tra phản hồi và chỉ báo thành công khi máy chủ xác nhận.

### Lỗi 11: Nghĩ popover luôn chặn nền như modal

`popover="auto"` không làm nền inert như `dialog.showModal()`. **Sửa:** chọn `dialog` modal cho tác vụ cần chặn nền, không chỉ thêm CSS tạo lớp phủ.

### Lỗi 12: Dùng `popover="manual"` nhưng không có lối đóng

Manual không tự light-dismiss theo cơ chế auto. **Sửa:** đặt nút `hide-popover` rõ ràng và kiểm thử bàn phím.

### Lỗi 13: Dùng lệnh tùy biến `--...` nhưng không có listener

```html
<button type="button"
        commandfor="ma"
        command="--highlight">
  Tô sáng
</button>
<pre id="ma">Mã mẫu</pre>
```

Nếu không có JS xử lý sự kiện `command`, không có hành vi tô sáng. **Sửa:** thêm listener hoặc giữ chức năng cốt lõi dưới dạng HTML hiển thị.

### Lỗi 14: Ẩn nội dung duy nhất trong dialog mới

Nếu trình duyệt không hỗ trợ `commandfor`, người dùng có thể không bao giờ mở được dialog. **Sửa:** dùng liên kết đến trang tương đương, `details` hoặc phương án fallback phù hợp.

### Lỗi 15: Chỉ thử bằng chuột và một trình duyệt

Một nút trông hoạt động khi nhấp nhưng có thể gặp vấn đề với bàn phím, focus, môi trường mobile/webview hoặc hỗ trợ công nghệ trợ năng. **Sửa:** theo ma trận kiểm thử ở phần tiếp theo.

## 26. Ma trận kiểm thử thực tế

| Tình huống | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Dialog mở | Bấm nút `show-modal` | Dialog xuất hiện; nền bị hạn chế tương tác; focus hợp lý |
| Dialog đóng | Bấm nút `close` | Dialog đóng, `close` được phát |
| Yêu cầu đóng | Bấm `request-close` | `cancel` trước khi đóng; có thể ngăn theo điều kiện |
| Esc trong modal | Nhấn Esc | Hành vi yêu cầu đóng đúng quy tắc nền tảng |
| Popover auto | Bấm `toggle-popover` | Đổi trạng thái hiện/ẩn |
| Light dismiss | Mở popover auto, nhấp ra ngoài | Popover thường đóng |
| Popover manual | Mở rồi nhấp ra ngoài | Không mong tự đóng như auto |
| Manual có nút đóng | Bấm `hide-popover` | Ẩn thành công |
| Nút command trong form | Bấm nút `type="button"` | Không có form submit ngoài ý muốn |
| Nút submit trong dialog | Nhập hợp lệ, bấm submit | Request tới endpoint nếu có |
| Dữ liệu không hợp lệ | Để trống email bắt buộc, bấm submit | Constraint validation có thể chặn submit |
| Nút bị disabled | Bấm hoặc điều hướng bằng bàn phím | Không kích hoạt command |
| ID sai hoặc trùng | Kiểm tra DOM | Nhận diện và sửa liên kết đích |
| JavaScript bị tắt | Thử lệnh tích hợp trên trình duyệt hỗ trợ | Hoạt động không cần listener JS |
| Trình duyệt cũ | Thử nút command không được hỗ trợ | Có link/`details` dự phòng |
| Zoom/màn hình nhỏ | Phóng to, thu hẹp | Dialog/popover không làm mất nội dung hoặc nút đóng |
| Trình đọc màn hình | Đọc tên nút/dialog | Tên, trạng thái và luồng focus rõ ràng |

**Lưu ý:** các mốc “thường” trong bảng không phải cam kết giống hệt ở mọi phiên bản trình duyệt. Ghi lại thiết bị, hệ điều hành, trình duyệt/phiên bản và cách thao tác khi kiểm thử.

## 27. Thực hành: sửa hộp thoại và popover trong trang nộp bài

**Bối cảnh.** Trang nộp bài HTML cần:

- Một popover hiển thị mẹo đặt tên file.
- Một dialog modal để người học kiểm tra thông tin trước khi nộp.
- Trong dialog có form thật gửi POST tới `/bai-tap/nop`.
- Nút **Hủy** chỉ đóng dialog, không gửi dữ liệu.
- Nút **Nộp bài** gửi form, có kiểm tra `required`.
- Có đường truy cập nội dung thay thế cho trình duyệt chưa hỗ trợ command.

Mã ban đầu có lỗi:

```html
<form action="/bai-tap/nop" method="post">
  <button commandfor="#meo" command="toggle-popover">
    Mẹo đặt tên
  </button>

  <button type="submit"
          commandfor="xac-nhan"
          command="show-modal">
    Xem trước
  </button>

  <div id="meo">
    Đặt tên file theo mẫu: html-ghi-chu.html
  </div>

  <div id="xac-nhan">
    <h2>Xác nhận nộp bài</h2>
    <input name="studentEmail" type="email" required>
    <button commandfor="xac-nhan" command="close">Hủy</button>
    <button type="button">Nộp bài</button>
  </div>
</form>
```

**Yêu cầu:**

1. Sửa `commandfor="#meo"` thành giá trị ID hợp lệ.
2. Thêm `popover` cho phần tử mẹo và quyết định `auto` hay `manual`.
3. Đổi `div#xac-nhan` thành `dialog` có tên dễ tiếp cận.
4. Đặt `type="button"` cho các nút điều khiển command.
5. Tạo **một form POST phù hợp trong dialog**; không lồng form.
6. Đặt `type="submit"` cho nút Nộp bài.
7. Gắn `label` cho email và giữ `required`.
8. Dùng `request-close` cho Hủy; giải thích khác biệt với `close`.
9. Bổ sung liên kết hoặc `details` cho trường hợp không hỗ trợ command.
10. Giải thích rõ việc **đóng dialog không đồng nghĩa bài đã được nộp**.
11. Thử bằng Tab, Enter, Space, Esc; kiểm tra một lần nhấn Mẹo **không gửi POST**.
12. Viết một đoạn JS ngắn để ghi log sự kiện `command`/`cancel`/`close` nếu muốn kiểm thử, không được coi log là bằng chứng server thành công.

<details>
<summary>Đáp án gợi ý để tự đối chiếu</summary>

```html
<main>
  <h1>Nộp bài HTML</h1>

  <button type="button"
          commandfor="meo"
          command="toggle-popover">
    Mẹo đặt tên tệp
  </button>

  <section id="meo" popover="auto"
           aria-labelledby="meo-title">
    <h2 id="meo-title">Mẹo đặt tên</h2>
    <p>
      Đặt tên tệp theo mẫu
      <code>html-ghi-chu.html</code>.
    </p>
    <button type="button"
            commandfor="meo"
            command="hide-popover">
      Đóng mẹo
    </button>
  </section>

  <button type="button"
          commandfor="xac-nhan"
          command="show-modal">
    Xem trước và nộp bài
  </button>

  <p>
    <a href="/bai-tap/nop">
      Mở trang nộp bài độc lập
    </a>
  </p>

  <dialog id="xac-nhan"
          aria-labelledby="xac-nhan-title">
    <h2 id="xac-nhan-title">Xác nhận nộp bài</h2>

    <form action="/bai-tap/nop" method="post">
      <label for="email-nop">Email học viên</label>
      <input id="email-nop"
             name="studentEmail"
             type="email"
             required>

      <button type="button"
              commandfor="xac-nhan"
              command="request-close">
        Hủy
      </button>

      <button type="submit">Nộp bài</button>
    </form>
  </dialog>
</main>
```

**Giải thích:**

- Nút **Mẹo** điều khiển popover tự đóng khi light dismiss được hỗ trợ; không gửi form.
- Nút **Xem trước và nộp bài** mở modal bằng `show-modal`.
- Hủy dùng `type="button"` + `request-close`, nên không nộp bài; nếu có listener `cancel`, ứng dụng có thể xử lý điều kiện trước khi đóng.
- Nộp bài dùng `type="submit"` trong form POST; trình duyệt có thể chặn khi email rỗng hoặc sai định dạng.
- Đường dẫn `/bai-tap/nop` cần có trang GET để fallback và endpoint POST để nhận dữ liệu; đây là trách nhiệm máy chủ.
- Không có form lồng form; form nằm trong dialog.
- Các nút có `type` tường minh; tránh Auto state bất ngờ.
- `dialog` có heading và tên truy cập qua `aria-labelledby`.
- Dữ liệu chỉ được coi là đã nộp khi **server phản hồi xác nhận thật**, không phải khi `close`/`returnValue` thay đổi.

**JS quan sát (tùy chọn):**

```js
const dialog = document.querySelector("#xac-nhan");

dialog.addEventListener("command", (event) => {
  console.log("command:", event.command);
});

dialog.addEventListener("cancel", () => {
  console.log("cancel request");
});

dialog.addEventListener("close", () => {
  console.log("dialog closed");
});
```

Đoạn JS này chỉ ghi log; khi bỏ nó đi, các lệnh tích hợp vẫn hoạt động trên trình duyệt hỗ trợ.

</details>

## 28. Câu hỏi tự kiểm tra

1. `commandfor` nhận một ID literal hay selector có dấu `#`?
2. Vì sao `type="button"` quan trọng khi nút command nằm trong form?
3. `show-modal` dùng trên `div` thông thường có đúng không?
4. `close` và `request-close` khác nhau tại sự kiện nào?
5. `value="saved"` của nút đóng có chứng minh server đã lưu dữ liệu không?
6. Nút `type="submit" command="show-modal"` có thể làm gì khi có form owner?
7. Vì sao `<dialog open>` không tương đương dialog modal?
8. `popover="auto"` khác `popover="manual"` về light dismiss thế nào?
9. `toggle-popover` cần đích mang thuộc tính nào?
10. Khi muốn một bảng trợ giúp không chặn nền, nên ưu tiên popover hay dialog modal?
11. Khi chỉ cần hiện/ẩn đoạn văn ngay tại chỗ, `details` có ưu điểm gì?
12. `--highlight` có hoạt động nếu không có JavaScript xử lý không?
13. `command` event cho biết thông tin gì về lệnh và nút nguồn?
14. Khi trình duyệt cũ không hỗ trợ command, nên có phương án dự phòng nào?
15. Làm thế nào kiểm tra hành vi bằng bàn phím và focus sau khi đóng modal?
16. Nút Hủy bên trong form POST nên có `type` nào?
17. Làm thế nào phân biệt việc dialog đóng với việc nộp bài thành công?

**Gợi ý:** 1 ID literal; 2 tránh nhánh Auto state có form owner; 3 không; 4 `cancel`; 5 không; 8 auto có light dismiss, manual không; 9 `popover`; 12 không; 16 `button`.

## 29. Danh sách kiểm tra trước khi dùng trong sản phẩm

- [ ] Nút command dùng `type="button"` tường minh?
- [ ] `commandfor` trỏ đúng một `id` có thật và không có dấu `#`?
- [ ] Nút và đích nằm trong cùng cây DOM phù hợp?
- [ ] `command` là giá trị tích hợp đúng hoặc một tên tùy biến bắt đầu bằng `--`?
- [ ] `show-modal` chỉ nhắm tới `dialog`?
- [ ] Lệnh popover chỉ nhắm tới phần tử có `popover`?
- [ ] Không có nút command nào vô tình là `submit` hoặc `reset`?
- [ ] Nút Hủy trong form có `type="button"` để không gửi dữ liệu?
- [ ] Nút Gửi thật có `type="submit"`, endpoint và kiểm tra dữ liệu phù hợp?
- [ ] Modal có heading/tên dễ tiếp cận và lối Đóng/Hủy rõ ràng?
- [ ] Popover không bị nhầm là modal hoặc widget menu chỉ vì hiện nổi?
- [ ] Popover manual có điều khiển hide?
- [ ] Đã thử `close` và `request-close`, hiểu `cancel` có thể ngăn đóng?
- [ ] Không dùng `returnValue` thay cho xác nhận giao dịch từ máy chủ?
- [ ] Không dùng `<dialog open>` để giả lập `show-modal`?
- [ ] Không thêm `role="menu"` hoặc `aria-modal="true"` sai ngữ nghĩa?
- [ ] Focus và thứ tự Tab hợp lý khi mở/đóng, chỉ báo focus còn rõ?
- [ ] Đã kiểm tra Esc và light dismiss trên trình duyệt mục tiêu?
- [ ] CSS không vô tình giấu dialog/popover đang mở?
- [ ] Có link/`details` hoặc trang tương đương cho trình duyệt chưa hỗ trợ command?
- [ ] Tính năng cốt lõi không biến mất chỉ vì JavaScript hoặc CSS không tải?
- [ ] Nếu dùng custom command, đã có listener thực và đường fallback nếu cần?
- [ ] Đã thử nhiều trình duyệt, hệ điều hành, webview và chế độ zoom?
- [ ] Server xác thực, phân quyền và chống CSRF/gửi trùng khi thao tác có tác động quan trọng?

## 30. Ghi nhớ

- **`commandfor` chỉ định phần tử đích bằng ID**, **`command` chỉ định hành động**; cả hai tạo mô hình tương tác khai báo cho `dialog` và `popover`.
- Những lệnh chính gồm **`show-modal`, `close`, `request-close`, `show-popover`, `hide-popover` và `toggle-popover`**.
- **Nút chỉ điều khiển giao diện nên có `type="button"`**. Khi nút có form owner và thiếu `type`, nhánh Auto state trong HTML Standard có thể khiến command không chạy; `type="submit"` hoặc `type="reset"` lại có ý nghĩa khác.
- **Dialog modal** chặn tương tác nền; **popover auto** là vùng nổi không modal với light dismiss; **popover manual** cần cơ chế đóng rõ ràng.
- **`request-close`** đi qua yêu cầu đóng và sự kiện `cancel`; **`close`** đóng trực tiếp. `dialog.returnValue` không chứng minh bất kỳ tác vụ máy chủ nào đã hoàn thành.
- Form trong dialog phải có **nút submit thực** nếu muốn gửi dữ liệu; nút Hủy phải **không gửi form**.
- `command` event cho phép theo dõi và can thiệp nếu cần. **Custom command `--...` chỉ phát sự kiện, cần JS để có hành vi ứng dụng.**
- Dùng `button`, `dialog`, heading và label đúng ngữ nghĩa; kiểm thử focus, bàn phím, Esc và tên trợ năng.
- Nếu trình duyệt không hỗ trợ lệnh mới, **liên kết tới trang tương đương hoặc `details`** giúp nội dung và chức năng thiết yếu vẫn tiếp cận được.
- Tương tác khai báo cải thiện độ bền của HTML khi JavaScript tải chậm hoặc lỗi, nhưng **không thay thế kiểm tra nghiệp vụ, bảo mật và phản hồi thực của máy chủ**.

**Tài liệu tham khảo:** [WHATWG HTML Living Standard – The button element](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element), [WHATWG HTML Living Standard – The dialog element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element), [MDN – Invoker Commands API](https://developer.mozilla.org/en-US/docs/Web/API/Invoker_Commands_API), [MDN – button](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button), [MDN – dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog), [MDN – Using the Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using), [MDN – CommandEvent](https://developer.mozilla.org/en-US/docs/Web/API/CommandEvent).
