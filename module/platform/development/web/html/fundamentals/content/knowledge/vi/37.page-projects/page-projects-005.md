# Tạo trang danh mục dùng danh sách, liên kết và ảnh thích ứng

Trang danh mục là nơi người đọc duyệt một tập hợp bài học, sản phẩm, tài nguyên hoặc sự kiện. Mỗi mục thường có **ảnh đại diện, tiêu đề, mô tả ngắn và đường dẫn đến nội dung chi tiết**. Nếu chỉ dựng các “thẻ” bằng `div` và trang trí CSS, trang có thể trông đẹp nhưng vẫn thiếu ngữ nghĩa: công nghệ hỗ trợ không nhận biết được danh sách, liên kết không có đích thật, ảnh chiếm quá nhiều băng thông trên điện thoại, và khi ảnh hoặc JavaScript lỗi người dùng không thể xác định mục cần mở.

Trong mô-đun **WEB_HTML**, bài thuộc chương **Mẫu trang và thực hành**. Chúng ta sẽ làm một **danh mục tài nguyên học HTML** bằng cấu trúc `ul`/`li`, liên kết `a href`, hình ảnh `img` có `srcset`/`sizes` và bố cục CSS thích ứng. Kết quả cần có HTML đúng ngữ nghĩa, dễ tiếp cận, có trật tự đọc rõ ràng; người đọc vẫn có thể duyệt và mở mục chi tiết khi mạng chậm, hình ảnh 404, CSS không tải hoặc JavaScript bị tắt.

Các tên bài, số lượng và đường dẫn hình trong bài đều là **dữ liệu minh họa**. Những tệp ảnh được liệt kê phải thực sự được chuẩn bị nếu muốn xem ảnh, nhưng nội dung và liên kết cốt lõi của ví dụ hoàn chỉnh vẫn hoạt động ngay cả khi chưa có chúng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân tích một trang danh mục thành **điều hướng, nhóm danh mục, danh sách các mục, nội dung chi tiết và nguồn ảnh**.
- Chọn `ul`/`li` hoặc `ol`/`li` theo ý nghĩa dữ liệu; không dùng `div` thay thế chỉ vì cần lưới CSS.
- Dùng `main`, `nav`, `section`, `article`, các heading và liên kết có tên rõ ràng để tạo đường đọc, đường dẫn và đích `id` hợp lệ.
- Thiết kế một thẻ danh mục có ảnh, tên mục, mô tả và liên kết mà không lồng một `a` bên trong một `a` khác.
- Viết `alt` theo ngữ cảnh; phân biệt ảnh minh họa lặp ý với ảnh có dữ liệu cần diễn đạt.
- Khai báo `src`, `srcset`, `sizes`, `width`, `height`, `loading` và CSS ảnh thích ứng theo đúng vai trò.
- Giải thích khi nào dùng `picture`/`source` cho định dạng hoặc cách cắt ảnh khác nhau; không xem `srcset` là cơ chế tự cứu 404.
- Xây dựng bố cục mobile-first, nhiều cột khi có đủ không gian, không đảo thứ tự DOM.
- Kiểm thử trang với nhiều viewport, DPR, bàn phím, ảnh lỗi, CSS lỗi, JavaScript tắt và liên kết không có đích.
- Tự hoàn thiện một danh mục có thể công bố bằng checklist về nội dung, khả năng tiếp cận và tài nguyên.

## 2. Đọc đề bài như một dự án trang thực tế

Giả sử bạn được giao trang “**Danh mục tài nguyên học HTML**” với bốn mục:

| Mã mục | Nhóm | Tiêu đề hiển thị | Đích trong trang minh họa |
| --- | --- | --- | --- |
| T01 | Nền tảng | Cấu trúc tài liệu HTML | `#bai-cau-truc` |
| T02 | Nền tảng | Liên kết và điều hướng | `#bai-lien-ket` |
| T03 | Thực hành | Bảng dữ liệu đúng ngữ nghĩa | `#bai-bang` |
| T04 | Thực hành | Biểu mẫu có nhãn rõ ràng | `#bai-bieu-mau` |

Trang cần đạt:

1. Có một `h1` nói rõ nội dung trang và một phần điều hướng đến hai nhóm “Nền tảng”, “Thực hành”.
2. Mỗi nhóm là một `section` có `h2`; các thẻ là **mục của một danh sách**.
3. Mỗi thẻ có tiêu đề ở cấp `h3`, ảnh minh họa, mô tả ngắn và liên kết đến nội dung chi tiết có thật.
4. Trên điện thoại nhỏ, danh sách có thể trình bày **một cột**; với đủ không gian chuyển thành hai hoặc ba cột.
5. Ảnh có nhiều biến thể độ phân giải; trình duyệt chọn một nguồn phù hợp mà nội dung không bị kéo méo.
6. Người dùng không cần JavaScript để mở mục hoặc đọc mô tả.
7. Khi các ảnh không tải được, tiêu đề, mô tả và liên kết vẫn còn, không trở thành danh mục những ô trống.
8. Thứ tự DOM và thứ tự đọc theo nhóm không thay đổi khi chuyển breakpoint.
9. Có hướng dẫn kiểm tra các tình huống 320 CSS px, viewport trung bình, desktop, zoom lớn và ảnh lỗi.

**Lựa chọn triển khai:** trong bài thực hành này, các đường dẫn “Xem bài học” là liên kết `#id` đến **phần chi tiết ở ngay dưới danh mục**. Nhờ vậy, tệp `index.html` vẫn có đích thật khi mở cục bộ qua `file://`. Nếu chuyển sang ứng dụng có nhiều trang, bạn có thể thay bằng `href="bai-hoc/cau-truc.html"`, nhưng phải tạo trang đích tương ứng thay vì để một đường dẫn giả.

## 3. Bắt đầu từ cây nội dung, chưa cần CSS

### 3.1. Danh mục là một danh sách

Một thẻ tài nguyên không phải một đoạn văn đứng rời: nó là **một mục trong tập hợp**. Khi không có thứ hạng, dùng `ul`:

~~~html
<section aria-labelledby="ten-nen-tang">
  <h2 id="ten-nen-tang">Nền tảng</h2>

  <ul>
    <li>
      <article>
        <h3>Cấu trúc tài liệu HTML</h3>
        <p>Nhận biết head, body, heading và nội dung chính.</p>
        <a href="#bai-cau-truc">Xem bài Cấu trúc tài liệu HTML</a>
      </article>
    </li>
    <li>
      <article>
        <h3>Liên kết và điều hướng</h3>
        <p>Tạo liên kết có đích rõ và điều hướng bằng bàn phím.</p>
        <a href="#bai-lien-ket">Xem bài Liên kết và điều hướng</a>
      </article>
    </li>
  </ul>
</section>
~~~

Trong cấu trúc này:

- `section` nhóm các tài nguyên cùng chủ đề và có heading xác định.
- `ul` mô tả một tập hợp không có thứ hạng; `li` biểu diễn từng mục.
- `article` phù hợp khi mỗi thẻ có nội dung tương đối độc lập, có thể tái sử dụng hoặc phân phối riêng. Với thẻ đơn giản, có thể không cần `article` bên trong `li`.
- `h3` đứng dưới `h2` của nhóm, tạo phân cấp rõ ràng.
- `a href` thực hiện điều hướng. Giá trị `href="#bai-cau-truc"` đòi hỏi **phần tử có `id="bai-cau-truc"` thực sự tồn tại**.

Nếu danh sách là **bảng xếp hạng có thứ tự ý nghĩa** như “5 bài học phổ biến nhất theo lượt xem”, `ol` có thể phù hợp. Không dùng `ol` chỉ để trình bày số thứ tự trang trí.

### 3.2. CSS grid không xóa vai trò của ul/li

~~~css
.danh-sach-the {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
  list-style: none;
  padding: 0;
}

.danh-sach-the > li {
  min-width: 0;
}
~~~

Dù `ul` hiển thị thành lưới thẻ, nó **vẫn là một danh sách về mặt HTML**. Không cần chuyển sang `div` cho dễ dùng Grid. Trong một số kết hợp trình duyệt/công nghệ hỗ trợ, CSS bỏ dấu đầu dòng có thể ảnh hưởng cách danh sách được công bố; nếu kiểm thử xác nhận vấn đề, bạn có thể giữ dấu đầu dòng được thiết kế hoặc thêm `role="list"` phù hợp cho `ul`. Đừng thêm ARIA tràn lan nếu phần tử gốc đã đáp ứng tốt.

### 3.3. Heading khác với link

Heading mô tả **một phần nội dung**, còn link là **hành động điều hướng**. Có thể cho tên tài nguyên trở thành link:

~~~html
<li>
  <article>
    <h3>
      <a href="#bai-bang">Bảng dữ liệu đúng ngữ nghĩa</a>
    </h3>
    <p>Dùng caption, th và scope để đọc bảng rõ ràng.</p>
  </article>
</li>
~~~

Cách này ngắn và dễ truy cập. Không nhất thiết phải thêm một nút “Xem thêm” chung chung vào mỗi thẻ. Nếu có hai liên kết trong một thẻ dẫn tới **hai đích khác nhau**, mỗi link phải có tên riêng nói rõ tác dụng.

### 3.4. Không lồng liên kết

Sai:

~~~html
<!-- Sai: a không được lồng a -->
<a href="#bai-cau-truc">
  <h3>Cấu trúc tài liệu HTML</h3>
  <a href="#bai-cau-truc">Xem chi tiết</a>
</a>
~~~

Trình phân tích HTML có quy tắc phục hồi lỗi khi gặp `a` lồng nhau, vì vậy DOM được tạo có thể **khác ý định**. Trình đọc màn hình và bàn phím cũng có thể gặp thứ tự tương tác khó hiểu. Chọn một trong hai cách:

- **Một link bọc ảnh và tên**, phần mô tả ở ngoài link.
- **Một link trong heading** và ảnh ở ngoài, nếu ảnh không cần nhấp.
  
Không biến cả `li` thành phần tử có `onclick` mà thiếu liên kết `href` thật.

## 4. Thiết kế liên kết danh mục có đích đáng tin cậy

### 4.1. Đường dẫn nội bộ, tương đối và tuyệt đối

~~~html
<!-- Cùng tài liệu, trỏ tới id đã tồn tại -->
<a href="#bai-cau-truc">Đọc mục Cấu trúc tài liệu HTML</a>

<!-- Tài liệu cùng website; phải có file hoặc route thật -->
<a href="bai-hoc/cau-truc.html">Đọc bài Cấu trúc tài liệu HTML</a>

<!-- Địa chỉ công khai bên ngoài; cần kiểm tra trước khi xuất bản -->
<a href="https://developer.mozilla.org/en-US/docs/Web/HTML">
  Tài liệu HTML trên MDN
</a>
~~~

Với trang danh mục có nhiều file, đường dẫn tương đối được giải quyết từ **URL cơ sở của tài liệu**, có thể bị ảnh hưởng bởi `<base href="...">` nếu trang khai báo. Khi làm bài thực hành bằng một tệp, dùng đích `#id` để tránh nhầm địa chỉ máy chủ với vị trí tệp cục bộ.

### 4.2. Tên liên kết phải nói rõ đích

Nếu danh mục có bốn link đều ghi “Chi tiết”, người dùng duyệt danh sách liên kết riêng có thể khó biết link nào thuộc mục nào. Có thể viết:

~~~html
<a href="#bai-bieu-mau">Xem bài Biểu mẫu có nhãn rõ ràng</a>
~~~

Hoặc đặt link vào heading của chính thẻ; văn bản link là tên bài. Tránh `href="#"`, `javascript:void(0)` hoặc nút giả dùng để điều hướng. Chúng không cung cấp URL hữu ích cho mở tab mới, sao chép địa chỉ, lịch sử hoặc khi JavaScript không chạy.

Nếu link mở trang khác trong tab mới (`target="_blank"`), cân nhắc thông báo hành vi này khi có tác động đáng kể, và dùng `rel="noopener"` khi phù hợp. Nhưng **không cần mở tab mới** cho việc đi từ danh mục đến bài chi tiết thông thường.

### 4.3. Có điều hướng nhóm và liên kết bỏ qua

~~~html
<a class="bo-qua" href="#noi-dung">Đến nội dung chính</a>

<header>
  <nav aria-label="Các nhóm tài nguyên">
    <ul>
      <li><a href="#nen-tang">Nền tảng</a></li>
      <li><a href="#thuc-hanh">Thực hành</a></li>
    </ul>
  </nav>
</header>

<main id="noi-dung">
  <h1>Danh mục tài nguyên học HTML</h1>
  <section id="nen-tang" aria-labelledby="ten-nen-tang">
    <h2 id="ten-nen-tang">Nền tảng</h2>
  </section>
  <section id="thuc-hanh" aria-labelledby="ten-thuc-hanh">
    <h2 id="ten-thuc-hanh">Thực hành</h2>
  </section>
</main>
~~~

`nav` có tên khi trên trang có nhiều vùng điều hướng khác nhau. Link bỏ qua (`skip link`) hỗ trợ người dùng bàn phím đi thẳng đến `main` thay vì Tab qua các link lặp lại. Không giấu skip link bằng `display:none` rồi mong nó có thể nhận focus; nên đặt ngoài vùng nhìn bình thường và hiện khi focus.

## 5. Ảnh thích ứng: hiểu vai trò từng thuộc tính

### 5.1. Một ảnh đơn phải co giãn trước

~~~html
<img
  src="images/cau-truc-480.jpg"
  alt="Minh họa các khối header, main và footer của trang"
  width="480"
  height="270"
>
~~~

~~~css
.anh-the {
  display: block;
  width: 100%;
  height: auto;
}
~~~

`width="480"` và `height="270"` mô tả tỉ lệ nội tại 16:9, giúp trình duyệt dự trữ không gian khi ảnh chưa tải, giảm xô lệch bố cục. CSS `width: 100%; height: auto` giúp ảnh co giãn theo bề rộng thẻ mà không méo tỉ lệ. Nếu thẻ có bề rộng lớn hơn ảnh thật, ảnh 480 px có thể bị phóng lớn và giảm sắc nét; khi đó nên cung cấp biến thể độ phân giải cao hơn.

Nếu các ảnh có tỉ lệ khác nhau và thiết kế muốn cùng khung, cần thống nhất cách cắt ảnh lúc chuẩn bị tài nguyên hoặc cân nhắc `aspect-ratio` + `object-fit: cover`, đồng thời kiểm tra rằng phần ảnh bị cắt **không chứa thông tin thiết yếu**.

### 5.2. srcset với width descriptor

~~~html
<img
  src="images/cau-truc-480.jpg"
  srcset="
    images/cau-truc-480.jpg 480w,
    images/cau-truc-960.jpg 960w
  "
  sizes="(min-width: 64rem) 360px, (min-width: 42rem) 46vw, 92vw"
  alt="Sơ đồ ba vùng header, main và footer"
  width="480"
  height="270"
>
~~~

Ý nghĩa:

- `src` cung cấp một URL ảnh thông thường, hữu ích làm đường dự phòng cho môi trường không sử dụng `srcset` và trong các trường hợp lựa chọn nguồn phù hợp.
- `srcset` khai báo **hai ứng viên cùng nội dung ảnh** với chiều rộng tài nguyên thực tế 480 và 960 pixel. Con số `480w`/`960w` phải khớp độ rộng thực của tệp, không phải chỉ là nhãn tùy ý.
- `sizes` ước lượng **chiều rộng hiển thị (slot size)** của ảnh theo viewport; các điều kiện được xét theo thứ tự.
- Ở viewport rộng từ 64rem, thẻ dự kiến khoảng 360 CSS px; từ 42rem đến dưới 64rem, ảnh dự kiến khoảng 46vw; còn hẹp hơn khoảng 92vw.
- Trình duyệt kết hợp thông tin slot, DPR, zoom và các điều kiện thực tế để chọn ứng viên. Bạn **không thể buộc chính xác mọi thiết bị chọn file nào** chỉ từ một con số viewport.
- `width`/`height` tiếp tục giúp định hình khung và tỉ lệ ảnh; chúng không mâu thuẫn với việc chọn tệp khác trong `srcset` nếu các biến thể giữ cùng tỉ lệ.

**Quan trọng:** `srcset`/`sizes` dùng để **chọn tài nguyên phù hợp**, không phải cơ chế thử lại mọi nguồn nếu URL đã chọn trả 404. Hãy tải lên đủ biến thể và kiểm tra từng URL.

### 5.3. sizes phải khớp bố cục thực tế

Nếu CSS chỉ có một cột ở điện thoại và ba cột ở desktop, nhưng `sizes="100vw"` cho mọi kích thước, trình duyệt có thể chọn ảnh lớn hơn cần thiết ở desktop. Ngược lại, nếu khai báo slot quá nhỏ so với cột thực, ảnh có thể kém sắc nét trên màn hình DPR cao.

Dùng cùng breakpoint trong CSS và `sizes` là **điểm bắt đầu hợp lý**, sau đó xác minh bằng Network và `currentSrc`:

~~~js
const anh = document.querySelector(".anh-the");

if (anh) {
  console.log({
    currentSrc: anh.currentSrc,
    renderedWidth: Math.round(anh.getBoundingClientRect().width),
    naturalWidth: anh.naturalWidth,
    naturalHeight: anh.naturalHeight
  });
}
~~~

`currentSrc` cho biết URL đang được trình duyệt chọn cho phần tử ảnh ở thời điểm kiểm tra; với lazy loading, cần đưa ảnh vào vùng tải phù hợp rồi mới diễn giải. `naturalWidth`/`naturalHeight` có thể phản ánh kích thước nội tại mà trình duyệt báo, không thay thế việc xác minh kích thước **tệp thực** và dữ liệu `w` của `srcset`.

### 5.4. srcset với x descriptor

Khi ảnh có **kích thước hiển thị gần như cố định**, ví dụ avatar 96 CSS px, có thể dùng:

~~~html
<img
  src="images/avatar-96.png"
  srcset="images/avatar-96.png 1x, images/avatar-192.png 2x"
  width="96"
  height="96"
  alt="Ảnh đại diện của tác giả Minh"
>
~~~

`1x` và `2x` gợi ý các bản có mật độ ảnh khác nhau cho cùng kích thước hiển thị dự định. **Không trộn các descriptor `w` và `x` trong cùng danh sách ứng viên**. Với ảnh thẻ thay đổi độ rộng theo lưới, `w` cộng `sizes` thường phù hợp hơn.

### 5.5. picture cho định dạng hoặc art direction

Nếu cùng một hình có cả WebP và JPEG, hoặc cần ảnh cắt hẹp khác với ảnh ngang trên desktop, dùng `picture`:

~~~html
<picture>
  <source
    type="image/webp"
    srcset="
      images/cau-truc-480.webp 480w,
      images/cau-truc-960.webp 960w
    "
    sizes="(min-width: 42rem) 46vw, 92vw"
  >
  <img
    src="images/cau-truc-480.jpg"
    srcset="
      images/cau-truc-480.jpg 480w,
      images/cau-truc-960.jpg 960w
    "
    sizes="(min-width: 42rem) 46vw, 92vw"
    alt="Sơ đồ vị trí header, main và footer"
    width="480"
    height="270"
  >
</picture>
~~~

`source` là phần tử rỗng (void element), không có `</source>`; `picture` có thẻ đóng và **phải chứa một `img` phù hợp** làm phần tử hình chính. Trình duyệt có thể chọn source theo kiểu định dạng được hỗ trợ và điều kiện media. Với *art direction*, thêm `media` ở `source` cho các bản cắt ảnh khác nhau; cần bảo đảm mọi bản cắt đều giữ thông tin cần thiết và chú ý tỉ lệ kích thước.

`picture` không phải phương án bảo đảm fallback khi một tệp WebP bị **404**: chọn định dạng và khôi phục lỗi mạng là hai vấn đề khác nhau.

### 5.6. loading, decoding và độ ưu tiên

~~~html
<!-- Ảnh đầu trang: không cần trì hoãn nếu quan trọng cho phần đang xem -->
<img
  src="images/cau-truc-480.jpg"
  alt=""
  width="480"
  height="270"
>

<!-- Ảnh ở dưới: có thể tải trì hoãn khi phù hợp -->
<img
  src="images/bieu-mau-480.jpg"
  alt=""
  width="480"
  height="270"
  loading="lazy"
  decoding="async"
>
~~~

`loading="lazy"` là **gợi ý trì hoãn tải**; hành vi phụ thuộc trình duyệt và khoảng cách tới viewport. Không dùng lazy loading cho tất cả ảnh mà không cân nhắc ảnh đầu màn hình và hiệu năng. `decoding="async"` là gợi ý về cách giải mã, **không tạo fallback** nếu URL hỏng.

Với một ảnh được xác định chắc chắn là ảnh nội dung quan trọng xuất hiện ngay đầu trang, có thể cân nhắc ưu tiên tải phù hợp sau khi đo hiệu năng, nhưng không nên thêm `fetchpriority="high"` hàng loạt vào mọi thẻ danh mục.

## 6. alt cho ảnh thẻ: tránh lặp nhưng không bỏ thông tin

### 6.1. Khi ảnh chỉ lặp ý của tên mục

Trong một thẻ mà link chứa cả thumbnail minh họa chung và tiêu đề có tên đầy đủ, ảnh có thể chỉ mang tính **trang trí hoặc lặp ý**. Khi đó `alt=""` là lựa chọn hợp lý:

~~~html
<li>
  <article>
    <a href="#bai-lien-ket">
      <img
        src="images/lien-ket-480.jpg"
        alt=""
        width="480"
        height="270"
      >
      <h3>Liên kết và điều hướng</h3>
    </a>
    <p>Tạo đường dẫn có tên rõ và đích hợp lệ.</p>
  </article>
</li>
~~~

Tên link được xác định từ **heading “Liên kết và điều hướng”**. Đọc thêm một alt như “Ảnh minh họa của liên kết và điều hướng” có thể làm tên liên kết dài và lặp. Dùng `alt=""` **khác với việc bỏ hẳn `alt`**: nó là quyết định có chủ đích rằng ảnh không truyền thông tin bổ sung cần đọc.

### 6.2. Khi ảnh có thông tin riêng

Nếu hình thể hiện **một trạng thái hoặc dữ liệu** không có ở tên và mô tả, viết alt theo ngữ cảnh:

~~~html
<figure>
  <img
    src="images/so-do-dieu-huong.png"
    alt="Trang chủ dẫn đến ba mục: Bài học, Bài tập và Tài liệu"
    width="720"
    height="360"
  >
  <figcaption>Hình minh họa cấu trúc điều hướng của website.</figcaption>
</figure>
~~~

`figcaption` cung cấp chú thích hiển thị. `alt` diễn đạt nội dung trực quan mà người không xem ảnh vẫn cần. Nếu biểu đồ hoặc sơ đồ phức tạp, cung cấp giải thích dài hoặc bảng dữ liệu ngay trong HTML; một đoạn alt ngắn không nhất thiết thay thế được tất cả thông tin.

### 6.3. Ảnh lỗi không được làm thẻ danh mục vô nghĩa

Một ảnh có `alt=""` bị lỗi có thể không hiển thị nội dung thay thế có ý nghĩa, vì **tên bài và mô tả đã nằm trong HTML**. Điều này có thể chấp nhận cho thumbnail trang trí, nhưng hãy kiểm tra thẻ vẫn có kích thước hợp lý và link dễ bấm.

Với ảnh mang thông tin, alt giúp công nghệ hỗ trợ truy cập nội dung, nhưng **không bảo đảm mọi trình duyệt sẽ in/hiển thị alt thay ảnh lỗi theo cùng cách**. Nếu dữ liệu thiết yếu chỉ nằm trong hình, thêm văn bản bên cạnh.

## 7. Bố cục danh mục mobile-first bằng CSS

### 7.1. Bắt đầu một cột, mở rộng theo không gian

~~~css
*,
*::before,
*::after {
  box-sizing: border-box;
}

body {
  margin: 0;
  font-family: system-ui, sans-serif;
  line-height: 1.6;
}

.container {
  width: min(calc(100% - 2rem), 72rem);
  margin-inline: auto;
}

.danh-sach-the {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1rem;
  list-style: none;
  margin: 0;
  padding: 0;
}

.danh-sach-the > li,
.the-danh-muc {
  min-width: 0;
}

.anh-the {
  display: block;
  width: 100%;
  height: auto;
}

@media (min-width: 42rem) {
  .danh-sach-the {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (min-width: 64rem) {
  .danh-sach-the {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
~~~

Điểm `42rem` và `64rem` ở đây là các **ngưỡng minh họa theo nội dung**. Khi thiết kế thật, kiểm tra độ dài tiêu đề, mô tả và độ rộng tối thiểu của thẻ, rồi chọn breakpoint phù hợp. Đừng đặt breakpoints dựa vào tên mẫu điện thoại.

### 7.2. Giữ thứ tự DOM nhất quán

CSS Grid có thể phân phối các `li` thành nhiều cột nhưng **thứ tự DOM vẫn theo chuỗi đã viết**. Tránh sử dụng `order` hoặc `grid-row`/`grid-column` để đảo các mục quan trọng giữa các kích thước. Khi CSS bị tắt, người đọc sẽ vẫn gặp “Cấu trúc” → “Liên kết” → “Bảng” → “Biểu mẫu” theo nhóm.

Nếu sử dụng bộ lọc/sắp xếp bằng script, cần cập nhật thông báo trạng thái và giữ focus hợp lý; không nên khiến kết quả bị loại khỏi màn hình nhưng vẫn nhận focus bằng một cách ẩn không chính xác.

### 7.3. Thẻ có vùng bấm và trạng thái focus rõ

~~~css
.the-danh-muc {
  border: 1px solid #777;
  border-radius: 0.5rem;
  overflow: hidden;
  background: #fff;
}

.the-danh-muc a {
  display: block;
  color: inherit;
  text-decoration: none;
}

.the-danh-muc a:hover h3,
.the-danh-muc a:focus-visible h3 {
  text-decoration: underline;
}

a:focus-visible {
  outline: 3px solid #0b57d0;
  outline-offset: 3px;
}

.the-danh-muc p,
.the-danh-muc h3 {
  margin-inline: 0.85rem;
}
~~~

Khi link bọc ảnh và heading, vùng bấm bao gồm hai phần đó; đoạn mô tả có thể nằm ngoài link. Đừng tạo hai vùng tương tác chồng lên nhau hoặc dùng `pointer-events` làm ẩn lỗi về thứ tự focus.

Thẻ có thể cần hiệu ứng hover, nhưng **không ẩn tên, giá hoặc thông tin quan trọng đến khi hover**; trên thiết bị cảm ứng không có trạng thái hover đáng tin cậy như chuột.

### 7.4. Chuỗi dài và bố cục hẹp

~~~css
.the-danh-muc h3,
.the-danh-muc p {
  overflow-wrap: anywhere;
}
~~~

Đây là biện pháp để từ hoặc URL dài có thể xuống dòng. Tuy nhiên, không cần dùng `word-break: break-all` cho mọi văn bản tiếng Việt vì có thể làm mất khả năng đọc. Nếu thấy cuộn ngang toàn trang, dùng Developer Tools tìm phần tử gây tràn thay vì che nó bằng `body { overflow-x: hidden; }`.

## 8. Hoàn thiện hành vi trước khi thêm JavaScript

### 8.1. Không cần script để duyệt danh mục

Liên kết `href="#nen-tang"`, `href="#thuc-hanh"` và `href="#bai-cau-truc"` hoạt động bằng khả năng gốc của HTML. Danh sách có thể cuộn và dùng bằng bàn phím. Với dự án chỉ cần duyệt, **không cần JavaScript**.

Nếu muốn tạo bộ lọc theo từ khóa hoặc phân trang, hãy cân nhắc phương án **trang có URL thật** hoặc biểu mẫu `GET` được máy chủ xử lý:

~~~html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Tìm tài nguyên</label>
  <input id="tu-khoa" name="q" type="search">
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Chỉ sử dụng mẫu này khi website có route `/tim-kiem` hoạt động. Trong ví dụ một tệp độc lập ở mục 9, chúng ta **không thêm biểu mẫu giả** vì không có máy chủ xử lý.

### 8.2. Nếu thêm bộ lọc client-side, giữ nội dung gốc

Một bộ lọc JavaScript có thể ẩn các mục không khớp từ khóa nhưng nên:

1. Có dữ liệu bài học ban đầu ngay trong HTML.
2. Có `label` thật cho input; không dựa vào placeholder.
3. Khi cập nhật kết quả, dùng `hidden` cho những mục không hiển thị thay vì chỉ làm `opacity: 0` khiến link vô hình vẫn có thể nhận focus.
4. Hiển thị thông báo số kết quả trong một phần tử như `<p role="status">`, có nội dung mặc định hợp lý.
5. Chỉ hiện điều khiển lọc phụ thuộc JavaScript sau khi đã gắn sự kiện; nếu không có script, danh sách đầy đủ vẫn xem được.
6. Không xem `<noscript>` là cơ chế bắt lỗi cho file script 404 hoặc API thất bại khi scripting vẫn bật.

Bộ lọc tại client chỉ tìm trong **những mục đã tải về**, không tự động tìm được toàn bộ kho dữ liệu của hệ thống. Nếu có phân trang, kết quả cần rõ phạm vi và cơ chế tìm kiếm.

## 9. Ví dụ hoàn chỉnh: trang danh mục HTML, CSS nội tuyến và ảnh responsive

Ví dụ sau là trang `index.html` có thể mở bằng trình duyệt và **không cần JavaScript hay backend**. Toàn bộ tiêu đề, mô tả, điều hướng và phần chi tiết nằm trong tệp HTML; các liên kết `#id` đều có đích.

**Tài nguyên ảnh là tùy chọn**: muốn xem thumbnail và quan sát việc chọn `srcset`, hãy chuẩn bị các tệp `images/*.jpg` theo bảng ở mục 10. Nếu chưa có ảnh, bạn vẫn đọc và điều hướng toàn bộ danh mục, nhưng trình duyệt sẽ phát sinh request lỗi cho các ảnh. Đây là cách thử khả năng sử dụng khi thiếu tài nguyên, không phải dấu hiệu đã hoàn thành phần chuẩn bị ảnh.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Danh mục tài nguyên học HTML có ảnh thích ứng và liên kết nội bộ."
    >
    <title>Danh mục tài nguyên học HTML</title>
    <style>
      *,
      *::before,
      *::after {
        box-sizing: border-box;
      }

      body {
        margin: 0;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
        color: #202124;
        background: #fff;
      }

      .container {
        width: min(calc(100% - 2rem), 72rem);
        margin-inline: auto;
      }

      .bo-qua {
        position: absolute;
        top: -10rem;
        left: 1rem;
        padding: 0.5rem;
        background: #fff;
        color: #111;
      }

      .bo-qua:focus {
        top: 0.5rem;
      }

      nav ul {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem 1.5rem;
        padding-left: 1.25rem;
      }

      section {
        margin-block: 2rem;
      }

      .danh-sach-the {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 1.25rem;
        list-style: none;
        margin: 0;
        padding: 0;
      }

      .danh-sach-the > li {
        min-width: 0;
      }

      .the-danh-muc {
        height: 100%;
        border: 1px solid #777;
        border-radius: 0.6rem;
        overflow: hidden;
        background: #fff;
      }

      .the-danh-muc > a {
        display: block;
        color: inherit;
        text-decoration: none;
      }

      .the-danh-muc > a:hover h3,
      .the-danh-muc > a:focus-visible h3 {
        text-decoration: underline;
      }

      .anh-the {
        display: block;
        width: 100%;
        height: auto;
        background: #efefef;
      }

      .the-danh-muc h3,
      .the-danh-muc p {
        margin: 0.8rem 1rem;
        overflow-wrap: anywhere;
      }

      .chi-tiet article {
        padding-block: 0.75rem;
        border-top: 1px solid #bbb;
      }

      a:focus-visible {
        outline: 3px solid #0b57d0;
        outline-offset: 3px;
      }

      @media (min-width: 42rem) {
        .danh-sach-the {
          grid-template-columns: repeat(2, minmax(0, 1fr));
        }
      }

      @media (min-width: 64rem) {
        .danh-sach-the {
          grid-template-columns: repeat(3, minmax(0, 1fr));
        }
      }

      @media print {
        .danh-sach-the {
          display: block;
        }

        .danh-sach-the > li {
          margin-bottom: 1rem;
          break-inside: avoid;
        }

        nav,
        .bo-qua {
          display: none;
        }
      }
    </style>
  </head>
  <body>
    <a class="bo-qua" href="#noi-dung">Đến nội dung chính</a>

    <header class="container">
      <p><strong>Thư viện tài nguyên học HTML</strong></p>
      <nav aria-label="Điều hướng nhóm tài nguyên">
        <ul>
          <li><a href="#nen-tang">Nền tảng</a></li>
          <li><a href="#thuc-hanh">Thực hành</a></li>
          <li><a href="#chi-tiet">Nội dung chi tiết</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung" class="container">
      <h1>Danh mục tài nguyên học HTML</h1>
      <p>
        Chọn tên tài nguyên để chuyển đến phần mô tả chi tiết
        ngay trong trang. Các ảnh chỉ có mục đích minh họa;
        nội dung học tập nằm ở tiêu đề và văn bản.
      </p>

      <section id="nen-tang" aria-labelledby="tieu-de-nen-tang">
        <h2 id="tieu-de-nen-tang">Nền tảng</h2>

        <ul class="danh-sach-the" role="list">
          <li>
            <article class="the-danh-muc">
              <a href="#bai-cau-truc">
                <img
                  class="anh-the"
                  src="images/cau-truc-480.jpg"
                  srcset="images/cau-truc-480.jpg 480w, images/cau-truc-960.jpg 960w"
                  sizes="(min-width: 64rem) 360px, (min-width: 42rem) 46vw, 92vw"
                  alt=""
                  width="480"
                  height="270"
                >
                <h3>Cấu trúc tài liệu HTML</h3>
              </a>
              <p>
                Hiểu vai trò của head, body, main và các tiêu đề.
              </p>
            </article>
          </li>

          <li>
            <article class="the-danh-muc">
              <a href="#bai-lien-ket">
                <img
                  class="anh-the"
                  src="images/lien-ket-480.jpg"
                  srcset="images/lien-ket-480.jpg 480w, images/lien-ket-960.jpg 960w"
                  sizes="(min-width: 64rem) 360px, (min-width: 42rem) 46vw, 92vw"
                  alt=""
                  width="480"
                  height="270"
                  loading="lazy"
                >
                <h3>Liên kết và điều hướng</h3>
              </a>
              <p>
                Liên kết có tên rõ, đích hợp lệ và thứ tự Tab.
              </p>
            </article>
          </li>
        </ul>
      </section>

      <section id="thuc-hanh" aria-labelledby="tieu-de-thuc-hanh">
        <h2 id="tieu-de-thuc-hanh">Thực hành</h2>

        <ul class="danh-sach-the" role="list">
          <li>
            <article class="the-danh-muc">
              <a href="#bai-bang">
                <img
                  class="anh-the"
                  src="images/bang-480.jpg"
                  srcset="images/bang-480.jpg 480w, images/bang-960.jpg 960w"
                  sizes="(min-width: 64rem) 360px, (min-width: 42rem) 46vw, 92vw"
                  alt=""
                  width="480"
                  height="270"
                  loading="lazy"
                >
                <h3>Bảng dữ liệu đúng ngữ nghĩa</h3>
              </a>
              <p>
                Dùng caption, th và scope để đọc bảng có nghĩa.
              </p>
            </article>
          </li>

          <li>
            <article class="the-danh-muc">
              <a href="#bai-bieu-mau">
                <img
                  class="anh-the"
                  src="images/bieu-mau-480.jpg"
                  srcset="images/bieu-mau-480.jpg 480w, images/bieu-mau-960.jpg 960w"
                  sizes="(min-width: 64rem) 360px, (min-width: 42rem) 46vw, 92vw"
                  alt=""
                  width="480"
                  height="270"
                  loading="lazy"
                >
                <h3>Biểu mẫu có nhãn rõ ràng</h3>
              </a>
              <p>
                Tổ chức label, input, button và thông báo trạng thái.
              </p>
            </article>
          </li>
        </ul>
      </section>

      <section
        id="chi-tiet"
        class="chi-tiet"
        aria-labelledby="tieu-de-chi-tiet"
      >
        <h2 id="tieu-de-chi-tiet">Nội dung chi tiết</h2>
        <p>
          Phần này là đích thật cho các liên kết danh mục,
          kể cả khi trang được mở không có mạng.
        </p>

        <article id="bai-cau-truc" aria-labelledby="ten-cau-truc">
          <h3 id="ten-cau-truc">Cấu trúc tài liệu HTML</h3>
          <p>
            Một trang cần doctype, html có lang, head chứa
            metadata và body chứa nội dung người đọc sử dụng.
          </p>
          <p><a href="#nen-tang">Quay lại nhóm Nền tảng</a></p>
        </article>

        <article id="bai-lien-ket" aria-labelledby="ten-lien-ket">
          <h3 id="ten-lien-ket">Liên kết và điều hướng</h3>
          <p>
            Mỗi liên kết cần href hợp lệ, tên đích dễ hiểu
            và khả năng dùng bằng bàn phím.
          </p>
          <p><a href="#nen-tang">Quay lại nhóm Nền tảng</a></p>
        </article>

        <article id="bai-bang" aria-labelledby="ten-bang">
          <h3 id="ten-bang">Bảng dữ liệu đúng ngữ nghĩa</h3>
          <p>
            Bảng dữ liệu nên có caption, tiêu đề cột và hàng
            bằng th với scope phù hợp.
          </p>
          <p><a href="#thuc-hanh">Quay lại nhóm Thực hành</a></p>
        </article>

        <article id="bai-bieu-mau" aria-labelledby="ten-bieu-mau">
          <h3 id="ten-bieu-mau">Biểu mẫu có nhãn rõ ràng</h3>
          <p>
            Gắn label với input, dùng button cho hành động
            và không dựa vào placeholder làm nhãn duy nhất.
          </p>
          <p><a href="#thuc-hanh">Quay lại nhóm Thực hành</a></p>
        </article>
      </section>
    </main>

    <footer class="container">
      <p>Dữ liệu và hình ảnh là ví dụ phục vụ học HTML.</p>
    </footer>
  </body>
</html>
~~~

### 9.1. Đọc cấu trúc của ví dụ

Thứ tự tài liệu là `header` có điều hướng → `main` có `h1` → nhóm **Nền tảng** → nhóm **Thực hành** → **Nội dung chi tiết** → `footer`. Trong mỗi nhóm, `ul` chứa hai `li`; mỗi `li` chứa một `article` riêng biệt. Các link danh mục nằm trên ảnh và heading, còn mô tả là đoạn `p` không phụ thuộc vào link.

Các ảnh trong link được đặt `alt=""` vì chỉ minh họa chung, trong khi **tên tài nguyên đã là văn bản link**. Đây là một lựa chọn alt theo ngữ cảnh; nếu thay ảnh bằng một sơ đồ thực sự cung cấp dữ liệu, bạn phải xét lại alt và nội dung giải thích đi kèm.

Ví dụ **không có JavaScript**, nên không có nguy cơ một bộ lọc không tải làm mất danh sách. Dù hình 404, mọi đích `#bai-...` vẫn có thật và người dùng bàn phím vẫn mở được các link.

### 9.2. Giải thích lựa chọn kích thước ảnh

Bố cục có một cột dưới 42rem, hai cột từ 42rem và ba cột từ 64rem. Giá trị `sizes` là ước lượng gần đúng độ rộng ảnh ở từng mức: `92vw`, `46vw` và `360px`. Khung tối đa 72rem và khoảng gap làm độ rộng thực tế không hoàn toàn trùng các con số này, nên hãy **xác minh bằng kích thước kết xuất và Network**, rồi chỉnh `sizes` nếu cần tối ưu hơn.

Các ảnh được khai báo cùng tỉ lệ 480:270 = 16:9. Tệp ứng viên 960×540 sẽ có cùng tỉ lệ; vì thế khi trình duyệt đổi nguồn, hình không đột ngột đổi tỉ lệ. Ảnh đầu tiên không dùng lazy loading, còn các ảnh tiếp theo có `loading="lazy"` để minh họa cách ưu tiên tải theo vị trí. Trình duyệt được quyền tải một số ảnh sớm hơn dự kiến; lazy loading không phải điều kiện tuyệt đối.

### 9.3. Những phần vẫn dùng được khi tài nguyên hỏng

- **Ảnh không tải:** link có heading và mô tả. Ảnh mang `alt=""` không làm mất tên link vì tên nằm trong `h3`.
- **CSS không tải:** danh sách trở lại dạng xếp dọc; vai trò `ul`/`li`, heading và link vẫn còn.
- **JavaScript bị tắt:** không có chức năng nào của ví dụ phụ thuộc script.
- **Mất mạng:** văn bản, CSS nội tuyến và link `#id` vẫn hoạt động trong tệp đã lưu; ảnh ngoài tệp HTML phải được đóng gói nếu muốn hiện offline.
- **Viewport hẹp:** lưới về một cột; ảnh co theo vùng chứa và mô tả được xuống dòng.
- **Trình duyệt không hỗ trợ một quy tắc CSS hiện đại:** vẫn có HTML dạng danh sách và link; cần kiểm tra mức hỗ trợ theo danh sách trình duyệt mục tiêu.

Không nên viết “trang offline đầy đủ” chỉ vì các link nội bộ hoạt động nếu các ảnh chưa được lưu. Hãy phân biệt **nội dung cốt lõi đọc được offline** và **mọi tài nguyên hình đều có sẵn offline**.

## 10. Chuẩn bị bộ ảnh để kiểm tra responsive thực sự

Các đường dẫn sau được đặt **tương đối với `index.html`**, không có dấu `/` đầu đường dẫn:

| Nội dung | Tệp nhỏ (480 × 270) | Tệp lớn (960 × 540) |
| --- | --- | --- |
| Cấu trúc tài liệu | `images/cau-truc-480.jpg` | `images/cau-truc-960.jpg` |
| Liên kết | `images/lien-ket-480.jpg` | `images/lien-ket-960.jpg` |
| Bảng dữ liệu | `images/bang-480.jpg` | `images/bang-960.jpg` |
| Biểu mẫu | `images/bieu-mau-480.jpg` | `images/bieu-mau-960.jpg` |

Để xem ảnh thật trong ví dụ:

1. Tạo thư mục `images` **cạnh `index.html`** trong dự án thực hành.
2. Chọn bốn hình minh họa phù hợp nội dung, có quyền sử dụng rõ ràng; không lấy ảnh có watermark và không sử dụng dữ liệu cá nhân trái phép.
3. Xuất mỗi hình thành hai bản cùng bố cục, độ rộng 480 và 960 pixel; với tỉ lệ 16:9, độ cao tương ứng là 270 và 540 pixel.
4. Đặt **tên chính xác** như bảng, giữ chữ thường và dấu gạch nối để tránh sai đường dẫn trên máy chủ phân biệt hoa/thường.
5. Tối ưu dung lượng hợp lý; không tạo một file “480w” nhưng thực tế rộng 1200 pixel.
6. Mở Developer Tools → Network, lọc **Img**, quan sát URL được chọn, trạng thái HTTP, dung lượng và thời gian tải trên các viewport.
7. Tại mỗi kích thước, dùng Console kiểm tra `img.currentSrc` và kích thước ảnh được trình bày. Nhớ rằng cache có thể che việc tải lại nên có thể cần reload/disable cache khi kiểm tra.

Ví dụ cấu trúc tệp của **dự án do người học tự tạo**:

~~~text
danh-muc-html/
  index.html
  images/
    cau-truc-480.jpg
    cau-truc-960.jpg
    lien-ket-480.jpg
    lien-ket-960.jpg
    bang-480.jpg
    bang-960.jpg
    bieu-mau-480.jpg
    bieu-mau-960.jpg
~~~

Đây là **cấu trúc minh họa**, không phải lời xác nhận rằng các ảnh đã tồn tại. Nếu chưa có ảnh, hãy vẫn thực hành nội dung và link để quan sát hành vi khi thiếu tài nguyên.

### 10.1. Kiểm tra cách trình duyệt chọn ảnh

~~~js
const duLieuAnh = [...document.querySelectorAll(".anh-the")].map(
  (img) => ({
    src: img.getAttribute("src"),
    currentSrc: img.currentSrc,
    width: Math.round(img.getBoundingClientRect().width),
    naturalWidth: img.naturalWidth,
    complete: img.complete
  })
);

console.table(duLieuAnh);
~~~

`complete` bằng `true` **không đủ để kết luận ảnh tải thành công**: phần tử ảnh đã kết thúc quá trình tải dù thất bại cũng có thể được báo hoàn tất. Khi cần kiểm tra ảnh lỗi, xem `naturalWidth` (thường bằng 0 với ảnh lỗi), Network và nội dung trả về. Không sử dụng riêng một cờ để kết luận toàn bộ nguyên nhân lỗi.

### 10.2. Nên chọn tỉ lệ ảnh nào?

- Thumbnail thẻ có thể theo 16:9, 4:3 hoặc hình vuông, miễn nhóm ảnh có nhịp bố cục nhất quán và không làm mất thông tin.
- Nếu ảnh chứa chữ hoặc sơ đồ, tránh cắt làm mất nhãn; cân nhắc giữ nguyên toàn bộ hình với khoảng trống thay vì `object-fit: cover`.
- Với ảnh người, cân nhắc cắt ảnh ở các phiên bản sao cho chủ thể không bị mất khi hiển thị hẹp; đây là nơi `picture` cho art direction có thể hữu ích.
- Kích thước ảnh phải được xác minh trên màn hình DPR cao và kết nối chậm: ảnh quá nhỏ thì mờ, quá lớn thì tốn dữ liệu.

## 11. Quy trình kiểm thử toàn bộ trang danh mục

### 11.1. Bắt đầu bằng kiểm tra HTML trước khi nhìn CSS

1. Kiểm tra `lang="vi"`, `title`, `meta charset` và `meta viewport`.
2. Kiểm tra có **một heading chính `h1`** và cấp `h2`/`h3` hợp lý theo nhóm và thẻ.
3. Mỗi nhóm có `section` và tên; mỗi danh sách có `ul`/`li` đầy đủ; không có `li` đứng ngoài danh sách.
4. Các link `#id` có đích tồn tại duy nhất; không lồng `a`.
5. Mỗi ảnh có `alt` phù hợp vai trò; không nhét thông tin thiết yếu chỉ vào thumbnail.
6. Kiểm tra nội dung mô tả vẫn có nghĩa nếu xóa mọi hình khỏi trang.

Khi cấu trúc đúng, mới dùng CSS để tổ chức lưới. Đừng sửa lỗi lồng thẻ bằng cách đặt `display` tùy tiện để trông “đúng”.

### 11.2. Ma trận kiểm thử viewport và tương tác

| Tình huống | Điều cần quan sát |
| --- | --- |
| 320–375 CSS px | Một cột, link và heading không bị cắt, không cuộn ngang toàn trang. |
| Khoảng 42rem | Chuyển một → hai cột; thử ngay dưới và ngay trên breakpoint. |
| Khoảng 64rem | Chuyển hai → ba cột; thứ tự các mục vẫn đúng. |
| 1280 CSS px trở lên | Khung có chiều rộng tối đa, độ dài dòng và khoảng trống hợp lý. |
| Zoom 200%/400% | Thẻ co/xuống hàng, tên link và mô tả đọc được, focus không bị che. |
| Chỉ bàn phím | Skip link, nav và các link thẻ nhận focus theo thứ tự logic. |
| Thiết bị cảm ứng | Link bấm được, không phụ thuộc hover, vùng bấm đủ dễ thao tác. |
| Mạng chậm | Chữ chính có sẵn, ảnh không đẩy bố cục quá mức nhờ width/height. |
| Chặn ảnh bằng Network | Tên/link/mô tả vẫn đủ dùng. |
| Tắt CSS và JavaScript | Danh sách và liên kết vẫn hoạt động như tài liệu HTML. |
| Mở từ file cục bộ | Các link `#id` hoạt động; ảnh chỉ hiện khi tệp bên cạnh tồn tại. |

Viewport là **độ rộng theo CSS pixel**, không phải số pixel vật lý của màn hình. Chế độ mô phỏng thiết bị trong DevTools hữu ích để kiểm tra nhanh nhưng **không thay thế kiểm thử trên trình duyệt và thiết bị thật** khi sản phẩm cần hỗ trợ chúng.

### 11.3. Phân biệt lỗi URL với lỗi responsive

Nếu ảnh không hiện trên một điện thoại DPR cao nhưng hiện trên laptop:

1. Mở **Network** và xem URL hình đang được yêu cầu.
2. Kiểm tra file có tồn tại, tên có đúng chữ hoa/thường, HTTP status có 404/403 không.
3. Kiểm tra `srcset` có khai báo đúng chiều rộng và `sizes` có phản ánh kích thước hiển thị không.
4. Dùng `currentSrc` và `naturalWidth` để đối chiếu với nguồn thực tế.
5. Tạm dùng cùng một URL hợp lệ để xem lỗi có biến mất không.
6. Sau khi sửa đường dẫn, tải lại và thử cả ảnh 480 lẫn 960 pixel.

Không nên chỉ bỏ `srcset` để “sửa responsive” khi vấn đề thực chất là một file `-960.jpg` chưa được triển khai.

### 11.4. Kiểm tra link khi xuất bản sang nhiều trang

Trong bài mẫu, mọi link `#id` đều có đích thật nên không phụ thuộc server. Khi chuyển sang site có các file riêng:

- Đường dẫn tương đối phải được xác minh từ từng vị trí tệp/route.
- Trang đích phải có `title`, heading `h1`, liên kết quay về danh mục và nội dung phù hợp.
- Nếu trang sử dụng router phía client, phải kiểm tra mở link trực tiếp và reload URL khi JavaScript tắt hoặc lỗi.
- Tránh xây link bằng `onclick` trong khi không có `href` thật.
- Nếu danh sách có phân trang, người dùng cần biết mình đang xem trang nào và có đường đến các trang khác.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây vấn đề? | Cách sửa |
| --- | --- | --- |
| Dựng toàn bộ danh mục bằng `div` và bỏ cấu trúc danh sách. | Mất thông tin tập hợp/thứ tự và khó duy trì. | Dùng `ul`/`li` hoặc `ol` khi thứ tự có nghĩa. |
| Dùng `ol` cho danh mục không có xếp hạng. | Ngụ ý thứ tự quan trọng dù không có. | Chọn `ul`. |
| Đặt các thẻ `h1` ở mỗi card. | Phân cấp heading trở nên khó điều hướng. | Một `h1` trang, `h2` nhóm, `h3` tài nguyên. |
| Lồng link ảnh trong link tên bài. | Cú pháp `a` lồng nhau không hợp lệ. | Một link bọc cả ảnh và tên hoặc một link ở heading. |
| Tất cả link có tên “Chi tiết”. | Khó phân biệt khi duyệt danh sách liên kết. | Link mang tên tài nguyên hoặc nhãn mô tả đầy đủ. |
| Dùng `href="#"` với sự kiện click giả. | Không có đích khi mở tab mới hoặc JS tắt. | Dùng URL/`#id` thật. |
| Dùng `alt="ảnh"` cho mọi thumbnail. | Thiếu ý nghĩa, có thể lặp tên link. | Quyết định alt theo vai trò: trang trí `alt=""`, nội dung có mô tả. |
| Bỏ `alt` hoàn toàn vì ảnh chỉ trang trí. | Không công bố rõ vai trò; có thể bị công nghệ hỗ trợ đọc tên file. | Dùng `alt=""` cho ảnh trang trí. |
| Ghi 960w nhưng tệp thật chỉ rộng 480 px. | Trình duyệt chọn nguồn dựa trên thông tin sai. | Khai báo đúng chiều rộng thực của file. |
| Dùng `srcset` nhưng không khai báo `sizes` cho ảnh linh hoạt. | Trình duyệt có thể giả định slot không đúng nhu cầu, tải ảnh dư. | Dùng `sizes` phù hợp CSS grid. |
| Trộn `480w` và `2x` trong một `srcset`. | Cú pháp ứng viên gây hiểu nhầm và có thể không hợp lệ. | Chọn một loại descriptor cho danh sách. |
| Giả định `srcset` sẽ tự retry ảnh lỗi 404. | Lựa chọn nguồn không phải cơ chế phục hồi mạng. | Cung cấp đầy đủ URL và kiểm tra Network. |
| Dùng ảnh 960×540 nhưng đặt `width="480" height="480"`. | Tỉ lệ khai báo không phù hợp, bố cục có thể đổi đột ngột. | Giữ tỉ lệ khai báo đúng và ảnh cùng tỉ lệ. |
| Dùng `loading="lazy"` cho mọi ảnh đầu trang. | Có thể làm chậm hiển thị nội dung nổi bật. | Chọn theo vị trí/thử nghiệm; không máy móc. |
| Đảo các mục bằng CSS `order` để “vừa trang”. | DOM/focus/đọc không còn cùng thứ tự trình bày. | Giữ thứ tự HTML, chỉ thay số cột. |
| Ẩn tràn bằng `overflow-x:hidden` trên body. | Có thể che nội dung và link ngoài viewport. | Sửa phần tử gây tràn, giới hạn kích thước hợp lý. |
| Chỉ hiển thị tên mục khi hover lên ảnh. | Thiết bị cảm ứng và bàn phím khó dùng. | Luôn có tên/link nhìn thấy và focus rõ. |
| Có ảnh nhưng không có chữ mô tả hoặc heading. | Khi ảnh lỗi, thẻ trở thành ô trống. | Giữ tên, mô tả và đường dẫn trong HTML. |
| Viết các link đến file chưa tạo rồi coi là hoàn chỉnh. | Người dùng gặp 404 hoặc file không tồn tại. | Tạo đích thật hoặc dùng link `#id` trong bản demo. |
| Chỉ thử một viewport và một trình duyệt. | Lỗi DPR, breakpoint, font hoặc cảm ứng có thể bị bỏ sót. | Kiểm tra ma trận viewport/thiết bị mục tiêu. |

## 13. Bài tập thực hành

### Bài A — Sửa cấu trúc danh mục thiếu ngữ nghĩa

Cho mã:

~~~html
<div class="cards">
  <div class="card">
    <div class="title">Cấu trúc HTML</div>
    <img src="images/cau-truc.jpg">
    <div onclick="openLesson()">Xem thêm</div>
  </div>
  <div class="card">
    <div class="title">Biểu mẫu</div>
    <img src="images/bieu-mau.jpg">
    <div onclick="openLesson()">Xem thêm</div>
  </div>
</div>
~~~

Yêu cầu:

1. Chuyển các thẻ thành một `ul` gồm hai `li`, mỗi mục có heading và `article` nếu phù hợp.
2. Thay `div onclick` bằng link thật tới hai `id` được tạo trong cùng trang.
3. Viết `alt` phù hợp nếu ảnh chỉ có tính minh họa cho tiêu đề.
4. Giải thích thứ tự Tab khi không có JavaScript.
5. Nêu vì sao việc thêm CSS Grid không làm mất tính chất danh sách của HTML.

### Bài B — Hoàn thiện srcset và sizes

Bạn có hai ảnh cùng nội dung: `images/mau-400.jpg` có kích thước 400×225; `images/mau-800.jpg` có kích thước 800×450. Thẻ rộng khoảng **90vw** trên màn hình hẹp, **45vw** khi có hai cột từ `min-width: 42rem` và **320px** trên desktop từ `min-width: 64rem`.

Hãy:

1. Viết `img` có `src`, `srcset` bằng `w`, `sizes` tương ứng, `width`/`height` đúng tỉ lệ.
2. Chọn `alt` cho trường hợp ảnh truyền đạt sơ đồ ba vùng trang mà văn bản bên cạnh không mô tả được.
3. Dự đoán tại sao hai thiết bị cùng viewport nhưng DPR khác nhau có thể chọn file khác.
4. Giải thích chuyện gì xảy ra nếu tệp 800w trả 404.
5. Chọn CSS giúp ảnh co theo thẻ, không méo.

### Bài C — Phân biệt thumbnail trang trí và ảnh thông tin

Trong danh mục có hai trường hợp:

- Thẻ “Liên kết” có một ảnh minh họa dấu xích, nội dung ảnh không cung cấp thêm dữ liệu.
- Thẻ “Sơ đồ điều hướng” có ảnh thể hiện **Trang chủ → Bài học → Bài tập/Tài liệu**, còn tiêu đề chỉ nói “Sơ đồ điều hướng”.

Hãy viết `alt` cho hai ảnh và giải thích. Nếu người dùng không tải được ảnh sơ đồ, trang cần thêm phần HTML nào để vẫn hiểu các nhánh?

### Bài D — Kiểm thử ví dụ hoàn chỉnh

Dùng `index.html` ở mục 9:

1. Tìm tất cả `ul.danh-sach-the`, đếm các `li` và xác nhận chúng thuộc hai `section`.
2. Dùng Tab tới card thứ ba, mở link và xem đích `#bai-bang` có thật không.
3. Thử 320, 768 và 1280 CSS px. Ghi số cột và kiểm tra không cuộn ngang toàn trang.
4. Chuẩn bị các ảnh trong mục 10, xem Network và `currentSrc` ở viewport hẹp/rộng; so sánh request.
5. Chặn một URL `-960.jpg`, ghi lại link và mô tả của card tương ứng còn dùng được không.
6. Tắt JavaScript rồi tải lại; điều hướng trong trang có thay đổi không?
7. Tắt CSS rồi tải lại; phân cấp heading và thứ tự list còn hợp lý không?
8. Zoom 200%/400% và thử với bàn phím/cảm ứng nếu có thiết bị phù hợp.

### Bài E — Mở rộng danh mục lên nhiều trang

Một website có **18 tài nguyên**, chia ba nhóm: Nền tảng (7), Nội dung (6), Thực hành (5). Mỗi tài nguyên cần ảnh responsive, tên, mô tả và URL bài riêng.

Hãy đề xuất:

1. Cấu trúc heading, `section` và `ul`/`li` cho ba nhóm.
2. Cách đặt tên đường dẫn tài nguyên ảnh 480w/960w và bảo đảm mỗi URL đúng.
3. Cách kiểm tra link khi trang danh mục chuyển từ `#id` sang tệp/route riêng.
4. Tiêu chí để dùng phân trang hoặc bộ lọc và phương án khi JavaScript tắt.
5. Một ma trận kiểm thử kết hợp mobile, tablet, desktop, DPR và ảnh lỗi.
6. Cách ghi trạng thái “chưa có ảnh” mà không xóa tên hoặc liên kết tài nguyên.

### Gợi ý tự đối chiếu

**Bài A — Một cách cấu trúc:**

~~~html
<main>
  <h1>Danh mục bài học</h1>
  <ul>
    <li>
      <article>
        <h2><a href="#cau-truc">Cấu trúc HTML</a></h2>
        <img src="images/cau-truc.jpg" alt="">
      </article>
    </li>
    <li>
      <article>
        <h2><a href="#bieu-mau">Biểu mẫu</a></h2>
        <img src="images/bieu-mau.jpg" alt="">
      </article>
    </li>
  </ul>

  <section id="cau-truc">
    <h2>Cấu trúc HTML</h2>
    <p>Nội dung về các thành phần chính của tài liệu.</p>
  </section>
  <section id="bieu-mau">
    <h2>Biểu mẫu</h2>
    <p>Nội dung về label, input và button.</p>
  </section>
</main>
~~~

Hai link là phần tử tương tác thực, truy cập được bằng Tab. Các ảnh có `alt=""` vì chỉ minh họa chung; nếu ảnh mang thông tin không được diễn đạt, alt phải viết lại. Với nhiều nhóm, heading cấp ba trong card là phù hợp khi dưới `h2` của nhóm.

**Bài B — Một lời giải:**

~~~html
<img
  src="images/mau-400.jpg"
  srcset="images/mau-400.jpg 400w, images/mau-800.jpg 800w"
  sizes="(min-width: 64rem) 320px, (min-width: 42rem) 45vw, 90vw"
  alt="Sơ đồ lần lượt có header ở trên, main ở giữa và footer ở cuối"
  width="400"
  height="225"
  class="anh-the"
>
~~~

~~~css
.anh-the {
  display: block;
  width: 100%;
  height: auto;
}
~~~

DPR, zoom và thuật toán chọn nguồn có thể khiến cùng viewport dùng ảnh khác nhau. `srcset` không cam kết tải lại bản 400w sau khi URL 800w trả 404.

**Bài C:** Ảnh dấu xích chỉ lặp ý của thẻ “Liên kết” có thể dùng `alt=""`. Ảnh sơ đồ điều hướng cần mô tả các nhánh: `alt="Trang chủ dẫn đến Bài học; từ Bài học đi tới Bài tập và Tài liệu"`. Nếu sơ đồ phức tạp, thêm danh sách HTML lồng nhau hoặc đoạn giải thích để người không xem ảnh vẫn hiểu cấu trúc.

**Bài D:** Mỗi nhóm có hai `li`, tổng bốn card. Các link `#bai-cau-truc`, `#bai-lien-ket`, `#bai-bang` và `#bai-bieu-mau` đều trỏ đến các `article` có `id` tương ứng. 320px là một cột; 768 CSS px thường là hai cột; 1280 CSS px thường là ba cột với breakpoint của mẫu. Khi chặn ảnh, chữ và link vẫn còn. Tắt CSS/JavaScript không làm mất cấu trúc HTML. `currentSrc` cần được kiểm tra sau khi ảnh đủ điều kiện tải.

**Bài E:** Dùng một `h1` cho trang, ba `section` có `h2`, mỗi `ul` chứa lần lượt 7/6/5 `li`. Mỗi thẻ có link riêng với tên rõ, bản ảnh 480/960 cùng tỉ lệ và alt theo vai trò. Khi có route riêng, thử mở trực tiếp và reload URL, không chỉ điều hướng từ trang chủ. Nếu có phân trang hoặc lọc JS, cung cấp link/trang kết quả hoặc biểu mẫu `GET` thật để không khóa nội dung khi script tắt. Kiểm tra viewport hẹp/rộng, DPR, keyboard focus, ảnh 404 và trường hợp thiếu hình; tên và mô tả vẫn tồn tại trong HTML.

## 14. Checklist nghiệm thu trang danh mục

### Cấu trúc và nội dung

- [ ] Có `lang`, `title`, `meta viewport` và heading `h1` diễn đạt đúng chủ đề trang.
- [ ] Có nhóm danh mục rõ ràng; mỗi nhóm có heading và `ul`/`li` đúng ngữ nghĩa.
- [ ] Thứ tự DOM hợp lý khi CSS bị tắt, không đảo mục bằng `order` chỉ để bố cục đẹp.
- [ ] Mỗi thẻ có tên tài nguyên và mô tả bằng chữ trong HTML, không phụ thuộc ảnh.
- [ ] Không lồng link vào link; mọi `href` có đích thật hoặc URL đã triển khai.
- [ ] Tên link phân biệt được khi duyệt riêng bằng công nghệ hỗ trợ.
- [ ] Điều hướng nhóm, skip link và các liên kết chi tiết dùng được bằng bàn phím.

### Ảnh và hiệu năng

- [ ] `alt` được chọn theo ngữ cảnh; ảnh trang trí có `alt=""`, ảnh thông tin có mô tả phù hợp.
- [ ] `width`/`height` đúng tỉ lệ, các biến thể cùng nội dung và cùng tỉ lệ nếu dùng `srcset`.
- [ ] Các descriptor `480w`, `960w` khớp kích thước file thực.
- [ ] `sizes` phản ánh tương đối đúng slot trong lưới ở các breakpoint.
- [ ] URL trong `src` và `srcset` đều tồn tại; không giả định trình duyệt sẽ thử lại nguồn khác sau 404.
- [ ] `loading="lazy"` chỉ dùng ở vị trí phù hợp; ảnh đầu trang được cân nhắc riêng.
- [ ] Mọi thumbnail được kiểm tra bằng Network và `currentSrc` trong các viewport/DPR mục tiêu.

### Khả năng sử dụng và chịu lỗi

- [ ] Lưới hiển thị một cột ở viewport hẹp và mở rộng khi có đủ không gian; không cắt tên/link.
- [ ] Có trạng thái focus rõ và mục tiêu chạm đủ dễ thao tác; không phụ thuộc hover.
- [ ] Không có cuộn ngang toàn trang ngoài ý muốn ở viewport hẹp hoặc zoom lớn.
- [ ] Khi ảnh lỗi hoặc đang tải, tên và mô tả vẫn đọc được và bố cục không mất ổn định nghiêm trọng.
- [ ] Khi CSS không tải, nội dung danh sách còn đúng thứ tự.
- [ ] Khi JavaScript bị tắt, vẫn có cách duyệt và mở tài nguyên thiết yếu.
- [ ] Khi không có mạng, các tài nguyên được cam kết offline thực sự được đóng gói.
- [ ] Đã thử tối thiểu một trình duyệt mobile và một trình duyệt desktop phù hợp mục tiêu, ghi rõ phạm vi thử.

**Ghi nhớ:** trang danh mục bền vững bắt đầu bằng **danh sách có nghĩa và liên kết có đích thật**. Ảnh `srcset`/`sizes` giúp tải đúng kích thước, CSS Grid giúp thay đổi số cột nhưng không thay thế ngữ nghĩa HTML. Khi tên, mô tả và đường dẫn luôn là nội dung HTML độc lập với ảnh và script, người đọc vẫn sử dụng được trang trên nhiều thiết bị và cả khi một phần tài nguyên tải thất bại.
