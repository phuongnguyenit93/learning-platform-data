# Chú thích HTML và nội dung không được hiển thị trực tiếp

Khi mở một trang web, người đọc chỉ thấy một phần thông tin nằm trong tệp HTML. Một số nội dung phục vụ trình duyệt, một số được giữ lại để phát triển, và một số có thể nằm trong cây DOM nhưng không xuất hiện trên màn hình. Hiểu sự khác nhau giữa **mã nguồn**, **cấu trúc DOM** và **nội dung được hiển thị** giúp bạn đọc, viết và gỡ lỗi HTML chính xác hơn.

Trong chương **Cú pháp và lồng phần tử** của WEB_HTML, bài này tập trung vào cú pháp chú thích HTML (comment) và những trường hợp nội dung không xuất hiện trực tiếp trên trang. Kiến thức này hỗ trợ việc xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn hữu ích khi CSS hoặc JavaScript tải chậm hay không hoạt động.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Viết và nhận diện chú thích bằng cú pháp `<!-- ... -->`, biết nơi có thể đặt chú thích và cách tránh lỗi lồng chú thích.
- Phân biệt **chú thích không hiển thị** với **phần tử không hiển thị trực tiếp** như `meta`, `style`, `script`, `template`, phần tử có `hidden` và `input type="hidden"`.
- Giải thích vì sao một đoạn văn bản không xuất hiện trên trang nhưng vẫn có thể tồn tại trong mã nguồn hoặc DOM.
- Chọn cơ chế phù hợp khi muốn ghi chú cho người phát triển, cung cấp siêu dữ liệu, lưu mẫu giao diện hoặc ẩn một phần tử.
- Kiểm tra trang bằng trình duyệt và công cụ dành cho nhà phát triển mà không xem việc “không nhìn thấy” là một biện pháp bảo mật.

## 2. Chú thích HTML: ghi chú dành cho người đọc mã nguồn

Cú pháp chuẩn của chú thích HTML là:

~~~html
<!-- Đây là một chú thích HTML. -->
~~~

Trình duyệt nhận biết chú thích từ chuỗi mở `<!--` đến chuỗi đóng `-->`. Nội dung ở giữa không được hiển thị như văn bản của trang. Ví dụ:

~~~html
<main>
  <!-- Khu vực giới thiệu dịch vụ -->
  <h1>Thư viện cộng đồng</h1>

  <!-- Cập nhật thời gian khi lịch sinh hoạt được xác nhận. -->
  <p>Thư viện mở cửa từ 8 giờ đến 17 giờ.</p>
</main>
~~~

Hai câu trong chú thích chỉ dành cho người đọc mã nguồn. Người truy cập vẫn thấy tiêu đề và đoạn văn. Chú thích hữu ích để giải thích **lý do** của một quyết định khó hiểu, để lại ghi chú tạm thời, hoặc đánh dấu phần cần xem lại. Tuy nhiên, nếu một đoạn chữ có ý nghĩa với người sử dụng, hãy đặt nó trong phần tử hiển thị phù hợp, không để trong chú thích.

### Chú thích có thể trải qua nhiều dòng

~~~html
<!--
  Ghi chú dành cho nhóm biên tập:
  Kiểm tra lại lịch hoạt động trước khi phát hành phiên bản mới.
-->
<section aria-labelledby="lich">
  <h2 id="lich">Lịch hoạt động</h2>
  <p>Thứ Bảy: buổi đọc sách dành cho thiếu nhi.</p>
</section>
~~~

Đây vẫn là **một** chú thích. Dấu xuống dòng và khoảng trắng bên trong không biến các dòng thành nội dung hiển thị.

### Những giới hạn cú pháp cần nhớ

1. **Luôn có cả dấu mở và dấu đóng.** Nếu bỏ dấu `-->`, phần nội dung tiếp theo có thể bị phân tích thành chú thích cho đến khi trình duyệt gặp dấu kết thúc hoặc hết tài liệu.
2. **Không lồng chú thích.** Gặp `-->` đầu tiên, bộ phân tích sẽ kết thúc chú thích hiện tại, dù bạn đang hình dung có thêm một chú thích “bên trong”.
3. **Không đặt chuỗi `--` bên trong nội dung chú thích**, không chứa các chuỗi đặc biệt như `<!--` hoặc `-->`. Cách đơn giản nhất là viết chú thích bằng câu thông thường, không trang trí bằng nhiều dấu gạch nối liên tiếp.
4. **Không chèn chú thích giữa các ký tự tạo thành một thẻ hoặc một thuộc tính.** Hãy đặt chú thích giữa các phần tử, không đặt vào bên trong tên thẻ, tên thuộc tính hoặc giá trị thuộc tính.

Ví dụ có lỗi cố ý:

~~~html
<!-- SAI: cố lồng chú thích -->
<!-- Ghi chú ngoài <!-- Ghi chú trong --> Phần còn lại -->

<!-- SAI: chèn chú thích vào lúc đang viết thẻ -->
<a <!-- ghi chú --> href="/lien-he">Liên hệ</a>
~~~

Ở ví dụ đầu, dấu `-->` thứ nhất đã kết thúc chú thích, nên phần còn lại không còn được bảo vệ như mong đợi. Ở ví dụ thứ hai, phần tử `a` bị viết sai cú pháp. Cách sửa là dùng những chú thích **riêng biệt** ở bên ngoài thẻ:

~~~html
<!-- Liên kết đến trang liên hệ. -->
<a href="/lien-he">Liên hệ</a>
~~~

Bạn có thể tạm vô hiệu hóa một đoạn mã HTML bằng chú thích nếu bên trong không có chú thích khác:

~~~html
<!--
<p>Thông báo đang soạn, chưa sẵn sàng xuất bản.</p>
-->
<p>Thông báo hiện hành đã được xác nhận.</p>
~~~

Đây chỉ là cách tạm thời trong lúc biên tập. Không dùng chú thích để cất thông tin nhạy cảm hoặc để quản lý phiên bản lâu dài; hãy xóa mã không còn cần thiết và sử dụng hệ thống quản lý phiên bản khi phát triển dự án.

## 3. Những loại nội dung không được hiển thị trực tiếp

**Không hiển thị trực tiếp** không đồng nghĩa với **không tồn tại**. Cần xét mục đích của từng thành phần:

| Loại nội dung | Dùng để làm gì? | Người dùng có nhìn thấy trực tiếp không? |
| --- | --- | --- |
| `<!-- ... -->` | Ghi chú trong mã nguồn HTML. | Không hiển thị thành văn bản; vẫn có trong mã nguồn và thường là nút Comment trong DOM. |
| `<head>`, `<meta>` | Cung cấp siêu dữ liệu và chỉ dẫn cho trình duyệt, công cụ tìm kiếm. | Không tạo đoạn văn trong phần thân trang; một số thông tin ảnh hưởng đến hành vi của trang. |
| `<title>` | Đặt tên tài liệu. | Không thành nội dung `body`, nhưng thường xuất hiện ở **tab trình duyệt** và dấu trang. |
| `<style>` | Khai báo quy tắc CSS. | Mã CSS không hiện như chữ; quy tắc có thể thay đổi cách trang được trình bày. |
| `<script>` | Chứa hoặc tham chiếu đến JavaScript. | Mã script không hiện như chữ; khi chạy, nó có thể thay đổi nội dung và hành vi trang. |
| `<template>` | Giữ một mẫu cấu trúc HTML chưa kích hoạt. | Nội dung mẫu không được render cho đến khi ứng dụng sử dụng nó. |
| Thuộc tính `hidden` | Đánh dấu phần tử hiện chưa phù hợp để hiển thị. | Thông thường không được hiển thị và không được đưa vào cây trợ năng. |
| `<input type="hidden">` | Giữ giá trị trường biểu mẫu không có giao diện nhập trực tiếp. | Không có ô nhập nhìn thấy; giá trị có thể được gửi cùng biểu mẫu. |
| `<noscript>` | Cung cấp nội dung thay thế khi scripting bị tắt hoặc không được hỗ trợ. | **Có thể hiển thị** khi scripting không khả dụng; không phải nội dung luôn bị ẩn. |

### 3.1. Siêu dữ liệu trong `head`

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="Thông tin về lịch đọc sách của thư viện.">
    <title>Lịch đọc sách - Thư viện cộng đồng</title>
  </head>
  <body>
    <h1>Lịch đọc sách</h1>
    <p>Buổi đọc sách bắt đầu lúc 9 giờ sáng thứ Bảy.</p>
  </body>
</html>
~~~

Trong ví dụ này, nội dung chính trên trang là tiêu đề `h1` và đoạn `p`. Thẻ `meta` chỉ cung cấp thông tin cho trình duyệt và hệ thống xử lý tài liệu. Riêng `title` thường được hiển thị trên tab, dù không nằm trong phần thân trang. **Không nên nhầm “không nằm trong `body`” với “không có tác dụng”.**

### 3.2. `style` và `script`: có tác dụng dù mã không hiện như văn bản

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Giới thiệu thư viện</title>
    <style>
      h1 {
        font-size: 2rem;
      }
    </style>
  </head>
  <body>
    <h1>Chào mừng đến thư viện</h1>
    <script>
      console.log("Trang đã tải đoạn script này.");
    </script>
  </body>
</html>
~~~

Người đọc thấy tiêu đề, không thấy dòng khai báo CSS hay lệnh `console.log` như một đoạn văn. CSS có thể thay đổi hình thức của `h1`, còn JavaScript có thể chạy và tạo ra các thay đổi khác. Nếu CSS hoặc script tải thất bại, tiêu đề HTML vẫn có thể đọc được, miễn là nội dung cốt lõi không bị phụ thuộc vào việc JavaScript phải chạy trước.

Không dùng chú thích HTML bao ngoài `script` hoặc `style` để “vô hiệu hóa” một đoạn mã phức tạp, đặc biệt nếu mã đã chứa chuỗi ký tự đặc biệt. Cách rõ ràng hơn là xóa mã thừa hoặc thay đổi chính phần mã cần kiểm thử.

### 3.3. Thuộc tính `hidden`: phần tử vẫn có trong tài liệu

~~~html
<p>Nội dung đang được công bố.</p>
<p hidden>Nội dung thử nghiệm chưa muốn hiển thị.</p>
~~~

Đoạn `p` thứ hai vẫn có trong mã HTML và cây DOM nhưng thường không được hiển thị. `hidden` dành cho nội dung chưa phù hợp ở trạng thái hiện tại, không phải phương tiện bảo mật. CSS của tác giả có thể thay đổi cách hiển thị, và người có quyền truy cập mã nguồn vẫn đọc được nội dung. Theo mặc định, phần tử được ẩn bằng `hidden` cũng không được đưa tới người dùng trình đọc màn hình như nội dung bình thường.

Đừng nhầm `hidden` với `aria-hidden="true"`: thuộc tính ARIA ảnh hưởng đến khả năng công nghệ hỗ trợ tiếp cận phần tử, **không tự làm phần tử biến mất khỏi màn hình**. Tránh đặt `aria-hidden="true"` lên vùng có liên kết hoặc nút cần tương tác.

Một trường biểu mẫu ẩn lại có mục đích riêng:

~~~html
<form action="/dang-ky" method="post">
  <label for="ho-ten">Họ tên</label>
  <input id="ho-ten" name="hoTen" required>

  <input type="hidden" name="nguon" value="trang-thu-vien">
  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Người dùng chỉ thấy ô họ tên và nút gửi. Giá trị `nguon` vẫn có thể nằm trong dữ liệu biểu mẫu gửi đến máy chủ; người dùng có thể xem và sửa nó bằng công cụ phát triển. Vì vậy, máy chủ phải kiểm tra dữ liệu nhận được, kể cả dữ liệu từ trường ẩn. Mẫu này minh họa cấu trúc; đường dẫn `/dang-ky` chỉ hoạt động nếu ứng dụng có nơi nhận yêu cầu.

### 3.4. `template`: mẫu HTML chưa được đưa ra giao diện

~~~html
<template id="mau-su-kien">
  <article>
    <h2>Sự kiện mẫu</h2>
    <p>Nội dung này chưa xuất hiện trên trang.</p>
  </article>
</template>
~~~

Phần tử `template` chứa một mảnh cấu trúc HTML dự phòng. Trình duyệt phân tích nội dung mẫu và giữ nó trong `template.content`, một `DocumentFragment` không được render như nội dung hoạt động của trang. Nếu sau này JavaScript sao chép mẫu vào DOM đang hiển thị, nội dung mới có thể xuất hiện. Với thông tin quan trọng mà người truy cập phải đọc ngay, không nên chỉ đặt thông tin ấy trong `template`.

### 3.5. `noscript`: trường hợp ngoại lệ có thể hiển thị

~~~html
<p>Lịch hoạt động được cập nhật trực tiếp trong trang này.</p>
<noscript>
  <p>Trang vẫn đọc được khi JavaScript bị tắt.</p>
</noscript>
~~~

Khi scripting được bật trong tài liệu HTML, trình duyệt không hiển thị đoạn thay thế trong `noscript` như nội dung thông thường. Khi scripting bị tắt hoặc không được hỗ trợ, đoạn thay thế có thể xuất hiện. Điều này hữu ích để cung cấp chỉ dẫn dự phòng, nhưng cách thiết kế bền vững hơn là để sẵn nội dung thiết yếu và liên kết điều hướng trong HTML.

## 4. Ví dụ hoàn chỉnh: trang có chú thích, siêu dữ liệu và phần tử ẩn

Hãy lưu ví dụ sau thành `index.html` bằng UTF-8 và mở trực tiếp trong trình duyệt. Trang không cần tải tệp CSS, JavaScript hoặc hình ảnh ngoài.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="Chương trình ngày hội đọc sách.">
    <title>Ngày hội đọc sách - Chương trình</title>
  </head>
  <body>
    <!-- Liên kết bỏ qua điều hướng dành cho người dùng bàn phím. -->
    <a href="#noi-dung-chinh">Đến nội dung chính</a>

    <header>
      <h1>Ngày hội đọc sách</h1>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="#chuong-trinh">Chương trình</a></li>
          <li><a href="#tham-gia">Tham gia</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <section id="chuong-trinh">
        <h2>Chương trình</h2>
        <p>8 giờ 30: đón khách. 9 giờ: cùng đọc và trao đổi về sách.</p>
        <!-- Lịch minh họa; cập nhật từ thông tin đã xác nhận. -->
      </section>

      <section id="tham-gia">
        <h2>Tham gia</h2>
        <p>Khách tham dự có thể đến trực tiếp địa điểm tổ chức.</p>
        <p hidden>Đoạn mô tả thử nghiệm, hiện chưa sử dụng.</p>
      </section>

      <template id="mau-hoat-dong">
        <article>
          <h2>Hoạt động tương lai</h2>
          <p>Mẫu dành cho tính năng thêm hoạt động sau này.</p>
        </article>
      </template>

      <noscript>
        <p>Các thông tin và liên kết trên vẫn hoạt động khi tắt JavaScript.</p>
      </noscript>
    </main>

    <footer>
      <p>Ví dụ học tập về cú pháp HTML và nội dung không hiển thị.</p>
    </footer>
  </body>
</html>
~~~

Kết quả mong đợi khi mở trang:

- **Thấy trực tiếp:** tên ngày hội, danh sách hai liên kết, hai mục nội dung và phần chân trang.
- **Không thấy thành đoạn văn:** chú thích HTML; các chuỗi trong `meta`; đoạn `p hidden`; bài viết bên trong `template`.
- **Thấy ngoài phần thân:** tên tài liệu do `title` đặt trên tab của trình duyệt.
- **Tùy trạng thái scripting:** câu trong `noscript` xuất hiện khi scripting bị tắt/không được hỗ trợ.
- **Điều hướng vẫn dùng được:** liên kết `#chuong-trinh` dẫn đến `id="chuong-trinh"`, tương tự với `#tham-gia` và `#noi-dung-chinh`.

Trong ví dụ, mọi thông tin người học cần đọc đều nằm trong văn bản HTML hiển thị. Chú thích chỉ ghi lưu ý cho người bảo trì; `template` và `hidden` không chứa thông tin thiết yếu. Vì không cần tài nguyên ngoài, trang vẫn đọc và điều hướng được ngay cả khi mạng chậm hoặc khi JavaScript không hoạt động.

## 5. Vì sao không nhìn thấy không có nghĩa là không tồn tại?

Một trình duyệt thường xử lý trang theo các bước liên quan đến bài này:

1. **Đọc và phân tích mã HTML.** Bộ phân tích phân biệt thẻ mở, thẻ đóng, văn bản và chú thích; từ đó tạo cấu trúc DOM theo quy tắc của HTML.
2. **Tạo các nút tương ứng.** Chú thích thường trở thành nút kiểu `Comment`; văn bản hiển thị trở thành nút kiểu `Text`; phần tử như `p` hoặc `meta` trở thành nút kiểu `Element`. Nội dung `template` được giữ trong mảnh tài liệu riêng, không render trong trang.
3. **Xác định điều gì cần trình bày.** Chú thích không tạo hộp hiển thị; phần tử có `hidden` thường không được đưa vào kết quả trình bày; siêu dữ liệu trong `head` không trở thành đoạn văn. CSS có thể điều chỉnh cách hiển thị và JavaScript có thể thay đổi DOM.
4. **Cho phép người dùng tương tác.** Các liên kết HTML thật, được đặt trong nội dung hiển thị, vẫn cho phép di chuyển bằng chuột hoặc bàn phím mà không cần JavaScript.

Có ba cách quan sát khác nhau:

| Cách quan sát | Bạn có thể kiểm tra điều gì? |
| --- | --- |
| Giao diện trang | Nội dung cuối cùng đang hiển thị và các liên kết có hoạt động không. |
| **View Page Source** / Xem nguồn trang | Nội dung HTML ban đầu trình duyệt nhận được hoặc tệp HTML gốc, bao gồm chú thích và dữ liệu ẩn có trong mã nguồn. |
| **Developer Tools → Elements** | Cây DOM hiện tại sau khi trình duyệt phân tích và có thể sau khi JavaScript sửa đổi; có thể thấy chú thích, thuộc tính `hidden` và vùng `template`. |

**Lưu ý bảo mật:** mã HTML gửi tới trình duyệt không phải nơi để chứa mật khẩu, token truy cập, khóa API bí mật, dữ liệu cá nhân riêng tư hoặc thông tin bị giới hạn quyền xem. Chú thích, `hidden`, `template` và trường biểu mẫu ẩn chỉ thay đổi cách trình bày hoặc tương tác; chúng không kiểm soát quyền truy cập dữ liệu. Thông tin không được phép tiết lộ phải được xử lý và bảo vệ ở phía máy chủ trước khi gửi trang.

## 6. Lỗi thường gặp

| Cách viết hoặc suy nghĩ sai | Vì sao gây vấn đề? | Cách sửa |
| --- | --- | --- |
| Viết `<!--` nhưng quên `-->` | Nội dung tiếp theo có thể bị hiểu thành chú thích. | Kiểm tra đủ cặp dấu mở/đóng. |
| Lồng `<!-- ... -->` bên trong một chú thích khác | HTML không hỗ trợ chú thích lồng nhau; dấu đóng đầu tiên kết thúc chú thích. | Dùng từng chú thích riêng, không bọc cả vùng đã có chú thích. |
| Dùng nhiều dấu gạch nối `--` để trang trí chú thích | Vi phạm các giới hạn cú pháp nội dung chú thích. | Viết câu ghi chú ngắn gọn, không tạo đường kẻ bằng dấu gạch nối. |
| Đặt `<!-- ghi chú -->` giữa tên thẻ và thuộc tính của cùng một thẻ | Làm cú pháp của thẻ trở nên sai hoặc khó dự đoán khi phân tích. | Đặt chú thích **trước hoặc sau** phần tử hoàn chỉnh. |
| Nghĩ rằng `hidden` hoặc chú thích làm thông tin trở nên bí mật | Nội dung vẫn có thể bị đọc trong mã nguồn hoặc công cụ phát triển. | Không gửi dữ liệu nhạy cảm cho người không được phép nhận. |
| Đưa nội dung quan trọng vào `template` và không có đường hiển thị khác | Người dùng không thể thấy nội dung nếu không có mã kích hoạt mẫu. | Đưa thông tin thiết yếu vào HTML hiển thị; chỉ dùng mẫu cho tính năng bổ sung. |
| Dùng `aria-hidden="true"` để ẩn trực quan | Thuộc tính này không tự che phần tử trên màn hình. | Chọn `hidden` hoặc cơ chế CSS phù hợp theo mục tiêu hiển thị; cân nhắc tác động trợ năng. |
| Chỉ ghi hướng dẫn sử dụng trong chú thích | Người sử dụng và trình đọc màn hình không nhận được hướng dẫn. | Viết hướng dẫn cần thiết thành nội dung hiển thị trong phần thân. |

## 7. Thực hành và tự đối chiếu

### Bài tập A: dự đoán nội dung hiển thị

Không cần chạy mã ngay. Đọc đoạn sau và trả lời: (1) câu nào xuất hiện trong nội dung chính khi scripting bật? (2) câu nào sẽ xuất hiện thêm khi scripting tắt? (3) nội dung nào vẫn còn trong mã nguồn nhưng không hiện trực tiếp?

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Thông báo hoạt động</title>
  </head>
  <body>
    <!-- Ghi chú biên tập: kiểm tra giờ bắt đầu. -->
    <h1>Thông báo hoạt động</h1>
    <p>Buổi gặp mặt bắt đầu lúc 10 giờ.</p>
    <p hidden>Dòng thử nghiệm về thời gian.</p>
    <template id="mau-thong-bao">
      <p>Mẫu thông báo cho lần sau.</p>
    </template>
    <noscript><p>Không cần JavaScript để đọc thông báo.</p></noscript>
  </body>
</html>
~~~

### Bài tập B: sửa chú thích sai

Đoạn mã này cố giấu một phần giao diện nhưng có cú pháp chú thích lồng nhau:

~~~html
<!-- Khối thử nghiệm
  <section>
    <!-- Ghi chú về nội dung thử nghiệm -->
    <p>Nội dung chưa phát hành.</p>
  </section>
-->
<p>Nội dung đã phát hành.</p>
~~~

Hãy sửa bằng cách bỏ chú thích bên trong hoặc chuyển các ghi chú thành những chú thích tách biệt, sao cho chỉ đoạn `<p>Nội dung đã phát hành.</p>` xuất hiện trên trang.

### Bài tập C: kiểm chứng trong trình duyệt

Dùng tệp `index.html` ở mục 4 và lần lượt thực hiện:

1. Mở trang, đếm số mục điều hướng và nội dung `section` hiện ra.
2. Dùng **View Page Source** tìm chuỗi `<!--`, `hidden` và `template`.
3. Dùng **Developer Tools → Elements** tìm các phần tử này trong DOM; đối chiếu với trang đang hiển thị.
4. Nhấn Tab và Enter để kiểm tra liên kết **Đến nội dung chính**, **Chương trình** và **Tham gia**.
5. Thử tắt JavaScript bằng công cụ trình duyệt rồi tải lại trang; kiểm tra nội dung trong `noscript`. Vị trí tùy chọn tắt scripting có thể khác nhau giữa các trình duyệt.
6. Thêm một câu thiết yếu vào đoạn `p hidden`, sau đó quan sát rằng người dùng không thấy câu đó; chuyển câu ra đoạn `p` bình thường để khôi phục khả năng đọc.

### Gợi ý tự đối chiếu

- **Bài A:** Khi scripting bật, phần thân hiển thị `h1` và câu “Buổi gặp mặt bắt đầu lúc 10 giờ.”. Khi scripting tắt, câu trong `noscript` cũng có thể xuất hiện. Chú thích, đoạn có `hidden` và nội dung `template` không hiện trực tiếp. `title` đặt tên tab, không tạo tiêu đề trong `body`.
- **Bài B:** Có thể chuyển chú thích trong thành văn bản thường **nằm bên trong** một chú thích duy nhất (không chứa chuỗi `<!--` hay `-->` ở giữa), hoặc xóa toàn bộ khối thử nghiệm khỏi mã HTML. Mục tiêu là không còn đoạn đóng chú thích dư bên ngoài khiến HTML bị hiểu sai.
- **Bài C:** Hai mục điều hướng đến đúng hai `section`; nội dung vẫn đọc được khi JavaScript tắt. Câu thiết yếu phải nằm trong nội dung hiển thị nếu mọi người dùng đều cần đọc nó.

## 8. Ghi nhớ khi xây dựng tài liệu HTML

- [ ] Mỗi chú thích mở bằng `<!--` và đóng bằng `-->`; không lồng chú thích.
- [ ] Ghi chú lập trình phục vụ bảo trì; thông tin người dùng cần đọc nằm trong phần tử ngữ nghĩa hiển thị.
- [ ] Phân biệt `head`, `title`, `style`, `script` với nội dung hiển thị của `body`.
- [ ] Chỉ dùng `hidden` hoặc `template` cho đúng trạng thái và mục đích của nội dung.
- [ ] Không xem việc ẩn khỏi màn hình là biện pháp bảo mật.
- [ ] Nội dung chính và điều hướng vẫn có thể sử dụng ngay cả khi CSS hoặc JavaScript không hoạt động.

**Kết luận:** Chú thích HTML là một phần của **cú pháp tài liệu**, còn siêu dữ liệu, mã xử lý, mẫu và phần tử ẩn có mục đích riêng trong **cấu trúc và hoạt động của trang**. Khi biết phân biệt các trường hợp này, bạn sẽ viết HTML dễ bảo trì hơn, tránh lỗi phân tích cú pháp và bảo vệ trải nghiệm đọc của người dùng.
