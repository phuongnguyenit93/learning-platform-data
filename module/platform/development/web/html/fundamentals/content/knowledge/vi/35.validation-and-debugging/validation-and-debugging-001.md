# Kiểm tra tính hợp lệ của HTML bằng validator phù hợp

Một trang web có thể **hiển thị đúng bằng mắt** nhưng vẫn chứa lỗi HTML: hai phần tử dùng cùng `id`, một `<div>` nằm sai bên trong `<p>`, một `<form>` bị lồng vào form khác, hoặc một liên kết thiếu điểm đến. Trình duyệt thường cố gắng **phục hồi tài liệu lỗi** để người dùng vẫn xem được trang, vì thế “trang mở lên bình thường” không phải bằng chứng HTML hợp lệ.

**HTML validator** là công cụ phân tích mã đánh dấu và đối chiếu với những quy tắc phù hợp với loại tài liệu. Công cụ có thể phát hiện lỗi cú pháp, quan hệ cha–con không được phép, thuộc tính không hợp lệ, `id` trùng lặp và một số vấn đề ngữ nghĩa. Tuy vậy, validator **không thể tự chứng minh** mọi nội dung dễ hiểu, dễ tiếp cận, an toàn, tải nhanh hoặc hoạt động đúng khi mạng gặp lỗi.

Bài này thuộc chương **Kiểm tra và gỡ lỗi** của module **WEB_HTML**. Module hướng dẫn xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận qua cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp sự cố. Vì vậy, chúng ta sẽ **chọn đúng loại validator**, đọc kết quả có phương pháp, sửa từ nguyên nhân và kiểm tra lại trong trình duyệt.

Sau bài học, bạn có thể:

- Phân biệt **kiểm tra tính hợp lệ của HTML** với kiểm tra hiển thị, JavaScript, bảo mật, khả năng tiếp cận và hiệu năng.
- Chọn một **HTML checker hiện đại** cho tài liệu `text/html` sử dụng cú pháp HTML hiện hành, thay vì áp máy móc validator DTD/XHTML cũ.
- Đưa tài liệu vào checker bằng **URL**, **tải tệp lên**, **dán mã nguồn**, hoặc chạy công cụ **cục bộ/tự động**.
- Phân loại **error**, **warning** và **information**; tìm lỗi gốc khiến parser sinh nhiều thông báo dây chuyền.
- Khắc phục các lỗi phổ biến liên quan đến thẻ, thuộc tính, quan hệ lồng, ID, biểu mẫu, bảng và nội dung đa phương tiện.
- Giải thích vì sao **View Source**, **Network Response** và **DOM trong Elements** có thể khác nhau; biết kiểm tra nội dung do script tạo.
- Đưa validation vào quy trình phát triển/CI một cách phù hợp, không làm lộ dữ liệu riêng tư.
- Thiết kế quy trình kiểm thử kết hợp validator, DevTools, bàn phím, trình đọc màn hình và tình huống lỗi tài nguyên.

## 1. “HTML hợp lệ” nghĩa là gì?

Trong phạm vi bài này, **HTML hợp lệ theo nghĩa thực hành** là markup tuân thủ các yêu cầu cú pháp và tính phù hợp (*conformance*) của phiên bản HTML mà công cụ kiểm tra hỗ trợ.

Ví dụ tối giản:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Giới thiệu HTML</title>
</head>
<body>
  <main>
    <h1>Giới thiệu HTML</h1>
    <p>HTML mô tả cấu trúc và ngữ nghĩa của nội dung.</p>
  </main>
</body>
</html>
```

Tài liệu có doctype HTML, phần `head` chứa metadata và `title`, `body` chứa nội dung, và các phần tử được đặt trong quan hệ phù hợp. Đây là điểm bắt đầu tốt để chạy checker.

### 1.1. Hợp lệ không đồng nghĩa “đẹp”

Một trang có thể được checker chấp nhận nhưng vẫn:

- Có chữ quá nhỏ, màu tương phản thấp hoặc bố cục tràn màn hình.
- Dùng nội dung link “Bấm vào đây” khiến người dùng khó biết đích.
- Đọc rất khó hiểu dù thẻ và thuộc tính không vi phạm quy tắc.
- Có JavaScript lỗi, endpoint biểu mẫu không tồn tại hoặc ảnh 404.
- Chỉ hiển thị nội dung sau một request thất bại.
- Chứa lỗ hổng bảo mật ở server hoặc trong mã client.

**Validator là một tầng kiểm tra, không phải chứng nhận chất lượng toàn diện.**

### 1.2. Trình duyệt vẫn mở trang lỗi vì có cơ chế phục hồi

Trình duyệt phải xử lý vô số trang web không hoàn chỉnh. Thuật toán phân tích HTML có quy tắc **sửa và xây lại cây DOM** khi markup sai. Điều đó giúp trang không “sập”, nhưng cây DOM cuối cùng có thể khác cây mà tác giả tưởng tượng.

Vì vậy, đừng lấy việc Chrome, Firefox hoặc Safari **hiển thị được** làm kết luận tài liệu đã đúng.

### 1.3. “Không có error” vẫn cần xem warning

Một số vấn đề được checker phân loại là **warning** hoặc **informational message** vì chúng dựa trên khuyến nghị hoặc khó xác định ngữ cảnh hoàn toàn. Không nên bỏ qua tất cả, nhưng cũng không nên coi mọi warning là vi phạm bắt buộc.

Đọc thông báo, đối chiếu với tiêu chuẩn và tác động thực tế trước khi quyết định sửa.

## 2. Chọn validator phù hợp với tài liệu đang kiểm tra

Tên gọi “HTML validator” không chỉ một bộ quy tắc. Trước tiên, cần xác định **loại tài liệu và cơ chế phân tích**.

| Trường hợp | Công cụ/kiểm tra phù hợp | Cần tránh |
| --- | --- | --- |
| Trang HTML hiện đại phục vụ bằng `text/html` | **Nu Html Checker / HTML checker hiện đại** theo HTML Standard | Dùng bộ quy tắc HTML 4/XHTML cũ rồi kết luận cú pháp HTML hiện đại sai. |
| Trang XHTML thực sự phục vụ bằng XML MIME như `application/xhtml+xml` | XML well-formedness cùng bộ quy tắc phù hợp với tài liệu | Dùng cách đóng thẻ của HTML `text/html` như thể parser XML cũng tự sửa. |
| Component/fragment HTML | Kiểm tra markup trong **ngữ cảnh tài liệu hợp lệ** hoặc công cụ hỗ trợ fragment | Kiểm tra đoạn rời rồi áp mọi cảnh báo về thiếu `html/head/body` như lỗi component. |
| HTML đã được server render | Kiểm tra **HTML phản hồi thực** hoặc tệp render tương ứng | Chỉ kiểm tra template nguồn chưa được điền dữ liệu. |
| HTML do JavaScript tạo | Kiểm tra **DOM sau khi cập nhật** và mã/HTML đầu vào tùy mục tiêu | Chỉ dán HTML ban đầu rồi khẳng định mọi node động đã hợp lệ. |
| Khả năng tiếp cận | Kết hợp HTML checker với kiểm tra chuyên biệt, bàn phím, screen reader | Coi “valid HTML” là đồng nghĩa đạt WCAG. |
| CSS, JavaScript, bảo mật, API | Dùng công cụ riêng và kiểm thử runtime | Đòi HTML checker phân tích được toàn bộ ứng dụng. |

### 2.1. Nu Html Checker

**Nu Html Checker**, thường gọi là **v.Nu**, là bộ kiểm tra được sử dụng rộng rãi cho HTML hiện đại. Một địa chỉ quen thuộc là:

[W3C Nu Html Checker](https://validator.w3.org/nu/).

Công cụ này thích hợp khi mục tiêu là **kiểm tra tính phù hợp của HTML được parser theo quy tắc HTML hiện hành**. Tùy bản triển khai và cấu hình, checker có thể báo lỗi và cảnh báo cho phần tử, thuộc tính, nội dung lồng, giá trị và một số liên hệ với khả năng tiếp cận.

**Không nên nghĩ mọi bản cài v.Nu đều có cùng tập quy tắc ở mọi thời điểm.** HTML là tiêu chuẩn phát triển liên tục, checker cũng được cập nhật theo phiên bản. Nếu kết quả của hai môi trường khác nhau, hãy ghi lại **phiên bản công cụ và tài liệu được kiểm tra**.

### 2.2. W3C Markup Validation Service truyền thống

Địa chỉ [W3C Markup Validation Service](https://validator.w3.org/) thường gắn với mô hình kiểm tra dựa trên **DTD hoặc profile đánh dấu được khai báo** trong nhiều loại tài liệu truyền thống.

Đây là nguồn công cụ lịch sử quan trọng, nhưng khi kiểm tra HTML hiện đại, cần chọn **bộ kiểm tra đáp ứng HTML hiện hành** thay vì vô tình kiểm tra theo DTD HTML 4 hoặc quy tắc XHTML không phù hợp.

**Quy tắc chọn:** Trang đang được phục vụ bằng `text/html` và dùng thẻ/thuộc tính HTML hiện đại → ưu tiên HTML checker hiện đại; không lấy lỗi từ một profile cũ để kết luận HTML mới “không chuẩn”.

### 2.3. Editor, extension và linter

Các trình soạn thảo có thể tô màu cú pháp, gợi ý tự động đóng thẻ, báo thiếu thuộc tính hoặc chạy linter. Chúng rất hữu ích để **phát hiện sớm khi đang viết**, nhưng:

- Extension có thể dùng bộ quy tắc khác với trình duyệt/checker.
- Một cảnh báo linter có thể là **quy ước dự án**, không phải lỗi HTML conformance.
- File template có cú pháp riêng có thể cần chuyển thành HTML đã render trước khi chạy checker.

Nên xem editor/linter là **bước nhanh**, còn HTML checker và kiểm thử trình duyệt là các bước bổ sung.

## 3. Kiểm tra qua URL, tệp, mã dán hay công cụ cục bộ?

Một checker web thường cung cấp một hoặc nhiều cách nhập:

1. **Nhập địa chỉ URL** để dịch vụ tải tài liệu từ một nguồn mà nó truy cập được.
2. **Tải tệp HTML lên** nếu có chức năng upload.
3. **Dán toàn bộ markup** vào vùng nhập.
4. **Chạy checker tại máy phát triển/CI** với công cụ được cài đặt và phiên bản kiểm soát được.

Chọn phương pháp tùy **nguồn tài liệu** và **quyền riêng tư**.

### 3.1. Kiểm tra URL công khai

Giả sử trang demo tồn tại tại:

```text
https://school.example.test/bai-hoc/html
```

Khi đưa URL vào dịch vụ checker bên ngoài, chính **dịch vụ đó** phải có khả năng tải trang. Nếu URL chỉ truy cập sau VPN, cần đăng nhập hoặc chỉ tồn tại trong `localhost`, checker công khai **không nhất thiết lấy được cùng nội dung** mà bạn nhìn thấy trong trình duyệt.

Các hostname `example.test` trong bài là **dữ liệu giả**, không phải địa chỉ cần truy cập thật.

### 3.2. Kiểm tra tệp HTML trong dự án

Khi có một file `index.html` tự chứa, upload hoặc dán code có thể thuận tiện. Tuy nhiên, nếu file chứa đường dẫn tương đối tới CSS/script/ảnh, checker có thể **không tải hoặc không xác minh đầy đủ các tài nguyên đó**; mục tiêu chính vẫn là markup.

Với site tĩnh được build từ nhiều template, ưu tiên kiểm tra **HTML đầu ra sau build** thay vì chỉ kiểm tra từng file layout chưa có dữ liệu.

### 3.3. Không gửi dữ liệu riêng tư tới dịch vụ công khai

Trước khi dán hoặc tải lên HTML, kiểm tra xem nó có chứa:

- Tên, email, số điện thoại hoặc ghi chú cá nhân thật.
- Token, cookie, khóa API, URL có thông tin xác thực.
- Nội dung nội bộ chưa công bố.
- Dữ liệu khách hàng hoặc tài liệu thuộc phạm vi bảo mật.

Nếu có, **không tự ý gửi nội dung đến dịch vụ validator bên thứ ba**. Có thể chạy bộ kiểm tra phù hợp trong môi trường cục bộ/được phê duyệt, hoặc thay dữ liệu thật bằng dữ liệu giả đủ giống về cấu trúc.

### 3.4. Kiểm tra đúng HTML sẽ được người dùng nhận

Một template như:

```html
<h1>{{ page.title }}</h1>
```

có thể chứa **cú pháp template** chứ chưa phải nội dung HTML được phát đi. Checker sẽ không hiểu tất cả placeholder của hệ thống template và kết quả có thể không đại diện cho trang sau render.

Hãy render template với dữ liệu thử hợp lệ, thu HTML đầu ra rồi kiểm tra nó. Đừng thay mọi ký hiệu template trong mã nguồn thật chỉ để checker “xanh”.

## 4. Một tài liệu chuẩn tối thiểu để làm mốc so sánh

Đầu tiên hãy tạo một file HTML sạch để so sánh với các ví dụ lỗi trong phần sau.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Trang thử nghiệm kiểm tra HTML.">
  <title>Kiểm tra HTML – WEB_HTML</title>
</head>
<body>
  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
    </nav>
  </header>

  <main>
    <h1>Kiểm tra tính hợp lệ của HTML</h1>
    <p>Hãy sửa markup và chạy checker lại.</p>
  </main>

  <footer>
    <p>Ví dụ HTML ngữ nghĩa.</p>
  </footer>
</body>
</html>
```

### 4.1. Vì sao các dòng đầu quan trọng?

- `<!doctype html>` giúp yêu cầu trình duyệt xử lý trang ở **standards mode** hiện đại.
- `<html lang="vi">` khai báo ngôn ngữ chính; quan trọng cho công nghệ hỗ trợ.
- `<meta charset="utf-8">` cho biết encoding tài liệu, cần khớp với byte thực và header server khi áp dụng.
- `<title>` mô tả tài liệu trong tab và nhiều ngữ cảnh điều hướng.
- `<meta name="viewport">` giúp bố cục trên thiết bị di động hoạt động theo cách thường mong đợi.
- `<nav>`, `<main>`, `<h1>` biểu diễn cấu trúc và mục đích rõ ràng.

**Không phải mọi thành phần trong danh sách đều là điều kiện “có thì pass, không có thì fail” giống nhau.** Ví dụ một checker có thể cảnh báo về thiếu `lang` hoặc một khuyến nghị khác; tiêu chí bắt buộc phụ thuộc tiêu chuẩn và tình huống.

### 4.2. Các đường dẫn trong ví dụ chỉ là minh họa

`href="/bai-hoc"` có thể là một URL hoàn toàn hợp lệ về cú pháp, dù ứng dụng chưa triển khai endpoint và nhấn link sẽ nhận 404. **Kiểm tra hợp lệ HTML không tự kiểm tra tồn tại và chức năng của mọi liên kết**.

## 5. Đọc kết quả checker: error, warning và information

Thông thường checker cung cấp thông báo kèm **vị trí**, **loại vấn đề**, **mô tả** và đôi khi **đường dẫn tới tài liệu giải thích**.

| Loại | Ý nghĩa thực hành | Cách xử lý |
| --- | --- | --- |
| **Error** | Phát hiện vi phạm một ràng buộc conformance/cú pháp đang áp dụng. | Ưu tiên sửa, đặc biệt lỗi làm parser đổi cấu trúc hoặc khiến điều khiển sai. |
| **Warning** | Rủi ro, vấn đề có thể ảnh hưởng chất lượng hoặc khuyến cáo cần xem. | Kiểm tra ngữ cảnh; sửa khi có căn cứ. |
| **Info** | Thông tin bổ sung về tài liệu hoặc cách kiểm tra. | Đọc để hiểu và ghi chú khi cần. |

### 5.1. Mẫu thông báo minh họa

```text
Error: Duplicate ID "email" detected.
Location: line 18, column 7

Warning: Section lacks a heading.
Location: line 32, column 3
```

Đây là **thông báo mô phỏng bằng tiếng Anh** để luyện cách đọc, không phải câu chữ hoặc vị trí chắc chắn của một phiên bản checker. Chúng giúp minh họa hai nguyên tắc:

- `id` trùng là vấn đề cần sửa để tránh tham chiếu không xác định.
- Cấu trúc section/heading cần xem mục đích thực tế; đừng lấy một warning giả định làm bằng chứng mọi section không heading đều là lỗi cú pháp bắt buộc.

### 5.2. Dòng lỗi thường là nơi parser phát hiện, chưa chắc nơi bắt đầu lỗi

Ví dụ:

```html
<p>
  Mở đoạn văn
  <div>Nội dung khối</div>
</p>
```

Parser có thể tự kết thúc `p` khi gặp `div`, và sau đó gặp `</p>` không như tác giả mong đợi. Checker có thể báo lỗi tại **thẻ đóng về sau**, nhưng **nguyên nhân sớm hơn** là lồng phần tử không phù hợp.

Vì vậy, khi thấy nhiều lỗi liên tiếp, tìm **lỗi đầu tiên thực sự làm vỡ cấu trúc** thay vì sửa ngẫu nhiên hàng chục dòng phía sau.

### 5.3. Không sửa mù quáng theo số lượng thông báo

Nếu checker báo 30 lỗi sau một chỗ quên dấu nháy, có thể 29 lỗi là hệ quả dây chuyền. Sửa lỗi đầu, chạy lại; danh sách có thể giảm mạnh. Số lượng lỗi **không phải số lượng thay đổi mã bắt buộc**.

## 6. Lỗi cú pháp thẻ, thuộc tính và ký tự đặc biệt

Một số lỗi validator phát hiện trực tiếp từ markup.

### 6.1. Thiếu dấu nháy đóng

```html
<!-- Sai: giá trị thuộc tính bị mở mà chưa đóng. -->
<a href="/guide>Đọc hướng dẫn</a>

<!-- Đúng. -->
<a href="/guide">Đọc hướng dẫn</a>
```

Dấu nháy bị thiếu có thể khiến parser diễn giải nhiều ký tự tiếp theo như một phần giá trị thuộc tính, làm lỗi lan qua các thẻ khác.

### 6.2. Thuộc tính trùng trên cùng phần tử

```html
<!-- Sai: một phần tử có hai thuộc tính class. -->
<p class="note" class="warning">Nội dung.</p>

<!-- Đúng: nhiều class trong một thuộc tính. -->
<p class="note warning">Nội dung.</p>
```

Trong HTML, tên thuộc tính không nên xuất hiện trùng trên cùng một start tag. Trình duyệt có cơ chế phục hồi, nhưng kết quả có thể không như dự định.

### 6.3. Ký tự ampersand trong nội dung và attribute

```html
<!-- Với văn bản, nên viết entity cho dấu & khi cần. -->
<p>Khóa học HTML &amp; CSS</p>

<!-- Với URL trong HTML source, escape & để rõ phân tách query. -->
<a href="/tim-kiem?q=html&amp;lang=vi">
  Xem kết quả tìm kiếm
</a>
```

Trong source HTML, `&amp;` được parser biểu diễn thành ký tự `&` trong giá trị DOM. Việc HTML-escape **không tự làm URL an toàn**; vẫn cần chính sách URL khi dữ liệu không tin cậy.

### 6.4. Thuộc tính Boolean

```html
<input type="checkbox" checked>
<button type="submit" disabled>Chưa thể gửi</button>
```

Với Boolean attributes như `checked`, `disabled` và `required`, **sự hiện diện** của thuộc tính thường biểu thị trạng thái true. Viết:

```html
<!-- Vẫn có disabled, không phải false. -->
<button disabled="false">Nút vẫn bị vô hiệu hóa</button>
```

không làm thuộc tính trở thành false. Đây có thể là **lỗi logic** mà checker không nhất thiết đánh dấu là lỗi conformance, vì một số cú pháp giá trị vẫn được chấp nhận theo quy tắc Boolean. Phải kiểm thử hành vi.

## 7. Thẻ void, thẻ đóng và cấu trúc lồng nhau

HTML phân biệt **void elements** (không có nội dung con trong cú pháp HTML) với phần tử bình thường có nội dung.

Một số void elements thường gặp: `<meta>`, `<link>`, `<img>`, `<input>`, `<br>`, `<hr>`, `<source>`, `<track>`.

### 7.1. Không đóng img như một container

```html
<!-- Không phải cấu trúc img chứa nội dung. -->
<img src="/images/photo.webp" alt="Một lớp học."></img>

<!-- Đúng cú pháp HTML. -->
<img src="/images/photo.webp"
     alt="Một lớp học."
     width="640"
     height="360">
```

Một số công cụ sinh cú pháp có dấu gạch chéo cuối cho void tags, chẳng hạn `<img ... />`. Trong `text/html`, dấu gạch chéo cuối trên **void element** thường không mang ý nghĩa đóng cặp như XML. Không nên suy ra tất cả cú pháp tự đóng đều được phép với mọi thẻ.

### 7.2. div không tự đóng trong HTML text/html

```html
<!-- Sai kỳ vọng: div không phải void element. -->
<div id="box" />

<p>Đoạn sau.</p>
```

Với parser HTML, dấu `/>` không tự đóng `div` như XML. DOM có thể khác điều tác giả tưởng. Hãy viết:

```html
<div id="box"></div>
<p>Đoạn sau.</p>
```

### 7.3. Quan hệ cha–con có quy tắc

Ví dụ lồng sai:

```html
<!-- Sai: div là phần tử không phù hợp bên trong p. -->
<p>
  Phần mô tả
  <div>Thông tin phụ</div>
</p>
```

Sửa:

```html
<p>Phần mô tả.</p>
<div>Thông tin phụ.</div>
```

Tương tự, không đặt tùy ý `<li>` ngoài ngữ cảnh danh sách phù hợp, không lồng `<form>` trong form, và không đặt nội dung tương tác ở những vị trí cấu trúc không cho phép.

### 7.4. HTML có thể cho phép lược bỏ một số end tag

Không phải mọi thẻ đóng bị lược bỏ đều là lỗi. Ví dụ HTML có các quy tắc **optional end tags** trong những ngữ cảnh nhất định. Tuy nhiên, để người học đọc và bảo trì mã dễ hơn, bài này chủ trương **viết thẻ đóng rõ ràng cho các phần tử có nội dung**, trừ khi có lý do cụ thể.

## 8. Parser tự sửa DOM: khác biệt giữa source và Elements

Một lỗi quan trọng của người mới là giả định **DOM trong DevTools luôn giống hệt mã nguồn HTML**.

### 8.1. tbody được parser thêm không nhất thiết là lỗi

Nguồn:

```html
<table>
  <tr>
    <td>Bài học</td>
    <td>Hoàn thành</td>
  </tr>
</table>
```

Trong **Elements**, trình duyệt có thể hiển thị thêm `<tbody>` do thuật toán phân tích bảng. Điều đó **không nhất thiết làm nguồn HTML không hợp lệ**, vì một số phần tử hoặc end tag có thể được suy ra theo quy tắc HTML.

Tuy nhiên, với bảng dữ liệu cần dễ hiểu và tiếp cận, nên viết cấu trúc rõ:

```html
<table>
  <caption>Tiến độ bài học</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>Hoàn thành</td>
    </tr>
  </tbody>
</table>
```

### 8.2. Việc parser phục hồi không biến markup thành hợp lệ

Nếu `<p>` bị đóng sớm do gặp `<div>`, trang vẫn có thể nhìn giống dự định trong một trình duyệt. Nhưng checker có thể nêu lỗi chính xác vì tác giả đã vi phạm quy tắc lồng phần tử.

**Đọc đồng thời**:

- **View Source** hoặc **Network → Response**: HTML được gửi.
- **DevTools Elements**: DOM hiện tại sau parser và script.
- **Thông báo checker**: vị trí/ràng buộc bị vi phạm.
- **Trang hiển thị thực**: hậu quả đối với người dùng.

### 8.3. Đừng dùng Elements để “sửa nguồn” bằng mắt

Sửa trực tiếp node trong Elements thường chỉ thay **DOM ở phiên trình duyệt hiện tại**, không chỉnh file HTML trên máy chủ. Khi tải lại, thay đổi có thể biến mất.

Quy trình đúng: **sửa file/template nguồn → build/render lại → chạy checker → mở lại trang → so DOM và hành vi**.

## 9. ID, class, label và tham chiếu fragment

`id` thường được dùng trong DOM API, fragment link, `<label for>`, ARIA và CSS. Vì thế, trùng ID dễ gây lỗi khó tìm.

### 9.1. Hai id giống nhau

```html
<!-- Sai: ID bị trùng trong cùng document tree. -->
<label for="email">Email đăng ký</label>
<input id="email" name="email" type="email">

<label for="email">Email liên hệ khác</label>
<input id="email" name="contact_email" type="email">
```

Sửa bằng hai ID riêng:

```html
<label for="register-email">Email đăng ký</label>
<input id="register-email"
       name="email"
       type="email">

<label for="contact-email">Email liên hệ</label>
<input id="contact-email"
       name="contact_email"
       type="email">
```

Checker có thể nhận ra ID trùng trong tài liệu được gửi. Nhưng nếu script tạo ID trùng **sau khi tải**, checker chỉ xem HTML nguồn sẽ không thấy lỗi mới.

### 9.2. for phải tham chiếu đúng phần tử điều khiển

```html
<label for="phone">Số điện thoại</label>
<input id="mobile" name="phone" type="tel">
```

Đoạn trên có tên và ID **không khớp**. Sửa:

```html
<label for="phone">Số điện thoại</label>
<input id="phone" name="phone" type="tel">
```

Không nên cho rằng mọi validator đều phát hiện mọi trường hợp label không kết nối hoặc tên điều khiển không tốt. Hãy **click nhãn, Tab tới input, dùng screen reader** và kiểm tra tên truy cập.

### 9.3. Fragment link cần điểm đích thực

```html
<nav aria-label="Trong bài học">
  <a href="#thuc-hanh">Đến phần thực hành</a>
</nav>

<section aria-labelledby="thuc-hanh">
  <h2 id="thuc-hanh">Thực hành</h2>
  <p>Thử mở liên kết và kiểm tra vị trí điều hướng.</p>
</section>
```

`href="#thuc-hanh"` và `id="thuc-hanh"` phải tương ứng. Checker có thể có khả năng phát hiện một số tham chiếu không phù hợp, nhưng **không nên dựa hoàn toàn vào nó** để bảo đảm điều hướng focus hoạt động như mong đợi trên trình duyệt.

### 9.4. class không phải ID

Nhiều phần tử **được phép chia sẻ cùng class**, ví dụ `class="card"`; đó là mô hình bình thường cho CSS. Không nhầm quy tắc duy nhất của ID với class.

## 10. Kiểm tra cấu trúc phần head và metadata

Phần `head` mô tả tài liệu và những tài nguyên liên quan. Một số lỗi chỉ xuất hiện khi trang có metadata không phù hợp hoặc tài nguyên bị đặt sai.

### 10.1. Title rõ và không để trống

```html
<head>
  <meta charset="utf-8">
  <title>Biểu mẫu đăng ký – Thư viện học HTML</title>
</head>
```

Nên tránh những title như “Page”, “Untitled” hoặc lặp cùng một title cho toàn bộ hệ thống. Checker không thể đánh giá đầy đủ **chất lượng nội dung title**, nên cần xem mục đích thật của trang.

### 10.2. Charset và byte thực

```html
<meta charset="utf-8">
```

Tệp cần được lưu thực sự bằng encoding phù hợp. Nếu file dùng một encoding khác nhưng tự khai UTF-8, chữ tiếng Việt có thể bị lỗi hiển thị, dù phần tử `meta` có cú pháp hợp lệ.

Nếu HTML được phục vụ qua HTTP, header `Content-Type` và charset khi có cũng ảnh hưởng cách trình duyệt giải mã. **Kiểm tra encoding là vấn đề của dữ liệu, header và markup**, không chỉ một dòng meta.

### 10.3. Meta viewport giúp di động nhưng không tự tạo responsive layout

```html
<meta name="viewport"
      content="width=device-width, initial-scale=1">
```

Checker có thể chấp nhận dòng này, nhưng không bảo đảm nội dung không tràn ngang hoặc nút đủ lớn. Cần kiểm tra ở viewport hẹp và khi phóng to.

### 10.4. Link tài nguyên có URL hợp lệ nhưng tải lỗi

```html
<link rel="stylesheet" href="/assets/site.css">
```

Dòng trên có thể hoàn toàn hợp lệ về HTML. Nếu `/assets/site.css` trả 404 hoặc MIME sai, đó là lỗi **tải tài nguyên/triển khai**, cần xem Network và server, không phải nhất thiết là lỗi đánh dấu HTML.

## 11. Biểu mẫu: lỗi HTML không chỉ là sai thuộc tính

Biểu mẫu có nhiều quan hệ cần kiểm tra: `form`, các điều khiển, `label`, nhóm `fieldset/legend`, nút submit và endpoint.

### 11.1. Không lồng form

```html
<!-- Sai: form nằm trong một form khác. -->
<form action="/save" method="post">
  <form action="/confirm" method="post">
    <button type="submit">Xác nhận</button>
  </form>
</form>
```

Parser HTML có quy tắc riêng khi gặp form lồng, nên DOM cuối có thể không giống ý định. Sửa thành **một form có nhiều submitter hợp lệ** hoặc **hai form tách rời**, tùy luồng nghiệp vụ.

### 11.2. Không nhầm button với link

```html
<!-- Tác vụ submit: button native. -->
<button type="submit">Gửi phản hồi</button>

<!-- Điều hướng: liên kết có href. -->
<a href="/huong-dan">Đọc hướng dẫn</a>
```

Một `<span onclick="...">` nhìn giống nút có thể không bị checker phát hiện là “nút dùng sai ngữ nghĩa” theo mọi trường hợp, nhưng vẫn gây lỗi **bàn phím và khả năng tiếp cận**.

### 11.3. Label là phần thiết yếu

```html
<form action="/phan-hoi" method="post">
  <label for="feedback-email">Email liên hệ</label>
  <input id="feedback-email"
         name="email"
         type="email"
         autocomplete="email"
         required>

  <label for="feedback-content">Nội dung phản hồi</label>
  <textarea id="feedback-content"
            name="content"
            required></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

Hãy kiểm tra **tên điều khiển, thứ tự focus, lỗi khi thiếu dữ liệu, phương thức gửi và phản hồi từ server**. Checker có thể nêu một số lỗi `label`, nhưng không chứng minh endpoint `/phan-hoi` tồn tại hay xử lý đúng.

### 11.4. Thuộc tính name khác id

- `id` giúp tham chiếu phần tử trong DOM, CSS, nhãn hoặc fragment.
- `name` thường xác định **tên trường được gửi** khi submit form.
- `for` của label tham chiếu `id`, không phải `name`.

Nhầm ba chức năng này có thể tạo form **valid về cú pháp** nhưng gửi thiếu dữ liệu.

### 11.5. Type và constraints không thay validation phía server

```html
<input
  type="email"
  name="email"
  id="email"
  required>
```

`type="email"` và `required` giúp kiểm tra native phù hợp, nhưng **không chứng minh địa chỉ tồn tại, thuộc người gửi hoặc được phép truy cập**. Máy chủ cần xác thực dữ liệu và quyền theo nghiệp vụ, bất kể HTML checker báo gì.

## 12. Bảng dữ liệu: cả conformance lẫn khả năng hiểu quan hệ

Bảng hợp lệ về cú pháp chưa chắc dễ hiểu nếu thiếu tiêu đề và quan hệ hàng/cột.

### 12.1. Cấu trúc bảng có ngữ nghĩa

```html
<table>
  <caption>Kết quả học tập</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Trạng thái</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML cơ bản</th>
      <td>Hoàn thành</td>
      <td>9</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>Đang học</td>
      <td>Chưa chấm</td>
    </tr>
  </tbody>
</table>
```

Checker có thể phát hiện những trường hợp **thẻ bảng đặt sai**, thuộc tính không hợp lệ hoặc cấu trúc không được phép. Nhưng cần thêm **trình đọc màn hình** để kiểm tra khi duyệt một ô, người dùng có biết ô thuộc tiêu đề hàng/cột nào không.

### 12.2. td tô đậm không thay th

```html
<!-- Trông giống tiêu đề bằng mắt nhưng không tạo quan hệ th. -->
<tr>
  <td><strong>Bài học</strong></td>
  <td><strong>Trạng thái</strong></td>
</tr>
```

Đây là ví dụ **có thể không bị báo error chỉ vì dùng td**, nhưng vẫn thiếu ngữ nghĩa cần thiết cho bảng dữ liệu. Dùng `<th>` khi ô thực sự là tiêu đề, bổ sung `scope` hoặc quan hệ khác theo độ phức tạp của bảng.

### 12.3. rowspan/colspan cần kiểm tra bằng nội dung thật

Khi gộp ô, hãy xem lại số cột, cấu trúc header và cách bảng được công bố. Checker có thể phát hiện một số lỗi mô hình bảng, nhưng người học vẫn cần **duyệt bảng bằng công nghệ hỗ trợ** và so với dữ liệu thực tế.

### 12.4. Không dùng bảng chỉ để căn bố cục khi đã có layout phù hợp

Bố cục hai cột văn bản thông thường có thể xây bằng CSS Grid hoặc Flexbox. Bảng chỉ nên biểu diễn **quan hệ dữ liệu theo hàng/cột**. HTML checker không thể luôn quyết định ý định nội dung, nên việc chọn đúng phần tử vẫn cần tác giả đánh giá.

## 13. Ảnh, video, iframe và thuộc tính tài nguyên

Nội dung đa phương tiện thường chứa HTML hợp lệ nhưng có thể thiếu thông tin thay thế, định dạng không hỗ trợ hoặc tài nguyên lỗi.

### 13.1. Ảnh có alt phù hợp

```html
<img
  src="/images/html-dom.webp"
  alt="Sơ đồ: phần tử html chứa head và body; body chứa main."
  width="800"
  height="450">
```

Một checker có thể phát hiện `<img>` thiếu thuộc tính `alt` trong các điều kiện áp dụng. Nhưng nếu tác giả ghi `alt="ảnh"` cho mọi hình, checker **không thể tự suy luận rằng alt mô tả nội dung quá kém**.

Với ảnh trang trí không mang thông tin, `alt=""` có thể phù hợp. Với sơ đồ phức tạp, có thể cần mô tả dài hơn ở nội dung gần hình.

### 13.2. width và height

Khai báo kích thước nội tại giúp trình duyệt tính tỉ lệ và dành không gian trước khi ảnh tải xong. HTML checker có thể nêu lỗi thuộc tính sai cú pháp, nhưng không đo được đầy đủ **layout shift** hoặc chất lượng hiển thị khi mạng chậm.

### 13.3. Video có nhiều source

```html
<video controls width="640" height="360">
  <source src="/media/lesson.webm" type="video/webm">
  <source src="/media/lesson.mp4" type="video/mp4">
  <p>
    Trình duyệt chưa hỗ trợ phát video trong trang.
    <a href="/media/lesson.mp4">Tải bản MP4</a>.
  </p>
</video>
```

Markup có thể hợp lệ dù cả hai file không tồn tại, server trả MIME sai, hoặc video thiếu caption cần thiết. Phải **mở trang, kiểm tra Network, điều khiển media và khả năng tiếp cận**.

### 13.4. Iframe cần tên có ý nghĩa

```html
<iframe
  src="/tai-lieu/bo-sung"
  title="Tài liệu bổ sung về cấu trúc HTML"
  loading="lazy"></iframe>
```

Kiểm tra `title`, nguồn nhúng, chính sách sandbox nếu phù hợp và khả năng dùng khi nội dung ngoài lỗi. Checker có thể báo một số thiếu sót, nhưng **không tự chứng minh nội dung iframe đáng tin hoặc tiếp cận được**.

### 13.5. srcset và resource URLs

Các thuộc tính như `srcset`, `poster`, `href` và `src` cần cú pháp hợp lệ. Tuy nhiên:

- Cú pháp URL đúng không bảo đảm endpoint tồn tại.
- HTTPS không chứng minh tài nguyên an toàn.
- Một `srcset` có thể chứa nhiều ứng viên cần kiểm tra.
- Tài nguyên có thể bị chặn vì CORS, CSP, mixed content hoặc chính sách browser.

Validator không thay thế **kiểm tra bảo mật URL và quá trình tải thực**.

## 14. HTML text/html khác XHTML/XML ở những điểm nào?

Hai tài liệu có hình thức gần giống nhưng được parser theo **hai mô hình khác nhau** nếu MIME type khác.

| Khía cạnh | HTML phục vụ bằng `text/html` | XML/XHTML phục vụ bằng MIME XML phù hợp |
| --- | --- | --- |
| Parser | HTML parser với quy tắc phục hồi lỗi. | XML parser yêu cầu well-formedness chặt chẽ. |
| Thẻ void | `<br>`, `<img>` không có end tag trong cú pháp HTML. | Cú pháp XML thường dùng self-closing khi phần tử rỗng. |
| Phân biệt chữ hoa/chữ thường | Tên phần tử HTML trong parser HTML được xử lý theo quy tắc HTML. | XML có quy tắc phân biệt và namespace riêng. |
| Lược bỏ một số thẻ | HTML có một số optional tags theo quy tắc. | XML yêu cầu cấu trúc đóng đúng. |
| Sai lồng phần tử | HTML parser có thể phục hồi rồi checker báo lỗi conformance. | XML well-formedness có thể thất bại ngay. |

### 14.1. Đừng chuyển sang cú pháp XML chỉ để hết warning

Ví dụ trong tài liệu HTML thông thường:

```html
<br>
<img src="/images/demo.webp" alt="Minh họa.">
```

Đó là cú pháp HTML đúng cho void elements. Không bắt buộc thêm `/>` để “chuẩn XHTML” nếu ứng dụng đang dùng `text/html`.

Ngược lại, nếu tài liệu thực sự cần XHTML/XML, phải thiết kế đúng **namespace, cấu trúc XML, MIME type và bộ quy tắc**; không chỉ đổi đuôi file thành `.xhtml`.

### 14.2. Meta charset không thay XML encoding declaration

Với tài liệu XML/XHTML, cơ chế nhận biết encoding còn liên quan XML declaration và HTTP response. Không giả định một `<meta charset>` trong head có cùng vai trò giống text/html ở mọi bối cảnh XML.

## 15. HTML động, template và khác biệt giữa source với DOM

Một site hiện đại có thể trả HTML tối giản rồi bổ sung toàn bộ giao diện bằng JavaScript.

```html
<main>
  <h1>Danh sách bài học</h1>
  <ul id="lessons">
    <li>HTML cơ bản</li>
  </ul>
</main>

<script>
  const list = document.getElementById("lessons");
  if (list) {
    const item = document.createElement("li");
    item.textContent = "Bài tạo từ JavaScript";
    list.append(item);
  }
</script>
```

### 15.1. Checker URL thường kiểm tra tài liệu được tải, không phải mọi trạng thái sau tương tác

Nếu dùng checker bằng cách nhập URL, dịch vụ có thể kiểm tra **HTML mà nó tự tải được**. Không giả định nó chạy tất cả JavaScript, đăng nhập như người dùng, mở mọi dialog hoặc truy cập toàn bộ DOM sau khi fetch.

Để kiểm tra nội dung động:

1. Kiểm tra **HTML phản hồi ban đầu**.
2. Mở trang trong trình duyệt, để script chạy và tạo DOM.
3. Dùng **Elements** xem cấu trúc sau cập nhật.
4. Trích xuất markup phù hợp vào tài liệu thử **trong môi trường được phép** nếu cần chạy checker cho trạng thái DOM.
5. Kiểm tra thao tác thực bằng bàn phím, screen reader và Network.

**Không dán DOM chứa dữ liệu cá nhân thật sang một dịch vụ web công khai.**

### 15.2. innerHTML không phải ảnh chụp toàn bộ ứng dụng

```javascript
const main = document.querySelector("main");
console.log(main?.outerHTML);
```

`outerHTML` thể hiện một phần DOM được serialize. Nhưng nó không bao gồm doctype của toàn document, không lưu mọi event listener, trạng thái tương tác hoặc tự động biểu diễn tất cả shadow roots.

Nếu muốn kiểm tra một **tài liệu hoàn chỉnh**, cần đặt markup cần thử trong một document HTML có `doctype/html/head/title/body` phù hợp thay vì coi `main.outerHTML` là toàn bộ trang.

### 15.3. Template và Declarative Shadow DOM

```html
<template id="card-template">
  <article>
    <h2>Tên bài học</h2>
    <p>Nội dung mẫu.</p>
  </article>
</template>
```

Nội dung `<template>` là **mẫu chưa được hiển thị như DOM con thông thường của host**. Khi script clone và chèn mẫu, cần kiểm tra ID, quan hệ và cấu trúc tại thời điểm sử dụng.

Với web components hoặc Shadow DOM, một số công cụ checker có thể chưa hỗ trợ đầy đủ các thuộc tính/khả năng mới của HTML Standard. Cần đối chiếu phiên bản checker, cú pháp đặc tả, cách browser thực thi và phạm vi test. **Một warning của checker cũ chưa đủ kết luận tính năng HTML mới không hợp lệ.**

### 15.4. HTML từ API hoặc CMS

Nếu một đoạn bài viết được server hoặc JS lắp từ dữ liệu ngoài, phải:

- Xử lý HTML injection bằng output encoding/sanitization tùy chính sách.
- Kiểm tra URL trong thuộc tính nhận tài nguyên.
- Tránh ID trùng khi nhiều component cùng xuất hiện.
- Kiểm tra heading/order và tên biểu mẫu sau khi render.
- Đảm bảo dữ liệu tải lỗi không khiến toàn bộ nội dung cốt lõi biến mất.

Validation **không tự tạo ranh giới bảo mật**: một chuỗi HTML có thể conformant nhưng vẫn chứa liên kết lừa đảo hoặc nội dung từ nguồn không đáng tin.

## 16. Gỡ lỗi theo quy trình: từ thông báo đến sửa nguyên nhân

Một quy trình cố định hiệu quả hơn việc thay đổi mã tùy cảm giác.

### Bước 1 — Xác định đúng tài liệu

Ghi:

- URL hoặc đường dẫn file.
- Bản build/commit hoặc thời điểm tạo file.
- Content-Type và dạng tài liệu nếu biết.
- Checker và phiên bản/môi trường.
- Cách gửi vào checker: URL, upload, paste hay CLI.

Tránh so kết quả của **hai phiên bản HTML khác nhau** rồi cho rằng checker không ổn định.

### Bước 2 — Chạy checker và lưu kết quả

Ghi tổng số error, warning và một số thông báo tiêu biểu. **Đừng đăng báo cáo công khai nếu chứa URL có token hoặc dữ liệu riêng tư**.

### Bước 3 — Sửa lỗi cấu trúc gốc trước

Ưu tiên:

1. Doctype, cú pháp thẻ/thuộc tính và encoding.
2. Thẻ lồng sai, thiếu thẻ đóng cần thiết, quan hệ cha–con.
3. ID trùng, tham chiếu sai, form lồng.
4. Thuộc tính/giá trị không phù hợp.
5. Những warning/ngữ nghĩa cần xét theo bối cảnh.

Không nhất thiết thứ tự này đúng cho mọi trang, nhưng **lỗi parser gốc** có thể làm phát sinh rất nhiều thông báo dây chuyền.

### Bước 4 — Chạy lại ngay sau một nhóm sửa

Nếu sửa quá nhiều điều cùng lúc, khó biết thay đổi nào đã giải quyết vấn đề hoặc làm phát sinh lỗi mới. Nên sửa một nhóm liên quan, chạy checker lại và so sánh kết quả.

### Bước 5 — Kiểm tra DOM thực

Mở DevTools **Elements** để xem phần tử có được đặt đúng nơi không. Khi nghi parser tự sửa, so với **View Source** hoặc **Network → Response**.

### Bước 6 — Kiểm tra tương tác

Tab/Shift+Tab, Enter/Space, focus, form submit, điều hướng fragment, nội dung mở/đóng và thông báo động. Đừng dừng ở một báo cáo “no errors”.

### Bước 7 — Thử tình huống lỗi

Chặn JavaScript, CSS, ảnh hoặc giả lập mạng chậm để kiểm tra **HTML nền tảng vẫn có ích**. Các lỗi runtime thường **không xuất hiện trong HTML checker**.

### Bước 8 — Ghi kết luận có căn cứ

Mẫu báo cáo:

| Trường | Ví dụ |
| --- | --- |
| Tài liệu | `index.html` bản build thử |
| Checker | Nu Html Checker, ghi phiên bản khi chạy |
| Đầu vào | File HTML đầu ra từ build |
| Lỗi ban đầu | Hai ID `email` trùng |
| Sửa | Đổi thành `register-email` và `contact-email` |
| Kết quả sau sửa | Checker không còn báo ID trùng |
| Kiểm tra thực | Label và fragment trỏ đúng, Tab/focus hợp lý |
| Giới hạn | Chưa kiểm tra endpoint server và ảnh mạng ngoài |

## 17. Tự động hóa validation trong quy trình phát triển

Với dự án có nhiều trang HTML, kiểm tra thủ công từng lần build dễ bỏ sót. Có thể đưa HTML checker vào **quy trình CI/build** theo khả năng của công cụ đang sử dụng.

### 17.1. Xác định thứ cần kiểm tra

- **Tệp HTML tĩnh** được tạo khi build.
- **Trang render từ template** với bộ dữ liệu thử.
- **Một số URL hoặc route đại diện** nếu cần kiểm tra response server.
- **Các trạng thái DOM động quan trọng** bằng kiểm tra bổ sung ngoài bước validator thông thường.

Không nhất thiết gửi cả thư mục source của frontend vào HTML checker nếu bên trong chủ yếu là template chưa render hoặc JavaScript, CSS.

### 17.2. Ví dụ dòng lệnh v.Nu tự chạy tại máy

Nếu dự án đã cài một bản **vnu.jar** tương thích từ nguồn tin cậy, cách gọi minh họa:

```sh
java -jar /path/to/vnu.jar --errors-only ./dist/index.html
```

Hãy kiểm tra hướng dẫn CLI và các tùy chọn của **phiên bản v.Nu thực tế** mà dự án dùng; không coi mọi tùy chọn hoặc cách truyền đường dẫn đều bất biến. Đây là **lệnh minh họa**, bài học này không tải hoặc cài đặt công cụ cho người học.

Một pipeline có thể:

1. Build trang HTML.
2. Chạy HTML checker cho các tệp đầu ra phù hợp.
3. Báo lỗi conformance trong log.
4. Thất bại pipeline nếu có error theo chính sách dự án.
5. Lưu báo cáo khi cần để nhóm phát triển đối chiếu.
6. Tiếp tục kiểm tra accessibility, unit/integration và hiệu năng ở những bước riêng.

### 17.3. Phân biệt “error làm fail” với warning cần đánh giá

Một chính sách phù hợp thường yêu cầu **không có lỗi HTML conformance** trước khi phát hành. Warning có thể được theo dõi và phân loại thay vì tự động coi mọi warning là fatal.

Nhưng các warning liên quan rủi ro nghiêm trọng vẫn cần được xử lý có trách nhiệm. Nhóm dự án nên định nghĩa **mức độ, chủ sở hữu và thời điểm xử lý**, không xóa cảnh báo bằng cách tắt toàn bộ kiểm tra.

### 17.4. Cố định công cụ và ghi phiên bản

Khi checker được cập nhật, tập quy tắc có thể thay đổi. Một build trước đây pass nhưng sau khi nâng checker xuất hiện thông báo mới **không nhất thiết mã vừa bị sửa sai**. Ghi phiên bản checker, so với HTML Standard phù hợp và cập nhật quy trình có kiểm soát.

### 17.5. Không biến checker thành bước gửi dữ liệu nội bộ ra ngoài

Trong CI của dự án có dữ liệu nhạy cảm, nên chạy checker **trong môi trường được phê duyệt**. Không tự động POST mọi HTML build lên dịch vụ validator công khai nếu chưa đánh giá bảo mật và quyền riêng tư.

## 18. Bảng chẩn đoán nhanh: lỗi nào cần công cụ nào?

| Triệu chứng | Công cụ đầu tiên nên dùng | Giải thích |
| --- | --- | --- |
| Thẻ `div` bị đặt sai bên trong `p` | HTML checker + Elements | Kiểm tra conformance và cây DOM sau parser. |
| ID lặp làm nhãn hoạt động bất thường | HTML checker + kiểm tra label/focus | Lỗi ID và tác động đến tham chiếu. |
| Ảnh 404 | DevTools Network | URL/tài nguyên không tồn tại, không nhất thiết lỗi markup. |
| Script lỗi cú pháp | Console + JS tooling | HTML checker không phân tích đầy đủ JavaScript. |
| CSS không áp | Network + Styles/Computed | Kiểm tra request, selector và cascade. |
| Text có trong source nhưng biến mất sau tải | Elements + Console + DOM breakpoints | Có thể bị JS xóa hoặc ẩn. |
| Tên nút không được screen reader công bố | Accessibility tree + screen reader | Validator chỉ phát hiện một phần vấn đề. |
| Form submit tới endpoint sai | Network + DOM attributes + server | `action/formaction` và hành vi gửi thực. |
| Trang trắng khi tắt JS | Kiểm thử no-JS + HTML source | Nội dung nền tảng chưa có hoặc script tạo toàn bộ UI. |
| Trình duyệt báo mixed content/CORS/CSP | Console + Network + response headers | Ranh giới tải và bảo mật, không phải chỉ conformance HTML. |
| Trang chậm hoặc layout shift | Performance + Network | Thời điểm tải tài nguyên, hình ảnh và bố cục. |
| Lỗi bảng chỉ xuất hiện khi duyệt bằng screen reader | HTML checker + kiểm thử bảng | Cần đánh giá `th`, `scope` và quan hệ thực. |
| Checker phàn nàn phần tử HTML mới | So phiên bản checker và HTML Standard | Công cụ có thể chưa cập nhật hoặc cấu trúc thật sai. |
| Checker URL báo khác file trên máy | So response, cache, auth và build | Có thể kiểm tra **không cùng tài liệu**. |

**Quy tắc:** xác định “đang kiểm tra cấu trúc HTML, dữ liệu tải, code chạy hay trải nghiệm?” trước khi chọn công cụ. Dùng sai công cụ có thể tạo kết luận sai dù phép kiểm tra được thực hiện đúng.

## 19. Bài thực hành: tìm lỗi trong trang đăng ký học HTML

**Bối cảnh:** Một trang đăng ký khóa học đã được dựng bằng HTML nhưng tác giả chưa chạy checker. Đường dẫn `/dang-ky` là endpoint minh họa; người học không cần gửi dữ liệu thật.

### Phần A — Trang có lỗi cố ý

Lưu đoạn sau vào **một file thử nghiệm riêng trong môi trường học của bạn** và gửi vào checker phù hợp. Những lỗi trong ví dụ là **cố ý**, không phải mẫu nên sử dụng trong sản phẩm.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Đăng ký HTML</title>
</head>
<body>
  <main>
    <h1>Đăng ký học HTML</h1>

    <p>
      Hãy xem nội dung
      <div>khóa học trước khi đăng ký</div>
    </p>

    <form action="/dang-ky" method="post">
      <label for="email">Email</label>
      <input id="email" name="email" type="email">

      <label for="email">Email xác nhận</label>
      <input id="email" name="confirm_email" type="email">

      <form action="/luu-nhap" method="post">
        <button type="submit">Lưu nháp</button>
      </form>

      <button type="submit">Đăng ký</button>
    </form>

    <table>
      <tr>
        <td><strong>Bài học</strong></td>
        <td><strong>Trạng thái</strong></td>
      </tr>
      <tr>
        <td>HTML cơ bản</td>
        <td>Đang mở</td>
      </tr>
    </table>

    <img src="/images/course-cover.webp">

    <p><a>Đọc hướng dẫn</a></p>
  </main>
</body>
</html>
```

### Phần B — Ghi nhận kết quả checker

Hãy thử trả lời:

1. Checker nào phù hợp với tài liệu `<!doctype html>` ở trên và vì sao?
2. Đoạn nào làm parser có thể **tự đóng `p`**?
3. ID nào bị trùng, và nó ảnh hưởng đến `label for` thế nào?
4. Vì sao `form` bên trong form là vấn đề cấu trúc?
5. Vì sao một bảng dùng `td` tô đậm vẫn cần đánh giá lại ngữ nghĩa?
6. Ảnh thiếu thông tin gì để người dùng không nhìn thấy ảnh vẫn hiểu nội dung?
7. `<a>Đọc hướng dẫn</a>` có thật sự là liên kết điều hướng không khi thiếu `href`?
8. Có thể có bao nhiêu thông báo lỗi, và vì sao **không nên đoán số lỗi cố định** khi chưa chọn phiên bản checker?
9. Nếu file `/images/course-cover.webp` không tồn tại, checker HTML sẽ chứng minh được điều đó không?
10. Khi sửa xong conformance, còn phải kiểm tra gì trước khi coi trang dùng được?

### Phần C — Sửa trang

Yêu cầu:

- Viết một tài liệu HTML hoàn chỉnh, giữ `lang="vi"`, `title` và heading chính.
- Thay cấu trúc `p/div` sai bằng các đoạn hoặc section hợp lệ.
- Đặt **hai ID khác nhau** cho hai trường email và liên kết đúng label.
- Chọn **một form** có cơ chế submit rõ ràng, không lồng form.
- Dùng `<table>`, `<caption>`, `<th>` và `scope` phù hợp.
- Bổ sung `alt` mô tả nội dung ảnh.
- Dùng `<a href>` cho liên kết điều hướng, hoặc `<button>` cho tác vụ tương tác.
- Giữ trang có thể đọc khi CSS/JS/ảnh không tải.
- Chạy checker lại sau sửa; ghi **lỗi đã hết và những việc checker chưa kiểm tra được**.

### Phần D — Một cách sửa để đối chiếu

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký học HTML – Thư viện học tập</title>
</head>
<body>
  <main>
    <h1>Đăng ký học HTML</h1>
    <p>Hãy xem nội dung khóa học trước khi đăng ký.</p>

    <section aria-labelledby="register-heading">
      <h2 id="register-heading">Thông tin đăng ký</h2>

      <form action="/dang-ky" method="post">
        <label for="email-register">Email</label>
        <input
          id="email-register"
          name="email"
          type="email"
          autocomplete="email"
          required>

        <label for="email-confirm">Email xác nhận</label>
        <input
          id="email-confirm"
          name="confirm_email"
          type="email"
          autocomplete="email"
          required>

        <button type="submit">Đăng ký</button>
      </form>
    </section>

    <section aria-labelledby="courses-heading">
      <h2 id="courses-heading">Các bài học</h2>

      <table>
        <caption>Trạng thái khóa học</caption>
        <thead>
          <tr>
            <th scope="col">Bài học</th>
            <th scope="col">Trạng thái</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">HTML cơ bản</th>
            <td>Đang mở</td>
          </tr>
        </tbody>
      </table>

      <img
        src="/images/course-cover.webp"
        alt="Bìa giới thiệu khóa học HTML."
        width="640"
        height="360">

      <p>
        <a href="/huong-dan">Đọc hướng dẫn đăng ký</a>.
      </p>
    </section>
  </main>
</body>
</html>
```

**Ghi chú:** URL `/dang-ky`, `/huong-dan` và file ảnh là **dữ liệu minh họa**. Bài thực hành này chỉ sửa markup; nó không triển khai endpoint server. Kiểm tra email xác nhận có **trùng giá trị với email chính** cũng cần logic ở client/server phù hợp, không được giải quyết chỉ bằng việc đổi ID.

### Phần E — Thử nghiệm sau sửa

1. Chạy checker cho HTML đã sửa, ghi lại danh sách error/warning.
2. Mở **View Source** và **Elements** để xác nhận DOM đúng cấu trúc.
3. Tab tới email, email xác nhận và nút submit; xem label và focus.
4. Thử nhập email sai cú pháp và kiểm tra phản hồi native của browser.
5. Dùng trình đọc màn hình, nghe cấu trúc heading, bảng và nhãn biểu mẫu.
6. Chặn ảnh, xem `alt` và mô tả gần đó có giúp hiểu nội dung không.
7. Tắt CSS và JavaScript; cấu trúc HTML, nhãn và form nền tảng còn dùng được không?
8. Nếu có server thật, kiểm tra lỗi khi endpoint không tồn tại, lỗi validation và không tuyên bố đăng ký thành công khi chưa có phản hồi đáng tin.
9. Đổi một URL thành 404 để thấy vì sao validator HTML có thể vẫn không báo lỗi markup.
10. Ghi lại những vấn đề **không thể kết luận chỉ từ validator**.

### Câu hỏi tự kiểm tra

1. Vì sao “trình duyệt mở được trang” không chứng minh HTML hợp lệ?
2. Với trang `text/html` hiện đại, nên ưu tiên loại checker nào?
3. Khi nào một checker kiểu DTD cũ có thể tạo kết luận không phù hợp?
4. Những phương thức phổ biến để đưa HTML vào checker là gì?
5. Vì sao không gửi HTML có dữ liệu khách hàng tới validator công khai?
6. Error và warning khác nhau thế nào?
7. Vì sao vị trí lỗi được báo có thể nằm sau vị trí lỗi gốc?
8. `<div />` có tự đóng như XML khi parse bằng `text/html` không?
9. `tbody` xuất hiện trong Elements mà không có trong source có tự chứng minh HTML sai không?
10. Vì sao `id` cần duy nhất trong phạm vi phù hợp?
11. `name`, `id` và `for` có cùng mục đích không?
12. Một bảng dùng `td` cho hàng tiêu đề có thể hợp lệ nhưng vẫn khó hiểu vì sao?
13. `alt="ảnh"` có tự đạt mục tiêu mô tả nội dung không?
14. Validator có bảo đảm đường dẫn `href` trả HTTP 200 không?
15. HTML checker có chạy mọi tương tác JS trong trang không?
16. Vì sao một đoạn `outerHTML` chưa phải document HTML đầy đủ?
17. Khi script tạo node sau tải, cần bổ sung kiểm tra gì?
18. Tại sao CI nên kiểm tra **HTML sau render/build** thay vì template chưa xử lý?
19. Khi checker nâng phiên bản và xuất hiện warning mới, nên làm gì?
20. “Không có lỗi HTML” có thay thế kiểm tra bàn phím, screen reader, bảo mật và hiệu năng không?

**Đối chiếu nhanh:** (1) Parser có phục hồi lỗi. (2) HTML checker hiện đại như v.Nu. (3) Đang áp profile không tương ứng với HTML hiện hành. (4) URL, upload, paste hoặc CLI/cục bộ. (5) Rủi ro lộ dữ liệu. (6) Error là phát hiện vi phạm conformance; warning cần đánh giá ngữ cảnh. (7) Parser phát hiện hệ quả sau lỗi đầu. (8) Không. (9) Không, parser có thể tự chèn. (10) Tránh tham chiếu mơ hồ. (11) Không. (12) Thiếu quan hệ heading dữ liệu. (13) Không. (14) Không. (15) Không được giả định như vậy. (16) Thiếu doctype, head và trạng thái runtime. (17) Kiểm tra DOM sống, nội dung mới, focus và hành vi. (18) Template chưa phải HTML cuối cùng. (19) Ghi phiên bản, đối chiếu quy tắc và kiểm tra lại. (20) Không.

## 20. Ghi nhớ và quy trình áp dụng

- **Chọn validator theo loại tài liệu**: Với trang HTML hiện đại phục vụ bằng `text/html`, ưu tiên **Nu Html Checker hoặc công cụ kiểm tra HTML hiện hành**. Không dùng quy tắc HTML 4/XHTML cũ để bác bỏ những phần tử hợp lệ của HTML hiện đại.
- **HTML hợp lệ là nền tảng, không phải kết luận cuối**: Checker có thể tìm lỗi cú pháp, lồng thẻ, ID và thuộc tính; nó không bảo đảm link hoạt động, form được xử lý, ảnh tải được hoặc nội dung dễ tiếp cận.
- **Phân biệt error, warning và info**. Sửa lỗi cấu trúc gốc trước, chạy lại sau mỗi nhóm sửa; không chạy theo số lượng thông báo một cách máy móc.
- **View Source/Network Response khác DOM trong Elements**. Parser có thể tự thêm/sửa node, script có thể tạo giao diện mới. Kiểm tra đúng trạng thái HTML cần đánh giá.
- **Không dùng HTML checker làm công cụ bảo mật hoặc WCAG toàn diện**. Cần thêm kiểm tra URL/CSP/CORS, server, bàn phím, screen reader, khả năng sử dụng và hiệu năng.
- **Bảo vệ dữ liệu kiểm thử**: Không đưa HTML chứa thông tin cá nhân, token hoặc tài liệu nội bộ lên dịch vụ validator công khai khi chưa được phép.
- **Tự động hóa khi phù hợp**: Kiểm tra HTML sau build/render trong CI, cố định phiên bản checker và có quy tắc xử lý error/warning rõ ràng.
- **Giữ khả năng hoạt động khi lỗi**: Trang WEB_HTML vẫn cần heading, liên kết, biểu mẫu có nhãn, văn bản thay thế và đường sử dụng cơ bản khi CSS, JS hoặc tài nguyên bên ngoài gặp sự cố.

### Tài liệu tham khảo kỹ thuật

- [WHATWG HTML Living Standard](https://html.spec.whatwg.org/multipage/).
- [W3C Nu Html Checker](https://validator.w3.org/nu/).
- [Nu Html Checker – dự án nguồn](https://github.com/validator/validator).
- [W3C Markup Validation Service](https://validator.w3.org/).
- [W3C WAI – Kiểm tra và đánh giá khả năng tiếp cận](https://www.w3.org/WAI/test-evaluate/).
- [MDN – HTML](https://developer.mozilla.org/en-US/docs/Web/HTML).
- [MDN – Document Object Model](https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model).

Hãy bắt đầu bằng một tài liệu HTML nhỏ, **chạy checker phù hợp**, sửa lỗi được báo từ gốc, rồi mở trang trong trình duyệt để kiểm tra DOM và trải nghiệm người dùng. Một quy trình gỡ lỗi tốt không dừng ở thông báo “valid”: nó chứng minh markup **đúng cấu trúc, dễ hiểu, dễ tiếp cận và còn sử dụng được khi tài nguyên tải chậm hoặc gặp lỗi**.

