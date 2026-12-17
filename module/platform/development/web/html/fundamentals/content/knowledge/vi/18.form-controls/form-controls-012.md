# Chọn màu bằng input color và đối chiếu giá trị gửi với màu đang hiển thị

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Tạo điều khiển chọn màu gốc bằng `<input type="color">` với `<label>`, `id`, `name` và giá trị mặc định hợp lệ.
- Phân biệt **màu nhìn thấy trên trình chọn**, **giá trị hiện tại của điều khiển**, **thuộc tính `value` ban đầu** và **giá trị được gửi trong biểu mẫu**.
- Hiểu vì sao màu thường được biểu diễn bằng chuỗi `#rrggbb` trong cấu hình tương thích phổ biến, nhưng HTML hiện đại cũng mô tả màu CSS và có các lựa chọn `alpha`, `colorspace` với mức hỗ trợ không đồng đều.
- Dùng biểu mẫu `GET` hoặc `POST` gửi màu mà **không cần JavaScript** và kiểm tra URL, Form Data hoặc phần thân yêu cầu trong DevTools.
- Thiết kế trang kết quả **đối chiếu mã màu nhận được với mẫu màu hiển thị**, trong đó máy chủ xác thực và chuẩn hóa giá trị trước khi đưa vào HTML/CSS.
- Bổ sung phần xem trước bằng JavaScript nếu cần, nhưng không làm hỏng luồng chọn và gửi màu gốc khi script tải thất bại.
- Kiểm tra khả năng tiếp cận, khác biệt giao diện giữa trình duyệt, độ tương phản và các lỗi thường gặp khi màu đã chọn trông khác dự kiến.

Bài thuộc chương **Điều khiển biểu mẫu** của module **WEB_HTML**. Module hướng tới xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời tìm hiểu cách trình duyệt phân tích HTML thành DOM, tải tài nguyên và tiếp tục hoạt động khi CSS/JavaScript gặp lỗi. Với `input color`, bài học tập trung vào cả **thao tác chọn màu** lẫn **bằng chứng dữ liệu đã gửi đúng màu đã chọn**, thay vì chỉ đặt một ô màu lên trang.

## 1. `<input type="color">` dùng để làm gì?

`<input type="color">` tạo một **điều khiển chọn màu**. Trình duyệt có thể cung cấp một ô màu, bảng màu của hệ điều hành, hộp thoại chọn màu hoặc một cách nhập màu khác. Kiểu giao diện, khả năng nhập chữ, phím tắt và cách chọn màu có thể khác theo trình duyệt và thiết bị.

Ví dụ cơ bản:

~~~html
<form action="/xem-mau" method="get">
  <label for="brand-color">Màu nhận diện</label>

  <input
    id="brand-color"
    name="brand_color"
    type="color"
    value="#1e90ff">

  <button type="submit">Xem màu đã chọn</button>
</form>
~~~

Trong đó:

- `type="color"` yêu cầu trình duyệt tạo một điều khiển màu.
- `value="#1e90ff"` chọn màu xanh làm giá trị mặc định cho ví dụ.
- `id="brand-color"` liên kết điều khiển với nhãn có `for="brand-color"`.
- `name="brand_color"` là **tên trường** gửi tới máy chủ.
- `action="/xem-mau"` là URL mà hệ thống phải triển khai để tiếp nhận biểu mẫu.
- `method="get"` đưa cặp tên–giá trị vào query string của URL.
- `<button type="submit">` kích hoạt chức năng gửi biểu mẫu gốc, không cần `onclick` hoặc `fetch()`.

Khi người dùng chọn màu khác và gửi, trình duyệt gửi **giá trị hiện tại** của điều khiển, không phải cứ gửi lại mã màu đã khai báo lúc tải trang.

> **Lưu ý về backend:** Đây là giao diện HTML hợp lệ và có thể gửi yêu cầu, nhưng trang kết quả `/xem-mau` chỉ hoạt động đầy đủ khi máy chủ đã có route tương ứng. HTML không tự nhận query rồi tạo một trang xem trước mới nếu không có backend hoặc mã xử lý khác.

### Vì sao loại điều khiển này hữu ích?

Một số tình huống phổ biến:

- Người dùng chọn màu nhấn cho hồ sơ hoặc trang cá nhân.
- Cấu hình màu nền của một bảng điều khiển.
- Chọn màu chủ đạo cho biểu đồ hoặc thẻ trạng thái.
- Gửi lựa chọn màu vào một biểu mẫu cấu hình thiết kế.
- Thử nghiệm khả năng lưu và hiển thị lại một giá trị màu trên trang xác nhận.

Với các tùy chọn màu **cố định và có tên nghiệp vụ** như “Thành công”, “Cảnh báo”, “Lỗi”, đôi khi `<select>` hoặc radio với nhãn chữ rõ hơn là cho người dùng chọn màu tùy ý. Điều khiển màu phù hợp nhất khi ứng dụng **thực sự cần một giá trị màu**.

## 2. Ba thứ cần đối chiếu: hiển thị, DOM và dữ liệu gửi

Một sai lầm phổ biến là coi ba giá trị sau luôn tự động đồng bộ:

1. **Màu nhìn thấy trên điều khiển**: mẫu màu (swatch) do trình duyệt hiển thị.
2. **Giá trị trong DOM**: thuộc tính JavaScript `input.value` tại thời điểm đọc.
3. **Giá trị gửi đi**: cặp `name=value` mà trình duyệt đưa vào dữ liệu biểu mẫu khi gửi.

Trong một điều khiển hoạt động bình thường, màu đang chọn và `input.value` đại diện cho cùng lựa chọn màu. Nhưng các lớp hiển thị khác, chẳng hạn một thẻ `<div>` xem trước do tác giả thiết kế, **không tự đồng bộ** với điều khiển nếu chưa có cơ chế cập nhật.

Sơ đồ luồng:

~~~text
value="#1e90ff" trong HTML nguồn
             │
             ▼
Trình duyệt tạo <input type=color> trong DOM
             │
             ▼
Hiển thị mẫu màu mặc định
             │
             ▼
Người dùng chọn một màu khác
             │
             ├── Mẫu màu của input thay đổi theo trình duyệt
             └── Giá trị hiện tại của input thay đổi
                              │
                              ▼
                 Nhấn nút gửi trong <form>
                              │
                              ▼
             Trình duyệt lấy name và giá trị hiện tại
                              │
                              ▼
                   GET query hoặc POST body
                              │
                              ▼
           Máy chủ kiểm tra, chuẩn hóa rồi phản hồi
                              │
                              ▼
          Mã màu và mẫu màu ở trang xác nhận
~~~

### So sánh bằng bảng

| Thành phần | Đọc ở đâu? | Khi nào thay đổi? |
| --- | --- | --- |
| Giá trị mặc định trong HTML | `getAttribute("value")` hoặc `defaultValue` | Khi mã HTML/thuộc tính mặc định được cập nhật. |
| Giá trị đang chọn | Thuộc tính DOM `input.value` | Khi người dùng chọn màu hoặc mã chương trình thay giá trị. |
| Mẫu màu của input | Giao diện do trình duyệt vẽ | Phản ánh lựa chọn màu theo cơ chế trình duyệt và thiết bị. |
| Mẫu màu xem trước riêng | CSS trên phần tử tác giả tạo | Chỉ thay đổi nếu CSS/JS/backend được cập nhật phù hợp. |
| Giá trị được gửi | Network: query string hoặc Form Data | Được chốt từ dữ liệu biểu mẫu tại thời điểm gửi. |
| Giá trị đã nhận và lưu | Backend/cơ sở dữ liệu, rồi phản hồi | Phụ thuộc xác thực, chuẩn hóa và nghiệp vụ máy chủ. |

**`value` trong HTML nguồn không đồng nghĩa giá trị hiện tại sau khi chọn màu.** Đây là điểm quan trọng khi so sánh dữ liệu.

## 3. Giá trị màu cơ bản: `#rrggbb`

Để bảo đảm khả năng tương thích rộng và dễ kiểm tra, hãy bắt đầu với một màu sRGB **không trong suốt** theo dạng sáu chữ số thập lục phân:

~~~html
<label for="accent">Màu nhấn</label>
<input
  id="accent"
  name="accent"
  type="color"
  value="#1e90ff">
~~~

Cấu trúc `#RRGGBB` gồm ba kênh:

- `RR`: mức đỏ, từ `00` đến `ff`;
- `GG`: mức xanh lá, từ `00` đến `ff`;
- `BB`: mức xanh dương, từ `00` đến `ff`.

Mỗi cặp là một số trong hệ cơ số 16, tương ứng giá trị 0–255.

| Mã minh họa | Kênh R, G, B ở hệ 10 | Ý nghĩa gần đúng |
| --- | --- | --- |
| `#ff0000` | 255, 0, 0 | Đỏ. |
| `#00ff00` | 0, 255, 0 | Xanh lá. |
| `#0000ff` | 0, 0, 255 | Xanh dương. |
| `#ffffff` | 255, 255, 255 | Trắng. |
| `#000000` | 0, 0, 0 | Đen. |
| `#1e90ff` | 30, 144, 255 | Xanh dương sáng. |
| `#808080` | 128, 128, 128 | Xám trung bình. |

Để tính `#1e90ff`:

~~~text
1e (hex) = 1 × 16 + 14 = 30
90 (hex) = 9 × 16 +  0 = 144
ff (hex) = 15 × 16 + 15 = 255
~~~

Mã `#1e90ff` tương đương với ý tưởng màu `rgb(30 144 255)` trong không gian sRGB. **Tương đương về màu không có nghĩa chuỗi ký tự luôn giống nhau.**

### Giá trị mặc định khi thiếu hoặc không hợp lệ

Theo HTML hiện đại, `input type=color` luôn có một màu được chọn; người dùng không thể trực tiếp để giá trị rỗng theo cách một ô nhập văn bản rỗng. Khi `value` thiếu hoặc không phân tích được thành màu hợp lệ, điều khiển thường được chuẩn hóa về **đen đục**, và trong cấu hình tương thích cơ bản được biểu diễn là `#000000`.

~~~html
<!-- Không có value: trạng thái màu mặc định đen trong cấu hình cơ bản -->
<input type="color" name="foreground">

<!-- Không nên dùng: đây không phải màu CSS hợp lệ -->
<input type="color" name="accent" value="xanh-duong">
~~~

Nếu muốn biểu diễn “chưa chọn màu”, **đừng coi `value=""` là một lựa chọn trống đáng tin cậy**. Có thể dùng một checkbox hoặc radio riêng, chẳng hạn “Dùng màu mặc định” hay “Tùy chỉnh màu”, để mô hình hóa ý định nghiệp vụ đó.

### Tính năng hiện đại: không phải mọi giá trị đều bắt buộc là HEX

HTML Living Standard mô tả giá trị của điều khiển màu là **màu CSS được tuần tự hóa**. Các cú pháp màu như `rgb()`, `hsl()`, `oklab()` hoặc màu với alpha có thể được chấp nhận/chuẩn hóa tùy cấu hình và mức hỗ trợ của trình duyệt.

Với cấu hình mặc định `limited-srgb` và **không có thuộc tính `alpha`**, chuẩn dùng cách tuần tự hóa tương thích kiểu `#rrggbb`. Tuy nhiên, **không được suy rộng** rằng mọi trình duyệt, mọi `colorspace` và mọi chế độ alpha đều trả đúng bảy ký tự HEX.

Trong bài này, các ví dụ GET/POST và regex phía server **cố ý giới hạn vào màu sRGB sáu chữ số không có alpha**. Đây là một **quy tắc hợp đồng dữ liệu của ví dụ**, không phải giới hạn vĩnh viễn của chuẩn HTML.

## 4. Chọn màu, gửi GET và đọc giá trị trong URL

Đây là thí nghiệm đơn giản nhất để đối chiếu màu đã chọn với dữ liệu mà trình duyệt gửi, kể cả khi **không có JavaScript**.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thử gửi màu bằng GET</title>
  </head>
  <body>
    <main>
      <h1>Thử gửi màu</h1>
      <p>Chọn màu rồi nhấn Gửi. Quan sát query trên thanh địa chỉ.</p>

      <form action="" method="get">
        <label for="sample-color">Màu bạn chọn</label>
        <input
          id="sample-color"
          type="color"
          name="color"
          value="#1e90ff">
        <button type="submit">Gửi màu</button>
      </form>
    </main>
  </body>
</html>
~~~

Khi biểu mẫu có `action=""` và `method="get"`, yêu cầu thường được gửi về URL của tài liệu hiện tại, với query chứa giá trị màu. Nếu điều khiển đang chọn màu `#ff8800`, URL có thể có dạng:

~~~text
https://example.org/thu-mau?color=%23ff8800
~~~

**Vì sao là `%23` mà không phải `#`?** Dấu `#` là ký tự đặc biệt dùng mở phần *fragment* của URL. Khi nằm trong một giá trị query, nó phải được mã hóa thành `%23`. Trình duyệt mã hóa dữ liệu biểu mẫu và phía máy chủ sẽ giải mã thành chuỗi màu:

~~~text
Tên trường: color
Giá trị đã giải mã: #ff8800
~~~

Nếu HTML này chỉ được mở như tệp tĩnh hoặc trên máy chủ không có logic xử lý query, **thanh địa chỉ vẫn là bằng chứng gửi GET**, nhưng trang **không tự thay một ô xem trước riêng** theo query. Muốn trang phản hồi hiện mã màu và mẫu màu ứng với giá trị đã gửi, cần backend (mục 6) hoặc lớp xử lý JavaScript tùy chọn.

### Chu trình kiểm tra bằng DevTools

1. Tải trang HTML ở URL bạn kiểm soát.
2. Mở DevTools → **Network**; bật giữ log nếu việc điều hướng làm mất bản ghi.
3. Chọn một màu khác với `#1e90ff` bằng picker.
4. Nhấn **Gửi màu**.
5. Xem Request URL: có tham số `color` không?
6. So sánh query đã mã hóa (`%23...`) với giá trị giải mã (`#...`).
7. Kiểm tra phản hồi: có mã HTTP `200`, `404` hoặc lỗi mạng? Mã trạng thái là vấn đề **riêng** so với giá trị màu trong request.

Khi chạy ví dụ với một trang tĩnh, phần **điều hướng GET** có thể hoạt động mà không có kết quả ứng dụng. Đây vẫn là một phép thử tốt để xác nhận **dữ liệu được gửi từ điều khiển**, không phải bằng chứng màu đã được lưu ở server.

## 5. Gửi POST: dữ liệu đi trong thân yêu cầu

Khi lưu một màu cấu hình, `POST` thường phù hợp hơn `GET` vì hành động có thể thay đổi dữ liệu máy chủ.

~~~html
<form action="/cai-dat/giao-dien" method="post">
  <label for="theme-color">Màu chủ đạo</label>
  <input
    id="theme-color"
    name="theme_color"
    type="color"
    value="#2563eb">

  <button type="submit">Lưu màu giao diện</button>
</form>
~~~

Ví dụ chọn màu `#f97316`, trình duyệt có thể gửi:

~~~http
POST /cai-dat/giao-dien HTTP/1.1
Content-Type: application/x-www-form-urlencoded

theme_color=%23f97316
~~~

Đoạn trên chỉ minh họa phần cốt lõi của yêu cầu; yêu cầu HTTP thật còn có các header khác. Dấu `#` được mã hóa thành `%23` trong payload kiểu `application/x-www-form-urlencoded`, giống nguyên tắc khi gửi GET.

Điểm khác biệt:

| Đặc điểm | GET | POST |
| --- | --- | --- |
| Vị trí dữ liệu biểu mẫu thông thường | Query string của URL. | Phần thân yêu cầu. |
| Dễ chia sẻ URL chứa màu? | Có, phù hợp thử nghiệm và bộ lọc. | Không hiển thị trong URL mặc định. |
| Dùng cho thao tác thay đổi cấu hình trên server? | Không nên. | Phù hợp hơn khi có kiểm tra quyền và xử lý backend. |
| Có cần `name`? | Có. | Có. |
| Có cần backend nhận yêu cầu? | Có nếu muốn xử lý và hiển thị kết quả động. | Có nếu muốn lưu và phản hồi kết quả. |
| POST có tự bảo mật không? | — | Không; vẫn cần HTTPS, xác thực, ủy quyền, CSRF protection tùy ngữ cảnh. |

Với HTML gốc, `GET`/`POST` tự hoạt động mà không cần `fetch()`. **Không dùng `onclick` để tự nối URL màu** khi cơ chế biểu mẫu đã giải quyết đúng yêu cầu.

## 6. Đối chiếu màu thực sự đã gửi với màu trên trang kết quả

Để xác nhận “chọn màu A và máy chủ nhận đúng A”, cần thiết kế **hợp đồng dữ liệu**:

1. Trình duyệt gửi `theme_color` với một chuỗi màu.
2. Máy chủ đọc đúng trường, không nhầm với giá trị mặc định trong template.
3. Máy chủ **xác thực và chuẩn hóa** chuỗi nhận được.
4. Máy chủ trả lại giá trị đã chấp nhận ở dạng **văn bản** và sử dụng chính giá trị đó tạo **mẫu màu**.
5. Người dùng có thể kiểm tra mã hiển thị và mẫu màu, không chỉ dựa vào cảm nhận một sắc độ.

Ví dụ server đã nhận và chấp nhận `#f97316`. Một trang kết quả có thể có HTML sau:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đã lưu màu giao diện</title>
  </head>
  <body>
    <main>
      <h1>Đã lưu màu giao diện</h1>
      <p>
        Mã màu máy chủ đã nhận:
        <output>#f97316</output>
      </p>

      <figure>
        <div
          style="width: 10rem; height: 5rem;
                 border: 1px solid #555;
                 background-color: #f97316;">
        </div>
        <figcaption>
          Mẫu màu đã xác nhận: #f97316.
        </figcaption>
      </figure>

      <p>
        <a href="/cai-dat/giao-dien">
          Quay lại chỉnh màu
        </a>
      </p>
    </main>
  </body>
</html>
~~~

**Đây là ví dụ phản hồi có dữ liệu cụ thể sau khi server xử lý**, không phải một tệp tĩnh có khả năng đọc tự động giá trị POST. Cả chữ `#f97316` và giá trị `background-color: #f97316` cần được sinh **từ cùng giá trị đã xác thực**, tránh trường hợp chữ được cập nhật nhưng mẫu màu vẫn là giá trị cũ.

Nếu CSS bị chặn, hình chữ nhật có thể mất nền màu, nhưng nội dung **“Mã màu máy chủ đã nhận: #f97316”** vẫn tồn tại. Đây là yêu cầu quan trọng của thiết kế chịu lỗi: **không truyền đạt lựa chọn chỉ bằng màu**.

### 6.1. Máy chủ không được chèn thẳng chuỗi người dùng vào CSS

Ví dụ người dùng gửi chuỗi bất thường hoặc sửa request bằng công cụ ngoài. Không được nhận mọi chuỗi như thể đó là mã màu an toàn để gắn vào thuộc tính `style`.

Với ví dụ **HEX sRGB sáu chữ số không có alpha**, bạn có thể dùng quy tắc kiểm tra chặt:

~~~js
function normalizeSimpleHex(raw) {
  if (typeof raw !== "string") return null;

  const color = raw.trim();
  if (!/^#[0-9a-fA-F]{6}$/.test(color)) {
    return null;
  }

  return color.toLowerCase();
}

console.log(normalizeSimpleHex("#F97316")); // "#f97316"
console.log(normalizeSimpleHex("red"));     // null
console.log(normalizeSimpleHex("#12345"));  // null
~~~

Đây là **hàm minh họa logic kiểm tra** có thể dùng trong backend JavaScript hoặc khi viết kiểm thử; nó **không tự tạo route HTTP**. Backend cần xử lý thêm quyền cập nhật cấu hình, giới hạn độ dài request, bảo vệ CSRF ở ứng dụng dùng phiên, lưu trữ, và xuất dữ liệu đúng ngữ cảnh HTML.

Sau khi được xác thực đúng `^#[0-9a-fA-F]{6}$`, một chuỗi màu không thể chứa dấu nháy hoặc dấu chấm phẩy để thoát khỏi vị trí CSS dự kiến. Nhưng **đừng suy rộng quy tắc regex này** cho tất cả màu CSS hiện đại, vì `rgb()`, `hsl()`, alpha hoặc Display P3 có cú pháp khác.

### 6.2. Hợp đồng dữ liệu và thông báo lỗi

Một server hợp lý có thể:

- Trả **thành công** khi nhận màu đáp ứng quy tắc, lưu và hiển thị lại mã đã nhận.
- Trả lỗi có thể hiểu được khi màu không hợp lệ, ví dụ “Màu phải có dạng #rrggbb, gồm sáu chữ số 0–9 hoặc a–f”.
- Giữ liên kết quay lại biểu mẫu để người dùng sửa.
- Không âm thầm thay một giá trị không hợp lệ thành màu khác rồi báo “Đã lưu” nếu nghiệp vụ yêu cầu xác nhận đúng lựa chọn.
- Nếu ứng dụng chấp nhận màu CSS rộng hơn, xây bộ phân tích/chuẩn hóa đáng tin cậy thay cho regex sáu chữ số, và kiểm thử môi trường hỗ trợ tương ứng.

**Giá trị hiển thị ở trang xác nhận là giá trị server chấp nhận**, có thể đã được chuẩn hóa. Trong cấu hình HEX cơ bản, `#F97316` và `#f97316` có cùng các kênh màu; khác biệt chữ hoa/thường không có nghĩa server nhận sai màu.

## 7. Vì sao màu đang thấy có thể khác mã màu người dùng mong đợi?

Có vài tình huống cần phân biệt:

### 7.1. Thuộc tính `value` ban đầu khác giá trị hiện tại

~~~html
<input
  id="picker"
  name="accent"
  type="color"
  value="#ff0000">
~~~

Người dùng mở trình chọn và chuyển sang màu xanh `#0000ff`. Nếu kiểm tra **mã HTML nguồn**, vẫn thấy `value="#ff0000"`. Nhưng tại thời điểm gửi, điều khiển có thể mang **giá trị hiện tại** `#0000ff`.

Một ví dụ đọc DOM:

~~~js
const picker = document.getElementById("picker");

console.log(picker.getAttribute("value")); // mặc định từ HTML
console.log(picker.defaultValue);          // mặc định của điều khiển
console.log(picker.value);                 // lựa chọn hiện tại
~~~

Không phải mọi chuỗi trên luôn khác nhau; trước khi tương tác, chúng có thể tương đương. Sau khi chọn màu, `.value` phản ánh lựa chọn mới, còn `getAttribute("value")` và `defaultValue` thường phản ánh giá trị mặc định cho tới khi tác giả thay thuộc tính.

**Đừng lấy `getAttribute("value")` làm bằng chứng giá trị đã gửi.** Hãy xem `FormData` hoặc payload trong Network.

### 7.2. Một mẫu màu riêng không tự cập nhật

~~~html
<label for="swatch-example">Màu nhấn</label>
<input
  id="swatch-example"
  name="accent"
  type="color"
  value="#1e90ff">

<div style="background-color: #1e90ff">
  Xem trước cố định
</div>
~~~

Khi người dùng chọn màu khác, **input tự đổi lựa chọn**, nhưng `<div>` không tự đổi nền. Giá trị `background-color` trên `div` được viết cứng trong HTML; không có cơ chế HTML gốc bắt nó nghe sự kiện của input.

Tương tự, một `<output>` chỉ có nội dung mặc định không tự thay chuỗi hiển thị theo input:

~~~html
<label for="selected">Màu</label>
<input id="selected" name="color" type="color" value="#1e90ff">
<output for="selected">#1e90ff</output>
~~~

`for` trên `output` giúp biểu đạt quan hệ giữa giá trị đầu ra và điều khiển, **không tự làm phép tính hoặc tự đồng bộ giá trị**. Muốn thay văn bản và swatch theo thời gian thực, cần JavaScript hoặc một thiết kế khác. Nếu không có JS, hãy để input hiển thị lựa chọn và **xác nhận giá trị bằng trang server trả về sau khi gửi**.

### 7.3. Cùng một màu nhưng khác cách viết

| Giá trị A | Giá trị B | Ghi chú |
| --- | --- | --- |
| `#FF0000` | `#ff0000` | Chỉ khác chữ hoa/thường; biểu diễn cùng màu đỏ. |
| `#ff0000` | `rgb(255 0 0)` | Mô tả cùng màu sRGB đục. |
| `#f00` | `#ff0000` | Cú pháp HEX rút gọn của CSS; đầu vào hỗ trợ có thể được chuẩn hóa. |
| `#ff0000` | `#ff000080` | **Không giống nhau** nếu alpha được hỗ trợ: ví dụ thứ hai có độ trong suốt. |
| `color(display-p3 1 0 0)` | `#ff0000` | **Không được mặc định coi bằng nhau**: khác không gian màu. |

Đừng chỉ so sánh chuỗi ký tự một cách máy móc nếu ứng dụng cho phép nhiều cú pháp CSS. Với bài thực hành cơ bản, thống nhất **một cách chuẩn hóa** `#rrggbb` giúp đối chiếu đơn giản và tránh mơ hồ.

### 7.4. Alpha và màu nền phía sau

Khi màu có độ trong suốt, sắc độ **nhìn thấy** không chỉ phụ thuộc màu nguồn mà còn phụ thuộc nền phía sau. Ví dụ màu đỏ có alpha khoảng 50% đặt trên nền trắng trông khác khi đặt trên nền đen.

Nếu ứng dụng cho phép alpha, muốn đối chiếu màu cần ghi rõ:

- Màu được chọn, bao gồm thành phần alpha;
- Nền mà màu được pha lên;
- Không gian màu và cách quy đổi/hiển thị.

Với ví dụ không có alpha trong bài, giá trị `#rrggbb` đại diện một màu đục nên loại bỏ được một nguyên nhân gây khác biệt.

### 7.5. Gamut, thiết bị và điều kiện hiển thị

Ngay cả khi chuỗi dữ liệu giống nhau, màu người dùng **cảm nhận** có thể khác giữa màn hình hoặc trình duyệt do quản lý màu, độ sáng, profile màn hình, khả năng hiển thị gamut rộng, chế độ tăng tương phản hoặc các hiệu ứng CSS.

Vì vậy, kiểm tra theo **hai tầng**:

1. **Tầng dữ liệu:** giá trị input, request, server và CSS có cùng một màu được chuẩn hóa không?
2. **Tầng hiển thị:** giao diện có đủ tương phản, không bị che/cắt, và có thể nhận biết bằng văn bản không?

Không kết luận server gửi sai chỉ dựa vào ảnh chụp màn hình khi dữ liệu màu đã khớp.

## 8. Màu CSS hiện đại, `alpha` và `colorspace`

Theo HTML Living Standard, `type=color` có thể làm việc với các màu CSS hiện đại. Hai thuộc tính bổ sung đáng chú ý là:

- `alpha`: thuộc tính boolean cho phép điều khiển thành phần trong suốt, thay vì luôn giới hạn màu đục.
- `colorspace`: chọn không gian màu dùng để tuần tự hóa, với các trạng thái được mô tả là `limited-srgb` (mặc định) và `display-p3`.

Ví dụ minh họa cú pháp mở rộng:

~~~html
<label for="wide-color">Màu mở rộng</label>
<input
  id="wide-color"
  name="wide_color"
  type="color"
  colorspace="display-p3"
  alpha
  value="color(display-p3 0.8 0.25 0.1 / 0.6)">
~~~

**Đừng coi ví dụ này có khả năng hoạt động giống nhau trên mọi trình duyệt.** Tính năng `alpha` và `colorspace` có mức hỗ trợ hạn chế, kể cả khi `type=color` cơ bản được hỗ trợ rộng rãi. Trình duyệt chưa hỗ trợ có thể bỏ qua thuộc tính mở rộng, chuẩn hóa màu theo cách khác hoặc chỉ cho phép lựa chọn cơ bản.

### Phân biệt cấu hình

| Cấu hình | Giá trị/thao tác mong muốn | Khả năng tương thích |
| --- | --- | --- |
| `type="color" value="#1e90ff"` | Chọn một màu sRGB đục. | Lựa chọn cơ bản an toàn cho bài học. |
| `type="color" alpha` | Có thể chọn độ trong suốt. | Phải kiểm tra hỗ trợ. |
| `type="color" colorspace="display-p3"` | Sử dụng/tuần tự hóa màu Display P3. | Phải kiểm tra hỗ trợ và môi trường hiển thị. |
| `type="color" alpha colorspace="display-p3"` | Màu có alpha trong không gian mở rộng. | Không giả định có mặt trên mọi trình duyệt. |

Đối với dự án thật, cần xác định **hợp đồng backend** trước:

- Chỉ nhận `#rrggbb`, hay nhận cả `rgba()`/`color()`?
- Có chấp nhận alpha không?
- Dữ liệu lưu ở định dạng gốc hay chuẩn hóa về một màu/quy ước cố định?
- Nếu người dùng chọn màu vượt sRGB, ứng dụng cần giữ màu mở rộng hay chấp nhận chuyển đổi về sRGB?
- Khi công nghệ không hỗ trợ, có thông báo và lựa chọn tương đương dễ dùng không?

Nếu hệ thống chỉ lưu HEX sáu chữ số, **đừng bật alpha/Display P3 rồi âm thầm cắt thông tin**. Hoặc giới hạn điều khiển đầu vào, hoặc mở rộng hợp đồng dữ liệu/validation để giữ đúng ý định người dùng.

### `required` và một số thuộc tính không áp dụng

Trong trạng thái màu của HTML, luôn có một màu được chọn; các thuộc tính thông thường như `required`, `placeholder`, `pattern`, `min`, `max`, `maxlength`, `readonly` **không áp dụng** theo cách của điều khiển văn bản. Nếu muốn người dùng chủ động xác nhận thay vì chấp nhận mặc định, hãy mô hình hóa yêu cầu bằng nhãn hướng dẫn và một trường lựa chọn phù hợp khác, hoặc xác nhận nghiệp vụ trên server.

Đặc biệt:

~~~html
<!-- Không dùng required để hiểu là "ban đầu chưa chọn màu" -->
<input type="color" name="accent" required value="#000000">
~~~

Ở đây **đen là màu hợp lệ**, không phải dấu hiệu người dùng chưa lựa chọn. Nếu màu đen là lựa chọn thật thì server phải chấp nhận khi đúng nghiệp vụ.

## 9. Bổ sung xem trước trực tiếp bằng JavaScript mà vẫn giữ submit gốc

Một ứng dụng có thể cần hiển thị mã màu ngay khi người dùng đang chọn. JavaScript phù hợp để **tăng cường** trải nghiệm ấy, nhưng `<form>` vẫn cần hoạt động khi script bị chặn.

### HTML nền tảng

~~~html
<form action="/xem-mau" method="get">
  <label for="live-color">Chọn màu chủ đạo</label>
  <input
    id="live-color"
    name="color"
    type="color"
    value="#1e90ff">

  <p>
    Màu đang xem trước:
    <output id="live-code" for="live-color">#1e90ff</output>
  </p>

  <div
    id="live-swatch"
    aria-hidden="true"
    style="width: 10rem; height: 4rem;
           border: 1px solid #555;
           background-color: #1e90ff;">
  </div>

  <p id="no-js-note">
    Nếu màu xem trước không thay đổi, hãy nhấn
    “Xác nhận màu” để xem giá trị ở trang kết quả.
  </p>

  <button type="submit">Xác nhận màu</button>
</form>
~~~

Ở cấu trúc này:

- Có nhãn và nút submit thật.
- `<output>` hiển thị **giá trị mặc định** trước khi JS chạy; không tự cập nhật khi không có JS.
- `aria-hidden="true"` áp lên **hình khối màu trang trí**, không áp lên mã màu hoặc label; người đọc màn hình vẫn có chữ ở `<output>`.
- Văn bản hướng dẫn không hứa rằng màu xem trước sẽ luôn đổi nếu JS chưa tải.
- Người dùng có thể tiếp tục gửi GET để xem chính xác màu đã chọn trên trang kết quả.

### JavaScript tăng cường

~~~html
<script>
  const colorInput = document.getElementById("live-color");
  const colorCode = document.getElementById("live-code");
  const colorSwatch = document.getElementById("live-swatch");

  function updateColorPreview() {
    const current = colorInput.value;

    colorCode.textContent = current;
    colorSwatch.style.backgroundColor = current;
  }

  colorInput.addEventListener("input", updateColorPreview);
  colorInput.addEventListener("change", updateColorPreview);
  updateColorPreview();
</script>
~~~

- Sự kiện `input` thường xảy ra trong quá trình thay đổi lựa chọn; `change` thường xảy ra khi lựa chọn được chốt, theo cơ chế điều khiển của trình duyệt.
- `colorInput.value` đọc **giá trị hiện tại**.
- `textContent` đặt mã màu thành văn bản, không phân tích như HTML.
- `style.backgroundColor` cập nhật mẫu màu xem trước từ cùng giá trị.
- `updateColorPreview()` ở cuối giúp đồng bộ lại sau khi script khởi tạo nếu giá trị thực tế khác mặc định.

Đây là ví dụ **tăng cường** chứ không phải cơ chế gửi. Nó **không có `preventDefault()`**; biểu mẫu vẫn được gửi bằng GET khi nhấn nút.

**Lưu ý về công nghệ hỗ trợ:** Không nên tự động biến mọi thay đổi nhỏ trong picker thành một thông báo live region liên tục. Có thể khiến người dùng nghe quá nhiều thông báo khi họ kéo/điều chỉnh màu. Hãy ưu tiên tên trường rõ ràng, mã màu bằng chữ và phản hồi xác nhận sau khi gửi.

## 10. Kiểm tra ngay trước khi gửi bằng `FormData`

JavaScript có thể giúp lập trình viên kiểm tra giá trị trong tập dữ liệu biểu mẫu, **không cần thay luồng gửi gốc**:

~~~html
<form id="inspect-form" action="/xem-mau" method="get">
  <label for="inspect-color">Màu cần gửi</label>
  <input
    id="inspect-color"
    name="color"
    type="color"
    value="#1e90ff">

  <button type="submit">Gửi để xem kết quả</button>
</form>

<script>
  const form = document.getElementById("inspect-form");
  const picker = document.getElementById("inspect-color");

  form.addEventListener("submit", () => {
    const data = new FormData(form);

    console.log("Giá trị hiện tại:", picker.value);
    console.log("Giá trị sắp gửi:", data.get("color"));

    // Không gọi preventDefault(): form vẫn gửi theo HTML.
  });
</script>
~~~

Khi form được submit bình thường, hai dòng Console trên nên thể hiện cùng lựa chọn màu trong ví dụ, vì trường:

- có `name="color"`;
- không bị `disabled`;
- nằm trong form;
- có giá trị hiện tại được trình duyệt quản lý.

**`FormData` cho biết dữ liệu tại thời điểm mã đọc**, không chứng minh máy chủ đã nhận hoặc lưu thành công. Để xác minh cuối cùng, cần xem **Network** và **phản hồi backend**.

### Khi `FormData` và input không như mong đợi

| Hiện tượng | Nguyên nhân có thể |
| --- | --- |
| `picker.value` có màu nhưng `data.get("color")` trả `null`. | Thiếu `name`, trường không thuộc form, bị `disabled` hoặc tên trường khác. |
| `data.get("color")` ra giá trị cũ so với ảnh swatch của tác giả. | Mẫu xem trước riêng chưa được đồng bộ hoặc script cập nhật sai phần tử. |
| Dữ liệu GET hiển thị `%23` thay vì `#`. | URL đang hiển thị dạng percent-encoding; không phải lỗi dữ liệu. |
| `getAttribute("value")` khác `picker.value`. | Giá trị mặc định khác giá trị người dùng đã chọn. |
| Mã nhận ở backend bị đổi định dạng. | Có thể có bước chuẩn hóa/đổi không gian màu, hoặc lỗi xử lý ở server. |
| Mã màu chính xác nhưng nhìn khác trên màn hình. | Cần kiểm tra CSS, alpha, màu nền, profile màn hình và gamut. |

Nếu dùng nhiều điều khiển có cùng `name="color"`, `FormData.get("color")` chỉ lấy một giá trị đầu tiên; cần dùng `getAll("color")` để xem mọi giá trị. Với biểu mẫu chỉ chọn **một** màu, hãy đặt một tên trường rõ ràng, không tạo nhiều điều khiển trùng tên ngoài chủ đích.

## 11. Khả năng tiếp cận: không dựa duy nhất vào sắc màu

### 11.1. Label, hướng dẫn và bàn phím

~~~html
<label for="alert-color">Màu đánh dấu thông báo</label>
<p id="alert-help">
  Hãy chọn màu đủ nổi bật trên nền giao diện.
  Mã màu sẽ được xác nhận sau khi gửi.
</p>
<input
  id="alert-color"
  name="alert_color"
  type="color"
  value="#dc2626"
  aria-describedby="alert-help">
~~~

Nhãn cho biết **mục đích** của màu. Mô tả bằng `aria-describedby` cung cấp ngữ cảnh, không dùng `aria-label` để thay thế khi đã có nhãn hiển thị rõ.

Trình chọn màu của từng hệ điều hành/trình duyệt có thể được điều khiển bằng chuột, bàn phím hoặc hỗ trợ nhập ký tự, nhưng cách thao tác cụ thể khác nhau. Hãy **thử Tab, Enter, phím mũi tên và Escape** trên môi trường mục tiêu, tránh hứa tất cả phím hoạt động giống nhau ở mọi hệ điều hành.

### 11.2. Không chỉ dùng màu để biểu thị thông điệp

Ví dụ chưa tốt:

~~~html
<p style="color: red">●</p>
~~~

Một chấm đỏ không giải thích được đây là “Lỗi xác thực”, “Cảnh báo hệ thống” hay chỉ là trang trí. Sửa bằng văn bản có nghĩa:

~~~html
<p>
  <strong>Cảnh báo:</strong>
  Màu nhấn hiện tại chưa đủ độ tương phản với nền.
</p>
~~~

Nếu dùng hình vuông mẫu màu, hãy hiển thị **mã màu bằng chữ**. Khi CSS bị lỗi hoặc thiết bị không phân biệt được màu, người dùng vẫn có thông tin.

### 11.3. Độ tương phản là bước kiểm tra riêng

Chọn được mã màu hợp lệ không có nghĩa màu đó phù hợp làm chữ hoặc biểu tượng. Độ tương phản phụ thuộc **màu tiền cảnh và nền**.

Ví dụ:

- Màu chữ `#ffffff` trên nền `#ffffff` không thể đọc được dù cả hai giá trị đều hợp lệ.
- `#1e90ff` có thể dùng để tô nền trang trí nhưng không tự bảo đảm đủ tương phản cho mọi cỡ chữ.
- Màu có alpha phải được pha lên nền thực tế trước khi đánh giá tương phản.

Khi cho người dùng chọn màu chữ, màu biểu tượng hoặc màu nền, ứng dụng nên **kiểm tra tương phản** với các thành phần liên quan. Các tiêu chí WCAG thông dụng yêu cầu ít nhất **4,5:1 cho văn bản thông thường**, **3:1 cho văn bản lớn** ở mức AA, và **3:1 cho một số thành phần phi văn bản mang thông tin**. Đừng coi bộ chọn màu là công cụ tự động bảo đảm khả năng tiếp cận.

Nếu cần chặn một lựa chọn không đủ tương phản, backend nên xác minh theo mô hình màu và ngữ cảnh thiết kế ứng dụng, đồng thời giải thích lý do, không chỉ đổi màu âm thầm.

### 11.4. Không mặc định phông hoặc ảnh xem trước là nội dung duy nhất

Khi cần xem bảng màu, thêm:

- Tên màu theo ngữ cảnh (ví dụ “Màu nhấn”, “Màu nền”);
- Mã đã chọn hoặc thông tin tương đương;
- Mẫu màu có đường viền nếu có thể trùng màu nền;
- Hướng dẫn khi khác biệt màu khó nhận ra;
- Xác nhận server về giá trị đã lưu.

Không yêu cầu người dùng phải nhận biết bằng mắt chính xác cùng một sắc độ trên mọi thiết bị mới sử dụng được biểu mẫu.

## 12. Các lỗi thường gặp và cách sửa

### Lỗi 1 — Quên `name`

~~~html
<form action="/xem-mau" method="get">
  <label for="missing-name">Màu</label>
  <input id="missing-name" type="color" value="#0088cc">
  <button type="submit">Gửi</button>
</form>
~~~

Trường có `id` để gắn nhãn nhưng **không có `name` để gửi**. Sửa thành `name="color"` hoặc tên mà backend mong đợi.

### Lỗi 2 — Chỉ đọc `getAttribute("value")` sau khi người dùng chọn màu

`getAttribute("value")` phản ánh giá trị mặc định từ thuộc tính trong DOM, không phải lựa chọn hiện tại mà trình duyệt sẽ gửi sau tương tác. Khi cần kiểm tra lúc gửi, đọc `input.value`/`FormData` hoặc Network.

### Lỗi 3 — Mã màu trong `output` vẫn giữ giá trị cũ

`<output>` với `for` **không tự tính hay cập nhật** khi input thay đổi. Nếu muốn cập nhật tức thời, thêm JS; nếu không, hiển thị giá trị được server xác nhận sau khi gửi.

### Lỗi 4 — Đọc `%23ff8800` là màu sai

`%23` là biểu diễn đã mã hóa của `#` trong URL/form encoding. So sánh giá trị **sau giải mã** ở phía backend.

### Lỗi 5 — Dùng `required` để bắt buộc “người dùng phải chọn”

Với color input, luôn có một màu. Không có trạng thái rỗng để bắt người dùng chọn như với text. Nếu nghiệp vụ cần xác nhận chủ động, thêm một trường lựa chọn/xác nhận riêng phù hợp.

### Lỗi 6 — Dùng HEX sáu chữ số nhưng lại cho phép alpha

Khi bật `alpha` hoặc `colorspace="display-p3"`, giá trị có thể không còn theo quy ước `#rrggbb`. Backend regex sáu chữ số có thể từ chối lựa chọn hợp lệ trong cấu hình mở rộng. Thống nhất giao thức trước.

### Lỗi 7 — Coi mọi hệ điều hành hiển thị cùng picker

Giao diện chọn màu là do trình duyệt và hệ điều hành quyết định. Có nơi cho nhập HEX trực tiếp, nơi dùng bánh xe màu hoặc dialog riêng. Không viết hướng dẫn phụ thuộc vào một ảnh chụp cụ thể nếu không có phương án thay thế.

### Lỗi 8 — Chỉ hiển thị một ô có màu sau khi gửi

Nếu mẫu màu trắng nằm trên nền trắng hoặc CSS không tải, người dùng không còn biết màu gì đã lưu. Luôn hiển thị **mã màu bằng văn bản** cùng mẫu màu.

### Lỗi 9 — Dùng dữ liệu người dùng chưa xác thực trong `style`

Không chèn query string thẳng vào HTML/CSS mà chưa kiểm tra. Với ví dụ cơ bản, chỉ chấp nhận định dạng HEX sáu chữ số và escape đầu ra đúng ngữ cảnh.

### Lỗi 10 — Tự gọi `fetch()` mà quên gửi form gốc

Nếu nút chỉ có `onclick` hoặc script luôn `preventDefault()` rồi gặp lỗi, người dùng có thể mất khả năng gửi màu. Đặt `<form action=... method=...>` và nút `type="submit"` thật; JS chỉ tăng cường.

### Lỗi 11 — Coi giá trị đã gửi là đã lưu thành công

Request xuất hiện trong Network không chứng minh backend đã chấp nhận hay ghi dữ liệu. Cần đọc phản hồi và trạng thái kết quả, kiểm tra server logic và xử lý lỗi.

### Lỗi 12 — So sánh ảnh chụp màn hình thay vì dữ liệu

Cùng một mã có thể trông khác vì màu nền, màn hình hoặc không gian màu. Kiểm tra chuỗi giá trị và cấu hình vẽ trước, rồi mới xem vấn đề hiển thị.

## 13. Quy trình kiểm thử thực tế

### 13.1. Kiểm tra trường nhập

1. Mở trang và xác nhận nhãn `Màu chủ đạo` gắn đúng với input.
2. Kiểm tra màu mặc định được thể hiện.
3. Dùng bàn phím để thử mở và chỉnh màu trong môi trường mục tiêu.
4. Chọn màu **khác hẳn mặc định**, ví dụ chuyển từ xanh `#1e90ff` sang cam `#ff8800`.
5. Xem DevTools → Elements: thuộc tính `value` ban đầu có thể vẫn là màu xanh.
6. Trong Console, đọc `document.getElementById("...").value` để xem **giá trị hiện tại**, không nhầm với giá trị mặc định.

### 13.2. Kiểm tra yêu cầu gửi

1. Mở DevTools → Network, bật Preserve log nếu cần.
2. Gửi biểu mẫu bằng nút thật.
3. Với GET, xem URL có query tham số tương ứng và `#` đã được mã hóa thành `%23`.
4. Với POST, xem phần **Form Data/Payload** để tìm tên trường và giá trị.
5. Đảm bảo chỉ có một trường màu với đúng `name` nếu backend mong một giá trị.
6. Xem phản hồi từ máy chủ, không dừng ở việc request đã rời trình duyệt.

### 13.3. Kiểm tra đối chiếu ở trang kết quả

1. Máy chủ có trả mã màu đã chấp nhận bằng văn bản không?
2. Mẫu màu có được tạo từ **đúng cùng giá trị** đó không?
3. Có vô tình sử dụng mặc định trong HTML template thay vì dữ liệu được gửi không?
4. Mã khác chữ hoa/thường nhưng tương đương có được xử lý nhất quán không?
5. Nếu đầu vào không hợp lệ, server có báo lỗi và không lưu tùy tiện không?
6. Khi CSS không tải, người dùng vẫn đọc được màu đã lưu không?

### 13.4. Kiểm tra khi tài nguyên gặp lỗi

| Tình huống | Điều kỳ vọng |
| --- | --- |
| Không có JavaScript | Input color gốc vẫn cho chọn và gửi; không có live preview riêng nếu tác giả không có cơ chế thay thế. |
| CSS ngoài tải thất bại | Nhãn, trình chọn màu, nút gửi và văn bản kết quả còn trong HTML. |
| Route GET/POST chưa triển khai | Có thể gửi nhưng nhận lỗi HTTP hoặc trang không xử lý; phải triển khai backend. |
| Giá trị màu bị sửa bằng request ngoài trình duyệt | Backend kiểm tra lại, không tin client. |
| Trình duyệt không hỗ trợ alpha/Display P3 | Phải kiểm tra khả năng chọn/tuần tự hóa, không dựa vào tính năng mở rộng. |
| Màn hình có gamut/thiết lập màu khác | Giá trị dữ liệu có thể khớp trong khi cảm nhận màu khác. |
| JavaScript live preview lỗi giữa chừng | Native color input và submit gốc vẫn dùng được. |

## 14. Thực hành

### Bài 1 — Biểu mẫu chọn màu không JavaScript

Tạo một trang HTML tiếng Việt có:

1. `<h1>` “Chọn màu cho hồ sơ”.
2. `<form action="/ho-so/xem-mau" method="get">`.
3. `<label>` gắn với `<input type="color">`.
4. `name="avatar_color"` và `value="#2563eb"`.
5. Nút `type="submit"` có tên “Xem màu”.
6. Một câu giải thích rằng máy chủ phải xử lý URL kết quả.

Sau khi chọn màu `#ff0000`, dự đoán query trên URL và giải thích ý nghĩa của `%23`.

### Bài 2 — Đọc giá trị mặc định và hiện tại

Cho:

~~~html
<input
  id="color-test"
  name="accent"
  type="color"
  value="#00ff00">
~~~

Người dùng thay màu thành `#ff0000`. Hãy điền kết quả **được kỳ vọng trong cấu hình HEX cơ bản**:

| Cách đọc | Giá trị kỳ vọng |
| --- | --- |
| `getAttribute("value")` | ? |
| `defaultValue` | ? |
| `value` | ? |
| `new FormData(form).get("accent")`, giả sử input thuộc form | ? |

Giải thích vì sao chỉ nhìn mã HTML nguồn có thể dẫn tới kết luận sai về giá trị sẽ gửi.

### Bài 3 — Phát hiện lệch giữa swatch và giá trị đã gửi

Cho:

~~~html
<form action="/xem-mau" method="get">
  <label for="chosen">Chọn màu</label>
  <input
    id="chosen"
    type="color"
    name="color"
    value="#ff0000">

  <div style="background-color: #ff0000">
    Mẫu xem trước
  </div>

  <button type="submit">Gửi</button>
</form>
~~~

Người dùng chọn xanh `#0000ff` rồi nhấn gửi. Hãy trả lời:

1. Giá trị `color` trong request là gì?
2. Mẫu `div` còn màu gì trước khi điều hướng?
3. Sự khác biệt đó có chứng minh native input gửi sai không?
4. Nêu hai cách thiết kế đúng nếu muốn swatch ngoài input phản ánh lựa chọn.

### Bài 4 — Kiểm tra màu phía server

Backend chấp nhận màu sRGB HEX sáu chữ số. Hãy phân loại:

| Chuỗi nhận | Chấp nhận theo hợp đồng? |
| --- | --- |
| `#1e90ff` | ? |
| `#FF8800` | ? |
| `#fff` | ? |
| `#12345g` | ? |
| `rgb(255 0 0)` | ? |
| `color(display-p3 1 0 0)` | ? |

Vì sao một giá trị **có thể hợp lệ trong CSS hiện đại** vẫn bị từ chối theo hợp đồng HEX sáu chữ số này?

### Bài 5 — So sánh GET và POST

Viết hai biểu mẫu chọn màu với cùng `name="theme_color"` và `value="#8b5cf6"`:

- Biểu mẫu A dùng `GET /xem-mau` để xem kết quả.
- Biểu mẫu B dùng `POST /luu-mau` để lưu cấu hình.

Dự đoán vị trí giá trị trong request và mô tả cách máy chủ phản hồi trong từng trường hợp. Tại sao “đã gửi POST” không có nghĩa “đã lưu thành công”?

### Bài 6 — Live preview không làm hỏng gửi gốc

Dùng ví dụ ở mục 9, bổ sung JavaScript xử lý `input` hoặc `change` để cập nhật `<output>` và swatch. Sau đó:

1. Tắt JavaScript.
2. Kiểm tra native picker và nút submit còn dùng được.
3. Gửi màu để xem giá trị ở trang kết quả.
4. Tắt CSS và quan sát chữ mã màu có còn không.
5. Thử chọn màu trắng; vì sao swatch cần có đường viền và mã bằng văn bản?

### Bài 7 — Quyết định có nên hỗ trợ alpha/Display P3

Một hệ thống hiện lưu màu vào cột cơ sở dữ liệu chỉ nhận `#rrggbb`. Nhóm sản phẩm muốn bật `alpha` và `colorspace="display-p3"`.

Hãy nêu:

1. Rủi ro không khớp định dạng nào có thể xuất hiện?
2. Vì sao không thể giả định mọi người dùng đều có trình chọn màu mở rộng giống nhau?
3. Cần thay đổi gì ở backend, bộ kiểm tra, giao diện phản hồi và kiểm thử?
4. Nếu chưa thể thay đổi backend, bạn nên chọn cấu hình input nào trong bản đầu?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Với một biểu mẫu GET có `name="avatar_color"`, màu `#ff0000` có thể xuất hiện trên URL như `/ho-so/xem-mau?avatar_color=%23ff0000`. `%23` là mã URL cho `#`. Phần xử lý hiển thị mẫu màu cần backend hoặc cơ chế tương đương.

**Bài 2:** `getAttribute("value")` và `defaultValue` thường là `#00ff00` khi thuộc tính chưa bị thay đổi; `value` và `FormData.get("accent")` là `#ff0000` sau khi người dùng đổi và trường hợp lệ để gửi. HTML nguồn mô tả mặc định, không nhất thiết mô tả giá trị hiện tại.

**Bài 3:** (1) `#0000ff`; (2) `div` còn nền `#ff0000` vì style viết cứng; (3) không, native input vẫn gửi giá trị hiện tại; (4) cập nhật swatch qua JS khi input thay đổi, hoặc hiển thị lại giá trị đã xác thực bằng backend trên trang xác nhận sau khi gửi.

**Bài 4:** Chấp nhận `#1e90ff` và `#FF8800` (chuẩn hóa thành chữ thường). Từ chối `#fff`, `#12345g`, `rgb(255 0 0)` và `color(display-p3 1 0 0)` **theo hợp đồng ví dụ**. Các cú pháp như `#fff` hoặc `rgb()` có thể là màu CSS hợp lệ, nhưng không khớp quy tắc sáu chữ số.

**Bài 5:** GET đưa tham số màu lên query; POST đưa màu vào phần thân yêu cầu theo mã hóa biểu mẫu. Máy chủ phải xác thực và phản hồi đúng. Gửi POST không chứng minh server đã lưu, có thể trả lỗi hoặc bị từ chối quyền.

**Bài 6:** JavaScript chỉ tăng cường đồng bộ preview; khi JS không có, input color và form submit vẫn chạy bằng HTML. Chữ mã màu được trả ở trang kết quả vẫn đọc được nếu CSS lỗi. Swatch trắng trên nền trắng khó nhận biết nên cần đường viền và nhãn chữ.

**Bài 7:** Bật alpha/P3 có thể khiến giá trị gửi không còn là `#rrggbb`, làm backend từ chối hoặc làm mất alpha/gamut khi ép chuyển đổi. Cần xác định định dạng lưu, parser màu, quyền tương thích, thông báo, bảng kiểm và trình duyệt hỗ trợ. Nếu chưa thay đổi hợp đồng dữ liệu, nên giữ input color sRGB đục cơ bản và validate HEX sáu chữ số.

</details>

## Ghi nhớ

- `<input type="color">` là điều khiển chọn màu gốc; muốn gửi giá trị phải có `name` và nằm trong biểu mẫu phù hợp.
- **Giá trị mặc định `value` trong HTML khác với giá trị hiện tại `input.value`** sau khi người dùng tương tác. Trình duyệt gửi **giá trị hiện tại**.
- Trong cấu hình tương thích cơ bản, hãy dùng màu sRGB đục dạng `#rrggbb`; khi gửi biểu mẫu, dấu `#` có thể được mã hóa thành `%23`.
- **Màu đang nhìn thấy** trên input, **mẫu xem trước ngoài input** và **mã màu đã được server chấp nhận** không phải tự động là một. Dùng DOM/Network và trang xác nhận để đối chiếu.
- `<output>` và swatch riêng không tự cập nhật nếu thiếu cơ chế; JavaScript có thể làm live preview nhưng không nên chặn submit gốc.
- `alpha` và `colorspace` là khả năng mở rộng của HTML hiện đại với độ hỗ trợ chưa đồng nhất; backend và cơ chế xác nhận phải có hợp đồng dữ liệu rõ ràng.
- Luôn xác thực giá trị ở server, hiển thị mã bằng **văn bản** bên cạnh mẫu màu, kiểm tra tương phản và khả năng dùng khi CSS/JS lỗi.

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Color state (type=color)](https://html.spec.whatwg.org/multipage/input.html#color-state-(type=color))
- [WHATWG HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [MDN — input type=color](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/color)
- [MDN — HTMLInputElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/value)
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData)
- [MDN — CSS color value](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/color_value)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WCAG 2.2 — Contrast (Minimum)](https://www.w3.org/TR/WCAG22/#contrast-minimum)

