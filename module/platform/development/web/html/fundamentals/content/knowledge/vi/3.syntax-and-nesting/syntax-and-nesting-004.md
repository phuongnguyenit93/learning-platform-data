# Mã ký tự, ký tự đặc biệt và escape trong văn bản, thuộc tính

Khi viết HTML, cùng một ký tự có thể mang hai vai trò: **nội dung người dùng cần đọc** hoặc **dấu hiệu cú pháp để trình duyệt phân tích tài liệu**. Ví dụ, dấu `<` có thể mở đầu một thẻ; dấu `&` có thể bắt đầu một tham chiếu ký tự; dấu `"` có thể kết thúc giá trị thuộc tính được bao bằng dấu nháy kép. Nếu đặt chúng sai chỗ, văn bản dự định hiển thị có thể bị trình duyệt hiểu thành mã HTML.

Trong module **WEB_HTML**, hiểu mã ký tự và cách escape là nền tảng để tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, với nội dung và thuộc tính được trình duyệt phân tích thành DOM chính xác. Kiến thức này đặc biệt hữu ích khi trang có đường dẫn chứa tham số, dữ liệu do người dùng nhập, liên kết, hình ảnh hoặc biểu mẫu.

Sau bài học, bạn có thể:

- Phân biệt **Unicode**, **UTF-8** và **tham chiếu ký tự HTML**.
- Xác định ký tự nào cần escape trong **văn bản** và **thuộc tính**.
- Viết đúng tham chiếu ký tự có tên, dạng thập phân và thập lục phân.
- Phân biệt escape HTML với mã hóa URL và cách đặt nội dung bằng DOM API.
- Kiểm tra kết quả hiển thị và DOM khi có dấu `&`, `<`, `>` hoặc dấu nháy.

## 1. Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Ký tự Unicode** | Ký tự trừu tượng có mã điểm (code point), có thể biểu diễn chữ cái, dấu, biểu tượng. | Chữ `ế`, ký tự `©`, ký tự `<`. |
| **Mã hóa ký tự (character encoding)** | Quy tắc biến ký tự thành các byte để lưu và truyền. Với HTML hiện đại, thường sử dụng UTF-8. | Lưu trực tiếp `Tiếng Việt` trong tệp UTF-8. |
| **Tham chiếu ký tự HTML (character reference)** | Cách viết trong cú pháp HTML để trình phân tích cú pháp tạo ra một ký tự tương ứng. | `&lt;` đại diện cho ký tự `<`. |

**UTF-8 và escape HTML giải quyết hai vấn đề khác nhau.** UTF-8 giúp lưu/truyền chữ có dấu và ký tự Unicode. Escape HTML giúp phân biệt dữ liệu với dấu hiệu cú pháp trong văn bản nguồn HTML.

Ví dụ, cả hai đoạn sau có thể hiển thị ký tự ©:

```html
<p>Bản quyền © 2026.</p>
<p>Bản quyền &copy; 2026.</p>
```

Nếu tệp được lưu với UTF-8 và được trình duyệt giải mã đúng, cách viết trực tiếp `©` hoàn toàn hợp lệ. Không cần chuyển mọi ký tự tiếng Việt sang tham chiếu HTML.

### Khai báo UTF-8

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ký tự đặc biệt trong HTML</title>
</head>
<body>
  <main>
    <h1>Tiếng Việt và ký tự ©</h1>
  </main>
</body>
</html>
```

Hãy lưu tệp bằng UTF-8 và đặt `<meta charset="utf-8">` ở gần đầu phần `<head>` để trình duyệt sớm xác định cách giải mã. Khi máy chủ gửi thông tin mã hóa qua HTTP, thông tin đó cũng phải nhất quán. Nếu tài liệu xuất hiện chữ lỗi như “Tiáº¿ng Viá»‡t”, hãy kiểm tra **mã hóa byte và khai báo charset**, không coi đó là lỗi thiếu `&amp;` hoặc `&lt;`.

## 2. Ký tự có ý nghĩa cú pháp trong HTML

Trong nội dung HTML, một số ký tự có ý nghĩa đặc biệt tùy **ngữ cảnh**.

| Ký tự | Trong văn bản của phần tử | Trong giá trị thuộc tính |
| --- | --- | --- |
| `&` | Dùng để bắt đầu tham chiếu ký tự; nên viết `&amp;` khi muốn hiện ký tự `&`. | Tương tự: viết `&amp;` cho dấu `&` thuộc dữ liệu. |
| `<` | Có thể bắt đầu thẻ, chú thích hoặc cấu trúc đánh dấu; viết `&lt;` khi muốn hiển thị. | Trong thuộc tính có nháy, nên viết `&lt;` để tránh cú pháp mơ hồ và giữ mã nguồn rõ ràng. |
| `>` | Thường có thể xuất hiện trực tiếp trong văn bản; viết `&gt;` nếu muốn diễn đạt rõ một dấu so sánh. | Trong thuộc tính có nháy thường được phép, có thể viết `&gt;` để nhất quán. |
| `"` | Là ký tự thông thường trong văn bản. | **Phải escape** nếu giá trị thuộc tính được bao bằng nháy kép. |
| `'` | Là ký tự thông thường trong văn bản. | **Phải escape** nếu giá trị thuộc tính được bao bằng nháy đơn. |

Quy tắc dễ nhớ: **ở văn bản, chú ý nhất đến `&` và `<`; ở thuộc tính, ngoài `&` còn phải chú ý dấu nháy đang dùng để bao giá trị.**

Ví dụ muốn trình duyệt hiển thị:

> Điều kiện: 3 < 5 & 8 > 2. Thẻ \<strong\> dùng để nhấn mạnh.

Nguồn HTML phù hợp là:

```html
<p>Điều kiện: 3 &lt; 5 &amp; 8 &gt; 2.</p>
<p>Thẻ &lt;strong&gt; dùng để nhấn mạnh.</p>
```

Ở dòng thứ hai, nếu viết `<strong>` trực tiếp, trình duyệt sẽ xem đó là **thẻ mở**, không phải chuỗi ký tự cần giải thích trong bài học.

Không phải mọi dấu `>` hoặc dấu nháy trong văn bản đều bắt buộc phải escape. Cần xác định chính xác vị trí của ký tự thay vì thay thế mọi ký tự đặc biệt một cách máy móc.

## 3. Cú pháp tham chiếu ký tự HTML

HTML hỗ trợ ba cách viết thông dụng:

| Dạng | Cú pháp | Ví dụ và kết quả |
| --- | --- | --- |
| **Có tên** | `&ten;` | `&amp;` → `&`, `&lt;` → `<` |
| **Số thập phân** | `&#so;` | `&#60;` → `<`, `&#169;` → `©` |
| **Số thập lục phân** | `&#xsoHex;` | `&#x3C;` → `<`, `&#xA9;` → `©` |

Phần `so` là mã điểm Unicode viết bằng chữ số thập phân; `soHex` là mã điểm Unicode viết bằng chữ số thập lục phân. Chữ `x` có thể viết hoa thành `X`. Nên kết thúc mỗi tham chiếu bằng dấu chấm phẩy `;`.

Các tham chiếu phổ biến:

| Mã nguồn HTML | Ký tự hiển thị | Khi nào cần? |
| --- | --- | --- |
| `&amp;` | `&` | Văn bản `A & B` hoặc dấu phân cách tham số trong URL viết trong HTML. |
| `&lt;` | `<` | Hiển thị tên thẻ, toán tử nhỏ hơn. |
| `&gt;` | `>` | Hiển thị toán tử lớn hơn hoặc ví dụ mã đánh dấu. |
| `&quot;` | `"` | Nháy kép bên trong giá trị thuộc tính bao bằng nháy kép. |
| `&#39;` hoặc `&apos;` | `'` | Nháy đơn bên trong giá trị thuộc tính bao bằng nháy đơn. |
| `&nbsp;` | Khoảng trắng không ngắt dòng | Chỉ dùng khi muốn ngăn xuống dòng tại vị trí đó. |
| `&copy;` | `©` | Ký hiệu bản quyền nếu chọn cách viết bằng tên. |

`&apos;` hợp lệ trong HTML hiện đại; `&#39;` là dạng số được hỗ trợ rộng rãi. Những tham chiếu không có tên tương ứng vẫn có thể viết bằng mã điểm số nếu mã điểm hợp lệ.

**Luôn viết dấu `;` ở cuối.** Trình phân tích HTML có các quy tắc tương thích lịch sử cho một số tên thiếu dấu chấm phẩy, nhưng cách hiểu còn tùy ngữ cảnh, đặc biệt trong thuộc tính. Viết đúng `&amp;` an toàn và dễ đọc hơn `&amp`.

### Muốn hiển thị chính chuỗi `&lt;` thì sao?

Nếu muốn người đọc thấy bốn ký tự `&lt;` thay vì dấu `<`, phải escape ký tự `&` đứng đầu:

```html
<p>Viết &amp;lt; để biểu diễn dấu nhỏ hơn.</p>
```

Kết quả hiển thị: “Viết &lt; để biểu diễn dấu nhỏ hơn.”

Đây cũng là lý do **escape hai lần** có thể gây lỗi: văn bản vốn đã chứa `&lt;` bị đổi thành `&amp;lt;` thì người đọc sẽ thấy mã thay vì dấu `<` mong đợi.

## 4. Escape trong nút văn bản

**Nút văn bản** là nội dung nằm giữa các thẻ, chẳng hạn giữa `<p>` và `</p>`. Ví dụ:

```html
<p>HTML &amp; CSS: 2 &lt; 3, còn 5 &gt; 4.</p>
<p>Muốn viết ví dụ thẻ: &lt;em&gt;nhấn mạnh&lt;/em&gt;.</p>
```

Kết quả người dùng đọc:

- HTML & CSS: 2 < 3, còn 5 > 4.
- Muốn viết ví dụ thẻ: \<em\>nhấn mạnh\</em\>.

So sánh với đoạn sau:

```html
<p>Đây là <em>nội dung được nhấn mạnh</em>.</p>
```

Trong đoạn này, `<em>` và `</em>` là **markup có chủ đích**, nên giữ nguyên dấu `<` và `>`. Chỉ escape khi ký tự/thẻ là **dữ liệu cần hiển thị**, không phải phần tử HTML muốn trình duyệt tạo ra.

### Khoảng trắng không ngắt dòng

`&nbsp;` tạo ra khoảng trắng không ngắt dòng, khác dấu cách thông thường ở chỗ trình duyệt thường không ngắt dòng ngay tại đó:

```html
<p>Giá: 250&nbsp;000&nbsp;₫</p>
```

Chỉ dùng khi cần giữ các phần thông tin đi cùng nhau. Tránh dùng nhiều `&nbsp;` để căn lề hoặc tạo khoảng cách trình bày: dùng CSS cho bố cục, vì khoảng trắng cứng có thể gây tràn dòng trên màn hình nhỏ.

## 5. Escape trong giá trị thuộc tính

Thuộc tính cung cấp thông tin bổ sung cho phần tử, ví dụ `alt` cho hình ảnh, `value` cho biểu mẫu, `href` cho liên kết. Hãy **luôn bao giá trị thuộc tính bằng một cặp dấu nháy** để mã nguồn nhất quán và dễ kiểm soát.

### Thuộc tính bao bằng nháy kép

```html
<input
  type="text"
  name="chu-de"
  value="Tài liệu &quot;HTML &amp; CSS&quot;"
>
```

Giá trị mà DOM nhận được là: `Tài liệu "HTML & CSS"`.

Nếu viết nháy kép trực tiếp trong `value="..."`, trình duyệt có thể coi đó là **dấu kết thúc thuộc tính**, khiến phần ký tự tiếp theo bị diễn giải sai.

### Thuộc tính bao bằng nháy đơn

```html
<button type='button' title='Nhấn vào nút &#39;Lưu&#39; để tiếp tục'>
  Lưu
</button>
```

Trong trường hợp này, `&#39;` đại diện cho ký tự nháy đơn trong **giá trị**, còn cặp dấu `'` ngoài cùng vẫn là dấu phân cách thuộc tính. Nếu thay bằng `title="..."`, dấu nháy đơn bên trong có thể viết trực tiếp; dấu nháy kép bên trong khi đó mới cần escape.

### Thuộc tính chứa văn bản hỗ trợ tiếp cận

```html
<img
  src="/assets/so-do.png"
  alt="Sơ đồ phần A &amp; phần B"
>
```

Khi trình duyệt tạo DOM, giá trị của `alt` trở thành “Sơ đồ phần A & phần B”. Viết escape đúng giúp mô tả thay thế được đọc chính xác khi hình chưa tải hoặc khi người dùng dùng công nghệ hỗ trợ.

Không dùng giá trị không có dấu nháy cho văn bản chứa khoảng trắng hay ký tự đặc biệt:

```html
<!-- Sai ý định: thuộc tính value không còn chứa cả cụm từ -->
<input value=Tài liệu HTML>

<!-- Nên viết -->
<input value="Tài liệu HTML">
```

Dù HTML cho phép một số giá trị thuộc tính không có dấu nháy, thói quen đặt nháy cho mọi giá trị giúp giảm nhầm lẫn trong những trường hợp thực tế.

## 6. Đường dẫn và URL: hai bước khác nhau

Khi URL có tham số truy vấn, cần phân biệt:

1. **Mã hóa URL**: biểu diễn các ký tự thuộc **dữ liệu trong thành phần URL**. Ví dụ chuỗi tìm kiếm `HTML & CSS` trở thành `HTML%20%26%20CSS` khi dùng quy tắc mã hóa thành phần truy vấn.
2. **Escape HTML**: khi URL được viết bên trong **giá trị thuộc tính HTML**, dấu `&` dùng để phân cách các tham số trong chuỗi URL cần viết là `&amp;` ở mã nguồn HTML.

Ví dụ liên kết tìm kiếm có tham số `q=HTML & CSS` và `lang=vi`:

```html
<a href="/tim?q=HTML%20%26%20CSS&amp;lang=vi">
  Tìm tài liệu HTML &amp; CSS
</a>
```

Phân tích:

- `%20` trong giá trị tham số `q` đại diện cho khoảng trắng.
- `%26` trong giá trị tham số `q` đại diện cho ký tự `&` **thuộc nội dung cần tìm**.
- `&amp;` trong mã nguồn HTML đại diện cho dấu `&` **phân cách hai tham số** của URL.
- `&amp;` trong văn bản liên kết giúp hiện cụm “HTML & CSS”.

Khi trình duyệt phân tích thuộc tính, giá trị `href` trong DOM là `/tim?q=HTML%20%26%20CSS&lang=vi`. Máy chủ nhận hai tham số như mong đợi nếu xử lý URL thông thường.

**`&amp;` không thay thế `%26`.** Nếu dấu `&` thuộc *giá trị tham số* mà không được mã hóa URL, nó có thể bị nhầm là dấu phân cách sang tham số khác.

Khi dựng liên kết bằng JavaScript, có thể dùng API URL/URLSearchParams để mã hóa tham số, rồi đặt URL vào `href` bằng DOM API. Không cần tự ghép các ký tự `&amp;` cho chuỗi truyền qua `setAttribute` hoặc thuộc tính DOM, vì đó không phải là đoạn mã nguồn HTML.

## 7. DOM giải mã tham chiếu như thế nào?

Trình duyệt đọc byte theo mã hóa của tài liệu, phân tích HTML, nhận diện tham chiếu ký tự ở ngữ cảnh phù hợp và tạo nút văn bản, thuộc tính trong **DOM**.

Ví dụ:

```html
<p id="thong-bao">A &amp; B &lt; C</p>
<input id="du-lieu" value="&quot;HTML&quot;">
```

Trong Console:

```javascript
document.querySelector("#thong-bao").textContent;
// "A & B < C"

document.querySelector("#du-lieu").value;
// '"HTML"'
```

Mã nguồn chứa `&amp;` và `&lt;`, nhưng `textContent` và `value` trả về **ký tự đã giải mã**. Điều này giải thích vì sao “View Page Source” có thể khác cách bạn nhìn thấy nội dung hoặc thuộc tính trong DOM Inspector.

### Đưa dữ liệu động lên trang

Khi đưa dữ liệu **dạng văn bản** vào DOM, nên dùng `textContent` hoặc các API tạo nút văn bản:

```html
<p id="ket-qua"></p>

<script>
  const thongDiep = 'Người học nhập: <strong>HTML & CSS</strong>';
  document.querySelector("#ket-qua").textContent = thongDiep;
</script>
```

Người dùng sẽ thấy nguyên chuỗi `<strong>HTML & CSS</strong>`; trình duyệt **không tạo phần tử `<strong>` mới** từ dữ liệu trong `thongDiep`.

Ngược lại, `innerHTML` phân tích chuỗi như HTML. Nếu gán trực tiếp dữ liệu không đáng tin vào `innerHTML`, kẻ tấn công có thể chèn markup hoặc hành vi ngoài dự kiến. Với văn bản, ưu tiên `textContent`; nếu thực sự cần HTML được phép từ nguồn bên ngoài, hãy sử dụng cơ chế làm sạch HTML và chính sách bảo mật phù hợp với ứng dụng.

Tương tự, `setAttribute("title", data)` hoặc gán `input.value = data` nhận **giá trị ký tự**, không yêu cầu bạn tự đổi dấu `"` thành `&quot;` trước. Khi trình duyệt tuần tự hóa DOM trở lại HTML, nó sẽ thực hiện cách viết escape cần thiết.

## 8. Những ngữ cảnh không thể dùng cùng một quy tắc escape

Escape HTML chỉ giải quyết việc **trình phân tích HTML hiểu đúng dữ liệu** trong văn bản hoặc thuộc tính. Nó không tự động xử lý mọi ngữ cảnh khác.

| Ngữ cảnh | Điều cần lưu ý |
| --- | --- |
| Văn bản HTML | Escape `&` và `<` khi chúng là dữ liệu; thêm các tham chiếu khác nếu phù hợp. |
| Thuộc tính HTML có nháy | Escape `&` và dấu nháy **cùng loại** với dấu đang bao thuộc tính; ưu tiên mã nguồn có nháy rõ ràng. |
| Giá trị URL | Mã hóa từng thành phần URL, rồi escape thêm khi ghi URL trong mã nguồn HTML. |
| Chuỗi JavaScript | Có quy tắc cú pháp và escape riêng; không thể thay bằng `&quot;` một cách chung chung. |
| CSS | Có cú pháp và quy tắc escape khác HTML. |
| Nội dung trong `<script>` hoặc `<style>` | Không được trình phân tích HTML xử lý tham chiếu ký tự như văn bản thông thường; phải xét quy tắc của từng ngữ cảnh. |

Ví dụ, không áp dụng máy móc `&lt;` trong phần JavaScript ở `<script>` rồi mong nó tự trở thành dấu `<` trong một biểu thức JavaScript. Đối với dữ liệu động, nên dùng các API DOM và cơ chế chèn dữ liệu có phân biệt ngữ cảnh của thư viện/template engine.

Một điểm bảo mật khác: **escape HTML không đồng nghĩa kiểm tra URL an toàn**. Một giá trị `href` dù đã escape hoàn toàn đúng cú pháp vẫn có thể dùng giao thức không mong muốn. Khi nhận URL từ người dùng hoặc nguồn ngoài, ứng dụng cần kiểm soát loại giao thức và đích truy cập theo yêu cầu thực tế.

## 9. Lỗi thường gặp và cách sửa

| Tình huống | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Dấu `<` trong bài giải thích HTML khiến nội dung biến mất hoặc biến thành thẻ | Trình duyệt hiểu đó là markup. | Viết `&lt;`, hoặc cả `&lt;ten-the&gt;` nếu cần hiện thẻ. |
| Thuộc tính `value` bị cắt khi chứa nháy kép | Nháy kép trong dữ liệu đóng thuộc tính. | Dùng `&quot;` khi thuộc tính bao bằng `"`. |
| Liên kết có dấu `&` trong truy vấn bị hiểu sai | Trộn dữ liệu của tham số với dấu phân cách hoặc quên escape HTML. | Mã hóa giá trị tham số, rồi viết `&amp;` cho dấu phân cách trong mã nguồn HTML. |
| Hiển thị `&lt;` thay vì `<` | Dữ liệu đã bị escape hai lần. | Tìm nơi escape lặp; escape đúng một lần tại điểm xuất ra ngữ cảnh HTML. |
| Chữ tiếng Việt hiển thị lỗi | Mã hóa tệp và khai báo/HTTP không nhất quán. | Lưu UTF-8, khai báo UTF-8 và kiểm tra máy chủ. |
| Dùng nhiều `&nbsp;` để căn bố cục | Trộn khoảng trắng có ngữ nghĩa với bố cục. | Dùng CSS để tạo khoảng cách. |
| Gán dữ liệu nhập trực tiếp vào `innerHTML` | Dữ liệu bị phân tích thành HTML. | Dùng `textContent` cho dữ liệu văn bản; làm sạch nếu bắt buộc hiển thị HTML. |

## 10. Bài thực hành

Giả sử đang xây dựng trang tài liệu học HTML bằng tiếng Việt. Mỗi đoạn dưới đây có mục đích hiển thị đã cho, nhưng mã nguồn chưa đúng.

**Bài A — Văn bản:** Hiển thị đúng câu “3 < 5 & 7 > 2”, không biến dấu so sánh thành cú pháp HTML.

```html
<p>3 < 5 & 7 > 2</p>
```

**Bài B — Thuộc tính:** Ô nhập liệu phải chứa đúng giá trị `Tài liệu "HTML & CSS"`.

```html
<input type="text" value="Tài liệu "HTML & CSS"">
```

**Bài C — Liên kết:** Tạo liên kết `/tim` với hai tham số: `q` nhận `HTML & CSS`, `lang` nhận `vi`. Văn bản liên kết hiển thị “Tìm HTML & CSS”.

**Bài D — DOM:** Đoạn JavaScript phải đưa chuỗi `<em>Thông báo</em> & ghi chú` lên trang như **văn bản nguyên dạng**, không tạo phần tử `<em>`.

```html
<div id="xem-truoc"></div>
```

Hãy thử viết đáp án trước khi xem phần đối chiếu.

### Đáp án tự đối chiếu

**Bài A:**

```html
<p>3 &lt; 5 &amp; 7 &gt; 2</p>
```

**Bài B:**

```html
<input type="text" value="Tài liệu &quot;HTML &amp; CSS&quot;">
```

**Bài C:**

```html
<a href="/tim?q=HTML%20%26%20CSS&amp;lang=vi">Tìm HTML &amp; CSS</a>
```

**Bài D:**

```javascript
const chuoi = "<em>Thông báo</em> & ghi chú";
document.querySelector("#xem-truoc").textContent = chuoi;
```

Trong cả bốn bài, **dữ liệu vẫn giữ ý nghĩa ban đầu**; cách viết mã nguồn thay đổi để trình duyệt tạo đúng nội dung và thuộc tính.

## 11. Tự kiểm tra trên trình duyệt

Sau khi tạo một tệp HTML thử nghiệm, hãy:

1. Lưu nó ở định dạng **UTF-8** và khai báo `<meta charset="utf-8">`.
2. Mở trang, quan sát các dấu `<`, `>`, `&`, nháy kép và chữ tiếng Việt được hiển thị.
3. Mở Developer Tools, kiểm tra `textContent` của phần tử văn bản và `getAttribute("value")` của ô nhập liệu để thấy giá trị đã được giải mã.
4. Nhìn lại mã nguồn để nhận ra tham chiếu ký tự đã viết. Kiểm tra URL của liên kết, xác định rõ ký tự nào thuộc giá trị tham số và ký tự nào phân cách tham số.
5. Thử truy cập trang trong điều kiện script chưa chạy: văn bản HTML tĩnh và mô tả `alt` của hình ảnh vẫn phải có ý nghĩa. Escape đúng giúp HTML được phân tích ổn định; khả năng sử dụng khi mạng chậm còn phụ thuộc vào cấu trúc và cách tải tài nguyên của trang.

**Ghi nhớ:** Chọn cách escape dựa trên **ngữ cảnh của dữ liệu**. Dấu `<` trong ví dụ thẻ cần `&lt;`; dấu nháy trong thuộc tính cần tham chiếu tương ứng; dấu `&` trong tham số URL cần mã hóa URL, còn dấu `&` phân cách tham số trong **mã nguồn HTML** cần `&amp;`. UTF-8 giúp ghi chữ tiếng Việt đúng, nhưng không thay thế những quy tắc cú pháp đó.
