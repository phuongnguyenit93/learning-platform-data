# Nhận biết nút gửi qua SubmitEvent.submitter khi nhấp nút hoặc nhấn Enter

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Giải thích sự khác nhau giữa **nút gửi (submitter)**, **biểu mẫu được gửi** và sự kiện `submit`.
2. Đọc `event.submitter` trong trình xử lý `submit` để biết nút nào khởi tạo lần gửi biểu mẫu.
3. Phân biệt việc **nhấp nút submit** với việc **nhấn Enter trong một trường nhập**; hiểu cơ chế *implicit submission* và nút gửi mặc định.
4. Biết khi nào `SubmitEvent.submitter` có thể là `null` và viết mã không giả định lúc nào cũng có nút.
5. Phân biệt `form.requestSubmit()` với `form.submit()`; chọn cách kích hoạt gửi giữ được kiểm tra ràng buộc và sự kiện chuẩn.
6. Hiểu cách `name`/`value`, `formaction`, `formmethod` và `formnovalidate` trên submitter ảnh hưởng đến dữ liệu hoặc cách gửi.
7. Viết ví dụ biểu mẫu có nhiều nút gửi, kiểm tra bằng bàn phím, `FormData`, Console và Network; không phụ thuộc vào JavaScript để gửi cơ bản nếu máy chủ có endpoint phù hợp.

Bài thuộc chương **Xác thực và gửi biểu mẫu** của module **WEB_HTML**. Module hướng đến việc xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và hiểu trình duyệt phân tích tài liệu, tạo DOM, tải tài nguyên. Với biểu mẫu, nắm đúng sự kiện `submit` và nguồn kích hoạt sẽ giúp bạn xử lý các hành động như **Lưu nháp** và **Xuất bản** nhất quán, kể cả khi người dùng dùng chuột, bàn phím hoặc công nghệ hỗ trợ.

## 1. Vấn đề thực tế: một biểu mẫu, nhiều cách gửi

Giả sử giao diện biên tập bài học có hai nút:

~~~html
<form action="/articles" method="post">
  <label for="article-title">Tiêu đề bài học</label>
  <input id="article-title" name="title" required>

  <button type="submit" name="intent" value="draft">
    Lưu nháp
  </button>
  <button type="submit" name="intent" value="publish">
    Xuất bản
  </button>
</form>
~~~

Người dùng có thể:

- Nhấp **Lưu nháp** bằng chuột.
- Dùng Tab đến **Xuất bản** rồi nhấn Enter hoặc Space.
- Đặt con trỏ trong ô **Tiêu đề bài học** rồi nhấn Enter.
- Kích hoạt thao tác gửi bằng công nghệ hỗ trợ.
- Trong một số tình huống ứng dụng, JavaScript yêu cầu gửi form.

Nếu chỉ nghe sự kiện `click` của từng nút, bạn có thể bỏ sót hoặc hiểu sai những cách gửi không bắt đầu bằng một thao tác nhấp mà mã của bạn trực tiếp quan sát. Sự kiện `submit` trên **biểu mẫu** là điểm chung phù hợp để xử lý một lần gửi đã vượt qua bước kiểm tra ràng buộc khi bước này được áp dụng.

**Câu hỏi của bài:** “Khi biểu mẫu phát sinh sự kiện `submit`, làm sao biết **nút gửi nào** đã được dùng?”

Đáp án chính: dùng thuộc tính `submitter` của đối tượng `SubmitEvent`.

## 2. Phân biệt form, submitter và SubmitEvent

Ba đối tượng có nhiệm vụ khác nhau:

| Khái niệm | Là gì? | Ví dụ |
| --- | --- | --- |
| **Form owner** | Phần tử `<form>` sở hữu các điều khiển tham gia lần gửi. | `form#editor` |
| **Submitter** | Nút gửi/điều khiển gửi khởi tạo lần gửi biểu mẫu, nếu có. | Nút `<button type="submit">Xuất bản</button>` |
| **SubmitEvent** | Đối tượng sự kiện khi biểu mẫu đi vào quy trình submit và sự kiện được phát. | `event` trong `form.addEventListener("submit", ...)` |

Với form:

~~~html
<form id="editor" action="/articles" method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title" required>

  <button id="save-draft"
          type="submit"
          name="intent"
          value="draft">Lưu nháp</button>

  <button id="publish"
          type="submit"
          name="intent"
          value="publish">Xuất bản</button>
</form>
~~~

Bạn có thể lắng nghe:

~~~js
const form = document.getElementById("editor");

form.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ ngăn gửi HTTP trong bản thực hành.

  console.log("Form:", event.currentTarget.id);
  console.log("Submitter:", event.submitter);
  console.log("Giá trị:", event.submitter?.value);
});
~~~

Khi nút **Xuất bản** được kích hoạt và các ràng buộc cho phép submit:

- `event.currentTarget` là `form#editor` vì listener được gắn trực tiếp lên form.
- `event.target` trong ví dụ cũng là form, **không phải nút vừa nhấn**.
- `event.submitter` thường là phần tử `button#publish`.
- `event.submitter.value` là `"publish"` trong ví dụ.

**Cốt lõi:** Đừng đọc `event.target.value` để xác định nút gửi khi đang xử lý sự kiện `submit` trên form. `event.target` đại diện cho **form**, còn `event.submitter` cung cấp **điều khiển gửi** khi có.

## 3. Cách sử dụng `SubmitEvent.submitter`

### 3.1. Cú pháp cơ bản

~~~js
const form = document.querySelector("form");

form.addEventListener("submit", (event) => {
  const submitter = event.submitter;

  if (submitter) {
    console.log("Nút gửi:", submitter.textContent.trim());
    console.log("name:", submitter.name);
    console.log("value:", submitter.value);
  } else {
    console.log("Biểu mẫu được gửi mà không có nút gửi xác định.");
  }
});
~~~

Trong các trình duyệt hiện đại, đối tượng sự kiện do biểu mẫu phát ra khi gửi là một `SubmitEvent`. Thuộc tính:

~~~js
event.submitter
~~~

trả về **phần tử điều khiển gửi** được dùng để submit hoặc `null` nếu không có submitter tương ứng.

Submitter thông thường có thể là:

- `<button type="submit">`.
- `<input type="submit">`.
- `<input type="image">` khi được dùng như nút gửi bằng hình ảnh.

Nó **không** phải một nút `<button type="button">` chỉ mở trợ giúp, cũng không phải nút `<button type="reset">` chỉ đặt lại giá trị.

### 3.2. Không giả định submitter luôn tồn tại

Một số quy trình gửi không có nút submit cụ thể, chẳng hạn khi gọi:

~~~js
form.requestSubmit();
~~~

mà không chỉ định nút, hoặc một trường hợp gửi ngầm theo quy tắc trình duyệt khi biểu mẫu không có nút gửi. Khi đó `event.submitter` có thể là `null`.

Hãy viết mã an toàn:

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault();

  const intent = event.submitter?.value ?? "default";
  console.log("Ý định gửi:", intent);
});
~~~

`??` dùng giá trị dự phòng khi vế trái là `null` hoặc `undefined`. Phần `"default"` là quy ước do ứng dụng chọn, **không phải giá trị chuẩn mà trình duyệt tự gửi**.

### 3.3. Tên hiển thị và giá trị gửi là hai thứ khác nhau

~~~html
<button type="submit" name="intent" value="publish">
  Xuất bản bài học
</button>
~~~

| Thành phần | Giá trị | Mục đích |
| --- | --- | --- |
| Nội dung trong `<button>` | `Xuất bản bài học` | Tên hành động dễ hiểu với người dùng. |
| `name="intent"` | `intent` | Tên trường gửi đi nếu nút được dùng làm submitter. |
| `value="publish"` | `publish` | Giá trị của trường `intent` khi nút được dùng. |
| `type="submit"` | `submit` | Chỉ rõ đây là nút gửi biểu mẫu. |

Trong mã JavaScript, đọc `submitter.name` và `submitter.value` khi cần một ý định máy có thể xử lý, thay vì suy ra nghiệp vụ từ `textContent` hoặc từ chữ trên giao diện (có thể bị dịch ngôn ngữ hay đổi nội dung).

## 4. Nhấp nút submit: đường đi thường gặp

Giả sử người dùng nhấp một nút có `type="submit"`:

~~~text
Nhấp nút submit
       │
       ▼
Xác định form owner và submitter
       │
       ▼
Kiểm tra ràng buộc HTML nếu áp dụng
       │
       ├── Không hợp lệ → báo lỗi, thường không có sự kiện submit
       │
       └── Hợp lệ
             │
             ▼
         Sự kiện submit trên form
             │
             ├── event.submitter = nút đã dùng
             │
             └── preventDefault?
                    │
              Có → không gửi tự động
              Không → tiếp tục quy trình gửi
~~~

Đây là mô hình **thông thường**. Các cơ chế như `novalidate`, `formnovalidate` hoặc `method="dialog"` có quy tắc bổ sung.

### Không chỉ dựa vào `click`

Đoạn mã:

~~~js
const publish = document.getElementById("publish");

publish.addEventListener("click", () => {
  console.log("Người dùng kích hoạt nút Xuất bản");
});
~~~

có thể hữu ích cho hiệu ứng giao diện riêng của nút, nhưng không thay thế việc xử lý quy trình gửi:

- Có thể có **nhiều nút gửi** trong cùng một form.
- Người dùng có thể **nhấn Enter trong ô nhập** để gửi ngầm.
- JavaScript có thể gọi `requestSubmit()` với hoặc không có nút.
- Nút có thể nhận `click` nhưng biểu mẫu **không phát sự kiện `submit`** vì dữ liệu không hợp lệ.
- Một listener `click` có thể bị gọi dù bạn chưa nhận được dữ liệu từ server.

Do đó, xử lý chung thường nên đặt ở:

~~~js
form.addEventListener("submit", (event) => {
  // Đọc event.submitter và xử lý quá trình gửi.
});
~~~

Nếu chỉ muốn để trình duyệt gửi HTML cơ bản, **không nhất thiết phải viết JavaScript**.

## 5. Nhấn Enter trong ô nhập: implicit submission

Đây là điểm dễ gây ngạc nhiên nhất của bài.

Trong nhiều biểu mẫu, khi người dùng đang đặt con trỏ vào **ô nhập một dòng** như `<input type="text">` hoặc `<input type="search">` và nhấn Enter, trình duyệt có thể thực hiện **gửi ngầm (implicit submission)**.

**Gửi ngầm** là cơ chế của trình duyệt, không phải một sự kiện `keydown` tự động thay thế cho submit. Nếu form có nút gửi mặc định hợp lệ và có thể kích hoạt, trình duyệt thường kích hoạt nút đó như phần của cơ chế gửi ngầm.

### 5.1. Nút submit mặc định là nút nào?

Trong mô hình HTML, **nút gửi mặc định** của một biểu mẫu là **nút submit đầu tiên theo thứ tự cây DOM (tree order) có form owner là biểu mẫu đó**.

Ví dụ:

~~~html
<form id="article-form" action="/articles" method="post">
  <label for="article-title">Tiêu đề</label>
  <input id="article-title" name="title" required>

  <button type="submit" name="intent" value="draft">
    Lưu nháp
  </button>

  <button type="submit" name="intent" value="publish">
    Xuất bản
  </button>
</form>
~~~

Nếu người dùng nhấp **Xuất bản**, submitter là nút **Xuất bản**.

Nhưng nếu người dùng đặt con trỏ trong ô **Tiêu đề** rồi nhấn Enter, nút submit mặc định trong cấu trúc này là **Lưu nháp** vì nó xuất hiện trước theo thứ tự cây. Nếu dữ liệu hợp lệ và môi trường hỗ trợ implicit submission, `event.submitter` thường là nút **Lưu nháp**.

| Hành động | Submitter dự kiến trong ví dụ |
| --- | --- |
| Nhấp “Lưu nháp” | Nút `value="draft"` |
| Nhấp “Xuất bản” | Nút `value="publish"` |
| Focus ô tiêu đề và nhấn Enter | Nút `value="draft"`, vì là nút submit mặc định |
| Nhấn Tab đến nút “Xuất bản”, sau đó nhấn Enter | Nút `value="publish"` |

Những kết quả trên mô tả **quy tắc và hành vi thông thường**; nếu trình duyệt hoặc hoàn cảnh nhập liệu không hỗ trợ implicit submission, Enter trong trường có thể không kích hoạt lần gửi tương ứng.

### 5.2. Thứ tự DOM quan trọng hơn cách xếp nút bằng CSS

Giả sử CSS đặt nút **Xuất bản** bên trái còn nút **Lưu nháp** bên phải, trong khi DOM vẫn có **Lưu nháp** trước. Hành vi của nút mặc định **không được chọn theo vị trí nhìn thấy bằng CSS**.

Nếu Enter cần tương ứng với một hành động cụ thể, hãy thiết kế **thứ tự và loại submitter** có chủ đích; không chỉ đảo vị trí bằng `flex-direction: row-reverse`, thuộc tính `order` hoặc grid.

**Cảnh báo về nghiệp vụ:** Nếu form có hai hành động “Lưu nháp” và “Xuất bản”, việc nhấn Enter không nên tạo một hành động quan trọng ngoài dự đoán của người dùng. Ngoài thiết kế nút mặc định, máy chủ vẫn phải kiểm tra quyền và xác nhận đúng quy trình trước khi công bố nội dung.

### 5.3. Ví dụ nguy hiểm: nút lưu nháp bỏ qua validation

~~~html
<form action="/articles" method="post">
  <label for="headline">Tiêu đề</label>
  <input id="headline" name="headline" required>

  <button type="submit"
          name="intent"
          value="draft"
          formnovalidate>Lưu nháp</button>

  <button type="submit"
          name="intent"
          value="publish">Xuất bản</button>
</form>
~~~

Nút **Lưu nháp** là nút submit mặc định. Nó còn có `formnovalidate`, nên khi được kích hoạt, trình duyệt bỏ qua kiểm tra ràng buộc HTML cho lần gửi đó. Do vậy, người dùng nhấn Enter trong trường có thể đi theo đường **lưu nháp mà không kiểm tra required**.

Điều này có thể là chủ đích hợp lý nếu mặc định là lưu nháp; nhưng nếu bạn kỳ vọng Enter luôn thực hiện hành động **Xuất bản có validation**, hãy thay đổi thiết kế. Đừng xem sự khác biệt là “lỗi ngẫu nhiên” của trình duyệt.

## 6. Khi Enter không tạo ra submitter như mong đợi

Không nên dạy quy tắc tuyệt đối “nhấn Enter ở bất kỳ vị trí nào trong form đều gửi và luôn có nút”.

### 6.1. Enter trong textarea

Với:

~~~html
<label for="description">Mô tả bài học</label>
<textarea id="description" name="description"></textarea>
~~~

Enter thường được dùng để **chèn xuống dòng** trong `<textarea>`, không phải để gửi form. Một ứng dụng muốn hỗ trợ phím tắt như **Ctrl+Enter** phải chủ động triển khai và thông báo rõ; đó không phải quy tắc mặc định của biểu mẫu HTML.

### 6.2. Không có nút submit

~~~html
<form id="single-search" action="/search" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" type="search" name="q">
</form>
~~~

Với một biểu mẫu không có nút submit, quy tắc implicit submission có trường hợp cho phép gửi từ **chính form** khi chỉ có một trường thuộc nhóm chặn gửi ngầm. Khi đó không nhất thiết có một submitter là nút, vì **không có nút để trả về**; `event.submitter` có thể là `null`.

Nếu không có nút submit **và có nhiều trường thuộc nhóm chặn implicit submission**, quy tắc HTML có thể ngăn gửi ngầm bằng Enter. Những kiểu trường nào chặn implicit submission được định nghĩa trong mô hình biểu mẫu của HTML; đừng suy ra chỉ từ số lượng ô nhìn thấy bằng CSS.

**Thiết kế nên làm:** Nếu người dùng cần gửi biểu mẫu, cung cấp một **nút submit hiển thị, có tên rõ ràng**. Điều này tốt cho cả khả năng khám phá tính năng lẫn hỗ trợ bàn phím.

### 6.3. Nút submit mặc định bị disabled

~~~html
<form action="/search">
  <input name="q" type="search">
  <button type="submit" disabled>Tìm kiếm</button>
  <button type="submit">Tìm trong kho lưu trữ</button>
</form>
~~~

Nút submit đầu tiên theo thứ tự DOM là **Tìm kiếm**, dù nó bị `disabled`. Theo quy tắc implicit submission, nếu nút mặc định bị vô hiệu hóa, trình duyệt không nhất thiết chuyển sang nút thứ hai; nhấn Enter trong ô nhập có thể **không gửi biểu mẫu**.

Đừng dùng nút bị disabled ở đầu chỉ để “ẩn” hoặc sửa hành vi của Enter. Hãy xây trình tự DOM và trạng thái điều khiển phù hợp với ý định thực tế.

### 6.4. Loại input, trình duyệt và trình nhập liệu

Không phải mọi kiểu `<input>` đều có cùng hành vi Enter, và trình nhập liệu (IME) đôi khi dùng Enter để **chốt văn bản đang soạn** thay vì gửi form. Trên thiết bị di động, phím hành động của bàn phím ảo cũng khác nhau theo trường và nền tảng.

Vì vậy, nếu nghiệp vụ phụ thuộc mạnh vào Enter, cần thử với:

- Trình duyệt desktop và mobile mục tiêu.
- Người dùng chỉ dùng bàn phím.
- Trường text, search, email và textarea.
- Bộ gõ tiếng Việt/IME khi đang chốt ký tự.
- Form có nhiều submitter, có nút disabled hoặc nút ở ngoài form.

Không nên bắt `keydown` trên mọi trường rồi tự gọi `form.submit()` chỉ để ép Enter gửi: cách đó dễ phá quy tắc bản địa, bỏ qua validation và không thiết lập submitter theo ý định.

## 7. Nút gửi nằm ngoài form vẫn có thể là submitter

Thuộc tính `form` của một nút chỉ định **form owner** bằng ID:

~~~html
<form id="registration" action="/register" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
</form>

<footer>
  <button id="register-button"
          type="submit"
          form="registration"
          name="intent"
          value="register">
    Hoàn tất đăng ký
  </button>
</footer>
~~~

Nút ở ngoài `<form>` vẫn thuộc biểu mẫu có `id="registration"`. Khi người dùng kích hoạt nút đó, trong sự kiện `submit`:

~~~js
const registration = document.getElementById("registration");
const button = document.getElementById("register-button");

registration.addEventListener("submit", (event) => {
  event.preventDefault(); // Demo.
  console.log(event.submitter === button); // true khi dùng nút trên
});
~~~

**Điểm cần nhớ:** Tính năng `form="registration"` xác định nút thuộc form nào, không phải vị trí hiển thị. Một nút ngoài form cũng có thể tham gia xác định **nút gửi mặc định** theo thứ tự DOM khi form đó được gửi ngầm.

### Cùng một form nhưng có nhiều nút ở nhiều vùng

~~~html
<button type="submit"
        form="editor-form"
        name="intent"
        value="quick-save">Lưu nhanh</button>

<form id="editor-form" action="/editor" method="post">
  <label for="body">Nội dung</label>
  <input id="body" name="body">
  <button type="submit" name="intent" value="publish">
    Xuất bản
  </button>
</form>
~~~

Trong ví dụ này, nút **Lưu nhanh** ở **trước** form trong thứ tự cây, nhưng có form owner là `editor-form`. Do vậy, nó có thể là **nút submit mặc định** khi người dùng nhấn Enter trong ô nội dung. Điều đó dễ bị bỏ sót nếu bạn chỉ tìm các nút bằng `form.querySelectorAll("button")` vì phương thức này chỉ tìm phần tử **con trong DOM** của form.

Để kiểm tra các phần tử liên quan đến form owner, xem `form.elements` và thuộc tính `button.form`.

## 8. Submitter tác động đến dữ liệu gửi

### 8.1. Cặp `name`/`value` của nút được sử dụng

~~~html
<form id="settings" action="/settings" method="post">
  <label for="theme">Chủ đề</label>
  <select id="theme" name="theme">
    <option value="light">Sáng</option>
    <option value="dark">Tối</option>
  </select>

  <button type="submit" name="intent" value="save">
    Lưu
  </button>

  <button type="submit" name="intent" value="preview">
    Xem trước
  </button>
</form>
~~~

Giả sử người dùng chọn chủ đề **Tối**.

| Thao tác | Các cặp dữ liệu thông thường |
| --- | --- |
| Nhấp “Lưu” | `theme=dark` và `intent=save` |
| Nhấp “Xem trước” | `theme=dark` và `intent=preview` |
| Enter trong ô nhập một dòng nếu được bổ sung vào form | `intent` của nút submit mặc định, nếu implicit submission kích hoạt nút đó |

Trong quy trình gửi biểu mẫu chuẩn, chỉ nút gửi được dùng làm **submitter** mới có thể đóng góp cặp `name`/`value` riêng của nó, nếu được khai báo và đủ điều kiện. Nút submit khác không được gửi chỉ vì nằm trong cùng form.

**Ngoại lệ cần nhớ:** `<input type="image">` có quy tắc dữ liệu tọa độ riêng khi được kích hoạt; không coi mọi loại submitter đều đóng góp chính xác một cặp `name=value` thông thường.

### 8.2. Nếu nút không có name?

~~~html
<button type="submit" value="publish">Xuất bản</button>
~~~

Nút vẫn có thể khởi tạo gửi và xuất hiện trong `event.submitter`, nhưng thiếu `name` thì **không tạo cặp `intent=publish`** trong dữ liệu chỉ nhờ có `value`.

Nếu backend cần phân biệt hành động, hãy thiết kế cặp tên–giá trị rõ ràng, chẳng hạn:

~~~html
<button type="submit" name="intent" value="publish">
  Xuất bản
</button>
~~~

### 8.3. Đừng nhầm event.submitter với dữ liệu server nhận

`event.submitter` là một **đối tượng DOM ở phía trình duyệt**. Server không nhận đối tượng `HTMLButtonElement` hay `SubmitEvent` qua HTTP.

Server chỉ nhận **dữ liệu được gửi** theo phương thức và kiểu mã hóa tương ứng. Nếu muốn phân biệt nút, thường dùng `name`/`value` hoặc endpoint khác nhau. Đồng thời, server **không được tin** rằng giá trị `intent=publish` chứng minh người dùng có quyền xuất bản: client có thể sửa hoặc tự tạo yêu cầu.

## 9. Tạo FormData có xét submitter

API `FormData` hữu ích để kiểm tra **những trường nào sẽ tham gia dữ liệu** mà không cần gửi HTTP ngay.

### 9.1. Constructor thông thường

~~~js
const form = document.getElementById("settings");
const data = new FormData(form);

console.table([...data.entries()]);
~~~

Khi chỉ truyền form, `new FormData(form)` không tự chọn một nút submit để thêm cặp `name`/`value` của nút đó.

### 9.2. Constructor có submitter

Trong trình duyệt hỗ trợ constructor hai tham số:

~~~js
const form = document.getElementById("settings");
const saveButton = form.querySelector('button[value="save"]');
const data = new FormData(form, saveButton);

console.table([...data.entries()]);
~~~

Khi submitter hợp lệ, constructor này cho phép thu thập dữ liệu có xét **nút gửi được chọn**; nếu nút có `name`/`value`, cặp tương ứng có thể xuất hiện.

### 9.3. Dùng chung trong sự kiện submit

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ dùng cho thực hành.

  const data = event.submitter
    ? new FormData(form, event.submitter)
    : new FormData(form);

  console.table([...data.entries()].map(([name, value]) => ({
    name,
    value
  })));
});
~~~

Đoạn mã:

1. Xử lý đúng khi có submitter cụ thể.
2. Không truy cập `.name` hoặc `.value` trên `null`.
3. Cho phép quan sát dữ liệu **mà không gửi thật** vì đã gọi `preventDefault()`.

Nếu làm việc trong môi trường trình duyệt cũ, cần kiểm tra hỗ trợ API hai tham số của `FormData`. Không suy luận rằng sự có mặt của `event.submitter` đồng nghĩa mọi môi trường cũ đều hỗ trợ tất cả API bổ sung mới.

## 10. requestSubmit(), submit() và nút gửi thật

Ba cách thường gặp có **hành vi khác nhau**:

| Cách kích hoạt | Kiểm tra ràng buộc thông thường | Phát sự kiện `submit` | Submitter |
| --- | --- | --- | --- |
| Người dùng kích hoạt nút `type="submit"` | Có, nếu không bị bỏ qua | Có khi đáp ứng điều kiện | Chính nút được kích hoạt |
| `form.requestSubmit(button)` | Có, trừ khi có cơ chế bỏ qua | Có khi đáp ứng điều kiện | Nút `button` đã truyền |
| `form.requestSubmit()` | Có theo quy trình chuẩn | Có khi đáp ứng điều kiện | Có thể không có nút cụ thể; xử lý `null` |
| `form.submit()` | **Không** theo quy trình tương tác chuẩn | **Không** | Không có `SubmitEvent` để đọc |

### 10.1. Ưu tiên để người dùng kích hoạt nút

~~~html
<button type="submit">Gửi biểu mẫu</button>
~~~

Đây là cách đơn giản và có ngữ nghĩa nhất khi người dùng quyết định gửi.

### 10.2. requestSubmit(button) khi cần yêu cầu gửi bằng mã

~~~html
<form id="task-form" action="/tasks/save" method="post">
  <label for="task-title">Công việc</label>
  <input id="task-title" name="title" required>

  <button id="save-task"
          type="submit"
          name="intent"
          value="save">Lưu công việc</button>
</form>
~~~

~~~js
const form = document.getElementById("task-form");
const button = document.getElementById("save-task");

form.requestSubmit(button);
~~~

Trong trường hợp điều kiện cho phép gửi, sự kiện `submit` có thể thấy `event.submitter === button`. Nút truyền vào **phải là một điều khiển submit hợp lệ thuộc form**; nếu truyền nút không phải submit hoặc nút thuộc form khác, API có thể ném lỗi tương ứng.

### 10.3. requestSubmit() không truyền nút

~~~js
form.requestSubmit();
~~~

Không có đối số nghĩa là ứng dụng **không lựa chọn rõ một nút submit cụ thể**. Đừng lập trình dựa trên giả định trình duyệt luôn tìm nút đầu tiên rồi gán nó vào `event.submitter` trong tình huống này. Hãy xử lý giá trị `null` và xác định hành vi mặc định phù hợp ở ứng dụng/server.

### 10.4. Vì sao không dùng form.submit() để thay requestSubmit()?

~~~js
form.submit();
~~~

Phương thức cũ `submit()` có thể tiến hành gửi **mà không chạy constraint validation và không phát sự kiện `submit`** như quy trình bình thường. Vì thế:

- Listener `submit` của bạn **không chạy**.
- Không có `SubmitEvent.submitter` để đọc.
- Ràng buộc như `required` có thể bị bỏ qua ở phía trình duyệt.
- Nó có thể dẫn đến luồng gửi không đúng thiết kế.

Nếu cần gửi từ JavaScript mà vẫn giữ cơ chế bản địa, thường nên dùng `requestSubmit()`. Nếu form có trường tên `submit`, cần tránh các va chạm tên có thể che khuất phương thức `form.submit` trên đối tượng DOM; đây là một lý do nữa nên dùng API và tên trường rõ ràng.

## 11. Submitter có thể ghi đè action, method và validation

Một form có nhiều nút có thể có **đích hoặc cách gửi riêng** theo từng submitter:

~~~html
<form id="article" action="/articles/draft" method="post">
  <label for="headline">Tiêu đề</label>
  <input id="headline" name="headline" required>

  <button type="submit" name="intent" value="draft">
    Lưu nháp
  </button>

  <button
    type="submit"
    name="intent"
    value="publish"
    formaction="/articles/publish"
    formmethod="post">
    Xuất bản
  </button>
</form>
~~~

| Thuộc tính của submitter | Ý nghĩa khi nút đó được dùng |
| --- | --- |
| `formaction` | Có thể thay `action` của form bằng URL gửi riêng của nút. |
| `formmethod` | Có thể thay phương thức gửi của form. |
| `formenctype` | Có thể thay kiểu mã hóa dữ liệu gửi. |
| `formtarget` | Có thể thay ngữ cảnh hiển thị phản hồi. |
| `formnovalidate` | Bỏ qua kiểm tra ràng buộc HTML cho lần gửi dùng nút đó. |

Ví dụ:

~~~html
<button type="submit"
        name="intent"
        value="draft"
        formnovalidate>
  Lưu bản nháp chưa hoàn chỉnh
</button>
~~~

`formnovalidate` là thuộc tính Boolean: `formnovalidate="false"` vẫn biểu thị có thuộc tính và **vẫn bỏ qua validation**. Nếu muốn kiểm tra ràng buộc, phải bỏ thuộc tính.

### Không chỉ đọc form.action để biết đích gửi

Nếu có `formaction` ở submitter, cách gửi của lần submit cụ thể có thể khác giá trị của `form.action`.

Để rà soát trong trình duyệt:

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault(); // Bản demo.
  const button = event.submitter;

  console.log("Form action mặc định:", form.action);
  console.log("Nút:", button?.value ?? "(không có)");
  console.log("Formaction riêng:", button?.getAttribute("formaction"));
  console.log("Formmethod riêng:", button?.getAttribute("formmethod"));
  console.log("Bỏ validation bởi nút?:", button?.hasAttribute("formnovalidate"));
});
~~~

Đây là **kiểm tra thuộc tính**, không phải mô phỏng đầy đủ thuật toán gửi hay bảo đảm URL cuối cùng được sử dụng. Hãy dùng Network và môi trường có server khi cần xác minh yêu cầu thực tế.

## 12. Ví dụ HTML hoàn chỉnh: nhấp nút, nhấn Enter và quan sát submitter

Trang sau giúp bạn quan sát hai thao tác **Xuất bản** và **Lưu nháp**. **Xuất bản** đứng trước trong thứ tự DOM để minh họa rằng Enter trong ô tiêu đề sẽ hướng về nút submit mặc định, khi implicit submission được hỗ trợ.

Ví dụ sử dụng JavaScript để **chặn yêu cầu thật** và hiển thị thông tin kiểm thử; các endpoint chỉ là đường dẫn minh họa. Nếu tắt JavaScript, cơ chế HTML vẫn có thể gửi form, nhưng muốn lưu/xuất bản thành công phải có server tương ứng.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành SubmitEvent.submitter</title>
  <meta name="description"
        content="Quan sát nút gửi khi nhấp chuột và nhấn Enter trong biểu mẫu.">
  <style>
    body {
      max-width: 44rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.5 system-ui, sans-serif;
    }
    label { display: block; margin-top: 1rem; }
    input, textarea, button { font: inherit; }
    input, textarea {
      box-sizing: border-box;
      width: 100%;
      max-width: 100%;
    }
    textarea { min-height: 7rem; }
    button { margin: 0.75rem 0.5rem 0.25rem 0; }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <main>
    <h1>Biên tập bài học HTML</h1>
    <p>
      Điền dữ liệu rồi nhấp Xuất bản hoặc Lưu nháp.
      Thử nhấn Enter khi con trỏ đang ở ô tiêu đề.
    </p>

    <form id="article-form"
          action="/articles/publish"
          method="post">
      <label for="title">Tiêu đề bài học</label>
      <input
        id="title"
        name="title"
        type="text"
        required>

      <label for="summary">Tóm tắt bài học</label>
      <textarea
        id="summary"
        name="summary"
        required></textarea>

      <button
        id="publish"
        type="submit"
        name="intent"
        value="publish">
        Xuất bản
      </button>
    </form>

    <section aria-label="Các thao tác bổ sung">
      <button
        id="draft"
        type="submit"
        form="article-form"
        name="intent"
        value="draft"
        formaction="/articles/draft"
        formmethod="post"
        formnovalidate>
        Lưu nháp
      </button>

      <button id="preview" type="button">
        Xem dữ liệu hiện có
      </button>

      <button type="reset" form="article-form">
        Khôi phục mặc định
      </button>
    </section>

    <h2>Kết quả quan sát</h2>
    <p id="status" role="status">
      Chưa có thao tác gửi biểu mẫu.
    </p>
    <pre id="payload">Chưa có dữ liệu.</pre>
  </main>

  <script>
    const form = document.getElementById("article-form");
    const status = document.getElementById("status");
    const payload = document.getElementById("payload");
    const preview = document.getElementById("preview");

    form.addEventListener("submit", (event) => {
      event.preventDefault(); // Không gửi tới endpoint minh họa.

      const button = event.submitter;
      const intent = button?.value ?? "(không có submitter)";
      const data = button
        ? new FormData(form, button)
        : new FormData(form);

      status.textContent =
        "Đã nhận sự kiện submit. Nút gửi: " + intent +
        ". Đây chỉ là bản thử, chưa gửi HTTP.";

      payload.textContent = [...data.entries()]
        .map(([name, value]) => {
          return name + " = " + JSON.stringify(String(value));
        })
        .join("\n");

      console.log("Submitter:", button);
    });

    preview.addEventListener("click", () => {
      const data = new FormData(form);
      status.textContent =
        "Đang xem dữ liệu trong trình duyệt; không có sự kiện submit.";
      payload.textContent = [...data.entries()]
        .map(([name, value]) => {
          return name + " = " + JSON.stringify(String(value));
        })
        .join("\n");
    });

    form.addEventListener("reset", () => {
      status.textContent = "Đã yêu cầu khôi phục dữ liệu.";
      payload.textContent = "Chưa có dữ liệu.";
    });
  </script>
</body>
</html>
~~~

### Những tình huống nên thử

| Thử nghiệm | Điều mong đợi |
| --- | --- |
| Để trống cả hai trường, nhấp **Xuất bản** | Native validation thường ngăn submit; không có thông báo từ listener submit. |
| Để trống trường, nhấp **Lưu nháp** | `formnovalidate` bỏ qua kiểm tra HTML; sự kiện submit có submitter `value="draft"`. |
| Điền đủ dữ liệu rồi nhấp **Xuất bản** | Submitter `value="publish"`. |
| Điền đủ dữ liệu, focus ô **Tiêu đề**, nhấn Enter | Submitter thường là **Xuất bản** theo nút mặc định trong DOM. |
| Focus trong `<textarea>`, nhấn Enter | Thường thêm xuống dòng, không submit. |
| Nhấp **Xem dữ liệu hiện có** | Không submit vì nút có `type="button"`. |
| Nhấp **Khôi phục mặc định** | Reset các điều khiển, không submit chỉ vì reset. |

### Điểm cần đọc trong mã

1. Form có một nút submit **Xuất bản** trong DOM subtree.
2. Nút **Lưu nháp** nằm ngoài thẻ form nhưng có `form="article-form"`.
3. Hai nút có cặp `name="intent"`/`value` khác nhau.
4. Nút Lưu nháp có `formnovalidate`, nên dữ liệu chưa hoàn chỉnh vẫn có thể đi vào quy trình submit của lần gửi đó.
5. Listener `submit` đọc `event.submitter` thay vì đoán dựa trên sự kiện `click` trước đó.
6. `preventDefault()` chỉ phục vụ bản demo; không có dữ liệu nào được gửi thật tới server.
7. `FormData(form, button)` cho phép thấy cả dữ liệu của nút gửi khi trình duyệt hỗ trợ API.

### Không đánh đồng lỗi server và lỗi submitter

Khi mở file qua `file://`, thao tác xem dữ liệu vẫn có thể chạy. Khi tắt JavaScript, form sẽ cố sử dụng đường dẫn `/articles/publish` hoặc `/articles/draft` theo HTML; vì không có server trong ví dụ, có thể xuất hiện lỗi. **Đó không phải bằng chứng** rằng `SubmitEvent.submitter` hoặc `form` hoạt động sai.

## 13. Kiểm tra bằng DevTools

### 13.1. Kiểm tra thứ tự DOM và form owner

Mở **DevTools → Elements / Inspector**:

1. Tìm `<form id="article-form">`.
2. Xác nhận **Xuất bản** có `type="submit"` và nằm trong form.
3. Xác nhận **Lưu nháp** ở ngoài form nhưng có `form="article-form"`.
4. Tìm `formnovalidate` và `formaction` trên nút Lưu nháp.
5. Đối chiếu **thứ tự DOM** với vị trí các nút hiển thị.

Nếu thay đổi thứ tự nút bằng CSS, đừng cho rằng thứ tự mặc định của implicit submission thay đổi theo. Thử lại thao tác Enter.

### 13.2. Liệt kê các submitter thuộc form

Trong Console của trang thử nghiệm:

~~~js
const form = document.getElementById("article-form");

const buttons = [...document.querySelectorAll(
  'button, input[type="submit"], input[type="image"]'
)];

console.table(buttons.map((button) => ({
  text: button.textContent.trim() || button.value || "(không có)",
  type: button.type,
  formOwner: button.form?.id ?? "(không có)",
  isSubmitterType:
    button.type === "submit" || button.type === "image",
  disabled: button.disabled,
  formActionOverride: button.getAttribute("formaction")
})));
~~~

Đoạn mã cho phép bạn thấy **nút ở ngoài form** vẫn có `formOwner` đúng. Đây là công cụ rà soát đơn giản: `type` và `formOwner` không đủ để chứng minh thao tác Enter thực tế chọn nút nào hoặc dữ liệu sẽ qua validation.

### 13.3. Theo dõi submit event trực tiếp

~~~js
const form = document.getElementById("article-form");

form.addEventListener("submit", (event) => {
  console.log("Submit event:", event);
  console.log("event.target:", event.target);
  console.log("event.submitter:", event.submitter);
  console.log("submitter value:", event.submitter?.value ?? "(null)");
});
~~~

Nếu bạn dùng trang đầy đủ phần 12, đã có listener chặn submit, nên quan sát an toàn. Nếu dùng form khác, chỉ thử với dữ liệu giả và endpoint thử nghiệm; không tự ý gửi dữ liệu người dùng thật.

### 13.4. Thử requestSubmit và SubmitEvent.submitter

~~~js
const form = document.getElementById("article-form");
const draft = document.getElementById("draft");

form.requestSubmit(draft);
~~~

Vì nút Lưu nháp có `formnovalidate`, listener submit có thể chạy ngay cả khi các trường `required` chưa được điền. Quan sát submitter trong Console.

Sau đó thử:

~~~js
form.requestSubmit();
~~~

So sánh đối tượng `event.submitter` giữa hai trường hợp. Trường hợp không chỉ định nút phải được xử lý như **không có submitter cụ thể**, không buộc chương trình giả định là nút Lưu nháp hoặc Xuất bản.

### 13.5. Quan sát Network khi nối với server

Với môi trường HTTP(S) và endpoint thực sự tồn tại:

1. Mở tab **Network**, bắt đầu ghi nhận.
2. Nhấn từng nút submit với **dữ liệu giả**.
3. Đối chiếu URL và HTTP method của từng yêu cầu.
4. Kiểm tra cặp `intent=draft` hoặc `intent=publish` khi nút tương ứng được kích hoạt.
5. Thử Enter trong ô nhập một dòng và xác minh nó dẫn tới hành động mong đợi.
6. Quan sát phản hồi của server; đừng chỉ dựa vào Console ghi nhận sự kiện submit.

**Lưu ý:** Trang demo đã gọi `preventDefault()`, nên sẽ **không xuất hiện yêu cầu submit** trong Network. Chỉ bỏ dòng đó trong môi trường thử nghiệm có backend phù hợp và sau khi bảo đảm không dùng dữ liệu nhạy cảm.

## 14. Khả năng tiếp cận và tính ổn định khi tài nguyên lỗi

### 14.1. Luôn có nút submit thật, tên rõ nghĩa

~~~html
<button type="submit" name="intent" value="save">
  Lưu thay đổi
</button>
~~~

Nút HTML gốc có hành vi bàn phím và vai trò trợ năng phù hợp. Người dùng có thể dùng **Tab** để focus nút, **Enter/Space** để kích hoạt trong môi trường hỗ trợ. Đừng thay nó bằng một `<div>` bắt `onclick` rồi phải tự xây đủ focus, bàn phím và vai trò.

### 14.2. Đừng chỉ dựa vào icon hoặc màu

Hai nút chỉ khác nhau bằng màu xanh/đỏ nhưng đều tên “OK” sẽ khó phân biệt. Hãy dùng tên hành động:

~~~html
<button type="submit" name="intent" value="draft">Lưu nháp</button>
<button type="submit" name="intent" value="publish">Xuất bản</button>
~~~

Đặt tên có ý nghĩa ngay trong HTML giúp trang vẫn dễ hiểu nếu stylesheet không tải. Với nút chỉ có biểu tượng, phải cung cấp tên truy cập phù hợp và kiểm tra bằng công nghệ hỗ trợ.

### 14.3. Hiển thị trạng thái sau khi người dùng submit

Nếu JavaScript chặn gửi để thực hiện tác vụ bất đồng bộ, hãy nêu rõ:

- Dữ liệu đang được gửi hay chưa.
- Thành công hoặc thất bại thực tế sau phản hồi server.
- Trường nào cần sửa nếu server trả lỗi.

Không thông báo **“Đã lưu thành công”** chỉ vì sự kiện `submit` chạy: listener không chứng minh máy chủ đã xử lý thành công.

Một đoạn `<p role="status">` có thể phù hợp cho thông báo không khẩn cấp; ứng dụng cần cập nhật nội dung khi **có kết quả thật**. Tránh đưa toàn bộ dữ liệu cá nhân vào một live region vì người dùng công nghệ hỗ trợ có thể bị đọc lại nội dung dài không cần thiết.

### 14.4. Form vẫn phải hoạt động khi JavaScript không chạy

Ưu tiên cấu trúc:

~~~html
<form action="/contact" method="post">
  <label for="contact-email">Email</label>
  <input id="contact-email" type="email" name="email" required>
  <button type="submit">Gửi yêu cầu</button>
</form>
~~~

Nếu máy chủ xử lý `POST /contact`, biểu mẫu có thể hoạt động nhờ HTML gốc. JavaScript có thể bổ sung giao diện thông báo hoặc gửi bất đồng bộ khi thực sự cần, nhưng không nên khiến tác vụ cơ bản bị mất chỉ vì script tải chậm.

## 15. Các lỗi thường gặp và cách sửa

| Lỗi | Vì sao chưa đúng? | Cách sửa |
| --- | --- | --- |
| Đọc `event.target.value` để biết nút gửi | Trong listener `submit`, target là form. | Đọc `event.submitter?.value`. |
| Chỉ gắn listener `click` cho nút | Có thể bỏ sót implicit submission hoặc gửi bằng API. | Dùng listener `submit` trên form cho quy trình gửi. |
| Cho rằng Enter luôn kích hoạt nút vừa nhấp gần đây | Nút submit mặc định được xác định từ cấu trúc form. | Kiểm tra thứ tự DOM và form owner. |
| Cho rằng Enter trong textarea luôn gửi | Enter thường tạo xuống dòng. | Không ép phím Enter của textarea nếu không có yêu cầu rõ ràng. |
| Cho rằng Enter trong mọi form luôn có submitter | Có trường hợp không có nút hoặc không gửi ngầm. | Xử lý `event.submitter === null`. |
| Đặt nút bị disabled đầu tiên rồi chờ Enter tự chọn nút thứ hai | Nút mặc định bị disabled có thể ngăn gửi ngầm. | Thiết kế nút mặc định hợp lý. |
| Đọc nút bằng `form.querySelector("button")` và nghĩ đã tìm mọi submitter | Nút ngoài form có thể có `form="id"`. | Dùng `button.form`, `form.elements` hoặc duyệt toàn tài liệu khi rà soát. |
| Dùng `<button>` thiếu `type` để mở trợ giúp | Trong form, nó thường mặc định là submit. | Ghi `type="button"`. |
| Dùng `type="reset"` để gửi dữ liệu | Reset không phải submit. | Dùng `type="submit"` cho việc gửi. |
| Đoán dữ liệu nút từ `new FormData(form)` một tham số | Không tự chọn submitter. | Dùng `new FormData(form, event.submitter)` khi có nút và được hỗ trợ. |
| Không xử lý `submitter` null | Có thể sinh lỗi JavaScript. | Dùng optional chaining hoặc điều kiện if. |
| Dùng `form.submit()` rồi chờ event.submitter | `submit()` bỏ qua sự kiện submit chuẩn. | Dùng nút thật hoặc `requestSubmit()`. |
| Gọi `requestSubmit(button)` với nút thuộc form khác | Đối số submitter không hợp lệ cho form đó. | Kiểm tra `button.form === form` và loại submit. |
| Đưa `formnovalidate="false"` nhưng mong vẫn kiểm tra | Boolean attribute có mặt là bật. | Bỏ `formnovalidate` khi cần validation. |
| Chỉ kiểm tra `form.action` dù nút có `formaction` | Có thể bỏ qua đích gửi riêng của submitter. | Kiểm tra cả thuộc tính nút và Network. |
| Kết luận listener chạy nghĩa là server đã lưu | SubmitEvent chỉ phản ánh bước gửi ở client. | Kiểm tra phản hồi server, trạng thái ứng dụng và phân quyền. |
| Dựa vào `intent=publish` như bằng chứng quyền xuất bản | Client có thể sửa payload. | Server phải xác thực và phân quyền. |

## 16. Bài tập thực hành

### Bài 1: Xác định submitter khi nhấp nút

~~~html
<form id="post" action="/posts" method="post">
  <label for="post-title">Tiêu đề</label>
  <input id="post-title" name="title" required value="Học HTML">

  <button id="draft" type="submit" name="intent" value="draft">
    Lưu nháp
  </button>
  <button id="publish" type="submit" name="intent" value="publish">
    Xuất bản
  </button>
</form>
~~~

**Yêu cầu:** Dự đoán `event.submitter.id` và `event.submitter.value` khi lần lượt nhấp hai nút; viết một listener `submit` đọc đúng chúng và ngăn yêu cầu thật trong bản demo.

### Bài 2: Dự đoán khi nhấn Enter

Với form ở bài 1, người dùng focus `#post-title` và nhấn Enter khi trình duyệt hỗ trợ implicit submission.

**Yêu cầu:** Nút nào là submitter mặc định? Tại sao? Nếu CSS đảo vị trí hai nút nhưng không đổi DOM thì kết quả có thay đổi không?

### Bài 3: Submitter null

Giả sử ứng dụng gọi:

~~~js
form.requestSubmit();
~~~

**Yêu cầu:** Sửa đoạn mã sau để không ném lỗi nếu không có submitter:

~~~js
form.addEventListener("submit", (event) => {
  console.log(event.submitter.value);
});
~~~

Nêu một trường hợp khác mà trình duyệt có thể thực hiện gửi nhưng không có nút gửi cụ thể.

### Bài 4: Hai hành động và FormData

~~~html
<form id="choice" action="/choice" method="post">
  <input name="lesson" value="html">
  <button type="submit" name="intent" value="save">Lưu</button>
  <button type="submit" name="intent" value="preview">Xem trước</button>
</form>
~~~

**Yêu cầu:** So sánh `new FormData(form)` với `new FormData(form, submitter)` khi nút Xem trước được dùng. Cặp dữ liệu nào xuất hiện thêm?

### Bài 5: Nút gửi ngoài form

Cho:

~~~html
<form id="survey" action="/survey" method="post">
  <label for="answer">Câu trả lời</label>
  <input id="answer" name="answer" required>
</form>

<button id="send-survey" type="submit">
  Nộp khảo sát
</button>
~~~

**Yêu cầu:** Giữ nút ở ngoài form nhưng làm cho nó gửi đúng biểu mẫu; giải thích vì sao `event.submitter` vẫn có thể nhận được nút ấy.

### Bài 6: So sánh requestSubmit và submit

Giả sử:

~~~js
const form = document.getElementById("survey");
const button = document.getElementById("send-survey");
~~~

**Yêu cầu:** Cho biết sự khác nhau giữa:

1. `form.requestSubmit(button)`.
2. `form.requestSubmit()`.
3. `form.submit()`.

Chỉ rõ cách nào cho phép listener `submit` chạy khi dữ liệu hợp lệ.

### Bài 7: Kiểm tra giao diện nhập liệu

Sử dụng trang đầy đủ phần 12:

1. Nhấp Xuất bản khi chưa nhập dữ liệu.
2. Nhấp Lưu nháp khi chưa nhập dữ liệu.
3. Nhập đủ dữ liệu rồi focus ô tiêu đề và nhấn Enter.
4. Nhấn Enter trong textarea.
5. Dùng Console quan sát `event.submitter`.
6. Dùng Tab đi tới nút Lưu nháp nằm ngoài form, rồi kích hoạt.
7. Giải thích vì sao không có HTTP submit trong Network.

### Bài 8: Phân tích một lỗi thực tế

Form có nút **Xóa bài** dùng `type="button"` và hai nút submit **Lưu nháp**, **Xuất bản**. Một lập trình viên gắn listener `click` vào Xuất bản và đặt trạng thái “Đã xuất bản” ngay khi nút được nhấn.

**Yêu cầu:** Chỉ ra ít nhất ba vấn đề của cách làm này và đề xuất luồng xử lý đúng ở client/server.

## 17. Tự đối chiếu bài tập

**Bài 1:** Khi nhấp Lưu nháp, `event.submitter.id` là `"draft"` và `value` là `"draft"`. Khi nhấp Xuất bản, lần lượt là `"publish"` và `"publish"`. Ví dụ:

~~~js
document.getElementById("post").addEventListener("submit", (event) => {
  event.preventDefault();
  console.log(event.submitter?.id ?? "(null)");
  console.log(event.submitter?.value ?? "(null)");
});
~~~

**Bài 2:** Với quy tắc implicit submission, nút mặc định là **Lưu nháp** vì đó là nút submit đầu tiên theo thứ tự DOM thuộc form. Chỉ đảo vị trí bằng CSS không thay thứ tự đó.

**Bài 3:** Có thể dùng:

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ trong demo.
  console.log(event.submitter?.value ?? "(không có nút gửi)");
});
~~~

Một form không có submit button nhưng chỉ có một trường nhập thuộc nhóm cho phép gửi ngầm là ví dụ khác có thể gửi mà không có nút submit cụ thể.

**Bài 4:** `new FormData(form)` thường có `lesson=html`. Với `new FormData(form, previewButton)` khi `previewButton` là submitter hợp lệ có `name="intent"`/`value="preview"`, dữ liệu có thể thêm `intent=preview`.

**Bài 5:** Thêm `form="survey"`:

~~~html
<button id="send-survey"
        type="submit"
        form="survey">
  Nộp khảo sát
</button>
~~~

Nút đó vẫn là submitter vì có form owner là `survey`, dù không nằm bên trong thẻ form.

**Bài 6:** `requestSubmit(button)` thực hiện quy trình gửi với submitter chỉ định và kiểm tra ràng buộc (nếu áp dụng); `requestSubmit()` không chỉ định nút cụ thể và cần xử lý trường hợp `submitter` null; `submit()` không phát sự kiện `submit` hoặc kiểm tra ràng buộc theo quy trình tương tác chuẩn.

**Bài 7:** Xuất bản khi thiếu dữ liệu thường bị validation chặn; Lưu nháp được phép vào listener nhờ `formnovalidate`. Enter trong ô tiêu đề sau khi điền đủ dữ liệu thường chọn Xuất bản là submitter mặc định; Enter trong textarea thường tạo dòng mới. Không có HTTP submit vì listener demo dùng `preventDefault()`.

**Bài 8:** Vấn đề gồm: `click` không chứng minh form hợp lệ; không đại diện đầy đủ mọi con đường gửi; thông báo thành công trước phản hồi server; không xử lý lỗi mạng; server chưa xác thực quyền xuất bản. Luồng hợp lý là dùng `submit` để xác định submitter, giữ validation, gửi đến endpoint phù hợp, rồi **chỉ thông báo thành công khi server xác nhận**, với kiểm tra dữ liệu và quyền ở phía server.

## 18. Checklist trước khi xuất bản

- [ ] Các nút hành động dùng `type="button"`, nút gửi dùng `type="submit"` và nút đặt lại dùng `type="reset"` một cách tường minh.
- [ ] Listener xử lý gửi được gắn lên form qua sự kiện `submit`, không chỉ dựa vào `click` của từng nút.
- [ ] Mã đọc `event.submitter` và xử lý `null` an toàn.
- [ ] Không nhầm `event.target` (form) với `event.submitter` (nút gửi khi có).
- [ ] Các nút gửi có tên hiển thị rõ và `name`/`value` phù hợp nếu server cần phân biệt hành động.
- [ ] Đã thử nhấp từng nút và nhấn Enter trong trường nhập một dòng.
- [ ] Đã xác định **nút submit mặc định theo thứ tự DOM và form owner**, kể cả khi có nút ngoài form.
- [ ] Không giả định Enter trong textarea hoặc khi dùng IME luôn gửi form.
- [ ] Không dựa vào CSS đảo vị trí nút để thay thứ tự implicit submission.
- [ ] Đã thử các trạng thái validation, `formnovalidate` và nút disabled.
- [ ] Khi dùng JavaScript gửi form, ưu tiên `requestSubmit()` hoặc submitter cụ thể thay cho `submit()` nếu cần sự kiện và validation.
- [ ] `FormData` và payload được kiểm tra với submitter cụ thể khi cần.
- [ ] Đã rà soát `formaction`, `formmethod` và những thuộc tính ghi đè khác trên mỗi nút.
- [ ] Không kết luận server đã lưu chỉ vì sự kiện `submit` được phát hoặc nút được nhấp.
- [ ] Server xác thực, kiểm tra dữ liệu và phân quyền cho mọi hành động, kể cả “Xuất bản”.
- [ ] Thao tác quan trọng có nút HTML thực, tên dễ hiểu, focus nhìn thấy rõ và hoạt động bằng bàn phím.
- [ ] Nếu JavaScript không tải, form có `action`/`method` và nút gửi có thể dùng theo cơ chế HTML gốc khi endpoint tồn tại.

**Ghi nhớ:** `SubmitEvent.submitter` cho biết **nút gửi đã khởi tạo lần submit** khi có nút cụ thể. Khi nhấp một nút submit, đó thường là nút vừa kích hoạt; khi nhấn Enter trong trường nhập một dòng, trình duyệt có thể chọn **nút submit mặc định đầu tiên theo thứ tự DOM của form owner**. Hãy xử lý trường hợp không có submitter, kiểm tra validation và quan sát yêu cầu thật; đừng đánh đồng “đã phát sự kiện submit” với “đã lưu thành công trên server”.
