# Canonical, alternate và mối quan hệ giữa các phiên bản URL

Trong mô-đun **WEB_HTML**, chúng ta viết tài liệu HTML có ngữ nghĩa, dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện rõ ràng. Tài liệu cũng cần có ích khi JavaScript, CSS hoặc tài nguyên khác tải chậm hay gặp lỗi. Ở chương **Metadata**, chủ đề này tập trung vào một vấn đề thường xảy ra khi triển khai trang web: **nhiều địa chỉ URL có thể đại diện cho cùng một nội dung hoặc những phiên bản liên quan của nội dung ấy**.

Hai loại liên kết trong `<head>` giúp công cụ xử lý trang nhận biết mối quan hệ đó:

- **`rel="canonical"`**: tác giả chỉ ra **URL đại diện được ưu tiên** cho nội dung trùng lặp hoặc gần trùng lặp.
- **`rel="alternate"`**: tác giả chỉ ra **một phiên bản thay thế hoặc liên quan**, chẳng hạn bản ngôn ngữ khác hay nguồn cấp tin của trang; ý nghĩa cụ thể phụ thuộc các thuộc tính đi kèm.

Đây là **siêu dữ liệu liên kết**, không phải nút chuyển trang tự động. Trình duyệt vẫn có thể mở đúng URL mà người dùng yêu cầu; các công cụ tìm kiếm có thể dùng các chỉ dẫn này khi thu thập, lập chỉ mục và lựa chọn kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt URL, tài nguyên, nội dung trang, bản trùng lặp và bản thay thế.
2. Viết `<link rel="canonical">` đúng vị trí và hiểu vì sao canonical là **tín hiệu ưu tiên**, không phải mệnh lệnh bắt buộc đối với máy tìm kiếm.
3. Viết `<link rel="alternate" hreflang="...">` cho các bản dịch và hiểu yêu cầu liên kết qua lại giữa các trang.
4. Phân biệt alternate theo ngôn ngữ với alternate theo định dạng, thiết bị hoặc loại tài nguyên.
5. Xử lý URL có tham số theo dõi, bộ lọc, phân trang, thiết bị và đường dẫn khác nhau mà không làm mất trang có giá trị riêng.
6. Kiểm tra HTML phản hồi, HTTP, chuyển hướng và mối quan hệ URL bằng công cụ phù hợp.

## 2. Một nội dung có thể có nhiều URL

Giả sử website đặt thông tin giao hàng tại:

```text
https://example.com/vi/giao-hang
https://example.com/vi/giao-hang?utm_source=email
https://example.com/vi/giao-hang?utm_source=search
```

Nếu cả ba địa chỉ đều hiển thị **cùng nội dung chính**, trang có thể đưa ra một URL đại diện thống nhất. Nhưng một phiên bản tiếng Anh:

```text
https://example.com/en/shipping
```

là **nội dung được dịch sang ngôn ngữ khác**, nên phải được xem xét như một phiên bản có giá trị và đối tượng người đọc riêng.

Các trường hợp thường gặp:

| Quan hệ giữa các URL | Ví dụ | Hướng xử lý thường phù hợp |
| --- | --- | --- |
| Cùng nội dung, khác tham số theo dõi | `/vi/giao-hang` và `/vi/giao-hang?utm_source=email` | URL tham số có thể canonical về URL sạch. |
| Cùng nội dung, nhiều cách truy cập | `http://...` và `https://...`; `www` và không `www` | Ưu tiên một URL chính, thường dùng chuyển hướng vĩnh viễn cho các địa chỉ cũ khi có thể. |
| Các bản dịch tương đương | `/vi/giao-hang` và `/en/shipping` | Mỗi bản có canonical của chính nó và khai báo các bản ngôn ngữ bằng `alternate` + `hreflang`. |
| Nội dung theo trang | `/san-pham?page=1` và `/san-pham?page=2` | Giữ URL và canonical riêng nếu mỗi trang có nội dung khác, hữu ích. |
| Các bộ lọc khác nội dung | `/giay?mau=den` và `/giay?mau=trang` | Quyết định theo nội dung và nhu cầu tìm kiếm thực tế; không tự gộp mọi bộ lọc. |
| Bản dành cho thiết bị | `/tin-tuc` và `m.example.com/tin-tuc` | Nếu thực sự triển khai URL riêng cho thiết bị, cần sơ đồ quan hệ riêng; thiết kế responsive trên một URL thường dễ duy trì hơn. |
| Nguồn cấp dữ liệu | `/tin-tuc` và `/feed.xml` | `alternate` kèm loại MIME để công cụ nhận biết feed. |

**Quy tắc cốt lõi:** Hãy xác định quan hệ dựa trên **nội dung và tác vụ người dùng**, không chỉ dựa trên việc hai chuỗi URL có giống nhau hay không. Hai URL khác nhau có thể trả cùng nội dung; hai URL gần giống có thể chứa các dữ liệu cần được truy cập độc lập.

## 3. `rel="canonical"`: URL đại diện được ưu tiên

Trong `<head>` của tài liệu HTML, khai báo:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Chính sách giao hàng</title>
    <link rel="canonical" href="https://example.com/vi/giao-hang">
  </head>
  <body>
    <main>
      <h1>Chính sách giao hàng</h1>
      <p>Thông tin về thời gian và chi phí giao hàng.</p>
    </main>
  </body>
</html>
```

Nếu trang này được truy cập bằng URL chứa `?utm_source=email`, `href` của canonical có thể vẫn trỏ về URL sạch `https://example.com/vi/giao-hang` **với điều kiện nội dung chính tương đương**.

### 3.1. Canonical không làm gì?

- **Không chuyển hướng trình duyệt** sang URL trong `href`. Người dùng vẫn thấy URL đang mở, trừ khi máy chủ thực hiện một chuyển hướng HTTP riêng.
- **Không bảo đảm** máy tìm kiếm chọn URL đó. Công cụ tìm kiếm có thể cân nhắc nội dung thực tế và các tín hiệu khác, rồi chọn một URL đại diện khác.
- **Không sửa** liên kết nội bộ, đường dẫn tài nguyên, form action hay trạng thái của ứng dụng.
- **Không làm hai bản ngôn ngữ trở thành một nội dung** chỉ vì chúng nói về cùng chủ đề.

Vì vậy, nói chính xác là: canonical **đề xuất** URL đại diện được ưu tiên cho các bản trùng lặp/gần trùng lặp. Nó đặc biệt hữu ích khi nhiều URL có cùng nội dung được phát hiện qua liên kết, tham số hoặc các cấu hình cũ.

### 3.2. URL canonical nên được chọn như thế nào?

URL đích nên:

1. Là URL **đầy đủ, ổn định**, thường dùng HTTPS, tên miền và đường dẫn chính thức.
2. Trả về nội dung chính **tương ứng hoặc rất gần** với trang đang khai báo canonical.
3. Truy cập được, tránh trỏ tới lỗi `404`, `5xx`, trang đăng nhập không mong muốn hoặc một chuỗi chuyển hướng lòng vòng.
4. Phù hợp với liên kết nội bộ, URL được liệt kê trong sitemap và hướng chuyển đổi của các URL cũ khi có thể.
5. Được khai báo **nhất quán** giữa các trang trùng lặp, không tự tạo chuỗi A canonical đến B, rồi B canonical đến C khi có thể trỏ trực tiếp đến URL đích cuối.

Trong HTML, `href` có thể là URL tương đối, nhưng khi tạo canonical cho máy tìm kiếm, **URL tuyệt đối** thường rõ ràng và dễ kiểm soát hơn. Một thẻ `<base>` có thể làm thay đổi cách URL tương đối được phân giải; sử dụng URL tuyệt đối giúp tránh lỗi ngoài ý muốn. Thông thường cũng không nên đặt phần phân mảnh `#muc-1` làm URL canonical cho nội dung trang được tìm kiếm.

Nhiều trang chính có thể khai báo **self-referencing canonical**, tức canonical trỏ về chính URL chuẩn của chúng:

```html
<!-- Tại https://example.com/vi/giao-hang -->
<link rel="canonical" href="https://example.com/vi/giao-hang">
```

Điều này làm rõ URL đại diện khi máy tìm kiếm gặp bản có tham số hoặc đường dẫn phụ. Việc tự khai báo canonical thường là lựa chọn tốt cho các trang nội dung chính, nhưng không thay thế việc xử lý nhất quán trên máy chủ.

### 3.3. So sánh canonical, redirect và `noindex`

| Cơ chế | Điều thực hiện | Khi nào cân nhắc |
| --- | --- | --- |
| `<link rel="canonical">` | Gợi ý URL đại diện khi **vẫn có thể truy cập** trang hiện tại. | Bản URL chứa tham số theo dõi hoặc bản gần trùng lặp vẫn cần tồn tại. |
| HTTP `301`/`308` | Máy chủ thông báo chuyển hướng vĩnh viễn tới URL khác; trình duyệt và các trình khách thường theo đích. | Đường dẫn cũ đã được thay bằng đường dẫn mới và không cần phục vụ nội dung tại URL cũ. |
| `noindex` (robots meta / HTTP header phù hợp) | Yêu cầu công cụ tìm kiếm hỗ trợ cơ chế đó không lập chỉ mục URL cụ thể. | Trang không nên xuất hiện trong kết quả tìm kiếm; đây là quyết định khác với hợp nhất bản trùng lặp. |

Không coi `noindex` là cách cấu hình canonical. Khi một URL cần hợp nhất tín hiệu với URL đại diện, việc gắn cả `noindex` lẫn canonical có thể tạo mục tiêu không rõ ràng đối với máy tìm kiếm. Chọn cơ chế dựa trên mục tiêu thật và kiểm tra tài liệu của công cụ tìm kiếm đang phục vụ.

### 3.4. Canonical trong HTTP header

Với một số tài nguyên không phải HTML, hệ thống cũng có thể khai báo quan hệ canonical trong HTTP response header:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://example.com/vi/huong-dan>; rel="canonical"
```

Ví dụ này mô tả một **khả năng khai báo quan hệ** cho tài nguyên PDF có phiên bản HTML tương đương. Việc công cụ tìm kiếm có đọc và sử dụng tín hiệu từ header hay không phụ thuộc hệ thống đó. Với HTML, cách thông dụng, dễ kiểm chứng là đặt `<link rel="canonical">` trong `<head>`; nếu cả HTML và HTTP header cùng khai báo, chúng nên nhất quán.

## 4. `rel="alternate"`: phiên bản thay thế có quan hệ với trang hiện tại

`alternate` là **loại quan hệ liên kết**: tài nguyên ở `href` cung cấp một cách thể hiện hoặc phiên bản liên quan của tài liệu hiện tại. Các thuộc tính khác cung cấp thêm ngữ cảnh.

| Cấu hình | Điều thể hiện | Ví dụ |
| --- | --- | --- |
| `rel="alternate" hreflang="en"` | Bản dành cho tiếng Anh của nội dung tương ứng. | Trang trợ giúp Việt ↔ Anh. |
| `rel="alternate" hreflang="ja"` | Bản dành cho tiếng Nhật. | Trang hướng dẫn dịch Nhật. |
| `rel="alternate" type="application/rss+xml"` | Nguồn cấp RSS thay thế. | Blog có feed tại `/feed.xml`. |
| `rel="alternate" type="application/atom+xml"` | Nguồn cấp Atom. | Trang thông báo có feed Atom. |
| `rel="alternate" media="..."` | Phiên bản dành cho điều kiện media được mô tả. | Website cũ có URL riêng cho giao diện di động. |

**Không phải mọi `alternate` đều là bản dịch.** Vì vậy chỉ nhìn `rel="alternate"` mà bỏ qua `hreflang`, `type` hoặc `media` sẽ dẫn đến diễn giải thiếu chính xác.

Ví dụ trang tin có feed:

```html
<head>
  <meta charset="utf-8">
  <title>Tin cập nhật</title>
  <link rel="alternate"
        type="application/rss+xml"
        title="Nguồn RSS tin cập nhật"
        href="https://example.com/feed.xml">
</head>
```

Với ví dụ này, `href` trỏ đến **tài liệu RSS**, không phải bản dịch. Không dùng `hreflang` để thay cho `type` và không dùng canonical để nối trang HTML tới feed như thể chúng là hai trang trùng lặp.

## 5. `hreflang`: mô tả các phiên bản theo ngôn ngữ hoặc vùng

Một bộ trang dịch cùng chủ đề có thể là:

```text
https://example.com/vi/giao-hang   (tiếng Việt)
https://example.com/en/shipping    (tiếng Anh)
```

Mỗi trang nên có canonical **của chính phiên bản ngôn ngữ ấy**, đồng thời khai báo các bản tương ứng bằng `rel="alternate"` với `hreflang`.

### 5.1. Đặt liên kết trên trang tiếng Việt

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Chính sách giao hàng</title>
    <link rel="canonical" href="https://example.com/vi/giao-hang">
    <link rel="alternate" hreflang="vi"
          href="https://example.com/vi/giao-hang">
    <link rel="alternate" hreflang="en"
          href="https://example.com/en/shipping">
  </head>
  <body>
    <main>
      <h1>Chính sách giao hàng</h1>
      <p>Thông tin giao hàng tại Việt Nam.</p>
      <nav aria-label="Chọn ngôn ngữ">
        <a href="https://example.com/en/shipping" lang="en" hreflang="en">English</a>
      </nav>
    </main>
  </body>
</html>
```

### 5.2. Đặt liên kết trên trang tiếng Anh

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Shipping policy</title>
    <link rel="canonical" href="https://example.com/en/shipping">
    <link rel="alternate" hreflang="vi"
          href="https://example.com/vi/giao-hang">
    <link rel="alternate" hreflang="en"
          href="https://example.com/en/shipping">
  </head>
  <body>
    <main>
      <h1>Shipping policy</h1>
      <p>Shipping information for customers.</p>
      <nav aria-label="Choose language">
        <a href="https://example.com/vi/giao-hang" lang="vi" hreflang="vi">Tiếng Việt</a>
      </nav>
    </main>
  </body>
</html>
```

Các ví dụ dùng tên miền `example.com` để minh họa; khi áp dụng vào dự án, hãy thay **toàn bộ URL** bằng địa chỉ thật, truy cập được và trả đúng nội dung.

Trong hai trang trên:

- `lang="vi"` hay `lang="en"` trên `<html>` mô tả **ngôn ngữ nội dung tài liệu đang mở**.
- `hreflang="vi"` hay `hreflang="en"` trên `<link>` mô tả **ngôn ngữ của tài nguyên đích** trong nhóm trang thay thế.
- `hreflang` trên liên kết hiển thị `<a>` cung cấp gợi ý về ngôn ngữ của **trang đích**; `lang` trên văn bản liên kết chỉ ngôn ngữ **của nhãn liên kết**. Hai thuộc tính không thay thế nhau.
- Hai trang cùng liệt kê **cả hai phiên bản, bao gồm chính nó**. Cách khai báo đối xứng này giúp máy tìm kiếm nhận biết quan hệ hai chiều.
- Cả hai trang đều có **canonical riêng**; bản tiếng Anh không canonical về bản tiếng Việt chỉ vì dịch từ cùng một bài.

### 5.3. Chọn giá trị `hreflang` phù hợp

Các nhãn ngôn ngữ được biểu diễn theo quy ước **BCP 47**, thường gồm ngôn ngữ và có thể thêm vùng hoặc hệ chữ khi cần:

| Giá trị | Ý nghĩa | Khi nên dùng |
| --- | --- | --- |
| `vi` | Tiếng Việt, không giới hạn riêng một vùng. | Có một trang tiếng Việt chung. |
| `en` | Tiếng Anh chung. | Có một bản tiếng Anh chung. |
| `en-US` | Tiếng Anh cho Hoa Kỳ. | Nội dung/dịch vụ thực sự phục vụ khu vực Hoa Kỳ. |
| `en-GB` | Tiếng Anh cho Vương quốc Anh. | Có phiên bản riêng phục vụ khu vực này. |
| `zh-Hans` | Tiếng Trung chữ giản thể. | Cần phân biệt hệ chữ. |
| `zh-Hant` | Tiếng Trung chữ phồn thể. | Cần phân biệt hệ chữ. |

Không dùng `en_UK` hay viết tên ngôn ngữ như `English` trong giá trị `hreflang`. **Vùng địa lý không phải ngôn ngữ**: `en-US` và `en-GB` vẫn là tiếng Anh, nhưng nhắm đến hai thị trường khác nhau khi sản phẩm có biến thể thực sự.

Một số công cụ tìm kiếm, như Google Search, nhận **`x-default`** để chỉ URL dự phòng hoặc trang chọn ngôn ngữ khi không có bản phù hợp:

```html
<!-- Tín hiệu theo quy ước của công cụ tìm kiếm hỗ trợ x-default. -->
<link rel="alternate" hreflang="x-default"
      href="https://example.com/chon-ngon-ngu">
```

`x-default` là **quy ước riêng được một số máy tìm kiếm sử dụng**, không phải thẻ ngôn ngữ thông thường biểu thị một tiếng nói theo BCP 47. Nếu dùng, nên kiểm tra hướng dẫn hiện hành của công cụ tìm kiếm và bảo đảm URL đích là trang đích hợp lý cho người dùng không thuộc những bản đã chỉ định.

### 5.4. Các phiên bản nên liên kết qua lại

Với nhóm gồm tiếng Việt, tiếng Anh và tiếng Nhật, mỗi trang nên khai báo cùng tập đích tương ứng, gồm **liên kết tự thân**. Nếu trang A trỏ `hreflang` đến B nhưng B không nhận biết A, một số công cụ tìm kiếm có thể không xác nhận đầy đủ cặp tương ứng đó.

Một bảng ánh xạ trước khi viết HTML giúp tránh lỗi:

| Phiên bản | Canonical tại trang đó | Các alternate cần công bố trong nhóm |
| --- | --- | --- |
| Việt | `https://example.com/vi/giao-hang` | `vi` → URL Việt; `en` → URL Anh. |
| Anh | `https://example.com/en/shipping` | `vi` → URL Việt; `en` → URL Anh. |

**Điều cần nhớ:** `hreflang` hữu ích khi mỗi URL thực sự đưa người dùng đến **nội dung tương ứng** ở ngôn ngữ/vùng được chỉ định. Một URL gắn `hreflang="en"` nhưng luôn chuyển mọi người trở lại bản tiếng Việt là một mối quan hệ không đáng tin cậy.

## 6. Kết hợp canonical và alternate mà không tạo tín hiệu mâu thuẫn

Hãy hình dung ba địa chỉ:

```text
https://example.com/vi/giao-hang
https://example.com/vi/giao-hang?utm_campaign=summer
https://example.com/en/shipping
```

Quan hệ hợp lý:

```mermaid
flowchart TB
    V["Trang Việt: /vi/giao-hang"]
    VT["Bản Việt có tham số theo dõi"]
    E["Trang Anh: /en/shipping"]
    VT -->|canonical| V
    V <-->|alternate + hreflang| E
    V -.->|canonical tự thân| V
    E -.->|canonical tự thân| E
```

Điều này có nghĩa:

1. Bản Việt chứa `utm_campaign` có thể canonical đến URL Việt sạch nếu **nội dung chính giống nhau**.
2. Bản Việt chuẩn có canonical về chính nó.
3. Bản Anh chuẩn cũng có canonical về chính nó.
4. Hai bản Việt–Anh khai báo nhau là alternate theo ngôn ngữ (và khai báo tự thân).

**Không nên** cho bản Anh canonical đến URL Việt khi bản Anh là phiên bản dịch có nội dung riêng. Canonical chéo như vậy dễ khiến máy tìm kiếm chỉ xem bản Việt là đại diện và làm suy yếu mục đích duy trì bản Anh độc lập.

Lưu ý khi cùng dùng các cơ chế:

| Tình huống | Nên làm | Tránh |
| --- | --- | --- |
| Bản URL theo dõi | Canonical đến URL sạch cùng ngôn ngữ khi nội dung tương đương. | Canonical đến trang chủ nếu bài đang xem không phải trang chủ. |
| Bản dịch tiếng Anh | Canonical tự thân; alternate qua lại với bản Việt. | Canonical bản Anh về URL Việt. |
| Phiên bản di động độc lập | Hiểu quan hệ URL desktop/mobile, kiểm tra hướng dẫn riêng của công cụ tìm kiếm. | Coi đường dẫn mobile là bản dịch và gắn `hreflang` sai. |
| Trang chỉ tồn tại nhờ bộ lọc hữu ích | Đánh giá giá trị nội dung riêng trước khi chọn canonical. | Gộp mọi trang lọc thành trang danh mục mặc định theo thói quen. |
| Đường dẫn cũ được thay hẳn | Cân nhắc chuyển hướng vĩnh viễn, cập nhật liên kết nội bộ. | Giữ các chuỗi redirect/canonical vòng lặp. |

## 7. Các tình huống dễ sai khi website mở rộng

### 7.1. Tham số URL: theo dõi khác với nội dung

Các tham số như `utm_source`, `utm_medium`, `utm_campaign` thường chỉ ghi nguồn truy cập. Nếu bỏ chúng mà nội dung chính không thay đổi, trang có thể canonical về URL sạch. Nhưng các tham số như `page`, `q`, `category`, `sort`, `color` **có thể làm nội dung khác**.

```text
/san-pham?utm_source=newsletter  → có thể giống /san-pham
/san-pham?page=2                → danh sách sản phẩm có thể khác trang 1
/tim-kiem?q=may-anh             → kết quả tìm kiếm riêng
/ao?mau=den                    → có thể là biến thể sản phẩm riêng
```

Không tồn tại quy tắc “cứ có dấu `?` thì canonical về URL không tham số”. Trước khi gắn canonical, cần kiểm tra nội dung người dùng thấy, mục đích tìm kiếm và kế hoạch lập chỉ mục của chính dự án.

### 7.2. Phân trang

Nếu `/bai-viet?page=1` và `/bai-viet?page=2` chứa **các nhóm bài khác nhau**, tùy chiến lược của trang, mỗi URL có thể tự canonical. Đừng chỉ vì cùng tiêu đề “Danh sách bài viết” mà canonical mọi trang về trang đầu: điều đó có thể làm công cụ tìm kiếm không thấy rõ nội dung các trang tiếp theo.

Các liên kết HTML hữu ích cho người dùng:

```html
<nav aria-label="Phân trang bài viết">
  <a href="/bai-viet?page=1">Trang 1</a>
  <a href="/bai-viet?page=2">Trang 2</a>
  <a href="/bai-viet?page=3">Trang 3</a>
</nav>
```

Những liên kết này tiếp tục làm việc khi JavaScript không tải. Không nên mặc định rằng `rel="prev"`/`rel="next"` giải quyết canonical hoặc được mọi máy tìm kiếm dùng như tín hiệu phân trang.

### 7.3. URL di động riêng và responsive

Một trang **responsive** có thể phục vụ cùng URL cho máy tính lẫn di động; khi đó thường không cần tạo một URL `m.example.com` tương ứng. Nếu dự án cũ có hai URL riêng, một số hướng dẫn SEO cho phép khai báo kiểu sau:

```html
<!-- Ví dụ ở trang desktop: một alternate dành cho màn hình nhỏ. -->
<link rel="alternate"
      media="only screen and (max-width: 640px)"
      href="https://m.example.com/huong-dan">
```

Trang di động có thể khai báo canonical trỏ về URL desktop tương ứng **theo mô hình URL riêng của công cụ tìm kiếm đó**, dù người dùng vẫn truy cập được bản di động. Đây là một trường hợp SEO chuyên biệt và cần kiểm tra khuyến nghị hiện hành, nhất là nếu nội dung hoặc chức năng hai URL đã khác nhau. Không sao chép mẫu trên sang một hệ thống chỉ dùng responsive một URL.

### 7.4. Nội dung biến đổi theo người dùng

Một URL có thể trả nội dung khác theo tài khoản, vị trí hoặc cookie. Nếu canonical bị tạo động theo người truy cập, máy tìm kiếm có thể gặp kết quả không nhất quán. Với trang công khai cần lập chỉ mục, nên thiết kế URL đại diện ổn định, nội dung chính dễ truy cập và các phiên bản ngôn ngữ có URL trực tiếp.

Không tự động chuyển hướng **mọi** khách truy cập theo ngôn ngữ trình duyệt đến một URL duy nhất rồi chặn khả năng truy cập các bản khác. Hãy cung cấp liên kết chuyển ngôn ngữ thật bằng `<a href="...">` để người dùng, trình duyệt và bộ thu thập có thể đi đến từng phiên bản.

## 8. Tín hiệu máy tìm kiếm và hoạt động của trình duyệt khác nhau thế nào?

### Khi trình duyệt tải trang

Trình duyệt nhận phản hồi HTTP, giải mã HTML, phân tích các thẻ trong `<head>`, tạo DOM và tải tài nguyên cần thiết. Các thẻ `link` biểu diễn quan hệ tài nguyên có thể được xử lý khác nhau tùy loại quan hệ. Tuy nhiên, `canonical` **không phải lệnh điều hướng**, và `alternate` theo ngôn ngữ **không tự chuyển giao diện** sang ngôn ngữ phù hợp người dùng.

### Khi máy tìm kiếm thu thập trang

Máy tìm kiếm có thể xem canonical/alternate trong HTML hoặc những nguồn khai báo được nó hỗ trợ, kết hợp với phản hồi HTTP, sitemap, chuyển hướng, nội dung trang và liên kết nội bộ. Quyết định **URL nào được lập chỉ mục hoặc hiển thị** vẫn do từng hệ thống quyết định. Vì vậy một thẻ đúng cú pháp chưa đủ bảo đảm URL được chọn đúng như người phát triển mong muốn.

### Khi người dùng thực hiện tác vụ

Người dùng cần liên kết điều hướng thực sự:

```html
<nav aria-label="Ngôn ngữ của trang">
  <a href="/vi/giao-hang" lang="vi" hreflang="vi">Tiếng Việt</a>
  <a href="/en/shipping" lang="en" hreflang="en">English</a>
</nav>
```

`<link rel="alternate">` trong `<head>` không thay thế các liên kết `a` có thể nhìn thấy, lấy nét và kích hoạt bằng bàn phím. Ở đây `lang` trên chữ liên kết cho biết ngôn ngữ nhãn, còn `hreflang` cung cấp thông tin ngôn ngữ trang đích. Viết HTML ngữ nghĩa còn giúp người dùng chọn bản ngôn ngữ **khi script lỗi hoặc mạng chậm**.

## 9. Quy trình thực hiện cho một website có nhiều phiên bản URL

1. **Kiểm kê URL và nội dung chính.** Ghi lại URL, ngôn ngữ, loại tài nguyên, tham số, trạng thái HTTP và xem hai trang có thật sự tương đương hay không.
2. **Chọn URL đại diện cho mỗi nội dung.** Với URL trùng lặp, xác định canonical; với URL cũ đã bỏ, cân nhắc chuyển hướng. Đừng gộp những trang có nội dung độc lập.
3. **Lập nhóm bản dịch.** Xác định các cặp URL dịch tương ứng theo từng trang cụ thể; nếu một bản dịch chưa tồn tại thì không bịa liên kết đến trang không có nội dung.
4. **Viết canonical và alternate trong `<head>` của HTML ban đầu.** Dùng URL tuyệt đối cho các đích quan trọng; bảo đảm `hreflang` và `lang` mô tả nội dung thật.
5. **Gắn liên kết chuyển ngôn ngữ cho người dùng.** Đặt liên kết `<a href>` có nhãn rõ trong giao diện để người dùng chủ động chọn phiên bản.
6. **Kiểm tra các phản hồi thực tế.** Xác nhận mã HTTP, URL đích, đường chuyển hướng, HTML nguồn, các trang dịch qua lại và khả năng tải khi JavaScript bị tắt.
7. **Theo dõi sau triển khai.** Nếu cần SEO, đối chiếu báo cáo lập chỉ mục/canonical do công cụ tìm kiếm cung cấp với những gì website khai báo; sửa các mâu thuẫn đã quan sát được.

### Bảng quyết định mẫu

| URL | Nội dung | Canonical đề xuất | Alternate theo ngôn ngữ |
| --- | --- | --- | --- |
| `/vi/giao-hang` | Chính sách giao hàng tiếng Việt | Chính URL `/vi/giao-hang` | `vi` ↔ `/vi/giao-hang`; `en` ↔ `/en/shipping`. |
| `/vi/giao-hang?utm_source=email` | Bản Việt cùng nội dung, có tham số theo dõi | `/vi/giao-hang` | Khi khai báo trên các URL chính, dùng nhóm phiên bản chuẩn nhất quán. |
| `/en/shipping` | Bản dịch tiếng Anh | Chính URL `/en/shipping` | `vi` ↔ `/vi/giao-hang`; `en` ↔ `/en/shipping`. |
| `/vi/don-hang?page=2` | Danh sách đơn trang hai, có dữ liệu riêng | Xem xét tự canonical | Không có bản dịch tương ứng thì không tạo `hreflang` giả. |

## 10. Kiểm tra và gỡ lỗi

### 10.1. Kiểm tra HTML nguồn, không chỉ DOM sau khi chạy script

Dùng **View Source** hoặc xem phản hồi HTML ở tab **Network**. Tại mỗi trang, xác nhận `<head>` có **một chỉ dẫn canonical rõ ràng**, có các alternate cần thiết và không bị plugin/template sinh ra các giá trị mâu thuẫn. Trong DevTools có thể kiểm tra thêm:

```js
// Liệt kê canonical được khai báo trong DOM hiện tại.
const canonicalLinks = [
  ...document.querySelectorAll('head link[rel~="canonical"]')
];
console.table(canonicalLinks.map(link => ({ href: link.href })));

// Liệt kê alternate theo ngôn ngữ trong DOM hiện tại.
const languageLinks = [
  ...document.querySelectorAll('head link[rel~="alternate"][hreflang]')
];
console.table(languageLinks.map(link => ({
  language: link.hreflang,
  href: link.href
})));
```

Script trên đọc **DOM hiện tại**, không khẳng định máy tìm kiếm đã nhìn thấy đúng cùng HTML. Với trang render bằng JavaScript, cần kiểm tra cả **HTML trả từ server** và cách trình thu thập thực sự kết xuất trang. Đối với metadata quyết định quan hệ URL, cung cấp thông tin ngay trong phản hồi ban đầu sẽ ổn định hơn việc đợi script tải xong mới bổ sung.

### 10.2. Kiểm tra URL đích và HTTP

- Mở từng `href` bằng trình duyệt hoặc công cụ kiểm tra phản hồi. Xác nhận trang tồn tại, mã trạng thái phù hợp và nội dung thực tế tương ứng với ngôn ngữ/tài nguyên đã khai báo.
- Đảm bảo URL canonical không rơi vào vòng lặp chuyển hướng, lỗi máy chủ hay trang chỉ dùng được sau khi đăng nhập.
- Xác nhận các URL ngôn ngữ không bị tự chuyển hướng vô điều kiện sang trang chủ hoặc một ngôn ngữ khác theo cookie.
- Kiểm tra `robots.txt`, robots meta, yêu cầu xác thực và chính sách truy cập nếu công cụ tìm kiếm không đọc được trang. Một URL bị chặn thu thập có thể khiến công cụ không quan sát được chỉ dẫn canonical/alternate trong HTML.
- Dùng [Nu HTML Checker](https://validator.w3.org/nu/) để phát hiện lỗi cấu trúc HTML; kết quả kiểm tra hợp lệ **không phải** chứng nhận chiến lược SEO đúng.

### 10.3. Kiểm tra tính nhất quán của nhóm bản dịch

Đối với mỗi nhóm `hreflang`, tự hỏi:

1. Các URL có nội dung **tương ứng**, không đơn thuần là trang chủ của hai ngôn ngữ khác nhau?
2. Có khai báo **liên kết tự thân** và **liên kết qua lại** trên các bản đang tồn tại?
3. Mỗi trang có canonical nhất quán với **phiên bản ngôn ngữ đó**?
4. `hreflang` có chính xác theo BCP 47 và phiên bản dành cho người dùng?
5. Người dùng có đổi ngôn ngữ bằng liên kết `<a>` hoạt động khi tắt JavaScript?

Trong môi trường sản phẩm, có thể sử dụng công cụ kiểm tra URL và báo cáo lập chỉ mục của máy tìm kiếm mục tiêu. Đọc **canonical do hệ thống thực tế chọn** (nếu công cụ hiển thị) và so với canonical do tác giả khai báo; đừng coi các giá trị này luôn bằng nhau.

## 11. Những lỗi và ngộ nhận thường gặp

| Ngộ nhận hoặc lỗi | Vấn đề | Hướng sửa |
| --- | --- | --- |
| “Có canonical thì trình duyệt tự chuyển trang.” | Canonical là quan hệ tài nguyên, không phải lệnh chuyển hướng. | Cần điều hướng thì dùng liên kết hoặc HTTP redirect. |
| “Mọi URL chứa `?` đều là bản trùng.” | Tham số có thể tạo nội dung riêng. | So sánh nội dung và ý định người dùng trước khi canonical. |
| “Có nhiều ngôn ngữ thì canonical hết về tiếng Việt.” | Các bản dịch có giá trị truy cập và lập chỉ mục riêng. | Canonical từng bản, nối nhau bằng alternate + `hreflang`. |
| “Gắn `hreflang` trên một trang là đủ.” | Quan hệ chéo có thể thiếu đối xứng. | Kiểm tra khai báo tự thân và qua lại ở các bản dịch. |
| “`lang="en"` trên `<html>` tương đương `hreflang="en"`.” | Một cái mô tả trang hiện tại, cái kia mô tả trang đích của liên kết. | Dùng đúng vai trò từng thuộc tính. |
| “`alternate` chỉ dùng cho bản dịch.” | Nó còn biểu thị feed và các kiểu thay thế khác. | Đọc `hreflang`, `type`, `media` trong ngữ cảnh. |
| “Tạo `hreflang` đến trang chưa dịch cũng được.” | Đích không có bản tương ứng; máy tìm kiếm và người dùng nhận tín hiệu sai. | Chỉ khai báo URL có nội dung dịch thực. |
| “Tất cả metadata chỉ cần thêm sau khi JavaScript chạy.” | Bộ thu thập và thiết bị có thể không chạy script hoặc quan sát trạng thái khác. | Xuất HTML đầy đủ từ server hoặc tệp tĩnh khi có thể. |
| “Validator báo hợp lệ nghĩa là Google chắc chắn chọn URL.” | Kiểm tra cú pháp không quyết định canonical được lập chỉ mục. | Đối chiếu URL, HTTP, nội dung và dữ liệu lập chỉ mục thực tế. |

## 12. Bài thực hành: thiết kế metadata cho ba URL

**Tình huống.** Một ứng dụng trợ giúp công khai có ba địa chỉ:

```text
A. https://example.com/vi/tra-hang
B. https://example.com/vi/tra-hang?utm_source=newsletter
C. https://example.com/en/returns
```

Giả định A và B hiển thị **cùng toàn bộ nội dung chính bằng tiếng Việt**; B chỉ bổ sung tham số đo lường truy cập. C là bản dịch tiếng Anh tương ứng với A, tồn tại ở URL riêng. Cả A và C đều truy cập công khai và có HTTP `200 OK`. Hệ thống cần người dùng lựa chọn ngôn ngữ ngay cả khi JavaScript không chạy.

**Yêu cầu:**

1. Viết ba khai báo canonical phù hợp với A, B và C. Giải thích ngắn tại sao C không nên canonical về A.
2. Viết các thẻ `<link rel="alternate" hreflang="...">` đầy đủ và qua lại cho hai trang phiên bản chính A và C.
3. Tạo `<nav>` với liên kết chuyển giữa A và C, nhãn tiếng Việt/Anh đúng ngôn ngữ và `href` thật.
4. Đề xuất cách thử khi tắt JavaScript, khi URL B được truy cập trực tiếp và khi máy chủ vô tình chuyển C về A.
5. Nêu điều bạn sẽ kiểm tra ở HTML nguồn, HTTP response và một công cụ kiểm tra lập chỉ mục trước khi kết luận cấu hình hoạt động như mong muốn.

**Tự đối chiếu sau khi làm:**

```html
<!-- A: /vi/tra-hang -->
<link rel="canonical" href="https://example.com/vi/tra-hang">
<link rel="alternate" hreflang="vi" href="https://example.com/vi/tra-hang">
<link rel="alternate" hreflang="en" href="https://example.com/en/returns">

<!-- B: /vi/tra-hang?utm_source=newsletter -->
<link rel="canonical" href="https://example.com/vi/tra-hang">

<!-- C: /en/returns -->
<link rel="canonical" href="https://example.com/en/returns">
<link rel="alternate" hreflang="vi" href="https://example.com/vi/tra-hang">
<link rel="alternate" hreflang="en" href="https://example.com/en/returns">
```

Ở A và C, liên kết đổi ngôn ngữ trong `<body>` giúp người dùng di chuyển; `alternate` trong `<head>` phục vụ việc mô tả quan hệ. B có canonical về A vì là bản trùng, còn C canonical tự thân vì là bản dịch. Nếu C chuyển về A thì phải sửa quy tắc điều hướng của hệ thống và kiểm tra lại; chỉ sửa thẻ `hreflang` sẽ không giải quyết được mâu thuẫn.

## 13. Nguồn tra cứu và phạm vi sử dụng

- [WHATWG HTML Living Standard — Link types](https://html.spec.whatwg.org/multipage/links.html#linkTypes): cách các quan hệ liên kết được mô tả trong HTML.
- [MDN — phần tử `<link>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/link): cú pháp và vị trí đặt thông tin liên kết trong tài liệu.
- [Google Search Central — Canonicalization](https://developers.google.com/search/docs/crawling-indexing/canonicalization): cách Google xem xét URL đại diện khi có nội dung trùng lặp.
- [Google Search Central — Localized versions](https://developers.google.com/search/docs/specialty/international/localized-versions): khai báo nhóm trang đa ngôn ngữ, `hreflang` và `x-default` trong Google Search.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra nhiều lỗi cú pháp và cấu trúc HTML.

Tiêu chuẩn HTML mô tả **cú pháp và ý nghĩa quan hệ**. Các hướng dẫn của từng máy tìm kiếm mô tả **cách hệ thống đó dùng tín hiệu**; cách dùng và phạm vi hỗ trợ có thể thay đổi. Khi cần lập chỉ mục trên một nền tảng cụ thể, hãy kiểm tra tài liệu của nền tảng đó cùng dữ liệu thực tế sau triển khai.

## Ghi nhớ

`canonical` dùng để **gợi ý URL đại diện** khi các địa chỉ có cùng nội dung chính. `alternate` mô tả **phiên bản liên quan**; với bản dịch, thêm `hreflang` và khai báo các trang qua lại. Mỗi bản ngôn ngữ thường giữ canonical riêng, còn URL chứa tham số theo dõi có thể canonical về URL sạch **cùng nội dung**. HTML có ngữ nghĩa và liên kết `<a href>` thật giúp người dùng chuyển phiên bản ngay cả khi JavaScript không chạy; kiểm tra HTTP và nguồn HTML mới cho thấy hệ thống thực sự đang phát ra những tín hiệu nào.
