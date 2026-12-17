# `name`, `value` và các dữ liệu được đưa vào nội dung gửi

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Trình duyệt phân tích HTML thành DOM và xử lý các tài nguyên của trang. Một biểu mẫu được viết bằng HTML chuẩn còn có thể **thu thập và gửi dữ liệu bằng cơ chế gốc của trình duyệt** khi CSS hoặc JavaScript tải chậm hay không chạy.

Ở chương **Nền tảng biểu mẫu**, một trong những câu hỏi quan trọng nhất là: **Khi người dùng nhấn Gửi, chính xác những cặp tên–giá trị nào được gửi đi?** Một ô có chữ trên màn hình chưa chắc tham gia dữ liệu gửi; một ô bị ẩn về mặt giao diện lại có thể được gửi. Hai ô có cùng `name` có thể tạo **nhiều giá trị cùng tên**. Nút gửi cũng có thể thêm một giá trị riêng tùy người dùng đã kích hoạt nút nào.

Bài học này tập trung vào ý nghĩa của `name`, `value` và quy tắc lập **danh sách dữ liệu biểu mẫu** (*form data entry list*) trước khi trình duyệt mã hóa chúng thành URL hoặc nội dung yêu cầu HTTP. Hiểu cơ chế này giúp lập trình viên viết đúng HTML, kiểm tra lỗi gửi thiếu dữ liệu và tránh dựa vào các giả định sai về DOM hay JavaScript.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò của `id`, `name`, `value`, `label` và giá trị người dùng đang nhập.
2. Xác định những điều khiển nào **được đưa vào** hoặc **không được đưa vào** dữ liệu khi biểu mẫu được gửi.
3. Giải thích sự khác biệt giữa ô văn bản, checkbox, radio, `select`, `textarea` và nút gửi.
4. Dự đoán dữ liệu gửi khi có checkbox không chọn, trường `disabled`, `readonly`, trường rỗng và nhiều phần tử cùng `name`.
5. Phân biệt việc tạo dữ liệu form với việc **mã hóa dữ liệu** theo `method` và `enctype`.
6. Dùng `FormData`, `URLSearchParams` và DevTools để quan sát dữ liệu thực tế.
7. Viết biểu mẫu có nhãn, thứ tự tương tác tự nhiên, cơ chế gửi không phụ thuộc JavaScript và lưu ý bảo mật phía máy chủ.

## 2. Biểu mẫu gửi những gì?

Xét ví dụ đơn giản:

```html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" name="q" type="search" value="HTML cơ bản">

  <button type="submit">Tìm kiếm</button>
</form>
```

Khi người dùng gửi biểu mẫu ở trạng thái như trên, trình duyệt tạo một cặp dữ liệu có tên `q` và giá trị `HTML cơ bản`. Vì form dùng `method="get"`, trình duyệt có thể tạo URL tương tự:

```text
/tim-kiem?q=HTML+c%C6%A1+b%E1%BA%A3n
```

Các ký tự tiếng Việt được mã hóa trong URL bằng quy tắc mã hóa dữ liệu biểu mẫu; dấu cách được biểu diễn bằng `+` theo `application/x-www-form-urlencoded`. **Chuỗi gửi không phải đoạn HTML** và cũng không phải đối tượng JavaScript có sẵn. Trình duyệt trước hết xác định các cặp dữ liệu, rồi mới mã hóa theo quy tắc gửi form.

Luồng khái quát:

```mermaid
flowchart TD
  A["Người dùng điền và kích hoạt gửi"] --> B["Kiểm tra ràng buộc nếu áp dụng"]
  B --> C["Xác định form và nút gửi được kích hoạt"]
  C --> D["Tạo danh sách các cặp name / value đủ điều kiện"]
  D --> E["Mã hóa theo method và enctype"]
  E --> F["Gửi tới URL action"]
  F --> G["Máy chủ đọc, xác thực và xử lý"]
```

**Lưu ý:** Biểu đồ này mô tả luồng phổ biến. JavaScript có thể chặn sự kiện gửi hoặc thay đổi dữ liệu, và một số chế độ như `method="dialog"` có hành vi riêng không gửi yêu cầu mạng. Trong bài này, các ví dụ về gửi HTTP dùng `GET` hoặc `POST`.

`action="/tim-kiem"` chỉ xác định đường dẫn xử lý, **không tự tạo chức năng tìm kiếm**. Máy chủ cần có route tương ứng, xử lý tham số và tạo phản hồi. HTML quyết định cấu trúc dữ liệu; kết quả nghiệp vụ còn phụ thuộc backend.

## 3. `id`, `name`, `value` và `label` có vai trò khác nhau

```html
<label for="email-khach">Email liên hệ</label>
<input
  id="email-khach"
  name="contact_email"
  type="email"
  value="lan@example.com">
```

| Thành phần | Vai trò | Có trở thành tên/giá trị gửi đi không? |
| --- | --- | --- |
| `id="email-khach"` | Định danh phần tử trong tài liệu, dùng cho `label for`, fragment, CSS/DOM. | **Không tự tạo** tham số `email-khach`. |
| `name="contact_email"` | Tên dữ liệu dùng trong quá trình lập danh sách gửi. | **Có**, nếu điều khiển đủ điều kiện tham gia. |
| `value="lan@example.com"` | Giá trị ban đầu của một số loại điều khiển; giá trị hiện tại có thể đổi khi người dùng tương tác. | **Có thể**, nhưng lấy giá trị hiện tại và tùy loại điều khiển. |
| `label for="email-khach"` | Gắn nhãn dễ hiểu với trường tương ứng. | Văn bản nhãn **không** trở thành một cặp dữ liệu. |
| `type="email"` | Xác định loại điều khiển và các quy tắc nhập/xác thực liên quan. | Không tạo cặp riêng `type=email`. |

Nếu người dùng thay email thành `minh@example.net`, tên dữ liệu vẫn là `contact_email` nhưng **giá trị hiện tại** là `minh@example.net`.

### 3.1. `name` không nhất thiết giống `id`

```html
<label for="customer-name">Họ tên</label>
<input id="customer-name" name="ho_ten" value="Minh Anh">
```

Đây là cấu trúc hợp lệ. `customer-name` là định danh dùng trong DOM; `ho_ten` là tên dữ liệu mà máy chủ dự kiến nhận. Trong thiết kế API, có thể dùng các tên như `email`, `shipping_address` hoặc `items[]` nếu backend hỗ trợ — đó là **quy ước của ứng dụng**, không phải các tên bắt buộc do HTML quy định.

### 3.2. Có `id` nhưng thiếu `name`

```html
<form action="/lien-he" method="post">
  <label for="sdt">Số điện thoại</label>
  <input id="sdt" type="tel" value="0900000000">
  <button type="submit">Gửi</button>
</form>
```

Ô điện thoại có nhãn và vẫn cho nhập, nhưng **không có `name`**, nên không tạo cặp dữ liệu mang số điện thoại trong danh sách gửi thông thường. Đây là một lỗi dễ gặp: người phát triển nhìn thấy ô và nghĩ nó phải tự xuất hiện trong request.

Sửa bằng `name`:

```html
<input id="sdt" name="so_dien_thoai" type="tel"
       value="0900000000">
```

Trường `name=""` rỗng cũng không tạo mục dữ liệu có tên hữu ích theo thuật toán gửi form thông thường. Hãy chọn tên rõ ràng, ổn định và phù hợp với backend.

## 4. Không phải mọi điều khiển trong DOM đều được gửi

HTML xây dựng danh sách các **entry** theo những quy tắc dành cho điều khiển được liên kết với form. Nhiều tài liệu gọi nôm na những điều khiển được xét là *successful controls*. Cách hiểu thực hành:

- Điều khiển phải thuộc về form đang gửi (nằm trong form hoặc được liên kết với form bằng cơ chế HTML).
- Điều khiển cần có tên `name` phù hợp, trừ một số ngoại lệ đặc biệt.
- Một điều khiển `disabled` thường **không** đóng góp dữ liệu.
- Checkbox hoặc radio chỉ đóng góp khi ở trạng thái **được chọn**.
- Nút gửi chỉ đóng góp dữ liệu khi **nút ấy là nút kích hoạt lần gửi**, và có tên phù hợp.
- Những điều khiển khác, như ô văn bản, có thể gửi **chuỗi rỗng** nếu chúng đủ điều kiện nhưng không có nội dung.

| Loại phần tử/trạng thái | Có tham gia dữ liệu gửi không? | Ghi chú |
| --- | --- | --- |
| `input type="text" name="ten"` đang có chữ | Có | Gửi giá trị hiện tại. |
| `input type="text" name="ten"` rỗng | Thường có | Entry `ten=` có giá trị chuỗi rỗng. |
| `input id="ten"` nhưng không có `name` | Không | `id` không thay cho `name`. |
| `input type="hidden" name="nguon"` | Có | Ẩn về giao diện nhưng vẫn đóng góp dữ liệu. |
| `input name="ma" readonly` | Có | Đọc được nhưng không sửa trực tiếp qua điều khiển. |
| `input name="ma" disabled` | Không | Bị vô hiệu hóa và bị loại khỏi dữ liệu. |
| Checkbox **được chọn** có `name` | Có | Dùng `value` hoặc mặc định `on`. |
| Checkbox **không chọn** | Không | Không tự gửi `false`. |
| Radio **được chọn** trong nhóm | Có | Thường chỉ một radio của nhóm đóng góp. |
| Radio **không chọn** | Không | Không tạo entry của radio đó. |
| `select name="vung"` | Có, tùy lựa chọn | Gửi giá trị `option` được chọn hợp lệ. |
| `textarea name="ghi_chu"` | Có | Gửi văn bản hiện tại, kể cả khi rỗng. |
| `button type="button"` | Không | Không phải nút gửi. |
| `button type="reset"` | Không | Đặt lại form, không gửi form. |
| `button type="submit" name="hanh_dong"` | Khi là nút gửi được kích hoạt | Có thể thêm `hanh_dong=...`. |
| `label`, `fieldset`, `legend` | Không trực tiếp | Chúng cung cấp ngữ nghĩa/cấu trúc, không phải entry dữ liệu. |

Đây là bảng khái quát cho các phần tử thông dụng. Một số loại chuyên biệt như `input type="image"` tạo dữ liệu tọa độ khi được dùng làm nút gửi, sẽ được nhắc ở phần nâng cao.

## 5. Trường văn bản: giá trị hiện tại quan trọng hơn `value` ban đầu

```html
<form action="/ghi-nhan" method="get">
  <label for="ho-ten">Họ tên</label>
  <input id="ho-ten" name="ho_ten" value="Nguyễn An">

  <label for="ghi-chu">Ghi chú ngắn</label>
  <input id="ghi-chu" name="ghi_chu">

  <button type="submit">Gửi</button>
</form>
```

Trước khi người dùng nhập, giá trị hiện tại của `ho_ten` là “Nguyễn An”; `ghi_chu` rỗng. Nếu người dùng sửa họ tên thành “Nguyễn Bình” rồi gửi form, dữ liệu phản ánh **giá trị mới**. Không phải lúc nào `getAttribute("value")` cũng cho biết nội dung đang hiển thị sau khi người dùng gõ.

Trong DOM:

```js
const input = document.querySelector("#ho-ten");

console.log(input.getAttribute("value"));
// "Nguyễn An" — thuộc tính ban đầu trong markup.

console.log(input.value);
// Giá trị hiện tại, có thể đã đổi thành "Nguyễn Bình".
```

### 5.1. Chuỗi rỗng không giống trường bị bỏ qua

```html
<input name="ghi_chu" value="">
```

Khi đủ điều kiện gửi, trường này có thể tạo entry:

```text
ghi_chu=
```

Trong khi đó:

```html
<input id="ghi-chu-khac" value="">
```

không có `name` nên không tạo entry tương ứng. Và:

```html
<input name="ghi_chu" value="abc" disabled>
```

bị loại khỏi dữ liệu vì `disabled`, không phải gửi `ghi_chu=abc`.

**Cẩn thận:** Các ràng buộc như `required` có thể ngăn **việc gửi form theo luồng mặc định** nếu một trường bắt buộc đang rỗng. Điều đó khác với quy tắc trường rỗng có thể tạo entry khi danh sách dữ liệu được xây dựng. Đừng kết luận mọi trường rỗng đều bị bỏ qua.

## 6. `disabled`, `readonly` và `hidden` là ba ý khác nhau

```html
<form action="/cap-nhat" method="post">
  <label for="ma-don">Mã đơn hàng</label>
  <input id="ma-don" name="ma_don"
         value="DH-1024" readonly>

  <label for="khuyen-mai">Mã khuyến mãi chưa khả dụng</label>
  <input id="khuyen-mai" name="khuyen_mai"
         value="TET" disabled>

  <input type="hidden" name="nguon" value="trang-web">
  <button type="submit">Cập nhật</button>
</form>
```

Khi gửi trong trạng thái này, phần dữ liệu từ ba input thường là:

```text
ma_don = DH-1024
nguon  = trang-web
```

Không có `khuyen_mai=TET` vì điều khiển bị `disabled`.

- `readonly` trên những loại input phù hợp giữ giá trị ở chế độ không cho người dùng sửa trực tiếp qua UI; trường vẫn có thể nhận focus và được gửi.
- `disabled` ngăn tương tác và **không đưa điều khiển vào dữ liệu gửi**. Các điều khiển trong một `fieldset disabled` cũng thường bị vô hiệu hóa, với ngoại lệ theo quy tắc phần `legend` đầu tiên.
- `input type="hidden"` **không hiện thành ô nhập** nhưng vẫn được gửi nếu có `name` và không bị vô hiệu hóa.
- Thuộc tính HTML `hidden` hoặc CSS `display: none` chỉ nói về hiển thị; **không tự tương đương** với `disabled` khi xét dữ liệu gửi.

### 6.1. Không coi `readonly` hoặc `hidden` là bảo mật

Người dùng có thể chỉnh request, DOM, JavaScript hoặc gửi một HTTP request khác mà không thông qua form. Dù input là `readonly` hay `hidden`, máy chủ **không được tin** giá trị này chỉ vì HTML đã đánh dấu như vậy. Với mã đơn, giá, vai trò tài khoản hoặc quyền thao tác, backend phải xác thực và kiểm tra lại theo dữ liệu đáng tin cậy.

## 7. Checkbox: không chọn nghĩa là không gửi cặp dữ liệu

```html
<form action="/tuy-chon" method="get">
  <label>
    <input type="checkbox" name="nhan_tin"
           value="co" checked>
    Nhận bản tin
  </label>

  <label>
    <input type="checkbox" name="goi_qua"
           value="co">
    Gói quà
  </label>

  <button type="submit">Lưu lựa chọn</button>
</form>
```

Trong trạng thái đầu của ví dụ:

- Checkbox `nhan_tin` đã chọn nên tạo `nhan_tin=co`.
- Checkbox `goi_qua` chưa chọn nên **không có entry `goi_qua`**.
- Trình duyệt không tự gửi `goi_qua=false` hoặc `goi_qua=0`.

### 7.1. Thiếu `value`, checkbox mặc định gửi `on`

```html
<label>
  <input type="checkbox" name="dong_y" checked>
  Tôi đồng ý
</label>
```

Khi được chọn, giá trị gửi sẽ là:

```text
dong_y=on
```

Từ `on` không phải giá trị boolean `true` của JavaScript. Nếu backend mong đợi `yes`, `1` hoặc `accepted` thì cần khai báo `value` tương ứng và thống nhất với cách diễn giải phía máy chủ.

### 7.2. Muốn biểu diễn cả trạng thái không chọn?

HTML không tự tạo entry cho checkbox bỏ chọn. Một cách xử lý phổ biến là để backend hiểu **không xuất hiện tên** là không chọn. Có hệ thống dùng thêm input ẩn cùng tên để cố gắng gửi mặc định, nhưng điều đó tạo **nhiều entry trùng tên khi checkbox được chọn**:

```html
<!-- Chỉ dùng khi backend đã quy định rõ cách xử lý tên trùng. -->
<input type="hidden" name="nhan_tin" value="khong">
<label>
  <input type="checkbox" name="nhan_tin" value="co">
  Nhận bản tin
</label>
```

Nếu checkbox được chọn, dữ liệu có thể gồm **cả** `nhan_tin=khong` và `nhan_tin=co`. Backend nào tự lấy giá trị đầu, giá trị cuối hoặc mảng là **hành vi của backend**, không do HTML quy định chung. Không áp dụng mẹo này tùy tiện.

### 7.3. Nhiều checkbox cùng tên

```html
<fieldset>
  <legend>Chủ đề muốn nhận</legend>

  <label>
    <input type="checkbox" name="chu_de" value="html" checked>
    HTML
  </label>
  <label>
    <input type="checkbox" name="chu_de" value="css" checked>
    CSS
  </label>
  <label>
    <input type="checkbox" name="chu_de" value="js">
    JavaScript
  </label>
</fieldset>
```

Hai checkbox đã chọn tạo:

```text
chu_de=html
chu_de=css
```

Đây là **hai entry khác nhau có cùng tên**, không phải một chuỗi `chu_de="html,css"` và không tự thêm dấu `[]` vào tên. Nếu hệ thống muốn `chu_de[]`, đó phải là tên được tác giả khai báo và backend hiểu như một quy ước riêng.

## 8. Radio: nhiều lựa chọn, thường chỉ một giá trị của nhóm

```html
<fieldset>
  <legend>Phương thức giao hàng</legend>

  <label>
    <input type="radio" name="giao_hang"
           value="tieu_chuan" checked>
    Tiêu chuẩn
  </label>
  <label>
    <input type="radio" name="giao_hang"
           value="nhanh">
    Giao nhanh
  </label>
</fieldset>
```

Hai radio cùng `name="giao_hang"` trong cùng ngữ cảnh nhóm là những lựa chọn loại trừ nhau. Chỉ radio đang **checked** đóng góp dữ liệu:

```text
giao_hang=tieu_chuan
```

Nếu người dùng chuyển sang “Giao nhanh”, entry trở thành `giao_hang=nhanh`. Nếu không có radio nào được chọn, thường **không có entry** cho nhóm này. Có thể dùng `required` phù hợp nếu người dùng buộc phải chọn trước khi gửi.

### 8.1. Vì sao không gán tên riêng cho từng radio?

```html
<!-- Không phù hợp nếu mong muốn một nhóm lựa chọn loại trừ. -->
<input type="radio" name="giao_tieu_chuan" value="co">
<input type="radio" name="giao_nhanh" value="co">
```

Hai phần tử không cùng tên nên không tạo đúng nhóm lựa chọn loại trừ mà tác giả thường mong đợi. Hãy đặt **cùng `name`, giá trị `value` khác nhau** và gắn `label` rõ cho từng lựa chọn.

## 9. `select` và `option`: gửi giá trị của lựa chọn, không phải luôn gửi chữ hiển thị

```html
<label for="khu-vuc">Khu vực nhận hàng</label>
<select id="khu-vuc" name="khu_vuc">
  <option value="hn">Hà Nội</option>
  <option value="hcm" selected>TP. Hồ Chí Minh</option>
  <option value="dn">Đà Nẵng</option>
</select>
```

Trong trạng thái ban đầu, phần tử tạo:

```text
khu_vuc=hcm
```

Không phải `khu_vuc=TP. Hồ Chí Minh` vì `option` được chọn có `value="hcm"`. Nội dung hiển thị là nhãn cho người dùng; `value` là dữ liệu của lựa chọn.

Nếu một `option` **không có thuộc tính `value`**, giá trị của nó thường được lấy từ nội dung văn bản của option theo quy tắc HTML:

```html
<select name="muc_do">
  <option>Cơ bản</option>
  <option selected>Nâng cao</option>
</select>
```

Ở đây, lựa chọn ban đầu có giá trị gửi là `Nâng cao`. Với ứng dụng thực tế, khai báo `value` ngắn và ổn định thường dễ quản lý hơn việc phụ thuộc bản dịch của nhãn.

### 9.1. `select multiple` có thể tạo nhiều entry cùng tên

```html
<label for="ngon-ngu">Ngôn ngữ đã học</label>
<select id="ngon-ngu" name="ngon_ngu" multiple size="3">
  <option value="vi" selected>Tiếng Việt</option>
  <option value="en" selected>Tiếng Anh</option>
  <option value="fr">Tiếng Pháp</option>
</select>
```

Hai lựa chọn được chọn tạo:

```text
ngon_ngu=vi
ngon_ngu=en
```

Nếu không chọn mục nào trong một `select multiple` thì thông thường không có entry cho tên đó. Một `select` bình thường chỉ cho một lựa chọn tại một thời điểm. Các `option disabled` không được gửi như lựa chọn hợp lệ; cần kiểm tra cấu trúc nhóm lựa chọn để không làm mất dữ liệu mong muốn.

## 10. `textarea`: văn bản bên trong và giá trị hiện tại

`textarea` không dùng thuộc tính `value` để đặt nội dung ban đầu như nhiều input. Văn bản ban đầu nằm **giữa thẻ mở và thẻ đóng**:

```html
<label for="loi-nhan">Lời nhắn cho cửa hàng</label>
<textarea id="loi-nhan" name="loi_nhan" rows="4">Giao giờ hành chính</textarea>
```

Nếu người dùng nhập thêm nội dung, giá trị gửi là **văn bản hiện tại** của ô:

```js
const textarea = document.querySelector("#loi-nhan");

console.log(textarea.value);
// Giá trị hiện tại, có thể khác nội dung ban đầu.
```

Không nhầm `textarea.value` trong DOM với một thuộc tính HTML `value="..."` trên thẻ `textarea`. Nếu biểu mẫu gửi nhiều dòng, quy tắc chuẩn hóa xuống dòng của dữ liệu form có thể ảnh hưởng cách biểu diễn byte khi mã hóa. Đừng dựa vào việc Enter trong textarea sẽ tự biến thành nhiều trường; toàn bộ nội dung vẫn thuộc **một tên `loi_nhan`**.

Một textarea trống nhưng có `name` và không `disabled` có thể tạo `loi_nhan=` — tương tự ô nhập văn bản rỗng.

## 11. Nút gửi có thể đóng góp thêm `name` và `value`

Một form có thể có nhiều nút gửi để người dùng chọn hành động:

```html
<form action="/bai-viet/xu-ly" method="post">
  <label for="tieu-de">Tiêu đề</label>
  <input id="tieu-de" name="tieu_de" value="Bài học HTML" required>

  <button type="submit" name="hanh_dong" value="luu_nhap">
    Lưu nháp
  </button>

  <button type="submit" name="hanh_dong" value="xuat_ban">
    Xuất bản
  </button>
</form>
```

Nếu người dùng kích hoạt **Lưu nháp**, các entry bao gồm:

```text
tieu_de=Bài học HTML
hanh_dong=luu_nhap
```

Nếu kích hoạt **Xuất bản**, mục `hanh_dong` thay bằng `xuat_ban`. Trình duyệt không gửi đồng thời hai nút chỉ vì cả hai nằm trong form.

Nếu nút gửi **không có `name`**, nó vẫn gửi được form nhưng không tự tạo entry riêng cho nội dung chữ trên nút:

```html
<button type="submit">Gửi yêu cầu</button>
```

Không có tham số tên “Gửi yêu cầu” tự phát sinh. Văn bản nằm giữa hai thẻ `button` là **tên hiển thị/tiếp cận**, không phải một giá trị form nếu tác giả không khai báo `name`/`value` phù hợp.

### 11.1. Một số thuộc tính của nút gửi có thể ghi đè form

```html
<form action="/noi-dung/luu" method="post">
  <label for="noi-dung">Nội dung</label>
  <textarea id="noi-dung" name="noi_dung" required></textarea>

  <button type="submit">Lưu</button>
  <button type="submit"
          formaction="/noi-dung/xem-truoc"
          formmethod="get">
    Xem trước
  </button>
</form>
```

Khi người dùng kích hoạt nút Xem trước, `formaction` và `formmethod` trên **nút gửi** có thể ghi đè `action` và `method` của form cho lần gửi đó. Vì vậy, khi kiểm tra dữ liệu gửi, hãy xem **cả form lẫn nút đã kích hoạt**.

### 11.2. Khi Enter gửi form, nút nào là submitter?

Trình duyệt có những quy tắc **implicit submission** khi người dùng nhấn Enter trong ô nhập và biểu mẫu có nút gửi mặc định. Không nên tự suy luận “Enter luôn gửi nút đầu” mà bỏ qua cấu trúc form, trạng thái disabled hay quy tắc trình duyệt. Hãy kiểm tra bằng bàn phím và DevTools trên form thực tế.

Để giảm nhầm lẫn, đặt `type="submit"` cho nút gửi, `type="button"` cho nút xử lý tại chỗ và dùng nhãn nút thể hiện rõ hành động.

## 12. `GET`, `POST` và `enctype`: cùng dữ liệu có thể được mã hóa khác nhau

Sau khi xác định danh sách entry, trình duyệt quyết định **cách mã hóa và vị trí gửi dữ liệu** theo form, nút gửi và giao thức.

### 12.1. `method="get"`: dữ liệu nằm trong query của URL

```html
<form action="/tim-kiem" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" value="HTML ngữ nghĩa">

  <label for="lang">Ngôn ngữ</label>
  <select id="lang" name="lang">
    <option value="vi" selected>Tiếng Việt</option>
    <option value="en">Tiếng Anh</option>
  </select>

  <button type="submit">Tìm kiếm</button>
</form>
```

Trong trạng thái ban đầu, URL gửi có thể là:

```text
/tim-kiem?q=HTML+ng%E1%BB%AF+ngh%C4%A9a&lang=vi
```

Đó là nội dung query theo dạng `application/x-www-form-urlencoded`. Trình duyệt mã hóa các ký tự để URL có thể truyền đi; dấu `&` phân tách các cặp, `=` phân cách tên và giá trị.

**Phù hợp với GET:** tìm kiếm, lọc, sắp xếp hoặc các thao tác truy vấn có thể chia sẻ URL và không dự kiến làm thay đổi trạng thái máy chủ.

**Không nên dùng GET cho dữ liệu nhạy cảm** như mật khẩu, token bí mật hoặc thông tin cá nhân không cần thiết trong URL: query có thể xuất hiện trong lịch sử, log, bookmark, ảnh chụp màn hình hoặc những nơi khác. HTTPS bảo vệ kết nối nhưng **không làm query biến mất** khỏi URL.

### 12.2. `method="post"`: dữ liệu nằm trong phần thân yêu cầu

```html
<form action="/dang-ky" method="post">
  <label for="ho-ten-dk">Họ tên</label>
  <input id="ho-ten-dk" name="ho_ten" required>

  <button type="submit">Đăng ký</button>
</form>
```

Với POST thông thường, các entry được mã hóa trong **request body**. Nếu không khai báo `enctype`, dạng mặc định cho biểu mẫu POST thường là `application/x-www-form-urlencoded`.

Ví dụ giá trị `ho_ten=Minh Anh` có thể tạo body:

```text
ho_ten=Minh+Anh
```

POST **không tự bảo đảm an toàn**: vẫn phải dùng HTTPS, xác thực/ủy quyền, kiểm tra dữ liệu phía máy chủ và bảo vệ chống các yêu cầu giả mạo khi phù hợp. Dữ liệu có thể bị ghi log sai cách hoặc lộ nếu ứng dụng triển khai không cẩn thận.

### 12.3. Các dạng mã hóa thường gặp

| `enctype` | Dùng khi nào? | Lưu ý |
| --- | --- | --- |
| `application/x-www-form-urlencoded` | Mặc định phù hợp cho các trường văn bản và lựa chọn thông thường. | Mã hóa tên/giá trị thành dạng phân tách bởi `&`; dấu cách thường là `+`. |
| `multipart/form-data` | Đặc biệt cần thiết khi gửi tệp qua form HTML. | Mỗi entry nằm trong một phần (*part*) với boundary; dữ liệu có thể gồm tệp nhị phân. |
| `text/plain` | Một số tình huống đặc biệt và thử nghiệm. | Không phù hợp làm cách gửi chuẩn cho ứng dụng vì cách phân tách dữ liệu kém chắc chắn. |

`enctype` có ý nghĩa chủ yếu khi form gửi bằng `POST`. Với `GET`, phần dữ liệu thông thường nằm trong query URL; thêm `enctype="multipart/form-data"` không biến GET thành yêu cầu gửi tệp bằng body.

**Quan trọng:** `method`/`enctype` không quyết định điều khiển nào hợp lệ để tham gia trước bước mã hóa. Chúng quyết định **cách gửi danh sách dữ liệu đã được xây dựng**.

## 13. Nhiều entry cùng `name`: dữ liệu là danh sách, không nhất thiết là một object đơn trị

Với form:

```html
<form action="/chu-de" method="get">
  <label>
    <input type="checkbox" name="chu_de" value="html" checked>
    HTML
  </label>
  <label>
    <input type="checkbox" name="chu_de" value="css" checked>
    CSS
  </label>
  <label>
    <input type="checkbox" name="chu_de" value="js">
    JavaScript
  </label>

  <button type="submit">Lọc</button>
</form>
```

Query có thể là:

```text
?chu_de=html&chu_de=css
```

Đây là hai entry `chu_de`, không phải JSON như:

```json
{"chu_de": ["html", "css"]}
```

Một backend **có thể** chuyển đổi các giá trị trùng tên thành mảng, nhưng cách đọc mặc định khác nhau giữa ngôn ngữ, framework và thư viện. Có nơi lấy mục đầu, nơi lấy mục cuối, nơi trả toàn bộ các giá trị. Vì vậy:

1. Thống nhất tên trường giữa HTML và backend.
2. Kiểm tra xem backend đọc một hay nhiều giá trị.
3. Không giả định tự động thêm `[]` hoặc tự gộp bằng dấu phẩy.
4. Nếu thứ tự có ý nghĩa nghiệp vụ, xác định rõ cách hệ thống xử lý, không chỉ suy từ cách hiển thị.

Trong JavaScript:

```js
const query = new URLSearchParams("chu_de=html&chu_de=css");

console.log(query.get("chu_de"));    // "html"
console.log(query.getAll("chu_de")); // ["html", "css"]
```

`get()` chỉ lấy một giá trị phù hợp; `getAll()` giữ danh sách giá trị theo thứ tự có trong chuỗi query. Đây là một lý do cần suy nghĩ theo **danh sách entry**, không phải object chỉ có một giá trị cho mỗi khóa.

## 14. Tệp tải lên: `input type="file"` và `multipart/form-data`

Trường tệp đưa vào dữ liệu biểu mẫu một loại giá trị khác với chuỗi văn bản thông thường:

```html
<form action="/tai-lieu/tai-len"
      method="post"
      enctype="multipart/form-data">
  <label for="tep-dinh-kem">Tệp đính kèm</label>
  <input
    id="tep-dinh-kem"
    name="tep"
    type="file"
    accept=".pdf,image/png,image/jpeg">

  <button type="submit">Tải tệp lên</button>
</form>
```

Điểm cần nhớ:

- `name="tep"` xác định tên trường được gửi; `id` chỉ hỗ trợ nhãn/DOM.
- `multipart/form-data` cho phép truyền dữ liệu tệp trong các part. Với form upload HTML thông thường, đây là lựa chọn thích hợp.
- `accept` gợi ý loại tệp nên chọn trong giao diện, **không phải cơ chế bảo mật**. Backend vẫn cần kiểm tra tệp thật, kích thước, định dạng và quyền truy cập.
- `input type="file" multiple` có thể đóng góp **nhiều tệp có cùng `name`**.
- JavaScript nhìn thấy các giá trị tệp dưới dạng đối tượng `File` trong `FormData`, không phải lúc nào cũng là một chuỗi.

Khi dùng `fetch` với một đối tượng `FormData`, **không tự đặt thủ công header `Content-Type: multipart/form-data` mà thiếu boundary**. Trình duyệt cần tạo header cùng boundary phù hợp với phần thân request.

### 14.1. FormData với tệp

```js
const form = document.querySelector("form");
const data = new FormData(form);

for (const [name, value] of data.entries()) {
  if (value instanceof File) {
    console.log(name, value.name, value.size, value.type);
  } else {
    console.log(name, value);
  }
}
```

Ví dụ này đọc dữ liệu form **tại thời điểm gọi**, không tự gửi yêu cầu mạng. Nó là công cụ kiểm tra rất hữu ích trước khi triển khai logic gửi bằng JavaScript.

## 15. `FormData`: quan sát chính xác dữ liệu mà không gửi request

Giả sử có form sau:

```html
<form id="preferences" action="/luu-tuy-chon" method="post">
  <label for="ten">Họ tên</label>
  <input id="ten" name="ho_ten" value="Minh Anh">

  <label>
    <input name="chu_de" type="checkbox"
           value="html" checked>
    HTML
  </label>
  <label>
    <input name="chu_de" type="checkbox"
           value="css" checked>
    CSS
  </label>

  <input name="khong_gui" value="bo_qua" disabled>
  <input type="hidden" name="nguon" value="web">

  <button id="save-preferences" type="submit"
          name="hanh_dong" value="luu">
    Lưu
  </button>
</form>
```

Đọc dữ liệu từ DOM:

```js
const form = document.querySelector("#preferences");
const entries = new FormData(form);

console.log([...entries.entries()]);
// [
//   ["ho_ten", "Minh Anh"],
//   ["chu_de", "html"],
//   ["chu_de", "css"],
//   ["nguon", "web"]
// ]
```

Ở đây **không có** `khong_gui` vì input bị `disabled`. Đồng thời **không có** `hanh_dong=luu`, bởi `new FormData(form)` không chỉ định nút gửi nào là submitter.

Trong các trình duyệt hỗ trợ constructor hai đối số, có thể nêu nút gửi cụ thể:

```js
const button = document.querySelector("#save-preferences");
const withSubmitter = new FormData(form, button);

console.log(withSubmitter.get("hanh_dong"));
// "luu"
```

Kết quả này phản ánh sự khác biệt giữa “xem những điều khiển của form” và “gửi form bằng **nút cụ thể**”. Khi sử dụng API trên môi trường cũ, kiểm tra hỗ trợ trình duyệt mục tiêu.

### 15.1. `get()`, `getAll()`, `has()` và `entries()`

```js
console.log(entries.get("ho_ten"));      // "Minh Anh"
console.log(entries.getAll("chu_de"));  // ["html", "css"]
console.log(entries.has("khong_gui"));  // false
console.log([...entries.entries()]);    // Danh sách name/value.
```

`FormData` giữ các mục theo dạng có thể có **nhiều tên trùng**. Tránh dùng cách chuyển thẳng qua `Object.fromEntries(entries)` nếu muốn giữ toàn bộ các giá trị trùng tên, vì object chỉ có một thuộc tính cho mỗi khóa.

### 15.2. `requestSubmit()` khác `submit()`

```js
const form = document.querySelector("#preferences");
const saveButton = document.querySelector("#save-preferences");

// Mô phỏng hành vi gửi theo nút, gồm quy trình kiểm tra hợp lệ
// và sự kiện submit theo những quy tắc thông thường:
form.requestSubmit(saveButton);

// Không dùng bừa để thay thế:
// form.submit(); // Bỏ qua kiểm tra hợp lệ và sự kiện submit thông thường.
```

`requestSubmit()` hữu ích khi cần kích hoạt quy trình gửi gốc có nút cụ thể; còn `submit()` trực tiếp có những khác biệt quan trọng, trong đó thường bỏ qua constraint validation và sự kiện `submit`. Không cần dùng JavaScript chỉ để form cơ bản có thể gửi — `button type="submit"` đã làm việc đó.

### 15.3. Không nhầm `FormData` với `URLSearchParams`

```js
const form = document.querySelector("#preferences");
const data = new FormData(form);

// Thích hợp với form chỉ có các entry chuỗi:
const query = new URLSearchParams(data);
console.log(query.toString());
```

`URLSearchParams` mã hóa các chuỗi thành query, **không** bảo toàn nội dung tệp nhị phân trong `FormData`. Nếu dữ liệu có `File`, không dùng đoạn chuyển đổi này để tải tệp lên. Hãy gửi `FormData` đúng cách bằng form HTML hoặc API phù hợp.

## 16. Một ví dụ hoàn chỉnh: biểu mẫu yêu cầu hỗ trợ

Mẫu này thể hiện nhiều loại dữ liệu mà trình duyệt có thể gửi. Đường dẫn `/ho-tro/tao-yeu-cau` được giả định do máy chủ triển khai; HTML không tự tạo endpoint.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Gửi yêu cầu hỗ trợ</title>
  </head>
  <body>
    <main>
      <h1>Gửi yêu cầu hỗ trợ</h1>
      <p>
        Điền thông tin cần thiết. Các trường bắt buộc
        được trình duyệt kiểm tra ở mức cơ bản.
      </p>

      <form action="/ho-tro/tao-yeu-cau" method="post">
        <fieldset>
          <legend>Thông tin người gửi</legend>

          <p>
            <label for="customer">Họ tên</label>
            <input id="customer" name="ho_ten"
                   autocomplete="name" required>
          </p>

          <p>
            <label for="email">Email</label>
            <input id="email" name="email"
                   type="email" autocomplete="email" required>
          </p>
        </fieldset>

        <fieldset>
          <legend>Loại yêu cầu</legend>

          <label>
            <input type="radio" name="loai"
                   value="don_hang" checked>
            Hỗ trợ đơn hàng
          </label>

          <label>
            <input type="radio" name="loai"
                   value="tai_khoan">
            Hỗ trợ tài khoản
          </label>
        </fieldset>

        <fieldset>
          <legend>Phương thức phản hồi phù hợp</legend>

          <label>
            <input type="checkbox" name="kenh"
                   value="email" checked>
            Email
          </label>

          <label>
            <input type="checkbox" name="kenh"
                   value="dien_thoai">
            Điện thoại
          </label>
        </fieldset>

        <p>
          <label for="uu-tien">Mức độ ưu tiên</label>
          <select id="uu-tien" name="uu_tien">
            <option value="binh_thuong" selected>Bình thường</option>
            <option value="cao">Cao</option>
          </select>
        </p>

        <p>
          <label for="noi-dung">Nội dung yêu cầu</label>
          <textarea id="noi-dung" name="noi_dung"
                    rows="5" required></textarea>
        </p>

        <input type="hidden" name="kenh_den" value="website">

        <p>
          <button type="submit"
                  name="hanh_dong" value="tao_yeu_cau">
            Gửi yêu cầu
          </button>
        </p>
      </form>
    </main>
  </body>
</html>
```

### 16.1. Trình duyệt có thể gửi những entry nào?

Giả sử người dùng điền:

- `ho_ten` = `Nguyễn An`.
- `email` = `an@example.com`.
- Giữ lựa chọn radio “Hỗ trợ đơn hàng”.
- Chọn thêm checkbox “Điện thoại” (checkbox Email vẫn được chọn).
- Giữ mức ưu tiên “Bình thường”.
- `noi_dung` = `Tôi cần kiểm tra tiến độ giao hàng.`.
- Kích hoạt nút **Gửi yêu cầu**.

Danh sách entry theo thứ tự điều khiển phù hợp trong form:

| Tên gửi | Giá trị |
| --- | --- |
| `ho_ten` | `Nguyễn An` |
| `email` | `an@example.com` |
| `loai` | `don_hang` |
| `kenh` | `email` |
| `kenh` | `dien_thoai` |
| `uu_tien` | `binh_thuong` |
| `noi_dung` | `Tôi cần kiểm tra tiến độ giao hàng.` |
| `kenh_den` | `website` |
| `hanh_dong` | `tao_yeu_cau` |

Vì dùng POST mặc định, trình duyệt mã hóa dữ liệu trong body dưới dạng `application/x-www-form-urlencoded`, trừ khi form hoặc submitter có cấu hình khác. Hai entry `kenh` **vẫn là hai giá trị**, không tự chuyển thành một chuỗi. Backend cần đọc nhiều giá trị nếu nghiệp vụ cho phép nhiều kênh.

### 16.2. HTML đã giải quyết được gì và chưa giải quyết được gì?

HTML giúp:

1. Gắn nhãn trường nhập qua `label` và `fieldset`/`legend`.
2. Tạo các điều khiển gốc có thể dùng bằng bàn phím.
3. Tự thực hiện kiểm tra đơn giản bằng `required` và `type="email"`.
4. Tạo danh sách tên–giá trị, mã hóa và gửi request khi nhấn nút.
5. Giữ cấu trúc và tác vụ cơ bản khi JavaScript không chạy.

HTML **không tự** xác thực danh tính người gửi, chống spam, ngăn SQL injection, cấp quyền xem đơn hàng, gửi email xác nhận hoặc lưu yêu cầu trong cơ sở dữ liệu. Phần đó phải được thiết kế ở máy chủ và các hệ thống liên quan.

## 17. Một số ngoại lệ và cơ chế nâng cao

### 17.1. Điều khiển nằm ngoài `form` vẫn có thể thuộc về form

```html
<form id="dat-hang" action="/don-hang" method="post">
  <label for="ghi-chu">Ghi chú</label>
  <input id="ghi-chu" name="ghi_chu" value="Giao chiều">
</form>

<button type="submit"
        form="dat-hang"
        name="hanh_dong"
        value="xac_nhan">
  Xác nhận
</button>
```

Nút ở **ngoài** form vẫn có thể liên kết với form bằng `form="dat-hang"`; khi được kích hoạt, nó gửi dữ liệu của form và có thể thêm `hanh_dong=xac_nhan`. Vì thế, “chỉ xét các phần tử nằm giữa `<form>` và `</form>`” là cách nói **quá đơn giản**.

Đừng chỉ kiểm tra DOM theo quan hệ cha-con mà bỏ qua cơ chế liên kết form. Đồng thời, cần giữ thứ tự hiển thị và thao tác bằng bàn phím hợp lý; nút ở xa form có thể gây khó hiểu cho người dùng.

### 17.2. `input type="image"` có hành vi đặc biệt

```html
<form action="/ban-do/chon" method="get">
  <input type="image"
         name="diem"
         src="/images/ban-do-minh-hoa.png"
         alt="Chọn vị trí trên bản đồ"
         width="300" height="200">
</form>
```

Khi dùng làm nút gửi bằng cách kích hoạt trên ảnh, loại input này có cơ chế gửi **tọa độ** với những tên gắn hậu tố như `diem.x` và `diem.y` theo quy tắc HTML, không giống một input văn bản bình thường. Đây là trường hợp chuyên biệt; nếu mục đích chỉ là gửi biểu mẫu, hãy dùng `button type="submit"` dễ hiểu hơn.

### 17.3. Phần tử `output` không phải một trường dữ liệu gửi

```html
<p>
  <label for="so-luong">Số lượng</label>
  <input id="so-luong" name="so_luong" type="number"
         min="1" value="2">
  <output id="tong-tien" for="so-luong">200.000 đ</output>
</p>
```

`output` thể hiện kết quả tính toán/hiển thị; nó không tự tạo entry `tong-tien` khi gửi form. Giá, tổng tiền hoặc kết quả tính quan trọng cần được **máy chủ tính/kiểm chứng lại** theo dữ liệu đáng tin cậy, không lấy một giá trị do trình khách khai báo làm quyết định cuối cùng.

### 17.4. Định dạng dữ liệu theo `type` không đồng nghĩa kiểu dữ liệu trên máy chủ

```html
<input type="number" name="so_luong" value="2">
<input type="date" name="ngay_hen" value="2026-12-20">
```

Trong cơ chế form thông thường, các giá trị gửi đi được biểu diễn theo định dạng chuỗi phù hợp; backend cần phân tích:

- `so_luong=2` là ký tự biểu diễn số, không tự biến thành kiểu integer đáng tin cậy.
- `ngay_hen=2026-12-20` có định dạng ngày, nhưng backend vẫn cần kiểm tra tính hợp lệ và quy tắc nghiệp vụ (ví dụ không cho hẹn quá khứ).

Đừng tin rằng chọn `type="number"` hay `type="date"` đã đủ để bảo vệ xử lý dữ liệu phía máy chủ.

## 18. Kiểm tra dữ liệu gửi trong trình duyệt

### Bước 1 — Kiểm tra tên trường trong HTML

Mở **DevTools → Elements** và kiểm tra từng điều khiển:

- Có `name` đúng như backend mong đợi không?
- `id` được dùng cho nhãn, có bị nhầm thành tên dữ liệu không?
- Checkbox/radio đang checked hay unchecked?
- Có `disabled`/`readonly`/`hidden` hoặc `fieldset disabled` không?
- Với `select`, `option` nào đang được chọn và `value` của nó là gì?
- Form có nhiều nút gửi hay nút ở ngoài được liên kết bằng `form` không?

### Bước 2 — Dự đoán trước những cặp dữ liệu

Trước khi nhấn Gửi, hãy viết một bảng gồm **tên**, **giá trị hiện tại**, **có được gửi không** và **lý do**. Đánh dấu những trường không có `name`, checkbox không chọn, điều khiển disabled và các nút submit không được kích hoạt.

### Bước 3 — Quan sát bằng `FormData`

Với form có `id="my-form"`:

```js
const form = document.querySelector("#my-form");
const data = new FormData(form);

for (const [name, value] of data) {
  console.log(name, value);
}
```

Nếu form có nhiều nút gửi, để kiểm tra chính xác dữ liệu của một nút cụ thể, hãy dùng `new FormData(form, submitter)` ở trình duyệt hỗ trợ. Cũng có thể quan sát sự kiện `submit` và `event.submitter` khi kiểm thử JavaScript, nhưng đừng sửa hành vi gốc của form chỉ để ghi log trong sản phẩm.

### Bước 4 — Dùng tab Network để xác nhận request thực

1. Mở **Network** trước khi nhấn nút gửi.
2. Gửi form tới endpoint thử nghiệm phù hợp (không dùng thông tin nhạy cảm).
3. Chọn request rồi kiểm tra URL, phương thức GET/POST, query string, nội dung body và `Content-Type` theo giao diện DevTools.
4. Đối chiếu từng cặp với danh sách dự đoán, đặc biệt là tên trùng, submitter và trường không chọn.
5. Kiểm tra phản hồi của máy chủ: `400`, `403`, `404` hoặc kết quả thành công thuộc logic backend; mã HTML không bảo đảm route có tồn tại.

**An toàn khi kiểm thử:** Không gửi dữ liệu thật của người dùng đến URL demo không kiểm soát. Các đường dẫn trong bài là ví dụ; hãy dùng môi trường thử nghiệm mà bạn quản lý.

### Bước 5 — Thử không có CSS hoặc JavaScript

Vô hiệu hóa CSS, sau đó JavaScript:

- Nhãn và nhóm trường vẫn hiểu được nhờ `label`, `fieldset`, `legend`.
- Người dùng có thể Tab qua trường và nút gửi.
- Form có `action`/`method` hợp lệ và backend tương ứng vẫn gửi được bằng cơ chế trình duyệt.
- Nếu form chỉ có nút `type="button"` và phụ thuộc sự kiện click bằng JavaScript để gửi thì không có cùng dự phòng với nút `type="submit"`.

## 19. Các lỗi thường gặp

| Lỗi hoặc ngộ nhận | Hệ quả | Cách sửa |
| --- | --- | --- |
| Có `id` nhưng thiếu `name` | Giá trị nhập không xuất hiện trong dữ liệu gửi. | Khai báo `name` phù hợp với backend. |
| Nhầm chữ của `label` là tên dữ liệu | Máy chủ không nhận được khóa mong đợi. | Phân biệt `label for`, `input id` và `input name`. |
| Nghĩ `value` trong markup luôn là giá trị gửi | Người dùng có thể sửa giá trị hiện tại. | Kiểm tra `input.value` và request thật. |
| Nghĩ checkbox không chọn gửi `false` | Backend có thể không thấy tên trường. | Diễn giải việc thiếu entry hoặc dùng quy ước đã thống nhất. |
| Bỏ `value` trên checkbox | Checkbox checked thường gửi `on`. | Đặt `value` có ý nghĩa như `yes` hoặc `1`. |
| Đặt `name` khác nhau cho mỗi radio muốn cùng nhóm | Không còn nhóm lựa chọn loại trừ đúng mong muốn. | Cùng `name`, khác `value`, gắn nhãn. |
| Nghĩ `select` luôn gửi chữ người dùng thấy | Có thể gửi `option value` khác nhãn. | Kiểm tra thuộc tính `value` của `option` được chọn. |
| Dùng `value` trên `textarea` để đặt nội dung ban đầu | Không đúng cách khai báo giá trị ban đầu. | Đặt nội dung giữa `<textarea>` và `</textarea>`. |
| Dùng `disabled` cho mã cần gửi | Trường bị loại khỏi entry list. | Cân nhắc `readonly` khi phù hợp; vẫn xác minh ở máy chủ. |
| Nghĩ CSS `display:none` làm trường không được gửi | Trường có thể vẫn nằm trong dữ liệu. | Dùng cơ chế trạng thái đúng, không lấy CSS làm điều kiện dữ liệu. |
| Nghĩ hidden input là dữ liệu đáng tin | Trình khách có thể sửa request. | Máy chủ xác thực và tính lại giá trị quan trọng. |
| Nghĩ mọi nút submit đều được gửi | Chỉ submitter phù hợp mới thêm entry của nút. | Quan sát nút được kích hoạt và `FormData(form, submitter)`. |
| Dùng `Object.fromEntries(FormData)` cho nhiều checkbox cùng tên | Có thể mất những giá trị trùng tên. | Dùng `getAll()` hoặc xử lý danh sách entry. |
| Dùng form GET cho mật khẩu | Thông tin nằm trong URL/query. | Dùng luồng đăng nhập an toàn qua HTTPS, phương thức phù hợp và backend bảo vệ dữ liệu. |
| Thiếu `enctype="multipart/form-data"` khi tải tệp | Nội dung tệp không được gửi theo cách upload dự kiến. | Dùng POST multipart và kiểm tra backend. |
| Cho rằng `required` thay kiểm tra backend | Yêu cầu có thể được gửi ngoài trình duyệt. | Xác thực dữ liệu phía máy chủ. |
| Cho rằng form action tồn tại là endpoint đã hoạt động | Có thể nhận 404 hoặc không xử lý dữ liệu. | Triển khai và kiểm tra route thực tế. |

## 20. Bài thực hành: dự đoán chính xác dữ liệu gửi

### 20.1. Đề bài

Một trang đăng ký nhận bản tin sử dụng form sau. Giả định người dùng **không thay đổi** các giá trị và nhấn nút **Đăng ký** (không nhấn nút Xem trước). Máy chủ có route `/dang-ky`.

```html
<form action="/dang-ky" method="get">
  <p>
    <label for="ten">Họ tên</label>
    <input id="ten" name="ten" value="Minh Anh">
  </p>

  <p>
    <label for="email">Email (có thể để trống trong ví dụ)</label>
    <input id="email" name="email" type="email" value="">
  </p>

  <fieldset>
    <legend>Chủ đề quan tâm</legend>
    <label>
      <input type="checkbox" name="chu_de" value="html" checked>
      HTML
    </label>
    <label>
      <input type="checkbox" name="chu_de" value="css" checked>
      CSS
    </label>
    <label>
      <input type="checkbox" name="chu_de" value="js">
      JavaScript
    </label>
  </fieldset>

  <p>
    <label for="cap-do">Cấp độ</label>
    <select id="cap-do" name="cap_do">
      <option value="co_ban">Cơ bản</option>
      <option value="nang_cao" selected>Nâng cao</option>
    </select>
  </p>

  <p>
    <label for="ghi-chu">Ghi chú</label>
    <textarea id="ghi-chu" name="ghi_chu"></textarea>
  </p>

  <p>
    <label for="ma-gioi-thieu">Mã giới thiệu bị vô hiệu hóa</label>
    <input id="ma-gioi-thieu" name="ma_gioi_thieu"
           value="ABC123" disabled>
  </p>

  <input type="hidden" name="nguon" value="khoa_html">

  <button type="submit" name="hanh_dong" value="dang_ky">
    Đăng ký
  </button>
  <button type="submit" name="hanh_dong" value="xem_truoc">
    Xem trước
  </button>
</form>
```

**Nhiệm vụ:**

1. Lập bảng tất cả các entry được gửi, đúng **tên**, **giá trị** và thứ tự.
2. Nêu tên những điều khiển **không** tạo entry, kèm lý do.
3. Viết query string sau khi mã hóa trong trường hợp GET như đề bài.
4. Nếu người dùng bỏ chọn checkbox CSS, query thay đổi ra sao?
5. Nếu người dùng kích hoạt nút **Xem trước**, entry `hanh_dong` trở thành gì?
6. Nếu đổi `method="get"` thành `method="post"` nhưng không đổi các điều khiển, phần nào của request thay đổi?
7. Sửa thuộc tính cần thiết để có thể gửi mã giới thiệu `ma_gioi_thieu` mà vẫn không cho người dùng sửa trực tiếp bằng giao diện. Giải thích vì sao backend vẫn phải xác thực mã này.
8. Viết đoạn JavaScript dùng `FormData` và `getAll("chu_de")` để kiểm tra hai chủ đề đang được chọn.

### 20.2. Tự đối chiếu phần dữ liệu

Khi nhấn **Đăng ký**, danh sách entry theo thứ tự là:

| Thứ tự | Tên | Giá trị | Nguồn |
| --- | --- | --- | --- |
| 1 | `ten` | `Minh Anh` | Input văn bản. |
| 2 | `email` | Chuỗi rỗng | Input có tên nhưng chưa nhập. |
| 3 | `chu_de` | `html` | Checkbox được chọn. |
| 4 | `chu_de` | `css` | Checkbox được chọn. |
| 5 | `cap_do` | `nang_cao` | `option` được chọn. |
| 6 | `ghi_chu` | Chuỗi rỗng | `textarea` đang trống. |
| 7 | `nguon` | `khoa_html` | Hidden input. |
| 8 | `hanh_dong` | `dang_ky` | Nút gửi được kích hoạt. |

Những điều khiển **không** tạo entry:

- Checkbox JavaScript không được chọn, nên không có `chu_de=js`.
- Input `ma_gioi_thieu` bị `disabled`, nên không có `ma_gioi_thieu=ABC123`.
- Nút **Xem trước** không được kích hoạt, nên không có `hanh_dong=xem_truoc`.
- Các `label` và `legend` chỉ làm rõ nội dung, không tạo entry riêng.

Query string kỳ vọng:

```text
?ten=Minh+Anh&email=&chu_de=html&chu_de=css&cap_do=nang_cao&ghi_chu=&nguon=khoa_html&hanh_dong=dang_ky
```

URL đầy đủ theo đường dẫn ví dụ:

```text
/dang-ky?ten=Minh+Anh&email=&chu_de=html&chu_de=css&cap_do=nang_cao&ghi_chu=&nguon=khoa_html&hanh_dong=dang_ky
```

Nếu bỏ chọn CSS, **loại đúng cặp `chu_de=css`**; các entry khác giữ nguyên. Nếu kích hoạt Xem trước, nút gửi có `value="xem_truoc"` sẽ góp vào entry `hanh_dong=xem_truoc`, không phải `dang_ky`.

Nếu đổi sang POST mặc định, **danh sách entry về cơ bản không đổi**, nhưng dữ liệu thường được mã hóa vào **body** theo `application/x-www-form-urlencoded` thay vì nối vào URL dạng GET. Với endpoint và logic cụ thể, máy chủ cần chấp nhận phương thức mới.

Muốn ô mã giới thiệu vẫn không cho sửa trực tiếp nhưng có mặt trong dữ liệu, có thể dùng `readonly` thay cho `disabled` trên input văn bản:

```html
<label for="ma-gioi-thieu">Mã giới thiệu</label>
<input id="ma-gioi-thieu" name="ma_gioi_thieu"
       value="ABC123" readonly>
```

Tuy vậy, `readonly` **không bảo vệ** mã khỏi người gửi sửa request; backend vẫn phải kiểm tra `ABC123` có hợp lệ và được phép sử dụng hay không.

### 20.3. Tự đối chiếu bằng JavaScript

Giả sử bạn thêm `id="dang-ky-form"` vào thẻ form:

```js
const form = document.querySelector("#dang-ky-form");
const data = new FormData(form);

console.log(data.getAll("chu_de"));
// ["html", "css"]

console.log(data.has("ma_gioi_thieu"));
// false

console.log(data.get("nguon"));
// "khoa_html"
```

Lưu ý `new FormData(form)` không tự thêm nút submitter. Muốn kiểm tra cả `hanh_dong=dang_ky` thì dùng `new FormData(form, buttonDangKy)` trên trình duyệt hỗ trợ hoặc quan sát request thật khi nhấn nút Đăng ký.

## 21. Nguồn tra cứu

- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): phần tử form và các quy tắc tổng quan.
- [WHATWG HTML Living Standard — Form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html): giá trị, quan hệ sở hữu form và thuật toán tạo entry list.
- [WHATWG HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission): phương thức, mã hóa và xử lý gửi form.
- [MDN — `<form>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form): `action`, `method`, `enctype` và thuộc tính khác.
- [MDN — `<input>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input): các loại input, `name`, `value`, `checked`, `disabled` và `readonly`.
- [MDN — `<select>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select): giá trị lựa chọn đơn/nhiều.
- [MDN — `<textarea>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/textarea): nội dung và giá trị văn bản nhiều dòng.
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData): cấu trúc danh sách entry và những phương thức kiểm tra.
- [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): truy cập và mã hóa tham số URL.
- [W3C WAI — Form labels](https://www.w3.org/WAI/tutorials/forms/labels/): liên kết nhãn với điều khiển để người dùng định hướng.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp và cấu trúc HTML; không xác minh backend nhận dữ liệu đúng.

## Ghi nhớ

**`name` quyết định tên của entry, còn giá trị được lấy từ trạng thái hiện tại của điều khiển đủ điều kiện.** `id` và `label` giúp định danh/giải thích trường nhưng **không tự tạo dữ liệu gửi**. Checkbox/radio không chọn và điều khiển `disabled` thường không đóng góp entry; trường văn bản rỗng vẫn có thể gửi chuỗi rỗng; `readonly` và `hidden` vẫn có thể gửi. Nhiều checkbox hoặc `select multiple` có thể tạo **nhiều entry cùng tên**, còn nút submitter chỉ thêm dữ liệu của nút thực sự kích hoạt. `GET` và `POST` thay đổi cách dữ liệu được chuyển đi, không tự thay đổi ý nghĩa các entry. Kiểm tra bằng `FormData` và Network, giữ form có nhãn và nút gửi gốc để hoạt động khi JavaScript không chạy, đồng thời **xác thực mọi dữ liệu ở máy chủ**.
