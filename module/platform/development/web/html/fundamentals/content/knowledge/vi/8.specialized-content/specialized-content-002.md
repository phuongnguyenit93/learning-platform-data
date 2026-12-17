# `<cite>` và tên tác phẩm được nhắc tới

**Chương:** Nội dung chuyên biệt  
**Học phần:** WEB_HTML

Khi viết một bài học, một bài đánh giá phim hoặc một báo cáo nghiên cứu, ta thường nhắc đến **tên một tác phẩm**: sách, bài báo, bài hát, bộ phim, trò chơi, bức tranh, bài viết trên web hoặc chương trình máy tính. HTML cung cấp phần tử `<cite>` để đánh dấu **tựa đề của tác phẩm được dẫn chiếu hoặc được nhắc tới**.

Ví dụ, trong câu “Tôi đang đọc *Truyện Kiều* của Nguyễn Du”, tên tác phẩm là **Truyện Kiều**, còn **Nguyễn Du** là tên tác giả. Ta có thể viết:

```html
<p>Tôi đang đọc <cite>Truyện Kiều</cite> của Nguyễn Du.</p>
```

Phần tử `<cite>` giúp trình duyệt xây dựng DOM với ngữ nghĩa rõ ràng. Nó phù hợp với mục tiêu của WEB_HTML: viết tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, đồng thời dùng hợp lý cấu trúc trang, siêu dữ liệu, liên kết và nội dung đa phương tiện. Nội dung văn bản vẫn hữu ích ngay cả khi CSS, JavaScript hoặc một tài nguyên được liên kết tải chậm hay thất bại.

Sau bài học, bạn có thể:

- Xác định chính xác phần nào của câu là **tên tác phẩm** để bọc trong `<cite>`.
- Phân biệt `<cite>` với tên tác giả, nguồn xuất bản, đường dẫn và toàn bộ mục tài liệu tham khảo.
- Phân biệt phần tử `<cite>` với **thuộc tính `cite`** của `<blockquote>` và `<q>`.
- Kết hợp `<cite>` với `<a>`, `<blockquote>`, `<figure>`, `<figcaption>` và các phần tử ngữ nghĩa khác.
- Viết một tài liệu có dẫn nguồn dễ đọc, dễ truy cập và hiểu được khi liên kết hoặc tài nguyên bên ngoài không hoạt động.

## 1. `<cite>` đại diện cho điều gì?

Phần tử `<cite>` biểu diễn **tựa đề (title) của một tác phẩm**. Tác phẩm có thể được trích dẫn, được tham khảo như một nguồn hoặc chỉ được **nhắc qua** trong nội dung.

```html
<p>
  Trong buổi thảo luận, cả nhóm nhắc đến
  <cite>Truyện Kiều</cite>.
</p>
```

Dù không có đoạn trích hay đường dẫn đi kèm, việc dùng `<cite>` vẫn phù hợp vì văn bản bên trong là tên tác phẩm được nhắc đến.

Cú pháp cơ bản:

```html
<cite>Tên tác phẩm</cite>
```

`<cite>` thuộc nhóm **phrasing content**, vì vậy có thể xuất hiện trong đoạn văn, tiêu đề, mục danh sách và nhiều ngữ cảnh văn bản phù hợp:

```html
<p>Đã đọc: <cite>Sổ tay HTML minh họa</cite>.</p>

<li>
  Tài liệu tham khảo:
  <cite>Sổ tay HTML minh họa</cite>
</li>

<h2>Nhận xét về <cite>Bộ phim minh họa</cite></h2>
```

Các tên trong ví dụ mang tính minh họa, trừ những tác phẩm thực đã được nêu rõ như *Truyện Kiều*.

### 1.1. Tác phẩm có thể thuộc nhiều loại

| Loại tác phẩm | Ví dụ phần văn bản phù hợp với `<cite>` |
| --- | --- |
| Sách, tiểu thuyết, truyện, thơ | Tựa sách hoặc tên bài thơ |
| Bài nghiên cứu, bài báo, bài luận | Tựa của bài nghiên cứu hoặc bài báo cụ thể |
| Phim, chương trình truyền hình, vở kịch | Tên phim, chương trình hoặc vở diễn |
| Bài hát, bản nhạc | Tên bài hát hoặc tên tác phẩm âm nhạc |
| Tranh, tượng, triển lãm | Tên tác phẩm nghệ thuật hoặc tên triển lãm |
| Trang web, bài đăng trên web | Tên trang hoặc bài viết được nhắc tới |
| Trò chơi, phần mềm | Tên tác phẩm trò chơi hoặc chương trình được dẫn chiếu |

Ví dụ với các tiêu đề giả định:

```html
<p>
  Bài viết <cite>Những nguyên tắc của trang HTML</cite>
  giúp nhóm thống nhất cách đặt tiêu đề.
</p>

<p>
  Chúng tôi xem bộ phim <cite>Hành trình đến thư viện</cite>
  trong buổi sinh hoạt.
</p>

<p>
  Phần giới thiệu đề cập đến bức tranh
  <cite>Khu vườn mùa hạ</cite>.
</p>
```

Các ví dụ trên mô tả cách **đánh dấu tựa đề**, không khẳng định các tác phẩm giả định tồn tại hoặc đang được xuất bản tại một địa chỉ nào.

### 1.2. `<cite>` không có nghĩa là “mọi chữ nhắc đến nguồn”

Cùng một câu có thể chứa tên tác phẩm, tên tác giả, năm xuất bản, nhà xuất bản và liên kết. Chỉ phần **tên tác phẩm** thường được đặt trong `<cite>`:

```html
<p>
  Nguyễn Du là tác giả của <cite>Truyện Kiều</cite>.
</p>
```

Không nên viết:

```html
<!-- Sai mục đích: tên người không phải tựa tác phẩm -->
<p><cite>Nguyễn Du</cite> là tác giả của Truyện Kiều.</p>
```

Cũng không nên bọc toàn bộ dữ liệu thư mục trong một `<cite>`:

```html
<!-- Không thể hiện đúng ranh giới tên tác phẩm -->
<p>
  <cite>
    Ban biên soạn. Sổ tay HTML minh họa. Nhà xuất bản Ví dụ. 2025.
  </cite>
</p>
```

Cách rõ ràng hơn:

```html
<p>
  Ban biên soạn (2025).
  <cite>Sổ tay HTML minh họa</cite>.
  Nhà xuất bản Ví dụ.
</p>
```

**Điểm cần nhớ:** `<cite>` không tự tạo một mục tài liệu tham khảo hoàn chỉnh. Để một nguồn có thể kiểm tra được, tác giả có thể cần bổ sung **tên người/đơn vị, thời điểm, nơi xuất bản, URL, mã định danh hoặc trang trích dẫn** theo chuẩn dẫn nguồn đang dùng. Những dữ liệu đó đặt ở những vị trí văn bản phù hợp bên ngoài `<cite>`, hoặc trong các phần tử HTML khác khi chúng có ngữ nghĩa riêng.

## 2. Tên tác phẩm khác tên người, nội dung trích dẫn và nhan đề của chính trang

Xem câu minh họa:

> Theo tác giả Nguyễn Văn A, bài viết “Thiết kế một trang dễ đọc” giải thích tại sao cấu trúc nội dung quan trọng.

Trong câu này, **“Thiết kế một trang dễ đọc”** là tên tác phẩm; **“Nguyễn Văn A”** là tên tác giả. Nếu bài viết được nhắc đến thực sự tồn tại trong ngữ cảnh tài liệu, đoạn HTML thích hợp là:

```html
<p>
  Theo tác giả Nguyễn Văn A, bài viết
  <cite>Thiết kế một trang dễ đọc</cite>
  giải thích tại sao cấu trúc nội dung quan trọng.
</p>
```

Tên người, vai trò “tác giả”, cụm “bài viết” và nội dung nhận xét không thuộc `<cite>`.

Một tiêu đề hiển thị của **chính tài liệu HTML** thường được đánh dấu bằng `<title>` trong `<head>` và heading như `<h1>` trong `<body>`; **không bắt buộc** phải bọc heading đó trong `<cite>`:

```html
<head>
  <title>Cẩm nang HTML | Thư viện mẫu</title>
</head>
<body>
  <main>
    <h1>Cẩm nang HTML</h1>
    <p>
      Phần này nhắc lại các ví dụ từ
      <cite>Sổ tay HTML minh họa</cite>.
    </p>
  </main>
</body>
```

Trong ví dụ này, `<h1>` đặt tiêu đề cho **trang đang đọc**; `<cite>` đánh dấu tên của **một tác phẩm khác được nhắc tới**. Khi trang đang viết đánh giá chính một cuốn sách hoặc một bộ phim, việc tên tác phẩm xuất hiện trong heading là điều có thể xảy ra; hãy ưu tiên cấu trúc heading đúng, rồi dùng `<cite>` nếu muốn đánh dấu riêng phần tên tác phẩm.

### 2.1. Tên tổ chức hay nhãn chuyên mục có phải tác phẩm?

Không tự động. Chẳng hạn:

- “Phòng Kỹ thuật” là tên đơn vị; không phải tựa tác phẩm.
- “Nguyễn Văn A” là tên người; không phải tựa tác phẩm.
- “Mục Tin tức” có thể chỉ là nhãn điều hướng; không nhất thiết là tên một tác phẩm.
- “Nhật ký dự án tháng Mười” **có thể** là tựa của một bài viết cụ thể, nếu ngữ cảnh xác nhận đó là tên tác phẩm.

Cần xem **ý nghĩa thực của chuỗi văn bản**, không chỉ nhìn vào việc nó viết hoa hay in nghiêng.

## 3. Khác biệt giữa `<cite>` và các phần tử dễ nhầm

| Phần tử hoặc thuộc tính | Mục đích | Ví dụ dùng đúng |
| --- | --- | --- |
| `<cite>` | Đánh dấu **tên tác phẩm** | `<cite>Truyện Kiều</cite>` |
| `<em>` | Nhấn mạnh về ngữ nghĩa đối với một từ/cụm từ | `<em>Phải</em> kiểm tra lại dữ liệu.` |
| `<strong>` | Diễn đạt mức độ quan trọng, nghiêm trọng hoặc khẩn cấp | `<strong>Cảnh báo:</strong> Chưa lưu.` |
| `<i>` | Đoạn văn khác với văn bản xung quanh về giọng điệu/quy ước, nếu có lý do ngữ nghĩa phù hợp | `<i lang="la">in vitro</i>` |
| `<q>` | Đánh dấu **nội dung trích dẫn ngắn** nằm trong dòng | `<q>Nội dung ví dụ.</q>` |
| `<blockquote>` | Đánh dấu **khối nội dung trích dẫn** | `<blockquote><p>Đoạn ví dụ.</p></blockquote>` |
| `<a href="...">` | Tạo liên kết có đích truy cập | `<a href="/sach">Xem sách</a>` |
| `cite="..."` trên `<blockquote>` hoặc `<q>` | Chỉ **URL nguồn** liên quan đến lời trích | `<q cite="https://example.org/">...</q>` |
| `<title>` | Tiêu đề của tài liệu HTML trong `<head>` | `<title>Trang chủ</title>` |

### 3.1. `<cite>` không chỉ là cách in nghiêng

Trình duyệt thường có CSS mặc định làm văn bản trong `<cite>` **nghiêng**. Nhưng chữ nghiêng chỉ là **kiểu trình bày**, không quyết định ý nghĩa.

```html
<p>Tôi đề xuất đọc <cite>Sổ tay HTML minh họa</cite>.</p>
```

Nếu thiết kế cần văn bản đứng, bạn vẫn có thể viết:

```html
<style>
  cite {
    font-style: normal;
  }
</style>
```

Sau khi đổi CSS, `<cite>` vẫn biểu diễn **tên tác phẩm** trong DOM. Ngược lại, viết `<span style="font-style: italic">...</span>` chỉ làm chữ nghiêng mà **không** tự tạo ngữ nghĩa “tên tác phẩm”.

### 3.2. `<em>` thể hiện nhấn mạnh, không phải tựa sách

So sánh:

```html
<p>Tôi <em>thật sự</em> muốn đọc cuốn sách đó.</p>

<p>Tôi đang đọc <cite>Truyện Kiều</cite>.</p>
```

`<em>` được chọn vì muốn đặt trọng âm/ngữ nghĩa nhấn mạnh vào “thật sự”. `<cite>` được chọn vì “Truyện Kiều” là tựa tác phẩm.

Nếu vừa cần đánh dấu tên tác phẩm vừa cần nhấn mạnh trong một câu, hai lớp ý nghĩa có thể kết hợp tùy ngữ cảnh, nhưng không nên lồng thêm thẻ chỉ để tạo chữ nghiêng hoặc chữ đậm.

### 3.3. `<q>` chứa lời trích; `<cite>` chứa tên tác phẩm

Một **tựa sách** không giống **câu văn trích từ sách**:

```html
<p>
  Trong tài liệu mẫu có câu:
  <q>Hãy để cấu trúc tài liệu dẫn đường cho người đọc.</q>
</p>

<p>
  Câu này nằm trong
  <cite>Sổ tay HTML minh họa</cite>.
</p>
```

Ở đây, `<q>` chứa lời được dẫn lại, còn `<cite>` chứa tựa tác phẩm. Lời trích trong ví dụ là câu được sáng tác cho bài học.

`<q>` thường được trình duyệt hiển thị với dấu ngoặc trích dẫn theo ngôn ngữ và kiểu trình bày. Không đặt dấu nháy thủ công bên trong `<q>` chỉ để tạo thêm một cặp dấu trích dẫn giống dấu trình duyệt tự thêm.

### 3.4. `<a>` tạo liên kết, `<cite>` định danh tựa tác phẩm

`<cite>` **không tự nhấp được** và cũng không tự xác định URL nguồn:

```html
<p>Đọc thêm <cite>Sổ tay HTML minh họa</cite>.</p>
```

Khi muốn cho người dùng mở tác phẩm, kết hợp với một liên kết thật:

```html
<p>
  Đọc thêm
  <a href="https://example.org/tai-lieu/so-tay-html">
    <cite>Sổ tay HTML minh họa</cite>
  </a>.
</p>
```

Đây là **URL ví dụ**, không phải cam kết rằng trang web này có nội dung thực. Phần `<a>` tạo hành vi điều hướng, còn `<cite>` đánh dấu tên tác phẩm. Bạn cũng có thể đặt `<a>` bên trong `<cite>` khi cấu trúc hợp lệ; điều quan trọng là ranh giới tên tác phẩm và nội dung liên kết phải rõ.

Tên liên kết cần mô tả đúng đích đến. “Sổ tay HTML minh họa” thường hữu ích hơn “bấm vào đây”, vì người dùng công nghệ hỗ trợ có thể duyệt danh sách liên kết mà không cần nghe toàn câu bao quanh.

## 4. Phân biệt thẻ `<cite>` với thuộc tính `cite`

Cả hai cùng viết là “cite” nhưng khác **cú pháp, nơi dùng và chức năng**.

### 4.1. Thẻ `<cite>` hiển thị tên tác phẩm

```html
<p>Tên nguồn: <cite>Sổ tay HTML minh họa</cite>.</p>
```

Trong DOM, trình duyệt tạo một phần tử `cite` có nội dung văn bản. Người đọc nhìn thấy tựa tác phẩm.

### 4.2. Thuộc tính `cite` cung cấp URL của nguồn trích

Một số phần tử như `<blockquote>` và `<q>` có thuộc tính `cite`. Giá trị của thuộc tính này là **URL trỏ tới nguồn** hoặc thông tin giải thích nguồn của đoạn trích, không phải tên tác phẩm được hiển thị như văn bản.

```html
<blockquote cite="https://example.org/tai-lieu/so-tay-html">
  <p>Hãy để cấu trúc tài liệu dẫn đường cho người đọc.</p>
</blockquote>
```

Khác biệt:

| | Phần tử `<cite>` | Thuộc tính `cite="..."` |
| --- | --- | --- |
| Vị trí | Thẻ HTML có nội dung giữa thẻ mở và đóng | Nằm trong thẻ mở của phần tử hỗ trợ, ví dụ `blockquote` |
| Dữ liệu chính | Tên tác phẩm đọc được | URL nguồn |
| Tự hiển thị trên trang? | Có, vì chứa văn bản | Không tự hiển thị URL hay tên nguồn |
| Tự tạo liên kết? | Không | Không |
| Có thể dùng chung? | Có | Có |

**Lưu ý:** Việc cung cấp `cite="https://..."` không khiến trình duyệt tự thêm tên tác phẩm dưới câu trích, không tự hiện danh mục tài liệu tham khảo và không bảo đảm người dùng trình đọc màn hình sẽ được nghe URL. Nếu cần dẫn nguồn nhìn thấy được, hãy đặt phần ghi nguồn bằng văn bản/đường dẫn ở vị trí thích hợp.

### 4.3. Ví dụ hoàn chỉnh: trích dẫn với tên tác phẩm và liên kết nguồn

```html
<figure>
  <blockquote cite="https://example.org/tai-lieu/so-tay-html">
    <p>
      Hãy để cấu trúc tài liệu dẫn đường cho người đọc.
    </p>
  </blockquote>

  <figcaption>
    Trích từ
    <a href="https://example.org/tai-lieu/so-tay-html">
      <cite>Sổ tay HTML minh họa</cite>
    </a>,
    Ban biên soạn.
  </figcaption>
</figure>
```

Những việc xảy ra ở đây:

1. `<blockquote>` đánh dấu nội dung là **trích dẫn dạng khối**.
2. `cite` trên `<blockquote>` chứa URL nguồn cho máy xử lý, khi cần.
3. `<figure>` gom phần trích dẫn và phần chú thích thành một đơn vị nội dung.
4. `<figcaption>` hiển thị nguồn cho người đọc.
5. `<cite>` trong `<figcaption>` chỉ chứa **tên tác phẩm**.
6. `<a>` giúp người dùng mở tài liệu, nếu URL còn hoạt động.

Các tiêu đề, nội dung câu trích và URL trong ví dụ là **giả định để thực hành HTML**. Trong sản phẩm thực, phải dùng thông tin có thật đã được xác minh; tránh tạo nguồn trích dẫn không tồn tại.

### 4.4. Trích dẫn ngắn trong câu

```html
<p>
  Nhóm ghi lại câu
  <q cite="https://example.org/tai-lieu/so-tay-html">
    Cấu trúc là cơ sở của một tài liệu dễ đọc.
  </q>
  từ
  <a href="https://example.org/tai-lieu/so-tay-html">
    <cite>Sổ tay HTML minh họa</cite>
  </a>.
</p>
```

Phần tử `<q>` bao quanh **lời trích ngắn**. Thuộc tính `cite` chỉ URL; `<cite>` bao quanh tựa nguồn; `<a>` cung cấp đường đi đến nguồn. Các thành phần làm những việc khác nhau nên không cần thay thế lẫn nhau.

## 5. Sử dụng `<cite>` khi dẫn các loại tác phẩm khác nhau

### 5.1. Sách và tài liệu tham khảo

Đoạn thông thường:

```html
<p>
  Bài học tham khảo
  <cite>Sổ tay HTML minh họa</cite>
  để thảo luận về cấu trúc trang.
</p>
```

Một mục trong danh sách tài liệu:

```html
<section aria-labelledby="tai-lieu">
  <h2 id="tai-lieu">Tài liệu tham khảo</h2>

  <ol>
    <li>
      Ban biên soạn (2025).
      <cite>Sổ tay HTML minh họa</cite>.
      Nhà xuất bản Ví dụ.
    </li>
    <li>
      Nguyễn Văn B (2024).
      <cite>Ngữ nghĩa cho người mới học web</cite>.
      Tạp chí minh họa.
    </li>
  </ol>
</section>
```

Thông tin tên người, năm và nhà xuất bản được đặt bên ngoài `<cite>` để **ranh giới tựa tác phẩm** chính xác. Dữ liệu trong ví dụ là hư cấu; nếu biên soạn tài liệu học thuật thực, cần chuẩn hóa mục thư mục theo yêu cầu của hệ thống trích dẫn đang áp dụng.

### 5.2. Bài viết trên web

```html
<p>
  Nhóm đã sử dụng các ý tưởng từ bài viết
  <a href="https://example.org/bai-viet/van-ban-de-doc">
    <cite>Viết văn bản dễ đọc trên web</cite>
  </a>
  khi thiết kế phần giới thiệu.
</p>
```

Tên tác phẩm ở đây là tựa **bài viết**. Tên miền của website có thể là nguồn xuất bản, nhưng đừng tự coi mọi tên miền hoặc tên tổ chức là tựa của tác phẩm cần đặt trong `<cite>`.

Khi dùng một website như một tác phẩm tổng thể, `<cite>` cũng có thể đánh dấu **tên website** đang được nhắc đến. Cần xét ngữ cảnh: đang nhắc tác phẩm web có tên riêng, tên tác giả, hay chỉ mô tả một địa chỉ kỹ thuật?

### 5.3. Tác phẩm nghe nhìn và nghệ thuật

```html
<p>
  Tuần này câu lạc bộ thảo luận bộ phim
  <cite>Hành trình đến thư viện</cite>.
</p>

<p>
  Triển lãm giới thiệu tác phẩm
  <cite>Khu vườn mùa hạ</cite>.
</p>

<p>
  Buổi trình diễn mở đầu bằng bản nhạc
  <cite>Giai điệu của trang giấy</cite>.
</p>
```

Các tựa đề trên là giả định. Ngữ nghĩa `<cite>` không phụ thuộc việc tác phẩm được **đọc, xem, nghe hay tương tác**; điều kiện quyết định là nội dung đánh dấu có đúng là **tựa tác phẩm** hay không.

### 5.4. Tên phần mềm và trò chơi

```html
<p>
  Nhóm thử nghiệm trò chơi
  <cite>Thành phố mô phỏng</cite>
  trong giờ thiết kế tương tác.
</p>
```

Nếu bạn đang nói về **tựa một trò chơi hoặc chương trình như một tác phẩm** được nhắc tới, `<cite>` có thể phù hợp. Nếu đang ghi tên một nút, một lệnh, một biến, đường dẫn tệp hoặc đoạn mã nguồn, hãy chọn các phần tử tương ứng như `<button>`, `<code>` hoặc văn bản thường. Không dùng `<cite>` chỉ vì chuỗi chữ trông giống tên sản phẩm.

### 5.5. Tên tác phẩm trong chú thích ảnh

```html
<figure>
  <img
    src="/images/khu-vuon.jpg"
    alt="Tranh minh họa một khu vườn có lối đi và hàng cây"
    width="640"
    height="400"
  >
  <figcaption>
    <cite>Khu vườn mùa hạ</cite> — tranh minh họa của
    Nguyễn Văn C.
  </figcaption>
</figure>
```

`<figure>` và `<figcaption>` giúp kết nối hình với chú thích. Tên tranh ở trong `<cite>`; tên tác giả ở ngoài. `alt` mô tả **thông tin hình ảnh** cho người dùng không nhìn thấy ảnh hoặc khi ảnh không tải; tên tranh trong chú thích **không tự thay thế** văn bản `alt`.

Trong trường hợp ảnh chỉ mang tính trang trí và toàn bộ thông tin đã được cung cấp ở chỗ khác, có thể cân nhắc `alt=""`. Việc chọn `alt` phụ thuộc chức năng thực tế của ảnh, không đơn thuần do ảnh có nằm trong `<figure>` hay không.

## 6. Ví dụ tài liệu hoàn chỉnh: bài giới thiệu và danh mục nguồn

Ví dụ sau là một trang HTML độc lập. Các tác phẩm, tác giả, nhà xuất bản và URL thuộc phần minh họa. Bạn có thể lưu vào tệp `.html`, mở trong trình duyệt và quan sát cả phần nội dung lẫn cấu trúc DOM.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cách dẫn tên tác phẩm trong HTML</title>
</head>
<body>
  <header>
    <p><a href="/">Thư viện bài học</a></p>
    <nav aria-label="Điều hướng chính">
      <a href="/html">HTML</a>
      <a href="/bai-tap">Bài tập</a>
    </nav>
  </header>

  <main id="noi-dung">
    <article aria-labelledby="tieu-de-bai">
      <header>
        <h1 id="tieu-de-bai">Dẫn tên tác phẩm đúng ngữ nghĩa</h1>
        <p>
          Cập nhật:
          <time datetime="2026-12-16">16/12/2026</time>
        </p>
      </header>

      <p>
        Khi nói về một tác phẩm, có thể dùng
        <cite>Sổ tay HTML minh họa</cite>
        để đánh dấu tên tác phẩm.
      </p>

      <section aria-labelledby="doan-trich">
        <h2 id="doan-trich">Một đoạn trích minh họa</h2>

        <figure>
          <blockquote cite="https://example.org/tai-lieu/so-tay-html">
            <p>
              Hãy để cấu trúc tài liệu dẫn đường cho người đọc.
            </p>
          </blockquote>

          <figcaption>
            Trích từ
            <a href="https://example.org/tai-lieu/so-tay-html">
              <cite>Sổ tay HTML minh họa</cite>
            </a>,
            Ban biên soạn.
          </figcaption>
        </figure>
      </section>

      <section aria-labelledby="tai-lieu-tham-khao">
        <h2 id="tai-lieu-tham-khao">Tài liệu tham khảo</h2>
        <ol>
          <li>
            Ban biên soạn (2025).
            <a href="https://example.org/tai-lieu/so-tay-html">
              <cite>Sổ tay HTML minh họa</cite>
            </a>.
            Nhà xuất bản Ví dụ.
          </li>
          <li>
            Nguyễn Văn B (2024).
            <cite>Ngữ nghĩa cho người mới học web</cite>.
            Tạp chí minh họa.
          </li>
        </ol>
      </section>

      <footer>
        <p>Nội dung minh họa cho bài học về HTML ngữ nghĩa.</p>
      </footer>
    </article>
  </main>

  <footer>
    <p><small>© 2026 Thư viện bài học.</small></p>
  </footer>
</body>
</html>
```

### Phân tích từng lớp ngữ nghĩa

1. **`<html lang="vi">`:** khai báo ngôn ngữ chính giúp trình duyệt và công nghệ hỗ trợ xử lý văn bản.
2. **`<head>`:** chứa siêu dữ liệu và `<title>`, khác với `<header>` hiển thị nội dung mở đầu.
3. **`<main>` và `<article>`:** mô tả vùng nội dung chính và một bài viết độc lập.
4. **`<h1>` và `<h2>`:** thể hiện hệ thống tiêu đề của trang; `<cite>` không thay thế heading.
5. **`<blockquote>`:** đánh dấu đoạn văn trích dẫn dạng khối; `cite="..."` là URL nguồn cho máy.
6. **`<figcaption>`:** hiển thị ghi nguồn mà người đọc thấy được, gồm liên kết và tên tác phẩm đánh dấu bằng `<cite>`.
7. **`<ol>` và `<li>`:** tạo một danh sách nguồn có thứ tự. `<cite>` chỉ là **một phần** trong mỗi mục tài liệu tham khảo.
8. **`<time datetime="...">`:** biểu diễn ngày tháng có dạng máy đọc được; không phải tên tác phẩm.

Nếu CSS chưa tải, tài liệu vẫn thể hiện rõ tiêu đề, đoạn văn, trích dẫn và danh mục nguồn. Nếu tài nguyên tại URL minh họa không tồn tại, **tựa tác phẩm và thông tin mô tả vẫn còn trong HTML**, nhưng người dùng sẽ không thể mở nguồn đó. Với tài liệu thực, phải kiểm tra URL và độ tin cậy của thông tin trước khi phát hành.

## 7. DOM, khả năng tiếp cận và việc hiển thị nguồn

### 7.1. `<cite>` tạo một phần tử trong DOM

Trình duyệt đọc:

```html
<p>Đọc <cite>Sổ tay HTML minh họa</cite> để tìm hiểu.</p>
```

và tạo cấu trúc tương ứng:

```text
p
├── #text "Đọc "
├── cite
│   └── #text "Sổ tay HTML minh họa"
└── #text " để tìm hiểu."
```

Bạn có thể thử trong Console:

```js
const tenTacPham = document.querySelector("cite");

console.log(tenTacPham.tagName);    // "CITE"
console.log(tenTacPham.textContent); // "Sổ tay HTML minh họa"
```

**Lưu ý:** `tagName` của phần tử HTML thường trả về dạng viết hoa trong tài liệu HTML. Đoạn Console lấy **phần tử `<cite>` đầu tiên** của trang đang kiểm tra; kết quả phụ thuộc vào HTML thử nghiệm cụ thể.

### 7.2. `<cite>` không tự bảo đảm truy cập được nguồn

Một trình đọc màn hình có thể tiếp nhận văn bản và ngữ nghĩa theo cách phụ thuộc trình duyệt/công nghệ hỗ trợ. Không nên dựa vào **màu sắc hoặc chữ nghiêng** là tín hiệu duy nhất để người đọc hiểu đó là tác phẩm nào.

Nếu việc mở nguồn là cần thiết, hãy tạo **liên kết có tên rõ ràng**:

```html
<p>
  Nguồn tham khảo:
  <a href="https://example.org/tai-lieu/so-tay-html">
    <cite>Sổ tay HTML minh họa</cite>
  </a>.
</p>
```

Nếu cần nhận biết tác giả hoặc năm, thêm chúng vào văn bản ngay cạnh tựa tác phẩm. Việc dùng `<cite>` chỉ cung cấp **ý nghĩa của tên tác phẩm**, không tự đáp ứng đầy đủ mọi yêu cầu học thuật hay kiểm chứng nguồn.

### 7.3. Dẫn nguồn phải phù hợp khi trình duyệt tải chậm hoặc gặp lỗi

Tài liệu có cấu trúc rõ ràng cần đáp ứng:

- Tựa tác phẩm **được viết thành văn bản thật** trong HTML, không chỉ là ảnh chụp bìa sách.
- Thông tin nguồn quan trọng nằm trong nội dung người dùng đọc được, không chỉ trong thuộc tính `cite`.
- Liên kết sử dụng `<a href="...">` với văn bản mô tả, không bắt buộc JavaScript mới điều hướng được.
- Khi một tệp CSS lỗi, `<cite>` vẫn là phần tử ngữ nghĩa và danh sách tham khảo vẫn đọc được.
- Khi một liên kết lỗi, người đọc vẫn thấy **tên tác phẩm, tác giả và năm** để có thể tra cứu bằng cách khác.
- Nếu hiển thị bìa sách, hình minh họa hoặc ảnh tác phẩm, dùng `alt` phù hợp với mục đích của ảnh.

Điều này liên hệ trực tiếp với mục tiêu WEB_HTML: **viết HTML đủ ngữ nghĩa trước**, để DOM có cấu trúc đúng và nội dung chính không biến mất chỉ vì tài nguyên khác chưa tải.

### 7.4. Cần phân biệt hai cách “dẫn nguồn”

**Dẫn chiếu tác phẩm trong câu:**

```html
<p>Tác phẩm <cite>Sổ tay HTML minh họa</cite> trình bày chủ đề này.</p>
```

**Dẫn nguồn có thể kiểm chứng:**

```html
<p>
  Ban biên soạn (2025).
  <a href="https://example.org/tai-lieu/so-tay-html">
    <cite>Sổ tay HTML minh họa</cite>
  </a>.
  Nhà xuất bản Ví dụ.
</p>
```

Cả hai đều có thể dùng `<cite>`, nhưng trường hợp thứ hai còn cần dữ liệu thư mục và liên kết. **`<cite>` là phần tử ngữ nghĩa, không phải một hệ thống trích dẫn tự động.**

## 8. Các lỗi thường gặp

| Viết dễ gây lỗi | Vấn đề | Cách sửa |
| --- | --- | --- |
| `<cite>Nguyễn Du</cite>` khi đang nói về tác giả | Tên người không phải tựa tác phẩm. | Viết `Nguyễn Du` là văn bản thường; dùng `<cite>Truyện Kiều</cite>` cho tên tác phẩm. |
| `<cite>Ban biên soạn (2025). Sổ tay HTML. NXB Ví dụ.</cite>` | Bọc cả mục thư mục thay vì riêng tựa tác phẩm. | Đưa tên, năm, nhà xuất bản ra ngoài `<cite>`. |
| `<cite>Nhấn để tiếp tục</cite>` | Nhãn hành động không phải tựa tác phẩm. | Dùng `<button>` hoặc `<a>` theo hành vi thực tế. |
| Dùng `<cite>` để in nghiêng một từ | Nhầm ngữ nghĩa với CSS. | Dùng CSS hoặc phần tử mang ngữ nghĩa đúng như `<em>` khi cần nhấn mạnh. |
| Dùng `<em>` chỉ vì đó là tựa phim | `<em>` là nhấn mạnh, không chuyên cho tên tác phẩm. | Dùng `<cite>` nếu đang nhắc tựa tác phẩm. |
| Dùng `<blockquote cite="Tên sách">` | Thuộc tính `cite` cần URL, không phải tên sách. | Dùng URL trong thuộc tính; viết tên sách trong `<cite>` hiển thị ở phần ghi nguồn. |
| Chỉ ghi `cite="https://..."` rồi nghĩ nguồn đã hiển thị | Thuộc tính không tự tạo dòng ghi nguồn hoặc liên kết. | Thêm văn bản nguồn và `<a>` trong nội dung. |
| `<cite href="/tai-lieu">Sổ tay HTML</cite>` | `<cite>` không có thuộc tính `href` dành cho điều hướng. | Dùng `<a href="/tai-lieu"><cite>...</cite></a>`. |
| Tựa tác phẩm chỉ nằm trong thuộc tính `title` | Tooltip không thay thế thông tin quan trọng có thể đọc được. | Viết tựa tác phẩm vào nội dung văn bản, có thể bọc `<cite>`. |
| Tựa trong ảnh bìa, không có văn bản | Khi ảnh lỗi, tên tác phẩm có thể mất. | Đưa tựa vào văn bản và cung cấp `alt` phù hợp cho ảnh. |
| Dẫn URL giả trong tài liệu xuất bản thật | Người đọc không kiểm chứng được nguồn. | Xác minh tác phẩm, tác giả và đường dẫn trước khi phát hành. |

### Ghi chú về kiểu chữ

Một số quy tắc trình bày xuất bản dùng *chữ nghiêng* cho tên sách và “dấu ngoặc kép” cho tên bài báo hoặc bài hát. Đây là **quy ước biên tập**, có thể thay đổi theo tổ chức hoặc ngôn ngữ. Quyết định dùng `<cite>` của HTML dựa trên việc đoạn văn có phải **tên tác phẩm** hay không, không phụ thuộc việc quy tắc trình bày quy định nghiêng hay đặt trong ngoặc.

## 9. Bài thực hành

Các nguồn và tựa đề được gắn nhãn *minh họa* trong phần bài tập là giả định. Không cần tìm trên Internet để giải bài.

### Bài 1 — Chọn đúng ranh giới của `<cite>`

Cho câu:

> Nhà nghiên cứu An Bình viết bài “Đọc tài liệu có cấu trúc” vào năm 2024.

Giả định “Đọc tài liệu có cấu trúc” là tựa một bài nghiên cứu. Hãy viết một đoạn HTML dùng `<cite>` đúng vị trí, giữ tên tác giả và năm ngoài phần tử đó.

### Bài 2 — Đọc đoạn mã và phát hiện lỗi

```html
<p>
  <cite>Nhóm biên soạn</cite>
  đã đăng
  <em>Sổ tay HTML minh họa</em>.
</p>
```

Hãy nêu hai điểm chưa phù hợp với ý nghĩa của `<cite>` và `<em>`, rồi sửa lại.

### Bài 3 — So sánh phần tử và thuộc tính

Xét đoạn mã:

```html
<blockquote cite="https://example.org/bai-viet/nguon">
  <p>Đây là câu trích minh họa.</p>
</blockquote>

<p>Trích từ <cite>Bài viết minh họa</cite>.</p>
```

Trả lời:

1. URL đang nằm ở đâu?
2. Tựa tác phẩm đang nằm ở đâu?
3. Nếu muốn người dùng nhấp vào tựa để mở nguồn, bạn thêm gì?
4. Nếu URL không hoạt động, thông tin nào vẫn đọc được từ HTML?

### Bài 4 — Tạo mục tài liệu tham khảo

Bạn có dữ liệu giả định:

- Tác giả: Lê Minh.
- Năm xuất bản: 2023.
- Tựa: *Viết trang web rõ nghĩa*.
- Nhà xuất bản: Nhà xuất bản Ví dụ.
- URL: `https://example.org/sach/trang-ro-nghia`.

Hãy tạo một `<li>` đặt trong danh sách `<ol>`. Yêu cầu: tên tác phẩm nằm trong `<cite>`, tựa có liên kết `<a>`, thông tin khác ở ngoài `<cite>`.

### Bài 5 — Đánh dấu tác phẩm trong chú thích ảnh

Một ảnh minh họa bức tranh giả định *Vườn sáng*, tác giả Mai Hoa. Hãy dùng `<figure>`, `<img>` và `<figcaption>`; đánh dấu tên tranh bằng `<cite>`, giữ tên họa sĩ ngoài `<cite>`. Chọn nội dung `alt` giúp người dùng hiểu ảnh.

---

## 10. Đáp án tự đối chiếu

### Đáp án bài 1

```html
<p>
  Nhà nghiên cứu An Bình viết bài
  <cite>Đọc tài liệu có cấu trúc</cite>
  vào năm 2024.
</p>
```

Tựa tác phẩm là “Đọc tài liệu có cấu trúc”; tên tác giả và năm không thuộc tên tác phẩm nên nằm ngoài `<cite>`.

### Đáp án bài 2

- `<cite>Nhóm biên soạn</cite>` không phù hợp vì đây là **tên đơn vị tác giả**, không phải tựa tác phẩm.
- `<em>Sổ tay HTML minh họa</em>` chỉ diễn đạt nhấn mạnh. Trong ngữ cảnh đang nêu tựa tài liệu, `<cite>` chính xác hơn.

Sửa:

```html
<p>
  Nhóm biên soạn đã đăng
  <cite>Sổ tay HTML minh họa</cite>.
</p>
```

### Đáp án bài 3

1. URL nằm trong **thuộc tính `cite` của `<blockquote>`**.
2. Tựa nằm trong **phần tử `<cite>`** của đoạn ghi nguồn.
3. Bọc tựa trong `<a href="https://example.org/bai-viet/nguon">...</a>` để tạo liên kết.
4. Khi URL lỗi, đoạn trích và tựa “Bài viết minh họa” vẫn hiện trong HTML. Tuy nhiên, nguồn không còn mở được qua đường dẫn đó; cần URL chính xác trong sản phẩm thực.

Ví dụ cập nhật:

```html
<p>
  Trích từ
  <a href="https://example.org/bai-viet/nguon">
    <cite>Bài viết minh họa</cite>
  </a>.
</p>
```

### Đáp án bài 4

```html
<ol>
  <li>
    Lê Minh (2023).
    <a href="https://example.org/sach/trang-ro-nghia">
      <cite>Viết trang web rõ nghĩa</cite>
    </a>.
    Nhà xuất bản Ví dụ.
  </li>
</ol>
```

`<a>` mang đích điều hướng; `<cite>` chỉ chứa tựa; phần thư mục còn lại ở ngoài. Đây là dữ liệu giả định.

### Đáp án bài 5

```html
<figure>
  <img
    src="/images/vuon-sang.jpg"
    alt="Bức tranh có ánh nắng chiếu qua hàng cây trong khu vườn"
    width="640"
    height="420"
  >
  <figcaption>
    <cite>Vườn sáng</cite> — tranh của Mai Hoa.
  </figcaption>
</figure>
```

Văn bản `alt` mô tả thông tin thị giác của ảnh; chú thích nêu tựa tác phẩm và tác giả. `width`/`height` giúp trình duyệt dự trù khu vực ảnh trong lúc tải. Khi ảnh lỗi, người đọc vẫn có thể đọc tên tranh và tác giả trong `<figcaption>`.

## 11. Quy trình tự kiểm tra khi dùng `<cite>`

Trước khi hoàn thành một đoạn HTML có nhắc đến tác phẩm, hãy kiểm tra lần lượt:

1. **Đoạn văn mình định bọc có thật là tên tác phẩm không?** Nếu là tên tác giả, nhãn UI hay một từ cần nhấn mạnh, chọn cách biểu diễn khác.
2. **Ranh giới đã chính xác chưa?** Chỉ tên tác phẩm ở trong `<cite>`, trừ khi chính tên tác phẩm có chứa những thành phần đó.
3. **Có đang nhầm thẻ `<cite>` với thuộc tính `cite` không?** Một bên biểu diễn tên tác phẩm, bên kia thường là URL nguồn cho phần tử trích dẫn.
4. **Người dùng có thấy thông tin nguồn quan trọng không?** Không chỉ dựa vào một thuộc tính URL vô hình.
5. **Nếu nguồn cần truy cập, đã có `<a href="...">` đúng chưa?** `<cite>` không tự biến chữ thành liên kết.
6. **Khi CSS, ảnh hoặc JavaScript gặp lỗi, thông tin chính còn đọc được không?** Tựa tác phẩm, tác giả và liên kết cần được đặt trong HTML có ngữ nghĩa.
7. **Dữ liệu nguồn đã được xác minh chưa?** Không xuất bản tác giả, năm, trích dẫn hoặc URL giả định như thông tin thực.

`<cite>` là một phần tử nhỏ nhưng giúp phân biệt **tên tác phẩm** với lời bình, tên tác giả và đoạn trích trong một tài liệu HTML. Kết hợp đúng với các phần tử tiêu đề, đoạn văn, liên kết, danh sách, trích dẫn và chú thích giúp trang dễ hiểu, dễ tiếp cận và vẫn cung cấp thông tin hữu ích khi tài nguyên tải chậm hoặc gặp lỗi.
