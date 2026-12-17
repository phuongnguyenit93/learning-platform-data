# Điều hướng chính, điều hướng bổ sung và nhãn cho nhiều vùng nav

## Mục tiêu bài học

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích vai trò của phần tử `<nav>` và **navigation landmark** trong cấu trúc HTML.
2. Phân biệt **điều hướng chính**, **điều hướng bổ sung**, **breadcrumb**, **mục lục trong trang** và **phân trang** theo mục đích sử dụng.
3. Quyết định lúc nào cần tạo vùng `<nav>` và lúc nào liên kết thông thường không cần được bọc trong `<nav>`.
4. Gán **tên truy cập** dễ hiểu cho nhiều vùng điều hướng bằng `aria-label` hoặc `aria-labelledby`, tránh trùng tên gây nhầm lẫn.
5. Viết HTML có liên kết hoạt động bằng bàn phím, chỉ rõ mục đang xem bằng `aria-current` và có liên kết bỏ qua đến nội dung chính.
6. Quan sát cấu trúc điều hướng trong DOM, Accessibility Tree và kiểm tra khi CSS, JavaScript hoặc tài nguyên phụ chưa tải.

Đây là bài thuộc chương **Điều hướng tài liệu** của module **WEB_HTML**. Tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận cần giúp người đọc tìm được **mình đang ở đâu**, **có thể đi đâu tiếp theo** và **làm cách nào bỏ qua những nội dung lặp lại**. Các vùng `<nav>` là một phần quan trọng của cấu trúc đó, ngay cả khi giao diện được trình bày thành thanh ngang, sidebar hay menu dọc bằng CSS.

## 1. Điều hướng là một vùng có mục đích, không chỉ là một dãy liên kết

Trong một website học web, người dùng có thể gặp đồng thời:

- **Điều hướng chính**: chuyển giữa Trang chủ, Khóa học, Tài liệu, Liên hệ.
- **Đường dẫn phân cấp (breadcrumb)**: biết mình đang ở Trang chủ → HTML → Liên kết.
- **Điều hướng trong tài liệu (mục lục)**: đi đến Mục tiêu, Ví dụ, Bài tập ngay trên một trang dài.
- **Điều hướng bổ sung**: chuyển đến Hướng dẫn trợ giúp, Chính sách, Trung tâm hỗ trợ.
- **Phân trang**: chuyển giữa các trang kết quả hoặc các phần của một danh sách.

Cả năm đều chứa những liên kết, nhưng **không có cùng mục đích**. Đánh dấu đúng từng vùng giúp người dùng dễ định hướng và cho phép các công nghệ hỗ trợ liệt kê hoặc nhảy giữa những vùng điều hướng.

Trong HTML, phần tử `<nav>` biểu diễn một **phần của tài liệu chứa các liên kết điều hướng quan trọng**, dùng để đi tới những tài liệu khác hoặc các phần trong chính tài liệu.

~~~html
<nav>
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
  <a href="/tai-lieu">Tài liệu</a>
</nav>
~~~

Đây là ví dụ HTML hợp lệ. Tuy nhiên, trên trang có nhiều `<nav>`, mỗi vùng nên có **tên truy cập** rõ ràng để phân biệt.

### `<nav>` mang sẵn ngữ nghĩa gì?

Phần tử `<nav>` có vai trò trợ năng ngầm định là **navigation landmark**. Nhiều trình đọc màn hình cho phép người dùng tìm hoặc di chuyển giữa các landmark như:

| Phần tử HTML | Vai trò điển hình | Tác dụng |
| --- | --- | --- |
| `<header>` ở cấp thích hợp | banner | Giới thiệu thương hiệu, nội dung đầu trang. |
| `<nav>` | navigation | Xác định một vùng điều hướng. |
| `<main>` | main | Đánh dấu nội dung chính của tài liệu. |
| `<aside>` | complementary | Nội dung bổ sung liên quan. |
| `<footer>` ở cấp thích hợp | contentinfo | Thông tin cuối trang. |

Các vai trò **banner** và **contentinfo** phụ thuộc vào vị trí trong cấu trúc tài liệu; không phải mọi `<header>` hoặc `<footer>` đều là landmark cấp trang. Tương tự, `<section>` có tên truy cập phù hợp có thể được nhận diện là một vùng (region), nhưng **không thay thế tự động** chức năng điều hướng của `<nav>`.

**Không cần thêm** `role="navigation"` cho một `<nav>` bình thường: ngữ nghĩa ấy đã có sẵn.

~~~html
<!-- Nên: dùng phần tử gốc có ngữ nghĩa -->
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
</nav>

<!-- Thường thừa: nav đã mang navigation role -->
<nav role="navigation" aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
</nav>
~~~

## 2. Phân biệt điều hướng chính và điều hướng bổ sung

### 2.1. Điều hướng chính (primary navigation)

Điều hướng chính cho biết những khu vực cấp cao của website. Nó thường ở gần phần đầu trang và xuất hiện nhất quán trên nhiều trang.

~~~html
<header>
  <a href="/">Thư viện học Web</a>

  <nav aria-label="Chính">
    <ul>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/khoa-hoc">Khóa học</a></li>
      <li><a href="/tai-lieu">Tài liệu</a></li>
      <li><a href="/lien-he">Liên hệ</a></li>
    </ul>
  </nav>
</header>
~~~

Ở ví dụ này, `<nav>` bao quanh nhóm liên kết chính. `<ul>` và `<li>` biểu diễn một danh sách liên kết có quan hệ, nhưng **HTML không bắt buộc mọi `<nav>` đều phải dùng danh sách**. Danh sách thường giúp nhóm mục rõ ràng; hãy dùng theo tính chất nội dung và yêu cầu thiết kế.

Nhãn `aria-label="Chính"` là tên của **vùng điều hướng**, không phải tên của từng liên kết. Nhiều công nghệ hỗ trợ có thể thể hiện vùng này như “Chính, điều hướng” (cách diễn đạt tùy phần mềm/ngôn ngữ).

### 2.2. Điều hướng bổ sung (secondary/supplementary navigation)

Điều hướng bổ sung thường phục vụ một nhu cầu khác với điều hướng chính, chẳng hạn chuyển trong một chuyên mục, xem các trang trợ giúp hoặc đi đến tài nguyên liên quan.

~~~html
<aside aria-labelledby="hoc-html-heading">
  <h2 id="hoc-html-heading">Học HTML</h2>

  <nav aria-label="Các chủ đề HTML">
    <ul>
      <li><a href="/html/cau-truc">Cấu trúc tài liệu</a></li>
      <li><a href="/html/lien-ket">Liên kết và URL</a></li>
      <li><a href="/html/bieu-mau">Biểu mẫu</a></li>
    </ul>
  </nav>
</aside>
~~~

Ở đây:

- `<aside>` thể hiện vùng nội dung bổ sung so với nội dung chính.
- `<h2>` đặt tên phần **Học HTML** trong dàn ý hiển thị.
- `<nav aria-label="Các chủ đề HTML">` xác định chính **nhóm liên kết** để chuyển giữa các bài HTML.

Việc đặt `<nav>` trong `<aside>` **không bắt buộc**; nếu chỉ có một danh sách chủ đề điều hướng, bạn có thể sử dụng `<nav>` trực tiếp bên cạnh `<main>` hoặc bên trong một vùng phù hợp. Chọn phần tử cha dựa trên cấu trúc tài liệu, không theo mục tiêu căn trái/phải bằng CSS.

### 2.3. Khi cùng một phần có nhiều loại liên kết

Một footer có thể chứa địa chỉ liên hệ dưới dạng văn bản, một liên kết email và một nhóm liên kết tới các trang hỗ trợ. Không cần bọc **mọi** liên kết riêng lẻ bằng `<nav>`:

~~~html
<footer>
  <p>Thư viện học Web</p>
  <p>Email: <a href="mailto:hotro@example.com">hotro@example.com</a></p>

  <nav aria-label="Hỗ trợ">
    <ul>
      <li><a href="/tro-giup">Trung tâm trợ giúp</a></li>
      <li><a href="/chinh-sach">Chính sách sử dụng</a></li>
    </ul>
  </nav>
</footer>
~~~

Email trong đoạn văn là **liên kết liên hệ đơn lẻ**; các trang hỗ trợ tạo thành **một vùng điều hướng**. Hãy coi `<nav>` là một nhóm có mục đích quan trọng, không phải lớp bao mặc định cho tất cả thẻ `<a>`.

## 3. Khi nào nên dùng `<nav>` và khi nào không?

| Nội dung trên trang | Có nên dùng `<nav>`? | Lý do |
| --- | --- | --- |
| Menu chính chuyển giữa các phần lớn của website | **Có** | Đây là vùng điều hướng quan trọng. |
| Breadcrumb dẫn đến các cấp cha | **Có** | Hỗ trợ định vị và điều hướng theo phân cấp. |
| Mục lục liên kết đến các heading của bài dài | **Có** | Là vùng điều hướng trong chính tài liệu. |
| Danh sách liên kết tới các trang trợ giúp | **Thường có** | Là một nhóm điều hướng bổ sung rõ mục đích. |
| Phân trang kết quả (1, 2, 3, …) | **Có** | Các liên kết tạo thành một cơ chế điều hướng. |
| Một liên kết trong đoạn văn: “Đọc thêm về HTML” | **Không cần** | Đây chỉ là liên kết tham chiếu trong nội dung. |
| Thông tin tác giả có một liên kết hồ sơ | **Thường không cần** | Không phải nhóm điều hướng quan trọng. |
| Các nút “Lưu”, “Xóa”, “Mở bộ lọc” | **Không**, nếu chỉ là thao tác | Dùng `<button>`; đây không phải hệ liên kết điều hướng. |
| Danh sách các sản phẩm hoặc bài viết có link chi tiết | **Không nhất thiết** | Đó có thể là nội dung chính, không phải một menu. |

Một bài viết có hàng chục liên kết tham khảo **không đồng nghĩa** phải có hàng chục `<nav>`. Quá nhiều landmark không có mục đích rõ sẽ khiến danh sách vùng điều hướng của công nghệ hỗ trợ khó sử dụng hơn.

> **Câu hỏi lựa chọn nhanh:** “Người dùng có thể coi nhóm này là một nơi để chọn đường đi trong trang hoặc website không?” Nếu có, `<nav>` thường phù hợp. Nếu đó chỉ là một liên kết giải thích trong đoạn văn hoặc một nhóm nút thao tác, không cần `<nav>`.

## 4. Vấn đề nảy sinh khi có nhiều vùng `<nav>`

Giả sử bạn viết:

~~~html
<nav>
  <a href="/">Trang chủ</a>
  <a href="/tai-lieu">Tài liệu</a>
</nav>

<nav>
  <a href="#muc-tieu">Mục tiêu</a>
  <a href="#bai-tap">Bài tập</a>
</nav>

<nav>
  <a href="/tro-giup">Trợ giúp</a>
  <a href="/chinh-sach">Chính sách</a>
</nav>
~~~

Cả ba đều là navigation landmark nhưng **không có tên riêng**. Khi một người dùng công nghệ hỗ trợ duyệt danh sách landmark, họ có thể thấy nhiều mục chỉ được gọi chung là “navigation/điều hướng”, không biết mục nào là menu chính, mục lục hay liên kết hỗ trợ.

Giải pháp:

~~~html
<nav aria-label="Chính">
  <a href="/">Trang chủ</a>
  <a href="/tai-lieu">Tài liệu</a>
</nav>

<nav aria-label="Mục lục bài học">
  <a href="#muc-tieu">Mục tiêu</a>
  <a href="#bai-tap">Bài tập</a>
</nav>

<nav aria-label="Hỗ trợ">
  <a href="/tro-giup">Trợ giúp</a>
  <a href="/chinh-sach">Chính sách</a>
</nav>
~~~

Mỗi tên trả lời câu hỏi: **“Đây là vùng điều hướng nào?”**. Tên của vùng khác với tên các liên kết bên trong.

### Quy tắc đặt tên cho nhiều vùng

1. **Khác mục đích → tên khác nhau.** Ví dụ: “Chính”, “Đường dẫn phân cấp”, “Mục lục bài học”, “Hỗ trợ”.
2. **Cùng chức năng, cùng tập lựa chọn → có thể dùng cùng tên** tại hai vị trí, ví dụ hai bản của menu chính cho bố cục khác nhau; nhưng tránh để cả hai bản trùng lặp cùng được trình bày như hai điều hướng hoạt động trong accessibility tree tại một thời điểm.
3. **Tên ngắn, đủ phân biệt.** “Menu 1”, “Menu 2” và “Danh sách” không mô tả mục đích.
4. **Ưu tiên ngôn ngữ của tài liệu.** Với trang `lang="vi"`, dùng tên tiếng Việt tự nhiên.
5. **Không cần tự thêm từ “điều hướng” ở cuối mọi `aria-label`.** Vai trò landmark đã thể hiện đây là vùng navigation, nên tên như “Chính” hoặc “Hỗ trợ” thường đủ.
6. **Nhãn phải đúng với nội dung.** Không đặt `aria-label="Chính"` cho một danh sách chỉ chứa các liên kết pháp lý hoặc phân trang.

Không có yêu cầu kỹ thuật rằng mọi `aria-label` phải tuyệt đối duy nhất. Cần đảm bảo người sử dụng **phân biệt được những vùng có mục đích khác nhau**. Cách biểu diễn tên vùng phụ thuộc vào trình duyệt và công nghệ hỗ trợ.

## 5. Hai cách đặt tên vùng `<nav>`

### 5.1. Dùng `aria-label` khi không có tiêu đề hiển thị phù hợp

~~~html
<nav aria-label="Chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
  </ul>
</nav>
~~~

`aria-label` cung cấp **tên truy cập của chính phần tử `<nav>`**. Nó không tự tạo dòng chữ “Chính” trên giao diện. Cách này hữu ích khi thiết kế không có một tiêu đề trực quan dành riêng cho vùng đó.

Không nhầm với thuộc tính `title`:

~~~html
<!-- Không dựa vào tooltip title để thay cho tên landmark rõ ràng -->
<nav title="Chính">
  <a href="/">Trang chủ</a>
</nav>
~~~

Trong trường hợp muốn đặt tên trực tiếp, `aria-label` rõ ràng hơn. Thuộc tính `title` có thể có cách hiển thị/thông báo khác nhau và không phải cách ưu tiên để đặt tên vùng điều hướng.

### 5.2. Dùng `aria-labelledby` khi đã có tiêu đề hiển thị

~~~html
<nav aria-labelledby="related-nav-title">
  <h2 id="related-nav-title">Chủ đề học tiếp</h2>
  <ul>
    <li><a href="/html/bang">Bảng HTML</a></li>
    <li><a href="/html/bieu-mau">Biểu mẫu HTML</a></li>
  </ul>
</nav>
~~~

Trong ví dụ:

- `<h2>` tạo **tiêu đề nhìn thấy được** và thuộc về dàn ý tài liệu.
- `id="related-nav-title"` định danh tiêu đề đó.
- `aria-labelledby="related-nav-title"` yêu cầu lấy nội dung tiêu đề làm **tên truy cập** cho vùng `<nav>`.

Đây là mẫu đặc biệt hữu ích khi trên trang đã có tiêu đề “Chủ đề học tiếp” và bạn không muốn duy trì thêm một chuỗi tên riêng trong `aria-label`.

**Phải bảo đảm** `id` được tham chiếu tồn tại và không bị trùng trên trang. Nếu nội dung tiêu đề được thay đổi, tên truy cập của vùng cũng sẽ thay đổi theo.

### Không nên gán đồng thời cả hai khi không có lý do

~~~html
<!-- Tránh cấu hình hai tên mâu thuẫn -->
<nav aria-label="Hỗ trợ" aria-labelledby="toc-title">
  <h2 id="toc-title">Mục lục</h2>
  ...
</nav>
~~~

Khi có cả hai, tên từ `aria-labelledby` thường được ưu tiên trong thuật toán tính tên truy cập. Điều này dễ gây nhầm lẫn cho người bảo trì, vì người đọc mã có thể nghĩ vùng mang tên “Hỗ trợ” nhưng phần mềm hỗ trợ nhận tên “Mục lục”.

**Khuyến nghị:** Dùng **một nguồn tên rõ ràng**: `aria-label` nếu không có tiêu đề hiển thị, hoặc `aria-labelledby` nếu có tiêu đề phù hợp.

## 6. Các mẫu điều hướng thường gặp

### 6.1. Breadcrumb: biết mình đang ở cấp nào

Breadcrumb thể hiện đường đi theo cấp bậc thông tin, ví dụ:

~~~text
Trang chủ / HTML / Điều hướng tài liệu
~~~

HTML:

~~~html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/html">HTML</a></li>
    <li><span aria-current="page">Điều hướng tài liệu</span></li>
  </ol>
</nav>
~~~

Vì đây là một đường đi **có thứ tự**, `<ol>` thể hiện cấu trúc tự nhiên. Mục cuối là trang đang xem; ở ví dụ này, nó chỉ có văn bản nên không tạo liên kết trỏ tới chính trang hiện tại. `aria-current="page"` giúp thông báo trạng thái hiện tại theo cách được hỗ trợ, dù phần tử không phải `<a>`.

Bạn cũng có thể dùng liên kết có `aria-current="page"` cho mục cuối khi thiết kế cần cho phép nhấp lại vào trang đang xem. Điều quan trọng là **không gắn trạng thái “trang hiện tại” cho nhiều mục khác nhau trong cùng một tập điều hướng**.

Không dùng ký tự `>` hoặc `/` chèn trực tiếp thành văn bản không được phân biệt nếu nó gây đọc rối. Nếu muốn dấu phân cách trực quan, thường nên tạo bằng CSS để không thêm thông tin trang trí không cần thiết vào tên của từng liên kết.

### 6.2. Mục lục trong một tài liệu dài

~~~html
<nav aria-labelledby="toc-heading">
  <h2 id="toc-heading">Mục lục bài học</h2>
  <ol>
    <li><a href="#muc-tieu">Mục tiêu</a></li>
    <li><a href="#vi-du">Ví dụ thực hành</a></li>
    <li><a href="#tong-ket">Tổng kết</a></li>
  </ol>
</nav>

<main>
  <h1>Điều hướng tài liệu HTML</h1>
  <section>
    <h2 id="muc-tieu">Mục tiêu</h2>
    <p>Học cách tổ chức các vùng điều hướng.</p>
  </section>
  <section>
    <h2 id="vi-du">Ví dụ thực hành</h2>
    <p>Viết HTML với các thẻ nav có tên rõ ràng.</p>
  </section>
  <section>
    <h2 id="tong-ket">Tổng kết</h2>
    <p>Kiểm tra bằng bàn phím và DevTools.</p>
  </section>
</main>
~~~

Các liên kết `href="#..."` hoạt động bằng cơ chế **fragment navigation** mặc định, không cần JavaScript. Mỗi `id` đích phải duy nhất. Nếu nội dung của mục có thể được thêm sau khi tải, hãy kiểm tra hành vi điều hướng tại thời điểm liên kết được kích hoạt.

### 6.3. Phân trang danh sách

~~~html
<nav aria-label="Phân trang bài học">
  <ul>
    <li><a href="?page=1">Trang 1</a></li>
    <li><a href="?page=2" aria-current="page">Trang 2</a></li>
    <li><a href="?page=3">Trang 3</a></li>
    <li><a href="?page=3">Trang tiếp theo</a></li>
  </ul>
</nav>
~~~

Giả sử người dùng đang ở trang 2, giá trị `aria-current="page"` đánh dấu trang hiện tại. Liên kết **Trang tiếp theo** trỏ tới trang 3 theo dữ kiện của ví dụ.

Trong triển khai thật, cần kiểm tra giá trị `page`, số trang và giới hạn danh sách; không tạo liên kết “Trang tiếp theo” khi đã ở trang cuối. Hãy ưu tiên tên liên kết “Trang 2”, “Trang tiếp theo” thay vì chỉ một ký hiệu không có lời giải thích.

### 6.4. Điều hướng tài liệu trong sidebar

~~~html
<aside>
  <nav aria-labelledby="side-nav-heading">
    <h2 id="side-nav-heading">Các bài trong chương</h2>
    <ul>
      <li><a href="cau-truc.html">Cấu trúc HTML</a></li>
      <li><a href="lien-ket.html" aria-current="page">Liên kết HTML</a></li>
      <li><a href="bang.html">Bảng dữ liệu</a></li>
    </ul>
  </nav>
</aside>
~~~

Thẻ `<aside>` nói rằng nội dung bổ sung liên quan đến trang, còn `<nav>` xác định nhóm liên kết của chương. Các tên truy cập đến từ những thẻ HTML có ngữ nghĩa thay vì một `<div>` chỉ được tạo để căn lề.

## 7. Đánh dấu liên kết đang xem bằng `aria-current`

Một menu không chỉ cho biết người dùng có thể đi đâu mà còn nên cho họ biết **mình đang ở đâu**.

~~~html
<nav aria-label="Chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc" aria-current="page">Khóa học</a></li>
    <li><a href="/tai-lieu">Tài liệu</a></li>
  </ul>
</nav>
~~~

Ý nghĩa:

- `aria-current="page"` đánh dấu liên kết đại diện cho **trang hiện tại** trong một tập liên kết.
- `aria-current="step"` có thể phù hợp cho **bước hiện tại** trong một tiến trình từng bước, nếu các mục thực sự đại diện cho các bước.
- `aria-current="location"` dùng khi muốn nêu **vị trí hiện tại** trong một cấu trúc điều hướng và không có ý định nói đó là toàn bộ trang hiện tại.
- Giá trị `aria-current="false"` hoặc không có thuộc tính đều thể hiện không phải mục hiện tại; thường chỉ cần **bỏ thuộc tính** ở các mục còn lại.

**Không nhầm với `aria-selected`**: `aria-selected` được dùng cho các widget có mô hình lựa chọn như tab, option hoặc gridcell trong những vai trò hỗ trợ. Menu điều hướng bằng liên kết tới trang khác thường dùng `aria-current="page"`, không biến thành tab widget chỉ để đổi màu.

### Trạng thái nhìn thấy vẫn cần thiết

ARIA giúp công nghệ hỗ trợ nhận biết ý nghĩa, nhưng bản thân `aria-current` không buộc trình duyệt phải hiển thị một kiểu màu cụ thể. Có thể bổ sung CSS:

~~~css
nav a[aria-current="page"] {
  font-weight: 700;
  text-decoration: underline;
}
~~~

Nên có dấu hiệu **không chỉ dựa vào màu sắc**. CSS chỉ làm rõ trạng thái trực quan; ý nghĩa trạng thái đã tồn tại trong HTML ngay từ đầu.

## 8. Trang đầy đủ với nhiều vùng điều hướng được đặt tên

Ví dụ dưới đây kết hợp điều hướng chính, breadcrumb, mục lục và điều hướng hỗ trợ trong một tài liệu HTML hoàn chỉnh. Các URL bắt đầu bằng `/` là **đường dẫn minh họa**; khi thực hành trong môi trường tệp `file://`, hãy thay bằng đường dẫn tương đối phù hợp hoặc dùng máy chủ phát triển.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Tìm hiểu menu chính, breadcrumb và mục lục trong HTML.">
  <title>Điều hướng tài liệu HTML | Thư viện học Web</title>
  <style>
    .skip-link {
      position: absolute;
      top: -4rem;
      left: 0.5rem;
      padding: 0.5rem;
      background: white;
      color: black;
    }
    .skip-link:focus {
      top: 0.5rem;
    }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a class="skip-link" href="#noi-dung-chinh">
    Bỏ qua điều hướng đến nội dung chính
  </a>

  <header>
    <a href="/">Thư viện học Web</a>
    <nav aria-label="Chính">
      <ul>
        <li><a href="/">Trang chủ</a></li>
        <li><a href="/khoa-hoc" aria-current="page">Khóa học</a></li>
        <li><a href="/tai-lieu">Tài liệu</a></li>
      </ul>
    </nav>
  </header>

  <nav aria-label="Đường dẫn phân cấp">
    <ol>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/html">HTML</a></li>
      <li>
        <span aria-current="page">Điều hướng tài liệu</span>
      </li>
    </ol>
  </nav>

  <nav aria-labelledby="muc-luc-heading">
    <h2 id="muc-luc-heading">Mục lục bài học</h2>
    <ul>
      <li><a href="#muc-tieu">Mục tiêu</a></li>
      <li><a href="#vi-du">Ví dụ</a></li>
      <li><a href="#tong-ket">Tổng kết</a></li>
    </ul>
  </nav>

  <main id="noi-dung-chinh">
    <article>
      <h1>Điều hướng tài liệu HTML</h1>

      <section aria-labelledby="muc-tieu">
        <h2 id="muc-tieu">Mục tiêu</h2>
        <p>Phân biệt menu chính, breadcrumb và mục lục.</p>
      </section>

      <section aria-labelledby="vi-du">
        <h2 id="vi-du">Ví dụ</h2>
        <p>Mỗi vùng điều hướng có một mục đích và tên rõ ràng.</p>
      </section>

      <section aria-labelledby="tong-ket">
        <h2 id="tong-ket">Tổng kết</h2>
        <p>Ưu tiên liên kết HTML có href và tên dễ hiểu.</p>
      </section>
    </article>
  </main>

  <footer>
    <p>Thư viện học Web – tài liệu thực hành.</p>
    <nav aria-label="Hỗ trợ">
      <ul>
        <li><a href="/tro-giup">Trợ giúp</a></li>
        <li><a href="/lien-he">Liên hệ</a></li>
      </ul>
    </nav>
  </footer>
</body>
</html>
~~~

### Nhìn lại các vùng trong ví dụ

| Vùng | Thẻ và cách đặt tên | Mục đích |
| --- | --- | --- |
| Bỏ qua nội dung lặp | `<a href="#noi-dung-chinh">` trước header | Chuyển nhanh tới nội dung chính bằng bàn phím. |
| Menu chính | `<nav aria-label="Chính">` | Điều hướng giữa các phần của website. |
| Breadcrumb | `<nav aria-label="Đường dẫn phân cấp">` | Cho biết vị trí theo hệ phân cấp. |
| Mục lục | `<nav aria-labelledby="muc-luc-heading">` | Nhảy đến các phần trong bài. |
| Nội dung chính | `<main id="noi-dung-chinh">` | Vùng nội dung cần tập trung đọc. |
| Hỗ trợ | `<nav aria-label="Hỗ trợ">` trong footer | Truy cập trang trợ giúp và liên hệ. |

Đường dẫn `#muc-tieu`, `#vi-du`, `#tong-ket` và liên kết bỏ qua đều hoạt động bằng HTML gốc. CSS chỉ bổ sung cách thể hiện tiêu điểm và cách ẩn liên kết bỏ qua khi chưa được chọn; **khi CSS không tải**, liên kết bỏ qua xuất hiện như liên kết văn bản thông thường và vẫn dùng được.

### Một lưu ý về trạng thái hiện tại

Ví dụ trên minh họa `aria-current="page"` cho mục **Khóa học** trong menu chính, còn breadcrumb đánh dấu trang chi tiết **Điều hướng tài liệu**. Đây là hai **tập điều hướng khác nhau** và hai cấp trong hệ thông tin, nên không mâu thuẫn về mục đích. Khi triển khai, bảo đảm trạng thái của từng menu phản ánh chính URL thực tế, không giữ nguyên thuộc tính từ template khi người dùng chuyển sang trang khác.

## 9. Điều hướng bằng bàn phím và liên kết bỏ qua

### Vì sao cần “Bỏ qua đến nội dung chính”?

Một website nhiều trang thường lặp lại logo, menu chính, breadcrumb và các liên kết chung. Người chỉ dùng bàn phím có thể phải nhấn **Tab** qua nhiều liên kết giống nhau trước khi đến nội dung của trang.

Một **skip link** ở đầu tài liệu giúp rút ngắn con đường đó:

~~~html
<a href="#noi-dung">Bỏ qua đến nội dung chính</a>

<header>
  <!-- Menu chính ... -->
</header>

<main id="noi-dung">
  <h1>Nội dung chính</h1>
  <p>Bắt đầu bài học ở đây.</p>
</main>
~~~

Liên kết này thường được đặt **trước** những nhóm điều hướng lặp lại để người dùng có thể kích hoạt sớm. Nếu giao diện muốn skip link chỉ hiện khi nhận tiêu điểm, CSS phải bảo đảm nó xuất hiện rõ khi dùng Tab. Tránh ẩn hoàn toàn bằng `display:none`, `visibility:hidden` hoặc `hidden` vì các cách đó có thể khiến nó không dùng được như mong đợi.

Việc nhảy đến fragment thường giúp cuộn đến đích; **hành vi chuyển focus tới vùng đích có thể khác nhau** giữa trình duyệt và công nghệ hỗ trợ. Hãy thử thực tế để bảo đảm người dùng có thể tiếp tục tương tác ở phần nội dung.

### Thứ tự điều hướng

Các thẻ `<a href="…">` nhận tiêu điểm theo **thứ tự DOM** thông thường. CSS có thể dàn hàng hoặc đổi vị trí hiển thị, nhưng không nên tạo sự khác biệt lớn giữa thứ tự nhìn thấy và thứ tự bàn phím.

Thực hành:

1. Từ đầu trang, nhấn **Tab** một lần và quan sát skip link.
2. Nhấn **Enter** để chuyển đến `<main>`.
3. Trở về đầu trang, tiếp tục nhấn **Tab** qua menu chính, breadcrumb và mục lục.
4. Nhấn **Enter** trên một liên kết `#fragment` để kiểm tra chuyển vị trí.
5. Quan sát dấu **focus**; không xóa `outline` mà không cung cấp dấu thay thế.

Không cần gán `tabindex="0"` cho từng liên kết có `href`: chúng đã có khả năng nhận tiêu điểm mặc định. Tránh `tabindex` với số dương để ép thứ tự bởi nó có thể làm việc điều hướng trở nên khó dự đoán.

## 10. Khi giao diện có menu đóng/mở hoặc điều hướng đáp ứng

Một menu ở màn hình hẹp có thể được **ẩn/hiện bằng nút**, nhưng các mục dùng để đi đến URL vẫn phải là liên kết:

~~~html
<button
  type="button"
  id="toggle-primary-nav"
  aria-controls="primary-nav"
  aria-expanded="false">
  Hiện menu chính
</button>

<nav id="primary-nav" aria-label="Chính" hidden>
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/tai-lieu">Tài liệu</a></li>
  </ul>
</nav>
~~~

Ví dụ JavaScript **tối giản** để điều khiển hành vi của nút:

~~~js
const toggle = document.getElementById("toggle-primary-nav");
const primaryNav = document.getElementById("primary-nav");

toggle.addEventListener("click", () => {
  const willOpen = primaryNav.hidden;
  primaryNav.hidden = !willOpen;
  toggle.setAttribute("aria-expanded", String(willOpen));
  toggle.textContent = willOpen ? "Ẩn menu chính" : "Hiện menu chính";
});
~~~

Điểm phân biệt:

- `<button>` kích hoạt hành động **mở/đóng menu**; `aria-expanded` phản ánh trạng thái, `aria-controls` liên hệ nút với vùng liên quan.
- `<nav>` vẫn là vùng điều hướng, chứa các `<a href>` thực sự.
- Khi `hidden` đang có, menu bị ẩn khỏi giao diện và thường không tham gia cây trợ năng/thứ tự Tab.

**Giới hạn của ví dụ:** Đây chỉ là minh họa trạng thái đóng/mở, chưa phải thành phần responsive hoàn chỉnh. Vì `hidden` có sẵn và JavaScript chịu trách nhiệm bỏ nó, nếu JavaScript **không tải hoặc lỗi**, menu sẽ bị ẩn mãi. Trên website thực tế, hãy dùng phương pháp **progressive enhancement**, chẳng hạn:

1. Ban đầu phục vụ các liên kết trong `<nav>` **hiển thị và dùng được**.
2. Chỉ sau khi JavaScript đã khởi tạo thành công mới bật chế độ thu gọn và hiển thị nút điều khiển.
3. Đảm bảo khi CSS hoặc JS hỏng, người dùng vẫn truy cập được các liên kết quan trọng.
4. Với menu phức tạp, kiểm tra quản lý focus, phím Esc nếu cần, hiệu ứng đóng/mở, tình huống thay đổi kích thước màn hình và cách công nghệ hỗ trợ thông báo trạng thái.

Đừng đưa `role="menu"` hoặc `role="menuitem"` vào menu điều hướng website chỉ vì giao diện trông giống “menu”: các vai trò ARIA này thuộc mô hình widget đặc thù với yêu cầu tương tác bàn phím khác. Một danh sách liên kết trong `<nav>` thường là lựa chọn đơn giản và đáng tin cậy hơn.

## 11. Kiểm tra các vùng điều hướng bằng DevTools

### 11.1. Quan sát mã nguồn và DOM

1. Tạo tệp `index.html` từ ví dụ phần 8, lưu UTF-8 rồi mở bằng trình duyệt.
2. Dùng **View Page Source / Xem nguồn trang** để tìm mọi phần tử `<nav>`, `aria-label` và `aria-labelledby`.
3. Mở **DevTools → Elements / Inspector**, mở cây DOM, quan sát từng `<nav>` và các liên kết con.
4. Kiểm tra xem mỗi `id` được `aria-labelledby` tham chiếu có thực sự tồn tại không.
5. Nếu trang có JavaScript, so sánh DOM hiện tại và HTML nguồn ban đầu khi có khác biệt.

Ví dụ truy vấn trong Console:

~~~js
document.querySelectorAll("nav").length
document.querySelectorAll("nav[aria-label]").length
document.querySelectorAll("nav[aria-labelledby]").length
~~~

Kết quả cho biết số lượng vùng được đánh dấu và **cách đặt tên**, không khẳng định các vùng được thiết kế đúng mục đích.

### 11.2. Liệt kê nhãn của các vùng `<nav>`

Chạy đoạn mã sau:

~~~js
const navigationRegions = [...document.querySelectorAll("nav")];

console.table(navigationRegions.map((region, index) => {
  const labelledBy = region.getAttribute("aria-labelledby");
  const visibleHeading = labelledBy
    ? labelledBy.split(/\s+/).map((id) =>
        document.getElementById(id)?.textContent.trim() ?? "(thiếu id)"
      ).join(" ")
    : "";

  return {
    number: index + 1,
    ariaLabel: region.getAttribute("aria-label") || "(không có)",
    labelledBy: labelledBy || "(không có)",
    headingText: visibleHeading || "(không có)",
    linkCount: region.querySelectorAll("a[href]").length
  };
}));
~~~

Đây là công cụ **rà soát cấu trúc** đơn giản: nó không tính đầy đủ thuật toán accessible name, không biết các phần tử bị ẩn, sự ưu tiên của các nguồn tên, hay ngữ cảnh từ các vai trò khác. Nếu cần xác minh tên truy cập thực tế, hãy xem **Accessibility Tree** trong DevTools và thử công nghệ hỗ trợ.

### 11.3. Kiểm tra liên kết và trạng thái hiện tại

~~~js
const currentItems = [...document.querySelectorAll(
  'nav [aria-current]:not([aria-current="false"])'
)];

console.table(currentItems.map((item) => ({
  text: item.textContent.trim(),
  current: item.getAttribute("aria-current"),
  href: item.getAttribute("href") ?? "(không phải liên kết)"
})));
~~~

Hãy kiểm tra mỗi `aria-current` có đúng vị trí trang/bước đang xem. Nếu nhiều vùng `<nav>` cùng tồn tại, **có thể có trạng thái hiện tại riêng trong từng tập**, ví dụ menu chính và breadcrumb; không kết luận mọi `aria-current` lặp lại đều sai.

### 11.4. Xem accessibility landmarks

Trong Chrome/Edge hoặc Firefox, công cụ Accessibility có thể cho thấy phần tử `<nav>` được nhận diện là **navigation** cùng tên truy cập được tính. Tên menu hoặc vị trí trong DevTools có thể khác theo trình duyệt/phiên bản.

Thử so sánh:

- Một `<nav>` không có tên.
- Một `<nav aria-label="Chính">`.
- Một `<nav aria-labelledby="muc-luc-heading">` có tiêu đề `h2` tương ứng.
- Một vùng `<nav>` đang có thuộc tính `hidden`.

Đây là cách nhìn trực tiếp vào ý nghĩa trợ năng mà trình duyệt cung cấp. Tuy nhiên, kiểm tra thực tế bằng bàn phím và công nghệ hỗ trợ vẫn cần thiết, vì từng phần mềm có thể diễn đạt khác nhau.

## 12. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Trang có nhiều `<nav>` nhưng không có nhãn | Các vùng hiện tên chung, khó phân biệt khi duyệt landmark. | Đặt tên theo mục đích bằng `aria-label` hoặc `aria-labelledby`. |
| Mọi vùng đều tên “Menu” | Người dùng không biết menu nào là chính, mục lục hay hỗ trợ. | Dùng “Chính”, “Mục lục bài học”, “Hỗ trợ”… |
| `aria-labelledby` trỏ đến `id` không tồn tại | Vùng có thể thiếu tên truy cập dự kiến. | Đảm bảo `id` duy nhất và tham chiếu đúng. |
| Đặt `aria-label` và `aria-labelledby` mâu thuẫn | Tên hiển thị và tên truy cập không nhất quán. | Ưu tiên một nguồn tên phù hợp. |
| Dùng `<nav>` cho từng liên kết trong đoạn văn | Quá nhiều landmark không có ích. | Giữ liên kết trực tiếp trong đoạn hoặc vùng nội dung. |
| Dùng `<div>` có CSS giống menu nhưng không có ngữ nghĩa | Người dùng khó nhận biết vùng điều hướng. | Dùng `<nav>` khi đây thực sự là vùng điều hướng. |
| Dùng `<a href="#">` cho nút mở menu | Hành vi điều hướng không phù hợp. | Dùng `<button>` để thay đổi trạng thái. |
| Dùng `aria-selected` để đánh dấu trang hiện tại | Không đúng mô hình trạng thái của hyperlink thông thường. | Dùng `aria-current="page"`. |
| Không có skip link trên trang có nhiều liên kết lặp | Người dùng bàn phím phải đi qua các điều khiển lặp lại. | Thêm liên kết bỏ qua đến `<main>`. |
| Menu mobile ẩn mặc định và chỉ JS mới hiện | JS lỗi khiến người dùng không truy cập được menu. | Thiết kế progressive enhancement. |
| CSS đổi thứ tự trực quan quá nhiều so với DOM | Thứ tự Tab không trùng với cách bố trí nhìn thấy. | Giữ thứ tự DOM logic và thử bàn phím. |
| Dùng `role="menu"` không đúng ngữ cảnh | Tăng yêu cầu xử lý tương tác đặc thù, dễ gây lỗi truy cập. | Dùng `<nav>` + các liên kết HTML thông thường. |

## 13. Bài tập thực hành

### Bài 1: Đặt tên cho ba vùng điều hướng

Cho đoạn HTML:

~~~html
<nav>
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
</nav>

<nav>
  <a href="#gioi-thieu">Giới thiệu</a>
  <a href="#bai-tap">Bài tập</a>
</nav>

<nav>
  <a href="/tro-giup">Trợ giúp</a>
  <a href="/lien-he">Liên hệ</a>
</nav>
~~~

**Yêu cầu:**

1. Gán tên truy cập phù hợp cho cả ba `<nav>`.
2. Giải thích vì sao gán tất cả thành `aria-label="Menu"` chưa đủ.
3. Nếu muốn phần mục lục có một heading hiển thị, hãy thay cách đặt tên của vùng đó bằng `aria-labelledby`.

### Bài 2: Viết breadcrumb có trang hiện tại

Tạo breadcrumb cho đường dẫn:

~~~text
Trang chủ → Khóa học → HTML cơ bản
~~~

**Yêu cầu:** Dùng `<nav>`, `<ol>`, liên kết cho hai cấp cha và `aria-current="page"` cho mục cuối. Không cần thêm ký tự mũi tên vào văn bản liên kết.

### Bài 3: Chọn đúng phần tử

Cho các trường hợp:

1. Nhóm nút **Lưu**, **Xóa**, **Đóng** trong trình chỉnh sửa.
2. Mục lục một bài dài có liên kết tới ba heading.
3. Một liên kết “Đọc thêm về CSS” nằm trong đoạn văn.
4. Danh sách các trang hỗ trợ ở footer.

**Yêu cầu:** Chọn nơi nào cần `<nav>`, nơi nào chỉ cần các phần tử thích hợp khác. Giải thích ngắn gọn.

### Bài 4: Thêm liên kết bỏ qua

Trang hiện có:

~~~html
<header>
  <nav aria-label="Chính">
    <a href="/">Trang chủ</a>
    <a href="/bai-hoc">Bài học</a>
  </nav>
</header>
<main>
  <h1>Hướng dẫn HTML</h1>
</main>
~~~

**Yêu cầu:** Thêm một liên kết bỏ qua trước `<header>` và `id` tương ứng vào `<main>`. Kiểm tra bằng Tab và Enter.

### Bài 5: Sửa trạng thái trang hiện tại

~~~html
<nav aria-label="Chính">
  <a href="/" aria-selected="true">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
</nav>
~~~

Giả sử đang ở trang chủ. **Yêu cầu:** Đổi trạng thái của liên kết đầu sang thuộc tính phù hợp; thêm cách biểu diễn trực quan bằng CSS mà không chỉ dựa vào màu sắc.

### Bài 6: Rà soát DOM

Tạo tệp `index.html` từ ví dụ phần 8 rồi:

1. Mở DevTools → Console và đếm số `<nav>`.
2. Dùng đoạn mã phần 11.2 để liệt kê tên các vùng.
3. Quan sát accessibility role/name trong DevTools nếu trình duyệt hỗ trợ.
4. Dùng Tab/Enter thử skip link và ít nhất một liên kết mục lục.
5. Tắt JavaScript hoặc để CSS không tải và ghi lại chức năng nào vẫn hoạt động.

### Tự đối chiếu

**Bài 1:** Ba vùng có thể lần lượt dùng:

~~~html
<nav aria-label="Chính">...</nav>
<nav aria-label="Mục lục bài học">...</nav>
<nav aria-label="Hỗ trợ">...</nav>
~~~

Để có heading hiển thị cho mục lục:

~~~html
<nav aria-labelledby="toc-title">
  <h2 id="toc-title">Mục lục bài học</h2>
  <a href="#gioi-thieu">Giới thiệu</a>
  <a href="#bai-tap">Bài tập</a>
</nav>
~~~

Các dấu `...` trong ba thẻ đầu là **ký hiệu rút gọn để chỉ nội dung liên kết của đề bài**, không phải mã HTML hoàn chỉnh để chạy; khi thực hành hãy giữ những liên kết cụ thể từ đề.

**Bài 2:**

~~~html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><span aria-current="page">HTML cơ bản</span></li>
  </ol>
</nav>
~~~

**Bài 3:** Nhóm nút thao tác không phải navigation landmark; mục lục và nhóm trang hỗ trợ thường nên dùng `<nav>`; một liên kết đọc thêm nằm trong đoạn văn không cần bọc `<nav>`.

**Bài 4:**

~~~html
<a href="#noi-dung">Bỏ qua đến nội dung chính</a>
<header>
  <nav aria-label="Chính">
    <a href="/">Trang chủ</a>
    <a href="/bai-hoc">Bài học</a>
  </nav>
</header>
<main id="noi-dung">
  <h1>Hướng dẫn HTML</h1>
</main>
~~~

**Bài 5:**

~~~html
<nav aria-label="Chính">
  <a href="/" aria-current="page">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
</nav>
~~~

~~~css
nav a[aria-current="page"] {
  font-weight: bold;
  text-decoration: underline;
}
~~~

**Bài 6:** Trong ví dụ phần 8 có **bốn** vùng `<nav>`: Chính, Đường dẫn phân cấp, Mục lục bài học và Hỗ trợ. Skip link và liên kết mục lục hoạt động theo cơ chế HTML gốc; khi CSS không tải, nội dung và liên kết vẫn có sẵn. Kết quả chính xác của thao tác focus sau khi đi tới một fragment có thể khác tùy trình duyệt.

## 14. Checklist trước khi xuất bản

- [ ] Có một vùng điều hướng chính dễ nhận biết, gồm các liên kết đến khu vực cấp cao của website.
- [ ] Các vùng điều hướng bổ sung chỉ xuất hiện khi có mục đích rõ ràng, không bọc mọi liên kết vào `<nav>`.
- [ ] Nếu có nhiều `<nav>`, các vùng có mục đích khác nhau mang **tên truy cập khác nhau**.
- [ ] Tên vùng sử dụng `aria-label` hoặc `aria-labelledby` phù hợp; mọi `id` được tham chiếu đều tồn tại và duy nhất.
- [ ] Không dùng `role="navigation"` dư thừa trên `<nav>`, không dùng `role="menu"` vô cớ cho menu website.
- [ ] Breadcrumb thể hiện phân cấp rõ ràng và xác định trang hiện tại khi phù hợp.
- [ ] `aria-current` phản ánh đúng mục đang xem; không thay thế bằng `aria-selected` cho liên kết điều hướng bình thường.
- [ ] Mục lục dùng `href="#id"` trỏ đến phần tử `id` hợp lệ.
- [ ] Menu có liên kết với tên rõ ràng; hành động đóng/mở dùng nút thật.
- [ ] Có cách bỏ qua nội dung lặp lại khi trang chứa nhiều nhóm điều hướng.
- [ ] Thứ tự Tab logic, có dấu hiệu focus và không phải dùng `tabindex` dương để ép thứ tự.
- [ ] Liên kết chính còn hoạt động khi CSS/JavaScript chưa tải hoặc bị lỗi; menu thu gọn có phương án dự phòng.
- [ ] Đã quan sát HTML nguồn, DOM, tên landmark trong công cụ trợ năng và thử bằng bàn phím.

**Ghi nhớ:** `<nav>` là **vùng điều hướng có ngữ nghĩa**, không chỉ là một khối để dàn các liên kết. Khi một trang có menu chính, breadcrumb, mục lục và nhóm hỗ trợ, hãy đặt tên theo **mục đích của từng vùng**. Nhờ đó, người dùng nhìn bằng mắt, dùng bàn phím hoặc công nghệ hỗ trợ đều có thể hiểu cấu trúc và tìm đường đi, kể cả khi giao diện chưa được trang trí hoặc tài nguyên tải chưa hoàn tất.
