# dir, bdi, bdo và dữ liệu có chiều chữ hỗn hợp

Một trang học HTML bằng tiếng Việt thường trình bày văn bản **từ trái sang phải (left-to-right, LTR)**. Nhưng người dùng có thể gửi tên bằng tiếng Ả Rập hoặc tiếng Hebrew, trích dẫn một câu viết **từ phải sang trái (right-to-left, RTL)**, hay đặt mã đơn hàng và số điện thoại bên trong câu RTL. Các chuỗi này không thể luôn được hiển thị đúng chỉ bằng cách căn phải hoặc chuyển toàn bộ trang sang một hướng.

HTML cung cấp ba công cụ quan trọng cho tình huống **văn bản hai chiều (bidirectional text, thường viết là bidi)**:

- Thuộc tính toàn cục `dir` để khai báo **hướng cơ sở** của phần tử hoặc vùng nội dung.
- Phần tử `<bdi>` để **cô lập một đoạn văn bản có hướng có thể khác với nội dung xung quanh**, đặc biệt dữ liệu do người dùng cung cấp.
- Phần tử `<bdo>` để **chủ động ghi đè cách xử lý hướng chữ** trong những tình huống đặc biệt.

Điểm mấu chốt: **thứ tự ký tự trong dữ liệu không đồng nghĩa với thứ tự nhìn thấy trên màn hình**. Trình duyệt sử dụng thuật toán hai chiều Unicode để sắp xếp cách hiển thị những đoạn LTR, RTL, chữ số và dấu câu. `dir`, `bdi` và `bdo` giúp trình duyệt hiểu **ranh giới và ý định của tác giả**, không phải cơ chế dịch ngôn ngữ hay đảo chuỗi tùy ý.

Bài thuộc chương **Ngôn ngữ và quốc tế hóa** của module **WEB_HTML**. Mục tiêu của module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận qua cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Bài này tập trung vào **dữ liệu có chiều chữ hỗn hợp** và cách duy trì cấu trúc đúng ngay cả khi nội dung được nhập từ người dùng, ghép từ máy chủ hoặc hiển thị trong giao diện đa ngôn ngữ.

Sau bài học, bạn có thể:

1. Phân biệt hướng cơ sở của vùng văn bản, thứ tự ký tự trong dữ liệu và thứ tự hiển thị.
2. Sử dụng chính xác `dir="ltr"`, `dir="rtl"` và `dir="auto"`.
3. Dùng `<bdi>` cho tên, bình luận, tiêu đề và các giá trị không biết trước hướng, hạn chế việc dấu câu hoặc nội dung xung quanh bị tác động.
4. Nhận biết trường hợp hiếm khi cần `<bdo dir="rtl">` hoặc `<bdo dir="ltr">`, và vì sao nó không phải giải pháp chung cho văn bản RTL.
5. Kết hợp `lang` với `dir` đúng mục đích; phân biệt hướng chữ với căn lề CSS.
6. Thiết kế nhãn, danh sách, bảng và biểu mẫu chứa LTR/RTL lẫn nhau.
7. Kiểm thử bằng trình duyệt, DevTools, bàn phím và trình đọc màn hình với dữ liệu thử không nhạy cảm.
8. Giữ giao diện có thể đọc và thao tác khi font, JavaScript hoặc tài nguyên phụ trợ không tải được.

## 1. Ba khái niệm dễ nhầm: ký tự, hướng cơ sở và thứ tự hiển thị

Với chữ Latin như tiếng Việt hoặc tiếng Anh, ta thường đọc theo thứ tự LTR. Các hệ chữ như Ả Rập và Hebrew thường được đọc RTL. Nhưng một câu RTL vẫn có thể chứa **chữ số, ký hiệu tiền tệ, URL, mã đơn hàng hoặc tên sản phẩm viết bằng Latin**.

Ví dụ dữ liệu giả:

```text
Người nhận: ليلى (mã KH-204)
Mã đơn hàng: A-205 dành cho أحمد.
مرحبا، mã đơn ABC-17 đã được ghi nhận.
```

Trong ba dòng này, các ký tự có hướng khác nhau cùng xuất hiện. Dấu ngoặc, dấu hai chấm, dấu chấm câu và dấu gạch nối thường không có hướng mạnh như chữ cái; cách hiển thị của chúng có thể phụ thuộc các đoạn xung quanh.

Có ba điều cần phân biệt:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thứ tự logic (logical order)** | Dữ liệu thật được lưu theo thứ tự ký tự nào? | Chuỗi tên người dùng lưu trong cơ sở dữ liệu. |
| **Hướng cơ sở (base direction)** | Đoạn/vùng đang được bố trí theo ngữ cảnh LTR hay RTL? | `dir="rtl"` trên một đoạn trích tiếng Ả Rập. |
| **Thứ tự hiển thị (visual order)** | Trình duyệt đặt các cụm chữ và dấu câu ở vị trí nào trên dòng? | Kết quả của thuật toán Unicode bidi. |

Đừng sửa dữ liệu bằng cách đảo thứ tự các ký tự trong JavaScript chỉ để làm văn bản RTL “trông đúng”. Người dùng sao chép, tìm kiếm và gửi biểu mẫu cần dữ liệu ở **thứ tự logic chính xác**.

### 1.1. Thuật toán hai chiều Unicode làm gì?

**Unicode Bidirectional Algorithm (UBA)** giúp bộ hiển thị xử lý văn bản có những lớp ký tự khác hướng. Một số khái niệm thực dụng:

- **Ký tự có hướng mạnh:** chữ Latin thường LTR; chữ Ả Rập và Hebrew thường RTL.
- **Ký tự yếu:** chữ số có quy tắc bidi riêng; không đơn giản thuộc mọi ngữ cảnh LTR/RTL giống chữ cái.
- **Ký tự trung tính:** khoảng trắng và nhiều dấu câu được bố trí dựa trên ngữ cảnh xung quanh.
- **Ranh giới đoạn:** khi chuyển từ một trường dữ liệu sang một câu bao quanh, cần tránh để hướng của dữ liệu làm xáo trộn cấu trúc câu.

Trình duyệt áp dụng thuật toán khi hiển thị. HTML cho phép **chỉ dẫn hướng và tạo vùng cô lập** để kết quả ổn định, thay vì bắt tác giả tự sắp xếp từng glyph.

### 1.2. Ví dụ vì sao dấu câu đáng chú ý

Giả sử trang tiếng Việt viết:

```html
<p>Người gửi: أحمد (đã xác minh).</p>
```

Khi một giá trị RTL được ghép vào câu LTR, một số dấu câu và đoạn số gần đó có thể bị diễn giải theo ngữ cảnh bidi khác với điều tác giả muốn. Lỗi có thể chỉ xuất hiện với một số dữ liệu, vì tên Latin thường không làm lộ vấn đề.

Một hướng xử lý phù hợp sẽ là **cô lập giá trị tên**:

```html
<p>Người gửi: <bdi>أحمد</bdi> (đã xác minh).</p>
```

Khi kiểm thử, không chỉ nhìn tên; hãy quan sát **dấu hai chấm, dấu ngoặc, dấu chấm và phần văn bản sau tên**.

## 2. Thuộc tính dir: khai báo hướng cơ sở của một phần tử

`dir` là **thuộc tính toàn cục của HTML**. Những giá trị quan trọng:

| Giá trị | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `ltr` | Hướng cơ sở **trái sang phải**. | Nội dung tiếng Việt, tiếng Anh hoặc vùng dữ liệu LTR rõ ràng. |
| `rtl` | Hướng cơ sở **phải sang trái**. | Đoạn tiếng Ả Rập hoặc Hebrew có hướng RTL rõ ràng. |
| `auto` | Trình duyệt tự xác định hướng dựa vào nội dung theo quy tắc của HTML/Unicode. | Nội dung không biết trước sẽ là LTR hay RTL. |

Ví dụ đơn giản:

```html
<p dir="ltr">Hướng dẫn học HTML.</p>

<p dir="rtl" lang="ar">مرحبا بكم في درس HTML.</p>

<p dir="auto">שלום، đây là đoạn có hướng tự xác định.</p>
```

Giá trị `dir` được khai báo trên **phần tử** chứ không phải tên lớp CSS. Thuộc tính giúp trình duyệt diễn giải hướng của nội dung và nhiều đặc điểm giao diện liên quan.

### 2.1. dir là thuộc tính nhận giá trị, không phải Boolean

```html
<!-- Đúng. -->
<p dir="ltr">Tiếng Việt.</p>
<p dir="rtl">العربية.</p>
<p dir="auto">Nội dung động.</p>

<!-- Không nên dùng làm ý định xác định hướng. -->
<p dir="true">...</p>
<p dir="false">...</p>
<p dir>...</p>
```

Không viết `dir="false"` để có nghĩa “không phải RTL”. Nếu muốn LTR, dùng `dir="ltr"`. Nếu muốn kế thừa ngữ cảnh cha, thường **không cần khai báo dir** trên phần tử con.

### 2.2. Đặt hướng ở cấp tài liệu

Với một trang chủ yếu bằng tiếng Việt:

```html
<!doctype html>
<html lang="vi" dir="ltr">
<head>
  <meta charset="utf-8">
  <title>Bài học HTML</title>
</head>
<body>
  <main>
    <h1>Học cách định hướng nội dung</h1>
  </main>
</body>
</html>
```

Trang chủ yếu bằng tiếng Ả Rập:

```html
<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8">
  <title>درس HTML</title>
</head>
<body>
  <main>
    <h1>مرحبا بكم</h1>
  </main>
</body>
</html>
```

Khai báo hướng chính ở `<html>` là cách mô tả **hướng nền của toàn trang**. Sau đó các vùng có ngôn ngữ/hướng khác có thể ghi đè rõ bằng `dir` tại vùng đó.

### 2.3. dir được kế thừa theo ngữ cảnh

```html
<section dir="rtl" lang="ar">
  <h2>معلومات الدورة</h2>
  <p>هذا مثال لنص عربي.</p>

  <p dir="ltr" lang="vi">
    Ghi chú tiếng Việt đọc từ trái sang phải.
  </p>
</section>
```

Hai đoạn đầu trong section lấy ngữ cảnh RTL. Đoạn tiếng Việt có `dir="ltr"` thiết lập lại hướng cơ sở ở vùng riêng.

**Đừng thêm `dir="rtl"` cho mọi chữ Ả Rập nằm trong một trang LTR** nếu đó là một mảnh dữ liệu không biết trước hướng: khi mục tiêu là giữ mảnh dữ liệu **không ảnh hưởng nội dung bên cạnh**, hãy xem `<bdi>`.

## 3. dir="auto": suy ra hướng từ nội dung

`dir="auto"` hữu ích khi dữ liệu đến từ nhiều nguồn: tiêu đề bình luận, mô tả ngắn, tên nhóm hoặc đoạn văn không biết trước người dùng sẽ nhập ngôn ngữ gì.

```html
<article>
  <h2>Nhận xét của người học</h2>

  <p dir="auto">Học HTML rất hữu ích.</p>
  <p dir="auto">تعلم HTML مفيد.</p>
</article>
```

Trình duyệt xác định hướng dựa trên các quy tắc xét **ký tự có hướng mạnh đầu tiên phù hợp** trong nội dung, thay vì dựa trên việc người lập trình đoán dữ liệu đó viết bằng ngôn ngữ nào.

### 3.1. Những gì dir="auto" làm được

- Với nội dung bắt đầu bằng chữ Latin, hướng cơ sở thường được xác định là LTR.
- Với nội dung bắt đầu bằng chữ Ả Rập hoặc Hebrew, hướng cơ sở thường được xác định là RTL.
- Với nội dung bắt đầu bằng chữ số, dấu câu hoặc ký hiệu, cần xét tiếp những ký tự sau và quy tắc dự phòng khi không có ký tự mạnh thích hợp.
- Với input/textarea, trình duyệt có cơ chế xác định hướng từ **giá trị người dùng nhập** theo quy tắc áp dụng cho điều khiển đó.

Ví dụ:

```html
<p dir="auto">Tên sản phẩm: دفتر</p>
<p dir="auto">دفتر: ghi chú sản phẩm</p>
```

Dù hai chuỗi có thể nói về cùng một đối tượng, ký tự mạnh đầu tiên khác nhau khiến **hướng cơ sở được chọn có thể khác nhau**. Điều này không phải lỗi của `auto`: nó thực hiện đúng vai trò suy đoán từ nội dung, không đọc ý định nghiệp vụ của tác giả.

### 3.2. Giới hạn của hướng tự động

`dir="auto"` không trả lời những câu hỏi như:

- Người dùng muốn toàn bộ trang bố trí theo RTL hay chỉ riêng một đoạn?
- Một mã đơn hàng chỉ chứa số và dấu gạch nên mặc định theo hướng nào?
- Tên sản phẩm có chữ Latin ở đầu nhưng phần nội dung chính là tiếng Ả Rập có nên dùng RTL?
- Có cần cô lập giá trị khỏi dấu câu của câu cha không?

Với mã định danh hoặc dữ liệu có quy tắc rõ, tác giả có thể cần **chỉ định hướng LTR tường minh**. Với một đoạn dài có nguồn gốc không xác định, `dir="auto"` là điểm khởi đầu hợp lý nhưng vẫn cần thử với dữ liệu thực tế.

### 3.3. Không dùng dir="auto" như một công cụ dịch ngôn ngữ

`dir="auto"` **không dịch** chữ Ả Rập sang tiếng Việt, không đổi ngôn ngữ phát âm, không chuyển đổi ngày tháng hay đơn vị tiền tệ. Nó chỉ góp phần xác định hướng trình bày.

Khai báo ngôn ngữ dùng `lang`, còn trình bày số, ngày, tiền tệ theo locale có thể cần logic quốc tế hóa riêng. Ba công việc này **liên quan nhưng không thay thế nhau**.

## 4. bdi: cô lập một giá trị trong câu có chiều chữ khác

`<bdi>` là viết tắt của **bidirectional isolation**. Đây là phần tử dùng để **cô lập đoạn văn bản** khỏi thuật toán bidi của nội dung xung quanh, hạn chế ảnh hưởng qua lại của các ký tự có hướng khác nhau.

Đặc điểm quan trọng: **`<bdi>` không đặt `dir` thì mặc định xử lý hướng như `auto`**, thay vì kế thừa đơn giản hướng cơ sở của cha theo cách nhiều phần tử thông thường làm.

```html
<p>
  Bình luận của <bdi>ليلى</bdi>:
  Nội dung đã được ghi nhận.
</p>

<p>
  Bình luận của <bdi>Minh Anh</bdi>:
  Nội dung đã được ghi nhận.
</p>
```

Khi tên được lấy từ cơ sở dữ liệu hoặc người dùng, ứng dụng không cần biết trước chuỗi sẽ dùng chữ Latin, Ả Rập hay Hebrew để bao tên trong `<bdi>`.

### 4.1. Vì sao cần “cô lập” thay vì chỉ đổi hướng?

Xem một mẫu hiển thị:

```html
<p>
  Người gửi: <bdi>أحمد</bdi> (tài khoản đã xác minh).
</p>
```

Phần trước/sau tên thuộc câu tiếng Việt LTR; tên RTL được đặt trong một **đơn vị bidi riêng**. Khi thuật toán bố trí ký tự ở vùng cha, nội dung tên không gây tác động không mong muốn như một đoạn RTL “tràn” qua dấu ngoặc hoặc dấu câu của câu cha.

Cô lập đặc biệt quan trọng khi **dữ liệu chưa tin cậy về cấu trúc ngôn ngữ**: tên hiển thị, tên người gửi, tên tài liệu, mô tả ngắn và mã lấy từ nguồn ngoài.

### 4.2. bdi có thể đặt dir cụ thể

```html
<p>Mã tác giả: <bdi dir="ltr">USER-204</bdi>.</p>

<p>Tên người gửi: <bdi dir="rtl">ليلى</bdi>.</p>

<p>Tên chưa rõ hướng: <bdi>דנה</bdi>.</p>
```

- `<bdi>` không có `dir` cho phép hướng được xác định tự động.
- `<bdi dir="ltr">` cô lập nhưng áp hướng cơ sở LTR tường minh.
- `<bdi dir="rtl">` cô lập nhưng áp hướng cơ sở RTL tường minh.

Khi biết chắc giá trị là một **mã kỹ thuật dạng LTR**, `dir="ltr"` thường giúp chính sách hiển thị rõ hơn thay vì để tự suy đoán.

### 4.3. Một bảng tên người dùng

Không nên ép mọi giá trị tên chạy theo hướng của cả bảng. Ví dụ:

```html
<table>
  <caption>Danh sách người tham gia</caption>
  <thead>
    <tr>
      <th scope="col">Tên hiển thị</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><bdi>Mai</bdi></td>
      <td>Đã đăng ký</td>
    </tr>
    <tr>
      <td><bdi>ليلى</bdi></td>
      <td>Đang học</td>
    </tr>
    <tr>
      <td><bdi>דנה</bdi></td>
      <td>Hoàn thành</td>
    </tr>
  </tbody>
</table>
```

`<bdi>` bảo vệ **đoạn dữ liệu trong từng ô**. Nó không thay thế `<caption>`, `<th>` và `scope`: các thẻ này vẫn cần để diễn đạt quan hệ bảng.

### 4.4. bdi không tạo định dạng văn bản có sẵn

`<bdi>` không tự biến tên thành in đậm, in nghiêng, link hoặc label. Nó có mục đích ngữ nghĩa về bidi. Nếu tên là một liên kết đến hồ sơ, liên kết vẫn cần `<a href>` rõ nghĩa:

```html
<p>
  Hồ sơ của
  <a href="/ho-so/demo-01">
    <bdi>أحمد</bdi>
  </a>.
</p>
```

Đường dẫn chỉ là ví dụ; một liên kết cần href thật và tên có thể tiếp cận.

## 5. bdo: ghi đè hướng chữ có chủ đích

`<bdo>` là viết tắt của **bidirectional override**. Khác với `<bdi>`, phần tử này yêu cầu trình duyệt **ghi đè cách xử lý hướng đối với nội dung bên trong** theo `dir="ltr"` hoặc `dir="rtl"`.

```html
<p>
  Văn bản mẫu:
  <bdo dir="rtl">ABC DEF</bdo>
</p>
```

Đây là ví dụ để **quan sát hiện tượng override**, không phải cách hiển thị tiếng Ả Rập hoặc Hebrew thông thường.

### 5.1. bdo yêu cầu dir ltr hoặc rtl

```html
<!-- Dùng đúng ý nghĩa override. -->
<bdo dir="rtl">ABC</bdo>
<bdo dir="ltr">مرحبا</bdo>

<!-- Không phải cách dùng chuẩn cho việc cố ý override. -->
<bdo>ABC</bdo>
<bdo dir="auto">ABC</bdo>
```

Đối với `<bdo>`, tác giả phải chỉ định hướng ghi đè bằng `ltr` hoặc `rtl`. Không dùng `auto` nếu mục tiêu là override.

### 5.2. Override không phải cô lập

| Đặc điểm | `<bdi>` | `<bdo>` |
| --- | --- | --- |
| Ý định | Cô lập một đoạn để xử lý bidi độc lập với ngữ cảnh. | Buộc xử lý hướng của đoạn theo chỉ định. |
| Hướng mặc định | Tự suy ra nếu không ghi dir. | Cần chỉ định dir ltr/rtl. |
| Tình huống thường gặp | Tên người dùng, bình luận, nội dung nhập từ bên ngoài. | Ví dụ trình bày hiệu ứng hướng, trường hợp đặc biệt cần override. |
| Có nên dùng cho mọi văn bản RTL? | Hữu ích với **mảnh nội dung riêng** trong câu khác hướng. | **Không**; có thể tạo thứ tự nhìn khó hiểu. |
| Có thay nội dung ký tự lưu trữ? | Không. | Không; chỉ ảnh hưởng cách trình bày. |

**Không dùng `<bdo dir="rtl">` để “sửa” mọi câu tiếng Ả Rập.** Trong trường hợp một đoạn có hướng cơ sở RTL đúng, `dir="rtl"` thường là công cụ phù hợp hơn.

### 5.3. Override có thể gây hậu quả khi sao chép hoặc đọc

Nếu một chuỗi Latin bị hiển thị theo RTL do `bdo`, người nhìn có thể thấy trình tự khác với dữ liệu logic. Khi copy/paste, mã hóa, tìm kiếm hoặc đọc qua công nghệ hỗ trợ, cần kiểm tra **thứ tự logic gốc**. Dùng override tùy tiện cho tên người, số thẻ, ID hoặc tài liệu có thể khiến người dùng hiểu nhầm giá trị.

Để học, hãy thử một đoạn giả và so sánh trong DevTools. Trong ứng dụng thật, chỉ dùng override khi có yêu cầu thiết kế rõ ràng và đã kiểm thử hệ quả.

## 6. So sánh dir, bdi và bdo trên cùng một dữ liệu

Giả sử bạn xây dựng một trang tiếng Việt hiển thị nhiều tên người dùng khác hệ chữ.

```html
<main dir="ltr">
  <h1>Danh sách bình luận</h1>

  <p>
    Tác giả:
    <bdi>ليلى</bdi>
    – Nội dung đã được duyệt.
  </p>

  <p dir="rtl" lang="ar">
    مرحبا بكم في الصفحة.
  </p>

  <p>
    Minh họa ghi đè hướng:
    <bdo dir="rtl">ABC DEF</bdo>
  </p>
</main>
```

Vai trò từng thành phần:

- `dir="ltr"` trên `<main>` mô tả hướng cơ sở của vùng tiếng Việt.
- `<bdi>ليلى</bdi>` đặt **tên động** trong một đơn vị bidi cô lập.
- `dir="rtl"` trên một `<p>` mô tả **toàn đoạn** tiếng Ả Rập.
- `<bdo dir="rtl">` phục vụ **thử nghiệm override**; không dùng thay cho bdi để hiển thị tên.

### 6.1. Cây quyết định nhanh

```text
Bạn đang hiển thị văn bản hai chiều?
             |
             +-- Hướng cơ sở của CẢ vùng đã rõ?
             |      |
             |      +-- Có -> đặt dir="ltr" hoặc dir="rtl"
             |      |
             |      +-- Không -> cân nhắc dir="auto"
             |
             +-- Một GIÁ TRỊ ĐỘNG được ghép giữa câu khác hướng?
             |      |
             |      +-- Có -> dùng <bdi>giá trị</bdi>
             |                 (thêm dir nếu hướng đã biết)
             |
             +-- Muốn CỐ Ý ghi đè thứ tự hiển thị của nội dung?
                    |
                    +-- Có -> cân nhắc <bdo dir="ltr|rtl">
                               và kiểm thử kỹ.
```

Đây là sơ đồ lựa chọn **theo mục tiêu**. Một thành phần có thể vừa cần hướng cơ sở đúng cho cả vùng, vừa dùng bdi cho những giá trị động nằm bên trong.

### 6.2. Tại sao không đổi mọi span thành bdi?

`<bdi>` hữu ích với **đoạn dữ liệu cần cô lập**. Nếu áp dụng tùy tiện cho mọi từ và dấu câu trong một câu, bạn có thể cắt đứt ngữ cảnh bidi mà thuật toán vốn cần để hiển thị tự nhiên. Hãy cô lập **đơn vị dữ liệu độc lập**, như một tên đầy đủ, mã sản phẩm, tiêu đề do người dùng cung cấp, chứ không phải từng chữ cái.

## 7. Dấu câu, số, ngoặc và mã định danh trong văn bản hai chiều

Các lỗi bidi khó phát hiện thường liên quan tới **dấu câu và số** hơn là những chữ cái lớn dễ nhìn.

### 7.1. Tên người dùng đứng cạnh dấu hai chấm

```html
<p>
  Bình luận từ <bdi>أحمد</bdi>:
  Đã hoàn thành bài tập.
</p>
```

Dấu hai chấm thuộc **câu bao quanh**, không nhất thiết là một phần của tên. `<bdi>` giúp định ranh giới tên để dấu câu bên cạnh không bị lẫn vào việc sắp xếp nội dung của tên.

### 7.2. Dấu ngoặc trong câu LTR chứa tên RTL

```html
<p>
  Người nhận (<bdi>דנה</bdi>) đã xác nhận.
</p>
```

Khi thử, dùng cả ký tự ngoặc mở, ngoặc đóng và phần câu phía sau. Đừng chỉ nhìn chuỗi tên rồi tuyên bố đúng.

### 7.3. Mã sản phẩm thường cần giữ hướng LTR

```html
<p dir="rtl" lang="ar">
  رقم الطلب:
  <bdi dir="ltr">ORD-204-A</bdi>
</p>
```

Một mã như `ORD-204-A` có cấu trúc cố định LTR, nên cô lập và chỉ định `dir="ltr"` giúp người dùng đọc các phần của mã theo quy ước thiết kế.

Điều này **không có nghĩa mọi số đều bắt buộc LTR** hoặc mọi chữ Latin cần một bdi riêng. Hãy xét **ý nghĩa nghiệp vụ của từng giá trị**.

### 7.4. URL, email, điện thoại và tên tệp

Các dữ liệu kỹ thuật có thể chứa chữ Latin, số, dấu chấm, dấu gạch chéo hoặc ký hiệu `@`. Khi đặt chúng vào ngữ cảnh RTL, dấu câu dễ bị bố trí khó đọc.

Ví dụ:

```html
<p dir="rtl" lang="ar">
  البريد الإلكتروني:
  <bdi dir="ltr">learner@example.test</bdi>
</p>

<p dir="rtl" lang="ar">
  رقم التذكرة:
  <bdi dir="ltr">TK-0085/B</bdi>
</p>
```

Nếu dữ liệu là **đường dẫn hoặc địa chỉ thực sự**, khi cần cho người dùng kích hoạt thì nên dùng **liên kết có href đúng**, không chỉ một đoạn chữ trông giống URL.

### 7.5. Không gộp nhiều dữ liệu riêng thành một bdi không rõ ranh giới

Nếu một giao diện có ba giá trị động độc lập:

```html
<p>
  Tác giả: <bdi>ليلى</bdi>;
  mã: <bdi dir="ltr">A-204</bdi>;
  trạng thái: <bdi>Đã duyệt</bdi>.
</p>
```

Bọc từng **giá trị độc lập** thay vì dùng một bdi cho cả câu tiếng Việt, vì các dấu chấm phẩy và nhãn đang thuộc câu cha.

## 8. Nội dung do người dùng nhập và hiển thị từ máy chủ

Hầu hết ứng dụng không biết trước tên hoặc nội dung người dùng sẽ nhập. Vì vậy, bài học quan trọng nhất không phải “luôn chọn RTL”, mà là **phân biệt vùng do tác giả kiểm soát với dữ liệu đến từ bên ngoài**.

### 8.1. Ví dụ khung bình luận

```html
<article>
  <h2>Bình luận mới</h2>

  <p>
    Người gửi: <bdi>ليلى</bdi>
  </p>

  <blockquote dir="auto">
    تعلم HTML يساعد على بناء صفحات واضحة.
  </blockquote>
</article>
```

Trong ví dụ này:

- Tên người gửi là **một mảnh dữ liệu độc lập** trong câu tiếng Việt, nên dùng `<bdi>`.
- Nội dung bình luận là **một khối văn bản riêng**, nên `dir="auto"` phù hợp khi không biết ngôn ngữ/hướng trước.
- Phần tử `<blockquote>` vẫn giữ ngữ nghĩa trích dẫn; `dir` chỉ góp phần xử lý hướng.

### 8.2. Hiển thị dữ liệu động an toàn bằng textContent

Không nên nối dữ liệu người dùng trực tiếp thành chuỗi HTML rồi dùng `innerHTML` vì có nguy cơ injection/XSS. Có thể tạo phần tử bdi và gán `textContent`:

```html
<p>
  Người gửi: <bdi id="sender-name"></bdi>
</p>
```

```javascript
const senderName = document.getElementById("sender-name");

// Giá trị giả định, không phải thông tin người thật.
const suppliedName = "ليلى";

if (senderName) {
  senderName.textContent = suppliedName;
}
```

`textContent` hiển thị chuỗi như văn bản, không tự diễn giải dấu `<` hay `>` trong giá trị thành thẻ HTML. `<bdi>` đảm nhiệm **ranh giới bidi**. Hai giải pháp xử lý **hai vấn đề khác nhau**: hiển thị nội dung không tin cậy an toàn hơn và ổn định hướng trình bày.

### 8.3. Không làm sạch dữ liệu bằng cách đảo chuỗi

Những thao tác như:

```javascript
// KHÔNG dùng để “sửa” tiếng Ả Rập hoặc Hebrew:
// const visuallyReversed = suppliedName.split("").reverse().join("");
```

có thể làm mất thứ tự logic, phá vỡ những chuỗi kết hợp (combining marks) hoặc cụm ký tự Unicode, và tạo ra giá trị không thể tìm kiếm/so sánh chính xác. Trình duyệt đã có thuật toán bidi; tác giả nên cung cấp **hướng và ranh giới hợp lý**, không tự đảo text bằng thuật toán chuỗi đơn giản.

## 9. Biểu mẫu: hướng của trường nhập không nhất thiết giống trang

Một trang tiếng Việt LTR có thể nhận câu bình luận bằng tiếng Ả Rập. Khi người dùng nhập, **hướng trường** nên phù hợp với nội dung để vị trí con trỏ, dấu câu và căn lề trở nên dễ hiểu.

```html
<form action="/phan-hoi" method="post">
  <label for="feedback">Nội dung phản hồi</label>
  <textarea
    id="feedback"
    name="feedback"
    rows="4"
    dir="auto"
    required></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

`dir="auto"` cho phép trình duyệt xác định hướng của trường từ dữ liệu nhập theo quy tắc tương ứng. Tuy nhiên, **hành vi hiển thị có thể khác giữa các môi trường và loại điều khiển**, nên cần kiểm tra với trình duyệt và thiết bị mục tiêu.

### 9.1. Text input cho tên người dùng

```html
<label for="display-name">Tên hiển thị</label>
<input
  id="display-name"
  name="display_name"
  type="text"
  dir="auto"
  autocomplete="nickname">
```

Người dùng có thể nhập “Mai” hoặc “ليلى” mà không phải đổi ngôn ngữ toàn trang. Khi sau đó **hiển thị tên trong một câu**, hãy dùng `<bdi>` tại nơi hiển thị.

### 9.2. dirname: gửi kèm hướng của trường

Đôi khi máy chủ cần biết hướng mà trình duyệt xác định khi người dùng nhập. HTML hỗ trợ thuộc tính `dirname` trên những điều khiển nhập phù hợp để gửi thêm một cặp tên–giá trị biểu thị hướng.

```html
<form action="/luu-binh-luan" method="post">
  <label for="comment">Bình luận</label>
  <textarea
    id="comment"
    name="comment"
    dirname="comment.dir"
    dir="auto"
    rows="4"></textarea>

  <button type="submit">Gửi bình luận</button>
</form>
```

Khi gửi biểu mẫu theo cơ chế HTML thông thường, server có thể nhận dữ liệu như:

```text
comment     = [nội dung người dùng nhập]
comment.dir = rtl
```

hoặc:

```text
comment     = [nội dung người dùng nhập]
comment.dir = ltr
```

**`dirname` không thay thế `name`.** `name="comment"` là khóa giá trị văn bản; `dirname="comment.dir"` là khóa bổ sung cho hướng. Máy chủ không nên xem một giá trị `rtl` do client gửi là bằng chứng an toàn hoặc dữ liệu không thể giả mạo; cần kiểm tra và áp chính sách phù hợp khi lưu/trả nội dung.

### 9.3. Mã kỹ thuật trong form có thể có hướng cố định

```html
<label for="order-code">Mã đơn hàng</label>
<input
  id="order-code"
  name="order_code"
  type="text"
  dir="ltr"
  inputmode="text"
  autocomplete="off">
```

Nếu mã nghiệp vụ luôn tuân theo quy ước LTR, có thể đặt `dir="ltr"` trên input ngay cả trong trang RTL. Nhưng `dir` **không xác minh cấu trúc mã**; máy chủ vẫn phải kiểm tra định dạng, quyền và sự tồn tại của mã.

### 9.4. Hướng không thay cho label, autocomplete hay required

- `<label>` giúp người dùng biết trường cần điền gì.
- `name` quyết định khóa gửi dữ liệu.
- `required` hoặc `pattern` áp những ràng buộc HTML phù hợp.
- `autocomplete` mô tả loại thông tin để hỗ trợ autofill.
- `dir` mô tả **hướng cơ sở**.

Không dùng `dir="rtl"` để “sửa” một ô nhập thiếu label hoặc email sai định dạng.

## 10. lang và dir: ngôn ngữ khác với hướng chữ

`lang` và `dir` thường đi cùng nhau nhưng không thay thế nhau.

| Thuộc tính | Mục đích | Ví dụ |
| --- | --- | --- |
| `lang` | Khai báo **ngôn ngữ nội dung**. | `lang="vi"`, `lang="ar"`, `lang="he"`. |
| `dir` | Khai báo/suy ra **hướng cơ sở**. | `dir="ltr"`, `dir="rtl"`, `dir="auto"`. |

Ví dụ:

```html
<p lang="vi" dir="ltr">
  Đây là ghi chú tiếng Việt.
</p>

<p lang="ar" dir="rtl">
  هذا نص باللغة العربية.
</p>

<p lang="he" dir="rtl">
  שלום וברוכים הבאים.
</p>
```

Ngôn ngữ có thể ảnh hưởng đến **phát âm của trình đọc màn hình**, kiểm tra chính tả hoặc xử lý ngôn ngữ; còn hướng cơ sở ảnh hưởng việc bố trí văn bản, dấu câu và các quy tắc trình bày liên quan.

### 10.1. Trích dẫn ngôn ngữ khác ngay trong đoạn tiếng Việt

```html
<p>
  Cụm từ
  <span lang="ar" dir="rtl">مرحبا بكم</span>
  là một lời chào trong tiếng Ả Rập.
</p>
```

Ở đây `span` mô tả một **cụm cố định** trong câu. Nếu nội dung là **tên người dùng không biết hướng** và đặt giữa câu, dùng `<bdi>` thường truyền đạt ý định cô lập rõ hơn:

```html
<p>
  Tên tác giả:
  <bdi>ليلى</bdi>.
</p>
```

Nếu biết ngôn ngữ của giá trị, có thể bổ sung `lang` trên phần tử phù hợp. Nhưng **không tự suy luận ngôn ngữ chỉ từ kiểu chữ**: một chuỗi chữ Latin có thể thuộc nhiều ngôn ngữ khác nhau.

### 10.2. Không tự đặt lang theo việc nhập bàn phím

Người dùng gõ một tên Ả Rập trong một form tiếng Việt không có nghĩa toàn trang đã chuyển sang tiếng Ả Rập. Chỉ đổi `lang` cho phần nội dung thực sự biết ngôn ngữ; nếu chưa biết, đừng bịa một mã ngôn ngữ.

## 11. CSS text-align, direction và bố cục không đồng nghĩa nhau

Một lỗi phổ biến: tác giả muốn hiển thị tiếng Ả Rập và chỉ thêm `text-align: right`. Điều đó **căn phải vùng chữ**, nhưng không tự cung cấp toàn bộ ý nghĩa về hướng cơ sở và quy tắc Unicode bidi.

```html
<!-- Chưa đủ để diễn đạt hướng RTL. -->
<p style="text-align: right" lang="ar">مرحبا بكم.</p>

<!-- Khai báo hướng đúng. -->
<p dir="rtl" lang="ar">مرحبا بكم.</p>
```

### 11.1. text-align chỉ là căn lề

| Công cụ | Vai trò chính |
| --- | --- |
| `dir="rtl"` | Chọn hướng cơ sở/khía cạnh ngữ nghĩa bidi của vùng. |
| `text-align: right` | Căn nội dung về mép phải của hộp theo CSS. |
| `text-align: start` | Căn theo mép bắt đầu của hướng văn bản hiện hành. |
| `direction: rtl` trong CSS | Có thể ảnh hưởng hướng trình bày trong CSS, nhưng không phải cách thay thế tốt cho ngữ nghĩa HTML `dir`. |
| `writing-mode` | Điều khiển hướng tiến của dòng/chữ theo mô hình bố cục dọc hoặc ngang, không đồng nghĩa với chọn LTR/RTL cho thuật toán bidi. |

**Ưu tiên `dir` trong markup** khi mô tả hướng nội dung. CSS dùng để trình bày theo ngữ cảnh đã khai báo.

### 11.2. CSS logical properties phù hợp với trang đa hướng

Một thành phần nên dùng mép **inline-start/inline-end** thay vì buộc mọi giao diện có lề trái/phải cố định.

```html
<style>
  .note {
    border-inline-start: 4px solid #666;
    padding-inline-start: 1rem;
    margin-block: 1rem;
    text-align: start;
  }
</style>

<p class="note" dir="ltr">
  Ghi chú đọc từ trái sang phải.
</p>

<p class="note" dir="rtl" lang="ar">
  ملاحظة تُقرأ من اليمين إلى اليسار.
</p>
```

`border-inline-start` và `padding-inline-start` bám theo hướng inline của phần tử. Trong bối cảnh LTR, mép bắt đầu thường ở bên trái; trong RTL, mép bắt đầu thường ở bên phải.

Điều này giúp component dùng lại được ở nhiều ngữ cảnh mà không phải viết hai bộ CSS đối xứng cho mọi trường hợp.

### 11.3. dir không tự “lật” tất cả icon và hình ảnh

Khi giao diện chuyển sang RTL, một số biểu tượng hướng điều hướng có thể cần cách xử lý riêng. Nhưng **không phải mọi icon đều nên phản chiếu**: logo, biểu đồ, biểu tượng mang ý nghĩa cố định, hình ảnh chứa văn bản hoặc ký hiệu có thể cần giữ nguyên.

Đừng chỉ thêm `transform: scaleX(-1)` lên cả trang. Hướng chữ, hướng bố cục và ý nghĩa hình ảnh cần được đánh giá riêng.

## 12. Khả năng tiếp cận và trình đọc màn hình

Một trang có hướng bidi đúng vẫn có thể khó sử dụng nếu thiếu heading, label hoặc thứ tự đọc. Ngược lại, một trang có đủ landmarks và headings vẫn có thể gây nhầm lẫn nếu tên người dùng, dấu câu hoặc mã dữ liệu bị hiển thị sai hướng.

### 12.1. Kiểm tra cấu trúc HTML trước

Ví dụ:

```html
<section aria-labelledby="senders-title">
  <h2 id="senders-title">Người gửi</h2>

  <ul>
    <li><bdi>Mai</bdi> – đã phản hồi.</li>
    <li><bdi>ليلى</bdi> – đã phản hồi.</li>
    <li><bdi>דנה</bdi> – đang chờ.</li>
  </ul>
</section>
```

- `<h2>` mô tả mục cho điều hướng tiêu đề.
- `<ul><li>` mô tả danh sách thật.
- `<bdi>` giải quyết đoạn dữ liệu có hướng khác biệt.
- `aria-labelledby` có thể giúp đặt tên cho section khi nó được công bố như region theo điều kiện phù hợp.

`<bdi>` không tự thêm ý nghĩa rằng một tên là “người gửi”; **nhãn và cấu trúc câu** vẫn cần rõ ràng.

### 12.2. Kiểm tra cách đọc và cách nhìn

Một chuỗi bidi có thể:

- Hiển thị dấu câu sai vị trí khi nhìn bằng mắt nhưng khi dùng screen reader đọc tuần tự vẫn nghe được nội dung gần đúng.
- Hiển thị đúng bằng mắt nhưng trình đọc màn hình phát âm ngôn ngữ không phù hợp vì thiếu `lang` hoặc không có giọng tương ứng.
- Có thứ tự đọc/Tab không hợp lý do **bố cục CSS thay đổi vị trí thị giác** mà DOM vẫn giữ thứ tự khác.
- Dễ nhầm ở trường nhập khi con trỏ/căn lề đổi theo nội dung.

Do đó, kiểm thử cần cả **quan sát trực quan**, **trình đọc màn hình**, **bàn phím**, và thử **copy/paste** dữ liệu kỹ thuật.

### 12.3. Không yêu cầu screen reader đọc theo một giọng cố định

Cách phát âm của một từ có `lang="ar"` phụ thuộc giọng đọc và cấu hình. Việc phần mềm không có voice tiếng Ả Rập **không nhất thiết chứng minh HTML thiếu ngôn ngữ**. Ghi rõ môi trường và đánh giá liệu markup đã diễn đạt đúng ngôn ngữ/hướng hay chưa.

### 12.4. Unicode hỗ trợ nhưng font vẫn có thể thiếu

Nếu font ưu tiên không chứa glyph Hebrew/Ả Rập, trình duyệt có thể dùng **font dự phòng**, hoặc một môi trường không đủ font có thể xuất hiện ô vuông/tofu. `dir` không cài font và không đảm bảo mọi glyph được hiển thị.

Để có khả năng sử dụng khi tải chậm, **đừng ẩn toàn bộ nội dung chỉ để đợi web font**. Ưu tiên hệ font có khả năng fallback phù hợp; thử khi chặn tệp font tải từ mạng.

## 13. Unicode bidi control và dữ liệu không đáng tin cậy

Ngoài HTML markup, Unicode còn có các ký tự điều khiển hướng và cơ chế isolate/embedding/override dạng ký tự vô hình. Chúng có thể tồn tại trong chuỗi người dùng cung cấp, chẳng hạn tên file hoặc tên tài khoản.

### 13.1. Vì sao điều này cần quan tâm?

Một chuỗi nhìn thấy theo thứ tự có vẻ vô hại nhưng chứa ký tự điều khiển bidi có thể được trình bày khác với thứ tự logic. Trong giao diện hiển thị đường dẫn, tên tệp, phần mở rộng hoặc mã định danh, điều đó có thể làm người dùng **hiểu nhầm thứ tự ký tự**.

Đối với dữ liệu nhạy cảm về nhận diện hoặc an toàn, hệ thống nên:

- Hiển thị **giá trị theo thứ tự logic** trong quá trình kiểm tra/chẩn đoán.
- Cân nhắc nhận diện ký tự điều khiển bidi khi phù hợp với mô hình rủi ro.
- Không cho phép một tên hiển thị lừa người dùng hiểu sai đuôi tệp hoặc loại tài nguyên.
- Gắn các giá trị động trong vùng **cô lập bidi** và hạn chế các hiệu ứng trình bày bất ngờ.
- Xem xét chính sách chuẩn hóa/giới hạn dữ liệu theo nghiệp vụ thay vì tin vào hình thức nhìn thấy.

### 13.2. Không xóa bừa mọi ký tự Unicode khác Latin

Không được giải quyết rủi ro bằng cách **chỉ chấp nhận ASCII** cho mọi tên người hoặc xóa toàn bộ dấu/tiếng Ả Rập/Hebrew. Điều đó gây hỏng tên hợp lệ và loại trừ người dùng đa ngôn ngữ.

Cũng đừng tự ý xóa mọi ký tự điều khiển bidi mà không xem xét nhu cầu ngôn ngữ: có trường hợp dữ liệu văn bản thuần cần chúng để hiển thị hợp lệ. Chính sách xử lý phải dựa vào **loại trường, độ tin cậy nguồn và nguy cơ thực tế**.

### 13.3. bdi không thay thế HTML escaping hoặc kiểm tra phía máy chủ

`<bdi>` giúp trình bày bidi; nó **không vệ sinh HTML** hoặc xác thực dữ liệu. Nếu hệ thống chèn chuỗi người dùng qua `innerHTML` không kiểm soát, nguy cơ XSS vẫn tồn tại. Dùng `textContent` hoặc mã hóa đầu ra phù hợp; máy chủ vẫn phải kiểm tra các ràng buộc dữ liệu/ủy quyền khi cần.

Các thuộc tính `dir`, `lang` hay `bdi` không phải cơ chế bảo mật hoặc đảm bảo bí mật.

## 14. Trang HTML đầy đủ: danh sách người học đa ngôn ngữ

Ví dụ dưới đây là một trang học **không cần JavaScript**. Nội dung chính bằng tiếng Việt, có tên người dùng giả bằng Latin/Ả Rập/Hebrew, một đoạn hướng RTL, mã kỹ thuật LTR và biểu mẫu nhận lời nhắn với hướng tự động.

```html
<!doctype html>
<html lang="vi" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta
    name="description"
    content="Ví dụ HTML về hướng chữ hỗn hợp và quốc tế hóa.">
  <title>Văn bản hai chiều – Học HTML</title>

  <style>
    body {
      max-width: 50rem;
      margin-inline: auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.6;
    }
    .notice {
      border-inline-start: 4px solid #666;
      padding-inline-start: 1rem;
      margin-block: 1rem;
      text-align: start;
    }
    label {
      display: block;
      margin-block-start: 1rem;
    }
    textarea, input, button {
      font: inherit;
      max-width: 100%;
    }
    textarea, input {
      box-sizing: border-box;
      width: 100%;
      padding: 0.6rem;
    }
    button {
      margin-block-start: 1rem;
      padding: 0.6rem 1rem;
    }
    a:focus-visible, input:focus-visible,
    textarea:focus-visible, button:focus-visible {
      outline: 3px solid #155aa0;
      outline-offset: 3px;
    }
  </style>
</head>

<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Học HTML với văn bản hai chiều</h1>

    <section aria-labelledby="participants-title">
      <h2 id="participants-title">Danh sách người học</h2>
      <p>
        Những tên dưới đây là dữ liệu minh họa,
        được cô lập để không làm sai hướng câu tiếng Việt.
      </p>

      <ul>
        <li>Người học <bdi>Mai</bdi>: đã bắt đầu.</li>
        <li>Người học <bdi>ليلى</bdi>: đang đọc bài.</li>
        <li>Người học <bdi>דנה</bdi>: đã hoàn thành.</li>
      </ul>
    </section>

    <section aria-labelledby="messages-title">
      <h2 id="messages-title">Thông báo đa ngôn ngữ</h2>

      <p class="notice" dir="ltr">
        Mã đơn hàng:
        <bdi dir="ltr">HTML-204/B</bdi>.
      </p>

      <p class="notice" dir="rtl" lang="ar">
        مرحبا بكم في درس HTML.
        رقم الطلب:
        <bdi dir="ltr">HTML-204/B</bdi>.
      </p>

      <p>
        Người gửi: <bdi>ليلى</bdi>
        (đã được ghi nhận).
      </p>
    </section>

    <section aria-labelledby="feedback-title">
      <h2 id="feedback-title">Gửi phản hồi</h2>
      <p>
        Bạn có thể nhập lời nhắn bằng tiếng Việt
        hoặc ngôn ngữ có hướng RTL.
      </p>

      <form action="/phan-hoi" method="post">
        <label for="display-name">Tên hiển thị</label>
        <input
          id="display-name"
          name="display_name"
          type="text"
          dir="auto"
          autocomplete="nickname"
          required>

        <label for="message">Nội dung lời nhắn</label>
        <textarea
          id="message"
          name="message"
          dirname="message.dir"
          dir="auto"
          rows="5"
          required></textarea>

        <button type="submit">Gửi lời nhắn</button>
      </form>
    </section>
  </main>

  <footer>
    <p>Ví dụ thực hành quốc tế hóa HTML.</p>
  </footer>
</body>
</html>
```

### 14.1. Phân tích ví dụ

1. `<html lang="vi" dir="ltr">` khai báo ngôn ngữ và hướng chính của trang.
2. Những tên trong danh sách được bọc `<bdi>` vì mỗi tên là một **giá trị độc lập** có thể có hướng khác câu cha.
3. Đoạn tiếng Ả Rập dùng `lang="ar" dir="rtl"` để mô tả cả ngôn ngữ lẫn hướng cơ sở.
4. Mã `HTML-204/B` dùng `<bdi dir="ltr">` để tránh dấu gạch và chữ Latin bị đặt sai ngữ cảnh trong câu RTL.
5. CSS dùng `border-inline-start`, `padding-inline-start` và `text-align: start` để phong cách trình bày thích ứng với hai hướng.
6. `<textarea dir="auto" dirname="message.dir">` cho phép xác định hướng lời nhắn và gửi kèm thông tin hướng.
7. `<label>` và `<button>` là phần tử native, giúp biểu mẫu có tên điều khiển rõ ràng và dùng được bằng bàn phím.
8. Không có JavaScript, nên trang vẫn **hiển thị nội dung và có thể gửi form HTML** khi server hỗ trợ `/phan-hoi`.
9. `charset="utf-8"` giúp trình duyệt diễn giải đúng nhiều hệ chữ trong tài liệu; cần lưu file và phục vụ trang bằng mã hóa phù hợp.
10. URL trong ví dụ là **đường dẫn minh họa**. Máy chủ thực phải triển khai endpoint, kiểm tra dữ liệu và trả thông báo rõ khi gửi thất bại.

### 14.2. Nếu CSS không tải

Văn bản, tiêu đề, danh sách và biểu mẫu vẫn tồn tại như HTML. Các thuộc tính `dir`, phần tử `bdi` và ngữ nghĩa heading/form vẫn có giá trị mà không phụ thuộc vào các lớp CSS trang trí.

### 14.3. Nếu font không tải

Trình duyệt có thể dùng font hệ thống cho những glyph có sẵn. Chất lượng hiển thị có thể khác nhau giữa các thiết bị; cần kiểm tra cả khi web font bị chặn. Không dùng ảnh chụp văn bản RTL để thay thế chỉ vì font trên máy phát triển hiển thị khác: làm như vậy có thể khiến nội dung khó phóng to, sao chép và đọc bằng công nghệ hỗ trợ.

### 14.4. Nếu mạng chậm hoặc endpoint lỗi

Người dùng vẫn đọc được nội dung và điền form từ HTML. Khi bấm gửi, thành công phụ thuộc vào kết nối và server; **không được báo “đã lưu” chỉ vì người dùng bấm nút**. Server phải xử lý cả nội dung/hướng được gửi và trả thông báo lỗi phù hợp nếu không lưu được.

## 15. Kiểm thử dữ liệu hỗn hợp bằng trình duyệt và DevTools

Đừng chỉ thử một câu tiếng Ả Rập rồi kết luận quốc tế hóa hoàn tất. Hãy kiểm tra **cả cấu trúc câu, dấu câu trung tính, số, input, aria/focus và dữ liệu được lưu**.

### 15.1. Bộ dữ liệu thử tối thiểu

| Ca | Dữ liệu giả | Bối cảnh | Kỳ vọng cần xác minh |
| --- | --- | --- | --- |
| A | `Mai` | Tên trong câu tiếng Việt LTR | Tên và dấu câu xung quanh vẫn rõ ràng. |
| B | `ليلى` | Tên trong câu tiếng Việt LTR | `bdi` cô lập tên RTL, không làm sai dấu câu của câu. |
| C | `דנה` | Tên Hebrew trong danh sách LTR | Dấu ngoặc, dấu hai chấm, nhãn quanh tên được hiển thị phù hợp. |
| D | `HTML-204/B` | Mã trong câu Ả Rập RTL | Mã được nhận biết như đơn vị LTR với gạch nối và gạch chéo đúng ngữ cảnh. |
| E | `learner@example.test` | Email bên trong câu RTL | Ký tự `@`, dấu chấm và các phần của email được đọc/chép đúng thứ tự logic. |
| F | `مرحبا بكم` | Đoạn `dir="rtl"` | Hướng cơ sở RTL và thứ tự câu được hiển thị đúng. |
| G | `Học HTML` | Đoạn `dir="auto"` | Trình duyệt suy ra hướng LTR theo nội dung. |
| H | `تعلم HTML` | Đoạn `dir="auto"` | Trình duyệt suy ra hướng RTL từ ký tự mạnh phù hợp. |
| I | `204-09` | Chuỗi chỉ có số và dấu | Thử hướng tường minh; không dựa hoàn toàn vào suy đoán khi không có ký tự mạnh. |
| J | `ABC DEF` | `<bdo dir="rtl">` | Quan sát hiệu ứng override và giải thích vì sao không dùng trong dữ liệu thường. |

### 15.2. Các bước trong DevTools

1. Mở trang, chọn phần tử trong Elements và xem `dir` có giá trị đúng không.
2. Kiểm tra thuộc tính ở phần tử cha và con; xác định **ranh giới kế thừa**.
3. Với vùng `dir="auto"`, đổi dữ liệu từ LTR sang RTL trong mẫu thử; quan sát hướng cơ sở và dấu câu.
4. Với bdi, thử cả tên Latin và tên RTL trong cùng vị trí câu; xác nhận dấu hai chấm, ngoặc và dấu chấm ở ngoài bdi không bị đặt bất ngờ.
5. Với bdo, xem cách hiển thị thay đổi nhưng dữ liệu `textContent` vẫn ở thứ tự logic ban đầu.
6. Kiểm tra CSS computed như `direction` và `text-align` để phân biệt hướng với căn lề.
7. Thử `dir="auto"` trong input và textarea với dữ liệu có ký tự mạnh đầu tiên khác nhau.
8. Nếu form có `dirname`, xem request thử nghiệm có khóa hướng gửi kèm không; chỉ dùng dữ liệu giả.
9. Thử tắt CSS/JavaScript và chặn web font; kiểm tra nội dung có thể đọc được.
10. Thử dùng bàn phím và trình đọc màn hình; kiểm tra tên trường, hướng phát âm khi có `lang` và thứ tự đọc.
11. Thử sao chép một mã kỹ thuật và dán vào ô plain text; đối chiếu **thứ tự ký tự logic** với dữ liệu gốc.
12. Kiểm tra trên những browser/thiết bị mà sản phẩm thực sự hỗ trợ, nhất là khi có input, keyboard ảo hoặc tính năng xử lý RTL khác biệt.

### 15.3. Một đoạn JavaScript chẩn đoán không đọc dữ liệu nhạy cảm

```javascript
const fields = document.querySelectorAll(
  "input[dir], textarea[dir], [data-bidi-test]"
);

for (const field of fields) {
  console.log({
    element: field.tagName.toLowerCase(),
    declaredDirection: field.getAttribute("dir"),
    computedDirection: getComputedStyle(field).direction
  });
}
```

Mã này đọc **cấu hình hướng**, không log `field.value`, tên người hay nội dung bình luận. Trong môi trường thử nghiệm chuyên biệt có thể dùng dữ liệu giả để so sánh, nhưng không đưa thông tin cá nhân vào log phân tích sản phẩm.

`getComputedStyle(...).direction` phản ánh hướng ở tầng CSS tại thời điểm đọc; nó hữu ích để chẩn đoán nhưng **không tự chứng minh toàn bộ chuỗi bidi đã hiển thị đúng**.

## 16. Sự cố thường gặp và cách sửa

| Triệu chứng/sai lầm | Vì sao xảy ra hoặc chưa đúng | Cách xử lý |
| --- | --- | --- |
| Căn phải một đoạn tiếng Ả Rập bằng CSS nhưng không khai báo hướng | Căn lề không định nghĩa đầy đủ hướng cơ sở. | Dùng `dir="rtl"` cho đoạn, `lang` nếu biết ngôn ngữ. |
| Dùng `dir="rtl"` trên toàn trang tiếng Việt chỉ vì có một tên RTL | Hướng cơ sở của cả trang bị thay đổi không cần thiết. | Giữ trang LTR, cô lập tên bằng `<bdi>`. |
| Đặt `<bdo dir="rtl">` quanh mọi tên Ả Rập | Override không phải cách hiển thị RTL tự nhiên. | Dùng bdi cho giá trị hoặc dir=rtl cho vùng. |
| Viết `<bdo dir="auto">` | bdo cần hướng ghi đè tường minh. | Chọn ltr/rtl hoặc dùng bdi/dir=auto. |
| Dùng `dir="false"` | Không phải giá trị hướng hợp lệ. | Dùng ltr, rtl hoặc auto. |
| Tin `dir="auto"` luôn chọn đúng mục đích của chuỗi có số | Không có ký tự mạnh thích hợp có thể làm kết quả phụ thuộc quy tắc dự phòng. | Chỉ định dir theo quy ước nghiệp vụ của mã. |
| Tên người dùng RTL làm dấu ngoặc/dấu hai chấm bị xáo trộn | Mảnh dữ liệu chưa có ranh giới bidi cô lập. | Bao tên bằng `<bdi>`; giữ dấu câu thuộc câu cha bên ngoài. |
| Gộp cả câu vào một bdi mà không cần thiết | Cô lập vượt quá phạm vi dữ liệu độc lập. | Bọc đúng từng giá trị động. |
| Đảo chuỗi bằng `split("").reverse()` | Phá thứ tự logic và có thể phá cụm ký tự Unicode. | Giữ dữ liệu logic, dùng HTML bidi markup. |
| Nghĩ `lang="ar"` tự bật dir=rtl | Ngôn ngữ và hướng là hai khái niệm riêng. | Khi thích hợp khai báo cả lang và dir. |
| Bỏ `lang` vì đã có `dir` | Trình đọc màn hình có thể thiếu thông tin ngôn ngữ. | Khai báo lang phù hợp khi biết. |
| Coi `text-align:right` là RTL | Chỉ căn lề, không mô tả ngữ nghĩa bidi. | Dùng dir trong HTML, text-align:start cho bố cục. |
| Chuyển RTL bằng cách phản chiếu toàn bộ giao diện | Có thể làm sai icon, logo hoặc hình ảnh. | Đánh giá từng thành phần, dùng CSS logical properties. |
| Dùng `innerHTML` để hiển thị tên động | Có thể tạo nguy cơ chèn HTML/XSS. | Dùng textContent và phần tử bdi. |
| Cho rằng `<bdi>` bảo mật dữ liệu hoặc loại điều khiển Unicode độc hại | bdi chỉ xử lý ranh giới bidi hiển thị. | Kiểm tra dữ liệu theo nghiệp vụ và chính sách an toàn. |
| Chỉ xem screenshot của một tên LTR để kiểm thử | Không phát hiện lỗi RTL, dấu câu hoặc số. | Dùng bộ dữ liệu đa hướng và thử trên browser mục tiêu. |
| Web font lỗi làm chữ RTL không hiện, tác giả nghĩ do dir | Thiếu glyph/font có thể là vấn đề độc lập. | Thử font fallback, encoding UTF-8 và nguồn tài nguyên. |
| Form lưu nội dung nhưng mất hướng cần thiết | Hướng nhập không được gửi/cấu hình lưu phù hợp. | Cân nhắc `dirname`, kiểm tra server và hiển thị lại. |

## 17. Bài thực hành: trang thông báo đơn hàng đa ngôn ngữ

**Bối cảnh giả định:** Một trang học WEB_HTML hiển thị danh sách đơn hàng với tên người nhận bằng tiếng Việt, tiếng Ả Rập hoặc Hebrew. Hệ thống dùng mã đơn hàng Latin chuẩn dạng `ORD-204-A`. Tên người nhận đến từ dữ liệu bên ngoài, không biết trước hướng; thông báo chính bằng tiếng Việt.

Dữ liệu thử, hoàn toàn giả định:

| Mã đơn | Tên người nhận | Ghi chú |
| --- | --- | --- |
| `ORD-204-A` | `Mai` | Đã xác nhận |
| `ORD-205-B` | `ليلى` | Đang xử lý |
| `ORD-206-C` | `דנה` | Hoàn thành |

### Phần A — HTML ngữ nghĩa và hướng chữ

1. Tạo trang đầy đủ với `<!doctype html>`, `<html lang="vi" dir="ltr">`, `<head>`, `<title>`, `<main>` và `<h1>`.
2. Tạo `<table>` có `<caption>`, `<thead>`, `<tbody>`, `<th scope="col">` và cột mã đơn.
3. Bao **tên người nhận** trong `<bdi>`, không cố định `dir="rtl"` cho mọi hàng.
4. Bao **mã đơn** trong `<bdi dir="ltr">` vì dữ liệu tuân theo quy ước LTR.
5. Thêm một dòng thông báo tiếng Việt: “Người nhận: [tên] (mã [mã đơn]).” Tên và mã là hai bdi riêng.
6. Thêm một đoạn tiếng Ả Rập có `lang="ar" dir="rtl"` và chèn mã LTR trong bdi.
7. Viết thêm một đoạn ngắn dùng `dir="auto"` để thử với tiếng Việt và tiếng Ả Rập.
8. Dùng CSS `text-align:start` và `padding-inline-start` để không khóa kiểu trình bày vào một phía.
9. Không dùng `bdo` trên tên thật; tạo một ví dụ bdo riêng chỉ để giải thích override.

### Phần B — Biểu mẫu nhận bình luận

1. Tạo `<form action="/phan-hoi" method="post">`.
2. Thêm input tên hiển thị có label, `dir="auto"` và `name`.
3. Thêm textarea lời nhắn có label, `dir="auto"` và `dirname="message.dir"`.
4. Dùng nút submit native; khi JS tắt, form vẫn có cách gửi nếu endpoint thật được triển khai.
5. Giải thích vì sao máy chủ vẫn phải kiểm tra quyền, độ dài nội dung và dữ liệu định hướng gửi kèm.

### Phần C — Kiểm thử và so sánh

1. Thay tên Latin trong bdi bằng tên Ả Rập và Hebrew; quan sát dấu hai chấm/dấu ngoặc.
2. Thử mã `ORD-204-A` trong đoạn RTL, so sánh khi có và khi thiếu `<bdi dir="ltr">`.
3. Nhập một câu bắt đầu bằng chữ Latin, sau đó câu bắt đầu bằng chữ Ả Rập vào textarea `dir="auto"`; ghi lại hướng được xác định.
4. Thử một chuỗi chỉ số và dấu `204-09`; giải thích vì sao cần quy ước hướng tường minh nếu đây là mã kỹ thuật.
5. Kiểm tra tab focus, label và tên bảng bằng bàn phím/trình đọc màn hình.
6. Tắt CSS hoặc chặn web font; xác nhận cấu trúc và văn bản vẫn có thể đọc.
7. Dùng DevTools kiểm tra `dir` ở phần tử cha/con và thử request có cặp `message.dir` khi form được gửi.
8. Đảm bảo không ghi tên người dùng hoặc nội dung riêng tư thật vào console hay báo cáo lỗi.

### Phần D — Câu hỏi phân tích

Cho đoạn:

```html
<p dir="ltr">
  Đơn hàng <bdi dir="ltr">ORD-205-B</bdi> của
  <bdi>ليلى</bdi> đã được ghi nhận.
</p>
```

Hãy giải thích:

- Vì sao đoạn bao quanh dùng `dir="ltr"`?
- Vì sao mã đơn có `dir="ltr"` tường minh?
- Vì sao tên người nhận dùng `<bdi>` mà không buộc RTL?
- Dấu chấm cuối câu nên nằm **trong hay ngoài** bdi của tên?
- Nếu muốn toàn thông báo thành tiếng Ả Rập, phải thay đổi những thuộc tính/chuỗi nào và phải giữ điều gì cho mã đơn?

### Gợi ý tự đối chiếu

Một bảng tóm tắt có thể viết:

```html
<table>
  <caption>Đơn hàng minh họa</caption>
  <thead>
    <tr>
      <th scope="col">Mã đơn</th>
      <th scope="col">Người nhận</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row"><bdi dir="ltr">ORD-204-A</bdi></th>
      <td><bdi>Mai</bdi></td>
      <td>Đã xác nhận</td>
    </tr>
    <tr>
      <th scope="row"><bdi dir="ltr">ORD-205-B</bdi></th>
      <td><bdi>ليلى</bdi></td>
      <td>Đang xử lý</td>
    </tr>
    <tr>
      <th scope="row"><bdi dir="ltr">ORD-206-C</bdi></th>
      <td><bdi>דנה</bdi></td>
      <td>Hoàn thành</td>
    </tr>
  </tbody>
</table>
```

Ví dụ đoạn RTL có mã riêng:

```html
<p dir="rtl" lang="ar">
  رقم الطلب
  <bdi dir="ltr">ORD-205-B</bdi>
  جاهز.
</p>
```

Lưu ý: các đoạn này dùng dữ liệu giả để tập trung vào hướng chữ. Không có endpoint máy chủ hoặc dữ liệu kinh doanh thật đằng sau ví dụ.

### Câu hỏi tự kiểm tra

1. Ba giá trị thông dụng của `dir` là gì?
2. Điểm khác nhau giữa **thứ tự logic của ký tự** và **thứ tự hiển thị**?
3. Khi nào nên dùng `dir="auto"`?
4. Vì sao `dir="auto"` có thể không đủ để quyết định hướng của một mã chỉ gồm số và dấu?
5. `<bdi>` có vai trò chính là gì?
6. Khi không khai báo dir, `<bdi>` có hành vi hướng mặc định thế nào?
7. `<bdo>` khác `<bdi>` ở đâu?
8. Dùng `<bdo dir="rtl">` cho mọi tên Ả Rập có phù hợp không?
9. `lang="ar"` có tự thay thế `dir="rtl"` không?
10. `text-align:right` có đồng nghĩa với hướng RTL không?
11. Vì sao nên dùng CSS `border-inline-start` trong component đa hướng?
12. `dirname` hỗ trợ biểu mẫu theo cách nào?
13. `<bdi>` có thay thế mã hóa đầu ra an toàn hoặc bảo mật server không?
14. Vì sao không đảo chuỗi bằng JavaScript để “sửa” RTL?
15. Khi font/web script không tải, điều gì cần còn dùng được?
16. Cần kiểm tra cả những ký tự nào ngoài tên RTL khi thử một câu có hướng hỗn hợp?

**Đối chiếu nhanh:** (1) `ltr`, `rtl`, `auto`. (2) Một bên là thứ tự lưu/nhập dữ liệu, bên kia là vị trí trình duyệt bố trí glyph. (3) Vùng hoặc trường nhập có hướng chưa biết trước. (4) Có thể không có ký tự có hướng mạnh để suy đoán chắc. (5) Cô lập đoạn dữ liệu khỏi ngữ cảnh bidi bên ngoài. (6) Hướng tự động. (7) Bdi cô lập, bdo override. (8) Không, thường dùng dir=rtl cho vùng hoặc bdi cho dữ liệu động. (9) Không, ngôn ngữ và hướng là hai thông tin khác nhau. (10) Không, căn lề khác hướng cơ sở. (11) Thích ứng với mép bắt đầu của văn bản trong LTR/RTL. (12) Gửi thêm giá trị hướng của điều khiển qua một khóa riêng. (13) Không. (14) Phá thứ tự logic và có thể gây lỗi Unicode. (15) Nội dung, cấu trúc, nhãn và thao tác HTML nền tảng. (16) Dấu hai chấm, dấu ngoặc, dấu chấm, số, gạch nối, @ và dấu gạch chéo.

## 18. Ghi nhớ

- `dir="ltr"` và `dir="rtl"` chỉ định **hướng cơ sở** cho một vùng; `dir="auto"` cho trình duyệt suy ra hướng từ nội dung theo quy tắc bidi.
- `<bdi>` giúp **cô lập giá trị động có hướng không biết trước**, đặc biệt tên người dùng, tiêu đề và mảnh dữ liệu lẫn trong câu khác hướng. Mặc định bdi dùng hướng tự động.
- `<bdo dir="ltr|rtl">` dùng để **ghi đè hướng hiển thị một cách chủ đích**, không phải công cụ chung để trình bày văn bản Ả Rập/Hebrew bình thường.
- `lang` mô tả **ngôn ngữ**, còn `dir` mô tả **hướng**. CSS căn lề và hướng bố cục là những vấn đề bổ sung, không thay thế cấu trúc HTML.
- **Giữ dữ liệu theo thứ tự logic**; đừng đảo chuỗi hoặc đưa ký tự điều khiển bidi vô hình vào dữ liệu một cách tùy tiện. Dùng `textContent` và kiểm tra đầu vào/đầu ra phù hợp khi hiển thị dữ liệu bên ngoài.
- Trong biểu mẫu, `dir="auto"` có thể hữu ích cho tên/lời nhắn đa ngôn ngữ; `dirname` cho phép gửi thêm thông tin hướng khi cần.
- Khi kiểm thử, hãy dùng **cả LTR, RTL, dấu câu, số, mã và chuỗi không có ký tự mạnh**, kiểm tra trên thiết bị thật, bàn phím và trình đọc màn hình.
- Khi JavaScript, CSS, font hoặc mạng gặp lỗi, nội dung quan trọng phải **vẫn có ngữ nghĩa, đọc được và thao tác được** bằng HTML cơ bản.

### Tài liệu tham khảo kỹ thuật

- [HTML Standard – The dir attribute](https://html.spec.whatwg.org/multipage/dom.html#the-dir-attribute).
- [MDN – Global attribute dir](https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes/dir).
- [MDN – Phần tử bdi](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/bdi).
- [MDN – Phần tử bdo](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/bdo).
- [W3C Internationalization – Inline markup and bidirectional text](https://www.w3.org/International/articles/inline-bidi-markup/).
- [Unicode Standard Annex #9 – Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/).

Bắt đầu với **hướng cơ sở đúng cho trang**, thêm **ranh giới bdi cho dữ liệu độc lập** và chỉ dùng **bdo khi thật sự cần override**. Sau đó kiểm tra dấu câu, mã định danh, việc nhập liệu và thứ tự đọc trên các môi trường người dùng mục tiêu: đó là cách xây giao diện HTML đa ngôn ngữ vừa đúng ngữ nghĩa vừa bền vững.

