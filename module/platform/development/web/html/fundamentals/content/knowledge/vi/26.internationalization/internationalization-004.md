# Ngày giờ, số và thông tin có cách diễn đạt khác theo địa phương

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **giá trị dữ liệu**, **cách hiển thị theo địa phương** (*locale*) và **ngôn ngữ nội dung** trên trang HTML.
- Dùng `lang` đúng chỗ để trình duyệt và công nghệ hỗ trợ biết ngôn ngữ của tài liệu, mà không nhầm `lang` với đơn vị tiền, quốc gia hay múi giờ.
- Giải thích vì sao cùng một ngày có thể được trình bày thành `05/06/2027`, `6/5/2027` hoặc một câu ghi rõ tháng bằng chữ; giữ giá trị ngày ở định dạng không mơ hồ khi xử lý.
- Phân biệt **ngày lịch** (*date-only*), **giờ địa phương**, **thời điểm xác định trên dòng thời gian** (*instant*) và **múi giờ**.
- Sử dụng `<time datetime>`, `input type="date"`, `time` và `datetime-local` đúng ngữ nghĩa; không giả định bộ chọn của trình duyệt luôn có cùng cách hiển thị.
- Dùng `Intl.DateTimeFormat` và `Intl.NumberFormat` để định dạng ngày giờ, số và tiền tệ; hiểu rằng **định dạng không phải phân tích cú pháp, chuyển đổi tiền tệ hay xác thực**.
- Phân biệt số lượng dùng để tính toán với **mã bưu chính, số điện thoại, mã phòng và mã xác minh** — những chuỗi có thể bắt đầu bằng số 0.
- Thiết kế các trường họ tên, địa chỉ, số điện thoại, đơn vị đo và nội dung đa ngôn ngữ mà không ép mọi quốc gia theo một mẫu.
- Giữ thông tin thiết yếu và biểu mẫu dùng được khi CSS, JavaScript hoặc API gặp lỗi; biết vì sao máy chủ phải kiểm tra dữ liệu theo quy tắc đã công bố.
- Kiểm thử các tình huống ngày tháng mơ hồ, dấu phân cách số, định dạng tiền, thay đổi múi giờ, đọc bằng trình đọc màn hình và nhập trên thiết bị di động.

## 1. Cùng một dữ kiện, nhiều cách diễn đạt

Giả sử một dịch vụ tìm phòng cung cấp lịch xem phòng vào **ngày 5 tháng 6 năm 2027** và một ngân sách dự kiến **5.500.000 đồng mỗi tháng**.

Người dùng ở những địa phương khác nhau có thể quen với cách viết khác nhau:

| Dữ kiện | Cách hiển thị minh họa | Điều cần giữ nguyên |
| --- | --- | --- |
| Ngày 5 tháng 6 năm 2027 | Việt Nam: `05/06/2027`; Mỹ: `6/5/2027` | Cùng một ngày lịch, không đổi tháng/ngày khi chuyển ngôn ngữ. |
| Số một nghìn hai trăm ba mươi tư phẩy năm | Một số địa phương: `1.234,5`; địa phương khác: `1,234.5` | Giá trị toán học là `1234.5`. |
| Khoản tiền năm triệu năm trăm nghìn đồng | `5.500.000 ₫` hoặc một cách đặt ký hiệu khác | Số tiền, mã tiền tệ `VND`, và ý nghĩa khoản phí. |
| Giờ hẹn lúc 09:00 ở Việt Nam | `09:00` hoặc cách viết có AM/PM theo ngữ cảnh | Thời điểm thực và **múi giờ áp dụng**. |
| Diện tích | `35 m²` hoặc giá trị quy đổi sang `ft²` | Diện tích vật lý cùng đơn vị được thông báo rõ. |
| Số điện thoại | `+84 ...` hoặc cách viết số nội địa | Chuỗi định danh liên lạc, không phải một số để cộng/trừ. |

Những cách viết trong bảng là **ví dụ diễn đạt**, không phải lời khẳng định mọi thiết bị ở mỗi quốc gia luôn dùng đúng một chuỗi. Thiết lập trình duyệt, ngôn ngữ, hệ điều hành và cách trình bày của ứng dụng đều có thể ảnh hưởng kết quả.

Một lỗi nguy hiểm là lưu chuỗi `05/06/2027` rồi ở bước sau tự hiểu nó theo định dạng khác. Nếu đọc theo ngày/tháng, đó là **5 tháng 6**; nếu đọc theo tháng/ngày, đó là **6 tháng 5**. Dữ liệu có thể bị đảo mà giao diện không báo lỗi.

**Nguyên tắc:** tách **giá trị và ý nghĩa** ra khỏi **cách trình bày cho người đọc**.

```text
Dữ liệu có ý nghĩa rõ
  ├─ Ngày lịch:      2027-06-05
  ├─ Số lượng:       1234.5
  ├─ Tiền:           amount = 5500000; currency = VND
  └─ Thời điểm hẹn:  2027-06-05T02:00:00Z
                          │
                          ▼
               Ngữ cảnh hiển thị
        locale + đơn vị + múi giờ + quy tắc
                          │
             ┌────────────┴────────────┐
             ▼                         ▼
       Giao diện vi-VN           Giao diện en-US
       cách viết quen thuộc      cách viết phù hợp
```

Đừng đảo ngược đường đi bằng cách coi một chuỗi đã định dạng để người đọc là định dạng lưu trữ hoặc nguồn tính toán mặc định.

## 2. Bốn khái niệm rất dễ bị gộp làm một

| Khái niệm | Nó trả lời câu hỏi nào? | Ví dụ |
| --- | --- | --- |
| **Ngôn ngữ nội dung** | Văn bản đang viết bằng ngôn ngữ gì? | `lang="vi"`, `lang="en"`. |
| **Locale** | Người dùng mong đợi quy ước định dạng nào? | `vi-VN`, `en-US`, `de-DE`. |
| **Múi giờ** | Thời điểm được thể hiện trong vùng thời gian nào? | `Asia/Ho_Chi_Minh`, `America/New_York`. |
| **Đơn vị / tiền tệ** | Giá trị sử dụng thước đo, loại tiền nào? | `VND`, `USD`, `m²`, `kg`. |

Chúng có thể liên quan nhưng **không đồng nhất**:

- Một trang tiếng Việt vẫn có thể thông báo giá bằng USD; `lang="vi"` không làm mọi khoản tiền trở thành VND.
- Một người đọc tiếng Anh có thể đang sống tại Việt Nam, muốn định dạng `en-US` nhưng xem lịch theo `Asia/Ho_Chi_Minh`.
- Hai người có cùng locale hiển thị có thể đang ở hai múi giờ khác nhau.
- Mã ngôn ngữ/khu vực `vi-VN` không phải là tên múi giờ.
- Thay ngôn ngữ hiển thị **không tự quy đổi** VND sang USD, m² sang ft² hoặc làm một lịch hẹn chuyển sang thời điểm khác.

### Khai báo ngôn ngữ của tài liệu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thông tin thuê phòng</title>
  </head>
  <body>
    <main>
      <h1>Thông tin thuê phòng</h1>
      <p>Hãy kiểm tra tiền cọc và thời gian xem phòng.</p>
    </main>
  </body>
</html>
```

`lang="vi"` giúp trình duyệt và công nghệ hỗ trợ biết ngôn ngữ chính của tài liệu; ví dụ trình đọc màn hình có thể chọn quy tắc phát âm tiếng Việt nếu hỗ trợ.

Khi một đoạn thực sự chuyển sang ngôn ngữ khác, có thể khai báo riêng:

```html
<p>
  Hệ thống dùng thuật ngữ
  <span lang="en">check-in</span>
  để chỉ thời điểm nhận phòng trong ví dụ tiếng Anh.
</p>
```

Đừng thay toàn bộ `lang` trang chỉ vì có một ký hiệu tiền tệ nước ngoài, và đừng đánh dấu mọi từ vay mượn như một đoạn đổi ngôn ngữ nếu ngữ cảnh không cần.

### `lang` không định dạng giá trị thay cho lập trình viên

Mã sau **không tự biến** văn bản thành một chuỗi ngày kiểu Việt Nam:

```html
<html lang="vi">
  <!-- Văn bản sau vẫn y nguyên như tác giả viết -->
  <body>
    <p>06/05/2027</p>
  </body>
</html>
```

`lang` không phân tích lại ngày tháng, không dịch nội dung và không chuyển đổi dữ liệu. Tác giả phải ghi ngày rõ nghĩa hoặc dùng giải pháp định dạng phù hợp.

## 3. Ngày lịch không phải một thời điểm có múi giờ

Trước khi chọn HTML hoặc kiểu dữ liệu cho ngày giờ, hãy hỏi:

**“Đây là một ngày trên lịch, một giờ trong ngày, hay một thời điểm thực sự đã xảy ra / sẽ xảy ra?”**

Ba khái niệm khác nhau:

1. **Ngày lịch**: “Ngày dự kiến chuyển vào là 5/6/2027”. Đây là một ngày, không cần giờ hoặc múi giờ để định nghĩa chính nó.
2. **Giờ trong ngày**: “Ca tiếp khách lúc 09:00”. Chưa đủ để xác định một thời điểm nếu không có ngày và ngữ cảnh múi giờ.
3. **Thời điểm xác định**: “Lịch xem phòng diễn ra lúc 09:00 ngày 05/06/2027 theo giờ Việt Nam”. Nếu ngày, giờ và múi giờ được xác định, có thể tìm ra thời điểm tương ứng trên dòng thời gian toàn cầu.

Ví dụ:

```text
Ngày lịch:           2027-06-05
Giờ địa phương:      09:00
Múi giờ áp dụng:     Asia/Ho_Chi_Minh

Một thời điểm tương ứng:
  2027-06-05T09:00:00+07:00
             =
  2027-06-05T02:00:00Z
```

Hai chuỗi cuối biểu diễn **cùng một thời điểm**. Chúng không phải hai lịch hẹn khác nhau. `Z` biểu thị UTC, còn `+07:00` biểu thị độ lệch bảy giờ phía trước UTC tại thời điểm được nêu.

**Không dùng một độ lệch cố định làm quy tắc cho mọi vùng.** Một số múi giờ có giờ mùa hè và thay đổi độ lệch theo ngày. Tên vùng như `America/New_York` cho biết các quy tắc lịch sử/địa phương cần áp dụng; chuỗi `-05:00` chỉ là **độ lệch ở một thời điểm cụ thể**, không thay thế hoàn toàn tên múi giờ.

## 4. Phần tử `<time>`: diễn đạt giá trị có thể đọc bằng máy

Phần tử `time` giúp gắn một giá trị ngày/giờ có cấu trúc với văn bản mà người dùng đọc.

### Một ngày lịch

```html
<p>
  Ngày dự kiến xem phòng:
  <time datetime="2027-06-05">05/06/2027</time>.
</p>
```

- `datetime="2027-06-05"` chứa **ngày lịch** theo dạng không mơ hồ `YYYY-MM-DD`.
- Văn bản `05/06/2027` là cách trình bày mà tác giả chọn cho người đọc.
- Đổi cách trình bày sang “5 tháng 6 năm 2027” **không đòi hỏi đổi ngày trong `datetime`**.

```html
<time datetime="2027-06-05">Ngày 5 tháng 6 năm 2027</time>
```

Việc viết tháng bằng chữ đặc biệt hữu ích khi người đọc đến từ nhiều vùng quen với thứ tự ngày/tháng khác nhau.

### Ngày và giờ địa phương chưa gắn múi giờ

```html
<time datetime="2027-06-05T09:00">
  09:00 ngày 05/06/2027
</time>
```

Giá trị này thể hiện một **ngày và giờ địa phương**, chưa có thông tin độ lệch UTC. Nếu cần đặt lịch thật, phải biết lịch này thuộc vùng giờ nào.

### Ngày và giờ có độ lệch UTC

```html
<time datetime="2027-06-05T09:00:00+07:00">
  09:00 ngày 05/06/2027, giờ Việt Nam (UTC+07:00)
</time>
```

Giá trị có `+07:00` làm rõ độ lệch ở thời điểm hẹn. Với hoạt động đặt lịch nhiều địa phương, máy chủ thường cần lưu **thời điểm xác định** và **múi giờ nghiệp vụ** theo mô hình thích hợp, thay vì chỉ giữ chuỗi hiển thị.

`datetime` trên `time` không tự chọn múi giờ cho người đọc hoặc tự chuyển đổi văn bản giữa các múi giờ. Nó là thông tin có cấu trúc; **văn bản hiển thị vẫn do ứng dụng tạo và phải khớp với dữ liệu**.

### Không dùng chuỗi mơ hồ làm `datetime`

```html
<!-- Không đúng định dạng giá trị ngày cho datetime -->
<time datetime="05/06/2027">05/06/2027</time>

<!-- Đúng: giá trị máy đọc được và chữ trình bày độc lập -->
<time datetime="2027-06-05">05/06/2027</time>
```

Không đưa tên múi giờ như `Asia/Ho_Chi_Minh` trực tiếp vào chuỗi `datetime` rồi giả định đó là định dạng chuẩn của thuộc tính. Tên múi giờ là dữ kiện **bổ sung**, cần được xử lý trong mô hình lịch của ứng dụng.

## 5. `input type="date"`: cách nhìn có thể theo địa phương, giá trị có cấu trúc

Một biểu mẫu yêu cầu ngày chuyển vào:

```html
<label for="ngay-chuyen">Ngày dự kiến chuyển vào</label>
<input
  id="ngay-chuyen"
  name="ngay_chuyen"
  type="date"
  value="2027-06-05"
  min="2027-06-01"
  max="2027-12-31"
  required
>
```

Các điểm quan trọng:

- Giá trị thuộc tính `value` của `input type="date"` sử dụng dạng ngày `YYYY-MM-DD`, ví dụ `2027-06-05`, **không** ghi `05/06/2027`.
- `min` và `max` cũng khai báo ngày theo dạng tương ứng.
- Bộ chọn có thể hiển thị “05/06/2027”, “6/5/2027” hoặc giao diện lịch khác tùy trình duyệt, ngôn ngữ và nền tảng.
- Giá trị được gửi với `name="ngay_chuyen"` giữ dạng ngày chuẩn khi điều khiển có giá trị hợp lệ.
- `type="date"` **không lưu múi giờ**; nó biểu diễn một ngày lịch.
- Trình duyệt có thể cung cấp kiểm tra ngày cơ bản, nhưng máy chủ vẫn phải kiểm tra ngày còn được chấp nhận theo lịch kinh doanh.

**Không dùng `placeholder="dd/mm/yyyy"` như nguồn giải thích duy nhất**: bộ chọn ngày gốc thường có cách nhập/giao diện riêng và placeholder không phải lúc nào cũng được dùng như với `type="text"`.

Thêm hướng dẫn hiển thị khi cần:

```html
<label for="ngay-xem">Ngày dự kiến xem phòng</label>
<p id="huong-dan-ngay">
  Chọn ngày trên lịch. Hệ thống sẽ xác nhận lại khả năng
  tiếp nhận; ngày chọn chưa phải lịch đã được giữ chỗ.
</p>
<input
  id="ngay-xem"
  name="ngay_xem"
  type="date"
  aria-describedby="huong-dan-ngay"
  required
>
```

### Trình duyệt có thể hiển thị khác nhau — đó không phải lỗi dữ liệu

Bộ chọn ngày bản địa có thể thay đổi thứ tự ngày/tháng, tên tháng, hướng dẫn bàn phím hoặc giao diện cảm ứng. Khi kiểm thử:

1. Xem **giá trị thực** của `input.value` và payload được gửi.
2. Kiểm tra ngày người dùng đã chọn có đúng ý nghĩa.
3. Thử dùng bàn phím và công nghệ hỗ trợ.
4. Không kết luận một trình duyệt hiển thị khác ảnh thiết kế là nó đang gửi ngày sai.

Nếu sản phẩm không thể sử dụng bộ chọn gốc trên một nền tảng mục tiêu và phải có giao diện riêng, cần thiết kế đầy đủ nhập liệu, nhãn, lịch, quy tắc ngày và kiểm thử trợ năng. Đừng thay `date` bằng một trường text tùy ý chỉ vì muốn ép một cách vẽ lịch giống hệt ở mọi nơi.

## 6. Giờ, `datetime-local` và dữ liệu múi giờ bị thiếu

### Giờ trong ngày: `type="time"`

```html
<label for="gio-lien-he">Giờ muốn được liên hệ</label>
<input
  id="gio-lien-he"
  name="gio_lien_he"
  type="time"
  value="09:00"
>
```

`type="time"` diễn đạt giờ trong ngày. Cách hiển thị có thể là 09:00 hoặc 9:00 AM tùy thiết bị/locale; giá trị máy đọc được thường theo dạng 24 giờ như `09:00`. **Nó không tự mang ngày hoặc múi giờ**.

Nếu doanh nghiệp chỉ nhận lịch trong một số ca định sẵn, `select` có thể phù hợp hơn:

```html
<label for="ca-xem">Khung giờ xem phòng (giờ Việt Nam)</label>
<select id="ca-xem" name="ca_xem" required>
  <option value="">Chọn khung giờ</option>
  <option value="09:00">09:00 sáng</option>
  <option value="14:00">14:00 chiều</option>
</select>
```

Đây là các **giá trị trong tập lựa chọn của nghiệp vụ**; máy chủ không được chấp nhận một ca tự tạo như `25:00` chỉ vì client gửi lên.

### `datetime-local`: ngày và giờ, nhưng không tự mang múi giờ

```html
<label for="lich-hen">Ngày giờ mong muốn</label>
<input
  id="lich-hen"
  name="lich_hen"
  type="datetime-local"
  value="2027-06-05T09:00"
>
```

Giá trị `2027-06-05T09:00` cho biết **ngày 5 tháng 6 năm 2027 lúc 09:00 theo giờ địa phương của ngữ cảnh được quy định**, nhưng không chứa vùng `Asia/Ho_Chi_Minh` hay độ lệch `+07:00`.

Không giả định trình duyệt đã tự chuyển `datetime-local` sang UTC. Cũng không tự gắn chữ “UTC” vào giá trị này khi nhận request.

Đối với hệ thống đặt lịch, cần quy định rõ **giờ của địa điểm tổ chức** hay **giờ của người dùng**. Một form như sau rõ hơn nếu mọi lịch xem phòng đều theo giờ Việt Nam:

```html
<fieldset>
  <legend>Ngày và giờ xem phòng (theo giờ Việt Nam)</legend>

  <label for="ngay-hen">Ngày dự kiến</label>
  <input id="ngay-hen" name="ngay_hen" type="date" required>

  <label for="gio-hen">Giờ dự kiến</label>
  <input id="gio-hen" name="gio_hen" type="time" required>

  <p>
    Giờ áp dụng cho địa điểm xem phòng tại Việt Nam.
    Hệ thống sẽ xác nhận lịch thực tế.
  </p>
</fieldset>
```

Máy chủ cần gắn ngày–giờ với múi giờ đúng và kiểm tra khoảng thời gian, lịch còn trống, điều kiện nghiệp vụ. Với các vùng có giờ mùa hè, một ngày và giờ địa phương có thể **không tồn tại hoặc xảy ra hai lần** quanh thời điểm chuyển giờ; cách xử lý phải được xác định rõ, không mặc định chọn đại một thời điểm.

## 7. Lưu ngày lịch và thời điểm: đừng biến cái này thành cái kia

Một lỗi JavaScript nổi tiếng xuất phát từ việc biến **ngày lịch** thành một `Date` tượng trưng cho **thời điểm UTC** rồi hiển thị bằng múi giờ địa phương.

```js
const ngayLich = '2027-06-05';

// Chuỗi YYYY-MM-DD được JavaScript Date diễn giải
// theo quy tắc thời điểm UTC khi parse ở dạng này.
const thoiDiem = new Date(ngayLich);

console.log(thoiDiem.toISOString());
// 2027-06-05T00:00:00.000Z
```

Nếu định dạng `thoiDiem` ở một vùng có độ lệch âm so với UTC, văn bản có thể hiện **ngày hôm trước**. Trong khi dữ liệu gốc “ngày chuyển vào 2027-06-05” vốn chỉ là **ngày lịch**, không phải lịch hẹn lúc 00:00 UTC.

**Cách tư duy an toàn hơn:**

- Ngày chuyển vào, ngày sinh, hạn theo ngày lịch: giữ dạng ngày lịch có cấu trúc, ví dụ `YYYY-MM-DD`; chỉ biến thành thời điểm khi nghiệp vụ xác định giờ/múi giờ rõ.
- Lịch hẹn đã chốt: lưu hoặc truyền thời điểm xác định, ví dụ UTC hay chuỗi có offset, đồng thời giữ múi giờ của địa điểm khi cần giải thích và tính toán theo lịch.
- Thời gian mở cửa lặp lại “09:00–17:00”: thường là **giờ địa phương theo lịch**, không phải cùng một thời điểm UTC lặp mỗi ngày.
- Ngày hết hạn được hiểu theo địa phương: phải nói rõ “hết ngày” theo múi giờ nào; tránh tự diễn dịch thời hạn pháp lý từ giờ máy người dùng.

### Định dạng một ngày lịch mà không đổi sang ngày khác

Có thể giữ giá trị ngày dưới dạng chuỗi và hiển thị nhờ `<time>` trong HTML, hoặc sử dụng một mô hình ngày lịch phù hợp. Nếu cần minh họa bằng `Intl.DateTimeFormat` với đối tượng `Date`, có thể chọn mốc UTC **và định dạng trong UTC** một cách nhất quán, chỉ để lấy cách viết ngày:

```js
const ngay = '2027-06-05';
const [nam, thang, ngayTrongThang] = ngay.split('-').map(Number);

// Chỉ dùng làm điểm neo để định dạng NGÀY LỊCH.
// Không coi đây là thời điểm giờ hẹn tại Việt Nam.
const mocUtc = new Date(
  Date.UTC(nam, thang - 1, ngayTrongThang)
);

const formatted = new Intl.DateTimeFormat('vi-VN', {
  dateStyle: 'long',
  timeZone: 'UTC'
}).format(mocUtc);

console.log(formatted);
```

Ví dụ giả định `ngay` đã là **ngày hợp lệ**. `Date.UTC` có thể chuẩn hóa giá trị ngày/tháng không hợp lệ thay vì tự báo lỗi theo chính sách ứng dụng. Máy chủ phải kiểm tra định dạng và ngày thật trước khi lưu; đoạn mã này chỉ minh họa cách giữ một ngày lịch khi trình bày.

Đối với một lịch hẹn thật, **không dùng mẹo UTC ở trên để thay múi giờ địa điểm**. Hãy xử lý như một thời điểm có quy tắc múi giờ.

## 8. `Intl.DateTimeFormat`: định dạng một thời điểm có ngữ cảnh rõ

JavaScript cung cấp `Intl.DateTimeFormat` để hiển thị ngày giờ theo locale và tùy chọn múi giờ:

```js
// Thời điểm được xác định bằng offset +07:00.
const instant = new Date('2027-06-05T09:00:00+07:00');

const formatterVi = new Intl.DateTimeFormat('vi-VN', {
  dateStyle: 'long',
  timeStyle: 'short',
  timeZone: 'Asia/Ho_Chi_Minh'
});

const formatterEn = new Intl.DateTimeFormat('en-US', {
  dateStyle: 'long',
  timeStyle: 'short',
  timeZone: 'Asia/Ho_Chi_Minh'
});

console.log(formatterVi.format(instant));
console.log(formatterEn.format(instant));
```

Hai kết quả có thể khác **cách gọi tháng, thứ tự ngày/tháng, dấu và kiểu đồng hồ**, nhưng đều thể hiện một thời điểm theo **múi giờ Việt Nam**.

Thay `'Asia/Ho_Chi_Minh'` bằng `'America/New_York'` sẽ yêu cầu định dạng **cùng thời điểm** theo giờ địa phương tại New York. Điều đó có thể đổi ngày hiển thị, không phải vì dữ liệu hẹn bị sửa, mà vì cùng một thời điểm có giờ lịch khác ở một địa phương khác.

### Không suy múi giờ chỉ từ locale

```js
// Thiếu timeZone tường minh: dùng múi giờ mặc định
// của môi trường thực thi, không bắt buộc là Việt Nam.
const format = new Intl.DateTimeFormat('vi-VN', {
  dateStyle: 'long',
  timeStyle: 'short'
});
```

`vi-VN` **không ép** múi giờ thành `Asia/Ho_Chi_Minh`. Nếu cuộc hẹn gắn với địa điểm tại Việt Nam, hãy khai báo `timeZone` khi định dạng để tránh kết quả khác giữa máy người dùng và máy chủ.

Ngược lại, nếu ứng dụng muốn “hiển thị theo múi giờ tôi đang dùng”, có thể dùng múi giờ do người dùng lựa chọn hoặc môi trường cung cấp, **đồng thời ghi rõ đó là giờ của người xem**. Đừng âm thầm chuyển hiển thị khi quy trình thuê yêu cầu giờ của địa điểm.

### Một số lựa chọn định dạng

```js
const meeting = new Date('2027-06-05T09:00:00+07:00');

const full = new Intl.DateTimeFormat('vi-VN', {
  weekday: 'long',
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'Asia/Ho_Chi_Minh'
}).format(meeting);

const clock = new Intl.DateTimeFormat('en-US', {
  hour: 'numeric',
  minute: '2-digit',
  hour12: true,
  timeZone: 'Asia/Ho_Chi_Minh'
}).format(meeting);

console.log(full);
console.log(clock);
```

Nếu dùng `hour12` hoặc `hourCycle`, hãy kiểm tra kết quả thực tế: cùng một giá trị giờ có thể được mô tả bằng `09:00` hoặc `9:00 AM`. **Đừng tự cắt/chắp chuỗi AM/PM** bằng các phép thay chữ đơn giản vì quy tắc có thể khác ở các locale.

Cần nhớ: `Intl.DateTimeFormat` **định dạng dữ liệu có cấu trúc**, không phải công cụ tự động đoán ý nghĩa chuỗi `05/06/2027` mà người dùng nhập.

## 9. Số: dấu phân nhóm và dấu thập phân không giống nhau ở mọi nơi

Ví dụ cùng giá trị số:

```text
Giá trị toán học: 1234.5

Cách viết thường gặp trong tiếng Việt: 1.234,5
Cách viết thường gặp trong tiếng Anh Mỹ: 1,234.5
```

Ở nhiều địa phương:

- Dấu **phẩy** có thể dùng làm dấu thập phân.
- Dấu **chấm** có thể dùng để phân nhóm hàng nghìn.
- Một số nơi dùng khoảng trắng hoặc các ký tự phân nhóm khác.
- Ký tự số hiển thị có thể khác bộ chữ số Latin trên một số hệ thống/locale.
- Số âm, phần trăm, vị trí đơn vị và dấu cách có thể có quy tắc riêng.

Vì thế, **không biến một chuỗi đã định dạng cho người đọc thành số** bằng cách đơn giản xóa mọi dấu chấm hoặc dấu phẩy mà không biết chính sách đầu vào.

### Định dạng với `Intl.NumberFormat`

```js
const amount = 1234.5;

const vi = new Intl.NumberFormat('vi-VN', {
  maximumFractionDigits: 1
}).format(amount);

const en = new Intl.NumberFormat('en-US', {
  maximumFractionDigits: 1
}).format(amount);

console.log('vi-VN:', vi);
console.log('en-US:', en);
```

Thay vì tự nối dấu phân nhóm, bộ định dạng dùng locale yêu cầu. Không nên viết bài kiểm tra so sánh chuỗi chính xác với một mẫu duy nhất nếu môi trường triển khai có khác biệt về khoảng trắng Unicode hoặc quy tắc dữ liệu locale.

### `Intl.NumberFormat` không phải công cụ parse

JavaScript có `Intl.NumberFormat` để **format**, nhưng không có phương thức chuẩn tương ứng kiểu `Intl.NumberFormat.parse()` để tự chuyển mọi chuỗi đã định dạng thành số.

```js
const raw = '1.234,5';

// Không coi Number() là hàm parse quốc tế hóa tổng quát.
console.log(Number(raw)); // NaN trong trường hợp này
```

Nếu sản phẩm cho phép người dùng nhập số có dấu phẩy thập phân hoặc dấu nhóm theo locale, phải có **quy tắc phân tích cú pháp rõ ràng**, thông báo ví dụ nhập, kiểm tra ở máy chủ và thử nhiều trường hợp. Không tự đoán từ chuỗi mơ hồ `1,234` rằng người dùng muốn “một phẩy hai ba bốn” hay “một nghìn hai trăm ba mươi tư”.

## 10. `input type="number"` và giá trị số chuẩn hóa

HTML có điều khiển dành cho các **số lượng có nghĩa toán học**:

```html
<label for="so-nguoi">Số người dự kiến ở</label>
<input
  id="so-nguoi"
  name="so_nguoi"
  type="number"
  min="1"
  max="8"
  step="1"
  value="2"
  required
>
```

Đây là số lượng có thể so sánh, tăng/giảm hoặc tính toán, nên `type="number"` hợp lý.

Một số điểm cần nhớ:

- Giá trị thuộc tính `value` và giá trị gửi biểu mẫu phải theo **cú pháp số hợp lệ của HTML**, không phải chuỗi có dấu nhóm tùy địa phương.
- Bộ chọn/bàn phím và cách người dùng nhập có thể thay đổi theo trình duyệt hoặc locale.
- `min`, `max`, `step`, `required` giúp kiểm tra **ở trình duyệt**, không bảo đảm dữ liệu từ request là đáng tin.
- `inputmode` (nếu sử dụng) chỉ gợi ý kiểu bàn phím, không đặt quy tắc số hoặc sửa cú pháp.
- Một số trình duyệt có thể cho phép nhập các ký tự trung gian trong lúc người dùng gõ; điều đó không đồng nghĩa giá trị cuối được xem là hợp lệ.

### Với số thập phân, giá trị HTML dùng dấu chấm làm dấu thập phân

```html
<label for="dien-tich">Diện tích dự kiến (m²)</label>
<input
  id="dien-tich"
  name="dien_tich"
  type="number"
  min="0"
  step="0.5"
  value="35.5"
>
```

Trong mã HTML, `value="35.5"` là giá trị số có phần thập phân. **Không** viết `value="35,5"` chỉ vì người đọc tiếng Việt quen dấu phẩy; cũng không viết `value="1.234,5"`.

Nếu giao diện có quy tắc cho phép nhập số **ở dạng văn bản theo locale**, có thể cân nhắc:

```html
<label for="dien-tich-theo-vung">
  Diện tích (m², nhập theo định dạng đã hướng dẫn)
</label>
<p id="goi-y-dien-tich">
  Ví dụ: 35,5 m² nếu biểu mẫu này sử dụng dấu phẩy thập phân.
</p>
<input
  id="dien-tich-theo-vung"
  name="dien_tich_van_ban"
  type="text"
  inputmode="decimal"
  aria-describedby="goi-y-dien-tich"
>
```

Nhưng khi dùng `type="text"`, giá trị **là chuỗi**. Máy chủ cần parse theo **quy tắc đã công bố**, không tin `inputmode="decimal"` có khả năng lọc ký tự hay xác thực cú pháp.

### Không dùng số học cho mã định danh có chữ số

```html
<label for="ma-buu-chinh">Mã bưu chính</label>
<input
  id="ma-buu-chinh"
  name="ma_buu_chinh"
  type="text"
  autocomplete="postal-code"
>

<label for="dien-thoai">Số điện thoại</label>
<input
  id="dien-thoai"
  name="dien_thoai"
  type="tel"
  autocomplete="tel"
>
```

Mã `00123` không nhất thiết là mã `123`. Số điện thoại có thể bắt đầu bằng số 0, có dấu `+` và các cách trình bày khác. Chúng là **chuỗi định danh**, không phải giá trị để cộng/trừ.

Đặc biệt, mã bưu chính ở một số quốc gia có cả chữ và số; không ép `inputmode="numeric"` hoặc `pattern="[0-9]+"` trên biểu mẫu đa quốc gia nếu nghiệp vụ không thực sự chỉ chấp nhận chữ số.

## 11. Tiền tệ: hiển thị không phải đổi tiền

Tiền có ít nhất hai dữ kiện riêng:

1. **Lượng tiền** (*amount*).
2. **Đơn vị tiền tệ** (*currency*), ví dụ `VND`, `USD`.

Ví dụ:

```text
amount   = 5500000
currency = VND
```

Nếu chỉ lưu `5500000` rồi đặt ký hiệu `$` ở một giao diện khác, người dùng có thể hiểu hoàn toàn sai. Không tự thay đơn vị tiền tệ theo ngôn ngữ trình duyệt.

### Định dạng bằng `Intl.NumberFormat`

```js
const amount = 5500000;

const viVnd = new Intl.NumberFormat('vi-VN', {
  style: 'currency',
  currency: 'VND',
  maximumFractionDigits: 0
}).format(amount);

const enVnd = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'VND',
  maximumFractionDigits: 0
}).format(amount);

console.log(viVnd);
console.log(enVnd);
```

Hai dòng có thể biểu diễn cùng **5.500.000 VND** bằng những cách đặt ký hiệu, phân nhóm và khoảng cách khác nhau.

**Không có chuyển đổi tỷ giá** nào được thực hiện chỉ vì bạn thay `'vi-VN'` thành `'en-US'`. Nếu muốn hiển thị USD tương đương, hệ thống cần dữ liệu tỷ giá, thời điểm tỷ giá, cách làm tròn và quy tắc nghiệp vụ riêng.

### Giá trị nhập tiền và độ chính xác

Giả sử dịch vụ sử dụng **đồng Việt Nam nguyên đơn vị** và không nhận giá trị có phần lẻ trong bài tập:

```html
<label for="ngan-sach">Ngân sách dự kiến mỗi tháng (VND)</label>
<input
  id="ngan-sach"
  name="ngan_sach"
  type="number"
  min="0"
  max="100000000"
  step="100000"
  value="5500000"
>
```

Không đưa chuỗi `5.500.000` trực tiếp vào thuộc tính `value` của `type="number"`. Dấu phân nhóm là **cách hiển thị**; dữ liệu số gửi tới máy chủ cần được phân tích và kiểm tra theo cú pháp hợp lệ.

Trong ứng dụng tài chính thật:

- Cần quy tắc **đơn vị nhỏ nhất**, số chữ số thập phân và làm tròn.
- Không nên dùng phép tính số dấu phẩy động thiếu kiểm soát cho các khoản tiền yêu cầu tính chính xác.
- Với số tiền nguyên nằm trong phạm vi an toàn, có thể dùng số nguyên và kiểm tra `Number.isSafeInteger()` ở JavaScript minh họa.
- Máy chủ vẫn là nguồn tính giá áp dụng, phí, khuyến mại và điều kiện hợp đồng; client chỉ nên hiển thị **ước tính** nếu đó là mục đích.
- Đừng dùng `input type="hidden" name="tong_tien"` làm bằng chứng mức phải trả; trường hidden vẫn có thể bị sửa.

### Phần trăm và đơn vị đo

```js
const fraction = 0.25;

console.log(new Intl.NumberFormat('vi-VN', {
  style: 'percent',
  maximumFractionDigits: 0
}).format(fraction));
```

`style: 'percent'` hiểu `0.25` là **25%**, không phải 0,25%. Nếu dữ liệu gốc đã là số `25` đại diện cho “25%” theo quy ước ứng dụng, cần chuyển về tỷ lệ phù hợp trước khi dùng formatter, không hiển thị nhầm thành 2.500%.

Với đơn vị đo, cần phân biệt:

- **Chỉ thay cách viết đơn vị:** ví dụ `m²` có thể được ghi kèm ngôn ngữ phù hợp.
- **Thực sự quy đổi đơn vị:** ví dụ mét vuông sang feet vuông cần phép tính và quy tắc làm tròn riêng.

Đừng đưa cùng giá trị `35` rồi thay nhãn `m²` thành `ft²` mà không quy đổi.

## 12. Họ tên, địa chỉ và số liên hệ không theo một khuôn quốc gia duy nhất

Quốc tế hóa không chỉ dành cho ngày/giờ và số. Cấu trúc thông tin cá nhân cũng có thể khác nhau.

### Họ và tên

Không nên giả định mọi người đều có đúng hai thành phần “first name / last name”, mọi tên chỉ dùng chữ cái Latin không dấu hoặc thứ tự luôn giống nhau.

Một phương án đơn giản cho nhu cầu liên hệ:

```html
<label for="ho-ten">Họ và tên</label>
<input
  id="ho-ten"
  name="ho_ten"
  type="text"
  autocomplete="name"
>
```

Nếu nghiệp vụ thực sự cần từng thành phần để xử lý giấy tờ, phải giải thích ý nghĩa, thứ tự và giới hạn theo quy tắc của dịch vụ; không tự chia tên bằng khoảng trắng rồi coi phần cuối chắc chắn là họ.

Tên tiếng Việt có dấu, tên có dấu gạch nối, dấu nháy, khoảng trắng hoặc hệ chữ khác đều cần được xem xét theo **chính sách dữ liệu thực tế**, không phải theo bộ lọc `pattern="[A-Za-z]+"` quá hẹp.

### Địa chỉ

Địa chỉ các quốc gia không luôn có cùng thứ tự số nhà, phố, vùng, mã bưu chính:

```html
<fieldset>
  <legend>Địa chỉ liên hệ</legend>

  <label for="quoc-gia">Quốc gia hoặc vùng lãnh thổ</label>
  <input
    id="quoc-gia"
    name="quoc_gia"
    type="text"
    autocomplete="country-name"
  >

  <label for="dia-chi">Địa chỉ đường/phố</label>
  <textarea
    id="dia-chi"
    name="dia_chi"
    rows="3"
    autocomplete="street-address"
  ></textarea>

  <label for="ma-buu-chinh">Mã bưu chính (nếu có)</label>
  <input
    id="ma-buu-chinh"
    name="ma_buu_chinh"
    type="text"
    autocomplete="postal-code"
  >
</fieldset>
```

Nếu sản phẩm phục vụ nhiều quốc gia, đừng bắt buộc “Tỉnh/Thành phố” theo cùng một mô hình cho mọi nơi mà không xét cấu trúc địa phương. Có những hệ thống địa chỉ không dùng mã bưu chính trong mọi tình huống, hoặc mã chứa chữ cái.

Các token `autocomplete` giúp trình duyệt nhận diện dữ liệu, nhưng **không tự xác thực địa chỉ thực tế**.

### Điện thoại

```html
<label for="dien-thoai-quoc-te">Số điện thoại liên hệ</label>
<p id="huong-dan-tel">
  Nếu có, hãy nhập mã quốc gia. Ví dụ cách viết minh họa: +84 ...
</p>
<input
  id="dien-thoai-quoc-te"
  name="dien_thoai"
  type="tel"
  autocomplete="tel"
  aria-describedby="huong-dan-tel"
>
```

`type="tel"` phù hợp hơn `type="number"`, nhưng **không có một cú pháp số điện thoại toàn cầu duy nhất được mọi trình duyệt tự xác minh**. Các dấu `+`, khoảng trắng, dấu ngoặc hay số 0 đầu có thể mang ý nghĩa trong quá trình nhập. Máy chủ cần áp dụng quy tắc chuẩn hóa phù hợp với quốc gia/chính sách, và xác minh quyền sở hữu số nếu nghiệp vụ yêu cầu.

## 13. Chữ viết hai chiều và nội dung từ nhiều hệ chữ

Một trang tiếng Việt chủ yếu hiển thị từ trái sang phải, nhưng tên người, tên địa điểm hoặc đoạn văn do người dùng nhập có thể dùng chữ viết từ phải sang trái.

Khi ghép một chuỗi không kiểm soát với dấu câu và mã phòng, **thứ tự hiển thị** có thể gây nhầm lẫn dù các ký tự trong dữ liệu vẫn đúng thứ tự logic.

HTML hỗ trợ `dir` và phần tử `bdi` để xử lý ngữ cảnh hướng chữ:

```html
<p>
  Người đặt lịch:
  <bdi dir="auto">اسم المستخدم</bdi>
  — mã yêu cầu P201.
</p>
```

`bdi` giúp cô lập đoạn văn bản có hướng viết khác khỏi nội dung xung quanh, hữu ích khi hiển thị tên do người dùng cung cấp. `dir="auto"` có thể để trình duyệt xác định hướng phù hợp với văn bản.

Nếu một đoạn nội dung thực sự viết bằng tiếng Ả Rập, có thể khai báo ngôn ngữ và hướng chữ ở nơi phù hợp:

```html
<p lang="ar" dir="rtl">معلومات الحجز</p>
```

**Không** dùng `dir="rtl"` để “đảo thứ tự ngày tháng” hoặc sửa cách viết số theo địa phương. `dir` xử lý **hướng văn bản**, còn cách định dạng ngày, tiền hay số là những quyết định khác.

Không dùng CSS `direction` hoặc `unicode-bidi` một cách tùy tiện để thay vai trò ngữ nghĩa của `dir` và `bdi` khi đang hiển thị dữ liệu đa ngôn ngữ.

## 14. Trình duyệt, JavaScript và máy chủ cần thống nhất ý nghĩa

Mô hình luồng dữ liệu:

```text
Người dùng xem giao diện được định dạng
       │
       ▼
Nhập bằng điều khiển HTML
       │  - type=date → giá trị dạng ngày
       │  - type=time → giá trị dạng giờ
       │  - type=number → giá trị số theo HTML
       │  - tel/text → chuỗi định danh
       ▼
FormData / HTTP request
       │
       ▼
Máy chủ kiểm tra theo loại dữ liệu và nghiệp vụ
       │
       ├─ Không hợp lệ → lỗi rõ, giữ dữ liệu có thể giữ an toàn
       │
       └─ Hợp lệ → lưu dữ liệu có nghĩa rõ ràng
                           │
                           ▼
                Định dạng khi hiển thị
              locale + múi giờ + đơn vị
```

Với biểu mẫu đặt lịch:

- Browser cung cấp bộ chọn ngày nhưng **không quyết định lịch còn chỗ**.
- Browser có thể hiển thị giờ theo kiểu 12/24 giờ nhưng **không tự quy đổi múi giờ cho `datetime-local`**.
- Browser có thể kiểm tra `min`/`max`/`step` nhưng request ngoài giao diện vẫn có thể vượt qua.
- Server phải xác định rõ **múi giờ của địa điểm**, phạm vi ngày/giờ, trạng thái lịch và quyền đặt.
- Nếu hiển thị tiền, server nên là nơi tính khoản chính thức; đừng tin một tổng đã định dạng từ client.
- Khi có phản hồi lỗi, tránh gửi lại tên/email hoặc dữ liệu nhạy cảm trong URL/query nếu không cần. Escape dữ liệu người dùng đúng ngữ cảnh trước khi đưa vào HTML.

### Đừng dựa hoàn toàn vào ngôn ngữ trình duyệt để đoán ý định

Locale có thể là cài đặt trình duyệt, lựa chọn của người dùng hoặc ngữ cảnh tài khoản. Đó là **gợi ý định dạng**, không phải bằng chứng quốc tịch, nơi cư trú hay múi giờ.

Nếu người dùng chọn ngôn ngữ hiển thị `en-US` nhưng đang đặt lịch xem phòng tại Việt Nam, thời gian trên form phải ghi rõ **đang theo giờ của địa điểm hay giờ của người xem**. Nếu cần chuyển đổi giờ cho người ở xa, hiển thị nhãn đủ rõ để tránh nhầm lịch hẹn.

## 15. Ví dụ hoàn chỉnh: giao diện ngày giờ và dự toán theo locale

Trang minh họa sau kết hợp nhiều nguyên tắc:

- HTML đầu tiên có tiêu đề, lịch hẹn minh họa, điều kiện, các trường có nhãn và nút gửi.
- Ngày hẹn mẫu dùng `<time datetime>` chứa ngày giờ với độ lệch UTC rõ ràng.
- Người dùng có thể chọn **cách hiển thị** `vi-VN` hoặc `en-US`; lựa chọn này **không đổi lịch hẹn**, **không đổi VND sang USD**.
- Ngân sách/tháng và số tháng là **số lượng**; tổng ngân sách dự kiến được tính bằng JavaScript, dùng `Intl.NumberFormat`.
- Ngày mong muốn nhập bằng `type="date"`; khung giờ chọn từ danh sách và ghi rõ **giờ Việt Nam**.
- Khi JavaScript không chạy, dữ liệu quan trọng và biểu mẫu vẫn hiện; người dùng có thể gửi tới endpoint minh họa để máy chủ tính/kiểm tra.
- Ứng dụng không tự xác nhận lịch chỉ từ dữ liệu giao diện.

### Tài liệu HTML/CSS/JavaScript

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký xem phòng — Ngày giờ và ngân sách</title>
    <style>
      * {
        box-sizing: border-box;
      }

      body {
        max-width: 44rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.55 system-ui, Arial, sans-serif;
      }

      .truong {
        margin-block: 1rem;
      }

      label,
      input,
      select {
        display: block;
      }

      input,
      select,
      button {
        font: inherit;
        max-width: 100%;
      }

      input,
      select {
        padding: 0.55rem;
      }

      .du-toan {
        border: 1px solid #8997a0;
        padding: 1rem;
        margin-block: 1rem;
      }

      output {
        font-weight: 700;
        overflow-wrap: anywhere;
      }

      :focus-visible {
        outline: 3px solid #165b8a;
        outline-offset: 3px;
      }
    </style>
  </head>

  <body>
    <main>
      <h1>Đăng ký xem phòng</h1>
      <p>
        Form minh họa cho nhu cầu quốc tế hóa;
        các dữ kiện dưới đây không phải lịch hoặc báo giá thật.
      </p>

      <section aria-labelledby="lich-mau">
        <h2 id="lich-mau">Thời gian hẹn minh họa</h2>
        <p>
          Lịch mẫu tại Việt Nam:
          <time
            id="thoi-gian-mau"
            datetime="2027-06-05T09:00:00+07:00"
          >
            09:00 ngày 05/06/2027 (giờ Việt Nam, UTC+07:00)
          </time>.
        </p>
        <p id="goi-y-gio">
          Thay ngôn ngữ hiển thị không thay thời điểm hẹn.
          Giờ thực tế sẽ được máy chủ xác nhận.
        </p>
      </section>

      <form action="/yeu-cau-xem-phong" method="post">
        <!-- Website thật cần triển khai endpoint và bảo vệ CSRF phù hợp. -->

        <div class="truong">
          <label for="locale">
            Ngôn ngữ và quy ước hiển thị phần dự toán
          </label>
          <select id="locale" name="locale">
            <option value="vi-VN">Tiếng Việt (Việt Nam)</option>
            <option value="en-US">English (United States)</option>
          </select>
        </div>

        <fieldset>
          <legend>Ngày và giờ muốn xem phòng (giờ Việt Nam)</legend>

          <div class="truong">
            <label for="ngay-xem">Ngày dự kiến xem phòng</label>
            <input
              id="ngay-xem"
              name="ngay_xem"
              type="date"
              min="2027-06-01"
              max="2027-12-31"
              value="2027-06-05"
              required
            >
          </div>

          <div class="truong">
            <label for="ca-xem">Khung giờ mong muốn</label>
            <select id="ca-xem" name="ca_xem" required>
              <option value="">Chọn khung giờ</option>
              <option value="09:00">09:00</option>
              <option value="14:00">14:00</option>
            </select>
          </div>
        </fieldset>

        <fieldset>
          <legend>Ngân sách dự kiến</legend>

          <div class="truong">
            <label for="ngan-sach">
              Ngân sách mỗi tháng (VND)
            </label>
            <input
              id="ngan-sach"
              name="ngan_sach"
              type="number"
              min="0"
              max="100000000"
              step="100000"
              value="5500000"
              required
            >
          </div>

          <div class="truong">
            <label for="so-thang">Số tháng dự kiến thuê</label>
            <input
              id="so-thang"
              name="so_thang"
              type="number"
              min="1"
              max="12"
              step="1"
              value="3"
              required
            >
          </div>

          <p class="du-toan">
            <label for="tong-du-kien">Tổng ngân sách dự kiến:</label>
            <output
              id="tong-du-kien"
              for="ngan-sach so-thang"
              aria-describedby="goi-y-du-toan"
            >
              Chưa tính trực tiếp trên trang
            </output>
          </p>

          <p id="goi-y-du-toan">
            Công thức: ngân sách/tháng × số tháng.
            Đây chỉ là dự toán, chưa gồm cọc và phí phát sinh.
          </p>
        </fieldset>

        <div class="truong">
          <label for="dien-thoai">Số điện thoại liên hệ</label>
          <input
            id="dien-thoai"
            name="dien_thoai"
            type="tel"
            autocomplete="tel"
          >
        </div>

        <button type="submit">Gửi yêu cầu tư vấn</button>
        <button type="reset">Khôi phục thông tin</button>
      </form>

      <noscript>
        <p>
          JavaScript không chạy: kết quả ước tính không
          tự cập nhật. Nếu máy chủ cung cấp chức năng,
          nút Gửi vẫn gửi dữ liệu để được kiểm tra.
        </p>
      </noscript>
    </main>

    <script>
      const form = document.querySelector('form');
      const localeSelect = document.getElementById('locale');
      const budget = document.getElementById('ngan-sach');
      const months = document.getElementById('so-thang');
      const output = document.getElementById('tong-du-kien');
      const meetingTime = document.getElementById('thoi-gian-mau');

      // Thời điểm mẫu được định nghĩa bằng offset +07:00,
      // không phải một chuỗi ngày tháng mơ hồ.
      const exampleInstant = new Date('2027-06-05T09:00:00+07:00');

      function updatePresentation() {
        const locale = localeSelect.value;
        const isEnglish = locale === 'en-US';

        try {
          const dateText = new Intl.DateTimeFormat(locale, {
            dateStyle: 'long',
            timeStyle: 'short',
            timeZone: 'Asia/Ho_Chi_Minh'
          }).format(exampleInstant);

          // Chỉ đổi lang nếu đã có văn bản theo locale mới.
          // Nhãn xung quanh vẫn là tiếng Việt trong demo này.
          meetingTime.lang = isEnglish ? 'en' : 'vi';
          meetingTime.textContent = dateText + (
            isEnglish ? ' (Vietnam time)' : ' (giờ Việt Nam)'
          );
        } catch (error) {
          // Giữ văn bản HTML mặc định nếu định dạng không thực hiện được.
        }

        if (!budget.checkValidity() || !months.checkValidity()) {
          output.value = 'Vui lòng nhập số hợp lệ';
          return;
        }

        const monthly = budget.valueAsNumber;
        const count = months.valueAsNumber;

        if (!Number.isSafeInteger(monthly) ||
            !Number.isSafeInteger(count) ||
            count < 1 || count > 12) {
          output.value = 'Chưa tính được';
          return;
        }

        const total = monthly * count;

        if (!Number.isSafeInteger(total)) {
          output.value = 'Kết quả vượt phạm vi tính an toàn';
          return;
        }

        try {
          const moneyText = new Intl.NumberFormat(locale, {
            style: 'currency',
            currency: 'VND',
            maximumFractionDigits: 0
          }).format(total);
          output.lang = isEnglish ? 'en' : 'vi';
          output.value = moneyText;
        } catch (error) {
          output.lang = 'vi';
          output.value = String(total) + ' VND';
        }
      }

      localeSelect.addEventListener('change', updatePresentation);
      budget.addEventListener('input', updatePresentation);
      months.addEventListener('input', updatePresentation);

      // Reset form diễn ra sau khi sự kiện reset bắt đầu xử lý.
      form.addEventListener('reset', () => {
        setTimeout(updatePresentation, 0);
      });

      updatePresentation();
    </script>
  </body>
</html>
```

### Kết quả đúng về mặt ý nghĩa

Với dữ liệu ban đầu:

```text
Ngân sách mỗi tháng:  5.500.000 VND
Số tháng dự kiến:     3
Tổng ngân sách:       16.500.000 VND

Thời điểm mẫu:
  2027-06-05T09:00:00+07:00
  (tương đương 2027-06-05T02:00:00Z)
```

**Khi đổi select từ `vi-VN` sang `en-US`:**

- Cách viết ngày giờ và tổng tiền có thể thay đổi.
- Mã tiền tệ vẫn là **VND**, không thành USD.
- Giá trị tháng, số tháng và ngày đã chọn trong form không đổi.
- Thời điểm hẹn mẫu không đổi; chỉ văn bản trình bày thay đổi.
- Khung giờ form luôn được ghi rõ **giờ Việt Nam**, không tự chuyển sang giờ của máy khách.

**Khi JavaScript không chạy:**

- Người dùng vẫn thấy giá trị ngày giờ mẫu bằng văn bản HTML.
- Các ô nhập có nhãn, `date`/`number`/`tel` và nút submit hoạt động theo HTML cơ bản.
- `output` thông báo chưa tính trực tiếp; không hiển thị một con số cũ như thể đã được cập nhật.
- Nút Gửi chỉ hoạt động hoàn chỉnh nếu website thực sự có endpoint và xử lý server.

**Khi CSS hoặc font lỗi:**

- Thứ tự tiêu đề, nhóm trường, nhãn và nội dung vẫn có nghĩa.
- Giao diện có thể đơn giản hơn nhưng không đảo thứ tự ngày/tháng trong dữ liệu gửi.
- Giá trị tiền được gắn đơn vị rõ; không chỉ phụ thuộc một ký hiệu ảnh hoặc icon.

### Những giới hạn của ví dụ

- Đường dẫn `/yeu-cau-xem-phong` là endpoint minh họa. Mã HTML không tạo ra máy chủ và không xác nhận được lịch.
- Ngày và khung giờ mẫu chỉ để học; trong sản phẩm, máy chủ phải lấy các ngày còn cho đặt từ lịch thật và kiểm tra lại tại thời điểm gửi.
- Các khoản tiền là **ngân sách người dùng nhập để ước tính**, không phải giá phòng có hiệu lực. Không dùng kết quả trên client làm số tiền giao dịch.
- `Intl` là công cụ **định dạng**, không xác thực hay tự chuyển đổi đơn vị tiền.
- Mẫu này định dạng lịch mẫu theo **múi giờ Việt Nam** dù locale là `en-US`, để người học thấy locale không quyết định múi giờ.
- Nếu ứng dụng thật hỗ trợ nhiều ngôn ngữ, phải dịch các **nhãn, hướng dẫn và thông báo lỗi**, đồng thời đặt `lang` đúng. Chỉ định dạng số/ngày bằng locale mà giữ nguyên toàn bộ chữ tiếng Việt **chưa phải là một bản dịch giao diện đầy đủ**.
- Đoạn mã hiện có vẫn dùng thư viện `Intl` của trình duyệt; khi môi trường thiếu một số tính năng, HTML mặc định vẫn hiện nhưng sản phẩm thật cần kế hoạch hỗ trợ môi trường mục tiêu và kiểm thử thích hợp.

## 16. Khả năng tiếp cận: ngày giờ và số phải có ngữ cảnh, không chỉ dấu phân cách

Người dùng trình đọc màn hình không nên phải đoán `05/06/2027` là ngày/tháng hay tháng/ngày. Người nhìn màn hình từ một vùng khác cũng có thể hiểu nhầm.

### Đặt tên và đơn vị gần giá trị

```html
<p>
  Tiền thuê mỗi tháng:
  <strong>5.500.000 VND</strong>
</p>

<p>
  Giờ xem phòng:
  <time datetime="2027-06-05T09:00:00+07:00">
    09:00 ngày 5 tháng 6 năm 2027, giờ Việt Nam
  </time>
</p>
```

Cách viết tháng bằng chữ và ghi múi giờ giúp giảm mơ hồ trong các thông báo quan trọng. Với dữ liệu có ý nghĩa pháp lý/kinh doanh, không chỉ thể hiện bằng màu hoặc vị trí.

### Nhãn form và hướng dẫn nhập

```html
<label for="ngay-thuc-te">Ngày mong muốn nhận phòng</label>
<p id="thong-tin-ngay">
  Chọn một ngày lịch; chưa phải xác nhận đặt chỗ.
</p>
<input
  id="ngay-thuc-te"
  name="ngay_thuc_te"
  type="date"
  aria-describedby="thong-tin-ngay"
  required
>
```

`label` cho biết ý nghĩa trường; `aria-describedby` tham chiếu lời giải thích bổ sung. Dùng `placeholder` duy nhất cho nhãn rất dễ gây thiếu thông tin khi người dùng bắt đầu nhập.

Nếu nhập số bằng `type="text"` theo locale, hiển thị ví dụ **dấu thập phân và dấu nhóm** ngay cạnh trường. Đừng chỉ nói “Nhập đúng định dạng”; người dùng cần biết phải nhập dạng nào.

### Lỗi cũng phải nói theo ngôn ngữ và ngữ cảnh

```html
<label for="so-thang-loi">Số tháng dự kiến thuê</label>
<input
  id="so-thang-loi"
  name="so_thang"
  type="number"
  min="1"
  max="12"
  step="1"
  aria-invalid="true"
  aria-describedby="loi-so-thang"
>
<p id="loi-so-thang">
  Vui lòng nhập số nguyên từ 1 đến 12 tháng.
</p>
```

`aria-invalid="true"` chỉ nên áp dụng khi có lỗi hiện hành và phải được cập nhật khi người dùng sửa đúng. Đừng hiển thị thông báo lỗi chỉ bằng màu đỏ.

Với ngày hẹn, lời báo “Ngày không hợp lệ” có thể chưa đủ. Hãy nói rõ **phạm vi cho phép**, múi giờ áp dụng hoặc điều kiện lịch còn trống nếu đó là nguyên nhân.

### Dữ liệu từ người dùng và hướng chữ

Trong một danh sách có tên do người dùng cung cấp bằng nhiều hệ chữ, cân nhắc dùng `bdi` hoặc `dir="auto"` phù hợp để không làm đảo ngược dấu câu/mã tham chiếu khi hiển thị. Không loại bỏ tên có dấu hoặc chữ từ phải sang trái chỉ vì mẫu kiểm tra quá hẹp.

## 17. Khi mạng chậm hoặc tài nguyên lỗi, ngôn ngữ và số vẫn phải hiểu được

Một giao diện quốc tế hóa dựa hoàn toàn vào script có thể có tình huống:

1. HTML chỉ chứa ô trống và spinner.
2. Script tải bảng dịch và dữ liệu từ API.
3. Một request lỗi.
4. Trang không hiển thị giá, lịch và nút gửi nào.

Nếu các thông tin này là thiết yếu, thiết kế chưa bền vững.

### Nguyên tắc HTML-first

- Kết xuất **văn bản chính, đơn vị tiền, nhãn trường và hướng dẫn múi giờ** trong HTML ban đầu.
- Nếu JavaScript tăng cường định dạng, giữ văn bản mặc định **đúng nghĩa** khi script lỗi.
- Dùng `form action/method` thật nếu tác vụ có thể gửi theo HTTP thông thường.
- Không ẩn thông tin bắt buộc bằng `hidden` rồi chờ script đổi ngôn ngữ/mở panel.
- Khi locale hoặc múi giờ do người dùng chọn cần tải từ máy chủ, nếu chưa có dữ liệu, hiển thị **ngữ cảnh mặc định được công bố**, không tự đoán.
- Nếu API xác nhận lịch hay giá lỗi, báo “Chưa xác nhận được” và cho đường thử lại/tra cứu, không hiển thị con số cũ như giá áp dụng mới.

### Đừng nhầm lỗi định dạng với lỗi dữ liệu

Một số ví dụ:

| Vấn đề | Trạng thái nên diễn đạt |
| --- | --- |
| Bộ định dạng locale không có trong môi trường | Giữ giá trị văn bản đúng nghĩa từ HTML, có ngày và đơn vị rõ. |
| JavaScript tính dự toán bị lỗi | “Chưa tính được trên trang”; vẫn có đầu vào và đường gửi server nếu tồn tại. |
| API tỷ giá lỗi | “Chưa quy đổi được”; giữ số tiền và đồng tiền gốc. |
| API lịch hẹn lỗi | “Chưa xác nhận được lịch”; không coi đã đặt chỗ. |
| Nội dung dịch tải thất bại | Giữ ngôn ngữ mặc định có nhãn `lang` phù hợp và không hiển thị bản dịch chắp vá gây hiểu nhầm. |
| Người dùng chọn locale khác | Chỉ đổi cách hiển thị theo lựa chọn, không tự đổi ngày hoặc đơn vị tính toán. |
| Dữ liệu ngày sai | Không đoán lại từ chuỗi mơ hồ; yêu cầu người dùng chọn/nhập đúng và báo rõ quy tắc. |

Nếu mạng ngắt sau khi gửi một yêu cầu, phản hồi mất có thể khiến client **không biết** server đã xử lý hay chưa. Không báo thành công hoặc thất bại một cách chắc chắn khi chưa có bằng chứng; backend cần cơ chế tra cứu/chống gửi trùng phù hợp.

## 18. Ma trận kiểm thử quốc tế hóa và nhập liệu

Không chỉ thử một máy tính đang đặt locale tiếng Việt. Hãy kiểm tra **giá trị thực**, **cách hiển thị** và **phản hồi khi lỗi**.

| Ca kiểm thử | Dữ liệu/thao tác | Điều cần xác nhận |
| --- | --- | --- |
| Ngày dễ mơ hồ | `2027-06-05` | Ngày 5 tháng 6 ở mọi nơi, không biến thành 6 tháng 5. |
| Locale đổi | `vi-VN` → `en-US` | Thay cách viết, không thay dữ liệu ngày hoặc số tiền. |
| Bộ chọn ngày gốc | Chọn ngày trên desktop/mobile | `input.value`/FormData mang ngày `YYYY-MM-DD` đúng. |
| Nhập số thập phân | `35.5` trong HTML, giao diện có thể dùng dấu khác | Không nhét dấu phẩy/chấm nhóm sai vào `value`. |
| Số có nhóm | `5.500.000` ở văn bản, `5500000` ở number input | Cùng lượng, không phân tích sai chuỗi trình bày. |
| Giá trị bị bỏ trống | Xóa số tháng/ngân sách | Không mặc định chuỗi rỗng là số 0 một cách gây hiểu nhầm. |
| Giới hạn số tháng | `0`, `13`, `1.5` | Trình duyệt kiểm tra và backend cũng từ chối ngoài 1–12 nguyên. |
| Mã bưu chính | `00123`, `AB12 3CD` theo tình huống | Giữ là chuỗi; không xóa số 0 hoặc cấm chữ vô cớ. |
| Số điện thoại | `+84 ...`, số bắt đầu bằng 0 | Không dùng `number` làm hỏng ý nghĩa. |
| Locale và múi giờ khác | `en-US` + `Asia/Ho_Chi_Minh` | Giờ được ghi rõ là giờ Việt Nam; không tự đổi giờ theo locale. |
| Cùng một instant ở hai vùng | Định dạng với hai `timeZone` | Hiểu rằng thay giờ/đôi khi ngày hiển thị là chuyển vùng nhìn, không đổi instant. |
| Ngày lịch và `Date` | Parse `YYYY-MM-DD` rồi hiển thị ở vùng UTC âm | Không xảy ra lỗi lệch ngày do coi ngày lịch là UTC instant. |
| Giờ mùa hè | Chọn giờ quanh thời điểm đổi giờ ở vùng có DST | Server có quy tắc cho giờ không tồn tại/lặp lại. |
| HTML không có JS | Tắt JavaScript | Ngày, đơn vị, form và hướng dẫn vẫn dùng được. |
| API/định dạng lỗi | Chặn script/API | Không báo giá hoặc lịch đã xác nhận giả. |
| Trình đọc màn hình | Duyệt label, time, mô tả giờ | Có tên trường, đơn vị và múi giờ rõ, không chỉ chuỗi số. |
| Màn hình nhỏ | Chọn ngày/giờ và nhập số trên điện thoại | Bàn phím/bộ chọn phù hợp mà không ép người dùng một kiểu nhập duy nhất. |
| Chữ từ phải sang trái | Tên người chứa chữ RTL | Dấu câu và mã tham chiếu không bị sắp xếp gây nhầm. |

### Quy trình trong DevTools

1. Mở trang HTML thử nghiệm, xác nhận `<html lang>` và `<meta charset="utf-8">`.
2. Trong **Elements**, xem `type`, `value`, `min`, `max`, `step`, `name` và nhãn của từng input.
3. Đổi ngôn ngữ/locale thử nghiệm trong môi trường được phép; chọn cùng một ngày và so sánh **giá trị máy đọc được** với chuỗi trình bày.
4. Trong Console, định dạng cùng một `Date` bằng `Intl.DateTimeFormat` với hai locale nhưng cùng `timeZone`, rồi đổi timeZone giữ locale; ghi nhận hai tác động riêng.
5. Định dạng cùng một số bằng `Intl.NumberFormat('vi-VN')` và `Intl.NumberFormat('en-US')`; không tự dựa vào khoảng trắng thông thường hoặc dấu nhóm của một locale.
6. Tắt JavaScript và tải lại: nhãn, ngày giờ mẫu, form, nút submit và đơn vị phải vẫn hiểu được.
7. Chặn endpoint nếu form/API có backend thử nghiệm; xác nhận không báo lịch hoặc tiền đã được máy chủ xác nhận khi request lỗi.
8. Thử Tab, bộ chọn ngày, nút gửi, zoom/chữ lớn và trình đọc màn hình nếu có; chú ý các chuỗi ngày mơ hồ và đơn vị.
9. Khi có backend, kiểm thử cả request **không qua trình duyệt**, gửi ngày sai, thời gian ngoài phạm vi, mã giả và số lượng ngoài giới hạn; server phải từ chối theo hợp đồng dữ liệu.

## 19. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Lưu chuỗi `05/06/2027` mà không ghi quy ước. | Dễ đảo tháng/ngày. | Lưu ngày có cấu trúc như `2027-06-05`; định dạng khi hiển thị. |
| Coi `lang="vi"` là lệnh tự định dạng ngày hoặc đổi tiền. | Dữ liệu vẫn không được chuyển đổi như mong đợi. | Tách lang, locale, múi giờ và tiền tệ. |
| Dùng locale để suy đoán múi giờ chính xác. | Lịch có thể sai giờ. | Quy định và dùng múi giờ thật, ví dụ `Asia/Ho_Chi_Minh`. |
| Dùng `datetime-local` và cho rằng giá trị chứa UTC. | Lịch hẹn sai thời điểm. | Gắn đúng múi giờ địa điểm khi xử lý server. |
| Dùng chuỗi ngày `YYYY-MM-DD` như một instant UTC khi chỉ cần ngày lịch. | Có thể lệch ngày khi định dạng theo một số vùng. | Giữ mô hình date-only; không đổi thành instant tùy tiện. |
| Ghi `datetime="05/06/2027"` trên `time`. | Không đúng dạng ngày máy đọc được. | Dùng `datetime="2027-06-05"`. |
| Dùng `value="05/06/2027"` cho `input type="date"`. | Không đúng cú pháp giá trị date. | Dùng `value="2027-06-05"`. |
| Dùng `value="1.234,5"` cho `type="number"`. | Giá trị không phải cú pháp số hợp lệ của HTML. | Dùng `value="1234.5"`, hiển thị theo locale ở nơi thích hợp. |
| Tự parse `1,234` mà không có quy tắc locale. | Có thể hiểu sai thập phân hoặc hàng nghìn. | Cần chính sách đầu vào rõ và kiểm tra server. |
| Tưởng `Intl.NumberFormat` tự parse số. | Không có chức năng parse tổng quát đó. | Chỉ dùng Intl để format; xử lý đầu vào riêng. |
| Đổi locale của VND rồi tuyên bố tiền đã thành USD. | Sai đơn vị và có thể sai số tiền. | Giữ mã tiền; đổi tiền cần tỷ giá thật. |
| Dùng số dấu phẩy động không kiểm soát cho mọi phép tính tiền. | Có thể sai số/đơn vị nhỏ nhất. | Dùng số học/kiểu dữ liệu chính xác và quy tắc làm tròn. |
| Dùng `type="number"` cho số điện thoại/mã bưu chính. | Có thể mất số 0 đầu hoặc cấm ký tự có nghĩa. | Dùng `tel`/`text` phù hợp. |
| Bắt tên người chỉ có `[A-Za-z]+`. | Loại bỏ nhiều tên hợp lệ và chữ có dấu. | Kiểm tra theo yêu cầu thật, hỗ trợ Unicode. |
| Ép mọi địa chỉ có cùng cấu trúc mã bưu chính. | Người dùng ở quốc gia khác không điền đúng. | Thiết kế trường địa chỉ theo phạm vi quốc gia phục vụ. |
| Chỉ dùng dấu màu hoặc ký hiệu không giải thích cho đơn vị. | Người dùng khó hiểu mức phí/giờ. | Ghi rõ VND, m², múi giờ và vai trò dữ liệu. |
| Chỉ thay format bằng JS, không có chữ mặc định. | JS lỗi là mất thời điểm và đơn vị. | Đưa thông tin rõ vào HTML ban đầu. |
| Tin `min`/`max` hoặc tổng tiền client. | Request tự tạo vẫn có thể vượt quy tắc. | Server kiểm tra và tính lại. |
| Chỉ thử một locale trên một trình duyệt. | Bỏ sót lỗi ngày đảo và dấu phân cách. | Thử locale, timeZone, thiết bị và phương thức nhập khác nhau. |

## 20. Bài thực hành: sửa biểu mẫu đặt lịch cho người dùng ở nhiều địa phương

### Dữ kiện bài tập

Ứng dụng cho thuê giả định cung cấp thông tin:

- Ngày dự kiến xem phòng: **ngày 5 tháng 6 năm 2027**.
- Giờ mẫu của buổi xem: **09:00 tại Việt Nam**, múi giờ `Asia/Ho_Chi_Minh`, độ lệch `+07:00` ở ngày mẫu.
- Ngân sách dự kiến mỗi tháng: **5.500.000 VND**.
- Thời gian thuê dự kiến: **3 tháng**.
- Tổng ngân sách dự kiến: **5.500.000 × 3 = 16.500.000 VND**.
- Người dùng có thể chọn cách hiển thị số/ngày kiểu `vi-VN` hoặc `en-US`, nhưng **đồng tiền vẫn là VND và giờ hẹn vẫn là giờ Việt Nam**.
- Số điện thoại có thể bắt đầu bằng `0` hoặc có mã quốc gia `+84`.
- Mã bưu chính là **chuỗi**; có thể chứa số 0 đầu, và khi hỗ trợ nhiều quốc gia có thể gồm chữ cái.
- Khi không có JavaScript, dữ liệu quan trọng và đường gửi form phải vẫn sẵn có.
- Đường dẫn xử lý form `/yeu-cau-xem-phong` chỉ để minh họa; backend thật phải kiểm tra ngày giờ, quyền, trạng thái lịch và các giá trị.

### Mã ban đầu có vấn đề

```html
<html lang="vi">
  <body>
    <h1>Đặt lịch xem phòng</h1>

    <p>Ngày xem: <time datetime="05/06/2027">05/06/2027</time></p>

    <form>
      <label for="ngay">Ngày dự kiến</label>
      <input id="ngay" name="ngay" type="date" value="05/06/2027">

      <label for="gio">Giờ</label>
      <input id="gio" name="gio" type="datetime-local"
             value="2027-06-05T09:00">

      <label for="gia">Ngân sách mỗi tháng (VND)</label>
      <input id="gia" name="gia" type="number" value="5.500.000">

      <label for="thang">Số tháng</label>
      <input id="thang" name="thang" type="text" value="3">

      <label for="dien-thoai">Số điện thoại</label>
      <input id="dien-thoai" name="dien_thoai" type="number">

      <label for="ma-buu-chinh">Mã bưu chính</label>
      <input id="ma-buu-chinh" name="ma_buu_chinh" type="number">

      <button type="button" onclick="guiBangJavaScript()">Gửi</button>
    </form>
  </body>
</html>
```

### Yêu cầu

1. Nêu ít nhất **sáu lỗi hoặc điểm mơ hồ** về ngày, múi giờ, số, định danh và cách gửi.
2. Sửa `time datetime` và `input type="date" value` để ngày máy đọc được là `2027-06-05`.
3. Ghi rõ giờ mẫu là **giờ Việt Nam**; giải thích vì sao `datetime-local` không tự lưu múi giờ.
4. Sửa giá trị số thành `5500000` trong `type="number"` và tháng thành `type="number" min="1" max="12" step="1"`.
5. Sửa số điện thoại thành `type="tel"`, mã bưu chính thành `type="text"`.
6. Tạo một form có `action="/yeu-cau-xem-phong" method="post"` và nút `type="submit"`; không phụ thuộc hàm JS chưa tồn tại.
7. Thử định dạng **cùng giá trị** bằng `Intl.NumberFormat('vi-VN')` và `Intl.NumberFormat('en-US')`, giữ `currency: 'VND'`.
8. Nêu những gì backend phải kiểm tra và những thông tin cần giữ nguyên nếu chỉ đổi locale hiển thị.

### Đáp án gợi ý: HTML đã sửa

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Yêu cầu xem phòng — Ngày giờ và ngân sách</title>
  </head>
  <body>
    <main>
      <h1>Yêu cầu xem phòng</h1>

      <p>
        Thời điểm mẫu:
        <time datetime="2027-06-05T09:00:00+07:00">
          09:00 ngày 5 tháng 6 năm 2027, giờ Việt Nam
        </time>.
      </p>

      <p>
        Ngân sách mẫu: 5.500.000 VND/tháng, dự kiến 3 tháng.
        Tổng dự kiến: 16.500.000 VND, chưa tính tiền cọc và phí khác.
      </p>

      <form action="/yeu-cau-xem-phong" method="post">
        <p>
          <label for="ngay">Ngày dự kiến xem phòng</label>
          <input
            id="ngay"
            name="ngay"
            type="date"
            value="2027-06-05"
            required
          >
        </p>

        <p>
          <label for="gio">
            Giờ mong muốn (giờ Việt Nam)
          </label>
          <input
            id="gio"
            name="gio"
            type="time"
            value="09:00"
            required
          >
        </p>

        <p>
          <label for="gia">
            Ngân sách mỗi tháng (VND)
          </label>
          <input
            id="gia"
            name="gia"
            type="number"
            min="0"
            step="100000"
            value="5500000"
            required
          >
        </p>

        <p>
          <label for="thang">Số tháng dự kiến</label>
          <input
            id="thang"
            name="thang"
            type="number"
            min="1"
            max="12"
            step="1"
            value="3"
            required
          >
        </p>

        <p>
          <label for="dien-thoai">Số điện thoại</label>
          <input
            id="dien-thoai"
            name="dien_thoai"
            type="tel"
            autocomplete="tel"
          >
        </p>

        <p>
          <label for="ma-buu-chinh">Mã bưu chính</label>
          <input
            id="ma-buu-chinh"
            name="ma_buu_chinh"
            type="text"
            autocomplete="postal-code"
          >
        </p>

        <button type="submit">Gửi yêu cầu tư vấn</button>
      </form>
    </main>
  </body>
</html>
```

### Đáp án gợi ý: định dạng số/ngày

```js
const money = 5500000;
const instant = new Date('2027-06-05T09:00:00+07:00');

for (const locale of ['vi-VN', 'en-US']) {
  const amount = new Intl.NumberFormat(locale, {
    style: 'currency',
    currency: 'VND',
    maximumFractionDigits: 0
  }).format(money);

  const dateAndTime = new Intl.DateTimeFormat(locale, {
    dateStyle: 'long',
    timeStyle: 'short',
    timeZone: 'Asia/Ho_Chi_Minh'
  }).format(instant);

  console.log(locale, amount, dateAndTime);
}
```

Dù format thay đổi, `money` vẫn là **5.500.000 VND**, `instant` vẫn là thời điểm `2027-06-05T02:00:00Z`, và form vẫn diễn đạt ngày–giờ mong muốn theo **giờ Việt Nam**.

### Giải thích lỗi trong mã cũ

- `datetime="05/06/2027"` không phải dạng ngày chuẩn cho `time` và dễ mơ hồ.
- `type="date" value="05/06/2027"` dùng sai định dạng giá trị.
- `datetime-local` chứa ngày–giờ nhưng **không mang múi giờ**; nhãn “Giờ” quá mơ hồ.
- `type="number" value="5.500.000"` không hợp lệ vì dấu phân nhóm.
- Số tháng là số lượng nhưng dùng `text`, thiếu `min/max/step`.
- Số điện thoại dùng `number`, có thể làm mất số 0 đầu hoặc dấu `+`.
- Mã bưu chính dùng `number` dù bản chất là chuỗi.
- Form không có `action`/`method` phù hợp và nút `type="button"` chỉ gọi JS, nên không có đường gửi khi script tắt.
- Chưa ghi rõ các con số là **ước tính**, thiếu ngữ cảnh giờ địa phương và chưa nêu server xác minh lịch.

### Tự kiểm chứng

1. Mở tài liệu đã sửa trên trình duyệt; kiểm tra ngày hiển thị có thể thay theo thiết bị nhưng `input.value` vẫn là `2027-06-05`.
2. Dùng DevTools kiểm tra thuộc tính `value="5500000"` và `value="3"`, không có dấu nhóm của văn bản hiển thị.
3. Dùng JS mẫu đổi hai locale, xác nhận tiền không bị đổi sang USD.
4. Thử số điện thoại bắt đầu bằng `0` hoặc `+84`; không ép thành số học.
5. Thử mã bưu chính `00123` và mã có chữ theo chính sách; ký tự không bị xóa chỉ vì có chữ số.
6. Tắt JavaScript rồi tải lại: biểu mẫu vẫn có nút gửi đúng ngữ nghĩa; chỉ thành công nếu endpoint thật tồn tại.
7. Dùng bàn phím tới `date`, `time`, số tháng, mã bưu chính và nút gửi; thử với trình đọc màn hình nếu có.
8. Gửi request sai phạm vi bằng môi trường thử nghiệm được phép: backend phải kiểm tra lại chứ không tin HTML.
9. Xác nhận nội dung cảnh báo giờ Việt Nam đủ rõ khi thiết bị đặt ngôn ngữ `en-US` hoặc múi giờ khác.
10. Thử mất mạng lúc gửi: không tuyên bố yêu cầu đã thành công hoặc chắc chắn thất bại nếu server chưa xác nhận kết quả.

## Ghi nhớ

- **Ngữ nghĩa của dữ liệu phải độc lập với cách trình bày.** Ngày lịch, thời điểm, số lượng, tiền tệ và mã định danh là những kiểu thông tin khác nhau.
- `lang` mô tả ngôn ngữ nội dung; **locale** điều khiển quy ước định dạng; **timeZone** xác định cách nhìn thời điểm; **currency** và đơn vị đo nói giá trị đang thuộc hệ nào. Không thay thế lẫn nhau.
- `<time datetime="2027-06-05">`, `input type="date" value="2027-06-05"` và `input type="number" value="1234.5"` dùng giá trị có cú pháp rõ, không nhập chuỗi đã định dạng theo địa phương vào thuộc tính máy đọc.
- `datetime-local` không tự mang múi giờ; khi đặt lịch phải ghi rõ giờ của **địa điểm hay người dùng**, và máy chủ phải gắn/kiểm tra múi giờ thật.
- `Intl.DateTimeFormat` và `Intl.NumberFormat` giúp **định dạng**; chúng không tự parse mọi chuỗi, không đổi tỷ giá và không chứng minh dữ liệu đã hợp lệ.
- Số điện thoại, mã bưu chính, OTP và mã phòng là **chuỗi định danh**, có thể chứa số 0 đầu hoặc chữ; đừng dùng `type="number"` chỉ vì muốn bàn phím số.
- Cung cấp nhãn, hướng dẫn, đơn vị, múi giờ và thông báo lỗi bằng văn bản rõ. Tránh ép tên, địa chỉ và định dạng số theo một quy tắc quốc gia nếu sản phẩm phục vụ nhiều địa phương.
- Giữ HTML cơ bản và đường gửi form khi script lỗi; **máy chủ kiểm tra lại toàn bộ ngày, số, quyền, giá và tình trạng lịch** trước khi xác nhận.
