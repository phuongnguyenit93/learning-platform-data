# `object`, `embed` và các trường hợp cần nội dung thay thế

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `<object>` và `<embed>` khi đưa một tài nguyên khác vào tài liệu HTML.
- Phân biệt `data` của `object` với `src` của `embed`, và hiểu vai trò của `type`, `width`, `height`.
- Viết nội dung dự phòng (*fallback*) **bên trong `object`**, đồng thời hiểu vì sao không thể áp dụng cách tương tự cho `embed`.
- Xác định khi nào nên dùng `img`, `audio`, `video`, `iframe` hoặc liên kết tải/xem trực tiếp thay cho `object`/`embed`.
- Tạo phương án tiếp cận nội dung khi trình duyệt không hỗ trợ, tài nguyên không tải được, PDF khó sử dụng, JavaScript bị tắt hoặc mạng chậm.
- Nhận biết các cân nhắc về bảo mật, quyền riêng tư và hiệu năng khi nhúng tài liệu, đặc biệt từ nguồn bên thứ ba.
- Kiểm tra đường dẫn, loại MIME, bố cục, nội dung thay thế và trải nghiệm bàn phím bằng trình duyệt.

## 1. “Nội dung nhúng” nghĩa là gì?

Một tài liệu HTML có thể hiển thị thông tin do chính các thẻ HTML tạo ra, như tiêu đề `h1`, đoạn `p`, liên kết `a` và danh sách `ul`. Nó cũng có thể **nhúng** một tài nguyên khác vào một vùng trong trang: chẳng hạn bản PDF hướng dẫn thuê, sơ đồ tương tác, tài liệu hiển thị bởi trình xem của trình duyệt hoặc nội dung thuộc định dạng khác.

Hai phần tử HTML liên quan là:

- **`<object>`:** đại diện cho một tài nguyên ngoài; có thể chứa **nội dung HTML dự phòng** trong cặp thẻ mở–đóng.
- **`<embed>`:** tạo một vùng nhúng tài nguyên ngoài, thường thông qua cơ chế xử lý nội dung của trình duyệt; đây là **phần tử rỗng (*void element*)** nên không có nội dung con để hiển thị như fallback.

Ví dụ tổng quan với tài liệu PDF giả định:

```html
<!-- object: có nội dung HTML dự phòng bên trong -->
<object
  data="/tai-lieu/huong-dan-thue-phong.pdf"
  type="application/pdf"
  width="900"
  height="600"
>
  <p>
    Không thể xem PDF trực tiếp.
    <a href="/tai-lieu/huong-dan-thue-phong.pdf">Mở tài liệu PDF</a>.
  </p>
</object>

<!-- embed: phần tử rỗng, không chứa fallback bên trong -->
<embed
  src="/tai-lieu/huong-dan-thue-phong.pdf"
  type="application/pdf"
  width="900"
  height="600"
>
```

**Lưu ý:** các URL trên chỉ là ví dụ; trình duyệt chỉ nhúng được khi máy chủ thật sự cung cấp tài nguyên và môi trường cho phép hiển thị định dạng đó. Khả năng đọc PDF ngay trong trang khác nhau theo trình duyệt, thiết bị, cài đặt và công nghệ hỗ trợ. Vì vậy, phần còn lại của bài nhấn mạnh **phương án sử dụng được ngay cả khi khối nhúng không thành công**.

## 2. `object`: nhúng tài nguyên và đặt fallback vào trong phần tử

Một `object` thông dụng có dạng:

```html
<object
  data="/tai-lieu/quy-trinh-xem-phong.pdf"
  type="application/pdf"
  width="900"
  height="600"
>
  <p>
    Trình duyệt hiện không hiển thị được tài liệu nhúng.
    <a href="/tai-lieu/quy-trinh-xem-phong.pdf">
      Mở tài liệu ở trang riêng
    </a>.
  </p>
</object>
```

| Thành phần | Ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| `object` | Phần tử đại diện cho một tài nguyên ngoài trong tài liệu HTML. | Tài nguyên có thực sự cần nhúng hay chỉ cần liên kết? |
| `data` | URL của tài nguyên cần nhúng. | Đường dẫn hợp lệ, máy chủ trả đúng tệp. |
| `type` | Gợi ý/khai báo loại tài nguyên theo kiểu MIME, ví dụ `application/pdf`. | Kiểu đã khai báo khớp tài nguyên thực và khả năng hỗ trợ. |
| `width` | Chiều rộng vùng hiển thị được gợi ý bằng CSS pixel khi dùng giá trị số. | Có phù hợp màn hình nhỏ? |
| `height` | Chiều cao vùng hiển thị được gợi ý bằng CSS pixel khi dùng giá trị số. | Vùng có đủ chỗ cho tài liệu và bộ điều khiển? |
| Nội dung nằm giữa `<object>` và `</object>` | Nội dung **dự phòng** nếu tài nguyên không được biểu diễn bằng đối tượng. | Có cung cấp đường tiếp cận thông tin thật không? |

`data` của `object` **không phải** thuộc tính `src`; nếu sao chép ví dụ từ `embed` rồi viết `<object src="...">`, bạn sẽ không thiết lập tài nguyên của `object` theo cách mong đợi.

### Cơ chế nội dung dự phòng

Phần tử `object` có mô hình nội dung cho phép tác giả đưa HTML vào giữa thẻ mở và thẻ đóng. Nếu đối tượng nhúng không thể được trình bày, trình duyệt có thể hiển thị nội dung đó thay vì vùng đối tượng.

```html
<section aria-labelledby="so-do">
  <h2 id="so-do">Sơ đồ bố trí phòng</h2>
  <object
    data="/images/so-do-phong.svg"
    type="image/svg+xml"
    width="720"
    height="480"
  >
    <p>Không thể hiển thị sơ đồ SVG trong trình duyệt này.</p>
    <img
      src="/images/so-do-phong.png"
      alt="Sơ đồ phòng gồm cửa vào ở bên trái, khu bếp gần cửa và giường cạnh cửa sổ"
      width="720"
      height="480"
    >
  </object>
</section>
```

Trong ví dụ, trình duyệt thử trình bày SVG qua `object`. Nếu không thể trình bày đối tượng và chuyển sang nội dung dự phòng, nó có thể hiển thị đoạn văn và ảnh PNG. Tuy nhiên:

1. Nếu trình duyệt **hiển thị được SVG** nhưng nội dung SVG khó tiếp cận đối với người đọc màn hình, fallback có thể **không được hiển thị**. Vì vậy, nội dung quan trọng vẫn cần tên/mô tả bên ngoài hoặc phiên bản HTML tương đương.
2. Bản PNG dự phòng cũng có thể lỗi. Với sơ đồ chứa thông tin cần thiết, nên có **mô tả bằng văn bản hoặc bảng** bên ngoài khối nhúng.
3. Nếu tài nguyên SVG chỉ là ảnh tĩnh, `img` thường là lựa chọn đơn giản, hiệu quả và có `alt` rõ ràng hơn `object`. Đừng dùng `object` chỉ vì muốn hiển thị một bức ảnh bình thường.

### Fallback không phải điều khiển mọi lỗi của tài nguyên bên trong

Ví dụ một PDF có thể được trình duyệt mở bằng trình xem tích hợp nhưng:

- Người dùng không thao tác được bộ điều khiển trong trình xem.
- Nội dung tài liệu khó được công nghệ hỗ trợ đọc.
- Một số trang hoặc phông chữ trong PDF không hiển thị đúng.
- Tệp rất lớn khiến việc mở/đọc chậm.

Trong các tình huống đó, trình duyệt **có thể vẫn xem đối tượng là đã được hiển thị**, vì vậy đoạn fallback bên trong `object` không nhất thiết xuất hiện. **Không được coi fallback bên trong `object` là phương án tiếp cận duy nhất.** Hãy bổ sung liên kết tải/xem trực tiếp và bản tóm tắt hoặc phiên bản HTML ở **bên ngoài**:

```html
<section aria-labelledby="huong-dan">
  <h2 id="huong-dan">Hướng dẫn kiểm tra phòng trước khi thuê</h2>
  <p>
    Tài liệu gồm các phần: xác nhận tổng chi phí,
    kiểm tra điện nước và đọc điều khoản hoàn tiền cọc.
  </p>

  <object
    data="/tai-lieu/huong-dan.pdf"
    type="application/pdf"
    width="900"
    height="600"
    aria-label="Bản PDF hướng dẫn kiểm tra phòng"
  >
    <p>Không thể hiển thị PDF trong trang này.</p>
    <p><a href="/tai-lieu/huong-dan.pdf">Mở tệp PDF</a></p>
  </object>

  <p>
    <a href="/tai-lieu/huong-dan.pdf">Mở hoặc tải tệp PDF</a>.
    <a href="/cam-nang/kiem-tra-phong">Đọc bản hướng dẫn HTML</a>.
  </p>
</section>
```

Hai liên kết **bên ngoài** vẫn có mặt khi đối tượng đã hiển thị; người dùng không cần chờ cơ chế fallback kích hoạt. Đường dẫn phiên bản HTML trong ví dụ chỉ hoạt động khi website thật sự cung cấp nội dung đó.

## 3. `embed`: vùng nhúng nhưng không có nội dung fallback con

`embed` dùng `src` để trỏ tới tài nguyên:

```html
<embed
  src="/tai-lieu/mau-kiem-tra-phong.pdf"
  type="application/pdf"
  width="900"
  height="600"
  title="Biểu mẫu kiểm tra phòng dạng PDF"
>
```

Một số điểm khác `object`:

- **`src`** thay cho `data`.
- `embed` là **void element**: không có `</embed>` trong HTML; không chứa nội dung thay thế giữa thẻ mở và thẻ đóng.
- Các thuộc tính `width` và `height` vẫn có thể chỉ kích thước vùng trình bày; cần CSS responsive và kiểm thử trên màn hình nhỏ.
- `type` có thể chỉ định MIME type để giúp trình duyệt quyết định cách xử lý, nhưng không làm cho một định dạng không được hỗ trợ bỗng hoạt động.
- `title` là một cách cung cấp tên/mục đích cho vùng nhúng ở mức HTML, nhưng **không biến PDF hoặc phần nội dung bên trong thành tài liệu tiếp cận được**. Cần kiểm tra trình duyệt/công nghệ hỗ trợ thực tế.

### Không đặt nội dung dự phòng bên trong `embed`

Đoạn sau là **cách viết sai**:

```html
<!-- Sai: embed không chứa các phần tử con -->
<embed src="/tai-lieu/mau.pdf" type="application/pdf">
  <p>Không xem được PDF.</p>
</embed>
```

Khi phân tích HTML, `embed` không nhận phần tử `p` đó làm fallback. Thẻ đóng `</embed>` cũng không phải cú pháp dùng để đóng một phần tử `embed`. Trình duyệt có thể tạo cây DOM khác với ý định của người viết.

Thay vào đó, đặt phương án thay thế **bên cạnh**:

```html
<section aria-labelledby="mau-bieu">
  <h2 id="mau-bieu">Mẫu kiểm tra hiện trạng phòng</h2>
  <p>Biểu mẫu giúp ghi lại tình trạng cửa, thiết bị điện và nước.</p>

  <embed
    src="/tai-lieu/mau.pdf"
    type="application/pdf"
    width="900"
    height="600"
    title="Mẫu kiểm tra hiện trạng phòng dạng PDF"
  >

  <p>
    Nếu trình xem nhúng không phù hợp, bạn có thể
    <a href="/tai-lieu/mau.pdf">mở tệp PDF</a>
    hoặc <a href="/bieu-mau/kiem-tra">sử dụng biểu mẫu HTML</a>.
  </p>
</section>
```

Đây là phương án dự phòng đáng tin cậy hơn cho `embed` vì văn bản và các liên kết là phần tử HTML **độc lập**, có thể đọc và kích hoạt ngay cả khi vùng nhúng thất bại.

## 4. Khi nào dùng `object`, `embed` hoặc phần tử khác?

HTML hiện đại đã có các phần tử dành riêng cho những loại nội dung thông dụng. Trước khi dùng một cơ chế nhúng tổng quát, hãy chọn phần tử **đúng ngữ nghĩa nhất**:

| Nhu cầu | Ưu tiên xem xét | Vì sao? |
| --- | --- | --- |
| Hiển thị ảnh JPG, PNG, WebP hoặc SVG tĩnh | `img`; `picture` nếu cần nhiều nguồn | Có `alt`, cơ chế ảnh responsive, các gợi ý tải/giải mã chuyên biệt. |
| Phát bản ghi âm, hướng dẫn bằng tiếng nói | `audio controls` | Có giao diện phát âm thanh và API media thích hợp. |
| Phát clip tham quan | `video controls` | Hỗ trợ poster, phụ đề `track` và các thuộc tính media. |
| Nhúng một tài liệu/webpage khác như một ngữ cảnh duyệt riêng | `iframe` trong trường hợp thích hợp | Có các tùy chọn như `title`, `sandbox` và chính sách tải/quyền cần cân nhắc. |
| Nhúng PDF, tài nguyên ngoài có kiểu xử lý đặc thù | `object` hoặc `embed` nếu được hỗ trợ và thực sự cần | Cho phép đặt vùng hiển thị nhúng; `object` hỗ trợ nội dung fallback. |
| Cho người dùng đọc một tệp mà không cần nhúng | `a href` | Đơn giản, có đích rõ và dễ mở trong tab khác hoặc tải về. |
| Trình bày thông tin quan trọng từ tài liệu | HTML ngữ nghĩa như `article`, `p`, `table` | Dễ đọc, điều hướng và xử lý ngay cả khi trình xem nhúng không hoạt động. |

Ví dụ, nếu có một bức ảnh phòng:

```html
<!-- Thường tốt hơn object/embed cho một hình ảnh thông thường -->
<img
  src="/images/phong-101.jpg"
  alt="Phòng 101 có giường đôi và cửa sổ lớn"
  width="1200"
  height="800"
  loading="lazy"
>
```

Nếu có video tham quan:

```html
<!-- Phần tử chuyên biệt có điều khiển, poster và phụ đề -->
<video
  controls
  poster="/media/phong-101-poster.webp"
  preload="none"
  width="960"
  height="540"
>
  <source src="/media/phong-101.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/phong-101-vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
  >
  Trình duyệt không hỗ trợ phát video HTML.
</video>
```

Chọn `object`/`embed` thay vì `video` để phát video thông thường có thể làm mất những khả năng chuyên biệt như `controls` và `track`.

### `iframe` không đồng nghĩa với `object` hoặc `embed`

Một `iframe` có thể tạo **ngữ cảnh duyệt lồng** cho trang web hoặc tài liệu được nhúng:

```html
<iframe
  src="/xem-ban-do-phong"
  title="Sơ đồ vị trí các phòng"
  width="900"
  height="600"
  loading="lazy"
></iframe>
```

Khi nhúng một trang từ nguồn bên thứ ba, `iframe` có công cụ phân quyền như `sandbox`, `allow` và các chính sách bảo mật liên quan, nhưng vẫn cần thiết kế và kiểm tra đúng. `object`/`embed` **không phải cách thay thế tương đương** cho các biện pháp cô lập hay quyền của `iframe`.

Không có lựa chọn nào tự động tốt nhất trong mọi trường hợp. Với một nội dung mà người dùng **chỉ cần liên kết tới**, dùng `a href` có thể ít tốn tài nguyên, ít phụ thuộc vào chính sách nhúng và dễ sử dụng hơn nhiều.

## 5. Nội dung thay thế cần phục vụ người dùng, không chỉ “có cho đủ”

**Nội dung thay thế** là những thông tin hoặc đường truy cập hữu ích khi người dùng không xem được nội dung nhúng. Nó có thể gồm:

1. **Tên và mục đích:** “Bản PDF hướng dẫn kiểm tra phòng”, không chỉ “Tài liệu”.
2. **Tóm tắt nội dung chính:** tài liệu nói về những gì, có thông tin nào người đọc cần biết ngay?
3. **Liên kết mở trực tiếp:** URL tới tệp hoặc trang đích có thật.
4. **Phiên bản HTML hoặc văn bản:** đặc biệt cho quy định, biểu mẫu, bảng giá hay hướng dẫn quan trọng.
5. **Cách hoàn thành tác vụ khác:** nếu người dùng cần đăng ký xem phòng, hãy cung cấp biểu mẫu HTML hoặc liên hệ thay vì buộc họ sử dụng một tài liệu nhúng.

### Ví dụ: PDF bảng phí không được là nguồn thông tin duy nhất

Giả sử một PDF chứa bảng các loại phí. Chỉ nhúng PDF mà không viết giá hay điều kiện trong HTML có thể khiến trang vô dụng khi PDF bị chặn hoặc người dùng không có trình xem phù hợp.

```html
<section aria-labelledby="phi-thue">
  <h2 id="phi-thue">Các khoản phí cần xác nhận</h2>
  <table>
    <caption>Bảng phí minh họa</caption>
    <thead>
      <tr><th scope="col">Khoản</th><th scope="col">Giá trị</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">Tiền thuê</th><td>5.000.000 đồng/tháng</td></tr>
      <tr><th scope="row">Tiền cọc</th><td>5.000.000 đồng</td></tr>
    </tbody>
  </table>
  <p>Các khoản điện, nước và dịch vụ cần xác nhận riêng.</p>

  <object
    data="/tai-lieu/bang-phi-minh-hoa.pdf"
    type="application/pdf"
    width="900"
    height="540"
    aria-label="Bản PDF bảng phí minh họa"
  >
    <p>
      Trình duyệt không hiển thị PDF.
      <a href="/tai-lieu/bang-phi-minh-hoa.pdf">Mở tệp PDF</a>.
    </p>
  </object>

  <p>
    <a href="/tai-lieu/bang-phi-minh-hoa.pdf">
      Mở hoặc tải bảng phí dạng PDF
    </a>.
  </p>
</section>
```

Đây chỉ là số liệu giả định để học HTML, không phải giá cho thuê thật. Bảng HTML cần được đồng bộ với dữ liệu trong PDF nếu cả hai cùng công bố thông tin áp dụng; nếu hai phiên bản mâu thuẫn, người dùng không thể biết đâu là thông tin đúng.

### Bản HTML và PDF có những điểm mạnh khác nhau

PDF có thể giữ bố cục bản in hoặc mẫu biểu cố định. Nhưng khả năng đọc trong vùng nhúng có thể bị ảnh hưởng bởi kích thước màn hình, cấu trúc thẻ trong PDF, cách trình xem xử lý focus, công cụ hỗ trợ và tính năng tìm kiếm văn bản.

Một bản HTML có ngữ nghĩa thường giúp người dùng:

- Tăng kích thước chữ hoặc đọc trên màn hình nhỏ dễ hơn.
- Di chuyển bằng tiêu đề, liên kết và bảng dữ liệu có cấu trúc.
- Chọn/copy đoạn văn hoặc dùng chức năng dịch của trình duyệt.
- Tiếp cận nội dung cơ bản dù trình xem PDF hoặc plugin không khả dụng.

Không nên xem một đường liên kết tải PDF là **tương đương hoàn toàn** với bản nội dung HTML hoặc bản PDF đã được tạo chuẩn tiếp cận. Mức độ thay thế phụ thuộc vào tác vụ và nhu cầu người dùng.

## 6. Định dạng MIME và khả năng hỗ trợ không đồng nhất

Trình duyệt quyết định cách xử lý tài nguyên ngoài dựa trên nhiều yếu tố: URL, header từ máy chủ, loại được khai báo, cài đặt người dùng, khả năng tích hợp trình xem và chính sách bảo mật.

Một số MIME type thường gặp:

| Kiểu MIME | Tài nguyên thường gặp | Phần tử nên cân nhắc |
| --- | --- | --- |
| `application/pdf` | Tài liệu PDF | `object`/`embed` nếu cần nhúng; `a` và bản HTML thay thế. |
| `image/svg+xml` | Ảnh/vector SVG | `img` nếu là ảnh tĩnh; `object` nếu cần bối cảnh tài nguyên riêng và đã cân nhắc bảo mật. |
| `image/png` | Ảnh PNG | Thường `img`. |
| `text/html` | Tài liệu HTML | Thường liên kết `a` hoặc `iframe` khi có lý do nhúng. |
| `audio/mpeg` | Âm thanh MP3 | `audio`. |
| `video/mp4` | Video MP4 | `video`. |

Ví dụ:

```html
<object
  data="/tai-lieu/kiem-tra.pdf"
  type="application/pdf"
  width="800"
  height="500"
>
  <p><a href="/tai-lieu/kiem-tra.pdf">Mở tài liệu PDF</a>.</p>
</object>
```

**Khai báo `type="application/pdf"` không tự sửa được tệp sai định dạng.** Nếu máy chủ trả HTML lỗi 404, một trang yêu cầu đăng nhập hoặc dữ liệu không phải PDF, trình duyệt có thể không hiển thị PDF như mong đợi. Ngay cả khi phản hồi là PDF hợp lệ, trình duyệt hoặc môi trường người dùng vẫn có thể không có trình xem PDF tích hợp.

Trong DevTools, hãy xem mã trạng thái HTTP, URL sau chuyển hướng, header `Content-Type`, thông báo bảo mật và lỗi xử lý. Đừng chỉ nhìn nội dung của thuộc tính `type` trong mã nguồn rồi kết luận đã đúng.

### Nội dung không thuộc định dạng được hỗ trợ

Nếu tài nguyên đòi hỏi một plugin cũ hoặc định dạng mà trình duyệt hiện đại không hỗ trợ, việc thêm `<embed>` không tự động cung cấp plugin cần thiết. Các công nghệ plugin trước đây như một số nội dung Flash đã lỗi thời và không phù hợp để triển khai trên website mới.

Hướng xử lý là:

1. Chuyển nội dung sang một định dạng phổ biến phù hợp hơn.
2. Dùng phần tử chuyên biệt như `video`, `audio`, `img` hoặc HTML thuần khi có thể.
3. Cung cấp một đường mở/tải trực tiếp hoặc một bản nội dung HTML tương đương.
4. Kiểm tra trên trình duyệt và thiết bị mà người dùng thực tế sử dụng.

## 7. Bố cục, kích thước và tài nguyên tải chậm

Tài nguyên nhúng có thể tải hoặc dựng chậm. Nếu khung không có kích thước hợp lý, vùng bên dưới có thể thay đổi vị trí hoặc người dùng thấy một khoảng trống khó hiểu.

```html
<div class="khung-tai-lieu">
  <object
    data="/tai-lieu/huong-dan.pdf"
    type="application/pdf"
    width="900"
    height="560"
    aria-label="Bản PDF hướng dẫn xem phòng"
  >
    <p><a href="/tai-lieu/huong-dan.pdf">Mở PDF hướng dẫn</a></p>
  </object>
</div>
```

```css
.khung-tai-lieu {
  max-width: 100%;
}

.khung-tai-lieu object {
  display: block;
  width: 100%;
  max-width: 900px;
  height: 35rem;
}
```

Đoạn CSS này cố gắng giới hạn vùng theo chiều ngang. Tuy nhiên, **giao diện PDF bên trong là do trình xem kiểm soát**, nên bố cục, thanh cuộn, công cụ zoom và hành vi trên màn hình nhỏ không thể suy ra chỉ từ CSS của trang ngoài. Kiểm tra trực tiếp ở các độ rộng và mức phóng to khác nhau.

### Không phải tài nguyên nhúng nào cũng có “lazy loading” giống ảnh

`img` có `loading="lazy"`. `iframe` cũng có thuộc tính `loading` trong nhiều môi trường hiện đại. Không nên mặc định rằng `object` và `embed` hỗ trợ `loading="lazy"` theo cùng quy tắc chỉ vì đều là nội dung nhúng.

Nếu một PDF không cần xuất hiện ngay:

- Cân nhắc **không nhúng** nó trước, chỉ cung cấp một liên kết “Mở tài liệu PDF”.
- Hoặc thiết kế nút “Xem trước PDF” để người dùng chủ động yêu cầu tạo vùng nhúng bằng JavaScript, nhưng giữ liên kết thật trong HTML làm phương án dự phòng.
- Khi bắt đầu tải theo yêu cầu, cung cấp trạng thái đang tải và thông báo lỗi hợp lý.

Đối với trang cung cấp tài liệu quan trọng, lựa chọn đơn giản và bền vững nhất thường là **bản HTML dễ đọc cộng liên kết PDF**, thay vì nhúng PDF mặc định mà ít người sử dụng.

### Ví dụ yêu cầu trước, nhúng sau (*progressive enhancement*)

```html
<section aria-labelledby="bieu-mau-pdf">
  <h2 id="bieu-mau-pdf">Biểu mẫu kiểm tra phòng</h2>
  <p>
    <a href="/tai-lieu/bieu-mau.pdf">
      Mở biểu mẫu kiểm tra phòng dạng PDF
    </a>
  </p>
  <button type="button" id="nut-xem-truoc">Xem trước trong trang</button>
  <div id="vung-xem-truoc"></div>
</section>

<script>
  const nut = document.getElementById('nut-xem-truoc');
  const vung = document.getElementById('vung-xem-truoc');

  if (nut && vung) {
    nut.addEventListener('click', () => {
      if (vung.querySelector('object')) return;

      const taiLieu = document.createElement('object');
      taiLieu.data = '/tai-lieu/bieu-mau.pdf';
      taiLieu.type = 'application/pdf';
      taiLieu.width = '900';
      taiLieu.height = '560';
      taiLieu.setAttribute('aria-label', 'Bản PDF biểu mẫu kiểm tra phòng');

      const ghiChu = document.createElement('p');
      const lienKet = document.createElement('a');
      lienKet.href = '/tai-lieu/bieu-mau.pdf';
      lienKet.textContent = 'Mở PDF nếu không xem được bản nhúng';
      ghiChu.append(lienKet);
      taiLieu.append(ghiChu);

      vung.append(taiLieu);
    });
  }
</script>
```

Giải thích:

1. Liên kết `a href` **luôn tồn tại**; người dùng vẫn mở được tài liệu nếu script lỗi.
2. Nút chỉ tạo đối tượng nhúng khi người dùng lựa chọn; không bắt buộc tải PDF ngay khi mở trang.
3. Nếu PDF không hiển thị, nội dung dự phòng trong `object` có liên kết. Liên kết bên ngoài vẫn tồn tại nên không phụ thuộc vào việc cơ chế fallback được kích hoạt.
4. Trong hệ thống thật, cần xử lý tải/lỗi, tên truy cập, vị trí focus và thông báo trạng thái khi vùng xem trước xuất hiện. Mã này là minh họa về chiến lược tải theo yêu cầu, chưa phải trình xem PDF hoàn chỉnh.

## 8. Bảo mật và quyền riêng tư khi nhúng tài nguyên ngoài

Nội dung nhúng có thể chứa một tài liệu tương tác hoặc mã được xử lý trong ngữ cảnh riêng. Nó không đơn thuần là một tấm ảnh tĩnh trong mọi trường hợp. Với nội dung từ nguồn không đáng tin, cần xem xét nguy cơ thực thi nội dung không mong muốn, truy cập mạng, thu thập dữ liệu và các hạn chế trình duyệt.

### Ưu tiên nguồn tin cậy

- Không nhúng trực tiếp URL do người dùng tùy ý cung cấp nếu chưa có bước kiểm tra/giới hạn cần thiết.
- Ưu tiên tài nguyên do website quản lý, hoặc nhà cung cấp có chính sách rõ ràng.
- Xem xét kiểm tra kiểu tệp và nội dung ở phía máy chủ nếu có tính năng cho người dùng tải tài liệu lên.
- Dùng kết nối HTTPS và tránh nội dung hỗn hợp (*mixed content*) khi trang được phục vụ qua HTTPS.
- Không mặc định rằng PDF, SVG tương tác hoặc tài nguyên ngoài đều vô hại. Cách xử lý có thể thay đổi theo trình duyệt và cấu hình.

### Chính sách Content Security Policy (CSP)

Chính sách CSP có thể giới hạn nguồn tải cho vùng đối tượng/nhúng, chẳng hạn bằng chỉ thị `object-src`. Một website **không cần `object`/`embed`** thường có thể cân nhắc cấu hình:

```http
Content-Security-Policy: object-src 'none';
```

Nhưng chỉ thị trên có thể **chặn chính các đối tượng nhúng** nếu ứng dụng đang cần dùng chúng. Vì vậy, phải lựa chọn chính sách theo chức năng thực tế và kiểm tra kết quả triển khai, không sao chép máy móc. CSP chỉ là một lớp phòng vệ; không thay thế kiểm soát nguồn, kiểm tra dữ liệu và cấu hình máy chủ.

### Không dùng `object`/`embed` làm phương án cách ly tổng quát

Nếu nhiệm vụ là nhúng một trang web bên thứ ba với quyền hạn hạn chế, cần tìm hiểu các đặc tính bảo mật và quyền riêng tư của `iframe`, chẳng hạn `sandbox`, các chính sách cấp quyền và nguồn tin cậy. Không nên cho rằng `object` hay `embed` có sẵn các cơ chế điều khiển tương đương.

Nếu nội dung bên thứ ba có thể đặt cookie, gửi request hoặc ghi nhận lượt xem, việc nhúng có thể ảnh hưởng quyền riêng tư. Với những tài nguyên không thực sự cần hiển thị ngay, **liên kết để người dùng tự chọn mở** có thể là phương án phù hợp hơn.

## 9. Ví dụ hoàn chỉnh: giới thiệu tài liệu PDF và bản HTML thay thế

Ví dụ sau là trang cẩm nang cho người thuê, có phần tóm tắt trong HTML, bản PDF nhúng, liên kết mở trực tiếp và phần hướng dẫn dễ đọc. Đây là **tài liệu minh họa**, các đường dẫn cần được website thật cung cấp mới có thể truy cập.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hướng dẫn kiểm tra phòng trước khi thuê | Ví dụ</title>
    <style>
      .khung-pdf {
        display: block;
        width: 100%;
        max-width: 900px;
        height: 34rem;
        margin-block: 1rem;
      }
    </style>
  </head>

  <body>
    <header>
      <h1>Hướng dẫn kiểm tra phòng trước khi thuê</h1>
      <p>
        Các việc cần xác nhận trước khi ký hợp đồng thuê phòng.
      </p>
    </header>

    <main>
      <article>
        <section aria-labelledby="tom-tat">
          <h2 id="tom-tat">Tóm tắt nội dung quan trọng</h2>
          <ul>
            <li>Xác nhận tổng tiền thuê và chi phí điện, nước.</li>
            <li>Kiểm tra cửa, khóa, điện và tình trạng thiết bị.</li>
            <li>Đọc kỹ điều kiện đặt cọc, hoàn cọc và thời hạn báo trước.</li>
          </ul>
        </section>

        <section aria-labelledby="xem-pdf">
          <h2 id="xem-pdf">Xem tài liệu PDF</h2>
          <p>
            Bản PDF có thể thuận tiện khi muốn in hoặc lưu về máy.
            Bạn cũng có thể đọc nội dung hướng dẫn ở phần dưới.
          </p>

          <object
            class="khung-pdf"
            data="/tai-lieu/kiem-tra-phong.pdf"
            type="application/pdf"
            width="900"
            height="544"
            aria-label="Tài liệu PDF hướng dẫn kiểm tra phòng"
          >
            <p>Trình duyệt không hiển thị bản PDF nhúng.</p>
            <p>
              <a href="/tai-lieu/kiem-tra-phong.pdf">
                Mở tài liệu PDF
              </a>.
            </p>
          </object>

          <p>
            <a href="/tai-lieu/kiem-tra-phong.pdf">
              Mở hoặc tải PDF trong trình xem riêng
            </a>
            — liên kết này vẫn có sẵn ngay cả khi vùng nhúng không dùng được.
          </p>
        </section>

        <section aria-labelledby="huong-dan-html">
          <h2 id="huong-dan-html">Hướng dẫn bằng HTML</h2>
          <h3>Chi phí</h3>
          <p>
            Hỏi rõ tiền thuê, tiền điện, tiền nước và
            các khoản phí dịch vụ trước khi đặt cọc.
          </p>

          <h3>Hiện trạng phòng</h3>
          <p>
            Kiểm tra khóa cửa, thiết bị điện, ánh sáng, thông gió
            và ghi lại tình trạng thiết bị khi nhận bàn giao.
          </p>

          <h3>Điều khoản hợp đồng</h3>
          <p>
            Đọc thời hạn thuê, thời điểm thanh toán,
            điều kiện trả phòng và hoàn tiền cọc.
          </p>
        </section>
      </article>
    </main>

    <footer>
      <p>Nội dung dùng để minh họa cách xây dựng HTML có fallback.</p>
    </footer>
  </body>
</html>
```

### Những quyết định kỹ thuật cần nhận ra

1. Tên tài liệu nằm trong `title` và `h1`, còn các mục chính dùng `h2`/`h3`. Người đọc không cần xem PDF mới hiểu trang đang nói về gì.
2. `object` nhúng PDF với `data` và `type="application/pdf"`; khung có kích thước rõ, CSS giới hạn chiều rộng.
3. Đoạn `p` chứa `a href` **bên trong** `object` là fallback nếu đối tượng không được hiển thị.
4. Liên kết PDF **bên ngoài** `object` luôn xuất hiện, kể cả khi PDF đã tải thành công nhưng khó thao tác.
5. Bản hướng dẫn HTML cung cấp nội dung thiết yếu khi người dùng không thể xem PDF, mạng chậm hoặc trình xem gặp lỗi.
6. Không có JavaScript bắt buộc; trang dùng được với HTML/CSS cơ bản, các liên kết vẫn có `href` thật.
7. Ví dụ không giả định rằng PDF tự động có cấu trúc tiếp cận hoặc trình xem PDF nào cũng hoạt động như nhau.

Nếu bản PDF và bản HTML cùng diễn đạt một quy định chính thức, cần có nguồn dữ liệu nhất quán và quy trình cập nhật cả hai; không nên để bảng phí trong PDF khác bảng phí trên trang.

## 10. Kiểm tra khi mạng chậm, bị chặn hoặc sai định dạng

### Quy trình kiểm tra trong trình duyệt

1. **Mở HTML ở điều kiện bình thường:** kiểm tra tài liệu nhúng có đúng nội dung và kích thước không, tiêu đề và liên kết thay thế có rõ không.
2. **Mở DevTools → Network:** xem request tới URL trong `data` hoặc `src` có xảy ra, trả về mã trạng thái nào và `Content-Type` có phù hợp không.
3. **Giả lập mạng chậm:** quan sát trang có vẫn hiển thị tiêu đề, tóm tắt, liên kết khi PDF/ảnh nhúng chưa xong không.
4. **Chặn URL PDF hoặc sửa sang một đường dẫn không tồn tại:** kiểm tra cơ chế fallback của `object` trong trình duyệt đang thử. Không mặc định mọi lỗi mạng sẽ tạo cùng kết quả giao diện.
5. **Kiểm tra `embed`:** xác nhận không có nội dung fallback con; liên kết mở tệp phải nằm ngoài `embed`.
6. **Thử trên màn hình nhỏ:** vùng PDF có bị tràn, che nội dung, mất bộ điều khiển hoặc tạo vùng cuộn khó thao tác không.
7. **Dùng bàn phím và công nghệ hỗ trợ nếu có:** di chuyển qua nội dung trang, thử vào/ra vùng nhúng, mở liên kết thay thế; xem focus có bị mắc trong trình xem không.
8. **Tắt JavaScript rồi tải lại:** các tiêu đề, đoạn văn, liên kết và bảng HTML có còn không. Nếu nội dung chính bị tạo bằng JavaScript, cần xem lại phương án dự phòng.
9. **Kiểm tra CSP, HTTPS và lỗi Console:** một tài nguyên bị chặn bởi chính sách bảo mật không thể sửa chỉ bằng đổi `width`/`height`.

### Đọc kết quả Network cẩn thận

| Hiện tượng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| URL PDF trả 404 | Đường dẫn không tồn tại. | Sửa URL hoặc triển khai đúng tệp, giữ liên kết thay thế. |
| URL trả HTML đăng nhập thay vì PDF | Chưa đăng nhập hoặc chuyển hướng. | Xác minh quyền truy cập và hành vi người dùng chưa có phiên. |
| PDF tải nhưng khung trắng | Trình xem không hỗ trợ, lỗi định dạng, chính sách hoặc vấn đề render. | Thử mở trực tiếp, xem Console và cung cấp HTML thay thế. |
| Tài nguyên bị CSP chặn | Chính sách không cho phép đối tượng nhúng. | Xem lại chính sách theo yêu cầu bảo mật; không tự gỡ bảo vệ không có lý do. |
| PDF hiển thị nhưng khó thao tác | Giới hạn trình xem, màn hình hoặc công nghệ hỗ trợ. | Cung cấp liên kết riêng và bản nội dung HTML có ngữ nghĩa. |
| Khung nhúng quá rộng | Kích thước cố định lớn hơn viewport. | CSS responsive, kiểm tra chiều cao/zoom và kích thước thật. |
| Trang hiện PDF nhưng không có tiêu đề/mô tả | Người dùng thiếu ngữ cảnh để quyết định xem. | Thêm `h2`, `p` và văn bản liên kết rõ nghĩa. |

### Kiểm tra cấu trúc bằng DOM

Có thể chạy đoạn JavaScript nhỏ trong **DevTools → Console** để liệt kê các phần tử nhúng đang có:

```js
const nhung = document.querySelectorAll('object, embed');

for (const phanTu of nhung) {
  const url = phanTu.localName === 'object'
    ? phanTu.getAttribute('data')
    : phanTu.getAttribute('src');

  console.log({
    element: phanTu.localName,
    url,
    type: phanTu.getAttribute('type'),
    fallbackChildren: phanTu.localName === 'object'
      ? phanTu.children.length
      : 0
  });
}
```

Đoạn mã chỉ cho biết **cấu trúc DOM và thuộc tính**, không khẳng định tài nguyên đã tải thành công hay nội dung fallback đang hiển thị. Muốn biết request và trạng thái render phải kiểm tra thêm Network, Console và trải nghiệm thực.

## 11. Các lỗi thường gặp

| Lỗi | Vì sao gây vấn đề? | Cách khắc phục |
| --- | --- | --- |
| Dùng `src` trên `object` thay vì `data`. | Không khai báo URL theo đúng cơ chế của `object`. | Dùng `data="/duong-dan"`. |
| Dùng `data` trên `embed` thay vì `src`. | URL không được thiết lập theo cách của `embed`. | Dùng `src="/duong-dan"`. |
| Viết `</embed>` rồi đặt văn bản bên trong. | `embed` là void element, không có fallback con. | Đặt đoạn văn và liên kết thay thế ở bên ngoài. |
| Chỉ viết fallback bên trong `object` rồi cho rằng mọi lỗi đều được xử lý. | PDF có thể tải nhưng khó đọc; fallback không chắc được kích hoạt. | Cung cấp bản HTML/tóm tắt và liên kết ngoài. |
| Dùng `object` cho một ảnh bình thường thay vì `img`. | Mất sự đơn giản và cơ chế `alt` của ảnh. | Dùng `img` nếu mục tiêu chỉ là hiển thị ảnh. |
| Dùng `embed` để phát audio/video thông thường. | Không tận dụng các phần tử media chuyên biệt. | Dùng `audio` hoặc `video` có `controls` và phụ đề khi cần. |
| Khai báo `type="application/pdf"` nhưng URL trả dữ liệu khác. | MIME khai báo không sửa được tài nguyên sai. | Sửa nguồn, kiểm tra Content-Type và đường dẫn. |
| Nhúng PDF chứa toàn bộ thông tin quan trọng, không có HTML thay thế. | Người dùng không xem được PDF sẽ mất nội dung. | Viết bản tóm tắt/bảng/bản HTML tương đương. |
| Gắn `loading="lazy"` lên `object` như với `img`. | Không nên giả định cùng cơ chế hỗ trợ lazy loading. | Cân nhắc link trực tiếp hoặc nhúng theo yêu cầu. |
| Nhúng URL bên thứ ba không kiểm soát. | Có rủi ro bảo mật, theo dõi và chính sách chặn. | Dùng nguồn tin cậy, CSP, kiểm tra quyền và cân nhắc liên kết thay nhúng. |
| Chỉ nhìn thấy PDF trong máy phát triển và coi như đủ kiểm thử. | Hành vi khác nhau trên thiết bị, trình duyệt và trình đọc màn hình. | Kiểm tra nhiều môi trường, mạng chậm, lỗi tài nguyên, bàn phím. |

## 12. Bài thực hành: sửa vùng tài liệu nhúng có fallback sai

Một trang giới thiệu quy trình thuê phòng hiện có:

```html
<main>
  <h1>Quy trình thuê phòng</h1>
  <p>Đọc biểu mẫu và hướng dẫn trước khi đặt cọc.</p>

  <embed
    data="/tai-lieu/bieu-mau-thue.pdf"
    type="application/pdf"
    width="1200"
    height="650"
  >
    <p>Nếu không xem được thì hãy thử lại.</p>
  </embed>

  <object
    src="/tai-lieu/huong-dan.pdf"
    type="application/pdf"
    width="1200"
    height="650"
  ></object>
</main>
```

**Dữ kiện giả định:** website có hai tệp thật `/tai-lieu/bieu-mau-thue.pdf` và `/tai-lieu/huong-dan.pdf`; người dùng cần xem hoặc tải tài liệu, nhưng **không bắt buộc phải sử dụng trình xem PDF nhúng** để hiểu các bước cơ bản.

**Yêu cầu:**

1. Chỉ ra thuộc tính URL nào đang dùng sai với `embed` và `object`.
2. Giải thích vì sao đoạn `p` “Nếu không xem được...” không phải fallback bên trong `embed`.
3. Sửa `object` để có fallback chứa một liên kết PDF.
4. Cung cấp liên kết mở/tải PDF **bên ngoài cả hai vùng nhúng**, để chúng vẫn có mặt nếu trình xem hiển thị nhưng khó dùng.
5. Bổ sung tên phần, một danh sách HTML tóm tắt các bước và bố cục không vượt màn hình nhỏ.
6. Nêu trường hợp nên bỏ nhúng hoàn toàn và chỉ dùng liên kết hoặc bản HTML.
7. Mô tả cách kiểm tra khi PDF trả lỗi, JavaScript bị tắt và trình xem hoạt động không ổn định.

### Đáp án gợi ý để tự đối chiếu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Quy trình thuê phòng | Ví dụ</title>
    <style>
      .tai-lieu-nhung {
        display: block;
        width: 100%;
        max-width: 900px;
        height: 32rem;
        margin-block: 1rem;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Quy trình thuê phòng</h1>
      <p>Đọc biểu mẫu và hướng dẫn trước khi đặt cọc.</p>

      <section aria-labelledby="cac-buoc">
        <h2 id="cac-buoc">Các bước cần thực hiện</h2>
        <ol>
          <li>Xác nhận giá thuê và các khoản phí liên quan.</li>
          <li>Đọc điều khoản hợp đồng, nhất là tiền cọc.</li>
          <li>Ghi nhận hiện trạng phòng trước khi nhận bàn giao.</li>
        </ol>
      </section>

      <section aria-labelledby="bieu-mau">
        <h2 id="bieu-mau">Biểu mẫu thuê phòng</h2>
        <embed
          class="tai-lieu-nhung"
          src="/tai-lieu/bieu-mau-thue.pdf"
          type="application/pdf"
          width="900"
          height="512"
          title="Biểu mẫu thuê phòng dạng PDF"
        >
        <p>
          <a href="/tai-lieu/bieu-mau-thue.pdf">
            Mở hoặc tải biểu mẫu thuê phòng PDF
          </a>.
        </p>
      </section>

      <section aria-labelledby="huong-dan">
        <h2 id="huong-dan">Hướng dẫn thuê phòng</h2>
        <object
          class="tai-lieu-nhung"
          data="/tai-lieu/huong-dan.pdf"
          type="application/pdf"
          width="900"
          height="512"
          aria-label="Hướng dẫn thuê phòng dạng PDF"
        >
          <p>Không thể hiển thị tài liệu hướng dẫn nhúng.</p>
          <p>
            <a href="/tai-lieu/huong-dan.pdf">
              Mở hướng dẫn thuê phòng PDF
            </a>.
          </p>
        </object>
        <p>
          <a href="/tai-lieu/huong-dan.pdf">
            Mở hoặc tải hướng dẫn thuê phòng PDF
          </a>.
        </p>
      </section>
    </main>
  </body>
</html>
```

**Giải thích:** `embed` phải dùng `src`, không dùng `data`; `object` phải dùng `data`, không dùng `src`. `embed` là void element nên không thể chứa fallback bên trong. Với `object`, fallback là các phần tử `p` và `a` nằm giữa hai thẻ. Liên kết **bên ngoài** cả hai khối nhúng luôn đọc được, ngay cả khi trình duyệt không tự chuyển sang fallback. Danh sách các bước là nội dung HTML quan trọng nên không phụ thuộc PDF. CSS giới hạn chiều rộng cho màn hình nhỏ, nhưng vẫn cần thử giao diện trình xem.

Nếu tài liệu chỉ là nguồn tham khảo không nhất thiết xem trực tiếp, hoặc trình xem nhúng gây vấn đề trên thiết bị người dùng, có thể **bỏ hoàn toàn `embed`/`object`** và chỉ giữ văn bản HTML cùng các liên kết PDF. Đó không phải là “thiếu tính năng” khi nó đáp ứng tốt hơn mục đích sử dụng.

### Tự kiểm chứng

1. Dùng các tệp PDF có thật trên máy chủ; mở trang và kiểm tra URL, MIME type và đường dẫn sau chuyển hướng bằng DevTools → Network.
2. Chặn request tới một tệp PDF hoặc tạm thay URL bằng tệp không tồn tại; xem `object` có hiển thị fallback không và các liên kết bên ngoài có còn hoạt động không.
3. Xác nhận `embed` không chứa nội dung con; liên kết của nó nằm sau thẻ trong DOM.
4. Thu nhỏ viewport và phóng to trang; kiểm tra khung PDF có tràn ngang hoặc cản trở thao tác không.
5. Dùng Tab/Enter mở các liên kết PDF, thử đi vào/ra vùng nhúng bằng bàn phím nếu trình xem hỗ trợ.
6. Tắt JavaScript rồi tải lại; tiêu đề, danh sách, đoạn văn và liên kết vẫn phải hiện.
7. Nếu PDF không được hỗ trợ, người dùng vẫn phải biết **các bước cơ bản** qua HTML và có một đường hợp lệ để đọc tài liệu bằng cách khác.

## Ghi nhớ

- `object` nhúng tài nguyên bằng **`data`** và có thể chứa HTML fallback; `embed` nhúng bằng **`src`** nhưng là phần tử rỗng, **không có fallback con**.
- `type` mô tả MIME type, nhưng không bảo đảm máy chủ trả đúng dữ liệu hoặc trình duyệt có trình xem phù hợp.
- Fallback trong `object` không giải quyết mọi vấn đề về đọc, thao tác và tiếp cận nội dung nhúng. Hãy cung cấp **tên, tóm tắt, liên kết mở trực tiếp hoặc bản HTML** bên ngoài khi có ích.
- Với ảnh, audio, video và nội dung HTML thông thường, ưu tiên phần tử **đúng ngữ nghĩa** như `img`, `audio`, `video`, `iframe` hoặc `a href` trước khi dùng cơ chế nhúng tổng quát.
- Thiết kế khung responsive, kiểm tra nguồn tin cậy/CSP và đảm bảo thông tin quan trọng vẫn đọc được khi tài nguyên ngoài bị chặn, tải chậm hoặc gặp lỗi.
