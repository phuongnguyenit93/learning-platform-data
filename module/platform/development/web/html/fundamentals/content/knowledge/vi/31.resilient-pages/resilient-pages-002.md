# Progressive enhancement và thêm hành vi theo khả năng sẵn có

Một trang học HTML có nút “Học bài tiếp theo” và biểu mẫu gửi câu trả lời. Trong môi trường phát triển, CSS, JavaScript và API đều hoạt động; trang đẹp, nút bấm nhanh, kết quả hiện ngay. Nhưng nếu JavaScript bị chặn, tải quá chậm hoặc một module trả lỗi, toàn bộ giao diện có thể trống hoặc các nút trở nên vô dụng. Vấn đề không chỉ là “thiếu một thông báo lỗi” mà là **tác vụ cốt lõi phụ thuộc vào thành phần không luôn sẵn có**.

**Progressive enhancement** (tăng cường lũy tiến) bắt đầu từ một nền đáng tin cậy:

1. **HTML** chứa nội dung có nghĩa, liên kết thật, biểu mẫu và thao tác cơ bản.
2. **CSS** bổ sung bố cục, phong cách và trạng thái giao diện khi có hỗ trợ.
3. **JavaScript** thêm tiện ích, tải động hoặc phản hồi tức thời **khi khả năng thực tế cho phép**.

Ví dụ đường nền:

```html
<main>
  <h1>Bài học HTML ngữ nghĩa</h1>
  <p>Đọc nội dung và thực hành với các phần tử HTML.</p>
  <a href="/html/bai-2">Học bài tiếp theo</a>
</main>
```

Link vẫn hoạt động nếu JavaScript không chạy. Nếu có khả năng mở một bản xem trước ngay trong trang, JavaScript có thể **bổ sung một nút xem nhanh**, nhưng không làm mất con đường đi tới bài học gốc.

Bài thuộc chương **Trang chịu lỗi** của học phần **WEB_HTML**, hướng tới tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu quá trình parsing và DOM, cũng như duy trì chức năng khi mạng chậm hoặc tải tài nguyên lỗi. Trọng tâm là **xác định lớp chức năng nền, nhận biết khả năng của trình duyệt, chỉ kích hoạt hành vi đã sẵn sàng và phục hồi khi thao tác nâng cao thất bại**.

> **Nguyên tắc:** Nội dung và tác vụ cốt lõi phải có đường thực hiện đáng tin từ HTML và máy chủ. Tính năng nâng cao chỉ được đưa vào sử dụng khi đã có đủ điều kiện; một lỗi ở lớp nâng cao không nên khóa đường nền.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích progressive enhancement và sự khác nhau với graceful degradation.
2. Phân loại nội dung, điều hướng, biểu mẫu, thao tác cốt lõi và tiện ích bổ sung.
3. Viết HTML nền với heading, landmark, link, form, label và button đúng ngữ nghĩa.
4. Sử dụng phần tử native như `details`, `summary` và `dialog` khi phù hợp.
5. Phát hiện khả năng bằng `typeof`, thuộc tính trên object và kiểm tra method thực sự cần.
6. Dùng CSS `@supports`, `CSS.supports()` và `prefers-reduced-motion` để nâng cấp có điều kiện.
7. Chỉ hiển thị nút hoặc widget phụ thuộc JS **sau khi handler hoạt động**.
8. Giữ submit và điều hướng HTML gốc khi tính năng nâng cao không sẵn sàng.
9. Phân biệt API được hỗ trợ với API hoạt động thành công ở thời điểm gọi.
10. Xử lý `fetch()` với `response.ok`, lỗi HTTP, lỗi mạng và trạng thái đang tải.
11. Không tự động gửi lại POST khi server có thể đã xử lý nhưng response thất lạc.
12. Bảo đảm thông báo trạng thái, lỗi, focus và khả năng dùng bàn phím.
13. Kiểm thử JS chậm/lỗi, CSS/ảnh lỗi, browser thiếu API và mạng offline.
14. Đánh giá liệu enhancement có giúp người dùng hoàn tất tác vụ hay chỉ làm tăng phụ thuộc.
15. Đề xuất giải pháp cho những tình huống thực tế và giải bài tập có đáp án.

## 2. Progressive enhancement và graceful degradation

**Progressive enhancement:** thiết kế trải nghiệm nền trước, sau đó tăng khả năng ở những nơi có hỗ trợ.

**Graceful degradation:** thiết kế trải nghiệm giàu tính năng, rồi cố bảo toàn khả năng sử dụng khi một phần công nghệ không hoạt động.

Hai ý tưởng không đối lập tuyệt đối. Trong một hệ thống thực, bạn có thể làm cả hai: nền HTML vững và các lớp nâng cao vẫn có xử lý lỗi riêng.

| Câu hỏi | Cách bắt đầu từ HTML | Cách bắt đầu từ JS-only |
| --- | --- | --- |
| Người dùng đọc nội dung ở đâu? | Trong markup do server trả | Chờ JS dựng DOM |
| Đi tới trang khác bằng gì? | `a href` | Handler click |
| Gửi biểu mẫu bằng gì? | `form action method` | `fetch()` bắt buộc |
| Nếu JS không tải? | Nội dung và đường thao tác còn | Có thể chỉ còn `div id=app` rỗng |
| Nếu CSS không tải? | Trình tự nội dung vẫn có nghĩa | Có thể mất cấu trúc nếu logic phụ thuộc CSS |
| Nâng cao ở đâu? | Tính năng tùy chọn có kiểm tra | Toàn bộ chức năng phải cùng khởi động |

### 2.1. Ví dụ hai cách thiết kế

Phụ thuộc hoàn toàn:

```html
<body>
  <div id="app"></div>
  <script src="/app.js"></script>
</body>
```

Có nền:

```html
<body>
  <main>
    <h1>Khóa HTML</h1>
    <p>Học về cấu trúc trang, liên kết và biểu mẫu.</p>
    <a href="/html/bai-1">Bắt đầu học</a>
  </main>

  <script src="/enhance.js" defer></script>
</body>
```

Nếu script thất bại, bản thứ hai vẫn có nội dung và liên kết. Đây không phải bằng chứng mọi trang dùng server rendering sẽ luôn nhanh: stylesheet, máy chủ và mạng vẫn có thể tạo nút thắt. Lợi thế là **ít phụ thuộc vào JS để có chức năng nền**.

### 2.2. Không phải mọi ứng dụng đều có bản HTML thay thế đầy đủ

Một công cụ vẽ 3D thời gian thực có thể không thể hoạt động tương đương khi không có WebGL hoặc JavaScript. Khi ấy, hãy cung cấp thông tin yêu cầu hệ thống, hướng sử dụng thay thế phù hợp hoặc đường đến phiên bản nội dung khác; đừng giả vờ có chức năng nền mà thực tế không tồn tại.

## 3. Xác định chức năng cốt lõi trước khi viết code

Giả sử một trang học trực tuyến cần:

- Hiển thị bài học.
- Cho phép điều hướng tới bài tiếp theo.
- Gửi câu trả lời.
- Mở phần giải thích.
- Lọc danh sách bài ngay khi gõ.
- Lưu ghi chú tự động.

Bảng phân loại:

| Thành phần | Vai trò | Đường nền |
| --- | --- | --- |
| Nội dung bài học | Cốt lõi | Heading, paragraph, list trong HTML |
| Liên kết bài tiếp | Cốt lõi | `a href` |
| Nộp câu trả lời | Cốt lõi | `form` gửi tới server |
| Giải thích có thể mở | Cần dùng được | `details` hoặc trang chi tiết |
| Lọc ngay khi gõ | Nâng cao | Form GET tìm trên server |
| Autosave | Nâng cao | Nút lưu/gửi có chủ đích qua server |
| Animation | Nâng cao | Nội dung không phụ thuộc animation |

### 3.1. Hợp đồng sử dụng tối thiểu

Trước khi triển khai, có thể ghi:

> Trang phải hiển thị tiêu đề, nội dung, link bài tiếp và biểu mẫu gửi câu trả lời dù JS không chạy. Khi JS hoạt động, trang có thể lọc nhanh, xem trước và phản hồi tại chỗ. Nếu tính năng bổ sung thất bại, phải có đường quay về thao tác HTML nền.

Hợp đồng này trở thành các ca kiểm thử chứ không chỉ là khẩu hiệu.

### 3.2. Bốn câu hỏi quyết định

1. Người dùng phải làm được gì **ngay cả khi JS bị chặn**?
2. Điều gì chỉ là tối ưu tốc độ hoặc tiện ích?
3. Dữ liệu nào phải được server xác nhận mới có thể coi là thành công?
4. Nếu nâng cấp bắt đầu nhưng hỏng giữa chừng, có mất đường nền không?

## 4. HTML ngữ nghĩa là lớp nền

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trang học HTML</title>
</head>
<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng khóa học">
      <a href="/html">Danh sách bài</a>
      <a href="/tro-giup">Trợ giúp</a>
    </nav>
  </header>

  <main id="main">
    <h1>HTML ngữ nghĩa</h1>
    <p>
      Heading tổ chức nội dung;
      link dẫn tới tài nguyên khác;
      form cho phép gửi dữ liệu.
    </p>

    <section aria-labelledby="practice">
      <h2 id="practice">Thực hành</h2>
      <p>Đọc và thử những ví dụ trong bài.</p>
    </section>

    <a href="/html/bai-2">Tiếp tục học</a>
  </main>
</body>
</html>
```

Không có JS, trang vẫn có tên tài liệu, ngôn ngữ, landmark, heading và link. Khi CSS lỗi, thứ tự DOM vẫn hợp lý; khi người dùng dùng bàn phím, link có sẵn hành vi native.

### 4.1. Link khác button

**Điều hướng sang URL khác:**

```html
<a href="/html/bai-2">Đọc bài 2</a>
```

**Thực hiện hành động trong giao diện hiện tại:**

```html
<button type="button">Mở bảng giải thích</button>
```

Đừng dùng `div onclick` làm button hoặc `a href="#"` giả làm đường dẫn. Những mẫu đó dễ mất bàn phím, menu ngữ cảnh, history và hành vi nền.

### 4.2. Không tạo trạng thái “nút chết”

Nếu một button phụ thuộc hoàn toàn vào JavaScript, nhưng được hiển thị ngay khi HTML đến, người dùng có thể bấm trước khi handler sẵn sàng. Hãy bắt đầu với button `hidden`, gắn handler xong rồi mới hiện; hoặc giữ một link fallback song song.

### 4.3. Mã không có JS không chỉ là chuyện user cố tình tắt JS

Các nguyên nhân thực tế khác gồm file script `404`, MIME sai, CSP chặn, request timeout, exception khi khởi tạo, browser không hỗ trợ cú pháp hoặc thư viện bên thứ ba bị chặn.

## 5. Feature detection: kiểm tra khả năng, không đoán trình duyệt

Sai về định hướng:

```js
const likelySupportsFeature =
  navigator.userAgent.includes("Chrome");
```

Tên/phiên bản browser không phải cam kết API cần dùng tồn tại và hoạt động. User-agent còn có thể bị rút gọn hoặc thay đổi.

### 5.1. Kiểm tra một hàm

```js
if (typeof window.fetch === "function") {
  // Có API fetch; request vẫn có thể thất bại.
}
```

### 5.2. Kiểm tra một constructor

```js
const canObserveVisibility =
  typeof IntersectionObserver === "function";
```

### 5.3. Kiểm tra method thực sự cần

```js
const canShowNativeModal =
  typeof HTMLDialogElement !== "undefined" &&
  typeof HTMLDialogElement.prototype.showModal === "function";
```

Chỉ tồn tại tên phần tử `dialog` chưa chứng minh method `showModal` được hỗ trợ như yêu cầu.

### 5.4. Khả năng cú pháp khác thành công runtime

```js
if (typeof fetch === "function") {
  try {
    const response = await fetch("/api/lessons");

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    const lessons = await response.json();
    console.log(lessons);
  } catch (error) {
    console.error("Không thể tải danh sách", error);
  }
}
```

Đoạn minh họa này dùng `await` trong async function hoặc module hỗ trợ top-level await. Ý quan trọng: API tồn tại không bảo đảm request thành công; `fetch` không mặc định reject chỉ vì HTTP `404` hoặc `500`.

### 5.5. Không xem `navigator.onLine` là bảo đảm server truy cập được

`navigator.onLine` là tín hiệu kết nối ở mức thiết bị/môi trường. Một trang có thể báo online nhưng máy chủ ứng dụng vẫn không phản hồi. Đánh giá kết quả dựa vào **thao tác/request thực tế**.

## 6. CSS enhancement: từ block layout đến Grid

Bản nền:

```css
.lesson-list {
  display: block;
}

.lesson-card {
  margin-block: 1rem;
}
```

Nếu hỗ trợ Grid:

```css
@supports (display: grid) {
  @media (min-width: 40rem) {
    .lesson-list {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1rem;
    }

    .lesson-card {
      margin-block: 0;
    }
  }
}
```

Khi không hỗ trợ Grid, danh sách vẫn đọc được nhờ block layout.

### 6.1. `CSS.supports` trong JS

```js
const canUseGrid =
  typeof CSS !== "undefined" &&
  typeof CSS.supports === "function" &&
  CSS.supports("display", "grid");
```

Với việc chỉ thay bố cục, `@supports` trong CSS thường đơn giản hơn việc dùng JS.

### 6.2. Tôn trọng nhu cầu giảm chuyển động

```css
@media (prefers-reduced-motion: reduce) {
  .lesson-card {
    animation: none;
    transition: none;
  }
}
```

Không truyền thông tin thiết yếu **chỉ qua animation**. Nếu animation bị loại bỏ, người dùng vẫn cần hiểu trạng thái.

### 6.3. Thứ tự DOM không phụ thuộc hoàn toàn CSS

Nếu bạn đưa nội dung trong DOM sai thứ tự rồi dùng `order` để sửa hình ảnh, khi CSS lỗi hoặc screen reader đọc theo DOM, trải nghiệm có thể rối. Hãy sắp xếp markup theo thứ tự có ý nghĩa trước.

## 7. Native HTML thường giảm số failure modes

Một số tương tác có HTML riêng và không cần JavaScript.

### 7.1. Mở/đóng nội dung với `details`

```html
<details>
  <summary>Vì sao HTML phải có ngữ nghĩa?</summary>
  <p>
    Phần tử ngữ nghĩa giúp người dùng, trình duyệt
    và công nghệ hỗ trợ hiểu vai trò nội dung.
  </p>
</details>
```

Đừng xây một accordion chỉ dựa vào `div` và JS nếu `details`/`summary` đã đáp ứng yêu cầu.

### 7.2. Browser tự hỗ trợ điều hướng

```html
<a href="/html/bai-tiep">Bài tiếp theo</a>
```

Link gốc có keyboard Enter, open-in-new-tab, bookmark, sao chép địa chỉ và lịch sử điều hướng.

### 7.3. Browser có native constraint validation

```html
<form action="/phan-hoi" method="post">
  <label for="email">Email</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Gửi</button>
</form>
```

Đây chỉ là kiểm tra phía client; máy chủ **phải validate** vì request có thể bypass HTML.

### 7.4. Native không đồng nghĩa không cần kiểm thử

Bạn vẫn cần thử hỗ trợ từng trình duyệt, tương tác bàn phím, focus, zoom, thông báo lỗi và dữ liệu được gửi đúng. Native giảm việc phải viết lại hành vi nhưng không tự chứng minh sản phẩm đạt mọi tiêu chí.

## 8. Chỉ hiện nút JS-only sau khi handler hoạt động

Mẫu dễ lỗi:

```html
<button type="button" id="toggle-tip">Xem mẹo</button>
<div id="tip" hidden>Mẹo học HTML.</div>
<script src="/tips.js"></script>
```

Khi script lỗi, nút hiển thị nhưng không có hành động.

### 8.1. Bắt đầu từ đường nền và nút ẩn

```html
<p>
  <a href="/html/meo-hoc">Đọc các mẹo học HTML</a>.
</p>

<button
  id="tip-button"
  type="button"
  aria-controls="tip-panel"
  aria-expanded="false"
  hidden>
  Xem mẹo nhanh
</button>

<div id="tip-panel" hidden>
  <p>Đưa nội dung thiết yếu vào HTML ban đầu.</p>
</div>

<script src="/js/tips.js" defer></script>
```

### 8.2. Enhancement an toàn hơn

```js
const button = document.querySelector("#tip-button");
const panel = document.querySelector("#tip-panel");

if (button && panel) {
  button.addEventListener("click", () => {
    const willOpen = panel.hidden;

    panel.hidden = !willOpen;
    button.setAttribute("aria-expanded", String(willOpen));
    button.textContent =
      willOpen ? "Ẩn mẹo nhanh" : "Xem mẹo nhanh";
  });

  // Handler đã có; bây giờ mới hiện điều khiển.
  button.hidden = false;
}
```

Khi JS không chạy: link nền vẫn dùng, button vẫn ẩn. Khi JS chạy: button có hành vi và `aria-expanded` đồng bộ với panel.

### 8.3. Không ẩn nội dung thiết yếu trong panel JS-only

Nếu người dùng bắt buộc phải đọc mẹo này để hoàn tất bài, nên dùng `details` hoặc hiển thị nội dung trực tiếp. Chỉ link tới tài liệu khác có thể không đủ nếu chính tài liệu đó không được triển khai.

### 8.4. Tránh CSS vô tình ghi đè `hidden`

Quy tắc như `display: block !important` trên một phần tử có thể ghi đè trạng thái ẩn theo CSS cascade. Đừng thiết kế dựa trên việc mọi thuộc tính `hidden` luôn thắng mọi CSS. Kiểm tra computed styles và hành vi khi JS không chạy.

## 9. Nâng cấp từ link thành `dialog` có điều kiện

Đường nền:

```html
<a href="/tro-giup" id="help-link">Đọc trang trợ giúp</a>

<button id="help-open" type="button" hidden>
  Xem trợ giúp trong trang
</button>

<dialog id="help-dialog" aria-labelledby="help-heading">
  <h2 id="help-heading">Trợ giúp</h2>
  <p>
    Link dùng để điều hướng; button dùng cho hành động
    tại chỗ.
  </p>
  <button id="help-close" type="button">Đóng</button>
</dialog>

<script src="/js/help.js" defer></script>
```

JavaScript:

```js
const supported =
  typeof HTMLDialogElement !== "undefined" &&
  typeof HTMLDialogElement.prototype.showModal === "function";

const link = document.querySelector("#help-link");
const open = document.querySelector("#help-open");
const close = document.querySelector("#help-close");
const dialog = document.querySelector("#help-dialog");

if (supported && link && open && close && dialog) {
  open.addEventListener("click", () => dialog.showModal());
  close.addEventListener("click", () => dialog.close());

  // Chỉ thay đường nền khi handler đã sẵn sàng.
  open.hidden = false;
  link.hidden = true;
}
```

### 9.1. Không hỗ trợ dialog

Link `/tro-giup` vẫn hiện. Browser điều hướng tới trang trợ giúp theo cách bình thường. Đây là fallback có mục đích rõ.

### 9.2. Script tải chậm

Link vẫn hiện trong thời gian JS chưa chạy. Người dùng có thể bấm ngay, thay vì bị khóa bởi một splash/loading screen.

### 9.3. Native modal không bỏ qua yêu cầu accessibility

Cần kiểm thử focus khi mở/đóng, Escape, tên dialog và khả năng tương tác bàn phím. Không phải cứ có `showModal()` thì mọi nội dung trong dialog đều tự có label hoặc trạng thái hợp lý.

### 9.4. Không nâng cấp nửa chừng

Nếu widget cần tải dữ liệu trước khi mở, đừng ẩn link quá sớm. Tốt hơn là giữ link song song; hoặc chỉ chuyển khi dữ liệu, cấu trúc DOM và handler đều sẵn sàng.

## 10. Form HTML-first: gửi được mà không cần JS

Tìm kiếm thường dùng GET:

```html
<form action="/tim-kiem" method="get">
  <label for="search-query">Tìm bài học</label>
  <input
    id="search-query"
    name="q"
    type="search">
  <button type="submit">Tìm kiếm</button>
</form>
```

Browser tự tạo URL từ trường `name="q"`, ví dụ `/tim-kiem?q=html`. Máy chủ xử lý tìm kiếm và trả HTML kết quả.

### 10.1. `id` không thay `name`

`id` gắn label và có thể dùng trong DOM; `name` mới giúp browser tạo cặp tên–giá trị cho form submission theo các quy tắc liên quan.

### 10.2. POST cho tác vụ thay đổi trạng thái

```html
<form action="/dang-ky" method="post">
  <label for="student">Họ tên</label>
  <input
    id="student"
    name="student"
    autocomplete="name"
    required>

  <button type="submit">Đăng ký</button>
</form>
```

Khi không có JS, browser vẫn gửi POST. Máy chủ phải kiểm tra tính hợp lệ, xác thực, phân quyền, CSRF khi phù hợp và trả kết quả/ lỗi rõ ràng.

### 10.3. Form phụ thuộc JS hoàn toàn là rủi ro

```html
<input id="student">
<button type="button" onclick="save()">Lưu</button>
```

Thiếu `form`, `action`, `method` và `name`. Nếu `save()` không tồn tại hoặc JS bị chặn, không có đường gửi dữ liệu.

### 10.4. Server là nguồn xác nhận

Browser validation không thay server validation. Không tin `hidden`, `readonly` hay một giá trị được client tạo ra như bằng chứng quyền.

## 11. Server validation và thông báo lỗi dễ tiếp cận

Giả sử server trả lỗi vì email không hợp lệ. HTML response có thể gồm:

```html
<main>
  <h1>Kiểm tra lại đăng ký</h1>

  <div role="alert">
    <p>Chưa thể đăng ký. Vui lòng sửa email.</p>
  </div>

  <form action="/dang-ky" method="post">
    <label for="email">Email</label>

    <p id="email-error">Nhập địa chỉ email hợp lệ.</p>
    <input
      id="email"
      name="email"
      type="email"
      aria-invalid="true"
      aria-describedby="email-error"
      required>

    <button type="submit">Gửi lại</button>
  </form>
</main>
```

### 11.1. Những yếu tố cần có

- Lỗi được diễn đạt bằng chữ, không chỉ màu đỏ.
- Trường lỗi có nhãn rõ.
- `aria-invalid` và `aria-describedby` có thể liên kết lỗi tới input.
- Thao tác gửi lại vẫn là native submit.
- Server trả dữ liệu phù hợp và escape output để tránh injection.

### 11.2. Giữ dữ liệu người dùng đã nhập khi có thể

Khi server phản hồi lỗi, không xóa mọi trường hợp lệ. Nhưng không phản chiếu password, OTP hay dữ liệu nhạy cảm vào HTML/log chỉ để tiện điền lại.

### 11.3. Response HTML và JSON cần hợp đồng rõ

Nếu có enhancement gửi AJAX, server có thể phân biệt response JSON với response HTML dựa trên header như `Accept` theo thiết kế. Không giả định mọi endpoint luôn trả JSON; nếu AJAX parser chờ JSON nhưng nhận HTML thì cần xử lý lỗi, không báo thành công giả.

## 12. Lọc nhanh: nâng cấp form GET mà không chặn submit

HTML nền:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Tìm trong khóa học</label>
  <input id="q" name="q" type="search">
  <button type="submit">Tìm trên toàn bộ khóa</button>
</form>

<ul id="lesson-list">
  <li data-title="Cấu trúc HTML">
    <a href="/html/cau-truc">Cấu trúc HTML</a>
  </li>
  <li data-title="Biểu mẫu">
    <a href="/html/bieu-mau">Biểu mẫu</a>
  </li>
  <li data-title="Tải tài nguyên">
    <a href="/html/tai-tai-nguyen">Tải tài nguyên</a>
  </li>
</ul>

<p id="quick-status" role="status"></p>
<button id="clear-filter" type="button" hidden>
  Xóa lọc nhanh
</button>

<script src="/js/filter.js" defer></script>
```

JavaScript:

```js
const input = document.querySelector("#q");
const list = document.querySelector("#lesson-list");
const status = document.querySelector("#quick-status");
const clear = document.querySelector("#clear-filter");

if (input && list && status && clear) {
  const items = [...list.querySelectorAll("li[data-title]")];

  function update() {
    const query = input.value.trim().toLocaleLowerCase("vi");
    let count = 0;

    for (const item of items) {
      const title = (item.dataset.title || "")
        .toLocaleLowerCase("vi");
      const matches = title.includes(query);

      item.hidden = !matches;
      if (matches) count += 1;
    }

    status.textContent = query
      ? "Có " + count + " bài khớp trong danh sách này."
      : "";
  }

  input.addEventListener("input", update);

  clear.addEventListener("click", () => {
    input.value = "";
    update();
    input.focus();
  });

  clear.hidden = false;
}
```

### 12.1. Khi script bị lỗi

Form vẫn gửi GET tới server. Danh sách link đã có trong HTML vẫn hiển thị; button xóa lọc nhanh vẫn ẩn.

### 12.2. Khi script hoạt động

Người dùng có tiện ích lọc trong danh sách hiện có. Nhưng việc bấm **Tìm trên toàn bộ khóa** vẫn submit GET như bình thường.

### 12.3. Tên thông báo phải chính xác

Danh sách trong DOM chỉ là một tập con; nếu không có mục phù hợp, đừng báo “không có bài nào trên hệ thống”. Thông báo nên nói “trong danh sách này”.

### 12.4. Tránh thông báo quá nhiều

Với dữ liệu lớn hoặc screen reader, thay live region liên tục từng ký tự có thể gây phiền. Khi cần, có thể debounce thông báo hoặc chỉ công bố kết quả khi người dùng tạm dừng gõ, đồng thời giữ khả năng lọc trên bàn phím.

## 13. `preventDefault()`: ranh giới của đường nền

Lệnh:

```js
form.addEventListener("submit", (event) => {
  event.preventDefault();
});
```

hủy submit mặc định. Nếu handler không làm gì khác, form không còn hoạt động.

### 13.1. Không chặn hành vi chỉ để thêm một hiệu ứng

Đừng `preventDefault()` chỉ vì muốn hiển thị trạng thái “đang gửi” hoặc ghi analytics. Hãy xác định chính xác khi nào mình muốn browser tiếp tục submit.

### 13.2. Intercept đồng nghĩa nhận trách nhiệm lỗi

Nếu thay POST bằng `fetch()`, ứng dụng phải xử lý:

- Thời gian đang gửi.
- HTTP error.
- Network error.
- Validation từ server.
- Trạng thái đã lưu/ chưa được xác nhận.
- Tác vụ bị nhấn gửi liên tục.
- Khả năng gửi lại không làm trùng tác vụ.

### 13.3. Không tự gửi lại POST khi response bị mất

Một chuỗi nguy hiểm:

```text
Client gửi POST bằng fetch
       │
       ▼
Server đã lưu dữ liệu
       │
       ▼
Mạng mất trước khi trả response
       │
       ▼
Client hiểu nhầm là chưa lưu
       │
       ▼
Client tự POST lại → có thể tạo bản ghi thứ hai
```

Với hành động quan trọng, cần idempotency key, cơ chế tra cứu kết quả hoặc kiểm soát chống lặp phía server. Không coi network error là chứng cứ server chưa xử lý.

### 13.4. Lựa chọn ít rủi ro

Nếu không có nhu cầu đặc biệt, giữ form POST native và dùng JS cho kiểm tra/hỗ trợ giao diện. Progressive enhancement không yêu cầu tất cả thao tác phải trở thành AJAX.

## 14. Một mẫu AJAX POST có giới hạn rõ

HTML nền:

```html
<form id="feedback" action="/phan-hoi" method="post">
  <label for="message">Góp ý</label>
  <textarea id="message" name="message" required></textarea>
  <button type="submit">Gửi góp ý</button>
</form>

<p id="feedback-status" role="status"></p>
```

JavaScript **minh họa**, giả sử server trả JSON theo header `Accept`:

```js
const form = document.querySelector("#feedback");
const status = document.querySelector("#feedback-status");

if (form && status && typeof fetch === "function") {
  let pending = false;

  form.addEventListener("submit", async (event) => {
    if (pending) {
      event.preventDefault();
      return;
    }

    event.preventDefault();
    pending = true;

    const button = form.querySelector('button[type="submit"]');
    if (button) button.disabled = true;
    status.textContent = "Đang gửi góp ý…";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" }
      });

      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }

      const result = await response.json();

      if (!result || result.ok !== true) {
        throw new Error("Server chưa xác nhận.");
      }

      status.textContent = "Góp ý đã gửi thành công.";
      form.reset();
    } catch (error) {
      console.error(error);
      status.textContent =
        "Chưa xác nhận được kết quả. " +
        "Vui lòng kiểm tra trước khi thử gửi lại.";
    } finally {
      pending = false;
      if (button) button.disabled = false;
    }
  });
}
```

### 14.1. Giới hạn sản phẩm thật

- Phải triển khai endpoint trả HTML khi submit thường và JSON khi AJAX theo thiết kế.
- Phải kiểm tra CSRF/quyền/dữ liệu phía server.
- Form nhiều submitter cần xử lý giá trị submitter; `new FormData(form)` trong ví dụ chỉ đủ cho form đơn giản có một nút không mang giá trị nghiệp vụ.
- Cần hiển thị lỗi từng trường khi server trả validation error.
- `fetch` có thể reject sau khi server đã xử lý POST, vì vậy không auto-resubmit.
- Không reset form khi chưa có xác nhận lưu thành công.
- Nếu JavaScript bắt đầu chạy nhưng thất bại trong handler, form nền không tự “chạy lại” sau `preventDefault()`; cần cung cấp cơ chế khôi phục đúng nghiệp vụ.

### 14.2. Vì sao vẫn là enhancement?

Khi JS không chạy, browser gửi form bằng POST tới `/phan-hoi`. Khi JS chạy, trải nghiệm không reload được bổ sung có điều kiện. Nhưng tính chịu lỗi của nhánh AJAX **cần được thiết kế riêng**, không thể chỉ dựa vào sự tồn tại của form nền.

## 15. Fetch GET bổ sung: tải được thì hiển thị, lỗi vẫn có link

Giả sử người học có thể xem danh sách bài liên quan ngay trong trang. **Nền** là một link tới trang liên quan:

```html
<a href="/html/bai-lien-quan" id="related-link">
  Xem toàn bộ bài liên quan
</a>

<button type="button" id="preview-button" hidden>
  Xem nhanh bài liên quan
</button>

<div id="related-preview" aria-live="polite"></div>
```

JavaScript có thể bổ sung nút xem nhanh khi `fetch`, DOM và handler sẵn sàng.

### 15.1. Xử lý cả lỗi HTTP và lỗi mạng

```js
const link = document.querySelector("#related-link");
const button = document.querySelector("#preview-button");
const preview = document.querySelector("#related-preview");

if (
  link && button && preview &&
  typeof fetch === "function"
) {
  button.addEventListener("click", async () => {
    button.disabled = true;
    preview.textContent = "Đang tải bản xem nhanh…";

    try {
      const response = await fetch("/api/related-lessons");

      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }

      const data = await response.json();
      const lessons = Array.isArray(data.lessons)
        ? data.lessons
        : [];

      preview.replaceChildren();

      const title = document.createElement("h2");
      title.textContent = "Các bài liên quan";
      preview.append(title);

      const list = document.createElement("ul");

      for (const lesson of lessons) {
        const item = document.createElement("li");
        item.textContent = String(lesson.title || "");
        list.append(item);
      }

      preview.append(list);
    } catch (error) {
      console.error(error);
      preview.textContent =
        "Không tải được bản xem nhanh. " +
        "Bạn vẫn có thể mở trang bài liên quan.";
    } finally {
      button.disabled = false;
    }
  });

  button.hidden = false;
}
```

### 15.2. Điều gì khiến cách này chịu lỗi?

- Link gốc luôn còn.
- Nút chỉ xuất hiện khi có handler.
- Request thất bại không làm mất nội dung sẵn có.
- Dữ liệu được gắn bằng `textContent`, không ghép thành HTML tin tưởng đầu vào.
- Người dùng biết có đường đi khác.

### 15.3. Cần cải thiện gì để đưa vào sản phẩm thật?

- Nếu muốn các bài trong preview có link, chỉ tạo `a` với URL đã được server/ứng dụng kiểm tra hợp lệ theo chính sách; không lấy URL không tin cậy rồi đưa tùy ý vào DOM.
- Nếu dữ liệu nhiều, giới hạn số mục và quản lý focus/trạng thái.
- Nếu click liên tục, có thể hủy request cũ hoặc kiểm soát phiên tải.
- Không dùng một live region khổng lồ để công bố cả hàng trăm mục mới.
- API cần trả dữ liệu đúng schema và quyền truy cập.

### 15.4. Không che đường nền sau một lần lỗi

Khi GET thất bại, link `/html/bai-lien-quan` vẫn có thể hoạt động vì trang đó có chiến lược server khác. Đừng tự ẩn nó để tạo giao diện “gọn hơn”.

## 16. Trạng thái ẩn, ARIA và focus phải nhất quán

Các cơ chế ẩn khác nhau có tác dụng khác nhau:

- `hidden`: nội dung thường không được trình bày và không nằm trong cây trợ năng khi thực sự được ẩn.
- `display: none`: CSS loại nội dung khỏi layout và cây trợ năng trong trường hợp thông thường.
- `aria-hidden="true"`: thông tin cho accessibility tree, **không nhất thiết** chặn focus hoặc click.
- `inert`: ngăn tương tác/focus trong vùng được áp dụng theo hỗ trợ trình duyệt.

### 16.1. Không dùng `aria-hidden` để “khóa” button

```html
<div aria-hidden="true">
  <button type="button">Gửi</button>
</div>
```

Mẫu trên có thể khiến button vẫn focusable nhưng bị ẩn khỏi công nghệ hỗ trợ. Đây là tình huống gây rối.

### 16.2. Đồng bộ `aria-expanded` và `hidden`

```js
const open = !panel.hidden;
button.setAttribute("aria-expanded", String(open));
```

Nếu `panel.hidden` là true nhưng `aria-expanded` lại true, người dùng screen reader nhận trạng thái sai.

### 16.3. Tránh ẩn cả `body` chờ JS

Sai:

```css
body {
  display: none;
}
```

Sau đó định gọi JS để hiện body. Nếu script lỗi, cả trang biến mất. Đây là **anti-pattern đặc biệt nguy hiểm** với mục tiêu trang chịu lỗi.

### 16.4. Cẩn trọng với nội dung thiết yếu bị ẩn

Nếu chỉ có một đoạn hướng dẫn quan trọng trong `div hidden`, JS lỗi khiến người dùng không đọc được. Dùng `details` native, hiển thị trực tiếp hoặc cung cấp bản truy cập khác đủ thông tin.

## 17. Thông báo trạng thái, lỗi và focus

Khi một enhancement bắt đầu tải dữ liệu, người dùng cần biết điều gì xảy ra. Chỉ in ra Console không giúp người dùng bình thường.

### 17.1. `role="status"` cho cập nhật thông thường

```html
<p id="save-status" role="status"></p>
```

JavaScript:

```js
status.textContent = "Đang lưu bản nháp…";
```

Đây là thông báo không khẩn cấp; tránh tạo hàng chục thông báo trên mỗi phím người dùng gõ.

### 17.2. `role="alert"` cho lỗi cần chú ý

```html
<p id="form-error" role="alert"></p>
```

Dùng khi cần thông báo lỗi quan trọng, không gắn `role=alert` vào mọi cập nhật nhỏ khiến screen reader bị ngắt liên tục.

### 17.3. Hướng focus có chủ đích

Khi chuyển sang một trang lỗi server, heading và vùng tóm tắt lỗi nên được đặt ở vị trí dễ thấy. Khi JS hiển thị form lỗi tại chỗ, có thể chuyển focus tới vùng tóm tắt có `tabindex="-1"` nếu điều đó thực sự hữu ích và đã kiểm thử.

Không tự chuyển focus mỗi lần dữ liệu thay đổi; người dùng có thể bị mất vị trí đang nhập.

### 17.4. Nội dung lỗi cần khả năng hành động

Kém:

```text
Có lỗi xảy ra.
```

Hữu ích hơn:

```text
Chưa tải được bản xem trước.
Bạn vẫn có thể mở bài học qua liên kết bên dưới.
```

Nếu thao tác POST có kết quả không chắc chắn, nói rõ chưa xác nhận thay vì hứa đã thất bại hoàn toàn.

## 18. Mạng chậm: khác với tắt JavaScript

Với no-JS, mã nâng cao không chạy. Với slow-JS, mã có thể đến **vài giây sau** khi HTML đã hiển thị.

### 18.1. Trạng thái trước khi enhancement sẵn sàng

Nên có:

- Nội dung HTML đã đọc được.
- Link thật đã có thể click.
- Form có thể submit.
- Điều khiển nâng cao còn ẩn hoặc được thể hiện như tùy chọn chưa kích hoạt.

Không nên có:

- Spinner toàn trang không bao giờ kết thúc.
- Body bị ẩn bởi class `js-loading` không có cơ chế phục hồi.
- Link nền biến mất ngay khi vừa phát hiện rằng JavaScript “có thể tồn tại”.
- Nút nâng cao hiện nhưng chưa có event handler.

### 18.2. `defer` và module script

```html
<script src="/js/enhance.js" defer></script>
```

hoặc:

```html
<script type="module" src="/js/enhance.mjs"></script>
```

Đây là cách tổ chức thường phù hợp hơn classic script đồng bộ ở đầu `head` khi enhancement phụ thuộc DOM đã parse. Module script thông thường có hành vi trì hoãn thực thi theo mô hình module; vẫn cần kiểm tra graph và lỗi tải.

### 18.3. `async` không giống `defer`

`async` có thể chạy ngay khi tài nguyên đã sẵn sàng, không bảo đảm thứ tự với các script khác hay việc phần DOM phía sau đã được parse xong. Nếu enhancer cần những phần tử trong body, hãy chọn cách tổ chức có thời điểm phù hợp.

### 18.4. Không hứa rằng HTML-first tự loại bỏ mọi chậm

CSS có thể chặn render theo điều kiện, server có thể có TTFB lớn, ảnh có thể chậm decode. Progressive enhancement giảm **sự phụ thuộc chức năng** vào JS, nhưng vẫn phải đo Network waterfall, LCP và trải nghiệm thật để xử lý hiệu năng.

## 19. Offline và Service Worker là lớp bổ sung, không phải nền mặc định

Một Service Worker có thể lưu nội dung đã xem để dùng offline, nhưng chỉ đăng ký Service Worker không đồng nghĩa mọi URL đã có bản dự phòng.

### 19.1. Kiểm tra khả năng đăng ký

```js
if ("serviceWorker" in navigator) {
  navigator.serviceWorker
    .register("/sw.js")
    .catch((error) => {
      console.warn("Không thể đăng ký Service Worker", error);
    });
}
```

Tệp `/sw.js` phải tồn tại, đáp ứng yêu cầu secure context/scope và có chiến lược fetch/cache thực sự. Mã trên **không tự tạo offline support**.

### 19.2. Không coi “lưu trong trình duyệt” là “đã lưu trên server”

Nếu ứng dụng cho phép soạn bản nháp offline:

- Phải phân biệt bản nháp cục bộ với dữ liệu đã đồng bộ.
- Thông báo rõ tình trạng đang chờ gửi.
- Bảo vệ dữ liệu nhạy cảm và kiểm soát thời hạn lưu.
- Thiết kế xử lý xung đột và gửi trùng khi đồng bộ.
- Chỉ xác nhận thành công khi server trả trạng thái tin cậy.

### 19.3. Không ép người dùng cài PWA để đọc tài liệu

Nếu mục tiêu là đọc bài học HTML công khai, URL bình thường nên mở được qua browser. Offline/PWA là tiện ích khi phù hợp, không phải điều kiện bắt buộc cho tài liệu cơ bản.

## 20. Ảnh và đa phương tiện cần bản thay thế phù hợp

### 20.1. Ảnh có alt đúng nghĩa

```html
<figure>
  <img
    src="/images/dom-tree.webp"
    alt="Cây DOM gồm phần tử html, head và body"
    width="960"
    height="540">

  <figcaption>
    DOM biểu diễn cấu trúc các nút sau khi HTML được phân tích.
  </figcaption>
</figure>
```

Khi ảnh lỗi hoặc người dùng không nhìn thấy ảnh, alt và phần giải thích bằng chữ vẫn có ích. Với sơ đồ phức tạp, cần bổ sung nội dung thay thế chi tiết, không chỉ viết `alt="image"`.

### 20.2. Video có điều khiển và đường đọc nội dung

```html
<video controls preload="metadata" width="800" height="450">
  <source src="/media/html-intro.webm" type="video/webm">
  <source src="/media/html-intro.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/html-intro-vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default>

  <p>
    Trình duyệt không phát được video.
    <a href="/media/html-intro.mp4">Tải video</a>.
  </p>
</video>

<p>
  <a href="/html/video-transcript">
    Đọc bản văn nội dung video
  </a>.
</p>
```

Bản transcript phải thực sự có nội dung và được triển khai. Không dùng video làm nguồn duy nhất của hướng dẫn quan trọng mà thiếu phụ đề và nội dung tương đương khi cần.

### 20.3. Đừng preload mọi tài nguyên để “chịu lỗi”

Tải tất cả video, ảnh và font ngay đầu trang có thể làm mạng chậm thêm. Khả năng chịu lỗi cần **ưu tiên nội dung cốt lõi và tài nguyên đúng nhu cầu**, không phải yêu cầu browser tải mọi thứ sớm.

## 21. Kiểm soát enhancement qua nhiều bước

Giả sử tính năng xem trước cần:

1. Module JS tải.
2. Trình duyệt có các API cần thiết.
3. API trả dữ liệu.
4. DOM preview được dựng.
5. Handler được gắn.
6. Trạng thái hiển thị được chuyển sang giao diện mới.

Nếu ẩn link gốc ngay ở bước 1, đến bước 3 server trả lỗi thì giao diện có thể không còn cách nào cho người dùng tiếp tục.

### 21.1. Mẫu nâng cấp nguyên tử

```text
Giữ đường HTML nền
        │
        ▼
Kiểm tra khả năng + DOM
        │
        ▼
Chuẩn bị dữ liệu/handler
        │
  ┌─────┴──────┐
 Thành công    Lỗi
     │          │
     ▼          ▼
Hiện tiện ích  Giữ đường nền
và chỉ ẩn nền
nếu thật sự cần
```

### 21.2. Giữ link đồng thời có thể là phương án tốt nhất

Nếu nút xem nhanh và link đến bài đầy đủ đều hữu ích, hãy giữ cả hai. Không phải enhancement nào cũng cần “thay thế” giao diện gốc.

### 21.3. Cleanup khi enhancement không còn hợp lệ

Nếu widget mở một cửa sổ hay đăng ký listener toàn cục, ứng dụng phức tạp cần dọn trạng thái khi component bị hủy, khi URL thay đổi hoặc khi người dùng rời trang. Không để handler cũ gọi tới DOM không còn tồn tại.

## 22. Tình huống: đặt lịch hẹn có dữ liệu thay đổi

Ứng dụng cho xem giờ trống và gửi đặt lịch. Nếu mọi thứ chỉ có sau một bundle JS, khi JS lỗi người dùng hoàn toàn không thể đặt.

### 22.1. Form nền từ server

```html
<main>
  <h1>Đặt lịch tư vấn</h1>
  <p>Chọn một khung giờ còn trống.</p>

  <form action="/lich-hen/dat" method="post">
    <fieldset>
      <legend>Khung giờ</legend>

      <label>
        <input
          type="radio"
          name="slot"
          value="morning"
          required>
        Buổi sáng
      </label>

      <label>
        <input
          type="radio"
          name="slot"
          value="afternoon">
        Buổi chiều
      </label>
    </fieldset>

    <button type="submit">Gửi yêu cầu</button>
  </form>
</main>
```

### 22.2. Enhancement có thể thêm gì?

- Cập nhật danh sách giờ còn trống ngay.
- Hiển thị cảnh báo khi một khung giờ vừa hết chỗ.
- Xem chi tiết lịch trước khi gửi.
- Nhắc kiểm tra thông tin.

Nhưng **server vẫn phải xác nhận slot còn trống ở thời điểm POST** và bảo vệ việc đặt trùng. HTML render trước không phải bảo đảm dữ liệu còn mới.

### 22.3. POST đã xử lý nhưng response lỗi

Không tự gửi lại. Cần cơ chế tra cứu trạng thái/idempotency và thông báo rằng kết quả chưa được xác nhận, tránh tạo hai lịch.

### 22.4. Không nhầm offline với thành công

Nếu người dùng đang offline, có thể lưu bản nháp chọn giờ cục bộ nhưng không nói đã đặt thành công. Khung giờ có thể bị người khác chọn khi họ nối mạng trở lại.

## 23. Ví dụ hoàn chỉnh: danh sách bài học có lọc nhanh tùy khả năng

Yêu cầu:

- Tiêu đề và danh sách bài có ngay trong HTML.
- Form GET tìm toàn khóa học qua server.
- JavaScript chỉ lọc **các bài đã render**.
- Nút Xóa lọc chỉ hiện sau khi handler có sẵn.
- Phần mẹo mở bằng `details` native.
- CSS làm bố cục đẹp hơn mà không thay trình tự DOM.
- Link, form, nội dung vẫn dùng khi CSS/JS/ảnh lỗi.

### 23.1. `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1">

  <title>Khóa HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Danh sách bài HTML có nâng cấp lọc nhanh tùy khả năng.">

  <link rel="stylesheet" href="/assets/lessons.css">
  <script type="module" src="/js/lessons.mjs"></script>
</head>

<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/html">Khóa HTML</a>
      <a href="/tro-giup">Trợ giúp</a>
    </nav>
  </header>

  <main id="main">
    <h1>Danh sách bài học HTML</h1>

    <p>
      Chọn bài từ liên kết.
      Lọc nhanh là tiện ích bổ sung khi JavaScript chạy.
    </p>

    <form action="/tim-kiem" method="get">
      <label for="search">Tìm bài học</label>
      <input
        id="search"
        name="q"
        type="search"
        autocomplete="off">
      <button type="submit">Tìm trên toàn khóa</button>
    </form>

    <button id="clear" type="button" hidden>
      Xóa lọc nhanh
    </button>

    <p id="search-status" role="status"></p>

    <section aria-labelledby="lesson-heading">
      <h2 id="lesson-heading">Các bài đang hiển thị</h2>

      <ul id="lessons">
        <li data-title="Cấu trúc tài liệu">
          <a href="/html/cau-truc">Cấu trúc tài liệu</a>
        </li>

        <li data-title="Liên kết và điều hướng">
          <a href="/html/lien-ket">Liên kết và điều hướng</a>
        </li>

        <li data-title="Biểu mẫu HTML">
          <a href="/html/bieu-mau">Biểu mẫu HTML</a>
        </li>

        <li data-title="Trang chịu lỗi">
          <a href="/html/trang-chiu-loi">Trang chịu lỗi</a>
        </li>
      </ul>
    </section>

    <details>
      <summary>Mẹo khi mạng chậm</summary>
      <p>
        Liên kết và nội dung chính vẫn dùng được
        dù JavaScript lọc nhanh không tải.
      </p>
    </details>

    <figure>
      <img
        src="/images/semantic-html.webp"
        alt="Sơ đồ header, main và footer của tài liệu"
        width="800"
        height="450"
        loading="lazy">

      <figcaption>
        Trang HTML có cấu trúc theo vai trò nội dung.
      </figcaption>
    </figure>
  </main>

  <footer>
    <p>Học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 23.2. `/js/lessons.mjs`

```js
const input = document.querySelector("#search");
const list = document.querySelector("#lessons");
const clear = document.querySelector("#clear");
const status = document.querySelector("#search-status");

if (input && list && clear && status) {
  const items = [...list.querySelectorAll("li[data-title]")];

  function normalize(text) {
    return text.toLocaleLowerCase("vi").trim();
  }

  function filter() {
    const query = normalize(input.value);
    let visible = 0;

    for (const item of items) {
      const title = normalize(item.dataset.title || "");
      const matches = title.includes(query);

      item.hidden = !matches;
      if (matches) visible += 1;
    }

    status.textContent = query
      ? "Có " + visible + " bài khớp trong danh sách hiển thị."
      : "";
  }

  input.addEventListener("input", filter);

  clear.addEventListener("click", () => {
    input.value = "";
    filter();
    input.focus();
  });

  // Khả năng nâng cấp đã có: hiện nút tùy chọn.
  clear.hidden = false;
}
```

### 23.3. `/assets/lessons.css`

```css
body {
  max-width: 48rem;
  margin-inline: auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

a:focus-visible,
button:focus-visible,
input:focus-visible,
summary:focus-visible {
  outline: 3px solid #0b57a9;
  outline-offset: 3px;
}

img {
  max-width: 100%;
  height: auto;
}

form {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: 0.75rem;
}

@supports (display: grid) {
  @media (min-width: 40rem) {
    #lessons {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 0.75rem;
    }
  }
}
```

### 23.4. Kịch bản không có JS

Người dùng vẫn:

1. Đọc tiêu đề và danh sách.
2. Mở link bài học.
3. Gửi form GET tới trang tìm kiếm.
4. Mở mẹo bằng `details`.

Nút Xóa lọc nhanh vẫn ẩn và không tạo nút chết.

### 23.5. Kịch bản không có CSS

Nội dung vẫn có thứ tự DOM, các link và form dùng được. `details` native không cần CSS; ảnh vẫn có alt/figcaption.

### 23.6. Những giới hạn cần công bố

- Các URL bài học và endpoint tìm kiếm phải tồn tại thực tế.
- Danh sách lọc client chỉ là những `li` đã render, không phải toàn khóa.
- Với hàng nghìn bài, lọc trên mỗi phím có thể tốn CPU.
- Live region có thể được cập nhật quá thường xuyên khi người dùng gõ nhanh.
- Server vẫn cần kiểm tra dữ liệu và bảo vệ nội dung.
- CSS mẫu không thay cho kiểm thử tương phản, responsive và zoom của sản phẩm.

## 24. Ma trận kiểm thử chịu lỗi

| Ca | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| Tắt JavaScript | Disable JS, reload | Link/form/nội dung nền dùng được |
| Script `404` | Chặn JS trong Network | Nút JS-only vẫn ẩn |
| Script tải chậm | Throttle mạng | HTML nền dùng được trước khi JS đến |
| JS exception khi init | Gây lỗi trong môi trường test | Không làm mất link hoặc form |
| CSS `404` | Chặn stylesheet | DOM có thứ tự đọc đúng |
| Ảnh `404` | Chặn ảnh | Alt/figcaption và văn bản thay thế còn có nghĩa |
| Thiếu `dialog.showModal` | Thử browser không hỗ trợ | Link trợ giúp vẫn hoạt động |
| API trả 500 | Mock response lỗi | Không báo thành công giả |
| Mạng lỗi khi fetch | Offline/abort phù hợp | Thông báo và đường đi khác còn |
| POST response mất | Giả lập server xử lý rồi client lỗi | Không auto POST lại |
| Form sai dữ liệu | Gửi trường sai | Server báo lỗi và cho sửa |
| Keyboard | Tab, Shift+Tab, Enter, Space | Điều khiển và focus hợp lý |
| Screen reader | Đọc heading, label, status | Tên, vai trò, trạng thái đúng |
| Zoom 200–400% | Phóng to, viewport hẹp | Không mất nội dung/cản tác vụ |
| Reduced motion | Bật reduce motion | Không phụ thuộc animation |
| Back/Reload | Điều hướng và quay lại | Không tự lặp giao dịch |
| Dữ liệu cache cũ | Giả lập thông tin thay đổi | Server kiểm tra lại trước quyết định |
| Máy yếu | Giảm CPU/thiết bị thực | Nội dung cơ bản không kẹt trong JS |

### 24.1. No-JS khác slow-JS

Khi no-JS, handler không bao giờ chạy. Khi slow-JS, giao diện **có thể chuyển trạng thái muộn**. Nếu link đã bị ẩn bằng CSS trước khi script sẵn sàng, người dùng có thể mắc kẹt nhiều giây, dù script cuối cùng sẽ tải được.

### 24.2. Đừng chỉ dùng automated checks

Các công cụ tự động có thể phát hiện một phần lỗi markup và ARIA, nhưng không thay việc bấm bằng bàn phím, dùng screen reader, mô phỏng mất mạng hoặc xác minh form submit tới endpoint thật.

### 24.3. Ghi rõ điều kiện thử nghiệm

Lưu URL, browser/version, viewport, tình trạng cache, Service Worker, network throttling, trạng thái đăng nhập và kết quả thực của server. Không suy rằng một browser desktop đại diện mọi môi trường.

## 25. Đo khả năng chịu lỗi bằng kết quả tác vụ

Tối ưu độ bền không chỉ là giảm lỗi Console. Hãy quan sát:

- **Tỷ lệ hiển thị nội dung cốt lõi.**
- **Tỷ lệ hoàn tất tác vụ**, gồm cả khi JS không hoạt động.
- Tỷ lệ script/module load failure.
- Tỷ lệ người dùng sử dụng đường nền.
- Thời gian từ navigation đến nội dung đọc được.
- Thời gian và thành công của form submit.
- LCP/INP trên các thiết bị phù hợp.
- Những lần POST có kết quả chưa xác định.

### 25.1. Bài toán minh họa

Trong 2.000 lượt kiểm thử:

- 1.700 lượt hoàn tất với JS nâng cao.
- 200 lượt JS không hoạt động nhưng dùng HTML/server để hoàn tất.
- 100 lượt không hoàn tất.

Tỷ lệ hoàn tất:

\[
\frac{1700+200}{2000}\times100\%=95\%
\]

Tỷ lệ hoàn tất trong nhóm dùng fallback tính trên tổng lượt:

\[
\frac{200}{2000}\times100\%=10\%
\]

Nếu thiết kế cũ khiến 200 lượt đó cũng thất bại, tỷ lệ hoàn tất có thể giảm **10 điểm phần trăm** dưới những giả định tương đương. Đây là **số liệu luyện tập**, không phải benchmark của một website thật.

### 25.2. Không dùng “JS bundle tải xong” làm định nghĩa thành công

JS tải đủ nhưng form gửi thất bại, focus bị kẹt hoặc nội dung không thể đọc vẫn là trải nghiệm lỗi. Kết quả nên gắn với **việc người dùng thực hiện được mục tiêu**.

### 25.3. Không thu thập dữ liệu nhạy cảm khi đo

Không log mật khẩu, OTP, token, payload cá nhân hoặc URL chứa dữ liệu nhạy cảm. Dùng số liệu tổng hợp được kiểm soát theo chính sách riêng tư.

## 26. Các sai lầm phổ biến

**“Progressive enhancement nghĩa là không dùng JavaScript.”** Sai. JavaScript vẫn hữu ích; chỉ không nên là điều kiện duy nhất cho mọi tác vụ cốt lõi.

**“Có `noscript` là đủ.”** Không. `noscript` không xử lý trường hợp JS được bật nhưng script lỗi runtime.

**“Có `fetch` thì mọi request sẽ thành công.”** Không. Cần kiểm tra HTTP status, dữ liệu và lỗi mạng.

**“Dựa vào tên browser đủ để xác định hỗ trợ.”** Không bằng kiểm tra method/API cụ thể.

**“`navigator.onLine` bảo đảm server truy cập được.”** Không.

**“`href="#"` là link fallback hợp lệ.”** Không nếu mục tiêu là tới một trang thật.

**“`div onclick` tương đương button.”** Không. Native keyboard, focus và semantics khác.

**“Button JS-only có thể hiện sẵn khi HTML tải.”** Dễ thành điều khiển chết nếu mã không tải.

**“Ẩn cả body tới khi JS xong sẽ tránh lỗi hiển thị.”** Có thể biến mọi lỗi JS thành trang trắng.

**“`aria-hidden` chặn mọi tương tác.”** Không nhất thiết.

**“Thêm ARIA là đủ để widget tự viết dùng được.”** ARIA không tự gắn keyboard behavior/focus.

**“`required` đủ để bảo vệ server.”** Không; server phải validate và kiểm tra quyền.

**“`id` thay được `name` khi gửi form.”** Không.

**“`preventDefault()` luôn an toàn nếu sau đó gọi fetch.”** Không. Fetch và code có thể thất bại.

**“Fetch Promise resolve nghĩa là HTTP thành công.”** Không; cần `response.ok`.

**“Network error sau POST nghĩa là server chưa lưu.”** Không có căn cứ.

**“Abort request đồng nghĩa server rollback.”** Không.

**“Giao diện client lọc ba bài là đã tìm toàn hệ thống.”** Không.

**“CSS Grid không hỗ trợ thì nội dung phải biến mất.”** Không nếu có block fallback.

**“Ảnh có `alt="image"` là đủ cho mọi sơ đồ.”** Không; sơ đồ chứa dữ liệu cần nội dung tương đương.

**“Bật Service Worker là có offline support hoàn chỉnh.”** Không; cần cache/fetch strategy và tính nhất quán dữ liệu.

**“Trang LCP tốt chắc chắn chịu lỗi.”** Không. Hiệu năng và khả năng hoàn tất tác vụ là hai trục khác nhau.

## 27. Bài tập thực hành

### Bài 1: Phân loại cốt lõi và nâng cao

Một trang bài học có tiêu đề, nội dung bài, link bài tiếp theo, form gửi đáp án, bộ lọc nhanh, animation và mẹo có thể mở. Hãy phân loại chức năng nào cần đường HTML nền và chức năng nào có thể nâng cao.

### Bài 2: Sửa link giả

Cho:

```html
<div onclick="openLesson()">Bài 2</div>
```

Hãy sửa để người dùng điều hướng được dù JavaScript không tải, đồng thời nêu lợi ích bàn phím và mở tab mới.

### Bài 3: Button JS-only

Cho:

```html
<button id="extra">Xem thêm</button>
<div id="panel" hidden>Thông tin bổ sung.</div>
<script src="/extra.js"></script>
```

Hãy đề xuất hai cách sửa: một bằng phần tử native và một bằng nâng cấp có điều kiện.

### Bài 4: Kiểm tra hỗ trợ dialog

Viết điều kiện kiểm tra `HTMLDialogElement.prototype.showModal` mà không throw ở browser thiếu API. Đưa ra fallback cho trang `/tro-giup`.

### Bài 5: CSS fallback

Viết CSS dùng block layout mặc định rồi kích hoạt Grid hai cột cho viewport từ `40rem` nếu hỗ trợ Grid.

### Bài 6: Form GET

Viết form GET tìm bài bằng tham số `q` tại `/tim-kiem` có label và submit button. Vì sao không cần JS để tạo URL tìm kiếm?

### Bài 7: Form POST

Form có `input id=email` nhưng thiếu `name` và button `type=button` chỉ gọi fetch. Hãy sửa để POST tới `/dang-ky` khi JS tắt.

### Bài 8: HTTP error

Cho:

```js
const response = await fetch("/api/lessons");
const lessons = await response.json();
console.log("Thành công");
```

Nêu hai thiếu sót và viết lại trong async function có xử lý HTTP error/network error.

### Bài 9: Trùng POST

Một AJAX POST bị lỗi mạng sau khi gửi. Có nên tự submit form HTML lần nữa không? Nêu giải pháp an toàn.

### Bài 10: Vùng trạng thái

Một danh sách được lọc khi gõ. Thêm vùng status để thông báo số mục khớp cho công nghệ hỗ trợ mà không dùng alert cho từng phím.

### Bài 11: Hỗ trợ API nhưng bị từ chối

`navigator.clipboard.writeText` tồn tại nhưng Promise reject. Vì sao feature detection chưa đủ? Người dùng cần đường thay thế nào?

### Bài 12: JavaScript chậm

CSS ẩn toàn bộ `body` tới khi `window.onload` chạy. Trình duyệt tải JS mất 10 giây. Hãy nêu rủi ro và cách tổ chức lại.

### Bài 13: Ảnh lỗi

Một sơ đồ quy trình A→B→C chỉ có `alt="diagram"`. Hãy thiết kế lại để người dùng hiểu khi ảnh lỗi.

### Bài 14: Offline

Một website khẳng định “Đã đăng ký Service Worker nên gửi form khi offline cũng đã lưu server”. Hãy chỉ ra điểm sai.

### Bài 15: Ma trận kiểm thử

Liệt kê ít nhất tám ca để kiểm tra trang có form tìm kiếm GET và bộ lọc JavaScript, bao gồm JS chậm, JS lỗi, CSS lỗi, bàn phím và screen reader.

### Bài 16: Tính tỷ lệ hoàn tất

Trong 1.500 phiên:
- 1.200 phiên chạy JS và hoàn tất.
- 180 phiên JS lỗi nhưng form nền hoạt động và hoàn tất.
- 120 phiên không hoàn tất.

Tính tỷ lệ hoàn tất và tỷ lệ đóng góp của nhóm fallback trên tổng phiên.

### Bài 17: Dialog nâng cao

Thiết kế HTML có link trợ giúp và button mở dialog `hidden`. Nêu thứ tự gắn handler và đổi trạng thái để link không biến mất khi JS lỗi.

### Bài 18: Nâng cấp nhiều bước

Tính năng preview cần tải module, gọi API, dựng DOM và gắn handler. Hãy đề xuất thứ tự nâng cấp sao cho lỗi ở bước API không khóa đường nền.

## 28. Đáp án tham khảo

### Đáp án bài 1

Cốt lõi: tiêu đề, nội dung bài, link bài tiếp, form gửi và phần mẹo nếu nó bắt buộc để học. HTML nền có thể dùng `details` cho mẹo. Bộ lọc tức thời và animation là tiện ích bổ sung, không nên ngăn đọc hoặc gửi form.

### Đáp án bài 2

```html
<a href="/html/bai-2">Bài 2</a>
```

Link tự hỗ trợ Enter, Tab, bookmark, history, mở tab mới và sao chép địa chỉ; không phụ thuộc handler.

### Đáp án bài 3

Native:

```html
<details>
  <summary>Xem thêm</summary>
  <p>Thông tin bổ sung.</p>
</details>
```

Enhancement: giữ link tới một trang có nội dung đầy đủ, khai báo button `hidden`, sau khi gắn handler cập nhật panel/`aria-expanded` mới hiện button.

### Đáp án bài 4

```js
const supported =
  typeof HTMLDialogElement !== "undefined" &&
  typeof HTMLDialogElement.prototype.showModal === "function";
```

HTML phải có sẵn `<a href="/tro-giup">Trợ giúp</a>`. Nếu hỗ trợ và handler đã gắn thì có thể hiện button mở dialog; nếu không, link vẫn hoạt động.

### Đáp án bài 5

```css
.cards {
  display: block;
}

@supports (display: grid) {
  @media (min-width: 40rem) {
    .cards {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1rem;
    }
  }
}
```

### Đáp án bài 6

```html
<form action="/tim-kiem" method="get">
  <label for="q">Tìm bài</label>
  <input id="q" name="q" type="search">
  <button type="submit">Tìm</button>
</form>
```

Browser tạo query string từ dữ liệu form; server phải xử lý và trả HTML kết quả.

### Đáp án bài 7

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input
    id="email"
    name="email"
    type="email"
    required>
  <button type="submit">Đăng ký</button>
</form>
```

Máy chủ kiểm tra dữ liệu và các bảo vệ liên quan, không coi client validation là đủ.

### Đáp án bài 8

Thiếu kiểm tra `response.ok` và xử lý lỗi mạng/parse. Ví dụ:

```js
async function getLessons() {
  try {
    const response = await fetch("/api/lessons");

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    return await response.json();
  } catch (error) {
    console.error("Không tải được bài học", error);
    return null;
  }
}
```

Trong UI thực, hiển thị lỗi có hướng tiếp tục, không chỉ log Console.

### Đáp án bài 9

Không tự động POST lại: server có thể đã xử lý. Cần thông báo kết quả chưa xác nhận, giữ dữ liệu, hỗ trợ tra cứu trạng thái và dùng idempotency key hoặc kiểm tra trùng ở server khi phù hợp.

### Đáp án bài 10

```html
<p id="filter-status" role="status"></p>
```

JS cập nhật `textContent` bằng số mục đang khớp. Với gõ nhanh, cân nhắc debounce để hạn chế thông báo dồn dập; không dùng `role=alert` cho cập nhật thường xuyên.

### Đáp án bài 11

API có thể tồn tại nhưng không được cấp quyền hoặc ngữ cảnh không phù hợp. Dùng `try/catch` khi gọi `writeText`, giữ text có thể chọn và giải thích cách tự copy khi lệnh thất bại.

### Đáp án bài 12

Ẩn toàn bộ body làm trang trắng trong lúc chờ, và có thể trắng mãi nếu JS lỗi. Nên render nội dung HTML trước, dùng CSS chỉ để trình bày, và hiện các điều khiển JS-only sau khi handler hoạt động.

### Đáp án bài 13

```html
<figure>
  <img
    src="/images/process.webp"
    alt="Quy trình xử lý từ A qua B đến C"
    width="900"
    height="500">

  <figcaption>Ba bước xử lý dữ liệu</figcaption>
</figure>

<ol>
  <li>A: Nhận dữ liệu.</li>
  <li>B: Kiểm tra và xử lý.</li>
  <li>C: Hiển thị kết quả.</li>
</ol>
```

Danh sách truyền đạt ý nghĩa ngay cả khi ảnh không tải.

### Đáp án bài 14

Service Worker đăng ký không có nghĩa request được lưu lên server. Cần chính sách offline/cache, lưu cục bộ an toàn, hàng đợi đồng bộ, xử lý xác thực và trùng tác vụ, cùng xác nhận từ server. Không nói đã lưu nếu mới lưu ở thiết bị.

### Đáp án bài 15

Các ca: no-JS, JS tải chậm, JS 404, CSS 404, API 500, form GET ở server, keyboard Tab/Enter, screen reader cho heading/label/status, viewport nhỏ/zoom, giảm chuyển động, server validation và Back/Reload.

### Đáp án bài 16

Số phiên hoàn tất:

\[
1200+180=1380
\]

Tỷ lệ hoàn tất:

\[
1380/1500\times100\%=92\%
\]

Nhóm fallback đóng góp:

\[
180/1500\times100\%=12\%
\]

Đây là 12% **tổng phiên**, không phải “12% người dùng JS lỗi” nếu mẫu số của nhóm JS lỗi chưa được xác định riêng.

### Đáp án bài 17

HTML có link `href="/tro-giup"`, button `hidden` và `dialog`. JS kiểm tra `showModal`, tìm đúng element, gắn handler mở/đóng, rồi mới hiện button và ẩn link nếu thật sự muốn thay thế. Nếu bất kỳ bước nào thất bại, link vẫn hiện.

### Đáp án bài 18

Giữ link nền trước. Kiểm tra API/DOM; tải module; gọi API và kiểm tra `response.ok`; dựng UI; gắn handler; xác nhận đã sẵn sàng; **sau cùng** mới hiện button hoặc chuyển trạng thái. Nếu API lỗi, hiển thị thông báo không gián đoạn và giữ link nền.

## 29. Checklist trước khi xuất bản

1. **Tác vụ cốt lõi:** người dùng phải đọc, tìm, điều hướng, gửi gì?
2. **Nội dung:** heading và chữ quan trọng có trong HTML nguồn?
3. **Landmark:** `main`, `nav` và cấu trúc có nghĩa?
4. **Link:** có `a href` thật cho điều hướng?
5. **Button:** dùng `button type="button"` cho hành động tại chỗ?
6. **JS-only:** chỉ hiện điều khiển sau khi handler sẵn sàng?
7. **Native:** đã cân nhắc `details`, form, `dialog` khi phù hợp?
8. **Form:** có action, method, name và submitter đúng?
9. **Server:** xử lý form không JavaScript và kiểm tra dữ liệu?
10. **CSRF/quyền:** có bảo vệ theo nhu cầu nghiệp vụ?
11. **Feature detection:** kiểm tra API/method, không đoán browser?
12. **Runtime:** xử lý permission, exception, HTTP/network error?
13. **Fetch:** có kiểm tra `response.ok`?
14. **POST:** không tự gửi lại khi trạng thái chưa rõ?
15. **Trạng thái:** có thông báo đang tải/thành công/lỗi rõ?
16. **Live region:** không thông báo quá nhiều hoặc dùng alert vô cớ?
17. **Focus:** có thể thao tác bằng bàn phím và focus hiển thị?
18. **Hidden/ARIA:** trạng thái ẩn và `aria-expanded` nhất quán?
19. **CSS fallback:** block layout đọc được khi Grid không hỗ trợ?
20. **Reduced motion:** animation không phải nguồn thông tin duy nhất?
21. **DOM order:** đọc hợp lý khi CSS bị chặn?
22. **Ảnh:** có alt và bản chữ cho hình phức tạp?
23. **Video:** có controls, caption/transcript phù hợp?
24. **JS 404:** trang không trống và không có nút chết?
25. **Slow JS:** link/form nền dùng được trước khi code chạy?
26. **CSS 404:** nội dung còn dùng được?
27. **API 500:** không báo thành công giả?
28. **Offline:** không nói đã đồng bộ khi mới lưu cục bộ?
29. **Server error:** có thể sửa lỗi mà không mất dữ liệu hợp lệ?
30. **Back/Reload:** không lặp giao dịch ngoài ý muốn?
31. **Keyboard:** Tab/Enter/Space đã được kiểm thử?
32. **Screen reader:** heading, label, role, state và status đã thử?
33. **Viewport/zoom:** không mất thông tin ở màn hình hẹp?
34. **LCP/INP:** enhancement không làm trang nguồn kém đi đáng kể?
35. **Telemetry:** không thu mật khẩu/token/dữ liệu nhạy cảm?
36. **Endpoint:** link và form action trong ví dụ sản phẩm đã triển khai thật?
37. **Fallback:** đường nền hoàn tất tác vụ, không chỉ hiển thị cảnh báo?
38. **Bảo trì:** biết tính năng nào là cốt lõi, tính năng nào có thể bỏ?
39. **Tái thử:** kiểm tra nhiều browser, thiết bị và chế độ mạng?
40. **Hiệu quả:** đo tỷ lệ hoàn tất tác vụ, không chỉ việc JS tải thành công?

## 30. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Forms:** https://html.spec.whatwg.org/multipage/forms.html
- **WHATWG HTML Living Standard — Interactive elements, details và dialog:** https://html.spec.whatwg.org/multipage/interactive-elements.html
- **MDN — HTML and accessibility:** https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility/HTML
- **MDN — Client-side form validation:** https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation
- **MDN — Using the Fetch API:** https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch
- **MDN — CSS `@supports`:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@supports
- **MDN — CSS.supports():** https://developer.mozilla.org/en-US/docs/Web/API/CSS/supports_static
- **MDN — HTMLDialogElement.showModal():** https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/showModal
- **MDN — Navigator.onLine:** https://developer.mozilla.org/en-US/docs/Web/API/Navigator/onLine
- **MDN — FormData:** https://developer.mozilla.org/en-US/docs/Web/API/FormData
- **W3C WAI — Forms Concepts:** https://www.w3.org/WAI/tutorials/forms/
- **W3C WAI — WCAG 2.2:** https://www.w3.org/TR/WCAG22/

Những URL trong ví dụ là đường dẫn minh họa, không tự tạo endpoint server. Website thật cần triển khai, kiểm thử và kiểm soát dữ liệu đúng nghiệp vụ. Tài liệu tiêu chuẩn và mức hỗ trợ trình duyệt có thể thay đổi; cần kiểm tra trên môi trường mục tiêu. Những mẫu JS ở đây nhằm giải thích nguyên tắc, không thay toàn bộ công việc QA học thuật, kiểm thử bảo mật và vận hành sản xuất.

**Ghi nhớ:** Progressive enhancement không đòi hỏi bỏ JavaScript. Nó yêu cầu **đường sử dụng đáng tin từ HTML và máy chủ trước**, rồi bổ sung hành vi theo **khả năng thực sự có và trạng thái chạy thực tế**. Giữ link có URL, form có action/method/name, thành phần native và nội dung chữ đầy đủ; chỉ hiện button phụ thuộc JS khi handler đã sẵn sàng. Đừng chặn submit nếu chưa có chiến lược lỗi, đừng tự POST lại khi server có thể đã xử lý, và đừng báo thành công thiếu xác nhận. Một trang chịu lỗi là trang mà người dùng vẫn hiểu và hoàn tất tác vụ cốt lõi khi JS chậm hoặc lỗi, CSS và ảnh không tải hoặc browser không hỗ trợ một API nâng cao.
