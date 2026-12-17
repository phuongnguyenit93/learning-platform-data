# Chọn phần tử theo ý nghĩa thay vì hình thức mặc định

Trong mô-đun **WEB_HTML**, mục tiêu là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận: có cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện phù hợp; trình duyệt vẫn phân tích tài liệu, tạo DOM và cung cấp nội dung quan trọng ngay cả khi CSS, JavaScript hoặc tài nguyên khác tải chậm hay gặp lỗi. Ở chương **Ngữ nghĩa trang**, kỹ năng nền tảng là **chọn phần tử HTML dựa vào vai trò thực sự của nội dung và thao tác**, thay vì dựa vào vẻ ngoài do trình duyệt mặc định vẽ ra.

Ví dụ, dòng chữ “Gửi đơn hàng” có thể trông giống một liên kết màu xanh hoặc một nút có viền. Nhưng nếu nhấn vào nó để **gửi biểu mẫu**, phần tử đúng về ý nghĩa thường là `<button type="submit">`, bất kể nhà thiết kế muốn nó trông như thế nào. Ngược lại, nếu nhấn để **đi đến một trang khác**, phần tử phù hợp là `<a href="...">`. Sự khác biệt này ảnh hưởng tới bàn phím, trình đọc màn hình, ngữ cảnh thao tác, hành vi của trình duyệt và khả năng sử dụng khi JavaScript bị lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ngữ nghĩa của phần tử**, **kiểu hiển thị mặc định** và **cách trình bày bằng CSS**.
2. Chọn phần tử cho tiêu đề, đoạn văn, danh sách, điều hướng, nội dung độc lập, nội dung phụ, liên kết, nút, biểu mẫu và dữ liệu dạng bảng.
3. Sử dụng `header`, `nav`, `main`, `article`, `section`, `aside`, `footer` có chủ đích, tránh lạm dụng landmark hoặc vùng không có ý nghĩa.
4. Nhận diện các trường hợp nên dùng `div` hoặc `span` vì không có phần tử ngữ nghĩa chuyên biệt thích hợp.
5. Sửa cấu trúc HTML chỉ dùng `div`/`span` thành tài liệu rõ ý nghĩa mà vẫn giữ được thiết kế bằng CSS.
6. Kiểm tra ngữ nghĩa qua DOM, trình đọc màn hình, thao tác bàn phím, HTML validator và chế độ không có CSS/JavaScript.

## 2. Ngữ nghĩa HTML là gì?

**Ngữ nghĩa** (*semantics*) là thông tin về **loại nội dung hoặc vai trò thao tác** mà phần tử HTML biểu thị. Khi đọc:

```html
<h1>Hướng dẫn đổi trả hàng</h1>
<p>Bạn có thể yêu cầu đổi trả trong thời hạn áp dụng.</p>
<a href="/dieu-kien-doi-tra">Xem điều kiện đổi trả</a>
```

trình duyệt không chỉ thấy ba vùng có chữ. Mã đánh dấu truyền đạt rằng đây là **tiêu đề cấp cao**, **đoạn văn** và **siêu liên kết có đích**. Thông tin này có thể được dùng để xây dựng cây DOM, hỗ trợ điều hướng bằng bàn phím, trình đọc màn hình, chế độ đọc, công cụ tìm kiếm và những cách trình bày khác.

So sánh với:

```html
<div class="big-bold">Hướng dẫn đổi trả hàng</div>
<div>Bạn có thể yêu cầu đổi trả trong thời hạn áp dụng.</div>
<span class="blue-underlined" onclick="openDetails()">Xem điều kiện đổi trả</span>
```

Đoạn thứ hai có thể được CSS làm cho **trông gần giống** đoạn đầu. Nhưng `div` không tự mang cấp tiêu đề, `span` không tự trở thành liên kết có đích, và `onclick` không cung cấp toàn bộ hành vi bàn phím, mở tab mới hoặc sao chép địa chỉ của liên kết HTML. Nếu JavaScript không chạy, dòng `span` có thể trở thành chữ không thực hiện được thao tác gì.

### Phân biệt bốn lớp của một trang

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Nội dung** | Người dùng cần đọc hoặc làm gì? | Đọc chính sách, tìm đơn hàng, gửi yêu cầu. |
| **Ngữ nghĩa HTML** | Nội dung và thao tác thuộc loại nào? | `h1`, `p`, `nav`, `a`, `button`, `form`, `table`. |
| **Trình bày CSS** | Thành phần cần trông như thế nào? | Màu sắc, khoảng cách, bố cục lưới, kích thước chữ. |
| **Hành vi bổ sung** | Có cần tương tác hoặc tăng cường bằng JavaScript? | Kiểm tra tức thời, cập nhật kết quả mà không tải lại trang. |

Các lớp liên quan nhưng không thay thế nhau. **Phần tử HTML có ý nghĩa trước**, sau đó CSS có thể thay đổi giao diện và JavaScript có thể nâng cấp trải nghiệm. Một tiêu đề `<h2>` vẫn là tiêu đề cấp hai dù CSS khiến nó nhỏ hơn đoạn văn bên dưới.

## 3. Đừng chọn thẻ theo kiểu hiển thị mặc định

Trình duyệt có stylesheet mặc định (*user-agent stylesheet*). Vì vậy, `h1` thường to và đậm; `p` thường có khoảng cách trên/dưới; `a` thường có gạch dưới; `button` thường giống một nút bấm. Đây là **cách hiển thị khởi đầu**, không phải định nghĩa phần tử.

Ví dụ:

```html
<h2 class="compact-title">Thông tin giao hàng</h2>
<p class="notice">Đơn hàng của bạn đã được tiếp nhận.</p>
<a class="button-like" href="/don-hang">Xem đơn hàng</a>
```

```css
.compact-title { font-size: 1rem; margin-block: 0.5rem; }
.notice { font-weight: 700; }
.button-like {
  display: inline-block;
  padding: 0.6rem 1rem;
  border: 1px solid currentColor;
  border-radius: 0.4rem;
}
```

Trong ví dụ này:

- `h2` vẫn diễn đạt **vị trí của tiêu đề trong cấu trúc tài liệu**, dù kích thước chữ bằng văn bản thường.
- `p` vẫn là **đoạn văn**, dù chữ được in đậm.
- `a` vẫn là **liên kết dẫn sang tài nguyên khác**, dù trông như nút.

Ngược lại, `font-size: 2rem` không biến `div` thành `h1`. Thuộc tính CSS `display: block` không biến `span` thành một phần tử có ngữ nghĩa vùng nội dung. **Hình thức không quyết định loại phần tử.**

Một số kiểu CSS như `display: contents` có thể ảnh hưởng tới cách phần tử được biểu diễn trong cây trợ năng ở một số tổ hợp trình duyệt/công nghệ hỗ trợ. Vì vậy không nên giả định mọi cách thay đổi `display` đều hoàn toàn vô hại; kiểm thử ngữ nghĩa và thao tác sau khi áp CSS phức tạp.

## 4. Quy trình chọn phần tử theo ý nghĩa

Khi gặp một thành phần giao diện, có thể tự hỏi theo thứ tự:

1. **Đây là nội dung hay thao tác?** Nếu là thao tác, nó **đi đến đích mới** hay **thực hiện hành động trong ngữ cảnh hiện tại**?
2. **Nó đóng vai trò gì trong tài liệu?** Tiêu đề, đoạn, danh sách, trích dẫn, dữ liệu bảng, nhãn trường nhập, bài viết độc lập hay điều hướng?
3. **Có phần tử HTML chuyên biệt thể hiện vai trò đó không?** Ưu tiên phần tử tích hợp sẵn thay vì tự mô phỏng bằng `div`, `span` và sự kiện.
4. **Phần tử có điều kiện sử dụng hoặc quy tắc lồng nhau nào?** Ví dụ `li` thuộc danh sách; `button` không nên chứa phần tử tương tác khác; `label` cần gắn với điều khiển phù hợp.
5. **Nếu bỏ CSS và JavaScript, người dùng còn đọc và làm được việc chính không?** Nếu câu trả lời là không, hãy xem lại đường đi cơ bản của HTML.

Một bảng quyết định nhanh:

| Ý định thật | Ưu tiên | Tránh chọn chỉ vì trông giống |
| --- | --- | --- |
| Tiêu đề của trang hoặc mục | `h1`…`h6` theo cấp bậc nội dung | `div`/`span` được tô đậm, tăng cỡ chữ. |
| Một đoạn văn | `p` | Nhiều `br` để chia đoạn. |
| Danh sách các mục | `ul` hoặc `ol` + `li` | Các dòng `div` chỉ có dấu `•` làm trang trí. |
| Điều hướng đến trang/đích khác | `a` có `href` | `button` chỉ để đổi URL; `span` có `onclick`. |
| Thực hiện hành động, gửi form | `button` | `a href="#"` giả nút hoặc `div` có sự kiện click. |
| Nhập dữ liệu có nhãn | `label` + `input`/`select`/`textarea` | `span` làm nhãn mà không liên kết với trường. |
| Dữ liệu có quan hệ hàng–cột | `table`, `caption`, `th`, `td` | `div` tạo lưới chỉ bằng CSS, mất quan hệ tiêu đề dữ liệu. |
| Cụm nội dung độc lập có thể tách ra | `article` | Dùng `article` cho mọi hộp trang trí. |
| Một mục nội dung có chủ đề và tiêu đề | `section` | Dùng `section` như vỏ bọc không có chủ đề riêng. |
| Chỉ cần nhóm để tạo layout hoặc gắn CSS/JS | `div` hoặc `span` | Gán bừa `article`/`nav`/`section` chỉ để có tag khác. |

## 5. Chọn cấu trúc lớn cho trang

Các phần tử sau giúp biểu thị **vai trò của vùng nội dung**. Chúng không áp đặt một bố cục cột nhất định; bố cục thuộc về CSS.

| Phần tử | Ý nghĩa | Ví dụ thực tế | Điều cần tránh |
| --- | --- | --- | --- |
| `header` | Nội dung giới thiệu cho trang hoặc vùng chứa. | Logo, tiêu đề, công cụ liên quan đến đầu trang/bài viết. | Cho rằng `header` bắt buộc phải ở trên cùng màn hình hoặc luôn là landmark toàn trang. |
| `nav` | Vùng chứa **các liên kết điều hướng quan trọng**. | Menu chính, mục lục trong bài. | Bọc mọi cụm liên kết, kể cả một liên kết đơn lẻ phụ trợ, trong `nav`. |
| `main` | Nội dung chính đặc trưng của tài liệu hiện tại. | Danh sách đơn hàng và phần tương tác chính. | Đặt nhiều `main` hiển thị cùng lúc hoặc đặt `main` bên trong `article`/`header`/`footer`/`nav`/`aside`. |
| `article` | Nội dung tương đối độc lập, có thể phân phối hoặc tái sử dụng như một đơn vị. | Bài blog, một bài đăng, bài đánh giá. | Dùng cho mọi card chỉ vì có khung và bóng đổ. |
| `section` | Phân chia nội dung theo chủ đề, thường có tiêu đề. | “Phương thức thanh toán” trong một trang hướng dẫn. | Dùng thay `div` chỉ nhằm tạo vùng CSS. |
| `aside` | Nội dung bổ sung, liên quan gián tiếp tới vùng gần nó. | Bảng chú giải, bài đọc thêm, sidebar liên quan. | Dùng cho bất kỳ cột bên phải nào dù nó chứa nội dung chính. |
| `footer` | Nội dung kết thúc, thông tin bổ sung của trang hoặc vùng. | Bản quyền, tác giả, liên kết chính sách. | Giả định `footer` chỉ được xuất hiện một lần trên cả trang. |

### Phạm vi thay đổi ý nghĩa của `header` và `footer`

Một `header` ngay trong `body` thường liên quan đến giới thiệu toàn trang. Nhưng `header` nằm trong `article` có thể chỉ giới thiệu **bài viết đó**. Tương tự, `footer` của một `article` có thể chứa tác giả và ngày cập nhật; `footer` cuối trang có thể chứa thông tin liên hệ và điều khoản. Nhiều trình đọc màn hình phân biệt landmark toàn trang với các `header`/`footer` nằm trong vùng nội dung con; không nên gán nhãn landmark cho mọi vùng một cách máy móc.

### `section` không tự động làm nội dung dễ đọc hơn

`section` được dùng khi nội dung có **một chủ đề riêng trong cấu trúc tài liệu**; thường đi kèm một heading. Nếu một `section` có tên truy cập (ví dụ lấy từ heading bằng `aria-labelledby`), nó có thể được trình bày như một landmark `region` trong cây trợ năng. Điều đó hữu ích khi vùng đủ quan trọng để người dùng tìm đến nhanh; nếu mọi hộp đều được đặt tên như một `region`, danh sách landmark sẽ rất ồn.

```html
<section aria-labelledby="payment-title">
  <h2 id="payment-title">Phương thức thanh toán</h2>
  <p>Chọn một trong các cách thanh toán được hỗ trợ.</p>
</section>
```

Với một vỏ bọc chỉ để áp dụng Grid hoặc Flexbox, `div` phù hợp hơn:

```html
<div class="two-column-layout">
  <main>...</main>
  <aside>...</aside>
</div>
```

### Nhiều vùng điều hướng cần tên phân biệt

Một trang có thể có `nav` cho menu chính và `nav` cho mục lục bài. Khi có nhiều vùng điều hướng, nên đặt **tên ngắn, phân biệt được** bằng `aria-label` hoặc `aria-labelledby`:

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/tro-giup">Trợ giúp</a>
</nav>

<nav aria-label="Mục lục bài viết">
  <a href="#quy-trinh">Quy trình</a>
  <a href="#cau-hoi">Câu hỏi thường gặp</a>
</nav>
```

**Không cần** gắn `role="navigation"` cho `nav` hay `role="main"` cho `main`: phần tử đã có ý nghĩa tương ứng. Dùng ngữ nghĩa gốc trước khi bổ sung ARIA (*Accessible Rich Internet Applications*).

## 6. Tiêu đề, đoạn văn, danh sách và nhấn mạnh

### 6.1. Heading biểu thị phân cấp, không biểu thị cỡ chữ

Chọn `h1`…`h6` dựa vào **mối quan hệ giữa các mục**:

```html
<main>
  <h1>Hướng dẫn thanh toán</h1>

  <section aria-labelledby="online-title">
    <h2 id="online-title">Thanh toán trực tuyến</h2>
    <h3>Thanh toán bằng thẻ</h3>
    <p>Kiểm tra thông tin thẻ trước khi xác nhận.</p>
    <h3>Chuyển khoản</h3>
    <p>Ghi mã đơn hàng vào nội dung chuyển khoản.</p>
  </section>

  <section aria-labelledby="cash-title">
    <h2 id="cash-title">Thanh toán khi nhận hàng</h2>
    <p>Thanh toán cho đơn vị vận chuyển theo hướng dẫn.</p>
  </section>
</main>
```

Không chọn `h4` chỉ vì nó có cỡ chữ vừa ý. Đừng nhảy cấp heading vô cớ nếu nội dung thực sự chỉ có một tầng con. HTML không có quy tắc chung bắt buộc đúng **một** `h1` trong mọi trường hợp, nhưng trong hầu hết trang ứng dụng đơn giản, một `h1` mô tả chủ đề chính cùng các `h2`/`h3` theo phân cấp rõ ràng sẽ dễ hiểu và dễ kiểm tra hơn.

### 6.2. Dùng phần tử theo loại thông tin

```html
<h2>Ba bước hoàn tất đơn hàng</h2>
<ol>
  <li>Kiểm tra giỏ hàng.</li>
  <li>Nhập địa chỉ nhận hàng.</li>
  <li>Xác nhận thanh toán.</li>
</ol>

<h2>Bạn cần chuẩn bị</h2>
<ul>
  <li>Mã đơn hàng</li>
  <li>Địa chỉ email</li>
</ul>

<p>Đơn hàng <strong>cần được xác nhận trước 17:00</strong>.</p>
<p>Nếu cần sửa địa chỉ, hãy <em>liên hệ trước khi đơn được gửi đi</em>.</p>
```

- `ol` biểu thị danh sách có thứ tự có ý nghĩa; `ul` biểu thị các mục thuộc cùng một nhóm nhưng thứ tự không phải điều cần diễn đạt. `li` là từng mục.
- `strong` biểu thị **tầm quan trọng hoặc mức độ nghiêm trọng**; `em` biểu thị **sự nhấn giọng** có thể thay đổi ý của câu. Đây là ý nghĩa nội dung, không chỉ là “chữ đậm” và “chữ nghiêng”.
- `b` có thể biểu thị đoạn văn bản cần thu hút chú ý mà không tăng tầm quan trọng, còn `i` có các trường hợp mang giọng điệu hoặc cách gọi khác (ví dụ thuật ngữ, cách gọi khoa học). Dùng phần tử theo ý nghĩa thực thay vì thay mọi `b` bằng `strong` hoặc mọi `i` bằng `em` một cách cơ học.
- `br` thể hiện **ngắt dòng có ý nghĩa**, chẳng hạn địa chỉ hoặc thơ; không dùng nhiều `br` để tạo khoảng cách giữa các đoạn văn.
- `blockquote` dành cho **trích dẫn thành đoạn**; `q` phù hợp với **trích dẫn ngắn trong dòng văn bản**, không phải lựa chọn tạo dấu ngoặc hay thụt lề tùy ý.

## 7. Liên kết và nút: phân biệt điều hướng với hành động

Đây là một trong những quyết định ngữ nghĩa ảnh hưởng trực tiếp nhất đến người dùng.

| Tình huống | HTML phù hợp | Lý do |
| --- | --- | --- |
| Mở trang chi tiết đơn hàng | `<a href="/don-hang/123">Xem chi tiết</a>` | Có đích URL, hỗ trợ điều hướng và mở tab mới. |
| Đi đến phần trợ giúp ở cùng trang | `<a href="#tro-giup">Đến trợ giúp</a>` | Liên kết phân mảnh có đích trong tài liệu. |
| Gửi biểu mẫu | `<button type="submit">Gửi yêu cầu</button>` | Kích hoạt hành vi gửi form gốc của trình duyệt. |
| Đóng thông báo do ứng dụng đang hiển thị | `<button type="button">Đóng</button>` + hành vi xử lý | Là hành động tại chỗ, không có đích điều hướng. |
| Hủy nhập một biểu mẫu bằng cách trở lại danh sách | `<a href="/yeu-cau">Quay lại danh sách</a>` | Người dùng chuyển đến URL khác. |

### Hai cách làm sai thường thấy

```html
<!-- Không phù hợp: liên kết không có đích thật, phụ thuộc script. -->
<a href="#" onclick="submitOrder()">Đặt hàng</a>

<!-- Không phù hợp: tự mô phỏng nút bằng vùng chung chung. -->
<div class="button" onclick="submitOrder()">Đặt hàng</div>
```

Một `div` có `onclick` **không tự lấy nét bằng Tab**, không tự hỗ trợ phím Enter/Space như nút gốc và không có tên/role tương tác phù hợp. Việc thêm `tabindex="0"` hoặc `role="button"` riêng lẻ vẫn chưa tái tạo đầy đủ hành vi, trạng thái bị vô hiệu hóa và các cơ chế trình duyệt. Nếu có thể chọn nút gốc, hãy dùng nút gốc.

```html
<form action="/don-hang" method="post">
  <label for="order-note">Ghi chú cho đơn hàng</label>
  <textarea id="order-note" name="note"></textarea>
  <button type="submit">Đặt hàng</button>
</form>
```

Trong một biểu mẫu, đặt rõ `type="button"` cho nút chỉ xử lý JavaScript để tránh nó **gửi form ngoài ý muốn**; nút gửi dùng `type="submit"`. Ví dụ trên giả định máy chủ đã triển khai endpoint `/don-hang` và xử lý dữ liệu hợp lệ. HTML cung cấp phương thức gửi, nhưng không tự lưu hay xác thực nghiệp vụ thay máy chủ.

### `details` và `summary` khi cần vùng mở rộng đơn giản

Khi ý định là **mở/đóng một phần nội dung bổ sung**, trình duyệt đã có phần tử tích hợp:

```html
<details>
  <summary>Phí giao hàng được tính như thế nào?</summary>
  <p>Phí được hiển thị trước khi bạn xác nhận đặt hàng.</p>
</details>
```

Người dùng có thể mở nội dung bằng tương tác gốc trong trình duyệt hiện đại mà không cần viết JavaScript. `details` thích hợp cho vùng tiết lộ thông tin; không thay thế mọi mô hình dialog, tab hoặc menu ứng dụng.

## 8. Dữ liệu bảng khác bố cục bảng

Khi cần **trình bày dữ liệu có quan hệ giữa hàng và cột**, `table` truyền tải mối quan hệ đó tốt hơn nhiều `div` được sắp thành lưới:

```html
<table>
  <caption>Đơn hàng gần đây</caption>
  <thead>
    <tr>
      <th scope="col">Mã đơn</th>
      <th scope="col">Ngày</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">DH-1024</th>
      <td><time datetime="2026-12-16">16/12/2026</time></td>
      <td>Đã xác nhận</td>
    </tr>
    <tr>
      <th scope="row">DH-1025</th>
      <td><time datetime="2026-12-16">16/12/2026</time></td>
      <td>Đang xử lý</td>
    </tr>
  </tbody>
</table>
```

- `caption` cho bảng một tên mô tả.
- `th scope="col"` là tiêu đề cột; `th scope="row"` là tiêu đề hàng.
- `td` là ô dữ liệu; `thead` và `tbody` nhóm các hàng phù hợp.
- `time datetime="2026-12-16"` biểu diễn một ngày theo dạng máy đọc được, còn người dùng thấy `16/12/2026`.

Đối với **bố cục** gồm thanh bên và nội dung chính, hãy dùng CSS Grid/Flexbox cùng các phần tử phù hợp; không dùng `table` chỉ để chia hai cột trang. Ngược lại, nếu dữ liệu **thật sự là bảng**, đừng thay bằng các hộp `div` chỉ để dựng giao diện trên màn hình lớn. Trình đọc màn hình và thao tác bàn phím có thể tận dụng cấu trúc hàng–cột của bảng HTML.

## 9. `figure`, hình ảnh và nội dung đa phương tiện

Một hình ảnh có thể là minh họa trong bài, ảnh trang trí, sơ đồ có thông tin hoặc một phần của biểu đồ dữ liệu. Chọn cấu trúc theo **mục đích của nội dung**:

```html
<figure>
  <img
    src="/images/so-do-giao-hang.png"
    width="640"
    height="360"
    alt="Sơ đồ: kho hàng gửi kiện cho đơn vị vận chuyển rồi tới khách hàng">
  <figcaption>Hình 1. Các bước giao hàng.</figcaption>
</figure>
```

`figure` nhóm nội dung có thể được nhắc tới như một đơn vị; `figcaption` cung cấp chú thích liên quan. Không cần bọc **mọi ảnh** bằng `figure`. `alt` cần truyền đạt thông tin cần thiết khi ảnh không hiện hoặc người dùng không nhìn thấy ảnh; ảnh thuần trang trí thường có `alt=""`. Chú thích và `alt` có thể bổ trợ nhau nhưng không cần lặp lại y nguyên.

Với âm thanh/video, phần tử có ngữ nghĩa và điều khiển gốc cũng giúp giảm phụ thuộc JavaScript:

```html
<video controls width="640" poster="/images/huong-dan.jpg">
  <source src="/media/huong-dan.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/huong-dan.vi.vtt"
    srclang="vi"
    label="Tiếng Việt">
  <p>Không phát được video. <a href="/media/huong-dan.mp4">Tải video</a>.</p>
</video>
```

Nội dung thay thế bên trong `video` dành cho môi trường không hỗ trợ phần tử; nó **không nhất thiết** tự xuất hiện khi định dạng/tệp video tải lỗi trong một trình duyệt có hỗ trợ. Khi nội dung quan trọng, nên cung cấp liên kết hoặc bản chép lời **ngoài phần tử video** để người dùng vẫn tiếp cận thông tin. Mục tiêu là giữ được thông tin và tác vụ ngay cả khi một tài nguyên không tải, không phải tạo giao diện giống hệt trong mọi tình huống.

## 10. `div` và `span` vẫn là lựa chọn đúng khi chỉ cần nhóm

Không phải mọi thành phần đều phải dùng phần tử chuyên biệt. `div` là phần tử nhóm **dạng khối** không mang ý nghĩa nội dung riêng; `span` là phần tử nhóm **trong dòng** tương tự. Cả hai hữu ích khi cần hook cho CSS, JavaScript hoặc nhóm dữ liệu mà không có phần tử HTML thích hợp hơn.

```html
<div class="product-grid">
  <article class="product-card">
    <h2><a href="/san-pham/123">Bình nước 500 ml</a></h2>
    <p>Giá: <span class="price">120.000 đ</span></p>
  </article>
  <article class="product-card">
    <h2><a href="/san-pham/124">Túi giữ nhiệt</a></h2>
    <p>Giá: <span class="price">180.000 đ</span></p>
  </article>
</div>
```

Ở ví dụ này, `product-grid` chỉ nhóm để bố trí sản phẩm; `div` phù hợp. Mỗi mô tả sản phẩm có thể được xem là một đơn vị độc lập nên dùng `article` là một lựa chọn hợp lý **nếu** chúng thực sự là các mục có thể đứng riêng hoặc tái sử dụng. `span.price` dùng để tạo kiểu cho phần giá, không có một ý nghĩa tương tác giả tạo.

**Không dùng `section` để thay mọi `div`**. `section` mô tả phần tài liệu có chủ đề; còn `div` mô tả nhóm chung. Đưa `role` ARIA lên `div` chỉ để “có ngữ nghĩa” khi đã có phần tử HTML đúng vai trò sẽ làm việc bảo trì và kiểm thử khó hơn.

## 11. Ví dụ hoàn chỉnh: trang đơn hàng có ngữ nghĩa

Trang sau mô tả tình huống thực tế. Nội dung, liên kết, bảng và biểu mẫu đều có thể được trình duyệt xử lý trực tiếp từ HTML. CSS có thể thay đổi bố cục mà không đổi ý nghĩa. Mã ví dụ dùng `example.com` chỉ để minh họa; các đường dẫn tương đối giả định ứng dụng có các route tương ứng.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Quản lý đơn hàng</title>
  </head>
  <body>
    <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung chính</a>

    <header>
      <p><a href="/">Cửa hàng Mẫu</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/san-pham">Sản phẩm</a></li>
          <li><a href="/don-hang" aria-current="page">Đơn hàng</a></li>
          <li><a href="/tro-giup">Trợ giúp</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Đơn hàng của bạn</h1>
      <p>Theo dõi trạng thái và tìm đơn hàng cần hỗ trợ.</p>

      <section aria-labelledby="recent-title">
        <h2 id="recent-title">Đơn hàng gần đây</h2>
        <table>
          <caption>Hai đơn hàng mới nhất</caption>
          <thead>
            <tr>
              <th scope="col">Mã đơn</th>
              <th scope="col">Trạng thái</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row"><a href="/don-hang/1024">DH-1024</a></th>
              <td>Đang giao</td>
            </tr>
            <tr>
              <th scope="row"><a href="/don-hang/1025">DH-1025</a></th>
              <td>Chờ xác nhận</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section aria-labelledby="find-title">
        <h2 id="find-title">Tìm đơn hàng</h2>
        <form action="/tim-don-hang" method="get">
          <label for="order-id">Mã đơn hàng</label>
          <input id="order-id" name="ma" type="search" required>
          <button type="submit">Tìm kiếm</button>
        </form>
      </section>

      <aside aria-labelledby="help-title">
        <h2 id="help-title">Cần hỗ trợ?</h2>
        <p>Xem hướng dẫn trước khi liên hệ.</p>
        <a href="/tro-giup/giao-hang">Hướng dẫn giao hàng</a>
      </aside>
    </main>

    <footer>
      <p>Thông tin hỗ trợ: <a href="/lien-he">Liên hệ</a></p>
    </footer>
  </body>
</html>
```

### Vì sao các lựa chọn trên phù hợp?

- `header`/`nav` mô tả phần giới thiệu và điều hướng chung; `aria-label` phân biệt menu khi trang có nhiều vùng điều hướng.
- Liên kết “Bỏ qua điều hướng” đưa người dùng bàn phím tới `main`; có thể CSS làm nó chỉ hiển thị khi được focus, nhưng liên kết vẫn hiện và có đích khi CSS lỗi.
- `main` chỉ chứa nội dung chính của trang đơn hàng; `h1` cho biết chủ đề, `h2` đặt tên các mục trong nội dung.
- `table` mô tả đúng dữ liệu hàng–cột; `caption` và `th` giúp hiểu nhãn từng dữ liệu.
- Form có `action`, `method`, `name` và `label` liên kết đúng, vì vậy trình duyệt có thể tạo yêu cầu GET tới `/tim-don-hang?ma=...` ngay cả khi JavaScript không chạy. Máy chủ cần thật sự hỗ trợ route và xử lý đầu vào.
- `aside` là phần hỗ trợ liên quan, không phải danh sách đơn hàng chính. Footer chứa thông tin cuối trang.
- `aria-current="page"` đánh dấu liên kết điều hướng tương ứng trang hiện tại, giúp công nghệ hỗ trợ có ngữ cảnh rõ hơn.

Nếu nhà thiết kế muốn phần trợ giúp nằm ở cột bên phải, hãy dùng CSS Grid/Flexbox, không đổi nó thành `nav` hoặc `main` chỉ vì vị trí hiển thị.

## 12. Những lỗi về cấu trúc và cách trình duyệt phân tích HTML

Việc chọn phần tử đúng còn giúp viết **cấu trúc lồng nhau hợp lệ**. Trình duyệt có thuật toán phân tích HTML và thường cố phục hồi lỗi đánh dấu, nhưng DOM kết quả có thể khác ý tác giả.

### 12.1. Không đặt phần tử khối tùy ý vào `p`

```html
<!-- Sai: trình duyệt sẽ đóng <p> trước <div> trong lúc phân tích. -->
<p>Đơn hàng đang xử lý <div class="badge">Chờ</div></p>

<!-- Đúng nếu 'Chờ' thuộc cùng đoạn văn. -->
<p>Đơn hàng đang xử lý <span class="badge">Chờ</span></p>
```

Trong HTML sai, trình duyệt có thể **tự đóng `p`**, làm cây DOM không giống mã nguồn trực quan. Cần xem tab **Elements/Inspector** để kiểm tra cây DOM, không chỉ xem View Source.

### 12.2. Không lồng phần tử tương tác sai chỗ

```html
<!-- Sai: một nút nằm trong liên kết. -->
<a href="/don-hang/1024"><button>Xem đơn hàng</button></a>

<!-- Đúng: điều hướng là liên kết, có thể tạo kiểu giống nút. -->
<a class="button-like" href="/don-hang/1024">Xem đơn hàng</a>
```

Nhiều phần tử tương tác lồng nhau tạo trạng thái bàn phím/focus khó dự đoán và vi phạm các quy tắc nội dung của HTML. Một phần tử có ý nghĩa đúng thường đã đủ cho một thao tác.

### 12.3. Không đặt tiêu đề chỉ để lấy CSS

```html
<!-- Sai về ý định: giá tiền không phải tiêu đề mục trong tài liệu. -->
<h3 class="red-big">120.000 đ</h3>

<!-- Đúng: giá là dữ liệu trong mô tả sản phẩm. -->
<p class="red-big">Giá: <data value="120000">120.000 đ</data></p>
```

`data` liên kết nội dung hiển thị với một giá trị có thể được máy xử lý khi phù hợp, còn `h3` biểu thị tiêu đề. Ví dụ này không nói rằng **mọi giá** đều phải bọc `data`; trọng tâm là không tạo một heading giả chỉ vì mong muốn chữ to.

## 13. Cách kiểm tra xem phần tử đã được chọn đúng chưa

| Bước | Cách thử | Điều cần xác nhận |
| --- | --- | --- |
| **1. Đọc HTML không có CSS** | Tắt stylesheet, hoặc xem tài liệu dưới dạng đơn giản. | Nội dung, tiêu đề, danh sách, liên kết và form vẫn có ý nghĩa, đúng thứ tự. |
| **2. Xem DOM thực tế** | Dùng DevTools → Elements/Inspector. | Cây DOM không bị sửa bất ngờ do lồng thẻ sai; tiêu đề/mục được đặt nơi mong muốn. |
| **3. Dùng bàn phím** | Tab/Shift+Tab qua liên kết, nút và form; Enter/Space khi phù hợp. | Liên kết mở đích, nút thực hiện hành động, thứ tự focus có thể theo dõi. |
| **4. Kiểm tra cây trợ năng** | Dùng Accessibility panel hoặc trình đọc màn hình nếu có. | Heading, landmark, tên liên kết/nút, nhãn input và tiêu đề bảng có thể hiểu được. |
| **5. Kiểm tra HTML hợp lệ** | Dùng [Nu HTML Checker](https://validator.w3.org/nu/). | Phát hiện các lỗi cấu trúc, thuộc tính hoặc cách lồng phần tử sai. |
| **6. Thử JavaScript lỗi hoặc tải chậm** | Tắt JavaScript, chặn script trong Network. | Liên kết và form chính còn dùng được; thông tin quan trọng không phụ thuộc một sự kiện click duy nhất. |

**Giới hạn cần nhớ:** Validator giúp phát hiện nhiều vấn đề về cú pháp/cấu trúc, nhưng không thể xác nhận một đoạn văn *thật sự* là một bài viết độc lập hay một nút có nhãn dễ hiểu. Tương tự, việc có đủ `main`, `nav`, `h1` **không tự động bảo đảm** toàn bộ trang đạt yêu cầu tiếp cận. Người phát triển vẫn phải đánh giá nội dung, tên truy cập, thứ tự focus, tương phản và các tác vụ thực tế.

### Kiểm thử ngắn với trang đơn hàng

1. Bấm Tab từ đầu trang: liên kết bỏ qua điều hướng phải có thể nhận focus và dẫn tới nội dung chính.
2. Mở trang `/don-hang/1024` qua liên kết mã đơn; thử mở trong tab mới theo cách trình duyệt hỗ trợ.
3. Tại biểu mẫu, dùng bàn phím nhập mã rồi gửi bằng nút; kiểm tra máy chủ nhận `ma` qua query string và trả phản hồi dễ hiểu.
4. Khi không có JavaScript, xác minh vẫn đọc được bảng, nhãn cột và liên kết trợ giúp.
5. Với công nghệ hỗ trợ, thử di chuyển bằng danh sách heading và landmark; xác minh không có hàng loạt vùng `region` không cần thiết.

## 14. Bài thực hành: sửa giao diện chỉ dùng `div`

**Bối cảnh:** Một trang trợ giúp đang dùng cấu trúc sau:

```html
<div class="title">Đổi trả sản phẩm</div>
<div class="big-text">Quy trình đổi trả</div>
<div>1. Kiểm tra điều kiện</div>
<div>2. Gửi yêu cầu</div>
<div class="blue" onclick="location.href='/dieu-kien'">Xem điều kiện</div>
<div class="green" onclick="sendRequest()">Gửi yêu cầu</div>
```

**Yêu cầu thực hiện:**

1. Chuyển tiêu đề trang thành heading cấp chính; mục quy trình thành heading cấp dưới.
2. Dùng phần tử danh sách diễn đạt đúng **hai bước theo thứ tự**.
3. Thay vùng điều hướng thành liên kết có `href="/dieu-kien"` thực sự.
4. Giải thích vì sao “Gửi yêu cầu” nên là nút thực hiện hành động; nếu bài toán yêu cầu gửi dữ liệu tới máy chủ, hãy viết một form với `action`, `method`, trường có `name` và nút submit phù hợp.
5. Dùng CSS để giữ giao diện giống thiết kế nếu cần; thử tắt CSS và JavaScript; kiểm tra DOM, bàn phím và HTML validator.

**Một cách tự đối chiếu về cấu trúc:**

```html
<main>
  <h1>Đổi trả sản phẩm</h1>
  <section aria-labelledby="steps-title">
    <h2 id="steps-title">Quy trình đổi trả</h2>
    <ol>
      <li>Kiểm tra điều kiện.</li>
      <li>Gửi yêu cầu.</li>
    </ol>
  </section>

  <p><a href="/dieu-kien">Xem điều kiện đổi trả</a></p>

  <form action="/yeu-cau-doi-tra" method="post">
    <label for="ma-don">Mã đơn hàng</label>
    <input id="ma-don" name="ma-don" required>
    <button type="submit">Gửi yêu cầu</button>
  </form>
</main>
```

Ví dụ tự đối chiếu giả định máy chủ đã có route `/yeu-cau-doi-tra`, có kiểm tra và phản hồi cho dữ liệu `ma-don`; bài học về ngữ nghĩa HTML không tự triển khai logic nghiệp vụ hay biện pháp bảo vệ biểu mẫu. Điểm quyết định là **người dùng nhận được đúng loại thông tin và thao tác ngay trong HTML**. CSS có thể làm liên kết trông như nút và điều chỉnh bố cục nhưng không nên thay đổi loại phần tử chỉ để đạt được hình thức.

## 15. Những ngộ nhận cần tránh

**“Dùng phần tử nào cũng được nếu CSS giống nhau.”** Phần tử khác nhau truyền đạt ý nghĩa khác nhau và có hành vi trình duyệt khác nhau. CSS không tự tạo heading, siêu liên kết hoặc hành vi của nút.

**“Càng nhiều `section`, `article` và `nav` càng chuẩn semantic.”** Ngữ nghĩa cần **đúng với nội dung**. Vỏ bọc chỉ để căn lề nên dùng `div`; vùng phụ không nên được nâng thành landmark nếu người dùng không có lý do điều hướng trực tiếp tới đó.

**“Mọi card đều phải là `article`.”** Chỉ chọn `article` khi thành phần là một đơn vị nội dung tương đối độc lập. Một thẻ trang trí, một khối lọc hay phần nhập liệu của form có thể không đáp ứng đặc điểm đó.

**“`strong` chỉ để chữ đậm, `em` chỉ để chữ nghiêng.”** Chúng mang ý nghĩa nhấn mạnh hoặc tầm quan trọng, dù mặc định thường được hiển thị đậm/nghiêng.

**“`div role="button"` giống hoàn toàn với `<button>`.”** Role có thể cung cấp một số thông tin cho công nghệ hỗ trợ, nhưng không mang theo toàn bộ hành vi bàn phím, focus và thao tác gốc của nút.

**“HTML đúng chuẩn thì chắc chắn dễ tiếp cận.”** HTML ngữ nghĩa tạo nền tảng mạnh, nhưng tên điều khiển, nội dung rõ ràng, tương phản, focus và thực tế người dùng vẫn cần được kiểm chứng.

## 16. Tài liệu tra cứu

- [WHATWG HTML Living Standard — HTML elements](https://html.spec.whatwg.org/multipage/): đặc tả quy định vai trò và điều kiện sử dụng phần tử.
- [MDN — HTML elements reference](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements): danh mục phần tử, ví dụ sử dụng và liên kết đến đặc tả.
- [MDN — HTML: a good basis for accessibility](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility/HTML): vai trò của HTML ngữ nghĩa đối với khả năng tiếp cận.
- [WAI — Page structure](https://www.w3.org/WAI/tutorials/page-structure/): cách tổ chức vùng trang, heading và nội dung để người dùng định hướng.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra nhiều lỗi đánh dấu HTML.

## Ghi nhớ

**Chọn phần tử theo điều người dùng đang đọc hoặc làm, không theo hình dáng trình duyệt mặc định.** Dùng `h1`…`h6` cho tiêu đề, `p` cho đoạn văn, danh sách cho các mục có quan hệ, `a href` cho điều hướng, `button` cho hành động, `form` cho nhập/gửi dữ liệu và `table` cho dữ liệu hàng–cột. Dùng `header`, `nav`, `main`, `article`, `section`, `aside`, `footer` khi vùng nội dung mang đúng vai trò; dùng `div`/`span` khi chỉ cần nhóm. Khi HTML đã diễn đạt đúng ý nghĩa, CSS có thể thay đổi hình thức và JavaScript có thể tăng cường trải nghiệm mà không làm mất nền tảng sử dụng của trang.
