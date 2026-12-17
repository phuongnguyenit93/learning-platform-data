# Thứ bậc h1 đến h6 và cách phản ánh cấu trúc nội dung

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

1. Phân biệt **sáu cấp tiêu đề HTML** `<h1>` đến `<h6>` theo ý nghĩa cấu trúc, thay vì kích thước chữ mặc định.
2. Xây dựng thứ bậc tiêu đề thể hiện quan hệ giữa chủ đề chính, các phần lớn và những phần nhỏ hơn.
3. Viết một trang HTML có tiêu đề rõ ràng, hỗ trợ người đọc bằng mắt, người dùng công nghệ hỗ trợ và khả năng điều hướng trong tài liệu.
4. Phát hiện các lỗi như nhảy cấp tùy tiện, dùng tiêu đề chỉ để phóng to chữ, lồng tiêu đề sai cú pháp và lặp tiêu đề vô nghĩa.
5. Dùng **DevTools** và một đoạn kiểm tra nhỏ trong Console để đối chiếu cấu trúc tiêu đề của trang với dàn ý nội dung.

Bài thuộc chương **Tiêu đề và văn bản** của module **WEB_HTML**. Module hướng đến tài liệu HTML có ngữ nghĩa, dễ tiếp cận và vẫn dùng được khi trình duyệt tải tài nguyên chậm hoặc gặp lỗi. Hệ thống tiêu đề là phần nền tảng của mục tiêu đó: ngay cả khi chưa có CSS hay JavaScript, người đọc vẫn nhận biết được tài liệu đang nói về điều gì và mỗi ý nằm ở đâu.

## 1. Tiêu đề trong HTML có ý nghĩa gì?

Trong một bài viết dài, người đọc thường quét qua các tiêu đề trước khi đọc từng đoạn văn. Tiêu đề giúp hình dung cấu trúc:

~~~text
Học HTML cho người mới
├── Bắt đầu
│   ├── HTML là gì?
│   └── Chuẩn bị công cụ
├── Viết tài liệu đầu tiên
│   ├── Tạo bộ khung HTML
│   └── Kiểm tra trong trình duyệt
└── Bước tiếp theo
~~~

HTML cung cấp sáu phần tử tiêu đề để biểu diễn hệ thống này:

~~~html
<h1>Chủ đề chính của tài liệu</h1>
<h2>Một phần lớn</h2>
<h3>Một mục thuộc phần lớn</h3>
<h4>Một mục nhỏ hơn trong mục h3</h4>
<h5>Một cấp phụ của mục h4</h5>
<h6>Một cấp phụ của mục h5</h6>
~~~

Các thẻ này thuộc nhóm **heading content** trong HTML. Chúng thể hiện **cấp độ và vị trí của nội dung trong dàn ý**, không chỉ là kiểu trình bày. Trình duyệt thường hiển thị `<h1>` lớn hơn `<h2>`, nhưng đây chỉ là kiểu mặc định có thể thay bằng CSS.

| Thẻ | Vai trò trong dàn ý | Ví dụ phù hợp |
| --- | --- | --- |
| `<h1>` | Chủ đề cấp cao nhất của trang hoặc nội dung chính được trình bày | `Học HTML cho người mới` |
| `<h2>` | Các phần lớn thuộc chủ đề `h1` | `Viết tài liệu đầu tiên` |
| `<h3>` | Tiểu mục thuộc một phần `h2` | `Tạo bộ khung HTML` |
| `<h4>` | Mục nhỏ thuộc `h3` | `Khai báo ngôn ngữ tài liệu` |
| `<h5>` | Mục nhỏ thuộc `h4` | `Lưu ý cho tài liệu đa ngôn ngữ` |
| `<h6>` | Mục nhỏ thuộc `h5` | `Trường hợp cần xử lý ngoại lệ` |

Bạn **không cần dùng đủ cả sáu cấp**. Phần lớn các trang chỉ cần `h1`, `h2` và đôi khi `h3`. Nếu tài liệu phải dùng nhiều `h5` hoặc `h6`, nên kiểm tra xem nội dung có bị phân chia quá sâu và khó theo dõi hay không; việc dùng sâu không tự động là lỗi.

### Tiêu đề HTML khác với tiêu đề tab

~~~html
<head>
  <title>Học HTML cho người mới | Thư viện học Web</title>
</head>
<body>
  <main>
    <h1>Học HTML cho người mới</h1>
  </main>
</body>
~~~

`<title>` đặt tên **tài liệu**, thường thấy ở tab, lịch sử và dấu trang. `<h1>` đặt tên **chủ đề nội dung** ở nơi người đọc đang xem. Hai tên nên nhất quán về ý nghĩa, nhưng không bắt buộc giống nhau từng chữ. Không dùng `<title>` để thay cho `<h1>`: tên tab không tự tạo tiêu đề trong nội dung trang.

## 2. Nghĩ theo cấu trúc trước khi chọn h1–h6

Giả sử bạn phải viết bài **Tạo biểu mẫu HTML**. Trước hết hãy phác thảo dàn ý bằng ngôn ngữ tự nhiên:

~~~text
Tạo biểu mẫu HTML
  1. Khái niệm
  2. Các thành phần cơ bản
     2.1. Trường nhập và nhãn
     2.2. Nút gửi
  3. Kiểm tra biểu mẫu
     3.1. Kiểm tra bằng bàn phím
     3.2. Kiểm tra dữ liệu gửi đi
  4. Tổng kết
~~~

Từ **quan hệ trong dàn ý**, chọn cấp HTML:

~~~html
<h1>Tạo biểu mẫu HTML</h1>

<h2>Khái niệm</h2>
<p>Biểu mẫu giúp người dùng nhập và gửi dữ liệu.</p>

<h2>Các thành phần cơ bản</h2>
<h3>Trường nhập và nhãn</h3>
<p>Nhãn mô tả mục đích của điều khiển nhập liệu.</p>

<h3>Nút gửi</h3>
<p>Nút gửi kích hoạt cơ chế gửi biểu mẫu.</p>

<h2>Kiểm tra biểu mẫu</h2>
<h3>Kiểm tra bằng bàn phím</h3>
<p>Người dùng phải có thể chuyển tiêu điểm đến các điều khiển.</p>

<h3>Kiểm tra dữ liệu gửi đi</h3>
<p>Máy chủ phải kiểm tra dữ liệu nhận được.</p>

<h2>Tổng kết</h2>
<p>Hãy sử dụng đúng ngữ nghĩa của từng thành phần.</p>
~~~

Khi chuyển từ `<h3>` **trở lại** `<h2>`, bạn đang bắt đầu một phần lớn khác cùng cấp với các phần trước. Khi tạo một tiểu mục nằm trong `<h2>`, dùng `<h3>`. Đó là quy tắc quan hệ, **không phải** chọn cấp theo số lượng chữ hoặc kích thước muốn hiển thị.

### Nhảy cấp nên được xem xét cẩn thận

Ví dụ khó hiểu:

~~~html
<h1>Tạo biểu mẫu HTML</h1>
<h4>Khái niệm</h4>
<h2>Các thành phần cơ bản</h2>
<h5>Trường nhập và nhãn</h5>
~~~

Ở đây `<h4>` xuất hiện trực tiếp sau `<h1>`, làm người đọc khó biết những cấp `h2`, `h3` trung gian đang ở đâu; tương tự với `h5` sau `h2`. **HTML vẫn có thể parse được**, nên đừng dựa vào việc trang hiển thị bình thường để khẳng định cấu trúc dễ hiểu.

Thực hành tốt là **không bỏ qua cấp khi đi xuống một tầng chủ đề mới**: từ `h1` xuống `h2`, từ `h2` xuống `h3`. Khi kết thúc một tiểu mục, có thể quay về bất kỳ cấp cao hơn phù hợp: chẳng hạn từ `h4` về `h2` để mở một phần lớn mới. Không cần thêm tiêu đề giả chỉ để lấp đủ các con số; nếu bản dàn ý không có tầng trung gian, hãy xem lại cấp đã chọn cho các tiêu đề hiện có.

## 3. Một trang hoàn chỉnh với hệ thống tiêu đề có chủ đích

Ví dụ dưới đây xây dựng trang bài học. Trang có **một `h1` nêu chủ đề chính**, các `h2` đại diện cho phần lớn, và `h3` cho các tiểu mục. Thẻ `<section>`, `<article>` và `<main>` góp phần tổ chức các vùng ngữ nghĩa.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thực hành tạo tài liệu HTML và quan sát cấu trúc trang.">
  <title>Viết trang HTML đầu tiên | Thư viện học Web</title>
</head>
<body>
  <header>
    <a href="/">Thư viện học Web</a>
    <nav aria-label="Điều hướng chính">
      <a href="/bai-hoc">Danh sách bài học</a>
      <a href="/tro-giup">Trợ giúp</a>
    </nav>
  </header>

  <main>
    <article>
      <h1>Viết trang HTML đầu tiên</h1>
      <p>Tạo một tài liệu có nội dung rõ ràng và đúng ngữ nghĩa.</p>

      <section aria-labelledby="chuan-bi">
        <h2 id="chuan-bi">Chuẩn bị</h2>
        <p>Bạn cần một trình soạn thảo và trình duyệt.</p>
      </section>

      <section aria-labelledby="viet-ma">
        <h2 id="viet-ma">Viết mã HTML</h2>

        <section aria-labelledby="khung">
          <h3 id="khung">Tạo bộ khung tài liệu</h3>
          <p>Khai báo doctype, html, head và body.</p>
        </section>

        <section aria-labelledby="noi-dung">
          <h3 id="noi-dung">Thêm nội dung có ngữ nghĩa</h3>
          <p>Chọn thẻ phù hợp cho tiêu đề, đoạn văn và liên kết.</p>
        </section>
      </section>

      <section aria-labelledby="kiem-tra">
        <h2 id="kiem-tra">Kiểm tra trong trình duyệt</h2>
        <p>Mở tệp và quan sát cây DOM bằng DevTools.</p>
      </section>
    </article>
  </main>

  <footer>
    <p>Tài liệu thực hành HTML.</p>
  </footer>
</body>
</html>
~~~

Điểm cần quan sát:

1. **Tiêu đề thương hiệu** ở phần đầu là liên kết `<a>`; không bắt buộc phải là `<h1>` trên mọi trang. Trên trang bài học này, `<h1>` dành cho chủ đề **Viết trang HTML đầu tiên**.
2. Các phần **Chuẩn bị**, **Viết mã HTML** và **Kiểm tra trong trình duyệt** là những nhánh `h2` cùng cấp.
3. Hai mục **Tạo bộ khung tài liệu** và **Thêm nội dung có ngữ nghĩa** thuộc phần **Viết mã HTML**, nên dùng `h3`.
4. `aria-labelledby` liên kết mỗi `<section>` với tiêu đề có `id` tương ứng. Điều này có thể giúp công nghệ hỗ trợ nhận biết tên vùng nội dung khi vùng đó được biểu diễn như một landmark/region.
5. Nội dung HTML vẫn có thể đọc, điều hướng và hiểu được nếu stylesheet hoặc JavaScript chưa tải. CSS có thể thêm bố cục sau mà không phá vỡ dàn ý.

### Khi nào nên dùng `<section>`?

`<section>` phù hợp khi bạn có **một phần nội dung theo chủ đề** trong tài liệu, thường có tiêu đề riêng. Tuy nhiên, không cần bọc **mọi đoạn văn** trong `<section>`. Một đoạn đơn lẻ trong phần đang nói đến có thể là `<p>` trực tiếp. Cũng không cần tự động thêm `aria-labelledby` cho tất cả `<section>`: dùng khi bạn muốn xác định rõ tên của vùng và đã có tiêu đề phù hợp.

Lưu ý: `<section>` **không tự làm cấp tiêu đề bên trong tăng lên** trên thực tế. Đừng dựa vào suy luận “mỗi section có một h1 rồi trình duyệt tự tính cấp”. Cơ chế **HTML5 outline** từng được mô tả trong tài liệu lịch sử nhưng không được triển khai nhất quán để thay thế cấp `h1`–`h6` mà công nghệ hỗ trợ nhận biết. Hãy chọn **cấp tiêu đề thực tế** theo dàn ý của toàn trang.

## 4. Vì sao thứ bậc tiêu đề quan trọng với khả năng tiếp cận?

Một số người sử dụng trình đọc màn hình có thể gọi **danh sách tiêu đề** hoặc di chuyển từ tiêu đề này sang tiêu đề tiếp theo. Dãy:

~~~text
H1  Tạo biểu mẫu HTML
H2  Khái niệm
H2  Các thành phần cơ bản
H3  Trường nhập và nhãn
H3  Nút gửi
H2  Kiểm tra biểu mẫu
H3  Kiểm tra bằng bàn phím
H3  Kiểm tra dữ liệu gửi đi
H2  Tổng kết
~~~

cho biết các phần liên quan với nhau như thế nào. Nếu mọi dòng được đánh dấu `<h1>`, hoặc các mục nhỏ đột nhiên thành `<h5>`, người dùng khó nắm thứ bậc.

Tiêu đề còn giúp những người khác **quét nhanh** nội dung dài, tìm thông tin cần thiết và duy trì định hướng khi phóng to giao diện. Trên thiết bị di động, tiêu đề rõ ràng giúp người đọc nhận biết các phần ngay cả khi chỉ thấy một đoạn ngắn trên màn hình.

### Tiêu đề cần có nội dung dễ hiểu

So sánh:

~~~html
<!-- Khó hiểu nếu tách khỏi ngữ cảnh -->
<h2>Thông tin</h2>
<h2>Xem thêm</h2>
~~~

với:

~~~html
<h2>Điều kiện trước khi học HTML</h2>
<h2>Tài liệu thực hành cấu trúc trang</h2>
~~~

Người dùng có thể di chuyển theo tiêu đề mà không nghe/đọc toàn bộ đoạn văn xung quanh. Vì vậy, tiêu đề nên đủ thông tin để nhận biết **phần nội dung chứa bên dưới**. Trong bài dài, tránh quá nhiều tiêu đề cùng tên “Giới thiệu”, “Tổng quan” hoặc “Thông tin” nếu chúng không phân biệt được các phần.

### Đừng tạo tiêu đề rỗng

~~~html
<!-- Sai về ý nghĩa -->
<h2></h2>
<h3><span aria-hidden="true">★</span></h3>
~~~

Hai tiêu đề trên không có tên truy cập hữu ích cho người điều hướng theo heading. Một biểu tượng trang trí **không đủ** để mô tả nội dung. Hãy dùng chữ phù hợp:

~~~html
<h2>Khóa học được đề xuất</h2>
~~~

Nếu cần ẩn **hình thức hiển thị** của một tiêu đề mà vẫn muốn nó xuất hiện cho công nghệ hỗ trợ, có thể áp dụng mẫu CSS visually hidden được kiểm tra cẩn thận. Không dùng `display:none`, `hidden` hoặc `aria-hidden="true"` cho một tiêu đề bạn muốn người dùng trình đọc màn hình điều hướng đến; các cơ chế này thường loại nội dung khỏi cây tiếp cận.

## 5. Một trang nên có bao nhiêu h1?

Trong thực hành xây dựng trang thông thường, quy ước dễ hiểu và dễ bảo trì nhất là **một `<h1>` mô tả nội dung chính của trang**. Sau đó sử dụng `h2`, `h3`… cho các phần bên trong.

Điều này **không đồng nghĩa với việc HTML tuyệt đối cấm nhiều `<h1>`**. Vấn đề cần đánh giá là dàn ý có rõ ràng hay không và người sử dụng có nhận biết được chủ đề chính khi điều hướng theo tiêu đề không. Nhiều `h1` trên một trang thường khiến cấu trúc khó hiểu nếu thực chất chỉ có một nội dung chính.

Ví dụ mẫu blog:

~~~html
<header>
  <a href="/">Góc học Web</a>
</header>
<main>
  <article>
    <h1>Cách viết tiêu đề HTML có ngữ nghĩa</h1>
    <p>Học cách biểu diễn cấu trúc của một bài viết.</p>
    <h2>Vì sao cần phân cấp?</h2>
    <p>...</p>
    <h2>Cách kiểm tra</h2>
    <p>...</p>
  </article>
</main>
~~~

Ở đây tên website được biểu diễn như liên kết nhận diện thương hiệu, còn nội dung cụ thể của bài viết là `h1`. Nếu bạn đang xây **trang chủ tập hợp nhiều nội dung**, có thể chọn `h1` là lời giới thiệu chủ đề của trang chủ, rồi dùng `h2` cho các khối nội dung hoặc tiêu đề thẻ bài viết.

### Thành phần giao diện dùng lại không nên cố định h1

Một thành phần hiển thị thẻ bài viết có thể được dùng:

- Ở trang danh sách: tiêu đề từng thẻ thường là `h2` hoặc `h3` tùy cấu trúc của trang.
- Ở trang chi tiết: tên bài viết chính thường là `h1`.

Nếu mã component **luôn** sinh `<h1>` cho từng thẻ, trang danh sách có thể có một loạt `h1` không phản ánh chủ đề chính. Khi thiết kế component, hãy cho tầng bố cục quyết định **cấp tiêu đề** phù hợp; có thể dùng prop/thuộc tính cấu hình, nhưng chỉ giới hạn trong các cấp thật sự được hỗ trợ và phải kiểm soát đầu vào.

## 6. Các lỗi phổ biến khi chọn thẻ tiêu đề

### 6.1. Chọn cấp theo kích thước chữ

**Không nên:**

~~~html
<h4>Đăng ký khóa học</h4>
<p>Biểu mẫu đăng ký</p>
~~~

nếu “Đăng ký khóa học” thực sự là tiêu đề chính của trang và người viết chỉ dùng `h4` vì chữ của `h1` mặc định quá lớn.

**Nên:**

~~~html
<h1 class="page-heading">Đăng ký khóa học</h1>
<p>Biểu mẫu đăng ký</p>
~~~

~~~css
.page-heading {
  font-size: 1.5rem;
  line-height: 1.3;
}
~~~

CSS điều khiển kích thước và trình bày. **Cấp của thẻ** phản ánh vai trò nội dung. Bạn có thể làm `h1` nhỏ hơn một đoạn chữ trang trí mà vẫn giữ cấp tiêu đề chính xác.

### 6.2. Dùng `<p>` hoặc `<div>` thay tiêu đề thật

~~~html
<!-- Hình thức trông giống tiêu đề nhưng thiếu ngữ nghĩa heading -->
<div class="large-bold-text">Các bước thực hành</div>
~~~

Nếu đây là một phần nội dung cần tham gia dàn ý, dùng:

~~~html
<h2 class="section-heading">Các bước thực hành</h2>
~~~

Một số widget đặc biệt có thể phải dùng `role="heading"` cùng `aria-level` khi phần tử heading gốc không dùng được, nhưng **ưu tiên `<h1>` đến `<h6>`**: trình duyệt cung cấp ngữ nghĩa sẵn và mã dễ đọc hơn.

### 6.3. Dùng nhiều thẻ tiêu đề cho một dòng chỉ để tạo phong cách

~~~html
<!-- Sai về cấu trúc: biến phần trang trí thành hai đề mục riêng -->
<h1>Thư viện</h1>
<h2>Học Web</h2>
~~~

Nếu đó chỉ là **một tên trang** chia thành hai dòng cho đẹp, dùng một tiêu đề:

~~~html
<h1>
  Thư viện
  <span>Học Web</span>
</h1>
~~~

Có thể dùng CSS khiến `<span>` xuống dòng. Nếu hai cụm thực sự là **hai cấp ý khác nhau**, hãy phân tích dàn ý và chọn thẻ riêng tương ứng.

### 6.4. Lồng phần tử tiêu đề vào nhau

~~~html
<!-- Sai: heading không chứa heading -->
<h2>
  Phần thực hành
  <h3>Bước đầu tiên</h3>
</h2>
~~~

Các phần tử `h1`–`h6` nhận **phrasing content** (nội dung trong dòng) làm nội dung con, không nhận một phần tử heading khác ở bên trong. Trình duyệt có thể tự kết thúc thẻ trước khi gặp một tiêu đề mới, khiến DOM khác với ý định của người viết.

**Đúng:**

~~~html
<h2>Phần thực hành</h2>
<h3>Bước đầu tiên</h3>
~~~

Bạn có thể đặt văn bản nhấn mạnh hoặc liên kết trong một tiêu đề khi phù hợp:

~~~html
<h2><a href="/bai-viet/html">Hướng dẫn HTML cơ bản</a></h2>
~~~

Liên kết có nội dung ý nghĩa, hoạt động bằng bàn phím và không lồng những phần tử tương tác khác bên trong. Đừng chèn `<p>` hoặc `<div>` vào thẻ tiêu đề để dàn trang; hãy đặt chúng sau tiêu đề.

### 6.5. Cố dùng cấp ngoài phạm vi

HTML chỉ có phần tử tiêu đề **`h1` đến `h6`**. Thẻ `<h7>` không phải phần tử heading chuẩn và không tự có vai trò cấp 7. Nếu dàn ý cần sâu hơn sáu cấp, hãy cân nhắc chia nội dung ra thành các trang hoặc tổ chức lại thành các phần dễ theo dõi.

### 6.6. Lặp từ khóa trong tiêu đề

~~~html
<h1>HTML HTML hướng dẫn HTML tốt nhất HTML</h1>
~~~

Thay bằng một mô tả đúng chủ đề:

~~~html
<h1>Hướng dẫn viết tài liệu HTML đầu tiên</h1>
~~~

Tiêu đề nên phục vụ người đọc. Việc cố nhồi từ khóa không tạo ra cấu trúc nội dung có ích và dễ khiến người dùng khó xác định trang đang thực sự dạy điều gì.

## 7. Phối hợp tiêu đề, đoạn văn và danh sách

Một tiêu đề **giới thiệu nội dung đi sau**, không thay thế đoạn văn giải thích. Các phần tử văn bản còn lại cũng có ngữ nghĩa riêng:

| Phần tử | Nên dùng khi |
| --- | --- |
| `<h1>`–`<h6>` | Đặt tên một chủ đề/phần nội dung tại cấp tương ứng. |
| `<p>` | Viết một đoạn văn liên tục. |
| `<ul>` với `<li>` | Liệt kê các mục không cần thứ tự. |
| `<ol>` với `<li>` | Liệt kê các bước có thứ tự quan trọng. |
| `<strong>` | Nhấn mạnh mức độ quan trọng của một phần văn bản. |
| `<em>` | Thể hiện trọng âm/ngữ điệu nhấn của một cụm văn bản. |
| `<small>` | Chú thích hoặc chữ nhỏ có tính phụ trợ; không tự là tiêu đề cấp thấp. |

Ví dụ:

~~~html
<section aria-labelledby="tao-tep">
  <h2 id="tao-tep">Tạo tệp HTML</h2>
  <p>Bắt đầu với một trình soạn thảo văn bản thuần.</p>
  <ol>
    <li>Tạo tệp <code>index.html</code>.</li>
    <li>Viết bộ khung tài liệu.</li>
    <li>Lưu tệp với mã hóa UTF-8.</li>
    <li>Mở tệp bằng trình duyệt.</li>
  </ol>
</section>
~~~

Trong ví dụ, `h2` mô tả toàn bộ công việc; `p` giải thích; `ol` đánh dấu các bước có thứ tự. **Không cần tạo một `h3` cho mỗi bước** nếu chúng là những thao tác ngắn liên tiếp, không phải các tiểu mục độc lập.

## 8. Quan sát cấu trúc bằng DevTools

### 8.1. Kiểm tra HTML nguồn và DOM

1. Tạo một tệp `index.html` chứa ví dụ ở phần 3 và mở trong trình duyệt.
2. Mở **View Page Source / Xem nguồn trang** để xem các thẻ `h1`, `h2`, `h3` đã viết.
3. Mở **DevTools → Elements / Inspector** (thường dùng **F12** hoặc **Ctrl+Shift+I** trên Windows/Linux).
4. Tìm `<main>`, `<article>` và từng `<section>`. Quan sát phần tử `<h2>` hoặc `<h3>` thuộc vùng nào.
5. Nhấp vào phần tử trên giao diện bằng công cụ **Inspect** và đối chiếu với node trong DOM.

**Điểm quan trọng:** DevTools thường hiển thị **DOM hiện tại**, có thể đã được trình duyệt sửa cú pháp hoặc script thay đổi. View Page Source phản ánh HTML nguồn của phản hồi ban đầu theo cách trình duyệt cung cấp. Nếu chúng khác nhau, hãy kiểm tra HTML sai cú pháp, cơ chế render và mã JavaScript.

### 8.2. Liệt kê tất cả tiêu đề trong Console

Mở tab **Console**, nhập:

~~~js
const headings = [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")]
  .map((element) => ({
    level: Number(element.tagName.slice(1)),
    text: element.textContent.trim(),
    id: element.id || "(không có)"
  }));

console.table(headings);
~~~

Ví dụ trong phần 3 sẽ tạo dãy cấp gần giống:

~~~text
1  Viết trang HTML đầu tiên
2  Chuẩn bị
2  Viết mã HTML
3  Tạo bộ khung tài liệu
3  Thêm nội dung có ngữ nghĩa
2  Kiểm tra trong trình duyệt
~~~

Để tìm những bước nhảy cấp **đáng xem xét**, dùng đoạn kiểm tra đơn giản:

~~~js
let previousLevel = 0;

for (const heading of headings) {
  if (previousLevel > 0 && heading.level > previousLevel + 1) {
    console.warn(
      "Có thể nhảy cấp:",
      "h" + previousLevel,
      "→",
      "h" + heading.level,
      heading.text
    );
  }
  previousLevel = heading.level;
}
~~~

**Giới hạn của phép kiểm tra:** Đoạn mã chỉ đọc các heading trong DOM theo thứ tự tài liệu. Nó không hiểu mục đích biên tập, các vùng điều hướng độc lập, phần tử đang bị ẩn hay nội dung được bổ sung sau khi chạy lệnh. Không có cảnh báo **không có nghĩa** dàn ý đã chính xác hoặc trang hoàn toàn dễ tiếp cận; vẫn cần đọc nội dung và đánh giá bằng con người.

### 8.3. Quan sát vai trò trong Accessibility Tree

Trong Chrome/Edge, DevTools thường có phần **Accessibility** cho phần tử đang chọn (vị trí và tên mục có thể thay đổi theo phiên bản). Khi chọn một `<h2>`, bạn có thể quan sát vai trò heading và cấp độ tương ứng trong thông tin trợ năng. Firefox cũng cung cấp công cụ Accessibility riêng.

Hãy thử:

- Chọn một `<h2>` có chữ và xem tên truy cập.
- Chọn một `<p>` được CSS làm chữ to, đậm; so sánh vai trò của nó với heading thật.
- Thử một tiêu đề rỗng và xem thông tin trợ năng có cung cấp tên hữu ích không.

Cây trợ năng và giao diện của từng công cụ có thể khác nhau. Muốn đánh giá sâu, cần thử cả điều hướng theo heading bằng công nghệ hỗ trợ phù hợp, bên cạnh việc quan sát DevTools.

## 9. Những tình huống thiết kế thực tế

### 9.1. Trang danh sách nhiều bài viết

Ví dụ:

~~~html
<main>
  <h1>Danh sách bài học HTML</h1>

  <section aria-labelledby="nen-tang">
    <h2 id="nen-tang">Kiến thức nền tảng</h2>

    <article>
      <h3><a href="/html/cau-truc">Cấu trúc tài liệu HTML</a></h3>
      <p>Phân biệt head, body và DOM.</p>
    </article>

    <article>
      <h3><a href="/html/tieu-de">Sử dụng tiêu đề đúng cấp</a></h3>
      <p>Tổ chức nội dung bằng h1 đến h6.</p>
    </article>
  </section>
</main>
~~~

Trang có `h1` cho danh sách, `h2` cho nhóm kiến thức, mỗi bài trong nhóm dùng `h3`. Nếu bỏ nhóm `h2` và đưa các bài trực tiếp vào trang, tiêu đề từng bài có thể là `h2`. **Cấp của một bài phụ thuộc vào ngữ cảnh đang hiển thị**, không cố định theo đối tượng “bài viết”.

### 9.2. Trang bài học dài với mục lục

Mục lục nên liên kết đến các tiêu đề đã có `id`:

~~~html
<nav aria-label="Mục lục bài học">
  <ol>
    <li><a href="#gioi-thieu">Giới thiệu</a></li>
    <li><a href="#thuc-hanh">Thực hành</a></li>
    <li><a href="#tong-ket">Tổng kết</a></li>
  </ol>
</nav>

<main>
  <h1>Học cách dùng tiêu đề HTML</h1>
  <section>
    <h2 id="gioi-thieu">Giới thiệu</h2>
    <p>...</p>
  </section>
  <section>
    <h2 id="thuc-hanh">Thực hành</h2>
    <p>...</p>
  </section>
  <section>
    <h2 id="tong-ket">Tổng kết</h2>
    <p>...</p>
  </section>
</main>
~~~

Các liên kết trong mục lục hoạt động ngay cả khi JavaScript chưa tải, giúp người dùng đến đúng phần của trang. Cần giữ `id` **duy nhất** trên mỗi tài liệu để không gây nhập nhằng. Nếu dùng header cố định che tiêu đề khi nhảy đến anchor, có thể bổ sung CSS như `scroll-margin-top` cho heading.

### 9.3. Trang có sidebar và nội dung chính

Một `<aside>` có thể chứa nhóm liên kết phụ hoặc phần giải thích liên quan. Không nhất thiết phải cho tiêu đề sidebar cùng cấp với tiêu đề chính của trang. Hãy chọn cấp theo cấu trúc toàn trang:

~~~html
<main>
  <article>
    <h1>Học cấu trúc HTML</h1>
    <h2>Những phần tử cơ bản</h2>
    <p>...</p>
  </article>
  <aside aria-labelledby="lien-quan">
    <h2 id="lien-quan">Bài học liên quan</h2>
    <ul>
      <li><a href="/html/lien-ket">Liên kết HTML</a></li>
      <li><a href="/html/bieu-mau">Biểu mẫu HTML</a></li>
    </ul>
  </aside>
</main>
~~~

`<h2>` trong sidebar là một nhánh thông tin phụ phù hợp trong ví dụ này. Không tự động biến thành `h6` chỉ vì chữ trong sidebar nhỏ hơn nội dung chính.

## 10. Bài tập thực hành

### Bài 1: Sửa dàn ý bị nhảy cấp

Đoạn HTML:

~~~html
<main>
  <h1>Hướng dẫn học HTML</h1>
  <h3>Bắt đầu</h3>
  <p>Chuẩn bị công cụ.</p>
  <h5>Chọn trình soạn thảo</h5>
  <p>Chọn công cụ hỗ trợ mã hóa UTF-8.</p>
  <h2>Thực hành</h2>
  <h4>Kiểm tra trang</h4>
  <p>Mở DevTools để xem DOM.</p>
</main>
~~~

**Yêu cầu:** Chọn cấp tiêu đề phù hợp sao cho:

- **Bắt đầu** và **Thực hành** là hai phần lớn.
- **Chọn trình soạn thảo** là tiểu mục của **Bắt đầu**.
- **Kiểm tra trang** là tiểu mục của **Thực hành**.

### Bài 2: Phân biệt phong cách với cấu trúc

Đoạn mã:

~~~html
<p class="big">Bài học về liên kết HTML</p>
<h4>Khái niệm</h4>
<h4>Ví dụ</h4>
~~~

**Yêu cầu:** Giả sử đây là toàn bộ nội dung chính của một trang mới, hãy sửa thành `h1` cho tên bài và `h2` cho hai phần con. Giải thích vì sao có thể thay đổi cỡ chữ bằng CSS mà không cần sửa cấp tiêu đề.

### Bài 3: Dùng dàn ý cho danh mục

Trang danh mục có:

~~~text
Các bài học HTML
  Văn bản và tiêu đề
    Cấp tiêu đề trong HTML
    Đoạn văn và ngắt dòng
  Liên kết
    Liên kết tuyệt đối và tương đối
~~~

**Yêu cầu:** Viết đoạn HTML dùng một `h1`, hai `h2` và ba `h3`. Những tên bài ở cấp `h3` là liên kết tới trang chi tiết; bạn tự chọn đường dẫn minh họa hợp lý.

### Bài 4: Quan sát trong DevTools

1. Tạo `index.html` từ đoạn mã đã sửa ở bài 1.
2. Mở trong trình duyệt, xác nhận tiêu đề trang (tab) và tiêu đề nội dung (`h1`) có chủ đề phù hợp.
3. Dùng Console liệt kê các heading theo mã ở phần 8.2.
4. Thêm một `<h6>` vào vị trí đáng lẽ là `<h3>`, tải lại và xem đoạn kiểm tra nhảy cấp cảnh báo gì.
5. Trả heading về cấp đúng và đối chiếu một lần nữa bằng mắt.

### Tự đối chiếu

**Bài 1:**

~~~html
<main>
  <h1>Hướng dẫn học HTML</h1>
  <h2>Bắt đầu</h2>
  <p>Chuẩn bị công cụ.</p>
  <h3>Chọn trình soạn thảo</h3>
  <p>Chọn công cụ hỗ trợ mã hóa UTF-8.</p>
  <h2>Thực hành</h2>
  <h3>Kiểm tra trang</h3>
  <p>Mở DevTools để xem DOM.</p>
</main>
~~~

**Bài 2:**

~~~html
<h1>Bài học về liên kết HTML</h1>
<h2>Khái niệm</h2>
<h2>Ví dụ</h2>
~~~

Ví dụ CSS: `h1 { font-size: 1.5rem; }`, `h2 { font-size: 1.25rem; }`. Kích thước hiển thị do CSS quyết định; thẻ HTML vẫn mô tả cấp chủ đề.

**Bài 3:**

~~~html
<main>
  <h1>Các bài học HTML</h1>

  <section>
    <h2>Văn bản và tiêu đề</h2>
    <h3><a href="/html/cap-tieu-de">Cấp tiêu đề trong HTML</a></h3>
    <h3><a href="/html/doan-van">Đoạn văn và ngắt dòng</a></h3>
  </section>

  <section>
    <h2>Liên kết</h2>
    <h3><a href="/html/duong-dan">Liên kết tuyệt đối và tương đối</a></h3>
  </section>
</main>
~~~

Các đường dẫn `/html/...` là ví dụ, không khẳng định tồn tại trên một website cụ thể. Nếu muốn từng bài có mô tả riêng, bạn có thể đặt mỗi `h3` cùng đoạn `p` trong một `<article>`.

**Bài 4:** Dãy sau khi sửa đúng là `h1, h2, h3, h2, h3`. Khi thay `h3` bằng `h6`, đoạn kiểm tra gợi ý một bước nhảy cấp, nhưng đây mới là **dấu hiệu cần đọc lại dàn ý**, không phải phép đánh giá chất lượng nội dung hoàn chỉnh.

## 11. Checklist trước khi xuất bản

- [ ] Trang có chủ đề chính rõ ràng, được diễn đạt bằng một `<h1>` phù hợp trong thiết kế thông thường.
- [ ] Các `<h2>` là những phần lớn thuộc chủ đề chính; `h3`, `h4`… phản ánh các cấp tiểu mục tiếp theo.
- [ ] Không nhảy xuống cấp quá sâu chỉ vì muốn thay đổi kích thước chữ.
- [ ] Tiêu đề không rỗng, không chỉ chứa biểu tượng trang trí hoặc tên chung chung khó phân biệt.
- [ ] Không dùng `<p>`, `<div>` hoặc CSS để giả làm heading khi nội dung thực sự cần ngữ nghĩa tiêu đề.
- [ ] Không lồng `<h1>`–`<h6>` vào nhau hoặc đặt phần tử khối không phù hợp bên trong heading.
- [ ] Không dựa vào `<section>` để tự động suy ra cấp heading; các thẻ heading ghi rõ cấp thực tế.
- [ ] `<title>` và `<h1>` phản ánh cùng chủ đề, dù có thể khác câu chữ.
- [ ] Các liên kết mục lục trỏ đến `id` duy nhất và hoạt động khi không có JavaScript.
- [ ] Đã kiểm tra HTML nguồn, DOM, dãy tiêu đề và nội dung bằng DevTools hoặc công cụ tiếp cận phù hợp.

**Ghi nhớ:** Hãy xây dàn ý trước, chọn `h1` đến `h6` theo quan hệ giữa các ý, rồi dùng CSS để trình bày. Cấu trúc đúng tạo ra tài liệu dễ quét, dễ điều hướng và dễ duy trì, đồng thời giữ được ngữ nghĩa cần thiết ngay cả khi trang chưa có kiểu dáng hoặc tải tài nguyên không đầy đủ.
