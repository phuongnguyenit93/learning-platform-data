# Phân biệt flow content và phrasing content qua trường hợp trình duyệt tự đóng thẻ `p`

**Chương:** Cú pháp và lồng phần tử  
**Học phần:** WEB_HTML

Khi viết HTML, có đoạn mã trông như đã đặt một danh sách, một tiêu đề hoặc một khối `<div>` **bên trong** `<p>`, nhưng mở DevTools lại thấy `<p>` kết thúc **trước** phần tử đó. Đây không phải lỗi hiển thị của CSS. Trình phân tích HTML đã áp dụng quy tắc xây dựng cây DOM để xử lý cách lồng phần tử không hợp lệ.

Bài học giải thích hai **nhóm nội dung (content categories)** quan trọng của HTML: **flow content** và **phrasing content**, lấy hiện tượng trình duyệt tự đóng thẻ `p` làm ví dụ xuyên suốt. Nắm vững quy tắc này giúp bạn viết tài liệu có ngữ nghĩa rõ ràng, hỗ trợ công nghệ tiếp cận, và giữ nội dung hữu ích ngay cả khi CSS, JavaScript hoặc tài nguyên khác tải chậm hoặc bị lỗi.

Sau bài học, bạn có thể:

- Nhận diện những phần tử thường thuộc flow content và phrasing content; hiểu quan hệ giữa hai nhóm.
- Giải thích tại sao `<p>` nhận phần tử như `<strong>` và `<a>` nhưng không chứa `<div>`, `<ul>`, `<h2>`.
- Dự đoán DOM do trình duyệt tạo khi mã nguồn có `<p>` lồng sai, kể cả trường hợp xuất hiện `<p></p>` ngoài ý muốn.
- Kiểm tra DOM thực tế bằng DevTools và chỉnh HTML theo ý nghĩa nội dung.
- Tránh nhầm giữa nhóm nội dung HTML và thuộc tính trình bày CSS như `display: block` hoặc `display: inline`.

## 1. Phân loại nội dung trong HTML là gì?

HTML định nghĩa **mô hình nội dung (content model)** cho từng phần tử: nó cho biết phần tử được phép chứa những loại nội dung con nào. Để mô tả các quy tắc này, HTML tổ chức phần tử và nội dung vào các **nhóm nội dung (content categories)**. Một phần tử có thể thuộc **nhiều nhóm cùng lúc**; các nhóm không phải những hộp loại trừ nhau.

Hai nhóm chúng ta cần phân biệt:

- **Flow content (nội dung theo luồng):** nhóm rộng của phần lớn nội dung được dùng trong phần thân tài liệu, chẳng hạn văn bản, đoạn văn, tiêu đề, danh sách, bảng, biểu mẫu và các vùng nội dung.
- **Phrasing content (nội dung ở mức câu/chữ):** nhóm hẹp hơn, gồm văn bản và phần tử tham gia cấu tạo câu, cụm từ, từ ngữ, liên kết, nội dung nhấn mạnh hoặc thành phần nhỏ nằm trong dòng văn bản.

**Phrasing content là một phần của flow content**, nhưng không phải mọi flow content đều là phrasing content.

```text
Flow content
├── Phrasing content (một nhóm con)
│   ├── Văn bản thuần
│   ├── <span>, <em>, <strong>, <code>
│   ├── <a>, <img>, <br>
│   └── <label>, <input>, <button> ...
└── Flow content không thuộc phrasing content
    ├── <p>, <div>, <section>, <article>
    ├── <h1> ... <h6>, <blockquote>
    └── <ul>, <ol>, <table>, <form> ...
```

Sơ đồ trên minh họa **những trường hợp thường gặp**, không phải danh sách đầy đủ. Ngoài ra, một phần tử có thể có quy tắc riêng chặt hơn nhóm của nó: chẳng hạn `<ul>` chỉ nhận các phần tử con phù hợp như `<li>` và các phần tử hỗ trợ script, chứ không nhận tùy ý mọi flow content; `<button>` không được chứa các thành phần tương tác lồng vào nhau.

### Một bảng so sánh

| Tiêu chí | Flow content | Phrasing content |
| --- | --- | --- |
| Vai trò chính | Bao quát nội dung của tài liệu ở mức rộng | Cấu thành nội dung đoạn văn/câu |
| Quan hệ | Nhóm lớn, có cả phrasing content | Nhóm con của flow content |
| Ví dụ | `<div>`, `<section>`, `<p>`, `<ul>`, `<table>`, `<form>` và các phần tử phrasing | Văn bản, `<span>`, `<em>`, `<strong>`, `<a>`, `<img>`, `<br>` |
| Có thể xuất hiện trong `<p>`? | **Không phải tất cả** | Thông thường có, nếu thỏa các quy tắc riêng của phần tử |
| Có đồng nghĩa với CSS `display: block`? | Không | Không đồng nghĩa với `display: inline` |

Lưu ý: “flow” ở đây là **thuật ngữ của HTML**, không phải `normal flow` trong thuật toán dàn trang CSS. Cũng không nên thay flow/phrasing bằng cặp thuật ngữ “block/inline”: đó là một cách mô tả cách hiển thị trong CSS, không quyết định tính hợp lệ của cách lồng HTML.

## 2. Phần tử `p` có thể chứa gì?

`<p>` biểu diễn **một đoạn văn**. Điểm then chốt nằm ở mô hình nội dung:

> **Nội dung con của phần tử `<p>` phải là phrasing content.**

Ví dụ hợp lệ:

```html
<p>
  Học <strong>HTML đúng ngữ nghĩa</strong> từ ví dụ
  <a href="/bai-hoc">thực tế</a>.
  <br>
  Hãy thử sửa mã và xem kết quả.
</p>
```

Những gì có bên trong:

- Văn bản thường: nội dung câu.
- `<strong>`: nhấn mạnh mức độ quan trọng.
- `<a href="...">`: liên kết điều hướng.
- `<br>`: ngắt dòng trong cùng đoạn văn; **không tạo đoạn văn mới**.

Một ảnh cũng có thể nằm trong đoạn văn nếu phù hợp ngữ nghĩa:

```html
<p>
  Biểu tượng tìm kiếm:
  <img src="/icons/search.svg" alt="Tìm kiếm" width="20" height="20">
</p>
```

`<img>` thuộc phrasing content dù ảnh có thể được trình bày khá lớn. Thuộc tính `alt` giúp truyền đạt thông tin khi ảnh không hiển thị và cho người dùng công nghệ hỗ trợ; nếu ảnh chỉ để trang trí, cân nhắc `alt=""`.

Ngược lại, các ví dụ dưới đây **không hợp lệ về mô hình nội dung**:

```html
<p>
  Danh sách chủ đề:
  <ul>
    <li>HTML</li>
    <li>CSS</li>
  </ul>
</p>
```

```html
<p>
  Giới thiệu khóa học
  <h2>Nội dung chính</h2>
</p>
```

`<ul>` và `<h2>` là flow content nhưng không thuộc phrasing content; chúng không được đặt trong `<p>`. Khi gặp chúng, trình phân tích HTML sẽ xử lý theo quy tắc của nó, có thể đóng đoạn văn trước vị trí người viết dự định.

## 3. Trình duyệt làm gì khi gặp `<p>` chứa `<div>`?

Xét đoạn HTML ngắn, không có khoảng trắng giữa các thẻ để dễ quan sát:

```html
<body><p>Trước<div>Hộp</div>Sau</p></body>
```

Người mới học có thể hình dung cây như sau:

```text
body
└── p
    ├── "Trước"
    ├── div
    │   └── "Hộp"
    └── "Sau"
```

**Đó không phải DOM trình duyệt tạo ra.** Trong tài liệu được phân tích dưới dạng `text/html`, khi thấy thẻ mở `<div>` trong lúc `<p>` đang mở, thuật toán xây dựng cây HTML sẽ **đóng phần tử `p` đang mở** trước khi chèn `<div>`.

Có thể theo dõi các bước:

1. `<body>` tạo phần tử thân tài liệu.
2. `<p>` tạo đoạn văn; văn bản `Trước` nằm trong đoạn đó.
3. `<div>` bắt đầu: trình phân tích phát hiện một `p` còn mở theo phạm vi thích hợp, nên đóng `p` trước, rồi mới tạo `div`.
4. `</div>` kết thúc hộp; văn bản `Sau` trở thành nút văn bản trong `body`, **không thuộc đoạn văn ban đầu**.
5. `</p>` cuối cùng không còn khớp với một `p` đang mở. Trong chế độ phân tích HTML này, đó là lỗi phân tích cú pháp; thuật toán khôi phục bằng cách tạo rồi đóng một `p` rỗng.

DOM về mặt cấu trúc sẽ tương đương:

```html
<body>
  <p>Trước</p>
  <div>Hộp</div>
  Sau
  <p></p>
</body>
```

Và dạng cây:

```text
body
├── p
│   └── "Trước"
├── div
│   └── "Hộp"
├── #text "Sau"
└── p
    └── (rỗng)
```

**Hai điều đáng nhớ:**

- Trình duyệt có khả năng *phục hồi* từ HTML viết sai, nhưng việc phục hồi có thể tạo DOM khác ý định ban đầu.
- Một `</p>` “thừa” trong tình huống này có thể tạo thêm **đoạn văn rỗng**. Vì vậy, không thể dựa vào việc trang “vẫn nhìn được” để kết luận HTML hợp lệ.

Cách sửa đúng phụ thuộc vào ý nghĩa nội dung. Nếu `Hộp` là một khu vực riêng và `Sau` là đoạn văn kế tiếp, hãy viết tách bạch:

```html
<body>
  <p>Trước</p>
  <div>Hộp</div>
  <p>Sau</p>
</body>
```

Khi đó mã nguồn và DOM có cấu trúc phù hợp, không cần trình duyệt sửa lỗi.

### Trường hợp mở một `<p>` khác

Không chỉ `<div>` mới có thể kết thúc đoạn trước. Ví dụ:

```html
<div>
  <p>Đoạn thứ nhất
  <p>Đoạn thứ hai</p>
</div>
```

Khi gặp thẻ mở `<p>` thứ hai, trình phân tích đóng `p` thứ nhất. DOM tương đương:

```html
<div>
  <p>Đoạn thứ nhất</p>
  <p>Đoạn thứ hai</p>
</div>
```

Trong những điều kiện được quy định, **thẻ đóng `</p>` có thể được bỏ qua một cách hợp lệ**. Tuy vậy, nên viết đủ `</p>` trong tài liệu học tập và mã sản phẩm vì dễ đọc, dễ soát lỗi và thuận tiện khi sửa cấu trúc.

Cần phân biệt hai chuyện:

1. **Được phép lược bỏ thẻ đóng** theo cú pháp HTML ở một số vị trí xác định.
2. **Lồng nội dung không được phép vào `p`** khiến trình phân tích phải xử lý lỗi và dựng lại cây.

Hai chuyện có thể cho ra kết quả trông gần giống nhau, nhưng chúng không tương đương về tính hợp lệ và khả năng bảo trì.

## 4. Những thẻ nào thường khiến `p` kết thúc?

Trong chế độ xây dựng cây HTML thông thường ở phần thân tài liệu, một số thẻ mở được xử lý theo cách đóng `p` đang mở trước khi chèn phần tử mới. Các ví dụ tiêu biểu:

| Thẻ bắt đầu xuất hiện khi `p` còn mở | Thuộc nhóm nào trong chủ đề này? | Diễn giải ngắn |
| --- | --- | --- |
| `<div>` | Flow, không phải phrasing | Tạo vùng chứa chung; `p` kết thúc trước `div`. |
| `<section>`, `<article>` | Flow, không phải phrasing | Tạo khu vực nội dung có ngữ nghĩa riêng. |
| `<h2>` (tương tự các cấp tiêu đề khác) | Flow, không phải phrasing | Tiêu đề đứng ngoài đoạn văn đang mở. |
| `<ul>`, `<ol>` | Flow, không phải phrasing | Danh sách đứng ngoài đoạn văn. |
| `<table>` | Flow, không phải phrasing | Bảng đứng ngoài đoạn văn. |
| `<form>` | Flow, không phải phrasing | Biểu mẫu là một phần tử riêng, không đặt trong `p`. |
| `<blockquote>` | Flow, không phải phrasing | Khối trích dẫn không nằm trong đoạn văn. |
| `<hr>` | Flow, không phải phrasing | Ngắt chủ đề, không phải ngắt dòng bên trong `p`. |

Đây là **những ví dụ thường gặp**, không phải toàn bộ thuật toán xử lý thẻ của trình duyệt. Cần phân biệt rõ:

- **Mô hình nội dung** là quy tắc về HTML **đúng ngữ nghĩa và hợp lệ**.
- **Thuật toán HTML parser** mô tả **điều trình duyệt thực sự làm**, kể cả khi nhận tài liệu sai.
- Không nên suy luận rằng mọi thẻ không thuộc phrasing đều được xử lý bằng chính xác một thao tác đóng `p` như nhau ở mọi ngữ cảnh. Trình phân tích HTML có các quy tắc chuyên biệt, đặc biệt trong bảng và một số chế độ phân tích khác.

### So sánh ba trường hợp

**Trường hợp A — hợp lệ, giữ nguyên đoạn:**

```html
<p>Xin chào <em>người học</em>!</p>
```

DOM giữ `<em>` ở trong `<p>`.

**Trường hợp B — hợp lệ, vẫn là một đoạn có ngắt dòng:**

```html
<p>Dòng đầu<br>Dòng sau</p>
```

`<br>` thuộc phrasing content; trình duyệt không đóng `p` tại đây.

**Trường hợp C — lồng sai, đoạn kết thúc sớm:**

```html
<p>Danh sách mục tiêu<ul><li>Học HTML</li></ul></p>
```

Về ý nghĩa, bạn cần hai cấu trúc **anh em**, không phải một danh sách con của đoạn:

```html
<p>Danh sách mục tiêu:</p>
<ul>
  <li>Học HTML</li>
</ul>
```

Đoạn văn có nhiệm vụ dẫn nhập; danh sách có nhiệm vụ biểu diễn nhiều mục cùng cấp.

## 5. Flow/phrasing khác với block/inline trong CSS

Một nhầm lẫn phổ biến là cho rằng phần tử hiện lên thành một khối thì tự động thành flow content không thuộc phrasing, hoặc một phần tử được CSS ép `display: inline` thì có thể đặt trong `<p>`.

Thực tế:

- **HTML content category** quy định nội dung con hợp lệ và hỗ trợ xác định ngữ nghĩa.
- **CSS `display`** điều khiển phần tử tham gia dàn trang như thế nào.
- Thay đổi CSS **không thay đổi** mô hình nội dung HTML và không quay ngược lại để sửa cách HTML parser xây dựng DOM.

Ví dụ một `<span>` được hiển thị như khối:

```html
<style>
  .nhan-manh {
    display: block;
  }
</style>

<p>
  Đoạn văn bắt đầu.
  <span class="nhan-manh">Dòng được trình bày như một khối.</span>
  Đoạn văn tiếp tục.
</p>
```

`<span>` vẫn thuộc phrasing content và vẫn nằm trong `<p>`, dù CSS khiến nó hiển thị trên một dòng riêng theo cơ chế dàn trang.

Ngược lại:

```html
<style>
  .hop-nho {
    display: inline;
  }
</style>

<p>Trước <div class="hop-nho">Hộp</div> Sau</p>
```

Đây vẫn là cấu trúc HTML sai: `<div>` không được phép nằm trong `p`; trình phân tích đóng `p` trước `<div>`. Việc dùng `display: inline` không làm `div` trở thành phrasing content.

Nếu chỉ cần gắn kiểu trình bày cho một cụm từ, dùng `<span>` hoặc phần tử ngữ nghĩa như `<em>`/`<strong>` khi phù hợp. Nếu nội dung thực sự là một vùng độc lập, dùng `<div>`, `<section>` hoặc phần tử cấu trúc thích hợp **ngoài đoạn văn**.

### Đừng chọn thẻ chỉ dựa vào giao diện

Một tiêu đề có thể được CSS làm nhỏ như văn bản thường, nhưng `<h2>` vẫn mang ngữ nghĩa tiêu đề. Một `<strong>` có thể được CSS bỏ chữ đậm, nhưng vẫn mang ngữ nghĩa nhấn mạnh mức độ quan trọng. Cú pháp lồng phần tử và ngữ nghĩa HTML cần được quyết định từ vai trò của nội dung, rồi mới đến CSS.

## 6. Nhiều phần tử có giới hạn riêng: đừng chỉ nhìn nhóm

Phân biệt flow content và phrasing content là bước khởi đầu, chưa đủ để quyết định mọi cách lồng.

### `<div>` thường nhận flow content

```html
<div class="the-bai-hoc">
  <h2>Nội dung bài học</h2>
  <p>Đọc ví dụ rồi thực hành.</p>
  <ul>
    <li>Nhận diện phần tử</li>
    <li>Kiểm tra DOM</li>
  </ul>
</div>
```

`<div>` có mô hình nội dung cho phép flow content, vì thế có thể chứa tiêu đề, đoạn văn và danh sách. Nhưng `div` không tự mang ngữ nghĩa riêng; khi có phần tử như `<article>`, `<section>`, `<nav>`, `<main>` phù hợp với ý nghĩa, nên ưu tiên phần tử đó.

### `<ul>` không nhận bất kỳ flow content nào trực tiếp

```html
<!-- Sai mô hình nội dung của ul -->
<ul>
  <p>Học thuộc tính</p>
</ul>
```

```html
<!-- Đúng -->
<ul>
  <li><p>Học thuộc tính</p></li>
</ul>
```

`<ul>` là flow content, nhưng các phần tử con hợp lệ của nó chủ yếu là `<li>` (cùng các phần tử hỗ trợ script được cho phép). Trong mỗi `<li>`, có thể chứa flow content thích hợp, bao gồm `<p>`.

### `<a>` có mô hình nội dung phụ thuộc ngữ cảnh

`<a>` có mô hình nội dung **transparent**, nghĩa là các phần tử con thường phải đáp ứng quy tắc của ngữ cảnh mà liên kết xuất hiện, cùng một số hạn chế riêng (ví dụ không lồng liên kết `<a>` khác vào trong). Vì vậy, không nên kết luận “mọi liên kết đều chỉ chứa chữ” hoặc “liên kết chứa phần tử nào cũng được”.

Trong đoạn văn, liên kết văn bản là cách viết rõ ràng:

```html
<p>Đọc <a href="/huong-dan">hướng dẫn sử dụng</a> để bắt đầu.</p>
```

Nếu muốn cả một thẻ nội dung độc lập có thể nhấp, hãy tổ chức cấu trúc ở vị trí cho phép:

```html
<article>
  <a href="/khoa-hoc/html">
    <h2>HTML cơ bản</h2>
    <p>Luyện đọc và viết tài liệu đúng ngữ nghĩa.</p>
  </a>
</article>
```

Tránh lồng các phần tử tương tác khác vào liên kết theo cách bị cấm hoặc gây khó sử dụng bằng bàn phím.

## 7. Xem DOM thực tế thay vì chỉ nhìn mã nguồn

Hai góc nhìn cần kiểm tra:

1. **View Page Source / Xem nguồn trang:** hiển thị HTML nguồn được tải về.
2. **DevTools → Elements:** hiển thị DOM đã được trình duyệt phân tích, sửa lỗi cấu trúc nếu cần và có thể tiếp tục bị JavaScript thay đổi.

Hai góc nhìn này **có thể khác nhau**, đặc biệt khi HTML sai cú pháp hoặc JavaScript thay đổi DOM sau khi tải.

Hãy tạo trang thử nghiệm tối giản:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Quan sát trình phân tích HTML</title>
</head>
<body>
  <main>
    <p>Trước<div id="hop">Nội dung hộp</div>Sau</p>
  </main>
</body>
</html>
```

Mở tệp trong trình duyệt, xem DevTools → Elements. Ở vị trí `<main>` bạn sẽ thấy cấu trúc về mặt ý nghĩa tương đương:

```html
<main>
  <p>Trước</p>
  <div id="hop">Nội dung hộp</div>
  Sau
  <p></p>
</main>
```

Bạn cũng có thể dùng Console để đối chiếu:

```js
const main = document.querySelector("main");

console.log(main.innerHTML);
console.log(main.children.length);
console.log([...main.children].map((node) => node.tagName));
```

Với ví dụ trên, `main.children.length` là `3` và các thẻ con là `["P", "DIV", "P"]`. Văn bản `Sau` là một **text node**, không được tính trong `children`; nếu muốn quan sát cả nút văn bản, dùng `main.childNodes`.

```js
console.log(
  [...main.childNodes].map((node) => ({
    nodeType: node.nodeType,
    text: node.textContent.trim()
  }))
);
```

Trong ví dụ có thụt lề, `childNodes` còn gồm một số nút văn bản chỉ chứa khoảng trắng và xuống dòng. Đó là hành vi bình thường; đừng nhầm nút khoảng trắng với phần tử HTML.

**Cách kiểm tra phù hợp:** Đọc mã nguồn, dự đoán cây DOM, mở Elements kiểm tra, sau đó sửa mã HTML và kiểm tra lại. Nếu DOM khác mã nguồn, trước hết xem có lồng phần tử sai hay không, rồi mới điều tra JavaScript.

### Lưu ý khi dùng API DOM

Các API như `element.append(...)` có thể tạo DOM trực tiếp theo cách khác với HTML parser xử lý **chuỗi mã nguồn**. Ví dụ chèn một phần tử bằng JavaScript không nhất thiết kích hoạt đúng quy tắc tự đóng `p` như khi parser đọc thẻ mở `<div>` từ mã nguồn. Bài này nói về **cách phân tích tài liệu HTML `text/html`**, vì vậy hãy thử bằng một tệp `.html` thực sự nếu muốn quan sát hành vi tự đóng.

Tài liệu được phục vụ như XML/XHTML với MIME type XML có cơ chế phân tích khác. Không dùng suy luận của HTML parser để giải thích mọi định dạng có cú pháp thẻ trông tương tự.

## 8. Ảnh hưởng đến ngữ nghĩa, khả năng tiếp cận và khả năng hoạt động khi lỗi

Viết đúng cấu trúc mang ý nghĩa thực tế hơn chuyện trình duyệt “có hiển thị hay không”.

### 8.1. Ngữ nghĩa của đoạn, tiêu đề và danh sách

Xét một đoạn giới thiệu khóa học:

```html
<!-- Viết sai -->
<p>
  Bài học gồm ba nội dung:
  <h2>Chủ đề chính</h2>
  <ul>
    <li>Cấu trúc trang</li>
    <li>Biểu mẫu</li>
  </ul>
</p>
```

Trình duyệt sẽ không giữ `<h2>` và `<ul>` trong `<p>` như người viết hình dung. Cách tổ chức dễ hiểu hơn:

```html
<section aria-labelledby="chu-de">
  <h2 id="chu-de">Chủ đề chính</h2>
  <p>Bài học gồm hai nội dung:</p>
  <ul>
    <li>Cấu trúc trang</li>
    <li>Biểu mẫu</li>
  </ul>
</section>
```

Ở đây:

- `<section>` nhóm nội dung thành một vùng có chủ đề; `aria-labelledby` liên kết vùng với tiêu đề.
- `<h2>` là tiêu đề, hỗ trợ người dùng điều hướng theo các mức heading.
- `<p>` chứa lời dẫn nhập.
- `<ul>` cùng `<li>` truyền đạt cấu trúc danh sách.

Lưu ý ví dụ sửa cũng chỉnh số lượng thành **hai** để nội dung khớp dữ liệu thực tế; việc chọn đúng thẻ không thay thế việc viết nội dung chính xác.

### 8.2. Biểu mẫu là một cấu trúc riêng

Đừng nhét cả biểu mẫu vào đoạn văn:

```html
<!-- Sai -->
<p>
  Đăng ký nhận tin:
  <form action="/dang-ky" method="post">
    <input type="email" name="email">
    <button type="submit">Đăng ký</button>
  </form>
</p>
```

Hãy tách phần mô tả, nhãn và biểu mẫu:

```html
<section aria-labelledby="dang-ky-title">
  <h2 id="dang-ky-title">Đăng ký nhận tin</h2>
  <p>Nhập email để nhận bài học mới.</p>

  <form action="/dang-ky" method="post">
    <label for="email">Địa chỉ email</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required
    >
    <button type="submit">Đăng ký</button>
  </form>
</section>
```

Cấu trúc này rõ ràng khi chưa có CSS. Trường email có nhãn đi kèm; nút gửi có `type` cụ thể. Đường dẫn `/dang-ky` chỉ là ví dụ và cần máy chủ xử lý để biểu mẫu gửi dữ liệu thành công.

### 8.3. Nội dung vẫn hữu ích khi tài nguyên tải chậm

Một trang dựa vào HTML có cấu trúc chuẩn vẫn thể hiện được đoạn văn, tiêu đề, danh sách và liên kết khi CSS hoặc JavaScript chưa tải. Trình duyệt sẽ tạo DOM từ HTML trước hoặc trong khi tải những tài nguyên liên quan. Nếu đoạn văn bị đóng ngoài ý muốn, CSS và JavaScript có thể chọn nhầm phần tử, còn các công cụ tiếp cận có thể diễn giải cấu trúc khác với thiết kế ban đầu.

Nên:

- Đặt nội dung quan trọng trong các phần tử HTML phù hợp ngay từ nguồn.
- Dùng `<a href="...">` cho liên kết, `<button>` cho thao tác và nhãn `<label>` cho ô nhập.
- Dùng `alt` đúng chức năng cho ảnh, để thông tin vẫn có cách truyền đạt khác khi ảnh lỗi.
- Kiểm tra thứ tự đọc, cấu trúc heading và danh sách khi **tắt CSS** hoặc khi JavaScript chưa chạy.

**Không nên** chỉ sửa bằng CSS để các phần tử “trông giống như được lồng đúng”. CSS không thể thay đổi quy tắc HTML parser đã dùng để dựng cây.

## 9. Các lỗi dễ gặp khi viết và cách sửa

| Mã dễ mắc lỗi | Vấn đề thực sự | Cách xử lý |
| --- | --- | --- |
| `<p>Văn bản<div>Hộp</div></p>` | `div` không thuộc phrasing; `p` đóng trước `div`, `</p>` có thể tạo `p` rỗng. | Đặt `div` cùng cấp với `p`; nếu cần văn bản sau, tạo `p` mới. |
| `<p>Mục tiêu<ul>...</ul></p>` | Danh sách không được làm con của đoạn văn. | Đóng đoạn dẫn nhập trước `<ul>`. |
| `<p>Tên mục<h2>Tiêu đề</h2></p>` | Tiêu đề không phải phrasing content. | Dùng `<h2>` ngoài đoạn văn. |
| `<p>Đầu<hr>Cuối</p>` | `<hr>` ngắt chủ đề, không phải ký tự xuống dòng. | Tách `<p>Đầu</p><hr><p>Cuối</p>`. |
| `<p>Đầu<br>Cuối</p>` | **Không sai** nếu thật sự muốn ngắt dòng trong cùng đoạn. | Giữ nếu hợp ngữ nghĩa; tạo hai `<p>` nếu là hai đoạn. |
| `<p>Đầu<span>Giữa</span>Cuối</p>` | **Hợp lệ**: `span` là phrasing content. | Không cần sửa. |
| `<p>Đầu<div style="display:inline">Giữa</div>Cuối</p>` | CSS không thay đổi mô hình nội dung. | Chọn `span` nếu là một cụm trong đoạn; dùng `div` ngoài `p` nếu là vùng riêng. |
| `<ul><p>Mục</p></ul>` | `ul` cần cấu trúc mục danh sách đúng. | `<ul><li><p>Mục</p></li></ul>`. |

Khi thấy các biểu hiện sau, hãy kiểm tra cấu trúc DOM trước:

- CSS chọn `p > div` nhưng không có phần tử nào khớp.
- Script chạy `document.querySelector("p").querySelector("ul")` trả về `null`.
- Có thêm đoạn văn rỗng không xuất hiện rõ ràng trong mã nguồn.
- Một phần văn bản được hiển thị ngoài vùng dự kiến.
- Công nghệ hỗ trợ đọc danh sách/tiêu đề tách khỏi lời giới thiệu theo cách bất ngờ.

Đừng dùng các biểu thức CSS hoặc JavaScript để “vá” một DOM vốn không phản ánh cấu trúc mong muốn. Hãy sửa HTML nguồn trước.

## 10. Bài thực hành

### Bài 1 — Phân loại

Với mỗi mục bên dưới, xác định nó **có** phải phrasing content không và có thể trực tiếp xuất hiện trong `<p>` khi dùng đúng chức năng không:

1. Văn bản thường.
2. `<strong>`.
3. `<img>`.
4. `<section>`.
5. `<ul>`.
6. `<br>`.
7. `<h3>`.
8. `<a href="/tai-lieu">Tài liệu</a>`.

Sau đó giải thích tại sao không thể chỉ dùng thuộc tính CSS `display` để trả lời.

### Bài 2 — Dự đoán cây DOM

Cho đoạn HTML sau, được phân tích dưới dạng `text/html`:

```html
<body><p>A<div>B</div>C</p></body>
```

Hãy viết ra các phần tử con trực tiếp của `body` theo thứ tự, xác định vị trí của văn bản `C` và giải thích có xuất hiện `p` rỗng không. Sau đó sửa nguồn để có hai đoạn văn bao quanh một vùng `div`.

### Bài 3 — Sửa tài liệu ngắn

Mã nguồn:

```html
<main>
  <p>
    Học ba nội dung:
    <h2>Nhập môn web</h2>
    <ul>
      <li>HTML</li>
      <li>CSS</li>
      <li>JavaScript</li>
    </ul>
  </p>
</main>
```

Yêu cầu:

- Biến tiêu đề thành một phần tử tiêu đề thích hợp trong `main`.
- Đặt lời dẫn nhập trong một đoạn văn riêng.
- Giữ danh sách ba mục.
- Không dùng CSS để sửa cấu trúc.

### Bài 4 — Đọc code và quyết định có sửa không

Hai trường hợp:

```html
<p>Chú ý: <span class="noi-bat">Dữ liệu đã lưu.</span></p>
```

```html
<p>Chú ý: <div class="noi-bat">Dữ liệu đã lưu.</div></p>
```

Nếu `.noi-bat { display: block; }`, đoạn nào vẫn hợp lệ theo mô hình nội dung của `p`? Bạn sẽ chọn thẻ nào khi nội dung “Dữ liệu đã lưu” chỉ là một phần của câu?

---

## 11. Đáp án tự đối chiếu

### Đáp án bài 1

| Mục | Phrasing content? | Nằm trực tiếp trong `p`? |
| --- | --- | --- |
| Văn bản thường | Có | Có |
| `<strong>` | Có | Có |
| `<img>` | Có | Có |
| `<section>` | Không | Không |
| `<ul>` | Không | Không |
| `<br>` | Có | Có |
| `<h3>` | Không | Không |
| `<a href="...">` | Có | Có, nếu các quy tắc lồng liên kết được thỏa mãn |

`display` chỉ mô tả cách trình bày, không chuyển phần tử giữa các nhóm nội dung HTML.

### Đáp án bài 2

Các **phần tử** con trực tiếp của `body` lần lượt là `p`, `div`, `p` rỗng. Văn bản `C` nằm trong một nút văn bản con trực tiếp của `body`, giữa `div` và `p` rỗng:

```html
<body>
  <p>A</p>
  <div>B</div>
  C
  <p></p>
</body>
```

Cách viết đúng theo mục tiêu có hai đoạn văn:

```html
<body>
  <p>A</p>
  <div>B</div>
  <p>C</p>
</body>
```

### Đáp án bài 3

```html
<main>
  <h2>Nhập môn web</h2>
  <p>Học ba nội dung:</p>
  <ul>
    <li>HTML</li>
    <li>CSS</li>
    <li>JavaScript</li>
  </ul>
</main>
```

Lời dẫn nhập, tiêu đề và danh sách là ba phần tử anh em; `p` chỉ chứa nội dung thuộc phrasing content. Trong tài liệu thực tế, chọn cấp tiêu đề (`h1`, `h2`, ...) theo hệ thống heading của trang, không chỉ theo kích cỡ chữ mong muốn.

### Đáp án bài 4

**Trường hợp dùng `<span>` hợp lệ**, kể cả khi CSS khiến nó hiển thị dạng khối. `<div>` không được nằm trong `<p>`, nên trường hợp thứ hai sẽ bị trình phân tích đóng `p` trước `div`. Khi “Dữ liệu đã lưu” chỉ là một cụm từ trong câu, chọn `<span>` nếu cần móc CSS; có thể bỏ `<span>` nếu không cần định dạng hay đánh dấu thêm.

---

## 12. Ghi nhớ và quy trình tự kiểm tra

Khi viết mã HTML có cấu trúc lồng nhau, hãy dùng trình tự sau:

1. **Xác định ý nghĩa nội dung:** đoạn văn, tiêu đề, danh sách, vùng độc lập hay điều khiển.
2. **Xem mô hình nội dung của phần tử cha:** với `p`, các phần tử con phải là phrasing content.
3. **Đừng suy từ CSS:** `block` và `inline` không quyết định lồng HTML hợp lệ.
4. **Viết rõ các thẻ đóng:** nhất là `</p>`, để mã dễ hiểu và tránh lỗi nối tiếp.
5. **So sánh mã nguồn với DOM:** nếu thấy phần tử di chuyển ra ngoài đoạn hoặc `p` rỗng xuất hiện, kiểm tra thẻ bắt đầu không hợp lệ bên trong `p`.
6. **Thử khi tài nguyên chậm/lỗi:** cấu trúc nội dung chính, liên kết, nhãn biểu mẫu và mô tả ảnh vẫn cần dễ hiểu, dễ sử dụng.

Điểm mấu chốt: **flow content là nhóm rộng; phrasing content là nhóm con; `<p>` chỉ nhận phrasing content làm nội dung con.** Trình duyệt có thể tự đóng `p` khi gặp thẻ mở như `<div>` hoặc `<ul>`, nhưng khả năng sửa lỗi của trình duyệt không thay thế việc viết HTML đúng ngữ nghĩa và đúng mô hình nội dung.
