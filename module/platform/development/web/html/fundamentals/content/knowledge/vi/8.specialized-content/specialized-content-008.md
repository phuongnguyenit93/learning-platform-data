# figure, figcaption và nội dung có chú thích

Một trang học HTML thường có ảnh minh họa, sơ đồ, biểu đồ, đoạn mã, trích dẫn hoặc bảng dữ liệu. Các đơn vị này đôi khi cần **một chú thích riêng** để người đọc hiểu chúng là gì và liên hệ thế nào với nội dung xung quanh. HTML cung cấp cặp phần tử `<figure>` và `<figcaption>` để biểu đạt quan hệ đó ngay trong tài liệu.

Bài này thuộc chương **Nội dung chuyên biệt** của module **WEB_HTML**. Trong phạm vi xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận, chúng ta sẽ dùng figure/figcaption để tạo nhóm nội dung có chú thích, phân biệt chú thích với văn bản thay thế của ảnh, tổ chức tham chiếu và bảo đảm nội dung có ý nghĩa khi trình duyệt tải ảnh, video hoặc tài nguyên khác chậm hay gặp lỗi. Ngữ nghĩa này được xác định khi trình duyệt phân tích HTML và tạo DOM; CSS có thể thay đổi cách trình bày nhưng không phải nguồn gốc ý nghĩa của phần tử.

Sau bài học, bạn có thể:

- Nhận biết khi nào một nội dung nên được nhóm trong `<figure>` và khi nào chỉ cần phần tử thông thường.
- Dùng `<figcaption>` đúng vị trí để cung cấp chú thích cho một figure.
- Phân biệt nhiệm vụ của `alt`, `<figcaption>`, `<caption>`, `<title>` và tiêu đề `<h1>`–`<h6>`.
- Viết ví dụ có chú thích cho ảnh, sơ đồ, đoạn mã, video và dữ liệu dạng bảng mà không làm mất khả năng tiếp cận.
- Kiểm tra cấu trúc DOM, thứ tự đọc, nội dung thay thế và tình huống tài nguyên tải lỗi.

## 1. figure là đơn vị nội dung tương đối độc lập

`<figure>` biểu thị một đơn vị nội dung **tương đối độc lập**, thường được nhắc đến như một khối thống nhất từ phần nội dung chính. Đơn vị này có thể được di chuyển sang chỗ khác trong tài liệu mà vẫn giữ được ý nghĩa cơ bản, miễn liên kết/ngữ cảnh cần thiết còn rõ ràng. Nó có thể là ảnh, hình minh họa, sơ đồ, biểu đồ, khối mã nguồn, bảng hoặc trích dẫn.

`<figcaption>` cung cấp **chú thích hoặc chú giải** cho phần nội dung còn lại trong figure. Chú thích này có thể gọi tên hình, nêu bối cảnh hoặc giải thích một đặc điểm quan trọng; nó không bắt buộc chỉ là dòng chữ "Hình 1".

Ví dụ:

```html
<figure>
  <img
    src="/images/cau-truc-trang.png"
    alt="Sơ đồ gồm header ở trên, main ở giữa và footer ở dưới"
    width="640"
    height="360"
  >
  <figcaption>
    Hình 1. Bố cục ngữ nghĩa cơ bản của một trang HTML.
  </figcaption>
</figure>
```

Ở ví dụ này:

- `<figure>` nhóm ảnh và chú thích thành một đơn vị.
- `<img>` nhúng tệp ảnh; `alt` mô tả thông tin thiết yếu mà ảnh truyền đạt.
- `<figcaption>` cung cấp chú thích hiển thị, gọi tên nội dung và đặt nó vào ngữ cảnh.
- `width` và `height` phản ánh tỷ lệ/kích thước nội tại của ảnh, giúp trình duyệt dự trù không gian trước khi ảnh tải xong.

Nếu ảnh không tải được, chú thích vẫn là nội dung HTML được hiển thị; văn bản `alt` còn có thể giúp người dùng tiếp cận nội dung thay thế qua trình duyệt hoặc công nghệ hỗ trợ.

### 1.1. figure không đồng nghĩa với hình ảnh

Tên "figure" dễ khiến người mới nghĩ nó chỉ dành cho ảnh, nhưng phần tử này có thể bọc nhiều kiểu nội dung. Một đoạn mã được tham chiếu là "Ví dụ 1" hoặc một đoạn trích có nguồn và chú thích riêng cũng có thể là figure.

```html
<p>
  Cấu trúc liên kết trong Ví dụ 1 vẫn hoạt động nếu JavaScript không tải.
</p>

<figure id="vi-du-lien-ket">
  <pre><code>&lt;a href="/bai-hoc"&gt;Xem các bài học&lt;/a&gt;</code></pre>
  <figcaption>
    Ví dụ 1. Liên kết HTML sử dụng thuộc tính href thật.
  </figcaption>
</figure>
```

Phần tử `<pre>` bảo tồn cách xuống dòng và khoảng trắng của mã; `<code>` đánh dấu nội dung là mã máy tính. `<figure>` và `<figcaption>` chỉ thêm quan hệ giữa **đoạn mã và chú thích**. Không cần đưa mọi khối `<pre><code>` vào figure nếu chúng không cần được xem như đơn vị riêng có chú thích.

### 1.2. Không phải nội dung có hình đều cần figure

Một icon nhỏ cạnh nhãn "Đã xác minh", ảnh trang trí trong nền hoặc ảnh avatar trong một cụm thông tin ngắn **không tự động** cần figure. Nếu chỉ cần nhóm phần tử để bố cục, `<div>` có thể đúng hơn. Nếu một hình nằm trong liên kết hoặc nút, phải giữ ngữ nghĩa tương tác của liên kết/nút.

Ví dụ icon và nhãn:

```html
<div class="trang-thai">
  <img src="/icons/check.svg" alt="" width="18" height="18">
  <span>Đã xác minh</span>
</div>
```

Dấu kiểm chỉ lặp lại ý nghĩa của chữ nên `alt=""` giúp công nghệ hỗ trợ bỏ qua hình trang trí. Không cần thêm `<figcaption>` "Đã xác minh", vì đó không phải một hình minh họa độc lập cần chú thích.

## 2. Quy tắc cấu trúc của figure và figcaption

Mẫu đơn giản nhất:

```html
<figure>
  <!-- Nội dung chính của figure -->
  <figcaption>Chú thích cho nội dung trong figure.</figcaption>
</figure>
```

Những quy tắc quan trọng:

1. `<figcaption>` phải là **phần tử con trực tiếp** của `<figure>`. Nó không có tác dụng "chú thích figure" khi đặt lạc ra ngoài hoặc bị bọc trong một `<div>`.
2. Nếu có `<figcaption>`, nó phải là **phần tử con đầu tiên hoặc cuối cùng** của figure. Đặt trước nội dung chính hoặc đặt sau đều hợp lệ.
3. Một figure chỉ có **tối đa một** `<figcaption>`.
4. `<figcaption>` là **không bắt buộc**: figure có thể không có chú thích khi ngữ cảnh đã rõ. Tuy nhiên, nếu mục tiêu là một khối có chú thích, nên viết figcaption.
5. Nội dung chính không bắt buộc là một ảnh; có thể gồm nhiều phần liên quan, chẳng hạn biểu đồ và phần mô tả ngắn.
6. Thứ tự trong HTML là thứ tự đọc quan trọng; không nên dùng CSS thay đổi mạnh thứ tự thị giác khiến chú thích bị tách khỏi nội dung mà nó giải thích.

Hai vị trí hợp lệ:

```html
<!-- Chú thích trước nội dung -->
<figure>
  <figcaption>Hình 2. Các thành phần của DOM.</figcaption>
  <img src="/images/dom.png"
       alt="Nút html có hai nhánh head và body" width="640" height="360">
</figure>

<!-- Chú thích sau nội dung -->
<figure>
  <img src="/images/dom.png"
       alt="Nút html có hai nhánh head và body" width="640" height="360">
  <figcaption>Hình 2. Các thành phần của DOM.</figcaption>
</figure>
```

Hai khối trên minh họa **hai phương án thay thế**, không phải đề nghị đặt hai hình giống nhau trong cùng một trang. Thông thường, đặt chú thích sau ảnh phù hợp với cách người đọc quan sát hình rồi đọc lời giải thích; đặt trước cũng hợp lệ khi nội dung cần được giới thiệu trước.

Ví dụ **không đúng vị trí**:

```html
<!-- Chưa đúng: figcaption không phải con trực tiếp của figure. -->
<figure>
  <img src="/images/dom.png" alt="Sơ đồ các nhánh DOM">
  <div>
    <figcaption>Hình 2. Sơ đồ DOM.</figcaption>
  </div>
</figure>

<!-- Chưa đúng: figcaption nằm giữa các nội dung cùng cấp. -->
<figure>
  <img src="/images/phan-a.png" alt="Sơ đồ phần A">
  <figcaption>Hình 3. Hai phần của mô hình.</figcaption>
  <img src="/images/phan-b.png" alt="Sơ đồ phần B">
</figure>
```

Sửa bằng cách để figcaption là con trực tiếp ở đầu/cuối figure. Nếu các ảnh cần chú thích **riêng biệt**, cân nhắc chia thành hai figure riêng hoặc dùng một chú thích chung và mô tả từng ảnh đầy đủ.

## 3. Phân biệt chú thích và văn bản thay thế của ảnh

Hai thứ dễ bị nhầm nhất là `alt` và `<figcaption>`.

| Thành phần | Gắn với | Vai trò |
| --- | --- | --- |
| `alt` của `<img>` | Chính ảnh | Văn bản thay thế truyền đạt ý nghĩa hoặc chức năng của **ảnh** khi người dùng không nhìn thấy ảnh. |
| `<figcaption>` | Toàn bộ nội dung của figure | Chú thích/chú giải hiển thị, cho biết **khối nội dung** là gì và vì sao nó quan trọng. |
| `<caption>` | `<table>` | Tên hoặc chú thích cho **bảng dữ liệu**, đặt bên trong table theo đúng cấu trúc. |
| `<h1>`–`<h6>` | Cấu trúc tài liệu | Tiêu đề xác lập **phân cấp chủ đề** trong trang, không thay chú thích hình. |
| `<title>` trong `<head>` | Toàn tài liệu | Tên tài liệu cho tab/trình duyệt và ngữ cảnh truy cập, không phải chú thích ảnh. |

### 3.1. Viết alt và figcaption bổ sung cho nhau

Ví dụ ảnh quá trình học:

```html
<figure>
  <img src="/images/lop-hoc.jpg"
       alt="Ba học viên ngồi trước laptop, cùng xem một sơ đồ trên màn hình"
       width="800" height="520">
  <figcaption>
    Hình 4. Hoạt động thực hành nhóm trong buổi học về DOM.
  </figcaption>
</figure>
```

`alt` mô tả điều có trong ảnh; `figcaption` đặt ảnh vào bối cảnh buổi học. Hai nội dung phối hợp, không lặp nguyên văn.

Ví dụ viết chưa tốt:

```html
<figure>
  <img src="/images/lop-hoc.jpg" alt="Hình 4. Hoạt động thực hành nhóm">
  <figcaption>Hình 4. Hoạt động thực hành nhóm</figcaption>
</figure>
```

Người dùng công nghệ hỗ trợ có thể nghe lại cùng một cụm hai lần, trong khi vẫn không biết ảnh thể hiện điều gì. Cần cân nhắc **mục đích của ảnh trong ngữ cảnh** thay vì sao chép figcaption sang alt.

### 3.2. Khi nào alt có thể rỗng?

Nếu hình chỉ mang tính trang trí và **mọi thông tin cần thiết đã được cung cấp đầy đủ qua nội dung gần đó**, `alt=""` có thể hợp lý. Nhưng **không** đặt `alt=""` cho tất cả ảnh nằm trong figure chỉ vì đã có figcaption.

Ví dụ ảnh trang trí cho lời mở đầu, không truyền tải dữ liệu hay thông tin riêng:

```html
<figure>
  <img src="/images/hoa-van.svg" alt="">
  <figcaption>Một họa tiết trang trí cho phần mở đầu bài học.</figcaption>
</figure>
```

Trường hợp này vẫn cần xem lại có nên dùng figure hay không: nếu hình chỉ là trang trí thuần túy, một `<img alt="">` hoặc ảnh nền CSS thường là đủ. Figure hữu ích khi bản thân khối nội dung thật sự cần chú thích.

### 3.3. Hình ảnh phức tạp cần nhiều hơn một câu alt

Một sơ đồ hoặc biểu đồ nhiều dữ kiện không thể được thay thế đầy đủ bằng một câu alt rất dài. Thực hành tốt là:

- Dùng alt ngắn để nhận diện **loại hình và thông điệp chính**.
- Dùng figcaption nêu bối cảnh hoặc kết luận quan trọng.
- Đặt thêm bản mô tả bằng văn bản, danh sách hoặc bảng dữ liệu ở gần, để người dùng có thể tiếp cận **mọi dữ kiện**.
- Khi cần, liên kết hình với mô tả dài bằng `aria-describedby` trỏ tới ID của nội dung mô tả; tránh mô tả trùng lặp không cần thiết.

Ví dụ:

```html
<figure>
  <img src="/images/bieu-do-thoi-gian.png"
       alt="Biểu đồ cột: thời lượng học biểu mẫu cao hơn cấu trúc trang"
       aria-describedby="du-lieu-thoi-luong"
       width="640" height="360">
  <figcaption>
    Hình 5. So sánh thời lượng các chủ đề trong khóa học.
  </figcaption>
</figure>

<p id="du-lieu-thoi-luong">
  Cấu trúc trang: 60 phút. Biểu mẫu: 90 phút.
  Nội dung đa phương tiện: 60 phút.
</p>
```

`aria-describedby` cho phép liên hệ hình với phần mô tả chi tiết. Phần văn bản luôn hiện ngay trong HTML, nên khi ảnh lỗi hoặc người đọc không dùng công nghệ hỗ trợ, dữ liệu vẫn có thể được đọc.

## 4. Chú thích cho biểu đồ, bảng và mã nguồn

### 4.1. Biểu đồ có dữ liệu thay thế

Nếu biểu đồ được nhúng như ảnh, figcaption không đủ để chuyển tải mọi giá trị. Có thể đặt một bảng dữ liệu ngay sau figure:

```html
<section aria-labelledby="thoi-luong">
  <h2 id="thoi-luong">Thời lượng học theo chủ đề</h2>

  <figure id="bieu-do-thoi-luong">
    <img src="/images/thoi-luong.png"
         alt="Biểu đồ: biểu mẫu dài nhất, 90 phút; hai chủ đề còn lại 60 phút"
         width="640" height="320">
    <figcaption>
      Hình 6. Thời lượng dự kiến cho ba chủ đề; số liệu ở bảng dưới.
    </figcaption>
  </figure>

  <table>
    <caption>Số phút học của từng chủ đề</caption>
    <thead>
      <tr>
        <th scope="col">Chủ đề</th>
        <th scope="col">Số phút</th>
      </tr>
    </thead>
    <tbody>
      <tr><th scope="row">Cấu trúc trang</th><td>60</td></tr>
      <tr><th scope="row">Biểu mẫu</th><td>90</td></tr>
      <tr><th scope="row">Đa phương tiện</th><td>60</td></tr>
    </tbody>
  </table>
</section>
```

Bảng có `<caption>` của riêng nó; figure có `<figcaption>` của riêng hình. Hai loại chú thích khác nhau về đối tượng mà chúng mô tả. Không cần bọc mọi bảng trong figure nếu bảng đã có caption phù hợp và không cần được tham chiếu như một hình độc lập.

### 4.2. Đoạn mã như một ví dụ có đánh số

```html
<p>Tham khảo Ví dụ 2 để thấy cách liên kết nhãn với trường nhập.</p>

<figure id="ma-label">
  <pre><code>&lt;label for="email"&gt;Địa chỉ email&lt;/label&gt;
&lt;input id="email" name="email" type="email"&gt;</code></pre>
  <figcaption>
    Ví dụ 2. Trường nhập email có nhãn liên kết bằng for và id.
  </figcaption>
</figure>
```

Khi muốn hiện mã HTML **như văn bản**, ký tự `<` phải được escape thành `&lt;` và `>` có thể viết `&gt;` để tránh trình duyệt phân tích các thẻ thay vì hiển thị chúng. `<pre>`/`<code>` làm rõ đây là mã minh họa; figcaption giải thích ví dụ.

Đừng dùng `<figure>` thay cho các phần tử chuyên dụng. Một đoạn trích dẫn vẫn nên dùng `<blockquote>` khi cần biểu đạt đoạn trích dài, dù blockquote có thể nằm bên trong figure nếu cần chú thích riêng.

### 4.3. Trích dẫn có chú giải

```html
<figure>
  <blockquote cite="https://example.org/tai-lieu">
    <p>Hãy ưu tiên nội dung dễ đọc ngay từ HTML.</p>
  </blockquote>
  <figcaption>
    Một nguyên tắc minh họa trong tài liệu hướng dẫn nội bộ.
  </figcaption>
</figure>
```

URL trong `cite` ở đây là **địa chỉ minh họa**, không phải nguồn trích dẫn thật. Khi viết nội dung xuất bản, phải dẫn nguồn chính xác và không gán lời nói cho tác giả chưa được xác minh. `<blockquote>` diễn đạt ngữ nghĩa của đoạn trích; `<figcaption>` bổ sung bối cảnh cho khối ví dụ. Không dùng figure chỉ để làm văn bản trích dẫn có viền đẹp.

## 5. Figure với nội dung đa phương tiện

Figure có thể bọc video hoặc ảnh minh họa của một nội dung đa phương tiện. Tuy nhiên, **figcaption không thay thế phụ đề, bản chép lời hay mô tả âm thanh** khi các phương án đó cần thiết cho khả năng tiếp cận.

```html
<figure>
  <video controls preload="metadata" width="640" height="360"
         poster="/media/anh-dai-dien.jpg">
    <source src="/media/huong-dan-dom.mp4" type="video/mp4">
    <track kind="captions"
           src="/media/huong-dan-dom.vi.vtt"
           srclang="vi"
           label="Phụ đề tiếng Việt"
           default>
    Trình duyệt của bạn không hỗ trợ phần tử video.
  </video>
  <figcaption>
    Video 1. Minh họa cách trình duyệt xây dựng cây DOM từ HTML.
    <a href="/media/huong-dan-dom-transcript.html">
      Đọc bản chép lời video
    </a>.
  </figcaption>
</figure>
```

Trong ví dụ này:

- `<video controls>` dùng điều khiển phát có sẵn của trình duyệt.
- `<source>` chỉ tệp video, `<track kind="captions">` chỉ tệp phụ đề đồng bộ; các tệp phải tồn tại thật khi triển khai.
- Liên kết bản chép lời là một đường truy cập nội dung khác, hữu ích khi người dùng không xem hoặc không nghe video.
- `<figcaption>` gọi tên và giới thiệu video; nó **không** truyền đạt toàn bộ lời nói trong video.

Văn bản dự phòng bên trong video được dùng khi trình duyệt không hỗ trợ phần tử video; nếu trình duyệt hỗ trợ video nhưng tệp tải lỗi, cách hiển thị lỗi có thể khác. Vì vậy, liên kết bản chép lời **độc lập** là phương án thực tế tốt hơn cho việc đọc nội dung khi video gặp lỗi.

Nếu dùng `<iframe>` để nhúng nội dung, phần tử iframe nên có `title` mô tả nội dung khung. Một figcaption bên ngoài không chắc thay thế được tên iframe đối với công nghệ hỗ trợ.

## 6. Figure trong cấu trúc tài liệu: tiêu đề và tham chiếu

Figure thường là một phần của `<article>` hoặc `<section>`, nhưng nó **không thay thế** chức năng của các phần tử cấu trúc trang đó.

```html
<article>
  <h1>Cách trình duyệt xử lý HTML</h1>
  <p>
    Trình duyệt phân tích cú pháp để tạo DOM.
    Sơ đồ ở <a href="#so-do-dom">Hình 7</a> tóm tắt quan hệ cơ bản.
  </p>

  <section aria-labelledby="dom-title">
    <h2 id="dom-title">Cây DOM</h2>

    <figure id="so-do-dom">
      <img src="/images/dom-tree.svg"
           alt="html có hai nhánh head và body; body chứa main"
           width="640" height="360">
      <figcaption>
        Hình 7. Ví dụ một cây DOM đơn giản.
      </figcaption>
    </figure>
  </section>
</article>
```

Ở đây:

- `<article>` là bài viết có thể đứng độc lập.
- `<section>` nhóm chủ đề "Cây DOM"; `<h2>` là tiêu đề của mục.
- `<figure>` nhóm sơ đồ và chú thích.
- `id="so-do-dom"` tạo đích cho liên kết `href="#so-do-dom"`. Trình duyệt có thể cuộn đến figure ngay cả khi JavaScript bị tắt.

### 6.1. Tên hình và số thứ tự

Một quy ước như "Hình 1", "Bảng 1" hoặc "Ví dụ 2" có thể được viết trực tiếp trong figcaption để người đọc và trình đọc màn hình nhận diện nhất quán. Nếu nội dung có nhiều hình và thay đổi thường xuyên, người viết có thể dùng công cụ tạo số thứ tự khi xây dựng tài liệu, nhưng **văn bản chú thích có ý nghĩa vẫn cần có trong HTML được phân phối**.

Đừng để toàn bộ thông tin cần thiết chỉ nằm trong CSS `::before` hay `counter()`, vì CSS có thể bị tắt và nội dung do CSS tạo không phải lúc nào cũng được trình đọc màn hình công bố nhất quán. Có thể dùng CSS để trang trí số thứ tự khi bản thân chú thích vẫn rõ nghĩa.

### 6.2. Có cần aria-label/aria-labelledby trên figure?

Các trình duyệt và công nghệ hỗ trợ hiện đại thường có thể nhận diện figure và liên hệ chú thích của `<figcaption>` với nó trong cây tiếp cận. Vì vậy, với figure đã có figcaption mô tả rõ, **thường không cần gắn thêm `role="figure"` hay `aria-label`**.

Nếu một figure không có figcaption nhưng phải được công bố với tên riêng cho công nghệ hỗ trợ, có thể cân nhắc `aria-label` hoặc `aria-labelledby` phù hợp. Tuy vậy, nếu người dùng nhìn thấy figure cần một chú thích thì thêm `<figcaption>` hiển thị thường là giải pháp minh bạch hơn. Đừng dùng ARIA để bù cho chú thích bằng chữ bị thiếu.

Không tự đặt mọi figure thành `role="group"` hoặc thêm nhiều tên lặp lại; hãy kiểm tra thực tế với công cụ tiếp cận khi giao diện phức tạp.

## 7. Trình duyệt tạo DOM và tải tài nguyên của figure

Khi trình duyệt nhận dữ liệu HTML, nó phân tích lần lượt các thẻ và xây dựng DOM. `<figure>`, `<img>`, `<figcaption>` là các nút có quan hệ cha–con; thông tin chú thích đã có từ HTML trước khi JavaScript chạy.

Ví dụ cây DOM rút gọn:

```text
article
└── figure#so-do-dom
    ├── img
    └── figcaption
        └── "Hình 7. Ví dụ một cây DOM đơn giản."
```

Trong khi HTML được phân tích, trình duyệt có thể tải `src` của ảnh, video và các tài nguyên khác. Việc tải chúng có thể hoàn thành sau khi phần văn bản của trang đã xuất hiện. Bởi vậy, chú thích **phải là văn bản HTML thật**, tránh tình huống chú thích chỉ được chèn vào sau khi một script tải xong.

### 7.1. Phương án giảm xê dịch bố cục khi ảnh tải chậm

```html
<figure class="minh-hoa">
  <img src="/images/so-do-dom.png"
       alt="Sơ đồ các phần tử html, head và body"
       width="960"
       height="540"
       loading="lazy">
  <figcaption>Hình 8. Ví dụ về cấu trúc DOM.</figcaption>
</figure>
```

```css
.minh-hoa {
  margin: 1.5rem 0;
  max-width: 100%;
}
.minh-hoa img {
  display: block;
  max-width: 100%;
  height: auto;
}
.minh-hoa figcaption {
  margin-top: 0.5rem;
  color: #333;
  line-height: 1.5;
}
```

- `width` và `height` cho phép trình duyệt suy ra tỷ lệ ảnh trước khi tải.
- CSS `max-width: 100%` và `height: auto` làm ảnh co theo khung chứa mà không bị méo.
- `loading="lazy"` có thể trì hoãn tải ảnh chưa gần vùng nhìn thấy. Không nên dùng tùy tiện với ảnh đặc biệt quan trọng xuất hiện ngay đầu màn hình; việc lazy-load còn tùy trình duyệt.
- Khi CSS lỗi, hình và figcaption vẫn hiện theo kiểu mặc định; bố cục có thể kém đẹp nhưng ý nghĩa không mất.

### 7.2. picture và ảnh thay thế

`<picture>` cho phép cung cấp nhiều nguồn ảnh phù hợp với kích thước màn hình hoặc định dạng được hỗ trợ:

```html
<figure>
  <picture>
    <source type="image/avif" srcset="/images/so-do.avif">
    <source type="image/webp" srcset="/images/so-do.webp">
    <img src="/images/so-do.png"
         alt="Sơ đồ html chứa head và body; body chứa main"
         width="800" height="450">
  </picture>
  <figcaption>Hình 9. Sơ đồ cấu trúc trang.</figcaption>
</figure>
```

`<picture>` không thay `<figure>`: picture chọn nguồn ảnh, còn figure nhóm nội dung với chú thích. Thẻ `<img>` bên trong picture vẫn cần `alt` phù hợp. Trình duyệt thường chọn nguồn dựa trên loại ảnh và điều kiện media, nhưng **không thể mặc định** rằng khi một tệp được chọn trả lỗi 404, trình duyệt sẽ tự chuyển sang mọi tệp khác. Các URL đều cần được kiểm tra.

### 7.3. Nếu tài nguyên không tải

| Sự cố | Điều vẫn có thể hoạt động | Cần làm gì |
| --- | --- | --- |
| Ảnh trả 404 hoặc bị chặn | Figcaption và văn bản khác vẫn tồn tại trong DOM; alt cung cấp nội dung thay thế phù hợp. | Kiểm tra đường dẫn ảnh, quyền truy cập và mức đầy đủ của alt. |
| CSS tải lỗi | Figure và caption vẫn là các phần tử HTML có ý nghĩa, dù kiểu trình bày thay đổi. | Giữ thứ tự nội dung và chú thích rõ ràng ngay trong HTML. |
| JavaScript không chạy | Figure có sẵn trong HTML vẫn hiển thị; liên kết đến `id` vẫn hoạt động. | Không phụ thuộc script để tạo nội dung hoặc chú thích thiết yếu. |
| Video không tải/phát được | Figcaption có thể giới thiệu nội dung, liên kết bản chép lời vẫn đọc được nếu được cung cấp. | Thêm bản chép lời/đường truy cập nội dung khác và kiểm tra URL. |
| Mạng chậm | Văn bản và chú thích có thể xuất hiện trước tệp đa phương tiện; trình duyệt có thể hiển thị ảnh sau. | Chừa chỗ cho ảnh và giữ văn bản thay thế/bản mô tả gần figure. |
| Đường dẫn bản chép lời lỗi | Người dùng mất một kênh truy cập nội dung. | Kiểm tra tệp thay thế như kiểm tra chính ảnh/video. |

Figure cải thiện cấu trúc, **không tự tạo cơ chế offline**. Nếu người dùng hoàn toàn mất mạng, các tài nguyên chưa được lưu cục bộ vẫn không tải được; tùy yêu cầu sản phẩm, cần giải pháp lưu trữ/cache riêng.

## 8. Khả năng tiếp cận: những việc cần kiểm tra

Một figure đúng cú pháp vẫn có thể khó tiếp cận nếu ảnh, màu sắc, lời mô tả hoặc thứ tự nội dung chưa hợp lý.

1. **Đọc độc lập:** Nếu tách figure khỏi đoạn văn bao quanh, người đọc có hiểu nội dung chính và chú thích không? Nếu không, bổ sung bối cảnh cần thiết.
2. **Alt có ý nghĩa:** Với ảnh chứa thông tin, alt phải truyền đạt nội dung quan trọng. Không tự sao chép nguyên figcaption vào alt.
3. **Chú thích bằng chữ:** Viết figcaption hiển thị, dễ đọc; không dùng mỗi một icon hoặc chỉ dựa vào màu để diễn đạt.
4. **Dữ liệu phức tạp:** Cung cấp bảng/danh sách/mô tả dài khi ảnh chỉ là cách trực quan hóa nhiều dữ liệu.
5. **Vị trí trong DOM:** Đặt figure gần đoạn văn liên quan; tránh dùng CSS đảo thứ tự khiến người đọc thấy chú thích ở xa hình.
6. **Đa phương tiện:** Video có nội dung lời nói cần phụ đề phù hợp; bản chép lời hoặc phương án thay thế đáp ứng nhu cầu khác nhau.
7. **Liên kết và bàn phím:** Nếu figcaption chứa liên kết, liên kết phải có `href` thật, tên rõ và có thể truy cập bằng bàn phím. `<figure>` không tự là điều khiển có thể nhấp.
8. **Kiểm tra thực tế:** Duyệt bằng bàn phím, phóng to trang, thử trình đọc màn hình nếu có và chặn tải ảnh/video trong DevTools.

Đừng gắn `tabindex="0"` vào mọi figure chỉ để khiến chúng nhận focus. Nếu figure không cần thao tác, thêm điểm dừng Tab thường gây rối cho người dùng bàn phím.

## 9. Những lỗi thường gặp và cách sửa

| Cách làm chưa phù hợp | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng figure cho mọi khung bố cục | Tạo ngữ nghĩa không phản ánh nội dung | Dùng `<div>` cho lớp bọc thuần trình bày. |
| Đặt figcaption ngoài figure | Chú thích không được gắn đúng với nội dung | Đặt figcaption làm con trực tiếp đầu hoặc cuối figure. |
| Bọc figcaption trong div | Vi phạm vị trí con trực tiếp của figure | Để figcaption ngang hàng với ảnh/mã/bảng. |
| Có hai figcaption trong cùng figure | Không đúng mô hình nội dung | Dùng một chú thích chung hoặc tách thành hai figure. |
| Chép y nguyên figcaption sang alt | Dễ gây lặp lời đọc, bỏ sót thông tin thị giác | Alt mô tả ý nghĩa ảnh, caption nêu tên/ngữ cảnh. |
| Dùng alt rỗng cho mọi ảnh có caption | Mất thông tin quan trọng với người không thấy ảnh | Cân nhắc alt theo mục đích thực tế của mỗi ảnh. |
| Dùng figcaption làm phụ đề video | Không cung cấp lời nói theo thời gian | Dùng track captions và bản chép lời khi cần. |
| Dùng figcaption thay caption của bảng thông thường | Bỏ qua tên bảng gắn trực tiếp với table | Đặt `<caption>` làm con đầu tiên của table khi bảng cần tên. |
| Dùng CSS tạo toàn bộ chú thích bằng `::after` | Chú thích có thể mất khi CSS lỗi và không luôn được công bố đầy đủ | Viết chú thích thực trong HTML. |
| Chỉ chèn figure qua JavaScript mà không có phương án khác | Nội dung chính mất khi script lỗi | Tạo nội dung cốt lõi trong HTML hoặc cung cấp đường truy cập dự phòng. |
| Chú thích chỉ ghi "Hình minh họa" | Không cho biết hình minh họa điều gì | Dùng chú thích có nội dung cụ thể. |

## 10. Thực hành: trang bài học có chú thích

**Bối cảnh:** Bạn đang xây dựng trang giới thiệu chương "HTML và DOM". Trang cần một ảnh sơ đồ DOM, một đoạn mã HTML được đánh số là "Ví dụ 1", và một bảng lịch học gồm hai dòng dữ liệu. Phần giới thiệu đề cập hình/sơ đồ bằng liên kết phân đoạn. Các hình ảnh thực tế có thể không tải được trong lúc thử nghiệm. Trang vẫn phải đọc được khi CSS/JavaScript bị tắt.

**Yêu cầu:**

1. Viết tài liệu có `<!doctype html>`, `<html lang="vi">`, `<meta charset="utf-8">`, `<title>`, `<main>` và một `<h1>` nêu chủ đề.
2. Đặt sơ đồ vào `<figure id="so-do-dom">`, chứa `<img>` với `src`, `alt`, `width`, `height` và `<figcaption>` mang chú thích "Hình 1. Sơ đồ cây DOM đơn giản".
3. Viết câu "Xem Hình 1" với liên kết `href="#so-do-dom"` trước figure.
4. Dùng một figure riêng cho khối `<pre><code>`; nội dung là ví dụ `<p>Xin chào HTML</p>` viết dưới dạng mã được escape. Caption của figure là "Ví dụ 1. Đoạn văn HTML".
5. Tạo bảng lịch học với `<table>`, `<caption>` và các tiêu đề cột `<th scope="col">`. Không cần dùng figure cho bảng nếu caption đã đầy đủ.
6. Đóng DevTools, thử chặn tệp ảnh hoặc đặt URL ảnh sai để xem liệu chú thích và văn bản thay thế còn ý nghĩa không. Sau đó tắt CSS và JavaScript, thử lại liên kết đến figure.

**Tự đánh giá bằng các câu hỏi:**

- Có thể chỉ ra vì sao sơ đồ là figure và bảng lịch học không nhất thiết phải bọc figure không?
- Nếu chỉ dùng `alt="Hình 1. Sơ đồ cây DOM đơn giản"`, người không thấy ảnh đã biết các nhánh của DOM chưa?
- `<figcaption>` nằm đúng vị trí đầu/cuối và là con trực tiếp của figure không?
- Khối mã được viết bằng `&lt;p&gt;` để trình duyệt hiển thị thẻ như văn bản chưa?
- Khi không tải được ảnh, người đọc còn biết hình biểu diễn điều gì nhờ alt, caption và phần mô tả không?
- Liên kết `href="#so-do-dom"` có đến đúng phần tử chứa hình không?

### Gợi ý tự đối chiếu

Với sơ đồ, một alt hữu ích có thể là: "Nút html chia thành head và body; body chứa main với h1 và p". Chú thích "Hình 1. Sơ đồ cây DOM đơn giản" đặt tên và ngữ cảnh nhưng không kể đủ các nhánh, nên alt và figcaption cần bổ sung cho nhau. Bảng có `<caption>` bên trong `<table>` để mang tên của bảng. Đoạn mã có thể được đặt trong figure riêng khi cần tham chiếu bằng số ví dụ. Với figure chú thích nằm cuối, cấu trúc đúng là nội dung chính rồi tới một `<figcaption>` trực tiếp trước `</figure>`.

## 11. Ghi nhớ và áp dụng

- `<figure>` nhóm **một đơn vị nội dung tương đối độc lập**; nội dung đó có thể là ảnh, mã nguồn, biểu đồ, video hoặc thành phần khác.
- `<figcaption>` chú thích **toàn bộ figure** và phải là phần tử con trực tiếp ở **đầu hoặc cuối** figure, tối đa một figcaption.
- `alt` của ảnh cung cấp **văn bản thay thế**, còn figcaption cung cấp **tên/bối cảnh hiển thị**; không được xem chúng là hai cách viết giống nhau.
- Bảng dữ liệu thông thường có thể dùng `<caption>` ngay bên trong table; các nội dung đa phương tiện vẫn cần phương án tiếp cận riêng như phụ đề hoặc bản chép lời.
- Tài liệu HTML ngữ nghĩa có chú thích bằng chữ, đường dẫn đúng và nội dung thay thế phù hợp sẽ dễ sử dụng hơn khi ảnh/video tải chậm hoặc lỗi, dù hình thức hiển thị thay đổi.

