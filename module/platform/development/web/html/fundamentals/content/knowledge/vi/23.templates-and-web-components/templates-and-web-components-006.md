# Declarative Shadow DOM và điều kiện hỗ trợ của môi trường

**Chương:** Template và cấu trúc tái sử dụng  
**Học phần:** WEB_HTML

Một trang học tập muốn hiển thị nhiều thẻ bài học có cùng bố cục: tiêu đề, mô tả, nút mở bài. Nhóm phát triển muốn CSS bên trong mỗi thẻ không vô tình ảnh hưởng phần còn lại của trang. Đồng thời, máy chủ cần cung cấp nội dung **ngay trong HTML** để người đọc có thể thấy thông tin trước khi JavaScript tải xong.

**Declarative Shadow DOM (DSD)** cho phép khai báo một **shadow root** bằng phần tử `<template>` có thuộc tính `shadowrootmode`. Khi một HTML parser hỗ trợ DSD xử lý markup hợp lệ, nó có thể tạo shadow tree ngay lúc phân tích tài liệu, **không cần gọi JavaScript `attachShadow()` để tạo cấu trúc ban đầu**.

Ví dụ:

```html
<article class="the-bai-hoc">
  <template shadowrootmode="open">
    <style>
      :host {
        display: block;
        border: 1px solid #777;
        padding: 1rem;
      }

      .noi-dung {
        display: grid;
        gap: 0.75rem;
      }
    </style>

    <div class="noi-dung">
      <slot name="tieu-de"></slot>
      <slot name="mo-ta"></slot>
      <slot name="hanh-dong"></slot>
    </div>
  </template>

  <h2 slot="tieu-de">Nền tảng HTML</h2>
  <p slot="mo-ta">Học cấu trúc trang và ngữ nghĩa.</p>
  <a slot="hanh-dong" href="/hoc/html">Mở bài học</a>
</article>
```

Trong môi trường hỗ trợ, `<template shadowrootmode="open">` được tiêu thụ bởi trình phân tích HTML để tạo **shadow root** cho `<article>`. Các phần tử `<h2>`, `<p>` và `<a>` nằm ngoài template vẫn thuộc **light DOM**; `<slot>` trong shadow tree đưa chúng vào bố cục hiển thị.

Trong môi trường **không hỗ trợ DSD**, phần tử `<template>` thường vẫn là template inert, nghĩa là nội dung bên trong không tự xuất hiện. Nhưng ba phần tử light DOM bên ngoài template vẫn có thể được đọc và sử dụng. Đó là một phương án dự phòng tốt hơn việc chỉ để nội dung quan trọng bên trong template.

Bài học thuộc WEB_HTML: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu trình duyệt phân tích HTML thành DOM và tải tài nguyên; đặc biệt quan tâm đến khả năng đọc trang khi JavaScript, CSS, ảnh hoặc mạng tải chậm hay gặp lỗi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **shadow host**, **shadow root**, **shadow tree**, **light DOM** và **slot**.
2. Dùng đúng `<template shadowrootmode="open">` và hiểu sự khác nhau với `"closed"`.
3. Phân biệt DSD với `<template>` thông thường và `attachShadow()` bằng JavaScript.
4. Giải thích vì sao **cách trình duyệt parse markup** quan trọng, nhất là khi so sánh HTML tải ban đầu với `innerHTML`.
5. Hiểu vai trò của DSD với **SSR**, HTML streaming và **hydration**.
6. Kết hợp DSD với Custom Elements mà không xóa cấu trúc đã được máy chủ dựng.
7. Thiết kế **fallback** cho môi trường thiếu hỗ trợ DSD, trong đó nội dung thiết yếu vẫn có thể sử dụng.
8. Kiểm thử bằng DOM API, DevTools, bàn phím, công nghệ hỗ trợ và nhiều điều kiện tải tài nguyên.

---

## 1. Shadow DOM là gì?

### 1.1. DOM thông thường

Trong HTML không dùng shadow root:

```html
<main>
  <article class="the">
    <h2>Cấu trúc HTML</h2>
    <p>Làm quen với các phần tử ngữ nghĩa.</p>
  </article>
</main>
```

Trình duyệt tạo cây DOM tương ứng. Script có thể truy cập heading bằng:

```js
const the = document.querySelector(".the");

console.log(the.querySelector("h2")?.textContent);
// "Cấu trúc HTML"
```

`<h2>` là con thông thường của `<article>`, thuộc **light DOM**.

### 1.2. Shadow host và shadow tree

Shadow DOM cho phép gắn thêm một **cây DOM có ranh giới riêng** vào một phần tử chủ. Ví dụ sau khi DSD được parse:

```text
Document
└── article.the                       ← shadow host
    ├── #shadow-root (open)            ← shadow root
    │   ├── style
    │   └── div.noi-dung
    │       ├── slot[name=tieu-de]
    │       └── slot[name=mo-ta]
    ├── h2[slot=tieu-de]                ← light DOM
    └── p[slot=mo-ta]                  ← light DOM
```

Phần tử host sở hữu một shadow root. Shadow tree chứa cấu trúc nội bộ, còn light DOM có thể cung cấp dữ liệu nội dung qua các slot.

### 1.3. Thuật ngữ cơ bản

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Shadow host | Phần tử sở hữu shadow root, chẳng hạn `<article>`. |
| Shadow root | Gốc của cây DOM gắn với host. |
| Shadow tree | Các node nằm bên trong shadow root. |
| Light DOM | Các node con thông thường của host. |
| `<slot>` | Vị trí trong shadow tree để phân phối light DOM thích hợp. |
| Shadow boundary | Ranh giới giữa shadow tree với phần còn lại của DOM. |
| Composed tree | Cách nhìn cấu trúc được sử dụng sau khi xét đến việc phân phối slot. |

### 1.4. Không phải một iframe

Shadow DOM **không phải tài liệu HTML riêng** giống `<iframe>`. Nó vẫn thuộc cùng trang, không tạo origin mới, không cung cấp sandbox bảo mật và không tự chặn quyền JavaScript của trang.

Shadow DOM chủ yếu phục vụ **đóng gói thành phần giao diện và style**. Nếu nhiệm vụ là cách ly nội dung không tin cậy, cần phân tích giải pháp bảo mật khác; `shadowrootmode="closed"` không phải tường chắn an ninh.

## 2. `<template>` thường và DSD khác nhau thế nào?

### 2.1. Template thông thường: nội dung inert

```html
<template id="mau-the">
  <article>
    <h2>Tiêu đề mẫu</h2>
    <p>Nội dung mẫu.</p>
  </article>
</template>
```

`<template>` giữ một phần cây nội dung để dùng sau. Nó không tự hiển thị các node bên trong như nội dung trang đang hoạt động.

JavaScript có thể clone:

```js
const mau = document.querySelector("#mau-the");
const noiDung = mau.content.cloneNode(true);

document.body.append(noiDung);
```

Lúc này chính script đưa nội dung mẫu vào tài liệu hiển thị.

### 2.2. Template DSD: chỉ dẫn cho parser

```html
<section id="khung">
  <template shadowrootmode="open">
    <h2>Nội dung của shadow root</h2>
    <p>Được phân tích từ HTML.</p>
  </template>
</section>
```

Trong môi trường hỗ trợ, parser tạo shadow root cho `<section>` và đưa nội dung template vào shadow tree. Khi đó:

```js
const khung = document.querySelector("#khung");

console.log(khung.shadowRoot);
// ShadowRoot trong môi trường có DSD open

console.log(khung.shadowRoot?.querySelector("h2")?.textContent);
// "Nội dung của shadow root"
```

Sau khi template khai báo đã được parser dùng để tạo root, không nên kỳ vọng template đó vẫn còn là một phần tử template bình thường để tìm bằng:

```js
khung.querySelector("template[shadowrootmode]");
```

Trong trình duyệt không hỗ trợ DSD, template có thể vẫn tồn tại dưới dạng inert.

### 2.3. So sánh

| Tiêu chí | `<template>` thông thường | `<template shadowrootmode>` |
| --- | --- | --- |
| Mục đích | Lưu mẫu DOM để dùng về sau | Khai báo shadow root qua HTML parser |
| Tự tạo shadow root? | Không | Có khi parser hỗ trợ và cấu trúc hợp lệ |
| Nội dung xuất hiện ngay? | Không, nếu chưa được kích hoạt | Có thể xuất hiện như nội dung shadow |
| Cần JavaScript để tạo giao diện ban đầu? | Thường cần để clone/insert | Không trong môi trường DSD được hỗ trợ |
| Khi trình duyệt không hỗ trợ DSD | Vẫn là template | Được đối xử như template inert thông thường |
| Phù hợp HTML gửi từ máy chủ? | Có, nhưng cần kích hoạt | Đặc biệt phù hợp với SSR |

**Không phải mọi thẻ `<template>` đều là DSD.** Chỉ những template có khai báo phù hợp, được parser xử lý trong điều kiện cho phép, mới tạo shadow root.

## 3. Cú pháp và chế độ `shadowrootmode`

Cú pháp chính:

```html
<div id="host">
  <template shadowrootmode="open">
    <p>Giao diện nội bộ.</p>
  </template>
</div>
```

`shadowrootmode` có hai giá trị được sử dụng phổ biến:

```html
<template shadowrootmode="open">...</template>
<template shadowrootmode="closed">...</template>
```

Thuộc tính nằm trên **`<template>`**, không nằm trên host.

### 3.1. Root `open`

```html
<div id="host-mo">
  <template shadowrootmode="open">
    <p>Nội dung root mở.</p>
  </template>
</div>
```

Sau khi parse đúng:

```js
const host = document.querySelector("#host-mo");

console.log(host.shadowRoot);
// ShadowRoot
```

Root **open** cho phép truy cập từ script bên ngoài qua `host.shadowRoot`. Điều này thuận tiện cho học tập, DevTools, kiểm thử và quá trình nâng cấp Web Component.

### 3.2. Root `closed`

```html
<div id="host-dong">
  <template shadowrootmode="closed">
    <p>Nội dung root đóng.</p>
  </template>
</div>
```

Dù parser có thể đã tạo root, từ script bên ngoài:

```js
const host = document.querySelector("#host-dong");

console.log(host.shadowRoot); // null
```

`closed` hạn chế khả năng truy cập root theo API `.shadowRoot`; **không chứng minh root không tồn tại**.

**Quan trọng:** Root đóng **không bảo vệ** mật khẩu, API key hoặc dữ liệu bí mật. Nó không tạo chính sách phân quyền, không tách origin, không thay CSP, và không ngăn mọi cách kiểm tra/debug của môi trường trình duyệt.

### 3.3. Chọn host hợp lệ

```html
<article class="the">
  <template shadowrootmode="open">
    <p>Phần giao diện nội bộ.</p>
  </template>
</article>
```

`<article>` là một host rõ ràng với ngữ nghĩa phù hợp nếu đó là một mục nội dung có thể đứng độc lập.

Không phải **mọi phần tử** có thể làm shadow host. Thẻ rỗng như `<img>` hoặc `<input>` không chứa các phần tử con trong cú pháp HTML thông thường; nền tảng web còn có những quy tắc riêng về phần tử được phép gắn shadow root. Khi học, có thể chọn `<div>`, `<section>`, `<article>` hoặc custom element hợp lệ.

### 3.4. Mỗi host chỉ có một shadow root hoạt động

Không nên cố tạo hai root độc lập trên cùng một host:

```html
<div id="khung">
  <template shadowrootmode="open">Phần A</template>
  <template shadowrootmode="open">Phần B</template>
</div>
```

Một host không có hai cây shadow riêng song song. Cách xử lý template declarative bổ sung tùy các quy tắc parser cụ thể. Trong ứng dụng, hãy tổ chức **một template shadowrootmode** cho một host hoặc chia thành các host khác nhau.

### 3.5. Tránh cú pháp thử nghiệm cũ

Một số tài liệu cũ có:

```html
<template shadowroot="open">
```

Đây là tên thuộc tính từng xuất hiện trong giai đoạn thử nghiệm. Khi viết HTML mới, sử dụng:

```html
<template shadowrootmode="open">
```

## 4. HTML parser là điều kiện then chốt

Tên *declarative* nói rằng ta khai báo cấu trúc bằng HTML; nhưng nó không có nghĩa mọi cách gắn một chuỗi HTML vào DOM đều tạo shadow root như nhau.

### 4.1. Phân tích tài liệu ban đầu

Ví dụ một tài liệu được gửi từ máy chủ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>DSD từ máy chủ</title>
</head>
<body>
  <div id="host">
    <template shadowrootmode="open">
      <strong>Có thể xuất hiện trước JavaScript.</strong>
    </template>
  </div>
</body>
</html>
```

Trong một trình duyệt có hỗ trợ DSD, parser có thể tạo shadow root **trong quá trình nhận và phân tích HTML**.

```text
Máy chủ gửi markup
          |
          v
HTML parser đọc phần tử host
          |
          v
Nhận template shadowrootmode hợp lệ
          |
          v
Tạo shadow root và thêm nội dung vào root
          |
          v
Trang có cấu trúc hiển thị ban đầu
          |
          v
Script ứng dụng (nếu có) bổ sung hành vi
```

Cơ chế này đặc biệt có ích khi JavaScript cần tải nhiều tệp hoặc mạng chưa ổn định.

### 4.2. `innerHTML` không tương đương

Một ứng dụng có thể viết:

```js
const vung = document.querySelector("#vung");

vung.innerHTML = `
  <div id="the-moi">
    <template shadowrootmode="open">
      <p>Được chèn từ một chuỗi.</p>
    </template>
  </div>
`;
```

Đừng mặc định kỳ vọng:

```js
document.querySelector("#the-moi").shadowRoot !== null
```

thành `true` chỉ vì chuỗi chứa `shadowrootmode`. Việc gán `innerHTML` thông thường không phải con đường tạo DSD tương đương HTML parser của tài liệu ban đầu.

Có thể kiểm tra:

```js
const host = document.querySelector("#the-moi");

console.log(host.shadowRoot); // thường null trong tình huống này
```

Nếu không có root, template có thể vẫn là template inert. Đây là điểm khác biệt **về cơ chế parsing**, không chỉ về cách viết chuỗi.

### 4.3. Tạo `<template>` bằng DOM cũng không tự kích hoạt DSD

```js
const host = document.querySelector("#host");
const template = document.createElement("template");

template.setAttribute("shadowrootmode", "open");
template.innerHTML = "<p>Nội dung mẫu</p>";

host.append(template);
```

Chỉ thêm một `<template>` có thuộc tính DSD bằng DOM API **không đồng nghĩa** parser đã tạo shadow root. Nếu muốn tạo root qua JavaScript, có thể sử dụng API imperative:

```js
const root = host.attachShadow({ mode: "open" });
root.append(template.content.cloneNode(true));
```

Chỉ làm điều này nếu host **chưa có root cần bảo toàn**. Gắn root vô điều kiện vào host đã có DSD có thể gây hỏng hoặc xóa nội dung sẵn có theo quy tắc API.

### 4.4. API phân tích HTML mới và an toàn

Một số môi trường hiện đại có các API như `Element.setHTMLUnsafe()` hoặc `Document.parseHTMLUnsafe()` được thiết kế cho những nhu cầu parsing mới, gồm việc hỗ trợ declarative shadow roots khi có triển khai phù hợp.

Cần phân biệt:

- Khả năng DSD của **HTML parser ban đầu**.
- Khả năng phân tích DSD của **API chèn HTML cụ thể**.
- Khả năng chạy của JavaScript và các API Shadow DOM.
- Mức **tin cậy của chuỗi HTML** được chèn.

Không chuyển tất cả nội dung từ `innerHTML` sang API mang tên `Unsafe` mà bỏ qua việc xử lý HTML không tin cậy. Shadow DOM **không ngăn XSS**. Nếu xây API nhận nội dung người dùng, cần có chính sách an toàn, lọc dữ liệu hoặc mã hóa nội dung phù hợp.

### 4.5. Thời điểm chạy script cũng ảnh hưởng

Nếu script kiểm tra host **trước khi phần tử đó được parser tạo**, kết quả có thể là `null` dù trình duyệt hỗ trợ DSD đầy đủ.

Nên đặt script thử nghiệm ở cuối body hoặc đợi tài liệu có cấu trúc cần thiết:

```js
document.addEventListener("DOMContentLoaded", () => {
  const host = document.querySelector("#host");

  console.log(host?.shadowRoot);
});
```

Cách này chỉ xác minh ở **thời điểm hợp lý**; nó không thay thế việc kiểm tra đúng đường parsing.

## 5. DSD và `attachShadow()`: declarative so với imperative

### 5.1. Tạo root bằng JavaScript

```html
<div id="the-hoc-phan"></div>

<script>
  const host = document.querySelector("#the-hoc-phan");
  const root = host.attachShadow({ mode: "open" });

  const h2 = document.createElement("h2");
  h2.textContent = "Học phần HTML";

  root.append(h2);
</script>
```

Với cách này, trình duyệt cần **thực thi script** để tạo root và nội dung. Nếu script không tải hoặc gặp lỗi, host có thể trống.

### 5.2. Tạo root bằng HTML khai báo

```html
<div id="the-hoc-phan">
  <template shadowrootmode="open">
    <h2>Học phần HTML</h2>
  </template>
</div>
```

Với DSD đúng đường parsing, cấu trúc đã có thể được tạo **không cần đoạn script phía trên**.

### 5.3. Bảng so sánh

| Tiêu chí | DSD | `attachShadow()` |
| --- | --- | --- |
| Root được tạo bởi | HTML parser hỗ trợ | JavaScript |
| Phù hợp SSR | Rất phù hợp | Có thể kết hợp nhưng cần script tạo root |
| Nội dung ban đầu không cần JS | Có, trong môi trường hỗ trợ | Không, nếu toàn bộ nội dung do JS tạo |
| Có thể dùng host HTML thường | Có, khi hợp lệ | Có, khi hợp lệ |
| Có thể kết hợp Custom Elements | Có | Có |
| Có phạm vi style shadow | Có | Có |
| Có thể tạo động sau tương tác | Phụ thuộc API parsing được dùng | Có, bằng DOM API |
| Cần kiểm thử tương thích | Có | Có |
| Tự bảo vệ dữ liệu bí mật | Không | Không |

**DSD không thay thế JavaScript của ứng dụng.** Nó chỉ cho phép tạo cấu trúc shadow ban đầu. Những thao tác như lưu dữ liệu, gọi API hoặc cập nhật trạng thái nghiệp vụ vẫn cần luồng xử lý phù hợp.

## 6. DSD và Server-Side Rendering (SSR)

**SSR** là việc máy chủ tạo HTML trước khi gửi đến trình duyệt. DSD giúp máy chủ mô tả cả **shadow tree** của một thành phần ngay trong HTML.

### 6.1. So sánh đường render

Một thành phần dựng shadow bằng JavaScript:

```text
Server trả HTML khung
         |
         v
Trang có khung, chưa có nội dung shadow
         |
         v
Tải JavaScript
         |
         v
Script gọi attachShadow()
         |
         v
Dựng nội dung và style
```

Một thành phần dùng DSD:

```text
Server trả HTML có template shadowrootmode
         |
         v
Parser tạo shadow root
         |
         v
Nội dung và style có thể xuất hiện sớm
         |
         v
JavaScript bổ sung sự kiện và trạng thái (nếu cần)
```

Lợi ích không phải là “DSD luôn nhanh hơn”, mà là **cấu trúc cần hiển thị có thể được gửi và tạo cùng HTML ban đầu**. Hiệu năng cuối cùng vẫn phụ thuộc tài nguyên, độ phức tạp CSS, thiết bị, băng thông và cách tổ chức ứng dụng.

### 6.2. HTML streaming

Khi máy chủ truyền HTML theo từng phần, trình duyệt có thể dần phân tích tài liệu. Với DSD hợp lệ, shadow root có thể được hình thành như một phần quá trình xử lý đó, thay vì chờ một gói JavaScript lớn.

Ví dụ các thẻ bài học của trang có thể được gửi từ máy chủ với markup và style nội bộ. Người dùng trên mạng chậm có cơ hội đọc tiêu đề, mô tả và liên kết sớm hơn so với thiết kế bắt buộc script khởi tạo mọi thứ.

**Điều kiện:** Markup phải đi qua đường parser có hỗ trợ DSD. Nếu framework tải một chuỗi HTML rồi gán `innerHTML`, không được suy rằng kết quả giống tài liệu HTML gốc.

### 6.3. Hydration là bước riêng

**Hydration** thường chỉ quá trình JavaScript gắn hành vi vào HTML đã được render sẵn. DSD không tự:

- Đăng ký một custom element.
- Gắn handler cho nút “Lưu”.
- Gọi API để cập nhật dữ liệu.
- So sánh trạng thái máy chủ với client.
- Bảo đảm không mất input đang được người dùng chỉnh sửa.

Một thành phần SSR tốt cần **giữ lại DOM đã có** khi gắn thêm hành vi thay vì xóa rồi dựng lại mọi thứ không cần thiết.

## 7. Kết hợp với Custom Elements

Không cần Custom Elements để dùng DSD, nhưng DSD đặc biệt hữu ích khi thành phần có cấu trúc tái sử dụng.

### 7.1. HTML server của một thành phần

```html
<hoc-phan-card>
  <template shadowrootmode="open">
    <style>
      :host {
        display: block;
        padding: 1rem;
        border: 1px solid #777;
      }
    </style>

    <article>
      <slot name="tieu-de"></slot>
      <slot name="mo-ta"></slot>
    </article>
  </template>

  <h2 slot="tieu-de">Học HTML</h2>
  <p slot="mo-ta">Cấu trúc trang và biểu mẫu HTML.</p>
</hoc-phan-card>
```

Tên `hoc-phan-card` có gạch ngang, phù hợp quy tắc đặt tên custom element.

Trong môi trường hỗ trợ DSD, root có thể được parser tạo **trước khi JavaScript đăng ký lớp custom element**. Bài học vẫn có nội dung light DOM có thể đọc khi chưa nâng cấp.

### 7.2. Nâng cấp mà không xóa root

```js
class HocPhanCard extends HTMLElement {
  constructor() {
    super();

    // Root DSD open có thể đã tồn tại.
    if (!this.shadowRoot) {
      const root = this.attachShadow({ mode: "open" });

      root.innerHTML = `
        <style>
          :host { display: block; }
        </style>
        <article>
          <slot name="tieu-de"></slot>
          <slot name="mo-ta"></slot>
        </article>
      `;
    }
  }

  connectedCallback() {
    // Gắn hành vi bổ sung nếu có.
    // Không thay toàn bộ shadow tree chỉ để "hydrate".
  }
}

customElements.define("hoc-phan-card", HocPhanCard);
```

Với root `open`, điều kiện `if (!this.shadowRoot)` giúp tránh gắn root mới khi parser đã tạo root khai báo.

**Không gọi `attachShadow()` vô điều kiện** trên host có thể đã có declarative root. Theo các quy tắc nền tảng hiện đại, một số thao tác gắn shadow khi đã có root declarative cùng mode có thể **xóa phần tử con của root hiện hành** để sử dụng lại root, gây mất nội dung SSR và trạng thái giao diện.

### 7.3. Root `closed` không dùng cùng phép kiểm

Với shadow root `closed`, `.shadowRoot` trả `null` qua API thông thường **dù root tồn tại**. Vì vậy:

```js
if (!this.shadowRoot) {
  // ...
}
```

**không phải** bộ kiểm tra tổng quát “host chưa hề có shadow root” trong mọi chế độ.

Khi cần hydrate DSD, root `open` thường dễ kiểm tra và tích hợp. Nếu có lý do dùng `closed`, phải thiết kế quá trình khởi tạo/đăng ký theo cơ chế phù hợp, không dựa vào phép kiểm trên như bằng chứng đầy đủ.

### 7.4. Giữ dữ liệu và focus khi nâng cấp

Không nên dùng:

```js
connectedCallback() {
  this.shadowRoot.innerHTML = "<div>Giao diện mới</div>";
}
```

mỗi lần kết nối, vì code có thể:

- Xóa nội dung đã được parser tạo.
- Làm mất focus của người dùng.
- Xóa một input đang giữ giá trị đã nhập.
- Gây giật giao diện hoặc thay đổi thứ tự đọc.
- Làm handler đang gắn với phần tử cũ vô dụng.

Trong thực tế, hãy ưu tiên **gắn thêm hành vi** lên cấu trúc SSR đã có và chỉ cập nhật những vùng cần thay đổi.

## 8. `<slot>` và nội dung light DOM

Shadow root có thể dùng slot để nhận nội dung từ host:

```html
<div class="the">
  <template shadowrootmode="open">
    <article>
      <slot name="tieu-de"></slot>
      <slot name="mo-ta"></slot>
    </article>
  </template>

  <h2 slot="tieu-de">HTML căn bản</h2>
  <p slot="mo-ta">Học các phần tử và thuộc tính.</p>
</div>
```

Các node `<h2>`/`<p>` vẫn thuộc **light DOM**, không bị di chuyển vật lý thành con của shadow root. Slot điều khiển **vị trí trình bày** của chúng trong cấu trúc được kết hợp.

### 8.1. Tên slot phải khớp

```html
<slot name="tieu-de"></slot>
```

cần node phù hợp:

```html
<h2 slot="tieu-de">HTML căn bản</h2>
```

Nếu tên khác:

```html
<h2 slot="ten-khac">HTML căn bản</h2>
```

nội dung có thể không được phân phối đến slot mà tác giả dự tính. Không dùng dấu `#` trong thuộc tính `slot` hoặc `name` theo kiểu URL fragment.

### 8.2. Slot mặc định

```html
<div class="the">
  <template shadowrootmode="open">
    <div>
      <slot></slot>
    </div>
  </template>

  <p>Đoạn văn không khai báo slot.</p>
</div>
```

`<slot>` không có `name` là **slot mặc định**, có thể nhận các light DOM node không chỉ định tên slot khác.

### 8.3. Fallback bên trong `<slot>`

```html
<slot name="mo-ta">
  Chưa có mô tả.
</slot>
```

Khi không có node light DOM được phân phối tương ứng, nội dung bên trong slot có thể được dùng làm **slot fallback**.

Nhưng **slot fallback không đồng nghĩa fallback khi DSD không được hỗ trợ**. Nếu parser không tạo shadow root, chính `<slot>` trong template cũng nằm trong nội dung inert và không tự được hiển thị.

Để một trang vẫn đọc được khi DSD không hoạt động, hãy đặt **nội dung cốt lõi ngoài template**, thường là light DOM, hoặc cung cấp một cách hiển thị HTML khác.

### 8.4. Kiểm tra slot bằng JavaScript

```js
const host = document.querySelector(".the");
const root = host.shadowRoot;

const slot = root?.querySelector('slot[name="tieu-de"]');

console.log(slot?.assignedElements());
```

`assignedElements()` liệt kê những phần tử được phân phối tới slot, không phải những phần tử vốn là con trực tiếp của shadow root.

### 8.5. Giữ ngữ nghĩa khi dự phòng

Nên dùng:

```html
<h2 slot="tieu-de">HTML căn bản</h2>
<a slot="hanh-dong" href="/hoc/html">Mở bài học</a>
```

thay vì `<span>` tô đậm làm tiêu đề và một `<div>` với `onclick` làm nút. Khi DSD không hỗ trợ, heading và link gốc vẫn có ngữ nghĩa và hành vi bàn phím.

## 9. Phạm vi CSS và giới hạn đóng gói

### 9.1. Style nội bộ

```html
<div class="host">
  <template shadowrootmode="open">
    <style>
      :host {
        display: block;
        padding: 1rem;
      }

      p {
        color: rebeccapurple;
      }
    </style>

    <p>Văn bản trong shadow tree.</p>
  </template>
</div>
```

Selector `p` trong stylesheet nội bộ áp dụng cho `<p>` bên trong shadow tree, không tự tô tất cả `<p>` bên ngoài.

Ngược lại, CSS trang:

```css
p {
  color: red;
}
```

không xuyên qua ranh giới shadow để chọn trực tiếp những `<p>` nội bộ bằng selector bình thường.

### 9.2. `:host`

Trong shadow stylesheet:

```css
:host {
  display: block;
  box-sizing: border-box;
}
```

`:host` nhắm đến **phần tử chủ**.

Có thể dùng điều kiện:

```css
:host([data-variant="important"]) {
  border: 2px solid currentColor;
}
```

### 9.3. Đóng gói không tuyệt đối

Một số thuộc tính CSS kế thừa qua ranh giới; CSS custom properties có thể được truyền vào thành phần để cấu hình màu hoặc font.

```html
<div style="--mau-nhan: #075b8e">
  <template shadowrootmode="open">
    <style>
      a {
        color: var(--mau-nhan, blue);
      }
    </style>

    <a href="/hoc/html">Mở bài học</a>
  </template>
</div>
```

Điều này là một **đường cấu hình style** có thể hữu ích, không phải một lỗi bảo mật.

### 9.4. `::slotted()` chỉ chọn các node được slot trực tiếp

```css
::slotted([slot="tieu-de"]) {
  font-weight: 700;
}
```

`::slotted()` hướng tới phần tử được phân phối trực tiếp vào slot. Nó không cho phép chọn tùy ý các phần tử con sâu bên trong light DOM.

Với:

```html
<h2 slot="tieu-de"><span>Bài học HTML</span></h2>
```

`::slotted(h2)` có thể chọn `<h2>` được phân phối; đừng coi `::slotted(h2 span)` như một selector hậu duệ được hỗ trợ để đi thẳng đến `<span>`.

### 9.5. Không coi CSS encapsulation là security boundary

Shadow DOM không tạo tài liệu riêng, không bảo vệ token, và không biến nội dung chưa tin cậy thành an toàn. Nếu cần cô lập mã hoặc tài liệu không tin cậy, phải dùng cơ chế bảo mật và kiến trúc phù hợp khác.

## 10. Khả năng tiếp cận trong Shadow DOM

DSD không tự làm một thành phần dễ tiếp cận. Hãy giữ đúng HTML ngữ nghĩa.

### 10.1. Heading và link

```html
<article>
  <template shadowrootmode="open">
    <slot name="tieu-de"></slot>
    <slot name="lien-ket"></slot>
  </template>

  <h2 slot="tieu-de">Bài tập HTML</h2>
  <a slot="lien-ket" href="/bai-tap">Làm bài tập</a>
</article>
```

Khi DSD hoạt động, nội dung có thể được trình bày qua slot. Khi DSD không hoạt động, heading và link vẫn có ngữ nghĩa gốc.

### 10.2. Label và input cùng cây

```html
<div id="khung-tim-kiem">
  <template shadowrootmode="open">
    <form action="/tim-kiem" method="get">
      <label for="tu-khoa">Từ khóa</label>
      <input id="tu-khoa" name="q" type="search">
      <button type="submit">Tìm kiếm</button>
    </form>
  </template>
</div>
```

Label và input cùng nằm **trong shadow tree**, nên quan hệ `for`/`id` được tổ chức trong phạm vi cây thích hợp.

Không giả định một `<label>` ở light DOM có thể trỏ đến bất kỳ input nội bộ nào qua shadow boundary chỉ bằng ID trùng chuỗi.

### 10.3. Focus và `document.activeElement`

Khi một input bên trong shadow root có focus:

```js
console.log(document.activeElement);
```

bên ngoài có thể cho kết quả là **host** do cơ chế retargeting. Với root `open`:

```js
const host = document.querySelector("#khung-tim-kiem");

console.log(host.shadowRoot?.activeElement);
```

có thể chỉ ra input đang thực sự có focus bên trong shadow tree.

Nếu test tự động chỉ so:

```js
document.activeElement === inputNoiBo
```

mà không xét shadow boundary, kết quả có thể bị hiểu nhầm. **Focus không nhất thiết mất chỉ vì `document.activeElement` trả về host.**

### 10.4. `shadowrootdelegatesfocus`

Một tùy chọn nâng cao:

```html
<div id="o-nhap">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="noi-dung">Nội dung</label>
    <input id="noi-dung" name="noiDung">
  </template>
</div>
```

Thuộc tính Boolean `shadowrootdelegatesfocus` yêu cầu shadow root được tạo với cơ chế **delegates focus** theo quy tắc tương ứng.

Nó **không phải** `autofocus` và không phải phương pháp sửa mọi vấn đề Tab/focus. Chỉ dùng khi đã hiểu cách host và các control nội bộ nhận focus, đồng thời kiểm thử trên trình duyệt mục tiêu.

### 10.5. Tiêu chí kiểm thử hỗ trợ

Kiểm tra:

- Heading của thẻ bài học được nhận biết là heading.
- Link có tên rõ và kích hoạt bằng Enter.
- Input có label đúng cây DOM.
- Tab/Shift+Tab không tạo bẫy bàn phím.
- Thứ tự đọc sau khi phân phối slot có ý nghĩa.
- Trang vẫn có nội dung đọc được khi JavaScript không chạy.
- Môi trường không hỗ trợ DSD vẫn có nội dung cốt lõi.

Một cây Elements trông đúng chưa đủ để kết luận **trình đọc màn hình** hoạt động tốt; cần kiểm thử trong môi trường phù hợp.

## 11. Điều kiện hỗ trợ của môi trường

### 11.1. Ma trận hỗ trợ cần kiểm tra

| Điều kiện | Câu hỏi kiểm thử |
| --- | --- |
| Trình duyệt và phiên bản | Parser có nhận `shadowrootmode` không? |
| Cách tải HTML | HTML gốc/SSR hay chuỗi được chèn bằng `innerHTML`? |
| Thời điểm script | Host đã được parser tạo chưa? |
| Host | Phần tử cha có thể gắn shadow root không? |
| Mode | Root `open` hay `closed`, code có cần truy cập `.shadowRoot`? |
| Custom Elements | Quá trình upgrade có bảo toàn root SSR không? |
| Slots | `name` và `slot` có khớp không? |
| CSS | `:host`, `::slotted`, kế thừa, custom property có đúng không? |
| Không JavaScript | Nội dung và link chính có hoạt động không? |
| Không hỗ trợ DSD | Template inert có khiến nội dung bị mất không? |
| Tải chậm/lỗi | CSS, ảnh, font, script chưa tải thì trang còn hiểu được không? |
| Accessibility | Heading, nhãn, link, focus và thứ tự đọc có phù hợp không? |

### 11.2. Không chỉ hỏi “trình duyệt có hỗ trợ không?”

Một trình duyệt có thể hỗ trợ DSD khi tải **HTML ban đầu**, nhưng ứng dụng lại tạo nội dung qua `innerHTML`, vốn không có cùng hành vi. Hãy kiểm thử **đường nạp markup thực tế**, không chỉ kiểm tra tên trình duyệt.

### 11.3. Phiên bản hỗ trợ thay đổi theo thời gian

DSD đã được triển khai trong các dòng trình duyệt hiện đại, nhưng mức hỗ trợ và các API liên quan có thể thay đổi. Không ghi cứng rằng tất cả phiên bản của Chrome, Firefox, Safari hoặc mọi webview đều giống nhau.

Nếu dự án có ma trận trình duyệt mục tiêu, xác minh trên đúng phiên bản thiết bị, hệ điều hành và đường render. Đặc biệt lưu ý môi trường nhúng, webview và các phiên bản cũ.

### 11.4. Không JavaScript là một trường hợp riêng

Khi DSD được parser hỗ trợ, nội dung shadow có thể hiển thị không cần JavaScript. Nhưng:

- Nút cần logic riêng vẫn có thể không hoạt động.
- Custom element có thể chưa được nâng cấp.
- Yêu cầu mạng nghiệp vụ vẫn cần xử lý.
- Một quy trình gửi form vẫn cần endpoint máy chủ.

Đừng đồng nhất **“DSD render không cần JS”** với **“toàn bộ tính năng sản phẩm chạy không cần JS”**.

### 11.5. `host.shadowRoot === null` chưa phải kết luận hỗ trợ

Có nhiều khả năng:

1. Host chưa tồn tại.
2. Script kiểm tra quá sớm.
3. Template đặt sai vị trí hoặc host không hợp lệ.
4. HTML đi qua `innerHTML`.
5. Root là `closed`.
6. Parser không hỗ trợ DSD theo đường đó.

Do đó, chỉ dùng `.shadowRoot` để kiểm tra một **host open và đường parsing đã biết**, không coi nó là phép nhận diện tính năng bao quát mọi trường hợp.

## 12. Progressive enhancement và fallback

### 12.1. Cách chắc chắn cho nội dung cốt lõi: light DOM

```html
<article class="the-bai-hoc">
  <template shadowrootmode="open">
    <style>
      :host {
        display: block;
        border: 1px solid #777;
        padding: 1rem;
      }
    </style>

    <div>
      <slot name="tieu-de"></slot>
      <slot name="mo-ta"></slot>
      <slot name="hanh-dong"></slot>
    </div>
  </template>

  <h2 slot="tieu-de">Khám phá HTML</h2>
  <p slot="mo-ta">Làm quen với cấu trúc và biểu mẫu.</p>
  <a slot="hanh-dong" href="/hoc/html">Bắt đầu học</a>
</article>
```

**Có DSD:** light DOM được phân phối qua slot và có style của root.

**Không DSD:** template inert, nhưng heading/đoạn/link vẫn hiển thị theo cấu trúc HTML bình thường.

Không nhất thiết hai trạng thái phải **giống nhau từng pixel**. Mục tiêu ưu tiên là vẫn có thể đọc nội dung và thực hiện điều hướng.

### 12.2. Một mẫu không có fallback sẽ thất bại thế nào?

```html
<div>
  <template shadowrootmode="open">
    <h2>Bài học quan trọng</h2>
    <a href="/hoc/html">Mở bài</a>
  </template>
</div>
```

Nếu không có hỗ trợ DSD, heading và link chỉ nằm trong template inert. Người dùng có thể không thấy bất kỳ nội dung quan trọng nào.

Đừng đặt thông tin thiết yếu **chỉ** trong template nếu sản phẩm cần hỗ trợ môi trường không có DSD.

### 12.3. Fallback bằng JavaScript cho root `open`

Nếu môi trường chưa xử lý DSD nhưng vẫn có Shadow DOM imperative, script có thể chuyển template còn lại thành root.

```html
<article id="hoc-phan">
  <template shadowrootmode="open">
    <style>
      :host {
        display: block;
        border: 1px solid #777;
        padding: 1rem;
      }
    </style>
    <div>
      <slot name="tieu-de"></slot>
      <slot name="mo-ta"></slot>
    </div>
  </template>

  <h2 slot="tieu-de">Luyện tập HTML</h2>
  <p slot="mo-ta">Học bằng ví dụ dễ đọc.</p>
</article>

<script>
  const host = document.querySelector("#hoc-phan");

  // Chỉ áp dụng cho ví dụ root open.
  if (!host.shadowRoot) {
    const template = host.querySelector(
      ":scope > template[shadowrootmode='open']"
    );

    if (template && typeof host.attachShadow === "function") {
      const root = host.attachShadow({ mode: "open" });

      root.append(template.content.cloneNode(true));
      template.remove();
    }
  }
</script>
```

Ý nghĩa:

- **Có DSD:** `host.shadowRoot` đã tồn tại; script không tạo lại.
- **Không DSD nhưng có Shadow DOM API:** template vẫn có thể tồn tại; script clone nội dung vào root mới.
- **Không chạy JavaScript:** heading và đoạn mô tả vẫn ở light DOM.
- **Không có Shadow DOM API:** giao diện light DOM vẫn được đọc.

**Giới hạn:** Đây là fallback cho **một host có root open** và một template đơn giản. Nó không phải polyfill đầy đủ cho root `closed`, nhiều template, trường hợp parsing đặc biệt hoặc cấu trúc Shadow DOM phức tạp.

### 12.4. Phân biệt fallback của `<slot>` với fallback môi trường

```html
<slot name="mo-ta">Chưa có mô tả.</slot>
```

Đoạn “Chưa có mô tả” là **nội dung dự phòng của slot** khi root tồn tại nhưng slot không nhận được node light DOM phù hợp. Nó **không** bảo đảm hiển thị khi cả template bị giữ ở trạng thái inert do thiếu hỗ trợ DSD.

Vì vậy, fallback khi thiếu DSD cần tồn tại **ngoài template** hoặc qua một cơ chế HTML thông thường khác.

## 13. Ví dụ HTML hoàn chỉnh: thẻ học phần SSR-friendly

Lưu mã sau thành `dstore.html`, mở trong trình duyệt và thử tắt JavaScript.

Mục tiêu:

- Có hai thẻ bài học từ HTML ban đầu.
- Mỗi thẻ là host `<article>` có DSD `open`.
- Nội dung cốt lõi nằm trong light DOM.
- Shadow tree tạo bố cục bằng `<slot>`.
- Link `href` hoạt động khi không có JavaScript.
- CSS ngoài và CSS trong shadow tree có nhiệm vụ khác nhau.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành Declarative Shadow DOM</title>

  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 50rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    main {
      display: grid;
      gap: 1.25rem;
    }

    a:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Học phần HTML</h1>
    <p>
      Bản demo giữ thông tin trong light DOM để
      nội dung vẫn đọc được nếu thiếu DSD.
    </p>
  </header>

  <main>
    <section aria-labelledby="danh-sach">
      <h2 id="danh-sach">Các bài học</h2>

      <article
        id="the-html"
        class="the-bai-hoc"
        style="--mau-nhan: #075b8e"
      >
        <template shadowrootmode="open">
          <style>
            :host {
              display: block;
              box-sizing: border-box;
              border: 1px solid #777;
              border-radius: 0.75rem;
              padding: 1rem;
              margin-block: 1rem;
              background: #fafafa;
            }

            .noi-dung {
              display: grid;
              gap: 0.75rem;
            }

            ::slotted([slot="tieu-de"]) {
              margin: 0;
            }

            ::slotted([slot="hanh-dong"]) {
              color: var(--mau-nhan, blue);
              font-weight: 700;
            }
          </style>

          <div class="noi-dung">
            <slot name="tieu-de"></slot>
            <slot name="mo-ta"></slot>
            <slot name="hanh-dong"></slot>
          </div>
        </template>

        <h3 slot="tieu-de">Cấu trúc HTML và ngữ nghĩa</h3>
        <p slot="mo-ta">
          Học heading, đoạn văn, liên kết, bảng và
          các phần tử biểu mẫu có ý nghĩa rõ ràng.
        </p>
        <a slot="hanh-dong" href="#thuc-hanh">
          Đến phần thực hành
        </a>
      </article>

      <article
        id="the-form"
        class="the-bai-hoc"
        style="--mau-nhan: #17653d"
      >
        <template shadowrootmode="open">
          <style>
            :host {
              display: block;
              box-sizing: border-box;
              border: 1px solid #777;
              border-radius: 0.75rem;
              padding: 1rem;
            }

            .noi-dung {
              display: grid;
              gap: 0.75rem;
            }

            ::slotted([slot="tieu-de"]) {
              margin: 0;
            }

            ::slotted([slot="hanh-dong"]) {
              color: var(--mau-nhan, blue);
              font-weight: 700;
            }
          </style>

          <div class="noi-dung">
            <slot name="tieu-de"></slot>
            <slot name="mo-ta"></slot>
            <slot name="hanh-dong"></slot>
          </div>
        </template>

        <h3 slot="tieu-de">Biểu mẫu HTML</h3>
        <p slot="mo-ta">
          Luyện label, input, fieldset và xác thực
          dữ liệu đúng ngữ nghĩa.
        </p>
        <a slot="hanh-dong" href="#thuc-hanh">
          Đến phần thực hành
        </a>
      </article>
    </section>

    <section id="thuc-hanh" aria-labelledby="tieu-de-thuc-hanh">
      <h2 id="tieu-de-thuc-hanh">Thực hành</h2>
      <p>
        Mở DevTools và kiểm tra shadowRoot của hai thẻ.
        Dùng Tab để đi đến liên kết trong từng thẻ.
      </p>
      <p>
        Thử không JavaScript hoặc một môi trường thiếu
        DSD: tiêu đề, mô tả và liên kết cốt lõi phải
        còn đọc và sử dụng được.
      </p>
    </section>
  </main>

  <footer>
    <p>Trang ví dụ không gửi dữ liệu lên máy chủ.</p>
  </footer>
</body>
</html>
```

### 13.1. Vì sao đây là một ví dụ progressive enhancement?

Trên môi trường DSD hỗ trợ, thẻ bài học có shadow tree và style riêng. Trên môi trường thiếu DSD, nội dung light DOM là HTML bình thường và link vẫn điều hướng được.

**Cấu trúc chính không phụ thuộc JS**, nên một lỗi tải script không tự làm biến mất bài học.

### 13.2. Không nhầm `slot` với nội dung bị nhân đôi

Light DOM vẫn nằm trong DOM gốc; khi root tồn tại, các phần tử được **phân phối** vào vị trí slot để hiển thị. Đây không phải hai bản sao `<h3>` độc lập. Kiểm thử nên xác nhận không xuất hiện hai lần nội dung vì một cơ chế render tùy biến khác vô tình tạo bản sao.

### 13.3. Nếu CSS ngoài lỗi?

Ngay cả khi stylesheet của body không áp dụng, heading là heading, đoạn văn là `<p>` và link có `href`. Style trong shadow root có thể vẫn tồn tại nếu markup DSD được phân tích. Nhưng giao diện không nên dựa vào font hoặc ảnh ngoài để truyền đạt toàn bộ ý nghĩa.

### 13.4. Nếu DSD không hoạt động?

Template chứa bố cục shadow trở thành inert. Nội dung light DOM vẫn hiện theo luồng HTML, có thể kém đẹp hơn nhưng **không mất thông tin chính**.

Trong trường hợp cần bảo đảm layout giống nhau, có thể thêm CSS fallback bên ngoài; tuy nhiên phải kiểm tra nó không làm ảnh hưởng bố cục khi DSD hoạt động.

## 14. Quan sát DSD trong DevTools

### 14.1. Kiểm tra root mở

```js
const host = document.querySelector("#the-html");

console.log(host.shadowRoot);
```

Nếu DSD được parser tạo thành công ở mode `open`, kết quả là một `ShadowRoot`.

Nếu `null`, đừng kết luận ngay trình duyệt không có tính năng; phải xét đường parser, host, mode và thời điểm.

### 14.2. Kiểm tra cấu trúc shadow

```js
const host = document.querySelector("#the-html");
const root = host.shadowRoot;

if (root) {
  console.log(root.querySelector(".noi-dung"));
  console.log(root.querySelectorAll("slot").length);
}
```

Trong ví dụ, kỳ vọng có một `.noi-dung` và ba slot.

### 14.3. Vì sao `document.querySelector()` không tìm thấy phần tử nội bộ?

```js
console.log(
  document.querySelector("#the-html .noi-dung")
);
```

Selector thông thường từ document không đi xuyên shadow boundary để tìm hậu duệ nằm trong shadow tree.

Muốn truy cập qua root `open`:

```js
const host = document.querySelector("#the-html");

console.log(host.shadowRoot?.querySelector(".noi-dung"));
```

### 14.4. Light DOM vẫn là con của host

```js
const host = document.querySelector("#the-html");

console.log(host.querySelector('h3[slot="tieu-de"]'));
console.log(host.querySelector('a[slot="hanh-dong"]'));
```

Đây là các node light DOM. Chúng vẫn thuộc host và chỉ được phân phối qua slot trong cách hiển thị.

### 14.5. Kiểm tra phân phối slot

```js
const host = document.querySelector("#the-html");

const slot = host.shadowRoot?.querySelector(
  'slot[name="tieu-de"]'
);

console.log(slot?.assignedElements());
```

Kết quả dự kiến chứa heading `<h3 slot="tieu-de">` nếu root và slot được tạo đúng.

### 14.6. Thử không DSD

Nếu môi trường không hỗ trợ declarative root, bạn có thể kiểm tra light DOM:

```js
const host = document.querySelector("#the-html");

console.log(host.querySelector("h3")?.textContent.trim());
console.log(host.querySelector("a")?.getAttribute("href"));
```

Heading và link tồn tại vì nằm **ngoài template**. Tuy nhiên, nên kiểm tra bằng bàn phím thay vì chỉ dừng ở Console.

### 14.7. Kiểm tra Accessibility Tree

Trong DevTools khi có hỗ trợ, quan sát:

- Heading của thẻ vẫn là heading.
- Link có tên “Đến phần thực hành”.
- Focus indicator xuất hiện khi Tab tới link.
- Thứ tự đọc giữa hai bài hợp lý.
- Không có phần tử quan trọng bị ẩn hoàn toàn do slot đặt sai.
- Không xuất hiện hai bản nội dung khi có fallback.

Bổ sung kiểm thử với trình đọc màn hình và trình duyệt mục tiêu khi sản phẩm yêu cầu.

## 15. Các lỗi và hiểu nhầm thường gặp

| Hiểu nhầm hoặc lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Nghĩ `<template>` thường tự tạo shadow root | Nội dung inert, không có root. | Dùng `shadowrootmode` trong đường parsing hỗ trợ. |
| Viết `shadowroot="open"` từ tài liệu cũ | Cú pháp không phải chuẩn hiện hành. | Dùng `shadowrootmode="open"`. |
| Đặt template ở vị trí không thích hợp | Parser không tạo root mong đợi. | Chọn host hợp lệ, kiểm tra DOM thực tế. |
| Nghĩ gán `innerHTML` tương đương HTML ban đầu | Không tự tạo DSD như mong đợi. | Dùng SSR/đường parsing phù hợp hoặc API imperative có kiểm tra. |
| Tạo template bằng `createElement` rồi `append` | Không tự kích hoạt DSD parser. | Gọi `attachShadow()` theo logic thích hợp. |
| Gọi `attachShadow()` vô điều kiện khi hydrate | Có thể làm mất nội dung DSD. | Kiểm tra root đã có và giữ cấu trúc SSR. |
| Dùng `host.shadowRoot === null` để kết luận trình duyệt không hỗ trợ | Sai khi root `closed` hoặc đường parsing khác. | Xác định rõ mode/đường render/thời điểm. |
| Đặt mọi nội dung trong template | Không hỗ trợ DSD thì nội dung có thể biến mất. | Giữ nội dung thiết yếu ngoài template hoặc có fallback. |
| Nghĩ slot fallback là fallback môi trường | Template inert thì slot cũng không hoạt động. | Dùng light DOM độc lập khi cần. |
| Sai tên `slot`/`name` | Nội dung không ở vị trí hiển thị mong đợi. | Khớp tên và kiểm tra `assignedElements()`. |
| Coi slotted node thành con của shadow root | DOM API/selector hoạt động khác dự đoán. | Phân biệt light DOM và shadow tree. |
| Dùng `::slotted()` như selector hậu duệ tùy ý | Style không áp dụng như mong muốn. | Chỉ target phần tử slotted trực tiếp. |
| Coi Shadow DOM ngăn mọi CSS từ ngoài | Quên kế thừa/custom properties. | Hiểu phạm vi style và điểm cấu hình. |
| Dùng root `closed` để chứa bí mật | Không có bảo vệ bảo mật thật. | Không nhúng secret, có xác thực/phân quyền. |
| Quên label của input bên trong shadow | Trường khó sử dụng với công nghệ hỗ trợ. | Dùng label và input trong cây thích hợp. |
| Chỉ nhìn `document.activeElement` | Có thể thấy host thay vì control nội bộ. | Xét `shadowRoot.activeElement` khi root open. |
| Nghĩ DSD tự hydrate thành phần | Nút nghiệp vụ vẫn thiếu logic. | Bổ sung JS có kiểm soát, không xóa DOM đã render. |
| Không thử trình duyệt cũ/webview | Nội dung template có thể inert. | Kiểm thử môi trường mục tiêu và fallback. |
| Không kiểm thử khi JS lỗi | Có thể mất tương tác nâng cao. | Giữ link/form native làm chức năng cốt lõi. |
| Coi DSD là iframe | Sai ranh giới tài liệu và an ninh. | Chọn công nghệ phù hợp yêu cầu cách ly. |

## 16. Bài tập thực hành

Làm trước khi xem đáp án. Các đường dẫn trong ví dụ là giả định.

### Bài 1 — Viết DSD tối thiểu

Tạo `<section id="hoc-phan">` làm host, chứa root `open` và đoạn văn “Nội dung học phần”. Không dùng JavaScript. Viết lệnh Console để kiểm tra đoạn văn trong shadow root.

### Bài 2 — Phân biệt hai loại template

Cho:

```html
<div id="a">
  <template>
    <p>Mẫu A</p>
  </template>
</div>

<div id="b">
  <template shadowrootmode="open">
    <p>Mẫu B</p>
  </template>
</div>
```

Trong trình duyệt hỗ trợ DSD khi parsing HTML ban đầu:

1. Host nào có thể có shadow root?
2. Template nào vẫn inert thông thường?
3. Vì sao hai kết quả khác nhau?

### Bài 3 — Lỗi `innerHTML`

Một ứng dụng dùng:

```js
document.querySelector("#vung").innerHTML = `
  <div id="the">
    <template shadowrootmode="open">
      <p>Chào bạn</p>
    </template>
  </div>
`;
```

Tác giả cho rằng `#the` luôn có `.shadowRoot`. Hãy giải thích vì sao không bảo đảm; đưa ra hai cách khác nhau để giải quyết, một bằng SSR và một bằng JS.

### Bài 4 — Nội dung dự phòng

Sửa:

```html
<div>
  <template shadowrootmode="open">
    <h2>Thực hành HTML</h2>
    <a href="/hoc">Mở bài</a>
  </template>
</div>
```

để vẫn có heading và link ở light DOM khi không hỗ trợ DSD, đồng thời hiển thị chúng qua slot khi có DSD.

### Bài 5 — Mode `open` và `closed`

1. `host.shadowRoot` trả gì với root `open` và `closed` đã được parser tạo?
2. `closed` có bảo vệ API key không?
3. Mode nào thuận tiện hơn nếu JavaScript cần nâng cấp cấu trúc server-rendered?

### Bài 6 — Slot và `::slotted()`

Cho shadow template có:

```html
<style>
  ::slotted(h2) { color: green; }
</style>

<slot name="tieu-de"></slot>
```

Light DOM:

```html
<h2 slot="tieu-de"><span>HTML</span></h2>
```

Xác định node được phân phối vào slot, selector nào style được phần tử đó và vì sao `::slotted(h2 span)` không phải cách chọn mọi hậu duệ của node slotted.

### Bài 7 — Lỗi hydration

Server gửi:

```html
<hoc-phan-card>
  <template shadowrootmode="open">
    <p>Thẻ bài học từ máy chủ</p>
  </template>
</hoc-phan-card>
```

Client định nghĩa:

```js
class HocPhanCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }
}
```

Nêu nguy cơ. Hãy viết lại ý tưởng constructor để giữ root `open` đã được parser tạo, chỉ tạo mới khi thực sự cần.

### Bài 8 — Kế hoạch kiểm thử môi trường

Lập tám phép kiểm thử cho một thẻ bài học DSD, phải bao gồm: HTML tải ban đầu, `innerHTML`, không JavaScript, môi trường thiếu DSD, slot, focus/bàn phím, Accessibility Tree, CSS hoặc tài nguyên ngoài tải chậm.

---

## 17. Đáp án tự đối chiếu

### Đáp án bài 1

```html
<section id="hoc-phan">
  <template shadowrootmode="open">
    <p>Nội dung học phần</p>
  </template>
</section>
```

Kiểm tra:

```js
const host = document.querySelector("#hoc-phan");

console.log(host.shadowRoot);
console.log(host.shadowRoot?.querySelector("p")?.textContent);
```

Trong môi trường DSD `open` được parser xử lý, root tồn tại và đoạn văn có nội dung đã khai báo.

### Đáp án bài 2

Host `#b` có thể có shadow root nhờ `shadowrootmode="open"`. Template của `#a` là template inert thông thường. Sự khác biệt đến từ thuộc tính khai báo và thuật toán HTML parser trong môi trường hỗ trợ.

### Đáp án bài 3

`innerHTML` thông thường không bảo đảm tạo DSD như parser tài liệu ban đầu.

Hai cách:

- Đưa markup DSD vào HTML server-rendered được parser xử lý theo đường hỗ trợ.
- Dùng JavaScript `attachShadow({mode:"open"})`, tạo node hoặc clone nội dung từ template phù hợp rồi đưa vào root; trước đó phải kiểm tra root chưa tồn tại.

Không chèn HTML không tin cậy vào DOM mà không xử lý an toàn.

### Đáp án bài 4

```html
<article class="the">
  <template shadowrootmode="open">
    <div>
      <slot name="tieu-de"></slot>
      <slot name="lien-ket"></slot>
    </div>
  </template>

  <h2 slot="tieu-de">Thực hành HTML</h2>
  <a slot="lien-ket" href="/hoc">Mở bài</a>
</article>
```

Có DSD: hai light DOM node được phân phối qua slot. Không DSD: heading và link vẫn nằm ngoài template, đọc và sử dụng được.

### Đáp án bài 5

- Root `open`: `.shadowRoot` trả một đối tượng ShadowRoot.
- Root `closed`: `.shadowRoot` trả `null` từ script bên ngoài.
- `closed` không bảo vệ API key hay dữ liệu bí mật.
- Với nhu cầu hydrate/kiểm thử, root `open` thuận tiện hơn.

### Đáp án bài 6

`<h2 slot="tieu-de">` là phần tử được phân phối. `::slotted(h2)` có thể áp dụng style cho chính `<h2>` được slot. Không thể coi `::slotted(h2 span)` là selector đi sâu vào các phần tử con của light DOM một cách tùy ý.

### Đáp án bài 7

`attachShadow()` vô điều kiện có thể xung đột với root DSD đã có hoặc làm mất nội dung SSR theo quy tắc API. Với root `open`, sửa thành:

```js
class HocPhanCard extends HTMLElement {
  constructor() {
    super();

    if (!this.shadowRoot) {
      const root = this.attachShadow({ mode: "open" });
      root.innerHTML = "<slot></slot>";
    }
  }
}
```

Phép kiểm `.shadowRoot` chỉ được hiểu theo tình huống **root open** của bài tập; không dùng nó làm bằng chứng tổng quát cho root `closed`.

### Đáp án bài 8

Một kế hoạch:

1. Mở HTML có DSD được server trả trực tiếp, kiểm tra root tồn tại.
2. Thử gán cùng chuỗi qua `innerHTML`, so sánh hành vi.
3. Tắt JavaScript: nội dung/đường link cốt lõi vẫn dùng được.
4. Thử môi trường thiếu DSD: light DOM fallback vẫn có heading và link.
5. Dùng `assignedElements()` kiểm tra nội dung slot.
6. Dùng Tab/Enter kiểm tra link và focus indicator.
7. Kiểm tra Accessibility Tree và trình đọc màn hình cho heading, link, thứ tự đọc.
8. Tắt CSS ngoài hoặc giả lập ảnh/font lỗi: nội dung không mất ý nghĩa.
9. Thử màn hình hẹp và mức zoom lớn.
10. Nếu có custom element, bảo đảm hydrate không xóa root SSR đã có.

## 18. Checklist trước khi triển khai

1. **Thật sự cần Shadow DOM không?** Nếu chỉ cần tái sử dụng một đoạn HTML, template thường có thể đủ.
2. **HTML được parse theo đường nào?** Phân biệt tải tài liệu/SSR với `innerHTML`.
3. **Host có hợp lệ không?** Đừng nhét template vào phần tử không được phép chứa con.
4. **Thuộc tính đúng chưa?** `shadowrootmode="open"`/`"closed"`, không dùng cú pháp thử nghiệm cũ.
5. **Một host có một root đúng mục tiêu chưa?** Tránh khai báo cạnh tranh.
6. **Mode phục vụ mục tiêu gì?** `open` dễ kiểm tra; `closed` không phải bảo mật.
7. **Nội dung cốt lõi vẫn có thể đọc khi thiếu DSD?** Ưu tiên light DOM hoặc một đường HTML thay thế.
8. **Slot được khớp đúng chưa?** Kiểm tra tên và nội dung phân phối.
9. **Ngữ nghĩa HTML còn đúng chưa?** Heading, link, form control và label phải có vai trò thật.
10. **Style có đúng phạm vi không?** Hiểu `:host`, `::slotted()` và kế thừa/custom properties.
11. **Hydration có giữ root SSR không?** Tránh tạo lại shadow tree vô điều kiện.
12. **Không JS thì sao?** DSD có thể render, nhưng logic nghiệp vụ không tự xuất hiện.
13. **Đã thử môi trường thiếu DSD chưa?** Không coi khả năng hỗ trợ phiên bản này là hiển nhiên.
14. **Đã thử bàn phím/công nghệ hỗ trợ chưa?** Quan sát focus, heading và tên control.
15. **Dữ liệu được đưa vào HTML có an toàn không?** Shadow DOM không ngăn XSS hoặc tách origin.
16. **Khi mạng/tài nguyên tải chậm, nội dung còn hữu ích không?** Dùng HTML ngữ nghĩa và fallback trước, nâng cấp sau.

## 19. Tài liệu tham khảo

- [MDN – Using shadow DOM](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_shadow_DOM): host, root, style và API Shadow DOM.
- [MDN – `<template>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template): template và cú pháp declarative shadow root.
- [MDN – `<slot>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/slot): slot có tên, slot mặc định và fallback.
- [MDN – `ShadowRoot`](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot): truy cập root và các thuộc tính.
- [WHATWG HTML Living Standard – The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element): mô hình parser và template.
- [WHATWG DOM Standard – Shadow trees](https://dom.spec.whatwg.org/#shadow-trees): shadow host, shadow root và quan hệ cây.

**Ghi nhớ cốt lõi:** Declarative Shadow DOM cho phép **khai báo shadow root bằng HTML** để trình duyệt dựng cấu trúc giao diện ngay trong quá trình parsing, đặc biệt hữu ích với SSR. Tuy nhiên, kết quả phụ thuộc **môi trường hỗ trợ, host hợp lệ và cách markup được phân tích**. Để xây dựng trang HTML đáng tin cậy, hãy giữ nội dung thiết yếu trong light DOM hoặc có fallback rõ ràng, tránh ghi đè root đã được máy chủ dựng, và luôn kiểm thử DOM, bàn phím và khả năng tiếp cận.
