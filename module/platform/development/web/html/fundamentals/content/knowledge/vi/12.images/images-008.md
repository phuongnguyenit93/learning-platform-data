# Xử lý ảnh thiếu, URL lỗi và nội dung vẫn hiểu khi không có ảnh

Một trang HTML có thể tải được văn bản nhưng không tải được hình ảnh. Nguyên nhân có thể là URL sai, máy chủ trả lỗi, kết nối chậm, trình duyệt chặn tài nguyên hoặc tệp ảnh bị hỏng. Trong các trường hợp ấy, người dùng vẫn phải hiểu được **thông tin chính**, biết liên kết nào cần mở và thực hiện được thao tác quan trọng. Một ảnh tải thành công cũng chưa chắc dễ tiếp cận nếu thiếu văn bản thay thế hoặc chứa toàn bộ thông tin mà trang không trình bày bằng chữ.

Bài thuộc chương **Hình ảnh** của mô-đun **WEB_HTML**, tập trung vào cách viết tài liệu đúng ngữ nghĩa, có phương án thay thế khi ảnh thất bại và sử dụng được dù tài nguyên mạng tải chậm. Trọng tâm không phải làm cho mọi ảnh luôn hiển thị, mà là **thiết kế trang vẫn có nghĩa khi ảnh không xuất hiện**.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích các bước trình duyệt xử lý `<img>` và xác định sự khác biệt giữa ảnh không tải, ảnh chưa tải và ảnh bị CSS che.
- Viết `src`, `alt`, `width`, `height` và `loading` đúng vai trò.
- Chọn văn bản thay thế phù hợp cho ảnh mang thông tin, ảnh trang trí, ảnh dùng như liên kết/nút, và ảnh phức tạp.
- Xử lý tình huống URL sai, đường dẫn tương đối, lỗi 404/403, định dạng không hỗ trợ và tài nguyên tải thất bại.
- Hiểu giới hạn của `srcset` và `picture`: chúng chọn nguồn theo điều kiện, không tự bảo đảm thay thế một URL bị hỏng.
- Tổ chức phần mô tả, bảng dữ liệu và thao tác quan trọng trong HTML để trang **không phụ thuộc vào ảnh**.
- Dùng công cụ phát triển để kiểm tra lỗi tải ảnh, sau đó kiểm thử lại khi không có ảnh, CSS hoặc JavaScript.

## 2. Trình duyệt xử lý một ảnh như thế nào?

Xét phần tử sau:

~~~html
<img
  src="images/phong-doc.webp"
  alt="Các bàn đọc sách được bố trí quanh cửa sổ"
  width="640"
  height="420"
>
~~~

Khi trình duyệt phân tích HTML, nó gặp phần tử `img` và thêm nút tương ứng vào DOM. Nó xác định **URL nguồn** từ `src`, dựa trên URL cơ sở của tài liệu; sau đó yêu cầu tải tài nguyên và cố giải mã dữ liệu ảnh. Nếu tất cả thành công, vùng ảnh được vẽ. Nếu yêu cầu hoặc giải mã thất bại, trình duyệt thể hiện trạng thái ảnh lỗi tùy môi trường, trong khi phần tử HTML vẫn có thể tồn tại trong DOM.

Vì thế cần phân biệt các lớp:

| Lớp | Câu hỏi | Dấu hiệu có thể quan sát |
| --- | --- | --- |
| Mã nguồn HTML | `src` có đúng tệp/đường dẫn không? `alt` có mô tả phù hợp không? | Xem View Source hoặc Elements. |
| URL và yêu cầu mạng | Trình duyệt thực sự yêu cầu địa chỉ nào? Máy chủ phản hồi gì? | Network cho thấy URL, status, lý do chặn hoặc lỗi kết nối. |
| Giải mã nội dung | Byte tải về có phải ảnh hợp lệ và định dạng được hỗ trợ không? | Có thể tải xong nhưng ảnh vẫn không hiển thị nếu dữ liệu không giải mã được. |
| Bố cục và CSS | Ảnh có bị ẩn, bị cắt, có kích thước 0 hoặc nằm ngoài màn hình không? | Styles/Computed, kích thước và vị trí phần tử. |
| Nội dung thay thế | Người dùng còn hiểu được ý quan trọng khi ảnh vắng mặt không? | Đọc `alt`, văn bản kế bên, tiêu đề và liên kết. |

**Quan trọng:** `alt` không phải ảnh dự phòng về mặt hình ảnh. Đây là **văn bản thay thế có ý nghĩa** cho người không thể nhìn thấy nội dung của ảnh, trong đó có người dùng công nghệ hỗ trợ và những lúc ảnh không hiển thị. Một số trình duyệt có thể vẽ chữ `alt` trong vùng ảnh bị lỗi, nhưng cách hiện chữ không đồng nhất; **đừng dựa vào việc nó chắc chắn xuất hiện trực quan**.

### 2.1. alt, width, height và các thuộc tính khác

| Thuộc tính | Vai trò | Điều không nên hiểu nhầm |
| --- | --- | --- |
| `src` | URL của ảnh thông thường. | Không xác nhận URL sẽ trả về ảnh hợp lệ. |
| `alt` | Nội dung thay thế thể hiện chức năng/thông tin của ảnh theo ngữ cảnh. | Không bắt buộc mô tả mọi chi tiết thị giác; không là chú thích hiển thị mặc định. |
| `width` và `height` | Khai báo kích thước nội tại dự kiến, hỗ trợ dự trữ tỉ lệ không gian, giảm xê dịch bố cục. | Không làm ảnh tải nhanh hơn hoặc tự sửa URL sai. |
| `loading="lazy"` | Gợi ý trình duyệt trì hoãn tải ảnh khi phù hợp. | Không phải cách xử lý ảnh lỗi; ảnh gần màn hình đầu có thể cần tải sớm hơn. |
| `decoding="async"` | Gợi ý cách giải mã ảnh không đồng bộ. | Không bảo đảm ảnh hiển thị và không thay thế `alt`. |
| `srcset`, `sizes` | Hỗ trợ lựa chọn biến thể ảnh theo điều kiện thiết bị/bố cục. | Không chắc chắn chuyển sang tệp khác chỉ vì URL được chọn trả 404. |

Kích thước `width` và `height` trên `img` là các giá trị số không có đơn vị CSS, ví dụ `width="640" height="420"`. Có thể kết hợp:

~~~css
img {
  max-width: 100%;
  height: auto;
}
~~~

Điều này giúp ảnh co trong khung nhỏ hơn trong khi vẫn giữ tỉ lệ, nhưng CSS chỉ xử lý **cách trình bày**, không thay thế dữ liệu ảnh.

## 3. Vì sao ảnh không tải được?

### 3.1. URL tương đối, URL gốc và đường dẫn tuyệt đối

Giả sử trang thực tế ở:

~~~text
https://example.test/bai-hoc/index.html
~~~

Ba kiểu `src` sau thường được giải quyết khác nhau:

~~~html
<!-- Tương đối với đường dẫn tài liệu -->
<img src="images/so-do.png" alt="Sơ đồ bố trí phòng học">

<!-- Tính từ gốc của website -->
<img src="/images/so-do.png" alt="Sơ đồ bố trí phòng học">

<!-- URL tuyệt đối, bao gồm scheme và tên miền -->
<img
  src="https://cdn.example.test/images/so-do.png"
  alt="Sơ đồ bố trí phòng học"
>
~~~

| Cách viết | URL kết quả trong tình huống ví dụ |
| --- | --- |
| `images/so-do.png` | `https://example.test/bai-hoc/images/so-do.png` |
| `/images/so-do.png` | `https://example.test/images/so-do.png` |
| `https://cdn.example.test/images/so-do.png` | Chính URL CDN đã ghi. |

Các địa chỉ `example.test` và `cdn.example.test` chỉ minh họa cách tính URL, không khẳng định có tài nguyên thật. Trang còn có thể dùng phần tử `<base href="...">` để thay đổi URL cơ sở; nếu có `base`, hãy kiểm tra URL cuối cùng trong trình duyệt thay vì chỉ đọc `src`.

Khi chạy ứng dụng ở một thư mục con như `/ung-dung/`, đường dẫn bắt đầu bằng `/` vẫn được giải quyết từ **gốc website**, không tự thêm `/ung-dung/`. Đây là một nguyên nhân phổ biến khiến ảnh chạy ở môi trường này nhưng lỗi ở môi trường khác.

### 3.2. Phân biệt các nhóm lỗi

| Tình huống | Dấu hiệu thường gặp | Hướng xử lý |
| --- | --- | --- |
| Sai tên tệp/thư mục | 404 hoặc không tìm thấy tệp. | Đối chiếu tên, đuôi, dấu gạch ngang và vị trí thực tế. |
| Khác chữ hoa/chữ thường | Chạy ở máy này nhưng lỗi khi triển khai. | Sửa `Anh.png` và `anh.png` cho khớp chính xác; nhiều máy chủ phân biệt chữ hoa/thường. |
| Tệp bị chuyển/xóa | URL cũ trả 404/410 hoặc chuyển hướng không đúng. | Cập nhật URL, phục hồi tệp hoặc cấu hình chuyển hướng phù hợp. |
| Không có quyền truy cập | 401/403 hoặc yêu cầu xác thực. | Kiểm tra quyền và cơ chế cấp URL ảnh; không cố bỏ qua kiểm soát truy cập. |
| Máy chủ/CDN không sẵn sàng | 5xx, DNS, timeout hoặc lỗi kết nối. | Sửa hạ tầng; nội dung HTML vẫn phải dùng được khi chờ. |
| Trang HTTPS yêu cầu ảnh qua HTTP | Trình duyệt có thể nâng cấp hoặc chặn nội dung hỗn hợp, tùy trường hợp. | Ưu tiên URL HTTPS và kiểm tra thông báo trong Console/Network. |
| Chính sách bảo mật chặn | Có thể thấy lỗi liên quan CSP `img-src`. | Cấu hình chính sách và nguồn ảnh hợp lệ; không vô hiệu hóa bảo mật chỉ để che lỗi. |
| Phản hồi không phải ảnh | Có thể nhận trang lỗi HTML, JSON hoặc nội dung không giải mã được. | Kiểm tra body, MIME type và byte thực tế của phản hồi. |
| Ảnh hỏng/định dạng không hỗ trợ | Yêu cầu mạng có thể thành công nhưng quá trình giải mã thất bại. | Dùng định dạng tương thích, tạo lại tệp và kiểm tra trên thiết bị mục tiêu. |
| Bị CSS ẩn hoặc thu về 0 | Network báo tải thành công nhưng không thấy ảnh. | Kiểm tra `display`, `visibility`, kích thước, `object-fit` và phần tử cha. |
| `loading="lazy"` và ảnh còn xa vùng xem | Chưa có yêu cầu tải hoặc chưa tải ngay. | Cuộn đến ảnh, phân biệt trạng thái chờ tải với lỗi thật. |

Ảnh “không thấy” chưa đủ để kết luận **URL sai**. Phải kiểm tra **URL đã giải quyết**, yêu cầu mạng, khả năng giải mã và CSS. Cũng đừng nhầm lỗi ảnh với lỗi CORS: nhiều ảnh có thể được **hiển thị** khi tải từ nguồn khác mà không cần header CORS; CORS đặc biệt liên quan khi đọc pixel qua canvas hoặc dùng chế độ yêu cầu có kiểm soát nguồn gốc. Xem lỗi thực tế thay vì mặc định thêm cấu hình CORS.

### 3.3. Các bước chẩn đoán có thể lặp lại

1. Mở trang bằng URL thật mà người dùng sẽ truy cập, không chỉ xem tệp trong trình soạn thảo.
2. Mở **Developer Tools → Elements**, chọn `img` và đọc `src`, `srcset`, `sizes` (nếu có), `alt` cùng kích thước.
3. Trong **Network**, lọc yêu cầu loại **Img/Image**, tải lại trang và xem **Request URL**, **Status**, **Response Headers**, loại nội dung và thời gian tải.
4. Nếu có `srcset` hoặc `picture`, xác nhận trình duyệt đã chọn URL nào. Thuộc tính DOM `currentSrc` có thể cho biết nguồn cuối cùng được chọn.
5. Thử mở chính URL đó ở tab khác khi thích hợp, kiểm tra quyền truy cập và xem nội dung phản hồi có thực sự là ảnh.
6. Nếu Network không báo lỗi nhưng ảnh chưa xuất hiện, kiểm tra **Computed styles**, kích thước, tải trì hoãn và Console.
7. Cuối cùng, **ngắt hoặc chặn yêu cầu ảnh một cách có chủ đích** để thử nội dung khi ảnh không tải, chứ không dừng ở việc sửa URL rồi xem ảnh đã hiện.

Mục tiêu chẩn đoán là tìm đúng **nguyên nhân**, trong khi mục tiêu thiết kế là bảo đảm **nội dung vẫn có nghĩa dù lỗi xảy ra lại**.

## 4. Chọn alt theo chức năng và ngữ cảnh

`alt` nên trả lời: **“Nếu bỏ ảnh này đi, người đọc cần biết điều gì thay thế?”**. Đây là một câu hỏi ngữ nghĩa, không phải quy tắc luôn mô tả màu sắc, kích thước và mọi vật thể trong ảnh.

### 4.1. Ảnh cung cấp thông tin

~~~html
<p>Không gian phòng đọc dành cho nhóm nhỏ:</p>
<img
  src="images/phong-doc.webp"
  alt="Phòng đọc có ba bàn dài, mỗi bàn sáu chỗ ngồi"
  width="960"
  height="640"
>
~~~

Nếu số bàn và chỗ ngồi là thông tin liên quan tới mục đích bài viết, `alt` có thể diễn đạt ngắn gọn điều đó. Nếu số liệu phải chính xác và có tác động đến quyết định đặt chỗ, hãy đưa số liệu được xác thực **vào văn bản HTML gần ảnh**, thay vì chỉ đặt trong `alt`.

Không cần mở đầu mọi `alt` bằng “Hình ảnh của...” hoặc “Ảnh chụp...”. Nhiều công nghệ hỗ trợ đã thông báo đó là ảnh. Tập trung vào nội dung có ích trong ngữ cảnh.

### 4.2. Ảnh chỉ mang tính trang trí

~~~html
<h2>Chương trình tháng này</h2>
<img src="images/hoa-van.svg" alt="">
<p>Các buổi học được tổ chức vào sáng thứ Bảy.</p>
~~~

Nếu họa tiết không mang thông tin, dùng `alt=""` để công nghệ hỗ trợ có thể bỏ qua ảnh. **Thuộc tính `alt` rỗng không giống việc quên `alt`**: một `alt` bị thiếu có thể khiến tên tệp hoặc thông tin không hữu ích được công bố.

Nếu ảnh trang trí được tạo bằng CSS background, nó thường không xuất hiện như một ảnh có văn bản thay thế trong HTML. Vì vậy, **không đặt nội dung thiết yếu chỉ trong background-image**.

### 4.3. Ảnh thực hiện chức năng, chẳng hạn là liên kết

Một ảnh nằm trong liên kết mà không có chữ khác cần giúp người dùng hiểu **đích liên kết hoặc hành động**, không chỉ mô tả màu sắc của biểu tượng:

~~~html
<a href="/tro-giup">
  <img
    src="images/bieu-tuong-tro-giup.svg"
    alt="Trung tâm trợ giúp"
    width="32"
    height="32"
  >
</a>
~~~

Nếu biểu tượng và chữ liên kết nằm cạnh nhau, tránh đọc tên hai lần:

~~~html
<a href="/tro-giup">
  <img src="images/bieu-tuong-tro-giup.svg" alt="" width="24" height="24">
  Trung tâm trợ giúp
</a>
~~~

Đường dẫn `/tro-giup` ở đây là ví dụ; chỉ dùng khi website có trang đích thật. Với nút có hình ảnh, chọn `button` và bảo đảm nút có **tên truy cập được** rõ ràng, qua văn bản hoặc `alt` của ảnh bên trong trong trường hợp phù hợp. Một biểu tượng tự nó không phải nút.

### 4.4. Ảnh phức tạp: biểu đồ, sơ đồ, infographic

Một câu `alt` thường không đủ để chuyển toàn bộ dữ liệu của một biểu đồ. Hãy tóm tắt ý chính trong `alt` và cung cấp dữ liệu/mô tả bằng HTML ở gần.

~~~html
<figure>
  <img
    src="images/so-luot-tham-gia.png"
    alt="Biểu đồ số lượt tham gia tăng qua ba tháng đầu năm"
    width="640"
    height="360"
  >
  <figcaption>
    Số lượt tham gia sự kiện theo tháng (dữ liệu minh họa).
  </figcaption>
</figure>

<table>
  <caption>Số lượt tham gia được thể hiện trong biểu đồ</caption>
  <thead>
    <tr><th scope="col">Tháng</th><th scope="col">Lượt tham gia</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">Tháng 1</th><td>20</td></tr>
    <tr><th scope="row">Tháng 2</th><td>28</td></tr>
    <tr><th scope="row">Tháng 3</th><td>35</td></tr>
  </tbody>
</table>
~~~

Người dùng vẫn nắm được số liệu ngay cả khi URL `images/so-luot-tham-gia.png` bị lỗi. Trong thực tế, biểu đồ và bảng phải lấy từ **cùng dữ liệu** để không mâu thuẫn. Với sơ đồ đường đi, hãy bổ sung hướng dẫn bằng chữ, ví dụ các ngã rẽ và vị trí cửa vào, thay vì chỉ đưa bản đồ hoặc sơ đồ ảnh.

### 4.5. Ảnh chứa chữ

Nếu áp phích chứa duy nhất giờ, nơi tổ chức hoặc một lời kêu gọi đăng ký, đừng bắt người đọc phải xem ảnh mới biết các dữ kiện ấy. Trình bày thông tin quan trọng bằng chữ thật:

~~~html
<section aria-labelledby="tieu-de-su-kien">
  <h2 id="tieu-de-su-kien">Ngày hội đọc sách</h2>
  <p>Thời gian: 9 giờ sáng thứ Bảy.</p>
  <p>Địa điểm: Phòng sinh hoạt cộng đồng.</p>
  <img
    src="images/ap-phich-ngay-hoi.webp"
    alt="Áp phích minh họa Ngày hội đọc sách"
    width="600"
    height="800"
  >
</section>
~~~

Vì giờ và địa điểm nằm trong HTML, người dùng không mất thông tin khi áp phích bị lỗi. Văn bản thay thế có thể ngắn khi thông tin trong ảnh đã được **lặp đầy đủ và rõ ràng** trong nội dung kế bên. Không sao chép cả áp phích dài vào `alt` nếu có thể cung cấp văn bản HTML có cấu trúc dễ đọc hơn.

### 4.6. alt và figcaption có vai trò khác nhau

~~~html
<figure>
  <img
    src="images/ban-doc.webp"
    alt="Bàn đọc sách cạnh cửa sổ, có đèn đọc và ba ghế"
    width="640"
    height="420"
  >
  <figcaption>Góc đọc sách dành cho nhóm nhỏ.</figcaption>
</figure>
~~~

`alt` cung cấp **nội dung thay thế của hình ảnh**; `figcaption` là **chú thích hiển thị cho figure**. Hai nội dung có thể bổ sung cho nhau, không nhất thiết giống hệt. Nếu `alt` chỉ ghi “Hình 1” còn chú thích không mô tả thông tin quan trọng trong ảnh, người không thấy ảnh có thể vẫn không biết ảnh thể hiện điều gì.

## 5. Giữ nội dung và thao tác quan trọng ngoài ảnh

### 5.1. So sánh trang dễ hỏng và trang có khả năng dự phòng

**Cách không nên dùng:**

~~~html
<!-- Ảnh chứa toàn bộ lịch và cách tham gia -->
<img src="images/lich-su-kien.png" alt="Lịch sự kiện">
~~~

Nếu ảnh lỗi, người đọc mất giờ, nơi tổ chức và cách đăng ký. `alt="Lịch sự kiện"` cũng không chuyển tải được các chi tiết đó.

**Cách bền vững hơn:**

~~~html
<section aria-labelledby="tieu-de-hoat-dong">
  <h2 id="tieu-de-hoat-dong">Ngày hội đọc sách</h2>
  <p>Thời gian: 9 giờ sáng thứ Bảy.</p>
  <p>Địa điểm: Phòng sinh hoạt cộng đồng.</p>
  <p>Tham gia miễn phí; đăng ký trực tiếp tại quầy hướng dẫn.</p>

  <figure>
    <img
      src="images/lich-su-kien.png"
      alt="Áp phích minh họa Ngày hội đọc sách"
      width="600"
      height="800"
    >
    <figcaption>Áp phích của chương trình.</figcaption>
  </figure>
</section>
~~~

Khi ảnh thất bại, thông tin chính vẫn có trong tiêu đề và đoạn văn. Nếu tệp ảnh được thay hoặc đường dẫn đổi, phần nội dung cốt lõi không cần chờ tài nguyên được sửa mới hiểu được.

### 5.2. Không tạo nút hoặc liên kết chỉ bằng hình không có tên

~~~html
<!-- Không nên: ảnh lỗi thì rất khó nhận ra đích thao tác -->
<a href="/dang-ky">
  <img src="images/nut-dang-ky.png" alt="">
</a>
~~~

Một cách rõ hơn:

~~~html
<a href="/dang-ky">
  <img src="images/mui-ten.svg" alt="" width="20" height="20">
  Đăng ký tham gia
</a>
~~~

Văn bản “Đăng ký tham gia” vẫn đọc được khi hình mũi tên không hiển thị. Nếu đây là **hành động thực hiện tại trang hiện tại** (mở hộp thoại, gửi dữ liệu), hãy dùng `button` thích hợp thay vì liên kết giả. Với biểu mẫu, đừng thay nhãn `label` bằng ảnh rồi hy vọng người dùng tự hiểu.

### 5.3. Không phụ thuộc vào màu sắc và vị trí của ảnh

Một trạng thái chỉ được truyền đạt bằng biểu tượng xanh/đỏ có thể mất nghĩa khi ảnh lỗi hoặc người dùng không phân biệt màu. Viết chữ:

~~~html
<p>
  Trạng thái đăng ký:
  <strong>Còn chỗ</strong>.
</p>
~~~

Nếu dùng biểu tượng bổ sung, hãy xem nó là yếu tố hỗ trợ. Nội dung “Còn chỗ” vẫn phải có mặt khi không có biểu tượng. Tương tự, đừng viết “Nhấn vào hình bên phải” nếu người dùng thiết bị di động nhìn thấy bố cục theo một cột hoặc ảnh không được hiển thị.

## 6. picture, srcset và ảnh dự phòng: đúng kỳ vọng

### 6.1. picture giải quyết chọn nguồn, không bảo đảm cứu mọi lỗi mạng

~~~html
<picture>
  <source srcset="images/thu-vien.avif" type="image/avif">
  <source srcset="images/thu-vien.webp" type="image/webp">
  <img
    src="images/thu-vien.jpg"
    alt="Khu vực đọc sách của thư viện"
    width="800"
    height="500"
  >
</picture>
~~~

`picture` cho phép trình duyệt xét các điều kiện như định dạng được hỗ trợ hoặc media query, rồi chọn nguồn ảnh phù hợp. Phần tử `img` ở cuối vẫn cần thiết, vừa là nơi chứa `alt` vừa là nguồn mặc định trong các trường hợp phù hợp.

**Hiểu đúng giới hạn:** nếu trình duyệt đã chọn tệp AVIF được khai báo nhưng URL của tệp ấy trả 404, không nên mặc định rằng nó sẽ tự thử lần lượt WebP rồi JPEG như một hệ thống retry đáng tin cậy. `picture` chủ yếu **chọn nguồn theo điều kiện**, không thay thế cơ chế xử lý lỗi kết nối hoặc URL sai. Kiểm tra từng URL được lựa chọn trong môi trường mục tiêu.

### 6.2. srcset chọn kích thước thích hợp

~~~html
<img
  src="images/phong-doc-640.jpg"
  srcset="
    images/phong-doc-640.jpg 640w,
    images/phong-doc-1280.jpg 1280w
  "
  sizes="(max-width: 700px) 100vw, 700px"
  alt="Không gian đọc sách với các bàn học nhóm"
  width="1280"
  height="800"
>
~~~

Trình duyệt sử dụng `srcset` và `sizes` cùng thông tin thiết bị để lựa chọn ảnh. Nó có thể tải một tệp khác với giá trị `src`. Vì thế khi gỡ lỗi **không chỉ kiểm tra `src`**, mà còn quan sát URL đã được chọn trong Network hoặc `currentSrc`.

Nếu cả tệp 640 và 1280 đều sai đường dẫn, việc có `srcset` không làm trang an toàn hơn. Văn bản `alt` và nội dung chính trong HTML vẫn là lớp dự phòng cần thiết.

### 6.3. Tải trì hoãn không phải lỗi

~~~html
<img
  src="images/anh-minh-hoa-cuoi-trang.webp"
  alt="Khu vực trưng bày sách của thư viện"
  loading="lazy"
  width="900"
  height="600"
>
~~~

`loading="lazy"` là gợi ý để trình duyệt trì hoãn tải ảnh cho đến khi phù hợp, thường khi ảnh gần vùng người dùng sẽ nhìn thấy. Một ảnh chưa được yêu cầu tải không đồng nghĩa với 404. Đừng dùng chế độ tải trì hoãn một cách máy móc cho ảnh quan trọng xuất hiện ngay đầu trang; đo và kiểm tra trải nghiệm thực tế. Dù ảnh ở trạng thái chờ tải, tiêu đề và nội dung chính nên có mặt sẵn.

## 7. Xử lý sự kiện error bằng JavaScript mà không phụ thuộc vào JavaScript

Có thể bổ sung thông báo khi một ảnh không tải được, nhưng **không được đặt toàn bộ thông tin quan trọng trong thông báo chỉ hiện nhờ script**. Mẫu sau đánh dấu ảnh là nội dung minh họa tùy chọn; khi ảnh lỗi và script có chạy, nó ẩn phần tử ảnh lỗi và hiển thị câu giải thích.

~~~html
<figure>
  <img
    id="anh-minh-hoa"
    src="images/anh-chua-co.webp"
    alt="Ảnh minh họa không gian đọc sách"
    width="640"
    height="420"
  >
  <figcaption>Không gian đọc sách của thư viện.</figcaption>
</figure>

<p id="thong-bao-anh" hidden>
  Hình minh họa hiện không tải được; thông tin chính ở bên dưới.
</p>
<p>
  Phòng đọc mở cửa từ 8 giờ đến 17 giờ.
  Hãy liên hệ quầy hướng dẫn để biết số chỗ còn trống.
</p>

<script>
  const anh = document.getElementById("anh-minh-hoa");
  const thongBao = document.getElementById("thong-bao-anh");

  function baoAnhLoi() {
    anh.hidden = true;
    thongBao.hidden = false;
  }

  anh.addEventListener("error", baoAnhLoi);

  // Phòng trường hợp sự kiện error đã xảy ra trước khi gắn listener.
  if (anh.complete && anh.naturalWidth === 0) {
    baoAnhLoi();
  }
</script>
~~~

Giải thích:

- `error` có thể được phát ra khi ảnh không tải hoặc không giải mã được. Bộ xử lý trên chuyển một thông báo dự phòng thành nội dung hiển thị.
- `naturalWidth` bằng 0 cùng trạng thái `complete` có thể giúp nhận biết trường hợp ảnh đã kết thúc trong trạng thái không có dữ liệu ảnh hợp lệ. Không dùng giá trị này để chẩn đoán chính xác nguyên nhân mạng; nguyên nhân phải xem trong Network.
- Khi JavaScript tắt, `img` có thể vẫn hiện biểu tượng lỗi hoặc văn bản thay thế tùy trình duyệt, nhưng **giờ mở cửa và cách liên hệ vẫn xuất hiện**. Vì vậy trang không lệ thuộc vào script.
- Chỉ ẩn `img` sau lỗi khi có lý do thiết kế rõ ràng. Nếu ảnh chứa thông tin mà HTML bên cạnh chưa mô tả đủ, ẩn ảnh và `alt` mà không cung cấp nội dung thay thế tương đương là không phù hợp.
- Không tự thay một URL lỗi bằng nhiều URL ngẫu nhiên hoặc lặp retry vô hạn; cần giới hạn hành vi và quan sát lỗi. Nếu có một ảnh dự phòng có thật, hãy quản lý việc chuyển nguồn cẩn thận và tránh vòng lặp sự kiện `error`.

Trong nhiều trang thông tin, **không cần JavaScript** cho trường hợp ảnh hỏng: một `alt` đúng, chú thích rõ và nội dung HTML đủ nghĩa là giải pháp đơn giản, bền vững hơn.

## 8. Ví dụ hoàn chỉnh: thông báo sự kiện vẫn đọc được khi ảnh bị lỗi

Đây là một trang HTML độc lập để thực hành. URL `images/ap-phich-minh-hoa.webp` được cố ý chọn như **tệp chưa được cung cấp** trong bài mẫu, nhằm mô phỏng một ảnh không tải được. Nội dung, lịch và cách tham gia được đặt bằng văn bản thật; đường dẫn điều hướng nội bộ trỏ đến `id` tồn tại ngay trong tệp. Không có yêu cầu tải JavaScript hay CSS bên ngoài.

Sao chép vào `index.html`, lưu UTF-8 và mở trên trình duyệt. Bạn có thể thêm ảnh thật đúng đường dẫn để đối chiếu hai trạng thái.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Trang học tập minh họa nội dung vẫn hiểu được khi ảnh không tải."
    >
    <title>Ngày hội đọc sách - Ví dụ HTML không phụ thuộc ảnh</title>
    <style>
      body {
        max-width: 52rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }

      img {
        max-width: 100%;
        height: auto;
      }

      figure {
        margin: 1.5rem 0;
        padding: 0.75rem;
        border: 1px solid #aaa;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung-chinh">Đến nội dung chính</a>

    <header>
      <p><strong>Thư viện cộng đồng</strong></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="#gioi-thieu">Giới thiệu</a></li>
          <li><a href="#dang-ky">Cách tham gia</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <h1>Ngày hội đọc sách</h1>

      <section id="gioi-thieu" aria-labelledby="tieu-de-gioi-thieu">
        <h2 id="tieu-de-gioi-thieu">Thông tin chương trình</h2>
        <p>
          Thời gian: <time datetime="09:00">9 giờ sáng</time> thứ Bảy.
        </p>
        <p>Địa điểm: Phòng sinh hoạt cộng đồng.</p>
        <p>Phí tham gia: miễn phí.</p>

        <figure>
          <img
            id="ap-phich"
            src="images/ap-phich-minh-hoa.webp"
            alt="Áp phích minh họa cho Ngày hội đọc sách"
            width="600"
            height="800"
          >
          <figcaption>
            Ảnh minh họa cho chương trình; lịch và địa điểm đã có ở trên.
          </figcaption>
        </figure>

        <p id="ghi-chu-anh" hidden>
          Áp phích không tải được, nhưng thông tin sự kiện vẫn có trên trang.
        </p>
      </section>

      <section id="dang-ky" aria-labelledby="tieu-de-dang-ky">
        <h2 id="tieu-de-dang-ky">Cách tham gia</h2>
        <ol>
          <li>Đến phòng sinh hoạt trước giờ bắt đầu.</li>
          <li>Đăng ký trực tiếp tại quầy hướng dẫn.</li>
          <li>Nhận chỗ ngồi và tham gia buổi đọc sách.</li>
        </ol>
        <p>
          <a href="#gioi-thieu">Xem lại thời gian và địa điểm</a>.
        </p>
      </section>
    </main>

    <footer>
      <p>Nội dung minh họa cho bài học về hình ảnh trong HTML.</p>
    </footer>

    <script>
      const apPhich = document.getElementById("ap-phich");
      const ghiChuAnh = document.getElementById("ghi-chu-anh");

      function thongBaoAnhKhongTai() {
        apPhich.hidden = true;
        ghiChuAnh.hidden = false;
      }

      apPhich.addEventListener("error", thongBaoAnhKhongTai);

      if (apPhich.complete && apPhich.naturalWidth === 0) {
        thongBaoAnhKhongTai();
      }
    </script>
  </body>
</html>
~~~

### Dự đoán kết quả khi mở trang

1. Ảnh minh họa có thể bị lỗi vì tệp `images/ap-phich-minh-hoa.webp` không tồn tại. Nếu JavaScript chạy, thông báo “Áp phích không tải được...” hiện ra và phần tử ảnh lỗi được ẩn.
2. `h1`, thời gian, địa điểm, phí tham gia và ba bước đăng ký **vẫn có trong HTML** dù ảnh không tải.
3. Các liên kết `#gioi-thieu`, `#dang-ky` và `#noi-dung-chinh` đều có đích thật trong trang; dùng được mà không cần JavaScript.
4. Nếu vô hiệu hóa JavaScript rồi tải lại, dòng thông báo ẩn không tự xuất hiện, nhưng văn bản quan trọng vẫn đầy đủ. Trình duyệt có thể hiển thị biểu tượng ảnh lỗi hoặc `alt` tùy môi trường.
5. Khi tắt CSS, cấu trúc `header`, `nav`, `main`, `section`, `figure`, `figcaption` và danh sách vẫn có nghĩa. Kiểu khung của ảnh có thể mất, nhưng người dùng vẫn tìm được cách tham gia.

Ví dụ chỉ minh họa **khả năng phục hồi về nội dung**, không phải một dịch vụ đăng ký thực tế. Không cần cung cấp URL bên ngoài, máy chủ hay ảnh thật để hoàn thành bài học.

## 9. Lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao gây vấn đề? | Cách khắc phục |
| --- | --- | --- |
| Không ghi `alt` cho ảnh mang thông tin. | Người không thấy ảnh có thể mất nội dung quan trọng. | Viết `alt` theo chức năng và ngữ cảnh. |
| Dùng `alt="image"` hoặc tên tệp làm văn bản thay thế. | Không truyền đạt thông tin cần thiết. | Mô tả điều người dùng cần biết, ngắn gọn và cụ thể. |
| Dùng `alt=""` cho ảnh là liên kết duy nhất, không có chữ. | Liên kết có thể mất tên truy cập được. | Dùng `alt` thể hiện đích/chức năng hoặc thêm nhãn chữ thật. |
| Bỏ `alt` ở ảnh trang trí thay vì đặt `alt=""`. | Công nghệ hỗ trợ có thể công bố thông tin vô ích. | Đặt thuộc tính alt rỗng cho ảnh thuần trang trí. |
| Cất toàn bộ giờ, địa chỉ, giá hoặc hướng dẫn trong áp phích. | Khi ảnh lỗi, thông tin chính biến mất. | Trình bày dữ liệu quan trọng bằng HTML gần ảnh. |
| Cho rằng `figcaption` luôn thay được `alt`. | Chú thích có thể không mô tả thông tin riêng trong hình. | Dùng `alt` và `figcaption` đúng hai vai trò. |
| Giả định `picture` sẽ tự chuyển nguồn khi một URL trả 404. | Chọn nguồn theo điều kiện khác với retry khi mạng lỗi. | Kiểm tra tất cả biến thể và giữ nội dung văn bản thay thế. |
| Chỉ kiểm tra `src` trong khi có `srcset`. | Trình duyệt có thể chọn URL khác. | Xem `currentSrc` và Network để biết nguồn thực tế. |
| Thấy ảnh chưa tải và kết luận URL sai. | Có thể do tải trì hoãn hoặc mạng chậm. | Quan sát thời điểm yêu cầu và trạng thái Network. |
| Trình duyệt hiện ảnh lỗi, lập trình viên chỉ đổi CSS để ẩn ảnh. | Người dùng vẫn có thể thiếu thông tin. | Đảm bảo nội dung thay thế và thao tác nằm trong HTML. |
| Dùng ảnh làm nút nhưng không có chữ hoặc tên truy cập được. | Người dùng bàn phím và trình đọc màn hình khó biết thao tác. | Dùng phần tử tương tác thật, thêm nhãn rõ ràng. |
| Lấy lỗi ảnh làm lý do bỏ toàn bộ vùng nội dung. | Người dùng mất luôn tiêu đề, mô tả hoặc liên kết. | Chỉ xử lý phần ảnh; không xóa thông tin liên quan. |
| Sửa ảnh lỗi bằng cách tắt CSP tùy tiện. | Làm yếu bảo mật của website. | Xác định `img-src` và cấp nguồn hợp lệ đúng cách. |
| Chỉ thử với mạng nhanh và ảnh đã cache. | Không phát hiện lỗi mạng, 404 hay trải nghiệm khi tệp thiếu. | Kiểm tra trong Network, chặn ảnh hoặc mô phỏng lỗi có chủ đích. |

## 10. Thực hành và tự đối chiếu

### Bài A — Phân loại alt theo ngữ cảnh

Với từng tình huống, hãy chọn `alt` phù hợp hoặc quyết định rằng ảnh chỉ trang trí:

1. Một họa tiết trang trí nằm dưới tiêu đề “Lịch sinh hoạt”.
2. Ảnh phòng đọc cho thấy ba bàn, mỗi bàn sáu chỗ; số chỗ là thông tin chính của đoạn giới thiệu.
3. Biểu tượng kính lúp đứng bên cạnh chữ “Tìm kiếm” bên trong cùng nút.
4. Ảnh biểu tượng là nội dung duy nhất bên trong liên kết mở trang “Hỗ trợ”.
5. Biểu đồ về số lượt tham gia trong ba tháng, có số 20, 28, 35. Người đọc phải hiểu xu hướng và đọc được số liệu khi không có ảnh.

### Bài B — Gỡ lỗi một đường dẫn

Giả sử trang mở ở `https://example.test/su-kien/index.html` và bạn viết:

~~~html
<img
  src="images/ap-phich.png"
  alt="Áp phích Ngày hội đọc sách"
>
~~~

Máy chủ thực tế chỉ có tệp `https://example.test/images/ap-phich.png`.

1. URL ảnh hiện tại được trình duyệt yêu cầu là gì?
2. Sửa `src` theo hai cách khác nhau (một dùng URL bắt đầu từ gốc website, một dùng URL tương đối).
3. Nếu đổi thành `/images/ap-phich.png` mà vẫn không thấy ảnh, hãy liệt kê ba hướng kiểm tra ngoài việc đọc lại `src`.
4. Nếu sự kiện được tổ chức lúc 9 giờ tại phòng sinh hoạt, những thông tin nào phải có trong HTML dù áp phích đã có chữ đó?

### Bài C — Cải thiện trang phụ thuộc vào ảnh

Mã dưới đây chỉ có ảnh và một liên kết thiếu tên:

~~~html
<main>
  <h1>Ngày hội sách</h1>
  <img src="images/thong-bao.jpg" alt="Thông báo">
  <a href="#dang-ky">
    <img src="images/nut.png" alt="">
  </a>
</main>
~~~

Yêu cầu:

- Viết bằng HTML giờ tổ chức (9 giờ sáng thứ Bảy), địa điểm (phòng sinh hoạt) và phí (miễn phí).
- Đổi liên kết thành một liên kết có tên đọc được như **Cách tham gia**.
- Tạo một `section id="dang-ky"` chứa hướng dẫn đăng ký trực tiếp tại quầy, để liên kết có đích.
- Giữ ảnh như phần minh họa bổ sung; cung cấp `alt` hợp lý dựa trên những thông tin đã có.
- Giải thích vì sao người đọc vẫn hoàn thành được mục tiêu nếu cả hai URL ảnh đều bị lỗi.

### Bài D — Kiểm thử không có ảnh

Mở trang `index.html` ở mục 8:

1. Quan sát URL ảnh trong Network khi tệp minh họa không tồn tại. Kiểm tra trạng thái lỗi thực tế (ví dụ file local có thể không hiển thị status HTTP).
2. Tắt JavaScript và tải lại trang. Xác định thông tin nào vẫn đọc được và vai trò của `alt`.
3. Bật lại JavaScript rồi xem `ghi-chu-anh` xuất hiện ra sao sau lỗi.
4. Thêm một tệp ảnh thật vào đúng đường dẫn, tải lại trang và kiểm tra thông báo lỗi không còn xuất hiện.
5. Tắt CSS hoặc chặn tải ảnh, dùng Tab/Enter để đi đến phần **Cách tham gia**.
6. Thử thêm `loading="lazy"` cho một ảnh nằm xa đầu trang và giải thích vì sao “chưa tải” không nhất thiết là “lỗi”.

### Gợi ý tự đối chiếu

**Bài A:**

1. Họa tiết chỉ trang trí: `alt=""`.
2. Ảnh cung cấp thông tin: ví dụ `alt="Phòng đọc có ba bàn, mỗi bàn sáu chỗ ngồi"`; nên ghi số liệu trong văn bản nếu dùng để quyết định đặt chỗ.
3. Biểu tượng cạnh chữ “Tìm kiếm”: `alt=""` để tránh tên bị lặp.
4. Ảnh là tên duy nhất của liên kết: `alt="Hỗ trợ"` hoặc nhãn phù hợp với đích.
5. Biểu đồ: `alt="Số lượt tham gia tăng từ tháng 1 đến tháng 3"`, kèm bảng HTML có số 20, 28, 35 và tên tháng.

**Bài B:**

1. URL hiện tại là `https://example.test/su-kien/images/ap-phich.png`.
2. Có thể đổi thành `src="/images/ap-phich.png"` hoặc `src="../images/ap-phich.png"`.
3. Kiểm tra status và Request URL trong Network, quyền truy cập/HTTP 403, dữ liệu hoặc định dạng ảnh, CSP, CSS có ẩn ảnh hay không, và các tình huống cache.
4. Thời gian, địa điểm và cách tham gia phải nằm trong HTML vì đây là dữ liệu chính; `alt` không nên là nơi duy nhất chứa lịch.

**Bài C — Một cấu trúc phù hợp:**

~~~html
<main>
  <h1>Ngày hội sách</h1>
  <p>Thời gian: 9 giờ sáng thứ Bảy.</p>
  <p>Địa điểm: Phòng sinh hoạt.</p>
  <p>Phí tham gia: miễn phí.</p>

  <figure>
    <img
      src="images/thong-bao.jpg"
      alt="Áp phích minh họa Ngày hội sách"
      width="600"
      height="800"
    >
    <figcaption>Áp phích của chương trình.</figcaption>
  </figure>

  <p><a href="#dang-ky">Cách tham gia</a></p>

  <section id="dang-ky">
    <h2>Cách tham gia</h2>
    <p>Đăng ký trực tiếp tại quầy hướng dẫn trước giờ bắt đầu.</p>
  </section>
</main>
~~~

Đây là ví dụ có dữ liệu minh họa, không phải thông báo sự kiện thật. Nếu URL ảnh lỗi, các thông tin và liên kết thiết yếu vẫn có sẵn trong HTML.

**Bài D:** Lỗi mạng có thể đến từ đường dẫn, phân quyền hoặc chính sách; trang không cần ảnh để trình bày lịch và cách tham gia. Khi JavaScript tắt, thông báo chỉ hiện bằng script không xuất hiện, nhưng dữ liệu chính vẫn có. Khi có ảnh thật, phần tử hiển thị bình thường. Với ảnh lazy nằm ngoài vùng nhìn, việc chưa có request tải ngay có thể là hành vi dự kiến.

## 11. Danh sách tự kiểm tra

- [ ] Ảnh có `alt` phù hợp với chức năng và bối cảnh; ảnh thuần trang trí dùng `alt=""`.
- [ ] Tôi không dùng tên tệp, chữ “image” hoặc văn bản dài vô nghĩa làm `alt`.
- [ ] Liên kết hoặc nút có ảnh vẫn có tên đọc được và thao tác bằng bàn phím.
- [ ] Giờ, địa điểm, số liệu và cách tham gia quan trọng nằm trong HTML, không chỉ trên áp phích.
- [ ] Ảnh phức tạp có phần diễn giải hoặc bảng dữ liệu HTML khi cần.
- [ ] Tôi phân biệt `alt` với `figcaption`; không dựa vào việc trình duyệt luôn vẽ chữ alt trên ảnh lỗi.
- [ ] Tôi đã kiểm tra đường dẫn thực tế, HTTP status, định dạng dữ liệu, CSS và nguồn ảnh do `srcset` chọn.
- [ ] Tôi không coi `picture` là hệ thống retry đáng tin cậy cho URL 404.
- [ ] Kích thước ảnh được xác định hợp lý để giảm thay đổi bố cục khi tải chậm.
- [ ] JavaScript xử lý lỗi chỉ là bổ sung; nội dung cốt lõi vẫn sử dụng được khi script không chạy.
- [ ] Tôi đã thử tải lại trang khi thiếu ảnh, khi tắt CSS và khi dùng bàn phím.

**Ghi nhớ:** sửa một đường dẫn giúp ảnh hiển thị trở lại, nhưng thiết kế tốt phải chịu được **lỗi có thể tái diễn**. `alt` đúng giúp truyền đạt ý nghĩa của ảnh, còn tiêu đề, đoạn văn, liên kết, danh sách và bảng HTML giữ cho nội dung quan trọng luôn sẵn sàng. Trang có thể mất một hình minh họa mà **không đánh mất thông tin và khả năng sử dụng**.
