# Tên, vai trò, giá trị và trạng thái của phần tử tương tác

Khi nhìn một trang đăng ký khóa HTML, bạn có thể nhận ra ngay ô “Email”, nút “Gửi đăng ký”, checkbox “Nhận tài liệu” và danh sách chọn “Ca học”. Nhưng người dùng trình đọc màn hình hoặc điều khiển trang bằng bàn phím cần một cách khác để biết: **đó là phần tử gì, tên của nó là gì, nó đang chứa giá trị nào và hiện ở trạng thái nào**.

Bốn nhóm thông tin đặc biệt quan trọng trong thiết kế khả năng tiếp cận (*accessibility*) là:

- **Tên truy cập** (*accessible name*): điều khiển được gọi là gì?
- **Vai trò** (*role*): đây là liên kết, nút, ô nhập, checkbox hay điều khiển khác?
- **Giá trị** (*value*): dữ liệu hoặc mức hiện tại của điều khiển là gì, khi vai trò có giá trị?
- **Trạng thái** (*state*): điều khiển có đang được chọn, mở rộng, bị vô hiệu hóa, bắt buộc hoặc không hợp lệ không?

Những thông tin này có thể được trình duyệt chuyển thành dữ liệu trong **cây khả năng tiếp cận** (*accessibility tree*) để công nghệ hỗ trợ sử dụng. Thiết kế đúng giúp người dùng hiểu và thao tác mà không cần suy đoán dựa trên màu sắc, vị trí hay biểu tượng.

Bài thuộc chương **Khả năng tiếp cận** của module **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, có biểu mẫu, liên kết và các thành phần tương tác hoạt động ngay cả khi CSS hoặc JavaScript tải chậm hay gặp lỗi. Nội dung tập trung vào **HTML gốc trước, ARIA khi cần**, với ví dụ có thể thử trong trình duyệt và bài tập tự đối chiếu.

Sau bài học, bạn có thể:

1. Phân biệt tên, vai trò, giá trị, trạng thái và mô tả bổ sung của một điều khiển.
2. Dùng `<label>`, văn bản nút/liên kết và các phương án đặt tên truy cập phù hợp.
3. Nhận biết vai trò và hành vi có sẵn của các phần tử HTML tương tác.
4. Phân biệt các trạng thái `checked`, `disabled`, `required`, `aria-expanded`, `aria-pressed`, `aria-selected` và `aria-invalid`.
5. Đồng bộ các thuộc tính ARIA với hành vi và trạng thái thực khi tạo tương tác bằng JavaScript.
6. Phát hiện lỗi tên truy cập, focus, bàn phím và cách công bố trạng thái bằng kiểm thử thực tế.

## 1. Bốn câu hỏi cần trả lời cho mỗi điều khiển

Xét đoạn HTML:

```html
<label for="nhan-email">
  Nhận tài liệu qua email
</label>
<input
  id="nhan-email"
  name="nhan-email"
  type="checkbox"
  value="yes"
  checked
>
```

Một công nghệ hỗ trợ có thể nhận biết những thông tin tương ứng:

| Thuộc tính truy cập | Trong ví dụ | Nguồn thông tin |
| --- | --- | --- |
| **Tên** | “Nhận tài liệu qua email” | `<label for="nhan-email">`. |
| **Vai trò** | Checkbox / hộp kiểm | `type="checkbox"`. |
| **Giá trị** | Không có một giá trị văn bản chỉnh sửa theo kiểu ô nhập; `value="yes"` là dữ liệu phục vụ biểu mẫu. | Ngữ nghĩa loại input và quy tắc form. |
| **Trạng thái** | Đang được chọn (*checked*). | Thuộc tính/trạng thái `checked`. |

Khi người dùng bỏ chọn checkbox, **trạng thái checked đổi**, nhưng tên và vai trò vẫn như cũ.

Đối với ô nhập văn bản:

```html
<label for="ten-hoc-vien">Họ và tên</label>
<input
  id="ten-hoc-vien"
  name="ho-ten"
  type="text"
  value="An"
>
```

Tên là “Họ và tên”, vai trò là ô nhập văn bản, còn **giá trị hiện tại** là “An” nếu chưa bị thay đổi. Thuộc tính HTML `name="ho-ten"` là tên trường gửi biểu mẫu, **không phải** tên truy cập cho người dùng.

**Điểm cốt lõi:** cùng một thuộc tính HTML có thể phục vụ dữ liệu gửi, cách hiển thị hoặc trạng thái; không nên gọi tất cả những gì thấy trong markup là “tên” hoặc “giá trị truy cập”.

## 2. Từ DOM đến cây khả năng tiếp cận

Trình duyệt phân tích HTML tạo ra **DOM** (*Document Object Model*). Từ DOM, ngữ nghĩa HTML, CSS và các thuộc tính hỗ trợ, trình duyệt xây dựng thông tin để công nghệ hỗ trợ có thể tiếp cận nội dung.

Sơ đồ khái niệm:

```text
HTML được phân tích
         |
         v
DOM + ngữ nghĩa HTML + CSS + thuộc tính ARIA
         |
         v
Thông tin truy cập do trình duyệt tính toán
(tên, vai trò, trạng thái, giá trị, mô tả, quan hệ...)
         |
         v
API khả năng tiếp cận của hệ điều hành
         |
         v
Trình đọc màn hình / phần mềm điều khiển / công nghệ hỗ trợ
```

Cây khả năng tiếp cận **không phải bản sao 1:1 của mọi nút DOM**. Một số phần tử phục vụ bố cục không được biểu diễn thành một đối tượng riêng, còn những điều khiển có ngữ nghĩa tương tác có thể được cung cấp với vai trò và trạng thái cụ thể.

Ví dụ:

```html
<button type="button">Mở hướng dẫn</button>
```

Trình duyệt có thể cung cấp thông tin gần như:

```text
Role: button
Name: Mở hướng dẫn
State: enabled
```

Đây là mô hình minh họa, **không phải bản ghi chính xác của mọi API hay mọi trình đọc màn hình**. Từ ngữ được đọc, thứ tự công bố và các trường metadata khác nhau theo trình duyệt, nền tảng, thiết bị và phần mềm hỗ trợ.

Vì vậy, một lần kiểm tra DOM bằng `querySelector()` **không đủ** để kết luận người dùng trình đọc màn hình thực sự nhận được những gì.

## 3. Tên truy cập khác văn bản nhìn thấy và mô tả

**Tên truy cập** giúp người dùng xác định một điều khiển. Tên thường đến từ:

- Văn bản của `<label>` liên kết với input.
- Nội dung văn bản của `<button>` hoặc `<a href>`.
- Thuộc tính `alt` của ảnh có chức năng, ví dụ ảnh bên trong liên kết.
- `aria-labelledby` hoặc `aria-label` khi ngữ nghĩa và cấu trúc cần cơ chế đặt tên bổ sung.
- Một số nguồn tên khác theo quy tắc tính tên truy cập của nền tảng.

**Mô tả truy cập** (*accessible description*) là thông tin **bổ sung**, không thay thế tên. Nó có thể liên kết bằng `aria-describedby`.

Ví dụ:

```html
<label for="ma-hoc-vien">Mã học viên</label>

<p id="goi-y-ma">
  Nhập đúng sáu chữ số, kể cả các số 0 ở đầu.
</p>

<input
  id="ma-hoc-vien"
  name="ma-hoc-vien"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  aria-describedby="goi-y-ma"
>
```

Phân biệt:

| Thành phần | Ý nghĩa |
| --- | --- |
| `<label>` | Tạo tên truy cập “Mã học viên”. |
| `<p id="goi-y-ma">` | Hiển thị hướng dẫn cho người dùng. |
| `aria-describedby="goi-y-ma"` | Liên kết mô tả với ô nhập cho công nghệ hỗ trợ. |
| `name="ma-hoc-vien"` | Đặt tên trường khi gửi form. |
| `pattern="[0-9]{6}"` | Ràng buộc định dạng theo quy tắc của input. |

**`aria-describedby` không tạo nhãn thay `<label>`.** Nếu chỉ có một lời hướng dẫn và không có tên trường, người dùng vẫn có thể không biết điều khiển đại diện cho dữ liệu gì.

## 4. Đặt tên cho ô nhập bằng `<label>`

Cách phổ biến và dễ bảo trì nhất để đặt tên cho input biểu mẫu là **nhãn HTML hiển thị**.

### Liên kết tường minh bằng `for` và `id`

```html
<label for="email">Email liên hệ</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
>
```

Giá trị `for="email"` phải khớp `id="email"` của điều khiển. `id` cần **duy nhất trong tài liệu** để tránh các tham chiếu nhầm mục tiêu.

### Bọc input trong label

```html
<label>
  Email liên hệ
  <input name="email" type="email" autocomplete="email">
</label>
```

Cả hai cách đều có thể tạo nhãn phù hợp. Việc nhấp vào chữ trong label cũng thường kích hoạt hoặc đưa focus đến điều khiển gắn với nhãn, giúp vùng tương tác dễ dùng hơn.

### Sai lầm: chỉ dùng `placeholder`

```html
<!-- Không nên dùng như cách đặt tên duy nhất -->
<input
  type="email"
  name="email"
  placeholder="Nhập email"
>
```

Văn bản placeholder có thể biến mất khi người dùng nhập và đôi khi có độ tương phản thấp. Mặc dù một số nền tảng có thể dùng placeholder làm nguồn tên dự phòng trong trường hợp nhất định, **đừng dựa vào đó như nhãn**.

Cách sửa:

```html
<label for="email-dang-ky">Email đăng ký</label>
<input
  id="email-dang-ky"
  name="email"
  type="email"
  placeholder="ban@example.org"
>
```

Nhãn trả lời **“trường này là gì?”**; placeholder chỉ nên bổ sung **ví dụ nhập** nếu hữu ích.

## 5. Tên truy cập của nút: văn bản là ưu tiên

Một nút có văn bản rõ ràng thường đã có tên truy cập:

```html
<button type="submit">Gửi đăng ký</button>
<button type="button">Xem hướng dẫn</button>
```

Tên như “Gửi đăng ký” giúp người dùng hiểu hành động, kể cả khi họ di chuyển qua danh sách các nút mà không nhìn toàn bộ trang.

Nên tránh:

```html
<button type="submit">OK</button>
<button type="button">Nhấn</button>
```

Vì “OK” hoặc “Nhấn” thiếu ngữ cảnh. Nếu trang chỉ có một hành động rất rõ ràng, các nhãn ngắn có thể chấp nhận được, nhưng **nên đặt tên thể hiện kết quả dự kiến** khi có nguy cơ mơ hồ.

### Nút chỉ có biểu tượng

Một nút chứa icon SVG không có chữ nhìn thấy vẫn cần tên truy cập:

```html
<button type="button" aria-label="Đóng hộp thoại">
  <svg
    aria-hidden="true"
    width="20"
    height="20"
    viewBox="0 0 20 20"
  >
    <path d="M4 4 L16 16 M16 4 L4 16"
          fill="none"
          stroke="currentColor"
          stroke-width="2"/>
  </svg>
</button>
```

Ở đây:

- `<button>` cung cấp **vai trò nút và hành vi bàn phím chuẩn**.
- `aria-label="Đóng hộp thoại"` tạo tên truy cập cho nút chỉ có biểu tượng.
- `aria-hidden="true"` trên SVG trang trí giúp tránh công bố icon dư thừa trong cách đặt tên.
- Nút vẫn cần cơ chế **đóng hộp thoại thực** nếu dùng trong giao diện thật; tên truy cập không tự thực hiện hành động.

Nếu có thể, hãy dùng **chữ nhìn thấy** như “Đóng” hoặc kết hợp chữ với icon. Người dùng điều khiển bằng giọng nói và người có khó khăn nhận thức cũng hưởng lợi từ tên hành động trùng với nội dung nhìn thấy.

## 6. Tên của liên kết và sự khác biệt với nút

Liên kết và nút có thể trông giống nhau sau khi áp dụng CSS, nhưng có **vai trò khác nhau**.

```html
<a href="/khoa-hoc/html-co-ban">
  Xem khóa HTML cơ bản
</a>

<button type="button">
  Mở bộ lọc trên trang
</button>
```

- `<a href>` có vai trò **liên kết** và thường dùng để **đi tới tài nguyên/vị trí khác**.
- `<button>` có vai trò **nút** và thường dùng để **thực hiện một hành động** trong giao diện.
- Trình duyệt cung cấp cách thao tác bàn phím tương ứng: liên kết thường kích hoạt bằng Enter; nút thường hỗ trợ Enter hoặc Space.
- Liên kết có đích thật thường có các khả năng điều hướng như mở trong tab mới hoặc sao chép địa chỉ liên kết.

Không dùng:

```html
<!-- Không có href: không hoạt động như liên kết điều hướng thông thường -->
<a id="xem-them">Xem thêm</a>

<!-- Trông như liên kết nhưng hành vi là một nút -->
<a href="#" onclick="moHopThoai(); return false;">
  Mở hộp thoại
</a>
```

Nếu thao tác là mở một dialog, dùng `<button>`. Nếu thao tác là đi tới trang giải thích, dùng `<a href>` với URL thật.

### Tên liên kết cần có nghĩa ngoài ngữ cảnh

```html
<!-- Khó hiểu khi chỉ nghe danh sách các liên kết -->
<a href="/huong-dan/bang">Bấm vào đây</a>

<!-- Rõ ràng hơn -->
<a href="/huong-dan/bang">
  Đọc hướng dẫn tạo bảng dữ liệu
</a>
```

Tên truy cập nên mô tả **đích hoặc mục đích**. Nếu một liên kết chứa ảnh, phải cân nhắc `alt` của ảnh để tên liên kết vẫn rõ khi không có văn bản khác.

## 7. `aria-labelledby` và `aria-label` dùng khi nào?

Với HTML gốc, phần lớn trường hợp đã có nguồn tên thích hợp. Khi cấu trúc phức tạp hơn, hai thuộc tính ARIA thường được dùng:

- `aria-labelledby`: tham chiếu đến **một hoặc nhiều phần tử khác** để tính tên truy cập.
- `aria-label`: cung cấp trực tiếp một **chuỗi tên truy cập**.

Ví dụ `aria-labelledby` lấy tên từ một heading đang hiển thị:

```html
<section aria-labelledby="tieu-de-tim-kiem">
  <h2 id="tieu-de-tim-kiem">Tìm bài học HTML</h2>

  <form action="/tim-kiem" method="get" role="search">
    <label for="tu-khoa">Từ khóa</label>
    <input id="tu-khoa" name="q" type="search">
    <button type="submit">Tìm kiếm</button>
  </form>
</section>
```

Ở đây heading đặt tên cho vùng `<section>`; input vẫn có label riêng. Không dùng tên vùng “Tìm bài học HTML” để thay thế tên chính xác của ô nhập “Từ khóa”.

Một ví dụ sử dụng `aria-labelledby` cho điều khiển tùy biến có tên từ văn bản nhìn thấy:

```html
<span id="ten-bo-loc">Bộ lọc khóa học</span>
<button
  type="button"
  aria-labelledby="ten-bo-loc"
>
  <svg aria-hidden="true" viewBox="0 0 20 20"
       width="20" height="20">
    <path d="M2 4 H18 L12 11 V16 L8 18 V11 Z"
          fill="none"
          stroke="currentColor"/>
  </svg>
</button>
```

Nút có tên truy cập lấy từ phần tử mang ID `ten-bo-loc`, dù tên không nằm bên trong nút. Tuy nhiên, nếu có thể đặt **văn bản trực tiếp vào nút**, cách đó thường đơn giản hơn và giúp người dùng nhìn thấy cùng một nhãn.

### Thứ tự ưu tiên tính tên: tránh ghi đè nhãn ngoài ý muốn

Quy tắc tính *accessible name* phụ thuộc vai trò và thuật toán của nền tảng. Trong nhiều tình huống:

- `aria-labelledby` có ưu tiên cao khi cung cấp tên hợp lệ.
- `aria-label` có thể ghi đè tên lấy từ nội dung hoặc label.
- Với input gốc, `<label>` thường là nguồn tên phù hợp khi không có ARIA ghi đè.
- Với nút/liên kết, văn bản nội dung thường có thể tạo tên truy cập.

Ví dụ có nguy cơ làm mất nhãn nhìn thấy:

```html
<button type="button" aria-label="Xóa tài khoản">
  Xóa ghi chú
</button>
```

Người nhìn màn hình thấy “Xóa ghi chú”, nhưng tên truy cập lại là “Xóa tài khoản”. Sự mâu thuẫn này nguy hiểm, đặc biệt khi người dùng điều khiển bằng giọng nói. **Tên truy cập nên chứa văn bản nhãn nhìn thấy và diễn đạt đúng hành động**. Cách tốt nhất là bỏ `aria-label` không cần thiết và giữ:

```html
<button type="button">Xóa ghi chú</button>
```

Không tự thêm `aria-label` lên mọi phần tử. **ARIA không phải phần thưởng cho số lượng thuộc tính**; nó chỉ có ích khi giải quyết một nhu cầu ngữ nghĩa rõ ràng.

## 8. Nhiều ID, tên và mô tả: tránh lẫn lộn

`aria-labelledby` và `aria-describedby` đều dùng **danh sách ID cách nhau bằng khoảng trắng**, nhưng có nhiệm vụ khác nhau.

```html
<span id="ten-nhap">Mã học viên</span>
<span id="bat-buoc">(bắt buộc)</span>
<p id="dinh-dang">Nhập 6 chữ số, có thể có số 0 ở đầu.</p>

<input
  id="ma-nhap"
  name="ma-hoc-vien"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  required
  aria-labelledby="ten-nhap bat-buoc"
  aria-describedby="dinh-dang"
>
```

Trong ví dụ:

- Tên truy cập được tạo từ `ten-nhap` và `bat-buoc` theo quy tắc tính tên.
- Mô tả bổ sung đến từ `dinh-dang`.
- Thuộc tính `required` mới kích hoạt kiểm tra bắt buộc của input, không phải chỉ có từ “bắt buộc”.
- Các ID được phân tách bằng **khoảng trắng**, không phải dấu phẩy hoặc dấu `#`.

Tuy nhiên, với input tiêu chuẩn, viết `<label for="ma-nhap">Mã học viên (bắt buộc)</label>` thường **đơn giản và dễ hiểu hơn** `aria-labelledby`. Ví dụ trên giúp nhận biết cơ chế chứ không khuyến nghị thay label trong mọi biểu mẫu.

Một lỗi cần tránh:

```html
<!-- Sai ý định: aria-describedby không tạo tên trường -->
<input id="ma" aria-describedby="dinh-dang">
```

Nếu không có label hoặc nguồn tên hợp lệ khác, đây vẫn có thể là input thiếu tên truy cập.

## 9. Vai trò (*role*) có sẵn của phần tử HTML

Phần lớn phần tử HTML tương tác chuẩn đã có **vai trò ngữ nghĩa ngầm định**. Trình duyệt ánh xạ các phần tử này sang các vai trò tương ứng trong API khả năng tiếp cận.

| HTML | Vai trò truy cập thường gặp | Hành vi gốc quan trọng |
| --- | --- | --- |
| `<button>` | button | Có thể focus và kích hoạt bằng bàn phím. |
| `<a href="/...">` | link | Điều hướng đến địa chỉ thật. |
| `<input type="text">` | textbox | Nhập, sửa văn bản. |
| `<input type="search">` | searchbox | Nhập truy vấn tìm kiếm. |
| `<input type="checkbox">` | checkbox | Chọn/bỏ chọn độc lập. |
| `<input type="radio">` | radio | Chọn một trong nhóm radio cùng tên. |
| `<select>` chọn một | Thường được công bố như combobox, tùy cấu hình và nền tảng | Chọn giá trị từ danh sách. |
| `<input type="range">` | slider | Điều chỉnh mức trong khoảng. |
| `<textarea>` | textbox nhiều dòng | Nhập văn bản nhiều dòng. |
| `<summary>` bên trong `<details>` | Điều khiển mở rộng/thu gọn, thường mang ngữ nghĩa nút | Mở/đóng phần nội dung liên quan. |

Vai trò chính xác được công bố có thể thay đổi theo **cấu hình thuộc tính và ánh xạ của trình duyệt/hệ điều hành**, nên bảng là định hướng, không phải danh sách kết quả bắt buộc của mọi công cụ kiểm thử.

### Ưu tiên HTML gốc

Ví dụ đúng:

```html
<button type="button">Mở hộp thoại</button>
```

Ví dụ tạo vai trò nhưng thiếu hành vi:

```html
<div role="button" onclick="moHopThoai()">
  Mở hộp thoại
</div>
```

`role="button"` có thể thông báo cho công nghệ hỗ trợ rằng đây là nút, nhưng **không tự khiến `<div>` focus được, kích hoạt bằng Enter/Space hoặc gửi hành vi nút đúng quy tắc**. Bạn sẽ phải tự bổ sung tabindex, xử lý bàn phím, trạng thái và focus.

Nguyên tắc dễ nhớ: **Nếu HTML đã có phần tử thực hiện đúng hành vi, dùng phần tử đó thay vì dựng lại bằng `<div>` và ARIA.**

## 10. Vai trò không tự mang theo hành vi JavaScript

Thêm một vai trò bằng `role` chỉ ảnh hưởng đến **cách đối tượng được diễn giải**, không phải cách trình duyệt thực thi đầy đủ mọi hành vi của loại điều khiển đó.

```html
<!-- Không phải một nút hoàn chỉnh -->
<span role="button">Xem hướng dẫn</span>
```

Dù một trình đọc màn hình có thể công bố “nút”, người dùng bàn phím vẫn không thể giả định Tab sẽ focus hoặc Space sẽ kích hoạt.

Muốn xây một nút tùy biến từ phần tử phi tương tác, phải giải quyết ít nhất:

- `tabindex="0"` khi cần nó tham gia điều hướng Tab.
- Xử lý **Enter và Space** đúng kỳ vọng của nút.
- Ngăn hành vi cuộn trang không mong muốn khi xử lý Space nếu phù hợp.
- Đồng bộ trạng thái như disabled hoặc pressed.
- Hiển thị focus và tên truy cập rõ ràng.
- Kiểm tra hoạt động với bàn phím, cảm ứng và công nghệ hỗ trợ.

Toàn bộ công việc trên thường không cần thiết nếu bạn có thể viết:

```html
<button type="button" id="xem-huong-dan">
  Xem hướng dẫn
</button>
```

Hãy xem `role` như một **công cụ bổ sung ngữ nghĩa**, không phải phép biến một thẻ bất kỳ thành widget hoàn chỉnh.

## 11. Giá trị (*value*) không phải lúc nào cũng là chuỗi `value` trong HTML

Với trường văn bản, giá trị hiện tại thường là nội dung người dùng nhập:

```html
<label for="tu-khoa">Từ khóa</label>
<input id="tu-khoa" name="q" type="search" value="HTML">
```

JavaScript đọc trạng thái hiện tại:

```javascript
const input = document.querySelector("#tu-khoa");

input.value;
// "HTML" nếu người dùng chưa thay đổi.
```

Khi người dùng nhập “HTML form”, `input.value` thay đổi; tên truy cập vẫn là “Từ khóa” và vai trò vẫn là searchbox.

Đối với checkbox:

```html
<label>
  <input type="checkbox" name="nhan-tin" value="yes" checked>
  Nhận bản tin HTML
</label>
```

Ở đây `value="yes"` là **giá trị dữ liệu gửi khi checkbox được chọn**. Thông tin truy cập quan trọng về lựa chọn là **trạng thái checked**, không phải việc đọc “yes” như một giá trị văn bản có thể sửa.

| Loại điều khiển | Thông tin giá trị/trạng thái cần hiểu |
| --- | --- |
| Textbox | Giá trị văn bản đang nhập. |
| Searchbox | Truy vấn hiện tại. |
| Checkbox | Trạng thái được chọn/chưa chọn (có thể có trạng thái pha trộn trong một số ngữ cảnh). |
| Radio | Trạng thái chọn của mỗi radio; cả nhóm cho biết lựa chọn hiện tại. |
| Select | Phương án/giá trị được chọn. |
| Range/slider | Mức hiện tại, thường cùng giá trị nhỏ nhất/lớn nhất. |
| Button thông thường | Có tên và vai trò, thường không có “giá trị đang chỉnh sửa” kiểu textbox. |
| Toggle button | Có trạng thái pressed/not pressed ngoài tên và vai trò. |

Không lấy thuộc tính `value` của mọi phần tử rồi gọi đó là “giá trị mà trình đọc màn hình chắc chắn sẽ thông báo”. Mô hình truy cập của từng vai trò không giống nhau.

## 12. Checkbox: tên, vai trò và trạng thái `checked`

Một checkbox tốt có nhãn gắn đúng:

```html
<label for="nhan-slide">
  Nhận slide bài giảng
</label>

<input
  id="nhan-slide"
  name="tai-lieu"
  type="checkbox"
  value="slide"
>
```

Người dùng có thể nghe thông tin như “Nhận slide bài giảng, checkbox, chưa chọn” tùy trình đọc màn hình. Khi kích hoạt bằng Space, trạng thái đổi sang được chọn.

Trong DOM:

```javascript
const checkbox = document.querySelector("#nhan-slide");

checkbox.checked;
// false nếu chưa được chọn.

checkbox.checked = true;

checkbox.checked;
// true
```

Đối với input checkbox gốc, trình duyệt đã cung cấp vai trò và thông tin checked. **Không cần tự gắn `role="checkbox"` hoặc `aria-checked` theo thói quen** nếu trạng thái native hoạt động đúng.

### Checkbox đang được chọn khác `checked` mặc định

```html
<input id="dong-y" type="checkbox" checked>
```

- Thuộc tính HTML `checked` phản ánh **mặc định ban đầu**.
- Thuộc tính DOM `element.checked` phản ánh **trạng thái hiện tại**.
- `element.defaultChecked` phản ánh mặc định theo thuộc tính HTML.

Nếu người dùng bỏ chọn, `element.checked` có thể là false nhưng `element.defaultChecked` vẫn true. Khi kiểm thử trạng thái truy cập **đang có**, phải xét trạng thái hiện tại.

### Trạng thái pha trộn `indeterminate`

Checkbox có `element.indeterminate` để thể hiện trạng thái **một phần được chọn** trong những giao diện như “Chọn tất cả”:

```javascript
const allCheckbox = document.querySelector("#chon-tat-ca");

allCheckbox.indeterminate = true;
```

Đây là trạng thái do JavaScript đặt, không phải thuộc tính HTML `indeterminate` có thể khai báo trong markup để tự tạo hành vi đó. Việc có trạng thái pha trộn trên giao diện **không tự tạo một giá trị gửi thứ ba**: dữ liệu form vẫn tuân theo `checked` và các quy tắc gửi điều khiển.

## 13. Radio: tên từng lựa chọn và quan hệ nhóm

Các radio cần **tên của từng đáp án** và **tên của nhóm câu hỏi**.

```html
<fieldset>
  <legend>Hình thức học (chọn một)</legend>

  <label>
    <input type="radio" name="hinh-thuc"
           value="online" checked>
    Trực tuyến
  </label>

  <label>
    <input type="radio" name="hinh-thuc"
           value="offline">
    Trực tiếp
  </label>
</fieldset>
```

- `<legend>` đặt tên **nhóm**: “Hình thức học (chọn một)”.
- Mỗi `<label>` đặt tên một radio: “Trực tuyến”, “Trực tiếp”.
- `type="radio"` cung cấp vai trò radio và hành vi chọn.
- Các radio cùng `name="hinh-thuc"` trong cùng phạm vi nhóm HTML loại trừ nhau.
- `checked` biểu thị lựa chọn hiện tại.

`<fieldset>` không tự biến các radio có tên khác nhau thành một nhóm chọn một. Ngược lại, hai nhóm radio thuộc hai câu hỏi **khác nhau** có thể xung đột nếu dùng cùng `name` trong cùng form dù nằm ở hai fieldset khác nhau.

Khi kiểm tra bằng bàn phím, các phím mũi tên thường chuyển lựa chọn trong nhóm radio; cách cụ thể phụ thuộc trình duyệt/hệ điều hành. Đừng giả định mọi radio đều phải là một điểm Tab riêng biệt.

## 14. `<select>`: lựa chọn hiện tại và tên trường

Ví dụ:

```html
<label for="ca-hoc">Ca học</label>

<select id="ca-hoc" name="ca-hoc">
  <option value="sang">Buổi sáng</option>
  <option value="chieu" selected>Buổi chiều</option>
  <option value="toi">Buổi tối</option>
</select>
```

Trình duyệt có thể công bố:

- Tên: “Ca học”.
- Vai trò: điều khiển chọn, thường là combobox với select đơn.
- Giá trị/lựa chọn hiện tại: “Buổi chiều”.
- Trạng thái khác: có thể là bắt buộc, vô hiệu hóa hoặc đang mở, tùy cấu hình.

Phân biệt `value="chieu"` của option với chữ hiển thị “Buổi chiều”. Dữ liệu gửi biểu mẫu thường dùng `value`, còn công nghệ hỗ trợ giúp người dùng nhận biết **văn bản lựa chọn** trong giao diện.

Với `<select multiple>`, mô hình tương tác và vai trò có thể khác select đơn. Hãy cung cấp hướng dẫn rõ về **cách chọn nhiều mục**, không giả định mọi người đều biết tổ hợp phím trên các hệ điều hành.

Không tạo danh sách thẻ `<div>` trông như select nếu bạn chỉ cần lựa chọn đơn giản. Select gốc đã có nhiều hành vi phức tạp về bàn phím, focus và khả năng truy cập.

## 15. `<input type="range">`: mức hiện tại, nhỏ nhất và lớn nhất

Một thanh trượt là ví dụ điển hình về điều khiển có **giá trị số** và **giới hạn**.

```html
<label for="co-chu">
  Cỡ chữ hiển thị
</label>

<input
  id="co-chu"
  name="co-chu"
  type="range"
  min="12"
  max="24"
  step="2"
  value="16"
>
```

Thông tin cần có:

- Tên: “Cỡ chữ hiển thị”.
- Vai trò: slider / thanh trượt.
- Giá trị hiện tại: 16.
- Giá trị nhỏ nhất: 12.
- Giá trị lớn nhất: 24.
- Bước thay đổi: 2 trong quy tắc điều chỉnh của input.

Trình duyệt có thể cung cấp các thông tin thích hợp cho công nghệ hỗ trợ từ input range gốc. **Không cần gắn `role="slider"`, `aria-valuenow`, `aria-valuemin` và `aria-valuemax` chỉ để lặp thông tin đã có**.

Khi dùng phím mũi tên, người dùng thường có thể điều chỉnh mức theo hành vi chuẩn. Đừng xóa khả năng focus hoặc chỉ cho kéo thanh trượt bằng chuột.

### Khi giá trị có đơn vị

Văn bản “16” có thể chưa đủ nếu sản phẩm cần diễn đạt “16 pixel”. Có thể đưa đơn vị vào nhãn nhìn thấy:

```html
<label for="kich-thuoc">
  Cỡ chữ (px)
</label>
<input id="kich-thuoc"
       type="range"
       name="kich-thuoc"
       min="12"
       max="24"
       value="16">
```

Khi cần mô tả bằng từ thay cho số, có thể cân nhắc `aria-valuetext` trong những widget phù hợp và **phải cập nhật đồng bộ với giá trị hiện tại**. Không đặt một giá trị mô tả cố định rồi để nó sai khi thanh trượt thay đổi.

Nếu thanh trượt thay đổi giao diện ngay lập tức, cung cấp phản hồi rõ và cho phép khôi phục mức hợp lý. Các giá trị người dùng có thể điều chỉnh vẫn phải được kiểm tra khi dùng trong nghiệp vụ cần độ tin cậy.

## 16. Trạng thái mở rộng: `aria-expanded` và `aria-controls`

Một nút “Hiện hướng dẫn” có thể **mở hoặc đóng** phần nội dung bổ sung.

Ví dụ HTML và JavaScript đồng bộ:

```html
<button
  id="nut-huong-dan"
  type="button"
  aria-expanded="false"
  aria-controls="chi-tiet-huong-dan"
>
  Hiện hướng dẫn điền biểu mẫu
</button>

<div id="chi-tiet-huong-dan" hidden>
  <p>Nhập email và chọn một ca học trước khi gửi.</p>
</div>

<script>
  const button = document.querySelector("#nut-huong-dan");
  const details = document.querySelector("#chi-tiet-huong-dan");

  button.addEventListener("click", () => {
    const isExpanded = button.getAttribute("aria-expanded") === "true";
    const nextExpanded = !isExpanded;

    button.setAttribute("aria-expanded", String(nextExpanded));
    details.hidden = !nextExpanded;
  });
</script>
```

Ý nghĩa:

- Vai trò: **button**, vì đã dùng `<button>`.
- Tên: “Hiện hướng dẫn điền biểu mẫu”.
- Trạng thái: `aria-expanded="false"` khi phần hướng dẫn đang đóng; true khi đang mở.
- Quan hệ: `aria-controls` trỏ đến ID phần tử mà nút điều khiển.
- Hành vi: JavaScript thực sự đổi `hidden` của phần nội dung.

**`aria-expanded` không tự mở/đóng gì cả.** Nếu đổi chuỗi trạng thái mà không thay hiển thị, trình đọc màn hình có thể nhận một thông điệp **sai sự thật**. Ngược lại, nếu chỉ ẩn/hiện nội dung nhưng không cập nhật trạng thái, người dùng công nghệ hỗ trợ có thể không biết nhóm đang mở hay đóng.

### Có cách làm không cần JavaScript không?

Có: nếu nhu cầu chỉ là hiển thị nội dung mở rộng trong dòng, sử dụng `<details>` và `<summary>`.

```html
<details>
  <summary>Hướng dẫn điền biểu mẫu</summary>
  <p>Nhập email và chọn một ca học trước khi gửi.</p>
</details>
```

Trình duyệt quản lý việc mở/đóng và thông tin trạng thái gắn với điều khiển này. Đây thường là lựa chọn **bền vững hơn** khi chỉ cần một vùng giải thích có thể mở rộng, nhất là lúc JavaScript không chạy.

Với ví dụ nút và JavaScript ở trên, nếu script không tải, nút không hoạt động. Trong sản phẩm thật, hãy cung cấp nội dung thiết yếu trực tiếp trong HTML hoặc dùng `<details>` làm nền trước khi nâng cấp.

## 17. Toggle button: `aria-pressed` không giống `aria-expanded`

Một **toggle button** bật/tắt một chế độ hoặc lựa chọn, ví dụ “Bật tô sáng cú pháp”. Nó khác nút mở/đóng một vùng nội dung.

```html
<button
  id="nut-to-sang"
  type="button"
  aria-pressed="false"
>
  Tô sáng cú pháp
</button>

<p id="trang-thai-to-sang" role="status"></p>

<script>
  const button = document.querySelector("#nut-to-sang");
  const status = document.querySelector("#trang-thai-to-sang");

  button.addEventListener("click", () => {
    const nextPressed =
      button.getAttribute("aria-pressed") !== "true";

    button.setAttribute("aria-pressed", String(nextPressed));
    document.body.classList.toggle("highlight-code", nextPressed);

    status.textContent = nextPressed
      ? "Đã bật tô sáng cú pháp."
      : "Đã tắt tô sáng cú pháp.";
  });
</script>
```

Trong ví dụ này, `aria-pressed` báo rằng **chế độ đang bật hay tắt**. Mã cũng thay class CSS để mô phỏng tác động của chế độ; để có hiệu ứng thực tế, trang cần định nghĩa CSS tương ứng.

### So sánh các trạng thái dễ nhầm

| Trạng thái | Dùng cho | Ví dụ |
| --- | --- | --- |
| `aria-expanded` | Điều khiển mở/đóng nội dung khác. | Nút “Hiện hướng dẫn”. |
| `aria-pressed` | Nút bật/tắt chế độ; trạng thái nhấn giữ. | “Tô sáng cú pháp” bật/tắt. |
| `checked` hoặc `aria-checked` đúng vai trò | Checkbox, radio hoặc widget có trạng thái chọn. | “Nhận bản tin” đang chọn. |
| `aria-selected` | Mục lựa chọn trong các widget hỗ trợ trạng thái selected. | Tab được chọn trong một tablist được cài đặt đúng. |

**Không gắn `aria-pressed="true"` cho mọi nút vừa được nhấn**; một nút submit thông thường không biến thành toggle button sau click.

Trong ví dụ toggle button, nhãn **“Tô sáng cú pháp” giữ nguyên** khi bật/tắt, còn trạng thái thay đổi. Cách này phù hợp với ý nghĩa của `aria-pressed`. Nếu đổi nhãn “Bật tô sáng” thành “Tắt tô sáng” ở mỗi lần, có thể chọn thiết kế nút hành động thông thường và quản lý tên/trạng thái theo một mô hình nhất quán thay vì pha trộn không cần thiết.

## 18. Checkbox, switch và tab: chỉ dùng vai trò khi đã có hành vi tương ứng

Nhiều giao diện cố gắng dùng ARIA để biến một phần tử thành loại điều khiển mới:

```html
<div role="switch" aria-checked="false">
  Nhận thông báo
</div>
```

Đoạn này **chưa phải switch hoàn chỉnh**. Nó thiếu cơ chế focus, thao tác bàn phím và mã đồng bộ `aria-checked` với trạng thái thực.

Đối với một thiết lập bật/tắt đơn giản, checkbox native thường đã đủ:

```html
<label>
  <input
    type="checkbox"
    name="nhan-thong-bao"
    value="yes"
  >
  Nhận thông báo
</label>
```

Nếu thiết kế bắt buộc dùng vai trò **switch**, bạn phải bảo đảm ngữ nghĩa, trạng thái `aria-checked`, focus, bàn phím và kết quả lưu thực tế đều đúng. Một số thành phần phức tạp như tabs, listbox hoặc combobox tùy biến đòi nhiều quy tắc bàn phím hơn; đừng chỉ gắn `role="tab"` hoặc `role="combobox"` lên một `<div>` rồi coi là đạt khả năng tiếp cận.

Với tablist, `aria-selected` thường mô tả tab nào được chọn, nhưng phải đồng bộ với tab panel hiển thị và hành vi di chuyển focus. Với các nhu cầu chọn thông thường, hãy cân nhắc **liên kết, nút, radio hoặc select native** trước.

Nguyên tắc: **Vai trò công bố phải mô tả đúng khả năng tương tác mà người dùng thực sự có.**

## 19. Disabled, readonly và required: ba trạng thái khác nhau

Xét ba điều khiển:

```html
<label for="ma-don">Mã đơn</label>
<input id="ma-don" name="ma-don"
       type="text" value="D001" readonly>

<label for="email">Email (bắt buộc)</label>
<input id="email" name="email"
       type="email" required>

<button type="submit" disabled>
  Gửi đăng ký
</button>
```

| Trạng thái/thuộc tính | Ý nghĩa | Hành vi quan trọng |
| --- | --- | --- |
| `disabled` | Điều khiển không khả dụng. | Thường không thể tương tác như bình thường, không tham gia dữ liệu gửi; có tác động đến kiểm tra ràng buộc. |
| `readonly` | Giá trị không được người dùng chỉnh sửa trên loại điều khiển hỗ trợ. | Thường vẫn có thể focus và thường vẫn được gửi trong form; khác disabled. |
| `required` | Phải cung cấp giá trị/lựa chọn phù hợp. | Kích hoạt ràng buộc native trên loại input hỗ trợ. |

Trình duyệt có thể công bố các trạng thái tương ứng cho công nghệ hỗ trợ nếu dùng phần tử HTML đúng.

### `aria-disabled="true"` không giống `disabled`

```html
<button type="button" aria-disabled="true">
  Xuất báo cáo (chưa khả dụng)
</button>
```

`aria-disabled="true"` **chỉ biểu thị trạng thái không khả dụng với công nghệ hỗ trợ**, không tự chặn click, không tự xóa điều khiển khỏi thứ tự focus và không tự thực hiện quy tắc form như `disabled`.

Nếu nút vẫn có JavaScript xử lý click, ứng dụng phải chặn hành động thật khi đang ở trạng thái không khả dụng. Khi dùng `disabled` native, trình duyệt đã cung cấp nhiều hành vi sẵn có hơn.

Đừng tạo một nút mang `aria-disabled="true"` nhưng vẫn xóa dữ liệu vì handler không kiểm tra trạng thái. Điều này làm thông tin truy cập **mâu thuẫn với chức năng thực tế**.

## 20. Lỗi nhập liệu: `aria-invalid` không thay `required`

Một trường email có thể **bắt buộc** nhưng chưa bị phát hiện sai; hai khái niệm không giống nhau.

HTML ban đầu:

```html
<label for="email-dk">
  Email (bắt buộc)
</label>

<p id="email-hint">
  Dùng địa chỉ bạn có thể nhận thư xác nhận.
</p>

<input
  id="email-dk"
  name="email"
  type="email"
  required
  aria-describedby="email-hint"
>
```

Trong trường hợp này:

- `required` biểu thị yêu cầu bắt buộc và kích hoạt ràng buộc native phù hợp.
- `type="email"` giúp trình duyệt kiểm tra cú pháp email ở mức cơ bản.
- `aria-describedby` liên kết gợi ý với input.
- Chưa phát hiện lỗi nên không cần gắn `aria-invalid="true"`.

Sau khi người dùng gửi giá trị không hợp lệ, ứng dụng có thể hiển thị:

```html
<label for="email-sai">
  Email (bắt buộc)
</label>

<input
  id="email-sai"
  name="email"
  type="email"
  value="abc"
  required
  aria-invalid="true"
  aria-describedby="email-sai-error"
>

<p id="email-sai-error">
  Email chưa đúng định dạng. Hãy kiểm tra phần tên và tên miền.
</p>
```

**`aria-invalid="true"` không tự kiểm tra dữ liệu hay chặn submit.** Nó mô tả trạng thái giá trị đang bị đánh dấu lỗi. Lời lỗi cần giải thích **sai gì và sửa thế nào**, không chỉ đổi viền thành màu đỏ.

Sau khi giá trị được sửa và kiểm tra đạt, ứng dụng phải gỡ hoặc cập nhật trạng thái lỗi cũ. Nếu chỉ thay chữ hiển thị mà giữ `aria-invalid="true"`, người dùng có thể tiếp tục nghe thông tin sai.

## 21. `aria-current` và `aria-selected` không đồng nghĩa

Một trang tài liệu có danh sách điều hướng:

```html
<nav aria-label="Các chương HTML">
  <ul>
    <li>
      <a href="/chuong/tong-quan">Tổng quan</a>
    </li>
    <li>
      <a
        href="/chuong/kha-nang-tiep-can"
        aria-current="page"
      >
        Khả năng tiếp cận
      </a>
    </li>
  </ul>
</nav>
```

`aria-current="page"` cho biết liên kết “Khả năng tiếp cận” đại diện cho **trang hiện tại** trong nhóm điều hướng. Đây **không phải trạng thái chọn của một tab trong tablist**.

So sánh:

| Trạng thái | Mục đích |
| --- | --- |
| `aria-current="page"` | Đánh dấu trang hiện tại trong điều hướng. |
| `aria-current="step"` | Đánh dấu bước hiện tại trong tiến trình. |
| `aria-selected="true"` | Đánh dấu phần tử được chọn trong những widget hỗ trợ selected, như tab hoặc option. |
| `aria-pressed="true"` | Cho biết toggle button đang bật. |
| `aria-expanded="true"` | Cho biết phần nội dung được điều khiển đang mở. |

Không gắn đồng loạt tất cả các thuộc tính trên cho một nút để “tăng accessibility”. Mỗi thuộc tính thể hiện **một mối quan hệ hoặc trạng thái riêng** và cần khớp hành vi thực.

## 22. `aria-hidden` và những ranh giới không nên vượt qua

`aria-hidden="true"` có thể dùng để ẩn phần **trang trí không cần công bố** khỏi cây khả năng tiếp cận.

Ví dụ:

```html
<button type="button">
  <span aria-hidden="true">✓</span>
  Hoàn tất bài học
</button>
```

Dấu ✓ chỉ trang trí; văn bản “Hoàn tất bài học” đủ tạo tên cho nút.

Không dùng `aria-hidden="true"` để giấu một vùng đang chứa điều khiển có thể focus:

```html
<!-- Không đúng: phần tử tương tác nằm trong vùng aria-hidden -->
<div aria-hidden="true">
  <button type="button">Gửi đăng ký</button>
</div>
```

Khi điều khiển vẫn có thể nhận focus hoặc kích hoạt nhưng lại bị ẩn khỏi công nghệ hỗ trợ, người dùng có thể gặp một điểm focus **không có thông tin phù hợp**.

Phân biệt:

- Thuộc tính HTML `hidden` thường làm phần tử không được hiển thị hoặc tương tác theo cơ chế thông thường.
- `aria-hidden="true"` tập trung vào khả năng xuất hiện trong thông tin truy cập, **không tự làm phần tử biến mất khỏi màn hình hay ngăn focus**.
- `inert` (trong ngữ cảnh được hỗ trợ) làm nội dung vùng không tương tác theo cơ chế liên quan; nó không phải thuộc tính dùng thay mọi trạng thái của widget.
- `disabled` dùng cho các điều khiển hỗ trợ thuộc tính này và có hành vi biểu mẫu cụ thể.

Chỉ thêm `aria-hidden` khi đã hiểu phần tử bị ảnh hưởng và kiểm tra không loại mất thông tin hoặc điều khiển quan trọng.

## 23. Trạng thái động phải phản ánh giao diện thực

Một phần tử tương tác có thể thay đổi sau khi JavaScript chạy: menu mở, nút bật chế độ, dữ liệu được chọn hoặc lỗi được phát hiện. Mỗi thay đổi cần được **đồng bộ nhất quán** giữa:

1. Hành vi thực.
2. Nội dung hoặc trạng thái nhìn thấy.
3. Thông tin truy cập mà trình duyệt cung cấp.
4. Dữ liệu gửi tới máy chủ, nếu có thao tác nghiệp vụ.

Ví dụ một toggle button không đúng:

```javascript
button.setAttribute("aria-pressed", "true");

// Nhưng không có hành động bật tính năng,
// nội dung vẫn hiển thị như tính năng chưa bật.
```

Ngược lại:

```javascript
document.body.classList.add("highlight-code");

// Nhưng vẫn giữ aria-pressed="false".
// Người dùng công nghệ hỗ trợ có thể nghe trạng thái cũ.
```

Mẫu tư duy đúng là:

```text
Người dùng kích hoạt
         |
         v
Ứng dụng đổi trạng thái nghiệp vụ/giao diện
         |
         v
Cập nhật thông tin nhìn thấy + trạng thái truy cập
         |
         v
Kiểm tra focus, thông báo và khả năng thử lại
```

**Không đánh đồng trạng thái giao diện và thành công ở máy chủ.** Ví dụ nút vừa gửi đăng ký có thể chuyển sang “Đang xử lý”, nhưng không nên công bố “Đã đăng ký” trước khi backend xác nhận. Khi cần thông báo kết quả động, có thể cân nhắc vùng `role="status"` hoặc `aria-live="polite"`, nhưng không nên lạm dụng các thông báo sống để đọc lại mọi thay đổi nhỏ.

## 24. Focus và bàn phím là phần của khả năng tiếp cận

Một điều khiển có tên, vai trò và trạng thái chính xác **vẫn chưa đủ** nếu người dùng không thể đưa focus đến và thao tác.

Kiểm tra tối thiểu:

- **Tab / Shift+Tab**: di chuyển qua các thành phần tương tác theo thứ tự hợp lý.
- **Enter**: kích hoạt liên kết và thường kích hoạt nút theo hành vi gốc.
- **Space**: thường kích hoạt nút/checkbox hoặc chọn radio đang focus.
- **Phím mũi tên**: thường điều hướng trong nhóm radio, range và một số widget.
- **Escape**: thường đóng dialog modal hoặc một số giao diện mở theo cơ chế phù hợp.
- **Focus hiển thị**: người dùng nhìn được điều khiển đang được chọn bằng bàn phím.

Ví dụ CSS focus:

```css
button:focus-visible,
a:focus-visible,
input:focus-visible,
select:focus-visible {
  outline: 3px solid #155eab;
  outline-offset: 3px;
}
```

Không xóa `outline` chỉ vì nó “làm xấu giao diện” nếu không có dấu hiệu focus thay thế rõ ràng. Đừng dùng `tabindex="5"` hoặc các số dương để ép thứ tự điều hướng rối rắm; thứ tự DOM hợp lý thường là nền tảng bền vững nhất.

Một lỗi khác là dùng `<div onclick="...">` để tạo nút rồi thêm `aria-label`. Tên truy cập không tự làm `<div>` tham gia thứ tự Tab hay đáp ứng Enter/Space. **HTML tương tác gốc thường là giải pháp tốt nhất**.

## 25. Trường hợp hình ảnh và SVG trong điều khiển

Ảnh có thể tham gia tạo tên truy cập cho một nút hoặc liên kết. Cần phân biệt **ảnh có ý nghĩa** và **ảnh chỉ trang trí**.

### Liên kết chỉ có ảnh

```html
<a href="/trang-chu">
  <img
    src="/images/home-icon.svg"
    alt="Trang chủ"
    width="24"
    height="24"
  >
</a>
```

Vì liên kết không có văn bản khác, `alt="Trang chủ"` cung cấp tên hữu ích cho hành động điều hướng.

### Nút có chữ và icon trang trí

```html
<button type="button">
  <img
    src="/images/save.svg"
    alt=""
    width="20"
    height="20"
  >
  Lưu bài viết
</button>
```

Vì “Lưu bài viết” đã là tên rõ ràng, icon có thể dùng `alt=""` để tránh lặp nội dung không cần thiết.

### Hình ảnh có ý nghĩa khác với nhãn nút

Nếu ảnh truyền tải dữ liệu quan trọng, không nên xóa mô tả chỉ vì ảnh nằm bên trong một điều khiển. Hãy thiết kế tên điều khiển và nội dung thay thế sao cho người dùng hiểu **cả tác dụng của nút lẫn ý nghĩa hình ảnh** khi cần. Có thể cần mô tả riêng hoặc chuyển cấu trúc để tránh một tên truy cập quá dài.

Nên tự hỏi: “Nếu hình ảnh không tải hoặc người dùng không nhìn thấy, họ có hiểu nút/liên kết này làm gì không?” Đây là một cách kiểm tra thiết thực đối với module HTML tập trung vào khả năng hoạt động khi tài nguyên tải chậm hoặc lỗi.

## 26. Ví dụ tích hợp: biểu mẫu đăng ký lớp HTML dễ tiếp cận

Ví dụ dưới đây dùng các phần tử gốc và ít ARIA cần thiết. Một người học có thể nhập tên, email, chọn hình thức học, đăng ký nhận tài liệu, rồi gửi form bằng HTML thông thường.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký lớp HTML</title>
</head>
<body>
  <main>
    <h1>Đăng ký khóa HTML cơ bản</h1>

    <form action="/dang-ky" method="post">
      <div>
        <label for="ho-ten">Họ và tên (bắt buộc)</label>
        <input
          id="ho-ten"
          name="ho-ten"
          type="text"
          autocomplete="name"
          required
        >
      </div>

      <div>
        <label for="email">Email (bắt buộc)</label>
        <p id="email-help">
          Địa chỉ này dùng để nhận xác nhận đăng ký.
        </p>
        <input
          id="email"
          name="email"
          type="email"
          autocomplete="email"
          required
          aria-describedby="email-help"
        >
      </div>

      <fieldset>
        <legend>Hình thức học (bắt buộc, chọn một)</legend>

        <label>
          <input
            type="radio"
            name="hinh-thuc"
            value="online"
            required
          >
          Trực tuyến
        </label>

        <label>
          <input
            type="radio"
            name="hinh-thuc"
            value="offline"
            required
          >
          Trực tiếp
        </label>
      </fieldset>

      <label>
        <input
          type="checkbox"
          name="nhan-tai-lieu"
          value="yes"
        >
        Nhận tài liệu bổ trợ qua email
      </label>

      <details>
        <summary>Hướng dẫn trước khi đăng ký</summary>
        <p>
          Hãy kiểm tra email và hình thức học trước khi gửi.
        </p>
      </details>

      <button type="submit">Gửi đăng ký</button>
    </form>
  </main>
</body>
</html>
```

Đánh giá theo bốn nhóm thông tin:

| Điều khiển | Tên | Vai trò | Giá trị/trạng thái |
| --- | --- | --- | --- |
| Họ và tên | “Họ và tên (bắt buộc)” | Textbox | Giá trị do người dùng nhập; required. |
| Email | “Email (bắt buộc)” | Ô nhập email / textbox | Giá trị email; required; mô tả từ `email-help`. |
| Radio Trực tuyến | “Trực tuyến” trong nhóm “Hình thức học” | Radio | Được/chưa được chọn. |
| Radio Trực tiếp | “Trực tiếp” trong cùng nhóm | Radio | Được/chưa được chọn. |
| Nhận tài liệu | “Nhận tài liệu bổ trợ qua email” | Checkbox | Checked/not checked. |
| Hướng dẫn | “Hướng dẫn trước khi đăng ký” | Điều khiển mở/đóng của `<details>` | Mở hoặc đóng theo cơ chế native. |
| Gửi đăng ký | “Gửi đăng ký” | Button | Hành động submit form, không phải toggle. |

Điểm đáng chú ý: **không cần tự viết `role="textbox"`, `role="radio"`, `aria-checked` hay `aria-expanded`** cho những điều khiển native ở đây.

Nếu JavaScript bị chặn, biểu mẫu vẫn có nhãn, lựa chọn, hướng dẫn mở rộng và nút gửi. Form chỉ thực sự xử lý đăng ký nếu máy chủ có endpoint `/dang-ky` hợp lệ; phía máy chủ vẫn phải kiểm tra giá trị, quyền và các quy tắc nghiệp vụ.

## 27. Kiểm tra tên, vai trò, giá trị, trạng thái bằng công cụ trình duyệt

Một cách kiểm tra thực tế là dùng **Accessibility pane / Accessibility inspector** trong Developer Tools của trình duyệt.

Quy trình chung:

1. Mở trang trong trình duyệt mục tiêu.
2. Mở Developer Tools và chọn điều khiển cần kiểm tra.
3. Tìm phần thông tin khả năng tiếp cận mà trình duyệt cung cấp.
4. Quan sát **computed name**, **role**, **description**, **value**, **states/properties** khi được hiển thị.
5. Chọn checkbox hoặc đổi input, rồi kiểm tra thông tin có cập nhật không.
6. Thử focus và bàn phím; kiểm tra công bố thực tế bằng ít nhất một trình đọc màn hình khi có thể.
7. Tắt CSS hoặc JavaScript để xem nội dung thiết yếu còn dùng được không.

Không phải mọi DevTools đều dùng chính xác cùng tên trường. Một số công cụ có thể biểu diễn “value” hoặc “checked” ở phần khác nhau; **đừng coi giao diện của một DevTools là đặc tả duy nhất**.

### DOM JavaScript có thể kiểm tra những gì?

Ví dụ:

```html
<label for="nhan-bai-tap">Nhận bài tập</label>
<input
  id="nhan-bai-tap"
  name="nhan-bai-tap"
  type="checkbox"
  checked
>
```

```javascript
const input = document.querySelector("#nhan-bai-tap");

input.type;
// "checkbox"

input.checked;
// true khi hiện đang được chọn

input.disabled;
// false nếu không bị disabled

input.labels?.[0]?.textContent.trim();
// "Nhận bài tập" trong ví dụ này
```

Những phép đọc trên kiểm tra **DOM và liên kết label**, nhưng **không phải thuật toán tính accessible name hoàn chỉnh**. Tên truy cập còn có thể chịu ảnh hưởng của `aria-labelledby`, `aria-label` và các quy tắc theo vai trò. Không nên tự viết hàm “accessibleName = element.textContent” rồi khẳng định kết quả đó tương đương trình duyệt.

### Kiểm tra bằng bàn phím và trình đọc màn hình

Thử ít nhất những tình huống sau:

- Tập trung vào nút chỉ có icon: công cụ có công bố “Đóng hộp thoại” hoặc tên đúng không?
- Di chuyển đến từng radio: có biết tên đáp án, ngữ cảnh nhóm và trạng thái chọn?
- Mở `<details>`: có thông tin mở/đóng phù hợp không?
- Khi field bị lỗi, thông điệp có giải thích cách sửa và liên kết đúng trường?
- Khi nút bị disabled, người dùng có hiểu vì sao không dùng được?
- Khi thay đổi một toggle button, trạng thái và tác động thực có đồng bộ không?

**Đạt điều kiện kỹ thuật trong markup chưa đồng nghĩa đã kiểm thử trải nghiệm.** Hãy kiểm tra bằng thiết bị, trình duyệt và công nghệ hỗ trợ phù hợp với người dùng của sản phẩm.

## 28. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ dùng `placeholder` làm tên cho input. | Tên không ổn định và khó nhận biết khi đang nhập. | Dùng `<label>` nhìn thấy. |
| Dùng `name="email"` nhưng không có label. | Tên trường gửi form không phải tên truy cập. | Thêm label hợp lệ. |
| Thêm `aria-label` khác hẳn chữ trên nút. | Tên truy cập mâu thuẫn nhãn nhìn thấy, gây khó cho điều khiển bằng giọng nói. | Giữ tên khớp ý định và chứa chữ nhãn nhìn thấy. |
| Dùng `aria-describedby` thay `<label>`. | Có mô tả nhưng không có tên trường rõ ràng. | Phân biệt tên và mô tả. |
| Dùng `<div role="button">` và chỉ xử lý click. | Thiếu focus, Enter/Space và hành vi nút chuẩn. | Dùng `<button>`. |
| Dùng `<a>` không `href` để điều hướng. | Không còn hành vi liên kết gốc. | Thêm `href` thật hoặc dùng button cho hành động. |
| Gắn `aria-checked` lên checkbox native mà quản lý sai với `checked`. | Thông tin trạng thái có thể mâu thuẫn. | Dùng trạng thái native đúng; tránh ARIA dư thừa. |
| Đổi nội dung mở/đóng nhưng giữ `aria-expanded="false"`. | Công nghệ hỗ trợ nhận trạng thái cũ. | Đồng bộ thuộc tính với nội dung thực. |
| Dùng `aria-pressed` trên nút submit thông thường. | Công bố sai rằng đó là nút bật/tắt. | Chỉ dùng cho toggle button thực sự. |
| Dùng `aria-selected` để đánh dấu trang hiện tại. | Nhầm với selected trong widget. | Dùng `aria-current="page"` cho điều hướng. |
| Dùng `aria-disabled="true"` nhưng handler vẫn chạy. | Thông báo “không khả dụng” nhưng vẫn thực thi. | Chặn hành động hoặc dùng `disabled` native khi phù hợp. |
| Gắn `aria-invalid="true"` ngay khi mới mở form. | Báo lỗi trước khi người dùng có cơ hội nhập. | Phân biệt yêu cầu và lỗi đã phát hiện. |
| Chỉ đổi viền thành đỏ, không có lời lỗi. | Người dùng không biết phải sửa gì. | Thông điệp lỗi bằng chữ, có liên kết trường. |
| Dùng `aria-hidden="true"` cho vùng chứa nút vẫn có thể focus. | Có thể tạo điểm focus thiếu thông tin truy cập. | Không ẩn điều khiển tương tác theo cách đó. |
| Gắn `role="slider"` lên `<div>` mà không làm hành vi thanh trượt. | Thiếu phím mũi tên, giá trị và ràng buộc phù hợp. | Ưu tiên `<input type="range">`. |
| Dùng icon trang trí làm nội dung duy nhất mà không có tên. | Nút/liên kết không có tên rõ ràng. | Bổ sung chữ hoặc tên truy cập phù hợp. |
| Tin rằng một lần chạy kiểm tra tự động là đủ. | Có thể bỏ sót focus, tương tác động và cách công bố thực tế. | Kiểm tra thủ công bằng bàn phím và công nghệ hỗ trợ. |

## 29. Bài thực hành: tự nhận diện và sửa thông tin truy cập

Giả định bạn đang xây dựng một website học **WEB_HTML**, với các nhiệm vụ **độc lập** dưới đây. Không cần server thật; khi đề nhắc thao tác gửi biểu mẫu, chỉ xét cấu trúc HTML và hành vi của trình duyệt.

**Bài A — Phân tích điều khiển:** Với đoạn mã:

```html
<label for="nho-bai">Ghi nhớ bài học</label>
<input id="nho-bai" type="checkbox"
       name="nho-bai" value="yes" checked>
```

Hãy nêu **tên, vai trò, giá trị gửi form nếu được chọn và trạng thái**.

**Bài B — Đặt tên ô nhập:** Sửa input chỉ có placeholder để có nhãn nhìn thấy, mô tả gợi ý và `aria-describedby` đúng:

```html
<input name="ma" type="text" placeholder="6 chữ số">
```

**Bài C — Icon button:** Tạo nút chỉ có SVG biểu tượng đóng nhưng có tên truy cập “Đóng hộp thoại”, không đọc lặp icon trang trí.

**Bài D — Phân biệt vai trò:** Chọn phần tử thích hợp cho “Mở trang hướng dẫn HTML” và “Hiện bộ lọc ngay trên trang”. Giải thích vì sao một cái là link, cái còn lại là button.

**Bài E — Đồng bộ trạng thái:** Một nút điều khiển vùng hướng dẫn đang ẩn. Viết HTML `aria-expanded="false"`, `aria-controls` và JavaScript đổi cả trạng thái lẫn `hidden` khi click.

**Bài F — Toggle:** Khi “Bật tô sáng cú pháp” là nút bật/tắt chế độ, nên dùng `aria-expanded` hay `aria-pressed`? Vì sao không gắn cả hai tùy tiện?

**Bài G — Disabled:** Một button có `aria-disabled="true"` nhưng vẫn thực hiện xóa khi click. Có vấn đề gì? Nêu ít nhất hai cách thiết kế phù hợp.

**Bài H — Lỗi nhập liệu:** Ô email bắt buộc chưa được nhập khi trang mới mở. Có nên gắn `aria-invalid="true"` từ đầu không? Nếu sau submit phát hiện sai, cần cập nhật những thông tin nào?

**Bài I — Kiểm tra DOM:** Với checkbox HTML có `checked` mặc định, người dùng bỏ chọn. `element.checked` và `element.defaultChecked` có thể khác nhau thế nào? Thuộc tính nào phản ánh trạng thái hiện tại?

### Đáp án tự đối chiếu

**Bài A:**

- Tên truy cập: “Ghi nhớ bài học” từ `<label>`.
- Vai trò: checkbox từ `type="checkbox"`.
- Giá trị biểu mẫu nếu đang chọn và được gửi trong form: `nho-bai=yes`.
- Trạng thái hiện tại ban đầu: checked/được chọn; người dùng có thể thay đổi.
- `name="nho-bai"` không phải tên truy cập, còn `value="yes"` không thay thế trạng thái checked.

**Bài B:**

```html
<label for="ma-hoc">Mã học viên</label>
<p id="ma-hoc-hint">Nhập đúng 6 chữ số từ 0 đến 9.</p>
<input
  id="ma-hoc"
  name="ma"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  aria-describedby="ma-hoc-hint"
>
```

Ở đây label tạo tên, đoạn văn tạo mô tả, `pattern` tạo ràng buộc định dạng và `inputmode` chỉ gợi ý bàn phím số.

**Bài C:**

```html
<button type="button" aria-label="Đóng hộp thoại">
  <svg
    aria-hidden="true"
    viewBox="0 0 20 20"
    width="20"
    height="20"
  >
    <path d="M4 4 L16 16 M16 4 L4 16"
          stroke="currentColor"
          fill="none"/>
  </svg>
</button>
```

Cần gắn hành vi đóng dialog khi dùng trong sản phẩm thật. `aria-label` cung cấp tên; SVG chỉ trang trí nên có `aria-hidden="true"`.

**Bài D:**

```html
<a href="/huong-dan/html-co-ban">
  Mở trang hướng dẫn HTML
</a>

<button type="button" id="mo-bo-loc">
  Hiện bộ lọc
</button>
```

`<a href>` dùng để điều hướng; `<button>` dùng để thay đổi giao diện tại chỗ. Nút bộ lọc cần JavaScript hoặc cơ chế khai báo phù hợp để thực sự mở nội dung.

**Bài E:**

```html
<button
  type="button"
  id="toggle-help"
  aria-expanded="false"
  aria-controls="help-panel"
>
  Hiện hướng dẫn
</button>

<div id="help-panel" hidden>
  <p>Nhập email trước khi chọn ca học.</p>
</div>

<script>
  const button = document.querySelector("#toggle-help");
  const panel = document.querySelector("#help-panel");

  button.addEventListener("click", () => {
    const next = button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(next));
    panel.hidden = !next;
  });
</script>
```

Nếu cần hoạt động khi JavaScript tắt, `<details>` và `<summary>` thường phù hợp hơn cho nội dung mở rộng đơn giản.

**Bài F:** Dùng `aria-pressed` vì đây là **nút bật/tắt chế độ**, không phải nút mở rộng một vùng nội dung. Chỉ dùng `aria-expanded` khi thật sự điều khiển một vùng có trạng thái mở/đóng.

**Bài G:** `aria-disabled="true"` thông báo trạng thái nhưng **không tự chặn thực thi**. Có thể dùng `disabled` trên nút native khi cần vô hiệu hóa thật; hoặc giữ `aria-disabled` trong một thiết kế cần focus nhưng phải chặn handler, diễn đạt lý do và kiểm tra tất cả đường kích hoạt. Server vẫn phải xác thực quyền thực hiện thao tác.

**Bài H:** Không nên gắn `aria-invalid="true"` chỉ vì trường rỗng lúc ban đầu. Dùng `required` và chữ “bắt buộc” để nói trước điều kiện. Khi đã kiểm tra và phát hiện lỗi, thêm `aria-invalid="true"`, hiện thông báo lỗi cụ thể, liên kết bằng `aria-describedby` hoặc cơ chế phù hợp; gỡ hoặc cập nhật lỗi khi người dùng sửa đúng.

**Bài I:** Sau khi người dùng bỏ chọn, `element.checked` có thể là `false`, còn `element.defaultChecked` là `true` do markup có `checked`. Muốn kiểm tra trạng thái **hiện tại**, dùng `element.checked`.

## 30. Checklist trước khi xuất bản

- Mỗi phần tử tương tác có **tên truy cập rõ ràng** mô tả mục đích không?
- Với input, có `<label>` đúng và hiển thị thay vì chỉ có placeholder hoặc `name`?
- Với nút/liên kết, văn bản có thể hiểu độc lập và không mâu thuẫn với `aria-label`?
- Nếu dùng icon, đã phân biệt icon trang trí với nội dung có ý nghĩa để đặt `alt`/tên đúng?
- Bạn có chọn đúng **vai trò HTML gốc**: link cho điều hướng, button cho hành động, input cho nhập dữ liệu?
- Có tránh dùng `role` như cách giả lập hành vi mà không có hỗ trợ bàn phím/focus?
- Với checkbox/radio, có dùng trạng thái chọn native và `<fieldset>`/`<legend>` khi cần nhóm?
- Với select/range, có tên, giá trị hiện tại và các ràng buộc phù hợp; không tự ghi đè ARIA làm sai?
- Nếu điều khiển mở/đóng nội dung, `aria-expanded` có đồng bộ với `hidden` hoặc trạng thái thật?
- Nếu là toggle button, `aria-pressed` có đồng bộ với tính năng đang bật/tắt?
- Các trạng thái `disabled`, `readonly`, `required`, `aria-invalid` có được dùng đúng ý nghĩa và thời điểm?
- Với điều hướng hiện tại, đã cân nhắc `aria-current="page"` thay vì gắn `aria-selected` tùy tiện?
- Có tránh `aria-hidden="true"` trên vùng chứa điều khiển vẫn có thể focus?
- Khi lỗi phát sinh, có thông báo bằng chữ, liên kết đến trường và cập nhật sau khi sửa?
- Thứ tự focus, Tab/Shift+Tab, Enter/Space và phím mũi tên có hoạt động như loại điều khiển đã công bố?
- Nếu CSS hoặc JavaScript không tải, nội dung, nhãn và thao tác thiết yếu còn sử dụng được không?
- Đã dùng DevTools kiểm tra computed name/role/state/value và thử ít nhất một môi trường công nghệ hỗ trợ khi có thể?
- Các thay đổi trạng thái sau hành động có thật sự được phản ánh trong giao diện **và** thông tin truy cập?
- Nếu có gửi dữ liệu, đã kiểm tra tính hợp lệ và quyền thực hiện trên máy chủ thay vì tin tưởng trạng thái DOM/ARIA?

**Ghi nhớ:** **Tên** cho biết một điều khiển là gì đối với người dùng; **vai trò** cho biết loại tương tác; **giá trị** mô tả dữ liệu hoặc mức hiện tại khi phù hợp; **trạng thái** cho biết điều khiển đang chọn, mở, bật, bắt buộc, không hợp lệ hay không khả dụng. HTML gốc đã cung cấp phần lớn những thông tin và hành vi đó. Hãy ưu tiên `<label>`, `<button>`, `<a href>`, `<input>`, `<select>`, `<details>` đúng ngữ nghĩa; dùng ARIA để bổ sung điều thật sự thiếu và luôn đồng bộ nó với hành vi thực. Một trang có thể hiểu được qua cả hình ảnh, bàn phím và công nghệ hỗ trợ sẽ vững vàng hơn khi CSS, JavaScript hoặc tài nguyên mạng gặp sự cố.
