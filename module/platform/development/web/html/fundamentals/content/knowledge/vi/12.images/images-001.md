# `<img>`, `src` và lựa chọn định dạng ảnh theo mục đích

Một trang giới thiệu khóa học có thể cần ảnh chụp lớp học, biểu tượng thương hiệu, ảnh chụp màn hình một đoạn mã và sơ đồ cấu trúc DOM. Tất cả đều có thể được đưa vào HTML bằng `<img>`, nhưng **không nên dùng cùng một định dạng cho mọi loại hình ảnh**: ảnh chụp thường phù hợp với định dạng nén tốt cho ảnh nhiều màu, còn logo hoặc sơ đồ đường nét cần giữ chi tiết sắc nét.

Bài thuộc chương **Hình ảnh** trong module **WEB_HTML**. Bạn sẽ học cách viết phần tử `<img>` đúng ngữ nghĩa và dễ tiếp cận, khai báo URL ảnh bằng `src`, chọn định dạng theo nội dung, và kiểm tra cách trình duyệt tải ảnh, tạo DOM, dự phòng khi mạng chậm hoặc tài nguyên không còn tồn tại.

Sau bài học, bạn có thể:

- Dùng `<img>`, `src` và `alt` để đưa hình ảnh có ý nghĩa vào tài liệu HTML.
- Phân giải URL tương đối, URL từ gốc website và URL tuyệt đối của tài nguyên ảnh.
- Chọn JPEG, PNG, WebP, AVIF, SVG hoặc GIF theo loại nội dung và yêu cầu hiển thị.
- Khai báo kích thước và hình ảnh đáp ứng để trang ổn định khi tải chậm.
- Sử dụng `<picture>` và `srcset` khi cần lựa chọn nguồn hoặc định dạng.
- Kiểm tra lỗi đường dẫn, định dạng, ảnh bị chặn và khả năng tiếp cận khi ảnh không hiển thị.

## 1. Phần tử `<img>` làm gì?

`<img>` là phần tử HTML dùng để **nhúng một tài nguyên hình ảnh vào nội dung tài liệu**. Trình duyệt phân tích markup, tạo nút `img` trong DOM, sau đó có thể yêu cầu tệp ảnh từ `src` và giải mã dữ liệu ảnh để hiển thị.

Cấu trúc tối thiểu thường dùng:

```html
<img src="/images/lop-hoc.jpg" alt="Người học đang thực hành HTML trên máy tính">
```

Trong đó:

| Thành phần | Vai trò |
| --- | --- |
| `<img>` | Phần tử mang ngữ nghĩa hình ảnh được nhúng trong nội dung. |
| `src` | Địa chỉ URL của tài nguyên ảnh, có thể là tương đối hoặc tuyệt đối. |
| `alt` | Văn bản thay thế diễn đạt thông tin hoặc chức năng của ảnh trong ngữ cảnh trang. |

`<img>` là **phần tử rỗng** (*void element*), không có nội dung con và **không có thẻ đóng `</img>`** trong tài liệu HTML. Viết `<img ...>` là đủ.

Một số phần tử ảnh có ý nghĩa chỉ khi chúng nằm trong ngữ cảnh phù hợp. Ví dụ, ảnh chụp màn hình một thao tác có thể cần `alt` mô tả điều người học phải quan sát, trong khi họa tiết trang trí cạnh tiêu đề có thể cần `alt=""`.

## 2. Ví dụ trang HTML có hình ảnh

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Giới thiệu HTML | Học Web</title>
</head>
<body>
  <main>
    <h1>Khám phá cấu trúc tài liệu HTML</h1>

    <p>Trình duyệt phân tích HTML và xây dựng cây DOM.</p>

    <figure>
      <img
        src="/images/so-do-dom.png"
        alt="Cây DOM gồm html, hai nhánh head và body; body chứa h1 và p"
        width="800"
        height="450"
      >
      <figcaption>
        Ví dụ cấu trúc DOM của một tài liệu HTML đơn giản.
      </figcaption>
    </figure>
  </main>
</body>
</html>
```

Từ ví dụ này, hãy phân biệt ba phần:

1. `<img>` nhúng ảnh vào nội dung của `<main>`.
2. `alt` cung cấp thông tin thay thế nếu ảnh không được hiển thị hoặc khi công nghệ hỗ trợ cần tiếp cận nội dung ảnh.
3. `<figure>` nhóm hình và `<figcaption>` bổ sung chú thích trực quan. Chú thích không thay thế mọi vai trò của `alt`; hai phần có thể bổ sung nhau.

Mã trên giả định website thực sự cung cấp tệp `/images/so-do-dom.png`. **Đường dẫn đúng cú pháp không bảo đảm ảnh tồn tại** trên máy chủ.

## 3. `src`: URL của ảnh được xác định như thế nào?

`src` chứa URL mà trình duyệt dùng để xác định tài nguyên. Ví dụ, giả sử trang đang ở:

```text
https://hoc.example/bai-hoc/html/gioi-thieu.html
```

Nếu tài liệu không có `<base href>` làm thay đổi URL cơ sở, các giá trị sau được phân giải như sau:

| `src` trong HTML | URL ảnh được phân giải |
| --- | --- |
| `images/anh.jpg` | `https://hoc.example/bai-hoc/html/images/anh.jpg` |
| `../images/anh.jpg` | `https://hoc.example/bai-hoc/images/anh.jpg` |
| `/images/anh.jpg` | `https://hoc.example/images/anh.jpg` |
| `https://static.example/anh.jpg` | `https://static.example/anh.jpg` |
| `//static.example/anh.jpg` | `https://static.example/anh.jpg` |

Giải thích:

- `images/anh.jpg`: đường dẫn tương đối theo thư mục của URL cơ sở.
- `../images/anh.jpg`: đi lên một cấp thư mục tính từ URL cơ sở.
- `/images/anh.jpg`: lấy đường dẫn từ gốc của **origin trong URL cơ sở**.
- `https://...`: URL tuyệt đối, đã xác định giao thức và tên máy chủ.
- `//static.example/anh.jpg`: URL không ghi giao thức, kế thừa giao thức của URL cơ sở; trong đa số mã nguồn mới, nên viết đầy đủ `https://` để dễ hiểu.

Ví dụ liên kết đến ảnh lưu ở một máy chủ tĩnh:

```html
<img
  src="https://static.example/images/lop-hoc.webp"
  alt="Ba học viên thực hành giao diện web"
>
```

### Ảnh hưởng của `<base href>`

Nếu trong `<head>` có:

```html
<base href="https://static.example/khoa-html/">
```

thì `src="images/anh.png"` sẽ được phân giải thành `https://static.example/khoa-html/images/anh.png`, ngay cả khi trang HTML nằm trên `hoc.example`.

`<base>` ảnh hưởng nhiều URL tương đối của cả tài liệu, không chỉ ảnh. Đừng đặt base sang CDN chỉ để đổi đường dẫn ảnh nếu liên kết và biểu mẫu còn cần trỏ về website chính; khi đó, viết URL ảnh cụ thể sẽ dễ kiểm soát hơn.

### URL có tham số

Với URL ảnh có nhiều tham số truy vấn, dấu `&` phân cách tham số cần escape thành `&amp;` **trong mã nguồn HTML**:

```html
<img
  src="/images/render?id=42&amp;width=800"
  alt="Sơ đồ DOM của bài 42"
>
```

Nếu ký tự `&` thuộc **giá trị của một tham số**, cần mã hóa URL cho giá trị đó trước. Escape HTML và mã hóa URL là hai bước khác nhau.

## 4. Trình duyệt tải và hiển thị ảnh ra sao?

Quá trình ở mức khái quát:

```text
HTML được tải và giải mã
        ↓
Trình duyệt phân tích thẻ <img>
        ↓
Nút img được tạo trong DOM
        ↓
Trình duyệt xác định nguồn ảnh phù hợp
        ↓
Yêu cầu tải tài nguyên (hoặc lấy từ bộ nhớ đệm)
        ↓
Giải mã ảnh và hiển thị trong bố cục
```

Tùy `loading`, `srcset`, `<picture>`, bộ nhớ đệm, mức ưu tiên tài nguyên và trạng thái mạng, các bước tải thực tế có thể khác nhau. Trình duyệt có thể phát hiện và bắt đầu tải tài nguyên trước khi toàn bộ DOM được dựng xong.

**Nút `img` có thể đã tồn tại trong DOM khi ảnh chưa tải xong.** Vì vậy, nội dung văn bản xung quanh và cấu trúc tài liệu nên có ý nghĩa độc lập với thành công của việc tải ảnh.

Bạn có thể quan sát:

```html
<img id="anh-bai-hoc" src="/images/so-do.png" alt="Sơ đồ của bài học">
```

```javascript
const img = document.querySelector("#anh-bai-hoc");

img.getAttribute("src");
// "/images/so-do.png" (giá trị gốc trong thuộc tính)

img.src;
// URL tuyệt đối đã phân giải

img.complete;
// true khi việc tải hoàn tất, kể cả một số trường hợp tải lỗi

img.naturalWidth;
// 0 nếu ảnh chưa có kích thước tự nhiên hoặc tải/giải mã không thành công
```

`complete` **không đủ để kết luận ảnh tải thành công**. Khi kiểm tra ảnh thành công, có thể kết hợp `complete` với `naturalWidth > 0` đối với ảnh thông thường.

Nếu URL được phân giải đúng nhưng máy chủ trả lỗi 404, định dạng không được hỗ trợ hoặc việc tải bị chính sách bảo mật chặn, phần tử ảnh vẫn tồn tại trong DOM; tài nguyên có thể không hiển thị.

## 5. Phân loại hình ảnh trước khi chọn định dạng

Việc chọn định dạng nên bắt đầu từ **nội dung của ảnh**, không phải sở thích về phần mở rộng tệp.

Một số câu hỏi thực tế:

- Ảnh là **ảnh chụp** nhiều màu và chuyển sắc liên tục, hay là **biểu tượng/đường nét**?
- Có cần **nền trong suốt** không?
- Chữ và đường nét nhỏ có cần được giữ **rõ tuyệt đối** không?
- Ảnh cần thay đổi kích thước rất nhiều nhưng vẫn sắc nét?
- Ảnh có chuyển động không? Có cần video, âm thanh hoặc điều khiển phát/dừng?
- Trình duyệt mục tiêu, phần mềm xuất ảnh và hệ thống quản lý nội dung có hỗ trợ định dạng không?
- Kích thước tải xuống và tốc độ giải mã có phù hợp với thiết bị người học không?

Bảng định hướng:

| Định dạng | Điểm mạnh | Hạn chế/cân nhắc | Tình huống thường phù hợp |
| --- | --- | --- | --- |
| **JPEG/JPG** | Nén mất dữ liệu hiệu quả cho ảnh chụp; tương thích rộng. | Không hỗ trợ trong suốt alpha; nén mạnh dễ làm mờ chữ và đường nét. | Ảnh lớp học, phong cảnh, chân dung. |
| **PNG** | Nén không mất dữ liệu; hỗ trợ trong suốt; giữ đường nét/chữ sắc. | Có thể tạo tệp khá lớn với ảnh chụp nhiều màu. | Ảnh chụp màn hình, hình minh họa cần giữ từng pixel, ảnh nền trong suốt. |
| **WebP** | Có chế độ nén mất và không mất dữ liệu, hỗ trợ alpha và ảnh động; thường giảm dung lượng so với định dạng cũ trong nhiều trường hợp. | Chất lượng và hiệu quả phụ thuộc bộ mã hóa/cấu hình; cần kiểm tra pipeline và thiết bị mục tiêu. | Ảnh web tối ưu, ảnh chụp và hình minh họa raster. |
| **AVIF** | Có nén hiệu quả cho ảnh nhiều màu, có thể hỗ trợ alpha, ảnh động và các đặc tính màu nâng cao. | Mã hóa có thể tốn tài nguyên; hiệu quả giải mã và mức hỗ trợ phụ thuộc môi trường. | Ảnh chụp/ảnh lớn khi đã kiểm thử chất lượng và trình duyệt mục tiêu. |
| **SVG** | Hình vector mô tả bằng XML; phóng to mà nét vẫn sắc; thường hiệu quả với hình đơn giản. | Không phù hợp để mô tả ảnh chụp phức tạp; cần thận trọng với SVG không đáng tin và cách nhúng. | Logo, icon, hình học, sơ đồ vector. |
| **GIF** | Hỗ trợ ảnh động đơn giản, định dạng lâu đời. | Giới hạn bảng màu; thường không hiệu quả cho ảnh chụp hoặc hoạt ảnh dài. | Ảnh động ngắn đã có sẵn khi không thể thay thế; cân nhắc video/WebP/AVIF động. |

**Không có một định dạng “tốt nhất cho mọi ảnh”.** Chỉ tiêu dung lượng, chất lượng, khả năng hiển thị, thời gian giải mã và nhu cầu tương tác có thể đưa đến lựa chọn khác nhau.

## 6. Chọn định dạng theo mục đích cụ thể

### Ảnh chụp lớp học: JPEG, WebP hoặc AVIF

Ảnh chụp thường chứa nhiều màu và chuyển sắc. JPEG là lựa chọn dự phòng phổ biến; WebP/AVIF có thể cung cấp tệp nhỏ hơn ở mức chất lượng phù hợp.

```html
<img
  src="/images/lop-hoc.jpg"
  alt="Học viên làm việc theo nhóm trong lớp lập trình web"
  width="1200"
  height="800"
>
```

Không chuyển sang PNG chỉ vì PNG là “ảnh chất lượng cao”. Với ảnh chụp lớn, PNG có thể làm tăng đáng kể dung lượng tải mà người đọc khó nhận ra lợi ích.

### Ảnh chụp màn hình có chữ nhỏ: PNG hoặc WebP không mất dữ liệu

Ảnh chụp màn hình trình soạn thảo hoặc giao diện nhiều chữ cần giữ đường biên sắc nét:

```html
<img
  src="/images/man-hinh-trinh-soan-thao.png"
  alt="Trình soạn thảo đang mở tệp index.html với các thẻ html, head và body"
  width="960"
  height="540"
>
```

Nén mất dữ liệu quá mạnh có thể khiến chữ nhỏ xuất hiện viền nhiễu. Nếu chuyển sang WebP, hãy thử chế độ lossless hoặc so sánh vùng chữ ở kích thước hiển thị thực tế.

### Logo/icon hình học: SVG khi phù hợp

Logo gồm đường thẳng, biểu tượng và mảng màu thường phù hợp với SVG:

```html
<img
  src="/images/logo-hoc-web.svg"
  alt="Học Web"
  width="160"
  height="48"
>
```

Khi phóng to, ảnh vector không phải nội suy một lưới pixel cố định như ảnh raster. Tuy nhiên, **không phải mọi logo phức tạp đều tiết kiệm dung lượng bằng SVG**; hãy đo tệp xuất thực tế.

Nếu logo nằm cạnh chữ “Học Web” đã xuất hiện rõ trên trang, `alt` có thể cần điều chỉnh để tránh lặp thông tin, tùy chức năng của ảnh. Phần tiếp theo giải thích cách quyết định văn bản thay thế.

### Hình cần nền trong suốt: PNG, WebP hoặc AVIF có alpha

Ví dụ ảnh minh họa sản phẩm đặt trên nhiều nền giao diện. Chọn định dạng hỗ trợ kênh alpha để nền trong suốt thay vì hiển thị một hình chữ nhật màu nền cũ.

```html
<img
  src="/images/minh-hoa-may-tinh.webp"
  alt="Minh họa máy tính xách tay mở trình duyệt"
  width="480"
  height="320"
>
```

JPEG không hỗ trợ trong suốt alpha, nên nếu cần trong suốt thực sự, hãy chọn PNG, WebP, AVIF hoặc vector SVG phù hợp.

### Hình chuyển động: cân nhắc ảnh động hay video

Một chuyển động lặp ngắn có thể dùng WebP động, AVIF động hoặc GIF. Nhưng nếu nội dung dài, nhiều khung hình hoặc cần điều khiển phát/dừng, phần tử `<video>` cùng định dạng video phù hợp thường hiệu quả và dễ kiểm soát hơn.

Tránh để hoạt ảnh liên tục làm người đọc khó tập trung; cung cấp cách tạm dừng khi cần theo yêu cầu tiếp cận. Đừng coi “ảnh động tải được” là tiêu chí duy nhất.

## 7. Định dạng tệp, phần mở rộng và kiểu MIME

Tên `anh.jpg` gợi ý JPEG, `so-do.svg` gợi ý SVG, nhưng **đổi tên phần mở rộng không chuyển đổi dữ liệu ảnh**.

Ví dụ sai về ý định:

```text
anh-chup.png  → đổi tên thành anh-chup.avif
```

Sau thao tác đổi tên, byte bên trong vẫn là PNG. Trình duyệt và máy chủ có thể xử lý không đúng như mong đợi.

Để chuyển đổi, dùng công cụ xuất hoặc mã hóa ảnh phù hợp, rồi kiểm tra tệp tạo ra. Máy chủ nên cung cấp kiểu nội dung (*Content-Type*) thích hợp, ví dụ:

| Định dạng | MIME type phổ biến |
| --- | --- |
| JPEG | `image/jpeg` |
| PNG | `image/png` |
| WebP | `image/webp` |
| AVIF | `image/avif` |
| SVG | `image/svg+xml` |
| GIF | `image/gif` |

Trong HTML, `<img src>` không yêu cầu khai báo `type` như `<source>` trong `<picture>`. Trình duyệt sử dụng thông tin đáp ứng, dữ liệu ảnh và các quy tắc nhận dạng định dạng để xử lý. Khi gặp lỗi, kiểm tra cả byte ảnh thực tế và header từ máy chủ, không chỉ tên tệp.

### SVG có phải HTML không?

SVG là ngôn ngữ đánh dấu vector dựa trên XML, **không phải ảnh raster**. SVG được dùng như tệp ảnh qua `<img src="...svg">`, nhưng cách sử dụng này khác việc đưa mã SVG trực tiếp vào HTML hoặc chèn bằng iframe.

Với SVG do người dùng tải lên hoặc từ nguồn không đáng tin, cần áp dụng quy trình kiểm tra/làm sạch và chính sách bảo mật trước khi xuất bản. Không vì SVG là ảnh vector mà mặc nhiên coi mọi tệp SVG là an toàn trong mọi kiểu nhúng.

## 8. `alt`: thông tin thay thế cho hình ảnh

`alt` không chỉ là “mô tả bất kỳ thứ gì thấy trong ảnh”. Nội dung phù hợp phụ thuộc **vai trò của ảnh trên trang**.

| Vai trò của ảnh | Cách viết `alt` | Ví dụ |
| --- | --- | --- |
| Ảnh cung cấp thông tin | Mô tả thông tin mà người đọc cần nhận biết, ngắn gọn và đúng ngữ cảnh. | `alt="Sơ đồ cây DOM với body chứa h1 và p"` |
| Ảnh làm chức năng điều hướng | Diễn đạt **chức năng đích của liên kết/nút**, không chỉ hình dạng. | `alt="Về trang chủ"` cho logo là nội dung duy nhất của liên kết. |
| Ảnh thuần trang trí | Dùng `alt=""` để công nghệ hỗ trợ có thể bỏ qua. | Họa tiết đường kẻ không truyền tải nội dung. |
| Biểu đồ/sơ đồ phức tạp | Tóm tắt ngắn trong `alt` và cung cấp giải thích chi tiết trong văn bản gần ảnh. | `alt="Biểu đồ số học viên tăng qua ba tháng"`, kèm số liệu. |

Ví dụ ảnh có nội dung quan trọng:

```html
<img
  src="/images/so-do-dom.svg"
  alt="Phần tử html có hai nhánh con là head và body; body chứa h1 và p"
>
```

Ví dụ ảnh chỉ để trang trí:

```html
<h1>
  <img src="/images/hoa-tiet.svg" alt="">
  Bài học về hình ảnh HTML
</h1>
```

Trong trường hợp trang trí, văn bản heading đã truyền tải đầy đủ nội dung; đọc tên họa tiết có thể làm người dùng trình đọc màn hình mất tập trung.

Ví dụ logo nằm trong liên kết trang chủ:

```html
<a href="/">
  <img src="/images/logo.svg" alt="Về trang chủ Học Web" width="120" height="36">
</a>
```

Liên kết chỉ có hình cần tên truy cập có nghĩa. `alt` sẽ giúp cung cấp tên đó. Nếu liên kết đã có văn bản “Về trang chủ” cạnh ảnh, có thể đặt `alt=""` cho ảnh để tránh đọc lặp.

**Không đặt `alt` thành tên tệp** như “IMG_0025.jpg”, hoặc viết `alt="hình ảnh"` một cách chung chung. Không dùng `title` để thay `alt`.

### Sơ đồ cần diễn giải dài

Nếu sơ đồ thể hiện quá nhiều quan hệ, một `alt` rất dài sẽ khó nghe. Hãy đặt một câu tóm tắt trong `alt` và cung cấp phần mô tả chi tiết bằng văn bản có cấu trúc:

```html
<figure>
  <img
    src="/images/cay-dom.png"
    alt="Cây DOM: html chia thành head và body"
    width="800"
    height="460"
  >
  <figcaption>Cây DOM đơn giản của một trang HTML.</figcaption>
</figure>
<p>
  Trong sơ đồ, html là nút gốc. Hai phần tử con trực tiếp là head
  và body. Phần tử body tiếp tục có h1 và p làm con.
</p>
```

Văn bản giải thích nằm trong HTML nên vẫn đọc được khi ảnh tải lỗi hoặc khi công nghệ hỗ trợ không thể diễn giải hình.

## 9. Kích thước `width`/`height` và bố cục ổn định

`width` và `height` trên `<img>` khai báo kích thước hiển thị theo đơn vị CSS pixel trong các trường hợp thông thường. Khi hai giá trị phản ánh **tỷ lệ tự nhiên của ảnh**, trình duyệt có thể dành trước không gian phù hợp trước khi ảnh được tải xong, giảm hiện tượng nội dung bị đẩy xuống (*layout shift*).

```html
<img
  src="/images/lop-hoc.jpg"
  alt="Học viên thực hành HTML"
  width="1200"
  height="800"
>
```

Tỷ lệ của ảnh là 1200:800, tương đương 3:2. Nếu hiển thị ảnh trong vùng nhỏ hơn, có thể cho phép ảnh co theo chiều rộng:

```css
img {
  max-width: 100%;
  height: auto;
}
```

Khi đó, kích thước ảnh có thể giảm để vừa vùng chứa mà vẫn giữ tỷ lệ.

**Không thay `width="1200" height="800"` bằng `width="100%"` trong HTML**: thuộc tính kích thước HTML nhận giá trị số, còn bố cục phần trăm thuộc về CSS.

Ví dụ cấu hình sai tỷ lệ:

```html
<!-- Ảnh thực tế tỷ lệ 3:2 nhưng kích thước được khai báo là 1:1 -->
<img src="/images/lop-hoc.jpg" alt="Lớp học HTML" width="400" height="400">
```

Tùy CSS và cách trình duyệt tính bố cục, điều này có thể gây méo hình hoặc thay đổi tỷ lệ giữ chỗ. Hãy dùng kích thước tương ứng với tỷ lệ ảnh thực tế, trừ khi bạn **cố ý cắt khung ảnh bằng CSS**.

Nếu cần một ô ảnh cố định và cắt phần thừa, có thể dùng `object-fit: cover` nhưng nên đảm bảo nội dung quan trọng không bị cắt mất:

```css
.anh-bia {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
}
```

## 10. Ảnh đáp ứng với `srcset` và `sizes`

Một ảnh rộng 1600 pixel có thể không cần tải ở độ phân giải đó trên mọi màn hình nhỏ. `srcset` cho phép cung cấp nhiều nguồn ảnh theo chiều rộng hoặc mật độ điểm ảnh; `sizes` giúp trình duyệt ước lượng ảnh sẽ được hiển thị rộng bao nhiêu trong bố cục.

Ví dụ:

```html
<img
  src="/images/lop-hoc-800.jpg"
  srcset="
    /images/lop-hoc-480.jpg 480w,
    /images/lop-hoc-800.jpg 800w,
    /images/lop-hoc-1200.jpg 1200w
  "
  sizes="(max-width: 600px) 100vw, 800px"
  width="1200"
  height="800"
  alt="Nhóm học viên thảo luận bên máy tính"
>
```

Giải thích:

- Mỗi `480w`, `800w`, `1200w` mô tả **chiều rộng nội tại** của tệp ảnh tương ứng tính bằng pixel; không phải số pixel nó chắc chắn chiếm trên màn hình.
- `sizes="(max-width: 600px) 100vw, 800px"` cho biết ảnh dự kiến chiếm cả chiều rộng viewport khi viewport không quá 600px, và khoảng 800 CSS pixel trong các trường hợp còn lại.
- Trình duyệt kết hợp kích thước hiển thị dự kiến với mật độ điểm ảnh thiết bị và các điều kiện khác để chọn ứng viên phù hợp.
- `src` vẫn cung cấp một nguồn cơ bản/dự phòng cho những môi trường không áp dụng `srcset` theo cách mong đợi.

Các giá trị của `sizes` phải **phù hợp bố cục CSS thực tế**. Nếu nội dung luôn nằm trong cột tối đa 640px nhưng `sizes` ghi 1200px, trình duyệt có thể chọn ảnh lớn hơn cần thiết.

**Đừng giả định trình duyệt luôn tải chính xác tệp bạn nghĩ**: quyết định còn phụ thuộc bộ nhớ đệm, DPR, điều kiện mạng và cách chọn tài nguyên. Dùng Network trong Developer Tools để xem nguồn thực sự được lấy.

## 11. `<picture>`: lựa chọn định dạng và nguồn thay thế

Muốn ưu tiên AVIF, tiếp theo WebP, và có JPEG làm phương án phổ biến, hãy dùng `<picture>` với các phần tử `<source>` và một `<img>` ở cuối:

```html
<picture>
  <source srcset="/images/lop-hoc.avif" type="image/avif">
  <source srcset="/images/lop-hoc.webp" type="image/webp">
  <img
    src="/images/lop-hoc.jpg"
    alt="Học viên thực hành HTML tại lớp"
    width="1200"
    height="800"
  >
</picture>
```

Trình duyệt xét các `<source>` theo thứ tự và sử dụng nguồn phù hợp với điều kiện định dạng/media của môi trường. `<img>` là **phần tử hiển thị hình thực sự** và giữ `alt`, kích thước cùng nguồn dự phòng cơ bản.

Đối với nội dung này:

- `type="image/avif"` và `type="image/webp"` giúp trình duyệt bỏ qua nguồn nếu không hỗ trợ kiểu ảnh đó.
- `srcset` trên `<source>` khai báo tài nguyên được cung cấp.
- `src` của `<img>` là JPEG dự phòng khi không chọn `<source>` nào.
- `alt` thuộc `<img>`; không đặt `alt` trên từng `<source>`.
- Các phiên bản nên mô tả **cùng nội dung** và có tỷ lệ phù hợp để bố cục ổn định.

**Phân biệt hai kiểu “fallback”:** `<picture>` có thể chọn định dạng khác khi môi trường không hỗ trợ định dạng đầu tiên; nó **không bảo đảm** nếu URL AVIF được chọn nhưng trả 404, trình duyệt sẽ thử mọi `<source>` còn lại. Muốn dự phòng lỗi mạng cần thiết kế riêng, và dù vậy vẫn phải có `alt` hoặc văn bản diễn giải hữu ích.

### Khi ảnh cần thay đổi cách cắt theo màn hình

`<picture>` còn có thể thay ảnh theo điều kiện màn hình (*art direction*), chẳng hạn ảnh dọc cho điện thoại và ảnh ngang cho máy tính:

```html
<picture>
  <source
    media="(max-width: 600px)"
    srcset="/images/lop-hoc-doc.jpg"
  >
  <img
    src="/images/lop-hoc-ngang.jpg"
    alt="Giảng viên hướng dẫn nhóm học viên tại lớp"
    width="1200"
    height="675"
  >
</picture>
```

Khi nguồn ảnh có tỷ lệ khác nhau, cần tính cách giữ không gian và tránh nhảy bố cục cho từng điều kiện hiển thị. Không thay ảnh theo màn hình nếu khiến **thông tin quan trọng xuất hiện trên màn hình này nhưng biến mất trên màn hình khác**.

## 12. Tải ưu tiên, tải lười và độ tin cậy

Nếu ảnh ở rất xa phía dưới trang, tải ngay mọi ảnh lớn có thể làm tốn băng thông và tranh tài nguyên với nội dung đầu trang. Thuộc tính `loading` cho phép đưa ra gợi ý về thời điểm tải:

```html
<img
  src="/images/vi-du-phan-2.webp"
  alt="Ảnh chụp màn hình ví dụ ở phần hai"
  width="960"
  height="540"
  loading="lazy"
>
```

`loading="lazy"` gợi ý trì hoãn tải ảnh chưa cần hiển thị ngay. Cần kiểm tra thực tế vì cách trì hoãn tùy trình duyệt, khoảng cách đến viewport và các điều kiện khác.

Với **ảnh chính ở đầu trang** (ảnh quan trọng mà người dùng sắp nhìn thấy), thông thường không nên đặt `loading="lazy"` vì nó có thể làm chậm hiển thị ảnh. Có thể dùng mặc định `loading="eager"` hoặc bỏ thuộc tính:

```html
<img
  src="/images/anh-chinh.webp"
  alt="Giao diện mẫu của khóa học HTML"
  width="1200"
  height="675"
>
```

Trong một số trang, ảnh chính đặc biệt quan trọng có thể được gợi ý ưu tiên tải bằng `fetchpriority="high"`, nhưng không nên gắn mức cao cho mọi ảnh vì sẽ làm mất lợi ích ưu tiên tài nguyên.

```html
<img
  src="/images/anh-bia.webp"
  alt="Tổng quan giao diện bài học HTML"
  width="1200"
  height="675"
  fetchpriority="high"
>
```

`decoding="async"` là một gợi ý khác về cách giải mã ảnh; nó không đồng nghĩa tải ảnh ở nền hoặc bảo đảm ảnh xuất hiện ngay. Tối ưu cần đo trên thiết bị và mạng đại diện, thay vì áp dụng mọi thuộc tính cùng lúc theo công thức cứng.

### Giữ trang hữu ích khi ảnh tải chậm hoặc lỗi

Một tài liệu tốt nên:

1. Có heading và đoạn văn mô tả nội dung chính **không phụ thuộc vào hình**.
2. Có `alt` phù hợp với vai trò ảnh; với biểu đồ quan trọng, có phần diễn giải số liệu ở dạng văn bản.
3. Khai báo tỷ lệ ảnh phù hợp để giảm dịch chuyển bố cục khi tải chậm.
4. Dùng định dạng và kích thước hợp lý để giảm thời gian tải.
5. Có liên kết HTML và điều hướng hoạt động ngay cả khi JavaScript không có mặt.

Trình duyệt có thể hiện biểu tượng ảnh lỗi, văn bản thay thế hoặc giao diện khác tùy môi trường. Không nên thiết kế luồng học tập dựa trên giả định trình duyệt **chắc chắn vẽ `alt` thành chữ khi ảnh hỏng**.

## 13. Khi nào nên dùng `<img>`, `<figure>` hoặc CSS background?

| Nhu cầu | Cách tiếp cận phù hợp |
| --- | --- |
| Ảnh mang nội dung: sơ đồ bài học, ảnh chụp cần hiểu, minh họa sản phẩm | `<img>` có `alt` theo ngữ cảnh. |
| Ảnh cần chú thích riêng, có thể được tham chiếu trong bài | `<figure>` chứa `<img>` và `<figcaption>`. |
| Ảnh là trang trí thuần túy, không thêm thông tin | Có thể dùng CSS `background-image`; nếu dùng `<img>` thì thường `alt=""`. |
| Hình có nhiều thành phần cần tương tác riêng | Cân nhắc HTML cấu trúc hoặc SVG phù hợp thay vì một ảnh tĩnh duy nhất. |

Ví dụ ảnh có chú thích:

```html
<figure>
  <img
    src="/images/cau-truc-html.svg"
    alt="Cấu trúc trang gồm head và body bên trong html"
    width="720"
    height="400"
  >
  <figcaption>Hình 1. Cấu trúc tài liệu HTML cơ bản.</figcaption>
</figure>
```

CSS background là một phần của **trình bày**, không phải cách thay thế ảnh nội dung quan trọng. Người dùng tắt CSS hoặc trình đọc màn hình có thể không nhận được thông tin từ ảnh nền.

Trong ví dụ ảnh là liên kết:

```html
<a href="/khoa-hoc/html/">
  <img
    src="/images/khoa-hoc-html.webp"
    alt="Xem khóa học HTML cơ bản"
    width="320"
    height="180"
  >
</a>
```

Văn bản thay thế ở đây mô tả **chức năng của liên kết**. Không nên chỉ ghi “ảnh khóa học”, vì người dùng cần biết liên kết sẽ đưa đến đâu.

## 14. Tối ưu hóa ảnh trước khi đưa lên website

Định dạng là một lựa chọn quan trọng, nhưng **ảnh có định dạng tốt vẫn có thể quá nặng** nếu kích thước và chất lượng không phù hợp.

Quy trình đề xuất:

1. **Xác định vai trò ảnh:** nội dung, trang trí, ảnh chụp, đồ họa hoặc ảnh động.
2. **Chọn kích thước cần thiết:** xuất ảnh ở kích thước hợp lý cho bố cục và mật độ màn hình mục tiêu; cân nhắc nhiều biến thể với `srcset`.
3. **Chọn định dạng:** thử JPEG/WebP/AVIF cho ảnh chụp; PNG/WebP lossless cho ảnh chứa chữ nhỏ; SVG cho đồ họa vector phù hợp.
4. **Nén và đánh giá:** so sánh dung lượng tệp với chất lượng nhìn thấy ở kích thước người dùng thật sự xem, đặc biệt vùng chữ và cạnh sắc.
5. **Viết HTML:** cung cấp `src`, `alt`, kích thước và lựa chọn nguồn nếu cần.
6. **Đo trên trình duyệt:** xem Network, thời gian tải, ảnh có bị méo hoặc mờ, và hành vi khi mạng chậm.
7. **Kiểm tra dự phòng:** thử URL sai hoặc chặn ảnh để xác nhận nội dung chính vẫn hiểu được.

Ví dụ: nếu giao diện hiển thị ảnh chụp lớp học trong vùng rộng khoảng 400 CSS pixel, việc chỉ cung cấp một tệp 6000 pixel cho mọi thiết bị có thể gây lãng phí. Hãy cân nhắc các biến thể 400/800/1200 pixel và dùng `srcset` phù hợp với bố cục. Không cần xuất đủ mọi kích thước nếu hệ thống triển khai đơn giản không hưởng lợi rõ ràng.

### Kiểm tra ảnh mờ và ảnh nặng

Khi ảnh mờ, không chỉ tăng dung lượng hoặc đổi sang PNG. Hãy kiểm tra:

- Ảnh nguồn có đủ độ phân giải cho kích thước hiển thị và mật độ điểm ảnh không?
- Tệp đã bị nén mất dữ liệu quá mạnh chưa?
- CSS có kéo giãn ảnh nhỏ vượt kích thước tự nhiên không?
- `srcset` và `sizes` có khiến trình duyệt chọn ảnh quá nhỏ không?
- Có phải ảnh raster không phù hợp, trong khi SVG sẽ cho đường nét sắc hơn không?

Khi ảnh nặng, hãy kiểm tra kích thước pixel, chất lượng nén, định dạng, số lượng biến thể và số ảnh cùng tải.

## 15. Lỗi thường gặp và cách khắc phục

| Lỗi | Dấu hiệu / nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Viết `src="images/anh.png"` nhưng tệp nằm ở thư mục khác | Ảnh không tải, yêu cầu trả 404. | Kiểm tra URL tài liệu, `<base>` và đường dẫn thực trong Network. |
| Sai chữ hoa/chữ thường trong tên tệp | Có máy chủ phân biệt chữ hoa/chữ thường; ảnh hoạt động ở máy này nhưng lỗi ở máy khác. | Dùng đúng tên tệp và quy ước đặt tên nhất quán. |
| Đổi tên `.png` thành `.webp` mà không chuyển đổi | Dữ liệu ảnh không khớp tên/kiểu phục vụ. | Mã hóa lại bằng công cụ xuất ảnh thật sự. |
| Dùng PNG kích thước lớn cho mọi ảnh chụp | Tệp tải chậm do dung lượng cao. | So sánh JPEG/WebP/AVIF theo chất lượng chấp nhận được. |
| Dùng JPEG nén mạnh cho ảnh chụp màn hình có chữ nhỏ | Chữ nhòe hoặc nhiễu cạnh. | Thử PNG hoặc WebP lossless; chọn chất lượng phù hợp. |
| Thiếu `alt` hoặc viết `alt="ảnh"` | Người dùng không nhận được thông tin/chức năng ảnh. | Viết `alt` theo ngữ cảnh hoặc `alt=""` cho ảnh chỉ trang trí. |
| Đặt `width`/`height` sai tỷ lệ | Hình có thể méo hoặc gây nhảy bố cục. | Khai báo đúng tỷ lệ và kiểm tra CSS. |
| Gắn `loading="lazy"` cho ảnh chính đầu trang | Ảnh quan trọng có thể xuất hiện chậm. | Để eager/mặc định cho ảnh sớm được nhìn thấy. |
| Cho rằng `<picture>` tự thử lại URL hỏng | Một `<source>` được chọn nhưng ảnh vẫn lỗi. | Phân biệt fallback định dạng với lỗi mạng; sửa URL, có `alt` hữu ích. |
| Chỉ hiển thị thông tin bằng ảnh mà không có văn bản | Nội dung khó tiếp cận khi ảnh lỗi hoặc với công nghệ hỗ trợ. | Bổ sung `alt` và mô tả chi tiết ở dạng HTML nếu cần. |
| Dùng CSS background cho sơ đồ bắt buộc phải hiểu | Thông tin nằm trong phần trang trí và thiếu ngữ nghĩa ảnh. | Chọn `<img>`/`<figure>` cùng mô tả phù hợp. |
| Nạp quá nhiều ảnh độ phân giải cao cùng lúc | Tốn băng thông, chậm hiển thị nội dung chính. | Giảm kích thước, chọn định dạng, áp dụng tải lười có chọn lọc. |

## 16. Thực hành chọn định dạng và viết HTML

Giả sử đang xây dựng website giới thiệu khóa HTML với các tài nguyên đã được chuẩn bị:

| Tệp | Nội dung | Kích thước gốc |
| --- | --- | --- |
| `/images/lop-hoc.jpg` | Ảnh chụp lớp học | 1200 × 800 |
| `/images/so-do-dom.png` | Ảnh chụp sơ đồ có chữ nhỏ | 960 × 540 |
| `/images/logo-hoc-web.svg` | Logo vector | 160 × 48 |
| `/images/anh-bia.avif` | Ảnh bìa lớp học | 1200 × 675 |
| `/images/anh-bia.webp` | Cùng nội dung ảnh bìa | 1200 × 675 |
| `/images/anh-bia.jpg` | Cùng nội dung ảnh bìa | 1200 × 675 |

**Bài A — Ảnh nội dung:** Viết `<img>` cho ảnh chụp lớp học. Có `src`, `alt` mang thông tin và kích thước phù hợp.

**Bài B — Sơ đồ:** Viết `<figure>` chứa ảnh sơ đồ DOM, kèm `<figcaption>`. Giải thích vì sao cần mô tả bằng chữ nếu sơ đồ quan trọng để hiểu bài.

**Bài C — Ảnh bìa nhiều định dạng:** Viết `<picture>` ưu tiên AVIF, rồi WebP, với JPEG làm `src` dự phòng. Không đặt `alt` trên `<source>`.

**Bài D — Ảnh trang trí:** Họa tiết không cung cấp thông tin đứng cạnh tiêu đề “Khóa HTML”. Viết `<img>` để công nghệ hỗ trợ có thể bỏ qua họa tiết.

**Bài E — Dự đoán URL:** Trang có URL `https://hoc.example/html/bai-01.html` và không có `<base>`. Hai thuộc tính `src="images/logo.svg"` và `src="/images/logo.svg"` trỏ tới URL nào?

**Bài F — Tìm lỗi:** Đoạn sau có những vấn đề gì nếu ảnh thực tế có tỷ lệ 3:2, là ảnh quan trọng đầu trang và người dùng phải hiểu nội dung ảnh?

```html
<img src="/images/lop-hoc.jpg" width="400" height="400" loading="lazy">
```

Hãy thử trả lời trước khi xem phần tự đối chiếu.

### Đáp án tự đối chiếu

**Bài A:**

```html
<img
  src="/images/lop-hoc.jpg"
  alt="Học viên làm việc theo nhóm trong lớp HTML"
  width="1200"
  height="800"
>
```

**Bài B:**

```html
<figure>
  <img
    src="/images/so-do-dom.png"
    alt="Cây DOM: html có head và body; body chứa heading và đoạn văn"
    width="960"
    height="540"
  >
  <figcaption>Hình 1. Sơ đồ DOM của tài liệu HTML.</figcaption>
</figure>
<p>
  Nút html là gốc; hai nhánh con là head và body.
  Trong body có một heading và một đoạn văn.
</p>
```

`alt` và đoạn giải thích giúp người đọc tiếp cận cấu trúc quan trọng ngay cả khi không xem được ảnh.

**Bài C:**

```html
<picture>
  <source srcset="/images/anh-bia.avif" type="image/avif">
  <source srcset="/images/anh-bia.webp" type="image/webp">
  <img
    src="/images/anh-bia.jpg"
    alt="Toàn cảnh lớp học HTML"
    width="1200"
    height="675"
  >
</picture>
```

**Bài D:**

```html
<h1>
  <img src="/images/hoa-tiet.svg" alt="">
  Khóa HTML
</h1>
```

**Bài E:**

- `images/logo.svg` → `https://hoc.example/html/images/logo.svg`.
- `/images/logo.svg` → `https://hoc.example/images/logo.svg`.

**Bài F:** Đoạn này thiếu `alt` mô tả thông tin quan trọng. Giá trị `400 × 400` không cùng tỷ lệ với ảnh thật 3:2, có thể gây bố cục không đúng dự định. `loading="lazy"` có thể khiến ảnh quan trọng đầu trang tải chậm không cần thiết. Một cách sửa:

```html
<img
  src="/images/lop-hoc.jpg"
  alt="Học viên tham gia buổi thực hành HTML"
  width="1200"
  height="800"
>
```

Nếu cần hiển thị trong khung nhỏ hơn, dùng CSS để giới hạn chiều rộng mà vẫn giữ tỷ lệ.

## 17. Checklist khi đưa hình ảnh lên trang

- Ảnh có phục vụ nội dung hoặc chức năng rõ ràng, hay chỉ là trang trí?
- `src` đã phân giải đúng URL trong môi trường triển khai, kể cả khi có `<base href>` chưa?
- Định dạng có phù hợp loại ảnh: JPEG/WebP/AVIF cho ảnh chụp, PNG/lossless cho ảnh chữ nhỏ, SVG cho vector phù hợp?
- Tệp đã được xuất đúng định dạng và máy chủ trả MIME type phù hợp chưa?
- `alt` có truyền tải thông tin/chức năng cần thiết? Ảnh trang trí có `alt=""`?
- Với sơ đồ hoặc ảnh nhiều thông tin, đã có lời giải thích bổ sung ở dạng văn bản HTML chưa?
- `width`/`height` đã phản ánh tỷ lệ ảnh thực tế để tránh nhảy bố cục khi tải chậm chưa?
- Ảnh có quá lớn so với kích thước hiển thị thực tế không? Có cần `srcset`/`sizes`?
- Nếu dùng `<picture>`, các định dạng đã có cấu hình `type` và `<img>` dự phòng đúng chưa?
- `loading="lazy"` chỉ được áp dụng cho ảnh phù hợp phía dưới trang?
- Đã thử khi ảnh lỗi, mạng chậm, CSS/JavaScript lỗi và trên màn hình nhỏ chưa?
- Đã kiểm tra tab Network và các giá trị `img.src`, `img.complete`, `img.naturalWidth` khi xử lý sự cố chưa?

**Ghi nhớ:** `<img>` nhúng ảnh vào HTML, `src` chỉ nguồn tài nguyên, còn `alt` diễn đạt thông tin hoặc chức năng của ảnh theo ngữ cảnh. Chọn định dạng dựa vào **loại nội dung, chất lượng cần giữ, độ trong suốt, dung lượng và khả năng hỗ trợ**. Kết hợp kích thước chính xác, ảnh đáp ứng và văn bản thay thế để trang vẫn dễ đọc, dễ tiếp cận và ổn định khi tải chậm hoặc gặp lỗi.
