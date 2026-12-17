# Kiểm tra quan hệ tham chiếu `id` và tránh nhãn truy cập trùng hoặc sai

Trong mô-đun **WEB_HTML**, chúng ta học tạo tài liệu đúng ngữ nghĩa và dễ tiếp cận: cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, phương tiện và cách trình duyệt phân tích HTML thành DOM. Một nút có thể hiển thị rõ trên màn hình nhưng lại không có **tên truy cập** (*accessible name*) dễ hiểu; một ô nhập có nhãn nhìn thấy nhưng trình đọc màn hình lại đọc nhầm tên của ô khác. Nguyên nhân thường đến từ quan hệ `id` viết sai, tham chiếu ARIA bị đứt, `id` trùng hoặc cách đặt nhãn dư thừa.

Ở chương **ARIA trong HTML**, bài học này tập trung vào việc **kiểm tra quan hệ tham chiếu `id` và tránh nhãn truy cập trùng hoặc sai**. Chúng ta sẽ phân biệt ba thứ có vẻ giống nhau nhưng có vai trò khác nhau: **nhãn hiển thị**, **tên truy cập**, và **mô tả truy cập**; sau đó kiểm tra các kết nối như `<label for>`, `aria-labelledby`, `aria-describedby`, `aria-errormessage` và `aria-controls`. Mục đích không phải “thêm ARIA càng nhiều càng tốt” mà là tạo **HTML gốc chính xác**, bổ sung ARIA **chỉ khi thực sự cần**.

> Quy tắc cốt lõi: **Mỗi điều khiển cần có tên đúng chức năng, mỗi tham chiếu phải trỏ tới đúng phần tử trong ngữ cảnh DOM phù hợp, và một thông tin không nên bị đọc lặp chỉ vì tác giả gắn nhiều cơ chế đặt tên.**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa `id`, `for`, danh sách ID tham chiếu của ARIA và một liên kết HTML thông thường.
2. Phân biệt **accessible name**, **accessible description**, **nhãn nhìn thấy** và **văn bản nội dung**.
3. Dùng `<label for="...">` hoặc nhãn bao quanh đúng cách cho những điều khiển biểu mẫu có hỗ trợ.
4. Dùng `aria-labelledby` khi tên phải được lấy từ một hoặc nhiều phần tử khác; hiểu thứ tự ID và các nguy cơ tên bị lặp.
5. Dùng `aria-describedby` cho hướng dẫn/lỗi bổ sung mà không vô tình thay tên điều khiển.
6. Nhận diện vấn đề với `aria-label`, `aria-labelledby`, nhãn gốc của HTML và quy tắc ưu tiên tính tên.
7. Kiểm tra tham chiếu `aria-errormessage`, `aria-controls`, `aria-activedescendant` và những IDREF khác trong những mẫu tương tác có trạng thái.
8. Phát hiện `id` trùng, ID bị đổi khi render lại, target không tồn tại, nhầm dấu hoa/thường và tham chiếu vượt ranh giới DOM.
9. Kiểm thử bằng DevTools, bàn phím, công nghệ hỗ trợ và một đoạn JavaScript audit đơn giản.
10. Sửa một biểu mẫu/bảng điều khiển có nhiều lỗi quan hệ ID, kèm bài thực hành và lời giải tự đối chiếu.

## 2. Ba lớp thông tin cần tách biệt

Khi xem một ô nhập, tác giả có thể gặp:

```html
<label for="email">Email liên hệ</label>
<input
  id="email"
  name="email"
  type="email"
  aria-describedby="email-hint">
<p id="email-hint">Chúng tôi gửi phản hồi tới địa chỉ này.</p>
```

Ba lớp ở đây:

| Lớp | Trong ví dụ | Mục đích |
| --- | --- | --- |
| **Nhãn nhìn thấy** | “Email liên hệ” trong `label` | Giúp người nhìn màn hình biết ô này yêu cầu gì; nhấn vào nhãn còn có thể kích hoạt/focus đúng điều khiển. |
| **Tên truy cập** (*accessible name*) | Thường được tính từ `label` | Giúp công nghệ hỗ trợ nhận diện điều khiển, ví dụ “Email liên hệ, ô nhập”. |
| **Mô tả truy cập** (*accessible description*) | Nội dung `#email-hint` qua `aria-describedby` | Cung cấp ngữ cảnh bổ sung, không thay tên của điều khiển. |

Tên trả lời **“Đây là điều khiển gì?”**. Mô tả trả lời **“Tôi cần biết thêm điều gì khi dùng nó?”**. Còn nhãn hiển thị cần hiện diện và dễ hiểu với người nhìn trang.

### 2.1. Không phải mọi chuỗi được đọc đều là tên

Một trình đọc màn hình có thể công bố, theo thứ tự phụ thuộc công cụ: tên, vai trò, trạng thái, giá trị và mô tả. Ví dụ “Email liên hệ, ô nhập bắt buộc, Chúng tôi gửi phản hồi tới địa chỉ này” không có nghĩa **toàn bộ câu đó** là accessible name.

Khi debug, hãy xem **Name** và **Description** riêng trong cây Accessibility của DevTools nếu công cụ hỗ trợ; đừng chỉ nghe một câu đọc dài rồi kết luận mọi thứ đều nằm trong tên.

### 2.2. Tên truy cập không được suy ra từ `name` của form

```html
<!-- Kém: có name để gửi dữ liệu nhưng không có nhãn cho người dùng. -->
<input name="customer_email" type="email">
```

`name="customer_email"` chủ yếu xác định **tên entry khi gửi biểu mẫu**, không phải nhãn trình bày cho người dùng. Thêm `label`:

```html
<label for="customer-email">Email của khách hàng</label>
<input id="customer-email" name="customer_email" type="email">
```

`id` là định danh cục bộ trong cây DOM dùng để tham chiếu; `name` là một khái niệm khác. Hai giá trị có thể giống nhau nhưng **không bắt buộc phải giống**.

## 3. `id` là điểm neo của nhiều quan hệ

`id` là **thuộc tính định danh** của một phần tử. Trong một tài liệu HTML thông thường, giá trị `id` phải **duy nhất** trong cây tài liệu liên quan; tác giả không được lặp ID giữa các phần tử.

```html
<h2 id="settings-title">Cài đặt thông báo</h2>
<p id="settings-help">
  Bạn có thể thay đổi lựa chọn này bất kỳ lúc nào.
</p>
```

Một phần tử khác có thể dùng các giá trị đó để đặt tên hoặc liên kết mô tả:

```html
<section
  aria-labelledby="settings-title"
  aria-describedby="settings-help">
  <!-- Nội dung cài đặt ở đây. -->
</section>
```

`aria-labelledby="settings-title"` **không chứa trực tiếp tên**. Nó chứa một **tham chiếu ID** đến phần tử có `id="settings-title"`. Trình duyệt và công nghệ hỗ trợ dùng mối quan hệ đó để tính tên khi phù hợp.

### 3.1. ID không phải selector CSS

Đúng:

```html
<h2 id="help-heading">Hướng dẫn</h2>
<section aria-labelledby="help-heading">
  <p>Đọc hướng dẫn trước khi tiếp tục.</p>
</section>
```

Sai nếu muốn trỏ đến heading:

```html
<!-- Sai: aria-labelledby nhận ID trần, không phải CSS selector. -->
<section aria-labelledby="#help-heading">
  <h2 id="help-heading">Hướng dẫn</h2>
</section>
```

Với `aria-labelledby` và các thuộc tính IDREF khác, dùng **giá trị ID không có dấu `#`**. Dấu `#` chỉ dùng trong ngữ cảnh khác như CSS selector hoặc URL fragment:

```html
<a href="#help-heading">Đi đến Hướng dẫn</a>
```

### 3.2. ID nhạy với ký tự và phân biệt hoa/thường

```html
<p id="password-Hint">Mật khẩu dài ít nhất 12 ký tự.</p>

<!-- Sai: ID được viết khác chữ hoa/thường. -->
<input aria-describedby="password-hint">
```

Hãy dùng đúng `aria-describedby="password-Hint"` hoặc đổi ID và tham chiếu cho nhất quán. Không nên phụ thuộc việc một công cụ tự sửa hoặc bỏ qua lỗi tham chiếu.

### 3.3. Đặt ID đơn giản, ổn định

Một số quy tắc có ích khi đặt tên:

- Dùng ID dễ đọc như `order-help`, `email-error`, `dialog-title`.
- Tránh khoảng trắng bên trong ID; giá trị `id` trong HTML không được chứa ký tự khoảng trắng ASCII.
- Đảm bảo duy nhất trong cây tài liệu liên quan.
- Giữ ổn định sau các lần cập nhật DOM, trừ khi ứng dụng cũng cập nhật **mọi tham chiếu**.
- Nếu tái sử dụng component, tạo ID duy nhất cho từng **instance**, không dùng nguyên một ID hard-code cho tất cả.

Trong ứng dụng lớn, ID có thể được sinh tự động, nhưng **giá trị được sinh vẫn cần khớp với nơi tham chiếu** và không trùng nhau.

## 4. `<label for>`: ưu tiên ngữ nghĩa HTML gốc cho form

Đối với các điều khiển có hỗ trợ nhãn HTML, `label` là cách thông thường và trực tiếp nhất để đặt tên.

```html
<label for="full-name">Họ và tên</label>
<input
  id="full-name"
  name="full_name"
  type="text"
  autocomplete="name"
  required>
```

`for="full-name"` tham chiếu tới **`id` của điều khiển**, không phải `name`. Quan hệ này giúp:

- Công nghệ hỗ trợ tính tên từ văn bản của `label`.
- Người dùng nhấn vào nhãn để kích hoạt/focus điều khiển trong ngữ cảnh hỗ trợ.
- Người dùng xem giao diện biết chính xác tên của ô nhập.
- Biểu mẫu vẫn dễ dùng khi CSS hoặc JavaScript không tải.

### 4.1. Lỗi: `for` trỏ tới `name` nhưng không có ID tương ứng

```html
<!-- Sai: input không có id="email". -->
<label for="email">Email</label>
<input name="email" type="email">
```

Sửa:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email">
```

`for` chỉ liên kết đúng khi target là một điều khiển **labelable** tương ứng. Nó không đơn giản là liên kết đến bất kỳ phần tử nào có cùng ID.

### 4.2. Nhãn bao quanh điều khiển

Với một số mẫu ngắn, có thể đặt điều khiển bên trong `label`:

```html
<label>
  <input type="checkbox" name="newsletter" value="yes">
  Nhận bản tin về HTML
</label>
```

Đây là **implicit label association**: không cần `for` để gắn nhãn vì input đã nằm trong `label`. Nếu dùng `for`, đảm bảo nó trỏ đúng tới điều khiển đã bọc.

Với biểu mẫu phức tạp, cách dùng `id`/`for` rõ ràng thường dễ kiểm tra hơn và thuận tiện để nối hướng dẫn/lỗi bằng ARIA.

### 4.3. `label` không thay được `legend` cho nhóm

Một câu hỏi gồm nhiều radio cần **tên nhóm**:

```html
<fieldset>
  <legend>Hình thức học</legend>

  <label>
    <input type="radio" name="study_mode" value="online">
    Trực tuyến
  </label>

  <label>
    <input type="radio" name="study_mode" value="in-person">
    Trực tiếp
  </label>
</fieldset>
```

`legend` đặt tên cho **fieldset**, còn từng `label` đặt tên cho **radio cụ thể**. Đừng đặt cùng một chuỗi “Hình thức học” lên mỗi radio bằng `aria-label`, khiến người dùng không biết hai lựa chọn khác nhau.

### 4.4. Có thể có nhiều `label` cho một control, nhưng cần cân nhắc

HTML cho phép một điều khiển có nhiều nhãn liên kết hợp lệ. Khi tính tên truy cập, nội dung các nhãn có thể được kết hợp, dẫn đến câu dài hoặc lặp:

```html
<!-- Dễ gây tên dài hoặc không đúng ý. -->
<label for="phone">Số điện thoại</label>
<label for="phone">Liên hệ khẩn cấp</label>
<input id="phone" name="phone" type="tel">
```

Nếu “Liên hệ khẩn cấp” là một **hướng dẫn**, hãy đặt bằng `p` và liên kết bằng `aria-describedby` thay vì biến nó thành một nhãn thứ hai:

```html
<label for="phone">Số điện thoại</label>
<input
  id="phone"
  name="phone"
  type="tel"
  aria-describedby="phone-help">
<p id="phone-help">
  Chỉ sử dụng số này cho liên hệ khẩn cấp.
</p>
```

## 5. `aria-label`, `aria-labelledby` và thứ tự ưu tiên tên

ARIA có thể bổ sung hoặc điều chỉnh tên truy cập của phần tử có vai trò hỗ trợ đặt tên. Hai thuộc tính dễ nhầm nhất:

| Thuộc tính | Đầu vào | Ví dụ |
| --- | --- | --- |
| `aria-label` | **Chuỗi văn bản trực tiếp**. | `aria-label="Đóng hộp thoại"` |
| `aria-labelledby` | **Danh sách ID** tham chiếu phần tử khác. | `aria-labelledby="dialog-title"` |

Ví dụ với dialog:

```html
<dialog id="help-dialog" aria-labelledby="help-dialog-title">
  <h2 id="help-dialog-title">Hướng dẫn sử dụng</h2>
  <p>Thông tin trợ giúp...</p>
  <form method="dialog">
    <button>Đóng</button>
  </form>
</dialog>
```

`aria-labelledby` lấy tên từ heading **đã xuất hiện trong nội dung trang**, giúp tên truy cập và tiêu đề nhìn thấy nhất quán.

### 5.1. Khái quát thứ tự ưu tiên trong nhiều trường hợp

Trong các mẫu HTML/ARIA thông thường có vai trò cho phép đặt tên, trình tính accessible name thường ưu tiên:

1. **`aria-labelledby` hợp lệ**, có tham chiếu tạo được tên.
2. **`aria-label`**, nếu áp dụng và có văn bản.
3. **Cơ chế đặt tên gốc của HTML**, như `label` trên input, `alt` trên ảnh, hoặc một số tên từ nội dung phần tử.
4. Những nguồn dự phòng tùy loại phần tử, vai trò và thuật toán.

Đây là **mô hình thực hành**, không thay cho toàn bộ thuật toán *Accessible Name and Description Computation*. Thứ tự và nguồn tên phụ thuộc **vai trò, phần tử, ngữ cảnh và tính hợp lệ của nguồn tham chiếu**. Nếu `aria-labelledby` bị đứt hoặc rỗng, kết quả fallback có thể khác nhau; hãy quan sát Name thực tế thay vì giả định “ARIA luôn thắng trong mọi trường hợp”.

### 5.2. Vì sao không nên gắn cả ba chỉ để “chắc chắn”?

```html
<label for="login-email">Email đăng nhập</label>
<input
  id="login-email"
  name="email"
  type="email"
  aria-label="Địa chỉ thư điện tử"
  aria-labelledby="different-title">
<h2 id="different-title">Thông tin hồ sơ</h2>
```

Mẫu này có **ba nguồn đặt tên không thống nhất**. Một công nghệ hỗ trợ có thể công bố tên “Thông tin hồ sơ” thay vì “Email đăng nhập”. Người dùng nhìn thấy “Email đăng nhập” nhưng người dùng trình đọc màn hình lại nghe tên khác, gây khó khăn khi điều hướng và nhập.

Sửa tốt nhất trong form này: **giữ `label` gốc và bỏ hai thuộc tính ARIA không cần thiết**.

```html
<label for="login-email">Email đăng nhập</label>
<input
  id="login-email"
  name="email"
  type="email">
```

Đừng hiểu có thêm `aria-label` thì trình đọc màn hình sẽ luôn đọc thêm một nhãn phụ. Nó có thể **thay thế** nguồn tên khác; nếu muốn **hướng dẫn bổ sung**, dùng `aria-describedby`.

### 5.3. `aria-label` hữu ích khi nào?

Một nút chỉ có biểu tượng có thể cần tên truy cập:

```html
<button type="button" aria-label="Đóng bảng thông báo">
  <svg
    viewBox="0 0 24 24"
    width="24"
    height="24"
    aria-hidden="true"
    focusable="false">
    <path
      d="M4 4 L20 20 M20 4 L4 20"
      stroke="currentColor"
      stroke-width="2"/>
  </svg>
</button>
```

Tên “Đóng bảng thông báo” mô tả **chức năng**, không phải hình dạng của icon (“Hai đường chéo”). Nhưng đây chỉ là mẫu về **tên truy cập**; nút phải có hành vi đóng bảng thật và có focus/điều hướng phù hợp. Nếu có thể, nút hiển thị **chữ rõ nghĩa** sẽ hữu ích hơn cho nhiều người.

### 5.4. Tên truy cập phải phù hợp nhãn nhìn thấy

Nếu nút hiển thị “Lưu”, đừng thay tên của nó bằng `aria-label="Đồng bộ bản ghi và phát sự kiện lưu"` rồi không chứa từ **Lưu**. Đối với thành phần có nhãn chữ nhìn thấy, **WCAG 2.2 — 2.5.3 Label in Name (mức A)** yêu cầu tên truy cập chứa văn bản nhãn nhìn thấy, theo điều kiện của tiêu chí. Điều này giúp người dùng **điều khiển bằng giọng nói** gọi tên đúng nút họ nhìn thấy.

```html
<!-- Kém: tên truy cập không chứa chữ Lưu nhìn thấy. -->
<button aria-label="Cập nhật bản ghi">Lưu</button>

<!-- Tốt: tên truy cập khớp chữ nhìn thấy. -->
<button type="submit">Lưu</button>
```

Nếu cần thêm ngữ cảnh, cân nhắc:

```html
<button type="submit" aria-label="Lưu thay đổi hồ sơ">
  Lưu
</button>
```

Tên “Lưu thay đổi hồ sơ” **vẫn chứa “Lưu”**, nhưng trong đa số biểu mẫu đơn giản chữ “Lưu” và ngữ cảnh trang đã đủ. Không dùng ARIA chỉ vì có thể.

## 6. `aria-labelledby` với một hoặc nhiều ID

`aria-labelledby` nhận một **danh sách các ID**, được phân tách bằng khoảng trắng. Trình duyệt tính tên từ nội dung các phần tử được tham chiếu theo **thứ tự xuất hiện của ID trong thuộc tính**, không nhất thiết theo thứ tự chúng nằm trên trang.

Ví dụ một nhóm tìm kiếm:

```html
<h2 id="search-title">Tìm khóa học</h2>
<span id="search-filter-label">theo chủ đề</span>

<div role="search" aria-labelledby="search-title search-filter-label">
  <form action="/tim-kiem" method="get">
    <label for="topic-search">Từ khóa</label>
    <input id="topic-search" name="q" type="search">
    <button type="submit">Tìm kiếm</button>
  </form>
</div>
```

Tên truy cập của vùng `role="search"` có thể được tính là **“Tìm khóa học theo chủ đề”**. Đây là **tên vùng tìm kiếm**, không phải tên của ô input. Ô nhập tiếp tục có tên “Từ khóa” từ `label`.

### 6.1. Danh sách ID phải cách nhau bằng khoảng trắng

```html
<h2 id="section-title">Tùy chọn giao hàng</h2>
<p id="section-context">cho đơn hàng hiện tại</p>

<!-- Đúng: hai ID tách bằng dấu cách. -->
<section aria-labelledby="section-title section-context">
  <p>Các tùy chọn...</p>
</section>
```

Phản ví dụ:

```html
<!-- Sai: dấu phẩy không phải dấu tách danh sách IDREF. -->
<section aria-labelledby="section-title,section-context">
  <p>Các tùy chọn...</p>
</section>
```

Phản ví dụ trên yêu cầu tìm một ID nguyên chuỗi chứa dấu phẩy; gần như chắc chắn **không có phần tử tương ứng**. Đừng dùng dấu phẩy, dấu `#`, selector `.class` hoặc tên biến JavaScript trong chuỗi IDREF.

### 6.2. Thứ tự ID ảnh hưởng tên được tính

```html
<span id="action-name">Xóa</span>
<span id="record-name">bản nháp số 3</span>

<button
  type="button"
  aria-labelledby="action-name record-name">
  <svg aria-hidden="true" viewBox="0 0 10 10">
    <path d="M2 2 L8 8" stroke="currentColor"/>
  </svg>
</button>
```

Ý nghĩa tên dự kiến: **“Xóa bản nháp số 3”**. Nếu đổi thành `aria-labelledby="record-name action-name"`, tên có thể thành **“bản nháp số 3 Xóa”**, kém tự nhiên hơn. Mỗi ID phải thực sự tồn tại và cung cấp nội dung phù hợp.

**Đừng dùng mẫu này để che một hành động quan trọng khỏi giao diện thị giác**. Một nút chỉ có icon thường khó nhận biết với nhiều người; hiển thị chữ “Xóa bản nháp số 3” khi có thể là giải pháp tốt hơn.

### 6.3. Không cần tham chiếu lại mọi chữ đã nằm trong nút

```html
<button type="button" aria-labelledby="save-button-label">
  <span id="save-button-label">Lưu</span>
</button>
```

Mẫu này có thể tạo tên đúng, nhưng `button` vốn có thể nhận tên từ văn bản **“Lưu”** của chính nó. Không cần `aria-labelledby` nếu bạn không có lý do rõ:

```html
<button type="button">Lưu</button>
```

Nguyên tắc **ARIA ít nhất cần thiết** giảm nguy cơ phát sinh tham chiếu đứt khi giao diện thay đổi.

### 6.4. Cùng một ID xuất hiện lặp lại trong `aria-labelledby`

```html
<span id="download-name">Tải báo cáo</span>

<!-- Kém: ID bị nhắc lại vô cớ. -->
<button aria-labelledby="download-name download-name">
  <svg aria-hidden="true" viewBox="0 0 10 10"></svg>
</button>
```

Đây là lỗi thiết kế cần tránh, ngay cả khi thuật toán tính tên có quy tắc hạn chế duyệt lặp. Kết quả và cách công bố không nên dựa vào việc trình duyệt **tự sửa tham chiếu trùng**. Hãy dùng một ID duy nhất `aria-labelledby="download-name"` hoặc đưa chữ vào nút.

### 6.5. Dùng tham chiếu tới nội dung ẩn có được không?

Trong thuật toán accessible name, văn bản **được tham chiếu trực tiếp** có thể được đưa vào phép tính tên **ngay cả khi phần tử nguồn đang ẩn**, theo các quy tắc cụ thể về hidden/not rendered và quá trình duyệt. Điều này **không giống** việc mọi phần tử ẩn đều được đọc trong luồng tài liệu thông thường.

```html
<span id="icon-action-label" hidden>Đóng bảng trợ giúp</span>

<button
  type="button"
  aria-labelledby="icon-action-label">
  <svg aria-hidden="true" viewBox="0 0 24 24"></svg>
</button>
```

Ví dụ có thể tạo tên từ span ẩn được tham chiếu. Tuy nhiên:

- Người dùng nhìn màn hình **không thấy một nhãn chữ**; nếu cần nhãn nhìn thấy, đừng ẩn nó.
- Các quy tắc duyệt nội dung ẩn và mức hỗ trợ có những chi tiết tinh vi; hãy kiểm thử tên thực tế.
- Nếu chỉ cần một tên ngắn không có chữ hiển thị, `aria-label="Đóng bảng trợ giúp"` trên nút có thể đơn giản hơn.
- Với trường nhập biểu mẫu, **nhãn nhìn thấy** là giải pháp thân thiện hơn chỉ dùng một chuỗi ẩn.

Không dùng hiện tượng này để giấu những hướng dẫn hoặc lỗi mà người dùng cần nhìn thấy.

## 7. `aria-describedby`: bổ sung mô tả mà không thay tên

Khi nhãn đã rõ nhưng người dùng cần hướng dẫn, dùng `aria-describedby` để nối một hoặc nhiều đoạn mô tả.

```html
<label for="password">Mật khẩu mới</label>
<input
  id="password"
  name="password"
  type="password"
  autocomplete="new-password"
  aria-describedby="password-rules password-privacy"
  required>

<p id="password-rules">
  Sử dụng một mật khẩu mạnh theo hướng dẫn của dịch vụ.
</p>
<p id="password-privacy">
  Bạn có thể dùng trình quản lý mật khẩu và dán nội dung.
</p>
```

Tên của input thường là **“Mật khẩu mới”**. Mô tả có thể được tính từ hai đoạn theo thứ tự ID: hướng dẫn rồi thông tin về trình quản lý mật khẩu.

### 7.1. Phân biệt tình huống nên dùng hai thuộc tính

| Câu muốn truyền đạt | Thuộc về đâu? |
| --- | --- |
| “Mật khẩu mới” | **Tên/nhãn** của input: `label`. |
| “Tối thiểu 12 ký tự” | **Mô tả/ràng buộc**: `aria-describedby` tới đoạn hướng dẫn, đồng thời backend kiểm tra. |
| “Mật khẩu này không hợp lệ” | **Thông báo lỗi** khi lỗi xảy ra, nối với điều khiển. |
| “Đăng nhập” | **Tên hành động** của nút, nên là chữ bên trong `button`. |
| “Chọn một trong ba hình thức học” | **Ngữ cảnh nhóm**: thường dùng `fieldset`/`legend`. |

### 7.2. Đừng lặp tên vào phần mô tả

```html
<label for="email">Email</label>
<input
  id="email"
  aria-labelledby="email-title"
  aria-describedby="email-title">
<span id="email-title">Email</span>
```

Mẫu này có thể khiến công nghệ hỗ trợ công bố tên và mô tả cùng một chữ “Email”; đồng thời `label` đã có sẵn, làm cấu trúc phức tạp vô ích. Sửa:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email">
```

Chỉ thêm mô tả khi thực sự có một **hướng dẫn hoặc ngữ cảnh bổ sung** cần nói.

### 7.3. Không đưa cả trang dài vào mô tả của một input

`aria-describedby` có thể tham chiếu tới văn bản dài, nhưng khi người dùng focus một ô nhập, việc phải nghe **nhiều đoạn không liên quan** gây quá tải. Tách hướng dẫn thành:

1. Mô tả ngắn gần điều khiển, được nối bằng `aria-describedby`.
2. Một link tới hướng dẫn đầy đủ nếu cần.
3. Quy tắc validation do HTML hoặc backend kiểm tra.

Đừng nhét toàn bộ chính sách bảo mật hoặc hướng dẫn dài nhiều trang vào tên/mô tả của một trường.

### 7.4. Nội dung mô tả phải tồn tại đúng thời điểm dùng

```html
<!-- Sai: không có phần tử id="delivery-hint" trong DOM được dùng. -->
<label for="delivery-date">Ngày giao</label>
<input
  id="delivery-date"
  type="date"
  aria-describedby="delivery-hint">
```

Nếu target không tồn tại, mô tả không có nguồn hợp lệ. Thêm đoạn thật:

```html
<p id="delivery-hint">
  Chọn ngày dự kiến nhận hàng trong khoảng được thông báo.
</p>
```

Không giả định trình duyệt sẽ tự tìm một phần tử **có class** `delivery-hint` nếu không có ID trùng giá trị tham chiếu.

## 8. Thông báo lỗi: `aria-invalid`, `aria-describedby` và `aria-errormessage`

Khi biểu mẫu có lỗi, người dùng cần biết **điều khiển nào lỗi** và **sửa như thế nào**. Các thuộc tính liên quan có vai trò khác nhau:

| Thuộc tính | Vai trò |
| --- | --- |
| `required`, `type`, `pattern`, `min`, `max`, … | Ràng buộc HTML gốc khi được áp dụng. |
| `aria-invalid="true"` | Trạng thái cho biết ứng dụng đã xác định giá trị không hợp lệ. |
| `aria-describedby="help-id error-id"` | Mô tả/hướng dẫn, có thể bao gồm thông báo lỗi hiển thị. |
| `aria-errormessage="error-id"` | Liên kết tới **thông báo lỗi** cụ thể khi điều khiển không hợp lệ. |

### 8.1. Ví dụ lỗi được render từ máy chủ

```html
<form action="/dang-ky" method="post">
  <label for="email">Email đăng ký</label>
  <input
    id="email"
    name="email"
    type="email"
    required
    aria-invalid="true"
    aria-describedby="email-help email-error">

  <p id="email-help">
    Sử dụng địa chỉ có thể nhận thư xác nhận.
  </p>
  <p id="email-error">
    Email này không thể dùng để đăng ký.
    Hãy kiểm tra địa chỉ hoặc chọn địa chỉ khác.
  </p>

  <button type="submit">Thử đăng ký lại</button>
</form>
```

Điểm quan trọng:

1. `label` đặt tên cho input.
2. `email-help` là hướng dẫn độc lập với lỗi.
3. `email-error` là thông báo bằng chữ **hiển thị ngay tại trường**.
4. `aria-invalid="true"` phản ánh trạng thái **đã lỗi**, không phải một validator tự động.
5. `aria-describedby` nối hướng dẫn và lỗi vào mô tả.
6. Server phải kiểm tra dữ liệu thật; `aria-invalid` chỉ công bố trạng thái, không từ chối request.

Ví dụ này là **trạng thái trang khi server đã trả lỗi**, không phải form mới mở mặc định. Khi chưa có lỗi, không đặt `aria-invalid="true"` và không hiển thị thông báo lỗi cũ.

### 8.2. Khi dùng `aria-errormessage`

Một mẫu khác:

```html
<label for="account-code">Mã tài khoản</label>
<input
  id="account-code"
  name="account_code"
  aria-invalid="true"
  aria-describedby="account-code-help"
  aria-errormessage="account-code-error">

<p id="account-code-help">
  Mã được hiển thị trong hồ sơ tài khoản.
</p>
<p id="account-code-error">
  Không tìm thấy mã tài khoản. Hãy kiểm tra lại.
</p>
```

Theo mô hình ARIA, `aria-errormessage` tham chiếu tới **thông báo liên quan đến lỗi** khi trạng thái không hợp lệ được thể hiện. Nội dung thông báo nên **hiển thị khi có lỗi** và không tiếp tục được coi là lỗi hiện tại khi dữ liệu đã đúng.

**Khả năng hỗ trợ có thể khác nhau** giữa trình duyệt/công nghệ hỗ trợ, nên nhiều giao diện dùng `aria-describedby` nối tới lỗi hiển thị như một giải pháp tương thích. Không gắn **cùng một lỗi** vào cả `aria-describedby` và `aria-errormessage` một cách máy móc vì một số công cụ có thể đọc lặp. Chọn chiến lược có kiểm thử.

### 8.3. Khi lỗi biến mất, phải cập nhật trạng thái và tham chiếu

Sai:

```html
<!-- Người dùng đã sửa đúng nhưng vẫn bị đánh dấu lỗi. -->
<input
  id="postal-code"
  aria-invalid="true"
  aria-errormessage="postal-code-error">
<p id="postal-code-error">Mã bưu chính không hợp lệ.</p>
```

Khi ứng dụng xác định trường đã hợp lệ:

- Cập nhật hoặc bỏ `aria-invalid="true"`.
- Ẩn/xóa thông báo lỗi khi không còn áp dụng.
- Không giữ `aria-describedby` trỏ tới một thông báo **lỗi cũ** rồi khiến người dùng tiếp tục nghe nó.
- Nếu dùng `setCustomValidity()`, gọi `setCustomValidity("")` khi cần xóa custom error; ARIA không tự làm việc này.

### 8.4. Trạng thái lỗi động cần được công bố phù hợp

Nếu lỗi xuất hiện mà focus vẫn đứng trên nút gửi, trình đọc màn hình có thể không tự đọc tất cả thông điệp mới. Một vùng **tóm tắt lỗi** bằng chữ, có thể được cập nhật qua `role="alert"` hoặc quản lý focus có chủ đích, sẽ hữu ích tùy luồng. Tránh chuyển focus bất ngờ sau mỗi ký tự nhập.

Không xem `aria-live` hoặc `role="alert"` là giải pháp “thêm một dòng là xong”; phải xem nơi lỗi xuất hiện, thời điểm cập nhật và việc người dùng có thể đi tới đúng điều khiển để sửa hay không.

## 9. `aria-controls` và `aria-expanded`: quan hệ không tự tạo hành vi

Một nút mở bảng tùy chọn có thể nối tới ID của vùng được điều khiển:

```html
<button
  id="filters-toggle"
  type="button"
  aria-controls="filters-panel"
  aria-expanded="false">
  Hiện bộ lọc
</button>

<div id="filters-panel" hidden>
  <label for="category">Danh mục</label>
  <select id="category" name="category">
    <option value="all">Tất cả</option>
    <option value="html">HTML</option>
  </select>
</div>
```

`aria-controls="filters-panel"` là **tham chiếu ID**: nút liên quan đến vùng `#filters-panel`. `aria-expanded="false"` công bố trạng thái đang đóng. Nhưng **không một thuộc tính ARIA nào tự làm nút mở vùng**.

### 9.1. Tăng cường bằng JavaScript phải giữ các trạng thái khớp nhau

```js
const toggle = document.querySelector("#filters-toggle");
const panel = document.querySelector("#filters-panel");

toggle.addEventListener("click", () => {
  const willOpen = panel.hidden;

  panel.hidden = !willOpen;
  toggle.setAttribute("aria-expanded", String(willOpen));
  toggle.textContent = willOpen
    ? "Ẩn bộ lọc"
    : "Hiện bộ lọc";
});
```

Sau mỗi thao tác:

| Trạng thái | `panel.hidden` | `aria-expanded` | Chữ nút |
| --- | --- | --- | --- |
| Đóng | `true` | `false` | Hiện bộ lọc |
| Mở | `false` | `true` | Ẩn bộ lọc |

Nếu script thay `hidden` nhưng quên `aria-expanded`, người dùng trình đọc màn hình có thể nhận thông tin trạng thái sai. Nếu `aria-controls` trỏ tới `filters-panle` (gõ nhầm), quan hệ điều khiển bị đứt dù code tự dùng đúng `#filters-panel`.

### 9.2. Progressive enhancement: đừng để bảng thiết yếu không mở được

Mẫu trên **cần JavaScript** để hoạt động. Nếu bộ lọc là tác vụ thiết yếu và script lỗi, người dùng có thể không bao giờ nhìn thấy `#filters-panel`.

Một hướng tốt hơn nếu chỉ cần mở/đóng nội dung đơn giản:

```html
<details>
  <summary>Bộ lọc tìm kiếm</summary>

  <form action="/tim-kiem" method="get">
    <label for="category-filter">Danh mục</label>
    <select id="category-filter" name="category">
      <option value="all">Tất cả</option>
      <option value="html">HTML</option>
    </select>
    <button type="submit">Áp dụng bộ lọc</button>
  </form>
</details>
```

`details`/`summary` có hành vi mở/đóng gốc. Thông thường **không cần** tự đặt `aria-controls`, `aria-expanded` hoặc viết handler `click` chỉ để tạo disclosure cơ bản.

### 9.3. Khi nào `aria-controls` là đủ và khi nào chưa?

`aria-controls` chỉ **mô tả mối quan hệ**. Với accordion, menu, tab hoặc combobox tự xây, có thể còn cần:

- Vai trò và cấu trúc đúng với mẫu widget.
- Trạng thái `aria-expanded`, `aria-selected` hoặc thuộc tính tương ứng, khi mẫu yêu cầu.
- Điều khiển bàn phím và thứ tự focus.
- Mở/đóng nội dung thực sự.
- Đồng bộ ID sau mọi lần render lại.

Không lấy việc `aria-controls` được khai báo làm bằng chứng widget đã dễ tiếp cận.

## 10. `aria-activedescendant` và các IDREF nâng cao

Trong các widget phức tạp như combobox hoặc listbox có **quản lý focus theo dạng một phần tử giữ DOM focus**, `aria-activedescendant` có thể tham chiếu tới **mục đang hoạt động về mặt trợ năng**.

Ví dụ chỉ để minh họa quan hệ:

```html
<div
  id="language-list"
  role="listbox"
  tabindex="0"
  aria-label="Ngôn ngữ bài học"
  aria-activedescendant="language-vi">

  <div id="language-vi" role="option" aria-selected="true">
    Tiếng Việt
  </div>
  <div id="language-en" role="option" aria-selected="false">
    Tiếng Anh
  </div>
</div>
```

Ở đây `aria-activedescendant="language-vi"` tham chiếu tới lựa chọn Tiếng Việt. Nhưng đây mới là **mẫu markup giải thích IDREF**, chưa phải listbox hoàn chỉnh. Nếu triển khai sản phẩm, còn phải xử lý điều hướng bằng phím mũi tên, đồng bộ lựa chọn/trạng thái, hành vi Home/End nếu áp dụng và các điều kiện về quan hệ owner/controlled element của mẫu ARIA.

Nếu chỉ cần chọn một trong hai ngôn ngữ trong form, **`<select>` gốc** thường đơn giản và đáng tin cậy hơn:

```html
<label for="language">Ngôn ngữ bài học</label>
<select id="language" name="language">
  <option value="vi">Tiếng Việt</option>
  <option value="en">Tiếng Anh</option>
</select>
```

### 10.1. Những thuộc tính tham chiếu ID khác cần kiểm tra

| Quan hệ/thuộc tính | Mục đích phổ biến | Dạng giá trị |
| --- | --- | --- |
| `for` trên `label` | Nối nhãn tới điều khiển gốc. | Một ID, không có `#`. |
| `aria-labelledby` | Tính tên từ phần tử được tham chiếu. | Một hoặc nhiều ID cách nhau bằng khoảng trắng. |
| `aria-describedby` | Tính mô tả từ phần tử được tham chiếu. | Một hoặc nhiều ID cách nhau bằng khoảng trắng. |
| `aria-errormessage` | Tham chiếu tới thông báo lỗi. | ID của phần tử thông báo lỗi. |
| `aria-controls` | Chỉ ra phần tử/vùng được điều khiển. | Một hoặc nhiều ID theo định nghĩa thuộc tính. |
| `aria-activedescendant` | Chỉ ra phần tử đang hoạt động trong widget theo mẫu tương ứng. | Một ID; phải thỏa quan hệ/điều kiện vai trò. |
| `aria-details` | Chỉ tới nội dung chi tiết bổ sung mang cấu trúc. | Một ID. |
| `aria-owns` | Biểu thị quan hệ sở hữu logic khi thực sự cần. | Danh sách ID; dùng sai có thể phá thứ tự đọc. |
| `aria-flowto` | Gợi ý trật tự đọc/luồng thay thế trong một số ngữ cảnh. | Danh sách ID; hỗ trợ có thể khác nhau. |
| `headers` trên ô bảng | Nối ô dữ liệu tới các ô tiêu đề phức tạp. | Danh sách ID của các header cell phù hợp. |
| `list` trên input | Nối trường nhập với `datalist` tương ứng. | Một ID. |

Không phải **mọi** thuộc tính trong bảng là “đặt nhãn”. Một `aria-controls` đúng ID **không thay accessible name**; một `aria-describedby` đúng ID **không đảm bảo tên**; một `aria-activedescendant` đúng ID **không tự cài điều hướng bàn phím**.

### 10.2. `aria-owns` và `aria-flowto` không phải công cụ sửa cấu trúc tồi

Các quan hệ này có thể làm thay đổi cách công nghệ hỗ trợ hiểu quan hệ hoặc trật tự nội dung. Đừng thêm để “vá” một DOM không hợp lý nếu có thể viết cấu trúc HTML đúng ngay từ đầu. Hãy ưu tiên **DOM theo thứ tự đọc tự nhiên**, sau đó mới chọn ARIA nâng cao khi bài toán thật sự đòi hỏi và đã kiểm thử.

## 11. Các lỗi `id` thường gặp và dấu hiệu khi sử dụng thật

Một quan hệ IDREF không hợp lệ có thể không gây lỗi JavaScript hay làm giao diện biến mất; **trang vẫn trông bình thường**, khiến tác giả tưởng mọi thứ đã đúng.

### 11.1. Trùng ID giữa nhiều điều khiển

```html
<!-- Sai: hai input có cùng id="email". -->
<label for="email">Email người gửi</label>
<input id="email" name="sender_email">

<label for="email">Email người nhận</label>
<input id="email" name="recipient_email">
```

Khi có nhiều phần tử trùng ID, trình duyệt và công nghệ hỗ trợ có thể nối nhãn, tìm phần tử hoặc tính quan hệ theo cách không như mong muốn. `document.getElementById("email")` chỉ trả **một** phần tử phù hợp, khiến script thao tác sai trường.

Sửa:

```html
<label for="sender-email">Email người gửi</label>
<input
  id="sender-email"
  name="sender_email"
  type="email">

<label for="recipient-email">Email người nhận</label>
<input
  id="recipient-email"
  name="recipient_email"
  type="email">
```

**Không chỉ đổi `id` mà quên sửa `for`**. ID là một cặp quan hệ; sửa cả nơi định nghĩa và nơi tham chiếu.

### 11.2. Tham chiếu tới phần tử không tồn tại

```html
<button
  type="button"
  aria-labelledby="close-label">
  ×
</button>
<!-- Trang không có phần tử id="close-label". -->
```

Trong một số tình huống, nút có thể còn nhận tên từ chữ `×` hoặc nguồn dự phòng; nhưng đó **không phải** tên “Đóng” có ý nghĩa. Không nên dựa vào fallback không rõ. Tốt hơn:

```html
<button type="button" aria-label="Đóng bảng thông báo">
  <span aria-hidden="true">×</span>
</button>
```

Nút này vẫn cần được lập trình **đóng bảng thông báo thực sự**. ARIA chỉ cung cấp thông tin trợ năng, không tự tạo hành động.

### 11.3. Tham chiếu nhầm phần tử vẫn tồn tại

Lỗi nguy hiểm hơn ID không tồn tại là **ID có tồn tại nhưng sai ý**:

```html
<h2 id="billing-title">Thanh toán</h2>
<h2 id="shipping-title">Giao hàng</h2>

<!-- Sai: vùng giao hàng lấy tên từ heading Thanh toán. -->
<section aria-labelledby="billing-title">
  <p>Chọn địa chỉ nhận hàng.</p>
</section>
```

Một công cụ kiểm tra “tham chiếu có tồn tại” có thể báo **PASS** vì `billing-title` tồn tại. Nhưng tên vùng vẫn sai. Sửa thành `aria-labelledby="shipping-title"` nếu đây thật sự là vùng Giao hàng, và đặt heading phù hợp bên trong hoặc gần vùng.

Đây là lý do **audit tự động không đủ**: cần kiểm tra **ý nghĩa** của nhãn.

### 11.4. Sửa ID bằng CSS/JS nhưng không cập nhật tham chiếu

```js
// Phản ví dụ: đổi id nhưng không sửa aria-describedby.
document.querySelector("#email-help").id = "contact-help";
```

Nếu input vẫn giữ `aria-describedby="email-help"`, mô tả có thể bị đứt. Trong ứng dụng render lại theo trạng thái, ID ổn định giúp tránh lỗi; nếu buộc thay ID, phải cập nhật **tất cả** `for`, `aria-*` và những tham chiếu khác liên quan.

### 11.5. Một phần tử target bị xóa khỏi DOM

```html
<input id="order-number" aria-describedby="order-number-help">
<p id="order-number-help">Số đơn nằm trong email xác nhận.</p>
```

Nếu script xóa `#order-number-help` nhưng vẫn giữ `aria-describedby`, input **không còn mô tả từ đoạn đó**. Nếu mô tả vẫn cần, đừng xóa nó; nếu không còn cần, gỡ thuộc tính tham chiếu để markup không giữ quan hệ chết.

Lưu ý quan trọng: **ẩn bằng CSS** và **loại bỏ khỏi DOM** không phải cùng một hành động. Nội dung được tham chiếu trực tiếp có thể được dùng trong thuật toán name/description theo quy tắc riêng ngay cả khi ẩn; nội dung bị xóa hẳn thì ID không còn tồn tại.

## 12. Render lặp và template: một nguồn phổ biến của ID trùng

Khi sao chép một thẻ giao diện nhiều lần, việc lặp nguyên `id` trong mẫu gây lỗi ở toàn trang.

### 12.1. Một mẫu bị sao chép sai

```html
<ul id="members"></ul>

<template id="member-template">
  <li>
    <label for="member-email">Email thành viên</label>
    <input
      id="member-email"
      name="member_email"
      type="email"
      aria-describedby="member-help">
    <p id="member-help">Nhập email được mời tham gia.</p>
  </li>
</template>
```

Nếu JavaScript clone template hai lần rồi chèn vào `#members`, các bản sao đều có:

- `id="member-email"` trên input.
- `id="member-help"` trên mô tả.
- `for="member-email"` trên label.
- `aria-describedby="member-help"` trên input.

Mỗi bản sao **đúng nội bộ khi đứng một mình** nhưng **sai khi nhiều bản cùng nằm trong DOM chính**.

### 12.2. Sinh ID duy nhất và cập nhật mọi tham chiếu

Một cách viết rõ ràng:

```js
const template = document.querySelector("#member-template");
const members = document.querySelector("#members");

function addMemberField(index) {
  const fragment = template.content.cloneNode(true);
  const input = fragment.querySelector("input");
  const label = fragment.querySelector("label");
  const hint = fragment.querySelector("p");

  const inputId = "member-email-" + index;
  const hintId = "member-help-" + index;

  input.id = inputId;
  label.htmlFor = inputId;
  hint.id = hintId;
  input.setAttribute("aria-describedby", hintId);

  members.append(fragment);
}

addMemberField(1);
addMemberField(2);
```

Kết quả có hai cặp độc lập:

| Bản sao | Input ID | Label `for` | Hint ID | `aria-describedby` |
| --- | --- | --- | --- | --- |
| Thành viên 1 | `member-email-1` | `member-email-1` | `member-help-1` | `member-help-1` |
| Thành viên 2 | `member-email-2` | `member-email-2` | `member-help-2` | `member-help-2` |

**Cảnh báo:** Chỉ dùng `index` nếu ứng dụng đảm bảo nó **không bị tái sử dụng cho hai bản đang tồn tại**. Nếu người dùng có thể xóa, sắp xếp, tải thêm hoặc render lại danh sách, sử dụng **định danh ổn định và duy nhất cho từng instance**. Đừng lấy vị trí hiển thị làm ID khi vị trí đó có thể thay đổi mà quan hệ tham chiếu không được cập nhật.

### 12.3. ID trong `template.content` chưa phải ID đã kết nối vào trang

Khi một `<template>` còn chưa được instantiate, các node bên trong nằm trong `template.content`, không phải con thông thường của DOM chính. Một phần tử trong form chính **không nên trỏ `aria-describedby` tới ID chỉ còn nằm trong `template.content`** rồi mong quan hệ hoạt động như với node trong tài liệu.

Sau khi clone và chèn, mới xem các phần tử đã được đưa vào DOM phù hợp, ID duy nhất và quan hệ cập nhật đúng hay chưa. Đừng nhầm “DevTools nhìn thấy markup template” với “tham chiếu đã được thiết lập trong cây giao diện đang hoạt động”.

### 12.4. Shadow DOM và ranh giới cây

Trong Web Components có Shadow DOM, quan hệ tham chiếu ID **không thể tùy tiện trỏ xuyên qua các ranh giới shadow tree** như khi mọi phần tử cùng thuộc một cây DOM phẳng. `document.getElementById("...")` không tự duyệt vào tất cả shadow roots, và việc đặt ID giống nhau trong hai shadow roots **không tự tạo** mối quan hệ giữa chúng.

Khi làm component:

- Giữ nhãn và target trong phạm vi cây phù hợp khi có thể.
- Dùng cơ chế đặt tên/đối tượng tham chiếu được nền tảng hỗ trợ cho custom element khi cần.
- Kiểm thử cây Accessibility của **component được render thật**, không suy ra từ HTML nguồn.
- Không dùng `aria-labelledby="some-id"` trỏ tới một ID ở bên kia ranh giới mà không có bảo đảm kỹ thuật cụ thể.

Đây là tình huống nâng cao; với biểu mẫu HTML thông thường, **dùng `label` gốc và ID duy nhất trong cùng tài liệu** vẫn là giải pháp dễ bảo trì nhất.

## 13. Mẫu ngữ nghĩa phù hợp thường tốt hơn ARIA tự chế

Một cách giảm số IDREF cần quản lý là **chọn đúng phần tử HTML gốc**.

| Nhu cầu | Ưu tiên HTML gốc | Khi nào cần ARIA bổ sung |
| --- | --- | --- |
| Tên của input | `label` | `aria-describedby` cho hướng dẫn/lỗi. |
| Tên nhóm radio/checkbox | `fieldset` + `legend` | Hướng dẫn nhóm nếu cần, chú ý hỗ trợ. |
| Tên liên kết | Văn bản trong `a[href]` | Chỉ cần khi icon-only hoặc ngữ cảnh đặc biệt. |
| Tên nút | Văn bản trong `button` | Tên riêng nếu nút chỉ có icon, cân nhắc nhãn nhìn thấy. |
| Mở/đóng đoạn nội dung | `details` + `summary` | Thường không cần tự đặt `aria-expanded`/`aria-controls`. |
| Bảng dữ liệu | `table`, `caption`, `th scope` | `headers`/ARIA nâng cao cho cấu trúc phức tạp. |
| Tên vùng nội dung | Heading thực và `section aria-labelledby` khi phù hợp | Đặt tên landmark nếu nhiều vùng tương tự nhau. |
| Hộp thoại | `dialog`, heading, nút có tên | `aria-labelledby` cho tên dialog, mô tả có chọn lọc. |

### 13.1. Ví dụ vùng có tên từ heading

```html
<section aria-labelledby="account-settings-title">
  <h2 id="account-settings-title">Cài đặt tài khoản</h2>
  <p>Quản lý thông tin cá nhân và các lựa chọn thông báo.</p>
</section>
```

Ở đây, `aria-labelledby` có mục đích rõ: đặt tên cho **vùng** từ heading đã hiển thị. Không cần gắn `aria-label="Cài đặt tài khoản"` cùng lúc. Với một trang chỉ có một section, có thể không cần tên vùng riêng; hãy đánh giá cấu trúc landmark tổng thể.

### 13.2. Tránh lạm dụng `aria-labelledby` trên mọi phần tử con

```html
<!-- Không cần đặt tên mọi đoạn bằng cùng heading. -->
<section aria-labelledby="policy-heading">
  <h2 id="policy-heading">Chính sách đổi trả</h2>
  <p aria-labelledby="policy-heading">
    Khách hàng có thể gửi yêu cầu theo điều kiện công bố.
  </p>
</section>
```

Việc này có thể tạo tên truy cập không mong muốn cho đoạn văn, không bổ sung ý nghĩa thực tế và làm tài liệu khó bảo trì. Trước khi thêm ARIA, hỏi **“Phần tử này thật sự cần một accessible name riêng không?”**

### 13.3. `aria-labelledby` không thay thế cấu trúc heading

Một vùng có tên nhờ `aria-labelledby` không có nghĩa trang tự có cấp heading đúng. Giữ `h1`/`h2`/`h3` hợp lý để người dùng công nghệ hỗ trợ điều hướng theo tiêu đề. ARIA có thể đặt tên vùng, nhưng **không tự xây mục lục theo heading** khi các thẻ heading đã bị bỏ.

## 14. Ví dụ trang hoàn chỉnh: biểu mẫu đăng ký có quan hệ ID nhất quán

Ví dụ sau là một trang HTML hoàn chỉnh **không phụ thuộc JavaScript** để hiển thị nhãn, mô tả và thực hiện gửi biểu mẫu cơ bản. Các endpoint `/dang-ky` và `/huong-dan` là **đường dẫn minh họa**; ứng dụng thật phải có backend tương ứng.

### 14.1. Tài liệu HTML

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký khóa học HTML</title>
    <style>
      body {
        max-width: 48rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }
      .field {
        margin-block: 1rem;
      }
      .field > label {
        display: block;
        font-weight: 600;
      }
      input, select, button {
        font: inherit;
      }
      input, select {
        max-width: 100%;
        padding: 0.45rem;
      }
      :where(a, button, input, select):focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
      .hint {
        color: #333;
      }
    </style>
  </head>
  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/huong-dan">Hướng dẫn</a>
      </nav>
    </header>

    <main id="main-content" tabindex="-1">
      <h1>Đăng ký khóa học HTML</h1>
      <p>
        Hoàn thành các trường bắt buộc rồi nhấn
        <strong>Gửi đăng ký</strong>.
      </p>

      <section aria-labelledby="signup-section-title">
        <h2 id="signup-section-title">Thông tin đăng ký</h2>

        <form action="/dang-ky" method="post">
          <div class="field">
            <label for="full-name">Họ và tên</label>
            <input
              id="full-name"
              name="full_name"
              type="text"
              autocomplete="name"
              aria-describedby="full-name-help"
              required>
            <p class="hint" id="full-name-help">
              Nhập tên bạn muốn hiển thị trong danh sách lớp.
            </p>
          </div>

          <div class="field">
            <label for="signup-email">Email</label>
            <input
              id="signup-email"
              name="email"
              type="email"
              autocomplete="email"
              aria-describedby="signup-email-help"
              required>
            <p class="hint" id="signup-email-help">
              Chúng tôi gửi thông báo đăng ký qua email này.
            </p>
          </div>

          <fieldset>
            <legend>Hình thức học</legend>
            <label>
              <input
                type="radio"
                name="study_mode"
                value="online"
                required>
              Trực tuyến
            </label>
            <label>
              <input
                type="radio"
                name="study_mode"
                value="in_person">
              Trực tiếp
            </label>
          </fieldset>

          <div class="field">
            <label for="course-level">Mức độ</label>
            <select
              id="course-level"
              name="level"
              aria-describedby="course-level-help">
              <option value="beginner">Mới bắt đầu</option>
              <option value="intermediate">Đã biết HTML cơ bản</option>
            </select>
            <p class="hint" id="course-level-help">
              Chọn mức phù hợp để nhận tài liệu tương ứng.
            </p>
          </div>

          <button type="submit">Gửi đăng ký</button>
        </form>
      </section>

      <section aria-labelledby="extra-help-title">
        <h2 id="extra-help-title">Cần trợ giúp?</h2>
        <p>
          <a href="/huong-dan">
            Đọc hướng dẫn đăng ký
          </a>.
        </p>
      </section>
    </main>
  </body>
</html>
```

### 14.2. Bảng quan hệ ID trong ví dụ

| Nơi dùng quan hệ | Giá trị | Target phải tồn tại |
| --- | --- | --- |
| Skip link `href="#main-content"` | `main-content` | `main id="main-content"` |
| `section aria-labelledby` thông tin đăng ký | `signup-section-title` | `h2 id="signup-section-title"` |
| `label for` tên | `full-name` | `input id="full-name"` |
| `aria-describedby` tên | `full-name-help` | `p id="full-name-help"` |
| `label for` email | `signup-email` | `input id="signup-email"` |
| `aria-describedby` email | `signup-email-help` | `p id="signup-email-help"` |
| `label for` mức độ | `course-level` | `select id="course-level"` |
| `aria-describedby` mức độ | `course-level-help` | `p id="course-level-help"` |
| `section aria-labelledby` trợ giúp | `extra-help-title` | `h2 id="extra-help-title"` |

Mỗi ID được khai báo **một lần**. Các input có `label`, các đoạn hướng dẫn được nối bằng `aria-describedby`, còn radio nhận tên từng lựa chọn bằng `label` và tên nhóm bằng `legend`. Không có việc `aria-label` ghi đè nhãn đã hiển thị.

### 14.3. Khi biểu mẫu có lỗi do server trả về

Giả định server từ chối một email theo quy tắc nghiệp vụ và render lại trang có lỗi. Một đoạn biểu mẫu có thể đổi thành:

```html
<div class="field">
  <label for="signup-email">Email</label>
  <input
    id="signup-email"
    name="email"
    type="email"
    autocomplete="email"
    aria-invalid="true"
    aria-describedby="signup-email-help signup-email-error"
    required>

  <p id="signup-email-help">
    Chúng tôi gửi thông báo đăng ký qua email này.
  </p>
  <p id="signup-email-error">
    Email này không thể dùng để đăng ký.
    Vui lòng kiểm tra hoặc chọn email khác.
  </p>
</div>
```

Đây là **ví dụ thay thế phần email**, không chèn thêm cạnh phần email ban đầu trong cùng một trang; nếu chèn cả hai sẽ lại tạo **ID trùng**.

Khi lỗi không còn, phiên bản tiếp theo của form phải **bỏ trạng thái lỗi và tham chiếu tới lỗi cũ**. Backend vẫn cần kiểm tra đầy đủ dữ liệu, xác thực, phân quyền và bảo vệ request khi áp dụng. Các thuộc tính ARIA không làm cho dữ liệu từ client đáng tin hơn.

### 14.4. Khi CSS/JavaScript gặp lỗi

- `label` vẫn là phần tử HTML gốc và tiếp tục liên kết với input.
- Các đoạn hướng dẫn vẫn **hiện bằng chữ** và có ID đúng.
- Nút submit còn nguyên cơ chế HTML; trình duyệt có thể đánh giá constraint validation trước khi gửi.
- Liên kết tới `/huong-dan` và skip link vẫn hiện diện theo HTML.
- Không có phần nội dung cốt lõi nào cần JavaScript để tạo nhãn hoặc lỗi.

Đó là một ví dụ của **progressive enhancement**: bổ sung ARIA khi cần diễn đạt quan hệ, nhưng giữ khả năng sử dụng nền tảng khi tài nguyên tải chậm hoặc lỗi.

## 15. Quy trình kiểm tra IDREF bằng DevTools và công nghệ hỗ trợ

Kiểm thử quan hệ không nên dừng ở việc tìm chuỗi `aria-labelledby` trong mã nguồn. Một tham chiếu có thể **đúng cú pháp nhưng sai ngữ nghĩa**, hoặc trỏ tới một phần tử không còn trong DOM sau khi script chạy.

### Bước 1 — Xem DOM đang hoạt động

Mở DevTools → **Elements**:

1. Chọn phần tử cần kiểm tra.
2. Xem thuộc tính `id`, `for`, `aria-label`, `aria-labelledby`, `aria-describedby` và thuộc tính trạng thái nếu có.
3. Tìm từng ID trong **DOM đang được render**.
4. Đếm xem ID đó có xuất hiện nhiều lần hay không.
5. Xác nhận nội dung target **thực sự phù hợp với tên/mô tả cần nói**.
6. Nếu target được tạo bằng JavaScript, kiểm tra **trước và sau thao tác render**.

Ví dụ:

```html
<p id="phone-help">Bao gồm mã vùng nếu sử dụng số quốc tế.</p>
<input
  id="phone"
  name="phone"
  type="tel"
  aria-describedby="phone-help">
```

Trong Console:

```js
const input = document.querySelector("#phone");
const hintId = input.getAttribute("aria-describedby");

console.log(hintId); // "phone-help"
console.log(document.getElementById(hintId)?.textContent.trim());
// "Bao gồm mã vùng nếu sử dụng số quốc tế."
```

Lưu ý đây chỉ là **kiểm tra sự tồn tại và nội dung target**; nó không tự chứng minh accessible description của input đã được công nghệ hỗ trợ tính đúng.

### Bước 2 — Xem Accessible Name và Description

Trong trình duyệt có bảng Accessibility, chọn phần tử và quan sát các trường **Name**, **Description**, **Role**, trạng thái như **Invalid**/**Expanded** khi áp dụng.

Với form đã cho:

| Phần tử | Name kỳ vọng | Description kỳ vọng |
| --- | --- | --- |
| `#full-name` | “Họ và tên” | “Nhập tên bạn muốn hiển thị trong danh sách lớp.” |
| `#signup-email` | “Email” | “Chúng tôi gửi thông báo đăng ký qua email này.” |
| `#course-level` | “Mức độ” | “Chọn mức phù hợp để nhận tài liệu tương ứng.” |
| Nút submit | “Gửi đăng ký” | Không bắt buộc có mô tả riêng. |
| Section thông tin đăng ký | “Thông tin đăng ký” | Không bắt buộc có mô tả riêng. |

Tên/mô tả được tính có thể phản ánh những quy tắc và khả năng hỗ trợ khác nhau; bảng trên là **kết quả mong muốn để kiểm thử**, không thay thế việc quan sát công cụ trên trình duyệt cụ thể.

### Bước 3 — Kiểm tra bàn phím và nhãn nhìn thấy

1. Tab tới từng input/nút.
2. Xác nhận chỉ báo focus nhìn thấy.
3. Nhấn vào **nhãn** của một checkbox hoặc input trong môi trường thử; kiểm tra điều khiển đúng được kích hoạt/focus.
4. Với một nút icon-only, xác nhận có chức năng thực và người dùng hiểu cách sử dụng.
5. Nếu có vùng mở/đóng tự viết, kiểm tra `aria-expanded` luôn khớp nội dung đang hiện.
6. Khi form có lỗi, kiểm tra thông báo **bằng chữ** xuất hiện và có thể tới đúng trường để sửa.

Nếu nhấn nhãn “Email người nhận” nhưng con trỏ chuyển đến “Email người gửi”, đó là dấu hiệu có thể có **`id` trùng hoặc `for` sai**.

### Bước 4 — Dùng trình đọc màn hình

Hãy kiểm tra với ít nhất một tổ hợp trình duyệt/công nghệ hỗ trợ được sản phẩm hỗ trợ:

- Focus trường “Email” có được đọc đúng tên không?
- Hướng dẫn bổ sung có được công bố như mô tả, không thay tên?
- Với một nhóm radio, có nghe được tên nhóm từ `legend` và tên từng lựa chọn không?
- Với nút có chữ “Lưu”, tên được công bố có chứa “Lưu” không?
- Khi mở/đóng vùng, trạng thái được công bố có khớp với nội dung hiện tại không?
- Khi có lỗi, người dùng có nghe được lỗi hoặc tìm thấy lỗi bằng điều hướng không?
- Có bị đọc lặp tên hai lần vì `aria-label` và `aria-describedby` cùng chứa một chữ không?

Đừng yêu cầu mọi công cụ phát biểu **đúng từng từ theo một thứ tự cố định**. Cần đảm bảo **ý nghĩa và quan hệ** đúng, còn thứ tự lời đọc có thể khác theo chế độ của trình đọc màn hình.

### Bước 5 — Thử CSS/JavaScript bị chặn

Trong trang HTML có ngữ nghĩa tốt:

- Tên của ô nhập từ `label` vẫn có khi JavaScript không chạy.
- Các đoạn hướng dẫn vẫn ở trong tài liệu, không phụ thuộc một tooltip JS mới tạo.
- Nút submit có chữ và biểu mẫu có `action`/`method` vẫn có đường gửi HTML.
- Nếu một vùng chỉ xuất hiện khi JS tăng cường, thông tin quan trọng cần có cách khác để truy cập.

**ARIA không thay thế nội dung và hành vi gốc**. Không nên giấu tất cả label rồi chỉ tạo ARIA bằng JavaScript sau khi trang tải.

## 16. Đoạn kiểm tra nhanh ID trùng và tham chiếu bị đứt

Một đoạn audit trong Console có thể giúp phát hiện những lỗi kỹ thuật dễ bị bỏ sót. Đoạn sau **chỉ đọc DOM hiện tại**, không sửa trang.

```js
// Kiểm tra trong DevTools Console trên một trang do bạn quản lý.
const idCounts = new Map();

for (const element of document.querySelectorAll("[id]")) {
  const id = element.id;
  idCounts.set(id, (idCounts.get(id) ?? 0) + 1);
}

for (const [id, count] of idCounts) {
  if (count > 1) {
    console.warn("ID xuất hiện nhiều lần:", id, count);
  }
}

const singleRefAttributes = [
  "for",
  "list",
  "aria-errormessage",
  "aria-activedescendant",
  "aria-details"
];

const multiRefAttributes = [
  "aria-labelledby",
  "aria-describedby",
  "aria-controls",
  "aria-owns",
  "aria-flowto",
  "headers"
];

for (const element of document.querySelectorAll("*")) {
  for (const attribute of [
    ...singleRefAttributes,
    ...multiRefAttributes
  ]) {
    if (!element.hasAttribute(attribute)) continue;

    const value = element.getAttribute(attribute).trim();
    const refs = singleRefAttributes.includes(attribute)
      ? [value]
      : value.split(/\s+/).filter(Boolean);

    for (const ref of refs) {
      if (!ref) {
        console.warn("Tham chiếu rỗng:", attribute, element);
        continue;
      }

      const count = idCounts.get(ref) ?? 0;
      if (count === 0) {
        console.warn(
          "Không tìm thấy ID đích:",
          attribute,
          ref,
          element
        );
      } else if (count > 1) {
        console.warn(
          "ID đích không duy nhất:",
          attribute,
          ref,
          element
        );
      }
    }
  }
}
```

### 16.1. Script phát hiện được gì?

Nó có thể báo:

1. Có **hai phần tử** cùng `id="email"`.
2. `aria-describedby="email-hlep"` nhưng trang chỉ có `id="email-help"`.
3. `aria-labelledby="title title-context"` với một ID không tồn tại.
4. `label for="mobile"` nhưng không có `id="mobile"`.
5. `aria-controls="filters-panel"` nhưng panel đã bị xóa khỏi DOM.

**Kết quả báo lỗi không đồng nghĩa tất cả trường hợp đều là vi phạm WCAG**; một số thuộc tính trong widget có thể được cập nhật theo trạng thái, và script có thể chạy vào thời điểm target chưa được tạo. Đó là tín hiệu cần kiểm tra **trạng thái thực tế**.

### 16.2. Script không kiểm tra được gì?

- **Ý nghĩa tên**: `aria-labelledby="wrong-existing-id"` vẫn tham chiếu ID có thật.
- **Vai trò hợp lệ của target**: `label for` trỏ tới một thẻ `div` thay vì điều khiển labelable có thể vượt qua phép kiểm tra tồn tại ID.
- **Thuật toán tính tên** và tên dự phòng khi một nguồn rỗng hoặc bị ẩn.
- **Quan hệ sở hữu/điều khiển hợp lệ** theo các mẫu ARIA phức tạp.
- **Tính duy nhất ở những cây DOM không được script duyệt**: ví dụ bên trong shadow root, `template.content` hoặc frame khác.
- **Lỗi khi sự kiện làm thay đổi DOM sau lần kiểm tra**: cần chạy audit lại sau thao tác.
- **Khả năng sử dụng bằng bàn phím**, tên có khớp nhãn nhìn thấy hay không, người dùng có hiểu thông báo lỗi không.

Vì vậy, script là **bộ lọc kỹ thuật ban đầu**, không phải công cụ chứng nhận trợ năng.

### 16.3. Thử bằng lỗi có chủ đích

Trong một bản sao thử nghiệm, hãy cố tình:

- Đổi `id="signup-email-help"` thành `id="signup-emial-help"` nhưng giữ thuộc tính `aria-describedby` cũ.
- Nhân đôi phần tử có `id="full-name"`.
- Đổi `aria-labelledby` của section sang ID của heading khác.
- Xóa đoạn `p` chứa lỗi mà không cập nhật tham chiếu.

Chạy script audit rồi quan sát cả bảng Accessibility. Bạn sẽ thấy: các lỗi **mất target** hoặc **trùng ID** dễ phát hiện tự động; lỗi **đúng ID nhưng sai nội dung** cần đánh giá thủ công.

## 17. Bảng lỗi thường gặp

| Lỗi/ngộ nhận | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| “Có `name` của form là đủ nhãn” | Người dùng không biết ý nghĩa trường. | Dùng `label` hoặc cơ chế tên phù hợp. |
| `for` trỏ tới `name` nhưng không có ID | Nhãn không liên kết input như dự kiến. | Tạo `id` đúng và sửa `for`. |
| Dùng `#id` trong `aria-labelledby` | Không trỏ tới ID thực như dự kiến. | Ghi ID trần, không `#`. |
| Dùng dấu phẩy giữa các IDREF | Tham chiếu bị hiểu sai. | Dùng khoảng trắng. |
| Nhầm chữ hoa/thường trong ID | Tham chiếu đứt. | Giữ giá trị khớp chính xác. |
| Nhiều trường cùng `id` | Nhãn và JS có thể trỏ nhầm. | Sinh ID duy nhất cho mỗi phần tử. |
| Đổi ID nhưng không sửa `aria-describedby` | Mất hướng dẫn/lỗi. | Cập nhật cả target và tham chiếu. |
| `aria-labelledby` trỏ đúng ID nhưng sai heading | Tên truy cập không khớp giao diện. | Kiểm tra nội dung target, không chỉ tồn tại. |
| Vừa `label`, `aria-label`, `aria-labelledby` khác nhau | Nguồn tên xung đột; ARIA có thể ghi đè nhãn. | Giữ một cách đặt tên rõ ràng, ưu tiên native label. |
| Dùng `aria-describedby` lặp lại chữ từ label | Công nghệ hỗ trợ có thể đọc tên và mô tả trùng nhau. | Chỉ mô tả thông tin bổ sung. |
| Dùng `aria-labelledby` cho đoạn hướng dẫn dài | Tên quá dài, khó thao tác. | Dùng tên ngắn và `aria-describedby` cho hướng dẫn. |
| Nút hiển thị “Lưu” nhưng `aria-label="Cập nhật"` | Tên không khớp nhãn nhìn thấy, khó dùng giọng nói. | Cho tên chứa nhãn nhìn thấy hoặc bỏ ARIA thừa. |
| Gắn `aria-errormessage` trước khi có lỗi rồi giữ mãi | Trạng thái lỗi có thể sai. | Quản lý theo `aria-invalid` và thông báo hiện tại. |
| Gắn cùng lỗi vào cả hai cơ chế mà không thử | Có thể đọc lặp. | Chọn chiến lược lỗi phù hợp với công cụ hỗ trợ. |
| Bỏ `aria-invalid` nhưng giữ lỗi cũ trong mô tả | Người dùng nghe trạng thái không còn đúng. | Xóa/cập nhật tham chiếu lỗi. |
| Có `aria-controls` là nút tự mở panel | ARIA không lập trình hành vi. | Dùng HTML gốc hoặc JS đồng bộ đúng. |
| `aria-expanded` không khớp vùng đang mở | Công nghệ hỗ trợ nhận trạng thái sai. | Đồng bộ state, visibility và ARIA. |
| `aria-activedescendant` trỏ tới node đã bị xóa | Widget báo phần tử hoạt động sai/mất. | Cập nhật ID và focus model khi danh sách đổi. |
| Clone template mà không sửa các ID | Tên, mô tả, nhãn bị nối sai giữa các bản sao. | Sinh ID duy nhất, cập nhật mọi IDREF. |
| Trỏ qua shadow root như DOM phẳng | Quan hệ có thể không được giải quyết. | Thiết kế theo phạm vi cây và công cụ nền tảng. |
| Dùng ARIA để thay thế semantic HTML | Tăng độ phức tạp nhưng mất hành vi gốc. | Ưu tiên `label`, `fieldset`, `button`, `details`. |
| Chỉ chạy validator, không nghe tên | Không phát hiện tên đúng ID nhưng sai ý. | Kiểm thử cây Accessibility và người dùng. |

## 18. Bài thực hành: sửa một biểu mẫu có ID trùng và tên truy cập sai

### 18.1. Bối cảnh

Trang đăng ký khóa HTML của website minh họa “Học Web” có những yêu cầu:

- Tên trang: **Đăng ký khóa HTML**.
- Nhóm nội dung: **Thông tin tài khoản**.
- Trường **Email đăng ký** là bắt buộc; hướng dẫn: “Chúng tôi gửi xác nhận đến địa chỉ này.”
- Trường **Tên hiển thị** là bắt buộc; hướng dẫn: “Tên này xuất hiện trong danh sách lớp.”
- Nút **Đăng ký** gửi form tới `POST /dang-ky`.
- Có phần giải thích **Điều kiện tham gia**, người dùng có thể mở/đóng.
- Nếu server xác định email không thể dùng, phải có lỗi bằng chữ: “Email này không thể dùng để đăng ký. Hãy kiểm tra lại.”

Các URL và hành vi server là **giả định của bài học**. Người học chỉ cần sửa markup và các tham chiếu; không phải triển khai backend hoặc hệ thống tài khoản thật.

### 18.2. Mã ban đầu có lỗi

```html
<main>
  <h1>Đăng ký khóa HTML</h1>

  <h2 id="billing-title">Thanh toán</h2>
  <section aria-labelledby="billing-title">
    <h2 id="account-title">Thông tin tài khoản</h2>

    <form action="/dang-ky" method="post">
      <label for="register-email">Email đăng ký</label>
      <input
        id="email"
        name="email"
        type="email"
        required
        aria-label="Hộp thư điện tử"
        aria-labelledby="account-title"
        aria-describedby="email-help email-error">
      <p id="emial-help">
        Chúng tôi gửi xác nhận đến địa chỉ này.
      </p>

      <label for="email">Tên hiển thị</label>
      <input
        id="email"
        name="display_name"
        type="text"
        required
        aria-describedby="display-name-help">
      <p id="display-name-help">
        Tên này xuất hiện trong danh sách lớp.
      </p>

      <button type="submit"
              aria-label="Tạo tài khoản">
        Đăng ký
      </button>
    </form>
  </section>

  <button
    type="button"
    aria-controls="requirements-panle"
    aria-expanded="false">
    Xem điều kiện tham gia
  </button>
  <div id="requirements-panel" hidden>
    <p>Người học cần có trình duyệt và thời gian thực hành.</p>
  </div>
</main>
```

**Quan sát:** Mã này có nhiều lỗi cùng lúc, nhưng **không nhất thiết hiện lỗi đỏ trên màn hình**. Một phần có thể vẫn trông giống biểu mẫu bình thường. Hãy kiểm tra mối quan hệ thay vì chỉ nhìn CSS.

### 18.3. Nhiệm vụ

1. Chỉ ra các **`id` bị trùng** và những hệ quả có thể xảy ra với nhãn, truy vấn DOM và công nghệ hỗ trợ.
2. Chỉ ra ít nhất **hai tham chiếu không tìm thấy target** hoặc sai ký tự.
3. Tìm một trường hợp **ID tồn tại nhưng được dùng để đặt tên sai nội dung**.
4. Xác định vì sao input email có `label` nhìn thấy nhưng tên truy cập có thể **không phải “Email đăng ký”**.
5. Kiểm tra nút có chữ “Đăng ký” nhưng `aria-label="Tạo tài khoản"`: có vấn đề gì với **Label in Name**?
6. Sửa form bằng `label for` gắn đúng `id`, giữ nhãn nhìn thấy và dùng `aria-describedby` cho các đoạn hướng dẫn.
7. Sửa tên `section` bằng `aria-labelledby` tới heading “Thông tin tài khoản”.
8. Với phần điều kiện tham gia, chọn **`details`/`summary` gốc** hoặc viết nút điều khiển panel có `aria-controls`/`aria-expanded` đồng bộ với JavaScript; giải thích vì sao chỉ thêm ARIA chưa đủ.
9. Viết một trạng thái HTML **khi server trả lỗi email** có `aria-invalid="true"` và một đoạn lỗi bằng chữ nối đúng ID.
10. Viết một đoạn Console ngắn để kiểm tra mọi ID đều duy nhất và mọi `aria-describedby` của form có target.
11. Mô tả cách kiểm thử khi **JavaScript không chạy**, khi chỉ dùng **bàn phím** và khi dùng **trình đọc màn hình**.
12. Nếu form này nằm trong một template được clone hai lần, nêu cách ngăn ID trùng và tham chiếu chéo giữa hai bản.

### 18.4. Bảng lỗi để tự đối chiếu

| Vị trí | Lỗi | Nguyên nhân/kết quả |
| --- | --- | --- |
| `id="email"` trên hai input | **Trùng ID** | Quan hệ `label` và truy vấn có thể trỏ nhầm. |
| `label for="register-email"` | Target không tồn tại | Input email lại có `id="email"`. |
| `label for="email"` của tên hiển thị | Target mơ hồ/sai | ID trùng với input email, có thể liên kết nhầm. |
| `aria-describedby="email-help ..."` | Không có `id="email-help"` | Đoạn hướng dẫn thực tế viết sai `id="emial-help"`. |
| `aria-describedby="email-error"` | Không có target | Mã ban đầu chưa render lỗi nhưng đã giữ IDREF lỗi. |
| `section aria-labelledby="billing-title"` | Trỏ ID **có thật** nhưng sai nghĩa | Vùng “Thông tin tài khoản” bị đặt tên “Thanh toán”. |
| `input email aria-labelledby="account-title"` | Tên có thể bị lấy từ heading của nhóm | “Thông tin tài khoản” không phải tên riêng của input email. |
| `input email aria-label="Hộp thư điện tử"` | Dư và xung đột với label/labelledby | Có thể bị ghi đè theo quy tắc ưu tiên tên. |
| `button aria-label="Tạo tài khoản"` | Tên không chứa chữ nhìn thấy “Đăng ký” | Gây khó cho điều khiển bằng giọng nói và Label in Name. |
| `aria-controls="requirements-panle"` | Sai chính tả ID | Panel có `id="requirements-panel"`. |
| Nút mở panel không có handler | Không có hành vi thực | ARIA không tự mở/đóng hoặc đồng bộ `aria-expanded`. |

### 18.5. Lời giải HTML sử dụng ngữ nghĩa gốc

Đây là bản **trang mặc định chưa có lỗi server**:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Đăng ký khóa HTML</title>
    <style>
      body {
        max-width: 42rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }
      .field {
        margin-block: 1rem;
      }
      .field label {
        display: block;
        font-weight: 600;
      }
      :where(a, input, button, summary):focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Đăng ký khóa HTML</h1>

      <section aria-labelledby="account-title">
        <h2 id="account-title">Thông tin tài khoản</h2>

        <form action="/dang-ky" method="post">
          <div class="field">
            <label for="register-email">Email đăng ký</label>
            <input
              id="register-email"
              name="email"
              type="email"
              autocomplete="email"
              aria-describedby="register-email-help"
              required>
            <p id="register-email-help">
              Chúng tôi gửi xác nhận đến địa chỉ này.
            </p>
          </div>

          <div class="field">
            <label for="display-name">Tên hiển thị</label>
            <input
              id="display-name"
              name="display_name"
              type="text"
              aria-describedby="display-name-help"
              required>
            <p id="display-name-help">
              Tên này xuất hiện trong danh sách lớp.
            </p>
          </div>

          <button type="submit">Đăng ký</button>
        </form>
      </section>

      <details>
        <summary>Điều kiện tham gia</summary>
        <p>
          Người học cần có trình duyệt
          và thời gian thực hành.
        </p>
      </details>
    </main>
  </body>
</html>
```

Tại sao bản sửa tốt hơn?

- `id="register-email"` và `id="display-name"` là hai ID **khác nhau**.
- `label for` trỏ chính xác tới input.
- `aria-describedby` chỉ nối tới **hướng dẫn bổ sung đang hiện diện**.
- Không dùng `aria-label`/`aria-labelledby` trên input để ghi đè `label`.
- `section` lấy tên “Thông tin tài khoản” từ heading đúng mục đích.
- Nút có chữ **“Đăng ký”** làm tên truy cập tự nhiên.
- `details`/`summary` tạo hành vi mở/đóng gốc **không cần JavaScript** và không cần tham chiếu `aria-controls` tùy biến.
- Khi CSS/JavaScript không chạy, nội dung, nhãn, nút và phần điều kiện vẫn có thể dùng theo HTML.

### 18.6. Lời giải trạng thái email lỗi từ server

Trong response **sau khi server phát hiện lỗi email**, **thay thế** khối trường email ở trên bằng:

```html
<div class="field">
  <label for="register-email">Email đăng ký</label>
  <input
    id="register-email"
    name="email"
    type="email"
    autocomplete="email"
    aria-invalid="true"
    aria-describedby="register-email-help register-email-error"
    required>

  <p id="register-email-help">
    Chúng tôi gửi xác nhận đến địa chỉ này.
  </p>
  <p id="register-email-error">
    Email này không thể dùng để đăng ký.
    Hãy kiểm tra lại.
  </p>
</div>
```

Lưu ý:

1. Đây là **khối thay thế**, không thêm một input thứ hai có cùng ID.
2. Khi lỗi không còn, bỏ `aria-invalid="true"` và tham chiếu `register-email-error`; không công bố lỗi cũ.
3. Lỗi phải có văn bản dễ thấy, không chỉ viền đỏ.
4. Backend vẫn kiểm tra dữ liệu. `aria-invalid` không thể tự ngăn người dùng gửi request khác.

### 18.7. Nếu yêu cầu vẫn dùng nút và panel tự viết

Trong một dự án thật có lý do cần mẫu nút riêng, dùng ID nhất quán và có xử lý:

```html
<button
  id="requirements-toggle"
  type="button"
  aria-controls="requirements-panel"
  aria-expanded="false"
  hidden>
  Hiện điều kiện tham gia
</button>

<div id="requirements-panel">
  <p>Người học cần có trình duyệt và thời gian thực hành.</p>
</div>

<script>
  const toggle = document.querySelector("#requirements-toggle");
  const panel = document.querySelector("#requirements-panel");

  toggle.addEventListener("click", () => {
    const willOpen = panel.hidden;
    panel.hidden = !willOpen;
    toggle.setAttribute("aria-expanded", String(willOpen));
    toggle.textContent = willOpen
      ? "Ẩn điều kiện tham gia"
      : "Hiện điều kiện tham gia";
  });

  // Chỉ chuyển sang giao diện JS sau khi listener đã sẵn sàng.
  panel.hidden = true;
  toggle.hidden = false;
</script>
```

Khi script **không chạy**, nội dung `#requirements-panel` vẫn hiện bằng HTML, nút phụ được ẩn. Khi script chạy, panel được đóng và nút xuất hiện để điều khiển. Đây là tăng cường có fallback; với tác vụ chỉ cần disclosure, **`details`/`summary` vẫn đơn giản hơn**.

### 18.8. Lời giải kiểm tra tham chiếu bằng Console

Đoạn kiểm tra riêng cho form đã sửa:

```js
const form = document.querySelector("form");

const ids = [...document.querySelectorAll("[id]")]
  .map((element) => element.id);
const uniqueIds = new Set(ids);

console.log("Có ID trùng?", uniqueIds.size !== ids.length);
// false nếu các phần tử trong DOM chính đều có ID duy nhất.

for (const input of form.querySelectorAll("[aria-describedby]")) {
  const refs = input.getAttribute("aria-describedby")
    .trim()
    .split(/\s+/);

  for (const ref of refs) {
    console.log(
      input.id,
      ref,
      document.getElementById(ref) !== null
    );
  }
}
```

Khi chạy trên **trang mặc định đã sửa**, kỳ vọng:

```text
Có ID trùng? false
register-email register-email-help true
display-name display-name-help true
```

Trên trạng thái có lỗi server, có thêm `register-email-error true`. Vẫn phải nghe tên bằng trình đọc màn hình và xem **Name/Description** ở DevTools để chắc chắn quan hệ vừa đúng cú pháp vừa đúng ý nghĩa.

### 18.9. Trường hợp nhân bản template hai lần

Nếu trang đăng ký được tạo từ template nhiều lần (ví dụ hai khu vực mời thành viên), không giữ nguyên các ID như `register-email` hay `display-name` ở cả hai bản trong cùng cây DOM. Hãy tạo một **prefix hoặc định danh instance duy nhất**, rồi cập nhật:

```text
Instance A:
  input  id="register-email-a"
  label  for="register-email-a"
  hint   id="register-email-help-a"
  input  aria-describedby="register-email-help-a"

Instance B:
  input  id="register-email-b"
  label  for="register-email-b"
  hint   id="register-email-help-b"
  input  aria-describedby="register-email-help-b"
```

Nếu có thêm `aria-labelledby` cho vùng, `aria-controls` cho panel hoặc `aria-errormessage` cho lỗi, cũng phải sinh **đích và tham chiếu** tương ứng cho từng instance. Không đơn giản sửa ID input rồi để các mô tả vẫn trỏ vào bản A.

### 18.10. Kế hoạch kiểm thử cuối bài

```text
[ ] Mọi id trong DOM chính là duy nhất.
[ ] Mọi label for trỏ tới điều khiển đúng.
[ ] Section có tên "Thông tin tài khoản", không phải "Thanh toán".
[ ] Email được đọc là "Email đăng ký".
[ ] Tên hiển thị được đọc là "Tên hiển thị".
[ ] Hướng dẫn từng trường được đọc như mô tả, không lặp tên.
[ ] Nút "Đăng ký" có tên chứa chính chữ "Đăng ký".
[ ] Trạng thái email lỗi có aria-invalid và thông báo bằng chữ.
[ ] Khi lỗi được sửa, không còn trạng thái/thông báo lỗi cũ.
[ ] Phần điều kiện tham gia mở/đóng được bằng bàn phím.
[ ] Khi JavaScript không chạy, thông tin điều kiện vẫn đọc được.
[ ] Khi clone component, không có id trùng hoặc IDREF chéo.
[ ] Audit không phát hiện tham chiếu bị đứt.
[ ] DevTools Accessibility hiển thị tên/mô tả như dự kiến.
[ ] Trình đọc màn hình và thứ tự focus được kiểm tra thực tế.
```

## 19. Câu hỏi tự kiểm tra nhanh

**Câu 1.** Có `<input name="email">` thì người dùng trình đọc màn hình đã có tên “Email” chưa?

**Đáp án:** Không thể giả định. `name` là dữ liệu của form; dùng `<label for>` hoặc một cách đặt tên hợp lệ phù hợp.

**Câu 2.** `aria-labelledby="dialog-title dialog-subtitle"` có nghĩa gì?

**Đáp án:** Một **danh sách IDREF** gồm hai ID được phân tách bằng khoảng trắng; tên có thể được tính từ nội dung hai target theo thứ tự khai báo.

**Câu 3.** Vì sao `aria-labelledby="#title"` sai?

**Đáp án:** Thuộc tính cần **giá trị ID trần**, không có dấu `#` như CSS selector/fragment URL.

**Câu 4.** `label for="email"` và `input id="email"` đúng, nhưng input còn `aria-labelledby="phone-heading"`. Tên có thể là gì?

**Đáp án:** Với vai trò và tham chiếu áp dụng bình thường, `aria-labelledby` có ưu tiên khi tính tên, khiến input có thể được gọi theo heading điện thoại **thay vì nhãn Email**. Cần bỏ ARIA sai và kiểm tra Name thực tế.

**Câu 5.** Nút có chữ “Lưu”, nhưng `aria-label="Cập nhật"`. Nguy cơ nào?

**Đáp án:** Tên truy cập có thể không chứa nhãn nhìn thấy **“Lưu”**, ảnh hưởng người dùng điều khiển bằng giọng nói và tiêu chí **Label in Name**. Thường bỏ `aria-label` để dùng chữ trong nút.

**Câu 6.** `aria-describedby` có tự thay thế nhãn của ô nhập không?

**Đáp án:** Không phải mục đích của nó. `aria-describedby` cung cấp **mô tả**, còn input vẫn cần **tên** từ `label` hoặc cơ chế đặt tên hợp lệ.

**Câu 7.** `aria-controls="panel"` có làm một nút tự mở `div id="panel"` không?

**Đáp án:** Không. Nó biểu thị mối quan hệ; hành vi mở/đóng và trạng thái `aria-expanded` phải được nền tảng hoặc script quản lý. Với disclosure đơn giản, có thể dùng `details`/`summary`.

**Câu 8.** Một audit cho thấy tất cả IDREF đều tồn tại. Vậy tên truy cập đã chắc chắn đúng chưa?

**Đáp án:** Chưa. Tham chiếu có thể **trỏ đúng ID nhưng sai nội dung**, hoặc nằm trong mẫu widget có quan hệ/ngữ nghĩa không hợp lệ. Cần kiểm tra Name/Description và thao tác thực tế.

**Câu 9.** Clone template hai lần mà cả hai có `id="field-help"`; điều gì có thể xảy ra?

**Đáp án:** Mô tả của các ô có thể bị nối nhầm, selector tìm sai phần tử và validator báo ID trùng. Sinh ID duy nhất và sửa **tất cả tham chiếu** cho từng instance.

**Câu 10.** Khi script xóa target của `aria-errormessage` mà không gỡ tham chiếu, trang có tự tạo thông báo lỗi thay thế không?

**Đáp án:** Không. Khi target biến mất, tham chiếu không còn trỏ tới nội dung lỗi. Cần đồng bộ lifecycle, render lỗi bằng chữ và cập nhật thuộc tính.

## 20. Tài liệu tra cứu

- [WHATWG HTML Living Standard — Global attributes: id](https://html.spec.whatwg.org/multipage/dom.html#the-id-attribute): yêu cầu và ý nghĩa của `id`.
- [WHATWG HTML Living Standard — The label element](https://html.spec.whatwg.org/multipage/forms.html#the-label-element): quan hệ giữa `label` và điều khiển labelable.
- [W3C — ARIA in HTML](https://www.w3.org/TR/html-aria/): vai trò/thuộc tính ARIA được phép, các hạn chế và khuyến nghị khi dùng trên phần tử HTML.
- [W3C — Accessible Name and Description Computation](https://www.w3.org/TR/accname-1.2/): thuật toán tính tên và mô tả từ nhiều nguồn, bao gồm IDREF.
- [W3C — WAI-ARIA](https://www.w3.org/TR/wai-aria-1.2/): định nghĩa vai trò, trạng thái và các thuộc tính tham chiếu.
- [W3C WAI — Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/): cách đặt nhãn form rõ ràng.
- [W3C WAI — Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/): hướng dẫn nhập và liên hệ với điều khiển.
- [W3C WAI — Form Validation](https://www.w3.org/WAI/tutorials/forms/validation/): thông báo lỗi dễ tiếp cận.
- [W3C WAI — APG: Providing Accessible Names and Descriptions](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/): nguyên tắc và những lưu ý về nguồn tên.
- [W3C WAI — APG: Disclosure Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/): quan hệ `aria-expanded`/`aria-controls` trong mẫu tùy chỉnh.
- [W3C WAI — APG: Combobox Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/): quan hệ `aria-activedescendant` và điều khiển bàn phím khi áp dụng.
- [WCAG 2.2 — 2.5.3 Label in Name](https://www.w3.org/TR/WCAG22/#label-in-name): đảm bảo tên truy cập chứa nhãn chữ hiển thị theo điều kiện tiêu chí.
- [WCAG 2.2 — 3.3.1 Error Identification](https://www.w3.org/TR/WCAG22/#error-identification): nhận diện và mô tả lỗi nhập.
- [WCAG 2.2 — 4.1.2 Name, Role, Value](https://www.w3.org/TR/WCAG22/#name-role-value): tên, vai trò và trạng thái/giá trị của thành phần giao diện.
- [MDN — aria-labelledby](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-labelledby): tham chiếu tới phần tử cấp tên.
- [MDN — aria-describedby](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-describedby): mô tả bổ sung và danh sách ID.
- [MDN — aria-errormessage](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-errormessage): nối thông báo lỗi.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp và một số lỗi markup như ID trùng; không thay kiểm thử Name/Description.

## Ghi nhớ

**Một ID đúng về cú pháp chưa chắc tạo quan hệ đúng về ý nghĩa.** `<label for>` là cách đơn giản, bền vững để đặt tên điều khiển HTML; `aria-labelledby` lấy tên từ một hay nhiều phần tử có ID, còn `aria-describedby` nối **mô tả** chứ không thay nhãn. `aria-label` có thể ghi đè nguồn tên gốc trong những tình huống áp dụng; thêm nhiều nguồn đặt tên không làm trang tự tốt hơn mà có thể dẫn tới **nhãn trùng, nhãn sai hoặc tên không khớp chữ nhìn thấy**.

Hãy đảm bảo **ID duy nhất, target tồn tại, IDREF đúng từng ký tự, tên/mô tả đúng vai trò và trạng thái được cập nhật khi DOM thay đổi**. Với lỗi form, hiển thị thông điệp bằng chữ, nối đúng ID và xóa trạng thái lỗi cũ khi hợp lệ. Với widget mở/đóng hay lựa chọn phức tạp, ARIA chỉ **mô tả quan hệ**; nó không tự lập trình hành vi hoặc focus. Ưu tiên HTML gốc như `label`, `fieldset`/`legend`, `button` và `details` khi phù hợp.

Cuối cùng, hãy kết hợp **audit ID trùng/tham chiếu đứt**, cây Accessibility, kiểm thử bàn phím và trình đọc màn hình. Mục tiêu không chỉ là “không báo lỗi validator”, mà là để **người dùng thấy và nghe cùng một điều khiển có đúng tên, hiểu được hướng dẫn và hoàn thành tác vụ ngay cả khi tài nguyên tải chậm hoặc JavaScript gặp lỗi**.
