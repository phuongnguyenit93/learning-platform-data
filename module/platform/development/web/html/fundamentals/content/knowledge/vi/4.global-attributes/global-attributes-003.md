# `lang`, `dir` và ý nghĩa ngôn ngữ, chiều chữ ở từng vùng nội dung

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML **đúng ngữ nghĩa, dễ tiếp cận** và vẫn sử dụng được khi CSS, JavaScript hoặc tài nguyên khác tải chậm hay gặp lỗi. Ở chương **Thuộc tính toàn cục**, hai thuộc tính `lang` và `dir` đặc biệt quan trọng: chúng mô tả **ngôn ngữ** và **chiều cơ sở của văn bản** ngay trong HTML, để trình duyệt và công nghệ hỗ trợ hiểu nội dung mà không phải đoán từ cách trang được trang trí.

Một trang có thể viết chủ yếu bằng tiếng Việt nhưng chứa lời trích tiếng Anh, tên người bằng tiếng Ả Rập, nhãn nút bằng tiếng Nhật hoặc phản hồi của người dùng bằng tiếng Do Thái. Gán `lang` và `dir` **ở đúng phạm vi** giúp phần mềm đọc đúng hơn và dấu câu, chữ số, tên riêng hiển thị đúng vị trí trong những đoạn pha trộn nhiều hệ chữ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa `lang` (ngôn ngữ) và `dir` (chiều viết cơ sở), cũng như lý do một thuộc tính không thay thế thuộc tính còn lại.
2. Đặt `lang` và `dir` trên `<html>` và ghi đè có chủ đích trên những vùng chứa ngôn ngữ hoặc chiều chữ khác với trang chính.
3. Chọn nhãn ngôn ngữ theo **BCP 47** và dùng `ltr`, `rtl`, `auto` đúng tình huống.
4. Xử lý tên riêng, nội dung do người dùng nhập và dấu câu trong văn bản **hai chiều** bằng `dir="auto"` hoặc `<bdi>`.
5. Kiểm tra DOM, trình bày, hành vi trợ năng và khả năng sử dụng khi trang chưa tải CSS/JavaScript.

## 2. Hai thuộc tính, hai câu hỏi khác nhau

`lang` và `dir` đều là **thuộc tính toàn cục** (*global attributes*): có thể dùng trên nhiều phần tử HTML, không chỉ trên `<html>`. Thuộc tính ở tổ tiên thường cung cấp giá trị mặc định cho vùng con, nhưng một phần tử con có thể khai báo giá trị riêng.

| Thuộc tính | Câu hỏi nó trả lời | Ví dụ | Tác dụng điển hình |
| --- | --- | --- | --- |
| `lang` | “Nội dung này thuộc **ngôn ngữ** nào?” | `lang="vi"`, `lang="en"`, `lang="ar"` | Giúp chọn cách phát âm khi đọc màn hình, quy tắc xử lý ngôn ngữ, chọn font/kiểu ngắt từ trong một số môi trường. |
| `dir` | “Các dòng của vùng văn bản này dùng **chiều cơ sở** nào?” | `dir="ltr"`, `dir="rtl"`, `dir="auto"` | Cung cấp ngữ cảnh cho thuật toán hiển thị văn bản hai chiều, vị trí dấu câu, cách sắp thứ tự các đoạn chữ và một số điều khiển/bố cục. |

Ví dụ:

```html
<p lang="en" dir="ltr">Your order has been confirmed.</p>
<p lang="ar" dir="rtl">تم تأكيد طلبك.</p>
```

`lang="ar"` **không tự đặt** chiều chữ thành phải sang trái. Ngược lại, `dir="rtl"` **không có nghĩa** nội dung đang viết bằng tiếng Ả Rập: tiếng Do Thái cũng thường viết từ phải sang trái. Không nên suy luận một thuộc tính chỉ từ thuộc tính còn lại.

**Phân biệt thêm:** `lang` không dịch nội dung; `dir` không đảo ngược thứ tự ký tự trong mã nguồn, không thay đổi encoding và không chọn ngôn ngữ cho người dùng. `<meta charset="utf-8">` giải quyết vấn đề **giải mã ký tự**, khác hoàn toàn với hai thuộc tính này.

## 3. `lang`: khai báo ngôn ngữ thực tế của nội dung

### 3.1. Bắt đầu từ ngôn ngữ chính của trang

Trong trang chủ yếu viết bằng tiếng Việt, khai báo ở phần tử gốc:

```html
<!doctype html>
<html lang="vi" dir="ltr">
  <head>
    <meta charset="utf-8">
    <title>Trung tâm trợ giúp</title>
  </head>
  <body>
    <main>
      <h1>Hướng dẫn sử dụng</h1>
      <p>Chọn một chủ đề để xem chi tiết.</p>
    </main>
  </body>
</html>
```

Phần tử `h1` và `p` không cần lặp lại `lang="vi"`: chúng **thừa hưởng ngôn ngữ** từ tổ tiên `<html>`. Nếu không có thông tin ngôn ngữ đủ rõ ở đâu trong tài liệu, ngôn ngữ có thể ở trạng thái **không xác định**. Đặt `lang` đúng ở gốc là cách đơn giản, đáng tin cậy để trình duyệt và công nghệ hỗ trợ nhận biết ngôn ngữ của toàn trang.

### 3.2. Giá trị `lang` dùng nhãn BCP 47

`lang` nhận **một thẻ ngôn ngữ** (*language tag*) theo BCP 47. Một số giá trị thường gặp:

| Giá trị | Ý nghĩa |
| --- | --- |
| `vi` | Tiếng Việt. |
| `en` | Tiếng Anh, không quy định vùng cụ thể. |
| `en-US` | Tiếng Anh theo biến thể tại Hoa Kỳ khi cần phân biệt. |
| `en-GB` | Tiếng Anh theo biến thể tại Vương quốc Anh khi cần phân biệt. |
| `fr` | Tiếng Pháp. |
| `ar` | Tiếng Ả Rập. |
| `he` | Tiếng Do Thái. |
| `zh-Hans` | Tiếng Trung dùng hệ chữ giản thể. |
| `zh-Hant` | Tiếng Trung dùng hệ chữ phồn thể. |

Chọn nhãn **đủ cụ thể để mô tả nội dung**, không thêm vùng hoặc hệ chữ nếu không có lý do. `en-US` và `en-GB` phù hợp khi nội dung có cách dùng hoặc phát âm địa phương quan trọng; thông thường `en` đã đủ. Tên quốc gia và ngôn ngữ không tương đương nhau: một quốc gia có thể có nhiều ngôn ngữ, và cùng một ngôn ngữ được dùng tại nhiều quốc gia.

Các lỗi thường gặp:

```html
<!-- Không đúng ý định: tên hiển thị không phải thẻ BCP 47 -->
<p lang="Vietnamese">Xin chào</p>

<!-- Không đúng cú pháp thẻ ngôn ngữ: dấu gạch dưới -->
<p lang="en_US">Welcome</p>

<!-- Đúng -->
<p lang="vi">Xin chào</p>
<p lang="en-US">Welcome</p>
```

`lang=""` có ý nghĩa riêng: **ngôn ngữ của phần tử được coi là không xác định**, thay vì tiếp tục nhận ngôn ngữ của tổ tiên. Không đặt giá trị rỗng để “trở về mặc định” nếu bạn thực sự biết ngôn ngữ. `lang="auto"` không phải cơ chế tự nhận diện ngôn ngữ của HTML.

### 3.3. Đánh dấu đoạn hoặc cụm từ đổi ngôn ngữ

Không phải mọi phần trên trang đều sử dụng ngôn ngữ chính. Khai báo trên **phần tử nhỏ nhất chứa trọn phần có ngôn ngữ khác**:

```html
<main>
  <h1>Hướng dẫn thanh toán</h1>

  <p>
    Trạng thái <span lang="en">Payment pending</span>
    nghĩa là giao dịch đang chờ xử lý.
  </p>

  <blockquote lang="fr">
    <p>Merci pour votre confiance.</p>
  </blockquote>

  <p>Chọn <button type="button" lang="en">Continue</button> để đi tiếp.</p>
</main>
```

- `span` thích hợp khi cụm từ đổi ngôn ngữ không cần thêm ý nghĩa ngữ nghĩa riêng; dùng `<q>`, `<cite>`, `<blockquote>`... khi bản chất nội dung phù hợp.
- `lang` có thể đặt trên nhãn, nút, đoạn, ô bảng, chú thích ảnh hoặc vùng nhập liệu. Ngôn ngữ của nội dung và của tên điều khiển cũng cần rõ ràng cho người dùng công nghệ hỗ trợ.
- Một từ mượn, tên sản phẩm hoặc tên riêng đã được dùng như từ tiếng Việt **không nhất thiết** cần đánh dấu đổi ngôn ngữ. Hãy quyết định theo **ngôn ngữ thực sự được dùng trong ngữ cảnh**, tránh gắn `lang="en"` chỉ vì một từ có nguồn gốc tiếng Anh.

**Vì sao quan trọng?** Trình đọc màn hình có thể dựa vào `lang` để dùng phát âm hoặc giọng đọc phù hợp **nếu** thiết bị và phần mềm có hỗ trợ. Trình duyệt và công cụ kiểm tra chính tả/ngắt từ cũng có thể dùng thông tin này. Khai báo đúng giúp phần mềm có dữ liệu để lựa chọn, nhưng không bảo đảm mọi trình đọc màn hình hoặc hệ điều hành sẽ tự đổi giọng hoàn hảo.

## 4. `dir`: chiều cơ sở của văn bản

### 4.1. Ba giá trị cần nhớ

| Giá trị | Khi nào dùng | Ví dụ |
| --- | --- | --- |
| `ltr` | Biết vùng văn bản có chiều cơ sở **trái sang phải** (*left to right*). | Phần lớn nội dung tiếng Việt, Anh, Pháp. |
| `rtl` | Biết vùng văn bản có chiều cơ sở **phải sang trái** (*right to left*). | Đoạn tiếng Ả Rập hoặc Do Thái. |
| `auto` | **Không biết trước** chiều nội dung; để trình duyệt suy ra từ các ký tự có hướng rõ đầu tiên. | Bình luận hoặc tên hiển thị do người dùng nhập. |

Ví dụ:

```html
<p dir="ltr">Mã đơn: AB-204</p>

<p lang="ar" dir="rtl">رقم الطلب: AB-204</p>

<p dir="auto">هذه مراجعة من أحد العملاء.</p>
```

Khi không khai báo `dir`, chiều cơ sở thường được **thừa hưởng từ tổ tiên**; nếu không có khai báo nào, mặc định thông thường là `ltr`. Không đặt `dir` **không đồng nghĩa** với bật tự phát hiện chiều chữ. Trên một trang tiếng Ả Rập, nên khai báo rõ `dir="rtl"` ở gốc, ngay cả khi các ký tự Ả Rập tự mang hướng phải sang trái.

### 4.2. Vì sao chiều cơ sở vẫn cần khi ký tự đã có hướng?

Trong văn bản hai chiều (*bidirectional text* hay *BiDi*):

- Các chữ Latin thường có hướng trái sang phải; chữ Ả Rập/Do Thái thường có hướng phải sang trái.
- Chữ số, khoảng trắng, dấu ngoặc, dấu hai chấm, dấu chấm và dấu gạch nối có thể chịu ảnh hưởng bởi những ký tự hoặc chiều cơ sở xung quanh.
- **Thuật toán hai chiều Unicode** xác định thứ tự *hiển thị* của các đoạn chữ. `dir` cung cấp ngữ cảnh để thuật toán đặt dấu câu và thứ tự các cụm đúng hơn.

Ví dụ, chuỗi `AB-204` bên trong câu tiếng Ả Rập vẫn có thể được đọc theo thứ tự các ký tự Latin/chữ số, trong khi **câu bao quanh** có chiều từ phải sang trái. `dir="rtl"` không yêu cầu tự đảo chuỗi `AB-204` thành `402-BA`.

### 4.3. Chiều chữ khác với căn lề

`dir` là **thông tin về nội dung**, không chỉ là một cách đẩy khối văn bản sang phải. Khi cần căn lề, bạn có thể dùng CSS, nhưng không nên dùng `text-align: right` để thay thế `dir="rtl"`:

```html
<p lang="ar" dir="rtl">مرحبًا بكم في موقعنا.</p>
```

```css
/* Căn theo phía bắt đầu của chiều văn bản hiện hành. */
.message { text-align: start; }

/* Khoảng đệm theo hướng viết, linh hoạt khi đổi RTL/LTR. */
.message { padding-inline-start: 1rem; }
```

Thuộc tính HTML giúp giữ đúng ý nghĩa ngay khi CSS không tải. `text-align: start`, `margin-inline-start`, `padding-inline-end` và các thuộc tính CSS logic thường phù hợp hơn việc cố định `left`/`right` trong giao diện cần hỗ trợ hai chiều. Một số cấu trúc, ví dụ thứ tự cột trong bảng có `dir="rtl"`, cũng có thể chịu ảnh hưởng bởi chiều của phần tử chứa.

## 5. Phối hợp `lang` và `dir` trên toàn trang và từng vùng

Thông thường, khai báo **ngôn ngữ và chiều chính** trên `<html>`, sau đó thay đổi khi một vùng có đặc điểm khác. Một trang tiếng Việt có lời trích tiếng Ả Rập:

```html
<!doctype html>
<html lang="vi" dir="ltr">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thông báo đa ngôn ngữ</title>
  </head>
  <body>
    <main>
      <h1>Thông báo giao hàng</h1>
      <p>Đơn hàng <strong>AB-204</strong> đã được xác nhận.</p>

      <section aria-labelledby="thong-bao-ar">
        <h2 id="thong-bao-ar">Bản tiếng Ả Rập</h2>
        <p lang="ar" dir="rtl">تم تأكيد الطلب AB-204.</p>
      </section>

      <p>
        Thông điệp tiếng Anh:
        <q lang="en" dir="ltr">Your order is confirmed.</q>
      </p>
    </main>
  </body>
</html>
```

Trong ví dụ, `lang="vi"` và `dir="ltr"` vẫn điều khiển vùng tiếng Việt. Chỉ đoạn cần tiếng Ả Rập nhận `lang="ar" dir="rtl"`; câu tiếng Anh được đánh dấu riêng. Ta không đổi `lang` của toàn trang chỉ vì xuất hiện vài cụm từ khác ngôn ngữ.

Nếu **toàn bộ** một vùng là bản dịch tiếng Ả Rập, đặt hai thuộc tính trên phần tử bao vùng có thể tránh lặp:

```html
<section lang="ar" dir="rtl" aria-labelledby="ar-title">
  <h2 id="ar-title">معلومات الطلب</h2>
  <p>تم استلام طلبك.</p>
  <p>شكرًا لك.</p>
</section>
```

Đối với vùng nhập liệu, cần phân biệt **ngôn ngữ của nhãn** và **ngôn ngữ người dùng sẽ nhập**. Ví dụ giao diện tiếng Việt có form ghi chú tiếng Ả Rập có thể đặt `lang="ar" dir="rtl"` riêng trên `<textarea>`; nhãn tiếng Việt vẫn giữ `lang="vi"` thừa hưởng từ trang.

```html
<label for="ghi-chu">Ghi chú bằng tiếng Ả Rập</label>
<textarea id="ghi-chu" name="ghi-chu" lang="ar" dir="rtl"></textarea>
```

Đừng gắn `lang="ar"` lên toàn bộ form nếu phần lớn nhãn và thông báo của form vẫn là tiếng Việt.

## 6. Nội dung không biết trước chiều: `dir="auto"` và `<bdi>`

### 6.1. `dir="auto"` là phát hiện hướng ký tự, không phải phát hiện ngôn ngữ

Với bình luận do người dùng gửi, không thể luôn biết đó là tiếng Việt, tiếng Anh hay tiếng Ả Rập. `dir="auto"` để trình duyệt thường chọn chiều cơ sở từ **ký tự có hướng mạnh đầu tiên** trong nội dung:

```html
<section aria-labelledby="binh-luan-title">
  <h2 id="binh-luan-title">Bình luận</h2>
  <p dir="auto">Mình đã nhận được đơn hàng.</p>
  <p dir="auto">وصل الطلب، شكرًا لك.</p>
</section>
```

Đây là **heuristic** (phép suy đoán), nên có giới hạn: một bình luận bắt đầu bằng tên tiếng Anh rồi chuyển sang tiếng Ả Rập có thể được chọn `ltr`, dù đoạn chủ yếu là `rtl`. Khi biết chắc chiều của một nội dung, `ltr` hoặc `rtl` sẽ rõ nghĩa và ổn định hơn.

**Không dùng** `lang="auto"` để bắt chước cơ chế này. HTML không có tính năng tự nhận diện ngôn ngữ tương ứng với `dir="auto"`.

### 6.2. `<bdi>` cô lập tên riêng hoặc dữ liệu chưa biết hướng

Tên tác giả trong danh sách, biệt danh, mã do người dùng đặt có thể chứa chữ RTL. Nếu chèn trực tiếp giữa dấu câu và chữ số của câu LTR, phần dữ liệu này có thể làm dấu câu xung quanh xáo trộn thứ tự hiển thị. Dùng `<bdi>` (*bidirectional isolation*) để cô lập:

```html
<ul>
  <li><bdi>Nguyễn An</bdi>: 25 điểm</li>
  <li><bdi>أحمد</bdi>: 18 điểm</li>
  <li><bdi>David</bdi>: 12 điểm</li>
</ul>
```

Khi không có `dir`, `<bdi>` mặc định xác định chiều từ nội dung tương tự `dir="auto"` và giữ chiều của tên **không chi phối** phần dấu `:` hoặc điểm số xung quanh. Đây là công cụ phù hợp với **một phần dữ liệu ngắn, chưa biết hướng**, đặc biệt trong câu hoặc danh sách có dữ liệu sinh động.

Nếu phần dữ liệu đã có phần tử ngữ nghĩa phù hợp, có thể đặt `dir="auto"` ngay trên phần tử đó:

```html
<p>
  Tên cuốn sách là
  <cite dir="auto">عنوان الكتاب</cite>.
</p>
```

`<bdo>` thì khác: nó **ép chiều hiển thị** các ký tự trong một vùng, thường dành cho trường hợp đặc biệt cần cố ý thay đổi trật tự trực quan. `<bdo>` yêu cầu `dir="ltr"` hoặc `dir="rtl"`; không dùng `<bdo>` như giải pháp mặc định cho tên tiếng Ả Rập hay nội dung hai chiều thường gặp.

### 6.3. Kết hợp an toàn với JavaScript

Khi hiển thị tên từ dữ liệu bên ngoài, có thể tạo phần tử `<bdi>` bằng DOM và dùng `textContent` để đưa văn bản vào:

```html
<p>Người gửi: <span id="ten-nguoi-gui"></span></p>

<script>
  const ten = "أحمد"; // Ví dụ: dữ liệu do ứng dụng cung cấp.
  const khung = document.querySelector("#ten-nguoi-gui");
  const tenCoLap = document.createElement("bdi");
  tenCoLap.textContent = ten;
  khung.append(tenCoLap);
</script>
```

`textContent` diễn giải chuỗi như **văn bản**, không như mã HTML. Điều này giúp tránh đưa thẻ HTML không mong muốn từ dữ liệu người dùng vào cây DOM. Với nội dung quan trọng cần có sẵn khi JavaScript chưa tải, máy chủ nên tạo ra HTML có `<bdi>` ngay từ phản hồi ban đầu.

## 7. `lang` và `dir` trong DOM, CSS và nội dung động

### 7.1. Đọc và cập nhật bằng DOM

Hai thuộc tính có thuộc tính DOM tương ứng trên phần tử HTML:

```js
// Thuộc tính khai báo trên phần tử gốc.
console.log(document.documentElement.lang); // "vi" nếu <html lang="vi">
console.log(document.documentElement.dir);  // "ltr" nếu <html dir="ltr">

// Khi người dùng thực sự chọn một bản dịch khác của toàn trang:
document.documentElement.lang = "ar";
document.documentElement.dir = "rtl";
```

**Quan trọng:** Hai lệnh trên chỉ cập nhật metadata và hướng cơ sở. Chúng **không tự dịch** câu chữ đang nằm trong DOM. Nếu chuyển ngôn ngữ toàn trang, ứng dụng phải cung cấp nội dung bản dịch thật, cập nhật nhãn, thông báo lỗi và các đoạn mang ngôn ngữ phụ tương ứng.

`element.lang` và `element.dir` phản ánh **thuộc tính đã khai báo trên chính phần tử đó**. Nếu phần tử nhận ngôn ngữ/chiều chữ do **thừa hưởng** từ tổ tiên, đọc thuộc tính trên phần tử con có thể trả chuỗi rỗng. Đừng hiểu một `element.lang === ""` là phần tử đó không có ngôn ngữ hiệu lực; hãy xét tổ tiên hoặc các công cụ kiểm tra tính toán ngôn ngữ khi cần.

### 7.2. CSS có thể dựa vào ngôn ngữ hoặc chiều

```css
/* Chọn các phần tử có ngôn ngữ phù hợp tiếng Ả Rập. */
:lang(ar) { font-family: sans-serif; }

/* Điều chỉnh trình bày cho vùng có chiều cơ sở RTL. */
:dir(rtl) { text-align: start; }
```

`:lang()` dựa vào thông tin ngôn ngữ của phần tử; `:dir()` xét chiều của phần tử. Chúng phục vụ **trình bày**, không tự tạo thông tin ngữ nghĩa. Dù có CSS tùy chỉnh, bạn vẫn cần đặt `lang` và `dir` đúng ở HTML.

## 8. Thiết kế tiếp cận được và bền vững khi tài nguyên gặp lỗi

Vì ngôn ngữ và chiều chữ là **đặc điểm của nội dung**, hãy đưa chúng vào HTML được gửi ngay từ máy chủ, hoặc vào HTML tĩnh ban đầu, thay vì đợi JavaScript thêm sau khi trang tải xong. Người dùng hoặc công cụ đọc trang có thể tiếp cận nội dung trước lúc mọi script chạy.

| Tình huống | Lựa chọn nên làm | Lý do |
| --- | --- | --- |
| Trang chủ yếu bằng tiếng Việt | `<html lang="vi" dir="ltr">` | Có mặc định rõ ràng cho toàn tài liệu. |
| Một đoạn trích tiếng Ả Rập trong trang Việt | `<p lang="ar" dir="rtl">...</p>` | Cung cấp cả ngôn ngữ lẫn chiều cho riêng đoạn đó. |
| Bình luận chưa biết ngôn ngữ hoặc chiều | Dùng `dir="auto"`; lưu ngôn ngữ riêng nếu ứng dụng biết chính xác | Tự nhận diện chiều không đồng nghĩa nhận diện ngôn ngữ. |
| Tên người trong dòng có dấu câu và số | Bọc tên bằng `<bdi>` | Tên không làm xáo trộn chiều và dấu câu của câu xung quanh. |
| Form viết bằng tiếng Việt, nội dung nhập là tiếng Ả Rập | Giữ nhãn `lang="vi"`; đặt `lang="ar" dir="rtl"` trên vùng nhập nếu biết trước | Nhãn và dữ liệu nhập có thể khác ngôn ngữ. |
| CSS không tải hoặc chế độ đọc đơn giản | Giữ `lang` và `dir` ngay trên HTML | Trình duyệt vẫn có ngữ nghĩa ngôn ngữ và chiều cơ sở. |

Lưu ý thêm: với ảnh chứa chữ, `alt` cần truyền đạt thông tin cần thiết; với video, phụ đề và bản chép lời giúp tiếp cận nội dung theo cách khác. `lang`/`dir` không tự tạo bản dịch, phụ đề hay văn bản thay thế. Các thành phần như liên kết, bảng và biểu mẫu vẫn cần cấu trúc ngữ nghĩa, nhãn và tên truy cập rõ ràng.

## 9. Cách kiểm tra thực tế

### Bước 1 — Kiểm tra mã nguồn và DOM

Mở **View Source** để xác nhận `<html>` đã có đúng `lang` và `dir` từ phản hồi ban đầu. Trong **Elements/Inspector** của DevTools, xem từng vùng nội dung để xác nhận các ghi đè ở `p`, `span`, `blockquote`, `textarea`... vẫn tồn tại sau khi JavaScript chạy. Kiểm tra giá trị `document.documentElement.lang` và `.dir` ở Console khi cần.

### Bước 2 — Kiểm tra ngôn ngữ và cú pháp

Xác nhận thẻ `lang` theo BCP 47; ví dụ `vi`, `en`, `ar`, `en-US`, không dùng tên ngôn ngữ đầy đủ hoặc gạch dưới. Chạy [Nu HTML Checker](https://validator.w3.org/nu/) để phát hiện nhiều lỗi tài liệu, đồng thời kiểm tra thủ công rằng từng đoạn thực tế được đánh dấu **đúng ngôn ngữ**. Validator không thể đoán một câu dịch có thật sự là tiếng Pháp hay không.

### Bước 3 — Kiểm tra hiển thị hai chiều

Tạo trang kiểm thử có chữ Latin, chữ Ả Rập/Do Thái, mã đơn như `AB-204`, dấu hai chấm, dấu ngoặc và dấu chấm cuối câu. So sánh đoạn có/không có `dir="rtl"`; thử tên người bằng `<bdi>`; quan sát vị trí dấu câu và thứ tự dữ liệu. Thử với giao diện hẹp, phóng to chữ và CSS bị tắt để phát hiện bố cục nào quá phụ thuộc `left`/`right`.

### Bước 4 — Kiểm tra công nghệ hỗ trợ và thao tác nhập

Khi có điều kiện, dùng trình đọc màn hình phù hợp và giọng đọc đã cài cho các ngôn ngữ mục tiêu. Kiểm tra một câu tiếng Việt chứa cụm tiếng Anh và một đoạn tiếng Ả Rập; xác nhận cách phát âm có thể hiểu được. Thử di chuyển bàn phím đến nhãn/form và nhập nội dung RTL vào trường đã chỉ định. Không đánh giá chỉ bằng ảnh chụp: trình đọc màn hình có thể diễn giải khác với điều mắt thấy.

### Bước 5 — Thử khi tài nguyên bị chặn

Tắt JavaScript và chặn stylesheet. Một trang được khai báo tốt vẫn có thể đọc nội dung, theo dõi cấu trúc, hiểu ngôn ngữ và chiều của các vùng văn bản bằng cơ chế HTML. Nếu chỉ khi JS tải xong văn bản mới có `lang="ar"` hoặc `dir="rtl"`, hãy chuyển việc khai báo này vào HTML ban đầu ở nơi có thể.

## 10. Lỗi phổ biến và cách sửa

| Lỗi | Hệ quả có thể gặp | Cách sửa |
| --- | --- | --- |
| Bỏ `lang` trên `<html>` | Công cụ hỗ trợ thiếu ngôn ngữ gốc để chọn phát âm. | Đặt ngôn ngữ thực tế, ví dụ `lang="vi"`. |
| Có `lang="ar"` nhưng thiếu `dir="rtl"` | Dấu câu hoặc thứ tự các cụm có thể bị đặt không như mong muốn. | Khai báo chiều cơ sở theo nội dung. |
| Dùng `lang="en_US"` hoặc `lang="auto"` | Không phải thẻ ngôn ngữ BCP 47 phù hợp. | Dùng `en-US`; xác định ngôn ngữ thực thay vì trông chờ tự đoán. |
| Dùng CSS `text-align: right` để “sửa” chữ RTL | Chỉ thay vị trí khối, không cung cấp chiều cơ sở cho thuật toán BiDi. | Dùng `dir="rtl"` ở phần tử thích hợp. |
| Dùng `dir="rtl"` cho toàn trang Việt chỉ vì có một câu Ả Rập | Các vùng khác có thể hiển thị, sắp xếp và căn theo chiều sai. | Chỉ đặt `dir="rtl"` trên vùng Ả Rập. |
| Chèn tên RTL vào câu có dấu câu mà không cô lập | Dấu `:`, `-`, số thứ tự dễ xáo trộn. | Dùng `<bdi>` hoặc phần tử ngữ nghĩa có `dir` riêng. |
| Cho `dir="auto"` là bộ phát hiện ngôn ngữ | Có thể chọn chiều từ từ tiếng Anh đầu câu và không suy ra được ngôn ngữ. | Dùng `dir="auto"` chỉ để phát hiện chiều; cung cấp `lang` từ dữ liệu tin cậy. |
| Đổi `document.documentElement.lang` nhưng không đổi văn bản | Metadata và ngôn ngữ nội dung thực tế mâu thuẫn. | Cập nhật bản dịch và nhãn thực rồi khai báo ngôn ngữ tương ứng. |

## 11. Bài thực hành: trang thông báo có ba loại nội dung

**Tình huống:** Một trang quản lý giao hàng viết bằng tiếng Việt cần hiển thị (1) một thông báo tiếng Anh từ đối tác, (2) một lời nhắn tiếng Ả Rập, và (3) danh sách tên khách hàng do người dùng tự nhập, có thể gồm chữ Latin hoặc chữ Ả Rập. Trang phải hiển thị thông tin cốt lõi ngay khi CSS và JavaScript chưa tải.

**Nhiệm vụ:**

1. Tạo tài liệu HTML đầy đủ với `<html lang="vi" dir="ltr">`, `<meta charset="utf-8">`, `<title>`, `<main>` và một tiêu đề `h1`.
2. Viết thông báo đối tác bằng `lang="en"`. Viết lời nhắn tiếng Ả Rập có cả `lang="ar"` và `dir="rtl"`.
3. Tạo danh sách gồm hai tên: `An` và `أحمد`; bọc mỗi tên trong `<bdi>`, sau tên có dấu hai chấm và số lượng đơn hàng.
4. Thêm một ô nhập lời nhắn với `dir="auto"` trong trường hợp ứng dụng chưa biết người dùng sẽ nhập văn bản theo chiều nào; đặt nhãn và `name` phù hợp.
5. Mở trang và thử tắt CSS/JavaScript, quan sát dấu câu, nhập một câu LTR rồi một câu RTL; kiểm tra thuộc tính trong DevTools và chạy validator.

**Gợi ý tự đối chiếu:** Đoạn tiếng Anh cần có `lang="en"`; đoạn tiếng Ả Rập cần có **cả** `lang="ar"` và `dir="rtl"`; `<bdi>` cô lập tên không xác định hướng nhưng **không khẳng định** tên đó thuộc ngôn ngữ nào. Ô nhập `dir="auto"` tự suy chiều từ nội dung, không tự xác định ngôn ngữ và không thay thế nhãn form. Những nội dung này phải tồn tại trong HTML ban đầu; không cần JavaScript mới nhìn thấy được.

## 12. Tài liệu tra cứu

- [HTML Living Standard — ngôn ngữ nội dung và thuộc tính `lang`](https://html.spec.whatwg.org/multipage/dom.html#the-lang-and-xml:lang-attributes).
- [HTML Living Standard — thuộc tính `dir`](https://html.spec.whatwg.org/multipage/dom.html#the-dir-attribute).
- [MDN — thuộc tính `lang`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/lang).
- [MDN — thuộc tính `dir`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/dir).
- [MDN — phần tử `<bdi>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/bdi).
- [W3C Internationalization](https://www.w3.org/International/): tài nguyên về nhãn ngôn ngữ và cách xử lý nội dung đa ngôn ngữ, hai chiều.

## Ghi nhớ

**`lang` trả lời “đọc bằng ngôn ngữ nào?”, `dir` trả lời “dùng chiều cơ sở nào?”**. Đặt hai thuộc tính đúng trên `<html>` cho nội dung chính; ghi đè trên từng vùng có ngôn ngữ hoặc chiều khác; dùng `dir="auto"` và `<bdi>` cho dữ liệu chưa biết hướng. Tính đúng đắn nằm ở **ngôn ngữ và chiều thật của nội dung**, không ở tên quốc gia, kiểu căn lề CSS hay việc các chữ tình cờ trông đúng trên một trình duyệt.
