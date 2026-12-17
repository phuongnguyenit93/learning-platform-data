# Xác định tập HTML được hỗ trợ theo email client và giới hạn của script hoặc điều khiển tương tác

Một email HTML có thể trông giống một trang web, nhưng người nhận không nhất thiết xem nó bằng trình duyệt thông thường. Thư có thể được mở bằng ứng dụng trên máy tính, ứng dụng di động hoặc webmail; mỗi môi trường lọc HTML, hỗ trợ CSS và tải hình ảnh theo cách khác nhau. Một email được thiết kế đẹp trên một máy vẫn có thể vỡ bố cục, mất nút bấm hoặc chỉ còn văn bản trên máy khác.

Trong mô-đun **WEB_HTML**, chương **HTML email** mở rộng kiến thức về tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận sang môi trường có giới hạn hỗ trợ nghiêm ngặt hơn. Mục tiêu của bài này là biết **chọn tập HTML/CSS phù hợp**, nhận diện **giới hạn của JavaScript và điều khiển tương tác**, rồi xây dựng thông điệp vẫn đọc và thao tác được khi ảnh, CSS hoặc tài nguyên mạng không hoạt động.

## 1. Email client không phải trình duyệt web đầy đủ

**Email client** là phần mềm hoặc dịch vụ dùng để nhận và đọc thư. Ví dụ:

- Gmail trên web hoặc ứng dụng di động.
- Outlook dành cho Windows, Outlook trên web và các phiên bản Outlook mới.
- Apple Mail trên macOS và iOS.
- Những ứng dụng/webmail khác như Yahoo Mail.

Đằng sau giao diện có thể là các bộ máy kết xuất khác nhau. Chẳng hạn, **Outlook classic trên Windows** có lịch sử dùng bộ máy kết xuất dựa trên Microsoft Word, nên nhiều kỹ thuật CSS hiện đại có thể hoạt động khác với một trình duyệt thông thường. Apple Mail sử dụng công nghệ kết xuất web với hỗ trợ CSS rộng hơn ở nhiều trường hợp. Webmail như Gmail hoặc Outlook trên web còn có lớp **lọc và xử lý nội dung email**.

**Không có một “chuẩn HTML email” duy nhất bảo đảm mọi client hiển thị như nhau.** Hỗ trợ có thể thay đổi theo phiên bản, nền tảng, chế độ xem, chính sách tổ chức và cách nhà cung cấp xử lý thư. Vì vậy, bảng tương thích chỉ là điểm bắt đầu; cần kiểm tra trên các email client mà người nhận thực sự sử dụng.

### Chuỗi xử lý trước khi người nhận thấy email

~~~text
Ứng dụng gửi thư
    ↓ tạo nội dung HTML và bản text/plain
Máy chủ hoặc dịch vụ gửi email
    ↓ đóng gói MIME, gửi qua mạng
Nhà cung cấp hộp thư
    ↓ có thể lọc, sửa hoặc chặn thành phần rủi ro
Email client của người nhận
    ↓ giải mã, phân tích HTML, áp dụng CSS được hỗ trợ
Người nhận nhìn thấy nội dung, liên kết và hình ảnh nếu được cho phép tải
~~~

HTML trong thư đi qua nhiều bước, nên không thể dựa vào việc “mở được trong Chrome” để kết luận rằng email sẽ hiển thị đúng trong hộp thư.

**Hệ quả quan trọng:** thư cần có nội dung chính ngay khi được mở, không phụ thuộc vào JavaScript để gọi API, tạo DOM hoặc dựng nút hành động. Những phần có thể thất bại như ảnh ngoài, font web và CSS nâng cao phải là phần bổ trợ.

## 2. Phân loại khả năng hỗ trợ theo mức độ tin cậy

Bảng sau dùng để **định hướng thiết kế**, không khẳng định mọi phiên bản đều có cùng hành vi:

| Thành phần/kỹ thuật | Khả năng dùng trên nhiều email client | Cách tiếp cận |
| --- | --- | --- |
| Văn bản, tiêu đề, đoạn, nhấn mạnh, liên kết `<a>` | Tương đối tin cậy | Đặt thông điệp và CTA chính bằng văn bản HTML thông thường. |
| Bảng `<table>`, hàng, ô `<tr>`/`<td>` | Rộng rãi trong email truyền thống | Dùng bảng cho bố cục khi cần tương thích nhiều môi trường. |
| CSS đơn giản viết trực tiếp trong `style` của phần tử | Thường tin cậy hơn CSS nâng cao | Ưu tiên màu, cỡ chữ, khoảng cách, nền và viền cơ bản. |
| `<style>` ở `<head>`, selector, media query | Có hỗ trợ ở nhiều client nhưng khác nhau | Dùng để tăng cường, không làm điều kiện bắt buộc để đọc được thư. |
| Flexbox, Grid, `position`, hiệu ứng phức tạp | Khả năng tương thích không đồng đều | Tránh làm nền tảng duy nhất của bố cục quan trọng. |
| Hình ảnh `<img>` | Phổ biến, nhưng ảnh từ xa có thể bị chặn hoặc tải muộn | Có `alt`, kích thước và văn bản quan trọng bên ngoài ảnh. |
| Ảnh nền bằng CSS, SVG, font web | Phụ thuộc client/cấu hình | Có màu nền, font dự phòng và phương án thay thế. |
| GIF động | Có thể hiện động hoặc chỉ hiện khung đầu | Đảm bảo khung đầu đã truyền tải thông tin cần thiết. |
| Video, iframe, nội dung nhúng | Hỗ trợ rất hạn chế hoặc bị loại bỏ | Dùng ảnh đại diện và liên kết tới trang web để xem. |
| JavaScript, event handler, trình xử lý click | Thường bị loại bỏ, chặn hoặc không chạy | Không xây dựng chức năng email dựa vào script. |
| Biểu mẫu `<form>`, `<input>`, `<select>`, `<button>` | Không nhất quán; nhiều client vô hiệu hóa hoặc biến đổi | Đưa người nhận tới biểu mẫu trên website qua liên kết. |
| Tương tác dựa trên `:checked`, `<details>` hoặc CSS hack | Chỉ hoạt động ở một số client | Xem là cải tiến tùy chọn và luôn có nội dung dự phòng. |

Các thẻ ngữ nghĩa như `<h1>`, `<p>` và `<a>` vẫn có ích để tổ chức nội dung. Tuy nhiên, hệ thống email có thể chỉnh sửa cấu trúc DOM, nên cần kiểm tra khả năng đọc bằng công cụ hỗ trợ và không mặc định mọi thuộc tính ARIA hoặc CSS đều được giữ nguyên.

### Thế nào là “tập HTML tối thiểu” đủ dùng?

Đối với email thông báo, tập thường đáp ứng phần lớn nhu cầu là:

- Phần văn bản có **tiêu đề rõ ràng, đoạn mô tả, thông tin cốt lõi và liên kết**.
- **Bảng để sắp xếp bố cục**, kết hợp thuộc tính HTML cơ bản và CSS inline.
- **Ảnh chỉ mang vai trò bổ trợ**, với `alt` hữu ích và kích thước khai báo sẵn.
- **Liên kết HTTPS tuyệt đối** tới trang thực hiện hành động; email không cần điều khiển nhập liệu nội bộ.
- **Bản plain text** để đọc được khi HTML không được hỗ trợ hoặc người nhận chọn chế độ văn bản.

Đây là cách đặt ưu tiên: **nội dung có thể đọc và hành động được trước**, hình thức nâng cao sau.

## 3. Vì sao bảng vẫn được dùng cho layout email?

Trong trang web hiện đại, Grid và Flexbox thường phù hợp hơn để dàn trang. Nhưng trong HTML email, một số client — đặc biệt nhóm Outlook classic trên Windows — không hỗ trợ CSS bố cục hiện đại nhất quán. Bảng HTML vì thế vẫn là lựa chọn thực dụng để định chiều rộng và căn hàng/cột.

Ví dụ cấu trúc một cột:

~~~html
<table
  role="presentation"
  width="100%"
  cellpadding="0"
  cellspacing="0"
  border="0"
>
  <tr>
    <td align="center">
      <table
        role="presentation"
        width="600"
        cellpadding="0"
        cellspacing="0"
        border="0"
        style="width:100%; max-width:600px;"
      >
        <tr>
          <td style="padding:24px;">
            <h1 style="margin:0; font-size:24px; line-height:32px;">
              Thông báo từ thư viện
            </h1>
            <p style="font-size:16px; line-height:24px;">
              Buổi học bắt đầu lúc 09:00 thứ Bảy.
            </p>
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
~~~

Cần hiểu những thuộc tính sau:

- `cellpadding="0"`, `cellspacing="0"`, `border="0"` giảm khác biệt mặc định của bảng giữa các client.
- `width` và `align` là thuộc tính trình bày truyền thống; có thể dùng làm **fallback** bên cạnh CSS.
- `role="presentation"` thông báo đây là bảng chỉ dùng để dàn trang, không phải bảng dữ liệu. Đặt vai trò này cho **bảng bố cục**; bảng biểu diễn dữ liệu thực vẫn cần cấu trúc header, ô dữ liệu và mô tả phù hợp.
- `max-width:600px` giúp giảm độ rộng trong các client hỗ trợ; **không bảo đảm** mọi Outlook classic đều co theo ý muốn, nên cần kiểm tra ở màn hình nhỏ.
- Số 600 px là ví dụ thiết kế thông dụng, không phải giới hạn bắt buộc của HTML email.

**Không dùng bảng bố cục để thay thế ý nghĩa nội dung.** Trong ô vẫn nên có tiêu đề, đoạn văn, danh sách và liên kết thực sự; tránh biến cả email thành một tấm ảnh hoặc một lưới ô khiến thứ tự đọc khó hiểu.

## 4. CSS: viết inline trước, nâng cao có điều kiện

Nhiều trình soạn email sử dụng CSS inline để giảm phụ thuộc vào cách client xử lý `<head>` hoặc bộ chọn CSS:

~~~html
<p
  style="margin:0 0 16px; font-family:Arial,sans-serif;
         font-size:16px; line-height:24px; color:#1f2937;"
>
  Lịch sinh hoạt được cập nhật trong tài khoản của bạn.
</p>
~~~

Những thuộc tính cơ bản như `font-family`, `font-size`, `line-height`, `color`, `background-color`, `padding` và `border` thường là nền tảng dễ kiểm soát hơn. Tuy vậy, **ngay cả CSS inline cũng có thể bị một client bỏ qua hoặc xử lý khác**; vì thế, cần tránh phụ thuộc vào một thuộc tính duy nhất để nội dung tồn tại.

### Media query là lớp cải tiến

Nếu client hỗ trợ CSS trong `<head>` và media query, ta có thể điều chỉnh khoảng cách cho điện thoại:

~~~html
<style>
  @media screen and (max-width: 600px) {
    .email-padding {
      padding: 16px !important;
    }
  }
</style>
~~~

Tuy nhiên, khi media query bị bỏ qua, email vẫn phải đọc được nhờ bố cục cơ bản. Có thể thiết kế một cột co giãn từ đầu, dùng `width="100%"`, kích thước ảnh phù hợp và các đoạn văn ngắn để giảm nhu cầu phụ thuộc vào CSS nâng cao.

### Web font và dark mode

Email client có thể không tải font tùy chỉnh. Luôn khai báo font dự phòng:

~~~html
<td style="font-family:Arial,Helvetica,sans-serif;">
  Nội dung bằng tiếng Việt có dấu.
</td>
~~~

Ở chế độ **dark mode**, một số client tự đổi màu nền và màu chữ; client khác giữ nguyên hoặc biến đổi một phần. Các meta tag hay media query dành cho dark mode không tạo bảo đảm trên tất cả nền tảng. Hãy kiểm tra **độ tương phản** ở cả giao diện sáng/tối, tránh đặt thông tin quan trọng trong ảnh nền khó nhìn, và đừng trông chờ màu nền thuần CSS luôn được giữ.

## 5. Một email HTML mẫu có fallback hữu ích

Ví dụ dưới đây là **phần HTML của email** thông báo một buổi học. Nó dùng bảng cho bố cục, CSS inline, văn bản chính nằm ngoài ảnh và CTA là một liên kết. Các URL dùng miền ví dụ; khi gửi thật, phải thay bằng URL HTTPS hợp lệ thuộc hệ thống của bạn.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thư xác nhận tham gia</title>
</head>
<body
  style="margin:0; padding:0; background-color:#f3f4f6;"
>
  <table
    role="presentation"
    width="100%"
    border="0"
    cellpadding="0"
    cellspacing="0"
    bgcolor="#f3f4f6"
    style="width:100%; background-color:#f3f4f6;"
  >
    <tr>
      <td align="center" style="padding:24px 12px;">
        <table
          role="presentation"
          width="600"
          border="0"
          cellpadding="0"
          cellspacing="0"
          bgcolor="#ffffff"
          style="width:100%; max-width:600px; background-color:#ffffff;"
        >
          <tr>
            <td style="padding:24px 24px 12px;">
              <h1
                style="margin:0; font-family:Arial,sans-serif;
                       font-size:24px; line-height:32px; color:#172554;"
              >
                Xác nhận đăng ký buổi học HTML
              </h1>
            </td>
          </tr>
          <tr>
            <td style="padding:0 24px;">
              <img
                src="https://example.org/email/lop-hoc.jpg"
                width="552"
                height="276"
                alt="Người học thực hành HTML trong lớp"
                style="display:block; width:100%; max-width:552px;
                       height:auto; border:0;"
              >
            </td>
          </tr>
          <tr>
            <td
              style="padding:20px 24px 12px;
                     font-family:Arial,sans-serif;
                     font-size:16px; line-height:24px; color:#1f2937;"
            >
              <p style="margin:0 0 12px;">
                Bạn đã đăng ký tham gia buổi hướng dẫn HTML.
              </p>
              <p style="margin:0 0 12px;">
                <strong>Thời gian:</strong> Thứ Bảy, 09:00–11:00
              </p>
              <p style="margin:0;">
                <strong>Địa điểm:</strong> Phòng học số 2, thư viện.
              </p>
            </td>
          </tr>
          <tr>
            <td style="padding:12px 24px 24px;">
              <table
                role="presentation"
                border="0"
                cellpadding="0"
                cellspacing="0"
                bgcolor="#1d4ed8"
                style="background-color:#1d4ed8;"
              >
                <tr>
                  <td align="center" style="padding:14px 20px;">
                    <a
                      href="https://example.org/lich-hoc"
                      style="font-family:Arial,sans-serif;
                             font-size:16px; line-height:20px;
                             font-weight:bold; color:#ffffff;
                             text-decoration:none; display:inline-block;"
                    >
                      Xem lịch học
                    </a>
                  </td>
                </tr>
              </table>
              <p
                style="margin:14px 0 0; font-family:Arial,sans-serif;
                       font-size:14px; line-height:21px; color:#374151;"
              >
                Nếu nút không hoạt động, mở:
                <a
                  href="https://example.org/lich-hoc"
                  style="color:#1d4ed8; text-decoration:underline;"
                >https://example.org/lich-hoc</a>
              </p>
            </td>
          </tr>
          <tr>
            <td
              style="padding:18px 24px; font-family:Arial,sans-serif;
                     font-size:13px; line-height:20px; color:#4b5563;
                     border-top:1px solid #e5e7eb;"
            >
              Bạn nhận được thư này vì đã đăng ký buổi học.
              Nếu cần hỗ trợ, vui lòng liên hệ ban tổ chức
              qua kênh liên hệ chính thức.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
~~~

**Vì sao ví dụ này có khả năng chịu lỗi tốt?**

1. Nội dung thiết yếu (buổi học, thời gian, địa điểm) ở dạng văn bản; chặn ảnh vẫn không làm mất thông tin.
2. Ảnh có `alt`, `width`, `height` và style co giãn để giảm khoảng trống bất định khi hình tải chậm hoặc bị chặn.
3. Nút hành động là **`<a href>` thật** nằm trong một bảng nhỏ có nền, giúp cung cấp vùng nhấn rõ ràng. Nếu client bỏ qua màu nền hoặc một số CSS, văn bản liên kết vẫn còn.
4. Bên dưới CTA có thêm liên kết văn bản dễ nhận biết; một số client có thể tự thay đổi hình thức nút, nhưng URL vẫn hiển thị.
5. Không dùng JavaScript, `onclick`, `iframe` hay biểu mẫu nhúng.
6. Phần HTML có tiêu đề và đoạn văn thật, với `lang="vi"` và cấu trúc dễ hiểu; nhiều email client có thể sửa hoặc giản lược thuộc tính, nên vẫn phải thử với công cụ hỗ trợ.

**Giới hạn cần nhớ:** Outlook classic trên Windows có thể không tôn trọng toàn bộ `max-width`, `display:inline-block` hoặc padding của liên kết, và nhiều client đổi màu khi ở dark mode. Nếu thiết kế yêu cầu chiều rộng hoặc hình dạng nút giống nhau đến từng pixel, nhóm phát triển có thể phải dùng các kỹ thuật riêng theo client (ví dụ conditional comment cho Outlook classic) và thử thực tế. Đó là yêu cầu tương thích bổ sung, không phải điều kiện để hiểu và áp dụng mẫu một cột trên.

## 6. JavaScript và event handler không phải nền tảng của email

Trong trang web, đoạn mã sau có thể tạo tương tác:

~~~html
<button type="button" onclick="alert('Đã xác nhận!')">
  Xác nhận
</button>
~~~

Trong email, thuộc tính `onclick` thường bị xóa, vô hiệu hóa hoặc không thực thi. Tương tự, nội dung trong `<script>`, yêu cầu `fetch()`, mã gắn sự kiện bằng JavaScript, WebSocket hay thao tác `localStorage` **không phải những khả năng có thể dựa vào**. Đây là giới hạn bảo mật có chủ đích: người nhận không nên phải chạy mã tùy ý từ người gửi chỉ để đọc thư.

**Cách làm phù hợp là chuyển tương tác sang website:**

~~~html
<p>Vui lòng xác nhận lịch tham gia trên website.</p>
<a href="https://example.org/xac-nhan">
  Mở trang xác nhận
</a>
~~~

Trang đích có thể dùng JavaScript, biểu mẫu, xác thực và xử lý trạng thái phù hợp theo chính sách của ứng dụng. Email chỉ cần truyền đạt mục đích và cung cấp liên kết điều hướng rõ ràng.

### Không biến cả email thành ứng dụng web

Các mẫu như hộp thoại mở/đóng bằng JavaScript, danh sách cập nhật trực tiếp từ API, bản đồ tương tác hoặc bộ đếm ngược chạy bằng script không nên được coi là chức năng của email. Nếu dữ liệu có thể thay đổi sau lúc gửi, hãy ghi rõ **thời điểm thông tin được chốt** hoặc đưa liên kết đến trang luôn cập nhật.

Ví dụ:

> Tại thời điểm gửi email, còn 12 chỗ. Xem số chỗ hiện tại tại trang đăng ký.

Cách diễn đạt này tránh làm người nhận hiểu nhầm số liệu trong email là dữ liệu thời gian thực.

## 7. Giới hạn của biểu mẫu và các điều khiển tương tác

Một số ứng dụng email có thể hỗ trợ một phần biểu mẫu hoặc tương tác CSS, nhưng **không thể suy ra hỗ trợ chung từ một client duy nhất**. Các trường hợp đáng chú ý:

| Thành phần | Rủi ro khi đưa vào email | Cách thay thế |
| --- | --- | --- |
| `<form action>`, `<input>`, `<select>` | Bị chặn, không gửi được hoặc hoạt động khác nhau | Nút liên kết tới biểu mẫu trên website. |
| `<button>` với JavaScript | Không có trình xử lý sự kiện | `<a href>` có nội dung hành động rõ ràng. |
| `<details>`/`<summary>` | Có client hỗ trợ, có client bỏ tương tác hoặc hiển thị khác | Để thông tin quan trọng luôn hiển thị; thêm liên kết “Đọc thêm”. |
| CSS checkbox hack (`:checked`) | Client có thể xóa input/selector hoặc không cập nhật trạng thái | Chỉ dùng như nâng cao nếu có fallback được kiểm thử. |
| `<iframe>`, video nhúng | Có thể bị xóa hoặc hiện khung trống | Ảnh minh họa và liên kết mở video/trang trong trình duyệt. |
| Ứng dụng email có công nghệ tương tác riêng | Chỉ có hiệu lực trong hệ sinh thái/quy tắc tương ứng | Thiết kế phiên bản HTML thường dùng được khi tính năng đặc thù không sẵn có. |

Có những công nghệ đặc thù cho phép email tương tác trên một nhóm client đủ điều kiện (ví dụ hệ sinh thái AMP for Email). Chúng có quy tắc, kiểm duyệt, khả năng hỗ trợ và **nội dung HTML dự phòng** riêng. Không được đồng nhất chúng với việc chèn JavaScript thông thường vào MIME `text/html`.

### Tương tác cần nhận diện được và dễ tiếp cận

Một liên kết hành động nên mô tả **đích đến hoặc kết quả**, chẳng hạn “Xem lịch học” hay “Mở biểu mẫu xác nhận”, thay vì chỉ ghi “Bấm vào đây”. Đừng phụ thuộc duy nhất vào màu sắc, `:hover` hoặc ảnh chứa chữ để truyền tải trạng thái. Nên dùng chữ có kích thước đọc được, tương phản đủ cao và vùng nhấn thuận tiện trên màn hình cảm ứng.

## 8. Ảnh, video, tài nguyên từ xa và trạng thái bị chặn

Email client có thể không tải ảnh từ máy chủ bên ngoài cho đến khi người đọc cho phép. Một số dịch vụ còn sử dụng máy chủ trung gian để tải hoặc lưu đệm ảnh. Vì vậy, cả **ảnh hiển thị được** lẫn **thời điểm ảnh được tải** đều không nên là giả định bắt buộc.

### Ảnh

~~~html
<img
  src="https://example.org/email/thu-vien.jpg"
  width="560"
  height="280"
  alt="Khu vực đọc sách mới của thư viện"
  style="display:block; width:100%; max-width:560px;
         height:auto; border:0;"
>
~~~

Các điểm cần kiểm tra:

- URL ảnh thường cần là **địa chỉ tuyệt đối có thể truy cập công khai qua HTTPS**; đường dẫn tương đối như `/images/hero.jpg` không phù hợp để người nhận ở hộp thư khác truy cập.
- `alt` diễn đạt ý nghĩa nếu ảnh không hiện. Với ảnh thuần trang trí, dùng `alt=""` để tránh lặp nội dung.
- Khai báo kích thước và CSS phù hợp để bố cục dự đoán được. Việc client có dành đúng không gian khi ảnh bị chặn còn phụ thuộc khả năng hỗ trợ.
- Không đưa **mã xác nhận, lịch học, giá hoặc lời kêu gọi hành động duy nhất** vào trong ảnh.
- Ảnh nhúng qua CID, ảnh dữ liệu `data:` hoặc SVG có mức hỗ trợ khác nhau giữa các client; cần kiểm thử trước khi chọn.
- Nếu dùng GIF động, kiểm tra khung đầu; không giả định mọi ứng dụng phát toàn bộ animation.

### Video và nội dung ngoài

Thay vì chèn `<video>` hay `<iframe>` rồi mong mọi người xem được, cung cấp **ảnh poster** có liên kết:

~~~html
<a href="https://example.org/video-gioi-thieu">
  <img
    src="https://example.org/email/video-poster.jpg"
    width="560"
    height="315"
    alt="Xem video giới thiệu buổi học HTML trên website"
    style="display:block; max-width:100%; height:auto; border:0;"
  >
</a>
<p>
  <a href="https://example.org/video-gioi-thieu">
    Xem video giới thiệu
  </a>
</p>
~~~

Khi ảnh bị chặn, người đọc vẫn có liên kết văn bản. Nếu thêm biểu tượng “play” vào ảnh, hãy bảo đảm nút liên kết bên dưới không bị lược bỏ.

### Font và hình nền

Thư viện font bên ngoài có thể không tải được hoặc client chặn các khai báo `@font-face`. Ảnh nền CSS cũng không đồng nhất. Dùng font hệ thống và màu nền đơn giản làm dự phòng. Với banner quan trọng, nên đặt văn bản bằng HTML bên ngoài hình nền thay vì “vẽ” chữ vào ảnh.

## 9. Bản `text/plain` và MIME là một phần của khả năng chịu lỗi

Một email HTML gửi đi thường không chỉ là một tệp `.html`. Hệ thống gửi thư đóng gói nội dung theo **MIME**, trong đó có thể có:

~~~text
multipart/alternative
├── text/plain; charset=UTF-8
└── text/html; charset=UTF-8
~~~

Đây là mô hình khái niệm, **không phải một thông điệp MIME hoàn chỉnh**. Thực tế còn có MIME boundary và Content-Transfer-Encoding do thư viện gửi mail tạo ra. Với `multipart/alternative`, các phần là **cách biểu diễn thay thế của cùng thông điệp**, không phải hai email riêng. Nên gửi bản plain text trước và HTML sau, để client chọn biến thể phù hợp.

Ví dụ bản plain text tương ứng với email mẫu:

~~~text
XÁC NHẬN ĐĂNG KÝ BUỔI HỌC HTML

Bạn đã đăng ký tham gia buổi hướng dẫn HTML.
Thời gian: Thứ Bảy, 09:00–11:00
Địa điểm: Phòng học số 2, thư viện.

Xem lịch học:
https://example.org/lich-hoc

Bạn nhận được thư này vì đã đăng ký buổi học.
~~~

Bản text này vẫn có thời gian, địa điểm và URL để người nhận hoàn thành mục đích. Không cần tái tạo màu sắc hay bảng. Không nên chỉ bỏ toàn bộ tag HTML bằng regex để tạo bản plain text, vì có thể mất thứ tự đọc, nhãn liên kết hoặc nội dung `alt`. Hãy tạo nội dung text có ý nghĩa từ cùng dữ liệu gửi.

Đối với tiếng Việt, cấu hình mã hóa UTF-8 cho các phần MIME, tiêu đề và nội dung theo thư viện gửi mail. Khai báo `<meta charset="utf-8">` trong HTML **không thay thế** charset/MIME của email.

## 10. Xây ma trận kiểm thử theo người nhận

Không thể chọn client chỉ từ tên gọi “Outlook” hoặc “Gmail”: mỗi sản phẩm có phiên bản web, desktop, mobile và chính sách khác nhau. Kiểm thử bắt đầu từ **nhóm người nhận mục tiêu**, sau đó ghi cụ thể nền tảng và phiên bản:

| Nhóm cần thử | Trọng tâm kiểm tra |
| --- | --- |
| Outlook classic trên Windows | Bảng lồng nhau, chiều rộng, padding, nền của nút, ảnh và CSS không được hỗ trợ. |
| Outlook mới / Outlook trên web | CSS bị lọc, bố cục, màu sắc và liên kết ở giao diện web. |
| Gmail trên web | CSS giữ lại sau lọc, ảnh và liên kết, dark mode nếu dùng. |
| Gmail trên Android/iOS | Cột có co vừa màn hình, cỡ chữ, vùng nhấn, hình ảnh bị chặn. |
| Apple Mail trên macOS/iOS | Bố cục, media query, dark mode, font dự phòng và trợ năng. |
| Webmail/ứng dụng khác của người nhận | Cách xử lý những thẻ và CSS quan trọng với chiến dịch thực tế. |

**Quy trình kiểm thử lặp lại:**

1. **Bản cơ bản:** gửi email thử thực tế qua hệ thống gửi, xác nhận chữ tiếng Việt, ngắt dòng, thứ tự đọc, tiêu đề, liên kết và nút CTA.
2. **Hình ảnh bị chặn:** tắt tải ảnh từ xa nếu client có tùy chọn; kiểm tra `alt`, khoảng trống và việc còn đọc đủ nội dung chính.
3. **Màn hình nhỏ:** mở trên điện thoại; không có cuộn ngang gây khó đọc, nút và liên kết đủ dễ nhấn.
4. **CSS khác nhau:** kiểm tra trong các client có bộ máy kết xuất khác; nếu có CSS nâng cao, tắt hoặc giả lập không áp dụng nó để xác minh fallback.
5. **Dark mode:** quan sát văn bản, màu nền, nút, logo và ảnh trong chế độ sáng/tối.
6. **Trợ năng:** kiểm tra với phóng to chữ, đọc bằng trình đọc màn hình khi có điều kiện; xác nhận nhãn liên kết rõ nghĩa và thứ tự đọc hợp lý.
7. **Bản text/plain:** mở phần văn bản thuần hoặc kiểm tra nội dung MIME của thư thử; xác minh có URL, thời gian và thông tin hành động.
8. **Liên kết thật:** nhấp vào CTA, kiểm tra URL HTTPS, trang đích, các tham số và trường hợp người dùng chưa đăng nhập.

Có thể dùng dịch vụ kiểm thử hiển thị email hoặc gửi trực tiếp tới các hộp thư mẫu. Ảnh chụp các client giúp phát hiện lỗi trình bày; **kiểm tra tương tác và khả năng tiếp cận thực tế** vẫn cần khi sản phẩm đặt nặng các yêu cầu đó.

### Không gán nhãn “hỗ trợ” chỉ vì thẻ còn trong source

Một client có thể giữ `<button>` nhưng làm mất sự kiện click, giữ `<video>` nhưng không phát được, hoặc hiển thị khung iframe rỗng. Vì vậy cần phân biệt:

- **Được giữ lại** sau bước lọc HTML hay không.
- **Được vẽ ra** và trông như mong đợi hay không.
- **Có sử dụng được** (nhấp, điều hướng, nhập liệu) hay không.
- **Có phương án dự phòng** nếu bước trước thất bại hay không.

Bảng hỗ trợ thực tế nên ghi **client + phiên bản/nền tảng + điều kiện thử + kết quả hành vi**, thay vì dùng một dấu “✓” chung cho tất cả client.

## 11. Tình huống thực hành: thư mời đăng ký sự kiện

Nhóm của bạn muốn gửi thư mời học HTML. Bản thiết kế đầu tiên có:

- Một banner lớn chứa toàn bộ tên sự kiện, thời gian và địa chỉ.
- Hai cột thiết kế bằng CSS Grid.
- Nút `<button onclick="register()">Đăng ký</button>`.
- Một form yêu cầu nhập họ tên và số điện thoại ngay trong email.
- Video nhúng giải thích nội dung khóa học.

**Nhiệm vụ:**

1. Phân tích ít nhất bốn điểm có khả năng không hoạt động trên một số email client.
2. Đề xuất cấu trúc email một cột phù hợp nhiều client, chỉ rõ chỗ dùng bảng bố cục và chỗ dùng phần tử ngữ nghĩa.
3. Đổi thao tác đăng ký sang cơ chế đáng tin cậy và nêu điều kiện để URL có thể sử dụng.
4. Tạo phương án thay thế khi banner và video không tải được.
5. Chỉ ra dữ liệu tối thiểu cần có ở bản `text/plain`.
6. Lập một ma trận thử gồm ít nhất ba email client và hai điều kiện lỗi/khác biệt (ví dụ ảnh bị chặn và màn hình hẹp).

### Gợi ý tự đối chiếu

- **Vấn đề:** ảnh banner chứa chữ khiến người chặn ảnh mất toàn bộ thông tin; Grid không được hỗ trợ đồng đều; JavaScript trong `onclick` không chạy; form có thể bị vô hiệu hóa; video nhúng có thể không phát.
- **Cấu trúc:** dùng bảng một cột để bố cục, trong mỗi ô có tiêu đề, đoạn mô tả, thời gian, địa điểm và `<a href>` rõ nghĩa; CSS inline với font, màu và khoảng cách cơ bản.
- **Đăng ký:** liên kết tới biểu mẫu HTTPS trên website, không đặt mật khẩu hoặc dữ liệu nhạy cảm trực tiếp trong URL; trang đích xử lý nhập liệu và xác thực.
- **Media:** banner chỉ minh họa, có `alt` và văn bản sự kiện ở ngoài ảnh; video được thay bằng poster + liên kết văn bản.
- **Plain text:** tên sự kiện, thời gian, địa điểm, lời mời, URL đăng ký và thông tin liên hệ/hỗ trợ phù hợp.
- **Kiểm thử:** có thể chọn Outlook classic Windows, Gmail mobile và Apple Mail; kiểm tra ảnh bị chặn, dark mode, màn hình nhỏ và thao tác nhấp liên kết. Ghi nhận client/phiên bản thực tế thay vì tuyên bố tương thích tuyệt đối.

## Ghi nhớ

**HTML email là một môi trường kết xuất có ràng buộc riêng.** Bảng bố cục, HTML ngữ nghĩa cơ bản, CSS inline, ảnh có mô tả và **liên kết thật** tạo nền tảng tương thích tốt hơn cho nhiều client. JavaScript, biểu mẫu nhúng, iframe, video và các cách tạo tương tác đặc thù không phải khả năng có thể phụ thuộc trên mọi hộp thư. Hãy tạo **HTML có thể đọc độc lập với tài nguyên ngoài**, cung cấp **`text/plain` tương đương**, và kiểm thử từng client mục tiêu ở các điều kiện xấu như ảnh bị chặn, màn hình hẹp hoặc CSS bị giới hạn.
