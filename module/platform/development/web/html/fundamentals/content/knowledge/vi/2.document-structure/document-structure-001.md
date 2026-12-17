# DOCTYPE và chế độ hiển thị tiêu chuẩn

Trong chương **Cấu trúc tài liệu** của WEB_HTML, `DOCTYPE` là khai báo nhỏ nhưng có ảnh hưởng lớn đến cách trình duyệt hiển thị một trang HTML. Khi xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận và vẫn đọc được trong điều kiện tải chậm, chúng ta cần để trình duyệt diễn giải bố cục theo những quy tắc dự đoán được. Khai báo `<!DOCTYPE html>` ở đầu tài liệu là bước đầu tiên để đạt được điều đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết đúng khai báo `DOCTYPE` cho một tài liệu HTML hiện đại và phân biệt nó với phần tử HTML.
- Giải thích vì sao trình duyệt có **standards mode**, **almost standards mode** và **quirks mode**.
- Xác định chế độ tương thích hiện tại bằng `document.compatMode`, đồng thời hiểu giới hạn của phép kiểm tra này.
- Nhận diện lỗi thiếu/sai vị trí `DOCTYPE`, kiểm chứng ảnh hưởng đến bố cục và biết cách sửa tại nguồn.

## 2. DOCTYPE là gì?

`DOCTYPE` (document type declaration, khai báo loại tài liệu) là một khai báo nằm ở phần đầu tài liệu HTML. Với HTML hiện đại, cú pháp được khuyến nghị là:

```html
<!DOCTYPE html>
```

Khai báo này cho trình duyệt biết nên phân tích tài liệu ở **chế độ tiêu chuẩn** (*standards mode*). Nó **không phải** thẻ mở, thẻ đóng hay phần tử nằm trong cây DOM như `<html>`, `<head>` hoặc `<body>`. Do đó, không có `</!DOCTYPE>`, không bọc nội dung bên trong nó và không dùng thuộc tính HTML thông thường trên nó.

Trong HTML hiện đại, chuỗi `<!DOCTYPE html>` không yêu cầu trình duyệt tải một tệp định nghĩa DTD từ Internet. Khai báo cũng không tự bảo đảm trang hợp lệ, có khả năng truy cập, bảo mật hay hiển thị tốt trên mọi kích thước màn hình. Để đáp ứng các mục tiêu đó, ta vẫn cần cấu trúc HTML đúng, văn bản thay thế, nhãn biểu mẫu, CSS phù hợp và các phương án dự phòng cho tài nguyên không tải được.

### Vị trí trong tài liệu

Đặt `<!DOCTYPE html>` ở đầu file, trước phần tử `<html>`:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn đăng ký tài khoản</title>
</head>
<body>
  <header>
    <h1>Hướng dẫn đăng ký tài khoản</h1>
  </header>
  <main>
    <p>Đọc hướng dẫn trước khi bắt đầu đăng ký.</p>
    <a href="/tro-giup">Xem trang trợ giúp</a>
  </main>
</body>
</html>
```

Ở đây, `DOCTYPE` quyết định chế độ tương thích; `lang="vi"` giúp công nghệ hỗ trợ nhận biết ngôn ngữ; `<meta charset="utf-8">` khai báo mã hóa ký tự; thẻ `viewport` hỗ trợ bố cục trên thiết bị di động; còn các phần tử như `<header>`, `<main>`, `<h1>` và `<a>` thể hiện ngữ nghĩa của nội dung. **Mỗi thành phần giải quyết một vấn đề khác nhau** và không thể thay thế cho nhau.

Theo quy tắc phân tích HTML, khoảng trắng và chú thích trước `DOCTYPE` có thể được xử lý đặc biệt, nhưng cách viết dễ kiểm soát nhất vẫn là đặt `<!DOCTYPE html>` làm dòng đầu tiên. Đừng đặt văn bản, phần tử hiển thị hoặc mã do hệ thống template xuất ra trước nó.

## 3. Vì sao tồn tại nhiều chế độ hiển thị?

Các website cũ từng được viết để phù hợp với những hành vi bố cục không thống nhất của trình duyệt thời kỳ đầu. Nếu mọi trình duyệt mới luôn áp dụng nghiêm ngặt các quy tắc tiêu chuẩn đối với các trang đó, nhiều bố cục cũ sẽ bị thay đổi. Vì vậy, các trình duyệt vẫn duy trì những **chế độ tương thích** để xử lý tài liệu cũ.

Khi bắt đầu phân tích một tài liệu HTML được phục vụ dưới kiểu nội dung `text/html`, trình duyệt xét khai báo loại tài liệu ở phần đầu và xác định một trong ba chế độ:

| Chế độ | Tên thường gặp | Điều kiện điển hình | Ý nghĩa |
|---|---|---|---|
| **Tiêu chuẩn** | *Standards mode* / *no-quirks mode* | `<!DOCTYPE html>` hợp lệ | Áp dụng các quy tắc bố cục hiện đại được chuẩn hóa. |
| **Gần tiêu chuẩn** | *Almost standards mode* / *limited-quirks mode* | Một số khai báo `DOCTYPE` cũ, nhất là loại chuyển tiếp (*transitional*) | Hầu như giống chế độ tiêu chuẩn, ngoại trừ một số cách xử lý kế thừa, đáng chú ý là bố cục liên quan đến hình ảnh trong ô bảng. |
| **Tương thích cũ** | *Quirks mode* | Thiếu `DOCTYPE` hoặc gặp một số khai báo không phù hợp/cũ | Kích hoạt các quy tắc tương thích để những trang cũ tiếp tục hiển thị gần với thiết kế ban đầu. |

Các tên trên nói về **chế độ hiển thị và một số hành vi tương thích của trình duyệt**, không phải ba phiên bản của ngôn ngữ HTML. Đặc biệt, *almost standards* không có nghĩa là trang «gần hợp lệ»; đó là một chế độ xử lý cụ thể. Đừng dựa vào năm viết website hay sự xuất hiện của các thẻ HTML mới để suy đoán chế độ hiện tại.

### Luồng xử lý giản lược

```mermaid
flowchart TD
    A[Trình duyệt nhận tài liệu text/html] --> B[Đọc phần đầu tài liệu]
    B --> C{DOCTYPE dẫn đến chế độ nào?}
    C -->|DOCTYPE HTML hiện đại| D[Standards mode]
    C -->|Một số DOCTYPE cũ| E[Almost standards mode]
    C -->|Thiếu hoặc một số DOCTYPE lỗi/cũ| F[Quirks mode]
    D --> G[Phân tích HTML, tạo DOM và dựng bố cục]
    E --> G
    F --> G
```

Đây là sơ đồ khái quát: thuật toán thực tế có các quy tắc nhận diện khai báo chi tiết hơn. Sau khi chế độ tài liệu đã được quyết định, trình duyệt tiếp tục xây dựng DOM và tính toán bố cục. Việc thêm một nút `DOCTYPE` bằng JavaScript về sau không phải cách chuyển chế độ của tài liệu đang mở; cần sửa **HTML nguồn được tải** rồi tải lại trang.

## 4. Chế độ tiêu chuẩn tác động đến điều gì?

Sự khác biệt dễ nhận thấy nhất nằm ở việc **diễn giải CSS và tính toán bố cục**. Ở chế độ quirks, trình duyệt có thể kích hoạt các hành vi cũ liên quan đến kích thước hộp, chiều cao phần tử, bảng, hoặc cách khớp bộ chọn trong một số tình huống. Các chi tiết này có thể thay đổi theo trình duyệt, vì vậy không nên xem quirks mode như một tập quy tắc thiết kế có thể dựa vào lâu dài.

Ví dụ, xét hộp sau:

```html
<div class="card">Nội dung thẻ</div>
```

```css
.card {
  width: 200px;
  padding: 20px;
  border: 4px solid #555;
}
```

Trong standards mode, với giá trị `box-sizing` mặc định `content-box`, phần nội dung rộng `200px`, hai bên padding cộng `40px` và border cộng `8px`. Tổng chiều rộng hộp lúc này là **248px**, nếu không có quy tắc khác can thiệp. Một số quy tắc tương thích của quirks mode có thể khiến việc tính kích thước khác đi. Cách xác nhận là kiểm tra kích thước thực tế trong công cụ phát triển của trình duyệt, thay vì giả định mọi trình duyệt cũ đều cho cùng một con số.

Nếu thiết kế yêu cầu `width` bao gồm cả padding và border, hãy chỉ định rõ CSS trong một tài liệu standards mode:

```css
.card {
  box-sizing: border-box;
  width: 200px;
  padding: 20px;
  border: 4px solid #555;
}
```

Với ví dụ này, tổng chiều rộng hộp được chỉ định là `200px`. Việc khai báo tường minh `box-sizing` giúp ý định thiết kế rõ ràng; **không cần chuyển sang quirks mode để có một kiểu kích thước hộp khác**.

Ngoài CSS, chế độ tương thích có thể ảnh hưởng đến một số quy tắc so khớp hoặc hành vi DOM mà trình duyệt duy trì cho nội dung cũ. Tuy nhiên, `DOCTYPE` không làm cho tài liệu tự tải nhanh hơn, không thay thế cấu trúc ngữ nghĩa, không giải quyết hình ảnh bị lỗi và không cấp thêm tính năng JavaScript. Nó tạo nền tảng dự đoán được để những kỹ thuật HTML, CSS và cải thiện khả năng tiếp cận phát huy đúng tác dụng.

## 5. Kiểm tra chế độ hiển thị của trang

Trong Developer Tools (mở bằng **F12** hoặc **Inspect**, tùy trình duyệt), vào **Console** và nhập:

```js
document.compatMode
```

Kết quả có thể là:

| Giá trị trả về | Có thể kết luận |
|---|---|
| `"CSS1Compat"` | Tài liệu ở **standards mode hoặc almost standards mode**. API này không phân biệt được hai chế độ. |
| `"BackCompat"` | Tài liệu ở **quirks mode**. |

Bạn có thể xem khai báo `DOCTYPE` mà DOM ghi nhận:

```js
document.doctype?.name ?? "Không có DOCTYPE"
```

Khi dùng `<!DOCTYPE html>`, giá trị `name` thường là `"html"`. Nhưng **chỉ xem `document.doctype.name` không đủ để xác nhận standards mode**: các định danh công khai hoặc hệ thống của một `DOCTYPE` cũ cũng có thể ảnh hưởng đến chế độ. Dùng `document.compatMode` để kiểm tra tương thích thực tế, đồng thời xem nguồn HTML để tìm nguyên nhân.

Một trang có thể hiển thị kết quả kiểm tra cho người học mà nội dung chính vẫn đọc được nếu JavaScript không chạy:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Kiểm tra chế độ tài liệu</title>
</head>
<body>
  <main>
    <h1>Kiểm tra chế độ tài liệu</h1>
    <p>Trang này dùng DOCTYPE HTML hiện đại.</p>
    <p id="ket-qua">Có thể xem chế độ trong Console.</p>
  </main>
  <script>
    const ketQua = document.getElementById("ket-qua");
    ketQua.textContent =
      document.compatMode === "BackCompat"
        ? "Trình duyệt đang dùng quirks mode."
        : "Trình duyệt đang dùng standards hoặc almost standards mode.";
  </script>
</body>
</html>
```

Đoạn mã chỉ cập nhật dòng thông báo; nội dung `<h1>` và đoạn giải thích vẫn tồn tại dù script thất bại. Đây là một ví dụ nhỏ của cách xây dựng tài liệu HTML vẫn sử dụng được khi một tài nguyên hoặc hành vi bổ trợ gặp lỗi.

### Thí nghiệm kiểm chứng

1. Lưu ví dụ trên thành `doctype-demo.html`, mở bằng trình duyệt và chạy `document.compatMode` trong Console. Với `<!DOCTYPE html>`, kết quả dự kiến là `"CSS1Compat"`.
2. Sao chép thành `doctype-demo-no-doctype.html`, **chỉ xóa dòng `<!DOCTYPE html>`**, tải file sao chép và chạy lại câu lệnh. Với tài liệu `text/html` thông thường, kết quả dự kiến là `"BackCompat"`.
3. Thêm CSS `.card` ở mục trước vào cả hai bản, quan sát phần **Computed** và kích thước hộp trong Developer Tools để thấy liệu trình duyệt đang dùng có khác biệt về bố cục hay không.
4. Khôi phục `<!DOCTYPE html>` vào đầu bản sao, tải lại và xác nhận giá trị trở về `"CSS1Compat"`.

Lưu ý: Sự khác biệt có thể không rõ ràng với mọi thành phần CSS; chính `document.compatMode` là phép thử trực tiếp hơn trong thí nghiệm này. Khi kiểm tra trang thực tế, hãy bảo đảm bạn xem **HTML phản hồi cuối cùng**, kể cả nội dung template hoặc server sinh ra, chứ không chỉ file mẫu lúc lập trình.

## 6. DOCTYPE HTML hiện đại và các khai báo cũ

Trong HTML hiện đại, `<!DOCTYPE html>` đủ ngắn và phù hợp cho tài liệu phục vụ dưới `text/html`. Các website từ giai đoạn HTML 4 hoặc XHTML có thể còn những khai báo dài chứa `PUBLIC`, định danh tài liệu và URL DTD, chẳng hạn:

```html
<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN"
  "http://www.w3.org/TR/html4/loose.dtd">
```

Các khai báo cũ này chủ yếu có ý nghĩa khi đọc và bảo trì hệ thống cũ. Chúng **không phải cú pháp nên sao chép để bắt đầu trang HTML mới**; tùy định danh và cấu trúc cụ thể, chúng có thể khiến tài liệu vào standards, almost standards hoặc quirks mode. Nếu đang hiện đại hóa website, hãy kiểm tra chế độ hiện hành, kiểm thử CSS và sau đó thay bằng `<!DOCTYPE html>` cùng những điều chỉnh bố cục cần thiết.

Không nên nhầm cú pháp HTML với tài liệu được phục vụ dưới kiểu MIME XML, ví dụ `application/xhtml+xml`. Trường hợp XML dùng quy tắc phân tích và xử lý lỗi khác; bài này tập trung vào trang HTML thông thường dùng `text/html`.

## 7. Lỗi thường gặp và cách xử lý

| Tình huống | Hệ quả có thể gặp | Cách xử lý |
|---|---|---|
| Bắt đầu tài liệu ngay bằng `<html>` mà không có `DOCTYPE` | Trang có thể rơi vào quirks mode. | Đặt `<!DOCTYPE html>` ở đầu phản hồi HTML. |
| Viết `DOCTYPE` như thẻ `<doctype html>` hoặc đặt khai báo sau nội dung hiển thị | Trình phân tích không nhận diện như khai báo mở đầu phù hợp; có thể dùng quirks mode. | Dùng đúng `<!DOCTYPE html>` trước `<html>`. |
| Dùng khai báo HTML 4/XHTML cũ trong trang mới | Chế độ có thể khác mong muốn, tùy dạng khai báo. | Dùng khai báo ngắn của HTML hiện đại và kiểm tra lại bố cục. |
| Có `DOCTYPE` đúng trong file template nhưng trang chạy vẫn ở quirks mode | Phản hồi HTML thực tế có thể thiếu hoặc có nội dung chen trước khai báo. | Kiểm tra **View Page Source** và phản hồi server; sửa tại nơi xuất HTML. |
| Nhầm `"CSS1Compat"` với bằng chứng trang hoàn toàn chuẩn | Giá trị này không phân biệt standards với almost standards, cũng không xác minh HTML/CSS hợp lệ. | Kết hợp kiểm tra nguồn, công cụ kiểm tra HTML và kiểm thử giao diện. |
| Cố thêm `DOCTYPE` bằng JavaScript sau khi trang đã tải | Chế độ đã được quyết định trong lúc phân tích ban đầu. | Sửa tài liệu nguồn và tải lại trang. |

Với trang hiện đại, không nên cố «chữa» bố cục bằng cách bỏ `DOCTYPE`. Làm như vậy có thể che một lỗi CSS cục bộ nhưng lại thay đổi hành vi của toàn bộ tài liệu, khiến lỗi khó chẩn đoán hơn.

## 8. Tự luyện tập

**Bài 1 — Giải thích.** Vì sao trang sau có nguy cơ ở quirks mode? Hãy sửa đoạn đầu tài liệu mà không thay đổi nội dung tiêu đề.

```html
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Danh sách khóa học</title>
</head>
<body>
  <h1>Danh sách khóa học</h1>
</body>
</html>
```

**Bài 2 — Chẩn đoán.** Một trang trả về `document.compatMode === "CSS1Compat"`. Có thể khẳng định chắc chắn trang đang ở standards mode, HTML hoàn toàn hợp lệ và mọi hình ảnh đều tải thành công không? Giải thích ngắn.

**Bài 3 — Thực hành.** Tạo hai phiên bản của cùng một trang với và không có `DOCTYPE`, rồi ghi lại kết quả `document.compatMode`. Thêm một hộp có `width`, `padding` và `border`, chụp hoặc ghi lại kích thước đo trong Developer Tools. Cuối cùng, sửa cả hai trang về cùng cú pháp HTML hiện đại và đặt `box-sizing` tường minh nếu muốn kiểm soát tổng chiều rộng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Thiếu `DOCTYPE`; thêm `<!DOCTYPE html>` ngay trước `<html lang="vi">`.
- **Bài 2:** Không. `"CSS1Compat"` bao gồm standards và almost standards; chế độ tương thích không kiểm chứng độ hợp lệ HTML hoặc trạng thái tải tài nguyên.
- **Bài 3:** Dự kiến bản có `DOCTYPE` trả `"CSS1Compat"`, bản không có trả `"BackCompat"` khi mở như HTML thông thường. Kết quả đo CSS cụ thể phụ thuộc trình duyệt và quy tắc đang áp dụng; điều cần ghi nhận là cách xác định chế độ và cách kiểm soát bố cục bằng CSS rõ ràng.

</details>

## 9. Ghi nhớ khi tạo trang HTML mới

- Bắt đầu tài liệu `text/html` bằng **`<!DOCTYPE html>`**, trước phần tử `<html>`.
- Kiểm tra `document.compatMode` khi nghi ngờ lỗi tương thích bố cục: `"BackCompat"` báo quirks mode; `"CSS1Compat"` gồm standards và almost standards.
- Dùng HTML có ngữ nghĩa, `lang`, thông tin mã hóa, CSS rõ ràng và nội dung dự phòng; `DOCTYPE` không thay thế những việc đó.
- Nếu phát hiện quirks mode ngoài ý muốn, sửa khai báo tại **nguồn HTML**, tải lại và kiểm thử các trang bị ảnh hưởng.
