# `rel` và mô tả quan hệ, cách ly giữa các trang được mở

Trong chương **Liên kết và URL** của học phần **WEB_HTML**, thẻ `<a>` giúp người dùng chuyển tới tài nguyên khác, còn thuộc tính `rel` bổ sung thông tin về **quan hệ giữa tài liệu hiện tại và tài nguyên được liên kết**. Một số giá trị của `rel` chỉ mang tính mô tả; một số giá trị khác ảnh hưởng trực tiếp đến cách trình duyệt mở trang và trao đổi thông tin với trang đích.

Điển hình là liên kết mở trong thẻ hoặc cửa sổ mới bằng `target="_blank"`. Khi đó, tác giả trang cần hiểu `noopener`, `noreferrer` và `opener` để kiểm soát quan hệ giữa hai ngữ cảnh duyệt. Chủ đề này gắn với mục tiêu của **WEB_HTML**: tạo tài liệu đúng ngữ nghĩa, dễ tiếp cận và vẫn sử dụng được khi CSS hoặc JavaScript tải chậm hay xảy ra lỗi.

Sau bài học, bạn có thể:

- Phân biệt chức năng của `href`, `rel`, `target` và `referrerpolicy`.
- Đọc các giá trị `rel` phổ biến trên liên kết điều hướng và phần tử `<link>` trong `<head>`.
- Giải thích `window.opener`, rủi ro khi một trang mới có thể tác động đến trang mở nó và cách `noopener` giảm rủi ro đó.
- Chọn giữa `noopener` và `noreferrer` dựa trên nhu cầu gửi thông tin referrer.
- Tạo liên kết dễ hiểu, dùng được với bàn phím và kiểm thử cách mở trang trong trình duyệt.

## 1. `href`, `rel` và `target` có nhiệm vụ khác nhau

Ví dụ một liên kết:

```html
<a
  href="https://example.org/tai-lieu"
  rel="external noopener"
  target="_blank">
  Đọc tài liệu tham khảo (mở trong thẻ mới)
</a>
```

| Thành phần | Vai trò |
| --- | --- |
| `<a>` | Tạo phần tử liên kết; với `href` hợp lệ, người dùng có thể kích hoạt bằng chuột, chạm hoặc bàn phím. |
| `href` | Chỉ định URL đích, ví dụ `https://example.org/tai-lieu`. |
| `rel` | Nêu một hoặc nhiều **loại quan hệ** của liên kết; các giá trị có thể có tác động riêng theo định nghĩa. |
| `target` | Chỉ định **ngữ cảnh duyệt** nhận kết quả điều hướng, ví dụ thẻ hiện tại hoặc thẻ mới. |
| Văn bản giữa `<a>` và `</a>` | Cho người dùng biết đích đến hoặc hành động; phải có nhãn dễ hiểu ngay cả khi CSS hay biểu tượng không tải. |

Trong ví dụ, `external` mô tả rằng đích ở bên ngoài tài liệu/trang hiện tại theo quan hệ liên kết; `noopener` kiểm soát khả năng trang mới truy cập **cửa sổ đã mở nó**. Hai từ khóa cùng nằm trong `rel` nhưng giải quyết hai vấn đề khác nhau.

`rel` không thay thế `href`. Mã sau **không trở thành liên kết điều hướng chỉ nhờ `rel`**:

```html
<a rel="external">Tài liệu tham khảo</a>
```

Nếu cần mở tài nguyên, hãy cung cấp `href`. Nếu cần thực hiện một hành động ngay trên trang như mở hộp thoại, hãy sử dụng `<button>` thay vì tạo liên kết giả bằng `href="#"` và phụ thuộc hoàn toàn vào sự kiện `click`.

### `rel` chứa nhiều từ khóa

Giá trị `rel` là danh sách **từ khóa phân cách bằng khoảng trắng**:

```html
<a href="https://example.org/bai-viet"
   target="_blank"
   rel="external noopener noreferrer">
  Mở bài viết minh họa trong thẻ mới
</a>
```

Ở đây có ba từ khóa riêng: `external`, `noopener`, `noreferrer`. Không dùng dấu phẩy hoặc dấu chấm phẩy để ngăn cách các từ khóa:

```html
<!-- Sai cách tách từ khóa: đây không phải hai token chuẩn -->
<a href="https://example.org" rel="external,noopener">Ví dụ</a>
```

Trình duyệt diễn giải những **từ khóa được nhận biết trong ngữ cảnh phần tử tương ứng**. Các giá trị không được nhận biết không tự tạo hành vi bảo mật. Tên từ khóa không phải mã JavaScript và không thay đổi nội dung chữ hiển thị của liên kết.

## 2. `rel` mô tả quan hệ của liên kết điều hướng

Với `<a href="...">` và `<area href="...">` trong image map, nhiều từ khóa `rel` mô tả ý nghĩa của đường dẫn đối với tài liệu chứa nó. Không phải từ khóa nào cũng thay đổi giao diện hoặc được mọi dịch vụ xử lý giống nhau.

| Giá trị `rel` | Ý nghĩa chính | Ví dụ sử dụng |
| --- | --- | --- |
| `external` | Liên kết dẫn tới tài nguyên được xem là nằm ngoài phần nội dung/trang hiện tại. | Liên kết tới website tham khảo khác. |
| `author` | Đích cung cấp thông tin về tác giả có liên quan tới tài liệu hoặc bài viết hiện tại. | Liên kết đến trang hồ sơ người viết. |
| `license` | Đích mô tả điều kiện cấp phép cho nội dung liên quan. | Liên kết đến trang giấy phép sử dụng. |
| `help` | Đích là tài liệu trợ giúp trong ngữ cảnh liên quan. | Liên kết “Hướng dẫn điền biểu mẫu”. |
| `prev` / `next` | Đích là tài liệu trước/sau trong một chuỗi có thứ tự. | Điều hướng các trang của một tài liệu nhiều phần. |
| `tag` | Đích là trang về chủ đề/nhãn mà tài liệu được gắn vào. | Một bài viết liên kết đến trang chủ đề HTML. |
| `nofollow` | Đưa ra tín hiệu cho hệ thống thu thập dữ liệu về việc không tán thành/không muốn đi theo quan hệ liên kết theo cách thông thường. | Liên kết do bên thứ ba cung cấp mà trang không muốn bảo chứng. |
| `ugc` | Xác định liên kết thuộc nội dung do người dùng đóng góp. | Liên kết trong bình luận của người dùng. |
| `sponsored` | Xác định quan hệ tài trợ/quảng cáo của liên kết. | Liên kết tài trợ được công bố phù hợp. |

Ví dụ mô tả tác giả và giấy phép:

```html
<article>
  <h2>Đọc tài liệu HTML</h2>
  <p>Nội dung giới thiệu cách trình duyệt xử lý liên kết.</p>

  <p>
    Tác giả:
    <a href="/tac-gia/mai-tran" rel="author">Mai Trần</a>
  </p>
  <p>
    Xem <a href="/giay-phep" rel="license">điều kiện sử dụng bài viết</a>.
  </p>
</article>
```

Giá trị `rel="author"` thông báo **quan hệ với trang tác giả**. Nó không tự biến chữ “Mai Trần” thành một thực thể `Person` trong Schema.org; đó là phạm vi của dữ liệu có cấu trúc như RDFa, microdata hoặc JSON-LD nếu ứng dụng cần. Tương tự, `license` chỉ mô tả quan hệ với tài nguyên giấy phép, không tự tạo ra giấy phép hợp pháp hay xác minh rằng nội dung thực sự có quyền phân phối.

### `nofollow`, `ugc` và `sponsored` không phải biện pháp cách ly trang

Ba từ khóa này chủ yếu phục vụ **mô tả quan hệ cho công cụ tìm kiếm hoặc hệ thống xử lý liên kết**. Chính sách của từng nền tảng có thể khác nhau; không nên coi chúng là lệnh bảo đảm công cụ thu thập sẽ không truy cập URL.

Chẳng hạn:

```html
<a href="https://example.org/binh-luan"
   rel="ugc nofollow">
  Liên kết do người dùng đăng
</a>
```

Đoạn mã này **không** chặn trang đích tiếp nhận lượt truy cập, không loại bỏ thông tin referrer và không kiểm soát `window.opener` nếu trang được mở trong ngữ cảnh mới. Muốn xử lý quan hệ giữa hai cửa sổ, phải xét `noopener` hoặc `noreferrer` riêng.

## 3. `rel` trong `<link>`: quan hệ ở cấp tài liệu

Phần tử `<link>` thường nằm trong `<head>` và không tạo một liên kết chữ để người đọc bấm như `<a>`. Cặp `rel` và `href` trên `<link>` mô tả quan hệ hoặc tài nguyên mà trình duyệt, công cụ tìm kiếm hay ứng dụng có thể sử dụng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Học về liên kết HTML</title>

  <link rel="stylesheet" href="/assets/site.css">
  <link rel="icon" href="/assets/favicon.ico">
  <link rel="canonical" href="https://example.org/bai-hoc/lien-ket">
  <link rel="alternate"
        hreflang="en"
        href="https://example.org/en/lessons/links">
</head>
<body>
  <main>
    <h1>Học về liên kết HTML</h1>
    <p>Đây là nội dung của trang.</p>
  </main>
</body>
</html>
```

| `<link rel="...">` | Vai trò điển hình |
| --- | --- |
| `stylesheet` | Tải và liên kết tệp CSS dùng để trình bày tài liệu. |
| `icon` | Chỉ định biểu tượng của trang, nơi trình duyệt có hỗ trợ. |
| `canonical` | Gợi ý cho hệ thống tìm kiếm URL chuẩn của nội dung; đây là **tín hiệu**, không phải lệnh chuyển hướng. |
| `alternate` | Nêu phiên bản thay thế, có thể đi cùng `hreflang` để chỉ phiên bản ngôn ngữ. |
| `preconnect` | Gợi ý thiết lập kết nối sớm tới một nguồn gốc tài nguyên có khả năng cần dùng. |
| `preload` | Gợi ý tải sớm một tài nguyên cụ thể; thường cần `as` đúng loại tài nguyên. |

Ví dụ `preload` cho ảnh quan trọng:

```html
<link rel="preload" as="image" href="/assets/anh-chinh.webp">
```

Không thêm `preload` hàng loạt; tải trước tài nguyên không cần thiết có thể cạnh tranh băng thông với nội dung thực sự quan trọng. Và `rel="stylesheet"` trong `<head>` không có ý nghĩa giống `rel="noopener"` trên một liên kết điều hướng mở thẻ mới.

Các ví dụ dùng đường dẫn `example.org` hoặc `/assets/...` để minh họa cú pháp; khi triển khai, tài nguyên thực tế phải tồn tại và có nội dung tương ứng. Nếu stylesheet không tải được, HTML vẫn cần giữ cấu trúc có nghĩa để người đọc tiếp cận được nội dung.

## 4. `target` quyết định nơi mở liên kết

Mặc định, một liên kết thông thường điều hướng trong **ngữ cảnh duyệt hiện tại**. Thuộc tính `target` có thể yêu cầu cách mở khác:

| Giá trị | Hành vi điển hình |
| --- | --- |
| Không có `target` hoặc `target="_self"` | Mở URL trong ngữ cảnh hiện tại. |
| `target="_blank"` | Tạo ngữ cảnh duyệt cấp cao mới, thường là thẻ mới; có thể là cửa sổ tùy trình duyệt và cài đặt người dùng. |
| `target="_parent"` | Mở trong ngữ cảnh duyệt cha nếu có; nếu không, tương tự `_self`. |
| `target="_top"` | Mở trong ngữ cảnh cấp cao nhất của cấu trúc lồng frame. |
| Tên khác như `target="tai-lieu"` | Yêu cầu điều hướng trong ngữ cảnh có tên tương ứng hoặc tạo một ngữ cảnh nếu chưa có; việc tái sử dụng chịu ảnh hưởng của quy tắc bảo mật và ngữ cảnh duyệt. |

Ví dụ:

```html
<a href="/bai-tap">Xem bài tập</a>

<a href="https://example.org/tham-khao"
   target="_blank"
   rel="noopener">
  Xem nguồn tham khảo (mở trong thẻ mới)
</a>
```

Liên kết bài tập đầu tiên không cần mở thẻ mới; người dùng có thể tự chọn mở bằng menu ngữ cảnh hoặc tổ hợp phím của trình duyệt. Liên kết thứ hai cố ý mở thẻ mới và có `rel="noopener"` để tránh duy trì quan hệ `opener`.

**Không nên mặc định dùng `target="_blank"` cho mọi liên kết ngoài.** Mở thẻ mới có thể làm người dùng khó xác định vị trí đang ở, đặc biệt khi dùng công nghệ hỗ trợ hoặc trình duyệt trên điện thoại. Chỉ dùng khi có lợi ích rõ ràng và ghi thông báo tự nhiên trong nhãn, như “(mở trong thẻ mới)”.

## 5. Vì sao trang mới có thể ảnh hưởng tới trang đã mở nó?

Khi một trang A mở trang B trong ngữ cảnh mới, trình duyệt **có thể** thiết lập quan hệ ngược từ B tới A. Trong JavaScript của B, quan hệ này thường xuất hiện qua `window.opener`.

```text
Trang A — người dùng nhấp liên kết —► Trang B (thẻ/cửa sổ mới)
   ▲                                    │
   └──────── window.opener (nếu có) ────┘
```

Nếu `window.opener` có giá trị, B giữ một tham chiếu tới ngữ cảnh A. Chính sách cùng nguồn gốc (*same-origin policy*) giới hạn nhiều thao tác đọc dữ liệu xuyên nguồn gốc, nhưng **không đồng nghĩa mọi tác động lên cửa sổ đã mở đều bị chặn**. Trong một số trường hợp, trang B có thể yêu cầu điều hướng cửa sổ A tới URL khác.

Ví dụ rủi ro được gọi là **reverse tabnabbing**:

1. Người dùng đang ở trang học tập A và mở tài liệu trên trang B trong thẻ mới.
2. Trang B không đáng tin cậy hoặc bị thay đổi sau khi liên kết được tạo.
3. Nếu B có quyền điều khiển hướng điều hướng qua tham chiếu `opener`, B có thể đưa thẻ A đến một trang giả mạo.
4. Người dùng quay lại thẻ A, tưởng đó vẫn là trang ban đầu và có thể bị lừa nhập thông tin.

Rủi ro không đòi hỏi B đọc trực tiếp DOM của A. Vấn đề là **khả năng tác động tới ngữ cảnh đã mở nó**. Để giảm bề mặt rủi ro này, hãy tránh tạo quan hệ `opener` khi trang mới không cần tương tác với trang gốc.

### Nguồn gốc (origin) và quan hệ `opener` là hai khái niệm khác nhau

Trong mô hình bảo mật web, *origin* được xác định chủ yếu bởi **scheme, host và port**. Ví dụ `https://example.org` và `http://example.org` là hai origin khác nhau; các subdomain khác nhau cũng thường là origin khác nhau.

Same-origin policy kiểm soát nhiều dạng truy cập tài nguyên và DOM giữa các origin. `noopener` lại giải quyết một việc khác: **cắt tham chiếu từ ngữ cảnh mới tới ngữ cảnh đã mở nó**. Dùng `noopener` không biến hai trang thành cùng origin, không cấp phép CORS, không chặn mọi yêu cầu mạng và không tự kiểm tra trang đích có đáng tin hay không.

## 6. `noopener`, `noreferrer` và `opener` khác nhau thế nào?

| `rel` | Quan hệ `window.opener` khi mở ngữ cảnh mới | Thông tin trang nguồn (referrer) | Mục đích |
| --- | --- | --- | --- |
| `noopener` | Ngăn cấp tham chiếu tới trang mở, nên `window.opener` ở trang mới thường là `null`. | **Không tự chặn** gửi referrer; còn tùy chính sách referrer. | Tách quan hệ giữa các ngữ cảnh. |
| `noreferrer` | Cũng dẫn đến hành vi **noopener**. | Yêu cầu không gửi thông tin `Referer` của lượt điều hướng đó. | Giảm chia sẻ thông tin trang nguồn, đồng thời cắt quan hệ opener. |
| `opener` | Có thể yêu cầu duy trì quan hệ opener khi chủ động mở ngữ cảnh mới, kể cả trường hợp quy tắc mặc định là noopener. | Không tự quyết định chính sách referrer. | Chỉ dùng khi ứng dụng thật sự cần tương tác qua opener và đã thiết kế bảo mật phù hợp. |

Trường hợp thường dùng:

```html
<!-- Muốn mở thẻ mới nhưng vẫn cho phép gửi referrer theo chính sách -->
<a href="https://example.org/tai-lieu"
   target="_blank"
   rel="noopener">
  Mở tài liệu tham khảo trong thẻ mới
</a>

<!-- Muốn mở thẻ mới và không gửi referrer -->
<a href="https://example.org/tai-lieu"
   target="_blank"
   rel="noopener noreferrer">
  Mở tài liệu mà không gửi trang nguồn
</a>
```

Về tác dụng `opener`, chỉ `noreferrer` đã đủ tạo hiệu ứng `noopener`; việc viết cả hai như ở ví dụ thứ hai giúp thể hiện **rõ hai chủ ý** và dễ đọc khi kiểm tra mã nguồn.

### Vì sao một số tài liệu nói `target="_blank"` đã an toàn?

Theo hành vi tiêu chuẩn HTML hiện đại và các trình duyệt phổ biến ngày nay, liên kết `<a target="_blank">` thường có cơ chế **noopener ngầm định**. Nếu muốn giữ opener, có thể phải khai báo `rel="opener"` một cách tường minh.

Tuy nhiên, khi viết tài liệu dễ kiểm tra và cần hỗ trợ môi trường cũ, khai báo:

```html
<a href="https://example.org"
   target="_blank"
   rel="noopener">
  Mở trang tham khảo trong thẻ mới
</a>
```

vẫn có ích: người đọc mã thấy ngay chủ ý bảo vệ quan hệ opener, không cần dựa vào sự hiểu biết về phiên bản trình duyệt. Cũng không nên kết luận một liên kết **không có `rel="noopener"` là chắc chắn khai thác được** trên trình duyệt hiện đại; phải xét hành vi thực tế của trình duyệt và cách trang được mở.

### Khi nào mới dùng `rel="opener"`?

Một ứng dụng cũ có thể mở trang đăng nhập/ủy quyền trong cửa sổ phụ và cần cửa sổ đó giao tiếp với trang mở. Đây là trường hợp **thiết kế tích hợp có kiểm soát**, thường cần kiểm tra origin của thông điệp, quản lý vòng đời cửa sổ và cơ chế xác thực phù hợp. Với một liên kết tài liệu hoặc trang ngoài thông thường, **không có lý do để cấp lại opener**.

Tránh dùng `rel="opener"` cùng `noreferrer` hoặc `noopener` với kỳ vọng có thể vừa giữ vừa cắt cùng một quan hệ. Hãy chọn cơ chế phù hợp với thiết kế. Khi cần trao đổi dữ liệu giữa các cửa sổ, xem xét giao thức truyền thông được kiểm tra nguồn gửi thay vì dựa vào sự tồn tại đơn thuần của `window.opener`.

## 7. `Referer`, `noreferrer` và `referrerpolicy`

Khi điều hướng từ trang A đến B, trình duyệt có thể gửi **HTTP request header `Referer`** để B biết một phần hoặc toàn bộ địa chỉ trang nguồn, tùy chính sách. Tên header trong giao thức được viết là `Referer` (thiếu một chữ `r` so với từ *referrer* trong tiếng Anh); tên thuộc tính HTML lại là `referrerpolicy`.

Ví dụ:

```html
<a href="https://example.org/huong-dan"
   target="_blank"
   rel="noopener"
   referrerpolicy="no-referrer">
  Xem hướng dẫn trong thẻ mới
</a>
```

Ở đây:

- `rel="noopener"` xử lý **tham chiếu giữa hai ngữ cảnh duyệt**.
- `referrerpolicy="no-referrer"` yêu cầu **không gửi `Referer`** trong lượt điều hướng qua liên kết này.

Nếu mục tiêu là cả hai, bạn cũng có thể dùng `rel="noreferrer"` (vốn kéo theo noopener). Tách thành `noopener` và `referrerpolicy` hữu ích khi bạn muốn diễn đạt rõ từng cơ chế bảo vệ hoặc sử dụng chính sách referrer tinh chỉnh hơn.

Một số chính sách phổ biến:

| Giá trị `referrerpolicy` | Ý nghĩa khái quát |
| --- | --- |
| `no-referrer` | Không gửi header `Referer` trong lượt yêu cầu thuộc phạm vi chính sách. |
| `origin` | Chỉ gửi **origin** của trang nguồn, không gồm đường dẫn và chuỗi truy vấn. |
| `same-origin` | Chỉ gửi referrer khi yêu cầu nằm trong cùng origin; không gửi tới origin khác. |
| `strict-origin-when-cross-origin` | Với yêu cầu cùng origin, thường gửi URL nguồn phù hợp; với yêu cầu khác origin qua HTTPS an toàn, chỉ gửi origin; không gửi khi hạ cấp từ kết nối an toàn xuống không an toàn. |

Trình duyệt hiện đại thường áp dụng `strict-origin-when-cross-origin` khi không có chính sách khác, nhưng trang còn có thể bị chi phối bởi header HTTP `Referrer-Policy`, metadata và thiết lập của môi trường. Đừng giả định URL đầy đủ luôn bị gửi đến website ngoài.

**`noopener` không tự ngăn referrer**, và **`referrerpolicy="no-referrer"` không tự cắt `window.opener`**. Đây là hai trục khác nhau; `noreferrer` là một từ khóa `rel` có tác động tới cả hai.

Ngay cả khi referrer bị chặn, trang đích vẫn có thể biết dữ liệu mà người dùng chủ động gửi trong URL, nội dung biểu mẫu hoặc yêu cầu mạng. Ví dụ, nếu `href` chứa mã truy cập trong query string, `noreferrer` không xóa mã đó khỏi URL đích. Do đó, không đặt thông tin bí mật vào liên kết.

## 8. Ví dụ trang HTML hoàn chỉnh: quan hệ rõ ràng, luồng bàn phím hợp lý

Trang sau có nội dung tự đọc được khi JavaScript không chạy. Phần lớn liên kết mở trong thẻ hiện tại; một liên kết tham khảo được mở trong thẻ mới và có `noopener`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn liên kết an toàn</title>
  <style>
    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    nav ul { display: flex; flex-wrap: wrap; gap: 1rem; }
    a { overflow-wrap: anywhere; }
    a:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Học HTML qua ví dụ</h1>
    <nav aria-label="Điều hướng tài liệu">
      <ul>
        <li><a href="#gioi-thieu">Giới thiệu</a></li>
        <li><a href="#tham-khao">Tham khảo</a></li>
      </ul>
    </nav>
  </header>

  <main>
    <article>
      <h2 id="gioi-thieu">Liên kết có ý nghĩa</h2>
      <p>
        Dùng phần tử liên kết cho việc điều hướng
        và cung cấp nhãn mô tả đích đến.
      </p>

      <p>
        Tác giả:
        <a href="/tac-gia/mai-tran" rel="author">Mai Trần</a>.
      </p>
      <p>
        Xem <a href="/giay-phep" rel="license">giấy phép sử dụng nội dung</a>.
      </p>

      <section id="tham-khao" aria-labelledby="tieu-de-tham-khao">
        <h3 id="tieu-de-tham-khao">Nguồn tham khảo</h3>
        <p>
          <a href="https://example.org/huong-dan"
             rel="external noopener"
             target="_blank">
            Đọc hướng dẫn bên ngoài (mở trong thẻ mới)
          </a>
        </p>
        <p>
          <a href="/tro-giup" rel="help">Hướng dẫn sử dụng trang</a>
        </p>
      </section>
    </article>
  </main>
</body>
</html>
```

Tự kiểm tra mẫu:

1. Mọi liên kết có **`href`** và nhãn hữu ích. Các URL bắt đầu bằng `/` là đường dẫn ví dụ trong cùng website; URL `example.org` là địa chỉ minh họa, phải thay khi triển khai.
2. `rel="author"`, `rel="license"`, `rel="help"` mô tả quan hệ; chúng không thay đổi luồng Tab.
3. Liên kết tham khảo có `target="_blank"` nên người dùng được thông báo trong nhãn; `noopener` ngăn cấp tham chiếu opener.
4. `nav`, `main`, `article`, `section`, tiêu đề và danh sách có ý nghĩa ngay cả khi tệp CSS không tải.
5. Không cần JavaScript để mở liên kết. Trình duyệt có thể điều hướng bằng bàn phím hoặc thao tác chạm theo hành vi HTML gốc.

Nếu trong sản phẩm muốn **không gửi referrer** đến đích bên ngoài, hãy bổ sung `noreferrer` vào `rel` sau khi cân nhắc nhu cầu phân tích nguồn truy cập và hành vi của dịch vụ đích.

## 9. Nếu mở cửa sổ bằng JavaScript thì sao?

`rel` là cơ chế được áp dụng cho những phần tử liên kết phù hợp trong HTML. Nếu một ứng dụng dùng API `window.open()` để mở cửa sổ, cần kiểm soát quan hệ opener ở lời gọi API:

```js
// Nên gọi trực tiếp từ thao tác có chủ ý của người dùng.
window.open(
  "https://example.org/huong-dan",
  "_blank",
  "noopener"
);
```

Để yêu cầu cả không gửi referrer:

```js
window.open(
  "https://example.org/huong-dan",
  "_blank",
  "noopener,noreferrer"
);
```

Các chuỗi trong tham số thứ ba là **window features** của `window.open`, không phải chuỗi thuộc tính `rel` trên một thẻ HTML. Trình duyệt có thể chặn cửa sổ bật lên nếu lời gọi không được kích hoạt bởi tương tác người dùng. Khi dùng `noopener`, mã gọi cũng không nên dựa vào việc nhận lại tham chiếu cửa sổ mới để điều khiển nó; kết quả trả về có thể là `null`.

Với điều hướng thông thường, **`<a href>` được ưu tiên** vì đã có ngữ nghĩa, hỗ trợ bàn phím, menu ngữ cảnh và vẫn hoạt động khi JavaScript lỗi. Chỉ dùng `window.open()` khi có yêu cầu tương tác thực sự không thể đáp ứng bằng liên kết HTML.

Ứng dụng có thể còn sử dụng HTTP header `Cross-Origin-Opener-Policy` (COOP) để quản lý quan hệ giữa các nhóm ngữ cảnh duyệt ở cấp phản hồi. Đó là cơ chế **bổ sung** và có quy tắc riêng, không phải một giá trị `rel` để thay thế `noopener`. Đối với nhiệm vụ viết liên kết HTML, hãy nắm vững `target`, `noopener`, `noreferrer` trước.

## 10. Những sai lầm thường gặp

| Sai lầm | Hệ quả hoặc hiểu lầm | Cách xử lý |
| --- | --- | --- |
| Nghĩ `rel="external"` luôn mở thẻ mới | `external` mô tả quan hệ, không quyết định ngữ cảnh mở. | Chỉ dùng `target="_blank"` khi thật sự cần, và ghi rõ trong nhãn. |
| Nghĩ `rel="nofollow"` bảo vệ khỏi reverse tabnabbing | `nofollow` hướng tới hệ thống thu thập dữ liệu, không cắt quan hệ opener. | Dùng `noopener` hoặc `noreferrer` khi mở ngữ cảnh mới. |
| Nghĩ `noopener` ẩn URL nguồn khỏi trang đích | Referrer vẫn có thể được gửi theo chính sách hiện hành. | Dùng `noreferrer` hoặc thiết lập `referrerpolicy` khi cần. |
| Nghĩ `noreferrer` chặn mọi dữ liệu đi đến đích | URL đích, tham số, cookie phù hợp và yêu cầu chủ động vẫn được xử lý bình thường. | Không đưa bí mật vào URL; kiểm soát dữ liệu gửi theo thiết kế. |
| Viết `rel="noopener,noreferrer"` | Dấu phẩy tạo chuỗi từ khóa không đúng dạng phân tách chuẩn. | Viết `rel="noopener noreferrer"`. |
| Mở tất cả liên kết ngoài bằng `target="_blank"` | Nhiều thẻ mới gây rối, làm người dùng khó quay lại luồng đọc. | Để mở cùng thẻ theo mặc định; chỉ mở mới khi có lý do. |
| Dùng `rel="opener"` theo thói quen | Có thể cấp lại khả năng trang đích giữ tham chiếu tới trang mở. | Chỉ dùng khi ứng dụng có nhu cầu giao tiếp cụ thể và đã kiểm soát rủi ro. |
| Dùng `<a onclick="...">...</a>` mà không có `href` | Mất hành vi liên kết gốc; khó dùng với bàn phím hoặc khi JS lỗi. | Dùng `a[href]` cho điều hướng hoặc `button` cho hành động. |
| Nhãn liên kết chỉ ghi “Bấm vào đây” | Người dùng không đoán được đích khi đọc riêng danh sách liên kết. | Dùng nhãn mô tả tài nguyên hoặc hành động cụ thể. |
| Nghĩ `rel="canonical"` chuyển người dùng sang trang chuẩn | Nó là tín hiệu metadata cho hệ thống xử lý, không phải điều hướng. | Muốn chuyển hướng thực sự phải cấu hình điều hướng/redirect phù hợp. |

### Kiểm tra thực tế bằng trình duyệt

Trong DevTools của **trang B được mở**, bạn có thể thử:

```js
console.log(window.opener);
```

Khi B được mở bằng liên kết `target="_blank" rel="noopener"`, kết quả mong đợi là `null`. Điều này cho thấy B không giữ tham chiếu opener theo cách thông thường. Nếu mở B trong cùng thẻ, không tồn tại trang A đang mở B dưới dạng cửa sổ cha để so sánh theo cùng tình huống.

Để quan sát referrer, kiểm tra yêu cầu điều hướng trong Network của DevTools, đặc biệt là **request header `Referer`** nếu công cụ hiển thị. Hãy so sánh cùng một đích với `rel="noopener"` và `rel="noreferrer"`. Chú ý rằng chính sách của trang nguồn, HTTPS, origin của đích và trình duyệt có thể làm referrer vốn đã vắng mặt ở cả hai trường hợp; vì vậy chỉ nhìn một lượt yêu cầu chưa đủ để suy ra nguyên nhân.

## 11. Bài tập thực hành

### Bài 1: Chọn `rel` phù hợp

Một trang học HTML có:

1. Liên kết đến trang hồ sơ tác giả.
2. Liên kết đến tài liệu hướng dẫn sử dụng.
3. Liên kết bên ngoài được mở trong thẻ mới và vẫn muốn gửi referrer theo chính sách trình duyệt.
4. Liên kết bên ngoài được mở trong thẻ mới, không muốn gửi referrer.

Hãy đề xuất `rel` và `target` phù hợp cho từng trường hợp. Chỉ những liên kết thật sự cần mới dùng `target="_blank"`.

### Bài 2: Dự đoán hành vi

Giả sử một trình duyệt hỗ trợ đầy đủ các từ khóa:

```html
<a href="https://example.org/a"
   target="_blank"
   rel="noopener">A</a>

<a href="https://example.org/b"
   target="_blank"
   rel="noreferrer">B</a>

<a href="https://example.org/c"
   rel="external">C</a>
```

Hỏi:

1. Liên kết nào yêu cầu thẻ mới?
2. Liên kết nào yêu cầu ngăn gửi referrer?
3. Liên kết `C` có tự mở thẻ mới vì `external` không?
4. Trong liên kết `A`, `noopener` có đồng nghĩa với không gửi referrer không?

### Bài 3: Tìm lỗi trong liên kết

```html
<a href="https://example.org/nguon"
   target="_blank"
   rel="external,nofollow">Bấm vào đây</a>
```

Hãy sửa cách viết `rel`, bổ sung cơ chế cách ly phù hợp và thay nhãn liên kết sao cho người dùng biết tài nguyên sẽ mở trong thẻ mới.

### Bài 4: So sánh liên kết HTML với API JavaScript

Vì sao liên kết:

```html
<a href="https://example.org/tai-lieu"
   target="_blank"
   rel="noopener">Mở tài liệu tham khảo trong thẻ mới</a>
```

thường phù hợp hơn cho điều hướng nội dung so với một `<span onclick="window.open(...)">`? Nếu buộc phải dùng `window.open()`, cần khai báo tính năng nào để tránh cấp `opener`?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Trang tác giả dùng `rel="author"`; trang trợ giúp dùng `rel="help"`. Trường hợp (3) dùng `target="_blank" rel="external noopener"` khi `external` mô tả đúng quan hệ; không cần `noreferrer` nếu vẫn muốn trình duyệt có thể gửi referrer. Trường hợp (4) dùng `target="_blank" rel="noopener noreferrer"`. Với hai trường hợp đầu, có thể giữ cách mở cùng thẻ mặc định.

**Bài 2:** A và B yêu cầu mở ngữ cảnh mới. B có `noreferrer`, nên không gửi referrer và cũng ngăn opener. C có `external` nhưng không có `target="_blank"`, nên mở theo hành vi thông thường. A có `noopener` chỉ để ngăn opener; referrer vẫn theo chính sách áp dụng.

**Bài 3:** Ví dụ sửa:

```html
<a href="https://example.org/nguon"
   target="_blank"
   rel="external nofollow noopener">
  Đọc nguồn tham khảo (mở trong thẻ mới)
</a>
```

Chỉ giữ `nofollow` khi trang có lý do phù hợp để gắn tín hiệu này; không thêm chỉ vì liên kết nằm ở website khác.

**Bài 4:** `a[href]` có ngữ nghĩa điều hướng, hỗ trợ bàn phím, menu ngữ cảnh và vẫn hoạt động khi JavaScript không tải. `span` không có những hành vi liên kết gốc. Với API, dùng `window.open(url, "_blank", "noopener")`; nếu cần bỏ referrer, có thể dùng `"noopener,noreferrer"` trong tham số window features (cú pháp này khác với danh sách token của thuộc tính HTML `rel`).

</details>

## Ghi nhớ

- `href` quyết định **URL đích**, `target` quyết định **nơi mở**, còn `rel` mô tả **quan hệ** và có thể kích hoạt những hành vi đã được chuẩn định nghĩa.
- `rel="author"`, `license`, `help`, `external`, `nofollow`... phục vụ những mục đích khác nhau; không từ khóa nào trong số đó tự thay thế `noopener`.
- Khi mở một trang mới, `rel="noopener"` giúp **không cấp tham chiếu `window.opener`** cho trang đích; `rel="noreferrer"` đồng thời yêu cầu **không gửi referrer**.
- Trình duyệt hiện đại thường mặc định noopener cho `target="_blank"`, nhưng khai báo tường minh vẫn giúp mã dễ hiểu và kiểm tra.
- Ưu tiên liên kết HTML có nhãn rõ ràng, chỉ mở thẻ mới khi cần, và giữ nội dung trang có ngữ nghĩa để vẫn dùng được khi CSS hoặc JavaScript gặp lỗi.

Hiểu đúng quan hệ giữa **tài liệu, đường dẫn, ngữ cảnh duyệt và chính sách referrer** giúp liên kết vừa truyền đạt ý nghĩa cho người đọc, vừa tránh mở ra những khả năng tương tác giữa các cửa sổ mà ứng dụng không cần.
