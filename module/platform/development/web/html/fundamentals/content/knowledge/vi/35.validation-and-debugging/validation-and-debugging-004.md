# So sánh mã nguồn với DOM sau sửa lỗi hoặc chạy script

Trong chương **Kiểm tra và gỡ lỗi** của **WEB_HTML**, hai người cùng xem một trang có thể thấy hai đoạn “HTML” khác nhau. Người thứ nhất mở **View Page Source** và thấy một hàng `<tr>` ngay dưới `<table>`. Người thứ hai mở **Elements** trong DevTools và thấy trình duyệt đã chèn `<tbody>` ở giữa. Nếu có JavaScript, người thứ ba lại thấy hàng đã bị thay bằng danh sách kết quả mới. Cả ba đang xem cùng một trang, nhưng **không cùng tầng biểu diễn và không cùng thời điểm**.

Để gỡ lỗi chính xác, cần phân biệt:

- **HTML nguồn/HTTP response**: chuỗi ký tự server gửi đến trình duyệt.
- **DOM sau khi HTML parser dựng cây**: các đối tượng `Document`, `Element`, `Text`... được tạo theo thuật toán phân tích HTML, có thể không giống cấu trúc mà người viết tưởng tượng.
- **DOM hiện hành sau JavaScript**: cây DOM ở một thời điểm cụ thể, có thể đã được script, framework, công cụ mở rộng trình duyệt hoặc thao tác DevTools sửa đổi.

Bài học hướng dẫn cách tìm **bằng chứng của mỗi tầng**, so sánh **cây và quan hệ cha–con**, xác định parser tự đóng thẻ/thêm phần tử so với script thêm/xóa/di chuyển nút, đọc thuộc tính và trạng thái biểu mẫu đúng cách, rồi ghi báo cáo lỗi có thể tái hiện. Các ví dụ chú trọng HTML **đúng ngữ nghĩa, dễ tiếp cận** và vẫn hữu ích khi JavaScript chậm hoặc không hoạt động.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt *source HTML*, *parsed DOM*, *live DOM* và *DOM serialization*, không coi các chuỗi trông giống markup là cùng một nguồn dữ liệu.
2. Xem đúng **HTTP response** bằng DevTools → Network → Document → Response và hiểu giới hạn của **View Page Source**.
3. Giải thích một số quy tắc **error recovery** của HTML parser, ví dụ `<p>` tự kết thúc trước `<div>`, `<tbody>` được tạo ngầm, nội dung đặt sai trong bảng bị chuyển vị trí.
4. Phân biệt lỗi lồng thẻ với **thẻ đóng có thể lược bỏ hợp lệ** và khác biệt do serializer.
5. Quan sát JavaScript sửa DOM bằng `textContent`, `append()`, `replaceChildren()`, `setAttribute()` và `innerHTML`.
6. Phân biệt **attribute** trong markup với **property/trạng thái hiện hành** như `input.value`, `checked`, `defaultValue`, focus và listener.
7. Dùng `DOMParser.parseFromString(..., "text/html")` với **fixture tĩnh, tin cậy** để cô lập hành vi parser.
8. Dùng `document.readyState`, `DOMContentLoaded`, script `defer`, `async` và thời điểm script thực thi để tìm lúc cây thay đổi.
9. Dùng `MutationObserver` để ghi nhận một số thay đổi **sau khi đã đăng ký**, biết điều nó không thấy.
10. Tạo bản chụp cây DOM mang tính cấu trúc thay vì chỉ so sánh chuỗi `outerHTML` hoặc ảnh chụp màn hình.
11. Chẩn đoán và báo cáo lỗi parser, hydration, script bất đồng bộ, CSS hoặc dữ liệu server/client với bằng chứng đúng tầng.
12. Kiểm tra nhãn, heading, bảng, thứ tự focus và dữ liệu nhập sau khi cây DOM thay đổi.

## 2. Bốn dạng biểu diễn của “HTML”

Sơ đồ tổng quan:

```text
Mẫu/template + dữ liệu trên server
                   |
                   v
[1] HTTP response body: chuỗi HTML nguồn
                   |
                   v
HTML tokenizer + tree builder của browser
        (có quy tắc sửa/khôi phục)
                   |
                   v
[2] Parsed DOM: cây nút sau HTML parser
                   |
          +--------+---------+
          |                  |
          v                  v
      Script chưa chạy    JavaScript chạy, framework hydrate,
                          extension can thiệp hoặc DevTools sửa
                             |
                             v
                   [3] Live DOM hiện hành
                             |
                             v
               outerHTML / innerHTML / XMLSerializer...
                             |
                             v
                   [4] Chuỗi serialize từ DOM
```

| Dạng | Câu hỏi được trả lời | Công cụ quan sát |
|---|---|---|
| **Source HTML** | Server gửi **chuỗi HTML nào**? | Network → Document → Response, tải source từ server. |
| **Parsed DOM** | Browser tạo **cây nào trước script ứng dụng**? | Tắt JS/tạm dừng script; DOMParser với fixture tương đương. |
| **Live DOM** | **Hiện tại** người dùng/browser đang tương tác với những Node nào? | Elements, `document.querySelector()`, `childNodes`, `parentElement`. |
| **Serialized DOM** | Nếu viết **cây hiện tại** ra chuỗi, trình duyệt tạo markup như thế nào? | `outerHTML`, `innerHTML`, `XMLSerializer` trong ngữ cảnh phù hợp. |

**Không suy từ chuỗi serialize ngược ra HTTP response gốc.** Khi parser thêm một `tbody` hoặc đóng `p`, `outerHTML` của DOM sau parse có thể trông như source **đã được sửa**, nhưng tệp trên server chưa hề thay đổi.

### 2.1. Mỗi tầng có thể sinh ra “khác biệt” hợp lý

Ví dụ server gửi:

```html
<table id="scores">
  <tr><th>Chủ đề</th><td>HTML</td></tr>
</table>
```

Browser có thể parse thành:

```text
table#scores
└── tbody
    └── tr
        ├── th
        └── td
```

Sau đó script chạy:

```js
document.querySelector("#scores tbody").append(
  document.createElement("tr")
);
```

Live DOM giờ có **hai hàng** (hàng thứ hai rỗng). Nếu chỉ xem Elements **sau khi script chạy**, bạn sẽ không biết hàng thứ hai đến từ script nào, trừ khi đã ghi bằng chứng hoặc tái hiện có kiểm soát.

### 2.2. Mục tiêu gỡ lỗi không phải “làm source giống Elements từng byte”

HTML cho phép lược bỏ một số thẻ đóng, serializer có thể thêm thẻ tường minh, biểu diễn escape khác hoặc chuẩn hóa một số chi tiết. Điều cần xác minh là:

- **Quan hệ cha–con** có đúng không?
- **Thứ tự các nút có ý nghĩa** có đúng không?
- **Ngữ nghĩa HTML và accessibility** có đúng không?
- **Hành vi JS** có sửa đúng nút và không làm mất state không?
- Nếu có SSR/hydration, **cây lần render client đầu** có tương thích với parsed DOM không?

So sánh source và DOM có ích để tìm lỗi, nhưng **khác biệt không tự động đồng nghĩa lỗi**.

## 3. Lấy HTML nguồn đáng tin từ Network, không chỉ nhìn Elements

### 3.1. Quy trình trong Developer Tools

1. Mở trang cần điều tra trong trình duyệt mục tiêu.
2. Mở DevTools → **Network** trước khi tải lại.
3. Tải lại trang; chọn request loại **Document** của URL tài liệu chính.
4. Mở **Headers** để xác định URL, redirect, status, loại nội dung và những thông tin liên quan.
5. Mở **Response** để xem **HTML body của response** mà browser nhận.
6. Tìm vùng markup chứa ID/class/text liên quan vấn đề.
7. Lưu trích đoạn **không chứa token/cookie/dữ liệu cá nhân** làm bằng chứng.
8. Chuyển sang **Elements** và đối chiếu cấu trúc thực tế ở thời điểm điều tra.

**Network → Response** thường là nơi tốt nhất để xem body **của đúng request đang tái hiện**. Các view hiển thị có thể định dạng/giải mã nội dung cho việc đọc; không nên coi toàn bộ ký tự bạn nhìn thấy là bản sao byte-for-byte của luồng mạng nén.

### 3.2. View Page Source có ích, nhưng có giới hạn

View Page Source thường hiển thị **markup nguồn** hơn là DOM hiện hành; nó không phản ánh các nút mà JS đã tạo sau đó. Tuy nhiên:

- Tùy trình duyệt/cách mở, thao tác View Source có thể dựa vào cache hoặc thực hiện một request riêng.
- Với trang có cá nhân hóa, session, streaming, redirect, thử nghiệm A/B hoặc dữ liệu thay đổi, response của lần xem source **không nhất thiết giống response của lần hiển thị ban đầu**.
- Nguồn HTML từ server có thể khác tệp template trong repository vì server đã render dữ liệu, escape, chèn CSP nonce hoặc do CDN sửa response.
- Nếu ứng dụng client-rendered chỉ trả một phần tử gốc rỗng, source đó không chứa những nút do JS tạo sau.

Vì vậy, để điều tra một lần tái hiện cụ thể, **ưu tiên body của Document request trong Network** hơn việc so sánh một lần View Source không xác định request.

### 3.3. Elements là cây DOM đang sống

Ví dụ với:

```html
<div id="output">
  <p>Đang tải…</p>
</div>
```

Script cập nhật:

```js
const output = document.getElementById("output");
const paragraph = document.createElement("p");
paragraph.textContent = "Đã tải 3 kết quả.";
output.replaceChildren(paragraph);
```

Network → Response vẫn cho thấy `Đang tải…`, còn Elements hiển thị `Đã tải 3 kết quả.`.

**Kết luận đúng:** script đã thay DOM **trên client**; không có bằng chứng server đã sửa response. Nếu tải lại khi tắt JS, bạn có thể thấy nội dung nguồn vẫn hiển thị.

### 3.4. Sources không đồng nghĩa HTML response

Tab **Sources** có thể hiển thị các file JS/CSS, document hoặc source map tùy công cụ. Với bundler, mã trong Sources có thể là bản phát triển, source map hoặc tệp được biến đổi. Khi hỏi **“server trả HTML gì?”**, hãy xác minh **Network → Document → Response** trước.

## 4. Browser parser có thể tự sửa cây HTML

HTML parser sử dụng các quy tắc đọc token và dựng cây DOM. Khi gặp cấu trúc không phù hợp, nó không chỉ “chuyển từng cặp thẻ thành nút” theo suy nghĩ của người viết. Đặc biệt, parser có thể:

- Kết thúc phần tử trước thẻ đóng được viết.
- Tạo phần tử trung gian không có thẻ mở tường minh trong source.
- Bỏ qua hoặc xử lý đặc biệt token trong ngữ cảnh.
- Chuyển nút ra vị trí khác theo thuật toán áp dụng cho bảng.
- Tạo cấu trúc `html`, `head`, `body` theo ngữ cảnh khi source lược bỏ thẻ hợp lệ.

Đây là **quy tắc xác định theo chuẩn HTML**, không phải browser ngẫu nhiên đoán đúng ý tác giả. Tuy nhiên, parser không phải công cụ “sửa mọi markup sai” để cây cuối chắc chắn có đúng ngữ nghĩa.

### 4.1. Ví dụ: `p` không bọc `div`

Source cố ý lồng sai:

```html
<main id="case-p">
  <p>Phần mở <div class="box">Nội dung khối</div></p>
</main>
```

Người viết có thể tưởng cây là:

```text
main#case-p
└── p
    ├── "Phần mở"
    └── div.box
        └── "Nội dung khối"
```

Nhưng `p` dùng cho **đoạn văn**, không chứa `div` theo mô hình nội dung HTML. Trong quá trình parse chuỗi HTML, thẻ `<div>` làm parser kết thúc `p` đang mở. Khi parser gặp `</p>` còn lại trong ví dụ đơn giản, nó có thể tạo thêm một `p` rỗng.

DOM tương đương về cấu trúc:

```html
<main id="case-p">
  <p>Phần mở </p>
  <div class="box">Nội dung khối</div>
  <p></p>
</main>
```

Mục tiêu quan sát là **`div.box.parentElement` không còn là `p`**. Khoảng trắng giữa các nút text có thể khác ví dụ và không nên dùng để suy luận chính.

**Sửa bằng markup đúng ý nghĩa:**

```html
<main>
  <div class="intro">
    <p>Phần mở</p>
    <div class="box">Nội dung khối</div>
  </div>
</main>
```

Nếu thật sự muốn cùng một đoạn văn, dùng các phần tử phù hợp như `strong` hoặc `span`, chứ không dùng `div` trong `p`.

### 4.2. Ví dụ: browser tự tạo `tbody`

Source:

```html
<table id="lesson-table">
  <tr>
    <th>Chủ đề</th>
    <td>HTML</td>
  </tr>
</table>
```

Sau HTML parsing, cây thường có:

```text
table#lesson-table
└── tbody
    └── tr
        ├── th
        └── td
```

Điều cần phân biệt:

- `tr` trong source trông như **con trực tiếp** của table.
- DOM được parser tạo có thể có **`tbody`** chèn giữa.
- **Không phải mọi trường hợp lược bỏ thẻ `tbody` là HTML không hợp lệ**: HTML có quy tắc cho phép lược bỏ một số thẻ trong ngữ cảnh phù hợp.
- Khi code JS hoặc framework cần **cấu trúc cha–con chính xác**, viết `tbody` tường minh giúp dễ đối chiếu hơn.

Phiên bản rõ ràng và dễ tiếp cận:

```html
<table>
  <caption>Danh sách bài học</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>45 phút</td>
    </tr>
  </tbody>
</table>
```

`caption`, `th` và `scope` giúp hiểu quan hệ dữ liệu; chúng không chỉ tồn tại để “làm DOM giống source”.

### 4.3. Ví dụ: nội dung sai chỗ trong bảng được chuyển vị trí

Source cố ý sai:

```html
<section id="case-table">
  <table>
    <div class="note">Ghi chú</div>
    <tr><td>A</td></tr>
  </table>
</section>
```

Khi parse tài liệu HTML, thuật toán **foster parenting** đối với nội dung không phù hợp trong bảng có thể đặt `div.note` ra trước `table`:

```html
<section id="case-table">
  <div class="note">Ghi chú</div>
  <table>
    <tbody>
      <tr><td>A</td></tr>
    </tbody>
  </table>
</section>
```

Có hai khác biệt quan hệ cha–con: ghi chú bị chuyển ra ngoài bảng và `tbody` có thể được tạo. **Không sửa bằng CSS để “đẩy ghi chú về vị trí trông đúng”**; cần viết markup hợp lệ:

```html
<section aria-labelledby="report-title">
  <h2 id="report-title">Thống kê bài học</h2>
  <p>Ghi chú: dữ liệu chỉ là ví dụ.</p>
  <table>
    <caption>Danh sách chủ đề</caption>
    <tbody>
      <tr><td>A</td></tr>
    </tbody>
  </table>
</section>
```

### 4.4. Không phải mọi khác biệt đều là error recovery

HTML có nhiều **thẻ đóng có thể lược bỏ** trong ngữ cảnh cho phép:

```html
<ul>
  <li>HTML
  <li>CSS
</ul>
```

Sau parse thường là hai `li` sibling, không phải li thứ hai nằm trong li thứ nhất. Việc serializer hiển thị `</li>` tường minh **không chứng minh source đã sai**.

Ngoài ra, `html`, `head`, `body` cũng có những quy tắc cho phép lược bỏ tag trong điều kiện nhất định. Tuy vậy, khi viết tài liệu giảng dạy và debug, **khai báo rõ cấu trúc quan trọng** thường giúp người đọc dễ hiểu hơn.

### 4.5. HTML không được parse như XML

`<div/>` trong tài liệu `text/html` **không tự đóng div** như tác giả quen XML có thể nghĩ. Ngược lại, phần tử void như `img` và `br` có quy tắc riêng.

```html
<!-- Dễ gây hiểu nhầm trong text/html -->
<div class="card"/>
<p>Nội dung sau thẻ div</p>
```

Trong một số cấu trúc, `p` có thể bị đặt **bên trong div đang mở**, vì slash trên `div` không biến nó thành void element.

Viết tường minh:

```html
<div class="card"></div>
<p>Nội dung sau div</p>
```

Đừng dùng parser XML để dự đoán cách browser parse một **HTML document `text/html`**. XML có quy tắc well-formedness khác.

## 5. So sánh bằng `DOMParser` với ví dụ tĩnh

`DOMParser.parseFromString()` cho phép biến một chuỗi HTML thành một **`Document` riêng** để kiểm tra cấu trúc parser. Không cần cài framework để thấy các quy tắc ở mục 4.

### 5.1. Thử `p` bị đóng và `tbody` được tạo

Dán vào Console của một trang thử (không chứa thông tin nhạy cảm):

```js
const fixtures = [
  {
    name: "p chứa div",
    html: '<main id="fixture"><p>Trước<div>Khối</div></p></main>'
  },
  {
    name: "tr trực tiếp trong table",
    html: '<main id="fixture"><table><tr><td>A</td></tr></table></main>'
  },
  {
    name: "div đặt sai trong table",
    html: '<main id="fixture"><table><div>Ghi chú</div><tr><td>A</td></tr></table></main>'
  }
];

for (const item of fixtures) {
  const doc = new DOMParser().parseFromString(
    item.html,
    "text/html"
  );

  const root = doc.getElementById("fixture");
  console.log(item.name);
  console.log("Nguồn:", item.html);
  console.log("DOM sau parse:", root.outerHTML);
}
```

Kỳ vọng:

- `p` không còn là cha của `div`.
- `tr` sẽ nằm trong `tbody` do parser tạo.
- `div` đặt sai trong `table` được di chuyển ra vị trí thích hợp (ví dụ đơn giản: trước table).

Các kết quả `outerHTML` là **chuỗi từ DOM sau parse**, không phải sao chép nguyên văn source.

### 5.2. Kiểm tra quan hệ cha–con bằng DOM API

```js
const doc = new DOMParser().parseFromString(
  '<table id="x"><tr><td>A</td></tr></table>',
  "text/html"
);

const table = doc.querySelector("#x");
const row = table.querySelector("tr");

console.log(table.firstElementChild.tagName); // "TBODY"
console.log(row.parentElement.tagName);        // "TBODY"
console.log(table.children.length);            // 1
```

`tagName` trên phần tử HTML trong HTML document thường trả tên dạng chữ hoa như `TBODY`. Nếu code kiểm tra thuộc tính `tagName`, hãy dùng cách so sánh phù hợp; không coi chữ hoa trong Console là một “lỗi đổi tên thẻ”.

### 5.3. `DOMParser` không phải bộ lọc bảo mật

`parseFromString(html, "text/html")` tạo document tách biệt với DOM sống và script trong document kết quả không chạy như script bình thường. Tuy vậy, một số tài nguyên như ảnh/iframe có thể vẫn được tải tùy nội dung và môi trường, và đưa những nút đã parse sang DOM sống **có thể kích hoạt các hành vi nguy hiểm**.

Do đó:

- Dùng **fixture tĩnh do bạn kiểm soát** trong bài học này.
- Không lấy HTML người dùng nhập rồi đưa vào DOM sống mà chưa có quy trình bảo vệ phù hợp.
- Khi cần hiển thị source để debug, dùng `textContent` thay vì `innerHTML`.
- Không coi việc parse vào document riêng là tương đương **sanitize**.

### 5.4. Document parsing và fragment parsing có ngữ cảnh

`DOMParser.parseFromString(..., "text/html")` parse **một tài liệu**. Trong khi đó, gán `element.innerHTML` parse **HTML fragment trong ngữ cảnh của phần tử đích**. Kết quả không phải lúc nào cũng giống nhau, đặc biệt với `table`, `tbody`, `tr`, `select` và các phần tử đặc biệt.

Ví dụ:

```js
const table = document.createElement("table");
table.innerHTML = "<tr><td>A</td></tr>";

console.log(table.firstElementChild?.tagName);
// "TBODY" trong HTML fragment parsing thích hợp với table.
```

Nếu bạn thử `'<tr>...'` trong một `div.innerHTML`, parser có thể không tạo cấu trúc hàng như khi `tr` nằm trong table. **Ngữ cảnh parse là một phần dữ liệu thử.**

## 6. DOM do JavaScript tạo có thể khác DOM từ HTML parser

Một phát hiện quan trọng: **DOM API có thể đặt các Node theo cách mà HTML parser từ chuỗi sẽ không tạo ra**.

### 6.1. Tạo `p > div` bằng API

```js
const p = document.createElement("p");
const div = document.createElement("div");
div.textContent = "Khối được thêm bằng API";

p.append(div);
console.log(div.parentElement === p); // true
console.log(p.outerHTML);
```

DOM API tạo `p` chứa `div`. Điều này vẫn **trái mô hình nội dung HTML** của đoạn văn, nhưng `append()` không chạy thuật toán parser cho một chuỗi HTML có thẻ mở/đóng.

Nếu bạn lấy `p.outerHTML` rồi **parse lại thành HTML**:

```js
const reparsed = new DOMParser().parseFromString(
  p.outerHTML,
  "text/html"
);

console.log(reparsed.body.innerHTML);
// Parser có thể tách div khỏi p.
```

Đây là bằng chứng vì sao:

- “Cây do JS tạo” không nhất thiết là cây “HTML source được parser tạo”.
- Serialize → parse lại **không bảo đảm giữ nguyên mọi quan hệ sai content model**.
- SSR/hydration có thể gặp cấu trúc lệch ngay cả khi server/client dùng cấu trúc component tương tự.

**Giải pháp:** sửa markup/cấu trúc component cho đúng HTML, không chỉ thêm code “nắn” DOM sau khi tải.

### 6.2. Bốn kiểu cập nhật cần phân biệt

```html
<section aria-labelledby="message-heading">
  <h2 id="message-heading">Thông báo</h2>
  <p id="message">Đang chờ cập nhật.</p>
  <ul id="items">
    <li>HTML</li>
  </ul>
</section>
```

**Đổi text của phần tử hiện có:**

```js
document.getElementById("message").textContent =
  "Có nội dung mới.";
```

**Thêm phần tử:**

```js
const li = document.createElement("li");
li.textContent = "Biểu mẫu";
document.getElementById("items").append(li);
```

**Thay danh sách con:**

```js
const list = document.getElementById("items");
const fragment = document.createDocumentFragment();

for (const title of ["HTML ngữ nghĩa", "Biểu mẫu HTML"]) {
  const li = document.createElement("li");
  li.textContent = title;
  fragment.append(li);
}

list.replaceChildren(fragment);
```

**Đổi thuộc tính:**

```js
document.getElementById("message").setAttribute(
  "data-state",
  "updated"
);
```

Một cái đổi text, một cái thêm node, một cái thay node con, một cái đổi attribute. Nếu chỉ so sánh ảnh chụp giao diện, có thể không phân biệt được chúng. Khi gỡ lỗi, cần chọn **đúng loại khác biệt**.

### 6.3. `innerHTML` và `replaceChildren()` không tự giữ state

```js
const host = document.createElement("div");
host.innerHTML = '<input id="person" value="A">';

const oldInput = host.querySelector("input");
oldInput.value = "Người dùng nhập B";

host.innerHTML = '<input id="person" value="A">';

const newInput = host.querySelector("input");

console.log(oldInput === newInput); // false
console.log(newInput.value);        // "A"
```

Thay toàn bộ fragment có thể làm mất **focus, caret, listener trực tiếp và giá trị hiện hành** của những Node bị thay. Việc một phần tử mới trùng `id` **không biến nó thành cùng đối tượng**.

Để giữ khả năng tiếp cận và dữ liệu:

- Ưu tiên giữ các điều khiển đang nhận focus và cập nhật vùng bên cạnh.
- Giữ `label`/`id`/`aria-describedby` đồng bộ.
- Không dùng `innerHTML` với dữ liệu không tin cậy.
- Nếu buộc phải thay, quản lý state/focus/selection có chủ đích và kiểm thử thực tế.

## 7. So sánh thuộc tính HTML với property/trạng thái DOM

Khi bạn nhìn `<input value="Ban đầu">` ở nguồn, đừng tự kết luận đó là giá trị người dùng **đang nhìn thấy** sau khi họ đã nhập.

### 7.1. `value` attribute khác `input.value` property

```html
<label for="name">Họ và tên</label>
<input id="name" name="fullName" value="Nguyễn An">
```

Người dùng hoặc script thay giá trị:

```js
const input = document.getElementById("name");
input.value = "Nguyễn Bình";

console.log(input.value);                 // "Nguyễn Bình"
console.log(input.defaultValue);          // "Nguyễn An"
console.log(input.getAttribute("value")); // "Nguyễn An"
console.log(input.outerHTML);             // Có thể vẫn chứa value="Nguyễn An"
```

Kết quả `outerHTML` **không phải bản sao đầy đủ của trạng thái form**. Nếu bạn copy HTML từ Elements và mở ở tab khác, giá trị đang nhập có thể không được bảo toàn.

### 7.2. Checkbox/radio và select

```html
<input id="news" name="news" type="checkbox" checked>
<label for="news">Nhận bản tin</label>

<label for="course">Khóa học</label>
<select id="course" name="course">
  <option value="html">HTML</option>
  <option value="css">CSS</option>
</select>
```

```js
const checkbox = document.getElementById("news");
const select = document.getElementById("course");

checkbox.checked = false;
select.value = "css";

console.log(checkbox.checked);        // false
console.log(checkbox.defaultChecked); // true
console.log(select.value);            // "css"
```

Trong source, `checked` là trạng thái mặc định. Trong DOM đang sống, `checkbox.checked` mô tả trạng thái hiện hành. Với select, giá trị chọn hiện hành có thể khác trạng thái `selected` mặc định trong markup.

### 7.3. Textarea, caret và selection

```html
<label for="note">Ghi chú</label>
<textarea id="note" name="note">Bản nháp ban đầu</textarea>
```

```js
const note = document.getElementById("note");
note.value = "Bản nháp đã sửa";

console.log(note.value);
console.log(note.defaultValue);
console.log(note.selectionStart);
console.log(note.selectionEnd);
```

`value` là nội dung hiện hành. `selectionStart`/`selectionEnd` mô tả vị trí chọn/caret với textarea và input văn bản hỗ trợ. HTML source/serializer **không lưu đầy đủ caret hay focus**.

### 7.4. Những thứ `outerHTML` không hiển thị đầy đủ

| Trạng thái | Có chắc đọc được từ `outerHTML` không? | Nơi quan sát thích hợp |
|---|---|---|
| Text và markup con | Có thể thấy ở dạng serialize, nhưng không phải byte source. | `outerHTML`, `textContent`. |
| Giá trị input người dùng vừa sửa | **Không**. | `input.value`. |
| Checkbox đang tick hay không | **Không mặc nhiên**. | `input.checked`. |
| Phần tử đang focus | **Không**. | `document.activeElement`. |
| Vị trí caret/selection | **Không**. | Selection APIs phù hợp. |
| Listener gắn bằng `addEventListener()` | **Không**. | Event Listeners pane/breakpoints, code và công cụ debug. |
| State trong framework/store | **Không**. | Công cụ debug framework/state nếu có. |
| Shadow DOM bên trong host | **Không được phản ánh đầy đủ theo cách serialize DOM thông thường**. | Shadow root/DevTools, các API serializing chuyên biệt nếu hỗ trợ. |
| HTTP response headers | **Không**. | Network → Headers. |

Không lấy `outerHTML` như một phương án backup trạng thái ứng dụng.

## 8. Khác biệt do chuỗi serialize: escape, whitespace và loại nút

### 8.1. HTML source, DOM text và chuỗi serialize có thể khác cú pháp

Source:

```html
<p id="welcome">Chào &amp; học HTML</p>
```

Browser có thể cho:

```js
const p = document.getElementById("welcome");

console.log(p.textContent); // "Chào & học HTML"
console.log(p.outerHTML);   // <p id="welcome">Chào &amp; học HTML</p>
```

`&amp;` là **character reference** trong HTML source; text node chứa ký tự `&`. Serializer lại escape khi cần để sinh markup. Đây không phải một sự thay đổi do JavaScript.

### 8.2. `children` và `childNodes` khác nhau

```html
<ul id="topics">
  <li>HTML</li>
  <li>CSS</li>
</ul>
```

```js
const list = document.getElementById("topics");

console.log(list.children.length);   // 2 (hai phần tử li)
console.log(list.childNodes.length);  // Có thể > 2 vì text nodes khoảng trắng
```

- `children` chỉ gồm **Element** children.
- `childNodes` gồm cả `Text`, `Comment` và các loại Node khác.

Khoảng trắng xuống dòng trong source có thể tạo text nodes. Khi tìm lỗi “số child node khác”, hãy xác định API đang đếm **element children** hay **mọi node**.

### 8.3. `textContent`, `innerText`, `innerHTML`

| API | Mục đích chính | Bẫy thường gặp |
|---|---|---|
| `textContent` | Lấy/đặt text của Node và hậu duệ theo quy tắc DOM. | Bao gồm text không hiển thị vì CSS trong một số trường hợp; đặt vào phần tử chứa nhiều con sẽ xóa/thay các con. |
| `innerText` | Text có nhận thức nhất định về render/layout. | Phụ thuộc kiểu hiển thị; có thể kích hoạt công việc layout, không tương đương raw source. |
| `innerHTML` | Serialize/parse HTML fragment là con của element. | Đọc trả chuỗi DOM, ghi sẽ parse HTML, có nguy cơ XSS nếu không tin cậy. |
| `outerHTML` | Serialize element và các con. | Không chứa đầy đủ live state, event listener và HTTP source. |

Nếu UI “không hiện” một dòng, đừng lập tức kết luận dòng không có trong DOM: nó có thể bị `hidden`, `display:none`, ở ngoài viewport, nằm trong `template` hoặc chưa được CSS/JS chuyển sang trạng thái hiển thị.

### 8.4. Comments và các nút đặc biệt

```html
<section id="example">
  <!-- Khu vực kết quả -->
  <p>Chào HTML</p>
</section>
```

`childNodes` có thể bao gồm nút Comment; `children` chỉ tính `p`. Một số framework cũng dùng comment nodes làm marker nội bộ, nên khi so sánh DOM phục vụ hydration cần quan sát **đúng loại node**.

Không xóa bừa mọi comment hoặc whitespace node nếu framework có cơ chế phụ thuộc vào chúng.

## 9. Thời điểm: DOM sau parser không giống DOM sau tải script

**Elements cho thấy DOM hiện tại**, còn script có thể chạy ở các thời điểm khác nhau.

### 9.1. `document.readyState` và các sự kiện

```js
console.log(document.readyState);
// "loading", "interactive" hoặc "complete" tùy thời điểm
```

- `loading`: HTML document còn đang được parse.
- `interactive`: tài liệu đã được parse, nhưng chưa nhất thiết mọi script/tài nguyên theo giai đoạn tiếp theo hoàn tất.
- `complete`: tài liệu và các tài nguyên thuộc điều kiện hoàn tất tải đã tới trạng thái hoàn chỉnh.

Sự kiện `DOMContentLoaded` xảy ra sau khi tài liệu đã parse xong và những **script deferred và module theo đường tải thông thường** đã tải/chạy theo quy tắc; **không cần chờ mọi ảnh, iframe và script async**. Sự kiện `load` là mốc khác, muộn hơn trong nhiều trang. Cần nhớ những chi tiết về stylesheet cũng có thể ảnh hưởng thứ tự chạy deferred script.

Không kết luận “DOMContentLoaded nghĩa là mọi script bất đồng bộ sẽ không sửa DOM nữa”. Một callback `fetch()`, timer, click hoặc framework update hoàn toàn có thể làm DOM đổi **sau** mốc đó.

### 9.2. Bảng thời điểm script phổ biến

| Loại script | Đặc điểm đáng chú ý | Tác động khi debug |
|---|---|---|
| `<script src="x.js"></script>` classic không `async/defer` | Thường chặn tiến trình parse ở vị trí xuất hiện trong HTML để tải/thực thi theo quy tắc. | Có thể sửa DOM **trong khi document còn đang parse**, nên không phải mọi “khác nguồn” đều xuất hiện sau DOMContentLoaded. |
| `<script defer src="x.js"></script>` | Thực thi sau khi HTML parse xong theo thứ tự phù hợp; trước DOMContentLoaded. | Quan sát DOM vào DOMContentLoaded có thể **đã chứa thay đổi do defer**. |
| `<script async src="x.js"></script>` | Khi tải sẵn có thể thực thi độc lập với thứ tự script khác. | Kết quả phụ thuộc timing, cần ghi lại thứ tự request/execute. |
| `<script type="module" src="x.js"></script>` | Module scripts thông thường có hành vi deferred theo mô hình module, ngoại trừ các yếu tố như `async`. | DOMContentLoaded có thể xảy ra sau công việc module theo quy tắc; cần xét graph và async logic. |
| Dynamic import, `fetch()`, timer, sự kiện người dùng | Chạy/cập nhật ở những thời điểm riêng. | Có thể sửa DOM **sau load** hoặc sau nhiều giây. |
| SSR + hydration | Browser parse HTML server trước; client áp logic hydrate về sau. | Cần so parsed DOM với **cây client đầu tiên**, không chỉ source hay DOM sau phục hồi. |

### 9.3. Ghi nhận timing có mục đích

```js
function logStage(stage) {
  const root = document.getElementById("app");

  console.log({
    stage,
    readyState: document.readyState,
    html: root?.outerHTML
  });
}

logStage("Lúc chạy script");

document.addEventListener("DOMContentLoaded", () => {
  logStage("DOMContentLoaded");
});

window.addEventListener("load", () => {
  logStage("load");
});
```

**Lưu ý:** nếu code chạy sau khi một sự kiện đã xảy ra, listener thêm muộn sẽ **không được gọi lại** cho lần sự kiện trước. Mẫu khi đăng ký muộn:

```js
function afterDOMReady() {
  console.log("DOM đã sẵn sàng để truy vấn.");
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", afterDOMReady, {
    once: true
  });
} else {
  afterDOMReady();
}
```

Mẫu trên giúp chạy code **khi DOM đã parse xong**, không phải snapshot toàn bộ thay đổi từ trước khi parser chạy.

## 10. Theo dõi DOM biến đổi bằng `MutationObserver`

`MutationObserver` giúp quan sát những thao tác làm thay đổi cây DOM hoặc thuộc tính trong **phạm vi được đăng ký**. Nó ghi nhận mutation **sau khi chúng diễn ra**, thường chuyển callback theo cơ chế microtask.

### 10.1. Ví dụ theo dõi thêm/xóa và đổi text

```js
const list = document.getElementById("results-list");

const observer = new MutationObserver(records => {
  for (const record of records) {
    if (record.type === "childList") {
      console.log("Thêm:", record.addedNodes.length);
      console.log("Xóa:", record.removedNodes.length);
    }

    if (record.type === "characterData") {
      console.log("Text node đổi:", record.target.textContent);
    }

    if (record.type === "attributes") {
      console.log("Thuộc tính đổi:", record.attributeName);
    }
  }
});

observer.observe(list, {
  childList: true,
  subtree: true,
  characterData: true,
  attributes: true,
  attributeFilter: ["aria-busy", "hidden", "data-state"]
});

// Khi đã kết thúc việc debug:
// observer.disconnect();
```

Nếu script gọi `list.replaceChildren(...)`, observer có thể ghi nhận các Node bị xóa/thêm. Nếu nó sửa một thuộc tính theo filter, bạn sẽ nhận mutation record cho thuộc tính đó. Cần đăng ký **trước khi mutation xảy ra**, không thể dùng observer khởi tạo muộn để xem lại mọi thay đổi từ lúc tải trang.

### 10.2. Observer **không** thay thế input, focus hoặc state debugger

| Điều xảy ra | MutationObserver tự nhận ra? | Cách quan sát phù hợp |
|---|---|---|
| Thêm/xóa element | Có, nếu `childList` đúng vùng. | MutationObserver. |
| Đổi `aria-invalid` attribute | Có, nếu quan sát attributes/filter phù hợp. | MutationObserver. |
| Thay text node hoặc thay các text children | Có thể, tùy `characterData`/`childList`. | Cấu hình observer phù hợp. |
| Người dùng gõ vào input làm `input.value` đổi | **Không chắc**; không nhất thiết đổi HTML attribute. | `input`/`change` event và đọc property. |
| Script gán `input.value = "..."` | Không mặc nhiên phát input event hay attribute mutation. | Ghi nhận trong chính code cập nhật state. |
| Focus chuyển từ button sang input | Không phải DOM mutation bắt buộc. | `focusin`, `document.activeElement`. |
| Event listener được đăng ký | Không xuất hiện như mutation của DOM. | Debugger/Event Listeners pane, source code. |
| CSS thay đổi layout do media query | Không nhất thiết có DOM mutation. | Computed styles, Layout/Rendering panel. |
| Nội dung thay trong Shadow DOM | Không tự vượt mọi shadow root. | Quan sát shadow root phù hợp nếu truy cập được. |

Không đặt observer trên toàn `document.documentElement` với mọi mutation và log dài ở production nếu không có mục đích rõ ràng. Có thể tạo chi phí hiệu năng và quá nhiều dữ liệu chẩn đoán.

### 10.3. Phát hiện script nào sửa DOM bằng debugger

Để tìm **dòng JS thực sự gây thay đổi**, nhiều DevTools có tính năng tương tự:

1. Chọn phần tử trong Elements.
2. Mở menu chuột phải → **Break on** → *subtree modifications*, *attribute modifications* hoặc *node removal* (tên tùy trình duyệt).
3. Thực hiện lại thao tác gây lỗi.
4. Debugger tạm dừng tại mã tương ứng nếu thay đổi được bắt qua breakpoint.
5. Xem **call stack**, mã gọi và giá trị biến liên quan.
6. Ghi lại component/function tạo mutation; phân biệt với browser parser chạy trước đó.

Nếu DOM bị parser sửa **trước khi JS chạy**, breakpoint gắn trong Elements sau tải không thể quay ngược thời gian để cho thấy một dòng JS không tồn tại. Khi đó dùng **tắt JS/DOMParser fixture** để chứng minh cơ chế parser.

## 11. Những nguồn gây khác biệt ngoài parser và JavaScript của bạn

Một so sánh đúng phải cân nhắc nhiều tác nhân:

| Nguồn khác biệt | Dấu hiệu gợi ý | Cách tách nguyên nhân |
|---|---|---|
| **HTML parser** | `tbody` ngầm định, `p` đóng trước `div`, foster parenting. | Tắt JS, DOMParser fixture, chuẩn HTML. |
| **Code ứng dụng** | Nút được tạo/thay sau click/fetch/timeout. | MutationObserver, DOM breakpoints, call stack. |
| **SSR/hydration** | Server markup và client tree đầu khác nhau; cảnh báo hydration. | Network Response → DOM trước hydration → client render ban đầu. |
| **Browser extension** | Cây khác chỉ ở một profile/browser có extension. | Thử profile sạch/ẩn danh theo chính sách tổ chức, đối chiếu extension. |
| **A/B test, CDN/proxy/server render** | Source khác giữa hai lần request hoặc user. | Ghi URL, headers, response, session đã ẩn danh, thời điểm. |
| **CSS** | Phần tử có trong DOM nhưng ẩn/di chuyển/không hiển thị. | Computed styles, `getComputedStyle()`, layout. |
| **DOM serializer** | Thêm thẻ đóng, escape `&amp;`, chuẩn hóa text/attribute. | So cấu trúc Node, tránh diff byte thuần. |
| **Shadow DOM/slot** | Light DOM và phần được hiển thị qua slot không trùng trực giác. | Inspect shadow root/slot distribution, composed tree. |
| **Nội dung `template`** | Markup trong `template.content` không hiện như con hiển thị thông thường. | Kiểm tra `template.content` riêng. |

### 11.1. CSS không cần sửa DOM để thay giao diện

```html
<p id="notice" hidden>Nội dung đã có từ đầu.</p>
```

Người dùng không nhìn thấy `p` vì `hidden`, nhưng `p` vẫn có trong source và DOM. Tương tự, `display:none`, `visibility:hidden`, responsive CSS hoặc nội dung bị che ngoài viewport có thể gây “biến mất” mà **không hề xóa node**.

Cần kiểm tra **Elements và Computed**, không suy từ screenshot.

### 11.2. Shadow DOM và slot cần phân biệt cây

Trong Web Components, shadow root và light DOM là các cây có quan hệ riêng. Nội dung được phân phối qua `<slot>` có thể **hiển thị tại một vị trí mà không trở thành con DOM trực tiếp của slot** theo cách code dùng `parentElement` nghĩ tới.

Các API thông thường như `element.outerHTML` của host **không nhất thiết bao gồm shadow tree**. DevTools có thể hiển thị shadow root riêng; trong môi trường có API serialization mở rộng/Declarative Shadow DOM, cần hiểu quy tắc tương ứng thay vì khẳng định mọi `outerHTML` luôn “chụp toàn bộ trang”.

### 11.3. `template` không render trực tiếp các nút bên trong

```html
<template id="row-template">
  <tr><td>Bài học mới</td></tr>
</template>
```

Nội dung template nằm trong `template.content`, một `DocumentFragment` riêng; nó không phải một hàng đang hiển thị trong bảng. Chỉ khi ứng dụng clone/chèn đúng ngữ cảnh vào bảng, hàng mới trở thành phần của DOM hiển thị. Nếu tìm `tr` trong Elements mà không thấy nó ở bảng, kiểm tra **có phải nó vẫn ở trong template** hay không.

## 12. So sánh cây nút, không chỉ so sánh chuỗi

Khi gỡ lỗi, việc chụp `outerHTML` là hữu ích nhưng chưa đủ. Hai vấn đề khác nhau có thể cần hai phép đo khác nhau: **quan hệ cha–con** để phát hiện parser đổi cây và **danh tính Node** để phát hiện script đã xóa rồi tạo lại một điều khiển.

### 12.1. In cây DOM dạng thụt lề

```js
function describeDOM(node, indent = "") {
  let label;

  if (node.nodeType === Node.ELEMENT_NODE) {
    label = node.tagName.toLowerCase();
    if (node.id) label += "#" + node.id;
  } else if (node.nodeType === Node.TEXT_NODE) {
    label = "#text " + JSON.stringify(node.textContent);
  } else if (node.nodeType === Node.COMMENT_NODE) {
    label = "#comment " + JSON.stringify(node.textContent);
  } else {
    label = "#node(" + node.nodeType + ")";
  }

  const lines = [indent + label];

  for (const child of node.childNodes) {
    lines.push(describeDOM(child, indent + "  "));
  }

  return lines.join("\n");
}

const root = document.querySelector("#app");
if (root) console.log(describeDOM(root));
```

Hàm này in cả `Text` và `Comment`, vì vậy bạn thấy rõ khoảng trắng và comment marker không có trong `children`. Chỉ áp dụng cho một **vùng DOM nhỏ** trong khi debug để tránh log lớn và dữ liệu nhạy cảm.

### 12.2. Kiểm tra cha trực tiếp và số nút

```js
const table = document.querySelector("#lesson-table");
const row = table?.querySelector("tr");

console.log("Cha của tr:", row?.parentElement?.tagName);
console.log("Con đầu table:", table?.firstElementChild?.tagName);
console.log("Số element children:", table?.children.length);
console.log("Số child nodes:", table?.childNodes.length);
```

Nếu `row.parentElement.tagName` là `"TBODY"`, bạn có bằng chứng cấu trúc cụ thể. Nếu số `childNodes` lớn hơn `children`, đó có thể do whitespace/comment node, không phải browser tự thêm element.

### 12.3. Kiểm tra một Node có bị thay không

```js
// Chạy lần 1 trước hành động làm giao diện thay đổi:
const oldSearch = document.getElementById("search");

// Sau khi người dùng thực hiện hành động và app cập nhật:
const newSearch = document.getElementById("search");
console.log(oldSearch === newSearch);
```

- `true`: vẫn là **cùng object Node**; text/attribute/state có thể đã đổi.
- `false`: Node đã bị thay, hoặc một lần truy vấn không tìm thấy nó. Cần kiểm tra focus, dữ liệu nhập và listener.

Phép thử chỉ có ý nghĩa nếu bạn **làm đúng hành động cập nhật giữa hai lần lấy reference**. ID giống nhau không có nghĩa Node giống nhau.

### 12.4. Snapshot không phải bản lưu mọi state

`document.documentElement.outerHTML` có thể chứa dữ liệu riêng tư trong markup nhưng **không lưu đầy đủ** value người dùng đã thay, event listener, focus, caret, scroll hoặc state framework. Khi chia sẻ bug report, chỉ lấy vùng nhỏ, thay token/session/email thật bằng dữ liệu giả và không dán toàn bộ DOM có thông tin nhạy cảm vào ticket.

## 13. Thí nghiệm hoàn chỉnh: parser và script trong cùng một trang

Lưu ví dụ sau thành **`dom-compare.html`** và mở bằng trình duyệt hiện đại. Nó có hai phần:

1. Dùng **chuỗi HTML fixture tĩnh** với `DOMParser` để xem parser đổi cây.
2. Dùng nút bấm để **thay DOM danh sách thật** trên trang, rồi dùng `MutationObserver` ghi nhận thay đổi.

Phần lớn văn bản và một danh sách có sẵn ngay trong HTML, nên khi JavaScript bị tắt, người học **vẫn đọc được nguyên tắc và danh sách ban đầu**. Chỉ các báo cáo so sánh tự động và nút cập nhật nâng cao không hoạt động.

**Quan trọng:** chuỗi fixture trong JS **không phải HTTP response của toàn trang**; nó là một đầu vào parse có thể kiểm soát. Muốn xem HTML source thực của trang, mở Network → Document → Response.

### 13.1. File HTML tự chạy

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Thí nghiệm so sánh HTML và DOM</title>
  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      margin: 0;
      color: #1d2b3b;
      background: #fff;
    }

    main {
      max-width: 54rem;
      margin-inline: auto;
      padding: 1rem;
    }

    section {
      margin-block: 1.5rem;
    }

    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      border: 1px solid #a0a9b4;
      background: #f6f8fa;
      padding: 0.75rem;
    }

    button {
      font: inherit;
      padding: 0.6rem 0.85rem;
    }

    button:focus-visible,
    a:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>HTML nguồn, DOM parser và DOM sau script</h1>

    <p>
      Browser có thể đóng p trước div và tạo tbody
      khi phân tích hàng tr trong table.
      JavaScript có thể thay DOM mà không sửa
      HTTP response ban đầu.
    </p>

    <section aria-labelledby="parser-heading">
      <h2 id="parser-heading">Thử HTML parser</h2>

      <h3>Chuỗi fixture gốc</h3>
      <pre id="source-out">
        Kết quả xuất hiện khi JavaScript chạy.
      </pre>

      <h3>DOM sau khi parse rồi serialize</h3>
      <pre id="parsed-out">
        Kết quả xuất hiện khi JavaScript chạy.
      </pre>

      <h3>Quan hệ cha–con đã đo</h3>
      <pre id="relations-out">Chưa đo cây.</pre>
    </section>

    <section aria-labelledby="dynamic-heading">
      <h2 id="dynamic-heading">Thử script thay DOM</h2>

      <p>
        Danh sách này đã có trong HTML nguồn.
        Nếu JavaScript không chạy, nội dung
        và thứ tự vẫn đọc được.
      </p>

      <button id="update" type="button" hidden>
        Thay nội dung danh sách
      </button>

      <ul id="live-list">
        <li>HTML cơ bản</li>
        <li>Liên kết</li>
      </ul>

      <h3>Snapshot danh sách</h3>
      <pre id="live-out">Danh sách gốc đang hiển thị.</pre>

      <h3>Observer đã ghi nhận</h3>
      <pre id="observer-out">Chưa có thay đổi sau đăng ký.</pre>
    </section>

    <p id="status" role="status">
      Nội dung HTML cơ bản đã sẵn sàng.
    </p>
  </main>

  <script>
    // Dữ liệu thử tĩnh, không lấy từ người dùng.
    const source =
      '<main id="fixture">' +
      '<p>Giới thiệu<div id="box">Khối</div></p>' +
      '<table><tr><td>A</td></tr></table>' +
      '</main>';

    const doc = new DOMParser().parseFromString(
      source,
      "text/html"
    );

    const fixture = doc.getElementById("fixture");
    const box = doc.getElementById("box");
    const row = doc.querySelector("tr");

    document.getElementById("source-out").textContent =
      source;

    document.getElementById("parsed-out").textContent =
      fixture.outerHTML;

    document.getElementById("relations-out").textContent =
      "Cha của div: " + box.parentElement.tagName +
      "\nCha của tr: " + row.parentElement.tagName;

    const list = document.getElementById("live-list");
    const update = document.getElementById("update");
    const status = document.getElementById("status");
    const liveOut = document.getElementById("live-out");
    const observerOut =
      document.getElementById("observer-out");

    // Chuỗi serialize từ DOM hiện tại, không phải HTTP source.
    const initialSnapshot = list.outerHTML;

    liveOut.textContent =
      "Trước cập nhật:\n" + initialSnapshot;

    const observer = new MutationObserver(records => {
      const changes = records.filter(
        record => record.type === "childList"
      );

      const added = changes.reduce(
        (sum, record) => sum + record.addedNodes.length,
        0
      );

      const removed = changes.reduce(
        (sum, record) => sum + record.removedNodes.length,
        0
      );

      observerOut.textContent =
        "Bản ghi childList: " + changes.length +
        "\nThêm nút: " + added +
        "\nXóa nút: " + removed;
    });

    observer.observe(list, {
      childList: true,
      subtree: true
    });

    update.addEventListener("click", () => {
      const fragment = document.createDocumentFragment();

      for (const title of ["HTML ngữ nghĩa", "Biểu mẫu"]) {
        const li = document.createElement("li");
        li.textContent = title;
        fragment.append(li);
      }

      // Ul giữ danh tính, những li là Node mới.
      list.replaceChildren(fragment);

      liveOut.textContent =
        "Trước cập nhật:\n" + initialSnapshot +
        "\n\nSau cập nhật:\n" + list.outerHTML;

      status.textContent =
        "Danh sách đã được JavaScript thay đổi.";
    });

    // Chỉ hiển thị nút khi handler đã được đăng ký.
    update.hidden = false;
  </script>
</body>
</html>
```

### 13.2. Dự đoán kết quả

| Quan sát | Dự đoán |
|---|---|
| Fixture chứa `p` và `div` lồng sai | `div#box` có cha là `MAIN` trong ví dụ. |
| Fixture chứa `table > tr` trong source | Cha của `tr` là `TBODY` sau parse. |
| Danh sách trong tài liệu thật | Ban đầu gồm “HTML cơ bản” và “Liên kết”. |
| Nhấn nút cập nhật | Danh sách hiển thị “HTML ngữ nghĩa” và “Biểu mẫu”. |
| MutationObserver được đăng ký trước click | Có bản ghi về nút được thay trong list. |
| Không JavaScript | Nội dung mô tả và danh sách gốc vẫn đọc được; nút cập nhật ẩn. |

**Phân biệt:** những dòng “DOM đã parse” trong bảng thứ nhất đến từ `DOMParser` đối với **fixture tĩnh**; còn các `li` trong bảng thứ hai thuộc **live DOM của tài liệu chính**.

### 13.3. Dùng `textContent` để hiển thị source an toàn

```js
document.getElementById("parsed-out").textContent =
  fixture.outerHTML;
```

`textContent` hiển thị ký tự `<`/`>` như văn bản. Nếu đặt chuỗi vào `innerHTML` của khối kết quả, browser sẽ lại **parse thành các phần tử**, làm thay đổi chính cây mà bạn đang cố quan sát. Với nguồn không tin cậy, cách gán `innerHTML` còn gây rủi ro XSS.

### 13.4. Observer không phải “máy quay lịch sử”

Observer chỉ nhận thay đổi sau `observe()`, trong phạm vi được chọn. Nó không cho biết parser đã làm gì **trước khi đoạn JS khởi tạo**. Callback thường được chuyển theo microtask, nên số bản ghi có thể được gom. Không viết khẳng định “mọi trình duyệt luôn trả đúng một record” nếu ứng dụng có thể làm nhiều thao tác.

Khi không cần debug tiếp, có thể gọi `observer.disconnect()`. Trong file demo, observer được giữ suốt phiên để xem các lần bấm tiếp theo.

### 13.5. Mở trang qua HTTP khi cần xem response

Dùng local HTTP server nếu cần kiểm tra tab Network. Ví dụ **lệnh người học tự chạy** trong thư mục chứa HTML (nếu có Python):

```bash
python -m http.server 8000
```

Mở `http://localhost:8000/dom-compare.html`, rồi so Document Response với Elements. Bài thực hành này **không bắt buộc mạng Internet hoặc CDN**. Nếu chỉ mở `file://`, bạn vẫn có thể quan sát DOM parser/JS cơ bản, nhưng việc điều tra request/headers sẽ khác trang HTTP thực.

## 14. Quy trình chẩn đoán source khác DOM

### Bước 1 — Định nghĩa triệu chứng

Không ghi chung chung “HTML sai”. Hãy xác định:

- Khác **loại thẻ**, số nút, thứ tự, cha–con hay nội dung text?
- Có mất **focus, giá trị input, aria-describedby** hoặc event listener không?
- Khác ngay khi tải hay chỉ sau click/fetch/timeout/chuyển route?
- Một trang có HTML server-rendered hay hoàn toàn client-rendered?
- Có xảy ra trong môi trường tắt JS hoặc profile sạch không?

### Bước 2 — Lấy đúng HTTP response

Network → Document → Response để xem HTML server thực gửi cho **lần tái hiện**. Ghi status, URL và redirect, nhưng khử cookie, token và dữ liệu cá nhân trước khi chia sẻ. Đừng chỉ dùng template gốc, vì server/CDN có thể đã render/thay đổi dữ liệu.

### Bước 3 — Quan sát live DOM

Trong Elements và Console, xác định `parentElement`, `children`, `childNodes`, `outerHTML`, `input.value` và `document.activeElement` tùy lỗi. Nếu phần tử có trong DOM nhưng không hiện, kiểm tra **Computed styles** và `hidden`.

### Bước 4 — Cô lập parser

Tắt JS và tải lại **khi response có HTML SSR/static cần quan sát**, hoặc dùng `DOMParser` với fixture tĩnh trong ngữ cảnh thích hợp. Nếu DOM đã khác source **trước JS**, kiểm tra quy tắc parser. Nếu chỉ khác khi JS chạy, chuyển sang bước 5.

**Lưu ý:** với trang client-only, tắt JS có thể làm toàn bộ giao diện biến mất; cần xây fixture hoặc dùng breakpoint thích hợp, không kết luận từ trang rỗng.

### Bước 5 — Theo dõi code sửa Node

- Đăng ký MutationObserver trước sự kiện cần xem.
- Hoặc chọn node trong Elements → Break on → subtree/attribute/node removal tùy DevTools.
- Thực hiện lại hành động.
- Xem call stack và function thực sự sửa DOM.
- Với input/link/nút bị thay, giữ reference cũ và kiểm tra `oldNode === newNode`.
- Nếu thay sau phản hồi mạng, kiểm tra dữ liệu và thứ tự response.

### Bước 6 — Kiểm tra các tác nhân khác

- CSS ẩn node nhưng không xóa node.
- Browser extension chèn hoặc sửa markup.
- Thay đổi dữ liệu do A/B test, locale/timezone, cookie hoặc CDN.
- React/Vue/SSR hydration sửa DOM sau parser.
- Shadow DOM/slot/template khiến bạn đang xem sai cây.
- Script bị CSP/network chặn nên **không chạy** và không có mutation dự kiến.

Không sửa nhiều biến cùng lúc; tạo phép thử tối thiểu để từng giả thuyết có thể bác bỏ.

### Bước 7 — Sửa ở tầng gây lỗi

| Nguyên nhân | Hướng sửa |
|---|---|
| `p` chứa `div`, table lồng sai | Sửa **HTML/template** đúng mô hình nội dung. |
| Script thay cả form chỉ để đổi status | Giữ input/form; sửa **vùng nhỏ nhất**. |
| Lệch dữ liệu SSR/client | Đồng bộ dữ liệu ban đầu; xử lý cập nhật sau hydration theo framework. |
| CSS làm nội dung biến mất | Sửa visibility/layout, không tạo thêm Node vô cớ. |
| Extension hoặc CDN can thiệp | Tái hiện trong môi trường kiểm soát; xử lý đúng nguồn. |
| API response cũ ghi đè mới | Kiểm tra thứ tự request và chỉ áp phản hồi còn hợp lệ. |

### Bước 8 — Kiểm thử người dùng, không chỉ Console

Sau sửa:

1. Kiểm tra source và DOM theo mục tiêu.
2. Kiểm tra Tab/Shift+Tab, Enter/Space, chỉ báo focus.
3. Kiểm tra label, heading, table caption và thông báo lỗi.
4. Xác nhận input không mất giá trị khi cập nhật.
5. Thử khi JS tải chậm hoặc không chạy, nếu phù hợp kiến trúc.
6. Lặp lại trong browser/framework mục tiêu.

## 15. SSR/hydration: cần so sánh ba cây, không chỉ hai chuỗi

SSR thường tạo chuỗi HTML trên server, browser parse thành DOM trước khi client chạy hydration:

```text
Server render -> HTML source
                   |
                   v
              Parsed DOM
                   |
         Client tree lần đầu
                   |
                   v
         Hydration / phục hồi
                   |
                   v
              Live DOM
```

### 15.1. Mismatch do parser sửa cấu trúc

Source:

```html
<p><div>Thông báo</div></p>
```

DOM parser có thể tách `p` và `div`, trong khi client component dự kiến `p > div`. Framework có thể cảnh báo hoặc thực hiện phục hồi theo thuật toán riêng. **Sửa component/HTML cho đúng**, không chỉ tắt cảnh báo hoặc thêm timeout.

### 15.2. Mismatch do dữ liệu

Source và parsed DOM có thể hợp lệ:

```html
<p id="time">09:00</p>
```

Nhưng client render lần đầu ra `10:00` do timezone khác. Đây là **data/text mismatch**, không có bằng chứng parser đã đổi cấu trúc. Xử lý việc thống nhất dữ liệu và thời điểm render, thay vì “sửa thẻ HTML” không liên quan.

### 15.3. Hành vi phục hồi tùy framework

Framework có thể báo lỗi, bỏ/tạo lại một nhánh hoặc có cơ chế phục hồi khác nhau. Không khẳng định mọi mismatch luôn làm trang trắng hoặc luôn mất focus. Trong báo cáo cần có **framework, phiên bản, chế độ dev/prod và bước tái hiện**. Đặc biệt kiểm tra dữ liệu nhập nếu framework có thể thay vùng DOM sau khi người dùng đã thao tác.

## 16. Kiểm tra accessibility sau khi DOM thay đổi

Hai trang có thể trông giống nhau nhưng có trải nghiệm khác nhau đối với người dùng bàn phím và công nghệ hỗ trợ.

| Vùng | Cần kiểm tra sau parser/JS | Nguy cơ |
|---|---|---|
| Heading | `h1`/`h2` còn đúng ý nghĩa? | Mất cấu trúc điều hướng. |
| Landmark | `main`, `nav`, tên `section` ổn định? | Người dùng khó định hướng. |
| Link | Có `a[href]` thật? | Enter không điều hướng như mong đợi. |
| Button | Có `button` và tên rõ? | Thiếu kích hoạt bàn phím hoặc listener. |
| Form | `label[for]` ↔ `input[id]` còn đúng? | Mất tên điều khiển. |
| Mô tả | `aria-describedby` có đích hiện tồn tại? | Mất thông điệp trợ giúp/lỗi. |
| Bảng | `caption`, `th`, `scope` hợp lý? | Mất tiêu đề hàng/cột. |
| Live region | `role="status"` có ổn định? | Thông báo thay đổi không được công bố phù hợp. |
| Focus | `document.activeElement` sau cập nhật? | Người dùng mất vị trí. |
| State nhập | `input.value`, `checked`, textarea value? | Phải nhập lại dữ liệu. |

### 16.1. Một ví dụ sửa quá rộng

```js
const formContainer = document.getElementById("form-container");

// Không nên thay cả form chỉ vì một thông báo lỗi:
formContainer.innerHTML = newFormHTML;
```

Nếu form có input đang focus, thay toàn bộ có thể làm mất giá trị/caret/focus. Khi chỉ thông báo thay đổi, sửa đúng vùng:

```js
document.getElementById("status").textContent =
  "Hãy kiểm tra lại email liên hệ.";
```

Mẫu trên không thay input; vẫn cần kiểm tra rằng các ID, mô tả và trạng thái `aria-invalid` được cập nhật đồng bộ theo logic form thực tế.

### 16.2. Trang không JS không đồng nghĩa thiếu DOM

HTML tĩnh, link, form và bảng vẫn có thể sử dụng ở mức HTML native ngay cả khi JS bị chặn. Tuy vậy, form chỉ xử lý yêu cầu **nếu có endpoint/server thực sự**. Với client-only app, tắt JS có thể khiến nội dung không tồn tại; cần ghi nhận giới hạn đó một cách trung thực thay vì suy ra browser parser đã làm mất nội dung.

## 17. Cây quyết định khi thấy source khác DOM

```text
Có khác biệt giữa source và DOM?
                |
                v
Lấy đúng Network Document Response
                |
                v
Tắt JavaScript / tạo fixture parser
                |
         +------+------+
         |             |
 DOM đã khác?        DOM chưa khác?
         |             |
        Có             Không
         |             |
         v             v
 Kiểm tra parser    Bật JS, ghi thời điểm
 p/table/tbody/     và thao tác gây thay
 optional tags      đổi DOM
         |             |
         v             v
 Sửa content model  MutationObserver/DOM breakpoints
 hoặc xác nhận      -> call stack / state / network
 khác biệt hợp lệ          |
         |                v
         |          Script có thay Node?
         |             |         |
         |            Có        Không
         |             |         |
         |             v         v
         |         Sửa cập nhật  CSS/extension/
         |         và giữ state  server response/
         |                       Shadow DOM...
         +---------------+-------+
                         |
                         v
                Kiểm tra kết quả:
              cấu trúc + accessibility
               + focus + form state
              + JS chậm/không chạy
```

**Đừng nhầm “parser đã thay cây” với “parser đã sửa tệp”.** Browser không viết lại source server chỉ vì DOM đã khác. Và **đừng nhầm “DOM có nút” với “nút đang hiển thị”**: CSS có thể giấu nó.

### 17.1. Quy tắc bằng chứng tối thiểu

Để khẳng định “do parser”, nên có:

- HTML source cụ thể.
- Cây DOM sau khi parse **trước script ứng dụng**, hoặc kết quả fixture tĩnh tái hiện được.
- Quy tắc parse phù hợp giải thích khác biệt.

Để khẳng định “do JavaScript”, nên có:

- Bằng chứng cây đúng trước khi JS cập nhật.
- Thao tác/thời điểm làm cây đổi.
- Mutation record, DOM breakpoint/call stack hoặc đoạn code tạo mutation.

Để khẳng định “do server”, cần có **HTTP response thực** của lần tái hiện hoặc chứng cứ server render tương ứng, không chỉ cây Elements sau khi đã có script.

## 18. Ma trận kiểm thử source → parsed DOM → live DOM

| Mã | Điều kiện | Công cụ | Kết quả cần xác nhận |
|---|---|---|---|
| V01 | `p` chứa `div` sai | DOMParser, Elements khi tắt JS | Div không còn là con trực tiếp của p. |
| V02 | `table` chứa `tr` trong source | DOMParser | Tr nằm dưới tbody do parser tạo. |
| V03 | `div` sai chỗ trong table | DOMParser | Div có thể bị chuyển ra trước table. |
| V04 | `li` không viết `</li>` | Validator + DOM | Hai li sibling có thể vẫn là nguồn hợp lệ. |
| V05 | `<div/>` trong text/html | HTML parser | Slash không làm div thành void element. |
| V06 | HTML có character reference `&amp;` | textContent + outerHTML | Text node chứa &, serialization escape khi cần. |
| V07 | HTML có whitespace giữa li | childNodes vs children | Có thể có text node nhưng số li không đổi. |
| V08 | Script đổi `textContent` | Elements + Console | Text hiện hành đổi, HTTP source không đổi. |
| V09 | Script `append()` thêm li | MutationObserver | Có addedNodes sau khi observer đăng ký. |
| V10 | Script `replaceChildren()` | Reference equality | Container còn, các nút con có thể thay. |
| V11 | Script gán `innerHTML` vào form | Focus/value/identity | Control mới có thể mất giá trị người dùng. |
| V12 | Input `value` property đổi | value vs getAttribute | Thuộc tính mặc định có thể vẫn giữ. |
| V13 | Checkbox bỏ chọn sau khi loaded | checked vs defaultChecked | Trạng thái hiện hành khác mặc định. |
| V14 | JavaScript bị tắt | Network Response + Elements | DOM vẫn được parser tạo từ HTML nguồn. |
| V15 | Script `defer` đổi DOM | Console ở DOMContentLoaded | DOM tại event có thể đã chứa thay đổi do defer. |
| V16 | Script `async` hoặc fetch cập nhật muộn | DOM breakpoint/timing | Có thể thay DOM sau các mốc sự kiện. |
| V17 | Trang client-only khi tắt JS | Network + Elements | Nội dung do JS tạo không có; không kết luận parser đã xóa. |
| V18 | CSS `display:none` | Elements + Computed | Node vẫn có nhưng không hiển thị. |
| V19 | Script bị CSP chặn | Console + Headers | Không có mutation dự kiến do script không chạy. |
| V20 | SSR/client khác múi giờ | Source + render ban đầu | Text mismatch, không mặc nhiên parser repair. |
| V21 | SSR chứa `p > div` sai | DOM trước hydration | Cấu trúc parser khác cây client dự kiến. |
| V22 | Shadow root và slot | Inspect shadow DOM | DOM parent khác trực giác về vị trí hiển thị. |
| V23 | Template có `tr` | `template.content` | Tr không tự hiển thị trong table. |
| V24 | Browser extension can thiệp | Profile sạch + DOM | Sự khác biệt phụ thuộc extension/môi trường. |
| V25 | CDN A/B hoặc cache trả HTML khác | Network Response từng lần | Source không ổn định theo lần request, cần kiểm tra server. |
| V26 | Link/button sau cập nhật | Tab/Enter/Space | Vẫn có ngữ nghĩa và hành vi native đúng. |
| V27 | Live region cập nhật | Accessibility Tree + screen reader | Status còn đúng vai trò, công bố phù hợp. |
| V28 | Form đang nhập khi cập nhật | Value/focus/caret | Không mất dữ liệu hoặc vị trí thao tác ngoài ý định. |

Bảng trên là **kế hoạch kiểm thử**, không phải kết quả đã thực thi. Khi viết báo cáo, mỗi dòng cần ghi môi trường, bước làm, mong đợi, **quan sát thực tế** và kết luận; với API hoặc framework chưa chạy, ghi **chưa kiểm chứng**.

## 19. Những lỗi suy luận thường gặp

### 19.1. “View Source không có `tbody`, vậy Elements sai”

**Sai.** Parser có thể thêm `tbody` theo quy tắc HTML. Điều cần kiểm tra là cấu trúc có ý nghĩa cho bảng và code JS/SSR có dự kiến wrapper đó hay không.

### 19.2. “Tôi đã thấy `div` nằm trong `p` khi tạo bằng JS, nên HTML source đó hợp lệ”

**Sai.** DOM API và parser chuỗi HTML có những quy tắc khác nhau. DOM API có thể tạo cây không thỏa content model của `p`, trong khi parse cùng markup thành text/html có thể tách div ra.

### 19.3. “`outerHTML` là bản sao file server”

**Sai.** `outerHTML` là serialization từ **DOM hiện hành**; parser/JS đã có thể thêm, xóa hoặc chuyển nút. Nó cũng không lưu mọi trạng thái form, listener hay focus.

### 19.4. “DOMContentLoaded là trước khi JavaScript chạy”

**Sai.** Script classic có thể chạy trong quá trình parser; script `defer` và module thông thường chạy trước sự kiện này theo quy tắc. Async code hoặc tương tác vẫn có thể tiếp tục đổi DOM sau đó.

### 19.5. “MutationObserver theo dõi tất cả, kể cả trước khi đăng ký”

**Sai.** Observer nhận mutation theo loại/phạm vi **được quan sát từ lúc `observe()`**. Nó không lưu lịch sử parser, không đọc event listener và không tự nhận mọi thay đổi `input.value`.

### 19.6. “Elements không có lỗi màu đỏ nên markup đã đúng”

**Sai.** Elements hiển thị DOM đã được browser xử lý. Một source chứa lỗi content model có thể **vẫn render**, chỉ những quy tắc parser đã sửa nó. Dùng validator/HTML Standard và kiểm tra accessibility.

### 19.7. “Text không hiện nghĩa là node đã bị parser xóa”

**Sai.** Có thể do `hidden`, `display:none`, CSS breakpoint, scroll hoặc vùng `template`. Kiểm tra cây và Computed styles.

### 19.8. “Tắt JS mà trang trống chứng tỏ parser làm mất nội dung”

**Sai.** Client-rendered application có thể không có nội dung chính trong HTTP body. Cần phân biệt kiến trúc CSR/SSR và thiết kế HTML nền phù hợp.

### 19.9. “Gán `innerHTML` lại bằng markup giống hệt sẽ giữ input”

**Sai.** Gán `innerHTML` tạo lại các con; Node mới không tự kế thừa giá trị nhập, focus hoặc listener của Node cũ. Giữ input nếu không cần thay.

### 19.10. “Cảnh báo hydration chắc chắn do HTML parser”

**Sai.** Dữ liệu lệch giữa server/client, random, timezone, request bất đồng bộ, extension hoặc framework state cũng gây mismatch. Phải so **source → DOM trước hydration → client first render**.

### 19.11. “Để Debug thì dùng `innerHTML` với bất kỳ HTML nào cũng ổn”

**Sai và nguy hiểm.** Nội dung không tin cậy có thể được parse thành phần tử nguy hiểm; dùng `textContent` để hiển thị source, các công cụ sanitize/Trusted Types phù hợp nếu phải xử lý HTML động.

### 19.12. “Hết thông báo Console là đã sửa xong”

**Chưa đủ.** Có thể người dùng vẫn mất focus, giá trị nhập hoặc tên điều khiển. Cần kiểm thử thực tế qua bàn phím, screen reader/Accessibility Tree và trạng thái mạng.

## 20. Bài tập thực hành

### Bài 1 — Vẽ cây của đoạn văn lồng sai

Cho source:

```html
<main>
  <p>Thông tin: <div class="detail">Đã gửi</div></p>
</main>
```

Yêu cầu:

1. Vẽ cây **tác giả tưởng sẽ có**.
2. Vẽ cây **parser có thể tạo** theo quy tắc p/div.
3. Xác định cha thực của `div.detail`.
4. Viết lại thành HTML hợp lệ, không làm mất ý nghĩa.
5. Giải thích vì sao chỉ sửa CSS không sửa được quan hệ DOM.

### Bài 2 — Nhận biết `tbody` ngầm định

Cho:

```html
<table id="lessons">
  <tr><td>HTML</td></tr>
</table>
```

Yêu cầu:

1. Dự đoán `table.firstElementChild.tagName` sau parse.
2. Dùng `DOMParser` viết phép thử trong Console.
3. Viết lại bảng với `caption` và `tbody` tường minh.
4. Vì sao thiếu tag `tbody` không mặc nhiên là lỗi trong mọi ngữ cảnh?
5. Khi nào wrapper tường minh đặc biệt hữu ích cho JS/hydration?

### Bài 3 — Foster parenting khác script di chuyển Node

Source:

```html
<section id="report">
  <table>
    <div class="note">Chú ý</div>
    <tr><td>A</td></tr>
  </table>
</section>
```

Yêu cầu:

1. Dự đoán vị trí `div.note` sau parser.
2. Xác định có thể xuất hiện wrapper nào trong table.
3. Tắt JS rồi kiểm tra Elements. Kết luận liệu thay đổi có cần JS không.
4. Viết lại ghi chú ngoài table và thêm caption.
5. Nêu cách xác định khác biệt đến từ **server response** hay **parser**.

### Bài 4 — So sánh text, entity và DOM serialization

Cho:

```html
<p id="message">Học HTML &amp; CSS</p>
```

Hãy dự đoán:

1. `document.getElementById("message").textContent`.
2. `document.getElementById("message").outerHTML`.
3. Khi nào `childNodes` khác `children`?
4. Vì sao không được gọi chuỗi `outerHTML` là HTTP source?

### Bài 5 — Đọc trạng thái input hiện hành

Source:

```html
<input id="student" value="An">
```

Sau đó script:

```js
const student = document.getElementById("student");
student.value = "Bình";
```

Yêu cầu dự đoán `student.value`, `student.defaultValue`, `student.getAttribute("value")` và `student.outerHTML`. Nêu hai dữ liệu khác mà `outerHTML` không lưu: focus/caret, event listener, v.v.

### Bài 6 — Tìm thời điểm DOM đổi

Một trang có:

```html
<div id="result">Chờ dữ liệu</div>
<script src="/assets/enhance.js" defer></script>
```

File `enhance.js` đổi `#result.textContent` thành “Có kết quả”.

1. Network → Response thường thấy dòng nào?
2. Elements sau DOMContentLoaded có thể thấy dòng nào?
3. `DOMContentLoaded` có phải mốc bảo đảm **chưa script nào chạy** không?
4. Nếu script chạy trong `setTimeout()` 2 giây sau thì sao?
5. Đề xuất cách chụp snapshot trước/sau với đúng thời điểm.

### Bài 7 — MutationObserver và giới hạn

Bạn đăng ký observer trên `ul#items` với `childList: true` rồi:

- Thêm một `li`.
- Thay một text node trong li.
- Gán `input.value` của input ngoài ul.
- Chuyển focus sang button ngoài ul.
- Gán attribute `data-state` trên ul.

Hãy phân loại thao tác nào observer nhận với **chỉ `childList: true`, không `subtree`/`attributes`/`characterData`**, và nêu options/event cần bổ sung cho các thao tác khác.

### Bài 8 — Viết demo không làm mất dữ liệu người dùng

Một form có ô email đang focus, script muốn cập nhật thông điệp:

```js
form.innerHTML = '<input id="email"><p>Hãy kiểm tra email</p>';
```

Yêu cầu:

1. Chỉ ra các rủi ro về input, label, focus và listener.
2. Viết HTML form có `label`, vùng lỗi và nút submit.
3. Viết JS chỉ cập nhật **text lỗi và `aria-invalid`**.
4. Giải thích khi nào thực sự cần thay toàn form và làm thế nào giữ state.
5. Kiểm tra bằng Tab, Enter và đọc Accessibility Tree.

### Bài 9 — Phân biệt ba nguyên nhân của cùng một hình ảnh

Một trang sau tải không hiển thị thông báo. Có ba giả thuyết:

- A: HTML source chứa thông báo nhưng CSS `display:none`.
- B: server không gửi thông báo; JavaScript có điều kiện mới tạo nó.
- C: server gửi thông báo; script đã xóa nó.

Hãy thiết kế **ba phép kiểm tra độc lập** bằng Network, Elements/Computed, tắt JS và MutationObserver/breakpoints để xác định giả thuyết nào phù hợp. Giải thích vì sao một screenshot trống không đủ.

### Bài 10 — Kiểm tra hydration và dữ liệu SSR

Hai case:

**Case P:** source chứa `<p><div>Chào</div></p>`; client component dự kiến `p > div`.

**Case T:** source chứa `<p>09:00</p>`; client lần đầu hiện `10:00` do timezone khác.

Hãy:

1. Phân loại P và T theo nguyên nhân.
2. Chỉ rõ phép quan sát trước hydration cho P.
3. Đề xuất cách sửa P bằng HTML hợp lệ.
4. Đề xuất cách xử lý T bằng dữ liệu/thời điểm render nhất quán.
5. Giải thích vì sao không nên tắt cảnh báo hydration chung cho cả hai.

### Bài 11 — Ghi báo cáo lỗi tái hiện được

Tạo báo cáo cho một trong các bài trên có:

- Tiêu đề ngắn.
- Trình duyệt, môi trường.
- Chuỗi source và snapshot DOM sau parse/JS.
- Bước thao tác cụ thể.
- Kết quả mong đợi và thực tế.
- Tác nhân nghi ngờ và bằng chứng.
- Kiểm thử bàn phím/focus/form.
- Phương án sửa và kiểm thử lại.
- Nội dung **đã loại bỏ dữ liệu riêng tư**.

### Bài 12 — Lập ma trận kiểm thử riêng

Từ trang HTML do bạn làm, lập ít nhất **12 trường hợp** có đủ:

- Hai phép thử parser.
- Hai phép thử script mutation.
- Một phép thử attr vs property.
- Một phép thử CSS visibility.
- Một phép thử `DOMContentLoaded`/async timing.
- Một phép thử server response khác nhau.
- Một phép thử HTML khi tắt JS.
- Một phép thử focus và form data.
- Một phép thử label/ARIA.
- Một phép thử HTML/DOM serialization.

Mỗi dòng ghi **bước thực hiện, kết quả mong đợi, kết quả thực tế, kết luận**. Nếu chưa có môi trường SSR/backend thì ghi **chưa kiểm chứng**, không tự đánh dấu đạt.

## 21. Hướng dẫn tự đối chiếu bài tập

<details>
<summary>Mở gợi ý đáp án</summary>

**Bài 1:** Cây tưởng tượng có `p > div.detail`. Cây parser có thể có `p` kết thúc trước `div`, kèm `p` rỗng khi gặp `</p>` còn lại. Sửa:

```html
<main>
  <div>
    <p>Thông tin:</p>
    <div class="detail">Đã gửi</div>
  </div>
</main>
```

CSS chỉ đổi giao diện, không đổi `parentElement`.

**Bài 2:** `table.firstElementChild.tagName` thường là `TBODY` sau khi parse chuỗi. Dùng `DOMParser` rồi kiểm tra `tr.parentElement.tagName`. Bảng rõ:

```html
<table>
  <caption>Bài học</caption>
  <tbody>
    <tr><td>HTML</td></tr>
  </tbody>
</table>
```

HTML có quy tắc cho phép lược bỏ một số tag, nên không suy ra “source sai” chỉ từ tbody được thêm.

**Bài 3:** `div.note` có thể được chuyển ra trước table bằng foster parenting; `tbody` được thêm. Nếu cây đã khác khi JS tắt, parser là tác nhân hợp lý. Sửa bằng `p` đứng trước table hoặc `caption` nếu là tiêu đề. So response server và DOM trước script, không chỉ DOM sau JS.

**Bài 4:** `textContent` là “Học HTML & CSS”. `outerHTML` thường có `&amp;` trong chuỗi serialize. `childNodes` tính Text/Comment nodes, `children` chỉ tính Element. Serializer không phải response gốc.

**Bài 5:** `value` là “Bình”; `defaultValue` và `getAttribute("value")` thường vẫn là “An”. `outerHTML` thường vẫn thể hiện `value="An"`. Nó không lưu focus, selection hoặc listener trực tiếp.

**Bài 6:** Source ban đầu có “Chờ dữ liệu”; DOM tại DOMContentLoaded có thể đã là “Có kết quả” vì script deferred chạy trước mốc này. Timer có thể đổi DOM muộn hơn. Dùng snapshot khi JS tắt/fixture để tìm cây parser, rồi breakpoint/observer để ghi thay đổi khi JS bật.

**Bài 7:** Với `childList: true` trên `ul` và không `subtree`, observer thấy **thêm/xóa nút con trực tiếp của ul**, nhưng không mặc nhiên thấy text node sâu trong li, attribute đổi, focus hay `input.value` của input ngoài ul. Cần `subtree` và `characterData`/`attributes` tùy dạng mutation; dùng input/focus event cho user state, không dùng observer làm nguồn duy nhất.

**Bài 8:** Giữ input cũ, dùng markup có label và lỗi đã liên kết:

```html
<form id="contact" action="/contact" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email"
         aria-describedby="email-error">
  <p id="email-error"></p>
  <button type="submit">Gửi</button>
</form>
```

```js
const email = document.getElementById("email");
const error = document.getElementById("email-error");

email.setAttribute("aria-invalid", "true");
error.textContent = "Vui lòng nhập địa chỉ email hợp lệ.";
```

Mã chỉ minh họa cập nhật lỗi; validation thật phải xét dữ liệu và xóa trạng thái lỗi khi phù hợp, server vẫn cần kiểm tra.

**Bài 9:** A: response có text, Elements có node, Computed cho thấy `display:none`. B: response không có node, DOM có node khi JS bật và sau handler. C: response có node, DOM sau JS không có; dùng DOM breakpoint/observer để tìm xóa. Nếu JS tắt và response có node, kiểm tra xem node còn không.

**Bài 10:** P là khác biệt **cấu trúc do parser**; T là khác biệt **dữ liệu/text**. P cần sửa `p > div` thành wrapper phù hợp hoặc phrasing content. T cần thống nhất dữ liệu/thời gian render đầu. Không dùng một cơ chế bỏ cảnh báo để che hai lỗi có nguyên nhân khác.

**Bài 11:** Báo cáo hợp lệ cần dẫn được người khác từ source → bước tái hiện → DOM → kết quả, không có dữ liệu riêng tư. Phân biệt sự thật đã đo với giả thuyết nguyên nhân.

**Bài 12:** Chỉ đánh dấu đạt sau khi chạy trên môi trường cụ thể. Với trường hợp cần backend/framework hoặc trình đọc màn hình mà chưa có, dùng trạng thái “chưa kiểm chứng” và ghi giới hạn.

</details>

## 22. Checklist trước khi kết luận lỗi đã được sửa

- [ ] Đã lấy **HTTP Document Response** của đúng lần tái hiện, không chỉ xem View Source.
- [ ] Đã phân biệt **source HTML**, **parsed DOM**, **live DOM** và **serialized DOM**.
- [ ] Nếu nghi parser, đã kiểm tra cây khi JS tắt hoặc dùng fixture parser phù hợp.
- [ ] Đã kiểm tra `p`, table/`tbody`, foster parenting và những thẻ đóng có thể lược bỏ.
- [ ] Không gọi mọi khác biệt cú pháp/escape/whitespace là lỗi cấu trúc.
- [ ] Nếu nghi script, đã ghi **thời điểm** và thao tác gây thay đổi.
- [ ] Đã xem `document.readyState`, `DOMContentLoaded`, `defer`, `async` khi liên quan.
- [ ] MutationObserver hoặc DOM breakpoints được đặt **trước** hành động cần theo dõi.
- [ ] Khi nghi remount, đã so sánh reference Node trước/sau.
- [ ] Với input, đã kiểm tra `value`, `checked`, selection và focus, không chỉ attribute trong markup.
- [ ] Đã kiểm tra CSS visibility, Shadow DOM, template, extension và SSR khi phù hợp.
- [ ] Đã kiểm tra HTML ngữ nghĩa: heading, landmark, link, button, form, label, bảng.
- [ ] Các ID và quan hệ `for`/`aria-labelledby`/`aria-describedby` không bị đứt.
- [ ] Đã thử Tab/Shift+Tab, Enter/Space, chỉ báo focus và dữ liệu nhập qua cập nhật.
- [ ] Đã thử trường hợp JS tải chậm/tắt khi sản phẩm yêu cầu HTML nền hoạt động.
- [ ] Không chèn HTML không tin cậy vào `innerHTML` chỉ để tạo bài debug.
- [ ] Báo cáo ghi kết quả **quan sát thực tế**, nêu rõ chưa kiểm chứng nếu thiếu môi trường.
- [ ] Sửa nguyên nhân ở đúng tầng: server/template/parser/JS/CSS/framework, không tắt cảnh báo tùy tiện.

## 23. Ghi nhớ và tài liệu tham khảo

- **View Source/Network Response** giúp biết server gửi gì; **Elements** giúp biết DOM hiện tại. Hai nơi không cần giống nhau từng ký tự.
- HTML parser có quy tắc **tự hoàn thiện và khôi phục cấu trúc**; `p` có thể đóng trước `div`, `tbody` có thể xuất hiện trong bảng, nội dung sai chỗ trong bảng có thể bị chuyển.
- **Không phải mọi khác biệt đều là lỗi**: HTML có optional tags, parser tạo cây theo ngữ cảnh và serializer có thể escape các ký tự khác source.
- **DOM API có thể tạo cây khác HTML parser** khi append các Node theo quan hệ không phù hợp content model.
- **Script thay DOM mà không thay HTTP response**; cần nhìn timing, event, breakpoints và mutation records.
- `innerHTML`/`outerHTML` không phải snapshot đầy đủ của **value, checked, focus, listener và framework state**.
- `DOMContentLoaded` **không** nghĩa mọi script chưa chạy hoặc mọi thay đổi đã kết thúc.
- `MutationObserver` quan sát DOM mutations trong phạm vi đã đăng ký, **không** thay input/focus events và không cho biết lịch sử trước khi đăng ký.
- Trong SSR/hydration, cần phân biệt **HTML server → DOM parser → cây client đầu → DOM sau hydration**.
- **Khác biệt hình ảnh không đồng nghĩa khác biệt DOM**: CSS có thể ẩn node; Shadow DOM/template cần cách nhìn riêng.
- Gỡ lỗi phải kết thúc bằng **ngữ nghĩa, accessibility, dữ liệu nhập, focus, độ tin cậy khi mạng/JS lỗi**, chứ không chỉ “Console không đỏ”.

Tài liệu tham khảo:

- [WHATWG HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html)
- [WHATWG HTML Living Standard — The p element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-p-element)
- [WHATWG HTML Living Standard — Tables](https://html.spec.whatwg.org/multipage/tables.html)
- [WHATWG DOM Standard](https://dom.spec.whatwg.org/)
- [MDN — Debugging CSS: The DOM versus view source](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Styling_basics/Debugging_CSS)
- [MDN — DOMParser.parseFromString()](https://developer.mozilla.org/en-US/docs/Web/API/DOMParser/parseFromString)
- [MDN — Element.outerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/outerHTML)
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML)
- [MDN — Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent)
- [MDN — Document.readyState](https://developer.mozilla.org/en-US/docs/Web/API/Document/readyState)
- [MDN — DOMContentLoaded event](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event)
- [MDN — MutationObserver](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver)
- [MDN — Document.activeElement](https://developer.mozilla.org/en-US/docs/Web/API/Document/activeElement)
- [MDN — HTMLInputElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/value)
- [MDN — Template element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template)
- [MDN — Using shadow DOM](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_shadow_DOM)
- [Nu HTML Checker](https://validator.w3.org/nu/)
- [React — hydrateRoot](https://react.dev/reference/react-dom/client/hydrateRoot)
- [Vue — SSR: Hydration Mismatch](https://vuejs.org/guide/scaling-up/ssr.html#hydration-mismatch)
- [W3C WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)




