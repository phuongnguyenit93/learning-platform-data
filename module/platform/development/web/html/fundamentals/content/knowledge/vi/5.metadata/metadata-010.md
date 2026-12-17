# Thông tin tác giả, chủ đề và các metadata thực sự cần dùng

Một trang hướng dẫn có thể có hàng chục thẻ `meta` mà người đọc vẫn không biết **ai viết**, **trang giải quyết vấn đề gì** và **thông tin còn đáng tin cậy không**. Ngược lại, một trang có phần `head` gọn, tiêu đề rõ và thông tin tác giả chính xác thường dễ hiểu, dễ bảo trì hơn.

Trong chương **Metadata** của học phần **WEB_HTML**, bài này tập trung vào ba quyết định: **có cần công bố tác giả không, diễn đạt chủ đề bằng thành phần nào và loại metadata nào thực sự phục vụ người dùng hoặc phần mềm đọc trang**. Đây cũng là một phần của việc xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và tiếp tục sử dụng được khi trình duyệt tải tài nguyên chậm hoặc JavaScript gặp lỗi.

Sau bài học, bạn có thể:

- Phân biệt thông tin về tác giả hiển thị trên trang với `<meta name="author">` trong `head`.
- Diễn đạt chủ đề nhất quán qua `<title>`, tiêu đề chính, nội dung và `meta description` khi cần.
- Chọn tập metadata vừa đủ theo mục đích trang; nhận diện những thẻ thường được thêm theo thói quen nhưng không tạo giá trị.
- Kiểm tra metadata trong nguồn HTML và DOM, đồng thời phát hiện các trường hợp mô tả sai lệch, trùng lặp hoặc làm lộ thông tin không nên công khai.

## 1. Metadata trả lời câu hỏi nào?

**Metadata** là thông tin mô tả tài liệu hoặc hướng dẫn một phần mềm xử lý tài liệu. Một số metadata chỉ dùng để hiển thị hoặc phân phối trang; số khác có thể được công cụ tìm kiếm hay dịch vụ chia sẻ liên kết sử dụng.

Cần tách ba lớp:

| Lớp thông tin | Nơi khai báo thường gặp | Ai sử dụng? |
| --- | --- | --- |
| **Nội dung và ngữ nghĩa của trang** | `h1`, `article`, `p`, `nav`, `time`, liên kết trong `body` | Người đọc, trình đọc màn hình, máy tìm kiếm và công cụ xử lý nội dung |
| **Tên và mô tả tài liệu** | `title`, `meta name="description"` trong `head` | Trình duyệt và một số dịch vụ lập chỉ mục, chia sẻ |
| **Cấu hình hoặc chỉ dẫn chuyên biệt** | `meta name="viewport"`, `robots`, `theme-color`; `link rel="canonical"` | Phần mềm có hỗ trợ đúng loại khai báo |

Ví dụ, một trang kiến thức cần cho người đọc biết đây là bài gì. Nên có **tiêu đề nhìn thấy được** như `<h1>Cách tạo biểu mẫu HTML</h1>`, dù `<title>` và `meta description` đã khai báo. Thông tin trong `head` không thay thế nội dung dễ đọc và thao tác bằng bàn phím trong `body`.

**Nguyên tắc lựa chọn:** mỗi khai báo phải có mục đích và đối tượng sử dụng cụ thể. Không có yêu cầu chung rằng trang nào cũng phải có `author`, `keywords`, `robots`, Open Graph hoặc hàng loạt thẻ `meta` do công cụ sinh ra.

## 2. Thông tin tác giả: ghi đúng người và đúng nơi

### 2.1. `<meta name="author">` có ý nghĩa gì?

Dạng thường gặp:

```html
<head>
  <meta name="author" content="Nhóm biên soạn WEB_HTML">
</head>
```

Trong đó:

- `name="author"` xác định loại metadata liên quan đến tác giả của tài liệu.
- `content="Nhóm biên soạn WEB_HTML"` cung cấp tên cá nhân hoặc tổ chức chịu trách nhiệm biên soạn.
- `meta` là phần tử rỗng (*void element*), không có thẻ đóng `</meta>`.
- Khai báo này thuộc `head` và **không tự hiện tên tác giả** trong phần nội dung trang.

`author` là một tên metadata được HTML nhận diện, nhưng việc một dịch vụ có sử dụng giá trị đó để hiển thị thông tin tác giả hay không còn tùy dịch vụ. Không nên cho rằng thêm thẻ này sẽ tự làm tên tác giả xuất hiện trên mọi kết quả tìm kiếm hoặc mọi trình đọc màn hình.

Một khác biệt quan trọng:

```html
<meta name="author" content="Nguyễn Minh An">
```

Dòng trên mô tả tác giả cho phần mềm. Nếu người đọc cũng cần biết tác giả, hãy **công bố trong nội dung**:

```html
<article>
  <header>
    <h1>Giải thích cấu trúc biểu mẫu HTML</h1>
    <p>Tác giả: Nguyễn Minh An</p>
  </header>
  <p>Biểu mẫu HTML gồm các trường nhập và điều khiển gửi dữ liệu.</p>
</article>
```

Tên trong hai vị trí nên thống nhất. Ví dụ sử dụng tên minh họa; trên website thật chỉ ghi đúng cá nhân/tổ chức đã được xác nhận.

### 2.2. Khi nào nên công khai tác giả?

Thông tin tác giả thường hữu ích với bài viết chuyên môn, tài liệu kỹ thuật, hướng dẫn y tế hoặc pháp lý, bài nghiên cứu, tin tức và những nội dung cần thể hiện trách nhiệm biên tập. Với một trang công cụ rất ngắn, trang trạng thái hay trang đăng nhập, `meta author` có thể không mang thêm giá trị rõ ràng.

Hãy xác định:

1. **Ai chịu trách nhiệm nội dung?** Người viết, nhóm chuyên môn, tổ chức xuất bản hay đơn vị biên tập?
2. **Người dùng có cần biết tác giả để đánh giá nguồn thông tin không?** Nếu có, đặt thông tin vào nội dung nhìn thấy và có thể đọc bằng công nghệ hỗ trợ.
3. **Có trang giới thiệu tác giả hoặc đơn vị xuất bản không?** Nếu có, có thể dẫn liên kết thật đến đó.
4. **Đã được phép công bố tên chưa?** Không đưa tên cá nhân, địa chỉ riêng tư hoặc thông tin liên hệ nội bộ vào metadata chỉ để “đủ trường”.

Ví dụ có trang tác giả:

```html
<article>
  <header>
    <h1>Hướng dẫn kiểm tra liên kết HTML</h1>
    <p>
      Biên soạn bởi
      <a href="/tac-gia/nhom-web">Nhóm WEB_HTML</a>
    </p>
    <p>
      Cập nhật:
      <time datetime="2026-12-01">01/12/2026</time>
    </p>
  </header>
  <p>Mỗi liên kết điều hướng cần có địa chỉ đích phù hợp.</p>
</article>
```

`<time datetime="2026-12-01">` biểu đạt ngày ở dạng máy có thể phân tích, đồng thời hiển thị ngày cho người đọc. **Ngày cập nhật không phải tên tác giả** và không nên tự gán ngày hôm nay cho bài chưa được rà soát.

Nếu dùng ngày xuất bản, ngày cập nhật và người rà soát, hãy ghi rõ từng vai trò; không trộn tác giả với người biên tập chỉ vì một hệ thống quản trị có một ô “Author”.

### 2.3. Liên kết đến trang tác giả

Nếu có trang tác giả thật, bạn có thể liên kết ngay trong phần nội dung như ví dụ trên. Khi có nhu cầu khai báo mối quan hệ ở mức tài liệu, HTML cũng có loại liên kết `author`:

```html
<head>
  <link rel="author" href="/tac-gia/nhom-web">
</head>
```

`link` có mục đích riêng, **không phải `meta name="author"`**. Không phải mọi dịch vụ đều dùng loại liên kết này; khả năng tiếp cận tốt nhất cho người đọc vẫn đến từ một liên kết được trình bày rõ trong `body`.

### 2.4. Những lỗi thường gặp khi ghi tác giả

- **Tác giả trong `meta` và tác giả hiển thị khác nhau:** người đọc khó biết ai chịu trách nhiệm. Hãy thống nhất với nội dung thực tế.
- **Đưa địa chỉ email cá nhân vào `content` dù không cần:** metadata trong HTML vẫn có thể bị đọc khi xem nguồn. Chỉ công khai thông tin được phép và phù hợp mục đích.
- **Đặt tên nhà cung cấp nền tảng thành tác giả:** hệ thống tạo trang, người đăng bài và tác giả nội dung có thể là ba vai trò khác nhau.
- **Tự điền tên mặc định cho mọi trang:** trang không có tác giả xác định thì nên làm rõ trách nhiệm biên tập trước khi ghi metadata.
- **Chỉ dùng `meta author` để thay dòng tác giả trong bài viết:** người dùng không đọc được thông tin đó khi đang đọc nội dung thông thường.

## 3. Chủ đề của trang: diễn đạt ở đâu?

**Chủ đề** là câu trả lời cho câu hỏi “Trang này nói về điều gì?”. HTML không có một thẻ `meta name="subject"` phổ quát được mọi trình duyệt, công cụ tìm kiếm và dịch vụ chia sẻ diễn giải như nhau. Vì thế, hãy ưu tiên những thành phần thể hiện rõ chủ đề cho cả người đọc và phần mềm.

### 3.1. Dùng `title` và `h1` đúng vai trò

Giả sử trang giải thích thẻ `table`:

```html
<head>
  <title>Bảng dữ liệu trong HTML | WEB_HTML</title>
</head>
<body>
  <main>
    <h1>Cách tạo bảng dữ liệu có tiêu đề trong HTML</h1>
    <p>Tìm hiểu table, caption, th và td qua ví dụ thực tế.</p>
  </main>
</body>
```

- `title` đặt **tên tài liệu**; trình duyệt thường dùng trong tiêu đề tab và có thể được dịch vụ tìm kiếm xem xét.
- `h1` là **tiêu đề chính của nội dung**, thường hiện trên trang và hữu ích cho điều hướng bằng công nghệ hỗ trợ.
- Đoạn mở đầu giải thích **phạm vi thực tế**, thay vì chỉ nhắc lại một từ khóa.

`title` và `h1` không cần trùng từng chữ nhưng phải mô tả **cùng một trang**. Chẳng hạn `title` ghi “Bảng HTML” mà `h1` ghi “Biểu mẫu đăng nhập” sẽ tạo thông điệp sai lệch.

### 3.2. Dùng `meta name="description"` để tóm lược khi cần

```html
<meta
  name="description"
  content="Hướng dẫn tạo bảng HTML với caption, th và td để diễn đạt dữ liệu rõ ràng, dễ tiếp cận.">
```

`description` có thể cung cấp gợi ý mô tả cho một số công cụ tìm kiếm. Dịch vụ tìm kiếm **không bắt buộc** dùng nguyên văn giá trị này làm đoạn trích hiển thị. Một mô tả có ích cần đúng nội dung, đủ cụ thể và không hứa hẹn tính năng mà trang không có.

So sánh:

| Mô tả | Nhận xét |
| --- | --- |
| “HTML, table, học HTML, bảng HTML, HTML dễ nhất” | Lặp từ khóa, không nói rõ người học sẽ nhận được gì |
| “Hướng dẫn tạo bảng HTML với caption và th, kèm ví dụ dữ liệu và giải thích cách đọc bảng.” | Diễn đạt chủ đề, mục tiêu và nội dung cụ thể |
| “Tải bộ mẫu miễn phí ngay” cho một trang chỉ có lý thuyết | Dễ gây hiểu nhầm vì không phản ánh nội dung thật |

Nếu trang được tạo động, nên cung cấp mô tả phù hợp ngay từ phản hồi HTML khi môi trường cho phép. Không giả định mọi dịch vụ thu thập dữ liệu đều chạy JavaScript trước khi đọc `description`.

### 3.3. Phân loại chủ đề và từ khóa

Bạn có thể gặp các thẻ như:

```html
<meta name="keywords" content="HTML, DOM, accessibility">
<meta name="subject" content="Phát triển web">
```

Cần phân biệt:

- `keywords` là một tên metadata đã từng được nhiều công cụ sử dụng. Nó **không phải cơ chế bảo đảm tăng hạng tìm kiếm**. Một số công cụ tìm kiếm lớn không dùng khai báo này cho xếp hạng thông thường; nhồi từ khóa không thay thế nội dung hữu ích.
- `subject` có thể xuất hiện trong quy ước hoặc hệ thống riêng, nhưng **không phải lựa chọn mặc định có khả năng tương tác rộng** để xác định chủ đề trang HTML. Chỉ thêm khi đã biết cụ thể hệ thống nhận dữ liệu sẽ đọc tên đó và mong đợi định dạng gì.

Với website thông thường, cách rõ ràng hơn là **thể hiện chủ đề trong nội dung và điều hướng**:

```html
<nav aria-label="Đường dẫn chuyên mục">
  <a href="/html">HTML</a> /
  <a href="/html/bang">Bảng dữ liệu</a>
</nav>

<main>
  <article>
    <h1>Tạo bảng HTML dễ tiếp cận</h1>
    <p>Bài viết thuộc chuyên mục HTML và tập trung vào tiêu đề bảng.</p>
  </article>
</main>
```

Đường dẫn chuyên mục có ý nghĩa thực tế và cho người dùng cách điều hướng. Trong một hệ thống cần phân loại dữ liệu có cấu trúc, hãy dùng từ vựng/schema được **hệ thống đích hỗ trợ**, không tự đặt một danh sách `meta name` rồi giả định mọi dịch vụ sẽ hiểu.

## 4. Tập metadata nền tảng: ít nhưng đúng

Với một trang HTML tiếng Việt, bộ khung sau là điểm khởi đầu phù hợp:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Giới thiệu học phần WEB_HTML</title>
  <meta
    name="description"
    content="Học cách xây dựng tài liệu HTML có cấu trúc, ngữ nghĩa và khả năng tiếp cận.">
</head>
<body>
  <main>
    <h1>Giới thiệu học phần WEB_HTML</h1>
    <p>Học phần hướng dẫn cấu trúc trang, liên kết, bảng và biểu mẫu.</p>
    <a href="/bai-hoc">Xem bài học</a>
  </main>
</body>
</html>
```

Đây là trang mẫu, đường dẫn `/bai-hoc` cần có trang đích thực tế. Ý nghĩa từng khai báo:

| Thành phần | Nhu cầu giải quyết | Đánh giá khi áp dụng |
| --- | --- | --- |
| `<!doctype html>` | Yêu cầu trình duyệt sử dụng chế độ tiêu chuẩn khi phân tích HTML | Nên có đầu tài liệu HTML |
| `<html lang="vi">` | Xác định ngôn ngữ của tài liệu | Nên khai báo đúng ngôn ngữ chính để hỗ trợ đọc, phát âm và xử lý văn bản |
| `<meta charset="utf-8">` | Khai báo mã hóa ký tự | Rất nên có gần đầu `head`; tệp hoặc phản hồi phải thực sự dùng UTF-8 |
| `<title>` | Đặt tên tài liệu | Cần tên rõ và phù hợp từng trang |
| `<meta name="viewport">` | Cấu hình viewport trên thiết bị di động | Thường cần cho bố cục responsive; không tự biến CSS thành responsive |
| `<meta name="description">` | Tóm tắt nội dung cho phần mềm có hỗ trợ | Hữu ích trên trang nội dung công khai, nhưng không bắt buộc cho mọi ứng dụng |

**Phân biệt:** `charset` là cú pháp riêng của phần tử `meta`, không phải `name="charset"`. `lang` nằm trên `html`, không phải `meta name="language"`. `title` là một phần tử, không phải `meta name="title"`.

Bộ khung trên **không mặc định thêm tác giả** vì không phải trang nào cũng có nhu cầu công bố tác giả ở mức metadata; cũng không mặc định thêm `robots`, Open Graph hoặc canonical vì chỉ một số trường hợp cần.

### 4.1. Tại sao `viewport` và `charset` cần đúng, nhưng không giải quyết hết?

`meta charset="utf-8"` giúp trình duyệt nhận đúng ký tự tiếng Việt nếu byte và cấu hình máy chủ phù hợp. Đặt khai báo sớm trong `head` để trình duyệt sớm xác định cách giải mã; không thể dùng metadata để sửa một tệp đã được lưu sai bảng mã.

`meta name="viewport" content="width=device-width, initial-scale=1"` giúp thiết bị di động thiết lập viewport thích hợp. Tuy nhiên, kích thước chữ, chiều rộng biểu mẫu, hình ảnh, bảng và khả năng phóng to vẫn phụ thuộc CSS cũng như cách tổ chức nội dung. Tránh dùng các cấu hình chặn phóng to vì có thể gây khó khăn cho người cần phóng đại văn bản.

### 4.2. Metadata không giữ cho trang hoạt động khi mạng lỗi

Một `head` đầy đủ vẫn không cứu được trang nếu toàn bộ nội dung chỉ được thêm sau khi script tải thành công. Với nội dung quan trọng, cần HTML có ngữ nghĩa ngay từ đầu:

```html
<main>
  <h1>Hướng dẫn liên kết HTML</h1>
  <p>Liên kết được tạo bằng phần tử a với thuộc tính href.</p>
  <a href="/huong-dan">Đọc các bước thực hiện</a>
</main>
```

Nếu CSS, JavaScript hoặc phông chữ tải chậm, cấu trúc nội dung và liên kết vẫn có khả năng sử dụng. Khi ảnh truyền đạt thông tin, thêm `alt` phù hợp để nội dung vẫn có ý nghĩa lúc ảnh chưa tải hoặc bị lỗi.

## 5. Khi nào mới cần metadata bổ sung?

Các trường hợp sau thuộc nhóm **có điều kiện**, phụ thuộc đối tượng sử dụng và tính năng thực tế.

| Tình huống | Khai báo có thể cần | Điều kiện quyết định |
| --- | --- | --- |
| Bài viết cần ghi công tác giả | `meta name="author"`, tên tác giả trong `body` | Tác giả đã được xác nhận, được phép công bố, người đọc cần biết nguồn |
| Muốn hướng dẫn crawler không lập chỉ mục trang | `meta name="robots" content="noindex"` | Có mục đích rõ và crawler có thể đọc chỉ dẫn |
| Có nhiều URL thể hiện nội dung tương đương | `<link rel="canonical" href="...">` | Có URL chính phù hợp để gợi ý cho hệ thống tìm kiếm |
| Muốn kiểm soát thẻ xem trước khi chia sẻ | `meta property="og:title"`, `og:description`, `og:image` | Nền tảng đích hỗ trợ Open Graph và trang có nội dung/ảnh chia sẻ phù hợp |
| Muốn gợi ý màu giao diện trình duyệt | `meta name="theme-color"` | Thiết kế và nền tảng hiển thị có sử dụng màu đó |
| Trang hỗ trợ giao diện sáng và tối | `meta name="color-scheme" content="light dark"` | Giao diện thực sự hoạt động tốt ở cả hai chế độ |
| Hệ thống chuyên ngành cần trường chủ đề riêng | Metadata theo schema hoặc quy ước có tài liệu của hệ thống | Biết chính xác bên nhận, tên trường và ý nghĩa dữ liệu |

### 5.1. `robots` không phải lớp bảo mật

Ví dụ:

```html
<meta name="robots" content="noindex">
```

`noindex` là chỉ dẫn cho crawler có hỗ trợ; nó **không chặn** người dùng truy cập URL, không mã hóa nội dung, không yêu cầu đăng nhập và không ngăn tất cả hệ thống thu thập dữ liệu. Với thông tin nội bộ, cần kiểm soát truy cập từ máy chủ bằng xác thực và phân quyền. Hơn nữa, nếu crawler không truy xuất được trang để đọc metadata, nó có thể không nhận được chỉ dẫn từ HTML.

Không nên gắn `noindex` vào tất cả các trang rồi hy vọng trang vẫn xuất hiện trên kết quả tìm kiếm.

### 5.2. Canonical là phần tử `link`, không phải `meta`

Ví dụ website có hai URL đại diện cho cùng một nội dung:

```html
<link rel="canonical" href="https://example.com/html/bang-du-lieu">
```

Đây là gợi ý về URL được ưu tiên, dành cho hệ thống có hỗ trợ; nó không phải lệnh chuyển hướng và không bảo đảm công cụ tìm kiếm luôn chọn URL đó. Chỉ khai báo khi có địa chỉ chính xác và nội dung tương ứng. Trong ví dụ, `example.com` là tên miền minh họa, không phải địa chỉ sản phẩm thật.

### 5.3. Open Graph phục vụ chia sẻ liên kết theo quy ước riêng

```html
<meta property="og:title" content="Tạo bảng dữ liệu trong HTML">
<meta
  property="og:description"
  content="Ví dụ bảng HTML với caption, th và td.">
<meta property="og:image" content="https://example.com/images/html-table.png">
```

Những thẻ này dùng thuộc tính `property` theo quy ước Open Graph, không dùng `name` như `author` hay `description`. Các dịch vụ chia sẻ có thể chọn áp dụng hoặc bỏ qua chúng, có thể lưu cache ảnh/đoạn mô tả và có quy tắc riêng. Chỉ thêm khi thực sự kiểm soát được nội dung chia sẻ và tài nguyên ảnh có thể truy cập. Trong triển khai thực tế có thể cần thêm các trường theo tài liệu của hệ thống đích.

### 5.4. Không tự thêm mọi thẻ do công cụ mẫu gợi ý

Một số hệ thống quản trị tạo ra metadata về bộ sinh trang, chủ đề, bản quyền, phiên bản ứng dụng hoặc danh sách từ khóa. Hãy xem mỗi thẻ theo ba câu hỏi:

1. Phần mềm nào đọc trường này?
2. Nó cần giá trị gì và có tài liệu mô tả cách diễn giải không?
3. Giá trị hiện tại có đúng, không trùng lặp và không tiết lộ thông tin không cần công khai không?

Nếu không trả lời được, đừng giả định thêm thẻ sẽ mang lại lợi ích. **Tập metadata tối thiểu thay đổi theo loại trang**, không có một danh sách dài áp dụng cho mọi tài liệu.

## 6. Ví dụ so sánh ba loại trang

### 6.1. Trang hướng dẫn công khai

Yêu cầu: người đọc biết chủ đề và tác giả biên soạn; công cụ có thể đọc một mô tả ngắn. Mẫu `head`:

```html
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Biểu mẫu HTML có nhãn | WEB_HTML</title>
  <meta
    name="description"
    content="Học cách gắn label với input, dùng nút gửi và kiểm tra biểu mẫu HTML qua ví dụ.">
  <meta name="author" content="Nhóm biên soạn WEB_HTML">
</head>
```

Trong `body` vẫn nên có `h1`, nội dung hướng dẫn, thông tin nhóm biên soạn khi cần và các ví dụ form đúng ngữ nghĩa. Không cần `meta keywords` chỉ để nhắc lại những từ xuất hiện trong tiêu đề.

### 6.2. Trang đăng nhập ứng dụng

Yêu cầu: người dùng đăng nhập bằng biểu mẫu; không có bài viết cần công bố tên tác giả. Mẫu `head` có thể ngắn:

```html
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng nhập | Ứng dụng ví dụ</title>
</head>
```

Không có lý do mặc định phải thêm `meta name="author"`, mô tả SEO hoặc Open Graph vào trang này. Nếu nội dung không nên xuất hiện trong chỉ mục tìm kiếm, nhóm triển khai có thể đánh giá thêm chính sách dành cho crawler; **việc bảo vệ tài khoản vẫn phải diễn ra ở phía máy chủ**. Biểu mẫu đăng nhập phải có `label`, kiểu nhập thích hợp và nút gửi thật; metadata không giải quyết những yêu cầu này.

### 6.3. Trang tin có tác giả, ngày và bản chia sẻ

Yêu cầu: bài viết có tên tác giả, ngày xuất bản, chủ đề và bản xem trước khi chia sẻ. Dưới đây là cấu trúc minh họa với thẻ Open Graph có điều kiện:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn tối ưu bảng HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Cách dùng caption, th và scope để trình bày dữ liệu bảng rõ nghĩa.">
  <meta name="author" content="Nhóm nội dung WEB_HTML">
  <meta property="og:title" content="Hướng dẫn tối ưu bảng HTML">
  <meta
    property="og:description"
    content="Ví dụ bảng có tiêu đề hàng, cột và chú thích.">
  <meta
    property="og:image"
    content="https://example.com/images/table-guide.png">
</head>
<body>
  <main>
    <article>
      <header>
        <h1>Hướng dẫn tối ưu bảng HTML</h1>
        <p>Tác giả: Nhóm nội dung WEB_HTML</p>
        <p>
          Xuất bản:
          <time datetime="2026-12-02">02/12/2026</time>
        </p>
      </header>

      <p>
        Bảng dữ liệu có ý nghĩa khi ô tiêu đề liên kết rõ
        với các ô dữ liệu.
      </p>

      <h2>Ví dụ bảng</h2>
      <table>
        <caption>Số lượng bài học theo chương</caption>
        <thead>
          <tr>
            <th scope="col">Chương</th>
            <th scope="col">Số bài</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Metadata</th>
            <td>10</td>
          </tr>
        </tbody>
      </table>
    </article>
  </main>
</body>
</html>
```

Số lượng “10” chỉ là dữ liệu ví dụ trong bảng minh họa; không phải thống kê thực tế của học phần. URL `example.com` và ngày xuất bản được dùng để minh họa cú pháp; khi xuất bản cần thay bằng dữ liệu đã xác minh và tài nguyên chia sẻ tồn tại thật.

Điểm đáng chú ý: tên tác giả trong `meta` và nội dung khớp nhau; chủ đề được thể hiện đồng thời qua `title`, `description`, `h1` và đoạn mở đầu. Bảng có `caption`, `th` và `scope` đúng vai trò. Nếu ảnh chia sẻ không tải, phần nội dung HTML vẫn đọc được.

## 7. Những metadata nên xem xét thận trọng

### 7.1. `keywords` không thay thế nội dung

```html
<meta name="keywords" content="HTML, lập trình web, học HTML, HTML tốt nhất">
```

Đây không phải bằng chứng rằng trang sẽ được xếp hạng cao. Nếu không có hệ thống cụ thể cần danh sách từ khóa, có thể bỏ khai báo này và đầu tư vào tiêu đề rõ, nội dung đúng nhu cầu, liên kết có nghĩa và cấu trúc bài học dễ tiếp cận.

### 7.2. `subject`, `topic`, `category` do tự đặt

```html
<meta name="subject" content="Kỹ thuật web">
<meta name="topic" content="HTML">
<meta name="category" content="Development">
```

Các tên như trên **không tạo ra một hệ phân loại chuẩn chung cho mọi website**. Một ứng dụng riêng có thể đọc chúng theo giao thức nội bộ, nhưng đó là thỏa thuận giữa bên phát sinh và bên sử dụng dữ liệu. Với trang thông thường, hãy ưu tiên tiêu đề, nội dung, đường dẫn chuyên mục và metadata có quy ước được đối tượng đích hỗ trợ.

Nếu cần hệ dữ liệu có cấu trúc nâng cao, phải chọn từ vựng phù hợp, xác định loại đối tượng, thuộc tính và cách cung cấp theo tài liệu của hệ thống nhận; đây là yêu cầu riêng, không thể giải quyết chỉ bằng cách đặt tên `meta` tùy ý.

### 7.3. Thông tin bản quyền và liên hệ

Bản quyền, giấy phép sử dụng và cách liên hệ thường cần **người đọc nhìn thấy** hoặc truy cập được qua liên kết thực:

```html
<footer>
  <p>© 2026 Nhóm nội dung WEB_HTML.</p>
  <p><a href="/giay-phep">Điều khoản sử dụng nội dung</a></p>
  <p><a href="/lien-he">Liên hệ nhóm biên soạn</a></p>
</footer>
```

`meta name="copyright"` có thể xuất hiện theo quy ước riêng nhưng không phải công cụ chung bảo đảm bảo vệ quyền tác giả. Quan trọng hơn là ghi thông tin đúng, cung cấp điều khoản rõ ràng khi cần và có quy trình xử lý yêu cầu liên quan.

### 7.4. Các giá trị cần được duy trì

Metadata có thể sai khi trang đổi chủ đề hoặc người phụ trách: `description` nhắc đến chức năng đã gỡ, `author` giữ tên người không còn chịu trách nhiệm, `og:image` trỏ tới ảnh đã xóa. Những lỗi này ít thấy trên màn hình chính nhưng làm giảm chất lượng khi tài liệu được chia sẻ hoặc lưu trữ.

Vì vậy, khi cập nhật bài viết, hãy rà soát metadata cùng với `title`, `h1`, liên kết, ảnh và ngày cập nhật. Đừng để metadata trở thành “bản sao lịch sử” của nội dung cũ.

## 8. Cách kiểm tra bằng View Source và DOM

### 8.1. Kiểm tra bằng mắt

1. Mở **View Page Source** và tìm `head` để xem HTML đầu vào: `charset`, `title`, `description` và `author` nếu có.
2. Mở **DevTools → Elements** (hoặc *Inspector*) để xem DOM sau khi trình duyệt phân tích và JavaScript có thể đã chỉnh sửa.
3. So sánh tên tác giả trong `meta` với tên trong bài viết, tên trang trong `title` với `h1`, mô tả với nội dung thật.
4. Nếu trang có bản xem trước khi chia sẻ, kiểm tra URL và khả năng truy cập ảnh, sau đó kiểm tra bằng công cụ của nền tảng mục tiêu nếu được cung cấp.
5. Thử tải trang với kết nối chậm hoặc JavaScript không hoạt động để xác nhận nội dung chính và liên kết vẫn hữu ích.

### 8.2. Kiểm tra bằng Console

```js
const readMeta = (name) =>
  document.querySelector('meta[name="' + name + '"]')
    ?.getAttribute("content") ?? null;

console.log("Tên tài liệu:", document.title);
console.log("Ngôn ngữ:", document.documentElement.lang);
console.log("Tác giả:", readMeta("author"));
console.log("Mô tả:", readMeta("description"));
console.log("Viewport:", readMeta("viewport"));
console.log(
  "Tiêu đề chính:",
  document.querySelector("h1")?.textContent?.trim() ?? null
);
```

Kết quả `null` nghĩa là truy vấn không tìm thấy giá trị phù hợp; đó **không luôn là lỗi**: chẳng hạn trang đăng nhập có thể không cần `author`. Ngược lại, việc `author` tồn tại không bảo đảm tên đó đúng. Cần đối chiếu với thực tế.

### 8.3. Lưu ý khi nội dung được tạo động

Ví dụ:

```js
const description = document.querySelector('meta[name="description"]');

if (description) {
  description.content = "Mô tả mới trong DOM hiện tại.";
}
```

Đây chỉ là thay đổi **DOM trong tab trình duyệt hiện tại**; nó không tự sửa tệp HTML trên máy chủ. Một số bot hoặc dịch vụ tạo preview không chạy script, đọc HTML ở thời điểm khác hoặc giữ bản cache, nên thay đổi động không bảo đảm làm metadata họ đọc đổi theo.

Với những trường quan trọng cho chia sẻ và tìm kiếm, ưu tiên cung cấp giá trị phù hợp trong HTML được trả về, khi có thể.

## 9. Những ngộ nhận cần tránh

- **“Trang HTML nào cũng phải có `meta author`.”** Không. Chỉ ghi khi có thông tin xác thực và phục vụ mục đích cụ thể.
- **“Có `meta author` là người dùng biết ai viết.”** Không hẳn. Muốn người đọc biết, hãy đưa tác giả vào nội dung bài viết.
- **“Chủ đề cần được khai báo bằng `meta name="subject"`.”** Không có bảo đảm các dịch vụ phổ biến sẽ hiểu trường đó. `title`, `h1`, mô tả và nội dung thực tế quan trọng hơn.
- **“Nhồi `keywords` giúp trang chắc chắn xuất hiện đầu kết quả tìm kiếm.”** Không có cơ sở để bảo đảm như vậy.
- **“Khai báo `description` đủ rồi, không cần mở đầu bài viết.”** Không. Người đọc cần nội dung có ngữ nghĩa trong `body`.
- **“`robots noindex` khiến nội dung riêng tư an toàn.”** Không. Nó không cấp quyền truy cập và không thay cho xác thực, phân quyền.
- **“Open Graph, canonical và `theme-color` là bắt buộc.”** Đây là các khai báo phục vụ nhu cầu riêng. Chỉ thêm khi có giá trị thực.
- **“`title`, `description` và `author` có thể giữ nguyên cho mọi trang.”** Nếu nội dung khác nhau, cách khai báo lặp hoặc sai sẽ khiến các trang khó phân biệt và giảm độ tin cậy.
- **“Có thẻ trong DOM nghĩa là công cụ bên ngoài đã dùng giá trị đó.”** Không. Hỗ trợ và cách xử lý phụ thuộc từng dịch vụ.

## 10. Luyện tập

### Bài 1: Chọn metadata thực sự cần thiết

Một trang nội dung công khai giới thiệu **“Cách tạo liên kết HTML”** có người biên soạn đã được xác minh là **“Nhóm WEB_HTML”**. Trang có phần nội dung đọc được không cần script và không triển khai chức năng chia sẻ đặc biệt.

Hãy chọn trong các đề xuất sau loại nên đưa vào `head` và giải thích phần nào nên có trong `body`:

- `charset="utf-8"`
- `name="viewport"` với `content="width=device-width, initial-scale=1"`
- `title`
- `name="description"`
- `name="author"`
- `name="keywords"` liệt kê một chục biến thể của “HTML”
- `property="og:image"` dù website chưa có ảnh chia sẻ

### Bài 2: Phát hiện thông tin mâu thuẫn

Cho mã nguồn:

```html
<head>
  <title>Bảng HTML | WEB_HTML</title>
  <meta name="author" content="Nhóm biên tập A">
  <meta
    name="description"
    content="Hướng dẫn tạo biểu mẫu đăng nhập bằng input và button.">
</head>
<body>
  <article>
    <h1>Bảng dữ liệu trong HTML</h1>
    <p>Tác giả: Nhóm biên tập B</p>
    <p>Bài này giới thiệu table, caption và th.</p>
  </article>
</body>
```

Tìm hai điểm mâu thuẫn và mô tả cách sửa mà **không tự bịa tên tác giả**.

### Bài 3: Viết `head` tối thiểu

Tạo phần `head` cho một trang **“Quy tắc đặt tiêu đề HTML”** bằng tiếng Việt. Nội dung giới thiệu vai trò `h1`–`h6`, do **“Nhóm nội dung WEB_HTML”** biên soạn. Yêu cầu: UTF-8, viewport, tên trang, mô tả, tác giả. Không yêu cầu `robots` hoặc dữ liệu chia sẻ xã hội.

### Bài 4: Chọn cách diễn đạt chủ đề

Nhóm dự án muốn mọi công cụ đều biết trang thuộc chủ đề “Khả năng tiếp cận”. Một thành viên đề xuất chỉ thêm:

```html
<meta name="subject" content="Khả năng tiếp cận">
```

Hãy nêu vì sao cách này chưa đủ và đề xuất **hai** nơi khác để thể hiện chủ đề có ích hơn cho người đọc.

### Bài 5: Tự kiểm tra trên trình duyệt

Dùng mã trang ở mục 6.3 và thực hiện: tìm giá trị `meta author`, so sánh `title` với `h1`, sau đó dùng Console đọc `document.querySelector('meta[name="description"]')?.content`. Câu hỏi: nếu JavaScript đổi `description`, nội dung gốc trong View Source có tự đổi theo không?

### Đáp án tham khảo

**Bài 1:** `charset`, `viewport` và `title` là các lựa chọn nền tảng; `description` hữu ích với trang hướng dẫn công khai. `meta author` phù hợp nếu tác giả đã được xác minh và việc công bố là hợp lý; nên hiển thị tên nhóm trong bài viết khi người đọc cần biết. Không cần nhồi `keywords` hay thêm `og:image` không có ảnh thật. `body` cần `h1`, hướng dẫn rõ, liên kết có đích và các ví dụ có ý nghĩa.

**Bài 2:** `description` nói về biểu mẫu trong khi chủ đề thực tế là bảng HTML; cần viết lại theo `table`, `caption`, `th`. Tên tác giả trong `meta` là **A**, trong nội dung là **B**; cần đối chiếu nguồn biên tập đáng tin cậy và thống nhất theo người/nhóm chịu trách nhiệm thực sự. Không tự chọn A hay B khi chưa xác minh.

**Bài 3:** Một đáp án:

```html
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quy tắc đặt tiêu đề HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Tìm hiểu vai trò của h1 đến h6 và cách tổ chức tiêu đề trong tài liệu HTML.">
  <meta name="author" content="Nhóm nội dung WEB_HTML">
</head>
```

Để hoàn thiện tài liệu, phần `html` phải khai báo `lang="vi"` và `body` cần tiêu đề, nội dung dễ đọc cùng thông tin tác giả khi cần hiển thị.

**Bài 4:** `meta name="subject"` không có bảo đảm tương thích rộng. Nên dùng `<title>Hướng dẫn khả năng tiếp cận ...</title>` và một `<h1>` rõ trong nội dung; có thể thêm `description` trung thực và dẫn chuyên mục thật trên trang.

**Bài 5:** `author` và `description` đọc được từ DOM khi các thẻ tồn tại. `title` và `h1` cùng nói về bảng HTML. Khi script thay đổi `description`, đó là cập nhật trong DOM; **mã HTML đầu vào không tự bị viết lại**.

## 11. Danh sách kiểm tra trước khi xuất bản

Dùng các câu hỏi sau cho mỗi trang:

1. **Tên trang:** `title` có cụ thể và tương ứng với tiêu đề chính không?
2. **Ngôn ngữ và ký tự:** `html lang` đúng chưa? Tệp có dùng UTF-8 thật và khai báo `charset` sớm chưa?
3. **Màn hình nhỏ:** `viewport` đã phù hợp chưa? CSS và hành vi phóng to có được kiểm tra không?
4. **Mô tả:** trang có cần `description` không? Mô tả có ngắn gọn, trung thực và không trùng sai giữa các trang không?
5. **Tác giả:** đã xác minh ai chịu trách nhiệm chưa? Nếu người đọc cần biết, thông tin có hiển thị trong nội dung không?
6. **Chủ đề:** có được diễn đạt qua `title`, `h1`, đoạn mở đầu và cấu trúc chuyên mục có ích không?
7. **Metadata bổ sung:** mỗi thẻ `robots`, canonical, Open Graph hoặc trường tùy biến có người dùng cụ thể và dữ liệu hợp lệ không?
8. **Dữ liệu công khai:** `content` có vô tình chứa thông tin bí mật, cũ hoặc chưa được phép công bố không?
9. **Kiểm tra thực tế:** đã so sánh View Source với DOM, thử tải chậm hoặc không có JavaScript và xem các liên kết/tài nguyên lỗi chưa?

Nguyên tắc cần giữ là **khai báo metadata để phục vụ một nhu cầu có thật**. Ghi đúng tác giả, diễn đạt đúng chủ đề và chọn đúng vài trường cần thiết có giá trị hơn một phần `head` dài nhưng sai lệch. Kết hợp với HTML có ngữ nghĩa trong `body`, trang vừa dễ được phần mềm xử lý, vừa giữ được nội dung hữu ích và dễ tiếp cận khi quá trình tải gặp sự cố.
