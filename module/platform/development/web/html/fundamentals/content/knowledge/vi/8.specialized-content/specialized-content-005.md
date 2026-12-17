# `time`, thuộc tính `datetime` và giá trị có thể xử lý bằng máy

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML có ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện. Trình duyệt phân tích HTML thành DOM trước khi hoặc trong khi tải các tài nguyên liên quan; nội dung thiết yếu vẫn nên đọc được khi CSS, JavaScript hay kết nối mạng không hoạt động như mong đợi. Ở chương **Nội dung chuyên biệt**, phần tử `<time>` là một ví dụ rõ ràng về cách HTML mô tả **ý nghĩa dữ liệu**, không chỉ hình thức trình bày.

Một ngày có thể được viết cho người đọc là “16/12/2026”, “ngày 16 tháng 12 năm 2026” hoặc “December 16, 2026”. Máy tính không nên phải đoán ngày, tháng và năm dựa trên cách viết địa phương. Bằng `<time>` và thuộc tính `datetime`, tác giả có thể cung cấp đồng thời **văn bản thân thiện với người dùng** và **giá trị theo định dạng xác định**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu được ý nghĩa của `<time>` và phân biệt nó với phần tử trình bày chung như `span`.
2. Viết `datetime` cho một ngày, tháng, năm, tuần, giờ trong ngày, ngày-giờ và khoảng thời lượng.
3. Phân biệt **ngày lịch**, **giờ địa phương**, **thời điểm có độ lệch UTC** và **khoảng thời lượng**.
4. Đảm bảo giá trị máy đọc được **khớp với ý nghĩa** của phần chữ hiển thị.
5. Sử dụng `HTMLTimeElement.dateTime` trong DOM mà không nhầm nó với đối tượng JavaScript `Date`.
6. Kiểm tra trang khi tắt CSS/JavaScript, thay đổi ngôn ngữ hoặc múi giờ và đánh giá các lỗi thường gặp.

## 2. `<time>` biểu thị điều gì?

Phần tử `time` đại diện cho một **giá trị thời gian cụ thể** hoặc **khoảng thời lượng**. Nội dung giữa thẻ mở và thẻ đóng là phần người dùng nhìn thấy. Thuộc tính `datetime`, nếu có, chứa giá trị theo cú pháp được HTML công nhận, giúp chương trình xác định chính xác hơn dữ liệu đang nói đến.

```html
<p>
  Bài viết được cập nhật vào
  <time datetime="2026-12-16">ngày 16 tháng 12 năm 2026</time>.
</p>
```

Ở ví dụ này:

- `<p>` cho biết đây là một đoạn văn.
- `<time>` cho biết cụm chữ được đánh dấu là một **ngày**.
- `datetime="2026-12-16"` chứa giá trị ngày theo dạng `YYYY-MM-DD`.
- Người dùng vẫn đọc được “ngày 16 tháng 12 năm 2026” khi JavaScript không chạy.

`<time>` là phần tử thuộc nhóm nội dung trong dòng (*phrasing content*), có thể đặt bên trong đoạn văn, danh sách, tiêu đề phù hợp hoặc một mục bài viết. Nó **không tự tạo đồng hồ, lịch hẹn, bộ đếm ngược hoặc lời nhắc**. Nó cũng **không tự chuyển đổi múi giờ, phiên dịch hay định dạng lại** chữ giữa hai thẻ.

### Vì sao không chỉ dùng `<span>`?

```html
<!-- Người đọc thấy ngày, nhưng HTML chưa nói đây là dữ liệu thời gian. -->
<p>Hạn nộp: <span class="deadline">31/12/2026</span></p>

<!-- Cấu trúc rõ ý nghĩa hơn. -->
<p>Hạn nộp: <time datetime="2026-12-31">31/12/2026</time></p>
```

`span` thích hợp khi chỉ cần nhóm chữ để tạo kiểu hoặc thao tác DOM, còn `time` bổ sung ngữ nghĩa chuyên biệt và định dạng máy đọc được. Không nên kỳ vọng mọi trình đọc màn hình hoặc công cụ tìm kiếm đều thay đổi cách xử lý chỉ vì có `time`: hỗ trợ thực tế khác nhau. Lợi ích cơ bản là **dữ liệu có cấu trúc chính xác nằm ngay trong tài liệu**.

## 3. Cú pháp nền tảng

Mẫu chung:

```html
<time datetime="GIÁ_TRỊ_THEO_ĐỊNH_DẠNG_HỢP_LỆ">
  Văn bản thời gian dành cho người đọc
</time>
```

Thuộc tính `datetime` là một **chuỗi**, không phải kiểu dữ liệu `Date` tự động. Tùy loại thông tin, HTML chấp nhận một số dạng giá trị thời gian xác định, thường có điểm tương đồng với ISO 8601. Không phải **mọi chuỗi được một thư viện coi là ISO 8601** đều là giá trị hợp lệ cho `time[datetime]`.

| Loại thông tin | Ví dụ `datetime` | Cách hiểu |
| --- | --- | --- |
| Ngày lịch | `2026-12-16` | Ngày 16 tháng 12 năm 2026; chưa nêu giờ hoặc múi giờ. |
| Tháng trong năm | `2026-12` | Tháng 12 năm 2026. |
| Năm | `2026` | Năm 2026. |
| Tuần theo quy tắc tuần ISO | `2026-W51` | Tuần 51 của năm 2026. |
| Ngày không gắn với năm | `--12-25` | Ngày 25/12 hằng năm, không nêu năm. |
| Giờ trong ngày | `09:30` | 09 giờ 30 phút; không xác định múi giờ. |
| Ngày và giờ địa phương | `2026-12-16T09:30` | 09:30 ngày 16/12/2026, chưa có độ lệch UTC. |
| Ngày-giờ với độ lệch UTC | `2026-12-16T09:30:00+07:00` | Một thời điểm có ngày, giờ và độ lệch +07:00. |
| Ngày-giờ theo UTC | `2026-12-16T02:30:00Z` | Cùng thời điểm với ví dụ +07:00 ở trên. |
| Khoảng thời lượng | `PT1H30M` | Kéo dài một giờ ba mươi phút. |

**Chọn dạng đúng theo sự thật của dữ liệu.** Nếu trang chỉ nói “hạn chót là ngày 16/12”, không nên tự tạo thời điểm “09:30 +07:00”. Nếu hệ thống nêu một sự kiện diễn ra vào thời điểm chính xác, chỉ ghi ngày mà bỏ giờ và độ lệch có thể khiến thông tin không đủ rõ cho người dùng ở nhiều múi giờ.

### 3.1. Ngày lịch

```html
<p>
  Ngày công bố:
  <time datetime="2026-12-16">16/12/2026</time>.
</p>

<p>
  Báo cáo áp dụng cho
  <time datetime="2026-12">tháng 12/2026</time>.
</p>

<p>
  Chính sách được ban hành trong
  <time datetime="2026">năm 2026</time>.
</p>
```

Chuỗi `2026-12-16` là ngày trên lịch, **không tự đại diện cho nửa đêm ở một múi giờ nào**. Khi ứng dụng cần thời điểm hết hạn chính xác đến giây, phải có thêm quyết định về giờ và múi giờ trong dữ liệu nghiệp vụ.

Không dùng `16/12/2026` làm `datetime`: đây là định dạng dễ đọc trong một số ngôn ngữ, không phải cú pháp ngày `YYYY-MM-DD` mà HTML mong đợi.

### 3.2. Giờ trong ngày và ngày-giờ địa phương

```html
<p>
  Cửa hàng bắt đầu nhận khách lúc
  <time datetime="08:00">8 giờ sáng</time>.
</p>

<p>
  Buổi giới thiệu bắt đầu vào
  <time datetime="2026-12-16T09:30">09:30 ngày 16/12/2026</time>
  theo giờ địa phương được nêu trong lịch chương trình.
</p>
```

`08:00` chỉ mô tả **giờ trong ngày**; còn `2026-12-16T09:30` mô tả **ngày và giờ địa phương**. Hai chuỗi trên không xác định một thời điểm toàn cầu duy nhất, vì còn thiếu thông tin múi giờ. Nếu website phục vụ người đọc ở nhiều khu vực, văn bản hiển thị hoặc dữ liệu liên quan phải giải thích giờ này thuộc nơi nào.

### 3.3. Ngày-giờ có độ lệch UTC

```html
<p>
  Buổi hướng dẫn trực tuyến bắt đầu lúc
  <time datetime="2026-12-16T09:30:00+07:00">
    09:30 ngày 16/12/2026 (UTC+07:00)
  </time>.
</p>
```

Phần `+07:00` cho biết giờ ở ví dụ **nhanh hơn UTC bảy giờ**. Nếu quy đổi cùng thời điểm về UTC, ta được:

```text
2026-12-16T09:30:00+07:00
                cùng thời điểm
2026-12-16T02:30:00Z
```

Ký hiệu `Z` chỉ UTC. Khi cần mô tả một sự kiện cố định mà người dùng ở nhiều nước có thể tham gia, một thời điểm kèm độ lệch UTC giúp tránh mơ hồ hơn so với việc chỉ viết `09:30`.

**Độ lệch UTC không phải tên múi giờ địa lý.** `+07:00` chưa tự nói nơi nào có chính sách giờ mùa hè hoặc quy tắc thay đổi theo năm. Nếu nghiệp vụ cần lịch theo một khu vực, hệ thống nên lưu quy tắc múi giờ phù hợp (ví dụ định danh IANA `Asia/Ho_Chi_Minh`) ở tầng dữ liệu, rồi tính thời điểm và độ lệch đúng trước khi xuất HTML. Không gắn nguyên văn `Asia/Ho_Chi_Minh` vào cuối `datetime` vì đó không phải cú pháp ngày-giờ của thuộc tính này.

### 3.4. Khoảng thời lượng, không phải giờ bắt đầu

```html
<p>
  Thời lượng dự kiến:
  <time datetime="PT1H30M">1 giờ 30 phút</time>.
</p>

<p>
  Mỗi bài tập kéo dài
  <time datetime="PT45M">45 phút</time>.
</p>
```

Trong ký pháp thời lượng của ví dụ:

- `P` mở đầu giá trị duration.
- `T` bắt đầu phần giờ, phút, giây.
- `H` là giờ; `M` trong phần thời gian là phút.
- `PT1H30M` thể hiện thời lượng 1 giờ 30 phút, **không phải** 01:30 trên đồng hồ.

Không viết `datetime="1 giờ 30 phút"` hoặc `datetime="90 phút"`. Những dạng đó phù hợp làm **nội dung hiển thị**, không phải giá trị `datetime` được HTML định nghĩa.

## 4. Nội dung hiển thị và giá trị máy đọc được phải nhất quán

`datetime` cho phép định dạng nội dung bằng tiếng Việt mà vẫn giữ giá trị dữ liệu chuẩn:

```html
<time datetime="2026-12-16">ngày 16 tháng 12 năm 2026</time>
<time datetime="2026-12-16">16/12/2026</time>
<time datetime="2026-12-16" lang="en">December 16, 2026</time>
```

Ba mẫu trên đều biểu đạt cùng một ngày theo lịch Gregorius, dù cách viết khác nhau. Khi dùng ngày tháng theo **một hệ lịch khác**, không nên tự gắn một giá trị theo lịch Gregorius nếu chưa chuyển đổi và kiểm chứng chính xác. “Có cú pháp hợp lệ” chưa đủ — ý nghĩa cũng phải tương ứng.

Ví dụ sai rõ ràng:

```html
<!-- Sai: phần chữ nói 17/12 nhưng dữ liệu là 16/12. -->
<time datetime="2026-12-16">17/12/2026</time>

<!-- Sai: dữ liệu không mô tả một ngày hợp lệ. -->
<time datetime="2026-02-30">30/02/2026</time>

<!-- Đúng: văn bản và giá trị nhất quán. -->
<time datetime="2026-12-17">17/12/2026</time>
```

Máy đọc được **không có nghĩa** là máy tự xác nhận thông tin đúng với thực tế. Phần mềm nhận `datetime` có thể xử lý chuỗi, nhưng nếu người biên tập gắn nhầm ngày hoặc múi giờ, cả người dùng lẫn hệ thống vẫn nhận thông tin sai.

### Có thể bỏ `datetime` không?

Có, **trong những trường hợp nội dung của chính `time` đã ở một định dạng giá trị thời gian hợp lệ theo HTML**:

```html
<!-- Nội dung tự nó là một ngày máy có thể đọc được. -->
<time>2026-12-16</time>

<!-- Khi hiển thị dạng dành cho con người, nên khai báo datetime. -->
<time datetime="2026-12-16">16/12/2026</time>
```

Không nên viết `<time>thứ Tư tuần tới</time>` rồi kỳ vọng máy tự nhận ra một ngày cụ thể. Với thông báo tương đối như “hôm nay” hoặc “tuần tới”, chỉ thêm `datetime` nếu ứng dụng **thực sự biết mốc tuyệt đối tương ứng** và có cơ chế cập nhật đúng khi ngày tháng trôi qua.

## 5. Phân biệt `<time>` với các phần tử khác

Không phải mọi chuỗi số hay trạng thái liên quan thời gian đều là một giá trị thời gian để đưa vào `time`.

| Dữ liệu hiển thị | Phần tử đề xuất | Lý do |
| --- | --- | --- |
| `16/12/2026`, ngày xuất bản | `<time datetime="2026-12-16">...` | Một ngày lịch có nghĩa. |
| `09:30 (UTC+07:00)`, thời điểm sự kiện | `time` kèm ngày-giờ và độ lệch | Mốc thời gian có thể đối chiếu. |
| `45 phút`, độ dài buổi học | `<time datetime="PT45M">...` | Khoảng thời lượng. |
| `DH-2026-001`, mã đơn hàng | `<code>` hoặc `<data value="...">` tùy ý nghĩa | Đây là mã định danh, không phải năm hay ngày. |
| `120.000 đ`, giá sản phẩm | Văn bản phù hợp, hoặc `data` nếu cần gắn giá trị máy | Giá tiền không phải mốc thời gian. |
| `Đang xử lý`, trạng thái đơn | `span` hoặc văn bản trong `p` | Không phải giá trị thời gian. |
| `Thứ Tư tuần tới`, không có ngày cụ thể đáng tin cậy | Văn bản thường cho đến khi xác định được ngày | Không nên bịa giá trị tuyệt đối. |
| Trường người dùng **nhập** ngày | `label` và `<input type="date">` | `time` dùng trình bày dữ liệu, không là điều khiển nhập. |

Ví dụ:

```html
<p>
  Đơn hàng <code>DH-2026-001</code>
  được tạo vào <time datetime="2026-12-16">16/12/2026</time>.
</p>

<form action="/tim-don" method="get">
  <label for="ngay-tao">Lọc theo ngày tạo</label>
  <input id="ngay-tao" name="ngay" type="date">
  <button type="submit">Tìm kiếm</button>
</form>
```

`input type="date"` là một điều khiển form; giá trị của nó có quy tắc riêng và trình duyệt có thể hiển thị bộ chọn ngày. `time` là thông tin đã xuất bản trong nội dung. Chúng có thể xuất hiện trên cùng trang nhưng không thay thế nhau. Ví dụ form giả định máy chủ có triển khai đường dẫn `/tim-don`; HTML không tự thực hiện tìm kiếm.

## 6. Một khoảng thời gian cần hai đầu mốc

`<time>` có thể biểu diễn **một mốc** hoặc **một thời lượng**, nhưng không nên gắn cả một cặp ngày bắt đầu–kết thúc vào một `datetime` như thể đó là một ngày duy nhất.

```html
<p>
  Thời gian đăng ký:
  từ <time datetime="2026-12-16">16/12/2026</time>
  đến <time datetime="2026-12-20">20/12/2026</time>.
</p>
```

Nếu ứng dụng cần một **khoảng thời gian liên tục** để lập lịch, tầng dữ liệu có thể lưu thời điểm bắt đầu, thời điểm kết thúc, múi giờ và các quy tắc tính độ dài. Trong HTML, ta đánh dấu **từng mốc** đúng ý nghĩa và diễn giải rõ bằng văn bản. Không nên tự dùng `datetime="2026-12-16/2026-12-20"` như một giá trị `time` thông thường rồi giả định trình duyệt hoặc công cụ tìm kiếm sẽ hiểu thành một khoảng.

Với hai buổi sáng và chiều cùng ngày, hãy đánh dấu hai giờ riêng hoặc nêu ngày-giờ đầy đủ khi cần để tránh nhập nhằng:

```html
<p>
  Ca sáng: <time datetime="2026-12-16T09:00">09:00</time>;
  ca chiều: <time datetime="2026-12-16T14:00">14:00</time>
  ngày 16/12/2026, theo giờ địa phương của địa điểm tổ chức.
</p>
```

## 7. Đọc `datetime` từ DOM và sử dụng với JavaScript

Trình duyệt đưa `time` vào DOM như các phần tử HTML khác. Phần tử tương ứng có thuộc tính DOM `dateTime` (chữ **T** viết hoa), phản chiếu giá trị thuộc tính `datetime` trong HTML.

```html
<p>
  Buổi học:
  <time id="bat-dau"
        datetime="2026-12-16T09:30:00+07:00">
    09:30 ngày 16/12/2026 (UTC+07:00)
  </time>
</p>
```

```js
const element = document.querySelector("#bat-dau");

console.log(element.dateTime);
// "2026-12-16T09:30:00+07:00"

console.log(element.textContent.trim());
// "09:30 ngày 16/12/2026 (UTC+07:00)"
```

**Quan trọng:** `element.dateTime` là **chuỗi**, không phải một đối tượng `Date`, không tự kiểm tra tính đúng của ngày trong nghiệp vụ và không tự đổi múi giờ. Mã JavaScript chỉ nên chuyển chuỗi thành `Date` khi đã biết đó là **một thời điểm cụ thể** theo định dạng có độ lệch UTC hoặc `Z`.

### 7.1. Định dạng hiển thị có kiểm soát múi giờ

Khi nhận một thời điểm xác định, có thể tạo cách hiển thị phù hợp bằng `Intl.DateTimeFormat`:

```js
const instant = new Date("2026-12-16T09:30:00+07:00");

const formatter = new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "full",
  timeStyle: "short",
  timeZone: "Asia/Ho_Chi_Minh"
});

console.log(formatter.format(instant));
// Một chuỗi ngày giờ theo vi-VN; cách trình bày chi tiết tùy môi trường.
```

Chuỗi đầu vào có độ lệch `+07:00`, nên có thể quy đổi thành một thời điểm toàn cầu. Tùy chọn `timeZone` xác định múi giờ **dùng để hiển thị**, không sửa giá trị gốc của thời điểm.

**Không áp dụng cùng cách xử lý cho mọi `datetime`.** Ví dụ:

```js
const a = "2026-12-16";      // Ngày lịch, không phải mốc giờ.
const b = "09:30";           // Giờ trong ngày, chưa có ngày/múi giờ.
const c = "PT1H30M";        // Khoảng thời lượng, không phải thời điểm.
const d = "2026-12-16T09:30:00+07:00"; // Thời điểm có độ lệch UTC.

// Chỉ d ở đây nêu một thời điểm cụ thể phù hợp
// cho cách diễn giải thông thường bằng JavaScript Date.
const instant = new Date(d);
```

JavaScript có những quy tắc riêng khi phân tích chuỗi ngày đơn thuần. Chẳng hạn, biến ngày lịch thành `Date` rồi in theo múi giờ của thiết bị **có thể khiến ngày hiển thị thay đổi** ở một số múi giờ. Vì vậy, nếu ứng dụng quản lý **ngày sinh, ngày lễ hoặc ngày hạn** không gắn thời điểm, nên giữ chúng dưới dạng ngày lịch trong mô hình dữ liệu thay vì ép thành mốc UTC rồi chuyển giờ.

### 7.2. Tăng cường bằng JavaScript nhưng giữ nội dung dự phòng

Nếu tính năng đếm ngược chưa tải, câu dưới đây vẫn hữu ích:

```html
<p>
  Đăng ký kết thúc lúc
  <time id="het-han"
        datetime="2026-12-20T17:00:00+07:00">
    17:00 ngày 20/12/2026 (UTC+07:00)
  </time>.
</p>
```

JavaScript có thể **bổ sung** số phút còn lại, nhưng không nên xóa đi thông tin gốc rồi chỉ hiển thị một vòng quay tải dữ liệu. Một chương trình đếm ngược cũng cần xử lý đồng hồ hệ thống sai, trang lưu trong bộ nhớ đệm, tab chạy lâu và việc thời điểm đã qua. Các vấn đề đó là logic ứng dụng, không được `time` tự giải quyết.

Nếu cập nhật một sự kiện trong DOM, cần cập nhật **cả nội dung hiển thị lẫn `dateTime`**:

```js
const deadline = document.querySelector("#het-han");

deadline.dateTime = "2026-12-21T17:00:00+07:00";
deadline.textContent = "17:00 ngày 21/12/2026 (UTC+07:00)";
```

Đừng chỉ thay chữ mà để lại `datetime` cũ hoặc chỉ thay `datetime` mà giữ lời công bố cũ.

## 8. Khả năng tiếp cận và tính bền vững

HTML có ngữ nghĩa giúp người đọc, trình duyệt, công cụ trích xuất và công nghệ hỗ trợ có thêm thông tin về nội dung. Tuy nhiên, **một giá trị máy đọc được không thay thế phần chữ dễ hiểu**:

- Nếu người dùng ở nhiều nước cùng xem lịch sự kiện trực tuyến, hãy ghi rõ giờ và **múi giờ hoặc độ lệch UTC** trong phần chữ hiển thị, hoặc cung cấp liên kết xem lịch theo giờ địa phương.
- Nếu nói “12/13/2026”, định dạng có thể gây nhầm lẫn; đối với giao diện tiếng Việt, viết “13 tháng 12 năm 2026” hoặc “13/12/2026” và gắn `datetime` rõ ràng.
- Nếu văn bản là “hôm nay” hoặc “ngày mai”, giá trị `datetime` phải thực sự tương ứng với ngày đang hiển thị. Khi nội dung có cache hoặc người dùng truy cập qua ngày mới, biểu thức tương đối có thể trở nên sai.
- Nếu nội dung là một khoảng thời lượng, đừng để phần chữ nói “1 giờ 30 phút” nhưng `datetime` lại ghi `PT30M`.
- Không kỳ vọng mọi trình đọc màn hình đều công bố giá trị `datetime`. Hãy đảm bảo phần chữ hiển thị **đủ hiểu khi được đọc lên**.
- Khi trình duyệt không tải CSS, JavaScript hoặc font tùy chỉnh, `time` vẫn nằm trong cây DOM cùng văn bản gốc. Nội dung không nên biến mất chỉ vì tính năng nâng cấp chưa khởi tạo.

Với công cụ tìm kiếm, `time` là một tín hiệu có cấu trúc hữu ích nhưng **không tự bảo đảm** được chọn làm ngày xuất bản, được hiển thị trong kết quả tìm kiếm hoặc đủ điều kiện cho rich results. Các hệ thống có thể yêu cầu dữ liệu hoặc điều kiện bổ sung; đó là chủ đề riêng với cú pháp `time` trong HTML.

## 9. Ví dụ hoàn chỉnh: thông báo lịch học

Ví dụ sau dùng tiêu đề, đoạn văn, danh sách, liên kết điều hướng và nhiều loại `time`. Người dùng vẫn có thông tin cần thiết ngay từ HTML, không đợi JavaScript.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Lịch buổi hướng dẫn HTML</title>
  </head>
  <body>
    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
      </nav>
    </header>

    <main>
      <article aria-labelledby="class-title">
        <h1 id="class-title">Buổi hướng dẫn HTML ngữ nghĩa</h1>

        <p>
          Thông báo được đăng vào
          <time datetime="2026-12-16">16/12/2026</time>.
        </p>

        <section aria-labelledby="schedule-title">
          <h2 id="schedule-title">Thông tin buổi học</h2>
          <dl>
            <dt>Bắt đầu</dt>
            <dd>
              <time datetime="2026-12-20T09:00:00+07:00">
                09:00 ngày 20/12/2026 (UTC+07:00)
              </time>
            </dd>

            <dt>Thời lượng</dt>
            <dd>
              <time datetime="PT1H30M">1 giờ 30 phút</time>
            </dd>

            <dt>Hạn đăng ký</dt>
            <dd>
              <time datetime="2026-12-19T17:00:00+07:00">
                17:00 ngày 19/12/2026 (UTC+07:00)
              </time>
            </dd>
          </dl>
        </section>

        <section aria-labelledby="prepare-title">
          <h2 id="prepare-title">Chuẩn bị</h2>
          <p>Người tham gia cần có trình duyệt và trình soạn thảo.</p>
          <ul>
            <li>Kiểm tra đường truyền trước giờ bắt đầu.</li>
            <li>Mở sẵn trang tài liệu hỗ trợ.</li>
          </ul>
        </section>

        <p>
          <a href="/dang-ky">Đến trang đăng ký</a>
        </p>
      </article>
    </main>

    <footer>
      <p><a href="/tro-giup">Trung tâm trợ giúp</a></p>
    </footer>
  </body>
</html>
```

### Phân tích ví dụ

1. `html lang="vi"` mô tả ngôn ngữ trang; `time` cung cấp giá trị thời gian, không thay thế thông tin ngôn ngữ.
2. Ngày đăng thông báo có `datetime="2026-12-16"` vì chỉ cần **ngày lịch**.
3. Thời điểm bắt đầu và hết hạn có cả **ngày, giờ, độ lệch UTC** để phân biệt rõ khi người học ở múi giờ khác.
4. Thời lượng dùng `PT1H30M`, không dùng ngày-giờ hay chuỗi `01:30` có thể hiểu thành giờ trong ngày.
5. `dl`, `dt` và `dd` biểu đạt quan hệ nhãn–giá trị trong thông tin buổi học; chúng không được thay bằng hàng loạt `br`.
6. Liên kết `<a href="/dang-ky">` tạo điều hướng thực, làm việc ngay cả khi JavaScript bị tắt nếu máy chủ triển khai đường dẫn đích.
7. Một stylesheet có thể biến thông tin lịch thành các cột hoặc thẻ giao diện, nhưng **đừng thay phần tử HTML chỉ để đạt kiểu trình bày**.

## 10. Cách kiểm tra và xác minh

### Bước 1 — Đọc giá trị hiển thị và `datetime` song song

Với từng phần tử `time`, hỏi: “Phần chữ này nói về ngày, giờ, thời điểm hay thời lượng nào?”. So lại giá trị `datetime` để phát hiện sai ngày/tháng, thiếu múi giờ, sai đơn vị hoặc nhầm thời lượng với giờ đồng hồ.

### Bước 2 — Kiểm tra cú pháp và khả năng tồn tại của ngày

Dùng [Nu HTML Checker](https://validator.w3.org/nu/) để phát hiện nhiều lỗi đánh dấu, đồng thời xem lại ngày có thực sự tồn tại hay không (ví dụ tháng 2 không có ngày 30). Các giá trị như `16/12/2026`, `tomorrow`, `09h30`, `1 hour`, hoặc `2026-12-16T09:30 Asia/Ho_Chi_Minh` không phải các biểu thức `datetime` thích hợp theo mẫu đã học.

Không nhầm **cú pháp hợp lệ** với **thông tin nghiệp vụ đúng**: validator không thể xác minh một cuộc họp thực tế có bắt đầu vào thời điểm tác giả nhập hay không.

### Bước 3 — Xem DOM và dữ liệu máy đọc được

Trong DevTools, chạy:

```js
const values = [...document.querySelectorAll("time")].map(
  (element) => ({
    visible: element.textContent.trim(),
    datetime: element.dateTime || "(không khai báo)"
  })
);

console.table(values);
```

Lệnh này giúp đối chiếu giá trị trong DOM và nội dung người đọc thấy. Nó **không phải một bộ kiểm tra đầy đủ** mọi giá trị ngày giờ. Nếu `dateTime` trống, có thể nội dung của `time` là một giá trị hợp lệ tự thân; hãy xem cả hai mặt trước khi kết luận bị thiếu dữ liệu.

### Bước 4 — Thử nhiều bối cảnh hiển thị

- Tắt CSS/JavaScript: người dùng vẫn phải đọc được thời điểm sự kiện và liên kết cần thiết.
- Tăng cỡ chữ, thu hẹp viewport: phần thời gian không bị che, tràn hoặc tách chữ gây nhầm lẫn.
- Thử các ngôn ngữ: cách viết ngày phải phù hợp với ngôn ngữ nội dung; `datetime` vẫn giữ cú pháp máy đọc được.
- Thử các múi giờ hoặc thiết bị cấu hình khác nhau **khi ứng dụng có định dạng ngày bằng JavaScript**. Xác nhận ngày lịch không bị đổi sang ngày trước/sau ngoài ý muốn.
- Thử với công nghệ hỗ trợ nếu có: phần văn bản về giờ và múi giờ cần đủ rõ khi đọc thành tiếng.

### Bước 5 — Kiểm tra nguồn HTML ban đầu

Mở View Source hoặc phản hồi HTML ở tab Network. Với nội dung quan trọng, `<time>` và phần chữ nên có ngay từ tài liệu được máy chủ/tệp tĩnh gửi đi. Nếu chỉ được dựng sau một yêu cầu API, cần bảo đảm có trải nghiệm dự phòng thích hợp khi mạng chậm hoặc script lỗi.

## 11. Các lỗi phổ biến

| Lỗi | Vì sao sai hoặc rủi ro | Cách sửa |
| --- | --- | --- |
| `<time datetime="16/12/2026">16/12/2026</time>` | Giá trị thuộc tính không ở dạng ngày chuẩn `YYYY-MM-DD`. | `datetime="2026-12-16"`. |
| `<time datetime="2026-02-30">...` | Ngày không tồn tại trên lịch. | Xác minh và sửa ngày hợp lệ. |
| `datetime="09h30"` | Cú pháp giờ không đúng. | Dùng `09:30`. |
| `datetime="1 giờ 30 phút"` | Văn bản tự nhiên không phải dạng duration. | `PT1H30M`. |
| `datetime="2026-12-16T09:30"` nhưng hiển thị “09:30 UTC” | Giá trị local không nêu UTC; chữ và dữ liệu có thể mâu thuẫn. | Nếu biết đây là UTC, dùng `Z` và xác minh giá trị. |
| `datetime="2026-12-16"` cho sự kiện trực tuyến có giờ mở chính xác | Chỉ có ngày, không thể xác định giờ hoặc múi giờ. | Cung cấp ngày-giờ có độ lệch khi đó là dữ liệu của sự kiện. |
| Text hiển thị là `17/12/2026` nhưng giá trị là `2026-12-16` | Người dùng và máy nhận hai ngày khác nhau. | Đồng bộ giá trị và nội dung. |
| Dùng `<time>` để bao mã `DH-2026-001` | Đây là mã đơn, không phải một ngày/năm. | Dùng `code`/`data` hoặc văn bản thích hợp. |
| Dùng `new Date("2026-12-16")` rồi định dạng ở mọi múi giờ | Dễ đổi ngày lịch khi trình bày theo múi giờ khác. | Xử lý ngày lịch độc lập, hoặc chỉ chuyển `Date` khi dữ liệu là thời điểm. |
| Ghi `Asia/Ho_Chi_Minh` trực tiếp trong `datetime` | Định danh múi giờ không thuộc dạng giá trị trong bảng cú pháp. | Dùng độ lệch đúng ở `datetime` và xử lý IANA ở tầng ứng dụng. |
| Đặt mọi thời gian bằng JavaScript sau khi tải | Nội dung có thể vắng mặt khi script lỗi/chậm. | Ưu tiên HTML ban đầu; JavaScript chỉ tăng cường khi có thể. |

## 12. Bài thực hành: lịch đăng ký buổi học

**Tình huống.** Một trang tiếng Việt thông báo về buổi học trực tuyến, với dữ kiện minh họa sau:

- **Ngày công bố:** 16/12/2026.
- **Thời điểm bắt đầu:** 09:30 ngày 20/12/2026, độ lệch `UTC+07:00`.
- **Thời lượng dự kiến:** 1 giờ 30 phút.
- **Thời điểm hết hạn đăng ký:** 17:00 ngày 19/12/2026, độ lệch `UTC+07:00`.
- Trang cần vẫn đọc được lịch và đi đến liên kết đăng ký khi JavaScript không chạy.

**Yêu cầu:**

1. Viết tài liệu HTML có `html lang="vi"`, `head`, `title`, `main`, `h1`.
2. Dùng `time[datetime]` cho bốn thông tin thời gian; chọn **định dạng phù hợp cho từng loại giá trị**.
3. Phần chữ hiển thị phải dễ hiểu, nêu rõ `UTC+07:00` với hai thời điểm cần giờ chính xác.
4. Dùng cấu trúc HTML có ngữ nghĩa để trình bày tên thông tin và giá trị tương ứng; thêm liên kết đăng ký với `href` thật.
5. Thử tắt JavaScript và CSS; kiểm tra `dateTime` bằng DevTools; xác minh các giá trị và cú pháp bằng một công cụ kiểm tra HTML.
6. Giải thích vì sao không nên dùng một `datetime` duy nhất chứa cả ngày bắt đầu và ngày kết thúc, hoặc chuyển thời lượng “1 giờ 30 phút” thành `01:30`.

### Tự đối chiếu sau khi làm

Một tập giá trị phù hợp là:

```html
<p>
  Công bố:
  <time datetime="2026-12-16">16/12/2026</time>.
</p>

<dl>
  <dt>Bắt đầu</dt>
  <dd>
    <time datetime="2026-12-20T09:30:00+07:00">
      09:30 ngày 20/12/2026 (UTC+07:00)
    </time>
  </dd>

  <dt>Thời lượng</dt>
  <dd><time datetime="PT1H30M">1 giờ 30 phút</time></dd>

  <dt>Hạn đăng ký</dt>
  <dd>
    <time datetime="2026-12-19T17:00:00+07:00">
      17:00 ngày 19/12/2026 (UTC+07:00)
    </time>
  </dd>
</dl>

<p><a href="/dang-ky">Đăng ký tham gia</a></p>
```

Ngày công bố chỉ là **ngày lịch**; thời điểm bắt đầu và hết hạn là hai **thời điểm xác định**; thời lượng `PT1H30M` là **độ dài thời gian**, không phải 01 giờ 30 phút trên đồng hồ. `dl` liên hệ nhãn với giá trị, `a` giúp điều hướng khi không có JavaScript. Ví dụ giả định máy chủ có tài nguyên tại `/dang-ky`; nếu thực tế đường dẫn khác, cần sử dụng URL đang hoạt động của ứng dụng.

## 13. Nguồn tra cứu

- [WHATWG HTML Living Standard — The time element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-time-element): ngữ nghĩa của `time`, `datetime` và những dạng giá trị được phép.
- [WHATWG HTML Living Standard — Dates and times](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#dates-and-times): cú pháp và điều kiện của các chuỗi ngày, giờ, tuần, năm và thời lượng.
- [MDN — `<time>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/time): cách viết và ví dụ minh họa.
- [MDN — HTMLTimeElement.dateTime](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTimeElement/dateTime): thuộc tính DOM tương ứng.
- [MDN — Intl.DateTimeFormat](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/DateTimeFormat): định dạng ngày giờ bằng JavaScript theo ngôn ngữ và múi giờ.
- [Nu HTML Checker](https://validator.w3.org/nu/): công cụ kiểm tra cú pháp HTML; không thay thế xác nhận dữ kiện lịch thật của ứng dụng.

## Ghi nhớ

**`<time>` nêu rõ nội dung là thời gian; `datetime` cung cấp giá trị có cú pháp máy đọc được.** Dùng ngày lịch khi chỉ biết ngày, ngày-giờ kèm độ lệch khi cần một thời điểm rõ ràng, và duration khi nói về độ dài. Phần chữ hiển thị phải nhất quán với dữ liệu, dễ hiểu cả khi không có JavaScript. Không nhầm `datetime` với hệ thống lịch, bộ chuyển múi giờ, `Date` của JavaScript hoặc một bảo đảm từ công cụ tìm kiếm: HTML cung cấp ngữ nghĩa, còn ứng dụng chịu trách nhiệm về tính đúng của thời điểm, múi giờ và trải nghiệm người dùng.
