# Liên kết biểu tượng và tài nguyên nhận diện trang

Biểu tượng xuất hiện trên thẻ trình duyệt, dấu trang hoặc màn hình chính của thiết bị giúp người dùng nhận ra một website. Để trình duyệt tìm được các tài nguyên này, HTML thường khai báo những phần tử `<link>` bên trong `<head>`. Một số nền tảng còn sử dụng **web app manifest** để lấy tên, màu và biểu tượng khi người dùng cài website như một ứng dụng.

Bài học thuộc chương **Metadata** của module **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, khai báo siêu dữ liệu và liên kết tài nguyên hợp lý; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để nội dung thiết yếu vẫn sử dụng được khi kết nối chậm hoặc có lỗi. Trọng tâm ở đây là **tài nguyên nhận diện trang**, không phải tạo một hệ thống nhận diện thương hiệu hoàn chỉnh.

Sau khi học, bạn có thể:

- Phân biệt favicon, biểu tượng màn hình chính, biểu tượng trong manifest và ảnh xem trước khi chia sẻ.
- Khai báo `<link rel="icon">`, `<link rel="apple-touch-icon">` và `<link rel="manifest">` đúng vị trí, đường dẫn và mục đích.
- Lựa chọn định dạng, kích thước, tên tệp và thông tin `type`/`sizes` phù hợp.
- Hiểu rằng trình duyệt/nền tảng chọn tài nguyên theo khả năng hỗ trợ; HTML không ép tất cả thiết bị dùng cùng một biểu tượng.
- Kiểm tra đường dẫn, phản hồi mạng, bộ nhớ đệm và phương án dự phòng khi tài nguyên không tải được.

## 1. Biểu tượng nào được dùng ở đâu?

Trước khi viết mã, cần phân biệt các loại tài nguyên:

| Bề mặt hiển thị | Khai báo thông dụng | Vai trò |
| --- | --- | --- |
| Thẻ trình duyệt, dấu trang, đôi khi lịch sử trình duyệt | `<link rel="icon">` | **Favicon** đại diện cho website trong giao diện trình duyệt. |
| Biểu tượng khi thêm website vào màn hình chính trên thiết bị Apple | `<link rel="apple-touch-icon">` | Ảnh biểu tượng dành cho những ngữ cảnh mà nền tảng Apple nhận diện thuộc tính này. |
| Biểu tượng và tên khi cài ứng dụng web trên nền tảng có hỗ trợ | `<link rel="manifest">` trỏ tới JSON có trường `icons` | Cung cấp metadata cho trải nghiệm ứng dụng web; việc cài đặt và cách hiển thị còn phụ thuộc nền tảng. |
| Ảnh khi chia sẻ liên kết trong một số mạng xã hội/ứng dụng nhắn tin | Chẳng hạn `<meta property="og:image">` | Ảnh xem trước liên kết; **khác với favicon** và không được khai báo bằng `rel="icon"`. |
| Logo nằm trong nội dung trang | `<img src="..." alt="...">` hoặc hình được gắn nhãn phù hợp | Là một phần của nội dung và trải nghiệm truy cập, cần văn bản thay thế khi có ý nghĩa. |

Một website có thể chỉ cần favicon. Nếu hỗ trợ đưa trang lên màn hình chính hoặc cài đặt như ứng dụng, cần cân nhắc các khai báo bổ sung. Đừng tạo tất cả các tệp chỉ vì thấy chúng trong một template: hãy xác định người dùng sẽ gặp biểu tượng ở đâu.

### 1.1. `<link>` trong `<head>` làm gì?

Phần tử `<link>` liên kết tài liệu HTML với một tài nguyên hoặc quan hệ bên ngoài. Nó không hiển thị nội dung như liên kết `<a>` trong `<body>`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML – Trang chủ</title>

  <link rel="icon" href="/assets/icons/favicon-32.png"
        type="image/png" sizes="32x32">
</head>
<body>
  <main>
    <h1>Học HTML</h1>
    <p>Học cách xây dựng nội dung web có cấu trúc rõ ràng.</p>
  </main>
</body>
</html>
```

Trong khai báo trên:

- `rel="icon"` xác định quan hệ: đây là một ứng viên biểu tượng cho tài liệu.
- `href` chỉ địa chỉ tệp cần tải. Đường dẫn bắt đầu bằng `/` tính từ **gốc của origin website** chứ không phải thư mục chứa tệp HTML.
- `type="image/png"` gợi ý kiểu MIME; thông tin này phải phù hợp với tài nguyên thực tế.
- `sizes="32x32"` mô tả kích thước nội tại của ảnh bằng pixel; thuộc tính không tự đổi kích thước tệp.
- `<title>` là tên trang hiển thị trên thẻ trình duyệt và công nghệ hỗ trợ; favicon không thay thế một tiêu đề có ý nghĩa.

Về mặt DOM, `<link>` là phần tử metadata của tài liệu. Khi trình duyệt phân tích phần `<head>`, nó có thể phát hiện khai báo và yêu cầu tải tệp tương ứng. Thời điểm tải, loại tệp được chọn, bộ nhớ đệm và nơi hiển thị là hành vi do trình duyệt quyết định. Tệp icon lỗi **không làm mất nội dung HTML chính**.

## 2. Khai báo favicon: định dạng, kích thước và lựa chọn

`rel="icon"` là cách khai báo favicon hiện đại, rõ ràng:

```html
<link rel="icon" href="/assets/icons/favicon.ico" type="image/x-icon">
<link rel="icon" href="/assets/icons/favicon-32.png"
      type="image/png" sizes="32x32">
<link rel="icon" href="/assets/icons/favicon.svg"
      type="image/svg+xml" sizes="any">
```

Đây là các **ứng viên** cho cùng một vai trò. Trình duyệt xét những yếu tố như `type`, `media`, `sizes` và khả năng hỗ trợ để chọn; không nên hiểu rằng trình duyệt sẽ luôn tải hoặc hiển thị cả ba. Nếu nhiều ứng viên được đánh giá phù hợp ngang nhau, thứ tự khai báo cũng có thể ảnh hưởng đến lựa chọn. Khi ứng viên được chọn không dùng được, trình duyệt có thể thử ứng viên khác, nhưng không nên dựa vào một quy tắc fallback giống nhau trên mọi trình duyệt.

### 2.1. So sánh các định dạng

| Định dạng | Đặc điểm | Khi nào hữu ích |
| --- | --- | --- |
| **ICO** (`.ico`) | Định dạng truyền thống; một tệp có thể chứa nhiều kích thước ảnh nhỏ. | Dự phòng rộng rãi, nhất là trình duyệt và hệ thống cũ. |
| **PNG** (`.png`) | Ảnh raster, hỗ trợ trong suốt; kích thước nội tại cố định. | Cần biểu tượng ở kích thước cụ thể, dễ kiểm tra kết quả. |
| **SVG** (`.svg`) | Vector, sắc nét ở nhiều kích thước; có thể tạo phiên bản đơn giản cho kích thước rất nhỏ. | Biểu tượng co giãn trong trình duyệt hỗ trợ SVG favicon. |

Lưu ý khi xuất tệp:

1. Ở kích thước 16×16 hoặc 32×32, logo có quá nhiều chi tiết sẽ khó nhận ra. Dùng phiên bản đơn giản, hình khối rõ và tương phản đủ lớn.
2. Tài nguyên trong suốt nên được kiểm tra trên giao diện sáng và tối. Đừng dựa vào một màu nền duy nhất của thanh tab.
3. Tệp SVG dùng làm favicon có những giới hạn khi chạy trong ngữ cảnh ảnh; đừng dựa vào JavaScript hoặc nội dung tương tác bên trong SVG để tạo chức năng.
4. `sizes="any"` phù hợp với biểu tượng co giãn như SVG; với ảnh PNG, khai báo đúng kích thước pixel thực tế, chẳng hạn `16x16`, `32x32`.
5. MIME `image/x-icon` thường gặp ở ICO; máy chủ cũng có thể phục vụ ICO với `image/vnd.microsoft.icon`. Quan trọng là nội dung được trả về đúng loại ảnh và trình duyệt đọc được.

`rel="shortcut icon"` xuất hiện trong nhiều mã cũ. Với mã mới, nên dùng `rel="icon"`; không cần thêm `shortcut` để favicon hoạt động trong các trình duyệt hiện đại.

### 2.2. Khi nào nên dùng nhiều favicon?

Một phương án thực tế là có SVG cho trình duyệt hỗ trợ và PNG hoặc ICO làm phương án tương thích. Nếu giao diện icon cần thay đổi theo chủ đề, có thể khai báo `media`:

```html
<link rel="icon" href="/assets/icons/favicon.png"
      type="image/png" sizes="32x32">
<link rel="icon" href="/assets/icons/favicon-dark.svg"
      type="image/svg+xml" sizes="any"
      media="(prefers-color-scheme: dark)">
```

Ứng viên SVG chỉ áp dụng nếu điều kiện `prefers-color-scheme: dark` khớp **và** trình duyệt hỗ trợ cách khai báo tương ứng. Khả năng áp dụng `media`, đổi icon khi người dùng chuyển chủ đề và thuật toán chọn ứng viên không giống hệt nhau giữa các trình duyệt. Để đơn giản và chắc chắn, hãy có một favicon mặc định dễ đọc ở cả hai chế độ, rồi mới thêm các biến thể.

## 3. Biểu tượng màn hình chính với `apple-touch-icon`

Khi người dùng thêm website vào màn hình chính trên iPhone/iPad, nền tảng có thể dùng icon được khai báo bằng `apple-touch-icon`:

```html
<link rel="apple-touch-icon"
      sizes="180x180"
      href="/assets/icons/apple-touch-icon.png">
```

Một ảnh PNG vuông khoảng 180×180 pixel là lựa chọn phổ biến cho trường hợp này. Chọn một biểu tượng đủ rõ, chừa khoảng trống phù hợp xung quanh các chi tiết quan trọng vì hệ điều hành có thể áp dụng hình dạng, mặt nạ hoặc hiệu ứng riêng. Không đặt chữ quá nhỏ và không mặc định rằng mọi hệ điều hành sẽ vẽ nền, bo góc hay đổ bóng giống nhau.

`apple-touch-icon` là quan hệ phục vụ một số sản phẩm Apple, không phải cú pháp để thay thế favicon trên tất cả nền tảng. Một số nền tảng có thể dùng icon từ manifest hoặc các cơ chế riêng. Vì vậy cần kiểm tra trên thiết bị đích, nhất là khi yêu cầu sản phẩm liên quan tới màn hình chính.

## 4. Web app manifest: tên, icon và diện mạo ứng dụng web

**Web app manifest** là tệp JSON mô tả cách website xuất hiện trong các ngữ cảnh hỗ trợ trải nghiệm ứng dụng web. HTML liên kết tệp này như sau:

```html
<link rel="manifest" href="/site.webmanifest">
<meta name="theme-color" content="#175a78">
```

`rel="manifest"` chỉ nơi trình duyệt lấy metadata bổ sung. `theme-color` gợi ý màu giao diện trình duyệt trên nền tảng có hỗ trợ; đây không phải cách đổi màu nội dung trang và không được áp dụng đồng nhất ở mọi môi trường.

Ví dụ nội dung tệp `/site.webmanifest`:

```json
{
  "id": "/",
  "name": "Học HTML cơ bản",
  "short_name": "Học HTML",
  "description": "Các bài học HTML rõ ràng và dễ tiếp cận.",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#175a78",
  "icons": [
    {
      "src": "/assets/icons/app-192.png",
      "sizes": "192x192",
      "type": "image/png",
      "purpose": "any"
    },
    {
      "src": "/assets/icons/app-512.png",
      "sizes": "512x512",
      "type": "image/png",
      "purpose": "any"
    },
    {
      "src": "/assets/icons/app-maskable-512.png",
      "sizes": "512x512",
      "type": "image/png",
      "purpose": "maskable"
    }
  ]
}
```

Các trường cần hiểu:

| Trường | Ý nghĩa |
| --- | --- |
| `name` | Tên đầy đủ, ví dụ dùng trong giao diện giới thiệu cài đặt. |
| `short_name` | Tên ngắn khi không đủ chỗ hiển thị. |
| `id` | Định danh của ứng dụng web theo manifest, giúp trình duyệt phân biệt ứng dụng. |
| `start_url` | Địa chỉ khởi đầu khi mở ứng dụng trong môi trường dùng manifest. |
| `scope` | Phạm vi URL được coi thuộc trải nghiệm ứng dụng. |
| `display` | Gợi ý chế độ hiển thị, như `standalone`; trình duyệt có thể dùng chế độ dự phòng. |
| `theme_color` | Màu chủ đề cho phần giao diện nền tảng hỗ trợ. |
| `background_color` | Màu nền gợi ý trong một số giai đoạn khởi động/hiển thị. |
| `icons` | Danh sách ứng viên biểu tượng, đường dẫn, kích thước, loại tệp và mục đích. |

`purpose: "any"` phù hợp với biểu tượng thông thường. `purpose: "maskable"` báo rằng biểu tượng được thiết kế để nền tảng có thể cắt theo mặt nạ khác nhau, ví dụ hình tròn hoặc hình bo góc. Với maskable icon, nên để chi tiết quan trọng trong vùng an toàn trung tâm và dành phần mép cho nền có thể bị cắt. Đừng chỉ thêm chữ `maskable` vào một logo sát mép rồi kỳ vọng hình không bị cắt.

Hai kích thước PNG 192×192 và 512×512 là các lựa chọn thông dụng cho ứng dụng web, nhưng **không phải bảo đảm** website sẽ có nút “Cài đặt”. Điều kiện cài đặt, cách dùng manifest, yêu cầu bảo mật (thường là HTTPS trong môi trường triển khai thực tế) và giao diện của hệ điều hành/trình duyệt có thể thay đổi. Manifest cung cấp metadata; nó không thay thế phần HTML đọc được, tính năng gửi biểu mẫu, quy trình cài đặt hay khả năng hoạt động offline.

Nếu chỉ cần một website thông thường có favicon, không bắt buộc phải tạo manifest. Nếu nhóm phát triển hướng tới trải nghiệm ứng dụng cài đặt được, manifest cần được thử nghiệm trong môi trường mục tiêu cùng những yêu cầu khác của nền tảng.

## 5. Bản đồ tài nguyên nhận diện: đường dẫn và tổ chức tệp

Giả sử nhóm đang triển khai website `https://hoc-html.example` (tên miền trong ví dụ chỉ có tính minh họa) với cấu trúc:

```text
public/
├── index.html
├── favicon.ico
├── site.webmanifest
└── assets/
    └── icons/
        ├── favicon-32.png
        ├── favicon.svg
        ├── apple-touch-icon.png
        ├── app-192.png
        ├── app-512.png
        └── app-maskable-512.png
```

Trong cấu hình máy chủ mà thư mục `public` là web root, `href="/assets/icons/favicon.svg"` sẽ trỏ đến URL `https://hoc-html.example/assets/icons/favicon.svg`. Tên thư mục `public` **không** xuất hiện trong URL công khai. Mọi tệp trong cây ví dụ phải được tạo thật và được máy chủ phục vụ; chỉ viết đường dẫn trong HTML không tạo ra tệp.

Phân biệt các loại đường dẫn:

```html
<!-- Gốc origin: không phụ thuộc URL của bài học hiện tại. -->
<link rel="icon" href="/assets/icons/favicon.svg" type="image/svg+xml">

<!-- Tương đối: nếu trang ở /bai-hoc/co-ban.html,
     trình duyệt tìm /bai-hoc/assets/icons/favicon.png. -->
<link rel="icon" href="assets/icons/favicon.png" type="image/png">

<!-- URL đầy đủ: hữu ích khi tài nguyên đặt tại một origin khác,
     nhưng cần quản lý độ tin cậy, cấu hình máy chủ và cache. -->
<link rel="icon" href="https://static.hoc-html.example/icons/favicon.png"
      type="image/png">
```

Đường dẫn gốc `/...` thường giảm nguy cơ sai đường dẫn khi website có nhiều trang trong các thư mục khác nhau. Nhưng nếu ứng dụng được xuất bản dưới tiền tố như `/academy/`, các đường dẫn bắt đầu bằng `/assets/...` phải được điều chỉnh cho phù hợp với đường dẫn triển khai; đừng mặc định tài nguyên luôn nằm ở gốc origin.

### 5.1. Đường dẫn trong manifest được giải quyết như thế nào?

Đường dẫn của `src`, `start_url` và `scope` trong manifest có quy tắc URL riêng. Đối với `icons[].src`, địa chỉ tương đối được giải quyết dựa trên **URL của tệp manifest**, không dựa trên URL của trang HTML đang mở.

Ví dụ, nếu HTML liên kết `/config/site.webmanifest` và manifest chứa:

```json
{ "icons": [{ "src": "icons/app.png", "sizes": "192x192", "type": "image/png" }] }
```

thì URL ảnh tương ứng là `/config/icons/app.png`, không phải `/icons/app.png`. Cách đơn giản để tránh nhầm lẫn trong ứng dụng nhiều trang là dùng đường dẫn tuyệt đối theo gốc origin trong manifest, hoặc chủ động tính đường dẫn từ vị trí tệp manifest.

### 5.2. Cần chuẩn bị tệp nào?

| Tệp ví dụ | Kích thước/đặc điểm | Sử dụng |
| --- | --- | --- |
| `favicon.ico` | Có thể chứa các ảnh 16×16, 32×32, 48×48 | Phương án tương thích favicon. |
| `favicon-32.png` | 32×32, ảnh vuông | Favicon dạng PNG. |
| `favicon.svg` | Vector, khung nhìn phù hợp, hình đơn giản | Favicon sắc nét khi được hỗ trợ. |
| `apple-touch-icon.png` | 180×180, ảnh vuông | Biểu tượng màn hình chính trong ngữ cảnh Apple hỗ trợ. |
| `app-192.png`, `app-512.png` | 192×192 và 512×512 | Các ứng viên icon trong manifest. |
| `app-maskable-512.png` | 512×512, có vùng an toàn cho mặt nạ | Icon dành cho nền tảng hỗ trợ maskable. |
| `site.webmanifest` | JSON hợp lệ, UTF-8; MIME khuyến nghị `application/manifest+json` | Metadata ứng dụng web. |

Các kích thước trên là bộ ví dụ để học và thử nghiệm, không phải danh sách bắt buộc cho mọi website hoặc mọi nền tảng. Chất lượng biểu tượng ở kích thước hiển thị thực tế quan trọng hơn việc xuất thật nhiều kích thước mà không kiểm tra.

## 6. Một cấu hình `<head>` hoàn chỉnh

Khi website vừa cần favicon vừa có ý định hỗ trợ biểu tượng màn hình chính và manifest, có thể tổ chức khai báo như sau:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML – Bài học và thực hành</title>
  <meta name="description"
        content="Học HTML ngữ nghĩa, metadata và biểu mẫu qua ví dụ thực tế.">

  <!-- Biểu tượng nhận diện trong trình duyệt. -->
  <link rel="icon" href="/favicon.ico" type="image/x-icon">
  <link rel="icon" href="/assets/icons/favicon-32.png"
        type="image/png" sizes="32x32">
  <link rel="icon" href="/assets/icons/favicon.svg"
        type="image/svg+xml" sizes="any">

  <!-- Biểu tượng cho màn hình chính Apple. -->
  <link rel="apple-touch-icon" sizes="180x180"
        href="/assets/icons/apple-touch-icon.png">

  <!-- Metadata ứng dụng web, chỉ khi có manifest thật. -->
  <link rel="manifest" href="/site.webmanifest">
  <meta name="theme-color" content="#175a78">
</head>
<body>
  <header>
    <a href="/" aria-label="Học HTML – Trang chủ">
      <img src="/assets/brand/logo.svg" alt="" width="120" height="40">
    </a>
  </header>
  <main>
    <h1>Học HTML</h1>
    <p>Khám phá cách tạo trang web dễ đọc và dễ sử dụng.</p>
    <a href="/bai-hoc">Xem danh sách bài học</a>
  </main>
</body>
</html>
```

Trong ví dụ, logo trong `<body>` được coi là **hình trang trí bên trong liên kết đã có tên** qua `aria-label`, nên dùng `alt=""` để tránh đọc tên trang lặp lại. Một cách khác là đặt tên liên kết bằng chính `alt` có ý nghĩa trên hình ảnh và không dùng `aria-label` thừa. Logo có ý nghĩa trong nội dung thông thường thì cần `alt` thể hiện ý nghĩa của nó. Favicon trong `<head>` không cần và không dùng thuộc tính `alt` như `<img>`.

Tài nguyên logo `/assets/brand/logo.svg` cũng là tệp minh họa cần có thật trong khi triển khai. Nếu logo hoặc favicon không tải được, tiêu đề trang, `<h1>`, phần mô tả và liên kết bài học vẫn là nội dung HTML có thể đọc và tương tác. Đây là lý do metadata nhận diện phải bổ sung cho nội dung đúng ngữ nghĩa chứ không được dùng thay thế nội dung.

## 7. Tải tài nguyên, hiệu năng và khả năng chịu lỗi

Khi trình duyệt nhận HTML, bộ phân tích cú pháp xây dựng DOM và phát hiện các khai báo metadata trong `<head>`. Trình duyệt có thể tạo yêu cầu HTTP cho favicon hoặc manifest ở thời điểm do nó quyết định; tài nguyên có thể được lấy từ cache. Quá trình xử lý ảnh icon nhìn chung không phải điều kiện để văn bản trong `<main>` xuất hiện, nhưng yêu cầu tài nguyên dư thừa vẫn tiêu tốn mạng, cache và công bảo trì.

### 7.1. Điều gì xảy ra khi tài nguyên lỗi?

| Tình huống | Hành vi có thể gặp | Cách thiết kế vững hơn |
| --- | --- | --- |
| Favicon trả `404 Not Found` | Tab dùng icon mặc định, icon cũ trong cache hoặc không hiển thị icon. | Kiểm tra URL công khai và tệp thật trên máy chủ. |
| Tệp có sai định dạng hoặc MIME | Trình duyệt có thể bỏ qua ứng viên; hành vi khác nhau theo trình duyệt. | Xuất tệp đúng định dạng, cấu hình `Content-Type` và `type` phù hợp. |
| Manifest lỗi JSON/đường dẫn | Metadata ứng dụng và icon trong manifest có thể không được sử dụng. | Kiểm tra cú pháp JSON, URL của manifest và mọi `icons[].src`. |
| Mạng chậm | Biểu tượng có thể xuất hiện sau; trang vẫn cần đọc được ngay từ HTML. | Giữ icon nhẹ, nội dung cốt lõi không phụ thuộc icon. |
| Icon bị cache lâu sau khi thay | Tab tiếp tục hiển thị icon cũ trên một số trình duyệt. | Dùng tên tệp phiên bản mới hoặc chiến lược cache hợp lý rồi kiểm tra lại. |
| Thiết bị cắt icon ứng dụng | Logo sát mép có thể mất nét hoặc bị cắt. | Dùng icon maskable riêng với vùng an toàn và thử trên thiết bị. |

Một số trình duyệt còn tự tìm `/favicon.ico` nếu trang không khai báo favicon; đây là hành vi tương thích của trình duyệt, không nên xem là cách cấu hình chính thay cho khai báo `<link rel="icon">` rõ ràng.

### 7.2. Có cần preload favicon không?

Thông thường **không cần** thêm `<link rel="preload">` cho favicon. Trình duyệt đã có cơ chế phát hiện và tải icon, còn việc tăng ưu tiên không nhất thiết đem lại lợi ích cho nội dung hiển thị chính. Tập trung vào định dạng phù hợp, kích thước tệp hợp lý và URL hoạt động. Tránh tạo nhiều ứng viên trùng lặp chỉ khác tên tệp vì chúng làm cấu hình khó kiểm tra.

### 7.3. Metadata nhận diện không thay thế SEO và social preview

Favicon dùng cho nhận diện trong một số giao diện trình duyệt hoặc dịch vụ tìm kiếm; việc dịch vụ tìm kiếm có hiển thị favicon nào, khi nào cập nhật là quyết định riêng của dịch vụ đó. Tiêu đề tài liệu, mô tả trang và nội dung có cấu trúc vẫn cần được thiết kế độc lập.

Để minh họa ảnh xem trước khi chia sẻ, một website có thể dùng:

```html
<meta property="og:title" content="Học HTML – Bài học và thực hành">
<meta property="og:description" content="Tìm hiểu HTML qua ví dụ thực tế.">
<meta property="og:image"
      content="https://hoc-html.example/assets/social/share-card.png">
```

`og:image` thường là ảnh lớn có bố cục dành cho thẻ chia sẻ, không phải favicon 16×16. Đây là nhóm metadata cho nền tảng chia sẻ, không thay cho `rel="icon"` hay manifest. Các nền tảng có quy tắc riêng về kích thước, cache và việc hiển thị ảnh xem trước.

## 8. Kiểm tra cấu hình trong trình duyệt

Bạn có thể kiểm tra từng lớp theo trình tự dưới đây mà không cần công cụ tạo ứng dụng phức tạp:

1. **Xác minh HTML:** mở mã nguồn trang hoặc tab **Elements** trong Developer Tools; xác nhận `<link rel="icon">`, `apple-touch-icon`, `manifest` nằm trong `<head>` và mỗi `href` trỏ đúng địa chỉ dự kiến.
2. **Mở trực tiếp URL icon:** truy cập `/assets/icons/favicon-32.png` hoặc đường dẫn tương ứng; đảm bảo trình duyệt không nhận HTML trang lỗi hoặc nội dung đăng nhập thay cho ảnh.
3. **Kiểm tra Network:** tải lại trang, lọc theo tên biểu tượng/manifest; xem HTTP status, URL cuối sau chuyển hướng, `Content-Type`, kích thước và có lấy từ cache hay không. Một icon được lấy từ cache có thể không tạo yêu cầu mạng mới.
4. **Kiểm tra manifest:** mở trực tiếp `.webmanifest`, xác nhận JSON hợp lệ; kiểm tra `icons[].src` và kích thước ảnh. Nếu Developer Tools có mục Manifest/Application, xem các lỗi hoặc cảnh báo tại đó.
5. **Kiểm tra hình ảnh thực tế:** quan sát tab trên nền sáng/tối, dấu trang và màn hình chính hoặc bề mặt cài đặt trên những thiết bị mà sản phẩm hỗ trợ.
6. **Thử tình huống lỗi:** chặn URL icon hoặc đặt mạng ở trạng thái chậm trong Developer Tools. Trang vẫn phải có tiêu đề, nội dung, điều hướng và biểu mẫu phù hợp ngay cả khi icon tải lỗi.
7. **Khi cập nhật icon:** kiểm tra trong phiên truy cập mới hoặc sau khi làm mới cache có kiểm soát; đối chiếu tên tệp mới với URL thực tế. Thay đổi icon màn hình chính đã cài có thể không xuất hiện ngay.

Không chỉ nhìn tab rồi kết luận mọi thứ đã đúng: trình duyệt có thể giữ favicon cũ trong cache, còn manifest hay touch icon chỉ được sử dụng trong những tình huống riêng.

## 9. Lỗi thường gặp và cách sửa

| Lỗi | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| `href="icons/favicon.png"` chạy ở trang chủ nhưng lỗi ở trang con | URL tương đối theo đường dẫn tài liệu | Dùng URL đúng với cấu trúc triển khai, thường là đường dẫn gốc `/assets/...`. |
| Đổi icon nhưng tab không đổi | Cache của trình duyệt hoặc hệ điều hành | Kiểm tra phản hồi và dùng phiên bản tên tệp mới khi cần. |
| Khai báo `sizes="192x192"` nhưng ảnh thật 64×64 | Metadata kích thước sai | Xuất ảnh đúng kích thước hoặc sửa giá trị `sizes`. |
| Dùng ảnh logo ngang làm icon vuông | Nội dung bị co nhỏ hoặc cắt | Thiết kế một biến thể icon vuông, nét rõ. |
| Khai báo manifest nhưng không có tệp | Yêu cầu URL nhận `404` | Tạo tệp JSON thực tế và cấu hình máy chủ trả đúng nội dung. |
| `icons[].src` trong manifest bị lệch thư mục | Nhầm đường dẫn tương đối với URL trang HTML | Giải quyết URL từ vị trí manifest hoặc dùng đường dẫn bắt đầu bằng `/`. |
| Có favicon nhưng không có tên trang | Hiểu icon thay thế `<title>` | Giữ `<title>` và tiêu đề nội dung rõ ràng, theo từng trang. |
| Icon mới hiển thị trên máy này nhưng không trên máy khác | Khác biệt hỗ trợ định dạng, nền tảng hoặc cache | Cung cấp ứng viên tương thích, thử trên thiết bị mục tiêu. |

## 10. Bài thực hành và tự đối chiếu

**Bối cảnh:** Bạn đang làm website học HTML với trang chủ `/` và trang bài học `/bai-hoc/form.html`. Sản phẩm cần favicon cho trình duyệt, biểu tượng khi thêm vào màn hình chính trên thiết bị hỗ trợ và metadata ứng dụng web. Các tệp đồ họa được nhóm thiết kế bàn giao theo bộ ví dụ ở mục 5, máy chủ phục vụ chúng từ web root. Không cần JavaScript để nội dung trang xuất hiện.

**Yêu cầu thực hiện:**

1. Tạo một trang HTML có `lang="vi"`, `<title>` riêng và nội dung `<main>` có `<h1>`.
2. Trong `<head>`, khai báo ít nhất hai ứng viên favicon (PNG và SVG hoặc ICO), với URL và thuộc tính `type` phù hợp; PNG có `sizes` đúng với tệp.
3. Khai báo `apple-touch-icon` và liên kết `/site.webmanifest`. Trong manifest, cung cấp `name`, `short_name`, `start_url`, `scope`, `display`, `theme_color` cùng ít nhất hai icon có kích thước 192×192, 512×512. Thêm icon maskable nếu đã có tệp thiết kế phù hợp.
4. Kiểm tra xem các URL còn đúng khi truy cập trang con `/bai-hoc/form.html`.
5. Dùng Developer Tools giả lập tệp favicon trả lỗi. Ghi nhận biểu tượng trong tab có thể thay đổi, nhưng văn bản, tiêu đề và liên kết trong trang vẫn hoạt động.

**Câu hỏi tự kiểm tra:**

- Nếu `href="assets/icons/favicon.png"` đặt trong trang `/bai-hoc/form.html`, URL nào được trình duyệt yêu cầu?
- Vì sao `sizes` trong `<link>` không thay thế việc xuất ảnh đúng kích thước?
- Khi ứng dụng dùng icon maskable, vì sao thiết kế sát mép ảnh có rủi ro?
- Đặt `rel="manifest"` có tự động biến website thành ứng dụng offline không?
- `og:image`, favicon và logo nằm trong `<body>` có giống nhau về mục đích và yêu cầu `alt` không?

### Gợi ý tự đối chiếu (xem sau khi thực hành)

1. Với URL tương đối nói trên, trình duyệt tìm `/bai-hoc/assets/icons/favicon.png` (nếu không có `<base>` thay đổi URL cơ sở). Nếu ảnh thực tế nằm ở `/assets/icons/favicon.png`, cần sửa đường dẫn.
2. `sizes` chỉ mô tả kích thước ảnh với trình duyệt; chất lượng và số pixel thực tế của tệp không tự thay đổi.
3. Nền tảng có thể áp mặt nạ, cắt góc/viền; chi tiết quan trọng phải nằm trong vùng an toàn.
4. Không. Manifest cung cấp metadata; khả năng offline cần cơ chế lưu nội dung và xử lý mạng phù hợp, đồng thời phụ thuộc vào yêu cầu của nền tảng.
5. Không. `og:image` phục vụ ảnh xem trước chia sẻ; favicon là metadata icon của trang; logo hiển thị trong nội dung là ảnh HTML và cần văn bản thay thế phù hợp với ý nghĩa, chức năng của nó.

**Điểm cần ghi nhớ:** `<link rel="icon">` liên kết biểu tượng tới trang; `apple-touch-icon` phục vụ một số bề mặt màn hình chính; manifest khai báo nhận diện ứng dụng web trên nền tảng hỗ trợ. Các tài nguyên này có thể tải muộn, lỗi hoặc bị cache, vì vậy hãy dùng đúng URL và định dạng, thử trên trình duyệt mục tiêu và luôn giữ tên trang cùng nội dung HTML chính có thể sử dụng độc lập.
