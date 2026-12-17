# Tránh dựa vào kích thước chữ để thể hiện quan hệ giữa các phần

Một trang có tiêu đề lớn, tiêu đề nhỏ và nhiều đoạn văn chưa chắc đã có **cấu trúc nội dung rõ ràng**. Nếu tác giả chỉ tăng hoặc giảm `font-size` bằng CSS, người nhìn có thể nhận ra các khối chữ khác nhau, nhưng trình duyệt và công nghệ hỗ trợ không tự hiểu khối nào là tên trang, khối nào là mục chính và khối nào là mục con.

Trong HTML, hãy dùng **phần tử tiêu đề `<h1>` đến `<h6>`** để biểu diễn **cấp độ và quan hệ của các đề mục**. Sau đó mới dùng CSS để quyết định kích thước, màu sắc, kiểu chữ và khoảng cách. Hai công việc này liên quan với nhau, nhưng không thay thế nhau.

Đây là một nguyên tắc của chương **Tiêu đề và văn bản** trong module **WEB_HTML**: xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận và có cấu trúc để trình duyệt phân tích thành DOM. Khi CSS hoặc JavaScript tải chậm hay lỗi, các tiêu đề đúng ngữ nghĩa vẫn cho người đọc thấy trật tự nội dung mà không phải phụ thuộc hoàn toàn vào kiểu trình bày.

Sau bài học, bạn có thể:

- Phân biệt **cấp tiêu đề trong HTML** và **kích thước hiển thị bằng CSS**.
- Xây dựng hệ thống `h1`–`h6` phản ánh đúng quan hệ phần, mục và mục con.
- Nhận biết các lỗi như tạo tiêu đề bằng `div`, dùng `h1` chỉ vì muốn chữ to, hoặc bỏ qua cấp tiêu đề không có chủ đích.
- Tổ chức `main`, `article`, `section` và `aside` cùng tiêu đề theo nội dung thực tế.
- Kiểm tra thứ bậc đề mục bằng DOM, công cụ trợ năng và tình huống thiếu CSS.
- Tạo một trang có cấu trúc dùng được với bàn phím, trình đọc màn hình và trong điều kiện tải tài nguyên không ổn định.

## 1. Kích thước chữ không phải quan hệ ngữ nghĩa

So sánh hai cách đánh dấu sau:

~~~html
<!-- Chỉ định dạng trực quan: không tạo cấp tiêu đề -->
<div class="title-large">Tài liệu HTML</div>
<div class="title-medium">Cấu trúc trang</div>
<p>Giải thích vai trò của các vùng nội dung.</p>
~~~

~~~html
<!-- Có cấp tiêu đề HTML rõ ràng -->
<h1>Tài liệu HTML</h1>
<h2>Cấu trúc trang</h2>
<p>Giải thích vai trò của các vùng nội dung.</p>
~~~

Giả sử CSS:

~~~css
.title-large {
  font-size: 2rem;
  font-weight: 700;
}

.title-medium {
  font-size: 1.5rem;
  font-weight: 700;
}
~~~

Hai phiên bản có thể **trông tương tự nhau** trên màn hình. Nhưng trong DOM:

- Phiên bản thứ nhất có hai phần tử `div`, vốn không tự cung cấp vai trò đề mục. Chúng chỉ được định dạng cho giống tiêu đề.
- Phiên bản thứ hai có `h1` và `h2`, thể hiện lần lượt **tiêu đề cấp một** và **tiêu đề cấp hai**. Công nghệ hỗ trợ thường có thể liệt kê và điều hướng theo các heading này.
- Khi CSS không tải, phiên bản có `h1`/`h2` vẫn giữ ý nghĩa cấp bậc và thường được trình duyệt hiển thị theo kiểu mặc định tương ứng.

**Nguyên tắc:** chọn phần tử HTML theo **vai trò của nội dung** rồi dùng CSS để định dạng. Không suy ngược cấp tiêu đề từ số pixel trên màn hình.

### Ba khái niệm khác nhau

| Khái niệm | Ví dụ | Điều được biểu diễn |
| --- | --- | --- |
| Cấp tiêu đề HTML | `<h2>Phương pháp</h2>` | “Phương pháp” là đề mục cấp hai trong cấu trúc nội dung. |
| Kích thước chữ CSS | `font-size: 1.75rem` | Chữ được vẽ lớn cỡ nào trong bố cục hiện tại. |
| Độ đậm/nhấn mạnh trong câu | `<strong>Quan trọng</strong>` | Tầm quan trọng của một cụm từ trong ngữ cảnh; không tạo đề mục mới. |

Việc tiêu đề cấp hai được thiết kế nhỏ hơn tiêu đề cấp ba trong một giao diện cụ thể **không làm chúng đổi cấp**. Cấu trúc ở HTML và hình thức ở CSS là hai quyết định độc lập.

## 2. `h1` đến `h6` mô tả thứ bậc của đề mục

HTML cung cấp sáu cấp tiêu đề:

| Phần tử | Thường dùng cho | Ví dụ |
| --- | --- | --- |
| `h1` | Chủ đề tổng thể của trang hoặc nội dung độc lập chính. | `Hướng dẫn HTML` |
| `h2` | Các phần chính dưới chủ đề cấp một. | `Cấu trúc tài liệu` |
| `h3` | Mục con của một phần cấp hai. | `Phần head` |
| `h4` | Mục con sâu hơn của `h3`. | `Khai báo charset` |
| `h5` | Cấp sâu hơn khi nội dung thật sự phức tạp. | `Các trường hợp ngoại lệ` |
| `h6` | Cấp sâu nhất được HTML cung cấp. | `Ví dụ chi tiết` |

Đây là **thứ bậc của chủ đề**, không phải sáu mức kích thước cố định. Trình duyệt thường cung cấp kiểu dáng mặc định có phân biệt cấp, nhưng tác giả có thể thay đổi cách trình bày bằng CSS.

Ví dụ một bài viết được tổ chức hợp lý:

~~~html
<main>
  <article>
    <h1>Học HTML có ngữ nghĩa</h1>
    <p>Bài học về cách mô tả cấu trúc nội dung.</p>

    <section>
      <h2>Cấu trúc tài liệu</h2>
      <p>Trang HTML có vùng siêu dữ liệu và nội dung chính.</p>

      <h3>Vùng head</h3>
      <p>Chứa title và các thông tin về tài liệu.</p>

      <h3>Vùng body</h3>
      <p>Chứa nội dung trang dành cho người dùng.</p>
    </section>

    <section>
      <h2>Đề mục và văn bản</h2>
      <p>Chọn cấp tiêu đề theo quan hệ giữa các phần.</p>
    </section>
  </article>
</main>
~~~

Quan hệ đề mục:

~~~text
h1 Học HTML có ngữ nghĩa
├── h2 Cấu trúc tài liệu
│   ├── h3 Vùng head
│   └── h3 Vùng body
└── h2 Đề mục và văn bản
~~~

Sơ đồ trên thể hiện **quan hệ chủ đề người viết muốn truyền đạt**, không phải mọi quan hệ cha–con trực tiếp trong DOM: phần tử `h3` nằm trong `section` tương ứng, chứ bản thân `h2` không phải phần tử cha chứa `h3`. Cây DOM và thứ bậc khái niệm của các đề mục là hai cách nhìn bổ sung cho nhau.

### Đi từ cấp cha đến cấp con

Khi bắt đầu một mục con của `h2`, thường sử dụng `h3`. Khi các mục con ngang hàng, dùng cùng một cấp:

~~~html
<h1>Khoá học HTML</h1>
<h2>Phần 1: Tài liệu</h2>
<h3>Thẻ mở và thẻ đóng</h3>
<h3>Thuộc tính</h3>
<h2>Phần 2: Ngữ nghĩa</h2>
<h3>Tiêu đề và đoạn văn</h3>
~~~

Tránh nhảy từ `h2` trực tiếp tới `h4` chỉ vì kiểu CSS của `h4` đang nhỏ vừa ý:

~~~html
<!-- Thứ bậc gây khó hiểu: thiếu cấp h3 giữa phần và mục con -->
<h1>Khóa học HTML</h1>
<h2>Phần 1: Tài liệu</h2>
<h4>Thẻ mở và thẻ đóng</h4>
~~~

Một bước nhảy cấp tiêu đề **không nhất thiết làm trình duyệt không thể phân tích HTML** hoặc gây lỗi cú pháp, nhưng thường khiến người đọc dùng danh sách heading khó hình dung quan hệ. Nếu đây thực sự là mục con trực tiếp của `h2`, hãy dùng `h3` và định dạng bằng CSS.

### Có bắt buộc chỉ một `h1` không?

HTML không đơn giản áp một quy tắc cú pháp “mọi trang chỉ được có đúng một `h1`” trong mọi ngữ cảnh. Tuy vậy, với **một trang tài liệu độc lập**, đặt một `h1` dễ nhận biết cho chủ đề chính thường giúp người đọc và trình đọc màn hình định hướng tốt hơn. Các phần chính tiếp theo nên đi xuống `h2`, rồi `h3` theo quan hệ nội dung.

Đừng dựa vào giả định rằng mỗi `section` hoặc `article` tự động “đặt lại” cấp tiêu đề và mọi tiêu đề bên trong có thể dùng `h1`. Những thuật toán đề cương tự động từng được thảo luận trong HTML **không phải cơ chế điều hướng heading mà bạn nên trông chờ trong trình duyệt hoặc công nghệ hỗ trợ hiện hành**. Hãy chọn cấp heading tường minh theo toàn bộ cấu trúc trang.

## 3. CSS có thể làm hai cấp tiêu đề trông giống nhau

Cùng cấp tiêu đề có thể có nhiều kiểu trình bày tùy ngữ cảnh, và hai cấp khác nhau có thể có kích thước trùng nhau mà vẫn khác vai trò:

~~~html
<main>
  <h1 class="page-heading">Thư viện học tập</h1>
  <section>
    <h2 class="section-heading">Bài mới</h2>
    <p>Những bài học vừa được cập nhật.</p>
  </section>
</main>
~~~

~~~css
.page-heading {
  font-size: clamp(1.75rem, 4vw, 2.5rem);
  line-height: 1.2;
}

.section-heading {
  font-size: clamp(1.5rem, 3vw, 2rem);
  line-height: 1.3;
}

@media (max-width: 40rem) {
  .page-heading,
  .section-heading {
    font-size: 1.5rem;
  }
}
~~~

Ở màn hình nhỏ, `h1` và `h2` có thể cùng cỡ `1.5rem`. **Chúng vẫn là hai cấp khác nhau** trong DOM và trong giao diện điều hướng heading của công nghệ hỗ trợ. Độ lớn thị giác không bắt buộc phải tỉ lệ tuyến tính với số cấp.

Nếu một `h3` cần nổi bật hơn `h2` vì thiết kế thẻ bài, hãy sửa CSS của `h3`, không đổi nó thành `h1` chỉ vì muốn tăng kích thước:

~~~html
<h2>Danh sách bài viết</h2>
<ul class="article-list">
  <li>
    <article>
      <h3 class="card-title">
        <a href="/bai-viet/semantic">Ngữ nghĩa HTML</a>
      </h3>
      <p>Tìm hiểu cấu trúc tiêu đề và nội dung.</p>
    </article>
  </li>
</ul>
~~~

~~~css
.card-title {
  font-size: 1.75rem;
  font-weight: 700;
}
~~~

Trong trường hợp này, `h3` là mục con của phần “Danh sách bài viết”, dù có thể hiển thị rất to.

### Kích thước tương đối và khả năng phóng to chữ

Sử dụng `rem`, `em` và các hàm CSS như `clamp()` một cách phù hợp có thể giúp bố cục thích ứng với cài đặt chữ và kích thước màn hình. Nhưng bản thân việc dùng đơn vị tương đối **không bảo đảm** trang dễ tiếp cận: vẫn phải thử phóng to, xuống dòng, độ tương phản và bố cục khi văn bản dài. Tránh cố định chiều cao vùng chứa khiến tiêu đề bị cắt khi người dùng phóng chữ.

## 4. `section`, `article` và tiêu đề: cấu trúc nhóm nội dung

Các phần tử nhóm nội dung như `main`, `article`, `section`, `nav` và `aside` cung cấp thông tin về **chức năng của vùng**. Heading cung cấp thông tin về **chủ đề và cấp của phần nội dung**. Dùng kết hợp khi có ý nghĩa.

Ví dụ:

~~~html
<main>
  <h1>Kiến thức HTML</h1>

  <section aria-labelledby="fundamentals-heading">
    <h2 id="fundamentals-heading">Nền tảng</h2>
    <p>Tổng quan về cấu trúc và phần tử.</p>
  </section>

  <section aria-labelledby="practice-heading">
    <h2 id="practice-heading">Thực hành</h2>
    <p>Các bài tập áp dụng HTML đúng ngữ nghĩa.</p>

    <article>
      <h3>Bài tập: cấu trúc một trang</h3>
      <p>Tạo một tài liệu có tiêu đề và vùng nội dung chính.</p>
    </article>
  </section>
</main>
~~~

Ở đây:

- `main` xác định nội dung chính của trang.
- Hai `section` nhóm các phần có chủ đề riêng; `h2` đặt tên và thứ bậc của chúng.
- `aria-labelledby` liên kết tên mỗi vùng `section` với tiêu đề tương ứng. Khi một `section` có tên dễ tiếp cận, nó có thể được công nghệ hỗ trợ xem như một vùng (*region landmark*). Không cần gắn `aria-labelledby` vào mọi `section` nhỏ nếu việc tạo thêm nhiều landmark chỉ gây nhiễu.
- `article` đại diện cho một bài tập có nội dung tương đối độc lập; `h3` thể hiện vị trí của nó dưới phần “Thực hành”.

**Quan trọng:** `section` không phải một chiếc hộp trang trí để thay `div`. Dùng `section` khi nhóm nội dung có chủ đề có thể nhận biết, thường được giới thiệu bằng một tiêu đề. Nếu chỉ cần container để đặt lưới CSS hoặc thêm khoảng cách, `div` vẫn phù hợp.

### Khi đề mục nằm trong `aside` hoặc `nav`

~~~html
<main>
  <h1>Học HTML</h1>
  <h2>Tiêu đề và văn bản</h2>
  <p>Nội dung bài học chính.</p>
</main>

<aside aria-labelledby="related-heading">
  <h2 id="related-heading">Đọc thêm</h2>
  <ul>
    <li><a href="/html/links">Liên kết HTML</a></li>
    <li><a href="/html/lists">Danh sách HTML</a></li>
  </ul>
</aside>
~~~

`aside` là vùng bổ sung liên quan, còn `h2` “Đọc thêm” là một đề mục cấp hai phù hợp ở cấu trúc minh họa. Không cần đặt heading của mọi vùng phụ thành `h6` chỉ vì chữ nhỏ trên màn hình. Chọn cấp dựa vào vai trò và vị trí logic trong nội dung.

`nav` diễn đạt một vùng liên kết điều hướng quan trọng; nó có thể có tên vùng qua `aria-label` hoặc `aria-labelledby`. Không phải mọi cụm liên kết hoặc mọi menu hình thức đều cần tạo thêm heading trong nội dung. Hãy xem xét khả năng điều hướng thực tế thay vì tạo đề mục chỉ để thỏa một khuôn mẫu máy móc.

## 5. Đoạn văn, nhấn mạnh và chú thích không phải heading

Trong một bài học, nhiều đoạn chữ có thể được làm nổi bật nhưng **không phải tên của một phần hoặc mục**.

~~~html
<h2>Quy tắc đặt tên</h2>
<p>
  <strong>Lưu ý:</strong> mỗi giá trị id nên duy nhất trong tài liệu.
</p>
<p>
  Dùng <em>từ ngữ rõ nghĩa</em> để người đọc hiểu mục đích.
</p>
<p>
  <small>Ví dụ phục vụ việc học; không phải chính sách của sản phẩm.</small>
</p>
~~~

| Phần tử | Tác dụng ngữ nghĩa điển hình | Có tạo mục trong danh sách heading? |
| --- | --- | --- |
| `h1`–`h6` | Tiêu đề có cấp bậc. | Có. |
| `p` | Đoạn văn. | Không. |
| `strong` | Nội dung có tầm quan trọng mạnh trong ngữ cảnh. | Không. |
| `em` | Nhấn giọng, nhấn trọng tâm. | Không. |
| `small` | Thông tin phụ, chú thích bên lề hoặc lưu ý dạng chữ nhỏ. | Không. |
| `b` | Gây chú ý đến một đoạn mà không mang ý nghĩa nhấn mạnh quan trọng như `strong`. | Không. |
| `i` | Văn bản khác giọng hoặc thể loại, chẳng hạn thuật ngữ. | Không. |
| `span`, `div` | Container chung, không tự có ý nghĩa đề mục. | Không. |

Đừng chuyển mọi câu in đậm thành `h3`. Nếu “Lưu ý” chỉ mở đầu một câu ngắn trong đoạn, `strong` có thể phù hợp hơn. Nếu có một **mục riêng “Lưu ý về quyền truy cập”** gồm nhiều đoạn và các ví dụ, hãy dùng heading thích hợp cho mục đó.

Ví dụ **sai mục đích**:

~~~html
<!-- Chỉ muốn chữ to, nhưng lại tạo heading không có chủ đề riêng -->
<h2>Giảm giá 20%!</h2>
<p>Áp dụng cho hôm nay.</p>
~~~

Mẫu trên có thể hợp lý **nếu “Giảm giá 20%!” thực sự là tiêu đề của một phần nội dung**. Nếu đó chỉ là giá trị nổi bật trong một thẻ sản phẩm, không nên mặc định dùng `h2` chỉ vì cần chữ lớn:

~~~html
<article>
  <h2>Khóa học HTML</h2>
  <p class="promotion"><strong>Giảm giá 20%!</strong></p>
  <p>Ưu đãi áp dụng cho hôm nay.</p>
</article>
~~~

~~~css
.promotion {
  font-size: 1.75rem;
}
~~~

Việc một dòng chữ *có thể* là heading hay không phải được xác định theo **ngữ cảnh nội dung**, rồi mới đến thiết kế.

## 6. Tiêu đề tốt cần nói rõ phần nội dung phía sau

Thẻ `h2` đúng cấp nhưng có chữ mơ hồ vẫn khiến người dùng khó hiểu trang. Hãy đặt tên ngắn gọn, mô tả được chủ đề thực sự.

~~~html
<!-- Mơ hồ khi liệt kê heading -->
<h2>Thông tin</h2>
<h2>Thông tin</h2>
<h2>Thông tin</h2>
~~~

~~~html
<!-- Mỗi heading mô tả một phần rõ ràng -->
<h2>Điều kiện tham gia</h2>
<h2>Lịch học và thời lượng</h2>
<h2>Học phí và phương thức thanh toán</h2>
~~~

Một số nguyên tắc viết nội dung:

- **Dễ nhận biết khi đứng riêng:** nhiều trình đọc màn hình cho phép liệt kê tất cả tiêu đề. “Lịch học và thời lượng” rõ hơn “Chi tiết”.
- **Không để trống:** `<h2></h2>` hoặc heading chỉ chứa ký tự trang trí không tạo thông tin hữu ích.
- **Thứ bậc phản ánh ý nghĩa:** hai chủ đề ngang cấp dùng cùng cấp heading; mục con đi xuống một cấp.
- **Nhất quán với nội dung:** không đặt tiêu đề “Bảo mật” cho phần chỉ chứa bảng giá.
- **Tránh giả đề mục:** không dùng heading chỉ nhằm tạo khoảng cách lớn phía trên hoặc dưới; khoảng cách thuộc về CSS.
- **Đừng lặp quá nhiều cụm từ chung:** nhiều heading “Xem thêm” gây khó định hướng; dùng đề mục thể hiện chủ đề của từng vùng.

### Heading chứa liên kết

Heading có thể chứa một liên kết dẫn đến nội dung đầy đủ:

~~~html
<article>
  <h3><a href="/bai-viet/tieu-de">Cách viết tiêu đề HTML</a></h3>
  <p>Chọn cấp heading theo quan hệ nội dung.</p>
</article>
~~~

Người dùng có thể vừa điều hướng theo heading, vừa kích hoạt liên kết tới bài viết. Tránh đặt một tên heading không liên quan đến đích liên kết. Không cần bao toàn bộ `article` trong `a` nếu điều đó làm trải nghiệm focus hoặc tên liên kết trở nên khó hiểu.

## 7. Thứ tự đọc không phụ thuộc vào vị trí thị giác

Một vấn đề gần với kích thước chữ là **sắp xếp bố cục bằng CSS**. Nếu người viết chỉ dựa vào vị trí phần tử trên màn hình để thể hiện cấu trúc, thứ tự đọc DOM có thể không phản ánh điều mà người nhìn thấy.

Ví dụ:

~~~html
<main class="layout">
  <article class="main-article">
    <h1>Hướng dẫn HTML</h1>
    <h2>Cấu trúc tài liệu</h2>
    <p>Nội dung chính của bài học.</p>
  </article>

  <aside class="related">
    <h2>Bài liên quan</h2>
    <a href="/html/lists">Danh sách HTML</a>
  </aside>
</main>
~~~

~~~css
.layout {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(12rem, 1fr);
  gap: 2rem;
}

@media (max-width: 48rem) {
  .layout {
    grid-template-columns: 1fr;
  }
}
~~~

Ở màn hình rộng, bài chính ở bên trái và nội dung liên quan ở bên phải. Trên màn hình nhỏ, các phần xếp thành một cột theo thứ tự DOM. **Quan hệ `h1`/`h2` không thay đổi dù bố cục đổi**.

Tránh sử dụng `order` trong Flexbox hoặc các kỹ thuật sắp xếp Grid để đảo các phần chính theo cách khiến **thứ tự nhìn thấy và thứ tự đọc/focus bằng bàn phím khác nhau khó hiểu**. CSS có thể thay đổi vị trí trực quan, nhưng không tự cập nhật thứ tự DOM hay thứ tự điều hướng bàn phím.

Tương tự, không đưa nội dung thiết yếu chỉ vào `::before` hoặc `::after` để vẽ một heading “giả”. Nội dung thực cần nằm trong HTML để tồn tại khi CSS không tải và được công nghệ hỗ trợ xử lý phù hợp.

## 8. HTML đúng ngữ nghĩa vẫn hữu ích khi tài nguyên tải chậm

Trình duyệt nhận dữ liệu HTML, phân tích các thẻ để tạo DOM, rồi kết hợp CSS để tính kiểu và bố cục. Các script hoặc stylesheet có thể ảnh hưởng thời điểm nội dung được vẽ; hình ảnh có thể chậm hoặc không tải được. **Ngữ nghĩa của `h1`–`h6` không phụ thuộc vào kích thước chữ do CSS đặt**.

Ví dụ trang bài học hoàn chỉnh:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đề mục HTML đúng ngữ nghĩa</title>
    <link rel="stylesheet" href="/css/lesson.css">
    <script src="/js/lesson-features.js" defer></script>
  </head>
  <body>
    <a href="#noi-dung-chinh">Đến nội dung chính</a>

    <main id="noi-dung-chinh">
      <article>
        <h1>Đề mục HTML đúng ngữ nghĩa</h1>
        <p>Tìm hiểu cách tạo thứ bậc tiêu đề rõ ràng.</p>

        <section aria-labelledby="cau-truc">
          <h2 id="cau-truc">Cấu trúc tiêu đề</h2>
          <p>Dùng h1 đến h6 theo cấp độ chủ đề.</p>
          <h3>Ví dụ phần con</h3>
          <p>Mục này giải thích một phần nhỏ của cấu trúc.</p>
        </section>

        <section aria-labelledby="minh-hoa">
          <h2 id="minh-hoa">Minh họa cấu trúc</h2>
          <figure>
            <img src="/images/heading-tree.svg"
                 alt="Một h1 bao quát hai h2; h2 thứ nhất có một h3"
                 width="640" height="360">
            <figcaption>Các cấp tiêu đề trong một bài học.</figcaption>
          </figure>
        </section>

        <p><a href="/thuc-hanh/tieu-de">Làm bài thực hành</a>.</p>
      </article>
    </main>
  </body>
</html>
~~~

Với trang này:

1. **CSS lỗi:** heading, đoạn văn, hình và liên kết vẫn được trình duyệt hiểu theo phần tử HTML. Cách hiển thị mặc định có thể khác thiết kế, nhưng trật tự nội dung vẫn có ích.
2. **JavaScript lỗi:** nội dung học tập và liên kết tới bài thực hành đã tồn tại trong HTML nên vẫn có thể sử dụng. Script chỉ bổ sung tính năng phụ.
3. **Ảnh lỗi:** văn bản `alt` mô tả điều mà hình muốn truyền đạt; `figcaption` cho biết vai trò minh họa. Không nên chỉ đặt toàn bộ kiến thức quan trọng trong hình mà thiếu nội dung thay thế phù hợp.
4. **Người dùng chỉ dùng bàn phím:** liên kết đến nội dung chính và liên kết bài thực hành vẫn kích hoạt được; không cần click vào container `div` tự dựng.
5. **Người dùng sử dụng trình đọc màn hình:** cấu trúc `main`, `article`, `h1`, `h2`, `h3` và `lang="vi"` hỗ trợ việc định hướng. Mức hỗ trợ cụ thể còn phụ thuộc trình duyệt và công nghệ hỗ trợ.

Kiểu CSS và cơ chế hiển thị thực tế còn chịu ảnh hưởng của việc stylesheet hoặc script có thể chặn/hoãn quá trình vẽ, nên không thể khẳng định “có heading là trang luôn hiện ngay”. Giá trị của HTML có ngữ nghĩa là **nội dung cốt lõi và thứ bậc chủ đề không cần được tạo ra chỉ từ CSS hoặc JavaScript**.

## 9. Kiểm tra thứ bậc heading thay vì chỉ nhìn cỡ chữ

Hãy kiểm tra theo **nội dung và DOM**:

1. Đọc toàn bộ trang ở chế độ không có CSS hoặc chỉ xem cây DOM. Các phần và mục con có còn nhận biết được không?
2. Liệt kê các tiêu đề theo thứ tự đọc. Có `h1` xác định chủ đề chính không? Các `h2` có cùng vai trò? Mỗi `h3` có thực sự là mục con của phần `h2` gần nhất?
3. Xem các phần tử `section`, `article` và `aside` có nhóm nội dung phù hợp không; đừng tạo chúng chỉ để tạo khoảng cách hoặc đổi màu nền.
4. Thử điều hướng bằng bàn phím và, nếu có điều kiện, bằng tính năng danh sách heading của trình đọc màn hình.
5. Tắt CSS và JavaScript, thử mạng chậm và nội dung dài. Văn bản, liên kết và thông tin quan trọng có còn đọc được không?

### Xem danh sách heading trong Developer Tools

Mở **Developer Tools → Console** và chạy:

~~~javascript
const headingList = [...document.querySelectorAll("h1, h2, h3, h4, h5, h6")];

console.table(
  headingList.map((element) => ({
    cap: element.tagName,
    tieuDe: element.textContent.trim()
  }))
);
~~~

Ví dụ trang đã có `h1` “Học HTML”, `h2` “Cấu trúc trang”, `h3` “Vùng head” và `h2` “Văn bản”, kết quả dự kiến:

~~~text
H1  Học HTML
H2  Cấu trúc trang
H3  Vùng head
H2  Văn bản
~~~

Script minh họa chỉ **liệt kê phần tử**. Nó không thay thế việc đọc nội dung và đánh giá cấu trúc. Phần tử heading ẩn bằng `hidden` hoặc CSS vẫn có thể xuất hiện trong truy vấn DOM, nhưng thường không nằm trong cây tiếp cận khi thực sự bị ẩn; vì vậy khi kiểm tra trải nghiệm người dùng, cần quan sát cả trạng thái hiển thị và công nghệ hỗ trợ.

### Đối chiếu DevTools với mã nguồn

**View Source** cho biết HTML được gửi đến trình duyệt, còn bảng **Elements** thường cho thấy DOM đã được phân tích và có thể đã bị JavaScript sửa. Nếu ứng dụng tự tạo heading sau khi tải, nguồn ban đầu có thể chưa có cấu trúc đó. Khi mục tiêu là trang hoạt động trong điều kiện script lỗi, hãy đảm bảo phần tiêu đề và nội dung quan trọng có mặt ngay trong HTML ban đầu hoặc có phương án dựng trên máy chủ.

## 10. Những lỗi thường gặp

| Hiện tượng | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| `<div style="font-size: 32px">Giới thiệu</div>` được dùng thay heading. | Trông giống tiêu đề nhưng không tạo cấp tiêu đề. | Dùng `h1`–`h6` phù hợp, dùng CSS cho kích thước. |
| Dùng `h1` cho tất cả các thẻ bài vì muốn chữ lớn. | Mất cấu trúc cấp bậc giữa chủ đề trang và mục con. | Chọn cấp tiêu đề theo quan hệ, thêm class định dạng. |
| Nhảy `h2` sang `h4` chỉ vì `h3` quá to. | Gây khó hiểu khi điều hướng theo danh sách heading. | Dùng `h3` rồi sửa `font-size` của nó. |
| Dùng `h6` cho một tiêu đề phần chính ở sidebar vì muốn chữ nhỏ. | Sai mối quan hệ về chủ đề. | Dùng cấp thích hợp (thường `h2` hoặc `h3`), thay đổi CSS. |
| Dùng `strong` cho tiêu đề của một mục dài. | `strong` thể hiện tầm quan trọng, không tạo heading. | Dùng heading nếu thật sự mở đầu một phần riêng. |
| Đặt `<h2></h2>` để tạo khoảng trắng. | Sinh heading rỗng, gây nhiễu khi điều hướng. | Tạo khoảng cách bằng margin/padding CSS. |
| Dùng chữ “Thông tin” cho nhiều heading khác nhau. | Khó xác định nội dung của từng phần khi liệt kê heading. | Đặt tên cụ thể như “Yêu cầu”, “Lịch học”, “Học phí”. |
| Đảo thứ tự các phần bằng CSS khiến tab/focus và thứ tự đọc không khớp. | Người dùng bàn phím và trình đọc màn hình dễ mất ngữ cảnh. | Thiết kế thứ tự DOM có logic, kiểm thử bố cục ở các màn hình. |
| Tiêu đề chỉ xuất hiện do `::before` hoặc script. | Có thể thiếu khi CSS/JS không tải hoặc công nghệ hỗ trợ không nhận diện. | Đặt tiêu đề thật trong HTML có ngữ nghĩa. |
| Gắn `role="heading"`/`aria-level` cho `div` khi có thể dùng `h2`. | Tăng công bảo trì, dễ quên cấp hoặc vai trò. | Ưu tiên heading HTML gốc. |

### Khi cần sử dụng ARIA heading

Trong trường hợp đặc biệt bị giới hạn bởi cấu trúc hiện có, ARIA có thể cung cấp vai trò và cấp heading:

~~~html
<div role="heading" aria-level="2">Cấu trúc tài liệu</div>
~~~

Nhưng đây **không phải cách làm mặc định**. Phần tử `h2` gốc ngắn gọn, có vai trò và cấp bậc sẵn, được hỗ trợ rộng rãi hơn trong nhiều tình huống. ARIA có thể giúp công nghệ hỗ trợ hiểu một số phần tử, nhưng không biến `div` thành phần tử heading HTML với mọi hành vi và tính năng giống hệt nhau.

## 11. Bài tập thực hành

### Bài 1 — Chuyển tiêu đề trình bày thành tiêu đề ngữ nghĩa

Mã ban đầu:

~~~html
<div class="big">Hướng dẫn HTML</div>
<div class="medium">Ngữ nghĩa tài liệu</div>
<p>Nội dung về các phần tử có ý nghĩa.</p>
<div class="small">Đề mục</div>
<p>Cách tổ chức tiêu đề và đoạn văn.</p>
~~~

Yêu cầu: thay ba `div` bằng các heading đúng cấp, theo giả định “Đề mục” là mục con của “Ngữ nghĩa tài liệu”. Giữ nguyên khả năng tạo kích thước chữ bằng class CSS nếu cần.

### Bài 2 — Phát hiện cấp tiêu đề bất hợp lý

Cho:

~~~html
<h1>Khóa học HTML</h1>
<h3>Cấu trúc tài liệu</h3>
<h4>Phần head</h4>
<h4>Phần body</h4>
<h2>Thực hành</h2>
~~~

Giả định “Cấu trúc tài liệu” và “Thực hành” là **hai phần chính** của trang, còn “Phần head” và “Phần body” là **mục con của Cấu trúc tài liệu**. Hãy viết lại thứ bậc tương ứng và giải thích vì sao không nên chọn `h3` chỉ để chữ nhỏ hơn.

### Bài 3 — Kiểm tra giao diện thẻ bài

Một trang có:

~~~html
<main>
  <h1>Bài học mới</h1>
  <h2>Danh sách bài học</h2>
  <article>
    <h1>HTML cơ bản</h1>
    <p>Hướng dẫn mở đầu.</p>
  </article>
  <article>
    <h1>Biểu mẫu HTML</h1>
    <p>Hướng dẫn form và input.</p>
  </article>
</main>
~~~

Trong ngữ cảnh này, hai bài học là mục nằm dưới “Danh sách bài học”. Hãy chọn cấp heading thích hợp cho tên bài, giữ được chữ lớn trên các thẻ bằng CSS và thêm liên kết thật cho từng bài đến `/bai-hoc/co-ban` và `/bai-hoc/form`.

### Bài 4 — Thiết kế cấu trúc khi mất CSS

Tạo HTML hoàn chỉnh cho một bài “Hướng dẫn liên kết HTML” với các mục:

- `h1`: “Hướng dẫn liên kết HTML”.
- Hai phần chính: “Cú pháp liên kết” và “Khả năng tiếp cận”.
- Trong “Cú pháp liên kết”, có mục con “Địa chỉ href”.
- Một liên kết ví dụ trỏ đến `/tai-lieu` và một đoạn mô tả.
- Ngôn ngữ tài liệu là tiếng Việt.

Giải thích tại sao thứ bậc các phần còn có thể nhận biết khi CSS/JavaScript không hoạt động, và cách kiểm tra nhanh bằng Developer Tools.

### Đáp án tự đối chiếu

**Bài 1:**

~~~html
<h1 class="big">Hướng dẫn HTML</h1>
<h2 class="medium">Ngữ nghĩa tài liệu</h2>
<p>Nội dung về các phần tử có ý nghĩa.</p>
<h3 class="small">Đề mục</h3>
<p>Cách tổ chức tiêu đề và đoạn văn.</p>
~~~

Có thể giữ tên class cũ để minh họa; trong dự án thật, nên đổi tên class thành tên theo vai trò định dạng thay vì phụ thuộc vào chữ “big/medium/small”. Quan trọng là cấp `h1`–`h3` đến từ quan hệ phần, mục con.

**Bài 2:**

~~~html
<h1>Khóa học HTML</h1>
<h2>Cấu trúc tài liệu</h2>
<h3>Phần head</h3>
<h3>Phần body</h3>
<h2>Thực hành</h2>
~~~

Hai phần chính đều dùng `h2`, hai mục con đều dùng `h3`. Kích thước chữ có thể được chỉnh bằng CSS độc lập với các cấp ấy.

**Bài 3:**

~~~html
<main>
  <h1>Bài học mới</h1>
  <h2>Danh sách bài học</h2>

  <article>
    <h3 class="card-title">
      <a href="/bai-hoc/co-ban">HTML cơ bản</a>
    </h3>
    <p>Hướng dẫn mở đầu.</p>
  </article>

  <article>
    <h3 class="card-title">
      <a href="/bai-hoc/form">Biểu mẫu HTML</a>
    </h3>
    <p>Hướng dẫn form và input.</p>
  </article>
</main>
~~~

~~~css
.card-title {
  font-size: 2rem;
  line-height: 1.2;
}
~~~

Hai tên bài trở thành `h3` vì chúng thuộc phần `h2` “Danh sách bài học”; CSS vẫn cho phép chúng hiển thị nổi bật.

**Bài 4:** Một đáp án:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hướng dẫn liên kết HTML</title>
  </head>
  <body>
    <main>
      <article>
        <h1>Hướng dẫn liên kết HTML</h1>

        <section>
          <h2>Cú pháp liên kết</h2>
          <h3>Địa chỉ href</h3>
          <p>
            Thuộc tính href xác định đích đến của
            <a href="/tai-lieu">tài liệu tham khảo</a>.
          </p>
        </section>

        <section>
          <h2>Khả năng tiếp cận</h2>
          <p>Văn bản liên kết nên mô tả rõ đích đến.</p>
        </section>
      </article>
    </main>
  </body>
</html>
~~~

Khi thiếu CSS, HTML vẫn có `h1`, hai `h2`, một `h3`, đoạn văn và liên kết thật. Có thể mở Developer Tools, chọn **Elements** hoặc chạy `document.querySelectorAll("h1, h2, h3, h4, h5, h6")` trong Console để xem thứ tự heading. Đường dẫn `/tai-lieu` cần được ứng dụng phục vụ trong môi trường thật.

## Ghi nhớ

- **Cấp tiêu đề HTML thể hiện quan hệ chủ đề**, còn **`font-size` chỉ quyết định hình thức trình bày**. Không dựa vào kích thước, màu sắc hoặc độ đậm của chữ để chọn `h1`–`h6`.
- Thông thường nên tổ chức một chủ đề chính rõ ràng bằng `h1`, các phần chính bằng `h2`, rồi các mục con bằng `h3`… theo cấu trúc thực tế. Tránh nhảy cấp chỉ vì CSS đang hiển thị không vừa ý.
- `section`, `article`, `aside` và `main` hỗ trợ nhóm nội dung theo chức năng; chúng **không tự quyết định cấp heading**. Chọn cấp theo toàn bộ cấu trúc trang, đừng trông chờ thuật toán đề cương tự động.
- `strong`, `em`, `span`, `div` và CSS có thể tạo điểm nhấn hoặc bố cục, nhưng không thay thế các tiêu đề có ngữ nghĩa.
- Kiểm tra thứ bậc bằng danh sách heading, DOM, bàn phím và công nghệ hỗ trợ; nội dung, thứ tự đọc và liên kết nên còn dùng được khi CSS, JavaScript hoặc hình ảnh tải lỗi.
