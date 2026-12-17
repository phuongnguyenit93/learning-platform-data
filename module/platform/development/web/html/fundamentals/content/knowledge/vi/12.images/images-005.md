# `figure`, `figcaption` và phân biệt chú thích với văn bản thay thế

Trong chương **Hình ảnh** của **WEB_HTML**, một trang học tập, bài báo hoặc tài liệu kỹ thuật thường có ảnh minh họa kèm chú thích. HTML cung cấp `<figure>` để nhóm một nội dung minh họa thành đơn vị có thể tham chiếu, `<figcaption>` để đặt **chú thích hiển thị**, và thuộc tính `alt` trên `<img>` để cung cấp **văn bản thay thế cho hình ảnh theo vai trò của nó**. Ba thành phần có quan hệ với nhau nhưng không thay thế cho nhau.

Hiểu đúng sự khác biệt giúp xây dựng tài liệu HTML **có ngữ nghĩa, dễ tiếp cận**, hỗ trợ người dùng trình đọc màn hình và giữ được thông tin quan trọng khi ảnh chưa tải xong hoặc bị lỗi mạng. Người học cần biết khi nào hình ảnh là nội dung, khi nào chỉ là trang trí, và khi nào một biểu đồ đòi hỏi lời giải thích chi tiết hơn cả `alt` lẫn chú thích ngắn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả đúng vai trò của `<figure>`, `<figcaption>` và `alt` trên `<img>`.
- Viết một figure hợp lệ với chú thích ở vị trí phù hợp, hiểu rằng không phải ảnh nào cũng cần figure.
- Chọn văn bản thay thế theo **mục đích sử dụng hình**: mang thông tin, trang trí, liên kết/nút, sơ đồ hoặc biểu đồ.
- Tránh viết `alt` trùng lặp máy móc với `<figcaption>`, cũng như tránh dùng chú thích để thay cho `alt`.
- Thiết kế cách trình bày có thể đọc được khi hình ảnh tải chậm, lỗi hoặc bị vô hiệu hóa.
- Kiểm tra DOM, thuộc tính hình ảnh, nội dung thay thế và trải nghiệm với bàn phím/công nghệ hỗ trợ.

## 2. Phân biệt ba vai trò cơ bản

| Thành phần | Nằm ở đâu? | Vai trò chính | Ai nhận được thông tin? |
|---|---|---|---|
| `<img src="..." alt="...">` | Trong nội dung HTML | Chèn hình; `alt` cung cấp văn bản thay thế tùy mục đích hình. | Người dùng công nghệ hỗ trợ, hệ thống xử lý văn bản và một số tình huống ảnh không hiển thị. |
| `<figure>` | Bao nội dung minh họa như ảnh, sơ đồ, bảng hoặc đoạn mã | Nhóm một đơn vị nội dung tương đối độc lập, thường được tham chiếu từ phần văn bản xung quanh. | Cấu trúc trang, DOM và công nghệ hỗ trợ có thể nhận diện vùng figure. |
| `<figcaption>` | Là **phần tử con đầu tiên hoặc cuối cùng** của `<figure>` | Chú thích hoặc tiêu đề mô tả **toàn bộ figure**, hiển thị như nội dung trang. | Tất cả người đọc có thể thấy/đọc chú thích; công nghệ hỗ trợ cũng có thể sử dụng nó làm tên cho figure. |

Một câu hỏi giúp nhớ:

- **Không nhìn thấy ảnh, người đọc cần biết điều gì để hiểu nội dung hoặc thực hiện thao tác?** → Xem xét `alt`.
- **Người đọc đang nhìn vào hình và cần biết hình này là gì, liên quan đến phần nào hoặc lấy từ nguồn nào?** → Xem xét `<figcaption>`.
- **Hình và chú thích cần đứng cùng nhau thành một đơn vị có thể trích dẫn, đánh số hoặc tham chiếu?** → Xem xét `<figure>`.

Ví dụ:

```html
<figure>
  <img
    src="/images/quy-trinh-dang-ky.png"
    alt="Ba bước theo thứ tự: tạo tài khoản, xác minh email, hoàn tất hồ sơ"
    width="960"
    height="540">
  <figcaption>
    Hình 1. Sơ đồ các bước đăng ký tài khoản.
  </figcaption>
</figure>
```

`alt` diễn đạt **thông tin bên trong sơ đồ**: thứ tự ba bước. `<figcaption>` cung cấp **nhãn và bối cảnh** để người đọc nhận biết đó là sơ đồ gì. Nếu chỉ đặt `alt="Hình 1. Sơ đồ các bước đăng ký tài khoản"`, người không xem được ảnh sẽ mất thông tin về các bước mà sơ đồ muốn truyền đạt.

## 3. Cấu trúc đúng của `<figure>` và `<figcaption>`

`<figure>` là phần tử chứa nội dung minh họa có thể đứng tương đối độc lập với phần văn bản xung quanh, mặc dù vẫn liên quan đến nội dung chính. `<figcaption>` là chú thích hoặc tên của **cả figure**, chứ không nhất thiết chỉ cho một ảnh.

### 3.1. Vị trí và số lượng `<figcaption>`

Một `<figure>` chỉ có **tối đa một `<figcaption>`**. Nếu xuất hiện, `<figcaption>` phải là **phần tử con đầu tiên hoặc cuối cùng** của figure, theo cấu trúc nội dung HTML.

Hai cách viết hợp lệ:

```html
<!-- Chú thích ở cuối: thường thấy với ảnh -->
<figure>
  <img src="/images/giao-dien.png"
       alt="Thanh điều hướng gồm Trang chủ, Khóa học và Liên hệ">
  <figcaption>Hình 2. Thanh điều hướng mẫu.</figcaption>
</figure>

<!-- Chú thích ở đầu -->
<figure>
  <figcaption>Hình 3. Sơ đồ cấu trúc trang cơ bản.</figcaption>
  <img src="/images/cau-truc-trang.png"
       alt="Header ở trên cùng; main ở giữa; footer ở cuối">
</figure>
```

Một cách viết **không đúng cấu trúc**:

```html
<!-- Không nên: figcaption bị đặt giữa các nội dung con -->
<figure>
  <img src="/images/buoc-1.png" alt="Màn hình chọn tài khoản">
  <figcaption>Hướng dẫn bằng hai ảnh.</figcaption>
  <img src="/images/buoc-2.png" alt="Màn hình xác nhận email">
</figure>
```

Ở trường hợp này, nên đưa `<figcaption>` lên đầu hoặc xuống cuối, hoặc chia thành hai figure nếu hai hình có chú thích riêng và cần được trích dẫn độc lập.

### 3.2. Không phải ảnh nào cũng cần figure

Nếu một ảnh chỉ xuất hiện trong đoạn văn như một thành phần trực tiếp của nội dung, không cần tên/chú thích riêng, `<img>` có thể đứng độc lập:

```html
<p>
  Biểu tượng trạng thái:
  <img src="/icons/hoan-thanh.svg" alt="Hoàn thành" width="24" height="24">.
</p>
```

Nếu biểu tượng đã đi cùng chữ “Hoàn thành” ngay bên cạnh và không bổ sung thông tin gì mới, có thể dùng `alt=""` để tránh lặp. Quyết định phải dựa trên **ngữ cảnh cụ thể**, không dựa vào việc ảnh nhỏ hay lớn.

`<figure>` cũng không chỉ dành cho ảnh. Nó có thể nhóm một bảng, đoạn mã, sơ đồ SVG, video hoặc trích dẫn với chú thích:

```html
<figure>
  <pre><code>const greeting = "Xin chào";</code></pre>
  <figcaption>Ví dụ 1. Khai báo một hằng chuỗi JavaScript.</figcaption>
</figure>
```

Ở ví dụ này, `<figcaption>` giải thích toàn bộ đoạn mã; không tồn tại `alt` vì không có phần tử `<img>`.

### 3.3. Một figure có nhiều ảnh

Một figure có thể nhóm nhiều hình có **chung một chủ đề**:

```html
<figure>
  <img src="/images/truoc.jpg"
       alt="Trước cải tiến: dòng chữ sát mép và tương phản thấp">
  <img src="/images/sau.jpg"
       alt="Sau cải tiến: nội dung có khoảng cách thoáng và chữ rõ hơn">
  <figcaption>
    Hình 4. So sánh giao diện trước và sau khi cải thiện khả năng đọc.
  </figcaption>
</figure>
```

Chú thích mô tả **mối quan hệ so sánh** giữa hai hình; mỗi `alt` mô tả thông tin riêng của ảnh tương ứng. Nếu người đọc cần xem riêng từng ảnh ở các vị trí khác nhau trong tài liệu, có thể tách thành hai figure và đặt hai figcaption.

## 4. Văn bản thay thế `alt` là gì?

Thuộc tính `alt` trên `<img>` cung cấp cách thay thế hình ảnh bằng **văn bản phù hợp với chức năng và ý nghĩa của hình trong ngữ cảnh hiện tại**. Một mô tả tốt giúp người không xem được ảnh vẫn nhận được thông tin hoặc thực hiện chức năng tương đương.

```html
<img
  src="/images/phong-hoc.jpg"
  alt="Học viên ngồi theo nhóm, cùng nhìn vào màn hình trình chiếu">
```

Không phải lúc nào `alt` cũng cần mô tả mọi màu sắc, vật thể, góc chụp hoặc chi tiết nền. Hãy tập trung vào thông tin **mà trang đang dùng ảnh để truyền đạt**. Cùng một ảnh có thể cần cách viết alt khác trong một bài báo về kiến trúc phòng học, một trang giới thiệu khóa học hoặc một báo cáo về thiết bị trình chiếu.

### 4.1. Phép thử thay thế

Hãy giả sử `src` thất bại và chỉ còn nội dung xung quanh cùng alt:

1. Người đọc còn hiểu thông tin quan trọng trong đoạn này không?
2. Nếu ảnh là liên kết hay nút, người đọc có hiểu điều gì sẽ xảy ra khi kích hoạt không?
3. Nếu xóa ảnh hoàn toàn, phần văn bản bên cạnh đã cung cấp **đủ** thông tin hay chưa?
4. Alt có đang lặp lại nguyên văn chú thích mà không thêm thông tin, hoặc đang biến thành một đoạn mô tả quá dài không?

Không có một độ dài cứng phù hợp cho mọi ảnh. Alt nên **ngắn gọn theo mục đích**, còn bảng dữ liệu và diễn giải phức tạp thường cần nội dung văn bản riêng ở gần hình.

### 4.2. Các loại ảnh và hướng viết alt

| Vai trò của ảnh | Hướng xử lý alt | Ví dụ |
|---|---|---|
| Ảnh truyền đạt thông tin mới | Mô tả thông tin cần thiết hoặc nội dung quan trọng. | `alt="Ba hàng ghế xếp đối diện màn hình trình chiếu"` |
| Ảnh thuần trang trí, không bổ sung thông tin | Dùng `alt=""`. | Họa tiết nền, đường trang trí. |
| Ảnh vừa là liên kết | Alt chủ yếu mô tả **đích đến/chức năng của liên kết**. | `alt="Về trang chủ"` |
| Ảnh làm nhãn cho nút | Cần tên có thể truy cập diễn đạt **hành động**. | `alt="Tìm kiếm"` với `<input type="image">`, hoặc `aria-label` trên button. |
| Biểu đồ, sơ đồ nhiều dữ liệu | Alt tóm tắt chức năng/thông điệp chính; cung cấp dữ liệu hoặc giải thích chi tiết ở phần văn bản. | `alt="Biểu đồ cột so sánh số bài hoàn thành của ba lớp"`, kèm bảng dữ liệu. |
| Ảnh chứa chữ | Đảm bảo nội dung chữ cần thiết có thể nhận được dưới dạng văn bản. | `alt="Đăng ký trước ngày 20 tháng 12"` nếu chữ chỉ có trong ảnh. |
| Ảnh có chú thích nhìn thấy được | Alt và caption **bổ sung** cho nhau khi ảnh còn thông tin riêng. | Alt nêu chi tiết ảnh; caption nêu tên, ngữ cảnh hoặc nguồn. |

Nhiều trình duyệt và công nghệ hỗ trợ sẽ sử dụng alt khi không thể hiển thị hay đọc ảnh, nhưng cách trình bày thực tế khác nhau. Alt **không phải** chú thích hiển thị ngay dưới ảnh, cũng không phải văn bản hiện khi rê chuột. Thuộc tính `title` nếu được dùng cũng **không thay thế alt**, vì nội dung trong tooltip không đáng tin cậy cho bàn phím, thiết bị cảm ứng hoặc công nghệ hỗ trợ.

## 5. Chú thích `<figcaption>` khác `alt` như thế nào?

`<figcaption>` là **văn bản thật trong nội dung trang**, thường hiển thị gần hình để người đọc biết tên hình, số thứ tự, ý nghĩa tổng thể hoặc nguồn. Alt là **phương án thay thế** cho hình ảnh được dùng tùy ngữ cảnh.

Ví dụ hai nội dung bổ sung nhau:

```html
<figure>
  <img src="/images/ban-do-tuyen-01.png"
       alt="Tuyến 01 đi từ Bến A qua Công viên B đến Bệnh viện C"
       width="900" height="500">
  <figcaption>
    Hình 5. Lộ trình xe buýt tuyến 01 trong khu vực trung tâm.
  </figcaption>
</figure>
```

- **Alt:** thông tin cụ thể của sơ đồ mà người không thấy ảnh cần nắm được.
- **Figcaption:** đây là hình gì và nó thuộc bối cảnh nào trong tài liệu.

Ví dụ lặp thừa:

```html
<!-- Không tối ưu: hai nội dung giống hệt, không cung cấp thêm thông tin -->
<figure>
  <img src="/images/nha-tho.jpg" alt="Hình 6. Nhà thờ nhìn từ phía trước">
  <figcaption>Hình 6. Nhà thờ nhìn từ phía trước</figcaption>
</figure>
```

Khi alt và figcaption lặp nguyên văn, người dùng trình đọc màn hình có thể nghe nội dung tương tự nhiều lần. Hãy xem lại **vai trò của ảnh** và **mức độ thông tin trong chú thích** trước khi viết.

Ví dụ lựa chọn hợp lý khi chú thích đã chứa đủ thông tin và ảnh chỉ minh họa:

```html
<figure>
  <img src="/images/hoa-tiet-minh-hoa.svg" alt="">
  <figcaption>
    Hình 6. Họa tiết trang trí dùng để phân cách hai chương.
  </figcaption>
</figure>
```

Trong trường hợp này, chính nội dung caption đã cung cấp thông tin cần đọc; ảnh họa tiết không bổ sung nội dung. Nhưng **không áp dụng `alt=""` mặc định cho mọi ảnh có figcaption**. Nếu ảnh là bằng chứng, hình chụp thao tác, sơ đồ quy trình hoặc dữ liệu, người không xem được ảnh vẫn cần alt hoặc lời giải thích tương đương.

### 5.1. Không thay alt bằng `aria-label` trên figure một cách máy móc

Một figure có figcaption thường đã có cách đặt tên hợp lý. Gắn `aria-label` lên figure **không làm** nội dung của ảnh được thay thế đầy đủ. Với `<img>`, cách thông thường để cung cấp văn bản thay thế vẫn là `alt`. Nếu một figure có dữ liệu phức tạp, hãy đưa lời giải thích chi tiết vào văn bản, thay vì nhồi toàn bộ vào thuộc tính ARIA.

### 5.2. Chú thích ảnh không phải đoạn văn bao quanh được sao chép vào alt

Giả sử ngay trước hình đã có câu: “Hình dưới đây cho thấy quy trình xử lý đơn gồm ba bước”. Nếu ảnh hiển thị ba bước **Kiểm tra → Xác nhận → Bàn giao**, thì alt nên thể hiện các bước này, còn caption có thể chỉ là “Hình 7. Quy trình xử lý đơn”. Lặp cả câu mở đầu vào alt làm dài và giảm hiệu quả đọc.

## 6. Ảnh trang trí, ảnh chức năng và ảnh chứa chữ

### 6.1. Ảnh thuần trang trí

Với ảnh không thêm thông tin hoặc chức năng, dùng `alt=""` để các công nghệ hỗ trợ có thể bỏ qua:

```html
<section aria-labelledby="gioi-thieu">
  <img src="/images/hoa-van.svg" alt="">
  <h2 id="gioi-thieu">Giới thiệu khóa học</h2>
  <p>Khóa học giúp bạn làm quen với HTML có ngữ nghĩa.</p>
</section>
```

Đừng bỏ luôn thuộc tính `alt` khi hình là trang trí. **`alt=""` khác với không có `alt`**: giá trị rỗng cho biết hình được chủ ý xem là không cần văn bản thay thế, còn thiếu thuộc tính không thể hiện rõ quyết định đó và có thể khiến một số công cụ công bố tên file hay URL.

Nếu họa tiết hoàn toàn phục vụ bố cục, CSS `background-image` cũng có thể phù hợp. **Không dùng ảnh nền CSS để truyền đạt thông tin quan trọng**, vì nội dung đó có thể biến mất khi stylesheet không tải.

### 6.2. Ảnh là liên kết

Nếu hình là nội dung duy nhất bên trong một liên kết, alt cần diễn đạt **đích đến hoặc chức năng của liên kết**:

```html
<a href="/" aria-label="Về trang chủ">
  <img src="/images/logo.svg" alt="">
</a>
```
 
Ở cách viết này, tên liên kết đến từ `aria-label` và ảnh được đánh dấu trang trí. Một cách **đơn giản hơn** là dùng trực tiếp alt làm tên của liên kết:

```html
<a href="/">
  <img src="/images/logo.svg" alt="Về trang chủ">
</a>
```

Trong cả hai cách, người dùng cần nhận được tên liên kết có ý nghĩa như “Về trang chủ”. Nếu liên kết đã có chữ nhìn thấy được cùng ý nghĩa, ảnh bên cạnh có thể dùng `alt=""` để tránh lặp:

```html
<a href="/">
  <img src="/images/logo.svg" alt="" width="36" height="36">
  Trang chủ
</a>
```

Đừng viết `alt="logo"` nếu mục đích thực tế của ảnh là **đi về trang chủ** và không có tên liên kết nào khác. Tên ngữ nghĩa nên nói rõ hành động của liên kết.

### 6.3. Ảnh chứa văn bản quan trọng

Nếu ảnh chứa chữ mà người đọc cần nắm, hãy cung cấp chính nội dung chữ ở dạng có thể đọc:

```html
<img
  src="/images/thong-bao-thoi-han.png"
  alt="Hạn đăng ký: ngày 20 tháng 12, 17 giờ">
```

Tốt hơn, nếu có thể, hãy dùng **văn bản HTML thật** và CSS để trình bày thông báo, thay vì khóa toàn bộ chữ trong ảnh:

```html
<p><strong>Hạn đăng ký:</strong> ngày 20 tháng 12, 17 giờ.</p>
```

Văn bản thật có khả năng co giãn, chọn/copy, dịch và đọc bằng công nghệ hỗ trợ đáng tin cậy hơn. Ảnh chỉ nên mang những yếu tố thị giác thực sự cần thiết.

## 7. Biểu đồ và sơ đồ phức tạp cần nhiều hơn một dòng alt

Biểu đồ có thể có nhiều cột, nhãn, quan hệ hoặc kết luận. Alt thường không đủ chỗ để thay thế mọi dữ liệu. Cách tiếp cận hữu ích:

1. **Alt ngắn** nêu loại hình hoặc kết luận chính cần thiết.
2. **Figcaption** đặt tên, số hình và bối cảnh.
3. **Văn bản chi tiết hoặc bảng dữ liệu** ở gần để người không xem được biểu đồ vẫn truy cập được số liệu.

Ví dụ giả định về số bài tập hoàn thành:

```html
<figure>
  <img
    src="/images/hoan-thanh-bai-tap.png"
    alt="Biểu đồ cột: lớp C hoàn thành nhiều bài nhất, lớp A ít nhất"
    width="800" height="480">
  <figcaption>
    Hình 8. Số bài tập hoàn thành trong tuần của ba lớp A, B, C.
  </figcaption>
</figure>

<table>
  <caption>Dữ liệu của Hình 8: số bài tập hoàn thành</caption>
  <thead>
    <tr><th scope="col">Lớp</th><th scope="col">Số bài</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">A</th><td>12</td></tr>
    <tr><th scope="row">B</th><td>18</td></tr>
    <tr><th scope="row">C</th><td>24</td></tr>
  </tbody>
</table>

<p>
  Dữ liệu cho thấy lớp C hoàn thành gấp đôi số bài của lớp A
  (24 so với 12); lớp B nằm ở giữa với 18 bài.
</p>
```

Trong ví dụ này, số liệu ở bảng là dữ liệu minh họa. `alt` nêu **thông điệp tổng quan**, `<figcaption>` xác định đối tượng so sánh, bảng cung cấp **giá trị chính xác** và đoạn văn nêu kết luận. Đừng đặt toàn bộ bảng số liệu vào alt: thuộc tính này không thuận tiện để đọc hoặc điều hướng nhiều dòng.

Nếu hình chứa một sơ đồ quy trình có nhánh quyết định, hãy giải thích **trình tự và các nhánh** trong văn bản; không chỉ viết `alt="Sơ đồ quy trình"` rồi kỳ vọng người đọc nắm được logic.

## 8. Ảnh tải chậm hoặc bị lỗi: nội dung phải còn dùng được

Trình duyệt nhận HTML, tạo DOM và có thể tải ảnh **sau** khi phần văn bản xuất hiện. Nếu ảnh lớn, mạng chậm hoặc URL sai, người dùng không nên mất thông tin quan trọng của bài học.

### 8.1. Chừa chỗ bố cục và giữ tỷ lệ ảnh

Khai báo kích thước nội tại nếu biết và để CSS co giãn:

```html
<figure>
  <img
    src="/images/so-do-trang.png"
    width="960" height="540"
    alt="Header ở trên, main ở giữa, footer ở dưới">
  <figcaption>Hình 9. Ba vùng chính của một trang HTML.</figcaption>
</figure>
```

```css
figure {
  margin: 1rem 0;
}
figure img {
  max-width: 100%;
  height: auto;
}
figcaption {
  margin-top: 0.5rem;
}
```

Hai thuộc tính `width` và `height` trên `<img>` giúp trình duyệt xác định tỷ lệ khung hình trước khi ảnh tải, giảm nguy cơ dịch chuyển bố cục khi CSS tương thích. CSS `max-width: 100%` cho phép ảnh co lại trong vùng hẹp. Kích thước khai báo nên khớp tỷ lệ thực của ảnh, nếu không có thể gây lệch hoặc dịch chuyển ngoài ý muốn.

### 8.2. Dùng `loading` theo vị trí ảnh

```html
<img src="/images/anh-minh-hoa-buoc-4.png"
     alt="Bước 4: màn hình hiển thị thông báo hoàn tất"
     loading="lazy"
     width="800" height="450">
```

`loading="lazy"` gợi ý hoãn tải ảnh chưa gần vùng nhìn thấy, thường phù hợp với hình ở xa đầu trang. Không nên gắn `lazy` một cách máy móc cho hình quan trọng ngay đầu trang nếu việc trì hoãn sẽ làm chậm trải nghiệm. `loading` không thay cho alt, chú thích hay phần văn bản dự phòng.

### 8.3. Khi ảnh hoàn toàn không hiển thị

Giả sử trang hướng dẫn xác thực email có hình chụp màn hình nhưng người dùng chỉ xem được văn bản. Phần nội dung phải nêu được bước thực hiện:

```html
<section aria-labelledby="xac-minh">
  <h2 id="xac-minh">Xác minh email</h2>
  <p>
    Mở thư xác minh và chọn liên kết “Xác minh địa chỉ email”.
    Khi hoàn tất, trang hiển thị thông báo xác nhận.
  </p>
  <figure>
    <img
      src="/images/email-xac-minh.png"
      alt="Thư mẫu có nút liên kết mang nhãn Xác minh địa chỉ email"
      width="900" height="500">
    <figcaption>Hình 10. Ví dụ thư xác minh email.</figcaption>
  </figure>
</section>
```

Ngay cả khi `src` bị lỗi hoặc CSS không hoạt động, người đọc vẫn biết cần tìm và nhấn liên kết gì. Alt bổ sung cách nhận diện ảnh; **phần hướng dẫn chính là văn bản** thay vì chỉ nằm trong ảnh. Không nên chèn ảnh rồi dùng JavaScript để tạo toàn bộ lời hướng dẫn sau khi tải ảnh thành công.

## 9. Những lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây vấn đề? | Cách xử lý |
|---|---|---|
| Dùng `<figcaption>` bên ngoài `<figure>` | Mất quan hệ chú thích có cấu trúc với figure. | Đặt figcaption làm phần tử con đầu hoặc cuối của figure. |
| Có hai `<figcaption>` trong một figure | Không đúng mô hình nội dung figure. | Dùng một caption chung hoặc tách thành nhiều figure. |
| Cho rằng ảnh nào cũng bắt buộc có `<figure>` | Tạo cấu trúc không cần thiết. | Dùng `<img>` trực tiếp khi không cần nhóm/chú thích riêng. |
| `alt="hình ảnh"` cho mọi ảnh | Không thay thế được ý nghĩa hay chức năng của hình. | Mô tả theo ngữ cảnh, tập trung thông tin cần thiết. |
| `alt="ảnh đẹp màu xanh..."` cho ảnh hoàn toàn trang trí | Tạo tiếng ồn cho công nghệ hỗ trợ. | Dùng `alt=""` nếu thật sự trang trí. |
| Bỏ `alt` trên hình trang trí | Không thể hiện quyết định coi ảnh là trang trí; có thể gây công bố tên file. | Ghi `alt=""` tường minh. |
| Dùng `alt=""` cho biểu đồ chứa dữ liệu | Người không xem được ảnh có thể mất thông tin. | Thêm alt phù hợp và bảng/văn bản dữ liệu. |
| Alt và figcaption giống hệt nhau dù ảnh còn thông tin mới | Trùng lặp, trong khi thông tin cần thiết vẫn thiếu. | Alt nêu nội dung ảnh; caption nêu bối cảnh/tên hình. |
| Dùng thuộc tính `title` thay alt hoặc caption | Tooltip không thay thế đáng tin cậy cho nội dung truy cập được. | Ưu tiên `alt` cho ảnh và figcaption khi cần chú thích. |
| Hình là liên kết nhưng `alt="logo"` | Người dùng khó biết liên kết dẫn đi đâu. | Đặt tên liên kết theo chức năng, như “Về trang chủ”. |
| Đưa toàn bộ quy trình vào một hình chụp màn hình | Nội dung mất khi ảnh lỗi, khó đọc với công nghệ hỗ trợ. | Viết các bước bằng HTML thật, ảnh chỉ minh họa. |
| Chỉ dùng `background-image` cho thông tin quan trọng | Dữ liệu có thể biến mất nếu CSS không tải. | Dùng nội dung HTML và ảnh có alt phù hợp. |

## 10. Ví dụ hoàn chỉnh: một bài hướng dẫn có ảnh minh họa

Ví dụ này kết hợp cấu trúc trang ngữ nghĩa, hình kèm chú thích, văn bản thay thế và liên kết thao tác rõ ràng. Các URL hình chỉ là đường dẫn minh họa; khi triển khai cần cung cấp đúng tệp ở các đường dẫn đó.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kiểm tra cấu trúc trang HTML</title>
  <style>
    figure { margin: 1.25rem 0; }
    figure img { max-width: 100%; height: auto; }
    figcaption { margin-top: 0.4rem; }
    a:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Kiểm tra cấu trúc trang HTML</h1>
  </header>
  <main>
    <article>
      <h2>Ba vùng chính</h2>
      <p>
        Một trang thường có phần đầu (header), nội dung chính (main)
        và chân trang (footer). Dưới đây là hình minh họa vị trí
        tương đối của các vùng này.
      </p>
      <figure>
        <img
          src="/images/bo-cuc-trang.png"
          width="960" height="540"
          alt="Header ở trên cùng; main ở vùng giữa rộng nhất; footer ở cuối trang">
        <figcaption>
          Hình 1. Minh họa ba vùng của bố cục trang mẫu.
        </figcaption>
      </figure>
      <p>
        Khi thiết kế giao diện, hãy dùng các phần tử ngữ nghĩa
        để mô tả từng vùng, kể cả khi hình minh họa chưa tải xong.
      </p>
      <p>
        <a href="/huong-dan/cau-truc-trang">
          Đọc hướng dẫn cấu trúc trang HTML
        </a>
      </p>
    </article>
  </main>
  <footer>
    <p>Tài liệu học WEB_HTML.</p>
  </footer>
</body>
</html>
```

Ở ví dụ này, `<figcaption>` cho biết tên hình; `alt` truyền đạt vị trí các vùng. Người đọc vẫn nắm được ba vùng chính nhờ hai đoạn văn và cấu trúc HTML nếu tệp ảnh bị lỗi. Người dùng bàn phím có thể focus liên kết thật, không cần script để điều hướng. Trình duyệt vẫn có thể tạo DOM từ HTML trước khi ảnh được tải hoàn tất.

## 11. Bài tập thực hành

### Bài 1 — Chọn alt và figcaption

Một bài viết giới thiệu quy trình đặt lịch có sơ đồ gồm ba bước theo thứ tự: **Chọn ngày → Nhập thông tin → Xác nhận lịch**. Dưới hình cần hiển thị câu **“Hình 1. Quy trình đặt lịch trực tuyến.”**

Yêu cầu: viết `<figure>` với một `<img>` và `<figcaption>`; alt cần truyền đạt thông tin trong sơ đồ, tránh lặp nguyên văn chú thích. Giả sử hình nằm ở URL `/images/dat-lich.png`.

### Bài 2 — Xác định vai trò ảnh

Chọn cách viết alt cho từng trường hợp và giải thích:

1. Họa tiết hoa đặt giữa hai chương, không bổ sung thông tin.
2. Ảnh logo là **nội dung duy nhất** của liên kết dẫn về trang chủ.
3. Ảnh một biểu đồ có ba giá trị A = 12, B = 18, C = 24 và không có dữ liệu nào khác trong văn bản.
4. Ảnh chụp màn hình của email xác nhận, ngay bên trên đã có hướng dẫn đầy đủ bằng chữ.
5. Ảnh chân dung người viết trong bài giới thiệu tác giả, chú thích ghi “Nguyễn An — tác giả bài viết”.

Với trường hợp 3, nêu thêm cách bổ sung dữ liệu để người không xem được biểu đồ cũng hiểu số liệu.

### Bài 3 — Tìm lỗi cấu trúc

Đoạn mã sau có những điểm nào cần sửa?

```html
<figure>
  <img src="/images/ban-do.png" alt="hình ảnh">
  <figcaption>Hình 2. Các trạm trên tuyến xe buýt 01.</figcaption>
  <p>Thứ tự các trạm: A, B, C.</p>
  <figcaption>Nguồn: Bộ dữ liệu minh họa.</figcaption>
</figure>
```

Hãy chỉnh để figure có **một chú thích đúng vị trí**, alt giúp truyền đạt thông tin thực sự của sơ đồ và thông tin nguồn vẫn đọc được. Bạn có thể đưa nguồn vào figcaption hoặc đoạn văn gần figure.

### Bài 4 — Kiểm chứng khi ảnh gặp lỗi

Tạo trang HTML cho bài 1, rồi cố tình đổi `src` thành đường dẫn không tồn tại. Mở Developer Tools và thử:

- Kiểm tra thuộc tính `alt` và phần `<figcaption>` trong DOM.
- Quan sát liệu người đọc còn xác định được ba bước đặt lịch từ văn bản hay không.
- Kiểm tra bố cục trên màn hình hẹp nếu ảnh có `width`/`height` và CSS `max-width: 100%`.
- Bật/tắt CSS và xác định phần nào là **ý nghĩa HTML**, phần nào chỉ là **cách trình bày**.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:**

```html
<figure>
  <img
    src="/images/dat-lich.png"
    alt="Ba bước: Chọn ngày, Nhập thông tin, Xác nhận lịch">
  <figcaption>Hình 1. Quy trình đặt lịch trực tuyến.</figcaption>
</figure>
```

**Bài 2:** (1) `alt=""` vì chỉ trang trí. (2) `alt="Về trang chủ"` nếu logo là nội dung duy nhất trong liên kết, hoặc tên liên kết tương đương từ chữ/ARIA hợp lệ. (3) Alt nêu biểu đồ so sánh và kết luận chính; cung cấp bảng dữ liệu A=12, B=18, C=24 ở gần ảnh. (4) Alt ngắn theo thông tin ảnh còn bổ sung, hoặc `alt=""` nếu ảnh hoàn toàn lặp lại phần hướng dẫn và không cần để hiểu bước. (5) Cân nhắc `alt=""` nếu caption đã xác định đầy đủ tác giả và chân dung không truyền đạt thêm thông tin; nếu mô tả ảnh có mục đích riêng thì alt nên bổ sung điều đó.

**Bài 3:** Chỉ có một figcaption, đặt cuối figure; gộp nguồn vào cùng caption nếu muốn. Ví dụ:

```html
<figure>
  <img src="/images/ban-do.png"
       alt="Tuyến 01 đi qua ba trạm theo thứ tự A, B, C">
  <figcaption>
    Hình 2. Các trạm trên tuyến xe buýt 01.
    Nguồn: Bộ dữ liệu minh họa.
  </figcaption>
</figure>
```

**Bài 4:** Việc ảnh không tải thành công không làm biến mất các đoạn văn, caption hay cấu trúc figure trong DOM. Cách trình duyệt hiển thị alt khi ảnh lỗi có thể khác nhau, nên phần hướng dẫn quan trọng vẫn phải có bằng văn bản HTML. Kích thước và CSS giúp ổn định bố cục, không thay thế ngữ nghĩa của ảnh.

</details>

## 12. Ghi nhớ và tài liệu tham khảo

- `<figure>` nhóm nội dung minh họa có thể được tham chiếu; không phải mọi `<img>` đều cần figure.
- `<figcaption>` là **chú thích nhìn thấy được của toàn figure**; nếu có, đặt nó ở vị trí phần tử con đầu hoặc cuối và chỉ dùng một figcaption.
- `alt` trên `<img>` là **văn bản thay thế theo ý nghĩa/chức năng của ảnh**, không phải phiên bản sao chép máy móc của figcaption.
- Ảnh trang trí dùng `alt=""`; ảnh đóng vai trò liên kết cần tên liên kết có nghĩa; biểu đồ cần dữ liệu hoặc lời giải thích chi tiết bên ngoài hình.
- Giữ hướng dẫn và dữ liệu quan trọng trong **HTML có thể đọc được**, khai báo kích thước ảnh và kiểm tra khi mạng chậm hoặc ảnh không tải thành công.

Tài liệu tra cứu:

- [HTML Standard — The `figure` element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-figure-element)
- [HTML Standard — The `figcaption` element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-figcaption-element)
- [HTML Standard — Requirements for providing text to act as an alternative for images](https://html.spec.whatwg.org/multipage/images.html#alt)
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/)
- [MDN — `<img>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img)
