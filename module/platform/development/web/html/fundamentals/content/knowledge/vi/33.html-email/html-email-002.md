# Tổ chức tiêu đề, đoạn văn và thứ tự đọc để email vẫn hiểu được khi cách hiển thị thay đổi

Một email HTML có thể trông như một bản tin hai cột đầy màu sắc trong trình xem trên máy tính, nhưng trở thành một cột trên điện thoại, mất hình ảnh khi người nhận chặn tải ảnh, đổi màu ở chế độ tối, hoặc chỉ còn văn bản khi phần HTML không được sử dụng. Nếu **ý nghĩa của thông điệp phụ thuộc vào màu sắc, kích thước chữ, vị trí hình ảnh hoặc thứ tự hai cột**, người nhận có thể hiểu sai nội dung.

Điều quan trọng không chỉ là “email có hiển thị đẹp không?”, mà là:

> Người nhận có thể đọc theo một thứ tự hợp lý, hiểu tiêu đề nào giới thiệu phần nào, xác định hành động cần thực hiện và tìm lại thông tin quan trọng **ngay cả khi cách trình bày bị thay đổi** không?

Ví dụ, một thông báo khóa học nên giữ nguyên thứ tự ý nghĩa:

1. **Tiêu đề chính:** Xác nhận lịch học HTML.
2. **Đoạn mở đầu:** Vì sao người nhận nhận được email này.
3. **Thông tin quan trọng:** Ngày, giờ, cách tham gia.
4. **Hành động:** Xem chi tiết buổi học qua liên kết rõ tên.
5. **Hỗ trợ:** Cách liên hệ khi không truy cập được.

Cho dù người dùng xem trên điện thoại, trình đọc màn hình, ứng dụng email không hỗ trợ CSS mới hay phiên bản văn bản thuần, thông điệp vẫn phải có nghĩa.

Bài thuộc chương **HTML email** của module **WEB_HTML**. Mục tiêu của module là xây dựng tài liệu HTML có cấu trúc và ngữ nghĩa, dễ tiếp cận, đồng thời hiểu cách ứng dụng phân tích tài liệu, tạo DOM và tải tài nguyên sao cho nội dung vẫn dùng được khi mạng chậm hoặc gặp lỗi. Với HTML email, cần lưu ý thêm rằng **ứng dụng email có thể lọc, biến đổi hoặc giới hạn HTML/CSS trước khi hiển thị**; không thể mặc định nó hành xử hệt một trình duyệt web đầy đủ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn tiêu đề `h1`, `h2`, `h3` và đoạn `p` theo **vai trò thông tin**, không theo kích thước chữ.
2. Tổ chức **thứ tự đọc theo HTML nguồn** phù hợp với cả bố cục rộng, bố cục hẹp và công nghệ hỗ trợ.
3. Phân biệt bảng **dàn trang** với bảng **dữ liệu**, dùng `role="presentation"` một cách có chủ đích và hiểu giới hạn hỗ trợ ở ứng dụng email.
4. Xử lý thay đổi bố cục từ hai cột sang một cột mà không làm đảo lộn ngữ nghĩa hoặc thứ tự đọc.
5. Viết văn bản liên kết có thể hiểu khi đọc riêng, đoạn ngắn, danh sách và thông điệp hành động rõ ràng.
6. Chuẩn bị ảnh, văn bản thay thế và nội dung dự phòng để email còn hiểu được khi ảnh/CSS không tải.
7. Thiết kế nội dung hoạt động trong trình xem máy tính, mobile, dark mode, phóng to chữ, screen reader và **bản `text/plain`**.
8. Kiểm thử cấu trúc, thứ tự đọc, điểm gãy bố cục và các trường hợp ứng dụng email có hỗ trợ khác nhau.

## 1. HTML email có những ràng buộc khác trang web

Email HTML được gửi như **một phần của thông điệp email**, thường qua MIME. Phần HTML có thể được hiển thị trong các chương trình như webmail, ứng dụng email desktop hoặc mobile. Mỗi môi trường có thể dùng **engine hiển thị và lớp xử lý nội dung khác nhau**.

| Khía cạnh | Trang web thông thường | HTML email |
| --- | --- | --- |
| Môi trường hiển thị | Chủ yếu trình duyệt web. | Ứng dụng email/webmail với khả năng HTML/CSS không đồng nhất. |
| CSS | Có nhiều tính năng hiện đại theo hỗ trợ browser. | Nhiều tính năng/selector bị hạn chế hoặc bị ứng dụng email sửa/lọc; **inline CSS** thường có vai trò lớn. |
| JavaScript | Có thể dùng để nâng cao tương tác. | Thường **không được hỗ trợ hoặc bị loại bỏ** vì an toàn. Không dựa vào JS để tạo nội dung quan trọng. |
| Tài nguyên bên ngoài | Browser tải theo chính sách web. | Ảnh và tài nguyên từ xa có thể bị chặn/proxy/cached; font ngoài không bảo đảm. |
| Bố cục | Flexbox/Grid và media query thường là lựa chọn chính. | Bảng HTML dùng cho bố cục vẫn phổ biến do tương thích; media query không được mọi client áp dụng giống nhau. |
| Truy cập bằng công nghệ hỗ trợ | Dựa trên ngữ nghĩa HTML, DOM và cây trợ năng. | Tùy cách ứng dụng email giữ lại ngữ nghĩa và tương tác với screen reader. |
| Dự phòng | HTML gốc, server-rendering, progressive enhancement. | Nội dung HTML có thứ tự tốt **và** phần `text/plain` tương đương khi gửi multipart/alternative. |

**Không có một “trình duyệt email” chung.** Việc một mẫu hiển thị đẹp trong một ứng dụng không chứng minh nó đúng trong mọi ứng dụng email.

### Vì sao bài này tập trung vào cấu trúc hơn hiệu ứng?

Khi CSS bị bỏ qua, phần căn lề, màu nền, khoảng cách có thể thay đổi. Nhưng nếu HTML vẫn gồm các `h1`, `h2`, `p`, `a`, `ul`/`li` theo trình tự hợp lý, **nội dung vẫn tự giải thích**.

Ngược lại, nếu toàn bộ email là một hình quảng cáo có chữ được vẽ sẵn, hoặc một bảng nhiều cột được đọc theo thứ tự không hợp lý, CSS hoàn hảo cũng không giải quyết mất thông tin.

### Ba mức cần luôn kiểm tra

1. **Ý nghĩa không phụ thuộc kiểu dáng:** tiêu đề, câu văn, liên kết, danh sách, số liệu có ngữ nghĩa trong HTML.
2. **Trật tự không phụ thuộc màn hình:** thứ tự đọc hợp lý khi đọc tuần tự từ đầu đến cuối.
3. **Tính hoàn chỉnh không phụ thuộc tài nguyên:** ảnh/font/CSS ngoài tải lỗi vẫn có đủ thông tin để hiểu và hành động.

## 2. Tiêu đề là cấu trúc tài liệu, không chỉ là chữ lớn

Trong HTML, `h1`–`h6` mang ngữ nghĩa **heading với cấp độ**, giúp người đọc nhận ra tổ chức nội dung và giúp nhiều trình đọc màn hình duyệt theo tiêu đề.

### Ví dụ đúng

~~~html
<h1>Lịch học HTML tháng 3</h1>

<p>
  Chào bạn, đây là thông tin xác nhận cho buổi học
  đã đăng ký.
</p>

<h2>Thời gian và địa điểm</h2>
<p>
  Buổi học diễn ra lúc 09:00 ngày 15/03/2027
  tại phòng học trực tuyến.
</p>

<h2>Cách chuẩn bị</h2>
<p>
  Hãy mở đường dẫn lớp học trước giờ bắt đầu vài phút.
</p>
~~~

Trong ví dụ:

- `h1` là tên chính của nội dung email.
- Hai `h2` là những phần ngang cấp.
- Mỗi `p` diễn đạt một nhóm thông tin hoàn chỉnh.

Email vẫn có thể đọc được khi kích thước chữ của `h1`/`h2` thay đổi vì style bị lọc hoặc ứng dụng email dùng kiểu mặc định.

### Ví dụ sai: dùng chữ to giả làm tiêu đề

~~~html
<div style="font-size: 30px; font-weight: bold;">
  Lịch học HTML tháng 3
</div>

<div style="font-size: 22px; font-weight: bold;">
  Thời gian và địa điểm
</div>
~~~

Về thị giác, hai `div` có thể giống tiêu đề. Nhưng chúng **không tự mang role/cấp độ heading**. Một số người đọc bằng trình đọc màn hình sẽ khó nhảy tới từng phần bằng danh sách heading.

Sửa:

~~~html
<h1 style="font-size: 30px; line-height: 1.25;">
  Lịch học HTML tháng 3
</h1>

<h2 style="font-size: 22px; line-height: 1.35;">
  Thời gian và địa điểm
</h2>
~~~

**CSS quyết định ngoại hình, thẻ heading quyết định vai trò.** Dù client email có thể xử lý CSS khác nhau, thông tin ngữ nghĩa trong HTML nguồn vẫn rõ.

### Chọn cấp heading

| Mục đích trong email | Thẻ thường phù hợp | Ví dụ |
| --- | --- | --- |
| Tên nội dung chính của email | `h1` | “Xác nhận đăng ký khóa học HTML” |
| Một phần chính | `h2` | “Thông tin buổi học” |
| Mục con trong phần chính | `h3` | “Cách truy cập phòng học” |
| Một câu mở đầu hoặc chi tiết | `p`, không phải heading | “Bạn đã đăng ký thành công…” |
| Tên sản phẩm/địa chỉ trong một danh sách thông thường | `li` hoặc `p` tùy cấu trúc | “Bài 1: HTML cơ bản” |

Hãy dùng thứ bậc hợp lý: `h1` rồi `h2` cho phần lớn email thông thường; chỉ thêm `h3` khi thực sự có mục con. Không dùng `h4` chỉ vì font nhỏ.

### Một email có cần nhiều `h1`?

HTML không buộc mọi email phải chỉ có đúng một `h1` trong mọi hoàn cảnh, nhưng với một thông điệp có **một mục đích chính**, sử dụng **một tiêu đề chính dễ hiểu** là lựa chọn rõ ràng. Tránh đặt `h1` cho cả logo, tên công ty, slogan và tên email, khiến người nhận không biết tiêu đề nào mô tả thông điệp.

Nếu phần đầu mang tên thương hiệu, có thể dùng văn bản hoặc hình logo có `alt` hợp lý, rồi đặt `h1` cho **chủ đề email cụ thể**.

## 3. Đừng đánh đồng dòng chủ đề email với `h1`

Một email có **Subject** trong phần header của thông điệp (ví dụ “Xác nhận buổi học HTML”) và có thể có `<h1>` trong phần HTML. Đây là **hai lớp khác nhau**:

- **Subject:** xuất hiện trong danh sách thư, cửa sổ đọc và nhiều thông báo của ứng dụng email.
- **`h1`:** xuất hiện trong **nội dung HTML**, tạo điểm bắt đầu ngữ nghĩa cho phần thân thư.

Chúng nên **thống nhất về ý nghĩa**, nhưng không cần lặp lại từng chữ nếu gây dư thừa.

Ví dụ:

~~~text
Subject: Xác nhận buổi học HTML ngày 15/03/2027
~~~

~~~html
<h1>Thông tin tham gia buổi học HTML</h1>
<p>
  Buổi học của bạn đã được xác nhận.
  Dưới đây là thời gian và đường dẫn tham gia.
</p>
~~~

Không cố tạo header Subject bằng `<title>` trong HTML; `<title>` là metadata của tài liệu HTML, **không thay thế MIME/email Subject header**.

### Preview text / preheader

Một số ứng dụng email hiển thị **đoạn xem trước** lấy từ phần đầu nội dung. Các hệ thống gửi email đôi khi thêm văn bản “preheader” để tạo lời giới thiệu ngắn.

~~~text
Subject: Xác nhận buổi học HTML
Preview: Lớp bắt đầu lúc 09:00; xem đường dẫn tham gia trong thư.
~~~

**Preheader không phải một thẻ HTML chuẩn có khả năng hỗ trợ đồng nhất.** Các kỹ thuật ẩn preheader bằng CSS có thể được ứng dụng email xử lý khác nhau và đôi khi vẫn bị screen reader hoặc người đọc không có CSS đọc thấy. Đừng dùng preheader là **nơi duy nhất** chứa thời gian, mã tham gia, thông tin hết hạn hoặc lời cảnh báo quan trọng.

## 4. Đoạn văn: mỗi khối chứa một ý hoàn chỉnh

Email thường được đọc nhanh, trên màn hình hẹp hoặc qua trình đọc màn hình. Một đoạn quá dài làm người đọc khó nhận ra điểm quan trọng. Chia nội dung thành các `p` ngắn, mỗi đoạn có mục đích rõ.

### Không nhồi mọi thông tin vào một paragraph

~~~html
<!-- Khó quét thông tin và dễ mất cấu trúc -->
<p>
  Bạn đã đăng ký thành công. Buổi học bắt đầu lúc 09:00
  ngày 15/03/2027. Vui lòng chuẩn bị máy tính.
  Bạn có thể vào phòng trực tuyến từ 08:50.
  Nếu gặp sự cố hãy liên hệ bộ phận hỗ trợ.
  Hẹn gặp bạn tại lớp học.
</p>
~~~

Viết rõ hơn:

~~~html
<p>
  Bạn đã đăng ký thành công buổi học HTML.
</p>

<p>
  <strong>Thời gian:</strong>
  09:00 ngày 15/03/2027.
  Phòng học mở từ 08:50.
</p>

<p>
  Vui lòng chuẩn bị máy tính và đường truyền Internet.
</p>

<p>
  Nếu không thể truy cập lớp, hãy dùng liên kết hỗ trợ
  ở cuối email.
</p>
~~~

Trong phiên bản sau, **nếu mất màu, font hoặc khoảng cách CSS**, chữ “Thời gian”, con số và hướng dẫn vẫn rõ.

### `strong`/`em` dùng đúng vai trò

~~~html
<p>
  <strong>Lưu ý:</strong>
  Đường dẫn vào phòng học chỉ mở từ 08:50.
</p>
~~~

`strong` thể hiện mức độ quan trọng trong nội dung; `em` nhấn mạnh lời nói. Một số ứng dụng email có thể làm chữ đậm/nghiêng khác dự kiến, nhưng bạn không nên truyền **toàn bộ cảnh báo** chỉ bằng một màu đỏ.

### `<br>` không thay cho đoạn văn hoặc danh sách

~~~html
<!-- Khó duy trì cấu trúc khi thông điệp dài -->
Ngày: 15/03/2027<br>
Giờ: 09:00<br>
Hình thức: Trực tuyến<br>
Đường dẫn: Xem bên dưới<br>
~~~

`br` thích hợp khi **ngắt dòng là một phần của nội dung**, ví dụ địa chỉ được trình bày theo dòng. Với nhóm thông tin riêng, nên cân nhắc `p`, `ul` hoặc một bảng dữ liệu thực sự để các mối quan hệ rõ ràng.

### Không dùng nhiều `<br>` để tạo khoảng cách

~~~html
<!-- Tránh dùng để dàn trang -->
<p>Đã gửi thông báo.</p>
<br><br><br>
<p>Trân trọng.</p>
~~~

Khoảng cách thị giác nên được xử lý bằng CSS hoặc thuộc tính trình bày phù hợp của các ô bảng dàn trang. Dấu ngắt dòng thừa có thể gây khó hiểu khi nội dung bị đọc tuyến tính.

## 5. Danh sách giúp giữ cấu trúc khi layout thay đổi

Nếu nội dung có nhiều mục cùng cấp, dùng `ul`/`li` hoặc `ol`/`li`, thay vì căn bằng dấu gạch ngang và khoảng trắng.

### Danh sách không thứ tự

~~~html
<h2>Bạn cần chuẩn bị</h2>
<ul>
  <li>Máy tính có trình duyệt cập nhật.</li>
  <li>Kết nối Internet ổn định.</li>
  <li>Một tệp HTML để thực hành.</li>
</ul>
~~~

### Danh sách có thứ tự

~~~html
<h2>Cách tham gia buổi học</h2>
<ol>
  <li>Mở đường dẫn lớp học.</li>
  <li>Nhập tên hiển thị.</li>
  <li>Chọn “Tham gia”.</li>
</ol>
~~~

Người đọc hiểu rằng **trình tự có ý nghĩa** trong danh sách thứ hai. Với bản text/plain, giữ đánh số rõ ràng.

### Khi client email xử lý danh sách không đồng nhất

Một số ứng dụng có thể khác nhau về bullet, padding, margin hoặc hỗ trợ CSS cho `ul`/`ol`. Hãy giữ các mục **có văn bản hoàn chỉnh** để chúng vẫn rõ khi dấu bullet hoặc khoảng cách thay đổi.

Không viết các bước chỉ bằng biểu tượng ① ② ③ trong ảnh, vì ảnh có thể bị chặn. Nếu cần tương thích với những client hạn chế list styling, bạn có thể dùng đoạn văn được đánh số tường minh; hãy kiểm thử thực tế thay vì mặc định cách trình bày luôn giống trình duyệt.

## 6. Thứ tự đọc phải được quyết định từ HTML nguồn

Đối với nhiều trình đọc màn hình và cách tuyến tính hóa nội dung, **thứ tự DOM/source** là nền tảng cho thứ tự đọc. CSS có thể thay vị trí trực quan mà không thay thứ tự DOM.

Hãy viết nguồn email theo đúng chuỗi ý nghĩa:

~~~html
<h1>Thông báo lớp học HTML</h1>
<p>Bạn đã đăng ký buổi học.</p>

<h2>Thời gian</h2>
<p>09:00 ngày 15/03/2027.</p>

<h2>Tham gia lớp</h2>
<p>
  <a href="https://learn.example.org/classes/html">
    Xem thông tin tham gia lớp HTML
  </a>
</p>

<h2>Hỗ trợ</h2>
<p>
  Nếu cần trợ giúp,
  <a href="https://learn.example.org/support">
    mở trang hỗ trợ học viên
  </a>.
</p>
~~~

Nguồn này vẫn có nghĩa khi:

- Cửa sổ nhỏ khiến mọi nội dung xuống một cột.
- Màu nền và kích thước chữ bị thay đổi.
- Ảnh/logo bị chặn tải.
- Người dùng đọc từng heading hoặc từng liên kết.
- Ứng dụng chuyển nội dung sang một chế độ đơn giản hóa.

### Không dùng thứ tự vị trí CSS thay cho thứ tự ngữ nghĩa

~~~css
/* Minh họa một kỹ thuật có thể làm lệch thứ tự hình ảnh và đọc */
.cards {
  display: flex;
  flex-direction: row-reverse;
}
~~~

Nếu HTML nguồn có “Bước 1” rồi “Bước 2” nhưng CSS hiển thị “Bước 2” bên trái và “Bước 1” bên phải, người nhìn và người đọc bằng công nghệ hỗ trợ có thể gặp **thứ tự không nhất quán**. Trong email, hỗ trợ flexbox hoặc CSS `order` còn không đồng nhất. Đừng dùng những kỹ thuật ấy để sắp đặt thông tin có trình tự bắt buộc.

**Nguyên tắc:** Nếu bỏ hết CSS mà đọc từ đầu đến cuối, email phải truyền đúng câu chuyện, đúng thứ tự bước, đúng ưu tiên hành động.

## 7. Bảng dàn trang và bảng dữ liệu không giống nhau

HTML email thường dùng `table` để tạo khung dàn trang vì hỗ trợ email-client tương đối quen thuộc. Nhưng **một bảng dùng để căn cột** không phải **bảng chứa quan hệ dữ liệu hàng/cột**.

### Bảng dàn trang (*layout table*)

~~~html
<table role="presentation"
       border="0"
       cellpadding="0"
       cellspacing="0"
       width="100%">
  <tr>
    <td>
      <h1>Thông báo buổi học</h1>
      <p>Xin chào, đây là lịch học đã xác nhận.</p>
    </td>
  </tr>
</table>
~~~

`role="presentation"` (hoặc `role="none"` theo ngữ cảnh ARIA) nhằm yêu cầu công nghệ hỗ trợ **không trình bày bảng bố cục như bảng dữ liệu**. Dù vậy, một số ứng dụng email có thể **loại bỏ hoặc xử lý khác** thuộc tính role. Vì thế, dùng **ít bảng lồng nhau nhất có thể**, và luôn giữ nội dung tuyến tính có nghĩa.

### Bảng dữ liệu (*data table*)

~~~html
<table>
  <caption>Lịch học dự kiến</caption>
  <thead>
    <tr>
      <th scope="col">Ngày</th>
      <th scope="col">Chủ đề</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>15/03/2027</td>
      <td>HTML ngữ nghĩa</td>
    </tr>
    <tr>
      <td>22/03/2027</td>
      <td>Biểu mẫu HTML</td>
    </tr>
  </tbody>
</table>
~~~

Ở đây, quan hệ hàng/cột **có ý nghĩa**. Không đặt `role="presentation"` lên bảng dữ liệu vì nó có thể làm mất thông tin cấu trúc bảng đối với công nghệ hỗ trợ.

### Nếu dữ liệu ít, đoạn văn có thể phù hợp hơn bảng

~~~html
<h2>Thông tin buổi học</h2>
<p><strong>Ngày:</strong> 15/03/2027</p>
<p><strong>Giờ:</strong> 09:00</p>
<p><strong>Hình thức:</strong> Trực tuyến</p>
~~~

Trong email, thông tin chỉ gồm vài trường thường **dễ đọc và ít rủi ro** hơn một bảng phức tạp. Chỉ chọn bảng dữ liệu khi người nhận thực sự cần **so sánh nhiều bản ghi theo cột**.

## 8. Bảng hai cột có thể phá thứ tự đọc như thế nào?

Một bố cục marketing thường đặt hình ở trái và chữ ở phải. Cấu trúc:

~~~html
<table role="presentation">
  <tr>
    <td>
      <img src="https://images.example.org/banner.png"
           alt="Ảnh minh họa khóa học">
    </td>
    <td>
      <h2>Khóa học HTML</h2>
      <p>Học cấu trúc HTML và khả năng tiếp cận.</p>
    </td>
  </tr>
</table>
~~~

Khi đọc tuần tự, nội dung ô đầu thường được đi qua **trước** ô tiếp theo. Trong trường hợp hình chỉ mang tính trang trí, điều này có thể gây “ảnh minh họa” xuất hiện trước tiêu đề. Nếu layout responsive xếp thành một cột, **ảnh có thể nằm trước mọi câu mở đầu**.

### Sắp theo thứ tự ý nghĩa trước

~~~html
<table role="presentation"
       border="0" cellspacing="0" cellpadding="0">
  <tr>
    <td>
      <h2>Khóa học HTML</h2>
      <p>
        Học cấu trúc tài liệu và cách trình duyệt tạo DOM.
      </p>
    </td>
    <td>
      <img src="https://images.example.org/banner.png"
           alt=""
           width="240"
           height="160">
    </td>
  </tr>
</table>
~~~

Tiêu đề và nội dung chính đứng trước; ảnh trang trí có `alt=""` để tránh thêm tiếng ồn khi đọc. Khi thành một cột, thứ tự **chữ → ảnh** vẫn hợp lý. Nếu ảnh thực sự mang thông tin riêng, hãy cung cấp `alt` có nghĩa theo ngữ cảnh hoặc mô tả văn bản cạnh ảnh.

### Đừng đảo cột chỉ vì muốn hình trái/chữ phải

Một thiết kế có thể muốn:

- Desktop: hình bên trái, lời giải thích bên phải.
- Mobile: lời giải thích ở trên, hình ở dưới.

Nếu đạt việc đó bằng CSS `direction: rtl`, `flex-direction: row-reverse` hoặc sắp lại ô bằng những kỹ thuật email không được hỗ trợ thống nhất, **thứ tự đọc có thể không khớp thứ tự thị giác**. Với thông tin quan trọng, nên **ưu tiên bố cục một cột** hoặc thiết kế hai cột có thứ tự nguồn chấp nhận được ở cả hai dạng.

### Khi hai cột là hai lựa chọn ngang hàng

Hai thẻ “Bài cơ bản” và “Bài nâng cao” có thể được đọc lần lượt, nhưng trong mỗi thẻ nên giữ đầy đủ chuỗi:

~~~text
Tên bài → Mô tả → Liên kết hành động
~~~

Tránh cấu trúc “toàn bộ tiêu đề ở hàng 1, toàn bộ mô tả ở hàng 2, toàn bộ nút ở hàng 3”, vì người dùng đọc tuyến tính có thể nghe:

~~~text
Tiêu đề A → Tiêu đề B → Mô tả A → Mô tả B → Nút A → Nút B
~~~

Thay vào đó, đặt **nội dung của từng thẻ chung một ô/cụm** rồi mới tới thẻ kế tiếp.

## 9. Responsive email: thiết kế ưu tiên một cột trước

Với một email xác nhận, thông báo quan trọng hoặc hướng dẫn thao tác, **một cột** thường giúp giữ thứ tự đọc dễ nhất. Khung nội dung có thể có độ rộng tối đa trên desktop nhưng phải co lại để dùng được ở mobile.

### Khung dàn trang cơ bản

~~~html
<table role="presentation"
       width="100%"
       border="0"
       cellspacing="0"
       cellpadding="0"
       style="border-collapse: collapse; width: 100%;">
  <tr>
    <td align="center"
        style="padding: 20px 12px;">
      <table role="presentation"
             width="100%"
             border="0"
             cellpadding="0"
             cellspacing="0"
             style="width: 100%; max-width: 600px; border-collapse: collapse;">
        <tr>
          <td style="padding: 24px; text-align: left;">
            <h1 style="margin: 0 0 16px; font-size: 28px;">
              Xác nhận lịch học
            </h1>
            <p style="margin: 0 0 16px; font-size: 16px; line-height: 1.5;">
              Buổi học của bạn sẽ bắt đầu lúc 09:00.
            </p>
            <p style="margin: 0; font-size: 16px; line-height: 1.5;">
              Mở liên kết bên dưới để xem thông tin tham gia.
            </p>
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
~~~

Lợi ích:

- **Thứ tự nguồn** là tiêu đề → đoạn giới thiệu → thông tin hành động.
- Bảng ngoài chỉ làm khung, đánh dấu `role="presentation"`.
- Bảng trong có độ rộng linh hoạt và một cột nội dung.
- Văn bản vẫn đọc được nếu kích thước, padding và màu được client thay đổi.
- Không cần JavaScript, Flexbox, Grid hay CSS `order` để có thứ tự đúng.

**Giới hạn:** Một số ứng dụng email cũ, nhất là vài phiên bản Outlook desktop, có thể xử lý `max-width` hoặc CSS responsive khác với browser hiện đại. Khi hỗ trợ những client đó, nhóm sản phẩm có thể cần thêm quy tắc/conditional markup tương thích và kiểm thử thực tế. **Không nên coi ví dụ này là mẫu “pixel perfect” cho mọi ứng dụng.**

### Media query chỉ là phần cải tiến

~~~html
<style>
  @media screen and (max-width: 600px) {
    .email-padding {
      padding: 16px !important;
    }
  }
</style>
~~~

Nếu client hỗ trợ media query, có thể tinh chỉnh padding ở mobile. Nhưng nếu nó **bỏ qua `@media`**, nội dung phải vẫn nằm đúng thứ tự và không mất bước quan trọng.

Tránh tạo bố cục mà desktop chỉ đọc được khi `@media` bật hay mobile chỉ đọc được khi `display:none` áp dụng cho một bản sao: **nội dung nền tảng cần đứng độc lập**.

## 10. Thứ tự đọc trong một bố cục nhiều “thẻ” nội dung

Giả sử email giới thiệu hai bài học. Một bảng có hai cột có thể được tạo bằng cách mỗi thẻ là một **ô nội dung tự chứa**:

~~~html
<table role="presentation"
       width="100%"
       border="0"
       cellpadding="0"
       cellspacing="0">
  <tr>
    <td valign="top"
        width="50%"
        style="padding: 8px;">
      <h2>Bài 1: HTML cơ bản</h2>
      <p>Học thẻ mở, thẻ đóng và cấu trúc trang.</p>
      <p>
        <a href="https://learn.example.org/html/co-ban">
          Đọc bài HTML cơ bản
        </a>
      </p>
    </td>
    <td valign="top"
        width="50%"
        style="padding: 8px;">
      <h2>Bài 2: Bảng HTML</h2>
      <p>Học cách biểu diễn dữ liệu theo hàng và cột.</p>
      <p>
        <a href="https://learn.example.org/html/bang">
          Đọc bài Bảng HTML
        </a>
      </p>
    </td>
  </tr>
</table>
~~~

Với thứ tự DOM thông thường, nội dung ô A được đọc **trọn phần** rồi đến nội dung ô B: tên → mô tả → liên kết của A, rồi tên → mô tả → liên kết của B. Điều này thường tốt hơn việc trải tiêu đề của hai thẻ trên cùng một hàng và phần mô tả trên hàng khác.

**Dù vậy, cách bảng bị tuyến tính hóa và cách một ứng dụng email truyền semantics cho screen reader có thể khác nhau.** `role="presentation"` là yêu cầu bỏ ngữ nghĩa bảng layout, không phải phép bảo đảm tuyệt đối trong mọi email client.

### Nếu thứ tự A rồi B bắt buộc, hãy kiểm thử trạng thái xếp dọc

Khi hai ô co lại hoặc buộc thành hai hàng:

~~~text
[Bài 1: tên]
[Bài 1: mô tả]
[Bài 1: liên kết]

[Bài 2: tên]
[Bài 2: mô tả]
[Bài 2: liên kết]
~~~

Đây là thứ tự hợp lý và **cùng ý nghĩa với bản hai cột**.

Nếu mobile email client không hỗ trợ cách xếp cột như dự định và vẫn để hai cột rất hẹp, nội dung có thể bị cắt hoặc buộc người dùng cuộn ngang. Với email nghiệp vụ, **chuyển về một cột ngay từ nguồn** thường an toàn hơn thiết kế chỉ đẹp trên desktop.

### Không đặt số bước phụ thuộc vị trí

Đừng viết:

~~~text
Hãy chọn tùy chọn bên trái trước,
sau đó nhấn nút ở cột bên phải.
~~~

Trên màn hình hẹp, “trái/phải” có thể không tồn tại. Nên dùng tên hoặc trình tự:

~~~text
Đầu tiên, đọc “Bài HTML cơ bản”.
Sau đó, mở liên kết “Bài Bảng HTML”.
~~~

## 11. Liên kết phải có ý nghĩa khi đọc tách khỏi đoạn

Người đọc bằng công nghệ hỗ trợ có thể duyệt **danh sách các liên kết** độc lập với đoạn văn xung quanh. Vì vậy, văn bản `<a>` nên mô tả **đích đến hoặc hành động**.

### Liên kết khó hiểu

~~~html
<p>
  Để xem lịch học và hướng dẫn tham gia,
  <a href="https://learn.example.org/schedule">bấm vào đây</a>.
</p>
~~~

Khi tách riêng, “bấm vào đây” không cho biết sẽ tới đâu.

### Liên kết rõ mục đích

~~~html
<p>
  <a href="https://learn.example.org/schedule">
    Xem lịch học và hướng dẫn tham gia
  </a>.
</p>
~~~

Đây là liên kết tự giải thích ngay cả khi được đọc riêng.

### Hai liên kết có mục đích khác nhau, đừng đặt cùng tên

~~~html
<!-- Tránh hai liên kết cùng tên chung chung -->
<a href="https://learn.example.org/html">Xem thêm</a>
<a href="https://learn.example.org/css">Xem thêm</a>
~~~

Sửa:

~~~html
<a href="https://learn.example.org/html">
  Xem nội dung khóa HTML
</a>

<a href="https://learn.example.org/css">
  Xem nội dung khóa CSS
</a>
~~~

### Nút hành động trong email thường là liên kết

Email client thường không cho phép các chức năng JavaScript tùy chỉnh. Một CTA (lời kêu gọi hành động) dẫn tới trang web nên dùng **`<a href>`**, không phải `<div onclick>` hoặc `button` chỉ kích hoạt bằng JS.

~~~html
<p>
  <a href="https://learn.example.org/classes/html"
     style="display: inline-block;
            padding: 14px 20px;
            background-color: #173f73;
            color: #ffffff;
            text-decoration: none;
            font-size: 16px;
            font-weight: bold;">
    Xem thông tin tham gia buổi học HTML
  </a>
</p>
~~~

Nếu CSS bị loại bỏ, phần tử vẫn là **liên kết với tên rõ**. Nếu ứng dụng email không hỗ trợ padding hoặc background của CTA, người dùng vẫn có đường dẫn thao tác.

### Đừng dựa vào màu để nhận biết link

~~~html
<!-- Dễ khó nhận ra nếu chỉ khác màu -->
<a href="https://learn.example.org/support"
   style="color: blue; text-decoration: none;">
  Hỗ trợ
</a>
~~~

Khi dark mode hoặc client đổi màu, link có thể trông như văn bản thường. Hãy cân nhắc **gạch chân liên kết văn bản** và đảm bảo có sự phân biệt thị giác không chỉ dựa vào màu; CTA dạng khối cũng cần nhãn rõ và trạng thái tương tác dễ nhận biết trong client hỗ trợ bàn phím.

### Đường dẫn dài và văn bản thuần

Trong bản HTML, liên kết có thể dùng tên thay vì in URL dài. Trong phần **text/plain**, cần cung cấp **URL đầy đủ**, hoặc cách truy cập không phụ thuộc HTML:

~~~text
Xem lịch học và hướng dẫn tham gia:
https://learn.example.org/schedule
~~~

## 12. Ảnh có thể bị chặn: chữ quan trọng phải nằm ngoài ảnh

Nhiều ứng dụng email có thể chặn tải ảnh từ xa, tải qua proxy hoặc cho người nhận tùy chọn có hiển thị ảnh hay không. Một email chỉ có **ảnh chứa tất cả nội dung** là thiết kế rất dễ mất thông tin.

### Mẫu không bền vững

~~~html
<img src="https://images.example.org/invitation.png"
     alt="Thư mời tham gia">
~~~

Nếu ảnh chứa cả ngày học, nút đăng ký, điều kiện tham gia và số điện thoại, alt “Thư mời tham gia” **không truyền đủ dữ liệu**. Khi ảnh lỗi, người dùng gần như không có thông tin.

### Tách thông tin cốt lõi khỏi ảnh

~~~html
<h1>Mời bạn tham gia buổi học HTML</h1>

<p>
  Buổi học bắt đầu lúc 09:00 ngày 15/03/2027.
  Nội dung gồm cấu trúc HTML và khả năng tiếp cận.
</p>

<img src="https://images.example.org/html-banner.png"
     width="600"
     height="260"
     alt="">

<p>
  <a href="https://learn.example.org/register">
    Đăng ký tham gia buổi học HTML
  </a>
</p>
~~~

Ở đây banner chỉ trang trí nên `alt=""` có thể phù hợp. Ngày giờ, chủ đề và liên kết đều là **văn bản HTML thật**.

### Với ảnh mang thông tin riêng, viết alt theo ngữ cảnh

~~~html
<figure>
  <img src="https://images.example.org/course-path.png"
       alt="Lộ trình gồm ba bước: HTML cơ bản, bảng và biểu mẫu, rồi khả năng tiếp cận."
       width="600"
       height="320">
  <figcaption>Lộ trình học HTML.</figcaption>
</figure>
~~~

Hỗ trợ cho `figure`/`figcaption` và cách chúng được ứng dụng email giữ lại có thể khác nhau; nếu đây là nội dung quan trọng, cân nhắc **đưa chuỗi bước bằng văn bản ngoài hình**.

### Ảnh logo

~~~html
<img src="https://images.example.org/academy-logo.png"
     alt="Học viện HTML"
     width="160"
     height="48">
~~~

Nếu logo truyền tên đơn vị gửi thì alt có thể là **tên thương hiệu**, thay vì “logo màu xanh”. Nếu chữ “Học viện HTML” đã xuất hiện ngay cạnh và lặp hoàn toàn, cân nhắc ảnh trang trí với `alt=""` để tránh đọc trùng. Luôn xét **ngữ cảnh thực**, không dùng một quy tắc alt cố định cho tất cả ảnh.

### Kích thước và ảnh co giãn

~~~html
<img src="https://images.example.org/overview.png"
     alt="Sơ đồ tổng quan khóa học"
     width="560"
     height="280"
     style="display: block;
            width: 100%;
            max-width: 560px;
            height: auto;">
~~~

`width`/`height` cho biết tỷ lệ gốc; CSS co giãn là phần trình bày. Một số email client xử lý kiểu ảnh khác nhau, nên cần kiểm tra ảnh không vượt cột, không bị bóp méo và **alt vẫn có ích** khi ảnh bị chặn.

### Ảnh nền và chữ chèn lên ảnh

Nếu một đoạn văn chỉ được đặt **trên background image**, email client bỏ background có thể khiến chữ mất tương phản hoặc biến mất trong thiết kế. Đưa thông điệp quan trọng vào cấu trúc HTML có nền màu dự phòng, không dựa vào sự hiện diện của hình nền để tạo tương phản.

## 13. Dark mode, màu sắc và độ tương phản

Ứng dụng email có thể áp dụng chế độ tối theo những cách khác nhau: giữ nguyên màu, đảo một phần màu, chỉnh nền/chữ hoặc thay đổi màu của link. **Không có cách CSS bảo đảm kết quả giống nhau trong mọi client**.

### Thông điệp không được phụ thuộc màu

~~~html
<!-- Không đủ nếu chỉ có màu đỏ để nói "cảnh báo" -->
<p style="color: red;">
  Đường dẫn lớp học sẽ đóng sau 10:00.
</p>
~~~

Tốt hơn:

~~~html
<p style="color: #242424; font-size: 16px;">
  <strong>Lưu ý quan trọng:</strong>
  Đường dẫn lớp học sẽ đóng sau 10:00.
</p>
~~~

Ngay cả khi ứng dụng email thay màu, cụm “Lưu ý quan trọng” vẫn truyền ý nghĩa.

### Contrast cần được kiểm tra ở nhiều chế độ

- Chữ thường cần tương phản đủ với nền để đọc tốt.
- Không dùng chữ xám rất nhạt trên nền trắng chỉ để trông “tinh tế”.
- Nếu màu nền CTA bị mất, chữ CTA vẫn cần đọc được như liên kết.
- Link nên có dấu hiệu nhận diện ngoài màu khi nằm trong văn bản.
- Kiểm tra trong chế độ sáng/tối, email có ảnh bị chặn và độ phóng to lớn.

Tham chiếu WCAG thường dùng là **tối thiểu 4,5:1 cho chữ thường** và **3:1 cho chữ lớn theo định nghĩa WCAG**, trừ những trường hợp ngoại lệ của tiêu chí. Tuy nhiên, chỉ đạt tỉ lệ trên bản thiết kế gốc **không bảo đảm** tương phản sau khi email client tự đổi màu. Cần thử với các client thực tế.

### Đừng dùng màu để đánh dấu hoàn thành bước

Nếu ba bước được hiển thị xanh/vàng/xám, hãy thêm từ ngữ:

~~~html
<p><strong>Hoàn thành:</strong> Bước 1 — Đăng ký.</p>
<p><strong>Đang thực hiện:</strong> Bước 2 — Xác minh email.</p>
<p><strong>Chưa bắt đầu:</strong> Bước 3 — Tham gia lớp.</p>
~~~

Ý nghĩa **tồn tại độc lập** với màu và biểu tượng.

## 14. Kích thước chữ, phóng to và dòng văn bản

Một email có thể được đọc trên màn hình rất hẹp, khi người dùng tăng cỡ chữ, hoặc khi client thay font. Cấu trúc tốt cần **chịu được văn bản dài hơn dự kiến**.

### Tránh kích thước và chiều cao cố định cho đoạn văn

~~~html
<!-- Rủi ro cắt nội dung nếu chữ tăng kích thước -->
<td style="height: 36px; overflow: hidden;">
  Hướng dẫn tham gia buổi học HTML
</td>
~~~

Một hàng có chiều cao cố định hoặc vùng `overflow:hidden` có thể cắt chữ khi font lớn hoặc bản dịch dài. Ưu tiên padding và chiều cao theo nội dung:

~~~html
<td style="padding: 16px;
           font-size: 16px;
           line-height: 1.5;">
  Hướng dẫn tham gia buổi học HTML
</td>
~~~

### Độ rộng dòng và khoảng cách

Trong email một cột, khung rộng khoảng 560–640 px thường là **một điểm bắt đầu thực dụng** cho màn hình lớn, không phải tiêu chuẩn bắt buộc. Trên màn hình hẹp, khung phải co được và đoạn văn không đòi cuộn ngang.

Sử dụng `line-height` đủ thoáng, đoạn ngắn và heading có khoảng cách hợp lý. Nhưng không nên dựa vào **margin CSS** làm cơ chế duy nhất để phân chia các ý; ranh giới `p`, `h2`, `ul` trong HTML vẫn cần đúng.

### Font dự phòng

~~~html
<p style="font-family: Arial, Helvetica, sans-serif;
          font-size: 16px;
          line-height: 1.5;">
  Hãy kiểm tra lịch học trước khi tham gia.
</p>
~~~

Font web bên ngoài có thể không tải trong email. Dùng nhóm font dự phòng phổ biến; chữ Unicode tiếng Việt cần mã hóa đúng, không nên biến cả đoạn thành ảnh chỉ để giữ font đặc biệt.

### Màn hình hẹp và từ/URL dài

Một URL quá dài trong nội dung có thể gây tràn ngang. Trong bản HTML, dùng **tên liên kết rõ** thay vì hiển thị toàn bộ token URL. Ở text/plain, vẫn cần URL thật nhưng hệ thống gửi có thể quấn dòng phù hợp; tránh nhét thông tin xác thực hoặc dữ liệu riêng tư trong URL.

## 15. Nội dung ẩn, preheader và nguy cơ đọc lặp

Trong email, một số mẫu dùng nội dung **ẩn trên desktop nhưng hiện trên mobile**, hoặc ngược lại. Đây là khu vực có nhiều rủi ro về thứ tự đọc và khả năng tiếp cận vì:

- Một số email client **bỏ qua hoặc ghi đè `display:none`**.
- Một số client xử lý CSS trong `<head>` và inline CSS khác nhau.
- Các ứng dụng có thể **loại bỏ một số thuộc tính ARIA**, khiến hai khối trùng nhau cùng được công bố.
- Nội dung ẩn bằng `opacity:0` hoặc đặt ngoài màn hình có thể **vẫn xuất hiện trong cây khả năng tiếp cận**.
- Khi người dùng phóng to, những khối được định vị bằng pixel có thể chồng lên nhau.

### Tránh tạo hai bản nội dung như một giải pháp responsive

~~~html
<!-- Thiết kế rủi ro: hai phiên bản đều chứa nội dung quan trọng -->
<div class="desktop-only">
  <h2>Hướng dẫn vào lớp</h2>
  <p>Chọn nút Tham gia bên phải.</p>
</div>

<div class="mobile-only">
  <h2>Hướng dẫn vào lớp</h2>
  <p>Chọn nút Tham gia bên dưới.</p>
</div>
~~~

Nếu quy tắc `desktop-only`/`mobile-only` không được hỗ trợ hoặc bị lọc, cả hai khối có thể xuất hiện. Trình đọc màn hình có thể nghe cùng heading hai lần; thông điệp “bên phải/bên dưới” cũng phụ thuộc layout.

Thay bằng **một câu không phụ thuộc vị trí**:

~~~html
<h2>Hướng dẫn vào lớp</h2>
<p>
  Mở liên kết “Tham gia buổi học HTML” trong email này
  để truy cập lớp học.
</p>
~~~

### Preheader bị ẩn không có nghĩa screen reader luôn bỏ qua

Một kỹ thuật phổ biến dùng đoạn văn preheader được ẩn thị giác bằng CSS:

~~~html
<div style="display: none;
            max-height: 0;
            overflow: hidden;">
  Buổi học bắt đầu lúc 09:00; xem hướng dẫn trong thư.
</div>
~~~

**Không coi đây là hành vi bảo đảm:** email client có thể thay đổi, bỏ qua hoặc xử lý khác CSS. Nội dung có thể bị nhìn thấy/đọc thấy trong một số môi trường hoặc ảnh hưởng đến preview text theo cách không mong muốn.

Nếu dùng preheader, hãy viết nó như **một câu bổ sung ngắn, không chứa thông tin độc quyền**, không lặp lại một đoạn dài. Phần thân email phải truyền đủ thời gian, ngày và đường dẫn quan trọng.

### `aria-hidden` không cứu được bố cục trùng nội dung

Đừng dựa vào:

~~~html
<div aria-hidden="true">
  <a href="https://learn.example.org/classes/html">
    Tham gia lớp học
  </a>
</div>
~~~

để “ẩn bản sao trên mobile” trong khi link vẫn có thể nhận focus. `aria-hidden="true"` có thể ẩn nội dung khỏi trợ năng mà **không chặn keyboard focus**; trong email, hỗ trợ ARIA còn biến đổi theo client. Giải pháp tốt nhất thường là **không tạo hai bản chức năng**.

### Khi cần lặp lời kêu gọi hành động

Một email dài có thể có cùng CTA ở đầu và cuối để thuận tiện cho người đọc. Khi đó:

- Cả hai liên kết nên có tên rõ và cùng đích, nếu cùng mục đích.
- Không đặt những liên kết này giữa các bước theo cách làm người đọc hiểu hành động đã thay đổi.
- Đừng lặp lại quá nhiều, khiến danh sách liên kết dài và khó điều hướng.
- Không cần ẩn một CTA khỏi trợ năng chỉ vì hai CTA cùng đích; hãy xem việc lặp đó có thực sự giúp người đọc không.

## 16. Heading, paragraph và table khi được đọc bằng trình đọc màn hình

Để tổ chức email có thể điều hướng được:

1. Có tiêu đề chính `h1` mô tả mục đích thư.
2. Dùng `h2` cho các phần lớn, `h3` chỉ khi có mục con.
3. Nội dung sau heading phải **thuộc đúng phần đó về mặt thứ tự nguồn**.
4. Tránh để đoạn kết luận, liên kết hỗ trợ hay chi tiết quan trọng nằm trước heading của chính nó chỉ vì CSS đặt đúng chỗ thị giác.
5. Bảng dàn trang dùng `role="presentation"` để giảm nhiễu khi được client giữ lại.
6. Bảng dữ liệu giữ `th`/`caption` khi phù hợp, không bỏ ngữ nghĩa để đẹp hơn.
7. Tên link, alt, nhãn và chữ quan trọng phải truyền đủ nghĩa khi tách khỏi bố cục.

### Một mô phỏng tuyến tính hóa

Email trên màn hình rộng:

~~~text
┌───────────────────────────────────────────────┐
│                 XÁC NHẬN LỊCH HỌC             │
├────────────────────────┬──────────────────────┤
│  Thời gian             │  Chuẩn bị            │
│  09:00 ngày 15/03      │  Máy tính, Internet  │
├────────────────────────┴──────────────────────┤
│          Xem thông tin tham gia lớp           │
└───────────────────────────────────────────────┘
~~~

Nếu đọc tuyến tính theo ô, muốn thứ tự:

~~~text
Xác nhận lịch học
→ Thời gian
→ 09:00 ngày 15/03
→ Chuẩn bị
→ Máy tính, Internet
→ Xem thông tin tham gia lớp
~~~

Đây là trình tự rõ. Nếu tác giả đưa “09:00” vào ảnh trang trí rồi để source chỉ có “Thời gian → Chuẩn bị”, người dùng khi ảnh lỗi sẽ **không nghe được giờ**.

### Vì sao không chỉ dựa vào `tabindex` để sửa thứ tự?

`tabindex` (khi được client giữ lại) liên quan đến **thứ tự focus**, không tái cấu trúc thứ tự DOM hoặc thứ tự đọc nội dung tĩnh. Việc đặt giá trị `tabindex` dương để ép đi theo layout có thể tạo kết quả khó dự đoán và còn ít đáng tin trong email.

Ưu tiên **thứ tự HTML nguồn đúng** và sử dụng phần tử native; không cố sửa một cây HTML sai bằng chỉ số Tab.

### ARIA trong HTML email cần thận trọng

Một số thuộc tính như `role="presentation"` trên bảng layout được dùng rộng rãi trong email có ý thức về trợ năng. Nhưng ứng dụng email có thể xử lý/sanitization khác nhau; đừng xây cả hệ thống accordion, tabs, dialogs bằng ARIA/JavaScript trong email rồi trông chờ hành vi như web app.

Khi cần thao tác phức tạp, viết **một liên kết có tên rõ** dẫn tới trang web được thiết kế đầy đủ cho tương tác.

## 17. Những thành phần quan trọng nên nằm trong đoạn văn thật

Để không mất nghĩa khi kiểu dáng đổi, nên tách rõ các nhóm dữ liệu:

| Thông tin | Cách biểu diễn ít phụ thuộc CSS |
| --- | --- |
| Ngày, giờ, múi giờ | Một đoạn `p` có nhãn “Thời gian” và ghi rõ múi giờ nếu người nhận ở nhiều khu vực. |
| Tên sự kiện | `h1` hoặc `h2` thích hợp, không chỉ nằm trong ảnh banner. |
| Địa điểm hoặc URL lớp học | `p` kèm liên kết có tên rõ. |
| Hạn cuối | `p` ghi ngày/thời điểm cụ thể, không chỉ màu cảnh báo/đếm ngược bằng ảnh. |
| Danh sách cần chuẩn bị | `ul`/`li` hoặc `ol`/`li` theo ngữ nghĩa. |
| Hướng dẫn theo bước | Danh sách có thứ tự và động từ rõ ràng. |
| Cảnh báo | Câu bắt đầu “Lưu ý”, “Quan trọng” hoặc tương tự; không phụ thuộc màu. |
| Đường hỗ trợ | Liên kết “Liên hệ bộ phận hỗ trợ” với `href` phù hợp. |
| Tên thương hiệu | Văn bản hoặc logo có `alt` hợp lý, không chỉ một ảnh không alt. |
| Thông tin pháp lý cần thiết | Đoạn văn thật, dễ đọc khi CSS không tải. |

### Nêu ngày giờ đủ rõ

~~~html
<p>
  <strong>Thời gian:</strong>
  09:00–10:30, ngày 15/03/2027
  (giờ Việt Nam, UTC+7).
</p>
~~~

Khi người nhận ở nhiều múi giờ, chỉ viết “9 giờ sáng mai” có thể gây hiểu lầm. Mẫu có ngày, giờ và múi giờ cụ thể **tự đủ nghĩa** dù email được đọc lại nhiều ngày sau.

### Đừng dùng CSS để thêm thông tin cốt lõi

~~~css
/* Rủi ro: người đọc không có CSS mất chữ BẮT BUỘC */
.required::after {
  content: " (bắt buộc)";
}
~~~

Thay bằng:

~~~html
<p>
  <strong>Chuẩn bị bắt buộc:</strong>
  Máy tính có trình duyệt và kết nối Internet.
</p>
~~~

CSS pseudo-element, icon font hoặc màu chỉ dùng để **nhấn mạnh lại thông tin đã có**, không phải nơi giữ dữ liệu duy nhất.

## 18. Bản văn bản thuần `text/plain`: phần dự phòng không chỉ cho một client hiếm gặp

Email được gửi qua hệ thống thư điện tử có thể bao gồm **nhiều phần MIME** biểu diễn cùng một thông điệp. Cách phổ biến là `multipart/alternative` với:

1. Một phiên bản **`text/plain`**.
2. Một phiên bản **`text/html`**.

Ứng dụng email chọn phiên bản phù hợp với khả năng/cài đặt và người dùng có thể ưu tiên chế độ xem văn bản. **Đừng nhét bản plain text vào một `<pre>` trong HTML rồi cho rằng đã tạo phần MIME `text/plain`.** Hai phần này được đóng gói ở **tầng gửi email**, không phải bằng cách thêm thẻ vào body.

### HTML cùng nội dung

~~~html
<h1>Xác nhận buổi học HTML</h1>
<p>Buổi học của bạn đã được xác nhận.</p>

<h2>Thời gian</h2>
<p>09:00 ngày 15/03/2027 (giờ Việt Nam, UTC+7).</p>

<h2>Tham gia</h2>
<p>
  <a href="https://learn.example.org/classes/html">
    Xem thông tin tham gia lớp HTML
  </a>
</p>
~~~

### Phiên bản text/plain tương đương

~~~text
XÁC NHẬN BUỔI HỌC HTML

Buổi học của bạn đã được xác nhận.

THỜI GIAN
09:00 ngày 15/03/2027 (giờ Việt Nam, UTC+7).

THAM GIA
Xem thông tin tham gia lớp HTML:
https://learn.example.org/classes/html
~~~

Nội dung và thứ tự là **tương đương**, không mất giờ, link, hướng dẫn hay điều kiện quan trọng.

### Chuyển đổi HTML sang plain text không luôn cho kết quả tốt

Một công cụ chuyển HTML có thể:

- Loại link nhưng không giữ URL trong `href`.
- Bỏ `alt` hoặc thay bằng URL ảnh khó hiểu.
- Gom nội dung hai cột thành một chuỗi lẫn lộn.
- Mất tiêu đề và danh sách đánh số.
- Giữ quá nhiều khoảng trắng hoặc ký tự điều khiển.

Vì vậy, khi gửi email quan trọng, **kiểm tra bản text/plain thực mà hệ thống phát ra**, không chỉ kiểm tra HTML preview.

### Khi HTML thay đổi, bản text/plain cũng phải thay

Nếu đổi ngày học hoặc URL phòng học trong HTML, cần đồng bộ thay đổi tương ứng vào `text/plain`. Một email với HTML nói “09:00” còn plain text nói “10:00” là lỗi nội dung, không phải lỗi trình bày.

### Mẫu MIME ở mức khái niệm

~~~text
Message:
  Subject: Xác nhận buổi học HTML
  Content-Type: multipart/alternative

  Part 1:
    Content-Type: text/plain; charset=UTF-8
    [Nội dung văn bản thuần]

  Part 2:
    Content-Type: text/html; charset=UTF-8
    [Nội dung HTML tương đương]
~~~

Đây là **sơ đồ**, không phải một email MIME có thể gửi nguyên văn. Trong sản phẩm thật, nên để thư viện/dịch vụ gửi email tạo boundary, content transfer encoding và các header cần thiết theo chuẩn, thay vì tự ghép chuỗi thủ công.

## 19. Mã hóa tiếng Việt và ngôn ngữ của nội dung

Email tiếng Việt có dấu cần được gửi với **mã hóa ký tự đúng**. Trong phần HTML có thể khai báo:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Xác nhận buổi học HTML</title>
  </head>
  <body>
    <h1>Thời gian học đã được xác nhận</h1>
  </body>
</html>
~~~

Ở tầng MIME, phần HTML và plain text cũng cần **charset phù hợp**, thường là UTF-8, cùng cơ chế transfer encoding được dịch vụ gửi xử lý.

### `lang="vi"` có ý nghĩa gì?

Khai báo ngôn ngữ trong HTML có thể giúp trình duyệt/trình đọc màn hình dùng đúng thông tin ngôn ngữ, phát âm và các hành vi liên quan. Tuy nhiên, **không nên khẳng định mọi ứng dụng email giữ lại hoặc áp dụng `lang` giống nhau**.

Khi có một cụm tiếng Anh xen trong nội dung, nếu môi trường hỗ trợ, bạn có thể đánh dấu:

~~~html
<p>
  Bài tiếp theo nói về
  <span lang="en">Document Object Model</span>
  và khả năng tiếp cận.
</p>
~~~

Nhưng đừng đánh đổi văn bản dễ đọc chỉ để thêm markup phức tạp mà email client có thể loại bỏ.

### Không biến tiếng Việt thành ảnh vì lỗi font

Nếu font web riêng không tải, hãy dùng các font dự phòng hỗ trợ Unicode tiếng Việt. **Văn bản HTML là lựa chọn ưu tiên** để người nhận có thể chọn, sao chép, phóng to và sử dụng công nghệ hỗ trợ.

## 20. Các mẫu tương tác không nên phụ thuộc vào email client

Để thông điệp còn hiểu được khi cách hiển thị đổi, hãy hạn chế những tương tác chỉ hoạt động trong một số client:

- Nội dung chính chỉ hiện khi hover vào một ảnh.
- Tab/accordion dựng bằng selector CSS phức tạp, không có bản nội dung luôn đọc được.
- Nút phụ thuộc JavaScript `onclick` để hiển thị bước tiếp theo.
- Form nhập liệu có logic gửi bằng JS ngay trong email.
- Carousel hoặc animation làm nội dung quan trọng lần lượt xuất hiện nhưng không có văn bản dự phòng.
- Lời kêu gọi hành động chỉ tồn tại dưới dạng một ảnh dùng image-map với tên/alt không rõ.

### Thay bằng liên kết tới trang tương tác thật

~~~html
<h2>Hoàn tất đăng ký</h2>
<p>
  Vui lòng mở trang đăng ký để chọn lịch học phù hợp.
</p>
<p>
  <a href="https://learn.example.org/registration">
    Mở trang chọn lịch học
  </a>
</p>
~~~

Một trang web đầy đủ có thể dùng form native, validation, thông báo lỗi đúng và giao tiếp với máy chủ. Email giữ vai trò **truyền thông tin và dẫn người dùng tới nhiệm vụ**, không cần mô phỏng cả ứng dụng.

### Liên kết phải được kiểm tra

- `href` trỏ tới đúng giao diện/đường dẫn.
- Văn bản liên kết cho biết mục đích, không quá chung chung.
- Nếu yêu cầu đăng nhập, email nói rõ người nhận có thể cần đăng nhập.
- Không đưa thông tin bí mật cố định vào URL được gửi rộng rãi.
- Khi người dùng cần trợ giúp, có đường hỗ trợ bằng văn bản rõ.
- Không dùng chỉ màu/biểu tượng để phân biệt CTA thật với quảng cáo.

## 21. Thứ tự đọc của chân trang và thông tin phụ

Chân trang email thường gồm:

- Tên đơn vị gửi.
- Cách liên hệ hỗ trợ.
- Lý do nhận email khi phù hợp.
- Thông tin quản lý thông báo hoặc hủy nhận nếu loại email yêu cầu.
- Nội dung pháp lý cần thiết.

Trong HTML, đặt chân trang **sau nội dung và hành động chính**:

~~~html
<h2>Cần trợ giúp?</h2>
<p>
  <a href="https://learn.example.org/support">
    Liên hệ bộ phận hỗ trợ học viên
  </a>.
</p>

<p>
  Bạn nhận email này vì đã đăng ký một buổi học.
</p>
~~~

Khi CSS bị bỏ, người nhận vẫn biết **vì sao có email** và phải liên hệ ai.

### Không đưa thông tin quan trọng vào chữ cực nhỏ

Nếu thời hạn hủy đăng ký, phí hoặc điều kiện tham gia ảnh hưởng quyết định của người dùng, không đặt chúng chỉ trong đoạn màu xám rất nhạt với font 10 px. Nội dung quan trọng cần được thấy và đọc được với kích cỡ/độ tương phản phù hợp.

### Không lạm dụng footer như nơi đổ mọi liên kết

Một danh sách quá nhiều link không phân nhóm có thể gây mệt mỏi khi screen reader đọc. Nhóm theo ý nghĩa và chỉ giữ những liên kết thiết thực với email. Đừng thêm link “Xem thêm” liên tiếp mà không mô tả trang đích.

## 22. Mẫu email hoàn chỉnh: thông báo buổi học có thứ tự đọc ổn định

Mẫu dưới đây là một **thư minh họa tự chứa** cho trường hợp xác nhận lịch học. Tất cả thông tin quan trọng nằm trong text, heading hoặc link; hình ảnh chỉ là trang trí. Layout dùng **một cột** và bảng chỉ làm khung, để thứ tự nguồn phù hợp khi email được tuyến tính hóa.

### Phần Subject và nội dung cần truyền

~~~text
Subject: Xác nhận buổi học HTML — 15/03/2027

Thông tin bắt buộc:
- Buổi học đã được xác nhận.
- Giờ: 09:00–10:30 ngày 15/03/2027 (UTC+7).
- Phòng học mở từ 08:50.
- Liên kết xem thông tin tham gia.
- Liên kết hỗ trợ khi gặp sự cố.
~~~

### HTML email

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Xác nhận buổi học HTML</title>
  </head>
  <body style="margin: 0;
               padding: 0;
               background-color: #f3f5f7;
               color: #1f2933;
               font-family: Arial, Helvetica, sans-serif;">

    <!-- Bảng ngoài chỉ tạo nền và vùng căn giữa. -->
    <table role="presentation"
           border="0"
           cellspacing="0"
           cellpadding="0"
           width="100%"
           style="width: 100%;
                  border-collapse: collapse;
                  background-color: #f3f5f7;">
      <tr>
        <td align="center"
            style="padding: 20px 12px;">

          <!-- Bảng trong giữ nội dung trong một cột. -->
          <table role="presentation"
                 border="0"
                 cellspacing="0"
                 cellpadding="0"
                 width="100%"
                 style="width: 100%;
                        max-width: 600px;
                        border-collapse: collapse;
                        background-color: #ffffff;">

            <tr>
              <td style="padding: 28px 24px 12px;
                         text-align: left;">
                <p style="margin: 0;
                          font-size: 16px;
                          line-height: 1.5;">
                  Học viện HTML
                </p>
              </td>
            </tr>

            <tr>
              <td style="padding: 8px 24px 20px;
                         text-align: left;">
                <h1 style="margin: 0 0 16px;
                           font-size: 28px;
                           line-height: 1.25;
                           color: #173f73;">
                  Xác nhận buổi học HTML
                </h1>

                <p style="margin: 0 0 16px;
                          font-size: 16px;
                          line-height: 1.6;">
                  Bạn đã đăng ký thành công buổi học HTML.
                  Dưới đây là thông tin tham gia.
                </p>

                <h2 style="margin: 24px 0 12px;
                           font-size: 21px;
                           line-height: 1.35;
                           color: #173f73;">
                  Thời gian
                </h2>

                <p style="margin: 0 0 12px;
                          font-size: 16px;
                          line-height: 1.6;">
                  <strong>Buổi học:</strong>
                  09:00–10:30, ngày 15/03/2027
                  (giờ Việt Nam, UTC+7).
                </p>

                <p style="margin: 0 0 16px;
                          font-size: 16px;
                          line-height: 1.6;">
                  Phòng học trực tuyến mở từ 08:50.
                </p>

                <h2 style="margin: 24px 0 12px;
                           font-size: 21px;
                           line-height: 1.35;
                           color: #173f73;">
                  Cách tham gia
                </h2>

                <ol style="margin: 0 0 16px;
                           padding-left: 24px;
                           font-size: 16px;
                           line-height: 1.6;">
                  <li>
                    Mở trang thông tin buổi học.
                  </li>
                  <li>
                    Kiểm tra tên hiển thị của bạn.
                  </li>
                  <li>
                    Chọn thao tác tham gia khi phòng mở.
                  </li>
                </ol>

                <p style="margin: 0 0 16px;
                          font-size: 16px;
                          line-height: 1.6;">
                  <a href="https://learn.example.org/classes/html"
                     style="display: inline-block;
                            padding: 14px 20px;
                            font-size: 16px;
                            font-weight: bold;
                            line-height: 1.4;
                            color: #ffffff;
                            background-color: #173f73;
                            text-decoration: underline;">
                    Xem thông tin tham gia buổi học HTML
                  </a>
                </p>

                <p style="margin: 0 0 20px;
                          font-size: 16px;
                          line-height: 1.6;">
                  Nếu nút trên không hiển thị đúng,
                  <a href="https://learn.example.org/classes/html"
                     style="color: #173f73;
                            text-decoration: underline;">
                    mở trang thông tin lớp HTML
                  </a>
                  bằng liên kết văn bản này.
                </p>

                <h2 style="margin: 24px 0 12px;
                           font-size: 21px;
                           line-height: 1.35;
                           color: #173f73;">
                  Cần trợ giúp?
                </h2>

                <p style="margin: 0 0 16px;
                          font-size: 16px;
                          line-height: 1.6;">
                  Nếu gặp sự cố,
                  <a href="https://learn.example.org/support"
                     style="color: #173f73;
                            text-decoration: underline;">
                    liên hệ bộ phận hỗ trợ học viên
                  </a>.
                </p>
              </td>
            </tr>

            <tr>
              <td style="padding: 20px 24px 28px;
                         border-top: 1px solid #d2d7df;
                         text-align: left;">
                <p style="margin: 0;
                          font-size: 14px;
                          line-height: 1.5;">
                  Bạn nhận email này vì đã đăng ký
                  một buổi học tại Học viện HTML.
                </p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
~~~

Các tên “Học viện HTML”, URL `learn.example.org` và lịch ngày 15/03/2027 chỉ là **dữ liệu minh họa**. Muốn gửi email thật, cần thay bằng thông tin đã được xác minh, liên kết hoạt động và chính sách/luồng gửi thư của đơn vị thực. Mẫu không tự gửi email và không tạo endpoint.

### Thứ tự đọc dự kiến

~~~text
Học viện HTML
→ Xác nhận buổi học HTML [h1]
→ Bạn đã đăng ký thành công...
→ Thời gian [h2]
→ Buổi học: 09:00–10:30...
→ Phòng mở từ 08:50
→ Cách tham gia [h2]
→ Bước 1 → Bước 2 → Bước 3
→ Liên kết xem thông tin tham gia
→ Liên kết văn bản dự phòng cùng đích
→ Cần trợ giúp? [h2]
→ Liên kết bộ phận hỗ trợ
→ Lý do nhận email
~~~

Đây là thứ tự có nghĩa **ngay cả khi mất mọi CSS**. Bảng dàn trang không chia các bước thành các cột đọc đan xen.

### Vì sao mẫu không nhúng ảnh banner?

Ảnh không bắt buộc để truyền lịch học hoặc thao tác. Việc bỏ banner làm ví dụ tập trung vào **thông tin luôn đọc được**, giảm một điểm lỗi mạng. Trong email thương hiệu thực tế, có thể thêm logo/banner trang trí, nhưng phải thử **chặn ảnh**; các thông tin quan trọng vẫn nằm trong `h1`/`p`/`a`.

### Vì sao có hai liên kết cùng đích?

Liên kết có kiểu CTA giúp nhận diện hành động; liên kết văn bản dự phòng giúp người nhận khi CSS nút không hiển thị đúng. Trong email ngắn, **một liên kết văn bản rõ** cũng có thể là đủ và tránh lặp. Với mẫu này, cả hai có tên phân biệt nhưng cùng mục đích và cùng URL; cần kiểm thử xem mức lặp có gây phiền trong client/screen reader mục tiêu hay không.

### Vì sao không có JavaScript?

HTML email là **thông điệp**, không phải ứng dụng. Các hành động tương tác thực nằm tại trang web đích, nơi có thể cung cấp form, kiểm tra dữ liệu và trạng thái phù hợp. Không có JS không làm mất bất kỳ nội dung thiết yếu nào.

### Tình huống client không hỗ trợ `max-width` như mong muốn

Khung trên minh họa một layout linh hoạt dễ đọc nhưng không bảo đảm chính xác từng pixel trong mọi Outlook/mobile client. Nhóm triển khai có thể chọn kỹ thuật bảng/conditional comments tương thích với các client cần hỗ trợ, **miễn là nguồn đọc tuyến tính vẫn rõ**, không tạo bản sao nội dung gây lặp và có kiểm thử thực.

## 23. Bản `text/plain` tương đương với email mẫu

Bản text/plain nên cùng thông tin, cùng trình tự và giữ đầy đủ URL:

~~~text
XÁC NHẬN BUỔI HỌC HTML

Học viện HTML

Bạn đã đăng ký thành công buổi học HTML.
Dưới đây là thông tin tham gia.

THỜI GIAN

Buổi học: 09:00–10:30, ngày 15/03/2027
(giờ Việt Nam, UTC+7).

Phòng học trực tuyến mở từ 08:50.

CÁCH THAM GIA

1. Mở trang thông tin buổi học.
2. Kiểm tra tên hiển thị của bạn.
3. Chọn thao tác tham gia khi phòng mở.

Xem thông tin tham gia buổi học HTML:
https://learn.example.org/classes/html

CẦN TRỢ GIÚP?

Liên hệ bộ phận hỗ trợ học viên:
https://learn.example.org/support

Bạn nhận email này vì đã đăng ký một
buổi học tại Học viện HTML.
~~~

Đây là bản văn bản của cùng thông điệp, không phải phiên bản rút gọn mất lịch/hướng dẫn. Đường link HTML dự phòng cùng đích **không cần lặp hai lần** trong bản plain text, vì chỉ cần cung cấp URL một lần mà không mất mục đích.

**Quan trọng:** việc bổ sung bản `text/plain` phải thực hiện ở thư viện/dịch vụ gửi email theo MIME, không phải ghi phần code block này vào HTML email.

## 24. Đọc ngược email để kiểm tra thứ tự

Một kỹ thuật kiểm tra thủ công hữu ích là **tách CSS và ảnh khỏi nội dung, đọc tuần tự** như thể bạn không biết layout trông thế nào.

### Bước 1 — Liệt kê heading

Với mẫu trên:

~~~text
H1 Xác nhận buổi học HTML
H2 Thời gian
H2 Cách tham gia
H2 Cần trợ giúp?
~~~

Nếu danh sách heading nghe như một mục lục rõ ràng, cấu trúc có khả năng tốt. Nếu heading thành “Học viện”, “Logo”, “Ưu đãi”, “Xem ngay”, “Điều khoản” mà thiếu chủ đề email, cần sắp lại ưu tiên thông tin.

### Bước 2 — Chỉ đọc văn bản liên kết

~~~text
Xem thông tin tham gia buổi học HTML
Mở trang thông tin lớp HTML
Liên hệ bộ phận hỗ trợ học viên
~~~

Người đọc có thể chọn đúng đích mà không cần nhìn câu xung quanh. Nếu link chỉ là “Tại đây”, “Tiếp tục”, “Đọc thêm”, hãy sửa tên cho cụ thể.

### Bước 3 — Bỏ ảnh và xem nội dung còn gì

Chặn ảnh hoặc thay ảnh bằng alt trong mô phỏng. Email còn ngày giờ, hành động, hướng dẫn, địa điểm, cảnh báo hay không? Nếu không, thông tin đã bị đặt sai chỗ trong ảnh.

### Bước 4 — Biến nội dung thành một cột

Tưởng tượng mọi ô bảng được đọc theo **thứ tự DOM**. Có câu “xem hình bên phải”, “xem giá bên dưới” hoặc một số lượng không gắn nhãn không? Thay bằng tên mục và câu hoàn chỉnh.

### Bước 5 — Kiểm tra nội dung khi người dùng tăng cỡ chữ

Thay font lớn hơn, để text wrap tự nhiên. Có ô nào đặt chiều cao cố định hoặc ẩn overflow làm mất chữ? Link có bị cắt? Khoảng cách giữa hai bước có còn phân biệt được không?

### Bước 6 — So với bản `text/plain`

Kiểm tra ngày giờ, múi giờ, URL, số liệu, điều kiện, hỗ trợ có trùng khớp không. Nếu HTML vừa cập nhật mà plain text chưa cập nhật, xem đó là **lỗi nội dung phải sửa**.

## 25. Ma trận kiểm thử HTML email theo khả năng hiển thị

Không đủ nếu một công cụ preview cho thấy giao diện đẹp. Cần gửi email thử **qua chính hệ thống dự kiến triển khai**, vì ứng dụng email có thể biến đổi markup, thêm wrapper và xử lý CSS/ARIA khác với file HTML mở trực tiếp trong browser.

### Ma trận chức năng tối thiểu

| Bối cảnh | Cách thử | Điều cần giữ |
| --- | --- | --- |
| Desktop, màn hình rộng | Mở email thử trong ứng dụng desktop/webmail mục tiêu. | Thứ tự tiêu đề–nội dung–CTA–hỗ trợ rõ; không có ô dàn trang lẫn nội dung. |
| Mobile, màn hình hẹp | Mở trên thiết bị thật hoặc mô phỏng client phù hợp. | Không mất chữ, không cuộn ngang bắt buộc để đọc đoạn, thứ tự nguồn hợp lý. |
| Không tải ảnh | Chặn ảnh từ xa trong ứng dụng email. | Ngày giờ, hành động và thông tin chính vẫn có trong chữ/alt phù hợp. |
| CSS bị lọc hoặc hạn chế | Thử môi trường chỉ hỗ trợ một phần CSS/inline style. | Heading/paragraph/list/link vẫn có nghĩa, không phụ thuộc vị trí. |
| Dark mode | Mở ở theme sáng và tối nếu client hỗ trợ. | Chữ/CTA đủ tương phản; ý nghĩa không chỉ dựa màu. |
| Tăng cỡ chữ/zoom | Tăng cỡ chữ hệ thống hoặc zoom trong client. | Text wrap, không cắt đoạn, nút không che nội dung. |
| Bàn phím | Tab qua các liên kết trong ứng dụng có hỗ trợ. | Tên link rõ, thứ tự focus theo thao tác; không có điều khiển ẩn không cần thiết. |
| Screen reader | Thử tổ hợp ứng dụng email + công nghệ hỗ trợ phù hợp. | Heading và tên link có ý nghĩa; layout table không gây đọc lặp quá mức. |
| Plain text | Mở bản `text/plain` thực mà email được gửi kèm. | Nội dung, URL, ngày giờ, điều kiện giống bản HTML. |
| URL lỗi/mạng chậm | Kiểm tra link ngoài, ảnh, font và các tài nguyên phụ. | Có phương án hỗ trợ, không mất lời hướng dẫn quan trọng. |
| Email bị forward/reply | Chuyển tiếp hoặc trả lời trong client cần hỗ trợ. | Nội dung cốt lõi và link vẫn dễ hiểu; không dựa vào container CSS cố định. |
| Nhiều ngôn ngữ/font thay thế | Thử chữ tiếng Việt, dấu và một cụm dài. | Không lỗi ký tự, chữ không bị cắt hay phủ lên nhau. |

**Chọn tập client theo người nhận thực tế**, không cần giả định mọi ứng dụng đều được doanh nghiệp hỗ trợ. Có thể dùng kiểm thử thực trong Gmail web/mobile, Outlook desktop/web/mobile, Apple Mail và các tổ hợp screen reader như NVDA/VoiceOver khi phù hợp. Khả năng hỗ trợ của từng tính năng thay đổi theo phiên bản, nền tảng và cấu hình.

### Một quy trình kiểm thử có thể lặp

1. Gửi email **thật** vào những hộp thư thử nghiệm qua cùng hệ thống gửi sẽ triển khai.
2. Xác nhận **Subject** và **preheader/preview** như người nhận nhìn thấy.
3. Đọc nội dung bằng mắt ở desktop và mobile, không vội đánh giá màu/khoảng cách trước.
4. Tắt ảnh và xem mọi dữ liệu cần thiết có còn hay không.
5. Thử chế độ dark mode và phóng to văn bản.
6. Dùng bàn phím chuyển qua CTA và liên kết hỗ trợ.
7. Với screen reader, đọc theo thứ tự tự nhiên, duyệt heading rồi duyệt link.
8. So sánh bản plain text với bản HTML được gửi thực tế.
9. Theo dõi những phần CSS/role bị client loại bỏ hoặc thay đổi.
10. Sửa **HTML nguồn/thứ tự ngữ nghĩa** nếu lỗi thuộc cấu trúc, không chỉ sửa CSS trong một client.

### Ghi kết quả theo tiêu chí rõ ràng

Ví dụ mẫu biên bản kiểm thử:

~~~text
Client: [tên ứng dụng + phiên bản + nền tảng]
Tình huống: hình ảnh bị chặn
Tiêu đề chính còn thấy/đọc: có / không
Ngày giờ còn đủ: có / không
CTA có tên link hiểu độc lập: có / không
Thứ tự đọc: H1 → thời gian → tham gia → hỗ trợ
Có đoạn trùng hoặc lẫn cột: có / không
Nội dung plain text khớp: có / không
Lỗi cụ thể: [nêu hành vi quan sát được]
~~~

Đây là **mẫu ghi chép để sử dụng khi kiểm thử**, không phải báo cáo đã thử những client thực tế trong bài học này.

## 26. Các lỗi thường gặp khi tổ chức tiêu đề và thứ tự đọc

| Lỗi | Vì sao gây hại | Cách sửa |
| --- | --- | --- |
| Đặt tất cả nội dung trong một ảnh. | Chặn ảnh là mất cả thông điệp. | Chuyển ngày giờ, hành động, điều kiện thành HTML text; viết alt theo ngữ cảnh. |
| Dùng `div` chữ to thay `h1`/`h2`. | Thiếu ngữ nghĩa heading. | Dùng thẻ heading đúng cấp rồi style bằng CSS. |
| Đặt `h1` cho logo và tên email không có tiêu đề chính. | Người đọc khó xác định chủ đề thực sự. | Đặt heading chính cho thông điệp cụ thể. |
| Dùng `h4` chỉ vì muốn chữ nhỏ. | Làm sai cấp cấu trúc. | Cấp heading theo quan hệ nội dung, không theo cỡ font. |
| Một `p` chứa mọi thông tin. | Khó quét, khó tìm chi tiết. | Chia paragraph thành các ý hoàn chỉnh. |
| Dùng nhiều `<br>` để tạo khoảng trắng. | Mất cấu trúc, khó duy trì. | Dùng `p`/danh sách và CSS khoảng cách. |
| Liệt kê bước bằng dấu cách/cột giả. | Khi font/layout đổi, các cột lệch và thứ tự không rõ. | Dùng `ol`/`li` hoặc mô tả từng bước tường minh. |
| Bố cục nguồn “Tiêu đề A, Tiêu đề B, Mô tả A, Mô tả B”. | Tuyến tính hóa làm sai nhóm nội dung. | Đặt mỗi thẻ thành một cụm nguồn hoàn chỉnh. |
| Dùng CSS `order`/`row-reverse` để đảo trình tự quan trọng. | Thứ tự nhìn khác thứ tự DOM. | Xây nguồn theo trình tự cần đọc. |
| Hai bản desktop/mobile chứa cùng nội dung. | Có thể bị đọc lặp hoặc cùng hiện khi CSS bị lọc. | Giữ một bản nội dung, làm bố cục linh hoạt. |
| Đặt `role="presentation"` lên bảng dữ liệu. | Có thể mất ngữ nghĩa hàng/cột. | Chỉ dùng cho bảng dàn trang. |
| Bỏ `role="presentation"` ở mọi bảng dàn trang rồi lồng rất sâu. | Công nghệ hỗ trợ có thể đọc cấu trúc bảng gây nhiễu. | Giảm bảng lồng, dùng role phù hợp và kiểm thử client. |
| Dùng `aria-hidden` lên link đang focus. | Link vẫn có thể nhận focus nhưng không được công bố. | Không ẩn điều khiển đang dùng; bỏ bản sao không cần thiết. |
| Chỉ dùng chữ “Ở đây” cho CTA. | Link không tự giải thích khi đọc riêng. | Đặt tên theo hành động/đích đến. |
| Hai liên kết khác đích đều tên “Đọc thêm”. | Người đọc không phân biệt đích. | Viết “Đọc bài HTML”, “Đọc bài CSS”... |
| CTA chỉ là ảnh hoặc `div onclick`. | Ảnh có thể bị chặn; JS thường không chạy trong email. | Dùng `a href` có tên rõ. |
| Thông tin quan trọng chỉ màu đỏ/xanh. | Dark mode, mất màu hoặc giảm thị lực làm mất ý nghĩa. | Dùng từ “Lưu ý”, “Hoàn thành”, “Cần thực hiện”… |
| Chữ quá nhỏ và vùng text cố định chiều cao. | Zoom/font fallback làm cắt nội dung. | Cỡ chữ dễ đọc, chiều cao theo nội dung, dòng wrap tự nhiên. |
| Đặt link nằm dưới lớp ảnh bằng CSS position phức tạp. | Email client không hỗ trợ thống nhất, vùng click lệch. | Giữ link văn bản/CTA trong luồng nguồn. |
| Dùng preheader ẩn chứa hạn cuối duy nhất. | Preheader có thể bị bỏ qua hoặc không đọc được. | Lặp nội dung quan trọng trong body bằng chữ thật. |
| Thêm `lang="vi"` rồi tin mọi email client phát âm đúng. | Client có thể thay đổi/không hỗ trợ thuộc tính. | Vẫn dùng lang và kiểm thử tổ hợp AT thực tế. |
| Gửi HTML mà không có bản plain text. | Người dùng chọn chế độ văn bản có thể mất thông tin. | Gửi `multipart/alternative` với nội dung tương đương khi phù hợp. |
| Plain text thiếu URL đằng sau CTA. | Người dùng không có đường mở hành động. | Viết tên hành động và URL đầy đủ. |
| Plain text khác ngày/giờ với HTML. | Hai nhóm người nhận nhận thông tin trái ngược. | Dùng cùng dữ liệu nguồn và kiểm tra tính tương đương. |
| Dùng JavaScript để tạo nội dung email. | Email client thường lọc JS, thông tin biến mất. | Tạo nội dung hoàn chỉnh trước khi gửi. |
| Chỉ preview HTML trong browser. | Browser không phản ánh biến đổi/giới hạn của email client. | Gửi test và mở trên các ứng dụng email mục tiêu. |
| Footer chứa chữ pháp lý quan trọng quá nhạt/nhỏ. | Khó đọc và dễ mất khi dark mode đổi màu. | Giữ văn bản có độ tương phản, cỡ chữ phù hợp. |
| Dùng “bên trái/bên phải” để hướng dẫn. | Responsive làm đổi vị trí cột. | Tham chiếu bằng tên liên kết/mục. |
| Dùng tiếng Việt trong ảnh vì sợ lỗi font. | Hình ảnh bị chặn/khó phóng to, mất chữ. | Dùng UTF-8 và font fallback trên HTML text. |

## 27. Bài tập thực hành

Các bài sau yêu cầu người học **tự sắp xếp thông điệp theo thứ tự ngữ nghĩa**. Hãy làm trước khi xem lời giải ở mục sau. Những URL và thời điểm trong đề chỉ là **dữ liệu giả định của bài tập**, không phải một lịch học thật.

### Bài 1 — Thay tiêu đề giả bằng heading thật

Mẫu email:

~~~html
<div style="font-size: 30px; font-weight: bold;">
  Xác nhận buổi học HTML
</div>
<div style="font-size: 22px; font-weight: bold;">
  Thời gian
</div>
<div>09:00 ngày 15/03/2027.</div>
<div style="font-size: 22px; font-weight: bold;">
  Chuẩn bị
</div>
<div>Mang theo máy tính.</div>
~~~

Hãy viết lại bằng `h1`, `h2` và `p`. Cấp heading phải thể hiện **mối quan hệ giữa chủ đề chính và các phần**; CSS có thể giữ cỡ chữ tương tự nhưng không được là nguồn duy nhất cho cấu trúc.

### Bài 2 — Chia đoạn văn và danh sách

Mẫu:

~~~html
<p>
  Đã đăng ký thành công. Buổi học bắt đầu 09:00.
  Hãy mở trang lớp học. Bước một kiểm tra email,
  bước hai mở liên kết, bước ba nhập tên.
  Nếu có lỗi, liên hệ hỗ trợ.
</p>
~~~

Hãy chia nội dung thành:

1. Đoạn xác nhận.
2. Phần “Thời gian” có heading.
3. Danh sách ba bước **có thứ tự**.
4. Một đoạn/link hỗ trợ.

Giải thích vì sao không dùng `<br><br>` để tạo các phần.

### Bài 3 — Dự đoán thứ tự đọc bảng dàn trang

Nguồn:

~~~html
<table role="presentation">
  <tr>
    <td><h2>Bài A</h2></td>
    <td><h2>Bài B</h2></td>
  </tr>
  <tr>
    <td><p>Mô tả A.</p></td>
    <td><p>Mô tả B.</p></td>
  </tr>
  <tr>
    <td><a href="https://learn.example.org/a">Mở A</a></td>
    <td><a href="https://learn.example.org/b">Mở B</a></td>
  </tr>
</table>
~~~

Nếu một người đọc theo thứ tự DOM của các ô, thứ tự nào có thể xuất hiện? Viết lại sao cho mỗi thẻ học có **tiêu đề → mô tả → link** liên tiếp.

### Bài 4 — Khi nào dùng `role="presentation"`?

Có hai bảng:

- Bảng A chỉ căn giữa một `h1` và đoạn `p`.
- Bảng B ghi điểm hai học viên theo cột “Tên” và “Điểm”.

Hãy viết khung HTML cho cả hai, giải thích bảng nào cần `role="presentation"`, bảng nào nên có `caption`/`th scope`. Nêu vì sao không thể dùng cùng một vai trò cho cả hai bảng.

### Bài 5 — Sửa hướng dẫn dựa vào vị trí

Email desktop có hai cột; tác giả viết:

~~~html
<p>Chọn nút ở cột bên phải để đăng ký.</p>
~~~

Trên điện thoại, nút đã chuyển xuống dưới hoặc hiển thị một cột. Hãy sửa câu và CTA sao cho **tên hành động** là điểm tham chiếu thay vì vị trí.

### Bài 6 — Liên kết tự giải thích

Cho:

~~~html
<p>
  Xem lịch học <a href="https://learn.example.org/schedule">tại đây</a>.
  Xem hỗ trợ <a href="https://learn.example.org/support">tại đây</a>.
</p>
~~~

Viết lại để khi trình đọc màn hình liệt kê riêng hai link, người nghe vẫn biết liên kết nào dẫn tới lịch học, liên kết nào dẫn tới hỗ trợ. Nêu vì sao `div onclick` không phải CTA tốt cho HTML email.

### Bài 7 — Ảnh banner bị chặn

Một email chỉ có:

~~~html
<img src="https://images.example.org/invite.png"
     alt="Thư mời tham gia khóa học HTML">
~~~

Giả sử ảnh gốc chứa lịch **09:00 ngày 15/03/2027**, đường dẫn đăng ký và một cảnh báo “Phòng mở từ 08:50”. Hãy viết lại email để mất ảnh vẫn có đủ thông tin, dùng heading, paragraph, link và alt phù hợp.

### Bài 8 — Dark mode làm biến mất dấu hiệu cảnh báo

Cho:

~~~html
<p style="color: #cc0000;">
  Đường dẫn lớp học đóng lúc 10:00.
</p>
~~~

Tác giả chỉ dựa vào chữ đỏ để ngầm biểu thị đây là cảnh báo quan trọng. Hãy sửa sao cho khi màu bị email client đổi hoặc bỏ, người nhận vẫn hiểu tính cấp thiết. Nêu tối thiểu hai ca kiểm thử.

### Bài 9 — Hai bản desktop/mobile bị đọc trùng

Giả sử email có:

~~~html
<div class="show-on-desktop">
  <h2>Hướng dẫn học</h2>
  <p>Đọc bước 1 rồi thực hiện bước 2.</p>
</div>
<div class="show-on-mobile">
  <h2>Hướng dẫn học</h2>
  <p>Đọc bước 1 rồi thực hiện bước 2.</p>
</div>
~~~

CSS dự định ẩn một khối tùy kích thước màn hình. Nêu **ba rủi ro** nếu CSS bị lọc hoặc công nghệ hỗ trợ xử lý vùng ẩn khác dự đoán. Sửa bằng một phiên bản nội dung duy nhất; nêu vì sao không nên chỉ thêm `aria-hidden="true"` vào một bản có liên kết đang hoạt động.

### Bài 10 — `text/plain` phải tương đương HTML

HTML:

~~~html
<h1>Xác nhận lớp HTML</h1>
<p>Thời gian: 09:00 ngày 15/03/2027 (UTC+7).</p>
<p>
  <a href="https://learn.example.org/classes/html">
    Xem thông tin tham gia
  </a>
</p>
<p>
  <a href="https://learn.example.org/support">
    Liên hệ hỗ trợ
  </a>
</p>
~~~

Hãy viết bản text/plain **không mất thời gian, múi giờ, đường tham gia và đường hỗ trợ**. Giải thích phần MIME text/plain được tạo ở đâu và vì sao không thay bằng một `<pre>` trong HTML.

### Bài 11 — Preheader chứa thông tin quan trọng

Một email có Subject “Nhắc lịch học”, preheader ẩn “Phòng đóng lúc 10:00”, nhưng phần thân chỉ viết:

~~~html
<h1>Hẹn gặp bạn tại lớp</h1>
<p>Hãy tham gia đúng giờ.</p>
~~~

Hãy chỉ ra vấn đề và sửa phần thân để người nhận có thể biết **thời gian đóng phòng** khi preview text không xuất hiện hoặc preheader không được đọc.

### Bài 12 — Thay lời hướng dẫn chỉ dựa ảnh và màu

Một email có ba ô hình:

~~~text
[Ảnh xanh] [Ảnh vàng] [Ảnh xám]
~~~

Tác giả muốn nói:

- Xanh: đăng ký hoàn thành.
- Vàng: chờ xác minh.
- Xám: chưa bắt đầu.

Hãy viết lại thành nội dung HTML **có văn bản trạng thái cho từng bước**, vẫn có thể dùng ảnh/icon để trang trí nhưng không cần ảnh để hiểu.

### Bài 13 — Tạo một email một cột có heading, list và CTA

Hãy viết HTML tối thiểu cho một email:

- Có `<!doctype html>`, `html lang="vi"`, charset UTF-8 và title.
- Tiêu đề `h1` “Hướng dẫn tham gia lớp HTML”.
- Đoạn mở đầu hoàn chỉnh.
- `h2` “Các bước cần làm”, kèm danh sách ba bước `ol`.
- `h2` “Hỗ trợ”, kèm liên kết có tên rõ.
- Một CTA `<a href>` dẫn đến trang tham gia, không cần JavaScript.
- Thứ tự nguồn hợp lý nếu CSS bị bỏ.

Bạn có thể dùng bảng dàn trang một cột, nhưng nếu dùng bảng, giải thích ý nghĩa `role="presentation"` và giới hạn của nó trong email client.

### Bài 14 — Kiểm thử trên nhiều chế độ hiển thị

Bạn nhận được báo cáo: email đẹp trên máy tính nhưng mobile rất khó đọc, screen reader nói “Xem thêm” ba lần và khi ảnh tắt thì không còn giờ học.

Thiết kế **ít nhất tám ca kiểm thử** bao phủ:

- Desktop/mobile.
- Ảnh bị chặn.
- CSS bị bỏ qua/giới hạn.
- Dark mode.
- Tăng cỡ chữ.
- Bàn phím.
- Screen reader với heading/list/link.
- Bản text/plain.
- Thông tin cụ thể phải còn trong từng trường hợp.

### Bài 15 — So sánh văn bản HTML với kết quả nhìn thấy

Cho HTML:

~~~html
<h2>Khóa học HTML</h2>
<p>
  Mở liên kết để bắt đầu:
  <a href="https://learn.example.org/html/co-ban">
    Đọc bài HTML cơ bản
  </a>.
</p>
~~~

Và CSS:

~~~css
h2 { font-size: 14px; }
a { color: #777; text-decoration: none; }
~~~

Hãy trả lời:

1. `h2` có mất vai trò heading vì bị làm nhỏ không?
2. Liên kết có mất `href` vì đổi màu hoặc bỏ underline không?
3. Người nhìn thấy có thể gặp vấn đề nào?
4. Cách sửa nên ưu tiên HTML hay CSS ở mỗi vấn đề?

### Bài 16 — Thông tin trong bảng hai cột có còn theo nhóm?

Email giới thiệu hai lựa chọn:

~~~text
Lựa chọn A: Học trực tuyến, 09:00, đăng ký A.
Lựa chọn B: Học tại lớp, 14:00, đăng ký B.
~~~

Hãy thiết kế một **cây nội dung nguồn** sao cho khi bảng hai cột biến thành một cột, người đọc vẫn nghe:

~~~text
A → hình thức → giờ → liên kết A
B → hình thức → giờ → liên kết B
~~~

Không được để hai giờ hoặc hai CTA tách xa tên lựa chọn. Nêu khi nào một cột ngay từ đầu là lựa chọn tốt hơn.

## 28. Đáp án tự đối chiếu

### Bài 1 — Heading thật

~~~html
<h1 style="font-size: 30px; line-height: 1.25;">
  Xác nhận buổi học HTML
</h1>

<h2 style="font-size: 22px; line-height: 1.35;">
  Thời gian
</h2>
<p>09:00 ngày 15/03/2027.</p>

<h2 style="font-size: 22px; line-height: 1.35;">
  Chuẩn bị
</h2>
<p>Mang theo máy tính.</p>
~~~

Cấp `h2` phản ánh hai mục ngang hàng dưới `h1`. Nếu email client bỏ style, người đọc vẫn thấy các heading/paragraph trong nguồn. Không đổi `h2` thành `h4` chỉ để giảm kích thước chữ.

### Bài 2 — Paragraph và danh sách

~~~html
<h1>Xác nhận buổi học</h1>
<p>Đăng ký của bạn đã thành công.</p>

<h2>Thời gian</h2>
<p>Buổi học bắt đầu lúc 09:00.</p>

<h2>Các bước tham gia</h2>
<ol>
  <li>Kiểm tra email xác nhận.</li>
  <li>Mở liên kết đến trang lớp học.</li>
  <li>Nhập tên để tham gia.</li>
</ol>

<h2>Hỗ trợ</h2>
<p>
  Nếu gặp lỗi,
  <a href="https://learn.example.org/support">
    liên hệ bộ phận hỗ trợ học viên
  </a>.
</p>
~~~

`<br>` chỉ ngắt dòng, không tạo quan hệ đoạn/heading/danh sách. `ol` còn cho biết ba bước **có thứ tự**.

### Bài 3 — Sắp theo từng thẻ hoàn chỉnh

Nguồn ban đầu có thể được đọc:

~~~text
Bài A → Bài B → Mô tả A → Mô tả B → Mở A → Mở B
~~~

Đây không phải thứ tự “mỗi bài một cụm”. Sửa:

~~~html
<table role="presentation"
       border="0" cellpadding="0" cellspacing="0">
  <tr>
    <td valign="top" style="padding: 12px;">
      <h2>Bài A</h2>
      <p>Mô tả A.</p>
      <p>
        <a href="https://learn.example.org/a">
          Mở bài học A
        </a>
      </p>
    </td>
    <td valign="top" style="padding: 12px;">
      <h2>Bài B</h2>
      <p>Mô tả B.</p>
      <p>
        <a href="https://learn.example.org/b">
          Mở bài học B
        </a>
      </p>
    </td>
  </tr>
</table>
~~~

Nếu client tuyến tính hóa theo thứ tự ô, sẽ có **Bài A → Mô tả A → Link A → Bài B → Mô tả B → Link B**. Khi cần tương thích hẹp mà bảng hai cột không co phù hợp, nên thay bằng **hai khối một cột** trong HTML nguồn.

### Bài 4 — Bảng trình bày và bảng dữ liệu

Bảng A dàn trang:

~~~html
<table role="presentation"
       width="100%" border="0"
       cellpadding="0" cellspacing="0">
  <tr>
    <td align="center">
      <h1>Thông báo lịch học</h1>
      <p>Buổi học sẽ bắt đầu lúc 09:00.</p>
    </td>
  </tr>
</table>
~~~

Bảng B biểu diễn dữ liệu:

~~~html
<table>
  <caption>Điểm học viên</caption>
  <thead>
    <tr>
      <th scope="col">Tên</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>An</td>
      <td>8</td>
    </tr>
    <tr>
      <td>Lan</td>
      <td>9</td>
    </tr>
  </tbody>
</table>
~~~

`role="presentation"` dùng cho bảng **không chứa quan hệ dữ liệu hàng/cột**. Gắn nó lên bảng B có thể làm mất thông tin ngữ nghĩa bảng với công nghệ hỗ trợ. Với bảng A, một số client có thể bỏ role, vì vậy vẫn cần giữ layout bảng đơn giản.

### Bài 5 — Đừng tham chiếu vị trí thay đổi

~~~html
<p>
  Để đăng ký, hãy mở liên kết
  “Đăng ký tham gia buổi học HTML”.
</p>
<p>
  <a href="https://learn.example.org/register">
    Đăng ký tham gia buổi học HTML
  </a>
</p>
~~~

Người đọc không cần biết nút nằm bên trái, phải hay dưới. Link có mục đích tự hiểu trong cả bản desktop và mobile.

### Bài 6 — Hai liên kết có tên riêng

~~~html
<p>
  <a href="https://learn.example.org/schedule">
    Xem lịch học HTML
  </a>.
</p>
<p>
  <a href="https://learn.example.org/support">
    Mở trang hỗ trợ học viên
  </a>.
</p>
~~~

Khi tách khỏi đoạn, “Xem lịch học HTML” và “Mở trang hỗ trợ học viên” vẫn có nghĩa. `div onclick` phụ thuộc JavaScript và không tự có ngữ nghĩa/kích hoạt keyboard như liên kết native; email client thường không hỗ trợ script.

### Bài 7 — Không đặt lịch và CTA chỉ trong ảnh

~~~html
<h1>Mời tham gia buổi học HTML</h1>
<p>
  <strong>Thời gian:</strong>
  09:00 ngày 15/03/2027.
</p>
<p>
  Phòng học mở từ 08:50.
</p>

<img src="https://images.example.org/invite.png"
     alt=""
     width="600"
     height="260">

<p>
  <a href="https://learn.example.org/register">
    Đăng ký tham gia buổi học HTML
  </a>
</p>
~~~

Đây là trường hợp ảnh chỉ **minh họa cho cùng thông tin đã có** nên `alt=""` có thể phù hợp. Nếu ảnh chứa dữ liệu khác chưa có trong chữ, phải bổ sung alt hoặc mô tả văn bản tương đương. Ảnh bị chặn vẫn còn giờ, thời điểm mở phòng và đường đăng ký.

### Bài 8 — Không dùng màu là tín hiệu duy nhất

~~~html
<p style="font-size: 16px; line-height: 1.5;">
  <strong>Lưu ý quan trọng:</strong>
  Đường dẫn lớp học đóng lúc 10:00.
</p>
~~~

Ca kiểm thử tối thiểu:

1. Đổi sang **dark mode** hoặc client tự điều chỉnh màu: lời “Lưu ý quan trọng” vẫn có.
2. Bỏ CSS: đoạn văn còn chữ và thời hạn.
3. Phóng to chữ: nội dung không bị cắt.
4. Screen reader đọc theo luồng: người dùng nghe cả cảnh báo và thời gian, không chỉ dựa thị giác.

### Bài 9 — Chỉ giữ một bản nội dung

Ba rủi ro:

1. Cả hai khối có thể **cùng hiển thị** nếu class CSS bị bỏ qua.
2. Screen reader có thể đọc **hai heading và hai đoạn giống nhau**.
3. Logic responsive dựa vào việc ẩn nội dung có thể tạo thứ tự đọc/focus không đúng, nhất là khi chứa liên kết hoặc điều khiển.

Mẫu đơn giản:

~~~html
<h2>Hướng dẫn học</h2>
<p>
  Đọc bước 1 rồi thực hiện bước 2.
</p>
~~~

Chỉ một nguồn nội dung, CSS tùy ý điều chỉnh chiều rộng/padding. `aria-hidden="true"` trên một khối có liên kết vẫn có thể để link nhận focus nhưng **mất thông tin trợ năng**, và email client không bảo đảm giữ đúng ARIA. Đó không phải cách sửa việc nhân đôi nội dung.

### Bài 10 — Bản text/plain

~~~text
XÁC NHẬN LỚP HTML

Thời gian:
09:00 ngày 15/03/2027 (giờ Việt Nam, UTC+7).

Xem thông tin tham gia:
https://learn.example.org/classes/html

Liên hệ hỗ trợ:
https://learn.example.org/support
~~~

Phần `text/plain` phải được hệ thống gửi đóng gói trong **MIME multipart/alternative**, song song với phần `text/html`. `<pre>` chỉ là một phần tử trong HTML body, **không tạo phiên bản text/plain thực sự** mà người nhận có thể chọn.

### Bài 11 — Đưa hạn đóng phòng vào body

Preheader có thể không xuất hiện hoặc được đọc theo cách khác nhau. Phần thân sửa:

~~~html
<h1>Nhắc lịch tham gia buổi học HTML</h1>
<p>Hẹn gặp bạn tại buổi học HTML.</p>

<h2>Thời hạn tham gia</h2>
<p>
  <strong>Lưu ý:</strong>
  Phòng học đóng lúc 10:00.
  Vui lòng tham gia trước thời điểm này.
</p>
~~~

Nếu có ngày cụ thể, múi giờ hoặc điều kiện khác, cũng phải ghi rõ trong body để hạn “10:00” không mơ hồ. Preheader chỉ là câu hỗ trợ preview, không thay dữ liệu quan trọng.

### Bài 12 — Trạng thái bằng chữ

~~~html
<h1>Tiến độ đăng ký khóa học</h1>

<ol>
  <li>
    <strong>Hoàn thành:</strong>
    Đăng ký khóa học.
  </li>
  <li>
    <strong>Đang chờ:</strong>
    Xác minh email.
  </li>
  <li>
    <strong>Chưa bắt đầu:</strong>
    Tham gia buổi học.
  </li>
</ol>
~~~

CSS có thể tô màu các trạng thái hoặc thêm icon minh họa, nhưng **tên trạng thái đã ở trong chữ HTML**. Khi hình ảnh hoặc màu bị bỏ, người đọc vẫn biết bước nào hoàn thành, bước nào đang chờ và bước nào chưa bắt đầu.

### Bài 13 — Email ngắn tự chứa

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Hướng dẫn tham gia lớp HTML</title>
  </head>
  <body>
    <h1>Hướng dẫn tham gia lớp HTML</h1>
    <p>
      Bạn đã đăng ký buổi học HTML.
      Hãy làm theo các bước sau để tham gia.
    </p>

    <h2>Các bước cần làm</h2>
    <ol>
      <li>Kiểm tra email xác nhận.</li>
      <li>Mở trang thông tin lớp học.</li>
      <li>Chọn thao tác tham gia khi phòng mở.</li>
    </ol>

    <p>
      <a href="https://learn.example.org/classes/html">
        Mở trang tham gia lớp HTML
      </a>
    </p>

    <h2>Hỗ trợ</h2>
    <p>
      Nếu gặp lỗi,
      <a href="https://learn.example.org/support">
        liên hệ bộ phận hỗ trợ học viên
      </a>.
    </p>
  </body>
</html>
~~~

Đây là HTML tối thiểu, **không cần bảng layout** vì một cột đã đủ nghĩa. Nếu muốn khung email dùng bảng để tương thích client, có thể đặt nội dung trên vào một ô trong bảng `role="presentation"` một cột, giữ nguyên thứ tự văn bản. Ứng dụng email có thể bỏ thuộc tính role hoặc thay đổi CSS; vì vậy không nên tạo bảng lồng phức tạp nếu không cần thiết.

### Bài 14 — Ma trận thử nghiệm

Một phương án ít nhất tám ca:

| Ca | Thử như thế nào | Tiêu chí đạt |
| --- | --- | --- |
| 1. Desktop | Mở email test ở client desktop mục tiêu. | H1, các phần, CTA và hỗ trợ có thứ tự rõ. |
| 2. Mobile | Mở điện thoại màn hình hẹp. | Nội dung không cắt, không cần cuộn ngang để đọc đoạn, không đảo bước. |
| 3. Chặn ảnh | Tắt tải ảnh từ xa. | Giờ học vẫn có dưới dạng text và CTA vẫn là link. |
| 4. Giới hạn CSS | Thử client hạn chế `@media`/style. | Các heading/đoạn/list vẫn tự hiểu. |
| 5. Dark mode | Bật chế độ tối. | Có độ tương phản, cảnh báo không chỉ màu. |
| 6. Phóng to | Tăng text size/zoom. | Chữ không bị cắt, ô không cố định height. |
| 7. Bàn phím | Tab qua link trong client hỗ trợ. | Tên link rõ, không có vùng click ẩn. |
| 8. Screen reader | Duyệt heading, link, nội dung tuần tự. | Không đọc lặp quá mức, từng link có mục đích. |
| 9. Plain text | Mở phần `text/plain` đã gửi. | Có ngày giờ, URL, điều kiện và hỗ trợ như HTML. |
| 10. Chuyển tiếp | Forward email qua một client khác. | Nội dung quan trọng và link không mất. |

Nếu lỗi xảy ra, sửa **HTML/nguồn dữ liệu** trước khi chỉnh hiệu ứng từng client. Ví dụ ảnh chứa giờ học bị chặn thì thêm giờ học bằng chữ thật, không chỉ tìm cách ép client tải ảnh.

### Bài 15 — CSS không đổi role hoặc href

1. `h2` vẫn có ngữ nghĩa heading level 2 trong HTML, dù CSS làm cỡ chữ còn 14 px, nếu client giữ markup.
2. `a href` vẫn là liên kết trong DOM, dù color xám và không gạch chân.
3. Người nhìn thấy có thể **không nhận biết đó là heading quan trọng** hoặc không nhận ra link; màu xám có thể không đủ tương phản.
4. Với cấu trúc và tên link, **HTML đã phù hợp**. Cần **sửa CSS** để heading có phân cấp thị giác dễ nhận, link có dấu hiệu tương tác/độ tương phản tốt. Đừng thay `h2` bằng `div` để xử lý cỡ chữ.

### Bài 16 — Hai lựa chọn, mỗi lựa chọn một cụm

Một dạng nguồn đơn giản nhất:

~~~html
<h1>Chọn hình thức học HTML</h1>

<h2>Lựa chọn A: Học trực tuyến</h2>
<p><strong>Giờ:</strong> 09:00.</p>
<p>
  <a href="https://learn.example.org/register/online">
    Đăng ký học trực tuyến
  </a>
</p>

<h2>Lựa chọn B: Học tại lớp</h2>
<p><strong>Giờ:</strong> 14:00.</p>
<p>
  <a href="https://learn.example.org/register/in-person">
    Đăng ký học tại lớp
  </a>
</p>
~~~

Nếu muốn hai cột ở desktop, có thể đặt **mỗi cụm trên trong một ô hoàn chỉnh** của bảng layout `role="presentation"` và kiểm thử ở mobile. Khi nội dung có trình tự quan trọng, người nhận đọc bằng mobile nhiều hoặc client hai cột không hỗ trợ tốt, **giữ một cột từ đầu** thường dễ hiểu và ít rủi ro hơn.

## 29. Nguồn tham khảo

HTML email chịu giới hạn hỗ trợ không đồng nhất theo ứng dụng, phiên bản và thiết bị. Những nguồn sau hữu ích để kiểm tra **ngữ nghĩa HTML**, **thứ tự đọc** và **khả năng hỗ trợ của email clients**:

- [WHATWG HTML Standard — Sections and headings](https://html.spec.whatwg.org/multipage/sections.html): ngữ nghĩa heading, vùng nội dung và quan hệ giữa các phần.
- [WHATWG HTML Standard — Text-level semantics](https://html.spec.whatwg.org/multipage/text-level-semantics.html): các phần tử nhấn mạnh và ngữ nghĩa văn bản.
- [WHATWG HTML Standard — Grouping content](https://html.spec.whatwg.org/multipage/grouping-content.html): `p`, `ol`, `ul`, `li` và nhóm nội dung.
- [MDN — Heading elements](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/Heading_Elements): cách dùng `h1`–`h6` theo cấp độ, không theo kích thước.
- [MDN — `<p>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/p): ngữ nghĩa đoạn văn.
- [MDN — `<a>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): liên kết có `href` và văn bản có nghĩa.
- [MDN — `<img>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): `alt` và cách cung cấp thông tin thay thế.
- [W3C WCAG 2.2 — 1.3.1 Info and Relationships](https://www.w3.org/TR/WCAG22/#info-and-relationships): thông tin và quan hệ không chỉ được truyền bằng trình bày.
- [W3C WCAG 2.2 — 1.3.2 Meaningful Sequence](https://www.w3.org/TR/WCAG22/#meaningful-sequence): thứ tự đọc/điều hướng phải giữ nguyên ý nghĩa.
- [W3C WCAG 2.2 — 2.4.6 Headings and Labels](https://www.w3.org/TR/WCAG22/#headings-and-labels): heading và nhãn mô tả chủ đề/mục đích.
- [W3C WCAG 2.2 — 2.4.4 Link Purpose](https://www.w3.org/TR/WCAG22/#link-purpose-in-context): mục đích của liên kết có thể được xác định từ tên/ngữ cảnh.
- [W3C WCAG 2.2 — 1.1.1 Non-text Content](https://www.w3.org/TR/WCAG22/#non-text-content): văn bản thay thế cho nội dung phi văn bản.
- [W3C WCAG 2.2 — 1.4.3 Contrast (Minimum)](https://www.w3.org/TR/WCAG22/#contrast-minimum): kiểm tra tương phản chữ/nền.
- [Can I Email](https://www.caniemail.com/): tra cứu hỗ trợ thuộc tính, phần tử và tính năng CSS trong từng email client; **không coi số liệu hỗ trợ là bất biến**, hãy kiểm thử phiên bản thực tế.
- [RFC 2046 — Multipurpose Internet Mail Extensions (MIME) Part Two](https://www.rfc-editor.org/rfc/rfc2046): `multipart/alternative` và cách gửi các phiên bản nội dung thay thế trong email.

**Lưu ý:** WCAG là nguồn nguyên tắc khả năng tiếp cận có giá trị khi thiết kế nội dung HTML; việc một email cụ thể có được đánh giá theo tiêu chí nào trong một hệ thống hay quy định nhất định còn tùy bối cảnh. Các quy tắc về email client cần xác minh bằng **test email được gửi thật**, không chỉ một file mở trong browser.

## Ghi nhớ

- **Thông điệp phải có nghĩa khi bỏ hết CSS.** Dùng `h1` cho chủ đề chính, `h2` cho phần chính, `p` cho các ý hoàn chỉnh và `ul`/`ol` cho danh sách.
- **Thứ tự đọc bắt đầu từ HTML source/DOM.** Đừng dùng CSS đổi vị trí để “chữa” một chuỗi nguồn sai; khi hai cột xếp thành một, các ý vẫn phải đi đúng trình tự.
- **Bảng layout khác bảng dữ liệu.** Dùng `role="presentation"` cho bảng chỉ nhằm dàn trang nếu client hỗ trợ; giữ `caption`/`th` cho bảng số liệu thật. Ít bảng lồng và một cột là nền vững chắc.
- **Link phải tự giải thích.** Dùng `<a href>` có tên hành động rõ; không dựa vào “bấm đây”, hình nút hoặc JavaScript trong email.
- **Ảnh/CSS có thể không tải.** Ngày giờ, điều kiện và CTA phải là văn bản HTML; `alt` mô tả thông tin ảnh theo ngữ cảnh, ảnh trang trí có thể `alt=""`.
- **Dark mode, zoom và font thay thế có thể đổi giao diện.** Tránh chỉ dùng màu để cảnh báo, chữ quá nhỏ, chiều cao cố định và điều hướng dựa vào “bên trái/bên phải”.
- **Tránh nhân đôi bản desktop/mobile hoặc ẩn dữ liệu quan trọng trong preheader.** Email client có thể bỏ style/ARIA, khiến nội dung lặp hoặc mất.
- **Gửi `text/plain` tương đương `text/html` khi phù hợp** qua `multipart/alternative`; phải giữ cùng ngày giờ, URL, hướng dẫn và thông tin hỗ trợ.
- **Kiểm thử email được gửi thực tế** trên desktop, mobile, ảnh bị chặn, dark mode, zoom, bàn phím, screen reader và plain text. Một preview đẹp không đủ để chứng minh thứ tự đọc và khả năng tiếp cận.
