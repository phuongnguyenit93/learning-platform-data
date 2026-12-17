# Liên kết, nút và biểu mẫu có thể dùng bằng bàn phím

Trong chương **Khả năng tiếp cận** của **WEB_HTML**, một trang không thực sự dễ sử dụng nếu người dùng buộc phải dùng chuột để mở liên kết, kích hoạt nút hoặc hoàn thành biểu mẫu. Có người chỉ dùng bàn phím vì thói quen, vì thiết bị nhập liệu chuyên dụng hoặc vì không thể thao tác chính xác với con trỏ. Người dùng trình đọc màn hình cũng thường điều hướng bằng bàn phím hay lệnh tương đương. Do đó, **khả năng thao tác bằng bàn phím là yêu cầu nền tảng**, không phải một hiệu ứng bổ sung bằng JavaScript.

HTML đã có sẵn nhiều hành vi quan trọng:

- `<a href="...">` tạo **liên kết điều hướng**, có thể nhận focus và được kích hoạt bằng Enter.
- `<button>` tạo **nút hành động**, thường được kích hoạt bằng Enter hoặc Space.
- `<input>`, `<select>` và `<textarea>` cung cấp điều khiển nhập liệu với các quy ước bàn phím riêng.
- `<label>`, `<fieldset>`, `<legend>` giúp xác định tên và nhóm điều khiển; người dùng biết mình đang thao tác với gì.
- Thứ tự nội dung trong DOM, trạng thái focus và kiểm tra ràng buộc HTML giúp hình thành một hành trình nhập liệu có nghĩa ngay cả khi CSS hoặc JavaScript tải chậm.

Bài này hướng dẫn cách **chọn phần tử đúng, giữ thứ tự focus hợp lý, bảo đảm chỉ báo focus rõ ràng, xử lý lỗi biểu mẫu và kiểm thử toàn bộ tác vụ không dùng chuột**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt liên kết điều hướng với nút thực hiện hành động, kể cả khi cả hai được CSS trình bày giống nhau.
2. Giải thích vai trò của `Tab`, `Shift+Tab`, `Enter`, `Space` và phím mũi tên trong các điều khiển HTML phổ biến.
3. Thiết kế **thứ tự focus** khớp với trình tự đọc và xử lý, không cần `tabindex` dương.
4. Tạo **chỉ báo focus nhìn thấy được**, kể cả khi trang có kiểu CSS tùy chỉnh, zoom hoặc hiển thị trên màn hình hẹp.
5. Dùng `<label>`, `for`, `id`, `<fieldset>` và `<legend>` để biểu mẫu dễ hiểu khi điều hướng bằng bàn phím hoặc công nghệ hỗ trợ.
6. Kiểm tra các trạng thái lỗi: trường bắt buộc, email sai định dạng, thông báo từ server và khả năng quay lại sửa.
7. Giải thích vì sao một `<div>` gắn `onclick` không tự tương đương nút HTML.
8. Xây dựng và kiểm tra một trang mẫu có liên kết, vùng bỏ qua điều hướng, form và nút submit, vẫn hữu ích khi không có JavaScript.
9. Lập bảng kết quả kiểm thử bằng bàn phím và xác định lỗi theo bước tái hiện cụ thể.

## 2. Quy tắc đầu tiên: chọn đúng phần tử HTML

Trình duyệt biết cách xử lý bàn phím dựa trên **loại điều khiển**. Một nút điều hướng được dựng bằng `<span>` với màu xanh không tự có hành vi của liên kết. Ngược lại, một `<a href>` dùng để mở menu bằng JavaScript không tự mang ngữ nghĩa nút chỉ vì trông giống nút.

| Ý định của người dùng | Phần tử nên dùng | Hành vi bàn phím thường gặp |
|---|---|---|
| Đi tới trang hoặc phần khác qua URL | `<a href="...">` | Tab đến liên kết; Enter để theo liên kết. |
| Gửi biểu mẫu | `<button type="submit">` | Tab đến nút; Enter/Space để kích hoạt. |
| Thực hiện tác vụ tại chỗ, không điều hướng | `<button type="button">` | Tab đến nút; Enter/Space để kích hoạt. |
| Nhập văn bản ngắn | `<input>` có `type` phù hợp | Tab đến ô; gõ và chỉnh sửa bằng phím. |
| Nhập nhiều dòng | `<textarea>` | Tab đến ô; Enter thông thường tạo dòng mới. |
| Chọn hoặc bỏ chọn một tùy chọn | `<input type="checkbox">` | Tab đến checkbox; Space để đổi trạng thái. |
| Chọn một trong nhiều tùy chọn cùng nhóm | `<input type="radio">` | Tab vào nhóm; phím mũi tên thường chuyển lựa chọn. |
| Chọn từ danh sách | `<select>` | Tab đến select; dùng phím chọn theo trình duyệt/hệ điều hành. |
| Hiện/ẩn thông tin bổ sung | `<details>` + `<summary>` | Tab tới summary; Enter/Space để mở hoặc đóng. |

Các phím cụ thể của select, radio và công nghệ hỗ trợ có thể khác theo môi trường. Đừng viết kiểm thử với giả định rằng một tổ hợp phím luôn giống nhau trong mọi trình duyệt. Hãy ghi lại **hành vi quan sát thực tế** và xác minh người dùng hoàn thành được nhiệm vụ.

### 2.1. Ngữ nghĩa khác với hình thức

Hai đoạn mã sau có thể được CSS làm cho trông giống nhau:

```html
<a href="/bai-hoc/html">Mở bài học HTML</a>

<button type="button">Hiển thị lời giải</button>
```

Nhưng vai trò khác nhau:

- Liên kết có `href` **đưa người dùng tới một đích**; trình duyệt hỗ trợ mở tab mới, sao chép URL, xem địa chỉ và thao tác Enter.
- Nút **thực hiện hành động**; người dùng có thể dùng Enter hoặc Space và công nghệ hỗ trợ nhận diện đây là button.
- Không đổi `<button>` thành `<a href="#">` chỉ vì muốn áp dụng một kiểu CSS. Liên kết `href="#"` có thể thay đổi fragment hoặc vị trí cuộn mà không biểu đạt hành động mong muốn.

Một nguyên tắc thiết kế dễ nhớ: **đi đâu → `a`; làm gì → `button`**. Khi một hành động vừa thay đổi dữ liệu vừa đưa tới trang kết quả, nút submit bên trong form thường phù hợp hơn liên kết GET giả làm nút.

## 3. Liên kết có thể dùng bằng bàn phím

### 3.1. Dùng `<a href>` thực sự

```html
<nav aria-label="Điều hướng khóa học">
  <a href="/khoa-hoc/html">Giới thiệu HTML</a>
  <a href="/khoa-hoc/html/bai-tap">Danh sách bài tập</a>
  <a href="#lien-he">Đến phần liên hệ</a>
</nav>
```

Người dùng có thể:

1. Nhấn `Tab` đến từng liên kết theo thứ tự hợp lý.
2. Nhấn `Enter` để điều hướng.
3. Dùng `Shift+Tab` để quay về liên kết trước.
4. Với liên kết fragment, chuyển đến nội dung có `id` tương ứng.

Trình duyệt và công nghệ hỗ trợ có thể xử lý focus sau khi điều hướng fragment khác nhau theo điều kiện cụ thể. Khi liên kết “Bỏ qua điều hướng” phải chuyển focus đến vùng nội dung chính, hãy đặt đích có thể focus theo thiết kế phù hợp và **kiểm tra thực tế**.

### 3.2. `<a>` không có `href` không phải liên kết điều hướng đầy đủ

```html
<!-- Không phù hợp nếu mục đích là điều hướng -->
<a onclick="openLesson()">Mở bài học</a>

<!-- Phù hợp khi có URL thật -->
<a href="/bai-hoc/html">Mở bài học HTML</a>
```

Một phần tử a không có `href` không có đầy đủ ngữ nghĩa và hành vi focus/điều hướng của hyperlink. Nếu cần thực hiện một hành động không có URL, hãy dùng `<button type="button">` cùng logic hành động; nếu cần điều hướng, cung cấp `href` thật.

### 3.3. Tên liên kết cần cho biết đích đến

```html
<!-- Kém rõ khi có nhiều liên kết giống nhau -->
<p>Học về biểu mẫu. <a href="/bieu-mau">Xem thêm</a></p>
<p>Học về bảng. <a href="/bang">Xem thêm</a></p>

<!-- Dễ phân biệt hơn -->
<p><a href="/bieu-mau">Mở bài học biểu mẫu HTML</a></p>
<p><a href="/bang">Mở bài học bảng dữ liệu HTML</a></p>
```

Người dùng trình đọc màn hình có thể duyệt **danh sách liên kết** tách khỏi đoạn văn xung quanh. Hai liên kết đều tên “Xem thêm” có thể khó phân biệt; tên đích cụ thể hữu ích cho cả người dùng bàn phím và công nghệ hỗ trợ.

### 3.4. Liên kết mở ngữ cảnh mới

```html
<a href="/tai-lieu/html"
   target="_blank"
   rel="noopener">
  Mở tài liệu HTML (tab mới)
</a>
```

Nếu thiết kế thật sự cần mở tab/cửa sổ mới, nên **thông báo trước trong tên hoặc văn bản gần liên kết**, vì đổi ngữ cảnh bất ngờ có thể làm người dùng mất phương hướng. Đừng mặc định mở tab mới chỉ để gây cảm giác ứng dụng “hiện đại”.

## 4. Nút có thể dùng bằng bàn phím

### 4.1. Dùng `<button>` cho hành động

```html
<button type="button" id="hien-goi-y">
  Hiển thị gợi ý
</button>
<p id="goi-y" hidden>
  Hãy bắt đầu bằng phần tử label và input có id duy nhất.
</p>

<script>
  const button = document.getElementById("hien-goi-y");
  const hint = document.getElementById("goi-y");

  button.addEventListener("click", () => {
    hint.hidden = !hint.hidden;
    button.textContent = hint.hidden
      ? "Hiển thị gợi ý"
      : "Ẩn gợi ý";
    button.setAttribute("aria-expanded", String(!hint.hidden));
  });

  button.setAttribute("aria-controls", "goi-y");
  button.setAttribute("aria-expanded", "false");
</script>
```

Với `<button>` gốc, sự kiện `click` cũng thường được trình duyệt phát khi người dùng kích hoạt **bằng bàn phím**. Bạn không cần tự viết thêm một `keydown` cho Enter và Space để bắt chước việc click.

Ví dụ trên minh họa một hành động cần JavaScript. Nếu chỉ muốn hiện/ẩn **một đoạn nội dung bổ sung**, cân nhắc dùng `<details>`/`<summary>` native để không phụ thuộc JS:

```html
<details>
  <summary>Gợi ý gắn nhãn cho ô nhập</summary>
  <p>Đặt for trên label khớp với id của input.</p>
</details>
```

### 4.2. Chọn đúng `type` của nút bên trong form

```html
<form action="/dang-ky" method="post">
  <label for="ho-ten">Họ và tên</label>
  <input id="ho-ten" name="fullName" required>

  <button type="submit">Gửi đăng ký</button>
  <button type="button" id="huong-dan">Xem hướng dẫn</button>
</form>
```

Trong form, `<button>` không khai báo `type` thường mặc định là **submit**. Điều này có thể khiến một nút “Xem hướng dẫn” **vô tình gửi biểu mẫu** nếu người viết chỉ chú ý đến CSS và sự kiện click.

Hãy ghi `type="submit"` cho nút gửi, `type="button"` cho hành động khác, và chỉ dùng `type="reset"` khi người dùng thực sự cần xóa dữ liệu. Nút reset có nguy cơ làm mất công sức nhập liệu; không đặt cạnh nút submit mà không có lý do rõ ràng.

### 4.3. Không thay nút gốc bằng một phần tử giả nút

```html
<!-- Sai về mục đích: không tự focus hay kích hoạt bằng phím -->
<div class="nut" onclick="saveData()">Lưu dữ liệu</div>

<!-- Nên dùng -->
<button type="button" id="luu-du-lieu">Lưu dữ liệu</button>
```

Một `<div>` có `onclick` vẫn thiếu ngữ nghĩa button, khả năng focus mặc định và quy tắc kích hoạt bàn phím. Thêm `role="button"` chỉ cung cấp **thông tin vai trò** cho công nghệ hỗ trợ; nó **không tự tạo** sự kiện Enter/Space, thứ tự focus hoặc trạng thái disabled.

Trong trường hợp rất đặc biệt phải xây dựng widget tùy chỉnh, cần xử lý focus, tương tác phím, tên truy cập, trạng thái và kiểm thử công nghệ hỗ trợ. Với hành động thông thường, `<button>` đơn giản và đáng tin cậy hơn nhiều.

### 4.4. Nút chỉ có biểu tượng vẫn cần tên

```html
<button type="button" aria-label="Đóng bảng hướng dẫn">
  <span aria-hidden="true">×</span>
</button>
```

Nếu nút chỉ có biểu tượng “×”, `aria-label` có thể cung cấp tên hành động. `aria-hidden="true"` trên ký hiệu chỉ tránh công bố ký tự trang trí; không làm mất tên nút từ aria-label.

Tuy nhiên, với hành động quan trọng, **nút có văn bản nhìn thấy** như “Đóng hướng dẫn” thường dễ hiểu hơn cho nhiều nhóm người dùng. Không dùng tên chung “Nhấn vào đây” hay chỉ biểu tượng khi người dùng khó đoán kết quả.

## 5. Thứ tự focus và `tabindex`

**Focus** là điều khiển hoặc phần tử đang nhận tương tác bàn phím. Khi nhấn `Tab`, trình duyệt chuyển focus theo quy tắc điều hướng tuần tự. Một tài liệu tốt có **thứ tự DOM hợp lý**, vì thứ tự này ảnh hưởng tới thứ tự đọc và hành trình bàn phím.

### 5.1. Ví dụ thứ tự tự nhiên

```html
<main>
  <h1>Đăng ký học HTML</h1>

  <p><a href="#dang-ky">Đến biểu mẫu đăng ký</a></p>

  <form id="dang-ky" action="/dang-ky" method="post">
    <label for="ten">Họ và tên</label>
    <input id="ten" name="fullName">

    <label for="email">Email</label>
    <input id="email" name="email" type="email">

    <button type="submit">Gửi đăng ký</button>
  </form>
</main>
```

Hành trình Tab thông thường đi từ **liên kết → ô tên → ô email → nút Gửi**, không phải đi vào các label vì label không mặc định là điểm focus độc lập. Nhãn vẫn hoạt động khi nhấp vào văn bản và được kết nối với điều khiển để công nghệ hỗ trợ biết tên trường.

Đừng dùng CSS đổi vị trí các điều khiển theo cách làm **thứ tự nhìn thấy** khác hoàn toàn thứ tự DOM. Người dùng bàn phím có thể nhìn thấy focus nhảy qua lại giữa hai cột dù họ đang nhấn Tab tuần tự.

### 5.2. Phân biệt `tabindex="0"`, `-1` và số dương

| Giá trị | Ý nghĩa thường gặp | Cách dùng |
|---|---|---|
| Không khai báo `tabindex` | Dựa vào quy tắc focus native của phần tử. | **Ưu tiên** cho a có href, button, input, select, textarea. |
| `tabindex="0"` | Cho phần tử đủ điều kiện tham gia thứ tự focus tuần tự. | Chỉ dùng khi có nhu cầu thật; không biến div thành nút đầy đủ. |
| `tabindex="-1"` | Thường loại khỏi thứ tự Tab nhưng vẫn có thể focus bằng mã hoặc một số cơ chế điều hướng. | Đích tóm tắt lỗi, vùng main nhận focus theo thiết kế. |
| `tabindex="1"` hoặc số dương | Can thiệp ưu tiên trong thứ tự Tab. | **Tránh** vì dễ làm thứ tự khác DOM và khó bảo trì. |

Một lỗi thường gặp:

```html
<!-- Tránh sắp Tab thủ công bằng giá trị dương -->
<input tabindex="3" name="fullName">
<input tabindex="1" name="email">
<button tabindex="2">Gửi</button>
```

Thứ tự focus có thể không khớp trình tự từ trên xuống trong trang; khi thêm trường mới, lập trình viên lại phải sửa nhiều số. Cách tốt hơn là **sắp xếp HTML đúng thứ tự**, dùng phần tử native và không đặt tabindex dương.

### 5.3. `disabled` và `aria-disabled` không giống nhau

```html
<button type="submit" disabled>
  Gửi đăng ký
</button>
```

Một button có thuộc tính `disabled` native **không thể kích hoạt** và thông thường **không nhận focus bằng Tab**. Nếu người dùng không thể đến nút để biết lý do nút bị vô hiệu hóa, cần có hướng dẫn hoặc trạng thái khác **có thể tiếp cận**.

`aria-disabled="true"` chỉ truyền đạt trạng thái vô hiệu hóa cho công nghệ hỗ trợ trong những trường hợp phù hợp; nó **không tự chặn sự kiện click hoặc submit** và không tự loại phần tử khỏi thứ tự focus. Nếu chọn aria-disabled để giữ nút có thể focus, ứng dụng phải xử lý hành vi và trạng thái thật cẩn thận.

Đối với form đơn giản, thường không cần vô hiệu hóa nút submit cho đến khi mọi ô hợp lệ. Bạn có thể cho phép người dùng nhấn gửi rồi nhận **thông báo ràng buộc rõ ràng**; đừng tạo một nút bất hoạt mà không nói trường nào cần sửa.

### 5.4. Nội dung ẩn không nên còn nằm trong hành trình Tab

Nếu một panel bị ẩn thực sự, các nút hoặc liên kết bên trong không nên vẫn nhận focus theo Tab một cách khó hiểu.

```html
<div id="huong-dan-an" hidden>
  <a href="/huong-dan">Đọc hướng dẫn đầy đủ</a>
</div>
```

Thuộc tính `hidden` có ý nghĩa về trạng thái hiển thị của nội dung theo HTML. Với nội dung muốn vô hiệu hóa tạm trong cả một vùng, `inert` cũng có thể hữu ích khi phù hợp; đây là một cơ chế riêng và phải được kiểm thử trên các trình duyệt mục tiêu.

**Không** chỉ dùng `aria-hidden="true"` trên một vùng rồi giữ nguyên các phần tử con có thể focus: người dùng có thể đến một điều khiển mà công nghệ hỗ trợ không nhận diện đúng. `aria-hidden` không tự điều chỉnh thứ tự focus.

## 6. Chỉ báo focus phải nhìn thấy rõ

Một trang có thể **hỗ trợ Tab về mặt kỹ thuật** nhưng vẫn rất khó dùng nếu người dùng không thấy focus đang ở đâu.

### 6.1. Giữ dấu hiệu focus native hoặc tạo dấu hiệu tương đương

```css
a:focus-visible,
button:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible,
summary:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

`:focus-visible` hướng đến tình huống người dùng cần chỉ báo focus rõ ràng, thường bao gồm tương tác bàn phím. Trình duyệt quyết định khi nào áp dụng theo quy tắc của nó; đừng dùng các giả định cứng về mọi thao tác.

**Tránh**:

```css
/* Không phù hợp nếu không có dấu hiệu thay thế */
a:focus,
button:focus,
input:focus {
  outline: none;
}
```

Nếu một thiết kế muốn dùng viền, nền hoặc hiệu ứng khác thay outline, hãy bảo đảm nó vẫn đủ rõ trên các trạng thái, ở mức phóng to lớn, trên màn hình hẹp và với các chế độ màu khác nhau.

### 6.2. Tránh focus bị che

Kiểm thử khi trang có **header cố định**, thanh công cụ dính, modal hoặc vùng cuộn:

1. Tab đến một liên kết gần rìa vùng hiển thị.
2. Xác nhận nó không bị lớp phủ hoặc thanh header che kín.
3. Cuộn và dùng Shift+Tab quay lại.
4. Kiểm tra khi zoom cao và kích thước viewport nhỏ.

CSS có thể hỗ trợ:

```css
[id] {
  scroll-margin-top: 5rem;
}
```

Quy tắc này hữu ích trong một số bố cục có header cố định khi điều hướng fragment, nhưng **không tự sửa mọi lỗi che focus**. Kích thước header và hỗ trợ trình duyệt cần được kiểm tra trên giao diện thật.

### 6.3. Không chỉ dựa vào màu

Một nút chỉ đổi màu chữ từ xám sang xanh khi focus có thể khó phân biệt với trạng thái hover hoặc trạng thái disabled. Đường viền, vị trí và độ tương phản rõ ràng thường làm dấu hiệu dễ nhận biết hơn.

Các tiêu chí WCAG về **focus visible**, **focus appearance**, **focus not obscured** và khả năng thao tác bàn phím có phạm vi áp dụng khác nhau theo cấp độ. Khi đánh giá tuân thủ một phiên bản/level WCAG cụ thể, cần kiểm tra văn bản tiêu chí thực tế thay vì kết luận chỉ từ việc có thuộc tính `outline`.

## 7. Liên kết “Bỏ qua điều hướng” cho trang dài

Một trang có nhiều liên kết điều hướng ở đầu sẽ làm người dùng bàn phím phải nhấn Tab qua chúng mỗi lần chuyển trang. **Skip link** giúp chuyển trực tiếp đến nội dung chính.

```html
<a class="skip-link" href="#noi-dung-chinh">
  Bỏ qua điều hướng, đến nội dung chính
</a>

<header>
  <nav aria-label="Điều hướng chính">
    <a href="/trang-chu">Trang chủ</a>
    <a href="/khoa-hoc">Khóa học</a>
    <a href="/bai-tap">Bài tập</a>
  </nav>
</header>

<main id="noi-dung-chinh" tabindex="-1">
  <h1>Hướng dẫn biểu mẫu HTML</h1>
  <p>Nội dung chính bắt đầu tại đây.</p>
</main>
```

CSS cho skip link chỉ xuất hiện khi focus:

```css
.skip-link {
  position: absolute;
  left: 1rem;
  top: -10rem;
  z-index: 1000;
  padding: 0.75rem 1rem;
  background: #fff;
  color: #000;
  border: 2px solid currentColor;
}

.skip-link:focus,
.skip-link:focus-visible {
  top: 1rem;
}

#noi-dung-chinh:focus {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
```

Giải thích:

- Skip link là **liên kết thật** có `href` trỏ tới `id` của main.
- Nó xuất hiện sớm trong thứ tự Tab, trước các liên kết điều hướng lặp lại.
- `tabindex="-1"` trên main cho phép vùng này nhận focus trong những cơ chế điều hướng hoặc bằng script khi cần, nhưng không biến main thành một điểm Tab thường xuyên.
- Nên xác nhận sau khi nhấn Enter, người dùng **đến nội dung chính** và lần Tab tiếp theo có trình tự mong đợi. Xử lý focus khi điều hướng fragment có thể khác theo trình duyệt và công nghệ hỗ trợ.

Không dùng `href="#"` làm skip link khi đích thực sự là nội dung chính; hãy đặt fragment hợp lệ.

## 8. Biểu mẫu nhập liệu phải có nhãn và nhóm rõ nghĩa

Trên một form dài, người dùng bàn phím thường di chuyển nhanh qua từng trường. Nếu tên trường chỉ là placeholder bên trong input, sau khi nhập xong họ có thể khó biết mình đang sửa trường nào.

### 8.1. Gắn nhãn cho từng điều khiển

```html
<div class="field">
  <label for="email-lien-he">Email liên hệ</label>
  <input
    id="email-lien-he"
    name="contactEmail"
    type="email"
    autocomplete="email"
    placeholder="ten@vidu.vn"
    required>
</div>
```

`for="email-lien-he"` trên label phải trùng `id="email-lien-he"` của input. `id` phải duy nhất trong tài liệu.

Phân biệt:

| Thành phần | Mục đích | Không thay cho |
|---|---|---|
| `<label>` | Tên trường hiển thị và liên kết ngữ nghĩa. | Không thay dữ liệu nhập. |
| `id` | Định danh phần tử để label và API tham chiếu. | Không thay `name` gửi server. |
| `name` | Tên khóa dữ liệu khi gửi form. | Không phải tên truy cập của trường. |
| `placeholder` | Ví dụ ngắn có thể biến mất khi nhập. | **Không thay label**. |
| `autocomplete` | Gợi ý mục đích dữ liệu cho tự điền. | Không xác thực dữ liệu. |
| `required` | Ràng buộc bắt buộc ở trình duyệt khi áp dụng. | Không mô tả rõ toàn bộ quy tắc nhập. |

### 8.2. Nhóm radio cần `fieldset` và `legend`

```html
<fieldset>
  <legend>Hình thức tham gia (bắt buộc)</legend>

  <div>
    <input id="hoc-online"
           type="radio"
           name="studyMode"
           value="online"
           required>
    <label for="hoc-online">Trực tuyến</label>
  </div>

  <div>
    <input id="hoc-offline"
           type="radio"
           name="studyMode"
           value="onsite">
    <label for="hoc-offline">Trực tiếp</label>
  </div>
</fieldset>
```

Hai radio có `name` chung nên thuộc cùng nhóm **lựa chọn loại trừ nhau**, nhưng có `id` riêng để nhận nhãn riêng. `legend` nói rõ **câu hỏi chung** của nhóm. Trong HTML, việc có radio bắt buộc cùng nhóm khiến nhóm cần được chọn một giá trị hợp lệ trước khi submit theo ràng buộc native.

Về bàn phím, người dùng thường Tab vào nhóm và dùng các phím mũi tên để di chuyển lựa chọn; thao tác cụ thể phụ thuộc trình duyệt/hệ điều hành. Không kỳ vọng mỗi radio luôn là một điểm Tab độc lập giống một ô text.

### 8.3. Checkbox thường được đổi trạng thái bằng Space

```html
<div>
  <input
    id="nhan-ban-tin"
    name="newsletter"
    type="checkbox"
    value="yes">
  <label for="nhan-ban-tin">
    Tôi muốn nhận thông tin về các bài học mới
  </label>
</div>
```

Người dùng có thể focus checkbox bằng bàn phím và nhấn `Space` để đổi trạng thái. Nhãn viết rõ ý nghĩa lựa chọn, không chỉ ghi “Có” hoặc “Đồng ý” mà thiếu câu hỏi.

Nếu checkbox không bắt buộc, đừng thêm `required` chỉ vì muốn người dùng đọc lời nhắn. Với lựa chọn đồng ý có ý nghĩa pháp lý hoặc nghiệp vụ, cần thiết kế câu chữ và cơ chế đồng thuận phù hợp.

### 8.4. Select, textarea và input file

```html
<label for="chu-de">Chủ đề cần hỗ trợ</label>
<select id="chu-de" name="topic">
  <option value="html">Cấu trúc HTML</option>
  <option value="forms">Biểu mẫu</option>
  <option value="tables">Bảng dữ liệu</option>
</select>

<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="note" rows="4"></textarea>

<label for="tep">Tệp minh họa</label>
<input id="tep" name="attachment" type="file">
```

Đây đều là **điều khiển native** có quy tắc bàn phím do trình duyệt cung cấp. Với `<textarea>`, Enter thông thường tạo dòng mới thay vì submit. Với file input, giao diện chọn tệp phụ thuộc hệ điều hành và các chính sách bảo mật; không thay bằng một ô chỉ phản hồi chuột.

Nếu thực sự cần gửi nội dung tệp, form phải có cấu hình phù hợp như POST và `multipart/form-data`; chỉ khai báo file input chưa đủ để server nhận tệp đúng cách.

### 8.5. Mô tả bổ sung qua `aria-describedby`

```html
<label for="ma-hoc-vien">Mã học viên</label>
<input
  id="ma-hoc-vien"
  name="studentCode"
  type="text"
  aria-describedby="meo-ma">
<p id="meo-ma">
  Dùng mã được cấp trong email đăng ký, ví dụ HV-2048.
</p>
```

Tên trường đến từ label; hướng dẫn được giữ bên ngoài vùng nhập và liên kết như **mô tả**, không phải tên thay thế. Người dùng bàn phím, trình đọc màn hình và người cần xem lại dữ liệu đều có cơ hội hiểu quy tắc nhập.

## 9. Xác thực và thông báo lỗi cũng phải truy cập được bằng bàn phím

Một form có thể nhập và submit bằng bàn phím nhưng vẫn **không hoàn thành được** nếu thông báo lỗi chỉ xuất hiện ở một chỗ không thể tìm hoặc focus bị mất khi trang thay đổi.

### 9.1. Kiểm tra ràng buộc HTML native

```html
<form action="/dang-ky" method="post">
  <label for="email-dang-ky">Email (bắt buộc)</label>
  <input
    id="email-dang-ky"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Khi người dùng kích hoạt nút submit:

1. Trình duyệt kiểm tra các ràng buộc native như `required` và `type="email"`.
2. Nếu dữ liệu không hợp lệ, trình duyệt thông thường **ngăn lần submit** và có thể chuyển focus đến điều khiển cần sửa.
3. Nội dung và hình thức thông báo native **khác nhau theo trình duyệt/ngôn ngữ**.
4. Nếu dữ liệu hợp lệ, trình duyệt gửi request đến endpoint; **server vẫn phải xác thực lại**.

Đừng dựa vào chỉ một màu viền đỏ để giải thích lỗi. Người dùng phải biết **điều gì sai và sửa thế nào**.

### 9.2. Trường hợp server trả lỗi

Giả sử server phản hồi rằng email đã được sử dụng. Một **trang HTML lỗi do server dựng** có thể có:

```html
<main>
  <h1>Đăng ký buổi học</h1>

  <section aria-labelledby="loi-dang-ky">
    <h2 id="loi-dang-ky">Có 1 lỗi cần sửa</h2>
    <ul>
      <li>
        <a href="#email-bi-loi">
          Email này đã được đăng ký; hãy dùng địa chỉ khác.
        </a>
      </li>
    </ul>
  </section>

  <form action="/dang-ky" method="post">
    <label for="email-bi-loi">Email (bắt buộc)</label>
    <input
      id="email-bi-loi"
      name="email"
      type="email"
      value="an@example.org"
      aria-invalid="true"
      aria-describedby="thong-bao-email"
      required>

    <p id="thong-bao-email">
      Email này đã được đăng ký. Hãy dùng địa chỉ khác.
    </p>

    <button type="submit">Gửi lại đăng ký</button>
  </form>
</main>
```

Lưu ý:

- Tóm tắt lỗi là **văn bản thật**, có liên kết đến trường cần sửa.
- `aria-invalid="true"` thể hiện trạng thái lỗi sau khi server đã xác định giá trị sai; nó **không tự kiểm tra** dữ liệu.
- `aria-describedby` nối thông báo lỗi với ô email.
- Giá trị người dùng đã nhập được giữ lại để dễ sửa; ví dụ dùng dữ liệu **giả định**.
- Khi tạo HTML trên server từ dữ liệu người dùng, phải **escape/encode phù hợp** để tránh chèn HTML/script độc hại.
- Nếu form có nhiều trường khác, trang lỗi cần giữ những giá trị có thể giữ an toàn và không buộc người dùng nhập lại mọi thứ. Không điền lại mật khẩu hoặc mã xác thực vào HTML phản hồi.

Đây là **một trang lỗi độc lập**, không phải đoạn mã cần chèn thêm vào form thành công chưa thay đổi.

### 9.3. Thông báo lỗi được thêm động

Nếu dùng JavaScript để chèn lỗi sau khi submit mà **không tải lại trang**:

- Cần hiển thị thông điệp cụ thể và liên kết với trường.
- Có thể quản lý focus đến **tóm tắt lỗi** hoặc một vùng thông báo phù hợp.
- Không tùy tiện chuyển focus ở mọi lần gõ phím: điều đó có thể làm mất ngữ cảnh nhập.
- Nếu dùng `role="alert"` hoặc `aria-live`, hãy tránh nhiều thông báo lặp và kiểm tra thực tế với trình đọc màn hình.
- Khi sửa đúng, ứng dụng cần cập nhật trạng thái lỗi và nội dung mô tả.

Một ví dụ chuyển focus có chủ đích sau khi phát hiện lỗi của nhiều trường:

```html
<h2 id="tom-tat-loi" tabindex="-1">Có lỗi cần sửa</h2>
```
```js
const summary = document.getElementById("tom-tat-loi");

// Chỉ gọi sau khi thực sự tổng hợp lỗi và cập nhật nội dung tương ứng:
summary.focus();
```

`tabindex="-1"` hỗ trợ focus theo chương trình mà không thêm heading vào thứ tự Tab thông thường. Đừng sử dụng nó để thay thế việc liên kết lỗi với các trường.

### 9.4. Không vô hiệu hóa submit vô thời hạn

Một số ứng dụng vô hiệu hóa nút submit trong lúc gửi để tránh bấm nhiều lần. Điều đó phải có **trạng thái rõ ràng** và phương án phục hồi nếu lỗi mạng. Khi nút bị disabled, nó thường bị loại khỏi thứ tự Tab và focus có thể thay đổi; người dùng cần biết đang xử lý điều gì.

Nếu phản hồi bị mất, không tự khẳng định POST chắc chắn chưa xử lý. Cần cân nhắc **nguy cơ gửi trùng** và cơ chế xác minh/idempotency ở server, đặc biệt với tác vụ có hậu quả. Đừng giữ nút bị khóa mãi khi request lỗi.

## 10. Khi nào cần JavaScript và khi nào không?

Mục tiêu của WEB_HTML là **HTML có ý nghĩa và dùng được trước khi tính đến script**.

### 10.1. Những việc thường không cần JavaScript

- Điều hướng qua `<a href>`.
- Kích hoạt `<button type="submit">` để gửi form native.
- Nhập dữ liệu bằng input/textarea/select.
- Chọn radio, checkbox, tệp.
- Mở/đóng `<details>` qua `<summary>`.
- Kiểm tra một số ràng buộc nhập như `required` và `type="email"`.

Khi dùng thành phần gốc, trình duyệt cung cấp nhiều tương tác và tên vai trò cho công nghệ hỗ trợ. Việc thêm `role`/`tabindex`/handler phím không cần thiết có thể làm tình hình phức tạp hơn.

### 10.2. Khi phải có hành động tùy chỉnh

Ví dụ nút **“Sao chép liên kết”** có thể cần JavaScript, vì đó không phải hành vi HTML tự thực hiện:

```html
<p id="sao-chep-status" role="status"></p>
<button type="button" id="sao-chep">
  Sao chép liên kết bài học
</button>

<script>
  const copyButton = document.getElementById("sao-chep");
  const status = document.getElementById("sao-chep-status");

  copyButton.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(
        new URL("/bai-hoc/html", location.origin).href
      );
      status.textContent = "Đã sao chép liên kết bài học.";
    } catch {
      status.textContent =
        "Không sao chép được. Hãy mở liên kết và sao chép địa chỉ.";
    }
  });
</script>
```

Nút `<button>` vẫn dùng Enter/Space native; script chỉ thực hiện tác vụ sao chép và cập nhật thông báo. API Clipboard phụ thuộc quyền và ngữ cảnh an toàn của môi trường; không được giả định thao tác luôn thành công.

Đối với tính năng **cần thiết để hoàn thành tác vụ**, hãy cân nhắc phương án dự phòng nếu script không tải. Chẳng hạn, nếu người dùng có thể **mở liên kết HTML thật** thì vẫn có một cách truy cập bài học ngay cả khi nút sao chép không hoạt động.

### 10.3. Đừng tự chặn form native rồi không xử lý lỗi

```js
// Mẫu dễ gây lỗi nếu không triển khai đầy đủ:
form.addEventListener("submit", event => {
  event.preventDefault();
  // Nếu logic mạng sau đây thất bại mà không có dự phòng,
  // người dùng không còn cách submit native.
});
```

Một biểu mẫu có `action` và `method` phù hợp có thể được server xử lý **không phụ thuộc JavaScript**. Nếu ứng dụng chuyển sang `fetch()`, phải kiểm tra cả lỗi mạng, lỗi HTTP, xác thực server, trạng thái đang gửi, focus, giữ dữ liệu và khả năng thử lại an toàn.

## 11. Ví dụ hoàn chỉnh: trang khóa học có điều hướng và biểu mẫu dùng bằng bàn phím

Ví dụ tự chứa sau sử dụng **liên kết thật**, **skip link**, **nhãn form**, **radio**, **checkbox**, **select**, **textarea** và **nút submit**. Không cần JavaScript cho thao tác chính.

Các đường dẫn `/khoa-hoc/html`, `/bai-tap` và `/dang-ky` là **URL minh họa**. Để trang hoạt động trong ứng dụng thật, server phải triển khai chúng.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký học HTML bằng bàn phím</title>
  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      margin: 0;
      color: #172033;
      background: #fff;
    }

    .skip-link {
      position: absolute;
      left: 1rem;
      top: -8rem;
      padding: 0.75rem 1rem;
      z-index: 10;
      color: #000;
      background: #fff;
      border: 2px solid currentColor;
    }

    .skip-link:focus {
      top: 1rem;
    }

    header, main, footer {
      max-width: 44rem;
      margin-inline: auto;
      padding: 1rem;
    }

    nav {
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
    }

    .field {
      margin-block: 1rem;
    }

    .field > label {
      display: block;
      margin-block-end: 0.35rem;
      font-weight: 600;
    }

    input:not([type="radio"]):not([type="checkbox"]),
    select, textarea {
      box-sizing: border-box;
      display: block;
      width: 100%;
      max-width: 100%;
      padding: 0.65rem;
      font: inherit;
    }

    fieldset {
      margin-block: 1rem;
    }

    button {
      padding: 0.65rem 1.2rem;
      font: inherit;
      cursor: pointer;
    }

    a:focus-visible,
    button:focus-visible,
    input:focus-visible,
    select:focus-visible,
    textarea:focus-visible,
    #noi-dung-chinh:focus {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    .help {
      margin-block: 0.4rem;
    }
  </style>
</head>
<body>
  <a href="#noi-dung-chinh" class="skip-link">
    Bỏ qua điều hướng, đến nội dung chính
  </a>

  <header>
    <nav aria-label="Điều hướng khóa học">
      <a href="/khoa-hoc/html">Giới thiệu HTML</a>
      <a href="/bai-tap">Danh sách bài tập</a>
      <a href="#dang-ky">Đến biểu mẫu đăng ký</a>
    </nav>
  </header>

  <main id="noi-dung-chinh" tabindex="-1">
    <h1>Đăng ký buổi thực hành HTML</h1>
    <p>
      Hoàn thành các trường ghi “bắt buộc”,
      sau đó dùng nút Gửi đăng ký.
    </p>

    <section aria-labelledby="huong-dan-heading">
      <h2 id="huong-dan-heading">Hướng dẫn sử dụng bàn phím</h2>
      <p>
        Dùng Tab và Shift+Tab để chuyển qua điều khiển.
        Nút thường được kích hoạt bằng Enter hoặc Space.
        Checkbox được chọn hoặc bỏ chọn bằng Space.
      </p>
    </section>

    <section aria-labelledby="dang-ky-heading">
      <h2 id="dang-ky-heading">Biểu mẫu đăng ký</h2>

      <form id="dang-ky"
            action="/dang-ky"
            method="post">

        <div class="field">
          <label for="full-name">Họ và tên (bắt buộc)</label>
          <input
            id="full-name"
            name="fullName"
            type="text"
            autocomplete="name"
            required>
        </div>

        <div class="field">
          <label for="email">Email liên hệ (bắt buộc)</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            aria-describedby="email-help"
            required>
          <p id="email-help" class="help">
            Thông tin xác nhận sẽ gửi tới địa chỉ này.
          </p>
        </div>

        <div class="field">
          <label for="topic">Chủ đề quan tâm</label>
          <select id="topic" name="topic">
            <option value="semantics">HTML ngữ nghĩa</option>
            <option value="forms">Biểu mẫu HTML</option>
            <option value="accessibility">Khả năng tiếp cận</option>
          </select>
        </div>

        <fieldset>
          <legend>Hình thức tham gia (bắt buộc)</legend>

          <div>
            <input
              id="attend-online"
              name="attendance"
              type="radio"
              value="online"
              required>
            <label for="attend-online">Trực tuyến</label>
          </div>

          <div>
            <input
              id="attend-onsite"
              name="attendance"
              type="radio"
              value="onsite">
            <label for="attend-onsite">Trực tiếp</label>
          </div>
        </fieldset>

        <div class="field">
          <label for="question">Câu hỏi trước buổi học</label>
          <textarea
            id="question"
            name="question"
            rows="4"
            aria-describedby="question-help"></textarea>
          <p id="question-help" class="help">
            Có thể để trống. Không gửi mật khẩu
            hoặc mã xác thực.
          </p>
        </div>

        <div class="field">
          <input
            id="newsletter"
            name="newsletter"
            type="checkbox"
            value="yes">
          <label for="newsletter">
            Tôi muốn nhận thông báo về các bài học mới
          </label>
        </div>

        <button type="submit">Gửi đăng ký</button>
      </form>
    </section>

    <section aria-labelledby="them-thong-tin-heading">
      <h2 id="them-thong-tin-heading">Thông tin bổ sung</h2>
      <details>
        <summary>Cách kiểm tra thứ tự Tab trong biểu mẫu</summary>
        <p>
          Bắt đầu ở đầu trang, chỉ dùng bàn phím
          để di chuyển qua mọi điều khiển và ghi lại thứ tự.
        </p>
      </details>
    </section>
  </main>

  <footer>
    <p>Ví dụ học tập về HTML và khả năng tiếp cận.</p>
  </footer>
</body>
</html>
```

### 11.1. Vì sao ví dụ này có thể dùng mà không cần JavaScript?

- Liên kết điều hướng và fragment dùng `href` thật, có khả năng hoạt động native.
- Skip link có đích main rõ ràng và nhận focus theo thiết kế.
- Input/select/textarea/radio/checkbox là điều khiển HTML chuẩn.
- Các trường có label, nhóm radio có legend, mô tả dài có `aria-describedby`.
- Nút `type="submit"` dùng form `action` và `method` thay vì phải gọi `fetch` mới gửi được.
- `<details>`/`<summary>` có hành vi mở/đóng native.
- Nếu CSS không tải, trang vẫn giữ tiêu đề, liên kết, form và trình tự nội dung.
- Việc nhận và lưu đăng ký **phụ thuộc endpoint server**; HTML không tự tạo dịch vụ lưu dữ liệu.

### 11.2. Thứ tự focus dự kiến

Với trình duyệt desktop thông thường:

1. Skip link.
2. Ba liên kết điều hướng.
3. Ô họ và tên.
4. Ô email.
5. Select chủ đề.
6. Nhóm radio hình thức tham gia (theo cơ chế điều hướng của trình duyệt).
7. Textarea câu hỏi.
8. Checkbox nhận thông báo.
9. Nút Gửi đăng ký.
10. Summary của phần thông tin bổ sung.

Điểm đặc biệt: `<h1>`, `<h2>` và `<label>` bình thường **không** là các điểm Tab độc lập; tuy vậy, chúng vẫn quan trọng với cấu trúc đọc và tên điều khiển. Phần main có `tabindex="-1"` là đích focus của skip link, không phải điểm Tab tuần tự thông thường.

### 11.3. Cách thử lỗi ngay trên trang mẫu

- Bỏ trống họ tên rồi nhấn Gửi.
- Điền tên nhưng để trống email.
- Nhập email sai định dạng.
- Không chọn radio hình thức tham gia.
- Điền hợp lệ rồi nhấn Gửi; nếu server chưa có endpoint, bạn sẽ thấy kết quả điều hướng/lỗi HTTP tương ứng, **không phải bằng chứng form HTML bị lỗi**.
- Tắt CSS và JavaScript, thử lại điều hướng bằng bàn phím và biểu mẫu.
- Mở summary bằng Enter/Space, kiểm tra focus và nội dung bổ sung.

## 12. Quy trình kiểm thử thủ công theo từng bước

Đây là checklist có thể áp dụng cho một trang HTML bất kỳ.

### 12.1. Lượt một: chỉ dùng bàn phím

1. Tải lại trang ở đầu nội dung và **không dùng chuột**.
2. Dùng `Tab` đến từng liên kết, nút và trường nhập.
3. Với mỗi điểm focus, xác nhận **chỉ báo đang thấy rõ** và **thứ tự hợp lý**.
4. Kích hoạt liên kết bằng `Enter`.
5. Kích hoạt nút bằng `Enter` rồi thử `Space` khi phù hợp.
6. Với checkbox, radio và select, thực hiện thao tác chọn/bỏ chọn qua bàn phím.
7. Dùng `Shift+Tab` quay lại, xác nhận không bị kẹt.
8. Thử Enter từ một ô văn bản để kiểm tra **gửi ngầm định**, nhất là form có nhiều nút.
9. Kiểm tra skip link và fragment, xác nhận người dùng thật sự tới nội dung cần thiết.
10. Thử ở viewport nhỏ/zoom cao để tìm lỗi focus bị che, cuộn bất ngờ hoặc nội dung chồng lấp.

### 12.2. Lượt hai: tên, trạng thái và lỗi

1. Kiểm tra mỗi trường có label nhìn thấy; `for` trùng `id`.
2. Kiểm tra nút và liên kết có **tên phân biệt**, không lặp “Xem thêm” vô nghĩa.
3. Kiểm tra nhóm radio/checkbox có câu hỏi chung qua `fieldset`/`legend` khi cần.
4. Kiểm tra mô tả qua `aria-describedby`.
5. Bỏ trống trường bắt buộc và thử submit.
6. Nhập dữ liệu sai định dạng; xác nhận thông báo **có thể đọc, có thể sửa**.
7. Nếu server trả lỗi, kiểm tra tóm tắt lỗi, liên kết đến trường và bảo toàn dữ liệu.
8. Nếu giao diện cập nhật bằng JS, xác nhận trạng thái lỗi/thành công được công bố hợp lý, không làm mất focus.

### 12.3. Lượt ba: tình huống lỗi tải

1. Tắt JavaScript hoặc chặn script và tải lại trang.
2. Kiểm tra liên kết, nút submit và các điều khiển native còn dùng được không.
3. Tắt stylesheet hoặc làm CSS tải chậm; kiểm tra nội dung và thứ tự đọc.
4. Mô phỏng kết nối chậm trước khi gửi form.
5. Kiểm tra thông báo đang gửi, thành công và lỗi; **không báo thành công trước khi nhận xác nhận phù hợp**.
6. Thử kết nối đứt sau khi POST đã bắt đầu và đánh giá nguy cơ gửi lại trùng.
7. Xác nhận tài liệu vẫn có đường dẫn trợ giúp hoặc đường phục hồi nếu ứng dụng phụ thuộc mạng.

Không mặc định rằng HTML có thể **lưu offline** hay tự khôi phục POST. Những yêu cầu đó cần kiến trúc ứng dụng và kiểm tra server riêng.

## 13. Kiểm tra trong Developer Tools và Accessibility Tree

### 13.1. Kiểm tra điểm focus đang ở đâu

Trong Console:

```js
console.log("Phần tử đang focus:", document.activeElement);
console.log("Tên thẻ:", document.activeElement?.tagName);
console.log("ID:", document.activeElement?.id);
```

Nhấn Tab rồi chạy lại. Nếu focus “biến mất” khỏi vùng nhìn thấy, hãy kiểm tra phần tử đang được focus, CSS, vùng cuộn và các lớp phủ. `document.activeElement` chỉ phản ánh phần tử focus ở phạm vi tài liệu đang truy vấn; với **Shadow DOM**, có thể cần đi sâu vào `shadowRoot.activeElement` của thành phần để xác định điều khiển bên trong.

### 13.2. Tìm `tabindex` dương

```js
const positiveTabindex = [...document.querySelectorAll("[tabindex]")]
  .filter(element => element.tabIndex > 0);

console.log("Phần tử có tabindex dương:", positiveTabindex);
```

Kết quả rỗng là điều thường mong đợi với trang HTML đơn giản. Tuy nhiên, **không có tabindex dương chưa bảo đảm thứ tự focus tốt**: hãy kiểm tra thứ tự DOM và cách CSS trình bày.

### 13.3. Kiểm tra quan hệ label của input

```js
const email = document.getElementById("email");

console.log("Số label:", email.labels?.length);
console.log(
  "Văn bản nhãn:",
  [...(email.labels ?? [])].map(label => label.textContent.trim())
);
console.log("Bắt buộc?", email.required);
console.log("Hợp lệ?", email.checkValidity());
```

Với ví dụ mục 11, ô email có một label rõ nghĩa. `checkValidity()` giúp kiểm tra ràng buộc HTML nhưng **không** xác nhận email đã được server chấp nhận hoặc tài khoản tồn tại.

### 13.4. Kiểm tra cấu trúc truy cập

Trong Developer Tools → **Accessibility** (nếu trình duyệt hỗ trợ), xem:

- **Role:** link, button, textbox, combobox, radio, checkbox…
- **Name:** tên đến từ label/văn bản phù hợp.
- **State:** checked, required, disabled, invalid hoặc expanded tùy điều khiển.
- **Description:** mô tả liên kết khi có.
- **Focus:** phần tử nào đang thao tác, có tương ứng vị trí nhìn thấy không.

Cần kết hợp với **trình đọc màn hình thật** khi có điều kiện. Accessibility Tree cho thấy dữ liệu ngữ nghĩa mà trình duyệt cung cấp, nhưng không thay thế toàn bộ việc nghe và điều khiển trong môi trường thực.

### 13.5. Kiểm tra tự động chỉ là hỗ trợ

Công cụ kiểm tra tự động có thể phát hiện một số lỗi như thiếu label, aria không hợp lệ hoặc liên kết không có tên; tuy nhiên, nó **khó chứng minh đầy đủ** rằng thứ tự Tab hợp lý, focus không bị che hay một thao tác nhiều bước có thể hoàn thành chỉ bằng bàn phím.

Đừng kết luận “đạt khả năng tiếp cận” chỉ vì một công cụ trả số lỗi bằng 0. Hãy ghi kèm **kết quả thử thực tế**.

## 14. Lỗi phổ biến và hướng khắc phục

| Lỗi | Tác động | Cách sửa |
|---|---|---|
| Dùng `<div onclick>` làm nút | Không có hành vi bàn phím native và ngữ nghĩa button. | Dùng `<button type="button">`. |
| Dùng `<a>` không có `href` để điều hướng | Thiếu hành vi hyperlink hoàn chỉnh. | Thêm URL thật vào `href`. |
| Dùng `<a href="#">` cho hành động tại chỗ | Có thể thay đổi fragment/scroll, ngữ nghĩa sai. | Dùng button. |
| Dùng `<button>` không có `type` trong form | Có thể submit ngoài ý muốn. | Ghi `type="submit"` hoặc `type="button"` rõ ràng. |
| Chỉ có biểu tượng không có tên nút | Người dùng không biết hành động. | Có văn bản nhìn thấy hoặc accessible name phù hợp. |
| Nhiều liên kết đều ghi “Xem thêm” | Khó phân biệt khi duyệt danh sách liên kết. | Đặt tên mô tả đích cụ thể. |
| Chỉ điều khiển được bằng hover/chuột | Người dùng bàn phím không thực hiện được tác vụ. | Cung cấp thao tác keyboard, ưu tiên HTML native. |
| Đặt `tabindex` dương khắp trang | Thứ tự Tab mâu thuẫn DOM và khó bảo trì. | Sắp xếp DOM hợp lý, bỏ tabindex dương. |
| CSS đổi thứ tự trực quan các ô khác DOM | Focus nhảy khó đoán giữa các vùng. | Giữ trình tự trình bày nhất quán với DOM. |
| Xóa `outline` mà không có thay thế | Không biết focus ở đâu. | Giữ hoặc thay bằng dấu focus rõ ràng. |
| Header cố định che điểm focus | Điều khiển đang focus nằm ngoài vùng nhìn thấy. | Điều chỉnh bố cục/scroll và kiểm thử zoom. |
| Dùng `aria-hidden="true"` trên vùng còn điều khiển focusable | Có thể tạo focus vô hình với công nghệ hỗ trợ. | Quản lý trạng thái ẩn/inert đúng cơ chế. |
| Checkbox, radio thiếu label | Khó biết đang chọn điều gì. | Gắn label bằng for/id hoặc liên kết hợp lệ. |
| Nhóm radio thiếu `legend` | Người nghe không biết câu hỏi chung. | Dùng fieldset/legend. |
| Chỉ dùng placeholder để đặt tên input | Tên không ổn định và gợi ý biến mất khi nhập. | Thêm label nhìn thấy. |
| Chỉ báo lỗi bằng màu | Không biết nguyên nhân và cách sửa. | Thêm lỗi bằng chữ, liên kết với trường. |
| JavaScript luôn gọi `preventDefault()` trên submit | Form có thể không gửi được khi logic JS lỗi. | Giữ native submit hoặc hoàn thiện mọi nhánh xử lý. |
| Tuyên bố “Đã gửi thành công” ngay khi click | Có thể báo sai nếu mạng hoặc server lỗi. | Chỉ xác nhận khi có phản hồi phù hợp. |
| Xóa form khi request đang gửi | Người dùng mất dữ liệu khi lỗi. | Bảo toàn dữ liệu cho đến khi có kết quả đáng tin cậy. |
| Nút submit disabled mãi sau timeout | Người dùng không thể tiếp tục hoặc biết kết quả. | Cung cấp trạng thái/khôi phục, kiểm tra nguy cơ gửi trùng. |

## 15. Bài tập thực hành

### Bài 1 — Phân biệt liên kết và nút

Chọn phần tử thích hợp cho từng tình huống, rồi giải thích phím kích hoạt:

1. Mở trang bài học HTML theo URL `/bai-hoc/html`.
2. Gửi một form đăng ký tới server.
3. Hiện/ẩn một gợi ý trong cùng trang.
4. Đi tới phần “Liên hệ” trong cùng tài liệu.
5. Sao chép một đoạn văn bản bằng JavaScript.
6. Mở câu trả lời FAQ ngay bên dưới câu hỏi.

Yêu cầu: phân biệt `<a href>`, `<button>` và `<details>`/`<summary>` theo **hành vi**, không theo CSS.

### Bài 2 — Sửa phần tử giả nút

Đoạn HTML sau có nhiều vấn đề:

```html
<div class="menu-link" onclick="location.href='/bai-hoc/html'">
  Mở bài học
</div>

<span onclick="showHelp()">Trợ giúp</span>

<a onclick="submitForm()">Gửi</a>
```

Hãy:

1. Viết lại liên kết mở bài học thành HTML điều hướng native.
2. Thay “Trợ giúp” bằng phần tử phù hợp hoặc mẫu disclosure native nếu chỉ cần mở đoạn hướng dẫn.
3. Sửa thao tác Gửi thành nút submit thuộc form thích hợp.
4. Mô tả cách dùng Tab/Enter/Space sau khi sửa.

### Bài 3 — Kiểm tra thứ tự Tab và focus

Cho trang gồm skip link, ba liên kết điều hướng, một form có ô họ tên, email, radio hai lựa chọn, checkbox, nút submit và một `<summary>`.

Yêu cầu:

- Liệt kê thứ tự focus dự kiến trên môi trường desktop.
- Giải thích vì sao heading và label không phải điểm Tab độc lập.
- Viết CSS tạo chỉ báo `:focus-visible`.
- Trình bày cách kiểm tra focus có bị header cố định che hay không.
- Nêu lý do không dùng `tabindex="1"`, `2`, `3` để “chỉnh nhanh”.

### Bài 4 — Viết form có thể dùng bằng bàn phím

Tạo form POST `/dang-ky-khoa-hoc` gồm:

- Ô **Họ và tên** bắt buộc.
- Ô **Email liên hệ** bắt buộc, có `type="email"`.
- Nhóm radio **Hình thức học**: “Trực tuyến” và “Trực tiếp”, bắt buộc chọn một.
- Checkbox “Tôi muốn nhận thông báo khóa học” không bắt buộc.
- Nút “Gửi đăng ký”.

Yêu cầu: mọi điều khiển có nhãn và id riêng; radio cùng `name`; dùng `fieldset`/`legend`; kiểm thử bằng Tab/Space/phím mũi tên; mô tả điều gì xảy ra khi bỏ trống email.

### Bài 5 — Sửa giao diện lỗi biểu mẫu

Server trả về thông báo “Email này đã được đăng ký” sau khi người dùng điền form. Hãy thiết kế **trang lỗi** có:

1. Tóm tắt vấn đề gần đầu nội dung.
2. Liên kết đến ô email.
3. Label rõ nghĩa và giá trị email đã nhập được giữ lại.
4. `aria-invalid="true"` và `aria-describedby` phù hợp.
5. Nút “Gửi lại đăng ký” kích hoạt được bằng bàn phím.

Giải thích vì sao chỉ đổi viền đỏ của input là chưa đủ và vì sao server vẫn phải kiểm tra dữ liệu dù HTML có `required`.

### Bài 6 — Lập bảng kiểm thử thực tế

Dùng ví dụ ở mục 11 hoặc form bạn tự tạo. Lập bảng gồm ít nhất **tám kịch bản**:

- Tab từ đầu đến cuối.
- Shift+Tab trở về.
- Enter kích hoạt liên kết.
- Enter/Space kích hoạt nút.
- Space đổi checkbox.
- Phím mũi tên chọn radio.
- Gửi khi thiếu trường bắt buộc.
- Gửi thành công và nhận phản hồi từ server.
- Tắt JavaScript.
- Zoom cao hoặc màn hình nhỏ.

Mỗi dòng có: **bước thực hiện, kết quả mong đợi, kết quả quan sát, môi trường và kết luận**. Nếu chưa có server thật, ghi rõ **“chưa kiểm thử gửi thành công”** thay vì coi endpoint minh họa đã hoạt động.

### Bài 7 — Đánh giá khả năng phục hồi

Một form dùng JavaScript bắt submit, gọi `preventDefault()`, xóa dữ liệu ngay, vô hiệu hóa nút gửi và hiển thị “Đã lưu” trước khi server phản hồi. Hãy xác định ít nhất năm rủi ro đối với người dùng bàn phím hoặc người dùng mạng chậm, rồi đề xuất cách cải thiện.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) `<a href="/bai-hoc/html">`, Enter; (2) `<button type="submit">`, Enter/Space; (3) `<button type="button">` nếu cần logic JS, hoặc details/summary nếu chỉ hiện nội dung bổ sung; (4) `<a href="#lien-he">`, Enter; (5) button + JavaScript, Enter/Space; (6) details/summary, Enter/Space.

**Bài 2:** Có thể sửa như sau:

```html
<a href="/bai-hoc/html">Mở bài học HTML</a>

<details>
  <summary>Hướng dẫn sử dụng trang</summary>
  <p>Đọc và làm theo các bước trong bài học.</p>
</details>

<form action="/dang-ky" method="post">
  <button type="submit">Gửi đăng ký</button>
</form>
```

Liên kết dùng Enter; summary và nút dùng Enter/Space trong môi trường hỗ trợ. Nếu “Trợ giúp” cần hành động phức tạp khác, dùng `<button type="button">` với logic phù hợp thay vì span giả nút.

**Bài 3:** Thứ tự thường là skip link → ba liên kết → họ tên → email → nhóm radio → checkbox → submit → summary. Radio thường được điều hướng bên trong nhóm bằng phím mũi tên, không phải luôn là hai điểm Tab riêng. Heading/label cung cấp ngữ nghĩa và tên, không nhất thiết focus bằng Tab. CSS có thể dùng `:focus-visible { outline: 3px solid currentColor; outline-offset: 3px; }`. Không dùng tabindex dương vì phá thứ tự tự nhiên.

**Bài 4:** Một mẫu:

```html
<form action="/dang-ky-khoa-hoc" method="post">
  <label for="student-name">Họ và tên (bắt buộc)</label>
  <input id="student-name" name="fullName" required>

  <label for="student-email">Email (bắt buộc)</label>
  <input id="student-email" name="email" type="email" required>

  <fieldset>
    <legend>Hình thức học (bắt buộc)</legend>
    <input id="online" name="mode" type="radio" value="online" required>
    <label for="online">Trực tuyến</label>
    <input id="onsite" name="mode" type="radio" value="onsite">
    <label for="onsite">Trực tiếp</label>
  </fieldset>

  <input id="news" name="updates" type="checkbox" value="yes">
  <label for="news">Tôi muốn nhận thông báo khóa học</label>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Trình duyệt hỗ trợ ràng buộc sẽ không gửi nếu email bắt buộc rỗng; người dùng có thể nhận thông báo native và sửa bằng bàn phím. Server vẫn phải xác thực lại.

**Bài 5:** Một hướng triển khai:

```html
<section aria-labelledby="summary-title">
  <h2 id="summary-title">Có 1 lỗi cần sửa</h2>
  <p>
    <a href="#email-error">Email này đã được đăng ký.</a>
  </p>
</section>

<form action="/dang-ky" method="post">
  <label for="email-error">Email liên hệ</label>
  <input id="email-error"
         name="email"
         type="email"
         value="an@example.org"
         required
         aria-invalid="true"
         aria-describedby="email-message">
  <p id="email-message">
    Email đã được sử dụng; hãy nhập địa chỉ khác.
  </p>
  <button type="submit">Gửi lại đăng ký</button>
</form>
```

Thông báo bằng chữ giúp biết nguyên nhân, liên kết giúp đến trường; màu không đủ. Không sao chép nguyên văn dữ liệu không tin cậy từ request vào HTML mà thiếu escape phù hợp.

**Bài 6:** Không có bảng kết quả chung cho mọi môi trường. Ghi **trình duyệt/OS**, bước thử, kết quả quan sát và mức độ hoàn thành. Một kiểm thử endpoint chưa triển khai phải được đánh dấu chưa kiểm chứng, không ghi đạt.

**Bài 7:** Rủi ro gồm: mất dữ liệu trước xác nhận, thông báo thành công sai, nút disabled không được bật lại, focus không rõ, không xử lý lỗi mạng/HTTP, nguy cơ POST trùng và script lỗi làm mất submit native. Ưu tiên HTML form có action/method + server phản hồi; nếu dùng fetch, cần giữ dữ liệu, quản lý trạng thái/lỗi, có cơ chế phục hồi và kiểm thử bàn phím.

</details>

## 16. Ghi nhớ và tài liệu tham khảo

- **Liên kết dùng để điều hướng**, **nút dùng cho hành động**, **các điều khiển form native dùng cho nhập/chọn dữ liệu**. CSS không thay thế ngữ nghĩa hoặc hành vi bàn phím.
- Người dùng cần **Tab/Shift+Tab** qua các điểm focus hợp lý, kích hoạt link bằng **Enter**, nút bằng **Enter/Space** và thao tác đúng quy ước cho radio/checkbox/select.
- Ưu tiên **thứ tự DOM hợp lý**; tránh `tabindex` dương và tránh CSS trình bày đảo thứ tự tương tác.
- **Focus phải nhìn thấy** và không bị che. Không xóa `outline` nếu không có dấu hiệu thay thế đủ rõ.
- Có thể dùng **skip link** để đi qua vùng điều hướng lặp lại, nhất là trên trang dài.
- Mỗi điều khiển form cần **nhãn rõ nghĩa**, radio cần tên nhóm qua fieldset/legend khi phù hợp, hướng dẫn/lỗi có thể liên kết bằng `aria-describedby`.
- Thông báo lỗi phải có **văn bản, vị trí có thể tìm và cách sửa**, không chỉ màu. Kiểm tra server không được bỏ qua.
- Dùng HTML gốc để giữ khả năng hoạt động khi JavaScript tải chậm hoặc lỗi; nếu thêm JS, đừng làm mất đường submit, focus hoặc dữ liệu của người dùng.
- Kiểm thử thực tế bằng **bàn phím, Developer Tools, Accessibility Tree, thử zoom/tắt CSS/JS và tình huống mạng gián đoạn**; công cụ tự động chỉ hỗ trợ, không thay trải nghiệm người dùng.

Tài liệu tham khảo:

- [HTML Standard — Links](https://html.spec.whatwg.org/multipage/links.html)
- [HTML Standard — The button element](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element)
- [HTML Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html)
- [MDN — `<a>`: The Anchor element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a)
- [MDN — `<button>`: The Button element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button)
- [MDN — HTML tabindex global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex)
- [MDN — `:focus-visible`](https://developer.mozilla.org/en-US/docs/Web/CSS/:focus-visible)
- [W3C WAI — Keyboard compatibility](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html)
- [W3C WAI — Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html)
- [W3C WAI — Bypass Blocks](https://www.w3.org/WAI/WCAG22/Understanding/bypass-blocks.html)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Label in Name](https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html)
