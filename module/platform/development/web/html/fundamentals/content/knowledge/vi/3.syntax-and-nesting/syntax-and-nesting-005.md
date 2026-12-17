# Khoảng trắng, xuống dòng và nội dung văn bản trong tài liệu

Trong chương **Cú pháp và lồng phần tử** của học phần **WEB_HTML**, việc gõ dấu cách, xuống dòng hay thụt lề trong tệp HTML có thể làm mã nguồn dễ đọc, nhưng không phải lúc nào cũng tạo khoảng cách tương ứng trên trang. Muốn dự đoán kết quả chính xác, cần phân biệt **ký tự trong mã nguồn**, **nút văn bản trong DOM** và **cách CSS trình bày văn bản**.

Đây là nền tảng để xây dựng tài liệu HTML có ngữ nghĩa, dễ tiếp cận và vẫn đọc được khi CSS, JavaScript hoặc tài nguyên mạng tải chậm hay thất bại. Sau bài học, bạn có thể giải thích cách xử lý khoảng trắng, chọn phần tử phù hợp cho đoạn văn và ngắt dòng, giữ định dạng khi thực sự cần, và kiểm tra lỗi thừa hoặc thiếu khoảng cách giữa các phần tử.

## 1. Khoảng trắng trong mã nguồn HTML

Khi viết:

```html
<p>
  Xin     chào
  các bạn!
</p>
```

Với quy tắc CSS thông thường (`white-space: normal`), người đọc thường nhìn thấy:

> Xin chào các bạn!

Mặc dù mã nguồn có nhiều dấu cách và dấu xuống dòng, các khoảng trắng liên tiếp được thu gọn khi **hiển thị**. Điều này cho phép lập trình viên thụt lề HTML để thể hiện cấu trúc lồng nhau mà không tạo vô số khoảng trống trên giao diện.

Trong ngữ cảnh HTML, các ký tự khoảng trắng cú pháp phổ biến gồm dấu cách, tab, xuống dòng LF, xuống dòng CR và form feed. Khi phân tích đầu vào HTML, trình duyệt thường chuẩn hóa các kiểu xuống dòng trong nguồn thành LF. Cách **vẽ văn bản** lại do quy tắc xử lý khoảng trắng trong CSS quyết định; không nên đồng nhất hai công đoạn này.

| Trong tệp HTML | Trong DOM | Khi hiển thị với CSS mặc định |
| --- | --- | --- |
| Nhiều dấu cách giữa hai từ | Các ký tự dấu cách vẫn có thể nằm trong nút văn bản. | Thường gộp thành một khoảng cách. |
| Xuống dòng giữa hai từ trong cùng một đoạn | Có thể tạo ký tự xuống dòng trong nút văn bản. | Thường được xử lý như khoảng cách giữa từ, không bắt buộc ngắt dòng. |
| Dòng trống giữa hai phần tử khối | Thường là một nút văn bản chỉ chứa khoảng trắng. | Không tự tạo thêm một đoạn văn rỗng. |
| Thẻ `<br>` | Một phần tử ngắt dòng thực sự. | Tạo ngắt dòng trong nội dung. |
| Hai phần tử `<p>` | Hai phần tử đoạn văn có nghĩa riêng. | Thường nằm trên các dòng/khối riêng và có khoảng cách do stylesheet mặc định. |

**Lưu ý:** “Khoảng trắng bị thu gọn” nói về kết quả bố cục trong một số chế độ CSS, **không có nghĩa trình duyệt đã xóa tất cả dấu cách khỏi DOM**. Đặc biệt, thuộc tính CSS `white-space` có thể thay đổi hành vi này.

## 2. Từ mã nguồn đến DOM rồi mới tới giao diện

Trình duyệt phân tích cú pháp HTML để tạo **Document Object Model (DOM)** gồm các nút phần tử, nút văn bản và các loại nút khác. Văn bản nằm giữa các thẻ tạo ra nút văn bản; ký tự khoảng trắng cũng có thể thuộc nút đó hoặc tạo thành nút văn bản riêng giữa các phần tử.

Ví dụ:

```html
<p id="loi-chao">Xin
  chào <strong>HTML</strong>!</p>
```

Trong DOM, phần tử `p` có thể được hình dung như sau:

```text
p#loi-chao
├── #text: "Xin\n  chào "
├── strong
│   └── #text: "HTML"
└── #text: "!"
```

Với CSS mặc định, câu được trình bày là **“Xin chào HTML!”**, dù nút văn bản đầu tiên vẫn chứa dấu xuống dòng và thụt lề. Vì vậy:

- **HTML parser** đọc các thẻ và ký tự, hình thành cấu trúc tài liệu.
- **DOM** giữ cấu trúc và nội dung văn bản mà chương trình JavaScript có thể truy cập.
- **CSS** quyết định các phần tử được bố trí ra sao và khoảng trắng nào được giữ hoặc thu gọn khi vẽ lên màn hình.

Một số thuộc tính DOM hữu ích khi kiểm tra:

```html
<p id="vi-du">Xin
  chào <strong>HTML</strong>!</p>

<script>
  const p = document.querySelector("#vi-du");

  console.log(p.textContent);
  console.log(p.innerText);
  console.log(p.innerHTML);
  console.log(p.childNodes);
  console.log(p.children);
</script>
```

Ở ví dụ này, `textContent` lấy văn bản từ các nút con, bao gồm dấu xuống dòng và khoảng trắng có trong DOM; `innerText` thường phản ánh văn bản được trình bày theo CSS; còn `innerHTML` trả về chuỗi markup bên trong phần tử. `childNodes` bao gồm cả nút văn bản, trong khi `children` chỉ gồm các **phần tử con** trực tiếp, ở đây là `strong`. Không nên dựa vào `firstChild` để giả định nó luôn là phần tử: đó có thể là nút văn bản chứa thụt lề.

Khi chỉ muốn **chèn văn bản thuần** vào DOM, hãy dùng `textContent` thay vì `innerHTML`: chuỗi như `<b>Xin chào</b>` sẽ được xử lý như chữ, không bị phân tích thành thẻ HTML. Việc chọn đúng API cũng giúp tránh tạo markup ngoài ý muốn từ dữ liệu nhập.

## 3. Xuống dòng trong mã nguồn không phải ngắt dòng có ngữ nghĩa

So sánh:

```html
<p>Hôm nay
trời đẹp.</p>

<p>Hôm nay<br>trời đẹp.</p>

<p>Hôm nay.</p>
<p>Trời đẹp.</p>
```

- Đoạn **thứ nhất** chứa một dòng xuống hàng trong nguồn; với `white-space: normal`, văn bản thường hiển thị cùng một dòng nếu còn đủ chỗ.
- Đoạn **thứ hai** có `<br>`, nên ngắt dòng tại vị trí đó nhưng vẫn là **một đoạn văn**.
- Hai đoạn **cuối** là hai phần tử `<p>` khác nhau, thể hiện **hai đoạn ý**.

Chọn phần tử theo ý nghĩa nội dung, không theo việc muốn chừa bao nhiêu pixel:

| Nhu cầu | Cách biểu đạt nên dùng | Vì sao |
| --- | --- | --- |
| Hai ý tạo thành hai đoạn riêng | Hai phần tử `<p>` | Giữ cấu trúc đoạn văn rõ ràng cho người đọc và công nghệ hỗ trợ. |
| Ngắt dòng có ý nghĩa trong cùng một đoạn, ví dụ địa chỉ hoặc thơ | `<br>` đúng vị trí | Thể hiện ngắt dòng bên trong cùng đơn vị nội dung. |
| Danh sách nhiều mục | `<ul>`/`<ol>` với `<li>` | Cung cấp cấu trúc danh sách, số lượng và thứ tự mục. |
| Tiêu đề của một mục | `<h1>` đến `<h6>` theo cấp phù hợp | Truyền đạt cấu trúc thông tin. |
| Tạo khoảng cách trực quan giữa các khối | CSS `margin`, `padding`, `gap` | Khoảng cách trình bày không nên được mã hóa bằng các thẻ ngắt dòng rỗng. |

Ví dụ địa chỉ có các dòng mang ý nghĩa riêng:

```html
<address>
  Bộ phận hỗ trợ học tập<br>
  Tầng 2, tòa nhà A<br>
  Thành phố Hồ Chí Minh
</address>
```

Không dùng nhiều `<br>` liên tiếp để giả lập khoảng cách giữa các đoạn hoặc để “đẩy” một phần tử xuống dưới. Khi bố cục đổi chiều rộng, cách làm đó dễ tạo khoảng trống khó kiểm soát và không thể hiện quan hệ ngữ nghĩa. Tương tự, nhấn phím Enter nhiều lần trong mã HTML không sinh ra các đoạn văn mới.

### Khoảng trắng giữa các phần tử nội tuyến

Việc có hay không có dấu cách giữa các thẻ **có thể làm thay đổi chữ nhìn thấy**:

```html
<p><strong>Học</strong><em>HTML</em></p>
<p><strong>Học</strong> <em>HTML</em></p>
```

Đoạn đầu thường hiển thị thành **HọcHTML**, đoạn sau thành **Học HTML**. Phần tử `strong` hoặc `em` không tự sinh dấu cách quanh nội dung. Khi ghép các phần tử nội tuyến, hãy đặt dấu cách ở vị trí câu văn thực sự cần. Dấu xuống dòng giữa hai thẻ cũng có thể tạo khoảng cách trong tình huống hiển thị thông thường, nhưng việc phụ thuộc vào thụt lề nguồn để diễn đạt câu văn dễ dẫn đến lỗi khi chỉnh sửa.

## 4. Giữ nguyên định dạng khi thực sự cần: `pre`, `code` và `textarea`

Phần tử `<pre>` biểu thị văn bản **đã được định dạng sẵn**, ví dụ một mẫu nhật ký, đoạn ASCII art hoặc văn bản cần giữ vị trí xuống dòng. Trình duyệt thường áp dụng `white-space: pre` cho nó:

```html
<pre>Hàng 1:  A   B
Hàng 2:  C   D</pre>
```

Khoảng trắng và xuống dòng trong đoạn trên được giữ khi trình bày. Với mã nguồn, thường kết hợp `<pre>` để giữ định dạng và `<code>` để biểu đạt **mã lệnh**:

```html
<pre><code>&lt;main&gt;
  &lt;h1&gt;Chào HTML&lt;/h1&gt;
&lt;/main&gt;</code></pre>
```

Các chuỗi `&lt;` và `&gt;` được trình duyệt giải mã thành ký tự `<` và `>` để hiển thị **mã HTML dưới dạng văn bản**, thay vì tạo thẻ `main` và `h1` thật. Chỉ dùng `<code>` nếu cần diễn đạt một phần văn bản là mã; việc thụt lề không tự tạo ngữ nghĩa đó.

Có hai điểm cần lưu ý:

1. Văn bản bên trong `<pre>` giữ cả khoảng trắng thụt lề; nếu thêm quá nhiều dấu cách vì muốn căn mã HTML cho đẹp, các dấu đó cũng xuất hiện trong kết quả. Theo quy tắc phân tích HTML, một ký tự xuống dòng ngay sau thẻ mở `<pre>` thường bị bỏ qua; hãy kiểm tra khi cần giữ dòng trống đầu tiên.
2. `<pre>` có thể vượt chiều ngang trên màn hình nhỏ vì mặc định giữ dòng dài. Nếu muốn giữ nguyên dòng nhưng cho cuộn ngang, đặt `overflow-x: auto`. Nếu nội dung cho phép tự ngắt dòng, dùng CSS phù hợp như `white-space: pre-wrap`.

```css
pre {
  max-width: 100%;
  overflow-x: auto;
}
```

Với trường nhập nhiều dòng, `<textarea>` cho phép người dùng nhập nội dung có xuống dòng:

```html
<label for="ghi-chu">Ghi chú</label>
<textarea id="ghi-chu" name="ghi-chu" rows="3">Dòng một
Dòng hai</textarea>
```

Nội dung khởi tạo của `textarea` có thể giữ xuống dòng và dấu cách như một **giá trị nhập liệu**; nó không tuân theo quy tắc thu gọn văn bản hiển thị của đoạn `p`. Khi đặt nội dung ban đầu trong HTML, cũng nên nhớ quy tắc bỏ qua xuống dòng đầu tiên ngay sau thẻ mở `<textarea>`. Bản thân `textarea` là điều khiển biểu mẫu, không phải công cụ trình bày đoạn văn tĩnh.

## 5. Thuộc tính CSS `white-space`: kiểm soát cách hiển thị

Trong đa số đoạn văn, trình duyệt dùng `white-space: normal`: gộp nhiều khoảng trắng theo quy tắc CSS và tự ngắt dòng khi cần. Nếu nội dung yêu cầu khác, hãy chọn thuộc tính phù hợp:

| Giá trị | Dấu cách liên tiếp | Xuống dòng trong nguồn | Tự xuống dòng khi thiếu chỗ |
| --- | --- | --- | --- |
| `normal` | Thường thu gọn | Thường thu gọn thành khoảng cách | Có |
| `nowrap` | Thường thu gọn | Thường thu gọn | Không ngắt dòng mềm thông thường |
| `pre` | Giữ nguyên | Giữ nguyên | Không |
| `pre-wrap` | Giữ nguyên | Giữ nguyên | Có tại các cơ hội ngắt phù hợp |
| `pre-line` | Thường thu gọn | Giữ ngắt dòng | Có |
| `break-spaces` | Giữ nguyên, kể cả nhiều khoảng trắng ở cuối dòng | Giữ nguyên | Có quy tắc ngắt riêng tại khoảng trắng |

Các giá trị này quy định việc **trình bày**, không thay đổi chuỗi ký tự đã phân tích vào DOM. `nowrap` không phải giải pháp chung cho nội dung di động: một dòng dài có thể tràn khỏi vùng nhìn. Với chuỗi dài không có vị trí ngắt (như URL), `overflow-wrap: anywhere` là một lựa chọn hữu ích; chỉ áp dụng cho vùng nội dung cần ngắt chuỗi, tránh làm mã hoặc số hiệu mất khả năng đọc.

Ví dụ hoàn chỉnh để thử trên trình duyệt:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử nghiệm khoảng trắng trong HTML</title>
  <style>
    body {
      max-width: 42rem;
      margin: 1rem auto;
      padding: 0 1rem;
      font: 1rem/1.5 system-ui, sans-serif;
    }
    .demo {
      padding: 0.75rem;
      border: 1px solid #888;
      overflow-wrap: anywhere;
    }
    .normal { white-space: normal; }
    .pre-line { white-space: pre-line; }
    .pre-wrap { white-space: pre-wrap; }
  </style>
</head>
<body>
  <h1>So sánh cách hiển thị</h1>
  <h2>normal</h2>
  <p class="demo normal">Một    hai
Ba     bốn</p>

  <h2>pre-line</h2>
  <p class="demo pre-line">Một    hai
Ba     bốn</p>

  <h2>pre-wrap</h2>
  <p class="demo pre-wrap">Một    hai
Ba     bốn</p>
</body>
</html>
```

Quan sát kết quả: `normal` thường trình bày một dòng “Một hai Ba bốn” khi đủ chỗ; `pre-line` giữ ngắt dòng giữa “hai” và “Ba” nhưng gộp dấu cách; `pre-wrap` giữ cả ngắt dòng lẫn các dấu cách giữa từ. Khi thu hẹp cửa sổ, các dòng vẫn có thể được tự ngắt thêm theo bề rộng chứa.

Vì CSS có thể tải chậm hoặc thất bại, hãy viết HTML theo thứ tự đọc có nghĩa ngay từ đầu. Dùng CSS để làm đẹp hoặc điều chỉnh trình bày, không dùng CSS như cách duy nhất để diễn đạt đoạn văn, danh sách hoặc tiêu đề.

## 6. Ký tự đặc biệt và khoảng trắng không ngắt dòng

Trong nội dung HTML, dấu `<` có thể bắt đầu một thẻ, dấu `&` có thể bắt đầu một **character reference** (tham chiếu ký tự). Khi muốn hiển thị ký tự đặc biệt, có thể viết:

| Mã trong nguồn HTML | Ký tự hiển thị | Tình huống |
| --- | --- | --- |
| `&lt;` | `<` | Hiển thị dấu mở thẻ. |
| `&gt;` | `>` | Hiển thị dấu đóng thẻ. |
| `&amp;` | `&` | Hiển thị dấu `&` trong văn bản. |
| `&quot;` | `"` | Hiển thị dấu nháy kép. |
| `&nbsp;` | Khoảng trắng không ngắt dòng (U+00A0) | Giữ hai thành phần ngắn ở cùng một dòng. |
| `&shy;` | Dấu gạch nối mềm (soft hyphen) | Gợi ý vị trí có thể ngắt một từ dài; khi ngắt có thể hiển thị dấu gạch nối. |

Ví dụ:

```html
<p>Gõ &lt;p&gt; để bắt đầu một đoạn văn.</p>
<p>Khối lượng: 10&nbsp;kg.</p>
<p>Tên công cụ: HTML &amp; CSS.</p>
```

`&nbsp;` khác dấu cách thông thường ở điểm **không tạo cơ hội ngắt dòng tại vị trí đó** trong bố cục chữ thông thường. Nó hữu ích để giữ một cặp ngắn như “10 kg” đi cùng nhau, nhưng dùng nhiều `&nbsp;` liên tiếp để căn cột hoặc khóa cả câu trên một dòng có thể gây tràn ngang. Với bố cục cột, hãy dùng bảng, CSS Grid hoặc Flexbox theo ngữ nghĩa thích hợp.

Khi cần cho phép ngắt một chuỗi dài ở vị trí mong muốn mà không bắt buộc xuống dòng, có thể dùng phần tử `<wbr>`:

```html
<p>Phiên bản: phien-ban-rat-dai<wbr>-danh-cho-thiet-bi-di-dong</p>
```

`<wbr>` đánh dấu **cơ hội ngắt dòng**, không tự tạo dòng mới và không tự thêm dấu gạch nối. Nó cũng không thay thế việc xử lý URL dài bằng CSS hoặc chia nội dung thành các đơn vị dễ đọc.

## 7. Những trường hợp dễ gặp lỗi

### Lỗi 1: Dùng dấu cách để căn hàng

```html
<!-- Dễ sai vì khoảng trắng thường bị thu gọn -->
<p>Tên:         An</p>
<p>Tuổi:        20</p>
```

Nếu dữ liệu là cặp nhãn và giá trị, hãy dùng cấu trúc như `<dl>` hoặc bảng khi đó thực sự là dữ liệu dạng bảng; sau đó dùng CSS để căn chỉnh. Ví dụ:

```html
<dl class="thong-tin">
  <dt>Tên</dt><dd>An</dd>
  <dt>Tuổi</dt><dd>20</dd>
</dl>
```

```css
.thong-tin {
  display: grid;
  grid-template-columns: 5rem minmax(0, 1fr);
  gap: 0.5rem;
}
.thong-tin dt,
.thong-tin dd {
  margin: 0;
}
```

### Lỗi 2: Nghĩ xuống dòng trong tệp HTML sẽ xuống dòng trên trang

Hai câu trên hai dòng nguồn vẫn có thể được trình bày nối tiếp nếu nằm trong cùng `<p>`. Nếu là hai đoạn ý, viết hai `<p>`; nếu là hai dòng trong cùng một địa chỉ, cân nhắc `<br>`; nếu là văn bản định dạng sẵn, cân nhắc `<pre>` hoặc `white-space`.

### Lỗi 3: Dùng `<br><br><br>` để tạo khoảng cách

Cách này thêm các điểm ngắt không có ý nghĩa và phụ thuộc kích thước chữ. Dùng `margin-block`, `padding-block` hoặc `gap` trên phần tử chứa để kiểm soát khoảng cách trình bày.

### Lỗi 4: Bọc mã HTML thô trong `<pre>` và nghĩ rằng thẻ không được phân tích

`<pre>` chỉ ảnh hưởng đến ý nghĩa và trình bày văn bản định dạng sẵn; ký tự `<` trong mã HTML vẫn có thể được phân tích thành thẻ. Muốn **hiển thị** `<section>` dưới dạng mã, viết `&lt;section&gt;` như ở ví dụ `<pre><code>` phía trên.

### Lỗi 5: Không xét phần tử nội tuyến và thụt lề

```html
<p><a href="/bai-hoc">Bài học</a><a href="/bai-tap">Bài tập</a></p>
```

Hai nhãn liên kết có thể trông dính liền. Hãy dùng dấu cách, CSS `gap` trong một `nav` phù hợp, hoặc danh sách liên kết nếu chúng là một nhóm điều hướng. Chỉ thêm khoảng trắng vì thẩm mỹ nhưng không kiểm tra tên liên kết và vị trí focus có thể khiến người dùng bàn phím hoặc trình đọc màn hình gặp khó khăn.

## 8. Khả năng truy cập và trang vẫn hữu dụng khi tải lỗi

Người dùng có thể đổi kích thước chữ, phóng to trang hoặc sử dụng trình đọc màn hình. Vì thế, cách trình bày khoảng trắng phải phục vụ **cấu trúc nội dung**:

- Dùng `<p>`, tiêu đề, danh sách, `<blockquote>` và các phần tử có ngữ nghĩa để mô tả quan hệ nội dung; đừng phụ thuộc vào số dấu cách để tạo quan hệ đó.
- Chỉ dùng `<br>` khi điểm ngắt dòng có ý nghĩa trong cùng một đơn vị nội dung; cách trình đọc màn hình diễn đạt ngắt dòng có thể khác nhau, vì vậy đừng dùng `<br>` để thay thế danh sách hoặc đoạn văn.
- Đảm bảo văn bản dài có thể tự xuống dòng trên màn hình hẹp, nhất là khi tăng cỡ chữ. Thận trọng với `white-space: nowrap` và chuỗi `&nbsp;` kéo dài.
- Với mã hoặc dữ liệu định dạng sẵn phải cuộn ngang, bảo đảm phần tử cuộn vẫn dùng được bằng bàn phím và trên màn hình nhỏ; nếu có thể, cung cấp lựa chọn nội dung dễ đọc hơn.
- Trình duyệt có thể hiển thị HTML với stylesheet mặc định ngay cả khi tệp CSS tùy chỉnh chưa tải. Một tài liệu có cấu trúc ngữ nghĩa, thứ tự DOM hợp lý và văn bản có nghĩa vẫn truyền tải được thông tin trong điều kiện này.

Các thẻ `<p>`, `<br>`, `<pre>`, `<code>` và tham chiếu ký tự đều được xử lý trong quá trình phân tích HTML, độc lập với việc tải JavaScript. CSS điều chỉnh việc co khoảng trắng nhưng không thay thế phần nội dung đã có trong DOM.

## 9. Bài tập thực hành và tự đối chiếu

### Bài 1: Dự đoán kết quả hiển thị

Giả sử không có CSS tùy chỉnh và trình duyệt còn đủ chiều ngang:

```html
<p>A     B
C</p>

<p><strong>Web</strong><em>HTML</em></p>

<p>Dòng một<br>Dòng hai</p>
```

Hãy xác định: đoạn nào thu gọn dấu cách, đoạn nào có hai từ dính nhau, đoạn nào ngắt dòng bắt buộc. Sau đó sửa đoạn thứ hai để hai từ được ngăn cách bằng dấu cách hợp lý.

### Bài 2: Chọn cấu trúc đúng cho nội dung

Bạn cần trình bày hai đoạn mô tả khóa học, một danh sách ba mục tiêu và một ví dụ mã HTML có nhiều dòng. Hãy chọn các phần tử phù hợp để người đọc vẫn hiểu thứ tự thông tin nếu CSS chưa tải.

### Bài 3: Giữ xuống dòng nhưng không giữ nhiều dấu cách

Cho nội dung:

```html
<p class="loi-tho">Sáng     nay
Nắng    đẹp</p>
```

Hãy viết một quy tắc CSS để giữ điểm xuống dòng đã nhập trong nguồn, vẫn gộp dấu cách dư và cho phép tự ngắt dòng khi màn hình hẹp.

### Gợi ý đáp án

1. Với CSS thông thường, đoạn đầu thường hiển thị “A B C”; đoạn hai thành “WebHTML” vì không có khoảng trắng giữa hai phần tử nội tuyến; đoạn ba hiển thị hai dòng vì có `<br>`. Sửa thành `<strong>Web</strong> <em>HTML</em>`.
2. Dùng hai `<p>` cho hai đoạn, một `<ul>` chứa ba `<li>`, và `<pre><code>...</code></pre>` cho ví dụ mã (escape các dấu `<` và `>` trong mã). Nếu có tiêu đề phần, đặt tiêu đề theo cấp heading thích hợp.
3. Dùng `.loi-tho { white-space: pre-line; }`. Giá trị này giữ dấu xuống dòng, thu gọn nhiều dấu cách liên tiếp và vẫn cho phép ngắt dòng mềm khi cần.

## Tổng kết

**Mã nguồn HTML → DOM → bố cục CSS** là ba lớp cần phân biệt khi xử lý khoảng trắng. Dấu cách và xuống dòng giúp trình bày mã nguồn nhưng không mặc nhiên tạo khoảng trống hay ngắt dòng trên trang. Hãy dùng **phần tử HTML để biểu đạt ý nghĩa** và dùng **CSS để điều khiển cách hiển thị**. Khi cần giữ nguyên định dạng, chọn `<pre>` hoặc `white-space` phù hợp; khi cần ngắt dòng có nghĩa, cân nhắc `<br>`; khi cần đoạn mới, dùng `<p>`. Cách làm này giúp tài liệu rõ ràng, đáp ứng màn hình khác nhau và tiếp tục hữu ích khi quá trình tải tài nguyên gặp sự cố.
