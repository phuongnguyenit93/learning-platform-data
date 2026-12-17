# Phân biệt sao chép và tuần tự hóa shadow root qua shadowrootclonable và shadowrootserializable

Một giao diện có thể sử dụng **Shadow DOM** để nhóm phần đánh dấu, kiểu dáng và hành vi riêng của một thành phần. Khi cần tái sử dụng thành phần, chúng ta thường **sao chép nút DOM**; khi cần lưu, truyền hoặc tạo HTML ban đầu, chúng ta thường **tuần tự hóa cây DOM thành chuỗi HTML**. Hai công việc này nhìn giống nhau vì đều muốn “giữ lại nội dung” nhưng thực chất sử dụng **hai cơ chế khác nhau**.

HTML hỗ trợ hai thuộc tính Boolean trên `<template>` tạo **Declarative Shadow DOM**:

- `shadowrootclonable`: đánh dấu shadow root được phép **đi theo bản sao của shadow host**, chẳng hạn khi dùng `cloneNode()` hoặc `importNode()`.
- `shadowrootserializable`: đánh dấu shadow root được phép **xuất ra chuỗi HTML** khi gọi `getHTML({ serializableShadowRoots: true })`.

**Một thuộc tính không tự bật thuộc tính còn lại.** Sao chép là tạo các **nút mới trong DOM**; tuần tự hóa là tạo **văn bản HTML**. Cả hai cũng không đồng nghĩa với việc lưu trạng thái JavaScript, sao chép event listener hoặc bảo mật dữ liệu bên trong shadow tree.

Bài này thuộc chương **Template và cấu trúc tái sử dụng**, module **WEB_HTML**. Mục tiêu của module là xây dựng HTML đúng ngữ nghĩa, dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Trong bài này, các thuộc tính mới được đặt vào đúng bối cảnh: **parser tạo shadow root**, trình duyệt hiển thị nội dung và các thao tác sao chép/tuần tự hóa có phạm vi rõ ràng.

Sau bài học, bạn có thể:

1. Phân biệt **light DOM**, **shadow tree**, **shadow host**, `<template>` thông thường và Declarative Shadow DOM.
2. Viết đúng `shadowrootmode="open"` hoặc `"closed"` cùng `shadowrootclonable`, `shadowrootserializable`.
3. Dự đoán `cloneNode()`, `Document.importNode()`, `innerHTML` và `Element.getHTML()` sẽ xử lý shadow root thế nào.
4. Tạo shadow root bằng `attachShadow({ mode, clonable, serializable })` và hiểu điểm tương ứng với khai báo HTML.
5. Kiểm tra bốn tổ hợp bật/tắt clonable–serializable mà không nhầm lẫn với chế độ `open`/`closed`.
6. Thiết kế nội dung có ngữ nghĩa và **phương án sử dụng khi JavaScript, CSS, tài nguyên hoặc API mới không sẵn có**.

## 1. Vì sao một phần tử có thể có hai cây nội dung?

Trong DOM thông thường, các phần tử con trực tiếp của một element tạo thành **light DOM**. Với Shadow DOM, một **shadow host** có thể sở hữu thêm một **shadow root** riêng. Những nút bên trong shadow root không phải là các `childNodes` light DOM thông thường của host.

Ví dụ hình dung:

```text
<course-card>  ← shadow host
│
├── Light DOM:
│   └── <span slot="name">Bài học HTML</span>
│
└── ShadowRoot (open)
    ├── <style>...</style>
    └── <article>
          <h2><slot name="name">Chưa có tên</slot></h2>
          <p>Cấu trúc tài liệu có ý nghĩa.</p>
        </article>
```

Trong cấu trúc này, `<slot>` tạo **vị trí hiển thị nội dung từ light DOM**. Dòng chữ “Bài học HTML” vẫn là nút của light DOM; nó **không bị chuyển hẳn vào shadow tree** khi trình duyệt phân phối nội dung vào slot.

Vì vậy, câu hỏi “sao chép card” gồm nhiều lớp:

- Có sao chép **host** không?
- Có sao chép **các light DOM children** của host không?
- Có sao chép **shadow root** và các nút thuộc shadow tree không?
- Có giữ event listener, đối tượng JavaScript, trạng thái lấy từ server và những tài nguyên đã tải không?

`shadowrootclonable` chủ yếu giải quyết **câu hỏi thứ ba** trong quy trình clone node. Nó không giải quyết hết những câu hỏi còn lại.

### 1.1. Shadow DOM không chỉ dành cho custom element

Một host có thể là phần tử thông thường hỗ trợ gắn shadow root, chẳng hạn `<div>`. Không nhất thiết phải đăng ký custom element để học hai thuộc tính này:

```javascript
const host = document.createElement("div");
const root = host.attachShadow({ mode: "open" });

const message = document.createElement("p");
message.textContent = "Nội dung trong shadow root";
root.append(message);
```

Nếu muốn xây thành phần tùy chỉnh có vòng đời riêng, có thể dùng Custom Elements, nhưng đó là một chủ đề bổ sung. Trong bài này, dùng phần tử thông thường giúp tập trung vào **shadow root và hai cơ chế bảo tồn nó**.

## 2. Declarative Shadow DOM: parser tạo root từ template

Một `<template>` thông thường giữ nội dung mẫu trong `template.content`; phần nội dung đó **không hiển thị ngay** và có thể được sao chép, nhập hoặc gắn vào DOM sau này.

Tuy nhiên, `<template shadowrootmode="open">` ở vị trí hợp lệ, được trình phân tích HTML xử lý theo **Declarative Shadow DOM**, có tác dụng khác: trình duyệt tạo **shadow root gắn lên phần tử cha** và đưa nội dung của template vào root đó.

Ví dụ:

```html
<div id="note-host">
  <template shadowrootmode="open">
    <style>
      :host { display: block; }
      p { border-left: 3px solid #555; padding-left: 1rem; }
    </style>
    <p>Đây là ghi chú bên trong shadow tree.</p>
  </template>
</div>
```

Sau khi browser **phân tích tài liệu HTML đầu vào** trong môi trường hỗ trợ, mô hình khái niệm là:

```text
<div id="note-host">
  ShadowRoot (open)
    ├── <style>...</style>
    └── <p>Đây là ghi chú...</p>
</div>
```

`<template shadowrootmode="open">` **không còn là một template child thông thường của host sau khi được parser tiêu thụ**. Muốn kiểm tra kết quả, hãy chọn host rồi đọc `host.shadowRoot` nếu root ở chế độ open.

### 2.1. Điều kiện cốt lõi: phải có shadowrootmode hợp lệ

Hai giá trị được dùng để tạo Declarative Shadow DOM là:

```html
<template shadowrootmode="open">...</template>
<template shadowrootmode="closed">...</template>
```

Nếu template **thiếu** `shadowrootmode` hoặc có giá trị không hợp lệ, nó không tự biến thành Declarative Shadow DOM; trình duyệt thường giữ nó như một `HTMLTemplateElement` bình thường.

Điều này giải thích vì sao chỉ viết:

```html
<template shadowrootclonable shadowrootserializable>
  <p>Chưa tạo shadow root vì thiếu shadowrootmode.</p>
</template>
```

là **không đủ** để có một shadow root được đánh dấu clonable hoặc serializable. Hai thuộc tính ấy bổ sung cho **quá trình tạo shadow root**, không biến template thường thành root khi thiếu chế độ.

### 2.2. Vai trò của template thường và template khai báo shadow

| Mẫu | Trạng thái sau phân tích HTML | Công việc chính |
| --- | --- | --- |
| `<template id="x">...` | Có thể lấy `document.querySelector("#x").content` | Giữ DOM mẫu chưa gắn vào trang. |
| `<template shadowrootmode="open">...` | Parser tạo một shadow root trên host khi điều kiện phù hợp | Khai báo shadow tree trực tiếp trong HTML. |
| `<template shadowrootmode="open" shadowrootclonable>...` | Root được đánh dấu clonable | Cho phép root được sao chép cùng host. |
| `<template shadowrootmode="open" shadowrootserializable>...` | Root được đánh dấu serializable | Cho phép root đi vào kết quả `getHTML()` theo tùy chọn. |

**Không nhầm `template.content.cloneNode(true)` với `host.cloneNode(true)`.** Một bên sao chép nội dung của template thông thường, bên kia sao chép host có thể mang shadow root thật.

## 3. Hai thuộc tính là hai công tắc độc lập

Mẫu khai báo có cả hai thuộc tính:

```html
<article id="article-host">
  <template
    shadowrootmode="open"
    shadowrootclonable
    shadowrootserializable
  >
    <h2>Mẹo đọc HTML</h2>
    <p>Dùng tiêu đề theo thứ bậc hợp lý.</p>
  </template>
</article>
```

Cách hiểu chính xác:

- `shadowrootclonable` đặt **cờ clonable** của `ShadowRoot` thành `true`.
- `shadowrootserializable` đặt **cờ serializable** của `ShadowRoot` thành `true`.
- `shadowrootmode="open"` cho phép truy cập root qua `host.shadowRoot` ở những ngữ cảnh phù hợp.
- Các cờ này được thiết lập **khi tạo shadow root**; không phải chỉ cần đặt thuộc tính bất kỳ lên host sau đó.

### 3.1. Bảng bốn tổ hợp

| Khai báo trên template tạo shadow root | Sao chép root với host? | Được chọn khi getHTML dùng serializableShadowRoots? |
| --- | --- | --- |
| Không có cả hai cờ | **Không** theo cơ chế clone root | **Không** theo lựa chọn serializable tự động |
| Chỉ `shadowrootclonable` | **Có** | **Không** chỉ vì root clonable |
| Chỉ `shadowrootserializable` | **Không** chỉ vì root serializable | **Có** |
| Có **cả hai** | **Có** | **Có** |

Hai cột phải được kiểm tra riêng. Không suy diễn rằng “serializable” là “có thể clone” hoặc “clonable” là “tự xuất ra HTML”.

**Ngoại lệ về xuất HTML tường minh:** `getHTML({ shadowRoots: [root] })` có thể xuất một root được cung cấp trong mảng, **bất kể** cờ `serializable` của root. Điều này không làm cho cờ clonable và serializable trở thành một; đó là **một cách chỉ định root cụ thể** trong API tuần tự hóa.

### 3.2. Thuộc tính Boolean: false vẫn là bật

Cả `shadowrootclonable` và `shadowrootserializable` là **thuộc tính Boolean** trên template:

```html
<!-- Bật clonable và serializable. -->
<template shadowrootmode="open"
          shadowrootclonable
          shadowrootserializable>
</template>

<!-- Vẫn bật cả hai vì thuộc tính có mặt. -->
<template shadowrootmode="open"
          shadowrootclonable="false"
          shadowrootserializable="false">
</template>

<!-- Muốn tắt một cờ, bỏ thuộc tính đó khi tạo root. -->
<template shadowrootmode="open" shadowrootclonable>
</template>
```

Không dùng `="false"` để tắt thuộc tính Boolean. Với API tạo root bằng JavaScript, lại sử dụng các **giá trị Boolean thật** như `clonable: false` hoặc `serializable: false`.

## 4. shadowrootclonable: sao chép host mang theo shadow root

`cloneNode()` tạo **nút DOM mới**. Khi shadow host có root với cờ `clonable: true`, thuật toán clone host cũng tạo bản sao cho **shadow root và nội dung của shadow tree**. Khi root không clonable, bản sao host **không tự có shadow root**, dù gọi `cloneNode(true)`.

Ví dụ Declarative Shadow DOM:

```html
<section id="sample">
  <div id="card-source">
    <template shadowrootmode="open" shadowrootclonable>
      <p>Ghi chú trong shadow tree.</p>
    </template>
    <span>Dòng light DOM của card.</span>
  </div>
</section>

<section id="copies" aria-label="Các bản sao"></section>
```

```javascript
const source = document.getElementById("card-source");
const copies = document.getElementById("copies");

if (source && copies) {
  const clone = source.cloneNode(true);
  clone.removeAttribute("id"); // Tránh trùng ID với host gốc.
  copies.append(clone);

  console.log(Boolean(source.shadowRoot)); // true (mode="open")
  console.log(Boolean(clone.shadowRoot));  // true nếu clonable được hỗ trợ
}
```

Ở môi trường hỗ trợ:

1. `source` là một host có root open.
2. Parser đã gắn root và cờ clonable do template khai báo.
3. `cloneNode(true)` tạo host mới, sao chép light DOM descendants.
4. **Vì root clonable**, bản sao host còn có một shadow root mới chứa nội dung shadow tương ứng.
5. `clone.shadowRoot` là **đối tượng root khác** với `source.shadowRoot`; không phải hai host chia sẻ một đối tượng ShadowRoot.

Nếu loại bỏ `shadowrootclonable` khỏi HTML, bước 4 **không còn được bảo đảm bởi clone của host**. `cloneNode(true)` không tự “đào sâu vào shadow tree” chỉ vì tham số `true`.

### 4.1. deep=true là gì, có thay clonable được không?

Tham số `deep` của `cloneNode(deep)` chủ yếu quyết định việc sao chép **hệ con thông thường** của node. Cơ chế sao chép **shadow root của host** dựa trên cờ `clonable` riêng.

```javascript
const fullCopy = source.cloneNode(true);
const shallowCopy = source.cloneNode(false);
```

- Với `deep=true`, light DOM descendants được sao chép.
- Với `deep=false`, light DOM descendants thông thường không được sao chép.
- **Điểm tinh tế theo thuật toán DOM hiện hành:** nếu root của host được đánh dấu clonable, shadow root và các nút của shadow tree **vẫn được sao chép** ngay cả khi host được clone theo kiểu shallow. Vì vậy, không dùng `cloneNode(false)` để thay cho cách cố ý “bỏ shadow root”.
- Nếu root **không clonable**, shadow root không tự đi theo host ở cả hai trường hợp.

Khi cần một bản sao thành phần có đủ **nội dung light DOM để phân phối vào slot**, `cloneNode(true)` thường phù hợp hơn. Nếu chỉ clone shallow, shadow tree vẫn có thể xuất hiện nhưng slot của nó không còn nội dung light DOM từ bản gốc.

### 4.2. importNode cũng là một kiểu clone

`Document.importNode(node, deep)` tạo bản sao của một node trong **bối cảnh document đích**. Nếu host gốc có shadow root clonable, việc import cũng có thể mang theo bản sao shadow root:

```javascript
const imported = document.importNode(source, true);

// Nếu source có root clonable, imported cũng có shadow root.
console.log(imported.shadowRoot !== null);
```

Đây là **sao chép** giữa bối cảnh tài liệu, không phải gửi chuỗi HTML. Đừng nhầm `importNode()` với `getHTML()`.

### 4.3. Không clone chính đối tượng ShadowRoot

```javascript
const root = source.shadowRoot;

// KHÔNG làm: ShadowRoot không phải node có thể clone trực tiếp theo API này.
// const copyRoot = root.cloneNode(true);

// Đúng ý định: clone shadow host có root clonable.
const copyHost = source.cloneNode(true);
```

Theo thuật toán DOM, gọi `cloneNode()` **trực tiếp trên ShadowRoot** không phải cách hỗ trợ để sao chép nó. Quyền được clone được xét **khi clone host**.

## 5. shadowrootserializable: tạo chuỗi HTML có mô tả shadow tree

Tuần tự hóa (serialization) chuyển cấu trúc DOM thành **chuỗi đánh dấu HTML**. Mặc định, nhiều cách đọc HTML như `element.innerHTML`, `element.outerHTML` hoặc `element.getHTML()` **không đưa shadow root vào kết quả**.

Để xuất những shadow root được đánh dấu `serializable`, dùng API:

```javascript
const html = container.getHTML({
  serializableShadowRoots: true
});
```

Trong đó `container` là một phần tử **chứa các shadow host bên trong**. Tùy chọn `serializableShadowRoots: true` yêu cầu serializer đưa những root được đánh dấu serializable vào output.

Ví dụ:

```html
<div id="serialization-container">
  <div id="serialize-host">
    <template shadowrootmode="open" shadowrootserializable>
      <strong>Nội dung nằm trong shadow root.</strong>
    </template>
    <span>Nội dung light DOM.</span>
  </div>
</div>
```

```javascript
const container = document.getElementById("serialization-container");
const host = document.getElementById("serialize-host");

if (container && host && typeof container.getHTML === "function") {
  const ordinary = container.innerHTML;
  const enhanced = container.getHTML({
    serializableShadowRoots: true
  });

  console.log("ordinary có template shadowrootmode?",
    ordinary.includes("shadowrootmode"));
  console.log("enhanced có template shadowrootmode?",
    enhanced.includes("shadowrootmode"));
}
```

Trong trình duyệt hỗ trợ Declarative Shadow DOM và `getHTML()`:

- `container.innerHTML` chỉ biểu diễn phần light DOM của các phần tử bên trong container, **không bao gồm root đã gắn trên host**.
- `container.getHTML({ serializableShadowRoots: true })` có thể trả về **HTML biểu diễn shadow root** bằng một `<template shadowrootmode="open" ...>` bên trong host.
- `host.shadowRoot.serializable` là `true` vì parser tạo root với thuộc tính `shadowrootserializable`.
- Việc gọi `getHTML()` **không tạo thêm DOM node** hoặc bản sao host; nó trả về **chuỗi**.

### 5.1. Output được biểu diễn bằng template khai báo

Kết quả có dạng khái niệm:

```html
<div id="serialize-host">
  <template shadowrootmode="open" shadowrootserializable="">
    <strong>Nội dung nằm trong shadow root.</strong>
  </template>
  <span>Nội dung light DOM.</span>
</div>
```

HTML serializer có thể chọn cách ghi dấu nháy/khoảng trắng/escape khác với mã nguồn, nên **đừng so sánh từng byte của chuỗi** như một cách chứng minh các node hoàn toàn giống nhau. Quan trọng là: shadow tree được xuất thành **mẫu Declarative Shadow DOM có thể được parser phù hợp diễn giải lại**.

Khi root có cả `clonable` và `serializable`, chuỗi kết quả có thể biểu diễn cả hai thuộc tính trong template:

```html
<template
  shadowrootmode="open"
  shadowrootclonable=""
  shadowrootserializable=""
>
  <p>Phần được xuất từ shadow root.</p>
</template>
```

Đây là **kết quả biểu diễn bằng HTML**, không phải cơ chế copy root trong DOM đang chạy.

### 5.2. Vì sao nên chọn một container bao quanh host?

Các phương thức serialize HTML fragment thường trả về **nội dung của đối tượng được gọi**, không nhất thiết cả chính thẻ bao ngoài. Để xuất đầy đủ **host và shadow root của host**, bài học sử dụng:

```javascript
const wrapper = document.getElementById("serialization-container");
const markup = wrapper.getHTML({ serializableShadowRoots: true });
```

Trong đó `wrapper` chứa host như một phần tử con. Cách này giúp dễ nhìn thấy `<div id="serialize-host">` trong output cùng template mô tả root. Nếu gọi `host.getHTML()`, hãy nhớ quy tắc **serialize nội dung** và kiểm tra cụ thể kết quả thay vì cho rằng phương thức tự xuất cả thẻ host.

### 5.3. getHTML mặc định không tự xuất mọi shadow root

```javascript
const a = container.getHTML(); // Mặc định không xuất shadow roots.
const b = container.getHTML({ serializableShadowRoots: true });
```

Cờ `serializable` trên root và **tùy chọn** `serializableShadowRoots` ở lần gọi là hai yếu tố riêng. Chỉ đánh dấu root serializable **không làm `innerHTML` hay `getHTML()` không tham số tự đưa root vào output**.

## 6. getHTML({shadowRoots}) có thể xuất root được chỉ định tường minh

API `Element.getHTML()` và `ShadowRoot.getHTML()` hỗ trợ một tùy chọn khác:

```javascript
const html = container.getHTML({
  shadowRoots: [root]
});
```

Tùy chọn `shadowRoots` nhận một danh sách các đối tượng `ShadowRoot` cụ thể để serializer đưa vào kết quả, **dù chúng không được đánh dấu serializable** và **dù mode là open hoặc closed**. Điều kiện thực tế là ứng dụng **đã có tham chiếu hợp lệ tới các root ấy**.

Ví dụ với open root tạo bằng JavaScript:

```javascript
const wrapper = document.createElement("section");
const host = document.createElement("div");
wrapper.append(host);

const root = host.attachShadow({
  mode: "open",
  serializable: false
});

const title = document.createElement("h2");
title.textContent = "Root không tự động serializable";
root.append(title);

if (typeof wrapper.getHTML === "function") {
  const implicit = wrapper.getHTML({
    serializableShadowRoots: true
  });
  const explicit = wrapper.getHTML({
    shadowRoots: [root]
  });

  console.log(implicit.includes("shadowrootmode")); // false
  console.log(explicit.includes("shadowrootmode")); // true
}
```

`serializable: false` chỉ nói rằng root **không được đưa vào chế độ serialize theo cờ tự động**; nó không phải khóa tuyệt đối để ngăn mọi đoạn mã đang nắm tham chiếu root xuất nội dung.

### 6.1. Điểm cần nhớ với closed root

`host.shadowRoot` trả `null` khi root có `mode: "closed"`, nhưng code tạo root bằng `attachShadow()` vẫn có thể giữ tham chiếu mà lời gọi trả về.

Ngoài ra, nếu root **closed nhưng serializable**, serializer chạy trên một container bao quanh host với `serializableShadowRoots: true` vẫn có thể xuất nội dung root đó. **closed không phải cơ chế giữ bí mật**; nó hạn chế một số cách truy cập API thông thường nhưng không bảo vệ dữ liệu nhạy cảm khỏi mọi công cụ hoặc mã có quyền trên thiết bị.

Không lưu token phiên, mật khẩu, khóa bí mật hoặc dữ liệu cần bảo vệ chỉ vì chúng nằm trong closed shadow tree.

## 7. Tạo root bằng JavaScript: clonable và serializable riêng biệt

Các cờ không chỉ có trên Declarative Shadow DOM. Khi tạo shadow root theo cách imperative, dùng các tùy chọn `clonable` và `serializable` trong `Element.attachShadow()`.

```javascript
const host = document.createElement("section");

const root = host.attachShadow({
  mode: "open",
  clonable: true,
  serializable: false
});

const p = document.createElement("p");
p.textContent = "Có thể clone cùng host, không auto-serialize.";
root.append(p);

console.log(root.clonable);     // true
console.log(root.serializable); // false
```

Tương ứng giữa khai báo HTML và JavaScript:

| Khai báo trong HTML | Tùy chọn attachShadow() | Trạng thái trên ShadowRoot |
| --- | --- | --- |
| `shadowrootmode="open"` | `mode: "open"` | `root.mode === "open"` |
| `shadowrootmode="closed"` | `mode: "closed"` | `root.mode === "closed"` |
| Có `shadowrootclonable` | `clonable: true` | `root.clonable === true` |
| Không có `shadowrootclonable` | Mặc định `clonable: false` | `root.clonable === false` |
| Có `shadowrootserializable` | `serializable: true` | `root.serializable === true` |
| Không có `shadowrootserializable` | Mặc định `serializable: false` | `root.serializable === false` |

Các property `ShadowRoot.clonable` và `ShadowRoot.serializable` là thuộc tính **chỉ đọc phản ánh cấu hình của root**. Không dùng:

```javascript
// Không phải cách đổi cấu hình root đã tạo:
// root.clonable = true;
// root.serializable = true;
```

Thay vào đó, chọn đúng cờ **ngay lúc tạo root**. Với Declarative Shadow DOM, khai báo thuộc tính tương ứng trước khi parser tạo root.

### 7.1. Open và closed độc lập với clonable/serializable

Bạn có thể tạo:

```javascript
const root = host.attachShadow({
  mode: "closed",
  clonable: true,
  serializable: true
});
```

Điều này **không mâu thuẫn**: mode closed ảnh hưởng việc truy cập root qua `host.shadowRoot`, còn clonable và serializable điều khiển hai thao tác khác. Cần phân biệt **mức độ đóng gói API** với **chính sách sao chép/tuần tự hóa**.

## 8. Không nhầm cloneNode với importNode, innerHTML hoặc template.content

Những API rất dễ bị gọi nhầm khi làm việc với template và Shadow DOM.

| API / cơ chế | Đầu ra | Có tự bảo toàn shadow root? |
| --- | --- | --- |
| `host.cloneNode(true)` | **Nút DOM mới** trong bối cảnh document của host | Có **nếu root clonable**. |
| `document.importNode(host, true)` | **Nút DOM mới** trong document gọi API | Có **nếu root clonable**. |
| `host.innerHTML` | **Chuỗi HTML của light DOM children** | Không. |
| `host.outerHTML` | **Chuỗi HTML** của host và light DOM | Không đưa shadow root vào theo cơ chế serialize có tùy chọn. |
| `wrapper.getHTML()` | **Chuỗi HTML** của contents | Mặc định không. |
| `wrapper.getHTML({serializableShadowRoots:true})` | **Chuỗi HTML** có các root được đánh dấu serializable | Có **với root serializable** bên trong phạm vi serialize. |
| `wrapper.getHTML({shadowRoots:[root]})` | **Chuỗi HTML** có root được chỉ định | Có **theo danh sách root cụ thể**. |
| `template.content.cloneNode(true)` | **DocumentFragment** từ template thông thường | Chỉ clone nội dung mẫu; không đồng nghĩa clone host có root. |

### 8.1. Các bước clone không phải bản sao runtime hoàn chỉnh

`cloneNode()` có thể sao chép phần tử và các thuộc tính, nhưng **không sao chép những event listener đã được đăng ký bằng `addEventListener()`**, không chuyển nguyên trạng mọi đối tượng JavaScript đang liên kết với component và không nhân đôi phiên làm việc phía server.

Ví dụ:

```javascript
const sourceButton = document.createElement("button");
sourceButton.textContent = "Bấm thử";

sourceButton.addEventListener("click", () => {
  console.log("Listener của nút nguồn.");
});

const copyButton = sourceButton.cloneNode(true);
// copyButton không tự nhận listener được gắn bằng addEventListener().
```

Điều này cũng cần chú ý khi listener đặt **bên trong shadow tree**. Clone root có thể giữ DOM structure và style nhưng không tự bảo toàn toàn bộ logic xử lý đã được gắn ở runtime. Ứng dụng có thể cần khởi tạo lại hành vi hoặc dùng vòng đời của Custom Elements một cách có kiểm soát.

### 8.2. Đừng quên ID và tham chiếu

Sao chép host có thể tạo các ID trùng với bản gốc nếu bạn chèn bản sao vào cùng document:

```javascript
const copy = source.cloneNode(true);

// Nếu source có id, hãy sửa id trên bản sao trước khi chèn.
copy.id = "card-copy-2";
document.body.append(copy);
```

Các ID trong shadow tree có phạm vi khác với ID trong document light DOM, nhưng **ID của host/light DOM** vẫn cần duy nhất trong phạm vi document phù hợp. Các tham chiếu `for`, `aria-labelledby` và liên kết fragment của light DOM cũng phải được rà soát khi nhân bản.

## 9. Tuần tự hóa xong, làm sao phục hồi shadow root?

Một chuỗi HTML có `<template shadowrootmode="open">` **không bảo đảm** mọi cách chèn chuỗi sẽ phục hồi đúng Declarative Shadow DOM. **Đường parse dữ liệu quan trọng**.

### 9.1. Parser của tài liệu HTML ban đầu

Nếu máy chủ trả về HTML chứa template khai báo đúng cấu trúc, trình duyệt hỗ trợ Declarative Shadow DOM có thể tạo shadow root **ngay trong giai đoạn phân tích HTML**:

```html
<section class="component">
  <template shadowrootmode="open" shadowrootserializable>
    <p>Nội dung có thể xuất rồi parse lại.</p>
  </template>
</section>
```

Cách này hữu ích trong mô hình **server-rendered HTML**, vì phần shadow tree có thể được xây dựng từ HTML trước khi nhiều JavaScript phía client hoàn tất tải.

### 9.2. Không giả định gán innerHTML sẽ tạo declarative root

```javascript
const container = document.querySelector("#destination");
const html = '<section><template shadowrootmode="open">' +
  '<p>Nội dung shadow</p></template></section>';

// Không nên giả định tạo được shadow root ở phần tử section:
container.innerHTML = html;
```

Ở API `innerHTML` thông thường, declarative shadow root trong chuỗi **không được parse thành shadow root như tài liệu HTML đầu vào**; nó có thể được giữ như template.

Các API HTML parsing mới như `Element.setHTMLUnsafe()` có thể parse Declarative Shadow DOM trong tình huống được hỗ trợ, nhưng tên **Unsafe** là cảnh báo rõ ràng: không đưa chuỗi HTML **không đáng tin cậy** vào đó mà thiếu biện pháp bảo vệ chống XSS. Khi đầu vào đến từ người dùng, ưu tiên tạo node qua `createElement()`, gán `textContent` hoặc cơ chế sanitization phù hợp thay vì chèn raw HTML.

### 9.3. Serialize không phải một công cụ đóng gói an toàn

`getHTML()` sinh chuỗi đánh dấu, **không tự xác minh tính an toàn** của nội dung hoặc quyền được truy cập dữ liệu. Nếu chuỗi có HTML chưa tin cậy và bạn mang nó đi parse, nguy cơ injection vẫn cần được xử lý.

Ngoài ra, xuất DOM ra HTML không bảo toàn hoàn hảo mọi trạng thái runtime: listener, dữ liệu JS chỉ lưu ở closure, timer, kết nối mạng, trạng thái phiên và nhiều property động có thể không được biểu diễn trong markup xuất ra.

**Nguyên tắc:** serialize để có **đánh dấu tái tạo được cấu trúc**, không phải snapshot toàn bộ ứng dụng đang chạy.

## 10. Cách slot và CSS ảnh hưởng đến kết quả clone

Xét một card có shadow tree dùng `<slot>`:

```html
<div id="slot-demo">
  <template shadowrootmode="open" shadowrootclonable>
    <style>
      :host {
        display: block;
        border: 1px solid #777;
        padding: 1rem;
      }
      h2 { font-size: 1.2rem; }
    </style>

    <article>
      <h2><slot name="heading">Tiêu đề mặc định</slot></h2>
      <p>Hãy kiểm tra DOM và các nhãn liên quan.</p>
    </article>
  </template>

  <span slot="heading">Kiến thức HTML nền tảng</span>
</div>
```

Hai phiên bản sao chép:

```javascript
const host = document.getElementById("slot-demo");

const deep = host.cloneNode(true);
const shallow = host.cloneNode(false);
```

Với root clonable:

- Cả hai bản sao có thể có **shadow root chứa `<style>`, `<article>` và `<slot>`**.
- Bản `deep` còn có light DOM span mang `slot="heading"`, nên nội dung này có thể được phân phối vào slot.
- Bản `shallow` thiếu light DOM span, nên slot có thể hiển thị nội dung dự phòng “Tiêu đề mặc định”.
- CSS bên trong shadow root có thể đi theo phần markup được clone. Nhưng việc tải font hoặc tài nguyên ngoài, hỗ trợ browser và trạng thái JS cần được kiểm tra riêng.

Từ đây thấy rõ: `shadowrootclonable` chỉ giải quyết **có mang shadow tree theo host không**. Nó không tự biến clone shallow thành clone có đủ mọi dữ liệu của component.

### 10.1. Template thường khác Declarative Shadow DOM

Với template thường:

```html
<template id="card-template">
  <article>
    <h2>Khung bài học</h2>
    <p>Đoạn mô tả mẫu.</p>
  </article>
</template>
```

```javascript
const template = document.getElementById("card-template");
const fragment = document.importNode(template.content, true);
document.querySelector("#target")?.append(fragment);
```

Ở đây, chúng ta sao chép **DocumentFragment của template**, không phải tự tạo shadow root. Không cần `shadowrootclonable` hoặc `shadowrootserializable` chỉ để dùng template thường làm bộ khung tái sử dụng.

## 11. Open, closed, clonable và serializable: bốn câu hỏi khác nhau

Một cách ghi nhớ:

| Thuộc tính / cơ chế | Câu hỏi nó trả lời |
| --- | --- |
| `shadowrootmode="open"` | Có thể lấy root bằng `host.shadowRoot` không? |
| `shadowrootmode="closed"` | Truy cập qua `host.shadowRoot` có bị giới hạn không? |
| `shadowrootclonable` | Khi sao chép **host**, có sao chép **shadow root** không? |
| `shadowrootserializable` | Khi xuất HTML bằng **tùy chọn phù hợp**, có thể tự chọn root này không? |

### 11.1. Closed không làm root bí mật

```html
<div class="secret-not-secret">
  <template
    shadowrootmode="closed"
    shadowrootserializable
  >
    <p>Không đặt bí mật ở đây.</p>
  </template>
</div>
```

Khi root closed, `host.shadowRoot` có thể trả `null`. Nhưng nếu root đã được đánh dấu serializable, một container bao quanh có thể xuất HTML chứa nội dung root qua `getHTML({ serializableShadowRoots: true })`.

Vì vậy, **closed chỉ là lựa chọn đóng gói API**, không phải bảo vệ bí mật, chống đọc dữ liệu hoặc chống tấn công. Không dùng nó để giữ token, mật khẩu, thông tin nhạy cảm hay quy tắc nghiệp vụ phải ở server.

### 11.2. Cờ có thể bị hiểu sai nếu chỉ nhìn template source

Sau khi parser tiêu thụ Declarative Shadow DOM, `<template>` gốc thường không còn là child trực tiếp trong DOM. Khi kiểm tra, hãy nhìn **trạng thái ShadowRoot**, không chỉ dùng selector tìm template:

```javascript
const host = document.getElementById("slot-demo");
const root = host?.shadowRoot;

if (root) {
  console.log({
    mode: root.mode,
    clonable: root.clonable,
    serializable: root.serializable
  });
}
```

Với closed root, `host.shadowRoot` không thể dùng để đọc trạng thái root theo cách này. Đừng thay đổi `closed` thành `open` chỉ để DevTools trông dễ xem nếu thiết kế component có lý do chính đáng khác; có thể dùng một fixture open riêng để học và thử nghiệm.

## 12. Khả năng tiếp cận: root tái sử dụng không được đánh mất ngữ nghĩa

Shadow DOM cho phép tổ chức component nhưng **không miễn nghĩa vụ xây dựng HTML dễ tiếp cận**.

### 12.1. Tiêu đề và điều khiển cần tên rõ

Ví dụ:

```html
<lesson-panel>
  <template shadowrootmode="open"
            shadowrootclonable
            shadowrootserializable>
    <section aria-labelledby="panel-title">
      <h2 id="panel-title">Ghi chú HTML</h2>
      <p>Liên kết cần có tên mô tả đích đến.</p>
      <a href="/bai-hoc/lien-ket">Xem bài về liên kết</a>
    </section>
  </template>
</lesson-panel>
```

Những nguyên tắc cần giữ:

- **Heading có cấp độ phù hợp** với trang, không chọn `<h2>` chỉ để chữ lớn.
- Liên kết phải có **tên chỉ rõ đích đến**, không chỉ “Bấm vào đây”.
- Khi component có ô nhập, sử dụng `<label>`, hướng dẫn và thông báo lỗi theo đúng mô hình accessibility; không dựa vào placeholder.
- Nếu có điều khiển tương tác, kiểm tra **bàn phím, focus, tên có thể tiếp cận và trạng thái** cả trên bản gốc và bản clone.
- Không cho rằng việc clone shadow root sẽ tự gắn lại listener, xử lý focus hoặc cập nhật trạng thái ứng dụng.

### 12.2. ID và quan hệ ARIA khi nhân bản

Khi clone cùng một component nhiều lần, cần chú ý ID và tham chiếu:

- ID trong các shadow root độc lập có thể được xử lý trong các phạm vi cây riêng, nhưng cần thử các quan hệ theo cơ chế ID reference áp dụng và trình đọc màn hình mục tiêu.
- ID ở **light DOM của host** có thể bị trùng trong cùng document, gây khó khăn cho selector hoặc liên kết.
- Những quan hệ xuyên biên giới shadow tree có giới hạn riêng; đừng kỳ vọng một `aria-labelledby` bên ngoài luôn có thể trỏ vào mọi ID sâu trong shadow tree theo cách giống cùng một light DOM.

Nếu nhãn hoặc nội dung quan trọng được slot vào component, hãy kiểm tra tên và thứ tự đọc của bản clone. **Việc có cờ clonable không chứng minh component đã dễ tiếp cận.**

## 13. Trình duyệt phân tích HTML, tạo DOM và tải tài nguyên

Bài học này liên quan trực tiếp đến hành trình của trang web:

```text
Máy chủ trả HTML
       |
       v
Trình duyệt phân tích tài liệu
       |
       +--> Gặp template thường: giữ nội dung mẫu chưa hiển thị
       |
       +--> Gặp template shadowrootmode hợp lệ:
       |       tạo ShadowRoot trên host (nếu được hỗ trợ)
       |       áp cờ clonable/serializable theo khai báo
       |
       v
Tính cấu trúc DOM, áp CSS, bố cục và hiển thị
       |
       +--> Ứng dụng có thể clone host:
       |       root đi theo nếu clonable
       |
       +--> Ứng dụng có thể xuất HTML:
       |       root đi vào chuỗi theo tùy chọn serialize
       |
       v
Người dùng đọc, điều hướng và tương tác
```

Các giai đoạn này **không đồng nhất**. Một trang có thể hiển thị component qua Declarative Shadow DOM **trước khi JavaScript cho tính năng nâng cao hoàn tất**. Nhưng việc clone host và serialize trong JavaScript vẫn cần được gọi khi ứng dụng có nhu cầu.

### 13.1. Shadow root có thể tồn tại trước khi JavaScript chạy

Khi HTML được phục vụ và parser hỗ trợ Declarative Shadow DOM, shadow root được hình thành trong lúc **parse HTML**, không bắt buộc đợi một script gọi `attachShadow()`.

Điều này có thể giảm phụ thuộc vào JavaScript để hiển thị phần nội dung tĩnh của component. Tuy vậy, hành vi tương tác cần script hoặc cơ chế HTML native thích hợp vẫn phải được thiết kế.

### 13.2. CSS và tài nguyên ngoài có thể tải chậm

Nếu shadow tree chứa `<link rel="stylesheet">`, ảnh hoặc font từ tài nguyên ngoài, nội dung có thể hiển thị trước khi tài nguyên đó tải xong, hoặc cần một thời gian để hoàn thiện kiểu dáng.

Để tăng khả năng sử dụng:

- Giữ **nội dung văn bản cần thiết trong HTML**, không chỉ trong ảnh hoặc icon.
- Nếu dùng ảnh có ý nghĩa, đặt `alt` đúng và kích thước hợp lý để giảm xê dịch bố cục.
- Dùng CSS đơn giản, tránh để nội dung **vô hình cho tới khi script “hydrate” xong** nếu không thật sự cần.
- Kiểm tra hiển thị khi stylesheet bên ngoài lỗi; nên có cấu trúc DOM và thứ tự đọc hợp lý ngay từ đầu.
- Khi clone nhiều host, không giả định những request tài nguyên sẽ được tải giống bản gốc; kiểm tra DevTools để hiểu cache và tải thực tế.

### 13.3. Khi trình duyệt không hỗ trợ Declarative Shadow DOM

Trong môi trường không hỗ trợ, `<template shadowrootmode="open">` có thể được giữ như template thông thường, và nội dung bên trong nó **không trở thành phần hiển thị của shadow tree**. Vì vậy, đừng đặt **toàn bộ thông tin cốt lõi chỉ trong template** nếu sản phẩm cần chạy trên những môi trường như vậy.

Một phương án bền vững là giữ **nội dung chính và đường truy cập ở light DOM**, còn shadow tree bổ sung giao diện:

```html
<study-note>
  <template shadowrootmode="open">
    <aside>
      <strong>Ghi chú:</strong>
      <slot>Không có nội dung thêm.</slot>
    </aside>
  </template>

  <p>
    Hãy luôn đặt tên cho từng trường biểu mẫu bằng label.
  </p>
</study-note>
```

Khi hỗ trợ Declarative Shadow DOM, `<slot>` có thể hiển thị đoạn `<p>` từ light DOM. Khi không hỗ trợ, đoạn `<p>` vẫn nằm trong tài liệu và người dùng có cơ hội đọc được, dù kiểu trình bày có thể khác.

**Lưu ý:** với bố cục cụ thể, có thể cần CSS đơn giản cho light DOM fallback; đừng bảo đảm mọi trình duyệt cũ sẽ có giao diện hoàn toàn giống. Mục tiêu trước hết là **nội dung còn dùng được**.

## 14. Ví dụ HTML hoàn chỉnh có cả clonable và serializable

Trang sau có một component ghi chú HTML xuất hiện từ **Declarative Shadow DOM**, với phần chữ chính vẫn ở light DOM làm nội dung dự phòng. Nó dùng cả hai thuộc tính, sau đó script tùy chọn có thể **nhân bản card** và **xuất chuỗi HTML**. Trong môi trường không hỗ trợ API, các nút tương ứng sẽ bị ẩn.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Ví dụ sao chép và tuần tự hóa shadow root.">
  <title>Template và Shadow DOM – WEB_HTML</title>

  <style>
    body {
      max-width: 50rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.55;
    }

    button { font: inherit; padding: 0.55rem 0.9rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <main>
    <h1>Ghi chú học HTML</h1>
    <p>
      Nội dung quan trọng vẫn có thể đọc trong HTML gốc.
      Các chức năng sao chép và xuất HTML là phần bổ sung.
    </p>

    <div id="demo-wrapper">
      <study-card id="original-card">
        <template
          shadowrootmode="open"
          shadowrootclonable
          shadowrootserializable
        >
          <style>
            :host { display: block; margin: 1rem 0; }
            article {
              border: 1px solid #777;
              border-radius: 0.5rem;
              padding: 1rem;
            }
          </style>

          <article>
            <h2>Kiểm tra HTML ngữ nghĩa</h2>
            <slot name="message">
              Không có lời nhắc bổ sung.
            </slot>
          </article>
        </template>

        <p slot="message">
          Dùng label cho form, caption cho bảng dữ liệu,
          và alt phù hợp cho ảnh truyền tải thông tin.
        </p>
      </study-card>
    </div>

    <section aria-labelledby="actions-title">
      <h2 id="actions-title">Thử các thao tác</h2>
      <button id="clone-card" type="button" hidden>
        Sao chép card
      </button>
      <button id="export-html" type="button" hidden>
        Xem HTML tuần tự hóa
      </button>
      <p id="action-status" aria-live="polite"></p>
    </section>

    <section aria-labelledby="export-title">
      <h2 id="export-title">Kết quả HTML</h2>
      <pre id="export-output">
        Chưa có thao tác xuất HTML.
      </pre>
    </section>
  </main>

  <script>
    const wrapper = document.getElementById("demo-wrapper");
    const source = document.getElementById("original-card");
    const cloneButton = document.getElementById("clone-card");
    const exportButton = document.getElementById("export-html");
    const status = document.getElementById("action-status");
    const output = document.getElementById("export-output");

    const root = source?.shadowRoot;

    if (wrapper && source && cloneButton &&
        root?.clonable === true) {
      cloneButton.hidden = false;

      let copyCount = 0;

      cloneButton.addEventListener("click", () => {
        copyCount += 1;
        const copy = source.cloneNode(true);
        copy.id = "card-copy-" + copyCount;
        wrapper.append(copy);

        if (status) {
          status.textContent =
            "Đã sao chép card lần " + copyCount + ".";
        }
      });
    }

    if (wrapper && exportButton && output &&
        typeof wrapper.getHTML === "function" &&
        root?.serializable === true) {
      exportButton.hidden = false;

      exportButton.addEventListener("click", () => {
        const html = wrapper.getHTML({
          serializableShadowRoots: true
        });

        // Không gán HTML xuất ra bằng innerHTML:
        // hiển thị văn bản mã nguồn bằng textContent.
        output.textContent = html;

        if (status) {
          status.textContent = "Đã tạo chuỗi HTML để xem.";
        }
      });
    }
  </script>
</body>
</html>
```

Cách đọc mẫu:

1. **Nội dung thiết yếu có trong HTML ban đầu**. Nếu JS không chạy, người học vẫn có đoạn nhắc ở light DOM.
2. `shadowrootmode="open"` cho phép script demo đọc `source.shadowRoot` để kiểm tra cờ.
3. `shadowrootclonable` cho phép `cloneNode(true)` mang theo shadow tree trong môi trường hỗ trợ.
4. `shadowrootserializable` cho phép `wrapper.getHTML({ serializableShadowRoots: true })` đưa những root được đánh dấu vào chuỗi.
5. **Hai nút bị ẩn trước khi nâng cấp**. Nếu browser không hỗ trợ API hoặc root không được tạo, người dùng không gặp nút chết.
6. Script dùng `textContent` để **hiển thị chuỗi HTML như văn bản**, không parse lại chuỗi như DOM chưa tin cậy.
7. Script đổi ID host clone để không tạo hai `id="original-card"` trong cùng document.
8. `<slot name="message">` nhận nội dung light DOM từ thẻ `<p slot="message">`. Bản clone sâu giữ cả shadow tree và phần light DOM đó.
9. CSS của shadow root chỉ trang trí phần card. Nếu CSS tải chậm hoặc không được áp dụng, nội dung vẫn có cấu trúc văn bản.

**Giới hạn ví dụ:** Một số API mới có mức hỗ trợ khác nhau theo trình duyệt/phiên bản. Mã chủ động kiểm tra cờ, nhưng vẫn cần thử browser thực tế. Kết quả HTML có thể được escape và sắp xếp thuộc tính khác mã nguồn. Nếu một component dùng JS để xử lý tương tác, clone của DOM chưa chắc có cùng hành vi nếu chưa khởi tạo logic cho bản sao.

## 15. Ma trận thử nghiệm bốn tổ hợp bằng JavaScript

Để phân biệt độc lập hai cờ, có thể tạo bốn host trong trang thử và kiểm tra theo cùng một cách. Ví dụ không dùng Custom Elements, không cần tải stylesheet ngoài và không ghi dữ liệu người dùng.

```html
<main>
  <h1>Kiểm tra cờ của ShadowRoot</h1>
  <div id="test-results"></div>
</main>
```

```javascript
const results = document.getElementById("test-results");

const variants = [
  { label: "Không cờ nào", clonable: false, serializable: false },
  { label: "Chỉ clonable", clonable: true, serializable: false },
  { label: "Chỉ serializable", clonable: false, serializable: true },
  { label: "Cả hai", clonable: true, serializable: true }
];

for (const item of variants) {
  const wrapper = document.createElement("section");
  const host = document.createElement("div");
  wrapper.append(host);

  const root = host.attachShadow({
    mode: "open",
    clonable: item.clonable,
    serializable: item.serializable
  });

  const p = document.createElement("p");
  p.textContent = item.label;
  root.append(p);

  const copy = host.cloneNode(true);
  const copyHasRoot = Boolean(copy.shadowRoot);

  let exportIncludesRoot = false;

  if (typeof wrapper.getHTML === "function") {
    const html = wrapper.getHTML({
      serializableShadowRoots: true
    });
    exportIncludesRoot = html.includes("shadowrootmode");
  }

  const row = document.createElement("p");
  row.textContent = item.label +
    " | clone có root: " + copyHasRoot +
    " | export có template root: " + exportIncludesRoot;
  results?.append(row);
}
```

**Dự đoán trong môi trường hỗ trợ đầy đủ**:

| Cờ root | Clone host có root? | getHTML với serializableShadowRoots có root? |
| --- | --- | --- |
| `clonable:false, serializable:false` | false | false |
| `clonable:true, serializable:false` | true | false |
| `clonable:false, serializable:true` | false | true |
| `clonable:true, serializable:true` | true | true |

Với `getHTML` chưa được hỗ trợ, đoạn script đặt `exportIncludesRoot=false`; **không được kết luận rằng thuộc tính serializable vô hiệu chỉ từ kết quả false đó**. Nên bổ sung nhãn “Không hỗ trợ API” khi dùng mẫu này làm công cụ thật.

### 15.1. Thử shallow clone

Thay `host.cloneNode(true)` bằng `host.cloneNode(false)` khi host có root clonable. Theo thuật toán DOM, shadow root **vẫn có thể đi theo bản sao host**; điều thay đổi chính là không clone các light DOM descendants. Nếu thêm slot và phần tử light DOM tương ứng, hãy quan sát nội dung slot ở bản shallow khác bản deep.

### 15.2. Thử importNode

Thay phép clone bằng:

```javascript
const copiedForDocument = document.importNode(host, true);
const hasRoot = Boolean(copiedForDocument.shadowRoot);
```

So sánh kết quả với `cloneNode(true)`. Khi root được đánh dấu clonable, cả hai thao tác có thể mang root theo host.

### 15.3. Thử innerHTML

Thử:

```javascript
console.log(wrapper.innerHTML.includes("shadowrootmode"));

if (typeof wrapper.getHTML === "function") {
  console.log(wrapper.getHTML({
    serializableShadowRoots: true
  }).includes("shadowrootmode"));
}
```

Trên wrapper chứa một host có **root serializable**, hai biểu thức có thể cho **false và true** tương ứng. Điều này là cơ sở phân biệt serializer có hỗ trợ shadow root với cách đọc `innerHTML` thông thường.

## 16. Kiểm tra trong DevTools, mạng chậm và công nghệ hỗ trợ

Một bộ kiểm thử tốt cần đánh giá **cấu trúc DOM**, **kết quả clone**, **chuỗi export**, **khả năng hiển thị** và **mối quan hệ ngữ nghĩa**.

### 16.1. Các bước thực hiện

1. Mở tài liệu HTML có `<template shadowrootmode="open">` trong trình duyệt mục tiêu.
2. Mở DevTools Elements, xác định **shadow host** và shadow root sau khi parser xử lý; đừng mong template khai báo vẫn luôn là child.
3. Kiểm tra `host.shadowRoot?.clonable` và `host.shadowRoot?.serializable` với root open.
4. Dùng `cloneNode(true)` rồi kiểm tra bản sao có shadow root không; xác nhận đối tượng root bản sao khác đối tượng gốc.
5. Bỏ `shadowrootclonable` khỏi **HTML nguồn**, tải lại, lặp phép clone và ghi khác biệt. Không thử sửa property `root.clonable` trực tiếp.
6. Gọi `wrapper.getHTML({serializableShadowRoots:true})` và tìm `shadowrootmode` trong chuỗi; so sánh với `wrapper.innerHTML`.
7. Bỏ `shadowrootserializable`, tải lại và xác minh export theo cờ không chứa root nữa, dù root vẫn có thể clonable.
8. Thử `getHTML({shadowRoots:[root]})` với root có tham chiếu, để thấy cơ chế tường minh khác cờ tự động.
9. Kiểm tra chế độ open/closed: khi closed, `host.shadowRoot` có thể là null nhưng điều đó không nói lên clonable/serializable là false.
10. Tắt JavaScript: đánh giá nội dung light DOM và thành phần HTML sẵn có có còn ích lợi không.
11. Thử mạng chậm hoặc chặn stylesheet/ảnh: xác minh nội dung quan trọng có thể đọc và bố cục không bị phụ thuộc hoàn toàn vào tài nguyên ngoài.
12. Dùng bàn phím và trình đọc màn hình khi có: kiểm tra tiêu đề, liên kết, focus, tên điều khiển trên bản gốc lẫn bản clone.
13. Thử một trình duyệt thiếu tính năng mới: ghi rõ **API không hỗ trợ** thay vì suy ra cờ đã hoạt động sai.

### 16.2. API kiểm tra hỗ trợ nên dùng thế nào?

```javascript
const host = document.querySelector("#card-source");
const root = host?.shadowRoot;

const canGetHTML = typeof Element.prototype.getHTML === "function";
const canInspectClonable = Boolean(root && "clonable" in root);
const canInspectSerializable = Boolean(root && "serializable" in root);

console.log({
  canGetHTML,
  canInspectClonable,
  canInspectSerializable
});
```

Kiểm tra sự tồn tại của API giúp tránh gọi phương thức chưa được hỗ trợ. Nhưng để xác nhận **hành vi**, phải thực hiện một phép clone hoặc serialize có dữ liệu kiểm thử thực.

### 16.3. Khi có lỗi không nên tự động xóa nội dung

Nếu script export HTML gặp lỗi hoặc `getHTML()` không có, nội dung trang chính không nên biến mất. Chỉ đưa thông báo “Không thể xuất HTML trên trình duyệt này” và giữ lại **component hoặc bản đọc văn bản độc lập**. Cũng không nên đưa HTML serializer trả về vào `innerHTML` để “thử khôi phục” mà không xem xét bảo mật và parser hỗ trợ.

## 17. Những lỗi thường gặp

| Sai lầm | Vì sao không đúng | Cách sửa |
| --- | --- | --- |
| Cho rằng `cloneNode(true)` tự chép mọi shadow root | Thuật toán chỉ mang root theo host khi root **clonable**. | Khai báo `shadowrootclonable` hoặc tạo với `clonable:true`. |
| Dùng `shadowrootserializable` để mong clone host có root | Serializable không tự bật clonable. | Bật riêng `shadowrootclonable` nếu cần clone. |
| Dùng `shadowrootclonable` rồi mong `innerHTML` chứa shadow tree | Clone không phải serialize, innerHTML không bao gồm root. | Bật serializable và dùng `getHTML()` với tùy chọn. |
| Đặt hai cờ trên template thiếu `shadowrootmode` | Template chưa tạo Declarative Shadow DOM. | Thêm `shadowrootmode="open"` hoặc `"closed"` hợp lệ. |
| Viết `shadowrootclonable="false"` để tắt | Đây là Boolean attribute, có mặt là bật. | Bỏ thuộc tính nếu muốn false. |
| Viết `shadowrootserializable="false"` để tắt | Thuộc tính có mặt vẫn bật. | Bỏ thuộc tính hoặc tạo root với `serializable:false`. |
| Gọi `root.cloneNode(true)` | Không phải thao tác clone ShadowRoot được hỗ trợ. | Clone **host** có root clonable. |
| Gọi `getHTML()` không tham số và mong tự thấy root | Mặc định không bao gồm shadow roots. | Dùng `serializableShadowRoots:true` hoặc `shadowRoots:[root]`. |
| Dùng `host.innerHTML` làm snapshot đầy đủ | innerHTML chỉ diễn đạt light DOM của host. | Serialize bằng API hỗ trợ shadow roots trên container phù hợp. |
| Tưởng `mode:"closed"` là bí mật | Closed không phải ranh giới an toàn, có các đường xuất hoặc giữ tham chiếu. | Không lưu bí mật trong DOM, kiểm tra quyền ở server. |
| Nhét chuỗi export vào `innerHTML` để khôi phục DSD | innerHTML không parse declarative roots theo cách parser HTML ban đầu. | Dùng đường parse DSD được hỗ trợ và bảo vệ trước XSS. |
| Cho rằng clone giữ mọi listener và state JS | `addEventListener()` listeners không được clone nguyên trạng. | Khởi tạo lại logic hoặc dùng lifecycle thích hợp. |
| Clone host có ID rồi chèn không sửa | Trùng ID light DOM và liên kết sai. | Tạo ID mới, kiểm tra tham chiếu liên quan. |
| Xóa light DOM dự phòng vì đã có shadow tree | Browser thiếu DSD/JS có thể không hiện nội dung. | Giữ nội dung thiết yếu và liên kết dự phòng. |
| Gắn dữ liệu nhạy cảm vào shadow tree vì “người dùng không thấy” | Shadow DOM không bảo vệ dữ liệu bí mật. | Không đưa bí mật vào markup; kiểm soát ở server. |
| Đánh giá chỉ bằng nhìn giao diện | Clone/serialize có thể cho kết quả khác dù giao diện trông giống. | Kiểm tra DOM clone, output getHTML và trạng thái cờ. |

## 18. Thực hành: so sánh hai thao tác trên một thẻ bài học

**Bối cảnh:** Website học HTML cần một card ghi chú có nội dung được trình duyệt phân tích sẵn từ HTML, sau đó có hai tính năng độc lập:

- **Nhân bản card:** tạo một bản sao mới của host, có shadow tree và light DOM đầy đủ.
- **Xuất HTML card:** tạo chuỗi HTML chứa cả phần shadow tree để dùng làm nguồn cho quá trình parse hỗ trợ Declarative Shadow DOM.

Giả định dữ liệu thực hành (không dùng dữ liệu cá nhân):

| Thuộc tính của card | Giá trị |
| --- | --- |
| Tên card | **Ghi chú về semantic HTML** |
| Nội dung light DOM | **Dùng phần tử theo ý nghĩa, không chỉ theo hình thức.** |
| Shadow heading | **Nguyên tắc viết HTML** |
| Trình bày | Khung viền, khoảng đệm, tiêu đề |
| Yêu cầu clone | Clone host có shadow root và nội dung light DOM |
| Yêu cầu serialize | Xuất đoạn HTML có template shadowrootmode |

### Phần A — Tạo Declarative Shadow DOM

1. Tạo tài liệu HTML với `<!doctype html>`, `<html lang="vi">`, `<title>`, `<main>` và `<h1>`.
2. Tạo `<div id="practice-wrapper">` chứa host `<study-card id="practice-card">`.
3. Trong host, dùng `<template shadowrootmode="open">` chứa một `<article>`, `<h2>` và `<slot name="note">`.
4. Ngoài template nhưng bên trong host, đặt `<p slot="note">Dùng phần tử theo ý nghĩa, không chỉ theo hình thức.</p>`.
5. Thêm hai cờ `shadowrootclonable` và `shadowrootserializable` vào template.
6. Viết nút “Sao chép card” và “Xuất HTML” được bật sau khi kiểm tra API; khi không có JS, vẫn đọc được văn bản chính.

### Phần B — Phép sao chép

1. Gọi `practiceCard.cloneNode(true)`.
2. Đặt ID khác cho host clone trước khi chèn vào trang.
3. Xác minh `clone.shadowRoot !== null` trên môi trường hỗ trợ.
4. Thử `cloneNode(false)` và giải thích khác biệt về light DOM slot.
5. Bỏ **riêng** `shadowrootclonable` trong HTML nguồn, tải lại và thử clone; không thay cờ serializable.
6. Ghi lại vì sao `shadowrootserializable` không cứu được phép clone khi cờ clonable không bật.

### Phần C — Phép tuần tự hóa

1. Trên `practice-wrapper`, gọi `getHTML({serializableShadowRoots:true})` nếu API có sẵn.
2. Kiểm tra chuỗi có chứa template với `shadowrootmode="open"` hay không.
3. So sánh với `practiceWrapper.innerHTML`.
4. Bỏ **riêng** `shadowrootserializable` trong HTML nguồn, tải lại và thử serialize; không thay cờ clonable.
5. Giải thích vì sao bản clone có thể còn shadow tree nhưng chuỗi export theo cờ serializable lại thiếu template root.
6. Không gán output tùy ý vào `innerHTML` để giả định phục hồi shadow tree.

### Phần D — Đánh giá khi tải chậm hoặc có lỗi

1. Tắt JavaScript rồi xác nhận đoạn light DOM vẫn đọc được.
2. Tắt CSS hoặc chặn stylesheet ngoài rồi kiểm tra văn bản, heading và liên kết vẫn có ý nghĩa.
3. Kiểm tra bản clone bằng bàn phím và trình đọc màn hình khi có.
4. Thử một browser thiếu API `getHTML`, hiển thị thông báo “Chưa hỗ trợ xuất shadow HTML” thay vì gây lỗi script.
5. Giải thích vì sao không lưu token đăng nhập hoặc mật khẩu trong shadow tree, kể cả ở mode closed.

### Gợi ý tự đối chiếu

Mẫu host:

```html
<div id="practice-wrapper">
  <study-card id="practice-card">
    <template shadowrootmode="open"
              shadowrootclonable
              shadowrootserializable>
      <article>
        <h2>Nguyên tắc viết HTML</h2>
        <slot name="note">Chưa có lời nhắc.</slot>
      </article>
    </template>

    <p slot="note">
      Dùng phần tử theo ý nghĩa, không chỉ theo hình thức.
    </p>
  </study-card>
</div>
```

Mẫu thao tác:

```javascript
const wrapper = document.getElementById("practice-wrapper");
const host = document.getElementById("practice-card");

const copy = host.cloneNode(true);
copy.id = "practice-card-copy";
wrapper.append(copy);

if (typeof wrapper.getHTML === "function") {
  const html = wrapper.getHTML({
    serializableShadowRoots: true
  });
  console.log("Có mô tả root?", html.includes("shadowrootmode"));
}
```

Hai đoạn trên cần chạy trong môi trường đã hỗ trợ DSD và hai API. Nếu dùng mã sau khi đã thêm bản sao, chuỗi `wrapper.getHTML()` có thể gồm **cả host gốc lẫn host clone**, vì cả hai đang nằm trong wrapper; hãy ghi rõ phạm vi export mà bài kiểm thử muốn quan sát.

### Câu hỏi tự kiểm tra

1. `shadowrootclonable` áp dụng cho thao tác nào?
2. `shadowrootserializable` áp dụng cho thao tác nào?
3. Chỉ có serializable, `host.cloneNode(true)` có nhất thiết mang shadow root không?
4. Chỉ có clonable, `wrapper.getHTML({serializableShadowRoots:true})` có tự xuất shadow root không?
5. Vì sao `cloneNode(true)` không đủ để sao chép root không clonable?
6. `cloneNode(false)` có nhất thiết loại bỏ root clonable không? Nó khác deep ở thành phần nào?
7. `getHTML()` và `cloneNode()` trả về những kiểu dữ liệu khác nhau thế nào?
8. `host.innerHTML` có bao gồm markup shadow tree không?
9. Vì sao `<template shadowrootclonable>` không có `shadowrootmode` không đủ để tạo root?
10. `shadowrootclonable="false"` có làm cờ thành false không?
11. `shadowrootmode="closed"` có làm nội dung thành bí mật không?
12. API `getHTML({shadowRoots:[root]})` khác gì `serializableShadowRoots:true`?
13. Một bản clone có sao chép listener do `addEventListener()` tạo không?
14. Vì sao đưa chuỗi export vào `innerHTML` không phải cách tái tạo DSD đáng tin cậy?
15. Khi JavaScript không chạy hoặc trình duyệt chưa hỗ trợ DSD, thành phần nên giữ nội dung quan trọng ở đâu?

**Đối chiếu nhanh:** (1) Clone/import **host** kèm root. (2) Xuất HTML root theo tùy chọn. (3) Không. (4) Không theo cờ tự động. (5) Clonable là điều kiện riêng của shadow root. (6) Không; light DOM children không được clone shallow, nhưng root clonable vẫn có thể theo host. (7) Node mới so với chuỗi HTML. (8) Không. (9) Thiếu chế độ để parser tạo root. (10) Không, Boolean attribute có mặt vẫn bật. (11) Không. (12) Danh sách root tường minh được xuất bất kể cờ serializable. (13) Không tự bảo toàn listener từ addEventListener. (14) innerHTML không kích hoạt cách parse declarative root như tài liệu HTML gốc. (15) Light DOM hoặc nội dung/đường truy cập độc lập trong HTML chính.

## 19. Ghi nhớ

- `shadowrootclonable` và `shadowrootserializable` là **hai cờ độc lập**, khai báo trên `<template shadowrootmode="open|closed">` để tạo Declarative Shadow DOM; cũng có thể cấu hình bằng `attachShadow({ clonable, serializable })`.
- **Clonable** điều khiển việc **shadow root có đi theo khi clone/import shadow host hay không**. `cloneNode(true)` không đủ để clone một root không clonable. Sao chép shadow root không có nghĩa sao chép đầy đủ listener và trạng thái runtime.
- **Serializable** điều khiển việc **root được đưa vào chuỗi HTML theo `getHTML({serializableShadowRoots:true})`**. `innerHTML` và `getHTML()` mặc định không làm vậy.
- `getHTML({shadowRoots:[root]})` là cơ chế **chỉ định root tường minh**, có thể xuất root không đánh dấu serializable. Mode `closed` không phải khóa bảo mật.
- Tuần tự hóa tạo **văn bản HTML**, không tạo node mới; khôi phục Declarative Shadow DOM cần **đường parse phù hợp**, không phải cứ gán chuỗi vào `innerHTML` là có root.
- Thành phần tái sử dụng tốt phải giữ **nội dung có ngữ nghĩa, nhãn và điều hướng bàn phím**. Khi JavaScript/CSS hoặc API mới không hoạt động, người học vẫn phải đọc và sử dụng được phần nội dung cốt lõi.

### Tài liệu tham khảo

- [HTML Standard — template và Declarative Shadow DOM](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element).
- [DOM Standard — thuật toán clone node](https://dom.spec.whatwg.org/#concept-node-clone).
- [MDN — ShadowRoot.clonable](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot/clonable).
- [MDN — ShadowRoot.serializable](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot/serializable).
- [MDN — Element.getHTML()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getHTML).
- [MDN — Element.attachShadow()](https://developer.mozilla.org/en-US/docs/Web/API/Element/attachShadow).

Các tính năng Shadow DOM/HTML mới có thể có mức hỗ trợ khác nhau theo phiên bản trình duyệt. Hãy kiểm tra cả **hành vi clone thật**, **chuỗi HTML serialize thật**, **tính dễ tiếp cận** và **đường dự phòng** trước khi áp dụng cho ứng dụng sản xuất.

