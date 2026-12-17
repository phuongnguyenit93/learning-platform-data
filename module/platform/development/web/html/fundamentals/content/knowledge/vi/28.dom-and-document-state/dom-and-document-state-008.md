# Quan hệ giữa DOM, CSSOM, cây hiển thị và cây khả năng tiếp cận

Khi trình duyệt nhận được một tài liệu HTML, không chỉ có **một cây duy nhất** được tạo ra. Trình duyệt cần hiểu **trang chứa những nút nào**, **mỗi nút được áp dụng kiểu dáng gì**, **những hộp nào cần bố trí/vẽ lên màn hình** và **người sử dụng công nghệ hỗ trợ có thể nhận biết những đối tượng nào**.

Ví dụ, một nút có thể:

- Tồn tại trong **DOM** vì mã HTML tạo ra nó.
- Nhận màu sắc, kích thước và trạng thái hiển thị từ CSS/CSSOM.
- Có hoặc không có hộp trong cây phục vụ **layout/rendering**.
- Có hoặc không xuất hiện trong **cây khả năng tiếp cận** (*accessibility tree*) cùng vai trò, tên và trạng thái.

Vì vậy, câu “Tôi đã nhìn thấy phần tử trong Elements” **không chứng minh** rằng người dùng thấy nó trên màn hình, có thể Tab tới nó hoặc trình đọc màn hình nhận ra nó là gì.

Bài thuộc chương **DOM và trạng thái tài liệu** của module **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi CSS, JavaScript hoặc mạng tải chậm hay gặp lỗi.

Sau bài học, bạn có thể:

1. Phân biệt DOM, CSSOM, computed style, cây hiển thị/box-layout và cây khả năng tiếp cận.
2. Mô tả pipeline khái quát **HTML → DOM; CSS → CSSOM; style → layout → paint → composite**, đồng thời hiểu accessibility tree là **một biểu diễn riêng**, không phải bước cuối sau paint.
3. Dự đoán tác động của `display: none`, `visibility: hidden`, `opacity: 0`, `hidden`, `aria-hidden="true"`, `inert` và `display: contents`.
4. Phân biệt việc thay **DOM**, thay **CSS**, thay **thuộc tính ARIA** và chỉ thay **vị trí hiển thị**.
5. Giải thích vai trò của ngữ nghĩa HTML, `label`, `alt`, heading, focus và các trạng thái điều khiển trong accessibility tree.
6. Kiểm tra cả bốn lớp bằng DevTools/Console và thiết kế giao diện dùng được với bàn phím, trình đọc màn hình.
7. Giữ nội dung cần thiết trong HTML nguồn và cung cấp phương án dự phòng khi CSS/JS không hoạt động.

## 1. Bốn cấu trúc thường bị gọi nhầm là “DOM”

| Khái niệm | Chứa/diễn tả gì? | Nguồn chính | Dùng để làm gì? |
| --- | --- | --- | --- |
| **DOM** (*Document Object Model*) | Cây các nút Document, Element, Text, Comment…; cấu trúc và trạng thái phần tử. | HTML parser và JavaScript DOM API. | Tìm/sửa nội dung, cấu trúc, thuộc tính, sự kiện. |
| **CSSOM** (*CSS Object Model*) | Các đối tượng quy tắc stylesheet, khai báo CSS và API liên quan; nền để hệ thống style tính kiểu áp dụng. | CSS đã tải/phân tích; inline style; các lớp nguồn kiểu dáng khác trong cascade. | Đọc/sửa CSS từ mã, tính toán kiểu hiển thị. |
| **Cây hiển thị / box tree / layout tree** | Những hộp và cấu trúc bố trí được tạo từ nội dung với kiểu tính toán; không nhất thiết mỗi DOM element có đúng một box. | DOM + các quy tắc kiểu dáng đã áp dụng và thuật toán layout. | Xác định vị trí/kích thước để paint/composite. |
| **Cây khả năng tiếp cận** (*accessibility tree*) | Các đối tượng ngữ nghĩa: role, accessible name, value, state, relationships… dành cho API trợ năng. | Ngữ nghĩa HTML, DOM, ARIA, trạng thái tương tác, thông tin hiển thị/ẩn và các quy tắc ánh xạ. | Giúp trình đọc màn hình và công nghệ hỗ trợ hiểu, điều hướng, thao tác. |

**Một DOM node không nhất thiết tương ứng một render box hoặc một accessibility node.** Một phần tử có `display: none` có thể còn trong DOM nhưng không tạo hộp bố trí; một `div` chỉ dùng làm khung có thể không tạo đối tượng ngữ nghĩa riêng đáng quan tâm trong cây khả năng tiếp cận.

Thuật ngữ “render tree” thường được dùng trong bài nhập môn để diễn tả cây các đối tượng cần vẽ. Công cụ trình duyệt hiện đại có thể dùng nhiều cấu trúc nội bộ như **style tree**, **layout objects/fragments**, **paint records**, **compositing layers**. Vì vậy, đây là **mô hình khái niệm để học**, không phải tên chính xác của một class/cây giống nhau trong mọi engine.

## 2. Sơ đồ tổng quan: từ byte HTML/CSS đến pixel và thông tin trợ năng

~~~text
Máy chủ trả HTML                         Máy chủ trả CSS
       |                                        |
       v                                        v
 Giải mã, phân tích HTML                 Phân tích CSS
       |                                        |
       v                                        v
      DOM                                    CSSOM
       |                                        |
       +----------------+-----------------------+
                        |
                        v
               Cascade + computed style
                        |
                        v
              Hộp/cấu trúc layout
                        |
                        v
                Layout (kích thước, vị trí)
                        |
                        v
                Paint → Compositing
                        |
                        v
                 Pixel trên màn hình

          SONG SONG, KHÔNG PHẢI SAU PAINT

     DOM + ngữ nghĩa HTML + ARIA + trạng thái
              + thông tin CSS ẩn/hiện
                        |
                        v
                 Accessibility tree
                        |
                        v
             Accessibility APIs → AT
                        (screen reader...)
~~~

Sơ đồ được **đơn giản hóa**. Trình duyệt có thể chạy từng phần pipeline theo kiểu tăng dần, bỏ qua công đoạn không cần thiết khi cập nhật và sử dụng cache. JavaScript có thể thay DOM hoặc CSS giữa các giai đoạn. Accessibility tree có thể được tạo/cập nhật theo nhu cầu của công nghệ hỗ trợ, không nhất thiết là một cây vật lý cố định luôn được dựng đầy đủ ngay sau DOM.

**Đặc biệt:** accessibility tree **không sinh ra từ việc chụp pixel**. Nếu một nút được vẽ đẹp nhưng chỉ là `div` có click handler, hình ảnh của nó không tự biến nó thành một nút có tên và cách kích hoạt bằng bàn phím.

## 3. DOM: nguồn cấu trúc, không phải ảnh chụp giao diện

Xét tài liệu:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Danh sách bài học</title>
  </head>
  <body>
    <main>
      <h1>Bài học HTML</h1>
      <p>Chọn nội dung để học tiếp.</p>
      <button type="button" id="show-lessons">
        Hiện thêm bài học
      </button>
    </main>
  </body>
</html>
~~~

DOM phần tử chính (bỏ qua text node khoảng trắng):

~~~text
Document
└── html[lang=vi]
    ├── head
    │   ├── meta
    │   └── title
    └── body
        └── main
            ├── h1
            ├── p
            └── button#show-lessons
~~~

Các phần tử `head`, `title` và `meta` tồn tại trong DOM dù **không tạo hộp nội dung trang giống một đoạn văn trong body**. Ngược lại, `button` có thể được tô màu hoặc ẩn bằng CSS mà DOM vẫn giữ nó.

### Nút và giá trị trong DOM

~~~javascript
const button = document.querySelector("#show-lessons");

console.log(button?.tagName);          // "BUTTON"
console.log(button?.textContent.trim()); // "Hiện thêm bài học"
console.log(button?.parentElement?.tagName); // "MAIN"
~~~

Lời gọi DOM API truy cập **cấu trúc và văn bản**, không trả lời câu hỏi nút đang có màu gì hoặc được trình đọc màn hình công bố ra sao.

### DOM khác HTML source

HTML parser có thể chèn `html`/`head`/`body`/`tbody`, kết thúc `p` ngầm định hoặc sửa cấu trúc sai. JavaScript còn có thể tạo/xóa/di chuyển nút sau khi parser hoàn tất. Vì vậy, `outerHTML` hoặc Elements biểu diễn **DOM hiện tại**, không nhất thiết đúng từng byte nguồn ban đầu.

~~~javascript
const main = document.querySelector("main");
console.log(main?.outerHTML);
~~~

**DOM có thể chứa nội dung chưa được hiển thị**, ví dụ các phần tử `hidden`, nội dung chưa mở trong `details`, hoặc nội dung `template.content` ở một cây fragment riêng.

## 4. CSSOM: quy tắc kiểu dáng có thể được truy cập bằng API

Giả sử trang nạp:

~~~html
<link rel="stylesheet" href="/css/lesson.css">
~~~

Và stylesheet:

~~~css
button {
  background: navy;
  color: white;
  padding: 0.75rem 1rem;
}

button:hover {
  background: darkblue;
}

.is-hidden {
  display: none;
}
~~~

CSS parser biến stylesheet thành các đối tượng theo CSSOM. Đây **không phải các phần tử DOM**; quy tắc `button:hover` không trở thành một node con của `button`.

### API CSSOM thường gặp

~~~javascript
// Danh sách stylesheet gắn với tài liệu.
console.log(document.styleSheets.length);

const button = document.querySelector("button");
if (button) {
  button.style.setProperty("border-radius", "0.5rem");
}
~~~

`document.styleSheets` là tập các đối tượng stylesheet; `button.style` là API thay **inline style** trên chính phần tử. Một số stylesheet do trình duyệt, người dùng, Shadow DOM hoặc các nguồn khác tham gia cascade theo những quy tắc riêng; không nên xem danh sách stylesheet của document là **toàn bộ kết quả computed style**.

### Đọc quy tắc stylesheet cần thận trọng

~~~javascript
for (const sheet of document.styleSheets) {
  try {
    console.log(sheet.href || "(inline stylesheet)", sheet.cssRules.length);
  } catch (error) {
    console.log("Không được đọc cssRules của stylesheet này.");
  }
}
~~~

Với stylesheet **khác origin không cho phép truy cập**, việc đọc `cssRules` có thể ném **SecurityError**, dù stylesheet vẫn được trình duyệt sử dụng để vẽ trang. Không dùng lỗi đó để kết luận rằng CSS đã không tải.

### Phân biệt CSSOM với computed style

CSS có thể chứa:

~~~css
button {
  color: blue;
}

button.primary {
  color: red;
}
~~~

Một nút `<button class="primary">` nhận màu đỏ theo **cascade** (trong ví dụ đơn giản, các quy tắc cùng origin/importance/layer phù hợp). CSSOM lưu quy tắc; **computed style** là giá trị sau khi xét những quy tắc áp dụng, thừa kế, cascade và các bước tính toán.

~~~javascript
const primary = document.querySelector("button.primary");
if (primary) {
  console.log(getComputedStyle(primary).color);
}
~~~

Kết quả thường biểu diễn màu dưới dạng đã tính, ví dụ `rgb(255, 0, 0)`, thay vì chuỗi nguồn `red`. **Computed style không phải chỉ là văn bản của stylesheet được ghép lại**.

## 5. CSSOM, cascade, computed style, layout: khác nhau thế nào?

### Bốn bước

1. **CSSOM/rule data:** có những quy tắc nào, selector, khai báo, điều kiện media, custom properties…
2. **Cascade và tính kiểu:** quy tắc nào áp dụng cho phần tử; giá trị nào thắng qua origin, importance, cascade layers, specificity và thứ tự khi cần; tính toán thừa kế.
3. **Layout:** tạo/bố trí hộp; giải quyết vị trí, kích thước và quan hệ flow, flex, grid, table…
4. **Paint/composite:** chuyển phần cần hiển thị thành lệnh vẽ, raster/layer phù hợp và ghép khung hình.

Ví dụ:

~~~html
<div class="panel">
  <p>Chào người học.</p>
</div>
~~~

~~~css
.panel {
  width: 50%;
  padding: 1rem;
  border: 1px solid;
}
~~~

`width: 50%` có thể xuất hiện trong quy tắc CSSOM. Khi tính toán, hệ thống xác định giá trị phù hợp theo bối cảnh. Kích thước **được dùng để bố trí** còn phụ thuộc độ rộng containing block, box sizing và các quy tắc layout. Tính đúng vị trí/kích thước không thể chỉ lấy nguyên chuỗi `"50%"` từ stylesheet.

### `getComputedStyle()` không đo toàn bộ giao diện

~~~javascript
const panel = document.querySelector(".panel");

if (panel) {
  console.log("Display:", getComputedStyle(panel).display);
  console.log("Width computed:", getComputedStyle(panel).width);
  console.log("Rect:", panel.getBoundingClientRect());
}
~~~

`getComputedStyle()` cho biết các giá trị resolved/computed có thể dùng để kiểm tra style. `getBoundingClientRect()` đo **hộp hình học của phần tử theo viewport** tại thời điểm truy cập; nó không nói phần tử có role gì trong accessibility tree.

Với `display: none`, thường không có hộp cần đo. Nhưng đừng dùng kết quả `width === 0` hoặc một rect có kích thước 0 như **bằng chứng duy nhất** rằng người dùng không thấy hay không tiếp cận được phần tử: một phần tử có thể có kích thước 0, nằm ngoài viewport, bị che, có transform hoặc chứa nội dung qua một cơ chế khác.

## 6. Cây hiển thị không phải bản sao một-một của DOM

Ví dụ:

~~~html
<main>
  <h1>Học CSS</h1>
  <p id="visible-text">Đoạn đang hiển thị.</p>
  <p id="hidden-text" style="display: none">
    Đoạn bị ẩn bằng CSS.
  </p>
</main>
~~~

**DOM** chứa cả hai đoạn `p`. Nhưng trong mô hình render tree/box tree thông thường, đoạn `#hidden-text` và hậu duệ của nó **không tạo hộp bố trí** vì `display: none`.

~~~text
DOM (đơn giản)                  Box/layout (khái niệm)
main                            main box
├── h1                          ├── h1 box
├── p#visible-text              └── p#visible-text box
└── p#hidden-text               (không có box của p#hidden-text)
~~~

Không phải tất cả DOM node đều tạo đúng một hộp:

- Một phần tử `display: none` **không tạo hộp**.
- Một phần tử `display: contents` có thể **không có principal box của chính nó**, nhưng con của nó vẫn có hộp.
- Văn bản có thể tạo các box hoặc fragment; một phần tử inline dài có thể trải trên **nhiều dòng**.
- Các hộp ẩn danh có thể do layout tạo ra mà **không tương ứng một element DOM riêng**.
- Pseudo-element như `::before` có thể tạo **nội dung/hộp để vẽ** dù không có element DOM thật.

### Vì sao “render tree” là cách nói giản lược?

Trong nhiều bài giới thiệu, người ta nói “kết hợp DOM và CSSOM thành render tree”. Cách nói này hữu ích để hiểu **tại sao CSS có thể loại một node khỏi layout**. Nhưng engine hiện đại tối ưu hóa công việc thành nhiều cấu trúc và giai đoạn, có thể bỏ qua paint một vùng hoặc tái bố trí từng phần. Không nên suy rằng có **một cây render cố định** mà DevTools luôn cho bạn duyệt như DOM.

## 7. Accessibility tree: thông tin để sử dụng trang, không phải bản đồ pixel

Accessibility tree là một **biểu diễn ngữ nghĩa** mà trình duyệt cung cấp qua accessibility APIs. Công nghệ hỗ trợ như trình đọc màn hình có thể khai thác các đối tượng trong đó để hiểu:

- **Role:** đối tượng là heading, button, link, checkbox, textbox, list, landmark…?
- **Accessible name:** đối tượng được gọi là gì, ví dụ “Gửi đăng ký” hoặc “Email liên hệ”?
- **Value:** giá trị của input, slider, combobox… nếu có.
- **State:** checked, expanded, disabled, invalid, selected… nếu áp dụng.
- **Relationships:** nhãn, mô tả, nhóm, quan hệ giữa các điều khiển…

Ví dụ có ngữ nghĩa:

~~~html
<main>
  <h1>Đăng ký nhận tài liệu</h1>
  <form action="/dang-ky" method="post">
    <label for="email">Email liên hệ</label>
    <input id="email" name="email" type="email" required>
    <button type="submit">Gửi đăng ký</button>
  </form>
</main>
~~~

Một biểu diễn accessibility tree **đơn giản hóa** có thể là:

~~~text
main landmark
├── heading level 1: "Đăng ký nhận tài liệu"
└── form / group (tùy cách ánh xạ và tên)
    ├── textbox: "Email liên hệ", required
    └── button: "Gửi đăng ký"
~~~

Đây **không phải dump API chính xác** của mọi trình duyệt. Chẳng hạn một `form` không có accessible name có thể **không được công bố như một form landmark riêng** ở một số ngữ cảnh, và các phần tử wrapper `div` có thể bị gộp/bỏ khỏi cây trợ năng để giảm nhiễu. Nội dung và cách đặt tên cần kiểm thử theo tổ hợp browser/screen reader.

### DOM node có thể bị bỏ qua hoặc gộp

~~~html
<div class="layout-outer">
  <div class="layout-inner">
    <button type="button">Mở hướng dẫn</button>
  </div>
</div>
~~~

Hai `div` chỉ phục vụ bố cục có thể **không xuất hiện dưới dạng hai nhóm có vai trò riêng** trong accessibility tree, trong khi nút có role/name rõ. Đừng nghĩ DOM sâu bao nhiêu cấp thì người dùng trình đọc màn hình luôn phải đi qua bấy nhiêu cấp.

### Không phải mọi thay đổi CSS đều thay role

~~~css
button {
  border-radius: 1rem;
  background: #eee;
}
~~~

CSS có thể đổi màu, kích cỡ và cách bố trí nút, nhưng nó **không tự biến button thành link**, không đổi tên truy cập từ “Gửi đăng ký” thành “Hủy” trừ khi nội dung/thuộc tính liên quan thay đổi.

### ARIA bổ sung ngữ nghĩa, không tự bổ sung hành vi

~~~html
<!-- Sai hướng nếu dùng để thay button thật -->
<div role="button">Gửi đăng ký</div>
~~~

`role="button"` có thể giúp công nghệ hỗ trợ nhận ra **vai trò**, nhưng `div` không tự nhận focus bằng Tab hoặc kích hoạt bằng Space/Enter như nút native. Hãy dùng:

~~~html
<button type="submit">Gửi đăng ký</button>
~~~

**Ngữ nghĩa đúng cần đi cùng hành vi tương tác đúng.** CSS làm phần tử trông như nút không thay đổi điều này.

## 8. Một nút qua bốn góc nhìn

Nguồn:

~~~html
<button id="send" type="button" class="primary">
  Gửi thông báo
</button>
~~~

CSS:

~~~css
.primary {
  padding: 0.75rem 1rem;
  border: 2px solid #123;
  background: #def;
}
~~~

| Góc nhìn | Điều bạn quan sát |
| --- | --- |
| DOM | `button#send` với `type="button"`, `class="primary"` và text node “Gửi thông báo”. |
| CSSOM/style | Quy tắc `.primary`, computed display/border/padding/background và trạng thái áp dụng hiện hành. |
| Box/layout/render | Hộp nút có kích thước, vị trí và màu sắc được vẽ trên màn hình. |
| Accessibility tree | Một đối tượng **button** có accessible name “Gửi thông báo”, khả năng focus và trạng thái tương tác tương ứng. |

Nếu CSS không tải, **DOM và ngữ nghĩa native của nút vẫn tồn tại**. Nếu JavaScript không chạy, nút `type="button"` vẫn có hành vi nút cơ bản nhưng **không tự gửi thông báo** vì tác vụ yêu cầu JS hoặc form/action. Với tác vụ gửi dữ liệu, dùng form có `action` và nút submit native nếu muốn hoạt động không cần JavaScript.

### Các thay đổi khác nhau kéo theo hệ quả khác nhau

~~~javascript
const button = document.querySelector("#send");

if (button) {
  button.textContent = "Hủy thông báo";
  button.classList.add("is-danger");
  button.disabled = true;
}
~~~

- Đổi `textContent`: thay **DOM**, thường đổi **accessible name**, có thể làm layout thay đổi vì chữ dài/ngắn.
- Đổi `classList`: thay thuộc tính DOM và selector được áp dụng, dẫn tới **computed style**/render thay đổi nếu stylesheet có quy tắc tương ứng.
- Đổi `disabled`: cập nhật trạng thái DOM của điều khiển, **khả năng tương tác**, trạng thái **disabled** trong trợ năng và có thể style theo `:disabled`.

Người dùng cần được thông báo một trạng thái nghiệp vụ mới **đúng lúc**; việc thay chữ hoặc màu không có nghĩa mọi screen reader sẽ tự đọc ngay nếu focus đang ở nơi khác. Với cập nhật trạng thái bất đồng bộ, có thể dùng một vùng `role="status"` ở mức phù hợp.

## 9. Bảng so sánh các cách ẩn và vô hiệu hóa

“Ẩn” không phải một trạng thái duy nhất. Có thể ẩn khỏi màn hình, loại khỏi layout, loại khỏi accessibility tree, chặn focus hoặc chặn tương tác — mỗi cách tác động khác nhau.

| Cách dùng | Còn nút DOM? | Hộp bố trí thông thường? | Nhìn thấy? | Trong accessibility tree? | Có thể Tab/click theo cách thường? |
| --- | --- | --- | --- | --- | --- |
| `display: none` | Có | **Không** | Không | Thường **không**; có ngoại lệ nội dung được tham chiếu trong tính tên/mô tả | Không thể tương tác trực tiếp với phần đang ẩn. |
| `hidden` (trạng thái ẩn thông thường) | Có | Thường **không** | Không | Thường **không** | Không. |
| `visibility: hidden` | Có | **Có**, vẫn chiếm không gian | Không | Thường bị loại khỏi cây trợ năng | Thường không focus/click phần ẩn. |
| `opacity: 0` | Có | **Có** | Trong suốt | **Có thể vẫn có** | **Có**, nếu không bị chặn bằng cơ chế khác. |
| `aria-hidden="true"` | Có | **Có**, nếu CSS tạo hộp | Vẫn thấy nếu không có CSS ẩn | Bị loại khỏi cây trợ năng theo ý nghĩa ARIA | **Có thể vẫn focus/click** — nguy hiểm nếu có điều khiển. |
| `inert` | Có | **Có**, trừ khi CSS cũng ẩn | Có thể vẫn thấy | Không được phơi bày cho công nghệ hỗ trợ | **Không** nhận tương tác/focus trong vùng inert. |
| `display: contents` | Có | **Không có principal box của chính host**; con có thể có | Con vẫn có thể hiện | Phải giữ ngữ nghĩa theo chuẩn; **một số browser có lỗi ánh xạ** | Con vẫn có thể tương tác theo cấu trúc của chúng. |

Đây là bảng **hành vi phổ biến trong trình duyệt hiện đại**, không phải cam kết tuyệt đối cho mọi trường hợp CSS kế thừa, pseudo-elements, phần tử đặc biệt hoặc công nghệ hỗ trợ. Các chi tiết ngoại lệ được giải thích ở những mục tiếp theo.

**Đặc biệt:** việc một phần tử không xuất hiện trong accessibility tree ở một nhánh điều hướng không có nghĩa nội dung của nó **không bao giờ** được dùng trong thuật toán accessible name/description. Ví dụ một phần tử đang ẩn có thể vẫn góp văn bản vào tên của phần tử nhìn thấy **khi được tham chiếu tường minh bằng `aria-labelledby` hoặc `aria-describedby`**, tùy quy tắc tính tên/mô tả.

## 10. `display: none` và thuộc tính `hidden`

### Ẩn bằng CSS

~~~html
<section id="extra-lesson" class="is-hidden">
  <h2>Bài nâng cao</h2>
  <p>Nội dung bổ sung.</p>
</section>
~~~

~~~css
.is-hidden {
  display: none;
}
~~~

Khi CSS được áp dụng:

1. `section#extra-lesson` và các con **vẫn có trong DOM**.
2. Chúng **không tạo những hộp layout thông thường**.
3. Nội dung **không được vẽ**, không chiếm chỗ trong bố cục.
4. Vùng thường bị **loại khỏi accessibility tree** để không hiện như nội dung có thể điều hướng.
5. Không thể Tab/click vào các điều khiển đang thực sự bị `display:none`.

~~~javascript
const section = document.querySelector("#extra-lesson");

if (section) {
  console.log(section.textContent.trim()); // Vẫn đọc được bằng DOM
  console.log(getComputedStyle(section).display); // "none" nếu CSS áp dụng
}
~~~

### Ẩn bằng thuộc tính HTML `hidden`

~~~html
<section id="optional-help" hidden>
  <h2>Hướng dẫn bổ sung</h2>
  <p>Chỉ hiện khi người dùng yêu cầu.</p>
</section>
~~~

Đây là **trạng thái HTML**, không chỉ một lớp CSS đặt tên tùy ý:

~~~javascript
const help = document.querySelector("#optional-help");

if (help) {
  help.hidden = false; // Bỏ trạng thái hidden thông thường
}
~~~

Đối với `hidden` Boolean thông thường, browser có kiểu hiển thị mặc định khiến phần tử bị ẩn; cả DOM và `help.textContent` vẫn còn. Có biến thể nâng cao `hidden="until-found"` với quy tắc hiển thị/tìm kiếm riêng, **không được suy rằng nó hành xử y hệt `hidden` thường**.

### Khi nào chọn cách nào?

Nếu **ngữ nghĩa của nội dung** là “phần này chưa nên được hiển thị/tiếp cận”, `hidden` thường biểu thị ý định rõ ràng hơn một class `.hidden` chỉ dựa vào stylesheet. Khi cần hiệu ứng trình bày, media queries hoặc breakpoint, CSS có thể được dùng có chủ đích.

**Đừng giấu dữ liệu quan trọng duy nhất trong vùng chỉ được JS mở**, nếu trang phải còn sử dụng được khi JavaScript không chạy. Với hướng dẫn bắt buộc, để văn bản cần thiết luôn có trong HTML; hoặc dùng cơ chế HTML khai báo như `<details>` khi thích hợp.

### Ẩn thị giác không đồng nghĩa loại khỏi form submission

Một điều khiển có `name` nhưng chỉ bị ẩn bằng `display:none` **không tự trở thành `disabled`**. Nếu điều khiển vẫn là successful control theo quy tắc biểu mẫu, nó có thể **tiếp tục gửi giá trị**. Đừng dùng CSS như cơ chế vô hiệu hóa trường.

~~~html
<form action="/gui" method="get">
  <input name="mode" value="basic" style="display:none">
  <button type="submit">Gửi</button>
</form>
~~~

Mẫu trên có thể vẫn gửi `mode=basic`. Nếu trường không nên tham gia form ở trạng thái hiện tại, hãy dùng cơ chế thích hợp như `disabled` cho điều khiển form khi đúng nghiệp vụ, hoặc bỏ/thay đổi `name`/giá trị theo hợp đồng; máy chủ vẫn phải kiểm tra dữ liệu.

## 11. `visibility: hidden`, `opacity: 0` và vị trí ngoài màn hình

### `visibility: hidden`: còn layout nhưng không vẽ nội dung

~~~html
<p id="slot">
  <span id="invisible-name">Nội dung đang tạm ẩn</span>
</p>
~~~

~~~css
#invisible-name {
  visibility: hidden;
}
~~~

Phần tử vẫn **chiếm không gian trong bố cục**, khác `display:none`. Tuy nhiên, nó không được vẽ và thường không thể nhận focus hoặc xuất hiện trong accessibility tree như một đối tượng độc lập có thể duyệt.

Lưu ý về kế thừa: `visibility` là thuộc tính có thể kế thừa, nhưng hậu duệ có thể đặt `visibility: visible` để hiển thị trong một số bố cục. Đừng khẳng định mọi hậu duệ đều luôn bị ẩn khi cha có `visibility:hidden` mà không kiểm tra computed style thực.

### `opacity: 0`: không vẽ màu nhưng không tự chặn tương tác

~~~html
<button id="ghost-button" type="button">
  Gửi dữ liệu
</button>
~~~

~~~css
#ghost-button {
  opacity: 0;
}
~~~

Nút có thể **trong suốt** nhưng vẫn tồn tại trong layout, vẫn nhận focus bằng Tab và có thể vẫn đáp ứng click hoặc Enter/Space. Đây là một lỗi đặc biệt nguy hiểm: người nhìn thấy màn hình có thể không biết nút ở đó nhưng focus vẫn chuyển đến một vùng “vô hình”.

**Không dùng `opacity:0` như cách duy nhất để ẩn một điều khiển khỏi tương tác.** Nếu thực sự không còn là điều khiển khả dụng, chọn cơ chế ẩn/disabled/inert phù hợp và kiểm tra cả khả năng tiếp cận lẫn tương tác.

### Đẩy ra ngoài viewport không tự loại khỏi accessibility tree

~~~css
.offscreen-example {
  position: absolute;
  left: -9999px;
}
~~~

Một phần tử nằm ngoài vùng nhìn **không nhất thiết** bị loại khỏi accessibility tree hoặc thứ tự focus. Nếu nó chứa nút hoặc liên kết, người dùng bàn phím có thể Tab tới phần tử ngoài màn hình, gây mất dấu focus.

Có kỹ thuật **visually hidden nhưng vẫn dành cho trình đọc màn hình** dùng các quy tắc CSS được thiết kế cẩn thận, nhưng không nên dùng tùy tiện để giấu các điều khiển tương tác chính. Với nội dung bắt buộc, thường nên **hiển thị bằng chữ thật** cho mọi người dùng.

## 12. `aria-hidden="true"`: ẩn khỏi trợ năng nhưng vẫn có thể nhìn thấy

Ví dụ một biểu tượng mang tính trang trí nằm cạnh chữ:

~~~html
<button type="button">
  <span aria-hidden="true">★</span>
  Đánh dấu bài học
</button>
~~~

Biểu tượng ngôi sao chỉ là trang trí; chữ “Đánh dấu bài học” đã truyền đủ ý nghĩa. `aria-hidden="true"` trên phần tử biểu tượng giúp tránh việc công nghệ hỗ trợ đọc thêm ký tự không cần thiết.

### Điều `aria-hidden` không làm

~~~html
<button type="button" aria-hidden="true">
  Xác nhận
</button>
~~~

Đây là **mẫu sai**: nút có thể vẫn nhìn thấy và nhận focus, nhưng bạn yêu cầu loại nó khỏi cây trợ năng. Người dùng bàn phím kết hợp trình đọc màn hình có thể đi tới một vị trí focus mà không có thông tin điều khiển tương ứng.

`aria-hidden="true"`:

- **Không tự đặt `display:none`**.
- **Không tự chặn click hoặc Tab**.
- Có hiệu lực lên **cả hậu duệ** trong cây trợ năng; đặt `aria-hidden="false"` trên một con **không đơn giản khôi phục** nội dung nếu tổ tiên vẫn bị ẩn.
- Không nên đặt trên **phần tử có thể nhận focus** hoặc cha của những điều khiển focusable.

### Đừng ẩn nội dung chỉ vì “screen reader đọc nhiều”

Nếu một đoạn văn rất dài nhưng cần thiết, dùng `aria-hidden="true"` để bỏ nó khỏi trình đọc màn hình là **mất thông tin**, không phải tối ưu hóa trải nghiệm. Hãy cải thiện heading, chia đoạn, cấu trúc danh sách hoặc thiết kế tóm tắt.

Một trường hợp hợp lý là nội dung **lặp lại hoàn toàn và chỉ mang tính trang trí**, với thông tin tương đương đã hiện diện ở nơi tiếp cận được.

### Ngoại lệ khi một nút tham chiếu văn bản đang ẩn

~~~html
<span id="label-extra" hidden>Đánh dấu bài này</span>
<button type="button" aria-labelledby="label-extra">
  <span aria-hidden="true">★</span>
</button>
~~~

Trong tính accessible name, văn bản của phần tử được tham chiếu tường minh có thể **được dùng để đặt tên nút** dù `span#label-extra` không phải mục có thể duyệt độc lập trong accessibility tree. Đây là trường hợp có quy tắc riêng của *Accessible Name and Description Computation*.

Nhưng nếu có thể, **nút có văn bản nhìn thấy rõ** thường dễ hiểu hơn nút chỉ chứa biểu tượng, và văn bản nhìn thấy nên nhất quán với tên dành cho công nghệ hỗ trợ.

## 13. `inert`: vô hiệu hóa tương tác của cả một vùng

Khi một vùng không được phép tương tác trong thời điểm hiện tại, HTML cung cấp thuộc tính `inert`:

~~~html
<section id="archived-actions" inert>
  <h2>Tác vụ chưa khả dụng</h2>
  <button type="button">Xóa bài cũ</button>
  <a href="/kho-luu">Mở kho lưu</a>
</section>
~~~

Trong browser hỗ trợ:

- Vùng vẫn **tồn tại trong DOM**.
- Nó **không tự biến mất khỏi màn hình** chỉ vì có `inert`.
- Các hậu duệ liên quan **không nhận focus/click theo cơ chế thông thường**.
- Nội dung vùng **không được phơi bày cho accessibility API** như nội dung có thể duyệt bình thường.
- Việc chọn văn bản/chỉnh sửa/tìm kiếm trong vùng cũng bị hạn chế theo quy tắc `inert`.

### Vì sao `inert` không phải chỉ là cách làm mờ?

~~~css
[inert] {
  opacity: 0.5;
}
~~~

CSS này chỉ **thông báo bằng thị giác** rằng vùng không khả dụng; chính `inert` mới quản lý tương tác và khả năng tiếp cận. Nếu chỉ dùng `opacity:0.5`, các nút bên trong **vẫn có thể click/Tab** như bình thường.

### Không đặt inert lên nội dung bắt buộc phải đọc

Nếu một vùng chứa hướng dẫn hoặc trạng thái mà người dùng vẫn cần biết, đặt `inert` lên vùng ấy có thể loại bỏ thông tin khỏi công nghệ hỗ trợ. Hãy giới hạn inert cho đúng vùng thực sự không tương tác, giải thích rõ lý do không khả dụng bằng **văn bản nằm ngoài vùng inert** nếu cần.

### Dialog modal và inert

Khi dùng `<dialog>` mở bằng `showModal()`, trình duyệt có cơ chế làm phần còn lại của trang trở nên inert theo ngữ cảnh modal. Đừng tự chế một dialog giả chỉ bằng `aria-hidden` hoặc một lớp overlay rồi cho rằng nền đã bị khóa và focus được xử lý chính xác.

## 14. `display: contents`: mất hộp của host, không nhất thiết mất ngữ nghĩa

Giả sử cấu trúc:

~~~html
<ul class="lesson-list">
  <li class="lesson-wrapper">
    <a href="/html/co-ban">HTML cơ bản</a>
  </li>
</ul>
~~~

CSS:

~~~css
.lesson-wrapper {
  display: contents;
}
~~~

Theo mô hình CSS, `li.lesson-wrapper` không tạo **principal box** của nó; các hộp của con có thể tham gia layout như thể wrapper không tạo hộp riêng. Nhưng **DOM vẫn có `li`**:

~~~javascript
const wrapper = document.querySelector(".lesson-wrapper");
console.log(wrapper?.tagName); // "LI"
console.log(wrapper?.parentElement?.tagName); // "UL"
~~~

**Ngữ nghĩa HTML không nên biến mất chỉ vì bạn muốn bỏ hộp layout.** Tuy nhiên, các phiên bản trình duyệt đã có những **lỗi triển khai accessibility tree** với `display: contents`, đôi khi làm mất đối tượng ngữ nghĩa của chính phần tử (ví dụ list item hoặc cấu trúc bảng).

### Hướng sử dụng thận trọng

- Tránh dùng `display: contents` trên những phần tử có **role quan trọng**, như `li`, `table`, `tr`, `button`, `fieldset` hoặc landmark, chỉ để giải quyết bố cục, nếu chưa kiểm thử.
- Với wrapper `div` chỉ có chức năng bố cục, có thể ít rủi ro hơn, nhưng vẫn nên kiểm tra.
- Nếu muốn thay đổi bố cục, thử **CSS Grid/Flex** mà không bỏ principal box của một phần tử ngữ nghĩa.
- Kiểm tra cả **accessibility tree và thao tác bàn phím**, không chỉ xem giao diện.

Không được suy rằng `display: contents` tương đương `display: none`. Hai giá trị này có tác dụng khác nhau hoàn toàn lên các hộp con.

## 15. Nội dung tạo bởi `::before`/`::after`: có thể vẽ mà không có DOM node

CSS có thể tạo văn bản hoặc ký hiệu trong lớp hiển thị:

~~~html
<a class="external-link" href="https://example.org">
  Tài liệu tham khảo
</a>
~~~

~~~css
.external-link::after {
  content: " ↗";
}
~~~

Mũi tên có thể được **vẽ cạnh văn bản liên kết**, nhưng bạn sẽ không thấy một `<span>↗</span>` mới trong DOM. Pseudo-element và nội dung tạo bởi CSS có thể tham gia cấu trúc vẽ, nhưng **không phải một Element node do HTML parser tạo**.

### Dữ liệu quan trọng không nên chỉ nằm trong `content`

~~~css
/* Tránh nếu chữ "Bắt buộc" là thông tin duy nhất */
.required::after {
  content: "Bắt buộc";
}
~~~

Một số tổ hợp công nghệ hỗ trợ có thể đọc nội dung CSS-generated, số khác không; khi tắt CSS, thông tin biến mất hoàn toàn. Hãy viết thông tin thiết yếu trong HTML:

~~~html
<label for="email">Email <span>(bắt buộc)</span></label>
<input id="email" name="email" type="email" required>
~~~

CSS có thể trang trí thêm dấu hoa thị, nhưng **ý nghĩa bắt buộc** được thể hiện bằng cả văn bản và `required` native.

### Kiểm tra pseudo-element trong Console

~~~javascript
const link = document.querySelector(".external-link");
if (link) {
  console.log(getComputedStyle(link, "::after").content);
  console.log(link.textContent.trim()); // Không chứa mũi tên do CSS tạo
}
~~~

**Computed style của pseudo-element khác với DOM textContent.** Đây là một ví dụ rất trực quan rằng cây hiển thị không phải bản sao cây DOM.

## 16. Ảnh: `alt` ở DOM, hình vẽ ở rendering, ý nghĩa ở accessibility

Ví dụ:

~~~html
<figure>
  <img src="/images/html-structure.png"
       alt="Sơ đồ phần head và body trong tài liệu HTML">
  <figcaption>Cấu trúc tài liệu HTML.</figcaption>
</figure>
~~~

Các góc nhìn:

- **DOM:** một `img` với `src` và `alt`, cùng `figcaption`.
- **CSSOM/computed style:** chiều rộng, chiều cao, display, border hoặc object-fit tùy CSS.
- **Rendering:** hiển thị pixel ảnh nếu tài nguyên tải thành công; nếu hỏng, cách hiển thị khác theo browser.
- **Accessibility:** phần tử ảnh có tên/alternative text phù hợp như “Sơ đồ phần head và body…” theo các quy tắc ánh xạ; chú thích hình có thể cung cấp thêm ngữ cảnh.

### Ảnh bị lỗi không xóa ý nghĩa `alt`

Nếu đường dẫn `src` sai, DOM vẫn có `img` và `alt`. Việc cung cấp `alt` theo thông tin cần truyền giúp người dùng hiểu ảnh **kể cả khi không thể tải tài nguyên** hoặc khi dùng công nghệ hỗ trợ.

### Ảnh nền CSS không tự có alt text

~~~css
.hero {
  background-image: url("/images/banner.png");
}
~~~

Ảnh được tô làm background không tạo một `img` DOM với `alt`. Nếu ảnh mang thông tin cốt lõi, **đừng chỉ truyền bằng ảnh nền CSS**; dùng `img` với `alt` phù hợp hoặc cung cấp nội dung tương đương trong HTML.

### Trang trí thuần túy

~~~html
<img src="/images/divider.svg" alt="">
~~~

`alt=""` có thể phù hợp cho ảnh trang trí không truyền thông tin mới. Nhưng không dùng `alt=""` cho sơ đồ hướng dẫn hoặc hình ảnh chứa dữ liệu quan trọng chỉ để screen reader “đỡ đọc”.

## 17. Khi JavaScript đổi DOM, những biểu diễn nào có thể đổi theo?

Một thao tác JavaScript có thể ảnh hưởng **nhiều lớp cùng lúc**, nhưng không phải thao tác nào cũng tác động như nhau.

### Thay văn bản của heading

~~~html
<h2 id="course-heading">Các khóa học cơ bản</h2>
~~~

~~~javascript
const heading = document.querySelector("#course-heading");
if (heading) {
  heading.textContent = "Các khóa học nâng cao";
}
~~~

Hệ quả:

1. **DOM** đổi text node của `h2`.
2. **CSSOM** không nhất thiết thay đổi: stylesheet vẫn giống trước.
3. **Layout/rendering** có thể tính lại kích thước và vị trí vì chữ mới dài hơn.
4. **Accessibility tree** cập nhật tên/nội dung của heading, nếu heading còn được phơi bày.

Nhưng cập nhật heading ở nơi khác trên trang **không bảo đảm người dùng trình đọc màn hình nghe ngay** khi đang tập trung vào một ô nhập. Nếu nội dung là trạng thái cần thông báo không chuyển focus, dùng live region phù hợp thay vì giả định mọi DOM mutation đều được đọc.

### Chỉ đổi class CSS

~~~html
<p id="message">Bài học đã sẵn sàng.</p>
~~~

~~~css
.highlight {
  background: #fff0aa;
  font-weight: 700;
}
~~~

~~~javascript
document.querySelector("#message")?.classList.add("highlight");
~~~

DOM đổi thuộc tính `class`. CSSOM rule `.highlight` **không bị sửa**, nhưng quy tắc áp dụng cho phần tử có thể thay, dẫn tới computed style và paint/layout thay đổi. Nội dung/ngữ nghĩa của đoạn `p` thường **không đổi** chỉ vì màu nền chuyển vàng.

### Chỉ sửa stylesheet hoặc inline style

~~~javascript
const message = document.querySelector("#message");
if (message) {
  message.style.backgroundColor = "lightyellow";
}
~~~

Đây là **DOM inline style attribute được cập nhật thông qua CSSOM style declaration**, làm computed style thay đổi. Đừng xem DOM/CSSOM là hai hộp hoàn toàn cô lập: JavaScript có thể tác động lên CSS, và computed style phụ thuộc cả thuộc tính DOM lẫn rules.

### Đổi ngữ nghĩa của một trạng thái

~~~html
<button type="button"
        id="favorite"
        aria-pressed="false">
  Đánh dấu yêu thích
</button>
~~~

~~~javascript
const favorite = document.querySelector("#favorite");
if (favorite) {
  favorite.setAttribute("aria-pressed", "true");
}
~~~

Điều này đổi **thuộc tính DOM/ARIA**, nên trạng thái **pressed** của nút trong accessibility tree có thể được cập nhật. CSS không nhất thiết đổi, trừ khi bạn có selector theo `[aria-pressed="true"]`.

Nhưng đây chỉ là ví dụ **thay trạng thái**. Trong ứng dụng thật, handler click phải duy trì logic bật/tắt và dữ liệu nghiệp vụ tương ứng; không được gán true vĩnh viễn sau khi người dùng bấm một lần.

## 18. Ví dụ nút mở nội dung: đồng bộ DOM, hiển thị, trợ năng và focus

Giả sử một vùng nội dung bổ sung phải được đóng/mở bằng nút. Ta cần giữ:

- **DOM:** nút `button` và vùng `section` có ID đúng.
- **Hiển thị:** `hidden` kiểm soát việc tạo hộp.
- **Accessibility:** `aria-expanded` của nút phản ánh trạng thái đang mở, `aria-controls` trỏ đến nội dung.
- **Focus:** khi đóng, không để focus kẹt trong vùng vừa bị ẩn.

### HTML

~~~html
<button type="button"
        id="toggle-extra"
        aria-expanded="false"
        aria-controls="extra-material">
  Hiện tài liệu bổ sung
</button>

<section id="extra-material" hidden>
  <h2>Tài liệu bổ sung</h2>
  <p>Thực hành kiểm tra DOM bằng Developer Tools.</p>
  <a href="/html/dom">Đọc bài DOM</a>
</section>
~~~

### JavaScript

~~~javascript
const toggle = document.querySelector("#toggle-extra");
const panel = document.querySelector("#extra-material");

if (toggle && panel) {
  toggle.addEventListener("click", () => {
    const willOpen = panel.hidden;

    // Nếu sắp đóng và focus đang nằm trong panel,
    // chuyển focus về nút điều khiển trước khi ẩn.
    if (!willOpen && panel.contains(document.activeElement)) {
      toggle.focus();
    }

    panel.hidden = !willOpen;
    toggle.setAttribute("aria-expanded", String(willOpen));
    toggle.textContent = willOpen
      ? "Ẩn tài liệu bổ sung"
      : "Hiện tài liệu bổ sung";
  });
}
~~~

Khi mở:

| Lớp | Thay đổi |
| --- | --- |
| DOM | Thuộc tính `hidden` bị bỏ, `aria-expanded` thành true, chữ nút đổi. |
| CSS/rendering | Vùng `section` bắt đầu có hộp và được bố trí/vẽ. |
| Accessibility | Nội dung `section` trở nên có thể điều hướng; nút được công bố trạng thái expanded. |
| Focus | Vẫn ở nút kích hoạt; người dùng có thể Tab vào nội dung nếu muốn. |

Khi đóng, focus được đưa về nút **chỉ nếu đang ở trong panel**; không cướp focus của người dùng đang ở phần khác trên trang.

### Hạn chế cần nhận ra

Mẫu `section hidden` **phụ thuộc JavaScript để mở**. Nếu thông tin bên trong là **thiết yếu**, đừng để nó chỉ tồn tại trong một vùng mãi bị hidden khi script không tải. Với nội dung hỗ trợ mà người dùng cần mở cả khi JS lỗi, xem mẫu `<details>` ở mục tiếp theo.

**Không cần tạo `role="button"` trên `button` native.** Nút đã có ngữ nghĩa và thao tác bàn phím.

## 19. `<details>`: trạng thái native đồng bộ tốt hơn một widget tự chế

Nếu yêu cầu chỉ là mở/đóng một đoạn nội dung, HTML đã có:

~~~html
<details>
  <summary>Đọc thêm về CSSOM</summary>
  <p>
    CSSOM giúp trình duyệt và JavaScript quản lý thông tin kiểu dáng.
    DOM mô tả cấu trúc tài liệu.
  </p>
</details>
~~~

Nút `summary` có cách kích hoạt bằng bàn phím và trạng thái đóng/mở do browser quản lý. Khi người dùng mở `details`:

- Thuộc tính `open` và trạng thái DOM thay đổi theo hành vi native.
- Nội dung con chuyển từ trạng thái chưa được hiển thị đầy đủ sang trạng thái có thể hiển thị.
- Hệ thống layout/rendering tính các hộp tương ứng.
- Trình đọc màn hình có thể nhận biết trạng thái mở/đóng của điều khiển theo ánh xạ native.

### Kiểm tra bằng JavaScript (không bắt buộc)

~~~javascript
const details = document.querySelector("details");
if (details) {
  console.log(details.open); // true khi mở, false khi đóng
  details.addEventListener("toggle", () => {
    console.log("Trạng thái mới:", details.open);
  });
}
~~~

Nếu script không tải, người dùng **vẫn có thể mở/đóng** `details` bằng HTML native trong trình duyệt hỗ trợ. Không cần tự viết một `div role="button"` chỉ để hiện/ẩn chú thích.

**Lưu ý:** nội dung bên trong `details` đóng không nên chứa một trường form quan trọng mà người dùng không được biết cách mở. Bất cứ cấu trúc nào cũng phải có nhãn/tóm tắt rõ, và phần thiết yếu phải tiếp cận được đúng thời điểm.

## 20. Đổi CSS theo media query: DOM có thể không đổi nhưng layout đổi

~~~html
<nav aria-label="Điều hướng khóa học">
  <ul class="nav-list">
    <li><a href="/html">HTML</a></li>
    <li><a href="/css">CSS</a></li>
  </ul>
</nav>
~~~

~~~css
.nav-list {
  display: flex;
  gap: 1rem;
}

@media (max-width: 40rem) {
  .nav-list {
    display: block;
  }
}
~~~

Khi viewport từ rộng chuyển sang hẹp:

1. DOM **vẫn có cùng `nav`, `ul`, `li`, `a`**.
2. CSSOM vẫn có quy tắc `@media` và các declaration.
3. **Điều kiện media phù hợp thay đổi**, khiến computed `display` của `ul` có thể đổi từ flex sang block.
4. Cây layout/vị trí các hộp thay đổi; có thể xảy ra layout/paint lại.
5. Accessibility tree thường **giữ role/name của điều hướng và liên kết**, trừ khi có thay đổi hiển thị hoặc các thuộc tính ảnh hưởng ngữ nghĩa khác.

**Responsive layout không cần đồng nghĩa responsive DOM.** Giữ cùng HTML ngữ nghĩa thường tốt hơn việc xóa/nhân đôi nhiều phiên bản nội dung chỉ để thay bố cục.

### Cạm bẫy: hai thanh điều hướng cùng tồn tại

~~~html
<nav class="desktop-nav">...</nav>
<nav class="mobile-nav">...</nav>
~~~

Nếu CSS không tải hoặc breakpoint bị cấu hình sai, người dùng có thể thấy **hai khối điều hướng trùng lặp**; trình đọc màn hình có thể nhận hai vùng có cùng liên kết khi cả hai được hiển thị trong accessibility tree. Nếu thật sự cần hai cấu trúc, phải quản lý trạng thái ẩn/hiện, focus và tên landmark nhất quán; nhưng giải pháp **một cấu trúc HTML, nhiều layout CSS** thường ít rủi ro hơn.

## 21. Tài nguyên tải chậm: DOM, CSSOM, hiển thị và trợ năng có thể thay đổi theo thời gian

Một trang tải dần:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tìm bài học</title>
    <link rel="stylesheet" href="/css/site.css">
    <script src="/js/enhance.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Tìm bài học HTML</h1>
      <form action="/tim-bai" method="get">
        <label for="q">Từ khóa</label>
        <input id="q" name="q" type="search" required>
        <button type="submit">Tìm kiếm</button>
      </form>
    </main>
  </body>
</html>
~~~

### Trình tự khái quát

1. Trình duyệt nhận byte HTML và bắt đầu **phân tích thành DOM**.
2. Khi gặp `link rel="stylesheet"`, nó **yêu cầu CSS**; tài nguyên có thể ảnh hưởng tới thời điểm render và thực thi một số script.
3. CSS được tải/phân tích thành quy tắc trong CSSOM/style system; trình duyệt tính kiểu và layout khi đủ điều kiện.
4. Trình duyệt paint/composite nội dung ra màn hình.
5. Script `defer` có thể chạy sau khi tài liệu đã parse, thay DOM/kiểu dáng theo logic.
6. Accessibility tree được cung cấp/cập nhật từ ngữ nghĩa, trạng thái và điều kiện hiển thị tương ứng.

**Không nên hiểu đây là một hàng đợi tuyến tính tuyệt đối**: trình duyệt tải/phân tích tài nguyên song song, có thể render sớm hay trì hoãn, và cập nhật một phần pipeline tùy tình huống.

### CSS tải chậm

Một stylesheet áp dụng cho render ban đầu có thể là tài nguyên **render-blocking**. Nếu đường truyền chậm, trình duyệt có thể trì hoãn lần paint đầu tiên để tránh hiện nội dung chưa có style; cách chính xác phụ thuộc loại CSS, media và browser.

Nhưng **HTML nguồn vẫn cần có nội dung thật**. Nếu CSS lỗi hoàn toàn, người dùng vẫn nên thấy heading, label, button, list, table và nội dung bằng định dạng mặc định của trình duyệt.

### JavaScript tải chậm hoặc không tải

Script chạy sau có thể thay DOM/ARIA/style. Nhưng nếu ứng dụng **chỉ tạo form hoặc nội dung chính bằng script**, khi bundle không tải người dùng có thể gặp trang trống.

**Progressive enhancement**: đưa chức năng nền tảng vào HTML ban đầu, ví dụ form có `action`/`method`/`name` và nút submit; JavaScript chỉ hỗ trợ tìm kiếm tức thời, cập nhật trạng thái hoặc cải tiến UX khi có.

### `DOMContentLoaded` và `load`

`DOMContentLoaded` báo rằng tài liệu đã được parse và các script cần chạy trước mốc đó (như defer/module theo quy tắc liên quan) đã hoàn tất. Nó **không đợi tất cả hình ảnh/video**. Sự kiện `load` thường đợi nhiều tài nguyên phụ thuộc hơn, nhưng cũng không có nghĩa ứng dụng bất đồng bộ đã hoàn tất mọi tác vụ mạng sau này.

Thêm một điểm tinh tế: **stylesheet có thể trì hoãn script cần chạy**, và điều đó gián tiếp ảnh hưởng `DOMContentLoaded`. Tránh diễn giải mốc ready state đơn giản thành “mọi CSS đã có” hoặc “mọi pixel đã vẽ xong”.

### Không hứa giao diện đã hoàn tất chỉ từ DOM API

~~~javascript
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOM đã sẵn sàng cho thao tác cần thiết.");
});
~~~

Đoạn này không bảo đảm font, ảnh, dữ liệu fetch bổ sung hoặc layout cuối cùng đã ổn định. Dùng các sự kiện/trạng thái đúng với từng loại tài nguyên/tác vụ khi cần.

## 22. Hiệu năng: sửa cây nào có thể làm trình duyệt làm lại việc gì?

Một thay đổi giao diện có thể tác động nhiều công đoạn:

| Thay đổi | Công đoạn có thể cần làm lại | Ví dụ |
| --- | --- | --- |
| Thay văn bản dài hơn | Style nếu liên quan, **layout** vì kích thước đổi, paint. | `textContent` của heading đổi. |
| Thay `display: none` thành `block` | Style, tạo/bỏ hộp, **layout**, paint; accessibility tree cũng cập nhật. | Mở một panel. |
| Thay màu nền | Style/paint; thường không cần đổi vị trí hộp. | `background-color`. |
| Di chuyển bằng `transform` | Có thể tối ưu ở giai đoạn composite; không nhất thiết layout lại. | Animation `translateX()`. |
| Thay `aria-label` | Accessibility metadata cập nhật; thường **không cần layout** nếu văn bản nhìn thấy không đổi. | Đổi tên mô tả một nút icon. |
| Bật `disabled` của input | Trạng thái tương tác/a11y, có thể style/paint qua `:disabled`. | Khóa một trường form. |
| Thay `width` | Thường cần layout và paint liên quan. | Kéo rộng một panel. |

Đây là **xu hướng của browser engine**, không phải đảm bảo mọi thao tác chỉ kích hoạt đúng một danh sách bước. Compositing layers và optimizations còn tùy cấu trúc trang, thuộc tính CSS, phần cứng và trạng thái cache.

### Tránh layout thrashing

Ví dụ kém:

~~~javascript
const items = document.querySelectorAll(".card");

for (const item of items) {
  item.style.width = "60%";
  // Đọc kích thước ngay sau mỗi lần ghi có thể khiến browser
  // phải tính lại style/layout nhiều lần.
  console.log(item.getBoundingClientRect().width);
}
~~~

Mẫu tốt hơn là **gom các lần đọc và ghi** khi có thể, hoặc dùng CSS layout để browser tự giải quyết:

~~~css
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(16rem, 100%), 1fr));
  gap: 1rem;
}
~~~

Performance là một lớp bổ sung; **đừng hi sinh ngữ nghĩa hoặc loại nội dung khỏi accessibility tree chỉ để “vẽ nhanh hơn”**. Một trang đạt tốc độ tốt nhưng không dùng được với bàn phím/trình đọc màn hình vẫn chưa hoàn thành mục tiêu.

## 23. Kiểm tra từng cây bằng Developer Tools

### A. Elements / DOM

Mở Developer Tools → **Elements**:

- Có `main`, `h1`, `button`, `label`, `input` đúng vị trí không?
- Các thẻ `html`/`body`/`tbody` có thể do parser chèn?
- Có nút nào được JavaScript thêm/xóa sau tải?
- `hidden`, `aria-hidden`, `inert`, `disabled` ở giá trị nào?
- Phần tử nằm trong document tree, Shadow DOM hay `template.content`?

**Elements hiển thị DOM hiện tại**, không phải mã nguồn byte-for-byte. Dùng View Source hoặc Network Response khi cần biết server trả gì.

### B. Styles/Computed / CSSOM và computed style

Chọn một phần tử rồi kiểm tra:

- Những quy tắc CSS nào áp dụng hoặc bị gạch bỏ do cascade?
- `display`, `visibility`, `opacity` có giá trị **computed** gì?
- Một `@media` có đang được áp dụng theo viewport không?
- Có inline style hoặc class JavaScript thêm?
- Có ảnh hưởng từ user-agent stylesheet?

**Styles và Computed không giống tab DOM:** đây là góc nhìn kiểu dáng. Tên và layout panel có thể khác giữa Chrome, Firefox và Safari.

### C. Layout/Box model/Rendering

- Kiểm tra **Box Model** của phần tử và kích thước theo viewport.
- Dùng highlight layout cho Grid/Flex khi cần.
- So sánh `display:none` với `visibility:hidden`: vùng nào chiếm chỗ?
- Xem paint/layout trong công cụ Performance khi đang chẩn đoán vấn đề hiệu năng.

Không phải mọi trình duyệt đều có “render tree viewer” mở công khai. Dùng các panel DOM, Computed, Layout và Performance để suy ra điều đang xảy ra.

### D. Accessibility / Accessibility tree

Chọn nút và mở panel **Accessibility** hoặc công cụ tương ứng:

- Role có phải `button`/`link`/`heading` đúng như ý định?
- Accessible name là gì? Từ text, `label`, `alt` hay ARIA?
- State `expanded`, `disabled`, `checked`, `invalid` có đúng?
- Phần tử có bị ignored/hidden khỏi cây trợ năng không?
- Nút focusable có hiển thị và có tên dễ hiểu không?

Sau đó **kiểm thử bằng bàn phím và screen reader thật**. Một snapshot accessibility tree giúp phát hiện lỗi nhưng không bảo đảm mọi tổ hợp công nghệ hỗ trợ hành xử giống nhau.

## 24. Bảng lệnh Console thực hành

Dùng một trang test với các phần tử:

~~~html
<main>
  <h1>Thực hành bốn cây</h1>
  <button id="action" type="button">Tiếp tục</button>
  <p id="notice">Thông điệp đang hiển thị.</p>
  <p id="hidden-info" hidden>Thông tin chưa mở.</p>
</main>
~~~

### 1. Xem cấu trúc DOM

~~~javascript
const action = document.querySelector("#action");

console.log(action?.parentElement?.tagName);
console.log(action?.textContent);
console.log(document.querySelector("#hidden-info")?.textContent);
~~~

`#hidden-info` vẫn được DOM API đọc dù đang `hidden`.

### 2. Xem computed style

~~~javascript
const notice = document.querySelector("#notice");
if (notice) {
  const style = getComputedStyle(notice);
  console.log(style.display, style.visibility, style.opacity);
}
~~~

### 3. Đo hộp bố trí

~~~javascript
if (notice) {
  const rect = notice.getBoundingClientRect();
  console.log({ x: rect.x, y: rect.y, width: rect.width, height: rect.height });
}
~~~

### 4. So sánh ba cách thay đổi

~~~javascript
if (notice) {
  // Thay nội dung DOM (và có thể đổi thông tin a11y).
  notice.textContent = "Thông điệp đã cập nhật.";

  // Thay inline style và computed rendering.
  notice.style.background = "lightyellow";

  // Thêm trạng thái ARIA. Chỉ minh họa: không dùng aria-hidden
  // cho nội dung quan trọng nếu không có thay thế tương đương.
  // notice.setAttribute("aria-hidden", "true");
}
~~~

### 5. Kiểm tra focus, không giả làm trình đọc màn hình

~~~javascript
console.log("Phần tử đang focus:", document.activeElement);
~~~

`document.activeElement` giúp xem focus trong DOM chính, nhưng với Shadow DOM có thể cần kiểm tra `shadowRoot.activeElement` và các quy tắc focus delegation. **Không có lệnh Console đơn giản nào đọc đầy đủ trải nghiệm screen reader**; phải kiểm tra Accessibility panel và công nghệ hỗ trợ thật.

## 25. Ví dụ hoàn chỉnh: trang HTML bền vững, JS chỉ tăng cường

Mẫu sau minh họa sự liên hệ giữa bốn lớp mà không phụ thuộc JavaScript để người dùng **đọc danh sách hoặc gửi tìm kiếm**. Khi JS chạy, nó hỗ trợ lọc ngay trên trang và dùng status ngắn để thông báo kết quả.

### HTML: cấu trúc và ngữ nghĩa có sẵn

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thư viện bài học HTML</title>
    <link rel="stylesheet" href="/css/library.css">
    <script src="/js/library.js" defer></script>
  </head>
  <body>
    <header>
      <h1>Thư viện bài học HTML</h1>
    </header>

    <main>
      <section aria-labelledby="search-heading">
        <h2 id="search-heading">Tìm bài học</h2>
        <form id="lesson-search"
              action="/tim-bai"
              method="get">
          <label for="lesson-query">Từ khóa bài học</label>
          <input id="lesson-query"
                 name="q"
                 type="search"
                 autocomplete="off">
          <button type="submit">Tìm kiếm</button>
        </form>
        <p id="search-status" role="status"></p>
      </section>

      <section aria-labelledby="results-heading">
        <h2 id="results-heading">Bài học hiện có</h2>
        <ul id="lesson-list">
          <li data-keywords="html co ban">
            <a href="/html/co-ban">HTML cơ bản</a>
          </li>
          <li data-keywords="bieu mau html">
            <a href="/html/bieu-mau">Biểu mẫu HTML</a>
          </li>
          <li data-keywords="dom va cssom">
            <a href="/html/dom">DOM và CSSOM</a>
          </li>
          <li data-keywords="aria kha nang tiep can">
            <a href="/html/aria">ARIA và khả năng tiếp cận</a>
          </li>
        </ul>
      </section>

      <details>
        <summary>Giải thích nhanh cách lọc</summary>
        <p>
          Nếu JavaScript hoạt động, trang lọc các bài học đang hiện.
          Nếu không, biểu mẫu gửi từ khóa tới trang kết quả của máy chủ.
        </p>
      </details>
    </main>
  </body>
</html>
~~~

Ở HTML trên:

- `h1`, `h2`, `section`, `ul`, `li`, `a` tạo cấu trúc ngữ nghĩa.
- `label`/`input name="q"` và form GET có thể gửi từ khóa **không cần JavaScript**.
- `details`/`summary` có hành vi đóng/mở native.
- `p#search-status` có sẵn trong DOM để script cập nhật status mà không chuyển focus.
- Các liên kết bài học là nội dung thật, không phải một danh sách được JS tạo hoàn toàn.

Các URL `/css/library.css`, `/js/library.js`, `/tim-bai` và `/html/...` đều **là minh họa**. Trang sản phẩm thật phải cung cấp file và tuyến tương ứng; nếu không có server xử lý `/tim-bai`, fallback GET không tự có kết quả.

### CSS tùy chọn: chỉ thay bố cục và giao diện

~~~css
body {
  font: 1rem/1.5 system-ui, sans-serif;
  max-width: 52rem;
  margin: 0 auto;
  padding: 1rem;
}

form {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: 0.5rem;
}

form label {
  flex-basis: 100%;
}

input,
button {
  font: inherit;
  padding: 0.5rem;
}

button:focus-visible,
a:focus-visible,
summary:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}

#lesson-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(14rem, 100%), 1fr));
  gap: 0.75rem;
  padding-left: 1.25rem;
}

#lesson-list a {
  display: block;
  padding: 0.75rem;
  border: 1px solid #777;
}
~~~

CSS này có thể thay **CSSOM, computed style, hộp layout, paint**, nhưng danh sách liên kết vẫn là `ul/li/a` trong DOM. Nếu stylesheet bị chặn, trình duyệt dùng kiểu mặc định; nội dung, nhãn và thao tác vẫn giữ ý nghĩa.

### JavaScript tăng cường: lọc tại chỗ khi có thể

~~~javascript
const form = document.querySelector("#lesson-search");
const query = document.querySelector("#lesson-query");
const status = document.querySelector("#search-status");
const items = [...document.querySelectorAll("#lesson-list > li")];

function normalize(text) {
  return text.trim().toLowerCase();
}

if (form && query && status && items.length > 0) {
  form.addEventListener("submit", (event) => {
    // Chỉ chặn GET native khi logic lọc client đã sẵn sàng.
    event.preventDefault();

    const keyword = normalize(query.value);
    let matched = 0;

    for (const item of items) {
      const searchText = normalize(item.dataset.keywords || "");
      const shouldShow = searchText.includes(keyword);
      item.hidden = !shouldShow;
      if (shouldShow) matched++;
    }

    const message = matched === 0
      ? "Không tìm thấy bài học phù hợp."
      : "Có " + matched + " bài học phù hợp.";

    if (status.textContent !== message) {
      status.textContent = message;
    }
  });
}
~~~

Để đơn giản, `data-keywords` đã được viết **không dấu** và hàm `normalize()` chỉ chuyển chữ thường, loại khoảng trắng hai đầu. Tìm kiếm tiếng Việt có dấu/không dấu đầy đủ cần thuật toán riêng, không được ngầm cho rằng mọi từ khóa đều khớp.

### Khi người dùng submit trong chế độ JS hoạt động

1. DOM: các `li` vẫn tồn tại; những mục không khớp được đặt `hidden`.
2. CSS/layout: các mục hidden thông thường không tạo hộp bố trí, nên grid bố trí lại các mục còn hiện.
3. Accessibility tree: các mục bị ẩn không còn được công bố như các liên kết có thể điều hướng, trong khi các mục hiện còn role link.
4. Status: `role="status"` cập nhật số kết quả để người dùng trình đọc màn hình biết điều gì vừa thay đổi **mà không mất focus ở nút submit**.
5. CSSOM stylesheet **không cần thay** khi thay `hidden`, dù computed style và cây bố trí của từng phần tử có thể đổi.

### Khi CSS hoặc JavaScript lỗi

| Tình huống | Điều người dùng còn có |
| --- | --- |
| Không có CSS | Vẫn có heading, label/input/button, các liên kết, summary/details native. |
| Không có JavaScript | Vẫn xem toàn bộ danh sách, form GET gửi `q` đến server, details vẫn mở được. |
| CSS và JS đều lỗi | HTML gốc vẫn có cấu trúc ngữ nghĩa và khả năng tương tác native. |
| Mạng chậm | Phần HTML đã tải được có thể dùng được theo khả năng hiện tại; tránh tạo giao diện trống chỉ chờ JS. |
| Server xử lý tìm kiếm lỗi | Cần trang HTML kết quả/lỗi rõ ràng, không nói tìm kiếm thành công khi chưa có phản hồi. |

**Đừng dùng `hidden` cho những thông tin nền tảng chưa có đường truy cập**. Ở đây danh sách mặc định đang hiện; JS chỉ ẩn mục **sau thao tác lọc chủ động** của người dùng.

## 26. Tình huống debug thường gặp

### Tình huống A: “Tôi thấy nút trong Elements nhưng Tab không tới”

Kiểm tra:

1. Nó có thật là `<button>` hoặc điều khiển native không? Hay chỉ là `div` được trang trí?
2. Có `hidden`, `display:none` hoặc `visibility:hidden` từ CSS không?
3. Có `disabled` hoặc tổ tiên `inert` không?
4. Nó có `tabindex="-1"` hay bị script quản lý focus không?
5. Nút có ở trong Shadow DOM hoặc dialog đang đóng không?

**Không kết luận “DOM đã có thì Tab phải tới”.** Thứ tự focus có quy tắc riêng và có thể bị ảnh hưởng bởi tính khả dụng của vùng.

### Tình huống B: “Trình đọc màn hình không nhận ra vùng tôi đang nhìn thấy”

Kiểm tra:

1. Có `aria-hidden="true"` trên chính vùng hoặc tổ tiên không?
2. Nội dung có phải hoàn toàn được vẽ bằng CSS `content` hoặc ảnh nền không?
3. Có thiếu role/name native như `label` cho input, `alt` cho ảnh không?
4. Có `display: contents` trên phần tử ngữ nghĩa trong browser bị ảnh hưởng không?
5. Có đang dùng `div` với handler click thay vì `button` không?
6. Có lớp nội dung trùng, một bản bị ẩn sai hay không?

Sửa **nguồn ngữ nghĩa** trước khi thêm nhiều thuộc tính ARIA. Khi đã có `button`, `label`, `a href` đúng, thường không cần ghi đè role.

### Tình huống C: “Trang nhìn như bị mất một đoạn văn, nhưng JS vẫn tìm thấy”

Kiểm tra:

- `display:none` hoặc thuộc tính `hidden`?
- `visibility:hidden` hoặc `opacity:0`?
- Nội dung nằm ngoài viewport do vị trí/transform?
- Văn bản cùng màu với nền?
- Có phần tử khác che lên?
- CSS bị tải lỗi hoặc một media query khác đang áp dụng?

`querySelector` tìm thấy phần tử chỉ xác nhận **nó có trong DOM**, không xác nhận nó được vẽ.

### Tình huống D: “Layout đúng mà heading/list không có ngữ nghĩa”

Một đoạn được làm chữ to bằng CSS:

~~~html
<div class="title">Bài học HTML</div>
~~~

~~~css
.title { font-size: 2rem; font-weight: bold; }
~~~

Về thị giác giống tiêu đề, nhưng không trở thành **`h1` heading level 1** trong accessibility tree chỉ vì CSS. Viết:

~~~html
<h1>Bài học HTML</h1>
~~~

Rồi CSS tùy biến kích thước nếu cần. **Kiểu chữ không thay cấp heading**.

## 27. Quy trình chẩn đoán từ nguồn tới công nghệ hỗ trợ

Khi có lỗi “phần tử không hiển thị hoặc không tiếp cận được”, hãy làm theo một quy trình có thể lặp lại:

1. **Đọc HTML nguồn** hoặc Network Response để xác định phần tử đã được gửi hay chưa; xem script có sinh nó về sau không.
2. **Mở Elements** và tìm phần tử. Nếu không có trong DOM, kiểm tra HTML parser/JS/template/Shadow DOM.
3. **Kiểm tra thuộc tính HTML** như `hidden`, `disabled`, `inert`, `aria-hidden`, `name`, `id`, `role`.
4. **Mở Styles/Computed**, đọc `display`, `visibility`, `opacity`, các selector đang thắng và media query.
5. **Xem Layout/Box Model** để biết có hộp hay không, có nằm ngoài viewport hoặc bị che không.
6. **Mở Accessibility** để kiểm tra role, name, description, state, quan hệ, ignored reasons.
7. **Thử Tab/Enter/Space** và trình đọc màn hình: có thể thực hiện nhiệm vụ không?
8. **Thử tắt CSS**: cấu trúc, nội dung, nhãn và cách dùng còn tốt không?
9. **Thử tắt JavaScript**: nội dung thiết yếu/form native còn hoạt động và có fallback server không?
10. **Thử điều kiện mạng chậm/lỗi** để đảm bảo không báo thành công giả, không làm trang trống và không mất đường phục hồi.
11. **Sửa ở đúng lớp gây lỗi**: markup/ARIA, CSS/layout, JS state hoặc backend — không dùng CSS để chữa lỗi ngữ nghĩa, không dùng ARIA để chữa lỗi tương tác.
12. **Kiểm thử lại đủ bốn góc nhìn** sau thay đổi.

### Sơ đồ quyết định ngắn

~~~text
Không thấy / không thao tác được một phần tử
                 |
                 v
          Có trong DOM?
          /          \
        Không         Có
         |             |
         v             v
     HTML parser /   Có box và được paint?
     JS / template    /          \
                     Không        Có
                      |            |
                      v            v
                 CSS hidden /   Có role/name trong
                 layout / load  accessibility tree?
                                  /        \
                                Không       Có
                                 |           |
                                 v           v
                             HTML/ARIA/   Kiểm tra focus,
                             inert/role   events, trạng thái
                                          và công nghệ hỗ trợ
~~~

Sơ đồ này giản lược nhiều trường hợp chồng lấn, ví dụ `opacity:0` vẫn có hộp nhưng không hiện pixel, hoặc role/name đúng nhưng điều khiển bị inert. Vì vậy, **không bỏ qua bước kiểm tra thực tế**.

## 28. Sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao dễ gây lỗi | Cách sửa |
| --- | --- | --- |
| Nghĩ mọi DOM element tạo đúng một box. | `display:none` không có box; `display:contents` bỏ box host; text có thể chia nhiều fragment. | Phân biệt DOM tree với box/layout tree. |
| Nghĩ một element có trong DOM thì chắc nhìn thấy. | CSS, hidden, viewport, chồng lấp có thể ngăn hiển thị. | Xem Computed và Layout, không chỉ Elements. |
| Nghĩ CSSOM chính là computed style. | CSSOM biểu diễn rules; cascade/computation còn phụ thuộc bối cảnh. | Kiểm tra rules và `getComputedStyle()` riêng. |
| Nghĩ render tree giống accessibility tree. | Một cây phục vụ layout/pixel; cây kia phản ánh ngữ nghĩa và tương tác. | Kiểm tra cả Layout lẫn Accessibility. |
| Nghĩ accessibility tree là ảnh chụp pixel. | Role/name/state được tính từ HTML, ARIA và trạng thái. | Dùng semantic HTML làm nền. |
| Dùng `font-size` thay `h1`/`h2`. | Chữ to không tạo heading role/level. | Viết heading đúng cấp rồi trang trí bằng CSS. |
| Dùng `div onclick` thay `button`. | Có thể thiếu Tab, Enter/Space, role và name. | Dùng button native. |
| Dùng `display:none` để vô hiệu hóa một input trong form. | Input ẩn có thể vẫn gửi dữ liệu nếu không disabled. | Dùng cơ chế form phù hợp và kiểm tra backend. |
| Dùng `opacity:0` để ẩn nút tương tác. | Nút có thể vẫn nhận Tab/click dù vô hình. | Dùng hidden/disabled/inert tùy mục tiêu. |
| Dùng `aria-hidden=true` trên nút có thể focus. | Tách nút khỏi trợ năng nhưng không khỏi tương tác. | Chỉ ẩn nội dung trang trí không tương tác. |
| Đặt `aria-hidden=true` trên cha của input cần dùng. | Hậu duệ bị ẩn khỏi trợ năng. | Không ẩn vùng có điều khiển hoạt động. |
| Chỉ dùng `aria-hidden` để khóa nền modal. | Không chặn click/focus vào nền. | Dùng modal dialog native hoặc inert theo đúng ngữ cảnh. |
| Dùng `inert` rồi không thông báo vùng không khả dụng. | Nội dung vẫn có thể nhìn thấy nhưng không tương tác/đọc được qua AT. | Có chỉ dẫn rõ bên ngoài vùng inert nếu cần. |
| Dùng `display:contents` trên danh sách/bảng không kiểm thử. | Một số browser có lỗi mất ngữ nghĩa host. | Ưu tiên layout khác hoặc thử accessibility tree. |
| Dùng `::after` để tạo toàn bộ thông tin bắt buộc. | Mất chữ khi CSS không tải; công nghệ hỗ trợ có thể không đọc. | Đưa thông tin chính vào HTML. |
| Đặt sơ đồ có ý nghĩa bằng CSS background duy nhất. | Không có `img alt` tương ứng. | Dùng hình HTML với alt hoặc văn bản tương đương. |
| Dùng `img alt=""` cho ảnh hướng dẫn quan trọng. | Người dùng công nghệ hỗ trợ mất thông tin. | Viết alt theo ý nghĩa trong ngữ cảnh. |
| Ghi `role="button"` rồi nghĩ có keyboard native. | ARIA không tạo click/Space/Enter hoặc focus. | Ưu tiên button, a, input native. |
| Nhầm `aria-pressed` với CSS class. | Một cái mang trạng thái a11y, cái kia chủ yếu dùng cho style. | Giữ state nghiệp vụ, DOM, ARIA và style đồng bộ. |
| Đổi chữ nút mà không cập nhật trạng thái expanded. | UI và thông tin công bố có thể mâu thuẫn. | Quản lý `hidden` + `aria-expanded` nhất quán. |
| Đóng panel khi focus đang ở nút con bên trong. | Focus có thể bị mất vị trí/ẩn. | Chuyển focus có chủ đích nếu nó nằm trong vùng bị đóng. |
| Nghĩ mọi cập nhật DOM tự được screen reader đọc ngay. | Không phải DOM mutation nào cũng là live notification. | Dùng `role="status"` khi cần công bố trạng thái. |
| Nghĩ `DOMContentLoaded` nghĩa mọi ảnh/CSS/pixel đã xong. | Các tài nguyên và quá trình render có mốc khác nhau. | Dùng tín hiệu đúng với tác vụ; hiểu ảnh hưởng của stylesheet/script. |
| Đọc `cssRules` cross-origin rồi kết luận CSS lỗi khi bị từ chối. | SecurityError có thể chỉ là cơ chế bảo mật. | Xem Network/Computed thay vì đòi truy cập rules. |
| Dùng `getBoundingClientRect()` để quyết định có trong a11y tree. | Hình học không quyết định role/name/exposure. | Xem Accessibility panel và thử screen reader. |
| Xây toàn bộ trang bằng script dù HTML gốc có thể làm được. | JS hỏng khiến nội dung/form mất chức năng. | Server render HTML chính, nâng cao bằng JS. |

## 29. Bài tập thực hành

**Hướng dẫn:** Mỗi bài yêu cầu phân biệt rõ **DOM**, **CSSOM/computed style**, **render/layout** và **accessibility**. Trả lời bằng lập luận trước khi kiểm tra bằng DevTools. Các đường dẫn API/endpoint trong ví dụ chỉ minh họa.

### Bài 1 — Điền chức năng của bốn cây

Hãy ghép:

1. DOM.
2. CSSOM.
3. Cây box/layout/hiển thị.
4. Cây khả năng tiếp cận.

Với các mô tả:

- A. Đối tượng có role “button”, tên “Đăng ký”, trạng thái disabled.
- B. Nút `main` chứa `h1`, `p` và `button`.
- C. Rule `button:hover { background: navy }`.
- D. Hộp nút rộng 120 px, cao 40 px, đặt tại một vị trí trên viewport.

Giải thích vì sao **không** có mối quan hệ một DOM node = một box = một accessibility node ở mọi trường hợp.

### Bài 2 — Năm cách ẩn có giống nhau không?

Cho năm vùng độc lập:

~~~html
<button id="a" style="display:none">Nút A</button>
<button id="b" style="visibility:hidden">Nút B</button>
<button id="c" style="opacity:0">Nút C</button>
<button id="d" aria-hidden="true">Nút D</button>
<div id="wrapper-e" inert>
  <button id="e">Nút E</button>
</div>
~~~

Với từng nút, xác định:

1. Có còn DOM node không?
2. Có còn hộp layout và nhìn thấy không?
3. Có thể nhận focus bằng Tab hoặc tương tác thông thường không?
4. Trong accessibility tree thường còn không?
5. Trường hợp nào là **sai nghiêm trọng** nếu nút vẫn là thao tác bắt buộc?

### Bài 3 — Một vùng hidden còn gửi form không?

Cho:

~~~html
<form id="settings" action="/luu" method="get">
  <input id="mode" name="mode"
         value="basic"
         style="display:none">
  <input id="secret" name="secret"
         value="not-sent" disabled>
  <button type="submit">Gửi</button>
</form>
~~~

Hãy dự đoán `new FormData(document.querySelector("#settings"))` sẽ có những entry nào trong trường hợp thông thường. Vì sao ẩn bằng CSS khác với `disabled`? Có nên gửi dữ liệu nhạy cảm bằng input chỉ được che đi không?

### Bài 4 — Chỉ có chữ to chưa phải heading

Cho:

~~~html
<div class="main-title">Học HTML ngữ nghĩa</div>
<div class="sub-title">Các bài thực hành</div>
~~~

~~~css
.main-title { font-size: 2rem; font-weight: bold; }
.sub-title { font-size: 1.5rem; font-weight: bold; }
~~~

Hãy giải thích vì sao cây layout có thể trông như heading nhưng accessibility tree không có đúng heading level. Viết lại HTML giữ khả năng đọc khi CSS lỗi.

### Bài 5 — CSSOM và computed style

Cho:

~~~html
<button id="run" class="primary">Chạy bài tập</button>
~~~

~~~css
button { color: blue; }
button.primary { color: red; }
@media (max-width: 40rem) {
  button.primary { color: green; }
}
~~~

Trong giả định các quy tắc có cùng origin/importance/layer, không có style khác ghi đè:

1. CSSOM lưu những quy tắc nào?
2. Khi viewport rộng hơn `40rem`, màu computed thường là gì?
3. Khi viewport không quá `40rem`, màu computed thường là gì?
4. DOM có phải tạo lại nút button khi media query thay đổi không?
5. Thuộc tính color này có tự đổi role/name của nút không?

### Bài 6 — `display: contents` trong danh sách

Cho:

~~~html
<ul>
  <li class="contents">
    <a href="/html">HTML</a>
  </li>
</ul>
~~~

~~~css
.contents { display: contents; }
~~~

Giải thích:

1. `li` có bị xóa khỏi DOM không?
2. Hộp của `li` và hộp của `a` có quan hệ thế nào?
3. Theo mục tiêu của chuẩn, role list item có nên mất chỉ vì `display:contents` không?
4. Vì sao cần kiểm thử ở trình duyệt mục tiêu?
5. Nêu một phương án bố cục ít rủi ro hơn nếu chỉ muốn thay khoảng cách.

### Bài 7 — Nội dung chỉ được tạo bằng CSS

Cho:

~~~html
<label for="email">Email</label>
<input id="email" name="email" type="email" class="required-field">
~~~

~~~css
.required-field::after { content: " (bắt buộc)"; }
~~~

Hãy nêu:

1. Vì sao đoạn trên không phải cách đáng tin để thể hiện yêu cầu bắt buộc?
2. `::after` có thành một Text node trong DOM không?
3. Trình đọc màn hình có luôn đọc được nội dung CSS-generated không?
4. Viết lại HTML để cả người nhìn thấy và công nghệ hỗ trợ hiểu yêu cầu, đồng thời browser hỗ trợ validation native.

### Bài 8 — Ảnh nền và `img alt`

Một trang hướng dẫn chỉ đặt sơ đồ hệ thống bằng:

~~~html
<div class="diagram"></div>
~~~

~~~css
.diagram {
  background: url("/images/diagram.png") center / contain no-repeat;
  height: 18rem;
}
~~~

Hãy phân tích sự khác biệt giữa DOM, CSSOM, render và accessibility tree. Sửa bằng HTML có `img`/`alt` hoặc mô tả tương đương khi sơ đồ truyền thông tin cốt lõi; giải thích điều gì còn lại khi CSS hoặc ảnh không tải.

### Bài 9 — Đồng bộ nút mở/đóng

Cho:

~~~html
<button type="button" id="toggle"
        aria-expanded="false"
        aria-controls="panel">Hiện chi tiết</button>
<section id="panel" hidden>
  <h2>Chi tiết</h2>
  <a href="/html/dom">Đọc thêm DOM</a>
</section>
~~~

Viết JavaScript:

1. Bấm nút thì đổi `panel.hidden`.
2. Cập nhật `aria-expanded` cùng trạng thái.
3. Đổi chữ nút đúng ý định.
4. Nếu đóng khi focus đang ở liên kết bên trong panel, chuyển focus về nút.
5. Giải thích ảnh hưởng đến DOM, layout và accessibility tree khi mở panel.

### Bài 10 — Dùng `details` thay widget JavaScript

Tạo một phần FAQ “DOM có phải cây hiển thị không?” với `<details>` và `<summary>`. Giải thích trạng thái nào thay đổi khi người dùng mở nó và vì sao mẫu native phù hợp hơn một `div onclick` nếu chỉ cần mở/đóng nội dung.

### Bài 11 — Chẩn đoán nút vô hình vẫn được Tab tới

Người dùng báo: “Tôi nhấn Tab rồi focus nhảy vào khoảng trống. Trong Elements có nút `#submit-hidden`; ở Styles nó có `opacity: 0`, và không thấy thuộc tính `disabled`.”

Hãy đề xuất:

1. Cách xác minh vấn đề bằng DOM, Computed, Layout và Accessibility.
2. Cách sửa nếu nút **không còn được dùng**.
3. Cách sửa nếu nút **phải có thể sử dụng**.
4. Vì sao không nên chỉ thêm `aria-hidden="true"` lên nút để “ẩn cho xong”?

### Bài 12 — Trang dùng được khi tài nguyên lỗi

Viết khung tài liệu HTML tiếng Việt cho một thư viện bài học:

- Có doctype, `html lang="vi"`, `meta charset`, `title`, `main` và heading đúng cấp.
- Có form tìm kiếm GET với `label`, `name="q"` và nút submit.
- Có danh sách ít nhất hai liên kết bài học trong HTML nguồn.
- Có vùng `role="status"` trống sẵn cho JS nâng cao.
- Có `details`/`summary` mô tả cách tìm bài.
- CSS chỉ cải thiện bố cục và không chứa thông tin cốt lõi.

Giải thích điều gì còn hoạt động khi CSS/JS không tải và vì sao cây khả năng tiếp cận vẫn có heading, link, label, button.

### Bài 13 — Quy trình kiểm tra bốn lớp

Giả sử một nhóm báo lỗi: “Mục ‘Nộp bài’ nhìn giống nút nhưng không kích hoạt bằng Space; một lời gợi ý chỉ hiện trong CSS; form gửi giá trị của input đang ẩn; và ở màn hình nhỏ các liên kết sắp xếp khác nhưng vẫn có cùng nhãn.”

Hãy xây dựng quy trình debug ít nhất tám bước để chỉ ra:

- Vấn đề nào thuộc HTML/DOM/ngữ nghĩa.
- Vấn đề nào thuộc CSSOM/layout.
- Vấn đề nào thuộc accessibility tree/focus.
- Vấn đề nào thuộc quy tắc form submission.
- Phương án kiểm tra trong DevTools và thử không CSS/JS.

### Bài 14 — Phân biệt thay đổi DOM, style, layout và accessibility

Giả sử mã:

~~~javascript
const button = document.querySelector("#save");

if (button) {
  button.textContent = "Đã lưu";
  button.classList.add("success");
  button.setAttribute("aria-pressed", "true");
}
~~~

Hãy nêu cho từng dòng:

1. DOM thay đổi điều gì?
2. CSSOM có bắt buộc bị sửa không?
3. Layout/paint có thể thay đổi ra sao?
4. Accessible name/state có thể cập nhật thế nào?
5. Vì sao đây **chưa đủ** để chứng minh dữ liệu đã thật sự được server lưu?

## 30. Đáp án tự đối chiếu

### Bài 1 — Chức năng của bốn cây

Ghép:

- **1 → B:** DOM có `main` chứa `h1`, `p`, `button`.
- **2 → C:** CSSOM biểu diễn quy tắc `button:hover` và declaration CSS.
- **3 → D:** layout/box tree quyết định kích thước, vị trí của hộp nút.
- **4 → A:** accessibility tree diễn tả role button, tên “Đăng ký”, state disabled.

Không có quan hệ một–một vì:

1. `display: none`: DOM node còn, layout box thường không có.
2. `display: contents`: host DOM node còn, không có principal box của host.
3. Text node/pseudo-element có thể có fragment/hộp hiển thị mà không tương ứng một element riêng.
4. Wrapper `div` không mang ngữ nghĩa có thể bị loại/gộp khỏi accessibility tree, trong khi button con vẫn có role/name.

### Bài 2 — So sánh năm cách ẩn

| Nút | DOM | Box/hiển thị | Focus/tương tác | Khả năng tiếp cận |
| --- | --- | --- | --- | --- |
| A: `display:none` | Có | Không box, không vẽ | Không tương tác khi đang ẩn | Thường không ở cây trợ năng. |
| B: `visibility:hidden` | Có | Còn box chiếm chỗ nhưng không vẽ | Thường không focus/click | Thường bị loại. |
| C: `opacity:0` | Có | Còn box nhưng trong suốt | **Có thể Tab/click** | Thường vẫn có role/name. |
| D: `aria-hidden=true` | Có | Còn box, vẫn nhìn thấy | **Có thể Tab/click** | Bị yêu cầu loại khỏi cây trợ năng. |
| E: tổ tiên `inert` | Có | Vẫn có thể nhìn thấy | Không tương tác/focus theo cơ chế inert | Bị loại khỏi cây trợ năng. |

Mẫu D **đặc biệt sai** vì nút vẫn focus được mà bị ẩn khỏi công nghệ hỗ trợ. Mẫu C cũng sai nếu bạn chủ định ẩn hẳn hành động. Mẫu A/B/E đều không phù hợp nếu đây là nút **bắt buộc phải thao tác ngay** mà không có đường thay thế.

Với `visibility:hidden`, xét thêm kiểu kế thừa và khả năng phần tử con override `visibility:visible` khi phân tích cây phức tạp.

### Bài 3 — FormData của trường bị ẩn

Trong trường hợp thông thường:

~~~javascript
const form = document.querySelector("#settings");
const entries = [...new FormData(form).entries()];
console.log(entries); // [["mode", "basic"]]
~~~

`mode` vẫn là successful control vì chỉ bị ẩn **bằng CSS**; `secret` bị `disabled` nên không gửi. Không dùng CSS để kiểm soát quyền hoặc che dữ liệu bí mật. Mọi giá trị trong HTML/DOM có thể bị xem/sửa trên client. **Máy chủ phải kiểm tra quyền, xác thực dữ liệu và không đặt bí mật trong markup công khai**.

### Bài 4 — Heading có ngữ nghĩa

Một `div` với chữ lớn có thể tạo hộp trông giống tiêu đề, nhưng **không tự có heading role/level**. Sửa:

~~~html
<main>
  <h1>Học HTML ngữ nghĩa</h1>
  <section aria-labelledby="practice-heading">
    <h2 id="practice-heading">Các bài thực hành</h2>
    <p>Chọn một bài phù hợp để bắt đầu.</p>
  </section>
</main>
~~~

CSS có thể thay cỡ chữ nhưng cấu trúc heading và cấp vẫn tồn tại khi stylesheet không tải.

### Bài 5 — CSSOM và computed style

1. CSSOM chứa các quy tắc `button`, `button.primary` và nhóm `@media (max-width: 40rem)`.
2. Viewport rộng hơn 40rem: computed `color` thường là **red**.
3. Viewport không quá 40rem: quy tắc trong media query áp dụng sau và cùng specificity, nên computed `color` thường là **green**.
4. DOM không cần tạo lại nút. CSSOM vẫn có nhóm media, nhưng **điều kiện áp dụng** thay đổi; computed style/paint cập nhật.
5. Role button và accessible name “Chạy bài tập” không tự thay vì màu CSS.

### Bài 6 — `display: contents`

`li` vẫn có trong DOM, nhưng theo CSS layout nó không có **principal box** của riêng mình; các hộp của con `a` vẫn có thể tham gia layout. Theo mục tiêu tiêu chuẩn, **ngữ nghĩa list item không nên bị mất chỉ vì cách bố trí**, nhưng đã có lỗi triển khai ở một số browser làm ảnh hưởng accessibility tree. Cần thử role danh sách/mục danh sách và tương tác trên trình duyệt mục tiêu.

Một phương án ít rủi ro cho khoảng cách:

~~~css
ul {
  display: grid;
  gap: 0.75rem;
}

li {
  padding: 0.5rem;
}
~~~

Giữ `li` có hộp thông thường và ngữ nghĩa native.

### Bài 7 — Chữ bắt buộc trong CSS

Pseudo-element `::after` **không phải DOM Text node** và nội dung CSS-generated không được công bố nhất quán trên mọi browser/screen reader. Hơn nữa, pseudo-element trên một số loại phần tử nhập như `input` có thể không được tạo/hiển thị như dự định. Thuộc tính `class="required-field"` cũng **không tạo validation native**.

Sửa:

~~~html
<label for="email-answer">
  Email <span>(bắt buộc)</span>
</label>
<input id="email-answer"
       name="email"
       type="email"
       required
       aria-describedby="email-answer-hint">
<p id="email-answer-hint">
  Nhập địa chỉ email để nhận tài liệu.
</p>
~~~

`required` hỗ trợ kiểm tra native; văn bản trong `label` giúp người nhìn thấy và người dùng công nghệ hỗ trợ hiểu yêu cầu, kể cả khi CSS không tải. Máy chủ vẫn kiểm tra email theo hợp đồng thật.

### Bài 8 — Sơ đồ nên dùng ảnh HTML có alt

Với mã ban đầu, DOM chỉ có `div.diagram` rỗng; CSSOM có quy tắc `background` và `height`; rendering có thể vẽ ảnh nền khi tệp tải thành công. Accessibility tree **không tự nhận đối tượng image có accessible name** chỉ từ đường dẫn ảnh nền CSS.

Sửa khi ảnh mang thông tin:

~~~html
<figure>
  <img src="/images/diagram.png"
       alt="Luồng: HTML tạo DOM, CSS tạo CSSOM;
            cả hai ảnh hưởng layout và render,
            trong khi ngữ nghĩa và ARIA cung cấp cây trợ năng.">
  <figcaption>Sơ đồ quan hệ các cấu trúc của trình duyệt.</figcaption>
</figure>
~~~

Văn bản `alt` phải mô tả **thông tin cần truyền trong ngữ cảnh**, không nhất thiết liệt kê mọi hình dạng/đường kẻ. Nếu sơ đồ rất phức tạp, bổ sung đoạn mô tả dài bằng HTML có cấu trúc bên cạnh. Khi CSS không tải, `img`/`alt`/`figcaption` vẫn trong DOM; khi ảnh không tải, `alt` còn giúp truyền đạt thông tin.

### Bài 9 — Nút mở/đóng đồng bộ

~~~javascript
const toggle = document.querySelector("#toggle");
const panel = document.querySelector("#panel");

if (toggle && panel) {
  toggle.addEventListener("click", () => {
    const opening = panel.hidden;

    if (!opening && panel.contains(document.activeElement)) {
      toggle.focus();
    }

    panel.hidden = !opening;
    toggle.setAttribute("aria-expanded", String(opening));
    toggle.textContent = opening
      ? "Ẩn chi tiết"
      : "Hiện chi tiết";
  });
}
~~~

Khi mở, `section` vẫn là **cùng DOM node**, chỉ đổi thuộc tính `hidden`; browser có thể tạo hộp layout và vẽ nội dung, đồng thời đưa heading/link trở lại vùng có thể tiếp cận. Nút giữ accessible name và `expanded` tương ứng. Khi đóng, liên kết bên trong không còn là nơi người dùng có thể Tab tới. Di chuyển focus về nút **chỉ khi focus đang trong panel** tránh mất vị trí.

### Bài 10 — `details` native

~~~html
<details>
  <summary>DOM có phải cây hiển thị không?</summary>
  <p>
    Không. DOM mô tả cấu trúc tài liệu.
    Cây phục vụ layout/rendering phụ thuộc thêm vào kiểu dáng CSS.
  </p>
</details>
~~~

Trạng thái `open` được trình duyệt quản lý khi người dùng kích hoạt summary; việc đóng/mở ảnh hưởng tới hộp hiển thị của nội dung và trạng thái trợ năng. Không cần script để implement phím Enter/Space, trạng thái điều khiển hay click. Khi JS không tải, FAQ vẫn hoạt động trong browser hỗ trợ HTML hiện đại.

### Bài 11 — Nút trong suốt nhưng vẫn focus được

Quy trình:

1. **Elements:** xác nhận nút `#submit-hidden` tồn tại, thuộc tính và tổ tiên.
2. **Computed:** xác nhận `opacity: 0`, kiểm tra `display`/`visibility`/`pointer-events`.
3. **Layout:** xem hộp còn kích thước và vị trí nào.
4. **Accessibility:** xem role/name và trạng thái focusable.
5. **Bàn phím:** thử Tab và kích hoạt, xác nhận có thể nhận focus trong thực tế.

Nếu nút **không còn được dùng**, hãy bỏ nó khỏi DOM hoặc đặt `hidden`/`display:none` theo trạng thái thực tế; nếu cần chặn cả một vùng tương tác, dùng `inert` phù hợp. Nếu nút **phải có thể dùng**, bỏ `opacity:0` không cần thiết và đảm bảo có tên, tương phản, dấu focus rõ.

**Không sửa chỉ bằng `aria-hidden="true"`**, vì nút vẫn có thể nhận focus/click trong khi công nghệ hỗ trợ bị yêu cầu bỏ qua, làm trải nghiệm tệ hơn.

### Bài 12 — Trang không phụ thuộc CSS/JS

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thư viện bài học HTML</title>
  </head>
  <body>
    <main>
      <h1>Thư viện bài học HTML</h1>
      <section aria-labelledby="find-heading">
        <h2 id="find-heading">Tìm bài học</h2>
        <form action="/tim-bai" method="get">
          <label for="query-answer">Từ khóa</label>
          <input id="query-answer" name="q" type="search">
          <button type="submit">Tìm kiếm</button>
        </form>
        <p role="status" id="result-status-answer"></p>
      </section>

      <section aria-labelledby="list-heading">
        <h2 id="list-heading">Bài học có sẵn</h2>
        <ul>
          <li><a href="/html/co-ban">HTML cơ bản</a></li>
          <li><a href="/html/dom">DOM và cây hiển thị</a></li>
        </ul>
      </section>

      <details>
        <summary>Hướng dẫn tìm bài học</summary>
        <p>Nhập từ khóa rồi nhấn “Tìm kiếm”.</p>
      </details>
    </main>
  </body>
</html>
~~~

CSS có thể thay bố cục mà không thay cấu trúc. JavaScript có thể thêm lọc tức thời và cập nhật `#result-status-answer`, nhưng HTML đã có nội dung, form GET, liên kết và details native. Nếu script không tải, người dùng vẫn có thể gửi `q` đến `/tim-bai`; máy chủ cần triển khai tuyến để trả trang kết quả có tiêu đề, heading, dữ liệu hoặc lỗi rõ.

Trong accessibility tree, `main`, heading, các link, input có label và button có ngữ nghĩa native. `role="status"` sẽ hữu ích khi có cập nhật động, không phải để ép nội dung tĩnh tự được đọc ngay.

### Bài 13 — Quy trình debug bốn lớp

Một quy trình tối thiểu:

1. **Đọc nguồn:** xác định “Nộp bài” là `div` hay `button`. Nếu là div chỉ có click, sửa thành button native.
2. **Xem Elements:** kiểm tra tên, type, parent, event handler và liệu đang nằm trong form.
3. **Dùng Tab và Space/Enter:** xác nhận nút đúng có thể focus/kích hoạt.
4. **Xem Computed:** tìm thuộc tính `content` ở `::before`/`::after` tạo lời gợi ý, và xem liệu chữ đó có nguồn trong HTML không.
5. **Sửa lời gợi ý:** đặt nội dung cần thiết trong `p`/`small` hoặc mô tả gắn `aria-describedby`; dùng CSS chỉ trang trí.
6. **Kiểm tra form:** xem input có `name`, `disabled` hay chỉ bị `display:none`; dùng `new FormData(form)` để biết dữ liệu được gửi.
7. **So sánh viewport:** xem điều kiện `@media`, computed `display`/flex/grid và vị trí hộp trong Layout.
8. **Mở Accessibility:** kiểm tra role/name của liên kết trước/sau breakpoint. Nếu chỉ đổi CSS, không nên mất tên liên kết.
9. **Tắt CSS:** kiểm tra gợi ý và chữ nút còn có nghĩa hay không.
10. **Tắt JavaScript:** đảm bảo nội dung và form native vẫn làm được tác vụ cơ bản.
11. **Thử trình đọc màn hình:** tìm lỗi role/name/focus không hiện ra từ mắt nhìn.
12. **Kiểm tra server:** xác thực giá trị được gửi thay vì tin trạng thái input ẩn ở client.

Nhóm vấn đề được phân loại:

- Div giả nút: lỗi **HTML ngữ nghĩa + keyboard/a11y**.
- Gợi ý chỉ bằng pseudo-element: **CSS-generated content** thiếu fallback nội dung.
- Input ẩn vẫn gửi: **quy tắc form submission**, không phải lỗi render.
- Liên kết đổi vị trí theo viewport: thường **CSS computed style/layout**, không nhất thiết là DOM hay accessibility role đổi.

### Bài 14 — Những gì thay đổi và chưa được chứng minh

~~~javascript
button.textContent = "Đã lưu";
~~~

Đổi text node trong **DOM**, có thể đổi accessible name của button, và đổi kích thước hộp nếu chữ mới dài hơn; không cần sửa stylesheet CSSOM.

~~~javascript
button.classList.add("success");
~~~

Đổi thuộc tính class trong **DOM**; nếu CSS có `.success` thì quy tắc áp dụng/computed style có thể đổi, từ đó layout/paint đổi. Bản thân **đối tượng rule trong CSSOM không nhất thiết bị sửa**.

~~~javascript
button.setAttribute("aria-pressed", "true");
~~~

Đổi state ARIA trong DOM, có thể được phản ánh vào trạng thái pressed của đối tượng trợ năng. CSS có thể style theo `[aria-pressed="true"]` nhưng không tự xảy ra nếu không có rule.

**Lưu ý về thiết kế:** `aria-pressed` dành cho **nút chuyển trạng thái dạng toggle**, không phải nhãn trạng thái “Đã lưu” của một thao tác gửi thông thường. Nếu nút chỉ thực hiện lệnh Lưu, **đừng tùy tiện đặt aria-pressed**; dùng `role="status"` để thông báo “Đã lưu” khi máy chủ xác nhận, và để nút tiếp tục có vai trò hành động rõ ràng.

Quan trọng hơn: ba thay đổi ở client **không chứng minh máy chủ đã lưu bản ghi**. Chỉ sau khi nhận kết quả đáng tin từ backend mới nên công bố “Đã lưu”; nếu response bị mất, cần nói “Chưa nhận được xác nhận” thay vì tự khẳng định thành công hoặc thất bại.

## 31. Nguồn tham khảo kỹ thuật

Những đường dẫn sau giúp đối chiếu thuật ngữ, hành vi CSS/HTML và đặc biệt các ngoại lệ khả năng tiếp cận theo phiên bản trình duyệt:

- [MDN — Critical rendering path](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/Critical_rendering_path): DOM, CSSOM, render tree, layout và paint trong mô hình nhập môn.
- [MDN — Populating the page: how browsers work](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/How_browsers_work): phân tích HTML/CSS, style, layout, paint/compositing và tài nguyên tải.
- [MDN — CSS Object Model](https://developer.mozilla.org/en-US/docs/Web/API/CSS_Object_Model): API đọc và thay đổi CSS.
- [MDN — display](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/display): `display: none`, `display: contents` và lưu ý accessibility.
- [MDN — visibility](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/visibility): ẩn khỏi paint nhưng thường giữ không gian bố trí.
- [MDN — aria-hidden](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-hidden): loại nội dung khỏi accessibility API và cảnh báo với phần tử focusable.
- [MDN — inert HTML global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert): trạng thái không tương tác/focus và khả năng tiếp cận.
- [MDN — CSS content](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/content): pseudo-element content và tính nhất quán trong công nghệ hỗ trợ.
- [web.dev — Semantics and screen readers](https://web.dev/articles/semantics-and-screen-readers): role/name/value/state và accessibility tree.
- [Chrome Developers — RenderingNG architecture](https://developer.chrome.com/docs/chromium/renderingng-architecture): mô tả hệ thống style/layout/paint hiện đại và các cấu trúc nội bộ khác nhau.
- [WHATWG HTML Standard — Interaction](https://html.spec.whatwg.org/multipage/interaction.html): cơ chế `inert` và liên quan đến focus/tương tác.

Các mô tả về “cây hiển thị” trong bài là **mô hình khái niệm**, không hứa trình duyệt nào cũng lưu đúng một cây tên “render tree”. Những chi tiết như `display:contents`, CSS-generated content, accessibility name từ văn bản ẩn và thời điểm cập nhật trợ năng phải được kiểm thử trên công nghệ mục tiêu.

## Ghi nhớ

- **DOM là cây cấu trúc tài liệu**, CSSOM là hệ thống đối tượng quy tắc CSS; computed style là **kết quả áp dụng cascade**, không phải CSSOM nguyên văn.
- Từ cấu trúc DOM và kiểu tính toán, trình duyệt tạo/bố trí những hộp cần thiết rồi paint/composite. **Một DOM node không nhất thiết tạo đúng một box** và “render tree” là mô hình giản lược của nhiều cấu trúc nội bộ.
- **Accessibility tree là một biểu diễn riêng** từ ngữ nghĩa HTML, ARIA, state và điều kiện ẩn/hiện; nó có role, accessible name, value, state và relationships, không phải bản sao DOM hoặc ảnh chụp pixel.
- `display:none`/`hidden` thường loại khỏi layout và accessibility; `visibility:hidden` thường còn chiếm chỗ; `opacity:0` có thể còn focus/click; `aria-hidden` không tự chặn tương tác; `inert` chặn tương tác và khả năng tiếp cận theo ngữ cảnh. **Không hoán đổi các cách này tùy tiện**.
- `display:contents` không xóa DOM nhưng có thể gây vấn đề ánh xạ ngữ nghĩa ở một số browser. Pseudo-element CSS có thể hiện chữ/hình mà **không tạo DOM node**, nên không đặt thông tin cốt lõi duy nhất trong CSS.
- **Ưu tiên HTML native**: `h1`/`h2` cho tiêu đề, `a` cho liên kết, `button` cho hành động, `label` cho input, `img alt` cho hình có ý nghĩa, `details` cho vùng mở/đóng đơn giản.
- Khi JavaScript đổi nội dung, class, `hidden` hoặc ARIA, phải kiểm tra **DOM, kiểu dáng, hiển thị, trợ năng và focus** có nhất quán hay không. Không dùng trạng thái giao diện để tự khẳng định một thao tác máy chủ đã thành công.
- **Thiết kế từ HTML gốc** để nội dung và form vẫn hữu ích khi CSS/JS không tải; kiểm tra DevTools ở bốn lớp, thao tác bằng bàn phím, trình đọc màn hình và tình huống mạng chậm/lỗi.
