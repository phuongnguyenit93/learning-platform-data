# Phân biệt cú pháp hợp lệ với cấu trúc có ý nghĩa đúng

Một trang có thể **được trình duyệt hiển thị bình thường** nhưng vẫn khó sử dụng: tiêu đề chỉ là chữ to, nút bấm thực chất là `div`, ô nhập thiếu nhãn hoặc bảng được dùng để căn bố cục. Ngược lại, một đoạn HTML viết sai quy tắc lồng phần tử đôi khi vẫn hiện ra vì trình duyệt tự khôi phục lỗi. Hai hiện tượng này cho thấy cần phân biệt **cú pháp và tính hợp lệ của HTML** với **ý nghĩa mà cấu trúc truyền đạt cho người và phần mềm**.

Trong chương **Cú pháp và lồng phần tử** của học phần **WEB_HTML**, bài học này giúp bạn kiểm tra cả cấu trúc tài liệu lẫn ngữ nghĩa khi xây dựng trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Mục tiêu thực tế là để trang vẫn dễ hiểu, dễ tiếp cận và dùng được khi JavaScript, CSS hoặc tài nguyên tải chậm hay gặp lỗi.

## 1. Ba câu hỏi khác nhau khi đánh giá HTML

Một tệp HTML nên được xem xét ở ba tầng:

1. **Trình duyệt phân tích được không?** Trình phân tích HTML (HTML parser) đọc chuỗi ký tự, nhận diện token và dựng cây DOM. Trình duyệt có cơ chế xử lý nhiều lỗi nên việc “hiện ra màn hình” **không chứng minh** tài liệu hợp lệ.
2. **Cấu trúc có tuân theo quy tắc HTML không?** Các phần tử có **content model** (loại nội dung con được phép), quy tắc lồng nhau, thuộc tính và các ràng buộc khác. Công cụ kiểm tra HTML có thể phát hiện nhiều vi phạm ở tầng này.
3. **Các phần tử có diễn đạt đúng mục đích nội dung và tương tác không?** Thẻ cần phản ánh vai trò thật: tiêu đề là `h1`–`h6`, điều hướng là liên kết, hành động là nút, dữ liệu bảng dùng phần tử bảng, trường nhập có nhãn. Một tài liệu hoàn toàn hợp lệ về cú pháp vẫn có thể diễn đạt ý nghĩa kém.

| Câu hỏi | Ví dụ | Cách kiểm chứng |
| --- | --- | --- |
| Trình duyệt hiểu và dựng DOM ra sao? | Thẻ `p` chưa đóng, `tbody` được tự tạo | Xem DOM ở DevTools |
| HTML có tuân theo quy tắc của ngôn ngữ không? | `button` nằm bên trong liên kết, `div` nằm trong `p` | HTML validator, đối chiếu quy tắc phần tử |
| Cấu trúc có đúng ý nghĩa cần truyền đạt không? | Dùng `div` thay nút, dùng chữ in đậm thay tiêu đề | Xem mục đích nội dung, thử bàn phím và công nghệ hỗ trợ |
| Trang còn sử dụng được khi tài nguyên lỗi không? | Liên kết chỉ hoạt động qua `onclick`, ảnh thiếu mô tả phù hợp | Kiểm tra khi JavaScript tắt, tải chậm hoặc ảnh lỗi |

**Từ “hợp lệ” có thể gây nhầm lẫn:** một số người dùng từ này để chỉ “parser không lỗi”, số khác để chỉ “tài liệu phù hợp với chuẩn HTML”. Trong bài, khi nói **hợp lệ theo HTML**, ta xét các quy tắc cú pháp, nội dung và lồng phần tử của HTML; khi nói **có ý nghĩa đúng**, ta xét việc các phần tử mô tả chính xác nội dung và hành vi mà trang cần cung cấp. Hai tiêu chí liên quan nhau nhưng không thay thế nhau.

## 2. Trình duyệt xử lý được không có nghĩa là HTML đúng

### 2.1. Quy tắc lồng phần tử quyết định cấu trúc

Xét mã nguồn:

```html
<p>Thông báo <div class="note">Giao hàng hôm nay</div></p>
```

`div` không được phép làm phần tử con của `p` vì `p` chỉ nhận nội dung dạng *phrasing content* (những phần tử phù hợp trong dòng văn bản). Trình phân tích HTML có quy tắc tự đóng đoạn `p` khi gặp một phần tử khối như `div`. Kết quả DOM không có `div` nằm bên trong `p` như cách viết trong nguồn; dấu đóng `</p>` dư còn có thể khiến trình phân tích tạo thêm một `p` rỗng.

Viết rõ ý định bằng cấu trúc hợp lệ:

```html
<p>Thông báo</p>
<div class="note">Giao hàng hôm nay</div>
```

Nếu “Giao hàng hôm nay” là một thông điệp văn bản độc lập, cách viết còn có ý nghĩa rõ hơn:

```html
<section aria-labelledby="delivery-title">
  <h2 id="delivery-title">Thông báo</h2>
  <p>Giao hàng hôm nay.</p>
</section>
```

Ở ví dụ thứ ba, `section` nhóm nội dung có chủ đề; `h2` cung cấp tiêu đề, `p` chứa đoạn văn. Thuộc tính `aria-labelledby` liên kết tên của vùng với tiêu đề, hữu ích khi muốn vùng được nhận diện rõ ràng bởi công nghệ hỗ trợ. Không cần thêm ARIA vào mọi `section` một cách máy móc; hãy dùng khi vùng đó thực sự cần tên và mục đích riêng.

### 2.2. HTML không phải XML: có thẻ được phép lược bỏ

Ví dụ:

```html
<ul>
  <li>HTML
  <li>CSS
</ul>
```

Trong cú pháp HTML, thẻ đóng `</li>` có thể được lược bỏ trong những ngữ cảnh nhất định. Trình duyệt hiểu đây là **hai phần tử `li` cùng cấp**, không phải một phần tử lồng trong phần tử kia. Do đó, không thể lấy tiêu chí “mọi thẻ đều có thẻ đóng” của XML để đánh giá HTML.

Tuy vậy, trong tài liệu dành cho học tập và bảo trì, việc đóng thẻ rõ ràng giúp dễ kiểm tra:

```html
<ul>
  <li>HTML</li>
  <li>CSS</li>
</ul>
```

Các phần tử rỗng như `img`, `input`, `meta` và `br` không dùng thẻ đóng trong cú pháp HTML. Quan trọng hơn hình thức là tuân thủ **quy tắc nội dung** và giữ cấu trúc dễ hiểu.

### 2.3. Cấu trúc bị sửa khi tạo DOM

Với mã nguồn:

```html
<table>
  <tr><td>A</td></tr>
</table>
```

Trình phân tích HTML thường tạo phần tử `tbody` ngầm định trong DOM. Vì vậy bộ chọn CSS `table > tr` không khớp với hàng đó, còn `table > tbody > tr` thì có. Việc phát sinh `tbody` trong trường hợp này là hành vi phân tích HTML có quy tắc; không nên coi cứ khác nhau giữa nguồn và DOM là lỗi.

Khi gặp vấn đề lồng phần tử, hãy kiểm tra cả **mã nguồn** và **cây DOM sau khi trình duyệt phân tích**. Một bố cục trông đúng có thể che giấu việc các nút không nằm ở vị trí bạn tưởng.

## 3. HTML có thể hợp lệ mà ý nghĩa vẫn sai

### 3.1. Chữ lớn không tự trở thành tiêu đề

Đoạn sau có thể hợp lệ:

```html
<div class="large-bold">Chính sách đổi trả</div>
<p>Bạn có thể yêu cầu đổi trả trong thời hạn quy định.</p>
```

CSS có thể làm `div` nhìn giống tiêu đề, nhưng nó vẫn là phần tử trung tính về ngữ nghĩa. Trình đọc màn hình và các công cụ khai thác cấu trúc tiêu đề sẽ không coi nó là một tiêu đề HTML.

Viết:

```html
<h2>Chính sách đổi trả</h2>
<p>Bạn có thể yêu cầu đổi trả trong thời hạn quy định.</p>
```

Dùng cấp tiêu đề dựa trên **quan hệ giữa các phần nội dung**, không dựa trên cỡ chữ mong muốn. Thông thường `h1` diễn đạt tiêu đề chính, các `h2` là phần lớn, `h3` là mục con của `h2`. Việc nhảy cấp chỉ để có kiểu chữ khác có thể làm người đọc khó theo dõi cấu trúc; hãy dùng CSS để đổi kiểu chữ.

### 3.2. Phần tử nhìn như nút chưa chắc là nút

Đoạn HTML sau có thể phân tích được và `div` là phần tử được phép dùng:

```html
<div class="primary-button" onclick="openFilters()">Mở bộ lọc</div>
```

Nhưng `div` không mặc nhiên nhận phím **Tab**, không có hành vi kích hoạt chuẩn bằng **Enter/Space** và không truyền đạt vai trò “nút bấm” như một `button`. Ngoài ra, nếu script chưa chạy thì tương tác không hoạt động.

Nếu mục đích là **thực hiện hành động trong trang**, dùng:

```html
<button type="button" id="filter-toggle">Mở bộ lọc</button>
```

JavaScript có thể bổ sung xử lý cho `filter-toggle` khi sẵn sàng; nút đã có sẵn ngữ nghĩa và hành vi bàn phím đúng. Việc sử dụng `button` không tự bảo đảm hành động vẫn hoạt động khi JavaScript lỗi: với hành động phụ thuộc script, cần thiết kế phương án thay thế nếu đó là tính năng thiết yếu.

Nếu mục đích là **đi đến một địa chỉ khác**, dùng liên kết:

```html
<a href="/bo-loc">Xem trang bộ lọc</a>
```

Đây là phân biệt cơ bản:

| Nhu cầu | Phần tử phù hợp | Lý do |
| --- | --- | --- |
| Điều hướng đến tài liệu/trang khác | `<a href="...">` | Có đích liên kết, mở bằng chuột, bàn phím, menu ngữ cảnh |
| Gửi biểu mẫu | `<button type="submit">` | Gắn với ngữ nghĩa gửi form và cơ chế nhập liệu |
| Bật/tắt nội dung hoặc mở hộp thoại | `<button type="button">` | Đại diện cho hành động và dùng được qua bàn phím |
| Tiêu đề của phần nội dung | `<h2>`, `<h3>`… | Tạo cấu trúc đọc và điều hướng theo heading |
| Đoạn văn bình thường | `<p>` | Thể hiện nội dung văn bản dạng đoạn |

**Lưu ý:** nút và liên kết là các thành phần tương tác, nên không lồng chúng vào nhau như `<a href="/x"><button>Đi tiếp</button></a>`. Kiểu lồng này vi phạm ràng buộc content model và có thể tạo hành vi khó dự đoán. Chọn **một** phần tử đúng với mục đích.

### 3.3. Có ô nhập không đồng nghĩa có biểu mẫu dễ tiếp cận

Ví dụ chưa đủ ngữ nghĩa:

```html
<span>Email</span>
<input type="email" placeholder="Nhập email">
<div class="send">Gửi</div>
```

Các thành phần này có thể được hiển thị theo ý muốn, nhưng chữ “Email” chưa gắn với trường nhập; placeholder không thay thế một nhãn ổn định; `div` “Gửi” không phải nút gửi form.

Cấu trúc tốt hơn:

```html
<form action="/dang-ky" method="post">
  <label for="email">Địa chỉ email</label>
  <input id="email" name="email" type="email" autocomplete="email" required>
  <button type="submit">Đăng ký</button>
</form>
```

Giải thích các phần quan trọng:

- `label[for="email"]` liên kết với `input#email`, tạo **nhãn có thể truy cập** và vùng nhấp hữu ích.
- `name="email"` quy định tên trường trong dữ liệu gửi; `id` dùng cho quan hệ với nhãn và thao tác DOM.
- `type="email"` cung cấp loại dữ liệu và cơ chế kiểm tra đầu vào phù hợp; `required` biểu thị trường bắt buộc.
- `button type="submit"` kích hoạt thao tác gửi của biểu mẫu bằng hành vi HTML chuẩn.
- `action` và `method` thể hiện nơi nhận và cách gửi dữ liệu. Đường dẫn `/dang-ky` chỉ là ví dụ; hệ thống thực tế phải có máy chủ xử lý và kiểm tra dữ liệu phía server.

Nhờ dùng cấu trúc form chuẩn, thao tác gửi **có thể hoạt động mà không cần JavaScript** nếu endpoint hoạt động. Đây là cách hữu ích để trang chịu được tình huống script tải chậm hoặc bị lỗi.

### 3.4. Bảng dùng để diễn đạt dữ liệu, không chỉ căn cột

Ví dụ hiển thị một bảng có thể đúng định dạng nhưng thiếu ý nghĩa của từng cột:

```html
<table>
  <tr><td>Sản phẩm</td><td>Giá</td></tr>
  <tr><td>Chuột không dây</td><td>250.000 đ</td></tr>
</table>
```

Ô đầu hàng chưa được mô tả là **tiêu đề cột**. Có thể viết:

```html
<table>
  <caption>Bảng giá phụ kiện</caption>
  <thead>
    <tr>
      <th scope="col">Sản phẩm</th>
      <th scope="col">Giá</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Chuột không dây</td>
      <td>250.000 đ</td>
    </tr>
  </tbody>
</table>
```

`caption` nêu chủ đề bảng; `th` xác định ô tiêu đề; `scope="col"` nêu quan hệ với dữ liệu bên dưới. Các quan hệ này giúp công nghệ hỗ trợ diễn giải bảng tốt hơn. Đối với bố cục trang thuần túy, dùng CSS layout thay vì bảng dữ liệu.

### 3.5. Một hình ảnh có hiển thị không có nghĩa là đã truyền đạt nội dung

```html
<img src="/img/ban-do.png" alt="Hình ảnh">
```

Đây là ví dụ có thuộc tính `alt` nhưng văn bản thay thế quá chung chung nếu bản đồ thực sự mang thông tin quan trọng. Với hình ảnh cung cấp vị trí cửa hàng, có thể viết:

```html
<figure>
  <img
    src="/img/ban-do.png"
    alt="Sơ đồ vị trí cửa hàng ở góc đường A và đường B">
  <figcaption>Vị trí cửa hàng</figcaption>
</figure>
```

Nếu bản đồ chứa nhiều chi tiết thiết yếu như tuyến đường, điểm dừng và lối tiếp cận, cần có phần giải thích văn bản đủ chi tiết bên cạnh, không chỉ một mô tả `alt` ngắn.

Ngược lại, nếu ảnh **hoàn toàn trang trí** và đã có nội dung tương đương xung quanh, `alt=""` thường phù hợp để trình đọc màn hình bỏ qua ảnh. Giá trị `alt` được quyết định bởi **vai trò của ảnh trong ngữ cảnh**, không đơn thuần bởi sự hiện diện của tệp ảnh. Khi ảnh không tải được, văn bản thay thế phù hợp vẫn giúp giữ ý nghĩa.

## 4. Cấu trúc có ý nghĩa phải xét cả quan hệ cha–con

Không phải cứ chọn đúng tên thẻ là có thể đặt nó ở bất kỳ đâu. Một số ví dụ phổ biến:

| Cách viết cần xem lại | Vấn đề | Hướng sửa |
| --- | --- | --- |
| `<p><div>...</div></p>` | `div` không thuộc loại nội dung cho phép trong `p`; parser có thể tự đóng `p` | Đặt `div` cạnh `p` hoặc dùng phần tử phù hợp |
| `<ul><div><li>...</li></div></ul>` | `ul` cần các mục danh sách `li` trực tiếp (ngoài các phần tử hỗ trợ script theo quy tắc) | Đặt `li` trực tiếp dưới `ul` |
| `<a href="/x"><button>...</button></a>` | Lồng phần tử tương tác trong liên kết | Chọn một liên kết hoặc một nút |
| `<form><form>...</form></form>` | Biểu mẫu lồng biểu mẫu không hợp lệ; parser có thể bỏ qua thẻ mở `form` lồng | Dùng một biểu mẫu hoặc các biểu mẫu độc lập |
| `<label for="email">Số điện thoại</label><input id="email" name="email" type="email">` | Tham chiếu nhãn hợp lệ nhưng nội dung nhãn mô tả sai dữ liệu thực tế | Đổi nội dung nhãn thành “Địa chỉ email” |

Không phải tất cả vấn đề trong bảng có cùng tính chất: một số là **vi phạm ràng buộc nội dung của chuẩn HTML**; ví dụ cuối hợp lệ về quan hệ `for`–`id` nhưng **nhãn sai ý nghĩa**. Ngược lại, nếu `for` trỏ đến một `id` không tồn tại, đó còn là lỗi ràng buộc tham chiếu của HTML và làm mất quan hệ nhãn–trường. Hãy phân loại đúng để sửa nguyên nhân.

Các phần tử cấu trúc như `header`, `nav`, `main`, `article`, `section`, `aside` và `footer` cũng cần đặt theo mục đích:

- `nav` dùng cho một **nhóm liên kết điều hướng quan trọng**, không cần bọc mọi liên kết trên trang.
- `main` chứa nội dung chính của tài liệu; trong giao diện thông thường nên có một vùng `main` chính đang hoạt động.
- `article` phù hợp với một đơn vị nội dung tương đối độc lập, như bài viết hoặc thẻ tin có thể hiểu riêng.
- `section` dùng để nhóm một chủ đề nội dung rõ ràng, thường có heading. Nếu nhóm chỉ để căn lề hoặc tô nền, `div` có thể phù hợp hơn.

Cách hiểu đúng ngữ nghĩa giúp tránh hai thái cực: chỉ dùng `div` cho mọi thứ, hoặc dùng thẻ có ý nghĩa đặc biệt ở những chỗ không mang ý nghĩa đó.

## 5. Ví dụ xuyên suốt: trang tra cứu đơn hàng

Yêu cầu: trang phải có tiêu đề, ô nhập mã đơn, nút gửi yêu cầu tra cứu và liên kết hướng dẫn. Nếu JavaScript lỗi, người dùng vẫn có thể nhập mã và gửi bằng biểu mẫu HTML tới máy chủ.

### Phiên bản A: trình duyệt vẫn hiển thị, ngữ nghĩa yếu

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tra cứu đơn hàng</title>
</head>
<body>
  <div class="large">Tra cứu đơn hàng</div>
  <div>Nhập mã đơn hàng</div>
  <input id="order-code" type="text" placeholder="VD: DH123">
  <div class="button">Tra cứu</div>
  <div class="link">Hướng dẫn tìm mã đơn hàng</div>
</body>
</html>
```

Đây là HTML dễ phân tích, nhưng **không thực hiện đúng nhiệm vụ**:

- Tiêu đề chính chỉ là `div`, không có cấu trúc heading.
- Chữ “Nhập mã đơn hàng” không có quan hệ `label` với ô nhập.
- Ô nhập không có `name` nên không tham gia dữ liệu gửi form theo cách mong đợi.
- “Tra cứu” và “Hướng dẫn” chỉ là `div`; lớp CSS có tên `button` hoặc `link` không tạo ra hành vi nút hay liên kết.
- Không có `form` và `action` để gửi yêu cầu bằng HTML chuẩn.

### Phiên bản B: cấu trúc đúng mục đích và có cơ chế dự phòng

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tra cứu đơn hàng</title>
</head>
<body>
  <main>
    <h1>Tra cứu đơn hàng</h1>
    <p>Nhập mã đơn hàng để xem trạng thái xử lý.</p>

    <form action="/tra-cuu" method="get">
      <label for="order-code">Mã đơn hàng</label>
      <input
        id="order-code"
        name="ma-don"
        type="text"
        placeholder="Ví dụ: DH123"
        required>
      <button type="submit">Tra cứu</button>
    </form>

    <p>
      <a href="/huong-dan">Hướng dẫn tìm mã đơn hàng</a>
    </p>
  </main>
</body>
</html>
```

Phiên bản B diễn đạt đúng vai trò của các phần:

1. `html lang="vi"` xác định ngôn ngữ của tài liệu; `title` đặt tên trang trên trình duyệt.
2. `main` và `h1` cho biết đây là nội dung chính và tiêu đề chính.
3. `label` gắn trực tiếp với trường nhập, `name` tạo tên tham số gửi đi.
4. `button type="submit"` cung cấp hành vi gửi chuẩn, kể cả khi không có mã JavaScript tùy chỉnh.
5. `a href` là liên kết thật, có thể mở bằng bàn phím hoặc menu ngữ cảnh.

Nếu máy chủ triển khai endpoint `/tra-cuu`, biểu mẫu `GET` gửi mã dưới dạng tham số truy vấn, ví dụ `/tra-cuu?ma-don=DH123`. Đây chỉ là minh họa đường đi dữ liệu; trang thực tế cần xử lý mã không hợp lệ và trả về kết quả có ngữ nghĩa. Không dùng `GET` để gửi mật khẩu hay dữ liệu nhạy cảm vì tham số truy vấn có thể xuất hiện trong URL và nhật ký truy cập.

Có thể bổ sung CSS để trình bày đẹp, JavaScript để tra cứu không tải lại trang, trạng thái đang tải hoặc thông báo lỗi. Tuy nhiên, các tính năng bổ sung nên giữ lại nhãn, quan hệ form và cách sử dụng bằng bàn phím. Nếu script bị lỗi, biểu mẫu HTML và liên kết vẫn có hành vi hữu ích khi máy chủ hỗ trợ.

## 6. Kiểm tra đúng loại lỗi bằng đúng công cụ

Không có một công cụ nào tự khẳng định được trang “đúng” ở mọi tầng. Một quy trình thực tế:

1. **Xác định ý định.** Phần nội dung là tiêu đề, đoạn văn, điều hướng, nút hành động, bảng dữ liệu hay biểu mẫu? Người dùng cần làm gì?
2. **Đọc HTML nguồn.** Kiểm tra thẻ mở/đóng, thuộc tính, vị trí lồng nhau, nhãn và các phần tử cấu trúc.
3. **Chạy HTML validator.** Ví dụ, dùng [Nu Html Checker](https://validator.w3.org/nu/) để phát hiện nhiều lỗi lồng phần tử, thuộc tính hoặc ràng buộc của tài liệu. Validator có thể phát hiện lỗi chuẩn nhưng không biết nội dung bạn *định* truyền đạt.
4. **Xem cây DOM trong DevTools.** Đối chiếu tab *Elements* với mã nguồn, nhất là `p`, `table` và các vùng được cập nhật bằng JavaScript.
5. **Dùng bàn phím.** Bấm **Tab**, **Shift+Tab**, **Enter** và **Space** ở các vị trí phù hợp. Kiểm tra thứ tự focus, khả năng kích hoạt, nhãn và thông báo lỗi.
6. **Kiểm tra khả năng truy cập.** Dùng accessibility inspector, công cụ kiểm tra tự động và khi có điều kiện thử với trình đọc màn hình. Các công cụ tự động chỉ hỗ trợ một phần đánh giá; vẫn cần xem nội dung có hợp lý với người dùng không.
7. **Thử trường hợp tải lỗi.** Tắt JavaScript hoặc mô phỏng mạng chậm; kiểm tra xem tiêu đề, liên kết, biểu mẫu và văn bản thay thế ảnh còn hữu ích không.

Đặc biệt cần phân biệt **HTML validator** và **kiểm tra khả năng truy cập**. Một tài liệu không báo lỗi cú pháp vẫn có thể có tiêu đề kém rõ ràng, văn bản liên kết vô nghĩa (“Bấm vào đây”), hoặc mô tả ảnh không phù hợp. Ngược lại, một lỗi lồng phần tử có thể làm thay đổi DOM và kéo theo lỗi khả năng truy cập dù giao diện nhìn ngoài có vẻ bình thường.

## 7. Các ngộ nhận cần tránh

**“Trình duyệt hiển thị đúng thì HTML hợp lệ.”** Trình duyệt có cơ chế khôi phục lỗi. Hãy dùng validator và xem DOM thay vì đánh giá bằng hình ảnh trang.

**“Đổi CSS là đủ để biến `div` thành tiêu đề hoặc nút.”** CSS thay đổi cách hiển thị; nó không mặc nhiên tạo ngữ nghĩa hay hành vi bàn phím của phần tử HTML gốc.

**“Bất cứ HTML hợp lệ nào cũng dễ tiếp cận.”** Khả năng truy cập còn phụ thuộc tên có ý nghĩa, quan hệ giữa các phần, điều hướng bàn phím, nội dung thay thế và hành vi thực tế.

**“Càng dùng nhiều `section`, `article` hoặc ARIA thì càng đúng.”** Phần tử và thuộc tính phải đúng vai trò. Ưu tiên phần tử HTML có sẵn ngữ nghĩa phù hợp trước khi bổ sung ARIA.

**“Placeholder là nhãn.”** Placeholder là gợi ý ngắn, có thể biến mất khi nhập; nó không thay thế `label` gắn với trường.

**“Lồng các thẻ tương tác với nhau sẽ tăng vùng nhấp.”** Nút bên trong liên kết hoặc nút bên trong nút vi phạm ràng buộc và có thể gây xung đột tương tác. Dùng một phần tử tương tác đúng mục đích.

**“Chỉ cần kiểm tra HTML nguồn, khỏi cần xem DOM.”** Trình phân tích có thể thay đổi cấu trúc trong quá trình phục hồi lỗi; JavaScript cũng có thể thay đổi DOM sau khi tải.

## 8. Tự luyện tập

### Bài 1: Phân loại vấn đề

Với mỗi đoạn, cho biết vấn đề chính là **(A) vi phạm quy tắc HTML/lồng phần tử**, **(B) HTML có thể hợp lệ nhưng ngữ nghĩa hoặc khả năng sử dụng chưa tốt**, hay **(C) đúng ý nghĩa trong bối cảnh được nêu**. Một đoạn có thể có nhiều vấn đề, nhưng chọn điểm nổi bật nhất.

1. `<a href="/tai-ve"><button>Tải tài liệu</button></a>`
2. `<div style="font-size: 2rem">Hướng dẫn sử dụng</div>` — đây là tiêu đề chính của trang.
3. `<button type="submit">Gửi</button>` — nút nằm bên trong một `form` cần gửi dữ liệu.
4. `<label for="phone">Số điện thoại</label><input id="mobile" name="phone">`
5. `<ul><li>Bánh mì</li><li>Sữa</li></ul>` — hai mục trong danh sách mua sắm.

### Bài 2: Sửa biểu mẫu

Đoạn sau hiển thị ô nhập và nút giả:

```html
<div>Họ tên</div>
<input type="text" placeholder="Họ tên">
<div class="submit" onclick="send()">Gửi</div>
```

Hãy viết lại bằng `form`, `label`, `input` và `button`. Giả sử đường dẫn xử lý là `/lien-he`, phương thức `post`, trường dữ liệu phải có tên `ho-ten` và người dùng cần nhập giá trị trước khi gửi.

### Bài 3: Kiểm tra khi mạng chậm

Một trang hiển thị nút “Xem chi tiết” dưới dạng `span` có sự kiện JavaScript chuyển URL, trong khi ảnh sản phẩm không có văn bản thay thế. Hãy nêu:

- Hai thay đổi HTML để nội dung hữu ích hơn khi script hoặc ảnh lỗi.
- Hai bước kiểm tra để xác nhận DOM và hành vi sử dụng bằng bàn phím.

### Đáp án tham khảo

**Bài 1:**

1. **A** — không lồng `button` tương tác trong `a`. Nếu đi sang trang tài liệu, chỉ cần `<a href="/tai-ve">Tải tài liệu</a>`.
2. **B** — `div` có thể hợp lệ nhưng không diễn đạt tiêu đề chính; nên dùng `h1` và CSS để thiết kế cỡ chữ.
3. **C** — phù hợp cho hành động gửi biểu mẫu trong bối cảnh đã nêu.
4. **A (đồng thời gây vấn đề ngữ nghĩa)** — `for="phone"` không tham chiếu đến phần tử điều khiển có `id="phone"` nên vi phạm ràng buộc của thuộc tính `for` và mất quan hệ nhãn–trường. Sửa `for="mobile"` hoặc `id="phone"` cho khớp.
5. **C** — `ul` chứa các `li` đúng vai trò của một danh sách.

**Bài 2:**

```html
<form action="/lien-he" method="post">
  <label for="full-name">Họ tên</label>
  <input id="full-name" name="ho-ten" type="text" required>
  <button type="submit">Gửi</button>
</form>
```

Cấu trúc này dùng cơ chế gửi HTML chuẩn; endpoint `/lien-he` cần được máy chủ triển khai và xác thực dữ liệu đầu vào.

**Bài 3:** Thay `span` chuyển trang bằng `<a href="/chi-tiet">Xem chi tiết</a>`; bổ sung `alt` phù hợp cho ảnh mang thông tin (hoặc `alt=""` nếu chỉ trang trí). Trong DevTools, kiểm tra cây DOM và thuộc tính `href`/`alt`; sau đó dùng **Tab** và **Enter** để thử liên kết, đồng thời mô phỏng tắt JavaScript hoặc ảnh tải lỗi để xem nội dung dự phòng.

## 9. Kết luận thực hành

Khi viết HTML, hãy tự hỏi theo thứ tự: **trình duyệt sẽ tạo DOM nào, quy tắc lồng phần tử có được tuân thủ không, và cấu trúc đó có nói đúng ý nghĩa cho người dùng không?** Một giao diện đẹp không thay thế được cấu trúc đúng; một tài liệu qua validator cũng chưa đủ để bảo đảm dùng được.

Ưu tiên phần tử HTML đúng nhiệm vụ ngay trong mã nguồn: tiêu đề thật, liên kết thật, nút thật, nhãn form rõ ràng, tiêu đề bảng và mô tả ảnh phù hợp. Đây là cơ sở để trình duyệt phân tích ổn định, công nghệ hỗ trợ diễn giải đúng và nội dung vẫn hữu ích khi CSS, JavaScript hoặc tài nguyên bên ngoài gặp sự cố.
