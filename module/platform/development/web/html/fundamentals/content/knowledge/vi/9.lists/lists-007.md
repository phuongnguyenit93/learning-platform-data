# Danh sách điều hướng, danh sách kết quả và các mẫu sử dụng

Danh sách xuất hiện ở nhiều nơi trên website: thanh điều hướng có các liên kết, mục lục bài viết, đường dẫn phân cấp (breadcrumb), nhóm thẻ sản phẩm, kết quả tìm kiếm và các trang kết quả được chia nhỏ. Trong HTML, các trường hợp này thường dùng `ul`, `ol` và `li`. Việc chọn đúng danh sách giúp trình duyệt xây dựng DOM rõ ràng, người dùng đọc được số lượng và quan hệ giữa các mục, còn công nghệ hỗ trợ có thể nhận biết đây là một nhóm nội dung.

Bài học thuộc chương **Danh sách** của mô-đun **WEB_HTML**. Chúng ta sẽ thiết kế **danh sách điều hướng**, **danh sách kết quả** và một số **mẫu sử dụng thực tế** theo nguyên tắc HTML đúng ngữ nghĩa, dễ tiếp cận. Nội dung và liên kết quan trọng cần hoạt động từ HTML cơ bản, kể cả khi CSS, ảnh hoặc JavaScript tải chậm hay thất bại.

## 1. Mục tiêu

Sau bài này, bạn có thể:

- Chọn `ul` cho tập hợp không có thứ tự mang ý nghĩa, `ol` cho thứ tự có ý nghĩa và `dl` cho nhóm tên–giá trị.
- Xây dựng thanh điều hướng và breadcrumb có `nav`, danh sách, liên kết và nhãn vùng phù hợp.
- Đánh dấu mục hiện tại bằng `aria-current="page"` và phân biệt liên kết điều hướng với nút thao tác.
- Trình bày danh sách kết quả bằng `li` kết hợp `article`, tiêu đề, mô tả và liên kết có tên rõ ràng.
- Chọn cách đánh số, phân trang, lọc kết quả, trạng thái rỗng mà vẫn giữ cấu trúc có nghĩa.
- Nhận biết lỗi lồng phần tử, dùng `div` thay danh sách, liên kết giả và việc phụ thuộc hoàn toàn vào JavaScript.
- Kiểm tra trang bằng bàn phím, DOM và tình huống không tải tài nguyên bổ sung.

## 2. Nền tảng: ul, ol, li và dl

### 2.1. ul: tập hợp mục không đòi hỏi thứ tự cụ thể

`<ul>` dùng khi các mục tạo thành một tập hợp và **đổi thứ tự không làm thay đổi ý nghĩa chính**:

~~~html
<h2>Chủ đề học tập</h2>
<ul>
  <li>HTML cơ bản</li>
  <li>CSS cơ bản</li>
  <li>JavaScript cơ bản</li>
</ul>
~~~

Trình duyệt thường hiển thị dấu đầu dòng. Dấu đầu dòng là **kiểu trình bày mặc định**, không phải lý do duy nhất để dùng `ul`. Kể cả khi CSS đổi dấu đầu dòng thành kiểu thẻ hay thanh ngang, các phần tử vẫn là danh sách trong HTML.

### 2.2. ol: thứ tự hoặc thứ hạng mang ý nghĩa

`<ol>` phù hợp cho trình tự bước, bảng xếp hạng hoặc kết quả được sắp **theo thứ tự cần bảo toàn**:

~~~html
<h2>Quy trình mượn sách</h2>
<ol>
  <li>Tìm sách trong danh mục.</li>
  <li>Đăng ký mượn tại quầy.</li>
  <li>Nhận sách và kiểm tra ngày trả.</li>
</ol>
~~~

Nếu đổi thứ tự trên thành “nhận sách” trước “tìm sách”, quy trình trở nên sai; vì thế `ol` phù hợp.

Danh sách đánh số tiếp nối qua nhiều trang có thể dùng `start`:

~~~html
<ol start="11">
  <li>Kết quả ở vị trí thứ 11.</li>
  <li>Kết quả ở vị trí thứ 12.</li>
</ol>
~~~

`start` là vị trí bắt đầu của danh sách, không phải tín hiệu rằng một công cụ tìm kiếm thực sự xếp hạng kết quả như vậy. Chỉ dùng khi nguồn dữ liệu có thứ tự được xác định. HTML cũng có `reversed` và thuộc tính `value` trên `li` cho các trường hợp đánh số đặc biệt, nhưng không cần áp dụng cho danh sách thông thường.

### 2.3. li: mỗi mục trong ul hoặc ol

Các mục trực tiếp của `ul` và `ol` là `li` (ngoài một số phần tử hỗ trợ script đặc biệt được cho phép theo mô hình nội dung HTML). Nội dung bên trong mỗi `li` có thể gồm tiêu đề, đoạn văn, liên kết, nút hoặc thậm chí một danh sách con.

~~~html
<ul>
  <li>
    <h3>HTML</h3>
    <p>Học cách mô tả cấu trúc tài liệu.</p>
    <a href="#chi-tiet-html">Xem chi tiết HTML</a>
  </li>
</ul>
~~~

`href="#chi-tiet-html"` chỉ hoạt động nếu trên cùng trang có phần tử `id="chi-tiet-html"`. Đừng để một đích ví dụ chưa tồn tại trong giao diện xuất bản.

**Sai cấu trúc:**

~~~html
<!-- Sai: mục không nằm trong li -->
<ul>
  <a href="/gioi-thieu">Giới thiệu</a>
  <a href="/lien-he">Liên hệ</a>
</ul>

<!-- Sai: div không thay thế li trực tiếp -->
<ul>
  <div><li>Mục A</li></div>
</ul>
~~~

**Đúng cấu trúc:**

~~~html
<ul>
  <li><a href="/gioi-thieu">Giới thiệu</a></li>
  <li><a href="/lien-he">Liên hệ</a></li>
</ul>
~~~

Đường dẫn ở ví dụ cuối là đường dẫn minh họa, chỉ truy cập được khi website có các trang tương ứng.

### 2.4. dl: tên và giá trị, không phải danh sách điều hướng

`<dl>` biểu diễn danh sách các nhóm **tên–giá trị** hoặc **thuật ngữ–mô tả**. Mỗi nhóm có một hoặc nhiều `dt` (tên) và một hoặc nhiều `dd` (mô tả/giá trị).

~~~html
<h2>Thông tin tài liệu</h2>
<dl>
  <dt>Định dạng</dt>
  <dd>HTML</dd>

  <dt>Ngôn ngữ</dt>
  <dd>Tiếng Việt</dd>

  <dt>Chủ đề</dt>
  <dd>Cấu trúc tài liệu web</dd>
</dl>
~~~

Không dùng `dl` chỉ vì muốn hai cột chữ trong CSS. Với tập hợp liên kết, `ul` hoặc `ol` thường phản ánh quan hệ rõ hơn.

| Trường hợp | Phần tử phù hợp | Lý do |
| --- | --- | --- |
| Các mục trên thanh điều hướng | `ul` + `li`, bọc trong `nav` | Một tập liên kết, thường không cần đánh số. |
| Breadcrumb từ trang gốc đến trang hiện tại | `ol` + `li` trong `nav` | Chuỗi phân cấp có thứ tự. |
| Kết quả tìm kiếm đã được xếp theo độ liên quan | `ol` + `li` | Vị trí kết quả có thể mang ý nghĩa thứ hạng. |
| Danh sách thẻ nội dung không có thứ hạng | `ul` + `li` | Tập hợp mục, không phụ thuộc thứ tự. |
| Quy trình gồm nhiều bước | `ol` + `li` | Không nên đảo thứ tự. |
| Thuộc tính tên–giá trị của một tài liệu | `dl` + `dt`/`dd` | Quan hệ giữa nhãn và giá trị. |

## 3. Danh sách điều hướng

### 3.1. Thanh điều hướng chính

Một mẫu phổ biến là đặt tập hợp liên kết trong `nav` và `ul`:

~~~html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-hoc">Bài học</a></li>
    <li><a href="/tai-lieu">Tài liệu</a></li>
  </ul>
</nav>
~~~

`nav` diễn đạt **vùng điều hướng** (navigation landmark), trong khi `ul` diễn đạt mối quan hệ giữa các mục. `aria-label="Điều hướng chính"` đặt tên cho vùng, hữu ích khi trang có nhiều `nav`; với chỉ một vùng điều hướng rõ ràng, không phải lúc nào cũng cần nhãn riêng.

Liên kết phải có địa chỉ đến trang hoặc đích thật. `<a href="/">` hoạt động với URL gốc của website khi chạy trên máy chủ; nếu chỉ mở một tệp độc lập bằng `file://`, các đường dẫn gốc như `/bai-hoc` sẽ không trỏ đến nội dung ví dụ sẵn có.

**Vì sao không dùng các `div` liên tiếp?**

~~~html
<!-- Trông có thể giống điều hướng nếu thêm CSS, nhưng mất quan hệ danh sách -->
<div class="muc"><a href="/">Trang chủ</a></div>
<div class="muc"><a href="/bai-hoc">Bài học</a></div>
~~~

Trình đọc màn hình vẫn có thể tìm các liên kết, nhưng không nhận được cấu trúc danh sách giống mẫu `ul/li`. Nếu đó là một tập hợp mục điều hướng, nên dùng danh sách thật.

### 3.2. Trang hiện tại và aria-current

Khi một trong các liên kết đưa đến trang đang mở, dùng `aria-current="page"` để đánh dấu trang hiện tại:

~~~html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-hoc" aria-current="page">Bài học</a></li>
    <li><a href="/tai-lieu">Tài liệu</a></li>
  </ul>
</nav>
~~~

`aria-current="page"` giúp công nghệ hỗ trợ biết đây là mục tương ứng với trang hiện hành. Nó **không tự in đậm, đổi màu hoặc vô hiệu hóa liên kết**. Nếu muốn có dấu hiệu thị giác, thêm CSS cho `[aria-current="page"]`.

Nếu trang hiện tại không cần là liên kết, có thể hiển thị một `span` và đặt `aria-current="page"` ở đó trong trường hợp thích hợp:

~~~html
<li><span aria-current="page">Bài học</span></li>
~~~

Không đánh dấu hàng loạt mục là trang hiện tại trong cùng một nhóm điều hướng. Với phân trang hoặc bước trong quy trình, `aria-current` còn có các giá trị khác như `step`, nhưng lựa chọn phải khớp vai trò thực sự.

### 3.3. Điều hướng lồng nhau

Nếu menu có nhóm mục con, đặt danh sách con **bên trong mục `li` cha**:

~~~html
<nav aria-label="Chuyên mục học">
  <ul>
    <li>
      <a href="/web">Phát triển web</a>
      <ul>
        <li><a href="/web/html">HTML</a></li>
        <li><a href="/web/css">CSS</a></li>
      </ul>
    </li>
    <li><a href="/du-lieu">Dữ liệu</a></li>
  </ul>
</nav>
~~~

Mẫu này diễn đạt cấu trúc phân cấp bằng HTML thuần. Nếu sau này muốn menu con mở/đóng theo thao tác, cần **nút thật** để điều khiển và quản lý đúng trạng thái `aria-expanded` cùng nội dung được hiện/ẩn. Một danh sách lồng nhau bình thường không tự trở thành menu tương tác kiểu ứng dụng và không bắt buộc phải dùng `role="menu"`.

Tránh dùng `role="menu"`/`menuitem` chỉ vì thanh điều hướng trông giống menu. Các vai trò ARIA này mang kỳ vọng thao tác bàn phím riêng, có thể khiến điều hướng khó sử dụng nếu thiếu triển khai cần thiết.

### 3.4. Breadcrumb: đường dẫn phân cấp

Breadcrumb cho biết người dùng đang ở đâu trong cấu trúc website. Thứ tự từ trang cấp cao đến trang hiện tại có ý nghĩa, vì vậy `ol` thường hợp lý:

~~~html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-hoc">Bài học</a></li>
    <li><span aria-current="page">Danh sách HTML</span></li>
  </ol>
</nav>
~~~

Ở mẫu này, trang hiện tại là văn bản nên không sinh liên kết quay về chính nó. Dấu phân cách như `/` hoặc `›` có thể được vẽ bằng CSS thay vì viết lặp vào tên liên kết. Dù CSS không tải, danh sách ba cấp vẫn rõ nhờ thứ tự và văn bản.

Không dùng breadcrumb để tái hiện lịch sử truy cập trước đó; nó mô tả **phân cấp nội dung**, không phải nút Back.

## 4. Danh sách kết quả và các mẫu hiển thị

### 4.1. Kết quả dạng danh sách có thứ hạng

Với kết quả tìm kiếm được sắp theo mức độ liên quan, thứ tự có ý nghĩa. Có thể dùng `ol`, mỗi `li` chứa thông tin của một kết quả:

~~~html
<section aria-labelledby="tieu-de-ket-qua">
  <h2 id="tieu-de-ket-qua">Kết quả tìm kiếm</h2>
  <p>Tìm thấy 3 bài học phù hợp.</p>

  <ol class="danh-sach-ket-qua">
    <li>
      <article>
        <h3><a href="/bai-hoc/html">Giới thiệu HTML</a></h3>
        <p>Cách tạo cấu trúc tài liệu và viết phần tử đúng ngữ nghĩa.</p>
      </article>
    </li>
    <li>
      <article>
        <h3><a href="/bai-hoc/lien-ket">Liên kết trong HTML</a></h3>
        <p>Cách điều hướng giữa tài liệu và tới phần tử có id.</p>
      </article>
    </li>
    <li>
      <article>
        <h3><a href="/bai-hoc/danh-sach">Các loại danh sách HTML</a></h3>
        <p>Cách phân biệt danh sách không thứ tự, có thứ tự và tên–giá trị.</p>
      </article>
    </li>
  </ol>
</section>
~~~

Các `href` ở ví dụ minh họa yêu cầu có những trang tương ứng trên website. Mẫu thể hiện rằng:

- Một **danh sách** chứa các kết quả có quan hệ cùng loại.
- Mỗi mục có **tiêu đề dễ nhận biết** và liên kết riêng, kèm tóm tắt giúp người đọc quyết định có mở hay không.
- Nếu từng kết quả là nội dung có thể đứng riêng, `article` bên trong `li` là lựa chọn hợp lý. Không bắt buộc thêm `article` khi mỗi kết quả chỉ là một dòng đơn giản.
- Số kết quả là **dữ liệu thực tế của truy vấn**; ví dụ giả định có ba kết quả, không nên dùng con số cố định trong sản phẩm.

Nếu thứ tự không biểu thị mức độ quan trọng, ví dụ các tài liệu mới được gom theo danh mục mà không đánh số thứ hạng, `ul` thường phù hợp hơn.

### 4.2. Danh sách thẻ (cards) vẫn là danh sách

Giao diện dạng lưới hai hoặc ba cột không làm các mục mất quan hệ danh sách:

~~~html
<ul class="luoi-tai-lieu">
  <li>
    <article>
      <h3><a href="/tai-lieu/html">Tài liệu HTML</a></h3>
      <p>Học cấu trúc trang và cách dùng phần tử.</p>
    </article>
  </li>
  <li>
    <article>
      <h3><a href="/tai-lieu/css">Tài liệu CSS</a></h3>
      <p>Học trình bày nội dung và bố cục.</p>
    </article>
  </li>
</ul>
~~~

~~~css
.luoi-tai-lieu {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
  gap: 1rem;
}
~~~

Khi CSS không tải, người dùng vẫn có danh sách tuyến tính. Nếu muốn bỏ dấu đầu dòng vì thiết kế thẻ, có thể chỉnh CSS nhưng đừng xóa `ul/li` khỏi HTML. Một số tổ hợp trình duyệt và công nghệ hỗ trợ có thể xử lý danh sách khác đi khi dùng `list-style: none`; nên kiểm thử trải nghiệm trợ năng của giao diện đích.

### 4.3. Danh sách có nhóm và tiêu đề con

Khi kết quả thuộc nhiều loại, đặt tiêu đề cho từng nhóm:

~~~html
<section aria-labelledby="tieu-de-bai-viet">
  <h2 id="tieu-de-bai-viet">Bài viết</h2>
  <ul>
    <li><a href="/noi-dung/ngu-nghia">Ngữ nghĩa HTML</a></li>
    <li><a href="/noi-dung/truy-cap">Khả năng tiếp cận</a></li>
  </ul>
</section>

<section aria-labelledby="tieu-de-cong-cu">
  <h2 id="tieu-de-cong-cu">Công cụ</h2>
  <ul>
    <li><a href="/cong-cu/kiem-tra">Công cụ kiểm tra cấu trúc</a></li>
  </ul>
</section>
~~~

Phần tử `section` dùng khi nhóm thực sự có chủ đề riêng; `h2` đặt tên cho nhóm, còn `ul` biểu diễn các kết quả trong nhóm. Tránh thêm `section` rỗng hoặc lồng nhiều `div` chỉ để định dạng.

### 4.4. Khi không có kết quả

Không nên hiển thị một danh sách rỗng mà không giải thích. Hãy nêu tình trạng và một hướng tiếp tục:

~~~html
<section aria-labelledby="tieu-de-tim-kiem">
  <h2 id="tieu-de-tim-kiem">Kết quả tìm kiếm</h2>
  <p>Không tìm thấy bài học phù hợp với từ khóa “xyz123”.</p>
  <p>Hãy thử từ khóa ngắn hơn hoặc quay lại danh sách bài học.</p>
  <p><a href="/bai-hoc">Xem tất cả bài học</a></p>
</section>
~~~

Thông báo này nên là **nội dung HTML thật**, không phụ thuộc vào ảnh “không có dữ liệu”. Nếu chưa tìm kiếm, hãy phân biệt trạng thái “Chưa thực hiện tìm kiếm” với “Đã tìm nhưng không có kết quả”.

Khi kết quả đang tải, tránh xóa toàn bộ nội dung hữu ích quá sớm. Một thông báo trạng thái nên cho biết trang đang làm gì và cho người dùng biết khi quá trình tải thất bại. Nếu ứng dụng có khả năng hoạt động khi JavaScript tắt, máy chủ nên trả nội dung kết quả hoặc liên kết thay thế phù hợp.

## 5. Phân trang, bộ lọc và cập nhật kết quả

### 5.1. Phân trang cũng là điều hướng

Khi chia một danh sách kết quả thành nhiều trang, dùng `nav` có tên riêng. Có thể dùng `ul` cho các liên kết trang:

~~~html
<nav aria-label="Phân trang kết quả">
  <ul>
    <li><a href="/tim-kiem?q=html&amp;trang=1">Trang trước</a></li>
    <li><a href="/tim-kiem?q=html&amp;trang=1">1</a></li>
    <li><a href="/tim-kiem?q=html&amp;trang=2" aria-current="page">2</a></li>
    <li><a href="/tim-kiem?q=html&amp;trang=3">3</a></li>
    <li><a href="/tim-kiem?q=html&amp;trang=3">Trang sau</a></li>
  </ul>
</nav>
~~~

Đây là URL mẫu. Phản hồi tương ứng cần được máy chủ hoặc hệ thống định tuyến triển khai; `&amp;` là cách viết ký tự `&` hợp lệ trong giá trị thuộc tính HTML.

Khi đang ở trang đầu, không tạo liên kết **Trang trước** dẫn đến trang không tồn tại; khi ở trang cuối, tương tự với **Trang sau**. Có thể bỏ liên kết không khả dụng hoặc hiển thị trạng thái văn bản. Tránh `href="#"` vì thường đưa người dùng về đầu trang mà không thay trang kết quả. Nếu có nhiều bộ phân trang trong trang, nhãn vùng nên phân biệt mục đích của từng bộ.

Nếu kết quả có thứ hạng liên tục qua trang và yêu cầu hiển thị vị trí thực (ví dụ kết quả 11–20), có thể dùng `<ol start="11">` ở trang thứ hai. Nếu không có khái niệm thứ hạng, đừng đánh số chỉ để giống trang tìm kiếm.

### 5.2. Bộ lọc là biểu mẫu

Từ khóa, tiêu chí sắp xếp và bộ lọc là **điều khiển nhập liệu**, vì vậy hãy dùng `form` cùng `label`, `input`, `select` hoặc `fieldset`, không chỉ dùng các `span` giả nút.

~~~html
<form action="/tim-kiem" method="get">
  <div>
    <label for="tu-khoa">Từ khóa</label>
    <input id="tu-khoa" name="q" type="search" value="html">
  </div>

  <div>
    <label for="sap-xep">Sắp xếp theo</label>
    <select id="sap-xep" name="thuTu">
      <option value="lien-quan">Độ liên quan</option>
      <option value="moi-nhat">Mới nhất</option>
    </select>
  </div>

  <button type="submit">Tìm kiếm</button>
</form>
~~~

Mẫu dùng phương thức `GET` vì truy vấn tìm kiếm thường phù hợp với URL có thể sao chép và dùng lại. Đường dẫn `/tim-kiem` chỉ có tác dụng nếu ứng dụng có nơi xử lý và trả kết quả. Trong sản phẩm có backend, cách này cho phép **gửi biểu mẫu bằng HTML** kể cả khi JavaScript tắt. Không tạo biểu mẫu trông có thể dùng nhưng không có đường xử lý nào, trừ khi ghi rõ đây là mẫu thiết kế.

Các lựa chọn checkbox/radio nếu chung một câu hỏi nên nhóm bằng `fieldset`/`legend`. Nếu bộ lọc chỉ hoạt động bằng JavaScript, hãy thiết kế đường dự phòng có ý nghĩa theo yêu cầu của sản phẩm.

### 5.3. Thông báo khi danh sách cập nhật động

Khi JavaScript lọc hoặc tải thêm kết quả, số mục có thể thay đổi mà người dùng công nghệ hỗ trợ không nhận ra. Một mẫu thông báo trạng thái là:

~~~html
<p id="thong-bao-ket-qua" role="status">
  Đang hiển thị 2 kết quả.
</p>
<ul id="danh-sach-ket-qua">
  <li><a href="/bai-hoc/html">Bài học HTML</a></li>
  <li><a href="/bai-hoc/css">Bài học CSS</a></li>
</ul>
~~~

Trong ví dụ này, dòng trạng thái nêu đúng số mục đang hiển thị. Đoạn trên chưa có mã JavaScript cập nhật. Khi triển khai, ứng dụng cần thay đổi **văn bản của vùng `role="status"`** khi tìm kiếm xong, đồng thời cập nhật danh sách và thống kê theo dữ liệu thực, kể cả phân trang. `role="status"` thường được trình đọc màn hình thông báo một cách lịch sự (*polite*), nhưng không đảm bảo cùng hành vi trên mọi tổ hợp thiết bị.

Khi nội dung thay đổi nhiều, giữ focus hợp lý, không tự di chuyển focus khỏi ô tìm kiếm mà không có lý do. Kết quả tìm kiếm cần tiêu đề rõ và liên kết thật để người dùng có thể di chuyển tuần tự bằng Tab.

## 6. Ví dụ trang HTML tự chứa: điều hướng, kết quả và trang chi tiết

Mẫu dưới đây mô phỏng một **thư viện bài học** có ba mục được tuyển chọn. Trang được lưu trong **một tệp `index.html`**; mọi liên kết chính đều trỏ đến `id` có thật ở ngay trong tệp nên có thể kiểm thử khi không có server hoặc mạng. Bộ kết quả được sắp theo thứ tự gợi ý từ 1 đến 3, vì vậy dùng `ol`. Đây là dữ liệu giả định, không phải kết quả từ máy tìm kiếm thật.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Danh sách bài học minh họa về HTML ngữ nghĩa."
    >
    <title>Danh sách bài học HTML - Ví dụ thực hành</title>
    <style>
      body {
        max-width: 70rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }
      .danh-sach-ket-qua {
        display: grid;
        gap: 1rem;
        padding-left: 2rem;
      }
      .danh-sach-ket-qua > li {
        padding: 0.75rem;
        border: 1px solid #999;
        border-radius: 0.25rem;
      }
      [aria-current="page"] {
        font-weight: 700;
        text-decoration-thickness: 0.15em;
      }
      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung-chinh">Bỏ qua điều hướng</a>

    <header id="dau-trang">
      <p><strong>Thư viện học HTML</strong></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="#danh-sach">Bài học</a></li>
          <li><a href="#huong-dan">Hướng dẫn sử dụng</a></li>
        </ul>
      </nav>
    </header>

    <nav aria-label="Đường dẫn phân cấp">
      <ol>
        <li><a href="#dau-trang">Trang đầu</a></li>
        <li><span aria-current="page">Danh sách bài học</span></li>
      </ol>
    </nav>

    <main id="noi-dung-chinh">
      <h1 id="danh-sach">Danh sách bài học được gợi ý</h1>
      <p>Có 3 bài học trong ví dụ. Mỗi kết quả có thể mở ở phần dưới.</p>

      <ol class="danh-sach-ket-qua">
        <li>
          <article>
            <h2><a href="#bai-cau-truc">Cấu trúc tài liệu HTML</a></h2>
            <p>Vai trò của head, body và các vùng nội dung chính.</p>
          </article>
        </li>
        <li>
          <article>
            <h2><a href="#bai-dieu-huong">Liên kết và điều hướng</a></h2>
            <p>Tạo đường đi tới mục và tài liệu người đọc cần.</p>
          </article>
        </li>
        <li>
          <article>
            <h2><a href="#bai-danh-sach">Các loại danh sách HTML</a></h2>
            <p>Chọn danh sách phù hợp với cấu trúc nội dung.</p>
          </article>
        </li>
      </ol>

      <section id="huong-dan">
        <h2>Hướng dẫn sử dụng</h2>
        <p>
          Chọn tên bài học để chuyển đến mô tả bên dưới.
          Dùng Tab để đi qua các liên kết và Enter để mở.
        </p>
      </section>

      <section id="bai-cau-truc">
        <h2>Cấu trúc tài liệu HTML</h2>
        <p>Trang HTML có phần đầu chứa siêu dữ liệu và phần thân chứa nội dung.</p>
      </section>

      <section id="bai-dieu-huong">
        <h2>Liên kết và điều hướng</h2>
        <p>Liên kết nội bộ dùng dấu # và id trùng khớp để đến mục đích.</p>
      </section>

      <section id="bai-danh-sach">
        <h2>Các loại danh sách HTML</h2>
        <p>
          Dùng ul cho tập hợp không thứ tự, ol cho thứ tự có ý nghĩa,
          và dl cho tên đi kèm giá trị.
        </p>
      </section>
    </main>

    <footer>
      <p>Trang ví dụ về danh sách và điều hướng trong HTML.</p>
    </footer>
  </body>
</html>
~~~

Ở trang mẫu, liên kết **Trang đầu** trong breadcrumb trỏ đến `header id="dau-trang"` để mô phỏng việc trở về đầu trang trong một tệp độc lập. Trên website thực tế, mục này thường phải dẫn đến **URL của trang chủ thật**, vì breadcrumb diễn đạt phân cấp các trang, không chỉ vị trí cuộn trong một tài liệu.

### Bài học rút ra từ ví dụ

- `nav` xác định vùng điều hướng; `ul` hoặc `ol` diễn đạt danh sách liên kết và breadcrumb.
- Mục hiện tại có `aria-current="page"`, không chỉ dựa vào màu sắc.
- `ol` diễn đạt **thứ tự gợi ý** của ba kết quả. Nếu thứ tự không quan trọng, đổi thành `ul`.
- Mỗi `li` chứa một `article` có tiêu đề, mô tả và liên kết rõ ràng.
- Tất cả nội dung nằm sẵn trong HTML nên vẫn đọc được khi CSS bị tắt; trang không cần JavaScript.
- CSS chỉ thay đổi bố cục và dấu focus, không thay đổi quan hệ danh sách hoặc thứ tự DOM.

## 7. Những lỗi thường gặp

| Tình huống | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Dựng menu bằng nhiều `div` hoặc `span`. | Mất quan hệ danh sách nếu các mục thật sự cùng một nhóm. | Đặt các liên kết vào `ul`/`li` trong `nav`. |
| Đặt `a` trực tiếp trong `ul`. | Không đúng mô hình nội dung của danh sách. | Bọc từng liên kết trong `li`. |
| Dùng `ol` để tạo con số trang trí, dù thứ tự không quan trọng. | Gợi ra thứ hạng hoặc trình tự không có thật. | Dùng `ul` và xử lý đánh số trang trí trong CSS nếu cần. |
| Lồng `ul` con ngay dưới `ul` cha, không qua `li`. | Quan hệ cha–con của mục không đúng cấu trúc. | Đặt danh sách con bên trong `li` tương ứng. |
| Dùng `aria-current="page"` cho mọi liên kết. | Người dùng không xác định được trang hiện tại. | Chỉ đánh dấu mục tương ứng ở từng nhóm điều hướng. |
| Chỉ làm đậm menu hiện tại bằng CSS. | Công nghệ hỗ trợ có thể không nhận được trạng thái hiện tại. | Dùng `aria-current="page"` và thêm style thị giác. |
| Dùng `href="#"` làm liên kết giả. | Có thể đưa người dùng về đầu trang thay vì tới đích mong muốn. | Dùng URL hoặc `id` thật; chưa có đích thì không tạo liên kết. |
| Dùng `div onclick` như nút lọc. | Thiếu hành vi chuẩn cho bàn phím và ngữ nghĩa nút. | Dùng `button` hoặc điều khiển biểu mẫu. |
| Dùng ảnh thumbnail làm thông tin kết quả duy nhất. | Ảnh không tải thì người đọc không biết nội dung kết quả. | Viết tiêu đề và mô tả bằng HTML; dùng `alt` cho ảnh có ý nghĩa. |
| Kết quả trống mà không có thông báo. | Người dùng không biết truy vấn thất bại hay trang lỗi. | Viết thông báo và hướng tiếp tục bằng văn bản. |
| Cập nhật kết quả bằng JS nhưng số lượng không đổi. | Thông tin thống kê sai và gây hiểu nhầm. | Đồng bộ số kết quả, phân trang và thông báo trạng thái. |
| Dùng CSS đổi thứ tự cột khác xa DOM. | Người dùng bàn phím có thể đọc kết quả theo trình tự khó hiểu. | Giữ DOM theo thứ tự hợp lý trước khi tạo bố cục. |

## 8. Thực hành và tự đối chiếu

### Bài tập A — Chọn đúng loại danh sách

Với mỗi trường hợp, chọn `ul`, `ol` hoặc `dl` và giải thích:

1. Tên và mô tả các thuộc tính của một tài liệu.
2. Danh sách sáu bài học không xếp hạng, mỗi mục có tiêu đề và liên kết.
3. Ba bước thực hiện đăng ký theo thứ tự bắt buộc.
4. Đường dẫn phân cấp “Trang chủ → Học tập → HTML → Danh sách”.
5. Mười kết quả tìm kiếm được xếp theo mức liên quan, hiển thị vị trí 1–10.
6. Ba liên kết “Giới thiệu”, “Tài liệu”, “Liên hệ” trong thanh điều hướng.

### Bài tập B — Sửa cấu trúc điều hướng sai

Mã dưới đây có nhiều vấn đề:

~~~html
<nav>
  <ul>
    <a href="#gioi-thieu">Giới thiệu</a>
    <li><a href="#">Tài liệu</a></li>
    <ul>
      <li><a href="#html">HTML</a></li>
    </ul>
  </ul>
</nav>
~~~

Yêu cầu:

1. Mỗi mục điều hướng phải nằm trong `li` phù hợp.
2. Danh sách con của “Tài liệu” phải nằm bên trong `li` cha.
3. Không dùng `href="#"` làm đích giả.
4. Tạo các `section id="gioi-thieu"` và `section id="html"` có nội dung thực để liên kết hoạt động.
5. Đặt nhãn riêng cho `nav` nếu trang có nhiều vùng điều hướng.

### Bài tập C — Thiết kế danh sách kết quả

Từ ba dữ kiện minh họa:

| Tên bài | Mô tả | Đích liên kết trong trang |
| --- | --- | --- |
| Cấu trúc HTML | Cách dùng các vùng nội dung chính. | `#cau-truc` |
| Liên kết | Cách trỏ đến một trang hoặc mục. | `#lien-ket` |
| Danh sách | Cách nhóm các phần tử theo quan hệ. | `#danh-sach` |

Hãy viết danh sách kết quả bằng `ul` hoặc `ol` theo thứ tự bạn tự quyết định. Mỗi kết quả phải có tiêu đề, mô tả và liên kết có đích thực tế trong tệp HTML. Thêm một đoạn giải thích vì sao bạn chọn `ul` hay `ol`. Nếu kết quả được cập nhật sau khi lọc, bạn sẽ thông báo số lượng như thế nào?

### Bài tập D — Kiểm thử bằng trình duyệt

Mở `index.html` ở mục 6 và thực hiện:

1. Nhấn Tab và Enter lần lượt qua các liên kết điều hướng và kết quả; xác nhận mỗi liên kết tới đúng mục.
2. Dùng Developer Tools → Elements để quan sát quan hệ `nav → ul/ol → li` và `ol → li → article`.
3. Tắt CSS bằng công cụ trình duyệt nếu có; kiểm tra thứ tự đọc và số mục vẫn rõ ràng.
4. Thay `ol class="danh-sach-ket-qua"` thành `ul`, quan sát sự khác biệt về cách đánh dấu và xem lựa chọn nào phù hợp với dữ liệu.
5. Thử thêm mục kết quả thứ tư: cập nhật số lượng trong đoạn mô tả sao cho không mâu thuẫn.

### Gợi ý tự đối chiếu

**Bài A:** (1) `dl` vì tên–mô tả; (2) `ul` vì không xếp hạng; (3) `ol` vì thứ tự bước quan trọng; (4) `ol` trong `nav` vì thứ tự phân cấp; (5) `ol` vì có thứ hạng; (6) `ul` trong `nav` vì là tập hợp liên kết.

**Bài B:** Một cấu trúc hợp lệ:

~~~html
<nav aria-label="Điều hướng nội dung">
  <ul>
    <li><a href="#gioi-thieu">Giới thiệu</a></li>
    <li>
      <span>Tài liệu</span>
      <ul>
        <li><a href="#html">HTML</a></li>
      </ul>
    </li>
  </ul>
</nav>

<section id="gioi-thieu">
  <h2>Giới thiệu</h2>
  <p>Đây là nội dung giới thiệu.</p>
</section>

<section id="html">
  <h2>HTML</h2>
  <p>HTML mô tả cấu trúc của tài liệu web.</p>
</section>
~~~

**Bài C:** Nếu không có xếp hạng, `ul` là lựa chọn đơn giản. Nếu ba bài được gợi ý theo vị trí có chủ đích (1, 2, 3), `ol` hợp lý. Mỗi `href="#..."` phải khớp với một `id` duy nhất, các tiêu đề liên kết rõ ràng, số lượng kết quả hiển thị phải đúng. Với kết quả động, cập nhật một vùng trạng thái `role="status"` sau khi dữ liệu thay đổi.

**Bài D:** Các liên kết phải đi tới đúng nội dung. Khi tắt CSS, cấu trúc HTML vẫn thể hiện thứ tự liệt kê; khi thêm mục thứ tư, đoạn thống kê phải ghi bốn kết quả và không thể giữ con số ba.

## 9. Danh sách tự kiểm tra trước khi hoàn thành

- [ ] Tôi dùng `ul` cho tập hợp không thứ tự, `ol` cho trình tự hoặc thứ hạng thật, và `dl` cho nhóm tên–giá trị.
- [ ] Mọi mục điều hướng hoặc mục kết quả trong `ul`/`ol` đều có `li` hợp lệ.
- [ ] Các `nav` có tên dễ hiểu khi có nhiều nhóm điều hướng; breadcrumb phản ánh đúng phân cấp nội dung.
- [ ] Mục hiện tại được đánh dấu thích hợp bằng `aria-current`, đồng thời có tín hiệu thị giác khi cần.
- [ ] Mỗi kết quả có tên liên kết rõ, mô tả phù hợp và URL hoặc `id` thật.
- [ ] Các mục lồng nhau đúng cấu trúc; không dùng `div` giả danh sách hay `role="menu"` tùy tiện.
- [ ] Bộ lọc dùng biểu mẫu, phân trang dùng liên kết, trạng thái rỗng có nội dung giải thích.
- [ ] Nếu kết quả cập nhật động, số lượng và thông báo trạng thái phản ánh dữ liệu thực.
- [ ] Thứ tự DOM hợp lý và trang vẫn đọc, điều hướng được nếu CSS hoặc JavaScript không tải.

**Ghi nhớ:** Danh sách trong HTML thể hiện **mối quan hệ giữa các mục**, trong khi `nav` cho biết một nhóm liên kết phục vụ **điều hướng**. Một danh sách kết quả tốt còn cần tiêu đề, mô tả, liên kết có ích và trạng thái dễ hiểu. Khi chọn đúng thẻ và giữ nội dung trong HTML cơ bản, trang vẫn hữu dụng trong nhiều điều kiện tải tài nguyên và phương thức truy cập khác nhau.
