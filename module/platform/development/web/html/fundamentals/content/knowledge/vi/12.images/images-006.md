# Ảnh liên kết, ảnh có chữ và tránh tên truy cập lặp không cần thiết

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định **mục đích của ảnh** trước khi viết thuộc tính `alt`: ảnh mang thông tin, ảnh trang trí, ảnh chứa chữ hay ảnh dùng làm liên kết/nút điều khiển.
- Viết **văn bản thay thế phù hợp cho ảnh liên kết**, để người dùng hiểu liên kết dẫn đến đâu hoặc thực hiện hành động gì dù không thấy ảnh.
- Trình bày chữ bằng **HTML thật** khi có thể; biết xử lý ngoại lệ như logo hoặc sơ đồ chứa chữ.
- Tránh lặp tên truy cập khi một liên kết chứa cả hình ảnh và văn bản, hoặc khi ảnh và dòng chữ bên cạnh cùng dẫn đến một địa chỉ.
- Phân biệt nội dung `alt`, tên truy cập (*accessible name*), tên liên kết hiển thị, `aria-label`, `figcaption` và `title`.
- Kiểm tra điều hướng bằng bàn phím, trình đọc màn hình và trường hợp ảnh, CSS hoặc JavaScript không tải được.

Bài nằm trong chương **Hình ảnh** của module **WEB_HTML**. Phạm vi module là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu thành DOM và tải tài nguyên để trang vẫn hữu ích khi tải chậm hoặc gặp lỗi. Với ảnh trong liên kết, điều quan trọng không chỉ là ảnh có đẹp hay không: **người dùng cần hiểu đích của liên kết và không phải nghe cùng một tên lặp lại vô ích**.

## 1. Ba câu hỏi trước khi viết `<img>`

Khi thêm hình vào HTML, hãy tự hỏi:

1. **Ảnh có truyền thông tin cần hiểu không?** Ví dụ sơ đồ, ảnh hướng dẫn thao tác hoặc ảnh sản phẩm với đặc điểm đáng chú ý.
2. **Ảnh có thực hiện chức năng không?** Ví dụ logo dẫn về trang chủ, biểu tượng kính lúp dùng để tìm kiếm, ảnh thumbnail dẫn đến bài viết.
3. **Thông tin hoặc chức năng đó đã được diễn đạt bằng văn bản ngay cạnh ảnh chưa?** Nếu có, văn bản thay thế có thể phải rỗng để tránh đọc lặp.

Bốn trường hợp thường gặp:

| Vai trò của ảnh | Hướng xử lý `alt` | Ví dụ |
| --- | --- | --- |
| Ảnh truyền thông tin riêng | Viết nội dung thay thế ngắn, đúng ý nghĩa. | Sơ đồ ba bước xử lý, ảnh thể hiện một trạng thái. |
| Ảnh thuần trang trí | `alt=""`. | Hoa văn, biểu tượng trang trí sát bên tên đã đầy đủ. |
| **Ảnh là nội dung duy nhất của liên kết** | `alt` mô tả **đích đến/chức năng liên kết**. | Logo bấm về trang chủ, ảnh dẫn đến tài liệu. |
| **Ảnh chứa chữ** | Ưu tiên chữ HTML; nếu cần dùng ảnh, `alt` phải truyền đạt chữ/ý nghĩa cần thiết. | Logo chữ thương hiệu, sơ đồ có các nhãn bên trong. |

Có trường hợp chồng lấn: ảnh logo vừa chứa chữ, vừa được bọc bằng liên kết. Khi ấy, cách viết `alt` phụ thuộc vào **thông tin mà liên kết cần công bố**, không chỉ tả màu và hình dáng logo.

### Vì sao người dùng cần văn bản thay thế?

Trình duyệt phân tích `<img>` thành phần tử trong **DOM** và có thể gửi yêu cầu tải ảnh theo `src`/`srcset`. Nội dung `alt` có sẵn trong HTML, không cần tải thành công tệp ảnh. Công nghệ hỗ trợ có thể dùng `alt` để thông báo ảnh hoặc góp phần đặt **tên truy cập** của liên kết chứa ảnh. Khi ảnh tải lỗi, trình duyệt cũng có thể hiện một hình đại diện và/hoặc văn bản thay thế tùy môi trường.

**`alt` không bảo đảm ảnh sẽ hiển thị khi lỗi mạng.** Giá trị của nó là cung cấp nội dung/ý nghĩa thay thế cho người không thấy ảnh. Nếu một liên kết chỉ chứa ảnh mà không có thông tin thay thế, người dùng có thể không biết nên kích hoạt liên kết đó hay không.

Ví dụ:

~~~html
<a href="/khoa-hoc/html">
  <img
    src="/media/html-course.png"
    alt="Mở khóa học HTML"
    width="240"
    height="135">
</a>
~~~

Ở đây, vì **không có văn bản liên kết nào khác**, `alt="Mở khóa học HTML"` diễn đạt chức năng. Không cần đọc “Ảnh có hình chữ HTML trên nền xanh” nếu mục đích chính của ảnh là đưa người dùng tới khóa học.

## 2. Tên truy cập của liên kết được hình thành thế nào?

**Tên truy cập** (*accessible name*) là tên mà trình duyệt cung cấp cho công nghệ hỗ trợ để nhận diện một điều khiển hoặc liên kết. Với thẻ `<a href>` thông thường, trình duyệt thường suy ra tên từ **nội dung bên trong liên kết**: văn bản nhìn thấy, văn bản thay thế của ảnh con và những nguồn đặt tên có liên quan theo thuật toán accessibility.

Xem ba ví dụ:

~~~html
<!-- A: tên đến từ văn bản -->
<a href="/hoc/html">Học HTML</a>

<!-- B: tên có thể đến từ alt của ảnh -->
<a href="/hoc/html">
  <img src="/media/html.png" alt="Học HTML">
</a>

<!-- C: alt và văn bản đều góp vào tên -->
<a href="/hoc/html">
  <img src="/media/html.png" alt="Học HTML">
  <span>Học HTML</span>
</a>
~~~

Trường hợp A và B đều có thể cho người dùng công nghệ hỗ trợ hiểu “Học HTML”. Trường hợp C có nguy cơ được đọc thành **“Học HTML Học HTML”** vì tên của ảnh và văn bản đều nằm trong cùng liên kết.

Đó là ví dụ điển hình của **tên truy cập lặp không cần thiết**. Người dùng nhìn thấy một nhãn, nhưng công nghệ hỗ trợ lại nghe hai lần, làm điều hướng chậm và khó hiểu.

### Khi ảnh và chữ cùng một liên kết, thường nên để `alt=""`

~~~html
<a href="/hoc/html" class="course-link">
  <img
    src="/media/html.png"
    alt=""
    width="96"
    height="96">
  <span>Học HTML</span>
</a>
~~~

Điều kiện để cách này phù hợp:

- Văn bản “Học HTML” **đã thể hiện đầy đủ đích đến**.
- Hình chỉ là biểu tượng/thumbnail minh họa và **không cung cấp thông tin thiết yếu khác** mà người dùng cần biết.
- Toàn bộ ảnh và chữ nằm trong **một thẻ `<a>`**, tạo một điểm dừng Tab cho một mục đích.

`alt=""` không xóa ảnh khỏi giao diện nhìn thấy; nó báo rằng ảnh **không cần công bố thêm nội dung tương ứng** cho công nghệ hỗ trợ trong ngữ cảnh này.

**Không đặt `alt=""` một cách máy móc** nếu ảnh truyền thông tin chưa có trong văn bản. Chẳng hạn, hình sản phẩm cho thấy màu và kiểu dáng quan trọng nhưng tên sản phẩm chỉ ghi “Áo khoác A12”; cần cung cấp thông tin đó qua `alt` hoặc văn bản mô tả hiện hữu phù hợp với cấu trúc trang.

### Tránh hai liên kết cạnh nhau dẫn cùng một đích

Ví dụ chưa tốt:

~~~html
<a href="/bai-viet/html">
  <img src="/media/html-thumb.jpg" alt="Bài viết HTML">
</a>
<a href="/bai-viet/html">Bài viết HTML</a>
~~~

Đối với bàn phím, có **hai điểm dừng Tab** để đi đến **cùng một URL**. Trình đọc màn hình có thể thông báo hai liên kết cùng tên. Nếu không có lý do tương tác riêng biệt, hãy gộp:

~~~html
<a href="/bai-viet/html">
  <img src="/media/html-thumb.jpg" alt="" width="160" height="90">
  <span>Bài viết HTML</span>
</a>
~~~

Như vậy một mục đích có một liên kết với tên rõ ràng. Gộp **hai phần nội dung của một liên kết**, không gộp các điều khiển hoặc liên kết khác đích vào nhau.

## 3. Ảnh là nội dung duy nhất của liên kết: mô tả chức năng

Một liên kết chỉ chứa hình cần **tên truy cập có nghĩa**. Trong nhiều trường hợp, `alt` của ảnh chính là nguồn tên ấy.

### 3.1. Logo dẫn về trang chủ

~~~html
<header>
  <a href="/">
    <img
      src="/assets/logo-hoc-web.svg"
      alt="Học Web — về trang chủ"
      width="144"
      height="48">
  </a>
</header>
~~~

Logo có thể có tên thương hiệu hiện trên ảnh. `alt` ở đây cần cho người dùng biết **liên kết dẫn về trang chủ của Học Web**. Không cần mô tả chi tiết hình tròn, màu xanh hoặc kiểu chữ trừ khi chi tiết đó mang ý nghĩa cần truyền đạt.

Nếu liên kết đã có **tên thương hiệu bằng chữ HTML** ngay cạnh:

~~~html
<a href="/" class="brand">
  <img src="/assets/brand-mark.svg" alt="" width="40" height="40">
  <span>Học Web</span>
</a>
~~~

thì hình chỉ là dấu hiệu nhận diện bổ sung; `alt=""` tránh lặp “Học Web” hai lần. Nếu cần nói rõ “Trang chủ”, có thể thêm văn bản hiển thị như “Học Web — Trang chủ”, hoặc đặt tên liên kết phù hợp mà vẫn giữ tính nhất quán giữa nhãn nhìn thấy và tên truy cập.

### 3.2. Biểu tượng không có chữ

Ví dụ nút/liên kết chỉ có icon:

~~~html
<a href="/tim-kiem">
  <img
    src="/icons/search.svg"
    alt="Đến trang tìm kiếm"
    width="24"
    height="24">
</a>
~~~

Trong ngữ cảnh này, `alt="Đến trang tìm kiếm"` tốt hơn `alt="Kính lúp"`: mục đích của liên kết là **đi đến trang tìm kiếm**, không phải yêu cầu người dùng nhận biết hình dạng kính lúp.

Với biểu tượng tải tài liệu:

~~~html
<a href="/tai-lieu/huong-dan.pdf" download>
  <img
    src="/icons/download.svg"
    alt="Tải hướng dẫn HTML dạng PDF"
    width="24"
    height="24">
</a>
~~~

`download` là gợi ý tải xuống, không bảo đảm tài nguyên tồn tại hoặc trình duyệt sẽ luôn tải về thay vì mở. Văn bản thay thế nên nói rõ nội dung đích; máy chủ vẫn phải phục vụ URL PDF thực sự.

### 3.3. Ảnh thumbnail dẫn đến bài viết

~~~html
<a href="/tin-tuc/khai-giang-html">
  <img
    src="/media/khai-giang.jpg"
    alt="Đọc tin khai giảng khóa học HTML"
    width="320"
    height="180">
</a>
~~~

Ở đây ảnh là **liên kết độc lập**, nên `alt` mô tả mục đích điều hướng. Nếu tác giả bổ sung tiêu đề bài viết nhìn thấy trong **cùng liên kết**, cần đánh giá lại `alt` để không lặp:

~~~html
<a href="/tin-tuc/khai-giang-html" class="story-card">
  <img
    src="/media/khai-giang.jpg"
    alt=""
    width="320"
    height="180">
  <h2>Khai giảng khóa học HTML</h2>
</a>
~~~

Cách sau phù hợp khi ảnh chỉ minh họa và tiêu đề truyền đạt đầy đủ nội dung điều hướng.

## 4. Ảnh mang thông tin trong cùng thẻ liên kết

Không phải mọi ảnh nằm cạnh chữ đều chỉ trang trí. Một bức ảnh có thể truyền đạt thông tin mà văn bản liên kết **chưa diễn đạt**, chẳng hạn kích thước, màu sắc, tình trạng sản phẩm hoặc dữ liệu trên biểu đồ.

### 4.1. Khi phần hình ảnh có thông tin riêng

Giả sử thẻ sản phẩm chỉ có tên “Giày chạy bộ M1”, còn ảnh cho thấy phối màu xanh đậm và cam. Nếu sự khác biệt màu sắc có ý nghĩa để người mua chọn sản phẩm, đừng bỏ thông tin đó chỉ để tránh lặp tên.

Một cách trình bày rõ:

~~~html
<article>
  <h2>
    <a href="/san-pham/giay-m1">Giày chạy bộ M1</a>
  </h2>

  <figure>
    <img
      src="/media/giay-m1.jpg"
      alt="Giày M1 màu xanh đậm, có chi tiết cam ở gót"
      width="480"
      height="320">
    <figcaption>Phiên bản xanh đậm và cam.</figcaption>
  </figure>
</article>
~~~

Trong ví dụ, **văn bản liên kết** có tên đích rõ ràng. Ảnh có văn bản thay thế cho nội dung hình ảnh, và cả hai không bị trộn thành một tên liên kết quá dài. Dòng chú thích ở đây cung cấp thông tin về phiên bản màu; nếu câu chú thích chỉ lặp đúng `alt`, có thể rút gọn một trong hai theo ngữ cảnh để tránh lặp không có ích.

Nếu ảnh và chữ nhất thiết cần bấm được cùng nhau, có thể đặt cả hai trong một `<a>`. Khi đó tên truy cập có thể gồm **cả văn bản thay thế và chữ**, nên viết `alt` ngắn, **bổ sung ý mới**, không sao chép nguyên tiêu đề:

~~~html
<a href="/san-pham/giay-m1">
  <img
    src="/media/giay-m1.jpg"
    alt="Phiên bản xanh đậm và cam"
    width="160"
    height="120">
  <span>Giày chạy bộ M1</span>
</a>
~~~

Tên có thể được công bố gần như “Phiên bản xanh đậm và cam Giày chạy bộ M1”, dài hơn nhưng không lặp cùng một nội dung. Hãy kiểm tra cách công nghệ hỗ trợ đọc để cân nhắc liệu mô tả hình nên nằm riêng ngoài liên kết hay không.

### 4.2. Khi ảnh chỉ là biểu tượng bên cạnh văn bản

~~~html
<a href="/cai-dat">
  <img src="/icons/settings.svg" alt="" width="20" height="20">
  <span>Cài đặt tài khoản</span>
</a>
~~~

Không viết:

~~~html
<!-- Dễ thành tên truy cập lặp ý -->
<a href="/cai-dat">
  <img src="/icons/settings.svg" alt="Cài đặt tài khoản">
  <span>Cài đặt tài khoản</span>
</a>
~~~

Nếu hình biểu tượng đã được diễn đạt đầy đủ bằng văn bản, `alt=""` thường là lựa chọn tốt.

## 5. Ảnh chứa chữ: ưu tiên văn bản HTML thật

**Ảnh chứa chữ** (*image of text*) là hình mà thông tin chính là các ký tự vẽ sẵn trong ảnh. Ví dụ: banner ghi “Đăng ký ngay”, nút hình ảnh ghi “Gửi”, biểu đồ chứa nhãn và con số, hoặc logo chứa tên thương hiệu.

Ảnh chữ thường gây một số khó khăn:

- Người dùng không thể điều chỉnh kiểu chữ, khoảng cách hoặc tương phản của chữ bên trong ảnh như văn bản HTML.
- Khi phóng to, chữ trong ảnh raster có thể bị nhòe hoặc cắt.
- Người dùng khó sao chép, dịch, tìm kiếm hoặc chuyển chế độ đọc đối với chữ nhúng trong ảnh.
- Nếu tệp ảnh tải thất bại mà không có `alt` thích hợp, ý nghĩa chữ có thể mất.
- Trình đọc màn hình không tự biết toàn bộ chữ vẽ trong ảnh; nó cần nội dung thay thế hoặc bản chữ tương đương.

**Với nhãn nút, tiêu đề hoặc lời kêu gọi hành động, hãy dùng chữ HTML và CSS để trình bày.**

Không nên dùng ảnh làm toàn bộ nhãn nút nếu có thể biểu diễn trực tiếp bằng văn bản:

~~~html
<!-- Tránh nếu chỉ cần chữ "Gửi đăng ký" -->
<button type="submit">
  <img src="/media/submit-button.png" alt="Gửi đăng ký">
</button>
~~~

Đơn giản hơn:

~~~html
<button type="submit" class="submit-button">Gửi đăng ký</button>
~~~

~~~css
.submit-button {
  padding: 0.65rem 1rem;
  border: 0;
  border-radius: 0.4rem;
  background: #1456b8;
  color: #fff;
  font: 700 1rem/1.4 system-ui, sans-serif;
  cursor: pointer;
}
~~~

Khi CSS không tải, vẫn còn nút có chữ “Gửi đăng ký” và hành vi gửi biểu mẫu của HTML. Khi ảnh chữ lỗi, giao diện ở ví dụ đầu có thể mất hình, dù `alt` giúp một số người và công nghệ hỗ trợ hiểu chức năng.

### 5.1. Nếu ảnh chứa chữ là bắt buộc

Có những trường hợp giữ nguyên hình là cần thiết, chẳng hạn **logo thương hiệu có cách trình bày chữ riêng** hoặc hình minh họa cần bảo toàn kiểu chữ như một phần của nội dung. Lúc này `alt` cần chuyển tải **chữ/ý nghĩa quan trọng** trong ảnh.

~~~html
<img
  src="/media/logo-hoc-web.png"
  alt="Học Web"
  width="200"
  height="64">
~~~

Nếu logo này được **bọc liên kết về trang chủ** và là nội dung duy nhất của liên kết, có thể dùng `alt="Học Web — trang chủ"` để diễn đạt chức năng, miễn là tên thương hiệu vẫn nhận biết được.

Ảnh banner có câu thông báo quan trọng:

~~~html
<figure>
  <img
    src="/media/thong-bao.png"
    alt="Thông báo: Hạn đăng ký là ngày 20/01/2027"
    width="800"
    height="240">
  <figcaption>Thời hạn đăng ký chương trình học.</figcaption>
</figure>
~~~

Dữ kiện ngày trong ví dụ là minh họa; trong sản phẩm thật phải dùng thông tin đúng. Nếu thông báo cần cập nhật thường xuyên, **viết chữ HTML trực tiếp** sẽ dễ sửa và đáng tin cậy hơn làm lại ảnh mỗi lần.

### 5.2. Biểu đồ hoặc sơ đồ chứa nhiều chữ

Với một hình có nhiều nhãn hoặc số liệu, cố nhét tất cả vào một `alt` rất dài thường khó nghe và khó sử dụng. Nên:

1. Viết `alt` ngắn gọn nêu **đối tượng và ý chính**.
2. Cung cấp **mô tả chi tiết hoặc dữ liệu tương đương ngay trong HTML** khi cần, ví dụ đoạn văn, danh sách hoặc bảng dữ liệu.
3. Đặt hình và phần giải thích trong một cấu trúc có thứ tự đọc hợp lý.

Ví dụ:

~~~html
<figure>
  <img
    src="/media/so-luong-bai-hoc.png"
    alt="Biểu đồ số bài học: HTML 12, CSS 8, JavaScript 10"
    width="640"
    height="360">
  <figcaption>Số bài học theo chủ đề trong khóa học.</figcaption>
</figure>

<table>
  <caption>Dữ liệu dùng trong biểu đồ số bài học</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Số bài</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>12</td></tr>
    <tr><th scope="row">CSS</th><td>8</td></tr>
    <tr><th scope="row">JavaScript</th><td>10</td></tr>
  </tbody>
</table>
~~~

Ví dụ dùng số liệu minh họa; `alt` cho thông điệp ngắn, bảng cho phép đọc từng hàng/cột. Với biểu đồ phức tạp có xu hướng, sự thay đổi hoặc ngoại lệ, ngoài bảng dữ liệu cần một lời giải thích **kết luận chính** bằng văn bản.

**`<figcaption>` và `alt` không hoàn toàn cùng vai trò.** `figcaption` là chú thích nhìn thấy của hình; `alt` là văn bản thay thế cho bản thân ảnh. Không có quy tắc phải sao chép chú thích vào `alt`. Hãy viết nội dung bổ sung cho nhau khi cần.

## 6. Phân biệt `alt`, `aria-label`, `title` và văn bản hiển thị

Cùng một liên kết có thể có nhiều nguồn thông tin. Sử dụng trùng lặp hoặc sai thứ tự ưu tiên khiến tên truy cập khác với điều người dùng nhìn thấy.

| Nguồn | Vai trò thường gặp | Lưu ý |
| --- | --- | --- |
| Văn bản bên trong `<a href>` | Tên liên kết tự nhiên và nhìn thấy được. | Ưu tiên nếu có thể; người dùng có thể đọc, chọn và sao chép. |
| `alt` của `<img>` | Văn bản thay thế của hình; có thể góp phần đặt tên liên kết hoặc nút chứa ảnh. | Với ảnh chỉ trang trí trong liên kết đã có chữ đầy đủ, dùng `alt=""`. |
| `aria-label` trên `<a>` | Đặt tên truy cập rõ ràng khi nội dung không cung cấp đủ tên. | Có thể **ghi đè tên lấy từ nội dung**, dễ làm nhãn nhìn thấy không khớp. |
| `aria-labelledby` | Lấy tên từ một hoặc nhiều phần tử khác có `id`. | Dùng khi có nhãn phù hợp đã hiện trên trang; cần tham chiếu đúng. |
| `title` | Thông tin tư vấn bổ sung, thường chỉ hiện bằng tooltip tùy trình duyệt. | Không nên dùng thay văn bản liên kết hoặc `alt`. |
| `<figcaption>` | Chú thích nhìn thấy của một `<figure>`. | Không tự thay thế văn bản thay thế của ảnh hay tên liên kết. |

### 6.1. Tránh thêm `aria-label` chỉ để lặp tên

~~~html
<!-- Thừa: tên "Xem hướng dẫn HTML" đã nằm trong chữ -->
<a href="/huong-dan/html" aria-label="Xem hướng dẫn HTML">
  Xem hướng dẫn HTML
</a>
~~~

Trong ví dụ này, `aria-label` thường không cần thiết. Đặc biệt tránh đặt một nhãn ARIA **khác hẳn** văn bản hiển thị:

~~~html
<!-- Khó dùng: tên truy cập không còn phản ánh nhãn nhìn thấy -->
<a href="/huong-dan/html" aria-label="Đi đến tài liệu số 7">
  Hướng dẫn HTML
</a>
~~~

Người dùng điều khiển bằng giọng nói hoặc công nghệ hỗ trợ có thể khó kích hoạt mục theo chữ họ thấy. Khi cung cấp nhãn ARIA, tên truy cập nên chứa nhãn nhìn thấy hoặc thể hiện nhất quán với nó. Đây cũng là ý tưởng của tiêu chí **Label in Name** trong khả năng tiếp cận.

### 6.2. Khi `aria-label` có thể cần

Một liên kết chỉ có biểu tượng CSS hoặc SVG mà không có chữ đọc được có thể cần tên truy cập rõ ràng:

~~~html
<a href="/tim-kiem" aria-label="Đến trang tìm kiếm">
  <img src="/icons/search.svg" alt="" width="24" height="24">
</a>
~~~

Ở đây tên đến từ `aria-label`, còn ảnh được xem như biểu tượng trang trí đối với công nghệ hỗ trợ. Cách khác, với `<img>` thật, chỉ dùng `alt="Đến trang tìm kiếm"` trên ảnh và không dùng `aria-label` cũng thường đủ. **Chọn một chiến lược đặt tên rõ ràng**, tránh nhồi cùng thông điệp vào mọi thuộc tính.

### 6.3. `title` không phải phương án cứu hộ

~~~html
<!-- Không đạt mục tiêu tên rõ ràng theo cách đáng tin cậy -->
<a href="/tai-lieu" title="Tài liệu của khóa học">
  <img src="/icons/book.svg" alt="">
</a>
~~~

Một số công nghệ hoặc trình duyệt có thể dùng `title` làm tên dự phòng, nhưng tooltip không dễ truy cập với cảm ứng và không phải cách đặt tên ổn định. Hãy đặt nội dung bằng chữ HTML, `alt` phù hợp trên ảnh duy nhất, hoặc nhãn ARIA khi thực sự cần.

## 7. Ví dụ hoàn chỉnh: danh sách tài nguyên có ảnh liên kết

Tình huống: trang thư viện tài liệu có ba mục, mỗi mục gồm thumbnail và tiêu đề dẫn đến cùng một URL. Người dùng cần nhận biết từng tài liệu và có thể mở bằng chuột, bàn phím hoặc trình đọc màn hình. Thumbnail ở ví dụ này chỉ minh họa cho tiêu đề.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thư viện học HTML</title>
    <link rel="stylesheet" href="/assets/library.css">
  </head>

  <body>
    <a href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <a href="/" class="brand">
        <img
          src="/media/brand-mark.svg"
          alt=""
          width="40"
          height="40">
        <span>Học Web</span>
      </a>

      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/khoa-hoc">Khóa học</a></li>
          <li><a href="/thu-vien" aria-current="page">Thư viện</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Thư viện học HTML</h1>
      <p>Chọn một chủ đề để xem hướng dẫn chi tiết.</p>

      <ul class="resource-list">
        <li>
          <a href="/html/cau-truc" class="resource-link">
            <img
              src="/media/cau-truc.jpg"
              alt=""
              width="240"
              height="135"
              loading="lazy">
            <span>Cấu trúc tài liệu HTML</span>
          </a>
        </li>
        <li>
          <a href="/html/ket-noi" class="resource-link">
            <img
              src="/media/lien-ket.jpg"
              alt=""
              width="240"
              height="135"
              loading="lazy">
            <span>Liên kết và điều hướng</span>
          </a>
        </li>
        <li>
          <a href="/html/anh" class="resource-link">
            <img
              src="/media/hinh-anh.jpg"
              alt=""
              width="240"
              height="135"
              loading="lazy">
            <span>Hình ảnh trong HTML</span>
          </a>
        </li>
      </ul>

      <p>
        Nếu gặp vấn đề khi tải ảnh, vẫn có thể mở
        tài liệu bằng tên liên kết.
      </p>
    </main>

    <footer>
      <p>Thư viện ví dụ dành cho mục đích học tập.</p>
    </footer>
  </body>
</html>
~~~

**Phân tích ví dụ:**

1. Mỗi tài nguyên nằm trong **một liên kết duy nhất** chứa cả thumbnail và tên bài; vì thế người dùng bàn phím không phải Tab qua hai liên kết trùng URL.
2. `alt=""` hợp lý vì ảnh chỉ mang tính minh họa, còn tiêu đề trong `<span>` đã mô tả đích đến.
3. Logo có biểu tượng và tên “Học Web” trong cùng liên kết; đặt `alt=""` giúp tên truy cập không lặp.
4. Các thẻ `<a>` có `href` thật và các URL fragment/cơ chế điều hướng không phụ thuộc JavaScript.
5. `width` và `height` thể hiện kích thước nội tại của ảnh, giúp trình duyệt dự kiến tỉ lệ khung hình và giảm xê dịch bố cục trong nhiều ngữ cảnh.
6. `loading="lazy"` gợi ý trì hoãn tải thumbnail cho tới khi phù hợp; khả năng hỗ trợ và thời điểm tải tùy trình duyệt. Với ảnh quan trọng ở vùng nhìn đầu tiên, cần cân nhắc việc dùng lazy loading.
7. Đường dẫn minh họa như `/html/anh` và `/media/hinh-anh.jpg` phải được hệ thống thật phục vụ khi triển khai. Không có thuộc tính `alt` nào tự sửa được URL `src` hoặc `href` hỏng.

### CSS cải thiện trình bày, không tạo tên truy cập

Tùy chọn tạo stylesheet `/assets/library.css`:

~~~css
body {
  max-width: 70rem;
  margin-inline: auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

.brand,
.resource-link {
  display: inline-flex;
  align-items: center;
  gap: 0.75rem;
}

.resource-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
  gap: 1rem;
  padding-left: 1.25rem;
}

.resource-link {
  flex-direction: column;
  align-items: flex-start;
}

.resource-link img {
  display: block;
  max-width: 100%;
  height: auto;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

Khi `library.css` không tải, các mục vẫn xuất hiện như danh sách liên kết với chữ HTML và ảnh. Khi ảnh không tải, tên văn bản của từng tài liệu vẫn hiện; người dùng vẫn biết liên kết dẫn đi đâu. Khi JavaScript không tải, trang vẫn có thể điều hướng bằng các `href` thật. Đây là cách thiết kế **tăng cường lũy tiến** (*progressive enhancement*) đối với nội dung đa phương tiện.

## 8. Kiểm tra tên truy cập và khả năng dùng khi tải lỗi

### 8.1. Kiểm tra bằng mắt và bàn phím

1. Mở trang, nhấn **Tab** để di chuyển qua các liên kết. Mỗi mục tài nguyên có chỉ **một điểm dừng Tab** hay có hai liên kết ảnh/chữ trùng đích?
2. Nhấn **Enter** trên liên kết đang được lấy nét; có đi đến đúng URL không?
3. Xem các liên kết chỉ có biểu tượng: nếu không nhìn thấy icon, tên đích có còn đoán được từ văn bản thay thế hoặc nhãn thích hợp?
4. Thu nhỏ cửa sổ hoặc phóng to trang. Chữ bên cạnh ảnh có còn đọc được và không bị ảnh che?
5. Tắt stylesheet tác giả hoặc chặn `.css` trong **Network**. Nội dung, văn bản liên kết và thứ tự đọc có vẫn rõ ràng?
6. Chặn ảnh hoặc thử đường dẫn ảnh không tồn tại trên bản sao thử nghiệm. Liên kết có còn tên truy cập đủ ý nghĩa không?
7. Tắt/chặn JavaScript. Với các liên kết điều hướng cơ bản, `href` thật còn hoạt động hay không?

### 8.2. Kiểm tra với Accessibility Inspector

Trong DevTools, chọn phần tử `<a>` rồi xem bảng **Accessibility** hoặc trình xem cây tiếp cận (tên mục có thể khác nhau giữa trình duyệt). Kiểm tra **role**, **name** và nguồn tạo tên.

| Trường hợp | Tên truy cập mong muốn | Cần phát hiện |
| --- | --- | --- |
| Liên kết chỉ có ảnh `alt="Đến trang tìm kiếm"` | “Đến trang tìm kiếm” | `alt` rỗng khiến liên kết thiếu tên. |
| Ảnh `alt=""` cùng chữ “Cấu trúc HTML” | “Cấu trúc HTML” | Ảnh không thêm tên trùng lặp. |
| Ảnh `alt="Cấu trúc HTML"` cùng chữ y hệt | Có nguy cơ “Cấu trúc HTML Cấu trúc HTML” | Nên loại bỏ nội dung trùng ở `alt` nếu ảnh chỉ minh họa. |
| Logo icon `alt=""` cùng chữ “Học Web” | “Học Web” | Đừng lặp tên thương hiệu hai lần. |
| Liên kết có `aria-label` khác chữ hiển thị | Tên có thể bị thay thế bởi ARIA | Tên truy cập phải nhất quán với nhãn nhìn thấy. |

Nếu có trình đọc màn hình trên thiết bị kiểm thử, hãy dùng chức năng **liệt kê liên kết** hoặc điều hướng theo liên kết để nghe tên khi tách khỏi đoạn văn xung quanh. Người dùng có hiểu liên kết dẫn đi đâu không? Có nghe cùng cụm hai lần không? Sau đó kiểm tra theo thứ tự Tab và kích hoạt thực tế.

### 8.3. Mô phỏng ảnh hỏng và dùng DOM để tự kiểm tra

Ví dụ:

~~~html
<a href="/html/anh">
  <img src="/media/khong-ton-tai.png" alt="">
  <span>Hình ảnh trong HTML</span>
</a>
~~~

Dù trình duyệt không tải được ảnh, tên chữ “Hình ảnh trong HTML” vẫn nằm trong liên kết. Với liên kết chỉ chứa ảnh, nếu thiếu văn bản thay thế, tình huống tương tự sẽ làm mất đầu mối nhận biết đích.

Có thể kiểm tra nhanh những ảnh thiếu thuộc tính `alt` trong Console:

~~~js
const missingAlt = [...document.querySelectorAll("img")]
  .filter((img) => !img.hasAttribute("alt"));

console.table(
  missingAlt.map((img) => ({
    src: img.getAttribute("src"),
    parent: img.parentElement?.tagName
  }))
);
~~~

**Đây chỉ là kiểm tra cú pháp.** Nó không thể quyết định một ảnh nên có `alt=""` hay mô tả có nghĩa, cũng không đánh giá tên truy cập của liên kết có trùng hay không. Hai thuộc tính `alt=""` và **thiếu `alt`** là hai trường hợp cần phân biệt khi đánh giá HTML.

### 8.4. Khi ảnh hoặc URL không tải

| Lỗi | Hệ quả có thể xảy ra | Cách thiết kế |
| --- | --- | --- |
| Ảnh bị `404` hoặc mất kết nối | Hình không xuất hiện; có thể hiển thị biểu tượng ảnh hỏng. | Có văn bản liên kết hoặc `alt` chức năng phù hợp; không giấu tên trong ảnh. |
| CSS không tải | Bố cục thẻ và màu bị mất. | Giữ chữ, thứ tự đọc và liên kết trong HTML. |
| JavaScript lỗi | Menu hoặc card tạo bằng JS có thể không xuất hiện. | Xuất liên kết cơ bản bằng HTML khi có thể. |
| URL `href` không tồn tại | Nhấp được nhưng trang đích lỗi. | Kiểm tra route và phản hồi HTTP, sửa URL nguồn. |
| Ảnh có chữ thiếu `alt` | Người không nhìn thấy ảnh thiếu nội dung chính. | Viết chữ bằng HTML hoặc cung cấp nội dung thay thế đầy đủ. |
| Ảnh và chữ cùng tên nhưng là hai liên kết riêng | Hai điểm dừng Tab, người dùng nghe/tương tác lặp. | Gom cùng mục đích vào một liên kết khi phù hợp. |

Thành công của việc tải ảnh khác với **thành công của điều hướng**: `src` và `href` là hai URL có thể lỗi độc lập. Hãy kiểm tra cả hai trong tab Network và bằng kích hoạt thật.

## 9. Các lỗi thường gặp

**Lỗi 1 — Chỉ tả hình trong `alt` khi ảnh là liên kết.**

~~~html
<a href="/dang-ky">
  <img src="/icons/arrow.png" alt="Mũi tên sang phải">
</a>
~~~

Nếu mục đích là đăng ký, người dùng cần nghe “Đăng ký khóa học” hoặc tên đích tương tự, không chỉ nghe hình dạng mũi tên.

**Lỗi 2 — Lặp nguyên nhãn nhìn thấy vào `alt` trong cùng thẻ liên kết.**

~~~html
<a href="/tai-lieu">
  <img src="/icons/book.svg" alt="Tài liệu">
  <span>Tài liệu</span>
</a>
~~~

Nếu icon chỉ minh họa, sửa `alt=""` để liên kết có tên ngắn gọn.

**Lỗi 3 — Tách thumbnail và tiêu đề thành hai liên kết trùng URL.** Người dùng phải qua hai điểm dừng Tab và có thể nghe hai tên giống nhau. Thường nên dùng một thẻ `<a>` chứa cả ảnh và chữ.

**Lỗi 4 — Xóa mọi `alt` vì sợ lặp.** Ảnh chỉ có chức năng liên kết hoặc ảnh chứa thông tin quan trọng sẽ mất văn bản thay thế. Đánh giá từng ngữ cảnh, không áp dụng `alt=""` hàng loạt.

**Lỗi 5 — Dùng ảnh chứa chữ cho nhãn nút, tiêu đề và thông báo.** Khi ảnh lỗi hoặc người dùng cần tùy chỉnh chữ, thông tin khó truy cập. Ưu tiên văn bản HTML.

**Lỗi 6 — Dùng `title` thay `alt`.** Tooltip không phải phương án đáng tin cậy cho bàn phím, cảm ứng và trình đọc màn hình.

**Lỗi 7 — Đặt `aria-label` khác hoàn toàn với văn bản liên kết đang nhìn thấy.** Tên truy cập có thể không còn chứa nhãn nhìn thấy, làm người dùng khó xác định hoặc kích hoạt bằng giọng nói.

**Lỗi 8 — Sao chép `figcaption` nguyên văn vào `alt` theo thói quen.** Hai phần có mục đích khác nhau; chỉ lặp khi nội dung trùng thật sự cần thiết cho cách hiểu hình, còn đa số trường hợp nên bổ sung cho nhau.

**Lỗi 9 — Chỉ kiểm tra giao diện nhìn thấy.** Cần kiểm tra tên truy cập, điểm dừng Tab, ảnh hỏng và CSS/JS không tải; lỗi trùng tên có thể hoàn toàn không nhìn thấy trên màn hình.

**Lỗi 10 — Viết `alt` để nhồi từ khóa tìm kiếm hoặc tên tệp.** `alt="img-004-final.webp"` hay lặp hàng loạt từ khóa không giúp người dùng hiểu chức năng hoặc thông tin.

## 10. Bài tập thực hành

### Bài 1 — Chọn `alt` cho đúng ngữ cảnh

Xét các trường hợp:

1. Logo “Học Web” là nội dung duy nhất của liên kết `href="/"`.
2. Biểu tượng bánh răng nằm trong liên kết có chữ “Cài đặt tài khoản”.
3. Hình khóa học HTML được bọc liên kết có chữ “Học HTML” ngay bên cạnh, ảnh chỉ minh họa.
4. Hình giày có màu xanh/cam đặc trưng, bên cạnh có tiêu đề “Giày M1”, và màu sắc quan trọng với việc chọn hàng.
5. Banner chứa dòng chữ “Hạn nộp bài: 20/01/2027” nhưng không có văn bản nào khác nói về hạn nộp.

Hãy quyết định `alt` nên chứa thông tin gì (hoặc rỗng), và giải thích dựa trên ý nghĩa thông tin/chức năng và khả năng trùng tên.

### Bài 2 — Sửa tên truy cập lặp

Tìm vấn đề trong đoạn HTML và viết lại sao cho chỉ có **một liên kết** đến khóa học:

~~~html
<a href="/hoc/html">
  <img src="/media/html.png" alt="Học HTML">
</a>
<a href="/hoc/html">Học HTML</a>
~~~

Giả sử ảnh chỉ minh họa, giữ ảnh và chữ nhìn thấy, nhưng làm cho tên truy cập không lặp.

### Bài 3 — Thiết kế liên kết chỉ có ảnh

Một website có biểu tượng trang chủ và biểu tượng tìm kiếm, mỗi biểu tượng là một ảnh nằm trong liên kết riêng. Viết HTML để cả hai liên kết có tên truy cập rõ ràng. Giải thích vì sao `alt="Ngôi nhà"` và `alt="Kính lúp"` chưa mô tả chức năng tốt bằng tên đích.

### Bài 4 — Ảnh chứa chữ và nội dung thay thế

Bạn nhận một ảnh thông báo ghi:

> Lịch học: Thứ Ba, 19:00. Địa điểm: Phòng A2.

Hãy chọn một trong hai hướng:

- Viết thông báo bằng HTML với `<p>`, `<time>` và các phần tử phù hợp, không cần dùng ảnh chữ; hoặc
- Nếu ảnh bắt buộc được giữ, dùng `<img>` có `alt` truyền đạt đầy đủ thông tin thiết yếu và phần mô tả nhìn thấy thích hợp.

Giải thích điều gì xảy ra khi `src` ảnh bị lỗi.

### Bài 5 — Kiểm tra trên trình duyệt

Dùng ví dụ ở mục 7, sau đó:

1. Kiểm tra mỗi mục tài nguyên có một điểm dừng Tab.
2. Xem tên liên kết trong Accessibility Inspector hoặc một trình đọc màn hình.
3. Chặn ảnh và ghi lại nội dung vẫn hiển thị, tên truy cập vẫn công bố.
4. Chặn CSS và JavaScript; xác nhận liên kết vẫn có thể kích hoạt.
5. Thử thay `alt=""` của ảnh thumbnail bằng đúng tiêu đề bài, rồi quan sát tên truy cập có lặp không.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) `alt="Học Web — trang chủ"` hoặc tên có nghĩa tương đương; (2) `alt=""` vì chữ HTML đã cho biết chức năng; (3) `alt=""` khi ảnh chỉ minh họa; (4) cần truyền đạt phối màu qua mô tả `alt` hoặc văn bản HTML riêng, tránh trộn một tên liên kết dài lặp; (5) ưu tiên chuyển thông báo thành chữ HTML, nếu vẫn dùng ảnh thì `alt` cần nêu thời hạn minh họa.

**Bài 2 — Một cách sửa:**

~~~html
<a href="/hoc/html">
  <img src="/media/html.png" alt="" width="160" height="90">
  <span>Học HTML</span>
</a>
~~~

**Bài 3 — Một cách viết:**

~~~html
<a href="/">
  <img src="/icons/home.svg" alt="Về trang chủ">
</a>
<a href="/tim-kiem">
  <img src="/icons/search.svg" alt="Đến trang tìm kiếm">
</a>
~~~

**Bài 4:** Văn bản HTML đọc được ngay khi ảnh chưa tải. Nếu vẫn dùng ảnh chữ, `alt` có thể là “Lịch học: Thứ Ba, 19:00. Địa điểm: Phòng A2.”; khi ảnh lỗi, nội dung thay thế vẫn hỗ trợ công nghệ tiếp cận, còn cách hiển thị dự phòng cụ thể phụ thuộc trình duyệt.

**Bài 5:** Mỗi thẻ liên kết chứa một thumbnail `alt=""` và văn bản nên có tên truy cập lấy từ văn bản. Khi đổi `alt` thành đúng tên tiêu đề, tên truy cập có thể chứa hai bản giống nhau; vì vậy cần kiểm tra thực tế thay vì chỉ quan sát giao diện.

</details>

## Ghi nhớ

**Ảnh trong liên kết phải giúp người dùng hiểu đích đến hoặc chức năng**. Nếu liên kết chỉ có ảnh, hãy đặt tên có nghĩa qua `alt` hoặc cơ chế tên truy cập phù hợp. Nếu liên kết đã có văn bản đầy đủ và ảnh chỉ minh họa, `alt=""` thường giúp **tránh lặp tên**. Với ảnh chứa chữ, ưu tiên viết chữ HTML; khi phải giữ ảnh, cung cấp văn bản thay thế có nội dung tương đương. Kiểm tra trang bằng bàn phím, công nghệ hỗ trợ và cả khi ảnh/CSS/JavaScript không tải để bảo đảm nội dung và điều hướng vẫn sử dụng được.

## Tài liệu tham khảo

- [WHATWG HTML Standard — The img element](https://html.spec.whatwg.org/multipage/embedded-content.html#the-img-element)
- [WHATWG HTML Standard — Requirements for providing text to act as an alternative for images](https://html.spec.whatwg.org/multipage/images.html#alt)
- [W3C WAI — Images Tutorial: Functional Images](https://www.w3.org/WAI/tutorials/images/functional/)
- [W3C WAI — Images Tutorial: Images of Text](https://www.w3.org/WAI/tutorials/images/textual/)
- [W3C WAI — Images Tutorial: Decorative Images](https://www.w3.org/WAI/tutorials/images/decorative/)
- [W3C WAI — Images Tutorial: Informative Images](https://www.w3.org/WAI/tutorials/images/informative/)
- [MDN — HTML img element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img)
- [W3C WCAG 2.2 — Label in Name](https://www.w3.org/TR/WCAG22/#label-in-name)

