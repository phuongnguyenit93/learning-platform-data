# Viết bộ khung tài liệu tối thiểu có nội dung và điều hướng

Một trang web có thể rất đơn giản nhưng vẫn cần một cấu trúc rõ ràng để người đọc, trình duyệt và công nghệ hỗ trợ hiểu được nội dung. Trong HTML, **bộ khung tài liệu** gồm phần khai báo tài liệu, siêu dữ liệu ở phần đầu và nội dung hiển thị trong phần thân. Khi thêm các vùng ngữ nghĩa và liên kết điều hướng, trang có thể sử dụng ngay cả khi chưa có CSS hoặc JavaScript.

Bài này thuộc phần **Cấu trúc tài liệu** của WEB_HTML. Mục tiêu là tự viết một tệp HTML hoàn chỉnh, có nội dung thật, tiêu đề, các khu vực chính và điều hướng hoạt động. Đây là nền tảng để mở rộng sang bảng, biểu mẫu, nội dung đa phương tiện và các kỹ thuật tải tài nguyên ở những bài tiếp theo.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Tạo một tệp HTML có khai báo kiểu tài liệu, ngôn ngữ, bộ mã ký tự, tiêu đề tab và phần thân trang.
- Sắp xếp nội dung bằng các phần tử ngữ nghĩa như `header`, `nav`, `main`, `section` và `footer`.
- Viết liên kết nội bộ trỏ đến đúng vị trí bằng cặp `href="#..."` và `id="..."`.
- Kiểm tra bằng trình duyệt xem trang có dễ đọc, dùng được bằng bàn phím và còn hoạt động khi không tải CSS hoặc JavaScript hay không.

## 2. Những thành phần tối thiểu của tài liệu HTML

Một trang HTML cơ bản được chia thành hai phần: `head` chứa thông tin **về tài liệu**, còn `body` chứa nội dung người dùng nhìn thấy hoặc tương tác.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Trang giới thiệu</title>
  </head>
  <body>
    <h1>Xin chào!</h1>
    <p>Đây là nội dung đầu tiên của trang.</p>
  </body>
</html>
~~~

| Thành phần | Vai trò | Điểm cần nhớ |
| --- | --- | --- |
| `<!doctype html>` | Yêu cầu trình duyệt phân tích tài liệu theo chế độ chuẩn của HTML hiện đại. | Đặt ở đầu tệp; đây là khai báo, không phải phần tử hiển thị. |
| `<html lang="vi">` | Phần tử gốc của trang; `lang` khai báo ngôn ngữ chính là tiếng Việt. | Giúp trình đọc màn hình và công cụ xử lý ngôn ngữ. |
| `<head>` | Chứa siêu dữ liệu của trang. | Không đặt bài viết hoặc thanh điều hướng ở đây. |
| `<meta charset="utf-8">` | Chỉ định cách giải mã ký tự. | Đặt sớm trong `head`; lưu tệp bằng UTF-8 để chữ tiếng Việt hiển thị đúng. |
| `<meta name="viewport" ...>` | Thiết lập vùng nhìn trên thiết bị di động. | Là nền tảng cho giao diện thích ứng; riêng nó không tự tạo bố cục responsive. |
| `<title>` | Đặt tên tài liệu trên tab và thường được dùng làm tên trang trong dấu trang. | Viết ngắn, cụ thể cho từng trang; khác với tiêu đề `h1` trong nội dung. |
| `<body>` | Chứa toàn bộ nội dung hiển thị và tương tác. | Các vùng nội dung, liên kết và điều hướng đều nằm ở đây. |

HTML không bắt buộc một trang đơn giản phải có CSS hay JavaScript. Các phần tử văn bản và liên kết chuẩn đã đủ để tạo nên trải nghiệm có thể đọc và di chuyển giữa các mục.

## 3. Mẫu hoàn chỉnh: một trang có nội dung và điều hướng

Giả sử ta xây trang giới thiệu **Câu lạc bộ Sách Mở**. Người đọc cần biết câu lạc bộ làm gì, lịch gặp và cách tham gia. Ta đặt ba liên kết ở phần đầu; mỗi liên kết dẫn đến một mục có thật trong cùng trang. Toàn bộ dữ liệu về câu lạc bộ dưới đây chỉ là ví dụ minh họa.

Tạo tệp `index.html`, lưu ở mã hóa UTF-8 và nhập nguyên mẫu sau:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="Giới thiệu Câu lạc bộ Sách Mở và lịch sinh hoạt.">
    <title>Câu lạc bộ Sách Mở - Giới thiệu</title>
  </head>
  <body>
    <a href="#noi-dung-chinh">Bỏ qua điều hướng, đến nội dung chính</a>

    <header>
      <p><strong>Câu lạc bộ Sách Mở</strong></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="#gioi-thieu">Giới thiệu</a></li>
          <li><a href="#lich-sinh-hoat">Lịch sinh hoạt</a></li>
          <li><a href="#tham-gia">Cách tham gia</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <h1>Chào mừng đến Câu lạc bộ Sách Mở</h1>

      <section id="gioi-thieu">
        <h2>Giới thiệu</h2>
        <p>Chúng tôi cùng đọc sách và trao đổi về những câu chuyện yêu thích.</p>
      </section>

      <section id="lich-sinh-hoat">
        <h2>Lịch sinh hoạt</h2>
        <p>Nhóm gặp nhau lúc 9 giờ sáng thứ Bảy tại thư viện cộng đồng.</p>
      </section>

      <section id="tham-gia">
        <h2>Cách tham gia</h2>
        <p>Hãy đến buổi gặp gần nhất và giới thiệu cuốn sách bạn muốn chia sẻ.</p>
      </section>
    </main>

    <footer>
      <p>Trang minh họa để học cấu trúc tài liệu HTML.</p>
    </footer>
  </body>
</html>
~~~

Mở tệp trong trình duyệt, bạn sẽ thấy tên câu lạc bộ, danh sách ba liên kết, một tiêu đề lớn và ba mục nội dung. Nhấp **Lịch sinh hoạt** sẽ chuyển đến mục tương ứng và địa chỉ trang có thêm `#lich-sinh-hoat`. Liên kết đầu trang **Bỏ qua điều hướng** đưa người đọc đến khu vực `main`, đặc biệt hữu ích với người dùng bàn phím phải đi qua nhiều liên kết lặp lại.

### Vì sao sắp xếp trang như vậy?

| Phần tử trong mẫu | Ý nghĩa đối với cấu trúc trang |
| --- | --- |
| `header` | Phần mở đầu chứa thông tin nhận diện và điều hướng của trang. |
| `nav` | Tập hợp các liên kết điều hướng chính; `aria-label` đặt tên cho vùng điều hướng khi công nghệ hỗ trợ liệt kê các vùng trên trang. |
| `ul`, `li` | Cho biết ba liên kết là các mục trong một danh sách; không cần bỏ dấu đầu dòng mới có thể dùng được. |
| `main` | Bao vùng nội dung chính của tài liệu, tách khỏi phần đầu và cuối trang. |
| `h1` | Tiêu đề chính diễn tả nội dung của trang. Với trang ví dụ, một `h1` là cách tổ chức đơn giản, dễ theo dõi. |
| `section` cùng `h2` | Gom một chủ đề thành mục riêng và đặt tên rõ ràng cho mục đó. |
| `footer` | Thông tin kết thúc trang, ví dụ chú thích hoặc thông tin bản quyền. |

Các phần tử này mang **ngữ nghĩa**, không chỉ tạo bố cục. Trình duyệt xây dựng cây DOM từ mã HTML; các công cụ hỗ trợ có thể dựa vào loại phần tử và hệ thống tiêu đề để giúp người dùng tìm nhanh vùng cần đọc. Thẻ `div` vẫn hữu ích khi chỉ cần nhóm để trình bày, nhưng không thay thế được ý nghĩa của `nav` hay `main`.

## 4. Cách liên kết điều hướng đến đúng mục

Một liên kết nội bộ có dạng:

~~~html
<a href="#lich-sinh-hoat">Xem lịch sinh hoạt</a>

<section id="lich-sinh-hoat">
  <h2>Lịch sinh hoạt</h2>
  <p>Nội dung lịch được trình bày ở đây.</p>
</section>
~~~

- `href` là địa chỉ đích của liên kết. Khi địa chỉ bắt đầu bằng `#`, trình duyệt tìm phần tử có `id` tương ứng **trong trang hiện tại**.
- `id` phải là duy nhất trong một tài liệu; dùng tên ngắn, có ý nghĩa, không chứa khoảng trắng để dễ viết và kiểm tra.
- Phần sau dấu `#` phải khớp với giá trị `id`; `#lich-sinh-hoat` không trỏ đến `id="lich-hoc"`.
- Nội dung liên kết cần mô tả đích đến. **Xem lịch sinh hoạt** rõ hơn **Bấm vào đây** khi liên kết được đọc độc lập.

Ngoài liên kết trong một trang, HTML còn hỗ trợ liên kết đến tài liệu khác bằng đường dẫn tương đối như `<a href="gioi-thieu.html">Trang giới thiệu</a>`. Đích `gioi-thieu.html` phải tồn tại ở vị trí tương ứng thì người dùng mới mở được. Khi mới làm bộ khung một tệp, ưu tiên liên kết đến các `id` đã có để kiểm thử ngay, tránh các địa chỉ giả như `href="#"`.

**Điều hướng bằng bàn phím:** nhấn phím Tab để di chuyển lần lượt qua các liên kết; nhấn Enter để kích hoạt. Khi trang không có CSS, liên kết và danh sách vẫn hiển thị theo kiểu mặc định của trình duyệt. Nếu về sau thêm CSS để ẩn liên kết “Bỏ qua điều hướng” khi không dùng, hãy bảo đảm liên kết xuất hiện trở lại khi được focus.

## 5. Từ mã nguồn đến trang hiển thị

Quá trình hoạt động của mẫu có thể hình dung như sau:

1. Trình duyệt đọc tệp HTML và dùng khai báo doctype để chọn cách phân tích theo chuẩn.
2. Bộ phân tích HTML tạo các nút trong DOM theo cấu trúc `html` → `head` và `body` → `header`, `main`, `footer`, cùng các nút con. Nếu HTML có lỗi lồng thẻ, trình duyệt có thể tự sửa cây DOM; vì vậy nên viết cấu trúc đúng ngay từ đầu.
3. Trình duyệt trình bày văn bản, tiêu đề và liên kết. Khi người đọc chọn liên kết có `#id`, nó tìm mục đích trong tài liệu và điều hướng đến đó.

Mẫu này không cần yêu cầu mạng để tải thêm ảnh, phông chữ, CSS hay JavaScript. Nhờ vậy, nội dung cốt lõi và các liên kết nội bộ vẫn sử dụng được khi làm việc ngoại tuyến hoặc khi các tài nguyên bổ sung về sau tải chậm, thất bại. Trong trang thực tế, hãy giữ nội dung thiết yếu và điều hướng cơ bản trong HTML; CSS dùng để trình bày và JavaScript chỉ thêm tương tác khi thật sự cần.

## 6. Lỗi phổ biến và cách sửa

| Tình huống | Hệ quả | Cách sửa |
| --- | --- | --- |
| Thiếu `lang="vi"` ở `html` | Công cụ đọc hoặc xử lý ngôn ngữ khó xác định ngôn ngữ chính. | Khai báo ngôn ngữ thực của trang. |
| Lưu tệp không phải UTF-8 nhưng khai báo UTF-8 | Dấu tiếng Việt có thể bị lỗi. | Lưu tệp bằng UTF-8 và khai báo `charset` khớp. |
| `<title>Trang chủ</title>` dùng cho mọi trang | Khó nhận biết tab hoặc dấu trang nào đang mở. | Đặt tiêu đề riêng, ví dụ tên câu lạc bộ và mục đích trang. |
| Liên kết `href="#lich-sinh-hoat"` nhưng không có `id` tương ứng | Người dùng không đến được mục mong muốn. | Đối chiếu từng `href` với phần tử đích. |
| Hai mục có cùng `id` | Đích liên kết không còn xác định duy nhất. | Mỗi `id` chỉ dùng một lần trong trang. |
| Dùng liên tiếp nhiều `div` không có tiêu đề và vùng chính | Người đọc khó quét nội dung và nhận ra điều hướng. | Dùng các phần tử ngữ nghĩa phù hợp và tiêu đề theo thứ bậc. |
| Dùng `<a href="#">` cho mục chưa xây dựng | Liên kết thường đưa về đầu trang, gây hiểu nhầm đã điều hướng đúng. | Chỉ tạo liên kết khi có đích thật; có thể trình bày mục dự kiến bằng văn bản thường. |

Không cần thêm mọi phần tử HTML vào một trang để trang trở nên “đúng chuẩn”. Chỉ chọn phần tử phù hợp với nội dung thực có. Ví dụ, không cần tạo `section` rỗng chỉ để đủ số mục, cũng không cần gắn `aria-label` cho từng tiêu đề đã rõ nghĩa.

## 7. Thực hành tự kiểm tra

Từ tệp `index.html` ở mục 3, thực hiện lần lượt:

1. Đổi tên câu lạc bộ và viết lại phần giới thiệu thành ít nhất hai câu có ý nghĩa.
2. Thêm mục **Câu hỏi thường gặp** sau mục Cách tham gia, gồm một tiêu đề `h2` và một đoạn trả lời. Đặt `id="cau-hoi"` cho `section` mới.
3. Thêm liên kết `<a href="#cau-hoi">Câu hỏi thường gặp</a>` dưới dạng một `li` mới trong danh sách điều hướng.
4. Mở tệp trong trình duyệt, dùng chuột và bàn phím để thử từng liên kết. Kiểm tra liên kết bỏ qua điều hướng, kể cả khi cuộn trang.
5. Tắt hoặc không tải CSS/JavaScript (mẫu ban đầu không có hai loại tài nguyên này), rồi xác nhận nội dung và liên kết vẫn dùng được.

Đối chiếu kết quả bằng danh sách sau:

- [ ] Tệp bắt đầu bằng `<!doctype html>`, có `html lang="vi"`, `head`, `title` và `body`.
- [ ] Trình duyệt hiển thị tiếng Việt chính xác; tên tab có ý nghĩa.
- [ ] Trang có một vùng `main`, một tiêu đề chính `h1` và các tiêu đề mục `h2`.
- [ ] Mỗi mục trong điều hướng trỏ đến một `id` tồn tại và không bị lặp.
- [ ] Nội dung có thể đọc theo thứ tự từ trên xuống; nhấn Tab và Enter vẫn đi đến được các mục.
- [ ] Không có liên kết giả hoặc mục nội dung rỗng; việc đọc trang không phụ thuộc vào JavaScript.

**Điểm cần ghi nhớ:** Bộ khung HTML tốt phải chứa **nội dung thật, cấu trúc có nghĩa và đường đi hoạt động được**. Khi ba yếu tố này đã đúng, việc bổ sung kiểu dáng, hình ảnh, biểu mẫu hoặc xử lý tương tác sẽ dễ hơn mà không làm mất khả năng sử dụng cơ bản của trang.
