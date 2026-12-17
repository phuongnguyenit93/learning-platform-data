# `class` và cách đặt nhóm phục vụ trình bày hoặc xử lý

Trong HTML, cùng một kiểu thành phần thường xuất hiện nhiều lần: thẻ bài học, thông báo, nút hành động, hàng dữ liệu hoặc khối biểu mẫu. Thuộc tính toàn cục **`class`** cho phép đặt một hay nhiều tên nhóm lên các phần tử để **CSS lựa chọn cách hiển thị** và **JavaScript tìm hoặc thay đổi các phần tử liên quan**. Dùng `class` hợp lý giúp mã dễ đọc, tái sử dụng được và không phá vỡ ý nghĩa sẵn có của HTML.

Bài này thuộc chương **Thuộc tính toàn cục** của WEB_HTML. Khi xây dựng tài liệu HTML có cấu trúc, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện, ta dùng `class` như một công cụ tổ chức lớp trình bày hoặc xử lý; ngữ nghĩa và khả năng tiếp cận vẫn phải đến từ phần tử HTML, nhãn, văn bản, thuộc tính và hành vi tương ứng. Đây cũng là cơ sở để trang có nội dung sử dụng được khi CSS, JavaScript hoặc tài nguyên tải chậm hay lỗi.

**Sau bài học, bạn có thể:**

- Viết `class` đúng cú pháp, gán nhiều lớp và tái sử dụng chúng trên nhiều phần tử.
- Phân biệt `class` với `id`, thuộc tính ngữ nghĩa và `data-*`.
- Viết selector CSS và tìm phần tử trong DOM qua tên class.
- Đặt tên class theo vai trò của thành phần, tránh phụ thuộc vào màu sắc hoặc vị trí nhất thời.
- Quản lý class bằng `classList` và kiểm tra tính năng khi JavaScript/CSS không hoạt động.

## 1. `class` là gì và dùng để làm gì?

`class` là **thuộc tính toàn cục**: có thể xuất hiện trên các phần tử HTML thông thường. Giá trị của nó gồm các **tên class** (class token), được phân tách bằng khoảng trắng. Một phần tử có thể thuộc nhiều nhóm; nhiều phần tử có thể cùng thuộc một nhóm.

```html
<h2 class="section-title">Bài học mới</h2>

<article class="lesson-card">
  <h3 class="lesson-card__title">Cấu trúc HTML</h3>
  <p>Trang HTML có đầu trang, nội dung chính và chân trang.</p>
</article>

<article class="lesson-card lesson-card--featured">
  <h3 class="lesson-card__title">HTML ngữ nghĩa</h3>
  <p>Bài học được đề xuất.</p>
</article>
```

Trong ví dụ:

- Cả hai `<article>` đều thuộc nhóm `lesson-card`, nên có thể dùng chung quy tắc trình bày.
- Thẻ thứ hai có thêm `lesson-card--featured` để áp dụng kiểu khác cho một biến thể.
- Hai tiêu đề bên trong cùng thuộc `lesson-card__title`, dù nội dung chữ khác nhau.
- Tên class là **quy ước do người viết đặt**. Trình duyệt không mặc nhiên hiểu `featured` là “nổi bật” và không tự tạo giao diện cho class này.

### 1.1. Những quy tắc cú pháp quan trọng

| Tình huống | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Một class | `class="card"` | Phần tử thuộc nhóm `card`. |
| Nhiều class | `class="card card--wide"` | Cùng lúc thuộc hai nhóm. |
| Dùng lại class | Hai `<article class="card">` | Một nhóm áp dụng cho nhiều phần tử. |
| Không có class | `<p>Nội dung</p>` | Không cần thêm `class` nếu không phục vụ mục đích cụ thể. |
| `class` rỗng | `class=""` | Không có tên nhóm nào; thường có thể bỏ thuộc tính. |

Các token class được phân tách bằng khoảng trắng ASCII (như dấu cách, Tab, xuống dòng); mỗi tên class riêng lẻ **không chứa khoảng trắng**. Tên được so khớp phân biệt chữ hoa/chữ thường trong trường hợp thông thường: `.Card` và `.card` là hai tên khác nhau. Nên thống nhất dạng chữ thường, dùng dấu gạch nối để dễ bảo trì: `lesson-card`, `is-loading`, `form-error`.

```html
<!-- Đúng: hai class độc lập. -->
<p class="notice notice--warning">Cần nhập email hợp lệ.</p>

<!-- Không có một class tên "notice warning". -->
<!-- Hai từ tạo ra hai class là "notice" và "warning". -->
<p class="notice warning">Nội dung thông báo.</p>
```

Trong HTML, thứ tự các token trong `class="card featured"` so với `class="featured card"` **không quyết định quy tắc CSS nào thắng**. Khi nhiều quy tắc xung đột, trình duyệt sử dụng cơ chế cascade, độ ưu tiên selector, lớp cascade và thứ tự khai báo CSS cùng các yếu tố liên quan. Vì vậy, đừng cố “sắp tên class cuối cùng” để ép kiểu.

## 2. Dùng `class` trong CSS

CSS chọn các phần tử theo class bằng cú pháp **dấu chấm + tên class**:

```css
.lesson-card {
  border: 1px solid #b8c5d1;
  border-radius: 0.5rem;
  padding: 1rem;
}

.lesson-card__title {
  margin-top: 0;
}

.lesson-card--featured {
  border-width: 3px;
}
```

Quy tắc `.lesson-card` tác động lên cả hai thẻ bài học; `.lesson-card--featured` bổ sung giao diện cho thẻ có class đó. Việc này không thay đổi vai trò `<article>` hoặc `<h3>` trong cấu trúc tài liệu.

### 2.1. Phân biệt các selector thường gặp

Giả sử có HTML:

```html
<section class="course-list">
  <article class="course-card course-card--featured">
    <h2 class="course-card__title">Tìm hiểu bảng HTML</h2>
    <p class="course-card__summary">Dùng bảng để trình bày dữ liệu.</p>
  </article>
</section>
```

| Selector | Chọn những gì? |
| --- | --- |
| `.course-card` | Mọi phần tử có class `course-card`. |
| `.course-card.course-card--featured` | **Cùng một phần tử** mang cả hai class. |
| `.course-list .course-card` | Phần tử `course-card` nằm bên trong một phần tử `course-list` ở bất kỳ cấp hậu duệ nào. |
| `.course-card > .course-card__title` | Tiêu đề là **con trực tiếp** của thẻ bài học. |
| `.course-card, .course-list` | Tập hợp phần tử khớp một trong hai selector (dấu phẩy là phép gộp). |
| `article.course-card` | Chỉ các phần tử `<article>` mang class `course-card`. |

Đặc biệt, `.a.b` **khác** `.a .b`: dấu cách ở giữa mang nghĩa quan hệ tổ tiên–hậu duệ. Sai khác này là nguyên nhân thường gặp khiến CSS không áp dụng như mong muốn.

### 2.2. Tổ chức stylesheet có thể tái sử dụng

Thay vì lặp lại cùng một khai báo trên từng thẻ, hãy nhóm các phần tử có cùng vai trò giao diện:

```html
<p class="notice notice--info">Bài học đã sẵn sàng.</p>
<p class="notice notice--error">Không tải được ảnh minh họa.</p>
```

```css
.notice {
  padding: 0.75rem 1rem;
  border-left: 0.25rem solid;
}

.notice--info {
  border-color: #2563eb;
}

.notice--error {
  border-color: #b91c1c;
}
```

`notice` chứa kiểu chung; `notice--info` và `notice--error` là biến thể. **Không chỉ dựa vào màu sắc để truyền đạt trạng thái.** Văn bản ở mỗi thông báo vẫn cần mô tả tình huống cụ thể; nếu thông báo được chèn động, có thể cần cách công bố phù hợp cho công nghệ hỗ trợ.

Trường hợp class để làm kiểu rất nhỏ cũng hợp lý, ví dụ `.visually-hidden` ẩn văn bản khỏi thị giác nhưng giữ lại cho công nghệ hỗ trợ. Tuy nhiên, kỹ thuật ẩn cần CSS được kiểm chứng; dùng `display: none` hoặc thuộc tính `hidden` sẽ thường loại nội dung khỏi cả luồng hiển thị và cây tiếp cận, không phù hợp nếu nội dung cần được trình đọc màn hình đọc.

## 3. `class` khác `id` và thuộc tính khác như thế nào?

| Thuộc tính | Chức năng chính | Tính lặp lại và ví dụ |
| --- | --- | --- |
| `class` | Gán phần tử vào một hoặc nhiều nhóm phục vụ CSS/JavaScript | Nhiều phần tử dùng cùng `class="card"`. |
| `id` | Định danh **duy nhất trong một tài liệu** để liên kết, tham chiếu nhãn, truy cập phần tử | `id="noi-dung"` dùng với `<a href="#noi-dung">`. |
| `data-*` | Chứa dữ liệu tùy biến cho ứng dụng/script | `data-category="html"` lưu loại tài liệu, không tự tạo kiểu/ngữ nghĩa. |
| `role`, `aria-*` | Cung cấp một số thông tin ngữ nghĩa, tên hoặc trạng thái cho công nghệ hỗ trợ khi cần | `aria-expanded="true"` thể hiện trạng thái mở của nút điều khiển. |
| `hidden`, `required`, `disabled` | Thể hiện trạng thái/chức năng HTML có tác động thực | `required` trên trường biểu mẫu; `hidden` cho nội dung ẩn. |

So sánh trường hợp có nhãn và liên kết nội bộ:

```html
<a class="skip-link" href="#main-content">Bỏ qua điều hướng</a>

<main id="main-content" class="page-content">
  <h1>Đăng ký học HTML</h1>
  <form action="/dang-ky" method="post">
    <label for="email">Email (bắt buộc)</label>
    <input id="email" class="form-control" name="email"
           type="email" required>
    <button class="button button--primary" type="submit">Đăng ký</button>
  </form>
</main>
```

Ở đây, `id` giải quyết việc liên kết đến `<main>` và nối nhãn với ô nhập; `class` giải quyết giao diện chung. `type="email"` cùng `required` hỗ trợ kiểm tra nhập liệu cơ bản và vẫn có ý nghĩa nếu CSS không tải. Máy chủ ở `/dang-ky` phải thực sự tồn tại và kiểm tra dữ liệu được gửi; class không thay thế xử lý máy chủ.

**Quy tắc dễ nhớ:** muốn nhiều thành phần dùng chung một kiểu hoặc cùng được chọn bằng script → thường dùng `class`; cần đích tham chiếu duy nhất → dùng `id`; cần ý nghĩa hay hành vi HTML có sẵn → chọn phần tử và thuộc tính HTML phù hợp.

## 4. Cách đặt tên class dễ đọc, dễ mở rộng

HTML không bắt buộc một chuẩn đặt tên duy nhất. Quan trọng là tên phản ánh **vai trò của nhóm**, được dùng nhất quán và không phụ thuộc quá mức vào kiểu dáng đang có.

### 4.1. Ưu tiên tên gắn với thành phần

| Tên nên cân nhắc | Tên thường gây khó bảo trì | Lý do |
| --- | --- | --- |
| `course-card` | `blue-box` | Thẻ bài học có thể đổi màu trong tương lai. |
| `site-nav` | `left-menu` | Điều hướng có thể chuyển vị trí trên màn hình nhỏ. |
| `form-error` | `red-text` | Trạng thái lỗi cần gắn với ý nghĩa, không chỉ màu. |
| `lesson-meta` | `small-gray` | Nhóm siêu dữ liệu có thể được trình bày khác tùy giao diện. |
| `media-caption` | `bottom-label` | Chú thích không nhất thiết luôn ở phía dưới. |

Tính “đúng” còn phụ thuộc hệ thống CSS đang dùng: một thư viện utility CSS có thể cố ý có tên như `text-center` hoặc `mt-2`. Đó là quy ước hợp lệ khi cả dự án thống nhất sử dụng. Không cần áp dụng đồng thời nhiều cách đặt tên gây trùng lặp.

### 4.2. Một quy ước mẫu: thành phần, phần con, biến thể

Một cách tổ chức dễ theo dõi là dạng BEM (Block–Element–Modifier):

```html
<article class="lesson-card lesson-card--featured">
  <h2 class="lesson-card__title">Liên kết và điều hướng</h2>
  <p class="lesson-card__description">Các loại liên kết trong HTML.</p>
  <a class="lesson-card__link" href="/bai-hoc/lien-ket">
    Đọc bài về liên kết
  </a>
</article>
```

- `lesson-card`: thành phần chính (block).
- `lesson-card__title`, `lesson-card__description`, `lesson-card__link`: phần con (element).
- `lesson-card--featured`: biến thể (modifier) của thành phần.

Các dấu `__` và `--` ở đây chỉ là **ký tự trong tên class**, không có ý nghĩa đặc biệt với HTML hay CSS. BEM là quy ước tổ chức, không phải quy tắc bắt buộc của trình duyệt. Khi dự án nhỏ, tên như `card`, `card-title`, `card-featured` cũng có thể đủ rõ ràng.

### 4.3. Tách nhóm trình bày, nhóm xử lý và trạng thái

Một phần tử có thể đồng thời có class phục vụ nhiều mục đích. Ví dụ:

```html
<button class="button button--outline js-open-help" type="button">
  Xem hướng dẫn
</button>
```

- `button`: giao diện chung.
- `button--outline`: biến thể hiển thị.
- `js-open-help`: móc nối cho JavaScript, nếu dự án chọn quy ước tiền tố `js-`.

Trong ứng dụng lớn, `data-action="open-help"` cũng có thể dùng làm móc nối riêng cho script để giảm phụ thuộc vào tên class CSS. Cả hai lựa chọn đều được; cần chọn một cách và duy trì nhất quán. Class biểu thị trạng thái như `is-active`, `is-loading` có thể hữu ích cho style, nhưng **không nên dùng một mình để truyền tải trạng thái tương tác hoặc khả năng tiếp cận**. Ví dụ nút bật/tắt còn cần trạng thái tương ứng như `aria-pressed` khi phù hợp.

## 5. JavaScript tìm và thao tác với class trong DOM

Khi trình duyệt phân tích HTML, nó tạo cây DOM. JavaScript có thể tìm các nút theo selector CSS và cập nhật danh sách class mà không cần viết lại cả phần tử.

```html
<ul class="lesson-list">
  <li class="lesson-item">Nền tảng HTML</li>
  <li class="lesson-item lesson-item--new">Biểu mẫu</li>
</ul>
```

```js
const firstItem = document.querySelector('.lesson-item');
const allItems = document.querySelectorAll('.lesson-item');
const newItem = document.querySelector('.lesson-item--new');

console.log(firstItem?.textContent);  // Nền tảng HTML
console.log(allItems.length);         // 2
console.log(newItem?.classList.contains('lesson-item--new')); // true
```

`querySelector` trả về phần tử khớp **đầu tiên** hoặc `null`; `querySelectorAll` trả về một `NodeList` tĩnh của các phần tử khớp tại thời điểm gọi. Dấu `?.` giúp tránh lỗi khi không tìm thấy phần tử trong ví dụ. `querySelectorAll` không tự cập nhật danh sách nếu về sau DOM được thêm hoặc xóa nút.

### 5.1. Dùng `classList` thay vì nối chuỗi

API `element.classList` biểu diễn danh sách tên class của phần tử:

```js
const card = document.querySelector('.lesson-card');

if (card) {
  card.classList.add('is-selected');
  card.classList.remove('is-loading');

  const selected = card.classList.contains('is-selected');
  card.classList.toggle('is-expanded');
  card.classList.toggle('is-expanded', true);

  if (card.classList.contains('is-selected')) {
    card.classList.replace('is-selected', 'is-reviewed');
  }

  console.log(selected); // true
}
```

| Thao tác | Kết quả |
| --- | --- |
| `classList.add('x')` | Thêm `x` nếu chưa có. |
| `classList.remove('x')` | Bỏ `x` nếu có. |
| `classList.contains('x')` | Trả về `true` hoặc `false`. |
| `classList.toggle('x')` | Có thì bỏ, chưa có thì thêm; trả về trạng thái sau thao tác. |
| `classList.toggle('x', condition)` | Bắt buộc có `x` nếu `condition` đúng, bỏ nếu sai. |
| `classList.replace('a', 'b')` | Thay `a` bằng `b` nếu `a` tồn tại. |

`classList` giữ nguyên những class không liên quan. Ngược lại, `element.className = 'is-selected'` sẽ **thay thế toàn bộ giá trị class hiện tại**, rất dễ xóa nhầm các tên phục vụ CSS khác. Việc thao tác trực tiếp với `className` có trường hợp sử dụng riêng, nhưng `classList` phù hợp hơn khi chỉ cần thêm, bớt hoặc đổi một tên class.

## 6. Ví dụ hoàn chỉnh: đổi mật độ thẻ bài học

Giả sử danh sách bài học phải **đọc và truy cập liên kết được ngay cả khi script không tải**; JavaScript chỉ bổ sung nút đổi giữa cách hiển thị rộng rãi và gọn. Ví dụ dưới đây dùng `class` cho CSS và trạng thái giao diện, còn các thẻ `<main>`, `<section>`, `<article>`, `<h2>` và `<a>` vẫn giữ ý nghĩa thật của nội dung.

**HTML (`index.html`)**:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh sách bài học HTML</title>
  <link rel="stylesheet" href="/assets/lessons.css">
  <script src="/assets/lessons.js" defer></script>
</head>
<body>
  <main class="page">
    <h1>Học HTML</h1>
    <p>Chọn một bài học bên dưới để bắt đầu.</p>

    <button id="toggle-density" class="button" type="button"
            aria-pressed="false" hidden>
      Hiển thị gọn
    </button>

    <section class="lesson-list" aria-labelledby="lessons-heading">
      <h2 id="lessons-heading">Danh sách bài học</h2>
      <div class="lesson-list__items">
        <article class="lesson-card lesson-card--featured">
          <h3 class="lesson-card__title">HTML ngữ nghĩa</h3>
          <p>Học cách chọn thẻ theo vai trò nội dung.</p>
          <a href="/bai-hoc/html-ngu-nghia">Đọc bài HTML ngữ nghĩa</a>
        </article>

        <article class="lesson-card">
          <h3 class="lesson-card__title">Thuộc tính toàn cục</h3>
          <p>Áp dụng class, id, lang và các thuộc tính chung.</p>
          <a href="/bai-hoc/thuoc-tinh">Đọc bài thuộc tính toàn cục</a>
        </article>
      </div>
    </section>
  </main>
</body>
</html>
```

`hidden` giúp giấu nút đổi mật độ khi JavaScript chưa sẵn sàng; các liên kết bài học vẫn hiện và dùng được. Hai địa chỉ bài học là đường dẫn minh họa, cần có tài nguyên tương ứng trên máy chủ để điều hướng thật.

**CSS (`/assets/lessons.css`)**:

```css
.page {
  max-width: 48rem;
  margin-inline: auto;
  padding: 1rem;
}

.lesson-list__items {
  display: grid;
  gap: 1rem;
}

.lesson-card {
  padding: 1.5rem;
  border: 1px solid #64748b;
  border-radius: 0.5rem;
}

.lesson-card--featured {
  border-width: 3px;
}

.lesson-card__title {
  margin-block-start: 0;
}

/* Khi có class biến thể trên vùng cha, đổi kiểu của thẻ con. */
.lesson-list--compact .lesson-card {
  padding: 0.5rem;
}

.button:focus-visible,
.lesson-card a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

**JavaScript (`/assets/lessons.js`)**:

```js
const densityButton = document.querySelector('#toggle-density');
const lessonList = document.querySelector('.lesson-list');

if (densityButton && lessonList) {
  densityButton.hidden = false;

  densityButton.addEventListener('click', () => {
    const isCompact = lessonList.classList.toggle('lesson-list--compact');
    densityButton.setAttribute('aria-pressed', String(isCompact));
  });
}
```

**Điểm cần quan sát:**

1. Khi mở trang, các thẻ `<article>` và liên kết có trong HTML; người dùng không cần đợi script mới nhìn thấy danh sách.
2. CSS áp dụng kiểu cho `.lesson-card`; JavaScript chỉ thêm/bỏ `lesson-list--compact` trên phần tử cha. Selector hậu duệ làm kiểu thẻ con đổi theo.
3. Nút được hiển thị sau khi JavaScript đã tìm được các phần tử. Khi nhấn, `aria-pressed` cũng đổi tương ứng với trạng thái bật/tắt để người dùng công nghệ hỗ trợ nhận biết.
4. Nếu tệp JavaScript lỗi, nút đổi mật độ vẫn ẩn nhưng danh sách liên kết hoạt động. Nếu CSS lỗi, nội dung và liên kết vẫn đọc được; nút đổi mật độ có thể không tạo khác biệt thị giác, nhưng không cản trở thao tác chính.
5. Tệp script được tải với `defer`, giúp trình duyệt tiếp tục phân tích HTML; đoạn script thực thi sau khi tài liệu đã được phân tích nên có thể tìm các phần tử đã khai báo.

**Lưu ý tiếp cận:** class `lesson-card--featured` chỉ làm thay đổi viền, không tự công bố nội dung nổi bật. Nếu tính “được đề xuất” quan trọng để hiểu bài, hãy thêm văn bản hiển thị như `<p>Bài học được đề xuất</p>` trong thẻ, thay vì chỉ dựa vào độ dày viền hoặc màu sắc. Tương tự, nếu có chức năng mở/đóng nội dung thật sự, chỉ thêm class `is-open` là chưa đủ: điều khiển cũng cần trạng thái `aria-expanded`, vùng liên quan và quản lý ẩn/hiện đúng cách; nhiều trường hợp có thể dùng `<details><summary>` để nhận hành vi HTML sẵn có.

## 7. Những lỗi hay gặp khi làm việc với `class`

| Lỗi | Tại sao có vấn đề? | Cách xử lý |
| --- | --- | --- |
| Viết CSS `.card .active` nhưng HTML là `class="card active"` trên một phần tử | Selector đang đòi phần tử `.active` là hậu duệ của `.card`. | Nếu muốn cùng phần tử có hai class, dùng `.card.active`. |
| Dùng `class="Card"` trong HTML nhưng selector `.card` trong CSS | Tên class không khớp chữ hoa/thường. | Chọn một quy ước và dùng nhất quán. |
| Dùng `id="card"` lặp lại trên nhiều phần tử để làm kiểu | ID phải duy nhất trong tài liệu, dễ gây lỗi tham chiếu và truy cập DOM. | Dùng `class="card"` cho phần tử lặp lại. |
| Gán `element.className = 'active'` khi chỉ muốn thêm trạng thái | Mất các class trước đó. | Dùng `classList.add('active')` hoặc `toggle`. |
| Dùng class như `required` thay cho `required` của `<input>` | Trình duyệt không tự kiểm tra trường bắt buộc dựa trên tên class. | Thêm thuộc tính `required` thật, giữ nhãn và xử lý server. |
| Dùng class `button` trên `<div>` thay cho `<button>` | CSS không cấp vai trò, focus và thao tác bàn phím như nút thật. | Dùng `<button type="button">` cho hành động. |
| Dùng tên như `red`, `float-right` cho mọi thành phần | Khi đổi thiết kế hoặc bố cục, tên trở nên sai hoặc khó đọc. | Đặt tên theo thành phần; utility class chỉ khi có quy ước rõ ràng. |
| Coi `.hidden` do CSS là luôn tương đương `hidden` HTML | CSS riêng có thể bị thiếu hoặc xung đột; cây tiếp cận có thể bị ảnh hưởng khác nhau. | Dùng thuộc tính `hidden` cho trạng thái HTML ẩn thật khi thích hợp, quản lý nhất quán với script. |

## 8. Thực hành và tự kiểm tra

**Bài tập:** Tạo trang liệt kê ba tài liệu về HTML: “Liên kết”, “Bảng” và “Biểu mẫu”. Mỗi tài liệu có tiêu đề, đoạn mô tả và liên kết đọc bài. Thiết kế ba mục cùng kiểu chung, một mục có biến thể nổi bật và một nút JavaScript để bật/tắt kiểu hiển thị gọn. Tài liệu và liên kết vẫn phải xuất hiện khi chưa có CSS hay JavaScript; có thể sử dụng đường dẫn minh họa và ghi rõ cần máy chủ cung cấp nội dung tương ứng.

Yêu cầu:

1. Dùng `main`, tiêu đề có cấp hợp lý và mỗi mục là một `article` có tên liên kết mô tả rõ đích.
2. Đặt class chung `.document-card`, class tiêu đề `.document-card__title` và biến thể `.document-card--featured` cho đúng một mục. Thêm văn bản “Đề xuất” ngay trong mục nổi bật.
3. Viết CSS cho class chung và biến thể; thử selector `.document-card.document-card--featured` để kiểm tra class đồng thời trên một phần tử.
4. Đặt class `.document-list--compact` trên vùng cha khi cần hiển thị gọn; dùng `classList.toggle` để bật/tắt và cập nhật `aria-pressed` cho nút điều khiển.
5. Chỉ hiển thị nút khi JavaScript đã gắn xử lý. Kiểm tra khi chặn CSS và khi chặn JavaScript trong Developer Tools.

**Tự đối chiếu:**

- Cả ba tài liệu có dùng chung selector `.document-card` không? Class biến thể có chỉ nằm trên mục được chọn không?
- Nếu đổi thứ tự token trong `class="document-card document-card--featured"`, kết quả CSS có còn đúng không?
- Phân biệt đúng `.document-card.document-card--featured` với `.document-card .document-card--featured` chưa?
- Khi nhấn nút, chỉ class của nhóm cần đổi có thay đổi không, và `aria-pressed` có phản ánh đúng trạng thái không?
- Khi bỏ CSS, nội dung và liên kết còn dễ đọc, dùng được bằng bàn phím không? Khi bỏ JavaScript, nút tăng cường có biến mất mà liên kết vẫn hoạt động không?
- Tên class có mô tả thành phần/trạng thái hay chỉ mô tả màu sắc và vị trí nhất thời?

`class` là cầu nối tiện dụng giữa **cấu trúc HTML**, **CSS** và **thao tác DOM bằng JavaScript**. Hãy đặt tên nhóm rõ ràng, dùng class để tái sử dụng kiểu hoặc lựa chọn phần tử, đồng thời giữ chức năng và ngữ nghĩa thực ở đúng thẻ và thuộc tính HTML. Nhờ vậy, trang vừa dễ bảo trì vừa giữ được trải nghiệm nền tảng khi tài nguyên tải chậm hoặc gặp lỗi.
