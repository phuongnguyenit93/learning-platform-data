# Đoạn văn bằng `p` và tránh dùng xuống dòng để thay cấu trúc

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML có ngữ nghĩa và dễ tiếp cận, từ cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu đến nội dung đa phương tiện. Trình duyệt sẽ phân tích tài liệu thành DOM và có thể tải CSS, JavaScript hoặc ảnh sau đó. Vì thế, phần **nội dung và cấu trúc** phải được biểu đạt đúng ngay trong HTML để trang vẫn đọc và sử dụng được khi tài nguyên tải chậm hoặc gặp lỗi.

Ở chương **Tiêu đề và văn bản**, một thói quen cần tránh là dùng nhiều `<br>` để tạo ra những khối chữ trông giống đoạn văn. Thẻ `<p>` biểu thị **một đoạn văn có ý nghĩa**; `<br>` chỉ tạo **điểm xuống dòng** trong một đơn vị nội dung. Hai việc khác nhau này có thể cho ra hình thức tương tự nhưng tạo ra cấu trúc tài liệu khác nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vai trò của `<p>`, `<br>` và khoảng trắng trong HTML.
2. Chia văn bản thành những đoạn có ý nghĩa thay vì thêm thẻ xuống dòng để tạo khoảng cách.
3. Chọn đúng phần tử khi nội dung là tiêu đề, danh sách, địa chỉ, câu thơ, đoạn mã hoặc một phần nội dung độc lập.
4. Giải thích vì sao mã nguồn có thể khác DOM thực tế nếu lồng phần tử sai bên trong `<p>`.
5. Điều chỉnh khoảng cách, độ rộng, giãn dòng bằng CSS mà không đánh mất ngữ nghĩa HTML.
6. Kiểm tra trang khi thiếu CSS/JavaScript, khi văn bản thay đổi kích thước và bằng công nghệ hỗ trợ.

## 2. `<p>` biểu diễn điều gì?

`p` viết tắt từ *paragraph*: một **đoạn văn**, tức đơn vị nội dung có quan hệ chặt chẽ về ý. Một đoạn có thể chỉ gồm một câu, vài câu, hoặc chứa những thành phần trong dòng như liên kết, chữ nhấn mạnh, ngày tháng. Khi chuyển sang một ý mới, thường nên bắt đầu một đoạn mới.

```html
<main>
  <h1>Chính sách giao hàng</h1>

  <p>Chúng tôi xác nhận đơn hàng sau khi nhận được thanh toán hợp lệ.</p>

  <p>
    Thời gian giao hàng dự kiến phụ thuộc khu vực nhận hàng
    và được hiển thị trước khi khách hàng xác nhận đặt mua.
  </p>

  <p>
    Nếu cần thay đổi thông tin, hãy xem
    <a href="/tro-giup/don-hang">hướng dẫn chỉnh sửa đơn hàng</a>.
  </p>
</main>
```

Trong ví dụ:

- `h1` diễn đạt **tiêu đề** của trang, không phải một đoạn văn được phóng to.
- Ba phần tử `p` là ba **đơn vị diễn giải** riêng biệt.
- `a href` tạo liên kết thật; nội dung vẫn đọc được khi JavaScript không chạy.
- Các khoảng trắng và dấu xuống dòng giữa chữ trong mã nguồn được xử lý theo quy tắc khoảng trắng của HTML/CSS; chúng không biến đoạn thứ hai thành nhiều đoạn nhỏ.

**Quy tắc thực hành:** Dùng `p` khi người đọc có thể nhận ra một đoạn văn trong dòng chảy nội dung. Không đặt `p` quanh mọi phần tử chỉ để lấy khoảng cách mặc định.

## 3. `<br>` không phải cách chia đoạn

`<br>` (*line break*) biểu thị **ngắt dòng** tại một vị trí nhất định bên trong nội dung. Nó không mở đoạn văn mới, không đặt tên mục mới, và không cho phần mềm biết đã sang một ý độc lập.

### 3.1. So sánh cách viết sai ý định và cách viết đúng

```html
<!-- Không nên: ba đoạn văn được mô phỏng bằng thẻ xuống dòng. -->
<div>
  Cửa hàng sẽ xác nhận yêu cầu trong giờ làm việc.<br><br>
  Bạn có thể theo dõi tiến độ tại trang đơn hàng.<br><br>
  Nếu cần hỗ trợ, hãy liên hệ bộ phận chăm sóc khách hàng.
</div>
```

Về hình thức, một số trình duyệt có thể hiển thị khoảng cách giữa ba phần. Nhưng cấu trúc vẫn là **một vùng `div` chung với những chỗ xuống dòng**, không có ba đoạn có nghĩa. Khi nội dung được sao chép, đọc qua phần mềm hỗ trợ, thay đổi độ rộng màn hình hoặc áp một stylesheet khác, cách chia ý ấy không được biểu thị rõ bằng HTML.

```html
<!-- Tốt hơn: mỗi ý độc lập là một đoạn. -->
<section aria-labelledby="support-title">
  <h2 id="support-title">Hỗ trợ đơn hàng</h2>

  <p>Cửa hàng sẽ xác nhận yêu cầu trong giờ làm việc.</p>
  <p>Bạn có thể theo dõi tiến độ tại trang đơn hàng.</p>
  <p>Nếu cần hỗ trợ, hãy liên hệ bộ phận chăm sóc khách hàng.</p>
</section>
```

Nếu muốn các đoạn sát nhau hoặc cách xa hơn, hãy dùng CSS. **Khoảng cách là trình bày; ranh giới đoạn là ngữ nghĩa.**

### 3.2. Vì sao `<br><br>` không tương đương hai đoạn?

| Khía cạnh | Nhiều `<br>` trong một vùng | Nhiều `<p>` |
| --- | --- | --- |
| Ý nghĩa HTML | Ngắt dòng tại các điểm xác định | Mỗi đoạn có ranh giới nội dung riêng |
| DOM | Các nút `br` nằm trong vùng chứa | Các phần tử `p` độc lập |
| CSS | Thường phải dựa vào dấu xuống dòng để chỉnh khoảng cách | Có thể tạo kiểu theo `p`, `p + p`, v.v. |
| Cách trình bày | Phụ thuộc việc các điểm xuống dòng được giữ lại | Trình duyệt được phép bố trí và ngắt dòng nội bộ theo chiều rộng |
| Công nghệ hỗ trợ | Có thể diễn giải các ngắt dòng khác nhau tùy phần mềm | Có cấu trúc đoạn rõ hơn để phần mềm xử lý |

Không nên đưa ra bảo đảm tuyệt đối rằng mọi trình đọc màn hình đều đọc từ “đoạn” tại `<p>`, hoặc sẽ bỏ qua `<br>`. Việc công bố dấu ngắt và điều hướng phụ thuộc sản phẩm hỗ trợ. Tuy nhiên, **cấu trúc đoạn tường minh** vẫn là thông tin có ích và ổn định hơn việc dùng xuống dòng để giả lập.

## 4. Khi nào `<br>` lại phù hợp?

Một số nội dung có **các dòng mang ý nghĩa riêng**, nhưng toàn bộ vẫn thuộc một đơn vị. Khi ấy `<br>` diễn đạt đúng nhu cầu ngắt dòng, ví dụ địa chỉ liên hệ, thơ, lời bài hát, hoặc thông tin định dạng theo dòng mà người đọc cần phân biệt.

### 4.1. Địa chỉ liên hệ

```html
<footer>
  <address>
    Bộ phận hỗ trợ Cửa hàng Mẫu<br>
    Tầng 2, số 10 Đường Minh Họa<br>
    Thành phố Hồ Chí Minh, Việt Nam<br>
    <a href="mailto:hotro@example.com">hotro@example.com</a>
  </address>
</footer>
```

`address` thể hiện **thông tin liên hệ** của `article` gần nhất hoặc tài liệu; `br` giữ mỗi dòng của địa chỉ ở một dòng riêng. Không dùng `address` cho mọi địa danh xuất hiện trong bài viết chỉ vì có nhiều dòng; ý nghĩa của phần tử là *contact information*.

### 4.2. Thơ hoặc văn bản có dòng là thành phần nội dung

```html
<figure>
  <blockquote>
    <p>
      Nắng lên trên mái nhà<br>
      Gió qua bên khung cửa<br>
      Trang sách vừa mở ra
    </p>
  </blockquote>
  <figcaption>Ví dụ thơ minh họa do tác giả bài học tự viết.</figcaption>
</figure>
```

Ba dòng thuộc **một khổ thơ**. Nếu có khổ tiếp theo, có thể dùng `p` mới cho khổ tiếp theo tùy cấu trúc tác phẩm. Ở đây, xuống dòng là một phần của nội dung và không nên bị gộp thành một dòng văn xuôi khi màn hình rộng.

### 4.3. Những trường hợp không phù hợp

- Không dùng `<br>` để tách **đoạn văn**: dùng nhiều `p`.
- Không dùng `<br>` để phân tách **các mục danh sách**: dùng `ul`/`ol` và `li`.
- Không dùng `<br>` để tạo **khoảng trống dưới tiêu đề**: dùng margin/padding trong CSS.
- Không dùng `<br>` để chia **các hàng của bảng**: dùng `tr`, `th`, `td`.
- Không dùng `<br>` để ép một heading xuống dòng chỉ nhằm khớp một ảnh thiết kế cố định; trước hết hãy để văn bản tự ngắt khi viewport thay đổi. Chỉ chèn ngắt dòng nếu điểm ngắt ấy thực sự thuộc nội dung.

## 5. Xuống dòng trong mã nguồn khác xuống dòng khi hiển thị

Khi trình duyệt phân tích HTML, khoảng trắng, tab và dấu xuống dòng tạo ra các nút văn bản; sau đó quy tắc CSS `white-space` và bố cục quyết định cách chúng hiển thị. Trong cách trình bày thông thường, nhiều khoảng trắng liên tiếp thường **gộp lại**, còn dòng có thể tự ngắt theo độ rộng của vùng chứa.

Hai mẫu sau thường hiển thị tương tự trong chế độ CSS mặc định:

```html
<p>Thông tin giao hàng được cập nhật mỗi ngày.</p>

<p>
  Thông tin giao hàng
  được cập nhật
  mỗi ngày.
</p>
```

Dấu xuống dòng trong mã nguồn ở ví dụ thứ hai giúp tác giả **dễ đọc và sửa HTML**; nó **không bắt buộc** trình duyệt xuống dòng ở chỗ tương ứng. Ngược lại, một chuỗi không có dấu xuống dòng trong source vẫn có thể được hiển thị trên nhiều dòng nếu viewport hẹp.

### 5.1. Phân biệt ba khái niệm

| Khái niệm | Ai quyết định? | Ví dụ |
| --- | --- | --- |
| **Xuống dòng trong mã nguồn** | Người soạn tài liệu hoặc template | Tách một câu HTML dài thành nhiều dòng source |
| **Ngắt dòng hiển thị tự nhiên** | Bộ máy bố cục theo font, độ rộng, CSS, ngôn ngữ | Đoạn tự xuống dòng trên điện thoại |
| **Ngắt dòng có ý nghĩa** | Tác giả đánh dấu bằng `br` khi cần | Dòng địa chỉ, dòng thơ |

Không chỉnh HTML bằng cách bấm Enter trong mã nguồn nhiều lần để “đẩy chữ xuống”. Cũng không nên viết `<br>` sau mỗi 50 ký tự để căn dòng theo màn hình của người phát triển: trên điện thoại hoặc khi phóng to chữ, những điểm ngắt cố định có thể tạo các dòng rất ngắn và khó đọc.

### 5.2. Văn bản định dạng sẵn: `<pre>`

Đối với sơ đồ chữ, log hoặc đoạn văn bản mà **khoảng trắng và xuống dòng là dữ liệu**, có thể dùng `pre` thay cho việc chèn hàng chục `br` và dấu cách:

```html
<figure>
  <pre><code>GET /don-hang/42
200 OK
Content-Type: text/html</code></pre>
  <figcaption>Ví dụ rút gọn về thông tin phản hồi.</figcaption>
</figure>
```

`pre` biểu thị văn bản được định dạng sẵn; theo kiểu mặc định, khoảng trắng và dấu xuống dòng được giữ trong trình bày. `code` biểu thị nội dung là mã hoặc dữ liệu kỹ thuật. Dù dùng `pre`, tác giả vẫn cần xử lý tràn dòng dài trên màn hình nhỏ; có thể dùng CSS `overflow-x: auto` hoặc `white-space: pre-wrap` tùy dạng nội dung.

**Không dùng `pre` chỉ để giữ nguyên các xuống dòng trong một bài văn xuôi** nếu người dùng cần đọc thành từng đoạn bình thường. Khi các ý khác nhau, vẫn nên phân chia bằng `p`.

## 6. Quy tắc lồng phần tử bên trong `<p>`

Theo mô hình nội dung của HTML, `p` nhận **phrasing content**: chữ và các phần tử cùng dòng phù hợp như `a`, `em`, `strong`, `span`, `time`, `code`, `br` hoặc `img`. Các phần tử như `div`, `section`, `ul`, `ol`, `table` và heading không thuộc mô hình nội dung bên trong `p`. Không thể lồng một đoạn văn `p` khác trực tiếp vào `p`.

### 6.1. Ví dụ lồng sai

```html
<!-- Sai: ul không được đặt bên trong p. -->
<p>
  Đơn hàng được xử lý qua các bước:
  <ul>
    <li>Tiếp nhận.</li>
    <li>Xác nhận.</li>
  </ul>
</p>
```

Khi gặp `<ul>` trong tình huống này, thuật toán phân tích HTML sẽ **đóng `p` đang mở**. Thẻ `</p>` còn lại có thể dẫn đến phần tử `p` rỗng được tạo thêm theo quy tắc phục hồi lỗi. Vì vậy DOM thực tế có thể khác cấu trúc lồng nhau mà tác giả nhìn thấy trong source.

### 6.2. Viết đúng cấu trúc

```html
<section aria-labelledby="process-heading">
  <h2 id="process-heading">Quy trình xử lý đơn hàng</h2>
  <p>Đơn hàng được xử lý qua hai bước:</p>
  <ol>
    <li>Tiếp nhận.</li>
    <li>Xác nhận.</li>
  </ol>
  <p>Bạn có thể theo dõi tiến độ ở trang chi tiết đơn hàng.</p>
</section>
```

Ở đây, danh sách là một **cấu trúc độc lập**, không phải những dòng được thêm vào cuối đoạn văn. `ol` thích hợp vì thứ tự các bước có ý nghĩa.

### 6.3. Xem DOM thay vì chỉ nhìn View Source

Trong DevTools, mở **Elements/Inspector** để xem cây DOM sau khi trình duyệt phân tích HTML. Có thể kiểm tra các đoạn bằng Console:

```js
const paragraphs = document.querySelectorAll("main p");

for (const paragraph of paragraphs) {
  console.log(paragraph.textContent.trim());
}
```

Lệnh này liệt kê những phần tử `p` **thực sự tồn tại trong DOM** của `main`; nếu `p` không có trong HTML thì kết quả không tự xuất hiện chỉ vì mắt thấy đoạn chữ. Đừng dùng truy vấn CSS để “chữa” HTML lồng sai; hãy sửa nguồn đánh dấu.

**Lưu ý về thẻ đóng:** Tiêu chuẩn HTML cho phép bỏ thẻ kết thúc `</p>` trong một số tình huống giới hạn, nhưng đối với tài liệu học tập, việc ghi đầy đủ `<p>... </p>` giúp người đọc kiểm tra ranh giới rõ hơn và giảm lỗi khi chèn thêm cấu trúc.

## 7. Khi nội dung không phải đoạn văn, chọn phần tử khác

Mỗi phần tử đưa ra lời giải thích riêng về nội dung. Một dòng được hiển thị trên màn hình không mặc nhiên là một đoạn `p`.

| Nội dung cần biểu đạt | Phần tử phù hợp | Vì sao không dùng `br` để ghép dòng? |
| --- | --- | --- |
| Chủ đề chính hoặc tiêu đề mục | `h1`…`h6` | Heading biểu thị phân cấp nội dung. |
| Hai ý diễn giải khác nhau | Hai `p` | Ranh giới đoạn rõ ràng. |
| Danh sách gạch đầu dòng | `ul` + `li` | Từng mục là một đơn vị trong danh sách. |
| Các bước có thứ tự | `ol` + `li` | Số thứ tự là quan hệ có ý nghĩa. |
| Tên thuật ngữ và định nghĩa | `dl`, `dt`, `dd` | Ghép thuật ngữ với mô tả tương ứng. |
| Dữ liệu có hàng và cột | `table` + các phần tử bảng | Giữ quan hệ tiêu đề hàng/cột. |
| Trích dẫn dài thành đoạn | `blockquote`, có thể chứa `p` | Trích dẫn là một khối nội dung. |
| Đường phân cách giữa hai chủ đề | `hr` khi có chuyển chủ đề thật | Có ngữ nghĩa *thematic break*, không chỉ là đường kẻ. |
| Các dòng địa chỉ/khổ thơ | `br` trong nội dung phù hợp | Điểm xuống dòng chính là dữ liệu. |
| Khoảng cách thị giác | CSS `margin` hoặc `padding` | Không thuộc ngữ nghĩa nội dung. |

### 7.1. Ví dụ: danh sách không phải các dòng có dấu gạch

```html
<!-- Không nên: một đoạn có các mục được ghép bằng br. -->
<p>
  Tài liệu cần có:<br>
  - Họ tên<br>
  - Số đơn<br>
  - Email
</p>

<!-- Phù hợp hơn: câu giới thiệu và danh sách. -->
<p>Hãy chuẩn bị các thông tin sau:</p>
<ul>
  <li>Họ tên</li>
  <li>Số đơn hàng</li>
  <li>Địa chỉ email</li>
</ul>
```

Ở mẫu đúng, người dùng và công nghệ hỗ trợ có thể nhận biết **ba mục** trong một danh sách. Nếu muốn gạch đầu dòng tròn, vuông hay kiểu khác, CSS có thể điều chỉnh `list-style` mà không đổi thành phần tử khác.

### 7.2. `<hr>` dành cho chuyển chủ đề, không phải khoảng trống

```html
<article>
  <h2>Quy trình đăng ký</h2>
  <p>Người dùng nhập thông tin và xác nhận yêu cầu.</p>

  <hr>

  <h2>Lưu ý khi sử dụng</h2>
  <p>Không chia sẻ mã xác nhận với người khác.</p>
</article>
```

`hr` biểu thị **ngắt chủ đề** giữa những phần nội dung. Nó thường được vẽ thành đường ngang, nhưng **đường ngang chỉ là hình thức mặc định**. Nếu chỉ cần đường viền để trang trí hoặc tạo khoảng cách giữa hai `p` cùng chủ đề, hãy dùng `border`, `margin` hoặc các thuộc tính bố cục CSS.

## 8. Dùng CSS để trình bày đoạn văn

Trình duyệt thường tạo khoảng cách xung quanh `p` bằng stylesheet mặc định. Đây là cách hiển thị, **không phải yêu cầu bắt buộc về khoảng cách**. Nếu thiết kế muốn các đoạn ngắn sát nhau, vẫn giữ `p` và thay đổi CSS:

```html
<section class="notice" aria-labelledby="notice-title">
  <h2 id="notice-title">Thông báo</h2>
  <p>Hệ thống tiếp nhận yêu cầu từ 08:00 đến 17:00.</p>
  <p>Các yêu cầu ngoài giờ được xử lý vào ngày làm việc kế tiếp.</p>
  <p><a href="/lien-he">Liên hệ hỗ trợ</a></p>
</section>
```

```css
.notice {
  max-width: 65ch;
  line-height: 1.6;
}

.notice p {
  margin-block: 0;
}

.notice p + p {
  margin-block-start: 0.8rem;
}
```

Trong đoạn CSS trên:

- `max-width: 65ch` giới hạn độ dài dòng tương đối để văn bản dễ theo dõi; đây là lựa chọn thiết kế, không phải con số bắt buộc cho mọi ngôn ngữ và thiết bị.
- `line-height` điều chỉnh khoảng cách giữa **các dòng trong cùng đoạn**, không chia đoạn mới.
- `margin-block-start` tạo khoảng cách **giữa các phần tử `p`**. Thuộc tính logic `block` phù hợp với nhiều hướng viết hơn việc cố định `margin-top`.
- Bộ chọn `p + p` áp dụng cho một `p` nằm ngay sau `p` khác; CSS có thể thay đổi mà cấu trúc HTML vẫn giữ nguyên.

**Không cần** viết `<p><br></p>` hoặc `&nbsp;` để tạo khoảng trống. Đoạn rỗng và ký tự khoảng trắng không ngắt dòng chỉ để trình bày có thể gây rối khi người dùng điều hướng, sao chép hoặc phóng to văn bản.

### 8.1. Tôn trọng độ rộng và phóng to chữ

Không nên ép chữ xuống dòng tại một vị trí cố định để giống ảnh thiết kế trên desktop. Khi màn hình hẹp, cỡ chữ tăng hoặc người dùng đổi font, trình duyệt cần có quyền tự bố trí lại các dòng. Với từ hoặc URL rất dài, cân nhắc CSS `overflow-wrap` phù hợp:

```css
.article-body {
  overflow-wrap: anywhere;
}
```

Đây là cách xử lý **một chuỗi có thể quá dài so với vùng chứa**, không thay thế ranh giới đoạn. `<wbr>` là một điểm ngắt dòng **tùy chọn** trong một chuỗi dài khi có ngữ cảnh thích hợp; nó cũng không tạo đoạn mới. Tránh chèn `<br>` cố định vào chuỗi dữ liệu chỉ để khắc phục một viewport.

## 9. Nội dung trong dòng bên trong `<p>`

Một đoạn văn có thể chứa nhiều loại nội dung *phrasing* để diễn đạt ý:

```html
<p>
  Mã yêu cầu <code>REQ-1042</code> đã được tiếp nhận
  vào <time datetime="2026-12-16">ngày 16/12/2026</time>.
  Nếu cần cập nhật, vui lòng
  <a href="/yeu-cau/REQ-1042">xem chi tiết yêu cầu</a>.
</p>

<p>
  <strong>Quan trọng:</strong> Bạn cần lưu mã yêu cầu để tra cứu.
  Một số email sẽ hiển thị trạng thái
  <span lang="en">Pending</span> cho đến khi được xác nhận.
</p>
```

- `code` biểu thị một chuỗi mã; `time` có giá trị máy đọc được trong `datetime`; `a` điều hướng tới trang chi tiết.
- `strong` biểu thị mức độ quan trọng của nội dung, không chỉ làm chữ đậm. `em` thường dùng khi cần **nhấn giọng** một cụm.
- `span lang="en"` xác định một cụm tiếng Anh bên trong đoạn tiếng Việt, giúp phần mềm hỗ trợ có thêm thông tin ngôn ngữ khi đọc.
- Không thêm `<br>` trước một liên kết chỉ để khiến liên kết nằm ở một hàng riêng; cân nhắc tách thành `p` khác nếu nó là một ý riêng, hoặc điều chỉnh CSS nếu chỉ là thiết kế.

HTML ngữ nghĩa tạo ra cấu trúc và khả năng tương tác cơ bản ngay từ phản hồi ban đầu; JavaScript có thể bổ sung hành vi nhưng không cần là nguồn duy nhất tạo ra nội dung văn bản quan trọng.

## 10. Ví dụ hoàn chỉnh: thông báo dịch vụ

Tài liệu dưới đây có tiêu đề, các đoạn văn, danh sách, đường dẫn hỗ trợ và thông tin liên hệ. Các ý được chia theo nội dung; chỉ địa chỉ dùng `br` để giữ cấu trúc các dòng.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thông báo lịch bảo trì</title>
  </head>
  <body>
    <main>
      <article aria-labelledby="maintenance-title">
        <header>
          <h1 id="maintenance-title">Thông báo lịch bảo trì</h1>
          <p>
            Cập nhật vào
            <time datetime="2026-12-16">16/12/2026</time>.
          </p>
        </header>

        <p>
          Hệ thống sẽ thực hiện bảo trì định kỳ để cải thiện
          độ ổn định của dịch vụ.
        </p>

        <p>
          Trong thời gian này, người dùng vẫn có thể xem
          các hướng dẫn và thông báo đã công bố.
        </p>

        <section aria-labelledby="preparation-title">
          <h2 id="preparation-title">Trước khi bảo trì</h2>
          <p>Để hạn chế gián đoạn, bạn nên:</p>
          <ol>
            <li>Lưu lại thông tin đang nhập.</li>
            <li>Hoàn tất các tác vụ quan trọng.</li>
            <li>Ghi nhớ đường dẫn hỗ trợ.</li>
          </ol>
        </section>

        <section aria-labelledby="support-title">
          <h2 id="support-title">Kênh hỗ trợ</h2>
          <p>
            Khi cần trợ giúp, hãy xem
            <a href="/tro-giup">Trung tâm trợ giúp</a>.
          </p>

          <address>
            Bộ phận hỗ trợ của Cửa hàng Mẫu<br>
            Số 10 Đường Minh Họa, Thành phố Hồ Chí Minh<br>
            <a href="mailto:hotro@example.com">hotro@example.com</a>
          </address>
        </section>
      </article>
    </main>
  </body>
</html>
```

Ví dụ cho thấy các lựa chọn có mục đích:

1. `h1` đặt tên tài liệu; `h2` chia hai chủ đề con; kích thước hiển thị có thể được thay đổi bằng CSS.
2. Các phần `p` là **những ý riêng**. Dấu xuống dòng để định dạng mã nguồn không tạo ngắt dòng ép buộc.
3. `ol` mô tả ba bước có thứ tự; việc chèn `<br>` cùng các ký tự “1.”, “2.”, “3.” không tạo danh sách thực sự.
4. `address` dành cho thông tin liên hệ của phần nội dung; các `br` trong đó giữ những dòng địa chỉ riêng biệt.
5. `a href` là liên kết có đích thật, vẫn hoạt động khi JavaScript bị chặn. Nếu máy chủ không có đường dẫn `/tro-giup` thì cần triển khai route; việc có `href` đúng cú pháp không tự tạo tài nguyên đích.

Nếu CSS bị lỗi, trình duyệt vẫn có thể thể hiện các đoạn, danh sách, heading và liên kết với cách trình bày mặc định. Nếu mạng chậm, người dùng có thể đọc văn bản HTML trước khi font hay ảnh tải xong. Đây là một lợi ích thực tế của việc **đưa ngữ nghĩa vào tài liệu**, thay vì dựa vào bố cục hoặc script.

## 11. Kiểm tra trên trình duyệt và công nghệ hỗ trợ

### Bước 1 — Đọc tài liệu không có stylesheet

Tạm vô hiệu hóa CSS trong DevTools hoặc mở một bản HTML không kèm stylesheet. Xác nhận các đoạn vẫn có ranh giới ý, heading giữ phân cấp, danh sách vẫn là danh sách, liên kết vẫn có đích. Nếu nội dung trở thành một khối khó phân biệt sau khi bỏ CSS, hãy kiểm tra xem có phải trước đó bạn đang dùng `br` hoặc `div` để giả lập cấu trúc hay không.

### Bước 2 — Quan sát DOM

Mở tab **Elements/Inspector**. Đếm những `p` là đoạn văn có nghĩa, tìm `p` rỗng, `<br><br>` dùng để tạo khoảng cách và các phần tử như `ul`/`div` bị đặt sai trong `p`. Với HTML lồng sai, DOM có thể được trình duyệt **tự sửa trong quá trình phân tích**, nên View Source và Elements không nhất thiết giống nhau.

### Bước 3 — Đổi viewport và kích thước chữ

Thử điện thoại, màn hình hẹp, phóng to 200% hoặc tăng cỡ chữ mặc định. Kiểm tra liệu đoạn tự ngắt hợp lý, dòng dài có tràn và có vị trí xuống dòng bị ép cứng vô ích. CSS nên chịu trách nhiệm điều chỉnh độ rộng và khoảng cách.

### Bước 4 — Kiểm tra thao tác và hỗ trợ tiếp cận

Đọc đoạn bằng trình đọc màn hình nếu có và thử điều hướng theo tiêu đề, liên kết, danh sách. Quan sát việc chia đoạn và thông tin được công bố; đừng suy diễn kết quả cho mọi công nghệ hỗ trợ chỉ từ một trình duyệt. Sử dụng bàn phím để đi tới các liên kết và biểu mẫu trong nội dung; văn bản quan trọng không nên chỉ được thêm sau một sự kiện click.

### Bước 5 — Xác thực HTML

Dùng [Nu HTML Checker](https://validator.w3.org/nu/) để phát hiện lỗi lồng phần tử, thuộc tính và cấu trúc. Validator có thể báo một số lỗi như `p` chứa nội dung không được phép, nhưng **không tự hiểu** liệu hai câu nên thuộc một đoạn hay hai đoạn trong ý định tác giả. Phần đánh giá ngữ nghĩa vẫn cần người viết xem xét.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Điều có thể xảy ra | Cách sửa |
| --- | --- | --- |
| Dùng `<br><br>` giữa các ý độc lập | Chỉ tạo các điểm xuống dòng, không tạo đoạn HTML tách biệt | Tạo `p` riêng cho mỗi đoạn |
| Dùng nhiều `<br>` sau heading | Khoảng cách phụ thuộc ký tự ngắt dòng | Dùng CSS `margin-block`/`padding-block` |
| Dùng `<p>&nbsp;</p>` làm dòng trống | Thêm một đoạn không mang nội dung | Dùng khoảng cách CSS |
| Dùng `<br>` cho danh sách các bước | Mất ý nghĩa và số lượng mục của danh sách | Dùng `ol`/`ul` và `li` |
| Đặt `<ul>`, `<div>` hoặc `<h2>` trong `<p>` | Parser có thể tự đóng `p` và sinh DOM ngoài dự kiến | Đóng `p` trước khi mở cấu trúc mới |
| Dùng `pre` cho bài văn chỉ để giữ Enter | Dễ gây tràn ngang và không làm rõ các đoạn độc lập | Dùng nhiều `p`; dành `pre` cho nội dung định dạng sẵn |
| Ép xuống dòng để khớp ảnh thiết kế | Chữ xuống dòng khó đọc trên viewport khác | Để trình duyệt tự ngắt; dùng CSS điều chỉnh độ rộng |
| Dùng `hr` thay margin để tạo khoảng cách | Báo hiệu chuyển chủ đề không có thật | Dùng border/margin/padding |
| Đặt mọi câu vào `p` riêng | Cắt vụn một ý liên tục | Chia đoạn theo **ý nghĩa**, không theo số câu |

## 13. Bài thực hành: sửa thông báo đang dùng `<br>`

**Tình huống.** Một nhóm đang xây dựng trang hướng dẫn nhận hàng. Mã HTML ban đầu:

```html
<div class="headline">Hướng dẫn nhận hàng</div>
<div>
  Đơn hàng sẽ được giao tới địa chỉ bạn đã chọn.<br><br>
  Vui lòng kiểm tra tên người nhận và số điện thoại trước khi xác nhận.<br><br>
  Những thứ cần chuẩn bị:<br>
  - Mã đơn hàng<br>
  - Giấy tờ nhận hàng<br><br>
  Xem chi tiết tại đây.
</div>
<div class="button" onclick="location.href='/giao-hang'">Chi tiết giao hàng</div>
```

**Yêu cầu thực hiện:**

1. Đặt nội dung trong `main` và chuyển tiêu đề chính thành `h1`.
2. Tách hai ý về việc giao hàng và kiểm tra thông tin thành những `p` riêng biệt.
3. Biểu diễn hai vật cần chuẩn bị bằng `ul` và `li`, không dùng dấu gạch và `br` để giả danh sách.
4. Tạo liên kết `a href="/giao-hang"` thực sự để người dùng có thể mở trang khi JavaScript không chạy.
5. Nếu muốn khoảng cách giữa các đoạn bằng 12 px, hãy dùng CSS thay vì thêm đoạn rỗng hoặc `<br>`.
6. Kiểm tra khi tắt CSS và JavaScript, khi tăng cỡ chữ, đồng thời quan sát cây DOM trong DevTools.

### Một đáp án để tự đối chiếu

```html
<main class="guide">
  <h1>Hướng dẫn nhận hàng</h1>

  <p>Đơn hàng sẽ được giao tới địa chỉ bạn đã chọn.</p>

  <p>
    Vui lòng kiểm tra tên người nhận và số điện thoại
    trước khi xác nhận.
  </p>

  <section aria-labelledby="prepare-title">
    <h2 id="prepare-title">Những thứ cần chuẩn bị</h2>
    <ul>
      <li>Mã đơn hàng</li>
      <li>Giấy tờ nhận hàng</li>
    </ul>
  </section>

  <p><a href="/giao-hang">Xem chi tiết giao hàng</a>.</p>
</main>
```

```css
.guide p {
  margin-block: 0 12px;
}
```

**Tự kiểm tra:** Nếu bỏ CSS, các đoạn, heading, danh sách và liên kết vẫn rõ nghĩa; nếu bỏ JavaScript, liên kết vẫn có thể hoạt động nếu máy chủ phục vụ `/giao-hang`. Hai mục “Mã đơn hàng” và “Giấy tờ nhận hàng” là những `li` độc lập. Khoảng cách 12 px là quy định giao diện; nếu đổi thiết kế, chỉ cần sửa CSS.

## 14. Nguồn tra cứu

- [WHATWG HTML Living Standard — phần tử `p`](https://html.spec.whatwg.org/multipage/grouping-content.html#the-p-element): ý nghĩa đoạn văn, mô hình nội dung và quy tắc thẻ.
- [WHATWG HTML Living Standard — phần tử `br`](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-br-element): ý nghĩa ngắt dòng trong nội dung.
- [MDN — `<p>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/p): hướng dẫn, ví dụ và ngữ nghĩa của đoạn văn.
- [MDN — `<br>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/br): trường hợp ngắt dòng có ý nghĩa và các lưu ý về tiếp cận.
- [MDN — `white-space`](https://developer.mozilla.org/en-US/docs/Web/CSS/white-space): cách CSS xử lý khoảng trắng và ngắt dòng khi hiển thị.
- [W3C WAI — Page structure](https://www.w3.org/WAI/tutorials/page-structure/): cách cấu trúc văn bản giúp người dùng định hướng.
- [Nu HTML Checker](https://validator.w3.org/nu/): phát hiện nhiều lỗi HTML, trong đó có quy tắc lồng phần tử.

## Ghi nhớ

**`<p>` biểu thị đoạn văn; `<br>` chỉ biểu thị chỗ xuống dòng.** Tách đoạn theo ý, không dùng `<br><br>` hoặc dòng trống làm thay cấu trúc. Dùng `br` cho những dòng có ý nghĩa như địa chỉ hay thơ; dùng heading, danh sách, bảng và các phần tử khác khi nội dung không phải đoạn văn. Để CSS điều chỉnh khoảng cách, độ rộng và giãn dòng, còn HTML giữ vai trò diễn đạt ý nghĩa. Khi cấu trúc đúng, trình duyệt có thể dựng DOM ổn định và người dùng vẫn tiếp cận được nội dung cơ bản trong điều kiện tải chậm hoặc thiếu CSS/JavaScript.
