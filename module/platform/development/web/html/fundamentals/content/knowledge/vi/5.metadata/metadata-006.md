# Metadata phục vụ chia sẻ liên kết và bản xem trước

Khi một người dán địa chỉ bài viết vào ứng dụng nhắn tin, mạng xã hội hoặc công cụ cộng tác, dịch vụ nhận liên kết có thể hiển thị **bản xem trước** (*link preview*): tiêu đề, mô tả ngắn, hình ảnh đại diện và tên miền. Những thông tin đó thường được lấy từ **metadata** nằm trong phần `<head>` của tài liệu HTML.

Ví dụ, với một trang hướng dẫn HTML, bản xem trước có thể trình bày:

> **HTML cơ bản: tạo trang đúng ngữ nghĩa**  
> Tìm hiểu cấu trúc tài liệu, tiêu đề, liên kết và cách trang vẫn sử dụng được khi tài nguyên tải lỗi.  
> [Ảnh minh họa bài viết] · example.com

Phần văn bản và hình đại diện trên chỉ mô tả một **kết quả có thể xuất hiện**. Mỗi nền tảng có bộ thu thập dữ liệu, quy tắc chọn metadata, cách cắt chữ, kích thước ảnh và bộ nhớ đệm riêng. Tác giả cung cấp dữ liệu có cấu trúc để nền tảng hiểu trang tốt hơn, **không thể bắt mọi dịch vụ hiển thị chính xác một mẫu cố định**.

Bài học thuộc chương **Metadata** của module **WEB_HTML**. Bên cạnh việc viết HTML đúng ngữ nghĩa và dễ tiếp cận, bạn sẽ hiểu trình duyệt và bộ thu thập liên kết đọc tài liệu như thế nào, từ đó thiết kế trang mà nội dung cơ bản và thông tin chia sẻ vẫn hiện diện khi JavaScript hoặc tài nguyên khác tải chậm hay thất bại.

Sau bài này, bạn có thể:

- Phân biệt tiêu đề tài liệu `<title>`, mô tả `meta name="description"`, metadata Open Graph và metadata dành cho thẻ chia sẻ của X/Twitter.
- Tạo một bộ metadata chia sẻ nhất quán cho trang bài viết hoặc trang sản phẩm.
- Dùng URL tuyệt đối, ảnh đại diện công khai và thông tin mô tả đúng nội dung.
- Giải thích vai trò khác nhau của `rel="canonical"` và `og:url`.
- Kiểm tra HTML trả về từ máy chủ, đường dẫn ảnh, chuyển hướng và các nguyên nhân khiến bản xem trước không cập nhật.
- Nhận biết giới hạn về khả năng tiếp cận, quyền riêng tư và việc phụ thuộc vào JavaScript.

## 1. Metadata của trang nằm ở đâu?

Trong tài liệu HTML, `<head>` chứa thông tin **về tài liệu** thay vì nội dung chính xuất hiện trong `<body>`. Ví dụ:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>HTML cơ bản: tạo trang đúng ngữ nghĩa</title>
    <meta name="description"
          content="Tìm hiểu cách xây dựng trang HTML rõ cấu trúc và dễ tiếp cận.">
  </head>
  <body>
    <main>
      <article>
        <h1>HTML cơ bản: tạo trang đúng ngữ nghĩa</h1>
        <p>Hãy bắt đầu từ cấu trúc tài liệu HTML.</p>
      </article>
    </main>
  </body>
</html>
~~~

Trong ví dụ này:

| Thành phần | Chức năng chính | Có phải dữ liệu bản xem trước chuyên biệt? |
| --- | --- | --- |
| `<title>` | Tên tài liệu ở tab trình duyệt, dấu trang và nhiều ngữ cảnh khác. | Không chuyên biệt; một số dịch vụ dùng làm phương án dự phòng. |
| `<meta name="description">` | Mô tả ngắn nội dung trang; công cụ tìm kiếm có thể tham khảo khi tạo đoạn trích. | Không chuyên biệt; có thể được dùng khi thiếu metadata khác, tùy dịch vụ. |
| `<h1>` trong `<body>` | Tiêu đề chính có ngữ nghĩa để người đọc và công nghệ hỗ trợ định hướng. | Không phải thẻ metadata; một số bộ thu thập có thể tham khảo nội dung trang. |
| `<meta charset="utf-8">` | Khai báo cách giải mã ký tự, quan trọng với tiếng Việt. | Không quyết định tiêu đề/ảnh, nhưng giúp metadata được đọc chính xác. |
| `<meta name="viewport">` | Cung cấp gợi ý bố cục vùng nhìn cho thiết bị, nhất là di động. | Không phải thuộc tính chia sẻ. |

Không nên gộp các vai trò này làm một. `<title>` giúp đặt tên tài liệu; `<h1>` là tiêu đề nội dung mà người dùng đọc; `description` tóm tắt trang. Một bộ metadata chia sẻ tốt thường **nhất quán về chủ đề** với ba nguồn đó, dù cách diễn đạt có thể khác để phù hợp độ dài của một thẻ xem trước.

### Mã nguồn HTML và DOM

Trình duyệt phân tích luồng HTML và tạo DOM. Những thẻ `meta` thông thường là **phần tử rỗng** (*void elements*), vì vậy không có thẻ đóng `</meta>`. Trình duyệt có thể cho phép JavaScript thay đổi nội dung `<head>` sau khi trang tải, nhưng các trình thu thập liên kết **không nhất thiết chạy JavaScript giống trình duyệt của người dùng**.

Vì thế, metadata cần chia sẻ nên hiện diện ngay trong **HTML ban đầu do máy chủ trả về** hoặc được sinh sẵn trong tài liệu tĩnh; đừng chỉ dựa vào việc script chạy sau mới thêm thẻ `meta`.

## 2. Open Graph: bộ metadata mô tả nội dung được chia sẻ

**Open Graph Protocol (OGP)** là quy ước phổ biến dùng các thẻ `meta` để mô tả một địa chỉ web dưới dạng đối tượng có tiêu đề, loại nội dung, ảnh đại diện và URL chuẩn của đối tượng. Nhiều dịch vụ sử dụng toàn bộ hoặc một phần quy ước này để tạo bản xem trước.

Ví dụ cơ bản cho một bài viết:

~~~html
<meta property="og:title"
      content="HTML cơ bản: tạo trang đúng ngữ nghĩa">
<meta property="og:type" content="article">
<meta property="og:url"
      content="https://example.com/bai-viet/html-co-ban">
<meta property="og:image"
      content="https://example.com/images/html-co-ban.jpg">
<meta property="og:description"
      content="Hướng dẫn HTML đúng cấu trúc, dễ tiếp cận và hoạt động bền vững.">
~~~

Các tên bắt đầu bằng `og:` nằm ở thuộc tính **`property`** của phần tử `meta`. Dấu hai chấm `:` là một phần của **giá trị tên thuộc tính metadata**, không có nghĩa chúng là phần tử HTML mới.

### Các trường quan trọng

| Metadata | Ý nghĩa | Ví dụ | Ghi chú |
| --- | --- | --- | --- |
| `og:title` | Tiêu đề mong muốn cho bản chia sẻ. | `HTML cơ bản: tạo trang đúng ngữ nghĩa` | Nên rõ ràng, sát nội dung. |
| `og:type` | Loại đối tượng được mô tả. | `article` hoặc `website` | Chọn theo bản chất trang. |
| `og:url` | URL xác định đối tượng Open Graph. | `https://example.com/bai-viet/html-co-ban` | Thường dùng URL chính thức, ổn định, đầy đủ giao thức và tên miền. |
| `og:image` | Địa chỉ ảnh đại diện. | `https://example.com/images/html-co-ban.jpg` | Crawler phải truy cập được ảnh. |
| `og:description` | Mô tả bản chia sẻ. | `Hướng dẫn HTML cho người mới học.` | Không nên chỉ sao chép từ khóa; viết câu có ý nghĩa. |
| `og:site_name` | Tên website hoặc nguồn phát hành. | `Học Web` | Tùy chọn, hữu ích cho nhận diện nguồn. |
| `og:locale` | Ngôn ngữ/vùng miền của đối tượng theo quy ước OG. | `vi_VN` | Khác cú pháp của `lang="vi"` trong HTML. |

Theo bộ thuộc tính nền tảng của Open Graph, bốn thuộc tính chính là `og:title`, `og:type`, `og:image` và `og:url`. Trên thực tế, bạn nên bổ sung `og:description` vì nó giúp người nhận hiểu nội dung trước khi mở liên kết. Một số dịch vụ hỗ trợ trường bổ sung hoặc dùng phương án dự phòng khi trường vắng mặt; không nên giả định mọi nền tảng sẽ xử lý hoàn toàn giống nhau.

### Các trường mở rộng cho ảnh

~~~html
<meta property="og:image"
      content="https://example.com/images/html-co-ban.jpg">
<meta property="og:image:secure_url"
      content="https://example.com/images/html-co-ban.jpg">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt"
      content="Minh họa cấu trúc một tài liệu HTML với head và body">
~~~

`og:image:width` và `og:image:height` mô tả **kích thước thực của ảnh bằng pixel**, không phải cách ép crawler phóng ảnh. `og:image:type` gợi ý kiểu MIME của ảnh; nên khớp với tệp thực tế và phản hồi HTTP. `og:image:alt` cung cấp mô tả văn bản cho ảnh chia sẻ theo Open Graph. Mức hỗ trợ các trường mở rộng khác nhau giữa dịch vụ.

Ảnh tỷ lệ ngang khoảng **1,91:1** (ví dụ 1200 × 630 pixel) là lựa chọn phổ biến cho nhiều kiểu thẻ chia sẻ lớn; **không phải quy định áp dụng cho mọi nền tảng**. Có dịch vụ cắt ảnh thành hình vuông, thu nhỏ hoặc bỏ ảnh tùy cách hiển thị, khả năng truy cập tệp và quy tắc hiện hành. Đặt chủ thể chính đủ rõ trong vùng trung tâm và thử nghiệm trên kênh thực tế.

### Loại nội dung và metadata mở rộng

Với trang bài viết, có thể dùng:

~~~html
<meta property="og:type" content="article">
<meta property="article:published_time"
      content="2026-09-15T08:30:00+07:00">
<meta property="article:modified_time"
      content="2026-10-01T14:00:00+07:00">
~~~

Hai thời điểm trên chỉ là **dữ liệu minh họa**; khi triển khai phải thay bằng ngày giờ thật của nội dung. Metadata thời gian không thay thế việc hiển thị ngày xuất bản/cập nhật phù hợp ngay trong bài viết nếu người đọc cần thông tin đó. Với một trang giới thiệu dịch vụ hoặc trang chủ, `og:type="website"` thường phù hợp hơn `article`.

Không cần điền mọi thuộc tính mở rộng cho mọi trang. Hãy bắt đầu từ những trường giải thích đúng đối tượng, rồi thêm trường mà kênh chia sẻ mục tiêu thực sự sử dụng.

## 3. Metadata cho thẻ xem trước trên X/Twitter

Bên cạnh Open Graph, định dạng **Twitter Cards** thường được nhận diện thông qua các thẻ `meta` có thuộc tính `name="twitter:..."`. Dù tên nền tảng đã thay đổi theo thời gian, các tên trường `twitter:*` vẫn được dùng trong metadata và nhiều tài liệu kỹ thuật.

Ví dụ:

~~~html
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title"
      content="HTML cơ bản: tạo trang đúng ngữ nghĩa">
<meta name="twitter:description"
      content="Cấu trúc HTML, khả năng tiếp cận và cách trang tải tài nguyên.">
<meta name="twitter:image"
      content="https://example.com/images/html-co-ban.jpg">
<meta name="twitter:image:alt"
      content="Minh họa cấu trúc tài liệu HTML với head và body">
~~~

| Trường | Vai trò |
| --- | --- |
| `twitter:card` | Gợi ý dạng thẻ; `summary` thường hướng đến bản tóm tắt nhỏ, `summary_large_image` hướng đến thẻ có ảnh lớn. |
| `twitter:title` | Tiêu đề cho thẻ của nền tảng hỗ trợ. |
| `twitter:description` | Mô tả dành cho thẻ. |
| `twitter:image` | Ảnh đại diện của thẻ. |
| `twitter:image:alt` | Mô tả thay thế của ảnh trong những ngữ cảnh có hỗ trợ. |

Một số bộ thu thập có thể dùng thuộc tính Open Graph làm giá trị dự phòng khi thiếu trường Twitter tương ứng, nhưng **quy tắc ưu tiên phụ thuộc nền tảng và có thể thay đổi**. Nếu cần chủ động quản lý bản xem trước trên X, nên khai báo các trường quan trọng và kiểm tra kết quả thực tế.

Đừng viết lẫn `name` và `property` một cách tùy tiện:

~~~html
<!-- Open Graph: dùng property -->
<meta property="og:title" content="Học HTML">

<!-- Twitter Card: dùng name -->
<meta name="twitter:title" content="Học HTML">
~~~

Trong hệ thống có một nguồn dữ liệu nội dung, nên sinh cả hai nhóm metadata từ cùng tiêu đề, tóm tắt và ảnh đại diện để tránh mâu thuẫn.

## 4. Một trang HTML hoàn chỉnh có metadata chia sẻ

Ví dụ sau mô tả một bài học công khai. Tên miền `example.com` và đường dẫn ảnh là **địa chỉ minh họa**, cần thay bằng URL thật trước khi triển khai.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">

    <title>HTML cơ bản: tạo trang đúng ngữ nghĩa | Học Web</title>
    <meta name="description"
          content="Học cấu trúc HTML, tiêu đề, liên kết và khả năng tiếp cận qua ví dụ thực tế.">

    <link rel="canonical"
          href="https://example.com/bai-viet/html-co-ban">

    <meta property="og:type" content="article">
    <meta property="og:locale" content="vi_VN">
    <meta property="og:site_name" content="Học Web">
    <meta property="og:title"
          content="HTML cơ bản: tạo trang đúng ngữ nghĩa">
    <meta property="og:description"
          content="Học cấu trúc HTML, tiêu đề, liên kết và khả năng tiếp cận qua ví dụ thực tế.">
    <meta property="og:url"
          content="https://example.com/bai-viet/html-co-ban">
    <meta property="og:image"
          content="https://example.com/images/html-co-ban.jpg">
    <meta property="og:image:type" content="image/jpeg">
    <meta property="og:image:width" content="1200">
    <meta property="og:image:height" content="630">
    <meta property="og:image:alt"
          content="Minh họa một trang HTML gồm head và body">

    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title"
          content="HTML cơ bản: tạo trang đúng ngữ nghĩa">
    <meta name="twitter:description"
          content="Học cấu trúc HTML, tiêu đề, liên kết và khả năng tiếp cận qua ví dụ thực tế.">
    <meta name="twitter:image"
          content="https://example.com/images/html-co-ban.jpg">
    <meta name="twitter:image:alt"
          content="Minh họa một trang HTML gồm head và body">
  </head>
  <body>
    <main>
      <article>
        <h1>HTML cơ bản: tạo trang đúng ngữ nghĩa</h1>
        <p>HTML mô tả cấu trúc và ý nghĩa của nội dung trang.</p>
        <figure>
          <img
            src="/images/html-co-ban.jpg"
            width="1200"
            height="630"
            alt="Minh họa một trang HTML gồm head và body">
          <figcaption>Cấu trúc cơ bản của tài liệu HTML.</figcaption>
        </figure>
        <p><a href="/tai-lieu">Đọc thêm tài liệu HTML</a>.</p>
      </article>
    </main>
  </body>
</html>
~~~

Trong mã:

1. `title` và `description` cho biết nội dung của tài liệu trong nhiều ngữ cảnh chung.
2. Các trường `og:*` mô tả đối tượng chia sẻ và ảnh đại diện.
3. Các trường `twitter:*` đặt gợi ý cho dạng thẻ tương ứng.
4. `rel="canonical"` và `og:url` cùng chỉ về trang được chọn làm địa chỉ chính thức.
5. Nội dung thật vẫn nằm trong `article`, có tiêu đề `h1`, văn bản, ảnh với `alt` và liên kết HTML.

Nếu CSS không tải, các nội dung và liên kết đó vẫn có thể đọc và sử dụng theo cách hiển thị mặc định. Nếu JavaScript không chạy, người dùng vẫn truy cập được bài học vì trang không dựa vào script để dựng tiêu đề, đoạn văn hay liên kết. Bộ thu thập chia sẻ cũng có thể đọc các thẻ metadata trực tiếp từ phản hồi HTML ban đầu.

**Lưu ý về mô tả ảnh:** `og:image:alt` và `twitter:image:alt` là mô tả cho hình đại diện trong ngữ cảnh chia sẻ; `alt` trên `<img>` là mô tả cho hình trong **nội dung trang**. Chúng có thể cùng câu chữ nếu cùng hình và cùng ý nghĩa, nhưng không tự thay thế nhau.

## 5. Phân biệt `og:url` với `rel="canonical"`

Hai cơ chế thường được đặt gần nhau trong `head`, và đều liên quan đến việc định danh trang. Tuy nhiên, phạm vi sử dụng khác nhau:

| Cơ chế | Cú pháp | Mục đích chính |
| --- | --- | --- |
| Open Graph URL | `<meta property="og:url" content="https://example.com/bai-viet/html">` | Định danh đối tượng được chia sẻ trong hệ thống sử dụng Open Graph. |
| Canonical URL | `<link rel="canonical" href="https://example.com/bai-viet/html">` | Gợi ý cho hệ thống tìm kiếm về URL ưu tiên khi có những trang giống hoặc tương đương về nội dung. |
| URL trình duyệt đang mở | Ví dụ `https://example.com/bai-viet/html?utm_source=chat` | Là địa chỉ truy cập thực tế, có thể chứa tham số theo dõi hoặc điều hướng. |

Giả sử cả hai URL sau hiển thị cùng một bài viết:

~~~text
https://example.com/bai-viet/html-co-ban
https://example.com/bai-viet/html-co-ban?utm_source=message
~~~

Bạn có thể chọn URL không có tham số theo dõi làm **địa chỉ chính thức**:

~~~html
<link rel="canonical"
      href="https://example.com/bai-viet/html-co-ban">
<meta property="og:url"
      content="https://example.com/bai-viet/html-co-ban">
~~~

Đây là cách thiết lập thông thường và nhất quán. Tuy nhiên, `rel="canonical"` là **gợi ý**, không phải lệnh bắt buộc mọi công cụ tìm kiếm phải tuân theo. `og:url` cũng không tự chuyển hướng người dùng và không bảo đảm một nền tảng chia sẻ sẽ gom mọi biến thể URL theo cách bạn mong muốn.

Nếu hai URL thực sự hiển thị **nội dung khác nhau** (ví dụ hai ngôn ngữ hoặc hai sản phẩm độc lập), đừng tự động canonical tất cả về cùng một URL. Hãy xác định mỗi trang có phải một đối tượng riêng hay không và khai báo metadata nhất quán với nội dung thật.

## 6. Chọn ảnh, đường dẫn và văn bản cho bản xem trước

### 6.1. URL ảnh nên là URL tuyệt đối có thể truy cập công khai

Nên viết:

~~~html
<meta property="og:image"
      content="https://example.com/images/share-html.jpg">
~~~

Tránh dựa vào đường dẫn tương đối:

~~~html
<!-- Có thể được một số công cụ xử lý, nhưng không nên phụ thuộc -->
<meta property="og:image" content="/images/share-html.jpg">
~~~

Đường dẫn tuyệt đối bao gồm **giao thức, tên miền và đường dẫn tài nguyên**, giúp bộ thu thập biết rõ nơi cần tải ảnh. Ưu tiên HTTPS, URL ổn định, phản hồi HTTP thành công và kiểu tệp ảnh được nền tảng mục tiêu hỗ trợ. Không đặt ảnh phía sau màn hình đăng nhập, yêu cầu cookie phiên, hay hạn chế truy cập khiến crawler không lấy được ảnh.

Đối với ảnh đại diện, kiểm tra:

- Ảnh có liên quan đến trang và vẫn có ý nghĩa khi bị cắt hoặc thu nhỏ.
- Kích thước ảnh thực khớp với metadata `og:image:width`/`height` nếu khai báo.
- Tệp ảnh được phục vụ đúng kiểu MIME; dung lượng vừa phải để giảm lỗi tải.
- Không dùng văn bản quá nhỏ hoặc đặt thông tin trọng yếu chỉ ở góc ảnh.
- Có mô tả `og:image:alt`, và `twitter:image:alt` nếu khai báo nhóm metadata tương ứng.

Không có một kích thước hay định dạng bảo đảm hoạt động tốt trên tất cả dịch vụ. Các nền tảng có giới hạn kích thước, dung lượng, kiểu tệp và tỷ lệ ảnh riêng, nên cần kiểm tra theo kênh thực tế.

### 6.2. Tiêu đề và mô tả phải chính xác

Tiêu đề tốt nên gọi tên chủ đề trực tiếp, không cố nhồi từ khóa:

~~~html
<!-- Mơ hồ -->
<meta property="og:title" content="Bài viết mới nhất của chúng tôi">

<!-- Rõ chủ đề -->
<meta property="og:title"
      content="Hướng dẫn tạo biểu mẫu HTML dễ tiếp cận">
~~~

Mô tả nên cung cấp lợi ích hoặc phạm vi nội dung thực tế, chẳng hạn:

~~~html
<meta property="og:description"
      content="Thực hành label, input, thông báo lỗi và kiểm tra biểu mẫu.">
~~~

Không thể bảo đảm mô tả sẽ xuất hiện nguyên vẹn: dịch vụ có thể cắt bớt, bỏ qua hoặc thay bằng văn bản khác. Nên đặt phần quan trọng ở đầu, tránh mô tả sai nội dung hoặc dùng cùng một câu chung chung cho mọi URL.

### 6.3. Escape ký tự khi sinh HTML

Văn bản metadata vẫn nằm trong **giá trị thuộc tính HTML**, vì vậy phải xử lý những ký tự như dấu nháy, `&` và `<`. Ví dụ:

~~~html
<meta property="og:title"
      content="HTML &amp; CSS: học &quot;đúng&quot; từ đầu">
~~~

Giá trị thuộc tính được trình duyệt phân tích thành `HTML & CSS: học "đúng" từ đầu`. Khi tạo trang bằng máy chủ hoặc hệ thống mẫu, hãy dùng cơ chế **escape theo ngữ cảnh thuộc tính HTML** của công cụ dựng trang. Không nối trực tiếp chuỗi nhập từ người dùng vào thẻ `meta`, vì điều đó có thể làm sai cú pháp hoặc tạo lỗ hổng chèn HTML.

### 6.4. Không xuất bản dữ liệu riêng tư qua metadata

Metadata trong HTML công khai có thể bị bất kỳ bộ thu thập hoặc người xem nguồn trang nào đọc được. Bản xem trước còn có thể được lưu vào bộ nhớ đệm của nền tảng. Vì vậy, không nhúng token, mã phiên, dữ liệu cá nhân không cần thiết, thông tin chưa được phép công bố hoặc đường dẫn ảnh chỉ dành cho người có quyền truy cập.

Nếu trang là tài liệu nội bộ sau đăng nhập, đừng kỳ vọng dịch vụ chia sẻ bên ngoài sẽ lấy được đúng ảnh, tiêu đề và nội dung; nhiều crawler không có phiên đăng nhập của người dùng. Cũng không nên làm lộ dữ liệu nội bộ chỉ để tạo bản xem trước.

## 7. Bộ thu thập đọc metadata như thế nào?

Một quy trình thường gặp khi người dùng chia sẻ URL:

~~~mermaid
flowchart TD
    A[Người dùng dán URL] --> B[Dịch vụ kiểm tra bộ nhớ đệm]
    B --> C{Có bản xem trước còn dùng được?}
    C -- Có --> D[Hiển thị dữ liệu đã lưu]
    C -- Không --> E[Gửi yêu cầu đến URL]
    E --> F{Đọc được HTML công khai?}
    F -- Không --> G[Chỉ hiện liên kết hoặc bản xem trước hạn chế]
    F -- Có --> H[Phân tích title và metadata trong head]
    H --> I{Ảnh có thể tải?}
    I -- Có --> J[Chọn ảnh và văn bản theo quy tắc nền tảng]
    I -- Không --> K[Thẻ không có ảnh hoặc ảnh dự phòng]
    J --> L[Lưu bộ nhớ đệm và hiển thị]
    K --> L
    D --> M[Người nhận thấy bản xem trước]
    G --> M
    L --> M
~~~

Sơ đồ là mô hình khái quát, không phải đặc tả bắt buộc của một dịch vụ cụ thể. Từng nền tảng có thể kiểm tra URL, theo dõi chuyển hướng, tải ảnh, lấy thẻ từ cache và quyết định cách hiển thị theo những bước khác nhau.

Một số nguyên nhân thường gặp khiến metadata không được dùng:

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không có ảnh đại diện. | URL ảnh sai, trả lỗi, cần đăng nhập, định dạng/dung lượng không được hỗ trợ. | Mở URL ảnh trực tiếp; kiểm tra HTTP status, Content-Type, khả năng truy cập công khai. |
| Thẻ hiển thị tiêu đề cũ. | Dịch vụ đang dùng bản xem trước lưu trong cache. | Xem HTML nguồn hiện tại; dùng công cụ kiểm tra/làm mới của nền tảng nếu có. |
| Bản xem trước chỉ có tên miền. | Không lấy được HTML, không nhận ra metadata, hoặc nền tảng chọn hiển thị tối giản. | Kiểm tra URL, chuyển hướng, HTML ban đầu và quyền truy cập. |
| Meta đúng trong DevTools nhưng chia sẻ không đúng. | JavaScript mới tạo hoặc thay đổi thẻ sau khi tải; crawler không chạy script tương tự. | Xem HTML đáp ứng từ máy chủ thay vì chỉ xem DOM sau khi render. |
| Link bị coi là một trang khác. | URL thực tế, `og:url`, `canonical` và chuyển hướng mâu thuẫn. | So sánh mọi URL và lựa chọn URL chính thức cho đúng nội dung. |
| Metadata tiếng Việt bị lỗi dấu. | Mã hóa phản hồi hoặc `charset` không chính xác. | Kiểm tra UTF-8 và header Content-Type của máy chủ. |
| Chỉ một nền tảng hiển thị khác. | Quy tắc fallback, tỷ lệ ảnh, cache hoặc chính sách thu thập riêng. | Kiểm tra tài liệu và công cụ chẩn đoán của nền tảng đó. |

Một số trang khai báo `robots` hoặc đặt quy tắc trong `robots.txt`; một số dịch vụ thu thập nội dung tuân thủ các giới hạn truy cập khác nhau. `noindex` liên quan chủ yếu đến lập chỉ mục tìm kiếm, **không phải công tắc chung** bảo đảm cấm mọi bản xem trước liên kết. Với nội dung cần bảo mật, kiểm soát truy cập thật ở máy chủ.

## 8. Vì sao metadata nên có trong HTML trả về ban đầu?

Với ứng dụng web sử dụng JavaScript để dựng trang, người dùng trong trình duyệt có thể thấy nội dung đầy đủ sau khi mã chạy. Tuy nhiên, bộ thu thập xem trước liên kết có thể chỉ tải HTML ban đầu, không chạy script hoặc chạy theo cách hạn chế.

Xét một trang chỉ có:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ứng dụng</title>
    <script src="/app.js" defer></script>
  </head>
  <body>
    <div id="app"></div>
  </body>
</html>
~~~

Nếu `app.js` mới đặt tiêu đề, dựng nội dung và thêm `og:*` sau khi tải, một số bộ thu thập sẽ chỉ thấy tiêu đề “Ứng dụng” cùng một vùng nội dung rỗng. Vấn đề nằm ở **thời điểm và nơi sinh HTML**, không nằm ở tên thuộc tính Open Graph.

Cách tiếp cận ổn định:

1. **Trang tĩnh:** ghi metadata và nội dung cốt lõi trong tệp HTML đã xuất bản.
2. **Trang dựng phía máy chủ (SSR):** máy chủ tạo đúng `title`, `description`, `og:*` và `twitter:*` theo URL ngay trong phản hồi HTML.
3. **Trang tạo sẵn (pre-render/static generation):** mỗi URL có HTML đã dựng trước, crawler không cần chạy ứng dụng để đọc metadata.
4. **Đường dẫn động:** máy chủ ánh xạ URL đến dữ liệu trang tương ứng và trả đúng metadata; không dùng cùng một bộ metadata chung cho mọi bài.

Mục tiêu rộng hơn của HTML đúng ngữ nghĩa là **progressive enhancement**: khi trình duyệt tải chậm hoặc JavaScript gặp lỗi, người dùng vẫn có văn bản, hình có mô tả thay thế, liên kết và biểu mẫu cơ bản có thể sử dụng khi được thiết kế phù hợp. Metadata được cung cấp sớm cũng giảm phụ thuộc vào lớp script đối với công cụ chia sẻ.

## 9. Kiểm tra bản xem trước có hệ thống

Không chỉ dựa vào việc nhìn thấy thẻ `meta` trong DOM của trình duyệt đang chạy. Hãy kiểm tra cả **nguồn phản hồi**, tài nguyên ảnh và kết quả mà dịch vụ chia sẻ thực tế tạo ra.

### Bước 1: Xác minh HTML gốc

Mở “View Page Source” hoặc xem nội dung HTTP trả về của URL công khai. Xác định có những thành phần sau trong `head`:

- `<title>` và `<meta name="description">` có nội dung của đúng trang.
- `og:title`, `og:type`, `og:url` và `og:image`, cùng `og:description` khi cần.
- Metadata `twitter:card`/`twitter:*` nếu hướng đến thẻ chia sẻ tương ứng.
- `rel="canonical"` hợp lý nếu trang có URL ưu tiên.
- `<meta charset="utf-8">` và ngôn ngữ `lang="vi"` nếu nội dung chủ yếu bằng tiếng Việt.

Với trang có JavaScript, “Elements” trong Developer Tools thường cho thấy DOM **sau khi script đã chạy**, vì vậy chưa chứng minh crawler nhìn thấy cùng metadata. Cần so sánh với HTML ban đầu.

### Bước 2: Kiểm tra URL và phản hồi

Ví dụ với công cụ dòng lệnh, thay URL minh họa bằng URL thật:

~~~bash
curl -L -i https://example.com/bai-viet/html-co-ban
curl -L -I https://example.com/images/html-co-ban.jpg
~~~

Lệnh đầu theo chuyển hướng và hiển thị header cùng nội dung phản hồi, giúp nhìn thấy HTML mà máy chủ cung cấp. Lệnh thứ hai chỉ xem header của ảnh để kiểm tra nhanh status, Content-Type hoặc chuyển hướng. **Không coi phản hồi HEAD là kiểm chứng duy nhất**: có máy chủ xử lý HEAD khác GET, và crawler thực tế thường tải nội dung. Khi nghi ngờ, tải ảnh bằng GET và kiểm tra tệp thật.

Nếu trang trả `301`/`302`/`307`/`308`, hãy theo dõi URL cuối cùng; kiểm tra rằng `og:url` và `canonical` vẫn phản ánh đối tượng đúng. Crawler có thể không đi qua mọi chuỗi chuyển hướng vô hạn hoặc xử lý tất cả tình huống giống nhau.

### Bước 3: Kiểm tra bằng công cụ của nền tảng

Nhiều nền tảng có trình gỡ lỗi/chẩn đoán chia sẻ, công cụ kiểm tra thẻ hoặc cách làm mới cache. Khi có quyền dùng công cụ phù hợp, hãy nhập **URL công khai cuối cùng** và quan sát:

1. Nền tảng tải được trang không?
2. Tiêu đề, mô tả và ảnh được chọn là gì?
3. Có cảnh báo kích thước, loại tệp, đường dẫn hoặc truy cập không?
4. Có bản xem trước cũ trong bộ nhớ đệm không?

Nên kiểm tra trên những nền tảng thật mà người dùng của sản phẩm thường chia sẻ. Không có một công cụ kiểm tra duy nhất bảo đảm kết quả giống nhau trên mọi nơi.

### Bước 4: Kiểm tra sửa đổi

Khi thay tiêu đề hoặc ảnh, hãy:

- Xem phản hồi HTML mới trên URL thật.
- Kiểm tra URL ảnh mới và quyền truy cập.
- Kiểm tra các trường Open Graph/Twitter có nhất quán không.
- Thử chức năng kiểm tra hoặc làm mới cache mà nền tảng hỗ trợ.

Bản xem trước có thể tiếp tục hiển thị dữ liệu cũ vì bộ nhớ đệm dù HTML trên máy chủ đã sửa đúng. Không cần đổi địa chỉ bài viết hoặc thêm tham số ngẫu nhiên ngay lập tức; thay đổi URL có thể làm phân tán liên kết hoặc định danh đối tượng chia sẻ.

### Bảng kiểm nhanh trước khi xuất bản

| Kiểm tra | Đạt khi |
| --- | --- |
| Tiêu đề và mô tả | Có nghĩa, đúng chủ đề, khác nhau hợp lý giữa các trang. |
| Bộ Open Graph cơ bản | Có `og:title`, `og:type`, `og:url`, `og:image` hợp lệ. |
| Định dạng chia sẻ bổ sung | Có các trường `twitter:*` nếu cần kiểm soát thẻ X/Twitter. |
| Ảnh đại diện | URL HTTPS tuyệt đối, ảnh truy cập công khai, kích thước/kiểu tệp phù hợp. |
| Ngôn ngữ | `lang="vi"` và các giá trị locale nếu dùng đều đúng quy ước. |
| URL | Không mâu thuẫn giữa địa chỉ trang, chuyển hướng, `canonical` và `og:url`. |
| HTML ban đầu | Metadata đã xuất hiện trước khi chạy JavaScript. |
| Nội dung trang | `h1`, văn bản, liên kết và `alt` đáp ứng nhu cầu người dùng thật. |
| Bảo mật | Không có bí mật hoặc thông tin riêng tư không cần thiết trong metadata. |
| Chia sẻ thực tế | Đã quan sát kết quả ở các nền tảng mục tiêu, lưu ý cache và cách cắt ảnh/chữ. |

## 10. Thực hành

### Bài 1 — Nhận diện vai trò metadata

Cho phần `head`:

~~~html
<title>Biểu mẫu HTML | Học Web</title>
<meta name="description"
      content="Học label, input và cách tạo biểu mẫu dễ tiếp cận.">
<meta property="og:title"
      content="Biểu mẫu HTML cho người mới học">
<meta property="og:type" content="article">
<meta property="og:url"
      content="https://example.com/bai-viet/bieu-mau">
<meta property="og:image"
      content="https://example.com/images/bieu-mau.jpg">
~~~

Hãy xác định: trường nào đặt tên tab trình duyệt; trường nào cung cấp mô tả chung; bốn trường Open Graph cơ bản là gì; thông tin nào cần bổ sung nếu muốn kiểm soát dạng thẻ ảnh lớn trên X/Twitter.

### Bài 2 — Sửa metadata có vấn đề

Một bài viết công khai ở `https://example.com/bai-viet/lien-ket` có metadata:

~~~html
<meta property="og:title" content="Trang chủ">
<meta property="og:type" content="article">
<meta property="og:url"
      content="https://example.com/">
<meta property="og:image"
      content="/images/lien-ket.jpg">
<meta property="og:description"
      content="Chào mừng đến website.">
~~~

Trang thực tế có tiêu đề “Liên kết HTML: từ cơ bản đến dễ tiếp cận”, mô tả “Cách dùng thẻ a, href và văn bản liên kết có ý nghĩa”, và ảnh công khai ở `https://example.com/images/lien-ket.jpg`. Hãy sửa các giá trị không phù hợp và thêm `og:image:alt` mô tả “Minh họa các liên kết trong tài liệu HTML”.

### Bài 3 — Phân tích lỗi xem trước

Một ứng dụng chỉ trả HTML:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ứng dụng học Web</title>
  </head>
  <body>
    <div id="app"></div>
    <script src="/assets/app.js"></script>
  </body>
</html>
~~~

Sau khi script chạy, trang và `og:title` mới được tạo. Trình duyệt của bạn hiển thị đúng bài viết, nhưng ứng dụng nhắn tin chỉ hiện “Ứng dụng học Web”. Hãy giải thích nguyên nhân có thể, đề xuất cách sửa và nêu cách kiểm chứng đúng bản HTML mà crawler nhận được.

### Bài 4 — Thiết kế bộ metadata cho trang cụ thể

Bạn có trang hướng dẫn với dữ kiện:

| Trường | Giá trị |
| --- | --- |
| URL chính thức | `https://example.com/huong-dan/html-tables` |
| Tiêu đề | `Bảng HTML: trình bày dữ liệu đúng ngữ nghĩa` |
| Mô tả | `Thực hành table, caption, th và scope để bảng dễ đọc và dễ tiếp cận.` |
| Hình đại diện | `https://example.com/images/html-tables.jpg` |
| Mô tả ảnh | `Minh họa bảng dữ liệu với hàng tiêu đề và các ô nội dung` |
| Loại nội dung | Bài viết |
| Ngôn ngữ/vùng miền | Tiếng Việt, Việt Nam |

Viết phần `head` tối thiểu có `charset`, `title`, `description`, `canonical`, bốn trường Open Graph chính, `og:description`, `og:locale`, `og:image:alt` và `twitter:card` dạng ảnh lớn cùng các trường tiêu đề/mô tả/ảnh tương ứng. Địa chỉ trên dùng để học, không cần tồn tại ngoài thực tế.

### Đáp án tự đối chiếu

**Bài 1:** `title` đặt tên tài liệu; `meta name="description"` cung cấp mô tả chung. Bốn trường Open Graph cơ bản là `og:title`, `og:type`, `og:url` và `og:image`. Nếu cần định dạng thẻ ảnh lớn trên X/Twitter, có thể bổ sung `twitter:card="summary_large_image"` theo cú pháp `<meta name="twitter:card" content="summary_large_image">`, cùng `twitter:title`, `twitter:description`, `twitter:image` và mô tả ảnh khi phù hợp.

**Bài 2:**

~~~html
<meta property="og:title"
      content="Liên kết HTML: từ cơ bản đến dễ tiếp cận">
<meta property="og:type" content="article">
<meta property="og:url"
      content="https://example.com/bai-viet/lien-ket">
<meta property="og:image"
      content="https://example.com/images/lien-ket.jpg">
<meta property="og:description"
      content="Cách dùng thẻ a, href và văn bản liên kết có ý nghĩa">
<meta property="og:image:alt"
      content="Minh họa các liên kết trong tài liệu HTML">
~~~

Giá trị `og:url` cần trỏ đến **đúng bài viết** thay vì trang chủ, và URL ảnh nên là địa chỉ tuyệt đối có thể truy cập công khai.

**Bài 3:** JavaScript tạo metadata sau khi tải, trong khi crawler có thể chỉ đọc phản hồi HTML đầu tiên. Cách sửa là dựng phần `head` và nội dung thiết yếu theo URL ngay ở máy chủ, dùng HTML tĩnh hoặc pre-render tùy kiến trúc. Kiểm tra bằng **View Source**, phản hồi HTTP thực tế và công cụ chẩn đoán của nền tảng; DOM trong bảng Elements sau khi chạy script chưa đủ để kết luận.

**Bài 4:** Một lời giải:

~~~html
<head>
  <meta charset="utf-8">
  <title>Bảng HTML: trình bày dữ liệu đúng ngữ nghĩa</title>
  <meta name="description"
        content="Thực hành table, caption, th và scope để bảng dễ đọc và dễ tiếp cận.">
  <link rel="canonical"
        href="https://example.com/huong-dan/html-tables">

  <meta property="og:type" content="article">
  <meta property="og:locale" content="vi_VN">
  <meta property="og:title"
        content="Bảng HTML: trình bày dữ liệu đúng ngữ nghĩa">
  <meta property="og:description"
        content="Thực hành table, caption, th và scope để bảng dễ đọc và dễ tiếp cận.">
  <meta property="og:url"
        content="https://example.com/huong-dan/html-tables">
  <meta property="og:image"
        content="https://example.com/images/html-tables.jpg">
  <meta property="og:image:alt"
        content="Minh họa bảng dữ liệu với hàng tiêu đề và các ô nội dung">

  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title"
        content="Bảng HTML: trình bày dữ liệu đúng ngữ nghĩa">
  <meta name="twitter:description"
        content="Thực hành table, caption, th và scope để bảng dễ đọc và dễ tiếp cận.">
  <meta name="twitter:image"
        content="https://example.com/images/html-tables.jpg">
  <meta name="twitter:image:alt"
        content="Minh họa bảng dữ liệu với hàng tiêu đề và các ô nội dung">
</head>
~~~

Phần `head` này cần nằm trong tài liệu HTML hoàn chỉnh với `<!doctype html>`, `<html lang="vi">` và `<body>` chứa bài viết thật. Metadata chỉ tóm tắt và định danh tài liệu; nó không thay thế nội dung mà người dùng cần đọc.

## Ghi nhớ

- Bản xem trước liên kết được dịch vụ chia sẻ **tự chọn và dựng** từ nội dung/metadata, nên không có bảo đảm tuyệt đối về tiêu đề, mô tả, ảnh hoặc bố cục.
- `title` và `meta name="description"` mô tả tài liệu ở mức chung; **Open Graph** dùng `meta property="og:..."`, còn **Twitter Cards** dùng `meta name="twitter:..."`.
- Với Open Graph, hãy khai báo đúng ít nhất `og:title`, `og:type`, `og:image` và `og:url`; nên thêm `og:description`, ảnh đủ rõ và mô tả `og:image:alt` khi phù hợp.
- `og:url` xác định đối tượng Open Graph; `rel="canonical"` là gợi ý URL ưu tiên cho hệ thống tìm kiếm. Giữ cả hai nhất quán với nội dung và chuyển hướng thực tế.
- Metadata quan trọng nên có trong **HTML ban đầu**; crawler không nhất thiết chạy JavaScript. URL ảnh phải truy cập được, và bản xem trước có thể vẫn cũ vì bộ nhớ đệm.
- Không đặt bí mật trong metadata. Giữ phần `body` đúng ngữ nghĩa, có tiêu đề, văn bản, liên kết và `alt` để trang vẫn hữu ích khi CSS, JavaScript hoặc ảnh tải chậm hay gặp lỗi.
