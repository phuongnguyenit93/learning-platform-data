# Khai báo bộ ký tự và sử dụng UTF-8

Một tài liệu HTML có thể chứa tiếng Việt, ký hiệu toán học, tên riêng từ nhiều ngôn ngữ và emoji. Để trình duyệt hiển thị đúng những ký tự đó, **các byte được lưu hoặc truyền đi phải được giải mã bằng đúng bộ mã**. Đối với trang web hiện đại, lựa chọn tiêu chuẩn là **UTF-8**.

Trong chương **Cấu trúc tài liệu** của mô-đun **WEB_HTML**, bài học này tập trung vào cách khai báo bộ ký tự trong phần `<head>`, phối hợp khai báo đó với cách lưu tệp và phản hồi HTTP, rồi kiểm tra lỗi khi chữ hiển thị sai. Đây là một phần của việc xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và có khả năng hiển thị ổn định trong quá trình trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên.

## 1. Phân biệt ký tự, Unicode và UTF-8

- **Ký tự** là đơn vị văn bản mà người đọc nhận ra, chẳng hạn `A`, `đ`, `ệ` hoặc `€`.
- **Unicode** gán mã định danh (code point) cho ký tự. Ví dụ, `đ` là `U+0111` và `ệ` là `U+1EC7`.
- **UTF-8** là cách mã hóa các code point Unicode thành chuỗi byte để lưu trong tệp hoặc gửi qua mạng. Một ký tự có thể chiếm từ một đến bốn byte.
- **Giải mã** là quá trình biến chuỗi byte trở lại thành ký tự. Nếu dùng sai bộ mã, văn bản có thể bị biến dạng dù tệp vẫn tồn tại và tải thành công.

Ví dụ, ký tự `đ` (`U+0111`) được mã hóa bằng UTF-8 thành hai byte `C4 91` (biểu diễn hệ thập lục phân). Nếu một chương trình diễn giải những byte này theo bộ mã khác, nó sẽ không tạo ra ký tự `đ` mong muốn.

Một cách gọi thông dụng là “font bị lỗi tiếng Việt”, nhưng cần phân biệt hai trường hợp: **giải mã sai byte** tạo ra chữ như `Tiáº¿ng Viá»‡t`, còn **font thiếu glyph** có thể tạo ô vuông hoặc hình thay thế dù văn bản Unicode đã được giải mã đúng. Hai lỗi này có cách xử lý khác nhau.

## 2. Đặt `<meta charset="utf-8">` ở đầu `<head>`

Trong HTML, cách khai báo bộ ký tự ngắn gọn và được khuyến nghị là:

```html
<meta charset="utf-8">
```

Đặt khai báo này **càng sớm càng tốt trong `<head>`**; toàn bộ phần tử khai báo phải nằm trong **1.024 byte đầu tiên của tài liệu HTML**. Nhờ vậy, trình duyệt có thể xác định bộ mã ngay khi đọc những byte đầu và hạn chế phải phân tích lại tài liệu.

Ví dụ một trang HTML hoàn chỉnh:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thông tin thư viện</title>
</head>
<body>
  <header>
    <h1>Thư viện cộng đồng</h1>
  </header>
  <main>
    <p>Đăng ký đọc sách miễn phí vào thứ Bảy.</p>
    <p>Phí trễ hạn: 5.000 ₫. Khu vực đọc: tầng 2.</p>
  </main>
</body>
</html>
```

Trong ví dụ:

- `<!doctype html>` cho biết đây là tài liệu HTML hiện đại.
- `lang="vi"` xác định ngôn ngữ nội dung là tiếng Việt, hữu ích cho công cụ đọc màn hình, phát âm và các công cụ xử lý ngôn ngữ. **`lang` không chọn bộ mã byte**.
- `<meta charset="utf-8">` chỉ rõ bộ mã để giải mã tài liệu, trong trường hợp trình duyệt cần dựa vào khai báo trong HTML.
- `<title>` chứa dấu tiếng Việt và `<body>` chứa `₫`; cả hai đều hiển thị đúng khi byte và bộ mã được xử lý nhất quán.

`<meta charset>` là **phần tử rỗng** nên không có thẻ đóng. Không đặt nó trong `<body>` hoặc phía sau một đoạn văn bản dài. Cũng không cần lặp nhiều thẻ khai báo charset hay kết hợp các khai báo mâu thuẫn như UTF-8 và ISO-8859-1 trong cùng trang.

## 3. Ba nơi phải thống nhất về UTF-8

Chỉ thêm thẻ `<meta>` không chuyển đổi byte của một tệp đã được lưu theo bộ mã khác. Khi triển khai trang, hãy đối chiếu cả ba nơi sau:

| Nơi kiểm tra | Thiết lập đúng | Vai trò |
| --- | --- | --- |
| **Tệp nguồn HTML** | Lưu tệp dưới dạng **UTF-8**, thường không có BOM | Quyết định các byte thực tế của chữ tiếng Việt trên đĩa. |
| **Trong HTML** | `<meta charset="utf-8">` ở đầu `<head>` | Cho trình duyệt khai báo bộ mã ngay trong tài liệu. |
| **Phản hồi HTTP** | `Content-Type: text/html; charset=utf-8` | Cho trình duyệt biết loại nội dung và bộ mã ở lớp truyền tải. |

Phản hồi của máy chủ có thể có dạng:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">...
```

Đây là minh họa cấu trúc phản hồi HTTP: các dòng header nằm trước phần thân HTML; dấu `...` chỉ nội dung được lược bớt. Cấu hình thực tế có thể đến từ web server, framework hoặc dịch vụ lưu trữ tĩnh.

**Khai báo HTTP và khai báo HTML nên cùng là UTF-8.** Khi header HTTP chỉ định charset, trình duyệt thường dựa vào thông tin đó trước khai báo `<meta>`; dấu BOM ở đầu luồng byte là một trường hợp có mức ưu tiên đặc biệt. Vì vậy, sửa duy nhất thẻ `<meta>` sẽ không giải quyết được trường hợp máy chủ vẫn trả `charset=windows-1252` hoặc `charset=iso-8859-1`.

**BOM (byte order mark)** là dấu byte đặc biệt có thể xuất hiện ở đầu tệp Unicode. UTF-8 không cần BOM để xác định thứ tự byte; lưu HTML theo **UTF-8 không BOM** giúp tránh những tương tác không cần thiết. Nếu có BOM UTF-8, trình duyệt vẫn có thể nhận diện bộ mã từ nó.

Lưu ý: mỗi tài nguyên được tải riêng (HTML, CSS, JavaScript, dữ liệu từ API) có byte và cách xử lý bộ mã riêng. Khai báo charset trong HTML không tự chuyển mã cho dữ liệu đã bị hỏng trong cơ sở dữ liệu, phản hồi API hoặc một tệp phụ trợ.

## 4. Trình duyệt xác định bộ mã khi nào?

Trình duyệt phải giải mã byte thành văn bản trước khi phân tích các thẻ HTML và tạo các nút DOM. Ở mức khái quát, nó có thể lấy tín hiệu về mã hóa từ:

1. **BOM** ở đầu dữ liệu, nếu có và hợp lệ.
2. **Thông tin truyền tải**, ví dụ tham số `charset` trong header HTTP `Content-Type`.
3. **Khai báo trong HTML**, ví dụ `<meta charset="utf-8">` được phát hiện sớm.
4. **Cơ chế dự phòng** khi không có thông tin đáng tin cậy; không nên xây dựng website phụ thuộc vào bước này.

Việc phát hiện khai báo quá muộn có thể buộc trình duyệt điều chỉnh cách giải mã và phân tích lại. Đặt `<meta charset="utf-8">` ngay sau `<head>` giúp bộ phân tích HTML tìm thấy khai báo sớm, kể cả khi kết nối mạng chậm và trang được truyền về theo từng phần.

Nhưng nếu văn bản đã bị chuyển mã sai **trước khi** HTML được gửi đi, DOM chỉ nhận chuỗi ký tự sai đó. Trình duyệt không thể khôi phục chắc chắn nội dung gốc bằng cách thêm `<meta>`.

## 5. Nhận biết và xử lý lỗi tiếng Việt

| Biểu hiện | Khả năng thường gặp | Cần kiểm tra |
| --- | --- | --- |
| `Tiáº¿ng Viá»‡t` thay vì `Tiếng Việt` | Byte UTF-8 bị giải mã theo một bộ mã khác | Charset trong HTTP, `<meta>`, bộ mã tệp nguồn. |
| Ký tự `�` xuất hiện trong từ | Chuỗi byte không hợp lệ đối với bộ giải mã đang dùng, hoặc dữ liệu đã bị thay thế khi xử lý | Byte nguồn, các bước chuyển mã, dữ liệu trả về từ API. |
| Dấu tiếng Việt thành `?` | Dữ liệu có thể đã bị mất khi lưu hoặc xuất qua bộ mã không hỗ trợ | Bản gốc, cơ sở dữ liệu, quá trình nhập/xuất. |
| Ô vuông tại một số ký tự đặc biệt | Font hiển thị thiếu glyph, hoặc ký tự không được hỗ trợ | Font đang dùng và code point thực tế; kiểm tra mã hóa trước khi kết luận. |

Quy trình chẩn đoán theo thứ tự:

1. **Kiểm tra nguồn:** mở tệp bằng trình soạn thảo có hiển thị encoding, chọn UTF-8 và xác minh chữ tiếng Việt trong chính tệp vẫn đúng. Khi đổi encoding, phân biệt thao tác *mở/giải mã lại* với *lưu/chuyển đổi*; đừng lưu đè văn bản đã hiện sai nếu chưa có bản gốc.
2. **Kiểm tra khai báo HTML:** trong mã nguồn, tìm đúng một `<meta charset="utf-8">` gần đầu `<head>`.
3. **Kiểm tra HTTP:** mở DevTools → **Network** → chọn request của trang HTML → **Headers**, xem `Content-Type` trong **Response Headers**. Nếu có `charset` khác UTF-8, chỉnh cấu hình máy chủ hoặc framework để phát đúng `charset=utf-8`.
4. **Khoanh vùng đường đi của dữ liệu:** nếu chữ tĩnh trong HTML đúng nhưng dữ liệu lấy từ API hoặc cơ sở dữ liệu bị sai, kiểm tra nguồn và phản hồi của phần đó. Nếu cả nguồn đã sai, cần khôi phục hoặc sửa ở nơi dữ liệu bị chuyển mã lỗi.
5. **Tải lại và đối chiếu:** sau khi sửa, tải lại trang (lưu ý cache khi cần) và so sánh chữ trong trang, mã nguồn và phản hồi mạng.

**Tình huống:** nhóm phát triển lưu tệp `gioi-thieu.html` theo UTF-8 và đặt `<meta charset="utf-8">`, nhưng server gửi `Content-Type: text/html; charset=iso-8859-1`. Chữ tiếng Việt vẫn có thể hiển thị sai vì tín hiệu HTTP xung đột với thẻ `<meta>`. Hướng sửa là đổi phản hồi server sang `charset=utf-8`, giữ tệp nguồn và `<meta>` cùng UTF-8, sau đó kiểm tra lại bằng DevTools.

## 6. UTF-8 và HTML character references không phải một việc

Khi tệp dùng UTF-8 đúng, có thể gõ trực tiếp `á`, `đ`, `₫`, `©` và các ký tự Unicode khác. Không cần biến tất cả chữ có dấu thành thực thể HTML (character references).

Tuy nhiên, trong mã HTML vẫn cần **escape những ký tự có ý nghĩa cú pháp**, ví dụ:

```html
<p>Giá vé: 50.000 ₫ &amp; phụ phí.</p>
<p>Viết thẻ mở bằng &lt;p&gt; khi muốn hiển thị mã.</p>
```

Trong đó `&amp;` hiển thị ký tự `&`, còn `&lt;` và `&gt;` hiển thị `<` và `>`. Với giá trị thuộc tính được đặt trong dấu ngoặc kép, cần xử lý cả dấu `"` khi nó xuất hiện trong nội dung giá trị. Đây là quy tắc cú pháp và an toàn của HTML, **khác với việc chọn mã hóa UTF-8**.

## 7. Thực hành: tạo và tự kiểm tra trang tiếng Việt

**Yêu cầu:** tạo một tệp HTML tĩnh `thu-vien.html` cho bảng thông báo. Trang cần có tiêu đề “Lịch sinh hoạt”, một đoạn ghi “Thứ Bảy, 09:30 – 11:00” và dòng “Phí tham gia: 0 ₫”. Hãy để trình duyệt biết trang viết bằng tiếng Việt và mã hóa UTF-8; đặt khai báo charset đúng vị trí. Sau khi mở trang, kiểm tra dấu, ký hiệu gạch ngang dài và `₫`.

Một lời giải mẫu:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lịch sinh hoạt</title>
</head>
<body>
  <main>
    <h1>Lịch sinh hoạt</h1>
    <p>Thứ Bảy, 09:30 – 11:00</p>
    <p>Phí tham gia: 0 ₫</p>
  </main>
</body>
</html>
```

Lưu file dưới dạng **UTF-8**, mở trong trình duyệt và quan sát kết quả. Nếu phục vụ trang qua HTTP, kiểm tra thêm header phản hồi có `Content-Type: text/html; charset=utf-8`. Việc mở trực tiếp `file://` chỉ giúp kiểm tra phần tệp và HTML, không xác nhận cấu hình HTTP của máy chủ.

**Câu hỏi tự kiểm tra:**

1. Tệp HTML chứa chữ `đ` được lưu theo UTF-8, nhưng máy chủ trả charset khác. Chỉ thêm `<meta charset="utf-8">` có đảm bảo sửa lỗi không?
2. `lang="vi"` và `charset="utf-8"` có thay thế cho nhau không?
3. Vì sao nên đặt khai báo charset ở gần đầu `<head>` thay vì sau nhiều đoạn nội dung?

**Đối chiếu:** (1) Không; phải kiểm tra và sửa charset ở HTTP cùng với byte nguồn. (2) Không; `lang` diễn tả ngôn ngữ, còn `charset` diễn tả cách giải mã byte. (3) Để trình duyệt biết bộ mã sớm khi phân tích HTML, tránh giải mã nhầm và khả năng phải phân tích lại, đồng thời bảo đảm khai báo nằm trong 1.024 byte đầu của tài liệu.

## Ghi nhớ

Một trang HTML tiếng Việt ổn định cần **lưu byte nguồn bằng UTF-8**, khai báo **`<meta charset="utf-8">` ở đầu `<head>`** và, khi phục vụ bằng HTTP, trả về **`Content-Type: text/html; charset=utf-8`**. Cần kiểm tra cả đường đi của dữ liệu khi lỗi chỉ xuất hiện ở một phần nội dung; khai báo HTML không tự khắc phục dữ liệu đã bị chuyển mã hỏng ở nơi khác.
