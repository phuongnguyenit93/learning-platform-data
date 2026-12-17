# Viết văn bản thay thế theo thông tin cần truyền trong ngữ cảnh

Khi một hình ảnh không tải được, người dùng vẫn cần biết hình ảnh ấy **đóng góp điều gì cho nội dung hoặc chức năng của trang**. Người sử dụng trình đọc màn hình cũng có thể tiếp nhận hình qua **văn bản thay thế** (*alternative text*, thường gọi là *alt text*) thay vì nhìn trực tiếp. Trong HTML, thuộc tính `alt` trên phần tử `<img>` là cơ chế cơ bản để cung cấp thông tin này.

Điểm khó nhất không phải cú pháp `alt="..."`, mà là **chọn thông tin phù hợp với ngữ cảnh**: cùng một tấm ảnh có thể cần mô tả chi tiết trên trang hướng dẫn, mô tả mục đích điều hướng khi nằm trong liên kết, hoặc `alt=""` nếu chỉ là trang trí và nội dung ấy đã được truyền đạt ở nơi khác.

Bài này thuộc chương **Hình ảnh** của module **WEB_HTML**. Mục tiêu là xây dựng HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách trình duyệt phân tích trang thành DOM và tải tài nguyên. Văn bản thay thế tốt là một phần của thiết kế bền vững: nội dung chính vẫn có ý nghĩa khi hình, CSS hoặc JavaScript tải chậm hay gặp lỗi.

Sau khi học, bạn có thể:

- Giải thích sự khác nhau giữa `alt="mô tả"`, `alt=""` và việc thiếu thuộc tính `alt`.
- Quyết định hình ảnh nào mang thông tin, hình nào là trang trí, hình nào thực hiện chức năng.
- Viết `alt` truyền đạt **ý nghĩa của hình trong trang**, không chỉ kể ra mọi vật thể thấy được.
- Xử lý logo, ảnh trong liên kết, biểu tượng, ảnh chứa chữ, ảnh chụp màn hình, biểu đồ và sơ đồ phức tạp.
- Kết hợp `alt` với `figure`, `figcaption`, bảng dữ liệu hoặc mô tả dài mà không lặp thông tin vô ích.
- Kiểm thử văn bản thay thế bằng DOM, công nghệ hỗ trợ và tình huống ảnh tải lỗi.

## 1. `alt` là văn bản thay thế cho thông tin hoặc chức năng của ảnh

Một ảnh thông thường trong HTML:

~~~html
<img
  src="/images/cay-dom.png"
  alt="Sơ đồ cây DOM gồm html, head và body"
  width="640"
  height="360">
~~~

| Thành phần | Vai trò |
| --- | --- |
| `<img>` | Đưa tài nguyên hình ảnh vào nội dung tài liệu. Đây là phần tử rỗng (*void element*), không có thẻ đóng `</img>`. |
| `src` | Đường dẫn đến hình mà trình duyệt có thể tải. |
| `alt` | Văn bản thay thế thể hiện nội dung hoặc chức năng liên quan của hình trong ngữ cảnh. |
| `width`, `height` | Khai báo kích thước hiển thị nội tại theo đơn vị pixel CSS, hỗ trợ trình duyệt tính tỷ lệ khung hình và dành chỗ trước khi ảnh tải. |

`alt` không phải chú thích ảnh luôn hiện bên dưới hình, cũng không phải tooltip khi rê chuột. Trong những môi trường có hỗ trợ, trình đọc màn hình có thể dùng `alt` làm tên hoặc thông tin mô tả của ảnh. Khi tệp ảnh không tải được, một số trình duyệt có thể hiển thị văn bản `alt` thay cho ảnh, nhưng **không nên dựa vào cách hiển thị giống hệt trên mọi trình duyệt**.

### Ba trường hợp phải phân biệt

~~~html
<!-- 1. Ảnh mang thông tin: alt có nghĩa -->
<img src="/images/cay-dom.png"
     alt="Cây DOM có phần tử html chứa head và body">

<!-- 2. Ảnh chỉ trang trí: alt hiện diện nhưng rỗng -->
<img src="/images/duong-vien.svg" alt="">

<!-- 3. Thiếu alt: không nên dùng như cách đánh dấu ảnh trang trí -->
<img src="/images/duong-vien.svg">
~~~

- **`alt="..."`:** người viết chủ động cung cấp nội dung thay thế có nghĩa.
- **`alt=""`:** người viết chủ động cho biết hình **không đóng góp thông tin cần được đọc riêng** trong ngữ cảnh hiện tại; công nghệ hỗ trợ thường bỏ qua ảnh trang trí này.
- **Không có `alt`:** không thể hiện rõ chủ đích rằng ảnh là trang trí. Công nghệ hỗ trợ có thể thông báo một ảnh không có tên hoặc cố suy ra tên từ tệp/URL, tạo trải nghiệm khó hiểu. Đối với nội dung do bạn tạo, hãy chủ động cung cấp `alt` phù hợp.

**Quy tắc nhớ:** `alt=""` **không đồng nghĩa** “ảnh chưa có mô tả, để trống tạm”. Nếu hình chứa thông tin quan trọng, việc để `alt` rỗng khiến thông tin đó không được truyền bằng văn bản thay thế.

## 2. Viết theo mục đích của hình, không chỉ theo những gì nhìn thấy

Trước khi viết `alt`, hãy tự hỏi: **“Nếu không nhìn thấy hình này, người đọc cần biết điều gì để hiểu trang hoặc thực hiện nhiệm vụ?”**

Ví dụ cùng một hình chụp người đứng bên bảng trình bày về HTML có thể xuất hiện trong ba ngữ cảnh:

| Ngữ cảnh | Thông tin cần truyền | `alt` gợi ý |
| --- | --- | --- |
| Bản tin về buổi học | Hoạt động diễn ra trong sự kiện. | “Giảng viên trình bày sơ đồ DOM trước lớp học.” |
| Hướng dẫn nhận diện khu vực trên ảnh | Vị trí hoặc thành phần cần tìm. | “Trên bảng, khối head nằm bên trái khối body.” nếu hình thực sự thể hiện bố cục ấy. |
| Ảnh nền trang trí bên cạnh đoạn giới thiệu đã đủ nội dung | Không có thông tin mới. | `alt=""` |

Không có một chuỗi `alt` đúng cho **mọi chỗ** dùng cùng tấm ảnh. Tên người, thời gian, địa điểm, chữ trên bảng hay vị trí của vật thể chỉ nên đưa vào khi **đã xác minh và cần thiết cho mục tiêu của phần nội dung**.

### Quy trình quyết định nhanh

1. **Ảnh có thực hiện hành động hoặc là nội dung duy nhất của liên kết/nút không?** Nếu có, văn bản thay thế phải diễn đạt **đích đến hoặc hành động**.
2. **Ảnh có cung cấp thông tin mà nội dung xung quanh chưa truyền đạt đủ không?** Nếu có, mô tả phần thông tin cần thiết ấy.
3. **Ảnh có chứa dữ liệu phức tạp, quy trình hoặc chữ quan trọng không?** Nếu có, cung cấp `alt` tóm tắt và thêm phần trình bày dữ liệu/diễn giải bằng HTML nếu cần.
4. **Ảnh chỉ trang trí hoặc hoàn toàn lặp lại thông tin đã có trong văn bản bên cạnh không?** Nếu có, cân nhắc `alt=""`.
5. **Nếu xóa ảnh, người đọc có bị mất thông tin hoặc không biết bấm vào đâu không?** Nếu có, đừng dùng `alt=""` mà không cung cấp phương án thay thế thích hợp.

Đây là cách tiếp cận gần với nguyên tắc **nội dung phi văn bản cần có phương án thay thế có cùng mục đích** của WCAG 1.1.1 (*Non-text Content*). Đáp án phụ thuộc chức năng thực tế của hình, không chỉ là kết quả nhận diện đối tượng tự động.

## 3. Ảnh mang thông tin: mô tả phần có giá trị cho bài viết

Giả sử trong bài hướng dẫn lắp một bộ dụng cụ, hình cho thấy **cáp USB-C cắm vào cổng bên phải thiết bị**. Văn bản sau đây quá chung chung:

~~~html
<img src="/images/ket-noi-cap.jpg" alt="Một thiết bị">
~~~

Mô tả hữu ích hơn trong bài hướng dẫn:

~~~html
<img
  src="/images/ket-noi-cap.jpg"
  alt="Cáp USB-C được cắm vào cổng bên phải thiết bị"
  width="800"
  height="500">
~~~

`alt` thứ hai truyền đạt **vị trí và thao tác** mà người học phải nhận biết. Nếu ảnh chỉ cho thấy người đang cầm cáp mà chưa cắm vào cổng, mô tả “được cắm” sẽ **sai**; người viết phải kiểm tra ảnh thật.

### Tránh những mô tả chung chung

| Mô tả kém hữu ích | Vấn đề | Mô tả tốt hơn trong ngữ cảnh phù hợp |
| --- | --- | --- |
| “Hình ảnh” | Chỉ lặp lại loại phương tiện. | “Ba bước đăng ký: chọn khóa học, điền thông tin, xác nhận.” |
| “Ảnh đẹp” | Không truyền dữ liệu. | “Nhóm học viên đang thực hành HTML trên máy tính.” nếu đó là thông tin cần biết. |
| “anh-01.jpg” | Tên tệp không mô tả mục đích. | “Cửa sổ trình duyệt hiển thị lỗi 404 sau khi mở liên kết.” |
| “Sản phẩm” | Thiếu đặc điểm để nhận biết. | “Sổ tay HTML bìa xanh, có hình biểu tượng thẻ mở và thẻ đóng.” |
| Một đoạn liệt kê hàng chục chi tiết | Gây quá tải khi nghe. | Chỉ giữ những chi tiết phục vụ bài viết; phần dài đặt trong văn bản bên cạnh. |

Không cần mở đầu mọi `alt` bằng “Ảnh chụp của…” hoặc “Hình ảnh cho thấy…”, vì phần tử `img` đã biểu thị đây là hình. Tuy nhiên, nếu **loại hình** là thông tin quan trọng — ví dụ phân biệt “ảnh chụp màn hình” với “sơ đồ nguyên lý” — có thể nêu loại hình trong văn bản thay thế.

### Mức độ chi tiết phụ thuộc nhiệm vụ

Một trang giới thiệu về một khóa học có thể chỉ cần:

~~~html
<img src="/images/lop-hoc.jpg"
     alt="Học viên trao đổi trong buổi thực hành HTML">
~~~

Trang phân tích cách bố trí phòng học có thể cần mô tả khác:

~~~html
<img src="/images/lop-hoc.jpg"
     alt="Bàn học xếp thành ba dãy, lối đi chính ở giữa">
~~~

Cả hai đều có thể hợp lý **nếu chi tiết mô tả đúng ảnh thật** và giúp hiểu đoạn văn đi kèm. Đừng chỉ cố làm `alt` ngắn nhất có thể; hãy làm nó **đủ thông tin cho nhiệm vụ**.

## 4. Ảnh chỉ trang trí: dùng `alt=""` một cách có chủ đích

Ảnh trang trí chỉ tạo nhịp điệu thị giác, không bổ sung thông tin hoặc chức năng cần được truyền đạt. Ví dụ đường phân cách, họa tiết nền, một biểu tượng trang trí bên cạnh đoạn chữ đã rõ nghĩa:

~~~html
<section>
  <h2>Bắt đầu học HTML</h2>
  <img src="/images/hoa-tiet-trang-tri.svg" alt="">
  <p>Học cách viết cấu trúc tài liệu đúng ngữ nghĩa.</p>
</section>
~~~

Trường hợp khác: một biểu tượng ngôi sao chỉ trang trí cho tiêu đề “Khóa học nổi bật”, không mã hóa thêm đánh giá hay trạng thái:

~~~html
<h2>
  <img src="/icons/star.svg" alt="" width="20" height="20">
  Khóa học nổi bật
</h2>
~~~

Nếu ngôi sao **thể hiện điểm đánh giá 5 sao** mà không có văn bản nào khác, nó **không còn là trang trí**. Khi đó cần diễn đạt ý nghĩa, ví dụ bằng chữ “Đánh giá: 5 trên 5 sao” ở nơi phù hợp trong HTML, thay vì để người dùng chỉ nhìn thấy các ngôi sao.

### Dùng CSS cho ảnh nền trang trí

Khi hình chỉ phục vụ bố cục/thẩm mỹ, có thể dùng CSS:

~~~html
<section class="intro">
  <h2>Chào mừng đến với khóa học HTML</h2>
  <p>Bắt đầu từ phần tử, thuộc tính và ngữ nghĩa trang.</p>
</section>
~~~

~~~css
.intro {
  background-image: url("/images/hoa-tiet-nen.svg");
  background-position: center;
  background-size: cover;
}
~~~

Ảnh nền CSS thường không cung cấp văn bản thay thế tương đương `alt`. Do đó **không dùng ảnh nền CSS làm nơi duy nhất chứa chữ, biểu đồ hoặc dữ liệu thiết yếu**. Khi CSS không tải, nội dung chính trong `h2` và `p` vẫn còn.

## 5. Ảnh có chức năng: mô tả đích đến hoặc hành động

Khi ảnh **là nội dung duy nhất của liên kết**, văn bản thay thế nên diễn đạt điều xảy ra khi kích hoạt liên kết, không chỉ mô tả hình dáng của biểu tượng.

~~~html
<!-- Ảnh logo là liên kết về trang chủ -->
<a href="/">
  <img
    src="/images/logo-hoc-web.svg"
    alt="Về trang chủ Học Web"
    width="160"
    height="48">
</a>
~~~

Văn bản “Một hình logo màu xanh” không hữu ích bằng “Về trang chủ Học Web” trong ngữ cảnh này: người dùng cần biết **đích điều hướng**.

Ví dụ với giỏ hàng:

~~~html
<a href="/gio-hang">
  <img src="/icons/cart.svg"
       alt="Xem giỏ hàng"
       width="24" height="24">
</a>
~~~

Nếu biểu tượng giỏ hàng là ảnh duy nhất trong liên kết, `alt=""` có thể khiến liên kết không có tên rõ ràng cho trình đọc màn hình.

### Ảnh đi kèm văn bản trong cùng liên kết

Khi chữ đã mô tả đầy đủ đích, biểu tượng đi kèm có thể là trang trí:

~~~html
<a href="/gio-hang">
  <img src="/icons/cart.svg" alt="" width="24" height="24">
  <span>Xem giỏ hàng</span>
</a>
~~~

Ở đây, tên của liên kết lấy từ chữ “Xem giỏ hàng”; thêm `alt="Xem giỏ hàng"` cho biểu tượng sẽ có nguy cơ làm tên liên kết bị lặp. Nếu ảnh truyền tải một thông tin **khác và cần thiết**, hãy diễn đạt thông tin đó bằng văn bản, không mặc định để rỗng.

### Nút chỉ có ảnh

~~~html
<button type="button" aria-label="Đóng hộp thoại">
  <img src="/icons/close.svg" alt="" width="20" height="20">
</button>
~~~

Trong ví dụ này, nút có tên dễ tiếp cận từ `aria-label`, còn ảnh chỉ là hình minh họa thao tác nên `alt=""`. Nếu thiết kế cho phép, một nút có **chữ nhìn thấy** thường dễ nhận biết hơn:

~~~html
<button type="button">
  <img src="/icons/close.svg" alt="" width="20" height="20">
  Đóng hộp thoại
</button>
~~~

Đây là ví dụ về **đặt tên điều khiển**, không phải lệnh để mọi ảnh trong nút luôn phải có `alt=""`. Quyết định phụ thuộc tên đã có và ý nghĩa mà hình đóng góp.

### `input type="image"`

HTML còn có điều khiển gửi biểu mẫu bằng hình:

~~~html
<form action="/tim-kiem" method="get">
  <label for="keyword">Từ khóa</label>
  <input id="keyword" name="q" type="search">
  <input type="image"
         src="/icons/search.svg"
         alt="Tìm kiếm"
         width="32" height="32">
</form>
~~~

Ở đây `alt` đặt tên cho **nút gửi biểu mẫu dạng ảnh**. Trong đa số giao diện, nút `<button type="submit">Tìm kiếm</button>` với chữ rõ ràng thường đơn giản và dễ duy trì hơn.

## 6. Ảnh chứa chữ: truyền tải chính nội dung chữ cần thiết

Nếu ảnh là banner có chữ “Đăng ký trước ngày 15/9”, mà thời hạn này **không xuất hiện ở đâu khác**, người dùng không xem được hình có thể bỏ lỡ thông tin. Cách tốt nhất thường là **đặt thông báo thành HTML thật**, rồi dùng ảnh minh họa nếu cần:

~~~html
<aside aria-labelledby="registration-heading">
  <h2 id="registration-heading">Thời hạn đăng ký</h2>
  <p>Đăng ký trước ngày 15/9.</p>
  <img src="/images/banner-trang-tri.svg" alt="">
</aside>
~~~

Nếu bắt buộc dùng một ảnh có chữ, `alt` cần truyền đạt **chữ hoặc ý nghĩa quan trọng** đó:

~~~html
<img src="/images/banner-dang-ky.png"
     alt="Đăng ký khóa HTML trước ngày 15/9">
~~~

Ngày 15/9 ở đây chỉ là **thông tin minh họa**. Khi triển khai phải dùng đúng thời hạn thật, và nên ghi đủ năm nếu nội dung có thể bị xem lại sau này.

Đặc biệt cẩn thận với ảnh chứa:

- **Hướng dẫn thao tác:** không bỏ sót bước bắt buộc.
- **Cảnh báo an toàn hoặc thông tin pháp lý:** cần văn bản rõ và đầy đủ bên ngoài ảnh nếu thông tin dài.
- **Nhãn, kích thước, giá hoặc thông số sản phẩm:** bảo đảm văn bản thay thế hoặc nội dung HTML xung quanh có thông tin người mua cần.
- **Chữ trang trí lặp lại** với tiêu đề/đoạn thật trong HTML: có thể dùng `alt=""` nếu ảnh không bổ sung ý nghĩa.

Không nên dùng ảnh của một đoạn văn dài thay cho HTML văn bản thông thường. Văn bản HTML dễ phóng to, chọn, sao chép, tìm kiếm, thay đổi cách trình bày và đọc bằng công nghệ hỗ trợ hơn.

## 7. Biểu đồ, sơ đồ và infographic: `alt` ngắn cộng với dữ liệu đầy đủ

Đối với hình đơn giản, một câu `alt` có thể truyền đạt đủ ý. Với **biểu đồ có nhiều giá trị**, chỉ một câu ngắn thường không thể thay thế mọi dữ liệu. Cách tiếp cận hữu ích:

1. Viết `alt` nêu **loại biểu đồ và kết luận chính**.
2. Trình bày **các giá trị hoặc quan hệ cần thiết** trong nội dung HTML gần biểu đồ, chẳng hạn bảng, danh sách có thứ tự hoặc giải thích dài.
3. Dùng tiêu đề và lời dẫn để người dùng hiểu tại sao biểu đồ xuất hiện.
4. Không viết một chuỗi `alt` dài hàng trăm từ nếu có thể cung cấp mô tả được tổ chức rõ ràng trong HTML.

### Ví dụ biểu đồ có dữ liệu

Giả sử biểu đồ minh họa số bài học đã hoàn thành trong ba tuần: tuần 1 là 4, tuần 2 là 7, tuần 3 là 9.

~~~html
<section aria-labelledby="progress-heading">
  <h2 id="progress-heading">Tiến độ hoàn thành bài học</h2>

  <figure>
    <img src="/images/tien-do-ba-tuan.png"
         alt="Biểu đồ cột: số bài hoàn thành tăng từ 4 ở tuần 1 lên 9 ở tuần 3"
         width="700" height="400">
    <figcaption>Tiến độ hoàn thành trong ba tuần học.</figcaption>
  </figure>

  <table>
    <caption>Số bài học hoàn thành theo tuần</caption>
    <thead>
      <tr>
        <th scope="col">Tuần</th>
        <th scope="col">Số bài hoàn thành</th>
      </tr>
    </thead>
    <tbody>
      <tr><th scope="row">1</th><td>4</td></tr>
      <tr><th scope="row">2</th><td>7</td></tr>
      <tr><th scope="row">3</th><td>9</td></tr>
    </tbody>
  </table>
</section>
~~~

Ở đây:

- `alt` truyền đạt **xu hướng và hai mốc** để người đọc biết điều quan trọng của biểu đồ.
- Bảng HTML cung cấp **giá trị chính xác của từng tuần**, kể cả mốc giữa là 7.
- `figcaption` nêu ngữ cảnh của hình, không lặp nguyên văn mô tả `alt`.
- Không cần nhồi tất cả giá trị cùng các đặc điểm màu sắc/cột/trục vào `alt` khi bảng đã có dữ liệu.

Nếu biểu đồ mã hóa nhiều nhóm bằng **màu**, phải bảo đảm ý nghĩa các nhóm không chỉ tồn tại trong màu sắc: văn bản, ký hiệu hoặc bảng dữ liệu cần mô tả rõ từng nhóm.

### Ví dụ sơ đồ quy trình

~~~html
<figure>
  <img src="/images/quy-trinh-dang-ky.svg"
       alt="Sơ đồ quy trình đăng ký ba bước, từ chọn khóa học đến xác nhận"
       width="760" height="280">
  <figcaption>Quy trình đăng ký khóa học.</figcaption>
</figure>

<ol>
  <li>Chọn khóa học muốn đăng ký.</li>
  <li>Nhập thông tin liên hệ.</li>
  <li>Kiểm tra và xác nhận đăng ký.</li>
</ol>
~~~

Sơ đồ giúp người nhìn thấy các mũi tên và vị trí bước; danh sách `ol` cung cấp **trình tự đầy đủ** bằng HTML. Nếu sơ đồ có nhánh rẽ hay điều kiện quan trọng, mô tả bằng danh sách, bảng hoặc đoạn giải thích **phải bao gồm cả nhánh và điều kiện**, không chỉ ba nhãn bước.

### Infographic dài

Nếu infographic có nhiều mục, biểu đồ và chữ, hãy cân nhắc chia dữ liệu thành các `section` có `h2`/`h3` và nội dung tương ứng. `alt` có thể tóm tắt mục đích, chẳng hạn “Infographic tổng hợp năm nguyên tắc thiết kế biểu mẫu HTML; nội dung chi tiết ở phần dưới”, **miễn là phần dưới thực sự cung cấp thông tin tương đương**. Không biến `alt` thành chỗ duy nhất chứa một bài viết dài.

## 8. Ảnh chụp màn hình trong tài liệu hướng dẫn

Ảnh chụp màn hình thường chứa rất nhiều thứ: thanh địa chỉ, biểu tượng ứng dụng, các nút và chữ nhỏ. Người học không nhất thiết cần nghe mọi chi tiết.

Ví dụ khi chỉ cần cho biết nơi bật một tùy chọn:

~~~html
<h2>Bật bảng Elements trong Developer Tools</h2>
<p>Mở Developer Tools rồi chọn thẻ Elements.</p>
<img
  src="/images/devtools-elements.png"
  alt="Trong Developer Tools, thẻ Elements được chọn ở hàng tab phía trên"
  width="960"
  height="540">
~~~

`alt` xác định **phần quan trọng để thao tác**, không đọc toàn bộ chữ của giao diện. Các bước thao tác cốt lõi vẫn có sẵn trong đoạn văn. Nếu giao diện có thể thay đổi theo phiên bản hoặc trình duyệt, tránh mô tả vị trí quá cứng nhắc khi không còn chính xác.

Khi ảnh chụp màn hình minh họa **thông báo lỗi**, văn bản lỗi có thể là dữ liệu trọng yếu:

~~~html
<p>Trình duyệt có thể báo lỗi khi đường dẫn ảnh không tồn tại.</p>
<img src="/images/loi-khong-tim-thay-anh.png"
     alt="Thông báo: Không tìm thấy tài nguyên được yêu cầu">
~~~

Nội dung trong `alt` phải khớp **chữ thật đang xuất hiện trong ảnh**. Nếu thông báo lỗi dài hoặc cần người học sao chép, nên đưa văn bản lỗi vào đoạn mã hoặc phần văn bản thật để người dùng có thể chọn và sao chép.

## 9. `figure`, `figcaption` và `alt` có nhiệm vụ khác nhau

`<figure>` là vùng nội dung có thể tự hiểu trong ngữ cảnh, thường dùng cho hình minh họa, biểu đồ hoặc ví dụ. `<figcaption>` cung cấp **chú thích hoặc tên của figure**. `alt` cung cấp **phương án thay thế cho nội dung hình**. Chúng thường bổ trợ nhau.

~~~html
<figure>
  <img src="/images/cau-truc-dom.png"
       alt="Phần tử html có hai nhánh head và body; body chứa main"
       width="640" height="360">
  <figcaption>Hình 1. Cấu trúc DOM giản lược của một trang HTML.</figcaption>
</figure>
~~~

Trong ví dụ:

- `figcaption` cho biết đây là **Hình 1** và chủ đề minh họa.
- `alt` truyền đạt **quan hệ giữa các phần tử** được thể hiện bên trong hình.

Không nên đặt hai chuỗi giống hệt nhau trong `alt` và `figcaption` nếu nó khiến người dùng nghe lặp không cần thiết:

~~~html
<!-- Tránh lặp vô ích -->
<figure>
  <img src="/images/dom.png" alt="Sơ đồ cấu trúc DOM của HTML">
  <figcaption>Sơ đồ cấu trúc DOM của HTML</figcaption>
</figure>
~~~

Tuy nhiên, nếu hình chỉ lặp lại một cách trang trí những gì `figcaption` hoặc văn bản liền kề đã truyền tải **đầy đủ**, `alt=""` có thể hợp lý. Trước khi quyết định, cần xem hình có **thông tin bổ sung** nào không. Đừng mặc định rằng “có figcaption thì không cần alt”.

## 10. Ảnh thích ứng, `picture`, `srcset` và tải chậm không đổi yêu cầu `alt`

Để tải kích thước hoặc định dạng hình phù hợp với thiết bị, HTML có `srcset`, `sizes` và `picture`. Những cơ chế này thay đổi **tài nguyên ảnh được chọn**, không thay đổi mục đích của văn bản thay thế.

Ví dụ cùng một ảnh có nhiều kích thước:

~~~html
<img
  src="/images/bieu-do-640.jpg"
  srcset="/images/bieu-do-640.jpg 640w,
          /images/bieu-do-1280.jpg 1280w"
  sizes="(max-width: 640px) 100vw, 640px"
  alt="Số bài học hoàn thành tăng đều qua ba tuần"
  width="640"
  height="360"
  loading="lazy">
~~~

- `src` là đường dẫn dự phòng khi trình duyệt không sử dụng `srcset`.
- `srcset` và `sizes` giúp trình duyệt lựa chọn tài nguyên phù hợp với kích thước hiển thị và điều kiện thiết bị.
- `alt` vẫn là văn bản thay thế cho ý nghĩa của hình, dù tệp 640px hay 1280px được tải.
- `loading="lazy"` gợi ý trì hoãn tải ảnh khi thích hợp, nhưng **không đảm bảo mọi ảnh đều tải theo cùng thời điểm** và không thay thế `alt`.
- `width`/`height` giúp dành trước khoảng trống theo tỷ lệ ảnh; cần khai báo phù hợp với ảnh để tránh bố cục nhảy hoặc méo.

Ví dụ dùng `picture` khi có định dạng khác nhau:

~~~html
<picture>
  <source srcset="/images/cau-truc-dom.webp" type="image/webp">
  <img
    src="/images/cau-truc-dom.jpg"
    alt="Cây DOM: html chứa head và body; main nằm trong body"
    width="800"
    height="450">
</picture>
~~~

Phần tử `source` giúp trình duyệt chọn tệp ảnh; **`alt` nằm trên `img`**, không đặt trên `source`. Với kỹ thuật *art direction* (dùng ảnh khác bố cục cho màn hình nhỏ/lớn), cần bảo đảm các biến thể vẫn truyền đạt cùng thông tin cần thiết để một chuỗi `alt` phù hợp. Nếu bản di động đã cắt mất một chi tiết mà `alt` đang khẳng định là có, hãy sửa ảnh hoặc thiết kế nội dung để không gây sai lệch.

### Ảnh tải lỗi có ảnh hưởng gì?

Với HTML:

~~~html
<img src="/images/khong-ton-tai.png"
     alt="Sơ đồ các bước chọn khóa học, điền thông tin và xác nhận">
~~~

Khi `src` bị lỗi, ảnh không thể hiển thị. Trình duyệt có thể cung cấp phương án văn bản khác nhau, còn công nghệ hỗ trợ có thể truy cập `alt`. Vì vậy, `alt` tốt giúp **giảm mất mát ý nghĩa**, nhưng không có nghĩa ảnh lỗi vẫn hiển thị hình hoặc mọi người dùng đều nhìn thấy văn bản thay thế ở cùng vị trí. Đối với sơ đồ phức tạp, vẫn cần phần giải thích HTML bên cạnh.

## 11. Những điều `alt` không làm thay

`alt` rất quan trọng, nhưng không tự giải quyết mọi vấn đề của một trang có hình ảnh.

| Vấn đề | Vai trò của `alt` | Cần làm thêm |
| --- | --- | --- |
| Ảnh có dữ liệu phức tạp | Cho biết loại hình và kết luận chính. | Bảng dữ liệu hoặc mô tả đầy đủ bằng HTML. |
| Ảnh chỉ làm trang trí | Có thể ghi `alt=""` để bỏ qua. | Không giấu thông tin cần thiết trong ảnh trang trí. |
| Ảnh là liên kết | Đặt tên rõ cho đích đến/hành động. | Có `href` thật, điều hướng bàn phím được. |
| Chữ nhỏ trong ảnh khó đọc | Có thể truyền tải nội dung chữ. | Ưu tiên chữ thật trong HTML, có thể phóng to và chọn. |
| Ảnh không tải được | Cung cấp văn bản thay thế. | Kiểm tra URL, định dạng, máy chủ và tài nguyên dự phòng. |
| Ảnh tải chậm gây xê dịch bố cục | Không kiểm soát kích thước hiển thị. | Khai báo `width`/`height` đúng và thiết kế bố cục phù hợp. |
| Người dùng cần đối chiếu màu sắc trên biểu đồ | Có thể mô tả nhóm quan trọng. | Chú giải rõ, ký hiệu khác màu, bảng hoặc văn bản đầy đủ. |
| Ảnh chứa dữ liệu nhạy cảm | Không che dữ liệu khỏi người dùng/crawler. | Không xuất bản dữ liệu không được phép; che thông tin từ ảnh gốc nếu cần. |

Đặc biệt, **`title` không thay thế cho `alt`**. Tooltip từ `title` không luôn xuất hiện trên màn hình cảm ứng, khó truy cập trong một số cách dùng bàn phím và không luôn là nguồn mô tả được công nghệ hỗ trợ sử dụng khi đã có `alt`.

Tương tự, không nên tùy tiện thêm `aria-label` lên `img` để “sửa” một `alt` sai. Với ảnh HTML, hãy bắt đầu từ **`alt` đúng ngữ cảnh**; nếu có những quan hệ mô tả dài, cân nhắc văn bản hiển thị và cơ chế liên kết thích hợp.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mọi ảnh đều `alt="hình ảnh"`. | Không biết nội dung hoặc chức năng riêng của từng hình. | Mô tả thông tin cần thiết theo ngữ cảnh. |
| Mọi ảnh đều `alt=""` cho nhanh. | Mất thông tin từ ảnh mang ý nghĩa. | Chỉ để rỗng khi ảnh thực sự trang trí/lặp thông tin. |
| Bỏ hẳn `alt` khỏi ảnh trang trí. | Công nghệ hỗ trợ có thể đọc tên tệp hoặc báo ảnh thiếu tên. | Chủ động viết `alt=""`. |
| Viết “Ảnh đẹp về sản phẩm” cho ảnh dùng làm nút mua. | Không biết hành động hoặc đích đến. | Đặt tên theo chức năng của điều khiển hoặc liên kết. |
| Ảnh chỉ có trong liên kết nhưng `alt=""` và không có chữ khác. | Liên kết có thể thiếu tên dễ tiếp cận. | Đặt `alt` mô tả đích hoặc tên khác rõ ràng cho liên kết. |
| `alt` lặp nguyên văn `figcaption`, bỏ qua nội dung hình. | Nghe lặp và không có thông tin bổ sung. | Phân biệt chú thích với phần dữ liệu/thông tin của hình. |
| `alt` mô tả chi tiết không có trong ảnh. | Làm người dùng hiểu sai. | Kiểm tra ảnh thật; chỉ ghi dữ kiện có căn cứ. |
| Nhồi từ khóa vào `alt` để tối ưu tìm kiếm. | Khó đọc, không truyền đạt mục đích ảnh. | Viết tự nhiên, chính xác cho người dùng. |
| Chỉ có `alt="Biểu đồ tăng"` cho biểu đồ chứa nhiều số quan trọng. | Không truy cập được dữ liệu chính xác. | Thêm bảng hoặc mô tả dài bằng HTML. |
| Dùng ảnh nền CSS chứa hướng dẫn quan trọng. | Khi CSS lỗi, mất toàn bộ thông tin. | Đưa chữ hoặc cấu trúc thông tin vào HTML. |
| Dùng `title` thay `alt`. | Mô tả không ổn định với nhiều phương thức truy cập. | Dùng `alt` phù hợp theo vai trò hình. |
| Đặt `alt` trên `<source>` trong `picture`. | Không phải nơi quy định văn bản thay thế cho ảnh. | Đặt `alt` trên phần tử `img`. |

## 13. Kiểm tra bằng DOM, trình đọc màn hình và tình huống mất ảnh

Hãy thực hiện các bước kiểm tra theo **trải nghiệm người dùng**, không chỉ bằng việc tìm chuỗi `alt=` trong mã nguồn.

### Bước 1 — Kiểm tra từng ảnh trong ngữ cảnh

Với mỗi `img`:

1. Đọc đoạn văn và tiêu đề gần ảnh.
2. Hỏi ảnh đóng góp **thông tin, chức năng hay chỉ trang trí**.
3. Đọc `alt` như thể bạn không thể nhìn ảnh: bạn có làm được tác vụ hoặc hiểu kết luận cần thiết không?
4. Nếu `alt=""`, xác minh không mất thông tin quan trọng.
5. Nếu ảnh có dữ liệu phức tạp, tìm phần văn bản/bảng tương đương.

### Bước 2 — Xem thuộc tính và tên dễ tiếp cận

Trong **Developer Tools → Elements**, chọn ảnh để xem `src`, `alt` và các thuộc tính khác. Nếu công cụ có bảng **Accessibility**, hãy xem tên dễ tiếp cận và vai trò của phần tử. Tùy trình duyệt, ảnh có `alt=""` có thể không xuất hiện như một đối tượng độc lập trong cây tiếp cận.

Có thể liệt kê các ảnh bằng Console:

~~~javascript
const images = [...document.querySelectorAll("img")];

console.table(
  images.map((img) => ({
    src: img.getAttribute("src"),
    coAlt: img.hasAttribute("alt"),
    alt: img.getAttribute("alt"),
    trongLienKet: Boolean(img.closest("a[href], button"))
  }))
);
~~~

Kết quả phân biệt được **thiếu thuộc tính** (`coAlt` là `false`), **`alt` rỗng** (`alt` là chuỗi rỗng) và **`alt` có nội dung**. Tuy nhiên, đoạn script chỉ phát hiện một số trường hợp cần kiểm tra; nó **không tự đánh giá chất lượng ngữ nghĩa** của văn bản thay thế, cũng không thay thế việc xem ảnh thực tế.

### Bước 3 — Thử khi hình không tải

Có thể dùng tính năng chặn yêu cầu ảnh trong Developer Tools hoặc kiểm thử với đường dẫn `src` không tồn tại trên một bản dựng thử. Xác định:

- Thông tin từ ảnh quan trọng có được giải thích trong HTML hoặc `alt` không?
- Các liên kết/nút chỉ có ảnh còn có **tên rõ nghĩa** không?
- Khi ảnh biểu đồ không tải, dữ liệu bảng hoặc mô tả dài vẫn có thể đọc không?
- Bố cục có khoảng trống ổn định không, nhất là với ảnh lớn có `width`/`height`?

Sau đó bật lại ảnh để kiểm tra trang bình thường.

### Bước 4 — Thử công nghệ hỗ trợ khi có điều kiện

Nếu có trình đọc màn hình, kiểm tra ảnh informative, decorative, functional trong ba ngữ cảnh khác nhau. Một số công nghệ hỗ trợ đọc tên ảnh, một số bỏ qua ảnh trang trí; cách thông báo có thể khác theo trình duyệt và cách di chuyển. Mục tiêu là người dùng nhận được **thông tin đúng và không bị lặp**.

Với liên kết chỉ có ảnh, thử điều hướng bằng **Tab** và kích hoạt bằng **Enter**. Việc tên ảnh hay tên liên kết được đọc ra sao mới là kết quả cần quan sát, thay vì chỉ nhìn `alt` trên nguồn.

## 14. Ví dụ trang hoàn chỉnh: nội dung vẫn có nghĩa khi ảnh lỗi

Trang sau giới thiệu một quy trình đăng ký, dùng hình như phần **bổ trợ** cho văn bản và giữ liên kết thật trong HTML:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hướng dẫn đăng ký khóa HTML</title>
    <link rel="stylesheet" href="/assets/guide.css">
    <script src="/assets/guide.js" defer></script>
  </head>
  <body>
    <header>
      <a href="/">
        <img src="/images/logo-hoc-web.svg"
             alt="Về trang chủ Học Web"
             width="160" height="48">
      </a>
    </header>

    <main>
      <h1>Hướng dẫn đăng ký khóa HTML</h1>
      <p>Thực hiện lần lượt ba bước sau:</p>

      <figure>
        <img src="/images/dang-ky-ba-buoc.png"
             alt="Sơ đồ ba bước: chọn khóa học, điền thông tin, xác nhận"
             width="800" height="450">
        <figcaption>Hình minh họa quy trình đăng ký.</figcaption>
      </figure>

      <ol>
        <li>Chọn khóa học HTML phù hợp.</li>
        <li>Điền thông tin liên hệ trong biểu mẫu đăng ký.</li>
        <li>Kiểm tra thông tin và xác nhận.</li>
      </ol>

      <p>
        <a href="/dang-ky">Mở biểu mẫu đăng ký khóa HTML</a>
      </p>

      <img src="/images/hoa-tiet-cuoi-trang.svg"
           alt=""
           width="600" height="40">
    </main>
  </body>
</html>
~~~

Những lớp thông tin khác nhau:

| Thành phần | Vai trò khi ảnh hoặc script lỗi |
| --- | --- |
| Ảnh logo trong liên kết có `alt` theo đích đến | Vẫn đặt tên được cho liên kết “Về trang chủ Học Web”. |
| Hình quy trình với `alt` tóm tắt | Cho biết mục đích và các bước chính của sơ đồ. |
| Danh sách `ol` | Truyền đạt toàn bộ trình tự bằng HTML có ngữ nghĩa, không cần hình. |
| Liên kết `a href` | Cho phép mở biểu mẫu đăng ký ngay cả khi JavaScript không chạy, miễn máy chủ có đường dẫn tương ứng. |
| Ảnh hoa văn có `alt=""` | Bị bỏ qua trong trải nghiệm phi thị giác mà không mất nội dung. |
| CSS/JavaScript | Làm đẹp hoặc tăng cường tính năng; không phải nguồn duy nhất tạo nội dung cốt lõi. |

Các đường dẫn tài nguyên trong ví dụ dùng để học; trên sản phẩm thật phải có tệp và tuyến xử lý tương ứng. Ảnh quy trình cũng phải **thực sự thể hiện đúng ba bước** trước khi dùng chuỗi `alt` ở trên.

## 15. Bài tập thực hành

### Bài 1 — Chọn `alt` theo vai trò

Xét ba hình trong cùng một trang:

1. Hình sơ đồ “head chứa title và meta; body chứa main”, dùng để giải thích cấu trúc HTML.
2. Một hoa văn chỉ tạo đường viền giữa hai phần đã có tiêu đề riêng.
3. Một biểu tượng giỏ hàng là **nội dung duy nhất** của liên kết đến `/gio-hang`.

Hãy viết thẻ `img` thích hợp cho từng trường hợp. Giải thích vì sao chỉ một trường hợp nên có `alt=""`.

### Bài 2 — Một hình, hai ngữ cảnh

Giả sử cùng một ảnh **thực sự cho thấy ba học viên đang trao đổi trước màn hình máy tính**:

- Ngữ cảnh A: bài viết đưa tin về buổi học nhóm.
- Ngữ cảnh B: ảnh nhỏ chỉ trang trí cạnh đoạn văn “Tham gia nhóm học HTML để trao đổi và làm bài tập”, không bổ sung thông tin.

Hãy chọn `alt` phù hợp cho A và B, và giải thích vì sao không nên sao chép nguyên một mô tả cho mọi chỗ xuất hiện.

### Bài 3 — Ảnh và liên kết

Sửa đoạn HTML:

~~~html
<a href="/bai-hoc/hinh-anh">
  <img src="/icons/anh.svg" alt="">
</a>
<a href="/bai-hoc/bieu-mau">
  <img src="/images/bieu-mau.svg" alt="Biểu mẫu HTML">
  <span>Đọc hướng dẫn biểu mẫu HTML</span>
</a>
~~~

Yêu cầu: hai liên kết phải có tên rõ nghĩa, không đọc lặp nội dung biểu tượng không cần thiết. Nêu `alt` của từng ảnh sau khi sửa.

### Bài 4 — Biểu đồ có số liệu

Một biểu đồ cột minh họa số câu hỏi hoàn thành mỗi ngày trong ba ngày:

| Ngày | Số câu hỏi |
| --- | ---: |
| Thứ hai | 5 |
| Thứ ba | 8 |
| Thứ tư | 6 |

Hãy viết `alt` ngắn nêu kết luận chính và một đoạn HTML gồm `figure`, `img`, `figcaption` và bảng dữ liệu tương đương. Không cần mô tả màu sắc nếu màu không mang thêm ý nghĩa.

### Bài 5 — Phát hiện các vấn đề trong mô tả ảnh

Cho:

~~~html
<figure>
  <img src="/images/dom-tree.png" alt="ảnh">
  <figcaption>Cấu trúc DOM: html chứa head và body.</figcaption>
</figure>
<img src="/images/hoa-van.svg">
<img src="/images/ket-noi-cap.jpg"
     alt="Đây là một ảnh đẹp của thiết bị màu đen">
~~~

Giả sử ảnh đầu là sơ đồ cây DOM có `main` nằm trong `body`; ảnh thứ hai là hoa văn trang trí; ảnh thứ ba minh họa cáp cắm vào cổng USB-C bên phải thiết bị. Hãy sửa `alt` của cả ba ảnh và giải thích cách tránh lặp với `figcaption`.

### Bài 6 — `picture` và ảnh thích ứng

Một trang dùng hai tệp thể hiện **cùng một sơ đồ**, nhưng khác định dạng WebP và JPEG. Hãy viết `picture` chứa `source`, `img`, một chuỗi `alt` duy nhất và kích thước 800 × 450. Sau đó trả lời: đặt `alt` trên `source` có đúng không? Khi ảnh được tải qua `srcset` hoặc `source`, `alt` có còn cần thiết không?

### Bài 7 — Giữ trang hữu ích khi hình ảnh không tải

Thiết kế một trang HTML ngắn có:

- `<!doctype html>`, `<html lang="vi">`, mã hóa UTF-8 và `title`.
- `main` với `h1` “Ba bước học HTML”.
- Một sơ đồ có `alt` tóm tắt ba bước: đọc bài, làm bài tập, tự kiểm tra.
- Một `ol` mô tả ba bước bằng HTML; một liên kết thật đến `/bai-hoc`.
- Một ảnh trang trí dùng `alt=""`.

Giải thích người học còn biết gì và điều hướng thế nào khi CSS/JavaScript hoặc ảnh bị lỗi.

### Đáp án tự đối chiếu

**Bài 1:** Một cách viết:

~~~html
<img src="/images/cau-truc-html.png"
     alt="Sơ đồ: head chứa title và meta; body chứa main">

<img src="/images/duong-vien.svg" alt="">

<a href="/gio-hang">
  <img src="/icons/cart.svg" alt="Xem giỏ hàng">
</a>
~~~

Chỉ ảnh đường viền không mang thông tin nên dùng `alt=""`. Sơ đồ truyền đạt quan hệ phần tử; ảnh trong liên kết cần đặt tên cho đích đến.

**Bài 2:** Với A, có thể viết:

~~~html
<img src="/images/hoc-nhom.jpg"
     alt="Ba học viên trao đổi trước màn hình máy tính">
~~~

Với B, dùng:

~~~html
<img src="/images/hoc-nhom.jpg" alt="">
~~~

Ngữ cảnh A cần thông tin về hoạt động thực tế; ngữ cảnh B chỉ dùng hình để tạo cảm giác thân thiện, còn đoạn văn đã cung cấp thông điệp chính.

**Bài 3:** Với ảnh là nội dung duy nhất, dùng `alt` mô tả đích bài học. Với ảnh thứ hai có chữ liên kết, nếu hình chỉ lặp ý, cho `alt=""`:

~~~html
<a href="/bai-hoc/hinh-anh">
  <img src="/icons/anh.svg" alt="Đọc bài học về hình ảnh trong HTML">
</a>
<a href="/bai-hoc/bieu-mau">
  <img src="/images/bieu-mau.svg" alt="">
  <span>Đọc hướng dẫn biểu mẫu HTML</span>
</a>
~~~

**Bài 4:** Một lời giải:

~~~html
<figure>
  <img src="/images/bieu-do-cau-hoi.png"
       alt="Biểu đồ cột: số câu hỏi đạt đỉnh 8 vào thứ ba, rồi giảm còn 6 vào thứ tư"
       width="640" height="360">
  <figcaption>Số câu hỏi hoàn thành trong ba ngày.</figcaption>
</figure>

<table>
  <caption>Số câu hỏi theo ngày</caption>
  <thead>
    <tr>
      <th scope="col">Ngày</th>
      <th scope="col">Số câu hỏi</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Thứ hai</th><td>5</td></tr>
    <tr><th scope="row">Thứ ba</th><td>8</td></tr>
    <tr><th scope="row">Thứ tư</th><td>6</td></tr>
  </tbody>
</table>
~~~

`alt` nêu diễn biến chính; bảng cung cấp đủ giá trị 5, 8, 6. Bài làm có thể dùng một câu tóm tắt khác nếu đúng dữ kiện.

**Bài 5:** Có thể sửa:

~~~html
<figure>
  <img src="/images/dom-tree.png"
       alt="Sơ đồ: html chia thành head và body; main nằm trong body">
  <figcaption>Cấu trúc DOM: html chứa head và body.</figcaption>
</figure>
<img src="/images/hoa-van.svg" alt="">
<img src="/images/ket-noi-cap.jpg"
     alt="Cáp USB-C cắm vào cổng bên phải thiết bị">
~~~

`figcaption` xác định sơ đồ; `alt` cho biết thêm vị trí của `main`, tránh chỉ lặp nguyên câu chú thích. Hoa văn trang trí không cần tên đọc riêng. Ảnh cáp phải mô tả thao tác/vị trí có ích chứ không khen ảnh “đẹp”.

**Bài 6:** Ví dụ:

~~~html
<picture>
  <source srcset="/images/so-do.webp" type="image/webp">
  <img src="/images/so-do.jpg"
       alt="Sơ đồ: html chứa head và body; body chứa main"
       width="800"
       height="450">
</picture>
~~~

`source` không mang thuộc tính `alt` cho hình hiển thị; `alt` phải đặt trên `img` dự phòng trong `picture`. Đổi định dạng hoặc kích thước tệp không làm mất nhu cầu mô tả ý nghĩa của hình.

**Bài 7:** Một đáp án:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ba bước học HTML</title>
  </head>
  <body>
    <main>
      <h1>Ba bước học HTML</h1>
      <figure>
        <img src="/images/ba-buoc-hoc.png"
             alt="Ba bước: đọc bài, làm bài tập, tự kiểm tra"
             width="640" height="360">
        <figcaption>Quy trình học từng bài HTML.</figcaption>
      </figure>
      <ol>
        <li>Đọc nội dung và ví dụ trong bài.</li>
        <li>Làm bài tập thực hành.</li>
        <li>Tự kiểm tra và sửa những phần chưa đúng.</li>
      </ol>
      <p><a href="/bai-hoc">Xem danh sách bài học HTML</a>.</p>
      <img src="/images/hoa-van.svg" alt="">
    </main>
  </body>
</html>
~~~

Khi ảnh không tải, `alt` của sơ đồ vẫn truyền đạt ý chính và `ol` chứa nội dung đầy đủ. Khi CSS hoặc script lỗi, tiêu đề, đoạn văn và liên kết `href` vẫn có trong HTML; khả năng mở đích phụ thuộc đường dẫn `/bai-hoc` được phục vụ đúng trên máy chủ.

## Ghi nhớ

- **Văn bản thay thế truyền đạt thông tin hoặc chức năng mà hình đóng góp trong ngữ cảnh**, không đơn thuần liệt kê đồ vật trong ảnh.
- `alt="..."` cho ảnh mang thông tin hoặc ảnh chức năng; **`alt=""` dùng có chủ đích cho ảnh trang trí/lặp ý**. Đừng để thiếu hẳn `alt` như cách đánh dấu trang trí.
- Với **ảnh là nội dung duy nhất của liên kết/nút**, tên cần nói rõ **đích đến hoặc hành động**; khi ảnh chỉ trang trí bên cạnh chữ đã đủ nghĩa, tránh mô tả trùng lặp.
- Với **biểu đồ, sơ đồ, ảnh có nhiều chữ**, dùng `alt` tóm tắt và cung cấp thông tin chi tiết qua bảng, danh sách hoặc văn bản HTML. `figcaption` bổ sung ngữ cảnh chứ không tự thay thế `alt`.
- `alt` nằm trên `img`, kể cả khi dùng `picture`, `srcset` hoặc `loading="lazy"`; các cơ chế lựa chọn và tải ảnh không thay đổi nhu cầu cung cấp văn bản thay thế.
- Kiểm thử bằng **ngữ cảnh thực, DOM, tên dễ tiếp cận, trình đọc màn hình và trạng thái ảnh lỗi**. Tài liệu vẫn nên có tiêu đề, chữ và liên kết dùng được khi CSS, JavaScript hoặc tài nguyên ngoài tải chậm hay thất bại.
