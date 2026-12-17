# HTML ngữ nghĩa như nền tảng của cây khả năng tiếp cận

Một trang web có thể **trông giống hệt nhau** đối với người nhìn màn hình nhưng lại tạo trải nghiệm rất khác cho người dùng bàn phím và trình đọc màn hình. Ví dụ, hai đoạn HTML sau đều có thể được CSS biến thành một nút màu xanh:

```html
<!-- Trông như nút nếu được CSS tạo kiểu, nhưng không phải nút HTML -->
<div class="nut">Gửi đăng ký</div>

<!-- Là nút có ngữ nghĩa và hành vi gốc -->
<button type="submit">Gửi đăng ký</button>
```

Điểm khác biệt không chỉ là hình thức. `<button>` có vai trò tương tác, tên có thể được tính từ nội dung, khả năng nhận tiêu điểm, cơ chế kích hoạt bằng bàn phím và hành vi gửi biểu mẫu. `<div>` chủ yếu là vùng chứa trung tính: thêm màu nền, đường viền hoặc `cursor: pointer` không tự mang lại những đặc tính ấy.

**HTML ngữ nghĩa (*semantic HTML*) là nền tảng quan trọng của cây khả năng tiếp cận (*accessibility tree*)** — cách trình duyệt diễn giải nội dung và các điều khiển thành những đối tượng mà công nghệ hỗ trợ có thể sử dụng.

Hãy hình dung chuỗi xử lý:

```text
Mã HTML
   |
   v
Trình duyệt phân tích và tạo DOM
   | \
   |  \-- CSS, trạng thái hiển thị và JavaScript cũng ảnh hưởng
   v
Ngữ nghĩa HTML + thông tin ARIA hợp lệ
   |
   v
Biểu diễn trợ năng của trình duyệt
(role, name, description, state, value, relationships...)
   |
   v
API trợ năng của hệ điều hành / nền tảng
   |
   v
Công nghệ hỗ trợ (trình đọc màn hình, điều khiển giọng nói...)
   |
   v
Người dùng tìm, hiểu và thao tác với nội dung
```

Sơ đồ mang tính khái quát: **cây khả năng tiếp cận không phải bản sao một-một của DOM**, và cách một trình duyệt xuất thông tin tới hệ điều hành có thể khác với trình duyệt khác. Một số nút DOM không xuất hiện như các nút riêng trong cây trợ năng; một điều khiển gốc cũng có thể được trình duyệt biểu diễn bằng cấu trúc trợ năng phức tạp hơn một nút DOM.

Bài thuộc chương **Khả năng tiếp cận** của mô-đun **WEB_HTML**. Mục đích là viết HTML đúng ngữ nghĩa và dễ tiếp cận cho cấu trúc trang, liên kết, biểu mẫu, bảng và đa phương tiện; đồng thời hiểu cách trình duyệt tạo DOM, trình bày nội dung và cung cấp thông tin ngay cả khi CSS, JavaScript hoặc mạng tải chậm hay gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTML nguồn**, **DOM**, **cây hiển thị/định dạng** và **cây khả năng tiếp cận** ở mức khái niệm.
2. Giải thích các thông tin quan trọng như **role**, **accessible name**, **description**, **state**, **value** và **relationships**.
3. Dự đoán vai trò trợ năng điển hình của `main`, `nav`, `article`, `aside`, `h1–h6`, `a href`, `button` và các điều khiển biểu mẫu.
4. Thiết kế cấu trúc heading và landmark cho phép người dùng tìm nhanh vùng nội dung.
5. Viết liên kết, nút và biểu mẫu có ngữ nghĩa, nhãn và hành vi bàn phím đúng.
6. Đánh dấu bảng dữ liệu bằng `caption`, `th` và `scope`; cung cấp `alt` phù hợp cho ảnh.
7. Hiểu những trường hợp nội dung bị loại khỏi cây trợ năng do `hidden`, `display: none`, `aria-hidden` hoặc `inert`, cũng như ngoại lệ trong tính tên/mô tả.
8. Phân biệt **đổi ngữ nghĩa bằng ARIA** với **triển khai hành vi thật**; biết ưu tiên phần tử HTML có sẵn.
9. Kiểm tra các đối tượng trợ năng qua DevTools và kiểm thử thủ công bằng bàn phím, công nghệ hỗ trợ.
10. Xây dựng một trang tài liệu mẫu dùng được khi không có JavaScript, đồng thời sửa các lỗi ngữ nghĩa điển hình.

## 2. HTML “ngữ nghĩa” nghĩa là gì?

*Ngữ nghĩa* là ý nghĩa mà phần tử mang trong mô hình tài liệu, không phải kiểu dáng CSS của nó.

```html
<h1>Hướng dẫn học HTML</h1>
<p>Đây là nội dung giới thiệu.</p>

<nav aria-label="Điều hướng chính">
  <a href="/bai-hoc">Bài học</a>
  <a href="/bai-tap">Bài tập</a>
</nav>
```

Các phần tử trên cho biết:

- `h1`: tiêu đề cấp 1, không chỉ chữ to.
- `p`: một đoạn văn, không chỉ một hộp chứa text.
- `nav`: một vùng điều hướng.
- `a href`: một liên kết có đích để truy cập.
- `aria-label` trên `nav`: tên cho vùng điều hướng, hữu ích khi trang có nhiều vùng `nav`.

So sánh một cấu trúc chỉ dùng container trung tính:

```html
<div class="tieu-de-lon">Hướng dẫn học HTML</div>
<div>Đây là nội dung giới thiệu.</div>

<div class="dieu-huong">
  <span onclick="openLessons()">Bài học</span>
  <span onclick="openExercises()">Bài tập</span>
</div>
```

CSS có thể khiến hai phiên bản trông giống nhau, nhưng phiên bản thứ hai **không tự** cung cấp vai trò heading, landmark navigation hoặc link. Các `span` còn phụ thuộc JavaScript được định nghĩa nơi khác, không có `href` để người dùng mở trong tab mới hay truy cập khi script lỗi.

**Nguyên tắc:** chọn phần tử dựa trên *công việc nội dung đang làm*, sau đó mới dùng CSS để thay đổi giao diện.

### Ngữ nghĩa giúp nhiều nhóm người dùng

HTML đúng không chỉ giúp người dùng trình đọc màn hình:

- Người dùng **chỉ dùng bàn phím** có thể Tab đến nút và liên kết thật.
- Người dùng **điều khiển bằng giọng nói** có thể gọi tên điều khiển khi tên dễ tiếp cận phù hợp với nhãn nhìn thấy.
- Người dùng **phóng to hoặc dùng chế độ đọc** được hưởng lợi từ cấu trúc tài liệu rõ ràng.
- Trình duyệt, bộ máy tìm kiếm và công cụ kiểm thử tự động có thêm cấu trúc để phân tích.
- Trang bền vững hơn nếu CSS hoặc JS không hoạt động: liên kết vẫn là liên kết, form vẫn có thể gửi tới endpoint phù hợp.

Điều này không có nghĩa HTML ngữ nghĩa **tự bảo đảm** mọi tiêu chí WCAG. Độ tương phản, thứ tự focus, tương tác động, nội dung thay thế và kiểm thử thực tế vẫn quan trọng.

## 3. Từ mã HTML tới DOM, rồi tới cây khả năng tiếp cận

Một ví dụ ngắn:

```html
<main>
  <h1>Danh sách bài học</h1>
  <button type="button">Mở hướng dẫn</button>
</main>
```

**HTML nguồn** là chuỗi ký tự nhận từ tệp hoặc phản hồi server. Trình duyệt phân tích nó, xử lý quy tắc cú pháp và dựng **DOM** gồm các nút phần tử, văn bản và quan hệ cha–con.

Cây DOM có thể khái quát:

```text
main
├── h1
│   └── "Danh sách bài học"
└── button [type=button]
    └── "Mở hướng dẫn"
```

Từ DOM, thông tin ngữ nghĩa HTML, trạng thái phần tử, thuộc tính ARIA hợp lệ và các yếu tố hiển thị, trình duyệt tạo dữ liệu trợ năng tương ứng. Một biểu diễn ý niệm:

```text
main landmark
├── heading, level 1, name "Danh sách bài học"
└── button, name "Mở hướng dẫn"
```

Dữ liệu trợ năng cho phép công nghệ hỗ trợ thông báo: “vùng nội dung chính”, “tiêu đề cấp một, Danh sách bài học”, “nút Mở hướng dẫn”. **Đây là minh họa các thuộc tính**, không phải bản chụp cây chuẩn phải giống từng nút trên mọi hệ điều hành.

### Cây DOM và cây trợ năng không giống nhau

- Các `span` hoặc `div` thuần trình bày có thể không tạo đối tượng riêng có ý nghĩa.
- Các nút văn bản có thể được gộp thành tên của link, button hoặc heading.
- `input` có thể trở thành điều khiển với role, trạng thái và value dù trong DOM chỉ là một phần tử.
- Nội dung bị ẩn bằng cách thích hợp thường không có đối tượng độc lập trong cây trợ năng.
- Các phần tử biểu mẫu gốc có thể được trình duyệt mô hình hóa thành nhiều đối tượng nền tảng.
- DOM vẫn có thể chứa những phần tử mà người dùng trợ năng không duyệt tới.

**Không nên dùng số lượng nút trong Accessibility panel để kiểm tra “DOM đã được tạo đúng chưa”.** Hai công cụ đó phản ánh hai cách nhìn khác nhau của cùng trang.

## 4. Một đối tượng trợ năng thường mang thông tin gì?

Các nền tảng khác nhau có tên thuộc tính và cơ chế ánh xạ khác nhau, nhưng nên nhớ sáu nhóm thông tin.

| Nhóm | Câu hỏi mà công nghệ hỗ trợ cần trả lời | Ví dụ |
| --- | --- | --- |
| **Role** — vai trò | Đây là gì? | Heading, button, link, checkbox, table, navigation |
| **Name** — tên dễ tiếp cận | Nó được gọi là gì? | “Tìm bài học”, “Email”, “Gửi đăng ký” |
| **Description** — mô tả | Có hướng dẫn/bổ sung gì? | “Dùng email để nhận xác nhận” |
| **State** — trạng thái | Nó đang ở trạng thái nào? | Checked, expanded, disabled, required, invalid |
| **Value** — giá trị | Nội dung hiện tại là gì? | Văn bản email đang nhập, giá trị slider |
| **Relationships** — quan hệ | Nó thuộc nhóm nào, do gì gắn nhãn? | Label–input, caption–table, heading–region, form grouping |

Ví dụ:

```html
<label for="nhan-thong-bao">
  Nhận thông báo cập nhật bài học
</label>
<input
  id="nhan-thong-bao"
  name="notify"
  type="checkbox"
  value="yes"
  checked>
```

Một công cụ kiểm tra trợ năng thường có thể cho thấy:

```text
Role: checkbox
Name: Nhận thông báo cập nhật bài học
State: checked = true
```

Tên đến từ `label` liên kết với `input`; role đến từ `type="checkbox"`; trạng thái checked đến từ thuộc tính và trạng thái hiện tại của input.

Không cần tự thêm `role="checkbox"`, `aria-checked="true"` nếu đang dùng một checkbox HTML đúng. Những thông tin tương ứng **đã có từ phần tử và thuộc tính gốc**.

## 5. Vai trò ngầm định: một số ánh xạ HTML thường gặp

*Implicit role* là vai trò mà một phần tử HTML có thể cung cấp nhờ chính ý nghĩa của nó, **không cần tác giả ghi `role` tường minh**.

| HTML | Role được biểu diễn điển hình | Điều kiện hoặc lưu ý |
| --- | --- | --- |
| `<main>` | `main` | Vùng nội dung chính của trang |
| `<nav>` | `navigation` | Vùng điều hướng |
| `<aside>` | `complementary` | Nội dung bổ trợ |
| `<article>` | `article` | Nội dung tương đối độc lập |
| `<header>` | `banner` trong ngữ cảnh cấp trang | `header` lồng trong article/section không mặc nhiên là banner toàn trang |
| `<footer>` | `contentinfo` trong ngữ cảnh cấp trang | Footer lồng trong article/section không mặc nhiên là contentinfo toàn trang |
| `<section>` | `region` **khi có accessible name** | `section` không có tên thường không trở thành region landmark |
| `<form>` | `form` **khi có accessible name** | Một form không tên không mặc nhiên được duyệt như landmark form |
| `<h1>` – `<h6>` | `heading` | Kèm level 1–6 |
| `<a href="...">` | `link` | `<a>` không có `href` không phải link tương đương |
| `<button>` | `button` | Kèm khả năng kích hoạt gốc |
| `<input type="checkbox">` | `checkbox` | Trạng thái checked và disabled được phản ánh phù hợp |
| `<input type="radio">` | `radio` | Nhóm radio nhờ `name` và cấu trúc liên quan |
| `<input type="text">` | `textbox` | Tên đến từ label/thuộc tính phù hợp |
| `<img alt="...">` | `img` | Tên ảnh thường đến từ `alt`; ảnh trang trí `alt=""` có thể bị lược bỏ |
| `<table>` | `table` | Với bảng dữ liệu phù hợp |
| `<th>` | `columnheader` hoặc `rowheader` | Tùy cấu trúc bảng và `scope` |
| `<ol>`, `<ul>` | `list` | Các `li` có ngữ nghĩa mục danh sách |

Bảng nêu các ánh xạ **thường gặp**, không phải hợp đồng rằng mọi trình duyệt/trình đọc màn hình đều hiển thị cùng tên tiếng Việt hoặc cùng cấu trúc node. Tham khảo **HTML Accessibility API Mappings (HTML-AAM)** và **ARIA in HTML** để biết điều kiện chính xác theo từng phần tử.

### Vì sao `div` và `span` vẫn có ích?

`div` và `span` dùng để nhóm/đánh dấu các phần tử **khi không có ngữ nghĩa cụ thể phù hợp**. Chúng không phải “thẻ xấu”. Lỗi là dùng chúng **thay cho những thành phần có ý nghĩa rõ ràng** rồi chỉ bù bằng CSS hoặc JavaScript.

```html
<div class="the-bai-hoc">
  <h2>Bài 1: Cấu trúc trang</h2>
  <p>Đọc phần giới thiệu, sau đó làm bài tập.</p>
</div>
```

Nếu khối thật sự là một đơn vị nội dung độc lập, có thể cân nhắc `article`. Nếu nó chỉ là container để áp dụng bố cục, `div` có thể hoàn toàn đúng.

## 6. Landmark: giúp người dùng định vị nhanh trong trang

*Landmark* là những vùng có vai trò điều hướng cấu trúc như `banner`, `navigation`, `main`, `complementary` và `contentinfo`. Người dùng trình đọc màn hình thường có các cách duyệt nhanh giữa những vùng này.

Một trang đơn giản:

```html
<header>
  <p>Thư viện học HTML</p>
</header>

<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-hoc">Bài học</a></li>
    <li><a href="/bai-tap">Bài tập</a></li>
  </ul>
</nav>

<main id="noi-dung">
  <h1>Khả năng tiếp cận trong HTML</h1>
  <p>Đây là nội dung chính của trang.</p>
</main>

<aside aria-labelledby="tai-lieu-them">
  <h2 id="tai-lieu-them">Đọc thêm</h2>
  <p>Giới thiệu các tài liệu hỗ trợ.</p>
</aside>

<footer>
  <p>Thư viện học HTML.</p>
</footer>
```

Trình duyệt có thể xuất:

```text
banner
navigation (name: Điều hướng chính)
main
complementary
contentinfo
```

### Dùng landmark vừa đủ

- Thường chỉ cần **một vùng `main` chính** cho nội dung hiện tại.
- `nav` dùng cho **cụm liên kết điều hướng quan trọng**, không phải mọi nhóm link ngẫu nhiên.
- Khi có nhiều `nav`, dùng tên phân biệt như “Điều hướng chính” và “Trong bài học”.
- `aside` dành cho nội dung **bổ trợ có liên quan**; không dùng chỉ để canh cột bên phải.
- `section` nên có tên rõ ràng, thường nối tới heading bằng `aria-labelledby` khi muốn tạo region có thể tìm trong danh sách landmark.
- `header`/`footer` lồng trong `article` hoặc `section` có ý nghĩa cấu trúc cục bộ; không tự trở thành banner/contentinfo của trang.

### Tên hai vùng điều hướng

```html
<nav aria-label="Điều hướng chính">
  <a href="/bai-hoc">Các bài học</a>
</nav>

<nav aria-label="Trong bài học">
  <a href="#khai-niem">Khái niệm</a>
  <a href="#thuc-hanh">Thực hành</a>
</nav>
```

Không cần viết lại role như `role="navigation"` trên mỗi `nav`. Thuộc tính `aria-label` bổ sung **tên để phân biệt các landmark cùng loại**, không thay vai trò ngầm định của thẻ.

## 7. Heading tạo bản đồ nội dung, không phải chỉ tạo chữ lớn

`h1` đến `h6` cung cấp cấu trúc tiêu đề phân cấp cho người đọc và công nghệ hỗ trợ.

```html
<main>
  <h1>Hướng dẫn học HTML</h1>

  <section>
    <h2>Bắt đầu</h2>
    <p>Học cách tạo cấu trúc tài liệu.</p>

    <h3>Chuẩn bị môi trường</h3>
    <p>Một trình soạn thảo và trình duyệt là đủ.</p>
  </section>

  <section>
    <h2>Thực hành</h2>
    <p>Viết một trang bài học nhỏ.</p>
  </section>
</main>
```

Một người dùng trình đọc màn hình có thể duyệt lần lượt “heading level 1”, “heading level 2”, “heading level 3”… để nắm cấu trúc mà không phải nghe mọi đoạn văn.

### Sai lầm: chọn heading theo kích thước mong muốn

```html
<!-- Sai ý định: dùng h4 vì CSS mặc định trông nhỏ hơn -->
<h4>Nội dung chính của trang</h4>
```

Nếu đó là tiêu đề trang, `h1` mới thường hợp lý:

```html
<h1>Nội dung chính của trang</h1>
```

```css
h1 {
  font-size: 1.5rem;
}
```

CSS thay kích thước, nhưng **không thay mức heading trong cây trợ năng**.

### Lưu ý về thứ bậc

Nên tổ chức heading theo **cấp nội dung có ý nghĩa** và tránh nhảy cấp tùy tiện (ví dụ từ `h2` sang `h5` chỉ vì muốn chữ nhỏ). HTML không tự sửa thứ bậc dựa trên việc lồng `section`: hãy chọn mức heading rõ ràng trong nguồn.

Không phải cứ mỗi `section` nhất thiết phải là landmark; **heading giúp người dùng hiểu cấu trúc**, còn việc `section` có xuất thành region landmark hay không phụ thuộc accessible name và quy tắc ánh xạ.

## 8. `<a href>` là liên kết; `<button>` là hành động

Một sự nhầm lẫn phổ biến là dùng liên kết cho mọi điều có thể nhấp:

```html
<!-- Nên dùng để chuyển tới tài nguyên -->
<a href="/bai-hoc/html">Đọc bài HTML</a>

<!-- Nên dùng cho một hành động giao diện hoặc form -->
<button type="button">Hiện hướng dẫn</button>
```

Sự khác nhau:

| Mục đích | Phần tử phù hợp | Hành vi gốc quan trọng |
| --- | --- | --- |
| Đi tới trang/tài liệu/đích khác | `<a href>` | Điều hướng, sao chép URL, mở tab mới |
| Kích hoạt thao tác tại chỗ | `<button type="button">` | Nhận focus, kích hoạt bằng bàn phím |
| Gửi biểu mẫu | `<button type="submit">` | Kiểm tra ràng buộc và nộp form |
| Đặt lại biểu mẫu khi thực sự cần | `<button type="reset">` | Reset giá trị của form |
| Liên kết đến phần nội dung trong trang | `<a href="#id">` | Điều hướng bằng fragment |

### `a` không có `href` không còn là một liên kết thực

```html
<!-- Không có đích điều hướng -->
<a class="nut-xem">Xem bài học</a>
```

Nếu đây là link, thêm `href`:

```html
<a class="nut-xem" href="/bai-hoc/html">Xem bài học</a>
```

### Không tạo nút giả bằng `div` + `role` rồi bỏ qua bàn phím

```html
<!-- Chưa đủ: thêm role không tự tạo hành vi native -->
<div role="button" onclick="openGuide()">
  Mở hướng dẫn
</div>
```

`role="button"` chỉ bổ sung vai trò trong mô hình trợ năng. Nó **không** tự làm phần tử thành nút HTML, không tự bổ sung mọi hành vi focus, Enter, Space, disabled và kiểu tương tác của `button`.

Nếu có thể, dùng nút gốc:

```html
<button type="button" id="open-guide">
  Mở hướng dẫn
</button>
```

Khi JavaScript lỗi, một nút hành động script có thể chưa hoạt động; với tác vụ thiết yếu nên cung cấp một đường HTML như link hoặc `details` thay thế nếu phù hợp.

## 9. Biểu mẫu: `label` tạo tên cho điều khiển

Một trường văn bản không có nhãn có thể xuất hiện trong cây trợ năng với tên rỗng hoặc tên không phản ánh mục đích.

```html
<!-- Chưa đủ: chỉ có placeholder -->
<input type="email"
       name="email"
       placeholder="Nhập email">
```

`placeholder` không phải giải pháp thay thế ổn định cho nhãn: nó có thể biến mất khi nhập, có độ tương phản kém, và không cung cấp trải nghiệm nhất quán cho mọi công nghệ hỗ trợ.

Giải pháp gốc:

```html
<label for="email">Email đăng ký</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  required>
```

Ở đây:

- `label for="email"` liên kết tới phần tử có `id="email"`.
- Tên dễ tiếp cận của điều khiển thường đến từ văn bản trong `label`.
- `name="email"` là tên dữ liệu khi gửi form; **không thay thế nhãn**.
- `type="email"` xác định hành vi nhập và ràng buộc theo loại dữ liệu.
- `required` cung cấp trạng thái bắt buộc cho điều khiển và hỗ trợ kiểm tra phía trình duyệt.

### Nhãn bao quanh điều khiển cũng hợp lệ

```html
<label>
  <input type="checkbox"
         name="notify"
         value="yes">
  Nhận thông báo cập nhật
</label>
```

Không cần `for`/`id` khi dùng cách lồng điều khiển trong `label` theo cấu trúc hợp lệ. Dù vậy, với biểu mẫu lớn, ghép `for` và `id` thường dễ duy trì hơn.

### `name` và `id` không phải một

`id` kết nối tới label, heading hoặc các tham chiếu DOM/ARIA; `name` xác định khóa dữ liệu gửi. Hai thuộc tính có thể giống hoặc khác nhau tùy thiết kế, nhưng phải dùng đúng mục đích.

## 10. Tên, mô tả và giá trị của trường nhập khác nhau

Xem:

```html
<label for="ma-khoa">Mã khóa học</label>
<input
  id="ma-khoa"
  name="courseId"
  value="HTML-101"
  readonly
  aria-describedby="ma-khoa-huong-dan">

<p id="ma-khoa-huong-dan">
  Mã đã được tạo tự động; bạn có thể sao chép nhưng không sửa.
</p>
```

Một đối tượng trợ năng thường có:

```text
Role: textbox
Name: Mã khóa học
Value: HTML-101
State: read-only
Description: Mã đã được tạo tự động; bạn có thể sao chép nhưng không sửa.
```

**Tên** trả lời “điều khiển này là gì?”, **giá trị** trả lời “nội dung hiện tại là gì?”, còn **mô tả** bổ sung hướng dẫn. Không gộp tất cả thành một `aria-label` dài vì như vậy có thể che khuất nhãn nhìn thấy hoặc làm người dùng khó định vị điều khiển.

### `aria-describedby` không phải nhãn

```html
<input aria-describedby="help">
<p id="help">Tối thiểu 8 ký tự.</p>
```

Trường trên vẫn **chưa có tên** nếu không có một cơ chế đặt tên phù hợp. `aria-describedby` cung cấp mô tả, không tạo tên thay cho `label`.

Nên viết:

```html
<label for="mat-khau">Mật khẩu</label>
<input id="mat-khau"
       type="password"
       name="password"
       minlength="8"
       aria-describedby="help">

<p id="help">Tối thiểu 8 ký tự.</p>
```

## 11. Accessible name được tính như thế nào?

**Accessible name** là chuỗi tên mà trình duyệt tính cho một đối tượng trợ năng, theo vai trò của nó và các nguồn thông tin được phép.

Một số nguồn phổ biến:

- Văn bản của `<label>` liên kết với form control.
- Văn bản bên trong `<button>` và `<a href>`.
- `alt` của `<img>` mang thông tin.
- `aria-labelledby` tham chiếu tới phần tử cung cấp tên.
- `aria-label` cung cấp tên do tác giả đặt khi vai trò cho phép.
- Các cơ chế HTML khác theo từng phần tử, ví dụ `caption` cho bảng.

Không tồn tại một thuật toán đơn giản kiểu “đọc `innerText` của mọi phần tử”. **Role của phần tử và quy tắc Accessible Name and Description Computation** quyết định nguồn nào được xét và thứ tự ưu tiên.

### Ví dụ: tên nút lấy từ nội dung

```html
<button type="submit">Gửi bài thực hành</button>
```

Tên điển hình: **“Gửi bài thực hành”**.

### Ví dụ: aria-label có thể ghi đè tên nhìn thấy

```html
<button type="button" aria-label="Kích hoạt tính năng">
  Tải tài liệu
</button>
```

Với role button, `aria-label` có thể khiến tên dễ tiếp cận thành **“Kích hoạt tính năng”**, không phải “Tải tài liệu”. Điều này làm giảm tính nhất quán, đặc biệt đối với người dùng điều khiển giọng nói muốn gọi tên nút nhìn thấy.

**Sửa:** dùng văn bản nút hiện có; chỉ thêm ARIA khi thật sự cần và bảo đảm tên dễ tiếp cận chứa tên nhìn thấy.

### `aria-labelledby` và `aria-label`

Khi cả hai áp dụng hợp lệ, `aria-labelledby` thường được ưu tiên trong thuật toán tính tên. Ví dụ:

```html
<h2 id="tieu-de-vung">Tài liệu đang học</h2>

<section aria-labelledby="tieu-de-vung">
  <p>Đây là nội dung của vùng tài liệu.</p>
</section>
```

`section` được đặt tên từ heading và có thể được biểu diễn thành region landmark. Cách này **tận dụng nội dung hiển thị** thay vì lặp tên thủ công trong `aria-label`.

### Không đặt `aria-label` tùy tiện lên `div`, `span`, `p`

Các vai trò chung như `generic` có thể **không cho phép tác giả tự đặt tên** theo quy tắc ARIA in HTML. Ví dụ sau không phải cách đặt tên một vùng landmark:

```html
<!-- Không nên kỳ vọng generic div trở thành named region -->
<div aria-label="Bộ lọc">
  ...
</div>
```

Nếu đó là vùng nội dung có ý nghĩa, chọn phần tử phù hợp (ví dụ `section` có tên hoặc `form` được đặt tên) thay vì gắn ARIA vào một container tùy ý.

## 12. `fieldset` và `legend`: nhóm lựa chọn có tên

Các radio hoặc checkbox thường cần **tên nhóm**, ngoài tên từng lựa chọn.

```html
<fieldset>
  <legend>Hình thức học</legend>

  <label>
    <input type="radio"
           name="format"
           value="online"
           checked>
    Trực tuyến
  </label>

  <label>
    <input type="radio"
           name="format"
           value="onsite">
    Trực tiếp
  </label>
</fieldset>
```

Trình duyệt có thể biểu diễn nhóm form và tên nhóm từ `legend`, đồng thời mỗi radio có tên của riêng nó. Người dùng công nghệ hỗ trợ dễ hiểu các lựa chọn này thuộc câu hỏi “Hình thức học”.

Lỗi thường gặp:

```html
<!-- Các radio có tên riêng nhưng thiếu ngữ cảnh nhóm -->
<label><input type="radio" name="format" value="online">Trực tuyến</label>
<label><input type="radio" name="format" value="onsite">Trực tiếp</label>
```

Nếu trong trang có nhiều nhóm radio, người dùng có thể không biết nhóm đang trả lời câu hỏi gì. `fieldset` và `legend` giải quyết vấn đề theo cách HTML gốc, không bắt buộc dùng `role="radiogroup"`.

### `required` và `disabled` có ý nghĩa sẵn

Với `input` gốc:

```html
<label>
  <input type="checkbox"
         name="agree"
         value="yes"
         required>
  Tôi xác nhận thông tin đã nhập.
</label>
```

Trình duyệt cung cấp trạng thái phù hợp và kiểm tra ràng buộc. Tương tự, `disabled` phản ánh trạng thái vô hiệu hóa; `readonly` trên các input hỗ trợ phản ánh trạng thái chỉ đọc.

**Không lặp các trạng thái HTML bằng ARIA mâu thuẫn**, chẳng hạn:

```html
<!-- Sai: native checked và aria-checked mâu thuẫn -->
<input type="checkbox" checked aria-checked="false">
```

Theo quy tắc xung đột ngữ nghĩa, trạng thái HTML gốc có quyền ưu tiên khi cùng ý nghĩa. Khai báo mâu thuẫn chỉ khiến mã khó duy trì và kết quả kiểm thử khó đoán.

## 13. Bảng dữ liệu: `table`, `caption`, `th` và `scope`

Người dùng màn hình có thể nhìn hàng và cột nhờ bố cục. Người dùng trình đọc màn hình cần biết **quan hệ giữa ô dữ liệu và tiêu đề hàng/cột**.

```html
<table>
  <caption>Tiến độ học HTML</caption>

  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Trạng thái</th>
      <th scope="col">Số bài tập</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Cấu trúc tài liệu</th>
      <td>Hoàn thành</td>
      <td>3</td>
    </tr>

    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>Đang học</td>
      <td>5</td>
    </tr>
  </tbody>
</table>
```

Ở đây:

- `table` báo đây là **bảng dữ liệu**, không chỉ một lưới CSS.
- `caption` đặt tên hoặc mô tả ngắn cho bảng.
- `thead`/`tbody` giúp tổ chức cấu trúc.
- `th scope="col"` xác định tiêu đề cột.
- `th scope="row"` xác định tiêu đề hàng.
- `td` chứa dữ liệu.

Trình đọc màn hình có thể dùng những quan hệ này để giúp người dùng hiểu “Biểu mẫu — Trạng thái: Đang học” khi di chuyển trong bảng.

### Không dùng bảng chỉ để chia cột giao diện

```html
<!-- Không nên dùng bảng dữ liệu cho bố cục hai cột thông thường -->
<table>
  <tr>
    <td>Menu</td>
    <td>Nội dung</td>
  </tr>
</table>
```

Nếu đây chỉ là bố cục, dùng `div`/CSS Grid hoặc Flexbox với các vùng HTML ngữ nghĩa thích hợp. Bảng cần phản ánh **quan hệ dữ liệu dạng hàng/cột**.

### Bảng phức tạp

Với bảng có nhiều tầng tiêu đề, `rowspan`/`colspan` hoặc quan hệ không đơn giản, có thể cần `headers`/`id` và kiểm thử thực tế. Với bảng đơn giản, `th` và `scope` thường là nền tảng rõ ràng nhất.

## 14. Danh sách và quan hệ mô tả

Danh sách có cấu trúc khác đoạn văn liên tục.

```html
<h2>Ba bước kiểm tra HTML</h2>

<ol>
  <li>Kiểm tra phần tử tiêu đề và ngôn ngữ.</li>
  <li>Kiểm tra liên kết, nút và nhãn form.</li>
  <li>Thử sử dụng trang bằng bàn phím.</li>
</ol>
```

Với `ol` và `li`, người dùng có thể nhận thông tin về danh sách và số lượng mục tùy công nghệ hỗ trợ. Nếu dùng ba `p` chỉ vì muốn tạo chữ ở ba dòng, bạn làm mất tín hiệu “đây là một quy trình có thứ tự”.

Các cặp thuật ngữ–định nghĩa nên dùng `dl`, `dt` và `dd` khi phù hợp:

```html
<dl>
  <dt>Accessible name</dt>
  <dd>Tên mà công nghệ hỗ trợ có thể dùng để nhận biết đối tượng.</dd>

  <dt>Role</dt>
  <dd>Vai trò của đối tượng như nút, liên kết hoặc tiêu đề.</dd>
</dl>
```

Đừng đổi `li` thành `div` chỉ vì CSS muốn bỏ dấu đầu dòng. Dùng CSS như `list-style` để chỉnh giao diện khi cần, đồng thời kiểm thử vì một số tổ hợp CSS/trình duyệt/trình đọc màn hình có thể ảnh hưởng cách thông báo danh sách.

## 15. Ảnh: `alt` là thông tin thay thế, không phải chỗ nhồi từ khóa

Với ảnh có ý nghĩa:

```html
<img
  src="/assets/cau-truc-html.png"
  alt="Sơ đồ: header và nav nằm trước main; footer nằm sau main."
  width="640"
  height="360">
```

`alt` diễn đạt **thông tin mà người dùng cần từ ảnh trong ngữ cảnh này**, không nhất thiết liệt kê mọi chi tiết thị giác.

Ảnh chỉ để trang trí:

```html
<img
  src="/assets/hoa-van.svg"
  alt=""
  width="80"
  height="80">
```

`alt=""` báo rằng ảnh không đóng góp thông tin cần được thông báo riêng; trong nhiều môi trường đối tượng trang trí sẽ được lược bỏ khỏi cây trợ năng.

### Bỏ `alt` không giống `alt=""`

- `alt=""`: tác giả **chủ động xác định** ảnh mang tính trang trí hoặc không cần văn bản thay thế độc lập.
- Thiếu `alt`: trình duyệt/công nghệ hỗ trợ phải dùng các phương án khác, có thể thông báo tên tệp hoặc nội dung không hữu ích.

Đừng bỏ `alt` để “làm im lặng” ảnh; hãy quyết định **ảnh có truyền thông tin hay không**.

### `figure` và `figcaption`

```html
<figure>
  <img
    src="/assets/so-do-form.png"
    alt="Mũi tên từ label tới input, từ input tới bước gửi dữ liệu."
    width="600"
    height="280">

  <figcaption>
    Sơ đồ quan hệ giữa nhãn, điều khiển và quy trình gửi biểu mẫu.
  </figcaption>
</figure>
```

`alt` có thể diễn đạt phần **thông tin trong hình**, `figcaption` cung cấp **chú thích/ngữ cảnh của toàn figure**. Không nên lặp y nguyên một đoạn dài giữa hai nơi. Đường dẫn ảnh trên chỉ là minh họa; ứng dụng triển khai cần có tệp thật.

### Ảnh quan trọng nhưng lỗi tải

Nếu ảnh không tải do mạng hoặc URL sai, văn bản thay thế là một phần thiết kế phục hồi hữu ích. Tuy nhiên, **đừng coi `alt` là giải pháp duy nhất** cho một biểu đồ dữ liệu phức tạp: nên có bảng dữ liệu hoặc mô tả văn bản đầy đủ ở gần.

## 16. `lang` và nội dung có nhiều ngôn ngữ

Ngôn ngữ tài liệu giúp công nghệ hỗ trợ chọn cách phát âm, phân đoạn và xử lý văn bản phù hợp.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ngữ nghĩa HTML</title>
</head>
<body>
  <main>
    <h1>HTML có ngữ nghĩa</h1>
    <p>
      Thuật ngữ <span lang="en">accessibility tree</span>
      chỉ cách trình duyệt biểu diễn thông tin trợ năng.
    </p>
  </main>
</body>
</html>
```

- `lang="vi"` trên `html` đặt ngôn ngữ chính của tài liệu.
- `lang="en"` trên một cụm từ tiếng Anh cho phép công nghệ hỗ trợ xử lý cách phát âm phù hợp khi được hỗ trợ.
- `meta charset="utf-8"` giúp trình duyệt giải mã văn bản tiếng Việt đúng.

### Không phải mọi thứ in đậm đều là heading

```html
<!-- Chỉ tạo hình thức chữ đậm -->
<p><strong>Khả năng tiếp cận</strong></p>
```

`strong` thể hiện mức độ quan trọng của nội dung; **không tạo role heading** như `h2`. Nếu đây là tiêu đề một mục, dùng:

```html
<h2>Khả năng tiếp cận</h2>
```

Tương tự, `em` có ý nghĩa nhấn mạnh, nhưng cách trình đọc màn hình thể hiện ngữ điệu có thể khác nhau; đừng dùng nó để thay cấu trúc tài liệu.

## 17. ARIA bổ sung khi cần, không nên thay HTML gốc

WAI-ARIA là bộ thuộc tính và vai trò hỗ trợ diễn đạt thông tin trợ năng, đặc biệt trong các widget phức tạp chưa có phần tử HTML tương đương đầy đủ.

Quy tắc thực hành được W3C thường nhấn mạnh:

> Nếu có thể dùng phần tử hoặc thuộc tính HTML gốc với ngữ nghĩa và hành vi cần thiết, hãy ưu tiên cách đó.

Ví dụ không cần:

```html
<button role="button" tabindex="0">
  Tìm bài học
</button>
```

`button` đã có role và khả năng nhận tiêu điểm. `role="button"` và `tabindex="0"` thông thường là **thừa**.

Ví dụ hợp lý hơn:

```html
<button type="button"
        aria-expanded="false"
        aria-controls="chi-tiet">
  Xem chi tiết
</button>

<div id="chi-tiet" hidden>
  Đây là nội dung chi tiết.
</div>
```

Nhưng **cảnh báo:** đây chỉ là **markup trạng thái ban đầu**. `aria-expanded="false"` không tự mở `div`, `aria-controls` không tự cập nhật `hidden`. Nếu tạo nút mở/đóng tùy biến, JavaScript phải thay đổi trạng thái hiển thị và `aria-expanded` một cách đồng bộ. Nếu không có script, người dùng không mở được chi tiết.

Nếu nhu cầu chỉ là một phần nội dung có thể mở/đóng, hãy dùng phần tử gốc:

```html
<details>
  <summary>Xem chi tiết</summary>
  <p>Đây là nội dung chi tiết.</p>
</details>
```

Cách này có hành vi và ngữ nghĩa sẵn, không cần bạn tự giữ trạng thái `aria-expanded`.

### ARIA không tự mang lại hành vi

| Ghi ARIA | Điều nó có thể làm | Điều nó không tự làm |
| --- | --- | --- |
| `role="button"` | Thông báo vai trò button | Không tự bổ sung kích hoạt Enter/Space |
| `aria-expanded="true"` | Công bố trạng thái mở | Không tự hiện nội dung |
| `aria-disabled="true"` | Công bố trạng thái vô hiệu hóa | Không tự chặn click, phím và submit |
| `aria-required="true"` | Công bố trạng thái bắt buộc | Không thay kiểm tra form HTML như `required` |
| `aria-label` | Đặt tên khi role cho phép | Không tạo liên kết hay thao tác gửi |
| `aria-hidden="true"` | Loại nội dung khỏi cây trợ năng thông thường | Không tự ẩn trên màn hình hay chặn focus |

Dùng ARIA sai hoặc mâu thuẫn có thể **làm trải nghiệm kém hơn** HTML gốc.

## 18. Khi CSS hoặc thuộc tính ẩn ảnh hưởng cây trợ năng

Một phần tử có trong DOM **không có nghĩa** công nghệ hỗ trợ sẽ duyệt thấy nó như đối tượng độc lập.

Xem:

```html
<p>Nội dung hiển thị.</p>

<p hidden>Nội dung đang ẩn.</p>

<p style="display: none">Nội dung không hiển thị.</p>
```

`hidden` và `display: none` thường làm phần tử và các hậu duệ của nó **không được biểu diễn thành các đối tượng riêng** trong cây trợ năng.

`visibility: hidden` cũng thường khiến nội dung bị ẩn khỏi cây trợ năng. Nhưng có **ngoại lệ trong việc tính accessible name/description**: văn bản ẩn được tham chiếu rõ bởi `aria-labelledby` hoặc `aria-describedby` có thể vẫn được dùng để tính tên/mô tả cho đối tượng đang hiển thị.

Ví dụ:

```html
<label for="username">Tên tài khoản</label>
<input id="username"
       name="username"
       aria-describedby="quy-tac-ten">

<p id="quy-tac-ten" hidden>
  Dùng từ 3 đến 20 ký tự, không chứa dấu cách.
</p>
```

Đoạn mô tả có thể **không xuất hiện riêng** trong cây trợ năng như nội dung cần duyệt, nhưng vẫn có thể được dùng để tính mô tả cho trường `input` vì được tham chiếu bằng `aria-describedby`. Dù vậy, **nên để hướng dẫn quan trọng hiển thị** cho cả người dùng nhìn màn hình, trừ khi có lý do thiết kế rõ ràng.

### `aria-hidden="true"` khác `hidden`

```html
<span aria-hidden="true">★</span>
<span>Bài học nổi bật</span>
```

Ngôi sao trang trí có thể bị loại khỏi cây trợ năng, trong khi nhãn “Bài học nổi bật” vẫn xuất hiện.

**Không đặt `aria-hidden="true"` trên một vùng chứa các nút hoặc liên kết có thể nhận focus**:

```html
<!-- Sai: nút vẫn có thể focus nhưng bị ẩn khỏi mô hình trợ năng -->
<div aria-hidden="true">
  <button type="button">Mở hướng dẫn</button>
</div>
```

Cấu trúc đó tạo ra bất nhất: người dùng bàn phím có thể chạm tới thứ mà công nghệ hỗ trợ không mô tả đầy đủ.

### `disabled` không giống “bị xóa khỏi cây”

Một nút `disabled` có thể vẫn được trình duyệt biểu diễn như **nút bị vô hiệu hóa** trong cây trợ năng. Điều đó khác với `display: none`, vốn ẩn nội dung khỏi mô hình trợ năng thông thường. Nếu một hành động chưa sẵn sàng, cần giải thích lý do bằng nội dung văn bản phù hợp.

### `inert`

`inert` dùng để tạm loại một vùng khỏi tương tác trực tiếp và khả năng tiếp cận theo cơ chế tương ứng. Ví dụ, khi mở dialog modal, trình duyệt quản lý các nội dung nền không được tương tác như modal đang mở. Đừng tự ý dùng `aria-hidden` để mô phỏng mọi hệ quả của `inert`.

## 19. CSS không đổi role, nhưng có thể làm hỏng khả năng sử dụng

CSS không thể biến một `div` thông thường thành nút HTML gốc chỉ nhờ màu sắc:

```css
.nut-gia {
  background: #1657aa;
  color: white;
  cursor: pointer;
  padding: 0.75rem;
}
```

Tương tự, CSS có thể khiến nội dung **trông giống** tiêu đề mà không tạo role heading.

Những điều khác cần cảnh giác:

- `display: none` ẩn nội dung khỏi cả cách nhìn và mô hình trợ năng thông thường.
- `visibility: hidden` có tác dụng ẩn tương tự trong nhiều trường hợp.
- `opacity: 0` làm nội dung trong suốt nhưng **không nhất thiết** loại nó khỏi cây trợ năng hoặc thứ tự focus.
- `position: absolute` có thể di chuyển giao diện nhưng không tự đổi thứ tự đọc DOM.
- `order` của Flexbox/Grid không thay đổi thứ tự DOM hoặc thứ tự bàn phím gốc.
- `display: contents` có thể ảnh hưởng cách một số trình duyệt biểu diễn node trong cây trợ năng; cần kiểm tra với phần tử mang ngữ nghĩa quan trọng.
- `outline: none` nếu không có thay thế có thể làm người dùng bàn phím mất chỉ báo focus.

Ví dụ chỉ báo focus:

```css
a:focus-visible,
button:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible {
  outline: 3px solid #205bbb;
  outline-offset: 3px;
}
```

Khi tạo kiểu giao diện, hãy kiểm tra **khả năng nhìn thấy focus** và **role/name trong DevTools**, không chỉ đo lường kích thước và màu.

## 20. Thứ tự DOM, thứ tự đọc và thứ tự Tab

Người dùng nhìn màn hình có thể suy ra trật tự từ vị trí, nhưng người dùng bàn phím và công nghệ hỗ trợ thường phụ thuộc vào thứ tự DOM và thứ tự focus.

```html
<nav aria-label="Các bước">
  <a href="#buoc-1">Bước 1</a>
  <a href="#buoc-2">Bước 2</a>
</nav>

<main>
  <section id="buoc-1">
    <h1>Bước 1: Chuẩn bị</h1>
    <p>Kiểm tra đề bài.</p>
  </section>

  <section id="buoc-2">
    <h2>Bước 2: Viết HTML</h2>
    <p>Tạo cấu trúc trang.</p>
  </section>
</main>
```

Nếu CSS đảo vị trí Bước 1 và Bước 2 trên màn hình mà DOM giữ nguyên, người dùng có thể gặp **thứ tự nhìn và thứ tự bàn phím không khớp**.

### Tránh `tabindex` dương

```html
<!-- Không nên dùng tabindex dương để "sắp xếp" tab -->
<button tabindex="2">Lưu</button>
<button tabindex="1">Trợ giúp</button>
```

Thứ tự focus khó dự đoán khi trang lớn lên và có nhiều điều khiển khác. Thay vì dùng `tabindex="1"`, `"2"`, hãy **sắp xếp DOM theo trật tự tự nhiên**.

Dùng `tabindex="-1"` có thể hợp lý với một vùng cần nhận focus theo chương trình hoặc khi điều hướng tới một anchor, nhưng nó **không làm phần tử trở thành điểm Tab thông thường**.

### Liên kết “Bỏ qua điều hướng”

```html
<a class="bo-qua" href="#noi-dung">Bỏ qua điều hướng</a>

<nav aria-label="Điều hướng chính">
  <a href="/trang-chu">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<main id="noi-dung" tabindex="-1">
  <h1>Bài học HTML</h1>
</main>
```

```css
.bo-qua {
  position: absolute;
  left: -10000px;
}

.bo-qua:focus {
  left: 1rem;
  top: 1rem;
  background: #ffffff;
  padding: 0.5rem;
}
```

Link này cho phép người dùng bàn phím **bỏ qua vùng điều hướng lặp lại** để tới nội dung chính. Cần thử bằng bàn phím và trình duyệt mục tiêu để bảo đảm việc chuyển vị trí/tiêu điểm như mong muốn.

## 21. Nội dung động: DOM thay đổi, dữ liệu trợ năng cũng phải đúng

JavaScript có thể thêm hoặc sửa nội dung DOM, làm trạng thái trợ năng thay đổi:

```html
<button type="button" id="them-bai">
  Thêm bài vào danh sách
</button>

<ul id="danh-sach">
  <li>HTML cơ bản</li>
</ul>

<p id="ket-qua" role="status"></p>
```

```js
const button = document.querySelector("#them-bai");
const list = document.querySelector("#danh-sach");
const status = document.querySelector("#ket-qua");

button.addEventListener("click", () => {
  const item = document.createElement("li");
  item.textContent = "Biểu mẫu HTML";
  list.append(item);

  status.textContent = "Đã thêm bài Biểu mẫu HTML.";
});
```

Khi script chạy:

- DOM có thêm một `li` bên trong `ul`.
- Trình duyệt có thể cập nhật mô hình trợ năng của danh sách.
- `role="status"` là vùng thông báo trạng thái ít gây gián đoạn, cho phép công nghệ hỗ trợ thông báo kết quả thay đổi khi phù hợp.

**Lưu ý:** mã mẫu thêm cùng một mục mỗi lần bấm để minh họa; ứng dụng thật nên quản lý dữ liệu và trường hợp trùng. Nút này không tự gửi form hay lưu vào máy chủ.

### Khi nào cần vùng thông báo?

Không phải mọi thay đổi DOM đều cần `aria-live`. Chỉ sử dụng thông báo khi người dùng **cần biết một kết quả thay đổi mà focus không tự di chuyển tới**: ví dụ “Đã lưu bản nháp”, “Có 12 kết quả” hoặc lỗi kiểm tra ở server.

Không đặt `aria-live="assertive"` hoặc `role="alert"` lên toàn bộ trang, tránh đọc lại nội dung liên tục.

### Nếu JavaScript không tải thì sao?

Ví dụ nút “Thêm bài” không hoạt động khi thiếu script. Nếu đây là chức năng thiết yếu như đăng ký, tìm kiếm hoặc gửi thông tin, hãy thiết kế **form/link HTML gốc** có backend hỗ trợ, rồi tăng cường bằng JavaScript. Cây trợ năng chính xác không thay thế được **một đường thao tác thực sự**.

## 22. Ví dụ hoàn chỉnh: trang tài liệu HTML ngữ nghĩa

Trang sau sử dụng một số cấu trúc thường gặp: skip link, landmark, heading, nav, form tìm kiếm GET, danh sách bài, bảng dữ liệu, figure và `details`. Không cần JavaScript để đọc nội dung hoặc tương tác với phần lớn thành phần gốc.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML dễ tiếp cận</title>

  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 54rem;
      padding: 0 1rem;
      margin: 1.5rem auto;
      color: #17212b;
      background: #ffffff;
    }

    .bo-qua {
      position: absolute;
      left: -10000px;
      top: 0;
      padding: 0.5rem;
      background: white;
    }

    .bo-qua:focus {
      left: 1rem;
      top: 1rem;
    }

    a:focus-visible,
    button:focus-visible,
    input:focus-visible,
    summary:focus-visible {
      outline: 3px solid #205bbb;
      outline-offset: 2px;
    }

    nav ul {
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      list-style: none;
      padding: 0;
    }

    table {
      border-collapse: collapse;
      width: 100%;
    }

    th, td {
      border: 1px solid #657384;
      padding: 0.5rem;
      text-align: left;
    }
  </style>
</head>
<body>
  <a class="bo-qua" href="#noi-dung">
    Bỏ qua điều hướng
  </a>

  <header>
    <p>Thư viện tài liệu WEB_HTML</p>

    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/">Trang chủ</a></li>
        <li><a href="/tai-lieu">Tài liệu</a></li>
        <li><a href="/thuc-hanh">Thực hành</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung" tabindex="-1">
    <h1>Học HTML dễ tiếp cận</h1>
    <p>
      Khám phá ngữ nghĩa tài liệu và cách trình duyệt
      hỗ trợ công nghệ trợ năng.
    </p>

    <form action="/tai-lieu"
          method="get"
          role="search"
          aria-label="Tìm tài liệu HTML">
      <label for="tu-khoa">Từ khóa</label>
      <input id="tu-khoa"
             name="q"
             type="search"
             required>
      <button type="submit">Tìm tài liệu</button>
    </form>

    <section aria-labelledby="ds-bai-title">
      <h2 id="ds-bai-title">Bài học trong chương</h2>

      <ol>
        <li>
          <a href="/tai-lieu/html-ngu-nghia">
            HTML ngữ nghĩa
          </a>
        </li>
        <li>
          <a href="/tai-lieu/nhan-bieu-mau">
            Nhãn và trường nhập
          </a>
        </li>
        <li>
          <a href="/tai-lieu/bang-du-lieu">
            Bảng dữ liệu
          </a>
        </li>
      </ol>
    </section>

    <section aria-labelledby="tien-do-title">
      <h2 id="tien-do-title">Tiến độ minh họa</h2>

      <table>
        <caption>Trạng thái ba bài học mẫu</caption>
        <thead>
          <tr>
            <th scope="col">Bài học</th>
            <th scope="col">Trạng thái</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">HTML ngữ nghĩa</th>
            <td>Hoàn thành</td>
          </tr>
          <tr>
            <th scope="row">Nhãn biểu mẫu</th>
            <td>Đang học</td>
          </tr>
          <tr>
            <th scope="row">Bảng dữ liệu</th>
            <td>Chưa bắt đầu</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section aria-labelledby="meo-title">
      <h2 id="meo-title">Mẹo thực hành</h2>

      <details>
        <summary>Vì sao phải dùng nút HTML thật?</summary>
        <p>
          Nút HTML có sẵn vai trò, khả năng nhận focus
          và quy tắc kích hoạt bằng bàn phím.
        </p>
      </details>
    </section>

    <aside aria-labelledby="doc-them">
      <h2 id="doc-them">Đọc thêm</h2>
      <p>
        <a href="/tai-lieu/kiem-thu-ban-phim">
          Hướng dẫn thử trang bằng bàn phím
        </a>
      </p>
    </aside>
  </main>

  <footer>
    <p>Tài liệu học HTML bằng tiếng Việt.</p>
  </footer>
</body>
</html>
```

### Phân tích cây trợ năng dự kiến

Một số đối tượng có ý nghĩa mà công cụ Accessibility có thể hiển thị:

```text
banner
  navigation, name "Điều hướng chính"
main
  heading level 1 "Học HTML dễ tiếp cận"
  search landmark, name "Tìm tài liệu HTML"
    searchbox, name "Từ khóa", required
    button, name "Tìm tài liệu"
  region, name "Bài học trong chương"
    heading level 2 "Bài học trong chương"
    list
      link, name "HTML ngữ nghĩa"
      link, name "Nhãn và trường nhập"
      link, name "Bảng dữ liệu"
  region, name "Tiến độ minh họa"
    table, name "Trạng thái ba bài học mẫu"
  region, name "Mẹo thực hành"
    disclosure (summary), name "Vì sao phải dùng nút HTML thật?"
  complementary
contentinfo
```

**Sơ đồ chỉ mang tính định hướng**: trình duyệt có thể dùng tên role, node và tổ chức khác. Ví dụ, `aside` lồng trong `main` vẫn có thể được biểu diễn như vùng bổ trợ; bảng có thể hiện nhiều đối tượng header/cell khác nhau.

### Những điều mẫu không tự triển khai

- Các đường dẫn `/tai-lieu` và `/thuc-hanh` chỉ minh họa; ứng dụng thật cần cung cấp tài nguyên.
- Form GET chỉ **tạo yêu cầu**, không tự tạo công cụ tìm kiếm; máy chủ phải xử lý tham số `q`.
- Các trạng thái tiến độ là dữ liệu mẫu tĩnh.
- Không có chức năng đăng nhập, lưu tiến độ hoặc cập nhật động.

Đây là một **nền tảng HTML có ý nghĩa và có thể thao tác**, không phải một ứng dụng backend hoàn chỉnh.

## 23. Xem cây trợ năng trong DevTools

Các trình duyệt hiện đại cung cấp công cụ xem thuộc tính trợ năng. Tên panel khác nhau tùy sản phẩm và phiên bản; những bước chung:

1. Mở trang trong trình duyệt.
2. Mở DevTools bằng cách phù hợp với môi trường.
3. Chọn một phần tử trong panel **Elements/Inspector**.
4. Tìm mục **Accessibility**, **Accessibility Tree** hoặc thông tin trợ năng tương đương.
5. Quan sát **role**, **accessible name**, **description**, **state**, thuộc tính liên quan và quan hệ nếu công cụ có.
6. Chọn `button`, `a href`, `input`, `h2` và `table` để so sánh.
7. Thử đổi một thẻ `button` thành `div` trong bản thực hành và xem role/hành vi nào biến mất.
8. Bật/tắt `disabled` hoặc `checked` trên input rồi kiểm tra state cập nhật.
9. Thử `hidden`/`display: none` và quan sát đối tượng biến mất khỏi cây trợ năng thông thường.
10. Nếu dùng `aria-labelledby`, kiểm tra tên thật mà trình duyệt tính thay vì chỉ đọc giá trị thuộc tính.

### Ví dụ đối chiếu role và name

HTML:

```html
<label for="ma">Mã khóa học</label>
<input id="ma" name="courseId" value="HTML-101" readonly>
```

Kết quả tham khảo:

```text
DOM:
  INPUT id="ma" name="courseId" value="HTML-101" readonly

Accessibility:
  Role: textbox
  Name: Mã khóa học
  Value: HTML-101
  State: readonly
```

Không nên lấy screenshot của DOM làm bằng chứng rằng accessible name đã đúng. Hãy kiểm tra **tên mà browser tính**.

### Console để kiểm tra dữ liệu HTML

```js
const input = document.querySelector("#ma");

console.log(input.labels);
console.log(input.readOnly);
console.log(input.value);
```

Những API DOM này hữu ích để hiểu phần tử, nhưng **không thay thế panel Accessibility**: chúng không tự cung cấp đầy đủ vai trò, tên và mô tả đã tính cho mọi phần tử.

## 24. Kiểm thử bàn phím và trình đọc màn hình

Cây trợ năng đúng là một phần của chất lượng; trải nghiệm thao tác thực cũng phải đúng.

### Kiểm thử chỉ bằng bàn phím

1. Tải lại trang và **không dùng chuột**.
2. Nhấn `Tab` để tới liên kết “Bỏ qua điều hướng”; kiểm tra link hiện ra khi focus.
3. Kích hoạt skip link; xác nhận đã đến vùng nội dung chính.
4. Dùng `Tab` để duyệt qua liên kết và nút theo thứ tự hợp lý.
5. Dùng `Enter` để mở link, kích hoạt submit ở nút phù hợp.
6. Với `button`, thử `Space` khi phù hợp để kiểm tra kích hoạt gốc.
7. Với `details`, thử mở/đóng bằng bàn phím.
8. Với input/radio/checkbox, kiểm tra các thao tác bàn phím thông thường và tên nhãn.
9. Đảm bảo focus luôn **nhìn thấy được**.
10. Không có vùng nào giữ kẹt focus ngoài ý định, đặc biệt với modal hoặc widget tùy biến.
11. Ở zoom lớn hoặc viewport nhỏ, kiểm tra thứ tự vẫn dễ hiểu và nội dung không bị che.

### Kiểm thử trình đọc màn hình

Nếu có môi trường, thử với những công cụ phù hợp như NVDA/JAWS trên Windows, VoiceOver trên macOS/iOS, hoặc TalkBack trên Android. **Phím tắt và cách thông báo phụ thuộc công cụ**, vì vậy hãy dùng tài liệu chính thức của từng trình đọc màn hình thay vì mặc định tất cả có cùng lệnh.

Những câu hỏi cần trả lời:

- Danh sách heading có phản ánh đúng thứ tự nội dung không?
- Có thể nhảy đến main và navigation không?
- Nút và liên kết có tên nhận biết được mục đích không?
- Form control có tên, giá trị, required/invalid/disabled hợp lý không?
- Khi tới ô bảng, có xác định được tiêu đề hàng/cột không?
- Ảnh có văn bản thay thế đúng nhu cầu, còn ảnh trang trí không gây nhiễu không?
- Khi nội dung cập nhật, có thông báo kết quả vừa đủ không?

### Công cụ tự động không đủ

Trình quét tự động có thể tìm một số lỗi như input thiếu label, ảnh thiếu alt hoặc màu tương phản chưa đạt, nhưng **không thể luôn kết luận**:

- Văn bản `alt` có thực sự truyền đạt đúng ý nghĩa hay không.
- Link “Xem thêm” có đủ ngữ cảnh hay không.
- Thứ tự Tab có hợp với bố cục nhìn thấy hay không.
- Dialog có quản lý focus và thoát ra đúng hay không.
- Một cảnh báo động có được thông báo đúng thời điểm hay không.

Cần kết hợp **kiểm tra mã**, **DevTools**, **bàn phím** và **công nghệ hỗ trợ**.

## 25. Những lỗi thường gặp

### Lỗi 1: Dùng `div` cho heading

```html
<!-- Chỉ trông giống heading -->
<div class="tieu-de">Hướng dẫn sử dụng</div>
```

**Sửa:** `<h1>Hướng dẫn sử dụng</h1>` hoặc mức heading phù hợp; tạo kiểu bằng CSS.

### Lỗi 2: Dùng `span` có `onclick` làm link

```html
<span onclick="location.href='/bai-hoc'">
  Bài học
</span>
```

**Sửa:** `<a href="/bai-hoc">Bài học</a>`. Link gốc có điều hướng, focus và cách sử dụng không phụ thuộc script.

### Lỗi 3: Dùng `div role="button"` mà quên xử lý bàn phím

`role="button"` không tự tạo tương tác giống `button`. **Sửa:** dùng `button type="button"`.

### Lỗi 4: Chỉ dùng placeholder

```html
<input name="email" placeholder="Email">
```

**Sửa:** thêm `label` phù hợp. Không coi placeholder là nhãn.

### Lỗi 5: Dùng `aria-label` làm mất nhãn nhìn thấy

```html
<button aria-label="Action 4">Gửi đăng ký</button>
```

**Sửa:** giữ nội dung hiển thị làm tên, hoặc đặt tên phù hợp chứa “Gửi đăng ký” khi thực sự cần ARIA.

### Lỗi 6: Đặt `section` không tên rồi mong có landmark rõ ràng

```html
<section>
  <h2>Kết quả</h2>
  <p>3 tài liệu</p>
</section>
```

Heading vẫn hữu ích, nhưng `section` chưa chắc được biểu diễn thành **region landmark có tên**. Nếu cần vùng có thể duyệt bằng landmark:

```html
<section aria-labelledby="ket-qua-title">
  <h2 id="ket-qua-title">Kết quả</h2>
  <p>3 tài liệu</p>
</section>
```

### Lỗi 7: Dùng `strong` thay heading

`strong` diễn đạt mức quan trọng chứ không tạo heading cấp cụ thể. **Sửa:** dùng `h2`/`h3` cho mục nội dung.

### Lỗi 8: Dùng `aria-hidden="true"` cho một vùng có nút focusable

```html
<div aria-hidden="true">
  <a href="/tai-lieu">Tài liệu</a>
</div>
```

**Sửa:** không ẩn cây trợ năng cho nội dung tương tác vẫn còn focus; chọn cơ chế ẩn và quản lý tương tác phù hợp.

### Lỗi 9: Tưởng `opacity: 0` làm nội dung biến mất khỏi trợ năng

Không nhất thiết. Phần tử trong suốt vẫn có thể focus và có dữ liệu trợ năng. **Sửa:** chọn đúng cơ chế ẩn phù hợp với ý định và kiểm tra.

### Lỗi 10: Bảng dữ liệu chỉ dùng `td` cho mọi ô

```html
<table>
  <tr><td>Bài</td><td>Trạng thái</td></tr>
  <tr><td>HTML</td><td>Hoàn thành</td></tr>
</table>
```

**Sửa:** dùng `caption` và `th scope="col"/scope="row"` để thiết lập quan hệ.

### Lỗi 11: Ảnh thiếu `alt` hoặc `alt` chỉ ghi “hình ảnh”

```html
<img src="/assets/so-do.png" alt="Hình ảnh">
```

**Sửa:** mô tả thông tin ảnh truyền đạt trong ngữ cảnh, hoặc `alt=""` nếu ảnh thật sự trang trí.

### Lỗi 12: Thứ tự CSS khác xa thứ tự DOM

Nếu CSS đảo các khối hoặc nút nhưng focus theo DOM, người dùng bàn phím có thể khó dự đoán. **Sửa:** tổ chức DOM theo trật tự logic trước, dùng CSS để trình bày trong giới hạn không phá trật tự ý nghĩa.

### Lỗi 13: Dùng `tabindex` dương để ép đường Tab

**Sửa:** giữ thứ tự DOM hợp lý; không phải cứ thêm `tabindex="1"`, `"2"` là trang dễ tiếp cận hơn.

### Lỗi 14: ARIA mâu thuẫn trạng thái HTML

```html
<input type="checkbox" checked aria-checked="false">
```

**Sửa:** để thuộc tính native làm nguồn sự thật; không tạo hai trạng thái đối lập.

### Lỗi 15: Chỉ kiểm tra trên màn hình và nghĩ cây trợ năng đã đúng

Một button nhìn đẹp vẫn có thể thiếu tên; một form có màu hợp lý vẫn có thể thiếu label. **Sửa:** quan sát role/name/description/state trong DevTools rồi kiểm thử bàn phím và công nghệ hỗ trợ.

### Lỗi 16: Bổ sung `role="application"` cho cả trang

Role này có ý nghĩa tương tác đặc biệt, có thể ảnh hưởng cách trình đọc màn hình xử lý điều hướng. **Không** dùng `role="application"` chỉ để “tăng điểm accessibility”; ưu tiên HTML chuẩn và chỉ áp dụng role phức tạp khi có thiết kế và kiểm thử chuyên sâu.

### Lỗi 17: Mọi thay đổi DOM đều là `role="alert"`

Những thông báo liên tục có thể gây gián đoạn. **Sửa:** dùng `role="status"` hoặc live region phù hợp khi thực sự cần, nội dung ngắn và chính xác.

## 26. Thiết kế tăng cường dần: HTML trước, CSS và JS sau

Một bài học về cây trợ năng không chỉ hỏi “DevTools có role đúng chưa?”. Nó còn hỏi “nếu một phần tài nguyên không tải được, người dùng có còn hoàn thành tác vụ không?”.

**Trường hợp tìm kiếm bài học:**

```html
<form action="/tai-lieu" method="get" role="search">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
```

HTML gốc đã định nghĩa:

- Tên cho searchbox.
- Nút submit có tên.
- Phương thức GET.
- Đích xử lý.
- Dữ liệu trường `q`.
- Hành vi bàn phím và kiểm tra cơ bản.

Khi JavaScript tải chậm hoặc bị vô hiệu hóa, form vẫn có thể gửi GET tới máy chủ nếu endpoint tồn tại. Một script tìm kiếm tức thì có thể bổ sung sau, **không cần phá form gốc**.

**Trường hợp chỉ có hành động JavaScript:**

```html
<button type="button" id="tai-them">Tải thêm</button>
```

Nếu không có script, nút không có tác dụng. Nếu “xem thêm bài học” là thiết yếu, cung cấp một link phân trang hoặc nút gửi form GET có backend tương ứng:

```html
<a href="/tai-lieu?page=2">Xem trang kết quả tiếp theo</a>
```

### Vai trò của semantic HTML khi tải chậm

- `h1` và `p` vẫn truyền đạt cấu trúc khi CSS không tải.
- `nav` và `main` giữ ngữ nghĩa trang.
- `a href` cho phép điều hướng ngay khi HTML sẵn sàng.
- `label` kết nối với input trước khi script nâng cấp form.
- `table` truyền đạt dữ liệu có quan hệ hàng/cột mà không phụ thuộc CSS Grid.
- `details` giúp hiển thị/ẩn nội dung bằng hành vi gốc.
- `alt` cung cấp văn bản thay thế nếu ảnh chưa tải hoặc không thể dùng.

**Nhưng** semantic HTML không tự sửa lỗi server. Endpoint bị lỗi, dữ liệu sai hoặc thiếu quyền vẫn cần thông báo, xử lý và phục hồi phù hợp.

## 27. Thực hành: sửa một trang đẹp nhưng thiếu ngữ nghĩa

**Bối cảnh:** Một nhóm xây dựng trang tài liệu WEB_HTML. Bản thiết kế hiện tại có tiêu đề to, menu ngang, ô tìm kiếm, danh sách bài học và bảng tiến độ. Giao diện đã có CSS đẹp nhưng công cụ Accessibility cho thấy nhiều đối tượng không có role hoặc accessible name như mong muốn.

Mã ban đầu:

```html
<!doctype html>
<html>
<head>
  <title>Thư viện HTML</title>
</head>
<body>
  <div class="tieu-de">Thư viện HTML</div>

  <div class="menu">
    <span onclick="goHome()">Trang chủ</span>
    <span onclick="openLessons()">Bài học</span>
  </div>

  <div class="phan-chinh">
    <div class="tieu-de-con">Tìm tài liệu</div>

    <input type="search" placeholder="Tìm kiếm">
    <div class="nut" onclick="search()">Tìm</div>

    <div class="tieu-de-con">Bài học</div>
    <div>Bài 1: Cấu trúc tài liệu</div>
    <div>Bài 2: Biểu mẫu</div>

    <table>
      <tr><td>Bài học</td><td>Trạng thái</td></tr>
      <tr><td>Cấu trúc</td><td>Hoàn thành</td></tr>
    </table>

    <img src="/assets/trophy.svg">
  </div>
</body>
</html>
```

**Yêu cầu:**

1. Đặt `lang="vi"` trên tài liệu và khai báo `meta charset="utf-8"`.
2. Thay tiêu đề đầu trang bằng heading phù hợp.
3. Dùng `header`, `nav` và `main` theo mục đích nội dung.
4. Thay hai `span` có JavaScript điều hướng bằng `a href` thật.
5. Dùng một `form method="get"` có `action`, `label`, `input name` và nút submit thật.
6. Dùng `h2` cho tên các mục con.
7. Đưa danh sách bài học vào `ol` hoặc `ul` có `li`, cân nhắc link tới bài.
8. Sửa bảng bằng `caption` và `th`/`scope`.
9. Quyết định chiếc cúp chỉ để trang trí hay có thông tin; viết `alt` phù hợp.
10. Đưa ra một biểu diễn khái quát **role/name** của ít nhất năm đối tượng sau khi sửa.
11. Nêu cách kiểm tra với bàn phím và DevTools.
12. Giải thích vì sao form GET/link vẫn có thể hoạt động khi JavaScript không tải, nhưng cần endpoint thật.
13. Tìm ít nhất **hai lỗi mà chỉ thêm ARIA vào mã ban đầu không giải quyết đầy đủ**.

<details>
<summary>Đáp án gợi ý để tự đối chiếu</summary>

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thư viện HTML</title>
</head>
<body>
  <header>
    <h1>Thư viện HTML</h1>

    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/">Trang chủ</a></li>
        <li><a href="/bai-hoc">Bài học</a></li>
      </ul>
    </nav>
  </header>

  <main>
    <section aria-labelledby="tim-title">
      <h2 id="tim-title">Tìm tài liệu</h2>

      <form action="/tai-lieu" method="get" role="search">
        <label for="q">Từ khóa</label>
        <input id="q" name="q" type="search">
        <button type="submit">Tìm</button>
      </form>
    </section>

    <section aria-labelledby="ds-title">
      <h2 id="ds-title">Bài học</h2>

      <ol>
        <li>
          <a href="/bai-hoc/cau-truc">
            Bài 1: Cấu trúc tài liệu
          </a>
        </li>
        <li>
          <a href="/bai-hoc/bieu-mau">
            Bài 2: Biểu mẫu
          </a>
        </li>
      </ol>
    </section>

    <section aria-labelledby="tien-do-title">
      <h2 id="tien-do-title">Tiến độ học</h2>

      <table>
        <caption>Trạng thái các bài học mẫu</caption>
        <thead>
          <tr>
            <th scope="col">Bài học</th>
            <th scope="col">Trạng thái</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Cấu trúc</th>
            <td>Hoàn thành</td>
          </tr>
        </tbody>
      </table>

      <img
        src="/assets/trophy.svg"
        alt=""
        width="64"
        height="64">
    </section>
  </main>
</body>
</html>
```

**Giải thích:**

- `lang` cung cấp ngôn ngữ, `meta charset` giúp hiển thị tiếng Việt.
- `h1`/`h2` tạo hệ phân cấp heading.
- `nav` trở thành landmark điều hướng, `main` xác định nội dung chính.
- `a href` tạo role link và hành vi điều hướng thật.
- `form` tìm kiếm dùng GET, `label` làm tên cho searchbox, nút submit có hành vi gốc.
- `ol` và `li` truyền đạt cấu trúc danh sách.
- `caption` và `th` cho phép xác định tên bảng và tiêu đề các ô.
- Ảnh chiếc cúp trong ví dụ **giả định chỉ trang trí** vì trạng thái “Hoàn thành” đã có bằng văn bản, nên `alt=""`. Nếu chiếc cúp truyền đạt thông tin bổ sung, cần văn bản thay thế phù hợp.

**Một số đối tượng trợ năng dự kiến:**

```text
heading level 1, name "Thư viện HTML"
navigation, name "Điều hướng chính"
link, name "Trang chủ"
main
heading level 2, name "Tìm tài liệu"
searchbox, name "Từ khóa"
button, name "Tìm"
table, name "Trạng thái các bài học mẫu"
```

**Hai vấn đề không giải quyết chỉ bằng ARIA:**

1. `role="link"` trên `span` không tự tạo `href`, cơ chế mở tab mới hay điều hướng khi JS lỗi.
2. `role="button"` trên `div` không tự mang lại kích hoạt bằng Space/Enter và hành vi submit của nút form.

**Kiểm thử:** dùng Tab để đi qua các link và ô tìm kiếm, kiểm tra focus; dùng Accessibility panel đọc role/name; gửi truy vấn `q=html` và quan sát URL. Các đường dẫn backend trong bài phải được triển khai nếu muốn chức năng chạy thật.

</details>

## 28. Câu hỏi tự kiểm tra

Hãy trả lời trước khi xem lại nội dung:

1. DOM và cây khả năng tiếp cận có luôn là bản sao một-một không?
2. Role và accessible name khác nhau như thế nào?
3. Vì sao `button` có lợi hơn `div onclick`?
4. `nav` và `main` cung cấp những landmark nào?
5. `section` cần điều kiện gì để thường trở thành region landmark?
6. `h3` có tương đương một `p` được CSS làm đậm không?
7. Vì sao `a` cần `href` để là link thực?
8. `label for` liên kết với thuộc tính nào của input?
9. `aria-describedby` thay `label` được không?
10. `aria-label` có thể che tên được lấy từ văn bản nút không?
11. `fieldsets` và `legend` giúp ích gì cho radio?
12. `caption` và `scope` giải quyết vấn đề gì ở bảng?
13. Khi nào dùng `alt=""`?
14. `display: none` ảnh hưởng gì tới cây trợ năng thông thường?
15. `aria-hidden="true"` trên vùng chứa một nút focusable có thể gây vấn đề gì?
16. `aria-disabled="true"` có tự ngăn nút hoạt động không?
17. Vì sao cần kiểm tra focus ngoài việc đọc role/name?
18. Khi JS lỗi, link và form HTML gốc còn lợi ích gì?
19. Vì sao công cụ kiểm thử tự động không thể tự đánh giá toàn bộ chất lượng `alt`?
20. Thứ tự Flexbox `order` có làm đổi thứ tự DOM không?

**Gợi ý:** 1 không; 3 có role, focus và hành vi native; 5 có accessible name; 7 cần đích điều hướng; 9 không; 13 ảnh chỉ trang trí; 16 không; 20 không.

## 29. Danh sách kiểm tra khả năng tiếp cận từ HTML

- [ ] Tài liệu có `lang` phù hợp và `charset` đúng?
- [ ] Dùng `h1–h6` theo cấp nội dung, không chọn cấp vì kích thước CSS?
- [ ] Có `main` rõ ràng cho nội dung chính?
- [ ] `nav` dùng đúng cho điều hướng quan trọng và được đặt tên khác nhau khi cần?
- [ ] `header`/`footer` được dùng theo ngữ cảnh, không giả định tất cả đều là banner/contentinfo?
- [ ] `section` muốn thành region landmark đã có accessible name phù hợp?
- [ ] Liên kết thật có `href` và văn bản đủ mô tả đích?
- [ ] Nút hành động dùng `button` với `type` phù hợp?
- [ ] Không dùng container trung tính cùng `onclick` thay nút/link nếu có phần tử HTML gốc đáp ứng được?
- [ ] Trường form có `label` kết nối đúng; không dựa duy nhất vào placeholder?
- [ ] Các nhóm lựa chọn có `fieldset` và `legend` khi cần?
- [ ] `required`, `checked`, `disabled`, `readonly` được dùng đúng tính năng gốc?
- [ ] Không đặt ARIA mâu thuẫn với trạng thái native?
- [ ] Nút/điều khiển có accessible name đúng với nhãn nhìn thấy?
- [ ] Mô tả bổ sung dùng `aria-describedby` khi phù hợp, không thay tên?
- [ ] Bảng dữ liệu có `caption`, `th` và quan hệ hàng/cột đúng?
- [ ] Danh sách có `ol`/`ul` và `li` theo ý nghĩa thực?
- [ ] Ảnh thông tin có `alt` diễn đạt đúng; ảnh trang trí có `alt=""`?
- [ ] Không có phần tử focusable bị ẩn khỏi cây trợ năng bằng `aria-hidden`?
- [ ] Không dùng `opacity: 0` hoặc CSS trình bày để giả định đã vô hiệu hóa tương tác?
- [ ] Thứ tự DOM và thứ tự focus khớp với trình tự đọc và bố cục có nghĩa?
- [ ] Tránh `tabindex` dương; giữ chỉ báo focus dễ nhận biết?
- [ ] Có cơ chế bỏ qua khối điều hướng lặp lại khi cần?
- [ ] Nội dung cập nhật có thông báo trạng thái hợp lý, không tạo thông báo ồn ào?
- [ ] Phần tương tác cốt lõi vẫn có đường dùng khi JavaScript/CSS không tải?
- [ ] Đã kiểm tra role, name, state, value, description trong DevTools?
- [ ] Đã thử chỉ dùng bàn phím và công nghệ hỗ trợ khi có điều kiện?
- [ ] Đã xác định những điều công cụ kiểm tra tự động không thể tự kết luận?
- [ ] Với form gửi dữ liệu, máy chủ vẫn kiểm tra dữ liệu, quyền và phản hồi lỗi rõ ràng?

## 30. Ghi nhớ

- **HTML ngữ nghĩa là nền tảng của dữ liệu trợ năng**: chọn đúng `button`, `a href`, `nav`, `main`, `h1–h6`, `label`, `table`… giúp trình duyệt hiểu loại đối tượng và quan hệ.
- Trình duyệt tạo **DOM từ HTML**, rồi diễn giải thêm ngữ nghĩa, thuộc tính, trạng thái hiển thị và ARIA hợp lệ để tạo biểu diễn trợ năng. **Cây khả năng tiếp cận không phải bản sao của DOM**.
- Đối tượng trợ năng thường có **role**, **name**, **description**, **state**, **value** và các **relationships**; công nghệ hỗ trợ khai thác chúng qua API của nền tảng.
- **Heading và landmark** giúp người dùng điều hướng, không chỉ làm trang có bố cục đẹp. `section` và `form` thường cần accessible name để trở thành landmark tương ứng.
- **Link dùng để điều hướng, button dùng cho hành động**. ARIA role không tự tạo hành vi bàn phím hay khả năng gửi form.
- **`label` đặt tên cho form control**, `fieldset`/`legend` cung cấp ngữ cảnh nhóm; `aria-describedby` là mô tả bổ sung, không thay nhãn.
- **Bảng dữ liệu** cần `caption`, `th`, `scope`; **ảnh** cần `alt` đúng mục đích và ngữ cảnh.
- **ARIA chỉ bổ sung khi cần**; tránh role thừa, tên đè nhãn nhìn thấy và trạng thái mâu thuẫn với HTML gốc.
- `hidden`, `display: none`, `aria-hidden` và các trạng thái CSS khác có thể làm khác biểu diễn trợ năng; **không để nút có thể focus nằm trong vùng bị ẩn khỏi cây**.
- **Cây trợ năng chính xác chưa đủ**: còn phải kiểm thử focus, bàn phím, nội dung, công nghệ hỗ trợ và khả năng hoạt động khi CSS/JS/mạng gặp lỗi.

**Tài liệu tham khảo:**

- [W3C – HTML Accessibility API Mappings (HTML-AAM)](https://www.w3.org/TR/html-aam-1.0/): quy tắc ánh xạ phần tử HTML tới API trợ năng.
- [W3C – ARIA in HTML](https://www.w3.org/TR/html-aria/): các vai trò ngầm định và giới hạn sử dụng ARIA trong HTML.
- [W3C – Accessible Name and Description Computation](https://www.w3.org/TR/accname-1.2/): quy tắc tính tên và mô tả trợ năng.
- [W3C WAI – Providing Accessible Names and Descriptions](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/): phương pháp đặt tên/mô tả cho điều khiển.
- [W3C WAI – Page Structure Tutorial](https://www.w3.org/WAI/tutorials/page-structure/): heading, landmark và cấu trúc trang.
- [W3C WAI – Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, nhóm và hướng dẫn form.
- [MDN – HTML: A good basis for accessibility](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility/HTML): lý do ưu tiên HTML ngữ nghĩa.
- [W3C – WCAG 2.2 Quick Reference](https://www.w3.org/WAI/WCAG22/quickref/): tiêu chí kiểm tra kết hợp cùng thực hành thủ công.
