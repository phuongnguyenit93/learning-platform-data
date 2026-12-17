# `role` và giới hạn khi thay đổi ngữ nghĩa phần tử HTML

**Chương:** ARIA trong HTML  
**Học phần:** WEB_HTML

Một nhóm làm website muốn nút “Xem chi tiết” trông thật đẹp. Họ dùng `<div>`, thêm `role="button"`, rồi tạo viền và màu như nút HTML. Người dùng chuột có thể nhấp, nhưng người dùng bàn phím lại không thể dùng `Tab` để tìm nút, hoặc nhấn `Space` mà không thấy phản hồi.

Vấn đề là **`role` không biến một phần tử thành điều khiển HTML tương ứng**. Nó chủ yếu thay đổi **cách ngữ nghĩa của phần tử được đưa tới công nghệ hỗ trợ** qua accessibility tree. Chức năng, thứ tự focus, cách kích hoạt bằng bàn phím, kiểm tra dữ liệu và những quy tắc HTML khác vẫn phải được thiết kế đúng.

So sánh:

```html
<!-- Nên dùng: nút HTML có ngữ nghĩa và hành vi gốc. -->
<button type="button">Xem chi tiết</button>
```

với:

```html
<!-- Chưa đủ để hoạt động như nút. -->
<div role="button">Xem chi tiết</div>
```

Trường hợp thứ hai có thể được công nghệ hỗ trợ thông báo là “button” nhưng **không tự focus bằng Tab**, không tự xử lý `Enter`/`Space`, không có hành vi submit/reset của button và không tự phản hồi click.

Một nguyên tắc quan trọng trong hướng dẫn WAI-ARIA là: **“No ARIA is better than Bad ARIA”** — không dùng ARIA còn tốt hơn dùng ARIA sai. Điều này không phủ nhận giá trị của ARIA; nó nhắc chúng ta **ưu tiên HTML ngữ nghĩa** và chỉ thêm `role` khi cần, khi hợp lệ, khi thực sự cung cấp đủ hành vi mà vai trò được khai báo ngụ ý.

Bài học tập trung vào `role` theo phạm vi của WEB_HTML: xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, gồm cấu trúc trang, liên kết, bảng, biểu mẫu và nội dung; hiểu trình duyệt tạo DOM và giao diện cho công nghệ hỗ trợ; giữ trang có thể dùng được khi JavaScript hoặc tài nguyên bổ sung tải chậm hay lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTML semantics**, **implicit role**, **explicit role** và **accessibility tree**.
2. Nhận biết các vai trò có sẵn của `<button>`, `<a href>`, `<nav>`, `<main>`, `<ul>`, `<li>`, `<table>`, `<h1>`–`<h6>` và các điều khiển biểu mẫu.
3. Giải thích vì sao **ARIA in HTML giới hạn những role được phép trên từng loại phần tử**, không cho ghi đè tùy ý.
4. Phân biệt `role="none"`/`role="presentation"` với `aria-hidden="true"`, `hidden` và `inert`.
5. Giải thích tại sao thay role **không thay đổi** hành vi gốc: bàn phím, focus, submit, kiểm tra dữ liệu, cú pháp và content model.
6. Dùng đúng `aria-label`, `aria-labelledby`, `aria-describedby`, `aria-pressed`, `aria-expanded` và các trạng thái ARIA trong những trường hợp phù hợp.
7. Tránh nhầm `role="menu"` với danh sách điều hướng, `role="button"` với nút native và `role="heading"` với heading HTML.
8. Kiểm tra bằng DevTools, accessibility tree, bàn phím, trình đọc màn hình và tình huống JavaScript không hoạt động.

---

## 1. Hai lớp cần nhìn: DOM và accessibility tree

Trình duyệt phân tích HTML thành **DOM**. Từ DOM, style và các quy tắc ánh xạ ngữ nghĩa, trình duyệt cũng cung cấp những thông tin cho **accessibility API** mà các công nghệ hỗ trợ như trình đọc màn hình có thể sử dụng.

Ví dụ:

```html
<button type="button" id="nut-luu">
  Lưu thay đổi
</button>
```

Ở mức DOM, đây là một đối tượng `HTMLButtonElement`. Ở mức accessibility, nó thường được trình bày với:

```text
Role: button
Name: Lưu thay đổi
```

Trình duyệt suy ra role **từ phần tử HTML**, không cần tác giả viết `role="button"`.

### 1.1. `role` chủ yếu tác động tới lớp ngữ nghĩa được trình bày

Ví dụ:

```html
<div role="button">Lưu thay đổi</div>
```

Một trình duyệt/công nghệ hỗ trợ có thể trình bày phần tử đó là “button” trong accessibility tree. Tuy nhiên:

- DOM vẫn có phần tử **`div`**.
- Mặc định nó **không phải nút có thể Tab tới**.
- Mặc định nó **không kích hoạt bằng Enter/Space như button native**.
- Nó không tự có `disabled`, `type="submit"` hoặc hành vi gửi form.
- Nó không tự chạy một hành động lưu dữ liệu.

Sơ đồ:

```text
HTML element
     |
     | Các quy tắc ngữ nghĩa HTML
     v
DOM + thuộc tính
     |
     | HTML Accessibility API Mappings và ARIA
     v
Accessibility tree
     |
     v
Công nghệ hỗ trợ đọc tên, vai trò, trạng thái
```

`role` có thể ảnh hưởng giai đoạn **ánh xạ ngữ nghĩa**, nhưng không tự biến `<div>` thành `<button>` trong DOM.

### 1.2. Tên, vai trò, trạng thái và giá trị là các ý khác nhau

| Ý | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Name** | Điều khiển này được gọi là gì? | “Mở hướng dẫn” |
| **Role** | Điều khiển hoặc nội dung này là loại gì? | `button`, `link`, `heading`, `navigation` |
| **State** | Trạng thái hiện tại ra sao? | `pressed`, `expanded`, `checked`, `selected` |
| **Value** | Điều khiển đang mang giá trị gì? | Chuỗi trong input, vị trí của thanh trượt |

Khai báo đúng role mà thiếu tên hoặc thiếu cách vận hành vẫn tạo ra một giao diện khó tiếp cận.

### 1.3. `role` không phải thuộc tính CSS

```html
<div role="button" class="nut-dep">Xem chi tiết</div>
```

CSS có thể làm `<div>` trông giống nút. ARIA có thể khiến nó **được mô tả** là nút. Nhưng CSS và ARIA **không tự cung cấp** hành vi bàn phím của `<button>`.

Câu hỏi thực hành không chỉ là “có role phù hợp chưa?”, mà còn là **“người dùng có hoàn thành tác vụ bằng bàn phím và công nghệ hỗ trợ được không?”**

---

## 2. Implicit role: HTML vốn đã có ngữ nghĩa

**Implicit role** là vai trò được suy ra từ phần tử HTML, đôi khi còn phụ thuộc thuộc tính hoặc vị trí của nó.

Ví dụ:

```html
<nav aria-label="Điều hướng chính">
  <a href="/trang-chu">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<main>
  <h1>Học HTML</h1>
  <p>Trang hướng dẫn có cấu trúc rõ ràng.</p>
  <button type="button">Xem thêm</button>
</main>
```

Những phần tử này có ngữ nghĩa thích hợp **mà không cần ghi role tương đương**:

| HTML | Vai trò accessibility thường tương ứng | Ghi chú |
| --- | --- | --- |
| `<main>` | `main` | Vùng nội dung chính. |
| `<nav>` | `navigation` | Vùng điều hướng. |
| `<a href="...">` | `link` | Có `href` mới là liên kết hoạt động điển hình. |
| `<button>` | `button` | Có hành vi focus và kích hoạt native. |
| `<h1>`–`<h6>` | `heading` với cấp tương ứng | Cấp heading xuất phát từ tên thẻ. |
| `<ul>`, `<ol>` | `list` | Dùng cùng các `<li>`. |
| `<li>` | `listitem` | Cấu trúc mục danh sách. |
| `<table>` | `table` trong ngữ cảnh bảng dữ liệu | Dùng caption, th, scope khi thích hợp. |
| `<input type="checkbox">` | `checkbox` | Trạng thái chọn xuất phát từ điều khiển native. |
| `<input type="radio">` | `radio` | Theo nhóm cùng tên. |
| `<select>` | Ngữ nghĩa điều khiển chọn theo dạng | Không thay bằng một danh sách div tùy tiện. |

Một số phần tử có implicit role **phụ thuộc ngữ cảnh**. Ví dụ `<header>` ở đầu tài liệu có thể được ánh xạ thành vùng `banner`, nhưng `<header>` nằm trong một `<article>` không nhất thiết là `banner` toàn trang. Một `<section>` có tên truy cập thích hợp có thể trở thành vùng `region`, trong khi một section không có tên có ngữ nghĩa accessibility khác.

**Không học thuộc bảng như một danh sách tuyệt đối cho mọi vị trí.** Khi vai trò thay đổi theo điều kiện, cần đối chiếu bảng *ARIA in HTML* và kiểm tra cây accessibility thực tế.

### 2.1. Không lặp lại role mặc định nếu không cần

```html
<!-- Thừa trong đa số tình huống -->
<button type="button" role="button">Lưu</button>

<!-- Đủ rõ và ngắn gọn -->
<button type="button">Lưu</button>
```

Tương tự:

```html
<!-- Thường không cần -->
<main role="main">Nội dung</main>
<nav role="navigation">Điều hướng</nav>
<fieldset role="group">...</fieldset>
```

Ưu tiên:

```html
<main>Nội dung</main>
<nav aria-label="Điều hướng chính">...</nav>
<fieldset>
  <legend>Thông tin liên hệ</legend>
  ...
</fieldset>
```

Ghi role mặc định không thường làm phần tử hoạt động tốt hơn; ngược lại, nó có thể khiến người bảo trì tin rằng **mọi ngữ nghĩa đều phải khai báo thủ công**.

### 2.2. Một trường hợp ngoại lệ cần hiểu

Trong một số tổ hợp trình duyệt/công nghệ hỗ trợ, danh sách `<ul>` mất dấu đầu dòng do CSS có thể không được công bố như danh sách. Có ứng dụng thêm `role="list"` để duy trì ngữ nghĩa này.

Nhưng đây là **biện pháp có điều kiện**, không phải lý do mặc định viết `role="list"` lên mọi `<ul>`. Trước tiên hãy kiểm tra HTML và CSS thực tế trên môi trường mục tiêu.

---

## 3. Explicit role: khi nào thay đổi ngữ nghĩa được phép?

**Explicit role** là một giá trị được tác giả khai báo trong thuộc tính `role`:

```html
<div role="status">Đã cập nhật kết quả.</div>
```

Trong trường hợp phù hợp, ARIA có thể bổ sung hoặc điều chỉnh ngữ nghĩa accessibility của phần tử.

Nhưng điều này có **hai giới hạn lớn**:

1. **Giới hạn hợp lệ của ARIA in HTML:** không phải role nào cũng được đặt trên mọi phần tử HTML.
2. **Giới hạn hành vi:** đặt role không biến phần tử thành điều khiển native tương ứng.

### 3.1. Bảng quy tắc ARIA in HTML

Đặc tả **ARIA in HTML** của W3C có bảng cho từng phần tử, bao gồm:

- Ngữ nghĩa ARIA ngầm định (*implicit semantics*).
- Các role mà tác giả **có thể dùng**.
- Những trạng thái/thuộc tính `aria-*` phù hợp.
- Những trường hợp **không được ghi đè** ngữ nghĩa native.
- Những phần tử **không được đặt tên bằng ARIA** ở vai trò ngầm định tương ứng.

Một ví dụ không hợp lệ về ý định:

```html
<!-- Không được biến nút thành heading bằng cách này -->
<button type="button" role="heading">
  Tìm kiếm
</button>
```

Nút vẫn có những hành vi gốc của button, trong khi công nghệ hỗ trợ được yêu cầu trình bày nó thành heading. Điều này tạo **mâu thuẫn giữa lời mô tả và hành vi**.

Tương tự, không thể tùy tiện gắn mọi role lên `<input>`, `<table>`, `<main>`, `<head>` hay các phần tử khác rồi coi tất cả đều là HTML hợp lệ.

### 3.2. Có phần tử cho phép thay đổi, có phần tử giới hạn mạnh

Ví dụ, theo bảng ARIA in HTML, liên kết có `href` có thể có **một số role thay thế cụ thể** trong các widget phức tạp. Nhưng **không** có nghĩa tác giả được đổi nó thành mọi role tùy thích.

```html
<a href="/bai-hoc">Mở bài học</a>
```

đã có hành vi liên kết gốc. Nếu cố chuyển thành button bằng role:

```html
<a href="/bai-hoc" role="button">Mở bài học</a>
```

thì tác giả tạo ra xung đột về kỳ vọng: liên kết dùng để điều hướng URL; button thường thực hiện **hành động**, và được người dùng kỳ vọng kích hoạt bằng `Enter` **và `Space`**.

Cho dù một role có thể được phép trong bảng, điều đó vẫn **không bảo đảm trải nghiệm đúng nếu hành vi không tương thích**.

### 3.3. Role được phép không đồng nghĩa được khuyến nghị

Một role có thể **hợp lệ về cú pháp/conformance** nhưng vẫn không tốt về thiết kế.

Ví dụ, nếu người dùng cần điều hướng đến trang khác, cách phù hợp vẫn là:

```html
<a href="/bai-hoc">Mở bài học</a>
```

Nếu người dùng cần mở hộp thoại hoặc kích hoạt chức năng:

```html
<button type="button">Mở hộp thoại</button>
```

Hãy chọn **đúng phần tử HTML từ đầu**, thay vì lấy một phần tử khác và cố sửa ngữ nghĩa bằng `role`.

### 3.4. Trường hợp HTML không cho dùng role

Một số phần tử có ngữ nghĩa native rất cụ thể hoặc vai trò cấu trúc đặc biệt; bảng ARIA in HTML có những hàng ghi **“No role”**.

Điều đó nghĩa là tác giả **không được tùy ý ghi đè** ngữ nghĩa của phần tử tương ứng. Ví dụ, `<head>` không phải vùng giao diện để tác giả gắn role `navigation` hay `button`.

Không nên suy đoán một role hợp lệ trên `<div>` sẽ hợp lệ trên mọi phần tử khác.

---

## 4. Role không thay đổi quy tắc HTML

ARIA không thay quy tắc parser, content model hay cấu trúc được phép của HTML.

### 4.1. `role="list"` không thay `<ul>`

```html
<div role="list">
  <div role="listitem">HTML</div>
  <div role="listitem">CSS</div>
</div>
```

Có thể tạo một số ngữ nghĩa danh sách cho công nghệ hỗ trợ, nhưng khi **có thể viết HTML bình thường**, nên ưu tiên:

```html
<ul>
  <li>HTML</li>
  <li>CSS</li>
</ul>
```

Cách thứ hai dễ bảo trì hơn và không phụ thuộc vào việc người viết phải liên tục nhớ mọi role con.

### 4.2. Role không hợp pháp hóa phần tử lồng sai

Ví dụ:

```html
<!-- Không tạo cấu trúc tương tác hợp lệ chỉ bằng role -->
<button type="button">
  <div role="button">Nút bên trong nút</div>
</button>
```

Một button native không được chứa nội dung tương tác lồng theo cách này. `role` không xóa ràng buộc của HTML và cũng không tạo ra một mô hình điều khiển lồng nhau có thể sử dụng tốt bằng bàn phím.

Tương tự:

- Không dùng `role="form"` để hợp pháp hóa form lồng form.
- Không dùng `role="link"` để khiến `<a>` không có `href` tự mang hành vi điều hướng.
- Không dùng `role="table"` để sửa mọi cấu trúc bảng HTML bị lồng sai.
- Không dùng `role="listitem"` để thay thế việc đặt `<li>` đúng trong danh sách khi có thể sửa markup.

### 4.3. CSS không đổi role một cách tùy ý

Một heading:

```html
<h2 class="nho">Nội dung học phần</h2>
```

vẫn là heading dù CSS làm chữ nhỏ.

Một `<div class="to">` không tự trở thành heading chỉ vì CSS làm chữ lớn:

```html
<div class="to">Nội dung học phần</div>
```

Nếu thực sự là heading, dùng `<h2>`, không mặc định chọn:

```html
<div role="heading" aria-level="2">
  Nội dung học phần
</div>
```

Cách ARIA có thể phục vụ tình huống không thể thay đổi HTML trong một hệ thống đặc biệt, nhưng **không phải lựa chọn ưu tiên** cho nội dung mới.

---

## 5. Một role là lời hứa về cách người dùng thao tác

Hướng dẫn WAI-ARIA Authoring Practices nhấn mạnh: **“A role is a promise.”**

Nếu phần tử được công bố là button, người dùng có quyền kỳ vọng:

- Nó có một tên có ý nghĩa.
- Có thể tìm thấy bằng bàn phím.
- Có thể được kích hoạt bằng các phím thông dụng của button.
- Trạng thái bật/tắt hoặc vô hiệu hóa được thông báo nhất quán nếu có.
- Chức năng thực tế tương xứng với tên gọi.
- Focus sau hành động được quản lý hợp lý.

### 5.1. Ví dụ `div role="button"` sai

```html
<div role="button" onclick="xemChiTiet()">
  Xem chi tiết
</div>
```

Các vấn đề:

1. `<div>` không tự nằm trong vòng Tab.
2. Không có hành vi native khi nhấn `Enter` hoặc `Space`.
3. `onclick` chỉ xử lý một phần tương tác.
4. Không có hành vi `disabled` của button native.
5. Nếu JavaScript không chạy, vùng này có thể trở thành “nút” không thể thực hiện tác vụ.

### 5.2. Bản tốt hơn bằng HTML native

```html
<button type="button" id="nut-chi-tiet">
  Xem chi tiết
</button>
```

Trình duyệt cung cấp sẵn khả năng focus và kích hoạt phím theo button. JavaScript chỉ cần xử lý nghiệp vụ nếu đó không phải hành vi HTML khai báo có sẵn.

Nếu mục đích thực chất là **mở một tài liệu khác**:

```html
<a href="/chi-tiet">Xem chi tiết</a>
```

lại phù hợp hơn. Liên kết có thể sử dụng ngay khi JavaScript chưa chạy.

### 5.3. Nếu buộc phải dùng `div role="button"`

Trong một hệ thống di sản không thể thay phần tử, bạn phải **tự chịu trách nhiệm** thực hiện hành vi.

```html
<div
  id="nut-gia"
  role="button"
  tabindex="0"
  aria-label="Mở hướng dẫn"
>
  Mở hướng dẫn
</div>
```

JavaScript minh họa:

```js
const nut = document.querySelector("#nut-gia");

function moHuongDan() {
  console.log("Mở hướng dẫn.");
}

nut.addEventListener("click", moHuongDan);

nut.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    if (!event.repeat) {
      moHuongDan();
    }
  }

  if (event.key === " ") {
    // Không để Space cuộn trang khi đang kích hoạt nút.
    event.preventDefault();
  }
});

nut.addEventListener("keyup", (event) => {
  if (event.key === " ") {
    event.preventDefault();
    moHuongDan();
  }
});
```

Đây chỉ là ví dụ **giải thích phần hành vi bị thiếu**, chưa phải một polyfill hoàn chỉnh cho mọi trình duyệt, thiết bị, tương tác cảm ứng và trạng thái vô hiệu hóa. Cần xử lý đầy đủ nếu sử dụng thực tế.

Nó cũng cho thấy lý do nên viết:

```html
<button type="button">Mở hướng dẫn</button>
```

ngay từ đầu. Một thuộc tính `role` không thể thay thế hàng loạt hành vi mà trình duyệt vốn cung cấp miễn phí.

### 5.4. `tabindex="0"` chưa phải button

```html
<div tabindex="0">Xem chi tiết</div>
```

Phần tử này có thể vào thứ tự Tab, nhưng chưa có role button và chưa tự xử lý `Enter`/`Space` như button.

Ngược lại:

```html
<div role="button">Xem chi tiết</div>
```

có role nhưng chưa có focus theo Tab.

Và:

```html
<div role="button" tabindex="0">Xem chi tiết</div>
```

vẫn chưa có hành vi bàn phím nếu không được bổ sung.

**Role, khả năng focus và hành vi là ba yếu tố phải được phân biệt.**

---

## 6. Đặt tên truy cập đúng cách

ARIA có thể bổ sung tên cho một phần tử có khả năng nhận tên. Nhưng không phải cứ gắn `aria-label` lên một phần tử bất kỳ là điều tốt.

### 6.1. Ưu tiên văn bản nhìn thấy

```html
<button type="button">
  Mở bộ lọc
</button>
```

Tên truy cập có thể được suy ra từ văn bản “Mở bộ lọc”.

Nếu chỉ dùng biểu tượng:

```html
<button type="button" aria-label="Đóng hộp thoại">
  <span aria-hidden="true">×</span>
</button>
```

`aria-label` giúp công nghệ hỗ trợ nhận biết chức năng, còn biểu tượng `×` không cần tự được đọc như nội dung.

Một nhược điểm của nút chỉ có icon là người dùng nhìn thấy có thể không rõ chức năng. Khi có chỗ, **nút có văn bản nhìn thấy** thường dễ sử dụng hơn.

### 6.2. `aria-labelledby`: đặt tên từ một phần tử khác

```html
<h2 id="bo-loc-tieu-de">Bộ lọc bài học</h2>

<section aria-labelledby="bo-loc-tieu-de">
  <p>Chọn các điều kiện tìm kiếm.</p>
</section>
```

`aria-labelledby` tham chiếu ID của phần tử chứa tên. Tên này cũng là nội dung thật trong trang, nên người dùng nhìn thấy và công nghệ hỗ trợ có cùng mốc tham chiếu.

Không đặt hai phần tử cùng `id`, và đừng viết `aria-labelledby="#bo-loc-tieu-de"`: thuộc tính này cần **danh sách ID**, không phải selector CSS có dấu `#`.

### 6.3. `aria-describedby`: mô tả bổ sung

```html
<label for="ma-khoa">Mã khóa học</label>
<p id="goi-y-ma-khoa">
  Nhập mã gồm 3 đến 12 ký tự.
</p>

<input
  id="ma-khoa"
  name="maKhoa"
  minlength="3"
  maxlength="12"
  aria-describedby="goi-y-ma-khoa"
>
```

Tên trường đến từ `<label>`, còn hướng dẫn bổ sung đến từ `aria-describedby`.

Đừng dùng `aria-describedby` thay thế cho nhãn có tên rõ. Hai nhiệm vụ khác nhau: **đặt tên** và **giải thích thêm**.

### 6.4. `aria-label` không hợp lệ/được khuyến nghị ở mọi nơi

Một số vai trò **không cho phép tác giả đặt tên** bằng `aria-label` hoặc `aria-labelledby`. Bảng ARIA in HTML có ghi **Naming Prohibited** cho các trường hợp này.

Ví dụ, không nên dùng:

```html
<span aria-label="Thông tin quan trọng">
  Nội dung dài đang hiển thị.
</span>
```

rồi trông đợi tên ARIA sẽ thay mọi nội dung thật theo cách dễ dự đoán. Hãy sử dụng văn bản HTML có ngữ nghĩa. Chỉ đặt tên cho vùng hoặc điều khiển **thực sự cần tên và được phép nhận tên**.

---

## 7. `role="none"` và `role="presentation"`

Hai role này là **đồng nghĩa về mục đích**: yêu cầu bỏ đi ngữ nghĩa vai trò của phần tử trong accessibility tree theo những quy tắc cho phép. Chúng không đồng nghĩa với việc ẩn nội dung khỏi người đọc màn hình hay ẩn phần tử trên trang.

### 7.1. Ví dụ bỏ ngữ nghĩa danh sách

```html
<ul role="none">
  <li>Ngày sinh:</li>
  <li>01/01/2000</li>
</ul>
```

Trong trường hợp được áp dụng, vai trò **danh sách và mục danh sách** có thể bị bỏ khỏi accessibility tree, trong khi văn bản vẫn có thể được đọc.

Đó là lý do bạn **không nên** áp dụng `role="none"` vào một danh sách thông tin thật:

```html
<!-- Không nên khi đây là danh sách có ý nghĩa -->
<ul role="none">
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
```

Người dùng trình đọc màn hình có thể mất khả năng nhận biết đây là danh sách có ba mục.

### 7.2. `none` không bằng `aria-hidden="true"`

So sánh:

```html
<div role="none">
  Văn bản vẫn có thể được đọc.
</div>
```

với:

```html
<div aria-hidden="true">
  Nội dung này bị yêu cầu loại khỏi accessibility tree.
</div>
```

`role="none"`/`presentation` nhằm loại bỏ **ngữ nghĩa vai trò** của phần tử, không nhất thiết loại bỏ nội dung văn bản.

`aria-hidden="true"` lại có mục đích ẩn phần tử và cây con liên quan khỏi công nghệ hỗ trợ. Nó không tự ẩn bằng mắt và **không tự ngăn focus bằng bàn phím**.

### 7.3. Không dùng `aria-hidden` trên nội dung cần tương tác

```html
<!-- Sai về khả năng tiếp cận -->
<button aria-hidden="true" type="button">
  Gửi đăng ký
</button>
```

Nút vẫn có thể nhận focus và nhấp, nhưng đã bị yêu cầu ẩn khỏi cây accessibility. Điều này có thể khiến người dùng bàn phím/công nghệ hỗ trợ khó hiểu họ vừa đến đâu.

Nếu mục tiêu thật sự là ẩn một phần giao diện:

```html
<div hidden>
  Nội dung chưa hiển thị.
</div>
```

hoặc dùng cơ chế `inert` phù hợp khi muốn phần giao diện không thể tương tác. Hãy hiểu sự khác nhau trước khi chọn.

### 7.4. `role="none"` bị bỏ qua trong một số trường hợp

Theo nguyên tắc **presentational role conflict resolution**, trình duyệt có thể **bỏ qua** yêu cầu `none`/`presentation` nếu phần tử:

- Có thể được focus hoặc tương tác theo những điều kiện phù hợp.
- Có thuộc tính ARIA toàn cục khiến việc bỏ vai trò tạo xung đột.
- Nằm trong một cấu trúc có quy tắc role con đặc biệt.

Ví dụ:

```html
<div role="none" tabindex="0">
  Một phần tử có thể focus.
</div>
```

Không nên suy rằng role `none` chắc chắn khiến phần tử này biến mất khỏi accessibility tree, vì sự hiện diện của focus tạo **xung đột với ý định loại vai trò**.

Tương tự:

```html
<h2 role="none" aria-describedby="goi-y">
  Tiêu đề
</h2>
<p id="goi-y">Mô tả bổ sung.</p>
```

Việc có một trạng thái/thuộc tính ARIA toàn cục có thể khiến trình duyệt phải **giữ ngữ nghĩa native** thay vì áp dụng role presentational.

**Kết luận:** Đừng dùng `role="none"` như một cách “xóa” ngữ nghĩa tùy tiện khi chưa hiểu các ngoại lệ.

### 7.5. `hidden`, `inert` và `aria-hidden` khác gì?

| Cơ chế | Ẩn khỏi trình bày thông thường? | Ngăn focus/tương tác thông thường? | Mục đích chính |
| --- | --- | --- | --- |
| `role="none"` | Không | Không | Bỏ ngữ nghĩa role khi áp dụng được |
| `aria-hidden="true"` | Không | Không tự động | Loại khỏi accessibility tree |
| `hidden` | Thường có | Thường có, vì không hiển thị/không tương tác | Ẩn phần HTML |
| `inert` | Không nhất thiết | Có, với vùng con trở nên inert | Ngăn tương tác/focus trong một vùng |
| CSS `display: none` | Có | Có trong hành vi thông thường | Không hiển thị phần tử và cây con |

Bảng là mô hình thực hành, không thay chi tiết đặc tả về các ngoại lệ như dialog modal hoặc cơ chế CSS đặc biệt. Khi thiết kế ẩn/hiện, kiểm thử trạng thái focus và accessibility tree thực tế.

---

## 8. Role và trạng thái: không nên gán thông tin mâu thuẫn

Một phần tử có thể đã tự quản lý trạng thái nhờ HTML native. Thêm trạng thái ARIA trái ngược không khiến trình duyệt tự đổi trạng thái gốc.

### 8.1. Checkbox native

```html
<label>
  <input
    type="checkbox"
    name="nhanTin"
    checked
  >
  Nhận thông báo
</label>
```

Trình duyệt biết checkbox đang được chọn nhờ `.checked`/thuộc tính HTML.

Không nên viết:

```html
<!-- Mâu thuẫn: checked thật nhưng ARIA bảo false -->
<input
  type="checkbox"
  checked
  aria-checked="false"
>
```

Trong những trường hợp native tương ứng, trạng thái thực tế của HTML **được ưu tiên** và giá trị ARIA mâu thuẫn có thể bị user agent bỏ qua. Viết hai nguồn trạng thái trái ngược làm tài liệu khó bảo trì và không đáng tin cậy.

Nếu cần đổi checkbox:

```js
const checkbox = document.querySelector("#nhan-tin");

checkbox.checked = false;
```

đó mới là thay đổi **trạng thái native**.

### 8.2. Nút bật/tắt: `aria-pressed`

Một trường hợp ARIA bổ sung hữu ích là **toggle button**:

```html
<button
  type="button"
  id="nut-yeu-thich"
  aria-pressed="false"
>
  Yêu thích
</button>
```

Nút đã có role `button` native; `aria-pressed` bổ sung trạng thái **đang được nhấn/bật**.

Khi người dùng bật:

```js
const nut = document.querySelector("#nut-yeu-thich");

nut.setAttribute("aria-pressed", "true");
```

Tuy nhiên, chỉ sửa ARIA chưa có nghĩa trạng thái nghiệp vụ đã được lưu. Ứng dụng còn phải đồng bộ UI và dữ liệu thực sự.

Một cách tổ chức tốt là giữ **tên nút ổn định** (“Yêu thích”) rồi thay đổi trạng thái `aria-pressed` để công nghệ hỗ trợ nhận biết bật/tắt. Nếu tên nút luôn đổi thành “Bỏ yêu thích” khi bật, cần xem lại liệu đây còn là mô hình toggle button cùng tên hay là một nút hành động thay đổi theo trạng thái.

### 8.3. Nội dung mở rộng: `aria-expanded`

Nếu dùng HTML native:

```html
<details>
  <summary>Thông tin bổ sung</summary>
  <p>Ghi chú về bài học HTML.</p>
</details>
```

trình duyệt quản lý trạng thái mở/đóng cùng hành vi bàn phím. Không cần tự dựng một `div role="button"` cộng nhiều thuộc tính ARIA.

Nếu một widget tùy biến thật sự cần nút mở rộng:

```html
<button
  type="button"
  id="nut-mo-rong"
  aria-expanded="false"
  aria-controls="noi-dung-them"
>
  Xem hướng dẫn
</button>

<div id="noi-dung-them" hidden>
  Hướng dẫn chi tiết.
</div>
```

Khi script chạy, phải cập nhật **cả**:

```js
const nut = document.querySelector("#nut-mo-rong");
const noiDung = document.querySelector("#noi-dung-them");

nut.addEventListener("click", () => {
  const mo = nut.getAttribute("aria-expanded") === "true";

  nut.setAttribute("aria-expanded", String(!mo));
  noiDung.hidden = mo;
});
```

`aria-expanded` **chỉ mô tả** trạng thái mở/đóng. Nó không tự hiển thị hoặc ẩn DOM. `aria-controls` giúp mô tả quan hệ nhưng cũng không tự tạo hành vi điều khiển.

### 8.4. Không trộn các trạng thái không cùng mục đích

- `aria-pressed`: thường phù hợp với **toggle button**.
- `aria-expanded`: phần tử điều khiển đang mở/đóng một vùng nội dung.
- `aria-selected`: lựa chọn trong một số widget có mô hình lựa chọn, ví dụ tab.
- `aria-checked`: trạng thái của một số vai trò chọn/bật như checkbox hoặc switch tùy cấu trúc.
- `aria-current="page"`: xác định link tới trang hiện tại trong một tập điều hướng.
- `aria-invalid`: mô tả trạng thái lỗi của đầu vào khi cần.

Không mặc định đổi tất cả thành `aria-selected="true"` chỉ vì “đang được chọn”. Mỗi vai trò có tập trạng thái phù hợp riêng trong WAI-ARIA.

---

## 9. Landmarks: dùng HTML thay vì `role` khi có thể

**Landmarks** giúp công nghệ hỗ trợ điều hướng nhanh qua các vùng lớn của trang.

Một cấu trúc cơ bản:

```html
<header>
  <p>Tên website</p>
</header>

<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<main>
  <h1>Kiến thức HTML</h1>
  <p>Nội dung chính.</p>
</main>

<footer>
  <p>Thông tin liên hệ.</p>
</footer>
```

Không cần đổi tất cả thành:

```html
<div role="banner">...</div>
<div role="navigation">...</div>
<div role="main">...</div>
<div role="contentinfo">...</div>
```

Đó có thể là cách phục hồi ngữ nghĩa trong một số trường hợp hệ thống không cho sửa HTML, nhưng với trang mới, phần tử native giúp mã tự mô tả tốt hơn.

### 9.1. Nhiều `<nav>` thì nên đặt tên rõ

```html
<nav aria-label="Điều hướng chính">
  ...
</nav>

<nav aria-label="Điều hướng bài học">
  ...
</nav>
```

Cả hai có implicit role `navigation`. Hai tên khác nhau giúp người dùng phân biệt vùng nào phục vụ tác vụ nào.

Không cần viết `aria-label="Điều hướng chính navigation"` vì công nghệ hỗ trợ thường đã công bố role của landmark. Tên nên mô tả **mục đích riêng** của vùng.

### 9.2. `<section>` và `role="region"`

Một section có tên truy cập có thể được ánh xạ thành một vùng `region`:

```html
<section aria-labelledby="muc-tieu">
  <h2 id="muc-tieu">Mục tiêu bài học</h2>
  <p>Hiểu vai trò của ARIA.</p>
</section>
```

Tuy nhiên, nếu trang có hàng chục section nhỏ đều đặt thành landmark, danh sách vùng dành cho công nghệ hỗ trợ có thể trở nên rối. Chỉ dùng landmark/region khi **thực sự hỗ trợ định hướng**.

### 9.3. Không ghi `role="navigation"` lên một danh sách bất kỳ

Một danh sách liên kết trong phần nội dung có thể chỉ là **tài liệu tham khảo**, không phải một vùng điều hướng cấp trang:

```html
<h2>Tài liệu đọc thêm</h2>
<ul>
  <li><a href="/docs/html">HTML</a></li>
  <li><a href="/docs/aria">ARIA</a></li>
</ul>
```

Nó không tự cần `role="navigation"` hay `role="menu"`. Chọn role theo **chức năng trong trải nghiệm**, không chỉ vì bên trong có link.

---

## 10. Danh sách và bảng: role không thay thế cấu trúc

### 10.1. Danh sách

```html
<ul>
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
```

HTML cung cấp cả thông tin **đây là danh sách** và **đây là các mục**.

Không làm mất thông tin bằng:

```html
<!-- Không nên cho danh sách nội dung thật -->
<ul role="presentation">
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
```

Trong tình huống role presentational được áp dụng, ngữ nghĩa danh sách có thể bị bỏ đi; điều này làm mất khả năng định hướng theo số lượng mục trong một số trình đọc màn hình.

### 10.2. Bảng dữ liệu

```html
<table>
  <caption>Tiến độ học tập</caption>

  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>Hoàn thành</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>Đang học</td>
    </tr>
  </tbody>
</table>
```

`<caption>`, `<th>` và `scope` giúp mô tả dữ liệu theo hàng/cột. **Không cần** thêm `role="table"`, `role="row"` và `role="cell"` vào mọi phần tử chỉ để “hỗ trợ trình đọc màn hình”.

### 10.3. Đừng dùng `role="presentation"` để “làm đẹp” bảng dữ liệu

```html
<!-- Sai mục tiêu khi đây là bảng dữ liệu thật -->
<table role="presentation">
  ...
</table>
```

Tác giả đã yêu cầu bỏ ngữ nghĩa bảng khỏi accessibility tree; mối liên hệ hàng/cột và các vai trò cấu trúc liên quan có thể không còn được trình bày như bảng dữ liệu.

Nếu mục tiêu chỉ là **bố cục trang**, nên dùng CSS Grid/Flexbox và các phần tử HTML ngữ nghĩa phù hợp, thay vì tạo bảng bố cục rồi tìm cách xóa ngữ nghĩa bằng ARIA.

### 10.4. `role="grid"` không phải bản nâng cấp tự động của `<table>`

Một bảng dữ liệu tĩnh không cần được chuyển thành `grid` chỉ vì tác giả muốn nó “hiện đại” hơn.

Role `grid` thường ngụ ý mô hình widget có thể tương tác theo ô, có quy tắc bàn phím như mũi tên và quản lý focus. Việc đổi role có thể khiến trình đọc màn hình thông báo khác, trong khi ứng dụng không đáp ứng tương tác được hứa.

**Nếu chỉ cần người dùng đọc dữ liệu, dùng bảng HTML native.**

---

## 11. `role="menu"` và `role="toolbar"` không chỉ là giao diện

Một danh sách link điều hướng thông thường:

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-hoc">Bài học</a></li>
  </ul>
</nav>
```

Không nên viết:

```html
<ul role="menu">
  <li><a href="/">Trang chủ</a></li>
  <li><a href="/bai-hoc">Bài học</a></li>
</ul>
```

chỉ vì trông giống một “menu”.

Trong WAI-ARIA, `menu` là một **mẫu widget tương tác đặc biệt**, không đồng nghĩa với menu điều hướng trên website. Nó thường có:

- Vai trò con `menuitem`, `menuitemcheckbox` hoặc `menuitemradio`.
- Quy tắc focus giữa các mục.
- Phím mũi tên để điều hướng theo hướng thích hợp.
- Cơ chế mở/đóng menu con khi có.
- Escape và các hành vi bàn phím tương ứng.
- Tên và trạng thái nhất quán.

Thêm `role="menu"` nhưng chỉ còn các link theo Tab như trước có thể tạo **kỳ vọng sai** cho công nghệ hỗ trợ.

### 11.1. Toolbar cũng cần mô hình thao tác

Một nhóm nút thường:

```html
<div aria-label="Thao tác bài học">
  <button type="button">In</button>
  <button type="button">Lưu</button>
</div>
```

Nếu cần vai trò nhóm có tên, có thể thiết kế một `<div role="group" aria-label="Thao tác bài học">` phù hợp, với các nút native.

Đừng gắn `role="toolbar"` chỉ để căn các nút nằm ngang. Một toolbar theo mẫu ARIA thường có **quy ước di chuyển focus bằng phím mũi tên**, tổ chức các control và hướng tương ứng.

Khi thực sự xây widget toolbar, tham khảo **ARIA Authoring Practices Guide** và kiểm thử bàn phím đầy đủ; không chỉ thêm một role rồi xem như xong.

### 11.2. Tablist đòi hỏi tab và panel đúng quan hệ

```html
<div role="tablist">
  ...
</div>
```

một mình chưa đủ để tạo hệ thống tab. Cần mô hình `tab`, `tabpanel`, trạng thái `aria-selected`, quan hệ ID, focus và hành vi bàn phím theo hướng dẫn.

Nếu chỉ cần chuyển sang trang khác, dùng **link**. Nếu chỉ cần mở rộng đoạn nội dung, `<details>` thường nhẹ hơn.

---

## 12. Heading: `role="heading"` và `aria-level`

Trong HTML mới:

```html
<h1>HTML dễ tiếp cận</h1>
<h2>Các role phổ biến</h2>
<h3>Button và link</h3>
```

Các thẻ heading cung cấp **role heading** và **cấp heading** theo chính tên thẻ.

### 12.1. Vai trò bổ sung khi không thể dùng heading native

Trong một hệ thống không thể đổi thẻ:

```html
<div role="heading" aria-level="2">
  Các role phổ biến
</div>
```

có thể thông báo ngữ nghĩa “heading cấp 2” cho công nghệ hỗ trợ nếu được dùng hợp lệ.

Nhưng nó vẫn là `<div>` trong DOM. Nó không làm thay đổi mọi đặc tính HTML, browser reader mode, CSS mặc định hoặc thuật toán xử lý cấu trúc thành một `<h2>` thật.

### 12.2. Không gắn role heading lên button

```html
<!-- Không nên và có thể không hợp lệ theo ARIA in HTML -->
<button type="button" role="heading" aria-level="2">
  Các role phổ biến
</button>
```

Button là một điều khiển, còn heading là một tiêu đề cấu trúc. Gắn hai ý nghĩa mâu thuẫn lên cùng phần tử tạo vấn đề về ngữ nghĩa và hành vi.

Nếu phần heading cần một nút mở rộng, hãy dùng **heading chứa nút** theo mẫu phù hợp:

```html
<h2>
  <button type="button" aria-expanded="false">
    Các role phổ biến
  </button>
</h2>
```

Và nhớ rằng `aria-expanded` cần được cập nhật cùng vùng nội dung thực nếu ứng dụng triển khai bộ mở rộng tùy biến.

### 12.3. Trật tự heading vẫn cần logic

Đừng dùng `role="heading" aria-level="1"` trên nhiều đoạn ngẫu nhiên để tạo chữ lớn hoặc nhấn mạnh. Hãy tạo dàn ý có tiêu đề chính và các mục con hợp lý.

ARIA không thay thế tư duy tổ chức nội dung.

---

## 13. Role và biểu mẫu: native validation quan trọng hơn

Ví dụ biểu mẫu native:

```html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa</label>

  <input
    id="tu-khoa"
    name="q"
    type="search"
    required
  >

  <button type="submit">Tìm</button>
</form>
```

Trình duyệt có thể:

- Focus input.
- Nhận dữ liệu văn bản.
- Kiểm tra `required`.
- Xử lý bàn phím theo `type="search"`.
- Tạo dữ liệu gửi theo `name`.
- Gửi form qua GET đến endpoint.

Thay input bằng:

```html
<div role="textbox" contenteditable="true"></div>
```

không tự mang toàn bộ các khả năng trên. Nó không tự có `name` để gửi form, không tự có constraint validation của input và có thể cần logic đặc biệt để xử lý văn bản, dòng mới và công nghệ hỗ trợ.

### 13.1. Vai trò ARIA không tự làm form gửi dữ liệu

```html
<div role="checkbox" aria-checked="true">
  Nhận thông báo
</div>
```

không tự trở thành một input checkbox được gửi tới máy chủ. Nếu muốn người dùng chọn nhận tin, dùng:

```html
<label>
  <input
    type="checkbox"
    name="nhanTin"
    value="co"
  >
  Nhận thông báo
</label>
```

Nếu ứng dụng thật sự xây widget tùy biến, phải triển khai **bàn phím, focus, trạng thái và cách đưa dữ liệu vào form**. Điều đó phức tạp hơn nhiều so với dùng phần tử HTML native.

### 13.2. `aria-required` không thay `required`

```html
<input name="email" type="email" aria-required="true">
```

không tự bảo đảm trình duyệt chặn submit khi trường rỗng theo cùng cách như:

```html
<input name="email" type="email" required>
```

Với điều khiển native, ưu tiên `required` và các ràng buộc HTML khác. `aria-required` có thể có vai trò ở widget tùy biến hợp lệ nhưng không nên được dùng như **một thay thế cho validation HTML**.

### 13.3. `aria-disabled` không thay `disabled`

```html
<button type="button" aria-disabled="true">
  Gửi
</button>
```

`aria-disabled` mô tả trạng thái disabled cho công nghệ hỗ trợ, nhưng **không tự ngăn** click hoặc sự kiện bàn phím.

Với nút native cần bị vô hiệu hóa:

```html
<button type="button" disabled>
  Gửi
</button>
```

thường phù hợp hơn nếu muốn ngăn tương tác. Tuy nhiên, cần cân nhắc UX vì nút disabled không thể focus theo hành vi native thông thường; đôi khi ứng dụng muốn giữ một nút được focus để giải thích tại sao tác vụ không khả dụng. Khi đó cần thiết kế rõ thay vì chỉ thêm `aria-disabled`.

### 13.4. Lỗi xác thực cần văn bản thật

```html
<label for="email">Email</label>

<input
  id="email"
  name="email"
  type="email"
  required
  aria-describedby="email-loi"
>

<p id="email-loi" hidden>
  Vui lòng nhập địa chỉ email hợp lệ.
</p>
```

Khi ứng dụng phát hiện lỗi, nó có thể hiển thị đoạn mô tả và đặt `aria-invalid="true"` trên trường. Nhưng thuộc tính ARIA không tự tạo thông báo, không tự đưa focus đến trường lỗi và không thay kiểm tra dữ liệu máy chủ.

Một giao diện có ARIA đúng vẫn có thể thất bại nếu người dùng không hiểu lỗi hoặc không sửa được bằng bàn phím.

---

## 14. Vai trò, tên và trạng thái phải khớp trải nghiệm thật

Khi thiết kế một control, hãy kiểm tra từng lớp:

```text
Người dùng nhìn thấy gì?
          |
          v
Phần tử HTML native phù hợp là gì?
          |
          v
Vai trò accessibility có sẵn là gì?
          |
          v
Cần bổ sung tên/trạng thái ARIA nào không?
          |
          v
Bàn phím có vận hành như vai trò được công bố không?
          |
          v
Khi JS/CSS lỗi thì tác vụ cơ bản còn không?
```

### 14.1. Link dùng để điều hướng

```html
<a href="/chuong/html">Mở chương HTML</a>
```

- Role ngầm định: link.
- Tên: “Mở chương HTML”.
- Hành vi: điều hướng theo URL và phím Enter.
- Không cần `role="button"`.

### 14.2. Button dùng để thực hiện tác vụ

```html
<button type="button">Thêm vào danh sách</button>
```

- Role ngầm định: button.
- Tên: văn bản bên trong.
- Hành vi bàn phím native: Enter/Space.
- JavaScript hoặc logic tương ứng xử lý nghiệp vụ nếu cần.

### 14.3. Checkbox dùng để chọn trạng thái

```html
<label>
  <input type="checkbox" name="docXong">
  Đã đọc xong bài
</label>
```

- Role ngầm định: checkbox.
- Trạng thái: `.checked`.
- Bàn phím: Space thay đổi trạng thái.
- Có thể gửi dữ liệu với form nếu trường có tên và điều kiện phù hợp.

### 14.4. Details dùng để mở rộng nội dung

```html
<details>
  <summary>Giải thích thuật ngữ</summary>
  <p>
    Accessibility tree mô tả ngữ nghĩa
    của nội dung cho công nghệ hỗ trợ.
  </p>
</details>
```

- Cơ chế native quản lý mở/đóng.
- Không cần tự tạo `role="button"` trên summary.
- Không cần JS cho hành vi cơ bản.

---

## 15. Ví dụ HTML hoàn chỉnh: HTML native trước, ARIA bổ sung đúng chỗ

Ví dụ sau là một trang học HTML nhỏ. Nó minh họa:

- Landmark `<header>`, `<nav>`, `<main>`, `<footer>` **không cần role thừa**.
- Hai vùng điều hướng có tên khác nhau.
- `aria-current="page"` cho liên kết đang ở trang hiện tại.
- `<section aria-labelledby>` có heading.
- Danh sách `<ul>/<li>` và bảng dữ liệu `<table>/<th>` có ngữ nghĩa native.
- Biểu mẫu tìm kiếm GET có label và `required`.
- `<details>/<summary>` mở rộng nội dung **không cần JavaScript**.
- Một toggle button **chỉ xuất hiện khi JavaScript đã gắn hành vi**, sử dụng `aria-pressed` để thông báo trạng thái cục bộ.
- Một `role="status"` được cập nhật khi người dùng bật/tắt, không tự ý thay đổi dữ liệu máy chủ.

**Giới hạn:** URL `/tim-kiem` là endpoint minh họa; trong sản phẩm phải có máy chủ xử lý. Nút “Yêu thích” chỉ thay đổi trạng thái **trong trang hiện tại**, không lưu lên máy chủ. Nếu JavaScript không chạy, nút này không xuất hiện và không giả làm một thao tác hoạt động.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ARIA trong HTML – Role và ngữ nghĩa</title>

  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    nav ul {
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      padding-inline-start: 1.25rem;
    }

    input, button {
      font: inherit;
    }

    button {
      padding: 0.5rem 0.75rem;
    }

    a:focus-visible,
    button:focus-visible,
    input:focus-visible,
    summary:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    table {
      border-collapse: collapse;
      width: 100%;
    }

    th, td {
      border: 1px solid #777;
      padding: 0.5rem;
      text-align: left;
    }

    [aria-pressed="true"] {
      border: 3px solid currentColor;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng, tới nội dung chính</a>

  <header>
    <p>Học phần WEB_HTML</p>

    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/">Trang chủ</a></li>
        <li>
          <a href="/html" aria-current="page">HTML</a>
        </li>
        <li><a href="/css">CSS</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Role và ngữ nghĩa HTML</h1>

    <nav aria-label="Điều hướng trong bài">
      <ul>
        <li><a href="#khai-niem">Khái niệm</a></li>
        <li><a href="#vi-du">Ví dụ</a></li>
      </ul>
    </nav>

    <section aria-labelledby="khai-niem">
      <h2 id="khai-niem">Khái niệm</h2>

      <p>
        HTML ngữ nghĩa thường đã có vai trò accessibility
        phù hợp. Chỉ bổ sung ARIA khi có lý do rõ ràng.
      </p>

      <details>
        <summary>Vì sao không gắn role trên mọi phần tử?</summary>

        <p>
          Role thừa có thể gây mâu thuẫn với cách trình duyệt
          hiểu phần tử HTML, trong khi không tạo thêm
          hành vi bàn phím hay chức năng thực tế.
        </p>
      </details>
    </section>

    <section aria-labelledby="vi-du">
      <h2 id="vi-du">Ví dụ thực tế</h2>

      <table>
        <caption>Thẻ HTML và vai trò thường tương ứng</caption>

        <thead>
          <tr>
            <th scope="col">Phần tử</th>
            <th scope="col">Vai trò</th>
          </tr>
        </thead>

        <tbody>
          <tr>
            <th scope="row">button</th>
            <td>button</td>
          </tr>
          <tr>
            <th scope="row">a có href</th>
            <td>link</td>
          </tr>
          <tr>
            <th scope="row">nav</th>
            <td>navigation</td>
          </tr>
        </tbody>
      </table>

      <p>
        Danh sách bên dưới cũng sử dụng ngữ nghĩa native.
      </p>

      <ul>
        <li>Ưu tiên đúng phần tử HTML.</li>
        <li>Tránh role không hợp lệ hoặc trùng lặp.</li>
        <li>Kiểm tra bàn phím và công nghệ hỗ trợ.</li>
      </ul>

      <button
        type="button"
        id="nut-yeu-thich"
        aria-pressed="false"
        hidden
      >
        Yêu thích bài học
      </button>

      <p id="ket-qua" role="status"></p>
    </section>

    <section aria-labelledby="tim-kiem">
      <h2 id="tim-kiem">Tìm nội dung</h2>

      <form action="/tim-kiem" method="get">
        <label for="tu-khoa">Từ khóa</label>

        <input
          id="tu-khoa"
          name="q"
          type="search"
          required
        >

        <button type="submit">Tìm kiếm</button>
      </form>
    </section>
  </main>

  <footer>
    <p>Kết thúc bài minh họa ARIA trong HTML.</p>
  </footer>

  <script>
    const nut = document.querySelector("#nut-yeu-thich");
    const ketQua = document.querySelector("#ket-qua");

    nut.addEventListener("click", () => {
      const dangBat = nut.getAttribute("aria-pressed") === "true";
      const moiBat = !dangBat;

      nut.setAttribute("aria-pressed", String(moiBat));
      ketQua.textContent = moiBat
        ? "Đã đánh dấu yêu thích trong trang hiện tại."
        : "Đã bỏ đánh dấu yêu thích trong trang hiện tại.";
    });

    // Chỉ hiển thị sau khi handler được đăng ký.
    nut.hidden = false;
  </script>
</body>
</html>
```

### 15.1. Vì sao ví dụ không cần `role="main"`?

`<main>` đã có implicit role tương ứng. Cùng nguyên tắc cho `<nav>`, link và button.

Không có lợi ích rõ ràng khi thêm:

```html
<main role="main">...</main>
```

trong một trang mới đã dùng đúng phần tử HTML.

### 15.2. Vì sao có `aria-label` trên các `<nav>`?

Trang có **hai vùng điều hướng**. Cả hai đều có implicit role `navigation`; tên “Điều hướng chính” và “Điều hướng trong bài” giúp người dùng công nghệ hỗ trợ phân biệt.

### 15.3. Vì sao `aria-current="page"` chỉ nằm trên một link?

Link HTML có thể đại diện trang đang được xem. `aria-current="page"` giúp thông báo mục **hiện tại** trong điều hướng; nó **không tự làm link không thể nhấp** hoặc thay đổi URL.

Nếu website đổi trang, server hoặc JavaScript cần đặt trạng thái hiện tại đúng link. Không gắn `aria-current="page"` bừa bãi lên tất cả mục.

### 15.4. Vì sao không có `role="table"`?

`<table>` cùng `<caption>`, `<th scope>` và cấu trúc hàng/cột vốn đã mô tả bảng dữ liệu. Các role bảng tương ứng có thể được suy ra từ HTML.

### 15.5. Vì sao toggle button có `aria-pressed`?

Nút **Yêu thích bài học** vẫn là button. `aria-pressed` chỉ bổ sung trạng thái bật/tắt. Khi JavaScript kích hoạt, ứng dụng đồng bộ thuộc tính với trạng thái cục bộ.

Trình duyệt vẫn cung cấp hành vi bàn phím native của nút. Không cần `role="button"` trên nó.

### 15.6. Nếu JavaScript không chạy?

- Điều hướng bằng `<a href>` vẫn hoạt động theo cơ chế HTML.
- `<details>` vẫn mở/đóng bằng tương tác native.
- Bảng, danh sách và heading vẫn có ý nghĩa.
- Biểu mẫu tìm kiếm GET vẫn có đường submit đến endpoint mà máy chủ cần cung cấp.
- Nút yêu thích cục bộ **không được hiển thị** vì không có handler; người dùng không bị một nút giả đánh lừa rằng tác vụ đã thực hiện.

Đó là một hình thức **progressive enhancement**: nhiệm vụ cơ bản đi bằng HTML trước, chức năng bổ sung mới phụ thuộc JS.

---

## 16. Kiểm thử role bằng DevTools

Mục tiêu là so sánh **DOM**, **accessibility tree** và **hành vi thực tế**.

### 16.1. Kiểm tra thuộc tính và phần tử

```js
const nut = document.querySelector("#nut-yeu-thich");

console.log(nut.tagName);              // "BUTTON"
console.log(nut.getAttribute("role")); // null
console.log(nut.getAttribute("aria-pressed")); // "false" lúc đầu
```

Việc `getAttribute("role")` là `null` **không có nghĩa** nút không có vai trò accessibility. Role của nó được suy từ HTML native.

### 16.2. Tìm phần tử đang focus

```js
console.log(document.activeElement);
```

Dùng `Tab` tới link, nút hoặc input rồi kiểm tra. Focus có thể thay đổi theo thao tác và trình duyệt, nhưng một button native phải có thể vận hành bằng bàn phím theo mô hình tiêu chuẩn.

### 16.3. Quan sát accessibility tree

Trong DevTools của trình duyệt có tính năng Accessibility, chọn phần tử rồi kiểm tra:

- Role được trình bày.
- Accessible name.
- Trạng thái như pressed, expanded, checked hoặc current khi áp dụng.
- Thông tin cảnh báo về role/ARIA không hợp lệ nếu công cụ có.
- Vị trí của phần tử trong cây accessibility.

Không chỉ nhìn HTML source rồi kết luận rằng công nghệ hỗ trợ chắc chắn nhận đúng. Công cụ thực tế có thể xử lý các role mâu thuẫn, tên không hợp lệ hoặc trạng thái native theo quy tắc riêng.

### 16.4. Dò lỗi role không hợp lệ

Kiểm tra ví dụ:

```html
<button type="button" role="heading">
  Mở hướng dẫn
</button>
```

Một công cụ kiểm tra conformance hoặc accessibility có thể cảnh báo việc dùng role không phù hợp trên button.

Đừng “sửa” bằng CSS. Hãy đổi về `<button>` với ngữ nghĩa nút hoặc tổ chức heading và nút thành hai phần tử đúng chức năng.

### 16.5. Thử `role="none"` có focus

Tạo một ví dụ kiểm tra độc lập:

```html
<div role="none" tabindex="0">
  Nội dung có thể focus
</div>
```

Quan sát accessibility tree trong môi trường mục tiêu. Cơ chế xử lý xung đột có thể khiến role presentational bị bỏ qua thay vì loại bỏ hoàn toàn phần tử có thể focus.

Không khuyến nghị dùng đoạn này trong sản phẩm; đây chỉ là **thí nghiệm để hiểu giới hạn của role**.

### 16.6. Thử aria-checked mâu thuẫn

```html
<input type="checkbox" checked aria-checked="false">
```

Quan sát trạng thái thực của checkbox, `.checked` và trạng thái trong accessibility tree. Đừng dựa vào ARIA để chống lại trạng thái native: cách làm đúng là để checkbox quyết định trạng thái chọn.

---

## 17. Ma trận kiểm thử bàn phím và công nghệ hỗ trợ

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| AR-01 | Tab đến button native | Focus rõ, có thể kích hoạt bằng Enter/Space. |
| AR-02 | Tab đến link có href | Focus rõ, Enter điều hướng. |
| AR-03 | So sánh div chỉ có role button với button native | Nhận biết sự thiếu hành vi mặc định của div. |
| AR-04 | Thay `aria-pressed` của toggle | Công nghệ hỗ trợ có thể công bố trạng thái bật/tắt nhất quán. |
| AR-05 | Mở/đóng `<details>` | Hoạt động không cần JavaScript, trạng thái mở/đóng hợp lý. |
| AR-06 | Duyệt hai `<nav>` | Tên các vùng rõ và phân biệt được. |
| AR-07 | Duyệt danh sách thực | Có ngữ nghĩa danh sách và số lượng mục khi môi trường hỗ trợ. |
| AR-08 | Duyệt bảng dữ liệu | Mối liên hệ caption, header và cell có thể hiểu. |
| AR-09 | Kiểm tra role none/presentation | Nội dung văn bản không bị nhầm với `aria-hidden`; nhận biết ngoại lệ focus. |
| AR-10 | Tắt JavaScript | Link, details, form native còn dùng được. |
| AR-11 | Kiểm tra trình đọc màn hình | Tên, role, trạng thái, thứ tự đọc phù hợp với UI. |
| AR-12 | Zoom lớn hoặc tương phản cao | Focus và văn bản rõ, không chỉ dựa vào màu. |

### 17.1. Quy trình cho một điều khiển

Khi kiểm tra một control mới:

1. Tab tới control.
2. Ghi lại nó có focus được không.
3. Xem vai trò được công bố.
4. Xem accessible name có trùng với chức năng không.
5. Thử phím theo vai trò: button với Enter/Space, link với Enter, checkbox với Space.
6. Kiểm tra trạng thái thay đổi có được thông báo đúng không.
7. Thử không có JavaScript nếu nhiệm vụ cơ bản cần hoạt động không JS.
8. Thử công nghệ hỗ trợ trên nền tảng mục tiêu.

### 17.2. Không tin một lớp kiểm thử duy nhất

- **HTML validator** kiểm tra conformance nhưng không chứng minh bàn phím hoạt động.
- **Accessibility checker tự động** phát hiện một số lỗi ARIA, nhưng không thể tự xác minh mọi hành vi nghiệp vụ.
- **DevTools accessibility tree** cho biết cách trình duyệt trình bày vai trò, nhưng chưa thay thế trải nghiệm trình đọc màn hình.
- **Kiểm thử thủ công** phát hiện vấn đề thực tế về thứ tự focus, tên gọi và cách hoàn thành tác vụ.

Cần kết hợp những nguồn kiểm tra đó khi sản phẩm hướng tới khả năng tiếp cận thật.

---

## 18. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách xử lý |
| --- | --- | --- |
| `<button role="button">` ở mọi nơi | Role trùng ngữ nghĩa native. | Dùng `<button>` đơn thuần. |
| `<main role="main">` không có lý do | Thừa role, tăng độ phức tạp. | Dùng `<main>`. |
| `<div role="button">` không tabindex | Không Tab tới được theo mặc định. | Dùng `<button>`; nếu bắt buộc custom, xử lý focus. |
| `<div role="button" tabindex="0">` không hỗ trợ Space/Enter | Công bố là button nhưng không vận hành như button. | Dùng button native hoặc triển khai bàn phím đầy đủ. |
| Link điều hướng có `role="button"` | Vai trò không khớp hành vi điều hướng, kỳ vọng phím khác nhau. | Dùng `<a href>` đúng mục đích. |
| Button có `role="heading"` | Role xung đột với chức năng native. | Tách heading và button. |
| Dùng `role="menu"` cho mọi nav | Hứa một widget menu phức tạp nhưng không có keyboard model. | Dùng `<nav>` với link; chỉ dùng menu khi có mô hình thật. |
| Dùng `role="toolbar"` chỉ để căn ngang | Chưa có hành vi focus/mũi tên theo toolbar. | Dùng nhóm nút thường hoặc xây toolbar đúng mẫu. |
| Gắn `role="presentation"` trên bảng dữ liệu | Mất ngữ nghĩa hàng/cột. | Giữ `<table>`, `<th>`, `<caption>`. |
| Gắn `role="none"` trên danh sách thật | Có thể mất thông tin danh sách. | Để `<ul>`/`<ol>` có role native. |
| Coi `role="none"` là ẩn nội dung | Văn bản vẫn có thể đọc. | Hiểu khác biệt với `aria-hidden`. |
| Gắn `aria-hidden="true"` trên button focusable | Button khó nhận biết với công nghệ hỗ trợ. | Không ẩn phần tử cần tương tác. |
| Dùng `aria-label` trên mọi `<span>` | Không phải mọi vai trò cho phép tên tùy ý. | Chỉ đặt tên khi được phép và thực sự cần. |
| Dùng `aria-labelledby="#id"` | Sai cú pháp tham chiếu ID. | Viết ID không có dấu `#`. |
| Checkbox checked nhưng `aria-checked="false"` | Trạng thái native và ARIA mâu thuẫn. | Để trạng thái checked native là nguồn sự thật. |
| `aria-expanded` nhưng không ẩn/hiện nội dung | Mô tả không khớp giao diện thực. | Đồng bộ ARIA với `hidden`/hành vi thật. |
| `aria-disabled="true"` nhưng vẫn click bình thường | Mô tả disabled mà chức năng vẫn chạy. | Dùng `disabled` native hoặc xử lý vô hiệu hóa thật. |
| `aria-required="true"` thay `required` | Không tự chạy constraint validation native. | Dùng `required` trên input hỗ trợ. |
| Dùng role để sửa HTML lồng sai | Content model vẫn sai. | Sửa markup. |
| Chỉ xem CSS mà không xem accessibility | Bỏ sót role/tên/trạng thái không đúng. | Kiểm tra cây accessibility và bàn phím. |
| Để một nút JS-only không hoạt động khi JS lỗi | Trải nghiệm bị bế tắc. | Có hành vi HTML gốc hoặc ẩn tính năng nâng cao cho đến khi được gắn handler. |

---

## 19. Bài thực hành

Hãy tự trả lời trước khi đọc đáp án. Các URL và dữ liệu là ví dụ giả định, không cần dịch vụ thật để hiểu ngữ nghĩa HTML.

### Bài 1 — Chọn HTML hay role

Chọn cách viết tốt hơn và giải thích:

```html
<div role="button">Gửi đăng ký</div>
```

hoặc:

```html
<button type="submit">Gửi đăng ký</button>
```

Yêu cầu nút có thể focus, dùng Enter/Space theo button và thực sự gửi form nếu hợp lệ.

### Bài 2 — Xác định implicit role

Cho:

```html
<nav aria-label="Điều hướng bài học">
  <a href="/html">HTML</a>
  <a href="/css">CSS</a>
</nav>

<main>
  <h1>Kiến thức nền tảng</h1>
  <button type="button">Xem giải thích</button>
</main>
```

Hãy xác định role của nav, link, main, heading và button mà **không thêm bất kỳ role mới nào**.

### Bài 3 — Sửa role sai

Đoạn sau có ít nhất bốn vấn đề:

```html
<button role="heading" aria-level="2">Mở chi tiết</button>

<ul role="presentation">
  <li>HTML</li>
  <li>CSS</li>
</ul>

<a href="/hoc" role="button">Học ngay</a>
```

Hãy sửa để giữ chức năng và ngữ nghĩa đúng.

### Bài 4 — `role="none"` có ẩn nội dung không?

Xét:

```html
<ul role="none">
  <li>A</li>
  <li>B</li>
</ul>
```

Trả lời:

1. Văn bản A và B có chắc bị ẩn khỏi công nghệ hỗ trợ không?
2. Ngữ nghĩa danh sách có thể thay đổi như thế nào?
3. Nếu đây là danh sách dữ liệu thật, nên dùng role nào?
4. Nếu phần tử có `tabindex="0"` cùng `role="none"`, điều gì cần kiểm tra?

### Bài 5 — Trạng thái native và ARIA

Cho:

```html
<input type="checkbox" id="nhan-tin" checked aria-checked="false">
<label for="nhan-tin">Nhận tin</label>
```

Hãy giải thích mâu thuẫn và đưa ra phiên bản tốt hơn. Nếu người dùng bỏ chọn, script nên cập nhật `.checked` hay `aria-checked`?

### Bài 6 — Tạo một accordion đơn giản

Một trang muốn người dùng mở/đóng “Câu hỏi thường gặp”, không cần tải dữ liệu từ máy chủ và không muốn phụ thuộc JS.

Hãy viết HTML đúng ngữ nghĩa. Giải thích vì sao không cần tạo `div role="button" aria-expanded="false"` rồi tự viết logic.

### Bài 7 — Toggle button và aria-pressed

Viết một nút native có tên **“Yêu thích”**, ban đầu `aria-pressed="false"`. Viết JavaScript để khi click, thuộc tính chuyển qua lại giữa `true`/`false`. Giải thích:

1. Vì sao không cần `role="button"`?
2. Vì sao `aria-pressed` không tự lưu dữ liệu lên máy chủ?
3. Nếu JS không chạy, bạn cần thiết kế trải nghiệm thế nào để không lừa người dùng?

### Bài 8 — Landmarks và tên vùng

Trang có hai khu vực điều hướng: điều hướng chính và điều hướng trong bài. Hãy viết hai `<nav>` với tên truy cập phân biệt, trong đó mỗi vùng có link thật.

### Bài 9 — Bảng dữ liệu và role

Cho yêu cầu hiển thị danh sách hai bài học với cột “Tên bài” và “Tiến độ”. Hãy viết bảng HTML tối thiểu có caption, th và scope. Giải thích vì sao không dùng `role="presentation"` hoặc chuyển sang `role="grid"` chỉ vì muốn bảng trông hiện đại.

### Bài 10 — Kế hoạch kiểm thử

Lập một checklist ít nhất sáu phép thử để phát hiện lỗi khi một nhóm phát triển thay `<button>` bằng `<div role="button">` và gắn `role="menu"` vào thanh điều hướng.

Phải bao gồm: Tab, Enter, Space, accessible name, role thực tế, trình đọc màn hình và tình huống JS không chạy.

---

## 20. Đáp án tự đối chiếu

### Đáp án bài 1

Dùng:

```html
<button type="submit">Gửi đăng ký</button>
```

Nút HTML có hành vi focus/kích hoạt native và tham gia cơ chế submit của form. `div role="button"` không tự cung cấp các khả năng đó, cũng không tự tạo dữ liệu form hoặc kiểm tra hợp lệ.

### Đáp án bài 2

- `<nav>`: implicit role `navigation`.
- `<a href>`: `link`.
- `<main>`: `main`.
- `<h1>`: `heading`, cấp 1.
- `<button>`: `button`.

`aria-label` trên nav cung cấp **tên vùng**, không thay đổi vai trò của nó.

### Đáp án bài 3

Một bản sửa:

```html
<h2>Mục thao tác</h2>
<button type="button">Mở chi tiết</button>

<ul>
  <li>HTML</li>
  <li>CSS</li>
</ul>

<a href="/hoc">Học ngay</a>
```

- Không đặt role heading lên button.
- Không xóa ngữ nghĩa của danh sách thật.
- Link vẫn là link nếu mục đích là điều hướng.
- Khi cần một hành động nội bộ, dùng button thay vì đổi vai trò của link.

### Đáp án bài 4

1. **Không.** `none`/`presentation` có mục đích bỏ ngữ nghĩa vai trò, không phải giấu toàn bộ văn bản.
2. Ngữ nghĩa list/listitem có thể bị bỏ theo quy tắc presentational.
3. Để `<ul>` và `<li>` bình thường, không cần role explicit.
4. Phần tử focusable có thể khiến role `none` bị bỏ qua do **presentational role conflict resolution**. Cần quan sát accessibility tree và sửa cấu trúc thay vì dựa vào cách xung đột.

### Đáp án bài 5

Thuộc tính HTML `checked` cho biết checkbox đang được chọn; `aria-checked="false"` mâu thuẫn với trạng thái native. Sửa:

```html
<input type="checkbox" id="nhan-tin" checked>
<label for="nhan-tin">Nhận tin</label>
```

Khi người dùng bỏ chọn, `.checked` trở thành `false`. Nếu script cần thay đổi, nên đặt `.checked = false`, không tự tạo một bản mô tả ARIA trái ngược.

### Đáp án bài 6

```html
<details>
  <summary>Câu hỏi thường gặp</summary>
  <p>
    HTML ngữ nghĩa giúp trình duyệt hỗ trợ
    nhiều tương tác mà không cần JavaScript.
  </p>
</details>
```

`<details>/<summary>` có cơ chế mở/đóng native; không cần tạo thêm một `div role="button"` và tự xây chức năng bàn phím.

### Đáp án bài 7

```html
<button
  id="yeu-thich"
  type="button"
  aria-pressed="false"
>
  Yêu thích
</button>
```

```js
const nut = document.querySelector("#yeu-thich");

nut.addEventListener("click", () => {
  const dangBat = nut.getAttribute("aria-pressed") === "true";

  nut.setAttribute("aria-pressed", String(!dangBat));
});
```

1. Button native đã có role button.
2. `aria-pressed` chỉ công bố trạng thái UI; nghiệp vụ lưu dữ liệu là chuyện khác.
3. Nếu không JS, cần một luồng HTML gốc hợp lệ (ví dụ form gửi về máy chủ) hoặc chỉ hiển thị nút khi JS đã có handler; không để nút trông hoạt động nhưng không thực hiện gì.

### Đáp án bài 8

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<nav aria-label="Điều hướng trong bài">
  <a href="#phan-1">Phần 1</a>
  <a href="#phan-2">Phần 2</a>
</nav>
```

Các nav đã có role navigation; tên ARIA giúp người dùng phân biệt.

### Đáp án bài 9

```html
<table>
  <caption>Tiến độ học HTML</caption>
  <thead>
    <tr>
      <th scope="col">Tên bài</th>
      <th scope="col">Tiến độ</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>Hoàn thành</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>Đang học</td>
    </tr>
  </tbody>
</table>
```

Dùng `role="presentation"` có thể bỏ ngữ nghĩa bảng dữ liệu. `role="grid"` lại ngụ ý một widget tương tác khác với bảng đọc thuần túy, có yêu cầu bàn phím/phân cấp role phức tạp hơn.

### Đáp án bài 10

Một checklist tham khảo:

1. Dùng **Tab** tới nút giả: có focus được không?
2. Dùng **Enter**: hành động có thực hiện đúng không?
3. Dùng **Space**: có thực hiện hành động thay vì cuộn trang không?
4. Kiểm tra **accessible name**: có tên đúng với tác vụ không?
5. Trong accessibility tree, role được công bố có khớp **hành vi thực tế** không?
6. Với vùng `role="menu"`, kiểm tra các role con và phím mũi tên theo mẫu menu; nếu chỉ là nav web bình thường, đổi về `<nav>` và link.
7. Dùng trình đọc màn hình để xác minh cách công bố trạng thái và điều hướng.
8. Tắt JavaScript: có còn đường thực hiện tác vụ cơ bản bằng link/form/button native không?
9. Kiểm tra focus indicator và zoom/tương phản cao.
10. Chạy kiểm tra conformance để phát hiện role không được phép theo bảng ARIA in HTML.

---

## 21. Checklist trước khi phát hành

1. **Đã chọn phần tử HTML native đúng chức năng chưa?** Link để điều hướng, button để hành động, input để nhập liệu.
2. **Có role implicit sẵn không?** Không tự thêm `role="button"`, `role="main"` khi không cần.
3. **Role explicit có được phép trên phần tử này không?** Tra bảng ARIA in HTML, không đoán.
4. **Role có mâu thuẫn ngữ nghĩa native không?** Không gắn heading lên button hoặc biến bảng dữ liệu thành presentation.
5. **Đã cung cấp đủ hành vi bàn phím mà role ngụ ý chưa?** Đặc biệt với menu, toolbar, tab, grid, widget tự tạo.
6. **Có accessible name thật không?** Ưu tiên văn bản nhìn thấy và `<label>`; dùng `aria-label`/`aria-labelledby` khi thích hợp.
7. **Các trạng thái ARIA có đồng bộ với giao diện thật không?** `aria-pressed`, `aria-expanded`, `aria-selected`, `aria-invalid` đúng vai trò.
8. **Có thuộc tính native tương đương không?** Dùng `required`, `disabled`, `checked` thay vì tạo bản ARIA trái ngược.
9. **Đã phân biệt `none`/`presentation` với `aria-hidden` chưa?** Không dùng role presentational để “ẩn tất cả”.
10. **Có bỏ ngữ nghĩa cần thiết của danh sách/bảng không?** Giữ list, listitem, table, header khi chúng mang thông tin.
11. **Có lồng phần tử tương tác sai HTML không?** Role không sửa content model.
12. **Đã kiểm tra Tab, Shift+Tab, Enter và Space chưa?** Không chỉ kiểm thử chuột.
13. **Đã kiểm tra accessibility tree và công nghệ hỗ trợ mục tiêu chưa?** Một trình kiểm tra tự động không thay người dùng thực tế.
14. **Nếu JavaScript không chạy, tác vụ cơ bản có còn không?** Dùng link, details, form native, hoặc chỉ hiển thị tính năng nâng cao khi sẵn sàng.
15. **Thông tin nhãn/lỗi có thể đọc khi CSS tải lỗi không?** Không truyền đạt ý nghĩa chỉ bằng màu hoặc icon.
16. **Máy chủ có xác minh dữ liệu không?** Role và ARIA không liên quan đến bảo mật hay tính hợp lệ của request.

## 22. Tài liệu tham khảo

- [W3C – ARIA in HTML](https://www.w3.org/TR/html-aria/): quy tắc dùng `role` và thuộc tính `aria-*` trên từng phần tử HTML, bao gồm bảng vai trò được phép.
- [W3C – WAI-ARIA 1.2](https://www.w3.org/TR/wai-aria-1.2/): mô hình role, states, properties, quan hệ cấu trúc và presentational role conflict resolution.
- [W3C WAI – ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/): mẫu widget, tương tác bàn phím và nguyên tắc “No ARIA is better than Bad ARIA”.
- [W3C WAI – Hiding Semantics with `presentation`](https://www.w3.org/WAI/ARIA/apg/practices/hiding-semantics/): vai trò `none`/`presentation` và những điều kiện role bị bỏ qua.
- [MDN – ARIA roles](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles): tham khảo các role phổ biến và yêu cầu tương ứng.
- [MDN – HTML element reference](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements): tra phần tử HTML native để tránh sử dụng ARIA thay thế không cần thiết.

**Ghi nhớ cốt lõi:** **`role` mô tả ngữ nghĩa, không tạo chức năng.** ARIA có thể bổ sung ý nghĩa cho HTML trong những giới hạn được đặc tả cho phép, nhưng **không tự cung cấp focus, bàn phím, xử lý biểu mẫu hay tính hợp lệ của cấu trúc HTML**. Hãy chọn HTML native trước, chỉ thêm ARIA đúng mục đích, và kiểm thử đồng thời **ngữ nghĩa được công bố** với **hành vi mà người dùng thật sự trải nghiệm**, kể cả khi JavaScript hoặc tài nguyên khác không sẵn sàng.
