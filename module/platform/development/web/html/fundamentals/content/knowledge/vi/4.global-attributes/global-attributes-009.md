# Thuộc tính toàn cục `title` và giới hạn khi dùng cho thông tin cần thiết

Trong HTML, `title` là một **thuộc tính toàn cục** (global attribute): có thể xuất hiện trên các phần tử HTML để cung cấp thông tin tư vấn bổ sung về phần tử đó. Nhiều trình duyệt máy tính thường hiển thị nội dung `title` thành một ô chú giải (tooltip) khi người dùng giữ con trỏ chuột trên phần tử.

Vấn đề bắt đầu khi website **chỉ đặt hướng dẫn quan trọng trong `title`**: người dùng điện thoại không có thao tác rê chuột như trên máy tính, người dùng chỉ dùng bàn phím không phải lúc nào cũng xem được tooltip, và trình đọc màn hình có thể xử lý thuộc tính này khác nhau. Một trang nhìn có vẻ đầy đủ bằng chuột vẫn có thể thiếu thông tin để hoàn thành công việc.

Trong module **WEB_HTML**, việc hiểu `title` giúp xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận cho liên kết, biểu mẫu, hình ảnh và nội dung nhúng. Bài học này cũng chỉ ra cách đưa thông tin thiết yếu vào cấu trúc trang, để nội dung vẫn sử dụng được khi trình duyệt hiển thị khác nhau, tải tài nguyên chậm hoặc JavaScript chưa hoạt động.

## 1. `title` là thuộc tính gì?

`title` cung cấp **thông tin tư vấn về phần tử đang mang thuộc tính**. Ví dụ:

```html
<p title="Số liệu được tổng hợp từ các bài thực hành trong khóa học">
  12 bài đã hoàn thành
</p>
```

Trình duyệt trên máy tính *có thể* hiện lời chú giải khi rê chuột lên đoạn văn. Tuy nhiên, đoạn giải thích chưa chắc được hiển thị ngay trong trang và chưa chắc tiếp cận được bằng mọi cách tương tác. Nếu nguồn số liệu là thông tin cần để hiểu con số, nên đặt nó ở dạng văn bản hiển thị:

```html
<p>12 bài đã hoàn thành.</p>
<p>Số liệu được tổng hợp từ các bài thực hành trong khóa học.</p>
```

Thông tin trong `title` là **văn bản**. Không thể biến một đoạn markup HTML trong giá trị `title` thành liên kết, danh sách hay nút có thể tương tác theo cách tooltip gốc của trình duyệt.

### Phân biệt `title` với phần tử `<title>`

| Cách viết | Vị trí | Mục đích |
| --- | --- | --- |
| `<title>Khóa học HTML — Học Web</title>` | Bên trong `<head>` | Đặt **tiêu đề cho toàn tài liệu**; trình duyệt thường dùng cho tên tab hoặc dấu trang. |
| `title="Giải thích thêm"` | Thuộc tính của một phần tử HTML | Gắn **thông tin bổ sung cho phần tử đó**; có thể xuất hiện dưới dạng tooltip. |

Ví dụ, trang sau có cả hai loại:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tổng quan HTML | Học Web</title>
</head>
<body>
  <main>
    <h1>Tổng quan HTML</h1>
    <p title="Bài học giới thiệu cấu trúc tài liệu HTML">
      Học cách trình duyệt đọc và hiển thị tài liệu.
    </p>
  </main>
</body>
</html>
```

`<title>` dùng để đặt tên tài liệu; `title="..."` áp dụng cho đoạn `<p>`. Chúng không thay thế nhau.

## 2. Tooltip gốc của trình duyệt hoạt động như thế nào?

Không có quy định rằng mọi thiết bị hoặc mọi công nghệ hỗ trợ phải hiện `title` theo một cách trực quan giống nhau. Hành vi phụ thuộc vào trình duyệt, hệ điều hành, thiết bị nhập và phần mềm hỗ trợ.

| Cách truy cập | Điều có thể xảy ra với `title` | Vấn đề nếu thông tin chỉ nằm ở đó |
| --- | --- | --- |
| Chuột | Một số trình duyệt hiển thị tooltip sau khi giữ con trỏ trên phần tử. | Người dùng có thể không biết có tooltip, hoặc không kịp đọc. |
| Bàn phím | Di chuyển tiêu điểm bằng `Tab` không đảm bảo tooltip gốc sẽ hiện. | Người không dùng chuột có thể bỏ lỡ hướng dẫn. |
| Cảm ứng | Không có thao tác hover theo cách của chuột; cách phản hồi nếu có tùy thiết bị. | Không thể trông chờ người dùng chạm để thấy đầy đủ thông tin. |
| Trình đọc màn hình | Thuộc tính `title` có thể được đưa vào tên/mô tả truy cập trong một số ngữ cảnh, nhưng cách đọc còn phụ thuộc phần tử và công nghệ hỗ trợ. | Một nội dung bắt buộc có thể không được thông báo như mong đợi. |
| Phóng to màn hình, điều khiển bằng giọng nói | Tooltip và văn bản chỉ hiện khi hover có thể khó tìm hoặc khó điều khiển. | Thông tin không luôn hiện ở nơi người dùng cần. |

**Nguyên tắc quan trọng:** khi bỏ toàn bộ thuộc tính `title` khỏi trang, người dùng vẫn phải đọc được thông tin, hiểu được điều khiển và hoàn thành được các bước bắt buộc. `title` chỉ nên bổ sung ngữ cảnh không thiết yếu, trừ những trường hợp phần tử có quy tắc đặt tên truy cập riêng (ví dụ `<iframe>`, sẽ nói ở phần sau).

Không nên đánh đồng việc “có chữ trong tooltip” với việc “đã có nhãn dễ tiếp cận”. Tooltip không bảo đảm thông báo lỗi, hướng dẫn điền biểu mẫu hoặc mô tả hình ảnh sẽ đến được tất cả người dùng.

## 3. Khi nào có thể dùng `title`?

`title` hợp lý khi chứa lời chú giải **thêm vào** phần thông tin vốn đã rõ trong văn bản chính và khi thiếu lời chú giải không làm thay đổi khả năng sử dụng trang.

Ví dụ, giải thích thêm về một thuật ngữ đã có phần diễn giải ban đầu:

```html
<p>
  DOM (Document Object Model) là mô hình đối tượng của tài liệu.
  <abbr title="Document Object Model">DOM</abbr> giúp chương trình
  làm việc với các phần tử trên trang.
</p>
```

Ở lần xuất hiện đầu tiên, bài đã giải thích đầy đủ tên viết tắt. `title` trên `<abbr>` cung cấp thêm thông tin tư vấn, **không phải nguồn giải thích duy nhất**. Trình đọc màn hình không nhất thiết tự đọc phần mở rộng trong `title` ở mọi thiết lập.

Một liên kết đã có văn bản rõ nghĩa đôi khi có thể mang lời chú giải không bắt buộc:

```html
<a
  href="/html/bai-tap/"
  title="Danh sách bài tập được chia theo độ khó"
>
  Xem bài tập HTML
</a>
```

Ngay cả khi tooltip không hiện, văn bản liên kết “Xem bài tập HTML” vẫn cho biết mục tiêu điều hướng. Nếu thông tin “chia theo độ khó” ảnh hưởng đến quyết định của người học, đưa nó vào nội dung bên cạnh:

```html
<p>
  <a href="/html/bai-tap/">Xem bài tập HTML</a>
  (có phân loại theo độ khó).
</p>
```

**Không nhất thiết phải thêm `title` cho mọi phần tử.** Thuộc tính chỉ lặp lại y nguyên văn bản nhìn thấy thường mang ít giá trị, đôi khi khiến thông tin bị công nghệ hỗ trợ đọc lặp.

## 4. Đừng dùng `title` làm nguồn duy nhất của thông tin cần thiết

Hãy đánh giá thông tin theo câu hỏi: **Nếu tooltip không bao giờ xuất hiện, người dùng có bị cản trở không?**

| Thông tin | Chỉ đặt trong `title`? | Cách phù hợp |
| --- | --- | --- |
| Nhãn để biết ô nhập dùng làm gì | Không | Dùng `<label>` gắn với `<input>`. |
| Cú pháp bắt buộc của mật khẩu hoặc mã | Không | Viết hướng dẫn hiển thị và liên kết bằng `aria-describedby` khi hữu ích. |
| Thông báo nhập sai, giới hạn dữ liệu | Không | Hiển thị lỗi cạnh trường nhập; có thể kết hợp trạng thái ARIA. |
| Tên của nút hoặc đích liên kết | Không | Dùng văn bản nút/liên kết có nghĩa; nếu bắt buộc chỉ có biểu tượng, cần tên truy cập phù hợp. |
| Thông tin thay thế cho hình có ý nghĩa | Không | Dùng `alt` phù hợp; chú thích hiển thị khi cần. |
| Điều kiện tham gia, giá, thời hạn hoặc cảnh báo | Không | Đặt trực tiếp trong nội dung/điều khiển mà người dùng đọc được. |
| Lời bình phụ mà thiếu vẫn hiểu được nội dung | Có thể | `title` có thể bổ sung, nhưng không được là nơi duy nhất chứa nội dung quan trọng. |

Một nguyên tắc kiểm tra thực tế: **ẩn toàn bộ tooltip, không ẩn nội dung chính**. Nếu sau thao tác đó bài học, biểu mẫu hoặc luồng điều hướng vẫn đầy đủ và hiểu được, thông tin đã được phân bố hợp lý hơn.

## 5. Biểu mẫu: nhãn và hướng dẫn phải nhìn thấy được

### Lỗi: dùng `title` để thay nhãn

```html
<!-- Không nên: trường nhập thiếu nhãn hiển thị -->
<input
  type="email"
  name="email"
  title="Nhập email để nhận kết quả học tập"
>
```

Người dùng nhìn vào có thể không biết trường này dành cho điều gì. Một số công nghệ hỗ trợ có thể dùng `title` như tên truy cập dự phòng, nhưng điều đó **không giải quyết nhu cầu nhãn hiển thị** và không nên là cách đặt tên ưu tiên.

### Cách phù hợp: nhãn, hướng dẫn hiển thị và liên kết mô tả

```html
<form action="/dang-ky" method="post">
  <div>
    <label for="email">Email nhận kết quả học tập</label>
    <p id="email-huong-dan">
      Nhập địa chỉ email có thể nhận thư, ví dụ ban@example.com.
    </p>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      aria-describedby="email-huong-dan"
      required
    >
  </div>

  <button type="submit">Đăng ký nhận kết quả</button>
</form>
```

Giải thích:

- `<label for="email">` và `id="email"` nối nhãn với trường nhập. Người dùng thấy nhãn; nhiều công nghệ hỗ trợ cũng nhận diện nhãn.
- Đoạn hướng dẫn là văn bản **hiển thị**, không phụ thuộc hover. Thuộc tính `aria-describedby` tham chiếu đến `id` của đoạn để bổ sung mô tả cho trường nhập khi công nghệ hỗ trợ đọc.
- `type="email"` cho trình duyệt biết loại dữ liệu và cung cấp kiểm tra cú pháp email cơ bản; `required` thể hiện trường bắt buộc. Kiểm tra dữ liệu phía máy chủ vẫn cần thiết trong ứng dụng thực tế.
- Văn bản của nút “Đăng ký nhận kết quả” nêu rõ hành động, không cần `title="Gửi"`.

`placeholder` cũng không thay thế `<label>`: nó có thể biến mất khi nhập và thường khó đọc trong một số điều kiện hiển thị.

### Khi có lỗi nhập liệu

Nếu ứng dụng đã xác định một trường nhập sai, hãy cung cấp lỗi dưới dạng nội dung hiển thị và liên hệ với trường đó:

```html
<label for="ma-hoc-vien">Mã học viên</label>
<p id="ma-huong-dan">Mã gồm 6 chữ số.</p>
<input
  id="ma-hoc-vien"
  name="ma"
  inputmode="numeric"
  aria-invalid="true"
  aria-describedby="ma-huong-dan ma-loi"
  value="12A"
>
<p id="ma-loi">Mã học viên phải gồm đúng 6 chữ số.</p>
```

Đây là **trạng thái minh họa sau khi kiểm tra và phát hiện lỗi**. Trong trang thực tế, chỉ đặt `aria-invalid="true"` khi trường đã bị xác định là không hợp lệ; ứng dụng cần quản lý thời điểm hiển thị và thông báo lỗi thích hợp.

Nếu thay đoạn `<p id="ma-loi">` bằng `title="Mã phải gồm 6 chữ số"`, người dùng bàn phím/cảm ứng có thể không thấy lý do dữ liệu bị từ chối. Khi thông báo lỗi cần được đọc ngay lúc xuất hiện, cần thêm cơ chế thông báo phù hợp, chẳng hạn vùng trạng thái live hoặc quản lý tiêu điểm, tùy luồng biểu mẫu.

## 6. Nút, biểu tượng và liên kết: tên truy cập phải rõ

### Nút chỉ có biểu tượng

```html
<!-- Không nên: tên hành động chỉ nằm trong tooltip -->
<button type="button" title="Xóa mục">
  🗑
</button>
```

Hình biểu tượng có thể không diễn đạt hành động đầy đủ; người dùng trình đọc màn hình hoặc dùng điều khiển giọng nói cần một tên hành động rõ ràng.

Ưu tiên nút có **văn bản hiển thị**:

```html
<button type="button">
  Xóa mục
</button>
```

Nếu thiết kế thực sự cần nút chỉ có biểu tượng, hãy cung cấp tên truy cập mà công nghệ hỗ trợ có thể dùng, đồng thời bảo đảm biểu tượng đủ dễ hiểu và có hướng dẫn hiển thị khi cần:

```html
<button type="button" aria-label="Xóa mục khỏi danh sách">
  <span aria-hidden="true">🗑</span>
</button>
```

`aria-label` giúp tạo tên truy cập cho điều khiển trong trường hợp này, **nhưng không hiển thị nhãn cho người nhìn màn hình**. Vì thế nút có chữ vẫn thường rõ ràng hơn. Nếu giao diện dùng tooltip tùy biến cho nút chỉ có biểu tượng, tooltip cần truy cập được bằng bàn phím/cảm ứng và phải được thiết kế theo nhu cầu thực tế; thêm `title` không tự giải quyết các yêu cầu đó.

### Liên kết không rõ đích

```html
<!-- Không nên: đích chỉ được diễn giải trong title -->
<a href="/html/dang-ky/" title="Mở biểu mẫu đăng ký khóa HTML">
  Nhấn vào đây
</a>
```

Thay bằng:

```html
<a href="/html/dang-ky/">Đăng ký khóa HTML</a>
```

Văn bản liên kết có nghĩa hỗ trợ người đọc quét nội dung, người dùng bàn phím và người dùng trình đọc màn hình khi liệt kê riêng các liên kết. Không cần phụ thuộc vào `title` để biết đích.

## 7. Hình ảnh, nội dung nhúng và trường hợp đáng lưu ý

### Hình ảnh: `alt` khác `title`

```html
<!-- Sai mục đích: title không thay thế alt cho hình có ý nghĩa -->
<img src="/images/dom-tree.png" alt="" title="Sơ đồ cây DOM">
```

Nếu sơ đồ cây DOM truyền tải kiến thức, mô tả thay thế phải nằm trong `alt` và/hoặc phần giải thích hiển thị tương đương:

```html
<figure>
  <img
    src="/images/dom-tree.png"
    alt="Cây DOM gồm nút tài liệu, nút html và các nhánh head, body"
  >
  <figcaption>
    Minh họa quan hệ cha con giữa các nút trong cây DOM.
  </figcaption>
</figure>
```

- `alt` cung cấp văn bản thay thế phù hợp khi ảnh không tải được hoặc khi công nghệ hỗ trợ không truyền tải hình ảnh trực quan.
- `<figcaption>` đặt chú thích **hiển thị** gắn với hình.
- `title` có thể là chú giải phụ, nhưng không thay hai cơ chế trên.
- Với ảnh thuần trang trí, `alt=""` có thể phù hợp; đừng tạo một `title` chứa thông tin cần học trên ảnh trang trí.

Đối với sơ đồ phức tạp, `alt` ngắn gọn chưa đủ để giải thích mọi mối quan hệ: hãy bổ sung mô tả chi tiết trong nội dung trang.

### `<iframe>`: `title` có vai trò đặt tên truy cập

Không phải mọi cách dùng `title` đều chỉ là chú giải tùy chọn. Với `<iframe>`, một `title` mô tả đúng nội dung được nhúng là cách thông dụng và được khuyến nghị để cung cấp **tên truy cập của khung** cho công nghệ hỗ trợ.

```html
<section aria-labelledby="video-heading">
  <h2 id="video-heading">Video: Cấu trúc tài liệu HTML</h2>
  <iframe
    src="/videos/html-document-structure"
    title="Video hướng dẫn cấu trúc tài liệu HTML"
    loading="lazy"
    allowfullscreen
  ></iframe>
</section>
```

Heading hiển thị giúp người dùng biết nội dung đang ở đâu; `title` trên `<iframe>` giúp phân biệt mục đích khung nhúng khi điều hướng bằng công nghệ hỗ trợ. Tuy nhiên, `title` không thay phụ đề, bản chép lời hoặc mô tả tương đương mà video thực tế cần có.

**Phân biệt rõ ngoại lệ theo phần tử:** việc `<iframe>` cần tên truy cập phù hợp không có nghĩa mọi `<input>`, `<button>` hoặc `<a>` nên chỉ dựa vào `title`.

## 8. Một số điểm kỹ thuật khi viết `title`

### Giá trị là văn bản, cần escape đúng cú pháp

Trong mã HTML, nếu thuộc tính dùng nháy kép, dấu nháy kép bên trong giá trị phải được escape bằng `&quot;`; dấu `&` thuộc dữ liệu nên viết `&amp;`.

```html
<p title="Đọc bài &quot;HTML &amp; CSS&quot; để biết thêm">
  Tài liệu liên quan
</p>
```

Khi trình duyệt phân tích thành DOM, giá trị thực là `Đọc bài "HTML & CSS" để biết thêm`. Chữ `&quot;` và `&amp;` là cách viết ở **mã nguồn HTML**, không phải chuỗi người dùng bắt buộc nhìn thấy.

### Không dùng `title` như một vùng nội dung tương tác

```html
<!-- Không phù hợp: markup trong title không thành nút hoặc liên kết -->
<span title="<a href='/ho-tro/'>Liên hệ hỗ trợ</a>">
  Gặp lỗi?
</span>
```

Nội dung thuộc tính không được phân tích thành phần tử `<a>` có thể bấm. Nếu người dùng cần liên kết hỗ trợ, hãy đặt liên kết thật trong `<body>`:

```html
<p>Gặp lỗi? <a href="/ho-tro/">Liên hệ hỗ trợ</a>.</p>
```

### Không dùng `title` để lưu dữ liệu cho chương trình

Nếu ứng dụng cần lưu mã định danh riêng trên phần tử, dùng cơ chế dữ liệu như `data-*` thay vì đặt vào một lời chú giải có thể bị hiển thị:

```html
<button type="button" data-lesson-id="html-009">
  Mở bài học
</button>
```

`data-lesson-id` dành cho dữ liệu ứng dụng; văn bản nút vẫn cho người dùng biết hành động. Không đặt mã truy cập, token hoặc dữ liệu bí mật trong `title` hay các thuộc tính HTML khác, vì chúng nằm trong tài liệu phía trình duyệt.

### Thuộc tính `title` có thể được kế thừa theo quy tắc HTML

Theo ngữ nghĩa HTML, nếu phần tử không có `title` riêng, thông tin tư vấn từ một phần tử tổ tiên có thể áp dụng cho nó. Thuộc tính `title=""` biểu thị rằng lời chú giải của tổ tiên không liên quan đến phần tử đó. Cách trình duyệt thực tế trình bày tooltip vẫn có thể khác nhau.

```html
<div title="Ghi chú chung về nhóm ví dụ">
  <p>Ví dụ thứ nhất.</p>
  <p title="">Ví dụ thứ hai, không dùng ghi chú từ nhóm.</p>
</div>
```

Vì tính chất này, đừng đặt lời nhắc quan trọng trên một vùng chứa rộng rồi giả định mọi phần tử con sẽ truyền tải được lời nhắc. Hãy để thông tin cần thiết ở vị trí hiển thị cụ thể, gần nội dung liên quan.

## 9. Nếu thực sự cần tooltip, thiết kế thế nào?

Một tooltip tự tạo bằng CSS/JavaScript có thể cho phép kiểm soát nhiều hơn, nhưng nó cần được thiết kế và thử nghiệm cẩn thận. Với nội dung xuất hiện khi hover hoặc focus, các yêu cầu về khả năng tiếp cận thường bao gồm:

- Người dùng bàn phím có cách **mở** lời chú giải, không phụ thuộc chuột.
- Nội dung xuất hiện thêm không che mất thông tin mà người dùng phải đọc; khi phù hợp có thể **đóng** mà không buộc di chuyển tiêu điểm.
- Nếu con trỏ cần đi vào vùng lời chú giải, nội dung vẫn **giữ hiển thị đủ lâu** để đọc.
- Lời chú giải tồn tại đủ lâu và có quan hệ rõ với thành phần kích hoạt.
- Nếu nội dung có thao tác bắt buộc hoặc tương tác phức tạp, hãy cân nhắc một vùng mở rộng, hộp thoại hay thành phần phù hợp thay vì tooltip chỉ chứa văn bản.

Các đặc điểm trên gắn với yêu cầu về nội dung xuất hiện khi hover hoặc focus trong WCAG 2.2, tiêu chí 1.4.13. Dù xây dựng tooltip tốt, **thông tin quyết định vẫn nên hiển thị trong luồng nội dung chính** khi người dùng cần nó để hoàn thành tác vụ.

Ví dụ, nếu có điều kiện “Mật khẩu phải dài ít nhất 12 ký tự”, hãy đặt ngay dưới ô nhập. Đừng đợi người dùng kích hoạt tooltip để khám phá điều kiện rồi mới thử lại nhiều lần.

## 10. Bài thực hành: tìm điểm phụ thuộc vào `title`

Giả sử bạn đang làm trang đăng ký lớp HTML. Hãy xem ba đoạn HTML sau và xác định điểm khiến người dùng có thể bị thiếu thông tin.

**Tình huống A — Ô nhập liệu:**

```html
<input type="text" name="ho-ten" title="Họ và tên của học viên">
```

**Tình huống B — Liên kết:**

```html
<a href="/hoc-phi/" title="Xem học phí và lịch thanh toán">
  Xem thêm
</a>
```

**Tình huống C — Hình ảnh:**

```html
<img src="/images/lich-hoc.png" alt="" title="Lịch học: thứ Ba và thứ Năm">
```

Yêu cầu:

1. Nêu thông tin nào **không thể chỉ đặt** trong `title`.
2. Viết lại từng đoạn để thông tin quan trọng đọc được mà không cần hover.
3. Giải thích ngắn cách giải pháp mới hỗ trợ người dùng bàn phím, cảm ứng, công nghệ hỗ trợ hoặc người gặp lỗi tải hình.

### Đáp án tự đối chiếu

**A — Dùng nhãn hiển thị:**

```html
<label for="ho-ten">Họ và tên của học viên</label>
<input id="ho-ten" type="text" name="ho-ten" autocomplete="name">
```

Nhãn có mặt trong trang và liên kết với ô nhập qua `for`/`id`.

**B — Viết văn bản liên kết mô tả đúng đích:**

```html
<a href="/hoc-phi/">Xem học phí và lịch thanh toán</a>
```

Người dùng biết nội dung sẽ mở, kể cả khi không thể nhìn thấy tooltip.

**C — Dùng mô tả thay thế và văn bản trực tiếp:**

```html
<figure>
  <img
    src="/images/lich-hoc.png"
    alt="Lịch học của lớp HTML"
  >
  <figcaption>Lớp HTML học vào thứ Ba và thứ Năm.</figcaption>
</figure>
```

Nếu hình không tải, người đọc vẫn nhận được lịch học từ `<figcaption>` và thông tin thay thế từ `alt`. Khi hình thật mang thêm dữ liệu quan trọng như giờ học hoặc địa điểm, phần mô tả hiển thị cũng phải cung cấp đủ dữ kiện đó; ví dụ trên chỉ dựa vào thông tin được cho trong đề.

## 11. Checklist kiểm tra trước khi hoàn thiện trang

Hãy thử trang với **không rê chuột lên bất kỳ phần tử nào**, sau đó tự trả lời:

1. Mỗi ô nhập có một `<label>` hiển thị và liên kết đúng không?
2. Thông tin về dữ liệu bắt buộc, định dạng nhập và lỗi có sẵn trong nội dung trang không?
3. Văn bản nút và liên kết có mô tả được hành động hoặc đích không?
4. Hình có ý nghĩa có `alt` phù hợp, và phần mô tả chi tiết quan trọng có được đặt trong văn bản không?
5. Mỗi `<iframe>` có tên truy cập mô tả mục đích nội dung nhúng không?
6. Khi dùng `Tab` để chuyển tiêu điểm, người dùng có thể hoàn thành tác vụ mà không cần tooltip không?
7. Trên màn hình cảm ứng và khi JavaScript chưa tải, người dùng còn nhìn thấy đủ hướng dẫn thiết yếu không?
8. Nếu đã kiểm tra bằng trình đọc màn hình, thuộc tính `title` có bị đọc lặp hoặc không được đọc như bạn dự đoán không? Kết quả ở một trình duyệt không thay cho việc thiết kế nội dung hiển thị đúng ngay từ đầu.

Trong Developer Tools, có thể xem phần tử và thuộc tính `title` ở tab Elements, sau đó thử điều hướng bằng bàn phím và kiểm tra thông tin tên/mô tả truy cập trong phần Accessibility (nếu trình duyệt hỗ trợ). Các phép kiểm tra này giúp phát hiện vấn đề thực tế; kết quả có thể thay đổi theo tổ hợp trình duyệt và công nghệ hỗ trợ.

**Ghi nhớ:** `title` là thuộc tính toàn cục dùng cho **thông tin tư vấn bổ sung**. Tooltip gốc không phải một kênh đáng tin cậy để truyền tải điều kiện bắt buộc, nhãn biểu mẫu, lỗi, đích liên kết hay nội dung thay thế hình ảnh. Hãy để thông tin quan trọng nằm trong văn bản và cấu trúc HTML có ngữ nghĩa phù hợp; dùng `title` như phần hỗ trợ có chủ đích và chú ý đến các trường hợp đặt tên truy cập đặc thù như `<iframe>`.
