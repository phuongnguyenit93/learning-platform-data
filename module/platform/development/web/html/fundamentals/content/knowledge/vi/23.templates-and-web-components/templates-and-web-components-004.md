# Shadow DOM và ranh giới giữa cây tài liệu với cây thành phần

Một trang học HTML có nhiều hộp “Lưu ý”, “Ví dụ” và “Cảnh báo”. Bạn muốn các hộp này dùng chung một cấu trúc và bộ CSS mà không làm thay đổi kiểu của những tiêu đề, nút hoặc đoạn văn khác trên trang. Đồng thời, người soạn bài vẫn cần truyền nội dung riêng vào từng hộp mà không phải sao chép toàn bộ HTML nội bộ.

**Shadow DOM** cung cấp một cách tạo **cây DOM riêng** gắn với một phần tử chủ. Đây là nền tảng quan trọng của Web Components, bên cạnh Custom Elements và `<template>`. Nó giúp giới hạn phần lớn quy tắc chọn phần tử bằng CSS/JavaScript, đồng thời có những cơ chế **cố ý kết nối hai phía** như `<slot>`, CSS custom properties, `::part()` và sự kiện có thể đi qua ranh giới.

Bài thuộc chương **Template và cấu trúc tái sử dụng** của module **WEB_HTML**. Nội dung bám mục tiêu tạo HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn hữu ích khi trình duyệt tải JavaScript chậm hoặc gặp lỗi. Shadow DOM không phải một “trang HTML con” độc lập hoàn toàn: nó vẫn là một phần của trải nghiệm tài liệu, chịu ảnh hưởng của khả năng truy cập, thứ tự focus, việc tải tài nguyên và các tương tác liên quan.

Sau bài học, bạn có thể:

1. Phân biệt **Document DOM**, **Light DOM**, **shadow host**, **shadow root** và **cây kết hợp để hiển thị**.
2. Dùng `attachShadow()` và `<template>` tạo một thành phần đơn giản có cấu trúc riêng.
3. Giải thích vì sao `document.querySelector()` không tự đi vào Shadow DOM.
4. Hiểu cách `<slot>` phân phối nội dung mà không chuyển nó thành con DOM thực của shadow root.
5. Phân biệt CSS trong shadow tree, CSS bên ngoài, `:host`, `::slotted()`, CSS custom properties và `::part()`.
6. Nhận biết sự kiện đi qua ranh giới, **retargeting**, `composed` và `composedPath()`.
7. Thiết kế tên truy cập, focus, biểu mẫu và phương án dự phòng khi Web Component chưa được nâng cấp.

## 1. Shadow DOM giải quyết vấn đề gì?

Trước hết hãy xét một cấu trúc tái sử dụng chỉ dùng HTML thông thường:

```html
<article class="notice">
  <h2 class="notice-title">Lưu ý</h2>
  <p>Không dùng bảng HTML chỉ để chia bố cục.</p>
</article>
```

Một CSS của trang có thể vô tình ảnh hưởng tới hộp thông báo:

```css
h2 {
  color: purple;
}

.notice-title {
  color: navy;
}
```

Với dự án lớn, các quy tắc CSS đến từ nhiều nơi, khiến thành phần dễ chịu tác động ngoài ý muốn. Tên lớp như `notice-title` giúp tổ chức mã nhưng không tạo một ranh giới DOM/CSS riêng: selector của trang vẫn có thể khớp phần tử đó.

**Shadow DOM** giải quyết một phần bài toán cô lập này bằng cách gắn một cây con riêng với một phần tử HTML:

```text
Document DOM
└── <lesson-notice>             <- shadow host
    ├── Light DOM: nội dung do trang cung cấp
    └── Shadow root              <- cây DOM riêng của component
        ├── <style>
        └── <section class="panel">
            ├── <h2>...</h2>
            └── <slot>...</slot>
```

Ranh giới này có mục đích **đóng gói cấu trúc triển khai**:

- CSS của trang không tự chọn mọi phần tử nội bộ bên trong shadow root.
- CSS khai báo bên trong shadow root phần lớn chỉ áp dụng cho cây đó.
- API truy vấn DOM từ `document` không tự duyệt xuyên shadow root.
- Thành phần có thể công khai những “điểm mở” có chủ đích để nhận nội dung và tùy biến giao diện.

**Đóng gói không đồng nghĩa bảo mật.** Script chạy cùng trang không được coi là tác nhân bị cô lập về quyền chỉ vì một phần tử dùng Shadow DOM.

## 2. Từ cây tài liệu đến hai loại cây con

Ba khái niệm quan trọng:

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Document tree** | Cây DOM của tài liệu HTML mà trình duyệt phân tích. | `document.documentElement`, `document.body` và các phần tử trong trang. |
| **Light DOM** | Những nút DOM thường nằm trong nội dung của shadow host, do trang cung cấp. | `<p>` nằm trong `<lesson-notice>…</lesson-notice>`. |
| **Shadow tree** | Cây DOM được gắn với host thông qua `ShadowRoot`. | `<section>`, `<style>` và `<slot>` do component tạo. |

Nhìn một ví dụ:

```html
<lesson-notice>
  <p>Hãy dùng tiêu đề đúng cấp bậc.</p>
</lesson-notice>
```

Trước khi có Shadow DOM, `<p>` là con DOM thông thường của `<lesson-notice>`. Sau khi component gắn shadow root, **`<p>` vẫn là con Light DOM của host**; nó không bị sao chép hoặc di chuyển vào shadow root chỉ vì được hiển thị tại một `<slot>`.

Ta có thể tưởng tượng:

```text
Document
└── <lesson-notice> (host)
    └── <p>Hãy dùng tiêu đề đúng cấp bậc.</p>  [Light DOM]

ShadowRoot gắn với <lesson-notice>
└── <section>
    ├── <h2>Ghi chú</h2>
    └── <slot></slot>
        [Hiển thị nội dung <p> được phân phối vào đây]
```

**Ranh giới DOM thực** và **cách nội dung được ghép để hiển thị** là hai điều khác nhau. Điều này dẫn đến khái niệm cây phẳng và cơ chế slot trong các phần sau.

## 3. Shadow host và `ShadowRoot`

**Shadow host** là phần tử mà shadow tree được gắn vào. **`ShadowRoot`** là nút gốc của shadow tree, thường được tạo bằng phương thức `attachShadow()` trên phần tử phù hợp.

Ví dụ:

```html
<div id="demo-host"></div>

<script>
  const host = document.querySelector("#demo-host");

  const root = host.attachShadow({ mode: "open" });

  const paragraph = document.createElement("p");
  paragraph.textContent = "Đoạn này nằm trong Shadow DOM.";

  root.append(paragraph);
</script>
```

Phân tích:

1. `host` là `<div id="demo-host">` trong document.
2. `attachShadow({ mode: "open" })` tạo và gắn một shadow root lên host.
3. `root` là đối tượng `ShadowRoot`, không phải một phần tử `<div>` thứ hai.
4. `paragraph` là phần tử `<p>` được thêm **vào shadow tree**.
5. `document.querySelector("#demo-host")` chọn được host, nhưng truy vấn từ document không tự chui vào root đó.

Không phải **mọi phần tử HTML** đều cho phép gắn shadow root. Trình duyệt chỉ hỗ trợ trên những phần tử phù hợp (bao gồm nhiều phần tử thông thường và custom elements hợp lệ); không nên gọi `attachShadow()` tùy tiện trên những phần tử không được phép và giả định sẽ thành công.

### Shadow root không phải một tài liệu mới

Các nút bên trong shadow root vẫn thuộc tài liệu chứa thành phần:

```javascript
const inner = root.querySelector("p");

inner.ownerDocument === document;
// true

inner.getRootNode() === root;
// true

inner.getRootNode({ composed: true }) === document;
// true, khi host đã gắn với tài liệu
```

Điều khác nhau là **ranh giới cây dùng để truy vấn và xác định gốc**, không phải việc tạo một browsing context mới như `<iframe>`.

## 4. `mode: "open"` và `mode: "closed"`

Khi gọi `attachShadow()`, thuộc tính `mode` có hai giá trị phổ biến:

| Chế độ | `host.shadowRoot` | Ý định |
| --- | --- | --- |
| `open` | Trả về `ShadowRoot` để mã bên ngoài có thể truy cập theo API công khai. | Dễ kiểm tra, phối hợp và thử nghiệm. |
| `closed` | Trả về `null` qua getter `host.shadowRoot`. | Giảm khả năng truy cập trực tiếp vào chi tiết nội bộ bằng API thông thường. |

Ví dụ open:

```javascript
const host = document.createElement("div");
const root = host.attachShadow({ mode: "open" });

host.shadowRoot === root;
// true
```

Ví dụ closed:

```javascript
const host = document.createElement("div");
const root = host.attachShadow({ mode: "closed" });

host.shadowRoot;
// null

root.append(document.createElement("span"));
// Vẫn thao tác được nếu mã đang giữ tham chiếu root.
```

**Closed Shadow DOM không phải ranh giới bảo mật hoặc cơ chế cất giữ bí mật.** Script tạo root vẫn có tham chiếu, mã khác có thể tác động qua những API hoặc điểm mở của component, và trang không có sandbox an ninh chỉ vì getter trả `null`.

Đừng lưu mật khẩu, khóa API hoặc thông tin nhạy cảm trong Shadow DOM với suy nghĩ `closed` sẽ bảo vệ chúng khỏi script của trang. Bảo vệ dữ liệu cần kiến trúc phân quyền, xử lý trên máy chủ và chính sách bảo mật phù hợp.

Với bài học và ví dụ cần quan sát bằng DevTools, dùng `mode: "open"` thường dễ hiểu hơn.

## 5. `<template>` làm khuôn HTML chưa hiển thị

`<template>` là phần tử chứa một **mảnh DOM chưa được đưa trực tiếp vào giao diện**. Nội dung nằm trong thuộc tính `content` là một `DocumentFragment`, có thể dùng làm khuôn để tạo nhiều bản sao.

```html
<template id="notice-template">
  <section class="panel">
    <h2>Ghi chú</h2>
    <p>Nội dung mẫu.</p>
  </section>
</template>
```

Dùng JavaScript:

```javascript
const template = document.querySelector("#notice-template");
const fragment = template.content.cloneNode(true);

// Đây chỉ là một DocumentFragment đã được clone.
// Nếu muốn hiển thị, phải thêm nó vào một cây đang hiển thị.
document.body.append(fragment);
```

Không nhầm:

- **Template**: khuôn nội dung chưa hiển thị trực tiếp.
- **Clone từ template**: tạo các nút mới có thể dùng nhiều lần.
- **Shadow root**: nơi chứa các nút nội bộ của một component, với quy tắc đóng gói DOM/CSS.
- **Custom element**: tên phần tử có thể được đăng ký với JavaScript để định nghĩa hành vi riêng.

Bạn **không bắt buộc phải dùng `<template>`** để tạo Shadow DOM; có thể dùng API DOM hoặc markup khai báo. Tuy nhiên, template là cách dễ giữ cấu trúc HTML riêng rẽ, tránh ghép chuỗi HTML phức tạp trong JavaScript.

## 6. Ví dụ đầy đủ: thành phần thông báo có Shadow DOM

Đây là ví dụ tích hợp **Custom Element + template + Shadow DOM + slot**. Thành phần tên `<lesson-notice>` được dùng cho ghi chú trong tài liệu học HTML.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ví dụ Shadow DOM</title>
</head>
<body>
  <main>
    <h1>Học HTML có ngữ nghĩa</h1>

    <lesson-notice>
      <span slot="heading">Lưu ý về danh sách</span>
      <p>
        Dùng <code>&lt;ol&gt;</code> cho dữ liệu có thứ tự và
        <code>&lt;ul&gt;</code> khi thứ tự không có ý nghĩa.
      </p>
    </lesson-notice>

    <template id="notice-template">
      <style>
        :host {
          display: block;
          margin-block: 1rem;
        }

        .panel {
          padding: 1rem;
          border: 1px solid #888;
          border-radius: 0.5rem;
          background: var(--notice-bg, #f4f8fc);
        }

        h2 {
          margin-block: 0 0.5rem;
          font-size: 1.2rem;
        }

        ::slotted(p) {
          margin-block: 0.5rem;
        }
      </style>

      <section class="panel" role="note">
        <h2>
          <slot name="heading">Ghi chú</slot>
        </h2>
        <slot>
          <p>Chưa có nội dung.</p>
        </slot>
      </section>
    </template>
  </main>

  <script>
    const template = document.querySelector("#notice-template");

    class LessonNotice extends HTMLElement {
      constructor() {
        super();

        const root = this.attachShadow({ mode: "open" });
        root.append(template.content.cloneNode(true));
      }
    }

    customElements.define("lesson-notice", LessonNotice);
  </script>
</body>
</html>
```

Luồng hoạt động:

1. Trình duyệt phân tích tài liệu, tạo host `<lesson-notice>` và nội dung Light DOM của nó.
2. `<template>` chứa sẵn CSS và cấu trúc hiển thị, nhưng chưa tự xuất hiện trên trang.
3. `customElements.define()` đăng ký tên custom element hợp lệ (có dấu gạch nối).
4. Khi custom element được nâng cấp, constructor gọi `attachShadow()` và clone template vào root.
5. `<slot name="heading">` nhận phần tử Light DOM có `slot="heading"`.
6. `<slot>` không tên nhận nội dung Light DOM mặc định, ở đây là `<p>`.
7. CSS bên trong root tạo kiểu cho khung, tiêu đề nội bộ và phần tử `<p>` được slot vào.

**Tính bền vững:** Nếu JavaScript không tải, các nút `<span>` và `<p>` vẫn là nội dung HTML thật trong Light DOM. Người đọc có thể đọc ý chính, dù không nhận được layout đặc biệt của component. Đây là lợi thế của việc đưa nội dung thiết yếu vào HTML ban đầu.

### Vì sao không dùng `innerHTML` với dữ liệu bên ngoài?

Nếu component nhận dữ liệu từ API hoặc người dùng, tránh ghép chuỗi chưa kiểm soát vào `root.innerHTML`. Chuỗi đó có thể bị phân tích thành markup ngoài ý muốn. Trong ví dụ này, markup tin cậy nằm trong template tĩnh, còn nội dung động được cung cấp qua Light DOM hoặc có thể chèn bằng `textContent`.

Template không tự làm sạch dữ liệu nguy hiểm; **nguồn nội dung và cách chèn** vẫn phải được xem xét.

## 7. Light DOM không tự chuyển vào shadow root

Từ ví dụ trên, cấu trúc trong document vẫn là:

```html
<lesson-notice>
  <span slot="heading">Lưu ý về danh sách</span>
  <p>...</p>
</lesson-notice>
```

Kiểm tra DOM:

```javascript
const host = document.querySelector("lesson-notice");

host.children.length;
// 2

host.querySelector('span[slot="heading"]') !== null;
// true

host.shadowRoot.querySelector(".panel") !== null;
// true

host.querySelector(".panel");
// null, vì .panel nằm trong shadow tree chứ không thuộc Light DOM.
```

**Slot không chuyển quyền sở hữu DOM.** Phần tử `<p>` vẫn có `parentNode` là host. Việc nó xuất hiện bên trong vùng hiển thị của `<section class="panel">` được quyết định bởi **phân phối slot**, không phải vì `appendChild` đã chuyển phần tử đó vào shadow root.

Đây là nguyên nhân người học đôi khi thấy kết quả khó hiểu: phần tử **xuất hiện** bên trong khung shadow nhưng vẫn có thể được chọn bằng `host.querySelector()`, vì nó nằm trong Light DOM.

## 8. `<slot>`: điểm nhận nội dung do trang cung cấp

`<slot>` là một vị trí được khai báo **trong shadow tree** để phân phối nội dung từ Light DOM của host.

Có hai kiểu thường gặp:

- **Named slot**: `<slot name="heading">` nhận phần tử Light DOM có `slot="heading"`.
- **Default slot**: `<slot>` không có tên nhận các nút Light DOM không có tên slot khác.

Ví dụ:

```html
<template id="card-template">
  <article>
    <header>
      <slot name="title">Chưa đặt tiêu đề</slot>
    </header>

    <div>
      <slot>Nội dung chưa được cung cấp.</slot>
    </div>
  </article>
</template>
```

Light DOM đưa vào:

```html
<lesson-card>
  <h2 slot="title">Shadow DOM</h2>
  <p>Shadow root giữ cấu trúc nội bộ của một thành phần.</p>
</lesson-card>
```

Trong component đã dùng template làm shadow tree, `<h2 slot="title">` được phân phối vào named slot, còn `<p>` vào default slot.

**Chú ý:** Phân phối slot chủ yếu xem xét các nút Light DOM là **con trực tiếp của shadow host**. Đặt một phần tử có `slot="title"` sâu trong một `<div>` con không làm nó tự trở thành con trực tiếp được gán cho named slot ở host.

Ví dụ cần cẩn trọng:

```html
<lesson-card>
  <div>
    <h2 slot="title">Tiêu đề bên trong div</h2>
  </div>
</lesson-card>
```

Ở đây, phần tử `<div>` là con trực tiếp của host và có thể được đưa vào default slot. `<h2>` nằm bên trong `<div>` **không trực tiếp được gán vào named slot title** chỉ bằng thuộc tính `slot` của nó.

## 9. Nội dung fallback của `<slot>`

Nội dung nằm **giữa thẻ `<slot>`** là nội dung dự phòng của slot khi không có nút được phân phối phù hợp.

```html
<slot name="heading">
  <strong>Tiêu đề mặc định</strong>
</slot>
```

Nếu host không cung cấp phần tử Light DOM mang `slot="heading"`, người dùng có thể thấy “Tiêu đề mặc định”. Nếu host có nội dung được gán, nội dung đó được dùng thay cho fallback.

Ví dụ:

```html
<lesson-card>
  <p>Nội dung chính của thẻ.</p>
</lesson-card>
```

Nếu shadow root có:

```html
<h2><slot name="title">Bài học chưa đặt tên</slot></h2>
<slot>Chưa có nội dung.</slot>
```

thì heading dùng fallback “Bài học chưa đặt tên”, còn đoạn văn được đưa vào default slot.

**Fallback của slot không phải là “nội dung dự phòng khi JavaScript lỗi” theo nghĩa đầy đủ.** Nó chỉ hoạt động khi **shadow tree và slot đã tồn tại** nhưng không có nội dung được gán. Nếu JavaScript tạo shadow root thất bại hoàn toàn, người dùng có thể chỉ thấy Light DOM của host, không thấy markup fallback nằm trong template chưa được clone.

Vì vậy, với thông tin trọng yếu, cần chủ động thiết kế Light DOM có thể tự đọc được hoặc một phương án server-rendered phù hợp.

## 10. Cây DOM thật và cây phẳng dùng để hiển thị

Một bài học về Shadow DOM cần phân biệt:

1. **Cây DOM của document**: host và những nút Light DOM của host.
2. **Shadow tree**: cấu trúc nằm dưới `ShadowRoot`.
3. **Flattened tree** (*cây phẳng/kết hợp để hiển thị*): cách trình duyệt xác định sự tham gia của các nút được slot vào cấu trúc hiển thị.

Sơ đồ:

```text
Document DOM                           Shadow tree
------------                           -----------
<lesson-card>                          #shadow-root
├── <h2 slot="title">A</h2>             └── <article>
└── <p>B</p>                                ├── <slot name="title">
                                           └── <slot>

                 Phân phối nội dung
                       |
                       v

Cấu trúc hiển thị khái niệm
<article>
  <h2>A</h2>
  <p>B</p>
</article>
```

Sơ đồ phía dưới chỉ diễn tả **kết quả phân phối**, không có nghĩa `<h2>` và `<p>` đã thay đổi `parentNode` thành `<article>`.

Một hệ quả thực tế: thứ tự và cách ghép nội dung nhìn thấy có thể khác với hình dung khi bạn chỉ xem Light DOM hoặc chỉ xem shadow tree. Vì vậy, kiểm tra **thứ tự đọc, focus và tên truy cập** trên giao diện cuối cùng là cần thiết, nhất là khi có nhiều slot.

Đừng dùng slot để xáo trộn thứ tự nội dung một cách khó hiểu. Nội dung cần diễn đạt ý nghĩa vẫn phải có thứ tự có thể hiểu được khi Shadow DOM chưa được gắn.

## 11. Truy vấn DOM không tự vượt qua ranh giới Shadow DOM

Ví dụ:

```html
<lesson-notice>
  <p>Nội dung Light DOM.</p>
</lesson-notice>
```

Giả sử component có shadow tree chứa:

```html
<section class="panel">
  <button class="close-button">Đóng</button>
  <slot></slot>
</section>
```

Ta có:

```javascript
const host = document.querySelector("lesson-notice");

// Chọn phần tử nội bộ từ document không đi vào shadow tree:
document.querySelector("lesson-notice .close-button");
// null, nếu .close-button chỉ có bên trong shadow root.

// Chọn phần tử thuộc Light DOM:
host.querySelector("p");
// <p>...</p>

// Chọn phần tử nội bộ qua root công khai:
host.shadowRoot.querySelector(".close-button");
// <button class="close-button">...</button>
```

Với `mode: "closed"`, `host.shadowRoot` trả `null`; đoạn truy vấn cuối không sử dụng được qua getter đó.

### `getRootNode()` và `ownerDocument`

`ownerDocument` nói nút thuộc **Document nào**, còn `getRootNode()` cho biết **gốc của cây hiện tại**:

```javascript
const inner = host.shadowRoot.querySelector(".close-button");

inner.ownerDocument === document;
// true

inner.getRootNode() === host.shadowRoot;
// true

inner.getRootNode({ composed: true }) === document;
// true nếu host kết nối với document
```

Bởi có ranh giới truy vấn, một thư viện chỉ gọi `document.querySelectorAll("button")` **không tự tìm thấy toàn bộ nút trong shadow trees**. Nếu cần kiểm thử/điều khiển một component, hãy cung cấp API hợp lý hoặc truy cập shadow root khi nó mở, thay vì giả định toàn bộ DOM là một cây chọn phẳng.

## 12. CSS scoping: điều gì bị giới hạn, điều gì vẫn đi qua?

Shadow DOM có cơ chế **đóng gói CSS**, nhưng không phải một bức tường tuyệt đối.

Giả sử stylesheet ngoài trang:

```css
h2 {
  color: red;
}

.panel {
  border: 10px solid red;
}
```

Nếu `<h2>` và `.panel` chỉ nằm **bên trong shadow tree**, các quy tắc chọn phần tử thông thường từ document **không tự đi vào** để khớp các phần tử nội bộ đó.

Ngược lại, CSS trong shadow root:

```html
<style>
  h2 {
    color: navy;
  }

  .panel {
    border: 1px solid #999;
  }
</style>
```

chủ yếu chọn các nút **trong shadow tree**, không tự tạo kiểu cho mọi `h2` khác trên trang.

Tuy nhiên vẫn có những cơ chế kết nối:

- Một số **thuộc tính CSS được kế thừa** như `color`, `font-family` có thể ảnh hưởng từ host vào shadow tree.
- **CSS custom properties** có thể được kế thừa qua ranh giới và được component sử dụng.
- CSS ngoài trang có thể tạo kiểu cho **host** và các phần tử **Light DOM**.
- CSS trong shadow tree có thể tạo kiểu có kiểm soát cho phần tử được slot vào bằng `::slotted()`.
- Component có thể công khai các phần tử nội bộ để trang tạo kiểu bằng `::part()`.

Hãy nhớ: **“CSS không xuyên vào shadow tree bằng selector thông thường”** khác với **“mọi tính chất CSS hoàn toàn tách biệt”**.

## 13. `:host` và `:host(...)` tạo kiểu cho phần tử chủ

Trong stylesheet của shadow root, `:host` chọn **shadow host** — phần tử nằm trong document mà root được gắn vào.

Ví dụ:

```html
<style>
  :host {
    display: block;
    border: 1px solid #aaa;
    padding: 1rem;
  }

  :host([tone="warning"]) {
    border-color: #9a6200;
    background-color: #fff5da;
  }

  :host([hidden]) {
    display: none;
  }
</style>
```

Nếu tài liệu có:

```html
<lesson-notice tone="warning">
  <p>Nội dung quan trọng.</p>
</lesson-notice>
```

thì `:host([tone="warning"])` có thể tạo kiểu khác cho host đó.

Tại sao dùng `:host` thay vì selector tên custom element bên trong shadow stylesheet? Vì `:host` là cơ chế CSS dành riêng cho việc diễn đạt **phần tử đang sở hữu shadow root**.

### Lưu ý về `hidden`

Custom element có `display: block` trong CSS nội bộ có thể tạo xung đột với kỳ vọng ẩn phần tử khi host có `hidden`. Quy tắc `:host([hidden]) { display: none; }` giúp thiết kế rõ ràng khi component cho phép ẩn theo thuộc tính này. Cần kiểm tra hành vi tương ứng trong stylesheet thực tế, tránh áp dụng vô tình một quy tắc display làm nội dung ẩn xuất hiện.

Không dùng thuộc tính `tone` hoặc class CSS để tạo **ngữ nghĩa** cho nội dung quan trọng: thay đổi màu không thể thay một đoạn thông báo cảnh báo bằng chữ.

## 14. CSS custom properties làm “điểm mở” để đổi giao diện

Component có thể định nghĩa một giá trị tùy biến thông qua `var()`:

```html
<template id="tile-template">
  <style>
    :host {
      display: block;
    }

    .tile {
      background: var(--tile-bg, #eef4ff);
      border: 1px solid var(--tile-border, #7b8798);
      border-radius: 0.5rem;
      padding: 1rem;
    }
  </style>

  <section class="tile">
    <slot></slot>
  </section>
</template>
```

Trang chủ có thể khai báo custom properties trên host:

```css
lesson-tile {
  --tile-bg: #fff9e5;
  --tile-border: #b88b20;
}
```

Khi `lesson-tile` được nâng cấp và clone template vào shadow root, các giá trị custom properties có thể **được kế thừa vào shadow tree** và dùng để tính màu nền/đường viền.

Ưu điểm:

- Trang đổi giao diện thông qua **API CSS mà component chủ động công bố**.
- Trang không cần truy cập tới lớp `.tile` nội bộ để chỉnh từng thuộc tính.
- Component có giá trị mặc định nên vẫn hiển thị hợp lý nếu trang không cung cấp biến.

Nhược điểm: biến CSS chỉ là hợp đồng tạo kiểu. Nếu không đặt tên/ghi tài liệu rõ, tên `--tile-bg` có thể bị đổi khiến người dùng component mất tùy chỉnh. Nên coi các biến được công bố là một phần API thiết kế và bảo trì cẩn thận.

## 15. `::slotted()` tạo kiểu cho nội dung được phân phối vào slot

Nội dung Light DOM không bị chuyển vào shadow tree. Vì thế, selector bình thường trong shadow stylesheet **không tự truy cập mọi phần tử Light DOM**. CSS cung cấp `::slotted()` để tạo kiểu có giới hạn cho **phần tử được phân phối trực tiếp** vào slot.

Ví dụ trong shadow template:

```html
<style>
  ::slotted(p) {
    margin-block: 0.5rem;
    line-height: 1.5;
  }

  ::slotted([slot="heading"]) {
    font-weight: 700;
  }
</style>

<h2><slot name="heading">Ghi chú</slot></h2>
<slot></slot>
```

Với Light DOM:

```html
<lesson-notice>
  <span slot="heading">Lưu ý</span>
  <p>Đoạn văn được đưa vào default slot.</p>
</lesson-notice>
```

`::slotted(p)` khớp phần tử `<p>` được gán trực tiếp vào slot, còn `::slotted([slot="heading"])` khớp phần tử `<span>` mang tên slot tương ứng.

**Giới hạn quan trọng:** `::slotted()` không phải selector xuyên Shadow DOM hoặc xuyên vào **mọi hậu duệ** của phần tử được slot.

Ví dụ:

```html
<lesson-notice>
  <div>
    <p>Đoạn nằm sâu bên trong div.</p>
  </div>
</lesson-notice>
```

Nếu `<div>` là phần tử được gán trực tiếp vào default slot, `::slotted(p)` **không tự khớp `<p>` ở bên trong div**. Trang bên ngoài vẫn có thể tạo kiểu cho `<p>` đó bằng CSS Light DOM của mình.

Không cố viết selector kiểu `::slotted(div p)` rồi kỳ vọng nó chọn hậu duệ sâu: phạm vi selector được hỗ trợ bởi pseudo-element này có giới hạn theo mô hình Shadow DOM.

## 16. `::part()`: công khai một phần tử nội bộ cho CSS bên ngoài

Khi người sử dụng component cần điều chỉnh một phần nội bộ cụ thể, tác giả có thể **công khai part**.

Shadow markup:

```html
<section class="panel" part="container">
  <h2 part="title"><slot name="heading">Ghi chú</slot></h2>
  <slot></slot>
</section>
```

CSS ngoài trang:

```css
lesson-notice::part(container) {
  border-radius: 1rem;
}

lesson-notice::part(title) {
  color: #075985;
}
```

Giải thích:

- `part="container"` và `part="title"` là những tên mà component chủ động công bố.
- Trang dùng `::part(container)` hoặc `::part(title)` để tạo kiểu các phần tử tương ứng.
- Trang **không** được quyền chọn tùy ý mọi chi tiết bên trong chỉ bằng CSS selector thông thường.
- Thay tên part trong một phiên bản mới có thể là thay đổi API tạo kiểu đối với người dùng component.

Khác biệt:

| Cơ chế | Mục tiêu |
| --- | --- |
| `:host` | Component tạo kiểu cho **host** từ stylesheet bên trong. |
| `::slotted()` | Component tạo kiểu có giới hạn cho **phần tử Light DOM được slot**. |
| `::part()` | Trang bên ngoài tạo kiểu cho **phần tử nội bộ mà component đã công khai**. |
| `--custom-property` | Truyền **giá trị tạo kiểu** qua cơ chế kế thừa CSS. |

Đừng dùng `::part()` để mô phỏng truy cập DOM hay tự động tạo khả năng tương tác: nó là API CSS, không thay thế sự kiện hoặc phương thức của component.

## 17. `slotchange` và API đọc các nút được gán

Nội dung Light DOM có thể thay đổi khi ứng dụng cập nhật trang. `<slot>` cung cấp sự kiện `slotchange` khi **tập nút được gán cho slot thay đổi**.

Ví dụ:

```javascript
const host = document.querySelector("lesson-notice");
const root = host.shadowRoot;
const headingSlot = root.querySelector('slot[name="heading"]');

headingSlot.addEventListener("slotchange", () => {
  const assigned = headingSlot.assignedElements();

  console.log(
    "Số phần tử được gán cho slot heading:",
    assigned.length
  );
});
```

Những API liên quan:

- `slot.assignedNodes()`: lấy các nút được gán trực tiếp, có thể gồm text node.
- `slot.assignedElements()`: chỉ lấy phần tử được gán.
- Tham số `{ flatten: true }` có thể hữu ích khi xét các slot lồng nhau theo quy tắc phân phối.

Ví dụ:

```javascript
const nodes = headingSlot.assignedNodes();
const elements = headingSlot.assignedElements({ flatten: true });

console.log(nodes, elements);
```

**Không suy luận rằng `slotchange` phát sinh mỗi khi text bên trong một phần tử đã được gán thay đổi.** Nó phản ánh thay đổi phân phối nút vào slot; sửa `textContent` của một hậu duệ không nhất thiết làm thay đổi tập nút được gán.

Nếu component muốn theo dõi dữ liệu bên trong phần tử slotted, cần thiết kế quan sát phù hợp, chẳng hạn sự kiện ứng dụng hoặc `MutationObserver` trong phạm vi và mục đích rõ ràng. Đừng cài đặt observer liên tục cho mọi node nếu không cần thiết.

## 18. Sự kiện đi qua ranh giới: bubbling, composed và retargeting

Shadow DOM không chặn mọi sự kiện. Một sự kiện có thể được xử lý bên trong shadow tree và, tùy đặc tính, **đi qua ranh giới tới host rồi lên document**.

Ba ý cần phân biệt:

1. **`bubbles`**: sự kiện có nổi bọt qua các nút theo đường truyền thích hợp không.
2. **`composed`**: sự kiện có được phép vượt ranh giới shadow root không.
3. **Retargeting**: khi listener ở bên ngoài quan sát sự kiện bắt đầu từ bên trong, `event.target` có thể được điều chỉnh thành **host**, tránh phơi bày chi tiết nội bộ qua target thông thường.

Ví dụ component có button nội bộ:

```javascript
const host = document.querySelector("lesson-notice");
const root = host.shadowRoot;

const innerButton = document.createElement("button");
innerButton.type = "button";
innerButton.textContent = "Bấm bên trong";
root.append(innerButton);

innerButton.addEventListener("click", (event) => {
  console.log("Bên trong:", event.target === innerButton);
  // true
});

host.addEventListener("click", (event) => {
  console.log("Bên ngoài:", event.target === host);
  // Thường true do retargeting với click từ nút nội bộ.
});
```

Sự kiện `click` do trình duyệt phát sinh thuộc nhóm sự kiện UI có thể đi qua ranh giới khi phù hợp. Listener ở host có thể nhận sự kiện, nhưng `event.target` ở bên ngoài không nhất thiết là nút nội bộ ban đầu.

### CustomEvent mặc định không tự vượt ranh giới

Nếu component muốn phát một sự kiện công khai cho trang sử dụng:

```javascript
const event = new CustomEvent("lesson-select", {
  bubbles: true,
  composed: true,
  detail: {
    lessonId: "html-001"
  }
});

this.dispatchEvent(event);
```

Ví dụ này minh họa việc **component phát sự kiện từ phần tử hiện tại**. Khi một sự kiện được dispatch bên trong shadow tree và muốn đi ra ngoài, thường cần cả `bubbles: true` và `composed: true` nếu bên ngoài lắng nghe qua cơ chế nổi bọt. Mặc định của `CustomEvent` là `bubbles: false` và `composed: false`.

Không đưa thông tin nhạy cảm vào `event.detail` của sự kiện công khai. Ranh giới Shadow DOM không thay thế các nguyên tắc bảo vệ dữ liệu.

## 19. `composedPath()` và giới hạn quan sát đường đi sự kiện

`event.composedPath()` có thể cung cấp **danh sách các nút trên đường truyền sự kiện**, hữu ích khi gỡ lỗi một click trong Web Component.

Ví dụ:

```javascript
document.addEventListener("click", (event) => {
  console.log(event.target);
  console.log(event.composedPath());
});
```

Nếu click bắt đầu từ một nút **trong shadow root mở**, đường đi của một sự kiện composed có thể cho thấy các phần tử nội bộ, shadow root và host.

Nhưng có giới hạn:

- `event.target` ở bên ngoài có thể bị **retarget** thành host.
- Với **closed shadow root**, các chi tiết nội bộ không nhất thiết xuất hiện trong composed path mà listener bên ngoài nhận được.
- Một sự kiện có `composed: false` không được phép vượt ranh giới như sự kiện composed, nên document listener thường không nhận nó qua đường truyền đó.
- `composedPath()` chỉ mô tả đường sự kiện, không phải API cho phép tùy tiện truy vấn mọi nội dung nội bộ của mọi shadow tree.

**Không dùng `composedPath()` làm lối đi vòng để phụ thuộc vào cấu trúc nội bộ của một component bên thứ ba.** Nếu thành phần công khai sự kiện `lesson-select`, trang nên dùng sự kiện và dữ liệu được công bố đó thay vì tìm nút private trong path.

## 20. Focus, bàn phím và `delegatesFocus`

Shadow DOM ảnh hưởng đến cách chương trình và người dùng tương tác với focus. Một component có thể chứa `<button>`, `<input>` hoặc những phần tử có thể focus khác bên trong shadow tree.

Ví dụ đơn giản:

```html
<lesson-search></lesson-search>
```

Giả sử khi được nâng cấp, shadow tree có:

```html
<label for="query">Tìm bài học</label>
<input id="query" type="search">
<button type="button">Tìm</button>
```

Người dùng cần có khả năng:

- Dùng Tab để đi tới các điều khiển có thể focus.
- Nhìn thấy dấu hiệu focus rõ ràng.
- Được trình đọc màn hình công bố nhãn, vai trò và trạng thái của input/button.
- Không bị mắc kẹt trong component khi bấm Tab/Shift+Tab.
- Quay lại nội dung chính theo thứ tự đọc hợp lý.

### `delegatesFocus` là tùy chọn, không phải cơ chế thay nhãn

Khi tạo shadow root:

```javascript
const root = host.attachShadow({
  mode: "open",
  delegatesFocus: true
});
```

`delegatesFocus` ảnh hưởng đến cách focus được chuyển đến phần tử thích hợp bên trong shadow root trong một số tương tác và lời gọi focus theo quy tắc trình duyệt. Nó **không tự làm mọi input có label**, không biến host thành một widget ARIA đầy đủ và không bảo đảm thứ tự Tab giống hệt trên mọi nền tảng.

Vì vậy, khi thiết kế component có input:

1. Đặt nhãn đúng cho input.
2. Bảo đảm điều khiển focus được bằng bàn phím.
3. Giữ thứ tự hợp lý so với nội dung Light DOM được slot.
4. Kiểm tra hành vi focus trên trình duyệt và công nghệ hỗ trợ mục tiêu.
5. Chỉ dùng `delegatesFocus` khi đã hiểu hành vi mong muốn.

Không cố tự “giữ focus” trong một thành phần thông thường như thể nó luôn là modal dialog. Focus trap chỉ phù hợp trong những ngữ cảnh có yêu cầu tương tác tương ứng.

## 21. Ngữ nghĩa và khả năng tiếp cận qua Shadow DOM

**Shadow DOM không tự loại bỏ ý nghĩa HTML.** Một nút `<button>` trong shadow root vẫn là nút có vai trò và hành vi cơ bản; một `<h2>` vẫn là heading; `<label>` và `<input>` có thể liên kết trong cùng phạm vi thích hợp.

Ví dụ shadow markup:

```html
<section class="notice" aria-labelledby="notice-heading">
  <h2 id="notice-heading">Lưu ý về HTML</h2>
  <p>Liên kết cần có tên dễ hiểu.</p>
  <button type="button">Đóng</button>
</section>
```

Nếu các phần tử này cùng nằm **trong một shadow root**, `aria-labelledby="notice-heading"` có mục tiêu rõ ràng trong cùng cây. Trình duyệt và công nghệ hỗ trợ có thể đưa ngữ nghĩa đó vào cây truy cập.

### ID và ARIA không nên được tham chiếu xuyên ranh giới tùy tiện

Một lỗi dễ mắc là đặt `id="title"` trong Light DOM rồi viết `aria-labelledby="title"` ở một phần tử nội bộ shadow tree, hoặc làm ngược lại, và giả định thuật toán tham chiếu ID luôn tìm xuyên mọi shadow boundary.

Trong thực tế, **tham chiếu ID, cách tính tên truy cập và giới hạn cây có những quy tắc riêng**; không nên dùng chuỗi ID xuyên shadow root như thể mọi thứ ở cùng một Document DOM phẳng. Khi thiết kế thành phần dễ tiếp cận:

- Ưu tiên nhãn và mô tả **trong cùng phạm vi cây** khi có thể.
- Dùng slot, nội dung văn bản hiển thị, thuộc tính/API công khai hoặc kỹ thuật được hỗ trợ để đưa tên phù hợp vào cấu trúc.
- Kiểm thử với trình duyệt và công nghệ hỗ trợ thực tế, đặc biệt khi một phần nội dung nằm trong Light DOM và một phần trong shadow tree.
- Tránh tạo các nhãn trùng lặp gây thông báo dài hoặc khó hiểu.
- Giữ nội dung quan trọng có thể đọc được dù JavaScript chưa chạy.

Ví dụ component có heading do trang cung cấp qua slot:

```html
<lesson-notice>
  <span slot="heading">Ghi nhớ khi tạo liên kết</span>
  <p>Văn bản liên kết phải mô tả đích đến.</p>
</lesson-notice>
```

Shadow template đặt slot vào một heading thật:

```html
<h2><slot name="heading">Ghi nhớ</slot></h2>
<slot></slot>
```

Mô hình này giúp nội dung heading được cung cấp bởi trang nhưng **cấu trúc heading khi component hoạt động** do shadow tree tạo. Cần kiểm tra thứ tự heading phù hợp với trang; không tự chèn nhiều `h1` chỉ vì mỗi component là một thành phần độc lập.

## 22. Biểu mẫu: input trong shadow root và form bên ngoài

Một component hiển thị ô nhập không nhất thiết tự trở thành một điều khiển được submit cùng form bên ngoài.

Ví dụ:

```html
<form action="/tim-kiem" method="get">
  <lesson-search></lesson-search>
  <button type="submit">Tìm kiếm</button>
</form>
```

Giả sử `<lesson-search>` tạo `<input name="q">` **bên trong shadow root**. Đừng mặc định input nội bộ đó sẽ được đưa vào FormData của **form nằm ở Light DOM bên ngoài** giống một input con DOM trực tiếp.

Điều cần phân biệt:

- Input **trong Light DOM** bên trong form có các quy tắc liên kết form thông thường, kể cả khi nó được phân phối vào slot.
- Input nằm **trong shadow tree** có ranh giới riêng, không tự vượt qua ranh giới để trở thành điều khiển thuộc form bên ngoài chỉ bởi vị trí nhìn thấy.
- Một **form-associated custom element** có thể được thiết kế để tích hợp vào biểu mẫu bằng `ElementInternals` và các API/thuộc tính liên quan; đó là chủ đề nâng cao và cần hỗ trợ, xác thực, tên/giá trị và khả năng truy cập đúng.
- Cách đơn giản khác là đặt input cần submit trong Light DOM của form và để component chỉ phụ trách hiển thị/phân phối nội dung phù hợp.

Một form kiểm thử dễ đọc:

```html
<form id="form-demo" action="/tim-kiem" method="get">
  <lesson-field>
    <label for="tu-khoa">Từ khóa</label>
    <input id="tu-khoa" name="q" type="search">
  </lesson-field>

  <button type="submit">Tìm</button>
</form>
```

Nếu `<lesson-field>` phân phối hai nút Light DOM trên qua slot, input vẫn là một phần tử nằm trong cây tài liệu của form. Khi thiết kế component thực, phải kiểm tra DOM kết quả và `new FormData(form)` để chắc chắn giá trị được gửi như dự định.

**Không dùng Shadow DOM để che giấu logic xác thực.** Máy chủ vẫn phải kiểm tra dữ liệu, quyền và các quy tắc nghiệp vụ; một form hiển thị đẹp không bảo đảm dữ liệu gửi đi đúng hoặc an toàn.

## 23. Declarative Shadow DOM và nội dung HTML từ máy chủ

Ngoài `attachShadow()` từ JavaScript, các trình duyệt hỗ trợ có thể xử lý **Declarative Shadow DOM** qua thuộc tính `shadowrootmode` trên `<template>` trong quá trình phân tích HTML.

Ví dụ:

```html
<lesson-notice>
  <template shadowrootmode="open">
    <style>
      :host {
        display: block;
      }

      .panel {
        padding: 1rem;
        border: 1px solid #888;
      }
    </style>

    <section class="panel" role="note">
      <h2><slot name="heading">Ghi chú</slot></h2>
      <slot></slot>
    </section>
  </template>

  <span slot="heading">Lưu ý khi tạo biểu mẫu</span>
  <p>Luôn liên kết label với điều khiển phù hợp.</p>
</lesson-notice>
```

Trong môi trường hỗ trợ Declarative Shadow DOM, trình phân tích HTML có thể tạo shadow root cho `<lesson-notice>` và sử dụng nội dung template như shadow tree **mà không cần chạy đoạn script gọi `attachShadow()`**.

Điểm cần chú ý:

1. Thuộc tính cần viết là `shadowrootmode="open"` hoặc `"closed"` theo đặc tả, không phải `mode="open"` của `attachShadow()`.
2. Đây là **cơ chế xử lý của HTML parser**; không phải mọi `template` được chèn bằng thao tác DOM động đều tự trở thành declarative shadow root.
3. Trên môi trường không hỗ trợ, template có thể vẫn là template không hiển thị, còn Light DOM hiển thị theo cơ chế thông thường; cần có nội dung dự phòng.
4. Nếu có script “hydrate” component đã được render declaratively, **không gọi `attachShadow()` vô điều kiện** rồi phá hoặc thay thế nội dung root sẵn có.
5. Declarative Shadow DOM giúp nội dung cấu trúc có thể được truyền từ máy chủ, nhưng **không tự cung cấp hành vi tương tác tùy biến** như xử lý nhấn nút hay gửi API.

### Khi muốn nâng cấp thêm JavaScript

Một custom element có thể kiểm tra root mở đã tồn tại rồi chỉ bổ sung hành vi:

```javascript
class LessonNotice extends HTMLElement {
  constructor() {
    super();

    // Với declarative open shadow root đã có,
    // không tạo thêm root/không clone lại layout một cách mù quáng.
    const root = this.shadowRoot;

    if (root) {
      // Có thể đăng ký hành vi phù hợp sau khi DOM sẵn sàng.
      // Không đụng đến nội dung nếu chưa cần.
    }
  }
}

customElements.define("lesson-notice", LessonNotice);
```

Đây là ví dụ về **nguyên tắc kiểm tra trước khi nâng cấp**, không phải bản cài đặt hoàn chỉnh một thành phần tương tác. Khi cần hỗ trợ cả root declarative lẫn client-side, nên thiết kế vòng đời khởi tạo riêng, tránh attach/clone hai lần hoặc mất nội dung từ server.

## 24. Tính bền vững khi tải chậm hoặc không có JavaScript

Ngữ cảnh của module **WEB_HTML** đòi hỏi trang vẫn hữu ích khi tải tài nguyên gặp lỗi. Với Web Components, điều đó cần được thiết kế ngay từ HTML.

So sánh hai mô hình:

### Mô hình A — Nội dung chỉ được tạo trong JavaScript

```html
<lesson-notice></lesson-notice>

<script src="/components/lesson-notice.js"></script>
```

Nếu script lỗi hoặc tải quá chậm, host có thể rỗng. Người học **không đọc được nội dung chính**.

### Mô hình B — Nội dung quan trọng đã có trong Light DOM

```html
<lesson-notice>
  <strong slot="heading">Lưu ý khi học HTML</strong>
  <p>Luôn khai báo ngôn ngữ tài liệu khi phù hợp.</p>
  <p>
    <a href="/huong-dan/html-co-ban">
      Đọc hướng dẫn HTML cơ bản
    </a>.
  </p>
</lesson-notice>
```

Nếu component chưa được nâng cấp, nội dung văn bản và liên kết **vẫn tồn tại trong HTML của trang**. Khi JavaScript hoạt động, component có thể đưa chúng vào slot và tạo kiểu nhất quán.

### Mô hình C — Cấu trúc từ máy chủ

Declarative Shadow DOM có thể đưa layout shadow vào HTML được phân tích, nhưng vẫn cần:

- Kiểm tra trình duyệt có hỗ trợ không.
- Thiết kế Light DOM đủ ý nghĩa nếu template không được áp dụng.
- Không giấu nội dung thiết yếu chỉ trong script hoặc chỉ tải sau một API không có phương án lỗi.
- Bảo đảm nút có hành vi nghiệp vụ quan trọng vẫn có **form/link thật** khi JavaScript không chạy.

**Progressive enhancement** không có nghĩa mọi component phải hoạt động y hệt khi JavaScript bị tắt. Nó có nghĩa chức năng/nội dung thiết yếu có **đường dùng được** thay vì biến mất hoàn toàn.

## 25. Shadow DOM không phải ranh giới bảo mật, sandbox hay iframe

Một số ngộ nhận thường gặp:

| Ngộ nhận | Vì sao không đúng |
| --- | --- |
| `mode: "closed"` giấu bí mật khỏi mọi JavaScript của trang. | Getter `shadowRoot` không công khai root, nhưng đây không phải cơ chế bảo mật/sandbox. |
| CSS trong shadow tree hoàn toàn độc lập với mọi giá trị bên ngoài. | Thuộc tính kế thừa và CSS custom properties vẫn có thể ảnh hưởng. |
| Tất cả sự kiện đều bị giữ trong shadow root. | Nhiều sự kiện UI composed có thể đi ra ngoài; sự kiện có thể bị retarget. |
| Nội dung slotted đã chuyển vào shadow root. | Các nút vẫn thuộc Light DOM, chỉ được phân phối để hiển thị. |
| Shadow DOM tự làm HTML an toàn trước XSS. | Cách chèn dữ liệu, quyền script và xử lý nguồn không đáng tin vẫn là vấn đề bảo mật. |
| Custom element tự trở thành trường biểu mẫu. | Muốn tham gia form cần cấu trúc hoặc API phù hợp. |
| Shadow DOM tương đương iframe. | Không tạo browsing context, origin hoặc sandbox riêng như một iframe được cấu hình. |

Nếu cần **cô lập nội dung không tin cậy**, phải dùng kiến trúc bảo mật phù hợp, ví dụ xử lý/escape dữ liệu và khi cần một iframe có sandbox/chính sách origin thích hợp, thay vì coi Shadow DOM là hàng rào bảo vệ.

Nếu dùng thư viện hoặc custom element từ bên thứ ba, đánh giá quyền truy cập và rủi ro của **mã JavaScript thực thi**, không chỉ xem nó dùng open hay closed shadow root.

## 26. Kiểm thử và gỡ lỗi trong DevTools

Một quy trình kiểm thử Shadow DOM nên kiểm tra cả **cấu trúc DOM thực** lẫn **trải nghiệm cuối cùng**.

### Kiểm tra cây DOM

Với component `<lesson-notice>` đã hoạt động:

```javascript
const host = document.querySelector("lesson-notice");
const root = host.shadowRoot;

console.log(host.children);
console.log(root.querySelector(".panel"));
console.log(host.getRootNode());
console.log(root.getRootNode());
```

Kỳ vọng:

- `host.children` cho biết các phần tử con Light DOM của host.
- `root.querySelector(".panel")` chọn khung nội bộ nếu template có khung đó.
- `host.getRootNode()` thường là `document` khi host kết nối với tài liệu.
- `root.getRootNode()` trả về shadow root tương ứng.

### Kiểm tra slot

```javascript
const slot = root.querySelector('slot[name="heading"]');

console.log(slot.assignedElements());
console.log(slot.assignedNodes({ flatten: true }));
```

Quan sát thuộc tính `slot` của phần tử Light DOM. Nếu nội dung không xuất hiện ở vị trí mong muốn, kiểm tra **tên slot khớp nhau**, phần tử có phải con trực tiếp của host và root đã được gắn đúng không.

### Kiểm tra CSS

- Quy tắc ngoài trang có vô tình chỉnh host hoặc Light DOM không?
- Quy tắc bên trong root có đang được áp dụng cho nút nội bộ không?
- CSS custom properties có được kế thừa/ghi đè như mong muốn không?
- `::slotted()` có đang cố chọn phần tử hậu duệ sâu không?
- `::part()` có tên trùng với `part` thực tế của component không?

### Kiểm tra bàn phím, trình đọc màn hình và lỗi tải

- Dùng Tab/Shift+Tab qua những input, button và liên kết.
- Kiểm tra focus khi component được gắn, gỡ hoặc nội dung slot thay đổi.
- Kiểm tra tên truy cập của thành phần và nhãn các input nội bộ.
- Tắt JavaScript: nội dung thiết yếu còn đọc được không?
- Chặn tệp script của component: trang có còn thông tin hoặc đường thao tác thay thế?
- Thu nhỏ viewport, tăng cỡ chữ và thử thiết bị cảm ứng.
- Nếu component phát sự kiện công khai, listener bên ngoài có nhận đúng dữ liệu và không dựa vào cấu trúc private không?

Không kết luận khả năng tiếp cận chỉ từ việc DevTools hiện `#shadow-root (open)`. Ngữ nghĩa, thứ tự và hành vi tương tác cần kiểm tra ở giao diện cuối cùng.

## 27. Lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Gọi `document.querySelector(".panel")` để tìm phần tử chỉ nằm trong shadow root. | Kết quả `null`, script không tìm thấy node. | Truy vấn qua root mở hoặc dùng API công khai của component. |
| Dùng `mode: "closed"` như công cụ bảo vệ mật khẩu hoặc token. | Không tạo cơ chế bảo mật thực sự. | Không đưa bí mật vào DOM/client; kiểm soát bằng kiến trúc bảo mật. |
| Viết CSS ngoài trang `.panel` và mong nó chọn phần tử nội bộ shadow root. | Selector không tự xuyên ranh giới. | Dùng CSS nội bộ, custom properties hoặc `::part()` được công bố. |
| Nhầm `<slot>` với thao tác di chuyển Light DOM vào shadow root. | Đọc sai `parentNode` hoặc xử lý DOM sai. | Hiểu phân phối slot và cây phẳng dùng để hiển thị. |
| Đặt `slot="heading"` trên phần tử lồng sâu nhưng mong named slot nhận trực tiếp. | Slot không nhận nút như ý định. | Đặt phần tử cần gán làm con trực tiếp của host hoặc thiết kế slot phù hợp. |
| Cố chọn hậu duệ sâu bằng `::slotted(div p)`. | Không tuân theo phạm vi của `::slotted()`. | Tạo kiểu trực tiếp cho slotted element hoặc công bố API cấu trúc rõ ràng. |
| Chỉ có nội dung trong template/JS, Light DOM rỗng. | Không có nội dung chính khi script lỗi. | Đưa thông tin thiết yếu vào HTML, tạo fallback. |
| Tin rằng `CustomEvent` mặc định nổi bọt và đi qua shadow root. | Listener bên ngoài có thể không nhận sự kiện. | Dùng `bubbles: true` và `composed: true` khi thật sự cần. |
| Từ bên ngoài dựa vào `event.target` là nút private trong shadow tree. | Retargeting làm target có thể là host. | Công bố sự kiện có `detail` phù hợp. |
| Tham chiếu ARIA ID xuyên shadow root theo giả định mọi ID cùng phạm vi. | Có thể mất tên/mô tả truy cập. | Thiết kế trong cùng cây/qua slot và kiểm thử AT. |
| Tin rằng input nội bộ shadow root tự nằm trong FormData của form ngoài. | Form gửi thiếu giá trị. | Dùng Light DOM input hoặc form-associated custom elements đúng cách. |
| Gọi `attachShadow()` vô điều kiện trên host đã có declarative root. | Có thể phá cấu trúc server-rendered hoặc tạo lỗi. | Kiểm tra root/vòng đời trước khi hydrate. |
| Cho rằng `shadowrootmode` trong mọi template chèn động sẽ tạo root. | Kỳ vọng sai với cách parser xử lý HTML. | Hiểu và thử cơ chế declarative parsing, dùng API nếu cần. |
| Dùng quá nhiều slot để thay đổi hoàn toàn thứ tự đọc. | DOM và thứ tự hiển thị có thể gây khó hiểu. | Giữ cấu trúc nội dung hợp lý, kiểm tra bàn phím/AT. |
| Tạo phần tử bằng `innerHTML` từ dữ liệu không tin cậy. | Rủi ro chèn markup không mong muốn/XSS. | Dùng API DOM, `textContent` và xử lý an toàn. |
| Dùng Shadow DOM cho mọi đoạn văn đơn giản. | Tăng độ phức tạp mà không có lợi ích. | Chỉ dùng khi cần đóng gói cấu trúc và API tái sử dụng. |

## 28. Bài thực hành: phân biệt cây và ranh giới

Giả sử bạn xây dựng hệ thống ghi chú nhỏ cho website học **WEB_HTML**. Mỗi thông báo cần một tiêu đề và một đoạn nội dung. HTML được cung cấp như sau:

```html
<lesson-note>
  <span slot="heading">Lưu ý về liên kết</span>
  <p>Liên kết nên có văn bản mô tả đích.</p>
</lesson-note>
```

Component có shadow template:

```html
<section class="panel" part="container">
  <h2><slot name="heading">Ghi chú</slot></h2>
  <slot></slot>
</section>
```

Giả định component đã gắn **open shadow root** chứa template, và không có các phần tử ngoài khác trùng selector.

**Bài A — Xác định cây:** `<lesson-note>` thuộc cây nào? `<span slot="heading">` là Light DOM hay shadow DOM? `<section class="panel">` thuộc cây nào?

**Bài B — Truy vấn:** Với biến `host = document.querySelector("lesson-note")`, kết quả mong đợi của `host.querySelector(".panel")` và `host.shadowRoot.querySelector(".panel")` khác nhau thế nào? Vì sao?

**Bài C — Slot:** Nếu xóa `slot="heading"` khỏi `<span>`, nội dung sẽ được phân phối vào named slot hay default slot? Heading fallback sẽ ra sao?

**Bài D — CSS:** Viết CSS bên trong shadow root để host có `display: block` và khung `.panel` có đường viền. Viết CSS bên ngoài để đặt `border-radius` cho phần tử `part="container"`.

**Bài E — Sự kiện:** Component tạo một nút bên trong shadow root. Khi người dùng click nút, listener trên host quan sát `event.target` có nhất thiết là nút gốc bên trong không? Giải thích retargeting và nêu cách công bố sự kiện nghiệp vụ riêng.

**Bài F — Closed mode:** Nếu component dùng `mode: "closed"`, `host.shadowRoot` cho kết quả gì? Có thể coi nội dung bên trong đã được bảo mật tuyệt đối không?

**Bài G — Form:** Một input `name="q"` nằm trong shadow root của `<lesson-search>`, còn form ở Light DOM bao ngoài. Có thể mặc định giá trị input được gửi cùng form ngoài hay không? Đề xuất thiết kế an toàn hơn.

**Bài H — Mất JavaScript:** Nếu `<lesson-note>` không được nâng cấp vì script lỗi, người học còn đọc được tiêu đề và đoạn văn trong ví dụ không? Điều kiện nào khiến một component khác mất sạch nội dung?

**Bài I — Declarative Shadow DOM:** Viết khung mã có `<template shadowrootmode="open">`, một slot và nội dung Light DOM. Nêu hạn chế quan trọng khi trình duyệt không hỗ trợ cơ chế declarative.

### Đáp án tự đối chiếu

**Bài A:** `<lesson-note>` là **shadow host** nằm trong Document DOM. `<span slot="heading">` vẫn là **Light DOM** — con của host. `<section class="panel">` là phần tử nằm **trong shadow tree**.

**Bài B:**

```javascript
const host = document.querySelector("lesson-note");

host.querySelector(".panel");
// null

host.shadowRoot.querySelector(".panel");
// <section class="panel" part="container">...</section>
```

`host.querySelector()` duyệt nội dung Light DOM thông thường của host; `host.shadowRoot.querySelector()` duyệt shadow tree của root mở.

**Bài C:** Khi bỏ thuộc tính `slot="heading"`, `<span>` trở thành nội dung không gán tên, nên có thể được phân phối vào **default slot**. Named slot `heading` không còn nút phù hợp và dùng fallback “Ghi chú” trong `<h2>`. Do đó từ “Lưu ý về liên kết” có thể xuất hiện ở vùng nội dung thay vì trong heading.

**Bài D:**

```css
/* Bên trong shadow stylesheet */
:host {
  display: block;
}

.panel {
  border: 1px solid #777;
}

/* Bên ngoài document stylesheet */
lesson-note::part(container) {
  border-radius: 0.75rem;
}
```

`::part(container)` chỉ tác động tới phần tử nội bộ được công khai bằng `part="container"`.

**Bài E:** Không. Khi click từ nút nội bộ đi qua shadow boundary, listener ngoài thường thấy `event.target` được **retarget** thành host. Component có thể phát một `CustomEvent("note-action", { bubbles: true, composed: true, detail: { action: "open" } })` từ nội bộ khi cần công khai hành động. Bên ngoài nghe tên sự kiện và dữ liệu được định nghĩa, không truy cập cấu trúc private.

**Bài F:** Với `mode: "closed"`, `host.shadowRoot` trả `null`. Đây là **hạn chế truy cập API thông thường**, không phải sandbox hay bảo mật tuyệt đối; không lưu bí mật trong DOM với giả định closed mode bảo vệ chúng.

**Bài G:** Không thể mặc định. Input nằm trong shadow tree không tự thuộc form ở Light DOM chỉ bởi cách nhìn trên màn hình. Một hướng đơn giản là đưa input vào **Light DOM của form** rồi phân phối qua slot; hướng nâng cao là thiết kế **form-associated custom element** với API phù hợp và kiểm thử `FormData`.

**Bài H:** Có. `<span>` và `<p>` là nội dung HTML trong Light DOM nên vẫn có thể đọc được khi script lỗi, dù thiếu layout của component. Nếu host rỗng và toàn bộ nội dung chỉ được tạo/nhận từ JavaScript sau khi tải, người dùng có thể không thấy thông tin nào khi script thất bại.

**Bài I:**

```html
<lesson-note>
  <template shadowrootmode="open">
    <section>
      <h2><slot name="heading">Ghi chú</slot></h2>
      <slot></slot>
    </section>
  </template>

  <span slot="heading">Lưu ý khi dùng ảnh</span>
  <p>Luôn cung cấp mô tả thay thế khi cần.</p>
</lesson-note>
```

Trong trình duyệt hỗ trợ, parser có thể tạo root trực tiếp từ template. Nếu không hỗ trợ, template có thể vẫn không hiển thị, còn Light DOM có nội dung để đọc. Tránh phụ thuộc vào script mà không có fallback khi đây là kiến thức thiết yếu.

## 29. Checklist trước khi xuất bản Web Component

- Thành phần có thật sự cần Shadow DOM, hay HTML ngữ nghĩa và CSS thường đã đủ?
- Bạn có phân biệt rõ shadow host, Light DOM, shadow root và cây kết hợp để hiển thị?
- Với `attachShadow()`, đã chọn `mode` phù hợp và không coi `closed` là bảo mật?
- Với `<template>`, có clone/đưa nội dung vào root đúng lúc, không dùng `innerHTML` không an toàn?
- Component có nội dung thiết yếu ngay trong HTML ban đầu hoặc đường dự phòng khi script lỗi?
- Các slot có tên khớp với thuộc tính `slot` của **con trực tiếp** của host?
- Fallback của slot có đúng mục đích, và có hiểu nó khác fallback khi script không chạy?
- CSS bên trong có dùng `:host`, `::slotted()` đúng phạm vi, không cố chọn sâu qua boundary?
- CSS custom properties và `::part()` có được công bố như API tùy biến rõ ràng?
- Các selector của trang có đang dựa vào chi tiết private trong shadow root của component bên khác không?
- Nếu có sự kiện riêng, bạn đã quyết định đúng `bubbles` và `composed`, không phụ thuộc sai vào `event.target`?
- Tên truy cập, heading, label, mô tả ARIA và thứ tự focus có được kiểm tra ở giao diện cuối cùng?
- Có tránh giả định IDREF của ARIA hoạt động xuyên mọi shadow boundary?
- Nếu component chứa input, đã xác minh giá trị thật có mặt trong `FormData` khi cần gửi?
- Với Declarative Shadow DOM, có xử lý đúng trình duyệt hỗ trợ và không attach/clone hai lần khi hydrate?
- Có thử trên mạng chậm, khi script không tải, CSS lỗi, bàn phím và màn hình nhỏ?
- Bạn có phân biệt **đóng gói DOM/CSS** với **cách ly bảo mật** và dùng biện pháp an toàn phù hợp?

**Ghi nhớ:** **Shadow host** thuộc cây tài liệu; **ShadowRoot** tạo một cây riêng cho cấu trúc nội bộ; **Light DOM** vẫn là nội dung do trang cung cấp. `<slot>` phân phối Light DOM vào cấu trúc hiển thị nhưng **không chuyển nút sang shadow tree**. CSS và truy vấn DOM thường bị giới hạn theo ranh giới, còn custom properties, part và sự kiện composed cung cấp những điểm kết nối có chủ đích. Muốn Web Component bền vững, hãy ưu tiên HTML có ngữ nghĩa, thiết kế giao diện truy cập được và giữ nội dung chính dùng được khi JavaScript không hoạt động.
