# Đảm bảo phía máy chủ xử lý và kiểm tra lại mọi dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao kiểm tra biểu mẫu bằng HTML và JavaScript **không thể thay thế việc kiểm tra ở máy chủ**.
- Phân biệt ba nhiệm vụ riêng: **đọc dữ liệu**, **xác thực dữ liệu** (*validation*) và **kiểm tra quyền thực hiện hành động** (*authorization*).
- Dùng `form`, `action`, `method`, `name` và các ràng buộc HTML để tạo biểu mẫu có thể gửi mà không cần JavaScript.
- Xác định dữ liệu nào thực sự được gửi, bao gồm cả giá trị `hidden`, lựa chọn `select`, ô `checkbox` và những trường có thể bị sửa ngoài trình duyệt.
- Thiết kế quy trình máy chủ xử lý yêu cầu: giới hạn đầu vào, kiểm tra dữ liệu, tra cứu thông tin đáng tin cậy, kiểm tra quyền và lưu kết quả an toàn.
- Trả lỗi kiểm tra dưới dạng thông báo rõ ràng, gắn với từng trường để người dùng bàn phím hoặc trình đọc màn hình sửa được.
- Giải thích vai trò của HTTPS, chống CSRF, chống XSS, truy vấn tham số hóa và các kiểm soát chống gửi trùng.
- Kiểm thử các tình huống dữ liệu không hợp lệ, người dùng thay đổi request, mạng chậm, JavaScript bị tắt và trạng thái dữ liệu thay đổi trong lúc gửi.

## 1. Nguyên tắc cốt lõi: máy chủ không được tin dữ liệu gửi lên

Biểu mẫu HTML giúp người dùng nhập thông tin; trình duyệt có thể kiểm tra nhanh nhiều điều kiện trước khi gửi. Nhưng **người dùng hoặc phần mềm khác có thể gửi yêu cầu HTTP trực tiếp tới máy chủ mà không thông qua biểu mẫu**. Ngay cả khi họ mở trang bằng trình duyệt, họ vẫn có thể sửa giá trị trong DevTools hoặc thay đổi request trước khi gửi.

Ví dụ một trang đăng ký xem phòng có ô chọn số người đến xem:

```html
<label for="so-nguoi">Số người đến xem</label>
<input
  id="so-nguoi"
  name="so_nguoi"
  type="number"
  min="1"
  max="5"
  step="1"
  required
>
```

Trong giao diện bình thường, trình duyệt có thể báo lỗi khi người dùng nhập `0`, `6` hoặc bỏ trống. Tuy nhiên, máy chủ vẫn có thể nhận các request như:

```text
so_nguoi=0
so_nguoi=999999
so_nguoi=khong-phai-so
so_nguoi=
```

Điều kiện HTML `min="1" max="5"` giúp người dùng nhập đúng, **nhưng không thiết lập một giới hạn bảo mật tại máy chủ**. Nếu máy chủ dùng ngay giá trị người dùng gửi mà không kiểm tra, quy tắc số người tối đa có thể bị vượt qua.

Một cách nhớ:

> **Trình duyệt kiểm tra để hỗ trợ người dùng; máy chủ kiểm tra để quyết định có chấp nhận dữ liệu và thực hiện hành động hay không.**

### Luồng dữ liệu và ranh giới tin cậy

```text
Người dùng
   │
   ▼
<form> trong trình duyệt
   │  HTML constraints / JavaScript: phản hồi sớm
   │
   ▼
HTTP request (có thể bị sửa, gửi lại hoặc tự tạo)
   │
   ╔════════ RANH GIỚI TIN CẬY ════════╗
   ▼                                   ║
Máy chủ: đọc và giới hạn request       ║
   │                                   ║
   ├─ Xác thực phiên / kiểm tra quyền  ║
   ├─ Kiểm tra tất cả đầu vào          ║
   ├─ Tra cứu dữ liệu nguồn đáng tin   ║
   ├─ Kiểm tra quy tắc nghiệp vụ       ║
   ├─ Lưu trong giao dịch phù hợp      ║
   └─ Trả kết quả hoặc lỗi rõ ràng     ║
                                       ║
   ╚═══════════════════════════════════╝
```

Giá thuê, trạng thái còn phòng, chủ sở hữu, quyền chỉnh sửa hay lịch hẹn còn trống phải được xác định từ **dữ liệu đáng tin cậy ở phía máy chủ**, không dựa vào lời khai của một trường `input`.

## 2. HTML kiểm tra được gì, và giới hạn ở đâu?

HTML có hệ thống **constraint validation** gốc. Những thuộc tính thường dùng:

| Thuộc tính / kiểu đầu vào | Hỗ trợ ở trình duyệt | Máy chủ vẫn phải làm gì? |
| --- | --- | --- |
| `required` | Yêu cầu trường có giá trị theo quy tắc của loại control. | Kiểm tra trường có mặt và giá trị có ý nghĩa. |
| `type="email"` | Kiểm tra cú pháp email ở mức biểu mẫu. | Kiểm tra giới hạn độ dài, cú pháp phù hợp với hệ thống và xác minh email khi cần. |
| `type="number"`, `min`, `max`, `step` | Kiểm tra đầu vào số và giới hạn đã khai báo. | Phân tích số đúng kiểu; từ chối ngoài phạm vi, không phải số hoặc giá trị không cho phép. |
| `minlength`, `maxlength` | Giới hạn độ dài cho các loại trường văn bản áp dụng. | Kiểm tra giới hạn ở máy chủ; xử lý Unicode, byte và quy tắc lưu trữ. |
| `pattern` | Kiểm tra một biểu thức mẫu với trường văn bản thích hợp. | Kiểm tra lại mẫu và ý nghĩa dữ liệu, không tin giá trị đã qua browser. |
| `type="date"`, `min`, `max` | Có thể hỗ trợ chọn ngày và giới hạn ngày. | Kiểm tra định dạng, ngày thực, múi giờ, ngày cho phép và lịch hiện tại. |
| `select` với các `option` | Gợi ý một danh sách lựa chọn trong UI. | Từ chối giá trị không thuộc danh sách hợp lệ ở thời điểm xử lý. |

Trình duyệt có thể hiện thông báo lỗi trước khi gửi, nhưng có những cách bỏ qua bước này:

- Request được tạo bằng công cụ HTTP, script hoặc ứng dụng khác.
- Người dùng sửa thuộc tính HTML bằng DevTools.
- Form khai báo `novalidate` hoặc nút gửi khai báo `formnovalidate`.
- JavaScript gửi dữ liệu riêng qua `fetch()`, bỏ qua một số bước kiểm tra biểu mẫu gốc nếu tác giả không tự thực hiện.
- Một request hợp lệ lúc hiển thị form trở nên không hợp lệ lúc máy chủ nhận vì trạng thái nghiệp vụ đã thay đổi.

Ví dụ `novalidate`:

```html
<!-- Chỉ dùng khi có lý do rõ ràng; không làm máy chủ miễn kiểm tra -->
<form action="/yeu-cau-xem-phong" method="post" novalidate>
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Gửi</button>
</form>
```

`novalidate` tắt bước constraint validation tự động của trình duyệt khi gửi form; nó **không** mang bất kỳ ý nghĩa “đã được xác thực” nào ở máy chủ. Một số ứng dụng dùng thuộc tính này để tự hiển thị thông báo lỗi tùy biến, nhưng phải triển khai đầy đủ và dễ tiếp cận.

### HTML không thể quyết định điều gì?

Một biểu mẫu cho phép chọn “Phòng 101” không thể tự xác nhận rằng:

- Phòng 101 còn được phép đặt lịch.
- Người gửi có quyền đăng ký hoặc chỉnh sửa dữ liệu phòng.
- Giá trên màn hình vẫn là giá đang áp dụng tại lúc xử lý.
- Ngày ấn định chưa hết chỗ.
- Một email thực sự thuộc về người gửi.
- Yêu cầu không bị gửi hai lần.

Các vấn đề này cần logic và dữ liệu ở phía máy chủ. Dù JavaScript có gọi API kiểm tra trước khi người dùng nhấn Gửi, máy chủ phải kiểm tra lại **ngay khi nhận thao tác chính thức**.

## 3. Các thuộc tính form quyết định dữ liệu đi đâu

Xét một biểu mẫu gửi yêu cầu xem phòng:

```html
<form action="/yeu-cau-xem-phong" method="post">
  <label for="ho-ten">Họ và tên</label>
  <input id="ho-ten" name="ho_ten" type="text" required>

  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <button type="submit">Gửi yêu cầu</button>
</form>
```

Ở đây:

- `form` gom các điều khiển cần gửi.
- `action` là URL nơi trình duyệt gửi yêu cầu.
- `method="post"` chọn phương thức HTTP POST.
- `name` là **tên trường trong dữ liệu gửi đi**.
- `id` giúp liên kết `label for` với điều khiển và hỗ trợ DOM/CSS; **`id` không tự thay cho `name`**.
- `button type="submit"` kích hoạt quy trình gửi form.

Đặt `id="ho-ten"` nhưng quên `name="ho_ten"` thường khiến trường này **không xuất hiện dưới tên mong đợi trong dữ liệu gửi**.

### `GET` hay `POST`?

| Trường hợp | Phương thức thường phù hợp | Lý do |
| --- | --- | --- |
| Tìm phòng theo khu vực hoặc giá | `GET` | Kết quả truy vấn có thể chia sẻ/bookmark; tham số thường nằm trên URL. |
| Gửi yêu cầu xem phòng | `POST` | Tạo một yêu cầu mới hoặc thay đổi trạng thái phía máy chủ. |
| Gửi biểu mẫu liên hệ | `POST` | Gửi nội dung người dùng nhập đến dịch vụ xử lý. |
| Hiển thị trang kết quả không thay đổi dữ liệu | `GET` | Hành động đọc dữ liệu, phù hợp điều hướng qua URL. |

Ví dụ tìm kiếm:

```html
<form action="/tim-phong" method="get">
  <label for="khu-vuc">Khu vực</label>
  <select id="khu-vuc" name="khu_vuc">
    <option value="quan-3">Quận 3</option>
    <option value="quan-7">Quận 7</option>
  </select>
  <button type="submit">Tìm phòng</button>
</form>
```

Khi gửi, URL có thể dạng:

```text
/tim-phong?khu_vuc=quan-3
```

**Không dùng GET cho mật khẩu, mã xác thực, thông tin nhạy cảm hoặc thao tác làm thay đổi dữ liệu**. Query nằm trong URL và có thể xuất hiện trong lịch sử, nhật ký máy chủ, liên kết được sao chép và nhiều ngữ cảnh khác.

Với POST mặc định từ form thông thường, trình duyệt gửi dữ liệu theo kiểu `application/x-www-form-urlencoded` nếu không đặt `enctype` khác. POST **không tự mã hóa hoặc bảo mật dữ liệu**: cần HTTPS, quy tắc bảo vệ phiên và xử lý an toàn ở máy chủ. Dữ liệu POST cũng có thể bị ghi vào log nếu hệ thống cấu hình thiếu an toàn.

### Dữ liệu chỉ được gửi khi control đủ điều kiện

Các điều khiển thành công (*successful controls*) với `name` mới đóng góp giá trị vào dữ liệu biểu mẫu theo quy tắc HTML:

```html
<form action="/vi-du" method="post">
  <input name="ma_phong" type="hidden" value="P101">
  <input id="ten" name="ten" value="Minh">
  <input id="ghi-chu" value="Không có name nên không được gửi dưới tên trường">

  <label>
    <input type="checkbox" name="dong_y" value="co">
    Tôi đã đọc thông tin
  </label>

  <input name="disabled_field" value="Không được gửi" disabled>
  <input name="readonly_field" value="Có thể được gửi" readonly>
  <button type="submit">Gửi</button>
</form>
```

Cần hiểu:

1. Giá trị `hidden` **vẫn được gửi**, nhưng người dùng có thể sửa nó; đây không phải vùng lưu bí mật.
2. `disabled` thường **không được đưa vào form data**. Nếu máy chủ cần giá trị đó, phải suy ra từ trạng thái đáng tin cậy hoặc thiết kế khác, không coi việc vắng mặt là bằng chứng về dữ liệu.
3. `readonly` trên những loại `input` hỗ trợ có thể vẫn được gửi, nhưng **không phải chống sửa dữ liệu**.
4. `checkbox` chưa được chọn thường **không có cặp tên–giá trị** trong dữ liệu gửi; máy chủ phải quyết định ý nghĩa của việc thiếu trường.
5. Các trường cùng `name` có thể tạo **nhiều giá trị**. Máy chủ phải biết trường nào cho phép danh sách và trường nào chỉ cho phép một giá trị.
6. Nút gửi có thể có thuộc tính `formaction` và `formmethod` để thay hành vi trên chính nút; máy chủ phải kiểm tra mọi endpoint thực sự nhận request.

## 4. Ví dụ đầy đủ: biểu mẫu đăng ký xem phòng có thể dùng không cần JavaScript

Giả sử một website cho phép người dùng đề nghị lịch xem phòng. Các giá trị là minh họa; phía máy chủ mới quyết định phòng và khung giờ có thực sự còn khả dụng.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký xem phòng 101</title>
  </head>
  <body>
    <main>
      <h1>Đăng ký xem phòng 101</h1>
      <p>
        Điền thông tin liên hệ và thời gian mong muốn.
        Chúng tôi sẽ xác nhận lại lịch thực tế.
      </p>

      <form action="/yeu-cau-xem-phong" method="post">
        <!-- Giá trị token phải được máy chủ tạo riêng khi render trang -->
        <input
          type="hidden"
          name="_csrf"
          value="TOKEN_CAN_DUOC_MAY_CHU_THAY_THE"
        >

        <!-- Mã phòng là tham chiếu, không phải bằng chứng quyền hay giá -->
        <input type="hidden" name="phong_id" value="P101">

        <div>
          <label for="ho-ten">Họ và tên (bắt buộc)</label>
          <input
            id="ho-ten"
            name="ho_ten"
            type="text"
            autocomplete="name"
            maxlength="100"
            required
          >
        </div>

        <div>
          <label for="email">Email liên hệ (bắt buộc)</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            maxlength="254"
            required
          >
        </div>

        <fieldset>
          <legend>Thời gian mong muốn</legend>

          <div>
            <label for="ngay-xem">Ngày xem phòng (bắt buộc)</label>
            <input
              id="ngay-xem"
              name="ngay_xem"
              type="date"
              required
            >
          </div>

          <div>
            <label for="khung-gio">Khung giờ (bắt buộc)</label>
            <select id="khung-gio" name="khung_gio" required>
              <option value="">Chọn khung giờ</option>
              <option value="sang">Buổi sáng</option>
              <option value="chieu">Buổi chiều</option>
            </select>
          </div>
        </fieldset>

        <div>
          <label for="ghi-chu">Ghi chú (không bắt buộc)</label>
          <textarea
            id="ghi-chu"
            name="ghi_chu"
            maxlength="500"
            rows="4"
          ></textarea>
        </div>

        <button type="submit">Gửi yêu cầu xem phòng</button>
      </form>
    </main>
  </body>
</html>
```

Đây là **mẫu HTML**. Dòng `TOKEN_CAN_DUOC_MAY_CHU_THAY_THE` chỉ là chỗ giữ chỗ để giải thích; một website thật **phải thay bằng CSRF token hợp lệ do máy chủ tạo và kiểm tra**, không đưa nguyên chuỗi ví dụ vào môi trường thật. Nếu mô hình xác thực hoặc bảo vệ yêu cầu của hệ thống khác đi, phương án chống CSRF cũng phải được thiết kế tương ứng.

Đoạn form không cần JavaScript để gửi: người dùng có thể Tab qua các trường, nhấn Gửi, và trình duyệt thực hiện HTTP POST. Hệ thống chỉ hoàn chỉnh khi endpoint `/yeu-cau-xem-phong` thật sự tồn tại và thực hiện kiểm tra ở máy chủ.

### Hai lớp kiểm tra trong ví dụ

| Trường | Kiểm tra phía trình duyệt | Máy chủ phải kiểm tra lại |
| --- | --- | --- |
| `ho_ten` | `required`, tối đa 100 ký tự | Giá trị chuỗi duy nhất, không chỉ toàn khoảng trắng, giới hạn phù hợp, không lưu nội dung ngoài ý muốn. |
| `email` | `type="email"`, `required`, `maxlength` | Định dạng và giới hạn của hệ thống; có thể cần bước xác minh quyền sử dụng email. |
| `ngay_xem` | `type="date"` và `required` | Đúng ngày lịch, không ở quá khứ theo múi giờ quy định, thuộc khoảng ngày được phép. |
| `khung_gio` | Chọn “sáng” hoặc “chiều” trong UI | Chỉ chấp nhận giá trị được máy chủ cho phép, đồng thời còn lịch trống. |
| `ghi_chu` | Giới hạn tối đa 500 ký tự | Giới hạn độ dài/byte, loại dữ liệu đúng và xử lý an toàn khi lưu/hiển thị. |
| `phong_id` | Trường `hidden`, không có giao diện sửa thông thường | Phòng tồn tại, được phép đặt lịch, trạng thái hiện tại hợp lệ; **không tin mã do form gửi là hợp lệ**. |
| `_csrf` | Giá trị do máy chủ chèn vào form | Kiểm tra token và ngữ cảnh phiên theo thiết kế chống CSRF. |

Đừng đặt “giá thuê được khách chấp nhận” vào `hidden` rồi để máy chủ tính tiền từ nó. Nếu có nghiệp vụ liên quan đến thanh toán, máy chủ phải lấy giá và điều kiện hiện hành từ dữ liệu đáng tin, áp dụng quy tắc tính toán của chính hệ thống và giải thích rõ cho người dùng.

## 5. Quy trình phía máy chủ: đọc, kiểm tra, quyết định, lưu

Một endpoint không chỉ cần vài biểu thức điều kiện `if`. Nó phải xử lý trọn vẹn vòng đời của request.

```text
POST /yeu-cau-xem-phong
    │
    ├─ 1. Kiểm soát kết nối, phương thức, Content-Type, kích thước
    │
    ├─ 2. Phân tích dữ liệu đầu vào có giới hạn
    │
    ├─ 3. Kiểm tra phiên, CSRF, quyền truy cập cần thiết
    │
    ├─ 4. Kiểm tra kiểu dữ liệu, độ dài, cấu trúc, danh sách cho phép
    │
    ├─ 5. Tra cứu phòng và quy tắc nghiệp vụ từ máy chủ
    │
    ├─ 6. Kiểm tra khả dụng / chống gửi trùng trong giao dịch phù hợp
    │
    ├─ 7. Lưu an toàn; ghi nhật ký có kiểm soát
    │
    └─ 8. Trả lỗi rõ ràng hoặc chuyển tới trang xác nhận
```

### Bước 1. Giới hạn request trước khi xử lý sâu

Máy chủ nên chấp nhận đúng phương thức và định dạng mà endpoint thiết kế để xử lý; ví dụ biểu mẫu trên thường gửi POST với `Content-Type: application/x-www-form-urlencoded`. Nếu một API riêng hỗ trợ JSON, đó là một đường xử lý khác hoặc một định dạng được cho phép rõ ràng.

Ngoài ra, cần giới hạn:

- Kích thước toàn bộ request body.
- Số trường và số phần tử trong các trường nhiều giá trị.
- Độ dài tối đa của chuỗi/byte được chấp nhận.
- Độ sâu cấu trúc đầu vào nếu bộ phân tích hỗ trợ các cấu trúc lồng nhau.
- Thời gian và tài nguyên được phép sử dụng để đọc request.

Ví dụ `ghi_chu` tối đa 500 ký tự trong HTML **không ngăn một client tự gửi một chuỗi dài hàng triệu ký tự**. Nên giới hạn request body ngay ở tầng web server/middleware và tiếp tục kiểm tra từng trường.

Khi dữ liệu quá lớn hoặc định dạng không được hỗ trợ, hệ thống có thể phản hồi mã HTTP thích hợp như `413 Content Too Large` hoặc `415 Unsupported Media Type`. Không nên dồn mọi lỗi về một thông báo “Có lỗi” không giúp người dùng hiểu.

### Bước 2. Không giả định mọi giá trị là chuỗi đơn

Với biểu mẫu thông thường, tên trường có thể bị lặp:

```text
phong_id=P101&phong_id=P999
```

Tùy framework/bộ phân tích, `phong_id` có thể được biểu diễn thành một chuỗi, mảng, hoặc chỉ lấy giá trị đầu/cuối. Nếu hệ thống mong đợi **một mã phòng**, hãy kiểm tra chính xác số lượng giá trị rồi từ chối trường hợp không hợp lệ. Không để những thành phần khác nhau của hệ thống chọn giá trị đầu/cuối theo cách khác nhau.

Với `checkbox` hoặc `select multiple` được thiết kế cho nhiều giá trị, máy chủ nên định nghĩa rõ dạng danh sách, số lượng tối đa và tập giá trị được chấp nhận.

### Bước 3. Chuẩn hóa vừa đủ, không “sửa hộ” dữ liệu sai

Một số trường văn bản như họ tên có thể được cắt khoảng trắng thừa ở đầu/cuối trước khi kiểm tra:

```js
// Minh họa xử lý một giá trị đã được xác nhận là chuỗi
function chuanHoaHoTen(value) {
  return value.trim();
}
```

Nhưng chuẩn hóa không có nghĩa tự ý đổi dữ liệu:

- Không loại bỏ dấu tiếng Việt trong tên người vì “dễ kiểm tra”.
- Không âm thầm biến ngày không hợp lệ thành ngày hôm nay.
- Không ép `so_nguoi=-10` thành `1` rồi coi như yêu cầu hợp lệ.
- Không thay mã phòng lạ bằng một mã phòng mặc định.

Quy tắc chuyển đổi kiểu, làm tròn, cắt khoảng trắng và chuẩn hóa Unicode phải được thiết kế theo ý nghĩa từng trường. Với số tiền, tránh dùng số dấu phẩy động để tính toán tùy tiện; nên có cách biểu diễn số nguyên theo đơn vị nhỏ nhất hoặc kiểu số thập phân phù hợp ở phía máy chủ.

### Bước 4. Kiểm tra cú pháp và ràng buộc trường

Ví dụ giá trị `ngay_xem` phải:

1. Là một chuỗi duy nhất.
2. Có định dạng ngày được hệ thống chấp nhận, chẳng hạn `YYYY-MM-DD`.
3. Biểu diễn **ngày lịch có thật**, không phải `2026-02-30`.
4. Nằm trong phạm vi lịch hệ thống cho phép.

Mã minh họa **chỉ để xác minh ngày ISO ở lớp dữ liệu**, không triển khai toàn bộ nghiệp vụ:

```js
function laNgayISOHopLe(value) {
  if (typeof value !== 'string') return false;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;

  const ngay = new Date(value + 'T00:00:00.000Z');
  return Number.isFinite(ngay.getTime()) &&
    ngay.toISOString().slice(0, 10) === value;
}

console.log(laNgayISOHopLe('2026-12-20')); // true
console.log(laNgayISOHopLe('2026-02-30')); // false
console.log(laNgayISOHopLe('20/12/2026')); // false
```

Lưu ý: mã trên chỉ kiểm tra định dạng và ngày lịch theo UTC, **không** quyết định ngày đó có còn đặt được hay không. Khi tính “hôm nay”, hạn chót hoặc lịch hẹn, máy chủ phải dùng **múi giờ kinh doanh phù hợp** (ví dụ `Asia/Ho_Chi_Minh` nếu dịch vụ hoạt động theo giờ Việt Nam), thay vì lấy ngày UTC rồi mặc nhiên xem đó là ngày của người dùng.

Với `khung_gio`, máy chủ nên kiểm tra tập giá trị cho phép, ví dụ `sang` và `chieu`. Request `khung_gio=dem` không hợp lệ dù người dùng đã thay HTML của `select` để bổ sung một `option` mới.

### Bước 5. Kiểm tra quyền và quy tắc nghiệp vụ

**Validation** và **authorization** không phải một:

- **Validation:** dữ liệu có đúng dạng và đáp ứng quy tắc không? Ví dụ “P101” là mã phòng có dạng hợp lệ.
- **Authorization:** người dùng có được phép xem, sửa hoặc tác động lên đối tượng này không? Ví dụ chủ nhà A có được sửa tin phòng do chủ nhà B quản lý hay không?

Ngay cả khi `phong_id=P101` đúng định dạng, máy chủ vẫn phải:

1. Tra cứu phòng P101 từ dữ liệu thật.
2. Xác định phòng đang ở trạng thái có thể nhận yêu cầu xem.
3. Xác định người gửi/phiên được phép thực hiện thao tác theo chính sách.
4. Kiểm tra ngày và khung giờ còn khả dụng.
5. Không dùng giá, chủ sở hữu hoặc trạng thái do trình duyệt tự khai báo thay cho dữ liệu này.

Ví dụ lỗi:

```html
<!-- Mã này không chứng minh người gửi được quyền sửa phòng P101 -->
<input type="hidden" name="phong_id" value="P101">
<input type="hidden" name="owner_id" value="chu-nha-A">
<input type="hidden" name="gia_thue" value="5000000">
```

Không nên dựa vào `owner_id` và `gia_thue` ẩn để quyết định quyền sửa hay tiền phải thu. Máy chủ lấy chủ sở hữu và giá áp dụng từ dữ liệu do hệ thống kiểm soát, sau khi xác định danh tính người gửi và quyền truy cập.

### Bước 6. Kiểm tra lần cuối ngay trước khi lưu

Giả sử lúc 09:00, giao diện hiển thị khung giờ sáng còn trống. Lúc 09:01, người khác vừa đăng ký khung giờ đó. Lúc 09:02, form cũ mới được gửi.

Nếu máy chủ chỉ tin kết quả kiểm tra trước đó, hai người có thể cùng nhận một suất hẹn. Hệ thống cần **kiểm tra trạng thái hiện hành và thực hiện lưu trong cơ chế nhất quán phù hợp**, chẳng hạn giao dịch cơ sở dữ liệu, ràng buộc duy nhất hoặc thao tác cập nhật có điều kiện.

```text
Người A mở form → thấy còn chỗ
Người B mở form → thấy còn chỗ
Người A gửi → máy chủ xác nhận và giữ chỗ
Người B gửi → máy chủ phải kiểm tra lại
              └─ Nếu hết chỗ: trả lỗi hoặc gợi ý giờ khác
```

Đây là vấn đề **đồng thời và tính toàn vẹn dữ liệu**, không thể giải quyết chỉ bằng `required`, `min` hoặc JavaScript kiểm tra trước khi gửi.

## 6. Pseudocode xử lý request an toàn

Mẫu dưới đây mô tả **trách nhiệm của máy chủ**, không phụ thuộc một framework cụ thể. Các thao tác như `verifyCsrf`, `database.transaction` hay `readBoundedFormData` là tên minh họa, **không phải hàm có sẵn để copy và chạy ngay**.

```text
POST /yeu-cau-xem-phong
  1. Yêu cầu HTTPS và phương thức POST.
  2. Giới hạn kích thước body; chỉ chấp nhận Content-Type được thiết kế.
  3. Phân tích dữ liệu biểu mẫu với giới hạn số trường.
  4. Xác minh phiên và CSRF nếu endpoint dựa trên phiên trình duyệt.
  5. Kiểm tra mỗi trường có đúng số giá trị mong đợi.
  6. Chuẩn hóa có kiểm soát: tên, email, ghi chú.
  7. Kiểm tra:
       - ho_ten: chuỗi có nghĩa, trong giới hạn cho phép
       - email: đúng cấu trúc và độ dài; xác minh nếu cần
       - ngay_xem: ngày hợp lệ và thuộc khoảng đặt lịch
       - khung_gio: nằm trong danh sách cho phép
       - phong_id: mã hợp lệ
       - ghi_chu: chuỗi tùy chọn, không vượt giới hạn
  8. Nếu có lỗi trường:
       - trả form với thông báo lỗi rõ, không lưu dữ liệu
       - khi phản chiếu giá trị, escape theo ngữ cảnh HTML
  9. Tra cứu phòng bằng phong_id trong cơ sở dữ liệu.
 10. Kiểm tra quyền thực hiện và trạng thái phòng hiện hành.
 11. Trong giao dịch phù hợp:
       - kiểm tra khung giờ còn chỗ
       - ghi yêu cầu
       - áp dụng ràng buộc ngăn trùng khi có quy định
 12. Tạo mã xác nhận khó đoán và kiểm tra quyền xem kết quả.
 13. Phản hồi 303 See Other đến trang xác nhận phù hợp.
```

Với ứng dụng thật, cần quyết định việc gửi email hoặc tạo thông báo nên xảy ra ở đâu để không gửi lặp khi giao dịch thất bại. Những hành động phụ có thể cần hàng đợi hoặc cơ chế xử lý sự kiện đáng tin cậy. Mục tiêu của bài là cho thấy **máy chủ nắm quyết định cuối cùng**, không phải cung cấp trọn bộ backend sản xuất.

### Phân biệt lỗi đầu vào, lỗi quyền và lỗi hệ thống

| Tình huống | Cách phản hồi thường phù hợp |
| --- | --- |
| Trường bắt buộc bị thiếu hoặc ngày không hợp lệ | Phản hồi lại biểu mẫu kèm lỗi cụ thể; với API có thể dùng `422 Unprocessable Content`. |
| Request sai cấu trúc hoặc không phân tích được | `400 Bad Request` và thông điệp phù hợp. |
| Chưa đăng nhập trong hệ thống yêu cầu tài khoản | Quy trình đăng nhập hoặc `401 Unauthorized` tùy ngữ cảnh giao diện/API. |
| Có danh tính nhưng không có quyền | `403 Forbidden`, hoặc phản hồi tránh tiết lộ đối tượng khi cần. |
| Đối tượng không tồn tại/không được phép tiết lộ | `404 Not Found` có thể phù hợp theo chính sách. |
| Khung giờ đã hết chỗ hoặc dữ liệu xung đột | Thông báo trạng thái thay đổi; một số API dùng `409 Conflict`. |
| Dữ liệu vượt giới hạn request | `413 Content Too Large`. |
| Gửi quá nhiều yêu cầu | `429 Too Many Requests` khi áp dụng giới hạn tốc độ. |
| Tạo thành công và chuyển đến trang khác | Thường dùng `303 See Other` sau POST. |

Đây là những lựa chọn phổ biến, không phải quy định bắt buộc cho mọi ứng dụng. Mức phản hồi và thông tin hiển thị phải tương ứng kiến trúc máy chủ, đồng thời **không để lộ stack trace, chuỗi kết nối, dữ liệu người khác hoặc thông tin nội bộ**.

## 7. Các loại kiểm tra dữ liệu phía máy chủ

Không có một phép kiểm tra duy nhất đủ cho mọi trường. Nên phân loại để tránh bỏ sót:

| Nhóm | Câu hỏi | Ví dụ cho đăng ký xem phòng |
| --- | --- | --- |
| Có mặt | Trường có được gửi với số giá trị mong đợi không? | `ho_ten` không được thiếu. |
| Kiểu dữ liệu | Giá trị là chuỗi, số, ngày hay danh sách? | `so_nguoi` phải là số nguyên hợp lệ. |
| Giới hạn | Giá trị có quá dài/lớn/nhỏ không? | Tối đa 5 người; ghi chú tối đa mức cho phép. |
| Cú pháp | Có đúng định dạng được chấp nhận không? | `ngay_xem` theo `YYYY-MM-DD`. |
| Danh sách cho phép | Có nằm trong tập giá trị hợp lệ không? | `khung_gio` chỉ nhận `sang` hoặc `chieu`. |
| Quan hệ giữa trường | Hai giá trị có nhất quán không? | Ngày xem thuộc khoảng thời gian khu nhà tiếp khách. |
| Tồn tại | Mã gửi lên có trỏ tới bản ghi thật không? | Phòng P101 tồn tại. |
| Quyền truy cập | Người dùng có được thao tác với dữ liệu đó không? | Chủ nhà chỉ sửa tin được phép quản lý. |
| Trạng thái hiện hành | Điều kiện có còn đúng vào lúc xử lý không? | Phòng còn được nhận lịch xem. |
| Tính duy nhất / đồng thời | Có trùng hoặc xung đột với bản ghi đã lưu không? | Không cấp hai suất hẹn cho một khung giờ chỉ có một chỗ. |
| Rủi ro hệ thống | Dữ liệu có thể gây hại khi lưu hoặc hiển thị không? | Ghi chú chứa mã HTML phải được xử lý an toàn khi xuất ra trang. |

Ví dụ tên người nhập bằng tiếng Việt không nên bị từ chối chỉ vì chứa dấu. Nếu hệ thống phải phân tích số tiền hoặc số đo từ người dùng, cần thống nhất định dạng số và dấu thập phân theo locale, không dùng phép chuyển đổi tùy tiện biến chuỗi lỗi thành 0.

### Kiểm tra giá trị tùy chọn

Trường `ghi_chu` có thể không có nội dung. Điều đó **khác** với trường bắt buộc bị thiếu. Máy chủ cần phân biệt:

- Trường được phép bỏ trống → có thể chấp nhận chuỗi rỗng/không gửi theo hợp đồng API.
- Trường bắt buộc → phải có giá trị đúng kiểu và có nghĩa.
- Trường không thuộc biểu mẫu → thường bỏ qua hoặc từ chối theo chính sách đã định; **không tự động ghi mọi khóa lạ vào cơ sở dữ liệu**.

Một lỗi nguy hiểm là gán nguyên cả object request vào bản ghi dữ liệu mà không chọn lọc các trường được phép cập nhật. Đó là tình huống *mass assignment*: người gửi có thể thêm những khóa như `is_admin` hoặc `gia_thue` mà giao diện không hiển thị. Hãy tạo tập trường được phép từ cấu trúc do máy chủ định nghĩa.

## 8. Chống các rủi ro quan trọng khi xử lý biểu mẫu

Kiểm tra dữ liệu là một phần của bảo mật, nhưng **không thay thế các biện pháp bảo mật khác**.

### 8.1. HTTPS bảo vệ dữ liệu trên đường truyền

Khi người dùng gửi tên, email hoặc nội dung liên hệ, sử dụng HTTPS để mã hóa truyền tải giữa trình duyệt và máy chủ. Tuy nhiên, HTTPS không quyết định dữ liệu đúng hay sai và không ngăn người dùng cố tình gửi trường bị sửa. Máy chủ vẫn phải kiểm tra từng giá trị và quản lý việc ghi log, lưu trữ thông tin phù hợp.

Không dùng query GET để truyền mật khẩu, token hoặc thông tin nhạy cảm. POST qua HTTPS phù hợp hơn cho những thao tác gửi dữ liệu, nhưng phải kết hợp kiểm soát truy cập và xử lý dữ liệu cá nhân.

### 8.2. CSRF: yêu cầu giả mạo dùng phiên trình duyệt

Nếu endpoint dùng cookie phiên để nhận diện người dùng, website khác có thể tìm cách khiến trình duyệt gửi yêu cầu đến endpoint đó. Đây là rủi ro **Cross-Site Request Forgery (CSRF)**.

Một phương án phổ biến:

- Máy chủ tạo token CSRF gắn với phiên/ngữ cảnh phù hợp và đưa vào biểu mẫu.
- Request POST gửi lại token.
- Máy chủ **kiểm tra token**, không chỉ kiểm tra trường có mặt.
- Cookies sử dụng các thuộc tính bảo vệ phù hợp như `Secure`, `HttpOnly`, `SameSite` khi thích hợp.
- Có thể bổ sung kiểm tra `Origin` hoặc những biện pháp phòng vệ khác tùy kiến trúc.

```html
<!-- Token chỉ là trường ví dụ; phải được tạo và xác minh ở máy chủ -->
<input
  type="hidden"
  name="_csrf"
  value="TOKEN_CUA_PHIEN_DO_SERVER_SINH"
>
```

Trường `hidden` **không làm token tự nhiên an toàn**. Giá trị thực tế phải khó đoán, được tạo và xác minh đúng cách. `SameSite` là lớp phòng vệ hữu ích nhưng không thay thế toàn bộ thiết kế CSRF. Kiểm soát XSS cũng quan trọng vì mã độc chạy trong trang có thể làm suy yếu nhiều biện pháp bảo vệ phiên.

### 8.3. XSS: dữ liệu nhập không được biến thành HTML chạy được

Giả sử người dùng nhập vào trường ghi chú:

```text
<script>alert('ví dụ')</script>
```

Nếu máy chủ đưa nguyên chuỗi này vào trang HTML bằng cách nối chuỗi không escape, nó có thể bị trình duyệt hiểu là mã HTML hoặc script. Đó là một dạng rủi ro **Cross-Site Scripting (XSS)**.

Cách xử lý:

- Khi hiển thị giá trị người dùng cung cấp, **mã hóa/escape đúng ngữ cảnh đầu ra** (văn bản HTML, thuộc tính HTML, URL, JavaScript… có quy tắc khác nhau).
- Dùng hệ thống template có auto-escaping và chọn API xử lý văn bản an toàn.
- Nếu phải hỗ trợ HTML do người dùng soạn, cần chính sách làm sạch (*sanitization*) chuyên biệt; không cho phép HTML tùy ý.
- Không tự tạo HTML bằng `innerHTML` từ chuỗi người dùng gửi nếu không được xử lý phù hợp.

Trong JavaScript ở phía trình duyệt, khi chỉ cần hiển thị văn bản:

```js
const loi = document.getElementById('loi-email');
if (loi) {
  loi.textContent = 'Địa chỉ email chưa hợp lệ.';
}
```

`textContent` giúp trình duyệt coi giá trị như văn bản, không phải đánh dấu HTML. Ở máy chủ vẫn cần escape khi kết xuất lại thông tin người dùng vào HTML.

### 8.4. SQL injection: dùng truy vấn tham số hóa

Không chèn thẳng dữ liệu người dùng vào câu lệnh SQL:

```text
Không an toàn (mô tả):
  "SELECT * FROM rooms WHERE id = '" + userInput + "'"
```

Thay vào đó, dùng **prepared statement / truy vấn tham số hóa** theo API của thư viện cơ sở dữ liệu:

```text
Ví dụ khái niệm:
  SQL:   SELECT id, status FROM rooms WHERE id = ?
  args:  [validatedRoomId]
```

Dấu giữ chỗ `?` chỉ là cú pháp minh họa; một số driver dùng `$1` hoặc tên tham số. Validation giúp hạn chế dữ liệu sai, còn truy vấn tham số hóa giúp tách **cấu trúc câu lệnh SQL** khỏi **giá trị dữ liệu**. Không thay truy vấn tham số hóa bằng việc tự escape từng dấu nháy.

### 8.5. Kiểm tra quyền trên đối tượng

Một thao tác như sửa thông tin phòng thường có đường dẫn hoặc mã phòng:

```text
POST /phong/P101/cap-nhat
```

Ngay cả khi người dùng đã đăng nhập, máy chủ còn phải xác định họ **có quyền sửa P101**. Không được lấy `owner_id` từ trường ẩn rồi coi đó là bằng chứng. Kiểm tra quyền phải dựa trên phiên/danh tính đã xác thực và quan hệ do hệ thống lưu.

### 8.6. Giới hạn tốc độ và chống lạm dụng

Một form liên hệ công khai có thể bị gửi hàng nghìn lần. Máy chủ có thể cần giới hạn tốc độ, phát hiện lạm dụng, xác minh địa chỉ liên hệ, kiểm soát kích thước nội dung hoặc cơ chế chống spam phù hợp. **Chỉ đặt `required` không ngăn được bot**.

Mục tiêu là giảm lạm dụng mà vẫn giữ form có thể sử dụng cho người có nhu cầu thật và công nghệ hỗ trợ; không nên mặc định những thử thách hình ảnh khó đọc là cách duy nhất.

## 9. Nếu form có tệp đính kèm, quy tắc càng chặt

Ví dụ người dùng gửi ảnh hiện trạng phòng:

```html
<form
  action="/bao-cao-hien-trang"
  method="post"
  enctype="multipart/form-data"
>
  <label for="anh-phong">Ảnh hiện trạng (JPEG hoặc PNG)</label>
  <input
    id="anh-phong"
    name="anh_phong"
    type="file"
    accept="image/jpeg,image/png"
  >
  <button type="submit">Gửi báo cáo</button>
</form>
```

`enctype="multipart/form-data"` phù hợp khi gửi tệp qua form HTML. `accept` giúp bộ chọn tệp của người dùng gợi ý định dạng, nhưng **không ngăn người gửi tự chọn hoặc tạo một tệp khác định dạng**.

Phía máy chủ cần:

- Giới hạn kích thước body và **kích thước từng tệp**.
- Kiểm tra định dạng dựa trên **nội dung thực và bộ phân tích đáng tin**, không chỉ phần mở rộng tên tệp hoặc giá trị MIME client khai báo.
- Kiểm tra số tệp, kích thước ảnh, định dạng được hỗ trợ và xử lý lỗi bộ phân tích.
- Không tin tên tệp do client gửi: tên có thể chứa đường dẫn, ký tự bất thường hoặc trùng với tệp đã tồn tại.
- Tạo tên lưu riêng do máy chủ kiểm soát và đặt quyền truy cập phù hợp; thường nên lưu ở vị trí không thể bị thực thi như mã của website.
- Cân nhắc quét nội dung độc hại, chuyển đổi ảnh hoặc loại metadata nhạy cảm theo yêu cầu sản phẩm.
- Xác định ai được phép xem/tải tệp, không chỉ ai được phép tải lên.

Ngay cả nếu client dùng `capture` để chụp ảnh từ camera hoặc `accept` để giới hạn loại, máy chủ vẫn phải kiểm tra đầu vào.

## 10. Trả lỗi dễ hiểu và có khả năng tiếp cận

Phía máy chủ có thể từ chối request đúng cách nhưng giao diện vẫn kém nếu chỉ hiện “Lỗi 422” hoặc xóa hết nội dung vừa nhập.

Một phản hồi tốt cần:

1. Có **tóm tắt lỗi** để người dùng biết biểu mẫu chưa gửi thành công.
2. Mỗi lỗi gắn với **trường cụ thể**.
3. Giữ lại những giá trị đã nhập không nhạy cảm nếu có thể, giúp người dùng sửa thay vì nhập lại.
4. Đánh dấu `aria-invalid="true"` ở trường sai.
5. Liên kết thông báo với trường bằng `aria-describedby`.
6. Giữ nhãn `label` và thứ tự điều khiển hợp lý.
7. Không phản chiếu giá trị người dùng vào HTML mà thiếu escape.

### Ví dụ HTML do máy chủ trả về khi ngày xem không hợp lệ

```html
<main>
  <h1>Đăng ký xem phòng 101</h1>

  <section aria-labelledby="loi-bieu-mau">
    <h2 id="loi-bieu-mau">Chưa gửi được yêu cầu</h2>
    <p>Vui lòng sửa một lỗi dưới đây rồi gửi lại.</p>
    <ul>
      <li>
        <a href="#ngay-xem">Ngày xem phòng phải là ngày còn được nhận lịch.</a>
      </li>
    </ul>
  </section>

  <form action="/yeu-cau-xem-phong" method="post">
    <!-- Trong thực tế, máy chủ tạo token mới/hợp lệ theo chính sách phiên -->
    <input type="hidden" name="_csrf" value="TOKEN_DO_SERVER_CAP">
    <input type="hidden" name="phong_id" value="P101">

    <label for="ho-ten">Họ và tên</label>
    <input
      id="ho-ten"
      name="ho_ten"
      value="Nguyễn Minh"
      required
    >

    <label for="ngay-xem">Ngày xem phòng</label>
    <input
      id="ngay-xem"
      name="ngay_xem"
      type="date"
      aria-invalid="true"
      aria-describedby="loi-ngay-xem"
      required
    >
    <p id="loi-ngay-xem">
      Ngày bạn chọn không còn nhận lịch. Hãy chọn ngày khác.
    </p>

    <button type="submit">Gửi lại yêu cầu</button>
  </form>
</main>
```

Đây là **ví dụ tập trung vào cách hiển thị lỗi**, không phải bản form hoàn chỉnh từ phần trước. Trong hệ thống thật, khi trả lại form sau lỗi, cần giữ đủ các trường khác, tái tạo token phiên hợp lệ nếu cần và escape mọi giá trị trước khi chèn vào thuộc tính `value` hay nội dung HTML.

### Vì sao không chỉ dùng `alert()`?

Một thông báo JavaScript có thể bị bỏ lỡ hoặc gây gián đoạn. Với form gửi qua HTML thông thường, máy chủ có thể trả lại **trang HTML có lỗi** mà không cần JavaScript. Người dùng đọc lại trường lỗi, chỉnh sửa và gửi tiếp.

Với ứng dụng cập nhật lỗi bằng JavaScript, có thể dùng vùng trạng thái/alert phù hợp cho thông báo mới, đồng thời quản lý focus để người dùng biết chỗ cần sửa. Không thêm `role="alert"` cho mọi đoạn văn lỗi một cách máy móc khiến trình đọc màn hình bị đọc lặp.

### Không để lộ giá trị nhạy cảm khi hiển thị lỗi

Khi form có mật khẩu, mã OTP, dữ liệu thanh toán hoặc thông tin bảo mật khác, không tự động đưa lại các giá trị này vào `value` của HTML sau khi xử lý lỗi. Hệ thống phải quyết định dữ liệu nào được phép giữ và hiển thị, cân nhắc rủi ro lưu log, cache và việc lộ thông tin.

## 11. Sau POST: tránh gửi trùng và xử lý mạng chậm

Người dùng nhấn Gửi trên mạng chậm. Họ không nhìn thấy phản hồi ngay nên có thể bấm lần thứ hai hoặc tải lại. Nếu máy chủ tạo một bản ghi mới cho **mỗi POST giống nhau**, hệ thống có thể nhận hai yêu cầu xem phòng.

### Post/Redirect/Get (PRG)

Một cách tổ chức phổ biến sau khi POST thành công:

```text
Trình duyệt:
  POST /yeu-cau-xem-phong
            │
            ▼
Máy chủ kiểm tra và lưu thành công
            │
            ▼
HTTP/1.1 303 See Other
Location: /yeu-cau/ma-xac-nhan
            │
            ▼
Trình duyệt:
  GET /yeu-cau/ma-xac-nhan
            │
            ▼
Trang “Đã nhận yêu cầu” với thông tin phù hợp
```

`303 See Other` hướng trình duyệt đến một URL khác bằng GET sau POST, giúp người dùng tải lại **trang xác nhận** thay vì thường xuyên lặp lại POST. Tuy nhiên, **PRG không bảo đảm không có hai POST gửi tới máy chủ**.

### Chống xử lý trùng ở máy chủ

Tùy nghiệp vụ, có thể sử dụng:

- **Idempotency key**: một mã cho phép máy chủ nhận biết các lần gửi lặp lại thuộc cùng một hành động hợp lệ, được kiểm tra và lưu theo ngữ cảnh.
- **Ràng buộc cơ sở dữ liệu**: ví dụ không có hai yêu cầu cùng mã tham chiếu khi hệ thống quy định tính duy nhất.
- **Giao dịch và kiểm tra trạng thái**: tránh cấp hai suất lịch cho cùng một thời điểm nếu chỉ có một chỗ.
- **Trạng thái xác nhận**: hiển thị mã yêu cầu để người dùng biết tác vụ đã được tiếp nhận hay chưa.

Không nên dựa **chỉ** vào JavaScript vô hiệu hóa nút Gửi sau một lần nhấp. Người dùng có thể tải lại trang, gửi request khác hoặc script không chạy; máy chủ vẫn phải bảo vệ tính nhất quán.

### Khi mạng bị ngắt giữa chừng

Một vấn đề tinh tế: trình duyệt có thể không nhận được phản hồi dù máy chủ **đã lưu yêu cầu**. Vì vậy, thông báo “Lỗi mạng” không đồng nghĩa chắc chắn với “Yêu cầu chưa được tạo”.

Một cách xử lý phù hợp có thể gồm:

1. Giữ mã tham chiếu hoặc cơ chế tra cứu trạng thái phù hợp.
2. Cho người dùng kiểm tra yêu cầu đã được nhận chưa.
3. Nếu cho gửi lại, dùng cơ chế chống trùng ở máy chủ.
4. Không hiện thông báo chắc chắn thành công trước khi có xác nhận từ máy chủ.

**Khả năng chịu lỗi của form** cần được thiết kế ở cả HTML, backend và cơ sở dữ liệu; không chỉ phụ thuộc giao diện.

## 12. Kiểm thử thực tế: không chỉ điền dữ liệu “đúng”

Một biểu mẫu có vẻ hoạt động tốt khi người dùng nhập dữ liệu chuẩn vẫn có thể bị lỗi ở những trường hợp bất thường. Nên kiểm thử theo cả **đường đi hợp lệ**, **dữ liệu lỗi** và **request không đến từ HTML gốc**.

| Ca kiểm thử | Dữ liệu/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Hợp lệ | Tên có dấu, email đúng định dạng, ngày/khung giờ còn nhận | Máy chủ kiểm tra rồi tạo yêu cầu đúng một lần theo quy tắc. |
| Thiếu họ tên | Không gửi `ho_ten` hoặc chỉ gửi khoảng trắng | Trả lỗi trường, không tạo yêu cầu. |
| Email sai | `email=khong-co-ky-tu-a-cong` | Trả lỗi phù hợp, không gửi thông báo đến địa chỉ sai. |
| Ngày không tồn tại | `ngay_xem=2026-02-30` | Từ chối dù client cố vượt qua UI date picker. |
| Ngày đã qua | Một ngày trước mốc đang được phép đặt lịch | Từ chối theo múi giờ nghiệp vụ. |
| Giá trị option lạ | `khung_gio=dem` | Từ chối vì ngoài tập giá trị cho phép. |
| Phòng không tồn tại | `phong_id=P999999` | Không tạo lịch cho mã phòng không có thật. |
| Khác quyền | Cố sửa mã phòng sang đối tượng không được phép thao tác | Từ chối bằng kiểm tra quyền ở máy chủ. |
| Trùng khóa đơn | `phong_id=P101&phong_id=P102` | Máy chủ xử lý theo hợp đồng đầu vào, không tự chọn giá trị tùy tiện. |
| Nội dung quá dài | Ghi chú vượt giới hạn | Từ chối và phản hồi phù hợp trước khi tiêu tốn tài nguyên lớn. |
| HTML trong ghi chú | `<b>nội dung thử</b>` | Lưu/hiển thị an toàn như dữ liệu, không thực thi nội dung không được phép. |
| Không có token CSRF hợp lệ | Bỏ hoặc sửa token trên endpoint cần token | Từ chối theo chính sách CSRF. |
| Gửi hai lần | Hai request giống nhau gần đồng thời | Không tạo trạng thái trùng trái quy tắc nghiệp vụ. |
| Hết chỗ giữa lúc mở và gửi | Khung giờ bị người khác đặt trước | Trả lỗi xung đột/gợi ý chọn giờ mới. |
| Mất JavaScript | Tắt JS rồi gửi form hợp lệ | Trình duyệt vẫn gửi; máy chủ trả kết quả/lỗi bằng HTML. |
| Mạng chậm hoặc mất phản hồi | Gửi và ngắt kết nối trước khi nhận trang xác nhận | Có phương án kiểm tra trạng thái, không tuyên bố sai đã thất bại hoặc thành công. |

### Dùng DevTools đúng mục đích

1. Mở biểu mẫu trong trình duyệt và nhấn Gửi với các giá trị hợp lệ.
2. Trong **DevTools → Network**, kiểm tra request có đúng URL, phương thức POST, các trường `name` và `Content-Type` hay không.
3. Quan sát response: lỗi có đưa người dùng về form với thông báo phù hợp không? Thành công có chuyển đến trang xác nhận bằng quy trình dự kiến không?
4. Thử tắt JavaScript và gửi lại: vẫn gửi được dữ liệu nếu endpoint hoạt động không?
5. Thử điều hướng chỉ bằng Tab, Shift+Tab, Enter; các `label` và thông báo lỗi có thể xác định đúng trường không?
6. Dùng công cụ kiểm thử request hoặc bộ kiểm thử API ở **môi trường được phép** để gửi giá trị nằm ngoài các ràng buộc HTML. Không thử các thao tác gây thay đổi dữ liệu trái phép trên hệ thống của người khác.
7. Theo dõi bản ghi đã lưu qua cơ chế kiểm thử của ứng dụng để xác nhận dữ liệu lỗi **không được chấp nhận**.

### Vì sao không đủ nếu chỉ thấy nút Gửi bị chặn?

Nếu trình duyệt chặn một giá trị bằng `required` hay `type="email"`, điều đó chỉ chứng minh **trình duyệt đang kiểm tra**. Để kiểm tra backend, cần xác nhận request không thông qua những giới hạn UI cũng bị backend từ chối. Trong môi trường không có backend thật, bạn chỉ có thể kiểm tra cấu trúc HTML và dự kiến hành vi; không thể kết luận máy chủ đã an toàn.

## 13. Những lỗi phổ biến trong xử lý biểu mẫu

| Cách làm sai | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng `required` và `pattern`, không kiểm tra lại ở server. | Request tự tạo có thể vượt qua. | Kiểm tra mọi trường ở backend. |
| Tin rằng `input type="hidden"` là dữ liệu bí mật hoặc không thể đổi. | Mã phòng, giá hoặc quyền có thể bị sửa. | Tra cứu dữ liệu/quyền từ phía máy chủ. |
| Chỉ dựa vào giá trị các `option` đã hiển thị. | Client gửi option không có trong UI. | Dùng danh sách cho phép tại server. |
| Tin giá trị `readonly` hoặc `disabled` là bằng chứng. | Giá trị có thể sửa hoặc không được gửi. | Xác định dữ liệu nguồn đáng tin độc lập request. |
| Không kiểm tra trùng tên trường. | Các lớp xử lý có thể hiểu dữ liệu khác nhau. | Quy định cardinality cho từng field. |
| Chỉ kiểm tra định dạng ngày, không kiểm tra lịch thực tế. | Có thể nhận lịch đã qua hoặc hết chỗ. | Kiểm tra múi giờ, trạng thái hiện hành và tính đồng thời. |
| Nối dữ liệu đầu vào vào câu lệnh SQL. | Rủi ro SQL injection. | Dùng truy vấn tham số hóa. |
| Chèn trực tiếp ghi chú vào HTML/`innerHTML`. | Rủi ro XSS. | Escape theo ngữ cảnh, dùng API văn bản an toàn. |
| Không kiểm tra người dùng có quyền sửa đối tượng hay không. | Truy cập/chỉnh sửa trái phép. | Authorization ở server cho từng đối tượng. |
| Có session cookie nhưng không có cơ chế chống CSRF phù hợp. | Yêu cầu có thể bị giả mạo trong ngữ cảnh trình duyệt. | CSRF token/Origin/SameSite theo kiến trúc. |
| Không giới hạn kích thước request. | Dễ cạn tài nguyên hoặc lưu dữ liệu bất thường. | Giới hạn từ tầng HTTP/parser đến từng field. |
| Dùng `accept` để tin tệp tải lên là ảnh an toàn. | Định dạng/thông tin tệp có thể bị giả. | Kiểm tra nội dung, giới hạn kích thước và quyền lưu/xem. |
| Hiện mỗi câu “Có lỗi xảy ra”. | Người dùng không biết sửa trường nào. | Tổng hợp lỗi và liên kết lỗi tới trường. |
| Trả nguyên mật khẩu hoặc mã bí mật vào form khi có lỗi. | Nguy cơ lộ dữ liệu nhạy cảm. | Không phản chiếu lại các giá trị nhạy cảm. |
| Chỉ vô hiệu hóa nút Gửi bằng JS để chống gửi trùng. | Request lặp vẫn có thể đến từ nơi khác. | Idempotency, ràng buộc DB và giao dịch phù hợp. |
| Tuyên bố “chưa lưu” khi response bị mất. | Có thể khiến người dùng gửi trùng yêu cầu đã tạo. | Cung cấp cách kiểm tra trạng thái/đối chiếu. |

## 14. Bài thực hành: tìm lỗ hổng trong form đặt lịch

Một trang ví dụ đăng ký xem phòng 203 có mã:

```html
<form action="/dat-lich" method="post">
  <input type="hidden" name="phong_id" value="P203">
  <input type="hidden" name="gia_thue" value="5200000">
  <input type="hidden" name="owner_id" value="chu-A">

  <label for="so-nguoi">Số người xem phòng</label>
  <input id="so-nguoi" name="so_nguoi"
         type="number" min="1" max="5" required>

  <label for="ngay">Ngày xem phòng</label>
  <input id="ngay" name="ngay_xem" type="date" required>

  <label for="khung">Khung giờ</label>
  <select id="khung" name="khung_gio">
    <option value="sang">Sáng</option>
    <option value="chieu">Chiều</option>
  </select>

  <button type="submit">Đặt lịch</button>
</form>
```

Giả sử hệ thống có các quy tắc:

- Phòng hợp lệ phải tồn tại trong dữ liệu phía máy chủ và đang cho phép xem.
- Số người đến xem là **số nguyên từ 1 đến 5**.
- Ngày xem phải là ngày lịch có thật, không trước ngày hiện tại theo **múi giờ Việt Nam**, và còn lịch cho phép đặt.
- Khung giờ chỉ nhận `sang` hoặc `chieu`.
- Giá thuê và chủ sở hữu được quản lý **tại máy chủ**, không lấy từ các trường ẩn.
- Người dùng đã đăng nhập bằng cookie phiên, và endpoint làm thay đổi trạng thái nên phải có cơ chế CSRF phù hợp.
- Mỗi khung giờ chỉ có một suất xem trong ví dụ này.

### Yêu cầu

1. Chỉ ra những dữ liệu trong form có thể bị người dùng sửa ngoài giao diện.
2. Nêu ít nhất **sáu bước kiểm tra/kiểm soát bắt buộc ở phía máy chủ** trước khi tạo lịch.
3. Giải thích vì sao chỉ dùng `min="1" max="5"` không đủ.
4. Sửa phần HTML để giảm nhập sai và thêm vị trí cho CSRF token **do máy chủ cấp**; không tự bịa token sử dụng thật.
5. Mô tả cách từ chối yêu cầu `so_nguoi=0` hoặc `khung_gio=dem`, dù request được gửi trực tiếp.
6. Giải thích cách ngăn hai request cùng đặt suất cuối của một khung giờ.
7. Mô tả phản hồi khi ngày hết chỗ sau khi người dùng mở form, đồng thời giữ nội dung dễ đọc khi JavaScript bị tắt.

### Đáp án gợi ý: HTML

```html
<main>
  <h1>Đăng ký xem phòng 203</h1>
  <p>
    Chọn ngày, khung giờ và số người đến xem.
    Lịch chỉ được xác nhận sau khi máy chủ kiểm tra lại.
  </p>

  <form action="/dat-lich" method="post">
    <input type="hidden" name="_csrf"
           value="TOKEN_THUC_TE_PHAI_DO_MAY_CHU_CAP">
    <input type="hidden" name="phong_id" value="P203">

    <div>
      <label for="so-nguoi">Số người xem phòng (1–5)</label>
      <input
        id="so-nguoi"
        name="so_nguoi"
        type="number"
        min="1"
        max="5"
        step="1"
        required
      >
    </div>

    <div>
      <label for="ngay">Ngày xem phòng</label>
      <input id="ngay" name="ngay_xem" type="date" required>
    </div>

    <div>
      <label for="khung">Khung giờ</label>
      <select id="khung" name="khung_gio" required>
        <option value="">Chọn khung giờ</option>
        <option value="sang">Buổi sáng</option>
        <option value="chieu">Buổi chiều</option>
      </select>
    </div>

    <button type="submit">Gửi yêu cầu đặt lịch</button>
  </form>
</main>
```

Form này giúp người dùng nhập đúng hơn nhưng **chưa phải hệ thống bảo mật hoàn chỉnh**. Giá thuê và chủ sở hữu đã không còn được gửi như dữ liệu quyết định; nếu ứng dụng muốn hiển thị chúng, có thể dùng văn bản HTML do máy chủ xuất ra sau khi lấy thông tin đáng tin cậy. `phong_id` vẫn là một tham chiếu có thể bị thay đổi và **phải kiểm tra ở máy chủ**. Token CSRF phải được tạo/điền/kiểm tra thật, không dùng giá trị giữ chỗ.

### Đáp án gợi ý: quy trình phía máy chủ

```text
Nhận POST /dat-lich:
  - Giới hạn kích thước request và phân tích đúng Content-Type.
  - Xác minh phiên đăng nhập và CSRF.
  - Kiểm tra mỗi trường chỉ có số giá trị mong đợi.
  - Kiểm tra phong_id theo dạng hợp lệ, tra cứu phòng thật.
  - Xác định giá/chủ sở hữu/trạng thái phòng từ cơ sở dữ liệu.
  - Kiểm tra người gửi được phép đặt lịch phòng này.
  - Kiểm tra so_nguoi là số nguyên thuộc [1, 5].
  - Kiểm tra ngay_xem là ngày thực và trong khoảng được phép.
  - Kiểm tra khung_gio thuộc {sang, chieu}.
  - Kiểm tra khung giờ còn chỗ ngay lúc ghi dữ liệu.
  - Sử dụng giao dịch và ràng buộc dữ liệu để tránh cấp hai suất.
  - Lỗi: trả thông báo rõ cho từng trường, không lưu lịch.
  - Thành công: tạo xác nhận rồi redirect theo quy trình thích hợp.
```

**Tại sao `so_nguoi=0` và `khung_gio=dem` phải bị từ chối?** Vì người gửi có thể bỏ qua kiểm tra HTML. Máy chủ phải kiểm tra số nguyên trong đoạn 1–5 và kiểm tra danh sách giá trị khung giờ cho phép.

**Nếu hết chỗ trong lúc người dùng nhập:** backend từ chối lịch xung đột và trả lại form với thông báo “Khung giờ đã hết chỗ, hãy chọn thời gian khác”. Không tạo bản ghi thành công dựa trên trạng thái cũ. Giao diện lỗi nên giữ giá trị không nhạy cảm, `label`, `aria-describedby` và liên kết tới trường sai; người dùng có thể sửa rồi gửi lại mà không cần JavaScript.

### Tự kiểm chứng

1. Tạo một trang HTML đầy đủ với `<!doctype html>`, `html lang="vi"` và `meta charset="utf-8"`. Mở form, thử nhập số người 0, 6 hoặc số thập phân; quan sát thông báo từ trình duyệt.
2. Xác nhận **đó mới chỉ là kiểm tra phía client**. Muốn kiểm chứng backend cần endpoint thật và môi trường thử nghiệm được phép.
3. Dùng DevTools → Network quan sát request có `POST`, `phong_id`, `so_nguoi`, `ngay_xem`, `khung_gio` và token đã được máy chủ cấp hay không.
4. Trong môi trường thử nghiệm, gửi giá trị ngoài phạm vi bằng công cụ HTTP; xác nhận máy chủ không tạo lịch cho dữ liệu sai.
5. Tắt JavaScript rồi gửi form hợp lệ: endpoint vẫn xử lý và trả HTML xác nhận hoặc lỗi có thể đọc được.
6. Mô phỏng hai yêu cầu đặt cùng suất cuối; kiểm tra chỉ một yêu cầu được xác nhận khi nghiệp vụ yêu cầu mỗi suất chỉ cấp một lần.
7. Giả lập mạng chậm hoặc mất phản hồi; kiểm tra người dùng có cách xác định yêu cầu đã được nhận chưa mà không cần gửi trùng tùy tiện.

## Ghi nhớ

- **Mọi dữ liệu HTTP gửi từ client đều cần được máy chủ kiểm tra lại.** `required`, `pattern`, `min`, `max` và JavaScript giúp nhập đúng, không phải ranh giới bảo mật.
- `action` và `method` xác định nơi/cách gửi; **`name`** quyết định tên trường được gửi. `hidden` và `readonly` không bảo vệ dữ liệu khỏi sửa đổi; `disabled` thường không được gửi.
- Máy chủ cần kiểm tra kiểu, số lượng giá trị, độ dài, phạm vi, cú pháp, danh sách cho phép, tính hợp lệ theo nghiệp vụ, **quyền truy cập**, trạng thái hiện tại và tính đồng thời.
- HTTPS, chống CSRF, escape đầu ra để ngăn XSS, truy vấn tham số hóa, kiểm soát tải tệp và giới hạn request giải quyết **những nguy cơ khác nhau**, không thể dùng một bước validation để thay tất cả.
- Trả lỗi dễ hiểu, gắn với trường và giữ form HTML có ngữ nghĩa; dùng POST/Redirect/GET, giao dịch và chống gửi trùng khi thích hợp. Khi mạng hay JavaScript gặp lỗi, người dùng vẫn cần biết trạng thái yêu cầu và có đường sửa/gửi lại an toàn.
