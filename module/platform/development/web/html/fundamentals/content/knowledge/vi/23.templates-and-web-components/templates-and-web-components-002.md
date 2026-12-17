# Phân biệt `template.content` với phần tử thông thường trong DOM

> **Chương:** Template và cấu trúc tái sử dụng  
> **Trọng tâm:** Hiểu rằng `<template>` là một phần tử HTML có cơ chế **lưu cấu trúc DOM chưa được kích hoạt**, không chỉ là một khối “đang ẩn bằng CSS”. Nội dung viết bên trong `<template>` được trình duyệt phân tích thành `DocumentFragment` có thể đọc qua `template.content`, chứ không trở thành các nút con thông thường của phần tử `<template>` trong DOM tài liệu. Khi cần sử dụng, ứng dụng **sao chép hoặc chuyển** những nút đó vào vị trí thật trên trang.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt phần tử `HTMLTemplateElement` và `DocumentFragment` mà thuộc tính `content` trả về.
2. Giải thích vì sao `template.childNodes` khác `template.content.childNodes` và vì sao `document.querySelector()` không tìm trực tiếp được những phần tử nằm trong template content.
3. Phân biệt nội dung **chưa kích hoạt** (*inert*) của `<template>` với phần tử thông thường có `hidden` hoặc CSS `display: none`.
4. Tạo bản sao bằng `template.content.cloneNode(true)` hoặc `document.importNode(template.content, true)`, rồi chèn vào DOM.
5. Hiểu sự khác nhau giữa **copy** và **move**: chèn `DocumentFragment` trực tiếp sẽ chuyển các nút con ra khỏi fragment.
6. Biết cách liên kết sự kiện với những phần tử **sẽ tồn tại** sau khi chèn, thay vì gắn listener vào chính fragment.
7. Xử lý thông tin người dùng bằng `textContent` và API DOM phù hợp, tránh biến dữ liệu không tin cậy thành HTML hoặc tạo `id` trùng lặp.
8. Nhận diện trường hợp đặc biệt `<template shadowrootmode="open">` của **Declarative Shadow DOM** mà không nhầm với template thông thường.
9. Xây dựng ví dụ HTML tái sử dụng danh sách bài học, có nội dung nền tảng vẫn đọc được khi CSS hoặc JavaScript lỗi.

## 1. Bài toán: một cấu trúc HTML được dùng lại nhiều lần

Giả sử trang học HTML hiển thị một danh sách bài học. Mỗi bài có cùng bố cục:

- Tên bài.
- Mô tả ngắn.
- Liên kết tới nội dung bài.
- Nút “Đánh dấu quan tâm”.

Viết mỗi thẻ bài bằng HTML thủ công là phù hợp khi danh sách cố định, nhưng có thể cần **tạo thêm thẻ từ dữ liệu** khi người dùng lọc hoặc mở rộng nội dung.

Một cách dùng HTML template:

~~~html
<ul id="danh-sach-bai">
  <li>
    <h2>Giới thiệu HTML</h2>
    <p>Tìm hiểu vai trò của HTML trong một trang web.</p>
    <a href="/bai-hoc/gioi-thieu">Đọc bài</a>
  </li>
</ul>

<template id="mau-bai-hoc">
  <li class="bai-hoc">
    <h2 class="tieu-de"></h2>
    <p class="mo-ta"></p>
    <a class="lien-ket" href="#">Đọc bài</a>
    <button type="button" class="danh-dau">Đánh dấu quan tâm</button>
  </li>
</template>
~~~

**Ngay khi tải HTML:**

- Người dùng nhìn thấy bài **Giới thiệu HTML** trong danh sách.
- Người dùng **không** nhìn thấy `<li class="bai-hoc">` nằm trong `<template>`.
- Trình duyệt đã phân tích cấu trúc bên trong template, nhưng chưa chèn nó vào danh sách đang hiển thị.
- JavaScript có thể lấy cấu trúc mẫu, sao chép, điền dữ liệu rồi chèn từng bài mới.

Điểm khác biệt quan trọng không nằm ở màu sắc hay CSS: **nội dung của `<template>` không phải các nút con thông thường của phần tử `<template>` trong cây DOM trang**.

## 2. Trình duyệt phân tích `<template>` như thế nào?

Xét đoạn:

~~~html
<main>
  <h1>Thư viện HTML</h1>

  <template id="mau-the">
    <article class="the-bai">
      <h2>Tiêu đề mẫu</h2>
      <p>Nội dung mẫu</p>
    </article>
  </template>
</main>
~~~

Một biểu diễn khái quát của cấu trúc:

~~~text
Document
└── html
    └── body
        └── main
            ├── h1
            │   └── "Thư viện HTML"
            └── template#mau-the     (phần tử thật trong DOM)
                └── .content         (DocumentFragment riêng)
                    └── article.the-bai
                        ├── h2
                        │   └── "Tiêu đề mẫu"
                        └── p
                            └── "Nội dung mẫu"
~~~

**Cẩn thận với sơ đồ:** nét vẽ `template → .content` thể hiện **quan hệ API chuyên biệt**, **không** có nghĩa `DocumentFragment` là một `childNode` thông thường của phần tử template. Nút `article` nằm trong fragment được trả về bởi `content`.

### 2.1. Phần tử template có mặt trong DOM

~~~js
const template = document.getElementById("mau-the");

console.log(template instanceof HTMLTemplateElement); // true
console.log(template.parentElement?.tagName);         // "MAIN"
~~~

Bạn có thể tìm `<template>` bằng `getElementById()` hoặc `querySelector()` như một phần tử bình thường. Bản thân `<template>` nằm trong DOM ở vị trí mã nguồn đặt nó.

### 2.2. Nhưng những phần tử viết bên trong **không phải** `template.children`

~~~js
const template = document.getElementById("mau-the");

console.log(template.children.length);               // 0
console.log(template.childNodes.length);             // 0
console.log(template.querySelector("article"));      // null

console.log(template.content instanceof DocumentFragment); // true
console.log(template.content.querySelector("article") !== null); // true
~~~

Đối với template được phân tích **bình thường từ mã HTML** như ví dụ trên, trình duyệt đặt nội dung vào fragment chuyên biệt. Do đó, các phép truy vấn nút con theo mô hình DOM thông thường trên chính phần tử template không thấy `article`.

**Chi tiết cần biết:** nếu cố tình gọi `template.appendChild(node)` từ JavaScript, bạn đang thêm một nút con trực tiếp vào phần tử template — một trường hợp **không phù hợp với mô hình nội dung của template**, không giống việc thêm nút vào `template.content`. Không dùng cách này để xây dựng một template chuẩn.

### 2.3. Truy vấn từ `document` cũng không đi xuyên vào template content

~~~js
const template = document.getElementById("mau-the");

// Nếu chỉ có article trong template:
console.log(document.querySelector(".the-bai")); // null

// Cách đúng để tìm article trong template:
console.log(template.content.querySelector(".the-bai"));
~~~

`document.querySelector()` duyệt cây DOM của tài liệu; nó **không tự duyệt vào một `DocumentFragment` được giữ riêng** như `template.content`.

Điều này giúp template có thể chứa bản mẫu mà không gây nhầm lẫn với những phần tử **đã được kích hoạt trong trang**.

### 2.4. `innerHTML` dễ làm người học tưởng template hoạt động như `<div>`

Bạn có thể thấy:

~~~js
const template = document.getElementById("mau-the");

console.log(template.innerHTML); // Có thể cho thấy markup article bên trong.
console.log(template.childNodes.length); // 0.
~~~

Không có mâu thuẫn. Với `HTMLTemplateElement`, việc đọc/đặt `innerHTML` có quy tắc chuyên biệt liên quan tới **template content**, không chứng minh các phần tử mẫu là `childNodes` trực tiếp của template.

**Nguyên tắc khi dùng API DOM:** truy cập các phần tử mẫu qua `template.content`, thay vì suy luận rằng `innerHTML` có nội dung thì `template.firstChild` cũng phải tồn tại.

## 3. `template.content` là gì?

`HTMLTemplateElement.content` là một thuộc tính **chỉ đọc ở mức tham chiếu** trả về `DocumentFragment` chứa nội dung mẫu. Bạn có thể thao tác với các nút **bên trong** fragment, nhưng không gán một fragment khác trực tiếp cho thuộc tính này như cách gán biến thông thường.

~~~js
const template = document.getElementById("mau-the");
const fragment = template.content;

console.log(fragment.nodeType === Node.DOCUMENT_FRAGMENT_NODE); // true
console.log(fragment.querySelector("article")?.tagName);        // "ARTICLE"
~~~

### 3.1. `DocumentFragment` khác phần tử DOM

| Tính chất | `Element` thông thường, ví dụ `<div>` | `DocumentFragment` |
| --- | --- | --- |
| Có tên thẻ như `DIV`, `ARTICLE` | Có | Không |
| Có thể chứa các nút con | Có | Có |
| Có thể gọi `querySelector()` trên chính đối tượng | Có | Có |
| Là một phần tử hiển thị trong trang khi kết nối vào DOM | Có thể | **Không phải một hộp phần tử để hiển thị** |
| Có thể dùng `append()` để thêm các nút con vào nơi khác | Có | Có |
| Khi append chính đối tượng vào một phần tử đích | Chuyển **toàn bộ element** cùng cây con | Chuyển **các nút con của fragment**; fragment còn rỗng |

`DocumentFragment` là một **vùng chứa tạm** của các nút DOM, rất hữu ích để xây dựng hoặc sao chép một nhóm nút trước khi chèn vào trang.

### 3.2. Nội dung template có `ownerDocument` riêng

Một điểm nâng cao nhưng có ý nghĩa khi dùng Web Components:

~~~js
const template = document.getElementById("mau-the");

console.log(template.ownerDocument === document);         // true
console.log(template.content.ownerDocument === document); // false, trong trang HTML thường.
~~~

Theo cơ chế template content của HTML, fragment thường được sở hữu bởi một **tài liệu riêng ở trạng thái không hoạt động** (*inert template document*). Điều này góp phần lý giải vì sao nội dung không được kích hoạt như phần tử bình thường trên trang.

Đó **không** phải một iframe hay một trang đang được tải độc lập. Trong trường hợp đặc biệt nếu template được tạo trong chính tài liệu dùng để giữ template content, `ownerDocument` có thể cùng đối tượng. Đừng dùng phép so sánh ở trên làm điều kiện nghiệp vụ; chỉ cần hiểu **template content không nằm trong cây hiển thị của document hiện tại**.

### 3.3. `DocumentFragment` không tạo vùng cách ly CSS

Các nút còn ở trong `template.content` không được render. Khi bạn chèn một bản sao vào DOM thường, chúng **trở thành phần tử trong DOM thường** và chịu các quy tắc CSS của trang.

**Không** đồng nhất `DocumentFragment` với `ShadowRoot`:

- Fragment của template là **nơi lưu cấu trúc chưa chèn**.
- Shadow root là một **gốc cây Shadow DOM** gắn với một host, có quy tắc đóng gói cây và CSS riêng.

Chủ đề Shadow DOM có liên quan tới Web Components, nhưng không phải mọi `<template>` đều tạo Shadow DOM.

## 4. “Inert” nghĩa là gì đối với nội dung `<template>`?

Khi `<template>` được dùng để lưu nội dung mẫu thông thường, các nút nằm trong `content` được **phân tích cú pháp nhưng chưa hoạt động như nội dung của trang**.

Ví dụ:

~~~html
<template id="mau-hoi-dap">
  <section>
    <h2>Một câu hỏi mẫu</h2>
    <p>Nội dung câu hỏi chưa xuất hiện trên trang.</p>
    <button type="button">Xem gợi ý</button>
  </section>
</template>
~~~

Trước khi các nút được chèn vào DOM đang hiển thị:

- Đoạn `<h2>` không xuất hiện như một tiêu đề đang render.
- Nút `<button>` không tham gia điều hướng Tab của trang như một nút đang dùng.
- CSS của trang không bố trí những nút đó trong layout đang hiển thị.
- Các script nằm bên trong template không được chạy **trong lúc chỉ được lưu ở template content**.
- Các tài nguyên như ảnh không được xử lý **như những tài nguyên của nội dung đang hoạt động** chỉ bởi việc xuất hiện trong template content; việc tải cụ thể còn phụ thuộc loại tài nguyên và thời điểm kích hoạt.

**Giới hạn quan trọng:** không được khẳng định “mọi tài nguyên chắc chắn không bao giờ được tải” hay “script trong template không bao giờ có thể chạy”. Khi một bản sao được đưa vào cây tài liệu, các quy tắc kích hoạt, xử lý tài nguyên và script có thể thay đổi. Nếu cần tải tài nguyên đúng lúc hoặc kiểm soát script, hãy thiết kế và kiểm thử hành vi rõ ràng.

### 4.1. Inert không có nghĩa trình duyệt chưa đọc nội dung

~~~html
<template id="mau-anh">
  <figure>
    <img src="/assets/html-bai-hoc.webp"
         alt="Sơ đồ cấu trúc tài liệu HTML">
    <figcaption>Cấu trúc HTML.</figcaption>
  </figure>
</template>
~~~

Trình duyệt đã tạo cấu trúc nút `figure`, `img`, `figcaption` trong fragment. Tuy nhiên, chúng **chưa được hiển thị**; hành vi tải ảnh có thể bắt đầu khi nội dung được kích hoạt. Khi xây dựng giao diện dựa trên template, không nên xem việc đặt `src` vào template như một cơ chế preload có bảo đảm.

### 4.2. Không nhét logic khởi tạo vào template rồi trông đợi nó chạy

~~~html
<!-- Tránh thiết kế theo cách này. -->
<template id="mau-ky-vong-script">
  <button type="button" class="nut">Nhấn thử</button>
  <script>
    console.log("Tôi không chạy chỉ vì template được phân tích.");
  </script>
</template>
~~~

Script trong template không chạy khi còn ở fragment inert. Khi nội dung được đưa vào một document hoạt động, quy tắc script có thể tạo ra những hành vi khó theo dõi nếu tác giả đặt mã khởi tạo ngay trong bản mẫu.

**Thiết kế tốt hơn:** giữ cấu trúc HTML trong template, rồi gắn sự kiện hoặc khởi tạo hành vi **bằng JavaScript rõ ràng** ở nơi tạo bản sao. Điều này giúp tránh phụ thuộc vào thời điểm parser và thời điểm chèn.

## 5. So sánh với `<div hidden>` hoặc `display: none`

Một `<div>` có `hidden`:

~~~html
<div id="noi-dung-an" hidden>
  <article class="the-bai">
    <h2>Bài học ẩn</h2>
    <p>Vẫn là nội dung DOM thường.</p>
  </article>
</div>
~~~

Nội dung trong `div` **vẫn là hậu duệ DOM bình thường** của `div`. Có thể truy vấn trực tiếp:

~~~js
const div = document.getElementById("noi-dung-an");

console.log(div.querySelector("article") !== null);       // true
console.log(document.querySelector("#noi-dung-an article") !== null); // true
~~~

Với CSS `display: none`, cấu trúc nút trong DOM cũng **vẫn tồn tại dưới phần tử cha**.

| Tiêu chí | `<template>` thông thường | `<div hidden>` | `<div style="display:none">` |
| --- | --- | --- | --- |
| Phần tử chứa xuất hiện trong DOM tài liệu | Có | Có | Có |
| Nội dung bên trong là `childNodes` trực tiếp/thường của phần tử chứa | **Không**; nằm trong `content` | Có | Có |
| `document.querySelector()` tìm được nội dung con | Không trực tiếp | Có | Có |
| Nội dung render ban đầu | Không | Thường không | Không theo CSS |
| Hành vi script/resource như nội dung trang bình thường | **Không khi còn inert** | DOM bình thường; ẩn hiển thị không tự vô hiệu hóa script hoặc tải tài nguyên | DOM bình thường; `display:none` không tự vô hiệu hóa script hoặc tài nguyên |
| Mục đích điển hình | **Lưu cấu trúc để tái sử dụng** | Ẩn nội dung đang thuộc tài liệu | Điều khiển cách trình bày qua CSS |
| Khi muốn tạo bản sao nhiều lần | `content` + clone/import | Phải tự sao chép DOM thường | Phải tự sao chép DOM thường |

**Đừng dùng `display: none` như một cơ chế “không cho script chạy”.** CSS kiểm soát cách hiển thị, không làm một subtree bình thường trở thành template content inert.

### 5.1. Ví dụ có script để tránh hiểu nhầm

~~~html
<div hidden>
  <p>Đang ẩn khỏi hiển thị.</p>
</div>
<script>
  console.log("Script ở ngoài template vẫn được thực thi bình thường.");
</script>
~~~

Trạng thái `hidden` của `div` không ngăn script bên cạnh chạy. Tương tự, một script thường nằm bên trong một `div hidden` vẫn chịu quy tắc xử lý script của HTML, không được vô hiệu hóa chỉ vì ancestor ẩn.

### 5.2. Khi nào chọn cách nào?

Hãy tự hỏi:

- **Muốn chứa mẫu thẻ sẽ được sao chép nhiều lần** → `<template>`.
- **Muốn ẩn một thông báo hiện có rồi hiện lại khi cần** → `hidden`, với quản lý focus/trạng thái phù hợp.
- **Muốn ẩn nội dung vì yêu cầu bố cục responsive** → cân nhắc CSS, tránh làm mất thông tin quan trọng.
- **Muốn lưu một chuỗi dữ liệu** → dùng cơ chế dữ liệu phù hợp, không tự động biến mọi dữ liệu thành markup template.

## 6. Đọc nội dung mẫu: `template.content.querySelector()`

Giả sử có template:

~~~html
<template id="the-bai-hoc">
  <article class="the-bai">
    <h2 class="ten-bai">Tên mẫu</h2>
    <p class="mo-ta-bai">Mô tả mẫu.</p>
  </article>
</template>
~~~

JavaScript:

~~~js
const template = document.getElementById("the-bai-hoc");

// Đúng: tìm phần tử trong fragment.
const article = template.content.querySelector(".the-bai");
const heading = template.content.querySelector(".ten-bai");

console.log(article?.tagName);    // "ARTICLE"
console.log(heading?.textContent); // "Tên mẫu"

// Sai mô hình mong đợi: tìm dưới chính element template.
console.log(template.querySelector(".the-bai")); // null
~~~

### 6.1. Chú ý khoảng trắng trong mã nguồn

Một template thường chứa xuống dòng và khoảng trắng:

~~~html
<template id="mau-khoang-trang">
  <p>Xin chào</p>
</template>
~~~

Trong DOM, `template.content.firstChild` **có thể là một text node chứa khoảng trắng**, không phải `<p>`. Đừng viết:

~~~js
const p = document.getElementById("mau-khoang-trang")
  .content.firstChild;

console.log(p.tagName); // Có thể undefined nếu firstChild là Text.
~~~

Thay bằng:

~~~js
const p = document.getElementById("mau-khoang-trang")
  .content.querySelector("p");

console.log(p?.tagName); // "P"
~~~

Khi cần phần tử đầu tiên, `firstElementChild` cũng có thể hữu ích; nhưng nếu cần một phần tử cụ thể, selector có ý nghĩa thường dễ hiểu hơn.

### 6.2. `querySelector()` trên fragment không tìm bên ngoài fragment

~~~js
const fragment = template.content;

// Phạm vi tìm kiếm chỉ nằm trong fragment.
const title = fragment.querySelector(".ten-bai");
~~~

Không dựa vào CSS selector từ document để truy vấn một mẫu còn inert; đối tượng `DocumentFragment` tạo **phạm vi truy vấn rõ ràng** cho nội dung mẫu.

## 7. Sao chép và chèn: `cloneNode(true)`, `importNode()`, `append()`

Mục đích của template thường là **tạo nhiều bản sao có cùng cấu trúc**, sau đó điền các dữ liệu khác nhau.

### 7.1. Cách cơ bản: clone sâu nội dung mẫu

~~~html
<ul id="danh-sach">
  <li>Một bài học đã có sẵn.</li>
</ul>

<template id="mau-li">
  <li class="muc-moi">
    <strong class="ten-bai"></strong>
    <span class="ghi-chu"></span>
  </li>
</template>
~~~

~~~js
const template = document.getElementById("mau-li");
const danhSach = document.getElementById("danh-sach");

const fragment = template.content.cloneNode(true);
fragment.querySelector(".ten-bai").textContent =
  "HTML có ngữ nghĩa";
fragment.querySelector(".ghi-chu").textContent =
  " — Bài mới trong danh sách";

danhSach.append(fragment);
~~~

Kết quả: nút `<li>` mới được chèn **vào danh sách đang hiển thị**. Template gốc vẫn giữ nguyên nội dung, sẵn sàng sao chép lần tiếp theo.

### 7.2. Vì sao phải là `cloneNode(true)`?

Tham số `true` yêu cầu sao chép **cả cây con** (*deep clone*):

~~~js
const dayDu = template.content.cloneNode(true);
const chiFragment = template.content.cloneNode(false);

console.log(dayDu.querySelector("li") !== null); // true
console.log(chiFragment.querySelector("li"));    // null
~~~

Nếu dùng `false`, bạn có thể chỉ tạo một fragment rỗng mà không sao chép các phần tử mẫu. Các `<li>`, `<strong>`, `<span>` sẽ không có mặt.

### 7.3. `document.importNode(template.content, true)` thường là lựa chọn tốt

~~~js
const template = document.getElementById("mau-li");
const fragment = document.importNode(template.content, true);

document.getElementById("danh-sach").append(fragment);
~~~

Với HTML thường, `cloneNode(true)` và `document.importNode(..., true)` đều có thể tạo ra **bản sao sâu**.

Tuy nhiên, chúng khác nhau về **tài liệu sở hữu bản sao**:

- `cloneNode(true)` sao chép trong ngữ cảnh `ownerDocument` của nút nguồn.
- `document.importNode(template.content, true)` sao chép trong ngữ cảnh của **document đích**.

Vì `template.content` của trang HTML bình thường được sở hữu bởi một **tài liệu inert riêng**, nên khi mẫu chứa **custom elements**, ngữ cảnh tài liệu còn ảnh hưởng tới việc dùng `CustomElementRegistry` phù hợp. Tài liệu MDN khuyến nghị `document.importNode()` cho template có custom elements, để bản sao được tạo trong ngữ cảnh document hiện hành. Đây là điểm kỹ thuật đáng lưu ý khi đi sâu vào Web Components.

**Trong bài học này:** ưu tiên `document.importNode(template.content, true)` cho ví dụ tổng quát, đồng thời hiểu `cloneNode(true)` vẫn là thao tác sao chép DOM hợp lệ trong những trường hợp phù hợp.

### 7.4. Clone xong mới điền dữ liệu

~~~js
const template = document.getElementById("the-bai-hoc");
const banSao = document.importNode(template.content, true);

banSao.querySelector(".ten-bai").textContent =
  "Cấu trúc HTML";

banSao.querySelector(".mo-ta-bai").textContent =
  "Dùng thẻ phù hợp với ý nghĩa nội dung.";

document.querySelector("main").append(banSao);
~~~

Điểm quan trọng: các thay đổi xảy ra trên **bản sao**, **không sửa mẫu gốc**. Lần tạo bài tiếp theo nhận cấu trúc ban đầu, không bị dính dữ liệu của lần trước.

### 7.5. `template.cloneNode(true)` không giống `template.content.cloneNode(true)`

Hai lời gọi:

~~~js
const saoChepTemplate = template.cloneNode(true);
const saoChepNoiDung = template.content.cloneNode(true);
~~~

có **kết quả khác loại**:

| Lời gọi | Đối tượng trả về | Điều xảy ra nếu chèn vào DOM |
| --- | --- | --- |
| `template.cloneNode(true)` | Một phần tử `<template>` mới, với nội dung mẫu được sao chép | Nội dung vẫn là **nội dung template inert**, không tự hiện thành thẻ bài. |
| `template.content.cloneNode(true)` | Một `DocumentFragment` chứa bản sao các nút mẫu | Khi chèn fragment, các nút con được đưa vào nơi hiển thị. |
| `document.importNode(template.content, true)` | Một `DocumentFragment` có bản sao trong document đích | Có thể điền dữ liệu rồi chèn các nút con vào nơi hiển thị. |

Đây là khác biệt cốt lõi: **muốn tạo nội dung hiển thị, sao chép `content`, không phải chỉ sao chép phần tử `<template>` rồi đặt cạnh nó**.

## 8. Sao chép khác **di chuyển**: append fragment sẽ làm gì?

Một lỗi phổ biến:

~~~html
<ul id="ds-vi-du"></ul>

<template id="mau-truc-tiep">
  <li>Một mục mẫu</li>
</template>
~~~

~~~js
const template = document.getElementById("mau-truc-tiep");
const ds = document.getElementById("ds-vi-du");

// Không sao chép: chuyển các nút con khỏi fragment gốc.
ds.append(template.content);

console.log(template.content.childNodes.length); // 0.
~~~

Khi chèn một `DocumentFragment`:

1. Các nút con của fragment được **di chuyển** vào vị trí đích.
2. Bản thân fragment **không** trở thành một phần tử bao ngoài trong DOM đích.
3. Fragment sau thao tác thường **trống**.
4. Trong ví dụ trên, nội dung gốc của template bị rút ra khỏi `content`; lần sau không còn gì để sao chép từ mẫu đó.

### 8.1. Cách đúng nếu muốn tái sử dụng

~~~js
const template = document.getElementById("mau-truc-tiep");
const ds = document.getElementById("ds-vi-du");

for (let i = 0; i < 3; i++) {
  const banSao = document.importNode(template.content, true);
  ds.append(banSao);
}
~~~

Kết quả tạo được ba mục, và template gốc **không mất nội dung**.

### 8.2. Bản sao fragment cũng trở nên rỗng sau khi append

~~~js
const banSao = document.importNode(template.content, true);

console.log(banSao.querySelector("li") !== null); // true
ds.append(banSao);
console.log(banSao.querySelector("li")); // null
~~~

Đây là hành vi **bình thường**. Các nút đã chuyển vào `ds`, nên bạn có thể truy vấn từ `ds` hoặc giữ tham chiếu đến các nút cụ thể trước khi chèn:

~~~js
const banSao = document.importNode(template.content, true);
const mucMoi = banSao.querySelector("li");

ds.append(banSao);
console.log(mucMoi?.parentElement === ds); // true.
~~~

### 8.3. Đừng gắn dữ liệu quan trọng lên chính fragment rồi chờ nó đi theo

Vì khi append fragment, **các nút con** mới được đưa vào DOM, những thuộc tính JavaScript, listeners hoặc state gắn trực tiếp trên **đối tượng fragment** không trở thành trạng thái của một phần tử hiển thị mới.

Nếu muốn một thẻ bài xử lý sự kiện, gắn logic lên **phần tử thẻ bài trong fragment** trước khi chèn, hoặc dùng **event delegation** trên phần tử cha thực đang tồn tại.

## 9. Gắn sự kiện cho nội dung được tạo từ template

### 9.1. Sai: gắn listener vào chính fragment

~~~html
<div id="dia-diem"></div>
<template id="mau-nut">
  <button type="button" class="nut-bam">Bấm thử</button>
</template>
~~~

~~~js
const template = document.getElementById("mau-nut");
const fragment = document.importNode(template.content, true);

fragment.addEventListener("click", () => {
  console.log("Đã bấm");
});

document.getElementById("dia-diem").append(fragment);
~~~

Vấn đề: fragment không trở thành ancestor trong cây DOM đích. Vì vậy, sau khi append, sự kiện click trên button **không bubble qua fragment như qua một phần tử cha đang kết nối**. Listener ở fragment không phải lựa chọn phù hợp.

### 9.2. Đúng: gắn listener lên nút **bên trong bản sao**

~~~js
const template = document.getElementById("mau-nut");
const fragment = document.importNode(template.content, true);
const nut = fragment.querySelector(".nut-bam");

nut.addEventListener("click", () => {
  nut.textContent = "Đã bấm!";
});

document.getElementById("dia-diem").append(fragment);
~~~

Listener gắn trên `nut` — chính phần tử được chuyển vào DOM. Sau khi chèn, hành vi vẫn hoạt động.

### 9.3. Đúng: event delegation trên container

Khi tạo hàng trăm thẻ bài, bạn có thể lắng nghe một lần ở container:

~~~html
<ul id="danh-sach-lon"></ul>
~~~

~~~js
const danhSach = document.getElementById("danh-sach-lon");

danhSach.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) return;

  const nut = event.target.closest("button.danh-dau");
  if (!nut || !danhSach.contains(nut)) return;

  nut.textContent = "Đã đánh dấu";
  nut.disabled = true;
});
~~~

Điều kiện `danhSach.contains(nut)` giúp giới hạn xử lý vào các nút thực nằm trong danh sách. Đây là ví dụ hành vi giao diện; nếu “đánh dấu” cần lưu lên máy chủ, phải thiết kế request, phản hồi và kiểm tra quyền riêng.

### 9.4. `cloneNode()` có sao chép event listener không?

Listener gắn bằng `addEventListener()` trên một node **không được sao chép** như một phần của `cloneNode()`. Vì vậy:

- Đừng hy vọng gắn listener lên một nút trong template rồi clone là listener xuất hiện trên mọi bản sao.
- Gắn listener cho từng bản sao sau khi clone, hoặc lắng nghe ở container đã tồn tại.
- Với custom elements, hành vi có thể được tổ chức trong lifecycle của phần tử, nhưng đó là một cơ chế khác, không phải `cloneNode()` sao chép listener thông thường.

## 10. Sử dụng template với dữ liệu: điền bằng API DOM an toàn

Một template thường kết hợp với dữ liệu đến từ API hoặc cấu trúc JavaScript. **Không phải dữ liệu nào cũng an toàn để diễn giải thành HTML.**

### 10.1. Dùng `textContent` cho văn bản

~~~html
<template id="mau-tieu-de">
  <h2 class="tieu-de"></h2>
</template>
~~~

~~~js
const tenBai = "<img src=x onerror=alert(1)>";
const template = document.getElementById("mau-tieu-de");
const fragment = document.importNode(template.content, true);

fragment.querySelector(".tieu-de").textContent = tenBai;
document.querySelector("main").append(fragment);
~~~

Trong ví dụ, chuỗi `<img ...>` được hiển thị như **văn bản**, không được phân tích thành phần tử ảnh có event handler. Đây là cách an toàn và dễ hiểu để hiển thị tiêu đề hoặc mô tả từ nguồn dữ liệu không tin cậy.

**Không dùng ví dụ chuỗi nguy hiểm như dữ liệu chạy thật trong môi trường sản phẩm**; nó chỉ minh họa khác biệt giữa text và markup.

### 10.2. Không thay bằng `innerHTML` với dữ liệu tùy ý

~~~js
// Không an toàn nếu tenBai chứa HTML không tin cậy.
fragment.querySelector(".tieu-de").innerHTML = tenBai;
~~~

`innerHTML` có thể khiến chuỗi được phân tích thành **cấu trúc HTML**. Nếu dữ liệu đến từ người dùng hoặc máy chủ không được kiểm soát, cách này có thể tạo lỗi DOM XSS.

Nếu ứng dụng thực sự cần chấp nhận một tập HTML định dạng (ví dụ bài viết cho phép chữ đậm), cần một cơ chế **sanitization đã được thiết kế rõ**, chính sách bảo mật và kiểm tra phù hợp. Đối với tiêu đề, mô tả, tên học viên hoặc tên tài liệu, ưu tiên **textContent**.

### 10.3. Xử lý `href` và `src` không giống xử lý văn bản

~~~html
<template id="mau-lien-ket">
  <a class="mo-bai">Đọc bài học</a>
</template>
~~~

~~~js
const template = document.getElementById("mau-lien-ket");
const fragment = document.importNode(template.content, true);
const link = fragment.querySelector(".mo-bai");

// Đường dẫn được hệ thống định nghĩa sẵn, không phải URL tùy ý của người dùng.
link.href = "/bai-hoc/html-ngu-nghia";
link.textContent = "Đọc bài HTML ngữ nghĩa";
document.querySelector("main").append(fragment);
~~~

Với một URL đến từ bên ngoài, **không** được chỉ gán chuỗi tùy ý mà không xác minh scheme, origin hoặc chính sách điều hướng của sản phẩm. `textContent` ngăn diễn giải markup trong văn bản nhưng **không tự kiểm tra URL của `href` hoặc `src`**.

### 10.4. Không coi template là biện pháp bảo mật

Nội dung template tuy inert trước khi chèn nhưng **không phải vùng cách ly bảo mật**. Một đoạn markup độc hại được clone vào DOM hoạt động có thể gây tác động tùy theo loại node và cơ chế kích hoạt.

Giữ nguyên tắc:

- Không đưa HTML không tin cậy vào template rồi giả định nó luôn an toàn.
- Không dùng `innerHTML` với dữ liệu tùy ý để tạo nội dung động.
- Kiểm tra URL và dữ liệu theo đúng ngữ cảnh xuất ra.
- Áp dụng CSP hoặc biện pháp phòng vệ phù hợp nếu sản phẩm có yêu cầu, nhưng không xem CSP thay thế việc xử lý đầu vào đúng cách.

## 11. Khả năng tiếp cận và ngữ nghĩa của bản sao

### 11.1. Template chưa kích hoạt không phải nội dung người dùng đang đọc

Các tiêu đề, liên kết và nút chỉ nằm trong `template.content` **không tham gia nội dung hiển thị và cây trợ năng của trang như những phần tử đang được chèn**. Vì vậy, đừng đặt thông tin thiết yếu duy nhất của trang trong template rồi không có cơ chế hiển thị.

Ví dụ không tốt nếu toàn bộ nội dung phụ thuộc JavaScript:

~~~html
<main id="noi-dung"></main>

<template id="mau-duy-nhat">
  <h1>Hướng dẫn sử dụng</h1>
  <p>Thông tin thiết yếu chỉ tồn tại trong template.</p>
</template>

<script src="/assets/khoi-tao.js"></script>
~~~

Nếu script không tải, người dùng có thể không thấy tiêu đề hoặc nội dung thiết yếu.

### 11.2. Thay bằng HTML nền tảng và template bổ sung

~~~html
<main>
  <h1>Hướng dẫn sử dụng</h1>
  <p>Thông tin quan trọng có sẵn ngay từ HTML ban đầu.</p>
  <ul id="danh-sach"></ul>
</main>

<template id="mau-muc">
  <li><a class="lien-ket">Một mục bổ sung</a></li>
</template>
~~~

Nếu JavaScript chạy, ứng dụng có thể tạo thêm mục từ mẫu. Nếu JavaScript không tải, **trang vẫn có nội dung cốt lõi**.

### 11.3. Tránh `id` trùng lặp khi clone nhiều lần

Template:

~~~html
<!-- Rủi ro khi tạo nhiều bản sao cùng id. -->
<template id="mau-trung-id">
  <article>
    <h2 id="tieu-de-co-dinh">Tên bài</h2>
    <p aria-labelledby="tieu-de-co-dinh">Mô tả bài.</p>
  </article>
</template>
~~~

Nếu clone mẫu này nhiều lần vào cùng một document, nhiều phần tử có thể mang **cùng một `id`**, gây truy vấn hoặc liên kết ARIA sai.

Hai hướng giải quyết:

1. **Tránh `id` không cần thiết** trong các nút lặp; dùng cấu trúc ngữ nghĩa trực tiếp như heading và text.
2. Khi cần `for`/`id` hoặc `aria-labelledby`, tạo **ID duy nhất** cho từng bản sao rồi cập nhật mọi thuộc tính tham chiếu tới nó.

Ví dụ với label/input lặp:

~~~html
<template id="mau-ghi-chu">
  <div class="ghi-chu">
    <label class="nhan">Ghi chú</label>
    <input class="o-nhap" name="ghiChu" type="text">
  </div>
</template>
~~~

~~~js
const template = document.getElementById("mau-ghi-chu");
const fragment = document.importNode(template.content, true);
const nhan = fragment.querySelector(".nhan");
const input = fragment.querySelector(".o-nhap");

const idDuyNhat = "ghi-chu-bai-3";
input.id = idDuyNhat;
nhan.htmlFor = idDuyNhat;

document.querySelector("main").append(fragment);
~~~

Trong ứng dụng thật, mỗi lần tạo phải có **ID duy nhất thực sự**, không dùng cùng hằng số `ghi-chu-bai-3` cho tất cả bản sao. Có thể dùng bộ đếm ổn định trong phạm vi trang hoặc một định danh dữ liệu đảm bảo không trùng.

### 11.4. Nút và liên kết cần tên dễ hiểu khi được chèn

Template có:

~~~html
<template id="mau-the-hoc">
  <article>
    <h2 class="ten-bai"></h2>
    <a class="doc-bai" href="#">Đọc bài</a>
  </article>
</template>
~~~

Sau khi chèn, liên kết `href="#"` không nên giữ nguyên nếu không phải đích điều hướng thật. Hãy gán URL hợp lệ từ dữ liệu được kiểm soát và cân nhắc tên liên kết đủ ngữ cảnh khi nhiều thẻ bài nằm cạnh nhau.

Ví dụ:

~~~js
link.textContent = "Đọc bài: " + tenBai;
~~~

Tên rõ giúp người dùng trình đọc màn hình hiểu đích liên kết khi duyệt danh sách liên kết riêng.

### 11.5. Quản lý focus sau khi chèn

Chèn nội dung mới không đồng nghĩa phải **tự chuyển focus** vào đó. Nếu người dùng bấm “Xem thêm bài học”, thường chỉ cần:

- Chèn danh sách.
- Có thể thông báo ngắn qua `role="status"` như “Đã thêm 3 bài học”.
- Để thứ tự Tab tiếp tục hợp lý theo DOM.

Nếu người dùng mở hộp thoại hoặc chuyển sang một tác vụ đòi hỏi focus mới, cần mô hình quản lý focus phù hợp với tương tác đó. **Không tự focus tất cả phần tử vừa clone**.

## 12. Ví dụ hoàn chỉnh: danh sách bài học có HTML nền tảng và template tái sử dụng

Ví dụ này đáp ứng những yêu cầu:

- Một bài học **đã có trong HTML ban đầu**.
- Template chứa cấu trúc thẻ bài tái sử dụng, **không tự hiển thị**.
- JavaScript dùng `document.importNode(template.content, true)`, điền văn bản bằng `textContent`, tạo liên kết từ đường dẫn cố định.
- Listener được gắn vào **nút con của fragment**, không gắn vào fragment.
- Không có `id` bị lặp giữa các bản sao.
- Người dùng nhận thông báo bổ sung khi danh sách được mở rộng.
- Nếu script hoặc CSS lỗi, **bài học ban đầu và các liên kết chính vẫn hoạt động**.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Thực hành template content và DOM trong HTML">
    <title>Thư viện bài học HTML</title>
    <style>
      body {
        max-width: 52rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }

      .danh-sach-bai {
        list-style: none;
        padding: 0;
      }

      .the-bai {
        border: 1px solid currentColor;
        padding: 1rem;
        margin-block: 1rem;
      }

      .the-bai h2 {
        margin-block-start: 0;
      }

      button,
      a {
        font: inherit;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 2px;
      }
    </style>
  </head>
  <body>
    <header>
      <p>Nền tảng học HTML</p>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/bai-hoc">Danh sách bài học</a>
      </nav>
    </header>

    <main>
      <h1>Thư viện bài học HTML</h1>
      <p>
        Bài học đầu tiên có sẵn trong HTML.
        Các thẻ bổ sung sẽ được tạo khi JavaScript hoạt động.
      </p>

      <ul id="danh-sach-bai" class="danh-sach-bai">
        <li class="the-bai">
          <article>
            <h2>Vai trò của HTML</h2>
            <p>Tìm hiểu cấu trúc và ý nghĩa nội dung web.</p>
            <a href="/bai-hoc/vai-tro-html">
              Đọc bài: Vai trò của HTML
            </a>
          </article>
        </li>
      </ul>

      <p id="trang-thai" role="status"></p>

      <template id="mau-bai">
        <li class="the-bai">
          <article>
            <h2 class="ten-bai"></h2>
            <p class="mo-ta"></p>
            <p>
              <a class="mo-bai">Đọc bài</a>
            </p>
            <button type="button" class="danh-dau">
              Đánh dấu quan tâm
            </button>
          </article>
        </li>
      </template>
    </main>

    <script>
      // Ví dụ dùng dữ liệu tĩnh do ứng dụng định nghĩa.
      // Nếu nhận từ API, phải kiểm tra schema, URL và quyền phù hợp.
      const cacBai = [
        {
          ten: "Ngữ nghĩa trang",
          moTa: "Phân biệt cấu trúc trang và ý nghĩa thẻ.",
          duongDan: "/bai-hoc/ngu-nghia-trang"
        },
        {
          ten: "Biểu mẫu HTML",
          moTa: "Tạo nhãn, trường nhập và nút gửi có nghĩa.",
          duongDan: "/bai-hoc/bieu-mau-html"
        },
        {
          ten: "Template content",
          moTa: "Dùng cấu trúc HTML chưa kích hoạt để tạo thẻ bài.",
          duongDan: "/bai-hoc/template-content"
        }
      ];

      const template = document.getElementById("mau-bai");
      const danhSach = document.getElementById("danh-sach-bai");
      const trangThai = document.getElementById("trang-thai");

      if (template instanceof HTMLTemplateElement && danhSach) {
        for (const bai of cacBai) {
          // Sao chép fragment trong ngữ cảnh document đích.
          const fragment = document.importNode(template.content, true);

          const ten = fragment.querySelector(".ten-bai");
          const moTa = fragment.querySelector(".mo-ta");
          const link = fragment.querySelector(".mo-bai");
          const nut = fragment.querySelector(".danh-dau");

          // Điền chữ bằng textContent, không parse thành HTML.
          ten.textContent = bai.ten;
          moTa.textContent = bai.moTa;
          link.textContent = "Đọc bài: " + bai.ten;

          // URL đến từ danh sách cố định do ứng dụng kiểm soát.
          link.href = bai.duongDan;

          // Listener gắn vào nút thật sẽ được chuyển vào DOM.
          nut.addEventListener("click", () => {
            nut.textContent = "Đã đánh dấu quan tâm";
            nut.disabled = true;
          });

          // Các nút con được chuyển vào ul; fragment rỗng sau đó.
          danhSach.append(fragment);
        }

        trangThai.textContent =
          "Đã bổ sung " + cacBai.length + " bài học vào danh sách.";
      }
    </script>
  </body>
</html>
~~~

### 12.1. Phân tích cấu trúc khi mới tải

Lúc HTML được phân tích:

1. `<ul>` đã có một `<li>` thật với liên kết đến bài **Vai trò của HTML**.
2. `<template id="mau-bai">` là phần tử có mặt trong document.
3. `<li>` bên trong template thuộc `template.content`, không phải mục đang hiển thị của danh sách.
4. Các nút `<h2>`, `<p>`, `<a>`, `<button>` trong template **chưa tham gia giao diện**.

### 12.2. Phân tích khi JavaScript chạy

Với mỗi phần tử dữ liệu:

1. `document.importNode(template.content, true)` tạo một fragment chứa bản sao sâu.
2. `fragment.querySelector()` lấy đúng các nút **trong bản sao hiện tại**.
3. `textContent` gán dữ liệu văn bản an toàn.
4. `link.href` được đặt từ đường dẫn tĩnh do ứng dụng kiểm soát.
5. Listener `click` gắn vào nút thuộc bản sao.
6. `danhSach.append(fragment)` chuyển các nút con vào `<ul>`.
7. Template gốc vẫn giữ nguyên để dùng cho lần sao chép khác.

### 12.3. Nếu CSS không tải

Nội dung thẻ bài và các liên kết vẫn là HTML có ngữ nghĩa. Danh sách có thể không còn viền, khoảng cách và bố cục đẹp, nhưng vẫn đọc được theo thứ tự DOM.

### 12.4. Nếu JavaScript không tải hoặc lỗi

Người dùng **vẫn thấy một bài học thật và liên kết điều hướng chính**. Ba bài bổ sung không xuất hiện, nhưng trang không trở thành một vùng trống hoàn toàn.

Nếu danh sách bài học là dữ liệu **bắt buộc phải có cho mọi người dùng**, ví dụ kết quả tìm kiếm chính, cần xem xét render danh sách nền tảng từ máy chủ hoặc cung cấp đường điều hướng không cần script. Template không tự giải quyết yêu cầu progressive enhancement.

### 12.5. Cần triển khai đường dẫn thật

Các URL như `/bai-hoc/ngu-nghia-trang` chỉ là **đường dẫn minh họa**. Khi triển khai ứng dụng, máy chủ phải phục vụ các URL tương ứng. Việc tạo được thẻ liên kết không bảo đảm trang đích có thật.

## 13. Ví dụ chẩn đoán DOM: cùng mã nguồn nhưng hai kết quả truy vấn

Đây là ví dụ ngắn giúp thực sự **quan sát** khác biệt:

~~~html
<div id="ben-ngoai">
  <p class="thong-bao">Tôi ở DOM trang.</p>
</div>

<template id="mau-so-sanh">
  <p class="thong-bao">Tôi ở template content.</p>
</template>
~~~

~~~js
const template = document.getElementById("mau-so-sanh");
const benNgoai = document.getElementById("ben-ngoai");

console.log(benNgoai.children.length); // 1.
console.log(template.children.length); // 0.

console.log(
  document.querySelectorAll(".thong-bao").length
); // 1: chỉ phần tử ở DOM trang.

console.log(
  template.content.querySelectorAll(".thong-bao").length
); // 1: phần tử ở trong fragment.

const clone = document.importNode(template.content, true);
benNgoai.append(clone);

console.log(
  document.querySelectorAll(".thong-bao").length
); // 2: lúc này bản sao đã vào DOM trang.
~~~

**Vì sao cuối cùng là 2?** Phần tử trong template gốc **vẫn inert**, không được tính trong truy vấn từ document. Bản sao **đã chèn** trở thành một phần tử `<p class="thong-bao">` mới ở document nên truy vấn thấy thêm một kết quả.

Nếu bạn lại `append(template.content)` trực tiếp, template gốc sẽ mất nội dung như mục 8.

## 14. `<template>` trong Web Components: điểm giống và khác với Shadow DOM

Template thường xuất hiện trong ví dụ Web Components vì một custom element có thể cần tạo **cấu trúc HTML lặp lại**. Nhưng đừng hiểu rằng template **tự động** là một Web Component hoặc tự tạo shadow root.

### 14.1. Template thường không tạo Shadow DOM

~~~html
<template id="mau-ket-qua">
  <p class="ket-qua">Đang chờ dữ liệu.</p>
</template>
~~~

Đoạn trên chỉ tạo phần tử template và fragment inert. Không có shadow root nào tự xuất hiện do template này.

Nếu custom element dùng `attachShadow()`, script của phần tử có thể lấy cấu trúc template rồi chèn bản sao vào shadow root. Ví dụ chỉ minh họa hướng xử lý:

~~~js
class TheKetQua extends HTMLElement {
  constructor() {
    super();

    const shadow = this.attachShadow({ mode: "open" });
    const template = document.getElementById("mau-ket-qua");

    if (template) {
      shadow.append(document.importNode(template.content, true));
    }
  }
}

customElements.define("the-ket-qua", TheKetQua);
~~~

**Chú ý:** ví dụ dùng custom element theo tên có dấu gạch ngang `the-ket-qua`, phù hợp quy tắc đặt tên custom elements. Template ở đây là **nguồn markup**, còn `shadow` là **cây đích có ngữ nghĩa Shadow DOM**. Hai đối tượng không phải một.

### 14.2. `<template shadowrootmode="open">` là trường hợp đặc biệt

HTML hiện đại còn hỗ trợ **Declarative Shadow DOM**:

~~~html
<div id="host-vi-du">
  <template shadowrootmode="open">
    <p>Tôi nằm trong một shadow root khai báo.</p>
  </template>
</div>
~~~

Khi **HTML parser** xử lý cú pháp declarative shadow DOM hợp lệ trong ngữ cảnh phù hợp, trình duyệt có thể tạo **ShadowRoot** trên phần tử cha và đưa nội dung vào shadow root, thay vì giữ nó như một template thông thường trong DOM. Đây là một luồng khác với template inert dùng để sao chép.

**Các điểm cần phân biệt:**

| Template thông thường | Declarative Shadow DOM |
| --- | --- |
| `<template id="mau"> ... </template>` | `<template shadowrootmode="open"> ... </template>` |
| Có phần tử `HTMLTemplateElement` và `.content` để sao chép | Parser có thể dùng template khai báo để **tạo shadow root** |
| Nội dung chưa kích hoạt cho đến khi được chèn | Nội dung trở thành một phần của **Shadow DOM** nếu parser nhận dạng hợp lệ |
| Thường phục vụ cấu trúc tái sử dụng | Phục vụ khai báo shadow tree của một host |
| Truy cập cấu trúc mẫu qua `template.content` | Với shadow root chế độ `open`, có thể truy cập qua `host.shadowRoot` sau khi được tạo |

Không nên cho rằng chỉ cần thêm `shadowrootmode` rồi tạo bằng `document.createElement("template")` và append là luôn nhận được ShadowRoot. **Cơ chế declarative shadow DOM phụ thuộc vào việc parser xử lý markup**, với những điều kiện và API riêng. Không trộn lẫn bài tập sao chép template thông thường với bài toán khởi tạo shadow root.

### 14.3. Lý do `importNode()` đáng chú ý với custom elements

Như mục 7, `template.content.ownerDocument` thường là tài liệu inert riêng. Việc sao chép nội dung chứa custom elements trong document đích ảnh hưởng tới **ngữ cảnh registry và việc khởi tạo phần tử tùy biến**. `document.importNode(template.content, true)` là cách rõ ràng để yêu cầu sao chép bản mẫu trong context của document đang sử dụng.

Nhưng `importNode()` **không tự làm một custom element trở nên hợp lệ nếu chưa được định nghĩa** bằng `customElements.define()` trong ngữ cảnh thích hợp. Cần hiểu rõ vòng đời định nghĩa, kết nối, ngắt kết nối và các callback nếu xây Web Components thực tế.

## 15. Lỗi thường gặp và cách sửa

### Lỗi A — Tìm phần tử mẫu bằng `template.querySelector()`

~~~js
const template = document.getElementById("mau-bai");
const ten = template.querySelector(".ten-bai"); // null.
~~~

Sửa:

~~~js
const ten = template.content.querySelector(".ten-bai");
~~~

Vì `.ten-bai` thuộc `DocumentFragment`, không phải DOM con thông thường của template.

### Lỗi B — Mong nội dung template tự xuất hiện

~~~html
<template id="mau-loi">
  <p>Tôi sẽ không tự hiện ra.</p>
</template>
~~~

Nếu cần nội dung xuất hiện ngay, hãy đặt nó **trực tiếp trong HTML thường**. Nếu cần tạo theo dữ liệu, clone/import `template.content` rồi append vào phần tử đích.

### Lỗi C — Dùng `template.cloneNode(true)` thay cho clone nội dung

~~~js
const banSao = template.cloneNode(true);
document.body.append(banSao); // Vẫn là một template mới.
~~~

Sửa:

~~~js
const noiDung = document.importNode(template.content, true);
document.body.append(noiDung);
~~~

### Lỗi D — Di chuyển template gốc rồi muốn dùng lại

~~~js
container.append(template.content);
container.append(template.content); // Lần hai không có gì để chuyển.
~~~

Sửa bằng cách **tạo bản sao mới ở mỗi lần**:

~~~js
container.append(document.importNode(template.content, true));
container.append(document.importNode(template.content, true));
~~~

### Lỗi E — Gắn sự kiện lên fragment

~~~js
const fragment = document.importNode(template.content, true);
fragment.addEventListener("click", onClick);
container.append(fragment);
~~~

Listener trên fragment không trở thành listener của container hay của nút đã chèn. Gắn vào nút con hoặc dùng event delegation trên container.

### Lỗi F — Dùng `innerHTML` với tiêu đề từ người dùng

~~~js
// Không an toàn khi tenBai là dữ liệu không tin cậy.
fragment.querySelector(".ten-bai").innerHTML = tenBai;
~~~

Sửa:

~~~js
fragment.querySelector(".ten-bai").textContent = tenBai;
~~~

### Lỗi G — Clone nhiều `id` giống nhau

~~~html
<template id="mau-trung">
  <h2 id="tieu-de">Tên mẫu</h2>
</template>
~~~

Nếu chèn nhiều bản sao, HTML có thể có nhiều `id="tieu-de"`. Sửa bằng cách không dùng `id` không cần thiết hoặc gán ID duy nhất cho từng bản sao và cập nhật các tham chiếu `for`/`aria-labelledby`.

### Lỗi H — Tưởng `display:none` cũng “inert như template”

~~~html
<div style="display:none">
  <p>Tôi vẫn thuộc DOM thường.</p>
</div>
~~~

Ẩn qua CSS **không** chuyển nội dung sang template content hoặc vô hiệu hóa quy tắc thực thi script/tải tài nguyên.

### Lỗi I — Dựa vào `firstChild` và bỏ qua text node khoảng trắng

~~~js
const node = template.content.firstChild;
node.classList.add("da-them"); // Có thể lỗi nếu node là Text.
~~~

Sửa bằng selector hoặc `firstElementChild` phù hợp với cấu trúc đã xác định.

### Lỗi J — Gửi trực tiếp template tới một DOM API đang cần phần tử

~~~js
// Một số API cần Element thật, không phải fragment.
const phanTu = template.content;
console.log(phanTu.tagName); // undefined.
~~~

Sửa bằng cách chọn phần tử bên trong fragment hoặc chèn fragment vào đúng container.

### Lỗi K — Chỉ đặt nội dung quan trọng trong template

~~~html
<main></main>
<template><h1>Nội dung quan trọng</h1></template>
~~~

Nếu JavaScript không chạy, trang không cung cấp nội dung đó. Đối với thông tin cốt lõi, render trong HTML nền tảng hoặc từ máy chủ, rồi chỉ dùng template cho phần tăng cường.

### Lỗi L — Nhầm template thường với Declarative Shadow DOM

~~~html
<template id="mau">...</template>
~~~

Đây **không phải** shadow root. Muốn tạo shadow tree cần cơ chế khác như `attachShadow()` hoặc cú pháp declarative được parser hỗ trợ và xử lý đúng ngữ cảnh.

## 16. Ma trận kiểm thử DOM và chức năng

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| TMP-01 | `document.getElementById("mau-bai")` | Tìm được phần tử `HTMLTemplateElement`. |
| TMP-02 | `template.children.length` trước thao tác thủ công bất thường | `0` đối với template được parse bình thường. |
| TMP-03 | `template.content instanceof DocumentFragment` | `true`. |
| TMP-04 | `template.querySelector(".ten-bai")` | `null` nếu phần tử chỉ nằm trong template content. |
| TMP-05 | `template.content.querySelector(".ten-bai")` | Tìm được phần tử bên trong fragment. |
| TMP-06 | `document.querySelector(".ten-bai")` trước khi chèn bản sao | Không tìm thấy phần tử chỉ tồn tại trong template content. |
| TMP-07 | `document.importNode(template.content, true)` | Tạo bản sao sâu; template gốc còn nguyên. |
| TMP-08 | `template.content.cloneNode(false)` | Tạo fragment không có nội dung con. |
| TMP-09 | Chèn bản sao fragment vào container | Các nút con xuất hiện trong container; bản sao fragment rỗng. |
| TMP-10 | Chèn trực tiếp `template.content` | Các nút con gốc bị chuyển đi; template không còn nội dung như ban đầu. |
| TMP-11 | `template.cloneNode(true)` rồi append phần tử template mới | Nội dung vẫn chưa hiển thị như thẻ bài thông thường. |
| TMP-12 | Gắn click listener trên chính fragment rồi append | Không nhận click bubble như listener trên ancestor đã kết nối. |
| TMP-13 | Gắn listener lên button trong fragment rồi append | Button sau khi chèn tương tác được. |
| TMP-14 | Sao chép nhiều lần các nút có `id` cố định | Có nguy cơ trùng ID; cần kiểm tra và sửa. |
| TMP-15 | Điền chuỗi chứa ký tự `<` bằng `textContent` | Nội dung được coi là văn bản, không tạo phần tử HTML mới. |
| TMP-16 | CSS bị chặn | Nội dung đã chèn vẫn ở DOM và đọc được theo ngữ nghĩa cơ bản. |
| TMP-17 | JavaScript bị chặn | Nội dung HTML nền tảng vẫn đọc được; template không tự xuất hiện. |
| TMP-18 | Bản sao có liên kết với URL hợp lệ | Liên kết hoạt động khi đích được máy chủ phục vụ. |
| TMP-19 | Dùng `<template shadowrootmode="open">` đúng ngữ cảnh parser | Có thể tạo shadow root khai báo, không còn là template dùng để clone thông thường. |
| TMP-20 | Template có custom element trong bản sao | Cần kiểm tra registry/lifecycle trong document đích; `importNode()` là lựa chọn phù hợp. |

### 16.1. Cách tự quan sát bằng DevTools

1. Mở trang ví dụ trong trình duyệt hỗ trợ HTML template.
2. Tại **Elements**, tìm `<template id="mau-bai">` và kiểm tra giao diện DOM.
3. Tại **Console**, chạy `template.childNodes.length` và `template.content.childNodes.length`; lưu ý text node khoảng trắng.
4. Thử `template.querySelector(".ten-bai")` và `template.content.querySelector(".ten-bai")`, so sánh.
5. Tạo một bản sao bằng `document.importNode(template.content, true)`.
6. Trước khi append, ghi lại `fragment.querySelector(".ten-bai")`.
7. Append vào danh sách; xác minh node xuất hiện trong `document.querySelector()`.
8. Kiểm tra fragment bản sao sau append có rỗng không.
9. Kiểm tra template gốc còn đủ nội dung để tạo lần nữa.
10. Tắt JavaScript và tải lại: đối chiếu nội dung nền tảng với phần bổ sung.
11. Tắt CSS: kiểm tra thứ tự heading, link và nút.
12. Thử bàn phím Tab: chỉ các nút/link thật đã chèn mới xuất hiện trong luồng tương tác bình thường.

**Tránh sửa DOM của ứng dụng sản xuất trong Console với dữ liệu thật.** Sử dụng một trang thử độc lập hoặc môi trường phát triển.

## 17. Bài tập thực hành

### Bài A — Xác định vị trí thật trong DOM

Cho:

~~~html
<div id="container">
  <p class="thong-bao">Nội dung thật</p>
</div>

<template id="mau-a">
  <p class="thong-bao">Nội dung mẫu</p>
</template>
~~~

Hãy dự đoán:

1. `document.querySelectorAll(".thong-bao").length`.
2. `template.children.length`.
3. `template.content.querySelectorAll(".thong-bao").length`.
4. `template.content instanceof DocumentFragment`.
5. Sau khi chèn **một bản sao** của `template.content` vào `#container`, `document.querySelectorAll(".thong-bao").length` là bao nhiêu?

### Bài B — Clone hay move?

Cho:

~~~html
<ul id="list"></ul>
<template id="mau-b">
  <li>Một mục</li>
</template>
~~~

Bạn muốn tạo **ba mục**:

1. Giải thích vì sao gọi `list.append(template.content)` ba lần không tạo đủ ba mục.
2. Viết lại bằng `document.importNode(template.content, true)` trong vòng lặp.
3. Sau mỗi lần append, fragment **bản sao** còn các nút con không?
4. Template **gốc** còn các nút con không?

### Bài C — Sửa truy vấn sai

Mã:

~~~js
const template = document.getElementById("mau-bai");
const card = template.querySelector(".the-bai");
card.querySelector(".ten-bai").textContent = "HTML cơ bản";
document.querySelector("main").append(card);
~~~

Hãy tìm **ít nhất ba vấn đề** và viết lại để:

- Lấy nội dung từ `.content`.
- Sao chép thay vì rút mẫu gốc.
- Điền tiêu đề trên bản sao.
- Chèn các nút vào DOM thường.

### Bài D — So sánh với `hidden`

Cho:

~~~html
<div id="an" hidden>
  <p class="noi-dung">Nội dung A</p>
</div>

<template id="mau-d">
  <p class="noi-dung">Nội dung B</p>
</template>
~~~

Giải thích khác biệt về:

1. `document.querySelectorAll(".noi-dung").length`.
2. Vị trí các nút con trong DOM.
3. Khả năng nội dung tự hiển thị khi bỏ `hidden` hoặc khi clone template.
4. Vai trò của CSS đối với mỗi cách.

### Bài E — Gắn sự kiện đúng nơi

Template:

~~~html
<template id="mau-e">
  <button type="button" class="btn">Quan tâm</button>
</template>
<div id="dich-e"></div>
~~~

Hãy viết JavaScript:

1. Sao chép template content.
2. Tìm nút trong bản sao.
3. Gắn listener đổi nội dung nút thành “Đã quan tâm”.
4. Chèn vào `#dich-e`.
5. Giải thích vì sao không nên gắn listener lên fragment nếu muốn bắt sự kiện click sau khi chèn.

### Bài F — Tránh `id` trùng

Cho:

~~~html
<template id="mau-f">
  <label for="ghi-chu">Ghi chú</label>
  <input id="ghi-chu" name="ghiChu" type="text">
</template>
~~~

Bạn muốn tạo ba bản sao:

1. Vấn đề gì xảy ra nếu cả ba giữ `id="ghi-chu"`?
2. Hãy tạo ID `ghi-chu-1`, `ghi-chu-2`, `ghi-chu-3`.
3. Cập nhật `label.htmlFor` để liên kết đúng từng trường.

### Bài G — An toàn dữ liệu văn bản

Một API có thể trả tiêu đề chứa ký tự `<`, `>` hoặc dấu nháy. Bạn đang điền vào:

~~~html
<template id="mau-g">
  <h2 class="tieu-de"></h2>
</template>
~~~

Hãy giải thích:

1. Vì sao `textContent` phù hợp.
2. Rủi ro nếu gán `innerHTML` từ dữ liệu không tin cậy.
3. Vì sao `textContent` không tự xác minh URL khi ứng dụng còn gán `href`.
4. Vì sao việc dữ liệu nằm trong template inert không làm dữ liệu độc hại trở nên an toàn khi chèn.

### Bài H — Progressive enhancement

Trang hiện tại:

~~~html
<main id="app"></main>
<template id="mau-h">
  <h1>Danh sách bài học HTML</h1>
  <p>Nội dung thiết yếu chỉ nằm trong template.</p>
</template>
<script src="/assets/app.js"></script>
~~~

Giả sử script lỗi:

1. Người dùng nhìn thấy gì?
2. Hãy đề xuất một cấu trúc HTML mới cung cấp **tiêu đề, giới thiệu và ít nhất một liên kết thật** từ đầu.
3. Template nên chứa loại nội dung nào để không làm trang phụ thuộc toàn bộ vào script?

### Bài I — Phân biệt template và Shadow DOM

Hãy trả lời:

1. `template.content` có tự là một `ShadowRoot` không?
2. `<template id="mau">` có tự tạo shadow root không?
3. `<template shadowrootmode="open">` khác ở điểm nào khi HTML parser xử lý đúng ngữ cảnh?
4. Vì sao `document.importNode(template.content, true)` đáng cân nhắc khi template chứa custom elements?

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự thực hành</summary>

**Bài A:** (1) `1`, vì document chỉ nhìn thấy thông báo trong `#container`. (2) `0`. (3) `1`. (4) `true`. (5) `2`, vì bản sao đã trở thành một phần tử thật trong DOM, còn nội dung template gốc vẫn ở fragment inert.

**Bài B:** Append trực tiếp làm **di chuyển** nội dung gốc; lần đầu fragment rỗng nên các lần sau không còn `<li>`. Cách đúng:

~~~js
const template = document.getElementById("mau-b");
const list = document.getElementById("list");

for (let i = 0; i < 3; i++) {
  const fragment = document.importNode(template.content, true);
  list.append(fragment);
}
~~~

Fragment bản sao rỗng sau khi append. Template gốc vẫn giữ mẫu để tiếp tục sao chép.

**Bài C — Một đáp án:**

~~~js
const template = document.getElementById("mau-bai");
const fragment = document.importNode(template.content, true);
const card = fragment.querySelector(".the-bai");

card.querySelector(".ten-bai").textContent = "HTML cơ bản";
document.querySelector("main").append(fragment);
~~~

Mã cũ dùng `template.querySelector()` sẽ trả `null` nếu thẻ chỉ nằm trong content; tiếp theo có thể gây lỗi khi gọi `querySelector()` trên `null`. Nó cũng chưa clone nên không đáp ứng yêu cầu tái sử dụng.

**Bài D:** Document tìm thấy **một** `.noi-dung` từ `div hidden`; nội dung trong template không được tính. `div` có hậu duệ DOM thường, còn template giữ nội dung trong `content`. Bỏ `hidden` có thể làm `div` hiện; template cần clone/import content rồi chèn các nút. CSS ẩn hiển thị, không tạo fragment inert.

**Bài E — Một đáp án:**

~~~js
const template = document.getElementById("mau-e");
const fragment = document.importNode(template.content, true);
const button = fragment.querySelector(".btn");

button.addEventListener("click", () => {
  button.textContent = "Đã quan tâm";
});

document.getElementById("dich-e").append(fragment);
~~~

Listener phải gắn trên nút được chèn, hoặc container thực để dùng delegation. Fragment không đi theo các nút con vào DOM đích.

**Bài F — Một đáp án:**

~~~js
const template = document.getElementById("mau-f");
const container = document.querySelector("main");

for (let i = 1; i <= 3; i++) {
  const fragment = document.importNode(template.content, true);
  const label = fragment.querySelector("label");
  const input = fragment.querySelector("input");
  const id = "ghi-chu-" + i;

  label.htmlFor = id;
  input.id = id;
  container.append(fragment);
}
~~~

Mỗi `id` là duy nhất trong nhóm mới; `label` tham chiếu đúng `input`. Với ứng dụng thực, cũng cần tránh trùng với ID đã tồn tại ở nơi khác trong trang.

**Bài G:** Dùng `textContent` để hiển thị chuỗi như văn bản, không phân tích markup; `innerHTML` có thể tạo DOM ngoài ý muốn hoặc DOM XSS khi dữ liệu không tin cậy. Gán `href` cần kiểm tra URL riêng. Template inert chỉ trì hoãn hoạt động, **không** tự khử rủi ro của markup khi chèn vào cây đang hoạt động.

**Bài H:** Khi script lỗi, `<main>` rỗng và nội dung template không hiển thị. Hướng sửa:

~~~html
<main>
  <h1>Danh sách bài học HTML</h1>
  <p>Bắt đầu với những kiến thức HTML nền tảng.</p>
  <ul id="danh-sach">
    <li>
      <a href="/bai-hoc/gioi-thieu-html">Đọc bài giới thiệu HTML</a>
    </li>
  </ul>
</main>

<template id="mau-h">
  <li><a class="lien-ket"></a></li>
</template>
~~~

Template cung cấp cấu trúc **bổ sung**; dữ liệu cốt lõi hoặc một lối điều hướng cần thiết đã có trong HTML nền tảng.

**Bài I:** (1) Không: `template.content` là `DocumentFragment`, không tự là shadow root. (2) Không. (3) Khi parser xử lý cú pháp Declarative Shadow DOM hợp lệ, nó có thể tạo `ShadowRoot` gắn với host thay vì giữ template thường. (4) `importNode()` tạo bản sao trong document đích, phù hợp với ngữ cảnh `CustomElementRegistry` của custom elements.

</details>

## 18. Câu hỏi tự kiểm tra

1. Phần tử `<template>` có xuất hiện trong DOM trang không?
2. Những `<p>` được viết bên trong template nằm ở `template.childNodes` hay `template.content`?
3. `template.content` thuộc loại node DOM nào?
4. Vì sao `document.querySelector()` không tự thấy phần tử chỉ còn trong template content?
5. Nội dung template inert khác với nội dung có `hidden` ra sao?
6. `template.innerHTML` có nội dung có chứng minh `template.firstChild` khác `null` không?
7. `cloneNode(true)` khác `cloneNode(false)` như thế nào?
8. `template.cloneNode(true)` khác `template.content.cloneNode(true)` ở điều gì?
9. Vì sao `document.importNode(template.content, true)` hữu ích với custom elements?
10. Khi `container.append(fragment)`, fragment có còn giữ các nút con không?
11. Điều gì xảy ra nếu append trực tiếp `template.content` rồi cố dùng template lần nữa?
12. Vì sao gắn listener lên chính fragment không thích hợp khi muốn bắt click sau khi chèn?
13. Một listener gắn bằng `addEventListener()` có tự được clone bởi `cloneNode()` không?
14. Vì sao `firstChild` có thể là text node khoảng trắng?
15. Vì sao nên dùng `textContent` cho tiêu đề đến từ API?
16. Tại sao `textContent` không đủ để kiểm tra một URL `href` đến từ bên ngoài?
17. Clone nhiều lần các thẻ có cùng `id` gây lỗi gì?
18. Làm sao bảo đảm trang vẫn có nội dung quan trọng khi JavaScript không tải?
19. Một template thường có tự tạo Shadow DOM không?
20. Declarative Shadow DOM khác với template sao chép DOM thông thường ở điểm gì?

## 19. Ghi nhớ và checklist

**Quy tắc cốt lõi:**

> **`<template>` là phần tử trong DOM; các nút mẫu nằm trong `template.content` — một `DocumentFragment` riêng. Muốn có nội dung hiển thị, cần sao chép/nhập rồi chèn các nút mẫu vào cây DOM hoạt động.**

Trước khi hoàn thành một tính năng dùng template, hãy kiểm tra:

- Có dùng `template.content` thay vì `template.querySelector()` để tìm phần tử mẫu không?
- Có nhớ `template.childNodes` không chứa nội dung mẫu được parser phân tích bình thường không?
- Có phân biệt nội dung inert với `div hidden` và `display: none` không?
- Có dùng `cloneNode(true)` hoặc `importNode(..., true)` khi muốn tạo nhiều bản sao không?
- Có hiểu `append(fragment)` **chuyển các nút con** và làm fragment rỗng không?
- Có tránh append trực tiếp `template.content` nếu còn cần tái sử dụng template gốc không?
- Có gắn listener lên phần tử thật hoặc container, không phụ thuộc fragment như ancestor sau khi chèn không?
- Có tránh `innerHTML` với văn bản không tin cậy và xác minh URL riêng không?
- Có tránh `id` bị sao chép giống hệt giữa nhiều thẻ không?
- Các tiêu đề, liên kết và nút được chèn có ngữ nghĩa và tên truy cập rõ ràng không?
- Nếu cần custom elements, có cân nhắc import trong ngữ cảnh document đích và lifecycle không?
- Có phân biệt template thường với Declarative Shadow DOM không?
- Khi CSS không tải, cấu trúc và thứ tự đọc có còn rõ ràng không?
- Khi JavaScript chưa tải hoặc lỗi, nội dung và đường điều hướng thiết yếu có trong HTML nền tảng không?
- Có kiểm tra dữ liệu, quyền truy cập và tính an toàn ở phía hệ thống thay vì cho rằng template tự bảo vệ khỏi mã độc không?

**Kết luận:** hiểu đúng sự khác biệt giữa `HTMLTemplateElement` và `DocumentFragment` giúp bạn tái sử dụng HTML **mà không nhầm cây DOM mẫu với DOM đang hoạt động**. Template là công cụ cấu trúc có ngữ nghĩa, không phải chỉ là “ẩn CSS”, không tự sinh Web Component và không tự tạo chức năng. Một website bền vững nên có nội dung nền tảng ngay trong HTML, rồi dùng template để tăng cường những phần cần được tạo động.

### Tài liệu tham khảo

- [HTML Living Standard — The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element)
- [MDN — `<template>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template)
- [MDN — HTMLTemplateElement.content](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTemplateElement/content)
- [MDN — DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment)
- [MDN — Document.importNode()](https://developer.mozilla.org/en-US/docs/Web/API/Document/importNode)
- [MDN — Node.cloneNode()](https://developer.mozilla.org/en-US/docs/Web/API/Node/cloneNode)
- [MDN — Node.appendChild()](https://developer.mozilla.org/en-US/docs/Web/API/Node/appendChild)
- [MDN — Using templates and slots](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_templates_and_slots)
- [MDN — Declarative Shadow DOM](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template#declarative_shadow_dom)
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML)
- [W3C WAI — Images, headings and structure](https://www.w3.org/WAI/tutorials/page-structure/)
