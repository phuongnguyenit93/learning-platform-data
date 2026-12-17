# Kiểm tra bàn phím, focus và thứ tự đọc

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Thử một trang **chỉ bằng bàn phím** để kiểm tra có đi đến, kích hoạt, hoàn tất và thoát khỏi mọi chức năng quan trọng mà không cần chuột hay không.
- Phân biệt **keyboard focus**, **Tab order**, **thứ tự đọc** (*reading order*) và **thứ tự hiển thị bằng CSS**; biết vì sao chúng có thể khác nhau.
- Dùng đúng các phần tử HTML native như `<a href>`, `<button>`, `<input>`, `<select>`, `<details>/<summary>`, `<form>` thay vì cố tạo chức năng bàn phím cho `<div>`.
- Giải thích tác dụng của `tabindex` không có, `tabindex="0"`, `tabindex="-1"` và giá trị dương; nhận biết cách dùng gây thứ tự Tab khó hiểu.
- Kiểm tra focus indicator với `:focus`/`:focus-visible`, điều kiện tương phản, kích thước/độ dễ nhận thấy và nguy cơ focus bị che bởi header/footer cố định.
- Kiểm tra **skip link**, heading, landmark, label, bảng và danh sách để người dùng bàn phím và công nghệ hỗ trợ hiểu tài liệu theo một luồng có nghĩa.
- Phân biệt `hidden`, `disabled`, `inert`, `aria-hidden` và CSS `display:none`/`visibility:hidden`/`opacity:0` về khả năng focus, tương tác và nội dung được công nghệ hỗ trợ nhận thấy.
- Theo dõi focus khi mở/đóng dialog, hiển thị lỗi form, tải nội dung động và cập nhật DOM mà không gây **keyboard trap**, “mất” focus hoặc tự chuyển focus ngoài dự kiến.
- Biết dùng DevTools **Elements**, **Accessibility**, **Console** và kiểm thử thủ công với bàn phím/screen reader để tìm lỗi; hiểu rằng công cụ tự động **không chứng minh** toàn bộ hành vi đúng.
- Viết checklist, bảng quan sát, bài tập và tiêu chí nghiệm thu để trang HTML vẫn đọc, điều hướng và gửi form được khi CSS/JavaScript tải chậm hoặc lỗi.

Bài thuộc chương **Kiểm tra và gỡ lỗi**, trong module **WEB_HTML**. Module hướng đến tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận: cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, đa phương tiện; đồng thời giải thích cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để nội dung vẫn hữu ích khi mạng chậm hoặc tài nguyên lỗi. Trọng tâm ở đây không phải tạo một thiết kế đẹp để nhìn, mà là **kiểm chứng khả năng vận hành thực tế**.

> **Nguyên tắc cốt lõi:** **Thấy được bằng mắt**, **focus được bằng Tab**, **kích hoạt được bằng bàn phím** và **được đọc theo thứ tự dễ hiểu** là bốn yêu cầu liên quan nhưng **không đồng nhất**. Hãy kiểm tra từng yêu cầu bằng thao tác thật, không chỉ nhìn HTML hoặc một báo cáo tự động.

## 1. Bốn khái niệm rất dễ bị trộn lẫn

### 1.1. Keyboard focus là gì?

**Focus** cho biết phần tử nào đang là mục tiêu của thao tác bàn phím tại một thời điểm. Ví dụ khi con trỏ đang ở ô tìm kiếm, gõ chữ sẽ vào ô đó; khi focus nằm trên nút, nhấn `Enter` hoặc `Space` theo hành vi native có thể kích hoạt nút.

~~~html
<form action="/tim-kiem" method="get" role="search">
  <label for="keyword">Từ khóa</label>
  <input id="keyword" name="q" type="search">

  <button type="submit">Tìm bài học</button>
</form>
~~~

Trong trình duyệt, focus có thể di chuyển theo thứ tự:

~~~text
Input "Từ khóa"
     ↓ Tab
Button "Tìm bài học"
     ↓ Tab
Control focusable tiếp theo trong tài liệu
~~~

Mỗi phần tử có thể nhận focus theo nhiều cách: Tab/Shift+Tab, chuột, chạm, chương trình gọi `focus()` hoặc cơ chế trợ năng. **Không phải phần tử có thể nhận focus đều nằm trong chuỗi Tab thông thường**.

### 1.2. Tab order là gì?

**Thứ tự Tab** (*sequential focus navigation order*) là thứ tự các điểm focus khi người dùng di chuyển tuần tự bằng `Tab` và `Shift+Tab`. Với phần tử tương tác HTML native và không có cấu hình bất thường, thứ tự này thường đi theo **thứ tự tài liệu/DOM**.

Thứ tự Tab **không có nghĩa** mọi dòng văn bản sẽ nhận focus. Heading, đoạn văn, `<li>` hoặc `<td>` thông thường **không phải Tab stop** nếu không có chức năng tương tác.

### 1.3. Thứ tự đọc là gì?

**Thứ tự đọc** (*reading order*) là trình tự mà nội dung có thể được tiếp nhận với ý nghĩa chính xác: tiêu đề, mô tả, danh sách, bảng, hướng dẫn, điều khiển và kết quả. Trình đọc màn hình thường dùng ngữ nghĩa và cấu trúc DOM/Accessibility Tree để cung cấp các kiểu điều hướng như:

- Đọc nội dung liên tiếp.
- Chuyển qua heading hoặc landmark.
- Tìm link, form control, bảng hoặc vùng quan trọng.
- Dùng “virtual cursor” hay chế độ duyệt đặc thù của công nghệ hỗ trợ.

**Không đồng nhất** “nhấn Tab” với “screen reader đọc toàn bộ trang”. Tab chủ yếu đi qua thành phần focusable; screen reader còn có các lệnh đọc nội dung **không thể focus**. Cách công bố cuối cùng phụ thuộc browser, hệ điều hành, screen reader, chế độ sử dụng và ngôn ngữ.

### 1.4. Thứ tự nhìn thấy là gì?

**Thứ tự thị giác** là vị trí mà các phần tử được trình bày trên màn hình sau khi áp dụng CSS. CSS Grid, Flexbox, absolute positioning, responsive layout hoặc overlay có thể làm nội dung trông như nằm ở một thứ tự khác với DOM.

~~~text
DOM/source:         A → B → C
Tab bình thường:    A → B → C
CSS trình bày:      C   A   B

Người nhìn có thể tưởng thao tác nên đi C → A → B,
nhưng Tab vẫn đi A → B → C.
~~~

Đây là nguồn gây mất phương hướng phổ biến, nhất là khi focus nhảy qua lại giữa các cột hoặc đi “ngược” theo vị trí hình ảnh.

### 1.5. Tóm tắt nhanh

| Khái niệm | Thứ gì quyết định chủ yếu? | Phương pháp kiểm tra |
| --- | --- | --- |
| Focus hiện tại | Browser và hành vi tương tác; DOM API/JS khi có. | Focus ring, `document.activeElement`, DevTools. |
| Thứ tự Tab | Cấu trúc DOM, khả năng focus, `tabindex`, trạng thái ẩn/inert/disabled và quy tắc browser. | Tab/Shift+Tab qua toàn bộ chức năng. |
| Thứ tự đọc | Cấu trúc/quan hệ DOM, ngữ nghĩa HTML, Accessibility Tree và công nghệ hỗ trợ. | Đọc tuyến tính, heading/landmark, screen reader. |
| Thứ tự thị giác | CSS layout, positioning và kích thước viewport. | Nhìn giao diện ở nhiều breakpoint/zoom. |

**Mục tiêu không nhất thiết là mọi thứ có đúng một thứ tự tuyệt đối**, mà các trình tự liên quan đến hiểu và thao tác phải **có nghĩa, dự đoán được và không mâu thuẫn gây hại**.

## 2. Kiểm tra bàn phím: thử như người thực sự sử dụng

### 2.1. Vì sao chỉ kiểm tra bằng chuột là chưa đủ?

Người dùng có thể không cầm được chuột, không nhìn rõ vị trí con trỏ, dùng thiết bị thay thế bàn phím hoặc cần các phím chuẩn để thao tác. Một giao diện “click được” bằng chuột có thể **không**:

- Được Tab tới.
- Nhìn thấy focus.
- Kích hoạt được bằng Enter/Space.
- Thoát được khỏi menu, dialog hoặc widget.
- Cho phép đọc hướng dẫn và lỗi theo thứ tự có nghĩa.
- Hoạt động khi JavaScript không tải.

Đặc biệt các handler `onclick` đặt lên `<div>` không tự tạo keyboard semantics. WCAG **2.1.1 Keyboard** yêu cầu chức năng có thể vận hành bằng giao diện bàn phím (trừ ngoại lệ liên quan thao tác phụ thuộc đường di chuyển). Cần đánh giá **chức năng thực**, không chỉ đếm Tab stop.

### 2.2. Bảng phím cần thử

| Phím | Hành vi thường gặp | Ghi chú |
| --- | --- | --- |
| `Tab` | Di chuyển focus đến thành phần focusable tiếp theo. | Không phải cách screen reader đọc từng dòng. |
| `Shift+Tab` | Di chuyển focus theo chiều ngược lại. | Kiểm tra có quay lui hợp lý. |
| `Enter` | Kích hoạt link/button phù hợp; có thể submit form trong ngữ cảnh. | Hành vi phụ thuộc control và browser. |
| `Space` | Kích hoạt button/checkbox hoặc cuộn trang nếu không focus control thích hợp. | Không giả định link native được kích hoạt bằng Space. |
| `Escape` | Thường hủy/đóng dialog/menu hoặc chế độ tương tác theo thiết kế. | Không có nghĩa Esc đóng **mọi** component. |
| `Arrow keys` | Di chuyển lựa chọn trong radio group, select, tablist/menu widget tùy loại. | Không dùng Tab cho mọi item của widget phức tạp. |
| `Home`/`End` | Chuyển đầu/cuối trong input, listbox hoặc control hỗ trợ. | Có thể khác theo widget. |
| `PageUp`/`PageDown` | Cuộn hoặc điều hướng nội bộ ở control có hỗ trợ. | Tùy browser/OS. |
| `F6` và phím tắt trình đọc màn hình | Di chuyển giữa vùng/chế độ trong một số ứng dụng. | Không phải một phím chuẩn chung cho mọi trang. |

Trên macOS hoặc các cấu hình Safari/thiết lập hệ thống, `Tab` có thể không đi qua **mọi loại link** giống Windows; một số chế độ dùng `Option+Tab` hoặc cần bật thiết lập keyboard navigation. Trước khi kết luận site bị lỗi, kiểm tra cấu hình hệ điều hành/browser và thử cùng chức năng trên môi trường tham chiếu.

### 2.3. Quy trình kiểm tra từ đầu trang

1. Tải trang bằng URL trực tiếp, không click vào body trước.
2. Bắt đầu dùng bàn phím: nhấn `Tab` từng lần và **ghi chính xác phần tử đang focus**.
3. Quan sát focus indicator **có nhìn thấy rõ không**, có bị header/footer che không.
4. Nhấn `Shift+Tab` để đi ngược và kiểm tra có quay lại được không.
5. Với link: thử `Enter`; có tới đích hợp lệ không?
6. Với button: thử `Enter` và `Space` khi thích hợp.
7. Với form: nhập, chuyển field, chọn checkbox/radio/select, gửi và thử lỗi validation.
8. Với `<details>`: đóng/mở bằng keyboard và kiểm tra nội dung chỉ xuất hiện khi mở.
9. Với modal/menu: mở, đi trong component, đóng bằng cơ chế được hướng dẫn, rồi xác nhận focus không mất.
10. Với nội dung tải động: sau khi thêm/bỏ phần tử, focus và thứ tự Tab còn hợp lý không?
11. Tắt CSS/JS trong một môi trường kiểm thử: HTML cốt lõi còn dùng được không?
12. Thử các breakpoint, zoom và thiết lập text resize; những lớp sticky/overlay có che phần tử được focus không?

**Đừng chỉ thử Tab đến cuối trang.** Một link nằm trong chuỗi Tab nhưng **không mở được**, hoặc một modal có thể vào nhưng **không thoát được**, vẫn là vấn đề chức năng.

### 2.4. Khi focus “biến mất”

Nếu nhấn Tab mà không thấy outline:

- Có thể focus đang nằm trên phần tử ở ngoài viewport.
- CSS `outline: none` đã xóa focus ring.
- Một header/footer cố định che phần tử được focus.
- Phần tử có `opacity:0` nhưng vẫn nằm trong tab order.
- Trình duyệt vừa chuyển focus tới chrome/UI ngoài document.
- Shadow DOM hoặc iframe đang chứa focus, khiến Console ở document cha chỉ hiện host/frame.
- Script tự gọi `blur()` hoặc chuyển focus khi sự kiện chạy.
- Thiết lập keyboard navigation của browser đang khác kỳ vọng.

Đừng kết luận “không có focus” chỉ từ việc không thấy viền; hãy dùng DevTools, accessibility tree và kiểm tra khả năng kích hoạt.

## 3. HTML native tạo hành vi bàn phím đúng từ đầu

### 3.1. Link dùng để điều hướng

~~~html
<a href="/tai-lieu/html">Đọc tài liệu HTML</a>
~~~

Một `<a>` **có `href` hợp lệ** thường là điểm Tab, có ngữ nghĩa link và được kích hoạt bằng `Enter`. Nếu chỉ viết:

~~~html
<a>Đọc tài liệu HTML</a>
~~~

thì nó **không có hành vi điều hướng** hay tính focus mặc định như một hyperlink có `href`. Đừng dùng `href="#"` không có mục tiêu thực và gắn handler để giả lập mọi hành động.

### 3.2. Button dùng để thực hiện hành động

~~~html
<button type="button">Xem chi tiết</button>
~~~

Button native có vai trò, trạng thái và hành vi kích hoạt bàn phím phù hợp. Trong form, hãy ghi `type` rõ:

~~~html
<form action="/tim-kiem" method="get">
  <label for="query">Từ khóa</label>
  <input id="query" name="q" type="search" required>

  <button type="submit">Tìm kiếm</button>
  <button type="reset">Đặt lại</button>
</form>
~~~

Nút `type="submit"` gửi form native ngay cả khi JS tải lỗi, nếu backend cung cấp route. Nút `type="button"` **không tự submit**; nên dùng cho hành động khác có logic phù hợp.

### 3.3. Vì sao `<div onclick>` không là một nút?

~~~html
<!-- Ví dụ SAI về ngữ nghĩa và keyboard -->
<div onclick="showMore()">Xem chi tiết</div>
~~~

Một `div` thông thường không có vai trò button, không tự nằm trong tab order và không có hành vi Space/Enter như button.

Thêm:

~~~html
<!-- VẪN chưa đủ để có hành vi keyboard hoàn chỉnh -->
<div role="button" tabindex="0" onclick="showMore()">
  Xem chi tiết
</div>
~~~

sẽ thêm vai trò và khả năng focus, nhưng **không tự tạo** mọi hành vi kích hoạt bằng bàn phím, trạng thái disabled, focus styling hoặc cách quản lý sự kiện. Với chức năng bình thường, **dùng `<button type="button">`** là cách ít lỗi hơn.

### 3.4. Form control native

~~~html
<fieldset>
  <legend>Chọn định dạng</legend>

  <label>
    <input type="radio" name="format" value="html" checked>
    HTML
  </label>

  <label>
    <input type="radio" name="format" value="pdf">
    PDF
  </label>
</fieldset>
~~~

Một radio group cùng `name` có quy tắc keyboard và lựa chọn theo UA/OS. Người dùng thường Tab vào group, sau đó dùng phím mũi tên để đổi lựa chọn; **không kỳ vọng Tab sẽ dừng trên từng radio giống các button độc lập**.

Thực hành: thử Tab/Shift+Tab vào/ra group, ArrowLeft/ArrowRight hoặc ArrowUp/ArrowDown trong một môi trường phù hợp; kiểm tra trạng thái checked và label được công bố.

### 3.5. `<select>` và `<textarea>`

~~~html
<label for="level">Mức độ</label>
<select id="level" name="level">
  <option value="basic">Cơ bản</option>
  <option value="advanced">Nâng cao</option>
</select>

<label for="note">Ghi chú</label>
<textarea id="note" name="note"></textarea>
~~~

Select và textarea đã có hành vi bàn phím, nhãn và semantics. Bàn phím mở danh sách select có thể khác giữa macOS/Windows/desktop/mobile; thử theo nền tảng mục tiêu. Đừng tự bắt toàn bộ `keydown` để thay hành vi phím gốc nếu không có nhu cầu thực.

### 3.6. `<details>`/`<summary>` cho nội dung mở rộng

~~~html
<details>
  <summary>Cách điền biểu mẫu</summary>
  <p>Điền tên, chọn định dạng rồi nhấn “Gửi”.</p>
</details>
~~~

Đây là một mẫu tương tác khai báo không cần JavaScript: summary thường có thể focus và kích hoạt bằng các phím phù hợp, nội dung chỉ được hiển thị khi details mở. Khi đóng, các link/form control nằm trong nội dung bị ẩn **không nên còn trong Tab order**.

**Lưu ý:** cần kiểm tra trên browser/AT mục tiêu; không giả định mọi cấu hình có cùng cách công bố trạng thái expanded/collapsed.

## 4. `tabindex`: chỉ dùng khi thật sự cần

### 4.1. Không có `tabindex`: dùng hành vi native

~~~html
<a href="/gioi-thieu">Giới thiệu</a>
<button type="button">Xem chi tiết</button>
<input name="email" type="email">
~~~

Các phần tử này vốn có khả năng focus/Tab theo quy tắc HTML, không cần thêm `tabindex="0"`. Viết nhiều `tabindex` để “chắc ăn” thường chỉ tăng rủi ro sai.

### 4.2. `tabindex="0"`: thêm phần tử vào thứ tự Tab theo vị trí

~~~html
<div tabindex="0">
  Khối được thêm vào chuỗi Tab
</div>
~~~

Nó **có thể nhận focus**, nhưng **không tự trở thành nút, link hay component có keyboard interaction**. Chỉ đặt `tabindex="0"` trên một vùng tĩnh khi có lý do rõ về việc đọc/điều hướng; nếu bạn muốn một nút thì hãy dùng `button`.

### 4.3. `tabindex="-1"`: bỏ khỏi chuỗi Tab, vẫn có thể focus bằng script

~~~html
<main id="main-content" tabindex="-1">
  <h1>Bài học HTML</h1>
  <p>Nội dung quan trọng ở đây.</p>
</main>
~~~

`tabindex="-1"` thường **không đưa main vào chuỗi Tab**, nhưng cho phép tác giả tập trung focus tới `main` khi cần, chẳng hạn sau điều hướng trong một ứng dụng SPA hoặc xử lý skip link. Cần phân biệt:

- `Tab` tuần tự thường bỏ qua `main`.
- `main.focus()` có thể đưa focus đến main khi nó tồn tại, không ẩn/inert và được phép focus.
- `tabindex="-1"` **không tự chạy focus**.
- `tabindex="-1"` **không cấm** mọi cách tương tác/focus, vì nó khác `disabled` hoặc `inert`.

### 4.4. Giá trị dương làm Tab order khó hiểu

~~~html
<!-- Tránh pattern này trên trang bình thường -->
<a href="/a" tabindex="3">A</a>
<a href="/b" tabindex="1">B</a>
<a href="/c" tabindex="2">C</a>
~~~

Trình tự Tab có thể thành **B → C → A**, bỏ qua thứ tự nguồn và chưa chắc phù hợp thứ tự đọc. Khi thêm phần tử mới, tác giả phải quản lý toàn bộ số thứ tự, rất dễ hỏng.

Theo WAI-ARIA APG/MDN, nên ưu tiên **không có `tabindex` hoặc dùng 0 và -1 khi có lý do**; tránh `tabindex` dương. Giải pháp đúng thường là **sắp xếp DOM theo luồng thao tác có nghĩa**, không đánh số từng nút.

### 4.5. `tabindex="-1"` không biến vùng thành ẩn hoặc disabled

~~~html
<button id="special" type="button" tabindex="-1">
  Hành động đặc biệt
</button>
~~~

Nút này không nằm trong chuỗi Tab bình thường, nhưng vẫn có thể được focus bằng script và vẫn có thể được kích hoạt bằng con trỏ. Nếu đó là **chức năng duy nhất** và không có đường bàn phím thay thế hợp lệ, bạn đã gây vấn đề tiếp cận.

Ngược lại, `disabled` trên button thật làm nó không thể tương tác/submit theo quy tắc disabled, không chỉ thay Tab order. `inert` cho một vùng khác nữa; sẽ học ở mục sau.

### 4.6. Đừng dùng `tabindex` trên `<dialog>`

`<dialog>` có cơ chế focus của riêng nó khi mở, đặc biệt với `showModal()`. Hướng dẫn MDN khuyến cáo **không đặt `tabindex` trực tiếp lên dialog**. Hãy chọn focus đích bên trong dialog theo mẫu APG khi cần, thay vì giả định đặt `tabindex="0"` lên container dialog sẽ giải quyết focus management.

## 5. Thứ tự DOM, thứ tự đọc và thứ tự CSS

### 5.1. Ví dụ CSS Flexbox `order` gây lệch luồng

~~~html
<nav aria-label="Tài liệu">
  <div class="links">
    <a class="a" href="/a">Bước A: Chuẩn bị</a>
    <a class="b" href="/b">Bước B: Thực hiện</a>
    <a class="c" href="/c">Bước C: Kiểm tra</a>
  </div>
</nav>
~~~

~~~css
.links {
  display: flex;
}

.links .a { order: 3; }
.links .b { order: 1; }
.links .c { order: 2; }
~~~

DOM theo thứ tự A → B → C, nhưng giao diện có thể hiển thị **B → C → A**. Bàn phím sẽ thường đi A → B → C, nhìn như nhảy từ phải sang trái. Trình đọc màn hình cũng thường nhận thứ tự nguồn/ngữ nghĩa, không lấy CSS `order` làm thứ tự đọc mới.

**Cách sửa:** nếu bước B thực sự phải đứng trước A, sửa thứ tự **HTML/DOM** và bố cục cùng nhau; đừng chỉ dùng `order` hoặc `tabindex` dương để “chữa” một phía.

### 5.2. Grid, absolute positioning và responsive

Các kỹ thuật CSS như:

- `grid-template-areas`.
- `order` trên flex/grid items.
- `position: absolute` với `top`, `left`.
- Biến đổi `transform` hoặc UI kéo thả.
- Bố cục desktop nhiều cột rồi chuyển sang mobile.

có thể đổi vị trí **thị giác** mà không đổi DOM. Điều này **không tự động vi phạm** nếu có nhiều trình tự hợp lý, ví dụ hai vùng nội dung độc lập. Nó trở thành vấn đề khi các bước phụ thuộc nhau hoặc người dùng bàn phím nhìn thấy focus nhảy không theo luồng có nghĩa.

**Tiêu chí:** WCAG **1.3.2 Meaningful Sequence** yêu cầu có trình tự đọc xác định được bằng chương trình khi trình tự ảnh hưởng ý nghĩa; WCAG **2.4.3 Focus Order** yêu cầu thứ tự focus bảo toàn ý nghĩa và khả năng vận hành khi thứ tự ấy quan trọng.

### 5.3. Một quy trình có thứ tự đúng

~~~html
<section aria-labelledby="signup-heading">
  <h2 id="signup-heading">Đăng ký ba bước</h2>

  <ol>
    <li>
      <h3>Bước 1 — Nhập thông tin</h3>
      <p>Điền họ tên và email.</p>
    </li>

    <li>
      <h3>Bước 2 — Kiểm tra</h3>
      <p>Đọc lại thông tin trước khi gửi.</p>
    </li>

    <li>
      <h3>Bước 3 — Gửi yêu cầu</h3>
      <p>Nhấn nút “Gửi” để hệ thống xử lý.</p>
    </li>
  </ol>
</section>
~~~

`<ol>` cho biết các mục có thứ tự ý nghĩa; heading phân chia các bước. Khi thay CSS hoặc mất CSS, nguồn HTML vẫn thể hiện thứ tự 1 → 2 → 3.

Nếu quy trình còn có nhiều form control, hãy đặt chúng ngay trong bước liên quan thay vì để CSS kéo toàn bộ nút của bước 3 lên trước bước 1 nhưng DOM vẫn ở cuối.

### 5.4. Bảng dữ liệu không phải một layout bằng khoảng trắng

~~~html
<table>
  <caption>Trạng thái các bài học</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Trạng thái</th>
      <th scope="col">Thao tác</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Liên kết HTML</th>
      <td>Đã hoàn thành</td>
      <td><a href="/html/lien-ket">Đọc lại</a></td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>Đang học</td>
      <td><a href="/html/bieu-mau">Tiếp tục</a></td>
    </tr>
  </tbody>
</table>
~~~

Trình đọc màn hình có thể công bố quan hệ hàng/cột nhờ table semantics và `th scope`. Tab sẽ chủ yếu đi tới các link thao tác, **không dừng ở mỗi ô dữ liệu**. Đó là hành vi bình thường: **reading navigation trong bảng khác Tab order**.

Nếu bảng bị ép thành nhiều cột CSS tùy ý hoặc thứ tự DOM phá quan hệ row/column, việc đọc có thể khó hiểu dù visually đẹp.

### 5.5. Kiểm tra khi CSS bị tắt

Một cách nhanh để tìm lỗi luồng đọc là **tạm tắt stylesheet trong môi trường thử nghiệm**:

1. Giữ nguyên DOM/HTML.
2. Đọc tiêu đề, đoạn văn, danh sách và form từ trên xuống.
3. Xác định hướng dẫn có xuất hiện trước control mà nó giải thích không.
4. Kiểm tra các tiêu đề có thứ bậc đúng.
5. Đọc bảng theo hàng/cột, không dựa vào màu/vị trí.
6. Kiểm tra các link trong câu đã có văn bản có nghĩa chưa.

Tắt CSS là một phép thử hữu ích, nhưng **không thay** việc dùng screen reader và kiểm tra Accessibility Tree. Thứ tự đọc cuối còn phụ thuộc ngữ nghĩa browser/AT và các vùng động.

## 6. Focus phải nhìn thấy, không bị che và không gây nhầm lẫn

### 6.1. Focus indicator là thông tin thiết yếu

Nếu người dùng nhấn Tab nhưng không biết thao tác tiếp theo sẽ tác động tới phần tử nào, giao diện rất khó sử dụng. WCAG **2.4.7 Focus Visible (AA)** yêu cầu có chế độ vận hành cho phép thấy dấu focus khi tương tác bàn phím.

Một mẫu CSS đơn giản:

~~~css
a:focus-visible,
button:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible,
summary:focus-visible {
  outline: 3px solid #1d4ed8;
  outline-offset: 3px;
}
~~~

Chọn màu chỉ là **ví dụ**: phải kiểm tra tương phản của viền focus với màu nền thực tế. Trên nền xanh đậm, viền xanh có thể không đủ nhận thấy; có thể dùng viền hai màu hoặc kết hợp nền/box-shadow tùy thiết kế.

### 6.2. `:focus` và `:focus-visible`

- `:focus` khớp phần tử đang có focus, bất kể được focus bằng bàn phím/chuột/JS (theo điều kiện).
- `:focus-visible` khớp khi phần tử có focus **và** browser quyết định dấu focus nên được thể hiện theo heuristic; thường hữu ích cho trải nghiệm bàn phím.
- `:focus-within` khớp một phần tử khi **nó hoặc phần tử con** có focus, tiện để làm nổi bật nhóm field.

~~~css
form:focus-within {
  border-color: #1d4ed8;
}

/* Dấu focus trực tiếp vẫn cần đủ rõ */
:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

Đừng chỉ dùng `form:focus-within` rồi xóa toàn bộ outline của các input: viền form không chỉ ra chính xác input nào đang focus.

### 6.3. Tránh xóa outline

~~~css
/* Sai nếu không có dấu focus thay thế */
*:focus {
  outline: none;
}
~~~

Câu lệnh này có thể làm người dùng bàn phím “mù vị trí focus”. Đừng xóa outline chỉ vì thiết kế không thích viền mặc định. Nếu thay bằng thiết kế custom, **kiểm thử thật trên nền sáng/tối, zoom, high contrast/forced colors**.

### 6.4. Dấu focus bị sticky header che

~~~html
<header class="sticky-header">
  <nav aria-label="Điều hướng chính">...</nav>
</header>

<main id="main-content" tabindex="-1">
  <h1>Hướng dẫn</h1>
  <!-- Nhiều link và form control -->
</main>
~~~

~~~css
.sticky-header {
  position: sticky;
  top: 0;
  background: white;
  z-index: 10;
}

html {
  scroll-padding-top: 5rem;
}

[id] {
  scroll-margin-top: 5rem;
}
~~~

`scroll-padding-top`/`scroll-margin-top` có thể giúp browser cuộn tới phần tử, anchor/focus mà không để nó bị header che. **Giá trị 5rem chỉ minh họa**, cần đo chiều cao header thật, responsive/zoom, cơ chế scroll container và khả năng focus.

WCAG **2.4.11 Focus Not Obscured (Minimum), AA** yêu cầu thành phần được focus **không bị che hoàn toàn** bởi nội dung do tác giả tạo; để UX tốt, hãy cố gắng để nó nhìn thấy **toàn bộ**. WCAG 2.4.12 Enhanced (AAA) là yêu cầu cao hơn. Không suy “viền còn một pixel” là trải nghiệm tốt.

### 6.5. Focus và cuộn trang

Browser thường cố đưa phần tử được focus vào viewport, nhưng sticky overlay, container cuộn nội bộ, animation hoặc một script gọi `focus({preventScroll:true})` có thể làm nó ở ngoài tầm nhìn.

~~~js
const heading = document.getElementById("main-heading");

if (heading) {
  heading.focus();
}
~~~

Muốn `focus()` tác dụng lên heading tĩnh, nó cần là target focus được phép, chẳng hạn `tabindex="-1"`. Trong các luồng có chuyển focus theo yêu cầu người dùng, để browser cuộn tự nhiên thường tốt hơn **cố chặn scroll mọi lúc**. Khi dùng `preventScroll`, phải có chiến lược hiển thị focus phù hợp.

### 6.6. Các mức WCAG có liên quan

| Tiêu chí | Mức trong WCAG 2.2 | Điều cần kiểm |
| --- | --- | --- |
| `2.1.1 Keyboard` | A | Chức năng thao tác được bằng bàn phím, ngoại lệ rất cụ thể. |
| `2.1.2 No Keyboard Trap` | A | Không bị kẹt trong widget; có cách thoát bằng bàn phím. |
| `1.3.2 Meaningful Sequence` | A | Trình tự đọc mang ý nghĩa xác định được bằng chương trình. |
| `2.4.1 Bypass Blocks` | A | Có phương thức bỏ qua các khối lặp lại. |
| `2.4.3 Focus Order` | A | Thứ tự focus bảo toàn ý nghĩa và khả năng vận hành. |
| `2.4.7 Focus Visible` | AA | Có dấu nhận biết focus theo bàn phím. |
| `2.4.11 Focus Not Obscured (Minimum)` | AA | Thành phần được focus không bị nội dung tác giả che hoàn toàn. |
| `2.4.12 Focus Not Obscured (Enhanced)` | AAA | Thành phần được focus không bị che một phần bởi nội dung tác giả, theo tiêu chí. |
| `2.4.13 Focus Appearance` | AAA | Có tiêu chí chi tiết hơn về dấu focus. |

Mức tuân thủ **không thể kết luận chỉ từ một đoạn CSS**: phải kiểm tra **giao diện kết xuất trong những trạng thái và chế độ tương tác thực**, kể cả overlay, viewport hẹp, zoom và lỗi tài nguyên.

## 7. Skip link, landmark và điều hướng trên trang dài

### 7.1. Vấn đề: phải Tab qua điều hướng lặp lại

Một trang học có logo, 15 liên kết menu, breadcrumb, nút tài khoản và nhiều control trước nội dung chính. Người dùng bàn phím có thể phải đi qua tất cả những mục này **ở mỗi trang**, dù chỉ muốn đọc bài.

WCAG **2.4.1 Bypass Blocks (A)** yêu cầu có cơ chế bỏ qua các khối lặp lại trên nhiều trang. Một giải pháp HTML đơn giản là **skip link** đặt ngay đầu body.

~~~html
<body>
  <a class="skip-link" href="#main-content">
    Bỏ qua điều hướng, đến nội dung chính
  </a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/html">HTML</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main id="main-content" tabindex="-1">
    <h1>Giới thiệu HTML</h1>
    <p>Nội dung của bài học bắt đầu ở đây.</p>
  </main>
</body>
~~~

`href="#main-content"` tạo liên kết trong tài liệu. `main` có ID tương ứng; `tabindex="-1"` cho phép nơi đến nhận focus theo cơ chế phù hợp, nhưng **không biến main thành một Tab stop mới trong luồng thông thường**.

### 7.2. CSS chỉ ẩn skip link khi chưa focus

~~~css
.skip-link {
  position: absolute;
  top: -10rem;
  left: 1rem;
  z-index: 1000;
  padding: 0.6rem 1rem;
  background: white;
  color: black;
  border: 2px solid black;
}

.skip-link:focus,
.skip-link:focus-visible {
  top: 1rem;
}
~~~

Ở lần Tab đầu, skip link được hiển thị đủ rõ; nhấn Enter sẽ đưa người dùng đến nội dung chính. **Không dùng `display:none` hoặc `hidden` trên chính skip link khi chưa focus**, vì nó có thể bị loại khỏi Tab order và không cách nào focus để hiện lại.

Nếu CSS tải lỗi, skip link ở đầu HTML sẽ được hiển thị bằng kiểu mặc định và vẫn sử dụng được.

### 7.3. Kiểm thử skip link

1. Tải trang từ đầu, không dùng chuột.
2. Nhấn Tab lần đầu; kiểm tra skip link có xuất hiện không.
3. Nhấn Enter; viewport và focus có chuyển tới nội dung chính đúng như mong đợi không?
4. Nhấn Tab tiếp: đi tới phần tử tương tác tiếp theo trong main hay lại quay về đầu menu?
5. Thử khi có sticky header, ở zoom lớn và viewport hẹp.
6. Tắt JS rồi thử lại.
7. Nếu trang dùng client-side routing, thử sau mỗi lần route thay đổi: có cơ chế tương đương dẫn focus tới heading/`main` mới không?

**Hành vi chuyển focus tới fragment target có thể khác theo browser/AT**; kiểm tra thực thay vì chỉ nhìn URL hash đổi. Nếu ứng dụng tự điều hướng SPA, cần quản lý focus khi chuyển trang vì browser không tự tạo navigation document mới.

### 7.4. Landmark và heading bổ sung cho Tab

~~~html
<header>
  <nav aria-label="Điều hướng chính">...</nav>
</header>

<main id="main-content">
  <h1>Biểu mẫu HTML</h1>

  <section aria-labelledby="syntax-title">
    <h2 id="syntax-title">Cú pháp</h2>
    <p>...</p>
  </section>
</main>

<footer>...</footer>
~~~

Landmark giúp screen reader chuyển nhanh đến khu vực; heading giúp duyệt cấu trúc nội dung. **Chúng không tự trở thành một điểm Tab**. Đừng thêm `tabindex="0"` lên mọi `h2` hoặc `section` chỉ để “screen reader đọc được”: screen reader có cơ chế đọc/điều hướng riêng.

### 7.5. Cẩn trọng với nhiều `<nav>`

Khi có điều hướng chính và điều hướng phụ, nên đặt accessible name khác nhau:

~~~html
<nav aria-label="Điều hướng chính">
  ...
</nav>

<nav aria-label="Bài học liên quan">
  ...
</nav>
~~~

Để nhãn không lệch với nội dung thật, đặt tên rõ. Điều này tăng khả năng định hướng bằng landmark, nhưng không thay yêu cầu từng link có tên có nghĩa và có thể dùng bằng bàn phím.

## 8. Ẩn, vô hiệu hóa và inert: khác nhau khi kiểm tra focus

### 8.1. Bảng phân biệt

| Kỹ thuật | Mục tiêu | Trạng thái Tab/focus bình thường | Lưu ý quan trọng |
| --- | --- | --- | --- |
| `hidden` trên element | Không trình bày nội dung hiện tại. | Thường không focus khi thực sự bị hidden. | `hidden="until-found"` có hành vi đặc biệt; không dùng suy rộng. |
| CSS `display:none` | Không tham gia layout/display. | Hậu duệ không Tab bình thường. | Được loại khỏi Accessibility Tree trong trường hợp thường gặp. |
| CSS `visibility:hidden` | Ẩn nhìn thấy theo quy tắc CSS. | Thường không focus như nội dung hiển thị. | Cần xét giá trị kế thừa/ghi đè ở hậu duệ. |
| CSS `opacity:0` | Trong suốt thị giác. | **Vẫn có thể focus và click**. | Nguy cơ “focus vô hình” và click đè. |
| `disabled` trên control hỗ trợ | Không cho tương tác với control. | Thường không focus, không gửi form. | `disabled="false"` vẫn bật vì boolean attribute. |
| `inert` trên container | Vô hiệu tương tác của subtree. | Hậu duệ bị loại khỏi focus và Accessibility Tree. | Có thể vẫn nhìn thấy nếu không ẩn bằng CSS; cần chỉ dấu rõ. |
| `aria-hidden="true"` | Ẩn nội dung khỏi Accessibility Tree. | **Không tự ngăn keyboard focus**. | Không đặt lên vùng chứa control còn focusable. |
| `aria-disabled="true"` | Công bố trạng thái disabled cho AT. | Có thể **vẫn nằm trong Tab order**. | Không tự ngăn click/submit; phải triển khai hành vi thích hợp. |
| `tabindex="-1"` | Loại khỏi Tab order tuần tự. | Có thể focus bằng script. | Không phải disabled, hidden hay kiểm soát quyền. |

Tùy Browser/Accessibility API có ngoại lệ và hành vi nâng cao; bảng là khung giúp xác định **chỗ cần kiểm thử**, không thay đặc tả của từng control.

### 8.2. Một phần tử vô hình vẫn có thể giữ focus

~~~html
<a class="invisible-link" href="/tai-lieu">
  Mở tài liệu
</a>
~~~

~~~css
.invisible-link {
  opacity: 0;
}
~~~

Link vẫn có thể nằm trong Tab order. Người dùng Tab tới nhưng không thấy gì, gây khó hiểu. Nếu link phải xuất hiện khi focus, dùng **mẫu visually hidden until focus** đúng cách hoặc skip link như mục 7; nếu không còn dùng, đừng để nó là điểm Tab vô hình.

**Đừng dùng `opacity:0` như giải pháp “đóng menu” nếu các link trong menu vẫn focusable.**

### 8.3. `aria-hidden="true"` không thay `inert`

~~~html
<!-- Lỗi: control còn có thể focus nhưng nội dung bị ẩn khỏi AT -->
<div aria-hidden="true">
  <button type="button">Lưu thay đổi</button>
</div>
~~~

`aria-hidden` không tạo luật keyboard focus. Người dùng có thể Tab tới một button mà công nghệ hỗ trợ không có tên/role được phơi bày đúng. **Không đặt `aria-hidden="true"` trên một phần tử focusable hoặc ancestor của các control tương tác còn hoạt động**.

Nếu muốn một vùng thực sự không thể tương tác trong một trạng thái ứng dụng, cân nhắc `inert`:

~~~html
<section id="inactive-pane" inert>
  <h2>Phần chưa sẵn sàng</h2>
  <button type="button">Tiếp tục</button>
</section>
~~~

`inert` làm vùng con không thể focus/nhận click và loại khỏi Accessibility Tree theo mô hình hiện đại, nhưng **không tự gắn kiểu trực quan “bị khóa”**. Cần cho người dùng thấy lý do và đường tiếp tục nếu tính năng này quan trọng; không nên khóa cả trang mà không có cách giải phóng.

### 8.4. `disabled` và `aria-disabled`

~~~html
<button type="submit" disabled>
  Gửi yêu cầu
</button>
~~~

Button native disabled có hành vi thực. Ngược lại:

~~~html
<button type="button" aria-disabled="true">
  Gửi yêu cầu
</button>
~~~

Nút này vẫn là một button native có thể focus, và **không tự bị chặn kích hoạt** chỉ vì có ARIA. Nếu trạng thái `aria-disabled` được dùng trong widget theo hướng dẫn cụ thể, tác giả phải ngăn thao tác ngoài ý muốn, đồng bộ UI/state và cung cấp thông tin lý do.

Trong phần lớn form HTML đơn giản, ưu tiên `disabled` đúng quy tắc. Nhưng cũng nhớ disabled control thường bị bỏ khỏi Tab order; nếu người dùng cần nghe lý do, một đoạn văn giải thích cạnh control là cần thiết.

### 8.5. Vùng được “ẩn bằng CSS” có thể gây lỗi validation

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>

  <!-- Sai về trải nghiệm: bắt buộc nhưng không nhìn thấy/sửa được -->
  <input
    id="email"
    name="email"
    type="email"
    required
    style="display:none">

  <button type="submit">Gửi</button>
</form>
~~~

CSS `display:none` không biến text/email input thành `type="hidden"` và không nhất thiết loại nó khỏi constraint validation. Người dùng có thể gặp lỗi form nhưng không có control hiển thị để sửa.

Cần thiết kế luồng điều kiện rõ: nếu field không cần trong bước này, xử lý trạng thái/validation phù hợp **cả ở server** và UI; đừng để một trường bắt buộc không thể thao tác được.

### 8.6. Nội dung visually hidden cho screen reader khác nội dung hidden khỏi mọi người

Đôi khi một nhãn bổ sung cần được công nghệ hỗ trợ đọc nhưng không cần hiển thị đầy đủ:

~~~html
<button type="button">
  <span aria-hidden="true">★</span>
  <span class="visually-hidden">Thêm vào danh sách yêu thích</span>
</button>
~~~

~~~css
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
~~~

Mẫu này chỉ minh họa một kỹ thuật visually hidden thường được dùng. Nếu nút có một tên hiển thị đọc được, hãy ưu tiên dùng **văn bản nhìn thấy**; không giấu toàn bộ chức năng. Không đặt `display:none` hoặc `aria-hidden=true` lên chính phần nhãn cần screen reader đọc.

## 9. Dialog, disclosure và keyboard trap

### 9.1. Keyboard trap là gì?

**Keyboard trap** xảy ra khi người dùng chuyển focus vào một thành phần rồi **không thể rời khỏi bằng bàn phím**, hoặc không biết cách thoát nếu dùng tổ hợp phím bất thường. WCAG **2.1.2 No Keyboard Trap (A)** yêu cầu có thể thoát theo phương thức bàn phím phù hợp.

Cần phân biệt:

- **Modal đúng chuẩn** giữ focus bên trong khi đang mở, cho phép đóng qua `Escape` hoặc nút thích hợp; đây **không phải lỗi trap** nếu có cách thoát hợp lệ.
- Một vùng code editor có Tab để thụt lề có thể cần phím thoát khác; phải **hướng dẫn rõ**.
- Một menu tự viết cứ bắt Tab quay vòng nhưng không có đóng/khôi phục focus là lỗi.
- Một dialog có vẻ đóng nhưng focus vẫn mắc ở một phần tử `display:none` hoặc bị xóa có thể khiến người dùng mất phương hướng.

### 9.2. Ưu tiên `<details>` khi chỉ cần mở/đóng nội dung

~~~html
<details>
  <summary>Xem hướng dẫn nhập email</summary>
  <p>Sử dụng địa chỉ email bạn thường truy cập.</p>
</details>
~~~

Đây là cách đơn giản để tránh tự viết menu/disclosure chỉ vì muốn mở một đoạn hướng dẫn. Khi JS không tải, chức năng vẫn có.

### 9.3. Khi thực sự cần modal, dùng `<dialog>` và `showModal()`

~~~html
<button id="open-help" type="button">
  Mở hướng dẫn
</button>

<dialog id="help-dialog" aria-labelledby="help-heading">
  <h2 id="help-heading">Hướng dẫn thao tác</h2>

  <p>
    Dùng Tab để tới trường nhập, nhập dữ liệu,
    rồi nhấn nút gửi. Nhấn Escape để đóng
    hộp thoại này.
  </p>

  <form method="dialog">
    <button type="submit">Đóng hướng dẫn</button>
  </form>
</dialog>
~~~

JavaScript tăng cường:

~~~js
const trigger = document.getElementById("open-help");
const dialog = document.getElementById("help-dialog");

if (trigger && dialog && typeof dialog.showModal === "function") {
  trigger.addEventListener("click", () => {
    dialog.showModal();
  });

  dialog.addEventListener("close", () => {
    if (trigger.isConnected && !trigger.disabled) {
      trigger.focus();
    }
  });
}
~~~

Khi `showModal()` hoạt động, browser quản lý modal, làm nội dung bên ngoài inert theo cơ chế dialog, thiết lập focus vào dialog/nội dung phù hợp và giới hạn Tab trong modal. `Escape` thường tạo yêu cầu hủy/đóng nếu không bị handler ngăn cản. `<form method="dialog">` tạo nút đóng native trong dialog.

**Cảnh báo về progressive enhancement:** trong ví dụ này, nút “Mở hướng dẫn” phụ thuộc JS; nếu hướng dẫn **là nội dung bắt buộc**, bạn phải có bản HTML đọc được không JS (chẳng hạn một `<details>` hoặc link đến mục hướng dẫn thường), hoặc chỉ hiện nút mở modal khi code đã sẵn sàng.

### 9.4. Một mẫu dialog có fallback

~~~html
<p>
  <a href="#help-content">
    Đọc hướng dẫn đầy đủ
  </a>
</p>

<section id="help-content" aria-labelledby="help-full-title">
  <h2 id="help-full-title">Hướng dẫn đầy đủ</h2>
  <p>
    Điền tên, xác nhận lựa chọn và gửi yêu cầu.
  </p>
</section>

<button id="open-quick-help" type="button" hidden>
  Mở hướng dẫn nhanh
</button>

<dialog id="quick-help" aria-labelledby="quick-help-title">
  <h2 id="quick-help-title">Hướng dẫn nhanh</h2>
  <p>Điền tên và nhấn Gửi.</p>
  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>
~~~

Chỉ khi JS chạy và có `showModal()`, script mới bỏ `hidden` trên nút “Mở hướng dẫn nhanh”, thêm listener. Link `#help-content` vẫn làm việc không cần script, vì nội dung đầy đủ ở trong HTML thường.

### 9.5. Những điều cần kiểm tra khi mở/đóng dialog

1. Người dùng có thể **mở** dialog bằng bàn phím từ trigger?
2. Khi dialog mở, focus có đi **vào nội dung dialog** hợp lý?
3. Tab/Shift+Tab có ở lại dialog khi modal đang mở?
4. Có nút đóng dùng được bằng Enter/Space?
5. Escape có đóng khi đúng theo thiết kế?
6. Nội dung phía sau có thật sự không tương tác khi modal mở?
7. Khi đóng, focus có quay về trigger (hoặc đích hợp lý nếu trigger đã bị xóa)?
8. Dialog có accessible name qua heading/`aria-labelledby`?
9. Nếu dialog chứa nội dung dài, việc focus ngay một nút ở cuối có làm người dùng bỏ qua hướng dẫn đầu không?
10. Khi mở hai dialog liên tiếp hoặc đóng do submit, focus có được phục hồi nhất quán?

Theo WAI-ARIA APG, initial focus nên phù hợp nội dung. Với dialog có nhiều đoạn/bảng/danh sách, có thể focus heading hoặc một đoạn `tabindex="-1"` đầu dialog; với hành động nguy hiểm khó hoàn tác, lựa chọn focus ban đầu có thể ưu tiên hành động ít gây hại.

### 9.6. `role="dialog"` hoặc `aria-modal="true"` không tự tạo modal

~~~html
<!-- SAI nếu tưởng ARIA tự xử lý focus -->
<div role="dialog" aria-modal="true">
  <h2>Xác nhận</h2>
  <button type="button">Đóng</button>
</div>
~~~

Chỉ thêm role/ARIA không tự tạo backdrop, inert outside, Tab confinement hay Escape. **ARIA mô tả**, còn hành vi phải do native element hoặc code đúng thực hiện.

Khi có thể, dùng `<dialog>` thay vì tự cài focus trap bằng nhiều listener dễ lỗi.

### 9.7. Popover không mặc nhiên là modal

Một vùng `popover` hay menu nổi có thể là **non-modal**, cho phép Tab ra ngoài. Đừng giả định mọi popover sẽ giữ focus trong một vòng như `showModal()` của dialog.

Khi chọn popover/disclosure/menu, hãy xác định đúng interaction pattern rồi thử các phím yêu cầu của nó, không áp “Esc + Tab cycle” giống nhau cho mọi component.

## 10. Biểu mẫu: focus, nhãn và thông báo lỗi

### 10.1. Nhãn tốt giúp công nghệ hỗ trợ công bố focus có nghĩa

~~~html
<form action="/dang-ky" method="post">
  <label for="full-name">Họ và tên</label>
  <input
    id="full-name"
    name="full_name"
    autocomplete="name"
    required>

  <label for="email">Email liên hệ</label>
  <p id="email-help">
    Chúng tôi sẽ gửi xác nhận đến địa chỉ này.
  </p>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    aria-describedby="email-help"
    required>

  <button type="submit">Đăng ký</button>
</form>
~~~

Khi focus vào input, screen reader cần nhận được **tên** và khi phù hợp là mô tả/trạng thái. `placeholder` không thay label hiển thị; nó có thể biến mất khi người dùng nhập và có tương phản thấp.

### 10.2. Native constraint validation và focus

Nếu form có `required`/`type="email"`, browser có thể thông báo input sai và chuyển focus tới control cần sửa trong luồng submit tương tác. Hành vi chi tiết tùy UA.

Nhưng nếu input sai bị `display:none`, hoặc tác giả đã ẩn cả section mà không xử lý ràng buộc, browser có thể không có điểm focus hợp lệ để chỉ lỗi cho người dùng. Điều đó làm form khó sửa.

**Server vẫn phải kiểm tra dữ liệu**, kể cả khi browser thông báo form hợp lệ.

### 10.3. Thông báo lỗi server-rendered

~~~html
<main>
  <h1>Kiểm tra lại thông tin đăng ký</h1>

  <section aria-labelledby="error-summary-title">
    <h2 id="error-summary-title">Có lỗi cần sửa</h2>
    <p>
      <a href="#email-retry">
        Email: hãy nhập địa chỉ hợp lệ.
      </a>
    </p>
  </section>

  <form action="/dang-ky" method="post">
    <label for="email-retry">Email liên hệ</label>
    <p id="email-hint">
      Ví dụ: ten@example.org
    </p>
    <p id="email-error">
      Vui lòng nhập địa chỉ email hợp lệ.
    </p>

    <input
      id="email-retry"
      name="email"
      type="email"
      value="email-khong-hop-le"
      aria-invalid="true"
      aria-describedby="email-hint email-error"
      required>

    <button type="submit">Gửi lại</button>
  </form>
</main>
~~~

Bản này chỉ minh họa HTML phản hồi. Trong ứng dụng thật, giá trị người dùng đã nhập cần **escape theo ngữ cảnh** khi render lại, đồng thời backend xử lý request. Link tóm tắt lỗi giúp người dùng đi đến field. `aria-invalid="true"` phù hợp khi đã xác định lỗi, không nên mặc định áp lên mọi field ngay trước khi người dùng thao tác.

### 10.4. Khi thêm lỗi bằng JavaScript

Nếu server-side navigation được thay bằng một luồng SPA:

- Chèn phần tóm tắt lỗi **trước form** hoặc nơi dễ tìm.
- Cung cấp văn bản lỗi cụ thể, không chỉ border đỏ.
- Dùng `aria-describedby` để nối input với giải thích.
- Sau hành động submit thất bại, có thể chuyển focus tới **heading/tóm tắt lỗi** hoặc field lỗi đầu tiên theo chiến lược nhất quán; tránh focus nhảy mỗi khi người dùng gõ.
- Nếu đặt focus vào heading tĩnh, dùng `tabindex="-1"` cho heading đó.
- Nếu thông báo được thêm mà không chuyển focus, cần kiểm tra cơ chế công bố cập nhật thích hợp (ví dụ live region có kiểm soát), không giả định screen reader tự đọc.

### 10.5. Ví dụ chuyển focus khi submit lỗi ở client

~~~html
<h2 id="error-heading" tabindex="-1" hidden>
  Vui lòng kiểm tra thông tin
</h2>
<form id="feedback-form" action="/phan-hoi" method="post">
  <label for="feedback">Nội dung</label>
  <textarea id="feedback" name="feedback" required></textarea>
  <button type="submit">Gửi phản hồi</button>
</form>
~~~

~~~js
const form = document.getElementById("feedback-form");
const heading = document.getElementById("error-heading");

if (form && heading) {
  form.addEventListener("submit", (event) => {
    const field = document.getElementById("feedback");

    // Chỉ minh họa một quy tắc UX bổ sung:
    // yêu cầu nội dung không chỉ là khoảng trắng.
    if (field && field.value.trim() === "") {
      event.preventDefault();
      heading.hidden = false;
      heading.textContent = "Vui lòng nhập nội dung phản hồi.";
      heading.focus();
    }
  });
}
~~~

Native `required` có thể chặn submit **trước khi submit event chạy** nếu textarea hoàn toàn trống. Để thử riêng quy tắc trim, nhập toàn khoảng trắng: native required có thể chấp nhận, còn mã tăng cường sẽ phát hiện. **Server phải kiểm tra cùng quy tắc** và trả phản hồi lỗi dễ dùng khi JS không có.

**Không chuyển focus đến một heading còn `hidden`**; trong mẫu, thuộc tính được bỏ trước khi gọi `focus()`.

### 10.6. Không giành focus khi người dùng đang nhập

Những hành vi nên tránh:

- Tự chạy `input.focus()` trên mỗi lần state thay đổi.
- Dùng `autofocus` nhiều chỗ hoặc trên dialog không hiểu initial focus.
- Sau khi fetch dữ liệu, tự focus nút mới và cắt ngang quá trình nhập.
- Thay subtree chứa input bằng `innerHTML` khiến mất con trỏ và giá trị.
- Khi validation, lặp gọi `reportValidity()` ở mỗi ký tự đến mức popup gây nhiễu.

Tốt hơn: **chỉ chuyển focus khi có sự kiện workflow rõ**, như người dùng mở modal, chuyển route, gửi form bị lỗi hoặc đóng một vùng giao diện.

## 11. Khi DOM cập nhật động: giữ focus và thứ tự đọc ổn định

### 11.1. Thêm nội dung không có nghĩa tự đọc to

Giả sử người dùng nhấn “Xem thêm”, ứng dụng thêm kết quả:

~~~html
<button id="load-more" type="button">
  Xem thêm bài học
</button>

<ul id="lesson-list">
  <li><a href="/html/co-ban">HTML cơ bản</a></li>
</ul>
~~~

Việc JS thêm `<li>` vào DOM không bảo đảm screen reader sẽ công bố ngay phần mới. Nếu cần thông báo ngắn, cân nhắc live region được kiểm thử; nếu cần đọc toàn danh sách, người dùng vẫn nên có điều khiển để chủ động điều hướng.

### 11.2. Thông báo trạng thái ngắn

~~~html
<p id="result-status" role="status"></p>
~~~

~~~js
const status = document.getElementById("result-status");
const list = document.getElementById("lesson-list");

function appendLesson(title, href) {
  if (!list || !status) return;

  const item = document.createElement("li");
  const link = document.createElement("a");
  link.textContent = title;
  link.href = href;

  item.append(link);
  list.append(item);

  status.textContent = "Đã thêm một bài học vào danh sách.";
}
~~~

`role="status"` là một live region có mục tiêu công bố thông tin **không làm gián đoạn quá mức**. Khi thêm hàng chục mục, không nên đặt live region lên toàn bộ danh sách rồi gây đọc dồn. Trạng thái phải nói điều **đã thực sự xảy ra**, không báo “đã tải xong” trước khi dữ liệu được nhận.

**Lưu ý:** URL `href` trong ví dụ phải đến từ nguồn đáng tin hoặc được validate theo chính sách; `textContent` an toàn hơn `innerHTML` cho nhãn từ dữ liệu. Không dùng một helper đơn giản làm thay logic dữ liệu/bảo mật thật.

### 11.3. Sau khi bấm “Xem thêm”, focus đi đâu?

Có nhiều thiết kế hợp lệ, tùy người dùng mong muốn:

- Giữ focus trên nút để người dùng tiếp tục tải thêm; thông báo ngắn cho biết kết quả vừa thêm.
- Nếu người dùng yêu cầu **mở một vùng mới để làm việc**, chuyển focus tới heading đầu vùng với `tabindex="-1"` và cho phép tiếp tục Tab trong vùng.
- Nếu nút vừa bấm **biến mất** (ví dụ “Xong”), chuyển focus tới phần tử logic tiếp theo, không để focus rơi về body bất ngờ.
- Khi một danh sách được lọc, không xóa node đang được focus trước khi quyết định vị trí tiếp theo.

**Không có quy tắc “mỗi lần thêm nội dung là focus mục mới nhất”.** Điều đó có thể cắt ngang việc đọc hoặc thao tác liên tục.

### 11.4. Hydration và DOM replacement

Một ứng dụng SSR đã trả HTML với form có thể bắt đầu nhận input **trước khi JavaScript tải xong**. Nếu khi hydration mã JS xóa và tạo lại toàn bộ form, người dùng có thể mất:

- Focus.
- Nội dung vừa nhập.
- Vị trí caret/selection.
- Trạng thái checkbox/select hiện tại.
- Điểm đọc của công nghệ hỗ trợ.

Vì vậy, ưu tiên **giữ node và trạng thái hiện tại**, hạn chế thay subtree không cần thiết và test trên mạng chậm nơi người dùng có thể thao tác trước khi JS sẵn sàng.

### 11.5. Focus và route trong Single Page Application

Khi browser điều hướng sang tài liệu mới theo link thường, nó có các cơ chế điều hướng, lịch sử và điểm bắt đầu đọc. Nhưng với SPA chỉ đổi nội dung trong `<main>`, focus có thể vẫn nằm trên nút điều hướng cũ.

Một chiến lược hợp lý khi người dùng chủ động chuyển route:

1. Cập nhật nội dung chính và `document.title` phù hợp.
2. Tạo/giữ `<h1>` biểu thị màn hình mới.
3. Chuyển focus tới heading mới có `tabindex="-1"` **sau khi nó tồn tại**.
4. Đảm bảo focus indicator và vị trí cuộn không bị header che.
5. Kiểm tra Tab tiếp theo đi tới control hợp lý.
6. Không tự di chuyển focus khi dữ liệu nền đổi mà người dùng không đổi màn hình.

Chi tiết cần kiểm thử với router/framework thật; đây là **nguyên tắc**, không phải quy tắc API duy nhất.

## 12. Widget phức tạp, iframe và các giới hạn của Tab

### 12.1. Không phải mọi mục trong widget là một Tab stop riêng

Một **tablist** theo ARIA APG thường có mô hình:

- Tab đi vào **một** tab đang hoạt động trong nhóm.
- ArrowLeft/ArrowRight (hoặc phím phù hợp theo orientation) chuyển giữa các tab.
- Enter/Space có thể kích hoạt trong một số mẫu manual activation.
- Tab tiếp theo đi tới panel/điều khiển phù hợp.

Đó là kỹ thuật **roving tabindex** hoặc `aria-activedescendant` trong widget phức tạp. **Không áp dụng nó cho mọi `<nav>` link hoặc mọi danh sách**: menu điều hướng bình thường đã có thể dùng link native và Tab.

### 12.2. Roving tabindex cần logic chính xác

Một mẫu khái niệm có ba button trong một widget:

~~~html
<div role="tablist" aria-label="Nội dung khóa học">
  <button
    id="tab-a"
    type="button"
    role="tab"
    aria-selected="true"
    aria-controls="panel-a"
    tabindex="0">
    Giới thiệu
  </button>

  <button
    id="tab-b"
    type="button"
    role="tab"
    aria-selected="false"
    aria-controls="panel-b"
    tabindex="-1">
    Nội dung
  </button>
</div>
~~~

Đoạn này **chỉ là skeleton semantics**, chưa phải widget đầy đủ. Muốn chạy đúng, phải có `tabpanel` tương ứng, JS đồng bộ `aria-selected`, `tabindex`, focus, trạng thái panel, keyboard arrow/activation theo pattern. Vì thế với bài học HTML cơ bản, nếu không thực sự cần tablist, **dùng heading và link thông thường** sẽ an toàn, đơn giản hơn.

### 12.3. Iframe là một điểm chuyển ngữ cảnh

~~~html
<iframe
  src="/video/gioi-thieu"
  title="Video giới thiệu HTML"
  loading="lazy">
</iframe>
~~~

Iframe có thể tham gia focus navigation, và nội dung bên trong là một **browsing context riêng**. Người dùng có thể Tab vào player/nội dung trong iframe rồi tiếp tục Tab ra theo browser và khả năng focus của nội dung. Nếu iframe chứa ứng dụng tự viết mà focus không ra được, có nguy cơ keyboard trap. Thuộc tính `title` mô tả **mục đích iframe**, nhưng không tự sửa điều khiển bên trong.

**Không giả định bạn có thể dùng `parent.document` để kiểm soát DOM của iframe cross-origin**: Same-Origin Policy hạn chế truy cập. Tốt hơn nên dùng provider có accessibility tốt và kiểm thử thật.

### 12.4. Video và audio controls

~~~html
<video
  controls
  preload="metadata"
  width="640"
  height="360">
  <source src="/media/bai-hoc.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ phần tử video.
</video>
~~~

`controls` cho phép browser cung cấp UI media native; cách Tab/Enter/Space/arrow trong media controls phụ thuộc engine và OS. Kiểm tra play/pause, âm lượng, seek, toàn màn hình, captions và cách thoát khỏi player. Với media có tiếng nói/hình nội dung, cần phụ đề/transcript hoặc mô tả phù hợp theo mục tiêu tiếp cận.

### 12.5. Test bằng bàn phím không thay toàn bộ screen reader test

Một trang có thể “Tab được” nhưng:

- Heading không có phân cấp đúng.
- Link chỉ có tên “Bấm đây” nên khi duyệt danh sách link không hiểu đích.
- Thứ tự đọc của một bố cục Grid không tương ứng nội dung.
- Form input không có accessible name.
- Dialog có focus đúng nhưng thiếu tên và mô tả.
- Bảng không có header/caption.
- Nội dung cập nhật không được công bố đúng.

Vì vậy, cần **ít nhất hai tuyến kiểm thử**: dùng bàn phím để thử thao tác và dùng Accessibility Tree/screen reader để thử ngữ nghĩa/thứ tự đọc. Đối với sản phẩm quan trọng, nên kết hợp đánh giá bởi người thực sử dụng công nghệ hỗ trợ.

## 13. Trang mẫu: tự kiểm tra bàn phím, focus và thứ tự đọc

Ví dụ dưới đây có skip link, nav, heading, form GET, `details`, bảng có liên kết và một script tăng cường tùy chọn. **Mục tiêu:** kiểm tra bằng bàn phím, nhìn focus và đọc tuyến tính ngay cả khi JavaScript/CSS không tải.

Các URL như `/tim-kiem`, `/html`, `/huong-dan` là **đường dẫn minh họa**. Để thực sự tìm kiếm hoặc điều hướng thành công, server cần có route tương ứng.

### 13.1. HTML hoàn chỉnh

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thử bàn phím và thứ tự đọc một trang HTML.">
  <title>Kiểm tra bàn phím — Học HTML</title>

  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 64rem;
      margin: 0 auto;
      padding: 1rem;
    }

    .skip-link {
      position: absolute;
      top: -10rem;
      left: 1rem;
      z-index: 100;
      padding: 0.7rem 1rem;
      background: white;
      color: black;
      border: 2px solid black;
    }

    .skip-link:focus,
    .skip-link:focus-visible {
      top: 1rem;
    }

    a:focus-visible,
    button:focus-visible,
    input:focus-visible,
    summary:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    html {
      scroll-padding-top: 1.5rem;
    }

    input,
    button {
      font: inherit;
    }

    table {
      width: 100%;
      border-collapse: collapse;
    }

    th,
    td {
      border: 1px solid currentColor;
      padding: 0.5rem;
      text-align: left;
    }
  </style>

  <script defer src="/assets/count-characters.js"></script>
</head>

<body>
  <a class="skip-link" href="#main-content">
    Bỏ qua điều hướng
  </a>

  <header>
    <p><a href="/">Học Web</a></p>

    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/html">Bài học HTML</a></li>
        <li><a href="/tai-lieu">Thư viện</a></li>
        <li><a href="/ho-tro">Hỗ trợ</a></li>
      </ul>
    </nav>
  </header>

  <main id="main-content" tabindex="-1">
    <h1>Kiểm tra trải nghiệm bàn phím</h1>

    <p>
      Thử từng control bằng Tab, Shift+Tab,
      Enter, Space và các phím phù hợp.
    </p>

    <section aria-labelledby="search-heading">
      <h2 id="search-heading">Tìm bài học</h2>

      <form action="/tim-kiem" method="get" role="search">
        <label for="search-keyword">
          Từ khóa (bắt buộc)
        </label>

        <p id="search-hint">
          Ví dụ: tiêu đề, bảng hoặc biểu mẫu.
        </p>

        <input
          id="search-keyword"
          name="q"
          type="search"
          required
          aria-describedby="search-hint">

        <button type="submit">Tìm bài học</button>
      </form>

      <p id="character-help">
        Biểu mẫu vẫn gửi được bằng nút Tìm bài học
        khi JavaScript không hoạt động.
      </p>
    </section>

    <section aria-labelledby="practice-heading">
      <h2 id="practice-heading">Thực hành</h2>

      <details>
        <summary>Xem hướng dẫn dùng bàn phím</summary>

        <ol>
          <li>Tab vào trường tìm kiếm.</li>
          <li>Nhập một từ khóa.</li>
          <li>Tab đến nút gửi.</li>
          <li>Shift+Tab quay lại trường nhập.</li>
        </ol>
      </details>
    </section>

    <section aria-labelledby="lessons-heading">
      <h2 id="lessons-heading">Danh sách bài học</h2>

      <table>
        <caption>
          Các chủ đề tiếp tục luyện tập
        </caption>

        <thead>
          <tr>
            <th scope="col">Bài học</th>
            <th scope="col">Trạng thái</th>
            <th scope="col">Thao tác</th>
          </tr>
        </thead>

        <tbody>
          <tr>
            <th scope="row">Liên kết HTML</th>
            <td>Có sẵn</td>
            <td>
              <a href="/html/lien-ket">
                Đọc bài liên kết
              </a>
            </td>
          </tr>

          <tr>
            <th scope="row">Biểu mẫu HTML</th>
            <td>Có sẵn</td>
            <td>
              <a href="/html/bieu-mau">
                Đọc bài biểu mẫu
              </a>
            </td>
          </tr>
        </tbody>
      </table>
    </section>

    <p>
      <a href="/huong-dan">
        Đọc hướng dẫn chi tiết
      </a>
    </p>
  </main>

  <footer>
    <p>
      Nội dung HTML cốt lõi không phụ thuộc
      vào JavaScript tăng cường.
    </p>
  </footer>
</body>
</html>
~~~

### 13.2. JavaScript tăng cường, không thay chức năng gốc

Nếu có file `/assets/count-characters.js`:

~~~js
const input = document.getElementById("search-keyword");
const hint = document.getElementById("character-help");

if (input && hint) {
  function updateCount() {
    const count = Array.from(input.value).length;

    hint.textContent =
      "Đã nhập " + count + " điểm mã Unicode.";
  }

  input.addEventListener("input", updateCount);
  updateCount();
}
~~~

Script không `preventDefault()` và không tự gửi form: native `<form action method>` vẫn hoạt động nếu backend thật tồn tại. `Array.from()` đếm **code points**, không phải luôn số ký tự người dùng nhìn nhận trong chuỗi có emoji kết hợp; đây chỉ là chỉ số tham khảo.

Vì thông báo thay đổi mỗi lần gõ có thể gây ồn nếu screen reader công bố liên tục, **không tự đặt live region lên mọi bộ đếm**; hãy kiểm thử nhu cầu công bố thật nếu có.

### 13.3. Tab order kỳ vọng

Một chuỗi đi từ đầu document trên browser có keyboard navigation thông thường:

~~~text
1. Bỏ qua điều hướng
2. Học Web
3. Bài học HTML
4. Thư viện
5. Hỗ trợ
6. Input Từ khóa
7. Button Tìm bài học
8. Summary Xem hướng dẫn
9. Link Đọc bài liên kết
10. Link Đọc bài biểu mẫu
11. Link Đọc hướng dẫn chi tiết
→ Các điểm focusable ngoài document/browser
~~~

Heading, đoạn văn, caption, bảng và các ô thường không tự là Tab stop. `main tabindex="-1"` không thêm một điểm Tab tuần tự. Khi người dùng kích hoạt skip link, cần kiểm tra focus và điểm Tab tiếp theo có bắt đầu hợp lý gần main không.

### 13.4. Thứ tự đọc khác Tab order

Một quá trình đọc tuyến tính thường có nội dung:

~~~text
Skip link
Header + nav
Main
  H1 Kiểm tra trải nghiệm bàn phím
  Đoạn giải thích
  H2 Tìm bài học
    Label, hint, input, nút submit
  H2 Thực hành
    Details/summary, danh sách bước khi mở
  H2 Danh sách bài học
    Table caption, header hàng/cột, các link
  Link Hướng dẫn chi tiết
Footer
~~~

Đây là **sơ đồ thứ tự ngữ nghĩa**, không phải văn bản screen reader chắc chắn sẽ đọc nguyên như vậy. Công nghệ hỗ trợ có thể dùng lệnh duyệt heading, landmark, form, bảng và text theo mode riêng.

### 13.5. Thử khi CSS và JS lỗi

- Tắt CSS: skip link có thể hiện thường xuyên thay vì chỉ lúc focus, nhưng vẫn dùng được; heading, danh sách, bảng và form còn nghĩa.
- Tắt JS: bộ đếm mất nhưng form submit, `details` và link còn dùng.
- Mạng chậm: người dùng có thể bắt đầu đọc/nhập khi JS tăng cường chưa chạy; không để JS thay thế form làm mất focus hoặc dữ liệu người dùng đã nhập.
- Backend không có route: form có thể tạo request nhưng **không thể tự cho kết quả tìm kiếm**; phân biệt lỗi backend và lỗi keyboard/HTML.

## 14. Gỡ lỗi bằng DevTools và công nghệ hỗ trợ

### 14.1. Theo dõi focus hiện tại bằng Console

Trong trang thử nghiệm đã tải:

~~~js
document.activeElement
~~~

Để đọc thuộc tính không nhạy cảm:

~~~js
const el = document.activeElement;

if (el) {
  console.table({
    tag: el.tagName,
    id: el.id,
    name: el.getAttribute("name"),
    tabindex: el.getAttribute("tabindex"),
    disabled: el.matches?.(":disabled"),
    focusVisible: el.matches?.(":focus-visible")
  });
}
~~~

Không log `input.value`/password nếu mục tiêu chỉ là vị trí focus. `document.activeElement` ở document cha có thể là **iframe hoặc shadow host** khi focus nằm trong một ngữ cảnh con; công cụ phù hợp cần kiểm tra sâu hơn.

### 14.2. Log `focusin` trong môi trường được phép

~~~js
document.addEventListener("focusin", (event) => {
  const target = event.composedPath()[0] ?? event.target;
  console.log("Focus moved to:", target);
}, true);
~~~

Đoạn trên giúp ghi đường đi khi Tab; `focusin` thường bubble. `composedPath()` có thể cung cấp thông tin về event qua những boundary phù hợp nhưng **không phá giới hạn closed shadow root hay iframe cross-origin**. Chỉ sử dụng khi gỡ lỗi, tránh log dữ liệu nhạy cảm và không để listener chẩn đoán nặng ở production.

**Có log focus không chứng minh người dùng đã nhìn thấy focus ring hoặc biết cách kích hoạt.** Hãy kiểm tra bằng mắt và thao tác phím.

### 14.3. Elements/Computed/Accessibility cần xem gì?

Trong Elements hoặc Inspector:

- DOM element tồn tại chưa? Có `hidden`, `inert`, `disabled`, `aria-hidden`, `tabindex` bất thường không?
- Computed style `outline`, `border`, `box-shadow`, `opacity`, `visibility`, `display` và `overflow` như thế nào?
- Sticky/fixed overlay có che control khi focus không?
- Role/accessibility name của link, button, textbox, checkbox là gì?
- `aria-describedby` có liên kết đúng mô tả không?
- Dialog có tên/role, state modal và cách thoát đúng không?
- Table có caption, header hàng/cột?
- Heading/landmark và thứ tự DOM có bảo toàn nội dung cần đọc không?

Tên panel phụ thuộc browser/phiên bản. Công cụ giúp tìm **bằng chứng**, không thay việc thử bằng bàn phím.

### 14.4. Các trình đọc màn hình nên thử

Tổ hợp phổ biến khi có thiết bị/công cụ:

- NVDA với Firefox/Chrome trên Windows.
- VoiceOver với Safari trên macOS/iOS.
- TalkBack với Chrome trên Android.

Kịch bản không chỉ là Tab: **đọc tuần tự, duyệt heading, landmark, danh sách link, form và bảng, kích hoạt và nghe kết quả**. Hãy ghi cụ thể tổ hợp browser/OS/AT và mode. Không tự báo đạt cho một tổ hợp chưa thử.

### 14.5. HTML validator và scanner tự động giúp gì?

Chúng có thể phát hiện label thiếu, role/ARIA sai, tabindex dương, một số lỗi contrast, cấu trúc HTML lỗi. Nhưng scanner không tự biết chắc:

- Người dùng có thể hoàn thành workflow bằng keyboard không.
- Một modal có khôi phục focus sau đóng không.
- CSS sticky có che focus tại zoom lớn không.
- Screen reader có công bố nội dung mới đúng lúc không.
- Tắt JS có làm mất đường gửi form không.
- Thứ tự Tab có phù hợp mục tiêu nghiệp vụ trong nhiều trạng thái không.

**Tối thiểu cần một vòng kiểm thử bàn phím thủ công và một vòng kiểm tra ngữ nghĩa/reading order**, kết hợp AT thực khi khả thi.

## 15. Ma trận kiểm thử và chẩn đoán nhanh

### 15.1. Checklist cho trang HTML

| Tình huống | Quan sát | Tiêu chí kỳ vọng |
| --- | --- | --- |
| Tab từ đầu trang | Điểm focus đầu tiên. | Skip link hoặc cơ chế bỏ qua điều hướng khi cần. |
| Tab/Shift+Tab qua trang | Thứ tự và vị trí focus. | Luồng có nghĩa; quay ngược được. |
| Enter trên link | Đích điều hướng. | URL/đích đúng, tên link rõ. |
| Enter/Space trên button | Hành động thật. | Chạy bằng phím, không chỉ chuột. |
| Arrow trong radio/select | Trạng thái lựa chọn. | Sử dụng được theo native/OS. |
| Summary trong details | Mở/đóng nội dung. | Có thể thao tác và thoát. |
| Modal mở | Initial focus, Tab, Escape. | Focus ở modal, đóng được. |
| Modal đóng | Focus tiếp theo. | Trở về trigger/đích workflow hợp lý. |
| Submit form lỗi | Text lỗi, label, focus. | Có cách hiểu, sửa và gửi lại. |
| CSS lỗi/disabled | HTML cơ bản. | Nội dung/đường thao tác không mất. |
| JS lỗi/disabled | Form/link/details native. | Tính năng cốt lõi còn dùng. |
| Zoom/viewport hẹp | Header/footer/overlay. | Focus không bị che bởi nội dung tác giả. |
| Screen reader reading | Heading, bảng, mô tả. | Thứ tự đọc có nghĩa và tên đầy đủ. |
| DOM cập nhật | Focus và thông báo trạng thái. | Không giành focus đột ngột. |

### 15.2. Bảng ghi kết quả — không tự gán PASS

| ID | Môi trường | Hành động | Kỳ vọng | Kết quả | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| KB-01 | Chrome/Windows — chưa thử | Tab từ đầu. | Skip link focus rõ. | Chưa đo. | Chưa kiểm thử. |
| KB-02 | Firefox/Windows — chưa thử | Details bằng keyboard. | Mở/đóng và Tab hợp lý. | Chưa đo. | Chưa kiểm thử. |
| KB-03 | Safari/macOS — chưa thử | Tab qua link. | Hợp cài đặt keyboard navigation. | Chưa đo. | Chưa kiểm thử. |
| KB-04 | NVDA/Firefox — chưa thử | Đọc bảng, form, heading. | Quan hệ/role/name chính xác. | Chưa đo. | Chưa kiểm thử. |
| KB-05 | Browser mục tiêu — chưa thử | Zoom + header sticky. | Focus không bị che. | Chưa đo. | Chưa kiểm thử. |

Bảng trên **không phải bằng chứng đã chạy test**. Khi kiểm tra thật, ghi URL, trình duyệt, OS, viewport, AT, bước tái hiện, kỳ vọng, thực tế, severity và phạm vi ảnh hưởng.

### 15.3. Triệu chứng và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng sửa |
| --- | --- | --- |
| Tab bỏ qua nút giả | `div onclick` không native. | Dùng `button`/`a href` phù hợp. |
| Link không Tab tới | `a` thiếu `href`, hidden hoặc inert. | Kiểm tra URL, trạng thái control. |
| Focus nhảy khác vị trí nhìn | CSS order/grid khác DOM. | Đồng bộ thứ tự khi nó mang nghĩa. |
| Tab đi vào giữa trang | Positive tabindex, autofocus/JS focus. | Bỏ tabindex dương, kiểm tra focus management. |
| Focus không thấy | Outline bị xóa, opacity 0, overlay. | Hiện focus ring, tránh điểm Tab vô hình. |
| Focus bị header che | Sticky/fixed và cuộn không đủ. | Scroll padding/margin và test zoom. |
| Enter được nhưng Space không trên nút giả | Thiếu hành vi keyboard native. | Dùng button thật. |
| Popup không có lối thoát | Trap tự viết thiếu Escape/close. | Dialog native hoặc pattern đúng. |
| Đóng modal focus về body | Không phục hồi focus hoặc trigger bị xóa. | Focus trigger/đích workflow. |
| Input không có tên trong AX tree | Thiếu label/IDREF hỏng. | Liên kết `label for` và kiểm tra name. |
| Tab vào menu “đã đóng” | Chỉ `opacity:0`, vẫn focusable. | Hidden/inert đúng tình huống. |
| Link ở `aria-hidden=true` vẫn Tab | ARIA không chặn keyboard focus. | Không aria-hidden nội dung còn dùng. |
| Focus mất sau hydration | Re-render xóa node focus. | Giữ node/state hoặc restore focus. |
| Form chỉ có viền đỏ | Thiếu text lỗi/ARIA mô tả. | Render lỗi rõ và đường tới field. |
| Bảng đọc sai quan hệ | Dùng div hoặc header thiếu semantics. | Table/caption/th đúng. |
| JS lỗi, form biến mất | Toàn UI được render bằng JS. | HTML gốc có form/link native. |
| Iframe giữ focus mãi | Widget embedded không có đường thoát. | Test provider, có cơ chế thoát/phương án khác. |

## 16. Các lỗi phổ biến trong kiểm tra bàn phím và thứ tự đọc

**Lỗi 1 — Chỉ thử một vòng Tab rồi kết luận trang dùng được.** Một control có thể focus nhưng không kích hoạt được, hoặc không thoát được khỏi widget. Cần thử toàn bộ tác vụ.

**Lỗi 2 — Đồng nhất Tab order với reading order.** Tab thường đi qua các control focusable; trình đọc màn hình có thể đọc heading, đoạn, danh sách, bảng và landmark ngoài chuỗi Tab.

**Lỗi 3 — Coi CSS `order` làm thay đổi DOM.** Flex/Grid reorder chủ yếu đổi vị trí thị giác. Nếu thứ tự có nghĩa, cần sửa cấu trúc HTML/DOM.

**Lỗi 4 — Dùng `tabindex` dương để đánh số mọi liên kết.** Cách này tạo thứ tự Tab khác nguồn, dễ hỏng khi thêm control. Ưu tiên thứ tự DOM hợp lý.

**Lỗi 5 — Dùng `tabindex="0"` để biến `div` thành button.** Có thể focus không đồng nghĩa có role và hành vi Enter/Space. Dùng `button` native.

**Lỗi 6 — Cho `tabindex="-1"` là “không thể focus”.** Nó thường bỏ khỏi Tab tuần tự nhưng script vẫn có thể gọi `focus()`.

**Lỗi 7 — Viết `<a>` thiếu `href` nhưng nghĩ là link điều hướng.** Phần tử ấy không có hyperlink behavior thông thường. Với điều hướng hãy có `href` thật; với hành động dùng button.

**Lỗi 8 — Gắn `onclick` lên phần tử tĩnh mà quên bàn phím.** Mouse click không tự đem lại kích hoạt bàn phím/role/keyboard focus.

**Lỗi 9 — Xóa tất cả outline để “đẹp”.** Focus indicator là thông tin thiết yếu cho người dùng bàn phím. Chỉ thay khi có chỉ thị tương đương đủ rõ.

**Lỗi 10 — Chỉ xem CSS có `:focus-visible` rồi cho là đạt.** Cần kiểm tra contrast, clipping, trạng thái overlay và vùng nhìn ở nhiều kích thước.

**Lỗi 11 — Hiểu sai WCAG 2.4.11.** Mức AA Minimum yêu cầu không bị che hoàn toàn bởi nội dung tác giả; hướng thiết kế tốt hơn là để focus nhìn rõ toàn bộ.

**Lỗi 12 — Dùng `opacity:0` để đóng một menu có link.** Các link có thể còn trong Tab order dù vô hình. Dùng trạng thái ẩn/inert phù hợp.

**Lỗi 13 — Dùng `aria-hidden="true"` để chặn focus.** Thuộc tính này không tự ngăn keyboard focus; có thể tạo control “vô danh” đối với screen reader.

**Lỗi 14 — Cho `aria-disabled="true"` tự chặn button.** Nó chủ yếu công bố trạng thái; hành vi phải đồng bộ hoặc dùng `disabled` native khi phù hợp.

**Lỗi 15 — Nghĩ `inert` là một kiểu CSS làm mờ.** Inert ngăn tương tác/focus và loại subtree khỏi Accessibility Tree; có thể không có dấu hiệu thị giác mặc định.

**Lỗi 16 — Ẩn skip link bằng `display:none` cho đến khi “focus”.** Link bị loại khỏi Tab nên không có cơ hội tự hiện. Dùng vị trí offscreen rồi hiện khi `:focus`.

**Lỗi 17 — Cho tất cả heading `tabindex="0"` để screen reader đọc được.** Heading native đã có semantics/đường điều hướng riêng; chỉ thêm tabindex khi có lý do focus cụ thể.

**Lỗi 18 — Dùng `role="dialog"` rồi tự coi đó là modal.** ARIA không tự tạo focus containment, inert background hay Escape. Ưu tiên `dialog.showModal()`.

**Lỗi 19 — Modal có Tab trap nhưng không có cách đóng.** Giữ focus trong modal đúng chỉ khi người dùng có thể thoát bằng bàn phím với cơ chế hợp lệ.

**Lỗi 20 — Đóng modal làm focus rơi về body.** Thường cần trở về trigger hoặc đích workflow còn tồn tại.

**Lỗi 21 — Tự chuyển focus mỗi lần dữ liệu tải xong.** Có thể cắt ngang người đang nhập/đọc; chọn thời điểm chuyển theo hành động đã yêu cầu.

**Lỗi 22 — Xóa input đang được focus khi hydration.** Làm mất con trỏ/giá trị vừa nhập; giữ DOM node hoặc chuyển/khôi phục có kiểm soát.

**Lỗi 23 — Chỉ đổi màu đỏ để báo lỗi form.** Phải có văn bản lỗi, label, hướng dẫn và liên kết tới field khi thích hợp.

**Lỗi 24 — Dùng placeholder thay nhãn.** Placeholder biến mất khi gõ và không thay hoàn toàn accessible name; dùng `label` thật.

**Lỗi 25 — Tưởng mọi button trong radio/select cần Tab riêng.** Native control có Arrow/Space theo quy tắc; kiểm tra loại control thay vì ép tất cả vào cùng một pattern.

**Lỗi 26 — Cho rằng iframe có `title` là đủ.** Title chỉ mô tả browsing context, không bảo đảm UI nhúng có đường thoát bằng bàn phím.

**Lỗi 27 — Coi một báo cáo tự động “0 lỗi” là bằng chứng trải nghiệm tốt.** Automation không quan sát mọi đường focus, tương tác và thứ tự đọc động.

**Lỗi 28 — Quên kiểm tra cấu hình Tab trên macOS/Safari.** Trước khi báo lỗi riêng cho website, kiểm tra thiết lập keyboard navigation và thử trên browser/OS tham chiếu.

**Lỗi 29 — Thiết kế toàn bộ nội dung chỉ xuất hiện khi JavaScript chạy.** Với tài liệu và form cơ bản, HTML native phải cung cấp đường đọc/gửi khi JS/CSS tải chậm hoặc lỗi.

**Lỗi 30 — Chỉ nhìn focus sau click bằng chuột.** Dấu focus theo `:focus-visible` phụ thuộc heuristic; cần **thử bằng bàn phím thật**.

## 17. Bài thực hành và tự đối chiếu

### 17.1. Đề bài

#### Bài 1 — Dự đoán chuỗi Tab

~~~html
<a href="#main">Bỏ qua điều hướng</a>
<nav>
  <a href="/a">A</a>
  <a href="/b">B</a>
</nav>

<main id="main" tabindex="-1">
  <h1>Bài học</h1>

  <label for="q">Từ khóa</label>
  <input id="q" name="q">

  <button type="button">Xóa</button>
  <p>Đoạn mô tả.</p>
  <a href="/c">C</a>
</main>
~~~

Hãy dự đoán các điểm Tab từ đầu document. Vì sao `h1`, `p` và `main tabindex="-1"` không là Tab stop thông thường? Khi kích hoạt skip link bằng Enter, cần quan sát gì?

#### Bài 2 — Link hay button?

~~~html
<div onclick="save()">Lưu</div>
<a onclick="openHelp()">Mở hướng dẫn</a>
~~~

Chỉ ra ít nhất bốn vấn đề về keyboard/semantics và sửa bằng HTML native. Nếu JavaScript lỗi, “Lưu” và “Mở hướng dẫn” nên còn đường thao tác nào?

#### Bài 3 — Positive tabindex

~~~html
<button tabindex="3">C</button>
<button tabindex="1">A</button>
<button tabindex="2">B</button>
~~~

Dự đoán thứ tự Tab. Sửa thành A → B → C **không dùng giá trị tabindex dương**.

#### Bài 4 — CSS visual order khác DOM

~~~html
<div class="steps">
  <a class="first" href="/step-1">Bước 1</a>
  <a class="second" href="/step-2">Bước 2</a>
</div>
~~~

~~~css
.steps { display: flex; }
.steps .first { order: 2; }
.steps .second { order: 1; }
~~~

Bàn phím và mắt thường theo thứ tự nào? Nếu thực sự phải làm Bước 1 trước Bước 2 thì sửa ở đâu? Nếu hai mục độc lập, tiêu chí đánh giá thay đổi thế nào?

#### Bài 5 — Skip link

Một trang có 20 link điều hướng trước `main`. Viết HTML/CSS có skip link đầu trang, hiện khi focus, dẫn tới main, và vẫn hữu ích khi CSS/JS không tải. Giải thích tại sao `display:none` trên skip link là sai.

#### Bài 6 — Focus bị xóa và bị che

~~~css
*:focus { outline: none; }
.fixed-header {
  position: fixed;
  top: 0;
}
~~~

Nêu hai nguy cơ, đề xuất CSS focus indicator và scroll offset thích hợp. Kiểm tra gì ở zoom/viewport và forced colors?

#### Bài 7 — `aria-hidden` và `opacity:0`

~~~html
<div aria-hidden="true">
  <a href="/download">Tải tài liệu</a>
</div>

<div style="opacity:0">
  <button type="button">Nút vô hình</button>
</div>
~~~

Giải thích tại sao hai vùng có thể gây lỗi bàn phím/công nghệ hỗ trợ; đề xuất cách sửa nếu cả hai đang **không được phép tương tác** và nếu chúng vẫn cần sử dụng.

#### Bài 8 — Dialog mất focus

Một popup chỉ mở khi click chuột, Tab ra nội dung phía sau, Escape không đóng, sau khi đóng focus về body. Hãy liệt kê lỗi, nêu pattern dùng `<dialog>`/`showModal()`, accessible name và cách khôi phục focus.

#### Bài 9 — Lỗi biểu mẫu

Một trường email chỉ có placeholder, không có label; khi server trả lỗi, trang chỉ đổi viền thành đỏ ở cuối form. Hãy viết đoạn HTML phản hồi có h1 thông báo, link tới field lỗi, label, hint, văn bản lỗi, `aria-invalid` và `aria-describedby`. Dữ liệu trả lại cần xử lý thế nào?

#### Bài 10 — Nội dung động

Khi người dùng focus “Xem thêm”, JS thêm 10 link rồi xóa nút đó. Focus có thể bị ảnh hưởng ra sao? Nêu hai chiến lược focus, và cách thông báo “đã thêm 10 bài” mà không bắt screen reader đọc cả danh sách.

#### Bài 11 — Bảng chỉ là bố cục CSS

Một giao diện dùng `div` và Grid xếp tên bài, trạng thái, thao tác ở ba cột, nhưng DOM lần lượt chứa **toàn bộ tên**, rồi **toàn bộ trạng thái**, rồi **toàn bộ thao tác**. Phân tích lỗi reading order; sửa thành bảng HTML. Vì sao Tab không cần dừng ở mọi ô?

#### Bài 12 — Iframe và keyboard trap

Một video player trong iframe nhận Tab vào nhưng không thể Tab ra, Escape không đóng chế độ tương tác, không có hướng dẫn. Hãy lập nhận xét, phạm vi thử và cách khắc phục. `title` trên iframe có đủ không?

#### Bài 13 — Debug “focus vô hình”

Network và DOM đều bình thường, nhưng nhấn Tab tới một nút không thấy; Computed style có `opacity:0`, Accessibility Tree vẫn có button. Phải ghi bằng chứng gì? Có nên chỉ thêm `aria-hidden="true"` không?

#### Bài 14 — Lập kế hoạch kiểm thử

Một trang có sticky header, menu, form, details, table, dialog, iframe và kết quả được tải động. Viết bảng có ID, OS/browser/AT, hành động, kỳ vọng, kết quả, severity, trạng thái. **Không tự đánh dấu đạt nếu chưa thực sự chạy.**

### 17.2. Gợi ý và đáp án tham khảo

<details>
<summary>Mở lời giải cho 14 bài</summary>

**Bài 1:** Thứ tự thông thường: skip link → A → B → input q → button Xóa → link C. `h1`, `p` không là control focusable mặc định; `main tabindex="-1"` vẫn focus được theo yêu cầu nhưng không thêm vào Tab tuần tự. Enter trên skip link cần chuyển viewport/điểm bắt đầu Tab đến main; kiểm tra browser thực và sticky header.

**Bài 2:** `div` không có role/focus native, thiếu Enter/Space; `a` không `href` không là hyperlink điều hướng, cả hai phụ thuộc JS. Một phương án:

~~~html
<form action="/luu" method="post">
  <button type="submit">Lưu</button>
</form>

<details>
  <summary>Mở hướng dẫn</summary>
  <p>Điền dữ liệu rồi nhấn Lưu.</p>
</details>
~~~

Route `POST /luu` cần server thật. Với hướng dẫn dài, dùng một link `href` đến đoạn nội dung hoặc trang hướng dẫn cũng phù hợp.

**Bài 3:** Thứ tự Tab theo positive tabindex là A → B → C. Sửa bằng DOM:

~~~html
<button type="button">A</button>
<button type="button">B</button>
<button type="button">C</button>
~~~

**Bài 4:** Tab thường theo DOM: Bước 1 → Bước 2. Thị giác theo CSS: Bước 2 → Bước 1. Nếu thứ tự bắt buộc, đồng bộ DOM và CSS. Nếu hai mục độc lập, có thể có hơn một trình tự hợp lý theo WCAG; vẫn cần xem focus có gây khó dự đoán không.

**Bài 5 — Khung:**

~~~html
<a class="skip" href="#main">Bỏ qua điều hướng</a>
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
</nav>
<main id="main" tabindex="-1">
  <h1>Nội dung</h1>
</main>
~~~

~~~css
.skip {
  position: absolute;
  top: -10rem;
  left: 1rem;
  background: white;
  color: black;
}
.skip:focus { top: 1rem; }
~~~

`display:none` trên skip link loại nó khỏi focus bình thường, nên không thể xuất hiện nhờ `:focus` khi người dùng Tab.

**Bài 6:** `outline:none` có thể làm mất dấu focus; header cố định có thể che phần tử được focus/fragment target. Khôi phục `:focus-visible` hoặc UA outline rõ, dùng `scroll-padding-top`/`scroll-margin-top` theo kích thước thực. Thử Tab xuôi/ngược, zoom lớn, mobile viewport, nền sáng/tối và forced colors; chưa thử thì chưa báo đạt.

**Bài 7:** `aria-hidden=true` giấu link khỏi Accessibility Tree nhưng không tự chặn Tab. `opacity:0` giấu button bằng mắt nhưng có thể vẫn focus. Nếu không được tương tác, dùng `hidden`/`inert` đúng nhu cầu và cung cấp lý do; nếu cần dùng, hiển thị rõ và bỏ `aria-hidden` trái ngữ nghĩa.

**Bài 8:** Dùng trigger `<button>`, dialog có heading/`aria-labelledby`, mở bằng `showModal()`, nút đóng `<form method="dialog">`, Escape và focus restoration về trigger/đích logic. Tab nằm trong modal khi đang mở. Với nội dung dài có danh sách, có thể focus một heading/phần đầu `tabindex="-1"` thay vì nút ở cuối.

**Bài 9 — Một lời giải:**

~~~html
<main>
  <h1>Thông tin chưa hợp lệ</h1>

  <section aria-labelledby="errors">
    <h2 id="errors">Có lỗi cần sửa</h2>
    <p><a href="#email">Email: nhập địa chỉ hợp lệ.</a></p>
  </section>

  <form action="/dang-ky" method="post">
    <label for="email">Email liên hệ</label>
    <p id="hint">Ví dụ: ten@example.org</p>
    <p id="email-error">Vui lòng nhập email hợp lệ.</p>

    <input
      id="email"
      name="email"
      type="email"
      aria-invalid="true"
      aria-describedby="hint email-error"
      required>

    <button type="submit">Gửi lại</button>
  </form>
</main>
~~~

Server phải kiểm tra input và **escape đúng ngữ cảnh** khi render lại dữ liệu người dùng. Có thể dùng `value` đã escape để hỗ trợ sửa lỗi, nhưng không lộ mật khẩu/token.

**Bài 10:** Xóa node đang focus có thể khiến focus rơi về body hoặc chỗ không dự đoán. Một chiến lược là giữ nút để tiếp tục tải, thêm trạng thái ngắn; chiến lược khác là chuyển focus đến heading/đầu danh sách/điều khiển kế tiếp sau khi nút biến mất. `role="status"` thông báo “Đã thêm 10 bài học” có thể phù hợp; không đặt live region lên toàn bộ 10 link. Kiểm thử bằng screen reader.

**Bài 11:** DOM liệt kê toàn tên rồi toàn trạng thái rồi toàn link làm mất quan hệ row khi đọc tuyến tính. Dùng `table` có `caption`, `thead`, `th scope="col"` và mỗi `tr` chứa một bản ghi, có thể dùng `th scope="row"`. Tab dừng ở link là bình thường; AT có lệnh điều hướng qua từng ô/header.

**Bài 12:** Đây là nghi vấn keyboard trap; test đường vào/ra, Escape, phím theo hướng dẫn provider và nhiều browser/OS nếu cần. Nếu là iframe bên thứ ba, cần chọn player có accessibility tốt, liên hệ nhà cung cấp và có link mở tài nguyên phù hợp khi có thể. `title` giúp gọi tên iframe, không sửa keyboard controls bên trong.

**Bài 13:** Ghi bước Tab, phần tử DOM, computed opacity, vị trí visual, log focus, khả năng Enter/Space và Accessibility Tree. Không chỉ thêm `aria-hidden`: nó có thể giấu button khỏi AT nhưng vẫn còn Tab. Hãy hiển thị điều khiển cần dùng hoặc loại khỏi vùng tương tác bằng cơ chế đúng và cung cấp đường thay thế.

**Bài 14 — Mẫu ghi chưa chạy:**

| ID | Môi trường | Hành động | Kỳ vọng | Kết quả | Severity | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| KB-01 | Browser/OS mục tiêu | Tab từ đầu | Skip link focus rõ. | Chưa đo. | Chưa phân loại. | Chưa kiểm thử. |
| KB-02 | Browser/OS mục tiêu | Mở/đóng dialog | Có Escape, trả focus. | Chưa đo. | Chưa phân loại. | Chưa kiểm thử. |
| KB-03 | AT/browser mục tiêu | Đọc bảng | Header gắn đúng ô. | Chưa đo. | Chưa phân loại. | Chưa kiểm thử. |
| KB-04 | Browser/OS mục tiêu | Tắt JS, submit form | Form native gửi request. | Chưa đo. | Chưa phân loại. | Chưa kiểm thử. |

Khi chạy thật, bổ sung URL, cấu hình keyboard navigation, viewport, phần mềm AT và mức độ ảnh hưởng thực; dùng một quy ước severity rõ ràng (blocker/major/minor...) do dự án định nghĩa.

</details>

## 18. Ghi nhớ

- **Keyboard focus**, **Tab order**, **reading order** và **visual order** không giống nhau; cần kiểm tra cả thao tác và cách nội dung được đọc.
- Dùng Tab/Shift+Tab để duyệt control, Enter/Space để kích hoạt theo loại, Arrow cho control/widget thích hợp và Escape cho dialog/menu khi pattern yêu cầu.
- **HTML native** tạo ngữ nghĩa và hành vi mặc định: `<a href>`, `<button>`, `<label>`, `<form>`, `<details>/<summary>`, table thật. `div onclick` không tự là button.
- Tránh `tabindex` dương. `tabindex="0"` cho vào Tab order, `tabindex="-1"` cho focus theo chương trình nhưng thường bỏ khỏi Tab tuần tự.
- CSS Flex/Grid reorder không tự sửa thứ tự DOM/đọc/Tab. Khi trình tự mang ý nghĩa, ưu tiên đồng bộ **thứ tự nguồn và trình bày**.
- Focus phải **nhìn thấy** và không bị header/footer/overlay che hoàn toàn; kiểm tra `:focus-visible`, contrast, scroll offset, zoom và forced colors.
- Skip link giúp bỏ qua menu lặp lại, phải hiện khi focus và vẫn có tác dụng không JS.
- `hidden`, `disabled`, `inert`, `aria-hidden`, `aria-disabled`, `opacity:0` và `tabindex=-1` khác nhau. Đặc biệt **aria-hidden không tự ngăn focus**; opacity 0 có thể để lại control vô hình.
- Modal cần chuyển focus vào bên trong, giới hạn Tab đúng lúc, có Escape/nút đóng và trả focus về chỗ hợp lý. Native `dialog.showModal()` thường an toàn hơn tự viết focus trap.
- Form phải có label, hướng dẫn/lỗi bằng chữ và đường sửa lỗi; server kiểm tra dữ liệu, không để hiệu lực nghiệp vụ phụ thuộc JS.
- Nội dung động/SPA cần giữ hoặc chuyển focus có chủ đích; không tự giành focus khi người dùng đang nhập, tránh xóa node focus khi hydration.
- DevTools/Accessibility và scanner chỉ là **công cụ hỗ trợ**; kiểm thử thủ công bằng bàn phím, screen reader và nhiều trạng thái giao diện mới cho bằng chứng đầy đủ.
- Trang WEB_HTML tốt phải vẫn **đọc, điều hướng và gửi form native được** khi CSS/JS tải chậm hoặc lỗi, nếu backend cung cấp route cần thiết.

## Tài liệu tham khảo

- [WCAG 2.2 — W3C Recommendation](https://www.w3.org/TR/WCAG22/)
- [W3C WAI — Understanding 2.1.1 Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard)
- [W3C WAI — Understanding 2.1.2 No Keyboard Trap](https://www.w3.org/WAI/WCAG22/Understanding/no-keyboard-trap)
- [W3C WAI — Understanding 1.3.2 Meaningful Sequence](https://www.w3.org/WAI/WCAG22/Understanding/meaningful-sequence)
- [W3C WAI — Understanding 2.4.1 Bypass Blocks](https://www.w3.org/WAI/WCAG22/Understanding/bypass-blocks)
- [W3C WAI — Understanding 2.4.3 Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order)
- [W3C WAI — Understanding 2.4.7 Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible)
- [W3C WAI — Understanding 2.4.11 Focus Not Obscured (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum)
- [W3C WAI — Understanding 2.4.12 Focus Not Obscured (Enhanced)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-enhanced)
- [W3C WAI — Understanding 2.4.13 Focus Appearance](https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance)
- [W3C WAI — ARIA APG: Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)
- [W3C WAI — ARIA APG: Dialog (Modal) Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)
- [W3C WAI — ARIA APG: Tabs Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/)
- [W3C WAI — Tutorials: Page Structure](https://www.w3.org/WAI/tutorials/page-structure/)
- [W3C WAI — Tutorials: Forms](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Easy Checks: A First Review](https://www.w3.org/WAI/test-evaluate/preliminary/)
- [MDN — tabindex](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex)
- [MDN — inert](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert)
- [MDN — aria-hidden](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-hidden)
- [MDN — :focus-visible](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:focus-visible)
- [MDN — :focus-within](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:focus-within)
- [MDN — dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog)
- [MDN — HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus)
- [MDN — Document.activeElement](https://developer.mozilla.org/en-US/docs/Web/API/Document/activeElement)
- [WHATWG HTML Living Standard — Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus)
- [WHATWG HTML Living Standard — The dialog element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element)




