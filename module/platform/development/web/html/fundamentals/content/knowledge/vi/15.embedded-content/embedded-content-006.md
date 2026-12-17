# `srcdoc`, nguồn dữ liệu và giới hạn tin cậy

> **Chương:** Nội dung nhúng  
> **Trọng tâm:** Sử dụng thuộc tính `srcdoc` của `<iframe>` để nhúng một tài liệu HTML ngay trong trang, hiểu nguồn dữ liệu và nguồn gốc bảo mật của tài liệu nhúng, và đặt giới hạn an toàn khi nội dung không hoàn toàn đáng tin cậy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `<iframe>`, `src` và `srcdoc` khác nhau thế nào; nhận biết địa chỉ `about:srcdoc`.
2. Viết ví dụ nhúng HTML tĩnh bằng `srcdoc`, biết cách mã hóa chuỗi HTML khi đặt bên trong thuộc tính.
3. Phân tích cách trình duyệt tạo tài liệu, DOM và ngữ cảnh duyệt riêng cho `<iframe>`.
4. Giải thích nguồn gốc (*origin*) mặc định của `srcdoc` và tác động của `sandbox` đến script, biểu mẫu, điều hướng và quan hệ với trang cha.
5. Nhận biết rủi ro chèn HTML không tin cậy, bao gồm XSS, truy cập DOM trang cha, truy vấn mạng và làm lộ dữ liệu.
6. Chọn cách hiển thị dữ liệu văn bản an toàn; phân biệt escape dữ liệu với vệ sinh HTML (*sanitization*), CSP và Trusted Types.
7. Thiết kế tài liệu nhúng dễ tiếp cận, có tên rõ ràng và đường dự phòng nếu iframe không tải hoặc không được phép nhúng.
8. Kiểm thử trạng thái tải chậm, chặn script/tài nguyên và các quyền được cấp cho nội dung nhúng trước khi triển khai.

## 1. Tình huống: xem trước một bài học HTML

Một nền tảng học HTML muốn cho học viên xem bản mẫu ngay trong trang bài học. Người dùng cần xem tiêu đề, đoạn văn và danh sách của một ví dụ mà không rời khỏi tài liệu hiện tại.

Có ít nhất ba hướng:

- **Đặt nội dung trực tiếp vào trang:** phù hợp khi văn bản là một phần của bài học và không cần ngữ cảnh tài liệu riêng.
- **Nhúng tài liệu bằng `<iframe src="...">`:** phù hợp khi nội dung được phục vụ từ một URL, ví dụ một trang demo đã được lưu và phân phối riêng.
- **Nhúng tài liệu bằng `<iframe srcdoc="...">`:** phù hợp với tài liệu HTML nhỏ được cung cấp ngay từ trang cha hoặc tạo ở phía ứng dụng, ví dụ bản xem trước HTML.

`srcdoc` tiện cho việc học và xem trước nhưng **không phải một cơ chế bảo mật mặc định**. Khi tài liệu nhúng chứa mã HTML từ học viên hoặc từ một bên không tin cậy, cách thiết kế vùng cách ly quan trọng không kém nội dung được hiển thị.

### 1.1. Các khái niệm cơ bản

| Khái niệm | Ý nghĩa |
| --- | --- |
| `<iframe>` | Phần tử nhúng một ngữ cảnh duyệt khác bên trong trang hiện tại. |
| `src` | Địa chỉ tài nguyên cần tải vào khung nhúng. |
| `srcdoc` | Chuỗi mã HTML dùng làm **tài liệu nguồn** của khung nhúng. |
| `about:srcdoc` | Địa chỉ đặc biệt biểu thị tài liệu được tạo từ `srcdoc`. |
| `sandbox` | Thuộc tính đặt một tập hạn chế đối với ngữ cảnh duyệt nhúng. |
| *Origin* | Bộ thông tin nguồn gốc bảo mật (thường gồm scheme, host, port) dùng trong chính sách cùng nguồn. |
| *Untrusted HTML* | Mã HTML do người dùng hoặc nguồn chưa được kiểm chứng cung cấp; có thể chứa nội dung/hành vi không mong muốn. |

Một iframe tạo ra **tài liệu con** với DOM riêng, nằm trong một ngữ cảnh duyệt lồng trong trang cha. “DOM riêng” **không đồng nghĩa với bị cách ly về quyền**: mức truy cập giữa hai tài liệu còn phụ thuộc nguồn gốc và các hạn chế bảo mật.

## 2. Cú pháp `srcdoc`: đặt tài liệu HTML ngay trong thuộc tính

Ví dụ nhỏ:

~~~html
<iframe
  title="Bản xem trước đoạn văn HTML"
  srcdoc="&lt;!doctype html&gt;&lt;html lang='vi'&gt;&lt;body&gt;&lt;p&gt;Xin chào HTML!&lt;/p&gt;&lt;/body&gt;&lt;/html&gt;"
  sandbox=""
  width="480"
  height="180">
</iframe>
~~~

Khi trình duyệt phân tích mã HTML ngoài, các ký tự tham chiếu như `&lt;` và `&gt;` được giải mã, nên giá trị thực của `srcdoc` chứa một đoạn HTML:

~~~html
<!doctype html>
<html lang="vi">
  <body>
    <p>Xin chào HTML!</p>
  </body>
</html>
~~~

Tài liệu này được phân tích riêng trong iframe; đoạn `<p>` là phần tử thuộc **DOM bên trong khung**, không tự động trở thành con của `<body>` trang cha.

**Vì sao cần escape trong thuộc tính?** Vì `srcdoc="..."` là một chuỗi được đặt **bên trong cú pháp HTML của trang cha**. Nếu đưa thẳng các dấu ngoặc và dấu nháy không được xử lý vào thuộc tính, trình phân tích có thể hiểu nhầm ranh giới thuộc tính hoặc thẻ.

Khi viết `srcdoc` trong HTML:

- Biểu diễn dấu `&` bằng `&amp;` khi cần để tránh nhầm với cú pháp tham chiếu ký tự.
- Nên biểu diễn `<` và `>` bằng `&lt;` và `&gt;` để rõ ràng, giảm nguy cơ nhầm lớp cú pháp.
- Nếu thuộc tính ngoài dùng dấu `"`, các dấu `"` thuộc nội dung bên trong cần được viết thành `&quot;`, hoặc tránh xung đột bằng cách dùng dấu nháy đơn ở phần phù hợp.
- Không tự ghép dữ liệu người dùng trực tiếp vào chuỗi nguồn HTML rồi mặc định rằng việc dùng `srcdoc` làm nó an toàn.

### 2.1. Giá trị của `srcdoc` là tài liệu, không phải đường dẫn

So sánh hai đoạn:

~~~html
<!-- Tải một tài liệu từ URL -->
<iframe
  title="Trang hướng dẫn từ URL"
  src="/vi-du/huong-dan.html">
</iframe>

<!-- Đọc HTML trực tiếp từ giá trị thuộc tính -->
<iframe
  title="Ví dụ nội tuyến"
  srcdoc="&lt;p&gt;Nội dung được tạo trong iframe.&lt;/p&gt;">
</iframe>
~~~

Ở trường hợp thứ nhất, trình duyệt cần tải tài liệu từ đường dẫn `/vi-du/huong-dan.html`, nếu máy chủ có cung cấp. Ở trường hợp thứ hai, văn bản nguồn của tài liệu con đã có trong mã HTML trang cha.

**Điều này không có nghĩa `srcdoc` luôn hoạt động ngoại tuyến.** Trang cha vẫn phải được tải tới trình duyệt; CSS, hình ảnh, phông chữ hoặc script bên trong tài liệu con có thể cần tải thêm từ mạng.

### 2.2. Nếu có cả `src` và `srcdoc` thì sao?

Khi trình duyệt hỗ trợ `srcdoc`, **`srcdoc` được ưu tiên** làm tài liệu nguồn của iframe; không cần xem `src` là một bước tải tiếp theo của cùng tài liệu.

~~~html
<iframe
  title="Bản xem trước HTML"
  src="/vi-du/du-phong.html"
  srcdoc="&lt;p&gt;Bản xem trước nội tuyến.&lt;/p&gt;"
  sandbox="">
</iframe>
~~~

Trong môi trường hỗ trợ `srcdoc`, khung sẽ dùng nội dung `<p>` nhúng trực tiếp. Ở một môi trường cũ không nhận biết `srcdoc`, `src` có thể đóng vai trò nguồn dự phòng **nếu** tài liệu tại đường dẫn đó tồn tại và chính sách tải cho phép.

Đừng dùng ví dụ trên để suy ra “nếu `srcdoc` tải lỗi thì trình duyệt sẽ tự thay bằng `src`”. Việc hỗ trợ tính năng và việc một tài nguyên con tải thất bại là **hai loại tình huống khác nhau**.

### 2.3. Cập nhật qua JavaScript

DOM cung cấp thuộc tính `HTMLIFrameElement.srcdoc` để đọc hoặc đặt nội dung HTML:

~~~html
<iframe
  id="khung-vi-du"
  title="Ví dụ HTML cơ bản"
  sandbox=""
  width="480"
  height="200">
</iframe>

<script>
  const khung = document.getElementById("khung-vi-du");

  // Chỉ dùng một chuỗi HTML tĩnh do ứng dụng kiểm soát.
  khung.srcdoc =
    "<!doctype html><html lang='vi'><body>" +
    "<h1>Xin chào!</h1><p>Đây là tài liệu nhúng.</p>" +
    "</body></html>";
</script>
~~~

**Phân biệt hai lớp mã hóa:** khi đặt chuỗi trực tiếp qua thuộc tính DOM `iframe.srcdoc` trong JavaScript, chuỗi đó được diễn giải là **nguồn HTML của tài liệu con**; không phải mã nguồn thuộc tính HTML bên ngoài. Bạn không cần mã hóa toàn bộ dấu `<` thành `&lt;` như trong thuộc tính mã nguồn của trang cha. Nhưng **mọi dữ liệu không tin cậy chèn vào nguồn HTML đó vẫn cần được xử lý an toàn**.

Lưu ý: ở trang có thực thi chính sách **Trusted Types** yêu cầu `TrustedHTML` đối với các điểm nhận HTML, gán một chuỗi thông thường vào `srcdoc` có thể bị từ chối. Phần bảo mật sẽ giải thích vì sao không nên vô hiệu hóa chính sách chỉ để ví dụ chạy được.

### 2.4. Tài liệu nguồn nên có cấu trúc rõ ràng

Với ví dụ phức tạp, nên dùng tài liệu HTML hợp lệ, có:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ví dụ nội dung nhúng</title>
  </head>
  <body>
    <h1>Bài học HTML</h1>
    <p>Tài liệu này được hiển thị trong khung nhúng.</p>
  </body>
</html>
~~~

Việc viết đủ cấu trúc không làm thay đổi bản chất `srcdoc`, nhưng giúp người học hiểu tài liệu nhúng cũng có `head`, `body`, tiêu đề và DOM của chính nó. Trong một số ví dụ ngắn, trình phân tích có thể tự tạo các phần tử cấu trúc bị lược bỏ.

## 3. Tài liệu con dùng địa chỉ và đường dẫn tài nguyên nào?

Khi iframe dùng `srcdoc`, địa chỉ tài liệu của nó được biểu diễn bằng **`about:srcdoc`**.

Điểm dễ nhầm: dù địa chỉ tài liệu là `about:srcdoc`, các URL tương đối trong nội dung `srcdoc` mặc định được phân giải dựa trên **URL cơ sở của tài liệu nhúng nó** (chịu ảnh hưởng của cấu hình URL cơ sở của trang cha).

Ví dụ trang cha đang ở:

~~~text
https://learn.example.org/khoa-hoc/html/bai-1
~~~

Nguồn `srcdoc` có thể chứa:

~~~html
<a href="tai-lieu.html">Đọc tài liệu</a>
<img src="images/bieu-do.png" alt="Biểu đồ minh họa">
~~~

Trình duyệt có thể phân giải các đường dẫn này tương ứng với vị trí cơ sở của trang cha, chẳng hạn:

~~~text
https://learn.example.org/khoa-hoc/html/tai-lieu.html
https://learn.example.org/khoa-hoc/html/images/bieu-do.png
~~~

**Không** tự suy ra URL tương đối từ chữ `about:srcdoc`. Cũng không mặc định rằng đường dẫn tương đối luôn là “đường dẫn của iframe” độc lập với trang cha.

### 3.1. Khi nguồn nhúng được tái sử dụng ở nhiều URL

Nếu trang cha có thể thay đổi URL, một đường dẫn tương đối bên trong `srcdoc` có thể vô tình trỏ đến tài nguyên khác. Có thể tránh sự mơ hồ bằng:

- Dùng URL tuyệt đối đã kiểm chứng cho tài nguyên phải tải từ một máy chủ cụ thể.
- Dùng đường dẫn từ gốc website khi đúng ngữ cảnh.
- Quản lý URL cơ sở bằng `<base href="...">` **bên trong tài liệu con**, nếu ứng dụng kiểm soát toàn bộ nguồn HTML và hiểu tác động của phần tử này.
- Tránh yêu cầu tải tài nguyên bên ngoài nếu bản xem trước chỉ cần minh họa cấu trúc HTML.

Ví dụ:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <base href="https://static.example.org/examples/">
  </head>
  <body>
    <img src="images/so-do.png" alt="Sơ đồ phần tử HTML">
  </body>
</html>
~~~

Trong ví dụ, địa chỉ ảnh được phân giải theo URL cơ sở vừa khai báo. Đây là cú pháp minh họa; muốn hiển thị ảnh thực tế, tài nguyên phải tồn tại và được máy chủ cho phép truy cập. `<base>` cũng ảnh hưởng đến cách phân giải nhiều liên kết tương đối và fragment, nên không thêm nó tùy tiện.

### 3.2. `srcdoc` không bảo đảm không có truy cập mạng

Một tài liệu nhúng có thể yêu cầu tải:

~~~html
<img src="https://cdn.example.org/image.png" alt="Ảnh minh họa">
<link rel="stylesheet" href="https://cdn.example.org/example.css">
~~~

Nếu chính sách của trình duyệt, CSP và các điều kiện mạng cho phép, những tài nguyên này có thể được yêu cầu qua mạng **dù nguồn HTML ban đầu nằm trong `srcdoc`**.

Ngay cả khi iframe có `sandbox=""`, **không được coi sandbox là công tắc chặn mọi request mạng**. Một nội dung không tin cậy có thể cố tải hình ảnh hoặc tài nguyên từ nơi khác, tiềm ẩn rủi ro tiết lộ thông tin. Đối với dữ liệu nhạy cảm, cần chính sách mạng, nội dung và quyền phù hợp, không chỉ một thuộc tính `sandbox`.

## 4. Ranh giới tin cậy: DOM riêng không có nghĩa là origin riêng

Đây là phần quan trọng nhất của bài học.

Theo chính sách cùng nguồn (*same-origin policy*), trình duyệt giới hạn việc một tài liệu truy cập dữ liệu/DOM của tài liệu khác dựa trên **origin**. Một origin thường được xác định bằng bộ ba scheme, host và port của URL web.

Với iframe `srcdoc` **không bị sandbox ép thành origin mờ**, tài liệu con thường **kế thừa origin của trang nhúng**. Nghĩa là nếu trang cha có quyền truy cập dữ liệu trong origin đó, một script nguy hiểm chạy trong tài liệu con có thể có quyền tương tự đối với các tương tác cùng nguồn được trình duyệt cho phép.

### 4.1. Ví dụ nguy cơ khi không đặt giới hạn

~~~html
<!-- Chỉ để phân tích rủi ro; không dùng với HTML người dùng nhập. -->
<iframe
  title="Bản xem trước chưa cách ly"
  srcdoc="&lt;p&gt;Nội dung HTML từ nguồn khác&lt;/p&gt;">
</iframe>
~~~

Nội dung hiện trong iframe nhưng **không mặc nhiên bị cô lập về origin**. Nếu ứng dụng thay `srcdoc` bằng HTML do người dùng nhập có chứa script hoặc hành vi chủ động nguy hiểm, việc nhúng trực tiếp có thể trở thành một đường **cross-site scripting (XSS)** trong ngữ cảnh website.

**Tuyệt đối không dùng `srcdoc` không giới hạn quyền như một “hộp cát” cho HTML không tin cậy.**

### 4.2. `sandbox` đặt những hạn chế mặc định nào?

Thuộc tính `sandbox` là công cụ quan trọng để hạn chế khả năng của tài liệu nhúng.

~~~html
<iframe
  title="Bản xem trước HTML chỉ đọc"
  sandbox=""
  srcdoc="&lt;h1&gt;Ví dụ&lt;/h1&gt;&lt;p&gt;Một đoạn văn.&lt;/p&gt;">
</iframe>
~~~

Khi thuộc tính `sandbox` **có mặt và không có token cấp quyền**, iframe chịu tập hạn chế mạnh, bao gồm:

- Không được chạy script theo cách thông thường.
- Tài liệu con được đưa vào **origin mờ (opaque origin)** thay vì giữ đặc quyền same-origin của trang cha.
- Các hành vi như gửi biểu mẫu, mở popup hoặc điều hướng cửa sổ cấp trên bị hạn chế, trừ khi được cấp quyền tương ứng.
- Một số tính năng khác cũng bị hạn chế theo cơ chế sandbox của HTML.

**Điểm quan trọng:** `sandbox=""` có tác dụng. Nếu **bỏ hẳn thuộc tính `sandbox`**, bạn không còn tập hạn chế đó. Đây không phải thuộc tính boolean theo kiểu “có giá trị false thì tắt”; nó nhận tập token cho phép nới lỏng từng hạn chế.

Trong bản xem trước nội dung HTML **chỉ để đọc**, `sandbox=""` thường là điểm khởi đầu an toàn hơn so với không dùng sandbox. Nhưng vẫn cần xem xét dữ liệu đầu vào và tài nguyên mạng.

### 4.3. Các token thường gặp và cái giá của việc cấp quyền

| Cấu hình | Ý nghĩa thực hành |
| --- | --- |
| `sandbox=""` | Giữ các hạn chế mặc định mạnh nhất của iframe sandbox. |
| `sandbox="allow-scripts"` | Cho phép script trong iframe chạy, nhưng không tự cấp lại origin của trang cha. |
| `sandbox="allow-forms"` | Cho phép hoạt động gửi biểu mẫu theo phạm vi token này. |
| `sandbox="allow-popups"` | Nới lỏng hạn chế tạo cửa sổ hoặc popup mới. |
| `sandbox="allow-same-origin"` | Không áp dụng hạn chế ép iframe sang origin mờ; với `srcdoc` có thể giữ quan hệ cùng nguồn với trang cha. |
| `sandbox="allow-top-navigation-by-user-activation"` | Cho phép một số điều hướng cửa sổ cấp trên gắn với thao tác người dùng. |

Các token trên **không đồng nghĩa với bảo đảm hành động sẽ thành công**. Trình duyệt, các chính sách khác và bối cảnh cụ thể vẫn có thể giới hạn hoặc từ chối hành vi.

**Chỉ cấp token khi có nhu cầu đã xác định, đã kiểm thử và được chấp nhận về rủi ro.**

### 4.4. Vì sao `allow-scripts` kết hợp `allow-same-origin` đặc biệt nguy hiểm?

~~~html
<!-- Không dùng mẫu này để nhúng HTML không tin cậy cùng origin. -->
<iframe
  title="Ví dụ cấu hình nguy hiểm"
  sandbox="allow-scripts allow-same-origin"
  srcdoc="&lt;p&gt;Nội dung không tin cậy&lt;/p&gt;">
</iframe>
~~~

Với tài liệu cùng origin, tổ hợp này có thể cho phép script trong iframe truy cập trang nhúng và **vô hiệu hóa hiệu quả sandbox** trong những điều kiện nhất định (ví dụ thay đổi thuộc tính sandbox rồi tải lại). Vì vậy, đây không phải một ranh giới tin cậy thích hợp cho mã của người dùng.

Nếu thật sự cần chạy script do học viên cung cấp, cân nhắc dùng **nguồn gốc cách ly riêng**, sandbox chỉ cấp quyền tối thiểu, chính sách nội dung thích hợp và giao thức trao đổi dữ liệu đã được thiết kế, kiểm thử cẩn thận. Chỉ thêm `allow-scripts` không làm script trở nên đáng tin; script trong origin mờ vẫn có thể tạo request mạng hoặc thực hiện những hành vi khác trong phạm vi trình duyệt cho phép.

### 4.5. Origin của `srcdoc` và `src` khác nhau thế nào?

| Nguồn tài liệu | Origin thường gặp | Điều cần lưu ý |
| --- | --- | --- |
| `iframe srcdoc` không sandbox | Kế thừa origin của trang nhúng | Có thể tạo quyền truy cập cùng nguồn ngoài dự kiến. |
| `iframe srcdoc sandbox=""` | Origin mờ, bị sandbox giới hạn | Tách origin nhưng không tự chặn mọi tài nguyên mạng. |
| `iframe src="https://other.example/..."` | Origin của tài liệu tải từ URL đó | Same-origin policy áp dụng theo origin thực của tài liệu; không phải vì có iframe mà cùng nguồn. |
| `iframe src="..." sandbox=""` | Origin mờ theo cơ chế sandbox | Nguồn URL vẫn có thể tải, nhưng các đặc quyền bị hạn chế. |

Đây là cách diễn giải cho các trường hợp thông dụng. Chính sách bảo mật khác như CSP, quyền nhúng của tài liệu đích, sandbox lồng nhau và quyền của trình duyệt có thể ảnh hưởng thêm đến hành vi thực tế.

## 5. Dữ liệu đầu vào: văn bản, HTML có cấu trúc và mã thực thi

Không phải dữ liệu nào cũng nên được đưa thẳng vào `srcdoc`. Cần phân loại **mục đích** trước khi quyết định cách xử lý.

### 5.1. Trường hợp A: chỉ muốn hiển thị văn bản người dùng nhập

Ví dụ học viên nhập:

~~~text
Tôi muốn xem cú pháp <main> và <nav>.
~~~

Nếu mục tiêu là **hiển thị nguyên văn** chuỗi này, không cần cho nó trở thành các phần tử HTML thật. Có thể đặt nó trong `<pre>` hoặc một phần tử văn bản được xây dựng an toàn.

**Cách nguy hiểm:**

~~~js
// Không dùng khi input chưa được tin cậy hoặc kiểm chứng.
iframe.srcdoc = "<p>" + userInput + "</p>";
~~~

Nếu `userInput` chứa thẻ, thuộc tính sự kiện hoặc mã chủ động, dữ liệu đó có thể được phân tích thành HTML thay vì hiển thị như chữ thuần.

**Cách an toàn hơn khi chỉ cần hiển thị văn bản:** escape nội dung theo đúng ngữ cảnh **text node của HTML** trước khi đặt trong mẫu tĩnh:

~~~html
<label for="ma-nguoi-dung">Đoạn HTML muốn xem nguyên văn</label>
<textarea id="ma-nguoi-dung" rows="5">
<main>
  <h1>Ví dụ</h1>
</main>
</textarea>

<button type="button" id="xem-van-ban">Xem dưới dạng văn bản</button>

<iframe
  id="khung-van-ban"
  title="Bản xem trước văn bản nhập vào"
  sandbox=""
  width="520"
  height="240">
</iframe>

<script>
  const truong = document.getElementById("ma-nguoi-dung");
  const nut = document.getElementById("xem-van-ban");
  const khung = document.getElementById("khung-van-ban");

  function escapeHtmlText(value) {
    return value
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  nut.addEventListener("click", () => {
    const text = escapeHtmlText(truong.value);
    const documentHtml =
      "<!doctype html><html lang='vi'><head>" +
      "<meta charset='utf-8'>" +
      "<meta name='viewport' content='width=device-width, initial-scale=1'>" +
      "</head><body><pre style='white-space:pre-wrap;overflow-wrap:anywhere'>" +
      text +
      "</pre></body></html>";

    khung.srcdoc = documentHtml;
  });
</script>
~~~

Ở đây:

1. Chuỗi người dùng nhập chỉ được đưa vào **vị trí nội dung văn bản** của phần tử `<pre>`.
2. Hàm `escapeHtmlText` biến các ký tự có vai trò cú pháp thành ký tự biểu diễn trong HTML, nên mã như `<main>` được hiển thị như chữ.
3. Iframe có `sandbox=""` để hạn chế đặc quyền ngoài mong muốn.
4. Dùng `white-space: pre-wrap` để giữ xuống dòng, nhưng cho phép nội dung dài xuống hàng.
5. JavaScript chỉ dùng để **tạo bản xem trước khi nhấn nút**; văn bản vẫn có trong textarea nếu script không chạy.

**Giới hạn của hàm escape:** Đây là ví dụ escape cho **nội dung text đặt giữa các thẻ HTML** trong một mẫu tĩnh do ứng dụng kiểm soát. Không dùng cùng hàm rồi mặc định an toàn khi ghép dữ liệu vào URL, thuộc tính động, JavaScript, CSS hoặc những ngữ cảnh khác; mỗi ngữ cảnh có quy tắc xử lý riêng.

Đồng thời, đoạn gán chuỗi vào `srcdoc` trong ví dụ chỉ phù hợp khi chính sách Trusted Types của trang cho phép. Nếu site bật yêu cầu `TrustedHTML`, cần tích hợp với cơ chế tạo `TrustedHTML` có kiểm tra/sanitization thích hợp, không vô hiệu hóa bảo vệ.

### 5.2. Trường hợp B: thật sự cần hiển thị HTML có cấu trúc

Ví dụ một hệ thống soạn nội dung cho phép các thẻ `<p>`, `<strong>`, `<ul>`, `<li>`. Khi đó cần **vệ sinh HTML (sanitization)** bằng một bộ xử lý đáng tin cậy, áp dụng chính sách cho phép những phần tử và thuộc tính thực sự cần.

Các nhóm nội dung thường phải xem xét:

- Thẻ thực thi hoặc điều khiển hành vi, ví dụ `<script>`.
- Thuộc tính xử lý sự kiện, ví dụ `onclick`.
- URL nguy hiểm trong `href`, `src` hoặc các thuộc tính có giá trị URL.
- CSS có khả năng tải tài nguyên ngoài hoặc gây hành vi hiển thị không mong muốn.
- Các phần tử nhúng khác như iframe lồng nhau.
- SVG/MathML và những ngữ cảnh phân tích cú pháp đặc biệt.

**Không dùng biểu thức chính quy đơn giản để tự “xóa mọi thẻ script” rồi tin nội dung đã an toàn.** HTML là ngôn ngữ có nhiều ngữ cảnh, khả năng sửa lỗi cú pháp và các cơ chế có thể thực thi hoặc tải tài nguyên khác nhau. Dùng bộ lọc đã được kiểm thử, cập nhật thường xuyên và thiết kế theo danh sách cho phép.

Ví dụ khái niệm:

~~~text
Dữ liệu HTML từ người dùng
      |
      v
Kiểm tra nguồn + giới hạn kích thước
      |
      v
Sanitize theo danh sách thẻ/thuộc tính/URL cho phép
      |
      v
Áp dụng Trusted Types/CSP theo chính sách ứng dụng
      |
      v
Hiển thị trong môi trường cách ly phù hợp
      |
      v
Kiểm thử DOM, sự kiện, URL tải ngoài và điều hướng
~~~

Sanitization và sandbox **bổ sung cho nhau**, không phải hai cách tương đương. Một nội dung đã sanitize vẫn nên được nhúng theo mức quyền phù hợp. Một iframe đã sandbox vẫn không được mặc định rằng mọi HTML không tin cậy đều vô hại.

### 5.3. Trường hợp C: người dùng được phép chạy JavaScript

Nếu sản phẩm là một **HTML playground** cho phép học viên chạy cả script, rủi ro cao hơn một bản xem trước chỉ đọc. Hãy đưa ra quyết định kỹ thuật riêng:

- Có thực sự cần cho script hoạt động không?
- Script có được truy cập origin/cookie/dữ liệu của website chính không? Câu trả lời thường phải là **không**.
- Có cần cho phép biểu mẫu, popup, tải xuống hoặc điều hướng cửa sổ cha không?
- Script có thể gửi request tới endpoint nào và làm thế nào quản lý dữ liệu?
- Làm sao giới hạn thời gian, tài nguyên và tác động của mã chạy lỗi hoặc vòng lặp vô hạn?
- Nếu cần giao tiếp với trang cha, giao thức nhắn tin có kiểm tra nguồn, cấu trúc và quyền không?

Trong môi trường cần chạy script thực sự, giải pháp thường cần **origin cách ly**, sandbox được đánh giá kỹ, CSP thích hợp và kiến trúc kiểm soát quyền. Chỉ thêm `sandbox="allow-scripts"` không thay thế việc thiết kế hệ thống chạy mã không tin cậy.

## 6. Các lớp phòng vệ: không lớp nào là phép màu

### 6.1. Escape theo ngữ cảnh

Escape giúp văn bản người dùng **không biến thành cú pháp HTML** tại vị trí cần hiển thị chữ. Đây là lựa chọn rất tốt khi mục tiêu chỉ là xem nguyên văn dữ liệu.

Không nhầm:

- **Escape HTML cho text node**: biến `<` thành `&lt;` để nó hiện ra như ký tự chữ.
- **Escape một thuộc tính HTML**: phải bảo vệ dấu phân cách thuộc tính và các ký tự có ý nghĩa riêng.
- **Percent-encoding cho URL**: xử lý ký tự đặc biệt trong cấu trúc URI, không đủ để khẳng định URL an toàn.
- **Sanitization cho HTML có cấu trúc**: phân tích và lọc theo chính sách phần tử/thuộc tính/URL được phép.

Nếu dữ liệu chỉ là chữ, cách đơn giản nhất thường là đặt trực tiếp vào một phần tử bằng `textContent` trong DOM của tài liệu đáng tin, thay vì dựng một chuỗi HTML mới. Chỉ sử dụng `srcdoc` khi có lý do cần một tài liệu nhúng độc lập.

### 6.2. Sandbox giới hạn quyền thực thi và điều hướng

Sandbox giúp đặt ranh giới về origin, script và những khả năng nhạy cảm. Nhưng nó:

- Không sửa nội dung HTML sai cú pháp.
- Không tự loại bỏ đường dẫn hoặc tài nguyên không mong muốn.
- Không phải bộ chống mọi dạng request mạng hay tiết lộ dữ liệu.
- Không thay thế việc kiểm tra những token cấp quyền được bật.

Ưu tiên cấu hình ít quyền, sau đó chỉ mở từng quyền khi cần và đã kiểm thử tác động.

### 6.3. Content Security Policy (CSP)

**CSP** có thể giới hạn nguồn script, ảnh, kết nối và nhiều loại tài nguyên/hành vi khác. Các tài liệu `about:srcdoc` có những quy tắc kế thừa chính sách bảo mật của ngữ cảnh nhúng theo đặc tả trình duyệt; việc áp dụng chính xác phụ thuộc loại chính sách, tài liệu, sandbox và cơ chế triển khai.

Thực hành:

1. Xác định chính sách của trang cha và chính sách áp dụng cho tài liệu con.
2. Đo hoặc thử thực tế xem script, ảnh và request mạng nào bị cho phép/chặn.
3. Đừng dùng CSP như một lời hứa “mọi HTML người dùng đều vô hại”.
4. Tránh tùy tiện mở rộng `script-src` hoặc những chính sách liên quan chỉ để bản xem trước chạy.

CSP là **lớp phòng vệ bổ sung**. Việc một iframe đã sandbox không có nghĩa có thể bỏ qua CSP nếu ứng dụng cần phòng vệ trước nguồn nội dung không tin cậy.

### 6.4. Trusted Types

**Trusted Types** giúp kiểm soát việc đưa chuỗi dữ liệu vào một số điểm nhận HTML/script nguy hiểm trong DOM. `HTMLIFrameElement.srcdoc` thuộc nhóm điểm nhận HTML cần xem xét khi bật chính sách Trusted Types.

Nếu ứng dụng yêu cầu `TrustedHTML`, một phép gán chuỗi thông thường có thể bị chặn. Cần dùng quy trình tạo giá trị tin cậy đã được **xem xét bảo mật và vệ sinh dữ liệu**. Không tạo chính sách “tin mọi chuỗi” chỉ để vượt cảnh báo: điều đó loại bỏ lợi ích của cơ chế.

### 6.5. Đường dẫn và nguồn tài nguyên

Người dùng không tin cậy có thể tìm cách chèn liên kết điều hướng, ảnh từ miền khác hoặc tài nguyên tải dữ liệu. Ngay cả khi không chạy script, **khả năng tải tài nguyên ngoài** cần được đánh giá. Nếu nội dung được nhúng có dữ liệu riêng tư, nên áp dụng chính sách cho phép URL và tài nguyên phù hợp, không đơn thuần trông chờ sandbox.

## 7. Khả năng tiếp cận của `iframe srcdoc`

Iframe tạo ra một vùng nội dung độc lập trong trang, nên người dùng cần biết **khung đó là gì** và tại sao nên đi vào đó.

### 7.1. Luôn cung cấp tên có ý nghĩa bằng `title`

~~~html
<iframe
  title="Bản xem trước trang HTML của bài thực hành"
  sandbox=""
  srcdoc="&lt;h1&gt;Trang thực hành&lt;/h1&gt;&lt;p&gt;Nội dung mẫu.&lt;/p&gt;">
</iframe>
~~~

`title` trên iframe mô tả **mục đích của khung**. Nó không thay thế phần tử `<title>` của tài liệu con; hai nơi có mục tiêu khác nhau. Tên “Bản xem trước trang HTML của bài thực hành” hữu ích hơn “iframe 1” hoặc “Khung”.

Nếu có nhiều iframe, đặt tên khác nhau khi nội dung/mục đích khác nhau để người dùng công nghệ hỗ trợ phân biệt.

### 7.2. Bên trong iframe cũng phải là HTML có ngữ nghĩa

Tài liệu con vẫn cần:

- `lang="vi"` nếu nội dung tiếng Việt.
- Heading `<h1>`, `<h2>` thể hiện thứ bậc.
- Liên kết `<a href>` thật thay vì chỉ dựa vào `onclick`.
- `alt` phù hợp cho hình ảnh truyền tải thông tin.
- Nhãn biểu mẫu nếu có ô nhập, và chỉ cấp `allow-forms` khi thật sự cần.

Đừng hy vọng `title` của iframe tự sửa một tài liệu bên trong không có tiêu đề, nhãn hoặc hành vi bàn phím.

### 7.3. Thứ tự focus và vùng tương tác

Khi iframe có các liên kết hoặc điều khiển, người dùng bàn phím có thể đi vào **ngữ cảnh duyệt lồng**. Trải nghiệm chuyển focus giữa trang cha và iframe có thể khác nhau theo trình duyệt, công nghệ hỗ trợ và mức sandbox.

Kiểm tra bằng:

1. Tab từ nội dung trước iframe đến iframe và những nội dung tiếp theo.
2. Enter trên liên kết trong iframe, nếu tính năng điều hướng được phép.
3. Cách quay lại trang cha mà không bị kẹt bàn phím.
4. Khả năng nhìn thấy dấu focus ở cả trang cha và tài liệu con.
5. Cách trình đọc màn hình công bố tiêu đề của iframe và cấu trúc bên trong.

Không tự động chuyển focus vào iframe ngay khi trang tải, trừ khi luồng tác vụ thực sự cần và được thiết kế phù hợp.

### 7.4. Có đường thay thế khi nội dung nhúng không hiển thị

Nếu nội dung là thiết yếu, không đặt **toàn bộ tài liệu học** chỉ bên trong iframe. Hãy cung cấp ít nhất một mô tả hoặc nội dung quan trọng ở trang cha, và khi phù hợp, một đường mở tài liệu độc lập:

~~~html
<section aria-labelledby="vi-du-heading">
  <h2 id="vi-du-heading">Ví dụ HTML cơ bản</h2>
  <p>
    Ví dụ tạo một tiêu đề và một đoạn văn.
    Mã mẫu có thể được đọc ngay trong phần bài học.
  </p>

  <iframe
    title="Bản xem trước kết quả của ví dụ HTML"
    sandbox=""
    srcdoc="&lt;h1&gt;Xin chào&lt;/h1&gt;&lt;p&gt;Đây là đoạn văn.&lt;/p&gt;"
    width="520"
    height="180">
  </iframe>

  <p>Trong ví dụ, tiêu đề đứng trước đoạn văn.</p>
</section>
~~~

Ở đây, trang cha **vẫn mô tả điều học viên cần nắm** ngay cả nếu iframe không được tải do cấu hình chính sách hoặc môi trường. Nếu bản xem trước lấy từ một URL riêng, có thể thêm liên kết `<a href="...">Mở ví dụ ở trang riêng</a>`, nhưng phải bảo đảm URL đó thật sự tồn tại và phù hợp về bảo mật.

### 7.5. Kích thước và bố cục

~~~css
.khung-xem-truoc {
  display: block;
  width: 100%;
  max-width: 42rem;
  min-height: 16rem;
  border: 1px solid #777;
}
~~~

~~~html
<iframe
  class="khung-xem-truoc"
  title="Bản xem trước nội dung HTML"
  sandbox=""
  srcdoc="&lt;p&gt;Nội dung ngắn.&lt;/p&gt;">
</iframe>
~~~

CSS cho iframe chiều rộng thích ứng, nhưng **không tự động làm chiều cao iframe khớp nội dung**. Nội dung dài có thể cuộn bên trong khung; cần chọn chiều cao hợp lý, tránh tạo một vùng cuộn nhỏ gây khó dùng. Khi không có CSS, các thuộc tính `width`/`height` (nếu dùng) hoặc kích thước mặc định vẫn có tác dụng ở mức trình bày.

## 8. Tải tài nguyên chậm và những giới hạn của “dự phòng”

Một iframe dùng `srcdoc` có thể được tạo mà không cần tải **tài liệu HTML con từ một URL**, nhưng điều đó không đồng nghĩa mọi thành phần bên trong đã sẵn sàng.

| Trường hợp | Điều thường còn hoạt động | Rủi ro cần kiểm tra |
| --- | --- | --- |
| CSS của trang cha tải lỗi | HTML iframe và tài liệu con có thể vẫn được phân tích | Kích thước, vị trí iframe và nội dung chung trở nên khó dùng. |
| JavaScript của trang cha tải lỗi | `srcdoc` viết sẵn trong HTML vẫn có thể hiện | Nội dung chỉ được tạo bằng JS động sẽ không có. |
| Script bên trong iframe bị sandbox chặn | HTML tĩnh có thể vẫn hiện | Tính năng yêu cầu script bên trong không hoạt động. |
| Ảnh/CSS trong `srcdoc` tải lỗi | Văn bản HTML của tài liệu con còn có thể đọc | Hình thông tin thiếu `alt`, tài nguyên quan trọng không xuất hiện. |
| Chính sách bảo mật chặn frame | Trang cha vẫn có HTML riêng | Iframe có thể trống hoặc hiển thị thông báo lỗi khác nhau theo trình duyệt. |
| `srcdoc` không được hỗ trợ | Một `src` dự phòng có thể được sử dụng | Chỉ hữu ích nếu URL dự phòng tồn tại và được phép tải. |
| Mạng chậm | HTML tĩnh trang cha có thể đọc sớm | Tài nguyên ngoài của tài liệu con hoặc script trang cha có thể chưa sẵn sàng. |

**Không coi việc gắn `onload` cho iframe là bằng chứng tất cả ảnh/script trong nội dung đã tải đúng hoặc mọi quyền đã hoạt động như mong muốn.** Cần kiểm tra nguồn, Network, lỗi Console và hành vi thực tế.

### 8.1. Đặt dữ liệu quan trọng ở HTML trang cha

Ví dụ phần hướng dẫn học viên là:

> Tạo một tài liệu có phần tử `<main>` và một tiêu đề `<h1>`.

Hãy đặt câu hướng dẫn đó bằng `<p>` hoặc danh sách trực tiếp trong trang cha. Iframe nên là **bản xem trước kết quả**, không phải nơi duy nhất chứa yêu cầu bài tập. Khi iframe bị chặn hoặc script trong iframe không chạy, học viên vẫn hiểu mình phải làm gì.

### 8.2. Cân nhắc thời điểm tải iframe

`loading="lazy"` có thể được dùng cho iframe nằm xa dưới màn hình đầu nếu trình duyệt hỗ trợ:

~~~html
<iframe
  loading="lazy"
  title="Bản xem trước nội dung ở cuối bài"
  sandbox=""
  srcdoc="&lt;p&gt;Ví dụ ở cuối bài.&lt;/p&gt;">
</iframe>
~~~

Đây là **gợi ý trì hoãn** phù hợp trong một số tình huống, không phải giải pháp bảo mật. Với bản xem trước người dùng cần nhìn ngay ở phần đầu, cần kiểm tra độ trễ hiển thị trước khi quyết định tải lười.

## 9. Ví dụ hoàn chỉnh: bản xem trước HTML tĩnh, ít quyền

Ví dụ này nhằm dạy **cấu trúc HTML** bằng một bản xem trước nhỏ, không thực thi script bên trong và không yêu cầu tài nguyên ngoài. Mọi phần hướng dẫn chính được viết trực tiếp trong trang cha.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học HTML với bản xem trước srcdoc</title>
    <style>
      body {
        max-width: 48rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }

      iframe {
        display: block;
        width: 100%;
        max-width: 40rem;
        height: 16rem;
        border: 1px solid #777;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Bản xem trước HTML</h1>
      <p>
        Trong ví dụ, phần tử h1 đặt tên trang;
        phần tử p tạo một đoạn văn.
      </p>

      <section aria-labelledby="ma-vi-du">
        <h2 id="ma-vi-du">Mã HTML và kết quả</h2>

        <pre><code>&lt;h1&gt;Xin chào HTML&lt;/h1&gt;
&lt;p&gt;Đây là đoạn văn đầu tiên.&lt;/p&gt;</code></pre>

        <iframe
          title="Bản xem trước kết quả HTML của ví dụ"
          sandbox=""
          width="640"
          height="256"
          srcdoc="&lt;!doctype html&gt;&lt;html lang='vi'&gt;&lt;head&gt;&lt;meta charset='utf-8'&gt;&lt;meta name='viewport' content='width=device-width, initial-scale=1'&gt;&lt;/head&gt;&lt;body&gt;&lt;h1&gt;Xin chào HTML&lt;/h1&gt;&lt;p&gt;Đây là đoạn văn đầu tiên.&lt;/p&gt;&lt;/body&gt;&lt;/html&gt;">
        </iframe>

        <p>
          Nếu bản xem trước không hiển thị, bạn vẫn có thể
          đọc mã ví dụ và yêu cầu thực hành phía trên.
        </p>
      </section>
    </main>
  </body>
</html>
~~~

**Phân tích lựa chọn:**

1. Trang cha có `<main>`, tiêu đề và mã ví dụ bằng các phần tử HTML có ngữ nghĩa.
2. Iframe có `title` riêng, cho biết mục đích của vùng nhúng.
3. `srcdoc` chứa tài liệu ngắn, hoàn toàn tĩnh, không có script hoặc request ra miền bên ngoài.
4. `sandbox=""` giữ các hạn chế chặt chẽ; không cấp `allow-scripts` hay `allow-same-origin` chỉ để hiển thị văn bản.
5. Đoạn mã được trình bày bằng `<pre><code>` ở trang cha, giúp học viên vẫn đọc được ví dụ khi iframe lỗi.
6. CSS chỉ cải thiện độ rộng, chiều cao và đường viền; khi CSS không tải, nội dung giải thích vẫn nằm trong HTML.

**Giới hạn:** Ví dụ này chỉ cho xem một đoạn HTML đã được ứng dụng kiểm soát. Nó **không** cho phép chạy HTML/JavaScript bất kỳ từ người dùng mà không qua bước xem xét bảo mật.

## 10. Những lỗi thường gặp và cách sửa

### Lỗi A — Dùng `srcdoc` như bộ cách ly mặc định

~~~html
<!-- Không an toàn khi srcdoc sẽ chứa HTML không tin cậy. -->
<iframe title="Nội dung người dùng" srcdoc="..."></iframe>
~~~

Sửa tư duy: phân loại nội dung, sanitize/escape theo yêu cầu, thêm `sandbox` với quyền tối thiểu, xem xét CSP và kiến trúc origin cách ly nếu cần script.

### Lỗi B — Cấp mọi quyền chỉ để bản xem trước hoạt động

~~~html
<!-- Tránh tổ hợp này với srcdoc không tin cậy. -->
<iframe
  sandbox="allow-scripts allow-same-origin allow-forms allow-popups"
  title="Khung thử nghiệm"
  srcdoc="...">
</iframe>
~~~

Sửa: Bản xem trước HTML tĩnh thường chỉ cần `sandbox=""`. Nếu cần chức năng bổ sung, đánh giá từng token theo nhu cầu. Đừng dùng cấu hình nhiều quyền cho mọi iframe theo một mẫu sao chép.

### Lỗi C — Ghép chuỗi người dùng trực tiếp vào nguồn HTML

~~~js
// Sai khi input chưa được xử lý.
iframe.srcdoc = "<div>" + userHtml + "</div>";
~~~

Sửa: nếu cần hiển thị nguyên văn thì **escape theo ngữ cảnh văn bản** hoặc dùng `textContent` trong tài liệu được kiểm soát. Nếu cần cho phép HTML có cấu trúc, dùng sanitizer được kiểm thử và duy trì sandbox. Không dùng regular expression đơn giản làm bộ lọc an toàn.

### Lỗi D — Nhầm URL tương đối lấy từ `about:srcdoc`

~~~html
<!-- Đường dẫn này phụ thuộc base URL của tài liệu nhúng. -->
<img src="images/huong-dan.png" alt="Hướng dẫn">
~~~

Sửa: xác định và kiểm tra URL cơ sở thực tế; khi cần nguồn ổn định, dùng URL tuyệt đối đáng tin cậy hoặc `<base>` được quản lý có chủ đích.

### Lỗi E — Chỉ đặt thông tin quan trọng trong iframe

~~~html
<iframe
  title="Hướng dẫn làm bài"
  sandbox=""
  srcdoc="&lt;p&gt;Đọc bài và thực hiện sáu bước.&lt;/p&gt;">
</iframe>
~~~

Nếu iframe không hiển thị, người dùng không đọc được yêu cầu. Sửa bằng cách đưa **yêu cầu chính** vào trang cha dưới dạng đoạn văn/danh sách; để iframe làm phần bổ trợ hoặc xem trước.

### Lỗi F — Không có `title`, không kiểm tra bàn phím

~~~html
<!-- Người dùng công nghệ hỗ trợ khó xác định khung này dùng để làm gì. -->
<iframe sandbox="" srcdoc="&lt;h1&gt;Ví dụ&lt;/h1&gt;"></iframe>
~~~

Sửa:

~~~html
<iframe
  title="Bản xem trước tiêu đề h1"
  sandbox=""
  srcdoc="&lt;h1&gt;Ví dụ&lt;/h1&gt;">
</iframe>
~~~

Sau đó kiểm tra hành vi Tab, focus và tên truy cập của iframe trên trình duyệt mục tiêu.

### Lỗi G — Mong `src` tự cứu khi tài nguyên trong `srcdoc` tải lỗi

~~~html
<iframe
  title="Bản xem trước có ảnh"
  src="/vi-du/du-phong.html"
  srcdoc="&lt;img src='khong-ton-tai.png' alt='Ảnh minh họa'&gt;">
</iframe>
~~~

Trong trình duyệt hỗ trợ `srcdoc`, việc ảnh bên trong không tải **không tự chuyển iframe sang tài liệu `src`**. Sửa bằng cách cung cấp tài nguyên đúng, `alt` thích hợp, và hướng dẫn/đường mở ngoài iframe khi cần.

## 11. Quy trình kiểm thử giới hạn tin cậy và khả năng sử dụng

Khi kiểm thử nội dung nhúng, đừng chỉ xem “iframe có hiện chữ không”. Cần kiểm tra cả nguồn dữ liệu, quyền thực thi, hành vi liên kết và trường hợp tài nguyên lỗi.

### 11.1. Ma trận kiểm thử đề xuất

| Mã | Tình huống | Tiêu chí quan sát |
| --- | --- | --- |
| EMB-01 | HTML tĩnh từ `srcdoc` | Nội dung con được phân tích thành tài liệu riêng; tên iframe rõ. |
| EMB-02 | Có đồng thời `src` và `srcdoc` | Khi hỗ trợ, nội dung `srcdoc` được chọn thay vì nguồn `src`. |
| EMB-03 | `sandbox=""` và tài liệu chứa script thử nghiệm vô hại | Script không chạy theo thiết kế sandbox. |
| EMB-04 | `sandbox=""` và iframe thử truy cập DOM trang cha | Truy cập bị hạn chế bởi origin/sandbox. |
| EMB-05 | Dữ liệu chứa chuỗi `<script>` nhưng chỉ cần hiển thị chữ | Chuỗi hiển thị nguyên văn; không trở thành script. |
| EMB-06 | Ảnh hoặc CSS bên trong tải lỗi | Văn bản và hướng dẫn trong trang cha vẫn đọc được. |
| EMB-07 | CSS trang cha bị chặn | Người dùng vẫn nhận ra vùng nhúng và nội dung bài học. |
| EMB-08 | JavaScript trang cha không chạy | `srcdoc` tĩnh vẫn hiện; nội dung cốt lõi không phụ thuộc script. |
| EMB-09 | Link tương đối trong `srcdoc` | URL được phân giải theo cơ sở dự kiến, không vô tình trỏ sai. |
| EMB-10 | Bàn phím và trình đọc màn hình | Iframe có `title` rõ, thứ tự focus dùng được, không mắc kẹt. |
| EMB-11 | Có yêu cầu tải tài nguyên ngoài | Network/CSP và chính sách riêng tư được kiểm tra; không suy diễn sandbox chặn hết mạng. |
| EMB-12 | Một iframe cần thực thi script | Chỉ cấp quyền đã được duyệt; không vô tình giữ same-origin và các quyền thừa. |

Các thử nghiệm về quyền nên thực hiện trong **môi trường phát triển** với dữ liệu vô hại, không cố gắng đánh cắp dữ liệu hoặc dùng script ngoài nguồn không tin cậy. Không triển khai mẫu cố tình nguy hiểm lên trang có dữ liệu người dùng thật.

### 11.2. Kiểm tra bằng DevTools

Trong trình duyệt:

1. Mở **Elements** để xác định iframe, giá trị `srcdoc` và những token `sandbox`.
2. Xem tài liệu con trong danh sách frame/browsing context nếu DevTools hỗ trợ.
3. Kiểm tra DOM bên trong iframe: có heading, paragraph và tài nguyên đã phân tích đúng không?
4. Xem **Network**: iframe có tải hình ảnh, CSS hoặc request ra ngoài dự kiến không?
5. Xem **Console**: có cảnh báo vi phạm sandbox, CSP hoặc lỗi gán Trusted Types không?
6. Thử tắt CSS, vô hiệu hóa JavaScript của trang cha rồi tải lại từ đầu.
7. Dùng Tab, Enter và công nghệ hỗ trợ để kiểm tra focus cũng như tên của vùng nhúng.

**Không dựa chỉ vào screenshot.** Một iframe có thể trông đúng nhưng đang dùng nguồn gốc không mong muốn hoặc cấp quyền không cần thiết. Ngược lại, sandbox có thể hoạt động đúng dù một tính năng script trong bản xem trước bị chặn.

### 11.3. Kiểm tra cấu hình qua JavaScript phát triển

Khi JavaScript của trang cha có thể chạy trong môi trường thử:

~~~js
const frame = document.querySelector("iframe");

if (frame) {
  console.log("Có srcdoc?", frame.hasAttribute("srcdoc"));
  console.log("Có sandbox?", frame.hasAttribute("sandbox"));
  console.log("Các token sandbox:", [...frame.sandbox]);
  console.log("URL src:", frame.getAttribute("src"));
  console.log("Độ dài srcdoc:", frame.srcdoc.length);
}
~~~

Kết quả giúp kiểm tra **cấu hình phần tử**, không chứng minh nội dung đã an toàn. Đặc biệt, `frame.sandbox` phản ánh token được khai báo; việc bảo vệ thực tế còn phụ thuộc nội dung, origin và các chính sách khác.

Đừng cố đọc `frame.contentDocument` rồi suy ra khi nào cũng truy cập được. Với iframe sandbox có origin mờ, trang cha bình thường không có quyền truy cập DOM của tài liệu con theo chính sách cùng nguồn. Đây thường là **kết quả mong đợi của cách ly**, không phải lỗi cần “sửa” bằng `allow-same-origin`.

## 12. Bài tập thực hành

### Bài A — Chọn nguồn nhúng

Với mỗi tình huống, chọn giữa **HTML trực tiếp trong trang**, `iframe src="..."` và `iframe srcdoc="..."`; giải thích vì sao:

1. Trang hướng dẫn có ba đoạn văn quan trọng học viên phải đọc, không cần tài liệu độc lập.
2. Một bản xem trước HTML ngắn, cố định, hoàn toàn do đội biên tập kiểm soát.
3. Một trang minh họa được lưu tại URL riêng và có thể mở độc lập.
4. Một đoạn HTML do học viên gửi chưa được kiểm tra, có thể chứa mã thực thi.
5. Một iframe có ảnh cần tải từ máy chủ ngoài, trong khi đường mạng chậm.

Ở tình huống 4, hãy nêu rõ ranh giới tin cậy và giải pháp an toàn hơn; không được chỉ viết `srcdoc=userInput`.

### Bài B — Phân tích quyền

Cho ba iframe:

~~~html
<iframe title="Khung A"
        srcdoc="&lt;p&gt;Ví dụ A&lt;/p&gt;"></iframe>

<iframe title="Khung B" sandbox=""
        srcdoc="&lt;p&gt;Ví dụ B&lt;/p&gt;"></iframe>

<iframe title="Khung C"
        sandbox="allow-scripts allow-same-origin"
        srcdoc="&lt;p&gt;Ví dụ C&lt;/p&gt;"></iframe>
~~~

Hãy giải thích:

1. Khung nào đang dùng `srcdoc` nhưng **không có sandbox**?
2. Khung nào bị ép về origin mờ và không được chạy script theo cơ chế sandbox?
3. Vì sao khung C không phải cấu hình phù hợp để chạy HTML không tin cậy?
4. Có thể coi chỉ riêng `sandbox=""` là đã chặn mọi request tải tài nguyên không?

### Bài C — Escape văn bản nhập

Người dùng nhập vào một textarea:

~~~text
Tôi đang học <main> và <script>alert("hi")</script>.
~~~

Bạn chỉ cần **hiển thị nguyên văn** nội dung này trong iframe, không cần chạy bất kỳ HTML nào của người dùng.

Hãy mô tả:

1. Vì sao không nên nối chuỗi đầu vào trực tiếp vào `srcdoc`?
2. Cách chuyển các ký tự có vai trò cú pháp thành dữ liệu văn bản.
3. Vì sao cần `sandbox=""` dù đã escape.
4. Những giới hạn của cách escape theo text node nếu sau này đưa dữ liệu vào thuộc tính hoặc URL.

### Bài D — Nguồn tài nguyên tương đối

Trang cha ở:

~~~text
https://learn.example.org/vi/html/bai-1
~~~

Trong `srcdoc` có:

~~~html
<img src="images/demo.png" alt="Ảnh demo">
<a href="tai-lieu.html">Tài liệu</a>
~~~

Giả sử trang không dùng `<base>` riêng. Hãy viết URL tuyệt đối mà hai đường dẫn trên thường được phân giải tới. Giải thích điều gì có thể thay đổi nếu trang cha dùng `<base href="...">`.

### Bài E — Thiết kế bản xem trước bền vững

Bạn xây dựng một trang học HTML có yêu cầu:

- Nội dung bài tập phải đọc được khi iframe hoặc JavaScript không hoạt động.
- Bản xem trước chỉ hiển thị HTML tĩnh đáng tin cậy.
- Trang có heading và mã ví dụ.
- Iframe có tên truy cập rõ ràng.
- Không cấp script, form hoặc quyền điều hướng không cần thiết.

Hãy viết cấu trúc `<main>`, `<section>`, `<pre><code>` và `<iframe srcdoc sandbox>` đáp ứng yêu cầu. Có thể tham khảo ví dụ ở mục 9 nhưng hãy thử viết lại bằng nội dung của chính bạn.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự làm</summary>

**Bài A:** (1) Đưa trực tiếp vào trang để giữ khả năng đọc. (2) `srcdoc` tĩnh, có sandbox. (3) `src` trỏ tới URL đã triển khai, cân nhắc sandbox theo mức tin cậy. (4) Không đưa thẳng HTML không tin cậy vào `srcdoc`; nếu cần văn bản thì escape hoặc dùng `textContent`, nếu cần HTML có cấu trúc thì sanitize và cách ly, nếu cần chạy script thì yêu cầu kiến trúc bảo mật riêng. (5) `srcdoc` không tự bảo đảm ảnh tải được; cần kiểm tra ảnh, URL, nội dung thay thế và Network.

**Bài B:** A không có `sandbox`, mặc định có thể kế thừa origin của trang nhúng. B có sandbox chặt, origin mờ và script bị hạn chế. C cấp cả script và same-origin, dễ vô hiệu hóa ý nghĩa của sandbox đối với HTML không tin cậy cùng origin. Sandbox không phải công tắc chặn mọi request mạng.

**Bài C:** Không thể tin chuỗi người dùng là HTML an toàn. Đối với text node, biến `&` → `&amp;`, `<` → `&lt;`, `>` → `&gt;` (và xử lý dấu nháy để tiện tái sử dụng trong mẫu). Dữ liệu khi đó hiện như chữ. Sandbox tiếp tục giảm quyền của tài liệu con; cách escape cho text không giải quyết URL, script hay thuộc tính HTML động.

**Bài D:** Khi URL cơ sở là địa chỉ trang cha đã cho, kết quả thường là `https://learn.example.org/vi/html/images/demo.png` và `https://learn.example.org/vi/html/tai-lieu.html`. Phần tử `<base>` của trang cha có thể thay đổi URL cơ sở được tài liệu con dùng theo mặc định; vì vậy cần kiểm tra cấu hình thực.

**Bài E — Một đáp án tối giản:**

~~~html
<main>
  <h1>Thực hành tiêu đề HTML</h1>
  <section aria-labelledby="de-bai">
    <h2 id="de-bai">Yêu cầu</h2>
    <p>Tạo một h1 và một đoạn văn p.</p>

    <pre><code>&lt;h1&gt;Bài tập HTML&lt;/h1&gt;
&lt;p&gt;Xin chào học viên.&lt;/p&gt;</code></pre>

    <iframe
      title="Bản xem trước tiêu đề và đoạn văn"
      sandbox=""
      width="480"
      height="180"
      srcdoc="&lt;h1&gt;Bài tập HTML&lt;/h1&gt;&lt;p&gt;Xin chào học viên.&lt;/p&gt;">
    </iframe>
  </section>
</main>
~~~

Với bản xem trước tĩnh này, phần nội dung chính nằm ở trang cha, iframe chỉ là minh họa, không có script bên trong và không cấp quyền dư thừa.

</details>

## 13. Câu hỏi tự kiểm tra

1. `src` và `srcdoc` khác nhau thế nào khi chỉ định tài liệu của iframe?
2. Khi cả hai cùng có mặt, nguồn nào được ưu tiên ở trình duyệt hỗ trợ `srcdoc`?
3. Vì sao `about:srcdoc` không có nghĩa URL tương đối bên trong iframe sẽ được phân giải từ chuỗi `about:srcdoc`?
4. “DOM riêng” và “origin riêng” có phải cùng một khái niệm không?
5. Iframe `srcdoc` không sandbox thường có nguồn gốc bảo mật như thế nào?
6. `sandbox=""` làm thay đổi những nhóm quyền nào của nội dung nhúng?
7. Vì sao cần đặc biệt tránh `allow-scripts allow-same-origin` với HTML không tin cậy?
8. Tại sao sandbox không đủ để kết luận nội dung không thể tải tài nguyên ngoài?
9. Escape văn bản khác với vệ sinh HTML có cấu trúc như thế nào?
10. Vì sao không nên dùng một regex đơn giản để xóa tất cả script khỏi HTML người dùng?
11. `title` của iframe khác gì `<title>` trong tài liệu nhúng?
12. Tài liệu học cần làm gì để người dùng vẫn hiểu bài nếu iframe trống hoặc bị chặn?
13. Khi ứng dụng bật Trusted Types, điều gì có thể xảy ra nếu script gán thẳng chuỗi cho `iframe.srcdoc`?
14. Khi CSS hoặc JavaScript trang cha tải chậm, phần nào của bản xem trước có thể vẫn hoạt động và phần nào cần dự phòng?

## 14. Ghi nhớ và checklist

**`srcdoc` cung cấp nguồn HTML cho một tài liệu bên trong iframe; nó không phải tấm chắn bảo mật.** Tài liệu nhúng có DOM riêng, nhưng mặc định có thể kế thừa origin của trang cha nếu không dùng sandbox thích hợp. `sandbox=""` giúp giảm quyền, song không tự lọc HTML độc hại hay chặn mọi tài nguyên mạng.

Trước khi triển khai bản xem trước `srcdoc`, hãy tự hỏi:

- Nội dung là HTML tĩnh đáng tin, văn bản người dùng hay HTML không tin cậy?
- Nếu chỉ cần hiển thị nguyên văn, đã chọn cách xử lý như `textContent` hoặc escape cho text node chưa?
- Nếu cần HTML có cấu trúc, đã có sanitizer phù hợp và chính sách URL an toàn chưa?
- `sandbox` có hiện diện không, và có token nào không cần thiết?
- Có vô tình cấp `allow-scripts` cùng `allow-same-origin` cho nội dung không tin cậy không?
- Nguồn ảnh, CSS, liên kết tương đối đã được kiểm tra theo URL cơ sở thật chưa?
- CSP, Trusted Types và yêu cầu bảo mật của sản phẩm có được tính đến không?
- Iframe có `title` rõ, kích thước đủ dùng và điều hướng bàn phím hợp lý không?
- Bài học có thể hiểu từ nội dung HTML của trang cha khi iframe không hiển thị không?
- Đã kiểm thử với script bị chặn, tài nguyên lỗi, CSS không tải và các cấu hình sandbox cần thiết chưa?

Nắm đúng nguồn dữ liệu, nguồn gốc bảo mật và giới hạn quyền giúp bạn dùng `srcdoc` hiệu quả cho tài liệu HTML, trong khi vẫn giữ trang dễ tiếp cận và có khả năng phục hồi khi tải chậm hoặc lỗi tài nguyên.

### Tài liệu tham khảo

- [HTML Living Standard — The iframe element](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element)
- [MDN — The iframe element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)
- [MDN — HTMLIFrameElement.srcdoc](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/srcdoc)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API)
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
