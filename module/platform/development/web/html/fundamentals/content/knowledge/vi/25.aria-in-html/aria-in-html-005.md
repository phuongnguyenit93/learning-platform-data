# `aria-expanded`, `aria-selected`, `aria-checked` và đồng bộ trạng thái

Một trang học HTML có nút “Hiện hướng dẫn”, một nhóm tab “Tổng quan / Ví dụ / Bài tập” và một lựa chọn “Nhận tài liệu”. Người nhìn màn hình có thể biết vùng hướng dẫn đang mở, tab nào hiện nội dung và checkbox đã chọn hay chưa. Nhưng nếu công nghệ hỗ trợ chỉ nhận được vai trò mà **không có trạng thái hiện tại**, người dùng có thể nhầm lẫn, kích hoạt lặp hoặc không biết nội dung vừa thay đổi.

Các thuộc tính **`aria-expanded`**, **`aria-selected`** và **`aria-checked`** thuộc WAI-ARIA, giúp trình duyệt cung cấp **trạng thái/thuộc tính truy cập** của những widget thích hợp. Ba thuộc tính này không thể tùy ý hoán đổi:

- **`aria-expanded`** nói một vùng do điều khiển quản lý đang **mở rộng hay thu gọn**.
- **`aria-selected`** nói một mục trong những **widget có hỗ trợ lựa chọn selected**, điển hình là tab, đang **được chọn** hay không.
- **`aria-checked`** nói một điều khiển dạng **checkbox, radio hoặc switch tùy biến** đang **được đánh dấu chọn** hay chưa, với những giá trị phụ thuộc vai trò.

**ARIA mô tả trạng thái; ARIA không tự tạo hành vi.** Đặt `aria-expanded="true"` lên nút không tự hiện nội dung; đặt `aria-selected="true"` lên một tab không tự ẩn các panel khác; đặt `aria-checked="true"` lên `<div>` không biến nó thành checkbox có thể gửi biểu mẫu.

Bài thuộc chương **ARIA trong HTML**, module **WEB_HTML**. Mục tiêu của module là xây dựng trang HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu DOM và cách trình duyệt tải tài nguyên để giao diện vẫn hữu ích khi tải chậm hoặc gặp lỗi. Vì vậy, bài tập trung vào **một nguồn trạng thái nhất quán**, hành vi bàn phím, HTML gốc làm nền, sau đó mới thêm JavaScript và ARIA khi cần.

Sau bài học, bạn có thể:

1. Chọn đúng thuộc tính trạng thái cho accordion, tab, checkbox/radio/switch.
2. Biết khi nào **không cần ARIA** vì phần tử HTML native đã có thông tin trạng thái.
3. Đồng bộ trạng thái giữa DOM, ARIA, phần hiển thị, focus và dữ liệu gửi.
4. Triển khai widget nhỏ có bàn phím, tên truy cập và đường dự phòng khi script lỗi.
5. Kiểm tra trạng thái qua DevTools, JavaScript DOM, bàn phím và trình đọc màn hình.
6. Phân biệt các thuộc tính liên quan như `aria-pressed`, `aria-current`, `aria-controls`, `aria-disabled` và `aria-invalid`.

## 1. Vì sao trạng thái phải nhất quán?

Xét một nút có tên “Hiện hướng dẫn nhập mã”:

```html
<button type="button"
        aria-expanded="false"
        aria-controls="huong-dan-ma">
  Hiện hướng dẫn nhập mã
</button>

<div id="huong-dan-ma" hidden>
  <p>Mã gồm sáu chữ số từ 0 đến 9.</p>
</div>
```

Ban đầu, phần hướng dẫn thực sự đang **ẩn** và trạng thái ARIA nói **false**. Đó là sự nhất quán.

Nếu sau đó JavaScript chỉ làm:

```javascript
document.querySelector("#huong-dan-ma").hidden = false;
```

thì nội dung đã hiện nhưng nút vẫn công bố `aria-expanded="false"`. Người dùng công nghệ hỗ trợ có thể nhận thông tin **mâu thuẫn**. Phải cập nhật **cả hai** trong cùng logic:

```javascript
const button = document.querySelector('[aria-controls="huong-dan-ma"]');
const panel = document.querySelector("#huong-dan-ma");

panel.hidden = false;
button.setAttribute("aria-expanded", "true");
```

Tương tự, nếu nút báo đã mở nhưng panel vẫn ẩn, trạng thái cũng sai.

Một widget thường có nhiều mặt phải đồng bộ:

| Mặt trạng thái | Ví dụ | Người dùng bị ảnh hưởng |
| --- | --- | --- |
| Dữ liệu logic | `isOpen === true` | Mọi người sử dụng chức năng. |
| DOM/hiển thị | `panel.hidden = false` | Người dùng nhìn màn hình, bàn phím. |
| ARIA | `aria-expanded="true"` | Công nghệ hỗ trợ. |
| Focus | Nơi Tab hoặc phím mũi tên đưa focus đến | Người dùng bàn phím/trình đọc màn hình. |
| Dữ liệu biểu mẫu | `input.checked` hoặc `FormData` | Kết quả được gửi đến máy chủ. |

**Không phải mọi widget đều có cả năm mặt.** Nhưng khi một mặt thay đổi, các mặt liên quan phải phản ánh **cùng một thực tế**.

## 2. ARIA mô tả ngữ nghĩa, không thay thế HTML tương tác gốc

WAI-ARIA bổ sung vai trò, trạng thái và quan hệ cho đối tượng truy cập. Nó **không tự cung cấp** xử lý nhấp, thao tác bàn phím, chuyển focus, thay đổi CSS, kiểm tra dữ liệu hoặc gửi form.

Ví dụ sai kỳ vọng:

```html
<div role="checkbox" aria-checked="false">
  Nhận tài liệu
</div>
```

Trình đọc màn hình có thể nhận một đối tượng có vai trò checkbox, nhưng đoạn HTML này chưa:

- Có thể nhận focus bằng Tab.
- Chọn/bỏ chọn bằng Space.
- Cập nhật `aria-checked` theo lựa chọn.
- Hiển thị dấu focus và dấu chọn rõ ràng.
- Tham gia dữ liệu gửi `<form>` như một checkbox native.

Nếu nhu cầu chỉ là một lựa chọn bình thường, cách đơn giản và đáng tin hơn là:

```html
<label>
  <input type="checkbox" name="nhan-tai-lieu" value="yes">
  Nhận tài liệu
</label>
```

Trình duyệt đã cung cấp vai trò checkbox, trạng thái được chọn, thao tác bàn phím và cơ chế biểu mẫu. **Không cần gắn `role="checkbox"` hay `aria-checked` để lặp lại thông tin native.**

Nguyên tắc: **Dùng phần tử HTML gốc trước; chỉ tạo widget ARIA tùy biến khi có lý do cụ thể và khả năng triển khai đầy đủ.**

## 3. Bảng phân biệt ba thuộc tính cốt lõi

| Thuộc tính | Câu hỏi nó trả lời | Vai trò/ngữ cảnh điển hình | Giá trị thường gặp |
| --- | --- | --- | --- |
| `aria-expanded` | “Nội dung được điều khiển đang mở hay đóng?” | Nút accordion, nút disclosure, combobox có popup | `true`, `false`; một số ngữ cảnh có thể không khai báo. |
| `aria-selected` | “Mục nào đang được chọn trong widget này?” | Tab trong tablist, option trong listbox, hàng/ô trong grid khi được hỗ trợ | `true`, `false`; có thể không khai báo trên vai trò không áp dụng. |
| `aria-checked` | “Điều khiển chọn này đang bật, tắt hay pha trộn?” | Checkbox, radio, switch, menuitemcheckbox/menuitemradio với mô hình đúng | `true`, `false`; `mixed` chỉ với vai trò hỗ trợ. |

Những câu sau **không tương đương**:

```html
<button aria-expanded="true">Lựa chọn</button>
<button aria-selected="true">Lựa chọn</button>
<button aria-checked="true">Lựa chọn</button>
```

Tất cả vẫn là nút HTML theo hành vi gốc, nhưng các thuộc tính trên **không biến chúng thành ba loại widget khác nhau**. `aria-selected` và `aria-checked` có tính hợp lệ/ngữ nghĩa phụ thuộc vai trò, không nên gắn vào nút thông thường chỉ vì muốn đánh dấu màu.

Để chọn thuộc tính đúng, hãy bắt đầu từ **loại widget và tác vụ người dùng**, không bắt đầu từ tên thuộc tính bạn đang muốn sử dụng.

## 4. `aria-expanded` mô tả vùng mở/thu gọn

`aria-expanded` được dùng khi một đối tượng có khả năng mở rộng hoặc thu gọn nội dung liên quan, ví dụ nút điều khiển panel trợ giúp.

```html
<button
  type="button"
  id="nut-tro-giup"
  aria-expanded="false"
  aria-controls="noi-dung-tro-giup"
>
  Hướng dẫn đăng ký
</button>

<section id="noi-dung-tro-giup" hidden>
  <h2>Hướng dẫn đăng ký</h2>
  <p>Nhập email và chọn một ca học trước khi gửi.</p>
</section>
```

Ở đây:

- `<button>` cung cấp vai trò **button** và hành vi focus/bàn phím gốc.
- `aria-expanded="false"` mô tả rằng vùng liên quan đang đóng.
- `aria-controls="noi-dung-tro-giup"` tham chiếu ID của vùng do nút điều khiển.
- `hidden` là trạng thái ẩn thực tế của panel.
- Nếu người dùng nhấn nút, cần logic làm panel hiện và cập nhật `aria-expanded`.

**`aria-controls` không tự tạo hành vi mở/đóng.** Nó là quan hệ thông tin cho công nghệ hỗ trợ; bạn vẫn cần thao tác hiển thị hoặc dùng phần tử HTML native có hành vi sẵn.

### Khi nào không cần `aria-expanded`?

Một nút “Gửi đăng ký” thông thường không có vùng được mở rộng. Không gắn `aria-expanded="false"` chỉ để thể hiện rằng form “chưa gửi”.

Một liên kết đến trang khác cũng không tự là nút disclosure; dùng `<a href>` để điều hướng thay vì giả vờ nó mở vùng trong cùng trang.

## 5. Ví dụ đầy đủ: accordion một vùng với nút HTML

Ví dụ sau có thể dán vào một trang HTML thử nghiệm. Nó giữ **một nguồn trạng thái từ thuộc tính `hidden` hiện tại** và dùng một hàm cập nhật để tránh mâu thuẫn.

```html
<button
  id="mo-chi-tiet"
  type="button"
  aria-expanded="false"
  aria-controls="chi-tiet"
>
  Chi tiết yêu cầu đầu vào
</button>

<div id="chi-tiet" hidden>
  <p>Mã học viên gồm 6 chữ số, giữ nguyên số 0 ở đầu.</p>
</div>

<script>
  const button = document.querySelector("#mo-chi-tiet");
  const panel = document.querySelector("#chi-tiet");

  function setExpanded(expanded) {
    panel.hidden = !expanded;
    button.setAttribute("aria-expanded", String(expanded));
  }

  button.addEventListener("click", () => {
    setExpanded(panel.hidden);
  });

  setExpanded(false);
</script>
```

Khi đang ẩn, `panel.hidden` là `true`; gọi `setExpanded(true)` sẽ hiện panel và đặt `aria-expanded="true"`. Khi nhấn lại, hàm đưa cả hai về trạng thái đóng.

**Vì sao dùng nút thật?**

- Nút mặc định có thể focus bằng Tab.
- Enter và Space kích hoạt nút theo hành vi trình duyệt.
- Nút có tên truy cập từ văn bản.
- Bạn chỉ cần xử lý logic mở/đóng, không phải dựng lại toàn bộ bàn phím.

Nếu nhiều accordion có thể mở cùng lúc, **mỗi nút** phải phản ánh đúng panel mà nó điều khiển. Nếu sản phẩm quy định chỉ mở một panel, logic cần đóng các panel còn lại và cập nhật **tất cả** `aria-expanded` liên quan.

### Nên thay đổi chữ nút không?

Bạn có thể giữ tên “Chi tiết yêu cầu đầu vào” khi mở/đóng; trạng thái `expanded` cho biết phần đang mở hay đóng. Hoặc đổi chữ “Hiện chi tiết”/“Ẩn chi tiết”, nhưng cần bảo đảm tên truy cập không mâu thuẫn với `aria-expanded`. Tránh thay đổi tên nút quá nhiều khiến người dùng mất vị trí đã nhớ.

## 6. Cách không cần JavaScript: `<details>` và `<summary>`

Với nội dung mở rộng đơn giản, phần tử HTML gốc có thể phù hợp hơn việc tự đồng bộ `aria-expanded`:

```html
<details>
  <summary>Hướng dẫn nhập mã học viên</summary>
  <p>Mã gồm đúng 6 chữ số, có thể bắt đầu bằng số 0.</p>
</details>
```

`<details>` có trạng thái mở/đóng thông qua thuộc tính `open`. `<summary>` cung cấp điều khiển kích hoạt, còn trình duyệt xử lý nhiều phần của thao tác bàn phím và trạng thái truy cập.

Đọc DOM:

```javascript
const details = document.querySelector("details");

details.open;
// false nếu ban đầu đóng

details.open = true;
// Mở phần nội dung
```

**Không cần gắn `aria-expanded` thủ công lên `<summary>`** khi trình duyệt đã ánh xạ trạng thái native phù hợp. Làm vậy tạo thêm một giá trị có thể bị lệch khỏi `details.open`.

Nếu CSS hoặc JavaScript lỗi, `<details>` vẫn cho phép mở phần hướng dẫn. Đó là ví dụ của **HTML làm nền cho progressive enhancement**.

So sánh lựa chọn:

| Nhu cầu | Cách nên cân nhắc |
| --- | --- |
| Mở/đóng một đoạn hướng dẫn ngắn | `<details>` / `<summary>`. |
| Accordion với quy tắc “chỉ một panel mở” và hành vi tùy chỉnh | `<button>` + `aria-expanded` + điều khiển panel. |
| Hộp thoại yêu cầu chú ý và làm nền inert | `<dialog>` modal, không phải `aria-expanded` đơn thuần. |
| Chuyển giữa nhiều tab nội dung | Tab widget với `aria-selected`, không phải accordion. |

## 7. `aria-controls` và `aria-labelledby` có chức năng riêng

Một widget thường có nhiều quan hệ:

```html
<h2 id="tieu-de-bo-loc">Bộ lọc nội dung</h2>

<button
  id="nut-bo-loc"
  type="button"
  aria-expanded="false"
  aria-controls="bo-loc"
  aria-labelledby="tieu-de-bo-loc"
>
  <span aria-hidden="true">☰</span>
</button>

<div id="bo-loc" hidden>
  <p>Chọn loại tài liệu để lọc kết quả.</p>
</div>
```

Tại đây:

- `aria-labelledby` lấy **tên truy cập** của nút từ heading “Bộ lọc nội dung”.
- `aria-controls` nêu **quan hệ điều khiển** với vùng có ID `bo-loc`.
- `aria-expanded` nêu **trạng thái** đóng/mở.
- `hidden` là một phần **cơ chế hiển thị** thực.

Các thuộc tính không thay thế nhau. `aria-controls="bo-loc"` không tạo tên “Bộ lọc”; `aria-labelledby="tieu-de-bo-loc"` không tự tạo hành vi mở; `aria-expanded="true"` không tự hiện `bo-loc`.

Không bắt buộc phải dùng `aria-labelledby` nếu nút đã có văn bản hiển thị rõ ràng. Ví dụ đơn giản hơn:

```html
<button aria-expanded="false" aria-controls="bo-loc"
        type="button">
  Hiện bộ lọc
</button>
```

Trong ví dụ thực, mọi ID phải duy nhất, các quan hệ phải trỏ tới phần tử đang tồn tại và phù hợp với cùng giao diện.

## 8. `aria-selected` mô tả mục đang được chọn trong widget

`aria-selected` được dùng cho những vai trò có **mô hình lựa chọn**: ví dụ `tab` trong `tablist`, `option` trong `listbox` và một số vai trò hàng/ô trong grid.

Một nhóm tab:

```html
<div role="tablist" aria-label="Nội dung bài học">
  <button role="tab" id="tab-gioi-thieu"
          aria-selected="true"
          aria-controls="panel-gioi-thieu">
    Giới thiệu
  </button>

  <button role="tab" id="tab-thuc-hanh"
          aria-selected="false"
          aria-controls="panel-thuc-hanh">
    Thực hành
  </button>
</div>
```

Ý nghĩa:

- `role="tablist"` đánh dấu tập các tab.
- Mỗi nút có `role="tab"` để thể hiện vai trò tab đối với công nghệ hỗ trợ.
- `aria-selected="true"` đánh dấu tab đang được chọn.
- `aria-controls` chỉ panel tương ứng.

**Đoạn mã trên chỉ khai báo một phần widget**, chưa có panel, chưa quản lý focus và chưa có xử lý bàn phím. Nếu đưa nguyên xi vào trang, người dùng có thể nghe “tab” mà lại không chuyển nội dung được.

### `aria-selected` không thay `aria-checked`

Trong tab, trạng thái quan trọng thường là “tab này được chọn để hiển thị panel”. Trong checkbox, trạng thái là “lựa chọn này đang được đánh dấu”. Cả hai có thể được trình bày bằng màu nền khác nhau nhưng có **ý nghĩa và cách thao tác khác nhau**.

Không dùng `aria-selected` trên checkbox chỉ vì CSS đang dùng class `selected`; tên class thiết kế không quyết định mô hình ARIA.

## 9. Một tab widget gồm những bộ phận nào?

Một bộ tab đúng cần các bộ phận cùng hoạt động:

| Bộ phận | Vai trò/thông tin | Nhiệm vụ |
| --- | --- | --- |
| Nhóm tab | `role="tablist"` | Cho biết có một tập tab liên quan. |
| Từng tab | `role="tab"` | Có tên rõ ràng và trạng thái `aria-selected`. |
| Panel | `role="tabpanel"` | Vùng nội dung tương ứng với một tab. |
| Quan hệ tab → panel | `aria-controls` | Trỏ đến ID của panel. |
| Quan hệ panel → tab | `aria-labelledby` | Đặt tên panel theo tab liên quan. |
| Focus | `tabindex`/focus logic | Tab đang hoạt động là điểm vào nhóm bằng bàn phím. |
| Bàn phím | Mũi tên, Home, End, Enter/Space tùy mô hình | Cho phép di chuyển giữa tab và kích hoạt phù hợp. |
| Hiển thị | `hidden` hoặc cơ chế khác | Chỉ panel phù hợp được hiển thị theo thiết kế. |

Mọi trạng thái phải khớp với nhau. Một tab `aria-selected="true"` nhưng panel của nó đang `hidden` trong khi panel khác lại hiện là một lỗi.

Với **tablist ngang**, mũi tên trái/phải thường dùng để chuyển focus giữa tab; Home/End có thể đến đầu/cuối. Nếu tablist đặt theo phương dọc, hãy thiết kế theo hướng tương ứng. Không ghi `aria-orientation` sai với bố cục và logic phím thực tế.

Có hai mô hình kích hoạt:

- **Tự động**: khi focus chuyển sang tab bằng mũi tên, panel tương ứng cũng được kích hoạt.
- **Thủ công**: mũi tên chỉ chuyển focus; Enter/Space mới chọn tab.

Chọn mô hình dựa trên nội dung và độ trễ. Nếu chuyển tab phải tải dữ liệu chậm, kích hoạt thủ công có thể giúp tránh hàng loạt yêu cầu mạng không cần thiết.

## 10. Tab widget có progressive enhancement và hỗ trợ bàn phím

Ví dụ này bắt đầu bằng **ba section hiển thị bình thường**. Nếu JavaScript không chạy, người học vẫn đọc được toàn bộ nội dung. Chỉ khi script chạy, nhóm nút mới xuất hiện và các section được nâng cấp thành tab panels.

### HTML nền

```html
<section aria-labelledby="tieu-de-khoa-hoc">
  <h2 id="tieu-de-khoa-hoc">Tài liệu khóa HTML</h2>

  <!-- Bị ẩn nếu JavaScript chưa nâng cấp thành tabs -->
  <div id="course-tab-controls" hidden>
    <button type="button" id="course-tab-1"
            data-panel="course-panel-1">
      Tổng quan
    </button>
    <button type="button" id="course-tab-2"
            data-panel="course-panel-2">
      Ví dụ
    </button>
    <button type="button" id="course-tab-3"
            data-panel="course-panel-3">
      Bài tập
    </button>
  </div>

  <section id="course-panel-1">
    <h3>Tổng quan</h3>
    <p>HTML mô tả cấu trúc và ý nghĩa của nội dung.</p>
  </section>

  <section id="course-panel-2">
    <h3>Ví dụ</h3>
    <p>Liên kết điều hướng dùng phần tử a có href.</p>
  </section>

  <section id="course-panel-3">
    <h3>Bài tập</h3>
    <p>Thử viết một form có label cho mỗi input.</p>
  </section>
</section>
```

Trước khi JavaScript chạy, cả ba section có heading thật, không phụ thuộc trạng thái ARIA được script tạo sau này. Nhóm nút điều khiển ẩn nên không tạo ba nút không hoạt động trong trạng thái không JavaScript.

### JavaScript nâng cấp

```javascript
const controls = document.querySelector("#course-tab-controls");
const tabs = [...controls.querySelectorAll("button[data-panel]")];
const panels = tabs.map((tab) =>
  document.getElementById(tab.dataset.panel)
);

controls.setAttribute("role", "tablist");
controls.setAttribute("aria-label", "Nội dung khóa HTML");

tabs.forEach((tab, index) => {
  const panel = panels[index];

  tab.setAttribute("role", "tab");
  tab.setAttribute("aria-controls", panel.id);

  panel.setAttribute("role", "tabpanel");
  panel.setAttribute("aria-labelledby", tab.id);
  panel.tabIndex = 0;
});

function activateTab(activeIndex, moveFocus = false) {
  tabs.forEach((tab, index) => {
    const active = index === activeIndex;

    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    panels[index].hidden = !active;
  });

  if (moveFocus) {
    tabs[activeIndex].focus();
  }
}

tabs.forEach((tab, index) => {
  tab.addEventListener("click", () => {
    activateTab(index);
  });

  tab.addEventListener("keydown", (event) => {
    let nextIndex;

    switch (event.key) {
      case "ArrowRight":
        nextIndex = (index + 1) % tabs.length;
        break;
      case "ArrowLeft":
        nextIndex = (index - 1 + tabs.length) % tabs.length;
        break;
      case "Home":
        nextIndex = 0;
        break;
      case "End":
        nextIndex = tabs.length - 1;
        break;
      default:
        return;
    }

    event.preventDefault();
    activateTab(nextIndex, true);
  });
});

activateTab(0);
controls.hidden = false;
```

### Vì sao logic này đồng bộ?

- Chỉ có **một tab** mang `aria-selected="true"`.
- Tab được chọn có `tabIndex=0`; những tab còn lại có `tabIndex=-1` để chuyển bằng mũi tên.
- Chỉ panel tương ứng không bị `hidden`.
- Mỗi panel có `role="tabpanel"` và tên liên kết bằng `aria-labelledby`.
- Mũi tên trái/phải, Home/End chuyển focus và đồng thời kích hoạt tab theo mô hình **tự động**.
- Tab vốn là `<button>` nên có thể kích hoạt bằng chuột, Enter hoặc Space thông qua sự kiện click chuẩn.
- Nếu JavaScript lỗi trước khi nâng cấp, các section gốc vẫn hiển thị để đọc.

**Giới hạn ví dụ:** Đây là một tập tab ngang tĩnh trong cùng tài liệu, không xử lý việc thêm/xóa tab động, tải mạng, lưu lựa chọn sau reload hoặc các mô hình kích hoạt khác. Để đưa vào production, phải kiểm tra focus khi nội dung thay đổi, các tình huống lỗi và cách công nghệ hỗ trợ công bố panel.

### Không tự cập nhật một nửa widget

Sai:

```javascript
tabs[1].setAttribute("aria-selected", "true");
// Tab đầu tiên vẫn true, panel đầu tiên vẫn hiện,
// panel thứ hai vẫn ẩn: trạng thái bị mâu thuẫn.
```

Đúng hơn là luôn gọi **một hàm chuyển trạng thái đầy đủ**, như `activateTab(1)`, để cập nhật tab, focus và panel theo cùng quy tắc.

## 11. Phân biệt `aria-selected` với focus

Trong tab widget, “đang được chọn” và “đang được focus” **có thể trùng nhưng không nhất thiết giống nhau**.

- **Focus**: vị trí hiện tại của con trỏ bàn phím/đối tượng đang nhận thao tác.
- **Selected**: tab nào tương ứng với nội dung đang hoạt động.
- **Tabindex**: phần tử nào là điểm vào nhóm trong luồng Tab.
- **Panel hiển thị**: nội dung nào người dùng có thể đọc khi widget đang ở trạng thái đó.

Với mô hình tự động ở phần trên, mũi tên vừa chuyển focus vừa chọn tab. Với mô hình kích hoạt **thủ công**, mũi tên chỉ chuyển focus, còn `aria-selected` và panel giữ nguyên cho tới khi người dùng nhấn Enter hoặc Space.

Đây là điểm nhiều người dễ sai:

```javascript
tab.focus();
// Focus đã đổi, nhưng aria-selected không nhất thiết phải đổi
// nếu widget dùng mô hình kích hoạt thủ công.
```

Không viết logic “hễ focus vào tab thì luôn đặt selected=true” nếu giao diện đang dùng kích hoạt thủ công. Ngược lại, không gắn `aria-selected` theo kiểu nhiều tab cùng true khi sản phẩm đang dùng một panel duy nhất.

Khi chọn mô hình kích hoạt tự động, nên đảm bảo panel hiển thị **không có độ trễ đáng kể**; nếu người dùng phải chờ mạng để mỗi lần bấm mũi tên mới thấy nội dung, trải nghiệm bàn phím sẽ kém.

## 12. `aria-selected` trong listbox và grid không phải checkbox

Ngoài tabs, `aria-selected` có thể được dùng với các vai trò lựa chọn như `option` trong `listbox` và các mục tương ứng trong grid.

Ví dụ mô tả ngữ nghĩa một listbox:

```html
<div role="listbox" aria-label="Chọn chủ đề">
  <div role="option" aria-selected="true">HTML</div>
  <div role="option" aria-selected="false">CSS</div>
  <div role="option" aria-selected="false">JavaScript</div>
</div>
```

Đoạn trên **chưa phải widget dùng được**: nó thiếu cơ chế focus, bàn phím, thay đổi lựa chọn, quan hệ với dữ liệu form và xử lý trạng thái. Nó chỉ dùng để phân biệt ngữ nghĩa.

Nếu mục đích là chọn chủ đề trong form, hãy dùng HTML gốc:

```html
<label for="chu-de">Chủ đề muốn học</label>
<select id="chu-de" name="chu-de">
  <option value="html">HTML</option>
  <option value="css">CSS</option>
  <option value="javascript">JavaScript</option>
</select>
```

Trình duyệt quản lý lựa chọn và gửi dữ liệu. Không cần tự gắn `role="option"` hoặc `aria-selected` lên `<option>` gốc để có chức năng cơ bản.

**Selected không luôn đồng nghĩa checked.** Một item được chọn trong listbox hoặc grid không nhất thiết là một checkbox hoặc radio. Thiết kế phải tuân theo mô hình widget thực tế, đặc biệt khi hỗ trợ chọn nhiều mục.

## 13. `aria-checked` là trạng thái của điều khiển lựa chọn

`aria-checked` phù hợp với các vai trò có **trạng thái chọn** như checkbox, radio, switch và những vai trò menu item lựa chọn được hỗ trợ.

```html
<div role="checkbox"
     tabindex="0"
     aria-checked="false">
  Nhận tài liệu bổ trợ
</div>
```

Giá trị `false` cho biết checkbox tùy biến chưa được chọn; `true` cho biết được chọn.

Nhưng đoạn HTML vẫn thiếu xử lý hành vi. Một checkbox không chỉ cần thông tin “đang chọn hay không”, mà còn phải:

1. Được đặt tên dễ hiểu.
2. Có thể focus và thao tác bằng bàn phím.
3. Hiển thị dấu chọn phù hợp.
4. Cập nhật `aria-checked` sau tương tác.
5. Nếu thuộc form, có cơ chế đưa dữ liệu vào biểu mẫu một cách chính xác.
6. Có trạng thái disabled/required nếu cần và được xử lý thật.

Nếu không có yêu cầu thiết kế đặc biệt, **`<input type="checkbox">`** làm tốt hơn với ít mã và ít khả năng sai.

## 14. Native checkbox: không cần tự viết `aria-checked`

Một checkbox thực:

```html
<label>
  <input
    id="nhan-slide"
    name="tai-lieu"
    type="checkbox"
    value="slide"
  >
  Nhận slide bài giảng
</label>
```

Khi được chọn, trình duyệt có thể công bố trạng thái checked dựa trên **`input.checked`**.

```javascript
const checkbox = document.querySelector("#nhan-slide");

checkbox.checked;
// false nếu ban đầu không được chọn

checkbox.checked = true;

checkbox.checked;
// true
```

**Đừng gắn đồng thời một chuỗi `aria-checked` rồi quên đồng bộ với `checked`**:

```html
<!-- Có nguy cơ gây mâu thuẫn sau tương tác -->
<input type="checkbox" checked aria-checked="false">
```

Đây không phải cách đáng tin để đặt trạng thái checkbox. Native input đã có nguồn thông tin trạng thái, vì thế hãy dùng `checked`/`input.checked`.

Ngoài ra, `value="slide"` **không nói** checkbox đang chọn hay chưa. `value` là giá trị gửi khi được chọn; thông tin chọn hiện tại nằm ở `checked`.

## 15. Custom checkbox: chỉ tạo khi có đủ hành vi

Ví dụ sau minh họa **một widget checkbox tùy biến không tham gia form**. Mục đích là học cách đồng bộ trạng thái ARIA, giao diện và thao tác bàn phím; với biểu mẫu thực, ưu tiên input native.

### HTML và CSS

```html
<div
  id="check-tuy-bien"
  role="checkbox"
  tabindex="0"
  aria-checked="false"
>
  Nhận thông báo học tập
</div>

<style>
  #check-tuy-bien {
    display: inline-block;
    padding: 0.5rem 0.75rem;
    border: 2px solid #555;
    cursor: pointer;
  }

  #check-tuy-bien[aria-checked="true"]::before {
    content: "✓ ";
  }

  #check-tuy-bien:focus-visible {
    outline: 3px solid #185bb6;
    outline-offset: 3px;
  }
</style>
```

### JavaScript

```javascript
const customCheck = document.querySelector("#check-tuy-bien");

function setChecked(checked) {
  customCheck.setAttribute("aria-checked", String(checked));
}

function toggleChecked() {
  const checked =
    customCheck.getAttribute("aria-checked") === "true";
  setChecked(!checked);
}

customCheck.addEventListener("click", toggleChecked);

customCheck.addEventListener("keydown", (event) => {
  if (event.key === " ") {
    event.preventDefault(); // tránh cuộn trang bằng Space
    toggleChecked();
  }
});
```

Ở đây:

- `role="checkbox"` cung cấp vai trò.
- Nội dung văn bản cho tên truy cập.
- `tabindex="0"` đưa widget vào thứ tự Tab.
- Space đổi trạng thái; click/cảm ứng cũng đổi trạng thái.
- CSS dùng chính `aria-checked` làm điều kiện hiển thị dấu ✓, nên diện mạo theo cùng thuộc tính.
- Khi script không chạy, widget không hoạt động; vì thế **không dùng ví dụ này làm nền cho chức năng thiết yếu**.

**Điểm còn thiếu với form thật:** `<div role="checkbox">` không tự trở thành một trường được gửi. Nếu cần dữ liệu form, hãy dùng input native hoặc thiết kế tích hợp biểu mẫu có kiểm tra thật sự. Chỉ đổi `aria-checked` không gửi `name=value` đến server.

Đây là lý do thực hành tốt thường là **tạo kiểu cho checkbox native** hơn là dựng lại checkbox tùy biến.

## 16. `aria-checked="mixed"`: trạng thái một phần được chọn

Một nhóm ba tài liệu có checkbox “Chọn tất cả”:

- Không mục nào được chọn → **false**.
- Cả ba được chọn → **true**.
- Chỉ một hoặc hai mục được chọn → **mixed** (*pha trộn/một phần*).

Với widget checkbox tùy biến có vai trò hỗ trợ trạng thái pha trộn, có thể dùng:

```html
<div role="checkbox"
     tabindex="0"
     aria-checked="mixed">
  Chọn tất cả tài liệu
</div>
```

Nhưng phải có mã và logic thực tế quản lý các checkbox con; `mixed` **không tự tính từ con**.

### Với checkbox native

`<input type="checkbox">` có thuộc tính DOM `indeterminate` để thể hiện trạng thái một phần:

```html
<label>
  <input id="chon-tat-ca" type="checkbox">
  Chọn tất cả tài liệu
</label>
```

```javascript
const selectAll = document.querySelector("#chon-tat-ca");

selectAll.checked = false;
selectAll.indeterminate = true;
```

`indeterminate` là trạng thái giao diện riêng của native checkbox; nó không tạo một giá trị submit thứ ba. Trình duyệt có thể công bố trạng thái mixed phù hợp cho công nghệ hỗ trợ mà **không cần** tự thêm `aria-checked="mixed"` lên input gốc.

### `mixed` không hợp lệ cho mọi vai trò

Không suy diễn rằng mọi widget hỗ trợ `aria-checked` đều có ba trạng thái. Ví dụ:

- Checkbox (và một số vai trò checkbox trong menu) hỗ trợ mô hình pha trộn.
- Radio đại diện lựa chọn chọn hoặc không chọn, không dùng mixed làm đáp án trung gian.
- Với role `switch`, `aria-checked="mixed"` **không phải trạng thái công bố thứ ba có ý nghĩa**; nó được diễn giải tương đương false theo mô hình ARIA.

Nếu ứng dụng thật có ba trạng thái nghiệp vụ như “Đồng ý / Không đồng ý / Chưa quyết định”, hãy thiết kế một nhóm lựa chọn hoặc dữ liệu rõ ràng; đừng chỉ dùng giao diện checkbox mixed rồi mặc định đó là giá trị thứ ba được gửi.

## 17. Đồng bộ một checkbox “Chọn tất cả” với checkbox con

Ví dụ sử dụng **checkbox HTML native**, với trạng thái của ô tổng được suy ra từ các ô con.

```html
<fieldset id="nhom-tai-lieu">
  <legend>Tài liệu muốn nhận</legend>

  <label>
    <input id="tat-ca-tai-lieu" type="checkbox">
    Chọn tất cả
  </label>

  <label>
    <input type="checkbox" name="tai-lieu" value="slide">
    Slide
  </label>

  <label>
    <input type="checkbox" name="tai-lieu" value="video">
    Video
  </label>

  <label>
    <input type="checkbox" name="tai-lieu" value="bai-tap">
    Bài tập
  </label>
</fieldset>
```

JavaScript:

```javascript
const group = document.querySelector("#nhom-tai-lieu");
const master = group.querySelector("#tat-ca-tai-lieu");
const items = [
  ...group.querySelectorAll('input[name="tai-lieu"]')
];

function syncMasterFromItems() {
  const selectedCount = items.filter((item) => item.checked).length;

  master.checked = selectedCount === items.length;
  master.indeterminate =
    selectedCount > 0 && selectedCount < items.length;
}

master.addEventListener("change", () => {
  items.forEach((item) => {
    item.checked = master.checked;
  });
  syncMasterFromItems();
});

items.forEach((item) => {
  item.addEventListener("change", syncMasterFromItems);
});

syncMasterFromItems();
```

Nếu ba ô con đều chọn, ô tổng checked; nếu chỉ một hoặc hai ô con chọn, ô tổng indeterminate; nếu không chọn ô nào, ô tổng không checked và không indeterminate.

Những điểm cần hiểu:

- **Các checkbox con** mới là dữ liệu cần gửi nhờ cùng `name="tai-lieu"`; nếu người dùng chọn Slide và Video, form có thể gửi hai giá trị.
- **Ô tổng không có `name`**, vì nó là điều khiển hỗ trợ thao tác “Chọn tất cả”, không phải một lựa chọn tài liệu riêng.
- Khi JavaScript không chạy, các checkbox con vẫn dùng được và gửi form bình thường; ô tổng sẽ không điều khiển chúng. Nếu chức năng Chọn tất cả là thiết yếu, phải cung cấp một giải pháp dự phòng có thể sử dụng.
- Phía máy chủ vẫn phải xác thực danh sách tài liệu theo nghiệp vụ, không tin vào trạng thái giao diện.

Đây là minh họa rõ **đồng bộ thông tin native** mà không phải viết `aria-checked` thủ công.

## 18. Radio và switch tùy biến: `aria-checked` phải theo vai trò

Radio và switch là những widget lựa chọn nhưng có logic khác checkbox.

### Radio

Một nhóm radio HTML gốc:

```html
<fieldset>
  <legend>Hình thức học (chọn một)</legend>

  <label>
    <input type="radio" name="hinh-thuc" value="online">
    Trực tuyến
  </label>

  <label>
    <input type="radio" name="hinh-thuc" value="offline">
    Trực tiếp
  </label>
</fieldset>
```

Trình duyệt cung cấp vai trò radio, thông tin chọn và quy tắc nhóm. **Không cần tự gắn `aria-checked`**.

Với **radio tùy biến** có `role="radio"`, bạn phải quản lý `aria-checked="true"/"false"`, focus và di chuyển bằng bàn phím trong `radiogroup`; không được cho nhiều radio trong cùng nhóm loại trừ nhau cùng true nếu widget biểu diễn lựa chọn đơn.

### Switch

Một switch là điều khiển bật/tắt theo ngữ nghĩa công tắc. Nếu tự dùng `role="switch"`, bạn phải công bố `aria-checked` và làm logic bật/tắt thật:

```html
<!-- Chỉ minh họa ngữ nghĩa; chưa đủ hành vi -->
<div role="switch" tabindex="0" aria-checked="false">
  Bật thông báo
</div>
```

Đừng nhầm switch với nút mở rộng:

- `aria-checked`: trạng thái bật/tắt của switch.
- `aria-expanded`: vùng nội dung được điều khiển đang mở/đóng.

Đối với tính năng đơn giản “Nhận email cập nhật”, một checkbox native có nhãn thường là lựa chọn dễ tiếp cận hơn hẳn việc xây switch từ `<div>`.

## 19. `aria-pressed`, `aria-current` và ba thuộc tính chính

Những trạng thái gần nhau về hình thức nhưng có ý nghĩa khác:

| Thuộc tính | Khi nào dùng | Ví dụ |
| --- | --- | --- |
| `aria-expanded` | Điều khiển mở/đóng một vùng nội dung. | Nút “Hiện hướng dẫn”. |
| `aria-selected` | Mục được chọn trong widget có hỗ trợ selected. | Tab “Ví dụ” đang hiện panel. |
| `aria-checked` | Điều khiển checkbox/radio/switch tùy biến đang được chọn. | Checkbox “Nhận tài liệu”. |
| `aria-pressed` | Một **toggle button** đang bật/tắt chế độ. | Nút “Tô sáng cú pháp” đang bật. |
| `aria-current="page"` | Liên kết đại diện trang hiện tại. | Mục “Khả năng tiếp cận” trong điều hướng. |
| `aria-invalid` | Giá trị đã bị đánh dấu không hợp lệ. | Email sai sau khi kiểm tra. |

### Toggle button khác checkbox

```html
<button id="to-sang"
        type="button"
        aria-pressed="false">
  Tô sáng cú pháp
</button>
```

Nút này **bật hoặc tắt một chế độ**. Nếu nó không điều khiển một vùng ẩn/hiện theo mô hình disclosure, không cần `aria-expanded`. Nếu nó không phải checkbox/switch, không gắn `aria-checked` để thay `aria-pressed`.

### Trang hiện tại khác tab được chọn

```html
<nav aria-label="Các chương">
  <a href="/html/co-ban">HTML cơ bản</a>
  <a href="/html/aria" aria-current="page">ARIA trong HTML</a>
</nav>
```

Đây là điều hướng giữa **trang**, nên `aria-current="page"` phù hợp hơn `aria-selected`. Một link trong nav không biến thành tab chỉ vì được tô nền nổi bật.

## 20. Trạng thái Boolean và giá trị string trong DOM

Khi đặt thuộc tính ARIA bằng JavaScript, giá trị trong markup là **chuỗi ký tự**:

```javascript
button.setAttribute("aria-expanded", "true");
button.setAttribute("aria-expanded", "false");
```

Không nhầm với `Boolean(...)` trong JavaScript:

```javascript
Boolean("false");
// true, vì chuỗi không rỗng

button.getAttribute("aria-expanded") === "true";
// Chỉ true khi thuộc tính đúng chuỗi "true"
```

Sai:

```javascript
const open = Boolean(button.getAttribute("aria-expanded"));
// Khi aria-expanded="false", open vẫn là true!
```

Đúng:

```javascript
const open =
  button.getAttribute("aria-expanded") === "true";
```

Có thể dùng các thuộc tính phản ánh ARIA của DOM ở môi trường hỗ trợ, nhưng khi dạy người mới, `getAttribute()`/`setAttribute()` với chuỗi rõ ràng thường dễ quan sát hơn.

### Không gắn `aria-checked="false"` để thay việc bỏ thuộc tính tùy ý

Vai trò khác nhau có quy tắc khác nhau về trạng thái hỗ trợ. Với widget tùy biến có trạng thái checked, bạn thường cần một giá trị rõ ràng `true`/`false`. Nhưng với một nút bình thường không thuộc mô hình checked, **không nên gắn `aria-checked` chút nào**.

Tương tự, `aria-expanded="false"` không phải “thuộc tính mặc định nên có trên mọi button”. Chỉ công bố khi nút thực sự điều khiển một vùng có thể mở/thu gọn.

## 21. Một nguồn sự thật cho trạng thái

Khi code phức tạp, việc đọc trạng thái từ nhiều nơi dễ dẫn đến mâu thuẫn:

```javascript
// Có ba nguồn có thể không đồng nhất:
let isOpen = true;
panel.hidden = true;
button.setAttribute("aria-expanded", "false");
```

Tốt hơn là có **một nguồn sự thật** và một hàm render:

```javascript
const state = {
  expanded: false
};

function render() {
  panel.hidden = !state.expanded;
  button.setAttribute(
    "aria-expanded",
    String(state.expanded)
  );
}

button.addEventListener("click", () => {
  state.expanded = !state.expanded;
  render();
});

render();
```

Đối với widget chỉ có một nút, đọc từ `panel.hidden` rồi cập nhật cả hai cũng có thể đủ. Đối với tabs, menu hoặc nhiều checkbox, **một state object và hàm render rõ ràng** thường giúp bảo trì tốt hơn.

Quy tắc thực hành:

1. Xác định **trạng thái logic** của widget.
2. Khi có tương tác hợp lệ, cập nhật trạng thái logic.
3. Đồng bộ DOM hiển thị, lớp CSS, thuộc tính native/ARIA.
4. Đồng bộ focus và dữ liệu form nếu widget cần.
5. Đọc lại bằng DevTools và thử bàn phím/trình đọc màn hình.

### Đừng dùng màu như nguồn sự thật

Nếu tab được chọn chỉ vì có class `active`, còn `aria-selected` không đổi, người dùng công nghệ hỗ trợ có thể nhận trạng thái cũ. Class CSS chỉ nên là **biểu diễn giao diện** của trạng thái logic hoặc trạng thái ARIA phù hợp.

## 22. Đồng bộ khi DOM thay đổi động

Một trang học có thể tải nội dung theo yêu cầu, thêm tab mới hoặc xóa phần tử sau khi người dùng thao tác. Trong trường hợp đó cần xem xét cả trạng thái và **quan hệ ID**.

Ví dụ các rủi ro:

- Nút accordion vẫn có `aria-controls="panel-x"` nhưng `panel-x` đã bị xóa.
- Tab được chọn bị xóa nhưng phần `aria-selected="true"` cũ không còn; người dùng không biết panel nào đang hoạt động.
- Một component được render lại tạo **ID trùng**, làm `aria-controls`/`aria-labelledby` trỏ nhầm phần tử.
- Focus đang nằm trong panel, sau đó panel bị `hidden`; focus có thể mất vị trí hợp lý.
- Tải panel thất bại nhưng UI vẫn báo đã chọn và không giải thích lỗi.
- Hai listener click được gắn lặp khiến mỗi lần nhấn widget chuyển trạng thái hai lần.

Khi cập nhật DOM:

```text
Thao tác của người dùng
        |
        v
Xác nhận widget còn tồn tại và thao tác hợp lệ
        |
        v
Cập nhật state
        |
        v
Cập nhật DOM + quan hệ ID + ARIA
        |
        v
Chọn focus hợp lý + thông báo kết quả nếu cần
```

Không cần phát live region cho mọi lần đổi trạng thái nhỏ nếu công nghệ hỗ trợ đã công bố `expanded`/`selected`/`checked` khi focus. Với nội dung được tải **bất đồng bộ** và kết quả đáng chú ý, có thể dùng vùng trạng thái phù hợp, nhưng cần tránh thông báo trùng lặp.

## 23. Focus và bàn phím phải phù hợp với vai trò được công bố

Trạng thái ARIA chính xác vẫn chưa đủ nếu người dùng **không thể thao tác**.

| Widget | Phím thường gặp | Điểm phải kiểm tra |
| --- | --- | --- |
| Nút disclosure | Tab để focus, Enter/Space để kích hoạt | `aria-expanded` đổi cùng panel. |
| Tablist ngang | Tab vào tab đang hoạt động, mũi tên trái/phải chuyển giữa tab; Home/End khi được hỗ trợ | Selected, focus và panel khớp mô hình kích hoạt. |
| Checkbox native | Tab để focus, Space để đổi checked | Không cần `aria-checked` thêm. |
| Radio native | Di chuyển trong nhóm bằng các phím mũi tên theo môi trường | Tên nhóm và trạng thái chọn đúng. |
| Custom checkbox | Tab và Space cần được cài đặt rõ | `aria-checked` + diện mạo + hành vi đồng bộ. |

Với tablist **tùy biến**, không được chỉ đặt `role="tab"` và hy vọng phím mũi tên tự hoạt động. Với checkbox tùy biến, `role="checkbox"` không tự xử lý Space.

### Cẩn thận với việc gỡ focus

Nếu đang focus một nút trong panel B rồi ứng dụng ẩn panel B để mở panel A, focus có thể rơi vào phần tử đã bị ẩn. Hãy chọn một đích focus hợp lý, thường là tab A hoặc phần nội dung liên quan, theo tương tác hiện tại.

Đừng tự động focus heading của panel trong mọi lần chọn tab nếu thao tác mũi tên đã focus tab và người dùng còn muốn duyệt tab. Chỉ điều chuyển focus khi có lý do UX rõ ràng và đã thử với người dùng bàn phím.

## 24. Phân biệt `hidden`, `inert`, CSS và trạng thái ARIA

Một số thuộc tính thường bị coi là thay thế lẫn nhau nhưng không phải:

| Cơ chế | Tác dụng chính | Không tự làm gì? |
| --- | --- | --- |
| `hidden` | Ẩn phần tử khỏi hiển thị/tương tác theo cơ chế HTML thông thường. | Không tự đổi `aria-expanded` trên nút liên quan. |
| `inert` | Làm vùng không tương tác/focus theo quy tắc nền tảng. | Không tự tạo trạng thái selected/checked đúng. |
| `display: none` | Không hiển thị phần tử và thường loại khỏi cây truy cập. | Không tự đổi thông tin trạng thái của điều khiển liên quan. |
| `aria-hidden="true"` | Ẩn nội dung khỏi cây khả năng tiếp cận khi áp dụng đúng. | Không tự ẩn trên màn hình hoặc chặn focus. |
| `aria-expanded` | Công bố trạng thái mở/đóng của điều khiển. | Không tự ẩn/hiện nội dung. |
| `aria-selected` | Công bố lựa chọn của mục trong widget. | Không tự thay panel hoặc focus. |
| `aria-checked` | Công bố trạng thái checked của widget hỗ trợ. | Không tự thay giá trị form hoặc xử lý phím. |

**Không dùng `aria-hidden="true"` lên vùng vẫn chứa các điều khiển có thể focus** rồi nghĩ nó tương đương `hidden`. Điều đó có thể tạo điểm focus không được công nghệ hỗ trợ công bố phù hợp.

Đối với vùng accordion đóng, `hidden` trên panel là một cách phổ biến; đối với tab không hoạt động, `hidden` trên panel cũng có thể phù hợp. Cần bảo đảm nội dung quan trọng vẫn có đường truy cập khi script lỗi.

## 25. Tránh trạng thái ARIA sai hoặc lặp native semantics

Một số mẫu nên tránh:

```html
<!-- Không cần aria-checked; checked native mới là nguồn thật -->
<input type="checkbox" checked aria-checked="false">

<!-- Nút submit không phải tab trong tablist -->
<button type="submit" aria-selected="true">Gửi</button>

<!-- Không có vùng mở/thu gọn để phản ánh -->
<button type="button" aria-expanded="false">Lưu bài</button>

<!-- Không có hành vi switch từ một div tĩnh -->
<div role="switch" aria-checked="true">Bật âm thanh</div>
```

Cách sửa tương ứng:

```html
<label>
  <input type="checkbox" checked name="nhan-tin" value="yes">
  Nhận tin mới
</label>

<button type="submit">Gửi</button>

<button type="button">Lưu bài</button>

<label>
  <input type="checkbox" name="bat-am-thanh" value="yes">
  Bật âm thanh
</label>
```

Khi một widget native đã đủ đáp ứng, **ít ARIA hơn có thể đồng nghĩa ít rủi ro hơn**.

Nếu phải dùng ARIA để mô tả một hành vi tùy biến, phải có **lý do gắn với vai trò thực tế**. Không đánh giá chất lượng accessibility bằng tổng số thuộc tính `aria-*` xuất hiện trong mã.

## 26. `aria-disabled`, `aria-invalid` và trạng thái đang xử lý

Một số trạng thái không phải chủ đề chính nhưng thường xuất hiện cạnh accordion, tabs và checkbox:

- `aria-disabled="true"`: công bố trạng thái không khả dụng, **không tự ngăn click hoặc submit**.
- `aria-invalid="true"`: công bố trường đang bị đánh dấu lỗi, **không tự kiểm tra giá trị**.
- `aria-busy="true"`: biểu thị vùng đang được cập nhật/đang bận trong những ngữ cảnh thích hợp; không tự tải dữ liệu.
- `required`: ràng buộc HTML trên những input được hỗ trợ; khác `aria-required="true"` chỉ công bố trạng thái truy cập.

Ví dụ tab tải nội dung từ mạng:

```html
<section
  id="panel-bai-tap"
  aria-busy="true"
  aria-labelledby="tab-bai-tap"
>
  <p>Đang tải bài tập…</p>
</section>
```

Đây là một trạng thái **minh họa**, chưa có logic mạng. Khi tải xong hoặc thất bại, ứng dụng cần cập nhật nội dung và **gỡ `aria-busy` hoặc đổi về `false`** theo ngữ cảnh. Không để người dùng nghe trạng thái “đang bận” mãi dù request đã kết thúc.

Nếu một nút bị `disabled` native vì chưa thể thao tác, nó thường không vào thứ tự Tab như nút khả dụng. Nếu thiết kế cần giữ focus để giải thích tại sao không khả dụng, có thể xem xét `aria-disabled` với **logic chặn thao tác thật** và thông báo phù hợp; không coi `aria-disabled` là cơ chế chặn thực thi.

## 27. Giá trị form khác trạng thái ARIA

Một lỗi nghiệp vụ lớn là tin rằng các giá trị ARIA sẽ được trình duyệt tự đưa vào form.

Xét:

```html
<form action="/dang-ky" method="post">
  <div
    role="checkbox"
    tabindex="0"
    aria-checked="true"
  >
    Nhận tài liệu
  </div>

  <button type="submit">Đăng ký</button>
</form>
```

`<div>` trên **không phải input form** có `name`/`value`. `aria-checked="true"` không khiến `FormData` chứa “nhan-tai-lieu=yes”.

Cách HTML gốc:

```html
<form action="/dang-ky" method="post">
  <label>
    <input
      type="checkbox"
      name="nhan-tai-lieu"
      value="yes"
    >
    Nhận tài liệu
  </label>

  <button type="submit">Đăng ký</button>
</form>
```

Khi checkbox được chọn và không bị disabled, form có thể gửi `nhan-tai-lieu=yes`. Khi không chọn, trường này thường **không được gửi**.

Đối với một widget ARIA tùy biến thực sự cần gửi dữ liệu, bạn phải thiết kế tích hợp form rõ ràng, kiểm tra `new FormData(form)` và xác thực lại trên máy chủ. Các giá trị `aria-selected`, `aria-expanded` hay `aria-checked` **không phải hợp đồng submit của HTML**.

## 28. Khi JavaScript hoặc mạng lỗi, nội dung vẫn cần có đường truy cập

Ví dụ tabs đã xây dựng theo hướng **mỗi section có nội dung trong HTML ban đầu**, rồi script mới chuyển thành widget có panel ẩn/hiện. Đây là một cách tránh mất bài học khi file JavaScript không tải.

Ngược lại, nếu HTML chỉ có:

```html
<div id="course-tabs"></div>
<script src="/assets/course-tabs.js"></script>
```

và script tải thất bại, người học có thể không thấy nội dung nào. Dù script khi chạy có dùng `aria-selected` đúng, thiết kế tổng thể vẫn **không bền vững trước lỗi tài nguyên**.

Các nguyên tắc:

1. Nội dung bài học, liên kết và điều khiển form thiết yếu nên có **HTML nền có thể hiểu được**.
2. Với disclosure đơn giản, ưu tiên `<details>` khi phù hợp.
3. Nếu script nâng cấp thành tablist, chỉ ẩn panel và hiện nút tab **sau khi logic đã sẵn sàng**.
4. Nếu request lấy dữ liệu tab thất bại, trình bày lỗi và đường thử lại an toàn; không để tab thông báo đã chọn nhưng panel rỗng không giải thích.
5. Không dùng ARIA để che việc thao tác không thực sự hoạt động.
6. Với form gửi dữ liệu, dùng nút submit native và validation phía máy chủ dù UI có JavaScript.

**Progressive enhancement** không yêu cầu mọi hiệu ứng phải giống hệt khi script tắt. Nó yêu cầu nội dung và hành động quan trọng có **phương án dùng được**.

## 29. Kiểm tra bằng DOM và DevTools

Một bước kiểm tra cơ bản là đọc trạng thái hiện tại ngay trong DOM.

HTML:

```html
<button id="doc-huong-dan"
        type="button"
        aria-expanded="false"
        aria-controls="panel-huong-dan">
  Hướng dẫn
</button>
<div id="panel-huong-dan" hidden>
  Nội dung hướng dẫn.
</div>
```

JavaScript:

```javascript
const button = document.querySelector("#doc-huong-dan");
const panel = document.querySelector("#panel-huong-dan");

button.getAttribute("aria-expanded");
// "false"

panel.hidden;
// true

button.getAttribute("aria-controls");
// "panel-huong-dan"

document.getElementById(
  button.getAttribute("aria-controls")
) === panel;
// true
```

Kiểm tra tab:

```javascript
const activeTabs =
  document.querySelectorAll('[role="tab"][aria-selected="true"]');

activeTabs.length;
// 1 nếu widget một-tab-đang-chọn hoạt động đúng.
```

Kiểm tra checkbox native:

```javascript
const input = document.querySelector('input[type="checkbox"]');

input?.checked;
// true hoặc false theo trạng thái hiện tại.
```

**Giới hạn:** Một DOM selector tìm được `aria-selected="true"` không chứng minh rằng tab đúng được đọc bởi công nghệ hỗ trợ, panel đúng đang hiện hay phím mũi tên hoạt động. Phải kiểm tra **nhiều lớp**.

### Accessibility inspector

Trong DevTools, hãy chọn widget và quan sát:

- Computed name/tên truy cập.
- Role/vai trò.
- States/properties như expanded, selected, checked.
- Quan hệ với panel và mô tả khi công cụ hiển thị.
- Thay đổi sau khi người dùng thao tác thực.

Không phải mọi trình duyệt hiển thị cùng nhãn hoặc cùng cấu trúc inspector. Kết quả cần kiểm chứng trên trình duyệt và công nghệ hỗ trợ mục tiêu.

## 30. Kiểm thử bằng bàn phím và trình đọc màn hình

Một checklist thao tác thủ công:

**Accordion/disclosure:**

1. Dùng Tab focus nút mở.
2. Nhấn Enter hoặc Space để mở.
3. Xác nhận panel xuất hiện và công nghệ hỗ trợ công bố trạng thái mở tương ứng.
4. Nhấn lại để đóng, kiểm tra panel ẩn và `aria-expanded` đổi về false.
5. Thử khi CSS chưa tải, xem thứ tự và nội dung có hợp lý.

**Tabs:**

1. Dùng Tab đi vào nhóm tab; focus phải đến một tab hợp lý.
2. Thử mũi tên trái/phải, Home/End và theo dõi focus.
3. Xác nhận mô hình tự động hoặc thủ công hoạt động đúng như tài liệu.
4. Kiểm tra chỉ tab phù hợp mang `aria-selected="true"`; panel đúng hiện.
5. Dùng Tab đi tiếp vào panel/điều khiển tiếp theo; không bị kẹt focus.
6. Tắt JavaScript, bảo đảm nội dung bài học vẫn đọc được theo phương án nền.

**Checkbox:**

1. Dùng Tab focus checkbox.
2. Nhấn Space để đổi lựa chọn.
3. Với checkbox native, nghe trạng thái checked; với tùy biến, kiểm tra `aria-checked` và dấu chọn.
4. Thử trạng thái mixed nếu thiết kế có “Chọn tất cả”.
5. Kiểm tra dữ liệu thật có trong `FormData` khi được chọn; không chỉ kiểm tra ARIA.

**Lỗi mạng và thay đổi động:**

1. Giả lập tải chậm và thất bại của tài nguyên.
2. Nếu thao tác thất bại, trạng thái ARIA có phản ánh đúng không?
3. Focus có còn ở điều khiển hợp lý không?
4. Có thông báo bằng chữ và cách thử lại hợp lý không?
5. Không công bố thao tác thành công trước khi có xác nhận đáng tin.

Cần thử ít nhất một tổ hợp **trình duyệt + trình đọc màn hình** đại diện khi có thể. Không khẳng định một câu sẽ được đọc đúng nguyên văn trên mọi hệ điều hành.

## 31. Lỗi thường gặp và hướng sửa

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đặt `aria-expanded="true"` nhưng panel vẫn `hidden`. | Trạng thái công bố sai với nội dung. | Dùng một hàm cập nhật cả hai. |
| Chỉ thay `panel.hidden` mà không cập nhật `aria-expanded`. | Công nghệ hỗ trợ nhận trạng thái cũ. | Đồng bộ ARIA sau mọi thao tác. |
| Gắn `aria-expanded` cho nút không điều khiển vùng mở/đóng. | Công bố ngữ nghĩa không có thật. | Bỏ thuộc tính. |
| Dùng `aria-selected` trên nút submit vì nó có class `selected`. | Thuộc tính không đúng widget. | Dùng trạng thái đúng hoặc bỏ ARIA dư thừa. |
| Chuyển panel tab nhưng không đổi `aria-selected` của tab cũ. | Có thể nhiều tab cùng true hoặc selected sai. | Cập nhật toàn bộ nhóm. |
| Gắn `role="tab"` nhưng không hỗ trợ mũi tên/focus. | Vai trò không khớp hành vi bàn phím. | Triển khai tab pattern đầy đủ hoặc dùng giao diện HTML đơn giản. |
| Nhầm focus tab với tab selected trong chế độ thủ công. | Panel đổi khi người dùng chỉ muốn duyệt tab. | Chọn rõ manual/automatic activation. |
| Gắn `aria-checked` lên checkbox native có `checked`. | Hai nguồn trạng thái có thể mâu thuẫn. | Dùng `input.checked` native. |
| Đặt `aria-checked="mixed"` lên switch hoặc radio. | Giá trị không có ý nghĩa mong muốn theo vai trò. | Chỉ dùng mixed với vai trò hỗ trợ; chọn mô hình nghiệp vụ đúng. |
| Tạo `<div role="checkbox">` nhưng không có tabindex/Space. | Người dùng bàn phím không thao tác được. | Dùng input native hoặc cài đặt trọn vẹn. |
| Dùng `aria-checked="true"` rồi kỳ vọng `FormData` tự gửi. | Không có cặp tên–giá trị. | Dùng điều khiển form thật hoặc tích hợp form phù hợp. |
| Gắn `aria-pressed` và `aria-selected` cho một widget chỉ vì đều nghĩa “bật”. | Mô tả hai mô hình không tương thích. | Chọn thuộc tính theo vai trò và hành vi. |
| Dùng `aria-current` thay `aria-selected` trong tablist. | Nhầm trang hiện tại với tab đang chọn. | Dùng selected cho tab, current cho điều hướng/bước. |
| Đọc `Boolean("false")` để xác định trạng thái. | Trả true sai. | So sánh chuỗi `=== "true"`. |
| Ẩn panel đang chứa focus mà không xử lý focus. | Người dùng bị mất ngữ cảnh. | Dời focus hợp lý trước/khi chuyển panel. |
| Dùng `aria-hidden` để giả `hidden` nhưng phần tử vẫn focus được. | Điểm focus thiếu ngữ nghĩa truy cập. | Dùng cơ chế ẩn/inert phù hợp. |
| Trang chỉ có tab UI tạo bằng script, HTML nền rỗng. | JS lỗi làm mất toàn bộ nội dung. | Progressive enhancement, HTML nền hữu ích. |
| Tin rằng DevTools nhìn đúng attribute nghĩa là widget truy cập được. | Bỏ sót bàn phím, vai trò, focus và thông báo thực. | Kiểm thử thủ công với công nghệ hỗ trợ. |

## 32. Bài thực hành: đồng bộ ba trạng thái

Các tình huống dưới đây là **bài tập độc lập** trên trang học WEB_HTML, không cần gọi API thật. Mỗi bài có đủ dữ kiện để tự giải và phần đáp án để đối chiếu.

**Bài A — Phân biệt ý nghĩa:** Điền thuộc tính thích hợp cho ba trường hợp: nút mở hướng dẫn, tab “Ví dụ” đang được chọn trong tablist, checkbox tùy biến “Nhận thông báo” đang chọn.

**Bài B — Tìm lỗi accordion:** Đoạn này có trạng thái nào mâu thuẫn? Sửa bằng cách cập nhật logic, không chỉ sửa CSS.

```html
<button aria-expanded="true" aria-controls="mo-ta" type="button">
  Hướng dẫn
</button>
<div id="mo-ta" hidden>Nhập email hợp lệ.</div>
```

**Bài C — Tab chưa hoàn chỉnh:** Một nhóm có ba phần tử `role="tab"` nhưng chỉ xử lý click, không quản lý focus hoặc mũi tên. Cần bổ sung những gì để đúng mô hình tablist? `aria-selected` có tự làm phím mũi tên hoạt động không?

**Bài D — Native checkbox:** Cho input sau. Có cần gắn `aria-checked="true"` không? Khi người dùng bỏ chọn, đọc thuộc tính nào để biết trạng thái hiện tại?

```html
<label>
  <input id="nhan-slide" type="checkbox"
         name="tai-lieu" value="slide" checked>
  Nhận slide
</label>
```

**Bài E — Mixed:** Nhóm có ba checkbox con, người dùng chọn hai. Ô “Chọn tất cả” native nên có `checked` và `indeterminate` như thế nào? Trạng thái pha trộn có tự gửi một giá trị “mixed” không?

**Bài F — Chọn attribute:** “Tô sáng cú pháp” là toggle button, còn “ARIA trong HTML” là liên kết trang hiện tại trong thanh điều hướng. Nên dùng `aria-pressed`, `aria-current` hay `aria-selected`?

**Bài G — Custom checkbox và form:** `<div role="checkbox" aria-checked="true">` nằm trong `<form>`. `new FormData(form)` có tự nhận giá trị của div không? Đề xuất cách triển khai phù hợp.

**Bài H — Đồng bộ dynamic tabs:** Sau khi chọn tab 2, giao diện đang hiện panel 2 nhưng `aria-selected="true"` vẫn trên tab 1. Vì sao sai? Nêu các mục phải cập nhật trong một lần kích hoạt.

**Bài I — Lỗi JavaScript:** Một trang chỉ tạo tab panels từ file JS tải sau. Nếu file JS lỗi, nội dung khóa học biến mất. Đề xuất bản HTML nền và trình tự nâng cấp để nội dung vẫn hữu ích.

**Bài J — Boolean trong DOM:** Giải thích vì sao `Boolean(button.getAttribute("aria-expanded"))` là cách đọc sai khi attribute bằng `"false"`. Viết cách đọc đúng.

### Đáp án tự đối chiếu

**Bài A:** Nút mở hướng dẫn dùng `aria-expanded`; tab “Ví dụ” trong tablist dùng `aria-selected="true"`; checkbox tùy biến có hành vi đúng dùng `aria-checked="true"`. Cả ba cần được đồng bộ với nội dung/logic thực.

**Bài B:** Nút công bố “đang mở” nhưng `div.hidden` vẫn true. Nếu muốn trạng thái ban đầu đóng, sửa `aria-expanded="false"` và giữ `hidden`. Sau khi click, làm panel hiện đồng thời đặt expanded true:

```javascript
const button = document.querySelector('[aria-controls="mo-ta"]');
const panel = document.querySelector("#mo-ta");

button.addEventListener("click", () => {
  const expanded = panel.hidden;
  panel.hidden = !expanded;
  button.setAttribute("aria-expanded", String(expanded));
});
```

**Bài C:** Cần `role="tablist"`, tab có tên, `aria-controls` tới panel, panel có `role="tabpanel"` và `aria-labelledby`, chỉ tab hoạt động selected, quản lý `tabindex`/focus, mũi tên/Home/End, Enter/Space theo mô hình chọn. `aria-selected` **không tự cài đặt** phím mũi tên.

**Bài D:** Không cần thêm `aria-checked`. Dùng `document.querySelector("#nhan-slide").checked` để đọc trạng thái hiện tại; `checked` trong HTML là giá trị mặc định và `defaultChecked` có thể giữ true sau khi người dùng bỏ chọn.

**Bài E:** Với hai trong ba ô con chọn, `master.checked = false` và `master.indeterminate = true`. Trạng thái mixed không tự tạo giá trị submit thứ ba; những checkbox con được chọn mới gửi dữ liệu của chúng.

**Bài F:** Toggle button dùng `aria-pressed`; link đến trang hiện tại dùng `aria-current="page"`. `aria-selected` phù hợp cho tab hoặc widget selected, không dùng thay trạng thái điều hướng hiện tại.

**Bài G:** Không. `<div>` không phải successful form control, dù có `aria-checked="true"`. Nên dùng `<input type="checkbox" name="..." value="...">` native hoặc xây cơ chế tích hợp form rõ ràng và kiểm tra `FormData`/backend.

**Bài H:** Người dùng nhìn thấy panel 2 nhưng trình đọc màn hình có thể được báo tab 1 đang chọn. Cần cập nhật selected cho toàn bộ nhóm, `tabIndex` theo mô hình focus, panel `hidden`, quan hệ ID vẫn đúng và focus phù hợp.

**Bài I:** Đưa các section nội dung vào HTML ngay từ đầu, có heading và văn bản đọc được. Nút điều khiển tabs có thể `hidden` cho tới khi script khởi tạo role, quan hệ, selected, focus và panel xong; sau đó script mới hiện tablist và ẩn những panel không hoạt động. Nếu JS lỗi, cả section vẫn đọc được.

**Bài J:**

```javascript
Boolean("false");
// true — vì "false" là chuỗi không rỗng.

button.getAttribute("aria-expanded") === "true";
// true chỉ nếu giá trị thuộc tính là chuỗi "true".
```

Vì vậy, so sánh trực tiếp với chuỗi `"true"` thay vì đưa chuỗi `"false"` vào `Boolean()`.

## 33. Checklist trước khi xuất bản

- Đã nhận diện đúng widget: disclosure/accordion, tabs, checkbox, radio, switch hay toggle button?
- `aria-expanded` chỉ dùng khi điều khiển thật sự mở/thu gọn vùng liên quan?
- `aria-selected` được dùng trên vai trò hỗ trợ selected, không gắn lên nút bất kỳ?
- `aria-checked` được dùng khi có vai trò checked tùy biến, không lặp thông tin native vô ích?
- Giá trị `true`/`false`/`mixed` có hợp lệ đối với **vai trò** tương ứng?
- Với accordion, `aria-expanded` và trạng thái panel `hidden` có luôn khớp?
- Với tabs, chỉ tab phù hợp mang selected, panel đúng hiển thị, focus và `tabindex` nhất quán?
- Với checkbox native, có dùng `input.checked` và khi cần `indeterminate` thay vì tự quản lý ARIA trùng?
- Với widget tùy biến, đã có focus, Enter/Space/mũi tên theo đúng mô hình và dấu hiệu focus rõ?
- Có tách `aria-selected` khỏi focus trong mô hình tabs kích hoạt thủ công?
- `aria-controls` và `aria-labelledby` có trỏ tới ID tồn tại, duy nhất và đúng đối tượng?
- Tên truy cập của nút/tab/checkbox có ý nghĩa, không mâu thuẫn với nhãn nhìn thấy?
- Nếu có trạng thái đang bận/lỗi/disabled, thông tin ARIA và hành vi thực có đúng không?
- Mọi trạng thái động có đi qua một hàm hoặc cơ chế cập nhật thống nhất, tránh sót một mặt?
- Có tránh dùng `Boolean("false")` hoặc các phép đọc sai thuộc tính dạng chuỗi?
- Khi ẩn panel hoặc xóa widget, focus có được đưa đến vị trí còn hợp lệ?
- Nếu điều khiển nằm trong form, dữ liệu có thật sự xuất hiện trong `FormData`; server có xác thực lại?
- Nếu CSS/JavaScript không tải, nội dung chính và thao tác thiết yếu vẫn có đường sử dụng?
- Đã thử bằng bàn phím, DevTools Accessibility Inspector và công nghệ hỗ trợ trên môi trường đại diện?
- Đã xác nhận giao diện, trạng thái ARIA và kết quả nghiệp vụ cùng phản ánh **một sự thật**?

**Ghi nhớ:** `aria-expanded` mô tả **vùng đang mở hay đóng**; `aria-selected` mô tả **mục đang được chọn trong widget thích hợp**; `aria-checked` mô tả **trạng thái chọn của widget có vai trò tương ứng**. Chúng không tự ẩn/hiện nội dung, không tạo hành vi bàn phím, không ghi dữ liệu vào biểu mẫu. Hãy ưu tiên HTML gốc như `<details>`, `<input type="checkbox">` và `<select>` khi đủ đáp ứng; khi xây widget tùy biến, luôn cập nhật **hành vi, DOM, ARIA, focus và dữ liệu** theo cùng một nguồn trạng thái. Nhờ vậy trang WEB_HTML vẫn dễ hiểu khi sử dụng bàn phím, trình đọc màn hình hoặc khi tài nguyên tải chậm và gặp lỗi.
