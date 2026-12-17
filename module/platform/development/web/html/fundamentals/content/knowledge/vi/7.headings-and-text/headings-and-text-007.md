# `<sub>`, `<sup>` và biểu diễn chỉ số trong HTML

Trong một trang tài liệu học tập, bạn có thể cần viết công thức nước H₂O, biểu thức x², đơn vị m³ hoặc số tham chiếu đến chú thích ở cuối bài. Nếu gõ chữ số ngang hàng với chữ thường, người đọc dễ hiểu sai: `H2O` không thể hiện rõ số 2 là chỉ số dưới, còn `x2` không cho biết số 2 là số mũ. HTML cung cấp hai phần tử chuyên dùng cho những tình huống này: **`<sub>` (subscript, chỉ số dưới)** và **`<sup>` (superscript, chỉ số trên)**.

Bài học thuộc chương **Tiêu đề và văn bản** của module **WEB_HTML**. Mục tiêu là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, để trình duyệt tạo DOM phản ánh cấu trúc thực tế của nội dung. Bạn sẽ biết khi nào nên dùng hai phần tử này, cách phối hợp với văn bản và liên kết, cùng những giới hạn của chúng đối với công thức phức tạp.

## 1. Hiểu bản chất của chỉ số dưới và chỉ số trên

`<sub>` biểu diễn phần văn bản được quy ước là **chỉ số dưới**; `<sup>` biểu diễn phần văn bản được quy ước là **chỉ số trên**. Hai phần tử thuộc nhóm *phrasing content* và thường nằm ngay trong đoạn văn, heading hoặc các phần nội dung văn bản khác.

| Phần tử | Ý nghĩa | Ví dụ thường gặp | Cách đọc theo ngữ cảnh |
| --- | --- | --- | --- |
| `<sub>` | Chỉ số dưới (*subscript*) | H₂O, CO₂, aᵢ | Số lượng nguyên tử; vị trí phần tử của dãy; chỉ số biến. |
| `<sup>` | Chỉ số trên (*superscript*) | x², m³, dấu chú thích ¹ | Số mũ; đơn vị lũy thừa; ký hiệu tham chiếu. |

Ví dụ nguồn HTML:

```html
<p>Nước có công thức H<sub>2</sub>O.</p>
<p>Diện tích hình vuông cạnh a là a<sup>2</sup>.</p>
```

Trình duyệt thường thể hiện số `2` nhỏ hơn và thấp hơn hoặc cao hơn đường cơ sở của văn bản. Tuy nhiên, **ý nghĩa của phần tử không chỉ là giảm cỡ chữ hay thay đổi vị trí**: nó đánh dấu ký hiệu có vai trò chỉ số trong nội dung.

Một cách nhìn khác:

```text
H₂O: số 2 thuộc công thức hóa học và là chỉ số dưới.
x²: số 2 là số mũ của x và là chỉ số trên.
```

Vì vậy, không dùng `<sub>` hoặc `<sup>` chỉ để khiến văn bản trông nhỏ hơn, trang trí đường viền hoặc căn chỉnh phần tử.

## 2. Cú pháp cơ bản và tài liệu HTML hoàn chỉnh

Cả `<sub>` và `<sup>` đều có thẻ mở và thẻ đóng. Phần cần chuyển thành chỉ số nằm **giữa hai thẻ**, còn các ký tự bình thường ở ngoài:

```html
<sub>Nội dung chỉ số dưới</sub>
<sup>Nội dung chỉ số trên</sup>
```

Ví dụ trang HTML nhỏ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chỉ số trong công thức | Học HTML</title>
</head>
<body>
  <main>
    <h1>Công thức quen thuộc</h1>

    <p>Phân tử nước: H<sub>2</sub>O.</p>
    <p>Khí carbon dioxide: CO<sub>2</sub>.</p>
    <p>Bình phương của x: x<sup>2</sup>.</p>
    <p>Thể tích: 5 m<sup>3</sup>.</p>
  </main>
</body>
</html>
```

Điểm cần quan sát:

- `<sub>2</sub>` chỉ ôm số `2` trong `H2O` hoặc `CO2`; chữ H, O và C vẫn thuộc dòng văn bản thông thường.
- `<sup>2</sup>` chỉ ôm số mũ trong `x2` hoặc `m2`; các ký tự khác vẫn bình thường.
- Hai phần tử không tạo đoạn mới và không đóng vai trò thay thế `<p>`, `<h1>` hay các cấu trúc nội dung khác.
- Khi HTML được phân tích, DOM có các **phần tử `sub` hoặc `sup` thật**, có thể kiểm tra trong tab Elements của Developer Tools.

Nếu quên thẻ đóng, phần văn bản theo sau có thể tiếp tục bị hiểu là thuộc chỉ số hoặc cấu trúc DOM có thể không như mong đợi:

```html
<!-- Không đúng với ý định: chưa đóng sub trước chữ O -->
<p>H<sub>2O</p>

<!-- Đúng -->
<p>H<sub>2</sub>O</p>
```

Người đọc nhìn thấy kết quả được render, nhưng người viết phải kiểm tra cả cấu trúc HTML để bảo đảm ý nghĩa không thay đổi do trình duyệt tự sửa lỗi cú pháp.

## 3. Chỉ số dưới trong công thức hóa học

Trong hóa học, **số lượng nguyên tử trong một phân tử hoặc nhóm nguyên tử** thường viết dưới đường cơ sở.

| Công thức muốn thể hiện | HTML | Nội dung biểu diễn |
| --- | --- | --- |
| H₂O | `H<sub>2</sub>O` | Hai nguyên tử hydro và một nguyên tử oxy. |
| CO₂ | `CO<sub>2</sub>` | Một nguyên tử carbon và hai nguyên tử oxy. |
| H₂SO₄ | `H<sub>2</sub>SO<sub>4</sub>` | Hai H, một S và bốn O. |
| C₆H₁₂O₆ | `C<sub>6</sub>H<sub>12</sub>O<sub>6</sub>` | Công thức phân tử glucose. |

Ví dụ trong ngữ cảnh văn bản:

```html
<section aria-labelledby="hoa-hoc">
  <h2 id="hoa-hoc">Ví dụ công thức hóa học</h2>
  <p>
    Quá trình quang hợp sử dụng CO<sub>2</sub> và H<sub>2</sub>O
    để tạo ra chất hữu cơ.
  </p>
  <p>
    Công thức phân tử của glucose là
    C<sub>6</sub>H<sub>12</sub>O<sub>6</sub>.
  </p>
</section>
```

Lưu ý **không đặt mọi chữ số sau nguyên tố thành chỉ số theo thói quen**: vị trí chỉ số phụ thuộc ký pháp hóa học. Chẳng hạn, điện tích của ion lại thường được viết ở vị trí chỉ số trên, như phần tiếp theo.

### Kết hợp chỉ số dưới và chỉ số trên

Một công thức có thể cần cả số nguyên tử và điện tích:

```html
<p>Ion natri: Na<sup>+</sup>.</p>
<p>Ion canxi: Ca<sup>2+</sup>.</p>
<p>Ion sulfate: SO<sub>4</sub><sup>2−</sup>.</p>
```

Ở `SO<sub>4</sub><sup>2−</sup>`, `4` là chỉ số dưới chỉ số lượng oxy, còn `2−` là điện tích ở chỉ số trên. Hai phần tử **đứng cạnh nhau**, không nhất thiết lồng vào nhau. Dấu trừ `−` ở đây là ký tự toán học; có thể nhập trực tiếp trong tài liệu UTF-8.

Đối với những cách viết phức tạp cần đặt nhiều chỉ số ở cả bên trái và bên phải ký hiệu nguyên tố, chỉ dùng `<sub>`/`<sup>` có thể không biểu diễn đủ bố cục và quan hệ toán học. Khi đó nên xem xét cách trình bày công thức chuyên dụng, ví dụ MathML, kèm cách diễn giải bằng văn bản.

## 4. Chỉ số trên trong toán học và đơn vị

Trong toán học, `<sup>` thường dùng cho số mũ hoặc lũy thừa đơn giản.

```html
<p>x<sup>2</sup> + y<sup>2</sup> = z<sup>2</sup></p>
<p>2<sup>3</sup> = 8.</p>
<p>Một hình lập phương cạnh 2 m có thể tích 8 m<sup>3</sup>.</p>
```

Giải thích:

- `x<sup>2</sup>` biểu diễn x bình phương.
- `2<sup>3</sup>` biểu diễn 2 mũ 3.
- `m<sup>3</sup>` biểu diễn mét khối khi viết đơn vị thể tích.

`<sub>` cũng xuất hiện trong ký hiệu toán học. Chẳng hạn chỉ số của một phần tử dãy:

```html
<p>Số hạng thứ n được ký hiệu là a<sub>n</sub>.</p>
<p>Phần tử thứ i của dãy là x<sub>i</sub>.</p>
<p>Bình phương phần tử thứ i: x<sub>i</sub><sup>2</sup>.</p>
```

Ở biểu thức `x<sub>i</sub><sup>2</sup>`, chỉ số `i` và số mũ `2` cùng bổ nghĩa cho ký hiệu `x`. Trình duyệt sẽ đặt chúng theo quy tắc trình bày mặc định của HTML; **không bảo đảm đạt bố cục chuyên biệt như hệ thống dàn công thức toán học**.

Một số ký pháp khác:

```html
<p>Logarit cơ số 2 của 8: log<sub>2</sub>(8) = 3.</p>
<p>Diện tích được đo bằng m<sup>2</sup>.</p>
```

Những ví dụ này phù hợp với **ký hiệu đơn giản, dùng ngay trong câu văn**. Khi cần phân số, căn, tổng có nhiều giới hạn, ma trận hoặc biểu thức nhiều tầng, việc nối các thẻ `<sub>`/`<sup>` sẽ khiến cấu trúc khó hiểu và bố cục khó kiểm soát.

### Khi nào cần MathML?

Ví dụ một tổng có giới hạn từ `i = 1` đến `n` là biểu thức cấu trúc phức tạp. HTML `<sub>`/`<sup>` không mô tả đầy đủ quan hệ giữa toán tử tổng, giới hạn dưới, giới hạn trên và toán hạng.

Có thể dùng **MathML** để biểu diễn cấu trúc toán học:

```html
<math xmlns="http://www.w3.org/1998/Math/MathML">
  <msubsup>
    <mo>∑</mo>
    <mrow><mi>i</mi><mo>=</mo><mn>1</mn></mrow>
    <mi>n</mi>
  </msubsup>
  <msub>
    <mi>a</mi>
    <mi>i</mi>
  </msub>
</math>
```

MathML có phần tử chuyên biểu diễn ký hiệu và quan hệ toán học, giúp trình duyệt và công nghệ hỗ trợ có thêm thông tin cấu trúc. Với công thức học thuật lớn, nên kiểm tra hỗ trợ thực tế trong các trình duyệt, trình đọc màn hình và quy trình xuất bản mà ứng dụng sử dụng.

Không nhất thiết phải dùng MathML cho mọi `x<sup>2</sup>`; hãy chọn cấu trúc tương xứng với độ phức tạp.

## 5. Chỉ số trên trong chú thích cuối trang

Dấu chú thích thường là một chữ số nhỏ nằm cao hơn dòng văn bản. `<sup>` phù hợp để thể hiện **dấu gọi chú thích** (*footnote callout*). Nhưng chỉ số trên chỉ là một phần: người dùng còn cần **liên kết đến nội dung chú thích và cách quay lại**.

Ví dụ hoàn chỉnh:

```html
<article>
  <h1>Ghi chú về cấu trúc HTML</h1>

  <p>
    Các phần tử HTML mang ý nghĩa riêng
    <sup>
      <a href="#chu-thich-1"
         id="tham-chieu-1"
         aria-label="Xem chú thích 1">1</a>
    </sup>
    và được trình duyệt phân tích thành DOM.
  </p>

  <section aria-labelledby="tieu-de-chu-thich">
    <h2 id="tieu-de-chu-thich">Chú thích</h2>
    <ol>
      <li id="chu-thich-1">
        DOM là mô hình đối tượng tài liệu dùng để biểu diễn cấu trúc trang.
        <a href="#tham-chieu-1">Quay lại vị trí tham chiếu 1</a>
      </li>
    </ol>
  </section>
</article>
```

Trong ví dụ:

- `<sup>` làm dấu `1` xuất hiện như chỉ số trên, đúng quy ước chú thích.
- `<a href="#chu-thich-1">` cho phép người dùng chuột, bàn phím hoặc công nghệ hỗ trợ tới phần chú thích tương ứng.
- Thuộc tính `aria-label` cung cấp tên liên kết rõ hơn so với chỉ đọc “1”; cần đặt nhãn ngắn gọn, đúng mục đích.
- `<ol>` và `<li>` biểu diễn danh sách chú thích có thứ tự, còn đường dẫn “Quay lại” giúp trở về vị trí cũ.

Dấu chú thích không buộc phải dùng `<sup>` nếu thiết kế khác vẫn rõ nghĩa, nhưng khi đã dùng hình thức số mũ thì `<sup>` thể hiện đúng quy ước hơn một `<span>` chỉ có CSS. Đừng chỉ hiển thị một con số nhỏ mà không có nội dung chú thích hoặc liên kết thích hợp.

## 6. Khác biệt giữa ý nghĩa HTML và kiểu trình bày bằng CSS

Có thể tạo hiệu ứng “chữ nhỏ và lệch lên” bằng CSS:

```html
<span class="chi-so-tren">2</span>
```

```css
.chi-so-tren {
  font-size: 0.75em;
  vertical-align: super;
}
```

Tuy nhiên, phần tử `<span>` **không tự nói rằng ký tự 2 là số mũ**. Lớp CSS chỉ có tác dụng trình bày. Nếu số `2` thực sự là số mũ, nên viết:

```html
<p>Diện tích: a<sup>2</sup>.</p>
```

Trình duyệt đã có kiểu mặc định cho `<sub>` và `<sup>`, vì vậy thông thường không cần CSS riêng để đạt bố cục cơ bản. Nếu điều chỉnh kiểu, hãy giữ rõ quan hệ giữa chỉ số và ký hiệu gốc, đồng thời kiểm tra khi phóng to trang, thay phông chữ hoặc dùng màn hình nhỏ.

Có thể tinh chỉnh cỡ chữ theo hệ thống giao diện mà vẫn giữ phần tử mang ý nghĩa:

```html
<p class="cong-thuc">H<sub>2</sub>O và x<sup>2</sup>.</p>
```

```css
.cong-thuc sub,
.cong-thuc sup {
  font-size: 0.8em;
}
```

Đây chỉ là ví dụ tinh chỉnh hình thức. Hãy kiểm tra trong trình duyệt trước khi áp dụng, vì việc thay cỡ chữ hoặc line-height thiếu kiểm soát có thể làm các dòng chữ chồng lên nhau.

### Không dùng `<sub>`/`<sup>` làm công cụ căn bố cục

Các trường hợp sau **không phù hợp** với ý nghĩa chỉ số:

- Đẩy giá, lời giải thích hoặc biểu tượng trang trí lên cao.
- Tạo chú thích nhỏ dưới ảnh nhưng không có quan hệ “chỉ số dưới”.
- Làm một đoạn văn nhỏ đi chỉ để tiết kiệm diện tích.
- Thay heading hoặc nhãn biểu mẫu bằng chữ nhỏ nâng/hạ dòng.

Với các nhu cầu đó, hãy dùng phần tử HTML phù hợp ý nghĩa nội dung và CSS cho cách trình bày.

## 7. Chỉ số và khả năng tiếp cận

**HTML ngữ nghĩa giúp mô tả vai trò ký hiệu**, nhưng không bảo đảm mọi trình đọc màn hình sẽ tự động phát âm chỉ số dưới hoặc chỉ số trên theo đúng cách con người suy luận. Cách công nghệ hỗ trợ thông báo phụ thuộc trình duyệt, thiết lập, ngôn ngữ, chế độ đọc và phần mềm được dùng.

Ví dụ:

```html
<p>H<sub>2</sub>O là công thức phân tử nước.</p>
<p>Biểu thức x<sup>2</sup> có nghĩa là x bình phương.</p>
```

Phần diễn giải bằng chữ (“công thức phân tử nước”, “x bình phương”) giúp người học hiểu ngay cả khi trình đọc màn hình chỉ thông báo chuỗi ký tự hoặc bỏ qua khác biệt vị trí.

Khi viết tài liệu dễ tiếp cận:

1. **Giữ cách viết có ngữ nghĩa:** sử dụng `<sub>` cho chỉ số dưới và `<sup>` cho chỉ số trên có thực, thay vì chỉ thay đổi CSS.
2. **Giải thích ký hiệu khi cần:** đặc biệt với các công thức ít phổ biến, nên giới thiệu biến, chỉ số và đơn vị trong văn bản.
3. **Đặt chú thích có thể thao tác:** dùng liên kết thật, tên liên kết rõ ràng, đích có `id` hợp lệ và đường quay lại khi phù hợp.
4. **Không phụ thuộc riêng vào vị trí trực quan:** người dùng nghe nội dung có thể không phân biệt “ở trên” hay “ở dưới” nếu ngữ cảnh không rõ.
5. **Dùng cấu trúc toán chuyên dụng với công thức phức tạp:** cân nhắc MathML và kiểm thử với các công nghệ hỗ trợ thực tế.

Tránh dùng `aria-label` hoặc các thuộc tính ARIA một cách tràn lan trên mọi công thức chỉ để cưỡng ép cách phát âm. Với công thức đơn giản, văn bản giải nghĩa ngay bên cạnh thường rõ ràng và tương thích hơn. Nếu bắt buộc tạo cách đọc tùy biến, phải kiểm tra kết quả thực tế để tránh nội dung bị đọc lặp hoặc bị ẩn không chủ đích.

## 8. Khi nào dùng ký tự Unicode thay vì thẻ HTML?

Unicode có sẵn một số ký tự chỉ số, ví dụ `₂`, `²` và `³`. Vì vậy, cả hai cách sau đều có thể tạo kết quả nhìn gần giống nhau:

```html
<p>H₂O và x².</p>
<p>H<sub>2</sub>O và x<sup>2</sup>.</p>
```

Tuy nhiên, chúng **không giống nhau về cấu trúc**:

| Cách viết | Đặc điểm | Cân nhắc |
| --- | --- | --- |
| Ký tự Unicode `₂`, `²` | Ký tự là một phần của nút văn bản. | Thuận tiện cho nội dung ngắn, sao chép nguyên dạng; bộ ký tự chỉ số không đủ cho mọi chữ và ký hiệu. |
| `<sub>`, `<sup>` | Tạo phần tử HTML phân biệt vai trò chỉ số. | Rõ cấu trúc hơn khi tác giả đang biểu diễn số dưới/số trên; hỗ trợ định dạng và duyệt DOM. |

Ví dụ, Unicode có ký tự `²` nhưng không phải mọi ký hiệu toán học đều có một phiên bản chỉ số Unicode riêng. Khi biểu diễn một chỉ số gồm nhiều ký tự, HTML thường dễ duy trì hơn:

```html
<p>a<sub>n+1</sub> phụ thuộc vào a<sub>n</sub>.</p>
<p>x<sup>n+1</sup> là một lũy thừa có số mũ n + 1.</p>
```

Chú ý `<sub>n+1</sub>` và `<sup>n+1</sup>` chỉ đặt cả chuỗi ở vị trí dưới/trên; chúng không tự tạo cấu trúc biểu thức toán học phân tầng. Hãy chọn MathML khi cần biểu diễn quan hệ toán học chi tiết.

Không nên thay tất cả Unicode chỉ số đã có trong nội dung bằng HTML một cách máy móc. Mục tiêu là **đúng ý nghĩa, dễ đọc và dễ bảo trì**.

## 9. Ảnh hưởng đến DOM và tính ổn định khi tải trang

`<sub>` và `<sup>` là phần tử HTML chuẩn, không cần JavaScript để hiển thị. Trình duyệt tạo DOM từ mã HTML và áp dụng kiểu mặc định khi phân tích nội dung:

```html
<p id="vi-du">H<sub>2</sub>O và x<sup>2</sup></p>
```

Trong Console:

```javascript
const paragraph = document.querySelector("#vi-du");

paragraph.textContent;
// "H2O và x2"

paragraph.querySelector("sub").textContent;
// "2"

paragraph.querySelector("sup").textContent;
// "2"
```

`textContent` nối văn bản theo thứ tự và **không thêm dấu vị trí chỉ số vào chuỗi**. Đây là lý do không nên đánh giá tính rõ nghĩa của công thức chỉ bằng cách lấy `textContent`. Muốn xem quan hệ chỉ số, hãy xem DOM hoặc dùng một cấu trúc toán có ngữ nghĩa phong phú hơn.

Ví dụ thêm công thức động bằng DOM API:

```html
<p id="cong-thuc"></p>
<script>
  const p = document.querySelector("#cong-thuc");
  p.append("CO");

  const subscript = document.createElement("sub");
  subscript.textContent = "2";
  p.append(subscript, " là carbon dioxide.");
</script>
```

JavaScript ở đây tạo nút `<sub>` thực và đặt nội dung bằng `textContent`. Nếu dữ liệu do người dùng nhập chỉ là văn bản, không chèn thẳng dữ liệu đó bằng `innerHTML` vì có thể bị trình duyệt phân tích thành markup ngoài ý muốn.

Với nội dung chính của bài học, **ưu tiên khai báo công thức trực tiếp trong HTML khi có thể**: người dùng vẫn đọc được tài liệu khi JavaScript tải chậm hoặc lỗi. Nếu công thức quan trọng được tạo từ script, cần bảo đảm trang có nội dung dự phòng phù hợp và kiểm tra hành vi khi script không chạy. CSS bị mất có thể khiến cách trình bày khác đi, nhưng cấu trúc `sub`/`sup` trong DOM vẫn còn.

## 10. So sánh với những phần tử văn bản khác

| Thành phần | Mục đích chính | Có thay thế `<sub>`/`<sup>` không? |
| --- | --- | --- |
| `<small>` | Chú thích phụ hoặc thông tin bổ trợ dạng chữ nhỏ. | Không: chữ nhỏ không đồng nghĩa chỉ số. |
| `<em>` | Nhấn mạnh về mặt ngữ nghĩa. | Không: nhấn mạnh khác số mũ/chỉ số. |
| `<strong>` | Độ quan trọng, tính nghiêm trọng hoặc mức khẩn cấp. | Không. |
| `<code>` | Một đoạn mã máy tính trong văn bản. | Không; có thể dùng cùng `sub`/`sup` trong giải thích khi phù hợp. |
| `<var>` | Tên biến trong biểu thức toán hoặc chương trình. | Có thể kết hợp; không thay thế vai trò chỉ số. |
| `<span>` | Nhóm nội dung chung, không có ý nghĩa ngữ nghĩa riêng. | Không; chỉ styling bằng CSS chưa diễn đạt chỉ số. |

Ví dụ kết hợp tên biến với chỉ số:

```html
<p>Phần tử thứ i: <var>a</var><sub>i</sub>.</p>
<p>Bình phương của biến x: <var>x</var><sup>2</sup>.</p>
```

`<var>` đánh dấu ký hiệu là biến; `<sub>`/`<sup>` đánh dấu vai trò của ký tự chỉ số. Mỗi phần tử có mục đích riêng.

## 11. Những lỗi thường gặp

| Lỗi | Vì sao chưa đúng | Cách xử lý |
| --- | --- | --- |
| Viết `H<sub>2O</sub>` | Chữ O bị đưa xuống cùng vị trí với số 2. | Đóng `</sub>` ngay sau số: `H<sub>2</sub>O`. |
| Viết `x<sub>2</sub>` để thể hiện “x bình phương” | Số 2 bị đánh dấu là chỉ số dưới, không phải số mũ. | Viết `x<sup>2</sup>`. |
| Viết `CO<sup>2</sup>` cho carbon dioxide | Số lượng nguyên tử bị đặt ở chỉ số trên. | Viết `CO<sub>2</sub>`. |
| Dùng `<small>2</small>` thay số mũ | Giảm cỡ chữ không thể hiện vai trò số mũ. | Dùng `<sup>2</sup>`. |
| Dùng `<sup>` để đẩy nhãn lên cao | Sai ý nghĩa nội dung. | Dùng phần tử đúng vai trò và CSS để bố cục. |
| Tạo dấu chú thích `<sup>1</sup>` nhưng không có đích liên kết | Người dùng không biết xem nội dung chú thích ở đâu. | Thêm liên kết tới chú thích có `id` rõ ràng. |
| Dùng chuỗi dài chỉ gồm nhiều `sub`/`sup` cho công thức phức tạp | Khó đọc, khó diễn đạt quan hệ toán học và khó tiếp cận. | Dùng MathML hoặc định dạng công thức phù hợp, kèm giải thích. |

## 12. Bài thực hành

Bạn đang soạn một trang học tập HTML. Hãy hoàn thành các yêu cầu mà **không dùng CSS để giả lập chỉ số**.

**Bài A — Hóa học:** Viết đoạn văn “Axit sulfuric có công thức H₂SO₄”, trong đó 2 và 4 là chỉ số dưới đúng vị trí.

**Bài B — Đơn vị:** Viết đoạn văn “Diện tích là 16 m², thể tích là 64 m³” với chỉ số trên được đánh dấu bằng HTML.

**Bài C — Biến có chỉ số và số mũ:** Biểu diễn `x` với chỉ số dưới `i` và số mũ `2` trong cùng một cụm; thêm câu giải thích bằng tiếng Việt.

**Bài D — Chú thích:** Tạo một đoạn văn có dấu chú thích số 1 là liên kết tới chú thích ở cuối `<article>`. Nội dung chú thích là “DOM là mô hình đối tượng tài liệu.” và có liên kết quay lại.

**Bài E — Tìm và sửa lỗi:** Đoạn sau sai ở những vị trí nào nếu mục đích là thể hiện công thức nước H₂O và x bình phương?

```html
<p>Nước: H<sup>2</sup>O. Bình phương: x<sub>2</sub>.</p>
```

Hãy tự viết đáp án trước khi xem phần đối chiếu.

### Đáp án tự đối chiếu

**Bài A:**

```html
<p>Axit sulfuric có công thức H<sub>2</sub>SO<sub>4</sub>.</p>
```

**Bài B:**

```html
<p>Diện tích là 16 m<sup>2</sup>, thể tích là 64 m<sup>3</sup>.</p>
```

**Bài C:**

```html
<p>
  x<sub>i</sub><sup>2</sup> là bình phương của phần tử
  thứ i trong dãy x.
</p>
```

**Bài D:**

```html
<article>
  <p>
    Trình duyệt tạo DOM khi phân tích HTML
    <sup><a id="goi-chu-thich-1"
            href="#chu-thich-1"
            aria-label="Đọc chú thích 1">1</a></sup>.
  </p>
  <h2>Chú thích</h2>
  <ol>
    <li id="chu-thich-1">
      DOM là mô hình đối tượng tài liệu.
      <a href="#goi-chu-thich-1">Quay lại chú thích 1</a>
    </li>
  </ol>
</article>
```

**Bài E:**

```html
<p>Nước: H<sub>2</sub>O. Bình phương: x<sup>2</sup>.</p>
```

Ở đoạn đề bài, `H<sup>2</sup>O` đặt sai vị trí của số lượng nguyên tử, còn `x<sub>2</sub>` biến số mũ thành chỉ số dưới. Hai thẻ cần đổi vai trò tương ứng.

## 13. Checklist khi dùng `<sub>` và `<sup>`

Trước khi hoàn tất trang, hãy tự kiểm tra:

1. Ký hiệu muốn biểu diễn thực sự là **chỉ số dưới hoặc chỉ số trên** theo quy ước nội dung chứ không chỉ là cách trang trí?
2. Thẻ mở và thẻ đóng có ôm **đúng phần ký hiệu**, không vô tình bao cả chữ hoặc dấu câu đứng cạnh?
3. Với công thức hóa học, số lượng nguyên tử đã dùng `<sub>` và điện tích đã dùng `<sup>` theo ký pháp phù hợp?
4. Với công thức toán học phức tạp, có cần MathML hoặc lời giải thích bổ sung để làm rõ quan hệ và cách đọc?
5. Dấu chú thích có liên kết bàn phím sử dụng được, nội dung chú thích thật và đường quay lại thuận tiện?
6. Nội dung có dễ hiểu khi công nghệ hỗ trợ không thông báo sự khác biệt giữa “cao” và “thấp” trong chữ không?
7. Khi CSS hoặc JavaScript không tải được, nội dung HTML chính có còn đọc được và đúng thứ tự không?
8. Khi kiểm tra DOM, bạn đã phân biệt **cấu trúc phần tử** với chuỗi văn bản trả về từ `textContent` chưa?

**Ghi nhớ:** `<sub>` đánh dấu chỉ số dưới, `<sup>` đánh dấu chỉ số trên. Chúng thích hợp cho công thức và ký hiệu ngắn nằm trong câu văn, đồng thời có thể dùng `<sup>` cho dấu gọi chú thích. Dùng đúng phần tử giúp HTML thể hiện vai trò của nội dung; với biểu thức phức tạp hoặc nhu cầu tiếp cận cao, hãy bổ sung cách diễn giải rõ ràng và chọn cấu trúc chuyên dụng khi cần.
