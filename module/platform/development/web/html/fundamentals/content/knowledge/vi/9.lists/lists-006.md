# Lựa chọn danh sách theo quan hệ giữa các mục

Một trang HTML có thể chứa tập hợp chủ đề học tập, các bước đăng ký tài khoản, bảng xếp hạng bài viết hoặc danh sách thuật ngữ cùng lời giải thích. Nhìn trên màn hình, tất cả đều có nhiều dòng thông tin; tuy nhiên **quan hệ giữa các mục** quyết định phần tử HTML đúng:

- `<ul>` (*unordered list*) dành cho một **tập hợp** các mục, khi đổi vị trí không làm mất ý nghĩa chính.
- `<ol>` (*ordered list*) dành cho một **trình tự có ý nghĩa**, như các bước bắt buộc hoặc thứ hạng.
- `<dl>` (*description list*) dành cho các **nhóm tên và mô tả/giá trị** có liên quan, thông qua `<dt>` và `<dd>`.

Ví dụ: “HTML, CSS, JavaScript” có thể là một tập hợp chủ đề (`ul`). Nhưng “Tạo tài liệu → Thêm nội dung → Kiểm tra trong trình duyệt” là một quy trình (`ol`), còn “Ngôn ngữ: Tiếng Việt; Mã hóa: UTF-8” là các cặp nhãn – giá trị (`dl`).

Đây là nội dung thuộc chương **Danh sách** của mô-đun **WEB_HTML**. Chọn phần tử đúng ngữ nghĩa giúp trình duyệt tạo DOM có cấu trúc rõ ràng và công nghệ hỗ trợ có cơ sở nhận biết các mục, đồng thời giữ được thông tin khi CSS hoặc JavaScript tải chậm hay thất bại.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn `ul`, `ol` và `dl` theo quan hệ giữa các mục thay vì chỉ theo dấu đầu dòng.
2. Viết đúng `li` trong `ul/ol` và `dt/dd` trong `dl`.
3. Tạo danh sách lồng nhau theo quan hệ cha – con đúng cấu trúc DOM.
4. Dùng các thuộc tính `start`, `reversed`, `type`, `value` khi số thứ tự thực sự mang ý nghĩa.
5. Phân biệt danh sách, bảng dữ liệu và các khung bố cục.
6. Giữ thứ tự đọc và khả năng truy cập khi CSS thay đổi hình thức hiển thị.
7. Sửa cấu trúc danh sách sai trong một trang học HTML thực tế.

## 2. Cách chọn danh sách: xem quan hệ dữ liệu trước

Trước khi viết thẻ HTML, hãy trả lời:

1. Các mục có phải là **cặp tên – giải thích**, **nhãn – giá trị** hoặc một nhóm tương tự không? Khi đó cân nhắc `dl`.
2. Thứ tự hiện tại có phải **một phần thông tin quan trọng** không? Nếu đổi chỗ các mục sẽ làm sai trình tự hay vị trí xếp hạng? Nếu có, chọn `ol`.
3. Các mục có cùng vai trò trong một tập hợp, nhưng thứ tự không quyết định ý nghĩa? Chọn `ul`.
4. Dữ liệu có nhiều hàng, nhiều cột, cần đọc hoặc so sánh theo giao điểm hàng và cột? Có thể phải dùng `table`.

| Tình huống | Quan hệ | Phần tử phù hợp |
| --- | --- | --- |
| Những lợi ích của khóa học | Các mục cùng nhóm, không có thứ tự bắt buộc | `ul` |
| Ba bước tạo file HTML | Trình tự thực hiện | `ol` |
| Xếp hạng bài viết theo lượt xem | Vị trí xếp hạng có ý nghĩa | `ol` |
| Thuật ngữ và ý nghĩa | Tên đi cùng mô tả | `dl` |
| Các thông số của một bài học | Nhãn đi cùng giá trị | `dl` |
| Bảng giá nhiều sản phẩm theo các cột chung | Quan hệ hai chiều | `table` |
| Các liên kết ở menu chính | Một nhóm liên kết điều hướng | `nav` chứa `ul` thường phù hợp |
| Hai cột chỉ để bố trí nội dung | Quan hệ trình bày | `div` hoặc khung CSS phù hợp |

**Quy tắc dễ nhớ:** Thứ tự do CSS tạo ra không thay thế thứ tự có ý nghĩa trong HTML. Tên lớp `.numbered` hay `.sidebar` cũng không quyết định ngữ nghĩa của một danh sách.

## 3. `<ul>` cho tập hợp không có thứ tự bắt buộc

`ul` diễn đạt rằng các mục thuộc cùng một tập hợp. Đây có thể là lợi ích, đặc điểm, tài nguyên liên quan hoặc các tùy chọn cùng cấp.

```html
<section>
  <h2>Nội dung khóa học</h2>
  <ul>
    <li>Cấu trúc tài liệu HTML</li>
    <li>Liên kết và hình ảnh</li>
    <li>Danh sách và bảng</li>
    <li>Biểu mẫu</li>
  </ul>
</section>
```

Đảo vị trí “Biểu mẫu” và “Liên kết và hình ảnh” không làm mất ý nghĩa rằng đây là **những chủ đề có trong khóa học**.

`ul` không có nghĩa là các mục ít quan trọng. Nó chỉ khẳng định **thứ tự không phải phần ý nghĩa cốt lõi** của danh sách.

### Nhóm tài nguyên liên quan

```html
<aside aria-labelledby="doc-them">
  <h2 id="doc-them">Đọc thêm</h2>
  <ul>
    <li><a href="/html/structure">Cấu trúc tài liệu</a></li>
    <li><a href="/html/links">Liên kết HTML</a></li>
    <li><a href="/html/forms">Biểu mẫu HTML</a></li>
  </ul>
</aside>
```

Ở đây, `aside` là nội dung bổ trợ; `ul` tạo nhóm mục đọc thêm; `a` tạo liên kết có thể dùng ngay cả khi JavaScript không hoạt động. Tên liên kết nêu rõ đích đến, hữu ích cho người đọc bằng bàn phím hoặc công nghệ hỗ trợ.

## 4. `<ol>` cho trình tự, xếp hạng và thứ tự ưu tiên

Khi vị trí các mục là một phần của thông điệp, `ol` giúp diễn đạt đúng điều đó.

```html
<section>
  <h2>Cách tạo trang HTML đầu tiên</h2>
  <ol>
    <li>Tạo một tệp có đuôi .html.</li>
    <li>Thêm doctype, html, head và body.</li>
    <li>Đặt tiêu đề và nội dung trong tài liệu.</li>
    <li>Mở tệp bằng trình duyệt để kiểm tra.</li>
  </ol>
</section>
```

Nếu đưa bước mở tệp lên trước bước tạo tệp, hướng dẫn sẽ sai logic. Vì vậy `ol` đúng hơn `ul`.

Những ví dụ khác:

- Thứ hạng ba kết quả đứng đầu.
- Các bước thao tác trong biểu mẫu nhiều bước.
- Các giai đoạn triển khai phải được thực hiện theo trình tự.
- Các công việc được sắp xếp theo thứ tự ưu tiên có ý nghĩa.

Tuy nhiên, không phải một chuỗi mục được đánh số trong thiết kế đều thật sự là quy trình. Nếu số chỉ là trang trí cho danh sách tài nguyên bất kỳ, `ul` có thể đúng hơn.

### `start`: tiếp tục đánh số từ một vị trí

```html
<h2>Các bước tiếp theo</h2>
<ol start="4">
  <li>Bổ sung các liên kết.</li>
  <li>Kiểm tra cấu trúc tài liệu.</li>
  <li>Thử điều hướng bằng bàn phím.</li>
</ol>
```

Danh sách được đánh số 4, 5, 6. Thuộc tính `start` chứa một số nguyên, hữu ích khi nội dung thực sự tiếp tục từ một chuỗi trước đó.

### `reversed`: dãy số giảm

```html
<ol reversed>
  <li>Rà soát nội dung.</li>
  <li>Kiểm tra đường dẫn.</li>
  <li>Xuất bản phiên bản cuối.</li>
</ol>
```

Với ba mục và không có `start`, danh sách thường được đánh số 3, 2, 1. `reversed` là thuộc tính boolean: có mặt nghĩa là bật; `reversed="false"` **vẫn bật** vì thuộc tính còn hiện diện.

### `value` trên `li` và `type` trên `ol`

```html
<ol>
  <li>Bước 1.</li>
  <li value="5">Bước 5 theo quy trình.</li>
  <li>Bước 6.</li>
</ol>
```

Thuộc tính `value` trên một `li` thuộc danh sách có thứ tự đặt giá trị thứ tự cho mục đó. Chỉ dùng khi việc đánh số đặc biệt **có ý nghĩa thật**, tránh tạo khoảng nhảy số khiến người đọc nghĩ có bước bị thiếu.

```html
<ol type="A">
  <li>Phương án A</li>
  <li>Phương án B</li>
</ol>
```

`type` hỗ trợ các dạng ký hiệu như `1`, `a`, `A`, `i`, `I`. Dù ký hiệu được đổi, mối quan hệ vẫn là một **danh sách có thứ tự**.

## 5. `<dl>` cho các nhóm tên – mô tả hoặc nhãn – giá trị

`dl` gồm các nhóm tên và mô tả. `dt` biểu diễn tên, thuật ngữ hoặc nhãn; `dd` biểu diễn nội dung mô tả hoặc giá trị.

```html
<section>
  <h2>Thuật ngữ HTML</h2>
  <dl>
    <dt>DOM</dt>
    <dd>Mô hình đối tượng biểu diễn tài liệu dưới dạng cây.</dd>

    <dt>Element</dt>
    <dd>Phần tử trong tài liệu HTML.</dd>

    <dt>Attribute</dt>
    <dd>Thông tin được khai báo trên phần tử HTML.</dd>
  </dl>
</section>
```

`dl` không chỉ dùng cho từ điển. Các thông số của một đối tượng thường có cùng quan hệ nhãn – giá trị:

```html
<article>
  <h2>Khóa học HTML cơ bản</h2>
  <dl>
    <dt>Ngôn ngữ</dt>
    <dd>Tiếng Việt</dd>

    <dt>Định dạng</dt>
    <dd>Học trực tuyến</dd>

    <dt>Thời lượng</dt>
    <dd>6 giờ</dd>
  </dl>
</article>
```

### Một tên có thể có nhiều mô tả

```html
<dl>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu để cấu trúc nội dung web.</dd>
  <dd>Một phần nền tảng của các tài liệu và ứng dụng web.</dd>
</dl>
```

Hai `dd` cùng giải thích cho tên `HTML`.

### Nhiều tên có thể cùng một mô tả

```html
<dl>
  <dt>Hypertext Markup Language</dt>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu dùng để định nghĩa cấu trúc trang web.</dd>
</dl>
```

Nhóm này gồm hai tên và một mô tả, vẫn đúng ngữ nghĩa của `dl`. Không bắt buộc mọi nhóm phải có chính xác một `dt` và một `dd`.

### Dùng `div` bọc một nhóm trong `dl`

HTML cho phép dùng `div` để nhóm các `dt` và `dd` của mỗi cụm, khi tuân theo quy tắc mô hình nội dung `dl`:

```html
<dl class="thong-so">
  <div class="hang">
    <dt>Ngôn ngữ</dt>
    <dd>Tiếng Việt</dd>
  </div>
  <div class="hang">
    <dt>Định dạng</dt>
    <dd>HTML</dd>
  </div>
</dl>
```

Cách này hữu ích khi mỗi cặp cần thành một hàng CSS. `div` chỉ giúp nhóm để bố trí; `dl/dt/dd` mới biểu đạt quan hệ dữ liệu.

## 6. Phân biệt `dl` với bảng dữ liệu

`dl` phù hợp để mô tả **nhiều thuộc tính của một đối tượng**. Khi cần so sánh **nhiều đối tượng theo các cột chung**, bảng mới thể hiện rõ quan hệ hàng – cột.

Ví dụ một đối tượng:

```html
<h2>Thông tin bài học</h2>
<dl>
  <dt>Chủ đề</dt>
  <dd>Danh sách HTML</dd>
  <dt>Trình độ</dt>
  <dd>Cơ bản</dd>
  <dt>Thời lượng</dt>
  <dd>30 phút</dd>
</dl>
```

Ví dụ hai đối tượng cần so sánh:

```html
<table>
  <caption>Thời lượng các bài học</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Trình độ</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Danh sách HTML</th>
      <td>Cơ bản</td>
      <td>30 phút</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu HTML</th>
      <td>Cơ bản</td>
      <td>45 phút</td>
    </tr>
  </tbody>
</table>
```

Trong bảng, “30 phút” liên hệ với **hàng “Danh sách HTML” và cột “Thời lượng”**. Quan hệ hai chiều này khác quan hệ cặp tên – mô tả của `dl`.

Không dùng bảng chỉ để chia đôi giao diện thành hai cột. Với mục tiêu bố cục, dùng CSS Grid hoặc Flexbox.

## 7. Danh sách lồng nhau cho quan hệ cha – con

Một danh sách có thể chứa những nhóm nhỏ thuộc từng mục cha. Muốn lồng `ul` hoặc `ol`, hãy đặt danh sách con **bên trong `li` của mục cha**.

```html
<h2>Lộ trình học web</h2>
<ol>
  <li>
    Học HTML
    <ul>
      <li>Cấu trúc tài liệu</li>
      <li>Danh sách và bảng</li>
      <li>Biểu mẫu</li>
    </ul>
  </li>
  <li>
    Học CSS
    <ul>
      <li>Selector</li>
      <li>Bố cục responsive</li>
    </ul>
  </li>
  <li>Học JavaScript</li>
</ol>
```

Ở đây:

- `ol` ngoài có thứ tự vì lộ trình học theo giai đoạn.
- `ul` trong mỗi giai đoạn là tập hợp các chủ đề con.
- Mỗi danh sách con nằm trong `li` tương ứng.
- Danh sách con có thể là `ol` nếu **các mục con** cần theo một trình tự. Loại danh sách cha không bắt buộc loại danh sách con.

Sơ đồ DOM:

```text
ol: Lộ trình học web
├── li: Học HTML
│   └── ul
│       ├── li: Cấu trúc tài liệu
│       ├── li: Danh sách và bảng
│       └── li: Biểu mẫu
├── li: Học CSS
│   └── ul
│       ├── li: Selector
│       └── li: Bố cục responsive
└── li: Học JavaScript
```

### Lỗi lồng sai vị trí

```html
<!-- Sai: danh sách con nằm ngang cấp với li cha -->
<ul>
  <li>HTML</li>
  <ul>
    <li>Danh sách</li>
  </ul>
</ul>
```

Cách đúng:

```html
<ul>
  <li>
    HTML
    <ul>
      <li>Danh sách</li>
    </ul>
  </li>
</ul>
```

Trình duyệt có thể vẫn hiển thị một cấu trúc sai trong một số trường hợp, nhưng DOM hoặc cách công nghệ hỗ trợ diễn giải có thể không đúng ý định. Hãy đặt danh sách con trong `li` ngay từ nguồn HTML.

## 8. Mô hình nội dung và các phần tử con hợp lệ

Không phải thẻ nào cũng có thể đặt trực tiếp trong mọi loại danh sách.

| Phần tử chứa | Con trực tiếp trong cấu trúc thông thường | Ghi chú |
| --- | --- | --- |
| `ul` | `li` (và các phần tử hỗ trợ script theo chuẩn) | Không chèn tiêu đề `h2` trực tiếp giữa các mục. |
| `ol` | `li` (và các phần tử hỗ trợ script theo chuẩn) | Danh sách con đặt trong `li`. |
| `dl` | Các nhóm `dt/dd`, hoặc các nhóm bọc bằng `div` hợp lệ | Không đặt các đoạn văn tự do làm con ngang cấp. |
| `li` | Nội dung của một mục, có thể gồm `p` hoặc danh sách con | Có thể chứa nhiều đoạn trong cùng một mục. |
| `dt` | Tên hoặc nhãn của nhóm | Không phải phần tử tiêu đề heading. |
| `dd` | Mô tả hoặc giá trị gắn với tên | Có thể gồm đoạn văn và các cấu trúc phù hợp. |

Nếu một bước của `ol` có nhiều đoạn giải thích, giữ chúng trong **cùng một `li`**:

```html
<ol>
  <li>
    <p><strong>Kiểm tra cấu trúc HTML.</strong></p>
    <p>Đảm bảo tài liệu có doctype, html, head và body phù hợp.</p>
  </li>
  <li>
    <p><strong>Kiểm tra tương tác.</strong></p>
    <p>Dùng phím Tab để kiểm tra thứ tự lấy tiêu điểm.</p>
  </li>
</ol>
```

Đừng tạo một `li` cho từng dòng giải thích nếu các dòng thuộc cùng một bước.

### Vì sao cú pháp sai vẫn có thể “trông đúng”?

Trình duyệt phân tích HTML thành DOM và có các quy tắc sửa lỗi nhất định. Do đó một đoạn markup chưa chuẩn đôi khi vẫn được hiển thị. Nhưng cây phần tử thực tế và cấu trúc ngữ nghĩa có thể khác mong đợi. Cần kiểm tra trong **Elements** của DevTools và trình kiểm tra HTML, không đánh giá chỉ bằng giao diện.

## 9. Danh sách trong điều hướng website

Một menu điều hướng thường là tập hợp các liên kết cùng cấp:

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/tai-lieu">Tài liệu</a></li>
    <li><a href="/lien-he">Liên hệ</a></li>
  </ul>
</nav>
```

Trong ví dụ:

- `nav` mô tả một vùng điều hướng.
- `ul` nói các liên kết thuộc cùng một tập hợp.
- `a href` tạo liên kết thực, hoạt động ngay cả khi JavaScript không chạy.

`<menu>` cũng là phần tử danh sách của HTML và có nhiều điểm tương tự `ul`, nhưng không tự biến nội dung thành menu tương tác kiểu ứng dụng. Đối với điều hướng website thông thường, `nav` chứa `ul` vẫn là mẫu rõ ràng, dễ kiểm tra.

Nếu menu bên trái trang có tên CSS là `sidebar` thì điều đó không khiến nó trở thành nội dung bổ trợ kiểu `aside`. Hãy chọn phần tử theo **chức năng điều hướng**.

## 10. Ngữ nghĩa danh sách và khả năng tiếp cận

Một danh sách HTML gốc có thể giúp công nghệ hỗ trợ:

- Nhận biết đây là một danh sách.
- Nhận biết số mục trong nhiều tổ hợp trình duyệt và trình đọc màn hình.
- Di chuyển giữa các mục hoặc danh sách, tùy khả năng của công nghệ hỗ trợ.
- Hiểu mức lồng nhau và, đối với `ol`, mối quan hệ trình tự.

Cách thông báo thực tế khác nhau theo trình đọc màn hình và cấu hình. Vì vậy, không nên khẳng định tất cả phần mềm luôn đọc một danh sách bằng cùng một câu.

### Ưu tiên HTML gốc thay vì tự dựng ARIA

```html
<!-- HTML gốc có cấu trúc danh sách rõ ràng -->
<ul>
  <li>HTML</li>
  <li>CSS</li>
</ul>
```

So với:

```html
<!-- Thường không cần thay ul/li bằng các role tự dựng -->
<div role="list">
  <div role="listitem">HTML</div>
  <div role="listitem">CSS</div>
</div>
```

Các vai trò ARIA chỉ nên cân nhắc khi thực sự cần. Phần tử HTML gốc vừa có ngữ nghĩa, vừa tuân theo quy tắc parser và DOM, nên dễ bảo trì hơn.

### Đặt tiêu đề đúng chỗ

```html
<!-- Sai cấu trúc: h2 không là mục li -->
<ul>
  <h2>Kiến thức cần học</h2>
  <li>HTML</li>
  <li>CSS</li>
</ul>
```

Cách đúng:

```html
<section aria-labelledby="cac-chu-de">
  <h2 id="cac-chu-de">Kiến thức cần học</h2>
  <ul>
    <li>HTML</li>
    <li>CSS</li>
  </ul>
</section>
```

Tiêu đề thuộc vùng bao quanh danh sách, không phải một mục bất thường chen vào `ul`. `aria-labelledby` đặt tên cho `section` trong ví dụ; với một danh sách đơn giản, thường không cần thêm ARIA.

### Khi CSS loại bỏ dấu đầu dòng

Quy tắc `list-style: none` có thể ẩn ký hiệu của `ul/ol`. Tùy kết hợp trình duyệt và công nghệ hỗ trợ, điều này có thể ảnh hưởng đến cách danh sách được thông báo. Với các danh sách nội dung, hãy cân nhắc giữ ký hiệu để dễ nhận biết; với menu điều hướng có cấu trúc rõ, bỏ dấu có thể hợp lý.

Không dùng ký tự “•” được gõ thủ công và nhiều thẻ `p` để giả lập danh sách. Việc đó không bảo toàn ngữ nghĩa.

## 11. Bố cục CSS thay đổi, quan hệ danh sách vẫn giữ nguyên

Một danh sách không thứ tự có thể hiển thị dạng hàng ngang hoặc dạng lưới mà vẫn giữ nguyên `ul`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Các chủ đề HTML</title>
  <style>
    .chu-de {
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      padding-left: 1.5rem;
    }

    .chu-de li {
      min-width: 12rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Các chủ đề HTML</h1>
    <ul class="chu-de">
      <li>Cấu trúc tài liệu</li>
      <li>Danh sách</li>
      <li>Biểu mẫu</li>
      <li>Đa phương tiện</li>
    </ul>
  </main>
</body>
</html>
```

Trên màn hình rộng, Flexbox có thể đặt nhiều mục cùng hàng. Màn hình hẹp thì các mục xuống hàng. Khi CSS chưa tải, chúng vẫn là một danh sách có nội dung rõ ràng theo thứ tự nguồn.

### Đừng đảo trật tự chỉ bằng CSS khi gây mâu thuẫn

Với `ol` biểu diễn quy trình, thứ tự DOM thường là thứ tự người dùng công nghệ hỗ trợ đọc và thứ tự nội dung được xử lý. Nếu CSS `order` khiến “Bước 3” xuất hiện trước “Bước 1”, người nhìn và người dùng công nghệ hỗ trợ có thể tiếp nhận quy trình không nhất quán.

Hãy tổ chức DOM theo **thứ tự có ý nghĩa**, sau đó dùng CSS để cải thiện bố cục mà không đảo mạch nội dung.

## 12. Khi nào không cần tạo danh sách?

Không phải cứ có nhiều phần tử là cần một trong ba danh sách.

### Các đoạn văn tiếp nối một luận điểm

```html
<article>
  <h1>Trình duyệt xử lý HTML như thế nào?</h1>
  <p>Trình duyệt nhận tài liệu HTML từ máy chủ.</p>
  <p>HTML parser xây dựng các nút và quan hệ trong cây DOM.</p>
  <p>Trình duyệt kết hợp cấu trúc với các quy tắc trình bày.</p>
</article>
```

Đây có thể chỉ là mạch văn giải thích. Chỉ chuyển thành `ol` nếu tác giả đang chủ đích hướng dẫn **một chuỗi bước** hoặc mô tả một trình tự như một danh sách.

### Các bài viết độc lập

```html
<main>
  <h1>Bài viết mới</h1>
  <article>
    <h2>Giới thiệu HTML</h2>
    <p>Nội dung bài viết...</p>
  </article>
  <article>
    <h2>Giới thiệu CSS</h2>
    <p>Nội dung bài viết...</p>
  </article>
</main>
```

Mỗi `article` đã có ngữ nghĩa riêng. Khi muốn diễn đạt một tập hợp bài viết có thể lồng chúng vào các `li` của `ul`, nhưng không nhất thiết phải tạo danh sách chỉ để chia cột.

### Dữ liệu bảng nhiều chiều

Nếu có các cột “Bài học”, “Thời lượng”, “Trình độ” cùng nhiều dòng, `table` thường thích hợp hơn một `dl` dài. Chọn cấu trúc theo quan hệ giữa các giá trị.

## 13. Danh sách được cập nhật bằng JavaScript

JavaScript có thể thêm hoặc xóa mục danh sách qua DOM; cần giữ cấu trúc `ul/ol` và `li` ngay cả khi nội dung thay đổi.

```html
<section aria-labelledby="bai-hoc">
  <h2 id="bai-hoc">Các bài học đang có</h2>
  <ul id="danh-sach">
    <li>Cấu trúc tài liệu</li>
    <li>Liên kết HTML</li>
  </ul>

  <button type="button" id="them-bai">Thêm bài biểu mẫu</button>
  <p id="thong-bao" role="status"></p>
</section>

<script>
  const danhSach = document.querySelector("#danh-sach");
  const nutThem = document.querySelector("#them-bai");
  const thongBao = document.querySelector("#thong-bao");

  nutThem.addEventListener("click", () => {
    if (danhSach.querySelector('[data-ma-bai="form"]')) {
      thongBao.textContent = "Bài biểu mẫu đã có trong danh sách.";
      return;
    }

    const muc = document.createElement("li");
    muc.dataset.maBai = "form";
    muc.textContent = "Biểu mẫu HTML";
    danhSach.append(muc);

    thongBao.textContent = "Đã thêm bài biểu mẫu HTML.";
  });
</script>
```

- Mục mới vẫn là `li`, giữ ngữ nghĩa danh sách.
- Hai mục đầu có sẵn trong HTML gốc, nên người học vẫn thấy nội dung cơ bản khi script không chạy.
- `role="status"` giúp thông báo thay đổi cho công nghệ hỗ trợ, tùy trình duyệt và trình đọc màn hình.
- Nút thêm mục là `button` thật, tương tác được bằng bàn phím.

Nếu danh sách được tải qua mạng, cần hiển thị trạng thái khi tải, khi lỗi và có đường thử lại. Không nên để trang trống hoàn toàn khiến người học không biết dữ liệu chưa tải hay thực sự không có mục nào.

## 14. Những lỗi thường gặp

### Lỗi 1: Dùng `ul` cho quy trình có trình tự

```html
<!-- Chưa đúng ý nghĩa vì thứ tự quan trọng -->
<ul>
  <li>Tạo tài liệu.</li>
  <li>Thêm nội dung.</li>
  <li>Kiểm tra trong trình duyệt.</li>
</ul>
```

Sửa thành `ol` khi ba mục là các bước:

```html
<ol>
  <li>Tạo tài liệu.</li>
  <li>Thêm nội dung.</li>
  <li>Kiểm tra trong trình duyệt.</li>
</ol>
```

### Lỗi 2: Dùng `ol` chỉ để hiện số trang trí

```html
<!-- Ba nguồn tài liệu cùng cấp, không có thứ tự ưu tiên -->
<ol>
  <li>Tài liệu HTML</li>
  <li>Tài liệu CSS</li>
  <li>Tài liệu JavaScript</li>
</ol>
```

Nếu chúng chỉ là tài nguyên trong một tập hợp, `ul` phù hợp hơn. Chỉ chọn `ol` khi có thứ tự học hoặc xếp hạng rõ ràng.

### Lỗi 3: Đặt tiêu đề trực tiếp trong danh sách

```html
<!-- Sai cấu trúc -->
<ul>
  <h2>Chủ đề cần học</h2>
  <li>HTML</li>
</ul>
```

Sửa:

```html
<h2>Chủ đề cần học</h2>
<ul>
  <li>HTML</li>
</ul>
```

### Lỗi 4: Danh sách con ngang cấp với mục cha

```html
<!-- Sai -->
<ul>
  <li>HTML</li>
  <ul><li>Danh sách</li></ul>
</ul>
```

Sửa:

```html
<ul>
  <li>
    HTML
    <ul><li>Danh sách</li></ul>
  </li>
</ul>
```

### Lỗi 5: Các cặp nhãn – giá trị không có quan hệ được đánh dấu rõ

```html
<p>Ngôn ngữ: Tiếng Việt</p>
<p>Định dạng: HTML</p>
```

Các đoạn trên hợp lệ, nhưng nếu đây là nhóm thông số của một đối tượng, `dl` truyền đạt quan hệ rõ hơn:

```html
<dl>
  <dt>Ngôn ngữ</dt>
  <dd>Tiếng Việt</dd>
  <dt>Định dạng</dt>
  <dd>HTML</dd>
</dl>
```

### Lỗi 6: Giả lập danh sách bằng ký tự dấu đầu dòng

```html
<!-- Chỉ là các đoạn văn, không tạo cấu trúc danh sách -->
<p>• HTML</p>
<p>• CSS</p>
<p>• JavaScript</p>
```

Sửa bằng `ul` và `li`:

```html
<ul>
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
```

### Lỗi 7: Dùng `dl` thay bảng so sánh hai chiều

Một bảng nhiều sản phẩm, mỗi sản phẩm có các cột chung “Giá”, “Số lượng”, “Trạng thái” cần xem xét `table` với `caption` và các ô `th`. `dl` không biểu đạt rõ quan hệ giao nhau giữa hàng và cột.

## 15. Thực hành: ba loại quan hệ trong trang khóa học

**Bối cảnh:** Một trang khóa học có ba nhóm nội dung:

- Các **chủ đề** có thể học, không yêu cầu thứ tự bắt buộc.
- Các **bước đăng ký** phải thực hiện đúng trình tự.
- Các **thông số** của khóa học theo cặp nhãn – giá trị.

Mã ban đầu dùng sai loại danh sách:

```html
<main>
  <h1>Khóa học HTML cơ bản</h1>

  <section>
    <h2>Chủ đề sẽ học</h2>
    <ol>
      <li>Cấu trúc tài liệu</li>
      <li>Bảng và biểu mẫu</li>
      <li>Đa phương tiện</li>
    </ol>
  </section>

  <section>
    <h2>Cách đăng ký</h2>
    <ul>
      <li>Chọn khóa học.</li>
      <li>Nhập thông tin đăng ký.</li>
      <li>Xác nhận đăng ký.</li>
    </ul>
  </section>

  <section>
    <h2>Thông số khóa học</h2>
    <ul>
      <li>Ngôn ngữ: Tiếng Việt</li>
      <li>Trình độ: Cơ bản</li>
      <li>Thời lượng: 6 giờ</li>
    </ul>
  </section>
</main>
```

**Yêu cầu thực hành:**

1. Xác định quan hệ giữa các mục trong từng vùng.
2. Thay loại danh sách phù hợp, giữ nguyên nội dung có ý nghĩa.
3. Với thông số khóa học, đặt nhãn trong `dt` và giá trị trong `dd`.
4. Giải thích vì sao thứ tự ở “Cách đăng ký” cần được truyền đạt bằng HTML.
5. Kiểm tra các tiêu đề vẫn nằm ngoài danh sách và nội dung vẫn hiểu được khi không có CSS.

<details>
<summary>Gợi ý tự đối chiếu</summary>

```html
<main>
  <h1>Khóa học HTML cơ bản</h1>

  <section>
    <h2>Chủ đề sẽ học</h2>
    <ul>
      <li>Cấu trúc tài liệu</li>
      <li>Bảng và biểu mẫu</li>
      <li>Đa phương tiện</li>
    </ul>
  </section>

  <section>
    <h2>Cách đăng ký</h2>
    <ol>
      <li>Chọn khóa học.</li>
      <li>Nhập thông tin đăng ký.</li>
      <li>Xác nhận đăng ký.</li>
    </ol>
  </section>

  <section>
    <h2>Thông số khóa học</h2>
    <dl>
      <dt>Ngôn ngữ</dt>
      <dd>Tiếng Việt</dd>

      <dt>Trình độ</dt>
      <dd>Cơ bản</dd>

      <dt>Thời lượng</dt>
      <dd>6 giờ</dd>
    </dl>
  </section>
</main>
```

**Tự kiểm tra:**

- “Chủ đề sẽ học” là tập hợp các nội dung cùng cấp nên dùng `ul`.
- “Cách đăng ký” là quy trình có thứ tự; đảo bước xác nhận trước bước nhập thông tin sẽ không hợp logic, nên dùng `ol`.
- “Thông số khóa học” là các nhóm nhãn – giá trị, nên dùng `dl`, `dt` và `dd`.
- Tiêu đề mỗi `section` nằm trước danh sách, không chen vào con trực tiếp của `ul` hay `ol`.
- HTML có nghĩa ngay cả khi không tải CSS hoặc JavaScript.

</details>

## 16. Quy trình kiểm tra một trang có danh sách

1. **Quan hệ:** danh sách là tập hợp, trình tự, hay nhóm tên – mô tả?
2. **Cú pháp:** `ul/ol` có `li` đúng cấp? `dl` có các nhóm `dt/dd` phù hợp?
3. **Lồng nhau:** danh sách con có nằm trong `li` cha không?
4. **Đánh số:** `start`, `reversed`, `value` có phản ánh ý nghĩa thực tế hay chỉ dùng trang trí?
5. **Tiêu đề:** tiêu đề nhóm có ở ngoài danh sách hoặc trong một phần tử bao hợp lý không?
6. **Liên kết:** các mục điều hướng có `a href`, tên liên kết rõ nghĩa?
7. **Thứ tự DOM:** người đọc theo thứ tự HTML có hiểu đúng quy trình không, kể cả khi CSS đổi bố cục?
8. **Không CSS hoặc JavaScript:** nội dung chính và các mục quan trọng vẫn còn và vẫn dễ đọc chứ?
9. **Khả năng tiếp cận:** thử một công nghệ hỗ trợ khi có điều kiện để kiểm tra nhận biết danh sách và di chuyển giữa các mục.
10. **DOM thực tế:** xem Elements để phát hiện trường hợp HTML parser đã chỉnh sửa cây vì cấu trúc thẻ sai.

## 17. Ghi nhớ

- **`ul`** mô tả một tập hợp các mục không có trình tự bắt buộc.
- **`ol`** mô tả các mục mà vị trí, trình tự hay thứ hạng mang ý nghĩa.
- **`dl`** mô tả các nhóm tên/nhãn `dt` đi cùng mô tả/giá trị `dd`; có thể một tên nhiều mô tả hoặc nhiều tên chung một mô tả.
- `ul` và `ol` chứa các mục `li`; danh sách lồng nhau đặt trong `li` của cấp cha.
- Dùng `table` khi phải so sánh dữ liệu theo quan hệ hàng – cột; dùng CSS để thay bố cục, không thay ngữ nghĩa.
- Chọn thứ tự DOM theo thứ tự người dùng cần đọc và thực hiện, nhất là khi biểu diễn quy trình.
- HTML gốc giúp nội dung danh sách dễ hiểu và dễ tiếp cận ngay cả khi mạng chậm, CSS chưa tải hoặc JavaScript gặp lỗi.

**Tài liệu tham khảo:** [HTML Living Standard – The ol element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-ol-element), [The ul element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-ul-element), [The dl element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-dl-element), [MDN – HTML ul element](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/ul).
