# Giữ thứ tự đọc, chú thích, tiêu đề bảng và đích liên kết trong bản in

Một trang HTML có thể rất dễ sử dụng trên màn hình nhưng trở nên khó hiểu khi người đọc chọn **In (Print)**, xuất PDF hoặc mở tệp lúc không có mạng. Ví dụ: cột bên phải chứa định nghĩa được CSS đặt trước nội dung chính, một chú thích chỉ xuất hiện khi rê chuột, bảng nhiều trang bị mất hàng tiêu đề hoặc câu “Xem chi tiết” trở thành vô nghĩa trên giấy vì không có địa chỉ nguồn. Vấn đề không chỉ là chọn khổ giấy và màu mực, mà là **giữ nguyên cấu trúc tri thức và đường kiểm chứng thông tin**.

Bài thuộc chương **In và đọc ngoại tuyến** trong mô-đun **WEB_HTML**. Trọng tâm là tổ chức HTML đúng ngữ nghĩa và dễ tiếp cận ngay từ đầu, sau đó dùng CSS dành cho bản in để trình bày rõ ràng. Những nội dung chính, chú thích, dữ liệu bảng và địa chỉ tham khảo phải tiếp tục có ý nghĩa khi JavaScript không chạy, ảnh hoặc stylesheet ngoài không tải và người đọc không thể bấm liên kết trên tờ giấy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **thứ tự nội dung trong HTML/DOM**, thứ tự trình bày bởi CSS và thứ tự người đọc tiếp nhận trong bản in.
- Tạo trang có `header`, `main`, `article`, `section`, `h1`–`h3`, `p`, `ol`/`ul` theo trật tự logic, không phụ thuộc vào việc đảo cột bằng CSS.
- Giữ chú thích hình bằng `figure`/`figcaption` và chú thích nguồn/ghi chú bằng văn bản HTML có nhãn và đích `id` thực.
- Sử dụng `table`, `caption`, `thead`, `tbody`, `th scope` và các quy tắc phân trang để bản in nhiều trang dễ hiểu.
- Phân biệt liên kết nội bộ (`#id`), liên kết tài nguyên ngoài và liên kết chỉ là thao tác JavaScript; giữ địa chỉ hoặc thông tin nhận diện đích khi in ra giấy.
- Viết `@media print` và `@page` vừa phải, giảm nội dung điều khiển không cần thiết mà không xóa nội dung cốt lõi.
- Tạo bản HTML **tự chứa** để mở qua `file://`, đọc được khi mất mạng và xuất PDF/giấy bằng chức năng in của trình duyệt.
- Thực hiện kiểm thử Print Preview, bàn phím, tắt CSS/JavaScript và lỗi tải tài nguyên.

## 2. Bản in là một cách đọc tài liệu, không chỉ là ảnh chụp màn hình

Khi nhấn **Ctrl+P** hoặc **Cmd+P**, trình duyệt tạo bố cục theo môi trường in (*print media*), áp dụng CSS tương ứng và chia nội dung thành các trang (*pagination*). Trên giấy, người đọc không còn có khả năng rê chuột, mở menu động, cuộn vùng riêng hay bấm liên kết. Nếu chọn lưu thành PDF, một số trình duyệt có thể giữ liên kết nhấp được, nhưng **không thể bảo đảm mọi trình in/PDF đều giữ**.

Vì vậy cần phân biệt:

| Thành phần | Khi xem trên màn hình | Khi in/PDF/đọc offline |
| --- | --- | --- |
| Thứ tự nội dung | CSS grid/flex có thể đổi vị trí nhìn thấy. | Bản in nên theo thứ tự logic; không dựa vào “nhìn gần nhau” để hiểu quan hệ. |
| Liên kết | Nhấp để chuyển đến `href`. | Trên giấy phải có tên đích, URL hoặc chú thích nguồn khi cần; PDF có thể có liên kết nhưng không nên là đường duy nhất. |
| Chú thích | Có thể dùng tooltip/popover tương tác. | Chú thích thiết yếu cần là chữ nằm trong dòng đọc bình thường. |
| Bảng dữ liệu | Có thể cuộn ngang và giữ header dính trên màn hình. | Bản in cần hàng tiêu đề rõ và bố cục vừa khổ giấy; không thể trông chờ cuộn ngang. |
| Ảnh, biểu đồ | Có thể tải từ mạng, có thể có tương tác. | `alt`, `figcaption` và dữ liệu quan trọng dạng chữ/bảng bảo đảm vẫn hiểu nếu ảnh mất. |
| Menu/bộ lọc | Hữu ích cho thao tác. | Có thể giảm bớt nếu không chứa nội dung quan trọng; không được ẩn luôn bảng hoặc chú thích. |
| Chữ do JavaScript tạo | Có thể xuất hiện sau khi API phản hồi. | Không nên buộc nội dung cốt lõi chờ script; người dùng có thể in trước khi dữ liệu về. |

**Nguyên tắc:** HTML có cấu trúc đúng là nguồn sự thật của nội dung; CSS in chỉ thay đổi **cách trình bày**, không được là nơi duy nhất chứa dữ liệu cần hiểu.

## 3. Giữ thứ tự đọc bằng HTML ngữ nghĩa

### 3.1. DOM order là nền tảng

Xem cấu trúc sau:

~~~html
<main>
  <article>
    <h1>Hướng dẫn đăng ký thư viện</h1>

    <section aria-labelledby="muc-dieu-kien">
      <h2 id="muc-dieu-kien">1. Điều kiện</h2>
      <p>Mỗi người có thể đăng ký tại quầy hướng dẫn.</p>
    </section>

    <section aria-labelledby="muc-thuc-hien">
      <h2 id="muc-thuc-hien">2. Các bước thực hiện</h2>
      <ol>
        <li>Chuẩn bị thông tin liên hệ.</li>
        <li>Đến quầy và điền phiếu đăng ký.</li>
        <li>Nhận xác nhận từ nhân viên.</li>
      </ol>
    </section>
  </article>
</main>
~~~

Các bước xuất hiện theo thứ tự **điều kiện → quy trình** ngay trong HTML. Trình đọc màn hình, bàn phím, máy tìm kiếm và hệ thống in có một cấu trúc nhất quán để xử lý.

Trong khi đó, nếu bạn đặt nội dung theo thứ tự sai rồi dùng CSS đảo chiều cho “đẹp”:

~~~html
<div class="hai-cot">
  <aside id="ghi-chu">Giải thích thuật ngữ xuất hiện ở bước 3.</aside>
  <main id="quy-trinh">Bước 1. Bước 2. Bước 3.</main>
</div>
~~~

~~~css
.hai-cot {
  display: flex;
}
#quy-trinh {
  order: -1;
}
~~~

Màn hình có thể hiện “Bước 1, Bước 2, Bước 3” trước rồi mới đến ghi chú, nhưng **thứ tự trong DOM vẫn là ghi chú trước quy trình**. CSS `order` và các thủ thuật `grid-template-areas` không phải cách chỉnh thứ tự đọc của công nghệ hỗ trợ. Khi CSS bị tắt hoặc bị thay bởi CSS in, thứ tự tài liệu có thể lộ ra theo cách không mong đợi.

Cách sửa tốt hơn là **đặt nội dung chính trước trong HTML**, rồi dùng CSS để tạo cột nếu cần. Nếu một chú thích giải thích trực tiếp cho bước 3, có thể đặt nó sau bước tương ứng hoặc liên kết đến ghi chú có đánh số, thay vì chuyển nó lên đầu tài liệu.

### 3.2. Tiêu đề và phân cấp để đọc không cần màu sắc

~~~html
<article>
  <h1>Báo cáo hoạt động thư viện</h1>

  <section aria-labelledby="tong-quan">
    <h2 id="tong-quan">Tổng quan</h2>
    <p>Các lượt tham gia được tổng hợp theo tháng.</p>
  </section>

  <section aria-labelledby="so-lieu">
    <h2 id="so-lieu">Số liệu</h2>
    <p>Bảng dưới đây chứa các giá trị chi tiết.</p>
  </section>
</article>
~~~

`h1` và `h2` thể hiện **phân cấp tài liệu**, không phải chỉ là cỡ chữ. Vì thế khi in đen trắng hoặc CSS mất, nội dung vẫn có tên và chia phần. Không dùng những đoạn `<div class="big-bold">` thay cho heading chỉ vì chúng trông tương tự trên màn hình.

Nên giữ các mục trong văn bản in bằng một **chuỗi heading hợp lý**, không nhảy cấp chỉ để thay đổi kích thước hình thức. Trên bản in nhiều trang, tiêu đề nên đi cùng ít nhất một phần nội dung phía sau; CSS hỗ trợ điều này nhưng không bảo đảm tuyệt đối trên mọi trình in.

### 3.3. Chọn nội dung cần giữ, không ẩn hàng loạt

Một quy tắc in như sau dễ gây mất dữ liệu:

~~~css
/* Không nên sao chép khi chưa kiểm tra */
@media print {
  aside,
  nav,
  footer,
  figure {
    display: none;
  }
}
~~~

`aside` có thể là chú thích quan trọng, `footer` có thể chứa nguồn, còn `figure` thường chứa minh họa và `figcaption`. Ẩn tất cả theo **tên thẻ** dễ làm bản in thiếu thông tin. Nếu muốn lược bỏ thao tác trên giấy, hãy dùng **class có ý nghĩa rõ** cho bộ điều khiển thuần tương tác, ví dụ `.print-hide-control`, và kiểm tra phần tử đó không chứa dữ kiện thiết yếu.

~~~css
@media print {
  .print-hide-control {
    display: none !important;
  }
}
~~~

Không thêm class ấy lên nội dung chỉ vì nó chiếm chỗ; bản in có thể cần dữ liệu đó hơn màn hình.

## 4. Chú thích hình ảnh: figure, figcaption và văn bản thay thế

### 4.1. figcaption là chú thích có thật trong tài liệu

~~~html
<figure>
  <img
    src="hinh/phong-doc.jpg"
    alt="Phòng đọc có hai dãy bàn, chừa lối đi ở giữa"
    width="800"
    height="480"
  >
  <figcaption>
    Hình 1. Phòng đọc dành cho các nhóm học tập.
  </figcaption>
</figure>
~~~

`figure` nhóm nội dung được tham chiếu và chú thích; `figcaption` là chữ có thể nhìn thấy trong bố cục bình thường và được in ra nếu không bị CSS ẩn. `alt` cung cấp **nội dung thay thế cho ảnh** khi người đọc không xem được ảnh hoặc dùng công nghệ hỗ trợ. Hai vai trò bổ sung cho nhau:

- `alt` diễn đạt thông tin quan trọng của chính ảnh theo ngữ cảnh.
- `figcaption` ghi nhãn, giải thích, nguồn hoặc bối cảnh chung của figure.
- Chữ trong `figcaption` không tự thay thế được tất cả thông tin cần có trong `alt`.
- Nếu ảnh chứa số liệu, hãy trình bày dữ liệu quan trọng **bằng HTML** để bản in lỗi ảnh vẫn hiểu.

**Không nên đặt chú thích chỉ trong thuộc tính `title` của ảnh**, hoặc chỉ hiển thị khi người dùng hover: bản in giấy không thể rê chuột.

### 4.2. Giữ ảnh và chú thích gần nhau

~~~css
@media print {
  figure {
    break-inside: avoid;
    page-break-inside: avoid; /* Dự phòng cho bộ máy in cũ */
  }

  figcaption {
    font-size: 0.9em;
    line-height: 1.35;
  }

  img {
    display: block;
    max-width: 100%;
    height: auto;
  }
}
~~~

`break-inside: avoid` là **yêu cầu ưu tiên**, không phải bảo đảm tuyệt đối: một figure lớn hơn trang vẫn có thể bị ngắt hoặc tràn. Hãy thiết kế hình đủ nhỏ, có kích thước dự kiến, và kiểm tra **Print Preview**. Không nên gắn `break-inside: avoid` lên một chương dài nhiều trang; trình duyệt có thể tạo khoảng trống lớn hoặc bỏ qua quy tắc.

### 4.3. Biểu đồ phải có dữ liệu đọc được khi mất ảnh

~~~html
<figure>
  <img
    src="hinh/luot-tham-gia.png"
    alt="Số lượt tham gia tăng đều từ tháng 1 đến tháng 3"
    width="720"
    height="360"
  >
  <figcaption>Hình 2. Xu hướng tham gia (số liệu minh họa).</figcaption>
</figure>

<table>
  <caption>Số lượt tham gia tương ứng với biểu đồ</caption>
  <thead>
    <tr>
      <th scope="col">Tháng</th>
      <th scope="col">Lượt tham gia</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Tháng 1</th><td>20</td></tr>
    <tr><th scope="row">Tháng 2</th><td>28</td></tr>
    <tr><th scope="row">Tháng 3</th><td>35</td></tr>
  </tbody>
</table>
~~~

Với hình lỗi 404, nội dung bảng vẫn cho biết giá trị 20, 28, 35 và xu hướng tăng. Khi người đọc in đen trắng, họ không cần đoán đường màu nào tượng trưng cho tháng nào.

**Không tạo hai nguồn số liệu độc lập** rồi cập nhật chúng theo lịch khác nhau. Biểu đồ và bảng nên được dựng từ dữ liệu thống nhất; khi dữ liệu mới có, cùng cập nhật cả hai.

### 4.4. Chú thích cuối trang so với chú thích cuối tài liệu

Một **chú thích/nguồn** cần có vị trí đọc được trên giấy. HTML không có một phần tử chuẩn tự động bố trí mọi chú thích như trong phần mềm xử lý văn bản. Cách bền vững là:

- Đặt **chú thích hình** trong `figcaption` ngay cạnh hình.
- Đặt **ghi chú nguồn, định nghĩa, số liệu tham chiếu** trong một mục “Chú thích và nguồn” ở cuối bài, có số thứ tự rõ ràng.
- Dùng liên kết nội bộ `href="#nguon-1"` và phần tử đích `id="nguon-1"` để điều hướng trên màn hình.
- Khi in, **số [1] và nội dung ghi chú** vẫn là chữ nhìn thấy được. Không phụ thuộc việc in hỗ trợ nhảy trực tiếp tới id.

Đừng dựa hoàn toàn vào tooltip, một cửa sổ bật lên hay phần tử bị `display:none`, vì chúng có thể mất trong bản in.

## 5. Bảng dữ liệu: caption, header và cách ngắt trang

### 5.1. Cấu trúc bảng dùng được trên giấy

~~~html
<table>
  <caption>Bảng 1. Số lượt tham gia theo tháng (dữ liệu minh họa)</caption>
  <thead>
    <tr>
      <th scope="col">Tháng</th>
      <th scope="col">Buổi sáng</th>
      <th scope="col">Buổi chiều</th>
      <th scope="col">Tổng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Tháng 1</th>
      <td>12</td>
      <td>8</td>
      <td>20</td>
    </tr>
    <tr>
      <th scope="row">Tháng 2</th>
      <td>15</td>
      <td>13</td>
      <td>28</td>
    </tr>
    <tr>
      <th scope="row">Tháng 3</th>
      <td>19</td>
      <td>16</td>
      <td>35</td>
    </tr>
  </tbody>
</table>
~~~

Bảng có `caption` để người đọc biết **bảng đo cái gì**, `thead` cho tên cột và `th scope="row"` để xác định nhãn dòng. Nếu bỏ các tiêu đề rồi chỉ tô màu hàng đầu, khi in đen trắng hoặc khi trình đọc màn hình xử lý, các con số trở nên mơ hồ.

Khi bảng có nhiều tầng header hoặc ô gộp phức tạp, có thể cần `id` trên `th` và `headers` trên `td`; chỉ thêm khi thật sự cần vì việc gắn nhầm quan hệ tiêu đề còn gây khó hiểu hơn. Với bảng đơn giản, `scope="col"` và `scope="row"` là lựa chọn rõ ràng.

### 5.2. CSS in cho bảng

~~~css
@media print {
  table {
    width: 100%;
    border-collapse: collapse;
    table-layout: auto;
  }

  th,
  td {
    border: 1px solid #555;
    padding: 0.25rem 0.4rem;
    text-align: left;
    vertical-align: top;
    overflow-wrap: anywhere;
  }

  thead {
    display: table-header-group;
  }

  tfoot {
    display: table-footer-group;
  }

  tr {
    break-inside: avoid;
    page-break-inside: avoid;
  }

  caption {
    caption-side: top;
    text-align: left;
    font-weight: bold;
  }
}
~~~

Các bộ máy in thường có thể **lặp header của bảng trên trang tiếp theo** khi `thead` giữ ngữ nghĩa nhóm hàng tiêu đề, nhất là với `display: table-header-group`. Nhưng **không phải một cam kết đồng nhất giữa mọi trình duyệt và mọi luồng xuất PDF**. Kiểm tra bảng dài trong Print Preview; nếu không lặp tiêu đề, cân nhắc xuất bản theo các bảng con có caption/tên cột rõ ràng hoặc luồng PDF được kiểm soát.

Không làm hỏng cấu trúc bảng bằng cách gán `display:block` cho `thead`, `tbody` và `tr` chỉ để hỗ trợ cuộn ngang trên màn hình mà quên khôi phục ở CSS in.

### 5.3. Tránh cắt dòng mà không tạo trang trắng lớn

`break-inside: avoid` trên `tr` có thể giúp hạn chế việc một dòng bị chẻ làm hai trang. Tuy nhiên:

- Một hàng quá cao vẫn có thể bị chia hoặc tràn.
- Áp dụng `break-inside: avoid` cho **cả bảng hàng chục trang** có thể tạo khoảng trắng lớn hoặc bị bỏ qua.
- Các phần tử có chiều cao cố định (`height: 400px`) thường không phù hợp với dữ liệu dài khi in.
- Bảng quá rộng cần thiết kế lại: rút gọn nhãn, chia dữ liệu hợp lý, cân nhắc khổ ngang cho một loại báo cáo chuyên biệt, hoặc tạo bản tổng hợp. Không chỉ làm chữ nhỏ đến mức không đọc được.

Đích kiểm tra là **các nhãn và số liệu còn đọc được**, không phải buộc mọi bảng nằm trên đúng một trang.

### 5.4. Header dính trên màn hình không đồng nghĩa header lặp khi in

~~~css
@media screen {
  thead th {
    position: sticky;
    top: 0;
  }
}

@media print {
  thead th {
    position: static;
  }
}
~~~

`position: sticky` hữu ích khi cuộn một vùng trên màn hình; nó **không thay thế việc tạo hàng tiêu đề bảng thật**. Nếu chỉ dựng hàng tiêu đề bằng một `div` nằm đè lên bảng để “sticky”, bản in có thể mất quan hệ giữa tên cột và ô dữ liệu. Hãy dùng `thead` và `th` trước, rồi mới tăng cường kiểu dáng.

## 6. Liên kết trong bản in: giữ cả tên đích lẫn đường truy cập

### 6.1. Liên kết nội bộ phải có id thật

~~~html
<p>
  Xem <a href="#bang-so-lieu">Bảng số liệu tham gia</a>
  để đối chiếu kết quả.
</p>

<section id="bang-so-lieu">
  <h2>Số liệu tham gia</h2>
  <p>Các lượt tham gia được thống kê trong bảng bên dưới.</p>
</section>
~~~

Liên kết `#bang-so-lieu` hoạt động trên màn hình vì có đích `id="bang-so-lieu"`. Khi in, chữ “Bảng số liệu tham gia” vẫn có ý nghĩa như một lời tham chiếu đến **tên phần** trong tài liệu. Đừng viết đơn thuần “Bấm vào đây” hoặc “Xem bên dưới” nếu vị trí giấy có thể khác.

**Không lặp `id`** cho nhiều phần tử và không tạo `href="#khong-ton-tai"`; các lỗi này khiến cả đọc trên màn hình lẫn đối chiếu khi in trở nên khó khăn.

### 6.2. URL bên ngoài có thể mất tính nhấp khi in

~~~html
<p>
  Tài liệu tham khảo:
  <a href="https://developer.mozilla.org/en-US/docs/Web/CSS/@media">
    Hướng dẫn về CSS @media trên MDN
  </a>.
</p>
~~~

Trên màn hình, người dùng có thể mở đường dẫn. Trên giấy, văn bản “Hướng dẫn về CSS @media trên MDN” cho biết nguồn nhưng không thể tự đưa người đọc tới URL. Nếu tài liệu in cần truy cập hoặc kiểm chứng nguồn, nên **ghi URL đầy đủ ở một vị trí có thể đọc được**, ví dụ danh sách nguồn ở cuối tài liệu, hoặc thêm URL bằng CSS chỉ dành cho bản in.

### 6.3. Dùng CSS in để bổ sung URL nguồn ngoài

~~~css
@media print {
  a[href^="https://"]::after,
  a[href^="http://"]::after {
    content: " (" attr(href) ")";
    font-size: 0.85em;
    font-weight: normal;
  }

  a[href^="https://"],
  a[href^="http://"] {
    overflow-wrap: anywhere;
    text-decoration: underline;
  }
}
~~~

Với một liên kết có chữ **“Hướng dẫn @media trên MDN”**, bản in có thể hiển thị thêm `(https://developer.mozilla.org/...)` sau chữ. `attr(href)` lấy nguyên văn giá trị thuộc tính `href`; nó không kiểm tra trang có tồn tại, không khôi phục địa chỉ nếu tài liệu đã được chuyển đi và không bảo đảm PDF giữ hyperlink tương tác.

**Các giới hạn cần biết:**

- Chỉ tạo địa chỉ cho liên kết `http://`/`https://` ở ví dụ này; `#id` không nên được in thành chuỗi `(#id)` vô nghĩa trên giấy.
- Với tài liệu nhiều liên kết, thêm tất cả URL inline có thể khiến trang rối và tăng số trang. Thay vào đó, dùng **mục Nguồn tham khảo có đánh số**, nguồn rút gọn hoặc mã định danh ổn định.
- Văn bản được tạo bằng pseudo-element CSS không phải nguồn dữ liệu cốt lõi: nếu CSS không tải, nó biến mất. Với tài liệu cần lưu trữ nghiêm ngặt, **đặt URL thực sự trong HTML** ở phần nguồn tham khảo.
- URL chứa token, tham số xác thực, mã phiên hoặc thông tin riêng tư **không nên in**. Phải thiết kế liên kết công khai và loại bỏ dữ liệu bí mật từ URL trước.
- Nếu nhãn liên kết đã là URL đầy đủ, in thêm cùng URL một lần nữa là lặp. Có thể dùng class để không áp dụng cho những liên kết đó hoặc tự biên tập danh sách nguồn cho phù hợp.

### 6.4. Phân biệt đích liên kết và hành động chỉ dùng JavaScript

~~~html
<!-- Dễ mất chức năng khi script bị tắt -->
<a href="#" onclick="moBangChiTiet()">Xem chi tiết</a>

<!-- Cách đơn giản và bền vững hơn -->
<a href="#bang-chi-tiet">Xem bảng chi tiết</a>

<section id="bang-chi-tiet" aria-labelledby="ten-bang-chi-tiet">
  <h2 id="ten-bang-chi-tiet">Bảng chi tiết</h2>
  <p>Nội dung bảng được xuất bản trong HTML của trang.</p>
</section>
~~~

Liên kết dựa vào `onclick` hoặc `href="javascript:..."` không đưa ra địa chỉ tài liệu đáng tin cậy khi in hoặc khi script không chạy. Nếu thao tác thực sự là **mở/đóng một vùng**, hãy dùng `button` hoặc phần tử HTML gốc như `details`/`summary`, sau đó cung cấp nội dung bằng HTML.

### 6.5. Chú thích/nguồn đánh số cần vừa có href vừa có chữ

~~~html
<p>
  Số liệu được minh họa theo báo cáo tham khảo
  <sup><a href="#nguon-1" aria-label="Xem chú thích 1">[1]</a></sup>.
</p>

<section aria-labelledby="tieu-de-nguon">
  <h2 id="tieu-de-nguon">Chú thích và nguồn tham khảo</h2>
  <ol>
    <li id="nguon-1">
      Báo cáo mẫu của thư viện. Nguồn dữ liệu được tạo chỉ để thực hành.
    </li>
  </ol>
</section>
~~~

Trên giấy, **[1]** đối chiếu với mục số 1 trong danh sách là đủ hiểu mà không cần nhấp. Trên màn hình, `href="#nguon-1"` cho phép tới phần ghi chú. Nếu muốn có đường “quay lại”, có thể thêm `id` tại vị trí trích dẫn và một liên kết ngược, nhưng đừng bắt buộc người đọc giấy phải dựa vào đó.

Đối với tài liệu học thuật, nên ghi rõ tổ chức/tác giả, tên tài liệu, thời điểm, URL công khai và ngày truy cập nếu bối cảnh yêu cầu. Không bịa nguồn hay thời điểm để lấp chỗ trống.

## 7. CSS dành cho bản in: cấu trúc, khổ giấy, ngắt trang

### 7.1. Dùng @media print và @page đúng vai trò

~~~css
@page {
  size: A4;
  margin: 16mm;
}

@media print {
  body {
    max-width: none;
    margin: 0;
    padding: 0;
    color: #111;
    background: #fff;
    font-size: 11pt;
    line-height: 1.4;
  }

  article {
    display: block;
    width: auto;
  }

  h1,
  h2,
  h3 {
    break-after: avoid;
    page-break-after: avoid;
  }

  p,
  li {
    orphans: 2;
    widows: 2;
  }

  .print-hide-control {
    display: none !important;
  }
}
~~~

`@media print` áp dụng quy tắc kiểu dáng cho đầu ra in. `@page` mô tả một số đặc tính của **trang in**, như kích thước và lề. Không nên mặc định trình duyệt sẽ luôn tuân theo `size: A4`: người dùng có thể chọn khổ giấy khác, trình in có giới hạn riêng và khả năng hỗ trợ CSS paged media khác nhau.

Các quy tắc `orphans`, `widows`, `break-after` và `break-inside` là **gợi ý bố cục có mức hỗ trợ tùy môi trường**, cần xác minh bằng bản xem trước chứ không coi là cam kết cố định.

### 7.2. Hạn chế ngắt trang bất hợp lý

~~~css
@media print {
  h2,
  h3 {
    break-after: avoid;
  }

  figure {
    break-inside: avoid;
  }

  .the-thong-tin-ngan {
    break-inside: avoid;
  }

  .chuong-moi {
    break-before: page;
  }
}
~~~

Với bài học ngắn, có thể không cần `break-before: page`. Nếu tự động ép mỗi heading sang trang mới, bản in có thể rất dài và lãng phí giấy. Cũng không nên áp dụng `break-inside: avoid` cho một đoạn khổng lồ dài hơn trang. Hãy dùng điểm ngắt ở **ranh giới nội dung thật**, không ở mọi phần tử.

### 7.3. Cột trên màn hình, một cột khi in

~~~css
@media screen and (min-width: 800px) {
  .bo-cuc {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 16rem;
    gap: 1.5rem;
  }
}

@media print {
  .bo-cuc {
    display: block;
  }
}
~~~

HTML trong `.bo-cuc` nên đặt **nội dung chính trước, ghi chú phụ sau**. Khi in, thứ tự mặc định được giữ rõ ràng. Đừng cố dùng CSS `order`, `float` hoặc `position: absolute` để “chữa” một cấu trúc DOM đã sai.

### 7.4. In màu, nền và thông tin trọng yếu

Một số trình duyệt/printer mặc định không in màu nền và hình nền. Vì vậy:

- Không dùng màu đỏ/xanh là cách duy nhất để phân biệt trạng thái **“Đạt”** và **“Cần xem lại”**; ghi chữ trực tiếp.
- Giữ đường viền bảng và mức tương phản chữ đủ rõ khi in đơn sắc.
- Không dùng `background-image` chứa số liệu hoặc hướng dẫn mà không có văn bản.
- Nếu cần ảnh nền được in, tùy chọn “Print backgrounds” của trình duyệt có thể cần bật; nhưng nội dung quan trọng vẫn phải tồn tại ngoài ảnh nền.
- Có thể thử `print-color-adjust` trong những nhu cầu cụ thể, nhưng thiết lập của người dùng và trình in có thể ưu tiên tiết kiệm mực hoặc bỏ qua đề nghị đó.

## 8. Đọc ngoại tuyến: dữ liệu, đích liên kết và tài nguyên

### 8.1. Offline không phải chỉ là mở được khung HTML

Một trang mở qua `file://` có thể đọc được văn bản nhưng **không** tải được stylesheet CDN, ảnh HTTP hoặc API. Một trang truy cập khi mất mạng từ một URL HTTPS có thể hoàn toàn không tải lại nếu trình duyệt chưa có nội dung được lưu cục bộ.

Phân biệt:

| Trường hợp | Điều có thể hoạt động | Giới hạn thường gặp |
| --- | --- | --- |
| Mở một tệp `index.html` tự chứa bằng `file://` | HTML, CSS nội tuyến, các liên kết `#id` trong tệp. | URL `/thu-muc/...` trỏ về gốc hệ thống tệp, không phải gốc website; các tệp đi kèm phải có thật. |
| HTML có CSS/ảnh tương đối đóng gói cạnh tệp | Có thể hoạt động nếu các đường dẫn và tệp cùng được sao chép. | Đổi thư mục hoặc thiếu tài nguyên làm hỏng trải nghiệm. |
| Trang HTTPS mất mạng, không có cơ chế offline | Có thể còn bản đang mở trong bộ nhớ của tab. | Điều hướng, tải lại hoặc API có thể thất bại. |
| Trang dùng cache/Service Worker đã được chuẩn bị | Có thể phục vụ một số tài nguyên đã lưu theo chiến lược định nghĩa. | Không phải mọi URL/API tự được cache; Service Worker có yêu cầu ngữ cảnh bảo mật và không hoạt động như cơ chế chung cho tệp `file://`. |
| PDF hoặc bản in giấy | Văn bản, bảng và hình được kết xuất tại thời điểm tạo. | Khả năng nhấp liên kết, tìm kiếm và cập nhật phụ thuộc công cụ xuất; bản in giấy không có tương tác. |

Bài này tập trung vào **HTML bền vững và bản in**. Offline theo kiểu ứng dụng web hoàn chỉnh có thể cần manifest, Service Worker, chiến lược cache và xử lý lỗi riêng; **không thể đạt chỉ bằng một quy tắc `@media print`**.

### 8.2. Tài nguyên quan trọng cần có bản dự phòng

~~~html
<section aria-labelledby="ten-huong-dan">
  <h2 id="ten-huong-dan">Cách tham gia</h2>

  <p>Đến quầy hướng dẫn trước giờ bắt đầu 15 phút.</p>

  <figure>
    <img
      src="images/so-do-phong.jpg"
      alt="Sơ đồ khu vực tiếp nhận ở phía trước phòng đọc"
      width="720"
      height="400"
    >
    <figcaption>Hình minh họa đường đến quầy hướng dẫn.</figcaption>
  </figure>

  <p>
    Nếu không xem được sơ đồ: đi vào cửa chính,
    rẽ phải tại bàn thông tin để đến quầy hướng dẫn.
  </p>
</section>
~~~

Khi ảnh lỗi, hướng dẫn đường đi vẫn còn. Đừng cho rằng văn bản `alt` luôn được vẽ đầy đủ trên giấy khi tệp ảnh hỏng; trình duyệt có thể xử lý khác nhau. Với thông tin quan trọng, cần **văn bản chính riêng**, không chỉ `alt`.

### 8.3. Không giấu nội dung trong các vùng chỉ mở bằng script

Các nút như “Xem toàn bộ số liệu” đôi khi chỉ tạo bảng khi người dùng nhấp và API thành công. Nếu in trang trước khi nhấp, bảng không tồn tại trong DOM nên sẽ không xuất hiện trên giấy.

Các hướng xử lý bền vững hơn:

1. Đặt dữ liệu cốt lõi sẵn trong HTML server-rendered hoặc HTML tĩnh.
2. Nếu có `details`, giữ phần bên trong bằng HTML thật và cân nhắc trải nghiệm in khi phần tử đang đóng; không tin mọi trình in tự mở toàn bộ.
3. Nếu dữ liệu quá dài, cung cấp **trang riêng có URL thật** hoặc tệp tải được để người dùng chọn mở/in toàn bộ.
4. Nếu cần dữ liệu tải động, cho người dùng biết trạng thái tải, lỗi, thời điểm cập nhật và chỉ in khi đã xác nhận đầy đủ; có phương án fallback.

Chỉ đưa bảng vào DOM bằng JavaScript **sau khi nhấn nút In** có thể gây khác biệt theo trình duyệt và thời điểm; không nên coi việc đó là chiến lược nội dung chính.

### 8.4. Liên kết offline không tự trở thành địa chỉ cục bộ

Một liên kết `https://...` cần mạng khi người dùng mở lại, trừ khi đã có cơ chế offline tương ứng. Bản in nên giữ **nhãn và URL gốc công khai** để tham khảo sau khi có mạng. Một liên kết bắt đầu bằng `/tai-lieu` trong tệp `file://` không có cùng ý nghĩa như trên web; với bản HTML tự chứa dùng `#id` cho các phần nội bộ, và chỉ dẫn URL bên ngoài khi thật sự có nguồn công khai.

## 9. Ví dụ hoàn chỉnh: báo cáo HTML tự chứa để đọc, in và lưu PDF

Ví dụ sau mô phỏng **báo cáo hoạt động thư viện**. Nó là một tệp duy nhất, dùng CSS nội tuyến và **không dùng JavaScript, ảnh ngoài, font ngoài hoặc API**. Dữ liệu chỉ để học, không phải báo cáo thực tế. Trong cùng tài liệu có:

- Trật tự đọc hợp lý: tóm tắt → bảng số liệu → diễn giải → chú thích/nguồn.
- Bảng có `caption`, `thead`, `th scope="col"` và `th scope="row"`.
- Một `figure` chứa SVG minh họa nội tuyến và `figcaption`; **số liệu chính vẫn có trong bảng**.
- Chú thích đánh số `[1]` có mục `id="nguon-1"`; đích liên kết nội bộ có thật.
- Nguồn kỹ thuật công khai hiển thị **cả tên lẫn URL bằng HTML**, không cần CSS mới đọc được.
- Quy tắc `@media print` cho ngắt trang, hiển thị bảng và giảm thành phần điều khiển không cần thiết.

Sao chép vào `index.html`, lưu UTF-8, mở cục bộ trong trình duyệt rồi chọn Print Preview.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Báo cáo minh họa có thể đọc ngoại tuyến và in rõ ràng."
    >
    <title>Báo cáo hoạt động thư viện - Bản thực hành</title>
    <style>
      body {
        max-width: 50rem;
        margin: 0 auto;
        padding: 1.25rem;
        font-family: system-ui, sans-serif;
        line-height: 1.5;
      }

      h1, h2 {
        line-height: 1.25;
      }

      table {
        width: 100%;
        border-collapse: collapse;
      }

      th, td {
        border: 1px solid #555;
        padding: 0.4rem;
        text-align: left;
        vertical-align: top;
      }

      th {
        font-weight: 700;
      }

      caption {
        caption-side: top;
        text-align: left;
        font-weight: 700;
        margin-bottom: 0.5rem;
      }

      figure {
        margin: 1.25rem 0;
      }

      svg {
        display: block;
        max-width: 100%;
        height: auto;
      }

      figcaption {
        font-size: 0.93em;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }

      @page {
        size: A4;
        margin: 16mm;
      }

      @media print {
        body {
          max-width: none;
          margin: 0;
          padding: 0;
          color: #111;
          background: #fff;
          font-size: 11pt;
          line-height: 1.4;
        }

        h1, h2 {
          break-after: avoid;
          page-break-after: avoid;
        }

        figure, tr {
          break-inside: avoid;
          page-break-inside: avoid;
        }

        thead {
          display: table-header-group;
        }

        th, td {
          padding: 0.25rem 0.35rem;
          overflow-wrap: anywhere;
        }

        .print-hide-control {
          display: none !important;
        }

        a {
          color: inherit;
          text-decoration: underline;
        }

        .url-nguon {
          overflow-wrap: anywhere;
        }
      }
    </style>
  </head>
  <body>
    <a class="print-hide-control" href="#noi-dung">
      Bỏ qua điều hướng
    </a>

    <header>
      <p><strong>Thư viện học tập</strong></p>
      <nav class="print-hide-control" aria-label="Điều hướng trong trang">
        <ul>
          <li><a href="#tom-tat">Tóm tắt</a></li>
          <li><a href="#so-lieu">Bảng số liệu</a></li>
          <li><a href="#nguon">Chú thích và nguồn</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <article>
        <h1>Báo cáo hoạt động theo tháng</h1>
        <p>
          Dữ liệu minh họa cho ba tháng đầu năm;
          không đại diện cho một thư viện thực tế.
        </p>

        <section id="tom-tat" aria-labelledby="ten-tom-tat">
          <h2 id="ten-tom-tat">1. Tóm tắt</h2>
          <p>
            Số lượt tham gia tăng lần lượt từ 20 lên 28 và 35.
            Xem <a href="#so-lieu">Bảng 1</a> để kiểm tra giá trị.
          </p>
        </section>

        <section id="so-lieu" aria-labelledby="ten-so-lieu">
          <h2 id="ten-so-lieu">2. Số liệu và hình minh họa</h2>

          <table>
            <caption>Bảng 1. Số lượt tham gia (dữ liệu minh họa)</caption>
            <thead>
              <tr>
                <th scope="col">Tháng</th>
                <th scope="col">Buổi sáng</th>
                <th scope="col">Buổi chiều</th>
                <th scope="col">Tổng</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Tháng 1</th>
                <td>12</td><td>8</td><td>20</td>
              </tr>
              <tr>
                <th scope="row">Tháng 2</th>
                <td>15</td><td>13</td><td>28</td>
              </tr>
              <tr>
                <th scope="row">Tháng 3</th>
                <td>19</td><td>16</td><td>35</td>
              </tr>
            </tbody>
          </table>

          <figure>
            <svg
              viewBox="0 0 360 170"
              role="img"
              aria-labelledby="ten-bieu-do mo-ta-bieu-do"
            >
              <title id="ten-bieu-do">
                Biểu đồ cột tổng lượt tham gia
              </title>
              <desc id="mo-ta-bieu-do">
                Tháng 1 có 20 lượt, tháng 2 có 28 lượt,
                tháng 3 có 35 lượt.
              </desc>
              <line
                x1="28" y1="130" x2="340" y2="130"
                stroke="black" stroke-width="2"
              />
              <rect x="60" y="70" width="45" height="60" fill="#888" />
              <rect x="150" y="46" width="45" height="84" fill="#555" />
              <rect x="240" y="25" width="45" height="105" fill="#333" />
              <text x="67" y="63" font-size="14">20</text>
              <text x="157" y="39" font-size="14">28</text>
              <text x="247" y="18" font-size="14">35</text>
              <text x="57" y="151" font-size="13">Tháng 1</text>
              <text x="147" y="151" font-size="13">Tháng 2</text>
              <text x="237" y="151" font-size="13">Tháng 3</text>
            </svg>
            <figcaption>
              Hình 1. Minh họa số lượt tham gia tăng qua ba tháng.
              Số liệu chính nằm trong Bảng 1.
            </figcaption>
          </figure>
        </section>

        <section aria-labelledby="ten-dien-giai">
          <h2 id="ten-dien-giai">3. Diễn giải</h2>
          <p>
            Tháng 3 có tổng lượt tham gia cao nhất trong ba tháng.
            Cách tính tổng từng tháng là cộng lượt buổi sáng
            và lượt buổi chiều
            <sup><a href="#nguon-1" aria-label="Xem chú thích 1">[1]</a></sup>.
          </p>
        </section>

        <section id="nguon" aria-labelledby="ten-nguon">
          <h2 id="ten-nguon">4. Chú thích và nguồn</h2>
          <ol>
            <li id="nguon-1">
              Dữ liệu và phép tính đều được đặt ra cho bài tập,
              không lấy từ nguồn thống kê bên ngoài.
            </li>
          </ol>

          <p>
            Tài liệu kỹ thuật tham khảo về kiểu dáng khi in:
            <a
              href="https://developer.mozilla.org/en-US/docs/Web/CSS/@media"
            >CSS @media trên MDN</a>.
          </p>

          <p class="url-nguon">
            Địa chỉ công khai:
            https://developer.mozilla.org/en-US/docs/Web/CSS/@media
          </p>
        </section>
      </article>
    </main>

    <footer>
      <p>Bản thực hành HTML; dữ liệu không dùng cho quyết định thực tế.</p>
    </footer>
  </body>
</html>
~~~

### 9.1. Cách kiểm chứng ví dụ

1. **Không có JavaScript:** tiêu đề, đoạn văn, bảng và ghi chú đã nằm trong HTML. Tắt scripting không làm mất dữ liệu.
2. **Không cần mạng:** SVG và CSS đều nội tuyến; không có ảnh từ CDN hay API. Liên kết MDN là nguồn ngoài nên **chỉ mở được khi có kết nối**, nhưng nhãn/URL vẫn đọc được trên giấy.
3. **Thứ tự đọc:** trong `article`, các mục đi từ tóm tắt → bảng/hình → diễn giải → nguồn; không dùng `order` hoặc CSS định vị tuyệt đối để đảo mục.
4. **Bảng:** có `caption` và tiêu đề theo hàng/cột. Tổng 12+8=20, 15+13=28, 19+16=35; kiểm tra các số ở bảng trước khi in.
5. **Figure:** biểu đồ có `title`/`desc` cho ngữ nghĩa SVG và `figcaption` cho chú thích hiển thị; số 20, 28, 35 cũng xuất hiện trong bảng.
6. **Chú thích:** ký hiệu [1] liên kết tới phần tử `id="nguon-1"`. Trên giấy, thứ tự đánh số trong danh sách giúp đối chiếu.
7. **Nguồn ngoài:** đường dẫn MDN được viết đầy đủ trong HTML, không phụ thuộc pseudo-element CSS.
8. **Bản in:** menu và skip link chỉ dành cho điều hướng màn hình nên được ẩn bằng class rõ nghĩa. Không ẩn `article`, `table`, `figure`, `figcaption` hoặc `section#nguon`.

**Lưu ý về SVG minh họa:** các cột đã được vẽ với cùng tỉ lệ 3 px cho một lượt tham gia (60, 84 và 105 px), dùng chung đường cơ sở tại y=130. Bảng HTML vẫn là nơi người đọc kiểm chứng các giá trị số chính xác, không cần suy đoán từ chiều cao hiển thị.

### 9.2. Một điều chỉnh nếu bảng có nhiều trang

Với báo cáo có hàng trăm dòng, hãy giữ `thead`, `th scope` và CSS `display: table-header-group`, rồi kiểm tra khả năng lặp header ở Print Preview. Nếu bảng bị cắt ngang trang hoặc header không lặp trên môi trường mục tiêu, có thể chia thành các bảng theo năm/quý và đặt tên bảng/cột lại rõ ràng. Không nên đặt mọi hàng vào một `figure` có `break-inside: avoid`, vì figure dài hơn trang sẽ không thể giữ nguyên một khối.

## 10. Quy trình kiểm thử bản in và ngoại tuyến

### 10.1. Kiểm tra trước khi mở Print Preview

- Kiểm tra tất cả liên kết `href="#id"` có đích `id` tồn tại duy nhất.
- Kiểm tra nội dung bằng cách đọc lần lượt các heading trong HTML, chưa xét màu sắc/cột.
- Kiểm tra `figure` có `figcaption` thích hợp và dữ liệu thiết yếu không nằm duy nhất trong hình.
- Kiểm tra bảng có `caption`, `thead`, `th scope` và nhãn hàng/cột rõ.
- Kiểm tra các chú thích `[1]`, `[2]` đối chiếu đúng với phần chú thích cuối tài liệu.
- Loại thông tin nhạy cảm khỏi URL, mã phiên và phần nội dung sẽ in.

### 10.2. Kiểm tra trong Print Preview

1. Chọn **Print / In** và đặt cỡ giấy dự kiến; xem có margin và font dễ đọc không.
2. Đọc từ đầu đến cuối từng trang: các heading có đi cùng nội dung, có đoạn nào nhảy thứ tự không?
3. Kiểm tra hình và chú thích có bị tách hai trang hay không; nếu lớn, cân nhắc giảm kích thước hoặc điều chỉnh bố cục.
4. Với bảng dài, kiểm tra dòng tiêu đề có được lặp hay ít nhất có cách nhận biết các cột ở trang tiếp theo.
5. Kiểm tra đường viền bảng, trạng thái dạng chữ và độ tương phản ở chế độ đen trắng.
6. Kiểm tra nguồn: người dùng giấy có thể biết tên tài liệu, tổ chức và URL công khai không? Ký hiệu [1] có phần giải nghĩa tương ứng không?
7. Nếu xuất PDF, thử nhấp liên kết và chọn/copy văn bản; **nếu không nhấp được, bản in vẫn phải tự giải thích được**.
8. Thử thay A4 bằng Letter hoặc phóng to/thu nhỏ, vì người dùng có thể in với cấu hình khác.

### 10.3. Kiểm tra khi offline hoặc tài nguyên lỗi

1. Tải trang một lần, lưu đúng HTML và tệp liên quan (nếu có).
2. Tắt mạng hoặc dùng một bản HTML self-contained và mở bằng `file://`.
3. Thử điều hướng `#id` trong cùng tệp; các liên kết đó không cần mạng.
4. Thử cố ý thiếu ảnh/tệp CSS ngoài: nội dung chính, chú thích và hướng dẫn có còn không?
5. Tắt JavaScript và tải lại để kiểm tra dữ liệu không chỉ sinh bởi script.
6. Tắt CSS: thứ tự heading, danh sách, bảng và chú thích có tiếp tục hợp lý không?
7. Với bản PDF đã tạo, mở bằng phần mềm xem PDF khác (nếu có) để nhận ra khác biệt về hyperlink và dàn trang.

**Đừng chỉ thử một bản in duy nhất rồi cho rằng mọi trình duyệt đều có cùng số trang, lề, cách lặp header và khả năng giữ liên kết.**

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong bản in/offline | Cách khắc phục |
| --- | --- | --- |
| Dùng CSS `order` để đặt nội dung chính trước nhưng DOM để ghi chú trước. | Bản đọc/không CSS theo thứ tự khó hiểu. | Sắp HTML theo logic trước, CSS chỉ tạo cột. |
| Chỉ dùng `div` chữ đậm thay heading. | Mất phân cấp khi kiểu dáng biến mất. | Dùng `h1`, `h2`, `h3` đúng vai trò. |
| Ẩn toàn bộ `aside`, `footer`, `figure` trong `@media print`. | Mất chú thích, nguồn, hình hoặc dữ liệu. | Ẩn có chọn lọc điều khiển không thiết yếu. |
| Chú thích chỉ có trong tooltip hover. | Người đọc giấy không thể mở tooltip. | Viết `figcaption` hoặc mục chú thích bằng HTML. |
| Chỉ có hình biểu đồ mà không có số liệu dạng chữ/bảng. | Hình không in được thì không còn dữ liệu. | Thêm bảng hoặc mô tả dữ liệu chính. |
| Bảng dùng các ô `td` cho mọi hàng, thiếu `caption` và `th`. | Người đọc không rõ số liệu thuộc cột nào. | Dùng `caption`, `thead`, `th scope`. |
| Bảng tràn chiều ngang, in chữ bị cắt. | Mất cột dữ liệu. | Điều chỉnh thiết kế cột, xuống dòng, cân nhắc báo cáo khổ ngang. |
| Chỉ có sticky header bằng CSS màn hình. | Sang trang tiếp không còn tên cột. | Dùng header ngữ nghĩa và thử lặp hàng tiêu đề khi in. |
| Gắn `break-inside: avoid` lên toàn bộ nội dung dài. | Trang trắng/khối tràn, quy tắc bị bỏ qua. | Chỉ áp dụng cho hình và khối ngắn. |
| Link “Bấm vào đây” mà không có tên hoặc URL in. | Trên giấy không rõ đích. | Đặt tên link rõ và nguồn/URL khi cần. |
| CSS `attr(href)` in ra URL chứa token xác thực. | Lộ thông tin nhạy cảm trên giấy/PDF. | Không đưa token vào URL; chỉ xuất bản URL công khai. |
| In mọi `#id` thành chuỗi địa chỉ rời rạc. | Ký tự hash không hữu ích trên giấy. | Giữ nhãn tham chiếu như “Bảng 1”, “Chú thích [1]”. |
| Dùng `href="#"` hoặc `onclick` cho đường xem chi tiết. | Không có đích thật lúc offline/in. | Dùng `href="#id"` hoặc trang HTML thực. |
| Nội dung bảng chỉ xuất hiện sau `fetch`. | Offline hoặc in quá sớm không có bảng. | Render dữ liệu thiết yếu trước, có trạng thái/lối thay thế. |
| Bản in lấy nền màu làm tín hiệu duy nhất. | In đen trắng mất phân biệt. | Thêm chữ trạng thái và đường viền. |
| Mở `file://` nhưng dùng `/images/logo.png` như URL gốc website. | Không tìm thấy tài nguyên cục bộ. | Dùng đường dẫn tương đối đúng và đóng gói tệp hoặc nội tuyến. |
| Dựa vào chữ fallback giữa hai thẻ iframe cho lỗi nhúng. | Không phải cơ chế báo 404 đáng tin cậy. | Đặt nguồn thay thế ngoài iframe và giữ nội dung chính. |
| Giả định PDF luôn giữ liên kết nhấp được. | Trình in và phần mềm xuất khác nhau. | Ghi nhãn, nguồn và URL ở dạng chữ có thể đọc. |

## 12. Bài tập thực hành

### Bài A — Sửa thứ tự đọc bị đảo bởi CSS

Giả sử trang có:

~~~html
<div class="khung">
  <aside>Ghi chú: bước 3 yêu cầu giấy xác nhận.</aside>
  <main>
    <h1>Đăng ký</h1>
    <ol>
      <li>Điền thông tin.</li>
      <li>Đến quầy.</li>
      <li>Nhận giấy xác nhận.</li>
    </ol>
  </main>
</div>
~~~

~~~css
.khung { display: flex; }
main { order: -1; }
~~~

Hãy:

1. Giải thích vì sao trật tự hiển thị trên màn hình không chứng minh thứ tự đọc hợp lý.
2. Viết lại HTML để nội dung chính đứng trước, ghi chú sau bước liên quan hoặc làm chú thích có liên kết.
3. Nếu vẫn muốn hai cột trên màn hình, thiết kế CSS sao cho khi in thứ tự nội dung không đảo.
4. Kiểm tra trang khi tắt CSS.

### Bài B — Sửa bảng thiếu chú thích và header

~~~html
<table>
  <tr><td>Tháng</td><td>Sáng</td><td>Chiều</td><td>Tổng</td></tr>
  <tr><td>Tháng 1</td><td>12</td><td>8</td><td>20</td></tr>
  <tr><td>Tháng 2</td><td>15</td><td>13</td><td>28</td></tr>
  <tr><td>Tháng 3</td><td>19</td><td>16</td><td>35</td></tr>
</table>
~~~

Yêu cầu:

1. Thêm `caption` ghi rõ đây là dữ liệu minh họa về lượt tham gia.
2. Chia `thead` và `tbody`, dùng `th scope="col"` cho tiêu đề cột và `th scope="row"` cho tên tháng.
3. Đưa ra một số quy tắc `@media print` để bảng có đường viền, xuống dòng khi cần và hạn chế cắt hàng.
4. Giải thích vì sao `thead` giúp nhóm tiêu đề nhưng chưa chắc bảo đảm mọi trình duyệt sẽ lặp header trên mỗi trang.

### Bài C — Giữ chú thích và đích liên kết khi in

Một bài viết có các câu:

- “Theo báo cáo [1], số lượt tăng.”
- “Xem Bảng 1 để kiểm tra.”
- “Tài liệu CSS xem tại đây.”

Hãy:

1. Tạo `sup` chứa liên kết tới một ghi chú `id="nguon-1"`.
2. Tạo heading hoặc bảng có `id="bang-1"` và một liên kết tới `#bang-1` với tên “Bảng 1”.
3. Viết một liên kết công khai tới trang tài liệu CSS @media trên MDN, đồng thời đặt URL đầy đủ trong phần nguồn để bản in giấy có thể ghi lại.
4. Giải thích vì sao không nên thay chữ “Bảng 1” bằng “Bấm vào đây”, hoặc chỉ đặt URL trong tooltip.

### Bài D — Kiểm thử HTML hoàn chỉnh ở mục 9

1. Mở `index.html` ở chế độ offline, xác nhận dữ liệu bảng, hình SVG, chú thích [1] và liên kết nội bộ đều có.
2. Tắt JavaScript: số liệu nào biến mất?
3. Tắt CSS: thứ tự các mục có còn là tóm tắt → số liệu → diễn giải → nguồn không?
4. Mở Print Preview: hình có nằm gần `figcaption`, header bảng có đúng tên cột và URL MDN có in dưới dạng chữ không?
5. Lưu thành PDF: thử tìm chữ “Tháng 3”, xem liên kết còn nhấp được không; dù không nhấp, địa chỉ nguồn có đọc được không?
6. Nếu bạn thay dữ liệu bảng thành 100 dòng, cần kiểm tra thêm những vấn đề nào?
7. Đề xuất một thay đổi nếu người dùng in trên khổ Letter thay vì A4.

### Bài E — Chọn phương án xuất bản một báo cáo nhiều trang

Một báo cáo chứa:

- 5 trang mô tả quy trình, cần giữ trình tự bước.
- 2 biểu đồ có số liệu quan trọng.
- 1 bảng 120 hàng và 6 cột.
- 12 nguồn có liên kết bên ngoài.
- Một menu bên trái và nút “Tải dữ liệu mới” bằng JavaScript.

Hãy đề xuất:

1. Cách tổ chức HTML để thứ tự đọc không đổi khi CSS chuyển từ hai cột sang một cột.
2. Cách cung cấp dữ liệu của biểu đồ nếu hình không tải.
3. Cách tổ chức bảng dài và kiểm tra hàng tiêu đề qua các trang.
4. Cách giúp 12 nguồn vẫn tra cứu được trên giấy mà không kéo dài mọi dòng bằng URL.
5. Những thành phần có thể ẩn khi in và những thành phần phải giữ.
6. Cách xử lý khi in trước khi API tải dữ liệu mới hoặc khi đang offline.

### Gợi ý tự đối chiếu

**Bài A:** HTML nên đặt `main` với tiêu đề/quy trình trước `aside`, hoặc đặt ghi chú sau bước 3. CSS `grid`/`flex` chỉ tạo bố cục; khi in dùng một cột mà không đảo DOM. Bản không CSS vẫn đọc đúng trình tự.

**Bài B — Một cấu trúc:**

~~~html
<table>
  <caption>Bảng 1. Lượt tham gia theo tháng (dữ liệu minh họa)</caption>
  <thead>
    <tr>
      <th scope="col">Tháng</th>
      <th scope="col">Sáng</th>
      <th scope="col">Chiều</th>
      <th scope="col">Tổng</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Tháng 1</th><td>12</td><td>8</td><td>20</td></tr>
    <tr><th scope="row">Tháng 2</th><td>15</td><td>13</td><td>28</td></tr>
    <tr><th scope="row">Tháng 3</th><td>19</td><td>16</td><td>35</td></tr>
  </tbody>
</table>
~~~

Có thể dùng `@media print` với `thead { display: table-header-group; }`, `tr { break-inside: avoid; }` và border trên `th`/`td`. Các quy tắc này phụ thuộc bộ máy in nên phải kiểm tra.

**Bài C — Một cấu trúc:**

~~~html
<p>
  Theo báo cáo
  <sup><a href="#nguon-1" aria-label="Xem nguồn 1">[1]</a></sup>,
  số lượt tăng. Xem <a href="#bang-1">Bảng 1</a> để kiểm tra.
</p>

<section id="bang-1" aria-labelledby="ten-bang-1">
  <h2 id="ten-bang-1">Bảng 1. Số liệu tham gia</h2>
  <p>Giá trị mẫu là 20, 28 và 35.</p>
</section>

<section aria-labelledby="ten-nguon">
  <h2 id="ten-nguon">Nguồn</h2>
  <ol>
    <li id="nguon-1">Báo cáo minh họa, không phải dữ liệu thực.</li>
  </ol>
  <p>
    Tài liệu CSS:
    <a href="https://developer.mozilla.org/en-US/docs/Web/CSS/@media">
      Hướng dẫn @media trên MDN
    </a>.
  </p>
  <p>URL: https://developer.mozilla.org/en-US/docs/Web/CSS/@media</p>
</section>
~~~

Nội dung ghi chú và URL đều nằm trong HTML, không chỉ được tạo bởi CSS. Liên kết nội bộ dùng những `id` đã tồn tại.

**Bài D:** Ví dụ không có JavaScript nên tắt nó không làm mất số liệu; tắt CSS vẫn có cấu trúc HTML theo thứ tự. SVG là inline, bảng có header và `caption`, chú thích [1] dẫn đến nguồn đánh số. Print Preview cần kiểm tra hình và caption gần nhau, URL nguồn hiện như chữ. Bảng 100 hàng phải thử ngắt trang, lặp header, độ rộng cột và độ dễ đọc. Trên Letter, kiểm tra lại lề và bố cục, không mặc định A4 luôn được áp dụng.

**Bài E:** Quy trình theo đúng thứ tự trong DOM, không xáo trộn bằng `order`; biểu đồ có `figcaption`, mô tả và bảng số liệu; bảng 120 hàng dùng `thead`, `th scope`, các nhóm hàng nếu cần, thử in nhiều trang. Nguồn dùng số [1]–[12] dẫn tới phần tài liệu tham khảo có URL công khai, tránh tạo 12 URL rất dài inline giữa đoạn. Có thể ẩn menu/bộ lọc thuần tương tác nhưng giữ nguồn, bảng, chú thích và nội dung. Dữ liệu đã công bố nên ở HTML hoặc trong bản báo cáo tĩnh; nếu cần cập nhật bằng API, phải báo rõ trạng thái và không in dữ liệu chưa hoàn chỉnh như thể là báo cáo cuối.

## 13. Danh sách tự kiểm tra trước khi xuất bản

- [ ] Nội dung theo thứ tự đọc có nghĩa ngay trong HTML/DOM, không dựa vào CSS `order` hoặc định vị tuyệt đối.
- [ ] `h1`–`h3`, `main`, `article`, `section` và danh sách được dùng đúng chức năng.
- [ ] Hình có văn bản thay thế thích hợp; `figcaption` luôn có thể đọc được khi in.
- [ ] Dữ liệu quan trọng trong biểu đồ có mô tả hoặc bảng HTML để đọc khi ảnh lỗi.
- [ ] Bảng có `caption`, `thead`, `th scope` cho các quan hệ dữ liệu đơn giản.
- [ ] Bảng dài được thử trên nhiều trang và kiểm tra việc lặp hàng tiêu đề theo trình duyệt mục tiêu.
- [ ] CSS in không ẩn ghi chú, figure, footer nguồn hoặc phần nội dung chính.
- [ ] Ngắt trang không làm tách tiêu đề khỏi nội dung hoặc tách hình khỏi caption nếu có thể tránh.
- [ ] Liên kết `#id` trỏ tới đích có thật, tên liên kết diễn tả phần được tham chiếu.
- [ ] Nguồn ngoài có tên rõ và URL công khai ở dạng chữ trên bản in giấy khi cần.
- [ ] Không để lộ token, tham số riêng hoặc dữ liệu nhạy cảm qua URL được in.
- [ ] Khi JavaScript, CSS, ảnh hoặc API lỗi, nội dung thiết yếu vẫn còn trong HTML.
- [ ] Bản offline đã được kiểm tra theo môi trường thực tế; không nhầm `file://` với website có router.
- [ ] Tôi đã thử Print Preview, lưu PDF và kiểm tra ít nhất một trường hợp bảng/hình qua ranh giới trang.

**Ghi nhớ:** một bản in tốt **không đánh đổi ngữ nghĩa để lấy bố cục**. Giữ thứ tự đọc từ HTML, ghi chú bằng chữ thật, thiết lập tiêu đề bảng và gắn đích liên kết có thể nhận diện trên giấy. Sau đó dùng CSS in để hỗ trợ chia trang, lề và cách trình bày, đồng thời kiểm thử khi mất mạng hoặc tài nguyên tải lỗi.
