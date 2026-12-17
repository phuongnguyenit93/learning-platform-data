# Chế độ phân tích theo vị trí và quy tắc sửa lỗi markup

Trong chương **Phân tích tài liệu** của học phần **WEB_HTML**, chúng ta tìm hiểu một đặc điểm cốt lõi của HTML: trình duyệt không chỉ “đọc từng thẻ rồi đặt chúng vào cây DOM theo đúng thứ tự mở và đóng”. Nó sử dụng **thuật toán phân tích HTML có trạng thái**, trong đó cách xử lý một token phụ thuộc vào **vị trí và ngữ cảnh hiện tại**. Nếu mã nguồn thiếu thẻ, đóng sai thẻ hoặc đặt phần tử ở nơi không phù hợp, trình duyệt có thể **tự thêm, tự đóng, chuyển vị trí hoặc bỏ qua một số token** để tiếp tục dựng cây.

Đó là lý do một trang HTML sai cấu trúc đôi khi vẫn có vẻ hiển thị bình thường, nhưng JavaScript lại tìm thấy DOM khác dự đoán; một đoạn văn tự kết thúc trước một `div`; một bảng tự xuất hiện `tbody`; hoặc nội dung không hợp lệ trong `table` bị chuyển ra ngoài bảng.

Bài học này kết nối trực tiếp với mục tiêu **WEB_HTML**: xây dựng tài liệu đúng ngữ nghĩa và dễ tiếp cận, hiểu quá trình trình duyệt tạo DOM, đồng thời thiết kế trang có thể đọc và tương tác khi CSS, JavaScript hoặc tài nguyên mạng tải chậm hay lỗi.

Sau bài học, bạn có thể:

- Phân biệt **tokenization** (tách token) với **tree construction** (dựng cây DOM), và phân biệt **trạng thái tokenizer** với **insertion mode** của bộ dựng cây.
- Giải thích vì sao các chế độ như **in head**, **in body**, **in table**, **in table body**, **in row**, **in cell**, **in select** và **in template** xử lý thẻ khác nhau.
- Dự đoán kết quả điển hình khi thiếu `html/head/body`, thiếu `</p>`/`</li>`/`</option>`, thiếu `tbody` hoặc lồng thẻ sai.
- Mô tả **foster parenting** trong bảng và **adoption agency algorithm** khi các thẻ định dạng inline bị lồng chéo.
- So sánh **View Page Source** với **DOM đã được parser tạo**, và kiểm tra bằng DevTools/JavaScript.
- Phân biệt **khôi phục lỗi của HTML parser** với **markup hợp lệ, ngữ nghĩa đúng, khả năng truy cập và bảo mật**.
- Viết cấu trúc rõ ràng để DOM ổn định dù gặp lỗi tài nguyên, giảm việc dựa vào hành vi sửa lỗi khó dự đoán.

## 1. Một tài liệu HTML đi từ byte đến DOM như thế nào?

Ở mức khái quát, trình duyệt nhận tài nguyên HTML, giải mã thành ký tự, tách các ký tự thành token và dùng các token ấy để tạo hoặc sửa cây DOM. Việc hiển thị trang và tải tài nguyên khác có thể diễn ra xen kẽ.

```text
Phản hồi HTML từ mạng / tài liệu trên đĩa
                   |
                   v
          Giải mã ký tự
                   |
                   v
      Tokenizer (có trạng thái)
        - thẻ bắt đầu
        - thẻ kết thúc
        - ký tự văn bản
        - comment, doctype ...
                   |
                   v
      Tree constructor (có insertion mode)
        - các phần tử đang mở
        - các phần tử định dạng đang hoạt động
        - ngữ cảnh head/body/table/select...
                   |
                   v
             Cây DOM
                   |
                   v
        CSS, layout, accessibility tree,
        script và các quá trình hiển thị khác
```

Hai khái niệm dễ nhầm:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Trạng thái tokenizer** (*tokenization state*) | Chuỗi ký tự đang được hiểu như văn bản thường, tên thẻ, thuộc tính, RCDATA, RAWTEXT hay script data? | Trong `<textarea>`, ký tự `&amp;` có thể được xử lý như tham chiếu ký tự; trong `<script>`, dấu `<` chịu các quy tắc riêng. |
| **Insertion mode** (*chế độ chèn/dựng cây*) | Khi nhận một token, nên chèn phần tử ở đâu, đóng phần tử nào, chuyển mode hay bỏ qua token? | Token `<tr>` bên trong `table` có thể dẫn đến việc tạo `tbody` ngầm. |

**Tokenizer không đơn giản là một biểu thức tách thẻ bằng dấu ngoặc nhọn.** Nó cũng có trạng thái và xử lý tham chiếu ký tự; tree constructor lại có những thuật toán riêng để xử lý việc lồng nhau, phạm vi phần tử và lỗi.

### Mã nguồn, DOM và giao diện là ba thứ khác nhau

Ví dụ mã nguồn:

```html
<table>
  <tr><td>A</td></tr>
</table>
```

Trong DOM được tạo bằng HTML parser, có thể thấy:

```html
<table>
  <tbody>
    <tr><td>A</td></tr>
  </tbody>
</table>
```

`tbody` **không có trong chuỗi mã nguồn** ban đầu nhưng được thuật toán phân tích HTML thêm vào. Do đó:

- **View Page Source** cho biết HTML nguồn được trả về hoặc mở từ tệp, không nhất thiết là cây DOM cuối cùng.
- **Elements** trong DevTools hiển thị DOM hiện tại; cây đó có thể đã được parser sửa và sau đó được JavaScript tiếp tục thay đổi.
- **Giao diện nhìn thấy** còn chịu ảnh hưởng của CSS, layout, tài nguyên và công nghệ hỗ trợ; chỉ nhìn trang không đủ để xác nhận DOM đúng.

## 2. Insertion mode là trạng thái của bộ dựng cây

Trong đặc tả HTML, **tree construction** dùng một trạng thái gọi là **insertion mode** để quyết định xử lý token mới. Đồng thời, nó duy trì các cấu trúc như **stack of open elements** (ngăn xếp phần tử đang mở) và **list of active formatting elements** (danh sách phần tử định dạng đang hoạt động).

Hãy hình dung parser đang phân tích:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ</title>
</head>
<body>
  <p>Đoạn văn.</p>
  <table>
    <tr><td>Dữ liệu</td></tr>
  </table>
</body>
</html>
```

Khi phân tích, trạng thái không cố định:

```text
initial
  -> before html
  -> before head
  -> in head
  -> after head
  -> in body
      -> in table
          -> in table body
              -> in row
                  -> in cell
              <- in row
          <- in table body
      <- in body
  -> after body
  -> after after body
```

Sơ đồ trên minh họa **luồng trường hợp thông thường**, không phải mọi nhánh của đặc tả. Parser còn có nhiều mode khác, ví dụ **text**, **in table text**, **in caption**, **in column group**, **in select**, **in select in table**, **in template**, **in frameset** và các trạng thái phụ liên quan. Khi gặp token đặc biệt, parser có thể **chuyển mode rồi xử lý lại token đó** dưới mode mới.

### Bảng tham chiếu các insertion mode thường gặp

| Insertion mode | Ngữ cảnh chủ yếu | Hành vi đáng chú ý |
| --- | --- | --- |
| **initial** | Bắt đầu tài liệu | Xử lý doctype và các điều kiện khởi tạo; có liên quan đến chế độ tương thích khi tài liệu thiếu doctype chuẩn. |
| **before html** | Chưa có phần tử `html` | Có thể tạo phần tử `html` ngầm. |
| **before head** | Chưa vào `head` | Có thể tạo `head` ngầm. |
| **in head** | Metadata trong `head` | Xử lý `title`, `meta`, `link`, `style`, `script`... theo các nhánh phù hợp. |
| **after head** | Đã rời `head`, chưa vào `body` | Có thể tạo `body` ngầm và chuyển sang chế độ nội dung. |
| **in body** | Phần lớn nội dung chính | Xử lý đoạn văn, danh sách, định dạng inline, phần tử khối và nhiều quy tắc đóng ngầm. |
| **text** | Một số nội dung cần tokenizer ở trạng thái đặc biệt | Phối hợp với RCDATA/RAWTEXT/script data; quay lại mode cũ khi kết thúc phù hợp. |
| **in table** | Đang xử lý `table` | Quy tắc riêng cho caption, colgroup, tbody...; nội dung không phù hợp có thể được foster parent. |
| **in table text** | Ký tự văn bản trong ngữ cảnh bảng | Phân biệt chuỗi ký tự chỉ chứa khoảng trắng và các chuỗi khác trước khi chèn. |
| **in table body** | `tbody`/`thead`/`tfoot` | Xử lý các hàng `tr`, kể cả phần tử được tạo ngầm. |
| **in row** | `tr` | Xử lý ô `td`/`th` và chuyển sang mode ô. |
| **in cell** | `td`/`th` | Cho phép nhiều nội dung bình thường trong ô và xử lý đóng ô. |
| **in select** | `select` | Quy tắc riêng cho `option`/`optgroup` và nhiều token khác. |
| **in template** | Nội dung `template` | Dùng ngữ cảnh đặc biệt để xây dựng mảnh DOM của template. |
| **after body** | Sau `</body>` | Xử lý những token cuối tài liệu; không nhất thiết bỏ qua toàn bộ văn bản bất ngờ. |

**Không cần học thuộc toàn bộ bảng trạng thái để viết HTML căn bản.** Điều quan trọng là nhận ra cùng một thẻ **có thể được xử lý khác nhau ở các vị trí khác nhau**. Viết markup rõ ràng giúp bạn không phải phụ thuộc những nhánh sửa lỗi phức tạp này.

## 3. Tại sao parser lại tự sửa lỗi thay vì dừng hẳn?

HTML trên web có lịch sử lâu dài: nhiều trang cũ thiếu dấu đóng, đặt thẻ không đúng nơi, trộn văn bản và bảng hoặc lồng phần tử định dạng không cân xứng. Nếu trình duyệt dừng ở lỗi đầu tiên, một phần lớn nội dung sẽ không thể xem.

Vì vậy, **HTML parser có thuật toán khôi phục lỗi xác định** cho rất nhiều tình huống. Trình duyệt cố tiếp tục xây DOM theo quy tắc nhất quán.

Nhưng “trình duyệt đã sửa” **không đồng nghĩa** với:

- HTML nguồn **hợp lệ** theo các quy tắc nội dung của đặc tả.
- Cây DOM cuối cùng **giống ý định tác giả**.
- Quan hệ nhãn, tiêu đề, bảng, nhóm điều khiển và liên kết **đúng ngữ nghĩa**.
- JavaScript tìm được phần tử theo vị trí mà tác giả dự đoán.
- Trang **dễ tiếp cận hoặc an toàn**.

Một công cụ kiểm tra HTML có thể báo lỗi ngay cả khi trình duyệt vẫn render được trang. Hai điều này không mâu thuẫn: **khôi phục lỗi là hành vi parser, còn validation là kiểm tra tác giả có tuân thủ quy tắc hay không**.

### HTML không vận hành như XML thông thường

Trong nhiều tài liệu XML, một lỗi cú pháp không hợp lệ có thể khiến quá trình phân tích thất bại. HTML lại có thuật toán sửa lỗi chuyên biệt. Vì vậy không nên lấy trực giác “cứ đóng thẻ đúng thứ tự là xong” hoặc “parser sẽ luôn bỏ phần sai” từ XML áp vào HTML.

Chẳng hạn, `<div />` **không tự đóng phần tử `div` theo cú pháp XML** trong tài liệu HTML. Việc tự đóng như vậy không được thừa nhận cho các phần tử HTML thông thường không thuộc nhóm void:

```html
<!-- Đừng dùng kiểu tự đóng này cho div trong HTML -->
<div />
<p>Nội dung tiếp theo</p>
```

Parser HTML có thể coi `<div />` như một **thẻ mở `div`**, khiến những phần tử sau nằm trong `div` cho đến khi có quy tắc đóng khác. Hãy viết rõ:

```html
<div></div>
<p>Nội dung tiếp theo</p>
```

Các phần tử **void** như `img`, `br`, `meta`, `input` không có thẻ đóng tương ứng. Dùng `<br>`, `<img src="..." alt="...">`; không viết `</br>` hoặc `</img>` để “cân bằng” cây.

## 4. Chế độ đầu tài liệu: `html`, `head`, `body` có thể được thêm ngầm

Đặc tả HTML cho phép một số thẻ đầu và cuối bị lược bỏ trong những điều kiện nhất định. Trình duyệt vẫn dựng cấu trúc tài liệu.

Ví dụ HTML nguồn chỉ có:

```html
<!doctype html>
<title>Trang ngắn</title>
<h1>Chào mừng</h1>
<p>Đây là nội dung.</p>
```

DOM sẽ có các phần tử cấu trúc như `html`, `head`, `body`, dù bạn không viết tường minh trong nguồn.

Để xem:

```js
console.log(document.documentElement.tagName); // "HTML"
console.log(document.head.tagName);            // "HEAD"
console.log(document.body.tagName);            // "BODY"
```

Ở trường hợp điển hình, `title` được đặt trong vùng `head`, còn `h1` và `p` thuộc `body`.

### Tại sao nên viết đủ phần tử dù parser có thể tự tạo?

Trong tài liệu cho người học và ứng dụng thực tế, cấu trúc tường minh thường dễ đọc và bảo trì:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Trang ngắn</title>
</head>
<body>
  <main>
    <h1>Chào mừng</h1>
    <p>Đây là nội dung.</p>
  </main>
</body>
</html>
```

- `lang="vi"` giúp khai báo ngôn ngữ tài liệu cho công nghệ hỗ trợ và các xử lý ngôn ngữ.
- Metadata ở `head` được phân biệt rõ với nội dung nhìn thấy ở `body`.
- Cấu trúc tường minh giúp người khác sửa trang không phải suy luận cách parser tự chèn phần tử.
- Thứ tự nội dung, nhãn và các vùng ngữ nghĩa dễ kiểm tra hơn.

**Lưu ý về doctype:** `<!doctype html>` hỗ trợ chế độ hiển thị theo chuẩn. **Quirks mode** (chế độ tương thích hiển thị) và **insertion mode** của HTML parser là hai khái niệm khác nhau. Thiếu doctype có thể ảnh hưởng cách layout/CSS hoạt động, không phải lời giải cho những lỗi lồng phần tử.

## 5. Chế độ `in body`: `p` có thể tự đóng trước phần tử khác

Xét đoạn nguồn:

```html
<p>Phần mở đầu
<div>Khối nội dung</div>
Phần kết thúc
</p>
```

Tác giả có thể nghĩ `div` và “Phần kết thúc” đều nằm **trong một `p`**. Nhưng theo quy tắc xử lý trong chế độ `in body`, khi gặp một số thẻ bắt đầu như `div`, parser sẽ **đóng `p` đang mở** trong phạm vi phù hợp trước khi chèn phần tử mới.

Kết quả DOM điển hình tương đương:

```html
<p>Phần mở đầu</p>
<div>Khối nội dung</div>
Phần kết thúc
<p></p>
```

Tại sao còn có `<p></p>` ở cuối? Khi parser gặp `</p>` cuối nguồn nhưng **không còn `p` đang mở trong phạm vi cần thiết**, thuật toán xử lý end tag `p` có thể **tạo một `p` rỗng rồi đóng nó**. Đây là một hành vi sửa lỗi cụ thể, không phải một cách viết đoạn văn nên dựa vào.

### Tác động đến CSS và JavaScript

Giả sử bạn viết:

```css
p > div {
  border: 1px solid red;
}
```

Selector này sẽ không chọn `div` ở ví dụ trên, vì `div` **không còn là con của `p`** trong DOM.

Hoặc:

```js
const firstP = document.querySelector("p");
console.log(firstP.querySelector("div")); // null
```

Lỗi không nằm ở `querySelector()`. Cây DOM đã được trình duyệt dựng khác với cách người viết tưởng tượng từ markup nguồn.

### Cách viết đúng khi cần một khối chứa nhiều phần tử

```html
<section aria-labelledby="mo-ta">
  <h2 id="mo-ta">Mô tả nội dung</h2>
  <p>Phần mở đầu.</p>
  <div>
    <p>Khối nội dung bổ sung.</p>
  </div>
  <p>Phần kết thúc.</p>
</section>
```

Dùng một phần tử container phù hợp như `div`, `section` hoặc `article` cho nhiều đoạn và khối con. `p` dành cho **một đoạn văn**, không làm container tổng quát cho bảng, form hay các phần tử khối phức tạp.

## 6. Những thẻ có thể được đóng ngầm: `li`, `dt`, `dd` và `option`

HTML cho phép lược bỏ một số thẻ kết thúc trong điều kiện nhất định. Khi gặp một thẻ bắt đầu mới, parser có thể đóng phần tử cũ.

### Danh sách `li`

Nguồn:

```html
<ul>
  <li>Giới thiệu HTML
  <li>Ngữ nghĩa và liên kết
  <li>Biểu mẫu
</ul>
```

DOM tương đương về cấu trúc:

```html
<ul>
  <li>Giới thiệu HTML</li>
  <li>Ngữ nghĩa và liên kết</li>
  <li>Biểu mẫu</li>
</ul>
```

Khi gặp một `<li>` mới trong ngữ cảnh danh sách thích hợp, parser đóng `li` trước đó theo quy tắc của nó.

**Đừng suy ra parser luôn tự sửa mọi sai sót của danh sách.** Ví dụ `<ul><div>...</div></ul>` không phải cách tạo một mục danh sách đúng ngữ nghĩa; trình duyệt có thể giữ `div` bên trong `ul` dù cấu trúc ấy không phù hợp yêu cầu nội dung của `ul`.

### Danh sách mô tả `dt` và `dd`

Nguồn:

```html
<dl>
  <dt>DOM
  <dd>Cây đối tượng mô tả tài liệu.
  <dt>Parser
  <dd>Bộ phân tích tài liệu.
</dl>
```

Parser có thể ngầm đóng `dt`/`dd` theo các quy tắc khi gặp phần tử tiếp theo thuộc nhóm này.

Để người đọc mã nguồn hiểu rõ quan hệ thuật ngữ — định nghĩa, vẫn nên viết:

```html
<dl>
  <dt>DOM</dt>
  <dd>Cây đối tượng mô tả tài liệu.</dd>
  <dt>Parser</dt>
  <dd>Bộ phân tích tài liệu.</dd>
</dl>
```

### Tùy chọn trong `select`

Nguồn:

```html
<label for="chuong">Chọn chương</label>
<select id="chuong" name="chuong">
  <option value="1">Cấu trúc tài liệu
  <option value="2">Biểu mẫu
  <option value="3">Phân tích HTML
</select>
```

Trong chế độ `in select`, khi có một `option` mới, `option` đang mở thường được đóng theo quy tắc trước khi phần tử mới được chèn.

Viết đủ `</option>` giúp mã dễ duyệt hơn và tránh hiểu nhầm:

```html
<select id="chuong" name="chuong">
  <option value="1">Cấu trúc tài liệu</option>
  <option value="2">Biểu mẫu</option>
  <option value="3">Phân tích HTML</option>
</select>
```

**Quan trọng:** chế độ `in select` không tiếp nhận tùy ý mọi loại phần tử như `in body`. Đừng xây layout phức tạp bằng `div`, `section` hoặc `button` tùy tiện bên trong `select` rồi dựa vào parser để có một dropdown nhất quán. Khi cần một danh sách lựa chọn đơn giản, hãy dùng cấu trúc native phù hợp.

## 7. Một thẻ kết thúc thừa có thể bị bỏ qua hoặc tạo kết quả bất ngờ

Khi parser gặp một thẻ kết thúc mà không có phần tử tương ứng đang mở theo quy tắc hiện hành, nó **không nhất thiết phá vỡ toàn bộ trang**. Tùy thẻ, ngữ cảnh và insertion mode, token có thể bị bỏ qua hoặc dẫn đến một hành vi sửa lỗi cụ thể.

Ví dụ:

```html
<div>
  <p>Nội dung.</p>
</div>
</span>
```

Thẻ đóng `</span>` không có thẻ mở `<span>` tương ứng. Trong ngữ cảnh `in body` thông thường, nó không thể đóng một `span` chưa tồn tại và thường bị bỏ qua như lỗi phân tích.

Nhưng **đừng gom mọi thẻ đóng thừa vào một quy tắc “parser bỏ qua hết”**. Thẻ `</p>` trong trường hợp ở phần 5 là phản ví dụ có thể tạo đoạn `p` rỗng. Kết quả phụ thuộc loại token và trạng thái parser.

Một số hành vi của parser được thiết kế để tương thích với markup cũ, **không phải lời khuyên để tác giả cố ý bỏ dấu đóng**. Với code do mình quản lý, luôn ưu tiên cấu trúc rõ và cân bằng khi điều kiện cho phép.

## 8. Chế độ `in table`: `tbody` có thể được tạo dù nguồn không có

Nguồn:

```html
<table id="bang-diem">
  <tr>
    <th scope="col">Bài</th>
    <th scope="col">Điểm</th>
  </tr>
  <tr>
    <td>HTML</td>
    <td>9</td>
  </tr>
</table>
```

Khi gặp `<tr>` trực tiếp trong `table`, tree constructor có các quy tắc chuyển trạng thái để tạo **`tbody` ngầm** trước khi xử lý các hàng. DOM thường có dạng:

```html
<table id="bang-diem">
  <tbody>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Điểm</th>
    </tr>
    <tr>
      <td>HTML</td>
      <td>9</td>
    </tr>
  </tbody>
</table>
```

Để kiểm chứng:

```js
const table = document.querySelector("#bang-diem");
console.log(table.tBodies.length);          // Thường là 1 trong ví dụ.
console.log(table.tBodies[0].rows.length);  // 2
```

### Hệ quả đối với selector và mã DOM

Selector:

```css
table > tr {
  background: #eee;
}
```

không chọn các hàng trong DOM ví dụ, vì `tr` thực tế là **con của `tbody`**, không phải con trực tiếp của `table`.

Thay bằng:

```css
table > tbody > tr {
  border-bottom: 1px solid #ccc;
}
```

hoặc viết cấu trúc tường minh ngay từ đầu:

```html
<table>
  <caption>Điểm bài thực hành</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>9</td>
    </tr>
  </tbody>
</table>
```

Mẫu thứ hai không chỉ giúp CSS/JS dễ dự đoán hơn mà còn thể hiện **caption**, **nhóm hàng tiêu đề** và **tiêu đề hàng** rõ ràng cho việc tiếp cận dữ liệu bảng.

## 9. `in table body`, `in row`, `in cell`: đóng hàng và ô

Trước khi đặt nội dung vào ô, parser phải có ngữ cảnh bảng phù hợp. Một chuỗi token điển hình:

```html
<table>
  <tbody>
    <tr>
      <td>Ô A</td>
      <td>Ô B</td>
    </tr>
  </tbody>
</table>
```

được dựng thông qua các mode liên quan:

1. Trong `table`, parser đi vào ngữ cảnh nhóm hàng.
2. Với `tbody`, parser xử lý `tr` trong chế độ **in table body**.
3. Trong `tr`, parser xử lý `td`/`th` trong chế độ **in row**.
4. Khi vào `td`, parser chuyển sang **in cell**, nơi các đoạn văn, liên kết và nội dung bình thường có thể xuất hiện.
5. Khi kết thúc ô/hàng, parser quay về các mode thích hợp.

Ví dụ thiếu thẻ đóng ô:

```html
<table>
  <tr>
    <td>Ô A
    <td>Ô B
  </tr>
</table>
```

Trong ngữ cảnh bảng thích hợp, một `td` mới có thể khiến ô `td` đang mở được **đóng ngầm**. DOM sẽ có hai ô khác nhau, không nhất thiết là ô thứ hai lồng bên trong ô đầu.

**Không dùng đặc điểm này để viết markup tùy tiện.** Khi thiếu nhiều thẻ hoặc lồng cấu trúc không phù hợp, rất khó cho người đọc nguồn đoán kết quả. Hãy viết rõ `thead/tbody/tfoot`, `tr`, `th/td` và thẻ đóng tương ứng.

### Vì sao nội dung trong `td` có thể chứa `p`, nhưng đặt `p` trực tiếp trong `table` lại khác?

Ô bảng là **một vùng nội dung** thích hợp cho nhiều phần tử HTML thông thường, còn cấu trúc trực tiếp dưới `table` bị chi phối bởi các quy tắc riêng. Vị trí chèn token quyết định parser cho phép xử lý theo `in cell` hay phải chuyển qua cơ chế xử lý của `in table`.

## 10. Foster parenting: nội dung không phù hợp trong bảng có thể bị chuyển vị trí

Một quy tắc sửa lỗi rất đáng nhớ là **foster parenting**. Trong các ngữ cảnh liên quan đến bảng, khi parser gặp nội dung không thuộc cấu trúc được phép ở vị trí đó, nó có thể chèn phần tử hoặc văn bản ở **vị trí khác**, thường là **trước bảng** trong phần tử chứa bảng, thay vì bên trong bảng.

Nguồn:

```html
<div id="vung-bang">
  <table id="bang">
    Ghi chú không nằm trong ô
    <tr>
      <td>Giá trị A</td>
    </tr>
  </table>
</div>
```

Tác giả có thể tưởng “Ghi chú không nằm trong ô” sẽ trở thành text node con trực tiếp của `table`. Nhưng trong quá trình xử lý **in table text**, chuỗi **không chỉ là khoảng trắng** có thể được xử lý theo quy tắc foster parenting và **chuyển ra trước `table`**.

DOM khái quát:

```html
<div id="vung-bang">
  Ghi chú không nằm trong ô
  <table id="bang">
    <tbody>
      <tr>
        <td>Giá trị A</td>
      </tr>
    </tbody>
  </table>
</div>
```

**Khoảng trắng và xuống dòng có thể sinh thêm text node.** Sơ đồ này tập trung vào nội dung có chữ và các phần tử chính, không mô tả từng text node chứa dấu cách.

### Một phần tử `div` đặt trong `table` cũng có thể bị chuyển

Nguồn sai ngữ cảnh:

```html
<section id="vung-ket-qua">
  <table>
    <div class="chu-thich">Chú thích ngoài bảng</div>
    <tr><td>42</td></tr>
  </table>
</section>
```

Đừng dự đoán `div.chu-thich` chắc chắn là con của `table`. Parser có thể **foster parent** nó ra khỏi bảng.

Do đó đoạn:

```js
const table = document.querySelector("#vung-ket-qua table");
console.log(table.querySelector(".chu-thich")); // Có thể là null.
```

không chứng minh `div` “đã biến mất”. Nó có thể đang nằm ở **vị trí khác trong DOM**.

### Viết đúng thay vì dựa vào foster parenting

Nếu đó là chú thích của bảng, dùng phần tử phù hợp:

```html
<table>
  <caption>Điểm tổng hợp của lớp</caption>
  <thead>
    <tr><th scope="col">Lớp</th><th scope="col">Điểm</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">A</th><td>42</td></tr>
  </tbody>
</table>
```

Nếu đó là ghi chú **không phải caption của bảng**, đặt ngoài bảng:

```html
<p>Ghi chú: Điểm đã được làm tròn.</p>
<table>
  <caption>Điểm tổng hợp</caption>
  <tbody>
    <tr><th scope="row">A</th><td>42</td></tr>
  </tbody>
</table>
```

Trong HTML có ngữ nghĩa, **không dùng `<div>` trực tiếp trong `table` như một container tùy ý**.

## 11. Quy tắc sửa lỗi phần tử định dạng: adoption agency algorithm

Một dạng lỗi khác là **lồng chéo các phần tử định dạng** (*misnested formatting elements*), chẳng hạn `b`, `i`, `em`, `strong` và trong một số trường hợp `a`.

Ví dụ nguồn:

```html
<p>
  <b><i>A</b>B</i>
</p>
```

Thứ tự đóng là bất thường: `b` mở trước `i` nhưng lại đóng **trước** `i`. Nếu dùng thuật toán ngăn xếp thông thường đơn giản, cây sẽ khó bảo đảm hợp lệ.

HTML tree constructor có một cơ chế đặc biệt thường được gọi là **adoption agency algorithm** để xử lý nhiều trường hợp đóng sai phần tử định dạng. Với ví dụ này, cấu trúc DOM khái quát tương đương:

```html
<p>
  <b><i>A</i></b><i>B</i>
</p>
```

Nghĩa là phần `i` có thể được **tái tạo/điều chỉnh** thành một phần tử `i` khác để biểu diễn vùng chữ nghiêng tiếp tục sau khi `b` đã đóng.

Điểm học được:

- Không được giả định mỗi thẻ nguồn luôn có quan hệ một-một đơn giản với một phần tử ở vị trí tương ứng trong DOM.
- Parser có thuật toán riêng cho **active formatting elements**; kết quả không chỉ là đóng thẻ sau cùng theo kiểu stack đơn giản.
- Sửa lỗi này phục vụ tương thích với trang cũ, **không phải công cụ để tác giả cố tình lồng chéo thẻ**.

### Trường hợp liên kết lồng liên kết

Nguồn sai:

```html
<a href="/khoa-hoc">
  Khóa học
  <a href="/bai-1">Bài 1</a>
</a>
```

HTML không cho phép liên kết `a` lồng nhau theo mô hình nội dung thông thường. Parser có quy tắc xử lý đặc biệt để tránh giữ một cấu trúc liên kết lồng nhau như tác giả có thể tưởng từ source.

Hãy viết **hai liên kết độc lập** hoặc chọn một vùng liên kết rõ ràng:

```html
<nav aria-label="Lộ trình học">
  <a href="/khoa-hoc">Khóa học</a>
  <a href="/bai-1">Bài 1</a>
</nav>
```

Vấn đề ở đây không chỉ là parser. Liên kết lồng nhau còn khiến ý nghĩa điểm kích hoạt và thao tác bàn phím khó hiểu. **Cấu trúc ngữ nghĩa đúng quan trọng hơn việc nhìn trang vẫn có hai chữ màu xanh.**

## 12. `select` và `option`: ngữ cảnh khác với `body`

Một lỗi thường gặp khi muốn tùy biến dropdown:

```html
<select name="cap-do">
  <div class="nhom-tuy-chon">
    <option value="co-ban">Cơ bản</option>
  </div>
  <option value="nang-cao">Nâng cao</option>
</select>
```

Theo mô hình `select` truyền thống, các thẻ bên trong không được xử lý như một cây layout HTML tự do. Ở chế độ `in select`, parser có quy tắc riêng cho `option`, `optgroup` và nhiều token khác; một `div` có thể không tồn tại trong DOM kết quả ở nơi tác giả dự đoán.

Viết chuẩn hơn:

```html
<label for="cap-do">Cấp độ bài học</label>
<select id="cap-do" name="cap-do" required>
  <option value="">-- Chọn cấp độ --</option>
  <optgroup label="Khởi đầu">
    <option value="co-ban">Cơ bản</option>
  </optgroup>
  <optgroup label="Nâng cao">
    <option value="nang-cao">Nâng cao</option>
  </optgroup>
</select>
```

Khi cần một lựa chọn có hình ảnh hoặc layout phức tạp, hãy nghiên cứu tính năng HTML mới và mức hỗ trợ mục tiêu, hoặc thiết kế widget phù hợp **có bàn phím, nhãn, focus và fallback**. Không dựa vào việc parser sẽ giữ lại `div` tùy ý trong một `select`.

## 13. `template` dùng ngữ cảnh phân tích riêng

`<template>` giữ nội dung mẫu chưa được hiển thị như nội dung trang thông thường. Khi gặp template, parser không đơn giản chèn mọi thứ như các phần tử đang hiển thị ở `body`; nó có các **insertion mode và quy tắc xây mảnh DOM** riêng.

Ví dụ:

```html
<template id="mau-the-bai">
  <article>
    <h2>Tiêu đề mẫu</h2>
    <p>Đây là nội dung mẫu.</p>
  </article>
</template>
```

Trong DevTools hoặc Console:

```js
const template = document.querySelector("#mau-the-bai");

console.log(template.content instanceof DocumentFragment); // true
console.log(template.querySelector("article"));             // null
console.log(template.content.querySelector("article"));     // Phần tử article.
```

Nội dung nằm trong `template.content`, không phải là con bình thường của `template` được tìm bởi `template.querySelector()`. Vì vậy, tác giả phải chủ động truy cập `content` khi nhân bản:

```js
const clone = template.content.cloneNode(true);
document.querySelector("#danh-sach-bai").append(clone);
```

Đoạn trên giả định trong trang có đích `id="danh-sach-bai"`. Việc nhân bản chỉ xảy ra khi JavaScript chạy; nếu toàn bộ nội dung cốt lõi chỉ tồn tại trong template, người dùng không có script sẽ **không thấy nội dung ấy**.

**Liên hệ insertion mode:** parser có thể áp dụng các quy tắc khác khi gặp phần tử bảng hoặc token đặc biệt trong template so với khi gặp chính token ấy ở `body`. Không suy từ giao diện ban đầu rằng mọi vùng HTML con của template đã được đưa ra ngoài trang.

## 14. Nội dung văn bản đặc biệt: `script`, `style`, `title` và `textarea`

Không phải dấu `<` hoặc ký tự `&` nào cũng được xử lý như nhau ở mọi vị trí.

### `script` và `style`

Nội dung trong `script` được tokenizer xử lý theo các trạng thái **script data**; `style` dùng kiểu xử lý **RAWTEXT**. Chúng không được phân tích như chuỗi HTML con bình thường.

Ví dụ:

```html
<script>
  const example = "<strong>không phải thẻ HTML của trang</strong>";
  console.log(example);
</script>
```

Chuỗi `<strong>` nằm trong mã JavaScript không tự trở thành một phần tử `strong` con của `body`. Parser nhận nội dung script theo các trạng thái tokenizer tương ứng.

**Cạm bẫy cần nhớ:** chuỗi chứa `</script>` trong nội dung script có thể được parser HTML hiểu là **thẻ kết thúc script** dù lập trình viên nghĩ nó chỉ nằm trong một string JavaScript:

```html
<!-- Không nên để chuỗi đóng script thô trong script inline -->
<script>
  const raw = "</script>";
</script>
```

Ví dụ trên có thể **cắt nội dung script sớm**, khiến phần còn lại bị xử lý như HTML và gây lỗi cú pháp. Khi cần chuỗi này trong script inline, dùng dạng tránh tạo dãy ký tự đóng thẻ thô trong nguồn HTML (ví dụ `"<\/script>"` ở trong JavaScript) hoặc tách mã JavaScript thành file ngoài phù hợp.

### `title` và `textarea` dùng cách xử lý RCDATA

`<title>` và `<textarea>` có cách xử lý **RCDATA** trong những ngữ cảnh phù hợp: nhiều thẻ trông giống markup sẽ không trở thành phần tử con, trong khi **character references** như `&amp;` vẫn được xử lý.

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="ghi-chu">&amp; và <b>không in đậm</b></textarea>
```

Giá trị khởi tạo của textarea thường chứa chữ biểu diễn dấu `&` và cả chuỗi `<b>không in đậm</b>` dưới dạng **văn bản**, không phải một phần tử `b` con với tác dụng định dạng.

Không nên đặt HTML tùy ý trong textarea rồi mong có chữ đậm, danh sách hoặc nút; nếu cần trình soạn thảo giàu định dạng, đó là một mô hình khác phải giải quyết cả ngữ nghĩa, bàn phím và bảo mật.

### Tác động đến script và mạng chậm

Một script cổ điển đồng bộ gặp trong lúc parser dựng DOM có thể **tạm dừng quá trình phân tích** để tải/chạy script, tùy các điều kiện liên quan. Trong khi đó, `defer` hoặc `type="module"` thường được dùng để tổ chức thực thi sau khi parser đã xử lý tài liệu thích hợp.

Vì vậy:

- Đừng đặt toàn bộ nội dung cốt lõi trong JavaScript rồi giả định parser luôn tạo trang hoàn chỉnh ngay.
- Đừng tùy tiện gọi `document.write()` để sửa cấu trúc khi tài liệu đang được phân tích; hành vi phụ thuộc thời điểm và dễ tạo kết quả khó kiểm soát.
- Với nội dung đơn giản, đưa tiêu đề, đoạn văn, liên kết, biểu mẫu gốc vào HTML trước; script chỉ nâng cấp hành vi phụ khi sẵn sàng.

## 15. SVG/MathML và nội dung ngoại lai cũng phụ thuộc ngữ cảnh

HTML có thể chứa các vùng ngôn ngữ markup khác như **SVG** và **MathML**. Khi parser vào ngữ cảnh ấy, một số quy tắc xử lý tên thẻ, thuộc tính và phần tử khác với HTML thông thường.

```html
<svg viewBox="0 0 100 40"
     role="img"
     aria-labelledby="ten-hinh">
  <title id="ten-hinh">Hình chữ nhật minh họa</title>
  <rect x="5" y="5" width="90" height="30"
        fill="none" stroke="currentColor"></rect>
</svg>
```

Phần tử `rect` là phần tử thuộc **namespace SVG**, không phải một thẻ HTML tùy ý. Thuộc tính `viewBox` giữ ý nghĩa của SVG. Khi lập trình DOM, không nên mặc định mọi phần tử đều thuộc cùng namespace HTML.

Để quan sát:

```js
const svg = document.querySelector("svg");
console.log(svg.namespaceURI);
// "http://www.w3.org/2000/svg"
```

Trong SVG, thao tác tạo phần tử động cũng thường dùng `document.createElementNS()` với namespace SVG thay vì `document.createElement("rect")` kiểu HTML thông thường.

Điều này minh họa rằng **vị trí chèn và namespace** đều quan trọng. Một thẻ có cùng tên chữ chưa chắc có cùng ý nghĩa ở mọi ngữ cảnh.

## 16. Fragment parsing: `innerHTML` cũng không chỉ là chèn một chuỗi nguyên vẹn

HTML parser còn được dùng để phân tích **mảnh HTML trong một ngữ cảnh nhất định**, chẳng hạn khi ứng dụng gán `innerHTML`. Ngữ cảnh phần tử chứa có thể ảnh hưởng quy tắc phân tích.

Ví dụ:

```js
const table = document.createElement("table");
table.innerHTML = "<tr><td>A</td></tr>";

console.log(table.tBodies.length);
console.log(table.outerHTML);
```

Với việc phân tích fragment trong ngữ cảnh bảng, trình duyệt có thể tạo cấu trúc trung gian như `tbody` cho `tr` giống ví dụ bảng ở phần 8.

**Phân biệt với API DOM thuần túy:**

```js
const anotherTable = document.createElement("table");
const row = document.createElement("tr");
anotherTable.append(row);

console.log(anotherTable.tBodies.length); // 0
```

Khi dùng `append()` với một phần tử DOM đã được tạo, bạn **không chạy lại toàn bộ thuật toán HTML tree construction** cho chuỗi markup. Vì vậy một API DOM có thể tạo một cây mà HTML parser sẽ không tạo ra từ cùng cấu trúc chuỗi nguồn.

**Cảnh báo an toàn:** `innerHTML` phân tích chuỗi như HTML. Đừng đưa dữ liệu người dùng chưa được xử lý an toàn vào `innerHTML` để “nhờ parser tự sửa”. Khôi phục lỗi markup **không phải cơ chế chống XSS**. Khi chỉ cần hiển thị chữ, hãy dùng `textContent`.

```js
const output = document.querySelector("#noi-dung");
output.textContent = userSuppliedText; // Hiển thị như chữ thuần.
```

Ví dụ giả định `output` và `userSuppliedText` tồn tại trong ứng dụng; nội dung thực tế cần được xử lý theo nguồn và ngữ cảnh an toàn.

## 17. Quan sát parser bằng DevTools: View Source khác với Elements

Để hiểu parser có sửa markup hay không, nên dùng **cả hai góc nhìn**:

1. **View Page Source / Xem nguồn trang:** kiểm tra chính xác chuỗi HTML đã được tải ban đầu. Với trang được tạo qua server, đây là nội dung HTML đầu vào gần nhất người dùng có thể quan sát theo cơ chế trình duyệt.
2. **Elements / Inspector:** kiểm tra cây DOM hiện thời. Phần tử do parser thêm, thẻ tự đóng, foster parenting và những thay đổi do JavaScript đều có thể xuất hiện ở đây.

Khi phân tích một lỗi, hãy hỏi:

- Phần tử nằm ở vị trí khác **ngay khi parser xây cây**, hay đã bị script di chuyển sau đó?
- Cấu trúc có `tbody`, `p` rỗng, `i` được tái tạo hoặc phần tử bị chuyển ra ngoài bảng không?
- Selector CSS đang nhắm vào **quan hệ cha/con nào** trong DOM?
- Nhãn `label for` có thật sự trỏ tới một ID duy nhất và đúng điều khiển không?
- Phần tử trong `template.content` đã được clone ra DOM hiển thị hay chưa?

### Một số phép kiểm tra ngắn

```js
// HTML nguồn không có tbody nhưng DOM có thể có.
document.querySelector("table")?.tBodies.length;

// Quan sát cấu trúc con trực tiếp.
[...document.querySelector("#vung-bang").children]
  .map((element) => element.tagName);

// Kiểm tra con của p sau khi có thẻ khối trong nguồn.
document.querySelector("p")?.querySelector("div");

// Khác biệt giữa light DOM và nội dung template.
document.querySelector("template")?.content?.children.length;
```

Các đoạn trên chỉ hoạt động khi tài liệu có những phần tử tương ứng. `?.` giúp tránh lỗi ở một số chỗ khi phần tử không tồn tại; để kiểm tra kỹ, hãy xem kết quả và cấu trúc cụ thể trong tab Elements.

## 18. Trang HTML hoàn chỉnh để thử nhiều quy tắc sửa lỗi

Ví dụ sau cố ý chứa **một vài trường hợp sai markup đã biết** để người học quan sát DOM. **Không sao chép các lỗi này vào sản phẩm thật.** Hãy lưu thành `parser-demo.html` và mở trong trình duyệt.

Trang giữ lại tiêu đề, nhãn và phần giải thích bằng HTML gốc; JavaScript chỉ **in kết quả quan sát** nếu được chạy. Khi script bị chặn, người học vẫn đọc được nội dung và có thể xem cấu trúc trong DevTools.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Quan sát HTML parser</title>
</head>
<body>
  <header>
    <h1>Thử nghiệm sửa lỗi markup của HTML parser</h1>
    <p>
      Các ví dụ dưới đây cố ý thiếu hoặc đặt sai thẻ.
      Hãy so sánh nguồn HTML với cây DOM trong DevTools.
    </p>
  </header>

  <main>
    <section aria-labelledby="tieu-de-doan">
      <h2 id="tieu-de-doan">Thử nghiệm đoạn văn</h2>
      <div id="thu-doan">
        <p>Mở đầu
        <div>Khối nằm ngoài đoạn văn sau khi phân tích.</div>
        Kết thúc
        </p>
      </div>
      <p>
        Quan sát các phần tử p trực tiếp trong vùng thu-doan.
      </p>
    </section>

    <section aria-labelledby="tieu-de-danh-sach">
      <h2 id="tieu-de-danh-sach">Thử nghiệm danh sách</h2>
      <ul id="thu-danh-sach">
        <li>Mục thứ nhất
        <li>Mục thứ hai
      </ul>
      <p>
        Quan sát số phần tử li mà DOM tạo ra.
      </p>
    </section>

    <section aria-labelledby="tieu-de-bang">
      <h2 id="tieu-de-bang">Thử nghiệm bảng</h2>
      <div id="thu-bang">
        <table id="bang-thu">
          Ghi chú đặt sai vị trí trong bảng.
          <tr>
            <th scope="col">Tên</th>
            <th scope="col">Giá trị</th>
          </tr>
          <tr>
            <td>A</td>
            <td>42</td>
          </tr>
        </table>
      </div>
      <p>
        Tìm ghi chú, tbody và các tr trong cây DOM.
      </p>
    </section>

    <section aria-labelledby="tieu-de-select">
      <h2 id="tieu-de-select">Thử nghiệm select</h2>
      <label for="thu-select">Chọn mục</label>
      <select id="thu-select" name="muc">
        <option value="1">Mục một
        <option value="2">Mục hai
      </select>
    </section>

    <section aria-labelledby="tieu-de-ket-qua">
      <h2 id="tieu-de-ket-qua">Kết quả quan sát</h2>
      <p>
        Nếu JavaScript hoạt động, kết quả được điền vào
        ô bên dưới. Nếu không, mở DevTools để xem DOM.
      </p>
      <pre id="ket-qua">Chưa chạy kiểm tra bằng script.</pre>
    </section>
  </main>

  <script>
    const output = document.querySelector("#ket-qua");
    const paragraphTest = document.querySelector("#thu-doan");
    const listTest = document.querySelector("#thu-danh-sach");
    const table = document.querySelector("#bang-thu");
    const tableRegion = document.querySelector("#thu-bang");
    const select = document.querySelector("#thu-select");

    const info = [
      "Số p trong vùng thử đoạn: " +
        paragraphTest.querySelectorAll("p").length,
      "Số li trong danh sách: " +
        listTest.querySelectorAll("li").length,
      "Số tbody được tạo: " +
        table.tBodies.length,
      "Số hàng bảng: " +
        table.rows.length,
      "Chữ chú thích là con của table? " +
        table.textContent.includes("Ghi chú đặt sai vị trí"),
      "Chữ chú thích có trong vùng ngoài bảng? " +
        tableRegion.textContent.includes("Ghi chú đặt sai vị trí"),
      "Số option: " +
        select.options.length
    ];

    output.textContent = info.join("\n");
  </script>
</body>
</html>
```

### Kết quả cần tìm

| Phép quan sát | Kết quả điển hình | Tại sao? |
| --- | --- | --- |
| Số `p` trong `#thu-doan` | **2** | `p` đầu đóng trước `div`; `</p>` sau đó có thể tạo `p` rỗng. |
| Số `li` trong `#thu-danh-sach` | **2** | `li` thứ hai làm đóng `li` đầu. |
| Số `tbody` trong `#bang-thu` | **1** | Parser tạo nhóm hàng ngầm khi gặp `tr` trực tiếp. |
| Số hàng trong `#bang-thu` | **2** | Hai `tr` vẫn trở thành hàng hợp lệ trong bảng. |
| Văn bản ghi chú là con của `table`? | **false** | Nội dung không phù hợp có thể bị foster parent ra trước bảng. |
| Văn bản ghi chú nằm trong `#thu-bang`? | **true** | Nội dung được chuyển vào vùng chứa bên ngoài bảng. |
| Số `option` trong `#thu-select` | **2** | `option` đầu được đóng khi `option` tiếp theo bắt đầu. |

**Lưu ý:** khoảng trắng và các text node khác không được liệt kê trong bảng. Đừng suy từ kết quả `children.length` của toàn vùng nếu bạn chưa phân biệt `children` (chỉ phần tử) với `childNodes` (bao gồm nút văn bản).

### Thử tiếp với CSS và script tắt

- **Tắt JavaScript:** phần `pre` sẽ giữ văn bản “Chưa chạy kiểm tra bằng script”, nhưng tiêu đề, danh sách, bảng và select vẫn có trong HTML. Các quy tắc parser **vẫn chạy**, không phụ thuộc vào script kiểm tra.
- **Tắt CSS:** ví dụ không dùng CSS tùy chỉnh; DOM vẫn được dựng. Nếu thêm CSS sau này, nó chỉ đổi cách trình bày chứ không biến mã nguồn sai thành đúng.
- **So sánh View Source và Elements:** ở nguồn không có `tbody`, còn Elements có thể hiển thị nó; văn bản ghi chú có thể chuyển ra trước bảng.
- **Kiểm tra với bàn phím:** `select` native vẫn có nhãn và thao tác bàn phím; việc sửa lỗi bảng không phải một tính năng truy cập thay thế cho cấu trúc bảng có `caption`/`th` rõ ràng.

## 19. Vì sao không nên phụ thuộc vào parser để sửa markup trong ứng dụng thật?

Các quy tắc sửa lỗi giúp trình duyệt hiển thị nội dung cũ, nhưng ứng dụng cần **DOM ổn định** để CSS, JavaScript, biểu mẫu và công nghệ hỗ trợ hoạt động đáng tin.

| Sai sót trong nguồn | DOM có thể đổi thế nào? | Tác động thực tế |
| --- | --- | --- |
| `p` chứa `div` | `p` tự đóng trước `div`, có thể có `p` rỗng. | CSS `p > div` thất bại; đoạn văn/nhóm nội dung bị chia. |
| Thiếu `</li>` | `li` có thể được đóng ngầm khi gặp mục sau. | Trang còn đọc được nhưng khó bảo trì; nội dung lồng sai có thể gây hiểu nhầm. |
| `tr` trực tiếp trong `table` | `tbody` được tạo. | Selector `table > tr` không đúng. |
| Text/`div` trực tiếp trong bảng | Foster parenting có thể chuyển nó ra ngoài bảng. | Vị trí thông tin, quan hệ bảng và truy vấn DOM khác dự đoán. |
| `td` thiếu đóng | Ô có thể được đóng ngầm theo ngữ cảnh hàng. | Dễ nhầm số ô và nhóm ô khi markup phức tạp. |
| `b` và `i` lồng chéo | Adoption agency có thể tái tạo phần tử định dạng. | Cây DOM và vùng áp dụng style khác source. |
| `a` lồng `a` | Parser xử lý lại quan hệ liên kết. | Vùng click, focus và nghĩa điều hướng có thể không như mong muốn. |
| `div` trong `select` | Token có thể bị bỏ qua hoặc xử lý theo mode riêng. | Dropdown không có cấu trúc tác giả tưởng. |
| Tự đóng `<div />` | Không tự đóng như XML. | Nội dung kế tiếp có thể bị lồng ngoài dự tính. |
| Chuỗi `</script>` thô trong script inline | Parser có thể kết thúc script sớm. | Script lỗi; phần còn lại có thể bị phân tích như HTML. |

### Quy trình viết markup bền vững

1. Viết **doctype và cấu trúc tài liệu tường minh**.
2. Chọn phần tử theo **ngữ nghĩa** thay vì chỉ theo kiểu CSS.
3. Giữ các nhóm có quy tắc riêng — `table`, `select`, `head`, `template` — đúng cấu trúc cho phép.
4. Đóng thẻ rõ ràng, ngay cả khi một số thẻ đóng có thể được lược bỏ hợp lệ.
5. Dùng công cụ **kiểm tra HTML** và xem cảnh báo về lồng phần tử, ID trùng, nhãn, bảng.
6. Khi CSS hoặc JS hành xử bất ngờ, **kiểm tra DOM thực tế** trước khi đoán lỗi.
7. Kiểm thử không có JS, CSS chậm và trên màn hình nhỏ để biết phần nội dung cốt lõi vẫn đọc được.
8. Không dùng parser để “lọc” HTML không tin cậy; dữ liệu người dùng phải được xử lý đúng ngữ cảnh và chính sách bảo mật.

**Ưu tiên sửa mã nguồn** thay vì cố sửa lại DOM sai bằng JavaScript sau khi trang đã tải: nếu script chậm hoặc lỗi, người dùng vẫn nhận cấu trúc sai.

## 20. Khi markup sai, có thể ảnh hưởng đến khả năng truy cập ra sao?

HTML parser chủ yếu giải quyết **cấu trúc DOM**, không tự suy đoán ý định truy cập của tác giả.

### Nhãn không còn trỏ đúng điều khiển

Ví dụ tác giả viết `label` sai ID:

```html
<label for="email">Email liên hệ</label>
<input id="dia-chi-email" type="email" name="email">
```

Parser có thể dựng hai phần tử, nhưng **không tự sửa** giá trị `for="email"` thành ID thật. Công nghệ hỗ trợ vẫn có thể không nhận được mối liên kết nhãn như mong muốn.

Đúng hơn:

```html
<label for="email">Email liên hệ</label>
<input id="email" type="email" name="email">
```

### Bảng dữ liệu thiếu quan hệ tiêu đề

Một bảng có `td` cho mọi ô có thể vẫn dựng DOM, nhưng trình đọc màn hình không được bảo đảm nhận ra hàng/ô tiêu đề nếu không có cấu trúc phù hợp. Hãy dùng `caption`, `th`, `scope` hoặc những phương án liên kết tiêu đề khác khi cần.

### Form có điều khiển nhưng thiếu nhãn

Parser không tự tạo `label` cho một input chỉ có `placeholder`. Người dùng cần tên trường rõ ràng, hướng dẫn và lỗi bằng chữ. **Cây DOM hợp lệ về mặt kỹ thuật chưa chắc là một giao diện dễ tiếp cận.**

### Nội dung bị chuyển vị trí

Nếu text quan trọng được foster parent khỏi bảng hoặc bị tách khỏi đoạn văn, thứ tự đọc trong DOM có thể không khớp ý định. Người dùng trình đọc màn hình thường dựa vào thứ tự và ngữ nghĩa của DOM, không nhìn bản screenshot như tác giả.

**Bài học:** sửa lỗi markup ngay tại nguồn sẽ tốt hơn để cả người dùng, trình duyệt, công cụ hỗ trợ và mã ứng dụng hiểu cùng một cấu trúc.

## 21. Bài tập thực hành

### Bài 1: Phân biệt hai loại trạng thái

Giải thích **tokenizer state** khác **insertion mode** như thế nào. Lấy ví dụ với `<textarea>` và `<table>`: cái nào liên quan cách hiểu ký tự `<`, cái nào liên quan vị trí chèn `tr`?

### Bài 2: Dự đoán `html/head/body` được tạo

Cho nguồn:

```html
<!doctype html>
<title>Trang thử</title>
<h1>Chào bạn</h1>
```

Hỏi: DOM có thể có `document.head` và `document.body` không? Vì sao vẫn nên viết cấu trúc tường minh trong tài liệu dạy học và ứng dụng?

### Bài 3: Đoạn văn bị tách

Cho:

```html
<div id="a">
  <p>Phần một
  <div>Khối</div>
  Phần hai
  </p>
</div>
```

Hãy dự đoán vị trí của `div` và lý do có thể xuất hiện `p` rỗng trong DOM. Sửa markup để có **hai đoạn văn bao quanh một khối nội dung** mà không cần dựa vào sửa lỗi.

### Bài 4: Danh sách và thẻ đóng

Cho:

```html
<ul>
  <li>A
  <li>B
  <li>C
</ul>
```

Parser tạo mấy phần tử `li`? Vì sao dùng thẻ đóng tường minh vẫn hữu ích? `<ul><div>...</div></ul>` có tự biến `div` thành `li` đúng ngữ nghĩa không?

### Bài 5: Bảng thiếu `tbody`

Cho:

```html
<table id="bang">
  <tr><td>1</td></tr>
  <tr><td>2</td></tr>
</table>
```

Dự đoán `document.querySelector("#bang").tBodies.length`. Selector `#bang > tr` có chọn hai hàng không? Hãy viết lại bảng có `caption` và `tbody` tường minh.

### Bài 6: Foster parenting

Cho:

```html
<div id="ngoai">
  <table id="trong">
    Ghi chú trước hàng
    <tr><td>42</td></tr>
  </table>
</div>
```

Văn bản “Ghi chú trước hàng” chắc chắn là text node trong `table` chứ? Nêu cơ chế parser có thể áp dụng và viết lại HTML để ghi chú nằm **ngoài bảng** một cách chủ ý.

### Bài 7: Lồng chéo thẻ định dạng

Cho:

```html
<b><i>A</b>B</i>
```

Vì sao mô hình ngăn xếp đơn giản không đủ để giải thích DOM kết quả? Hãy mô tả cấu trúc tương đương mà HTML parser có thể dựng, sau đó sửa nguồn để đạt hiệu ứng chữ “A” vừa đậm vừa nghiêng và “B” chỉ nghiêng.

### Bài 8: `select` và `template`

Hãy trả lời:

1. Vì sao `<select><div>Nhóm</div><option>A</option></select>` không phải cách thiết kế cấu trúc dropdown nên dùng?
2. `template.querySelector("p")` có nhất thiết tìm thấy `p` nằm trong markup của template không?
3. API nào phù hợp để truy cập nội dung template và nhân bản vào tài liệu?

### Bài 9: View Source và Elements

Một trang có source `<table><tr><td>A</td></tr></table>`. Trong DevTools **Elements** lại có `tbody`. Bạn kết luận:

1. Có chắc JavaScript đã thêm `tbody` không?
2. Làm sao kiểm tra HTML nguồn khác DOM ở điểm nào?
3. Vì sao không nên sửa CSS bằng `table > tr` khi DOM thực tế có `tbody`?

### Bài 10: Markup và lỗi script

Một trang chỉ tạo tiêu đề và liên kết sau khi JavaScript chạy. Khi script lỗi 404, nội dung chính trống. Hãy viết lại mẫu có **tiêu đề, đoạn mô tả và liên kết bằng HTML gốc**, rồi mô tả phần nào nên để JavaScript nâng cấp. Giải thích vì sao HTML parser khôi phục lỗi cú pháp không thể tự tạo nội dung ứng dụng bị thiếu.

### Bài 11: Phân tích `</script>` trong chuỗi

Cho một script inline có chuỗi JavaScript chứa nguyên văn `"</script>"`. Vì sao parser có thể kết thúc script sớm? Nêu một cách viết an toàn hơn cho ví dụ, và phân biệt đây là vấn đề **trạng thái tokenizer** hay **foster parenting**.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Tokenizer quyết định cách tách chuỗi thành token và xử lý ký tự ở trạng thái thích hợp, ví dụ RCDATA của `textarea`. Insertion mode quyết định cách chèn token vào cây, ví dụ ở ngữ cảnh `table` có thể tạo `tbody` và đưa `tr` vào đó.

**Bài 2:** Có. Parser HTML có các chế độ đầu tài liệu có thể tạo `html`, `head`, `body` ngầm. Viết rõ cấu trúc, `lang="vi"` và metadata giúp nguồn dễ hiểu, dễ kiểm tra hơn.

**Bài 3:** `p` đầu đóng trước `div`; “Phần hai” có thể trở thành văn bản ngoài `p`. End tag `</p>` sau đó có thể tạo một `p` rỗng. Sửa:

```html
<div id="a">
  <p>Phần một</p>
  <div>Khối</div>
  <p>Phần hai</p>
</div>
```

**Bài 4:** Ba `li`. Parser đóng ngầm `li` cũ khi gặp `li` mới trong ngữ cảnh thích hợp. Thẻ đóng rõ giúp người đọc bảo trì. `div` bên trong `ul` không tự biến thành `li` đúng nghĩa chỉ vì parser sửa lỗi.

**Bài 5:** Với ví dụ, `tBodies.length` thường là 1; `#bang > tr` không chọn các hàng vì `tr` nằm trong `tbody`. Sửa:

```html
<table id="bang">
  <caption>Các giá trị thử</caption>
  <tbody>
    <tr><td>1</td></tr>
    <tr><td>2</td></tr>
  </tbody>
</table>
```

**Bài 6:** Không. Trong ngữ cảnh bảng, chuỗi không chỉ khoảng trắng có thể bị foster parent ra trước `table`. Sửa:

```html
<div id="ngoai">
  <p>Ghi chú trước hàng</p>
  <table id="trong">
    <tbody>
      <tr><td>42</td></tr>
    </tbody>
  </table>
</div>
```

**Bài 7:** HTML có adoption agency algorithm cho nhiều phần tử định dạng bị lồng sai; có thể thu được cấu trúc tương đương `<b><i>A</i></b><i>B</i>`. Viết đúng nguồn trực tiếp theo cấu trúc ấy.

**Bài 8:** (1) `select` có quy tắc phân tích và mô hình nội dung riêng; một `div` tùy ý không được dùng như container option trong select truyền thống. Dùng `optgroup` khi cần. (2) Không: nội dung nằm trong `template.content`. (3) `template.content.querySelector("p")` và `template.content.cloneNode(true)`.

**Bài 9:** (1) Không: parser HTML tự thêm `tbody`. (2) So sánh View Source với Elements, kiểm tra DOM bằng API và tắt script khi cần loại trừ thay đổi động. (3) Quan hệ cha-con trong DOM không như selector dự đoán; dùng `table > tbody > tr` hoặc cấu trúc tường minh.

**Bài 10:** Ví dụ:

```html
<article>
  <h2>Bài học HTML</h2>
  <p>Tìm hiểu DOM và cách parser dựng tài liệu.</p>
  <a href="/bai-hoc/html">Đọc bài học</a>
</article>
```

JavaScript có thể nâng cấp bộ đếm, lọc hoặc tương tác phụ; không tạo toàn bộ nội dung cốt lõi rồi để trang trống khi lỗi. Parser chỉ sửa được một số lỗi **cấu trúc HTML nó nhận được**, không tự bịa dữ liệu ứng dụng.

**Bài 11:** Trong script inline, tokenizer ở trạng thái script data có các quy tắc nhận biết end tag `</script>`. Dạng chuỗi thô có thể làm nó đóng script trước ý định JavaScript. Có thể viết `"<\/script>"` trong mã JavaScript để không tạo đúng chuỗi đóng thẻ thô trong nguồn HTML, hoặc dùng tệp JS ngoài. Đây là vấn đề tokenizer/script data, không phải foster parenting.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): tokenization, tree construction, insertion modes và quy tắc khôi phục lỗi.
- [WHATWG HTML — The "in body" insertion mode](https://html.spec.whatwg.org/multipage/parsing.html#parsing-main-inbody): đóng ngầm đoạn văn, danh sách và xử lý phần tử định dạng.
- [WHATWG HTML — The "in table" insertion mode](https://html.spec.whatwg.org/multipage/parsing.html#parsing-main-intable): xử lý bảng và nội dung không phù hợp.
- [WHATWG HTML — The adoption agency algorithm](https://html.spec.whatwg.org/multipage/parsing.html#adoption-agency-algorithm): lồng sai các phần tử định dạng.
- [MDN — HTML parser](https://developer.mozilla.org/en-US/docs/Web/HTML): tài liệu nền tảng về HTML và cách trình duyệt xử lý markup.
- [MDN — Document Object Model](https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model): quan sát và làm việc với cây DOM.
- [MDN — HTMLTableElement](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTableElement): `tBodies`, `rows` và API bảng.
- [MDN — `<template>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template): phân biệt nội dung mẫu và DOM hiển thị.
- [W3C WAI — Tables Tutorial](https://www.w3.org/WAI/tutorials/tables/): cấu trúc bảng có ngữ nghĩa và khả năng truy cập.

## Ghi nhớ

- HTML parser gồm **tokenizer** và **tree constructor**; insertion mode của tree constructor phụ thuộc ngữ cảnh như `head`, `body`, `table`, `select` và `template`.
- Trình duyệt **có thể tự thêm `html/head/body`, tạo `tbody`, tự đóng `p/li/td/option`, chuyển nội dung không hợp lệ khỏi bảng và tái tạo phần tử định dạng khi lồng sai**.
- **View Source không đồng nghĩa với Elements/DOM**. CSS và JavaScript vận hành trên DOM đã dựng, không trực tiếp trên chuỗi markup tác giả tưởng tượng.
- **Foster parenting** giải thích vì sao text hoặc phần tử sai vị trí trong bảng có thể nằm **trước bảng**; **adoption agency algorithm** giải thích một số trường hợp lồng sai định dạng inline.
- Chế độ của tokenizer ảnh hưởng cách hiểu nội dung `script/style/title/textarea`, kể cả chuỗi đóng `</script>` trong script inline.
- **Khôi phục lỗi không bảo đảm HTML hợp lệ, ngữ nghĩa đúng, khả năng truy cập hoặc an toàn.** Parser không tự tạo nhãn hợp lệ, tiêu đề bảng phù hợp hoặc bảo vệ dữ liệu không tin cậy.
- Viết **markup tường minh, đúng cấu trúc**, kiểm tra DOM thực tế và dùng HTML native cho nội dung/biểu mẫu cốt lõi; CSS và JavaScript có thể nâng cấp nhưng không nên là điều kiện để trang tồn tại.

Trong **WEB_HTML**, hiểu insertion mode giúp bạn giải thích những DOM “bất ngờ” mà không phải đoán mò. Tuy nhiên, mục tiêu không phải tận dụng tối đa khả năng sửa lỗi của trình duyệt: **mục tiêu là viết HTML đủ rõ, đúng ngữ nghĩa và dễ kiểm tra để parser không cần đoán ý tác giả**, nhờ đó nội dung và chức năng thiết yếu vẫn đáng tin cậy khi tài nguyên hoặc mạng hoạt động không thuận lợi.
