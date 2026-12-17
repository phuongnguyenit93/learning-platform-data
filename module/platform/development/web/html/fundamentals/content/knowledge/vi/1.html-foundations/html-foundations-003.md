# Tài liệu, phần tử, thẻ mở, thẻ đóng và nội dung

HTML (*HyperText Markup Language*) là ngôn ngữ đánh dấu dùng để mô tả **cấu trúc và ý nghĩa** của nội dung trên web. Trình duyệt đọc tài liệu HTML, tạo cây đối tượng tài liệu (DOM) rồi dùng cây đó để hiển thị và cho phép người dùng tương tác. Hiểu rõ tài liệu, phần tử, thẻ và nội dung là nền tảng để viết trang đúng ngữ nghĩa, dễ tiếp cận và vẫn hữu ích khi mạng chậm hoặc tài nguyên ngoài tải lỗi.

Sau bài này, bạn có thể:

- Phân biệt **tài liệu HTML**, **phần tử**, **thẻ mở**, **thẻ đóng**, **thuộc tính** và **nội dung**.
- Đọc một đoạn HTML, xác định quan hệ cha–con, nội dung văn bản và cấu trúc cây DOM tương ứng.
- Viết cú pháp đúng cho phần tử thông thường và phần tử rỗng; tránh các lỗi lồng thẻ phổ biến.
- Giải thích vì sao trình duyệt có thể tạo DOM khác với cách người mới học tưởng tượng từ mã nguồn, và vì sao cấu trúc HTML có ý nghĩa ngay cả khi CSS, JavaScript hoặc hình ảnh chưa tải được.

## 1. Tài liệu HTML là gì?

Một **tài liệu HTML** là toàn bộ mã đánh dấu của một trang, thường được lưu trong tệp `.html` hoặc được máy chủ gửi về với kiểu nội dung `text/html`. Tài liệu gồm khai báo loại tài liệu, phần tử gốc và các phần tử mô tả siêu dữ liệu cùng nội dung trang.

Ví dụ về một trang hoàn chỉnh:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ghi chú học HTML</title>
  </head>
  <body>
    <main>
      <h1>Học HTML từ cấu trúc</h1>
      <p>Một <strong>thông điệp quan trọng</strong> cần ghi nhớ.</p>
      <p>Đọc <a href="/bai-tap">bài tập thực hành</a>.</p>
    </main>
  </body>
</html>
~~~

| Thành phần | Vai trò |
| --- | --- |
| `<!doctype html>` | Khai báo tài liệu theo HTML hiện đại, giúp trình duyệt dùng chế độ phân tích và hiển thị chuẩn (*standards mode*). Đây là khai báo, **không phải phần tử HTML**. |
| `<html lang="vi">` | Phần tử gốc bao bọc các phần tử khác; `lang="vi"` xác định ngôn ngữ chính để công cụ hỗ trợ tiếp cận xử lý phù hợp. |
| `<head>` | Chứa siêu dữ liệu và tham chiếu tài nguyên của trang, chẳng hạn mã hóa ký tự, tiêu đề và thông tin khung nhìn. |
| `<meta charset="utf-8">` | Khai báo mã hóa ký tự để chữ tiếng Việt được giải mã đúng. |
| `<title>` | Đặt tiêu đề tài liệu, thường xuất hiện ở thẻ tab và trong dấu trang; không phải tiêu đề hiển thị trong thân trang. |
| `<body>` | Chứa nội dung của trang: văn bản, tiêu đề, liên kết, biểu mẫu, hình ảnh… |
| `<main>`, `<h1>`, `<p>`, `<a>` | Mô tả lần lượt vùng nội dung chính, tiêu đề cấp một, đoạn văn và liên kết điều hướng. |

Chú ý sự khác nhau giữa `<title>` trong `<head>` và `<h1>` trong `<body>`: chúng có vai trò riêng. Một phần tử không được lựa chọn chỉ vì hình thức chữ mà trình duyệt mặc định gán cho nó.

## 2. Phần tử khác thẻ ở chỗ nào?

Xét một đoạn HTML:

~~~html
<p class="loi-chao">Xin <em>chào</em> bạn!</p>
~~~

- **Thẻ mở** của đoạn văn là `<p class="loi-chao">`: tên thẻ `p` và thuộc tính `class`.
- **Thẻ đóng** là `</p>`: dấu `/` báo kết thúc phần tử `p`.
- **Nội dung** của `p` gồm văn bản `Xin `, phần tử con `<em>chào</em>` và văn bản ` bạn!`.
- **Phần tử `p`** là đơn vị hoàn chỉnh mà trình duyệt nhận diện: thẻ mở, các nút con và thẻ đóng theo quy tắc phân tích HTML.
- **Phần tử `em`** nằm trong `p`, thể hiện sự nhấn giọng/ngữ nghĩa trong câu; hai thẻ `<em>` và `</em>` chỉ là các dấu đánh dấu ranh giới của nó.

Có thể hình dung:

~~~text
Phần tử p  (class="loi-chao")
├── Nút văn bản: "Xin "
├── Phần tử em
│   └── Nút văn bản: "chào"
└── Nút văn bản: " bạn!"
~~~

**Thẻ** là cú pháp xuất hiện trong mã HTML. **Phần tử** là cấu trúc được trình duyệt tạo ra khi phân tích cú pháp đó. Không phải mọi phần tử đều bắt buộc có cả hai thẻ được viết tường minh trong mã nguồn: HTML có những thẻ đóng được phép lược bỏ theo quy tắc cụ thể, và những phần tử rỗng hoàn toàn không có thẻ đóng.

### Thuộc tính nằm ở thẻ mở

Thuộc tính cung cấp thông tin bổ sung cho phần tử; chúng **không phải phần tử con**:

~~~html
<a href="/huong-dan" lang="vi" title="Mở phần hướng dẫn">Xem hướng dẫn</a>
~~~

Ở đây, `a` là tên phần tử, `href` là địa chỉ đích, `lang` cho biết ngôn ngữ, `title` cung cấp thông tin bổ sung và `Xem hướng dẫn` là nội dung liên kết. Nên đặt giá trị thuộc tính trong dấu ngoặc kép để mã dễ đọc, đặc biệt khi giá trị có khoảng trắng hoặc ký tự đặc biệt.

Không phải thuộc tính nào cũng cần giá trị dạng văn bản. Ví dụ:

~~~html
<button type="button" disabled>Chưa thể gửi</button>
~~~

`disabled` là **thuộc tính Boolean**: chỉ cần hiện diện là có hiệu lực. Viết `disabled="false"` **vẫn khiến nút bị vô hiệu hóa**; muốn nút hoạt động thì phải bỏ thuộc tính `disabled`.

## 3. Ba dạng nội dung thường gặp

### 3.1. Văn bản trực tiếp

~~~html
<p>Hôm nay chúng ta học HTML.</p>
~~~

Đoạn văn có một nút văn bản. Tên thẻ `p` mang ý nghĩa “đoạn văn”; văn bản chỉ là phần nội dung của nó.

### 3.2. Các phần tử con

~~~html
<section>
  <h2>Danh sách cần đọc</h2>
  <ul>
    <li>Tài liệu HTML</li>
    <li>Phần tử và thuộc tính</li>
  </ul>
</section>
~~~

`section` chứa `h2` và `ul`; `ul` chứa hai phần tử `li`. Đây là quan hệ **cha–con**. Hai phần tử `li` là **anh em** với nhau. Cây lồng nhau này giúp trình duyệt và công nghệ hỗ trợ hiểu cấu trúc tài liệu.

### 3.3. Nội dung hỗn hợp

~~~html
<p>Hãy đọc <strong>lưu ý quan trọng</strong> trước khi <a href="/dang-ky">đăng ký</a>.</p>
~~~

Một phần tử có thể chứa cả văn bản và phần tử con. `strong` diễn đạt mức độ quan trọng, trong khi `a` tạo liên kết hoạt động được bằng chuột, bàn phím và nhiều công cụ hỗ trợ khác. Chọn phần tử theo **ý nghĩa của nội dung**, không chỉ theo hiệu ứng chữ đậm, chữ nghiêng hay màu sắc.

## 4. Phần tử rỗng và thẻ đóng

Phần lớn phần tử bao bọc nội dung theo mẫu:

~~~html
<h2>Tiêu đề phần</h2>
<p>Nội dung đoạn văn.</p>
<button type="button"></button>
~~~

Tuy nhiên, một số phần tử HTML được định nghĩa là **phần tử rỗng** (*void elements*): chúng không có nội dung con và **không dùng thẻ đóng**. Những ví dụ thường gặp:

| Phần tử | Công dụng |
| --- | --- |
| `<meta>` | Khai báo siêu dữ liệu. |
| `<link>` | Liên kết tài nguyên ngoài, thường là tệp CSS. |
| `<img>` | Nhúng hình ảnh. |
| `<br>` | Ngắt dòng trong một ngữ cảnh có ý nghĩa cần xuống dòng. |
| `<hr>` | Đánh dấu chuyển chủ đề trong nội dung. |
| `<input>` | Tạo điều khiển nhập liệu. |
| `<source>` | Khai báo nguồn cho phương tiện hoặc hình ảnh thích ứng. |

Ví dụ hợp lệ:

~~~html
<img src="/images/so-do-html.svg"
     alt="Sơ đồ cấu trúc một trang HTML"
     width="480" height="240">
<hr>
<label for="email">Email</label>
<input id="email" name="email" type="email">
~~~

Đừng viết `</img>`, `</meta>` hay `</input>`. Trong cú pháp HTML, cách ghi `<img ... />` thường được trình duyệt chấp nhận, nhưng dấu `/` đó **không biến HTML thành XML** và không đóng các phần tử thông thường.

Ví dụ, **không** dùng `<div />` để thay `<div></div>` trong tài liệu `text/html`. `div` không phải phần tử rỗng, nên dấu gạch chéo ở cuối thẻ mở không đóng nó; các phần tử tiếp theo có thể bị lồng vào `div` ngoài ý muốn. Tương tự, `<script>` và `<textarea>` vẫn cần thẻ đóng kể cả khi nội dung rỗng.

Đối với hình ảnh mang thông tin, hãy viết `alt` mô tả ngắn gọn ý nghĩa của hình. Nếu hình chỉ trang trí, dùng `alt=""` để công nghệ hỗ trợ bỏ qua. Kích thước `width`/`height` cũng có thể giúp trình duyệt dành sẵn chỗ trong lúc ảnh tải chậm.

## 5. Lồng thẻ đúng và hiểu quy tắc nội dung

Những thẻ đã mở cần được kết thúc theo thứ tự **vào sau, ra trước**:

~~~html
<!-- Đúng -->
<p>Một <strong><em>ý tưởng quan trọng</em></strong>.</p>

<!-- Sai: thẻ strong bị đóng trước em -->
<p>Một <strong><em>ý tưởng quan trọng</strong></em>.</p>
~~~

Không phải phần tử nào cũng được chứa bất kỳ phần tử khác. Ví dụ, `p` dành cho nội dung dạng câu chữ (*phrasing content*); danh sách `ul` phải đặt bên ngoài đoạn văn:

~~~html
<!-- Sai -->
<p>
  Tài liệu cần đọc:
  <ul><li>Giới thiệu HTML</li></ul>
</p>

<!-- Đúng -->
<p>Tài liệu cần đọc:</p>
<ul>
  <li>Giới thiệu HTML</li>
</ul>
~~~

Lỗi này quan trọng vì trình duyệt không chỉ “giữ nguyên mọi thẻ rồi vẽ”: bộ phân tích HTML có quy tắc tự đóng và sắp xếp lại một số phần tử. Trong ví dụ sai, thẻ mở `<ul>` có thể khiến đoạn `p` trước đó kết thúc sớm. Kết quả DOM vì thế không nhất thiết giống các cặp thẻ mà người viết hình dung.

Trong HTML, thẻ đóng của một số phần tử như `p` hoặc `li` có thể được lược bỏ trong những điều kiện được tiêu chuẩn quy định. Khi mới học, nên **viết thẻ đóng tường minh** cho các phần tử có thẻ đóng: mã dễ đọc, dễ kiểm tra và ít phụ thuộc vào việc nhớ ngoại lệ.

## 6. Nội dung văn bản, khoảng trắng và ký tự đặc biệt

Trong văn bản HTML thông thường, nhiều dấu cách liên tiếp và xuống dòng thường được trình bày như một khoảng trắng. Vì vậy:

~~~html
<p>HTML      tổ chức
   nội dung.</p>
~~~

thường hiển thị thành một dòng chữ với khoảng cách bình thường giữa các từ. Tuy nhiên, các ký tự khoảng trắng vẫn có thể tồn tại trong nút văn bản của DOM; không nên dựa vào việc trình duyệt co khoảng trắng để sửa câu chữ hoặc cấu trúc sai.

Khi cần giữ nguyên định dạng khoảng trắng của một đoạn mã hay nội dung soạn sẵn, dùng `pre`:

~~~html
<pre>Dòng thứ nhất
    Dòng thứ hai được thụt vào</pre>
~~~

Để hiển thị các ký tự có vai trò đặc biệt trong cú pháp HTML, dùng **tham chiếu ký tự**:

| Muốn hiển thị | Viết trong HTML | Ý nghĩa |
| --- | --- | --- |
| `<` | `&lt;` | Dấu nhỏ hơn, không bắt đầu một thẻ. |
| `>` | `&gt;` | Dấu lớn hơn. |
| `&` | `&amp;` | Dấu và, không bắt đầu một tham chiếu ký tự khác. |
| `"` | `&quot;` | Dấu ngoặc kép, đặc biệt hữu ích trong giá trị thuộc tính đặt trong ngoặc kép. |

Ví dụ:

~~~html
<p>Viết &lt;h1&gt; để bắt đầu tiêu đề cấp một.</p>
<p>Điều kiện: x &lt; 10 &amp;&amp; y &gt; 0.</p>
~~~

Trang hiển thị các ký tự `<h1>`, `<`, `&&` và `>` theo nghĩa văn bản, không hiểu `<h1>` trong câu là một thẻ thật. Trong một URL đặt ở thuộc tính HTML, dấu `&` phân tách tham số cũng nên được viết dưới dạng `&amp;` trong mã nguồn.

Chú thích HTML có dạng `<!-- Ghi chú -->`. Chúng có thể tồn tại dưới dạng nút chú thích trong DOM nhưng không phải nội dung đọc thông thường trên trang; không dùng chú thích để lưu bí mật vì người xem có thể mở mã nguồn và đọc được.

## 7. Từ mã HTML đến cây DOM

Trình duyệt nhận luồng dữ liệu HTML, xác định các thẻ và nội dung, rồi tạo các đối tượng nút trong **Document Object Model (DOM)**. DOM chứa cả phần tử, văn bản và có thể có cả nút chú thích, nút loại tài liệu. Cây DOM là cấu trúc mà JavaScript và nhiều API trình duyệt làm việc với.

Ví dụ mã nguồn:

~~~html
<main>
  <h1>Thư viện</h1>
  <p id="loi-chao">Xin <strong>chào</strong>!</p>
</main>
~~~

Phần cây DOM tương ứng, đặt trong `body`, có thể hình dung như sau:

~~~text
body
└── main
    ├── h1
    │   └── #text "Thư viện"
    └── p (id="loi-chao")
        ├── #text "Xin "
        ├── strong
        │   └── #text "chào"
        └── #text "!"
~~~

Để truy cập phần tử `p` trong JavaScript:

~~~javascript
const doanVan = document.querySelector("#loi-chao");
console.log(doanVan.textContent); // "Xin chào!"
~~~

`textContent` gồm nội dung văn bản của các nút con, kể cả văn bản nằm trong `strong`. Thuộc tính `id` giúp lựa chọn phần tử; nó không tạo thêm nút con trong DOM.

**Phân biệt mã nguồn và DOM:** trình duyệt có thể tự bổ sung `html`, `head`, `body` nếu chúng bị lược bỏ trong mã nguồn; hoặc tự kết thúc, điều chỉnh vị trí các phần tử khi gặp cú pháp không hợp lệ. Ví dụ:

~~~html
<p>Đoạn đầu
<p>Đoạn tiếp theo</p>
~~~

Từ mã trên, trình duyệt phân tích thành **hai phần tử `p` anh em**: gặp `<p>` thứ hai làm phần tử `p` thứ nhất kết thúc. Không có một phần tử `p` nằm trong phần tử `p` kia. Đây là quy tắc của bộ phân tích HTML; đừng nhầm hành vi tự sửa lỗi với việc mã viết sai là an toàn.

Khi cần điều tra cấu trúc thật, mở **Developer Tools → Elements** (hoặc bảng tương đương trên trình duyệt) để xem DOM đã được phân tích, rồi so sánh với **View Source** để xem HTML nguồn.

## 8. Cấu trúc HTML vẫn có ích khi tải chậm hoặc gặp lỗi

Trong quá trình tải trang, trình duyệt có thể bắt đầu phân tích HTML trước khi toàn bộ tệp được nhận. Trong lúc đó, trình duyệt cũng có thể yêu cầu CSS, JavaScript, hình ảnh và các tài nguyên khác. Nội dung, liên kết và ý nghĩa của phần tử HTML không nên phụ thuộc hoàn toàn vào việc những tài nguyên ấy tải thành công.

Ví dụ:

~~~html
<main>
  <h1>Thông tin khóa học</h1>
  <p>Lịch học được cập nhật hằng tuần.</p>
  <a href="/lich-hoc">Xem lịch học</a>
  <img src="/images/lich-hoc.png"
       alt="Bảng tổng quan các buổi học trong tuần"
       width="640" height="360">
</main>
<script src="/scripts/tien-ich.js" defer></script>
~~~

- **Không tải được CSS:** nội dung vẫn có cấu trúc tiêu đề, đoạn văn và liên kết; trình duyệt thường sử dụng cách trình bày mặc định.
- **JavaScript tải lỗi hoặc chạy lỗi:** liên kết `<a href="...">` vẫn có đích điều hướng, vì khả năng đi đến trang khác được HTML cung cấp sẵn. Thuộc tính `defer` ở ví dụ giúp tệp script ngoài không chặn trình phân tích HTML trong lúc tải.
- **Ảnh tải lỗi hoặc chậm:** nội dung `alt` hỗ trợ truyền đạt ý nghĩa của ảnh; `width` và `height` giúp trình duyệt dự trù vùng hiển thị. Với thông tin quan trọng, nên trình bày dữ kiện cần đọc dưới dạng văn bản HTML thay vì chỉ đặt trong ảnh.
- **Người dùng sử dụng bàn phím hoặc trình đọc màn hình:** cấu trúc `h1`, `p`, `a` và ngôn ngữ tài liệu giúp họ hiểu và điều hướng nội dung tốt hơn một bố cục chỉ dựa vào phần tử `div` với kiểu dáng tùy chỉnh.

Điều này không bảo đảm trang luôn hiển thị tức thì: tệp CSS có thể ảnh hưởng thời điểm trình duyệt vẽ trang, và script không dùng `defer` hoặc `async` có thể làm chậm quá trình phân tích. Ý chính là **HTML phải mang sẵn nội dung và ngữ nghĩa cốt lõi** để trang vẫn có giá trị khi các lớp trình bày và tương tác bị gián đoạn.

## 9. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Mở `<strong>` rồi đóng `</em>` | Thẻ mở và đóng không khớp. | Kiểm tra đúng tên thẻ, đóng từ phần tử con ra phần tử cha. |
| Viết `<div />` trong tài liệu HTML | Nhầm cú pháp tự đóng của XML với HTML. | Dùng `<div></div>` cho phần tử thông thường. |
| Chứa `<ul>` bên trong `<p>` | Sai quy tắc nội dung của đoạn văn. | Kết thúc `p` rồi mới mở danh sách. |
| Chữ `<demo>` bị hiểu thành thẻ | Ký tự đặc biệt chưa được escape. | Viết `&lt;demo&gt;` khi muốn hiển thị nguyên văn. |
| Ảnh thông tin không có `alt` | Thiếu văn bản thay thế. | Viết `alt` mô tả thông tin ảnh truyền đạt. |
| Mọi thứ đều dùng `<div>`/`<span>` | Chưa chọn phần tử theo ngữ nghĩa. | Dùng `h1`–`h6` cho tiêu đề, `p` cho đoạn, `a` cho liên kết và các phần tử phù hợp khác. |
| Tưởng các cặp thẻ sai vẫn thành cây như đã gõ | Trình phân tích HTML có quy tắc tự sửa. | So sánh HTML nguồn với DOM trong Developer Tools và sửa cấu trúc gốc. |

## 10. Thực hành tự kiểm tra

### Bài 1 — Nhận diện cấu trúc

Cho đoạn mã:

~~~html
<p id="mo-dau">Mình học <strong>HTML</strong>.</p>
~~~

Hãy xác định: có bao nhiêu **phần tử**, có bao nhiêu **nút văn bản trực tiếp** bên trong `p`, phần tử nào là cha của `strong` và `id` có phải phần tử con không.

### Bài 2 — Sửa mã sai

Đoạn mã sau có lỗi lồng thẻ và thiếu thông tin thay thế cho hình ảnh:

~~~html
<p>Đọc <strong><em>cẩn thận</strong></em>.</p>
<img src="/media/so-do.svg">
~~~

Hãy sửa hai lỗi đó. Giả sử ảnh là “Sơ đồ cấu trúc bài học”.

### Bài 3 — Tạo trang nhỏ có thể sử dụng ngay

Tạo một tài liệu HTML hoàn chỉnh bằng tiếng Việt, trong đó có tiêu đề tab, một tiêu đề cấp một, một đoạn giới thiệu, một liên kết đến `/tai-lieu` và một hình ảnh có văn bản thay thế. Kiểm tra rằng liên kết vẫn có thể sử dụng khi không có CSS hoặc JavaScript, và giải thích phần tử nào mang ý nghĩa cho từng nội dung.

### Gợi ý và lời giải tự đối chiếu

**Bài 1:** Có **2 phần tử** là `p` và `strong`. Trong `p` có **2 nút văn bản trực tiếp**: `"Mình học "` và `"."`; phần tử `strong` có nút văn bản riêng `"HTML"`. `p` là cha của `strong`. `id` là thuộc tính của `p`, không phải một phần tử con.

**Bài 2:**

~~~html
<p>Đọc <strong><em>cẩn thận</em></strong>.</p>
<img src="/media/so-do.svg" alt="Sơ đồ cấu trúc bài học">
~~~

**Bài 3:** Đối chiếu với ví dụ trang hoàn chỉnh ở đầu bài. Cần có `<!doctype html>`, `<html lang="vi">`, `<head>` với `<meta charset="utf-8">` và `<title>`, sau đó `<body>` chứa các phần tử nội dung. Liên kết cần `href="/tai-lieu"`, ảnh cần `src` và `alt`; bản thân các phần tử có ngữ nghĩa HTML đã đáp ứng yêu cầu cốt lõi mà không cần thêm JavaScript.

## Ghi nhớ

- **Tài liệu** là toàn bộ trang HTML; **thẻ** là ký hiệu trong mã nguồn; **phần tử** là đơn vị cấu trúc mà trình duyệt nhận biết, có thể chứa văn bản và các phần tử con.
- Phần tử thường có thẻ mở, nội dung, thẻ đóng; **phần tử rỗng** như `img` và `meta` không có thẻ đóng. Thuộc tính nằm trong thẻ mở và mô tả phần tử.
- Quan hệ cha–con và quy tắc nội dung quyết định cấu trúc đúng. DOM được tạo qua quá trình phân tích nên có thể khác cách các thẻ sai được gõ trong mã nguồn.
- HTML đúng ngữ nghĩa đặt nền cho tính dễ tiếp cận, điều hướng và khả năng sử dụng khi CSS, JavaScript hoặc tài nguyên ngoài chưa sẵn sàng.
