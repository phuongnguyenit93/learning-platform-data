# `tabindex`, thứ tự focus và cách tránh giá trị dương

Trong chương **Thuộc tính toàn cục** của học phần **WEB_HTML**, `tabindex` là thuộc tính HTML tác động đến khả năng một phần tử nhận **focus** và tham gia thứ tự điều hướng bằng bàn phím. Hiểu đúng `tabindex` giúp xây dựng trang có ngữ nghĩa, dễ tiếp cận và thao tác được khi người dùng không sử dụng chuột. Đây cũng là một phần của mục tiêu xây dựng tài liệu HTML vẫn hữu ích khi CSS hoặc JavaScript tải chậm, bị tắt hay gặp lỗi.

Một nguyên tắc xuyên suốt: **ưu tiên cấu trúc HTML có nghĩa và thứ tự DOM hợp lý; chỉ dùng `tabindex` khi có nhu cầu cụ thể về focus**. Đặc biệt, không dùng các giá trị `tabindex` dương để “đánh số” thứ tự Tab.

Sau bài học, bạn có thể:

- Phân biệt *focus*, *thứ tự Tab* và *thứ tự đọc nội dung*.
- Giải thích ý nghĩa của `tabindex="-1"`, `tabindex="0"`, các giá trị dương và việc không khai báo `tabindex`.
- Nhận biết vì sao `tabindex` dương làm thứ tự bàn phím khó dự đoán, đặc biệt khi giao diện thay đổi.
- Thiết kế luồng focus dựa trên HTML ngữ nghĩa, thứ tự DOM, CSS và một lượng JavaScript vừa đủ.
- Kiểm thử luồng bàn phím trên trang tĩnh và khi nội dung động xuất hiện.

## 1. Focus là gì và người dùng di chuyển như thế nào?

**Focus** là trạng thái cho biết một phần tử đang là mục tiêu tương tác bằng bàn phím. Ví dụ, khi con trỏ nhập liệu nằm trong ô tìm kiếm, ô đó đang có focus. Người dùng có thể chuyển focus bằng chuột, thao tác chạm, bàn phím hoặc mã JavaScript tùy phần tử và trình duyệt.

Trên trình duyệt máy tính, một cách kiểm thử phổ biến là:

| Thao tác | Kết quả thường gặp |
| --- | --- |
| `Tab` | Di chuyển đến mục tiếp theo trong **thứ tự focus tuần tự** (sequential focus navigation). |
| `Shift + Tab` | Di chuyển ngược lại trong thứ tự đó. |
| `Enter` | Thường kích hoạt liên kết hoặc nút đang có focus. |
| `Space` | Thường kích hoạt nút, chọn hoặc bỏ chọn checkbox; hành vi tùy loại điều khiển. |
| Phím mũi tên | Có vai trò trong nhiều điều khiển gốc như nhóm radio, `<select>` và một số widget tùy chỉnh đã được xây dựng đúng. |

Lưu ý: cách bấm phím và thiết lập “Tab di chuyển đến những loại phần tử nào” có thể thay đổi theo hệ điều hành, trình duyệt hoặc cài đặt người dùng. Trên thiết bị cảm ứng, điều hướng bằng bàn phím ngoài hoặc công nghệ hỗ trợ cũng có thể có cách vận hành khác.

### Các phần tử tương tác gốc đã hỗ trợ focus

Khi dùng đúng mục đích, những phần tử sau thường tự tham gia điều hướng bằng Tab mà **không cần `tabindex`**:

```html
<a href="/khoa-hoc">Xem khóa học</a>
<button type="button">Xem thông tin</button>
<label for="email">Email</label>
<input id="email" name="email" type="email">
<select name="trinh-do" aria-label="Trình độ">
  <option value="co-ban">Cơ bản</option>
  <option value="nang-cao">Nâng cao</option>
</select>
<textarea aria-label="Ghi chú"></textarea>
```

Liên kết có `href`, nút và điều khiển biểu mẫu là những ví dụ điển hình. Chúng có ngữ nghĩa tương tác, khả năng nhận focus và hành vi bàn phím tích hợp. Một `<a>` **không có `href`** không phải là liên kết điều hướng thực sự và thường không tham gia thứ tự Tab theo cách liên kết thông thường.

Thẻ `<label>` trong ví dụ gắn nhãn cho `<input>`; nhãn không mặc nhiên là một điểm dừng Tab riêng. Ngoài ra, không phải mọi phần tử nhận focus bằng Tab: tiêu đề `<h2>` và đoạn `<p>` thông thường không cần focus vì người đọc có thể tiếp cận chúng qua cấu trúc tài liệu hoặc cách điều hướng của công nghệ hỗ trợ.

**Focus tuần tự không đồng nghĩa với thứ tự đọc bằng trình đọc màn hình.** Công nghệ hỗ trợ còn có các chế độ điều hướng theo tiêu đề, đoạn, landmark và DOM; việc gắn `tabindex` không sửa được một cấu trúc nội dung thiếu ngữ nghĩa.

## 2. `tabindex` là thuộc tính toàn cục

`tabindex` có thể đặt trên các phần tử HTML nói chung, nhưng điều đó **không biến chúng thành nút hay liên kết**. Thuộc tính này chủ yếu định hướng khả năng nhận focus và thứ tự Tab; hành vi kích hoạt, vai trò, tên truy cập được và tương tác bàn phím vẫn cần được xử lý bằng phần tử ngữ nghĩa phù hợp.

| Cách khai báo | Ý nghĩa chính | Khi nào dùng? |
| --- | --- | --- |
| Không khai báo `tabindex` | Trình duyệt áp dụng khả năng focus tự nhiên của phần tử. | **Lựa chọn mặc định tốt nhất** cho liên kết, nút, input và cấu trúc nội dung thường. |
| `tabindex="0"` | Đưa phần tử vào thứ tự focus tuần tự bình thường, theo vị trí trong cấu trúc điều hướng. | Khi một thành phần tùy chỉnh thực sự cần là điểm dừng Tab nhưng chưa có phần tử gốc phù hợp. |
| `tabindex="-1"` | Có thể nhận focus bằng mã hoặc cách điều hướng thích hợp, nhưng bị loại khỏi thứ tự Tab tuần tự thông thường. | Đích chuyển focus sau một hành động, như tiêu đề kết quả mới xuất hiện. |
| `tabindex="1"`, `"2"`, ... | Yêu cầu phần tử tham gia thứ tự ưu tiên dương, đứng trước các mục có thứ tự thường. | **Nên tránh** trong giao diện thực tế. |

Các giá trị của `tabindex` là số nguyên. Về cơ chế trình duyệt, giá trị âm nói chung biểu thị không tham gia điều hướng focus tuần tự; theo quy ước dễ hiểu và tương thích, hãy dùng **`-1`** thay vì các số âm tùy ý. Tương tự, không dùng giá trị dương rất lớn như một mẹo để “đẩy” phần tử về cuối; việc này càng làm logic khó kiểm soát.

### `tabindex="0"`: thêm điểm dừng Tab khi thực sự cần

```html
<div tabindex="0">
  Nội dung này nhận được focus bằng Tab.
</div>
```

`div` trên đã có thể nhận focus, nhưng **chưa có vai trò tương tác hoặc hành vi kích hoạt phù hợp**. Nếu đây chỉ là văn bản, việc thêm nó vào luồng Tab thường tạo một điểm dừng không cần thiết. Nếu định làm nút bấm, hãy đổi sang nút gốc:

```html
<button type="button">Xem chi tiết</button>
```

`<button>` đã hỗ trợ nhận focus, kích hoạt bằng phím thích hợp và được công nghệ hỗ trợ nhận diện như một nút. Thêm `tabindex="0"` vào một `<button>` bình thường chỉ lặp lại hành vi vốn có, không tạo giá trị thiết thực.

Trong các widget phức tạp như tab list, menu hoặc lưới tương tác, `tabindex="0"` có thể được dùng theo **mẫu điều hướng roving tabindex**: chỉ một mục con nằm trong thứ tự Tab, các mục khác có `-1`; người dùng chuyển trong nhóm bằng phím mũi tên. Đây là mẫu nâng cao, cần xử lý đầy đủ vai trò ARIA, trạng thái, phím mũi tên và focus. Không tự áp dụng cho mọi danh sách liên kết thông thường.

### `tabindex="-1"`: cho phép focus có chủ đích

```html
<section aria-labelledby="ket-qua-heading">
  <h2 id="ket-qua-heading" tabindex="-1">Kết quả tìm kiếm</h2>
  <p>Đã tìm thấy 3 bài học.</p>
</section>
```

Tiêu đề `h2` không tự trở thành điểm dừng khi người dùng nhấn Tab qua trang. Tuy nhiên, một đoạn mã sau khi cập nhật kết quả có thể gọi:

```js
document.querySelector("#ket-qua-heading").focus();
```

Điều này giúp người dùng bàn phím và một số công nghệ hỗ trợ nhận biết vị trí nội dung vừa xuất hiện. `tabindex="-1"` **không có nghĩa là không thể focus**; nó thường có nghĩa là *không nằm trong luồng Tab tuần tự*. Không gắn `-1` bừa bãi vào nút hoặc ô nhập chính: người dùng có thể mất khả năng tiếp cận điều khiển đó bằng Tab.

## 3. Trình duyệt xác định thứ tự Tab như thế nào?

Với một trang đơn giản, không có cơ chế focus đặc biệt của Shadow DOM hoặc thành phần nhúng, có thể ghi nhớ:

1. Các phần tử có `tabindex` **dương** được ưu tiên trước, theo giá trị tăng dần; khi giá trị bằng nhau, thứ tự tương đối dựa trên thứ tự điều hướng của tài liệu.
2. Sau đó đến các phần tử có `tabindex="0"` và các phần tử tương tác gốc tham gia thứ tự Tab, nhìn chung theo **thứ tự trong DOM**.
3. Các phần tử có `tabindex="-1"` không được đi qua bằng Tab tuần tự thông thường.

Các cơ chế như dialog, iframe, Shadow DOM, khả năng focus do trình duyệt quyết định và cài đặt của người dùng có thể làm chi tiết thuật toán phức tạp hơn. Nhưng với phần lớn tài liệu HTML, quy tắc quan trọng là **đặt phần tử theo thứ tự đọc và thao tác hợp lý trong DOM**.

Ví dụ thứ tự tự nhiên:

```html
<nav aria-label="Điều hướng chính">
  <a href="#gioi-thieu">Giới thiệu</a>
  <a href="#dang-ky">Đăng ký</a>
</nav>

<main>
  <h1>Đăng ký khóa học</h1>
  <form id="dang-ky">
    <label for="ho-ten">Họ tên</label>
    <input id="ho-ten" name="ho-ten" autocomplete="name">
    <label for="email">Email</label>
    <input id="email" name="email" type="email" autocomplete="email">
    <button type="submit">Đăng ký</button>
  </form>
</main>
```

Thứ tự Tab điển hình là **Giới thiệu → Đăng ký → Họ tên → Email → nút Đăng ký**. Tiêu đề `h1` và các nhãn `label` không thêm điểm dừng Tab; chúng vẫn có vai trò ngữ nghĩa và hỗ trợ xác định tên điều khiển. Các liên kết `#gioi-thieu` và `#dang-ky` là ví dụ liên kết nội trang: trong ứng dụng hoàn chỉnh, các đích tương ứng phải thực sự tồn tại.

## 4. Vì sao phải tránh `tabindex` dương?

Giả sử muốn “điều chỉnh” thứ tự form bằng cách đánh số:

```html
<!-- Không khuyến nghị -->
<a href="#tro-giup">Trợ giúp</a>

<label for="email-sai">Email</label>
<input id="email-sai" tabindex="1" type="email">

<button tabindex="3" type="button">Lọc kết quả</button>
<button tabindex="2" type="submit">Gửi</button>

<a href="#dieu-khoan">Điều khoản</a>
```

Theo quy tắc đơn giản ở trên, thứ tự Tab sẽ là:

```text
Email (1)
    ↓
Gửi (2)
    ↓
Lọc kết quả (3)
    ↓
Trợ giúp (không có tabindex dương)
    ↓
Điều khoản (không có tabindex dương)
```

Người dùng bắt đầu với ô Email dù liên kết Trợ giúp đứng đầu tài liệu. Nút Gửi được focus trước nút Lọc dù thứ tự hiển thị lại khác. Giá trị dương vì vậy có thể làm thứ tự bàn phím **khác thứ tự đọc và thứ tự nhìn thấy**.

Khi thêm một trường mới, một đường dẫn trong header, một hộp thoại hoặc thành phần do nhóm khác phát triển, lập trình viên phải cập nhật “số thứ tự” trên nhiều nơi. Hai thành phần cùng đặt `tabindex="1"` cũng không giải quyết bài toán: chúng vẫn phụ thuộc thứ tự tương đối trong cấu trúc tài liệu. Sai lệch có thể trở nên khó phát hiện khi trang có nhiều thành phần.

Cách sửa là **sắp xếp lại HTML** theo luồng đọc và thao tác hợp lý, rồi xóa các giá trị dương:

```html
<a href="#tro-giup">Trợ giúp</a>

<form action="/dang-ky" method="post">
  <label for="email-dung">Email</label>
  <input id="email-dung" name="email" type="email" required>

  <button type="submit">Gửi</button>
</form>

<a href="#dieu-khoan">Điều khoản</a>
```

Đây là ví dụ đánh dấu form; địa chỉ `/dang-ky` cần được ứng dụng thật xử lý nếu muốn gửi dữ liệu. Đối với nội dung tĩnh, chỉ cần xem thứ tự: **Trợ giúp → Email → Gửi → Điều khoản**, đồng nhất với thứ tự phần tử trong DOM. Nút Lọc nên được đặt tại vị trí phù hợp trong cấu trúc thật nếu chức năng đó tồn tại.

**Không dùng `tabindex` dương để sửa một bố cục có thứ tự DOM sai.** Sửa gốc ở cấu trúc tài liệu sẽ phục vụ cả người dùng bàn phím, trình đọc màn hình và trường hợp CSS không tải.

## 5. Thứ tự DOM, thứ tự nhìn thấy và thứ tự focus

Thứ tự phần tử trong HTML có thể không trùng với vị trí mà CSS vẽ chúng trên màn hình. Ví dụ:

```html
<div class="actions">
  <button class="action-primary" type="button">Tiếp tục</button>
  <button class="action-secondary" type="button">Quay lại</button>
</div>
```

```css
.actions {
  display: flex;
  gap: 1rem;
}

.action-primary { order: 2; }
.action-secondary { order: 1; }
```

CSS cho thấy **Quay lại** đứng trước **Tiếp tục**, trong khi Tab vẫn thường chuyển từ **Tiếp tục** đến **Quay lại** vì `order` chỉ thay đổi thứ tự hiển thị trong Flexbox, không thay đổi thứ tự DOM hoặc thứ tự điều hướng bàn phím.

Nếu luồng nhìn thấy hợp lý là Quay lại rồi Tiếp tục, hãy viết HTML theo đúng thứ tự đó:

```html
<div class="actions">
  <button type="button">Quay lại</button>
  <button type="button">Tiếp tục</button>
</div>
```

Cùng nguyên tắc được áp dụng khi dùng CSS Grid để đặt phần tử vào các ô khác thứ tự nguồn, hoặc dùng `position` để đặt phần tử trông như nằm trước nội dung khác. Điều chỉnh vị trí trên màn hình chỉ vì yêu cầu trình bày nên hạn chế làm thứ tự focus đi “nhảy” khó hiểu.

Đối với giao diện responsive, một bố cục có thể đổi từ hai cột sang một cột. Cấu trúc DOM hợp lý, có ngữ nghĩa sẽ giúp nội dung vẫn đọc được khi CSS tải lỗi và giữ luồng điều hướng ổn định trên màn hình nhỏ.

## 6. Ví dụ hoàn chỉnh: điều hướng tự nhiên và liên kết bỏ qua menu

Trang dưới đây sử dụng thuộc tính `tabindex="-1"` chỉ cho **đích nội dung chính**. Các liên kết và điều khiển gốc không cần `tabindex`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Điều hướng bằng bàn phím</title>
  <style>
    body {
      margin: 0;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    header, main {
      max-width: 60rem;
      margin-inline: auto;
      padding: 1rem;
    }
    nav a {
      display: inline-block;
      margin-inline-end: 1rem;
    }
    .skip-link {
      position: absolute;
      top: 0;
      left: 0;
      padding: 0.75rem;
      background: white;
      transform: translateY(-150%);
    }
    .skip-link:focus {
      transform: translateY(0);
    }
    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a class="skip-link" href="#noi-dung">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="#gioi-thieu">Giới thiệu</a>
      <a href="#vi-du">Ví dụ</a>
    </nav>
  </header>

  <main id="noi-dung" tabindex="-1">
    <section id="gioi-thieu">
      <h1>Học về thứ tự focus</h1>
      <p>Dùng Tab để đi qua các liên kết tương tác.</p>
    </section>

    <section id="vi-du">
      <h2>Mở phần giải thích</h2>
      <details>
        <summary>Khi nào cần tabindex?</summary>
        <p>Ưu tiên phần tử HTML có sẵn khả năng focus.</p>
      </details>
    </section>
  </main>
</body>
</html>
```

Hãy lưu ví dụ thành `index.html` và dùng bàn phím để quan sát:

1. Khi bắt đầu điều hướng, liên kết **Bỏ qua điều hướng** có thể nhận focus và xuất hiện trên màn hình.
2. Nhấn `Enter` khi liên kết đó có focus: trình duyệt điều hướng đến `#noi-dung`. `tabindex="-1"` cho phép vùng `main` trở thành đích focus trong các trình duyệt hỗ trợ hành vi này mà không tạo điểm dừng Tab thường trực.
3. Nếu không dùng liên kết bỏ qua, `Tab` lần lượt đi qua hai liên kết trong `nav`, rồi đến phần tử `summary` của `details`; các tiêu đề không bị thêm vào danh sách điểm dừng.
4. Khi tệp CSS tùy chỉnh chưa tải, nội dung vẫn có liên kết, tiêu đề, vùng `main` và phần `details` có thể sử dụng bằng hành vi HTML gốc.

Liên kết bỏ qua điều hướng rất có ích với trang có nhiều liên kết lặp lại ở đầu. Nó cho phép người dùng bàn phím truy cập nhanh nội dung chính mà không phải nhấn Tab qua toàn bộ menu ở mỗi trang. Nếu có CSS ẩn liên kết này ngoài màn hình lúc không focus, phải chắc chắn nó **hiển thị rõ khi focus**; không đặt `display: none` cho chính liên kết nếu muốn người dùng Tab đến được.

## 7. Focus bằng JavaScript sau khi nội dung thay đổi

Một số phần tử không cần là điểm dừng Tab thường trực nhưng cần nhận focus sau một hành động, chẳng hạn:

- Tiêu đề của kết quả tìm kiếm mới được hiển thị.
- Thông báo lỗi quan trọng ở đầu biểu mẫu sau khi gửi.
- Tiêu đề của một màn hình mới trong ứng dụng đơn trang.
- Một vùng được đưa vào giao diện sau khi người dùng yêu cầu mở.

Ví dụ minh họa việc **chủ động chuyển focus tới nội dung vừa xuất hiện**:

```html
<button id="xem-ket-qua"
        type="button"
        aria-controls="ket-qua"
        aria-expanded="false">
  Hiển thị kết quả
</button>

<section id="ket-qua" hidden>
  <h2 id="tieu-de-ket-qua" tabindex="-1">Kết quả</h2>
  <p>Đã tìm thấy 3 nội dung phù hợp.</p>
  <a href="#bai-hoc-1">Đi đến bài học đầu tiên</a>
</section>

<script>
  const nutXem = document.querySelector("#xem-ket-qua");
  const vungKetQua = document.querySelector("#ket-qua");
  const tieuDe = document.querySelector("#tieu-de-ket-qua");

  nutXem.addEventListener("click", () => {
    vungKetQua.hidden = false;
    nutXem.setAttribute("aria-expanded", "true");
    tieuDe.focus();
  });
</script>
```

Trong ví dụ này, `hidden` làm vùng kết quả chưa hiển thị và không tham gia thứ tự Tab lúc ban đầu. Sau khi người dùng chọn nút, script **mở vùng trước, rồi mới gọi `.focus()`**. `h2` có `tabindex="-1"` nhận focus theo yêu cầu nhưng không thêm một điểm dừng Tab thường trực. Để ví dụ chạy trọn vẹn, tài liệu thật cần có đích `id="bai-hoc-1"`; liên kết chỉ minh họa vị trí điều hướng tiếp theo.

Không nhất thiết chuyển focus mỗi khi nội dung nhỏ mở ra. Với một phần giải thích đơn giản, `<details><summary>` có thể đủ: người dùng tự mở/đóng và focus vẫn ở `summary`. Chỉ chủ động di chuyển focus khi điều đó giúp người dùng hiểu rằng một **ngữ cảnh tương tác quan trọng** đã thay đổi; tránh chuyển focus liên tục sau mỗi lần gõ hoặc cập nhật giao diện.

Khi cần mở hộp thoại thực sự, ưu tiên phần tử `<dialog>` và API `showModal()` phù hợp. Một hộp thoại dạng modal còn cần quản lý focus trong phạm vi hộp thoại, vị trí focus ban đầu và nơi focus trở lại sau khi đóng. Chỉ tăng `tabindex` không thể thay thế các hành vi đó.

## 8. Những lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Cách làm phù hợp |
| --- | --- | --- |
| Đánh số `tabindex="1"`, `"2"`, `"3"` cho cả trang | Tab đi theo thứ tự ưu tiên nhân tạo; khó duy trì khi thêm nội dung. | Xóa giá trị dương, chỉnh thứ tự DOM. |
| Gắn `tabindex="0"` vào mọi `div`, `p`, `h2` | Tạo nhiều điểm dừng không tương tác; hành trình bàn phím dài và rối. | Chỉ cho điểm dừng có lý do; nội dung tĩnh dùng HTML ngữ nghĩa. |
| Dùng `<div tabindex="0">` thay nút | Có thể focus nhưng thiếu vai trò và hành vi bàn phím của nút. | Dùng `<button>` cho hành động, `<a href>` cho điều hướng. |
| Đặt `tabindex="-1"` cho nút người dùng cần bấm | Nút có thể biến mất khỏi luồng Tab dù vẫn còn trên màn hình. | Giữ khả năng focus tự nhiên nếu nút phải dùng được bằng bàn phím. |
| Dùng Flexbox `order` hoặc Grid đổi vị trí mục tương tác | Thứ tự nhìn thấy không khớp thứ tự Tab. | Sắp xếp DOM nhất quán với luồng đọc và hành động. |
| Xóa viền focus bằng `outline: none` mà không thay thế | Người dùng không biết focus đang ở đâu. | Giữ chỉ báo focus hoặc thiết kế `:focus-visible` rõ ràng, đủ tương phản. |
| Ẩn một điều khiển chỉ bằng `opacity: 0` hoặc đẩy ra ngoài màn hình | Điều khiển có thể vẫn nhận Tab dù người dùng không nhìn thấy. | Dùng cơ chế ẩn phù hợp, hoặc `inert` khi cần vô hiệu hóa cả vùng tương tác. |
| Dùng `aria-hidden="true"` trên vùng vẫn chứa điểm Tab | Công nghệ hỗ trợ có thể không nhận diện được điều khiển đang focus. | Không để điều khiển focus được trong vùng bị ẩn khỏi cây truy cập được. |

### `disabled`, `hidden`, `inert` khác với `tabindex="-1"`

Các cơ chế này có mục đích khác nhau:

- `disabled` trên điều khiển biểu mẫu được hỗ trợ làm điều khiển không khả dụng và thường loại nó khỏi luồng Tab; nó cũng có tác động đến xử lý biểu mẫu.
- `hidden` biểu thị nội dung chưa được trình bày; nội dung ẩn thông thường không nên còn là điểm focus.
- `inert` trên một vùng khiến các phần tử bên trong không thể tương tác hoặc nhận focus theo cách thông thường; hữu ích khi tạm vô hiệu hóa một vùng giao diện.
- `tabindex="-1"` **chỉ xử lý chuyện tham gia focus tuần tự** và vẫn cho phép nhận focus theo cách khác. Nó không ẩn nội dung, không tự vô hiệu hóa nút, không chặn click.

Đừng dùng `aria-hidden` như cách “vô hiệu hóa” tương tác bằng bàn phím. Cũng đừng dùng `tabindex="-1"` để thay thế trạng thái `disabled` khi một nút thực sự không được phép thực hiện hành động.

## 9. Kiểm tra thứ tự focus trên trang thật

Khi phát triển trang, hãy thực hiện chuỗi kiểm thử thủ công sau bằng bàn phím, kể cả trong lúc mạng chậm hoặc JavaScript chưa chạy:

1. **Đi từ đầu trang:** nhấn `Tab` liên tục và ghi lại các điểm dừng. Thứ tự có khớp nội dung đọc và bố cục nhìn thấy không?
2. **Đi ngược:** nhấn `Shift + Tab`. Có trở về điểm trước đúng như dự đoán hay bị nhảy bất thường?
3. **Kích hoạt điều khiển:** dùng `Enter`, `Space` và các phím phù hợp cho từng điều khiển. Có nút nào chỉ hoạt động khi click chuột?
4. **Quan sát focus:** mọi điểm dừng Tab phải có chỉ báo rõ ràng và không bị che khuất bởi header cố định hoặc lớp phủ.
5. **Đổi kích thước:** thử màn hình hẹp, zoom 200% và cỡ chữ lớn. Khi bố cục đổi cột, thứ tự Tab còn logic không?
6. **Nội dung động:** sau khi mở vùng mới hoặc hoàn thành thao tác, focus ở đâu? Có mất focus về `body`, nhảy về đầu trang hay bị giữ trong vùng đã ẩn không?
7. **Thử tải lỗi:** tắt JavaScript hoặc CSS tùy chỉnh khi có thể. Liên kết, điều khiển HTML gốc và thứ tự DOM còn sử dụng được không?

Khi gỡ lỗi, DevTools có thể giúp kiểm tra thuộc tính `tabindex`, thứ tự DOM và phần tử đang là `document.activeElement`:

```js
console.log(document.activeElement);
```

Lệnh này cho biết **phần tử hiện đang có focus trong tài liệu** tại thời điểm chạy. Nó không tự liệt kê toàn bộ thứ tự Tab; hãy kết hợp với thử nghiệm bàn phím thực tế.

Các nguyên tắc liên quan đến kiểm thử khả năng truy cập gồm **WCAG 2.1.1 Keyboard** (chức năng phải thao tác được bằng bàn phím), **2.4.3 Focus Order** (thứ tự focus phải giữ ý nghĩa và khả năng vận hành), và **2.4.7 Focus Visible** (phải nhìn thấy chỉ báo focus). Tiêu chí **1.3.2 Meaningful Sequence** cũng liên quan đến thứ tự nội dung có nghĩa khi cách trình bày ảnh hưởng thứ tự đọc.

## 10. Bài tập thực hành

### Bài 1: Dự đoán thứ tự Tab

Với HTML sau, giả sử không có thành phần nhúng hoặc cơ chế focus đặc biệt:

```html
<a href="#a">A</a>
<button tabindex="2" type="button">B</button>
<input tabindex="1" aria-label="C">
<button type="button">D</button>
<h2 tabindex="-1">E</h2>
```

Hãy viết thứ tự khi người dùng nhấn Tab lần lượt từ đầu trang và giải thích vì sao tiêu đề E không được đi qua.

### Bài 2: Sửa HTML

Một giao diện có đoạn mã:

```html
<div tabindex="1" onclick="openHelp()">Trợ giúp</div>
<input tabindex="2" aria-label="Từ khóa">
<button tabindex="3" type="button">Tìm kiếm</button>
```

Hãy thay phần tử không phù hợp, xóa các giá trị dương và giữ thứ tự thao tác tự nhiên. Giải thích điều gì sẽ xảy ra nếu JavaScript chưa tải.

### Bài 3: Chọn giá trị `tabindex`

Một ứng dụng hiển thị một tiêu đề “Kết quả tìm kiếm” sau khi người dùng bấm nút “Tìm”. Ứng dụng cần chuyển focus tới tiêu đề đó một lần để thông báo ngữ cảnh đã thay đổi, nhưng không muốn tiêu đề xuất hiện khi nhấn Tab qua trang ở những lần sau. Nên dùng `tabindex` nào và gọi phương thức JavaScript nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Thứ tự thường là **C → B → A → D**. Các giá trị dương `1`, `2` được đi qua trước những mục ở thứ tự thông thường; E có `tabindex="-1"` nên không tham gia Tab tuần tự.
2. Nếu “Trợ giúp” thực hiện một hành động, dùng `<button type="button">Trợ giúp</button>` và triển khai hành vi của nút; nếu nó điều hướng đến trang hướng dẫn, dùng `<a href="/tro-giup">Trợ giúp</a>`. Giữ `<input>` và nút Tìm kiếm theo thứ tự DOM; bỏ `tabindex` dương. Nút gốc vẫn nhận focus và kích hoạt bằng bàn phím khi JavaScript chưa tải, nhưng **chức năng do mã JavaScript đảm nhiệm** chưa thể chạy nếu ứng dụng không cung cấp giải pháp khác, chẳng hạn biểu mẫu HTML gửi đến máy chủ.
3. Đặt `tabindex="-1"` trên tiêu đề, sau khi phần tử xuất hiện thì gọi `element.focus()`. Không dùng `tabindex="0"` vì sẽ tạo một điểm dừng Tab thường trực, cũng không cần đánh số dương để đưa tiêu đề lên đầu.

</details>

## Ghi nhớ

`tabindex` là một công cụ nhỏ trong hệ thống điều hướng focus, **không phải cách thay thế cấu trúc HTML có ngữ nghĩa**. Với phần tử tương tác gốc, đa số trường hợp hãy **để nguyên khả năng focus mặc định**. Dùng `tabindex="-1"` cho đích focus bằng mã khi có lý do rõ ràng; dùng `tabindex="0"` có chọn lọc cho thành phần thực sự cần thêm vào luồng Tab; **tránh tất cả giá trị dương** trong thiết kế trang thông thường. Khi luồng bàn phím khó hiểu, hãy xem lại thứ tự DOM và cách CSS sắp xếp phần tử trước khi nghĩ đến việc chỉnh `tabindex`.
