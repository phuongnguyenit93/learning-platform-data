# Các trường hợp lồng `p`, bảng và phần tử tương tác gây DOM ngoài dự kiến

Trong mô-đun **WEB_HTML**, mục tiêu là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và có thể sử dụng khi tài nguyên tải chậm hoặc gặp lỗi. Trình duyệt không đơn thuần vẽ từng thẻ theo thứ tự nguồn: nó **phân tích HTML**, tạo cây DOM, rồi từ đó kết hợp CSS và các tài nguyên khác để trình bày trang. Khi markup sai cấu trúc, bộ phân tích có thể tự đóng thẻ, chèn phần tử hoặc chuyển nội dung sang vị trí khác. Trang có thể vẫn “trông ổn” nhưng DOM, nhãn, thứ tự đọc, đường đi bàn phím hoặc hành vi JavaScript đã khác dự định.

Ở chương **Phân tích tài liệu**, chúng ta nghiên cứu ba nhóm lỗi điển hình:

1. **Lồng `<p>` không hợp lệ** với khối, danh sách hoặc `<p>` khác khiến đoạn văn bị đóng sớm, thậm chí sinh ra đoạn rỗng.
2. **Đặt nội dung sai vị trí trong `<table>`** khiến trình duyệt tự thêm `<tbody>` hoặc áp dụng cơ chế *foster parenting* để đưa node ra ngoài bảng.
3. **Lồng phần tử tương tác** như `<a>`, `<button>` và `<form>` không hợp lệ khiến trình phân tích tự sửa cấu trúc hoặc DOM còn nguyên nhưng giao diện khó thao tác và sai ngữ nghĩa.

**Nguyên tắc quan trọng:** HTML parser được thiết kế để tạo DOM có thể dùng được từ nhiều nguồn HTML không hoàn hảo. Nhưng *trình duyệt tự phục hồi* không đồng nghĩa *markup ban đầu đúng chuẩn* hay *kết quả phục hồi đúng ý tác giả*.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTML nguồn**, **token do tokenizer tạo**, **DOM do tree builder xây**, và **cây phục vụ hiển thị**.
2. Giải thích vì sao một thẻ `<p>` có thể tự đóng khi gặp phần tử như `<div>`, `<section>`, `<ul>` hoặc `<table>`.
3. Dự đoán DOM thường gặp khi lồng `<p>` hoặc viết `</p>` thừa, và sửa thành các đoạn văn hợp lệ.
4. Nhận biết `<tbody>` được parser tự thêm khi markup có `<tr>` trực tiếp trong `<table>`.
5. Giải thích hiện tượng **foster parenting**: văn bản/phần tử không phù hợp trong bảng có thể được chuyển **ra trước bảng** thay vì nằm trong bảng như nguồn HTML.
6. Phân biệt các tình huống **parser tự đóng `a`/`button`**, **form lồng form**, với các tình huống DOM vẫn lồng nhưng **vi phạm mô hình nội dung tương tác**.
7. Truy vấn DOM thực tế bằng `querySelector()`, `children`, `parentElement`, `closest()`; so sánh **View Source** với **Elements**.
8. Hiểu vì sao sửa sai bằng CSS, `stopPropagation()` hoặc ARIA **không thay được cấu trúc HTML đúng**.
9. Viết trang HTML và biểu mẫu dùng được bằng bàn phím, có bảng đúng ngữ nghĩa và liên kết/nút đúng chức năng.
10. Kiểm thử, giải thích và sửa các ca thực hành có mã đầu vào, kết quả dự kiến và đáp án tự đối chiếu.

## 2. HTML từ văn bản nguồn đến cây DOM

Trình duyệt xử lý HTML qua nhiều bước có liên quan nhưng khác nhau. Một mô hình đơn giản:

```mermaid
flowchart TD
  A["Tài liệu HTML nhận được"] --> B["Bộ giải mã ký tự và tokenizer"]
  B --> C["Token thẻ mở, thẻ đóng, văn bản..."]
  C --> D["HTML tree builder và insertion modes"]
  D --> E["Cây DOM thực tế"]
  E --> F["Style, layout, paint, accessibility tree..."]
  G["JavaScript thao tác DOM"] --> E
```

| Khái niệm | Vai trò |
| --- | --- |
| **HTML source** | Văn bản gốc tác giả viết hoặc server gửi. |
| **Tokenizer** | Nhận biết token mở thẻ, đóng thẻ, ký tự, comment… theo trạng thái phân tích. |
| **Tree builder** | Quyết định đưa token vào đâu trong DOM theo stack phần tử đang mở và *insertion mode* hiện tại. |
| **DOM** | Cây node đã được tạo; có thể **khác cách lồng thẻ trong source** do parser sửa lỗi. |
| **Render tree/layout** | Các cơ chế trình bày có tính đến CSS; không phải một bản sao hoàn toàn của DOM. |
| **Accessibility tree** | Cách nền tảng cung cấp vai trò, tên, trạng thái, thứ tự và quan hệ cho công nghệ hỗ trợ. |

Hai tài liệu có source khác nhau vẫn có thể tạo DOM tương đương. Ngược lại, một sửa đổi nhỏ trong source (ví dụ mở thêm `<div>` ở bên trong `<p>`) có thể làm DOM thay đổi đáng kể.

### 2.1. “Parse error” không nhất thiết làm trang dừng

HTML parser có các quy tắc phục hồi chuẩn hóa: khi một token xuất hiện ở vị trí không hợp lệ, trình duyệt có thể:

- **Ngầm kết thúc** một phần tử đang mở.
- **Ngầm chèn** phần tử như `tbody`.
- **Đưa node tới vị trí khác**, ví dụ nội dung lạc trong bảng.
- **Bỏ qua** một số token mở/đóng thẻ không phù hợp.
- Áp dụng thuật toán riêng cho phần tử định dạng và các cấu trúc tương tác.

Thông thường người dùng không thấy thông báo lỗi nổi trên trang. Vì vậy phải kiểm tra **DOM đã phân tích**, không suy từ việc trang vẫn hiển thị.

### 2.2. Quy tắc phụ thuộc ngữ cảnh phân tích

Cùng một token `<tr>` có thể được xử lý khác nhau tùy đang ở trong `table` hay trong một fragment khác. Bộ xây cây HTML có nhiều chế độ (*insertion modes*) như **in body**, **in table**, **in table body**, **in row**, **in cell**. Đây là lý do không thể dùng quy tắc “thẻ mở thì chắc chắn thành con của thẻ gần nhất” cho mọi đoạn HTML.

**Phạm vi bài:** chúng ta nắm các hiện tượng thực hành thường gặp, không cố viết lại toàn bộ thuật toán HTML Living Standard.

## 3. `p` chỉ chứa nội dung dạng phrasing: đừng đặt khối bên trong

Phần tử `<p>` biểu diễn **một đoạn văn**. Trong HTML, mô hình nội dung của nó là **phrasing content** — thường gồm văn bản và các phần tử nội tuyến phù hợp như `<a>`, `<em>`, `<strong>`, `<code>`, `<span>`, `<img>`.

Ví dụ hợp lệ:

```html
<p>
  Đọc <a href="/huong-dan">hướng dẫn</a>
  và <strong>lưu tài liệu</strong> trước khi tiếp tục.
</p>
```

Không hợp lệ khi cố đặt các cấu trúc khối như `<div>`, `<section>`, `<ul>` hay `<table>` trực tiếp bên trong `p`.

### 3.1. Ví dụ: `p` có `div` bên trong

Nguồn HTML tác giả viết:

```html
<div id="example">
  <p>Phần giới thiệu
    <div class="note">Ghi chú về bài học.</div>
    Phần tiếp theo
  </p>
</div>
```

Tác giả có thể tưởng DOM là:

```text
div#example
└── p
    ├── "Phần giới thiệu"
    ├── div.note
    │   └── "Ghi chú về bài học."
    └── "Phần tiếp theo"
```

Nhưng khi parser ở ngữ cảnh tài liệu HTML thông thường gặp token mở `<div>` trong `<p>`, nó **ngầm đóng `p` trước**. Một cấu trúc DOM điển hình (bỏ qua text node chỉ gồm khoảng trắng) là:

```text
div#example
├── p
│   └── "Phần giới thiệu"
├── div.note
│   └── "Ghi chú về bài học."
├── "Phần tiếp theo"
└── p
    └── (rỗng)
```

Thẻ `</p>` ở cuối **không còn đoạn văn đang mở tương ứng**; theo quy tắc parser trong ngữ cảnh này, nó có thể dẫn đến một `p` rỗng được tạo rồi đóng. Đây không phải “trình duyệt nhận nhầm CSS” mà là kết quả của **thuật toán xây cây DOM**.

Sửa:

```html
<div id="example">
  <p>Phần giới thiệu.</p>
  <div class="note">Ghi chú về bài học.</div>
  <p>Phần tiếp theo.</p>
</div>
```

Trong bản sửa, mỗi phần tử có quan hệ rõ ràng: hai đoạn văn và một vùng ghi chú cùng cấp dưới `#example`.

### 3.2. Vì sao lại có `p` rỗng?

Một điểm dễ gây bất ngờ:

```html
<p>Trước<div>Sau</div></p>
```

Khi `div` xuất hiện, paragraph đã bị ngầm đóng. Đến `</p>` cuối, nếu không có `p` trong phạm vi cần thiết, parser thực hiện quy tắc phục hồi cho token đóng paragraph. Có thể quan sát trong DOM một `p` **rỗng** sau `div`.

Đừng chữa bằng CSS như `p:empty { display:none; }` rồi giữ nguyên HTML sai. Bản chất là **quan hệ phần tử không hợp lệ**; CSS ẩn đoạn rỗng không giúp DOM và thứ tự đọc đúng lên.

### 3.3. Thẻ mở `p` kế tiếp cũng kết thúc đoạn trước

Nguồn:

```html
<p>Đoạn một
<p>Đoạn hai
```

Trình duyệt có thể suy ra kết thúc của `p` đầu trước khi mở `p` thứ hai. Tuy HTML có quy tắc cho phép **bỏ thẻ đóng `</p>` trong những điều kiện nhất định**, cách viết rõ ràng và dễ bảo trì hơn trong bài học là:

```html
<p>Đoạn một</p>
<p>Đoạn hai</p>
```

**Không đánh đồng** việc `</p>` đôi khi có thể lược bỏ một cách hợp lệ theo cú pháp với việc **lồng một `p` vào `p` khác**. Một `p` mới không phải là con hợp lệ của `p` đang mở.

### 3.4. `p` chứa danh sách `ul`: lỗi thường xuất hiện trong CMS

Markup không phù hợp:

```html
<p>
  Để bắt đầu khóa học, hãy:
  <ul>
    <li>Mở trình duyệt.</li>
    <li>Tạo tệp HTML.</li>
    <li>Kiểm tra trong DevTools.</li>
  </ul>
</p>
```

Parser **đóng `p` trước `ul`**. Danh sách không trở thành con của paragraph. Phần `</p>` sau danh sách có thể tạo thêm paragraph rỗng. Sửa:

```html
<p>Để bắt đầu khóa học, hãy:</p>
<ul>
  <li>Mở trình duyệt.</li>
  <li>Tạo tệp HTML.</li>
  <li>Kiểm tra trong DevTools.</li>
</ul>
```

Danh sách là một **khối nội dung riêng**, không phải một dòng chữ nằm trong paragraph.

### 3.5. `p` chứa heading hoặc table

Không đúng:

```html
<p>
  Thông tin khóa học
  <h2>Yêu cầu đầu vào</h2>
  <table>
    <tr><th>Yêu cầu</th><th>Chi tiết</th></tr>
    <tr><td>Thiết bị</td><td>Trình duyệt</td></tr>
  </table>
</p>
```

Heading và table không thuộc phrasing content của `p`. Parser sẽ xử lý chúng theo quy tắc khối/bảng và DOM không còn là một paragraph chứa mọi thứ như tác giả tưởng. Sửa:

```html
<p>Thông tin khóa học.</p>
<h2>Yêu cầu đầu vào</h2>
<table>
  <thead>
    <tr><th scope="col">Yêu cầu</th><th scope="col">Chi tiết</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">Thiết bị</th><td>Trình duyệt</td></tr>
  </tbody>
</table>
```

### 3.6. Không phải phần tử nào trong `p` cũng làm `p` tự đóng

```html
<p>
  Xem <a href="/tai-lieu">tài liệu học</a>,
  <strong>đọc kỹ hướng dẫn</strong>
  và <button type="button">Sao chép mã</button>.
</p>
```

Về mặt mô hình nội dung, `a`, `strong`, `button` có thể thuộc phrasing content (với những ràng buộc riêng cho tương tác), nên chúng **không tự động** giống `div` hay `ul`. Tuy nhiên, một `button` chỉ có chữ mà không có hành vi “Sao chép mã” sẽ không thực hiện tác vụ; đó là vấn đề **chức năng**, không phải riêng lỗi paragraph.

**Đừng xây quy tắc “mọi nút đều phá p”**. Hãy đánh giá **content model và lồng tương tác**, không suy từ cách CSS hiển thị inline/block.

## 4. Nguyên nhân thường làm `p` đóng ngầm

Trong *in body insertion mode*, nhiều token mở phần tử cấp khối làm parser đóng `p` đang mở trong button scope trước khi xử lý token mới.

| Gặp phần tử trong `p` | Khuynh hướng của HTML parser | Cách sửa của tác giả |
| --- | --- | --- |
| `div` | Đóng paragraph trước khi chèn div. | Đặt div **sau** `</p>`. |
| `section`/`article` | Đóng paragraph trước vùng mới. | Dùng vùng làm khối chứa, đặt `p` bên trong khi thích hợp. |
| `h1`–`h6` | Heading không nằm trong paragraph. | Đóng `p`, rồi đặt heading riêng. |
| `ul`/`ol` | Danh sách không phải con của paragraph. | Tách thành `p` và list anh em. |
| `table` | Bảng không ở trong paragraph. | Đóng `p` trước bảng. |
| Một `p` mở mới | Paragraph trước được kết thúc. | Viết các `p` độc lập. |
| `span`/`em`/`strong` | Thường là phrasing content. | Dùng được nếu các ràng buộc khác được đáp ứng. |
| `a[href]` | Thường là phrasing content. | Không lồng thêm tương tác không được phép bên trong link. |
| `button` | Là phrasing content nhưng có quy tắc con riêng. | Không đặt button/nội dung tương tác bị cấm bên trong button. |

### 4.1. `section` khác `p`: trách nhiệm của container

Nếu muốn một “khối ghi chú” gồm tiêu đề, đoạn văn và danh sách, `section` hoặc `aside` (theo mục đích thực) có thể là container phù hợp hơn `p`:

```html
<section aria-labelledby="preparation-title">
  <h2 id="preparation-title">Chuẩn bị trước khi học</h2>
  <p>Hãy chuẩn bị những công cụ sau:</p>
  <ul>
    <li>Trình duyệt hiện đại.</li>
    <li>Trình soạn thảo mã nguồn.</li>
  </ul>
</section>
```

`section` chứa nhiều khối nội dung có quan hệ chủ đề; `p` chỉ biểu diễn **một đoạn văn**. Dùng container đúng vai trò giúp DOM lẫn cây heading dễ hiểu.

### 4.2. Đừng suy từ tên class hoặc `display:block`

```html
<p>
  Nội dung
  <span class="block-note">Ghi chú</span>
</p>
```

```css
.block-note {
  display: block;
}
```

`span` vẫn là phần tử phrasing trong HTML dù CSS làm nó tạo hộp block. CSS **không thay đổi thuật toán HTML parser hoặc content model**. Ngược lại, đặt `display:inline` cho một `div` **không** làm `div` trở thành con hợp lệ của `p` trong nguồn HTML.

### 4.3. Phần mềm soạn thảo nội dung dễ sinh paragraph bọc block

Một CMS hoặc trình soạn thảo WYSIWYG có thể vô tình tạo:

```html
<p>Giới thiệu bảng thống kê:
<table>...</table>
</p>
```

Đừng chỉ xem bản preview. Hãy xem **HTML thực sự được server xuất ra**, chạy validator và so sánh DOM. Cần sửa bước sinh HTML để kết thúc `p` trước bảng, thay vì dùng JavaScript dọn DOM sau khi tải.

## 5. Parser xử lý bảng khác nhiều phần tử thông thường

`<table>` có mô hình nội dung chuyên biệt. Bảng dữ liệu cần có hàng và ô được tổ chức bằng các phần tử phù hợp:

- `<caption>`: chú thích/tiêu đề bảng, khi được sử dụng.
- `<colgroup>` và `<col>`: thông tin nhóm cột khi cần.
- `<thead>`: nhóm hàng tiêu đề.
- `<tbody>`: nhóm hàng thân bảng.
- `<tfoot>`: nhóm hàng chân bảng.
- `<tr>`: một hàng.
- `<th>` và `<td>`: ô tiêu đề và ô dữ liệu.

Một mẫu rõ ràng:

```html
<table>
  <caption>Điểm thực hành HTML</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc tài liệu</th>
      <td>9</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>8</td>
    </tr>
  </tbody>
</table>
```

Với cấu trúc này, DOM dễ dự đoán, bảng có nhãn và những ô `th` mô tả quan hệ hàng/cột. Đây cũng là nền tảng để trình đọc màn hình hiểu dữ liệu.

### 5.1. `<tbody>` có thể xuất hiện dù source không viết

Nguồn HTML:

```html
<table id="scores">
  <tr>
    <th>Họ tên</th>
    <th>Điểm</th>
  </tr>
  <tr>
    <td>Lan</td>
    <td>9</td>
  </tr>
</table>
```

Khi parser gặp `tr` trực tiếp trong ngữ cảnh bảng phù hợp, nó có thể **tạo một `tbody` ngầm**, rồi đặt các hàng bên trong. DOM thường được thấy trong **Elements**:

```html
<table id="scores">
  <tbody>
    <tr>
      <th>Họ tên</th>
      <th>Điểm</th>
    </tr>
    <tr>
      <td>Lan</td>
      <td>9</td>
    </tr>
  </tbody>
</table>
```

Đây không phải “DOM giả”; `tbody` là một phần tử thực trong cây sau khi parse.

Kiểm tra:

```js
const table = document.querySelector("#scores");

console.log(table.querySelector("tbody") !== null);
// true khi trình duyệt phân tích markup trên như tài liệu HTML.

console.log(table.querySelector(":scope > tr"));
// null: tr nằm trong tbody, không còn là con trực tiếp của table.

console.log(table.rows.length);
// 2: bảng vẫn có hai hàng.
```

**Tác động thực tế:** CSS selector `table > tr` có thể không áp dụng cho markup được parser xây theo cách này. JavaScript giả định `table.children[0]` là `tr` cũng có thể sai.

Sửa tốt: **khai báo `tbody` (và `thead` nếu cần)** trong nguồn, rồi truy vấn đúng cấu trúc.

```css
/* Rõ mục tiêu hơn khi tbody hiện diện. */
table > tbody > tr:nth-child(even) {
  background-color: #f2f6f8;
}
```

### 5.2. Khác biệt giữa parse HTML và dùng API DOM

Nếu script làm:

```js
const table = document.createElement("table");
const row = document.createElement("tr");
table.append(row);
```

Đây là thao tác **DOM API**, không phải trình phân tích HTML từ văn bản. `append()` **không tự chèn `tbody`** chỉ vì bạn thêm `tr` vào `table` bằng API. Cây DOM có thể chứa quan hệ khác cấu trúc được parser tự sửa từ HTML source.

Ngược lại:

```js
const host = document.createElement("div");
host.innerHTML = '<table><tr><td>A</td></tr></table>';
```

`innerHTML` dùng **HTML fragment parsing**, nên khi xử lý markup bảng nó có thể tạo `tbody` theo quy tắc parser. **Không đồng nhất** việc chèn node đã tạo sẵn với việc parse một chuỗi HTML.

Lý do nên viết HTML đúng ngay từ đầu không phải vì mọi API DOM đều tự sửa sai, mà vì **parser và các thao tác DOM có quy tắc khác nhau**.

## 6. Foster parenting: văn bản có thể bị chuyển ra trước bảng

Đây là một trong những hành vi gây bất ngờ nhất của HTML parser.

Trong ngữ cảnh phân tích bảng, nội dung không được phép ở một số vị trí (chẳng hạn văn bản không phải khoảng trắng hoặc phần tử khối thông thường) có thể được xử lý bằng cơ chế **foster parenting**. Nói đơn giản, parser có thể tìm một vị trí **bên ngoài bảng**, thường **ngay trước `table` trong cha của bảng**, để chèn nội dung.

### 6.1. Ví dụ văn bản lạc giữa `table` và `tr`

Nguồn:

```html
<section id="report">
  <h2>Thống kê học viên</h2>
  <table id="registration-table">
    Tổng số đăng ký
    <tr>
      <th>Tháng</th>
      <th>Số người</th>
    </tr>
    <tr>
      <td>Tháng 1</td>
      <td>120</td>
    </tr>
  </table>
</section>
```

Tác giả có thể tưởng chữ “Tổng số đăng ký” là một phần tiêu đề *bên trong bảng*. Nhưng chuỗi đó không được đặt trong `caption`, `th` hay `td`, vì vậy parser trong table mode có thể **đẩy chữ ra ngoài bảng**.

DOM giản lược thường gặp (lược bỏ các text node chỉ có khoảng trắng):

```text
section#report
├── h2
│   └── "Thống kê học viên"
├── "Tổng số đăng ký"
└── table#registration-table
    └── tbody
        ├── tr
        │   ├── th "Tháng"
        │   └── th "Số người"
        └── tr
            ├── td "Tháng 1"
            └── td "120"
```

Hệ quả:

- Dòng “Tổng số đăng ký” có thể xuất hiện **phía trước** bảng.
- `table.textContent` không nhất thiết chứa chuỗi “Tổng số đăng ký”.
- `table.querySelector("caption")` vẫn trả `null` nếu chưa có `caption`.
- CSS tạo kiểu riêng cho `table caption` sẽ không áp dụng cho một text node nằm ngoài bảng.

### 6.2. Sửa bằng `caption` hoặc văn bản ngoài bảng có chủ đích

Nếu đó là **tên của bảng**, dùng `caption`:

```html
<section id="report">
  <h2>Thống kê học viên</h2>
  <table id="registration-table">
    <caption>Tổng số đăng ký theo tháng</caption>
    <thead>
      <tr>
        <th scope="col">Tháng</th>
        <th scope="col">Số người</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Tháng 1</th>
        <td>120</td>
      </tr>
    </tbody>
  </table>
</section>
```

Nếu chữ là **giải thích bên ngoài**, đặt trong `p` trước bảng:

```html
<p>
  Dữ liệu dưới đây là số đăng ký minh họa, không phải số thực tế.
</p>
<table>
  <caption>Số đăng ký theo tháng</caption>
  <tbody>
    <tr><th scope="row">Tháng 1</th><td>120</td></tr>
  </tbody>
</table>
```

Nội dung được đặt **chủ động** ở nơi đúng ý nghĩa, thay vì phụ thuộc parser di chuyển.

### 6.3. `div` trong `table` có thể trở thành anh em của bảng

Nguồn:

```html
<div id="table-container">
  <table id="prices">
    <div class="table-note">Đơn vị: nghìn đồng.</div>
    <tr>
      <th>Gói</th>
      <th>Giá</th>
    </tr>
    <tr>
      <td>Cơ bản</td>
      <td>150</td>
    </tr>
  </table>
</div>
```

`div.table-note` không phải con hợp lệ ở vị trí trực tiếp bên trong bảng. Khi parser xử lý như HTML source, phần tử này có thể được **chèn ra trước `table#prices`**:

```text
div#table-container
├── div.table-note
│   └── "Đơn vị: nghìn đồng."
└── table#prices
    └── tbody
        ├── tr ...
        └── tr ...
```

Nếu script sau đó chạy:

```js
const table = document.querySelector("#prices");

console.log(table.querySelector(".table-note"));
// null trong kết quả parse điển hình.

console.log(document.querySelector("#table-container > .table-note"));
// Có thể tìm được ghi chú đã bị chuyển ra trước table.
```

Để ghi chú **thuộc về bảng**, hãy cân nhắc `caption` hoặc một văn bản mô tả có liên kết với bảng theo cấu trúc phù hợp. Để ghi chú **ở ngoài**, hãy đặt nó ngoài `table` ngay trong nguồn.

### 6.4. Khoảng trắng trong bảng và văn bản thường khác nhau

Đừng áp dụng phát biểu cực đoan “mọi text node trong bảng đều bị chuyển ra ngoài”. Khi parser xử lý nội dung văn bản ở chế độ bảng, các **ký tự khoảng trắng** có thể được giữ theo một số quy tắc, trong khi **văn bản không phải khoảng trắng** có thể kích hoạt foster parenting.

Vì vậy:

```html
<table>
  <tr>
    <td>A</td>
  </tr>
</table>
```

có thể tạo những **text node chỉ gồm xuống dòng/space** ở những vị trí DOM; các node đó không phải lỗi hiển thị. Khi kiểm tra DOM:

- `children` chỉ trả **element nodes**, tiện để xem bảng có những phần tử nào.
- `childNodes` có cả text nodes và comment nodes.
- `textContent` nối chữ của tất cả descendants, kể cả khoảng trắng.
- Không kết luận cấu trúc chỉ dựa trên số lượng `childNodes`.

### 6.5. Table mode không “cho phép” nội dung sai chỉ vì parser sửa nó

Foster parenting là **quy tắc phục hồi**, không phải cú pháp hợp lệ để đặt một đoạn văn hay `div` trong `table`. Trang có thể được trình bày trông tương đối đúng ở một browser, nhưng:

1. DOM khác ý định và code CSS/JS dễ chọn sai node.
2. Thứ tự đọc có thể thay đổi.
3. Caption/row/column semantics bị thiếu hoặc sai.
4. HTML validator vẫn có thể báo lỗi cấu trúc.

**Giải pháp:** sử dụng mô hình bảng đúng, không phụ thuộc khả năng tự sửa của trình duyệt.

## 7. Những sai sót bảng thường đi kèm nhau

### 7.1. Bỏ `tbody` không luôn là lỗi nhưng có thể gây bất ngờ

```html
<table>
  <tr><td>A</td></tr>
</table>
```

Trong nguồn HTML, một số thẻ nhóm có thể được lược bỏ theo quy tắc parser, nhưng **DOM vẫn có thể có `tbody`**. Đó là lý do nên **khai báo rõ `tbody`** trong những ví dụ dạy học và hệ thống cần truy vấn DOM dễ bảo trì.

Tránh dùng selector `table > tr` cho cấu trúc được parse từ nguồn khi bạn muốn xử lý các hàng trong `tbody`.

### 7.2. Dùng `th` thay vì `td` khi là tiêu đề

```html
<table>
  <caption>Điểm HTML</caption>
  <thead>
    <tr>
      <th scope="col">Học viên</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Lan</th>
      <td>9</td>
    </tr>
  </tbody>
</table>
```

`th` và `scope` giúp công nghệ hỗ trợ hiểu ô tiêu đề. Một parser có thể tự sửa vị trí vài token nhưng **không thể tự đoán chính xác ý nghĩa dữ liệu để đổi mọi `td` thành `th`**.

### 7.3. Đừng dùng bảng để tạo bố cục tổng thể

Mô hình bảng thích hợp cho **dữ liệu có quan hệ hàng/cột**, không phải để ép header, sidebar và footer vào ô. Dùng `header`, `nav`, `main`, `aside`, `footer` và CSS bố cục khi ý nghĩa là bố cục trang. Điều này giảm cả lỗi parser lẫn rắc rối cho thứ tự đọc.

### 7.4. Không lồng `table` mới trực tiếp trong `tr` hoặc `table`

Nếu cần bảng bên trong một ô, đặt bảng trong **`td` hoặc `th` phù hợp**, không đặt trực tiếp dưới `tr`:

```html
<table>
  <tbody>
    <tr>
      <th scope="row">Chi tiết</th>
      <td>
        <table>
          <caption>Chỉ số bổ sung</caption>
          <tbody>
            <tr><th scope="row">A</th><td>1</td></tr>
          </tbody>
        </table>
      </td>
    </tr>
  </tbody>
</table>
```

Bảng lồng nhau chỉ nên dùng khi dữ liệu thật sự có cấu trúc đó. Nó làm việc điều hướng bằng công nghệ hỗ trợ phức tạp hơn; thường một bảng phẳng hoặc một đoạn văn/danh sách sẽ dễ hiểu hơn.

## 8. Lồng `a`, `button` và phần tử tương tác: hai kiểu sai khác nhau

**Interactive content** bao gồm những phần tử người dùng có thể kích hoạt hoặc nhập thông tin, chẳng hạn liên kết có `href`, nút, trường form, một số phần tử media có controls, v.v. Những phần tử này có các **ràng buộc lồng nhau** riêng.

Khi viết markup sai, có thể xảy ra **hai nhóm hậu quả**:

1. **Parser tự thay cấu trúc**: ví dụ lồng hai liên kết `a` hoặc hai nút `button` trong ngữ cảnh HTML parser thông thường.
2. **DOM vẫn lồng nhưng không hợp lệ về ngữ nghĩa**: ví dụ liên kết chứa nút, hoặc nút chứa liên kết. Parser không nhất thiết tách chúng ra, nhưng hành vi click, focus và tên truy cập trở nên khó dự đoán và không phù hợp content model.

**Không được suy luận “trình duyệt giữ DOM như source” đồng nghĩa markup đúng.**

### 8.1. Liên kết `a` lồng `a`: parser sửa cấu trúc

Nguồn HTML không phù hợp:

```html
<div id="links">
  <a href="/khoa-hoc">
    Khóa học
    <a href="/khoa-hoc/html">HTML cơ bản</a>
  </a>
</div>
```

Một `a` có `href` không được chứa một `a` tương tác khác theo mô hình nội dung HTML. Trong chế độ phân tích thông thường, khi gặp token mở một `a` mới đang có `a` liên quan trên stack/active formatting elements, parser áp dụng cơ chế phục hồi (liên quan đến **adoption agency algorithm**) thay vì tạo một liên kết hợp lệ bên trong liên kết khác.

DOM **không có hai liên kết lồng đúng như tác giả tưởng**; thường các liên kết trở thành anh em hoặc được tái cấu trúc theo ngữ cảnh. Tác động cụ thể với text node và các phần tử định dạng xung quanh có thể phức tạp, nên phải **xem DOM thực tế** thay vì giả định toàn bộ markup được giữ.

Giải pháp đúng khi có hai đích điều hướng:

```html
<nav aria-label="Khóa học">
  <ul>
    <li><a href="/khoa-hoc">Tất cả khóa học</a></li>
    <li><a href="/khoa-hoc/html">HTML cơ bản</a></li>
  </ul>
</nav>
```

Mỗi liên kết có **vùng click, tên và đích đến rõ ràng**.

### 8.2. Nút `button` lồng `button`: nút trước có thể bị đóng sớm

Nguồn:

```html
<div id="actions">
  <button id="outer" type="button">
    Lưu
    <button id="inner" type="button">Hủy</button>
  </button>
</div>
```

Trong ngữ cảnh **in body**, khi gặp token mở `button` mới trong khi một `button` đang trong phạm vi, parser thực hiện quy tắc phục hồi để **đóng nút đang mở**, rồi tạo nút mới. DOM đơn giản điển hình:

```text
div#actions
├── button#outer
│   └── "Lưu"
└── button#inner
    └── "Hủy"
```

`</button>` cuối trong source có thể trở thành token đóng dư được bỏ qua. Đừng dùng hành vi phục hồi này như cách “viết tắt” hai nút.

Sửa:

```html
<div class="actions">
  <button type="submit">Lưu</button>
  <button type="button">Hủy</button>
</div>
```

Nếu các nút nằm trong form, `type` phải phản ánh đúng mục đích: `submit` gửi biểu mẫu, `button` thực hiện hành động tại chỗ qua script hoặc cơ chế ứng dụng. **Hủy** có thể là liên kết điều hướng nếu mục đích là rời trang, thay vì một nút không có handler.

### 8.3. `a` chứa `button` hoặc `button` chứa `a`: có thể giữ DOM nhưng vẫn sai

Phản ví dụ thường gặp trong card sản phẩm:

```html
<a href="/san-pham/123" class="card">
  <h2>Tên sản phẩm</h2>
  <button type="button">Thêm vào giỏ</button>
</a>
```

Đây là lỗi **lồng nội dung tương tác**: một `a[href]` không được có interactive content descendant. Browser có thể giữ nút bên trong liên kết ở DOM, nhưng người dùng có thể gặp:

- Không rõ nhấn nút có kích hoạt luôn liên kết cha không.
- Event click nổi bọt qua các phần tử, gây tác dụng ngoài ý muốn.
- Thứ tự focus và tên của liên kết/nút bị khó hiểu.
- Người dùng điều khiển bằng bàn phím hoặc công nghệ hỗ trợ gặp hành vi không nhất quán.

Tương tự, đặt `<a href>` bên trong `<button>` cũng không hợp lệ về mô hình tương tác; không thể “chữa” chỉ bằng cách đặt CSS `display:block` hoặc `pointer-events`.

Sửa thành **các phần tử độc lập**:

```html
<article class="product">
  <h2>
    <a href="/san-pham/123">Tên sản phẩm</a>
  </h2>
  <p>Mô tả ngắn sản phẩm.</p>

  <form action="/gio-hang" method="post">
    <input type="hidden" name="product_id" value="123">
    <button type="submit">Thêm vào giỏ</button>
  </form>
</article>
```

Liên kết **đi đến trang sản phẩm**; nút **gửi thao tác thêm vào giỏ**. Backend phải kiểm tra yêu cầu, quyền, giá trị và cơ chế bảo vệ request khi áp dụng; form này chỉ là markup ví dụ.

### 8.4. Sự kiện JavaScript không làm markup sai thành đúng

Một số mã cố sửa click lồng bằng:

```js
button.addEventListener("click", (event) => {
  event.stopPropagation();
});
```

`stopPropagation()` chỉ ảnh hưởng **lan truyền sự kiện** theo cơ chế DOM; nó không:

- Chuyển phần tử tương tác thành con hợp lệ theo HTML.
- Sửa tên truy cập hoặc thứ tự focus của cấu trúc.
- Bảo đảm chặn mọi default action hoặc sự kiện từ kích hoạt bằng bàn phím.
- Tạo đường thao tác đáng tin cậy khi JavaScript không chạy.

Nếu cấu trúc sai, **sửa HTML** trước; dùng JavaScript để thực hiện những hành vi hợp lệ sau đó.

## 9. Form lồng form: parser có thể bỏ thẻ mở ở bên trong

Một `<form>` không được chứa một `<form>` con. Lỗi này dễ xuất hiện khi:

- Trang có một form lớn bọc toàn bộ dashboard.
- Component con tự thêm form tìm kiếm, form lọc hoặc form thêm vào giỏ.
- Template từ server tạo form cho từng hàng nhưng được đặt trong một form cha.

### 9.1. Ví dụ lồng hai form không hợp lệ

Nguồn:

```html
<div id="forms-container">
  <form id="profile-form" action="/ho-so" method="post">
    <label for="profile-name">Tên</label>
    <input id="profile-name" name="name">

    <form id="search-form" action="/tim-kiem" method="get">
      <label for="search-query">Tìm kiếm</label>
      <input id="search-query" name="q">
      <button type="submit">Tìm</button>
    </form>

    <button type="submit">Lưu hồ sơ</button>
  </form>
</div>
```

Trong luồng phân tích HTML thông thường khi không có template đặc biệt, parser có cơ chế **form element pointer**. Nếu một form đã hoạt động và gặp token mở `<form>` khác, **token mở form bên trong có thể bị bỏ qua** thay vì tạo phần tử `form#search-form` như tác giả tưởng. Token `</form>` tiếp theo lại có thể **kết thúc form trước đó**.

Hệ quả cần kiểm tra:

- `document.getElementById("search-form")` có thể trả `null` vì form thứ hai không được tạo.
- Ô tìm kiếm và nút “Tìm” có thể thuộc form **Lưu hồ sơ** thay vì form GET tìm kiếm.
- Nút “Lưu hồ sơ” có thể nằm **ngoài form** sau khi token đóng form bị xử lý.
- Gửi form có thể tới **action/method không mong muốn**, thậm chí không gửi khi người dùng nhấn nút.

Đừng chỉ nhìn sự sắp xếp các input và nút trên màn hình rồi nghĩ chúng thuộc đúng form.

### 9.2. Kiểm tra quan hệ form owner

Với form và nút ở ví dụ, dùng:

```js
const searchInput = document.querySelector("#search-query");
const searchButton = document.querySelector("#forms-container button");

console.log(searchInput?.form?.id);
console.log(searchButton?.form?.id);
console.log(document.getElementById("search-form"));
```

`input.form` và `button.form` phản ánh **form owner thực tế** sau khi DOM hình thành; với cấu trúc sai, kết quả có thể không giống dự đoán từ source. Một nút nằm trong `div` vẫn có thể liên kết tới form bằng cơ chế riêng của HTML; cần đánh giá **form owner thực**, không dùng sự gần nhau trên màn hình làm bằng chứng.

### 9.3. Sửa bằng hai form độc lập

```html
<section aria-labelledby="profile-title">
  <h2 id="profile-title">Hồ sơ</h2>
  <form id="profile-form" action="/ho-so" method="post">
    <label for="profile-name">Tên</label>
    <input id="profile-name" name="name">
    <button type="submit">Lưu hồ sơ</button>
  </form>
</section>

<section aria-labelledby="search-title">
  <h2 id="search-title">Tìm kiếm</h2>
  <form id="search-form" action="/tim-kiem" method="get">
    <label for="search-query">Từ khóa</label>
    <input id="search-query" name="q">
    <button type="submit">Tìm</button>
  </form>
</section>
```

Hai form cùng cấp, có `action`/`method` riêng, điều khiển và nhãn rõ nghĩa.

### 9.4. Nếu giao diện cần nút nằm ngoài form thì sao?

HTML có thuộc tính `form` trên các điều khiển hỗ trợ, cho phép liên kết một điều khiển với form bằng **ID** ngay cả khi không nằm bên trong form:

```html
<form id="checkout" action="/thanh-toan" method="post">
  <label for="customer-name">Tên người nhận</label>
  <input id="customer-name" name="customer_name" required>
</form>

<button type="submit" form="checkout">
  Gửi thông tin thanh toán
</button>
```

Nút này có **form owner là `#checkout`** dù đứng ngoài phần tử form. Đây là cơ chế HTML hợp lệ khi sử dụng đúng, **không phải lý do để lồng hai form**. Nếu làm việc với `form`/ID, đừng để ID trùng; phải kiểm tra `button.form` và luồng gửi.

## 10. Label và tương tác lồng: có thể sai dù DOM giữ nguyên

Phần tử `<label>` có mô hình tương tác riêng. Đặt liên kết hoặc nút không liên quan bên trong label của một ô khác có thể khiến người dùng nhấn/đọc nhầm:

```html
<!-- Không nên: điều khiển độc lập trong label của checkbox. -->
<label>
  <input type="checkbox" name="agreement">
  Tôi đồng ý
  <button type="button">Xem thêm</button>
</label>
```

Ở đây, người dùng có thể không biết click vào chữ “Xem thêm” sẽ làm gì, label có thể kích hoạt checkbox theo quy tắc riêng và nút có thể nhận sự kiện khác. Dù parser không nhất thiết tách `button` ra như khi lồng `button` trong `button`, đây không phải cấu trúc nên dùng cho hai tác vụ độc lập.

Sửa:

```html
<div class="agreement">
  <label>
    <input type="checkbox" name="agreement">
    Tôi đồng ý với điều khoản sử dụng.
  </label>
  <a href="/dieu-khoan">
    Đọc điều khoản sử dụng
  </a>
</div>
```

Nếu nội dung điều khoản rất quan trọng, không ẩn nó chỉ trong một widget khó tìm; người dùng cần có đường đọc tài liệu trước khi đồng ý.

### 10.1. Nút gửi biểu mẫu trong liên kết không trở thành “liên kết kiêm nút”

```html
<!-- Không hợp lệ, không có hai chức năng ghép thành một điều khiển tốt. -->
<a href="/gio-hang">
  <button type="submit">Mua ngay</button>
</a>
```

Hãy hỏi **hành động thực sự là gì**:

- Nếu đi đến trang giỏ hàng: `<a href="/gio-hang">Mở giỏ hàng</a>`.
- Nếu gửi một form mua hàng: `<button type="submit">Mua ngay</button>` bên trong form.
- Nếu cần hai hành động: tạo hai điều khiển độc lập.

**Tên truy cập** cũng phải khớp hành động. Đừng dùng một nút tên “Mua ngay” nhưng kết quả chỉ đi tới trang tham khảo không thực hiện mua.

### 10.2. Khi đóng/mở thẻ sai còn tác động tới text click được

Giả sử bạn định làm toàn bộ một card thành một liên kết, rồi thêm liên kết khác bên trong. Parser có thể sửa `a` lồng nhau và **vùng link thực tế khác vị trí hiển thị**. Điều đó ảnh hưởng người dùng touch, bàn phím và điều khiển bằng giọng nói.

Giải pháp ưu tiên thường là đặt một **liên kết chính** vào tiêu đề card và các điều khiển khác làm anh em:

```html
<article class="course-card">
  <h2>
    <a href="/khoa-hoc/html-co-ban">
      HTML cơ bản
    </a>
  </h2>
  <p>Học cấu trúc trang, biểu mẫu và ngữ nghĩa.</p>
  <a href="/khoa-hoc/html-co-ban/chuong-trinh">
    Xem chương trình học
  </a>
</article>
```

Với mỗi liên kết, người dùng biết **đích đến**, và không cần dùng kỹ thuật chồng link CSS lên toàn card.

## 11. Ma trận: những lỗi nào parser thường sửa và những lỗi nào phải tự sửa?

| HTML nguồn có vấn đề | Hành vi parser thường gặp | Rủi ro chính | Cách khắc phục |
| --- | --- | --- | --- |
| `p > div` | Đóng `p` trước `div`. | Text và phần tử không còn cùng paragraph; `p` rỗng. | Tách `p` và `div`. |
| `p > ul` | Đóng `p` trước `ul`. | Danh sách nằm ngoài paragraph. | `p` kết thúc trước danh sách. |
| `p > p` | Paragraph trước được kết thúc trước cái sau. | DOM khác quan hệ tác giả tưởng. | Viết các paragraph anh em. |
| `table > tr` trong HTML source | Có thể chèn `tbody`. | Selector `table > tr` sai. | Khai báo `tbody` và selector phù hợp. |
| Văn bản thường trực tiếp dưới `table` | Foster parenting, thường chuyển ra trước bảng. | Caption/giải thích ra khỏi bảng. | `caption` hoặc `p` ngoài bảng. |
| `table > div` | Div có thể bị chèn ra ngoài bảng. | CSS/JS không tìm thấy con mong muốn. | Không đặt div trực tiếp trong table. |
| `a > a` | Parser sửa cấu trúc, thường tách liên kết. | Vùng click và DOM không như nguồn. | Hai link riêng. |
| `button > button` | Nút trước thường bị đóng sớm. | DOM thành hai nút độc lập. | Hai nút anh em. |
| `a > button` | DOM có thể vẫn lồng. | Tương tác lồng không hợp lệ, dễ xung đột click/focus. | Tách link và nút. |
| `button > a[href]` | DOM có thể vẫn lồng. | Tên/vùng kích hoạt/keyboard không rõ. | Chọn đúng hành động, tách điều khiển. |
| `form > form` | Form trong có thể bị bỏ qua; thẻ đóng ảnh hưởng form ngoài. | Gửi sai form hoặc nút ngoài form. | Hai form riêng. |
| `label` có điều khiển độc lập không liên quan | DOM có thể vẫn còn. | Nhãn và hành vi kích hoạt gây nhầm lẫn. | Để điều khiển khác ngoài label. |

Một nguyên tắc rất quan trọng: **“Không thấy DOM được sửa” không có nghĩa source hợp lệ; “thấy DOM được sửa” không có nghĩa parser đảm bảo đúng chức năng.**

## 12. HTML source, DOM được parse và DOM do JavaScript tạo

Để debug đúng, phải biết **đang nhìn tầng nào**.

### 12.1. “View Source” không giống “Elements”

Trong công cụ trình duyệt:

- **View Page Source** thường hiển thị markup nguồn được nhận, không phải bản mô tả tất cả thay đổi đã áp dụng lên DOM.
- **DevTools → Elements** hiển thị **DOM hiện tại**, đã qua parser và có thể đã bị JavaScript sửa đổi.
- **Network → Response** cho biết body phản hồi HTML từ server cho một request được kiểm tra, hữu ích khi cần xác định markup do server tạo.
- **Console** có thể truy vấn quan hệ cha/con và số node thực sau parse.

Đối với bảng `<tbody>` ngầm, bạn có thể thấy **source không có `tbody` nhưng Elements có `tbody`**. Đối với `<div>` nằm trong `p`, Elements có thể cho thấy paragraph đã kết thúc sớm.

### 12.2. `innerHTML` gọi một bộ phân tích fragment

```html
<div id="host"></div>
```

```js
const host = document.querySelector("#host");

host.innerHTML = "<p>Trước<div>Sau</div></p>";

console.log(host.querySelector("p > div"));
// null: parser không xây div làm con hợp lệ của p.
```

`innerHTML` không chỉ “dán chữ nguyên trạng vào trang”; nó **phân tích chuỗi HTML** trong ngữ cảnh phần tử đích. Vì thế những quy tắc như tự đóng `p` hoặc chèn `tbody` có thể xuất hiện khi dùng `innerHTML`.

Nhưng:

```js
const paragraph = document.createElement("p");
const block = document.createElement("div");

block.textContent = "Sau";
paragraph.append(block);

console.log(paragraph.querySelector("div") === block);
// true: DOM API có thể tạo quan hệ không phù hợp content model.
```

Đây là khác biệt **parser** so với **node insertion APIs**. DOM API không tự thực thi toàn bộ các giới hạn content model của HTML mỗi khi `append()` được gọi.

**Kết luận:** Một cây DOM có thể chứa quan hệ không hợp lệ do JavaScript dựng; việc nó tồn tại trong Elements không chứng minh markup là chuẩn. Ngược lại, source HTML sai có thể được parser sửa thành một DOM khác.

### 12.3. Đừng dùng `innerHTML` cho dữ liệu người dùng không tin cậy

```js
// Phản ví dụ: data có thể chứa markup không mong muốn.
host.innerHTML = userSuppliedText;
```

`innerHTML` phân tích chuỗi như HTML, có thể dẫn đến **HTML injection/XSS** khi không kiểm soát dữ liệu. Nếu chỉ hiển thị nội dung chữ, hãy dùng:

```js
host.textContent = userSuppliedText;
```

Khi thật sự phải render HTML từ nguồn không tin cậy, cần một cơ chế làm sạch và chính sách an toàn phù hợp. **Không dùng việc parser tự sửa thẻ `p`/`table` như một lớp bảo mật.**

### 12.4. `document.write()` và streaming có thêm rủi ro

`document.write()` có thể đưa chuỗi vào luồng phân tích HTML trong những bối cảnh nhất định, khiến cấu trúc phụ thuộc **thời điểm parser đang ở đâu**. Trong môi trường hiện đại, tránh dùng nó để chèn nội dung ứng dụng thông thường; ưu tiên HTML từ server hoặc DOM API có kiểm soát.

Nếu server gửi HTML theo luồng (*streaming*), parser vẫn có thể giữ **trạng thái đang mở** giữa các chunk. Đừng nghĩ cứ mỗi chunk kết thúc là đoạn văn hay bảng được tự đóng đúng nơi mong muốn. HTML cuối cùng phải có cấu trúc hợp lệ theo **một luồng tài liệu liên tục**.

### 12.5. `outerHTML` là bản tuần tự hóa DOM, không phải source nguyên gốc

```js
console.log(document.querySelector("#scores")?.outerHTML);
```

Nếu parser đã chèn `tbody`, `outerHTML` có thể chứa `<tbody>` dù source ban đầu không viết. Nếu JavaScript đã sửa node, `outerHTML` phản ánh **cây hiện tại**. Đừng dùng `outerHTML` làm bằng chứng về chính xác bytes server gửi.

### 12.6. Debug theo một thứ tự có kiểm soát

Khi thấy DOM lạ:

1. Lấy **source HTML** và xem phần đang nghi vấn.
2. Tạm **tắt JavaScript** trên môi trường thử nếu có thể.
3. Tải lại, xem **Elements** để xác định những thay đổi do parser.
4. Bật lại script, kiểm tra những thay đổi do DOM APIs.
5. Dùng DevTools Network để xác định server có gửi nội dung/fragment bất thường hay không.
6. Chạy HTML validator và kiểm tra bàn phím/công nghệ hỗ trợ.

Trình tự này giúp không gán nhầm **lỗi parser** cho JavaScript hoặc gán **lỗi JS** cho parser.

## 13. Kiểm tra DOM thực tế bằng Console

Một số đoạn JavaScript đọc cây DOM có thể giúp bạn nhìn thấy kết quả parser, thay vì tưởng tượng theo dấu thụt lề trong source.

### 13.1. Kiểm tra `p` có còn chứa khối không

Giả sử tài liệu có:

```html
<div id="paragraph-case">
  <p>Giới thiệu<div class="callout">Chi tiết</div></p>
</div>
```

Sau khi HTML được parse:

```js
const host = document.querySelector("#paragraph-case");
const callout = host.querySelector(".callout");

console.log(callout.parentElement === host);
// true trong ví dụ parse HTML thông thường.

console.log(host.querySelector("p > div"));
// null.

console.log(
  [...host.children].map((element) => element.tagName)
);
// Thường có ["P", "DIV", "P"] trong ví dụ này.
```

Điểm đáng chú ý: đoạn `<p>` rỗng cuối được parser phục hồi có thể không tạo ra khoảng cách nhìn thấy nếu CSS đặt margin bằng 0, nhưng nó vẫn là **node thật**.

### 13.2. Kiểm tra hàng bảng qua DOM API có sẵn

```html
<table id="marks">
  <tr><th>Họ tên</th><th>Điểm</th></tr>
  <tr><td>Minh</td><td>8</td></tr>
</table>
```

```js
const table = document.querySelector("#marks");

console.log(table.tBodies.length); // 1
console.log(table.rows.length);    // 2
console.log(table.rows[0].cells.length); // 2

console.log(table.querySelector(":scope > tbody") !== null);
// true khi table được parser xây theo nguồn trên.

console.log(table.querySelector(":scope > tr"));
// null.
```

`table.rows` là một API thuận tiện vì nó đưa danh sách hàng của bảng mà không buộc bạn đoán trước có `tbody` hay không. Dù vậy, khi viết CSS hoặc dựng markup, hãy dùng cấu trúc rõ ràng chứ không dựa vào phục hồi ngầm.

### 13.3. Kiểm tra nội dung foster parenting

```html
<div id="table-wrapper">
  <table id="simple-table">
    <div class="table-note">Số liệu minh họa</div>
    <tr><td>120</td></tr>
  </table>
</div>
```

```js
const wrapper = document.querySelector("#table-wrapper");
const note = wrapper.querySelector(".table-note");
const table = wrapper.querySelector("#simple-table");

console.log(note.parentElement === wrapper);
// true trong kết quả foster parenting điển hình.

console.log(note.closest("table"));
// null: note không còn nằm trong table.

console.log(
  [...wrapper.children].map((element) => element.tagName)
);
// Thường là ["DIV", "TABLE"].
```

Nếu code cũ dùng `table.querySelector(".table-note")`, nó sẽ không thấy ghi chú. Sửa **HTML source** để có `caption` hoặc `p` đúng vị trí, không chuyển sang truy vấn `wrapper` để che việc source sai.

### 13.4. Kiểm tra danh sách liên kết và nút

```js
// Các selector này tìm cấu trúc lồng tương tác đang có
// trong DOM tại thời điểm chạy. Chúng không kiểm chứng toàn bộ
// content model, cũng không nhìn được source trước khi parser sửa.

console.log(document.querySelectorAll("a[href] a[href]").length);
console.log(document.querySelectorAll("button button").length);
console.log(document.querySelectorAll("a[href] button").length);
console.log(document.querySelectorAll("button a[href]").length);
```

Nếu HTML parser đã **tách hai nút lồng nhau**, `button button` sẽ không còn tìm thấy quan hệ sai trong DOM, **dù source vẫn có lỗi**. Vì vậy cần kết hợp validator **trên source** với kiểm tra **trên DOM hiện tại**.

### 13.5. Kiểm tra form owner của nút và input

```js
for (const element of document.querySelectorAll(
  "input, select, textarea, button"
)) {
  console.log({
    tag: element.tagName,
    name: element.getAttribute("name"),
    type: element.getAttribute("type"),
    formId: element.form?.id ?? null
  });
}
```

Đây là cách nhìn nhanh điều khiển **thuộc form nào**. Nếu một nút “Lưu hồ sơ” có `formId: null` sau khi parser xử lý form lồng nhau, đó là dấu hiệu cần xem lại ranh giới form và các thẻ đóng.

### 13.6. Không nên lấy `innerText` làm bằng chứng về quan hệ DOM

`innerText` phản ánh văn bản theo một số quy tắc liên quan trình bày; `textContent` phản ánh nội dung text của node. Cả hai **không thay thế** các phép kiểm tra:

- `parentElement` để biết cha thực.
- `children` để biết phần tử con trực tiếp.
- `closest("table")` để biết phần tử có còn nằm trong bảng.
- `querySelector(":scope > tbody")` để kiểm tra nhóm hàng bảng trực tiếp.
- `form` để biết form owner.

Đừng kết luận “chữ vẫn hiển thị đủ nên parser không sửa gì”.

## 14. Hệ quả về khả năng tiếp cận

Markup sai đôi khi gây lỗi **không hiện ra trong bố cục**, nhưng quan trọng với người dùng bàn phím hoặc công nghệ hỗ trợ.

### 14.1. `p` đóng sớm làm thay đổi nhóm thông tin

Nếu một phần ghi chú định nằm trong paragraph nhưng bị parser chuyển ra ngoài, CSS margin hoặc ứng dụng dùng selector `p > .note` có thể không áp dụng. Người dùng đọc theo cấu trúc DOM có thể gặp thứ tự khác với dự kiến, và một script đánh dấu lỗi trong paragraph có thể không tìm thấy mục ghi chú.

Điểm cần nhớ: `p` không phải landmark, nên một paragraph bị đóng sớm **không nhất thiết làm trình đọc màn hình hỏng hoàn toàn**; hậu quả thực tế phụ thuộc văn bản, CSS, script và cấu trúc xung quanh. Nhưng không nên để markup sai chỉ vì bản xem thử vẫn đọc được.

### 14.2. Bảng thiếu cấu trúc làm mất quan hệ hàng/cột

Với bảng dữ liệu:

- `caption` cho biết bảng đang nói về điều gì.
- `th scope="col"` định nghĩa tiêu đề cột.
- `th scope="row"` định nghĩa tiêu đề hàng khi phù hợp.
- `thead`/`tbody` giúp nhóm dữ liệu rõ ràng.

Nếu bạn để dòng “Điểm thực hành” trực tiếp trong `table` và parser chuyển nó ra trước, dòng đó **không tự trở thành caption**. Người dùng công nghệ hỗ trợ có thể không nghe được tên bảng khi điều hướng giữa các bảng.

### 14.3. Liên kết lồng nhau làm vùng kích hoạt khó hiểu

Trong card có `a` lồng `a`, parser có thể sửa thành các liên kết khác dự kiến. Người dùng có thể:

- Tab qua số lượng liên kết khác tưởng tượng.
- Nghe tên liên kết thiếu ngữ cảnh.
- Kích hoạt một đích khác khi nhấn tại vị trí nhìn giống card.
- Khó dùng phần mềm điều khiển bằng giọng nói vì tên hiện và tên truy cập không thống nhất.

Đường sửa là **một liên kết cho một mục đích**, tên truy cập đúng đích đến, không lồng tương tác.

### 14.4. Nút lồng nút gây sai thứ tự focus

Khi parser biến `button#outer` và `button#inner` thành hai anh em, giao diện có thể trông như một nút lớn với nút nhỏ bên trong do CSS. Nhưng DOM lại có **hai nút** theo thứ tự Tab. Thiết kế focus bằng CSS/JS dựa vào quan hệ “nút con” sẽ sai.

Nên tạo những nút độc lập, đủ kích thước, có tên và thứ tự focus dễ dự đoán.

### 14.5. Form lồng nhau có thể làm gửi sai dữ liệu

Đây là hậu quả nghiêm trọng hơn vẻ ngoài:

- Nhấn **Tìm** có thể gửi dữ liệu tới endpoint lưu hồ sơ.
- Nút **Lưu** có thể không có form owner.
- Một ô `required` tưởng thuộc form tìm kiếm có thể cản thao tác lưu hồ sơ.
- Browser có thể validation tập điều khiển khác mong muốn.

Phải kiểm tra **`.form`, `.elements` và dữ liệu `FormData`** trong môi trường thử, đồng thời bảo đảm máy chủ không tin dữ liệu client.

### 14.6. ARIA không thể cứu mọi quan hệ sai

Viết:

```html
<button aria-label="Mua ngay">
  <a href="/san-pham/123">Thông tin sản phẩm</a>
</button>
```

không làm cấu trúc này hợp lệ. `aria-label` chỉ ảnh hưởng nguồn tên theo quy tắc tên truy cập khi áp dụng; nó **không thay HTML content model**, không làm hai điều khiển độc lập và không ngăn event bubbling.

**Ưu tiên HTML gốc đúng trước, bổ sung ARIA khi cần.**

## 15. Hệ quả cho CSS, script, tải tài nguyên và độ bền trang

HTML parser tạo DOM trước khi nhiều thao tác layout/logic diễn ra. Nếu DOM không như source, các tầng sau cũng có thể bị ảnh hưởng.

### 15.1. Selector CSS trở nên sai

```css
/* Có thể không khớp vì tbody được tạo ngầm. */
table > tr {
  border-bottom: 1px solid #ccc;
}

/* Phù hợp với bảng có tbody rõ ràng. */
table > tbody > tr {
  border-bottom: 1px solid #ccc;
}
```

Tương tự, CSS dựa vào `p > .notice` sẽ không khớp khi `notice` là `div` đã bị parser đưa ra ngoài paragraph.

### 15.2. Event listener gắn sai target

```js
// Phản ví dụ khi source có button lồng button:
const outer = document.querySelector("#outer");
const inner = outer?.querySelector("#inner");

console.log(inner); // có thể null vì parser đã tách chúng.
```

Nếu code giả định `inner` nằm trong `outer`, handler có thể không được gắn hoặc gây lỗi truy cập `null`. Cách giải quyết là **markup hai nút độc lập**, rồi chọn chúng bằng ID/class đúng.

### 15.3. Nội dung có thể di chuyển trước tài nguyên cần tải

Foster parenting là cơ chế **xây cây**, không phải một cách trì hoãn/tăng tốc request. Nếu có `img` hoặc `iframe` ở vị trí sai trong bảng, parser có thể tạo node ở vị trí khác; thời điểm tải tài nguyên còn phụ thuộc loại tài nguyên, trình duyệt và quy tắc tải. **Đừng sử dụng markup sai để điều khiển mạng hoặc vị trí render.**

Nếu iframe/video/ảnh là quan trọng, đặt chúng trong cấu trúc hợp lệ, cung cấp tên/thay thế phù hợp và kiểm tra Network khi tải chậm hoặc lỗi.

### 15.4. Parser phục hồi không đảm bảo server nhận dữ liệu đúng

Biểu mẫu sai nesting có thể gửi sai tập input hoặc sai method/action. Máy chủ phải tiếp tục:

- Kiểm tra dữ liệu đầu vào.
- Xác minh quyền và phiên.
- Thực hiện CSRF protection khi áp dụng.
- Không dựa vào việc client đã chạy validation.

Sửa DOM là điều kiện cần để giao diện đáng tin; nó **không thay thế bảo mật phía server**.

### 15.5. Khi JavaScript không chạy, HTML đúng càng quan trọng

Trong một trang dùng progressive enhancement:

1. Heading, đoạn văn, danh sách, bảng dữ liệu và link đã có trong response.
2. Các form có `action`, `method`, nhãn và nút submit thật.
3. Script chỉ tăng cường phản hồi, không độc quyền việc sửa DOM sai nguồn.

Nếu giải pháp hiện tại cần JavaScript “đưa ghi chú trở lại vào bảng” hoặc “làm cho nút lồng nút hoạt động”, hãy sửa **HTML được phát ra từ đầu** để người dùng vẫn có cấu trúc đúng khi script không hoạt động.

## 16. Ví dụ hoàn chỉnh: trang báo cáo khóa học với DOM hợp lệ

Giả định trang có bốn nhiệm vụ:

1. Giới thiệu khóa HTML cơ bản.
2. Hiển thị bảng **số học viên đăng ký minh họa** trong ba tháng.
3. Cho người dùng mở **trang chi tiết khóa học**.
4. Cho người dùng **tìm tài liệu** bằng một form GET riêng.

Dữ kiện bài tập minh họa: tháng 1 có **120** học viên, tháng 2 có **150**, tháng 3 có **190**. Đây không phải số liệu kinh doanh thật. Các URL `/`, `/khoa-hoc/html`, `/tim-kiem` chỉ là route minh họa; triển khai thực tế cần có trang và backend tương ứng.

### 16.1. HTML đầy đủ, không cần script để đọc và gửi form cơ bản

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Báo cáo khóa HTML cơ bản</title>
    <style>
      body {
        max-width: 52rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }
      table {
        border-collapse: collapse;
        width: 100%;
      }
      th, td {
        border: 1px solid #777;
        padding: 0.5rem;
        text-align: left;
      }
      a:focus-visible,
      button:focus-visible,
      input:focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
      .note {
        padding: 0.5rem 0.75rem;
        border-left: 4px solid #155e75;
      }
    </style>
  </head>
  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc/html">Khóa HTML cơ bản</a>
      </nav>
    </header>

    <main id="main-content" tabindex="-1">
      <h1>Báo cáo khóa HTML cơ bản</h1>

      <section aria-labelledby="overview-title">
        <h2 id="overview-title">Giới thiệu</h2>
        <p>
          Khóa học giúp người mới học tạo tài liệu HTML
          có ngữ nghĩa và dễ tiếp cận.
        </p>
        <aside class="note">
          <p>
            Các số liệu đăng ký bên dưới được tạo cho
            ví dụ học tập, không phải số liệu thực tế.
          </p>
        </aside>
      </section>

      <section aria-labelledby="statistics-title">
        <h2 id="statistics-title">Thống kê</h2>
        <table id="registration-stats">
          <caption>Số học viên đăng ký theo tháng</caption>
          <thead>
            <tr>
              <th scope="col">Tháng</th>
              <th scope="col">Số học viên</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Tháng 1</th>
              <td>120</td>
            </tr>
            <tr>
              <th scope="row">Tháng 2</th>
              <td>150</td>
            </tr>
            <tr>
              <th scope="row">Tháng 3</th>
              <td>190</td>
            </tr>
          </tbody>
        </table>

        <p>
          Số đăng ký tăng qua ba tháng,
          từ 120 lên 190 học viên.
        </p>
      </section>

      <section aria-labelledby="course-actions-title">
        <h2 id="course-actions-title">Khám phá khóa học</h2>
        <article class="course-card">
          <h3>
            <a href="/khoa-hoc/html">HTML cơ bản</a>
          </h3>
          <p>
            Xem cấu trúc trang, siêu dữ liệu,
            liên kết, bảng và biểu mẫu.
          </p>
        </article>
      </section>

      <section aria-labelledby="search-title">
        <h2 id="search-title">Tìm tài liệu</h2>
        <form action="/tim-kiem" method="get">
          <label for="search-query">Từ khóa</label>
          <input
            id="search-query"
            name="q"
            type="search"
            required>
          <button type="submit">Tìm kiếm</button>
        </form>
      </section>
    </main>
  </body>
</html>
```

### 16.2. Vì sao trang trên dễ dự đoán?

- Mỗi `p` chứa **một đoạn văn**, không bọc `aside`, `section`, `table` hoặc list.
- Ghi chú có cấu trúc **`aside > p`** rõ nghĩa, không phụ thuộc parser đưa `div` ra ngoài paragraph.
- Bảng viết đầy đủ `caption`, `thead`, `tbody`, `tr` và ô `th`/`td`. DOM không dựa vào một `tbody` sinh ngoài dự định.
- Chú thích bảng nằm **trong `caption`**, còn đoạn kết luận ở ngoài bảng một cách có chủ ý.
- Link khóa học nằm trong heading; **không có nút hoặc link khác nằm bên trong link đó**.
- Form tìm kiếm riêng, không lồng trong form lưu thông tin nào khác.
- `label for="search-query"` khớp ID của input; nút gửi có tên và `type` rõ.
- Khi CSS/JavaScript không hoạt động, heading, bảng, link và form cơ bản vẫn có cấu trúc HTML.

### 16.3. Kiểm tra bằng Console

```js
const table = document.querySelector("#registration-stats");
const search = document.querySelector("#search-query");

console.log(table.caption?.textContent.trim());
// "Số học viên đăng ký theo tháng"

console.log(table.tHead?.rows.length); // 1
console.log(table.tBodies.length);    // 1
console.log(table.tBodies[0].rows.length); // 3

console.log(search.form?.getAttribute("action"));
// "/tim-kiem"

console.log(search.form?.getAttribute("method"));
// "get"

console.log(
  document.querySelectorAll("a[href] button, button a[href]").length
);
// 0 trong ví dụ này.
```

Nếu một kết quả khác, kiểm tra **source thật**, DOM hiện tại và phần JavaScript khác trên trang; code ở đây chỉ minh họa cấu trúc dự kiến của tài liệu đã cho.

### 16.4. Đường tương tác không cần dựa vào việc parser sửa lỗi

Người dùng có thể:

- Dùng bàn phím để tới link “HTML cơ bản” và nhấn Enter.
- Tới input “Từ khóa”, nhập chữ rồi nhấn nút “Tìm kiếm”.
- Đọc bảng với caption, tiêu đề hàng và tiêu đề cột qua công nghệ hỗ trợ.
- Nhìn/đọc đoạn ghi chú minh họa trước khi tin vào số liệu.

Không có thao tác nào cần “nhấn một nút nằm trong link” hoặc “form con của form”, và không có phần nội dung thiết yếu chỉ xuất hiện khi script chạy.

## 17. Bài thực hành: dự đoán DOM và sửa HTML sai cấu trúc

### 17.1. Tình huống

Bạn nhận một trang giới thiệu khóa học **WEB_HTML**. Người viết ban đầu muốn:

- Có lời giới thiệu kèm một danh sách hai kỹ năng.
- Có bảng đăng ký gồm hai tháng: **tháng 1 = 120** và **tháng 2 = 150** học viên.
- Có ghi chú “Dữ liệu minh họa” dưới dạng chú thích bảng.
- Có liên kết **Xem khóa học HTML** tới `/khoa-hoc/html`.
- Có nút **Lưu vào danh sách** gửi request bằng form POST `/danh-sach`.
- Có form tìm kiếm riêng dùng GET `/tim-kiem`.

Tất cả URL và dữ liệu là **giả định học tập**; không yêu cầu triển khai backend. Nhiệm vụ của bạn là **giải thích DOM sau parser và sửa HTML**, không sửa bằng CSS hoặc JavaScript để che cấu trúc sai.

### 17.2. Mã nguồn có lỗi

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Khóa HTML</title>
  </head>
  <body>
    <main>
      <h1>Khóa HTML cơ bản</h1>

      <p>
        Khóa học tập trung vào:
        <div class="course-note">Học qua thực hành.</div>
        <ul>
          <li>HTML ngữ nghĩa.</li>
          <li>Biểu mẫu dễ tiếp cận.</li>
        </ul>
      </p>

      <table id="enrollment">
        <div class="table-note">Dữ liệu minh họa</div>
        <tr>
          <th>Tháng</th>
          <th>Số học viên</th>
        </tr>
        <tr><td>Tháng 1</td><td>120</td></tr>
        <tr><td>Tháng 2</td><td>150</td></tr>
      </table>

      <a href="/khoa-hoc/html">
        Xem khóa học HTML
        <button type="button">Lưu vào danh sách</button>
      </a>

      <form id="save-form"
            action="/danh-sach"
            method="post">
        <input type="hidden"
               name="course_id"
               value="html-basic">
        <form id="search-form"
              action="/tim-kiem"
              method="get">
          <input name="q" placeholder="Tìm kiếm">
          <button type="submit">Tìm</button>
        </form>
        <button type="submit">Lưu</button>
      </form>
    </main>
  </body>
</html>
```

### 17.3. Nhiệm vụ

1. Tìm **tất cả những vị trí trong `p`** không phù hợp content model và dự đoán `div.course-note`, `ul` sẽ nằm ở đâu trong DOM.
2. Giải thích vì sao có thể xuất hiện **`p` rỗng**.
3. Giải thích `div.table-note` có còn là con của `table#enrollment` sau parse không.
4. Dự đoán parser có thể tự thêm phần tử nào quanh các `tr`.
5. Đề xuất **`caption` và `thead`/`tbody`** để bảng đúng ngữ nghĩa.
6. Giải thích vì sao `button` bên trong `a[href]` không phải cách làm hai hành động tốt.
7. Viết markup **riêng** cho liên kết khóa học và form POST lưu khóa học.
8. Giải thích form `#search-form` lồng trong `#save-form` có thể bị parser xử lý thế nào; việc gửi có thể sai ra sao.
9. Sửa form tìm kiếm thành form GET **độc lập**, có `label` rõ và nút submit.
10. Viết ít nhất bốn truy vấn Console để kiểm tra: `tbody`, vị trí ghi chú, quan hệ form owner, quan hệ link–button.
11. Kiểm thử bằng bàn phím và CSS/JavaScript tắt; xác định thông tin nào phải vẫn có thể đọc.
12. Giải thích tại sao **validator báo lỗi** dù Chrome/Firefox vẫn hiển thị được trang.

### 17.4. Gợi ý dự đoán trước khi sửa

Trước khi đọc lời giải, hãy điền vào bảng:

| Quan sát cần dự đoán | Kết quả bạn dự đoán |
| --- | --- |
| `document.querySelector("p > .course-note")` | ? |
| `document.querySelector("#enrollment .table-note")` | ? |
| `document.querySelector("#enrollment tbody")` | ? |
| `document.querySelector("a[href] button")` | ? |
| `document.getElementById("search-form")` | ? |
| `document.querySelector('input[name="q"]').form?.id` | ? |

Hãy mở HTML lỗi trong trình duyệt và đối chiếu kết quả thực tế. Với các trường hợp lồng sai, có thể có khác biệt nếu **script sửa DOM**, nguồn được parse qua fragment hoặc code chạy trong bối cảnh không giống ví dụ; hãy dùng **tài liệu HTML bình thường** như đề bài trước.

## 18. Lời giải tự đối chiếu

### 18.1. Phân tích `p` và nội dung khối

`div`, `ul` không phải phrasing content hợp lệ của `p`. Khi parser gặp `div` trong một paragraph, nó **kết thúc paragraph trước**. `div.course-note` và `ul` vì thế không nằm trong `p` như source dường như thể hiện. `</p>` dư sau danh sách có thể khiến một `p` rỗng được tạo.

Lời giải:

```html
<section aria-labelledby="course-introduction">
  <h2 id="course-introduction">Giới thiệu</h2>
  <p>Khóa học tập trung vào những nội dung sau:</p>

  <aside class="course-note">
    <p>Học qua thực hành.</p>
  </aside>

  <ul>
    <li>HTML ngữ nghĩa.</li>
    <li>Biểu mẫu dễ tiếp cận.</li>
  </ul>
</section>
```

Ở đây:

- `section` là vùng giới thiệu có tiêu đề.
- `p` chỉ chứa một đoạn văn.
- `aside` lưu ghi chú liên quan nhưng tách khỏi đoạn văn.
- `ul` là danh sách độc lập, có các `li`.

Nếu ghi chú không phải thông tin bổ sung dạng aside, dùng `div class="course-note"` là phù hợp; quan trọng là **không đặt nó bên trong `p`**.

### 18.2. Phân tích bảng

Trong source lỗi:

```html
<table id="enrollment">
  <div class="table-note">Dữ liệu minh họa</div>
  <tr><th>Tháng</th><th>Số học viên</th></tr>
  <tr><td>Tháng 1</td><td>120</td></tr>
  <tr><td>Tháng 2</td><td>150</td></tr>
</table>
```

Hai hiện tượng chính:

1. `div.table-note` không được đặt ở vị trí hợp lệ trong bảng; cơ chế **foster parenting** có thể chèn nó **trước bảng** trong cha của bảng.
2. Các `tr` xuất hiện trực tiếp dưới `table` trong source; parser có thể tạo `tbody` làm cha của các hàng.

Lời giải:

```html
<table id="enrollment">
  <caption>Dữ liệu minh họa: số học viên đăng ký</caption>
  <thead>
    <tr>
      <th scope="col">Tháng</th>
      <th scope="col">Số học viên</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Tháng 1</th>
      <td>120</td>
    </tr>
    <tr>
      <th scope="row">Tháng 2</th>
      <td>150</td>
    </tr>
  </tbody>
</table>
```

Nếu câu “Dữ liệu minh họa” là lời cảnh báo về nguồn dữ liệu chứ không phải tên bảng, có thể đặt thành `<p>` bên ngoài bảng thay vì `caption`. Trong ví dụ này, `caption` kết hợp **nhãn bảng và tính chất minh họa** để rõ nghĩa với người đọc.

### 18.3. Phân tích liên kết chứa nút

```html
<a href="/khoa-hoc/html">
  Xem khóa học HTML
  <button type="button">Lưu vào danh sách</button>
</a>
```

Một liên kết có `href` không nên chứa nội dung tương tác như `button`. Không thể biến nó thành thiết kế hợp lệ chỉ bằng `stopPropagation()`.

Lời giải với hành vi đúng mục đích:

```html
<p>
  <a href="/khoa-hoc/html">Xem khóa học HTML</a>
</p>

<form action="/danh-sach" method="post">
  <input
    type="hidden"
    name="course_id"
    value="html-basic">
  <button type="submit">Lưu vào danh sách</button>
</form>
```

Liên kết là **điều hướng**, nút trong form là **thao tác gửi POST**. Backend cần xác thực và kiểm tra quyền/dữ liệu khi triển khai thật; bài này chỉ tập trung vào quan hệ HTML đúng.

### 18.4. Phân tích form lồng form

Trong source lỗi, `form#search-form` được viết **bên trong `form#save-form`**. HTML parser thông thường có thể **bỏ token mở form bên trong** và xử lý thẻ `</form>` sau đó như dấu kết thúc form đang hoạt động. Vì vậy:

- `#search-form` có thể **không tồn tại** sau parse.
- Ô tìm kiếm và nút “Tìm” có thể được liên kết với `#save-form`.
- Nút “Lưu” ở cuối có thể bị đặt **ngoài form**.

Lời giải thành hai form:

```html
<section aria-labelledby="save-title">
  <h2 id="save-title">Lưu khóa học</h2>
  <form id="save-form" action="/danh-sach" method="post">
    <input type="hidden"
           name="course_id"
           value="html-basic">
    <button type="submit">Lưu vào danh sách</button>
  </form>
</section>

<section aria-labelledby="search-title">
  <h2 id="search-title">Tìm tài liệu</h2>
  <form id="search-form" action="/tim-kiem" method="get">
    <label for="search-query">Từ khóa</label>
    <input id="search-query" name="q" type="search">
    <button type="submit">Tìm kiếm</button>
  </form>
</section>
```

Giờ đây:

- `document.querySelector("#search-form")` có thể tìm thấy form GET thật.
- `document.querySelector("#search-query").form.id` là `search-form`.
- Nút lưu thuộc `save-form`.
- Hai form không lồng và có `action`/`method` đúng.

### 18.5. Lời giải truy vấn DOM

Sau khi mở **nguồn lỗi** trong một trình duyệt hiện đại, hãy thử:

```js
const table = document.querySelector("#enrollment");
const note = document.querySelector(".table-note");
const search = document.querySelector('input[name="q"]');

console.log(document.querySelector("p > .course-note"));
// Dự kiến: null, vì div không còn nằm trong p.

console.log(table.querySelector(".table-note"));
// Dự kiến: null, vì div có thể đã bị foster-parent.

console.log(note?.parentElement === table);
// Dự kiến: false.

console.log(table.tBodies.length);
// Dự kiến: 1, parser đã tạo tbody cho các hàng.

console.log(document.querySelector("a[href] button") !== null);
// Dự kiến: true đối với cấu trúc a > button;
// parser không bắt buộc tách mọi tương tác lồng sai.

console.log(document.getElementById("search-form"));
// Dự kiến: null trong ngữ cảnh form lồng của ví dụ.

console.log(search?.form?.id);
// Thường là "save-form" trong ngữ cảnh parser đã mô tả.
```

Những dự đoán ở trên được đưa ra để **giải thích thuật toán parser cho đúng HTML source được cung cấp**. Nếu kết quả khác, kiểm tra:

1. Bạn có đang mở đúng tài liệu ví dụ hay không?
2. Có script hoặc framework thay đổi DOM sau parse hay không?
3. Có dùng `innerHTML` ở một ngữ cảnh khác thay vì HTML source không?
4. Có các phần tử khác bên ngoài đoạn ví dụ ảnh hưởng đến stack parser không?

Quan trọng hơn việc đoán đúng mọi node là khả năng **đọc DOM đã hình thành và sửa source thành markup hợp lệ**.

### 18.6. Kiểm thử không JavaScript và chỉ dùng bàn phím

Với mã đã sửa:

1. Tắt JavaScript, tải lại trang. Lời giới thiệu, ghi chú, danh sách và bảng vẫn hiển thị bằng HTML.
2. Dùng Tab để tới link **Xem khóa học HTML**, nhấn Enter để điều hướng.
3. Tới nút **Lưu vào danh sách**, nhấn Enter/Space theo hành vi nút; kiểm tra request dự kiến tới form POST.
4. Tới input **Từ khóa**, xác nhận nhãn được công bố đúng; gửi form tìm kiếm GET.
5. Dùng công nghệ hỗ trợ đọc `caption`, tiêu đề cột “Tháng”, “Số học viên” và các giá trị tương ứng.
6. Mở DevTools Network, quan sát URL/method của request do form tạo khi có backend thử nghiệm. Không thực hiện submit tới hệ thống thật ngoài phạm vi được phép.

**Giới hạn:** Những endpoint trong bài chỉ là route giả định. Không thể kết luận form đã hoạt động từ đầu đến cuối nếu server chưa được triển khai; bài tập xác minh **cấu trúc, form owner và dự định gửi**.

## 19. Checklist rà soát trước khi xuất bản

Có thể dùng danh sách này cho trang server-rendered, CMS, trang tạo bởi template engine hoặc một phần DOM do JavaScript render.

### 19.1. Paragraph và vùng nội dung

```text
[ ] Không có div/section/ul/ol/table trực tiếp trong p.
[ ] Các paragraph có ranh giới rõ và không lồng p vào p.
[ ] Heading đứng đúng vị trí, không bị bọc trong p.
[ ] Ghi chú có container hợp lý và văn bản vẫn dễ đọc.
[ ] Không dựa vào CSS để che p rỗng do HTML sai.
```

### 19.2. Bảng dữ liệu

```text
[ ] Table dùng cho dữ liệu hàng/cột, không chỉ để bố cục.
[ ] Caption có nghĩa khi bảng cần tên/chú thích.
[ ] Có thead/tbody phù hợp, tránh phụ thuộc tbody ngầm.
[ ] Mỗi tr chứa th/td hợp lệ theo cấu trúc bảng.
[ ] Tiêu đề hàng/cột dùng th, scope phù hợp.
[ ] Không đặt div/p/text thường trực tiếp trong table.
[ ] Không dùng selector table > tr với giả định sai.
[ ] Đã xem Elements kiểm tra foster parenting.
```

### 19.3. Liên kết, nút và biểu mẫu

```text
[ ] Không có a[href] nằm trong a[href] khác.
[ ] Không đặt button trong button.
[ ] Không đặt button trong link hoặc link trong button.
[ ] Mỗi nút/link có mục đích và tên truy cập rõ.
[ ] Form không lồng form.
[ ] Các điều khiển có label và form owner dự kiến.
[ ] Mỗi nút submit gửi đúng action/method khi triển khai.
[ ] JavaScript không cần sửa cấu trúc sai của source.
```

### 19.4. So sánh source với DOM

```text
[ ] Xem View Source hoặc Network Response.
[ ] Xem Elements: DOM đã được parser và script thay đổi.
[ ] Thử tắt JavaScript để cô lập thay đổi do parser.
[ ] Kiểm tra parentElement/children/closest khi nghi node bị chuyển.
[ ] Kiểm tra table.tBodies/table.rows với bảng.
[ ] Kiểm tra input.form và button.form với biểu mẫu.
[ ] Chạy HTML validator trên nguồn thực.
[ ] Thử bàn phím, focus và trình đọc màn hình.
[ ] Thử CSS/JS hoặc tài nguyên tải chậm/lỗi.
```

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `<p>Giới thiệu<div>Ghi chú</div></p>` không tạo một paragraph chứa div?

**Đáp án:** `div` không thuộc phrasing content của `p`. Khi parser gặp token mở `div` trong ngữ cảnh thông thường, nó đóng `p` trước. `</p>` cuối có thể tạo một paragraph rỗng do phục hồi.

**Câu 2.** Vì sao `document.querySelector("table > tr")` có thể trả `null` dù source viết `<table><tr>...`?

**Đáp án:** HTML parser có thể **chèn `tbody` ngầm** giữa table và các hàng, khiến `tr` không còn là con trực tiếp.

**Câu 3.** Văn bản “Đơn vị: nghìn đồng” đứng trực tiếp dưới `table` có chắc được giữ bên trong table không?

**Đáp án:** Không. Trong table mode, văn bản không phải khoảng trắng có thể được **foster-parent** ra ngoài bảng, thường trước table. Nếu là chú thích, dùng `caption` hoặc văn bản bên ngoài có chủ đích.

**Câu 4.** Vì sao `table.append(document.createElement("tr"))` có thể khác với parse chuỗi `<table><tr>...</tr></table>`?

**Đáp án:** `append()` là DOM API di chuyển/chèn node đã tạo, không tự áp dụng toàn bộ quy tắc sửa cây của HTML parser. Parse chuỗi có thể tự sinh `tbody`.

**Câu 5.** Khi parser gặp một `<a>` mới trong một `<a>` có `href` đang mở, có thể xảy ra điều gì?

**Đáp án:** Parser áp dụng cơ chế phục hồi cho liên kết lồng (liên quan adoption agency algorithm) nên DOM không nhất thiết giữ một link là con của link khác. Cần viết hai link độc lập.

**Câu 6.** `<a href="/product"><button>Mua</button></a>` có thể được parser giữ nguyên. Điều đó có nghĩa markup hợp lệ không?

**Đáp án:** Không. Đây là lồng nội dung tương tác không được phép. Dù DOM còn quan hệ này, hành vi click/focus/keyboard không đáng tin; cần tách hành động link và nút.

**Câu 7.** Form con trong form cha có chắc sẽ trở thành hai phần tử form DOM không?

**Đáp án:** Không. Trong ngữ cảnh parser thường gặp, token mở form bên trong có thể bị bỏ qua và token đóng form có thể làm form trước kết thúc. Kiểm tra `input.form` và sửa thành hai form độc lập.

**Câu 8.** Vì sao `stopPropagation()` không phải giải pháp cho nút nằm trong liên kết?

**Đáp án:** Nó chỉ thay đổi lan truyền sự kiện; không sửa **content model**, ngữ nghĩa, tên truy cập, thứ tự focus hoặc cách phần tử được parser tạo.

**Câu 9.** Elements có một `tbody` nhưng View Source không có. Tài liệu nguồn đã tự thay đổi trên server?

**Đáp án:** Không thể suy vậy. Parser có thể tạo `tbody` trong DOM. Elements phản ánh cây hiện tại; View Source/Network Response phản ánh nguồn được nhận ở ngữ cảnh tương ứng.

**Câu 10.** Nếu trang hiển thị giống thiết kế trên một trình duyệt, có cần sửa HTML sai nữa không?

**Đáp án:** Có. DOM, trợ năng, CSS selector, form owner và trình duyệt khác có thể hoạt động sai. Kiểm tra tính hợp lệ và cấu trúc thực, không chỉ giao diện nhìn thấy.

## 21. Tài liệu tra cứu

- [WHATWG HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): tokenizer, tree construction và các quy tắc phục hồi lỗi.
- [WHATWG HTML Living Standard — The rules for parsing tokens in HTML content](https://html.spec.whatwg.org/multipage/parsing.html#tree-construction): *in body*, *in table* và các insertion modes.
- [WHATWG HTML Living Standard — The `p` element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-p-element): mô hình nội dung của paragraph và điều kiện lược thẻ.
- [WHATWG HTML Living Standard — The `table` element](https://html.spec.whatwg.org/multipage/tables.html#the-table-element): cấu trúc bảng, caption và nhóm hàng.
- [WHATWG HTML Living Standard — The `a` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element): ràng buộc đối với nội dung tương tác bên trong liên kết.
- [WHATWG HTML Living Standard — The `button` element](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element): mô hình nội dung, chức năng nút.
- [WHATWG HTML Living Standard — The `form` element](https://html.spec.whatwg.org/multipage/forms.html#the-form-element): quan hệ form và việc gửi dữ liệu.
- [MDN — `<p>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/p): paragraph và tự đóng khi gặp block.
- [MDN — `<table>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/table): phần tử bảng và cấu trúc.
- [MDN — `<tbody>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/tbody): nhóm hàng thân bảng và cách parser chèn.
- [MDN — `<a>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): liên kết và ràng buộc lồng tương tác.
- [MDN — `<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): cấu trúc, default type và hành vi.
- [MDN — `<form>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form): việc gửi form và những hạn chế.
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML): fragment parsing và rủi ro injection.
- [MDN — Node.appendChild()](https://developer.mozilla.org/en-US/docs/Web/API/Node/appendChild): thao tác DOM API và di chuyển node.
- [W3C WAI — Tables Tutorial](https://www.w3.org/WAI/tutorials/tables/): caption, bảng dữ liệu và tiêu đề hàng/cột.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, điều khiển, nhóm form và xử lý lỗi.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra markup nguồn; cần kết hợp quan sát DOM thực tế và tương tác.

## Ghi nhớ

**DOM không phải lúc nào cũng là bản sao nguyên thứ tự lồng thẻ trong HTML source.** Với `<p>`, các phần tử khối như `<div>`, `<ul>` hay `<table>` có thể làm paragraph **đóng sớm** và một `</p>` dư có thể tạo paragraph rỗng. Với bảng, parser có thể **thêm `<tbody>`** và dùng **foster parenting** để đẩy văn bản/`div` đặt sai chỗ **ra trước bảng**. Với tương tác, `a` lồng `a` hay `button` lồng `button` có thể bị parser tái cấu trúc; trong khi `a` chứa `button` có thể vẫn lồng trong DOM nhưng **không hợp lệ**.

Viết **đúng mô hình nội dung HTML** ngay từ nguồn: paragraph chứa phrasing content; bảng có caption, nhóm hàng và ô hợp lệ; liên kết và nút thực hiện **những hành động độc lập**; form không lồng form. Đừng dùng CSS, JavaScript hay ARIA để che lỗi cấu trúc. Khi nghi ngờ, **so sánh View Source/Network Response với Elements**, kiểm tra `parentElement`, `table.tBodies` và `input.form`, chạy validator rồi thử bàn phím và công nghệ hỗ trợ.

Một trang đúng ngữ nghĩa không chỉ trông giống thiết kế; nó còn có **DOM dự đoán được**, thao tác đáng tin, mô tả dữ liệu rõ và vẫn dùng được khi JavaScript hoặc tài nguyên tải chậm, gặp lỗi.
