# Thiết kế văn bản liên kết dễ hiểu khi đọc tách khỏi đoạn xung quanh

Một người đọc trang web bằng mắt thường nhìn thấy liên kết trong câu chuyện, đoạn văn, bảng hoặc thẻ bài. Nhưng người dùng trình đọc màn hình có thể mở **danh sách tất cả liên kết** trên trang rồi duyệt từng tên liên kết, không nghe những câu ở trước hoặc sau. Nếu danh sách đó chỉ có “Xem thêm”, “Tại đây”, “Chi tiết”, họ sẽ phải quay lại nội dung xung quanh để đoán mỗi liên kết dẫn đến đâu.

**Văn bản liên kết tốt cho biết mục đích hoặc đích đến ngay trong tên của nó.** Ví dụ, “Đọc hướng dẫn tạo biểu mẫu HTML” rõ ràng hơn “Nhấn vào đây”; “Tải bảng kiểm khả năng tiếp cận (PDF)” rõ hơn “Tải xuống”.

Bài này thuộc chương **Liên kết và URL** trong module **WEB_HTML**. Mục tiêu không chỉ là tạo thẻ `<a>` đúng cú pháp, mà còn là xây dựng HTML có ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt tạo DOM, giữ cho người dùng có thể đọc và điều hướng ngay cả khi CSS, JavaScript hoặc tài nguyên đa phương tiện tải chậm hay bị lỗi.

Sau bài này, bạn sẽ:

- Phân biệt **địa chỉ liên kết** (`href`), **văn bản hiển thị** và **tên dễ tiếp cận** (*accessible name*).
- Viết tên liên kết đủ rõ khi bị tách khỏi đoạn văn, thẻ bài, bảng hoặc danh sách.
- Xử lý liên kết chỉ có ảnh hoặc biểu tượng mà không làm mất thông tin đối với trình đọc màn hình.
- Tránh các vấn đề khi dùng `aria-label`, `title`, văn bản ẩn hoặc CSS tạo chữ thay cho tên liên kết.
- Chọn đúng `<a href>` cho điều hướng và `<button>` cho hành động trên trang.
- Kiểm tra liên kết bằng bàn phím, trình đọc màn hình, Developer Tools và khi vô hiệu hóa JavaScript/CSS.

## 1. Vì sao liên kết có thể được đọc ngoài ngữ cảnh?

Giả sử trang có ba bài viết:

~~~html
<h2>Biểu mẫu HTML</h2>
<p>Học cách gắn label với input. <a href="/html/forms">Xem thêm</a>.</p>

<h2>Bảng dữ liệu HTML</h2>
<p>Thực hành caption và th. <a href="/html/tables">Xem thêm</a>.</p>

<h2>Liên kết HTML</h2>
<p>Học href và văn bản liên kết. <a href="/html/links">Xem thêm</a>.</p>
~~~

Người nhìn thấy phần tiêu đề ngay trước mỗi liên kết có thể suy ra đích đến. Tuy nhiên, trong chế độ liệt kê liên kết của trình đọc màn hình, người dùng có thể chỉ gặp:

~~~text
Xem thêm
Xem thêm
Xem thêm
~~~

Không có cách trực tiếp để phân biệt ba liên kết từ **tên của chính chúng**. Hãy đổi thành:

~~~html
<h2>Biểu mẫu HTML</h2>
<p>Học cách gắn label với input.
  <a href="/html/forms">Đọc hướng dẫn biểu mẫu HTML</a>.
</p>

<h2>Bảng dữ liệu HTML</h2>
<p>Thực hành caption và th.
  <a href="/html/tables">Đọc hướng dẫn bảng dữ liệu HTML</a>.
</p>

<h2>Liên kết HTML</h2>
<p>Học href và văn bản liên kết.
  <a href="/html/links">Đọc hướng dẫn tạo liên kết HTML</a>.
</p>
~~~

Giờ mỗi liên kết có tên nói lên đích đến ngay cả khi người dùng không nghe phần tiêu đề.

### Mục đích liên kết và các mức kỳ vọng về khả năng tiếp cận

Hai nguyên tắc cần phân biệt:

1. **Mục đích có thể xác định từ liên kết hoặc từ ngữ cảnh được xác định bằng chương trình.** Đây là hướng tiếp cận của tiêu chí WCAG **2.4.4 – Link Purpose (In Context)**: trong nhiều trường hợp, nội dung xung quanh có thể cung cấp ngữ cảnh hợp lệ.
2. **Mục đích xác định ngay từ văn bản liên kết.** Đây là mục tiêu mạnh hơn của WCAG **2.4.9 – Link Purpose (Link Only)** ở mức AAA (có các ngoại lệ nhất định).

Bài này tập trung vào phương án thứ hai như một **thực hành thiết kế tốt**, không khẳng định rằng mọi liên kết có chữ “Xem thêm” đều tự động vi phạm tất cả các mức WCAG. Một tên liên kết có thể được hiểu từ ngữ cảnh hợp lệ, nhưng thiết kế tên **độc lập ngữ cảnh** thường giúp người dùng duyệt danh sách liên kết nhanh và ít phải ghi nhớ hơn.

Nguyên tắc áp dụng: **nếu chỉ đọc đúng tên liên kết, người dùng có hình dung hợp lý về nơi sẽ đến hoặc việc sẽ xảy ra không?**

## 2. Cấu tạo của một liên kết HTML

Một liên kết điều hướng cơ bản:

~~~html
<a href="/bai-hoc/semantic-html">Đọc bài HTML ngữ nghĩa</a>
~~~

Ba khía cạnh:

| Khía cạnh | Trong ví dụ | Chức năng |
| --- | --- | --- |
| **Đích đến** | `href="/bai-hoc/semantic-html"` | URL hoặc tham chiếu đến tài nguyên cần mở. |
| **Văn bản hiển thị** | `Đọc bài HTML ngữ nghĩa` | Người nhìn thấy và đọc trên trang. |
| **Tên dễ tiếp cận** | Thường được lấy từ văn bản nằm trong `a` | Tên mà công nghệ hỗ trợ dùng để nhận diện liên kết. |

Với một thẻ `a` có `href`, trình duyệt cung cấp hành vi điều hướng gốc: người dùng có thể kích hoạt bằng bàn phím, mở liên kết trong thẻ khác, sao chép URL và sử dụng các tính năng của trình duyệt. CSS có thể đổi màu/gạch chân, nhưng **không tạo ra đích đến hoặc ngữ nghĩa liên kết**.

~~~html
<!-- Có liên kết điều hướng thật -->
<a href="/huong-dan/html">Xem hướng dẫn HTML</a>

<!-- Không phải liên kết điều hướng hoàn chỉnh: thiếu href -->
<a class="fake-link">Xem hướng dẫn HTML</a>
~~~

Phần tử `a` **không có `href`** không mang hành vi liên kết điều hướng như `<a href>`. Nếu muốn người dùng đi đến một tài nguyên, cần cung cấp `href` hợp lệ.

### URL trong `href` và tên liên kết không cần giống nhau

~~~html
<a href="https://developer.example.org/docs/html/links?lang=vi">
  Xem tài liệu về liên kết HTML
</a>
~~~

URL có thể dài, chứa đường dẫn và tham số; tên liên kết nên **mô tả mục đích cho người đọc**, chứ không cần lặp nguyên URL. Khi URL chính là nội dung cần công bố (chẳng hạn tài liệu kỹ thuật về địa chỉ), việc hiển thị URL có thể phù hợp; nhưng với điều hướng thông thường, một cụm tên tự nhiên dễ hiểu hơn.

Không nên đánh đồng **tên rõ nghĩa** với **đảm bảo đích đến an toàn**. Máy chủ và ứng dụng vẫn cần kiểm tra URL nhận từ nguồn không tin cậy, tránh giao thức nguy hiểm và xử lý chuyển hướng đúng cách.

## 3. Viết văn bản liên kết nói rõ đích đến hoặc hành động

Một tên liên kết tốt thường gồm **động từ nếu hữu ích** và **tên tài nguyên hoặc đối tượng cụ thể**:

- “Đọc hướng dẫn tạo bảng HTML”.
- “Xem lịch khai giảng khóa HTML”.
- “Tải bộ câu hỏi ôn tập HTML (PDF)”.
- “Mở hồ sơ học viên Nguyễn Lan”.
- “Quay về danh sách bài học”.

Không có công thức bắt buộc mọi liên kết đều phải bắt đầu bằng động từ. Ví dụ, tiêu đề bài viết “Tạo biểu mẫu HTML dễ tiếp cận” tự nó đã là một tên liên kết tốt khi dẫn đến bài đó.

### Chuyển từ mơ hồ sang cụ thể

| Văn bản chưa rõ | Văn bản nên ưu tiên | Vì sao |
| --- | --- | --- |
| “Bấm vào đây” | “Đọc hướng dẫn viết HTML đầu tiên” | Mô tả tài nguyên thay vì thao tác chuột. |
| “Xem thêm” | “Xem chi tiết khóa học HTML” | Phân biệt được mục nào sẽ mở. |
| “Chi tiết” | “Xem yêu cầu tham gia khóa học” | Nêu rõ loại thông tin. |
| “Tại đây” | “Đăng ký nhận bản tin về HTML” | Không cần nghe cả câu để biết đích. |
| “Tải xuống” | “Tải bảng kiểm biểu mẫu HTML (PDF)” | Xác định tệp và loại tệp. |
| “Trang chủ” (trong trang có nhiều website liên quan) | “Về trang chủ Học Web” | Làm rõ trang chủ nào. |
| “Xem” (ở nhiều hàng bảng) | “Xem hồ sơ học viên Nguyễn Lan” | Phân biệt hàng/đối tượng. |
| “▶” | “Xem video giới thiệu HTML” | Biểu tượng đơn lẻ không đủ tự mô tả. |
| Một URL dài khó đọc | “Xem tài liệu HTML chính thức” | Tập trung vào đích đến người dùng muốn biết. |

**Hãy mô tả chính xác, không phóng đại.** Không viết “Tải giáo trình PDF” nếu đích dẫn đến một trang đăng nhập hoặc một biểu mẫu đăng ký thay vì tệp PDF. Không viết “Mở video” nếu URL thực tế là trang bài viết chỉ có ảnh. Tên liên kết phải khớp với chức năng thực.

### Tên liên kết vừa đủ ngắn

Đầy đủ thông tin không có nghĩa phải sao chép nguyên đoạn văn vào liên kết:

~~~html
<!-- Quá dài và khó quét nhanh -->
<a href="/html/forms">
  Hãy dành thời gian đọc bài học dài của chúng tôi nói về biểu mẫu HTML
  và rất nhiều nội dung khác có liên quan tới việc xây dựng website
</a>

<!-- Ngắn và đủ phân biệt -->
<a href="/html/forms">Đọc hướng dẫn biểu mẫu HTML</a>
~~~

Khi có nhiều liên kết cùng mở các tài nguyên khác nhau, đặt tên đủ đặc trưng để chúng không trở nên giống hệt nhau trong một danh sách.

## 4. Liên kết trong đoạn văn: giữ câu tự nhiên

Không phải mọi liên kết đều cần một cụm “Đọc thêm về …” dài. Nếu cả tên và câu đều rõ nghĩa, hãy đưa **phần thông tin có ý nghĩa** vào thẻ `a`:

~~~html
<!-- Liên kết phụ thuộc hoàn toàn vào phần chữ trước -->
<p>
  Để biết cách tạo biểu mẫu, bạn có thể
  <a href="/html/forms">đọc tại đây</a>.
</p>

<!-- Liên kết hiểu được khi tách riêng -->
<p>
  Bạn có thể tham khảo
  <a href="/html/forms">hướng dẫn tạo biểu mẫu HTML</a>.
</p>
~~~

Câu thứ hai tự nhiên khi đọc liên tục và tên liên kết cũng đủ rõ khi được liệt kê riêng.

Một cách viết khác:

~~~html
<p>
  Sau khi hoàn thành phần đầu tiên, hãy
  <a href="/html/links">thực hành liên kết HTML</a>
  để kiểm tra kiến thức.
</p>
~~~

**Không nên đặt toàn bộ câu dài trong liên kết chỉ để chắc chắn có ngữ cảnh.** Chọn cụm từ thể hiện đúng đích đến; để phần giải thích bổ sung ngoài `a` khi phù hợp.

### Cùng tên, cùng đích; khác đích, nên có tên phân biệt

Trong cùng một trang, hai liên kết có tên “Lịch học HTML” cùng trỏ đến trang lịch học HTML thường không làm người dùng hiểu sai đích đến. Nhưng nhiều liên kết cùng tên “Lịch học” dẫn đến lịch của các khóa khác nhau có thể gây nhầm:

~~~html
<!-- Dễ nhầm khi đọc danh sách liên kết -->
<a href="/khoa-html/lich">Lịch học</a>
<a href="/khoa-css/lich">Lịch học</a>

<!-- Phân biệt được từ tên liên kết -->
<a href="/khoa-html/lich">Lịch học khóa HTML</a>
<a href="/khoa-css/lich">Lịch học khóa CSS</a>
~~~

Đây là nguyên tắc thực hành, không phải yêu cầu rằng mỗi liên kết phải có tên duy nhất trong toàn bộ website. Mục tiêu là giúp người dùng đoán đúng đích đến.

## 5. Thiết kế liên kết trong thẻ bài, danh sách kết quả và bảng

Các giao diện lặp lại là nơi nhãn mơ hồ thường gây vấn đề nhất: mỗi mục đều có cùng nút “Xem thêm” hoặc “Chi tiết”.

### 5.1. Thẻ bài viết

Ví dụ cần cải thiện:

~~~html
<article>
  <h2>Liên kết và URL</h2>
  <p>Tìm hiểu cách điều hướng trong HTML.</p>
  <a href="/bai-viet/lien-ket">Xem thêm</a>
</article>
~~~

Cách đơn giản và rõ ràng nhất là **biến tiêu đề thành liên kết**:

~~~html
<article>
  <h2>
    <a href="/bai-viet/lien-ket">Liên kết và URL trong HTML</a>
  </h2>
  <p>Tìm hiểu cách điều hướng và viết văn bản liên kết dễ hiểu.</p>
</article>
~~~

Liên kết có tên “Liên kết và URL trong HTML”, đủ nghĩa ngay cả khi đọc riêng. Phần tiêu đề vẫn là `h2`, không bị biến thành `div` chỉ vì cần trình bày như một thẻ bài.

Nếu thiết kế thật sự cần liên kết “Đọc hướng dẫn” riêng, hãy đặt tên rõ:

~~~html
<article>
  <h2>Liên kết và URL trong HTML</h2>
  <p>Tìm hiểu cách điều hướng trong tài liệu HTML.</p>
  <a href="/bai-viet/lien-ket">Đọc bài Liên kết và URL trong HTML</a>
</article>
~~~

Không cần làm cả tiêu đề lẫn một liên kết “Đọc bài” cùng trỏ đến một đích nếu sự lặp lại không mang lại lợi ích. Nhiều liên kết cùng mục đích trong một thẻ bài có thể làm tăng số điểm dừng khi duyệt bằng bàn phím.

### 5.2. Danh sách kết quả tìm kiếm

~~~html
<main>
  <h1>Kết quả tìm kiếm cho “HTML”</h1>
  <p>Có 2 bài học phù hợp.</p>

  <ol>
    <li>
      <article>
        <h2>
          <a href="/bai-hoc/html-co-ban">HTML cơ bản: tài liệu và phần tử</a>
        </h2>
        <p>Hiểu thẻ mở, thẻ đóng và nội dung của phần tử.</p>
      </article>
    </li>
    <li>
      <article>
        <h2>
          <a href="/bai-hoc/html-ngu-nghia">HTML ngữ nghĩa và cấu trúc trang</a>
        </h2>
        <p>Thực hành main, nav, article và các đề mục.</p>
      </article>
    </li>
  </ol>
</main>
~~~

Khi trình đọc màn hình liệt kê liên kết, hai tên bài học vẫn mang thông tin phân biệt. Cấu trúc `ol`/`li` thể hiện danh sách kết quả có thứ hạng theo thứ tự, còn `h1`/`h2` và `article` hỗ trợ định hướng theo phần nội dung.

### 5.3. Hàng trong bảng dữ liệu

~~~html
<table>
  <caption>Hồ sơ học viên</caption>
  <thead>
    <tr>
      <th scope="col">Học viên</th>
      <th scope="col">Hồ sơ</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Nguyễn Lan</th>
      <td><a href="/hoc-vien/lan">Xem hồ sơ Nguyễn Lan</a></td>
    </tr>
    <tr>
      <th scope="row">Trần Minh</th>
      <td><a href="/hoc-vien/minh">Xem hồ sơ Trần Minh</a></td>
    </tr>
  </tbody>
</table>
~~~

Không nên lặp “Xem” ở tất cả các hàng và chỉ trông chờ người dùng biết tên học viên từ ô đầu của hàng. Một số cấu trúc bảng có thể cung cấp ngữ cảnh được xác định bằng chương trình, nhưng liên kết tự mô tả vẫn giúp người dùng đi đến đúng hồ sơ khi liệt kê liên kết riêng.

## 6. Tên dễ tiếp cận: văn bản, ảnh, biểu tượng và ARIA

**Văn bản hiện trong `a`** thường là nguồn tạo tên dễ tiếp cận cho liên kết. Tuy nhiên, trình duyệt và công nghệ hỗ trợ xác định tên theo quy tắc tính *accessible name*: nội dung chữ, văn bản thay thế của ảnh và một số thuộc tính ARIA có thể ảnh hưởng.

Vì vậy, chỉ nhìn `textContent` trong Console chưa đủ để biết chắc người dùng trình đọc màn hình nghe tên gì.

### 6.1. Liên kết chỉ có ảnh

~~~html
<a href="/" >
  <img
    src="/images/logo-hoc-web.svg"
    alt="Trang chủ Học Web"
    width="160"
    height="48">
</a>
~~~

Ở đây `alt="Trang chủ Học Web"` làm rõ ý nghĩa của liên kết có ảnh làm nội dung duy nhất. Nếu ảnh không tải, văn bản thay thế cũng cung cấp thông tin cần thiết.

Đừng để trống `alt` của ảnh khi **ảnh là nội dung duy nhất của liên kết** và không có cách đặt tên thay thế phù hợp:

~~~html
<!-- Liên kết có nguy cơ không có tên rõ ràng -->
<a href="/gio-hang">
  <img src="/icons/cart.svg" alt="">
</a>
~~~

Một cách sửa:

~~~html
<a href="/gio-hang">
  <img src="/icons/cart.svg" alt="Xem giỏ hàng">
</a>
~~~

### 6.2. Ảnh và văn bản cùng nằm trong một liên kết

Nếu văn bản đã nói đầy đủ mục đích, ảnh chỉ trang trí/lặp ý thì có thể dùng `alt=""` để tránh tên liên kết bị lặp:

~~~html
<a href="/bai-hoc/forms">
  <img src="/images/forms.svg" alt="" width="80" height="60">
  <span>Đọc hướng dẫn biểu mẫu HTML</span>
</a>
~~~

Khi đó tên liên kết có thể lấy từ văn bản “Đọc hướng dẫn biểu mẫu HTML” mà không thêm một lần mô tả ảnh trùng nội dung. Nếu ảnh truyền tải thông tin **khác và cần thiết**, hãy chọn mô tả `alt` phù hợp, đồng thời xem lại cách kết hợp tên liên kết để tránh tạo một chuỗi dài, khó hiểu.

### 6.3. Liên kết chỉ hiển thị biểu tượng

Một biểu tượng kính lúp, mũi tên hoặc ngôi nhà không tự bảo đảm người dùng hiểu ý nghĩa liên kết. Ưu tiên **có chữ nhìn thấy** nếu thiết kế cho phép:

~~~html
<a href="/tim-kiem">
  <span aria-hidden="true">🔎</span>
  <span>Tìm bài học</span>
</a>
~~~

`aria-hidden="true"` trên ký hiệu trang trí giúp tên liên kết tập trung vào văn bản. Nếu giao diện bắt buộc chỉ hiển thị biểu tượng, có thể dùng tên ARIA:

~~~html
<a href="/tim-kiem" aria-label="Tìm bài học">
  <span aria-hidden="true">🔎</span>
</a>
~~~

Nhưng **tên ARIA không tự trở thành chữ hiện trên màn hình**. Người dùng nhìn thấy chỉ biểu tượng vẫn có thể khó hiểu. Vì vậy, với hành động quan trọng, nhãn văn bản hiển thị thường có lợi cho nhiều nhóm người dùng hơn, không riêng người dùng trình đọc màn hình.

### 6.4. `aria-label` có thể ghi đè tên từ văn bản hiển thị

Ví dụ dễ gây không nhất quán:

~~~html
<!-- Văn bản nhìn thấy và tên tiếp cận không thống nhất -->
<a href="/html/forms" aria-label="Tài liệu đầy đủ">
  Xem hướng dẫn biểu mẫu HTML
</a>
~~~

Trong tình huống này, `aria-label` thường được dùng làm tên dễ tiếp cận, thay vì chữ mà người dùng nhìn thấy. “Tài liệu đầy đủ” lại **ít rõ hơn** và không chứa cụm chữ hiển thị. Điều đó có thể gây khó cho người dùng điều khiển bằng giọng nói, vì họ muốn gọi đúng chữ mà họ thấy.

Thực hành tốt:

- Nếu chữ hiển thị đã đủ rõ, **không cần thêm `aria-label`**.
- Nếu phải dùng `aria-label`, nên giữ cụm nhãn nhìn thấy nằm trong tên dễ tiếp cận, phù hợp với nguyên tắc **Label in Name** (WCAG 2.5.3).
- Không dùng ARIA để che giấu vấn đề tên liên kết mơ hồ đối với người nhìn thấy, nếu có thể sửa trực tiếp văn bản hiển thị.

Ví dụ có thể dùng khi cần bổ sung ngữ cảnh, nhưng vẫn nên cân nhắc sửa luôn chữ hiển thị:

~~~html
<a href="/khoa-hoc/html" aria-label="Xem chi tiết khóa học HTML">
  Xem chi tiết
</a>
~~~

Tên ARIA chứa nguyên cụm “Xem chi tiết”, giúp công nghệ hỗ trợ phân biệt đích. Tuy nhiên, người dùng nhìn thấy ba liên kết “Xem chi tiết” khác nhau vẫn có thể lúng túng. Phiên bản tốt hơn là viết ngay **“Xem chi tiết khóa học HTML”** trong `a`.

### 6.5. `title` và chữ sinh bằng CSS không thay thế một tên tốt

~~~html
<!-- Không nên lấy title làm cách sửa chính -->
<a href="/html/forms" title="Hướng dẫn biểu mẫu HTML">Xem thêm</a>
~~~

Tooltip từ `title` không luôn khả dụng trên màn hình cảm ứng, qua bàn phím hoặc qua công nghệ hỗ trợ. Tác dụng lên accessible name cũng phụ thuộc nguồn đặt tên khác và môi trường. Đừng dùng nó làm nơi duy nhất chứa mục đích liên kết.

Tương tự, không đưa tên liên kết quan trọng duy nhất vào `::before`/`::after`:

~~~html
<!-- Không có văn bản trong a: chỉ dựa vào CSS tạo chữ -->
<a class="read-link" href="/html/forms"></a>
~~~

~~~css
.read-link::after {
  content: "Đọc hướng dẫn biểu mẫu HTML";
}
~~~

Khi CSS không tải, liên kết không có văn bản hiển thị. Cách đơn giản và bền vững là đặt chữ thật trong HTML:

~~~html
<a class="read-link" href="/html/forms">
  Đọc hướng dẫn biểu mẫu HTML
</a>
~~~

## 7. Phân biệt liên kết điều hướng và nút thực hiện hành động

Văn bản rõ nghĩa chưa đủ nếu **phần tử tương tác bị dùng sai mục đích**.

| Người dùng muốn | Nên dùng | Ví dụ |
| --- | --- | --- |
| Đi đến trang khác hoặc vị trí khác trong tài liệu | `<a href="...">` | “Đọc bài HTML cơ bản”. |
| Tải một tài nguyên qua URL | `<a href="...">` | “Tải bảng kiểm HTML (PDF)”. |
| Gửi biểu mẫu | `<button type="submit">` | “Tìm bài học”. |
| Mở/đóng một khung trên cùng trang | `<button type="button">` hoặc phần tử gốc phù hợp | “Hiển thị câu trả lời”. |
| Bật/tắt một trạng thái của ứng dụng | `<button>` hoặc điều khiển phù hợp | “Lưu bài viết”. |

Sai về mặt tương tác:

~~~html
<!-- Không có điều hướng dự phòng khi JavaScript lỗi -->
<span onclick="location.href='/html/forms'">
  Đọc hướng dẫn biểu mẫu HTML
</span>

<!-- href="#" không phải URL đích thật; dùng cho hành động dễ gây nhầm -->
<a href="#" onclick="toggleDetails()">
  Hiển thị chi tiết
</a>
~~~

Nên dùng:

~~~html
<!-- Điều hướng -->
<a href="/html/forms">Đọc hướng dẫn biểu mẫu HTML</a>

<!-- Hành động tại chỗ -->
<button type="button" id="show-details">Hiển thị chi tiết</button>
~~~

Với chức năng mở/đóng nội dung, HTML còn có `<details>` và `<summary>`, hoạt động cơ bản mà không cần JavaScript:

~~~html
<details>
  <summary>Xem yêu cầu trước khi học HTML</summary>
  <p>Người học chỉ cần trình duyệt và trình soạn thảo văn bản.</p>
</details>
~~~

**Đừng tạo nút giả bằng `div` hoặc `span` chỉ có `onclick`** rồi bắt người dùng lệ thuộc vào script và thao tác chuột. Ngược lại, cũng không ép một thao tác cập nhật trạng thái vào `<a>` chỉ vì muốn nút có gạch chân.

## 8. Liên kết tải tệp, mở tab khác, liên kết trong trang và phương thức khác

### 8.1. Tải hoặc mở tài liệu

~~~html
<a href="/tai-lieu/bang-kiem-html.pdf">
  Tải bảng kiểm HTML (PDF)
</a>
~~~

Nếu biết chính xác kích thước tệp tại thời điểm xuất bản, có thể thêm vào văn bản liên kết, ví dụ “Tải bảng kiểm HTML (PDF, 1,8 MB)”. Nếu dữ liệu chưa được xác minh, đừng ghi kích thước ước lượng như một sự thật.

Thuộc tính `download` có thể gợi ý trình duyệt **tải tệp thay vì điều hướng**, nhưng hành vi phụ thuộc URL, nguồn tài nguyên, phản hồi máy chủ và chính sách trình duyệt:

~~~html
<a href="/tai-lieu/bang-kiem-html.pdf" download>
  Tải bảng kiểm HTML (PDF)
</a>
~~~

Không bảo đảm `download` được áp dụng cho mọi URL ngoài tên miền hoặc mọi loại phản hồi. Nếu nhãn nói “Tải”, cần kiểm tra hành vi thật trên ứng dụng và thiết bị mục tiêu.

### 8.2. Liên kết mở thẻ hoặc cửa sổ mới

Thông thường nên để trình duyệt mở liên kết trong ngữ cảnh hiện tại, để người dùng tự quyết định có mở thẻ mới hay không. Nếu trường hợp sản phẩm cần dùng `target="_blank"`:

~~~html
<a href="https://docs.example.org/html"
   target="_blank"
   rel="noopener">
  Xem tài liệu HTML bên ngoài (mở thẻ hoặc cửa sổ mới)
</a>
~~~

`rel="noopener"` ngăn trang đích truy cập `window.opener` của trang nguồn trong những tình huống áp dụng, góp phần giảm rủi ro khi mở cửa sổ mới. Trình duyệt hiện đại thường đã ngầm áp dụng hành vi `noopener` với `target="_blank"`, nhưng khai báo tường minh vẫn làm rõ ý định. `noreferrer` có thể được dùng khi có yêu cầu không gửi thông tin giới thiệu (*referrer*), nhưng có thể ảnh hưởng phân tích lưu lượng. Không cần thêm thuộc tính đó một cách máy móc.

Vì mở ngữ cảnh mới có thể gây bất ngờ, hãy cân nhắc thông báo cho người dùng qua văn bản hoặc dấu hiệu phù hợp; câu chữ cụ thể cần phản ánh hành vi sản phẩm.

### 8.3. Liên kết đến một mục trong cùng tài liệu

~~~html
<nav aria-label="Mục lục bài học">
  <ul>
    <li><a href="#cau-truc">Đến phần cấu trúc HTML</a></li>
    <li><a href="#bieu-mau">Đến phần biểu mẫu HTML</a></li>
  </ul>
</nav>

<main>
  <h1>Hướng dẫn HTML</h1>

  <section aria-labelledby="cau-truc">
    <h2 id="cau-truc">Cấu trúc HTML</h2>
    <p>Giải thích html, head và body.</p>
  </section>

  <section aria-labelledby="bieu-mau">
    <h2 id="bieu-mau">Biểu mẫu HTML</h2>
    <p>Giải thích form, label và input.</p>
  </section>
</main>
~~~

Phần `href="#cau-truc"` trỏ đến `id="cau-truc"` tương ứng. Nếu ID sai hoặc trùng lặp, điều hướng có thể không đúng ý định. Văn bản “Đến phần cấu trúc HTML” cũng rõ khi tách riêng khỏi mục lục.

### 8.4. Email và số điện thoại

~~~html
<a href="mailto:hotro@example.org">
  Gửi email đến bộ phận hỗ trợ
</a>

<a href="tel:+842812345678">
  Gọi bộ phận hỗ trợ
</a>
~~~

`mailto:` và `tel:` có thể kích hoạt ứng dụng email hoặc quay số tương ứng khi thiết bị được cấu hình. Tên liên kết nên nói rõ **hành động và người nhận**, không chỉ là “Liên hệ”. Những giá trị trên là dữ liệu minh họa; trong trang thật phải dùng địa chỉ và số điện thoại chính xác. Nếu số điện thoại hoặc email quan trọng để người dùng sao chép, có thể hiển thị chính thông tin liên hệ trong văn bản thay vì chỉ có nhãn mô tả.

## 9. Hiển thị liên kết rõ ràng và giữ dấu hiệu focus

**Tên liên kết rõ nghĩa** và **khả năng nhận diện liên kết bằng mắt** là hai yêu cầu bổ sung cho nhau.

Trình duyệt thường gạch chân liên kết theo kiểu mặc định. Nếu CSS xóa gạch chân, người dùng có thể khó nhận biết đâu là chữ thông thường, đặc biệt khi màu sắc không đủ khác biệt:

~~~css
/* Nên cân nhắc kỹ trước khi xóa dấu hiệu nhận diện */
a {
  text-decoration: none;
}
~~~

Một cách định dạng dễ nhận diện:

~~~css
a {
  text-decoration: underline;
  text-underline-offset: 0.15em;
}

a:hover {
  text-decoration-thickness: 0.15em;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

Không nên xóa `outline` của liên kết đang focus mà không cung cấp dấu hiệu focus thay thế có thể nhìn thấy. Kiểm tra tương phản giữa chữ/liên kết với nền, khoảng cách các liên kết gần nhau và khả năng phóng to nội dung. **Chỉ dùng màu** để phân biệt liên kết với chữ thường có thể chưa đủ đối với người có khó khăn về thị giác màu.

Nhãn “Nhấn vào đây” cũng không phù hợp với người không sử dụng chuột. Ưu tiên mô tả đích đến hoặc mục đích, không chỉ mô tả thiết bị nhập liệu.

## 10. Giữ liên kết sử dụng được khi JavaScript, CSS hoặc ảnh tải lỗi

Một trang bài học có liên kết thực trong HTML sẽ đáng tin cậy hơn trang chỉ dựng điều hướng sau khi script chạy:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học liên kết HTML</title>
    <link rel="stylesheet" href="/assets/lesson.css">
    <script src="/assets/lesson.js" defer></script>
  </head>
  <body>
    <a href="#noi-dung">Đến nội dung chính</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/">Trang chủ Học Web</a></li>
          <li><a href="/bai-hoc">Danh sách bài học</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <article>
        <h1>Học liên kết HTML</h1>
        <p>Thực hành viết văn bản liên kết rõ mục đích.</p>

        <h2>Tài liệu thực hành</h2>
        <p>
          <a href="/tai-lieu/lien-ket-html.pdf">
            Tải bài tập liên kết HTML (PDF)
          </a>
        </p>

        <h2>Bài tiếp theo</h2>
        <p>
          <a href="/bai-hoc/hinh-anh-html">
            Đọc bài sử dụng hình ảnh trong HTML
          </a>
        </p>
      </article>
    </main>
  </body>
</html>
~~~

Điều kiện trong ứng dụng thật là các đường dẫn `/`, `/bai-hoc`, `/tai-lieu/lien-ket-html.pdf` và `/bai-hoc/hinh-anh-html` phải được máy chủ phục vụ đúng.

Khi tài nguyên gặp lỗi:

- **CSS không tải:** văn bản liên kết vẫn nằm trong `a` và trình duyệt có thể hiển thị theo kiểu gốc, thường có gạch chân. Tên liên kết không biến mất vì vốn là nội dung HTML.
- **JavaScript không tải:** các `href` vẫn cho phép điều hướng. Mã xử lý sự kiện bổ sung chỉ nên tăng cường trải nghiệm, không phải điều kiện duy nhất để truy cập tài nguyên.
- **Ảnh không tải:** nếu có liên kết chỉ chứa ảnh, văn bản `alt` phù hợp giúp người dùng nhận biết đích đến; nếu ảnh trang trí đi kèm chữ, chữ thật vẫn còn.
- **Mạng chậm:** trình duyệt có thể phân tích HTML và xây dựng DOM dần dần. Khả năng hiển thị tức thời còn phụ thuộc CSS/script và cách tải trang, nhưng nội dung liên kết không cần được sinh từ script.
- **Công nghệ hỗ trợ:** `lang="vi"`, cấu trúc `main`, `nav` và tên liên kết cụ thể giúp việc điều hướng rõ ràng hơn.

Điều này gắn với *progressive enhancement*: **lớp HTML cơ bản phải có nội dung và đường dẫn chính**, còn các lớp CSS/JavaScript làm đẹp hoặc nâng cao tương tác.

## 11. Kiểm tra tên liên kết theo cách người dùng thực sự gặp

### 11.1. Thử “chỉ đọc liên kết”

Tạo một danh sách chỉ gồm văn bản của các liên kết trên trang. Tạm **bỏ qua** tiêu đề, đoạn văn và hình ảnh xung quanh. Với từng mục, tự hỏi:

1. Tôi biết liên kết dẫn đến trang/tài liệu/hành động nào không?
2. Nếu có năm liên kết tương tự, tôi phân biệt được chúng không?
3. Tên hiển thị có đúng với nội dung URL đích không?
4. Nếu liên kết mở thẻ mới hoặc tải tệp, người dùng có được báo trước khi cần không?
5. Nếu bỏ CSS và script, tên liên kết và `href` có còn không?

Nếu một liên kết tên “Xem thêm” không đủ rõ, có thể sửa trực tiếp thành “Xem yêu cầu đầu vào của khóa HTML” thay vì thêm nhiều thuộc tính chỉ để công nghệ hỗ trợ đoán ngữ cảnh.

### 11.2. Liệt kê các liên kết trong Console

Đoạn mã sau giúp quan sát nhanh văn bản bên trong và URL:

~~~javascript
const links = [...document.querySelectorAll("a[href]")];

console.table(
  links.map((link) => ({
    vanBan: link.textContent.replace(/\s+/g, " ").trim(),
    diaChi: link.href
  }))
);
~~~

**Giới hạn:** `textContent` không phải thuật toán tính *accessible name*. Một liên kết chỉ có ảnh có thể có `textContent` rỗng nhưng tên tiếp cận từ `alt`; `aria-label` hoặc `aria-labelledby` cũng có thể làm tên được công nghệ hỗ trợ đọc khác văn bản bên trong.

Vì vậy, với liên kết cần kiểm tra chính xác, hãy mở **Developer Tools → Accessibility** (hoặc bảng thông tin tiếp cận tương đương), chọn phần tử liên kết và xem **computed accessible name**. Cũng nên thử duyệt danh sách liên kết bằng trình đọc màn hình thật khi có điều kiện.

### 11.3. Kiểm tra bằng bàn phím và khi CSS/JS tắt

- Dùng **Tab** để đi lần lượt qua các liên kết và quan sát dấu focus.
- Dùng **Enter** để kích hoạt liên kết; không nên buộc phải click chuột vào một container.
- Kiểm tra các mục lục `href="#..."` trỏ đến ID tồn tại.
- Thử vô hiệu hóa JavaScript, tải chậm hoặc chặn CSS; các liên kết quan trọng phải còn chữ và đích đến.
- Kiểm tra cùng một tên liên kết có trỏ đến các đích khác nhau khiến người đọc hiểu nhầm hay không.
- Nếu liên kết được sinh từ dữ liệu bên ngoài, kiểm tra URL có hợp lệ, được escape đúng trong HTML và không chứa giao thức nguy hiểm.

Nếu trình duyệt đang hiển thị DOM sau khi script đã chạy, hãy so sánh **View Page Source** với bảng **Elements** để biết liên kết nào thực sự có sẵn trong HTML ban đầu và liên kết nào chỉ xuất hiện sau khi script tạo thêm.

## 12. Những lỗi phổ biến

| Lỗi | Hậu quả có thể xảy ra | Cách sửa |
| --- | --- | --- |
| Nhiều liên kết “Xem thêm” dẫn đến các đích khác nhau. | Khó phân biệt khi liệt kê liên kết. | Ghi cụ thể tên bài, sản phẩm hoặc thông tin cần xem. |
| Chỉ viết “Bấm vào đây”. | Không cho biết đích đến; thiên về thao tác chuột. | Dùng tên tài nguyên hoặc hành động thực tế. |
| Đặt URL dài làm nhãn cho mọi liên kết. | Khó đọc hoặc nghe, nhất là có tham số. | Dùng mô tả ngắn rõ mục đích, trừ khi chính URL là thông tin cần công bố. |
| Chỉ đặt `title` trên một liên kết tên “Chi tiết”. | Tooltip không ổn định trên mọi thiết bị; tên gốc vẫn mơ hồ. | Sửa nội dung hiển thị của `a`. |
| `aria-label` khác hẳn chữ nhìn thấy. | Người dùng điều khiển giọng nói và trình đọc màn hình có thể nhận tên khác nhau. | Dùng chữ hiển thị rõ ràng hoặc bảo đảm cụm nhãn nhìn thấy nằm trong tên tiếp cận. |
| Liên kết chỉ chứa `img alt=""`. | Có thể thiếu tên dễ tiếp cận khi không có nội dung khác. | Dùng `alt` mô tả đích đến hoặc văn bản liên kết phù hợp. |
| Liên kết có chữ và ảnh trang trí cùng `alt` mô tả y hệt chữ. | Tên liên kết có thể bị đọc lặp. | Dùng `alt=""` cho ảnh thật sự trang trí/lặp lại ý. |
| Dùng `<span onclick>` để điều hướng. | Mất hành vi liên kết gốc, focus và fallback. | Dùng `<a href>` thật. |
| Dùng `<a href="#">` thay nút mở/đóng nội dung. | Có thể nhảy về đầu trang; không diễn đạt đúng hành động. | Dùng `button` hoặc `details`/`summary`. |
| Xóa `outline` và gạch chân mà không có dấu hiệu khác. | Khó nhận biết liên kết và vị trí focus. | Giữ kiểu nhận diện và focus rõ ràng, kiểm tra tương phản. |
| Link nói “Tải PDF” nhưng đích chỉ là trang giới thiệu. | Tên không khớp chức năng thật. | Chỉ hứa điều mà đích đến hoặc hành vi thực tế thực hiện. |
| Chữ liên kết chỉ được tạo bởi CSS/JavaScript. | Có thể mất tên khi tải lỗi; crawler/AT không luôn nhận đúng. | Đặt nội dung liên kết quan trọng trong HTML ban đầu. |

## 13. Bài tập thực hành

### Bài 1 — Sửa ba liên kết mơ hồ

Cho đoạn HTML:

~~~html
<p>
  Cách đặt nhãn cho ô nhập được giải thích
  <a href="/html/labels">tại đây</a>.
</p>
<p>
  Danh sách thẻ HTML thường dùng có trong
  <a href="/tai-lieu/html-tags.pdf">tệp này</a>.
</p>
<p>
  Để luyện tập liên kết,
  <a href="/thuc-hanh/links">bấm vào đây</a>.
</p>
~~~

Hãy viết lại **chỉ những cụm văn bản cần thiết** để mỗi liên kết dễ hiểu khi đọc độc lập, câu văn xung quanh vẫn tự nhiên và đích `href` không đổi.

### Bài 2 — Thiết kế danh sách bài học

Một trang liệt kê hai bài học “Liên kết và URL trong HTML” và “Hình ảnh trong HTML”, dẫn đến lần lượt `/bai-hoc/links` và `/bai-hoc/images`.

Hãy viết HTML có `main`, `h1`, `ul` và mỗi `li` là một bài với tiêu đề `h2` chứa liên kết. Mục tiêu: trong danh sách liên kết của trình đọc màn hình, hai tên bài học phải phân biệt rõ mà không cần thêm các nút “Xem thêm”.

### Bài 3 — Đặt tên cho liên kết chỉ có ảnh và ảnh kèm chữ

Cho hai trường hợp:

~~~html
<!-- A: liên kết chỉ có biểu tượng giỏ hàng -->
<a href="/gio-hang">
  <img src="/icons/cart.svg" alt="">
</a>

<!-- B: liên kết có ảnh minh họa và chữ đầy đủ -->
<a href="/bai-hoc/forms">
  <img src="/images/forms.svg" alt="Hướng dẫn biểu mẫu HTML">
  <span>Đọc hướng dẫn biểu mẫu HTML</span>
</a>
~~~

Hãy sửa `alt` ở mỗi trường hợp để tên liên kết đủ rõ nhưng không bị lặp không cần thiết. Giải thích vì sao cách xử lý của A và B khác nhau.

### Bài 4 — Chọn liên kết hay nút?

Với các chức năng sau, chọn `a` hay `button`/phần tử gốc phù hợp và viết mã HTML tối thiểu:

1. Đi đến tài liệu hướng dẫn tại `/huong-dan/tim-kiem`.
2. Bật/tắt phần trả lời của câu hỏi ngay trong trang, không đổi URL.
3. Tải tài liệu `/files/kiem-tra-html.pdf` và thông báo đây là tệp PDF.
4. Quay lại phần “Biểu mẫu” có `id="bieu-mau"` trong cùng tài liệu.

Nêu chức năng nào cần JavaScript nếu chọn `button` tự tạo, và chức năng nào có thể hoạt động thuần HTML.

### Bài 5 — Tìm vấn đề về tên tiếp cận

Xét:

~~~html
<a href="/khoa-hoc/html"
   aria-label="Đăng ký ngay">
  Xem chi tiết khóa học HTML
</a>
~~~

Hãy giải thích vì sao tên dễ tiếp cận có thể khác văn bản hiển thị, sự khác biệt này ảnh hưởng đến ai, và sửa thế nào nếu URL thực tế là **trang chi tiết khóa học**, không phải biểu mẫu đăng ký.

### Bài 6 — Thiết kế liên kết dùng được khi tải lỗi

Tạo một trang HTML nhỏ có:

- `<!doctype html>`, `<html lang="vi">`, `head` với mã hóa UTF-8 và `title`.
- Một `main` với `h1` “Tự học HTML”.
- Hai đoạn giới thiệu, trong đó có liên kết “Đọc hướng dẫn liên kết HTML” tới `/bai-hoc/links` và “Tải bảng kiểm HTML (PDF)” tới `/files/checklist.pdf`.
- Không phụ thuộc vào JavaScript để hiển thị hoặc kích hoạt liên kết.

Giải thích người dùng nhìn thấy gì và làm được gì khi CSS hoặc JavaScript không tải.

### Đáp án tự đối chiếu

**Bài 1:** Một cách sửa giữ nguyên `href`:

~~~html
<p>
  Tham khảo
  <a href="/html/labels">hướng dẫn gắn nhãn cho ô nhập HTML</a>.
</p>
<p>
  Bạn có thể
  <a href="/tai-lieu/html-tags.pdf">tải danh sách thẻ HTML (PDF)</a>.
</p>
<p>
  Tiếp tục với
  <a href="/thuc-hanh/links">bài thực hành liên kết HTML</a>.
</p>
~~~

Ba tên đều nói rõ tài nguyên mà chúng dẫn tới. Với liên kết PDF, từ “tải” chỉ nên giữ nếu đích và cách phục vụ tệp thực sự hỗ trợ hành vi được mong đợi; nếu trình duyệt thường mở trình xem PDF, “Mở danh sách thẻ HTML (PDF)” là phương án mô tả phù hợp hơn.

**Bài 2:**

~~~html
<main>
  <h1>Danh sách bài học</h1>
  <ul>
    <li>
      <article>
        <h2><a href="/bai-hoc/links">Liên kết và URL trong HTML</a></h2>
      </article>
    </li>
    <li>
      <article>
        <h2><a href="/bai-hoc/images">Hình ảnh trong HTML</a></h2>
      </article>
    </li>
  </ul>
</main>
~~~

Hai liên kết là hai tiêu đề bài, vừa giúp điều hướng theo heading, vừa có tên riêng rõ nghĩa khi liệt kê liên kết.

**Bài 3:** Với A, ảnh là **nội dung duy nhất** của liên kết, nên cần mô tả mục đích:

~~~html
<a href="/gio-hang">
  <img src="/icons/cart.svg" alt="Xem giỏ hàng">
</a>
~~~

Với B, phần chữ đã đặt tên liên kết rõ ràng; nếu ảnh chỉ là minh họa trùng ý, cho ảnh `alt=""`:

~~~html
<a href="/bai-hoc/forms">
  <img src="/images/forms.svg" alt="">
  <span>Đọc hướng dẫn biểu mẫu HTML</span>
</a>
~~~

**Bài 4:** (1) dùng `<a href="/huong-dan/tim-kiem">Đọc hướng dẫn tìm kiếm</a>`. (2) dùng `<details><summary>Xem câu trả lời</summary><p>...</p></details>` để có thao tác đóng/mở HTML gốc, hoặc một `button` và JavaScript để điều khiển vùng khác. (3) dùng `<a href="/files/kiem-tra-html.pdf" download>Tải tài liệu kiểm tra HTML (PDF)</a>`, lưu ý hành vi `download` còn tùy trình duyệt/nguồn tệp. (4) dùng `<a href="#bieu-mau">Đến phần biểu mẫu</a>` với phần đích có `id="bieu-mau"`.

**Bài 5:** `aria-label="Đăng ký ngay"` thường ghi đè tên từ chữ hiển thị, khiến người dùng trình đọc màn hình nghe “Đăng ký ngay” trong khi người nhìn thấy “Xem chi tiết khóa học HTML”. Tên này còn mô tả **sai đích đến**, gây khó cho người dùng sử dụng lệnh giọng nói cũng như người muốn dự đoán kết quả trước khi mở. Cách tốt nhất là bỏ thuộc tính thừa:

~~~html
<a href="/khoa-hoc/html">Xem chi tiết khóa học HTML</a>
~~~

**Bài 6:** Một cách viết:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tự học HTML</title>
  </head>
  <body>
    <main>
      <h1>Tự học HTML</h1>
      <p>
        Bắt đầu với
        <a href="/bai-hoc/links">hướng dẫn liên kết HTML</a>.
      </p>
      <p>
        Sau đó,
        <a href="/files/checklist.pdf">tải bảng kiểm HTML (PDF)</a>
        để tự đối chiếu kiến thức.
      </p>
    </main>
  </body>
</html>
~~~

Khi không có CSS hoặc JavaScript, trang vẫn có `h1`, hai đoạn văn và hai liên kết có tên rõ. Trình duyệt vẫn có thể hiển thị và kích hoạt liên kết gốc; máy chủ phải phục vụ các URL đúng để đích truy cập được.

## Ghi nhớ

- **Tên liên kết tốt phải nêu được đích đến hoặc mục đích ngay cả khi đọc tách khỏi đoạn xung quanh.** Tránh lặp “Xem thêm”, “Tại đây”, “Chi tiết” cho nhiều đích khác nhau.
- `href` xác định nơi đi đến; **văn bản trong `a`** thường tạo tên tiếp cận. Tên có thể chịu ảnh hưởng của `alt` và ARIA, nên kiểm tra computed accessible name khi cần.
- Với liên kết chỉ có ảnh, `alt` nên nói rõ đích đến. Với ảnh chỉ trang trí bên cạnh chữ liên kết đã đủ nghĩa, có thể dùng `alt=""` để tránh lặp tên.
- Không dùng `title`, chữ được CSS vẽ ra hoặc `aria-label` khác hẳn chữ nhìn thấy làm cách sửa mặc định cho tên liên kết mơ hồ.
- **Dùng `<a href>` để điều hướng, `<button>` hoặc phần tử HTML tương ứng để thực hiện hành động tại chỗ.** Cung cấp tên rõ nghĩa và dấu hiệu focus dễ thấy.
- Đặt nội dung liên kết và URL quan trọng trong **HTML ban đầu**, để người dùng vẫn điều hướng được khi CSS, JavaScript hoặc ảnh tải chậm hay bị lỗi.
