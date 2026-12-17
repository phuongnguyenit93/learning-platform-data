# Custom element, quy tắc đặt tên và markup có thể nâng cấp

Trong chương **Template và cấu trúc tái sử dụng** của học phần **WEB_HTML**, chúng ta tìm hiểu cách tạo một phần tử HTML có tên riêng bằng **Custom Elements API**. Thay vì sao chép cùng một đoạn mã xử lý ở nhiều nơi, ứng dụng có thể định nghĩa phần tử như `<note-counter>`, `<reading-status>` hoặc `<lesson-card>`, rồi sử dụng chúng trong tài liệu HTML.

Nhưng đặt một tên thẻ lạ **không tự tạo ra ngữ nghĩa và hành vi**. Một custom element chưa được JavaScript định nghĩa có thể tồn tại trong DOM như một phần tử chưa nâng cấp (*unupgraded element*). Khi mã định nghĩa được tải và chạy, trình duyệt có thể **nâng cấp** các phần tử phù hợp thành những đối tượng có hành vi của lớp đã đăng ký. Vì vậy, thiết kế tốt cần trả lời: **Trước lúc nâng cấp, người dùng còn đọc hoặc thao tác được nội dung chính không?**

Đây là bài học quan trọng đối với mục tiêu **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận; hiểu quá trình trình duyệt phân tích HTML, tạo DOM và tải script; bảo đảm trang vẫn hữu ích khi tài nguyên đến chậm hoặc JavaScript gặp lỗi.

Sau bài học, bạn có thể:

- Giải thích custom element là gì và **không** phải là gì.
- Phân biệt **autonomous custom element** và **customized built-in element**.
- Đặt tên hợp lệ cho custom element, tránh tên thiếu dấu gạch nối, chữ hoa ASCII và tên được dành riêng.
- Đăng ký phần tử bằng `customElements.define()`, quan sát trạng thái bằng `get()` và `whenDefined()`.
- Hiểu thời điểm nâng cấp, các callback vòng đời và tác động của thứ tự phân tích HTML.
- Dùng **light DOM**, phần tử HTML gốc và nội dung dự phòng để giữ trang có ích trước/sau khi nâng cấp.
- Biết khi nào **Shadow DOM**, `<template>` hoặc `<slot>` hữu ích và những giới hạn khả năng truy cập cần lưu ý.
- Tạo ví dụ có thể chạy được mà không cần thư viện: `<note-counter>` nâng cấp một biểu mẫu có `<textarea>` sẵn.

## 1. Custom element là một phần tử được định nghĩa, không chỉ một kiểu CSS

Trong HTML thông thường, các thẻ như `<p>`, `<a>`, `<button>`, `<form>` có ngữ nghĩa và hành vi đã được tiêu chuẩn xác định. Ví dụ, `<button type="submit">` có thể kích hoạt gửi biểu mẫu; `<a href="...">` là liên kết; `<details>` hỗ trợ mở/thu gọn nội dung mà không cần viết JavaScript.

Với **custom element**, tác giả trang có thể đăng ký một tên thẻ mới và gắn lớp JavaScript với tên đó:

```html
<lesson-card>
  <h2>Bài học về liên kết</h2>
  <p>Tìm hiểu cách dùng thẻ a và địa chỉ URL.</p>
  <a href="/bai-hoc/lien-ket">Đọc bài học</a>
</lesson-card>
```

Khi chưa có mã định nghĩa, phần tử `lesson-card` vẫn có thể **chứa các phần tử con HTML gốc**: tiêu đề, đoạn văn và liên kết. Người dùng vẫn có thể đọc và đi tới liên kết. Khi script đăng ký `lesson-card` chạy, mã có thể bổ sung kiểu trình bày hoặc chức năng tương tác.

**Không nên viết:**

```html
<!-- Chỉ có custom tag, thiếu nội dung dự phòng -->
<lesson-card data-url="/bai-hoc/lien-ket"></lesson-card>
```

rồi mặc định rằng JavaScript sẽ luôn tạo đủ tiêu đề, mô tả và liên kết. Nếu script không tải, nội dung này có nguy cơ **trống hoàn toàn**.

### Custom element và Web Components có quan hệ thế nào?

**Web Components** thường chỉ một nhóm công nghệ cho phép tạo giao diện tái sử dụng, chủ yếu gồm:

| Công nghệ | Vai trò | Có bắt buộc dùng cùng nhau không? |
| --- | --- | --- |
| **Custom Elements** | Đăng ký tên thẻ riêng và hành vi vòng đời. | Có thể dùng độc lập với Shadow DOM. |
| **Shadow DOM** | Tạo một cây DOM riêng được gắn với phần tử chủ, hỗ trợ đóng gói cấu trúc và phạm vi CSS. | Không bắt buộc cho mọi custom element. |
| **`<template>`** | Lưu một mảnh DOM chưa được render/thi hành như nội dung trang thông thường cho đến khi được dùng. | Tùy nhu cầu; không tự đăng ký phần tử. |
| **`<slot>`** | Xác định nơi nội dung light DOM được đưa vào khi thành phần dùng Shadow DOM. | Chỉ cần khi thiết kế thành phần có slot. |

Bạn có thể làm custom element với **light DOM** (không tạo Shadow DOM), hoặc làm custom element có Shadow DOM để đóng gói nhiều hơn. **Không có yêu cầu phải sử dụng mọi công nghệ trên mới được gọi là custom element.**

## 2. Hai họ custom element: autonomous và customized built-in

### Autonomous custom element

Đây là dạng thường gặp nhất: bạn tạo **tên phần tử mới có dấu gạch nối** và đăng ký một lớp kế thừa `HTMLElement`.

```html
<reading-status>
  <span>Bản nháp</span>
</reading-status>
```

```js
class ReadingStatus extends HTMLElement {
  connectedCallback() {
    console.log("Thành phần đã kết nối với tài liệu.");
  }
}

customElements.define("reading-status", ReadingStatus);
```

Trong HTML, tên thẻ là `reading-status`; tên lớp JavaScript `ReadingStatus` có thể dùng kiểu PascalCase vì **quy tắc tên lớp JavaScript khác với quy tắc tên custom element**.

Autonomous custom element **không tự thừa hưởng ngữ nghĩa của `button`, `input` hay `a`**. Nếu cần một hành động có thể bấm bằng bàn phím, hãy đặt `<button>` hoặc `<a>` gốc bên trong thay vì giả định thẻ riêng đã trở thành điều khiển tương ứng.

### Customized built-in element

Dạng này mở rộng một phần tử HTML có sẵn thay vì tạo một thẻ độc lập:

```js
class ExtraButton extends HTMLButtonElement {
  connectedCallback() {
    console.log("Nút có phần mở rộng.");
  }
}

customElements.define("extra-button", ExtraButton, {
  extends: "button"
});
```

Khi dùng trong HTML:

```html
<button is="extra-button" type="button">
  Xem thêm
</button>
```

Khác biệt quan trọng: ở đây phần tử **vẫn là `button` gốc**, với thuộc tính `is` để yêu cầu bản mở rộng. Cách này có các vấn đề **tương thích trình duyệt** (đặc biệt không được hỗ trợ đồng đều trong Safari), nên với tài liệu hướng tới nhiều môi trường, **autonomous custom element kết hợp phần tử gốc bên trong** thường là cách tiếp cận dễ dự đoán hơn.

| Khía cạnh | Autonomous | Customized built-in |
| --- | --- | --- |
| Markup | `<note-counter>...</note-counter>` | `<button is="extra-button">...</button>` |
| Lớp JS cơ sở | `HTMLElement` hoặc lớp phù hợp cho autonomous | Lớp của phần tử được mở rộng, ví dụ `HTMLButtonElement` |
| Đăng ký | `define("note-counter", Constructor)` | `define("extra-button", Constructor, { extends: "button" })` |
| Ngữ nghĩa native của nút | Không tự có | Dựa trên phần tử built-in khi được hỗ trợ |
| Khuyến nghị cho bài học này | **Ưu tiên** để có thể dùng rộng hơn | Chỉ sử dụng khi nắm rõ hỗ trợ mục tiêu |

## 3. Quy tắc đặt tên: không phải tên thẻ bất kỳ cũng hợp lệ

Tên một custom element được đăng ký phải đáp ứng quy tắc **valid custom element name** của HTML. Khi tạo tên cho ứng dụng, nên theo quy ước đơn giản và dễ nhớ:

1. **Bắt đầu bằng một chữ cái ASCII viết thường**, ví dụ `n`, `l`, `x`.
2. **Có ít nhất một dấu gạch nối `-`** để phân biệt với các thẻ HTML hiện hành hoặc trong tương lai.
3. **Không chứa chữ cái ASCII viết hoa** `A`–`Z` trong tên đăng ký.
4. **Không trùng các tên được tiêu chuẩn dành riêng**.
5. Dùng dạng **lowercase-kebab-case** dễ đọc: `lesson-card`, `note-counter`, `progress-summary`. Tiêu chuẩn cho phép thêm một số ký tự Unicode hoặc ký tự khác trong phạm vi nhất định, nhưng các tên ASCII chữ thường, số và dấu gạch nối thường dễ bảo trì và nhất quán hơn.

### Ví dụ tên hợp lệ và không hợp lệ

| Tên | Đăng ký custom element được không? | Lý do |
| --- | --- | --- |
| `note-counter` | **Có** | Chữ thường, có dấu gạch nối. |
| `lesson-card` | **Có** | Tên dễ hiểu theo quy ước. |
| `user-profile-2` | **Có** | Có thể chứa số sau ký tự đầu. |
| `x-hint` | **Có** | Có dấu gạch nối; tên ngắn vẫn hợp lệ. |
| `widget` | **Không** | Thiếu dấu gạch nối. |
| `UserCard` | **Không** | Có chữ hoa ASCII và thiếu dấu gạch nối. |
| `my-Button` | **Không** | Có chữ hoa ASCII. |
| `2fa-panel` | **Không** | Bắt đầu bằng số. |
| `-user-card` | **Không** | Bắt đầu bằng dấu gạch nối. |
| `annotation-xml` | **Không** | Tên được dành riêng trong đặc tả. |
| `font-face` | **Không** | Tên được dành riêng trong đặc tả. |

Danh sách tên được dành riêng gồm: `annotation-xml`, `color-profile`, `font-face`, `font-face-src`, `font-face-uri`, `font-face-format`, `font-face-name` và `missing-glyph`. Đây là ngoại lệ quan trọng: **có dấu gạch nối chưa đủ để bảo đảm tên hợp lệ**.

Các tên `my-widget` hoặc `x-panel` có thể hợp lệ nhưng không nói nhiều về công dụng. Trong dự án thực tế, nên đặt tiền tố theo phạm vi dự án hoặc bộ UI khi giúp tránh xung đột, chẳng hạn `learning-note`, `academy-card`, và tránh tên mô tả quá mơ hồ.

### Những điều rất dễ nhầm

- **Tên lớp có thể viết hoa:** `class NoteCounter extends HTMLElement` là hợp lệ, dù tên thẻ phải là `note-counter`.
- **Tên HTML trong tài liệu thường được phân tích về chữ thường:** đừng đăng ký `My-Card` và hy vọng parser giữ nguyên chữ hoa.
- **Tên custom element không phải tên thuộc tính:** `data-state` hoặc `aria-label` là thuộc tính, không phải thẻ.
- **Dấu gạch nối thuộc tên thẻ:** `<lesson-card>` là một phần tử; `<lesson>` chứa class `card` là mô hình khác.
- **Đăng ký trùng tên gây lỗi:** một tên đã được đăng ký trong cùng registry không thể dùng lại tùy tiện cho một định nghĩa khác.

## 4. Đăng ký bằng `customElements.define()`

Ví dụ tối thiểu:

```html
<hello-note>
  <p>Xin chào từ nội dung HTML ban đầu.</p>
</hello-note>

<script type="module">
  class HelloNote extends HTMLElement {
    connectedCallback() {
      this.setAttribute("data-ready", "yes");
    }
  }

  customElements.define("hello-note", HelloNote);
</script>
```

Ba ý quan trọng:

1. `HelloNote extends HTMLElement` tạo lớp hành vi cho **autonomous custom element**.
2. `customElements.define("hello-note", HelloNote)` liên kết **tên thẻ** với lớp.
3. Khi trình duyệt nâng cấp/kết nối phần tử, `connectedCallback()` có thể chạy và đánh dấu trạng thái trên DOM.

Phần tử `<p>` trong `hello-note` đã có từ markup. **Script chỉ bổ sung thuộc tính**, không chịu trách nhiệm tạo nội dung chính từ con số không.

### `super()` khi có constructor

Nếu bạn định nghĩa `constructor()`, cần gọi `super()` trước khi thao tác với `this`:

```js
class HelloNote extends HTMLElement {
  constructor() {
    super();
    // Khởi tạo trạng thái nội bộ tại đây.
  }
}
```

Trong constructor của custom element, có các **ràng buộc về việc kiểm tra và thay đổi thuộc tính, phần tử con**. Không nên đọc cấu trúc con chưa được parser tạo xong, di chuyển phần tử con hoặc xây dựng toàn bộ nội dung dựa trên light DOM tại thời điểm constructor. Với nhiều thành phần đơn giản, **không cần khai báo constructor**; dùng `connectedCallback()` hoặc cơ chế phù hợp sau khi cấu trúc cần thiết đã sẵn sàng.

### Tránh đăng ký cùng tên hai lần

Khi một tập lệnh được nạp nhiều lần hoặc tích hợp từ nhiều nguồn:

```js
if (!customElements.get("hello-note")) {
  customElements.define("hello-note", HelloNote);
}
```

`customElements.get("hello-note")` trả về lớp đã đăng ký, hoặc `undefined` nếu chưa có. Điều kiện trên là biện pháp tránh lỗi đơn giản khi nạp lại một bản định nghĩa; **không giải quyết xung đột nếu hai thư viện cố tình dùng cùng một tên với hai hành vi khác nhau**. Việc đặt tên có không gian tên rõ ràng vẫn quan trọng.

## 5. Trình duyệt nâng cấp phần tử khi nào?

HTML có thể được phân tích trước khi file JavaScript định nghĩa custom element được tải. Khi gặp:

```html
<note-counter>
  <p>Đây là nội dung có sẵn.</p>
</note-counter>
```

trình duyệt vẫn tạo phần tử tương ứng trong DOM dù tên `note-counter` chưa được đăng ký. Khi script chạy:

```js
customElements.define("note-counter", NoteCounter);
```

các phần tử phù hợp trong tài liệu có thể được **nâng cấp** để dùng hành vi của `NoteCounter`. Những phần tử cùng tên được tạo sau khi đã đăng ký cũng nhận lớp hành vi phù hợp.

Một timeline điển hình:

```text
Trình duyệt nhận HTML
        |
        v
Parser tạo DOM: <note-counter> đã tồn tại
        |
        v
Người dùng đọc nội dung HTML gốc
        |
        v
Script định nghĩa được tải và thực thi
        |
        v
customElements.define("note-counter", ...)
        |
        v
Phần tử được nâng cấp và callback chạy
        |
        v
Hành vi bổ sung sẵn sàng
```

**Không phải lúc nào cũng theo đúng thời gian này:** nếu định nghĩa đã tồn tại trước khi parser gặp phần tử, việc tạo/nâng cấp có thể xảy ra trong quá trình phân tích. Do đó, mã không được mặc định rằng **mọi phần tử con đã được phân tích xong** tại thời điểm `connectedCallback()` chạy.

### Khi nào dùng `defer` hoặc `type="module"`?

Đối với thành phần cần truy vấn các phần tử con trong light DOM, một cách dễ hiểu là **đăng ký sau khi tài liệu đã phân tích cấu trúc cần thiết**. Chẳng hạn:

```html
<note-counter>
  <label for="ghi-chu">Ghi chú</label>
  <textarea id="ghi-chu" name="ghi-chu"></textarea>
</note-counter>

<script type="module" src="/js/note-counter.js"></script>
```

Script module bình thường được xử lý theo cơ chế trì hoãn thực thi phù hợp với quá trình phân tích tài liệu. Nếu dùng script cổ điển, `defer` trên script ngoài có thể giúp tránh chạy trước khi DOM chứa những phần cần thiết đã được parser tạo.

**Lưu ý:** kể cả khi script ở cuối tài liệu, thành phần vẫn có thể được tạo **động** bởi JavaScript trong trạng thái mới chưa đủ con. Một custom element dùng trong thư viện cần thiết kế rõ điều kiện cấu trúc và cách xử lý khi chưa có nội dung kỳ vọng, thay vì chỉ dựa vào vị trí một thẻ script.

### `whenDefined()`: chờ có định nghĩa, không phải chờ dữ liệu bên trong

```js
customElements.whenDefined("note-counter").then(() => {
  console.log("Đã có định nghĩa note-counter.");
});
```

`whenDefined()` trả về Promise sẽ hoàn thành khi tên đã được định nghĩa. Nó **không bảo đảm** mọi dữ liệu bất đồng bộ bên trong thành phần (API, ảnh, yêu cầu mạng) đã tải xong. Đừng dùng `whenDefined()` làm điều kiện để **ẩn nội dung cốt lõi** hoặc chặn một form native vốn có thể sử dụng ngay.

## 6. Vòng đời: connected, disconnected và attributeChanged

Với autonomous custom element, những callback hay gặp:

| Callback | Khi nào hữu ích? | Điều cần thận trọng |
| --- | --- | --- |
| `constructor()` | Khởi tạo trạng thái nội bộ, có thể tạo Shadow DOM. | Không giả định light DOM con đã tồn tại; tuân theo giới hạn constructor. |
| `connectedCallback()` | Kết nối vào tài liệu, thiết lập listener hoặc hành vi bổ sung. | Có thể chạy nhiều lần khi phần tử bị di chuyển/gỡ rồi gắn lại. |
| `disconnectedCallback()` | Dọn listener/tài nguyên khi rời tài liệu. | Tránh để tác vụ cũ hoặc listener còn tồn tại ngoài ý muốn. |
| `attributeChangedCallback(name, old, value)` | Đồng bộ giao diện khi một thuộc tính được theo dõi thay đổi. | Chỉ chạy cho tên trong `observedAttributes`. |
| `adoptedCallback()` | Xử lý khi phần tử chuyển sang tài liệu khác. | Ít gặp ở bài cơ bản; không phải sự kiện “được nối vào DOM” thông thường. |

### Một thành phần trạng thái có thể đổi theo thuộc tính

Markup có nội dung dự phòng:

```html
<reading-status state="draft">
  <span data-status-text>Bản nháp</span>
</reading-status>
```

Định nghĩa JavaScript:

```js
class ReadingStatus extends HTMLElement {
  static get observedAttributes() {
    return ["state"];
  }

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback(name, oldValue, newValue) {
    if (name === "state" && this.isConnected) {
      this.render();
    }
  }

  render() {
    const target = this.querySelector("[data-status-text]");
    if (!target) return;

    const labels = {
      draft: "Bản nháp",
      published: "Đã xuất bản",
      archived: "Đã lưu trữ"
    };

    const state = this.getAttribute("state");
    target.textContent = labels[state] || "Trạng thái chưa xác định";
  }
}

customElements.define("reading-status", ReadingStatus);
```

Khi cần thay trạng thái:

```js
const status = document.querySelector("reading-status");
status.setAttribute("state", "published");
```

Thành phần sẽ hiển thị **“Đã xuất bản”** khi được nâng cấp và kết nối theo cách ví dụ thiết kế. Nếu JavaScript không chạy, người dùng vẫn thấy **“Bản nháp”** trong HTML ban đầu.

**Không xem đây là cơ chế phân quyền hay nguồn trạng thái đáng tin.** Một thuộc tính `state="published"` có thể bị người dùng sửa trong DevTools; hệ thống phải quyết định trạng thái thật tại backend hoặc nguồn dữ liệu đáng tin cậy.

### Vì sao `attributeChangedCallback` phải chịu được lúc con chưa có?

Khi một phần tử đã có thuộc tính trước lúc được nâng cấp, callback thuộc tính có thể được gọi trong quá trình nâng cấp, **trước lúc thành phần hoàn tất các bước khác**. Vì thế ví dụ chỉ `render()` khi `isConnected` và `render()` vẫn kiểm tra tồn tại của `[data-status-text]`. Đừng đặt toàn bộ logic phụ thuộc light DOM vào callback mà không kiểm tra.

## 7. Markup có thể nâng cấp: nội dung gốc phải hữu ích

**Progressive enhancement** là cách thiết kế theo thứ tự:

1. HTML gốc cung cấp **nội dung và tương tác cốt lõi**.
2. CSS cải thiện cách trình bày.
3. JavaScript bổ sung hành vi khi điều kiện cho phép.

Với custom element, điều này đặc biệt quan trọng vì mã định nghĩa có thể đến sau phần HTML.

### Mẫu nên ưu tiên

```html
<lesson-card>
  <article>
    <h2>Hiểu cấu trúc tài liệu HTML</h2>
    <p>
      Tìm hiểu doctype, head, body
      và cách trình duyệt xây dựng DOM.
    </p>
    <a href="/bai-hoc/cau-truc">Mở bài học</a>
  </article>
</lesson-card>
```

Lý do: `article`, `h2`, `p` và `a` đều là HTML gốc có ngữ nghĩa và chức năng riêng. Thành phần có thể thêm kiểu viền, nhãn, bộ đếm hay theo dõi trạng thái sau khi nâng cấp mà không làm biến mất thông tin quan trọng.

### Mẫu cần tránh nếu không có dự phòng

```html
<lesson-card lesson-id="html-001"></lesson-card>
```

Nếu JavaScript phải gọi API để lấy **toàn bộ nội dung**, script bị lỗi hoặc mạng chậm có thể khiến vùng này trống. Cách đó vẫn có thể tồn tại trong ứng dụng cụ thể, nhưng phải có **trạng thái tải, lỗi và nội dung dự phòng** phù hợp. Đừng tự gọi nó là progressive enhancement nếu chức năng quan trọng chỉ tồn tại khi script chạy.

### CSS dành cho phần tử chưa nâng cấp

Custom element autonomous chưa được định nghĩa thường không có kiểu mặc định giống các phần tử HTML đặc biệt. Bạn có thể đặt kiểu trình bày đơn giản:

```css
lesson-card,
note-counter,
reading-status {
  display: block;
}

lesson-card {
  border: 1px solid #888;
  padding: 1rem;
  border-radius: 0.4rem;
}
```

CSS này dùng được dù custom element **chưa đăng ký**, vì tên thẻ vẫn có thể được chọn bằng selector. Nhưng **không sử dụng CSS để giả định phần tử có vai trò ngữ nghĩa**: `display: block` không biến nó thành `article` hay `button`.

Selector `:defined` có thể dùng để nhận biết custom element đã được định nghĩa:

```css
note-counter:defined {
  border-color: #555;
}
```

**Tránh giấu toàn bộ nội dung bằng cách `:not(:defined) { display: none }`** nếu không có phương án thay thế: một script không tải sẽ khiến người dùng vĩnh viễn không đọc được phần quan trọng.

## 8. Ví dụ chính: `<note-counter>` nâng cấp textarea có sẵn

Đây là một ví dụ **có chức năng cốt lõi ngay trong HTML**. Người dùng cần nhập phản hồi bằng nhiều dòng và bấm nút Gửi. Khi custom element chưa được định nghĩa, `<textarea>`, `<label>`, yêu cầu `maxlength` và nút `submit` vẫn hoạt động theo HTML.

Khi JavaScript chạy, thành phần bổ sung **bộ đếm số đơn vị độ dài đã nhập**. Bộ đếm không phải điều kiện để biểu mẫu được gửi.

### Bước 1: Markup hoạt động khi không có JavaScript

```html
<form action="/gui-phan-hoi" method="post">
  <note-counter>
    <label for="noi-dung">Nội dung phản hồi (bắt buộc)</label>
    <p id="huong-dan-noi-dung">
      Nhập tối đa 200 đơn vị độ dài.
      Không gửi mật khẩu hoặc mã truy cập.
    </p>

    <textarea
      id="noi-dung"
      name="noi-dung"
      rows="5"
      cols="40"
      required
      maxlength="200"
      aria-describedby="huong-dan-noi-dung"></textarea>

    <output data-counter hidden></output>
  </note-counter>

  <button type="submit">Gửi phản hồi</button>
</form>
```

Ở đây:

- **`<textarea>` là điều khiển nhập và gửi dữ liệu thật**, không phải wrapper `note-counter`.
- `label for` trỏ đến `id` của textarea; `name` đặt tên dữ liệu gửi; `required` và `maxlength` là ràng buộc native.
- Đoạn hướng dẫn bằng chữ vẫn hiện khi script chưa chạy.
- `output data-counter hidden` bắt đầu ẩn để **không đưa một con số sai hoặc chưa tính toán** cho người dùng nếu JavaScript lỗi.
- Form có `action` và `method`; ứng dụng thật phải có endpoint `/gui-phan-hoi` và xác minh dữ liệu phía máy chủ. URL này chỉ là ví dụ.

### Bước 2: Lớp nâng cấp bằng JavaScript

```js
class NoteCounter extends HTMLElement {
  connectedCallback() {
    const area = this.querySelector("textarea");
    const output = this.querySelector("[data-counter]");

    // Nếu light DOM chưa đúng cấu trúc, không phá chức năng nhập gốc.
    if (!area || !output) return;

    this._area = area;
    this._output = output;

    this._onInput = () => {
      const max = this._area.maxLength;
      this._output.textContent =
        "Đã nhập " + this._area.value.length + " / " + max +
        " đơn vị độ dài.";
    };

    this._area.addEventListener("input", this._onInput);
    this._output.hidden = false;
    this._onInput();
  }

  disconnectedCallback() {
    if (this._area && this._onInput) {
      this._area.removeEventListener("input", this._onInput);
    }
    this._area = null;
    this._output = null;
    this._onInput = null;
  }
}

if (!customElements.get("note-counter")) {
  customElements.define("note-counter", NoteCounter);
}
```

Giải thích:

1. `connectedCallback()` tìm các phần tử con đã có trong HTML và thêm hành vi **không thay thế textarea**.
2. Khi thiếu textarea hoặc output, callback rời đi; form gốc vẫn có thể hoạt động thay vì văng lỗi rồi xóa nội dung.
3. Sự kiện `input` chạy khi giá trị thay đổi theo tương tác, cập nhật bộ đếm qua `textContent`.
4. Bộ đếm chỉ được hiện **sau khi có dữ liệu để tính toán**.
5. `disconnectedCallback()` tháo listener khi thành phần rời tài liệu, giảm nguy cơ listener trùng hoặc giữ tham chiếu không cần thiết.
6. `customElements.get()` giúp tránh cố đăng ký lại cùng tên trong một tình huống tải lặp đơn giản.

**Giới hạn của ví dụ:** mã này kỳ vọng light DOM đã có `textarea` và `output` khi kết nối. Bản HTML hoàn chỉnh ở phần sau đặt script module **sau nội dung** để dễ hiểu. Nếu thư viện phải hỗ trợ phần tử được tạo động từng bước (kết nối trước, rồi mới thêm textarea), cần thiết kế cơ chế khởi tạo lại hoặc theo dõi thay đổi phù hợp; đừng giả định ví dụ tối thiểu đã giải quyết mọi thời điểm nâng cấp.

### Đếm `length` có nghĩa gì?

`textarea.value.length` đếm **UTF-16 code units**. Một emoji như `😀` thường chiếm hai đơn vị mã, dù người dùng nhìn thấy một hình. Thuộc tính `maxlength` của textarea cũng liên quan đến độ dài theo đơn vị UTF-16. Vì vậy, ví dụ diễn đạt là **“đơn vị độ dài”**, không quả quyết đây là số “chữ” người dùng nhìn thấy.

Bộ đếm là **lớp hỗ trợ**. Máy chủ vẫn phải kiểm tra giá trị và giới hạn theo quy tắc nghiệp vụ; người dùng có thể gửi yêu cầu thủ công bỏ qua biểu mẫu HTML.

### Không làm trình đọc màn hình đọc mỗi lần gõ một ký tự

Ví dụ không gắn `aria-live="assertive"` lên output. Nếu bộ đếm thay đổi sau mỗi phím gõ và phát thông báo liên tục, người dùng công nghệ hỗ trợ có thể bị ngắt lời. Trước khi thêm live region, cân nhắc chỉ thông báo khi còn ít ký tự hoặc khi đạt ngưỡng, và kiểm thử thực tế.

## 9. Ví dụ trang HTML hoàn chỉnh

Tệp dưới đây có thể lưu thành `index.html` và mở trực tiếp để thử **nâng cấp custom element**. Nó không cần thư viện bên ngoài. Nếu muốn gửi form thật, máy chủ phải cung cấp endpoint `/gui-phan-hoi`; mở dưới dạng tệp cục bộ sẽ không tự tạo một backend.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Custom element nâng cấp biểu mẫu</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    note-counter {
      display: block;
      padding: 1rem;
      border: 1px solid #888;
      border-radius: 0.5rem;
    }

    label {
      display: block;
      font-weight: 700;
    }

    textarea {
      display: block;
      width: 100%;
      max-width: 100%;
      min-height: 8rem;
      margin-top: 0.75rem;
      font: inherit;
      resize: vertical;
    }

    output {
      display: block;
      margin-top: 0.5rem;
    }

    output[hidden] { display: none; }

    button {
      margin-top: 1rem;
      padding: 0.6rem 1rem;
      font: inherit;
    }

    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Gửi phản hồi bài học</h1>
    <p>
      Nội dung này có thể nhập và gửi bằng HTML gốc.
      Bộ đếm chỉ là phần bổ sung khi JavaScript hoạt động.
    </p>
  </header>

  <main>
    <form action="/gui-phan-hoi" method="post">
      <note-counter>
        <label for="noi-dung">
          Nội dung phản hồi (bắt buộc)
        </label>
        <p id="huong-dan-noi-dung">
          Tối đa 200 đơn vị độ dài.
          Không nhập mật khẩu hoặc mã truy cập.
        </p>
        <textarea
          id="noi-dung"
          name="noi-dung"
          rows="5"
          cols="40"
          required
          maxlength="200"
          aria-describedby="huong-dan-noi-dung"></textarea>
        <output data-counter hidden></output>
      </note-counter>

      <button type="submit">Gửi phản hồi</button>
    </form>

    <p>
      Nếu không thấy bộ đếm, ô nhập vẫn dùng được.
      Việc gửi thành công cần máy chủ xử lý yêu cầu.
    </p>
  </main>

  <script type="module">
    class NoteCounter extends HTMLElement {
      connectedCallback() {
        const area = this.querySelector("textarea");
        const output = this.querySelector("[data-counter]");
        if (!area || !output) return;

        this._area = area;
        this._output = output;
        this._onInput = () => {
          const max = this._area.maxLength;
          this._output.textContent =
            "Đã nhập " + this._area.value.length + " / " + max +
            " đơn vị độ dài.";
        };
        this._area.addEventListener("input", this._onInput);
        this._output.hidden = false;
        this._onInput();
      }

      disconnectedCallback() {
        if (this._area && this._onInput) {
          this._area.removeEventListener("input", this._onInput);
        }
        this._area = null;
        this._output = null;
        this._onInput = null;
      }
    }

    if (!customElements.get("note-counter")) {
      customElements.define("note-counter", NoteCounter);
    }
  </script>
</body>
</html>
```

### Kiểm tra hai trạng thái

**Trạng thái 1 — Không chạy JavaScript:** tắt JavaScript trong môi trường thử, tải lại trang. Ô textarea vẫn nhập được, nhãn và hướng dẫn còn nguyên, nút Gửi vẫn là nút submit. Output được ẩn để không hiện kết quả bộ đếm giả. Khi không có endpoint, việc gửi mạng có thể thất bại nhưng **khả năng nhập và cấu trúc biểu mẫu** vẫn tồn tại.

**Trạng thái 2 — JavaScript hoạt động:** thành phần được định nghĩa và nâng cấp. Sau khi tải trang, bộ đếm xuất hiện, cập nhật khi người dùng nhập/xóa văn bản. Nếu gỡ thành phần ra khỏi DOM, callback dọn listener; nếu gắn lại cùng cấu trúc, callback kết nối có thể thiết lập lại.

**Thử mạng chậm:** trong một ứng dụng dùng script module ngoài, việc tải script có thể đến sau nội dung HTML. Người dùng cần đọc nhãn và nhập liệu trước khi script hoàn tất. Không khóa textarea để “chờ” bộ đếm, vì đó không phải chức năng cốt lõi.

## 10. Light DOM và Shadow DOM: vì sao không phải lúc nào cũng cần đóng gói?

Trong ví dụ chính, `note-counter` dùng **light DOM**: các phần tử `label`, `textarea`, `output` là phần tử con bình thường, có thể được lựa chọn bằng `querySelector()` trên DOM của trang. Cách này tiện cho biểu mẫu sẵn có và giữ mối liên hệ `label for` / `id` trong cùng cây DOM.

**Shadow DOM** cho phép tạo cây con riêng của một phần tử chủ, hỗ trợ cách ly phần lớn quy tắc CSS và cấu trúc triển khai:

```js
class LessonBox extends HTMLElement {
  constructor() {
    super();
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML =
      "<style>:host { display: block; border: 1px solid #888; " +
      "padding: 1rem; }</style>" +
      "<article><slot></slot></article>";
  }
}

customElements.define("lesson-box", LessonBox);
```

Markup:

```html
<lesson-box>
  <h2>Giới thiệu cấu trúc HTML</h2>
  <p>Tìm hiểu các thành phần cơ bản của tài liệu.</p>
  <a href="/bai-hoc">Đọc bài học</a>
</lesson-box>
```

Trong ví dụ này, `<slot>` trong shadow tree là vị trí phân phối nội dung **light DOM** của `lesson-box`. Nếu script không chạy, tiêu đề, đoạn văn và liên kết vẫn có trong HTML gốc. Khi có script, Shadow DOM bổ sung vùng `article` và kiểu trình bày.

**Tại sao dùng `innerHTML` ở ví dụ?** Chuỗi ở trên là **markup tĩnh do nhà phát triển kiểm soát**. Đừng thay bằng ghép trực tiếp dữ liệu người dùng vào `innerHTML`; dữ liệu không tin cậy có thể bị diễn giải thành HTML nguy hiểm. Khi chỉ cần hiển thị văn bản, ưu tiên `textContent`.

### Một số giới hạn thực tế của Shadow DOM

| Điểm cần nhớ | Ý nghĩa |
| --- | --- |
| CSS trong Shadow DOM có phạm vi riêng | Giảm xung đột kiểu trình bày nhưng không làm thành phần hoàn toàn độc lập về mọi thứ. |
| `:host` | Chọn phần tử chủ từ stylesheet bên trong shadow root. |
| `<slot>` | Hiển thị nội dung light DOM do người dùng thành phần cung cấp. |
| `::slotted()` | Có thể style những phần tử được phân phối trực tiếp vào slot trong phạm vi hỗ trợ, không tự chọn mọi hậu duệ sâu. |
| `::part()` và `part` | Cho phép tác giả thành phần mở ra các điểm tùy biến CSS có chủ đích. |
| `label for` và `id` qua ranh giới shadow | **Không** được giả định có thể liên kết như trong cùng một cây; phải thiết kế nhãn/điều khiển truy cập được phù hợp. |
| `shadowRoot` với `mode: "open"` | Cho phép truy cập từ mã ngoài theo API thích hợp; `closed` hạn chế API nhưng **không phải hàng rào bảo mật**. |

Đối với bài học về **markup có thể nâng cấp**, dùng light DOM là lựa chọn phù hợp khi muốn các phần tử native (nhãn, liên kết, biểu mẫu) hiện hữu ngay. Shadow DOM có ích khi đóng gói thành phần phức tạp, nhưng cần xác minh khả năng truy cập, focus, kiểu trình bày và nội dung dự phòng.

## 11. `<template>` không tự đăng ký custom element

Một `<template>` chứa mảnh nội dung chưa được hiển thị như nội dung trang thông thường:

```html
<template id="mau-the">
  <article class="the-bai-hoc">
    <h2>Tiêu đề mẫu</h2>
    <p>Nội dung mẫu.</p>
  </article>
</template>
```

JavaScript có thể nhân bản nội dung của template:

```js
const template = document.querySelector("#mau-the");
const clone = template.content.cloneNode(true);
document.querySelector("#danh-sach").append(clone);
```

Nhưng `<template>` **không** thay cho `customElements.define()`, và một custom element không bắt buộc dùng template. Template thích hợp khi bạn cần nhân bản một cấu trúc DOM thống nhất; custom element thích hợp khi bạn cần **hành vi gắn với tên phần tử và vòng đời**.

Nếu toàn bộ nội dung chính chỉ nằm trong `template` chờ JavaScript nhân bản, người dùng không chạy script sẽ không thấy nội dung đó. Muốn progressive enhancement, hãy bảo đảm **nội dung cốt lõi có sẵn** ở vị trí được render, hoặc có đường truy cập thay thế.

## 12. Custom element và biểu mẫu: không tự biến wrapper thành trường gửi dữ liệu

Một autonomous custom element chưa tự là `input`, `textarea` hay `select`. Ví dụ:

```html
<feedback-rating name="diem" value="5"></feedback-rating>
```

Chỉ thêm `name` và `value` lên custom element **không bảo đảm** trình duyệt tự gửi `diem=5` trong form. Nếu muốn tham gia biểu mẫu theo cách chuyên biệt, có thể nghiên cứu **form-associated custom elements** qua `ElementInternals`, như `static formAssociated = true`, `attachInternals()`, `setFormValue()` và `setValidity()`. Đây là chủ đề nâng cao có các yêu cầu triển khai và hỗ trợ trình duyệt riêng.

Với nhu cầu đơn giản, giữ **điều khiển native** trong markup sẽ dễ dự đoán hơn:

```html
<form action="/danh-gia" method="post">
  <feedback-rating>
    <label for="diem">Đánh giá từ 1 đến 5</label>
    <select id="diem" name="diem" required>
      <option value="">-- Chọn điểm --</option>
      <option value="1">1</option>
      <option value="2">2</option>
      <option value="3">3</option>
      <option value="4">4</option>
      <option value="5">5</option>
    </select>
  </feedback-rating>
  <button type="submit">Gửi đánh giá</button>
</form>
```

Không có JavaScript, người dùng vẫn chọn điểm và gửi form. Custom element sau đó có thể bổ sung chỉ dẫn hoặc cách trình bày mà không làm mất giá trị được gửi.

**Đừng nâng cấp bằng cách ẩn `select` gốc rồi tạo năm `div` có `onclick`** nếu chưa triển khai đầy đủ focus, bàn phím, tên điều khiển, trạng thái lựa chọn và giá trị gửi. Những vấn đề mà `select` native đã giải quyết sẽ trở thành gánh nặng của tác giả.

## 13. Khả năng truy cập: giữ ngữ nghĩa ở đúng phần tử

Custom element cho phép đặt tên riêng, **không tự cung cấp vai trò ARIA, thao tác bàn phím hay nhãn** tương đương một điều khiển native.

### Dùng liên kết thực thay vì một “thẻ nhấp được”

Chưa phù hợp:

```html
<lesson-card onclick="moBaiHoc()">
  Mở bài học
</lesson-card>
```

Phần tử này không tự có ngữ nghĩa liên kết, không tự nhận focus theo Tab và không có hành vi mở liên kết đúng kiểu native. Nó còn phụ thuộc hoàn toàn vào JavaScript.

Tốt hơn:

```html
<lesson-card>
  <h2>Bài học về URL</h2>
  <p>Tìm hiểu cách biểu diễn đường dẫn.</p>
  <a href="/bai-hoc/url">Mở bài học</a>
</lesson-card>
```

Ngay cả khi custom element chưa nâng cấp, người dùng trình đọc màn hình có thể nhận biết tiêu đề và liên kết, người dùng bàn phím có thể Tab tới liên kết.

### Dùng nút thật cho hành động

Nếu thành phần có nút “Mở gợi ý”:

```html
<hint-panel>
  <button type="button">Mở gợi ý</button>
  <p>Hướng dẫn làm bài.</p>
</hint-panel>
```

Khi chỉ cần mở/thu gọn nội dung, đôi khi **`<details>` / `<summary>` đã đủ** để có hành vi khai báo mà không cần custom element. Khi thành phần cần điều khiển riêng, dùng nút native và triển khai trạng thái (ví dụ `aria-expanded`) nhất quán với vùng được ẩn/hiện, thay vì tự tạo một widget dựa hoàn toàn vào click trên custom tag.

### Những gì cần kiểm thử

- **Trước nâng cấp:** tiêu đề, liên kết, trường nhập và hướng dẫn có tồn tại không?
- **Sau nâng cấp:** thứ tự đọc, thứ tự Tab và focus còn phù hợp không?
- **Tên truy cập được:** `button`, `input`, `textarea` vẫn có nhãn rõ ràng chứ?
- **Thông tin trạng thái:** thay đổi bằng JavaScript có cần thông báo cho công nghệ hỗ trợ không?
- **Shadow DOM:** nhãn, focus, slot và các ranh giới truy cập có được kiểm thử trên trình duyệt mục tiêu?
- **Không JS:** hành động cốt lõi vẫn có đường đi HTML thật không?

ARIA **không tự thêm hành vi click hoặc bàn phím**. Đừng thêm `role="button"` vào custom element rồi bỏ qua sự kiện phím Space/Enter, trạng thái disabled hoặc focus. Dùng `<button>` gốc ở bên trong thường ít lỗi và dễ bảo trì hơn.

## 14. An toàn, hiệu năng và lỗi thường gặp khi nâng cấp

### Không chèn dữ liệu chưa tin cậy vào `innerHTML`

Ví dụ không an toàn nếu `tenNguoiDung` đến từ nguồn không đáng tin:

```js
// Không dùng khi tên chứa dữ liệu người dùng chưa được xử lý phù hợp.
element.innerHTML = "<h2>" + tenNguoiDung + "</h2>";
```

Nếu chỉ cần chữ:

```js
const heading = document.createElement("h2");
heading.textContent = tenNguoiDung;
element.append(heading);
```

Khi render nội dung ở server cũng phải mã hóa theo ngữ cảnh HTML. Custom element **không tự là lớp bảo vệ XSS**, và Shadow DOM không khiến chuỗi HTML nguy hiểm trở nên an toàn.

### Tránh khởi tạo lặp gây thêm listener

Một phần tử có thể được gỡ và gắn lại vào DOM. Nếu mỗi `connectedCallback()` đều thêm listener nhưng không dọn ở `disconnectedCallback()`, cùng một thao tác có thể chạy nhiều lần hoặc giữ tham chiếu không cần thiết.

Trong bài chính, mã tháo listener khi ngắt kết nối. Với thành phần phức tạp, cần có chiến lược rõ ràng cho các đối tượng như `ResizeObserver`, `MutationObserver`, bộ hẹn giờ hoặc kết nối mạng.

### Tránh giả định định nghĩa đã sẵn ngay lập tức

Một `<lesson-card>` được tạo từ HTML không cần lớp JS có sẵn để **tồn tại trong DOM**. Nếu mã ngoài cần gọi phương thức chuyên biệt như `card.refresh()`, hãy bảo đảm tên đã được đăng ký hoặc điều kiện sẵn sàng đã đúng, ví dụ qua `customElements.whenDefined()`.

Nhưng đừng biến `whenDefined()` thành điều kiện để cho phép đọc tiêu đề, dùng liên kết hoặc gửi form native.

### Tránh che nội dung khi nâng cấp thất bại

Không nên làm:

```css
lesson-card:not(:defined) {
  display: none;
}
```

trừ khi có chiến lược dự phòng hữu ích và đã được kiểm thử. Nếu tệp JavaScript trả lỗi 404 hoặc có lỗi cú pháp, phần tử có thể **không bao giờ được định nghĩa**, và CSS sẽ che nội dung vô thời hạn.

Đối với nội dung không cần tính năng đặc biệt, một vùng HTML gốc có thể tốt hơn việc xây dựng custom element quá phức tạp. Công nghệ tái sử dụng là phương tiện, **không phải mục đích tự thân**.

## 15. Kiểm thử DOM, nâng cấp và tải chậm

Trong DevTools, với trang ví dụ `note-counter`, thử các lệnh:

```js
const card = document.querySelector("note-counter");
const area = card.querySelector("textarea");

console.log("Có phần tử:", !!card);
console.log("Định nghĩa:", customElements.get("note-counter"));
console.log("Đã được định nghĩa theo selector:", card.matches(":defined"));
console.log("Giá trị ô nhập:", area.value);
console.log("Tên trường gửi:", area.name);
```

**Quan sát:** khi script chưa chạy, `customElements.get("note-counter")` có thể là `undefined`; nội dung `textarea` vẫn tồn tại. Sau khi mã được đăng ký, giá trị này là lớp định nghĩa.

Bạn cũng có thể kiểm tra dữ liệu gửi:

```js
const form = document.querySelector("form");
const data = new FormData(form);
console.log(data.get("noi-dung"));
```

Giá trị nằm ở `textarea name="noi-dung"`, **không** phải ở wrapper custom element. Mục dữ liệu có thể chứa chuỗi rỗng nếu chưa nhập và chỉ đang dùng `FormData` để quan sát; việc người dùng bấm gửi vẫn có thể bị `required` chặn.

### Checklist thử nghiệm

| Tình huống | Điều cần xác minh |
| --- | --- |
| Chặn script hoặc tạo lỗi cú pháp trong bản thử | Tiêu đề, hướng dẫn, liên kết và form native có còn hoạt động không? |
| Thực thi script sau khi HTML đã hiện | Phần tử cũ có được nâng cấp, bộ đếm hiện và cập nhật không? |
| Script chạy trước khi tạo đủ phần tử con | Thành phần có tránh lỗi hoặc xử lý trường hợp con chưa sẵn sàng không? |
| Gỡ và gắn lại custom element | Listener có hoạt động đúng một lần và được dọn hợp lý không? |
| Thay thuộc tính được quan sát | `attributeChangedCallback` có phản ánh trạng thái, không gây vòng cập nhật? |
| Dùng emoji và dấu tiếng Việt | Bộ đếm có được diễn đạt đúng theo UTF-16, không gọi nhầm “số chữ”? |
| Tắt CSS | Tên trường, hướng dẫn, nút, liên kết và nội dung gốc có ý nghĩa không? |
| Tắt JavaScript | Nội dung thiết yếu có vẫn đọc được? |
| Dùng bàn phím | Focus và thao tác của các điều khiển native còn sử dụng được? |
| Xem cây DOM | Có phân biệt phần tử custom, light DOM và shadow root không? |
| Form gửi lên máy chủ | Backend kiểm tra dữ liệu, không tin duy nhất validation client? |

### Tại sao HTML tự chứa lại quan trọng khi tài nguyên lỗi?

Trình duyệt có thể phân tích HTML và tạo DOM trước khi có đủ CSS, JavaScript, ảnh hay API. Nếu tác giả cho toàn bộ nội dung vào script, một sự cố tải tài nguyên có thể làm trang thành khung trống. Ngược lại, nếu phần quan trọng đã có trong light DOM dưới dạng heading, paragraph, link, label, textarea..., custom element có thể **nâng cấp sau** mà người dùng không bị mất toàn bộ nội dung cốt lõi.

Đây là ứng dụng trực tiếp của mục tiêu xây dựng **WEB_HTML đúng ngữ nghĩa, dễ tiếp cận và chịu lỗi tốt**.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| Tên custom element không cần dấu gạch nối | `define("widget", ...)` không hợp lệ. | Dùng tên như `learning-widget`. |
| Tên có chữ hoa ASCII như `My-Card` được chấp nhận | Vi phạm quy tắc tên đăng ký. | Dùng `my-card`; lớp JS vẫn có thể là `MyCard`. |
| Có dấu `-` thì tên nào cũng hợp lệ | Một số tên được dành riêng. | Tránh tên như `annotation-xml`, `font-face`. |
| `customElements.define()` chỉ làm đẹp CSS | Nó liên kết tên thẻ với lớp hành vi và vòng đời. | Dùng khi cần thành phần tái sử dụng có hành vi. |
| Một custom tag tự có ngữ nghĩa `button` | Autonomous custom element không mặc định thành nút. | Đặt `<button>` native bên trong khi cần nút. |
| `connectedCallback()` luôn chạy đúng một lần | Nó có thể chạy lại khi phần tử được kết nối lại. | Tránh listener trùng, dọn ở `disconnectedCallback()`. |
| Constructor luôn đọc được con trong light DOM | Có thể được gọi trước khi parser xây đủ con. | Không phụ thuộc cấu trúc con trong constructor. |
| Đặt HTML quan trọng trong script là progressive enhancement | Khi script lỗi, trang có thể rỗng. | Đặt nội dung thiết yếu trong HTML gốc hoặc có fallback thật. |
| `customElements.whenDefined()` bảo đảm API dữ liệu đã tải | Nó chỉ chờ **định nghĩa tên**. | Kiểm tra các trạng thái tải nội dung khác riêng. |
| Custom element luôn phải có Shadow DOM | Không cần; light DOM có thể phù hợp hơn. | Chọn theo mức đóng gói cần thiết. |
| Có Shadow DOM là mọi CSS và bảo mật đã được cách ly | Shadow DOM không phải sandbox bảo mật. | Xác minh style, dữ liệu và quyền đúng ngữ cảnh. |
| `<template>` tự tạo widget | Template chỉ lưu mẫu DOM. | Clone nội dung và/hoặc đăng ký custom element riêng. |
| Gắn `name` lên autonomous element thì form sẽ gửi | Custom element không tự là điều khiển gửi dữ liệu. | Dùng input/select/textarea gốc hoặc triển khai form-associated CE. |
| Ẩn `:not(:defined)` không gây hại | Khi JS lỗi, người dùng không thấy nội dung. | Giữ fallback hiển thị. |
| Dùng `innerHTML` với dữ liệu người dùng là an toàn nhờ custom element | Có thể gây chèn mã HTML không tin cậy. | Dùng `textContent` hoặc mã hóa/sanitization thích hợp. |

## 17. Bài tập thực hành

### Bài 1: Đánh giá tên phần tử

Cho các tên `lesson-card`, `Lesson-Card`, `lessoncard`, `x-status`, `3d-viewer`, `annotation-xml` và `progress-summary`. Hãy phân loại tên có thể đăng ký custom element theo quy tắc HTML. Với những tên sai, giải thích nguyên nhân.

### Bài 2: Đăng ký một custom element đơn giản

Cho markup:

```html
<help-note>
  <p>Đọc hướng dẫn trước khi gửi form.</p>
</help-note>
```

Hãy viết lớp `HelpNote extends HTMLElement`, đăng ký tên `help-note` và thêm thuộc tính `data-ready="yes"` trong `connectedCallback()`. Giải thích nội dung gì còn lại khi JavaScript không chạy.

### Bài 3: Markup nào chịu lỗi tốt hơn?

Phương án A:

```html
<course-card course-id="intro-html"></course-card>
```

Phương án B:

```html
<course-card>
  <article>
    <h2>HTML căn bản</h2>
    <p>Cấu trúc tài liệu, siêu dữ liệu, liên kết và biểu mẫu.</p>
    <a href="/hoc/html">Đọc bài</a>
  </article>
</course-card>
```

Chọn phương án tốt hơn cho trường hợp JavaScript tải chậm hoặc lỗi. Nêu những điều ứng dụng vẫn phải xem xét nếu cần dữ liệu động từ server.

### Bài 4: Vòng đời và listener

Một thành phần được gắn vào DOM, gỡ ra rồi gắn lại. `connectedCallback()` mỗi lần đều gọi `button.addEventListener("click", handler)`, còn `disconnectedCallback()` để trống.

Hãy nêu nguy cơ và đề xuất cách xử lý. Có phải mọi custom element đều bắt buộc khai báo `constructor()` không?

### Bài 5: Form và custom element

Cho:

```html
<form action="/danh-gia" method="post">
  <review-box name="diem" value="4"></review-box>
  <button type="submit">Gửi</button>
</form>
```

Liệu chỉ dựa vào hai thuộc tính `name` và `value` trên `review-box` có bảo đảm form gửi `diem=4` không? Viết một phiên bản **không phụ thuộc JavaScript** dùng `<label>` và `<select>` native bên trong wrapper để lựa chọn điểm từ 1 đến 5.

### Bài 6: `attributeChangedCallback`

Một phần tử `reading-status` có `state="draft"` và chứa đoạn văn “Bản nháp”. Hãy nêu các bước cần để đổi thành “Đã xuất bản” sau khi gọi `setAttribute("state", "published")`. Tại sao phải khai báo `observedAttributes` và tại sao không nên coi `state` trong HTML là bằng chứng đã xuất bản thật?

### Bài 7: Phân biệt Shadow DOM với light DOM

Hãy giải thích:

1. Một custom element có bắt buộc gọi `attachShadow()` không?
2. `<slot>` giúp đưa nội dung nào vào shadow tree?
3. Vì sao không nên mặc định `label for` trong một cây DOM sẽ nhận diện input ở cây khác?
4. `closed` shadow root có phải biện pháp bảo mật dữ liệu không?

### Bài 8: Kiểm thử lỗi tài nguyên

Bạn đang triển khai `<note-counter>`. Lập kế hoạch thử khi tệp script tải lỗi 404, CSS không tải, script chạy sau DOM, phần tử bị gỡ/gắn lại và người dùng nhập emoji. Hãy chỉ ra **những hành vi phải còn dùng được** dù nâng cấp không thành công.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Hợp lệ: `lesson-card`, `x-status`, `progress-summary`. Không hợp lệ: `Lesson-Card` có chữ hoa ASCII; `lessoncard` thiếu dấu gạch nối; `3d-viewer` bắt đầu bằng số; `annotation-xml` được dành riêng.

**Bài 2:** Ví dụ:

```js
class HelpNote extends HTMLElement {
  connectedCallback() {
    this.setAttribute("data-ready", "yes");
  }
}

customElements.define("help-note", HelpNote);
```

Khi không chạy JS, đoạn `<p>Đọc hướng dẫn trước khi gửi form.</p>` vẫn thuộc DOM và hiển thị.

**Bài 3:** B tốt hơn cho progressive enhancement vì nội dung thiết yếu có sẵn bằng HTML gốc. Nếu có dữ liệu động, ứng dụng cần render nội dung/fallback đáng tin từ server hoặc có trạng thái tải/lỗi hữu ích, không chỉ để phần tử trống vô hạn.

**Bài 4:** Listener có thể bị đăng ký trùng hoặc giữ tham chiếu lâu hơn cần thiết khi thành phần kết nối lại. Giải pháp: quản lý tham chiếu handler, tháo listener ở `disconnectedCallback()`, hoặc bảo đảm cách khởi tạo idempotent. Không bắt buộc phải viết `constructor()` nếu không có phần khởi tạo cần thiết.

**Bài 5:** Không bảo đảm `diem=4` được gửi chỉ từ wrapper. Một phương án:

```html
<form action="/danh-gia" method="post">
  <review-box>
    <label for="diem">Đánh giá</label>
    <select id="diem" name="diem" required>
      <option value="">-- Chọn --</option>
      <option value="1">1</option>
      <option value="2">2</option>
      <option value="3">3</option>
      <option value="4">4</option>
      <option value="5">5</option>
    </select>
  </review-box>
  <button type="submit">Gửi</button>
</form>
```

**Bài 6:** Đăng ký lớp với `static get observedAttributes() { return ["state"]; }`, cập nhật chữ bằng `attributeChangedCallback()` hoặc gọi `render()` thích hợp, không dùng nội dung chưa tin cậy qua `innerHTML`. Thuộc tính HTML có thể bị sửa ở client; trạng thái thực phải do nguồn tin cậy quyết định.

**Bài 7:** (1) Không. (2) `slot` cho phép phân phối nội dung light DOM của host vào vị trí trong shadow tree. (3) ID/label phải được thiết kế theo phạm vi cây; không tự băng qua shadow boundary. (4) Không; `closed` không phải cơ chế bảo vệ dữ liệu bí mật.

**Bài 8:** Khi JS 404, textarea có nhãn, hướng dẫn, `required`, `maxlength` và nút Gửi vẫn dùng được; bộ đếm có thể vắng mặt. Khi CSS lỗi, cấu trúc HTML vẫn có nghĩa. Khi script đến sau, custom element nâng cấp và bộ đếm chạy. Khi gỡ/gắn lại, không nhân đôi listener. Với emoji, bộ đếm theo UTF-16 phải được mô tả đúng, không nhầm với số ký tự hiển thị. Máy chủ vẫn phải xác minh dữ liệu gửi.

</details>

## Tài liệu tham khảo

- [WHATWG HTML — Custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html): tên hợp lệ, đăng ký, nâng cấp và các phản ứng vòng đời.
- [MDN — Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements): cách định nghĩa autonomous/customized built-in element và callback vòng đời.
- [MDN — CustomElementRegistry](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry): `define()`, `get()` và `whenDefined()`.
- [MDN — Using shadow DOM](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_shadow_DOM): đóng gói cây DOM và phạm vi CSS.
- [MDN — Using templates and slots](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_templates_and_slots): template và slot trong web components.
- [MDN — ElementInternals](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals): API nâng cao cho một số chức năng của custom element, gồm tích hợp biểu mẫu.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn và điều khiển biểu mẫu dễ tiếp cận.

## Ghi nhớ

- Custom element cho phép **định nghĩa tên thẻ và hành vi riêng**; nó không tự có ngữ nghĩa `button`, `a` hay `input`.
- Tên đăng ký cần **bắt đầu bằng chữ thường ASCII, có dấu gạch nối, không chứa chữ hoa ASCII và không nằm trong danh sách dành riêng**.
- `customElements.define()` đăng ký lớp; trình duyệt có thể **nâng cấp phần tử đã xuất hiện trong DOM** sau khi định nghĩa được tải.
- `connectedCallback()` và `disconnectedCallback()` hỗ trợ thiết lập/dọn hành vi; `observedAttributes` và `attributeChangedCallback()` hỗ trợ đồng bộ thuộc tính.
- **Markup có thể nâng cấp** đặt nội dung và chức năng cốt lõi trong HTML gốc. CSS/JavaScript chỉ bổ sung, không làm trang rỗng khi lỗi tài nguyên.
- Light DOM và Shadow DOM phục vụ mục tiêu khác nhau; không bắt buộc dùng Shadow DOM, còn template không tự đăng ký phần tử.
- Với biểu mẫu, **giữ `input`/`textarea`/`select` native** khi phù hợp; một wrapper custom element có `name` không tự tham gia gửi dữ liệu.
- Giữ nhãn, focus, thao tác bàn phím và kiểm tra máy chủ. Không đưa dữ liệu người dùng chưa được xử lý an toàn vào `innerHTML`.

Trong **WEB_HTML**, một custom element tốt không chỉ giúp tái sử dụng mã: nó cho phép **nâng cấp hành vi mà không đánh đổi nội dung HTML đúng ngữ nghĩa và dễ tiếp cận**. Khi phần tử chưa được định nghĩa, tài liệu vẫn cần đủ thông tin để đọc và các điều khiển quan trọng vẫn phải dùng được; khi script sẵn sàng, trình duyệt bổ sung hành vi theo cách có thể kiểm tra và bảo trì.
