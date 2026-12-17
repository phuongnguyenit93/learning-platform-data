# `input hidden` và dữ liệu không đáng tin chỉ vì không được hiển thị

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, từ cấu trúc trang, siêu dữ liệu, liên kết đến bảng, biểu mẫu và đa phương tiện. Trình duyệt phân tích HTML thành DOM rồi tải tài nguyên; một biểu mẫu được viết đúng vẫn có thể gửi dữ liệu bằng cơ chế gốc khi CSS hoặc JavaScript tải chậm hay gặp lỗi. Nhưng có một ranh giới quan trọng: **trình duyệt thuộc quyền kiểm soát của người dùng, còn máy chủ phải tự quyết định dữ liệu nào được phép tin tưởng**.

Trong chương **Điều khiển biểu mẫu**, `<input type="hidden">` là một ví dụ rất dễ gây hiểu lầm. Nó **không hiển thị** dưới dạng ô nhập, nhưng giá trị của nó **có thể được gửi cùng biểu mẫu**. Một số ứng dụng dùng nó để gửi mã mặt hàng, định danh bước xử lý hoặc mã chống giả mạo yêu cầu. Tuy nhiên, *không hiển thị trên giao diện* hoàn toàn **không đồng nghĩa với được bảo vệ khỏi xem, sao chép hoặc chỉnh sửa**.

Ví dụ, biểu mẫu mua hàng có thể chứa:

```html
<input type="hidden" name="product_id" value="SP-101">
```

Giá trị `SP-101` giúp máy chủ xác định mặt hàng người dùng chọn, nhưng không chứng minh người gửi **được quyền** mua mặt hàng đó, không xác định **giá bán** và không bảo đảm mã chưa bị thay đổi. Bài học này giải thích cơ chế HTML, cách quan sát dữ liệu và cách thiết kế kiểm tra ở máy chủ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết và giải thích `<input type="hidden">`, gồm `type`, `name`, `value` và quan hệ với `form`.
2. Dự đoán khi nào một hidden input được đưa vào danh sách cặp tên–giá trị gửi đi.
3. Phân biệt **không hiển thị**, **không tương tác**, **không được gửi** và **không đáng tin**.
4. Quan sát hidden input qua View Source, DevTools, DOM, `FormData` và request trong Network.
5. Giải thích vì sao máy chủ không được dùng giá tiền, vai trò, quyền truy cập hoặc định danh người dùng từ hidden input làm bằng chứng.
6. Nhận biết một trường hợp dùng hidden input đúng mục đích: truyền **CSRF token**, với điều kiện máy chủ thực sự kiểm chứng token.
7. Thiết kế biểu mẫu và logic máy chủ để xác thực, phân quyền và tính toán bằng dữ liệu đáng tin cậy.
8. Kiểm thử cả trường hợp người dùng sửa, xóa, lặp và thay đổi giá trị hidden trong môi trường thử nghiệm do mình quản lý.

## 2. `input type="hidden"` là gì?

`input` với `type="hidden"` là một **điều khiển biểu mẫu không được trình bày cho người dùng như một trường nhập liệu**. Nó dùng để giữ một giá trị có thể được đưa vào dữ liệu gửi khi biểu mẫu được gửi.

```html
<form action="/gio-hang/them" method="post">
  <input type="hidden" name="product_id" value="SP-101">

  <label for="quantity">Số lượng</label>
  <input id="quantity" name="quantity"
         type="number" min="1" max="5" value="1" required>

  <button type="submit">Thêm vào giỏ hàng</button>
</form>
```

Nếu người dùng giữ số lượng là `1` và nhấn nút, biểu mẫu **có thể tạo** hai entry:

```text
product_id = SP-101
quantity   = 1
```

Trong ví dụ này, nút `button` không có `name` nên không tự tạo một entry riêng. Form có `method="post"`, vì vậy với cấu hình thông thường, những entry được mã hóa trong **request body**, không phải trong query URL.

### Vai trò của những thuộc tính

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `type` | `hidden` | Đặt input ở trạng thái ẩn về mặt điều khiển. |
| `name` | `product_id` | Tên entry đưa vào dữ liệu biểu mẫu khi hợp lệ. |
| `value` | `SP-101` | Giá trị của điều khiển; chương trình hoặc người dùng có thể khiến nó thay đổi. |
| `id` | `selected-product` | Định danh phần tử trong DOM, không tự trở thành tên dữ liệu gửi. |
| `form` | `purchase-form` | Có thể liên kết điều khiển với một biểu mẫu bằng `id`, ngay cả khi không nằm bên trong form. |
| `disabled` | `disabled` | Khi bị vô hiệu hóa, input thường không đóng góp entry. |

**Điểm cốt lõi:** `hidden` mô tả cách **điều khiển xuất hiện và tương tác**, không phải thuộc tính bảo mật.

## 3. Hidden input tham gia dữ liệu gửi như thế nào?

Để hiểu kết quả, hãy xét **danh sách entry** (*form data entry list*) mà trình duyệt tạo ra. Mỗi entry thường có **tên** và **giá trị**. Hidden input được xét theo các quy tắc về quan hệ với form, `name` và trạng thái bị vô hiệu hóa, tương tự những điều khiển phù hợp khác.

```html
<form action="/kiem-tra" method="get">
  <input type="hidden" name="nguon" value="khoa_html">
  <input type="hidden" name="buoc" value="2">

  <label for="email">Email</label>
  <input id="email" name="email" type="email"
         value="an@example.com">

  <button type="submit">Kiểm tra</button>
</form>
```

Nếu không có sự thay đổi nào, query có thể là:

```text
/kiem-tra?nguon=khoa_html&buoc=2&email=an%40example.com
```

Chữ `@` trong địa chỉ email được mã hóa thành `%40`. Query trong ví dụ minh họa quy tắc mã hóa mặc định của form GET; URL cuối cùng còn phụ thuộc base URL và cấu hình server.

### 3.1. Điều kiện tham gia gửi

| Tình trạng hidden input | Entry có xuất hiện trong dữ liệu không? | Giải thích |
| --- | --- | --- |
| Có `name` và giá trị | Có, nếu thuộc form đang gửi và không bị vô hiệu hóa. | `type="hidden"` không loại nó khỏi form. |
| Có `name`, `value=""` | Có thể có entry mang chuỗi rỗng. | Rỗng khác với không tồn tại. |
| Thiếu `name` | Không tạo entry thông thường. | `id` không thay `name`. |
| `name=""` rỗng | Không tạo entry thông thường. | Tên cần phù hợp để tham gia. |
| Có `disabled` | Không. | Điều khiển bị vô hiệu hóa không được gửi. |
| Nằm trong `fieldset disabled` | Thông thường không. | Có ngoại lệ về cấu trúc liên quan phần `legend` đầu tiên. |
| CSS `display: none` cho một input thông thường | Vẫn có thể được gửi. | CSS ẩn hiển thị, không đồng nghĩa `disabled`. |
| Có `name` trùng với một trường khác | Có thể có **nhiều entry cùng tên**. | HTML không tự giải quyết giá trị nào “thắng”. |

Ví dụ đối chiếu:

```html
<form action="/kiem-tra" method="get">
  <!-- Được gửi. -->
  <input type="hidden" name="nguon" value="homepage">

  <!-- Có name nhưng đang rỗng: có thể tạo nguoi_gioi_thieu=. -->
  <input type="hidden" name="nguoi_gioi_thieu" value="">

  <!-- Không có name: không tạo entry. -->
  <input type="hidden" id="debug-value" value="abc">

  <!-- Disabled: không tạo entry. -->
  <input type="hidden" name="thao_tac_noi_bo"
         value="khong_duoc_gui" disabled>

  <button type="submit">Gửi</button>
</form>
```

### 3.2. Giá trị ẩn vẫn có thể bị chỉnh trước khi gửi

Giả sử mã nguồn ban đầu:

```html
<input id="origin-field"
       type="hidden"
       name="origin"
       value="homepage">
```

Trong DOM, script có thể thay giá trị hiện tại:

```js
const field = document.querySelector("#origin-field");
field.value = "campaign";

console.log(field.value);                  // "campaign"
console.log(field.getAttribute("value")); // "campaign" với input type="hidden"
```

Với `input type="hidden"`, thuộc tính DOM `value` phản chiếu thuộc tính nội dung `value`; khi gán `field.value`, giá trị trong DOM cũng thay đổi. Ví dụ này khác với một số loại input nhập văn bản, nơi giá trị người dùng đang nhập có thể khác giá trị mặc định trong thuộc tính HTML. Dù dữ liệu bắt nguồn từ HTML do máy chủ tạo, backend vẫn phải quyết định có chấp nhận **giá trị thực tế nhận được trong request** hay không.

## 4. Không nhìn thấy không có nghĩa là bí mật

Một hidden input được tạo trong HTML gửi tới trình duyệt sẽ có mặt trong **tài liệu mà người dùng nhận được**. Người dùng thường có thể kiểm tra nó bằng nhiều cách hợp lệ:

- **View Source:** xem HTML gốc do máy chủ trả về, nếu trường đã được render trong response.
- **DevTools → Elements:** xem hidden input trong DOM hiện tại, kể cả khi script thêm/sửa sau khi tải.
- **DevTools → Console:** đọc `input.value`, `getAttribute("value")` hoặc dữ liệu `FormData`.
- **DevTools → Network:** xem tên–giá trị đã đưa vào request khi gửi form.
- **Công cụ HTTP hoặc chương trình riêng:** gửi yêu cầu đến endpoint bằng dữ liệu do người gửi chọn, không nhất thiết qua giao diện form.

```mermaid
flowchart TD
  A["Máy chủ tạo HTML có hidden input"] --> B["Trình duyệt nhận HTML và tạo DOM"]
  B --> C["Người dùng / script có thể đọc và thay đổi trạng thái"]
  C --> D["Trình duyệt tạo form data khi gửi"]
  D --> E["HTTP request đến máy chủ"]
  E --> F["Máy chủ phải kiểm tra và phân quyền"]
```

**Máy chủ không kiểm soát tuyệt đối dữ liệu trên máy người dùng.** Vì vậy, không nên đặt khóa API bí mật, mật khẩu hệ thống, mã ký nội bộ, thông tin cá nhân nhạy cảm không cần tiết lộ hoặc bằng chứng cấp quyền trong `value` của hidden input rồi kỳ vọng người dùng không biết đến.

### 4.1. “Ẩn trong HTML” khác “chỉ lưu trên máy chủ”

| Nơi chứa dữ liệu | Ai có thể tiếp cận? | Ý nghĩa bảo vệ |
| --- | --- | --- |
| `input type="hidden"` trong response | Người nhận tài liệu, script có quyền chạy trên trang, công cụ kiểm tra DOM. | Không bảo mật giá trị khỏi người dùng. |
| Biến JavaScript trong trang | Người dùng có thể quan sát mã và trạng thái client bằng công cụ thích hợp. | Không phải nơi lưu bí mật ứng dụng. |
| Thuộc tính `data-*` trên HTML | Được gửi cùng DOM. | Là metadata phía client, không phải kho bí mật. |
| Cookie không `HttpOnly` | Script phía trang có thể đọc trong điều kiện phù hợp. | Không phải bí mật tuyệt đối trước mã chạy cùng origin. |
| Cookie `HttpOnly` | JavaScript thông thường không đọc trực tiếp, nhưng cookie có thể tự gửi với request theo chính sách. | Giảm rủi ro truy cập từ script, không thay thế bảo vệ phiên/XSS/CSRF. |
| Session trong bộ lưu trữ máy chủ | Máy chủ tự giữ dữ kiện; client thường chỉ mang định danh phiên phù hợp. | Phù hợp cho dữ liệu nghiệp vụ cần giữ phía tin cậy, khi triển khai và bảo vệ đúng. |

Không có cơ chế nào trong bảng tự bảo đảm “an toàn” trong mọi hoàn cảnh. Nhưng bảng giúp nhận diện **ranh giới tin cậy**: bất cứ dữ liệu nào client gửi về vẫn cần kiểm tra, ngay cả khi nó bắt nguồn từ HTML do máy chủ tạo.

## 5. Thử quan sát hidden input trong môi trường của mình

Giả định bạn đang kiểm thử một trang demo **do bạn sở hữu hoặc được phép kiểm thử**:

```html
<form id="demo-form" action="/demo/submit" method="post">
  <input type="hidden" name="campaign" value="winter">

  <label for="contact">Email liên hệ</label>
  <input id="contact" type="email" name="email"
         value="learner@example.com">

  <button type="submit">Gửi thử</button>
</form>
```

Mở Console:

```js
const form = document.querySelector("#demo-form");
const data = new FormData(form);

console.log([...data.entries()]);
// [
//   ["campaign", "winter"],
//   ["email", "learner@example.com"]
// ]
```

Thử thay giá trị trong DOM rồi kiểm tra lại:

```js
form.elements.namedItem("campaign").value = "spring";

console.log(new FormData(form).get("campaign"));
// "spring"
```

Điều này minh họa rằng **dữ liệu gửi phụ thuộc trạng thái client tại lúc lập danh sách**, không được niêm phong bởi thuộc tính `hidden`. Nếu backend của demo chỉ chấp nhận hai mã chiến dịch hợp lệ, nó phải xử lý `campaign` bằng danh sách cho phép hoặc một nguồn đáng tin cậy, chứ không xem một chuỗi bất kỳ là mã hợp lệ.

**Lưu ý:** `new FormData(form)` chỉ đọc các entry của form; nó **không tự gửi HTTP request**. Khi nút gửi có `name`/`value`, constructor một đối số còn có thể cho kết quả khác với lần gửi thực bằng nút đó vì không chỉ định submitter.

## 6. Hidden input thường dùng cho dữ liệu gì?

Hidden input có thể là lựa chọn tốt nếu dữ liệu **phục vụ một lần gửi** nhưng không cần người dùng nhập trực tiếp, miễn là backend hiểu độ tin cậy của nó.

| Tình huống | Giá trị có thể mang bằng hidden input | Backend phải làm gì? |
| --- | --- | --- |
| Thêm mặt hàng vào giỏ | `product_id` | Tra cứu sản phẩm thật, kiểm tra được phép mua và giá hiện tại. |
| Cập nhật bản ghi | `record_id` | Xác minh người đăng nhập có quyền sửa bản ghi đó. |
| Gửi biểu mẫu nhiều bước | `step` hoặc mã luồng | Kiểm tra trạng thái bước thực tế phía máy chủ; không dựa hoàn toàn vào số bước client gửi. |
| Phân biệt nguồn chiến dịch | `campaign` | Kiểm tra mã đã đăng ký, chấp nhận thiếu/sai theo chính sách. |
| Gửi định danh thao tác | `action` hoặc `workflow_id` | Xác thực hành động được phép cho người dùng hiện tại. |
| Chống CSRF | `csrf_token` | Đối chiếu token hợp lệ gắn với ngữ cảnh phiên/yêu cầu. |
| Theo dõi phiên bản bản ghi | `version` | So sánh với phiên bản phía máy chủ để phát hiện cập nhật cạnh tranh. |

Trong nhiều trường hợp, nên lưu **quyết định** ở backend và chỉ đưa một **định danh để tham chiếu** trong form. Nhưng **định danh không phải quyền**: bất kỳ mã đơn hàng hoặc mã người dùng nào được gửi lên cũng phải được đối chiếu với danh tính/phiên và quy tắc cấp phép.

### 6.1. Khi nào không nên dùng hidden input?

Không dùng nó làm nơi giữ dữ liệu mà người nhận trang **không được phép biết**, ví dụ:

- Mật khẩu cơ sở dữ liệu, API key bí mật, khóa ký HMAC hoặc khóa giải mã.
- Giá bán được coi là “đã được máy chủ xác nhận” chỉ vì giá nằm trong hidden input.
- Quyền quản trị, vai trò người dùng, thông tin cho phép truy cập hồ sơ.
- Mã giảm giá đã “được duyệt” mà backend không có bước xác minh.
- Thông tin cá nhân nhạy cảm không cần hiển thị/gửi qua client.

Nếu cần dữ liệu để hiển thị, hãy chọn đúng nội dung HTML ngữ nghĩa; nếu cần dữ liệu để xử lý an toàn, hãy xác định **nguồn có thẩm quyền** trước khi đưa nó vào form.

## 7. Ví dụ rủi ro: giá tiền và tổng đơn hàng

Xét một form có thiết kế dễ bị hiểu sai:

```html
<!-- Mẫu minh họa cách làm KHÔNG an toàn nếu backend tin các giá trị này. -->
<form action="/checkout" method="post">
  <input type="hidden" name="product_id" value="SP-101">
  <input type="hidden" name="unit_price" value="180000">
  <input type="hidden" name="total" value="360000">

  <p>Bình giữ nhiệt: 180.000 đ/chiếc</p>

  <label for="count">Số lượng</label>
  <input id="count" name="quantity" type="number"
         min="1" max="5" value="2" required>

  <button type="submit">Tiếp tục thanh toán</button>
</form>
```

Ở trạng thái mặc định, hai sản phẩm giá 180.000 đ tạo tổng 360.000 đ. Nhưng dữ liệu `unit_price` và `total` **đều nằm ở client**. Chúng không phải bằng chứng hợp lệ cho đơn giá hoặc số tiền phải thanh toán.

**Cách an toàn hơn:** Máy chủ nhận `product_id` và `quantity` như **yêu cầu** của người dùng, rồi:

1. Xác thực người dùng/phiên khi cần.
2. Kiểm tra mã sản phẩm có tồn tại và đang được phép bán.
3. Kiểm tra số lượng là số nguyên trong khoảng cho phép, ví dụ 1–5.
4. Tra **đơn giá hiện hành** và các quy tắc ưu đãi/thuế/phí từ nguồn đáng tin cậy.
5. Tự tính `total` ở backend; không dùng `unit_price` hay `total` client gửi làm giá trị quyết định.
6. Hiển thị lại tổng được backend tính, xác nhận trước khi thực hiện thanh toán.

Form không nhất thiết phải gửi giá:

```html
<form action="/checkout/preview" method="post">
  <input type="hidden" name="product_id" value="SP-101">

  <p>Giá tham khảo hiện tại: 180.000 đ/chiếc.</p>

  <label for="quantity">Số lượng</label>
  <input id="quantity" name="quantity" type="number"
         min="1" max="5" value="2" required>

  <button type="submit">Xem tổng tiền được xác nhận</button>
</form>
```

**Không gửi giá từ client là một bước giảm bề mặt nhầm lẫn, nhưng không tự tạo tính an toàn.** Backend vẫn phải kiểm tra `product_id`, `quantity`, khuyến mãi, quyền sử dụng và các điều kiện nghiệp vụ. Giá hiển thị trên trang có thể đã cũ khi người dùng gửi, nên quá trình checkout cần xử lý thay đổi giá một cách minh bạch.

### 7.1. Một mẫu xử lý phía máy chủ — mã giả

Ví dụ dưới đây là **mã giả JavaScript hướng server**, không phải một endpoint hoàn chỉnh. Những hàm `requireSession`, `catalog.getCurrentProduct` và `createCheckoutPreview` đại diện cho logic backend thật:

```js
async function previewCheckout(request) {
  const session = await requireSession(request);
  const productId = request.body.product_id;
  const rawQuantity = request.body.quantity;

  // Kiểm tra kiểu dữ liệu và số lượng hợp lệ ở server.
  if (typeof productId !== "string" ||
      !/^[A-Z0-9-]{1,30}$/.test(productId)) {
    return badRequest("Mã sản phẩm không hợp lệ");
  }

  const quantity = Number(rawQuantity);
  if (!Number.isInteger(quantity) ||
      quantity < 1 || quantity > 5) {
    return badRequest("Số lượng phải là số nguyên từ 1 đến 5");
  }

  const product = await catalog.getCurrentProduct(productId);
  if (!product || !product.active) {
    return notFound("Sản phẩm không khả dụng");
  }
  if (!await canBuy(session.userId, product)) {
    return forbidden("Không có quyền đặt sản phẩm này");
  }

  // Giá lấy từ hệ thống, không dùng request.body.unit_price.
  const unitPrice = product.currentPriceVnd;
  const totalVnd = unitPrice * quantity;

  return createCheckoutPreview(session, product, quantity, totalVnd);
}
```

Đây **chưa phải hệ thống thanh toán sẵn sàng vận hành**: hệ thống thực cần thêm kiểm tra CSRF, tồn kho, giới hạn số tiền, tính toán tiền bằng đơn vị nguyên có kiểm soát, giao dịch, kiểm tra quyền và xác nhận trước khi thu tiền. Mã giả chỉ nhấn mạnh **backend là nơi ra quyết định**.

## 8. Ví dụ rủi ro: `user_id` và `role` không tự chứng minh quyền

Một biểu mẫu có thể đưa định danh người dùng vào hidden input:

```html
<!-- Không dùng hidden field làm nguồn phân quyền. -->
<form action="/tai-khoan/cap-nhat" method="post">
  <input type="hidden" name="user_id" value="U-1024">
  <input type="hidden" name="role" value="admin">

  <label for="display-name">Tên hiển thị</label>
  <input id="display-name" name="display_name" value="Nguyễn An">

  <button type="submit">Lưu thay đổi</button>
</form>
```

Nếu backend đọc `role=admin` rồi cho phép hành động quản trị, đó là lỗi thiết kế **phân quyền dựa trên đầu vào không đáng tin**. Tương tự, nếu backend cho phép sửa bất kỳ `user_id` nào được gửi lên, người dùng có thể được cấp quyền truy cập bản ghi của người khác mà không được phép. Đây là nhóm lỗi kiểm soát truy cập thường liên quan tới **IDOR/BOLA**.

### Nguyên tắc xử lý

Với chức năng tự cập nhật hồ sơ, backend nên lấy danh tính đang đăng nhập từ **phiên đã được xác thực**. Nếu giao diện cho phép quản trị viên chỉnh hồ sơ của người khác, backend vẫn cần kiểm tra **quyền của người thao tác** trên **đối tượng được yêu cầu**.

```text
Dữ liệu client gửi:     user_id = U-1024  ← chỉ là yêu cầu/định danh
Phiên đã xác thực:      actor_id = U-2048  ← danh tính xác thực trên server
Quy tắc phân quyền:     actor có được sửa U-1024 không?
Kết quả:                chỉ xử lý nếu được phép
```

Không dùng `hidden`, `readonly`, `disabled` hoặc CSS để thay thế kiểm tra quyền. Chúng ảnh hưởng giao diện và quy trình form của trình duyệt, **không phải chính sách ủy quyền**.

### 8.1. Những giá trị được phép thay đổi vẫn cần kiểm tra

Không phải mọi hidden input bị thay là một cuộc tấn công. Người dùng có thể hợp lệ khi đổi mặt hàng, chọn một chiến dịch khác hay thay địa chỉ giao hàng. Vấn đề không phải là “giá trị khác với HTML gốc”, mà là **máy chủ có kiểm tra giá trị mới theo quy tắc nghiệp vụ không**.

Ví dụ, người dùng được phép chọn `SP-102` nếu hàng đó đang bán và họ có quyền mua. Nhưng không được chọn một mặt hàng nội bộ chưa công bố chỉ bằng cách đổi mã trong request. Backend phải kiểm tra đối tượng và ngữ cảnh chứ không chỉ so sánh với một giá trị cứng trong HTML.

## 9. Hidden input làm CSRF token: hợp lệ nhưng vẫn cần kiểm chứng

Một ứng dụng có phiên đăng nhập dựa trên cookie có thể dùng **CSRF token** (*Cross-Site Request Forgery token*) trong biểu mẫu để giảm nguy cơ một website khác kích hoạt yêu cầu không mong muốn dưới phiên của người dùng.

Mẫu đánh dấu:

```html
<form action="/tai-khoan/doi-email" method="post">
  <!-- Giá trị token phải được tạo an toàn trên máy chủ cho ngữ cảnh phù hợp. -->
  <input type="hidden" name="csrf_token"
         value="{{csrf_token_tu_may_chu}}">

  <label for="new-email">Email mới</label>
  <input id="new-email" name="new_email"
         type="email" required autocomplete="email">

  <button type="submit">Yêu cầu đổi email</button>
</form>
```

Chuỗi `{{csrf_token_tu_may_chu}}` là **ký hiệu minh họa cho template phía server**, không phải token thật và không được đưa nguyên xi vào sản phẩm. Token cần được phát sinh theo cơ chế bảo mật của ứng dụng.

### 9.1. Vì sao token có thể nhìn thấy mà vẫn có ích?

CSRF token không nhằm **giấu khỏi chính người dùng hợp lệ đang nhận trang**. Nó nhằm khiến một website **khác origin**, không có quyền đọc trang hợp lệ, khó tạo được yêu cầu có token phù hợp. Tính hiệu quả đến từ **token khó đoán và kiểm chứng ở server**, chứ không đến từ trạng thái `hidden`.

Một quy trình khái quát:

```mermaid
flowchart TD
  A["Người dùng mở trang có form"] --> B["Server cấp token cho phiên/ngữ cảnh"]
  B --> C["HTML chứa hidden csrf_token"]
  C --> D["Người dùng gửi POST"]
  D --> E{"Server xác thực token?"}
  E -->|Không| F["Từ chối yêu cầu"]
  E -->|Có| G["Tiếp tục xác thực, phân quyền và xử lý"]
```

Những yêu cầu khi thiết kế token thực tế:

- Token phải **khó đoán**, được tạo bằng cơ chế ngẫu nhiên/mật mã phù hợp hoặc một thiết kế có chữ ký an toàn.
- Backend phải **đối chiếu** với phiên/ngữ cảnh dự kiến theo cơ chế đã chọn.
- Nếu token thiếu hoặc sai, yêu cầu đổi trạng thái phải bị từ chối theo quy tắc của hệ thống.
- Kiểm tra hạn dùng, phát hành lại và chống dùng lại khi cần phù hợp với mô hình ứng dụng.
- Xem xét `SameSite` cookie, kiểm tra `Origin`/`Referer`, yêu cầu xác thực bổ sung cho thao tác nhạy cảm như biện pháp **phòng thủ bổ sung**, không phải lý do bỏ kiểm chứng tùy tiện.
- Phải có **HTTPS**, quản lý phiên và phòng chống XSS; mã JavaScript độc hại chạy cùng origin có thể phá vỡ nhiều giả định của CSRF.

**Quan trọng:** Một request có CSRF token hợp lệ **không có nghĩa người gửi có quyền chỉnh hồ sơ nào tùy ý**. CSRF xác nhận tính hợp lệ của ngữ cảnh gửi theo cơ chế chống giả mạo; **phân quyền** và **kiểm tra dữ liệu** vẫn là những bước riêng.

### 9.2. Không dùng hidden CSRF token cố định

```html
<!-- Sai nếu coi chuỗi cố định này là bảo vệ CSRF thực. -->
<input type="hidden" name="csrf_token" value="123456">
```

Nếu token cố định, đoán được hoặc server chỉ kiểm tra trường **có tồn tại** mà không đối chiếu, cơ chế bảo vệ hầu như vô nghĩa. Trình duyệt không tự xác minh `csrf_token`; đó chỉ là **tên entry** mà ứng dụng tự định nghĩa.

### 9.3. Đừng đưa CSRF token vào URL không cần thiết

Với các biểu mẫu thay đổi trạng thái, thường chọn **POST** (hoặc phương thức thích hợp theo thiết kế hệ thống) và đặt token trong body/header theo cơ chế bảo vệ đã chọn. Đưa token vào query URL có thể khiến nó xuất hiện trong lịch sử, log, ảnh chụp màn hình hoặc nơi không mong muốn.

POST không tự ngăn CSRF: request từ nguồn khác vẫn có thể được gửi trong một số điều kiện. **Token và kiểm tra ở server mới quyết định cơ chế bảo vệ có hiệu lực hay không.**

## 10. Giá trị có chữ ký khác với giá trị ẩn thông thường

Đôi khi ứng dụng muốn giữ một trạng thái qua nhiều bước mà không lưu hết ở session. Có thể thấy cách đóng gói dữ liệu **có chữ ký** (ví dụ HMAC). Tuy nhiên, cần phân biệt:

| Kỹ thuật | Đặc tính | Không tự giải quyết |
| --- | --- | --- |
| Hidden input thường | Gửi lại chuỗi do client nắm giữ. | Không chống sửa, không giấu giá trị. |
| Giá trị kèm chữ ký hợp lệ | Backend có thể kiểm tra **tính toàn vẹn** nếu khóa và thuật toán dùng an toàn. | Không tự giữ bí mật giá trị; không tự chứng minh quyền người dùng. |
| Giá trị mã hóa có xác thực | Có thể bảo vệ tính bí mật/toàn vẹn theo thiết kế. | Vẫn cần quản lý khóa, quyền truy cập, hạn dùng và chống phát lại khi cần. |
| Mã tham chiếu tới state phía server | Client gửi một mã, server tự tra dữ liệu có thẩm quyền. | Không tự chống đoán mã hoặc truy cập sai đối tượng nếu không kiểm tra. |

Ngay cả khi dữ liệu hidden đã được ký, backend cần quyết định **dữ liệu ấy có còn hợp lệ theo nghiệp vụ và người dùng hiện tại không**, bao gồm hạn dùng, phiên, đối tượng, trạng thái đơn hàng và quyền. Không đặt khóa ký trong JavaScript, HTML, hidden input hoặc nơi client có thể đọc.

Không nhầm **khả năng phát hiện sửa dữ liệu** với **quyền được thực hiện hành động**. Ví dụ một mã sản phẩm được ký từ hôm trước không chứng minh mặt hàng vẫn còn hàng hoặc người mua còn quyền đặt.

## 11. `type="hidden"` khác với các cách “ẩn” khác

Nhiều kỹ thuật có chữ “hidden” nhưng tác dụng không giống nhau:

| Cơ chế | Hiển thị/nhận focus? | Có thể được gửi trong form? | Ý nghĩa chính |
| --- | --- | --- | --- |
| `<input type="hidden" name="x" value="a">` | Không hiển thị như ô nhập, không focus như điều khiển nhập. | **Có** nếu đủ điều kiện. | Mang dữ liệu không cần người dùng nhập trực tiếp. |
| `<input type="text" hidden name="x" value="a">` | Bị ẩn khỏi hiển thị theo thuộc tính HTML toàn cục. | **Có thể vẫn được gửi**. | Ẩn một phần tử hiện có khỏi giao diện. |
| `<input style="display:none" name="x" value="a">` | Không hiển thị và không focus tuần tự khi bị `display:none`. | **Có thể vẫn được gửi**. | CSS quyết định trình bày, không tự quyết định dữ liệu gửi. |
| `<input disabled name="x" value="a">` | Không tương tác như trường bình thường. | **Không**. | Vô hiệu hóa điều khiển. |
| `<input readonly name="x" value="a">` | Thường vẫn có thể focus/đọc, không sửa trực tiếp qua UI. | **Có** nếu đủ điều kiện. | Dữ liệu chỉ đọc đối với những loại input hỗ trợ. |
| `<input type="password" name="x">` | Hiển thị ô nhập nhưng che ký tự trực quan. | **Có** nếu đủ điều kiện. | Giảm lộ qua việc nhìn màn hình, không mã hóa dữ liệu. |
| `<div aria-hidden="true">...` | Bị ẩn khỏi cây trợ năng theo mục đích ARIA, không tự ngăn focus các phần tử con. | Không quyết định việc gửi input nằm trong vùng. | Thay đổi cách nội dung được công nghệ hỗ trợ tiếp cận. |

**Đừng dùng `type="hidden"` để “giấu” một trường mà người dùng cần đọc hoặc chỉnh sửa**. Nếu người dùng cần thấy thông tin nhưng không được sửa tại giao diện, hãy cân nhắc văn bản ngữ nghĩa cùng dữ liệu phía server; nếu cần input chỉ đọc trong form, `readonly` có thể phù hợp cho những loại input được hỗ trợ. Dù ở cách nào, backend vẫn cần kiểm tra mọi giá trị quan trọng.

### 11.1. Hidden input không có nhãn hiển thị như ô nhập

Vì hidden input **không phải điều khiển mà người dùng tương tác trực tiếp**, bạn không cần tạo `label` cho nó như với ô email hay số lượng. Theo mô hình HTML, `label` không dùng để gắn nhãn cho input ở trạng thái hidden. Thay vào đó, hãy gắn nhãn đúng cho **những trường mà người dùng có thể sử dụng**.

```html
<form action="/dang-ky" method="post">
  <input type="hidden" name="registration_source"
         value="course_page">

  <label for="full-name">Họ và tên</label>
  <input id="full-name" name="full_name"
         autocomplete="name" required>

  <button type="submit">Đăng ký</button>
</form>
```

Hidden input không thuộc chuỗi Tab theo cách một trường nhập bình thường tham gia. Đừng thêm `tabindex="0"` hoặc `aria-label` để cố biến nó thành một ô có thể truy cập bằng bàn phím: nếu người dùng cần sửa giá trị, hãy dùng một điều khiển **phù hợp với tác vụ**.

## 12. Nhiều hidden input cùng `name` và quy ước backend

Một lỗi dễ gặp là cho rằng chỉ có **một** giá trị cho mỗi `name`:

```html
<form action="/loc" method="get">
  <input type="hidden" name="tag" value="html">
  <input type="hidden" name="tag" value="accessibility">
  <button type="submit">Xem danh sách</button>
</form>
```

Query có thể là:

```text
/loc?tag=html&tag=accessibility
```

Đây là **hai entry riêng biệt**, không tự trở thành một mảng JSON và không tự gộp bằng dấu phẩy. `FormData` cho phép quan sát:

```js
const form = document.querySelector("form");
const data = new FormData(form);

console.log(data.get("tag"));    // "html"
console.log(data.getAll("tag")); // ["html", "accessibility"]
```

Backend có thể diễn giải trường trùng tên theo những quy tắc khác nhau (chọn giá trị đầu/cuối, danh sách, hoặc từ chối). Không dựa vào việc “giá trị của mình sẽ thắng” nếu một bên khác gửi thêm cùng tên. Với các trường nhạy cảm như `csrf_token`, `role` hoặc `product_id`, backend nên có chính sách rõ ràng về **giá trị lặp** và từ chối những dạng không hợp lệ, thay vì tự động chấp nhận một giá trị ngẫu nhiên.

### 12.1. Mẹo hidden input cho checkbox có rủi ro gì?

Vì checkbox không chọn **không tạo entry**, có ứng dụng đặt hidden input trước checkbox để gửi giá trị mặc định:

```html
<form action="/tuy-chon" method="post">
  <input type="hidden" name="nhan_tin" value="khong">
  <label>
    <input type="checkbox" name="nhan_tin"
           value="co" checked>
    Nhận bản tin
  </label>
  <button type="submit">Lưu</button>
</form>
```

Nếu được chọn, dữ liệu chứa:

```text
nhan_tin=khong
nhan_tin=co
```

**Không có quy tắc HTML chung rằng `co` là giá trị cuối được ưu tiên.** Nếu dùng mẫu này, phải biết chính xác backend xử lý giá trị trùng tên như thế nào. Với nhiều ứng dụng, an toàn hơn là gửi checkbox bình thường rồi để backend diễn giải **thiếu tên** là không chọn, hoặc dùng một điều khiển đầu vào có quy ước rõ.

## 13. Hidden input nằm ngoài `form` vẫn có thể thuộc form

Phần lớn ví dụ đặt hidden input trong `form`. Nhưng HTML có thuộc tính `form` để liên kết một số điều khiển với form bằng `id`:

```html
<form id="update-cart" action="/gio-hang/cap-nhat"
      method="post">
  <label for="qty">Số lượng</label>
  <input id="qty" name="quantity" type="number"
         min="1" value="1">

  <button type="submit">Cập nhật</button>
</form>

<input
  type="hidden"
  form="update-cart"
  name="cart_item_id"
  value="ITEM-101">
```

Hidden input dù nằm **ngoài cặp thẻ `<form>...</form>`** vẫn có thể được đưa vào entry list của form `update-cart`. Khi kiểm tra một form trong DOM, đừng chỉ nhìn những nút con trực tiếp mà bỏ qua các phần tử được liên kết bằng thuộc tính `form`.

### 13.1. Một số hành vi đặc biệt của `_charset_`

HTML có quy tắc riêng dành cho hidden input tên `_charset_`:

```html
<form action="/demo/encoding" method="post">
  <input type="hidden" name="_charset_">
  <button type="submit">Kiểm tra mã hóa</button>
</form>
```

Khi lập dữ liệu form, giá trị của hidden input này có thể được trình duyệt đặt thành **tên bảng mã dùng khi gửi biểu mẫu**, thay vì dùng một giá trị người dùng nhập. Đây là cơ chế đặc biệt của HTML, không phải bằng chứng bảo mật hay cách chỉ định cơ chế mã hóa cho toàn hệ thống. Với website hiện đại, thông thường dùng UTF-8 và khai báo đúng encoding của tài liệu/response.

Không nên đặt tên `_charset_` cho một trường nghiệp vụ thông thường nếu bạn không có chủ đích dùng hành vi đặc biệt đó.

## 14. GET, POST và dữ liệu không đáng tin

`method` quyết định cách biểu mẫu gửi dữ liệu nhưng **không làm hidden input trở nên đáng tin hơn**.

```html
<!-- GET: dữ liệu thường đi vào query string URL. -->
<form action="/loc" method="get">
  <input type="hidden" name="category" value="web">
  <button type="submit">Xem mục Web</button>
</form>

<!-- POST: dữ liệu thường đi vào request body. -->
<form action="/gio-hang/them" method="post">
  <input type="hidden" name="product_id" value="SP-101">
  <button type="submit">Thêm sản phẩm</button>
</form>
```

### 14.1. GET có thể khiến giá trị lộ trong URL

Với form GET, `category=web` có thể xuất hiện trong thanh địa chỉ, bookmark, lịch sử hoặc log. Không đặt mã bí mật, token nhạy cảm hoặc thông tin không muốn bị lan truyền vào một hidden input của form GET. **Ẩn trong giao diện không ngăn query hiển thị trong URL**.

### 14.2. POST không khiến client gửi giá trị đáng tin hơn

Với form POST, tên–giá trị có thể nằm trong body và không được hiển thị trực tiếp trên thanh địa chỉ. Nhưng người dùng vẫn có thể xem request, thay đổi dữ liệu trong công cụ của họ hoặc gửi request không qua form. Sử dụng HTTPS cho dữ liệu gửi qua mạng; đồng thời bảo vệ quyền, tính hợp lệ và tính nhất quán bằng logic phía server.

**Đừng coi `method="post"` là kiểm tra xác thực, phân quyền hoặc CSRF.**

### 14.3. Mã hóa HTML đúng cách khi tạo giá trị hidden

Nếu server render giá trị vào thuộc tính HTML, phải **escape đúng ngữ cảnh thuộc tính** thông qua template engine an toàn. Không nối chuỗi không tin cậy trực tiếp thành markup:

```html
<!-- Cú pháp template minh họa; phải dùng cơ chế escape của hệ thống thật. -->
<input
  type="hidden"
  name="campaign"
  value="{{ escaped_campaign_value }}">
```

Nếu giá trị chứa dấu ngoặc kép, dấu `&` hoặc ký tự có ý nghĩa trong HTML, việc dựng markup không đúng có thể dẫn tới lỗi cấu trúc hoặc nguy cơ **HTML injection/XSS**. Escape thuộc tính giúp tạo HTML hợp lệ, nhưng **không thay** việc kiểm tra giá trị ở server. Cũng không đưa nguyên liệu nhạy cảm vào thuộc tính rồi hy vọng escape làm chúng trở thành bí mật.

## 15. Bài thực tế: quản lý trạng thái cập nhật hồ sơ

Giả định một ứng dụng cho phép người dùng đổi **tên hiển thị**. Backend biết danh tính từ phiên; hidden input chứa một **mã phiên bản bản ghi** để phát hiện xung đột nếu hai nơi cùng sửa dữ liệu.

```html
<form action="/tai-khoan/cap-nhat" method="post">
  <!-- Mã version từ server: chỉ là dữ liệu cần đối chiếu. -->
  <input type="hidden" name="version" value="17">

  <label for="display-name">Tên hiển thị</label>
  <input
    id="display-name"
    name="display_name"
    value="Nguyễn An"
    maxlength="80"
    required>

  <button type="submit">Lưu thay đổi</button>
</form>
```

Khi nhận yêu cầu:

1. Backend xác thực phiên để xác định người đang đăng nhập.
2. Kiểm tra tên hiển thị (kiểu, độ dài, quy tắc nghiệp vụ).
3. Tra **phiên bản bản ghi hiện tại** từ database.
4. So sánh `version` client gửi với phiên bản thật để phát hiện có cập nhật khác xảy ra.
5. Nếu phiên bản không còn khớp, trả thông báo xung đột và hướng dẫn người dùng tải lại/xem bản mới.
6. Nếu khớp, lưu thay đổi theo thao tác có kiểm soát đồng thời, đồng thời tăng phiên bản.

`version="17"` **không xác thực người dùng** và không bảo vệ chống sửa ngoài ý muốn nếu backend thiếu kiểm tra phiên/đối tượng. Nó chỉ là một thông tin để phát hiện xung đột khi máy chủ thực hiện so sánh an toàn, ví dụ cập nhật có điều kiện theo version trong database.

Nếu hệ thống cho phép người dùng mở nhiều tab, việc đưa version ra form là hữu ích. Nhưng lưu ý một người dùng có thể cố ý thay version; vì vậy chỉ dựa vào giá trị này để quyết định quyền không bao giờ là đủ.

## 16. Ví dụ hoàn chỉnh: thêm sản phẩm vào giỏ hàng, có kiểm tra phía server

Giả định dịch vụ minh họa có các dữ kiện:

| Dữ kiện | Giá trị | Nguồn cần tin |
| --- | --- | --- |
| Mã sản phẩm | `SP-101` | Catalog phía server. |
| Tên sản phẩm | Bình giữ nhiệt | Catalog phía server. |
| Đơn giá minh họa | 180.000 đ/chiếc | Catalog phía server, không lấy từ form. |
| Số lượng được chọn | 1 đến 5 | Client gửi yêu cầu, server kiểm tra lại. |
| Người thao tác | Người đăng nhập hiện tại | Phiên xác thực, không lấy từ hidden input. |
| CSRF token | Giá trị token thực do server cấp | Server tạo/kiểm tra theo cơ chế bảo vệ. |

### 16.1. HTML với điều khiển gốc

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thêm sản phẩm vào giỏ hàng</title>
  </head>
  <body>
    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/san-pham">Sản phẩm</a>
        <a href="/gio-hang">Giỏ hàng</a>
      </nav>
    </header>

    <main>
      <h1>Bình giữ nhiệt</h1>
      <p>Giá tham khảo: 180.000 đ/chiếc.</p>

      <form action="/gio-hang/them" method="post">
        <input type="hidden"
               name="product_id"
               value="SP-101">

        <!-- Backend phải render một token hợp lệ, không dùng literal mẫu. -->
        <input type="hidden"
               name="csrf_token"
               value="{{ csrf_token_from_server }}">

        <p>
          <label for="qty">Số lượng</label>
          <input id="qty" name="quantity" type="number"
                 min="1" max="5" step="1"
                 value="2" required>
        </p>

        <button type="submit">Xem giỏ hàng sau khi thêm</button>
      </form>

      <p>
        Tổng tiền chính thức được tính và xác nhận
        sau khi máy chủ kiểm tra giỏ hàng.
      </p>
    </main>
  </body>
</html>
```

Trang dùng `label`, `input type="number"` và `button type="submit"`, nên việc nhập và gửi không đòi hỏi JavaScript. Nếu CSS hoặc script lỗi, nội dung, nhãn, số lượng và nút vẫn có ý nghĩa.

**Giới hạn của ví dụ:** Chuỗi `{{ csrf_token_from_server }}` chỉ là ký hiệu template. Không được để nguyên chuỗi này trong production. Endpoint, catalog, giỏ hàng và cơ chế token phải được triển khai thực tế; bản HTML trên **không tự tạo API hay xác thực phiên**.

### 16.2. Backend cần xử lý request ra sao?

Luồng phía server có thể được mô tả như sau:

```text
POST /gio-hang/them
        |
        v
Xác thực phiên, kiểm tra CSRF token
        |
        v
Phân tích product_id, quantity; loại bỏ kiểu dữ liệu sai
        |
        v
Tra catalog và kiểm tra người dùng được phép mua
        |
        v
Kiểm tra số lượng, tồn kho, quy tắc sản phẩm
        |
        v
Tính giá và cập nhật giỏ hàng trên server
        |
        v
Trả phản hồi xác nhận hoặc lỗi rõ ràng
```

Một vài tình huống kiểm tra:

| Request nhận được | Cách xử lý kỳ vọng |
| --- | --- |
| `product_id=SP-101`, `quantity=2`, token hợp lệ | Kiểm tra catalog, quyền, tồn kho; có thể tính 2 × 180.000 = 360.000 đ nếu mọi điều kiện đúng. |
| `quantity=-2` | Từ chối: số lượng ngoài khoảng. |
| `quantity=abc` | Từ chối: không phải số nguyên hợp lệ. |
| `product_id=SP-999` không tồn tại | Từ chối hoặc báo không tìm thấy. |
| `product_id=SP-INTERNAL` không được phép mua | Từ chối theo chính sách quyền, không chỉ dựa vào format. |
| Thêm `unit_price=1` vào body | Không dùng giá client gửi; tính từ catalog. |
| Thêm `role=admin` vào body | Bỏ qua đối với phân quyền; dùng phiên và chính sách server. |
| Token thiếu/sai | Từ chối thay đổi trạng thái theo cơ chế CSRF. |

Không nên trả thông báo lỗi chứa bí mật nội bộ. Hãy hiển thị lỗi hữu ích cho người dùng và ghi log an toàn để điều tra khi cần.

## 17. Kiểm thử bằng DevTools và Network

### Bước 1 — Xem phần tử trong DOM

Mở trang demo do bạn quản lý, vào **DevTools → Elements** và tìm:

```html
<input type="hidden" name="product_id" value="SP-101">
```

Hidden input có thể không xuất hiện trên màn hình nhưng **vẫn có mặt trong DOM**. Nhớ phân biệt **View Source** (HTML ban đầu) với **Elements** (DOM sau khi trình duyệt và script xử lý).

### Bước 2 — Dùng `FormData` để đọc danh sách entry

Với form có `id="cart-form"`:

```js
const form = document.querySelector("#cart-form");
const data = new FormData(form);

console.log([...data.entries()]);
console.log(data.get("product_id"));
console.log(data.getAll("product_id"));
```

`getAll()` rất hữu ích để tìm ra tên lặp, ví dụ nhiều hidden input `product_id` vô tình có trong cùng form. `new FormData(form)` chỉ đọc dữ liệu; không gửi request.

### Bước 3 — Thử sửa giá trị trong môi trường được phép

Trong bản demo/test riêng, đổi `product_id` hoặc `quantity` bằng DevTools hay Console rồi gửi. Backend phải nhận biết trường hợp không hợp lệ và phản hồi phù hợp. **Mục đích kiểm thử không phải chứng minh “có thể chỉnh HTML” (điều đó là hiển nhiên), mà chứng minh backend không tin mù quáng vào giá trị đã chỉnh**.

### Bước 4 — Kiểm tra request trong Network

1. Mở **Network** trước khi nhấn Gửi.
2. Xem request tới `action`, method, URL, phần dữ liệu form và mã trạng thái.
3. So sánh giá trị HTML ban đầu, giá trị hiện tại trong DOM và giá trị thật ở request.
4. Kiểm tra phản hồi cho giá trị đúng, sai kiểu, thiếu, trùng tên hoặc không được phép.
5. Không gửi thông tin thật hoặc token sản xuất vào dịch vụ thử nghiệm không đáng tin.

### Bước 5 — Tắt CSS và JavaScript

Vô hiệu hóa CSS và JavaScript rồi tải lại trang:

- Hidden input vẫn có thể tham gia gửi form gốc như thiết kế.
- Người dùng vẫn đọc được tên sản phẩm, nhãn số lượng, thông báo và nút gửi.
- Nếu một giá trị hidden chỉ được tạo bằng JavaScript, nó có thể không tồn tại khi script lỗi. Backend phải xử lý trường thiếu an toàn, không coi thiếu một “mã xác nhận” là đã được xác nhận.
- Các bước có ý nghĩa nghiệp vụ cần có đường dự phòng mà không phụ thuộc script, hoặc thông báo rõ tính năng không khả dụng.

### Bước 6 — Kiểm tra lỗi và ranh giới phân quyền

Thử bằng các phiên người dùng hợp lệ khác nhau trong môi trường test. Một mã bản ghi có thể hợp lệ về cú pháp nhưng không thuộc quyền của người gửi. Xác nhận backend **không trả dữ liệu hoặc thực hiện thay đổi** chỉ vì một hidden input chứa ID đúng format.

Khi viết kiểm thử tự động, kết hợp kiểm thử hợp lệ, giá trị sai, thiếu trường, trường trùng và quyền không phù hợp. Không chỉ kiểm tra trang hoạt động khi dữ liệu do giao diện của bạn tạo ra đều “đẹp”.

## 18. Những lỗi và ngộ nhận phổ biến

| Lỗi hoặc ngộ nhận | Vì sao sai hoặc rủi ro | Hướng khắc phục |
| --- | --- | --- |
| “Hidden input không hiển thị nên không ai đọc được.” | Giá trị có trong HTML/DOM/request của client. | Không đặt bí mật ứng dụng trong markup. |
| “Hidden input không thể bị sửa.” | Người dùng hoặc script kiểm soát client có thể sửa/gửi dữ liệu riêng. | Kiểm tra mọi giá trị ở backend. |
| “Đã dùng POST nên dữ liệu đáng tin.” | POST chỉ quy định cách truyền, không chứng minh nguồn hoặc quyền. | HTTPS, xác thực, phân quyền, validation, CSRF khi cần. |
| “`product_id` có trong hidden nghĩa là mặt hàng được phép mua.” | ID không chứng minh quyền hoặc trạng thái sản phẩm. | Tra catalog và kiểm tra quyền/tồn kho. |
| “`unit_price` và `total` nằm trong hidden là giá chắc chắn.” | Client có thể thay giá. | Tự tính giá từ nguồn có thẩm quyền. |
| “`role=admin` trong form tạo quyền admin.” | Phân quyền không đến từ field client. | Quyền được xác định phía server. |
| “Hidden CSRF token có tên đúng là đã bảo vệ.” | Token cần khó đoán, gắn ngữ cảnh và được kiểm chứng. | Triển khai cơ chế CSRF hoàn chỉnh. |
| “CSRF token hợp lệ là người dùng có quyền thao tác.” | CSRF và kiểm tra quyền là hai mục tiêu khác nhau. | Xác thực/ủy quyền riêng với CSRF. |
| “`display: none` làm input không được gửi.” | CSS không tự loại input khỏi entry list. | Dùng `disabled` nếu thực sự muốn không gửi. |
| “`readonly` hoặc `password` là bảo vệ bí mật.” | Chỉ thay đổi tương tác/hiển thị ở client. | Kiểm tra phía server; không chứa bí mật trong client. |
| “Hidden input thiếu `name` vẫn gửi vì có `id`.” | `id` không tự là tên entry. | Khai báo `name` phù hợp. |
| “Checkbox ẩn mặc định chắc chắn được giá trị cuối.” | Khi checkbox checked, hai entry cùng tên có thể cùng gửi. | Định nghĩa chính xác cách backend xử lý. |
| “Mọi hidden cùng tên tự gộp thành một mảng.” | Form data là danh sách entry; backend có thể diễn giải khác nhau. | Xử lý `getAll`/nhiều giá trị có chủ đích. |
| “Có `required` là server không cần kiểm tra.” | Client validation có thể bị bỏ qua. | Kiểm tra loại, phạm vi, trạng thái nghiệp vụ ở server. |
| “Token ký thì luôn bí mật.” | Chữ ký bảo đảm tính toàn vẹn nếu hợp lệ, không tự mã hóa nội dung. | Không chứa dữ liệu bí mật ở client khi không cần. |
| “Đưa khóa ký vào hidden để client xác minh.” | Khóa ký sẽ lộ cho người nhận HTML. | Giữ khóa ở hệ thống đáng tin cậy. |
| “HTML validator chứng minh endpoint an toàn.” | Validator chỉ kiểm tra cú pháp, không kiểm tra backend. | Thử request thật và kiểm thử phân quyền. |

## 19. Bài thực hành: phân biệt dữ liệu gửi và dữ liệu được phép tin

### 19.1. Tình huống

Ứng dụng mẫu có trang cập nhật giỏ hàng cho người dùng **U-007**, được xác thực bằng phiên máy chủ. Người dùng có một dòng giỏ hàng `ITEM-01` liên kết với sản phẩm `SP-101`. Dữ liệu chính thức phía máy chủ:

| Dữ kiện | Giá trị |
| --- | --- |
| Người dùng đang đăng nhập | `U-007` |
| Dòng giỏ hàng thuộc người dùng | `ITEM-01` |
| Mã sản phẩm của dòng này | `SP-101` |
| Đơn giá chính thức của `SP-101` | **180.000 đ/chiếc** |
| Số lượng cho phép | Số nguyên từ **1 đến 5** |
| Thao tác hợp lệ | Cập nhật số lượng của `ITEM-01` |
| CSRF token đang hợp lệ cho phiên | `T-VALID-SESSION` (ký hiệu minh họa) |

Giả định `ITEM-02` thuộc về **một người dùng khác** và `SP-999` không tồn tại. Token `T-VALID-SESSION` là **ký hiệu tượng trưng cho bài tập**, không phải token an toàn để dùng thật.

Form ban đầu:

```html
<form action="/gio-hang/cap-nhat" method="post">
  <input type="hidden" name="cart_item_id" value="ITEM-01">
  <input type="hidden" name="user_id" value="U-007">
  <input type="hidden" name="unit_price" value="180000">
  <input type="hidden" name="csrf_token"
         value="T-VALID-SESSION">

  <label for="qty-practice">Số lượng</label>
  <input id="qty-practice" name="quantity"
         type="number" min="1" max="5"
         step="1" value="2" required>

  <button type="submit">Cập nhật giỏ hàng</button>
</form>
```

### 19.2. Nhiệm vụ

1. Liệt kê tất cả cặp `name/value` được gửi khi form ở trạng thái ban đầu, không có JavaScript thay đổi dữ liệu.
2. Tính tổng tham khảo cho `SP-101` với số lượng `2` theo đơn giá phía máy chủ.
3. Cho biết **bốn trường** `cart_item_id`, `user_id`, `unit_price` và `csrf_token` được phép backend tin ở mức nào.
4. Giả sử yêu cầu gửi `cart_item_id=ITEM-02`, các trường khác không đổi. Backend phải làm gì?
5. Giả sử yêu cầu gửi `quantity=2` nhưng `unit_price=1000`. Tổng tiền phía server nên là bao nhiêu nếu mọi điều kiện khác hợp lệ?
6. Giả sử `csrf_token` thiếu hoặc sai. Vì sao backend phải từ chối thao tác thay đổi trạng thái theo cơ chế CSRF?
7. Giả sử `quantity=0`, `quantity=6`, `quantity=1.5` hoặc `quantity=abc`. Nêu lý do từ chối từng trường hợp.
8. Viết lại HTML để **không gửi `user_id` và `unit_price`**. Giữ `cart_item_id`, `csrf_token`, trường số lượng và nút gửi, nhưng nói rõ server vẫn phải kiểm tra quyền và giá.
9. Viết đoạn `FormData` đọc dữ liệu của form; thử trong bản demo được phép thay `cart_item_id` bằng giá trị khác rồi quan sát.
10. Giải thích vì sao `type="hidden"` không thay thế xác thực, phân quyền hoặc chữ ký dữ liệu.

### 19.3. Tự đối chiếu: dữ liệu form và kết quả tính

Danh sách entry ban đầu:

| Tên | Giá trị | Vai trò |
| --- | --- | --- |
| `cart_item_id` | `ITEM-01` | Xác định đối tượng được yêu cầu cập nhật, **không chứng minh quyền**. |
| `user_id` | `U-007` | Giá trị client gửi, **không dùng để xác thực danh tính**. |
| `unit_price` | `180000` | Giá do client gửi, **không được dùng làm giá quyết định**. |
| `csrf_token` | `T-VALID-SESSION` | Chỉ có ý nghĩa khi được backend kiểm chứng theo cơ chế thực. |
| `quantity` | `2` | Giá trị nhập cần kiểm tra kiểu và giới hạn. |

Giá chính thức phía server là **180.000 đ/chiếc**. Với `quantity=2`, tổng minh họa trước phí/ưu đãi/thuế là:

```text
180.000 x 2 = 360.000 đồng
```

Nếu client đổi `unit_price` thành `1000`, **tổng vẫn là 360.000 đồng** khi backend dùng catalog và mọi điều kiện khác không thay đổi. Nếu dòng giỏ hàng `ITEM-02` thuộc người khác, backend **phải từ chối cập nhật**, dù ID có định dạng đúng và token CSRF của người thao tác có thể hợp lệ.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `ITEM-01`, `quantity=2`, token hợp lệ | Kiểm tra quyền, version/giỏ hàng, tồn kho; sau đó có thể cập nhật. |
| `ITEM-02` của người dùng khác | **Từ chối do không có quyền**, không sửa dòng giỏ. |
| `unit_price=1000` | **Bỏ qua giá client**, tính lại từ catalog. |
| CSRF token thiếu/sai | **Từ chối** thao tác có tác động trạng thái theo cơ chế CSRF. |
| `quantity=0` | Không thuộc khoảng 1–5. |
| `quantity=6` | Lớn hơn mức tối đa. |
| `quantity=1.5` | Không phải số nguyên. |
| `quantity=abc` | Không chuyển thành số nguyên hợp lệ. |

### 19.4. Tự đối chiếu: HTML được đơn giản hóa

```html
<form id="cart-update" action="/gio-hang/cap-nhat" method="post">
  <input type="hidden" name="cart_item_id" value="ITEM-01">

  <!-- Server thay bằng token thực có hiệu lực cho phiên. -->
  <input type="hidden" name="csrf_token"
         value="{{ csrf_token_from_server }}">

  <label for="cart-quantity">Số lượng</label>
  <input id="cart-quantity" name="quantity"
         type="number" min="1" max="5"
         step="1" value="2" required>

  <button type="submit">Cập nhật giỏ hàng</button>
</form>
```

Backend lấy `user_id` từ **phiên đã xác thực**, kiểm tra `ITEM-01` thuộc giỏ của user đó, đọc giá từ catalog và tính tổng. Token được **render và xác minh** theo quy tắc chống CSRF thật. Không cần và không nên gửi `user_id` hay `unit_price` trong form chỉ để backend “tin” hai giá trị ấy.

### 19.5. Tự đối chiếu bằng `FormData`

```js
const form = document.querySelector("#cart-update");
const before = new FormData(form);

console.log([...before.entries()]);
// cart_item_id, csrf_token, quantity

const hiddenId = form.elements.namedItem("cart_item_id");
hiddenId.value = "ITEM-02"; // Chỉ thao tác trên môi trường demo được phép.

const after = new FormData(form);
console.log(after.get("cart_item_id")); // "ITEM-02"
```

Thí nghiệm này chứng minh hidden input **có thể bị thay** ở phía client, không chứng minh backend có lỗ hổng. Kết quả bảo mật phụ thuộc liệu backend có **từ chối cập nhật `ITEM-02` không thuộc quyền của `U-007`** và có kiểm tra token, số lượng, giá cùng điều kiện nghiệp vụ hay không.

## 20. Danh sách kiểm tra khi sử dụng hidden input

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Hidden input có thật sự cần thiết? | Dùng để truyền giá trị bổ trợ/định danh hợp lý, không phải cất bí mật. |
| `name` và `value` có rõ mục đích? | Backend biết ý nghĩa và quy tắc dữ liệu từng trường. |
| Trường có được gửi không? | Đã kiểm tra `name`, `disabled`, form owner và giá trị hiện tại. |
| Client sửa hoặc xóa trường thì sao? | Backend có hành vi kiểm tra/từ chối an toàn. |
| Có nhiều entry cùng tên thì sao? | Backend có chính sách xử lý hoặc từ chối rõ ràng. |
| Trường chứa ID đối tượng? | Đã kiểm tra quyền trên **đối tượng** với người dùng/phiên thực. |
| Trường chứa giá/chiết khấu/quyền? | Backend không dùng nó làm quyết định không cần xác minh. |
| Trường chứa CSRF token? | Token an toàn, đúng ngữ cảnh, được server đối chiếu khi cần. |
| Form gửi GET hay POST? | Không đưa dữ liệu nhạy cảm vào URL; dùng HTTPS và method phù hợp. |
| Dữ liệu được render vào HTML? | Giá trị được escape đúng ngữ cảnh, không để xảy ra injection. |
| Form cần dùng khi JS lỗi? | Nút submit, `action` và nhãn điều khiển hoạt động theo HTML gốc. |
| Đã kiểm tra thực tế? | Có thử trong Network, FormData và các ca thiếu/sai/trùng/quyền. |

## 21. Tài liệu tra cứu

- [WHATWG HTML Living Standard — `input` hidden state](https://html.spec.whatwg.org/multipage/input.html#hidden-state-(type=hidden)): ngữ nghĩa và quy tắc riêng của hidden input.
- [WHATWG HTML Living Standard — Form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html): quan hệ sở hữu form và thuật toán tạo entry list.
- [WHATWG HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission): cách tạo và gửi dữ liệu biểu mẫu.
- [MDN — `<input type="hidden">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/hidden): cú pháp, mục đích và cảnh báo dữ liệu không bí mật.
- [MDN — `<form>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form): `action`, `method` và cơ chế gửi.
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData): cách đọc các entry trong DOM.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): thiết kế và kiểm chứng CSRF token cùng phòng thủ bổ sung.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): kiểm tra quyền ở backend thay vì tin dữ liệu client.
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): xác thực kiểu dữ liệu, phạm vi và quy tắc nghiệp vụ.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): tạo biểu mẫu có nhãn và điều khiển dễ tiếp cận.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp HTML; không xác minh thiết kế bảo mật backend.

## Ghi nhớ

**`<input type="hidden">` chỉ ẩn điều khiển khỏi giao diện nhập liệu, không che giấu hoặc xác thực dữ liệu.** Nó có thể tạo entry `name/value` như những trường khác; người dùng hoặc script có thể đọc và sửa giá trị phía client. Dùng hidden input cho định danh bổ trợ hoặc CSRF token khi phù hợp, nhưng **backend phải xác thực phiên, kiểm tra quyền, loại dữ liệu, phạm vi, trạng thái đối tượng và tự tính giá**. CSRF token có hiệu quả khi được tạo/đối chiếu an toàn, không phải vì người dùng không nhìn thấy. Với thông tin quan trọng, hãy thiết kế HTML có ngữ nghĩa và form gửi được khi JavaScript lỗi, đồng thời kiểm thử cả request bị chỉnh sửa trong môi trường được phép trước khi triển khai.
