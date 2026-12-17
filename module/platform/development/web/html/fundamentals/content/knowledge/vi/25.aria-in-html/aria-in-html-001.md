# Ưu tiên phần tử HTML có ngữ nghĩa sẵn có

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Diễn giải nguyên tắc **ưu tiên phần tử HTML gốc có ngữ nghĩa phù hợp** thay vì dựng điều khiển bằng `<div>`/`<span>` rồi gắn nhiều thuộc tính ARIA.
2. Phân biệt **ngữ nghĩa**, **tên truy cập**, **trạng thái**, **hành vi bàn phím** và **chức năng thực tế** của một điều khiển.
3. Chọn đúng các phần tử như `<button>`, `<a href>`, `<input>`, `<label>`, `<nav>`, `<main>`, `<details>`, `<table>` và `<img>` theo mục đích nội dung.
4. Giải thích vì sao `role="button"` hoặc `role="checkbox"` **không tự tạo** xử lý Enter, Space, Tab, trạng thái hay chức năng gửi biểu mẫu.
5. Sử dụng ARIA **để bổ sung thông tin còn thiếu** như tên phân biệt nhiều vùng điều hướng, mô tả hướng dẫn hoặc trạng thái trang hiện tại; tránh khai báo role thừa hay mâu thuẫn.
6. Thiết kế chức năng cốt lõi hoạt động được khi CSS hoặc JavaScript tải chậm, bị chặn hoặc lỗi.
7. Dùng trình duyệt, DevTools, bàn phím và công nghệ hỗ trợ để kiểm tra **hành vi thực tế**, không chỉ kiểm tra có thuộc tính ARIA hay chưa.

Bài thuộc chương **ARIA trong HTML** của module **WEB_HTML**. Mục tiêu của module là tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu, dựng DOM và tải tài nguyên để trang vẫn dùng được khi mạng chậm hoặc gặp lỗi.

Trong bối cảnh đó, **HTML có ngữ nghĩa là nền móng**, còn ARIA là công cụ bổ sung trong những trường hợp phù hợp. ARIA không phải “chế độ bật khả năng tiếp cận” cho một trang HTML thiếu cấu trúc.

## 1. Nguyên tắc đầu tiên: dùng HTML có sẵn nếu nó diễn đạt đúng mục đích

Một nguyên tắc thực hành quan trọng của WAI-ARIA là: **khi có phần tử hoặc thuộc tính HTML gốc cung cấp đúng ngữ nghĩa và hành vi cần thiết, hãy ưu tiên dùng chúng thay vì tự dựng lại bằng ARIA**.

Ví dụ, để tạo nút gửi:

~~~html
<button type="submit">Gửi đăng ký</button>
~~~

thường tốt hơn:

~~~html
<div role="button" tabindex="0" id="submit-fake">
  Gửi đăng ký
</div>
~~~

Vì `<button>` đã có vai trò và hành vi phù hợp trong trình duyệt:

- Có ngữ nghĩa **nút** mà công nghệ hỗ trợ thường nhận diện được.
- Có thể nhận focus bằng bàn phím khi khả dụng.
- Có hành vi kích hoạt bằng **Enter** và **Space** theo quy tắc native.
- Khi `type="submit"` và có biểu mẫu sở hữu, kích hoạt quy trình **gửi biểu mẫu**.
- Có thuộc tính `disabled` native để vô hiệu hóa khi cần.
- Có tên truy cập từ nội dung hiển thị nếu văn bản được viết đúng.

Ngược lại, `role="button"` **chỉ mô tả vai trò cho lớp trợ năng**; nó không làm `<div>` trở thành một nút native về mọi mặt.

### Cách nhớ

~~~text
Mục đích tương tác / nội dung
          |
          v
Có phần tử HTML native phù hợp không?
          |
     +----+----+
     |         |
    Có        Không
     |         |
     v         v
Dùng HTML    Xem xét pattern tương tác
native       tùy biến + ARIA + JS + test
     |
     v
ARIA chỉ bổ sung thông tin cần thiết
     |
     v
Kiểm thử DOM + bàn phím + công nghệ hỗ trợ
~~~

**Ưu tiên HTML gốc** không có nghĩa “không bao giờ được dùng ARIA”. Nó có nghĩa hãy **không làm lại** các tính năng mà trình duyệt đã cung cấp đúng mục đích.

## 2. Vì sao ngữ nghĩa HTML quan trọng với trình duyệt và công nghệ hỗ trợ?

Trình duyệt phân tích HTML thành **DOM**. Từ DOM, các thuộc tính, trạng thái điều khiển và ngữ cảnh, trình duyệt cung cấp thông tin cho **cây trợ năng (accessibility tree)** và API của hệ điều hành.

Sơ đồ khái quát:

~~~text
HTML ban đầu
    |
    v
HTML parser ---> DOM
                   |
                   +-- CSS ---> Bố cục / cách nhìn thấy
                   |
                   +-- JS  ---> Có thể thay đổi DOM, trạng thái
                   |
                   v
             Thông tin trợ năng
             (role, name, state, relations...)
                   |
                   v
        Trình đọc màn hình và công nghệ hỗ trợ
~~~

Một số phần tử có vai trò gốc dễ hiểu:

| HTML | Vai trò/ý nghĩa thường được cung cấp | Người dùng làm được gì? |
| --- | --- | --- |
| `<button>` | Nút thao tác | Kích hoạt bằng bàn phím và các phương thức hỗ trợ khác. |
| `<a href="…">` | Liên kết | Điều hướng đến địa chỉ/đoạn tài liệu. |
| `<nav>` | Vùng điều hướng | Tìm nhóm liên kết trong cấu trúc trang. |
| `<main>` | Vùng nội dung chính | Chuyển đến phần chính của tài liệu. |
| `<h1>` đến `<h6>` | Tiêu đề có cấp bậc | Duyệt theo danh sách tiêu đề. |
| `<ul>`, `<ol>`, `<li>` | Danh sách và mục | Hiểu nhóm mục có thứ tự hoặc không thứ tự. |
| `<input type="checkbox">` | Ô chọn | Đọc và thay đổi trạng thái chọn. |
| `<table>`, `<th>` | Bảng và ô tiêu đề | Xem quan hệ hàng/cột trong dữ liệu. |
| `<img alt="…">` | Hình có nội dung thay thế | Nghe/đọc mô tả khi hình không nhìn thấy. |

Thông tin trợ năng **có thể khác chi tiết** giữa các trình duyệt, vai trò, phiên bản và công nghệ hỗ trợ. Đừng học thuộc một câu thông báo chính xác cho mọi trình đọc màn hình. Hãy quan tâm đến **ý nghĩa và khả năng thao tác được truyền đạt**.

### Ngữ nghĩa không đồng nghĩa với kiểu dáng

~~~html
<h2>Thông tin đăng ký</h2>
<p>Chọn khóa học và nhập email.</p>
~~~

Nếu CSS làm `<h2>` nhỏ hơn đoạn `<p>`, thẻ h2 vẫn là **tiêu đề cấp 2** về ngữ nghĩa. Ngược lại:

~~~html
<div class="big-title">Thông tin đăng ký</div>
~~~

dù chữ rất lớn và in đậm, `<div>` **không tự trở thành heading** trong cấu trúc mà công nghệ hỗ trợ nhận diện.

**Kết luận:** CSS chịu trách nhiệm trình bày; HTML có ngữ nghĩa chịu trách nhiệm mô tả nội dung/điều khiển. ARIA có thể bổ sung metadata trợ năng, nhưng không nên được dùng để bù cho mọi quyết định chọn thẻ sai.

## 3. Phân biệt role, name, state, property và behavior

Khi đánh giá một điều khiển, đừng chỉ hỏi: “Có `role` chưa?”

| Thành phần | Câu hỏi | Ví dụ trên nút |
| --- | --- | --- |
| **Role** (vai trò) | Đây là loại điều khiển gì? | Button |
| **Accessible name** (tên truy cập) | Người dùng biết nó làm gì bằng cách nào? | “Gửi đăng ký” |
| **State** (trạng thái) | Nó đang bật/tắt, được chọn, mở hay vô hiệu hóa? | Disabled, pressed… tùy mẫu |
| **Relations/properties** | Điều khiển liên quan tới nhãn, mô tả hoặc vùng nào? | Nhãn, `aria-describedby` |
| **Keyboard behavior** | Tab, Enter, Space hoạt động ra sao? | Tab để focus; Enter/Space để kích hoạt |
| **Action/result** | Khi kích hoạt thì điều gì xảy ra thật? | Submit form hoặc thực hiện thao tác |

Một nút native đã giải quyết nhiều phần. Với điều khiển tự dựng, bạn phải chủ động triển khai những phần mà nền tảng **không cung cấp chỉ nhờ ARIA**.

### Ví dụ: role không tạo sự kiện kích hoạt đúng

~~~html
<div role="button" tabindex="0" id="fake-action">
  Hiện hướng dẫn
</div>
~~~

Đoạn HTML:

- Gắn một vai trò button cho lớp trợ năng.
- Cho phần tử vào thứ tự focus bằng `tabindex="0"`.
- **Chưa** tự xử lý Enter, Space hoặc nhấp chuột theo một mô hình nút hoàn chỉnh.
- **Chưa** định nghĩa chức năng hiện hướng dẫn.
- **Chưa** có vô hiệu hóa native như `disabled` của `<button>`.

Vì thế, nếu cần một nút, đơn giản hơn:

~~~html
<button type="button" id="show-help">
  Hiện hướng dẫn
</button>
~~~

Khi bổ sung JavaScript để thực hiện thao tác, bạn không phải tự viết lại toàn bộ cơ chế kích hoạt bàn phím của một nút native.

## 4. Nút bấm: dùng `<button>` thay vì `div role="button"`

### 4.1. Mẫu nên dùng

~~~html
<button type="button" id="toggle-instructions">
  Hiện hướng dẫn
</button>

<p id="instructions">
  Hãy nhập email hợp lệ để nhận tài liệu.
</p>
~~~

Nút có vai trò, tên và hành vi bàn phím gốc. `type="button"` cho biết đây là **nút thao tác** chứ không phải nút gửi biểu mẫu.

Nếu nút thực hiện chức năng gửi:

~~~html
<form action="/subscribe" method="post">
  <label for="email">Địa chỉ email</label>
  <input id="email" type="email" name="email" required>
  <button type="submit">Đăng ký</button>
</form>
~~~

Trình duyệt xử lý quy trình submit/validation theo quy tắc HTML mà không cần bạn gắn `role="button"` hoặc tự gọi `form.submit()`. Đường dẫn `/subscribe` là endpoint minh họa; để đăng ký thật cần có server nhận và kiểm tra dữ liệu.

### 4.2. Nếu cố dựng nút bằng div, bạn phải làm thêm gì?

Với:

~~~html
<div role="button" tabindex="0" id="open-panel">
  Mở bảng thông tin
</div>
~~~

người phát triển phải:

1. Xử lý kích hoạt bằng click/chuột và các phương thức pointer thích hợp.
2. Xử lý **Enter**.
3. Xử lý **Space**, gồm ngăn cuộn trang không mong muốn và quyết định thời điểm kích hoạt phù hợp.
4. Giữ thứ tự focus dễ hiểu.
5. Cung cấp chỉ báo focus nhìn thấy được.
6. Xử lý trạng thái vô hiệu hóa khi cần, không chỉ gắn `aria-disabled`.
7. Giữ phản hồi nhất quán khi nội dung/DOM cập nhật.

Tất cả đều là phần **ARIA không tự thực hiện**. Thông thường không có lý do để tốn công như vậy khi `<button>` đã phù hợp.

### 4.3. Nút submit, reset, button cần phân biệt rõ

~~~html
<button type="submit">Gửi dữ liệu</button>
<button type="reset">Khôi phục mặc định</button>
<button type="button">Mở trợ giúp</button>
~~~

Trong biểu mẫu, `<button>` không khai báo `type` thường hoạt động như **submit button**. Vì vậy nên ghi `type` **tường minh**, đặc biệt đối với nút mở menu hoặc hướng dẫn.

### 4.4. `disabled` khác `aria-disabled`

~~~html
<button type="submit" disabled>Đang xử lý</button>
~~~

`disabled` mang hành vi native: nút không thể được kích hoạt theo cách thông thường và thường không nằm trong thứ tự Tab.

~~~html
<button type="button" aria-disabled="true">
  Tính năng chưa sẵn sàng
</button>
~~~

`aria-disabled="true"` mô tả trạng thái **cho công nghệ hỗ trợ**, nhưng **không tự ngăn click hoặc ngăn xử lý sự kiện**. Nếu dùng nó, ứng dụng phải thực thi logic tránh hành động và giải thích trạng thái cho người dùng. Đừng thêm thuộc tính chỉ để “trông giống đã khóa” rồi cho thao tác vẫn chạy.

## 5. Điều hướng: dùng liên kết thật, không dùng nút giả liên kết

Khi một hành động đưa người dùng đến **một URL hoặc vị trí khác trong tài liệu**, hãy dùng `<a href>`:

~~~html
<a href="/courses/html">Mở khóa học HTML</a>
~~~

Liên kết gốc mang lại những khả năng mà một `<span role="link">` không tự có:

- Người dùng thường mở được bằng **Enter**.
- Có thể mở tab mới, sao chép địa chỉ liên kết hoặc dùng menu ngữ cảnh.
- Trình duyệt biết URL đích qua `href`.
- Công nghệ hỗ trợ có thể nhận ra vai trò và tên của liên kết.
- Nếu JavaScript không tải, liên kết vẫn có thể điều hướng khi URL đích tồn tại.

Không nên:

~~~html
<!-- Không có URL gốc; phụ thuộc mã click -->
<span role="link" tabindex="0" onclick="openCourse()">
  Mở khóa học HTML
</span>
~~~

### Nút hay liên kết?

| Người dùng muốn | Nên dùng | Lý do |
| --- | --- | --- |
| Mở trang giới thiệu khóa học | `<a href="/courses/html">` | Điều hướng. |
| Nhảy tới mục cuối trang | `<a href="#summary">` | Điều hướng fragment. |
| Mở/đóng một vùng trợ giúp tại chỗ | `<button type="button">` | Thay đổi trạng thái giao diện. |
| Gửi biểu mẫu | `<button type="submit">` | Gửi dữ liệu qua cơ chế form. |
| Đặt lại các trường nhập | `<button type="reset">` | Khôi phục trạng thái mặc định. |

Không nên viết `<a href="#" role="button">` chỉ để làm nút bấm. `href="#"` có thể khiến trang cuộn về đầu, thay đổi URL fragment hoặc sinh hành vi điều hướng không mong muốn. Chọn `<button>` cho thao tác.

### Đừng dùng `role="link"` thay `href`

~~~html
<!-- Không nên -->
<a role="link">Xem bài học</a>

<!-- Nên -->
<a href="/lessons/intro">Xem bài học</a>
~~~

Một thẻ `<a>` không có `href` không có chức năng liên kết đầy đủ chỉ vì được gắn role. Nếu chưa có địa chỉ, hãy cân nhắc liệu đây thực sự có phải một liên kết hay không và cung cấp một trạng thái/đường đi phù hợp.

## 6. Biểu mẫu: ưu tiên input, label và validation của HTML

Một ô nhập đầy đủ không chỉ có chữ và đường viền:

~~~html
<form action="/newsletter" method="post">
  <label for="subscriber-email">Email nhận bài học</label>
  <input
    id="subscriber-email"
    name="email"
    type="email"
    autocomplete="email"
    required>
  <button type="submit">Đăng ký nhận tin</button>
</form>
~~~

Ở đây:

- `<label for="subscriber-email">` gắn tên điều khiển với `id="subscriber-email"`.
- `type="email"` chỉ định loại dữ liệu, bàn phím phù hợp trên một số thiết bị và cơ chế kiểm tra cú pháp cơ bản.
- `required` yêu cầu điền thông tin khi có áp dụng constraint validation.
- `name="email"` cung cấp tên trường khi gửi form.
- `<button type="submit">` kích hoạt quy trình gửi gốc.
- Server vẫn phải kiểm tra dữ liệu và quyền phù hợp; validation phía client không thể là ranh giới bảo mật.

### Không thay label bằng `aria-label` nếu có thể viết nhãn hiển thị

~~~html
<!-- Có tên truy cập nhưng thiếu nhãn hiển thị -->
<input type="email" name="email" aria-label="Email nhận bài học">
~~~

Khi có thể, ưu tiên:

~~~html
<label for="user-email">Email nhận bài học</label>
<input id="user-email" type="email" name="email">
~~~

Nhãn hiển thị giúp cả người đọc bằng mắt, người dùng phóng to và công nghệ hỗ trợ. Nhấp vào nhãn phù hợp còn có thể đưa focus hoặc kích hoạt điều khiển theo cơ chế HTML.

**Không dùng `placeholder` làm nhãn duy nhất.** Nội dung placeholder có thể biến mất khi nhập và không thay được tên trường rõ ràng.

### `aria-required` không thay thế `required`

~~~html
<!-- Chỉ mô tả cho công nghệ hỗ trợ, không tạo constraint validation -->
<input id="contact" name="contact" aria-required="true">
~~~

Nếu muốn HTML yêu cầu điền trường:

~~~html
<label for="contact-required">Thông tin liên hệ</label>
<input id="contact-required" name="contact" required>
~~~

`required` trên điều khiển native hỗ trợ thuộc tính sẽ tham gia kiểm tra ràng buộc HTML. `aria-required` không tự thực thi quy tắc kiểm tra hoặc ngăn gửi. Nếu dùng trên widget tùy biến, ứng dụng phải tự triển khai hành vi tương ứng.

### Mô tả bổ sung là tình huống ARIA có ích

~~~html
<label for="password">Mật khẩu</label>
<p id="password-hint">
  Dùng ít nhất 12 ký tự và tránh thông tin dễ đoán.
</p>
<input
  id="password"
  name="password"
  type="password"
  minlength="12"
  autocomplete="new-password"
  aria-describedby="password-hint"
  required>
~~~

Tại đây `aria-describedby` bổ sung **mối quan hệ mô tả**, trong khi thẻ `<label>` và các thuộc tính native tiếp tục đảm nhiệm chức năng chính.

## 7. Checkbox, radio và select: đừng tự dựng trạng thái nếu không cần

### 7.1. Checkbox native

~~~html
<label>
  <input type="checkbox" name="updates" value="yes">
  Nhận thông báo bài học mới
</label>
~~~

Một checkbox native có các khả năng sẵn có:

- Có trạng thái `checked` có thể đọc qua DOM và công nghệ hỗ trợ.
- Thường có thể bật/tắt bằng **Space** khi được focus.
- Có quy tắc gửi dữ liệu khi được chọn và có `name`.
- Có thể được `disabled` khi cần.
- Được kết nối với nhãn qua cơ chế label HTML.

Đoạn sau **chưa tương đương**:

~~~html
<div
  role="checkbox"
  aria-checked="false"
  tabindex="0">
  Nhận thông báo bài học mới
</div>
~~~

Nó mới khai báo vai trò/trạng thái ban đầu. Ứng dụng còn phải xử lý Space/click, cập nhật `aria-checked`, biểu diễn trạng thái nhìn thấy, focus và gửi dữ liệu nếu thuộc biểu mẫu.

### 7.2. Radio button có quan hệ nhóm

~~~html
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
~~~

`<fieldset>` và `<legend>` cung cấp tên nhóm có nghĩa. Các radio cùng `name="mode"` tham gia quan hệ nhóm theo HTML. Không cần viết `role="radiogroup"` trên một `<div>` nếu cấu trúc native đã đáp ứng nhu cầu.

### 7.3. Select native

~~~html
<label for="learning-track">Lộ trình học</label>
<select id="learning-track" name="track">
  <option value="html">HTML</option>
  <option value="css">CSS</option>
  <option value="javascript">JavaScript</option>
</select>
~~~

Điều khiển `<select>` có hành vi chọn, trạng thái, sự kiện và quy tắc gửi form riêng. Nếu thay nó bằng một combobox tùy biến với ARIA, bạn phải xử lý nhiều trường hợp bàn phím, focus, chọn mục và trạng thái mở/đóng; đây là một mô hình phức tạp hơn nhiều so với việc chỉ gắn `role="combobox"`.

**Ngoại lệ hợp lý:** Đôi khi thiết kế thật sự cần một widget không có phần tử native đáp ứng đầy đủ. Khi đó ARIA và JavaScript có thể là cần thiết, nhưng cần dựa trên **mẫu tương tác đã được chuẩn hóa, kiểm thử đầy đủ**, không phải là lựa chọn mặc định chỉ vì muốn tùy chỉnh giao diện.

## 8. Nội dung mở rộng: `<details>` và `<summary>` trước khi tự dựng accordion

Để người dùng tự mở/thu gọn một đoạn giải thích, HTML có phần tử sẵn có:

~~~html
<details>
  <summary>DOM khác HTML gốc như thế nào?</summary>
  <p>
    HTML gốc được trình duyệt phân tích thành DOM.
    JavaScript có thể làm DOM thay đổi sau khi tải trang.
  </p>
</details>
~~~

Lợi ích:

- `<summary>` là điều khiển mở/đóng native của `<details>`.
- Trình duyệt quản lý trạng thái mở qua thuộc tính `open`.
- Người dùng có thể kích hoạt bằng các cơ chế bàn phím hỗ trợ.
- Không cần JavaScript chỉ để đổi nội dung ẩn/hiện.
- Nếu CSS không tải, cấu trúc vẫn có khả năng tương tác nền tảng.

Không nhất thiết phải thay bằng:

~~~html
<div role="button" tabindex="0"
     aria-expanded="false" aria-controls="more-info">
  DOM khác HTML gốc như thế nào?
</div>
<div id="more-info" hidden>
  ...
</div>
~~~

Trong phiên bản tùy biến, ARIA chỉ mô tả `aria-expanded` và `aria-controls`; ứng dụng còn phải triển khai kích hoạt, đổi trạng thái và cập nhật nội dung.

### Khi `<details>` chưa đáp ứng yêu cầu

Một accordion phức tạp có thể có các yêu cầu riêng về nhiều panel, heading, phím tắt, nhóm chỉ một mục mở và cấu trúc tương tác. Khi đó có thể dùng `<button aria-expanded="…">` cùng logic JS, thay vì `<div role="button">`.

Ví dụ nguyên tắc:

~~~html
<h2>
  <button
    type="button"
    id="section-button"
    aria-expanded="false"
    aria-controls="section-panel">
    Ví dụ nâng cao
  </button>
</h2>
<div id="section-panel" hidden>
  <p>Đây là phần nội dung chỉ mở theo yêu cầu.</p>
</div>
~~~

Mẫu này **chưa hoạt động nếu chỉ có HTML**; JavaScript phải thay trạng thái `hidden` và cập nhật `aria-expanded` cùng nhau. Nếu nội dung là thiết yếu và JavaScript có thể không tải, cân nhắc `<details>` hoặc cho nội dung hiển thị từ HTML ban đầu.

## 9. Hộp thoại: `<dialog>` thay cho một div giả modal

Khi người dùng cần xác nhận một hành động:

~~~html
<dialog id="leave-confirmation" aria-labelledby="leave-title">
  <h2 id="leave-title">Rời bản nháp?</h2>
  <p>Những thay đổi chưa lưu có thể bị mất.</p>
  <form method="dialog">
    <button type="submit" value="cancel">Ở lại</button>
    <button type="submit" value="confirm">Tiếp tục</button>
  </form>
</dialog>
~~~

Khi mở bằng `showModal()`, dialog dùng mô hình modal native, bao gồm top layer và cách xử lý nền trang/focus theo quy tắc trình duyệt. Dùng một `<div role="dialog" aria-modal="true">` **không tự tạo** những hành vi đó.

### Cần phân biệt

~~~js
const dialog = document.getElementById("leave-confirmation");
dialog.showModal(); // Mở theo mô hình modal.
// dialog.close();  // Đóng tường minh khi phù hợp.
~~~

Trong môi trường hỗ trợ, Escape thường có thể yêu cầu đóng modal. Nút đóng/hủy vẫn nên xuất hiện rõ ràng. ARIA không thay thế quản lý focus, khả năng thoát hộp thoại hoặc xử lý dữ liệu chưa lưu.

Nếu chỉ cần mở/đóng một phần bài học trong luồng trang, `<details>` thường là lựa chọn đơn giản hơn `<dialog>`.

## 10. Cấu trúc trang: dùng các landmark HTML

Các vùng quan trọng thường có phần tử chuyên dụng:

~~~html
<header>
  <p>Thư viện học Web</p>
</header>

<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/courses">Khóa học</a>
</nav>

<main id="main-content">
  <h1>Học HTML cơ bản</h1>
  <p>Hướng dẫn xây dựng tài liệu HTML đúng ngữ nghĩa.</p>
</main>

<footer>
  <p>Thông tin bản quyền và hỗ trợ.</p>
</footer>
~~~

Bạn **không cần** thêm `role="navigation"` lên `<nav>` hoặc `role="main"` lên `<main>` để tạo các landmark tương ứng.

### Vì sao nên dùng phần tử native?

| Nhu cầu | Nên dùng | Cách thường không cần thiết |
| --- | --- | --- |
| Vùng nội dung chính | `<main>` | `<div role="main">` |
| Vùng điều hướng | `<nav>` | `<div role="navigation">` |
| Vùng bổ sung liên quan | `<aside>` | `<div role="complementary">` |
| Bài viết độc lập | `<article>` | `<div role="article">` |
| Header của trang | `<header>` ở ngữ cảnh phù hợp | `<div role="banner">` |
| Footer của trang | `<footer>` ở ngữ cảnh phù hợp | `<div role="contentinfo">` |

**Chú ý ngữ cảnh:** `<header>` và `<footer>` không luôn ánh xạ thành landmark cấp trang khi chúng nằm trong những ngữ cảnh sectioning nhất định. Đừng chỉ dựa vào tên thẻ mà đoán mọi phần tử đều tạo landmark giống nhau.

### Khi ARIA bổ sung hữu ích

Nếu một trang có **hai vùng `<nav>`**, hãy đặt tên phân biệt:

~~~html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/courses">Khóa học</a>
</nav>

<nav aria-label="Điều hướng trong bài">
  <a href="#overview">Tổng quan</a>
  <a href="#examples">Ví dụ</a>
</nav>
~~~

Ở đây, ARIA **bổ sung tên phân biệt**, còn `<nav>` vẫn giữ vai trò HTML native.

Nếu có heading hiển thị, bạn cũng có thể dùng `aria-labelledby` để lấy tên vùng từ heading, tránh hai nơi phải duy trì cùng một chuỗi:

~~~html
<nav aria-labelledby="chapter-nav-title">
  <h2 id="chapter-nav-title">Các mục trong chương</h2>
  <a href="#semantics">Ngữ nghĩa</a>
  <a href="#forms">Biểu mẫu</a>
</nav>
~~~

**Không thêm ARIA chỉ để lặp lại những gì phần tử đã có.** Với một vùng `<nav>` duy nhất, tùy ngữ cảnh không nhất thiết phải có `aria-label`; tên trở nên đặc biệt có ích khi cần phân biệt nhiều vùng cùng loại.

## 11. Tiêu đề: `h1`–`h6` thay vì `role="heading"`

Cấu trúc tài liệu:

~~~html
<main>
  <h1>Học HTML</h1>

  <section>
    <h2>Phần tử có ngữ nghĩa</h2>
    <p>Các phần tử mô tả vai trò của nội dung.</p>

    <h3>Ví dụ về heading</h3>
    <p>Dùng cấp heading theo cấu trúc chủ đề.</p>
  </section>
</main>
~~~

Người dùng công nghệ hỗ trợ có thể duyệt theo cấp tiêu đề. Còn:

~~~html
<div role="heading" aria-level="2">
  Phần tử có ngữ nghĩa
</div>
~~~

cần thêm `role="heading"` và `aria-level="2"` chỉ để tái hiện một phần thông tin mà `<h2>` đã cung cấp sẵn.

### Phân biệt cấu trúc với kích thước chữ

Nếu muốn h2 trông nhỏ, hãy thay đổi bằng CSS:

~~~html
<h2 class="compact-heading">Biểu mẫu</h2>
~~~

~~~css
.compact-heading {
  font-size: 1.1rem;
}
~~~

Đừng chọn `<h5>` chỉ vì kiểu chữ mặc định của nó nhỏ. Cấp heading phải phản ánh **phân cấp nội dung**, không phải nhu cầu trình bày.

## 12. Danh sách: để ul, ol và li thể hiện nhóm dữ liệu

Khi có tập hợp mục không thứ tự:

~~~html
<h2>Kỹ năng cần học</h2>
<ul>
  <li>Viết cấu trúc HTML hợp lệ.</li>
  <li>Đặt tên nhãn cho biểu mẫu.</li>
  <li>Kiểm tra điều hướng bằng bàn phím.</li>
</ul>
~~~

Khi thứ tự quan trọng:

~~~html
<h2>Các bước kiểm thử</h2>
<ol>
  <li>Mở trang bằng bàn phím.</li>
  <li>Đi tới biểu mẫu.</li>
  <li>Nhập dữ liệu thử và gửi.</li>
</ol>
~~~

Không nên thay thành các `<div>` rồi gắn `role="list"`/`role="listitem"` nếu không có nhu cầu kỹ thuật đặc biệt. Native list đơn giản hơn và sẵn sàng khi CSS hoặc JavaScript chưa tải.

**Không dùng danh sách chỉ để tạo dấu chấm trang trí**, và cũng đừng bỏ cấu trúc danh sách khi nội dung thực sự là danh sách. Ý nghĩa của phần tử phải đến từ quan hệ nội dung.

## 13. Bảng: th, caption và scope trước khi dựng lưới ARIA

Với dữ liệu hàng/cột, bảng HTML:

~~~html
<table>
  <caption>Thời lượng học dự kiến</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>3 giờ</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>2 giờ</td>
    </tr>
  </tbody>
</table>
~~~

Trong ví dụ:

- `<table>` là bảng dữ liệu, không phải bảng để căn bố cục trang.
- `<caption>` đặt tên/mô tả mục đích bảng.
- `<th scope="col">` liên kết ô tiêu đề theo cột.
- `<th scope="row">` liên kết ô tiêu đề theo hàng.
- `<td>` biểu thị ô dữ liệu.

Không cần dựng lại bằng:

~~~html
<div role="table">
  <div role="row">
    <div role="columnheader">Chủ đề</div>
    <div role="columnheader">Thời lượng</div>
  </div>
  <!-- Phải tiếp tục mô tả đầy đủ các hàng và ô... -->
</div>
~~~

ARIA có vai trò quan trọng với những widget/lưới phức tạp trong một số ứng dụng, nhưng bảng dữ liệu tĩnh thông thường đã được HTML giải quyết. Một **lưới tương tác** có điều hướng ô bằng phím mũi tên là mô hình phức tạp khác bảng dữ liệu; không nên chọn `role="grid"` chỉ vì muốn có đường viền và hàng cột đẹp.

## 14. Hình ảnh: dùng img, alt và figure đúng mục đích

Hình mang thông tin:

~~~html
<figure>
  <img
    src="/images/html-document-tree.png"
    alt="Sơ đồ gồm html, head, body và các phần tử con">
  <figcaption>
    Mối quan hệ cha–con trong cây tài liệu HTML.
  </figcaption>
</figure>
~~~

Một phần tử `<img>` với `alt` phù hợp thường là cách chuẩn để đưa hình có mô tả vào tài liệu.

Hình chỉ trang trí:

~~~html
<img src="/images/decorative-separator.svg" alt="">
~~~

`alt=""` là cách xác định hình **không cần tên truy cập riêng** khi nó thực sự chỉ trang trí và không truyền thông tin chưa có ở nơi khác.

Không nên viết:

~~~html
<div
  role="img"
  aria-label="Sơ đồ HTML"
  class="background-picture"></div>
~~~

chỉ để thay một `<img src="…" alt="…">` khi hình ảnh vốn là nội dung độc lập. Ảnh nền CSS có thể không tải, và một mô tả chung chung có thể không chuyển tải thông tin thực.

### ARIA không thay thế văn bản thay thế có nghĩa

`alt="ảnh"` hoặc `aria-label="hình minh họa"` không đủ nếu hình truyền thông tin mà người đọc cần hiểu. Hãy mô tả **nội dung và chức năng liên quan**, hoặc cung cấp giải thích dài hơn trong nội dung xung quanh khi hình phức tạp.

### Với biểu tượng nằm trong nút

~~~html
<button type="button">
  <span aria-hidden="true">★</span>
  Đánh dấu yêu thích
</button>
~~~

Ở đây biểu tượng ★ là trang trí và văn bản “Đánh dấu yêu thích” đã mô tả hành động. `aria-hidden="true"` trên biểu tượng giúp tránh đọc lặp trong một số tình huống.

**Không** gắn `aria-hidden="true"` lên chính nút hay phần tử cha chứa điều khiển focusable; làm vậy có thể khiến điều khiển vẫn focus được nhưng biến mất khỏi thông tin trợ năng.

## 15. Khi nào ARIA bổ sung đúng cách?

ARIA rất hữu ích nếu dùng để **bổ sung thông tin không được HTML diễn đạt đầy đủ trong tình huống cụ thể**, mà không thay các phần tử native vốn đã hợp lý.

### 15.1. Tên phân biệt nhiều vùng cùng loại

~~~html
<nav aria-label="Điều hướng khóa học">
  <a href="/courses">Danh sách khóa học</a>
</nav>
~~~

`<nav>` vẫn là vùng điều hướng native. `aria-label` làm tên vùng dễ phân biệt khi có nhiều navigation landmarks.

### 15.2. Mô tả bổ sung cho trường nhập

~~~html
<label for="user-code">Mã người học</label>
<p id="code-help">Mã gồm 6 chữ số, không chứa khoảng trắng.</p>
<input
  id="user-code"
  name="studentCode"
  inputmode="numeric"
  pattern="[0-9]{6}"
  aria-describedby="code-help"
  required>
~~~

`aria-describedby` liên kết mô tả với trường; `pattern` và `required` thực hiện ràng buộc native tương ứng. Máy chủ vẫn phải kiểm tra mã nhận được.

### 15.3. Đánh dấu trang hiện tại

~~~html
<nav aria-label="Điều hướng học phần">
  <a href="/courses/html/intro">Giới thiệu</a>
  <a href="/courses/html/forms" aria-current="page">
    Biểu mẫu
  </a>
  <a href="/courses/html/media">Đa phương tiện</a>
</nav>
~~~

`aria-current="page"` bổ sung trạng thái **trang hiện tại** cho liên kết. Nó không thay `href`, không tự điều hướng và không phải `aria-selected` dành cho các mẫu chọn khác.

### 15.4. Thông báo kết quả thay đổi động

~~~html
<button type="button" id="check-answer">Kiểm tra câu trả lời</button>
<p id="answer-status" role="status"></p>
~~~

Nếu JavaScript cập nhật nội dung đoạn văn **khi có kết quả thật**, vai trò status có thể giúp công nghệ hỗ trợ nhận biết thông báo không khẩn cấp.

~~~js
const button = document.getElementById("check-answer");
const status = document.getElementById("answer-status");

button.addEventListener("click", () => {
  // Demo: chỉ báo rằng thao tác kiểm tra được yêu cầu.
  status.textContent = "Đã nhận yêu cầu kiểm tra câu trả lời.";
});
~~~

Đoạn mã không tự đánh giá đáp án thật; ứng dụng cần dùng kết quả thực tế để cập nhật thông báo thành công/thất bại. `role="status"` không thay cho xử lý nghiệp vụ.

### 15.5. Trạng thái mở/đóng khi cần xây mẫu tùy biến

Nếu cần một panel được điều khiển bằng JS mà `<details>` không đáp ứng:

~~~html
<button
  type="button"
  id="filter-button"
  aria-expanded="false"
  aria-controls="filter-panel">
  Bộ lọc nâng cao
</button>
<div id="filter-panel" hidden>
  <p>Các tùy chọn lọc bổ sung.</p>
</div>
~~~

Khi được kích hoạt, mã phải đổi **cả** trạng thái nội dung và `aria-expanded` tương ứng. Một thuộc tính ARIA bị bỏ quên sẽ thông báo sai cho người dùng công nghệ hỗ trợ.

Trong các trường hợp đã có cơ chế HTML khai báo như `<details>` hoặc `popover` đáp ứng mục tiêu, nên đánh giá lựa chọn đó trước khi xây logic tùy biến.

## 16. Những trường hợp ARIA dễ bị lạm dụng hoặc mâu thuẫn

### 16.1. Lặp lại vai trò vốn đã có

~~~html
<!-- Thừa trong trường hợp thông thường -->
<button role="button" type="button">Xem chi tiết</button>
<nav role="navigation">...</nav>
<main role="main">...</main>
~~~

Việc lặp role không mang thêm khả năng thao tác. Tệ hơn, thói quen gắn role tùy ý có thể dẫn tới những role mâu thuẫn với hành vi thực.

### 16.2. Đổi role không đổi chức năng thật

~~~html
<!-- Trông như nút với công nghệ hỗ trợ nhưng vẫn là link điều hướng -->
<a href="/courses/html" role="button">Xem khóa học</a>
~~~

Với mục đích điều hướng, hãy bỏ role button và dùng link native. Dù role được đổi, hành vi liên quan tới URL và các kỳ vọng keyboard vẫn khác một nút thao tác; không nên tạo ra thông tin role sai với chức năng.

### 16.3. Cố biến bảng dữ liệu thành phần tử trình bày

~~~html
<!-- Không nên che ngữ nghĩa bảng thật khi người dùng cần quan hệ ô -->
<table role="presentation">
  <!-- Các hàng dữ liệu ... -->
</table>
~~~

Nếu nội dung là bảng dữ liệu, hãy giữ ngữ nghĩa của `<table>` và cung cấp header/caption thích hợp. Role trình bày chỉ nên dùng trong những ngữ cảnh được phép và thực sự không cần truyền ngữ nghĩa bảng, không phải mẹo sửa cách trình đọc màn hình đọc dữ liệu.

### 16.4. aria-hidden trên phần tử tương tác

~~~html
<!-- Sai ý định: nút có thể nhận focus nhưng bị ẩn khỏi trợ năng -->
<button type="button" aria-hidden="true">Mở khóa học</button>
~~~

`aria-hidden="true"` không phải cách vô hiệu hóa nút hoặc làm nó biến mất khỏi trang. Không đặt nó lên phần tử focusable hay phần tử cha vẫn chứa các điều khiển focusable; người dùng có thể gặp một “điểm Tab không tên”.

### 16.5. ARIA state không tự đồng bộ với UI

~~~html
<button type="button" aria-expanded="true">
  Bộ lọc
</button>
<div hidden>...</div>
~~~

Trạng thái `aria-expanded="true"` nói “đang mở”, trong khi vùng điều khiển lại bị `hidden`. Đây là **mâu thuẫn**; cần bảo đảm trạng thái ARIA và khả năng hiển thị thực tế nhất quán.

### 16.6. aria-label không phải nơi chứa mọi lời giải thích

`aria-label` có thể cung cấp **tên truy cập** khi không có nhãn nhìn thấy phù hợp trong những trường hợp được hỗ trợ. Nhưng nó không phải nơi lưu đoạn hướng dẫn dài. Với lời giải thích chi tiết, thường dùng **văn bản hiển thị** và `aria-describedby` khi cần liên kết mô tả.

Không nên mặc định mọi thẻ `<div>` hay `<span>` đều nhận được tên truy cập hữu ích chỉ cần gắn `aria-label`: việc đặt tên còn phụ thuộc vào vai trò và quy tắc của phần tử.

## 17. HTML-first còn là chiến lược chống lỗi tải tài nguyên

Một ứng dụng có thể tải:

1. HTML.
2. Stylesheet để định dạng.
3. JavaScript để tăng cường tương tác.
4. API để lấy dữ liệu mới.

Nếu nội dung và các hành động cơ bản đã ở trong **HTML ban đầu**, trang vẫn có thể sử dụng một phần đáng kể khi những lớp sau chưa sẵn sàng.

### Ví dụ: giao diện chỉ sống nhờ JavaScript

~~~html
<div id="course-link" role="link" tabindex="0">
  Mở bài học HTML
</div>

<script>
  document.getElementById("course-link").addEventListener("click", () => {
    window.location.href = "/lessons/html";
  });
</script>
~~~

Nếu JS không chạy, nội dung chữ có thể còn nhưng chức năng điều hướng không còn. Người dùng bàn phím nhấn Enter cũng không tự kích hoạt như một liên kết native.

### Chuyển sang HTML có ý nghĩa ngay từ đầu

~~~html
<a href="/lessons/html">Mở bài học HTML</a>
~~~

Không cần chờ script để có đường đi. CSS có thể tạo kiểu nút cho liên kết nếu thiết kế yêu cầu, nhưng **ngữ nghĩa vẫn là điều hướng**.

### Một nguyên tắc cho toàn module

| Lớp | Trách nhiệm chính | Nếu bị lỗi |
| --- | --- | --- |
| HTML | Ngữ nghĩa, nội dung, liên kết, biểu mẫu cơ bản | Cần là phần có ích nhất ngay từ đầu. |
| CSS | Bố cục, kiểu dáng, tương phản, trình bày | Nội dung và thứ tự đọc vẫn nên hợp lý. |
| JavaScript | Tương tác nâng cao, cập nhật trạng thái, tải thêm dữ liệu | Hành động cơ bản nên có fallback khi khả thi. |
| Server/API | Dữ liệu, xác thực, phân quyền, xử lý yêu cầu | Phản hồi lỗi rõ; không giả vờ đã thành công. |
| ARIA | Vai trò/trạng thái/mối quan hệ trợ năng phù hợp | Không tự thay chức năng native hay server. |

**Không có mã ARIA nào tự cứu được một đường dẫn không tồn tại, một form thiếu endpoint hoặc một script có chức năng bắt buộc nhưng đã lỗi.**

## 18. Ví dụ hoàn chỉnh: trang học HTML có ngữ nghĩa và ARIA bổ sung

Ví dụ dưới đây dùng **HTML gốc cho chức năng chính**. ARIA chỉ bổ sung tên cho vùng điều hướng và chỉ ra trang hiện tại, mô tả hướng dẫn nhập liệu. Nội dung vẫn đọc được khi CSS hay JavaScript không hoạt động.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML có ngữ nghĩa | Thư viện Web</title>
  <meta
    name="description"
    content="Ví dụ về HTML native, ARIA bổ sung và biểu mẫu có nhãn.">
  <style>
    body {
      max-width: 48rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
      font: 1rem/1.5 system-ui, sans-serif;
    }
    nav a { margin-inline-end: 1rem; }
    label { display: block; margin-top: 0.8rem; }
    input, button { font: inherit; }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
    .panel {
      border: 1px solid #888;
      border-radius: 0.5rem;
      padding: 1rem;
      margin-block: 1rem;
    }
  </style>
</head>
<body>
  <a href="#main-content">Bỏ qua điều hướng đến nội dung chính</a>

  <header>
    <p><strong>Thư viện học Web</strong></p>
  </header>

  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/courses/html" aria-current="page">HTML</a>
    <a href="/courses/css">CSS</a>
  </nav>

  <main id="main-content">
    <h1>Học HTML đúng ngữ nghĩa</h1>
    <p>
      Dùng phần tử native khi chúng đáp ứng đúng mục đích;
      chỉ bổ sung ARIA cho thông tin còn thiếu.
    </p>

    <section class="panel" aria-labelledby="benefits-heading">
      <h2 id="benefits-heading">Lợi ích cần ghi nhớ</h2>
      <ul>
        <li>Liên kết thật có thể mở khi JavaScript không chạy.</li>
        <li>Nút HTML có hành vi bàn phím native.</li>
        <li>Form native có label và kiểm tra ràng buộc cơ bản.</li>
      </ul>
    </section>

    <section class="panel" aria-labelledby="examples-heading">
      <h2 id="examples-heading">Ví dụ tương tác</h2>

      <details>
        <summary>Tại sao không dùng div role="button"?</summary>
        <p>
          Role chỉ mô tả vai trò cho công nghệ hỗ trợ.
          Một div không tự có hành vi bàn phím,
          disabled hoặc gửi biểu mẫu như button.
        </p>
      </details>

      <p>
        <a href="/lessons/html-semantics">
          Đọc bài về phần tử HTML có ngữ nghĩa
        </a>
      </p>
    </section>

    <section class="panel" aria-labelledby="form-heading">
      <h2 id="form-heading">Nhận tài liệu học tập</h2>

      <form action="/subscribe" method="post">
        <label for="study-email">Email</label>
        <p id="email-description">
          Nhập địa chỉ email để nhận thông báo bài học mới.
        </p>
        <input
          id="study-email"
          name="email"
          type="email"
          autocomplete="email"
          aria-describedby="email-description"
          required>

        <fieldset>
          <legend>Nội dung muốn nhận</legend>
          <label>
            <input type="checkbox"
                   name="topics" value="html" checked>
            HTML
          </label>
          <label>
            <input type="checkbox"
                   name="topics" value="accessibility">
            Khả năng tiếp cận
          </label>
        </fieldset>

        <button type="submit">Đăng ký nhận tài liệu</button>
      </form>
    </section>

    <section class="panel" aria-labelledby="table-heading">
      <h2 id="table-heading">Thời lượng đề xuất</h2>
      <table>
        <caption>Thời lượng tham khảo theo chủ đề</caption>
        <thead>
          <tr>
            <th scope="col">Chủ đề</th>
            <th scope="col">Thời lượng</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">HTML</th>
            <td>3 giờ</td>
          </tr>
          <tr>
            <th scope="row">Biểu mẫu</th>
            <td>2 giờ</td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>

  <footer>
    <p>Nội dung minh họa cho bài học HTML và ARIA.</p>
  </footer>
</body>
</html>
~~~

### Tại sao ví dụ này là HTML-first?

1. `<header>`, `<nav>`, `<main>` và `<footer>` tổ chức tài liệu bằng phần tử có nghĩa.
2. Các heading theo phân cấp h1/h2, không phải `div role="heading"`.
3. `<a href>` cung cấp điều hướng gốc.
4. `<details>`/`<summary>` tạo phần nội dung có thể mở/đóng **không cần script**.
5. `<form>`, `<label>`, `<input>`, `<fieldset>`, `<legend>` và `<button>` tạo chức năng biểu mẫu nền tảng.
6. `<table>`/`<caption>`/`<th scope>` tạo quan hệ dữ liệu bảng native.
7. `aria-label`, `aria-current` và `aria-describedby` chỉ **bổ sung** tên vùng, trạng thái trang và mô tả.
8. CSS chỉ làm giao diện dễ nhìn hơn; bỏ CSS không làm mất nội dung quan trọng.

### Giới hạn cần nói rõ

Các URL `/courses/html`, `/lessons/html-semantics` và `/subscribe` là **ví dụ**. Nếu mở trang bằng `file://` mà không có ứng dụng/server cung cấp những đường dẫn này, liên kết có thể không đi đến tài nguyên thật và form không thể đăng ký thành công. **Ngữ nghĩa tốt không tự tạo hệ thống backend**.

Khi triển khai thật, server phải xác nhận email, xử lý đăng ký, bảo vệ dữ liệu và trả phản hồi đúng. HTML validation chỉ hỗ trợ người dùng, không phải kiểm tra bảo mật cuối cùng.

## 19. Kiểm tra bằng bàn phím, DevTools và công nghệ hỗ trợ

### 19.1. Kiểm tra không dùng chuột

Trên trang phần 18:

1. Tải trang bằng trình duyệt.
2. Nhấn **Tab** từ đầu: liên kết bỏ qua điều hướng, các liên kết trong nav, liên kết bài học, biểu mẫu và nút gửi có được truy cập theo thứ tự hợp lý không?
3. Nhấn **Enter** trên liên kết `<a href>`: có điều hướng đến URL tương ứng không?
4. Focus vào `<summary>` và kích hoạt bằng bàn phím: nội dung có mở/đóng không?
5. Focus vào checkbox và dùng **Space** để đổi trạng thái.
6. Nhập email sai rồi nhấn nút submit: trình duyệt có kiểm tra định dạng không?
7. Quan sát **chỉ báo focus** có nhìn thấy được không?

Không cần gắn `tabindex="0"` lên mọi `<a href>`, `<button>` và `<input>`: chúng vốn có cơ chế focus phù hợp. Cũng không nên dùng `tabindex` số dương để vá thứ tự DOM bị thiết kế sai.

### 19.2. Kiểm tra DOM và Accessibility Tree

Mở **DevTools → Elements/Inspector**:

- Chọn `<nav>` và xem thông tin vai trò navigation trong tab Accessibility khi công cụ hỗ trợ.
- Chọn `<button type="submit">`: nó có tên nhận biết từ văn bản hay không?
- Chọn `<input type="email">`: tên có đến từ label, mô tả có đến từ `aria-describedby` không?
- Chọn `<h2>`: vai trò heading và level có hợp lý không?
- Chọn `<table>` và các `<th>`: quan hệ hàng/cột có thể kiểm tra không?
- Chọn checkbox: trạng thái checked có được phản ánh không?

Accessibility Tree có thể lọc, gộp hoặc diễn giải node khác với DOM đầy đủ. Việc thấy HTML đúng trong Elements **chưa chứng minh** trải nghiệm đọc màn hình đã tốt.

### 19.3. Đọc các thuộc tính DOM đơn giản

Trong Console của trang thử nghiệm:

~~~js
const email = document.getElementById("study-email");
const submitButton = document.querySelector('button[type="submit"]');
const checkbox = document.querySelector('input[type="checkbox"]');

console.table({
  emailLabelCount: email.labels?.length ?? 0,
  emailRequired: email.required,
  emailType: email.type,
  buttonType: submitButton?.type,
  checkboxChecked: checkbox?.checked,
  navCount: document.querySelectorAll("nav").length
});
~~~

Đây là kiểm tra **cấu trúc và trạng thái DOM**, không phải công cụ tự kết luận mức độ tiếp cận. Thử thao tác thật và quan sát phản hồi từ công nghệ hỗ trợ khi có điều kiện.

### 19.4. Kiểm tra những thuộc tính ARIA dễ mâu thuẫn

Ví dụ rà soát đơn giản:

~~~js
const namedDescriptions = [
  ...document.querySelectorAll("[aria-describedby]")
];

console.table(namedDescriptions.map((element) => {
  const ids = element.getAttribute("aria-describedby")
    .trim().split(/\s+/);
  return {
    element: element.tagName.toLowerCase(),
    ids: ids.join(" "),
    allReferencesExist: ids.every((id) =>
      document.getElementById(id) !== null)
  };
}));
~~~

Đoạn trên giúp tìm tham chiếu `aria-describedby` bị thiếu ID, nhưng **không kiểm tra** văn bản mô tả có đúng nghĩa hay không, có bị lặp/khó hiểu không hoặc quy tắc accessible name/description được trình duyệt áp dụng thế nào. Đây chỉ là bước phụ trong quá trình kiểm thử.

### 19.5. Tắt JavaScript và CSS

Thử:

1. Tắt JavaScript, reload: liên kết, `<details>` và form native vẫn còn khả năng hoạt động cơ bản chứ?
2. Tắt stylesheet: heading, danh sách và thứ tự đọc vẫn rõ chứ?
3. Giả lập mạng chậm: nội dung HTML có xuất hiện trước khi script phụ tải xong chứ?
4. Nếu backend chưa có, ghi nhận rõ đó là giới hạn của **endpoint**, không phải lỗi tự thân của `<button>`.
5. Nếu bổ sung tương tác mới cần JavaScript, có phương án fallback thực tế cho mục tiêu chính không?

## 20. Những lỗi thường gặp khi dùng ARIA thay HTML native

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `div role="button"` cho nút thông thường | Thiếu hành vi bàn phím và disabled native. | Dùng `<button type="button">` hoặc loại phù hợp. |
| Dùng `span role="link"` không có URL | Không có điều hướng gốc/menu ngữ cảnh như liên kết. | Dùng `<a href="…">`. |
| Dùng `<a href="#" role="button">` cho thao tác | Có thể gây hành vi điều hướng không mong muốn. | Dùng `<button>`. |
| Dùng `aria-required="true"` thay `required` | Không có validation native chỉ nhờ ARIA. | Dùng `required` khi điều khiển hỗ trợ. |
| Dùng `aria-checked` thay checkbox gốc | Không có trạng thái/keyboard/form native tự động. | Dùng `<input type="checkbox">`. |
| Dùng `aria-disabled="true"` rồi vẫn chạy click handler | Thông báo vô hiệu hóa nhưng chức năng vẫn kích hoạt. | Dùng `disabled` native hoặc tự xử lý đúng mẫu. |
| Chỉ dùng `aria-label`, giấu mọi nhãn hiển thị | Người dùng nhìn thấy có thể không biết tên trường. | Dùng `<label>` hiển thị khi có thể. |
| Thêm `role="main"` vào `<main>` vô điều kiện | Lặp ngữ nghĩa, khó bảo trì. | Giữ `<main>` native. |
| Gắn `role="menu"` cho nav liên kết thông thường | Áp kỳ vọng keyboard của menu phức tạp không cần thiết. | Dùng `<nav>` và `<a href>`. |
| Dùng `role="heading"` trên div chỉ vì chữ to | Mất cơ hội dùng heading native, phải quản lý aria-level. | Dùng h1–h6 theo cấu trúc. |
| Dùng `role="grid"` cho bảng tĩnh | Áp mô hình lưới tương tác không phù hợp. | Dùng table/th/td/caption. |
| Dùng `role="presentation"` trên bảng dữ liệu thật | Có thể làm mất ngữ nghĩa bảng mà người dùng cần. | Giữ table semantic. |
| Đặt `aria-hidden="true"` trên nút | Điều khiển focus được nhưng bị ẩn khỏi trợ năng. | Chỉ ẩn hình trang trí phù hợp, không ẩn nút. |
| `aria-expanded="true"` nhưng panel `hidden` | Trạng thái công bố mâu thuẫn giao diện. | Đồng bộ ARIA và trạng thái hiển thị. |
| Dùng `tabindex="0"` trên mọi phần tử | Tạo thứ tự Tab rối và nhiều điểm focus không có chức năng. | Chỉ focus phần tử tương tác có mục đích. |
| Đặt nhãn bằng placeholder | Tên trường biến mất khi nhập, trợ năng thiếu ổn định. | Dùng label. |
| Xây dropdown tùy biến chỉ để đổi màu | Tăng chi phí keyboard/focus/ARIA không cần thiết. | Dùng select native và CSS khi đủ. |
| Nội dung chỉ được sinh bởi JS, ARIA đầy đủ trên host trống | Script lỗi thì vẫn không có nội dung. | HTML-first và progressive enhancement. |
| Tin rằng thêm ARIA là đạt WCAG | Có thể còn lỗi keyboard, focus, thông báo và hành vi. | Kiểm tra ngữ nghĩa **và** trải nghiệm thực tế. |

## 21. Bài tập thực hành

### Bài 1: Chọn nút native

Cho:

~~~html
<div id="open-help" role="button" tabindex="0">
  Mở hướng dẫn
</div>
~~~

**Yêu cầu:** Thay bằng một phần tử HTML native đúng mục đích. Giải thích ba hành vi mà native button giúp bạn không phải tự dựng.

### Bài 2: Liên kết hay nút?

Một giao diện có bốn hành động:

1. Mở trang `/courses/html`.
2. Hiện một vùng trợ giúp ngay trên trang.
3. Gửi biểu mẫu đăng ký.
4. Nhảy tới `#examples` trong cùng tài liệu.

**Yêu cầu:** Chọn phần tử `<a>` hay `<button>` và thuộc tính phù hợp cho từng trường hợp.

### Bài 3: Sửa biểu mẫu có ARIA nhưng không có chức năng native

~~~html
<form action="/apply" method="post">
  <input
    id="mail"
    name="email"
    aria-label="Email"
    aria-required="true">

  <div role="button" tabindex="0">Nộp đơn</div>
</form>
~~~

**Yêu cầu:** Sửa để có label hiển thị, trường email có validation cơ bản, nút gửi native. Giải thích tại sao `aria-required` và `role="button"` chưa đủ.

### Bài 4: Checkbox và nhóm radio

**Yêu cầu:** Viết một checkbox **“Đồng ý nhận tin”** và nhóm hai radio **“Hình thức học: trực tuyến/trực tiếp”** bằng HTML native. Dùng `<fieldset>`/`<legend>` và tên trường phù hợp.

### Bài 5: Bảng dữ liệu

Một trang cần hiển thị:

| Chủ đề | Số bài |
| --- | ---: |
| HTML | 12 |
| CSS | 8 |

**Yêu cầu:** Viết bảng HTML có `caption`, hai `th scope="col"` và hai hàng dữ liệu. Không dùng `role="grid"`.

### Bài 6: Bổ sung ARIA đúng chỗ

Cho hai vùng điều hướng:

~~~html
<nav>
  <a href="/">Trang chủ</a>
  <a href="/courses">Khóa học</a>
</nav>

<nav>
  <a href="#intro">Giới thiệu</a>
  <a href="#practice">Bài tập</a>
</nav>
~~~

**Yêu cầu:** Thêm tên truy cập giúp người dùng phân biệt hai vùng, **không thay `<nav>` bằng div**.

### Bài 7: Trạng thái ARIA bị sai

~~~html
<button type="button"
        aria-expanded="true"
        aria-controls="filter-panel">
  Bộ lọc
</button>
<div id="filter-panel" hidden>
  <p>Bộ lọc nâng cao.</p>
</div>
~~~

**Yêu cầu:** Chỉ ra mâu thuẫn. Đưa ra hai hướng sửa: (a) để panel đóng lúc ban đầu và (b) cho nội dung mở sẵn. Phương án nào tốt hơn khi không có JavaScript nhưng bộ lọc là chức năng cần thiết?

### Bài 8: Phát hiện lỗi aria-hidden

~~~html
<div aria-hidden="true">
  <button type="submit">Gửi thông tin</button>
</div>
~~~

**Yêu cầu:** Giải thích nguy cơ với người dùng bàn phím/trình đọc màn hình. Đề xuất cách sửa không làm ẩn nút khỏi trợ năng.

### Bài 9: Kiểm thử không có CSS và JavaScript

Dùng trang hoàn chỉnh ở phần 18:

1. Tắt stylesheet rồi kiểm tra thứ tự heading, nav, nội dung chính, form.
2. Tắt JavaScript rồi kiểm tra liên kết, details và checkbox.
3. Nhập email không hợp lệ rồi thử submit.
4. Mở Accessibility Tree để xem tên input từ label và mô tả từ `aria-describedby`.
5. Ghi rõ những điểm không thể xác minh nếu chưa có backend.

### Bài 10: Thiết kế một vùng mở rộng

Một bài học cần ẩn/hiện phần **“Giải thích thuật ngữ ARIA”**. Không có yêu cầu accordion phức tạp.

**Yêu cầu:** Viết phương án không dùng JavaScript bằng HTML native. Giải thích vì sao chưa cần `div role="button"` và `aria-expanded`.

## 22. Tự đối chiếu bài tập

**Bài 1:**

~~~html
<button type="button" id="open-help">Mở hướng dẫn</button>
~~~

Button native giúp nhận diện vai trò, xử lý focus/keyboard Enter–Space và trạng thái disabled native. Chức năng **hiện hướng dẫn** vẫn cần được thực hiện riêng nếu không dùng một phần tử native khác như details.

**Bài 2:**

~~~html
<a href="/courses/html">Mở khóa HTML</a>
<button type="button">Hiện trợ giúp</button>
<button type="submit">Gửi đăng ký</button>
<a href="#examples">Đến phần ví dụ</a>
~~~

Hai liên kết dùng `href` cho điều hướng. Nút trợ giúp cần xử lý mở nội dung hoặc chọn `<details>` nếu hợp lý. Nút submit cần form owner.

**Bài 3:**

~~~html
<form action="/apply" method="post">
  <label for="mail">Email</label>
  <input
    id="mail"
    name="email"
    type="email"
    autocomplete="email"
    required>
  <button type="submit">Nộp đơn</button>
</form>
~~~

`required` và `type="email"` tham gia native constraint validation; `role="button"` trên div không tự tạo hành vi gửi và kích hoạt bằng bàn phím như nút thật. Server vẫn phải kiểm tra thông tin nhận được.

**Bài 4:**

~~~html
<label>
  <input type="checkbox" name="updates" value="yes">
  Đồng ý nhận tin
</label>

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
~~~

Các điều khiển native tự cung cấp trạng thái và quy tắc gửi khi nằm trong hoặc thuộc một form phù hợp.

**Bài 5:**

~~~html
<table>
  <caption>Số bài học theo chủ đề</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Số bài</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>12</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>8</td>
    </tr>
  </tbody>
</table>
~~~

Hai `th scope="row"` bổ sung quan hệ tiêu đề hàng cho bảng, còn `caption` nêu mục đích bảng.

**Bài 6:**

~~~html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/courses">Khóa học</a>
</nav>

<nav aria-label="Điều hướng trong bài">
  <a href="#intro">Giới thiệu</a>
  <a href="#practice">Bài tập</a>
</nav>
~~~

Hai vùng vẫn dùng `<nav>` native; ARIA chỉ thêm tên khác nhau.

**Bài 7:** `aria-expanded="true"` nói vùng đang mở nhưng `hidden` lại ẩn nó.

- Muốn **đóng ban đầu**: đặt `aria-expanded="false"` và giữ `hidden`, đồng thời thêm logic JS để mở/đóng đúng.
- Muốn **mở ban đầu**: bỏ `hidden` và giữ `aria-expanded="true"`, đồng thời cập nhật nếu có logic đóng.
- Nếu đây là nội dung cần sử dụng khi không có JS và chỉ là vùng mở rộng thông thường, `<details>` là lựa chọn đơn giản; hoặc giữ phần nội dung thiết yếu hiển thị từ HTML ban đầu.

**Bài 8:** `aria-hidden="true"` trên phần tử cha làm nút con biến mất khỏi lớp trợ năng dù nút có thể còn focus được. Cách sửa đơn giản là **bỏ thuộc tính aria-hidden trên vùng chứa điều khiển**; chỉ dùng aria-hidden cho nội dung trang trí phù hợp.

**Bài 9:** HTML phải còn cấu trúc và chức năng gốc khi CSS/JS không tải. Input email có label, `required` và `type="email"` nên có native validation trong môi trường hỗ trợ. Chưa có server ở `/subscribe` thì không thể xác nhận yêu cầu đăng ký đã được lưu. Kiểm tra tên/mô tả trong Accessibility Tree cần thực hiện với trình duyệt cụ thể.

**Bài 10:**

~~~html
<details>
  <summary>Giải thích thuật ngữ ARIA</summary>
  <p>
    ARIA cung cấp những vai trò, trạng thái và thuộc tính
    trợ năng bổ sung khi HTML gốc chưa diễn đạt đủ.
  </p>
</details>
~~~

Không cần tự dựng điều khiển role button hoặc viết JavaScript cho một thao tác mở/thu gọn đơn giản mà HTML đã hỗ trợ.

## 23. Checklist trước khi xuất bản

- [ ] Mỗi phần nội dung/tương tác đã được chọn **đúng phần tử HTML native** khi có lựa chọn phù hợp.
- [ ] Nút dùng `<button>`, liên kết dùng `<a href>`, không giả lập đơn thuần bằng role trên div/span.
- [ ] Nút có `type` tường minh; nút thao tác không vô tình gửi form.
- [ ] Form có `<label>`, tên trường, các thuộc tính native cần thiết và submit button thật.
- [ ] Checkbox/radio/select sử dụng HTML gốc nếu không có nhu cầu widget tùy biến phức tạp.
- [ ] Phần mở/thu gọn đơn giản đã cân nhắc `<details>`/`<summary>` trước khi tự viết script.
- [ ] Cấu trúc trang dùng landmark HTML như nav/main; heading dùng h1–h6, danh sách dùng ul/ol/li.
- [ ] Bảng dữ liệu dùng table/caption/th/td, không dùng grid ARIA chỉ để tạo bố cục.
- [ ] Hình có alt đúng ý nghĩa; hình trang trí có `alt=""` nếu phù hợp.
- [ ] Không lặp role native một cách không cần thiết hoặc đổi role thành vai trò sai chức năng.
- [ ] ARIA được dùng để **bổ sung** tên, mô tả, trạng thái hoặc quan hệ thực sự cần thiết.
- [ ] `aria-describedby`/`aria-labelledby` tham chiếu đúng ID có tồn tại.
- [ ] `aria-expanded`/`aria-pressed`/`aria-selected` chỉ dùng theo mẫu phù hợp và luôn khớp trạng thái thực tế.
- [ ] Không coi `aria-required` hay `aria-disabled` là cách thay thế tự động hành vi native.
- [ ] Không gắn `aria-hidden="true"` lên điều khiển focusable hoặc vùng cha chứa điều khiển đang sử dụng.
- [ ] Tên nút và liên kết rõ hành động, có thể hiểu khi được đọc độc lập.
- [ ] Thứ tự DOM/Tab hợp lý; chỉ báo focus nhìn thấy được; Enter/Space hoạt động theo loại điều khiển.
- [ ] Không dùng role/ARIA làm lý do bỏ kiểm tra dữ liệu và phân quyền ở server.
- [ ] Đã thử khi CSS hoặc JavaScript bị chặn/chậm; nội dung chính và chức năng cơ bản còn dùng được.
- [ ] Đã đối chiếu DOM, Accessibility Tree và thao tác thực tế bằng bàn phím/công nghệ hỗ trợ.
- [ ] Những trường hợp buộc phải dùng widget tùy biến đã có đặc tả hành vi keyboard, focus, trạng thái và kế hoạch kiểm thử riêng.

**Ghi nhớ:** **ARIA bổ sung ngữ nghĩa và trạng thái trợ năng, nhưng không tự tạo hành vi HTML gốc.** Trước khi viết `role="button"`, `role="link"` hoặc hàng loạt thuộc tính `aria-*`, hãy hỏi: **“HTML đã có phần tử đúng mục đích này chưa?”**. Ưu tiên `<button>`, `<a href>`, `<input>`, `<details>`, heading, landmark và bảng native giúp trang dễ hiểu, dễ kiểm thử và bền vững khi tài nguyên tải chậm hoặc gặp lỗi.
