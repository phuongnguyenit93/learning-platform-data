# autocomplete và các token mô tả thông tin người dùng

Khi điền biểu mẫu đặt hàng, đăng ký hoặc cập nhật hồ sơ, người dùng thường phải nhập lại họ tên, email, số điện thoại và địa chỉ. Trình duyệt hoặc trình quản lý thông tin cá nhân có thể giúp **đề xuất và tự điền** các giá trị đã được người dùng cho phép lưu. Thuộc tính `autocomplete` trong HTML là cách tác giả trang **mô tả ý nghĩa của từng trường nhập**, để phần mềm biết trường nào đang hỏi tên, trường nào hỏi địa chỉ giao hàng, mã bưu chính hoặc mật khẩu hiện tại.

Điểm quan trọng: `autocomplete` **không tự tạo dữ liệu người dùng**, không bảo đảm trường sẽ được tự điền, không thay thế nhãn, không xác minh dữ liệu và không thay thế những biện pháp bảo mật cần thiết. Nó là thông tin ngữ nghĩa bổ sung cho một biểu mẫu đã được xây dựng đúng.

Bài này thuộc chương **Thiết kế dữ liệu nhập** của module **WEB_HTML**. Mục tiêu chung của module là xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi kết nối chậm hoặc có lỗi. Bài học tập trung vào **các token autocomplete mô tả thông tin người dùng**, cách nhóm trường và thiết kế biểu mẫu bền vững kể cả khi tính năng tự điền không có sẵn.

Sau bài học, bạn có thể:

- Phân biệt `autocomplete` với `name`, `id`, `type`, `<label>` và kiểm tra ràng buộc.
- Viết các token phù hợp cho họ tên, thông tin tổ chức, liên hệ, địa chỉ, tài khoản, mật khẩu, mã xác minh và một số thông tin thanh toán.
- Hiểu cách dùng `section-*`, `shipping`, `billing` và từ gợi ý loại liên hệ như `home`, `work` để phân biệt những trường cùng loại.
- Nhận diện cú pháp token đúng thứ tự và sửa các lỗi thường gặp như token tự đặt không hợp lệ hoặc dùng dấu phẩy.
- Đảm bảo biểu mẫu có nhãn dễ tiếp cận, dùng được bằng bàn phím, hoạt động khi JavaScript/CSS lỗi và được kiểm tra lại ở máy chủ.
- Kiểm thử việc tự điền với dữ liệu giả định, không đưa thông tin cá nhân hoặc bí mật thật vào tài liệu và công cụ ghi log.

## 1. autocomplete trả lời câu hỏi gì?

Một `<input>` có thể chứa số điện thoại, mã khóa học, mã bưu chính hoặc mã xác minh. Nếu chỉ nhìn vào `type="text"`, trình duyệt khó biết **người dùng được yêu cầu nhập loại thông tin gì**. Thuộc tính `autocomplete` mô tả mục đích đó.

```html
<form action="/ho-so" method="post">
  <label for="full-name">Họ và tên</label>
  <input
    id="full-name"
    name="full_name"
    type="text"
    autocomplete="name">

  <label for="contact-email">Địa chỉ email</label>
  <input
    id="contact-email"
    name="email"
    type="email"
    autocomplete="email">

  <button type="submit">Lưu hồ sơ</button>
</form>
```

Trong ví dụ:

- `<label>` cho người dùng biết trường yêu cầu thông tin gì.
- `id` liên kết trường với `for` của label.
- `name` xác định **khóa dữ liệu được gửi lên máy chủ**; đây là tên do ứng dụng lựa chọn.
- `type` xác định kiểu điều khiển và một số hành vi, như bàn phím email và kiểm tra dạng email cơ bản.
- `autocomplete="name"` và `autocomplete="email"` là những **token chuẩn** mô tả loại thông tin để trình duyệt xem xét tự điền.
- `action` và `method` quyết định cách biểu mẫu được gửi; hai thuộc tính này không bị thay thế bởi autocomplete.

`autocomplete` không đổi nội dung của nhãn và không tự đặt giá trị vào thuộc tính HTML `value`. Dữ liệu có thể được phần mềm tự điền vào **trạng thái hiện tại của điều khiển** sau khi tài liệu được tải, tùy thiết bị, dữ liệu được lưu, chính sách và lựa chọn của người dùng.

### 1.1. Không có dữ liệu lưu sẵn thì sao?

Nếu trình duyệt chưa có thông tin được phép sử dụng, người dùng đơn giản **nhập bằng tay**. Form vẫn phải dùng được bình thường. Vì vậy, chức năng tự điền nên được xem như một **cải tiến trải nghiệm** chứ không phải điều kiện bắt buộc để hoàn tất công việc.

### 1.2. Token không phải tên biến của lập trình viên

```html
<!-- Cách viết đúng: name do ứng dụng đặt, autocomplete dùng token chuẩn. -->
<input name="customer_full_name" autocomplete="name">

<!-- Token sau không phải từ khóa chuẩn cho họ tên. -->
<input name="customer_full_name" autocomplete="fullname">
```

`customer_full_name` có thể là tên trường hợp lệ do ứng dụng quyết định. Ngược lại, `fullname` không phải token chuẩn trong danh sách autocomplete; dùng nó có thể khiến trình duyệt không nhận diện ý định của trường. Không tự đặt ra token rồi kỳ vọng trình duyệt hiểu.

## 2. Cú pháp: on, off hoặc danh sách token có thứ tự

Giá trị của `autocomplete` có hai kiểu sử dụng phổ biến:

1. **Chế độ tổng quát:** `autocomplete="on"` hoặc `autocomplete="off"`.
2. **Mô tả chi tiết:** một danh sách token chuẩn, viết theo **thứ tự** trong cùng chuỗi và cách nhau bằng khoảng trắng.

```html
<!-- Cho phép trình duyệt áp dụng hành vi tự điền theo cơ chế thông thường. -->
<input name="display_name" autocomplete="on">

<!-- Gợi ý không tự điền trường này. -->
<input name="temporary_reference" autocomplete="off">

<!-- Chỉ rõ loại dữ liệu cần tự điền. -->
<input name="user_email" type="email" autocomplete="email">

<!-- Nhóm dữ liệu theo địa chỉ nhận hàng. -->
<input name="ship_address" autocomplete="shipping street-address">
```

`on` và `off` không phải các token chỉ rõ thông tin người dùng. Chúng chỉ biểu thị ý định tổng quát của tác giả. Trong khi đó, `email`, `street-address`, `postal-code`… cho trình duyệt biết trường có **ý nghĩa cụ thể**.

### 2.1. Mẫu sắp xếp token

Ở dạng mô tả chi tiết, có thể hình dung trật tự như sau:

```text
[section-<tên-nhóm>] [shipping | billing]
[home | work | mobile | fax | pager]
<tên-trường-autocomplete> [webauthn]
```

Đây là **sơ đồ khái quát**, không phải mọi token đều dùng được với mọi loại trường: phần chỉ loại liên hệ `home/work/mobile/fax/pager` chỉ phù hợp với những trường liên hệ mà chuẩn cho phép, như email, điện thoại hoặc địa chỉ nhắn tin. Từ `webauthn` là thành phần đặc biệt ở cuối một số khai báo phục vụ đăng nhập có điều kiện qua WebAuthn; nó không được thêm tùy tiện vào trường địa chỉ.

Những ví dụ thông dụng, hợp lý:

```html
<input autocomplete="given-name">
<input autocomplete="shipping address-line1">
<input autocomplete="billing postal-code">
<input autocomplete="section-student email">
<input autocomplete="section-contact work tel">
<input autocomplete="username">
<input autocomplete="current-password">
```

Các quy tắc:

- Nếu có `section-*`, token này đứng **đầu tiên**; phần sau `section-` dùng một định danh gồm các ký tự chữ/số phù hợp để phân biệt nhóm.
- Nếu có `shipping` hoặc `billing`, chúng đứng sau `section-*` (nếu có) và trước tên trường.
- Một số trường liên hệ có thể dùng `home`, `work` hoặc chỉ dẫn tương ứng ở vị trí được phép.
- **Tên trường chuẩn** như `email`, `postal-code`, `family-name` là phần mô tả cốt lõi.
- Token được phân tách bằng **khoảng trắng**, không viết thành danh sách ngăn bởi dấu phẩy.
- Không phải tên trường nào cũng được phép xuất hiện ở mọi loại phần tử nhập; hãy dùng token đúng với dữ liệu đang yêu cầu.

Ví dụ sai cần tránh:

```html
<!-- Sai thứ tự: section phải đứng đầu nếu có. -->
<input autocomplete="email section-student">

<!-- Không phải cú pháp danh sách token chuẩn. -->
<input autocomplete="shipping, postal-code">

<!-- Không thể kết hợp on với một token mô tả riêng như thế này. -->
<input autocomplete="on email">

<!-- Không mô tả đúng loại dữ liệu đang nhập. -->
<input name="phone" type="tel" autocomplete="postal-code">
```

### 2.2. autocomplete trên form và trên từng trường

Bạn có thể đặt `autocomplete="on"` hoặc `autocomplete="off"` ở `<form>` để đặt ý định tổng quát. Với từng trường, mô tả chi tiết bằng token thường hữu ích hơn:

```html
<form action="/lien-he" method="post" autocomplete="on">
  <label for="name-contact">Họ tên</label>
  <input id="name-contact" name="name" autocomplete="name">

  <label for="email-contact">Email</label>
  <input id="email-contact" name="email"
         type="email" autocomplete="email">

  <button type="submit">Gửi thông tin</button>
</form>
```

`on/off` trên form không thay thế việc đặt label và cũng không nhất thiết điều khiển tuyệt đối trình quản lý mật khẩu. Các trường có mô tả chi tiết vẫn giúp trình duyệt nhận biết mục đích rõ hơn.

**Ngoại lệ đáng nhớ:** `<input type="hidden">` có quy tắc autocomplete riêng; nó có thể dùng các token mô tả ý nghĩa trong trường hợp phù hợp, nhưng không dùng `autocomplete="on"` hoặc `"off"` như trường nhập thông thường. Bài này tập trung các điều khiển người dùng nhìn thấy và chỉnh sửa.

## 3. Nhóm token cho họ tên và thông tin cá nhân

Không có một cách chia họ tên phù hợp với mọi quốc gia hoặc mọi hệ thống. HTML cung cấp cả token cho **họ tên đầy đủ** và các token thành phần.

| Token | Thông tin mô tả | Ví dụ ngữ cảnh |
| --- | --- | --- |
| `name` | Họ tên đầy đủ | Một ô “Họ và tên”. |
| `honorific-prefix` | Danh xưng phía trước tên | Ô danh xưng khi hệ thống thực sự cần. |
| `given-name` | Phần tên được gọi/given name | Trường riêng cho tên. |
| `additional-name` | Thành phần tên bổ sung, ví dụ tên đệm theo cách biểu mẫu phân chia | Trường tên đệm nếu cần. |
| `family-name` | Họ/family name | Trường riêng cho họ. |
| `honorific-suffix` | Hậu tố danh xưng | Trường đặc thù nếu cần. |
| `nickname` | Tên thường gọi | Tên hiển thị khác họ tên pháp lý. |
| `organization-title` | Chức danh/vị trí công việc | Chức danh liên hệ doanh nghiệp. |
| `organization` | Tên cơ quan/tổ chức | Tên đơn vị. |
| `bday` | Ngày sinh trong một trường | Trường ngày sinh toàn phần. |
| `bday-day`, `bday-month`, `bday-year` | Thành phần ngày, tháng, năm sinh | Ba trường tách riêng nếu có lý do. |
| `language` | Ngôn ngữ ưu tiên | Ngôn ngữ giao tiếp theo quy ước phù hợp. |
| `sex` | Thông tin giới tính theo ngữ nghĩa của token | Chỉ hỏi khi cần thiết và có cơ sở rõ. |
| `url`, `photo` | URL trang cá nhân hoặc ảnh | Thông tin hồ sơ nếu hệ thống cần. |

### 3.1. Một trường họ tên so với nhiều trường

Nếu sản phẩm chỉ cần tên để hiển thị, lựa chọn đơn giản thường là một ô:

```html
<label for="ho-ten">Họ và tên</label>
<input id="ho-ten"
       name="full_name"
       type="text"
       autocomplete="name">
```

Nếu hệ thống có nhu cầu rõ ràng phải lưu họ và tên riêng:

```html
<label for="ho">Họ</label>
<input id="ho" name="family_name" autocomplete="family-name">

<label for="ten">Tên</label>
<input id="ten" name="given_name" autocomplete="given-name">
```

Tránh giả định thứ tự và cấu trúc tên của mọi người đều giống một mô hình văn hóa duy nhất. Token là mô tả ngữ nghĩa, không phải quy tắc bắt buộc cách con người đặt tên. Nếu hệ thống không thực sự cần chia nhỏ, một trường `name` có thể giảm thao tác và lỗi nhập.

### 3.2. Sinh nhật, tổ chức và những thông tin không cần thiết

```html
<label for="birthday">Ngày sinh (nếu cần)</label>
<input id="birthday"
       name="birthday"
       type="date"
       autocomplete="bday">

<label for="company">Tên tổ chức</label>
<input id="company"
       name="organization"
       autocomplete="organization">
```

Khi một tính năng không cần ngày sinh hoặc thông tin tổ chức, **không thêm trường chỉ vì có token**. Việc thiết kế dữ liệu nhập tốt bao gồm **giảm lượng dữ liệu cá nhân cần thu thập**. Trình duyệt có thể không hỗ trợ tự điền cho mọi token, nhưng trường phải vẫn có nhãn, hướng dẫn, định dạng và luồng nhập thủ công hợp lý.

## 4. Email, điện thoại và thông tin liên hệ

Với thông tin liên hệ, các token thường gặp là:

| Token | Ý nghĩa |
| --- | --- |
| `email` | Địa chỉ email. |
| `tel` | Số điện thoại đầy đủ theo cách biểu mẫu yêu cầu. |
| `tel-country-code` | Mã vùng điện thoại quốc gia. |
| `tel-national` | Phần số quốc gia, không bao gồm mã quốc gia. |
| `tel-area-code` | Mã vùng địa lý nếu cách chia số yêu cầu. |
| `tel-local` | Số nội hạt. |
| `tel-local-prefix`, `tel-local-suffix` | Thành phần của số nội hạt khi cần chia. |
| `tel-extension` | Số máy lẻ. |
| `impp` | Địa chỉ giao thức nhắn tin tức thời, nếu thực sự phù hợp. |

Thông thường, **một trường điện thoại đầy đủ** là cách ít gây nhầm lẫn hơn việc chia số thành nhiều mảnh:

```html
<label for="phone">Số điện thoại liên hệ</label>
<input id="phone"
       name="phone"
       type="tel"
       autocomplete="tel"
       inputmode="tel">
```

`type="tel"` có thể giúp thiết bị di động đưa ra bàn phím nhập số điện thoại. Nó **không tự kiểm tra định dạng của mọi quốc gia**, và `autocomplete="tel"` cũng không chứng minh giá trị được điền là số điện thoại hiện đang hoạt động. Phía máy chủ vẫn cần kiểm tra theo yêu cầu thực tế.

### 4.1. Phân biệt liên hệ cá nhân và công việc

Nếu một form có hai ô email khác nhau, đừng để chúng cùng mô tả một thông tin một cách mơ hồ:

```html
<fieldset>
  <legend>Thông tin liên hệ</legend>

  <label for="email-personal">Email cá nhân</label>
  <input id="email-personal"
         name="personal_email"
         type="email"
         autocomplete="home email">

  <label for="email-work">Email công việc</label>
  <input id="email-work"
         name="work_email"
         type="email"
         autocomplete="work email">
</fieldset>
```

`home` và `work` là những **gợi ý loại liên hệ** theo cú pháp autocomplete; chúng không thay thế việc viết nhãn rõ ràng. Nếu trình duyệt chưa có hai thông tin khác nhau, người dùng vẫn nhập được. Không nên yêu cầu cả hai địa chỉ email trừ khi sản phẩm có nhu cầu cụ thể.

Có thể thêm `section-*` để phân nhóm rõ hơn khi một trang có nhiều biểu mẫu hoặc nhiều người liên hệ:

```html
<input name="student_email"
       type="email"
       autocomplete="section-student home email">

<input name="guardian_email"
       type="email"
       autocomplete="section-guardian home email">
```

Ví dụ rút gọn này chỉ nhấn mạnh giá trị autocomplete; trong form hoàn chỉnh, **mỗi ô phải có label**, ID duy nhất và các hướng dẫn cần thiết.

## 5. Địa chỉ: street-address, address-line, address-level và country

Địa chỉ là nhóm dễ gây lỗi vì cách viết và phân cấp hành chính khác nhau giữa các quốc gia. Các token giúp mô tả **vai trò từng trường**, nhưng không tự quyết định định dạng địa chỉ đúng tại mọi địa phương.

| Token | Vai trò khái quát |
| --- | --- |
| `street-address` | Địa chỉ đường phố/địa chỉ giao nhận đầy đủ trong một trường nhiều dòng khi phù hợp. |
| `address-line1` | Dòng địa chỉ thứ nhất. |
| `address-line2` | Dòng địa chỉ thứ hai, thường dùng cho thông tin bổ sung. |
| `address-line3` | Dòng địa chỉ thứ ba nếu biểu mẫu cần. |
| `address-level1` | Cấp hành chính rộng nhất bên dưới quốc gia, chẳng hạn tỉnh/bang theo mô hình dữ liệu. |
| `address-level2` | Cấp hành chính tiếp theo theo cách phân chia địa chỉ của ứng dụng/quốc gia. |
| `address-level3`, `address-level4` | Những cấp nhỏ hơn nếu thật sự có các trường tương ứng. |
| `postal-code` | Mã bưu chính. |
| `country` | Mã quốc gia, thường theo định dạng mã ngắn như `VN`. |
| `country-name` | Tên quốc gia dưới dạng văn bản như `Việt Nam`. |

### 5.1. Một trường nhiều dòng hay nhiều trường tách biệt?

Một địa chỉ ghi trong một `<textarea>`:

```html
<label for="dia-chi-day-du">Địa chỉ giao hàng</label>
<textarea
  id="dia-chi-day-du"
  name="street_address"
  rows="3"
  autocomplete="shipping street-address"></textarea>
```

Nếu ứng dụng chia địa chỉ theo các dòng:

```html
<label for="duong">Số nhà, tên đường</label>
<input id="duong"
       name="address1"
       autocomplete="shipping address-line1">

<label for="bo-sung">Căn hộ, tầng hoặc thông tin bổ sung</label>
<input id="bo-sung"
       name="address2"
       autocomplete="shipping address-line2">
```

**Không coi `street-address` và `address-line1` là hai trường phải xuất hiện song song cho cùng một nội dung.** Chọn một mô hình nhập phù hợp: cả địa chỉ trong một ô hoặc chia thành những dòng có ý nghĩa. Nếu lặp lại yêu cầu cùng một giá trị, người dùng và trình duyệt có thể không biết nên điền gì.

### 5.2. Cấp hành chính cần gắn với mô hình dữ liệu thật

Ví dụ biểu mẫu cho một quốc gia có phân cấp tỉnh/thành và cấp nhỏ hơn:

```html
<label for="province">Tỉnh hoặc thành phố</label>
<input id="province"
       name="region1"
       autocomplete="shipping address-level1">

<label for="subregion">Khu vực hành chính cấp tiếp theo</label>
<input id="subregion"
       name="region2"
       autocomplete="shipping address-level2">
```

Các nhãn cụ thể và cấp `address-level1`/`address-level2` phải khớp với **mô hình địa chỉ mà sản phẩm đang sử dụng**. Tên gọi và cấp hành chính thay đổi theo quốc gia và có thể thay đổi theo thời gian; không nên áp một cấu trúc cố định của một quốc gia cho tất cả người dùng.

### 5.3. country và country-name khác nhau

```html
<label for="country-code">Quốc gia nhận hàng</label>
<select id="country-code"
        name="country_code"
        autocomplete="shipping country">
  <option value="">Chọn quốc gia</option>
  <option value="VN">Việt Nam</option>
  <option value="SG">Singapore</option>
</select>
```

Ở đây giá trị gửi lên máy chủ là **mã quốc gia** (ví dụ `VN`), nên token `country` phù hợp. Nếu trường nhận một chuỗi **tên quốc gia**, `country-name` mới phản ánh đúng mục đích. Chỉ dùng các lựa chọn và mã được sản phẩm hỗ trợ thật; danh sách hai quốc gia trong ví dụ chỉ là tập dữ liệu minh họa.

### 5.4. postal-code không phải mã xác minh

`postal-code` mô tả **mã bưu chính của địa chỉ**. Nó không phải token cho mã xác minh đăng nhập hoặc mã đơn hàng. Nếu trường nhận mã xác minh một lần, cần xem token `one-time-code`, không dùng postal-code chỉ vì cả hai có thể chứa chữ số.

## 6. Phân biệt địa chỉ giao hàng và địa chỉ thanh toán

Một biểu mẫu đặt hàng có thể cần **hai địa chỉ cùng loại** nhưng phục vụ hai mục đích khác nhau. Khi đó `shipping` và `billing` giúp trình duyệt nhận biết nhóm tương ứng.

```html
<form action="/dat-hang" method="post">
  <fieldset>
    <legend>Địa chỉ giao hàng</legend>

    <label for="ship-name">Người nhận</label>
    <input id="ship-name"
           name="shipping_name"
           autocomplete="shipping name"
           required>

    <label for="ship-address">Địa chỉ giao hàng</label>
    <textarea id="ship-address"
              name="shipping_address"
              autocomplete="shipping street-address"
              rows="3"
              required></textarea>

    <label for="ship-postal">Mã bưu chính</label>
    <input id="ship-postal"
           name="shipping_postal"
           autocomplete="shipping postal-code">
  </fieldset>

  <fieldset>
    <legend>Địa chỉ thanh toán</legend>

    <label for="bill-name">Tên người thanh toán</label>
    <input id="bill-name"
           name="billing_name"
           autocomplete="billing name"
           required>

    <label for="bill-address">Địa chỉ thanh toán</label>
    <textarea id="bill-address"
              name="billing_address"
              autocomplete="billing street-address"
              rows="3"
              required></textarea>

    <label for="bill-postal">Mã bưu chính thanh toán</label>
    <input id="bill-postal"
           name="billing_postal"
           autocomplete="billing postal-code">
  </fieldset>

  <button type="submit">Gửi thông tin đặt hàng</button>
</form>
```

`shipping` và `billing` **không tự chuyển dữ liệu tới địa chỉ nào**, cũng không gửi yêu cầu thanh toán. Chúng chỉ làm rõ rằng hai nhóm trường có cùng loại dữ liệu nhưng ngữ cảnh khác nhau. Việc gửi dữ liệu phụ thuộc vào `name`, form và máy chủ xử lý `/dat-hang`.

### 6.1. section-* khi có nhiều nhóm cùng mục đích

Nếu một trang thu thập địa chỉ cho **hai người nhận** hoặc hai đơn hàng khác nhau, chỉ dùng `shipping` có thể không đủ để phân biệt. Đặt thêm định danh `section-*`:

```html
<label for="recipient-a">Người nhận A</label>
<input id="recipient-a"
       name="recipient_a_name"
       autocomplete="section-recipientA shipping name">

<label for="recipient-a-address">Địa chỉ A</label>
<input id="recipient-a-address"
       name="recipient_a_address"
       autocomplete="section-recipientA shipping address-line1">

<label for="recipient-b">Người nhận B</label>
<input id="recipient-b"
       name="recipient_b_name"
       autocomplete="section-recipientB shipping name">

<label for="recipient-b-address">Địa chỉ B</label>
<input id="recipient-b-address"
       name="recipient_b_address"
       autocomplete="section-recipientB shipping address-line1">
```

Các token `section-recipientA` và `section-recipientB` giúp phân biệt **nhóm tự điền logic**. Chúng không phải nhãn mà người dùng nhìn thấy, không tự xác minh địa chỉ và không cần trùng `id` hoặc `name`. Để dễ duy trì, hãy dùng một quy tắc đặt tên nhóm ổn định, chẳng hạn `section-recipient1` và `section-recipient2`.

**Lưu ý:** ví dụ nhiều người nhận chỉ có nhãn cho các trường đang hiển thị; trong sản phẩm thật, dùng thêm `<fieldset><legend>` để phân biệt từng người nhận khi các nhóm trở nên dài.

### 6.2. Thứ tự token phải đúng

Các giá trị:

```html
autocomplete="section-order1 shipping address-line1"
autocomplete="section-order1 shipping postal-code"
autocomplete="section-order1 billing address-line1"
```

đều có cấu trúc **section → loại địa chỉ → tên trường**. Đừng đảo thành `shipping section-order1 address-line1`, vì vị trí của token section không còn đúng.

## 7. Tài khoản, mật khẩu và mã xác minh

Các token tự điền không chỉ mô tả hồ sơ và địa chỉ. Một số token hỗ trợ **đăng nhập, đăng ký và xác minh**.

| Token | Dùng khi |
| --- | --- |
| `username` | Trường định danh tài khoản; có thể là email nếu hệ thống dùng email làm tên đăng nhập. |
| `current-password` | Mật khẩu của tài khoản đã tồn tại. |
| `new-password` | Mật khẩu người dùng đang tạo hoặc thay đổi. |
| `one-time-code` | Mã xác minh dùng một lần được người dùng nhập. |
| `webauthn` | Token đặc biệt bổ sung ở cuối chuỗi trong luồng xác thực WebAuthn phù hợp, không phải token thông tin hồ sơ thông thường. |

### 7.1. Biểu mẫu đăng nhập

```html
<form action="/dang-nhap" method="post">
  <label for="login-user">Email đăng nhập</label>
  <input id="login-user"
         name="email"
         type="email"
         autocomplete="username"
         required>

  <label for="login-password">Mật khẩu</label>
  <input id="login-password"
         name="password"
         type="password"
         autocomplete="current-password"
         required>

  <button type="submit">Đăng nhập</button>
</form>
```

Ở đây `username` phù hợp dù tên hiển thị là “Email đăng nhập”, vì ứng dụng dùng địa chỉ email làm **định danh tài khoản**. Trong trang liên hệ thông thường, dùng `autocomplete="email"` thay vì username để mô tả email liên hệ.

### 7.2. Tạo mật khẩu mới

```html
<label for="register-password">Mật khẩu mới</label>
<input id="register-password"
       name="new_password"
       type="password"
       autocomplete="new-password"
       required>
```

Không dùng `autocomplete="current-password"` cho ô tạo mật khẩu mới chỉ vì cả hai là `type="password"`. Token mô tả **mục đích sử dụng**, không chỉ kiểu điều khiển.

### 7.3. Mã xác minh dùng một lần

```html
<label for="otp-code">Mã xác minh</label>
<input id="otp-code"
       name="verification_code"
       type="text"
       inputmode="numeric"
       autocomplete="one-time-code"
       required>
```

`one-time-code` giúp trình duyệt nhận biết mục đích của trường và có thể hỗ trợ đề xuất mã ở những môi trường phù hợp. `inputmode="numeric"` chỉ gợi ý bàn phím số cho thiết bị hỗ trợ; nó **không kiểm chứng mã** và không bảo đảm mọi mã đều chỉ gồm chữ số. Việc xác minh, giới hạn thời gian, chống thử đoán và bảo vệ phiên thuộc trách nhiệm của máy chủ.

Không ghi mã xác minh thật vào mã nguồn, log hoặc tài liệu thử nghiệm. Đừng cấm dán mã vì người dùng có thể cần sao chép từ ứng dụng xác thực hoặc trình quản lý.

### 7.4. WebAuthn không tự hoạt động chỉ vì có token

Trong một luồng đăng nhập hỗ trợ passkey/WebAuthn có **conditional mediation**, trường username có thể được đánh dấu tương ứng, ví dụ:

```html
<label for="account-id">Tên tài khoản</label>
<input id="account-id"
       name="username"
       autocomplete="username webauthn">
```

Token `webauthn` phải ở **cuối** danh sách. Nhưng thêm chuỗi này **không tự bật passkey**: ứng dụng còn phải triển khai luồng WebAuthn, xử lý yêu cầu/challenge và xác minh phản hồi đúng ở máy chủ. Nếu bài tập chỉ là form HTML cơ bản, bạn không cần thêm `webauthn`.

## 8. Token thanh toán và thông tin nhạy cảm

Một số token chuẩn mô tả dữ liệu thanh toán. Chúng hữu ích để nhận biết ý nghĩa trường trong những **hệ thống thanh toán được thiết kế và kiểm soát đúng**, không phải lời mời tự xây dựng chức năng lưu số thẻ.

| Token | Ý nghĩa |
| --- | --- |
| `cc-name` | Tên chủ thẻ như xuất hiện trên phương tiện thanh toán. |
| `cc-given-name`, `cc-additional-name`, `cc-family-name` | Thành phần tên chủ thẻ nếu hệ thống thật sự chia nhỏ. |
| `cc-number` | Số thẻ thanh toán. |
| `cc-exp` | Ngày hết hạn ở dạng kết hợp. |
| `cc-exp-month`, `cc-exp-year` | Tháng và năm hết hạn ở các trường riêng. |
| `cc-csc` | Mã bảo mật của thẻ. |
| `cc-type` | Loại/mạng thẻ nếu giao diện yêu cầu. |
| `transaction-currency`, `transaction-amount` | Đơn vị tiền tệ và số tiền giao dịch khi phù hợp với biểu mẫu. |

Ví dụ **chỉ để nhận diện token**, không phải form thanh toán có thể triển khai ngay:

```html
<label for="cardholder">Tên chủ thẻ</label>
<input id="cardholder"
       name="cardholder"
       autocomplete="cc-name">

<label for="expiry">Thời điểm hết hạn (MM/YY)</label>
<input id="expiry"
       name="expiry"
       autocomplete="cc-exp">
```

Trong ứng dụng thật, việc xử lý dữ liệu thẻ có yêu cầu bảo mật, quản trị và tuân thủ chuyên biệt. Thường nên ưu tiên **biểu mẫu do đơn vị thanh toán đáng tin cậy cung cấp**, chẳng hạn thành phần nhập liệu được cô lập, thay vì tự thu số thẻ, mã bảo mật và lưu chúng trên máy chủ ứng dụng. Thuộc tính autocomplete **không giải quyết** các yêu cầu này.

Ngay cả khi người dùng tự điền dữ liệu thanh toán, máy chủ vẫn phải kiểm tra tính hợp lệ và quyền thực hiện giao dịch. Không đưa số thẻ, mã bảo mật hoặc thông tin cá nhân vào analytics, URL, thông báo lỗi, tập dữ liệu thử nghiệm công khai.

## 9. autocomplete không thay nhãn, kiểu trường hay xác thực dữ liệu

Nhầm lẫn phổ biến nhất là nghĩ “đã có token chuẩn thì trình duyệt sẽ tự lo phần còn lại”. Thực tế, các thuộc tính có nhiệm vụ độc lập:

| Cơ chế | Giải quyết việc gì? | Không thay thế được gì? |
| --- | --- | --- |
| `<label for>` | Tên dễ thấy và tên có thể tiếp cận của trường. | Không cung cấp dữ liệu tự điền. |
| `id` | Định danh phần tử, liên kết label và mô tả. | Không phải khóa gửi form nếu thiếu name. |
| `name` | Khóa của dữ liệu biểu mẫu gửi lên máy chủ. | Không cho biết loại dữ liệu theo token chuẩn. |
| `type` | Điều khiển và hành vi nhập như email, tel, password, date. | Không bảo đảm đúng ngữ cảnh tự điền. |
| `autocomplete` | Mục đích dữ liệu của trường để hỗ trợ autofill. | Không xác thực, bảo mật hay tự tạo dữ liệu. |
| `required`, `minlength`, `pattern` | Kiểm tra ràng buộc ở trình duyệt theo khả năng hỗ trợ. | Không thay xác thực phía máy chủ. |
| `aria-describedby` | Gắn trường với đoạn mô tả hoặc thông báo lỗi. | Không thay nhãn hiển thị và autocomplete. |

### 9.1. Ví dụ một trường đúng cả ba lớp

```html
<label for="user-email">Địa chỉ email</label>
<p id="email-hint">Dùng email mà bạn có thể nhận thông báo.</p>
<input id="user-email"
       name="email"
       type="email"
       autocomplete="email"
       aria-describedby="email-hint"
       required>
```

- **Ngữ nghĩa của nhãn:** “Địa chỉ email”.
- **Kiểu trường:** `type="email"`.
- **Loại dữ liệu tự điền:** `autocomplete="email"`.
- **Tên gửi tới máy chủ:** `name="email"`.
- **Hướng dẫn thêm:** `aria-describedby`.

Người dùng vẫn có thể nhập một địa chỉ không tồn tại nhưng đúng cú pháp; trình duyệt không biết email đó có thực nhận thư hay không. Việc xác nhận địa chỉ hoặc gửi mã xác minh là một luồng khác.

### 9.2. Token cũng không phải luật chuyển đổi định dạng

`autocomplete="postal-code"` không tự loại bỏ khoảng trắng hoặc xác thực độ dài mã bưu chính của từng nước. `autocomplete="country"` không tự xây dựng danh sách quốc gia cho `<select>`. `autocomplete="bday"` không tự bảo đảm tuổi đủ điều kiện. Từng quy tắc cần được thiết kế, mô tả rõ và kiểm tra ở máy chủ nếu quan trọng.

## 10. Khả năng tiếp cận và trải nghiệm người dùng

Tự điền có thể giúp giảm thao tác, đặc biệt cho người sử dụng thiết bị di động, người có khó khăn về vận động hoặc người điền biểu mẫu nhiều trường. Nhưng điều đó chỉ hữu ích khi **trường được tổ chức dễ hiểu**.

### 10.1. Các nguyên tắc thiết kế

1. **Luôn có nhãn hiển thị.** Không dựa vào `placeholder` làm nhãn duy nhất: gợi ý có thể biến mất khi đã nhập/tự điền.
2. **Dùng token đúng ý nghĩa.** Đừng đánh dấu tên người nhận bằng `organization` chỉ để thử “kích hoạt” autofill.
3. **Nhóm trường liên quan bằng `fieldset/legend` khi cần.** `shipping` là gợi ý cho trình duyệt, còn `<legend>` cho người dùng biết nhóm hiện tại là địa chỉ giao hàng.
4. **Không khóa người dùng vào một lựa chọn tự điền.** Người dùng luôn phải có thể chỉnh sửa giá trị được gợi ý.
5. **Thông báo lỗi bằng chữ.** Không chỉ tô viền đỏ; gắn lỗi với trường nếu cần bằng `aria-describedby`, `aria-invalid` sau khi phát hiện lỗi.
6. **Tránh thu thập quá mức.** Chỉ yêu cầu thông tin cần cho công việc người dùng đang thực hiện.
7. **Giữ thứ tự Tab hợp lý.** Dùng thứ tự HTML đúng và các điều khiển thật, không ép `tabindex` dương.
8. **Để trình quản lý mật khẩu hoạt động.** Không mặc định chặn dán hoặc tắt autocomplete cho mọi trường đăng nhập.

### 10.2. Gợi ý và lỗi bằng văn bản

```html
<label for="delivery-postal">Mã bưu chính (nếu có)</label>
<p id="postal-help">
  Nhập mã phù hợp với địa chỉ nhận hàng.
</p>
<input
  id="delivery-postal"
  name="delivery_postal"
  autocomplete="shipping postal-code"
  aria-describedby="postal-help">
```

Khi dữ liệu bị từ chối, trang có thể trả:

```html
<label for="postal-error-field">Mã bưu chính</label>
<input id="postal-error-field"
       name="postal_code"
       autocomplete="shipping postal-code"
       aria-describedby="postal-error"
       aria-invalid="true">
<p id="postal-error">Mã bưu chính không phù hợp với địa chỉ đã chọn.</p>
```

Đoạn có `aria-invalid="true"` dùng cho **trạng thái lỗi đã xác định**, không nên mặc định gắn cho mọi ô trước khi người dùng nhập. Lỗi cần hướng dẫn cách sửa, không chỉ ghi “Không hợp lệ”.

### 10.3. Autocomplete và quyền kiểm soát

Người dùng có thể chọn không dùng tự điền hoặc chọn thông tin khác với đề xuất. Website không nên tự gửi biểu mẫu chỉ vì một giá trị được autofill. Hành động gửi nên rõ ràng, và thông tin nhạy cảm cần được kiểm tra/xác nhận theo luồng phù hợp.

Nếu trình duyệt hoặc trình quản lý mật khẩu tự điền, giá trị đó có thể xuất hiện trong điều khiển và được đưa vào yêu cầu gửi form khi người dùng xác nhận. Autocomplete **không phải một kênh gửi dữ liệu riêng biệt** đến máy chủ trước khi người dùng thực hiện luồng phù hợp.

## 11. Quyền riêng tư và an toàn dữ liệu

Token autocomplete mô tả **ý định của trường**, không phải quyền để website đọc toàn bộ hồ sơ đã lưu của trình duyệt. Tuy nhiên, một khi dữ liệu được điền vào các điều khiển trong trang, mã xử lý biểu mẫu và một số script chạy trên trang có thể tương tác với giá trị đó theo các quy tắc của trình duyệt.

Vì vậy:

- Chỉ thu thập các trường cần thiết; không thêm ô “ngày sinh”, “giới tính” hoặc “số thẻ” nếu dịch vụ không cần.
- Không ghi email, điện thoại, địa chỉ, mã xác minh hoặc mật khẩu vào `console.log`, URL, công cụ phân tích sự kiện, hoặc báo cáo lỗi thiếu kiểm soát.
- Đối với biểu mẫu chứa thông tin cá nhân, ưu tiên gửi bằng **POST qua HTTPS** và triển khai máy chủ phù hợp; POST riêng lẻ không mã hóa đường truyền.
- Kiểm tra an toàn dữ liệu ở máy chủ, quyền truy cập và cách lưu trữ. Một giá trị được autofill vẫn có thể sai hoặc đã cũ.
- Hạn chế script bên thứ ba không cần thiết trên trang thu thập dữ liệu nhạy cảm.
- Không giả định `autocomplete="off"` bảo đảm trình duyệt không ghi nhớ hoặc không gợi ý thông tin. Hành vi của phần mềm quản lý mật khẩu và cài đặt người dùng có thể khác.
- Không biến `autocomplete` thành một cơ chế xác thực. Ví dụ, trường có token `one-time-code` vẫn phải được máy chủ kiểm chứng.

### 11.1. Có nên tắt autocomplete với mọi trường “nhạy cảm”?

Không nên áp dụng một quy tắc tổng quát như:

```html
<!-- Không nên sao chép mặc định cho toàn bộ biểu mẫu. -->
<form autocomplete="off">
  <!-- Tất cả trường hồ sơ, đăng nhập, địa chỉ... -->
</form>
```

Việc tắt tự điền hàng loạt có thể khiến người dùng phải nhập lại địa chỉ dài, giảm độ chính xác và gây khó cho trình quản lý mật khẩu. Khi có yêu cầu riêng với một loại dữ liệu thật sự không nên điền lại, hãy đánh giá **một cách cụ thể** và kiểm thử hành vi trên trình duyệt mục tiêu; không xem `off` là một ranh giới bảo mật.

## 12. Trang ví dụ hoàn chỉnh: đăng ký nhận tài liệu học

Ví dụ dưới đây có form HTML nhận **họ tên người nhận, email liên hệ và địa chỉ giao tài liệu giấy**. Các token mô tả đúng loại thông tin và nhóm giao hàng; người dùng vẫn nhập được bằng tay. Hệ thống máy chủ `/dang-ky-nhan-tai-lieu` là một endpoint **giả định** dùng để minh họa, không phải tính năng có sẵn khi chỉ lưu file HTML.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Đăng ký nhận tài liệu học HTML và cung cấp địa chỉ nhận.">
  <title>Đăng ký nhận tài liệu HTML</title>
  <style>
    body {
      max-width: 42rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.55;
    }
    fieldset {
      margin: 1rem 0;
    }
    label {
      display: block;
      margin-top: 0.8rem;
    }
    input, select, textarea, button {
      max-width: 100%;
      box-sizing: border-box;
      font: inherit;
    }
    input, textarea, select {
      width: 100%;
      padding: 0.5rem;
    }
    button {
      padding: 0.6rem 1rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Đăng ký nhận tài liệu HTML</h1>
    <p>
      Hãy nhập thông tin liên hệ và địa chỉ nhận tài liệu.
      Bạn có thể chấp nhận hoặc chỉnh sửa gợi ý tự điền.
    </p>

    <form action="/dang-ky-nhan-tai-lieu" method="post">
      <fieldset>
        <legend>Thông tin người liên hệ</legend>

        <label for="contact-name">Họ và tên</label>
        <input
          id="contact-name"
          name="contact_name"
          autocomplete="section-contact name"
          required>

        <label for="contact-email">Email liên hệ</label>
        <input
          id="contact-email"
          name="contact_email"
          type="email"
          autocomplete="section-contact email"
          required>

        <label for="contact-tel">Số điện thoại (nếu có)</label>
        <input
          id="contact-tel"
          name="contact_phone"
          type="tel"
          autocomplete="section-contact tel">
      </fieldset>

      <fieldset>
        <legend>Địa chỉ nhận tài liệu</legend>

        <label for="ship-address1">Số nhà và tên đường</label>
        <input
          id="ship-address1"
          name="shipping_address1"
          autocomplete="section-delivery shipping address-line1"
          required>

        <label for="ship-address2">Địa chỉ bổ sung (nếu có)</label>
        <input
          id="ship-address2"
          name="shipping_address2"
          autocomplete="section-delivery shipping address-line2">

        <label for="ship-region1">Tỉnh hoặc thành phố</label>
        <input
          id="ship-region1"
          name="shipping_region1"
          autocomplete="section-delivery shipping address-level1"
          required>

        <label for="ship-postal">Mã bưu chính (nếu có)</label>
        <input
          id="ship-postal"
          name="shipping_postal"
          autocomplete="section-delivery shipping postal-code">

        <label for="ship-country">Quốc gia</label>
        <select
          id="ship-country"
          name="shipping_country"
          autocomplete="section-delivery shipping country"
          required>
          <option value="">Chọn quốc gia</option>
          <option value="VN">Việt Nam</option>
          <option value="SG">Singapore</option>
        </select>
      </fieldset>

      <button type="submit">Gửi đăng ký</button>
    </form>
  </main>
</body>
</html>
```

Những đặc điểm quan trọng:

1. `<main>`, `<h1>`, `<form>` và các `<fieldset><legend>` tạo cấu trúc dễ đọc.
2. Mỗi trường có `<label>` hiển thị, `id` duy nhất và `name` để gửi dữ liệu.
3. `section-contact` phân biệt nhóm liên hệ, `section-delivery shipping` phân biệt nhóm địa chỉ giao hàng.
4. `type="email"` hỗ trợ cơ chế nhập/kiểm tra email của trình duyệt; `autocomplete="email"` chỉ giúp mô tả ý nghĩa.
5. `<select autocomplete="... country">` dùng mã quốc gia làm giá trị gửi lên, phù hợp với token `country`.
6. Các ô tùy chọn được đánh dấu bằng **nhãn bằng chữ**; không cố yêu cầu điện thoại hay mã bưu chính nếu tình huống không cần.
7. Không có JavaScript, nên form **không phụ thuộc script** để người dùng nhập, chọn và gửi.
8. `method="post"` và endpoint giúp minh họa cách gửi; máy chủ vẫn cần xử lý dữ liệu, kiểm tra và bảo vệ thông tin cá nhân.

Nếu CSS bị tắt, biểu mẫu vẫn có thứ tự đọc đúng và chức năng HTML. Nếu mạng chậm, trình duyệt có thể hiển thị trường nhập trước khi các tài nguyên không thiết yếu khác tải xong. Nếu endpoint bị lỗi hoặc không tồn tại, việc gửi không hoàn tất; ứng dụng cần phản hồi lỗi và hướng dẫn thử lại. Những điều này **không được giải quyết chỉ bằng autocomplete**.

### 12.1. Nếu cùng trang có địa chỉ thanh toán khác

Có thể thêm `<fieldset>` thứ hai với các tên trường riêng và token `section-invoice billing address-line1`, `section-invoice billing postal-code`… khi hệ thống thật sự cần địa chỉ thanh toán. Không đổi tên khóa `name` của nhóm giao hàng thành nhóm thanh toán: máy chủ phải phân biệt rõ các dữ liệu.

## 13. Trình duyệt, DOM và tình huống tải lỗi

Khi trình duyệt phân tích HTML, nó tạo các nút DOM cho `<form>`, `<label>`, `<input>`, `<textarea>` và `<select>`. Thuộc tính `autocomplete` là một phần thông tin trên điều khiển. Phần mềm có thể sử dụng ngữ nghĩa này để đưa ra đề xuất hoặc tự điền tại thời điểm thích hợp.

Về mặt khái niệm:

```text
HTML của biểu mẫu
       |
       v
Trình duyệt phân tích và tạo DOM
       |
       v
Điều khiển có label, name, type, autocomplete
       |
       +--> Người dùng tự nhập
       |
       +--> Trình duyệt/trình quản lý gợi ý giá trị
       |
       v
Người dùng kiểm tra, chỉnh sửa và gửi form
       |
       v
Máy chủ nhận các cặp name=value và xác thực dữ liệu
```

`autocomplete` không tạo một yêu cầu HTTP riêng mặc định để “lấy dữ liệu người dùng từ máy chủ của ứng dụng”. Tính năng tự điền phụ thuộc vào môi trường trình duyệt/trình quản lý và cài đặt của người dùng. Ứng dụng **không được giả định** mọi trường sẽ có giá trị khi trang mở.

### 13.1. Khi CSS hoặc JavaScript không hoạt động

| Tình huống | Điều người dùng vẫn cần làm được |
| --- | --- |
| CSS không tải | Đọc nhãn, hướng dẫn và điền biểu mẫu bằng điều khiển HTML mặc định. |
| JavaScript không chạy | Tự nhập hoặc dùng chức năng autofill của trình duyệt nếu khả dụng, rồi gửi bằng form HTML. |
| Không có dữ liệu autofill | Nhập bằng tay không bị chặn bởi yêu cầu “bạn phải chọn đề xuất”. |
| Thiết bị không hỗ trợ một token | Trường vẫn là điều khiển nhập bình thường; không được mất label hoặc khóa thao tác. |
| Mạng chậm | Có thể nhập trước khi tài nguyên không thiết yếu hoàn thành; không để JavaScript là điều kiện tạo các trường chính. |
| Máy chủ trả lỗi | Có thông báo bằng chữ, hướng thử lại; không in thông tin nhạy cảm hoặc làm mất dữ liệu quan trọng một cách thiếu kiểm soát. |

Một biểu mẫu có sẵn trong HTML và `action` đúng vẫn có thể gửi yêu cầu khi JavaScript bị tắt, **nếu máy chủ thực sự hỗ trợ endpoint**. Tự điền không thể thay cho kết nối và xử lý mạng.

### 13.2. Dữ liệu được gửi là gì?

Khi form được gửi thông thường, dữ liệu được xây dựng từ **các điều khiển thành công có `name`**, không phải từ token `autocomplete`.

```html
<input id="email-data"
       name="email"
       type="email"
       autocomplete="email">
```

Nếu người dùng nhập giá trị thử nghiệm `learner@example.test`, dữ liệu form chứa khóa `email` với giá trị đó (nếu trường thuộc form và đủ điều kiện gửi). Không có khóa riêng tên `autocomplete` được tự thêm vào yêu cầu.

Địa chỉ `example.test` dùng trong bài chỉ để minh họa. Không sử dụng địa chỉ email hoặc số điện thoại của người thật trong bài kiểm thử được chia sẻ.

## 14. Kiểm thử với Developer Tools và dữ liệu giả

Tính năng tự điền phụ thuộc trình duyệt nên không thể xác nhận chỉ bằng cách nhìn đúng thuộc tính trong mã nguồn. Kiểm tra theo những bước:

1. **Kiểm tra DOM:** mở Elements và xác nhận `autocomplete` dùng token hợp lệ, đúng thứ tự; `label for` khớp `id`, các `name` có thật.
2. **Kiểm tra trình duyệt đã lưu hồ sơ thử nghiệm:** tạo hoặc dùng hồ sơ giả trong môi trường thử nghiệm. Không dùng dữ liệu cá nhân thật khi chụp màn hình, ghi log hoặc chia sẻ lỗi.
3. **Kích hoạt một trường:** quan sát trình duyệt có gợi ý họ tên, email, địa chỉ, mã quốc gia hay không. Không có đề xuất không tự chứng minh mã HTML sai.
4. **Thử nhóm lặp:** tạo hai địa chỉ giao hàng hoặc nhóm shipping và billing; xem trình duyệt có giữ đúng ngữ cảnh đề xuất không.
5. **Thử nhập thủ công:** tắt tính năng autofill hoặc dùng hồ sơ trống; đảm bảo có thể nhập bằng bàn phím và hoàn tất form.
6. **Thử trường email/tel/password:** kiểm tra loại bàn phím, tên trường và gợi ý phù hợp. Đừng nhầm `type` với token autocomplete.
7. **Thử ràng buộc:** nhập dữ liệu sai rồi gửi; phân biệt lỗi tại trình duyệt với quy tắc phía máy chủ.
8. **Thử JavaScript và CSS bị tắt:** form cơ bản vẫn hiển thị, các nhãn còn đầy đủ và `action` vẫn có ý nghĩa.
9. **Thử mạng chậm hoặc endpoint lỗi:** xác nhận có hướng xử lý khi gửi không thành công; tránh khẳng định “đã lưu” chỉ vì nút được bấm.
10. **Thử trình đọc màn hình khi có:** đảm bảo tên trường, hướng dẫn và thứ tự thao tác rõ, không chỉ có placeholder.
11. **Kiểm tra Network bằng dữ liệu giả:** xác nhận phương thức, URL và khóa `name` phù hợp. Không lưu hay chia sẻ request chứa mật khẩu, mã xác minh hoặc thông tin nhạy cảm thật.
12. **Thử trên các trình duyệt mục tiêu:** hỗ trợ token và cách hiển thị đề xuất có thể khác nhau theo trình duyệt, hệ điều hành hoặc trình quản lý mật khẩu.

### 14.1. Kiểm tra thuộc tính bằng JavaScript để chẩn đoán

Đoạn này chỉ đọc **giá trị token**, không đọc dữ liệu người dùng:

```javascript
for (const field of document.querySelectorAll(
  "input[autocomplete], textarea[autocomplete], select[autocomplete]"
)) {
  console.log({
    id: field.id,
    name: field.name,
    autocomplete: field.autocomplete
  });
}
```

Đây là công cụ kiểm tra trong môi trường phát triển. **Không thêm `field.value` vào log**, nhất là khi trang có địa chỉ, mật khẩu hoặc thông tin thanh toán. Không cần JavaScript để autocomplete có ý nghĩa trong HTML.

## 15. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng token tự đặt `fullname`, `mobile-number` | Trình duyệt có thể không nhận diện loại thông tin. | Dùng token chuẩn như `name` hoặc `tel`. |
| Viết token ngăn bằng dấu phẩy | Chuỗi không theo cú pháp danh sách có thứ tự. | Ngăn cách bằng khoảng trắng. |
| Đưa `section-*` sau tên trường | Sai thứ tự token. | Đặt section đầu, sau đó shipping/billing, loại liên hệ và trường phù hợp. |
| Đặt `autocomplete="email"` cho ô mã xác minh | Gợi ý không đúng loại dữ liệu. | Dùng `one-time-code` khi phù hợp. |
| Nhầm `country` với tên quốc gia tự do | Dữ liệu gợi ý có thể không khớp mã máy chủ mong đợi. | Dùng `country` cho mã, `country-name` cho tên. |
| Để cùng token địa chỉ cho shipping và billing mà không phân biệt | Có thể điền nhầm địa chỉ vào nhóm. | Dùng `shipping`, `billing` và section khi cần. |
| Dùng `current-password` cho ô tạo mật khẩu | Trình quản lý có thể hiểu sai ngữ cảnh. | Dùng `new-password`. |
| Chỉ dùng placeholder và autocomplete, bỏ label | Khó nhận biết trường sau khi tự điền; giảm khả năng tiếp cận. | Viết label hiển thị, liên kết bằng ID. |
| Thiếu `name` | Giá trị có thể không được gửi trong form. | Đặt khóa gửi dữ liệu độc lập với token. |
| Nghĩ autocomplete sẽ xác minh dữ liệu | Giá trị tự điền có thể cũ hoặc không phù hợp. | Kiểm tra trong trình duyệt và phía máy chủ. |
| Cấm dán/tắt autocomplete hàng loạt | Tăng thao tác, cản trình quản lý mật khẩu và người dùng cần hỗ trợ. | Chỉ hạn chế khi có lý do cụ thể. |
| Tạo form hoàn toàn bằng JavaScript mà không có phương án HTML | Khi script lỗi, không có cách nhập hoặc gửi. | Đưa các trường cốt lõi và action vào HTML. |
| Thu thập quá nhiều dữ liệu vì có token chuẩn | Rủi ro quyền riêng tư, tốn thời gian nhập. | Chỉ yêu cầu dữ liệu thật sự cần. |
| Ghi giá trị autofill vào console/analytics | Có thể lộ thông tin cá nhân hoặc bí mật. | Chỉ kiểm tra metadata trường, lọc dữ liệu nhạy cảm. |
| Dùng một token cho mọi nền văn hóa địa chỉ/tên | Có thể ép người dùng vào mô hình không phù hợp. | Thiết kế nhãn và cấu trúc dữ liệu theo nhu cầu từng thị trường. |

## 16. Bài thực hành: mô tả đúng các trường dữ liệu

**Bối cảnh:** Bạn xây dựng một trang **đăng ký nhận tài liệu HTML bằng đường bưu điện**. Form có thông tin liên hệ (họ tên, email), địa chỉ giao tài liệu (số nhà/đường, địa chỉ bổ sung, tỉnh/thành phố, mã bưu chính, quốc gia) và một địa chỉ **thanh toán khác** dành cho trường hợp có phí in ấn. Toàn bộ dữ liệu trong bài tập là giả định; ứng dụng chỉ xử lý thật khi có endpoint máy chủ tương ứng.

**Yêu cầu A — Cấu trúc HTML:**

1. Viết tài liệu đầy đủ với `<!doctype html>`, `<html lang="vi">`, `<title>`, một `<main>`, một `<h1>`, và `<form action="/dang-ky" method="post">`.
2. Nhóm thông tin liên hệ, địa chỉ giao hàng và địa chỉ thanh toán vào các `<fieldset>` có `<legend>` rõ nghĩa.
3. Mỗi điều khiển có `<label>` và `id`; mỗi trường cần gửi có `name` không trùng ý nghĩa.
4. Đặt `type="email"` cho email, `<textarea>` nếu chọn nhập toàn bộ địa chỉ trong một trường, hoặc các `<input>` tương ứng nếu chia dòng.
5. Chỉ đặt `required` cho dữ liệu thực sự bắt buộc trong kịch bản; các ô tùy chọn phải được ghi rõ.

**Yêu cầu B — Tạo autocomplete đúng ngữ nghĩa:**

- Họ tên người liên hệ: `section-contact name`.
- Email liên hệ: `section-contact email`.
- Đường và số nhà của địa chỉ giao: `section-delivery shipping address-line1`.
- Địa chỉ bổ sung giao hàng: `section-delivery shipping address-line2`.
- Cấp hành chính chính: `section-delivery shipping address-level1`.
- Mã bưu chính: `section-delivery shipping postal-code`.
- Quốc gia dưới dạng mã: `section-delivery shipping country`.
- Địa chỉ thanh toán: dùng `section-invoice billing` đứng trước từng token địa chỉ tương ứng.

**Yêu cầu C — Kiểm thử:**

1. Kiểm tra các token được phân tách bằng dấu cách và `section-*` đứng đầu.
2. Tạo dữ liệu giả; thử chức năng autofill nếu trình duyệt hỗ trợ.
3. Thử nhập tay với trình duyệt không có dữ liệu lưu sẵn.
4. Tắt JavaScript/CSS rồi xác nhận biểu mẫu vẫn đọc, nhập và gửi được khi endpoint tồn tại.
5. Thử trường `<select>` dùng mã quốc gia `VN`; giải thích vì sao dùng `country` thay vì `country-name`.
6. Dùng bàn phím, kiểm tra thứ tự focus và tên các nhóm fieldset.
7. Đánh giá thông báo lỗi khi email không đúng định dạng hoặc máy chủ từ chối địa chỉ; không đưa dữ liệu nhạy cảm thật vào báo cáo.
8. Giải thích vì sao việc dùng đúng autocomplete không miễn cho máy chủ kiểm tra thông tin giao hàng.

### Gợi ý tự đối chiếu

Một cặp trường ở hai nhóm khác nhau có thể trông như sau:

```html
<label for="shipping-line1">Địa chỉ giao hàng</label>
<input id="shipping-line1"
       name="shipping_address1"
       autocomplete="section-delivery shipping address-line1">

<label for="billing-line1">Địa chỉ thanh toán</label>
<input id="billing-line1"
       name="billing_address1"
       autocomplete="section-invoice billing address-line1">
```

Hai trường cùng là `address-line1` nhưng thuộc **hai mục đích khác nhau**. Nếu có thêm người nhận thứ hai, bạn có thể dùng một section riêng để phân biệt, không phải nhân đôi cùng một token nhóm.

Một bộ hồ sơ thử nghiệm có thể dùng tên giả “Người Học A”, email `learner-a@example.test`, địa chỉ “12 Đường Minh Họa” và mã quốc gia `VN`. Không dùng thông tin có thể nhận diện người thật trong tài liệu chia sẻ.

### Câu hỏi tự kiểm tra

1. `autocomplete="name"` giúp trình duyệt hiểu điều gì? Nó có đặt tên cho biểu mẫu khi gửi không?
2. Điểm khác biệt giữa `name="full_name"` và `autocomplete="name"`?
3. `autocomplete="on"` và `autocomplete="email"` khác gì?
4. Trong chuỗi `section-delivery shipping postal-code`, đâu là nhóm, loại địa chỉ và tên trường?
5. Vì sao `autocomplete="shipping, street-address"` không phải cú pháp chuẩn?
6. Khi nào dùng `address-line1`, khi nào dùng `street-address`?
7. Vì sao email đăng nhập có thể dùng `username` thay vì `email`?
8. `one-time-code` có tự xác minh mã từ SMS hay ứng dụng xác thực không?
9. Có thể dựa vào `autocomplete="off"` để bảo đảm trình quản lý mật khẩu không gợi ý dữ liệu không?
10. Nếu JavaScript bị lỗi, form có các trường HTML, label và action đúng có thể hoạt động thế nào?
11. Vì sao không nên thu ngày sinh hoặc thông tin thẻ nếu chức năng không cần?
12. Một giá trị được autofill có cần được kiểm tra ở máy chủ không?

**Đối chiếu nhanh:** (1) Mục đích họ tên, không thay `name`. (2) Một bên là khóa gửi dữ liệu; bên kia là token ngữ nghĩa tự điền. (3) `on` là ý định tổng quát, `email` nêu rõ loại dữ liệu. (4) Nhóm là `section-delivery`, loại địa chỉ `shipping`, trường `postal-code`. (5) Token phải cách nhau bằng khoảng trắng, không dấu phẩy. (6) Tách dòng so với một trường chứa địa chỉ đường phố đầy đủ. (7) Vì đó là định danh tài khoản. (8) Không, máy chủ phải xác minh. (9) Không bảo đảm tuyệt đối. (10) Người dùng vẫn có thể nhập và gửi form nếu endpoint hỗ trợ. (11) Tránh thu thập dữ liệu không cần thiết và giảm rủi ro. (12) Có, giống như dữ liệu gõ bằng tay.

## 17. Ghi nhớ

- `autocomplete` là **gợi ý ngữ nghĩa để trình duyệt/trình quản lý thông tin nhận biết dữ liệu cần nhập**, không phải lệnh tự điền bắt buộc hay biện pháp bảo mật.
- Dùng **token chuẩn và đúng thứ tự**: `section-*` (nếu có), `shipping/billing` (nếu có), loại liên hệ (khi phù hợp), rồi tên trường; `webauthn` chỉ ở những luồng đặc thù.
- Những token quan trọng gồm `name`, `given-name`, `family-name`, `email`, `tel`, `street-address`, `address-line1`, `address-level1`, `postal-code`, `country`, `username`, `current-password`, `new-password` và `one-time-code`.
- `autocomplete` **không thay `<label>`, `name`, `type` hoặc kiểm tra phía máy chủ**. Người dùng luôn phải có thể tự nhập và chỉnh sửa.
- Với biểu mẫu dài, dùng `<fieldset><legend>`, nhãn rõ ràng, HTML có sẵn và phương án khi mạng/script lỗi để bảo đảm khả năng tiếp cận.
- Hạn chế dữ liệu thu thập, không ghi dữ liệu nhạy cảm vào log/URL và kiểm thử bằng **thông tin giả**. Mục đích của tự điền là giảm thao tác, không thay thế quyền kiểm soát của người dùng.

