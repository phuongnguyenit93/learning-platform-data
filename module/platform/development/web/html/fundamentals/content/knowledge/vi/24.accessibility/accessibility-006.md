# Văn bản thay thế cho ảnh và thông tin ngoài văn bản

Trong mô-đun **WEB_HTML**, mục tiêu là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận: từ cấu trúc trang, siêu dữ liệu và liên kết đến bảng, biểu mẫu, hình ảnh và đa phương tiện. Trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên; có thời điểm ảnh chưa được tải hoặc tải thất bại. Nếu thông tin thiết yếu chỉ tồn tại trong một hình ảnh mà không có phương án tiếp cận tương đương, người dùng có thể mất hoàn toàn nội dung.

Ở chương **Khả năng tiếp cận**, bài học này tập trung vào **văn bản thay thế cho ảnh và các nội dung phi văn bản** (*text alternatives for non-text content*). Một ảnh có thể là thông tin, liên kết, nút bấm, biểu đồ hoặc chỉ để trang trí. Vì thế, câu hỏi không phải “Ảnh này trông như thế nào?” mà là:

> **Nếu người dùng không nhìn hoặc không tải được ảnh, họ cần biết điều gì để hiểu và thực hiện cùng tác vụ?**

Chúng ta sẽ dùng `alt` của `<img>`, văn bản HTML xung quanh, `<figure>`/`<figcaption>` và những cơ chế phù hợp với SVG, biểu đồ, canvas hay phương tiện khác. Bài học cũng phân biệt **cung cấp tên hoặc mô tả cho một đối tượng** với **cung cấp toàn bộ thông tin, hành vi hoặc bản ghi nội dung**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của văn bản thay thế theo **WCAG 2.2 — 1.1.1 Non-text Content (mức A)**, cùng các trường hợp cần xử lý riêng.
2. Phân loại ảnh theo **mục đích trong ngữ cảnh**: ảnh mang thông tin, ảnh thực hiện chức năng, ảnh có văn bản, ảnh trang trí và ảnh/phương tiện phức tạp.
3. Viết `alt` ngắn gọn nhưng đủ ý nghĩa, tránh lặp lại thông tin đã hiện bằng chữ.
4. Phân biệt **`alt=""` có chủ ý** với **thiếu thuộc tính `alt`**.
5. Viết tên truy cập có nghĩa cho ảnh nằm trong liên kết, nút hình ảnh và biểu tượng.
6. Cung cấp văn bản mô tả dài, dữ liệu bảng hoặc giải thích cấu trúc cho biểu đồ, bản đồ, sơ đồ và ảnh chứa nhiều thông tin.
7. Hiểu vai trò của `figure`, `figcaption`, `picture`, `svg`, `canvas`, ảnh nền CSS và những tình huống `alt` không áp dụng trực tiếp.
8. Kiểm tra với trình đọc màn hình, bàn phím, Network, chế độ tắt ảnh và khi JavaScript không hoạt động.
9. Sửa một giao diện có ảnh bị gắn nhãn sai, kèm giải thích và đáp án tự đối chiếu.

## 2. Vì sao văn bản thay thế là vấn đề ngữ nghĩa, không chỉ là một thuộc tính?

Hãy xem cùng một tệp ảnh mô phỏng một chiếc xe giao hàng. Ở các vị trí khác nhau, **văn bản thay thế phù hợp có thể khác nhau**:

| Bối cảnh sử dụng | Ý nghĩa thật của ảnh | Cách xử lý gợi ý |
| --- | --- | --- |
| Minh họa bên cạnh đoạn giới thiệu dịch vụ | Chỉ trang trí, văn bản đã giải thích dịch vụ. | `alt=""`. |
| Ảnh sản phẩm để người dùng chọn mẫu xe | Cho biết hình dáng/màu/mẫu xe. | Mô tả đặc điểm giúp phân biệt, ví dụ `alt="Xe tải màu trắng, thùng kín"`. |
| Ảnh duy nhất bên trong liên kết đến trang theo dõi đơn | Cung cấp hành động điều hướng. | `alt="Theo dõi đơn hàng"`, không chỉ `alt="Xe tải"`. |
| Hình trong hướng dẫn an toàn | Truyền tải vị trí vật cần quan sát. | Mô tả **chi tiết có liên quan đến thao tác**. |
| Một phần của biểu đồ thống kê giao hàng | Truyền tải số liệu và xu hướng. | Mô tả ngắn + số liệu/giải thích đầy đủ bằng HTML. |

Vì vậy, không có công thức “mỗi ảnh phải có `alt` là tên của đồ vật trong ảnh”. **Ngữ cảnh và nhiệm vụ** quyết định người dùng cần nhận thông tin gì.

### 2.1. Các tình huống người dùng cần văn bản thay thế

- Người dùng **không nhìn thấy ảnh**, sử dụng trình đọc màn hình hoặc thiết bị hỗ trợ khác.
- Người dùng có thị lực hạn chế, cần nội dung được phóng to hoặc đọc thành tiếng.
- Ảnh **tải chậm, bị chặn, đường dẫn sai** hoặc kết nối mạng không ổn định.
- Người dùng đang dùng môi trường **chỉ có văn bản** hoặc đang tìm kiếm thông tin thay vì quan sát hình.
- Người dùng cần hiểu **đích đến/chức năng** của một ảnh có thể kích hoạt bằng bàn phím.

Văn bản thay thế tốt giúp nhiều tình huống này, nhưng **không thay thế** tất cả kỹ thuật trợ năng khác, ví dụ phụ đề cho video, điều hướng bàn phím, tương phản màu và kiểm soát focus.

## 3. WCAG 2.2 — 1.1.1 Non-text Content

Tiêu chí **1.1.1 Non-text Content**, mức **A**, yêu cầu nội dung phi văn bản được trình bày cho người dùng có **phương án thay thế dạng văn bản phục vụ mục đích tương đương**, ngoại trừ một số trường hợp chuyên biệt được quy định cách xử lý riêng.

Để học đúng tinh thần, hãy phân biệt:

| Trường hợp theo tiêu chí | Mục đích của phương án văn bản |
| --- | --- |
| **Nội dung có chức năng điều khiển/nhận đầu vào** | Cung cấp một **tên mô tả mục đích** để người dùng hiểu và kích hoạt. |
| **Nội dung đa phương tiện theo thời gian** | Có một phương án văn bản **nhận diện mô tả nội dung**; các tiêu chí `1.2.x` còn yêu cầu giải pháp về nội dung âm thanh/video tùy tình huống. |
| **Bài kiểm tra/hoạt động sẽ mất giá trị nếu chuyển hẳn thành văn bản** | Cung cấp một phương án văn bản **nhận diện và mô tả mục đích**, đồng thời đánh giá cơ chế tiếp cận phù hợp. |
| **Nội dung chủ yếu tạo trải nghiệm giác quan** | Ít nhất có văn bản **nhận diện, mô tả mục đích** của nội dung. |
| **CAPTCHA** | Văn bản nhận diện và mô tả mục đích CAPTCHA, và các dạng thay thế có cơ chế đầu vào phù hợp với những dạng khuyết tật khác nhau. |
| **Trang trí, chỉ định dạng, không hiện cho người dùng** | Triển khai để công nghệ hỗ trợ **có thể bỏ qua**. |
| **Ảnh mang thông tin thông thường** | Cung cấp ý nghĩa/thông tin tương đương, có thể qua `alt` ngắn và nội dung dài bổ sung. |

**Quan trọng:** Việc có một chuỗi `alt` không tự chứng minh trang đã đáp ứng WCAG. Cần xem cả **ý nghĩa**, việc trùng lặp, các phương thức khác, khả năng dùng bằng bàn phím và sự hiện diện của thông tin vốn chỉ có trong hình.

### 3.1. Các ngoại lệ không được sử dụng như lối tắt

Ví dụ, với CAPTCHA hình ảnh, ghi `alt="CAPTCHA"` có thể giúp nhận diện loại nội dung nhưng **không** có nghĩa người không nhìn được ảnh có thể giải thử thách. Với video, ghi `alt` cho poster không tự tạo bản chép lời hoặc phụ đề. Với biểu đồ, ghi `alt="Biểu đồ doanh số"` chưa truyền tải các kết luận mà người xem biểu đồ nhìn thấy.

Nên bắt đầu bằng câu hỏi: **Người dùng có thể đạt cùng mục tiêu nếu không tiếp cận hình ảnh/âm thanh đó không?**

## 4. Thuộc tính `alt` trên `<img>`

`alt` là thuộc tính quan trọng nhất khi đưa ảnh thông thường vào HTML.

```html
<img
  src="/images/hoc-vien-thuc-hanh.jpg"
  alt="Hai học viên đang soạn mã HTML trên máy tính">
```

Giá trị `alt` là một **văn bản thay thế**, không phải chú thích ảnh luôn hiển thị. Trong điều kiện hình ảnh tải bình thường, nhiều trình duyệt không hiển thị `alt` như chú thích dưới ảnh. Công nghệ hỗ trợ có thể dùng nó để diễn đạt nội dung hoặc tên truy cập của đối tượng ảnh.

### 4.1. `alt` nên trả lời câu hỏi gì?

Khi viết, thử tưởng tượng xóa hoàn toàn ảnh:

1. Có thông tin nào **biến mất** không?
2. Người dùng có cần biết đó là **ai, cái gì, trạng thái nào hoặc mối quan hệ nào** không?
3. Hình có thực hiện chức năng như **mở liên kết, gửi biểu mẫu, chọn đáp án** không?
4. Văn bản cạnh ảnh đã cung cấp **đúng ý nghĩa đó** chưa?
5. Nếu ảnh chứa nhiều số liệu, một câu `alt` có đủ để truyền thông tin không?

Trả lời các câu hỏi trên trước khi viết chuỗi.

### 4.2. Độ dài hợp lý: ưu tiên mục đích, không đếm ký tự máy móc

Một `alt` thường nên **ngắn và rõ**, ví dụ:

```html
<img
  src="/images/anh-san-pham.jpg"
  alt="Bình nước thép không gỉ màu xanh, nắp vặn">
```

Không có một **giới hạn ký tự cố định** trong HTML hay WCAG khiến mọi `alt` dài hơn ngưỡng đó tự động sai. Nhưng nếu phải mô tả nhiều ý, số liệu hay quan hệ, thường nên đặt **ý chính trong `alt`** rồi cung cấp mô tả dài bằng văn bản HTML gần đó.

### 4.3. Đừng bắt đầu mọi `alt` bằng “Ảnh của”

```html
<!-- Thường thừa, vì đối tượng đã có vai trò ảnh. -->
<img src="/images/teacher.jpg"
     alt="Hình ảnh của một giáo viên đang hướng dẫn học sinh">

<!-- Gọn hơn trong bối cảnh đã rõ đây là ảnh. -->
<img src="/images/teacher.jpg"
     alt="Giáo viên hướng dẫn học sinh viết HTML">
```

Tuy nhiên, nếu việc đó là một **bức ảnh, bức tranh, ảnh chụp màn hình, bản quét tài liệu** là thông tin quan trọng, có thể nêu loại hình: “Ảnh chụp màn hình hộp thoại cài đặt…” hoặc “Tranh minh họa…”. Đừng loại bỏ chữ “ảnh” một cách máy móc.

## 5. Phân loại ảnh trước khi chọn văn bản thay thế

Một cách ra quyết định thực tế:

```mermaid
flowchart TD
  A["Xem vai trò của ảnh trong bối cảnh"] --> B{"Ảnh là điều khiển hoặc liên kết?"}
  B -->|Có| C["Viết tên mô tả chức năng hoặc đích đến"]
  B -->|Không| D{"Ảnh có truyền thông tin không?"}
  D -->|Không| E["Trang trí hoặc trùng lặp hoàn toàn: alt rỗng"]
  D -->|Có| F{"Một câu có truyền đủ ý nghĩa?"}
  F -->|Có| G["Viết alt ngắn, theo ngữ cảnh"]
  F -->|Không| H["Alt ngắn + mô tả dài/bảng dữ liệu trong HTML"]
```

Sơ đồ này chủ yếu áp dụng cho **`img` có mục đích thông thường**. Với CAPTCHA, video, nội dung đa phương tiện, biểu tượng SVG hoặc canvas, cần xem những trường hợp riêng bên dưới.

### 5.1. Ảnh mang thông tin (*informative*)

Ví dụ một bài học về cấu trúc trang:

```html
<h2>Thành phần của tài liệu HTML</h2>
<p>
  Một trang HTML thường có phần head chứa siêu dữ liệu
  và body chứa nội dung trình bày cho người dùng.
</p>

<img
  src="/images/html-structure.png"
  alt="Sơ đồ tài liệu HTML: html bao gồm head và body">
```

`alt` diễn đạt **quan hệ** quan trọng trong sơ đồ, không chỉ ghi “Sơ đồ HTML”.

Nếu hình vẽ có nhiều tầng hơn (ví dụ `main`, `nav`, `article`), có thể cung cấp thêm danh sách phân cấp bằng HTML để mọi người đọc được đầy đủ.

### 5.2. Ảnh thực hiện chức năng (*functional*)

Giả định hình kính lúp là **nội dung duy nhất** của một nút tìm kiếm:

```html
<button type="submit">
  <img src="/icons/search.svg" alt="Tìm kiếm">
</button>
```

Trong tình huống này, tên phù hợp là **“Tìm kiếm”**, không phải **“Kính lúp màu đen”**. Đối tượng chính người dùng cần hiểu là **hành động**.

Nếu nút **đã có chữ** “Tìm kiếm”, ảnh trong nút thường chỉ trang trí:

```html
<button type="submit">
  <img src="/icons/search.svg" alt="">
  Tìm kiếm
</button>
```

Không bắt trình đọc màn hình nói “Tìm kiếm Tìm kiếm” vì cả ảnh và chữ đều cung cấp cùng tên.

### 5.3. Ảnh trang trí (*decorative*)

```html
<section>
  <h2>Học HTML theo lộ trình</h2>
  <img src="/images/hoa-van-trang-tri.svg" alt="">
  <p>
    Học từ cấu trúc tài liệu đến liên kết,
    biểu mẫu và các phương tiện nhúng.
  </p>
</section>
```

Nếu hoa văn không thêm thông tin hay chức năng nào, `alt=""` cho biết ảnh **không cần được công bố như một nội dung có nghĩa**. Với trang trí thuần túy, cũng có thể dùng CSS background, miễn là khi CSS tắt người dùng không mất thông tin.

### 5.4. Ảnh đã có thông tin tương đương ngay cạnh

```html
<article>
  <h2>Học HTML qua ví dụ thực hành</h2>
  <p>
    Người học sử dụng trình duyệt và trình soạn thảo
    để thử mã rồi xem kết quả trong trang.
  </p>
  <img src="/images/study-desk.jpg" alt="">
</article>
```

Nếu ảnh chỉ **minh họa ý đã nói đủ bằng chữ** và không có thông tin riêng cần giữ, có thể xem là trang trí trong ngữ cảnh đó. Nếu ảnh thực sự minh họa cách đặt các cửa sổ hoặc một thao tác trong DevTools, nó lại là ảnh mang thông tin và cần `alt` phù hợp.

### 5.5. Một tệp ảnh có thể có nhiều `alt` đúng theo ngữ cảnh

Không nên gắn “`alt` chuẩn” vĩnh viễn vào **tệp** trong hệ thống quản lý nội dung rồi dùng ở mọi nơi. Một ảnh được dùng làm banner trang trí, làm hình sản phẩm và làm liên kết có thể cần những văn bản thay thế khác nhau. Hãy xét **vai trò của từng lần sử dụng trong trang**.

## 6. `alt=""` và thiếu `alt` khác nhau

Hai đoạn sau **không tương đương**:

```html
<!-- Có ý định rõ rằng ảnh là trang trí. -->
<img src="/images/decorative-wave.svg" alt="">

<!-- Thiếu văn bản thay thế; không thể kết luận là trang trí. -->
<img src="/images/course-diagram.png">
```

Khi `alt=""`, tác giả chủ động đánh dấu ảnh không có thông tin cần công bố (trong ngữ cảnh áp dụng). Khi **không có `alt`**, trình duyệt/công nghệ hỗ trợ có thể xử lý khác nhau: có môi trường đọc tên tệp hoặc URL, có nơi thông báo “ảnh” nhưng không cung cấp ý nghĩa.

**Quy tắc thực hành:** Với ảnh mang thông tin hoặc chức năng, viết `alt` có nghĩa. Với ảnh thuần trang trí, dùng `alt=""`. Đừng xóa `alt` như một cách “bỏ qua ảnh”.

### 6.1. Tránh các giá trị “trang trí” giả

```html
<!-- Kém: không mang thông tin nhưng vẫn được công bố chữ vô ích. -->
<img src="/images/border.png" alt="Ảnh trang trí">

<!-- Đúng mục đích hơn. -->
<img src="/images/border.png" alt="">
```

`alt="image"`, `alt="photo"` hoặc `alt="decorative"` thường chỉ khiến người dùng nghe thêm thông tin không có ích. Trên một trang nhiều ảnh, sự dư thừa này làm trải nghiệm đọc kém hơn.

### 6.2. `alt=""` không phải cách che ảnh có ý nghĩa

Nếu ảnh chứa **giá trị giao dịch, cảnh báo hoặc chỉ dẫn thao tác** mà không có nội dung chữ tương đương, `alt=""` khiến người dùng không nhìn ảnh mất thông tin. Đánh giá chức năng và thông tin trước khi quyết định.

Ví dụ:

```html
<!-- Sai: hình duy nhất chỉ vị trí nút, nhưng bị đánh dấu trang trí. -->
<img src="/images/click-location.png" alt="">

<!-- Tốt hơn: có mô tả nhiệm vụ trong HTML. -->
<p>
  Trong màn hình cài đặt, mở thẻ
  <strong>Quyền riêng tư</strong>, rồi chọn
  <strong>Quản lý cookie</strong>.
</p>
<img
  src="/images/click-location.png"
  alt="Ảnh chụp màn hình: thẻ Quyền riêng tư ở thanh bên, mục Quản lý cookie trong khung chính">
```

Khi đã có hướng dẫn chữ đầy đủ, `alt` có thể ngắn hơn và tập trung vào bố cục không gian nếu điều đó thực sự hữu ích.

## 7. Ảnh trong liên kết và nút: mô tả chức năng, không chỉ hình dáng

Một `<a>` hoặc `<button>` phải có **tên truy cập rõ ràng**. Nếu toàn bộ nội dung của điều khiển là ảnh, `alt` thường góp phần tạo tên đó.

### 7.1. Liên kết chỉ có logo

```html
<a href="/">
  <img
    src="/images/logo-hoc-web.svg"
    alt="Học Web — Trang chủ">
</a>
```

Văn bản này giúp người dùng hiểu **thương hiệu/đích đến**. Chỉ ghi `alt="Logo"` không cho biết người dùng sẽ đi đâu. Nếu logo đã được gắn cạnh một liên kết chữ “Trang chủ” trong cùng một `a`, có thể để ảnh `alt=""` và dùng chữ làm tên điều hướng:

```html
<a href="/">
  <img src="/images/logo-hoc-web.svg" alt="">
  Trang chủ Học Web
</a>
```

### 7.2. Liên kết chỉ có biểu tượng tải xuống

```html
<a href="/tai-lieu/huong-dan.pdf">
  <img
    src="/icons/download.svg"
    alt="Tải tài liệu hướng dẫn dạng PDF">
</a>
```

Không nên viết `alt="Mũi tên hướng xuống"` nếu người dùng cần biết **hành động tải tài liệu**. Ngoài tên, trong một số bối cảnh còn nên cho biết định dạng/kích thước tệp bằng chữ ở giao diện nếu hữu ích.

### 7.3. Ảnh và chữ trong cùng liên kết

```html
<a href="/khoa-hoc/html">
  <img src="/images/course-cover.jpg" alt="">
  Xem khóa học HTML cơ bản
</a>
```

Vì chữ đã cung cấp tên đầy đủ của liên kết, ảnh bìa có thể `alt=""` **nếu nó không có thông tin riêng quan trọng**. Nếu ảnh chứa một dấu trạng thái độc nhất mà chữ chưa đề cập (ví dụ “Sắp khai giảng”), cần đưa trạng thái đó thành **văn bản HTML có thể đọc**, không chỉ để trong ảnh.

### 7.4. `input type="image"` là nút gửi

Loại input này khác ảnh thường:

```html
<form action="/tim-kiem" method="get">
  <label for="query">Từ khóa</label>
  <input id="query" name="q" type="search">

  <input
    type="image"
    src="/icons/search-button.png"
    alt="Thực hiện tìm kiếm">
</form>
```

Với `type="image"`, `alt` cần mô tả **chức năng gửi form**. Nhưng với hầu hết trang hiện đại, dùng `button type="submit"` có chữ dễ hiểu hơn và giảm phụ thuộc vào hình:

```html
<button type="submit">Tìm kiếm</button>
```

Khi đánh giá, hãy thử Tab đến điều khiển và kích hoạt bằng Enter/Space theo loại điều khiển. **Ảnh đẹp không bù được nút không có tên hoặc không dùng được bằng bàn phím.**

## 8. Ảnh chứa chữ: ưu tiên chữ HTML thật

**Ảnh của văn bản** (*images of text*) là tình huống quan trọng: toàn bộ hoặc một phần thông tin được vẽ thành điểm ảnh thay vì chữ mà trình duyệt có thể định dạng, tìm kiếm và phóng to theo cơ chế văn bản.

Ví dụ banner có dòng chữ **“Đăng ký trước ngày 20/12”**:

```html
<!-- Không đủ nếu người dùng không thấy ảnh. -->
<img src="/images/banner-deadline.png" alt="Banner đăng ký">
```

`alt="Banner đăng ký"` không truyền tải thời hạn. Nếu banner chỉ chứa thông báo đó, có thể viết:

```html
<img
  src="/images/banner-deadline.png"
  alt="Đăng ký trước ngày 20/12">
```

Nhưng **thiết kế tốt hơn** là chuyển nội dung quan trọng thành chữ HTML:

```html
<section aria-labelledby="deadline-heading">
  <h2 id="deadline-heading">Thời hạn đăng ký</h2>
  <p>
    Đăng ký trước ngày
    <time datetime="2026-12-20">20/12/2026</time>.
  </p>
  <img src="/images/hoa-van-banner.svg" alt="">
</section>
```

Ưu điểm: người dùng có thể chọn, sao chép, phóng to, dịch, thay đổi font hoặc đọc bằng công nghệ hỗ trợ; giao diện vẫn giữ thông tin khi ảnh không tải.

### 8.1. Văn bản trong logo và ảnh thương hiệu

Logo là trường hợp đặc biệt vì **dạng chữ cách điệu có thể là bản sắc thương hiệu**. Không cần tái tạo kiểu chữ bằng `alt`; hãy cung cấp **tên thương hiệu/chức năng** phù hợp:

```html
<img
  src="/images/logo-hoc-web.svg"
  alt="Học Web">
```

Nếu logo là liên kết về trang chủ, có thể dùng `alt="Học Web — Trang chủ"` hoặc đưa chữ trang chủ ở cùng liên kết và để ảnh rỗng theo ngữ cảnh.

### 8.2. WCAG 1.4.5 Images of Text

Ngoài tiêu chí 1.1.1, **WCAG 2.2 — 1.4.5 Images of Text (mức AA)** khuyến khích dùng **văn bản thực** thay vì hình ảnh của văn bản trong những trường hợp công nghệ đang dùng có thể trình bày trực quan tương đương, với các ngoại lệ được quy định (như thiết yếu hoặc tùy biến được theo điều kiện tiêu chí).

Mục đích là giúp chữ có thể tùy chỉnh kích cỡ, màu sắc và cách trình bày. `alt` tốt **không tự biến** một banner chữ bằng ảnh thành phương án đạt mọi yêu cầu về ảnh của văn bản.

### 8.3. Ảnh chụp màn hình có chữ

Với screenshot hướng dẫn phần mềm, thường không nên chép lại **toàn bộ giao diện** vào một `alt` dài hàng trăm từ. Hãy làm rõ bước cần thực hiện bằng văn bản HTML, rồi mô tả phần hình có ích:

```html
<h2>Bước 2: Mở công cụ kiểm tra phần tử</h2>
<p>
  Trong trình duyệt, mở menu công cụ nhà phát triển
  và chọn thẻ <strong>Elements</strong>.
  Sau đó tìm phần tử cần kiểm tra trong cây DOM.
</p>

<img
  src="/images/devtools-elements.png"
  alt="Ảnh chụp DevTools: thẻ Elements đang được chọn, cây DOM ở khung bên trái">
```

Nếu người dùng cần các nhãn/giá trị trong ảnh để làm bài, phải đưa **những nhãn/giá trị đó** thành chữ hoặc mô tả dài để người không nhìn thấy ảnh vẫn làm được.

## 9. `figure` và `figcaption` không thay thế `alt`

`<figure>` gom một hình minh họa hoặc ví dụ độc lập với phần mô tả/chú thích; `<figcaption>` gắn **chú thích** cho toàn bộ figure. `alt` cung cấp **văn bản thay thế cho bản thân ảnh**.

```html
<figure>
  <img
    src="/images/html-dom-tree.png"
    alt="Cây DOM có html ở gốc, bên dưới là head và body">

  <figcaption>
    Hình 1. Sơ đồ cấu trúc DOM minh họa cho trang học HTML.
  </figcaption>
</figure>
```

Trong ví dụ:

- `alt` diễn đạt **mối quan hệ được vẽ**: `html` chứa `head` và `body`.
- `figcaption` giải thích **hình đó có vai trò gì trong tài liệu**: một sơ đồ minh họa và số hình.

Nếu `figcaption` đã diễn đạt **đầy đủ chính xác cùng ý nghĩa** mà ảnh có, đôi khi ảnh có thể được coi là lặp lại thông tin và dùng `alt=""`. Nhưng đây là một **quyết định ngữ cảnh**, không phải quy tắc “hễ có `figcaption` thì alt rỗng”.

### 9.1. Phản ví dụ: alt và caption lặp vô ích

```html
<figure>
  <img src="/images/diagram.png" alt="Sơ đồ quy trình đăng ký">
  <figcaption>Sơ đồ quy trình đăng ký</figcaption>
</figure>
```

Mẫu này có thể khiến người dùng nghe hai lần cùng một nhãn mà **vẫn không biết quy trình gồm những bước gì**. Cải thiện:

```html
<figure>
  <img
    src="/images/diagram.png"
    alt="Quy trình gồm chọn khóa học, điền biểu mẫu và nhận email xác nhận">
  <figcaption>
    Hình 2. Các giai đoạn đăng ký khóa học.
  </figcaption>
</figure>
```

Với sơ đồ phức tạp hơn, vẫn cần **văn bản đầy đủ** về điều kiện, nhánh và kết quả, không nén mọi thông tin vào một câu.

### 9.2. Chú thích không nên chứa dữ liệu quan trọng mà người dùng không hiểu

Ví dụ biểu đồ:

```html
<figure>
  <img
    src="/images/enrollment-chart.png"
    alt="Biểu đồ số học viên đăng ký tăng dần trong ba tháng">
  <figcaption>
    Hình 3. Số học viên đăng ký khóa HTML trong ba tháng đầu năm.
  </figcaption>
</figure>
```

Đoạn này cho người dùng biết **xu hướng**, nhưng nếu người xem hình còn đọc được **số lượng từng tháng**, hãy cung cấp số liệu đó trong bảng hoặc mô tả HTML gần hình. `alt` và `figcaption` chưa đủ khi thông tin quyết định nằm ở những con số cụ thể.

## 10. Ảnh phức tạp: kết hợp alt ngắn với mô tả dài

Một sơ đồ gồm nhiều bước, bản đồ có tuyến đường, biểu đồ có số liệu hoặc một infographic dài **khó thay thế bằng một câu**. Hãy tách **tóm tắt** và **toàn bộ thông tin**.

### 10.1. Quy tắc hai tầng

**Tầng 1 — `alt`:** Nêu loại nội dung và điểm chính để người dùng hiểu ý nghĩa, ví dụ:

> “Biểu đồ số học viên theo tháng: số đăng ký tăng từ tháng 1 đến tháng 3.”

**Tầng 2 — Mô tả dài trong HTML:** Cung cấp con số, đơn vị, nhãn trục, quan hệ, nhánh hoặc kết luận mà người nhìn ảnh có thể thu nhận.

Không bắt buộc gọi mô tả dài là “alt dài” rồi nhét mọi thứ vào một thuộc tính HTML. Nội dung HTML bình thường có heading, danh sách hoặc bảng **dễ đọc, trích dẫn và điều hướng hơn**.

### 10.2. Ví dụ biểu đồ có bảng dữ liệu

Giả định số đăng ký khóa HTML được dùng trong bài tập minh họa:

| Tháng | Số học viên đăng ký |
| --- | ---: |
| Tháng 1 | 120 |
| Tháng 2 | 150 |
| Tháng 3 | 190 |

Một giải pháp HTML:

```html
<section aria-labelledby="enrollment-title">
  <h2 id="enrollment-title">
    Thống kê đăng ký khóa HTML
  </h2>

  <figure>
    <img
      src="/images/enrollment-q1.png"
      alt="Biểu đồ cột: số đăng ký tăng từ 120 ở tháng 1 lên 190 ở tháng 3">
    <figcaption>
      Hình 4. Số học viên đăng ký trong ba tháng đầu năm.
    </figcaption>
  </figure>

  <h3>Số liệu chi tiết</h3>
  <table>
    <caption>Số học viên đăng ký theo tháng</caption>
    <thead>
      <tr>
        <th scope="col">Tháng</th>
        <th scope="col">Số học viên</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Tháng 1</th>
        <td>120</td>
      </tr>
      <tr>
        <th scope="row">Tháng 2</th>
        <td>150</td>
      </tr>
      <tr>
        <th scope="row">Tháng 3</th>
        <td>190</td>
      </tr>
    </tbody>
  </table>

  <p>
    Số đăng ký tháng 3 cao hơn tháng 1 là
    70 học viên, tương đương khoảng 58,3%.
  </p>
</section>
```

Ở đây:

1. `alt` cho biết **loại biểu đồ và xu hướng**.
2. Bảng cung cấp **giá trị cụ thể** của từng tháng bằng cấu trúc `table`/`th`/`scope`.
3. Đoạn chữ nêu kết luận tính toán từ số liệu: `190 - 120 = 70`, tỷ lệ tăng `70 / 120 × 100 ≈ 58,3%`.
4. Người dùng có thể đọc bảng hoặc kết luận mà **không phụ thuộc việc ảnh xuất hiện**.

Nếu biểu đồ còn có nhiều chuỗi dữ liệu, chú giải màu hoặc khoảng tin cậy, mô tả dài cần truyền đạt các **yếu tố cần thiết cho quyết định**, chứ không chỉ liệt kê vài cột.

### 10.3. Biểu đồ đường và các quan hệ không thể diễn đạt bằng một tên

Đối với biểu đồ đường, chỉ ghi:

```html
<img src="/images/trend.png" alt="Biểu đồ đường">
```

thường **không đủ**. Người không nhìn hình cần biết trục x/y là gì, đơn vị, xu hướng tăng/giảm, giá trị đáng chú ý và sự so sánh có ý nghĩa. Có thể viết:

```html
<img
  src="/images/trend.png"
  alt="Lượt truy cập giảm từ tháng 1 đến tháng 2 rồi tăng trở lại trong tháng 3">
```

Rồi đưa bảng chi tiết hoặc đoạn mô tả riêng. Nội dung cụ thể phải **đúng theo dữ liệu thật**, không suy đoán từ ảnh hoặc đặt `alt` mang kết luận chưa kiểm chứng.

### 10.4. Sơ đồ quy trình có nhánh

```html
<figure>
  <img
    src="/images/signup-flow.png"
    alt="Sơ đồ quyết định: nếu biểu mẫu hợp lệ thì gửi; nếu không thì thông báo lỗi">
  <figcaption>
    Quy trình kiểm tra trước khi gửi đăng ký.
  </figcaption>
</figure>

<h3>Mô tả quy trình bằng chữ</h3>
<ol>
  <li>Người dùng điền biểu mẫu.</li>
  <li>Trình duyệt đánh giá các ràng buộc HTML áp dụng.</li>
  <li>
    Nếu có lỗi, trình duyệt thông báo trường không hợp lệ
    và người dùng quay lại bước nhập.
  </li>
  <li>
    Nếu không còn lỗi phía trình duyệt, biểu mẫu có thể
    được gửi đến máy chủ để kiểm tra tiếp.
  </li>
</ol>
```

Mô tả bằng danh sách giữ nguyên **thứ tự và điều kiện rẽ nhánh**, giúp người không xem hình vẫn hiểu quy trình.

## 11. Bản đồ và hình chỉ vị trí

Một bản đồ có thể chứa **đường đi, tên địa điểm, điểm bắt đầu, điểm đến, hướng rẽ, khoảng cách và rào cản tiếp cận**. Chỉ ghi `alt="Bản đồ"` không truyền những dữ kiện quan trọng.

Giả sử hình minh họa hướng đi trong khuôn viên:

```html
<section aria-labelledby="route-title">
  <h2 id="route-title">Đường từ cổng chính đến phòng học A</h2>

  <img
    src="/images/campus-route.png"
    alt="Sơ đồ tuyến đường từ cổng chính tới phòng học A; lối đi qua sảnh phía đông">

  <h3>Hướng dẫn bằng văn bản</h3>
  <ol>
    <li>Từ cổng chính, đi thẳng tới sảnh đón tiếp.</li>
    <li>Rẽ phải theo biển chỉ dẫn “Khu học tập”.</li>
    <li>Đến cuối hành lang, phòng học A ở bên trái.</li>
  </ol>
</section>
```

Đây là **tuyến đường minh họa** cho bài học, không phải chỉ dẫn đến địa điểm thực. Trong ứng dụng thật, văn bản phải phản ánh **thông tin địa lý đã được xác minh**. Nếu có lối đi tiếp cận xe lăn hoặc công trình đang sửa chữa, hãy đưa thông tin đó vào hướng dẫn **bằng chữ**, không chỉ biểu diễn bằng nét vẽ/màu sắc.

### 11.1. Bản đồ tương tác cần nhiều hơn alt

Một bản đồ có thể có nút phóng to, pan, lớp dữ liệu và các marker. `alt` hoặc `aria-label` cho vùng bản đồ **không thay thế** việc:

- Có danh sách địa điểm và địa chỉ bằng HTML.
- Có cách chọn địa điểm hoặc đọc thông tin bằng bàn phím.
- Thông báo trạng thái lựa chọn hoặc thay đổi vùng bản đồ.
- Cung cấp đường dẫn mở chi tiết hoặc chỉ đường bằng văn bản.
- Không dùng **màu sắc đơn thuần** để phân biệt các tuyến.

Khi bản đồ là giao diện quyết định, hãy thiết kế **phương án tác vụ tương đương**, không chỉ một chuỗi mô tả “Bản đồ tương tác”.

## 12. Ảnh responsive, `picture` và `srcset`: một ý nghĩa trên nhiều kích thước

Ảnh có thể được cung cấp qua `srcset` hoặc `<picture>` để trình duyệt chọn tài nguyên phù hợp với thiết bị. Văn bản thay thế vẫn cần **phù hợp với nội dung thực mà người dùng có thể nhận**.

```html
<img
  src="/images/classroom-800.jpg"
  srcset="
    /images/classroom-480.jpg 480w,
    /images/classroom-800.jpg 800w,
    /images/classroom-1200.jpg 1200w"
  sizes="(max-width: 640px) 100vw, 800px"
  width="800"
  height="450"
  alt="Giáo viên hướng dẫn học viên viết HTML trong lớp">
```

Ở đây, các ảnh nguồn thể hiện cùng nội dung ở kích thước/độ phân giải khác nhau. Một `alt` trên `img` phù hợp cho những biến thể này.

### 12.1. `picture` sử dụng `alt` ở `img`

```html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="/images/study-mobile.jpg">
  <source
    media="(min-width: 641px)"
    srcset="/images/study-desktop.jpg">
  <img
    src="/images/study-desktop.jpg"
    width="960"
    height="540"
    alt="Người học đang sử dụng trình soạn thảo và trình duyệt">
</picture>
```

`<source>` không thay thế nơi đặt `alt` của ảnh. **`alt` nằm trên `<img>` dự phòng**. Nếu phiên bản mobile và desktop được cắt khung khác nhau (*art direction*), nên viết văn bản thay thế phản ánh **đúng nội dung/mục đích ở mọi biến thể được chọn**, không mô tả một chi tiết chỉ xuất hiện ở ảnh desktop.

### 12.2. Nếu ảnh trên di động mất một chi tiết quan trọng

Giả sử desktop hiển thị biểu đồ đầy đủ, còn mobile chỉ crop phần đầu khiến một chú giải bị mất. Một `alt` cũng không thể **bù cho thiết kế art direction làm người dùng nhìn hình không còn đủ thông tin**. Cần đảm bảo mỗi biến thể truyền đạt cùng ý nghĩa hoặc cung cấp **bảng/văn bản HTML hoàn chỉnh** độc lập với nguồn ảnh.

### 12.3. `loading="lazy"` không thay nghĩa của `alt`

```html
<img
  src="/images/course-illustration.jpg"
  loading="lazy"
  width="800"
  height="450"
  alt="Bảng trắng có cấu trúc trang HTML được phác thảo">
```

`loading="lazy"` là gợi ý về thời điểm tải tài nguyên, **không phải** phương án thay thế văn bản. Người dùng cần thông tin ngay cả khi ảnh chưa tải; hãy giữ `alt` đúng và đặt nội dung quan trọng bằng HTML.

## 13. SVG nội tuyến: không có `alt` như `img`

SVG là đồ họa vector và có thể được đưa vào HTML theo nhiều cách. Nếu dùng file SVG như nguồn của `img`, quy tắc `alt` của `img` vẫn áp dụng:

```html
<img
  src="/icons/shield.svg"
  alt="Khiên biểu thị trạng thái được bảo vệ">
```

Nhưng với **`<svg>` nội tuyến**, không thể chỉ thêm `alt="..."` rồi mặc định có hành vi như `img`. Ta cần cân nhắc **vai trò, tên truy cập và mô tả**.

### 13.1. SVG có thông tin

Một sơ đồ đơn giản có thể có `title` và `desc` cùng tham chiếu ARIA:

```html
<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 240 90"
  width="240"
  height="90"
  role="img"
  aria-labelledby="diagram-title"
  aria-describedby="diagram-description">
  <title id="diagram-title">Hai bước hoàn thành bài tập</title>
  <desc id="diagram-description">
    Bước một: viết HTML; bước hai: mở trình duyệt để kiểm tra.
  </desc>

  <rect x="10" y="20" width="95" height="50"
        fill="#e0f2fe" stroke="#155e75"/>
  <rect x="135" y="20" width="95" height="50"
        fill="#e0f2fe" stroke="#155e75"/>
  <path d="M105 45 H135" stroke="#155e75" stroke-width="3"/>
  <text x="18" y="49" font-size="12">Viết HTML</text>
  <text x="140" y="49" font-size="12">Kiểm tra</text>
</svg>
```

Ý nghĩa của cấu trúc:

- `role="img"` trình bày SVG như một đồ họa có một ý nghĩa tổng thể.
- `title` cung cấp tên thông qua `aria-labelledby`; `desc` cung cấp mô tả qua `aria-describedby` với những ID phù hợp.
- Các chi tiết hình học vẫn chỉ là hình vẽ; nếu quy trình cần giải thích đầy đủ, đưa **danh sách bước** bằng HTML ra ngoài SVG.

Lưu ý: cách trình duyệt và công nghệ hỗ trợ đọc `title`/`desc` trong SVG có thể khác nhau. Nếu cần **mô tả dài, ổn định**, hãy đặt văn bản trong HTML bình thường và kiểm thử trên môi trường thực.

### 13.2. SVG trang trí trong nút có chữ

```html
<button type="submit">
  <svg
    width="20" height="20"
    viewBox="0 0 20 20"
    aria-hidden="true"
    focusable="false">
    <path d="M2 10 L8 16 L18 3"
          fill="none" stroke="currentColor" stroke-width="2"/>
  </svg>
  Hoàn thành
</button>
```

Trong trường hợp này, chữ “Hoàn thành” đã là tên của nút. SVG là biểu tượng trang trí, nên `aria-hidden="true"` có thể tránh đọc lặp. `focusable="false"` là thuộc tính thường dùng để hạn chế focus SVG ở một số môi trường cũ; vẫn cần kiểm thử trên trình duyệt mục tiêu.

### 13.3. Nút chỉ có biểu tượng SVG

Nếu nút **không có chữ hiển thị**, hãy cho chính **nút** một tên có nghĩa:

```html
<button type="button" aria-label="Mở menu">
  <svg
    width="24" height="24" viewBox="0 0 24 24"
    aria-hidden="true" focusable="false">
    <path d="M3 6 H21 M3 12 H21 M3 18 H21"
          stroke="currentColor" stroke-width="2"/>
  </svg>
</button>
```

Vì biểu tượng là vật trang trí trong điều khiển, **tên truy cập của nút** phải nêu **hành động**, không chỉ “ba đường kẻ”. Tuy nhiên đây chỉ là **markup tên nút**: sản phẩm thật phải triển khai cách mở menu, quản lý focus và trạng thái mở/đóng. Nếu không triển khai hành động, nút có tên cũng không tự tạo một menu dùng được.

### 13.4. Không dùng màu hoặc dạng đường là kênh duy nhất

Một biểu đồ SVG có đường đỏ/đường xanh cần có **chú giải bằng chữ**, và đối với nội dung thống kê nên có dữ liệu/mô tả bên ngoài. SVG có `title` không tự bảo đảm người dùng phân biệt các chuỗi chỉ bằng màu; đây còn liên quan tới những yêu cầu WCAG về **use of color** và thông tin bằng hình dạng.

## 14. Ảnh nền CSS: chỉ dành cho nội dung có thể mất mà không ảnh hưởng nghĩa

Ảnh nền CSS được tạo bằng thuộc tính như `background-image`, không phải `<img>` trong HTML. Do đó, không có thuộc tính `alt` trực tiếp cho ảnh nền.

Ví dụ trang trí phù hợp:

```html
<section class="course-intro">
  <h2>Khóa học HTML cơ bản</h2>
  <p>Học xây dựng trang có ngữ nghĩa và dễ tiếp cận.</p>
</section>
```

```css
.course-intro {
  background-image: url("/images/abstract-pattern.svg");
  background-position: center;
  background-size: cover;
}
```

Khi CSS không tải, heading và đoạn giới thiệu **vẫn truyền tải nội dung đầy đủ**.

### 14.1. Phản ví dụ: chỉ có cảnh báo trong ảnh nền

```html
<!-- Không ổn nếu CSS là kênh duy nhất chứa thông điệp. -->
<div class="maintenance-banner"></div>
```

```css
.maintenance-banner {
  background-image: url("/images/maintenance-text.png");
  height: 150px;
}
```

Nếu ảnh nền chứa dòng “Hệ thống tạm dừng lúc 22:00”, người dùng không có CSS hoặc không xem ảnh **không nhận được thông báo**. Hãy đặt thông điệp vào HTML:

```html
<aside aria-labelledby="maintenance-title">
  <h2 id="maintenance-title">Thông báo bảo trì</h2>
  <p>
    Hệ thống tạm dừng lúc 22:00 theo giờ được thông báo.
    Hãy lưu nội dung trước thời điểm đó.
  </p>
</aside>
```

CSS có thể thêm nền/họa tiết nhưng không phải nơi duy nhất chứa thông tin quan trọng.

### 14.2. Biểu tượng chỉ trạng thái qua background

Giả sử CSS đặt icon dấu chấm xanh cạnh đơn hàng đã giao. Nếu không có chữ “Đã giao”, trạng thái bị mất với người không nhìn màu/hình. Cải thiện:

```html
<p class="status-delivered">
  <span class="status-icon" aria-hidden="true"></span>
  <strong>Đã giao</strong>
</p>
```

Lúc này icon chỉ bổ sung tín hiệu thị giác; chữ **Đã giao** mới là dữ liệu trạng thái mà mọi người có thể tiếp cận.

## 15. `canvas`: đồ họa bằng script cần đường tiếp cận thực

`<canvas>` cho phép JavaScript vẽ đồ họa vào một vùng bitmap. Không có mỗi hình vẽ trở thành một phần tử HTML có `alt` riêng như `img`. Vì vậy, nếu biểu đồ hoặc tác vụ quan trọng được vẽ trong canvas, cần một cách khác để người dùng **hiểu số liệu và thao tác**.

### 15.1. Biểu đồ canvas có dữ liệu HTML bên cạnh

```html
<section aria-labelledby="visitors-title">
  <h2 id="visitors-title">Lượt truy cập theo tuần</h2>

  <canvas
    id="visitor-chart"
    width="600"
    height="250"
    role="img"
    aria-label="Biểu đồ cột: lượt truy cập tăng từ 80 tuần 1 lên 140 tuần 3">
    Trình duyệt không hỗ trợ canvas.
  </canvas>

  <h3>Dữ liệu chi tiết</h3>
  <table>
    <caption>Lượt truy cập theo tuần</caption>
    <thead>
      <tr>
        <th scope="col">Tuần</th>
        <th scope="col">Lượt truy cập</th>
      </tr>
    </thead>
    <tbody>
      <tr><th scope="row">1</th><td>80</td></tr>
      <tr><th scope="row">2</th><td>110</td></tr>
      <tr><th scope="row">3</th><td>140</td></tr>
    </tbody>
  </table>
</section>
```

Canvas trên cần script để vẽ. `aria-label` cung cấp **tên/mô tả tổng quát**, còn bảng HTML cung cấp dữ liệu cụ thể và vẫn có thể đọc khi JavaScript không chạy.

### 15.2. Fallback nằm trong canvas có đủ không?

Nội dung con của `canvas` có cơ chế fallback đặc biệt khi trình duyệt không hỗ trợ canvas. Không nên cho rằng câu “Trình duyệt không hỗ trợ canvas” bên trong nó sẽ **được hiển thị cho mọi người dùng không thấy hình** trong các trình duyệt có hỗ trợ canvas.

Với nội dung quan trọng, cung cấp **văn bản/bảng độc lập ngoài canvas** giúp người dùng đọc dữ liệu ngay cả khi vùng đồ họa đang hoạt động nhưng không thể quan sát.

### 15.3. Canvas tương tác: tên thôi chưa đủ

Nếu người dùng phải chọn điểm trên biểu đồ canvas để lọc dữ liệu, một `aria-label="Biểu đồ"` **không tạo cơ chế tương tác bằng bàn phím**. Bạn cần thiết kế các điều khiển HTML thay thế, ví dụ:

```html
<fieldset>
  <legend>Chọn tuần cần xem chi tiết</legend>
  <label><input type="radio" name="week" value="1"> Tuần 1</label>
  <label><input type="radio" name="week" value="2"> Tuần 2</label>
  <label><input type="radio" name="week" value="3"> Tuần 3</label>
</fieldset>
```

Đây chỉ là **giao diện lựa chọn**, chưa có logic truy xuất; ứng dụng cần kết nối nó với kết quả thật. Mục tiêu là cung cấp **tác vụ tương đương**, không chỉ đặt một tên cho hình.

## 16. Những dạng nội dung phi văn bản khác

Không phải mọi nội dung phi văn bản đều là `<img>`. Chọn giải pháp dựa trên **loại phần tử và mục đích**:

| Loại nội dung | Kỹ thuật thường phù hợp | Điều không nên suy luận |
| --- | --- | --- |
| Ảnh `img` | `alt` theo mục đích; mô tả dài khi cần. | Chỉ cần tên tệp là đủ. |
| SVG inline | `title`/`desc`, vai trò/tên phù hợp hoặc `aria-hidden` khi trang trí. | Thêm `alt` lên `svg` luôn có tác dụng như `img`. |
| Icon trong nút | Tên truy cập của nút, icon ẩn khỏi cây trợ năng nếu lặp. | Người dùng tự đoán hành động từ hình dáng icon. |
| Ảnh nền CSS | Chỉ trang trí; thông tin giữ trong HTML. | Ảnh nền tự có văn bản thay thế. |
| Canvas biểu đồ | Bảng dữ liệu, mô tả ngoài canvas và giao diện thay thế khi tương tác. | `aria-label` tự làm toàn bộ biểu đồ tương tác tiếp cận được. |
| Video | Tên nhận diện, phụ đề, mô tả âm thanh/giải pháp khác tùy nội dung và tiêu chí. | `alt` cho ảnh poster thay thế phụ đề. |
| Audio | Tên/ngữ cảnh, transcript và yêu cầu khác tùy media. | Chỉ có nút phát là đủ truyền đạt nội dung. |
| Iframe | `title` mô tả nội dung/đích đến, cộng cách tiếp cận nội dung nhúng. | `title` làm website nhúng tự động dễ tiếp cận. |
| `object` nhúng tài nguyên | Nội dung thay thế phù hợp giữa thẻ nếu cơ chế hoạt động theo HTML và giải pháp tiếp cận. | Mọi tài nguyên nhúng đều hiểu `alt` của `img`. |
| Công thức toán | Văn bản hoặc MathML có ngữ nghĩa; mô tả khi công thức là ảnh. | `alt="Công thức"` đủ cho việc học/tính toán. |

### 16.1. Âm thanh và video: phân biệt text alternative với phụ đề

```html
<section aria-labelledby="lesson-video-title">
  <h2 id="lesson-video-title">
    Video hướng dẫn tạo tệp HTML
  </h2>

  <video controls width="640" preload="metadata">
    <source src="/media/create-html.webm" type="video/webm">
    <track
      kind="captions"
      src="/media/create-html-vi.vtt"
      srclang="vi"
      label="Phụ đề tiếng Việt">
    Trình duyệt không hỗ trợ video này.
  </video>

  <p>
    <a href="/tai-lieu/huong-dan-tao-html">
      Đọc hướng dẫn tạo tệp HTML bằng văn bản
    </a>.
  </p>
</section>
```

Video cần được **nhận diện rõ mục đích**. Phụ đề cung cấp nội dung âm thanh cho người không nghe được; trong nhiều tình huống cần **mô tả các thông tin hình ảnh quan trọng** hoặc bản chép lời/mô tả tương đương theo tiêu chí đa phương tiện áp dụng. `alt` của một ảnh poster **không thể thay** nội dung âm thanh hoặc thao tác xuất hiện trong video.

Các đường media/track là **đường dẫn ví dụ**; website thật cần cung cấp tệp WebVTT đồng bộ và tài liệu chính xác. Không tự nhận “đã có phụ đề” chỉ vì thẻ `track` tồn tại nếu nguồn không tải hoặc nội dung thiếu.

### 16.2. `iframe` dùng `title`, không dùng `alt`

```html
<iframe
  src="/bai-hoc/demo-html"
  title="Bản xem trước trang HTML mẫu"
  width="800"
  height="500"
  loading="lazy">
</iframe>
```

`title` giúp nhận diện mục đích frame khi người dùng điều hướng giữa các frame. Nó **không thay** khả năng tiếp cận của **nội dung bên trong** iframe: trang nhúng vẫn cần heading, nhãn, nút, liên kết và cơ chế bàn phím phù hợp.

Nếu nhúng video, bản đồ hay trang thứ ba, hãy kiểm tra cả việc người dùng **thoát khỏi vùng nhúng** bằng bàn phím.

### 16.3. Nội dung trong `object`

Một ứng dụng có thể dùng `<object>` để nhúng tài nguyên và cung cấp nội dung fallback khi tài nguyên không thể dùng:

```html
<object
  data="/images/process.svg"
  type="image/svg+xml"
  aria-label="Sơ đồ quy trình gửi biểu mẫu">
  <p>
    Quy trình gồm nhập thông tin, kiểm tra hợp lệ,
    gửi đến máy chủ và xử lý phản hồi.
  </p>
</object>
```

Nội dung giữa thẻ có thể đóng vai trò fallback khi tài nguyên không hiển thị được theo cơ chế `object`. Tuy nhiên không thể coi fallback này **luôn được công bố** cho mọi công nghệ hỗ trợ khi SVG tải thành công. Với thông tin quan trọng, nên đặt **mô tả đầy đủ trong HTML bình thường** gần đối tượng, hoặc có liên kết tới tài liệu thay thế.

### 16.4. Công thức toán dưới dạng ảnh

```html
<!-- Không đủ nếu người học cần tính toán từ biểu thức. -->
<img src="/images/area-formula.png" alt="Công thức diện tích">
```

Trong bài toán đơn giản, dùng biểu thức bằng chữ:

```html
<p>
  Diện tích hình chữ nhật bằng chiều dài nhân chiều rộng:
  <strong>S = a × b</strong>.
</p>
```

Với công thức phức tạp, cân nhắc **MathML có ngữ nghĩa** và giải thích chữ phù hợp. Nếu vẫn dùng ảnh, `alt` nên truyền **chính biểu thức/ý nghĩa cần học**, không chỉ báo “Đây là công thức”.

## 17. CAPTCHA và nội dung nhận diện bằng hình

CAPTCHA thường yêu cầu người dùng nhận dạng chữ, đồ vật hoặc một hình ảnh. Một `alt` ghi “CAPTCHA” **không đủ để người dùng hoàn thành nhiệm vụ**.

Theo WCAG 1.1.1, tình huống CAPTCHA có yêu cầu chuyên biệt về phương án văn bản nhận diện/mô tả mục đích và **những dạng thay thế** phù hợp với các dạng khuyết tật khác nhau. Ngoài ra, WCAG 2.2 có các tiêu chí **Accessible Authentication** liên quan yêu cầu kiểm tra chức năng nhận thức trong các bước xác thực.

**Không phải cứ thêm CAPTCHA âm thanh là đã giải quyết mọi rào cản.** Một thử thách âm thanh vẫn có thể khó với người không nghe được, người gặp khó khăn ghi nhớ ngắn hạn hoặc đang ở môi trường không có âm thanh.

Hướng tiếp cận:

1. Ưu tiên những biện pháp chống lạm dụng phía máy chủ không bắt người dùng giải hình/âm thanh.
2. Nếu phải dùng CAPTCHA, đánh giá **cách hoàn thành thực tế**, không chỉ có một thuộc tính trợ năng.
3. Có phương thức xác thực/hỗ trợ tiếp cận được và hoạt động trước khi người dùng bị chặn.
4. Kiểm thử sự kiện CAPTCHA lỗi tải, hết hạn, không thể thao tác bàn phím và người dùng cần thời gian dài hơn.

Đừng viết một `alt` tiết lộ toàn bộ đáp án của thử thách rồi coi đó là giải pháp mặc định; điều đó có thể phá hỏng mục đích kiểm tra. Cần **thiết kế bảo mật và trợ năng cùng nhau**, không dùng `alt` để thay thế cả hệ thống.

## 18. Nội dung tạo động: cập nhật `alt` cùng ảnh

Trong ứng dụng dùng JavaScript, một ảnh có thể thay đổi `src` sau khi người dùng chọn một sản phẩm hoặc bộ lọc. Nếu nội dung mới có nghĩa khác, văn bản thay thế cũng phải **được cập nhật**:

```html
<img
  id="product-photo"
  src="/images/bottle-blue.jpg"
  alt="Bình nước màu xanh, nắp vặn"
  width="480"
  height="480">

<button id="choose-red" type="button" hidden>
  Xem bình màu đỏ
</button>
```

```js
const photo = document.querySelector("#product-photo");
const chooseRed = document.querySelector("#choose-red");

chooseRed.addEventListener("click", () => {
  photo.src = "/images/bottle-red.jpg";
  photo.alt = "Bình nước màu đỏ, nắp vặn";
});

// Chỉ hiện nút khi JavaScript đã gắn hành vi.
chooseRed.hidden = false;
```

Điểm quan trọng: đổi ảnh **không tự** khiến mô tả cũ vẫn đúng. Nếu giao diện thay hình nhưng `alt` vẫn nói “màu xanh”, người dùng không nhìn hình nhận dữ liệu sai.

### 18.1. Cập nhật ảnh không đồng nghĩa tự công bố thay đổi

Thay `img.alt` bằng script **không bảo đảm** trình đọc màn hình tự thông báo ngay cho người dùng đang focus ở nút chọn. Nếu thay đổi trạng thái sản phẩm quan trọng, có thể dùng một đoạn **trạng thái bằng chữ**:

```html
<p id="selected-color" role="status">
  Màu đang chọn: xanh.
</p>
```

Và cập nhật `textContent` cùng lúc:

```js
document.querySelector("#selected-color").textContent =
  "Màu đang chọn: đỏ.";
```

Chỉ dùng live region nếu cập nhật thực sự cần thông báo; đừng tạo nhiều vùng `role="alert"` nói lặp từng thay đổi nhỏ.

### 18.2. Nội dung quan trọng không chỉ nằm trong JS

Nếu trang sản phẩm có mô tả màu, giá hoặc tình trạng hàng quan trọng, hãy cân nhắc **server render** các giá trị hiện tại bằng chữ trước. Nếu JavaScript không chạy, người dùng vẫn có thể hiểu sản phẩm đang hiển thị. Script chỉ nên cập nhật thêm những lựa chọn động mà ứng dụng có xử lý fallback phù hợp.

## 19. Ví dụ hoàn chỉnh: trang thông tin khóa học có ảnh mang nhiều vai trò

Trang minh họa dưới đây có:

- Logo là liên kết về trang chủ.
- Một ảnh banner **chỉ trang trí**.
- Ảnh lớp học **mang thông tin**.
- Biểu đồ số liệu có **alt ngắn + bảng HTML**.
- Biểu tượng tải về nằm trong **liên kết có tên**.
- Một đường dẫn trực tiếp đến tài liệu học, không phụ thuộc việc ảnh tải.

Các URL `/`, `/khoa-hoc`, `/tai-lieu/html-co-ban.pdf` và những ảnh bên dưới là **đường dẫn minh họa**. Website thật cần cung cấp tài nguyên có thật và kiểm tra nội dung ảnh tương ứng với mô tả.

### 19.1. Tài liệu HTML

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Khóa HTML cơ bản — Học Web</title>
    <style>
      body {
        max-width: 52rem;
        margin: 1rem auto;
        padding: 0 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }
      img {
        max-width: 100%;
        height: auto;
      }
      a:focus-visible,
      button:focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
      table {
        border-collapse: collapse;
      }
      th, td {
        border: 1px solid #777;
        padding: 0.5rem;
        text-align: left;
      }
    </style>
  </head>
  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <a href="/">
        <img
          src="/images/logo-hoc-web.svg"
          alt="Học Web — Trang chủ"
          width="160"
          height="48">
      </a>

      <nav aria-label="Điều hướng chính">
        <a href="/khoa-hoc">Các khóa học</a>
      </nav>
    </header>

    <main id="main-content" tabindex="-1">
      <h1>Khóa HTML cơ bản</h1>

      <p>
        Học cách tạo tài liệu HTML có ngữ nghĩa,
        biểu mẫu và nội dung dễ tiếp cận.
      </p>

      <img
        src="/images/banner-shapes.svg"
        alt=""
        width="960"
        height="180">

      <section aria-labelledby="classroom-title">
        <h2 id="classroom-title">Học qua thực hành</h2>

        <figure>
          <img
            src="/images/html-classroom.jpg"
            width="960"
            height="540"
            alt="Hai học viên đang viết HTML, giáo viên chỉ vào kết quả trong trình duyệt">

          <figcaption>
            Hình 1. Buổi thực hành đối chiếu mã nguồn
            với kết quả hiển thị trong trình duyệt.
          </figcaption>
        </figure>

        <p>
          Người học viết tệp HTML, mở trong trình duyệt,
          dùng DevTools quan sát DOM rồi sửa theo phản hồi.
        </p>
      </section>

      <section aria-labelledby="stats-title">
        <h2 id="stats-title">Minh họa số lượt đăng ký</h2>
        <p>
          Dữ liệu sau chỉ phục vụ ví dụ học tập,
          không phải thống kê tuyển sinh thực tế.
        </p>

        <figure>
          <img
            src="/images/registrations-chart.png"
            width="800"
            height="450"
            alt="Biểu đồ cột: đăng ký tăng từ 120 tháng 1 lên 190 tháng 3">
          <figcaption>
            Hình 2. Số đăng ký khóa học trong ba tháng.
          </figcaption>
        </figure>

        <table>
          <caption>
            Dữ liệu đăng ký minh họa theo tháng
          </caption>
          <thead>
            <tr>
              <th scope="col">Tháng</th>
              <th scope="col">Số học viên</th>
            </tr>
          </thead>
          <tbody>
            <tr><th scope="row">1</th><td>120</td></tr>
            <tr><th scope="row">2</th><td>150</td></tr>
            <tr><th scope="row">3</th><td>190</td></tr>
          </tbody>
        </table>

        <p>
          Số đăng ký tăng qua từng tháng,
          từ 120 lên 190 học viên.
        </p>
      </section>

      <section aria-labelledby="download-title">
        <h2 id="download-title">Tài liệu học</h2>

        <a href="/tai-lieu/html-co-ban.pdf">
          <img
            src="/icons/download.svg"
            alt=""
            width="20"
            height="20">
          Tải tài liệu HTML cơ bản (PDF)
        </a>
      </section>

      <p>
        <a href="/khoa-hoc">
          Trở về danh sách khóa học
        </a>.
      </p>
    </main>
  </body>
</html>
```

### 19.2. Vì sao mỗi ảnh có `alt` khác nhau?

| Phần tử | `alt` | Lý do |
| --- | --- | --- |
| Logo liên kết trang chủ | `Học Web — Trang chủ` | Mô tả thương hiệu và đích liên kết. |
| Banner họa tiết | Chuỗi rỗng `""` | Chỉ trang trí; nội dung khóa học nằm trong heading/đoạn văn. |
| Ảnh lớp học | Mô tả học viên, giáo viên và hành động | Ảnh bổ sung bối cảnh thực hành. |
| Biểu đồ cột | Xu hướng tăng kèm mốc 120 và 190 | Cho biết kết luận chính; bảng HTML cung cấp giá trị chi tiết. |
| Icon tải PDF | Chuỗi rỗng `""` | Chữ “Tải tài liệu HTML cơ bản (PDF)” ngay trong cùng liên kết đã cung cấp tên. |

Điểm quan trọng: hai ảnh có `alt=""` **không cùng lý do chi tiết**. Banner là hình trang trí thuần túy; icon tải xuống được bỏ qua vì **chữ cùng liên kết đã đặt tên chức năng**. Việc phân biệt mục đích giúp tác giả không áp dụng một mẫu sai cho mọi ảnh.

### 19.3. Khi ảnh tải thất bại

Giả sử tệp `registrations-chart.png` trả lỗi 404. Người học vẫn có:

1. Heading “Minh họa số lượt đăng ký”.
2. Bảng dữ liệu với các giá trị 120, 150, 190.
3. Đoạn kết luận xu hướng tăng.

Vì vậy **thông tin thống kê cốt lõi không biến mất**. Đây là minh họa cho nguyên tắc trang vẫn dùng được khi tài nguyên chậm hoặc gặp lỗi.

Một trình duyệt có thể hiển thị chuỗi `alt` hoặc biểu tượng ảnh hỏng khi không tải được tài nguyên; giao diện này khác nhau giữa trình duyệt. Đừng dựa vào giao diện “ảnh hỏng” làm nơi duy nhất hiển thị thông tin quan trọng.

### 19.4. Kiểm tra khi tắt CSS và JavaScript

Trang này không cần JavaScript để đọc nội dung và tải tài liệu. Khi CSS tắt:

- Heading, đoạn văn, liên kết, figure và bảng còn nguyên ngữ nghĩa.
- Dấu focus mặc định của trình duyệt có thể hoạt động.
- Dữ liệu không phụ thuộc màu cột hoặc ảnh biểu đồ.

Khi JavaScript tắt, các liên kết `a[href]` vẫn điều hướng bằng cơ chế HTML. Khi ảnh bị chặn, những đoạn chữ và bảng vẫn cung cấp nội dung có nghĩa.

## 20. Quy trình kiểm thử văn bản thay thế

Không nên chỉ kiểm tra **có thuộc tính `alt` hay không**. Cần đánh giá theo cả ngữ cảnh, tác vụ và người dùng.

### Bước 1 — Lập danh mục nội dung phi văn bản

Trong một trang, rà soát:

- `img` thường, kể cả ảnh được tải động.
- Logo, icon trong liên kết/nút, ảnh chứa chữ.
- `picture`/`srcset` và các biến thể theo kích thước.
- SVG nội tuyến hoặc hình nhúng SVG.
- Biểu đồ canvas, biểu đồ từ thư viện JavaScript.
- Ảnh nền CSS dùng để biểu diễn trạng thái.
- Video, audio, iframe và tài nguyên nhúng khác.
- CAPTCHA, nội dung kéo thả hoặc thử thách nhận dạng hình.

### Bước 2 — Xác định mục đích từng đối tượng

Với mỗi đối tượng, trả lời:

1. Có **nhiệm vụ hoặc thông tin** nào phụ thuộc vào nó không?
2. Đây là ảnh **chức năng, thông tin, trang trí hay phức tạp**?
3. Văn bản lân cận đã truyền đủ ý nghĩa chưa?
4. Nếu xóa ảnh khỏi trang, người dùng có còn hoàn thành tác vụ không?
5. Nếu là đồ họa tương tác, có thể thao tác bằng bàn phím/điều khiển khác không?

### Bước 3 — Kiểm tra HTML và cây trợ năng

Trong DevTools → Elements, kiểm tra `alt` và cấu trúc `label`, `button`, `a`, `figure`, `figcaption`. Nếu DevTools có giao diện Accessibility, quan sát **tên truy cập** được suy ra.

Ví dụ, với một nút:

```html
<button type="submit">
  <img src="/icons/search.svg" alt="Tìm kiếm">
</button>
```

Kiểm tra công nghệ hỗ trợ có đọc tên “Tìm kiếm” hay không. Nếu trong cùng nút còn chữ “Tìm kiếm”, cân nhắc `alt=""` cho icon để tránh lặp.

### Bước 4 — Dùng bàn phím và trình đọc màn hình

- Dùng **Tab** và **Shift+Tab** để tới liên kết/nút chứa ảnh.
- Kích hoạt bằng **Enter**, hoặc **Space** cho nút theo hành vi gốc.
- Nghe tên truy cập: có rõ chức năng, không phải tên tệp?
- Điều hướng theo heading, bảng hoặc vùng nội dung: có hiểu biểu đồ/sơ đồ mà không nhìn hình không?
- Với icon chỉ màu, có chữ mô tả trạng thái không?
- Với iframe/đồ họa tương tác, có cách **thoát khỏi vùng** và tiếp tục tác vụ bằng bàn phím không?

### Bước 5 — Thử ảnh không tải

Trong môi trường thử nghiệm do bạn quản lý, chặn một số request ảnh bằng DevTools → Network hoặc dùng chế độ không tải ảnh nếu trình duyệt hỗ trợ:

1. Tải lại trang.
2. Xem có mất tiêu đề, cảnh báo, hướng dẫn hoặc nút nào không.
3. Kiểm tra bảng/mô tả bằng HTML có sẵn.
4. Kiểm tra responsive mobile và desktop có giữ cùng ý nghĩa.
5. Kiểm tra đường dẫn tài liệu/điều khiển không phụ thuộc một biểu tượng đang tải.

### Bước 6 — Thử công cụ tự động và kiểm tra thủ công

Validator HTML và công cụ kiểm tra trợ năng có thể phát hiện:

- `img` thiếu `alt`.
- Nút hoặc liên kết chỉ có icon nhưng thiếu tên.
- Tham chiếu `aria-labelledby` bị hỏng.
- Một số cấu trúc HTML không hợp lệ.

Nhưng công cụ tự động **không thể biết** `alt="Bản đồ"` có đủ mô tả tuyến đường hay không, một icon có thật sự trang trí không, hay bảng dữ liệu có khớp biểu đồ. **Đánh giá ngữ nghĩa bằng con người** là bước thiết yếu.

## 21. Những lỗi và ngộ nhận thường gặp

| Lỗi/ngộ nhận | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Mọi ảnh đều `alt="Hình ảnh"` | Người dùng nghe nhiều chữ nhưng không hiểu nội dung. | Mô tả mục đích/thông tin, không mô tả loại node. |
| Dùng tên tệp `IMG_2048.jpg` làm alt | Không có ý nghĩa với người dùng. | Viết mô tả ngữ cảnh hoặc alt rỗng nếu trang trí. |
| Thiếu `alt` cho ảnh trang trí | Công nghệ hỗ trợ có thể công bố tên tệp/URL. | Khai báo có chủ ý `alt=""`. |
| `alt=""` cho ảnh chứa cảnh báo duy nhất | Người không nhìn ảnh mất thông tin. | Đưa cảnh báo bằng chữ HTML và alt phù hợp. |
| Chỉ mô tả hình dáng icon trong liên kết | Không biết đích hoặc hành động. | Alt/tên liên kết mô tả chức năng. |
| Icon và chữ cùng liên kết đều đọc lặp | Trải nghiệm dài dòng. | Để icon `alt=""` khi chữ đã đặt tên đủ. |
| Có `figcaption` nên mọi ảnh đều `alt=""` | Caption thường chỉ ghi tên/số hình, không thay nội dung ảnh. | Đánh giá xem caption có đủ ý nghĩa không. |
| Alt quá dài chứa toàn bộ biểu đồ | Khó điều hướng và truy vấn số liệu. | Alt tóm tắt + bảng/mô tả HTML đầy đủ. |
| Chỉ nêu “biểu đồ” | Không có số liệu, xu hướng, quan hệ. | Nêu kết luận và cung cấp dữ liệu. |
| Dùng màu xanh/đỏ làm tín hiệu duy nhất | Người không phân biệt màu mất trạng thái. | Có chữ và kiểu biểu đạt khác. |
| Ảnh nền CSS chứa tất cả chữ quan trọng | Khi CSS/ảnh lỗi, mất thông điệp. | Chuyển thông tin sang HTML thật. |
| Ảnh chụp màn hình chỉ alt “Screenshot” | Không hiểu thao tác hướng dẫn. | Mô tả bước bằng chữ và vị trí quan trọng trong ảnh. |
| Đặt `alt` lên `source` trong picture | `source` không phải vị trí alt cho ảnh. | Đặt `alt` trên `img`. |
| Mô tả chi tiết chỉ có ở bản desktop | Trên mobile alt không khớp nội dung nhìn thấy. | Chọn mô tả áp dụng cho các biến thể. |
| Nghĩ SVG inline dùng `alt` như `img` | Có thể không tạo tên truy cập như mong đợi. | Dùng SVG semantics và kiểm tra cây trợ năng. |
| SVG trang trí vẫn được đọc như hình riêng | Đọc lặp trong nút. | `aria-hidden` phù hợp khi icon không có thông tin riêng. |
| Canvas chỉ có `aria-label="Biểu đồ"` | Không cung cấp số liệu hoặc cơ chế tương tác. | Bảng/mô tả và thao tác HTML thay thế. |
| Video có poster là đủ | Phụ đề, mô tả và transcript có thể vẫn thiếu. | Đánh giá tiêu chí media áp dụng. |
| Iframe không `title` | Người dùng khó biết frame dùng để làm gì. | Gán `title` có nghĩa, kiểm tra nội dung nhúng. |
| CAPTCHA có alt “CAPTCHA” là đã giải được | Không có phương thức hoàn thành cho người không nhìn ảnh. | Thiết kế cơ chế/xác thực thay thế có thể tiếp cận. |
| Đổi ảnh bằng JavaScript nhưng giữ alt cũ | Nội dung được công bố sai. | Cập nhật `src`, `alt` và thông tin trạng thái liên quan. |
| Tự động tạo alt bằng AI mà không kiểm tra | Có thể mô tả sai, suy diễn người/đặc điểm hoặc bỏ sót điểm chính. | Kiểm tra thực tế và ngữ cảnh; con người xác nhận trước khi dùng. |
| Có alt thì coi như đạt WCAG | Bỏ qua tác vụ, bàn phím, văn bản trong ảnh và nội dung dài. | Kiểm thử toàn diện; alt chỉ là một phần. |

## 22. Bài thực hành: sửa trang học liệu chỉ phụ thuộc vào hình ảnh

### 22.1. Tình huống và dữ kiện

Website minh họa **Học HTML** giới thiệu một buổi thực hành. Tất cả dữ liệu sau là giả định để học cách viết HTML; các đường dẫn là route mô phỏng mà ứng dụng thật phải triển khai:

| Tài nguyên | Nội dung đúng của tài nguyên | Vai trò trong trang |
| --- | --- | --- |
| `/images/logo.svg` | Logo có chữ “Học HTML”. | Link duy nhất tới trang chủ `/`. |
| `/images/wave.svg` | Họa tiết sóng màu xanh, không chứa dữ liệu. | Trang trí cạnh tiêu đề. |
| `/images/deadline.png` | Hàng chữ “Đăng ký trước ngày 20/12/2026”. | Thông báo hạn đăng ký. |
| `/images/classroom.jpg` | Hai học viên dùng máy tính; giáo viên đang chỉ vào kết quả HTML trong trình duyệt. | Ảnh minh họa quá trình thực hành. |
| `/images/registrations.png` | Biểu đồ cột: tháng 1 có 80, tháng 2 có 110, tháng 3 có 150 lượt đăng ký. | Cung cấp số liệu về đăng ký. |
| `/icons/search.svg` | Biểu tượng kính lúp. | Hình duy nhất trong nút gửi form tìm kiếm. |
| `/icons/download.svg` | Biểu tượng mũi tên xuống. | Icon cạnh chữ liên kết “Tải tài liệu HTML”. |
| `/images/screenshot.png` | Ảnh chụp form với lỗi “Vui lòng nhập email” bên dưới ô Email. | Minh họa thông báo lỗi. |

Đường dẫn tài liệu: `/tai-lieu/html.pdf`. Đường đăng ký: `/dang-ky`. Người học **không phải** xây backend hoặc vẽ tệp ảnh; nhiệm vụ chỉ là sửa HTML và đưa thông tin bằng chữ vào những vị trí phù hợp.

### 22.2. Mã HTML cần cải thiện

```html
<main>
  <a href="/">
    <img src="/images/logo.svg">
  </a>

  <h1>Buổi thực hành HTML</h1>
  <img src="/images/wave.svg" alt="Hình sóng xanh trang trí">

  <img src="/images/deadline.png" alt="">

  <h2>Học qua ví dụ</h2>
  <img src="/images/classroom.jpg" alt="Ảnh">

  <h2>Số người đăng ký</h2>
  <img src="/images/registrations.png" alt="Biểu đồ">

  <form action="/tim-kiem" method="get">
    <input name="q">
    <button type="submit">
      <img src="/icons/search.svg" alt="Kính lúp">
    </button>
  </form>

  <a href="/tai-lieu/html.pdf">
    <img src="/icons/download.svg" alt="Tải xuống">
    Tải tài liệu HTML
  </a>

  <h2>Kiểm tra biểu mẫu</h2>
  <img src="/images/screenshot.png" alt="Screenshot">
</main>
```

### 22.3. Yêu cầu thực hành

1. Liệt kê **vai trò** của mỗi ảnh: chức năng, trang trí, mang thông tin, chứa chữ, biểu đồ hay minh họa.
2. Sửa logo để liên kết có tên truy cập rõ. Giải thích vì sao `alt="Logo"` không đủ.
3. Chọn `alt` cho họa tiết sóng và nói rõ vì sao khác ảnh thông báo hạn đăng ký.
4. Đưa **ngày hết hạn đăng ký** thành văn bản HTML có thể đọc dù ảnh không tải; nếu giữ ảnh thông báo, cân nhắc `alt` để tránh lặp.
5. Viết `alt` đúng nội dung ảnh lớp học; dùng `figure`/`figcaption` nếu muốn chú thích.
6. Viết `alt` nêu **xu hướng chính** của biểu đồ và bổ sung bảng có đủ ba giá trị `80`, `110`, `150`.
7. Sửa nút tìm kiếm để có tên chức năng “Tìm kiếm”; thêm nhãn cho ô nhập.
8. Sửa biểu tượng trong liên kết tải PDF để người dùng không nghe tên bị lặp.
9. Viết hướng dẫn bằng chữ cho ảnh form lỗi và mô tả screenshot phù hợp.
10. Giải thích cách thử khi ảnh bị chặn, khi chỉ dùng bàn phím và trình đọc màn hình.
11. Với một phiên bản mobile của biểu đồ chỉ cắt bớt tiêu đề trục, hãy nêu vì sao `picture` không tự giải quyết nguy cơ mất thông tin.
12. Chỉ ra kiểm tra nào phải thực hiện **bằng con người**, không thể giao hoàn toàn cho validator.

### 22.4. Đáp án phân loại ảnh

| Ảnh | Vai trò | Phương án thích hợp |
| --- | --- | --- |
| Logo trong link | **Chức năng điều hướng** và thương hiệu. | `alt="Học HTML — Trang chủ"`. |
| Sóng xanh | **Trang trí**. | `alt=""`. |
| Banner hạn đăng ký | **Ảnh chứa văn bản quan trọng**. | Chuyển thời hạn vào HTML; nếu ảnh hoàn toàn lặp lại, có thể dùng `alt=""`. |
| Ảnh lớp học | **Thông tin về hoạt động**. | `alt` mô tả học viên, giáo viên và hành động. |
| Biểu đồ | **Thông tin phức tạp**. | `alt` tóm tắt xu hướng + bảng dữ liệu. |
| Kính lúp trong nút | **Chức năng**. | Tên nút là “Tìm kiếm”. |
| Download icon có chữ | **Trang trí/lặp tên liên kết**. | `alt=""` trên icon. |
| Screenshot lỗi | **Thông tin hướng dẫn thao tác**. | Văn bản giải thích lỗi + `alt` mô tả vị trí/thông điệp cần quan sát. |

### 22.5. Một lời giải HTML để tự đối chiếu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Buổi thực hành HTML — Học HTML</title>
  </head>
  <body>
    <header>
      <a href="/">
        <img src="/images/logo.svg"
             alt="Học HTML — Trang chủ">
      </a>
    </header>

    <main>
      <h1>Buổi thực hành HTML</h1>

      <img src="/images/wave.svg" alt="">

      <section aria-labelledby="register-title">
        <h2 id="register-title">Đăng ký</h2>
        <p>
          Đăng ký trước ngày
          <time datetime="2026-12-20">20/12/2026</time>.
        </p>
        <img src="/images/deadline.png" alt="">
        <p><a href="/dang-ky">Mở trang đăng ký</a>.</p>
      </section>

      <section aria-labelledby="practice-title">
        <h2 id="practice-title">Học qua ví dụ</h2>
        <figure>
          <img
            src="/images/classroom.jpg"
            alt="Hai học viên viết HTML; giáo viên chỉ vào kết quả hiển thị trong trình duyệt">
          <figcaption>
            Buổi học thực hành đối chiếu mã nguồn và trang web.
          </figcaption>
        </figure>
      </section>

      <section aria-labelledby="stats-title">
        <h2 id="stats-title">Số người đăng ký</h2>
        <figure>
          <img
            src="/images/registrations.png"
            alt="Biểu đồ cột: lượt đăng ký tăng từ 80 trong tháng 1 lên 150 trong tháng 3">
          <figcaption>
            Dữ liệu đăng ký minh họa theo tháng.
          </figcaption>
        </figure>

        <table>
          <caption>Lượt đăng ký theo tháng</caption>
          <thead>
            <tr>
              <th scope="col">Tháng</th>
              <th scope="col">Lượt đăng ký</th>
            </tr>
          </thead>
          <tbody>
            <tr><th scope="row">1</th><td>80</td></tr>
            <tr><th scope="row">2</th><td>110</td></tr>
            <tr><th scope="row">3</th><td>150</td></tr>
          </tbody>
        </table>

        <p>
          Lượt đăng ký tăng qua ba tháng, từ 80 lên 150.
        </p>
      </section>

      <section aria-labelledby="search-title">
        <h2 id="search-title">Tìm tài liệu</h2>
        <form action="/tim-kiem" method="get">
          <label for="search-query">Từ khóa</label>
          <input id="search-query" name="q" type="search">
          <button type="submit">
            <img src="/icons/search.svg" alt="Tìm kiếm">
          </button>
        </form>
      </section>

      <p>
        <a href="/tai-lieu/html.pdf">
          <img src="/icons/download.svg" alt="">
          Tải tài liệu HTML (PDF)
        </a>
      </p>

      <section aria-labelledby="error-title">
        <h2 id="error-title">Kiểm tra biểu mẫu</h2>
        <p>
          Nếu trường Email bắt buộc còn trống, giao diện
          cần chỉ ra lỗi và hướng dẫn nhập địa chỉ email.
          Thông báo minh họa là “Vui lòng nhập email”.
        </p>
        <img
          src="/images/screenshot.png"
          alt="Ảnh chụp form: thông báo Vui lòng nhập email xuất hiện ngay dưới ô Email">
      </section>
    </main>
  </body>
</html>
```

### 22.6. Giải thích những quyết định quan trọng

**Hạn đăng ký:** `alt=""` trên banner chỉ hợp lý **sau khi** thông điệp “Đăng ký trước ngày 20/12/2026” đã được đưa vào HTML. Nếu loại bỏ đoạn văn, banner lại trở thành nơi duy nhất chứa thông tin và `alt=""` sẽ không phù hợp.

**Biểu đồ:** `alt` nêu xu hướng, bảng cung cấp ba giá trị. Chênh lệch tháng 3 so với tháng 1 là `150 - 80 = 70` lượt. Không dùng số liệu tự đoán khác với hình minh họa. Nếu bản mobile của hình loại mất nhãn trục, bảng HTML vẫn bảo toàn dữ liệu; nhưng nên thiết kế lại ảnh mobile để không khiến **người dùng nhìn hình** bị thiếu thông tin.

**Nút tìm kiếm:** Trong lời giải, ảnh duy nhất trong nút dùng `alt="Tìm kiếm"` để cung cấp tên cho nút. Một cách khác là thêm chữ “Tìm kiếm” ngay trong nút, rồi cho icon `alt=""`. Cả hai cách cần được kiểm tra tên truy cập.

**Link tải tài liệu:** Dòng chữ “Tải tài liệu HTML (PDF)” là tên liên kết đủ nghĩa; biểu tượng chỉ bổ sung hình ảnh nên được bỏ qua bằng `alt=""`. Đừng để `alt="Tải xuống"` cạnh chữ “Tải tài liệu” gây lặp.

**Ảnh chụp màn hình:** `alt` mô tả điểm cần nhìn trong hình; đoạn văn phía trên đã nói rõ ý nghĩa lỗi và cách xử lý. Người không nhìn screenshot vẫn biết vấn đề là **trường Email trống**.

### 22.7. Kế hoạch kiểm thử bài thực hành

```text
[ ] Chặn ảnh rồi tải lại: thời hạn đăng ký vẫn hiển thị.
[ ] Logo liên kết được công bố là về Trang chủ.
[ ] Banner và icon tải PDF không đọc lặp.
[ ] Ảnh lớp học có mô tả đúng nội dung thực.
[ ] Biểu đồ có bảng 80, 110, 150 và chú giải đơn vị.
[ ] Trường Từ khóa có label, nút tìm kiếm có tên.
[ ] Dùng Tab/Shift+Tab và Enter để dùng tìm kiếm, đăng ký.
[ ] Đọc bảng dữ liệu bằng công nghệ hỗ trợ.
[ ] Thông báo lỗi Email có phiên bản chữ, không chỉ screenshot.
[ ] Thử ảnh mobile: không bị mất dữ liệu có ý nghĩa.
[ ] Tắt CSS/JavaScript: nội dung chữ và liên kết vẫn dùng được.
[ ] Kiểm tra thủ công alt có đúng nội dung và mục đích từng ảnh.
```

## 23. Câu hỏi tự kiểm tra nhanh

**Câu 1.** Một ảnh nằm trong liên kết tải bảng giá. Ảnh là mũi tên xuống. `alt="Mũi tên xuống"` có tốt không?

**Đáp án:** Nếu ảnh là nội dung duy nhất của liên kết, tên cần mô tả **mục đích tải bảng giá**. Nếu cùng liên kết đã có chữ “Tải bảng giá (PDF)”, cho icon `alt=""` để tránh lặp.

**Câu 2.** Một hình nền CSS có chữ “Hệ thống bảo trì từ 22:00”. Chỉ thêm `aria-label` cho `div` có đủ không?

**Đáp án:** Không nên phụ thuộc vào ảnh nền/ARIA để thay nội dung quan trọng. Hãy đưa thông báo bằng **chữ HTML**, có heading và nội dung rõ ràng, rồi dùng CSS trang trí.

**Câu 3.** Mỗi ảnh trong trang có `alt="Ảnh minh họa"`. Có thể coi là đã đạt WCAG 1.1.1 không?

**Đáp án:** Không. Chuỗi đó không diễn đạt ý nghĩa, chức năng hoặc dữ liệu của từng ảnh. Phải đánh giá theo ngữ cảnh và người dùng.

**Câu 4.** Có `figcaption` ghi “Hình 1. Doanh thu quý I”. Có thể để `alt=""` cho biểu đồ không?

**Đáp án:** Không thể quyết định chỉ vì có caption. Người không nhìn ảnh vẫn cần biết xu hướng, mối quan hệ và số liệu; thường cần `alt` tóm tắt và bảng/mô tả chi tiết.

**Câu 5.** `<picture>` có hai `source` và một `img`. Đặt `alt` ở đâu?

**Đáp án:** Đặt ở `img`. Văn bản thay thế cần mô tả đúng ý nghĩa của các hình được trình duyệt chọn trong ngữ cảnh sử dụng.

**Câu 6.** Một SVG inline trang trí cạnh chữ “Hoàn thành” trong nút. Có nên để SVG tự được đọc riêng?

**Đáp án:** Thường không. Có thể dùng `aria-hidden="true"` cho SVG khi chữ đã đặt tên nút đầy đủ. Nếu SVG mang thông tin riêng, không ẩn nó một cách tùy tiện.

**Câu 7.** Một biểu đồ canvas có `aria-label="Biểu đồ nhiệt độ"` nhưng chỉ dùng chuột để chọn ngày. Có đủ không?

**Đáp án:** Không. Tên truy cập không tự tạo số liệu hay cơ chế chọn bằng bàn phím. Cần mô tả/bảng dữ liệu và đường thao tác tương đương.

**Câu 8.** Một ảnh không tải được, trình duyệt đôi khi hiển thị `alt`. Có nên đặt toàn bộ thông tin trang chỉ trong thuộc tính đó?

**Đáp án:** Không. `alt` là văn bản thay thế cho một đối tượng ảnh; nội dung dài/thiết yếu nên xuất hiện bằng HTML có cấu trúc, độc lập với cơ chế báo ảnh hỏng.

**Câu 9.** Một công cụ AI tạo alt tự động cho ảnh và trả “Người tham dự đang mỉm cười vui vẻ”. Có thể dùng luôn không?

**Đáp án:** Không nên chấp nhận tự động. Cần kiểm tra **ảnh thực** và mục đích sử dụng; những suy đoán cảm xúc, danh tính hoặc thuộc tính không có căn cứ có thể gây sai lệch. Alt cần chính xác, hữu ích, không bịa thông tin.

**Câu 10.** Nếu ảnh chỉ để trang trí, `alt=""` có làm nó biến mất với tất cả người dùng không?

**Đáp án:** Không. Ảnh vẫn có thể **được hiển thị bằng hình** cho người nhìn thấy. Chuỗi alt rỗng chỉ biểu thị rằng ảnh không có nội dung cần công bố như một ảnh có nghĩa trong bối cảnh trợ năng.

## 24. Tài liệu tra cứu

- [W3C WCAG 2.2 — 1.1.1 Non-text Content](https://www.w3.org/TR/WCAG22/#non-text-content): tiêu chí về phương án văn bản cho nội dung phi văn bản và những trường hợp xử lý riêng.
- [W3C WAI — Understanding Non-text Content](https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html): giải thích mục đích, cách đánh giá và các ví dụ.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): phân loại ảnh, thông tin, chức năng, trang trí, nhóm và ảnh phức tạp.
- [W3C WAI — An alt Decision Tree](https://www.w3.org/WAI/tutorials/images/decision-tree/): câu hỏi giúp quyết định `alt` theo ngữ cảnh.
- [W3C WAI — Complex Images](https://www.w3.org/WAI/tutorials/images/complex/): mô tả dài, số liệu và cấu trúc cho biểu đồ/sơ đồ.
- [W3C WCAG 2.2 — 1.4.5 Images of Text](https://www.w3.org/TR/WCAG22/#images-of-text): nội dung chữ nên dùng văn bản thật khi tiêu chí áp dụng.
- [WHATWG HTML Living Standard — Images](https://html.spec.whatwg.org/multipage/images.html): các phần tử `img`, `picture`, `source` và yêu cầu/mẫu dùng văn bản thay thế.
- [MDN — `<img>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): thuộc tính `alt`, `srcset`, `sizes` và hành vi tải ảnh.
- [MDN — `<figure>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/figure): nội dung minh họa độc lập và `figcaption`.
- [MDN — `<picture>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/picture): chọn tài nguyên responsive và vị trí của `img`.
- [MDN — SVG accessibility](https://developer.mozilla.org/en-US/docs/Web/SVG/Guides/Accessibility): sử dụng SVG và khả năng tiếp cận.
- [MDN — `<canvas>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/canvas): đồ họa canvas và nội dung fallback.
- [W3C WAI — Audio and Video](https://www.w3.org/WAI/media/av/): bản chép lời, phụ đề và các phương án cho phương tiện theo thời gian.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn của điều khiển hình ảnh và biểu mẫu dễ tiếp cận.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra markup; không tự xác định `alt` có đúng ý nghĩa hoặc số liệu không.

## Ghi nhớ

**Văn bản thay thế không phải bản chú thích máy móc cho hình ảnh, mà là một cách truyền đạt mục đích và thông tin cần thiết khi không thể tiếp cận nội dung phi văn bản.** Với `<img>`, hãy chọn `alt` theo bối cảnh: ảnh **mang thông tin** cần mô tả ý nghĩa, ảnh **chức năng** cần tên hành động/đích đến, ảnh **trang trí** hoặc lặp lại hoàn toàn thông tin chữ có thể dùng `alt=""`. **Thiếu `alt`** không đồng nghĩa có chủ ý đánh dấu ảnh trang trí.

Với **biểu đồ, bản đồ và sơ đồ phức tạp**, thường cần **`alt` ngắn + mô tả dài hoặc bảng dữ liệu HTML**. Với ảnh chứa chữ, ưu tiên **chữ HTML thật**; với SVG, canvas, iframe và media, dùng cơ chế ngữ nghĩa/phương án phù hợp thay vì gán `alt` không đúng chỗ. Những tương tác phức tạp còn cần đường thao tác bằng bàn phím và các tiêu chí trợ năng khác, không chỉ một tên truy cập.

Hãy kiểm tra nội dung **khi hình không tải, CSS hoặc JavaScript bị lỗi**, khi chỉ dùng bàn phím và khi dùng công nghệ hỗ trợ. Mục đích cuối cùng là để người dùng **nhận được cùng thông tin và có thể hoàn thành cùng tác vụ**, không phụ thuộc việc họ nhìn thấy một tệp ảnh hay không.
