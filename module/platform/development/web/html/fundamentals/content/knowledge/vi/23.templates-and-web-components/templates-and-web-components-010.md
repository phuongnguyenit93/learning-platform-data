# Custom element tham gia biểu mẫu qua ElementInternals và phương án dùng điều khiển gốc

Một thành phần giao diện tái sử dụng có thể được viết dưới dạng **custom element**: ví dụ `<rating-field>`, `<date-range>` hoặc `<quantity-field>`. Nhưng việc phần tử mới **hiện trên màn hình** không đồng nghĩa giá trị bên trong được gửi khi người dùng nhấn nút Submit.

Giả sử form có trường “Số chỗ đăng ký”:

~~~html
<form action="/tim-cho" method="get">
  <quantity-field name="seats"></quantity-field>
  <button type="submit">Tìm chỗ</button>
</form>
~~~

Nếu `<quantity-field>` chỉ là thẻ tùy chỉnh chưa được triển khai đầy đủ, trình duyệt **không tự suy ra** dữ liệu nào cần gửi, có bắt buộc nhập không, cách reset, hay điều gì xảy ra khi `<fieldset disabled>`. Nếu nó tạo một `<input>` trong **Shadow DOM**, input ấy cũng **không tự trở thành điều khiển của form ở light DOM bên ngoài**.

Để xây một **form-associated custom element (FACE)**, JavaScript cần khai báo `static formAssociated = true`, gọi `attachInternals()` và dùng `ElementInternals` để kết nối giá trị, tính hợp lệ và vòng đời form. Tuy nhiên, nếu nhu cầu đã được `<input>`, `<select>` hoặc `<textarea>` giải quyết, **dùng điều khiển HTML gốc thường tốt hơn**: nó hoạt động sẵn, có ngữ nghĩa, hỗ trợ bàn phím và không phụ thuộc script để gửi dữ liệu.

Bài thuộc chương **Template và cấu trúc tái sử dụng** trong module **WEB_HTML**. Trọng tâm là tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận; hiểu DOM, Shadow DOM, dữ liệu biểu mẫu và tương tác với trình duyệt; đồng thời thiết kế để trang vẫn dùng được khi tài nguyên tải chậm hoặc JavaScript/CSS lỗi.

Sau bài này, bạn có thể:

1. Giải thích khác nhau giữa **custom element**, `<template>`, Shadow DOM và điều khiển được form ghi nhận.
2. Biết khi nào dùng **input/select/textarea native**, khi nào chỉ cần custom element bọc light DOM và khi nào FACE thực sự cần thiết.
3. Sử dụng `static formAssociated`, `attachInternals()`, `setFormValue()` và `setValidity()` đúng chức năng.
4. Triển khai các callback `formAssociatedCallback`, `formDisabledCallback`, `formResetCallback`, `formStateRestoreCallback` khi cần.
5. Hiểu `name`, `form`, `required`, `disabled`, `label`, `fieldset`, trạng thái mặc định và việc gửi nhiều giá trị.
6. Thiết kế focus, nhãn dễ tiếp cận, trạng thái lỗi, phản hồi từ máy chủ và phương án dự phòng khi không hỗ trợ API.
7. Kiểm tra dữ liệu thật qua `FormData`, `checkValidity()`, reset và khi tắt JavaScript.

## 1. Khởi đầu từ một form HTML gốc

Trước khi tạo custom element, hãy xem form có thể làm được gì mà **không cần mã JavaScript**:

~~~html
<form action="/tim-cho" method="get">
  <label for="seats-native">Số chỗ cần tìm (1–10)</label>
  <input id="seats-native"
         name="seats"
         type="number"
         min="1"
         max="10"
         step="1"
         value="2"
         required>

  <button type="submit">Tìm chỗ</button>
</form>
~~~

Một trình duyệt hỗ trợ HTML form có thể:

- Liên kết nhãn `label for="seats-native"` với đúng input có `id` tương ứng.
- Nhận số nguyên trong phạm vi được khai báo, kiểm tra `required`/`min`/`max`/`step`.
- Gửi giá trị theo **`name="seats"`**, ví dụ đường dẫn truy vấn chứa `seats=2`.
- Không gửi điều khiển bị vô hiệu hóa qua `disabled`.
- Dùng lại giá trị mặc định `value="2"` khi reset.
- Cho người dùng thao tác bằng bàn phím hoặc công nghệ hỗ trợ theo cơ chế gốc.

Ở đây, `id` là định danh trong DOM để liên kết nhãn và thao tác script; `name` là **khóa trong dữ liệu biểu mẫu gửi đi**. Một phần tử có `id` nhưng không có `name` thường **không cung cấp cặp tên–giá trị** khi gửi form.

### Chưa cần custom element chỉ để đổi hình thức

Nếu ứng dụng muốn ô nhập có viền, nhãn đẹp, lời gợi ý hoặc bố cục theo lưới, có thể dùng **HTML + CSS**:

~~~html
<div class="field">
  <label for="seats-styled">Số chỗ cần tìm (1–10)</label>
  <input id="seats-styled"
         name="seats"
         type="number"
         min="1"
         max="10"
         step="1"
         required>
  <p>Hãy nhập một số nguyên từ 1 đến 10.</p>
</div>
~~~

CSS trang trí không ảnh hưởng khả năng input gửi dữ liệu. Khi stylesheet tải thất bại, **cơ chế nhập và gửi vẫn còn**. Đây là chuẩn mực cần dùng để so sánh mọi giải pháp custom.

## 2. `<template>`, custom element và Shadow DOM: không giống nhau

Ba khái niệm thường xuất hiện cùng nhau nhưng giải quyết những việc khác nhau:

| Công nghệ | Mục đích chính | Có tự đưa giá trị vào form ngoài không? |
| --- | --- | --- |
| `<template>` | Giữ một mảnh DOM mẫu chưa được render/kích hoạt để clone khi cần. | **Không.** Điều khiển nằm trong template chưa được khởi tạo vào trang không được gửi. |
| Custom element | Định nghĩa hành vi cho tên thẻ HTML chứa dấu nối, ví dụ `<quantity-field>`. | **Không mặc định.** Phải dùng điều khiển native trong light DOM hoặc tích hợp FACE. |
| Shadow DOM | Đóng gói cấu trúc DOM và phạm vi CSS cho thành phần. | **Không tự nối form bên ngoài.** Input trong shadow tree không tự tham gia form ở light DOM. |
| FACE + ElementInternals | Làm custom element thành điều khiển form được trình duyệt nhận diện. | **Có**, nếu được khai báo và dùng `setFormValue()` đúng. |

### `<template>` là nội dung chưa hoạt động

~~~html
<form action="/tim-cho" method="get">
  <template id="quantity-template">
    <label for="template-quantity">Số chỗ</label>
    <input id="template-quantity" name="seats" type="number">
  </template>
  <button type="submit">Tìm chỗ</button>
</form>
~~~

Input đang nằm trong `template.content`, không phải điều khiển hiện diện trong cây form hoạt động. **Nó chưa được gửi** chỉ vì template nằm trong form.

Nếu script sao chép nội dung template vào đúng vị trí **light DOM**:

~~~javascript
const template = document.querySelector("#quantity-template");
const form = document.querySelector('form[action="/tim-cho"]');

if (template && form) {
  form.insertBefore(
    template.content.cloneNode(true),
    form.querySelector('button[type="submit"]')
  );
}
~~~

Sau khi clone, input trong light DOM có thể tham gia form như input native. Nhưng **nếu script không chạy**, input không xuất hiện. Do đó nếu đây là trường bắt buộc cho tác vụ, hãy **viết input thẳng trong HTML nguồn** thay vì chỉ sinh nó từ template.

### Cẩn trọng với Shadow DOM

~~~javascript
class ShadowQuantity extends HTMLElement {
  constructor() {
    super();
    const root = this.attachShadow({ mode: "open" });
    const input = document.createElement("input");
    input.type = "number";
    input.name = "seats";
    root.append(input);
  }
}

customElements.define("shadow-quantity", ShadowQuantity);
~~~

Kể cả khi `<shadow-quantity>` được đặt bên trong form ngoài:

~~~html
<form action="/tim-cho" method="get">
  <shadow-quantity></shadow-quantity>
  <button type="submit">Tìm chỗ</button>
</form>
~~~

Input nằm trong **shadow tree riêng**, nên không được tự động thu thập như input thuộc form bên ngoài. Thêm `name="seats"` cho input shadow **chưa đủ**. Cũng không nên tin rằng thuộc tính `form="id-cua-form-ngoai"` trên input trong Shadow DOM sẽ vượt được ranh giới cây DOM.

Muốn **host** `<shadow-quantity>` tham gia form ngoài, cần dùng FACE/ElementInternals, hoặc giữ một input native **trong light DOM** như phương án dự phòng.

## 3. Khi nào thật sự cần form-associated custom element?

Custom element có thể mang giao diện và quy tắc mà các điều khiển gốc không thể mô tả đơn giản, chẳng hạn:

- Một bộ chọn đánh giá trực quan có thao tác bàn phím đầy đủ, xuất **một giá trị số**.
- Bộ chọn khoảng gồm **hai giá trị** (đầu và cuối) cần ghi nhận đồng bộ.
- Trường nhập giá trị theo định dạng riêng, nhưng gửi dạng chuẩn mà máy chủ yêu cầu.
- Bộ điều khiển sử dụng Shadow DOM và **không thể** giữ input form gốc trong light DOM.

Trong những trường hợp này, FACE giúp phần tử custom tham gia quy trình của biểu mẫu:

~~~text
<form>
  <custom-control name="rating">    ← điều khiển thuộc form
      Shadow DOM (giao diện)         ← tương tác bên trong
      ElementInternals              ← cầu nối với form ngoài
  </custom-control>
  <button type="submit">Gửi</button>
</form>
~~~

**Không phải mọi custom element đều nên là FACE.** Một thẻ chuyên hiển thị cảnh báo, danh sách bài học hoặc khung thẻ (card) không cần tham gia gửi biểu mẫu chỉ vì nó là Web Component.

### Ba mức lựa chọn

| Nhu cầu | Giải pháp ưu tiên |
| --- | --- |
| Trường nhập số, email, mật khẩu, ngày, lựa chọn cơ bản | **Input/select/textarea native**. |
| Cần component tái sử dụng cho bố cục, gợi ý, style nhưng dữ liệu vẫn đơn giản | **Custom wrapper trong light DOM chứa điều khiển native**. |
| Điều khiển hoàn toàn riêng, host cần gửi giá trị/validation/lifecycle | **FACE với ElementInternals**, kèm fallback/kiểm thử. |

Sự tái sử dụng không nhất thiết đòi tạo một control mới. Tái sử dụng **cấu trúc bao quanh** input thường là lựa chọn bền vững hơn.

## 4. Đăng ký FACE: `static formAssociated` và `attachInternals()`

Một **autonomous custom element** dùng tên có dấu nối:

~~~html
<form action="/ket-qua" method="get">
  <label for="score">Điểm đánh giá</label>
  <score-field id="score" name="score"></score-field>
  <button type="submit">Gửi đánh giá</button>
</form>
~~~

JavaScript tối thiểu để bật liên kết form:

~~~javascript
class ScoreField extends HTMLElement {
  static formAssociated = true;

  #internals;

  constructor() {
    super();
    this.#internals = this.attachInternals();
  }

  connectedCallback() {
    this.#internals.setFormValue("3");
  }
}

customElements.define("score-field", ScoreField);
~~~

Đây là ví dụ **chỉ để chứng minh cầu nối**, không phải bộ chọn đánh giá hoàn chỉnh: nó gửi cố định `score=3`, chưa có giao diện nhập, nhãn của phần tử focusable, reset, disabled hay kiểm tra dữ liệu.

Hai thao tác không thể thay thế:

1. `static formAssociated = true` thông báo rằng lớp custom element muốn tham gia hệ thống form.
2. `this.attachInternals()` trả về đối tượng `ElementInternals` để phần tử dùng API dành cho form.

Nếu thiếu `static formAssociated`, gọi một phương thức dành riêng cho FACE như `setFormValue()` sẽ không có quyền sử dụng trên phần tử đó. Việc chỉ gọi `attachInternals()` **không tự biến mọi custom element thành điều khiển form**.

### Tại sao thường gọi `attachInternals()` trong constructor?

Constructor là lúc tạo các thành phần nội bộ cần dùng xuyên suốt vòng đời. Thường **gọi một lần** và lưu vào trường private, ví dụ `#internals`.

~~~javascript
class DemoControl extends HTMLElement {
  static formAssociated = true;
  #internals = this.attachInternals();
}
~~~

Không gọi `attachInternals()` lặp tùy tiện mỗi khi người dùng nhập hoặc mỗi lần `connectedCallback()` được chạy lại. Nếu một phần tử bị di chuyển sang vị trí khác trong DOM, connectedCallback có thể xuất hiện nhiều lần; thiết kế phải không tạo internals hoặc xử lý lặp không cần thiết.

## 5. `setFormValue()`: quyết định dữ liệu nào được gửi

Hàm quan trọng nhất:

~~~javascript
this.#internals.setFormValue("7");
~~~

Giả sử host:

~~~html
<score-field name="rating"></score-field>
~~~

Khi FACE thuộc một form, `setFormValue("7")` làm form có thể gửi một cặp **`rating=7`** theo tên `name` của host.

### Khác với chỉ đặt thuộc tính `value`

~~~html
<score-field name="rating" value="7"></score-field>
~~~

Thuộc tính `value` trên custom element **không tự có ý nghĩa form submission** như trên `input` native. Lớp JavaScript phải đọc giá trị, quản lý state và gọi `setFormValue()` tương ứng.

### Những kiểu giá trị được hỗ trợ

| Giá trị gửi vào `setFormValue` | Kết quả |
| --- | --- |
| Chuỗi, ví dụ `"7"` | Một giá trị dạng chuỗi liên kết với tên field của host. |
| `File` | Giá trị tệp được gửi qua cơ chế form phù hợp. |
| `FormData` | Có thể cung cấp **nhiều cặp tên–giá trị**, kể cả File, từ một custom control. |
| `null` | Phần tử không đóng góp giá trị vào dữ liệu submit ở trạng thái đó. |

**Phân biệt `null` với chuỗi rỗng:** `setFormValue(null)` có nghĩa **không có entry của custom control**, trong khi `setFormValue("")` thường cung cấp entry có giá trị rỗng, giống một số input native khi rỗng.

### Một giá trị gửi đi khác với trạng thái hiển thị

API cũng cho phép:

~~~javascript
this.#internals.setFormValue("2028-03-15", "15/03/2028");
~~~

Tham số thứ nhất `"2028-03-15"` là **giá trị gửi máy chủ**. Tham số thứ hai `"15/03/2028"` là **state** để trình duyệt có thể khôi phục cách nhập/hiển thị khi phù hợp. Đây là hai khái niệm khác nhau, không phải yêu cầu server sẽ nhận cả hai chuỗi.

Không tự quy định server phải nhận đúng dạng ngày ở ví dụ; ứng dụng phải thống nhất format và quy tắc kiểm tra với backend.

## 6. Ví dụ FACE hoàn chỉnh: `<quantity-field>` chứa input trong Shadow DOM

Ví dụ này cố ý dùng **số lượng** vì dễ nhìn thấy hành vi form gốc được chuyển qua FACE. **Trong sản phẩm thực tế, nếu chỉ cần nhập một con số, hãy ưu tiên `<input type="number">` như mục 1**; custom element ở đây dùng để học API và vòng đời.

### HTML có nhãn, tên trường và form thật

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thực hành form-associated custom element</title>
    <script src="/js/quantity-field.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Thực hành ElementInternals</h1>

      <form id="booking-form" action="/tim-cho" method="get">
        <label for="seats-face">Số chỗ cần tìm (1–10)</label>
        <quantity-field
          id="seats-face"
          name="seats"
          label="Số chỗ cần tìm (1–10)"
          min="1"
          max="10"
          step="1"
          value="2"
          required></quantity-field>

        <button type="submit">Tìm chỗ</button>
        <button type="reset">Đặt lại</button>
      </form>
    </main>
  </body>
</html>
~~~

`/js/quantity-field.js` là **đường dẫn minh họa**; muốn chạy thành trang thật, ứng dụng cần cung cấp script và endpoint `/tim-cho`. Script sau định nghĩa điều khiển FACE.

### JavaScript

~~~javascript
class QuantityField extends HTMLElement {
  static formAssociated = true;

  static get observedAttributes() {
    return ["min", "max", "step", "required", "label"];
  }

  #internals;
  #input;
  #initialValue = "";
  #initialized = false;

  constructor() {
    super();

    this.#internals = this.attachInternals();
    const root = this.attachShadow({
      mode: "open",
      delegatesFocus: true
    });

    this.#input = document.createElement("input");
    this.#input.type = "number";
    this.#input.setAttribute("part", "control");
    root.append(this.#input);

    this.#input.addEventListener("input", () => {
      this.#syncToForm();
    });
  }

  connectedCallback() {
    this.#applyConstraints();

    if (!this.#initialized) {
      this.#initialValue = this.getAttribute("value") ?? "";
      this.#input.value = this.#initialValue;
      this.#initialized = true;
    }

    this.#syncToForm();
  }

  attributeChangedCallback() {
    if (!this.isConnected) return;
    this.#applyConstraints();
    this.#syncToForm();
  }

  #applyConstraints() {
    for (const key of ["min", "max", "step"]) {
      if (this.hasAttribute(key)) {
        this.#input.setAttribute(key, this.getAttribute(key));
      } else {
        this.#input.removeAttribute(key);
      }
    }

    this.#input.required = this.hasAttribute("required");

    const accessibleName =
      this.getAttribute("label") || "Số lượng";
    this.#input.setAttribute("aria-label", accessibleName);

    // Tên ngữ nghĩa mặc định cho host; tác giả vẫn có thể
    // cung cấp ARIA tường minh trên chính host khi cần.
    this.#internals.ariaLabel = accessibleName;
  }

  #syncToForm() {
    // Input thuộc shadow tree; host FACE mới là form control
    // được trình duyệt thu thập dưới name="seats".
    this.#internals.setFormValue(this.#input.value);

    const validity = this.#input.validity;
    if (validity.valid) {
      this.#internals.setValidity({});
      return;
    }

    this.#internals.setValidity(
      {
        valueMissing: validity.valueMissing,
        badInput: validity.badInput,
        rangeUnderflow: validity.rangeUnderflow,
        rangeOverflow: validity.rangeOverflow,
        stepMismatch: validity.stepMismatch
      },
      this.#input.validationMessage || "Số lượng không hợp lệ.",
      this.#input
    );
  }

  get value() {
    return this.#input.value;
  }

  set value(next) {
    this.#input.value = String(next ?? "");
    this.#syncToForm();
  }

  formDisabledCallback(disabled) {
    this.#input.disabled = disabled;
    this.#syncToForm();
  }

  formResetCallback() {
    this.value = this.#initialValue;
  }

  formStateRestoreCallback(state, reason) {
    if (typeof state === "string") {
      this.value = state;
    }
  }
}

customElements.define("quantity-field", QuantityField);
~~~

### Từng bước của ví dụ

1. **`static formAssociated = true`** đăng ký lớp như một điều khiển tham gia form.
2. **`attachInternals()`** cấp cầu nối `#internals` với hệ thống form của browser.
3. **`attachShadow()`** tạo giao diện nội bộ; input nằm trong shadow tree để minh họa vấn đề form association.
4. **`delegatesFocus: true`** cho phép host chuyển focus vào phần tử focusable bên trong trong các trường hợp phù hợp; không tự giải quyết mọi vấn đề nhãn hoặc keyboard.
5. **`setFormValue(this.#input.value)`** đồng bộ dữ liệu form mỗi khi người dùng nhập hoặc mã gán thuộc tính `value` của host.
6. **`setValidity(...)`** chuyển các lỗi của input nội bộ sang trạng thái validity của host FACE.
7. **`formDisabledCallback()`** vô hiệu hóa input nội bộ khi host hoặc fieldset ngoài làm điều khiển bị disabled.
8. **`formResetCallback()`** đưa giá trị về `value="2"` ban đầu.
9. **`formStateRestoreCallback()`** cho phép phục hồi state khi trình duyệt gọi callback, nhưng callback này không bảo đảm được gọi trong mọi trình duyệt/tình huống.
10. **`attributeChangedCallback()`** cập nhật ràng buộc nếu thay đổi `min`, `max`, `step`, `required` hay `label` sau khi component được kết nối.

Đây là **mẫu học tập một giá trị**. Nó chưa triển khai đầy đủ các cạnh của API như thay đổi `value` attribute về sau, quy ước ARIA tùy ứng dụng, hỗ trợ nhập liệu đặc biệt theo locale hoặc tất cả nhánh lỗi trong một component sản phẩm. Hãy thử nghiệm các trường hợp đó nếu xây hệ thống thật.

### Vì sao không đặt `name="seats"` lên input trong Shadow DOM?

Host đã có `name="seats"` và chính `ElementInternals` cung cấp submission value. Nếu thêm `name` cho input shadow, nó vẫn **không tự trở thành điều khiển của form light DOM bên ngoài**. Quan trọng hơn, trong những kiến trúc có input native ở light DOM, đặt cùng `name` cho cả input và host FACE có thể tạo **hai entry trùng tên** khi submit.

**Một trường nghiệp vụ nên có một nguồn dữ liệu gửi form rõ ràng.**

## 7. Kiểm tra ví dụ FACE bằng `FormData` và reset

Khi script đã tải và custom element được định nghĩa, thử trong DevTools Console:

~~~javascript
const form = document.querySelector("#booking-form");
const field = document.querySelector("#seats-face");

if (form && field) {
  console.log("Giá trị hiện tại:", field.value);
  console.log("Dữ liệu submit:", [...new FormData(form).entries()]);
  console.log("Form hợp lệ:", form.checkValidity());
}
~~~

Với trạng thái đầu `value="2"` và `name="seats"`, trong browser hỗ trợ FACE, kết quả thường có entry:

~~~text
["seats", "2"]
~~~

### Thử các ca biên

| Thao tác | Điều mong đợi trong browser hỗ trợ |
| --- | --- |
| Nhập `3` | `new FormData(form).get("seats")` → `"3"`. |
| Xóa toàn bộ | Host vi phạm `required` nếu còn bắt buộc, `form.checkValidity()` → false. |
| Nhập `11` | Host mang lỗi `rangeOverflow` do vượt `max="10"`. |
| Nhập `1.5` | Không khớp `step="1"` với mốc `min="1"`; `stepMismatch`. |
| Bấm “Đặt lại” | Giá trị khôi phục về `2` nhờ `formResetCallback()`. |
| Vô hiệu hóa cả nhóm qua fieldset | Component nhận `formDisabledCallback(true)`; input bên trong disabled. |
| Bỏ disabled | Component nhận callback tương ứng và nội dung có thể tương tác lại. |

### `FormData` vẫn đọc được entry của một form không hợp lệ

`new FormData(form)` **thu thập các entry** theo quy tắc form; nó **không tự gọi kiểm tra ràng buộc và từ chối tạo FormData** chỉ vì một trường có lỗi. Vì vậy:

~~~javascript
const data = new FormData(form);
const valid = form.checkValidity();

console.log(data.get("seats"), valid);
~~~

Khi cần chặn submit không hợp lệ, dùng kiểm tra của form và **kiểm tra lại ở máy chủ**. Đừng xem một entry có mặt trong FormData là bằng chứng rằng giá trị hợp lệ.

### `ElementInternals` không phải thuộc tính công khai của host

Trong ví dụ, `#internals` là **trường private của lớp**, nên mã ngoài không thể đọc `field.#internals`. Đây là lựa chọn giúp component kiểm soát cách cập nhật trạng thái; trong bộ công cụ thật có thể cung cấp các thuộc tính/phương thức công khai phù hợp như `value`, `focus()`, `required` hoặc `reportValidity()` tùy yêu cầu.

Không nên dựa vào truy cập xuyên Shadow DOM của một thư viện khác để sửa trực tiếp input nội bộ; dễ làm giá trị hiển thị và `setFormValue()` bị lệch nhau.

## 8. `setValidity()`: custom control tham gia kiểm tra HTML

Một điều khiển form gốc như `<input required>` có thể ngăn submit khi trống. FACE cũng có thể tham gia **Constraint Validation API**, nhưng tác giả cần **cung cấp ràng buộc hợp lệ** thông qua `ElementInternals`.

~~~javascript
// Khi chưa có giá trị mà required:
internals.setValidity(
  { valueMissing: true },
  "Hãy nhập số lượng.",
  focusableControl
);

// Khi dữ liệu hợp lệ:
internals.setValidity({});
~~~

Ba tham số:

- **`flags`**: object đánh dấu những loại lỗi, ví dụ `valueMissing`, `rangeUnderflow`, `stepMismatch` hoặc `customError`.
- **`message`**: văn bản nói rõ lỗi; **bắt buộc không rỗng khi có flag lỗi true**.
- **`anchor`** tùy chọn: phần tử **phù hợp thuộc cùng shadow tree của host** có thể dùng để chỉ chỗ cần thông báo/focus khi kiểm tra tương tác. Mẫu trên dùng input nội bộ.

Nếu gọi `setValidity({ valueMissing: true })` mà bỏ thông điệp, trình duyệt có thể ném **`TypeError`** vì không được để message rỗng khi báo lỗi.

### Mục đích của `anchor`

Nếu host bao nhiều nút hoặc input bên trong shadow tree, việc trỏ lỗi đến một điều khiển focusable có thể giúp trình duyệt hiển thị thông báo gần đúng nơi người dùng cần sửa.

Tuy nhiên, thông báo native cho FACE **không giống nhau ở mọi browser**. Hãy kết hợp nhãn và lời lỗi có chữ trong HTML/DOM khi cần, thay vì chỉ trông chờ vào bong bóng lỗi hệ điều hành.

### Đọc trạng thái validity

~~~javascript
// Mã chạy bên trong lớp custom element:
console.log(this.#internals.validity.valueMissing);
console.log(this.#internals.validity.stepMismatch);
console.log(this.#internals.validationMessage);
console.log(this.#internals.willValidate);
console.log(this.#internals.checkValidity());
~~~

`willValidate` nói phần tử có phải đối tượng cần kiểm tra trong ngữ cảnh hiện tại không; khi bị disabled, việc validation có thể bị loại. `checkValidity()`/`reportValidity()` trên internals là API điều khiển bên trong class; `form.checkValidity()` đánh giá các điều khiển thuộc form, bao gồm FACE tương ứng.

CSS có thể dùng:

~~~css
quantity-field:invalid {
  outline: 2px solid currentColor;
}

quantity-field:disabled {
  opacity: 0.65;
}
~~~

Không chỉ dựa vào màu sắc hoặc outline. Cần **lời báo lỗi rõ** và hướng khắc phục. Các pseudo-class mới như `:user-invalid` có khác biệt triển khai giữa browser và FACE; kiểm thử trước khi dùng làm nguồn thông tin duy nhất.

### Đừng tự coi `required` trên custom element là đủ

~~~html
<!-- Chỉ có HTML này chưa đủ nếu class không tự kiểm tra -->
<score-field name="rating" required></score-field>
~~~

Thuộc tính `required` trên host không tự phát sinh tất cả logic kiểm tra như `input` native. Tác giả component phải đọc `hasAttribute("required")`, xác định thế nào là thiếu giá trị, rồi gọi `setValidity()` phù hợp.

**Tương tự với `min`, `max` hoặc `pattern`:** custom element không tự biết ý nghĩa của chúng; script cần chuyển thành quy tắc hợp lệ cụ thể hoặc ủy quyền kiểm tra vào một điều khiển native bên trong.

## 9. Vòng đời form: associated, disabled, reset và state restore

FACE có các callback bổ sung liên quan trực tiếp đến vòng đời của biểu mẫu:

| Callback | Khi nào trình duyệt có thể gọi | Việc component nên làm |
| --- | --- | --- |
| `formAssociatedCallback(form)` | Form owner được thiết lập/thay đổi; `form` có thể là `null` nếu tách khỏi form. | Đồng bộ state liên quan đến form owner nếu có. |
| `formDisabledCallback(disabled)` | Trạng thái disabled của host thay đổi, kể cả do `fieldset disabled`. | Tắt/mở tương tác và phần tử focusable nội bộ phù hợp. |
| `formResetCallback()` | Form owner thực hiện reset. | Đưa giá trị và giao diện về mặc định; cập nhật lại form value/validity. |
| `formStateRestoreCallback(state, reason)` | Browser muốn phục hồi state theo history hoặc autofill. | Khôi phục giao diện và gửi giá trị phù hợp; kiểm tra kiểu state. |

### `formAssociatedCallback(form)` và `internals.form`

~~~javascript
formAssociatedCallback(form) {
  // form là HTMLFormElement khi được liên kết,
  // hoặc null khi không còn form owner.
  console.log("Form owner:", form);
  console.log("Từ internals:", this.#internals.form);
}
~~~

Một FACE có thể thuộc form qua vị trí trong cây DOM hoặc các quy tắc liên kết bằng ID `form="..."` khi áp dụng. Không nên chỉ suy form owner bằng `closest("form")` vì không xử lý mọi trường hợp liên kết form bên ngoài.

### `formDisabledCallback()`: đừng tự khóa host vĩnh viễn

~~~html
<form>
  <fieldset disabled>
    <legend>Thông tin khóa học</legend>
    <quantity-field name="seats"></quantity-field>
  </fieldset>
</form>
~~~

Trong trường hợp phù hợp, callback được gọi với `true` khi fieldset làm FACE không tương tác và `false` khi fieldset được mở khóa.

~~~javascript
formDisabledCallback(disabled) {
  this.#input.disabled = disabled;
}
~~~

**Không đặt `this.setAttribute("disabled", "")` ngay bên trong callback khi chỉ muốn phản ánh fieldset.** Nếu fieldset được bật lại, host vẫn còn thuộc tính disabled do chính bạn thêm, khiến điều khiển có thể kẹt ở trạng thái không thể nhập. Đổi trạng thái **nội bộ** và để browser quản lý disabledness của FACE.

### `formResetCallback()`

Khi người dùng nhấn:

~~~html
<button type="reset">Đặt lại biểu mẫu</button>
~~~

Component cần trả giao diện về giá trị mặc định đúng và đồng bộ form value:

~~~javascript
formResetCallback() {
  this.value = this.#initialValue;
}
~~~

Không chỉ đặt nội dung nhìn thấy về số ban đầu mà quên `setFormValue()`; khi đó máy chủ có thể nhận **số cũ** mặc dù màn hình hiển thị số mới.

### `formStateRestoreCallback(state, reason)`

~~~javascript
formStateRestoreCallback(state, reason) {
  if (typeof state === "string") {
    this.value = state;
  }
  // reason thường là "restore" hoặc "autocomplete".
}
~~~

Browser có thể gọi callback để **khôi phục giá trị khi quay lại trang** hoặc điền dữ liệu bằng tính năng hỗ trợ. Nhưng không có bảo đảm tất cả trình duyệt sẽ gọi trong mọi hoàn cảnh; ứng dụng cần giữ logic khởi tạo mặc định và server render lại dữ liệu phù hợp khi cần.

## 10. Gửi nhiều giá trị: `FormData` trong `setFormValue()`

Giả sử một custom control `<date-range>` biểu diễn **ngày bắt đầu và ngày kết thúc**. Một field nghiệp vụ có thể cần **hai entry**:

~~~javascript
// Mã bên trong một FACE đã có this.#internals
const entries = new FormData();
entries.append("start_date", "2028-03-01");
entries.append("end_date", "2028-03-31");

this.#internals.setFormValue(entries);
~~~

Một FACE có thể đóng góp nhiều cặp tên–giá trị bằng `FormData`. Trong tình huống này, **tên entry được lấy từ các tên đã thêm vào FormData**, không tự được gắn prefix theo `name` của host.

Điều quan trọng:

- `FormData.append("start_date", ...)` tạo một entry.
- `FormData.append("end_date", ...)` tạo entry thứ hai.
- Nếu dùng cùng tên nhiều lần, form có thể gửi **nhiều entry trùng tên**.
- `setFormValue(formData)` không tự kiểm tra “ngày kết thúc phải sau ngày bắt đầu”; tác giả component cần thêm logic `setValidity()`, máy chủ kiểm tra lại.

Đây là đoạn mã giải thích **API**, không phải `<date-range>` đã hoàn thiện. Một bộ chọn ngày thực phải còn xử lý định dạng, accessibility, nhập liệu bàn phím, reset, disabled, state restore và fallback khi script không chạy.

### Giá trị `File`

FACE có thể gửi `File`, nhưng điều đó **không làm một bộ chọn file tự chế an toàn hoặc dễ tiếp cận hơn**. Khi người dùng cần chọn file, `<input type="file">` native thường là lựa chọn đúng vì browser quản lý quyền chọn tệp và dữ liệu gửi. Không cố lấy đường dẫn tệp riêng tư bằng JavaScript hoặc gán đường dẫn vào `input.value`.

### Phân biệt form value và state

~~~javascript
const payload = new FormData();
payload.append("start_date", "2028-03-01");
payload.append("end_date", "2028-03-31");

const restore = new FormData();
restore.append("display_start", "01/03/2028");
restore.append("display_end", "31/03/2028");

this.#internals.setFormValue(payload, restore);
~~~

Ví dụ mô tả nguyên tắc: **submission value** và **state khôi phục** có thể khác nhau. Khi `state` là FormData, callback restore cần biết cách đọc danh sách entry; không được ép mọi state thành một chuỗi. Server vẫn chỉ nhận dữ liệu submit theo quy tắc biểu mẫu.

## 11. Nhãn, focus và ARIA của FACE

Custom element tạo ra một thẻ mới nhưng **không mặc định mang ngữ nghĩa của input native**. Tác giả chịu trách nhiệm về:

1. **Tên dễ tiếp cận** và liên kết với nhãn.
2. **Vai trò** của điều khiển, khi custom widget tự xử lý tương tác.
3. **Trạng thái** như disabled, required, invalid, checked hoặc value khi áp dụng.
4. **Thao tác bàn phím**, dấu focus, thứ tự Tab và nơi focus đi khi có lỗi.
5. **Thông báo lỗi** có chữ và liên kết để người dùng biết sửa ở đâu.

### `label for` có thể liên kết với FACE

~~~html
<label for="custom-rating">Điểm đánh giá</label>
<score-field id="custom-rating" name="rating"></score-field>
~~~

Trong trình duyệt hỗ trợ FACE, host có thể nhận nhãn gắn qua `for`/`id`, và mã bên trong component có thể đọc:

~~~javascript
// Bên trong lớp FACE:
console.log(this.#internals.labels);
~~~

**Nhưng nhãn đúng trong DOM không tự bảo đảm trải nghiệm giống nhau ở mọi cặp browser/screen reader.** Theo tài liệu MDN, đã có khác biệt về cách Safari/VoiceOver công bố nhãn trên host. Hãy đặt accessible name thích hợp cho phần tử focusable thực trong Shadow DOM, hoặc dùng semantic default trên internals khi hợp lý, và kiểm thử với công nghệ hỗ trợ mục tiêu.

### Vai trò ARIA là ngữ nghĩa, không phải hành vi

~~~javascript
// Ví dụ bên trong một custom checkbox đã triển khai đầy đủ:
this.#internals.role = "checkbox";
this.#internals.ariaChecked = "false";
~~~

Điều này **không tự làm checkbox nhấn được bằng Space**, không đổi giá trị khi click, không cập nhật `setFormValue()` và không tự xử lý focus. Nếu tạo điều khiển checkbox riêng, tác giả phải thực hiện đúng mô hình tương tác tương ứng.

Trong ví dụ `<quantity-field>`, **input native bên trong Shadow DOM** đảm nhiệm bàn phím và cách nhập số. Giao diện ở host cần có tên phù hợp, và có thể cần thử với VoiceOver, NVDA hoặc TalkBack để xác nhận không bị **đọc trùng nhãn** hoặc thiếu nhãn.

### Đặt focus vào input nội bộ

~~~javascript
const root = this.attachShadow({
  mode: "open",
  delegatesFocus: true
});
~~~

`delegatesFocus` giúp host chuyển focus vào thành phần nội bộ trong các ngữ cảnh hỗ trợ; nếu có lỗi, `setValidity(flags, message, inputNoiBo)` cung cấp **anchor** để trình duyệt tham chiếu vị trí lỗi.

Tuy nhiên, đừng khẳng định `delegatesFocus` giải quyết toàn bộ khả năng tiếp cận. Ví dụ một nhóm năm nút hình ngôi sao vẫn phải có chiến lược keyboard rõ ràng; chỉ thêm `tabindex` hoặc `role="radiogroup"` không đủ.

### Thông báo lỗi phải là văn bản có ý nghĩa

~~~html
<label for="rating-required">Điểm đánh giá</label>
<score-field id="rating-required"
             name="rating"
             required
             aria-describedby="rating-hint"></score-field>
<p id="rating-hint">Hãy chọn mức từ 1 đến 5 trước khi gửi.</p>
~~~

Đoạn `p` làm hướng dẫn **luôn có trong HTML**, không chỉ được tạo bởi JS. Khi có lỗi máy chủ, server cần trả thông điệp phù hợp; `setValidity()` ở browser không phải cơ chế tin cậy để kiểm tra dữ liệu cuối cùng.

## 12. Phương án thứ nhất: dùng điều khiển gốc, không cần FACE

Đối với đa số biểu mẫu thực tế, cách đơn giản nhất cũng là cách bền vững nhất: **dùng một điều khiển gốc đáp ứng đúng yêu cầu**.

~~~html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Thông tin đăng ký</legend>

    <label for="email-native">Email liên hệ</label>
    <input id="email-native"
           name="email"
           type="email"
           autocomplete="email"
           required>

    <label for="level-native">Mức độ kinh nghiệm</label>
    <select id="level-native" name="level" required>
      <option value="">Chọn mức độ</option>
      <option value="beginner">Mới bắt đầu</option>
      <option value="intermediate">Đã có nền tảng</option>
      <option value="advanced">Nâng cao</option>
    </select>

    <label for="note-native">Ghi chú bổ sung</label>
    <textarea id="note-native" name="note"></textarea>
  </fieldset>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Ở đây trình duyệt tự lo:

- `type="email"` hỗ trợ kiểm tra cú pháp sơ bộ và bàn phím nhập thích hợp.
- `required` biểu thị trường không được bỏ trống khi kiểm tra form.
- `select` chỉ cho phép chọn các option sẵn có trong UI (máy chủ vẫn phải kiểm tra).
- `textarea` hỗ trợ văn bản nhiều dòng, chọn/sao chép, bàn phím và những hành vi gốc.
- `fieldset`/`legend` tạo nhóm có tên rõ.
- Không cần viết mã `setFormValue()`, `formResetCallback()` hoặc `setValidity()` cho các điều khiển này.

### Đừng dựng lại một select bằng div nếu không bắt buộc

~~~html
<!-- Không nên: chỉ giao diện, thiếu ngữ nghĩa và hành vi native -->
<div class="select-like" onclick="chooseLevel()">
  Chọn mức độ
</div>
~~~

Một danh sách tự chế thường phải tái tạo focus, phím mũi tên, Enter/Escape, thông báo lựa chọn, nhãn, trạng thái, disabled, reset và submission. Nếu `<select>` native đã đáp ứng, công sức đó dễ tạo thêm lỗi mà không cải thiện trải nghiệm.

### Tùy biến CSS không có nghĩa phải tùy biến DOM

~~~css
.field input,
.field select,
.field textarea {
  display: block;
  width: min(100%, 28rem);
  padding: 0.6rem;
  font: inherit;
}

.field :focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
~~~

CSS giúp thiết kế mà **không làm mất cơ chế form**. Khi CSS không tải, người dùng vẫn nhập và gửi dữ liệu như bình thường.

## 13. Phương án thứ hai: custom element chỉ bọc input gốc trong light DOM

Nếu muốn tái sử dụng một khối nhập liệu có nhãn và mô tả, có thể viết một custom element **đóng vai trò wrapper**, không đóng vai trò một điều khiển FACE.

### HTML nền tảng

~~~html
<form action="/tim-cho" method="get">
  <field-shell>
    <label for="seats-light">Số chỗ cần tìm (1–10)</label>
    <input id="seats-light"
           name="seats"
           type="number"
           min="1"
           max="10"
           step="1"
           required
           aria-describedby="seats-light-hint">
    <small id="seats-light-hint">Nhập số nguyên từ 1 đến 10.</small>
  </field-shell>

  <button type="submit">Tìm chỗ</button>
</form>
~~~

**Điểm quan trọng:** input nằm **trực tiếp trong light DOM** của `<field-shell>`. Nếu trình duyệt chưa biết custom element này hoặc JavaScript không tải, HTML vẫn có `<label>`, `<input name="seats">` và nút submit.

Script chỉ nâng cao cách trình bày:

~~~javascript
class FieldShell extends HTMLElement {
  connectedCallback() {
    this.classList.add("field-shell-ready");
  }
}

customElements.define("field-shell", FieldShell);
~~~

CSS tùy chọn:

~~~css
field-shell {
  display: grid;
  gap: 0.35rem;
  margin-block: 1rem;
}

field-shell label {
  font-weight: 600;
}
~~~

Không cần `static formAssociated = true`, không cần `attachInternals()` và không cần `setFormValue()` vì **input native chính là form control**. `<field-shell>` chỉ là vỏ chứa.

### Tại sao phương án này chống lỗi tốt?

| Điều kiện | Kết quả |
| --- | --- |
| JavaScript chạy | Custom element nâng cao giao diện, input vẫn là điều khiển form. |
| JavaScript không chạy | Thẻ chưa được upgrade vẫn chứa label/input native và submit bình thường. |
| CSS không tải | Điều khiển vẫn đọc được; không mất dữ liệu. |
| Browser không hỗ trợ custom elements | Trình duyệt vẫn có thể phân tích nội dung con là HTML thông thường. |
| Máy chủ từ chối dữ liệu | Server có thể trả trang HTML kèm giá trị an toàn và lỗi cạnh trường. |

**Đây là progressive enhancement thật:** chức năng nền tảng tồn tại trong HTML nguồn, mã bổ sung không phải điều kiện để chức năng chính hoạt động.

### Không di chuyển input vào Shadow DOM sau khi đã render

Nếu một wrapper lấy input light DOM rồi **chuyển** nó vào Shadow DOM để trang trí, input có thể **không còn tham gia form ngoài** như trước. Khi đó bạn phải xây FACE hoặc đặt lại một điều khiển native đúng chỗ.

Shadow DOM có ích cho style/cấu trúc, nhưng không nên dùng nó vô ý chỉ vì component “trông chuyên nghiệp hơn”.

## 14. Khả năng phục hồi khi không có JavaScript

Một FACE **cần JavaScript để định nghĩa class**. Nếu trang chỉ có:

~~~html
<form action="/dang-ky" method="post">
  <rating-field name="rating" required></rating-field>
  <button type="submit">Gửi</button>
</form>
~~~

và script không tải, trình duyệt chưa có logic `setFormValue()` cũng chưa có giao diện chọn điểm. Dữ liệu `rating` **có thể không được gửi**, và `required` trên thẻ chưa được upgrade **không cung cấp ràng buộc native mà bạn mong đợi**.

### Một fallback tốt phải nhập được, không chỉ hiển thị đẹp

Ví dụ lựa chọn rating 1–5 bằng radio native:

~~~html
<form action="/danh-gia" method="post">
  <fieldset>
    <legend>Đánh giá nội dung (1–5)</legend>

    <label><input type="radio" name="rating" value="1" required> 1</label>
    <label><input type="radio" name="rating" value="2"> 2</label>
    <label><input type="radio" name="rating" value="3"> 3</label>
    <label><input type="radio" name="rating" value="4"> 4</label>
    <label><input type="radio" name="rating" value="5"> 5</label>
  </fieldset>
  <button type="submit">Gửi đánh giá</button>
</form>
~~~

Nếu muốn trình bày năm lựa chọn này như hình ngôi sao, có thể **trang trí radio bằng CSS** và giữ điều khiển native làm nguồn dữ liệu, miễn là vẫn giữ nhãn, focus, keyboard và tương phản dễ dùng.

### Khi bắt buộc dùng FACE, cần có đường dự phòng thật

Một chiến lược phát triển có thể:

1. **Render trước HTML native** từ máy chủ, để luôn có trường dùng được.
2. Nếu browser hỗ trợ FACE và JS chạy, **nâng cấp có kiểm soát** thành custom widget và thay thế phần native khi đã sẵn sàng.
3. Nếu không hỗ trợ, **giữ nguyên** input/select native.
4. Bảo đảm **chỉ một trong hai điều khiển là nguồn dữ liệu gửi** tại mọi thời điểm; không tạo hai field cùng tên ngoài ý định.
5. Kiểm thử tình huống script chỉ tải được một phần hoặc fail giữa lúc thay thế: chức năng quan trọng không nên mất.

Nếu script phải **xóa input gốc trước khi custom element khởi tạo thành công**, lỗi JS có thể khiến người dùng không còn cách nhập. Hãy triển khai theo hướng chuẩn bị xong component rồi mới chuyển điều khiển chính thức, hoặc ưu tiên wrapper light DOM.

## 15. Hidden input: khi nào dùng và vì sao không phải thay thế chung?

Trước khi FACE được hỗ trợ rộng, một số widget tự chế dùng một input ẩn để đưa giá trị vào form:

~~~html
<!-- Mã minh họa mô hình đồng bộ, không phải giải pháp ưu tiên -->
<input type="hidden" name="rating" value="3">
~~~

Script cập nhật `value` của hidden input theo thao tác trên widget. Phương án này có giới hạn:

- `type="hidden"` **không tham gia constraint validation** như một input có thể nhập; `required` không tự kiểm tra lựa chọn trên widget.
- Hidden input không tự giải quyết **focus**, nhãn, thao tác bàn phím, ngữ nghĩa ARIA hoặc reset widget.
- Nếu không có JavaScript để đồng bộ, giá trị có thể **sai hoặc cũ**.
- Nếu widget FACE đồng thời gọi `setFormValue()` và hidden input cùng có `name="rating"`, form có thể gửi **hai entry** không mong muốn.

Khi dùng FACE trong browser hỗ trợ, **không cần hidden input chỉ để gửi một giá trị**. Dùng `setFormValue()` sẽ phù hợp hơn với hệ thống form.

### Ngoại lệ: fallback có chủ đích ở browser thiếu FACE

Khi phải duy trì custom widget và vẫn có JavaScript nhưng **thiếu `ElementInternals`**, một input native (có thể hidden) được đồng bộ theo giá trị là phương án **tương thích tạm thời**. Nhưng nó **không giải quyết chế độ không JavaScript** và **không tự thêm native validation**; bạn phải xây logic và kiểm thử cẩn thận.

Nếu có thể dùng một `<input>`, `<select>` hoặc radio **hiển thị trong light DOM**, đó thường là fallback tốt hơn vì người dùng vẫn tương tác được khi JavaScript lỗi.

## 16. Feature detection: không đoán từ tên trình duyệt

Để chọn một phương án nâng cao, kiểm tra API mà code cần:

~~~javascript
function supportsFormAssociatedCustomElements() {
  return (
    "customElements" in window &&
    "attachInternals" in HTMLElement.prototype &&
    typeof ElementInternals !== "undefined" &&
    "setFormValue" in ElementInternals.prototype
  );
}
~~~

Đây là **kiểm tra hỗ trợ API cần thiết**, không bảo đảm mọi thiết bị có trải nghiệm giống hệt về focus, thông báo lỗi hoặc autofill. Với ứng dụng thật, kiểm thử browser + assistive technology vẫn cần thiết.

### Điều gì nên xảy ra nếu API không có?

~~~javascript
if (supportsFormAssociatedCustomElements()) {
  // Khởi tạo giao diện FACE nếu đã có fallback native an toàn.
} else {
  // Giữ nguyên điều khiển HTML native hiện có.
}
~~~

Mã chỉ là **sơ đồ quyết định**, không thay thế logic nâng cấp hoàn chỉnh. Đừng lấy kết quả true làm lý do xóa trường gốc ngay; việc custom element khởi tạo có thể thất bại vì lỗi logic, import sai hoặc mã chưa đăng ký.

### Lưu ý về hỗ trợ hiện đại

Các API FACE cốt lõi đã được hỗ trợ ở các bản Chromium/Firefox/Safari hiện đại, nhưng **không nên suy ra mọi phiên bản cũ hoặc mọi môi trường nhúng đều giống nhau**. Đặc biệt hãy kiểm tra:

- Sự hiện diện của `attachInternals()`/`setFormValue()`.
- Hành vi `reportValidity()` và nơi hiển thị thông báo khi có `anchor`.
- Nhãn `label` và accessible name của host trong screen reader.
- `formStateRestoreCallback()` với lịch sử/autofill trên nền tảng mục tiêu.
- Phản ứng của `fieldset disabled` và việc phục hồi tương tác.
- Shadow DOM focus và thứ tự Tab.

Không cần tự tạo một polyfill phức tạp nếu một điều khiển native giải quyết được toàn bộ yêu cầu ngay từ đầu.

## 17. Một số quy tắc về `name`, `form`, `disabled` và giá trị mặc định

### `name` ở host

~~~html
<form id="form-a" action="/tim-cho" method="get">
  <quantity-field name="seats"></quantity-field>
  <button type="submit">Gửi</button>
</form>
~~~

Host là phần tử được form nhận diện khi FACE hoạt động. `setFormValue("4")` gửi giá trị tương ứng dưới tên `seats`. Nếu thiếu `name`, một submission value dạng chuỗi **không tạo trường có tên hữu ích** cho backend; đừng đặt tên chỉ trong input shadow rồi mong form ngoài tìm thấy nó.

### `form` có thể liên kết điều khiển nằm bên ngoài form

~~~html
<form id="booking" action="/tim-cho" method="get">
  <button type="submit">Tìm chỗ</button>
</form>

<label for="outside-seats">Số chỗ</label>
<quantity-field id="outside-seats"
                name="seats"
                form="booking"></quantity-field>
~~~

FACE có thể nhận form owner qua `form="booking"` theo quy tắc HTML form association khi trình duyệt hỗ trợ. Từ bên trong class, đọc `this.#internals.form`; không dựa duy nhất vào `this.closest("form")` vì phần tử nằm ngoài form.

### `disabled` không phải `readonly`

| Trạng thái | Ngữ nghĩa thường gặp |
| --- | --- |
| `disabled` | Không thể tương tác; điều khiển bị loại khỏi submission và thường không tham gia validation. |
| `readonly` | Với input native có hỗ trợ, nội dung không sửa được nhưng thường vẫn được gửi; không áp dụng giống nhau cho mọi loại input. |
| `aria-disabled="true"` | Thông báo trạng thái hỗ trợ tiếp cận; **không tự chặn sự kiện hoặc loại trường khỏi form**. |

FACE không tự có cùng hành vi `readonly` chỉ vì host mang thuộc tính đó. Nếu nghiệp vụ cần read-only, phải thiết kế rõ quy tắc nội bộ, khả năng focus và dữ liệu submit phù hợp.

### Giá trị mặc định và reset

Một phần tử native như:

~~~html
<input name="seats" type="number" value="2">
~~~

được trình duyệt reset về giá trị mặc định theo cơ chế input. Với FACE:

~~~html
<quantity-field name="seats" value="2"></quantity-field>
~~~

class cần chủ động lưu giá trị mặc định và đặt lại cả UI và `setFormValue()` trong `formResetCallback()`. Đừng dùng giá trị hiện tại làm mặc định sau mỗi lần reconnect nếu người dùng đã thay đổi nó.

## 18. Dùng FACE hay native? Sơ đồ quyết định

~~~text
Yêu cầu nhập dữ liệu
        |
        v
Input/select/textarea native có đáp ứng ngữ nghĩa không?
        |
   +----+----+
   |         |
  Có        Không
   |         |
   v         v
Dùng native  Có cần tạo một control riêng để gửi form?
   |                 |
   |            +----+----+
   |            |         |
   |           Không      Có
   |            |         |
   |            v         v
   |       Wrapper/HTML   FACE + ElementInternals
   |       không FACE     + validation/callbacks
   |            |         |
   +------------+---------+
                |
                v
      Kiểm tra nhãn, bàn phím, focus,
      form submission, reset/disabled,
      trường hợp JS/CSS hỏng, server validation
~~~

Đây là hướng chọn thực tế, không phải một quy định bắt buộc mọi hệ thống. Nếu sản phẩm phải hỗ trợ người dùng khi JavaScript không tải hoặc trình duyệt cũ, **ưu tiên HTML native làm nền**.

### So sánh chi phí bảo trì

| Hạng mục | Native input/select | Wrapper light DOM | FACE tùy chỉnh |
| --- | --- | --- | --- |
| Giá trị được submit | Trình duyệt quản lý. | Native input quản lý. | Class phải gọi `setFormValue()`. |
| Validation `required`/`min`/`max` | Hỗ trợ theo input phù hợp. | Native input hỗ trợ. | Class cần gọi `setValidity()` hoặc đồng bộ validity nội bộ. |
| Reset | Native. | Native. | Cần callback và đồng bộ trạng thái. |
| `fieldset disabled` | Native. | Native. | Cần xử lý UI nội bộ qua callback. |
| Nhãn, keyboard, focus | Có hành vi native. | Phụ thuộc input con; thường giữ hành vi native. | Cần thiết kế, kiểm thử chi tiết. |
| Không có JS | Hoạt động. | Hoạt động nếu input ở HTML nguồn. | Thường không hoạt động nếu chỉ có thẻ FACE. |
| Đóng gói Shadow DOM | Không cần. | Có thể không cần. | Có thể sử dụng, nhưng tăng độ phức tạp. |
| Khi nào đáng dùng | **Mặc định**. | Tái sử dụng bố cục/hướng dẫn. | Widget thật sự đặc biệt. |

## 19. Trang mẫu bền vững không cần JavaScript

Bài này nói về Web Components nhưng không nên kết thúc bằng một trang **chỉ chạy được nhờ custom element**. Dưới đây là ví dụ biểu mẫu đăng ký bài học, dùng cấu trúc HTML gốc, có thể đưa vào custom wrapper light DOM khi cần.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký buổi học HTML</title>
    <style>
      .field {
        display: grid;
        gap: 0.35rem;
        margin-block: 1rem;
      }
      button, input, select {
        font: inherit;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Đăng ký buổi học HTML</h1>
      <p>Chọn số người và hình thức tham gia.</p>

      <form action="/dang-ky" method="post">
        <field-shell class="field">
          <label for="people">Số người (1–10)</label>
          <input id="people"
                 name="people"
                 type="number"
                 min="1"
                 max="10"
                 step="1"
                 value="2"
                 required
                 aria-describedby="people-help">
          <small id="people-help">Nhập số nguyên từ 1 đến 10.</small>
        </field-shell>

        <field-shell class="field">
          <label for="learning-mode">Hình thức học</label>
          <select id="learning-mode" name="mode" required>
            <option value="">Chọn hình thức</option>
            <option value="online">Trực tuyến</option>
            <option value="offline">Trực tiếp</option>
          </select>
        </field-shell>

        <button type="submit">Gửi đăng ký</button>
      </form>
    </main>
  </body>
</html>
~~~

Đặc điểm:

- `<field-shell>` là thẻ tùy chỉnh **chưa cần đăng ký class**; browser vẫn giữ nội dung con.
- Hai điều khiển native có `name` rõ, nên form gửi `people` và `mode` mà không đợi script.
- `label`, `required`, `min`/`max`/`step`, `select` và `button` hoạt động theo HTML gốc.
- CSS chỉ để trình bày; nếu bị chặn, dữ liệu vẫn nhập và gửi được.
- `/dang-ky` là đường dẫn minh họa; máy chủ phải thực sự triển khai, kiểm tra quyền, dữ liệu và trả phản hồi rõ.

Với một hành động tạo đăng ký, `POST` thường phù hợp hơn GET và cần các bảo vệ như HTTPS, kiểm tra máy chủ và CSRF theo mô hình ứng dụng. Không xem constraint validation trên trình duyệt là thay thế cho xử lý backend.

## 20. Kiểm thử có hệ thống

### Kiểm thử dữ liệu gửi

Nếu đang ở ví dụ FACE:

~~~javascript
const form = document.querySelector("#booking-form");

if (form) {
  const entries = [...new FormData(form).entries()];
  console.table(entries.map(([name, value]) => ({ name, value })));
}
~~~

Với ví dụ native:

~~~javascript
const form = document.querySelector('form[action="/dang-ky"]');

if (form) {
  console.log([...new FormData(form).entries()]);
}
~~~

Kiểm tra **tên field** và **giá trị thực**, không chỉ quan sát input trông có số đúng.

### Kiểm thử ràng buộc và reset

1. Để trống trường bắt buộc: `form.checkValidity()` có false không?
2. Nhập số dưới min, trên max hoặc lệch step; lỗi có được thông báo rõ?
3. Bấm reset: **giao diện, form value, validity** có trở về trạng thái mong đợi?
4. Vô hiệu hóa `fieldset`: điều khiển có ngừng nhận tương tác, không được gửi và không còn bị checkValidity chặn submit?
5. Bỏ disabled: trường có hoạt động lại không, không bị “kẹt”?
6. Đặt giá trị từ mã bằng setter công khai: form value có đồng bộ không?
7. Di chuyển custom element sang vùng form khác: form owner có cập nhật đúng không?

### Kiểm thử khả năng tiếp cận

1. Dùng Tab đến trường; tên điều khiển được trình đọc màn hình công bố đúng?
2. Dùng phím mũi tên, phím số, Enter/Space nếu widget đòi hỏi; có hành vi như kỳ vọng?
3. Dấu focus nhìn rõ ở chế độ độ tương phản cao và khi phóng to?
4. Khi có lỗi, thông điệp xuất hiện bằng **chữ**, không chỉ viền đỏ?
5. Với FACE có Shadow DOM, anchor của `setValidity()` trỏ tới điều khiển focusable hợp lệ?
6. Label trên host và nhãn của phần tử nội bộ có bị đọc trùng hoặc thiếu trong Safari/VoiceOver, NVDA, TalkBack không?
7. Khi reset/disabled/restore, trạng thái trợ năng còn đồng bộ?

### Kiểm thử mất tài nguyên và mạng chậm

| Tình huống | Với native/wrapper light DOM | Với FACE chỉ chạy bằng JS |
| --- | --- | --- |
| CSS không tải | Form vẫn có label/input/select/button. | Giao diện có thể chưa đẹp; nếu class đã chạy, submission vẫn có thể hoạt động. |
| JS không tải | Native input vẫn nhập/gửi được. | Custom control có thể trống, không gửi dữ liệu. |
| JS lỗi giữa chừng | Dữ liệu native vẫn nằm trong DOM. | FACE có thể không khởi tạo hoặc trạng thái bị lệch. |
| Browser không hỗ trợ ElementInternals | Không ảnh hưởng submission native. | Cần fallback rõ ràng. |
| Máy chủ trả lỗi | HTML có thể hiển thị lỗi cạnh trường và giữ dữ liệu an toàn. | Máy chủ vẫn phải kiểm tra; JS không thay thế nó. |
| Mạng mất khi submit | Không có xác nhận đáng tin nếu chưa nhận response. | Tương tự, tránh báo thành công sớm. |

**Kết luận kiểm thử:** nếu biểu mẫu quan trọng chỉ còn hoạt động khi một bundle JavaScript tải thành công, hãy đặt câu hỏi liệu có thể đưa **điều khiển native vào HTML ban đầu** hay không.

## 21. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ thẻ `<rating-field name="rating">` tự được gửi như input. | Không có FACE/native, trình duyệt không biết submission value. | Dùng `ElementInternals.setFormValue()` hoặc input native. |
| Có input `name` trong Shadow DOM rồi nghĩ form ngoài nhận. | Input không tự liên kết qua ranh giới shadow tree. | FACE cho host hoặc input trong light DOM. |
| Chỉ thêm `static formAssociated = true` mà không gọi `setFormValue()`. | Host chưa có submission value như mong đợi. | Đồng bộ form value khi khởi tạo và khi người dùng thay đổi. |
| Đọc `value` attribute trên host mà nghĩ browser tự gửi nó. | Custom element không mặc định có hành vi input. | Implement setter/state và `setFormValue()`. |
| Coi `required` tự kiểm tra mọi custom widget. | Không có logic xác thực đặc thù. | `setValidity()` với flag/message/anchor phù hợp. |
| `setValidity({valueMissing:true})` nhưng thiếu message. | Có thể ném `TypeError`. | Cung cấp thông điệp không rỗng. |
| Chỉ cập nhật UI, quên `setFormValue()` sau thay đổi. | Gửi giá trị cũ. | Đồng bộ state hiển thị và giá trị gửi tại một điểm. |
| Chỉ cập nhật `setFormValue()`, quên xóa lỗi khi hợp lệ. | Host vẫn `:invalid` dù người dùng đã sửa. | Gọi `setValidity({})` khi hợp lệ. |
| Reset input shadow mà không reset host state. | UI và dữ liệu gửi lệch nhau. | Implement `formResetCallback()`. |
| Bên trong `formDisabledCallback` tự đặt disabled lên host. | Dễ kẹt disabled khi fieldset được bật lại. | Disable thành phần focusable nội bộ, để browser quản lý host. |
| Gọi `attachInternals()` mỗi lần reconnect. | Sai mô hình tạo internals một lần. | Tạo và lưu internals trong constructor. |
| Gắn role mà không xử lý phím bàn phím. | Công nghệ hỗ trợ nhận ngữ nghĩa nhưng thao tác thất bại. | Ưu tiên native hoặc hoàn thiện interaction pattern. |
| Dựa vào label host mà không thử VoiceOver. | Có thể thiếu tên accessible trong một số môi trường. | Gắn accessible name phù hợp và kiểm thử thật. |
| Để host FACE và input hidden cùng `name` cùng lúc. | Có thể tạo hai entry dữ liệu. | Chọn một nguồn gửi duy nhất theo chế độ. |
| Sinh input bắt buộc hoàn toàn từ template JS. | JS hỏng → form không còn input. | Render input native trong HTML nguồn. |
| Dùng hidden input làm fallback không JS. | Người dùng không thể sửa; giá trị cũ hoặc vô nghĩa. | Giữ input/select/radio native hiển thị. |
| Chỉ test click chuột, không thử reset/disabled/Tab. | Lỗi vòng đời và trợ năng bị bỏ qua. | Kiểm thử toàn bộ vòng đời form. |
| Tin browser validation là bảo mật. | Request có thể bị sửa hoặc gửi thủ công. | Server xác thực lại kiểu, ràng buộc và quyền. |

## 22. Bài tập thực hành

### Bài 1 — Chọn phương án thiết kế

Hãy chọn **native**, **wrapper light DOM** hoặc **FACE + ElementInternals**, kèm lý do:

1. Trường email bắt buộc có nhãn và lời hướng dẫn.
2. Trường số lượng 1–30 cần giao diện gọn, có CSS thương hiệu.
3. Một thành phần chọn khoảng ngày hoàn toàn tự thiết kế, có Shadow DOM và cần gửi hai giá trị.
4. Một card bài học có tiêu đề, hình và liên kết, không thu thập giá trị.
5. Một nhóm radio đánh giá 1–5 có thể trang trí như các ngôi sao nhưng cần hoạt động khi JS tắt.

### Bài 2 — Phân tích form không gửi giá trị

Cho:

~~~html
<form action="/ket-qua" method="get">
  <score-field id="score" name="rating" value="5"></score-field>
  <button type="submit">Gửi</button>
</form>
~~~

Giả sử browser chưa có định nghĩa class `score-field`. Hãy giải thích vì sao không nên kỳ vọng `rating=5` trong URL. Nếu script định nghĩa một FACE chỉ gọi `attachInternals()` nhưng quên `setFormValue()`, điều gì còn thiếu?

### Bài 3 — Hoàn thành FACE tối giản

Điền các phần còn thiếu trong lớp:

~~~javascript
class RatingField extends HTMLElement {
  static formAssociated = /* A */;

  #internals;

  constructor() {
    super();
    this.#internals = /* B */;
  }

  connectedCallback() {
    const value = this.getAttribute("value") || "3";
    /* C */
  }
}

customElements.define("rating-field", RatingField);
~~~

Giả sử HTML là `<rating-field name="rating" value="4"></rating-field>`. Dự đoán giá trị form được gửi và nêu **ba giới hạn** của mẫu tối giản này.

### Bài 4 — `setFormValue(null)` so với chuỗi rỗng

Giải thích khác biệt giữa:

~~~javascript
internals.setFormValue("4");
internals.setFormValue("");
internals.setFormValue(null);
~~~

Với một tùy chọn checkbox không được chọn, tại sao `null` có thể gần với ngữ nghĩa native hơn một chuỗi rỗng? Và vì sao ứng dụng vẫn phải xác định quy tắc `required` riêng?

### Bài 5 — Ràng buộc bằng `setValidity()`

Giả sử một FACE bắt buộc chọn mức 1–5. Hãy viết mã giả cho:

1. Khi chưa chọn, đặt `valueMissing` và thông điệp rõ.
2. Khi chọn 3, cập nhật `setFormValue("3")` và xóa lỗi.
3. Khi nhập mức 7 (giả định bị lỗi), đánh dấu `rangeOverflow`.
4. Kiểm tra form ngoài bằng `form.checkValidity()`.

Giải thích vai trò của tham số `anchor` và tại sao message không được rỗng khi có flag lỗi.

### Bài 6 — Reset và disabled

Một FACE có giá trị mặc định `"2"` và input nội bộ trong Shadow DOM. Người dùng đổi thành `"5"` rồi nhấn nút reset của form.

Hãy nêu nhiệm vụ của `formResetCallback()`. Sau đó, một `fieldset` bên ngoài bị disabled. `formDisabledCallback(true)` nên làm gì với input nội bộ? Vì sao không nên set attribute `disabled` lên host từ chính callback?

### Bài 7 — Nhiều entry qua `FormData`

Một custom element `<date-range>` cần gửi `start_date=2028-06-01` và `end_date=2028-06-15`. Viết đoạn mã chạy **bên trong lớp FACE** tạo `FormData` hai entry và đưa vào `setFormValue()`. Nếu cần state khôi phục riêng theo định dạng hiển thị, sẽ dùng tham số nào?

### Bài 8 — Sửa fallback bị lỗi

HTML:

~~~html
<form action="/gui" method="post">
  <fancy-rating name="rating" required></fancy-rating>
  <input type="hidden" name="rating" value="5">
  <button type="submit">Gửi đánh giá</button>
</form>
~~~

Script có thể nâng cấp `fancy-rating` thành FACE và gửi `rating=3`, trong khi hidden input vẫn gửi `rating=5`. Hãy nêu rủi ro, sửa theo phương án **giao diện native hoạt động khi không có JS**, và giải thích điều gì phải xảy ra nếu muốn nâng cấp FACE sau đó.

### Bài 9 — Kiểm tra dữ liệu bằng DevTools

Cho form có:

~~~html
<form id="demo-form">
  <quantity-field name="seats" value="2"></quantity-field>
  <button type="reset">Đặt lại</button>
</form>
~~~

Giả định lớp FACE đã được định nghĩa đầy đủ như mục 6. Hãy viết Console code để:

1. Đọc danh sách cặp tên–giá trị trong `new FormData(form)`.
2. Kiểm tra `form.checkValidity()`.
3. Đặt `field.value = "7"`, đọc lại FormData.
4. Gọi `form.reset()`, kiểm tra dữ liệu quay về `"2"`.

### Bài 10 — Kiểm thử khi JS bị chặn

Viết HTML ngắn cho form tìm khóa học có trường “Số người từ 1 đến 10” và “Hình thức học online/offline”, đáp ứng:

- Có `action`, `method`, `label`, `name` và nút submit gốc.
- Người dùng vẫn nhập và gửi được **không cần JS**.
- Có thể bọc trường bằng thẻ `<field-shell>` không đăng ký class.
- Trình duyệt vẫn kiểm tra được giá trị rỗng/ngoài khoảng theo native constraint validation.

Nêu lý do bạn chọn native/wrapper thay vì FACE cho bài này.

### Đáp án tự đối chiếu

**Bài 1:**

1. **Native `input type="email"`**: sẵn nhãn và kiểm tra định dạng; không cần FACE.
2. **Native input + CSS**, có thể thêm wrapper light DOM nếu cần tái sử dụng bố cục.
3. **FACE** phù hợp nếu thực sự cần widget Shadow DOM riêng gửi hai giá trị; vẫn cần fallback, validation, focus và state.
4. **HTML bình thường** hoặc custom element hiển thị; card không phải form control.
5. **Nhóm radio native** trang trí bằng CSS; dữ liệu và khả năng sử dụng không phụ thuộc JS.

**Bài 2:** `score-field` chưa được upgrade không tự mang submission value; `value="5"` chỉ là attribute tùy ý. Nếu lớp FACE chỉ có `attachInternals()`, vẫn cần **`setFormValue()`** để đặt giá trị gửi và phải triển khai UI/validation/lifecycle nếu xây control thực.

**Bài 3:** A = `true`, B = `this.attachInternals()`, C = `this.#internals.setFormValue(value)`. Với host `name="rating" value="4"`, browser hỗ trợ sẽ gửi `rating=4`. Giới hạn: chưa có UI tương tác, chưa kiểm tra `required`, chưa reset/disabled/state restore, chưa bảo đảm accessible name/focus; đây chỉ là minh họa kết nối form.

**Bài 4:** `"4"` tạo entry có giá trị 4; `""` tạo entry có giá trị rỗng; `null` làm control không đóng góp entry. Native checkbox không được chọn thường **không gửi tên field**, nên `null` có thể là lựa chọn phù hợp cho trạng thái không chọn. Ràng buộc bắt buộc chọn phải được xác định và đặt `setValidity({ valueMissing: true }, message, anchor)` nếu áp dụng.

**Bài 5:** Một hướng mã giả bên trong class:

~~~javascript
// Chưa chọn:
this.#internals.setFormValue(null);
this.#internals.setValidity(
  { valueMissing: true },
  "Hãy chọn một điểm từ 1 đến 5.",
  this.#focusableControl
);

// Chọn mức 3:
this.#internals.setFormValue("3");
this.#internals.setValidity({});

// Nhập mức 7: gửi hay không gửi còn tùy thiết kế;
// nhưng phải đánh dấu invalid.
this.#internals.setValidity(
  { rangeOverflow: true },
  "Điểm không được lớn hơn 5.",
  this.#focusableControl
);
~~~

Bên ngoài class có thể dùng `form.checkValidity()` để kiểm tra các điều khiển trong form. `anchor` giúp trình duyệt tham chiếu điều khiển focusable khi báo lỗi; khi flag lỗi true, `message` phải không rỗng.

**Bài 6:** `formResetCallback()` đặt lại UI và form value về `"2"`, đồng thời cập nhật validity. Khi disabled, callback nên đặt trạng thái disabled cho input focusable nội bộ và ngừng tương tác. Không tự thêm `disabled` lên host trong callback vì khi fieldset được bật lại, host có thể vẫn disabled do chính thuộc tính đã thêm.

**Bài 7:**

~~~javascript
const values = new FormData();
values.append("start_date", "2028-06-01");
values.append("end_date", "2028-06-15");
this.#internals.setFormValue(values);
~~~

Để cung cấp state khác, dùng **tham số thứ hai** `setFormValue(values, state)`, nơi `state` có thể là chuỗi hoặc FormData. Browser có thể trả state qua `formStateRestoreCallback` khi thích hợp; component phải tự diễn giải để phục hồi giao diện.

**Bài 8:** Form có thể có **hai giá trị rating** (`3` từ FACE và `5` từ hidden), backend có thể nhận sai, chọn một giá trị tùy framework hoặc bỏ qua phần còn lại. Native fallback tốt hơn:

~~~html
<form action="/gui" method="post">
  <fieldset>
    <legend>Đánh giá bài học (1–5)</legend>
    <label><input type="radio" name="rating" value="1" required> 1</label>
    <label><input type="radio" name="rating" value="2"> 2</label>
    <label><input type="radio" name="rating" value="3"> 3</label>
    <label><input type="radio" name="rating" value="4"> 4</label>
    <label><input type="radio" name="rating" value="5"> 5</label>
  </fieldset>
  <button type="submit">Gửi đánh giá</button>
</form>
~~~

Nếu muốn nâng cấp FACE, chỉ chuyển sang FACE **khi nó sẵn sàng**, giữ khả năng thao tác và bảo đảm radio native không còn gửi trùng `rating`. Không xóa native fallback quá sớm khiến JS lỗi làm mất input.

**Bài 9:**

~~~javascript
const form = document.querySelector("#demo-form");
const field = form?.querySelector("quantity-field");

if (form && field) {
  console.log([...new FormData(form).entries()]);
  console.log("Hợp lệ:", form.checkValidity());

  field.value = "7";
  console.log([...new FormData(form).entries()]);

  form.reset();
  console.log("Sau reset:", [...new FormData(form).entries()]);
}
~~~

Với FACE của mục 6 và form không bị disabled, dữ liệu `seats` đổi từ `"2"` sang `"7"` rồi về `"2"`. Nếu class chưa upgrade, kết quả sẽ không như kỳ vọng; cần xác minh script đã chạy.

**Bài 10:**

~~~html
<form action="/tim-khoa-hoc" method="get">
  <field-shell>
    <label for="people-answer">Số người (1–10)</label>
    <input id="people-answer"
           name="people"
           type="number"
           min="1"
           max="10"
           step="1"
           required>
  </field-shell>

  <field-shell>
    <label for="mode-answer">Hình thức học</label>
    <select id="mode-answer" name="mode" required>
      <option value="">Chọn hình thức</option>
      <option value="online">Trực tuyến</option>
      <option value="offline">Trực tiếp</option>
    </select>
  </field-shell>

  <button type="submit">Tìm khóa học</button>
</form>
~~~

Hai trường native nằm trong light DOM nên nhập/gửi dữ liệu và thực thi kiểm tra HTML cơ bản được ngay cả khi `<field-shell>` không được định nghĩa. FACE là chi phí không cần thiết cho hai control phổ biến này.

## 23. Tài liệu tham khảo kỹ thuật

Các API liên quan tới FACE và khả năng tiếp cận có thể thay đổi theo triển khai trình duyệt. Khi phát triển sản phẩm, nên đối chiếu chuẩn và kiểm thử thực tế:

- [WHATWG HTML Standard — Custom elements, Form-associated custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html#form-associated-custom-element): `setFormValue()`, `setValidity()`, trạng thái form và callback.
- [MDN — ElementInternals](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals): các thuộc tính `form`, `labels`, `validity` và API.
- [MDN — ElementInternals.setFormValue()](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals/setFormValue): giá trị chuỗi, `File`, `FormData`, state.
- [MDN — ElementInternals.labels](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals/labels): liên kết label và lưu ý tương thích với công nghệ hỗ trợ.
- [WebKit — ElementInternals and Form-Associated Custom Elements](https://webkit.org/blog/13711/elementinternals-and-form-associated-custom-elements/): ví dụ và vòng đời form.
- [Chrome for Developers — Form-Associated Custom Elements](https://developer.chrome.com/docs/modern-web-guidance/guides/html/form-associated-custom-elements): các mẫu triển khai, disabled/reset, fallback.

Đường dẫn `/js/...`, `/tim-cho` và `/dang-ky` trong mã ví dụ là **minh họa**. Để chạy ứng dụng thật cần có script/endpoint tương ứng, xử lý quyền truy cập, dữ liệu và phản hồi máy chủ.

## Ghi nhớ

- **Custom element không tự trở thành form control.** Gắn `name`/`value` trên host hoặc tạo input trong Shadow DOM không tự khiến giá trị được gửi bởi form ngoài.
- FACE cần **`static formAssociated = true` + `attachInternals()` + `setFormValue()`**. `setFormValue(null)` loại entry; chuỗi rỗng và `FormData` có ngữ nghĩa khác.
- `setValidity(flags, message, anchor)` đưa trạng thái kiểm tra vào form; phải xóa bằng `setValidity({})` khi hợp lệ. Browser vẫn có thể khác nhau về thông báo/focus.
- Các callback **associated, disabled, reset, state restore** giúp đồng bộ vòng đời của host với giao diện nội bộ; không tự thêm `disabled` lên host từ callback của fieldset.
- Giữ **tên dễ tiếp cận, thao tác bàn phím, focus, lời lỗi có chữ**; ARIA role không tự tạo hành vi nhập liệu.
- **Ưu tiên native input/select/textarea** nếu chúng đáp ứng yêu cầu. Wrapper light DOM cho phép tái sử dụng bố cục mà vẫn gửi được dữ liệu khi JavaScript không chạy.
- Nếu thật sự cần FACE, thiết kế **fallback native**, tránh hai trường trùng `name` và kiểm tra dữ liệu qua FormData, reset/disabled, Tab, browser không hỗ trợ và mạng chậm.
- **Kiểm tra máy chủ luôn là bắt buộc**: ràng buộc ở browser hỗ trợ nhập liệu nhưng không bảo đảm request an toàn hoặc hợp lệ theo nghiệp vụ.
