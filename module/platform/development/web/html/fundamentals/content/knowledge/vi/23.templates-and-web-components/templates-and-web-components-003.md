# `slot` và phân phối nội dung trong thành phần web

Trong chương **Template và cấu trúc tái sử dụng** của **WEB_HTML**, một thành phần web (*Web Component*) thường có **cấu trúc giao diện được dùng lại**, nhưng nội dung bên trong mỗi lần sử dụng có thể khác nhau. Ví dụ, nhiều thẻ thông báo cùng có khung viền, vùng tiêu đề, nội dung và liên kết hành động; tuy nhiên, tiêu đề và phần giải thích của mỗi thẻ không giống nhau.

HTML cung cấp phần tử `<slot>` để **chừa một vị trí trong Shadow DOM cho nội dung do nơi sử dụng thành phần cung cấp**. Nội dung ấy thường nằm trong **Light DOM** của phần tử chủ (*host*) và được trình duyệt **phân phối** vào slot phù hợp. Nhờ vậy, thành phần có thể giữ một bố cục thống nhất mà không cần sao chép toàn bộ nội dung vào Shadow DOM.

Điều quan trọng là **phân phối không đồng nghĩa di chuyển nút DOM**: các phần tử được gán slot vẫn thuộc cây Light DOM về mặt quan hệ cha–con; trình duyệt kết hợp hai cây để tạo hình ảnh hiển thị. Hiểu điều đó giúp bạn viết HTML dễ bảo trì, giữ được ngữ nghĩa như heading, link và button, đồng thời kiểm tra đúng hành vi khi script hoặc tài nguyên tải chậm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Light DOM**, **Shadow DOM**, **shadow host**, **shadow root** và **cây hiển thị đã phân phối nội dung**.
2. Viết `<slot>` mặc định và `<slot name="...">` có tên trong cấu trúc thành phần.
3. Gắn thuộc tính toàn cục `slot="..."` lên **phần tử con trực tiếp** của host để định vị nội dung.
4. Giải thích khi nào **fallback content** bên trong `<slot>` được sử dụng và vì sao khoảng trắng có thể ảnh hưởng đến slot mặc định.
5. Đọc các nút được phân phối qua `assignedNodes()`, `assignedElements()`, `assignedSlot` và quan sát `slotchange`.
6. Dùng CSS `::slotted()` đúng phạm vi, không nhầm phần tử đã được phân phối với phần tử con trong shadow root.
7. Thiết kế nội dung slotted có ngữ nghĩa, bàn phím và tên truy cập phù hợp.
8. Viết một ví dụ thành phần có thể chạy, kiểm tra trong Developer Tools và đánh giá phương án dự phòng khi JavaScript chưa sẵn sàng.

## 2. Vì sao cần slot trong thành phần tái sử dụng?

Giả sử một trang có ba thẻ thông báo:

- Thẻ thứ nhất giải thích **bài tập sắp đến hạn**.
- Thẻ thứ hai thông báo **đã mở đăng ký**.
- Thẻ thứ ba giới thiệu **tài liệu HTML mới**.

Cả ba có thể dùng chung khung, màu viền, khoảng cách và cách bố trí hành động, nhưng **không thể dùng chung toàn bộ văn bản**. Nếu viết một thành phần với tiêu đề/nội dung cố định trong Shadow DOM, muốn thay nội dung cho mỗi trường hợp bạn phải sửa mã JavaScript hoặc truyền nhiều chuỗi và tự chèn HTML.

`<slot>` tạo một cách khác: **phần khung thuộc thành phần**, còn **nội dung riêng nằm trong HTML nơi thành phần được dùng**.

```text
Nơi sử dụng thành phần (Light DOM)
<notice-card>
  <h2 slot="title">Lịch nộp bài</h2>
  <p>Nộp bài trước ngày ghi trong khóa học.</p>
  <a slot="action" href="/bai-tap">Mở danh sách bài tập</a>
</notice-card>
                 |
                 | phân phối vào slot theo tên
                 v
Bên trong thành phần (Shadow DOM)
<article>
  <header><slot name="title"></slot></header>
  <div><slot></slot></div>
  <footer><slot name="action"></slot></footer>
</article>
```

Khi thành phần được thiết lập đúng, người dùng nhìn thấy nội dung được ghép theo **vị trí của các slot trong Shadow DOM**, còn các phần tử `<h2>`, `<p>`, `<a>` vẫn là nội dung HTML thật.

### 2.1. Slot giải quyết việc gì và không giải quyết việc gì?

| Tính năng | `<slot>` thực hiện? | Ghi chú |
|---|---|---|
| Chừa vị trí trong cấu trúc Shadow DOM | **Có.** | Slot là điểm phân phối. |
| Hiển thị nội dung từ Light DOM của host tại vị trí phù hợp | **Có**, khi gắn đúng slot và có shadow root. | Trình duyệt tính phân phối nội dung. |
| Cung cấp nội dung dự phòng khi slot không có nút được gán | **Có.** | Đặt fallback bên trong `<slot>`. |
| Di chuyển các nút Light DOM vào shadow root thật sự | **Không.** | Nút giữ quan hệ cha–con ở Light DOM. |
| Tạo Shadow DOM hoặc định nghĩa Custom Element chỉ bằng `<slot>` | **Không.** | Cần shadow root; ví dụ này dùng Custom Elements và `attachShadow()`. |
| Tự tải API hoặc tự cập nhật dữ liệu từ server | **Không.** | Cần một cơ chế dữ liệu khác khi thật sự cần. |
| Tự gắn nhãn cho mọi input/button được phân phối | **Không.** | Nội dung do người dùng thành phần cung cấp vẫn cần HTML ngữ nghĩa. |
| Tự bảo vệ khỏi HTML hay script không tin cậy | **Không.** | Shadow DOM không phải hàng rào bảo mật. |

## 3. Light DOM, Shadow DOM và vị trí của slot

Một Custom Element có thể mang tên riêng như `<notice-card>`. Tên phần tử tùy chỉnh thường chứa **dấu gạch nối** để phân biệt với các tên phần tử HTML gốc.

```html
<notice-card>
  <h2 slot="title">Thông báo học tập</h2>
  <p>Đây là phần nội dung do trang sử dụng cung cấp.</p>
</notice-card>
```

Trong ví dụ:

- `<notice-card>` là **host** của thành phần khi được gắn shadow root.
- `<h2>` và `<p>` là các nút thuộc **Light DOM**, tức cây DOM thông thường của tài liệu.
- Thuộc tính `slot="title"` trên `<h2>` chỉ định tên vị trí muốn phân phối vào **nếu Shadow DOM có slot tương ứng**.
- Phần **Shadow DOM** là cây giao diện riêng được gắn vào host, chứa khung HTML và các `<slot>`.

### 3.1. Hai cây DOM không bị nhập thành một cây cha–con duy nhất

Sau khi slot hoạt động, `<h2 slot="title">` có thể **hiển thị ở vị trí header trong shadow root**, nhưng trong API DOM:

```js
const card = document.querySelector("notice-card");
const heading = card.querySelector('[slot="title"]');

console.log(heading.parentElement === card); // true
```

Phần tử heading vẫn là **con trực tiếp của host**. Nó không trở thành con DOM thật của `<header>` bên trong shadow root.

Đó là lý do một số truy vấn khác nhau:

```js
const card = document.querySelector("notice-card");

// Tìm các nút Light DOM của host:
console.log(card.querySelector('[slot="title"]'));

// Tìm cấu trúc bên trong Shadow DOM (khi mode="open"):
console.log(card.shadowRoot.querySelector("slot[name='title']"));
```

Hai truy vấn đọc **hai cây khác nhau**. `document.querySelector()` không tự đi sâu xuyên qua mọi shadow root để lấy cấu trúc nội bộ của thành phần.

### 3.2. Shadow DOM là điều kiện để có phân phối slot

Viết riêng `<slot>` trong một `<div>` thông thường **không tự tạo** cấu trúc phân phối Light DOM theo mô hình thành phần web:

```html
<!-- Đây không phải một Web Component có Shadow DOM -->
<div>
  <slot name="title">Tiêu đề dự phòng</slot>
</div>
```

Trong bài, `<slot>` được đặt **bên trong shadow root**. Shadow root có thể được tạo bằng JavaScript hoặc theo cơ chế Declarative Shadow DOM khi phù hợp. Để người mới hiểu rõ luồng hoạt động, ví dụ dưới sử dụng `<template>` và `attachShadow()`.

## 4. Ví dụ nhỏ nhất chạy được: một slot có tên

Mẫu sau gồm **template**, **nội dung sử dụng** và **JavaScript đăng ký thành phần**.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thực hành slot</title>
</head>
<body>
  <template id="loi-chao-template">
    <p>
      Lời chào:
      <slot name="nguoi-nhan">người học HTML</slot>
    </p>
  </template>

  <loi-chao>
    <strong slot="nguoi-nhan">Lan</strong>
  </loi-chao>

  <script>
    class LoiChao extends HTMLElement {
      constructor() {
        super();
        const template = document.getElementById("loi-chao-template");
        const root = this.attachShadow({ mode: "open" });
        root.append(template.content.cloneNode(true));
      }
    }

    customElements.define("loi-chao", LoiChao);
  </script>
</body>
</html>
```

Khi JavaScript tạo shadow root thành công, người dùng thấy nội dung tương đương:

> Lời chào: **Lan**

Giải thích theo thứ tự:

1. `<template>` giữ một mảnh HTML **chưa được trình duyệt hiển thị ngay tại chỗ**.
2. Bên trong template có `<slot name="nguoi-nhan">` chờ phần tử của host gắn `slot="nguoi-nhan"`.
3. `<loi-chao>` chứa `<strong slot="nguoi-nhan">Lan</strong>` trong **Light DOM**.
4. `customElements.define()` đăng ký tên phần tử tùy chỉnh với class JavaScript.
5. `attachShadow({ mode: "open" })` tạo shadow root; bản sao `template.content` được đưa vào shadow root.
6. Trình duyệt tìm slot tương ứng và phân phối `<strong>` vào vị trí đó.

**Không cần** lấy chữ “Lan” rồi dùng JavaScript chèn nó vào `<slot>`. Phân phối slot là nhiệm vụ của trình duyệt.

### 4.1. Vì sao dùng `cloneNode(true)`?

`template.content` là một `DocumentFragment` chứa mảnh mẫu. `cloneNode(true)` tạo **bản sao sâu** để mỗi lần sử dụng thành phần có cấu trúc riêng. Nếu chuyển trực tiếp nội dung từ template gốc vào một instance, các lần sử dụng sau có thể không còn nội dung mẫu như mong đợi.

Với thành phần thực tế, không nên lấy chuỗi HTML không tin cậy rồi đưa qua `innerHTML` để thay thế một cách tùy tiện. Template tĩnh, clone DOM và API `textContent` khi chèn văn bản là những cách dễ kiểm soát hơn.

## 5. Slot có tên và slot mặc định

Có hai kiểu phân phối cơ bản:

- **Named slot:** `<slot name="title">` đón phần tử con trực tiếp có `slot="title"`.
- **Default slot:** `<slot>` (không có `name`) đón các **nút con trực tiếp không được chỉ định tên slot**, bao gồm phần tử và nút văn bản phù hợp.

Ví dụ cấu trúc mẫu:

```html
<template id="thong-bao-template">
  <article class="thong-bao">
    <header>
      <slot name="title">Thông báo</slot>
    </header>

    <div class="noi-dung">
      <slot>Chưa có nội dung thông báo.</slot>
    </div>

    <footer>
      <slot name="action"></slot>
    </footer>
  </article>
</template>
```

Khi sử dụng:

```html
<thong-bao-moi>
  <h2 slot="title">Lịch thực hành HTML</h2>
  <p>Buổi thực hành tập trung vào bảng và biểu mẫu.</p>
  <a slot="action" href="/lich-hoc">Xem lịch học đầy đủ</a>
</thong-bao-moi>
```

Trong ví dụ này, giả định `<thong-bao-moi>` đã được đăng ký và nhận một shadow root chứa bản sao template như mục 4.

| Nút trong Light DOM | Slot đích | Vị trí xuất hiện trong cấu trúc mẫu |
|---|---|---|
| `<h2 slot="title">...` | `<slot name="title">` | Trong `header`. |
| `<p>...` | `<slot>` mặc định | Trong vùng nội dung. |
| `<a slot="action">...` | `<slot name="action">` | Trong `footer`. |

### 5.1. Một slot nhận được nhiều phần tử

Không phải mỗi slot chỉ nhận một phần tử. Một số phần tử con trực tiếp có **cùng `slot`** có thể được phân phối vào **cùng một named slot**, theo thứ tự phù hợp:

```html
<thong-bao-moi>
  <h2 slot="title">Tài liệu mới</h2>
  <p>Đã có hướng dẫn về phần tử form.</p>
  <a slot="action" href="/tai-lieu/html">Đọc hướng dẫn</a>
  <a slot="action" href="/tai-lieu/vi-du">Xem ví dụ</a>
</thong-bao-moi>
```

Nếu thành phần chứa một `<slot name="action">`, cả hai liên kết được đưa đến khu vực action. Lúc này cần xem bố cục có đủ chỗ, liên kết có thể focus và tên liên kết có rõ hay không.

### 5.2. Slot mặc định có thể nhận nhiều đoạn và cả nút văn bản

```html
<thong-bao-moi>
  <h2 slot="title">Cách chuẩn bị bài thực hành</h2>
  <p>Tạo một tài liệu HTML với cấu trúc chuẩn.</p>
  <p>Thử lại trang khi tắt CSS và JavaScript.</p>
  Thời gian thực hiện tùy điều kiện học tập.
</thong-bao-moi>
```

Các phần tử `<p>` và nút văn bản trực tiếp không có tên slot được đưa vào **slot mặc định**, nếu shadow root có slot đó. Những phần tử con nằm sâu bên trong một `<p>` không được phân phối riêng lẻ; **cả phần tử p** là nút được gán.

### 5.3. Thuộc tính `slot` khác thuộc tính `name`

```html
<!-- Trong Shadow DOM: định nghĩa vị trí -->
<slot name="heading"></slot>

<!-- Trong Light DOM: yêu cầu phân phối vào vị trí đó -->
<h2 slot="heading">Mục tiêu bài học</h2>
```

Hai thuộc tính có **vai trò khác nhau**:

- `name` của phần tử `<slot>` **định nghĩa tên vị trí**.
- `slot` của phần tử nội dung **chỉ ra vị trí đích**.
- Giá trị hai bên cần **khớp chính xác** theo cơ chế phân phối.
- Không cần đặt `slot="default"` để vào slot mặc định: mặc định thực sự có **tên rỗng**, nên chỉ cần bỏ thuộc tính `slot` trên phần tử.

Nếu gõ `slot="heading"` nhưng template chỉ có `<slot name="title">`, nội dung đó **không tự chuyển sang slot mặc định**. Nó có thể không được hiển thị trong cây đã phân phối dù vẫn còn ở Light DOM.

## 6. Nội dung dự phòng (*fallback content*)

`<slot>` có thể chứa các phần tử/văn bản **dự phòng**; trình duyệt dùng chúng khi **không có nút nào được gán** cho slot đó.

```html
<slot name="title">
  <h2>Thông báo chung</h2>
</slot>
```

Nếu host không cung cấp phần tử con có `slot="title"`, nội dung `<h2>Thông báo chung</h2>` được hiển thị. Nếu host cung cấp phần tử phù hợp, phần tử ấy thay thế fallback trong cây hiển thị.

### 6.1. Fallback không phải dữ liệu được “sao chép” vào Light DOM

Giả sử một instance không cung cấp tiêu đề, cấu trúc Light DOM vẫn không có `<h2>` fallback. Phần tử fallback nằm **bên trong shadow root**, là con của `<slot>`, và chỉ được dùng trong cây hiển thị theo quy tắc phân phối.

Dùng DOM:

```js
const card = document.querySelector("thong-bao-moi");

// Không tự sinh h2 trong Light DOM chỉ vì slot có fallback:
console.log(card.querySelector("h2[slot='title']"));
```

Nếu host không có tiêu đề slotted, kết quả là `null`, dù người dùng có thể đang nhìn thấy tiêu đề dự phòng từ shadow root.

### 6.2. Phân biệt “không có nút” với “nút có nội dung rỗng”

Ví dụ:

```html
<!-- Có một phần tử được gán, dù nó chưa chứa chữ -->
<thong-bao-moi><span slot="title"></span></thong-bao-moi>
```

Trong trường hợp này slot `title` có **một nút được gán**. Fallback thường **không xuất hiện** chỉ vì `span` rỗng. Trình duyệt kiểm tra **việc gán nút**, không kiểm tra xem văn bản có hữu ích hay không.

Vì vậy, **không nên dùng fallback như hệ thống kiểm tra dữ liệu trống**. Nếu thành phần bắt buộc có tiêu đề, nơi sử dụng nên cung cấp nội dung đúng hoặc component cần xử lý riêng.

### 6.3. Khoảng trắng có thể ảnh hưởng đến fallback của slot mặc định

Ví dụ có ý định chỉ cung cấp một tiêu đề:

```html
<thong-bao-moi>
  <h2 slot="title">Thông báo mới</h2>
</thong-bao-moi>
```

Các dấu xuống dòng và khoảng trắng xung quanh `<h2>` có thể tạo **nút Text trực tiếp** trong Light DOM. Những nút văn bản đó có thể được gán vào slot mặc định, vì chúng **không có tên slot**. Kết quả: slot mặc định **không còn được coi là trống**, dù chỉ có khoảng trắng không đáng kể về mặt hiển thị; fallback của nó có thể không xuất hiện.

Hãy thử hai trường hợp:

```html
<!-- Không có nút con nào: fallback mặc định có thể xuất hiện -->
<thong-bao-moi></thong-bao-moi>

<!-- Có khoảng trắng: có thể tạo text node được gán -->
<thong-bao-moi>
</thong-bao-moi>
```

Để kiểm tra chính xác, dùng `assignedNodes()` (phần 8) thay vì chỉ quan sát xem giao diện có đoạn văn dự phòng hay không. Không tạo giao diện mà chức năng thiết yếu phụ thuộc vào việc trình duyệt “bỏ qua” mọi khoảng trắng Light DOM.

### 6.4. Khi nào fallback thật sự hữu ích?

Fallback phù hợp với **lời nhắc không quan trọng** hoặc một trạng thái chung:

- “Chưa có ghi chú.”
- “Thông báo.”
- “Không có hành động bổ sung.”

Fallback **không thay thế dữ liệu cốt lõi** mà người dùng cần khi JavaScript chưa chạy. Nếu toàn bộ nội dung quan trọng chỉ tồn tại trong template và template chưa được gắn vào shadow root, người dùng có thể không thấy nó.

## 7. Quy tắc phân phối thường gây nhầm lẫn

### 7.1. Phần tử phải là con trực tiếp của shadow host

```html
<thong-bao-moi>
  <div class="wrapper">
    <h2 slot="title">Tiêu đề bên trong wrapper</h2>
  </div>
</thong-bao-moi>
```

Trong trường hợp trên, `<h2>` **không phải con trực tiếp** của `<thong-bao-moi>`, nên thuộc tính `slot="title"` của nó **không làm h2 được gán vào named slot của host**. Phần tử `div.wrapper` mới là con trực tiếp, và thường được gán vào slot mặc định nếu có.

Cách sửa nếu muốn phân phối cả một khối:

```html
<thong-bao-moi>
  <div slot="title">
    <h2>Tiêu đề của thông báo</h2>
  </div>
  <p>Nội dung thông báo.</p>
</thong-bao-moi>
```

Hoặc đơn giản hơn, đưa chính `<h2 slot="title">` lên làm con trực tiếp.

### 7.2. Tên slot nên duy nhất trong một shadow root

Không nên tạo:

```html
<!-- Trong cùng shadow root -->
<header><slot name="title"></slot></header>
<footer><slot name="title"></slot></footer>
```

Nếu nhiều slot cùng tên trong một shadow root, các phần tử có `slot="title"` thường được gán vào **slot đầu tiên khớp theo thứ tự cây**, chứ không được nhân bản sang mọi vị trí trùng tên.

Ngược lại, **nhiều phần tử nội dung** có thể dùng cùng một tên `slot="action"` để vào **một** named slot. Vì vậy:

- Tên `name` của các **vị trí slot** nên duy nhất theo mục đích trong cùng shadow root.
- Giá trị `slot` trên **các phần tử con** có thể lặp lại nếu muốn một slot hiển thị nhiều nút.

### 7.3. Không có slot tương ứng thì không tự chuyển sang default

```html
<!-- Shadow DOM chỉ khai báo title và slot mặc định -->
<slot name="title"></slot>
<slot></slot>

<!-- Light DOM -->
<span slot="subtitle">Một phụ đề</span>
```

Phần tử có `slot="subtitle"` **không khớp `title`** và cũng không phải nội dung không tên. Trong quá trình render Shadow DOM, nó có thể **không xuất hiện trong cây hiển thị**, dù vẫn hiện diện khi truy vấn Light DOM.

Cần kiểm tra chính tả tên slot và cấu trúc template khi thấy “nội dung có trong DOM nhưng không hiển thị”.

### 7.4. Slot chỉ là vị trí phân phối, không phải biến nội dung thành dữ liệu an toàn

`<slot>` không thực thi logic kiểm tra kiểu dữ liệu, không lọc URL của các liên kết và không làm nội dung trở nên đáng tin cậy. Nếu nơi sử dụng thành phần có thể cung cấp HTML từ người dùng, ứng dụng phải xử lý nội dung **đầu vào không tin cậy** bằng cơ chế bảo vệ phù hợp. Shadow DOM chủ yếu là cơ chế **đóng gói cấu trúc và kiểu dáng**, không phải hộp cát bảo mật cho nội dung độc hại.

## 8. Kiểm tra phân phối trong DOM

Trình duyệt cung cấp API trực tiếp trên `HTMLSlotElement`. Các API này rất hữu ích để kiểm tra **nút nào được gán vào slot nào**, không chỉ xem những gì đang hiển thị.

Giả sử bạn có một instance `<notice-card>` và shadow root chứa:

```html
<slot name="title"></slot>
<slot></slot>
<slot name="action"></slot>
```

### 8.1. `assignedNodes()` trả về nút được gán

```js
const card = document.querySelector("notice-card");
const shadow = card.shadowRoot; // ví dụ được tạo với mode: "open"
const titleSlot = shadow.querySelector('slot[name="title"]');
const defaultSlot = shadow.querySelector("slot:not([name])");

console.log("Nút vào title:", titleSlot.assignedNodes());
console.log("Nút vào default:", defaultSlot.assignedNodes());
```

`assignedNodes()` có thể trả **Element** lẫn **Text node**. Nếu đoạn HTML có thụt dòng và xuống hàng, danh sách của slot mặc định có thể chứa những nút văn bản khoảng trắng.

**Không** giả định `assignedNodes()[0]` luôn là phần tử HTML có `outerHTML`; nó có thể là nút Text.

### 8.2. `assignedElements()` chỉ trả các phần tử

```js
const actions = shadow.querySelector('slot[name="action"]');
const elements = actions.assignedElements();

console.log("Số phần tử action:", elements.length);
console.log("Tên thẻ:", elements.map(element => element.tagName));
```

Nếu bạn quan tâm các link/button được đưa vào action, `assignedElements()` thường thuận tiện hơn `assignedNodes()`, vì bỏ qua các Text node.

Khi không có nội dung Light DOM nào được gán, `assignedNodes()` và `assignedElements()` **mặc định không coi fallback là nút được gán**. Nếu muốn lấy kết quả đã trải phẳng cùng fallback trong những trường hợp phù hợp, có thể nghiên cứu tùy chọn `{ flatten: true }`, nhưng đừng nhầm fallback với các phần tử con thật của host.

### 8.3. `assignedSlot` từ phía Light DOM

```html
<notice-card>
  <h2 slot="title">Tin mới</h2>
  <p>Đã có bài hướng dẫn mới.</p>
</notice-card>
```
```js
const card = document.querySelector("notice-card");
const heading = card.querySelector('h2[slot="title"]');

console.log("Slot đang nhận heading:", heading.assignedSlot);
console.log("Tên slot:", heading.assignedSlot?.name); // "title"
console.log("Cha DOM thật:", heading.parentElement.tagName); // "NOTICE-CARD"
```

`assignedSlot` giúp đọc mối quan hệ phân phối của một nút thuộc Light DOM trong môi trường phù hợp. Với shadow root đóng, khả năng truy cập nội bộ từ bên ngoài có thể bị giới hạn; đừng lấy `mode: "closed"` làm dấu hiệu thành phần được bảo mật trước script không tin cậy.

### 8.4. `slotchange` khi danh sách nút được gán thay đổi

```js
const card = document.querySelector("notice-card");
const titleSlot = card.shadowRoot.querySelector('slot[name="title"]');

titleSlot.addEventListener("slotchange", () => {
  const current = titleSlot.assignedElements();
  console.log(
    "Các phần tử tiêu đề đang gán:",
    current.map(element => element.textContent.trim())
  );
});
```

Sự kiện `slotchange` xảy ra khi **các nút được gán cho slot thay đổi**, ví dụ thêm/bớt phần tử con phù hợp hoặc đổi thuộc tính `slot` làm thay đổi phân phối.

Lưu ý đặc biệt: nếu chỉ sửa **văn bản sâu bên trong một phần tử đã được gán** mà bản thân nút được gán không thay đổi, `slotchange` **không nhất thiết phát ra**. Nếu cần theo dõi nội dung văn bản bên trong, hãy cân nhắc cơ chế khác như `MutationObserver` với phạm vi quan sát phù hợp. Đừng coi `slotchange` là sự kiện “mọi nội dung trong component đã thay đổi”.

### 8.5. Ví dụ cập nhật Light DOM và xem kết quả

```js
const card = document.querySelector("notice-card");
const newAction = document.createElement("a");

newAction.slot = "action";
newAction.href = "/bai-hoc/html";
newAction.textContent = "Xem bài học HTML";

card.append(newAction);
```

Với shadow root chứa `<slot name="action">`, liên kết mới có thể xuất hiện trong vùng action mà **không cần chuyển nút vào shadowRoot bằng tay**.

URL `/bai-hoc/html` chỉ minh họa; trang thực cần có đích hoạt động.

## 9. CSS cho nội dung được phân phối: `::slotted()`

Shadow DOM giúp giới hạn nhiều quy tắc CSS của thành phần, nhưng nội dung slotted nằm ở **Light DOM**. CSS cần được dùng đúng chỗ:

- CSS **bên trong shadow root** định kiểu cho **cấu trúc shadow** và có thể dùng `::slotted()` để nhắm các **phần tử được gán trực tiếp**.
- CSS **của trang chứa host** vẫn có thể định kiểu nội dung Light DOM theo các selector thích hợp.
- Nhiều thuộc tính CSS có tính kế thừa hoặc custom properties có thể tương tác qua ranh giới shadow theo quy tắc CSS; Shadow DOM không phải lớp cách ly tuyệt đối với mọi giá trị kiểu.

### 9.1. Định kiểu trong template

```html
<template id="card-template">
  <style>
    :host {
      display: block;
    }

    article {
      border: 1px solid #8b97a6;
      border-radius: 0.5rem;
      padding: 1rem;
    }

    ::slotted([slot="title"]) {
      margin-block: 0 0.5rem;
      font-weight: 700;
    }

    ::slotted([slot="action"]) {
      display: inline-block;
      margin-top: 0.5rem;
    }
  </style>

  <article>
    <header><slot name="title">Thông báo</slot></header>
    <div><slot></slot></div>
    <footer><slot name="action"></slot></footer>
  </article>
</template>
```

Trong ví dụ, `:host` chọn phần tử host từ CSS của shadow root; `::slotted([slot="title"])` chọn **phần tử đang được gán** và có thuộc tính slot tương ứng.

### 9.2. Giới hạn quan trọng: chỉ phần tử được gán trực tiếp

Giả sử:

```html
<notice-card>
  <div slot="title">
    <h2 class="ten-bai">Một tiêu đề nằm trong div</h2>
  </div>
</notice-card>
```

Ở đây `div` là phần tử được gán trực tiếp cho slot. `h2.ten-bai` là **hậu duệ bên trong div**, không phải phần tử được gán trực tiếp.

Quy tắc trong shadow CSS:

```css
::slotted([slot="title"]) {
  border-bottom: 1px solid currentColor;
}

/* Không nhắm được h2 hậu duệ chỉ bằng selector này: */
::slotted([slot="title"] h2) {
  color: red;
}
```

`::slotted()` **không đi sâu tùy ý vào các phần tử con** của một nút đã được gán. Nó cũng **không chọn Text node** trong slot mặc định. Nếu phải định kiểu nội dung sâu bên trong, cân nhắc API thiết kế thành phần rõ ràng, CSS của trang chứa, custom properties hay các cơ chế styling phù hợp, thay vì cố vượt ranh giới bằng selector không hợp lệ.

### 9.3. Đừng dùng CSS để thay thế HTML có nghĩa

Ngay cả khi `::slotted(.title)` làm một đoạn văn trông giống heading, phần tử `<p>` vẫn là đoạn văn. Với tiêu đề nội dung thật, nên cung cấp `<h2>` hoặc heading có cấp phù hợp ở Light DOM.

Tương tự, một `<span slot="action">` có `cursor: pointer` **không tự trở thành button**. Hãy dùng `<a href>` cho điều hướng hoặc `<button>` cho hành động tương tác, rồi kiểm tra bàn phím.

## 10. Accessibility và ngữ nghĩa của nội dung slotted

Slot phân phối **nút HTML thật**, nên nội dung tiêu đề, liên kết, danh sách hay điều khiển nhập liệu có thể tiếp tục cung cấp ngữ nghĩa hữu ích. Tuy nhiên, slot **không tự sửa lỗi accessibility** trong nội dung do nơi sử dụng truyền vào.

### 10.1. Tiêu đề và liên kết phải nói rõ ý nghĩa

```html
<notice-card>
  <h2 slot="title">Hạn nộp bài thực hành biểu mẫu</h2>
  <p>Kiểm tra hạn nộp trong trang bài tập của bạn.</p>
  <a slot="action" href="/bai-tap/bieu-mau">
    Mở bài thực hành biểu mẫu
  </a>
</notice-card>
```

Đây là mẫu phù hợp vì:

- `<h2>` diễn đạt **tiêu đề nội dung**, không chỉ là chữ được tô đậm.
- `<p>` cung cấp mô tả ngay trong HTML.
- `<a href>` là **liên kết điều hướng**, có tên chỉ rõ điểm đến.
- Phần tử slotted vẫn là HTML nội dung của trang, có thể có ích cả trước khi JavaScript nâng cấp component.

Tránh lặp nhiều liên kết chỉ tên “Xem thêm” trong các component khác nhau; người dùng trình đọc màn hình cần phân biệt các mục khi duyệt liên kết.

### 10.2. Điều khiển nhập liệu phải có nhãn của chính nó

```html
<notice-card>
  <h2 slot="title">Đăng ký nhận tài liệu</h2>

  <form action="/nhan-tai-lieu" method="get">
    <label for="email-nhan">Email nhận tài liệu</label>
    <input
      id="email-nhan"
      name="email"
      type="email"
      autocomplete="email"
      required>
    <button type="submit">Nhận tài liệu HTML</button>
  </form>
</notice-card>
```

Các phần tử `form`, `label`, `input` và `button` đều nằm trong **Light DOM của host**. Quan hệ `for="email-nhan"` tới `id="email-nhan"` tồn tại trong cùng cây nội dung, không phụ thuộc việc form được hiển thị trong slot mặc định.

**Cảnh báo về ranh giới shadow:** không giả định `<label for="x">` ở Light DOM tự liên kết với `<input id="x">` **nằm sâu trong Shadow DOM**. Quan hệ gắn nhãn theo `for`/`id` có phạm vi cây; cần thiết kế nhãn và điều khiển trong cùng phạm vi thích hợp hoặc dùng cơ chế truy cập được được hỗ trợ. Tương tự, các tham chiếu ARIA theo ID qua ranh giới shadow cần kiểm tra kỹ; không chỉ dựa vào việc hai bên dùng cùng một chuỗi ID.

### 10.3. Thứ tự focus có thể bị ảnh hưởng bởi cách phân phối

Thứ tự **mã Light DOM** và **vị trí sau phân phối trong shadow tree** không phải lúc nào cũng trùng nhau. Ví dụ trang viết liên kết action trước nội dung chính trong Light DOM, nhưng template phân phối action xuống footer. Điều này có thể gây khó đoán với người dùng bàn phím hoặc công nghệ hỗ trợ.

Hãy kiểm tra:

1. Tên heading có rõ ràng trong cấu trúc trang không?
2. Dùng `Tab` có đi qua các liên kết và nút theo thứ tự hợp lý không?
3. Khi các nút được phân phối sang vị trí khác, focus có bị che hoặc nhảy xa không?
4. Nếu thành phần chứa form, nhãn và lỗi có được đọc cùng đúng trường không?
5. Khi JavaScript chưa nâng cấp thành phần, các phần tử Light DOM có thể vẫn được đọc theo thứ tự hữu ích không?

Không dùng các giá trị `tabindex` dương để vá mọi vấn đề thứ tự. Tốt hơn là thiết kế **thứ tự DOM và slot tương ứng với trình tự người dùng mong đợi**.

### 10.4. Không nhầm Shadow DOM với cơ chế phân quyền

`attachShadow({ mode: "closed" })` hạn chế một số cách truy cập trực tiếp như `element.shadowRoot` từ bên ngoài. Nó **không phải lớp bảo vệ bí mật**, không phân quyền URL hoặc chống script độc hại trên cùng trang. Nếu component hiển thị dữ liệu nhạy cảm, việc bảo vệ vẫn phụ thuộc thiết kế hệ thống, xác thực và xử lý dữ liệu an toàn.

## 11. Progressive enhancement: khi JavaScript chưa chạy

Trong ví dụ dùng `customElements.define()`, JavaScript tạo shadow root và đưa template vào. Nếu script **chưa tải hoặc bị lỗi**:

- `<template>` là nội dung **inert**, chưa được hiển thị tại vị trí template.
- `<notice-card>` có thể chưa được nâng cấp (*upgrade*) thành Custom Element có shadow root.
- Các phần tử **Light DOM** như `<h2>`, `<p>` và `<a>` vẫn nằm trong tài liệu và thông thường **có thể hiển thị như HTML nội dung thông thường**, miễn là CSS không cố tình ẩn chúng.
- Fallback **chỉ nằm trong template** không phải là phương án thay thế đáng tin cậy cho nội dung thiết yếu **trước khi component được gắn shadow root**.

### 11.1. Đặt nội dung quan trọng ngay trong Light DOM

Ví dụ:

```html
<notice-card>
  <h2 slot="title">Tài liệu HTML đã cập nhật</h2>
  <p>
    Bản hướng dẫn mới bổ sung ví dụ về nhãn biểu mẫu
    và nội dung thay thế của ảnh.
  </p>
  <a slot="action" href="/tai-lieu/html-co-ban">
    Mở tài liệu HTML cơ bản
  </a>
</notice-card>
```

Khi JavaScript hoạt động, các phần tử được phân phối theo template. Khi JavaScript không chạy, chúng vẫn là các phần tử HTML có nghĩa bên trong phần tử chưa được nâng cấp; nội dung vẫn có cơ hội đọc và điều hướng được.

Đừng làm như sau trong CSS trang cha:

```css
/* Không nên: mất mọi nội dung nếu component không được nâng cấp */
notice-card {
  display: none;
}
```

Nếu cần ẩn hoặc thay bố cục trước khi nâng cấp, hãy làm cẩn trọng để không che mất toàn bộ nội dung thiết yếu và kiểm tra thực tế khi tắt script.

### 11.2. Nội dung dự phòng cần được chọn theo vai trò

Fallback bên trong slot rất phù hợp với nhãn chung khi component **đã có shadow root**:

```html
<slot name="title"><h2>Thông báo</h2></slot>
```

Nhưng nếu chưa có shadow root, nội dung fallback trong template **không được hiển thị như một trang HTML bình thường**. Vì vậy, muốn trang vẫn hữu ích khi tải chậm, hãy ưu tiên nội dung thiết yếu nằm trong **HTML từ server/Light DOM**, hoặc dùng chiến lược render dự phòng phù hợp.

### 11.3. Declarative Shadow DOM là một khả năng nâng cao

Ngoài cách tạo shadow root bằng JavaScript, HTML hiện đại có cơ chế **Declarative Shadow DOM**, có thể mô tả shadow root bằng `<template shadowrootmode="open">` khi tài liệu được phân tích theo cơ chế hỗ trợ. Cơ chế này có thể hỗ trợ render và phân phối nội dung sớm hơn mà không cần đợi mã đăng ký Custom Element trong một số kiến trúc.

Tuy nhiên, **nó không đồng nghĩa có mọi hành vi JavaScript của component**, và cách tạo shadow root khai báo khác với việc clone `<template>` thông thường. Bài này dùng cách tạo bằng JavaScript để làm rõ slot; khi triển khai server-rendered Web Components, hãy kiểm tra hỗ trợ và cách phân tích HTML của môi trường mục tiêu trước khi chọn Declarative Shadow DOM.

## 12. Ví dụ hoàn chỉnh: thẻ thông báo với ba vùng nội dung

Ví dụ có thể lưu thành một tệp `.html` và mở trên trình duyệt hỗ trợ Custom Elements và Shadow DOM. Nó cho thấy **một cấu trúc component tái sử dụng** với hai instance có nội dung khác nhau.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ví dụ slot trong Web Components</title>
  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      margin: 1.5rem;
      max-width: 52rem;
    }
    notice-card {
      display: block;
      margin-block: 1rem;
    }
    a:focus-visible,
    button:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Thông báo của khóa học HTML</h1>
    <p>
      Nội dung các thẻ dưới đây có trong HTML của trang.
      JavaScript chỉ bổ sung cấu trúc hiển thị tái sử dụng.
    </p>

    <template id="notice-card-template">
      <style>
        :host {
          display: block;
        }
        .card {
          border: 1px solid #8795a8;
          border-radius: 0.6rem;
          padding: 1rem;
          background: #f7f9fc;
        }
        header {
          border-bottom: 1px solid #ced5df;
          padding-bottom: 0.4rem;
        }
        .body {
          margin-block: 0.75rem;
        }
        footer {
          padding-top: 0.25rem;
        }
        ::slotted([slot="title"]) {
          margin: 0;
          font-size: 1.25rem;
        }
        ::slotted([slot="action"]) {
          display: inline-block;
          margin-block-start: 0.35rem;
        }
      </style>

      <article class="card">
        <header>
          <slot name="title">
            <h2>Thông báo chung</h2>
          </slot>
        </header>
        <div class="body">
          <slot>
            <p>Chưa có nội dung thông báo.</p>
          </slot>
        </div>
        <footer>
          <slot name="action"></slot>
        </footer>
      </article>
    </template>

    <notice-card>
      <h2 slot="title">Bài thực hành biểu mẫu</h2>
      <p>
        Kiểm tra các trường input có label và
        nút gửi có tên rõ nghĩa.
      </p>
      <a slot="action" href="/bai-tap/bieu-mau">
        Mở bài thực hành biểu mẫu
      </a>
    </notice-card>

    <notice-card>
      <h2 slot="title">Học về bảng dữ liệu</h2>
      <p>
        Ôn tập caption, thead, tbody và scope.
      </p>
      <ul>
        <li>Đọc bảng bằng bàn phím/công nghệ hỗ trợ.</li>
        <li>Kiểm tra tiêu đề hàng và cột.</li>
      </ul>
      <a slot="action" href="/bai-hoc/bang-du-lieu">
        Mở bài học bảng dữ liệu
      </a>
    </notice-card>
  </main>

  <script>
    class NoticeCard extends HTMLElement {
      constructor() {
        super();
        const template = document.getElementById("notice-card-template");
        const shadow = this.attachShadow({ mode: "open" });
        shadow.append(template.content.cloneNode(true));
      }
    }

    customElements.define("notice-card", NoticeCard);
  </script>
</body>
</html>
```

### 12.1. Phân tích cách chạy

1. Trình duyệt phân tích `<template>` nhưng **chưa hiển thị** nội dung bên trong tại vị trí template.
2. Hai phần tử `<notice-card>` có **nội dung Light DOM khác nhau**.
3. Khi script chạy, `customElements.define()` cho phép tạo hoặc nâng cấp các instance; mỗi instance được gắn shadow root với **bản sao riêng** của template.
4. Cả hai dùng chung các slot `title`, **mặc định** và `action`.
5. Tiêu đề `h2`, đoạn văn, danh sách và link được phân phối đúng vị trí; **không phải clone nội dung Light DOM** vào shadow root.
6. CSS bên trong template định kiểu khung và các phần tử slotted trực tiếp, trong khi nội dung vẫn giữ những phần tử HTML giàu ngữ nghĩa.
7. Nếu tắt CSS hoặc JS, nội dung quan trọng vẫn tồn tại trong Light DOM. Với JS tắt, khung card từ shadow template sẽ không xuất hiện, nhưng heading và liên kết của mỗi card vẫn có thể sử dụng.
8. Các đường dẫn `/bai-tap/bieu-mau` và `/bai-hoc/bang-du-lieu` là đường dẫn minh họa, cần được triển khai trong trang thật.

### 12.2. Tại sao không đặt các đường dẫn hành động chỉ trong template?

Mỗi thông báo có **đích liên kết khác nhau**. Nếu template chứa một liên kết cố định, mọi instance sẽ dẫn tới cùng URL trừ khi dùng logic bổ sung. Đưa `<a slot="action" href="...">` vào Light DOM giúp nội dung và URL cụ thể được quản lý tại nơi sử dụng; liên kết còn đọc được khi script nâng cấp thành phần chưa chạy.

### 12.3. Một chi tiết về fallback

Trong ví dụ, **nút văn bản khoảng trắng** giữa các con trực tiếp của `<notice-card>` cũng có thể tham gia slot mặc định. Do đó, nếu bạn xóa hết các phần tử nội dung nhưng giữ xuống dòng/khoảng trắng, fallback “Chưa có nội dung thông báo.” **có thể không xuất hiện**. Hãy kiểm tra `assignedNodes()` thay vì dùng cảm giác “không thấy nội dung nên chắc chắn slot trống”.

## 13. Kiểm thử trong Developer Tools và bằng bàn phím

### 13.1. So sánh Light DOM và Shadow DOM

Với ví dụ mục 12, mở **Developer Tools → Elements**:

1. Chọn `<notice-card>` thứ nhất; quan sát các con Light DOM `h2`, `p`, `a`.
2. Mở vùng **`#shadow-root (open)`** bên trong host; tìm `article`, `header`, các `<slot>`.
3. Kiểm tra phần tử `h2` vẫn là con trực tiếp của host trong Light DOM.
4. Nếu DevTools có chế độ hiển thị slot assignment, quan sát nội dung được gán vào từng slot.
5. Thử đổi `slot="title"` thành `slot="wrong-name"`: tiêu đề không còn được phân phối vào title, nhưng vẫn có thể tìm thấy trong Light DOM.
6. Đổi lại đúng tên và xác nhận tiêu đề xuất hiện.

### 13.2. Đọc phân phối với Console

```js
const card = document.querySelector("notice-card");
const slots = [...card.shadowRoot.querySelectorAll("slot")];

console.table(slots.map(slot => ({
  slot: slot.name || "(mặc định)",
  soNode: slot.assignedNodes().length,
  soElement: slot.assignedElements().length,
  tenPhanTu: slot.assignedElements()
    .map(element => element.tagName.toLowerCase())
    .join(", ")
})));
```

Trong ví dụ chuẩn:

- Slot `title` có **một phần tử h2**.
- Slot `action` có **một phần tử a**.
- Slot mặc định có **đoạn văn p** và có thể có các **Text node khoảng trắng** (số nút chính xác tùy markup).
- Các con của p, nếu có, không tự trở thành nút gán riêng.

### 13.3. Thử thay đổi nội dung

```js
const card = document.querySelector("notice-card");
const newParagraph = document.createElement("p");

newParagraph.textContent = "Đoạn bổ sung được thêm sau khi trang tải.";
card.append(newParagraph);
```

Vì đoạn `p` mới không có `slot` và là **con trực tiếp của host**, nó sẽ được gán vào slot mặc định. Nếu đang quan sát `slotchange` trên slot mặc định, có thể thấy sự kiện tương ứng.

Thử thêm `newParagraph.slot = "action"` rồi quan sát đoạn văn chuyển sang vùng footer. Cách này cho thấy thuộc tính `slot` là cơ chế **chỉ định vị trí phân phối**, không chuyển phần tử thành nút con của `footer`.

### 13.4. Kiểm thử accessibility

Một checklist ngắn:

- Dùng `Tab` để đến từng liên kết hoặc nút trong card.
- Dùng `Shift+Tab` để quay lại, kiểm tra focus không biến mất.
- Đọc heading theo cấu trúc trang; hai thẻ có `h2` riêng và tên phân biệt không?
- Kiểm tra tên liên kết **“Mở bài thực hành biểu mẫu”** và **“Mở bài học bảng dữ liệu”** có dễ hiểu không?
- Xem Accessibility Tree, xác nhận nội dung slotted có vai trò và tên phù hợp.
- Tắt JavaScript, thử lại: heading, nội dung và liên kết của Light DOM có còn không?
- Giới hạn mạng hoặc chặn CSS, thử lại: nội dung có còn hiểu được không?
- Nếu slot chứa form, kiểm tra label/input, trạng thái bắt buộc và thông báo lỗi **trong cùng cây phù hợp**.

Không chỉ kiểm tra screenshot: có phần tử hiển thị đẹp **không đồng nghĩa** công nghệ hỗ trợ nhận được cấu trúc hoặc thứ tự tương tác tốt.

## 14. Lỗi thường gặp và cách xử lý

| Lỗi | Vì sao gây vấn đề? | Cách sửa |
|---|---|---|
| Tạo `<slot>` trong HTML thường rồi mong tự phân phối | Slot cần có ngữ cảnh Shadow DOM để làm điểm phân phối. | Tạo shadow root đúng cách, đặt slot bên trong. |
| Quên đăng ký Custom Element hoặc chưa gắn shadow root trong ví dụ JS | Template chưa được đưa vào giao diện. | Kiểm tra `customElements.define()` và `attachShadow()`. |
| Nhầm `slot="title"` với `name="title"` | Một bên chỉ định nơi đến, một bên khai báo vị trí. | Dùng `<slot name="title">` trong shadow; `slot="title"` ở Light DOM. |
| Đặt `slot="title"` trên phần tử nằm sâu trong wrapper | Phần tử không là con trực tiếp của shadow host. | Chuyển phần tử lên con trực tiếp hoặc gắn slot lên wrapper. |
| Gõ `slot="titel"` nhưng template có `title` | Không khớp, nội dung có thể không được render trong cây phân phối. | Khớp chính xác tên slot. |
| Có hai `<slot name="title">` trong cùng shadow root | Nội dung không tự nhân bản sang cả hai vị trí. | Dùng tên slot duy nhất theo mục đích. |
| Tưởng một slot chỉ nhận một element | Bỏ lỡ trường hợp nhiều link/đoạn văn cùng slot. | Cho phép nhiều phần tử phù hợp; thiết kế bố cục cho chúng. |
| Tưởng fallback hiện khi phần tử slotted rỗng | Đã có nút được gán thì fallback không được dùng. | Kiểm tra dữ liệu riêng; không dùng fallback làm validator. |
| Giữ khoảng trắng rồi tin default slot trống | Text node khoảng trắng cũng có thể chiếm slot mặc định. | Kiểm tra `assignedNodes()`; thiết kế fallback cẩn trọng. |
| Dùng `assignedNodes()[0].outerHTML` cho mọi slot | Nút đầu có thể là Text node, không có `outerHTML`. | Kiểm tra `nodeType` hoặc dùng `assignedElements()`. |
| Dùng `::slotted()` để chọn mọi hậu duệ của phần tử đã gán | Selector chỉ nhắm phần tử được gán trực tiếp, không đi sâu. | Điều chỉnh cấu trúc hoặc dùng cơ chế styling phù hợp. |
| Mong `slotchange` chạy khi chỉ sửa văn bản sâu trong phần tử | Danh sách nút gán không đổi. | Dùng cơ chế quan sát nội dung thích hợp khi cần. |
| Dựa vào Light DOM label để gắn `for` tới input nằm trong shadow root | Mối liên kết theo id không tự vượt ranh giới cây. | Giữ nhãn và điều khiển trong cùng phạm vi, kiểm tra accessibility. |
| Chỉ có fallback trong template, không có nội dung Light DOM | Khi JS chưa tạo shadow root, có thể không thấy nội dung quan trọng. | Đặt nội dung thiết yếu trong HTML Light DOM hoặc render dự phòng phù hợp. |
| Dùng Shadow DOM để “giấu” dữ liệu nhạy cảm | Shadow DOM không phải ranh giới bảo mật. | Bảo vệ dữ liệu ở thiết kế và server. |
| Slot action chứa `<span>` trông như nút | Không có ngữ nghĩa bàn phím của button/link. | Dùng `<button>` cho hành động và `<a href>` cho điều hướng. |
| Nhúng HTML không tin cậy bằng `innerHTML` tùy tiện | Rủi ro xử lý nội dung độc hại. | Dùng nội dung tin cậy, API DOM an toàn và biện pháp bảo vệ phù hợp. |

## 15. Bài tập thực hành

### Bài 1 — Xác định slot được dùng

Cho Shadow DOM của một thành phần:

```html
<article>
  <header><slot name="title">Tiêu đề dự phòng</slot></header>
  <section><slot>Chưa có nội dung.</slot></section>
  <footer><slot name="action"></slot></footer>
</article>
```

Và Light DOM:

```html
<course-card>
  <h2 slot="title">Học HTML</h2>
  <p>Bắt đầu với cấu trúc tài liệu.</p>
  <a slot="action" href="/html">Mở khóa học</a>
  <p>Học bằng ví dụ ngắn.</p>
</course-card>
```

Giả định `<course-card>` có shadow root đúng như đoạn đầu. Hãy trả lời:

1. `h2` vào slot nào?
2. Hai `p` vào slot nào?
3. Liên kết vào slot nào?
4. Vì sao tiêu đề dự phòng không hiển thị?
5. Khi DOM đã phân phối, `h2.parentElement` là `header` hay `course-card`?

### Bài 2 — Viết thành phần tái sử dụng

Tạo Custom Element `<lesson-panel>` dùng `<template>`, `attachShadow()` và `customElements.define()`.

Yêu cầu:

- Named slot `title` cho tiêu đề.
- Default slot cho phần giải thích, có fallback “Chưa có mô tả”.
- Named slot `action` cho liên kết hoặc nút phù hợp.
- Hai instance: “Bảng dữ liệu” và “Biểu mẫu”, mỗi instance có nội dung khác nhau.
- Dùng heading và liên kết có tên rõ nghĩa.
- Thử tắt JavaScript, quan sát nội dung Light DOM còn có ích không.

### Bài 3 — Tìm lỗi phân phối

Xét các đoạn sau, giả định shadow root có `<slot name="heading">` và `<slot>`:

```html
<lesson-panel>
  <div>
    <h2 slot="heading">Phần tử table</h2>
  </div>
  <span slot="heding">Sai tên slot</span>
  <p>Nội dung bảng dữ liệu.</p>
</lesson-panel>
```

Hãy chỉ ra ít nhất **ba điều** cần hiểu hoặc sửa. Viết lại markup để tiêu đề `h2` được gán đúng named slot và phụ đề không bị “mất”.

### Bài 4 — Fallback và khoảng trắng

Giả định component có:

```html
<slot name="title">Tiêu đề mặc định</slot>
<slot>Chưa có mô tả.</slot>
```

So sánh ba Light DOM:

```html
<!-- A -->
<lesson-panel></lesson-panel>

<!-- B -->
<lesson-panel><span slot="title"></span></lesson-panel>

<!-- C -->
<lesson-panel>
  <span slot="title">Bài học</span>
</lesson-panel>
```

Nêu fallback nào có thể xuất hiện ở A, B, C. Giải thích vì sao trường hợp C **có thể không hiện “Chưa có mô tả.”** dù không có đoạn văn nội dung.

### Bài 5 — Dùng Console kiểm tra

Với component bạn tạo ở bài 2:

1. Tìm slot `title` qua `shadowRoot.querySelector()`.
2. In `assignedElements()` và `assignedNodes()` của slot mặc định.
3. Thêm một `<p>` trực tiếp vào host; xem nó vào slot nào.
4. Gắn `slot="action"` cho `<p>`, quan sát thay đổi.
5. Lắng nghe `slotchange`; phân biệt thêm/bớt nút với đổi chữ bên trong một phần tử slotted.

### Bài 6 — Styling và truy cập

Một template có `<slot name="title">`, còn Light DOM có:

```html
<div slot="title">
  <h2>Thẻ HTML ngữ nghĩa</h2>
</div>
```

Yêu cầu:

1. Giải thích tại sao `::slotted(h2)` không chọn được h2 trong trường hợp này.
2. Đề xuất ít nhất hai cách sửa thiết kế, trong đó có cách đưa `h2` thành phần tử được gán trực tiếp.
3. Kiểm tra thứ tự Tab và tên liên kết trong một card có `slot="action"`.
4. Viết một ghi chú về rủi ro đặt label trong Light DOM và input trong Shadow DOM.
5. Giải thích tại sao cần thử khi JavaScript bị tắt.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `h2` vào `title`; cả hai `p` vào slot mặc định; `a` vào `action`. Tiêu đề fallback bị thay vì đã có nút gán title. `h2.parentElement` vẫn là `course-card`, không phải header Shadow DOM.

**Bài 2:** Một mẫu rút gọn:

```html
<template id="lesson-template">
  <article>
    <header><slot name="title">Bài học</slot></header>
    <div><slot>Chưa có mô tả.</slot></div>
    <footer><slot name="action"></slot></footer>
  </article>
</template>

<lesson-panel>
  <h2 slot="title">Bảng dữ liệu</h2>
  <p>Học caption, th và tbody.</p>
  <a slot="action" href="/tables">Mở bài học bảng</a>
</lesson-panel>

<lesson-panel>
  <h2 slot="title">Biểu mẫu</h2>
  <p>Gắn nhãn cho từng điều khiển.</p>
  <a slot="action" href="/forms">Mở bài học form</a>
</lesson-panel>

<script>
  class LessonPanel extends HTMLElement {
    constructor() {
      super();
      const template = document.getElementById("lesson-template");
      const root = this.attachShadow({ mode: "open" });
      root.append(template.content.cloneNode(true));
    }
  }
  customElements.define("lesson-panel", LessonPanel);
</script>
```

**Bài 3:** `h2` là con sâu trong `div` nên không gán trực tiếp; `slot="heding"` sai tên `heading`; có thể thiếu fallback/khả năng đọc nếu nội dung không phân phối. Một cách sửa:

```html
<lesson-panel>
  <h2 slot="heading">Phần tử table</h2>
  <p>Phụ đề: làm quen với cấu trúc hàng và cột.</p>
  <p>Nội dung bảng dữ liệu.</p>
</lesson-panel>
```

**Bài 4:** A không có nút Light DOM nên fallback của cả title và default có thể hiện. B có phần tử `span` rỗng gán title, nên fallback title không hiện; default chưa có nút nên fallback default có thể hiện. C có span gán title và thường có Text node khoảng trắng trực tiếp, nên fallback của default **có thể bị thay bởi khoảng trắng**, không hiện câu “Chưa có mô tả.”.

**Bài 5:** `assignedNodes()` có thể chứa Text node; `assignedElements()` chỉ lấy element. Thêm `p` con trực tiếp không có `slot` đưa nó vào default; đổi `slot` thành action đưa nó vào named slot (nếu tồn tại). `slotchange` quan sát phân phối nút, không bảo đảm phản hồi khi chỉ sửa chữ sâu bên trong.

**Bài 6:** Nút được phân phối là `div`, không phải `h2`. Có thể gắn `slot="title"` lên chính `h2` ở cấp con trực tiếp, hoặc chấp nhận styling cho wrapper và định kiểu phần con bằng CSS của Light DOM. Không dựa vào selector `::slotted()` đi sâu hậu duệ. Quan hệ label/ID không tự vượt shadow boundary; thiết kế ngữ nghĩa và kiểm thử bằng bàn phím/trình đọc màn hình.

</details>

## 16. Ghi nhớ và tài liệu tham khảo

- `<slot>` là **điểm phân phối trong Shadow DOM**. Phần tử con Light DOM có `slot="x"` được gán vào `<slot name="x">` phù hợp; các nút không chỉ định tên có thể vào slot mặc định.
- **Phân phối không di chuyển nút DOM**: `parentElement` của phần tử slotted vẫn là host hoặc cha Light DOM ban đầu.
- Nhiều phần tử có thể cùng vào một slot; tên slot nên duy nhất trong shadow root. Phần tử con **không khớp tên** không tự chuyển vào default.
- Fallback bên trong slot hiển thị khi **không có nút được gán**. Nút rỗng hoặc khoảng trắng được gán cũng có thể làm fallback biến mất.
- `assignedNodes()`, `assignedElements()` và `slotchange` giúp kiểm tra phân phối; `slotchange` không phải sự kiện mọi thay đổi nội dung sâu.
- `::slotted()` chỉ chọn **phần tử được gán trực tiếp**, không chọn mọi hậu duệ hoặc Text node.
- Slot không tự tạo nhãn, sửa biểu mẫu, bảo mật dữ liệu hay tải nội dung từ API. Giữ HTML ngữ nghĩa, đường dẫn hoạt động, focus rõ và kiểm thử công nghệ hỗ trợ.
- Với component tạo shadow bằng JavaScript, hãy đặt **nội dung thiết yếu ở Light DOM** để trang vẫn hữu ích khi script tải chậm hoặc không chạy; fallback trong template chưa được gắn không đủ.
- Kiểm tra bằng **Elements, Console, Accessibility Tree, bàn phím, tắt CSS/JavaScript và mô phỏng tải chậm**.

Tài liệu tham khảo:

- [HTML Standard — The slot element](https://html.spec.whatwg.org/multipage/scripting.html#the-slot-element)
- [MDN — Using templates and slots](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_templates_and_slots)
- [MDN — `<slot>`: The Web Component Slot element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/slot)
- [MDN — Global attribute `slot`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/slot)
- [MDN — `HTMLSlotElement.assignedNodes()`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/assignedNodes)
- [MDN — `HTMLSlotElement`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement)
- [MDN — CSS `::slotted()`](https://developer.mozilla.org/en-US/docs/Web/CSS/::slotted)
- [MDN — Using shadow DOM](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_shadow_DOM)
- [MDN — Declarative Shadow DOM](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template#declarative_shadow_dom)
