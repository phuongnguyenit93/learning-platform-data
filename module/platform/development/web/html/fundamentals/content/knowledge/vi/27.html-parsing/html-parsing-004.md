# Tự đóng hoặc bổ sung phần tử và khác biệt so với mã nguồn

Một trang HTML có thể trông bình thường dù **mã nguồn không ghi đủ các thẻ mà người đọc tưởng cần có**, hoặc chứa một cấu trúc tưởng như lồng nhau nhưng **trình duyệt tạo cây DOM khác hẳn**. Khi mở **View Page Source**, bạn thấy chuỗi HTML máy chủ gửi; khi mở **Elements** trong Developer Tools, bạn thấy cây nút mà trình duyệt đã xây dựng và có thể đã được JavaScript sửa đổi.

Ví dụ nguồn chỉ có:

~~~html
<!doctype html>
<title>Trang học HTML</title>
<h1>Chào mừng</h1>
<p>Bài học đầu tiên.
~~~

Trình duyệt vẫn có thể tạo một tài liệu với các phần tử `html`, `head` và `body`, đồng thời kết thúc đoạn `p` khi phù hợp. Những phần tử hoặc ranh giới không được viết tường minh trong nguồn có thể **xuất hiện trong DOM** vì thuật toán phân tích HTML đã tạo chúng.

Đây không phải trình duyệt “đoán mò”. **HTML parser** có bộ quy tắc chuẩn hóa về token, ngăn xếp các phần tử đang mở, **kết thúc thẻ ngầm định** (*implied end tags*), chèn phần tử còn thiếu và phục hồi một số cấu trúc sai. Những quy tắc này quyết định nội dung thuộc cha nào, tác động trực tiếp đến CSS, JavaScript, bảng dữ liệu và cả khả năng tiếp cận.

Bài thuộc chương **Phân tích tài liệu** của module **WEB_HTML**. Mục tiêu là hiểu cách trình duyệt phân tích nguồn, tạo DOM và tải tài nguyên, từ đó viết HTML đúng ngữ nghĩa, dễ tiếp cận và có thể sử dụng khi tải chậm hoặc JavaScript/CSS lỗi.

Sau bài này, bạn có thể:

1. Phân biệt **phần tử rỗng (void element)**, **thẻ đóng có thể lược bỏ**, **kết thúc ngầm định trong parser** và cú pháp `/>`.
2. Giải thích tại sao `p`, `li`, `dt`/`dd`, `option`, ô bảng và nhiều phần tử khác có thể tự kết thúc khi token mới xuất hiện.
3. Nhận ra các phần tử `html`, `head`, `body`, `tbody`… có thể được **chèn vào cây** dù không viết thẻ mở tường minh.
4. Dự đoán những trường hợp parser **tái sắp xếp hoặc bỏ qua token**, dẫn đến cây khác nguồn.
5. So sánh **View Source**, **Elements**, `outerHTML`, `view-source:`, `DOMParser` và HTML parser khi dùng `innerHTML`.
6. Debug selector CSS, mã JavaScript, bảng, form và cấu trúc heading dựa trên **DOM thực tế**, không chỉ dựa trên cách thụt dòng mã nguồn.
7. Viết ví dụ HTML rõ ràng và kiểm thử khả năng hoạt động khi tài nguyên tải chậm hoặc lỗi.

## 1. Chuỗi nguồn HTML không phải cây DOM

Hãy phân biệt ba lớp:

| Lớp | Nội dung | Quan sát ở đâu? |
| --- | --- | --- |
| **HTML source** | Chuỗi ký tự do tác giả viết hoặc máy chủ trả về; có thẻ, thuộc tính, khoảng trắng, chú thích. | View Page Source, tab Network → Response, tệp HTML. |
| **DOM** | Cây các nút `Document`, `Element`, `Text`, `Comment`… được trình duyệt tạo từ phân tích HTML và có thể bị script thay đổi. | Developer Tools → Elements, JavaScript DOM API. |
| **Giao diện hiển thị** | Kết quả bố cục, CSS, font, hình ảnh và trạng thái tương tác từ DOM cùng các tài nguyên. | Trang đang xem, tab Rendering/Layout, công cụ trợ năng. |

Ba lớp **không phải bản sao một-một**.

Một nguồn chưa khai báo `<body>` vẫn có thể tạo `document.body`. Một thẻ `<p>` không đóng có thể được parser kết thúc trước `<section>`. Một `<tr>` có thể nằm trong `<tbody>` do parser chèn. Mặt khác, JavaScript có thể thêm, xóa hoặc di chuyển nút sau khi tải, khiến **Elements** khác nguồn thêm một lần nữa.

### Các bước đơn giản hóa

~~~text
Byte của tài liệu HTML
  |
  v
Giải mã ký tự (charset) → Chuỗi HTML
  |
  v
Tokenizer → token mở, token đóng, văn bản, comment, doctype...
  |
  v
Tree construction → cây DOM
  |                 - ngăn xếp phần tử đang mở
  |                 - insertion modes
  |                 - chèn phần tử cần thiết
  |                 - kết thúc phần tử ngầm định
  |                 - xử lý token không hợp lệ
  v
CSS, script, layout và giao diện
~~~

Thuật toán này không phải một regex chỉ tìm cặp `<tag>... </tag>`. **Ngữ cảnh** rất quan trọng: cùng token `<tr>` có thể được xử lý khác nhau tùy parser đang ở trong bảng hay không; một dấu `/>` được hiểu khác giữa HTML và SVG.

### Mã nguồn có thể rút gọn mà vẫn hợp lệ

Đối với HTML, **một số thẻ mở hoặc đóng được phép lược bỏ trong điều kiện xác định**. Vì vậy, “không thấy `</li>`” không mặc định có nghĩa trang bị lỗi. Ngược lại, “trang hiển thị được” **không chứng minh** nguồn hợp lệ hoặc cây DOM khớp ý định.

## 2. Ba loại hiện tượng dễ bị gọi chung là “tự đóng”

| Hiện tượng | Ví dụ | Cách hiểu chính xác |
| --- | --- | --- |
| **Void element** | `<br>`, `<img>`, `<input>` | Phần tử HTML được định nghĩa **không có nội dung và không có thẻ đóng**. |
| **Thẻ đóng có thể lược bỏ** | `<li>Một<li>Hai` | Có những ngữ cảnh chuẩn cho phép bỏ `</li>`; parser vẫn xây hai phần tử `li`. |
| **Parser tự kết thúc hoặc sửa cây** | `<p>Đầu<div>Khối</div>` | Một phần tử mới khiến parser kết thúc `p` theo thuật toán, ngay cả khi tác giả tưởng `div` sẽ nằm trong `p`. |

Ngoài ra còn có cú pháp trông giống tự đóng:

~~~html
<div />
~~~

Trong tài liệu **HTML được phân tích theo `text/html`**, dấu `/` cuối **không làm `div` tự đóng**. Đây là điểm khác biệt với XML/XHTML hoặc nội dung SVG/MathML trong ngữ cảnh phù hợp.

**Quy tắc thực hành:** dùng từ “void” cho phần tử được thiết kế không có nội dung; dùng “lược bỏ thẻ đóng” khi cú pháp HTML cho phép; dùng “kết thúc/chèn theo thuật toán parser” khi giải thích cây DOM được tạo. Tránh dùng tất cả dưới một tên “self-closing”.

## 3. Void element: không có thẻ đóng, không có nội dung

Danh sách void element thông thường trong cú pháp HTML:

| Nhóm | Phần tử |
| --- | --- |
| Tài nguyên và metadata | `base`, `link`, `meta` |
| Ngắt dòng, phân cách và ảnh | `br`, `hr`, `img`, `wbr` |
| Biểu mẫu và media | `input`, `source`, `track` |
| Khác | `area`, `col`, `embed`, `param` (lịch sử/đã lỗi thời) |

Ví dụ đúng:

~~~html
<img src="/images/semantic-html.png" alt="Sơ đồ cấu trúc trang HTML">
<br>
<input type="email" name="email">
<meta charset="utf-8">
~~~

Không viết thẻ đóng cho các phần tử này:

~~~html
<!-- Sai cú pháp HTML -->
<img src="/images/demo.png" alt="Ảnh ví dụ"></img>
<br></br>
<input type="text" name="q"></input>
~~~

Parser có quy tắc phục hồi riêng cho từng end tag không hợp lệ; ví dụ `</br>` có xử lý khác một số end tag vô nghĩa khác. Nhưng **không nên dựa vào phục hồi lỗi** để viết HTML. Hãy kiểm tra bằng HTML validator và sửa cú pháp gốc.

### Dấu gạch chéo ở cuối void element

Trong HTML, bạn có thể bắt gặp:

~~~html
<img src="/a.png" alt="Ví dụ" />
<input type="text" name="q" />
~~~

Với void element và cú pháp HTML, dấu `/` trước `>` là **không cần thiết và không tạo cơ chế đóng bổ sung**. `<img>` vốn đã là phần tử không có nội dung. Nhiều công cụ format thêm dấu `/` do thói quen từ XHTML hoặc JSX, nhưng người học HTML nên hiểu rõ nó **không mang nghĩa self-closing XML** ở đây.

### Cạm bẫy: thuộc tính không có dấu nháy

~~~html
<img src=https://example.test/diagram.svg/>
~~~

Trong chuỗi trên, dấu `/` có thể được parser xem là **một phần của giá trị thuộc tính `src`**, vì nó đứng ngay sau giá trị không có dấu nháy, không có khoảng trắng:

~~~text
src = "https://example.test/diagram.svg/"
~~~

Đường dẫn khác với `https://example.test/diagram.svg`. Hãy ưu tiên **thuộc tính có dấu nháy**:

~~~html
<img src="https://example.test/diagram.svg"
     alt="Sơ đồ luồng phân tích HTML">
~~~

Địa chỉ `example.test` và tệp ảnh ở đây là ví dụ; trang thực tế phải có tài nguyên tương ứng và luôn cung cấp `alt` có ý nghĩa trong ngữ cảnh.

## 4. `<div />` không tự đóng trong HTML

Một lỗi dễ mắc khi quen JSX, Vue hoặc XML:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Thử dấu gạch chéo</title>
  </head>
  <body>
    <div id="box" />
    <p id="message">Dòng sau.</p>
  </body>
</html>
~~~

Tác giả có thể nghĩ `div#box` rỗng và `p#message` là phần tử **cùng cấp**. Nhưng trong `text/html`, dấu `/` trên `div` không đóng phần tử. Parser có thể tạo cây về mặt cấu trúc tương đương:

~~~text
body
└── div#box
    └── p#message
        └── "Dòng sau."
~~~

Vì `div` vẫn đang mở khi token `<p>` xuất hiện, đoạn `p` trở thành con của `div`. Đến `</body>`/cuối tài liệu, parser kết thúc những phần tử còn mở phù hợp.

Viết đúng ý định:

~~~html
<div id="box"></div>
<p id="message">Dòng sau.</p>
~~~

### Hậu quả đối với CSS và JavaScript

Với nguồn sai, selector:

~~~css
div#box > p#message {
  font-weight: bold;
}
~~~

có thể khớp **ngoài dự kiến**, trong khi tác giả tin hai phần tử ngang hàng. Và:

~~~javascript
const message = document.querySelector("#message");
console.log(message?.parentElement?.id);
~~~

có thể in `"box"` thay vì ID của phần tử `body` hoặc một cha dự định khác.

**Đừng sửa hiện tượng này bằng `z-index` hoặc CSS margin.** Cần sửa cấu trúc HTML, dùng `</div>` rõ ràng.

## 5. `/>` trong SVG/MathML khác với `/>` trên HTML

SVG và MathML là **foreign content** có quy tắc tích hợp riêng trong HTML parser. Trong ngữ cảnh SVG:

~~~html
<svg viewBox="0 0 100 100" width="100" height="100"
     role="img" aria-label="Hình tròn minh họa">
  <circle cx="50" cy="50" r="35" />
</svg>
~~~

`<circle ... />` có thể là **thẻ tự đóng thật sự** trong nội dung SVG. Nó không có con, được kết thúc bởi dấu `/>` theo quy tắc tương ứng với namespace SVG.

So sánh:

~~~html
<!-- HTML non-void: KHÔNG tự đóng -->
<span />

<!-- SVG foreign element: có thể tự đóng -->
<svg xmlns="http://www.w3.org/2000/svg">
  <path d="M 0 0 L 10 10" />
</svg>
~~~

Phần tử `span` trong HTML cần cặp `<span></span>` nếu muốn rỗng. `path` thuộc namespace SVG, cho phép `/>` theo các quy tắc dành cho foreign content.

### Content type mới là mấu chốt

| Tài liệu hoặc ngữ cảnh | Cách phân tích |
| --- | --- |
| Trang gửi như `text/html` | **HTML parser** với cơ chế phục hồi, thẻ đóng ngầm định và chèn phần tử. |
| Tài liệu XHTML thực sự gửi như `application/xhtml+xml` | **XML parser**: yêu cầu cấu trúc hợp lệ theo XML, cú pháp `/>` có tác dụng. |
| SVG nội tuyến trong HTML | HTML parser chuyển sang quy tắc **foreign content** cho phần tử SVG. |

Không thể khiến cả trang HTML vận hành như XHTML chỉ bằng cách thêm `/>` lên thẻ hoặc đặt `xmlns` trên `html` nếu tài liệu vẫn được phục vụ dưới `text/html`.

## 6. `p`: kết thúc trước nhiều phần tử dạng khối

Ví dụ:

~~~html
<p>Đây là lời dẫn.
<section>
  <h2>Phần tiếp theo</h2>
  <p>Nội dung phần này.</p>
</section>
~~~

`p` không phải vùng chứa cho `section`. Khi parser gặp `<section>` trong ngữ cảnh HTML thông thường, nó **kết thúc `p` đang mở** trước khi tạo `section`.

Cây DOM về mặt phần tử:

~~~text
body
├── p
│   └── "Đây là lời dẫn."
└── section
    ├── h2
    │   └── "Phần tiếp theo"
    └── p
        └── "Nội dung phần này."
~~~

Nếu HTML có khoảng trắng và xuống dòng, DOM còn có các **text node khoảng trắng**. Sơ đồ ở đây lược bỏ chúng để tập trung vào phần tử.

### Các thẻ thường kích hoạt kết thúc `p` đang mở

Trong nhiều ngữ cảnh `in body`, việc gặp các phần tử như `div`, `section`, `article`, `h1`–`h6`, `ul`, `ol`, `table`, `form`, `blockquote`… khiến parser đóng `p` đang mở trước khi tiếp tục.

Ví dụ:

~~~html
<p>Đoạn một
<p>Đoạn hai
<h2>Tiêu đề tiếp theo</h2>
~~~

Kết quả có **hai phần tử `p` ngang hàng** rồi tới `h2`, không phải đoạn hai lồng trong đoạn một.

### Đoạn `p` chứa `div` sai ý định

~~~html
<p>
  Giới thiệu
  <div class="note">Lưu ý.</div>
  Kết luận.
</p>
~~~

Trình duyệt không biến `div` thành con hợp lệ của `p`. Trong ngữ cảnh ví dụ này, `p` ban đầu kết thúc trước `div`; chữ “Kết luận.” có thể trở thành text node bên ngoài, và token `</p>` cuối **có thể khiến parser tạo thêm một `p` rỗng** theo quy tắc xử lý end tag `p` không có phần tử `p` thích hợp đang mở.

Để diễn đạt một đoạn văn với chú thích giữa hai đoạn, hãy viết rõ:

~~~html
<p>Giới thiệu.</p>
<aside class="note">
  <p>Lưu ý có liên quan.</p>
</aside>
<p>Kết luận.</p>
~~~

**Phần tử `p` không dùng để bao trùm bố cục cả một mục**. Dùng `section`, `div` hoặc một cấu trúc ngữ nghĩa phù hợp làm container rồi đặt các đoạn `p` bên trong.

## 7. `li`: thẻ mở tiếp theo có thể kết thúc mục trước

Mã nguồn:

~~~html
<ul>
  <li>Phần tử tài liệu
  <li>Thuộc tính toàn cục
  <li>Cấu trúc DOM
</ul>
~~~

Đây có thể là cú pháp HTML hợp lệ do thẻ đóng `li` được phép lược bỏ trong những điều kiện xác định. Khi token `<li>` mới xuất hiện, parser kết thúc mục `li` trước đó ở ngữ cảnh danh sách phù hợp.

DOM về mặt phần tử:

~~~text
ul
├── li → "Phần tử tài liệu"
├── li → "Thuộc tính toàn cục"
└── li → "Cấu trúc DOM"
~~~

Không phải:

~~~text
ul
└── li
    └── li
        └── li
~~~

### Phân biệt danh sách hai cấp có chủ đích

Nếu muốn danh sách lồng, viết `ul` con:

~~~html
<ul>
  <li>
    Kiến thức HTML
    <ul>
      <li>Cú pháp</li>
      <li>DOM</li>
    </ul>
  </li>
  <li>Thực hành</li>
</ul>
~~~

Đừng dựa vào việc **thiếu `</li>`** để tạo danh sách phân cấp. Cấu trúc DOM thực, quan hệ cha–con và khả năng tiếp cận của danh sách phụ thuộc thẻ `ul`/`ol` lồng đúng.

### Lược bỏ hợp lệ không phải lời khuyên viết thiếu hết

Đối với tài liệu học tập, template hoặc HTML được nhiều nhóm bảo trì, viết `</li>` tường minh thường dễ đọc và tránh lỗi khi cấu trúc được chỉnh sửa. Nói “có thể lược bỏ” là mô tả **ngữ pháp HTML**, không phải yêu cầu phải rút ngắn mã.

## 8. `dt` và `dd` trong danh sách mô tả

Một danh sách mô tả:

~~~html
<dl>
  <dt>HTML
  <dd>Ngôn ngữ đánh dấu cấu trúc tài liệu.
  <dt>DOM
  <dd>Biểu diễn tài liệu dưới dạng cây nút.
</dl>
~~~

Parser kết thúc các phần tử `dt` và `dd` trong ngữ cảnh thích hợp khi xuất hiện `dt`/`dd` tiếp theo, tạo những phần tử **ngang hàng** dưới `dl` (có thể có các nhóm con `div` nếu được viết theo đúng cấu trúc cho phép).

Mã rõ ràng hơn:

~~~html
<dl>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu cấu trúc tài liệu.</dd>

  <dt>DOM</dt>
  <dd>Biểu diễn tài liệu dưới dạng cây nút.</dd>
</dl>
~~~

Với trình đọc màn hình, cấu trúc `dl`/`dt`/`dd` giúp biểu diễn quan hệ thuật ngữ–mô tả. Thêm `div` tùy tiện hoặc chỉ dùng khoảng cách CSS **không thay thế ngữ nghĩa danh sách mô tả**.

### Một lỗi thường gặp

~~~html
<dl>
  <dt>HTML
  <p>Đây là diễn giải.</p>
</dl>
~~~

Đừng nghĩ `p` xuất hiện sẽ biến thành một `dd` tương ứng. Parser có thể xử lý token theo ngữ cảnh, nhưng **không tự suy ra ý nghĩa nghiệp vụ rằng đoạn văn phải là “definition”**. Hãy viết `<dd>...</dd>` nếu muốn đánh dấu nội dung mô tả.

## 9. `option` và `optgroup`: ranh giới lựa chọn

Trong `select`, một thẻ `option` mới thường kết thúc lựa chọn trước:

~~~html
<label for="lesson-type">Loại bài học</label>
<select id="lesson-type" name="type">
  <option value="basic">Cơ bản
  <option value="advanced">Nâng cao
</select>
~~~

Kết quả là hai `option` riêng:

~~~text
select#lesson-type
├── option[value="basic"] → "Cơ bản"
└── option[value="advanced"] → "Nâng cao"
~~~

Tương tự, `optgroup` có những quy tắc đóng ngầm định trong trình phân tích `select`. Nhưng thẻ `option` không phải void element: nó **có nội dung văn bản** và **có thể viết thẻ đóng tường minh**.

Ưu tiên dạng dễ đọc:

~~~html
<select id="lesson-type-2" name="type">
  <optgroup label="Theo cấp độ">
    <option value="basic">Cơ bản</option>
    <option value="advanced">Nâng cao</option>
  </optgroup>
</select>
~~~

Nếu muốn một `<option>` rỗng làm lời nhắc chọn, hãy đặt `value=""` tường minh và kiểm tra với `required`/backend khi thích hợp; parser không tự biết lựa chọn rỗng có ý nghĩa “chưa chọn”.

## 10. Bảng HTML: trình duyệt có thể tự thêm `tbody`

Xem bảng nguồn:

~~~html
<table id="scores">
  <tr>
    <th scope="col">Tên</th>
    <th scope="col">Điểm</th>
  </tr>
  <tr>
    <td>An</td>
    <td>8</td>
  </tr>
</table>
~~~

Trong **tài liệu được phân tích bằng HTML parser**, khi `tr` xuất hiện trực tiếp dưới `table` trong ngữ cảnh phù hợp, trình duyệt có thể tự **chèn `tbody`**. Cây phần tử thực tế:

~~~text
table#scores
└── tbody          ← không viết trong nguồn
    ├── tr
    │   ├── th → "Tên"
    │   └── th → "Điểm"
    └── tr
        ├── td → "An"
        └── td → "8"
~~~

### Tại sao điều này quan trọng với selector CSS?

Giả sử tác giả viết:

~~~css
/* Không khớp hàng nếu DOM có tbody làm cha trực tiếp */
table#scores > tr {
  border-bottom: 1px solid #777;
}
~~~

Selector `>` chỉ chọn **con trực tiếp**. Nhưng `tr` đã nằm trong `tbody`, nên quy tắc có thể không áp dụng.

Sửa:

~~~css
table#scores > tbody > tr {
  border-bottom: 1px solid #777;
}

/* Hoặc khi muốn mọi tr hậu duệ theo cấu trúc bảng */
table#scores tr {
  border-bottom: 1px solid #777;
}
~~~

Không phải mọi bảng luôn có `tbody`: một bảng có thể dùng `thead`, `tfoot`, hoặc các cấu trúc hợp lệ khác. Điều cần nhớ là **việc có một `tr` trực tiếp trong HTML nguồn không bảo đảm `tr` là con trực tiếp của `table` trong DOM**.

### Kiểm tra bằng DOM API

~~~javascript
const table = document.querySelector("#scores");

if (table) {
  console.log("Số tbody:", table.tBodies.length);
  console.log("Phần tử con trực tiếp đầu:", table.firstElementChild?.tagName);
  console.log("Hàng:", table.rows.length);
  console.log("CSS table > tr khớp:", table.querySelectorAll(":scope > tr").length);
}
~~~

Với bảng ở trên, trong tài liệu HTML thông thường, bạn thường thấy `tBodies.length === 1`, `firstElementChild.tagName === "TBODY"` và `:scope > tr` không khớp hàng nào.

### Viết `tbody` tường minh giúp người khác hiểu đúng

~~~html
<table>
  <caption>Điểm bài kiểm tra</caption>
  <thead>
    <tr>
      <th scope="col">Tên</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">An</th>
      <td>8</td>
    </tr>
  </tbody>
</table>
~~~

Mẫu này không chỉ giúp DOM rõ ràng mà còn biểu diễn tiêu đề bảng, phân nhóm hàng và quan hệ dữ liệu. **`tbody` không tự thay thế `caption` hoặc `th scope`**: cần thiết kế ngữ nghĩa bảng riêng.

## 11. Ô và hàng bảng cũng có thể kết thúc ngầm định

Nguồn bảng rút gọn:

~~~html
<table>
  <tr><td>Họ tên<td>Điểm
  <tr><td>Minh<td>9
</table>
~~~

Trong các **insertion mode** liên quan đến bảng:

- Gặp `<td>` tiếp theo có thể khiến parser kết thúc ô `td` trước.
- Gặp `<tr>` tiếp theo có thể khiến parser kết thúc hàng `tr` đang mở.
- Khi gặp `</table>`, parser xử lý việc kết thúc các phần tử hàng/nhóm hàng còn đang mở theo quy tắc.

Về mặt phần tử, kết quả tương đương:

~~~html
<table>
  <tbody>
    <tr>
      <td>Họ tên</td>
      <td>Điểm</td>
    </tr>
    <tr>
      <td>Minh</td>
      <td>9</td>
    </tr>
  </tbody>
</table>
~~~

Điều này giải thích tại sao **thiếu `</td>` trong một ví dụ hợp lệ có thể vẫn tạo đúng hai cột**, nhưng việc lược bỏ thẻ đóng không nên trở thành thói quen khi viết bảng phức tạp, có `rowspan`/`colspan` hoặc cập nhật DOM bằng JS.

### Một trường hợp phải phân biệt: `td` và `tr` không phải void

~~~html
<td>9</td>
<tr><td>9</td></tr>
~~~

Các phần tử này có nội dung và có thể viết thẻ đóng. **Không gọi chúng là phần tử tự đóng `/>`**. Quy tắc là *ngầm định kết thúc* trong bối cảnh parser bảng.

### Vì sao nên kiểm tra các cột?

Việc parser sửa cây **không tự suy ra logic nghiệp vụ**. Nếu tác giả gán nhầm `rowspan` hoặc thêm `td` vào vị trí sai, trình duyệt có thể xây bảng khác ý định; người dùng trình đọc màn hình sẽ gặp khó khăn với liên kết hàng–cột.

Hãy dùng bảng dữ liệu thật với:

- `caption` khi cần tên bảng.
- `th` để đánh dấu ô tiêu đề.
- `scope="col"` hoặc `scope="row"` khi phù hợp.
- Các nhóm `thead`/`tbody`/`tfoot` rõ ràng nếu bảng cần phân nhóm.
- Kiểm tra DOM và cách đọc bảng, không chỉ đường viền nhìn thấy.

## 12. Bảng có thể khiến nút bị chuyển khỏi chỗ tác giả viết: foster parenting

HTML parser không chỉ đóng hoặc chèn thẻ. Nó còn có thể **đặt một phần tử vào vị trí khác** khi token xuất hiện ở vị trí không được phép, đặc biệt trong bảng.

Nguồn HTML không hợp lệ:

~~~html
<div id="report">
  <table id="data">
    <div id="note">Giải thích bảng.</div>
    <tr><td>8</td></tr>
  </table>
</div>
~~~

`div#note` không phải nội dung trực tiếp hợp lệ của `table`. Với thuật toán **foster parenting**, browser có thể chuyển nút này **ra trước bảng** trong cha chung:

~~~text
div#report
├── div#note  → "Giải thích bảng."
└── table#data
    └── tbody
        └── tr
            └── td → "8"
~~~

Bạn viết `div#note` *bên trong* `table` ở nguồn nhưng DOM đặt nó **ngoài `table`**. Đây là ví dụ rõ cho thấy việc **thụt lề trong source không chứng minh quan hệ cha–con**.

### Sửa cấu trúc, không thêm CSS để che lỗi

Nếu phần văn bản là tên bảng:

~~~html
<table>
  <caption>Điểm bài học</caption>
  <tbody>
    <tr><td>8</td></tr>
  </tbody>
</table>
~~~

Nếu `note` là đoạn giải thích độc lập:

~~~html
<div id="report">
  <p id="note">Giải thích bảng.</p>
  <table id="data">
    <tbody>
      <tr><td>8</td></tr>
    </tbody>
  </table>
</div>
~~~

Nếu thực sự muốn nội dung bên trong **một ô**, đặt nó trong `td` hoặc `th`:

~~~html
<table>
  <tbody>
    <tr>
      <td>
        <p>Giải thích về giá trị.</p>
      </td>
    </tr>
  </tbody>
</table>
~~~

**Không dùng `div` trực tiếp dưới `table` để làm caption hoặc nội dung trước hàng**. Parser có lý do để xử lý nó khác.

## 13. `html`, `head` và `body` có thể được chèn

Một nguồn tài liệu rút gọn:

~~~html
<!doctype html>
<title>Học HTML</title>
<main>
  <h1>Chào người học</h1>
</main>
~~~

HTML parser có thể xây DOM phần tử:

~~~text
#document
├── <!doctype html>
└── html              ← thẻ mở không viết
    ├── head          ← thẻ mở không viết
    │   └── title
    │       └── "Học HTML"
    └── body          ← thẻ mở không viết
        └── main
            └── h1
                └── "Chào người học"
~~~

`<!doctype html>` là **khai báo loại tài liệu**, không phải một phần tử con của `html`. Trình duyệt có thể chèn `html`/`head`/`body` theo quy tắc khi nguồn thiếu thẻ mở hoặc đóng tường minh.

### Đây không phải lý do để bỏ qua cấu trúc tài liệu

Một trang học tập hoặc ứng dụng nên viết:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học HTML</title>
  </head>
  <body>
    <main>
      <h1>Chào người học</h1>
    </main>
  </body>
</html>
~~~

Lợi ích:

1. `lang="vi"` hỗ trợ cách đọc tiếng Việt với công nghệ hỗ trợ và các xử lý ngôn ngữ.
2. `meta charset="utf-8"` giúp chỉ rõ mã hóa ký tự.
3. `title` cung cấp tiêu đề tài liệu.
4. `main`/`h1` có ngữ nghĩa rõ và có thể sử dụng khi CSS/JS không tải.
5. Người đọc nguồn không phải suy ra vị trí bắt đầu/kết thúc head hoặc body.

### Doctype không giống một thẻ tự được chèn

Nếu **thiếu `<!doctype html>`**, trình duyệt **không mặc định tự thêm một doctype tương đương** chỉ để tạo DOM. Việc thiếu hoặc dùng doctype không phù hợp có thể làm tài liệu rơi vào **quirks mode** hoặc chế độ tương thích khác, ảnh hưởng layout/CSS. Doctype nằm trong nguồn là một thành phần đáng giữ.

## 14. Thẻ lồng tương tác không hợp lệ: ví dụ `button` trong `button`

Xét nguồn:

~~~html
<button id="outer" type="button">
  Chọn khóa học
  <button id="inner" type="button">Xem chi tiết</button>
</button>
~~~

HTML không cho phép một **`button` chứa một `button` khác**. Trong ngữ cảnh parser thông thường, khi gặp thẻ mở `button` thứ hai và phần tử `button` trước còn trong phạm vi tương ứng, parser có thể **kết thúc button ngoài trước khi tạo button trong**.

Điều đó nghĩa là ý định sau:

~~~text
button#outer
└── button#inner
~~~

**không phải DOM mà bạn nên dự đoán**. Hai nút có thể trở thành các phần tử ngang hàng, kèm các text node và token đóng cuối có thể bị bỏ qua.

### Hậu quả

- Selector CSS `#outer > #inner` có thể không khớp.
- Sự kiện click không truyền theo quan hệ cha–con mà bạn tưởng.
- Bàn phím hoặc trình đọc màn hình có thể biểu diễn hai nút khác với bố cục tác giả muốn.
- Một thiết kế “nút trong nút” khiến tác vụ chính và tác vụ phụ cạnh tranh.

Sửa bằng cách tách các control thành phần tử ngang hàng:

~~~html
<div class="course-actions">
  <button id="choose-course" type="button">
    Chọn khóa học
  </button>
  <a href="/khoa-hoc/chi-tiet">
    Xem chi tiết khóa học
  </a>
</div>
~~~

Điều khiển điều hướng nên dùng `<a href>`, còn hành động tại chỗ dùng `<button>`. Dùng CSS để nhóm trực quan; không cần lồng hai nút tương tác để đạt một khung viền.

### `a` lồng `a` cũng có vấn đề

~~~html
<a href="/khoa-hoc">
  Khóa học
  <a href="/chi-tiet">Chi tiết</a>
</a>
~~~

Cấu trúc liên kết lồng như trên **không hợp lệ**. HTML parser có quy tắc phục hồi đối với các phần tử định dạng đang hoạt động, có thể tự kết thúc hoặc tái cấu trúc các nút anchor thay vì giữ liên kết bên trong liên kết. Không dựa vào việc “click vào đâu cũng điều hướng được” để kết luận DOM đúng.

Mẫu nên viết:

~~~html
<article>
  <h2><a href="/khoa-hoc">Khóa học</a></h2>
  <p><a href="/chi-tiet">Xem chi tiết</a></p>
</article>
~~~

## 15. Phần tử định dạng lồng sai và thuật toán phục hồi

Một trường hợp khó nhìn hơn:

~~~html
<p><b><i>Chữ A</b> Chữ B</i></p>
~~~

Ở nguồn, `b` và `i` đóng theo thứ tự **khác với thứ tự mở**. Nếu xem HTML như một bộ dấu ngoặc lồng nhau thông thường, cấu trúc này không hợp lệ.

HTML parser có các quy tắc **active formatting elements** và một thuật toán thường gọi là **adoption agency algorithm** để xử lý một số trường hợp lồng sai của `a`, `b`, `i` và các phần tử định dạng liên quan.

Kết quả có thể được sửa thành những nhánh DOM mới để văn bản vẫn xuất hiện hợp lý; ví dụ có thể tách thành một đoạn vừa đậm vừa nghiêng và đoạn sau chỉ nghiêng. **Không nên dự đoán cây chỉ từ số dấu thẻ hoặc các khoảng trắng trong mã nguồn**, và không nên dựa vào thuật toán phục hồi để làm style văn bản.

Viết cặp thẻ đúng thứ tự:

~~~html
<p>
  <b><i>Chữ A</i></b>
  <i>Chữ B</i>
</p>
~~~

Hoặc khi muốn ngữ nghĩa nhấn mạnh:

~~~html
<p>
  <strong><em>Chữ A</em></strong>
  <em>Chữ B</em>
</p>
~~~

`strong` và `em` có ý nghĩa ngữ nghĩa tương ứng, không chỉ “làm chữ đậm/nghiêng”. Chọn phần tử theo mục đích nội dung, không theo mức độ tiện để parser chữa lỗi.

## 16. Thẻ kết thúc không hợp lệ: parser không luôn “bỏ qua vô hại”

Xét:

~~~html
<p>Đoạn thứ nhất.</p>
</p>
<p>Đoạn thứ hai.</p>
~~~

Người mới học có thể nghĩ `</p>` thứ hai đơn giản bị bỏ qua, nhưng HTML parser có trường hợp **khi gặp end tag `p` mà không có `p` trong phạm vi phù hợp, nó có thể tạo một `p` rỗng rồi đóng nó**.

Hệ quả: DOM có thể xuất hiện **một đoạn `p` rỗng không có trong ý định của tác giả**. Đó là nguyên nhân một số trang có khoảng cách dọc khó giải thích khi CSS có margin mặc định cho đoạn văn.

### End tag sai loại có thể bị bỏ qua

~~~html
<div>
  <p>Nội dung.</p>
</section>
~~~

Nếu không có phần tử `section` đang mở trong phạm vi parser xem xét, token `</section>` có thể bị bỏ qua như một lỗi phân tích. Nhưng phần tử `div` đang mở vẫn có thể được kết thúc khi gặp cuối tài liệu hoặc thẻ kết thúc hợp lệ tiếp theo.

**Không phải mọi thẻ đóng sai đều gây cùng một kết quả.** HTML Standard mô tả hành vi riêng theo loại token và insertion mode. Hướng xử lý tốt nhất là **viết cấu trúc đúng**, không học thuộc một quy tắc “thẻ thừa luôn bị bỏ qua”.

### Tự động phục hồi không đồng nghĩa chuẩn hợp lệ

Trình duyệt có thể cố gắng hiển thị nội dung ngay cả khi nguồn có lỗi. Điều đó giúp web ít bị vỡ, nhưng tác giả vẫn nên:

- Chạy HTML validator khi phát triển.
- Tạo thẻ mở/đóng theo quy tắc.
- Kiểm tra DOM trong Elements để thấy hiệu ứng của parser.
- Kiểm tra hệ quả accessibility và tương tác thực tế.

## 17. Khi thẻ được xử lý như văn bản: `script` và `textarea`

Một lỗi rất nguy hiểm là nghĩ `/>` đóng mọi phần tử:

~~~html
<!-- SAI trong tài liệu text/html -->
<script src="/js/app.js" />
<h1>Trang chính</h1>
~~~

Trong HTML, `script` **không phải void**. Dấu `/` trong thẻ mở không đóng `script`; parser tiếp tục theo **trạng thái dành cho nội dung script** cho đến khi gặp `</script>` phù hợp. Thẻ `<h1>` ngay sau có thể bị coi là **văn bản của script**, không được tạo thành một phần tử heading như mong muốn.

Viết:

~~~html
<script src="/js/app.js" defer></script>
<h1>Trang chính</h1>
~~~

`defer` trên **script classic bên ngoài** cho phép phân tích HTML tiếp tục và thực thi script sau khi tài liệu đã được parse, trong thứ tự thích hợp. `defer` không thay thế `</script>`.

### `textarea` cũng cần thẻ đóng

~~~html
<label for="note">Ghi chú</label>
<textarea id="note" name="note"></textarea>
~~~

`textarea` chứa văn bản được parser xử lý theo chế độ riêng. Viết `<textarea />` như một phần tử tự đóng có thể khiến nội dung HTML phía sau bị hiểu theo cách khác ý định, đến khi gặp thẻ đóng phù hợp.

**Bài học quan trọng:** cú pháp giống XML có thể **làm mất nguyên vùng nội dung hiển thị** trong HTML, đặc biệt với `script`, `style`, `textarea` và các phần tử có quy tắc phân tích văn bản riêng.

## 18. Thẻ thiếu hoặc bổ sung không đồng nghĩa nội dung semantic tự đúng

Parser có thể chèn `tbody`, `body` hoặc kết thúc `p`, nhưng nó **không tự biết mục đích nội dung của bạn**.

| Nguồn thiếu/sai | Parser có thể làm gì? | Parser không thể tự làm gì? |
| --- | --- | --- |
| Thiếu `html`/`body` | Tạo phần tử cần thiết để hình thành document tree. | Tự chọn `lang="vi"` hoặc title có nghĩa. |
| `p` chứa `div` | Kết thúc `p` trước `div`. | Chọn `section`/`aside` thích hợp theo ngữ nghĩa. |
| `table` chứa hàng `tr` trực tiếp | Chèn `tbody` phù hợp. | Đánh dấu ô tiêu đề bằng `th` và quan hệ `scope` chính xác. |
| Thiếu end tag `li` hợp lệ | Tạo danh sách các mục ngang hàng. | Tự suy cấu trúc nhóm phân cấp từ cách thụt dòng. |
| Hai nút lồng nhau | Phục hồi cấu trúc DOM theo quy tắc. | Tự quyết định “nút chính” và “nút phụ” hay hành động nào nên chạy. |
| Hình ảnh chỉ có `src` | Tạo nút `img`. | Tự viết `alt` đúng ý nghĩa và mục tiêu nội dung. |

Vì thế, một trang **được parser phục hồi thành DOM hợp lệ về mặt cây** vẫn có thể **sai về ngữ nghĩa, thiếu nhãn, mất thông tin hoặc khó dùng bằng bàn phím**. Sửa lỗi HTML cần kết hợp cấu trúc, ngữ nghĩa và kiểm thử tương tác.

## 19. So sánh mã nguồn, cây DOM và dữ liệu đã bị script sửa

Để tìm lý do “trình duyệt đã tự đóng/chèn phần tử”, cần biết **mình đang quan sát tầng nào**.

### View Page Source: văn bản HTML nguồn

Mở trang bằng tính năng **View Page Source** (thường có phím tắt hoặc menu của trình duyệt). Bạn có thể thấy:

~~~html
<table id="grades">
  <tr><td>Lan</td><td>9</td></tr>
</table>
~~~

Phần nguồn có thể **không chứa `tbody`**, vì tác giả không viết. Đây là chuỗi markup, chưa phải cây phần tử cuối cùng.

### Elements: cây DOM hiện tại

Mở Developer Tools → **Elements**. Cùng bảng ấy thường xuất hiện dưới dạng:

~~~html
<table id="grades">
  <tbody>
    <tr><td>Lan</td><td>9</td></tr>
  </tbody>
</table>
~~~

DevTools thường hiển thị một dạng **biểu diễn đã serialize/định dạng của DOM**, không phải tệp HTML gốc. Nó có thể hiển thị các nút parser đã thêm và những thay đổi do JavaScript thực hiện.

### Network → Response: phản hồi nhận từ máy chủ

Nếu muốn kiểm tra **server thực sự trả gì**, hãy xem Network → document request → **Response**. Trong các ứng dụng có cache, service worker, server-side rendering hoặc HTML được tạo theo yêu cầu, hãy chắc rằng bạn đang xem **đúng request** và đúng thời điểm.

**Phân biệt:** View Source và Network Response không đồng nghĩa “trạng thái hiện tại của trang”, vì script có thể thay DOM sau khi response được parse.

### Dùng `outerHTML` để xem DOM đang có

~~~javascript
const grades = document.querySelector("#grades");

if (grades) {
  console.log(grades.outerHTML);
  console.log("Số tbody:", grades.tBodies.length);
}
~~~

`outerHTML` là **HTML serialization của cây DOM hiện tại**, không phải bản sao nguyên byte của nguồn ban đầu. Nó có thể:

- Gồm những phần tử parser đã chèn.
- Gồm thay đổi do JavaScript sau khi tải.
- Khác cách thụt dòng, dấu nháy, thứ tự hiển thị hoặc chi tiết chuẩn hóa cú pháp.
- Không giữ nguyên mọi lựa chọn lược bỏ thẻ đóng của tác giả.

Vì vậy, khi thấy `<tbody>` trong `outerHTML`, không nên kết luận tác giả chắc chắn đã viết `<tbody>` trong file gốc.

## 20. `children` khác `childNodes`: khoảng trắng cũng tạo nút

Trong HTML:

~~~html
<ul id="topics">
  <li>HTML</li>
  <li>DOM</li>
</ul>
~~~

Các xuống dòng và khoảng trắng có thể tạo các **text node** giữa những `li`:

~~~javascript
const list = document.querySelector("#topics");

if (list) {
  console.log("Số element children:", list.children.length);
  console.log("Số childNodes:", list.childNodes.length);

  for (const node of list.childNodes) {
    console.log(node.nodeType, node.nodeName, node.textContent);
  }
}
~~~

- `element.children` chỉ gồm **phần tử con**.
- `node.childNodes` gồm **mọi loại nút con**: Text, Comment, Element…
- `firstChild` có thể là text node chứa ký tự xuống dòng; `firstElementChild` mới là phần tử con đầu tiên.

Điều này khiến người mới học tưởng trình duyệt đã “chèn một phần tử lạ” khi thực ra đang nhìn thấy **text node khoảng trắng**. Khi giải thích DOM, hãy nêu rõ sơ đồ chỉ mô tả **element tree** hay đầy đủ **node tree**.

### Ví dụ rõ ràng

~~~javascript
const topics = document.querySelector("#topics");

console.log(topics?.firstChild?.nodeName);        // Có thể là "#text"
console.log(topics?.firstElementChild?.tagName); // "LI" nếu có
~~~

Không nên dùng `firstChild` để tìm mục `li` đầu tiên nếu mục tiêu là phần tử và HTML có khoảng trắng/thụt lề. Dùng `firstElementChild` hoặc `querySelector("li")` theo mục đích.

## 21. `DOMParser`, `innerHTML` và `createElement` không giống nhau

Đây là điểm nâng cao nhưng rất quan trọng khi JavaScript thao tác DOM.

### `DOMParser.parseFromString()`: phân tích chuỗi thành tài liệu HTML

~~~javascript
const source = '<!doctype html><title>Ví dụ</title>' +
  '<p>Đoạn A<div id="box">Khối B</div>';

const parsed = new DOMParser().parseFromString(source, "text/html");

console.log(parsed.documentElement.tagName); // "HTML"
console.log(parsed.head.querySelector("title")?.textContent); // "Ví dụ"
console.log(parsed.body.querySelector("#box")?.parentElement?.tagName);
~~~

Khi phân tích bằng `text/html`, parser áp dụng các quy tắc chèn `html`/`head`/`body` và kết thúc `p` trước `div` trong ngữ cảnh thích hợp. `#box` ở ví dụ **không phải con của đoạn `p` trước đó**.

Một document do DOMParser tạo thường là **tài liệu tách biệt** với trang hiện tại; việc phân tích chuỗi không đồng nghĩa nội dung được tự động chèn vào DOM của trang đang hiển thị.

### `innerHTML`: phân tích fragment theo ngữ cảnh phần tử

~~~html
<div id="container"></div>
~~~

~~~javascript
const container = document.querySelector("#container");

if (container) {
  container.innerHTML =
    "<p>Đoạn trước<div>Khối sau</div>";

  console.log([...container.children].map((el) => el.tagName));
}
~~~

Kết quả thông thường là hai phần tử con `P` rồi `DIV`: parser fragment dùng quy tắc HTML trong **ngữ cảnh `div`**, không giữ `div` như con của `p`.

Với một `table` hoặc `select`, **context của fragment parser** có thể ảnh hưởng kết quả khác so với phân tích một trang hoàn chỉnh, vì parser biết vùng chứa đang là bảng hoặc danh sách lựa chọn. Đừng tự suy rằng `innerHTML` chỉ đơn giản cắt chuỗi theo dấu `<`/`>`.

### `createElement` và `append`: thay đổi cây trực tiếp, không qua HTML parser

~~~javascript
const p = document.createElement("p");
const div = document.createElement("div");

div.textContent = "Khối bên trong";
p.append(div);

console.log(p.outerHTML);
~~~

DOM API có thể tạo một cây mà `div` là con của `p`, dù cấu trúc ấy **không phù hợp với content model** của HTML. Đây là thao tác **trực tiếp trên cây nút**, không có bước parser tự đóng `p` khi thấy token `<div>`.

Nếu lấy `p.outerHTML` và **phân tích lại thành HTML**, parser có thể tạo một cây **khác** do quy tắc kết thúc `p`. Điều này nhắc rằng **HTML serialization rồi parse lại không bảo đảm giữ mọi cây DOM tùy ý**, đặc biệt khi cây ban đầu được JavaScript dựng thành cấu trúc không hợp lệ.

### An toàn dữ liệu: đừng đưa chuỗi không tin cậy vào `innerHTML`

~~~javascript
const output = document.querySelector("#output");
const userText = "<img src=x onerror=alert(1)>";

if (output) {
  output.textContent = userText; // Hiển thị chữ, không tạo thẻ img
}
~~~

`innerHTML` diễn giải chuỗi như HTML, có thể tạo phần tử/thuộc tính nguy hiểm nếu lấy nội dung không đáng tin cậy. `textContent` phù hợp để hiển thị **văn bản do người dùng nhập**. Parser có khả năng sửa cây không có nghĩa nó **tự khử nguy cơ XSS**.

## 22. DOM đang xây dở: thời điểm tải tài nguyên và chạy script

Trình duyệt thường phân tích HTML **tăng dần** khi byte tài liệu được tải về. Trong lúc mạng còn gửi dữ liệu hoặc một script đồng bộ đang chạy, **DOM có thể chưa chứa tất cả phần tử mà nguồn cuối cùng sẽ có**.

### Script đồng bộ có thể chạy trước khi phần tử phía sau tồn tại

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Thứ tự phân tích</title>
  </head>
  <body>
    <script>
      console.log(document.querySelector("#after"));
      // Thường là null: parser chưa đọc tới div phía sau.
    </script>

    <div id="after">Nội dung tải sau script.</div>
  </body>
</html>
~~~

Đây không phải parser “làm mất `div`”. Nó chưa đến **vị trí token** tạo `div`. Khi parser tiếp tục, nút xuất hiện.

### Dùng script `defer` khi script cần DOM đã được parse

~~~html
<head>
  <meta charset="utf-8">
  <title>Thứ tự tải</title>
  <script src="/js/app.js" defer></script>
</head>
~~~

Đối với **classic script bên ngoài**, `defer` cho phép trình duyệt tiếp tục phân tích HTML, rồi thực thi script sau khi parse xong theo quy tắc. Với module script, hành vi trì hoãn mặc định tương tự ở mức tổng quan; `async` có cơ chế khác.

Một cách khác:

~~~javascript
document.addEventListener("DOMContentLoaded", () => {
  const after = document.querySelector("#after");
  console.log(after?.textContent);
});
~~~

`DOMContentLoaded` được phát khi HTML đã được phân tích và các script phải chạy trước sự kiện đó đã hoàn tất; nó **không có nghĩa mọi hình ảnh, video hoặc tài nguyên khác đều đã tải xong**.

### JavaScript có thể làm DOM khác nguồn, nhưng không phải lỗi parser

~~~javascript
const note = document.createElement("aside");
note.textContent = "Lưu ý được thêm bằng JavaScript.";
document.querySelector("main")?.append(note);
~~~

Sau khi chạy, **Elements** có thêm `aside` không có trong nguồn. Khi điều tra sự khác nhau, phải hỏi:

1. Phần tử được **HTML parser chèn** theo quy tắc?
2. Phần tử được **script tạo/sửa** sau khi parser chạy?
3. Phần tử mới chỉ **hiển thị khác vì CSS** nhưng DOM không đổi?
4. Có **Shadow DOM** hoặc nội dung `template` làm một cây riêng không?

Không đổ mọi thay đổi trong Elements cho việc “trình duyệt tự sửa HTML”.

## 23. `template` và Shadow DOM: còn một lớp ngữ cảnh

Với:

~~~html
<template id="card-template">
  <article class="card">
    <h2>Khóa học HTML</h2>
  </article>
</template>
~~~

Nội dung mẫu được lưu trong một **DocumentFragment `template.content`**, không phải những phần tử con bình thường hiển thị ngay trong body:

~~~javascript
const template = document.querySelector("#card-template");

console.log(template?.content.querySelector(".card"));
~~~

Vì vậy, việc `document.querySelector(".card")` không tìm thấy card trong template **không chứng minh parser bỏ qua thẻ article**. Nó nằm trong **cây nội dung template riêng**, chưa được clone vào DOM hiển thị.

Một custom element cũng có thể gắn **Shadow DOM**. Công cụ Elements có thể cho thấy phần `#shadow-root` chứa các phần tử không có sẵn trong HTML source. Đó là thay đổi do **Web Components/JavaScript hoặc cơ chế shadow tree**, không phải tự động chèn thẻ đóng `li` hay `tbody`.

**Phân loại đúng nguồn gốc cây DOM** giúp debug hiệu quả: parser HTML, parser fragment, DOM API, template content và shadow tree là các cơ chế có liên quan nhưng không đồng nhất.

## 24. Tác động tới CSS, JavaScript và khả năng tiếp cận

### CSS

Nếu dùng selector trực tiếp dựa trên nguồn:

~~~css
table > tr { /* ... */ }
p > div { /* ... */ }
~~~

cả hai đều dễ sai:

- `tr` trong nguồn có thể trở thành con của `tbody`.
- `div` không phải con hợp lệ của `p` trong HTML đã parse; parser sẽ kết thúc `p`.

**Selector dựa trên cây DOM thực**, không dựa cách dòng nguồn được thụt lề.

### JavaScript

~~~javascript
const table = document.querySelector("table");

if (table) {
  console.log(table.querySelectorAll("tr").length);
  console.log(table.querySelectorAll(":scope > tr").length);
  console.log(table.tBodies.length);
}
~~~

Nếu mã JavaScript chèn hàng vào bảng, đừng giả định hàng phải luôn là con trực tiếp `table`. Bạn có thể dùng `table.tBodies[0]` khi có nhóm body, hoặc tạo `tbody` rõ ràng trước khi thêm hàng.

### Form và điều khiển

~~~html
<form id="signup">
  <p>
    <label for="email">Email</label>
    <input id="email" name="email" type="email">
  </p>
  <button type="submit">Đăng ký</button>
</form>
~~~

Mẫu đúng giúp nhãn và input có quan hệ rõ. Nếu bạn cố lồng `form` trong `form` hoặc lồng `button` trong `button`, parser có quy tắc lỗi và có thể bỏ qua/chuyển token; một input nhìn thấy trong khu vực hiển thị **chưa chắc thuộc form owner mà tác giả dự định**.

Hãy kiểm tra:

~~~javascript
const input = document.querySelector("#email");

console.log("Form owner:", input?.form?.id);
~~~

Thuộc tính `input.form` phản ánh form owner thực mà browser xác định, đáng tin hơn việc đoán bằng thụt lề của nguồn.

### Khả năng tiếp cận

- Một `h2` được parser đưa ra ngoài `p` không tự gây lỗi, nhưng **thứ tự heading và vùng nội dung** vẫn phải có nghĩa.
- Một danh sách `li` không được nhóm đúng sẽ làm người dùng trình đọc màn hình khó nhận ra cấu trúc phân cấp.
- Một bảng bị parser sửa cây không tự nhận `caption` hay các quan hệ tiêu đề dữ liệu.
- Một nút bị tách khỏi nút cha dự kiến có thể làm thứ tự Tab và cách kích hoạt khác ý định.
- Nếu nội dung quan trọng chỉ được JavaScript thêm vào, người dùng khi script lỗi có thể **không thấy dữ liệu ấy**, bất kể parser phục hồi tốt ra sao.

**Độ dễ tiếp cận dựa trên DOM và cấu trúc ngữ nghĩa thực, không chỉ dựa trên việc trang trông có vẻ đúng.**

## 25. Mẫu tài liệu HTML rõ ràng và ổn định khi tải chậm/lỗi

Ví dụ một trang giới thiệu bài học, danh sách, bảng và form:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học cấu trúc DOM</title>
    <script src="/js/optional-enhancement.js" defer></script>
  </head>
  <body>
    <header>
      <h1>Học cấu trúc DOM</h1>
    </header>

    <main>
      <section aria-labelledby="intro-heading">
        <h2 id="intro-heading">Các bước thực hành</h2>
        <p>Đọc mã HTML rồi kiểm tra cây DOM thực tế.</p>

        <ol>
          <li>Đọc HTML nguồn.</li>
          <li>Quan sát Elements trong DevTools.</li>
          <li>So sánh quan hệ cha–con.</li>
        </ol>
      </section>

      <section aria-labelledby="score-heading">
        <h2 id="score-heading">Ví dụ dữ liệu</h2>
        <table>
          <caption>Điểm bài thực hành</caption>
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
      </section>

      <section aria-labelledby="form-heading">
        <h2 id="form-heading">Tìm tài liệu</h2>
        <form action="/tim-tai-lieu" method="get">
          <label for="keyword">Từ khóa</label>
          <input id="keyword" name="q" type="search" required>
          <button type="submit">Tìm kiếm</button>
        </form>
      </section>
    </main>

    <footer>
      <p>Tài liệu thực hành HTML.</p>
    </footer>
  </body>
</html>
~~~

Trong mẫu:

1. Các phần tử **không phải void** đều có thẻ đóng rõ ràng, giúp code review dễ hơn.
2. `html`/`head`/`body` được viết tường minh, không phụ thuộc sự suy ra của người đọc.
3. `ol`/`li` phản ánh đúng thứ tự thao tác.
4. `table` có `caption`/`thead`/`tbody`/`th`, tránh bất ngờ cho selector và công nghệ hỗ trợ.
5. Form GET có `action`, `method`, `name`, `label` và nút `submit` thật.
6. Script chỉ **nâng cao tùy chọn**; nếu không tải, nội dung và form vẫn hiện. Đường dẫn `/tim-tai-lieu` cần máy chủ thực sự triển khai để trả kết quả.
7. CSS không cần thiết để xác định cấu trúc phần tử.

### Khi tài nguyên tải lỗi

| Tình huống | Điều còn đúng | Điều cần xử lý thêm |
| --- | --- | --- |
| CSS không tải | DOM có headings, list, table, form với ngữ nghĩa rõ. | Tránh đặt thông tin chỉ trong CSS pseudo-element. |
| Script tùy chọn không tải | HTML đã có nội dung và form native. | Máy chủ phải nhận GET và trả trang kết quả. |
| Ảnh không tải | Nút `img` (nếu có) vẫn là phần tử trong DOM. | Viết `alt` có ý nghĩa theo ngữ cảnh. |
| Dữ liệu từ server trả lỗi | Parser vẫn dựng tài liệu được gửi. | Máy chủ phải trả thông báo lỗi/sự cố đúng, không chỉ trang trống. |
| Tài liệu HTML tải chậm | Parser có thể dựng DOM từng phần theo dữ liệu đến. | Không giả định mọi nút ở cuối trang đã tồn tại khi script đồng bộ chạy sớm. |

Nhờ cấu trúc HTML rõ ràng, người dùng còn có thể đọc và thao tác phần thiết yếu ngay cả khi những hiệu ứng nâng cao không xuất hiện.

## 26. Quy trình debug chênh lệch giữa nguồn và DOM

Khi một phần tử “chạy sai vị trí”, hãy kiểm tra theo trình tự:

1. **Xác định trang/tuyến** đang tải và request HTML thực trong Network.
2. **Đọc Response** hoặc View Source, tìm vị trí thẻ mở/đóng thực sự.
3. **Mở Elements**, xem nút đang nằm dưới phần tử cha nào.
4. Dùng `parentElement`, `children`, `closest()`, `querySelectorAll()` để xác nhận.
5. Tìm mẫu thường gặp: thiếu `</div>`, `<div/>`, `<p><div>`, `<li>` thiếu end tag, `<tr>` thiếu `tbody`, `<button>` lồng nhau.
6. Kiểm tra **script có thay DOM** không. Nếu cần, tắt JavaScript hoặc dùng trang thử tối thiểu.
7. Kiểm tra có **template content**, Shadow DOM hoặc `innerHTML` fragment parsing làm thay đổi ngữ cảnh không.
8. Sửa **HTML nguồn** rõ ràng, không cố “bù” bằng CSS nếu nguyên nhân là cấu trúc.
9. Chạy validator HTML và thử lại với DevTools, bàn phím/trình đọc màn hình khi có tương tác.

### Một đoạn mã kiểm tra cây thực

~~~javascript
function describeElement(element) {
  if (!element) return null;

  return {
    tag: element.tagName,
    id: element.id || null,
    parent: element.parentElement?.tagName || null,
    parentId: element.parentElement?.id || null,
    children: [...element.children].map((child) => child.tagName)
  };
}

console.log(describeElement(document.querySelector("#message")));
console.log(describeElement(document.querySelector("#scores")));
~~~

Hàm này chỉ đọc **DOM hiện tại** và không sửa trang. Kết quả phản ánh cây sau khi parser chạy **và có thể sau khi script khác đã thay đổi nó**.

### Một thử nghiệm có thể thực hiện ngay trong Console

~~~javascript
const html = "<table><tr><td>A</td></tr></table>";
const doc = new DOMParser().parseFromString(html, "text/html");
const table = doc.querySelector("table");

console.log(table?.tBodies.length);      // Thường là 1
console.log(table?.firstElementChild?.tagName); // "TBODY"
console.log(table?.outerHTML);
~~~

Đây là cách tự kiểm tra một giả thuyết về **parser theo chuẩn HTML**, không cần phụ thuộc dữ liệu mạng. So sánh tiếp với trang thật để biết ứng dụng có script can thiệp hay không.

## 27. Những sai lầm thường gặp

| Sai lầm | Giả định không đúng | Cách làm phù hợp |
| --- | --- | --- |
| Nghĩ `<div />` tạo div rỗng trong HTML. | Dấu slash đóng được phần tử non-void. | Dùng `<div></div>`. |
| Viết `<script src="x.js" />`. | Script tự đóng giống SVG. | Dùng `<script src="x.js"></script>`. |
| Đặt slash sát giá trị `src` không có dấu nháy. | Slash luôn bị bỏ qua. | Dùng thuộc tính có dấu nháy và cú pháp rõ. |
| Viết `</img>` hoặc `</input>`. | Void element có thẻ đóng. | Không viết end tag cho void. |
| Nghĩ `<li>` thứ hai lồng trong `<li>` đầu nếu thiếu end tag. | Các `li` tạo cấp phân cấp từ thụt dòng. | Dùng `ul`/`ol` lồng đúng hoặc đóng `li` rõ. |
| Dùng `<p>` bao cả `div`/`section`. | Khối sẽ là con của đoạn. | Đóng `p` trước, dùng container bên ngoài. |
| Giả định `table > tr` luôn khớp. | Browser giữ nguyên quan hệ cha–con nguồn. | Viết `tbody` tường minh hoặc dùng selector DOM đúng. |
| Đặt `div` trực tiếp trong `table`. | Nó sẽ nằm tại chỗ đã thụt dòng. | Dùng `caption`, `td` hoặc đặt bên ngoài table. |
| Nghĩ parser tự thêm `<!doctype html>`. | Mọi phần thiếu đều được chèn. | Viết doctype chuẩn; tránh quirks mode. |
| Chỉ xem View Source để debug event. | DOM hiện tại giống nguồn. | Kiểm tra Elements và script thay đổi DOM. |
| Chỉ xem Elements rồi kết luận server gửi `tbody`. | DOM đã serialize là response gốc. | So sánh Network Response/nguồn và DOM. |
| Dùng `firstChild` để tìm phần tử đầu. | Không có text node khoảng trắng. | Dùng `firstElementChild` hoặc selector. |
| Đưa HTML không tin cậy vào `innerHTML`. | Parser sẽ tự sửa cả vấn đề an toàn. | Dùng `textContent` cho văn bản; kiểm soát HTML nhập vào. |
| Nghĩ DOM API luôn sửa cây sai như parser. | `append()` sẽ tự đóng `p`. | Phân biệt thao tác cây trực tiếp với HTML parsing. |
| Chạy script trước khi phần tử dưới trang được parse. | Nút không tồn tại nên bị parser bỏ qua. | Dùng `defer`/DOMContentLoaded hoặc đặt script đúng vị trí. |
| Lồng button/link tương tác rồi phụ thuộc vào CSS để nhìn ổn. | Browser giữ đúng cây lồng đó. | Tách điều khiển ngang hàng theo ngữ nghĩa. |
| Chỉ dùng trang hiển thị đẹp để kết luận HTML hợp lệ. | Parser phục hồi = mã đúng. | Validator + DOM + thử bàn phím/trợ năng. |

## 28. Bài tập thực hành

Làm bài tập bằng cách **vẽ cây phần tử**, giải thích lý do rồi mới xem đáp án. Nếu chạy các ví dụ trong Developer Tools, hãy dùng **tài liệu HTML test độc lập** hoặc `DOMParser`. Đừng đoán dựa trên cách thụt dòng của mã nguồn.

### Bài 1 — Phân loại bốn hiện tượng “tự đóng”

Cho các đoạn:

~~~html
<!-- A -->
<br>

<!-- B -->
<ul><li>Một<li>Hai</ul>

<!-- C -->
<div id="a" />
<p id="b">Sau div</p>

<!-- D -->
<svg viewBox="0 0 10 10">
  <circle cx="5" cy="5" r="3" />
</svg>
~~~

Hãy phân loại:

1. Phần tử nào **void**?
2. Phần tử nào có thẻ đóng **được phép lược bỏ** trong ngữ cảnh đang xét?
3. Dấu `/>` nào **không đóng** phần tử trong `text/html`?
4. Dấu `/>` nào có nghĩa tự đóng theo ngữ cảnh foreign content?
5. Ở ví dụ C, `#b` sẽ có phần tử cha trực tiếp nào khi parser dựng DOM?

### Bài 2 — Đoạn văn tự kết thúc và thẻ `</p>` thừa

Cho:

~~~html
<body>
  <p id="first">A
  <div id="middle">B</div>
  C
  </p>
</body>
~~~

Hãy dự đoán **các phần tử** trong body, quan hệ cha–con và liệu có thể xuất hiện một `p` rỗng cuối hay không. Giải thích vì sao không thể dùng `p` làm container của `div`. Sau đó viết lại HTML biểu diễn ba phần rõ ràng: đoạn A, khối B và đoạn C.

### Bài 3 — Lược bỏ `</li>` có tạo danh sách lồng không?

Mã:

~~~html
<ol id="steps">
  <li>Đọc nguồn
  <li>Kiểm tra DOM
  <li>Sửa lỗi
</ol>
~~~

Hãy:

1. Vẽ cây phần tử của `ol#steps`.
2. Cho biết `querySelectorAll("#steps > li").length` thường bằng bao nhiêu.
3. Viết lại nếu muốn **“Kiểm tra DOM” và “Sửa lỗi”** là hai mục con của **“Đọc nguồn”**.
4. Giải thích khác biệt giữa **thẻ đóng được lược bỏ hợp lệ** và **phần tử void**.

### Bài 4 — `tbody` xuất hiện từ đâu?

Cho:

~~~html
<table id="scores">
  <tr><td>Lan</td><td>9</td></tr>
</table>
~~~

Hãy dự đoán:

1. `document.querySelector("#scores").tBodies.length`.
2. `document.querySelectorAll("#scores > tr").length`.
3. `document.querySelectorAll("#scores tbody > tr").length`.
4. Vì sao `tbody` có thể xuất hiện trong Elements nhưng không có trong View Source?
5. Viết lại một bảng có `caption`, `thead`, `tbody` và tiêu đề cột `th scope="col"`.

### Bài 5 — Foster parenting trong bảng

Nguồn:

~~~html
<div id="wrapper">
  <table id="grades">
    <div id="note">Điểm đã được làm tròn.</div>
    <tr><td>8</td></tr>
  </table>
</div>
~~~

Trong tài liệu phân tích bằng HTML parser:

1. `#note` có nằm trong `table#grades` như tác giả nghĩ không?
2. Một cây phần tử thường gặp là gì?
3. Nếu `#note` là **tên bảng**, nên dùng phần tử nào?
4. Nếu nó là **ghi chú độc lập** trước bảng, nên viết ở đâu?
5. Tại sao chỉ thêm CSS `position: relative` không sửa được vấn đề?

### Bài 6 — Những phần tử nào có thể được chèn?

Với tài liệu:

~~~html
<!doctype html>
<title>Học DOM</title>
<h1>Chào mừng</h1>
~~~

Hãy mô tả cây phần tử và vị trí `title`/`h1`. Giải thích:

- Parser có thể chèn `html`, `head` và `body` như thế nào?
- Có tự tạo `<!doctype html>` nếu nguồn không có không?
- Nếu không viết `lang="vi"`, parser có tự đoán tiếng Việt để tạo thuộc tính ấy không?
- Viết lại thành tài liệu HTML đầy đủ cho người học tiếng Việt.

### Bài 7 — Lỗi dùng `/>` trên phần tử non-void

Cho:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <title>Trang thử</title>
    <script src="/js/app.js" />
  </head>
  <body>
    <h1>Tiêu đề</h1>
  </body>
</html>
~~~

Hãy xác định lỗi trong `script` và giải thích điều gì có thể xảy ra với token phía sau trong ngữ cảnh `text/html`. Viết dòng script đúng. Sau đó so sánh với `<img ... />` và `<svg><path ... /></svg>`.

### Bài 8 — Vì sao selector CSS không khớp?

Bạn có CSS:

~~~css
#scores > tr {
  background: #eee;
}

#message > div {
  padding: 1rem;
}
~~~

Nguồn HTML:

~~~html
<table id="scores">
  <tr><td>A</td></tr>
</table>

<p id="message">
  Lời dẫn
  <div class="tip">Mẹo</div>
</p>
~~~

Giải thích riêng cho từng selector tại sao không đạt ý định. Sửa **HTML nguồn** và CSS để cấu trúc rõ, không chỉ dùng selector rất rộng nhằm che lỗi.

### Bài 9 — `innerHTML` và DOM API có kết quả giống nhau không?

So sánh:

~~~javascript
// Cách A: dùng HTML parser để dựng fragment
const host = document.createElement("div");
host.innerHTML = "<p>Đầu<div>Khối</div>";

// Cách B: tạo nút trực tiếp
const p = document.createElement("p");
const div = document.createElement("div");
div.textContent = "Khối";
p.append(div);
~~~

Hãy cho biết:

1. Cách A thường tạo bao nhiêu phần tử con trực tiếp của `host`, loại gì?
2. Cách B có thể khiến `div` thực sự là con của `p` trong **cây tạo bằng DOM API** không?
3. Vì sao khi serialize cây của cách B rồi parse lại có thể được một cây khác?
4. Nếu văn bản đến từ người dùng, nên dùng `textContent` hay `innerHTML` để đưa nguyên văn vào trang?

### Bài 10 — Thời điểm phân tích và sự khác nhau giữa nguồn và Elements

Cho:

~~~html
<script>
  console.log(document.querySelector("#result"));
</script>
<div id="result">Nội dung kết quả.</div>
~~~

Hãy:

1. Dự đoán kết quả log tại thời điểm script chạy.
2. Giải thích vì sao không phải parser bỏ quên `#result`.
3. Nêu hai cách để script sử dụng `#result` sau khi nó đã được tạo.
4. Nếu sau đó JavaScript thêm một `aside`, View Source và Elements sẽ khác nhau ở điểm nào?
5. Giải thích `DOMContentLoaded` khác với việc **mọi hình ảnh/tài nguyên** đã tải hoàn tất.

### Bài 11 — Sửa lỗi ngữ nghĩa của một trang

Mã cần sửa:

~~~html
<!doctype html>
<title>Tài liệu HTML</title>
<p>
  <h1>Học HTML</h1>
  <div>
    <ul><li>Thẻ mở<li>Thẻ đóng</ul>
  </div>
</p>
<table>
  <tr><td>Phần</td><td>Điểm</td></tr>
</table>
<form>
  <input id="q" placeholder="Từ khóa">
  <button>Tìm</button>
</form>
~~~

Hãy viết lại tài liệu có:

- `html lang="vi"`, `head` với charset, viewport và title; `body`, `main`.
- `h1`/`p` dùng đúng ngữ nghĩa, không dùng `p` làm container.
- `ul`/`li` có thẻ đóng rõ.
- Bảng có caption, thead, tbody và ô tiêu đề phù hợp.
- Form tìm kiếm có `action`, `method="get"`, `label`, `name`, `type="search"` và nút submit.
- Nội dung/form dùng được khi JavaScript hoặc CSS không tải.

### Bài 12 — Quy trình kiểm tra và giải thích DOM

Một người báo lỗi: “Tôi viết `<tr>` trực tiếp trong bảng nhưng DevTools có `tbody`; đoạn văn phía trước phần `section` bị tách ra; và nút Tìm kiếm gửi biểu mẫu bất ngờ.”

Hãy đề xuất một **quy trình ít nhất bảy bước** để phân biệt:

- Những chênh lệch do **parser HTML**.
- Những thay đổi do **JavaScript/DOM API**.
- Những điểm chỉ do **CSS**.
- Lỗi **nút trong form thiếu `type`** và cách sửa.
- Cách kiểm tra cấu trúc thực bằng `parentElement`, `children`, `outerHTML` hoặc `tBodies`.
- Kiểm tra keyboard/screen reader và phương án không JavaScript.

## 29. Đáp án tự đối chiếu

### Bài 1

- A: `br` là **void element**, không có thẻ đóng và không chứa nội dung.
- B: hai `li` nằm cùng cấp trong `ul`; `</li>` được lược bỏ trong điều kiện ví dụ.
- C: `div` không phải void; `/>` không đóng `div` trong `text/html`, nên `p#b` có thể trở thành **con của `div#a`**.
- D: `circle` là phần tử SVG (foreign content) nên `/>` có tác dụng đóng phần tử.
- `<img />` khác `<div />`: `img` đã là void, còn `div` thì không.

### Bài 2

Về **element tree**, trình duyệt có thể tạo:

~~~text
body
├── p#first → "A"
├── div#middle → "B"
└── p        → (rỗng, do </p> cuối không còn p phù hợp)
~~~

Văn bản “C” nằm ngoài `p#first`/`div#middle` dưới dạng text node (cùng với các khoảng trắng theo nguồn). Một cách viết rõ:

~~~html
<p id="first">A</p>
<div id="middle">B</div>
<p>C</p>
~~~

`p` dùng cho đoạn văn; dùng `div`/`section` nếu cần container chứa nhiều loại nội dung.

### Bài 3

DOM element tree:

~~~text
ol#steps
├── li → "Đọc nguồn"
├── li → "Kiểm tra DOM"
└── li → "Sửa lỗi"
~~~

`#steps > li` khớp **3** phần tử. Nếu muốn lồng:

~~~html
<ol id="steps">
  <li>
    Đọc nguồn
    <ol>
      <li>Kiểm tra DOM</li>
      <li>Sửa lỗi</li>
    </ol>
  </li>
</ol>
~~~

`li` **không phải void**; nó có nội dung và có thể viết end tag. Việc lược bỏ `</li>` là đặc điểm ngữ pháp trong ngữ cảnh danh sách, không phải tự đóng XML.

### Bài 4

Trong tài liệu HTML thông thường, `tBodies.length` là **1**; `#scores > tr` khớp **0**; `#scores tbody > tr` khớp **1**. Parser đã chèn `tbody` khi gặp `tr` dưới `table`. Trong View Source vẫn chỉ có chuỗi tác giả viết.

Mẫu tường minh:

~~~html
<table id="scores">
  <caption>Điểm bài học</caption>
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
~~~

### Bài 5

`div#note` không phải con hợp lệ trực tiếp của `table`. Parser có thể **foster-parent** nó thành con của wrapper, đặt trước table:

~~~text
div#wrapper
├── div#note → "Điểm đã được làm tròn."
└── table#grades
    └── tbody
        └── tr
            └── td → "8"
~~~

Nếu nội dung thực sự là tên bảng, dùng `<caption>Điểm đã được làm tròn</caption>` nếu tên đó có ý nghĩa, thường nên đặt tên rõ hơn như “Điểm kiểm tra”. Nếu chỉ là ghi chú, viết `<p>` bên ngoài `table`. CSS `position` thay vị trí hình ảnh chứ **không sửa quan hệ DOM** hoặc ngữ nghĩa dữ liệu.

### Bài 6

Parser có thể tạo:

~~~text
#document
├── doctype html
└── html
    ├── head
    │   └── title → "Học DOM"
    └── body
        └── h1 → "Chào mừng"
~~~

Nếu nguồn thiếu doctype, parser **không tự tạo doctype chuẩn**; tài liệu có thể vào quirks mode. Nếu không có `lang`, parser không tự suy nội dung tiếng Việt và thêm `lang="vi"`.

Viết đủ:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học DOM</title>
  </head>
  <body>
    <main>
      <h1>Chào mừng</h1>
    </main>
  </body>
</html>
~~~

### Bài 7

`script` **không phải void**. `/>` không kết thúc script trong `text/html`; parser có thể tiếp tục xử lý nội dung theo chế độ script cho tới `</script>`, khiến các token phía sau không thành DOM như mong đợi.

Sửa:

~~~html
<script src="/js/app.js" defer></script>
~~~

`<img src="/a.png" alt="Ví dụ" />` vẫn là void (slash không có tác dụng bổ sung). `<svg><path d="M0 0 L10 10" /></svg>` có thẻ `path` tự đóng trong SVG foreign content theo quy tắc phù hợp.

### Bài 8

- `#scores > tr` không khớp vì `tr` nằm dưới `tbody` được parser chèn. Dùng `#scores > tbody > tr` và viết `tbody` tường minh.
- `#message > div` không khớp vì `p` bị kết thúc trước `div`; `div.tip` không phải con của `p#message`. Mã còn có `</p>` ở cuối dễ gây `p` rỗng.

Sửa HTML:

~~~html
<table id="scores">
  <tbody><tr><td>A</td></tr></tbody>
</table>

<div id="message">
  <p>Lời dẫn</p>
  <div class="tip">Mẹo</div>
</div>
~~~

CSS:

~~~css
#scores > tbody > tr { background: #eee; }
#message > .tip { padding: 1rem; }
~~~

### Bài 9

1. `innerHTML` dùng HTML fragment parser; `host.children` thường có **hai phần tử `P` và `DIV` ngang hàng**.
2. `createElement` + `append` tác động trực tiếp vào DOM nên có thể đặt `div` dưới `p`, dù đó là cấu trúc HTML không hợp lệ.
3. Khi serialize rồi parse lại, parser áp dụng quy tắc `p` tự kết thúc trước `div`, nên **cấu trúc cây có thể thay đổi**.
4. Dùng `textContent` khi mục tiêu là hiển thị **văn bản nguyên văn không tin cậy**; `innerHTML` chỉ phù hợp khi bạn chủ đích xử lý HTML và có biện pháp an toàn đáng tin.

### Bài 10

1. `document.querySelector("#result")` tại vị trí script đồng bộ thường là **`null`**.
2. Parser chưa đọc tới thẻ `div` phía sau; sau khi script hoàn tất, nó tiếp tục đọc và tạo nút.
3. Có thể đặt script sau `div` hoặc dùng script ngoài với `defer`; cũng có thể dùng listener `DOMContentLoaded`.
4. Nếu script thêm `aside` sau parse, **Elements/`outerHTML` chứa `aside`**, còn phản hồi nguồn ban đầu không nhất thiết chứa nó.
5. `DOMContentLoaded` là mốc tài liệu đã được parse và các script liên quan đã hoàn tất, **không đồng nghĩa** tất cả hình ảnh, video hoặc font đã tải xong.

### Bài 11

Một lời giải tự chứa:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tài liệu HTML</title>
  </head>
  <body>
    <main>
      <h1>Học HTML</h1>
      <p>Phân biệt thẻ mở, thẻ đóng và cây DOM.</p>

      <section aria-labelledby="topic-title">
        <h2 id="topic-title">Các chủ đề</h2>
        <ul>
          <li>Thẻ mở</li>
          <li>Thẻ đóng</li>
        </ul>
      </section>

      <table>
        <caption>Điểm thực hành</caption>
        <thead>
          <tr>
            <th scope="col">Phần</th>
            <th scope="col">Điểm</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Phân tích DOM</th>
            <td>8</td>
          </tr>
        </tbody>
      </table>

      <form action="/tim-kiem" method="get">
        <label for="q">Từ khóa</label>
        <input id="q" name="q" type="search" required>
        <button type="submit">Tìm</button>
      </form>
    </main>
  </body>
</html>
~~~

HTML gốc chứa các phần tử cần thiết, không cần JS để đọc danh sách, bảng hay gửi GET tới tuyến xử lý; máy chủ phải triển khai `/tim-kiem` và trả kết quả có ý nghĩa.

### Bài 12

Một quy trình:

1. Tìm **request document HTML** trong Network; xem Response.
2. Mở **View Source** để kiểm tra có thật sự thiếu `tbody` hoặc `</p>` không.
3. Mở **Elements**: xem vị trí `tbody` và `section` trong cây hiện tại.
4. Giải thích `tbody` được parser chèn khi gặp `tr` dưới `table` trong ngữ cảnh phù hợp.
5. Giải thích `p` được kết thúc trước `section`; viết `</p>` rõ trong nguồn.
6. Dùng `table.tBodies.length`, `element.parentElement` và `outerHTML` để quan sát.
7. Xác định script nào có thể thêm/di chuyển nút; tắt JS trong môi trường thử để phân biệt **parser repair** với **DOM mutation**.
8. Kiểm tra CSS: selector `table > tr` dựa trên quan hệ cha–con sai; cập nhật selector và HTML.
9. Nếu nút Tìm kiếm chỉ có nhiệm vụ mở popup hoặc trợ giúp, thêm `type="button"`; nếu thật sự gửi form, dùng `type="submit"`.
10. Dùng bàn phím để thử Tab/Enter, kiểm tra nhãn form, bảng với screen reader, rồi tắt CSS/JS để xác nhận nội dung và form gốc còn hoạt động.

**Lưu ý:** một nút `<button>` bên trong form mặc định có thể kích hoạt submit; đây là **quy tắc của nút biểu mẫu**, không phải do HTML parser tự chèn/thay thẻ.

## 30. Bảng ghi nhớ nhanh: nguồn so với DOM

| Nguồn hoặc hành động | Kết quả cần dự đoán | Nguyên nhân chính |
| --- | --- | --- |
| `<br>` | Phần tử `br` không có con và không có end tag. | Void element. |
| `<img src="a.png">` | Phần tử `img`, không cần `</img>`. | Void element. |
| `<img src="a.png" />` | Vẫn là void `img`; slash không mang nghĩa đóng thêm. | Quy tắc slash trên void HTML. |
| `<div /> <p>Nội dung</p>` | `p` có thể nằm trong `div` chưa đóng. | Slash trên non-void HTML bị bỏ qua. |
| `<svg><circle ... /></svg>` | `circle` được đóng theo ngữ cảnh SVG. | Foreign content. |
| `<p>A<div>B</div>` | `p` kết thúc trước `div`; hai phần tử ngang hàng trong ngữ cảnh thường. | Kết thúc `p` theo insertion mode. |
| `<ul><li>A<li>B</ul>` | Hai `li` ngang hàng. | Thẻ đóng `li` có thể lược bỏ. |
| `<table><tr>…</tr></table>` | Có thể xuất hiện `tbody` trong DOM. | Parser chèn nhóm hàng. |
| `<table><div>Ghi chú</div><tr>…` | `div` có thể bị chuyển ra trước table. | Foster parenting. |
| `<!doctype html><title>T</title><h1>X</h1>` | Có `html`/`head`/`body` trong DOM. | Parser chèn cấu trúc tài liệu. |
| `</p>` dư ở vị trí không có `p` hợp lệ | Có thể phát sinh `p` rỗng. | Quy tắc phục hồi end tag `p`. |
| `<button><button>…` | Parser không giữ nút con như tác giả dự định. | Phục hồi nội dung tương tác lồng sai. |
| `document.createElement("p").append(div)` | Có thể tạo cây DOM không hợp lệ về HTML content model. | DOM API thay cây trực tiếp, không chạy token parser. |
| `template.content` | Nút mẫu ở cây `DocumentFragment`, chưa hiển thị trong body. | Nội dung template riêng. |

### Ba câu tự kiểm tra trước khi sửa

1. **Đây là ngữ pháp HTML hợp lệ cho phép lược bỏ, hay là lỗi nguồn được parser phục hồi?**
2. **Tôi đang quan sát HTML nguồn, DOM hiện tại, hay chỉ giao diện sau CSS?**
3. **Nếu JavaScript/CSS không tải, cấu trúc HTML còn đủ ngữ nghĩa và dữ liệu để người dùng làm việc không?**

Nếu trả lời được ba câu này, bạn thường sẽ tránh được việc “sửa lỗi parser” bằng CSS không đúng nguyên nhân.

## 31. Nguồn tham khảo kỹ thuật

Các quy tắc trong bài dựa trên cách phân tích **cú pháp HTML**. Một số nội dung khá chuyên sâu, đặc biệt foster parenting, active formatting elements và ngoại lệ của implied end tags, có thuật toán rất chi tiết trong đặc tả. Khi cần xác minh trường hợp khó, tham khảo:

- [WHATWG HTML Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): tokenization, tree construction, insertion modes, implied end tags, xử lý table và foster parenting.
- [WHATWG HTML Standard — The HTML syntax](https://html.spec.whatwg.org/multipage/syntax.html): thẻ mở/đóng, void elements, các thẻ tùy chọn, xử lý `/>`.
- [WHATWG HTML Standard — Optional tags](https://html.spec.whatwg.org/multipage/syntax.html#optional-tags): những điều kiện được phép lược bỏ start/end tag.
- [MDN — Void element](https://developer.mozilla.org/en-US/docs/Glossary/Void_element): danh sách void element và khác biệt với self-closing trong XML/SVG.
- [MDN — DOMParser.parseFromString()](https://developer.mozilla.org/en-US/docs/Web/API/DOMParser/parseFromString): phân tích chuỗi thành tài liệu DOM, khác với chèn trực tiếp vào trang.
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML): fragment parsing theo ngữ cảnh phần tử và lưu ý an toàn.
- [MDN — DOMContentLoaded event](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): thời điểm DOM đã được phân tích và tương tác với script.
- [Nu Html Checker](https://validator.w3.org/nu/): kiểm tra cấu trúc HTML trong quá trình phát triển; không thay thế kiểm thử DOM và khả năng tiếp cận thực tế.

Trong những tình huống có nhiều phần tử lồng nhau sai hoặc nhiều token `</p>` dư, **không dùng những sơ đồ giản lược trong bài thay cho thuật toán chuẩn**. Hãy tạo trang test tối thiểu, kiểm tra DOM thật rồi đối chiếu HTML Standard.

## Ghi nhớ

- **HTML source là chuỗi markup, DOM là cây do parser tạo ra và có thể được JavaScript sửa đổi.** Elements/`outerHTML` không phải bản sao nguyên văn server response.
- **Void element** như `img`, `br`, `input` chỉ có thẻ mở. Dấu `/>` trên HTML void không cần thiết; trên **non-void HTML** như `div` hoặc `script`, nó **không tự đóng** phần tử. SVG/MathML có quy tắc foreign content khác.
- **Kết thúc ngầm định không giống void.** `p`, `li`, `dt`/`dd`, `option`, `td`/`tr` có thể được parser kết thúc khi gặp token mới trong ngữ cảnh phù hợp; có những trường hợp lược bỏ thẻ đóng được phép theo chuẩn.
- Trình duyệt có thể **chèn `html`/`head`/`body`/`tbody`**, sửa cấu trúc sai và **chuyển nút ra ngoài bảng** bằng foster parenting. Nhưng nó **không tự thêm doctype, lang, alt hay nhãn biểu mẫu có ý nghĩa**.
- CSS selector và JavaScript thao tác trên **DOM thực**, không theo thụt lề nguồn. `table > tr`, `p > div` và những giả định về nested button dễ sai.
- `DOMParser` và `innerHTML` áp dụng parser; `createElement()`/`append()` sửa cây trực tiếp, có thể tạo một DOM mà khi serialize rồi parse lại cho kết quả khác.
- **Viết HTML rõ ràng:** đóng thẻ non-void tường minh khi thích hợp, khai báo nhóm bảng, sử dụng cấu trúc ngữ nghĩa và chạy validator. Khả năng parser phục hồi không phải lý do viết nguồn khó hiểu.
- **Thiết kế bền vững khi tài nguyên lỗi:** giữ heading, list, table, label, form và nội dung chính trong HTML ban đầu; dùng `defer`/DOMContentLoaded đúng lúc; kiểm thử khi CSS/JS không tải, mạng chậm và bằng bàn phím/trình đọc màn hình.
