# Giới hạn của ARIA khi hành vi bàn phím chưa được triển khai

Trong chương **ARIA trong HTML** của học phần **WEB_HTML**, chúng ta tìm hiểu một nguyên tắc quan trọng: **ARIA có thể mô tả vai trò, tên, trạng thái và quan hệ của thành phần cho công nghệ hỗ trợ, nhưng không tự tạo ra hành vi bàn phím hoặc cơ chế điều khiển của HTML gốc.**

Chẳng hạn, một `<div role="button">` có thể được trình đọc màn hình công bố là “nút”, nhưng người dùng chưa chắc dùng được nó bằng **Tab, Enter hoặc Space**. Tương tự, đặt `aria-expanded="true"` không tự làm nội dung mở ra; `role="dialog" aria-modal="true"` không tự giữ focus trong hộp thoại hoặc vô hiệu hóa trang phía sau.

Lỗi này đặc biệt nguy hiểm vì giao diện **có vẻ đã được hỗ trợ tiếp cận** khi nhìn vào DOM hoặc đọc tên bằng trình đọc màn hình, nhưng tác vụ thật lại chỉ thực hiện được bằng chuột. Để xây dựng **WEB_HTML đúng ngữ nghĩa, dễ tiếp cận và hoạt động khi mạng/script gặp lỗi**, hãy ưu tiên điều khiển HTML native, chỉ dùng ARIA để bổ sung những thông tin mà HTML gốc chưa thể biểu đạt, và kiểm tra **hành vi thực tế**.

Sau bài học, bạn có thể:

- Phân biệt **ngữ nghĩa ARIA**, **khả năng nhận focus**, **hành vi bàn phím** và **hành động nghiệp vụ**.
- Giải thích vì sao `role="button"`, `tabindex="0"`, `aria-expanded`, `aria-pressed`, `aria-selected` và `aria-modal` không tự cung cấp hành vi tương ứng.
- Dùng đúng `<button>`, `<a href>`, `<input>`, `<select>`, `<details>` và `<dialog>` thay vì tái tạo chúng từ `div` hoặc `span`.
- Nhận biết yêu cầu bàn phím của các mẫu tương tác **button, checkbox, disclosure, tabs, menu và dialog**.
- Thiết kế focus, trạng thái ARIA và thông báo lỗi **đồng bộ với trạng thái thật** của giao diện.
- Xây dựng ví dụ có **HTML dùng được ngay**, JavaScript chỉ nâng cấp tính năng phụ; thử bằng bàn phím và DevTools.
- Nêu giới hạn của kiểm tra tự động và xác minh các thao tác quan trọng theo WCAG/WAI-ARIA.

## 1. Bốn lớp khác nhau của một điều khiển

Khi đánh giá một thành phần giao diện, hãy hỏi bốn câu riêng:

1. **Nó là gì?** Ví dụ “nút Lưu”, “ô chọn”, “thẻ đang chọn”, “hộp thoại”.
2. **Người dùng đến được nó bằng cách nào?** Tab, phím mũi tên, con trỏ, cảm ứng hay cơ chế điều khiển khác?
3. **Người dùng kích hoạt hoặc thay đổi nó bằng cách nào?** Enter, Space, mũi tên, Escape, click?
4. **Điều gì thật sự xảy ra?** Lưu dữ liệu, mở nội dung, đổi lựa chọn, đóng hộp thoại; trạng thái có được cập nhật đúng không?

ARIA chủ yếu giúp diễn đạt **câu 1** và một phần thông tin trạng thái/quan hệ cần cho công nghệ hỗ trợ. Nó **không tự giải quyết** câu 2–4.

| Công cụ | Cung cấp chủ yếu | **Không tự cung cấp** |
| --- | --- | --- |
| `role="button"` | Vai trò nút trong cây truy cập được. | Focus bằng Tab, Enter/Space, click, submit form, trạng thái disabled thực. |
| `aria-label="Lưu"` | Tên truy cập được trong ngữ cảnh được phép. | Nút thật, focus, hành vi lưu. |
| `tabindex="0"` | Đưa phần tử vào thứ tự focus tuần tự. | Vai trò nút, thao tác Enter/Space, quy tắc xử lý trạng thái. |
| `aria-expanded="true"` | Công bố trạng thái mở rộng hiện tại. | Mở vùng nội dung hoặc đổi thuộc tính `hidden`. |
| `aria-checked="true"` | Công bố trạng thái chọn của một widget hỗ trợ. | Thay đổi lựa chọn, cập nhật form, xử lý Space. |
| `aria-selected="true"` | Công bố một lựa chọn trong mẫu widget phù hợp. | Điều hướng mũi tên, chuyển focus hoặc hiển thị panel. |
| `aria-disabled="true"` | Công bố trạng thái không khả dụng. | Chặn sự kiện, loại trường khỏi dữ liệu form, dừng thao tác tự động. |
| `role="dialog" aria-modal="true"` | Mô tả một hộp thoại modal **nếu hành vi thật sự modal**. | Làm nền inert, giới hạn focus, đóng bằng Escape hoặc khôi phục focus. |
| `aria-invalid="true"` | Công bố trạng thái nhập liệu đã được xác định không hợp lệ. | Kiểm tra dữ liệu, chặn gửi form, hiển thị thông điệp lỗi. |

**Nguyên tắc thực hành:** trước khi thêm ARIA, kiểm tra xem **HTML có phần tử phù hợp đã giải quyết được ngữ nghĩa và bàn phím** hay chưa.

## 2. Ưu tiên HTML native trước khi tự dựng widget

HTML đã có nhiều điều khiển với hành vi tương tác và khả năng tiếp cận được trình duyệt triển khai:

| Tác vụ | HTML nên ưu tiên | Lợi thế |
| --- | --- | --- |
| Kích hoạt hành động | `<button type="button">` | Có vai trò nút, nhận focus và kích hoạt qua bàn phím. |
| Gửi form | `<button type="submit">` | Tham gia luồng submit và kiểm tra ràng buộc của biểu mẫu. |
| Điều hướng tới trang khác | `<a href="/duong-dan">` | Có vai trò liên kết, Enter, mở tab mới, sao chép URL. |
| Chọn hoặc bỏ chọn | `<input type="checkbox">` | Có trạng thái checked native, thao tác bàn phím, dữ liệu form. |
| Chọn một phương án | Các `input type="radio"` cùng `name` | Nhóm lựa chọn có thao tác bàn phím native, dữ liệu được gửi. |
| Chọn từ danh sách | `<select>`/`<option>` | Quản lý giá trị và thao tác theo thiết bị/trình duyệt. |
| Mở/thu gọn thông tin | `<details>`/`<summary>` | Cơ chế mở/đóng có sẵn mà không cần JavaScript. |
| Hộp thoại modal thật | `<dialog>` + `showModal()` | Cơ chế modal, top layer, phần nền inert và quản lý focus của trình duyệt. |

Ví dụ điều hướng:

```html
<!-- Sai mục đích: không nên dùng nút giả rồi thay hành vi liên kết -->
<div role="link" tabindex="0" onclick="location.href='/bai-hoc'">
  Đọc bài học
</div>

<!-- Phù hợp hơn -->
<a href="/bai-hoc">Đọc bài học</a>
```

Đường dẫn `/bai-hoc` là ví dụ. Liên kết thật giữ được hành vi khi JavaScript tải chậm hoặc lỗi, trong khi một `div role="link"` không tự tạo hành vi Enter, menu ngữ cảnh liên kết hoặc URL có thể sao chép.

**Ngoại lệ cần hiểu đúng:** có những widget phức tạp không có phần tử HTML native tương đương hoàn toàn. Khi đó ARIA có ích, nhưng tác giả phải tự triển khai **mô hình tương tác, focus và trạng thái** theo mẫu thích hợp, chứ không chỉ gán một `role`.

## 3. Ví dụ căn bản: `role="button"` không biến `div` thành nút

Một mẫu dễ gặp:

```html
<div role="button" onclick="luuBanNhap()">
  Lưu bản nháp
</div>
```

Người dùng chuột có thể nhấp vào `div` nếu hàm tồn tại. Nhưng theo mặc định:

- `div` không phải phần tử focus tuần tự; người dùng Tab có thể không đến được.
- `role="button"` chỉ mô tả vai trò, không tự kích hoạt qua **Enter** hoặc **Space**.
- Không có hành vi disabled hoặc submit form như `button`.
- Nếu script chưa tải, `onclick` không thể hoàn thành tác vụ.

Thêm `tabindex="0"`:

```html
<div role="button"
     tabindex="0"
     onclick="luuBanNhap()">
  Lưu bản nháp
</div>
```

sẽ giúp phần tử có thể được focus bằng Tab, **nhưng chưa thêm thao tác Enter/Space**. Trình đọc màn hình có thể công bố “nút” trong khi người dùng bàn phím vẫn không thể kích hoạt bằng cách quen thuộc.

### Sửa bằng HTML native

Nếu đây là nút thực hiện hành động trong trang:

```html
<button type="button" id="luu-ban-nhap">
  Lưu bản nháp
</button>
```

```js
const saveButton = document.querySelector("#luu-ban-nhap");
saveButton.addEventListener("click", () => {
  // Triển khai lưu thật, chờ kết quả và thông báo chính xác.
});
```

Nút native tự có cơ chế kích hoạt bằng bàn phím. Listener `click` sẽ tiếp nhận cả những lần kích hoạt phù hợp từ bàn phím, không cần bạn giả lập Enter/Space bằng listener `keydown` riêng.

Nếu cần một nút **gửi bản nháp tới máy chủ**, dùng form để có đường đi không cần JavaScript:

```html
<form action="/luu-ban-nhap" method="post">
  <label for="noi-dung">Nội dung bản nháp</label>
  <textarea id="noi-dung" name="noi-dung" rows="5"></textarea>
  <button type="submit">Lưu bản nháp</button>
</form>
```

Đây là mẫu cấu trúc; endpoint `/luu-ban-nhap` cần tồn tại ở máy chủ, kiểm tra quyền và dữ liệu. **Nút submit thực sự** có thể kích hoạt bằng bàn phím và dùng được khi script lỗi.

### Nếu bắt buộc viết một nút tùy chỉnh?

Đoạn sau chỉ để **thấy khối lượng công việc tối thiểu** khi không dùng nút native; nó không thay thế hoàn toàn mọi hành vi, kiểm thử và trạng thái của `<button>`:

```html
<div id="nut-tu-tao"
     role="button"
     tabindex="0">
  Bật xem thử
</div>
<p id="trang-thai-xem-thu">Chế độ xem thử đang tắt.</p>
```

```js
const customButton = document.querySelector("#nut-tu-tao");
const status = document.querySelector("#trang-thai-xem-thu");
let previewEnabled = false;
let spaceDown = false;

function activate() {
  previewEnabled = !previewEnabled;
  status.textContent = previewEnabled
    ? "Chế độ xem thử đang bật."
    : "Chế độ xem thử đang tắt.";
}

customButton.addEventListener("click", activate);

customButton.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    if (!event.repeat) activate();
  }

  if (event.key === " ") {
    // Tránh phím Space cuộn trang khi đang thao tác nút giả.
    event.preventDefault();
    spaceDown = true;
  }
});

customButton.addEventListener("keyup", (event) => {
  if (event.key === " " && spaceDown) {
    event.preventDefault();
    spaceDown = false;
    activate();
  }
});

customButton.addEventListener("blur", () => {
  spaceDown = false;
});
```

Mã này xử lý ví dụ Enter và Space cho một nút giả trong phạm vi đơn giản. Nó **chưa** giải quyết đầy đủ trạng thái disabled, mô hình submit/reset, biểu mẫu, mọi tổ hợp công nghệ hỗ trợ và khả năng sử dụng khi JS không chạy.

Với phần lớn ứng dụng, **thay `div` bằng `button` là sửa đúng và đơn giản hơn**. Đừng xây một widget phức tạp chỉ để có thể viết `role="button"`.

## 4. `tabindex` giúp điều hướng focus, không thêm hành vi

Ba cách dùng cần phân biệt:

| Giá trị | Ý nghĩa chính | Cạm bẫy |
| --- | --- | --- |
| `tabindex="0"` | Cho phần tử không vốn focus được tham gia thứ tự Tab thông thường, theo vị trí DOM. | Không tạo vai trò, Enter/Space, focus ring phù hợp hoặc xử lý sự kiện. |
| `tabindex="-1"` | Cho phép focus bằng mã hoặc thao tác phù hợp, nhưng thường không nằm trong thứ tự Tab tuần tự. | Nếu không có con đường đưa focus tới, người dùng có thể không tìm thấy. |
| `tabindex="1"` hoặc số dương | Đặt ưu tiên focus dương trước các mục Tab bình thường. | Dễ làm thứ tự focus lệch thứ tự đọc và khó bảo trì; nên tránh. |

Một ví dụ **hợp lý** của `tabindex="-1"`:

```html
<main id="noi-dung-chinh" tabindex="-1">
  <h1>Nội dung bài học</h1>
  <p>Nội dung chính của trang.</p>
</main>
```

Khi dùng liên kết `href="#noi-dung-chinh"` hoặc một luồng quản lý focus được thiết kế phù hợp, vùng nội dung chính có thể trở thành đích focus. Nhưng một `div tabindex="0"` mang nhãn “Lưu” **không tự thành nút Lưu**.

### Focus phải được nhìn thấy

```css
button:focus-visible,
a:focus-visible,
input:focus-visible,
summary:focus-visible {
  outline: 3px solid #005fcc;
  outline-offset: 3px;
}
```

Tránh xóa tất cả `outline` mà không có chỉ báo tương đương. Ngữ nghĩa ARIA không thể bù cho việc người dùng không biết focus đang ở đâu.

## 5. Cách kích hoạt bằng bàn phím: Enter, Space và mũi tên không tương đương

Hành vi bàn phím phụ thuộc **loại widget**:

| Loại điều khiển | Những phím thường cần hỗ trợ |
| --- | --- |
| Liên kết `<a href>` | Tab để focus; **Enter** để kích hoạt. |
| Nút `<button>` | Tab để focus; **Enter/Space** để kích hoạt. |
| Checkbox | Tab để focus; **Space** để đổi checked. |
| Nhóm radio | Tab vào nhóm, thường dùng **mũi tên** để chuyển lựa chọn, Space khi phù hợp. |
| `<details>`/`<summary>` | Focus summary và kích hoạt theo cơ chế native. |
| Tabs kiểu ARIA | Thường **mũi tên trái/phải** để di chuyển giữa tab theo mẫu; có thể cần Home/End, Enter/Space tùy cách kích hoạt. |
| Dialog modal | Di chuyển focus trong dialog, có cách đóng/hủy; Escape thường là yêu cầu đóng thích hợp. |
| Menu ARIA | Mô hình phím mũi tên, Home/End và Escape theo kiểu menu; không giống danh sách liên kết bình thường. |

Điểm quan trọng: **Role không cài đặt bảng phím**. Một `div role="checkbox"` không tự đổi `aria-checked` khi nhấn Space. Một danh sách được gắn `role="tablist"` không tự nhận điều hướng mũi tên.

Cũng không nên dùng một listener chung:

```js
// Không nên kích hoạt mọi "role" theo cùng một bộ phím.
document.addEventListener("keydown", (event) => {
  // Bỏ qua ngữ cảnh từng widget dễ gây xung đột thao tác.
});
```

Nếu ứng dụng can thiệp phím toàn cục, hãy cân nhắc ô nhập văn bản, hộp thoại, công nghệ hỗ trợ, tổ hợp phím của trình duyệt và hành vi native trước khi gọi `preventDefault()`.

## 6. `aria-pressed`: công bố nút bật/tắt, không tự đổi trạng thái

Một **toggle button** có thể dùng `aria-pressed` để công bố trạng thái đang bật hay tắt:

```html
<button type="button"
        id="thong-bao"
        aria-pressed="false">
  Âm báo
</button>
<p id="mo-ta-thong-bao">Âm báo đang tắt.</p>
```

```js
const button = document.querySelector("#thong-bao");
const description = document.querySelector("#mo-ta-thong-bao");

button.addEventListener("click", () => {
  const isPressed = button.getAttribute("aria-pressed") === "true";
  const next = !isPressed;

  button.setAttribute("aria-pressed", String(next));
  description.textContent = next
    ? "Âm báo đang bật."
    : "Âm báo đang tắt.";

  // Nếu có hệ thống âm thanh thật, đồng bộ hành vi tại đây.
});
```

Phân biệt ba lớp:

1. `button` native có focus và hành vi Enter/Space.
2. `aria-pressed` công bố **trạng thái** của nút bật/tắt.
3. JavaScript đổi trạng thái khi người dùng kích hoạt; nếu có tính năng âm báo thật thì còn cần thực thi điều khiển âm thanh.

Chỉ viết `aria-pressed="true"` trong HTML **không bật được hệ thống âm thanh**. Nếu trạng thái bị thay đổi từ một nơi khác, script phải cập nhật `aria-pressed` tương ứng.

Một cách đặt tên dễ đọc cho toggle button là **giữ nguyên tên nút** như “Âm báo” và dùng `aria-pressed` cho trạng thái, thay vì mỗi lần thay đổi lại chuyển từ “Bật âm báo” sang “Tắt âm báo” rồi vẫn giữ mô hình toggle không nhất quán. Nếu mục tiêu là nút hành động “Bật”/“Tắt” thay đổi nhãn, có thể chọn thiết kế nút hành động thông thường, miễn ngữ nghĩa và hành vi nhất quán.

## 7. Checkbox tùy chỉnh: `aria-checked` không thay `input checked`

Xét mẫu chưa hoàn chỉnh:

```html
<div role="checkbox" aria-checked="false">
  Tôi đồng ý nhận bản tin
</div>
```

Nó có thể được công bố là checkbox chưa chọn, nhưng:

- Không tự vào thứ tự Tab.
- Không tự đổi trạng thái khi nhấn Space.
- Không tự thêm giá trị vào dữ liệu biểu mẫu.
- Không tự tạo nhãn và liên kết với một input như mẫu native.

**Giải pháp nên dùng:**

```html
<label>
  <input type="checkbox"
         name="nhan-ban-tin"
         value="co">
  Tôi đồng ý nhận bản tin
</label>
```

Nút chọn native đã có trạng thái checked, bàn phím và quy tắc tạo dữ liệu khi form được gửi. Nếu cần giao diện riêng, hãy ưu tiên **style nhãn và checkbox native** trong giới hạn có thể truy cập được, thay vì thay thế vai trò và sự kiện.

### Một widget checkbox tự tạo cần làm bao nhiêu việc?

Để hiểu giới hạn của ARIA, một checkbox custom tối thiểu sẽ phải:

```html
<div id="chap-nhan"
     role="checkbox"
     tabindex="0"
     aria-checked="false">
  Nhận thông báo nhắc học
</div>
```

```js
const box = document.querySelector("#chap-nhan");

function toggleChecked() {
  const checked = box.getAttribute("aria-checked") === "true";
  box.setAttribute("aria-checked", String(!checked));
}

box.addEventListener("click", toggleChecked);
box.addEventListener("keydown", (event) => {
  if (event.key === " ") {
    event.preventDefault();
    if (!event.repeat) toggleChecked();
  }
});
```

Ngay cả mẫu này chỉ minh họa **một phần** hành vi:

- Trạng thái có thể công bố cho công nghệ hỗ trợ khi JS hoạt động.
- Người dùng Tab được đến phần tử và dùng Space để thay đổi.
- Nhưng một `div role="checkbox"` **không tự được gửi như input form**, không tự có quy tắc required, disabled hoặc form reset.
- Nếu script lỗi, widget có thể không thao tác được.
- Nếu thiết kế có liên kết, vùng click, bộ điều khiển form hoặc nhóm checkbox phức tạp, phải xử lý thêm.

**Chọn `<input type="checkbox">` khi có thể** là cách chắc chắn hơn để phục vụ cả chuột lẫn bàn phím, nhất là trên mạng chậm.

## 8. `aria-expanded` và `aria-controls` không tự mở vùng nội dung

Một nút mở/thu gọn thường dùng:

```html
<button type="button"
        aria-expanded="false"
        aria-controls="chi-tiet">
  Xem chi tiết
</button>
<div id="chi-tiet" hidden>
  <p>Thông tin bổ sung.</p>
</div>
```

Chưa có JavaScript thì **bấm nút chưa làm gì**. `aria-expanded="false"` chỉ thông báo trạng thái đóng; `aria-controls="chi-tiet"` chỉ biểu thị quan hệ điều khiển với vùng có ID tương ứng.

### Cách native đơn giản: `details`

```html
<details>
  <summary>Xem chi tiết</summary>
  <p>
    Thông tin bổ sung có thể mở và thu gọn
    bằng điều khiển của trình duyệt.
  </p>
</details>
```

Không cần script để chạy cơ chế mở/thu gọn; khi JavaScript lỗi, nội dung vẫn có đường mở.

### Khi cần một disclosure tự điều khiển

Nếu giao diện có yêu cầu cụ thể khiến `details` không phù hợp, bạn có thể tạo nút + panel và **đồng bộ trạng thái thật với ARIA**:

```html
<button type="button"
        id="mo-chi-tiet"
        aria-expanded="false"
        aria-controls="noi-dung-chi-tiet">
  Xem hướng dẫn bổ sung
</button>
<section id="noi-dung-chi-tiet" hidden>
  <h2>Hướng dẫn bổ sung</h2>
  <p>Đọc phần này nếu cần thêm ví dụ.</p>
</section>
```

```js
const trigger = document.querySelector("#mo-chi-tiet");
const panel = document.querySelector("#noi-dung-chi-tiet");

trigger.addEventListener("click", () => {
  const willOpen = panel.hidden;
  panel.hidden = !willOpen;
  trigger.setAttribute("aria-expanded", String(willOpen));
});
```

Ở đây `button` cung cấp **kích hoạt bàn phím**; JavaScript thay đổi `hidden`; `aria-expanded` công bố **trạng thái mới**. Nếu chỉ đổi `aria-expanded` mà quên `hidden`, nội dung và thông báo trạng thái có thể không khớp.

**Giới hạn của mẫu:** khi JS bị tắt, panel `hidden` không thể mở bằng nút. Vì vậy không dùng mẫu này cho **hướng dẫn thiết yếu** mà không có đường truy cập thay thế. Với kiến thức chỉ cần đọc thêm, `details` thường bền vững hơn.

## 9. Tabs ARIA: `role="tab"` đòi hỏi mô hình bàn phím riêng

Một nhóm tabs không chỉ là vài nút đặt ngang. Mẫu tab ARIA thường có:

- Một phần tử `role="tablist"` chứa các tab.
- Từng tab có `role="tab"`, tên rõ ràng, `aria-selected` và liên hệ với panel.
- Panel tương ứng có `role="tabpanel"`, tên qua `aria-labelledby`.
- **Mũi tên** di chuyển giữa các tab; có thể hỗ trợ Home/End.
- Một mô hình kích hoạt **tự động** (focus tab mới thì hiển thị panel) hoặc **thủ công** (focus rồi Enter/Space để chọn), phải được triển khai nhất quán.
- **Roving tabindex** thường khiến chỉ tab đang là điểm dừng chính trong thứ tự Tab tuần tự, còn các tab khác được tới bằng mũi tên.

Chỉ làm như sau là **chưa đủ**:

```html
<div role="tablist">
  <div role="tab" aria-selected="true">Tổng quan</div>
  <div role="tab" aria-selected="false">Ví dụ</div>
</div>
```

Không có focus hay xử lý phím; cũng không có panel hoặc chuyển nội dung.

### Phiên bản HTML trước khi nâng cấp

Nếu nội dung cần đọc được khi JavaScript chưa tải, bắt đầu bằng **liên kết và các section**:

```html
<nav id="chu-de-bai-hoc" aria-label="Các phần của bài học">
  <a id="tab-tong-quan" href="#phan-tong-quan" data-tab>Tổng quan</a>
  <a id="tab-vi-du" href="#phan-vi-du" data-tab>Ví dụ</a>
</nav>

<section id="phan-tong-quan" aria-labelledby="tieu-de-tong-quan">
  <h2 id="tieu-de-tong-quan">Tổng quan</h2>
  <p>ARIA mô tả ngữ nghĩa, không tự triển khai bàn phím.</p>
</section>

<section id="phan-vi-du" aria-labelledby="tieu-de-vi-du">
  <h2 id="tieu-de-vi-du">Ví dụ</h2>
  <p>Dùng button native thay vì div role=button.</p>
</section>
```

Không có JS, đây là điều hướng trang có liên kết thật; **cả hai section đều đọc được**. Khi cần nâng cấp thành tabs, JavaScript mới bổ sung vai trò/trạng thái, ẩn panel không chọn và triển khai mũi tên.

### Bản nâng cấp có hành vi thật

Ví dụ sau dùng **kích hoạt tự động**, nghĩa là khi focus chuyển bằng mũi tên thì panel tương ứng được chọn ngay. Với tab có nội dung cần tải mạng chậm, nên cân nhắc **kích hoạt thủ công** để không đổi panel bất ngờ khi người dùng đang duyệt bằng mũi tên.

```js
const tablist = document.querySelector("#chu-de-bai-hoc");
const tabs = [...tablist.querySelectorAll("[data-tab]")];
const panels = tabs.map((tab) => {
  const id = tab.getAttribute("href").slice(1);
  return document.getElementById(id);
});

function activateTab(index, moveFocus = false) {
  tabs.forEach((tab, i) => {
    const active = i === index;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    panels[i].hidden = !active;
  });
  if (moveFocus) tabs[index].focus();
}

tabs.forEach((tab, index) => {
  tab.addEventListener("click", (event) => {
    event.preventDefault();
    activateTab(index, true);
  });

  tab.addEventListener("keydown", (event) => {
    let next = index;
    if (event.key === "ArrowRight") {
      next = (index + 1) % tabs.length;
    } else if (event.key === "ArrowLeft") {
      next = (index - 1 + tabs.length) % tabs.length;
    } else if (event.key === "Home") {
      next = 0;
    } else if (event.key === "End") {
      next = tabs.length - 1;
    } else if (event.key === " ") {
      // Link có Enter native, nhưng Space không mặc định kích hoạt link.
      event.preventDefault();
      activateTab(index, true);
      return;
    } else {
      return;
    }
    event.preventDefault();
    activateTab(next, true);
  });
});

// Nâng cấp chỉ sau khi đã có markup và listener cần thiết.
tablist.setAttribute("role", "tablist");
tabs.forEach((tab, index) => {
  tab.setAttribute("role", "tab");
  tab.setAttribute("aria-controls", panels[index].id);
  panels[index].setAttribute("role", "tabpanel");
  panels[index].setAttribute("aria-labelledby", tab.id);
  panels[index].tabIndex = 0;
});
activateTab(0);
```

Khi được nâng cấp:

1. Hai liên kết trở thành **tab** theo ngữ nghĩa ARIA, và script xử lý click/Enter/Space/ArrowLeft/ArrowRight/Home/End.
2. Chỉ tab đang chọn có `tabindex="0"`, tab kia có `-1`; người dùng đến tab khác bằng mũi tên.
3. `aria-selected` và thuộc tính `hidden` trên panel được cập nhật **cùng nhau**.
4. `tabpanel` được đặt tên qua ID của tab tương ứng; `tabIndex=0` cho panel một điểm nhận focus khi cần.
5. Nếu script **không chạy**, các vai trò tab và thuộc tính `hidden` không được thêm: liên kết và section ban đầu vẫn có ích.

**Đây là mẫu giáo dục giới hạn:** nó giả định hai liên kết và các đích section tồn tại đúng ID, được tải sẵn và không bị thay đổi động. Một thư viện tab hoàn chỉnh cần xử lý việc thêm/xóa tab, hướng ngang/dọc, trạng thái disabled, trường hợp tab có nội dung tương tác, focus sau cập nhật và kiểm thử công nghệ hỗ trợ.

**Điểm học cốt lõi:** `role="tablist"`, `role="tab"` và `aria-selected` không hề triển khai điều hướng mũi tên cho bạn; nếu chưa có code hành vi, một nhóm liên kết hoặc các section HTML gốc thường dễ dùng hơn nhóm tab “nửa vời”.

## 10. Menu ARIA không đồng nghĩa với một thanh điều hướng website

Nhiều tác giả thấy vai trò `menu` có vẻ phù hợp với mọi “menu” trên trang nên viết:

```html
<nav>
  <ul role="menu">
    <li role="menuitem"><a href="/hoc">Khóa học</a></li>
    <li role="menuitem"><a href="/ho-tro">Hỗ trợ</a></li>
  </ul>
</nav>
```

Đây thường là lựa chọn **không cần thiết và dễ sai** cho thanh điều hướng website. Mẫu `role="menu"` theo WAI-ARIA hướng đến giao diện giống menu ứng dụng, với các quy tắc focus và điều hướng bằng mũi tên, Escape, Home/End, kiểu menuitem và các trạng thái đi kèm. Việc gắn role không cài đặt hành vi ấy.

Nếu người dùng chỉ cần đi tới các trang:

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/hoc">Khóa học</a></li>
    <li><a href="/ho-tro">Hỗ trợ</a></li>
  </ul>
</nav>
```

Liên kết thật đã có vai trò và thao tác bàn phím. Nếu cần một danh sách phụ mở/đóng, hãy cân nhắc `details`, nút disclosure hoặc thiết kế điều hướng có tương tác thích hợp, **không tự thêm `menu` chỉ để nó nghe có vẻ truy cập được**.

### Listbox và combobox cũng có chi phí tương tác

`role="listbox"`, `role="option"`, `role="combobox"` hoặc `aria-activedescendant` có thể cần xử lý phím mũi tên, trạng thái chọn, nhập tìm kiếm, focus, cuộn tới tùy chọn đang hoạt động và cập nhật kết quả.

Đặc biệt, `aria-activedescendant="id-lua-chon"` **không tự chuyển focus DOM** đến phần tử có ID đó. Nó công bố phần tử “đang hoạt động” trong một số mô hình composite widget; script vẫn phải xử lý phím và duy trì ID/trạng thái đúng.

Nếu nhu cầu chỉ là chọn một giá trị từ danh sách, hãy thử `<select>` native trước. Xây combobox tự tạo đòi hỏi nhiều quyết định và kiểm thử hơn một thuộc tính ARIA.

## 11. Dialog: `aria-modal="true"` không vô hiệu hóa nền hay giữ focus

Ví dụ sai mô hình:

```html
<div role="dialog"
     aria-modal="true"
     aria-label="Xác nhận xóa"
     class="lop-phu">
  <p>Bạn có muốn xóa bản nháp?</p>
  <button type="button">Xác nhận</button>
</div>
```

Cho dù CSS đặt `position: fixed` và phủ tối trang, đoạn này **chưa tự làm** các việc sau:

- Chuyển focus vào hộp thoại.
- Giữ focus khỏi các điều khiển nền khi modal mở.
- Làm nền **inert**.
- Xử lý Escape và nút Hủy/Đóng.
- Khôi phục focus tới phần tử mở hộp thoại khi đóng.

`aria-modal="true"` công bố trạng thái mà **tác giả phải làm cho đúng với hành vi thật**. Nếu nền vẫn dùng được, việc công bố modal là không nhất quán.

### Ưu tiên `<dialog>` native

```html
<button type="button" id="mo-xac-nhan">
  Mở xác nhận
</button>

<dialog id="xac-nhan" aria-labelledby="tieu-de-xac-nhan">
  <h2 id="tieu-de-xac-nhan">Xác nhận thao tác</h2>
  <p>Bạn muốn tiếp tục hay hủy?</p>
  <form method="dialog">
    <button value="huy" autofocus>Hủy</button>
    <button value="tiep-tuc">Tiếp tục</button>
  </form>
</dialog>

<script>
  const trigger = document.querySelector("#mo-xac-nhan");
  const dialog = document.querySelector("#xac-nhan");

  trigger.addEventListener("click", () => {
    dialog.returnValue = "";
    dialog.showModal();
  });

  dialog.addEventListener("close", () => {
    console.log("Kết quả đóng:", dialog.returnValue);
  });
</script>
```

`dialog.showModal()` đưa dialog vào chế độ modal thật, đưa phần tử lên top layer và làm phần còn lại của tài liệu **inert** theo cơ chế trình duyệt. Khi đóng, cơ chế focus/điều hướng modal được xử lý theo thuật toán native, dù vẫn cần kiểm tra những trường hợp ứng dụng thay đổi DOM.

**Đừng nhầm:**

- `dialog.show()` mở **không modal**, nên không tự khóa nền.
- `<dialog open>` chỉ hiển thị dialog, **không đồng nghĩa `showModal()`**.
- CSS `z-index` rất cao hoặc `::backdrop` không tự triển khai modal.
- `<form method="dialog">` dùng để đóng hộp thoại theo kết quả, **không tự gửi dữ liệu xóa lên máy chủ**.

Nếu một modal là con đường duy nhất để thực hiện tác vụ quan trọng, ứng dụng cần **đường dự phòng** khi JavaScript không chạy. Chẳng hạn, dùng liên kết tới **trang xác nhận** cho thao tác an toàn, rồi nâng cấp thành modal khi script sẵn sàng. Với hành động thay đổi dữ liệu, không thực hiện xóa bằng một yêu cầu GET đơn thuần; máy chủ vẫn kiểm tra quyền và bảo vệ thao tác thay đổi trạng thái.

## 12. `aria-disabled` và `aria-hidden` không có hiệu lực như thuộc tính HTML tương ứng

### `aria-disabled="true"` chỉ công bố trạng thái

```html
<button type="button" aria-disabled="true" id="nut-khoa">
  Gửi báo cáo
</button>
```

Nút trên **không được browser vô hiệu hóa tự động** chỉ vì `aria-disabled="true"`. Nó vẫn có thể nhận focus và phát sự kiện click; ứng dụng phải tự ngăn hành động, giữ trạng thái nhất quán và xử lý UI.

Nếu thực sự muốn disabled native:

```html
<button type="button" disabled>
  Gửi báo cáo
</button>
```

`disabled` native khiến điều khiển không thể kích hoạt theo cơ chế bình thường và ảnh hưởng tới focus và tham gia form theo quy tắc của nó. `aria-disabled` đôi khi hữu ích khi **muốn giữ phần tử trong thứ tự focus** để người dùng biết nó hiện chưa khả dụng, nhưng khi ấy phải tự ngăn hành vi click, phím và xử lý nghiệp vụ.

**Máy chủ vẫn phải kiểm tra quyền và điều kiện**; disabled trong DOM không phải hàng rào bảo mật.

### `aria-hidden="true"` không đồng nghĩa với `hidden` hoặc `inert`

```html
<!-- Nguy hiểm: điều khiển vẫn có thể nhận focus nhưng bị ẩn khỏi cây truy cập -->
<div aria-hidden="true">
  <button type="button">Mở cấu hình</button>
</div>
```

Không đặt `aria-hidden="true"` lên vùng còn chứa điều khiển tương tác mà người dùng có thể focus. Thuộc tính này dùng để **ẩn nội dung khỏi cây truy cập**, không tự ẩn nó khỏi màn hình và không tự ngăn focus bằng bàn phím.

So sánh:

| Cơ chế | Mục đích chính |
| --- | --- |
| `aria-hidden="true"` | Ẩn nội dung khỏi cây truy cập, thường cho biểu tượng trang trí hoặc nội dung trùng lặp. |
| `hidden` | Ẩn phần tử khỏi cách trình bày thông thường và khỏi tương tác theo cơ chế HTML. |
| `inert` | Làm một vùng không tương tác/focus theo cơ chế inert; không phải một cách tự diễn đạt hộp thoại modal. |
| `disabled` | Vô hiệu hóa điều khiển HTML có hỗ trợ. |

Một nút ẩn hình thức nhưng vẫn nhận focus có thể là bẫy nghiêm trọng. **ARIA không tự thay thế quản lý DOM và focus.**

## 13. Biểu mẫu: `aria-required` và `aria-invalid` không tự kiểm tra dữ liệu

Nếu trường nhập là `input` hoặc `textarea` native, hãy dùng ràng buộc HTML phù hợp:

```html
<label for="email">Email liên hệ (bắt buộc)</label>
<input id="email"
       name="email"
       type="email"
       required>
```

`required` không chỉ cung cấp thông tin trạng thái mà còn tham gia **constraint validation** của HTML đối với kiểu điều khiển hỗ trợ. Ngược lại:

```html
<!-- Không đủ để buộc nhập hay chặn lần gửi thông thường -->
<input name="email"
       type="email"
       aria-required="true">
```

`aria-required="true"` công bố yêu cầu bắt buộc trong những ngữ cảnh phù hợp, nhưng **không thêm ràng buộc `required` của HTML**. Nếu dùng một widget custom, tác giả phải thiết kế xử lý kiểm tra và form submission tương ứng.

### Trạng thái lỗi không phải hành vi kiểm tra

```html
<label for="noi-dung">Nội dung phản hồi (bắt buộc)</label>
<p id="huong-dan-noi-dung">
  Viết ít nhất 20 đơn vị độ dài.
</p>
<p id="loi-noi-dung">
  Lỗi: Nội dung cần dài hơn.
</p>
<textarea id="noi-dung"
          name="noi-dung"
          required
          minlength="20"
          aria-invalid="true"
          aria-describedby="huong-dan-noi-dung loi-noi-dung"></textarea>
```

Đây là **ví dụ về trạng thái đang có lỗi**. Thuộc tính `aria-invalid="true"` chỉ công bố trường bị đánh dấu sai; nó **không tự chạy thuật toán xác minh** hay tự hiển thị `loi-noi-dung`. Mã hoặc phản hồi máy chủ phải tạo/thay đổi thông báo, cập nhật trạng thái và sửa dữ liệu theo quy tắc thực tế.

Khi trường đã được kiểm tra lại và hợp lệ, **xóa hoặc cập nhật `aria-invalid` và lỗi cũ**. Không gắn `aria-invalid="true"` cố định vào mọi trường khi form mới mở.

Với form dài có nhiều lỗi, nên có thông báo tại trường và **phần tổng hợp lỗi** có liên kết đến mỗi điều khiển. Không chỉ tô viền đỏ rồi nói “Điền ô màu đỏ bên phải”.

### Một custom element không tự là input gửi dữ liệu

```html
<form action="/gui" method="post">
  <custom-rating name="diem" value="5"
                 role="slider"
                 aria-valuemin="1"
                 aria-valuemax="5"
                 aria-valuenow="5"></custom-rating>
  <button type="submit">Gửi</button>
</form>
```

Các thuộc tính ARIA giúp mô tả ý nghĩa **nếu mô hình slider thực sự được triển khai**, nhưng không tạo thao tác mũi tên, focus hoặc mục dữ liệu `diem=5` trong form. Một slider cần những quy tắc tương tác phức tạp, và muốn custom element tham gia form phải dùng cơ chế tích hợp phù hợp (chẳng hạn form-associated custom elements) hoặc một input native.

Giải pháp đơn giản hơn với đánh giá 1–5:

```html
<form action="/gui" method="post">
  <label for="diem">Đánh giá từ 1 đến 5</label>
  <select id="diem" name="diem" required>
    <option value="">-- Chọn điểm --</option>
    <option value="1">1</option>
    <option value="2">2</option>
    <option value="3">3</option>
    <option value="4">4</option>
    <option value="5">5</option>
  </select>
  <button type="submit">Gửi</button>
</form>
```

Với HTML native, người dùng có thể chọn và gửi dữ liệu ngay cả khi script không chạy.

## 14. Tên truy cập được và điều khiển bằng giọng nói

ARIA có thể đặt tên cho một thành phần, nhưng phải chú ý tên ấy **có phù hợp nhãn người dùng nhìn thấy hay không**.

```html
<!-- Người dùng thấy "Lưu" nhưng tên truy cập lại khác -->
<button type="button" aria-label="Kích hoạt quy trình số ba">
  Lưu
</button>
```

Điều khiển bằng giọng nói thường dựa trên tên/nhãn của phần tử. Người dùng có thể nói “Nhấn Lưu” nhưng hệ thống lại tìm một tên khác, làm thao tác kém dự đoán.

Đơn giản hơn:

```html
<button type="button">Lưu</button>
```

Nếu cần bổ sung bối cảnh:

```html
<button type="button" aria-label="Lưu bản nháp">
  Lưu
</button>
```

Tên truy cập được chứa nhãn nhìn thấy “Lưu”, phù hợp hơn với nguyên tắc **Label in Name**. Tuy nhiên, không phải mọi nút đều cần `aria-label`: **văn bản nằm trong nút thường đã tạo tên tốt nhất**.

Tương tự, `<input>` native nên có `<label for="id">` phù hợp. `aria-label` có thể bổ sung trong những trường hợp đặc biệt, nhưng không được dùng để thay thế mọi hướng dẫn nhìn thấy và tên điều khiển.

## 15. Không biến trạng thái ARIA thành một bản sao sai của giao diện

Một widget custom thường có ít nhất ba loại trạng thái:

1. **Trạng thái dữ liệu thật:** ví dụ đang mở, đang chọn, đã lưu.
2. **Trạng thái trình bày:** phần tử đang `hidden` hay hiện, có class đang chọn hay không.
3. **Trạng thái ARIA:** `aria-expanded`, `aria-selected`, `aria-checked`, `aria-disabled`.

Nếu ba lớp không đồng bộ, người dùng công nghệ hỗ trợ có thể nghe điều **không đúng** với giao diện.

Ví dụ cần tránh:

```html
<button aria-expanded="true" aria-controls="chi-tiet">
  Xem chi tiết
</button>
<div id="chi-tiet" hidden>
  <p>Nội dung đang bị ẩn nhưng ARIA báo "mở".</p>
</div>
```

Khi cập nhật trạng thái bằng JavaScript, hãy đặt thay đổi từ **cùng nguồn trạng thái**:

```js
function updateDisclosure(button, panel, expanded) {
  panel.hidden = !expanded;
  button.setAttribute("aria-expanded", String(expanded));
}
```

Đối với thông báo hoàn tất, có thể dùng một vùng trạng thái bằng chữ:

```html
<p id="thong-bao" role="status">
  Chưa có thay đổi nào được lưu.
</p>
```

Nhưng `role="status"` **không tự gửi yêu cầu lên server**, không tự làm nội dung đúng sự thật và không thay thế thông báo lỗi ngay tại trường. Chỉ ghi “Đã lưu thành công” **sau khi quy trình thật đã xác nhận**.

Tránh đưa mọi thay đổi nhỏ vào `role="alert"` để “chắc chắn được đọc”; những thông báo liên tục có thể gây ngắt lời. Tùy mức quan trọng, dùng một chiến lược thông báo và focus được kiểm thử với công nghệ hỗ trợ.

## 16. Ví dụ HTML hoàn chỉnh: ARIA chỉ bổ sung, không thay bàn phím native

Trang sau minh họa ba tác vụ:

- **Chọn một hình thức học** bằng radio native.
- **Mở hướng dẫn** bằng `details/summary` native.
- **Chọn bật/tắt nhận nhắc học** bằng checkbox native; khi JavaScript chạy, một đoạn trạng thái phụ được cập nhật.

Không có điều khiển cốt lõi nào phụ thuộc một `div role="button"`. Nếu JavaScript không chạy, người dùng vẫn đọc hướng dẫn, chọn đáp án và gửi biểu mẫu. Đường dẫn `/dang-ky-hoc` là **endpoint minh họa**, không phải hệ thống đăng ký đang hoạt động.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Biểu mẫu hỗ trợ bàn phím bằng HTML native</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 50rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    fieldset {
      margin-block: 1rem;
      padding: 1rem;
      border: 1px solid #777;
    }

    label {
      display: block;
      margin-block: 0.6rem;
    }

    button {
      margin-top: 1rem;
      padding: 0.65rem 1rem;
      font: inherit;
    }

    button:focus-visible,
    input:focus-visible,
    summary:focus-visible,
    a:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Đăng ký hình thức học HTML</h1>
    <p>
      Bạn có thể dùng bàn phím, chuột hoặc cảm ứng.
      Không cần JavaScript để chọn và gửi biểu mẫu cơ bản.
    </p>
  </header>

  <main>
    <details>
      <summary>Đọc hướng dẫn chọn hình thức học</summary>
      <p>
        Chọn một hình thức học bằng radio có nhãn.
        Dùng Tab để tới nhóm và các phím phù hợp
        để thay đổi lựa chọn.
      </p>
    </details>

    <form action="/dang-ky-hoc" method="post">
      <fieldset>
        <legend>Hình thức học (bắt buộc)</legend>
        <label>
          <input type="radio"
                 name="hinh-thuc"
                 value="tu-hoc"
                 required>
          Tự học
        </label>
        <label>
          <input type="radio"
                 name="hinh-thuc"
                 value="co-huong-dan">
          Có người hướng dẫn
        </label>
      </fieldset>

      <label>
        <input type="checkbox"
               id="nhac-hoc"
               name="nhac-hoc"
               value="co">
        Nhận nhắc học (không bắt buộc)
      </label>

      <p id="thong-tin-nhac" hidden>
        Trạng thái nhắc học sẽ được cập nhật ở đây
        khi JavaScript hoạt động.
      </p>

      <button type="submit">
        Gửi lựa chọn
      </button>
    </form>

    <p>
      Máy chủ vẫn phải xác minh lựa chọn và trả kết quả.
      Nội dung này chỉ minh họa hành vi HTML gốc.
    </p>
  </main>

  <script type="module">
    const checkbox = document.querySelector("#nhac-hoc");
    const status = document.querySelector("#thong-tin-nhac");

    function updateStatus() {
      status.textContent = checkbox.checked
        ? "Bạn đã chọn nhận nhắc học."
        : "Bạn chưa chọn nhận nhắc học.";
    }

    checkbox.addEventListener("change", updateStatus);
    updateStatus();
    status.hidden = false;
  </script>
</body>
</html>
```

### Vì sao đây là progressive enhancement?

1. `input type="radio"` có thể được chọn bằng bàn phím theo quy tắc native; **không cần `role="radio"` hoặc tự xử lý mũi tên**.
2. `input type="checkbox"` tự đổi checked với Space; JavaScript **chỉ đọc `checked`** để cập nhật một đoạn mô tả phụ, không làm thay công việc của checkbox.
3. `details/summary` hoạt động theo HTML khai báo; không có nút mở giả lệ thuộc script.
4. `button type="submit"` tham gia luồng gửi form và native validation; không có `div role=button`.
5. Khi CSS không tải, nhãn, nội dung và các điều khiển vẫn có cấu trúc.
6. Khi JavaScript không tải, đoạn trạng thái phụ bị ẩn nhưng **checkbox, radio, form và hướng dẫn vẫn dùng được**.
7. Khi mạng chậm, người dùng có thể đọc và chọn trước khi script sẵn sàng; khi gửi, máy chủ vẫn quyết định kết quả.

**Không nên gọi đoạn này là ứng dụng đăng ký hoàn chỉnh:** nếu chưa có máy chủ `/dang-ky-hoc`, lần gửi không có nơi xử lý. Bài minh họa **hành vi DOM, HTML và khả năng tiếp cận**, không tự tạo backend.

## 17. Kiểm thử: một cây truy cập trông đúng chưa đủ

Đọc role trong DevTools hoặc chạy trình quét tự động là hữu ích, nhưng không thay thế các thử nghiệm **thực sự hoàn thành tác vụ**.

### Quy trình kiểm tra bàn phím

1. **Không chạm chuột.** Tải lại trang và bắt đầu dùng Tab từ đầu.
2. **Nhìn focus:** phần tử đang nhận phím có viền hoặc dấu hiệu dễ nhận biết không?
3. **Đọc tên:** nút và trường có tên phù hợp chức năng không?
4. **Kích hoạt Enter/Space:** nút thật hoạt động không? Một phần tử `role=button` tự tạo có đáp ứng như nút không?
5. **Dùng mũi tên ở widget có yêu cầu:** radio, tabs, menu hoặc listbox có thay đổi focus/lựa chọn theo mẫu không?
6. **Thử ngược:** Shift+Tab có đưa focus về mục trước hợp lý không?
7. **Mở/đóng vùng phụ:** `aria-expanded` hoặc `aria-selected` có khớp nội dung đang hiện không?
8. **Đóng dialog:** Escape và nút Hủy có hoạt động, focus có trở về nơi thích hợp?
9. **Gửi biểu mẫu:** dữ liệu được gửi bởi input native hoặc widget form-associated thật, hay chỉ có trạng thái ARIA?
10. **Tắt JavaScript:** các tác vụ cốt lõi có đường HTML hoặc trang dự phòng không?

### Kiểm tra trong DevTools

Ví dụ quan sát một nút disclosure:

```js
const button = document.querySelector("#mo-chi-tiet");
const panel = document.querySelector("#noi-dung-chi-tiet");

console.log({
  expanded: button.getAttribute("aria-expanded"),
  panelHidden: panel.hidden,
  buttonFocused: document.activeElement === button,
  canFocusByTab: button.tabIndex
});
```

Hai giá trị `expanded` và `panelHidden` phải biểu thị trạng thái tương ứng. Nhưng **ngay cả khi chúng khớp**, bạn vẫn cần thử **Enter, Space, Tab và thay đổi nội dung thật**.

Với một phần tử giả nút:

```js
const fakeButton = document.querySelector('[role="button"]');
console.log(fakeButton?.tabIndex);
```

Giá trị `0` chỉ cho biết thứ tự focus; nó **không chứng minh Enter/Space hoạt động**. Không viết báo cáo QA “đã hỗ trợ bàn phím” chỉ dựa vào `tabindex` hoặc role.

### Kiểm tra bằng công nghệ hỗ trợ và khi tài nguyên lỗi

- **Trình đọc màn hình:** vai trò, tên, trạng thái và hướng dẫn có được công bố đúng không?
- **Điều khiển bằng giọng nói:** nhãn nhìn thấy có khớp tên truy cập được của nút không?
- **Màn hình cảm ứng:** có cần hover hoặc thao tác chính xác bằng con trỏ không?
- **Phóng to 200–400%:** nội dung, focus và nút đóng có bị che hoặc mất không?
- **Mạng chậm/JS lỗi:** HTML gốc có còn liên kết, điều khiển form và hướng dẫn quan trọng không?
- **CSS lỗi:** thứ tự DOM có còn dễ hiểu không, focus native có còn xuất hiện không?
- **Nội dung cập nhật:** trạng thái ARIA có thay đổi kịp với UI, không bị “mở” khi đã đóng?

Việc kiểm thử tổ hợp trình duyệt và công nghệ hỗ trợ thực tế vẫn cần thiết, vì các vai trò/widget có thể được công bố khác nhau dù cùng markup.

## 18. Bản đồ lỗi ARIA hay gặp và cách xử lý

| Dấu hiệu | Vấn đề cốt lõi | Sửa theo hướng |
| --- | --- | --- |
| `div role=button` chỉ dùng `onclick` | Chưa có focus và Enter/Space native. | Dùng `button`; nếu buộc custom, triển khai toàn bộ keyboard. |
| Thêm `tabindex=0` rồi tuyên bố đã hỗ trợ bàn phím | Focus không đồng nghĩa kích hoạt. | Thử hành động thật bằng phím. |
| `aria-label` có nhưng không có click/submit | Có tên nhưng không có hành vi. | Dùng đúng phần tử và xử lý nghiệp vụ. |
| `aria-expanded=true` nhưng panel vẫn hidden | Trạng thái ARIA sai với giao diện. | Đồng bộ `hidden` và `aria-expanded`. |
| `role=checkbox aria-checked` đứng yên | Không tự thay trạng thái hay gửi form. | Dùng checkbox native hoặc code + form integration. |
| `aria-pressed` đặt trên `div` | Trạng thái không tạo cơ chế nút. | Dùng `button aria-pressed` và listener phù hợp. |
| `role=tablist` mà Tab đi qua tất cả, mũi tên không hoạt động | Chưa triển khai mô hình tab và roving tabindex. | Dùng liên kết/section native hoặc thiết kế tabs đầy đủ. |
| `role=menu` trên nav thường | Dùng sai mô hình tương tác, gây kỳ vọng mũi tên. | Dùng `nav` và liên kết bình thường. |
| `aria-activedescendant` thay ID nhưng lựa chọn không đổi | Thuộc tính không tự chuyển focus/chọn. | Cập nhật logic phím, lựa chọn, scroll và ARIA cùng nhau. |
| `aria-modal=true` trên `div` nổi | Không khóa nền hoặc quản lý focus. | Ưu tiên `dialog.showModal()` hoặc mô hình modal hoàn chỉnh. |
| `aria-disabled=true` nhưng nút vẫn chạy | ARIA không chặn click/submit. | Dùng `disabled` native hoặc ngăn hành vi thật. |
| `aria-hidden=true` trên vùng có button | Có thể tạo phần tử focus được nhưng không được công bố. | Đừng ẩn vùng chứa điều khiển còn hoạt động. |
| `aria-required=true` trên input nhưng vẫn gửi rỗng | Không tự tạo native constraint validation. | Dùng `required` khi hỗ trợ và kiểm tra server. |
| `aria-invalid=true` được gắn từ lúc mới mở và không xóa | Công bố lỗi sai thời điểm. | Chỉ gắn khi đã xác định lỗi; cập nhật khi sửa. |
| Custom slider có `aria-valuenow` nhưng mũi tên không đổi giá trị | Chưa có tương tác và form integration. | Dùng `input type=range` hoặc triển khai pattern đầy đủ. |
| Tự dùng `keydown` cùng `click` trên button native | Có thể kích hoạt trùng. | Dùng handler `click` cho nút native. |
| Nội dung cốt lõi ẩn chờ JS tạo widget | Khi script lỗi, người dùng mất tính năng. | HTML gốc có nội dung/điều khiển, JS chỉ nâng cấp. |

## 19. Bài tập thực hành

### Bài 1: Phân tích một “nút” chỉ có ARIA

Cho mã:

```html
<div role="button"
     aria-label="Gửi phản hồi"
     onclick="guiPhanHoi()">
  Gửi
</div>
```

Hãy chỉ ra ít nhất **bốn vấn đề** khi người dùng chỉ dùng bàn phím hoặc khi JavaScript không tải. Viết lại bằng HTML native nếu tác vụ là **gửi một biểu mẫu có textarea** tới máy chủ.

### Bài 2: `tabindex` giải quyết được điều gì?

Một người thêm `tabindex="0"` vào `span role="button"` rồi khẳng định widget đã đạt yêu cầu bàn phím. Nhận định đó đúng hay sai? Hãy nêu cách kiểm tra bằng **Tab, Enter, Space** và giải thích vì sao focus không tương đương kích hoạt.

### Bài 3: Tìm trạng thái disclosure sai

```html
<button aria-expanded="true" aria-controls="them">
  Xem thêm
</button>
<div id="them" hidden>
  Thông tin bổ sung.
</div>
```

Tại sao trạng thái không nhất quán? Nêu hai cách sửa: một cách **không dùng JavaScript**, và một cách dùng `button`/panel với `hidden`, `aria-expanded` được cập nhật cùng nhau.

### Bài 4: Checkbox nên viết thế nào?

So sánh:

```html
<div role="checkbox" aria-checked="false">
  Đồng ý nhận bản tin
</div>
```

và:

```html
<label>
  <input type="checkbox" name="nhan-tin" value="co">
  Đồng ý nhận bản tin
</label>
```

Hãy giải thích phiên bản nào đã có hành vi Space và dữ liệu form theo HTML; phiên bản custom còn phải triển khai những gì nếu muốn tương đương.

### Bài 5: Tabs bị thiếu hành vi

Một nhóm tab có `role="tablist"`, ba phần tử `role="tab"`, `aria-selected` và ba panel, nhưng người dùng không thể dùng mũi tên để đổi tab. Hãy đề xuất những bước cần bổ sung cho một mô hình **tabs tự động kích hoạt**. Nếu JavaScript không chạy, HTML nên có đường đọc nội dung thế nào?

### Bài 6: Modal hay chỉ là một lớp phủ?

Một popup được viết bằng `div role="dialog" aria-modal="true"` cùng CSS `z-index: 9999`. Người dùng vẫn Tab được tới nút phía sau, và không thể đóng bằng Escape. Hãy giải thích vì sao ARIA/CSS chưa đủ. Đề xuất cách dùng `dialog.showModal()` với tên hộp thoại và nút Hủy.

### Bài 7: Disabled và lỗi biểu mẫu

Cho:

```html
<button type="button" aria-disabled="true"
        onclick="xoaDuLieu()">
  Xóa dữ liệu
</button>
<input type="email" name="email" aria-required="true">
```

Hãy chỉ ra điều gì **chưa được bảo đảm** bởi hai thuộc tính ARIA. Nêu thay đổi HTML nếu cần thực sự vô hiệu hóa nút và buộc nhập email.

### Bài 8: Progressive enhancement

Một nhóm chỉ cho người dùng xem tài liệu bằng một custom widget trống:

```html
<lesson-viewer data-lesson="html-101"></lesson-viewer>
```

Toàn bộ nội dung và điều khiển được tạo bằng JavaScript. Khi script bị lỗi 404, trang trống. Hãy đề xuất markup HTML gốc có **tiêu đề, mô tả, liên kết và điều khiển native**, rồi giải thích phần nào nên để JS nâng cấp.

### Bài 9: Kịch bản kiểm thử ARIA

Hãy viết checklist ít nhất **tám thao tác** để xác minh một trang có disclosure, tabs, modal và form không chỉ “có role đúng” mà còn **thực hiện được bằng bàn phím**. Cần có bước thử khi JavaScript không chạy, một bước kiểm tra focus và một bước đối chiếu ARIA với nội dung đang hiển thị.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `div` không tự focus bằng Tab; `role=button` không tự xử lý Enter/Space; tên truy cập “Gửi phản hồi” không tạo hành vi submit; khi script lỗi `onclick` không chạy; không có dữ liệu form/native validation. Một mẫu thích hợp:

```html
<form action="/gui-phan-hoi" method="post">
  <label for="phan-hoi">Phản hồi (bắt buộc)</label>
  <textarea id="phan-hoi" name="phan-hoi" required></textarea>
  <button type="submit">Gửi phản hồi</button>
</form>
```

Server phải có endpoint thật để xử lý.

**Bài 2:** Sai. `tabindex=0` chỉ đưa phần tử vào thứ tự focus tuần tự; cần thử Tab tới, nhấn Enter/Space và xác nhận tác vụ thay đổi. Một nút native đã có hành vi phím, nên thay `span` bằng `button` thường tốt hơn.

**Bài 3:** `aria-expanded=true` báo mở nhưng `hidden` đang ẩn. Phương án native:

```html
<details>
  <summary>Xem thêm</summary>
  <p>Thông tin bổ sung.</p>
</details>
```

Nếu dùng JS, khi mở thì `panel.hidden=false` và `aria-expanded="true"`; khi đóng thì `panel.hidden=true` và `aria-expanded="false"`, cập nhật bởi cùng listener.

**Bài 4:** Checkbox native có focus, Space, checked, tên từ label và dữ liệu form khi được chọn. `div role=checkbox` cần `tabindex`, xử lý Space/click, cập nhật `aria-checked`, tích hợp dữ liệu gửi/validation và xử lý trạng thái khi script lỗi.

**Bài 5:** Cần mô hình focus chỉ một tab trong thứ tự Tab, xử lý ArrowLeft/ArrowRight (có thể Home/End), khi focus chuyển thì cập nhật tab đang chọn, `aria-selected`, panel `hidden` và nội dung; thiết lập `aria-controls`/`aria-labelledby` chính xác. Khi không có JS, dùng liên kết tới các section đang hiển thị; chỉ nâng cấp thành tabs khi script sẵn sàng.

**Bài 6:** `aria-modal` chỉ công bố trạng thái; CSS không tạo inert/focus trap/Escape. Dùng `<dialog aria-labelledby="tieu-de">`, `showModal()`, tiêu đề, nút Hủy và cách xử lý close, kiểm tra focus vào/ra. Có đường dự phòng cho tác vụ quan trọng nếu JS không chạy.

**Bài 7:** `aria-disabled=true` không tự chặn click; dùng `disabled` native nếu muốn thực sự vô hiệu hóa. `aria-required=true` không tự chặn gửi rỗng; dùng `required` trên email native và backend kiểm tra lại. Không dùng disabled client làm bảo vệ xóa dữ liệu.

**Bài 8:** Ví dụ:

```html
<lesson-viewer>
  <article>
    <h2>HTML căn bản</h2>
    <p>Tài liệu về cấu trúc trang và biểu mẫu.</p>
    <a href="/bai-hoc/html-101">Đọc bài học</a>
  </article>
</lesson-viewer>
```

JS có thể bổ sung bộ đếm tiến độ hoặc điều khiển phụ; khi lỗi, nội dung và liên kết vẫn có nghĩa.

**Bài 9:** Checklist gồm: Tab/Shift+Tab qua các điều khiển; xem focus ring; Enter/Space trên nút và disclosure; mũi tên/Home/End ở tabs; đối chiếu `aria-selected` và panel đang hiển thị; mở modal, thử Tab không vào nền, Escape và nút Hủy; focus quay lại nút mở; nhập/gửi form và quan sát lỗi; tắt JS để kiểm tra nội dung native; thử trình đọc màn hình để nghe vai trò/tên/trạng thái.

</details>

## Tài liệu tham khảo

- [W3C WAI — Using ARIA](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/): hướng dẫn bắt đầu với ARIA và kỳ vọng đối với widget.
- [W3C WAI-ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/): các mẫu tương tác và mô hình bàn phím cho button, checkbox, tabs, menu, dialog.
- [W3C WAI-ARIA APG — Button Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/button/): keyboard và trạng thái toggle button.
- [W3C WAI-ARIA APG — Checkbox Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/checkbox/): trạng thái checked và thao tác Space.
- [W3C WAI-ARIA APG — Tabs Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/): tablist, roving tabindex và điều hướng mũi tên.
- [W3C WAI-ARIA APG — Dialog (Modal) Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): focus, tên và đóng modal.
- [WCAG 2.2 — Keyboard (2.1.1)](https://www.w3.org/TR/WCAG22/#keyboard): yêu cầu truy cập bằng bàn phím.
- [WCAG 2.2 — No Keyboard Trap (2.1.2)](https://www.w3.org/TR/WCAG22/#no-keyboard-trap): không để người dùng mắc kẹt.
- [WCAG 2.2 — Focus Visible (2.4.7)](https://www.w3.org/TR/WCAG22/#focus-visible): dấu hiệu focus.
- [MDN — ARIA](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA): vai trò, thuộc tính và giới hạn của ARIA.
- [MDN — `<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): hành vi native của nút HTML.
- [MDN — `<dialog>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog): modal dialog theo HTML.

## Ghi nhớ

- **ARIA bổ sung ngữ nghĩa và thông tin trạng thái; ARIA không tự cài đặt bàn phím, focus, sự kiện, validation hoặc logic nghiệp vụ.**
- `role="button"` **không** biến `div` thành `button`; `tabindex="0"` chỉ làm phần tử vào thứ tự focus, **không** tự kích hoạt Enter/Space.
- `aria-expanded`, `aria-selected`, `aria-checked` và `aria-pressed` phải **khớp trạng thái thật**; thuộc tính không tự mở panel, chọn tab hay bật tính năng.
- `aria-modal="true"` không tự làm nền inert hay giữ focus. Khi cần modal, ưu tiên **`dialog.showModal()`** cùng tên, nút đóng và đường dự phòng.
- `aria-disabled` không thay `disabled`, `aria-required` không thay kiểm tra `required` native, `aria-hidden` không được dùng tùy tiện cho vùng còn có focus.
- Các widget phức tạp như **tabs, menu, listbox, combobox** cần mô hình bàn phím riêng. Nếu chưa triển khai đầy đủ, **HTML đơn giản hơn thường dễ tiếp cận hơn ARIA một nửa**.
- Kiểm thử **tác vụ thật bằng bàn phím**, focus, công nghệ hỗ trợ và trạng thái lỗi — không chỉ kiểm tra có role hoặc tabindex.
- **HTML đúng ngữ nghĩa là nền tảng**: liên kết, nút, radio, checkbox, select, details và form có thể hữu ích ngay khi JavaScript chưa tải hoặc thất bại.

Khi xây dựng **WEB_HTML**, đừng dùng ARIA như một lớp sơn để gọi một phần tử là “nút”, “tab” hoặc “hộp thoại” trong khi người dùng không thể vận hành nó. Khả năng tiếp cận chỉ trở thành thực tế khi **ngữ nghĩa được công bố đúng, thao tác bàn phím hoạt động, focus có thể theo dõi và trạng thái phản ánh hành vi thật** — ngay cả khi CSS, JavaScript hay mạng hoạt động không thuận lợi.
