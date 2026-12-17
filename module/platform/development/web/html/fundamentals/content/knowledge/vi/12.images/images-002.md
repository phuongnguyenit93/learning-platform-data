# `alt` cho ảnh mang thông tin, ảnh chức năng và ảnh trang trí

Trong chương **Hình ảnh** của học phần **WEB_HTML**, việc chèn ảnh bằng `<img>` chỉ là bước đầu. Một trang HTML có ngữ nghĩa và dễ tiếp cận cần truyền đạt được **thông tin hoặc chức năng của ảnh** cho cả người không nhìn thấy ảnh, người dùng trình đọc màn hình và người gặp lỗi khi tải tài nguyên. Thuộc tính `alt` (*alternative text*, văn bản thay thế) là một công cụ cốt lõi để làm điều đó.

Điểm quan trọng nhất: **không có một câu `alt` đúng cho mọi lần sử dụng cùng một tệp ảnh**. Cách viết phụ thuộc vào **vai trò của ảnh trong ngữ cảnh**: ảnh mang thông tin, ảnh thực hiện một chức năng hay ảnh chỉ trang trí. Bài này hướng dẫn phân loại, viết văn bản thay thế và kiểm tra kết quả trong một tài liệu HTML hoạt động được cả khi mạng chậm hoặc hình ảnh không tải.

Sau bài học, bạn có thể:

- Phân biệt ảnh mang thông tin, ảnh chức năng và ảnh trang trí dựa trên mục đích sử dụng.
- Viết `alt` ngắn gọn, đủ ý cho ảnh thông tin; viết `alt` diễn đạt **hành động hoặc đích đến** cho ảnh chức năng.
- Dùng `alt=""` cho ảnh trang trí hoặc ảnh không bổ sung thông tin, và hiểu tại sao **không nên bỏ hẳn thuộc tính `alt`**.
- Cung cấp mô tả đầy đủ hơn cho ảnh phức tạp như biểu đồ, sơ đồ hoặc ảnh chứa văn bản.
- Kết hợp `img`, `figure`, `figcaption`, liên kết và biểu mẫu theo đúng ngữ nghĩa HTML; thử nghiệm khi ảnh bị chặn hoặc tải lỗi.

## 1. `alt` là gì và phục vụ ai?

Thuộc tính `alt` cung cấp **nội dung văn bản thay thế cho hình ảnh**:

```html
<img
  src="/images/cau-truc-trang.webp"
  alt="Sơ đồ gồm header, main và footer theo thứ tự từ trên xuống"
  width="800"
  height="450">
```

Khi ảnh xuất hiện, người dùng nhìn thấy sơ đồ. Khi ảnh không được tải hoặc không thể xem, người dùng vẫn cần nắm thông điệp mà ảnh đóng góp. Trình đọc màn hình có thể dùng `alt` để diễn đạt nội dung hoặc mục đích của ảnh, tùy ngữ cảnh.

**`alt` không phải chú thích ảnh xuất hiện cố định trên màn hình.** Văn bản thay thế có thể được trình duyệt hiển thị khi ảnh lỗi, nhưng cách hiển thị thay đổi theo trình duyệt và bố cục. Nếu thông tin cần hiện cho tất cả người đọc, đặt nó trong nội dung HTML, chẳng hạn `<p>` hoặc `<figcaption>`, thay vì chỉ đặt trong `alt`.

So sánh vai trò của các thuộc tính và phần tử:

| Thành phần | Vai trò |
| --- | --- |
| `src` | Chỉ đường dẫn tệp hình ảnh để trình duyệt tải. |
| `alt` | Cung cấp văn bản thay thế phù hợp với ý nghĩa và chức năng của ảnh trong ngữ cảnh. |
| `width`, `height` | Gợi ý kích thước nội tại và tỷ lệ khung hình để trình duyệt dự trù không gian trước khi ảnh tải xong. |
| `<figure>` | Nhóm nội dung tự chứa như ảnh, sơ đồ hoặc ví dụ cùng phần diễn giải liên quan. |
| `<figcaption>` | Chú thích có thể đọc được của một `figure`, không tự động thay thế cho `alt`. |
| `title` | Có thể cung cấp thông tin tư vấn bổ sung; **không** phải cách thay thế đáng tin cậy cho `alt`. |

Trong ví dụ, `/images/cau-truc-trang.webp` là đường dẫn giả định của dự án. Khi thực hành, cần có tệp ảnh thật tại đường dẫn tương ứng; nếu tệp không tồn tại, người học sẽ quan sát được trường hợp ảnh lỗi.

## 2. Quy trình chọn `alt` từ vai trò của ảnh

Trước khi mô tả màu sắc, vật thể hay tên tệp, hãy hỏi **ảnh này giúp người dùng làm hoặc hiểu điều gì?**

| Câu hỏi | Phân loại | Quy tắc viết |
| --- | --- | --- |
| Ảnh có truyền đạt nội dung mà văn bản xung quanh chưa nói hết? | **Ảnh mang thông tin** | Viết `alt` mô tả thông tin cần biết trong ngữ cảnh. |
| Ảnh có phải nội dung duy nhất hoặc chính của một liên kết/nút? | **Ảnh chức năng** | Viết `alt` nêu chức năng hoặc đích đến, thay vì chỉ tả hình dạng biểu tượng. |
| Bỏ ảnh đi, nội dung và chức năng vẫn đầy đủ, không mất thông tin? | **Ảnh trang trí** hoặc ảnh dư thừa | Dùng `alt=""` để công nghệ hỗ trợ bỏ qua ảnh. |
| Ảnh biểu đạt nhiều dữ kiện, quan hệ hoặc chuỗi bước mà một câu `alt` không đủ? | **Ảnh phức tạp** | Có `alt` tóm tắt vai trò và **mô tả đầy đủ dưới dạng HTML** ở gần ảnh. |

Có thể hình dung cây quyết định:

```text
                 Ảnh này có là nút/liên kết?
                         /          \
                       Có          Không
                       |             |
          Alt nêu hành động/đích     Ảnh có bổ sung thông tin?
                                     /             \
                                   Có             Không
                                   |                 |
                         Alt nêu nội dung          alt=""
                                   |
                        Thông tin có phức tạp?
                             /         \
                           Có         Không
                           |             |
                 Thêm mô tả HTML     Alt ngắn gọn
```

Quy trình này hướng dẫn quyết định, không thay thế việc đọc ngữ cảnh. Ví dụ, một ảnh nằm trong liên kết nhưng đi kèm nhãn chữ đã mô tả đầy đủ đích đến có thể dùng `alt=""` để tránh đọc lặp. Cần xem **toàn bộ tên truy cập được của liên kết hoặc nút**, không chỉ riêng phần `img`.

## 3. Ảnh mang thông tin: mô tả điều người đọc cần biết

**Ảnh mang thông tin** góp phần truyền đạt một dữ kiện, khái niệm, trạng thái hoặc nội dung mà người đọc cần để hiểu trang. `alt` của ảnh nên mô tả **thông điệp có ý nghĩa** trong ngữ cảnh đang viết.

Ví dụ một bài giới thiệu cấu trúc giao diện:

```html
<section aria-labelledby="bo-cuc">
  <h2 id="bo-cuc">Các vùng trong trang</h2>
  <p>
    Trang ví dụ có phần đầu, nội dung chính và chân trang.
  </p>
  <img
    src="/images/bo-cuc.webp"
    alt="Sơ đồ trang: header ở trên, main ở giữa, footer ở dưới"
    width="800"
    height="480">
</section>
```

`alt` truyền đạt **cấu trúc và vị trí tương đối** của ba vùng. Một mô tả chỉ ghi “Hình minh họa”, “Ảnh bố cục” hoặc “bo-cuc.webp” hầu như không giúp người đọc hiểu thêm.

### Viết theo ý nghĩa thay vì liệt kê mọi điểm ảnh

Giả sử ảnh chụp màn hình cho thấy một nút “Lưu” màu xanh nằm góc phải của thanh công cụ. Trong tài liệu hướng dẫn thao tác, người đọc cần biết **nút nằm ở đâu**:

```html
<p>Chọn Lưu để ghi lại nội dung đã chỉnh sửa.</p>
<img
  src="/images/nut-luu.webp"
  alt="Nút Lưu nằm ở góc trên bên phải thanh công cụ"
  width="640"
  height="360">
```

Ở ngữ cảnh này, vị trí của nút quan trọng hơn màu nền, họa tiết hay các mục không liên quan trong ảnh. Nếu câu văn đã hướng dẫn đầy đủ vị trí và ảnh chỉ lặp lại, có thể rút ngắn `alt` hoặc cân nhắc `alt=""` tùy vai trò còn lại của ảnh.

### Cùng một ảnh, nhiều `alt` theo ngữ cảnh

Giả sử cùng một bức ảnh có người đang cầm điện thoại trước cửa hàng:

| Ngữ cảnh xuất hiện | Ví dụ văn bản thay thế |
| --- | --- |
| Bài hướng dẫn quét mã QR | `alt="Người dùng đưa camera điện thoại về phía mã QR trước quầy"` |
| Bài giới thiệu bố trí quầy tiếp nhận | `alt="Mã QR được đặt trên giá ngay cạnh quầy tiếp nhận"` |
| Trang chỉ có ảnh nền minh họa cho tiêu đề “Hỗ trợ khách hàng” | `alt=""` nếu ảnh không bổ sung thông tin |

Không có lý do sao chép nguyên `alt` theo tên tệp khi xuất bản ảnh ở nhiều vị trí. Vai trò của ảnh gắn với **nội dung xung quanh và mục tiêu của người đọc**.

### Ảnh người và chi tiết nhận dạng

Nếu trang giới thiệu giảng viên và hình chân dung là một phần thông tin cần nhận biết:

```html
<article>
  <h2>Giảng viên: Mai Trần</h2>
  <img
    src="/images/mai-tran.webp"
    alt="Chân dung giảng viên Mai Trần"
    width="320"
    height="320">
  <p>Phụ trách chuyên đề cấu trúc tài liệu HTML.</p>
</article>
```

Không suy đoán tuổi, nghề nghiệp, tình trạng sức khỏe, tính cách hoặc các thuộc tính nhạy cảm chỉ từ hình dáng. Mô tả những điều có liên quan, có thể xác định và được ngữ cảnh hỗ trợ. Trong trường hợp tên đã được trình bày ngay trước ảnh và chân dung chỉ để trang trí, tác giả có thể cân nhắc `alt=""` thay vì lặp lại nguyên tên.

## 4. Ảnh chức năng: viết `alt` cho hành động hoặc đích đến

Một ảnh **chức năng** là ảnh giữ vai trò nội dung của một điều khiển, chẳng hạn biểu tượng tìm kiếm trong nút hoặc logo là nội dung duy nhất của liên kết đến trang chủ. Người dùng cần biết **điều gì xảy ra khi kích hoạt điều khiển**, nên mô tả hình dạng đơn thuần thường không đủ.

### Ví dụ: nút chỉ có biểu tượng tìm kiếm

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" type="search" name="q">

  <button type="submit">
    <img
      src="/icons/search.svg"
      alt="Tìm kiếm"
      width="24"
      height="24">
  </button>
</form>
```

Nội dung thay thế **“Tìm kiếm”** mô tả việc nút thực hiện. Viết `alt="Kính lúp màu đen"` chỉ diễn tả hình dạng, không cho người dùng biết nút dùng để làm gì. Khi `img` là nội dung duy nhất trong nút, `alt` có thể góp phần tạo **tên truy cập được** cho nút. Nút sử dụng `type="submit"`, nên vẫn gửi biểu mẫu theo hành vi HTML gốc khi JavaScript không chạy; đường dẫn `/tim-kiem` là ví dụ và cần máy chủ xử lý để tìm kiếm thật.

Một cách viết khác cũng hợp lệ nếu muốn cung cấp tên trực tiếp cho nút:

```html
<button type="submit" aria-label="Tìm kiếm">
  <img src="/icons/search.svg" alt="" width="24" height="24">
</button>
```

Ở phiên bản này, tên điều khiển đến từ `aria-label`; ảnh bên trong không cần đóng góp thêm cùng một tên. Tránh đặt nhãn khác nhau lên nút và ảnh, vì có thể gây khó hiểu khi kiểm tra tên điều khiển hoặc điều chỉnh giao diện.

### Ví dụ: logo làm liên kết duy nhất đến trang chủ

```html
<header>
  <a href="/">
    <img
      src="/images/logo-web-html.svg"
      alt="Trang chủ WEB_HTML"
      width="140"
      height="44">
  </a>
</header>
```

Vì liên kết chỉ chứa ảnh, `alt` nên cho biết **đích đến của liên kết**. `alt="Logo"` không cung cấp đủ thông tin, còn `alt="Biểu tượng hình chữ W màu xanh"` không nói chức năng điều hướng.

Nếu logo đứng một mình ngoài liên kết và cần nhận diện thương hiệu, `alt="WEB_HTML"` có thể đủ. Nếu logo là ảnh trang trí bên cạnh chữ “WEB_HTML” đã hiện rõ, `alt=""` thường tránh thông tin trùng lặp.

### Ví dụ: biểu tượng và chữ nằm trong cùng liên kết

```html
<a href="/tai-ve/tai-lieu.pdf">
  <img src="/icons/download.svg" alt="" width="20" height="20">
  Tải tài liệu hướng dẫn (PDF)
</a>
```

Tên liên kết đã được truyền đạt bởi văn bản **“Tải tài liệu hướng dẫn (PDF)”**. Biểu tượng mũi tên tải xuống chỉ lặp lại ý nghĩa đó nên dùng `alt=""`. Nếu viết `alt="Tải xuống"`, một số công nghệ hỗ trợ có thể đọc tên liên kết lặp từ.

Lưu ý: **không dùng `alt=""` cho ảnh là nội dung duy nhất của một liên kết hoặc nút nếu không có tên truy cập được khác**. Khi đó người dùng có thể không biết chức năng của điều khiển. Cách đặt nhãn phải được đánh giá trên **phần tử tương tác chứa ảnh**.

### `<input type="image">` cũng cần tên chức năng

HTML có loại điều khiển hình ảnh:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Tìm bài học</label>
  <input id="q" name="q" type="search">
  <input
    type="image"
    src="/icons/search.svg"
    alt="Gửi yêu cầu tìm kiếm"
    width="24"
    height="24">
</form>
```

Ở đây `input type="image"` là **nút gửi biểu mẫu**, không phải một ảnh thông tin thuần túy. Vì vậy, `alt` mô tả hành động. Trong nhiều giao diện, dùng `<button type="submit">` chứa ảnh hoặc chữ sẽ linh hoạt và dễ kiểm soát nội dung hơn.

## 5. Ảnh trang trí và ảnh dư thừa: dùng `alt=""`

**Ảnh trang trí** không đóng góp nội dung cần thiết để hiểu văn bản hay thực hiện thao tác: ví dụ họa tiết nền, đường phân cách thuần trang trí, biểu tượng lặp lại trước một nhãn đã rõ, ảnh bối cảnh chỉ để làm đẹp.

```html
<section class="gioi-thieu">
  <img
    src="/images/hoa-tiet.webp"
    alt=""
    width="800"
    height="200">

  <h2>Học HTML có ngữ nghĩa</h2>
  <p>Tài liệu giúp bạn thực hành cấu trúc trang và khả năng truy cập.</p>
</section>
```

`alt=""` là **giá trị rỗng có chủ đích**: báo rằng ảnh không có văn bản thay thế cần đọc trong ngữ cảnh đó. Trình đọc màn hình thường bỏ qua ảnh trang trí có `alt=""`, giúp người dùng không phải nghe những thông tin không cần thiết.

Phân biệt:

```html
<!-- Có alt rỗng: ảnh được chỉ định là trang trí -->
<img src="/images/hoa-tiet.webp" alt="">

<!-- Bỏ alt: không nói rõ ảnh có vai trò gì -->
<img src="/images/hoa-tiet.webp">
```

Hai cách này **không tương đương**. Khi thiếu `alt`, công nghệ hỗ trợ có thể thông báo tên tệp hoặc URL, hoặc đưa ra cách xử lý khác tùy công cụ. Với ảnh trang trí, hãy **viết rõ `alt=""`**, tránh bỏ trống thuộc tính.

### Ảnh chỉ lặp lại thông tin đã có trong văn bản

```html
<p>
  <img src="/icons/warning.svg" alt="" width="20" height="20">
  <strong>Cảnh báo: Không tắt thiết bị trong lúc cập nhật.</strong>
</p>
```

Người đọc đã có câu cảnh báo đầy đủ. Biểu tượng tam giác cảnh báo không bổ sung điều gì, nên có thể dùng `alt=""`. Nếu trang **chỉ có biểu tượng cảnh báo mà không có lời văn**, cần bổ sung văn bản có ý nghĩa để thông điệp vẫn rõ ràng khi ảnh không tải hoặc người dùng không nhận biết hình dạng.

### Ảnh trang trí bằng CSS

Nếu hình chỉ phục vụ trang trí, CSS background cũng có thể thích hợp:

```html
<section class="hero">
  <h2>Khám phá HTML</h2>
  <p>Bắt đầu từ nội dung có cấu trúc và ý nghĩa.</p>
</section>
```

```css
.hero {
  background-image: url("/images/hoa-tiet.webp");
  background-size: cover;
  background-position: center;
}
```

Ảnh nền CSS thường không xuất hiện như một ảnh nội dung trong cây truy cập được. **Không dùng CSS background làm nơi duy nhất truyền đạt thông tin quan trọng** vì ảnh có thể không tải, CSS có thể bị tắt và không có `alt` gắn trực tiếp với ảnh nền đó. Đặt nội dung chính bằng chữ hoặc phần tử HTML phù hợp.

## 6. `figure`, `figcaption` và tránh mô tả lặp

Một ảnh có chú thích nhìn thấy được thường được nhóm với `<figure>` và `<figcaption>`:

```html
<figure>
  <img
    src="/images/dom-tree.webp"
    alt="Trong sơ đồ, body chứa header và main; main chứa article"
    width="720"
    height="420">
  <figcaption>Hình 1. Ví dụ cây DOM của một trang HTML.</figcaption>
</figure>
```

`figcaption` nói **ảnh là gì** trong bố cục tài liệu. `alt` bổ sung thông tin về **nội dung của ảnh** mà người không nhìn thấy cần hiểu. Tránh viết cả hai giống hệt nhau nếu điều đó tạo ra trải nghiệm đọc lặp.

Ví dụ có thể xem xét:

| Cách viết | Đánh giá |
| --- | --- |
| `alt="Hình 1"` | Không truyền đạt thông tin của sơ đồ. |
| `alt="Hình ảnh biểu đồ"` | Quá chung chung. |
| `alt="body có hai nhánh header và main; bên dưới main là article"` | Mô tả được quan hệ chính trong sơ đồ. |
| `alt="Hình 1. Ví dụ cây DOM của một trang HTML."` | Có thể lặp chú thích nhưng chưa giải thích sơ đồ biểu đạt gì. |

Không phải mọi ảnh đều cần `figure`; `figure` phù hợp khi ảnh là một đơn vị nội dung tự chứa có thể được tham chiếu hoặc chú thích. Ngược lại, có `figcaption` cũng không tự động miễn yêu cầu viết `alt` phù hợp cho `img`.

## 7. Ảnh phức tạp: `alt` ngắn và mô tả dài ở gần

Biểu đồ, sơ đồ quy trình, bản đồ thông tin và ảnh chứa nhiều dữ liệu thường **không thể được thay thế đầy đủ bằng một câu ngắn**. Đặt thông tin cốt lõi trong `alt`, đồng thời cung cấp phần giải thích hoặc bảng dữ liệu **bằng HTML có thể đọc được**.

### Ví dụ: biểu đồ cột về số bài học đã hoàn thành

Giả sử biểu đồ có ba cột, với số liệu minh họa: tháng 1 là 12 bài, tháng 2 là 18 bài, tháng 3 là 24 bài. Cách viết:

```html
<figure>
  <img
    src="/images/tien-do-ba-thang.webp"
    alt="Biểu đồ cột: số bài hoàn thành tăng từ 12 lên 24 qua ba tháng"
    width="800"
    height="480">

  <figcaption>
    Số bài học hoàn thành theo tháng (dữ liệu minh họa).
  </figcaption>
</figure>

<table>
  <caption>Số bài hoàn thành trong từng tháng</caption>
  <thead>
    <tr>
      <th scope="col">Tháng</th>
      <th scope="col">Số bài hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">1</th><td>12</td></tr>
    <tr><th scope="row">2</th><td>18</td></tr>
    <tr><th scope="row">3</th><td>24</td></tr>
  </tbody>
</table>
```

`alt` nêu xu hướng chính. Bảng HTML giữ **đầy đủ số liệu**, giúp người dùng kiểm tra từng giá trị, sao chép dữ liệu hoặc tiếp cận qua trình đọc màn hình. Không nhét toàn bộ bảng vào một `alt` rất dài. Nếu bảng đã xuất hiện ngay sát biểu đồ và truyền tải **toàn bộ** nội dung biểu đồ, có thể dùng `alt` ngắn như “Biểu đồ cột minh họa dữ liệu trong bảng bên dưới”, tùy mục đích của biểu đồ.

### Ví dụ: sơ đồ quy trình

```html
<figure>
  <img
    src="/images/qua-trinh-tai-trang.webp"
    alt="Sơ đồ trình duyệt phân tích HTML, tạo DOM rồi kết hợp CSS để hiển thị"
    width="900"
    height="300">
  <figcaption>Luồng xử lý cơ bản của một trang HTML.</figcaption>
</figure>

<ol>
  <li>Trình duyệt nhận và phân tích tài liệu HTML.</li>
  <li>Các phần tử và nút văn bản được tổ chức thành DOM.</li>
  <li>Thông tin CSS được kết hợp để tính bố cục và vẽ nội dung.</li>
</ol>
```

Ở ví dụ này, danh sách có thứ tự là phương án thay thế hữu ích cho các mũi tên trong sơ đồ. Mô tả dài cần diễn đạt được **mối quan hệ, thứ tự hoặc dữ liệu**, không chỉ liệt kê các hình dạng “ba hộp chữ nhật nối bằng hai mũi tên”.

Đối với bản đồ cung cấp đường đi, hãy viết **địa chỉ, điểm đến và chỉ dẫn quan trọng** trong HTML. Một `alt` chỉ ghi “Bản đồ” không đủ cho người cần biết cách đến địa điểm. Nếu bản đồ nhúng từ dịch vụ ngoài không tải, trang vẫn nên có thông tin địa chỉ và hướng dẫn dưới dạng văn bản.

## 8. Ảnh chứa chữ, công thức và trạng thái

### Ảnh chứa văn bản

Hạn chế đặt văn bản thiết yếu trong ảnh vì chữ có thể khó phóng to, dịch, chọn hoặc thay đổi kiểu hiển thị. Nếu ảnh bắt buộc chứa chữ, văn bản thay thế cần truyền đạt **thông điệp của phần chữ có ý nghĩa**:

```html
<img
  src="/images/biển-báo.webp"
  alt="Biển báo ghi: Lối thoát hiểm bên trái"
  width="480"
  height="280">
```

Trong ví dụ, nội dung trên biển là thông tin cần truyền đạt, không phải một lời mô tả như “Một biển màu xanh”. Khi có thể, hãy đưa thông điệp “Lối thoát hiểm bên trái” thành văn bản HTML thực và chỉ dùng hình để minh họa.

### Công thức và ký hiệu

Nếu hình biểu diễn công thức hoặc ký hiệu học thuật, `alt` cần truyền tải **ý nghĩa có thể đọc** thay vì chỉ ghi “công thức toán”. Với công thức phức tạp, dùng MathML hoặc bản diễn giải văn bản thích hợp có thể giúp người dùng hiểu và tương tác hơn một ảnh chứa ký tự.

### Biểu tượng trạng thái

Nếu ứng dụng chỉ dùng dấu tích xanh hoặc dấu chéo đỏ để báo “Đạt” hay “Không đạt”, người dùng không nhìn màu có thể mất thông tin. Cách an toàn là đưa trạng thái vào nội dung HTML:

```html
<p>
  <img src="/icons/check.svg" alt="" width="20" height="20">
  <strong>Trạng thái: Đã hoàn thành</strong>
</p>
```

Vì trạng thái đã được viết bằng chữ, biểu tượng có thể dùng `alt=""`. Nếu biểu tượng là **nguồn duy nhất** cho trạng thái, nó phải có văn bản thay thế tương ứng, ví dụ `alt="Đã hoàn thành"`, nhưng tốt hơn nên hiển thị trạng thái bằng chữ cho tất cả người dùng.

## 9. `alt` với `picture`, `srcset` và ảnh tải chậm

Trên màn hình nhỏ, trang có thể sử dụng nhiều phiên bản của một ảnh. Dù ảnh được chọn bởi trình duyệt thay đổi theo kích thước hoặc mật độ điểm ảnh, nội dung thay thế vẫn nằm trên **phần tử `img`**:

```html
<picture>
  <source
    srcset="/images/so-do-nho.webp"
    media="(max-width: 40rem)">
  <source
    srcset="/images/so-do-lon.webp"
    media="(min-width: 40.001rem)">
  <img
    src="/images/so-do-lon.webp"
    alt="Sơ đồ gồm ba bước: đọc HTML, tạo DOM và vẽ trang"
    width="800"
    height="450">
</picture>
```

`<source>` chọn tài nguyên theo điều kiện; `alt` không được đặt trên `source`. Hai phiên bản của ảnh trong ví dụ cần cùng truyền đạt **một ý nghĩa cơ bản**. Nếu thiết kế responsive thay đổi hẳn nội dung cốt lõi của ảnh, phải xem lại cách cung cấp văn bản thay thế và nội dung đi kèm sao cho thông tin không bị thất lạc ở từng kích thước màn hình.

Một cách khác dùng `srcset` trên `img` khi các tệp khác độ phân giải nhưng tương đương về nội dung:

```html
<img
  src="/images/anh-400.webp"
  srcset="/images/anh-400.webp 400w,
          /images/anh-800.webp 800w"
  sizes="(max-width: 40rem) 100vw, 40rem"
  alt="Người học đang đọc tài liệu HTML trên máy tính"
  width="800"
  height="500">
```

`srcset` và `sizes` hỗ trợ trình duyệt chọn tài nguyên phù hợp, trong khi `alt` mô tả **nội dung**; đây là hai nhiệm vụ độc lập.

### Khi ảnh tải chậm hoặc bị lỗi

Ảnh có thể bị thiếu tệp, mạng mất kết nối hoặc trình duyệt chặn tài nguyên. Ngay từ HTML đầu tiên, hãy:

- Ghi `alt` có ý nghĩa (hoặc `alt=""` có chủ đích) thay vì đợi JavaScript bổ sung sau.
- Đặt `width` và `height` hợp lý để trình duyệt có thể dành không gian trước khi tải và giảm sự dịch chuyển bố cục.
- Giữ mô tả quan trọng và chức năng chính bằng văn bản HTML, đặc biệt với sơ đồ phức tạp, biểu đồ và ảnh chứa chữ.
- Dùng CSS như `max-width: 100%; height: auto;` để ảnh không tràn vùng chứa trên điện thoại.
- Cân nhắc `loading="lazy"` cho ảnh ở xa vùng nhìn ban đầu khi có lợi; **không trì hoãn ảnh quan trọng ngay đầu trang chỉ vì muốn dùng lazy loading**.

Ví dụ:

```html
<img
  src="/images/minh-hoa.webp"
  alt="Trang tài liệu gồm phần đầu, nội dung chính và chân trang"
  width="800"
  height="500"
  loading="lazy">
```

```css
img {
  max-width: 100%;
  height: auto;
}
```

Ảnh thiếu tài nguyên không được giả định sẽ biến mất hoàn toàn hoặc luôn hiện một dòng `alt` giống nhau ở mọi trình duyệt. Kiểm tra trình đọc màn hình và giao diện không có ảnh để chắc chắn **nội dung quan trọng còn được diễn đạt đúng**.

## 10. Những lỗi `alt` thường gặp

| Lỗi | Vì sao chưa phù hợp | Cách sửa |
| --- | --- | --- |
| `alt="image.png"`, `alt="DSC_0012.jpg"` | Tên tệp không nói lên nội dung hay chức năng. | Mô tả thông tin/đích đến có ý nghĩa trong ngữ cảnh. |
| `alt="Hình ảnh"`, `alt="Ảnh minh họa"` cho ảnh có dữ liệu | Quá chung chung, không thay thế thông tin. | Nêu dữ kiện chính hoặc quan hệ mà ảnh thể hiện. |
| `alt="Kính lúp"` trên nút chỉ có biểu tượng tìm kiếm | Người dùng biết hình dạng nhưng chưa biết chức năng. | Dùng `alt="Tìm kiếm"` hoặc đặt tên truy cập được tương đương cho nút. |
| `alt=""` cho ảnh là nội dung duy nhất của liên kết nhưng không có nhãn khác | Liên kết có thể không có tên rõ ràng. | Viết `alt` cho đích đến/hành động hoặc bổ sung nhãn cho liên kết. |
| Mọi ảnh trang trí đều bỏ thuộc tính `alt` | Công nghệ hỗ trợ có thể đọc tên tệp hoặc URL. | Khai báo `alt=""` rõ ràng. |
| Chép nguyên chú thích vào `alt` mà không xét nội dung ảnh | Có thể gây lặp và bỏ sót thông tin quan trọng trong ảnh. | Dùng `figcaption` cho chú thích hiển thị và `alt` cho nội dung cần thay thế. |
| Nhồi từ khóa SEO vào `alt` | Tăng nhiễu, không giúp người đọc hiểu ảnh. | Viết tự nhiên theo mục đích thực của ảnh. |
| Mô tả màu sắc, họa tiết dài nhưng bỏ qua kết quả hoặc xu hướng biểu đồ | Không thay thế được thông tin chính. | Tóm tắt kết luận và cung cấp bảng/mô tả chi tiết bằng HTML. |
| Dùng `title` hoặc placeholder thay `alt` | Không bảo đảm truy cập được trên mọi thiết bị/công nghệ hỗ trợ. | Viết `alt` phù hợp cho `img`, dùng nhãn chữ nếu cần. |
| Dùng ảnh CSS nền cho cảnh báo quan trọng, không có chữ | Mất thông tin nếu ảnh không tải hoặc người dùng không nhìn ảnh. | Đưa cảnh báo vào nội dung HTML. |

Không phải mọi `alt` cần bắt đầu bằng “Ảnh của…” hoặc “Hình ảnh…”: vai trò ảnh thường đã được công nghệ hỗ trợ xác định. Khi loại ảnh là thông tin có ý nghĩa, như “Ảnh chụp màn hình” hoặc “Biểu đồ cột”, bạn có thể nêu nó để giúp hiểu bối cảnh, nhưng không nên lặp vô ích.

## 11. Ví dụ HTML hoàn chỉnh: ba vai trò của ảnh

Ví dụ sau kết hợp ảnh thông tin, biểu tượng chức năng và hình trang trí. Các đường dẫn ảnh là ví dụ, phải thay bằng tài nguyên thật khi sử dụng trong dự án.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML qua hình ảnh</title>
  <style>
    body {
      max-width: 52rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }
    img { max-width: 100%; height: auto; }
    .decoration { display: block; margin-block: 1rem; }
    a:focus-visible, button:focus-visible, input:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <a href="/">
      <img
        src="/images/logo-web-html.svg"
        alt="Trang chủ WEB_HTML"
        width="140"
        height="44">
    </a>

    <h1>Học HTML qua hình ảnh</h1>
    <img
      class="decoration"
      src="/images/hoa-tiet.webp"
      alt=""
      width="800"
      height="120">
  </header>

  <main>
    <article>
      <h2>Cấu trúc của trang</h2>
      <p>Một trang có thể gồm header, main và footer.</p>

      <figure>
        <img
          src="/images/cau-truc.webp"
          alt="Sơ đồ xếp dọc: header ở đầu, main ở giữa và footer ở cuối"
          width="800"
          height="420">
        <figcaption>
          Hình 1. Các vùng cơ bản của một tài liệu HTML.
        </figcaption>
      </figure>

      <h2>Tìm bài học</h2>
      <form action="/tim-kiem" method="get" role="search">
        <label for="q">Từ khóa</label>
        <input id="q" name="q" type="search">
        <button type="submit">
          <img
            src="/icons/search.svg"
            alt="Tìm kiếm"
            width="24"
            height="24">
        </button>
      </form>
    </article>
  </main>
</body>
</html>
```

Kiểm tra theo mục đích:

1. **Logo trong liên kết:** `alt="Trang chủ WEB_HTML"` mô tả nơi liên kết đưa người dùng đến.
2. **Họa tiết đầu trang:** `alt=""` vì bỏ ảnh đi không làm mất nội dung.
3. **Sơ đồ trang:** `alt` nêu quan hệ vị trí của các vùng; `figcaption` đặt chú thích hiển thị.
4. **Biểu tượng trong nút tìm kiếm:** `alt="Tìm kiếm"` đóng góp tên hành động cho nút.
5. **Khi CSS hoặc JavaScript lỗi:** tiêu đề, đoạn văn, biểu mẫu HTML và văn bản thay thế vẫn có trong DOM. Liên kết đến trang chủ vẫn có hành vi gốc; việc tìm kiếm thực tế cần endpoint `/tim-kiem` hoạt động.

## 12. Kiểm thử khả năng tiếp cận và xử lý ảnh lỗi

Không đánh giá chất lượng `alt` chỉ bằng việc nhìn ảnh. Một quy trình kiểm thử:

1. **Đọc trang như không có ảnh:** tạm chặn tải ảnh trong DevTools hoặc đổi `src` của bản thử nghiệm thành đường dẫn không tồn tại. Nội dung còn đủ để hiểu và thao tác không?
2. **Duyệt bằng bàn phím:** dùng `Tab` đến các liên kết/nút có biểu tượng; tên và hành động có rõ ràng không? Có điều khiển chỉ hoạt động khi nhấp chuột không?
3. **Dùng trình đọc màn hình khi có thể:** kiểm tra tên truy cập được của liên kết và nút; ảnh trang trí có bị đọc thừa tên tệp không? Chú thích có bị đọc lặp với `alt` không?
4. **Kiểm tra ảnh thông tin:** người chưa từng nhìn ảnh có thể trả lời điều mà ảnh muốn truyền tải chỉ bằng `alt` và văn bản xung quanh không?
5. **Kiểm tra ảnh phức tạp:** các số liệu, thứ tự bước hoặc kết luận đã có trong bảng, danh sách hay văn bản thực chưa?
6. **Thử màn hình hẹp, phóng to và mạng chậm:** ảnh có tràn màn hình hoặc làm nhảy bố cục không? Nội dung quan trọng có xuất hiện trong HTML trước khi ảnh tải xong không?
7. **Xét lại ngữ cảnh mỗi lần tái sử dụng ảnh:** cùng tệp ảnh trong thẻ sản phẩm, bài hướng dẫn và nút bấm có thể cần ba văn bản thay thế khác nhau.

Khi kiểm tra trong DevTools, hãy quan sát phần tử `img` trong DOM và tên truy cập được của phần tử tương tác bao ngoài. Một thuộc tính `alt` tồn tại về mặt cú pháp chưa bảo đảm nó **đúng mục đích**; kiểm thử cần xem ảnh góp phần gì trong toàn trang.

Các nguyên tắc này gắn với tiêu chí **WCAG 1.1.1 Non-text Content**: nội dung phi văn bản cần phương án thay thế bằng văn bản phục vụ mục đích tương đương, với cách xử lý riêng cho các loại nội dung như điều khiển, trang trí và nội dung phức tạp. Tham khảo thêm [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/) để đối chiếu các tình huống hình ảnh thường gặp.

## 13. Bài tập thực hành

### Bài 1: Phân loại ảnh

Một trang có bốn trường hợp:

1. Ảnh chụp sơ đồ gồm ba bước tạo DOM, được dùng để giải thích trình tự xử lý trang.
2. Biểu tượng hình kính lúp là nội dung duy nhất của nút gửi biểu mẫu tìm kiếm.
3. Họa tiết sóng ở nền trang, chỉ dùng để trang trí.
4. Biểu tượng tải xuống nằm cạnh dòng chữ “Tải giáo trình PDF” trong cùng liên kết.

Hãy xác định loại ảnh và viết `alt` phù hợp cho từng trường hợp; giải thích vì sao (3) và (4) có thể cùng dùng `alt=""` dù một ảnh đứng riêng và một ảnh nằm trong liên kết.

### Bài 2: Sửa liên kết chỉ chứa ảnh

```html
<a href="/khoa-hoc/html">
  <img src="/images/html.svg" alt="Biểu tượng màu cam">
</a>
```

Liên kết mở trang khóa học HTML. Hãy sửa `alt` để người dùng biết đích đến mà không cần nhìn biểu tượng.

### Bài 3: Tránh lặp nội dung

```html
<a href="/tai-lieu">
  <img src="/icons/download.svg" alt="Tải tài liệu">
  Tải tài liệu
</a>
```

Giải thích vấn đề có thể xảy ra với tên truy cập được của liên kết và sửa `alt` của ảnh cho phù hợp.

### Bài 4: Viết phương án thay thế cho biểu đồ

Một biểu đồ có số lượt hoàn thành bài học theo ba tuần: tuần 1 là 5, tuần 2 là 10, tuần 3 là 15. Hãy viết `alt` thể hiện xu hướng và đề xuất cách đưa các số liệu chính xác vào HTML để người đọc có thể tra cứu khi không thấy biểu đồ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) Ảnh thông tin, ví dụ `alt="Sơ đồ ba bước: đọc HTML, tạo DOM, hiển thị trang"`; (2) ảnh chức năng, `alt="Tìm kiếm"`; (3) ảnh trang trí, `alt=""`; (4) ảnh dư thừa về thông tin vì đã có chữ “Tải giáo trình PDF”, `alt=""`. Ở (4), liên kết vẫn có tên nhờ văn bản bên cạnh biểu tượng, còn ở (3), ảnh không chứa dữ kiện cần đọc.

**Bài 2:** Có thể viết `<img src="/images/html.svg" alt="Mở khóa học HTML">`. Khi chỉ có ảnh trong liên kết, `alt` nên nêu đích hoặc hành động. Nếu ảnh có chữ “HTML” nhưng không phải tên đích, đừng chỉ mô tả hình thức.

**Bài 3:** Dùng `alt=""` cho ảnh: `<img src="/icons/download.svg" alt="">`. Người dùng đã có tên liên kết “Tải tài liệu” từ nội dung chữ; việc lặp cùng cụm trong `alt` có thể khiến tên được đọc hai lần.

**Bài 4:** `alt="Biểu đồ cho thấy số lượt hoàn thành tăng đều từ 5 lên 15 trong ba tuần"`. Đặt một bảng HTML bên cạnh hoặc dưới biểu đồ với hai cột “Tuần” và “Số lượt hoàn thành”, lần lượt chứa dữ liệu `1–5`, `2–10`, `3–15`. Bảng cung cấp giá trị chính xác, còn `alt` tóm tắt xu hướng.

</details>

## Ghi nhớ

- **Ảnh mang thông tin:** `alt` nêu điều người dùng cần hiểu từ ảnh, phù hợp ngữ cảnh của trang.
- **Ảnh chức năng:** `alt` nêu **hành động hoặc đích đến** khi ảnh là nguồn tên chính của một nút/liên kết.
- **Ảnh trang trí hoặc ảnh đã được văn bản thay thế đầy đủ:** viết rõ `alt=""`; không chỉ bỏ thuộc tính.
- **Ảnh phức tạp:** `alt` tóm tắt, còn dữ kiện hoặc mô tả quan hệ đầy đủ được trình bày bằng HTML.
- `alt` không thay thế tiêu đề, chú thích hiển thị, nhãn biểu mẫu hoặc văn bản hướng dẫn; hãy kết hợp các thành phần đúng mục đích.

Trong **WEB_HTML**, một bức ảnh được xử lý tốt khi người dùng vẫn hiểu thông điệp hoặc thực hiện được hành động tương đương dù không nhìn thấy ảnh. Phân loại theo vai trò, viết `alt` theo ngữ cảnh và giữ nội dung chính trong cấu trúc HTML giúp trang dễ tiếp cận và hữu ích ngay cả khi mạng chậm hoặc tài nguyên hình ảnh thất bại.
