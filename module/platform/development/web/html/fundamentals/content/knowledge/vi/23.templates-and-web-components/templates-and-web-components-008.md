# Nội dung dự phòng khi thành phần tùy biến chưa được đăng ký

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Giải thích điều gì xảy ra khi trình duyệt gặp một tên thẻ thành phần tùy biến (custom element) **chưa có định nghĩa** trong `customElements`.
2. Phân biệt **HTML light DOM đã có sẵn**, nội dung bên trong `<template>` chưa được kích hoạt, và nội dung dự phòng của `<slot>` trong Shadow DOM.
3. Thiết kế một thành phần vẫn hiển thị **tiêu đề, nội dung quan trọng, liên kết và biểu mẫu HTML gốc** khi JavaScript chưa tải, bị chặn hoặc lỗi.
4. Viết ví dụ đăng ký thành phần bằng `customElements.define()`, tăng cường bằng Shadow DOM và `<slot>` mà **không xóa hoặc nhân đôi nội dung dự phòng**.
5. Hiểu giới hạn của `:defined`, `customElements.get()`, `customElements.whenDefined()` và `<noscript>` khi phát hiện trạng thái thành phần.
6. Phân tích các tình huống tải chậm, định nghĩa thành công nhưng khởi tạo lỗi, CSS không tải và dữ liệu động chưa đến.
7. Kiểm tra bằng DevTools, bàn phím, cây trợ năng và ma trận điều kiện lỗi để đánh giá tính **progressive enhancement** của Web Components.

Đây là bài trong chương **Template và cấu trúc tái sử dụng** thuộc module **WEB_HTML**. Mục tiêu chung của module là viết tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và hiểu trình duyệt phân tích HTML, tạo DOM, tải tài nguyên. Ở Web Components, nội dung dự phòng rất quan trọng: trang không nên trở thành khoảng trống chỉ vì mã đăng ký thành phần chưa tải xong.

## 1. Tình huống: một thẻ tùy biến chưa có JavaScript

Giả sử trang khóa học chứa:

~~~html
<course-summary>
  <h2>HTML cơ bản</h2>
  <p>Học cấu trúc tài liệu, liên kết và biểu mẫu.</p>
  <a href="/courses/html">Xem nội dung khóa học</a>
</course-summary>
~~~

Tên `course-summary` có dấu gạch nối, phù hợp kiểu tên thường dùng cho **autonomous custom element**. Trình duyệt có thể phân tích tên thẻ và dựng cây DOM từ HTML này **trước cả khi** có một lớp JavaScript được đăng ký cho thành phần.

Nếu chưa chạy:

~~~js
customElements.define("course-summary", CourseSummary);
~~~

thì:

- Phần tử `<course-summary>` **đã có trong DOM**; nó không biến mất chỉ vì chưa được đăng ký.
- Các phần tử con `<h2>`, `<p>` và `<a>` vẫn là phần tử HTML thật trong **light DOM**.
- Văn bản của chúng thường **vẫn có thể đọc được**, còn liên kết vẫn mang ngữ nghĩa điều hướng.
- Tên thẻ tùy biến tự nó **chưa có logic thành phần**, Shadow DOM hoặc hành vi riêng do tác giả định nghĩa.
- Phần tử chủ có thể thiếu kiểu trình bày mong muốn và thường không mang ngữ nghĩa chuyên biệt chỉ nhờ tên thẻ.

**Kết luận đầu tiên:** Không đăng ký custom element **không đồng nghĩa** trình duyệt không thể hiển thị các con HTML bình thường của nó. Tuy nhiên, điều này chỉ hữu ích nếu **tác giả đã đặt nội dung thật vào light DOM**.

### Ví dụ không có nội dung dự phòng

~~~html
<!-- Nếu JavaScript chưa chạy, không có bài học nào để đọc -->
<course-summary course-id="html-basic"></course-summary>
~~~

Nếu lớp JavaScript chịu trách nhiệm gọi API rồi tạo toàn bộ tiêu đề, mô tả và liên kết, vùng này có thể trống khi:

1. File script chưa tải xong.
2. Script bị chặn hoặc trả lỗi HTTP.
3. Trình duyệt tắt JavaScript.
4. Lỗi cú pháp/runtime khiến `customElements.define()` không chạy.
5. API dữ liệu chưa phản hồi hoặc phản hồi lỗi.

Đặt nội dung cốt lõi trong HTML ban đầu giúp tránh phụ thuộc toàn bộ vào một nguồn có thể thất bại.

## 2. Custom element được dựng và nâng cấp như thế nào?

Hãy tách ba giai đoạn:

~~~text
HTML do máy chủ gửi / tệp HTML ban đầu
                 |
                 v
Trình duyệt phân tích markup và tạo DOM
                 |
                 +--> <course-summary> và các con đã tồn tại
                 |    Nội dung light DOM có thể hiển thị ngay
                 |
                 v
JavaScript tải và thực thi customElements.define(...)
                 |
                 v
Các phần tử phù hợp có thể được "upgrade"
                 |
                 +--> constructor / lifecycle callbacks phù hợp
                 +--> có thể gắn Shadow DOM và thêm chức năng
                 +--> light DOM tiếp tục tồn tại nếu mã không xóa nó
~~~

**Upgrade** là quá trình trình duyệt liên kết phần tử đang tồn tại với định nghĩa custom element và áp dụng phản ứng lifecycle theo mô hình nền tảng.

Từ đó rút ra hai nguyên tắc:

1. Trang phải có nội dung quan trọng **trước upgrade**, nếu muốn người dùng đọc được khi script bị trễ hoặc lỗi.
2. Mã **sau upgrade** không được tùy tiện xóa nội dung ấy hoặc khiến nó bị che mà không có phương án thay thế.

### Chú ý thời điểm chạy mã

Một thành phần có thể được định nghĩa **trước hoặc sau** khi trình duyệt gặp thẻ tương ứng. Nếu script định nghĩa chạy rất sớm, lifecycle callback có thể được gọi khi các phần tử con chưa phân tích xong. Đừng mặc định `connectedCallback()` luôn nhìn thấy tất cả con HTML ở mọi thời điểm.

Các cách viết bền vững hơn gồm:

- Dùng `<slot>` để trình duyệt tự phân phối light DOM, thay vì tự thu gom và chuyển node trong callback.
- Tải mã tăng cường sau khi HTML quan trọng đã được phân tích, ví dụ script `type="module"` theo cách thích hợp.
- Nếu bắt buộc đọc cấu trúc con khi khởi tạo, chọn thời điểm và cơ chế cập nhật thật rõ, tránh suy đoán từ kết nối vào DOM.

Không cần ghi thêm một bản nội dung khác chỉ để phục vụ thành phần đã nâng cấp nếu có thể **giữ và tái sử dụng chính các node light DOM**.

## 3. Tầng dự phòng nào có tác dụng trong tình huống nào?

Trong Web Components, từ “fallback” có thể chỉ nhiều cơ chế khác nhau:

| Cơ chế | Nội dung ở đâu? | Khi nào có tác dụng? | Có tự cứu trường hợp JS không tải? |
| --- | --- | --- | --- |
| **Light DOM có sẵn** | Các phần tử HTML con trực tiếp của custom element | Ngay khi HTML được phân tích | **Có**, nếu nội dung được viết sẵn và hiển thị. |
| Nội dung `<template>` | `template.content`, chưa được đưa vào vùng hiển thị | Khi code hoặc cơ chế được hỗ trợ dùng template để dựng nội dung | **Không**, nếu chỉ chờ JavaScript clone template. |
| **Slot fallback** | Bên trong `<slot>` ở Shadow DOM | Khi slot có mặt nhưng không có node phù hợp được phân phối vào slot đó | Không giải quyết riêng việc host chưa được đăng ký nếu Shadow DOM chưa tồn tại. |
| `<noscript>` | HTML trong phần tử noscript | Khi môi trường coi scripting bị vô hiệu hóa | Không bao phủ script tải lỗi nhưng JavaScript vẫn được bật. |
| Server-rendered HTML | HTML được trả trong tài liệu ban đầu | Ngay khi tài liệu đến | **Có**, nếu server đưa nội dung thật vào markup. |
| Thông báo loading do CSS/JS | CSS/DOM do ứng dụng dựng | Tùy code và tài nguyên | Không đủ nếu thành phần lỗi mà loading không bao giờ kết thúc. |

Vì thế, với yêu cầu **“thành phần tùy biến chưa được đăng ký”**, điểm xuất phát chắc chắn nhất là **HTML light DOM có nội dung có ích**.

### Điều không nên làm

~~~html
<!-- Không đủ làm fallback cho người dùng khi JS không chạy -->
<course-summary></course-summary>

<template id="summary-template">
  <h2>HTML cơ bản</h2>
  <p>Học cấu trúc trang và biểu mẫu.</p>
</template>
~~~

`<template>` **không tự hiển thị như nội dung thường**. Nếu thiếu mã để lấy `template.content` và chèn nó vào DOM hiển thị, người dùng có thể chỉ thấy một vùng trống.

## 4. Mẫu cơ bản: viết nội dung cốt lõi trong light DOM

Một trang giới thiệu bài học nên dùng chính các phần tử HTML phù hợp:

~~~html
<course-summary>
  <h2>HTML cơ bản</h2>
  <p>
    Tìm hiểu cách trình duyệt phân tích tài liệu, tạo DOM
    và hiển thị nội dung có ngữ nghĩa.
  </p>
  <ul>
    <li>Tiêu đề, đoạn văn và liên kết.</li>
    <li>Bảng dữ liệu và biểu mẫu.</li>
    <li>Hình ảnh, âm thanh và video.</li>
  </ul>
  <a href="/courses/html">Mở khóa học HTML cơ bản</a>
</course-summary>
~~~

Nếu JavaScript không chạy, người học vẫn có:

1. **Tiêu đề** thể hiện đúng cấu trúc nội dung bằng `<h2>`.
2. **Đoạn mô tả** bằng `<p>`.
3. **Danh sách chủ đề** bằng `<ul>`/`<li>`.
4. **Liên kết có `href`** đến trang đích có thể mở bằng trình duyệt.

Phần tử `course-summary` chỉ là **lớp bao**; ý nghĩa của nội dung được chuyển tải bằng các phần tử HTML có sẵn ở bên trong.

> Các URL như `/courses/html` là đường dẫn minh họa. Muốn liên kết hoạt động thật, hệ thống phải có trang hoặc route tương ứng.

### Tốt hơn một thông báo chờ vô hạn

Không nên chỉ ghi:

~~~html
<course-summary>
  <p>Đang tải khóa học...</p>
</course-summary>
~~~

nếu nội dung quan trọng thực ra đã được server biết trước. Khi script bị chặn, người dùng sẽ chỉ còn “Đang tải…” mãi mãi.

Có thể dùng:

~~~html
<course-summary>
  <h2>HTML cơ bản</h2>
  <p>Khóa học gồm các bài về cấu trúc và biểu mẫu HTML.</p>
  <a href="/courses/html">Xem toàn bộ bài học</a>
</course-summary>
~~~

và chỉ bổ sung trạng thái **đang tải phần nâng cao** nếu thật sự có tác vụ bổ sung cần chạy.

## 5. Vì sao các phần tử HTML gốc là fallback tốt?

Một thẻ tự đặt tên như `<course-summary>` không tự có vai trò nút, liên kết hay form chỉ vì tên gọi. Trước khi được đăng ký, trình duyệt **không có logic riêng** do lớp JavaScript của bạn cung cấp.

So sánh:

~~~html
<!-- Rủi ro: chỉ người dùng có JavaScript mới xem được phần chi tiết -->
<course-summary onclick="openCourse()">
  HTML cơ bản
</course-summary>
~~~

với:

~~~html
<course-summary>
  <h2>HTML cơ bản</h2>
  <a href="/courses/html">Xem chi tiết khóa học</a>
</course-summary>
~~~

Trong cách thứ hai, phần tử `<a href>` đã có ngữ nghĩa điều hướng, hỗ trợ keyboard theo cơ chế trình duyệt và cho phép mở trang đích, sao chép URL hoặc mở tab mới.

### Khi người dùng cần thực hiện một thao tác

Chọn phần tử HTML theo mục đích:

| Mục đích | Fallback HTML phù hợp | Không nên chỉ dùng |
| --- | --- | --- |
| Đi đến trang khóa học | `<a href="/courses/html">` | Click handler trên custom element trống. |
| Nộp dữ liệu | `<form action="…" method="…">`, nhãn và nút submit | JavaScript tự thu thập dữ liệu mà không có endpoint dự phòng. |
| Xem thêm nội dung trong trang | `<details>` và `<summary>` | Nút custom chỉ hoạt động sau khi nâng cấp. |
| Hiển thị một thông báo thường | `<p>` hoặc ngữ nghĩa phù hợp | Popover không có nội dung thay thế khi không mở được. |
| Hiển thị dữ liệu theo hàng/cột | `<table>` với header và caption phù hợp | Một danh sách `<div>` chỉ được sắp xếp bằng script. |
| Hiển thị hình có ý nghĩa | `<img src="…" alt="…">` | Ảnh nền CSS không có mô tả nội dung. |

**Progressive enhancement** nghĩa là bắt đầu từ chức năng cơ bản sẵn có rồi **tăng cường** thêm bằng JavaScript/CSS, thay vì tạo ra trải nghiệm trống khi lớp nâng cao không hoạt động.

## 6. Nâng cấp giao diện bằng Shadow DOM mà vẫn giữ nội dung

Một phương án bền vững là để các node nội dung ở light DOM và sử dụng `<slot>` trong Shadow DOM để **hiển thị lại chính những node đó**.

### 6.1. HTML ban đầu

~~~html
<course-summary>
  <h2 slot="title">HTML cơ bản</h2>
  <p>Học cấu trúc trang, siêu dữ liệu và biểu mẫu.</p>
  <a href="/courses/html">Bắt đầu học</a>
</course-summary>
~~~

Trước khi custom element được định nghĩa, các phần tử con vẫn nằm trong light DOM và có thể hiển thị. Thuộc tính `slot="title"` trên `<h2>` **không tự ẩn tiêu đề** trong trạng thái chưa có Shadow DOM.

### 6.2. Template chứa giao diện tăng cường

~~~html
<template id="course-summary-ui">
  <style>
    :host {
      display: block;
    }
    .frame {
      padding: 1rem;
      border: 1px solid #777;
      border-radius: 0.5rem;
    }
  </style>

  <div class="frame">
    <header>
      <slot name="title"></slot>
    </header>
    <div class="body">
      <slot></slot>
    </div>
  </div>
</template>
~~~

Khi chỉ có HTML trên, `<template>` vẫn **trơ/inert** và không tự tạo giao diện card. Nhưng **light DOM thật của `<course-summary>` vẫn là nội dung dự phòng**.

### 6.3. JavaScript đăng ký thành phần

~~~js
class CourseSummary extends HTMLElement {
  connectedCallback() {
    if (this.shadowRoot) {
      return; // Không dựng lặp khi element kết nối lại.
    }

    const template = document.getElementById("course-summary-ui");
    if (!(template instanceof HTMLTemplateElement)) {
      return; // Nội dung light DOM vẫn giữ nguyên.
    }

    const shadow = this.attachShadow({ mode: "open" });
    shadow.append(template.content.cloneNode(true));
  }
}

if (!customElements.get("course-summary")) {
  customElements.define("course-summary", CourseSummary);
}
~~~

Khi mã chạy thành công:

- Trình duyệt nâng cấp những phần tử `course-summary` phù hợp.
- `connectedCallback()` có thể gắn Shadow DOM và clone **giao diện** từ template.
- `<slot name="title">` hiển thị phần tử `<h2 slot="title">`.
- `<slot>` không tên hiển thị những con light DOM còn lại như `<p>` và `<a>`.
- Nội dung gốc **không bị xóa**, nên còn có thể đọc và dùng nếu script không chạy.

Sơ đồ:

~~~text
Light DOM vốn đã tồn tại
<course-summary>
  <h2 slot="title">HTML cơ bản</h2>
  <p>Học cấu trúc trang...</p>
  <a href="/courses/html">Bắt đầu học</a>
</course-summary>

                 Khi JS nâng cấp
                       |
                       v
Shadow DOM:
<div class="frame">
  <header><slot name="title"></slot></header>
  <div><slot></slot></div>
</div>

                       |
                       v
Giao diện nhìn thấy dùng lại h2, p và a của light DOM
không cần tạo một bản sao nội dung mới.
~~~

**Phân biệt:** Slotting là cơ chế **phân phối/hiển thị nội dung**, không phải thao tác chuyển hẳn các node sang `shadowRoot`. Các phần tử `h2`, `p`, `a` vẫn thuộc light DOM của host.

### Vì sao tránh thay `innerHTML` của host?

Đoạn này có thể phá fallback:

~~~js
class FragileCard extends HTMLElement {
  connectedCallback() {
    this.innerHTML = "<p>Đang tải dữ liệu...</p>";
  }
}
~~~

Ngay khi upgrade, phần HTML có nghĩa do server đưa sẵn có thể bị xóa và thay bằng trạng thái tải. Nếu API gặp lỗi, thành phần mất cả nội dung lẫn liên kết ban đầu.

Nếu chỉ cần thêm khung card, hãy để light DOM nguyên vẹn và dùng `<slot>`. Nếu thực sự cần thay nội dung do nghiệp vụ, phải có kế hoạch khôi phục nội dung, trạng thái lỗi và thông tin người dùng.

## 7. `<slot>` fallback không giống fallback của custom element chưa đăng ký

Trong Shadow DOM, `<slot>` có thể chứa **nội dung dự phòng của chính slot**:

~~~html
<template id="person-card-ui">
  <article>
    <h2>
      <slot name="name">Chưa có tên người học</slot>
    </h2>
    <div>
      <slot>Chưa có thông tin giới thiệu.</slot>
    </div>
  </article>
</template>
~~~

Sau khi template được clone vào một Shadow DOM:

- Nếu có node light DOM phù hợp với `slot="name"`, slot tên `name` hiển thị nội dung được phân phối.
- Nếu không có node được phân phối, slot có thể hiển thị **“Chưa có tên người học”**.
- Slot mặc định có thể hiển thị **“Chưa có thông tin giới thiệu.”** khi không có nội dung tương ứng.

Nhưng nếu component **chưa được đăng ký và chưa có Shadow DOM**, đoạn `<template>` trên vẫn không hiển thị. Vì vậy nó **không tự thay thế** nội dung dự phòng trong light DOM.

### Ví dụ hai lớp fallback cùng tồn tại

~~~html
<person-card>
  <span slot="name">Người học HTML</span>
  <p>Đang học phần tử có ngữ nghĩa.</p>
</person-card>

<template id="person-card-ui">
  <section>
    <h2><slot name="name">Chưa có tên</slot></h2>
    <slot>Chưa có giới thiệu.</slot>
  </section>
</template>
~~~

- **Không có JS:** trình duyệt hiển thị `span` và `p` trong light DOM.
- **Có JS và có Shadow DOM:** những node đó được phân phối vào slot.
- **Có JS nhưng thiếu node cho một slot:** văn bản dự phòng **bên trong slot** có thể xuất hiện.

Đừng đảo ngược hai cơ chế này. Một thành phần có slot fallback rất tốt vẫn có thể **trống hoàn toàn trước upgrade** nếu host chỉ là thẻ rỗng.

## 8. Tại sao `<template>` thường không phải vị trí của nội dung thiết yếu?

`<template>` được thiết kế để giữ một **mảnh DOM chưa được kích hoạt**, thường dùng cho việc tạo nhiều bản sao hoặc dựng giao diện sau đó.

~~~html
<template id="lesson-template">
  <article>
    <h2>Khóa HTML cơ bản</h2>
    <p>Học bài về cấu trúc tài liệu.</p>
  </article>
</template>
~~~

Tài liệu HTML chứa template này **không tự vẽ article ra trang**. Để dùng trong giao diện, mã phải clone/chèn nội dung:

~~~js
const template = document.getElementById("lesson-template");
const copy = template.content.cloneNode(true);
document.getElementById("lesson-list").append(copy);
~~~

Nếu script không tải hoặc lỗi, `#lesson-list` có thể rỗng nếu không có nội dung khác.

### Mẫu sai và mẫu nên dùng

**Dễ lỗi khi không có JavaScript:**

~~~html
<lesson-list id="lesson-list"></lesson-list>
<template id="lesson-template">
  <a href="/lessons/intro">Bài 1: Giới thiệu HTML</a>
</template>
~~~

**Giữ được chức năng cơ bản:**

~~~html
<lesson-list id="lesson-list">
  <h2>Danh sách bài học</h2>
  <ol>
    <li>
      <a href="/lessons/intro">Bài 1: Giới thiệu HTML</a>
    </li>
  </ol>
</lesson-list>
~~~

Khi có JavaScript, ứng dụng có thể tải thêm bài học, thêm bộ lọc hoặc cải thiện cách hiển thị. Nhưng **bài 1 đã có mặt** trong HTML ban đầu.

### Khi nào template vẫn phù hợp?

Dùng `<template>` cho:

- Khung giao diện để lặp nhiều lần.
- Phần trang trí không thiết yếu.
- Một dạng hiển thị được thêm sau khi trang hoạt động.
- Thành phần có Shadow DOM được dựng bằng JS nhưng **lấy nội dung quan trọng từ light DOM**.

Không đặt **bản duy nhất** của thông tin thiết yếu vào template chỉ được clone bằng JavaScript nếu mục tiêu là hỗ trợ người dùng không có JavaScript.

## 9. `:defined` cho biết điều gì và không cho biết điều gì?

CSS có pseudo-class `:defined`. Nó khớp với các phần tử đã được định nghĩa theo mô hình HTML; đối với custom element, nó có thể giúp phân biệt **chưa được nâng cấp bằng định nghĩa tùy biến** với **đã có định nghĩa**.

~~~css
course-summary {
  display: block;
  margin-block: 1rem;
}

course-summary:not(:defined) {
  border-left: 3px solid #777;
  padding-inline-start: 0.75rem;
}

course-summary:defined {
  border-left: 3px solid #2459a6;
}
~~~

Mẫu này **không giấu nội dung** khi chưa định nghĩa, chỉ thêm cách trình bày có thể giúp quan sát trong bài thực hành.

### Không dùng `:defined` để tự động xóa mọi fallback

Ví dụ cần tránh:

~~~css
/* Nguy hiểm nếu JS chỉ mới đăng ký nhưng chưa dựng thành công */
course-summary:defined > * {
  display: none;
}
~~~

Giả sử `customElements.define()` đã chạy, nhưng `connectedCallback()` ném lỗi trước khi tạo Shadow DOM. Nếu CSS vẫn ẩn toàn bộ các con light DOM ngay khi `:defined` được thỏa mãn, người dùng có thể mất sạch nội dung.

`:defined` **không phải phép kiểm tra nghiệp vụ “toàn bộ chức năng đã hoạt động”**. Nó cũng không cho biết dữ liệu từ API đã tải xong hoặc tương tác có thể dùng được.

### Nếu muốn thay đổi giao diện sau nâng cấp

Có thể đặt một dấu hiệu **sau khi** bước tăng cường cần thiết đã thành công:

~~~js
class CourseSummary extends HTMLElement {
  connectedCallback() {
    if (this.shadowRoot) return;

    const template = document.getElementById("course-summary-ui");
    if (!template) return;

    const shadow = this.attachShadow({ mode: "open" });
    shadow.append(template.content.cloneNode(true));
    this.dataset.enhanced = "true";
  }
}
~~~

Khi kiểm tra `data-enhanced`, bạn biết **mã của chính ứng dụng** đã chạy đến chỗ đặt trạng thái. Nhưng dấu hiệu này cũng không chứng minh API hoặc server luôn thành công. Không nên dùng nó để xóa nội dung dự phòng có ích nếu thành phần vẫn cần hiển thị những thông tin đó.

## 10. `customElements.get()` và `whenDefined()`: kiểm tra đúng mục đích

Custom Elements Registry cung cấp API để tìm định nghĩa:

~~~js
console.log(customElements.get("course-summary"));
~~~

Nếu chưa đăng ký, `customElements.get("course-summary")` thường trả về `undefined`. Khi đã đăng ký, nó trả về constructor được đăng ký tương ứng.

Ví dụ:

~~~js
if (!customElements.get("course-summary")) {
  customElements.define("course-summary", CourseSummary);
}
~~~

Đây là cách tránh cố định nghĩa trùng **cùng tên** trong một ngữ cảnh registry thích hợp. Nó **không** thay thế việc quản lý cấu hình module, lỗi khởi tạo hoặc định nghĩa khác đã được bên thứ ba đăng ký.

### Chờ đến khi một tên được định nghĩa

~~~js
customElements.whenDefined("course-summary").then(() => {
  console.log("Tên course-summary đã được đăng ký.");
});
~~~

API này hữu ích nếu một phần mã phụ thuộc vào định nghĩa của custom element. Nhưng cần hiểu:

1. Promise có thể **chờ mãi** nếu module không bao giờ đăng ký tên đó.
2. Việc tên đã được đăng ký **không chứng minh** rằng dữ liệu bên ngoài đã tải xong.
3. Thành phần có thể đã đăng ký nhưng phần tăng cường riêng vẫn lỗi hoặc chưa khởi tạo đầy đủ.
4. Không dùng `whenDefined()` như điều kiện để **mới hiển thị nội dung chính** nếu có thể đưa nội dung đó trong HTML sẵn có.

**Mẫu nên tránh:**

~~~js
document.getElementById("content").hidden = true;

customElements.whenDefined("course-summary").then(() => {
  document.getElementById("content").hidden = false;
});
~~~

Nếu định nghĩa không bao giờ đến, nội dung sẽ mãi bị ẩn. Mẫu tiến bộ hơn là **cho nội dung xuất hiện trước**, chỉ bổ sung trạng thái nâng cao khi cần.

## 11. `<noscript>` hỗ trợ một trường hợp, không phải mọi lỗi JavaScript

HTML cung cấp `<noscript>` để hiển thị thông báo khi scripting bị tắt:

~~~html
<noscript>
  <p>
    JavaScript đang tắt. Bạn vẫn có thể đọc nội dung khóa học
    và dùng các liên kết HTML bên dưới.
  </p>
</noscript>
~~~

Điều cần hiểu:

- Nếu trình duyệt **tắt JavaScript**, nội dung noscript trong body có thể xuất hiện.
- Nếu JavaScript vẫn bật nhưng script thành phần **trả 404**, gặp lỗi cú pháp hoặc API bị lỗi, `<noscript>` **không tự động xuất hiện** chỉ vì một script cụ thể thất bại.
- Nếu dữ liệu chính chỉ có trong custom element dựng bằng JS, thêm một dòng noscript đơn lẻ **không tự làm dữ liệu đó xuất hiện**.

Do đó, cách phù hợp hơn:

~~~html
<course-summary>
  <h2>HTML cơ bản</h2>
  <p>Học cách xây trang có ngữ nghĩa và dễ tiếp cận.</p>
  <a href="/courses/html">Xem bài học</a>
</course-summary>

<noscript>
  <p>Một số tính năng phụ sẽ không hoạt động khi tắt JavaScript.</p>
</noscript>
~~~

Nội dung khóa học **luôn có trong light DOM**, còn noscript chỉ giải thích phần tăng cường có thể không khả dụng.

## 12. Nội dung động: server render trước, tăng cường sau

Một Web Component thường được dùng để tải dữ liệu từ API:

~~~html
<course-summary data-course-id="html-basic"></course-summary>
~~~

Nếu mọi dữ liệu đều chỉ xuất hiện sau khi `fetch()` hoàn tất, người dùng có thể gặp một trang trắng khi kết nối chậm hoặc API lỗi.

### Lựa chọn tốt hơn khi có dữ liệu sẵn trên server

~~~html
<course-summary data-course-id="html-basic">
  <h2>HTML cơ bản</h2>
  <p>Học từ cấu trúc tài liệu đến biểu mẫu.</p>
  <a href="/courses/html">Xem khóa học</a>
</course-summary>
~~~

Phần JavaScript có thể bổ sung:

- Thống kê tiến độ học tập mới nhất.
- Nút đánh dấu yêu thích.
- Thẻ hiển thị đẹp hơn.
- Nội dung phụ được cập nhật theo tài khoản.

Nhưng **tiêu đề, mô tả và đường vào khóa học** vẫn có thể dùng mà không cần chờ API.

### Khi thông tin thực sự chưa có ở HTML ban đầu

Không phải dữ liệu nào cũng có thể dựng trước, ví dụ thông báo cá nhân theo trạng thái thời gian thực. Khi đó vẫn nên có:

1. **Mô tả chức năng** mà người dùng có thể đọc, không phải một thẻ rỗng.
2. **Trạng thái rõ ràng** cho nội dung đang chờ.
3. **Giới hạn chờ/lỗi** có hướng xử lý, thay vì loading vô tận.
4. **Liên kết hoặc chức năng native thay thế**, nếu sản phẩm có trang đích tương đương.
5. Cách bảo đảm dữ liệu nhạy cảm chỉ được phục vụ cho người có quyền.

Ví dụ:

~~~html
<personal-progress>
  <h2>Tiến độ học tập của bạn</h2>
  <p>
    Tiến độ mới nhất cần kết nối với tài khoản.
    Bạn vẫn có thể xem danh sách các bài học.
  </p>
  <a href="/courses">Mở danh sách khóa học</a>
</personal-progress>
~~~

Không nên hiển thị một con số tiến độ **giả** rồi coi là dữ liệu thật. Nội dung dự phòng cũng phải trung thực về giới hạn thông tin hiện có.

## 13. Biểu mẫu và các điều khiển cần giữ ngữ nghĩa gốc

Custom element **không tự nhiên** có mọi khả năng của `<input>`, `<button>` hay `<form>`. Một autonomous custom element chưa định nghĩa không tự tham gia cơ chế form submission như một điều khiển native.

Ví dụ rủi ro:

~~~html
<send-application>
  Gửi đăng ký
</send-application>
~~~

Nếu chỉ có JavaScript đăng ký thành phần mới tạo nút gửi, khi mã không chạy người dùng không có **nút HTML có chức năng submit**.

### Biểu mẫu native bên trong custom element

~~~html
<registration-panel>
  <h2>Nhận tài liệu HTML</h2>

  <form action="/subscribe" method="post">
    <label for="contact-email">Email</label>
    <input
      id="contact-email"
      name="email"
      type="email"
      autocomplete="email"
      required>

    <button type="submit">Đăng ký</button>
  </form>
</registration-panel>
~~~

Nếu custom element chưa được đăng ký, biểu mẫu native vẫn có:

- Nhãn `<label>` gắn với điều khiển qua `for`/`id`.
- Ô nhập email với ràng buộc HTML.
- Nút `type="submit"` thực hiện quy trình gửi bản địa.
- `action`/`method` chỉ định cách gửi đến endpoint.

**Lưu ý:** URL `/subscribe` chỉ minh họa. Muốn đăng ký thành công, cần có server thực hiện nhận, xác thực/kiểm tra dữ liệu và phản hồi thích hợp. Kiểm tra phía client không thay thế server.

Nếu thành phần được tăng cường bằng Shadow DOM và `<slot>`, các điều khiển trong light DOM vẫn giữ quan hệ native thích hợp theo cấu trúc của chúng. Ngược lại, nếu thay chúng bằng các nút tùy biến không có semantics, bạn phải tự giải quyết những phần tương tác còn thiếu.

### Form-associated custom elements là một chủ đề riêng

HTML có cơ chế nâng cao cho thành phần tùy biến tham gia biểu mẫu thông qua `ElementInternals` và đặc tính form-associated. Tuy nhiên, **không nên dùng đó làm lý do để bỏ HTML form gốc** nếu yêu cầu của bạn là vẫn có chức năng khi thành phần chưa được định nghĩa. Trước khi upgrade, một thẻ tùy biến rỗng không tự đóng vai trò `input` hoặc `button`.

## 14. Đừng dựa vào việc ẩn/hiện nội dung để “sửa” trạng thái chưa định nghĩa

Một số cách CSS hoặc JS có vẻ thuận tiện nhưng làm mất fallback khi tài nguyên lỗi:

~~~css
/* Không phù hợp nếu đây là nội dung duy nhất được cung cấp */
course-summary:not(:defined) {
  display: none;
}
~~~

Khi script đăng ký gặp lỗi, người dùng **không bao giờ** thấy nội dung.

Một biến thể khác:

~~~html
<course-summary hidden>
  <h2>HTML cơ bản</h2>
  <a href="/courses/html">Mở khóa học</a>
</course-summary>
~~~

Nếu chỉ JavaScript mới có thể bỏ `hidden`, nội dung bị ẩn mãi khi script không tải.

### Dùng lớp trang trí không gây phụ thuộc

~~~css
course-summary {
  display: block;
  padding: 1rem;
  border: 1px solid #bbb;
}
~~~

Khi CSS tải, khối có khung để dễ đọc. Khi CSS không tải, các phần tử con `<h2>`, `<p>`, `<a>` vẫn có ý nghĩa HTML riêng. Do đó **CSS nên làm giao diện tốt hơn, không nên là cách duy nhất khiến nội dung chính xuất hiện**.

### Khi thành phần cần trạng thái loading

Hãy mô tả **chức năng đang chờ** thay vì thay nội dung chính:

~~~html
<course-summary>
  <h2>HTML cơ bản</h2>
  <p>Học xây dựng trang có ngữ nghĩa.</p>
  <a href="/courses/html">Xem bài học</a>
  <p class="optional-status">Các tiện ích phụ có thể tải sau.</p>
</course-summary>
~~~

Nếu JS bổ sung tiện ích thành công, ứng dụng có thể cập nhật trạng thái đó. Không nên dùng một spinner không tên làm toàn bộ trải nghiệm khi chưa nâng cấp.

## 15. Trường hợp nâng cao: Declarative Shadow DOM

Ngoài việc tạo Shadow DOM bằng `attachShadow()` sau khi JavaScript chạy, HTML hiện đại có **Declarative Shadow DOM**, thường biểu diễn bằng `<template shadowrootmode="open">` khi trình duyệt hỗ trợ.

~~~html
<course-summary>
  <template shadowrootmode="open">
    <style>
      :host { display: block; border: 1px solid #888; padding: 1rem; }
    </style>
    <div class="frame">
      <slot name="title"></slot>
      <slot></slot>
    </div>
  </template>

  <h2 slot="title">HTML cơ bản</h2>
  <p>Học cấu trúc trang, liên kết và biểu mẫu.</p>
  <a href="/courses/html">Bắt đầu học</a>
</course-summary>
~~~

Khi HTML được **parser hỗ trợ Declarative Shadow DOM** phân tích theo đúng ngữ cảnh, Shadow DOM có thể được thiết lập từ markup ngay cả khi **custom element chưa được đăng ký**. Các node light DOM có thể phân phối vào slot và vẫn hiển thị.

Nếu trình duyệt **không hỗ trợ** cơ chế này, template vẫn có thể được xem như template thường (không hiển thị), trong khi các con light DOM như h2/p/a vẫn là **fallback quan trọng**.

### Điều cần phân biệt

- **Không đăng ký custom element** không cấm một trang có Shadow DOM khai báo khi trình duyệt hỗ trợ cú pháp.
- **Shadow DOM đã tồn tại** không chứng minh logic custom element đã khởi tạo.
- JavaScript tăng cường phải tôn trọng Shadow DOM đã có, tránh tự dựng trùng hoặc xóa nội dung trình duyệt đã tạo.
- Việc tạo Declarative Shadow DOM phụ thuộc **cách nội dung được phân tích/chèn** và hỗ trợ trình duyệt. Không nên mặc định mọi thao tác gán `innerHTML` đều dựng Shadow DOM giống quá trình parser ban đầu.

Trong bài nhập môn, light DOM + `<slot>` sau upgrade là ví dụ dễ kiểm chứng nhất. Declarative Shadow DOM là phương án nâng cao có thể mở rộng cách dựng HTML từ server, cần thử tương thích khi triển khai.

## 16. Ví dụ hoàn chỉnh: trang vẫn có nội dung khi JavaScript không chạy

Lưu đoạn dưới đây thành một tệp `index.html`, mã hóa UTF-8 và mở bằng trình duyệt. Thành phần `<course-summary>` chứa sẵn nội dung khóa học; khi script chạy, template và Shadow DOM chỉ tạo **lớp khung**. Script đặt cuối body và dùng `type="module"` để thực hành đăng ký thành phần.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thực hành nội dung dự phòng trước khi custom element đăng ký.">
  <title>Nội dung dự phòng của Web Component</title>
  <style>
    body {
      max-width: 46rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.5 system-ui, sans-serif;
    }
    course-summary {
      display: block;
      margin-block: 1rem;
    }
    course-summary:not(:defined) {
      padding: 1rem;
      border: 2px dashed #777;
    }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Các khóa học nền tảng</h1>
    <p>
      Nội dung bên dưới có thể đọc được ngay cả khi
      thành phần chưa được đăng ký.
    </p>

    <course-summary>
      <h2 slot="title">HTML cơ bản</h2>
      <p>
        Học cấu trúc tài liệu, liên kết, bảng dữ liệu,
        biểu mẫu và nội dung đa phương tiện.
      </p>
      <ul>
        <li>8 bài hướng dẫn minh họa.</li>
        <li>Có ví dụ và bài tập tự kiểm tra.</li>
      </ul>
      <a href="/courses/html">Xem khóa học HTML</a>
    </course-summary>

    <h2>Vẫn có cách học khi tiện ích bị lỗi</h2>
    <p>
      Liên kết phía trên là một liên kết HTML thật.
      Các hình thức trang trí có thể đến sau.
    </p>

    <noscript>
      <p>
        JavaScript đang tắt. Thẻ khóa học vẫn có tiêu đề,
        mô tả và liên kết để đọc.
      </p>
    </noscript>
  </main>

  <template id="course-summary-ui">
    <style>
      :host {
        display: block;
      }
      .card {
        border: 2px solid #345d8a;
        border-radius: 0.75rem;
        padding: 1rem;
        background: #f5f9ff;
        color: #111;
      }
    </style>
    <article class="card">
      <header><slot name="title"></slot></header>
      <slot></slot>
    </article>
  </template>

  <script type="module">
    class CourseSummary extends HTMLElement {
      connectedCallback() {
        if (this.shadowRoot) {
          return;
        }

        const template = document.getElementById("course-summary-ui");
        if (!(template instanceof HTMLTemplateElement)) {
          return; // Giữ nguyên light DOM nếu thiếu template.
        }

        const shadow = this.attachShadow({ mode: "open" });
        shadow.append(template.content.cloneNode(true));
        this.dataset.enhanced = "true";
      }
    }

    if (!customElements.get("course-summary")) {
      customElements.define("course-summary", CourseSummary);
    }
  </script>
</body>
</html>
~~~

### Trình tự quan sát

**Khi script hoạt động:**

1. Trình duyệt dựng HTML ban đầu với h2, p, ul, a bên trong `course-summary`.
2. Module script chạy, đăng ký định nghĩa và nâng cấp phần tử.
3. `connectedCallback()` tạo Shadow DOM nếu chưa có.
4. Template được clone; các slot hiển thị **chính nội dung light DOM đã có**.
5. Giao diện card được trang trí thêm và `data-enhanced="true"` có thể được dùng để rà soát.

**Khi tắt JavaScript:**

1. `customElements.define()` không chạy.
2. Không có Shadow DOM tạo bằng mã.
3. Nội dung light DOM vẫn có tiêu đề, mô tả, danh sách và liên kết.
4. `<noscript>` có thể hiện lời nhắc tương ứng.
5. CSS còn hoạt động có thể dùng `:not(:defined)` để tạo viền; nếu CSS cũng không tải, nội dung chữ/link vẫn có cấu trúc.

**Khi script gặp lỗi tải hoặc lỗi chạy:**

1. JavaScript có thể vẫn được bật nên `<noscript>` không xuất hiện.
2. Nội dung khóa học vẫn có sẵn vì **không phụ thuộc script để tạo ra nó**.
3. Thành phần có thể chưa được định nghĩa hoặc mới được định nghĩa một phần; phải kiểm tra DOM/Console để biết chính xác.

### Những giới hạn của bản demo

- URL `/courses/html` cần được cấu hình trong ứng dụng thật; mở file cục bộ không tự tạo trang đích.
- Script chỉ tăng cường hiển thị, không tải dữ liệu mới hoặc gửi HTTP.
- `article` và các thuộc tính CSS trong template chỉ là lựa chọn trình bày minh họa.
- Nếu cần hỗ trợ trình duyệt không thực thi module script, nội dung fallback vẫn đọc được nhưng khung nâng cao có thể không xuất hiện.

## 17. Kiểm tra bằng DevTools, Console và Network

### 17.1. So sánh HTML nguồn với DOM hiện tại

1. Mở **View Page Source / Xem nguồn trang**, xác nhận `<course-summary>` đã có `<h2>`, `<p>`, `<ul>` và `<a>`.
2. Mở **DevTools → Elements/Inspector**, tìm chính phần tử `course-summary`.
3. Nếu script chạy, xem nó có `#shadow-root (open)` hay không và kiểm tra các `<slot>` trong đó.
4. Xác minh các con light DOM vẫn tồn tại sau upgrade; đừng chỉ nhìn giao diện.
5. Nếu tắt JavaScript rồi tải lại trang, các con light DOM vẫn phải xuất hiện.

### 17.2. Kiểm tra đăng ký và trạng thái hiện tại

Trên trang thực hành, chạy trong Console khi JavaScript được phép dùng để kiểm tra:

~~~js
const host = document.querySelector("course-summary");

console.table({
  isRegistered: Boolean(customElements.get("course-summary")),
  matchesDefined: host.matches(":defined"),
  hasOpenShadowRoot: Boolean(host.shadowRoot),
  hasEnhancementMarker: host.dataset.enhanced === "true",
  lightDomHeading: host.querySelector("h2")?.textContent.trim(),
  lightDomLinks: host.querySelectorAll("a[href]").length
});
~~~

Diễn giải:

- `isRegistered`: tên đã có constructor trong registry của tài liệu hay chưa.
- `matchesDefined`: trạng thái định nghĩa/upgrade nhìn từ CSS selector.
- `hasOpenShadowRoot`: có Shadow DOM **mode open** có thể truy cập từ mã hay không; `false` cũng có thể xuất hiện khi component dùng **closed Shadow DOM** nên không thể kết luận luôn “không có shadow” trong mọi thiết kế.
- `hasEnhancementMarker`: dấu hiệu riêng của demo, không phải chuẩn xác nhận mọi nghiệp vụ đã hoàn tất.
- `lightDomHeading` và `lightDomLinks`: kiểm tra nội dung cốt lõi vẫn ở light DOM.

Khi JavaScript **bị tắt**, bạn sẽ không dùng Console để chạy đoạn JS trên chính trang theo cách thông thường. Hãy kiểm tra fallback bằng **giao diện, HTML nguồn và Elements**, hoặc bật lại JS sau thử nghiệm để chạy các lệnh chẩn đoán.

### 17.3. Phát hiện host rỗng đáng rà soát

~~~js
const missingContent = [...document.querySelectorAll("course-summary")]
  .filter((element) => {
    const text = element.textContent.trim();
    const usefulLinks = element.querySelectorAll("a[href]").length;
    return text === "" && usefulLinks === 0;
  });

console.log("Số host có thể thiếu fallback:", missingContent.length);
~~~

Đây chỉ là **bộ lọc gợi ý**. Nó chưa xét nội dung hình có `alt`, biểu mẫu không có text hoặc Declarative Shadow DOM có sẵn. Mọi trường hợp được phát hiện cần người kiểm tra theo **ý nghĩa và mục tiêu thành phần**, không suy ra lỗi chuẩn từ một phép đếm.

### 17.4. Kiểm tra lỗi script và mạng

Dùng DevTools → **Network** và Console:

1. Tải trang bình thường, quan sát thành phần có được nâng cấp không.
2. Tắt JavaScript, tải lại: phải còn phần HTML cốt lõi.
3. Thử chặn tệp script thành phần trong môi trường thử nghiệm; reload và quan sát fallback.
4. Giả lập mạng chậm: nội dung có xuất hiện trước khi thành phần được đăng ký không?
5. Tạo lỗi khởi tạo có kiểm soát trong bản sao bài thực hành: kiểm tra nội dung có bị xóa sau khi định nghĩa không.
6. Tắt stylesheet: tiêu đề, mô tả và liên kết có còn đọc/nhấp được không?
7. Thử dùng Tab để đến liên kết; xem tên liên kết có rõ nghĩa.

Trong ví dụ hoàn chỉnh, script viết inline, nên để thử **file module tải lỗi** bạn có thể tự chuyển script thành file riêng trong một bản thực hành độc lập, hoặc dùng một trang thật có mã thành phần tải qua mạng. Không cần thay đổi bài học gốc để chỉ mô phỏng lỗi.

### 17.5. Kiểm tra Accessibility Tree

Trong DevTools của các trình duyệt hỗ trợ tab **Accessibility**:

- Chọn `<h2>` bên trong host và xác nhận nó vẫn có ngữ nghĩa heading.
- Chọn `<a href>` và xác nhận tên liên kết mô tả đúng đích.
- Sau upgrade, kiểm tra rằng slotting không làm mất tên và nội dung được công bố cho người dùng trình đọc màn hình.
- Với biểu mẫu, kiểm tra nhãn gắn với input và có nút submit thật.
- Không suy luận rằng bản thân tên thẻ `<course-summary>` đã có một role hữu ích.

## 18. Ma trận trạng thái và điều cần quan sát

| Tình huống | Giao diện/DOM mong đợi | Hành động kiểm tra |
| --- | --- | --- |
| JS bật, định nghĩa thành công | Light DOM có thật; Shadow DOM và slot có thể trang trí card | Kiểm tra host, shadow root và link. |
| Script chưa tải xong | Light DOM vẫn đọc được; khung nâng cao có thể chưa có | Giả lập Slow network, xem trước upgrade. |
| Script trả 404/bị chặn | Có thể không nâng cấp; nội dung fallback không mất | Block script rồi reload. |
| JS bị tắt | Nội dung chính vẫn hiển thị; noscript có thể hiện | Disable JS và reload. |
| JavaScript bật nhưng ném lỗi trước define | Không có định nghĩa; noscript không giúp nhận biết lỗi | Quan sát Console, kiểm tra light DOM. |
| Define thành công nhưng callback lỗi | Tên đã đăng ký nhưng tính năng có thể không sẵn sàng | Không ẩn fallback chỉ theo `:defined`. |
| Template bị thiếu khi script chạy | Mã tăng cường nên dừng an toàn; light DOM còn nguyên | Kiểm tra code guard và DOM. |
| CSS không tải | Kiểu card mất, nhưng HTML ngữ nghĩa vẫn có | Disable stylesheets. |
| Dữ liệu API chưa đến | Nội dung cố định vẫn đọc được; dữ liệu động có trạng thái phù hợp | Slow/block API, kiểm tra thông báo. |
| Link đích không tồn tại | Link có thể xuất hiện nhưng điều hướng thất bại | Xác minh route/server thật, không coi fallback đã đạt chức năng đầy đủ. |
| Một ảnh minh họa lỗi tải | `alt` hoặc văn bản xung quanh đủ mô tả nội dung cần thiết | Chặn ảnh, kiểm tra alt và nội dung. |
| Thành phần dùng Shadow DOM khai báo | Có thể hiện không cần JS nếu parser hỗ trợ | Thử trình duyệt mục tiêu và fallback light DOM. |

Một kiểm thử đạt yêu cầu phải xác minh **người dùng còn hoàn thành mục tiêu chính hay không**, không chỉ nhìn xem thẻ custom element đã có màu viền.

## 19. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Để host rỗng, toàn bộ chữ do JS tạo | Chưa định nghĩa thì người dùng thấy khoảng trống. | Đưa nội dung cốt lõi vào light DOM/HTML do server dựng. |
| Chỉ đặt nội dung trong `<template>` | Template thường không hiển thị nếu không được kích hoạt. | Giữ một bản HTML nội dung thực ở nơi hiển thị. |
| Tưởng fallback của `<slot>` luôn cứu host chưa đăng ký | Slot fallback chỉ tham gia khi Shadow DOM đã có slot. | Phân biệt slot fallback với light DOM fallback. |
| `:not(:defined) { display:none }` | Nếu script lỗi, nội dung biến mất vĩnh viễn. | Không ẩn nội dung thiết yếu ở trạng thái chưa định nghĩa. |
| `:defined > * { display:none }` | Define thành công nhưng dựng lỗi làm mất fallback. | Dùng slot, không ẩn light DOM vô điều kiện. |
| Component thay `host.innerHTML` khi nâng cấp | Xóa nội dung do server cung cấp. | Giữ node light DOM; tăng cường bằng Shadow DOM/slot. |
| Chỉ có spinner “Đang tải...” | Không có thông tin/đường đi khi JS lỗi. | Thêm nội dung và liên kết thực, trạng thái lỗi có nghĩa. |
| Dựa duy nhất vào `<noscript>` | Không bao phủ script 404 hoặc runtime error khi JS bật. | Giữ HTML fallback luôn hiển thị. |
| Chỉ đợi `whenDefined()` rồi mới hiện nội dung | Có thể chờ mãi nếu định nghĩa không tới. | Hiển thị nội dung từ HTML ban đầu. |
| Cho rằng `get()` trả về constructor là chức năng hoàn chỉnh | Khởi tạo/API vẫn có thể lỗi. | Kiểm tra hành vi thực tế và tình huống lỗi. |
| Custom tag được dùng như nút nhấp | Không có ngữ nghĩa và hành vi bàn phím native. | Dùng `<button>` hoặc `<a href>` bên trong. |
| Link chỉ có `onclick`, không có `href` | Khi JS lỗi, không điều hướng được. | Dùng URL thật với `href`. |
| Form chỉ được dựng sau khi JS chạy | Khi JS tắt, người dùng không nộp được. | Dựng form native với action/method ở HTML ban đầu. |
| Không có nhãn input khi chưa nâng cấp | Người dùng công nghệ hỗ trợ khó nhập liệu. | Viết `<label for>` và ID đúng trong light DOM. |
| Chuyển hết nội dung sang shadow và không dùng slot | Light DOM có thể không còn được hiển thị sau upgrade. | Dùng slot hoặc thiết kế thay thế có kiểm tra. |
| Nội dung quan trọng chỉ nằm trong CSS `content` | CSS lỗi hoặc công nghệ hỗ trợ xử lý khác khiến thiếu chữ. | Đặt nội dung trong HTML thật. |
| Coi HTML từ dữ liệu người dùng là an toàn | Có thể tạo lỗi chèn script/XSS. | Escape/encode dữ liệu, dùng `textContent` cho chuỗi chưa tin cậy. |
| Chỉ kiểm tra trạng thái đẹp khi JS thành công | Bỏ sót trạng thái chậm/offline/lỗi. | Dùng ma trận kiểm thử cả trước và sau upgrade. |

## 20. Bài tập thực hành

### Bài 1: Nhận diện fallback có ích

Cho ba phiên bản:

~~~html
<!-- A -->
<course-card course-id="html-basic"></course-card>

<!-- B -->
<course-card>
  <h2>HTML cơ bản</h2>
  <p>Học tạo tài liệu HTML có ngữ nghĩa.</p>
  <a href="/courses/html">Xem khóa học</a>
</course-card>

<!-- C -->
<course-card></course-card>
<template id="course-data">
  <h2>HTML cơ bản</h2>
  <a href="/courses/html">Xem khóa học</a>
</template>
~~~

**Yêu cầu:** Xác định phiên bản nào còn nội dung hữu ích khi JavaScript không chạy và giải thích vì sao.

### Bài 2: Sửa component chỉ hiển thị khi JS chạy

Một trang đang có:

~~~html
<lesson-preview id="preview"></lesson-preview>
<script>
  document.getElementById("preview").innerHTML =
    '<a href="/lessons/intro">Bài 1: Giới thiệu HTML</a>';
</script>
~~~

**Yêu cầu:** Chuyển liên kết vào HTML ban đầu để người học vẫn mở được bài 1 khi script gặp lỗi. Sau đó giải thích phần nào JavaScript vẫn có thể tăng cường.

### Bài 3: Phân biệt template và slot fallback

Cho:

~~~html
<template id="card-ui">
  <div>
    <slot name="title">Chưa có tiêu đề</slot>
    <slot>Chưa có nội dung</slot>
  </div>
</template>
<course-card></course-card>
~~~

**Yêu cầu:** Khi chưa đăng ký `course-card` và chưa tạo Shadow DOM, người dùng có thấy “Chưa có tiêu đề” không? Nếu template đã được đưa vào Shadow DOM, lúc nào văn bản fallback của slot xuất hiện?

### Bài 4: Giữ nội dung khi nâng cấp

HTML:

~~~html
<course-card>
  <h2 slot="title">HTML cơ bản</h2>
  <p>Học cấu trúc trang.</p>
  <a href="/courses/html">Bắt đầu</a>
</course-card>
~~~

**Yêu cầu:** Viết một template gồm `<slot name="title">` và `<slot>`, rồi mô tả cách clone template vào Shadow DOM mà không xóa light DOM.

### Bài 5: Kiểm tra CSS gây mất fallback

~~~css
course-card:not(:defined) {
  display: none;
}
~~~

**Yêu cầu:** Nêu hậu quả nếu script trả lỗi HTTP. Đề xuất CSS khác để host vẫn có thể đọc được trước khi nâng cấp.

### Bài 6: Sửa nút tùy biến không có ngữ nghĩa

~~~html
<purchase-widget>
  <div onclick="checkout()">Mua khóa học</div>
</purchase-widget>
~~~

**Yêu cầu:** Nếu mục tiêu là dẫn tới trang thanh toán, hãy sửa HTML bằng phần tử native phù hợp, có chức năng khi JS không hoạt động. Nếu mục tiêu là gửi một biểu mẫu, cần những phần tử nào?

### Bài 7: Thực hành với trang hoàn chỉnh

Từ trang phần 16:

1. Mở trang khi JavaScript hoạt động, xem Shadow DOM qua DevTools.
2. Kiểm tra `customElements.get("course-summary")`.
3. Tắt JavaScript rồi tải lại, xem `h2`, `p`, `ul`, `a`.
4. Tắt CSS, xác định nội dung còn đọc được hay không.
5. Chặn script thành phần trong một bản thử có script external, kiểm tra noscript có xuất hiện không.
6. Kiểm tra Tab đến liên kết và kích hoạt bằng Enter.
7. Đưa ra kết luận thành phần còn đáp ứng mục tiêu chính ở những trạng thái nào.

### Bài 8: Dự đoán kết quả khi define xong nhưng callback lỗi

Giả sử:

~~~html
<course-card>
  <h2>HTML cơ bản</h2>
  <a href="/courses/html">Mở khóa học</a>
</course-card>
~~~

và CSS:

~~~css
course-card:defined > * {
  display: none;
}
~~~

Nếu `customElements.define()` đã hoàn tất nhưng `connectedCallback()` ném lỗi trước khi tạo giao diện thay thế, người dùng có nguy cơ thấy điều gì? Nêu một cách sửa.

### Bài 9: Chọn chiến lược với dữ liệu động

Một card tiến độ cá nhân tải dữ liệu từ API sau khi trang mở. API có thể bị lỗi, trong khi trang có sẵn liên kết đến danh sách bài học.

**Yêu cầu:** Đề xuất HTML dự phòng, một thông báo trung thực khi tiến độ chưa sẵn sàng và cách xử lý thông tin khi API thành công/thất bại. Có nên đưa một phần trăm tiến độ giả vào HTML không?

## 21. Tự đối chiếu bài tập

**Bài 1:** Phiên bản **B** có nội dung dự phòng hữu ích vì các phần tử h2/p/a nằm trực tiếp trong light DOM. **A** là host rỗng; **C** chỉ chứa nội dung trong template inert, chưa có mã kích hoạt thì không hiển thị bản nội dung ấy.

**Bài 2 – một cách sửa:**

~~~html
<lesson-preview id="preview">
  <h2>Bài học nhập môn</h2>
  <a href="/lessons/intro">Bài 1: Giới thiệu HTML</a>
</lesson-preview>
~~~

JavaScript sau đó có thể tăng cường bố cục, tải thêm bài hoặc cập nhật trạng thái, nhưng **không cần viết lại liên kết gốc** chỉ để người dùng mở được bài.

**Bài 3:** Chưa đăng ký, chưa có Shadow DOM, template không hiển thị nên không thấy “Chưa có tiêu đề” do slot fallback. Khi template được đưa vào Shadow DOM, slot có thể hiện văn bản đó nếu **không có node được phân phối vào slot `name="title"`**.

**Bài 4 – template có thể dùng:**

~~~html
<template id="course-card-ui">
  <article class="card">
    <header><slot name="title"></slot></header>
    <slot></slot>
  </article>
</template>
~~~

JavaScript có thể gọi `attachShadow({mode:"open"})` rồi `append(template.content.cloneNode(true))`. Không thay `host.innerHTML`; nội dung h2/p/a còn ở light DOM và được phân phối vào slot khi Shadow DOM hiện diện.

**Bài 5:** Nếu JS lỗi, host vẫn chưa định nghĩa và selector `:not(:defined)` tiếp tục khớp, dẫn đến **ẩn nội dung vĩnh viễn**. Có thể đổi thành:

~~~css
course-card {
  display: block;
}

course-card:not(:defined) {
  border: 1px dashed #888;
  padding: 1rem;
}
~~~

CSS chỉ trang trí, không làm mất nội dung.

**Bài 6:** Nếu mục tiêu là điều hướng, dùng liên kết thật:

~~~html
<purchase-widget>
  <a href="/checkout/html-basic">Đến trang thanh toán khóa HTML</a>
</purchase-widget>
~~~

Nếu là gửi dữ liệu, dùng `<form action="…" method="post">`, các điều khiển có `name` và nhãn, cùng `<button type="submit">`. Endpoint xử lý phải tồn tại và kiểm tra dữ liệu/quyền phía server.

**Bài 7:** Khi script chạy, card có thể xuất hiện với khung từ Shadow DOM. Khi tắt JS, light DOM vẫn có tiêu đề, mô tả, danh sách và liên kết. Tắt CSS làm mất trang trí nhưng không làm mất ngữ nghĩa. Script trả lỗi không tự kích hoạt `<noscript>` nếu scripting vẫn bật. Kết quả điều hướng thật phụ thuộc route đích có tồn tại.

**Bài 8:** Có nguy cơ **không còn nội dung hiển thị** khi selector `:defined` kích hoạt, các con bị CSS ẩn nhưng Shadow DOM chưa được dựng. Cách sửa là không ẩn light DOM theo trạng thái define, dùng slot để nội dung còn được hiển thị cả trước và sau upgrade.

**Bài 9:** Một phương án:

~~~html
<personal-progress>
  <h2>Tiến độ học tập</h2>
  <p>
    Tiến độ mới nhất sẽ xuất hiện khi hệ thống kết nối thành công.
    Bạn vẫn có thể tiếp tục xem các bài học đã công bố.
  </p>
  <a href="/courses">Mở danh sách khóa học</a>
</personal-progress>
~~~

Khi API thành công, bổ sung số liệu có thật và cập nhật trạng thái. Khi API lỗi, thông báo không lấy được tiến độ và vẫn giữ liên kết. Không nên tạo tỷ lệ tiến độ giả rồi trình bày như dữ liệu chính xác.

## 22. Checklist trước khi xuất bản

- [ ] Custom element có **tên hợp lệ** và nội dung quan trọng **không phụ thuộc hoàn toàn vào đăng ký JavaScript**.
- [ ] HTML ban đầu có heading, đoạn mô tả, danh sách, liên kết hoặc biểu mẫu native theo nhu cầu.
- [ ] Host chưa được định nghĩa vẫn đọc được nội dung light DOM.
- [ ] Không đặt **bản duy nhất** của dữ liệu quan trọng trong `<template>` inert.
- [ ] Hiểu slot fallback chỉ áp dụng khi Shadow DOM có slot nhưng thiếu node được phân phối.
- [ ] Khi tăng cường bằng Shadow DOM, dùng `<slot>` để giữ khả năng hiển thị các con light DOM.
- [ ] Lifecycle callback không tự xóa hoặc làm mất nội dung dự phòng khi xảy ra lỗi.
- [ ] Không dùng `:not(:defined) { display:none }` hoặc `hidden` để giấu nội dung thiết yếu đến khi JS chạy.
- [ ] Không coi `:defined`/`customElements.get()` là chứng cứ toàn bộ UI hoặc dữ liệu đã sẵn sàng.
- [ ] Không đợi `whenDefined()` để mới cho nội dung chính xuất hiện.
- [ ] Nếu dùng `<noscript>`, đã hiểu nó **không bao phủ** lỗi tải script khi scripting vẫn bật.
- [ ] Các liên kết có `href` thật và tên dễ hiểu, không dựa vào `onclick` trên host.
- [ ] Tác vụ nhập/gửi dữ liệu có nhãn, điều khiển và nút submit HTML gốc; server kiểm tra dữ liệu.
- [ ] Không dùng thẻ tùy biến rỗng như một nút hoặc điều khiển form native.
- [ ] Dữ liệu người dùng khi được chèn vào DOM phải được xử lý an toàn; ưu tiên `textContent` cho văn bản chưa tin cậy.
- [ ] Có nội dung/trạng thái lỗi trung thực khi API hoặc JS tăng cường không sẵn sàng.
- [ ] Nếu dùng Declarative Shadow DOM, đã kiểm thử hỗ trợ parser, slot và trường hợp không có JS.
- [ ] Đã thử JavaScript tắt, script chậm/lỗi, CSS bị chặn, API lỗi và trình duyệt/thiết bị mục tiêu.
- [ ] Đã kiểm tra heading, tên liên kết, nhãn biểu mẫu và thứ tự focus bằng bàn phím/công nghệ hỗ trợ.
- [ ] Nội dung phục vụ mục tiêu chính của người học vẫn hoạt động khi tài nguyên tải chậm hoặc gặp lỗi.

**Ghi nhớ:** **Custom element chưa đăng ký vẫn có thể chứa HTML light DOM hữu ích**. Hãy đưa nội dung thiết yếu vào HTML ban đầu, dùng các phần tử có ngữ nghĩa và liên kết/form native; sau đó mới tăng cường bằng `customElements.define()`, `<template>` và Shadow DOM/`<slot>`. `<template>` và slot fallback phục vụ những mục đích riêng, không thay thế bản nội dung thật khi script chưa chạy. Cách thiết kế này giúp trang WEB_HTML dễ tiếp cận hơn và không mất chức năng chỉ vì thành phần tùy biến chưa được đăng ký.
