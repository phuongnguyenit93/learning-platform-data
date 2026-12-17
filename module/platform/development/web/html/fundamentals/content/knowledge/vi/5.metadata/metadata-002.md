# Tiêu đề, mô tả và cách tránh trùng thông tin giữa các trang

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích vai trò của `<title>` và `<meta name="description">` trong tài liệu HTML.
2. Viết tiêu đề và mô tả ngắn, đúng mục đích cho từng trang của một website.
3. Phân biệt **thông tin bị lặp trong metadata** với **nội dung trùng lặp giữa các URL** và chọn hướng xử lý phù hợp.
4. Xây dựng quy tắc tạo metadata cho nhiều trang từ dữ liệu, có kiểm tra dữ liệu thiếu và ký tự đặc biệt.
5. Dùng mã nguồn HTML, DevTools và một bảng rà soát URL để phát hiện tiêu đề/mô tả rỗng, trùng hoặc không khớp nội dung.

Đây là bài trong chương **Metadata** của module **WEB_HTML**. Việc viết tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận không chỉ nằm ở phần `<body>`: phần `<head>` còn giúp trình duyệt đặt tên tab, giúp người dùng nhận biết trang trong lịch sử và dấu trang, đồng thời cung cấp ngữ cảnh cho những hệ thống đọc tài liệu. Trong một website có nhiều URL, metadata cần phản ánh **nội dung thật của từng trang**, kể cả khi các trang dùng chung một mẫu giao diện.

## 1. Phần `<head>` chứa thông tin gì?

Một tài liệu HTML cơ bản:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trang chủ | Thư viện học Web</title>
  <meta
    name="description"
    content="Khám phá các bài học HTML, CSS và JavaScript theo lộ trình tại Thư viện học Web.">
</head>
<body>
  <header>
    <h1>Thư viện học Web</h1>
  </header>
  <main>
    <p>Chọn lộ trình học phù hợp với bạn.</p>
  </main>
</body>
</html>
~~~

Các thành phần liên quan:

| Thành phần | Chức năng chính | Điều cần nhớ |
| --- | --- | --- |
| `<title>…</title>` | Đặt tiêu đề tài liệu, thường xuất hiện trên tab, dấu trang và các giao diện tham chiếu đến trang. | Mỗi tài liệu nên có một `<title>` mô tả đúng nội dung. |
| `<meta name="description" content="…">` | Cung cấp bản mô tả ngắn của trang cho hệ thống có sử dụng metadata này. | Nội dung mô tả là giá trị thuộc tính `content`, không phải văn bản trực tiếp trong `<body>`. |
| `<meta charset="utf-8">` | Khai báo bảng mã để trình duyệt giải mã văn bản. | Đặt gần đầu `<head>` và thực sự lưu tệp dưới UTF-8. |
| `<meta name="viewport" …>` | Hỗ trợ kích thước vùng nhìn phù hợp trên thiết bị di động. | Không thay thế thiết kế giao diện đáp ứng. |
| `<html lang="vi">` | Khai báo ngôn ngữ chính của tài liệu. | Giúp công nghệ hỗ trợ và các công cụ xử lý văn bản nhận biết ngôn ngữ. |

**Điểm phân biệt quan trọng:** `<title>` là tên của **tài liệu**, còn `<h1>` là tiêu đề chính của **nội dung hiển thị**. Hai phần tử nên nhất quán về chủ đề nhưng không buộc trùng từng chữ. Thông tin trong `<meta name="description">` cũng không tự xuất hiện thành đoạn văn trên trang.

## 2. Viết `<title>`: cụ thể, dễ phân biệt và đúng nội dung

Một tiêu đề hữu ích trả lời nhanh: **Trang này nói về điều gì?** và, nếu cần, **trang thuộc website nào?**

Ví dụ cho trang bài học:

~~~html
<title>Cấu trúc tài liệu HTML | Thư viện học Web</title>
~~~

Thường có thể xây tiêu đề bằng cách đặt tên nội dung chính trước, tên thương hiệu sau:

~~~text
[Chủ đề hoặc tên trang] | [Tên website]
~~~

Đây là **quy ước biên tập**, không phải cú pháp bắt buộc. Với trang chủ, đặt tên website hoặc lời giới thiệu ngắn ở đầu đôi khi hợp lý hơn.

So sánh:

| Tiêu đề | Đánh giá |
| --- | --- |
| `Trang chủ` | Quá chung; khó nhận biết khi nhiều tab đều có tên tương tự. |
| `Bài học` | Không cho biết người đọc sẽ học gì. |
| `HTML HTML học HTML miễn phí HTML tốt nhất` | Nhồi lặp từ khóa, khó đọc, không tăng giá trị thông tin. |
| `Cấu trúc tài liệu HTML | Thư viện học Web` | Nêu chủ đề rõ và gắn với website. |
| `Bảng HTML: hàng, cột và tiêu đề | Thư viện học Web` | Phân biệt với bài khác trong cùng chuyên mục. |

**Nguyên tắc khi viết:**

1. Diễn đạt **đúng chủ đề chính của URL**, tránh lời hứa không có trong nội dung.
2. Đưa thông tin phân biệt lên trước khi nhiều trang có cấu trúc tên giống nhau.
3. Viết tự nhiên cho người đọc, tránh lặp từ khóa, chuỗi ký tự trang trí hoặc chỉ đổi một con số không có ý nghĩa.
4. Cố gắng đủ ngắn để đọc nhanh, nhưng đủ rõ để phân biệt. **HTML và công cụ tìm kiếm không có một giới hạn ký tự cố định bảo đảm tiêu đề luôn hiển thị trọn vẹn**; độ dài hiển thị thay đổi theo thiết bị và ngữ cảnh.
5. Ưu tiên một `<title>` hữu ích ngay trong HTML được phân phối cho trình duyệt.

Tiêu đề hữu ích cho cả người mở nhiều tab, người xem lịch sử trình duyệt và người dùng công nghệ hỗ trợ. Vì thế, đây là vấn đề **định hướng người dùng**, không chỉ là tối ưu hiển thị trên công cụ tìm kiếm.

### Không đặt tiêu đề hiển thị sai ngữ cảnh

Ví dụ:

~~~html
<title>Danh sách bài học HTML | Thư viện học Web</title>
~~~

nhưng `<main>` chỉ chứa một trang thanh toán. Trường hợp này gây hiểu nhầm. Hãy sửa tiêu đề theo nội dung thực tế:

~~~html
<title>Xác nhận đăng ký | Thư viện học Web</title>
~~~

Nếu trang chỉ dành cho người dùng đã đăng nhập, tránh đưa thông tin nhạy cảm (ví dụ số giấy tờ, dữ liệu sức khỏe hoặc mã bí mật) vào `<title>` vì tiêu đề có thể xuất hiện trong tab, lịch sử hoặc khi chia sẻ màn hình.

## 3. Viết `meta description`: tóm tắt giá trị của trang

Cú pháp:

~~~html
<meta
  name="description"
  content="Học cách tạo tài liệu HTML chuẩn, xác định phần head và body, rồi kiểm tra cấu trúc bằng DevTools.">
~~~

Thuộc tính `name="description"` xác định **loại metadata**. Thuộc tính `content` chứa **nội dung mô tả**. Không có thẻ đóng `</meta>`.

Một mô tả tốt nên:

- Tóm tắt **nội dung hoặc tác vụ** mà người xem thực sự tìm thấy trên trang.
- Có đủ chi tiết để phân biệt URL này với những URL khác.
- Đọc tự nhiên như một hoặc hai câu ngắn; không phải danh sách từ khóa.
- Tránh hứa hẹn “tải miễn phí”, “cập nhật hôm nay” hoặc “có chứng chỉ” nếu trang không cung cấp những điều đó.
- Không chứa mẫu chưa thay thế như `{pageTitle}`, `undefined` hoặc `Lorem ipsum`.

Ví dụ:

| Trang | Mô tả quá chung | Mô tả hữu ích hơn |
| --- | --- | --- |
| Giới thiệu HTML | “Tìm hiểu thêm tại website của chúng tôi.” | “Tìm hiểu HTML dùng để làm gì, cách tài liệu được cấu trúc và vì sao các thẻ ngữ nghĩa giúp trang dễ sử dụng.” |
| Bài học bảng | “Học HTML nhanh chóng, đơn giản.” | “Thực hành tạo bảng HTML bằng table, tr, th và td; xác định tiêu đề hàng/cột và tránh dùng bảng để dàn trang.” |
| Danh sách khóa học | “Tất cả khóa học hay nhất.” | “Duyệt các khóa học nền tảng về HTML, CSS và JavaScript, xem mục tiêu và chọn lộ trình phù hợp.” |

**Không có giới hạn ký tự chuẩn của HTML** dành riêng cho meta description. Các con số độ dài thường thấy trong tài liệu SEO chỉ mang tính tham khảo vì bản xem trước có thể bị rút gọn hoặc thay đổi. Hãy ưu tiên truyền đạt giá trị cụ thể, đặt thông tin quan trọng sớm và tránh viết một đoạn quá dài không cần thiết.

### Mô tả có phải luôn là đoạn trích trong kết quả tìm kiếm?

Không. Công cụ tìm kiếm **có thể** dùng meta description làm đoạn trích, nhưng cũng có thể chọn văn bản từ nội dung trang hoặc tự tạo đoạn trích phù hợp với truy vấn. Việc thay đổi `content` không bảo đảm đoạn trích sẽ đổi ngay hoặc được dùng nguyên văn. Meta description nhìn chung **không nên được coi là một cách bảo đảm tăng thứ hạng tìm kiếm**.

Trong một số trường hợp, trang không có meta description vẫn có thể được hệ thống tạo đoạn trích từ phần nội dung. Tuy vậy, chuẩn bị mô tả riêng, rõ ràng là một thói quen biên tập hữu ích cho các trang có thể được tìm kiếm hoặc chia sẻ.

## 4. Lập bản đồ tiêu đề và mô tả cho nhiều URL

Hãy tưởng tượng website **Thư viện học Web** có bốn trang với mục đích khác nhau. Dù giao diện có thể dùng cùng một header và footer, mỗi URL có thông tin riêng:

| URL minh họa | Ý định/nội dung chính | `<title>` gợi ý | `description` gợi ý |
| --- | --- | --- | --- |
| `/` | Giới thiệu website và lộ trình | `Học lập trình web từ nền tảng | Thư viện học Web` | `Khám phá lộ trình HTML, CSS và JavaScript dành cho người mới tại Thư viện học Web.` |
| `/html` | Danh sách các bài về HTML | `Danh sách bài học HTML | Thư viện học Web` | `Xem các bài học HTML về cấu trúc trang, liên kết, biểu mẫu và nội dung ngữ nghĩa.` |
| `/html/cau-truc` | Bài dạy về bộ khung tài liệu | `Cấu trúc tài liệu HTML | Thư viện học Web` | `Hiểu doctype, html, head và body qua ví dụ, rồi quan sát tài liệu trong DevTools.` |
| `/html/bang` | Bài dạy về bảng dữ liệu | `Tạo bảng HTML có ngữ nghĩa | Thư viện học Web` | `Thực hành table, caption, th và td để trình bày dữ liệu có cấu trúc, dễ đọc.` |

Các URL trên là **đường dẫn minh họa**, không phải đường dẫn của website thật. Bảng này thể hiện ba nguyên tắc:

1. **Cùng website** có thể lặp lại tên thương hiệu ở cuối tiêu đề. Đây là thông tin nhận diện có chủ đích.
2. **Khác nội dung** thì phần mô tả nội dung chính cần khác. Đừng chỉ thay tên trang trong một câu mơ hồ.
3. **Trang danh sách** nên mô tả việc duyệt các mục; **trang chi tiết** nên diễn đạt chủ đề cụ thể của mục đó.

Việc hai trang cùng chứa từ “HTML” hoặc tên website **không tự biến metadata thành lỗi**. Vấn đề xuất hiện khi nhiều URL có cùng tiêu đề chung chung, cùng mô tả không phù hợp, hoặc khi người đọc không phân biệt được chúng.

### Một mẫu HTML cho trang chi tiết

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tạo bảng HTML có ngữ nghĩa | Thư viện học Web</title>
  <meta
    name="description"
    content="Thực hành table, caption, th và td để trình bày dữ liệu có cấu trúc, dễ đọc.">
</head>
<body>
  <header>
    <a href="/">Thư viện học Web</a>
  </header>
  <main>
    <article>
      <h1>Tạo bảng HTML có ngữ nghĩa</h1>
      <p>Bài học này hướng dẫn cách biểu diễn dữ liệu dạng hàng và cột.</p>
    </article>
  </main>
</body>
</html>
~~~

Trong ví dụ, `<title>` và `<h1>` cùng nói về bảng HTML, còn mô tả bổ sung những khái niệm sẽ học. Nếu đổi phần thân thành bài về biểu mẫu mà vẫn giữ metadata bảng, đó là **sai lệch metadata – nội dung**, dù các thẻ đều đúng cú pháp.

## 5. Trùng metadata khác với trùng nội dung giữa các trang

Hai tình huống liên quan nhưng **không đồng nhất**:

- **Trùng metadata:** Hai hoặc nhiều tài liệu có cùng `<title>` hoặc cùng `meta description`. Điều này khiến người đọc khó phân biệt các trang nếu nội dung khác nhau.
- **Trùng nội dung:** Nhiều URL hiển thị nội dung chính giống nhau hoặc gần giống nhau (ví dụ URL có tham số sắp xếp, đường dẫn thay thế hoặc các phiên bản có bộ lọc giống nhau).

Ví dụ website có ba trang:

~~~text
/html/cau-truc       → Bài về cấu trúc HTML
/html/lien-ket       → Bài về liên kết HTML
/html/bieu-mau       → Bài về biểu mẫu HTML
~~~

Nếu cả ba dùng:

~~~html
<title>Học HTML | Thư viện học Web</title>
<meta name="description" content="Học HTML tại Thư viện học Web.">
~~~

thì **metadata không phân biệt được** ba bài, dù nội dung chính khác nhau. Giải pháp là viết tiêu đề và mô tả theo chủ đề **của từng bài**.

Ngược lại, giả sử có hai URL:

~~~text
/html/bang
/html/bang?ref=ban-tin
~~~

cùng trả về **cùng một bài học**. Chỉ thay mô tả thành hai câu khác nhau không giải quyết việc hai URL biểu diễn cùng nội dung. Cần xác định URL nào nên là địa chỉ đại diện, thiết kế liên kết nội bộ nhất quán và cân nhắc cơ chế **canonical** phù hợp.

### Vai trò của `rel="canonical"`

Khi có nhiều địa chỉ hiển thị cùng nội dung hoặc nội dung rất tương tự, website có thể khai báo URL ưu tiên:

~~~html
<link rel="canonical" href="https://example.com/html/bang">
~~~

Đường dẫn `https://example.com/html/bang` chỉ là ví dụ; khi triển khai, thay bằng URL thực tế của trang đại diện. Một số điều cần hiểu đúng:

- Canonical là **tín hiệu gợi ý** cho hệ thống tìm kiếm về URL ưu tiên, **không phải** lệnh bảo đảm trang nào sẽ được chọn.
- Canonical **không thay thế** việc đặt tiêu đề và mô tả chính xác theo nội dung.
- Không trỏ tất cả trang khác nhau về trang chủ chỉ để “tránh trùng”.
- Nếu `/html/bang?page=2` hiển thị một tập nội dung khác với `page=1`, không mặc định chuẩn hóa nó về trang đầu; hãy đánh giá bản chất nội dung và mục tiêu điều hướng.
- Redirect phù hợp khi bạn thực sự muốn người dùng chuyển hẳn từ URL cũ sang URL mới. Canonical phù hợp hơn khi các URL vẫn cần truy cập nhưng bạn muốn gợi ý một bản đại diện cho nội dung tương đương.

Với các trang ngôn ngữ khác nhau, tiêu đề và mô tả cần viết đúng **ngôn ngữ của từng trang**; việc dùng `lang` và các tín hiệu ngôn ngữ khác là một vấn đề riêng, không thể giải quyết bằng việc sao chép nguyên một mô tả tiếng Việt sang trang tiếng Anh.

## 6. Vì sao metadata bị trùng dù đã tạo đúng các trang?

Lỗi thường bắt nguồn từ **mẫu HTML được dùng lại** mà không đưa dữ liệu trang hiện tại vào `<head>`.

Ví dụ sai khi xuất nhiều trang:

~~~html
<!-- Sao chép nguyên cho mọi trang -->
<title>Trang học tập</title>
<meta name="description" content="Nội dung của trang học tập.">
~~~

Một số nguyên nhân thường gặp:

| Nguyên nhân | Dấu hiệu | Cách sửa |
| --- | --- | --- |
| Mẫu chung cố định `<title>` | Mọi tab đều mang cùng một tên. | Truyền tên nội dung từng trang vào template. |
| Trang chi tiết thiếu dữ liệu mô tả | Nhiều trang cùng rơi về câu “Tìm hiểu thêm”. | Quy định nội dung mô tả theo chủ đề; bổ sung quy trình kiểm tra khi xuất bản. |
| Sao chép bài viết rồi quên đổi metadata | Body đã thay nhưng title/description vẫn nói về bài cũ. | Rà soát metadata cùng lúc với tiêu đề và đoạn giới thiệu trong thân. |
| Các URL lọc/sắp xếp hiển thị cùng nội dung | Có nhiều URL rất giống nhau. | Xác định chiến lược URL, liên kết và canonical phù hợp. |
| Render phía máy khách cập nhật title muộn | Nguồn HTML ban đầu luôn là tên mặc định. | Tạo metadata đúng trong HTML ban đầu khi hệ thống phát hành hỗ trợ. |
| Trang lỗi hoặc trang rỗng dùng metadata của trang thật | Người dùng thấy tiêu đề một trang nhưng nội dung lại báo lỗi. | Trả về trang lỗi có nội dung và hành vi HTTP phù hợp với lỗi thực tế. |

Không phải mọi sự trùng lặp đều cần làm thành câu chữ khác nhau bằng mọi giá. Ví dụ hai URL cùng một tài liệu có thể dùng cùng metadata; vấn đề chính lúc đó là **nhiều URL cho cùng nội dung**, không phải thiếu từ đồng nghĩa trong tiêu đề.

## 7. Tạo metadata từ dữ liệu mà không tạo ra hàng loạt bản giống nhau

Trong website lớn, biên tập viên thường nhập dữ liệu mỗi trang vào một hệ quản trị nội dung (CMS) hoặc tệp dữ liệu. Mẫu sinh HTML lấy các trường tương ứng để tạo `<head>`.

Ví dụ dữ liệu của ba bài:

~~~json
[
  {
    "slug": "cau-truc",
    "title": "Cấu trúc tài liệu HTML",
    "description": "Hiểu doctype, html, head và body qua ví dụ thực hành."
  },
  {
    "slug": "lien-ket",
    "title": "Liên kết HTML và điều hướng",
    "description": "Tạo liên kết bằng thẻ a, chọn địa chỉ phù hợp và kiểm tra đường dẫn."
  },
  {
    "slug": "bieu-mau",
    "title": "Biểu mẫu HTML cơ bản",
    "description": "Kết hợp form, label và input để thu thập dữ liệu có ngữ nghĩa."
  }
]
~~~

Đây là dữ liệu minh họa, không phải cấu trúc dữ liệu HTML bắt buộc. Mẫu khái niệm:

~~~text
pageTitle = page.title + " | Thư viện học Web"
pageDescription = page.description

<title>[pageTitle đã thoát ký tự HTML]</title>
<meta name="description" content="[pageDescription đã thoát ký tự thuộc tính]">
~~~

**Lưu ý về an toàn và tính đúng đắn:** Khi sinh HTML, phải **escape** nội dung dữ liệu theo ngữ cảnh: ký tự `&` và `<` trong văn bản tiêu đề, đồng thời dấu nháy kép trong thuộc tính `content="…"` cần mã hóa tương ứng. Không nối dữ liệu người dùng chưa xử lý trực tiếp vào mã HTML, vì có thể làm vỡ thuộc tính hoặc tạo lỗ hổng chèn mã. Việc này cần cơ chế escape của hệ template/framework đang dùng.

Ví dụ nếu mô tả được nhập là:

~~~text
Học cách viết thẻ "a" và dùng dấu & trong URL.
~~~

thì HTML an toàn cho thuộc tính nháy kép sẽ có dạng:

~~~html
<meta
  name="description"
  content="Học cách viết thẻ &quot;a&quot; và dùng dấu &amp; trong URL.">
~~~

Trình duyệt đọc giá trị mô tả sau khi giải mã thực thể ký tự, vì vậy người dùng hoặc chương trình vẫn nhận được nội dung có dấu nháy kép và dấu `&` đúng như dự định.

### Kiểm tra khi xuất bản trang mới

Thiết lập các điều kiện sau trong quy trình biên tập hoặc xuất bản:

1. Mỗi trang cần xuất bản phải có **tiêu đề không rỗng** và diễn đạt đúng nội dung.
2. Mô tả cần được biên tập riêng nếu trang có mục đích độc lập; tránh câu dự phòng chung cho hàng trăm bài.
3. Không xuất bản với giá trị mặc định như `Untitled`, `TODO`, `null` hoặc biến mẫu chưa thay thế.
4. Kiểm tra trang **với URL đã render** thay vì chỉ kiểm tra bản template; dữ liệu thực tế có thể thiếu hoặc bị lấy nhầm bản ghi.
5. Nếu có hai URL cho cùng một nội dung, kiểm tra **chiến lược URL/canonical** thay vì cố tạo mô tả khác giả tạo.

### Khi dùng JavaScript để đổi metadata

JavaScript có thể thay đổi DOM hiện tại:

~~~js
document.title = "Liên kết HTML và điều hướng | Thư viện học Web";

const metaDescription = document.querySelector(
  'meta[name="description"]'
);

if (metaDescription) {
  metaDescription.content =
    "Tạo liên kết bằng thẻ a, chọn địa chỉ phù hợp và kiểm tra đường dẫn.";
}
~~~

Lệnh trên thay đổi dữ liệu **trong tab đang chạy**. Tuy vậy, View Page Source vẫn có thể hiển thị HTML ban đầu; không phải mọi trình thu thập dữ liệu hoặc trình tạo bản xem trước đều chờ JavaScript chạy. Với các trang cần chia sẻ và tìm kiếm, hãy ưu tiên cung cấp metadata phù hợp **ngay trong HTML trả về** khi kiến trúc cho phép, đồng thời bảo đảm việc điều hướng phía máy khách cũng cập nhật metadata nếu ứng dụng thay đổi trang mà không tải lại.

## 8. Kiểm tra trực tiếp bằng DevTools và mã nguồn

### 8.1. So sánh tiêu đề tab, HTML nguồn và DOM

1. Mở trang trong trình duyệt; quan sát dòng chữ trên **tab**.
2. Chọn **View Page Source / Xem nguồn trang**, tìm `<title>` và `name="description"`.
3. Mở **DevTools → Elements / Inspector**, mở `<head>` và xem các phần tử đó trong **DOM hiện tại**.
4. Nếu trang có JavaScript, so sánh giá trị hiện tại với HTML nguồn ban đầu; giải thích bất kỳ chênh lệch nào.
5. Kiểm tra `<h1>` và phần nội dung chính để biết metadata có mô tả đúng trang hay không.

### 8.2. Đọc metadata bằng Console

Dán lần lượt các biểu thức **chỉ đọc** sau:

~~~js
document.title
document.querySelector('meta[name="description"]')?.content
document.querySelectorAll("title").length
document.querySelectorAll('meta[name="description"]').length
document.querySelector("h1")?.textContent.trim()
location.pathname
~~~

Kết quả mong đợi trên một trang thông thường: có một `<title>`, một meta description (nếu trang được biên tập mô tả), giá trị không rỗng, và chủ đề phù hợp với `<h1>`. Nếu `querySelector` trả về `undefined`, có thể thẻ meta chưa tồn tại trong DOM. Nếu thấy **nhiều hơn một** meta description, hãy sửa nguồn phát sinh trùng thẻ; trình duyệt không tự quyết định giúp bạn một mô tả tốt nhất.

Một đoạn kiểm tra nhỏ cho **trang đang mở**:

~~~js
const titleText = document.title.trim();
const descriptions = [
  ...document.querySelectorAll('meta[name="description"]')
];
const descriptionText = descriptions[0]?.content.trim() ?? "";

console.table({
  title: titleText || "(rỗng)",
  description: descriptionText || "(rỗng)",
  titleCount: document.querySelectorAll("title").length,
  descriptionCount: descriptions.length
});
~~~

Đoạn mã **không thể** xác định metadata có trùng với URL khác vì nó chỉ kiểm tra một tài liệu. Muốn rà soát cả website, cần danh sách URL và thao tác đọc từng trang.

### 8.3. Rà soát nhiều trang bằng bảng

Bạn có thể bắt đầu với một bảng thủ công:

| URL | Title thực tế | Description thực tế | Có trùng trang khác? | Khớp nội dung chính? | Hành động |
| --- | --- | --- | --- | --- | --- |
| `/` | Học lập trình web từ nền tảng … | Khám phá lộ trình … | Không | Có | Giữ |
| `/html` | Danh sách bài học HTML … | Xem các bài học HTML … | Không | Có | Giữ |
| `/html/cau-truc` | Trang học tập | Nội dung của trang học tập | Có | Không | Viết lại |
| `/html/bang` | Trang học tập | Nội dung của trang học tập | Có | Không | Viết lại |

Quy trình kiểm tra:

1. Liệt kê những URL quan trọng (trang chủ, danh mục, trang chi tiết, trang tìm kiếm nếu có).
2. Với mỗi URL, ghi **title và description đã render** cùng tiêu đề/nội dung chính.
3. Nhóm các giá trị title/description giống hệt nhau; đọc lại trang trước khi kết luận đó là lỗi.
4. Kiểm tra cặp URL tương đương (tham số truy cập, sắp xếp, đường dẫn cũ) có cần chỉnh cách điều hướng hoặc canonical.
5. Sửa **dữ liệu nguồn hoặc template** gây lỗi, rồi kiểm tra lại URL đầu ra.

Trong hệ thống nhiều trang, công cụ crawl hoặc tập lệnh nội bộ có thể tự tạo bảng tương tự; nguyên tắc đánh giá vẫn là **đọc URL, đối chiếu với nội dung và xác minh mục đích của từng trang**.

## 9. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tab hiển thị tên giống nhau trên mọi trang | `<title>` cố định trong layout chung | Đưa thông tin từ từng trang vào tiêu đề. |
| Description ghi “Chào mừng đến website” ở mọi bài | Dùng chung câu mô tả dự phòng | Soạn mô tả theo nội dung bài cụ thể. |
| Tiêu đề đúng nhưng mô tả của bài trước | Dữ liệu xuất bản hoặc cache dùng sai bản ghi | Kiểm tra dữ liệu đầu vào, bản render và cache. |
| `<h1>` và `<title>` nói về hai chủ đề khác nhau | Quên cập nhật một trong hai sau khi sửa nội dung | Đồng bộ ý định và chủ đề, không nhất thiết trùng từng từ. |
| Mô tả hiển thị sai dấu hoặc dấu nháy | Lỗi mã hóa hoặc nội dung thuộc tính chưa được escape | Dùng UTF-8 và escape theo ngữ cảnh HTML. |
| Search snippet không khớp meta description | Hệ thống tìm kiếm tự chọn đoạn trích | Đảm bảo mô tả và nội dung tốt, không kỳ vọng điều khiển tuyệt đối đoạn trích. |
| Hai URL khác nhau dẫn đến cùng bài | Tham số truy cập, alias hoặc bản sao | Xác định địa chỉ đại diện, liên kết nội bộ, canonical hoặc redirect phù hợp. |
| Source có tiêu đề “Loading…” nhưng tab đổi sau khi chạy JS | Metadata chỉ được cập nhật ở client | Kiểm tra HTML ban đầu và cách hệ thống phục vụ/hiển thị trang. |
| Có nhiều thẻ `<title>` hoặc nhiều meta description | Các thành phần layout cùng sinh metadata | Gộp logic sinh metadata và bảo đảm một giá trị cần thiết cho mỗi loại. |

Tránh cách “sửa” bằng việc thêm hàng loạt từ đồng nghĩa cho cùng một nội dung. Điều người dùng cần là **mô tả chính xác và khác biệt có ý nghĩa**, không phải sự khác nhau hình thức.

## 10. Bài tập thực hành

### Tình huống

Bạn quản lý một website học web tên **Thư viện học Web** với các trang:

- `/html`: danh sách bài học HTML, gồm cú pháp, liên kết, biểu mẫu.
- `/html/lien-ket`: hướng dẫn sử dụng `<a>`, `href` và đường dẫn tương đối.
- `/html/bieu-mau`: hướng dẫn dùng `<form>`, `<label>` và `<input>`.
- `/html/bieu-mau?src=email`: vẫn là nội dung bài biểu mẫu, có tham số đánh dấu nguồn truy cập.

Hiện tại cả bốn trang cùng xuất ra:

~~~html
<title>Học HTML | Thư viện học Web</title>
<meta name="description" content="Học HTML đơn giản và hiệu quả.">
~~~

### Yêu cầu

1. Viết `<title>` và meta description **riêng** cho ba trang có nội dung khác nhau: danh sách, liên kết và biểu mẫu.
2. Giải thích vì sao `/html/bieu-mau?src=email` không nhất thiết cần một mô tả khác trang `/html/bieu-mau`.
3. Nếu trang có tham số và trang không tham số hiển thị cùng một nội dung, đưa ra một phương án URL ưu tiên thích hợp.
4. Mở thử một trang HTML tự tạo, xác minh `document.title` và `document.querySelector('meta[name="description"]')?.content` trong Console.
5. Giả sử đoạn mô tả chứa `Học cách dùng "form" & "input".`, hãy viết giá trị thuộc tính `content` đã escape phù hợp.

Hãy tự giải trước khi xem phần đối chiếu dưới đây.

### Tự đối chiếu

**1. Ví dụ metadata cho ba nội dung khác nhau:**

~~~html
<!-- /html -->
<title>Danh sách bài học HTML | Thư viện học Web</title>
<meta name="description"
      content="Khám phá bài học HTML từ cú pháp, liên kết đến biểu mẫu; chọn chủ đề để thực hành.">

<!-- /html/lien-ket -->
<title>Liên kết HTML và đường dẫn | Thư viện học Web</title>
<meta name="description"
      content="Thực hành thẻ a, thuộc tính href và cách dùng đường dẫn tương đối để điều hướng.">

<!-- /html/bieu-mau -->
<title>Tạo biểu mẫu HTML cơ bản | Thư viện học Web</title>
<meta name="description"
      content="Tạo biểu mẫu bằng form, label và input; tìm hiểu cách gắn nhãn trường nhập.">
~~~

Các đoạn trên mô tả **ba tài liệu riêng**; khi triển khai, chỉ đặt **một cặp** title/description tương ứng trong `<head>` của mỗi tài liệu, không sao chép cả ba cặp vào cùng một trang.

**2.** Tham số `src=email` trong tình huống chỉ ghi nhận nguồn truy cập, không thay đổi nội dung chính. Hai URL có thể mô tả cùng một bài; cần xử lý sự tương đương của URL thay vì cố làm mô tả khác giả tạo.

**3.** Một phương án là xác định `https://example.com/html/bieu-mau` làm URL đại diện và đặt trên bản có tham số:

~~~html
<link rel="canonical" href="https://example.com/html/bieu-mau">
~~~

Với URL bình thường, có thể dùng canonical tự tham chiếu khi phù hợp. Ví dụ sử dụng domain `example.com` dành cho tài liệu minh họa; khi triển khai, thay bằng domain thật. Canonical là tín hiệu gợi ý, không bảo đảm công cụ tìm kiếm chọn đúng URL.

**4.** Console cần trả về giá trị title/description của trang đang mở. Nếu trang có DOM khác HTML ban đầu do JavaScript, ghi nhận và kiểm tra nguyên nhân.

**5.** Cách escape trong thuộc tính dùng dấu nháy kép:

~~~html
<meta name="description"
      content="Học cách dùng &quot;form&quot; &amp; &quot;input&quot;.">
~~~

## 11. Danh sách kiểm tra trước khi xuất bản

- [ ] Trang có một `<title>` không rỗng, diễn đạt đúng chủ đề.
- [ ] Trang có meta description rõ nghĩa khi cần mô tả riêng cho người tìm kiếm hoặc hệ thống đọc metadata.
- [ ] Trang chủ, danh mục, trang chi tiết có thông tin phân biệt tương ứng với mục đích của từng URL.
- [ ] `<title>`, `<h1>` và nội dung chính nhất quán về chủ đề.
- [ ] Không có giá trị `TODO`, `undefined` hoặc nội dung mẫu chưa thay thế.
- [ ] Nội dung metadata đã được escape đúng ngữ cảnh và tệp dùng mã hóa UTF-8.
- [ ] URL có nội dung trùng nhau được đánh giá ở cấp đường dẫn, liên kết, canonical/redirect khi thích hợp.
- [ ] HTML nguồn ban đầu có metadata phù hợp; không chỉ dựa vào thay đổi sau khi JavaScript chạy.
- [ ] Đã kiểm tra một số trang bằng View Page Source, DevTools và bảng rà soát URL.

**Ghi nhớ:** Metadata là cách đặt tên và mô tả *từng tài liệu*. Hãy viết điều người đọc thực sự tìm thấy ở URL đó, tạo khác biệt khi nội dung khác nhau và xử lý URL trùng nội dung bằng chiến lược URL phù hợp. Trình duyệt, công nghệ hỗ trợ và hệ thống đọc trang sẽ có thông tin nhất quán hơn ngay cả khi CSS, JavaScript hoặc tài nguyên phụ chưa tải xong.
