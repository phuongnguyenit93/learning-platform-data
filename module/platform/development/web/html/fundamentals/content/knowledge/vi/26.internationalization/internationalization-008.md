# Kiểm tra chuỗi dài, chữ không có khoảng trắng và nội dung dịch

Trong chương **Ngôn ngữ và quốc tế hóa** của **WEB_HTML**, một trang HTML có thể trông hoàn chỉnh với nội dung tiếng Việt nhưng bị vỡ bố cục khi chuyển sang tiếng Đức, tiếng Thái, tiếng Nhật hoặc khi người dùng nhập một đường dẫn rất dài. Vấn đề không chỉ là chữ bị tràn qua khung: nút có thể bị cắt, thông báo lỗi không đọc được, focus nằm ngoài màn hình, hoặc một phần nội dung bị ẩn đến mức người dùng không hoàn thành được tác vụ.

Quốc tế hóa (*internationalization*, thường viết tắt là **i18n**) là chuẩn bị cấu trúc và hành vi để một sản phẩm sử dụng được với nhiều ngôn ngữ, chữ viết và quy ước trình bày. Bản địa hóa (*localization*, **l10n**) là điều chỉnh nội dung cho ngôn ngữ và vùng cụ thể. Đối với HTML, hai hoạt động này gặp nhau ngay ở những chi tiết nhỏ: `lang`, `dir`, thẻ ngữ nghĩa, thứ tự DOM, tên điều khiển, CSS cho phép xuống dòng và cách ứng xử khi tài nguyên tải chậm.

Bài này tập trung vào **kiểm thử chuỗi dịch dài, văn bản có ít hoặc không có dấu cách, và giao diện với nội dung đã dịch**. Bạn sẽ học cách giữ nội dung có thể đọc, có thể thao tác bằng bàn phím và không bị che khuất, thay vì chỉ làm cho screenshot ở một ngôn ngữ trông vừa khít.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết các loại dữ liệu dễ gây tràn: bản dịch dài, từ ghép dài, URL/mã không có điểm ngắt, văn bản CJK hoặc tiếng Thái và văn bản hai chiều.
2. Dùng `<html lang="...">` và `lang` ở đoạn đổi ngôn ngữ để khai báo tiếng nói đúng cho tài liệu.
3. Phân biệt `lang` (ngôn ngữ) với `dir` (hướng chữ) và sử dụng `dir="auto"` hoặc `<bdi>` khi nội dung có hướng chưa biết.
4. Chọn CSS `overflow-wrap`, `word-break`, `hyphens`, `min-width`, `max-width` và các thuộc tính logic theo đúng nhu cầu.
5. Kiểm tra bố cục với từ không có khoảng trắng mà không tùy tiện chèn dấu cách làm sai văn bản gốc.
6. Xây dựng checklist dịch nội dung **nhìn thấy và nội dung truy cập được**, bao gồm nhãn form, `alt`, trạng thái, lỗi và tên nút.
7. Kiểm thử ở màn hình hẹp, zoom cao, chữ lớn, bàn phím, chế độ không có CSS/JavaScript và với ngôn ngữ có hướng phải-sang-trái.
8. Dùng Developer Tools để xác định phần tử gây tràn và ghi lại lỗi có thể tái hiện.
9. Giải thích vì sao số ký tự của một chuỗi không dự đoán được chính xác chiều rộng hiển thị của nó.

## 2. Chuẩn bị tư duy kiểm thử: độ dài, điểm ngắt và ngữ nghĩa

Không phải mọi văn bản dài đều gây cùng một loại lỗi:

| Dạng nội dung | Đặc điểm | Vấn đề cần tìm |
|---|---|---|
| **Nhãn dịch dài** | Cùng một hành động nhưng bản dịch nhiều từ hơn. | Nút quá hẹp, chữ bị cắt, hàng nút chồng nhau. |
| **Từ ghép dài** | Có thể là một từ rất dài, ví dụ trong tiếng Đức. | Không có điểm ngắt tự nhiên trong khung nhỏ. |
| **URL, email, mã định danh** | Chuỗi dài, ít dấu cách; có dấu gạch hoặc ký tự phân tách riêng. | Đẩy cột rộng ra, tạo cuộn ngang toàn trang. |
| **Văn bản tiếng Trung, Nhật, Hàn** | Quy tắc xuống dòng khác văn bản cách từ bằng dấu cách. | Dòng ngắt không tự nhiên, câu bị ép vào khung quá nhỏ. |
| **Tiếng Thái, Khmer, Lào** | Nhiều từ không phân tách bằng dấu cách thông thường. | Trình duyệt cần phân đoạn theo chữ viết và ngôn ngữ. |
| **Chữ Arabic/Hebrew lẫn số hoặc tiếng Latin** | Trình tự hiển thị chịu thuật toán hai chiều. | Số, dấu câu, email hoặc mã hiển thị khó hiểu. |
| **Tên người, tên tổ chức** | Độ dài và cách viết khó dự đoán. | Bảng, thẻ người dùng và lỗi form bị cắt. |
| **Ký tự ghép, emoji** | Một hình nhìn thấy có thể gồm nhiều code point. | Cắt giữa cụm ký tự, đếm độ dài sai, mất dấu/emoji. |

Mục tiêu **không phải ép mọi chữ trên thế giới có cùng độ rộng**. Mục tiêu là giao diện **thích nghi với nội dung thực tế** mà không làm mất nghĩa, khả năng nhập liệu hoặc điều hướng.

### 2.1. Cùng một ý, độ dài khác nhau

Ví dụ tên nút tiếng Việt:

```html
<button type="submit">Lưu</button>
```

Bản dịch có thể cần cụm từ dài hơn, chẳng hạn “Lưu thay đổi đối với thông tin đăng ký”. Một nút được thiết kế dựa trên đúng ba ký tự “Lưu” rất dễ bị vỡ nếu dùng kích thước cố định.

**Không đặt quy tắc rằng mọi bản dịch phải ngắn bằng tiếng nguồn.** Người dịch cần truyền đạt ý nghĩa chính xác; giao diện cần dành đủ chỗ cho những cách diễn đạt tự nhiên.

### 2.2. Không dự đoán chiều rộng bằng `string.length`

Trong JavaScript, `"..." .length` đếm các **đơn vị mã UTF-16**, không phải số ký tự người dùng nhìn thấy, số từ hoặc chiều rộng chữ. Một emoji có thể gồm nhiều code point; ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc chuỗi base + combining mark.

```js
const examples = [
  "Lưu",
  "Lưu thay đổi đối với thông tin đăng ký",
  "ภาษาไทยไม่มีช่องว่างระหว่างคำเสมอไป",
  "👩‍💻"
];

for (const value of examples) {
  console.log(value, value.length);
}
```

Dòng log **không cho biết một chuỗi sẽ chiếm bao nhiêu pixel**. Chiều rộng thật phụ thuộc font, trọng lượng, cỡ chữ, kiểu chữ, hỗ trợ glyph, dấu câu, bidi và thuật toán xuống dòng. Kiểm thử phải dựa trên **render thực tế** và việc người dùng có hoàn thành tác vụ được không.

## 3. Dữ liệu thử cần bao quát nhiều loại chuỗi

Hãy thiết lập một **bộ dữ liệu thử**, không chỉ dùng “Lorem ipsum” hoặc vài từ tiếng Anh.

| Nhóm thử | Chuỗi minh họa | Điều quan sát |
|---|---|---|
| Nhãn tiếng Việt dài | “Xem lại và xác nhận tất cả thông tin đăng ký trước khi gửi” | Nút và tiêu đề có thể xuống nhiều dòng không? |
| Từ ghép Đức | `Donaudampfschifffahrtsgesellschaftskapitän` | Có tràn card trên điện thoại không? |
| Tiếng Nhật | `入力した内容を確認してから送信してください` | Có ngắt dòng phù hợp và đọc được đầy đủ không? |
| Tiếng Trung giản thể | `请检查报名信息并确认电子邮件地址是否正确` | Cột co lại mà không che chữ không? |
| Tiếng Thái | `โปรดตรวจสอบข้อมูลการลงทะเบียนก่อนส่งแบบฟอร์ม` | Dòng ngắt theo hỗ trợ phân đoạn chữ Thái của trình duyệt không? |
| URL dài | `https://example.org/tai-lieu/chuoi-rat-dai-khong-co-khoang-trang-voi-nhieu-tham-so?token=MA_GIA_KHONG_NHAY_CAM_123456789` | Có cuộn ngang toàn trang, chữ bị cắt hoặc ngắt sai? |
| Email dài | `ten.nguoi.dung.rat.dai+du-an-html@example.org` | Ô nhập và thông báo có giữ giá trị được không? |
| Tên hai chiều | `فاطمة — HTML 101` | Thứ tự và dấu câu có dễ hiểu khi RTL không? |
| Dấu và emoji | “Học tiếng Việt: ắ, ệ, ữ — 👩‍💻” | Font fallback, dấu và emoji có bị cắt không? |

Các chuỗi trên là **dữ liệu kiểm thử**, không phải một bộ bản dịch chính thức. Không suy ra độ đúng ngôn ngữ/chuyên ngành của bản dịch chỉ vì chuỗi hiển thị tốt.

### 3.1. Kiểm thử chuỗi có ý nghĩa, không chỉ chuỗi ngẫu nhiên

Một chuỗi 100 chữ `a` liên tiếp giúp kiểm tra khả năng xử lý **không có điểm ngắt**; nó không chứng minh giao diện hỗ trợ tốt tiếng Nhật hoặc tiếng Thái. Ngược lại, một câu CJK dài có thể có các vị trí ngắt dòng tự nhiên theo quy tắc ngôn ngữ, dù **không có dấu cách**.

Dùng **cả dữ liệu cực đoan và văn bản tự nhiên**:

```text
A — Dữ liệu kỹ thuật:
aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa

B — Văn bản ngôn ngữ:
入力した内容を確認してから送信してください

C — Tên / mã / URL:
https://example.org/downloads/course/html/fundamentals/2026/section-very-long-name
```

Nếu chỉ thử A, bạn biết một chuỗi không có điểm ngắt sẽ ra sao; nhưng chưa biết độ đúng của chữ viết hoặc tính dễ đọc của câu dịch.

## 4. Khai báo ngôn ngữ và mã hóa ngay trong HTML

### 4.1. `lang` của tài liệu

Một trang tiếng Việt nên khai báo ngôn ngữ chính và charset:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kiểm thử nội dung đa ngôn ngữ</title>
</head>
<body>
  <main>
    <h1>Hướng dẫn kiểm thử giao diện</h1>
  </main>
</body>
</html>
```

- `lang="vi"` cho biết **ngôn ngữ mặc định của tài liệu**; công nghệ hỗ trợ có thể dùng để chọn quy tắc phát âm, từ điển và xử lý ngôn ngữ.
- `<meta charset="utf-8">` khai báo mã hóa Unicode thông dụng; server cũng nên trả charset nhất quán. Nếu chữ bị lỗi thành ký tự thay thế, cần kiểm tra chuỗi từ lưu trữ, HTTP, HTML và font.
- `viewport` giúp trình duyệt di động trình bày kích thước phù hợp; nó **không tự sửa** CSS có chiều rộng cố định hoặc nội dung dài.

Không dùng `lang="en"` chỉ vì tên thẻ và mã nguồn HTML viết bằng tiếng Anh. Giá trị `lang` phản ánh **ngôn ngữ của nội dung**.

### 4.2. Đánh dấu các đoạn đổi ngôn ngữ

```html
<p>
  Ví dụ từ ghép tiếng Đức:
  <span lang="de">Donaudampfschifffahrtsgesellschaftskapitän</span>.
</p>

<p lang="ja">入力した内容を確認してから送信してください</p>

<p lang="th">โปรดตรวจสอบข้อมูลการลงทะเบียนก่อนส่งแบบฟอร์ม</p>
```

Một phần tử có `lang` riêng sẽ **ghi đè ngôn ngữ kế thừa** cho nội dung bên trong. Điều này hữu ích với trình đọc màn hình, CSS `:lang()` và một số cơ chế ngắt dòng/ngắt từ.

Không cần gắn `lang` lại cho từng từ tiếng Việt trong một trang đã có `<html lang="vi">`; tập trung đánh dấu **đoạn có ngôn ngữ khác** và các vùng được bản địa hóa.

### 4.3. `lang` không đồng nghĩa `dir`

- `lang` mô tả **ngôn ngữ** của nội dung.
- `dir` mô tả **hướng nền của văn bản**: thường `ltr`, `rtl` hoặc `auto` cho một số phần tử.
- Tiếng Việt, tiếng Đức, tiếng Thái, tiếng Nhật, tiếng Trung thường trình bày theo hướng dòng cơ bản trái-sang-phải trong ví dụ HTML ngang thông dụng.
- Tiếng Arabic và Hebrew thường cần vùng cơ sở **phải-sang-trái**.

```html
<section lang="ar" dir="rtl">
  <h2>معلومات التسجيل</h2>
  <p>يرجى مراجعة بيانات التسجيل قبل الإرسال.</p>
</section>
```

Chỉ đặt `lang="ar"` mà không xét hướng chữ không phải lúc nào cũng đủ để bố cục, dấu câu và trường nhập đạt ý định. Chi tiết bidi ở mục 9.

## 5. Cho phép bố cục co giãn trước khi xử lý chuỗi dài

Cách sửa đầu tiên thường **không phải cắt chữ**, mà là bỏ những giới hạn quá cứng của bố cục.

### 5.1. Tránh chiều rộng hoặc chiều cao cố định cho vùng văn bản

Mẫu dễ hỏng:

```css
/* Dễ cắt bản dịch dài và nội dung khi zoom */
.action {
  width: 110px;
  height: 32px;
  white-space: nowrap;
  overflow: hidden;
}
```

Mẫu linh hoạt hơn:

```css
.action {
  box-sizing: border-box;
  max-inline-size: 100%;
  min-block-size: 2.75rem;
  padding-block: 0.65rem;
  padding-inline: 1rem;
  white-space: normal;
  line-height: 1.4;
  overflow-wrap: anywhere;
  font: inherit;
}
```

Đoạn sau cho phép nút **cao lên khi nhãn nhiều dòng**. `max-inline-size` và các thuộc tính logic sẽ được giải thích ở phần sau. `overflow-wrap: anywhere` là phương án bảo vệ trước chuỗi thật sự không có điểm ngắt; không nên áp dụng máy móc cho mọi nội dung dài nếu chữ có thể ngắt tự nhiên.

### 5.2. Giới hạn vùng, không giới hạn số dòng

```css
.card {
  box-sizing: border-box;
  inline-size: 100%;
  max-inline-size: 38rem;
  padding: 1rem;
  border: 1px solid #8793a5;
}

.card__title,
.card__description {
  margin-block: 0 0.75rem;
  overflow-wrap: anywhere;
}
```

Một card có chiều rộng tối đa phù hợp có thể **tăng chiều cao** theo nội dung. Điều này tốt hơn đặt `height: 100px` rồi cắt những bản dịch dài. Khi văn bản quan trọng bị giới hạn số dòng bằng `line-clamp` hoặc `text-overflow: ellipsis`, người dùng có thể mất hướng dẫn, tên trường hoặc lỗi.

Dùng rút gọn với thông tin **thực sự không thiết yếu** và cung cấp cách đọc đầy đủ nếu cần; đừng rút gọn các hướng dẫn phải đọc trước khi gửi form.

### 5.3. Flexbox và Grid có thể giữ kích thước tối thiểu quá lớn

Ngay cả khi vùng có `width: 100%`, một phần tử con trong Flex/Grid có thể **không co xuống đủ nhỏ** vì kích thước tối thiểu tự động. Điều này thường xảy ra khi chứa URL hoặc từ ghép dài.

```html
<div class="resource">
  <span class="resource__icon" aria-hidden="true">📄</span>
  <p class="resource__text">
    https://example.org/this-is-a-very-long-resource-path-without-spaces
  </p>
</div>
```
```css
.resource {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  max-width: 100%;
}

.resource__icon {
  flex: none;
}

.resource__text {
  flex: 1 1 auto;
  min-width: 0;          /* Cho phép flex item co nhỏ */
  overflow-wrap: anywhere;
  margin: 0;
}
```

Nếu thiếu `min-width: 0` và quy tắc ngắt chữ phù hợp, mục văn bản có thể đẩy card hoặc toàn trang rộng ra. Với Grid, cũng có thể dùng track `minmax(0, 1fr)` khi cần cho phép cột co.

```css
.resource-grid {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0.75rem;
}
```

**Lưu ý:** `min-width: 0` chỉ giải quyết ràng buộc kích thước; nó **không tự ngắt** một URL dài. Cần phối hợp với `overflow-wrap` hoặc cấu trúc phù hợp.

## 6. Chọn thuộc tính CSS ngắt dòng đúng mục đích

### 6.1. `overflow-wrap: anywhere` cho chuỗi không thể ngắt

```css
.unbroken-text {
  overflow-wrap: anywhere;
  word-break: normal;
}
```

`overflow-wrap: anywhere` cho phép trình duyệt tạo điểm ngắt **khẩn cấp** trong chuỗi dài nếu không có điểm ngắt bình thường đủ để tránh tràn. Các điểm ngắt này được tính đến trong tính toán kích thước tối thiểu nội tại, điều hữu ích với Flex/Grid.

Ưu tiên áp dụng cho các vùng có thể chứa:

- URL hiển thị đầy đủ.
- Tên tài liệu/mã dài không có khoảng trắng.
- Nội dung do người dùng tạo, độ dài khó dự đoán.
- Một số từ ghép rất dài trong khung hẹp.

Không phải lời khuyên “bẻ bất cứ từ nào tùy ý” cho mọi loại văn bản. Nếu font và thuật toán ngắt dòng thông thường đã xử lý tốt, trình duyệt có thể giữ các điểm ngắt tự nhiên.

### 6.2. Phân biệt `overflow-wrap` với `word-break`

| Thuộc tính | Mục đích thường gặp | Thận trọng |
|---|---|---|
| `overflow-wrap: normal` | Dùng các điểm ngắt bình thường. | Chuỗi rất dài không có điểm ngắt có thể tràn. |
| `overflow-wrap: anywhere` | Cho phép điểm ngắt khẩn cấp khi cần. | Nên giới hạn ở vùng có chuỗi khó ngắt. |
| `overflow-wrap: break-word` | Cũng cho phép ngắt khẩn cấp khi cần. | Khác `anywhere` ở cách tính kích thước nội tại tối thiểu. |
| `word-break: normal` | Theo quy tắc ngắt từ/chữ thông thường. | Thường là mặc định tốt cho nội dung đa ngôn ngữ. |
| `word-break: break-all` | Cho phép bẻ dòng rất mạnh ở nhiều ranh giới ký tự. | Có thể làm từ bị tách khó đọc; **không** nên dùng như cách sửa toàn trang. |
| `word-break: keep-all` | Hạn chế ngắt giữa một số ký tự CJK. | Có thể gây tràn trong khung hẹp. |
| `hyphens: auto` | Cho phép ngắt có dấu nối theo quy tắc ngôn ngữ khi hỗ trợ. | Cần `lang` phù hợp và từ điển/hỗ trợ trình duyệt. |

Ví dụ sửa một đoạn CSS gây khó đọc:

```css
/* Không nên đặt trên toàn bộ tài liệu mà không có lý do */
body {
  word-break: break-all;
}

/* Thường tốt hơn: giữ quy tắc bình thường, ngắt khẩn cấp có chọn lọc */
.article {
  word-break: normal;
}

.article__url,
.article__long-id {
  overflow-wrap: anywhere;
}
```

`word-break: break-all` có thể phá nhịp đọc các từ Latin hoặc từ ghép, làm giao diện khó đọc dù không còn tràn. Một bản sửa đạt yêu cầu phải giải quyết **cả tràn bố cục lẫn khả năng đọc**.

### 6.3. `hyphens: auto` cho từ có thể gạch nối

```html
<p lang="de" class="german-word">
  Donaudampfschifffahrtsgesellschaftskapitän
</p>
```
```css
.german-word {
  hyphens: auto;
  overflow-wrap: anywhere;
}
```

Trình duyệt **có thể** dùng quy tắc gạch nối cho ngôn ngữ phù hợp. Kết quả phụ thuộc khả năng hỗ trợ và từ điển; `hyphens: auto` **không bảo đảm mọi từ đều được gạch nối đẹp**. `overflow-wrap: anywhere` vẫn là phương án chống tràn khi không có gạch nối tự động.

Không dùng gạch nối tùy tiện trong **mã đơn hàng, email hoặc URL**; việc thêm dấu nối nhìn thấy có thể gây nhầm lẫn về dữ liệu cần sao chép.

### 6.4. `<wbr>` ở vị trí ngắt do tác giả chọn

Với một chuỗi kỹ thuật có điểm tách an toàn, bạn có thể thêm cơ hội ngắt bằng `<wbr>`:

```html
<p>
  Mã tham chiếu:
  HTML-FOUNDATIONS<wbr>-INTERNATIONALIZATION<wbr>-008
</p>
```

`<wbr>` tạo một **cơ hội ngắt dòng** mà không thêm từ mới vào nội dung. Nó phù hợp khi người viết thực sự kiểm soát chuỗi và biết ranh giới hữu ích.

Tuy nhiên, đừng chèn `<wbr>` vào một bản dịch do dịch vụ tạo ra bằng cách tùy ý cắt sau mỗi N ký tự: cách cắt đó có thể chia sai cụm chữ hoặc từ. Với dữ liệu không dự đoán được, CSS ngắt khẩn cấp thường hợp lý hơn.

### 6.5. `white-space: nowrap` và ellipsis không phải cách sửa i18n

```css
/* Rủi ro với nhãn và thông báo quan trọng */
.error-message {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
```

Dòng lỗi “Email chưa đúng định dạng. Hãy nhập lại địa chỉ mà bạn có thể truy cập” có thể chỉ còn “Email chưa đúng…” ở màn hình hẹp. Người dùng mất cách sửa.

Thay bằng:

```css
.error-message {
  white-space: normal;
  overflow-wrap: anywhere;
}
```

Nếu nội dung là **mã nguồn có khoảng trắng quan trọng** trong `<pre>` hoặc một bảng rộng có nhu cầu bảo toàn cấu trúc, vùng cuộn ngang có thể hợp lý. Nhưng cần bảo đảm người dùng bàn phím tiếp cận được vùng cuộn và không mất nội dung chính của tác vụ.

## 7. Chữ không có khoảng trắng: không thể coi như một từ Latin khổng lồ

### 7.1. CJK có quy tắc xuống dòng riêng

Tiếng Trung, tiếng Nhật và tiếng Hàn được gọi chung trong nhiều ngữ cảnh là **CJK**. Một câu không có dấu cách như:

```html
<p lang="ja">
  入力した内容を確認してから送信してください
</p>

<p lang="zh-Hans">
  请检查报名信息并确认电子邮件地址是否正确
</p>
```

không tương đương một ID ASCII liên tiếp. Trình duyệt có **quy tắc ngắt dòng theo chữ viết, dấu câu và thuộc tính CSS**. Nếu tự động chèn dấu cách sau mọi ký tự, nội dung có thể đổi nhịp đọc hoặc làm sai cách viết tự nhiên.

Cách bắt đầu hợp lý:

```css
.translated-copy {
  white-space: normal;
  word-break: normal;
  overflow-wrap: anywhere; /* Dự phòng cho trường hợp thật sự không thể ngắt */
}
```

Hãy kiểm tra **kết quả thực tế của câu ngôn ngữ đó**. Một đoạn CJK có thể xuống dòng tốt mặc định, trong khi một URL chen giữa câu lại cần xử lý riêng.

### 7.2. Tiếng Thái, Khmer và Lào không luôn dùng dấu cách giữa từ

Ví dụ tiếng Thái:

```html
<p lang="th">
  โปรดตรวจสอบข้อมูลการลงทะเบียนก่อนส่งแบบฟอร์ม
</p>
```

Ở một số hệ chữ này, ranh giới từ không được đánh dấu bằng khoảng trắng kiểu Latin. Trình duyệt có thể dựa vào quy tắc và **phân đoạn từ theo từ điển/triển khai** để quyết định chỗ ngắt.

Cần:

- Khai báo `lang` chính xác.
- Dùng font có glyph và dấu phù hợp.
- Tránh CSS ép `white-space: nowrap` hoặc `word-break: keep-all` vô cớ.
- Kiểm thử trong **các trình duyệt mục tiêu**, vì khả năng phân đoạn có thể khác.
- Nhờ người biết ngôn ngữ đánh giá **điểm ngắt tự nhiên**, không chỉ nhìn thấy “không bị tràn”.

**Không** coi “chèn một dấu cách giữa mọi ký tự” là giải pháp quốc tế hóa. Nó có thể làm sai văn bản, gây khó đọc và ảnh hưởng sao chép/tìm kiếm.

### 7.3. Kiểm tra dấu tiếng Việt và ký tự tổ hợp

Tiếng Việt có nhiều dấu và có thể gặp văn bản được mã hóa bằng dạng Unicode kết hợp khác nhau. Để tránh chữ bị cắt:

```css
.text-content {
  line-height: 1.5;
  height: auto;
  overflow: visible;
}
```

Không đặt chiều cao dòng quá thấp hoặc khung có chiều cao cứng chỉ vừa một kiểu font. Font fallback khi glyph không có cũng có thể làm dấu, chữ và khoảng cách thay đổi.

Nếu JavaScript cần xử lý chuỗi, tránh tự cắt chuỗi bằng `slice(0, N)` rồi cho rằng sẽ không bao giờ cắt giữa một cụm ký tự người dùng nhìn thấy. Trong các tác vụ xử lý văn bản phức tạp, có thể nghiên cứu **grapheme segmentation** (ví dụ `Intl.Segmenter` khi môi trường hỗ trợ), nhưng đó **không thay thế** kiểm thử render và ngôn ngữ thật.

## 8. Nội dung dịch phải đủ ở cả phần nhìn thấy và phần trợ năng

Một giao diện có thể đã dịch tiêu đề và nút nhưng vẫn chứa nhiều chuỗi **cố định bằng tiếng nguồn**.

### 8.1. Danh sách vùng cần kiểm thử dịch

| Nhóm nội dung | Ví dụ | Vì sao quan trọng? |
|---|---|---|
| Tiêu đề/đoạn văn | `<h1>`, `<p>` | Người dùng hiểu nội dung chính. |
| Liên kết/nút | “Gửi”, “Quay lại”, “Xem chi tiết” | Biết thao tác và đích đến. |
| Nhãn biểu mẫu | `<label>`, `<legend>` | Biết đang nhập và chọn gì. |
| Hướng dẫn | Văn bản dưới input, mô tả ràng buộc | Giúp nhập đúng. |
| Lỗi/xác nhận | “Email chưa hợp lệ”, “Đã tiếp nhận” | Giúp sửa lỗi và biết kết quả. |
| Tên truy cập | `aria-label`, `aria-labelledby` qua nội dung được tham chiếu | Trình đọc màn hình nhận tên đúng. |
| Mô tả trợ năng | `aria-describedby`, `alt` của ảnh mang thông tin | Không bỏ sót thông tin mà người khác nhìn thấy. |
| Tên vùng điều hướng | `<nav aria-label="...">` | Phân biệt menu chính, breadcrumb và phân trang. |
| Placeholder/title | Gợi ý định dạng, chú thích bổ sung | Không để chuỗi tiếng nguồn khó hiểu. |
| Metadata nhìn thấy ở trình duyệt | `<title>` | Xác định trang trong tab và lịch sử. |
| Giá trị hiển thị | Ngày, giờ, số, đơn vị, tiền tệ | Quy ước địa phương có thể khác. |

Không nên bỏ qua **nội dung chỉ công nghệ hỗ trợ nhận được**. Một nút hiển thị “Đóng” nhưng có `aria-label="Close dialog"` vẫn có tên truy cập tiếng Anh. Lỗi này không thể phát hiện chỉ bằng screenshot.

### 8.2. Nhãn hiển thị và tên truy cập phải nhất quán

```html
<!-- Chưa tốt: chữ nhìn thấy tiếng Việt, aria-label tiếng Anh -->
<button type="button" aria-label="Save changes">
  Lưu thay đổi
</button>

<!-- Tốt: dùng chính chữ nhìn thấy làm tên khi đủ rõ -->
<button type="button">
  Lưu thay đổi
</button>
```

Nếu cần `aria-label` cho nút chỉ có biểu tượng:

```html
<button type="button" aria-label="Đóng hộp thoại">
  <span aria-hidden="true">×</span>
</button>
```

Chuỗi `aria-label` cũng cần đi qua hệ thống dịch; không thể chỉ dịch icon tooltip. Khi một nút có nhãn nhìn thấy, tên truy cập nên **chứa nhãn đó** để hỗ trợ công cụ điều khiển bằng giọng nói.

### 8.3. Đừng ghép câu dịch từ nhiều mảnh theo trật tự tiếng nguồn

Cách dễ lỗi:

```js
// Cách ghép cứng trật tự có thể sai khi dịch:
const message = "Bạn có " + count + " bài học chưa hoàn thành";
```

Các ngôn ngữ có thể có trật tự từ, quy tắc số nhiều hoặc cách chia từ khác nhau. Nên đưa **cả thông điệp** vào hệ thống bản địa hóa có khả năng xử lý biến/số nhiều theo ngôn ngữ, thay vì giả định mọi ngôn ngữ đặt con số ở cùng vị trí.

Ví dụ ý tưởng cấu trúc thông điệp:

```text
Khóa thông điệp: pendingLessons
Dữ liệu: count = 3

Người dịch nhận toàn bộ ý nghĩa của thông điệp,
có thể đặt biến {count} theo trật tự phù hợp
và xử lý các dạng số nhiều theo quy tắc địa phương.
```

Đoạn này mô tả **yêu cầu nội dung**, không phải một API dịch chuẩn có sẵn trong HTML. HTML không tự cung cấp hệ thống dịch thông điệp hoặc quy tắc số nhiều.

### 8.4. Các giá trị kỹ thuật cần giữ chính xác

Không phải mọi chuỗi đều nên “dịch theo ngôn ngữ”:

- `name` của trường, `id` và đường dẫn API thường là **định danh kỹ thuật**.
- URL hoặc email cần giữ nội dung chính xác nếu người dùng phải sao chép.
- Mã khóa học, số đơn hàng, token minh họa hoặc từ khóa của cú pháp HTML không nên tùy tiện biến đổi.
- `datetime` của `<time>` dùng giá trị máy đọc; phần văn bản **hiển thị** có thể được bản địa hóa.

```html
<p>
  Ngày học:
  <time datetime="2026-12-16">16/12/2026</time>
</p>
```

Ngày chỉ minh họa cho định dạng; nếu làm trang hiển thị ngày hiện tại, phải lấy dữ liệu thực tế và xác định vùng thời gian thích hợp. Không trộn dữ liệu máy đọc với văn bản dịch bằng cách sửa một cách ngẫu nhiên.

## 9. Nội dung hai chiều: RTL, email và mã Latin

Một đoạn tiếng Arabic/Hebrew có thể hiển thị cùng email, ngày tháng hoặc nhãn sản phẩm tiếng Latin. Khi hai hướng chữ tồn tại trong một dòng, **dấu câu và thứ tự hiển thị** có thể khó đoán nếu không xác định hướng cơ sở và cách cô lập chuỗi.

### 9.1. Xác định hướng ở vùng có ngôn ngữ RTL

```html
<section lang="ar" dir="rtl">
  <h2>معلومات التسجيل</h2>
  <p>يرجى مراجعة بيانات التسجيل قبل الإرسال.</p>
</section>
```

- `lang="ar"` giúp khai báo ngôn ngữ.
- `dir="rtl"` xác định hướng cơ sở của nội dung.
- Việc căn lề nên ưu tiên thuộc tính CSS logic như `text-align: start`, không gắn mặc định “mọi đoạn văn căn trái”.

### 9.2. `dir="auto"` và `<bdi>` cho nội dung chưa biết hướng

Khi hiển thị tên người dùng do họ nhập, hướng chữ có thể chưa biết:

```html
<p>
  Người gửi:
  <bdi>فاطمة</bdi>
  — mã khóa học: <bdi>HTML-101</bdi>
</p>
```

`<bdi>` giúp **cô lập hướng** của nội dung bên trong khỏi văn bản xung quanh trong những ngữ cảnh cần thiết. Đối với vùng nội dung độc lập, có thể dùng `dir="auto"`:

```html
<p>
  Nội dung người dùng:
  <span dir="auto">فاطمة — HTML 101</span>
</p>
```

`dir="auto"` dùng các quy tắc xác định hướng dựa trên nội dung, thường từ ký tự mạnh đầu tiên; không phải lúc nào cũng phù hợp nếu chuỗi bắt đầu bằng số hoặc ký hiệu. Với **URL, mã, số điện thoại và email** trong giao diện RTL, cân nhắc cô lập/hướng thích hợp và kiểm thử trực tiếp.

### 9.3. Dùng thuộc tính CSS logic

Thay vì:

```css
/* Phụ thuộc hướng trái/phải */
.card {
  margin-left: 1rem;
  padding-right: 1rem;
  text-align: left;
}
```

Có thể dùng:

```css
.card {
  margin-inline-start: 1rem;
  padding-inline-end: 1rem;
  text-align: start;
}
```

Các thuộc tính logic hoạt động theo hướng/trục chữ và giúp bố cục thích nghi hơn. Tuy nhiên, chúng **không tự đảo đúng mọi icon**, thứ tự đọc hoặc tương tác. Các mũi tên định hướng, breadcrumbs và thành phần có hình học đặc biệt cần được kiểm tra với người dùng RTL thực tế.

## 10. Ví dụ hoàn chỉnh: trang kiểm thử i18n có thể mở trực tiếp

Ví dụ dưới đây dùng nội dung mẫu tiếng Việt, Đức, Nhật, Thái và Arabic. **Đây là trang kiểm thử kỹ thuật, không phải sản phẩm đã được biên dịch đầy đủ.** Các nhãn thử nhiều ngôn ngữ nhằm làm lộ vấn đề bố cục. Khi đưa thành sản phẩm thực, hãy có bản dịch đúng ngữ cảnh và do người hiểu ngôn ngữ xác nhận.

Trang không cần JavaScript để **đọc nội dung, sử dụng form và mở phần hướng dẫn**. Đường dẫn `/lien-he/gui-yeu-cau` là endpoint minh họa; gửi thành công yêu cầu có server xử lý.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kiểm thử giao diện đa ngôn ngữ</title>
  <style>
    *, *::before, *::after {
      box-sizing: border-box;
    }

    body {
      margin: 0;
      font: 1rem/1.5 system-ui, sans-serif;
      color: #182338;
      background: #fff;
    }

    main {
      max-inline-size: 72rem;
      margin-inline: auto;
      padding: 1rem;
    }

    .cards {
      display: grid;
      grid-template-columns: repeat(
        auto-fit,
        minmax(min(100%, 18rem), 1fr)
      );
      gap: 1rem;
    }

    .card {
      min-inline-size: 0;
      border: 1px solid #8090a5;
      border-radius: 0.5rem;
      padding: 1rem;
    }

    .card h2,
    .card p {
      overflow-wrap: anywhere;
      word-break: normal;
    }

    .card h2 {
      margin-block: 0 0.75rem;
    }

    .long-token {
      overflow-wrap: anywhere;
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin-block: 1rem;
    }

    button {
      font: inherit;
      max-inline-size: 100%;
      min-block-size: 2.75rem;
      padding-block: 0.6rem;
      padding-inline: 1rem;
      white-space: normal;
      overflow-wrap: anywhere;
    }

    .field {
      display: grid;
      gap: 0.35rem;
      margin-block: 1rem;
      min-inline-size: 0;
    }

    .field input,
    .field textarea {
      font: inherit;
      inline-size: 100%;
      min-inline-size: 0;
      padding: 0.65rem;
    }

    .field textarea {
      min-block-size: 7rem;
      resize: vertical;
    }

    a:focus-visible,
    button:focus-visible,
    input:focus-visible,
    textarea:focus-visible,
    summary:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Kiểm thử nội dung dài và đa ngôn ngữ</h1>
    <p>
      Thu nhỏ cửa sổ và phóng to văn bản để quan sát
      bố cục khi chuỗi không có độ dài cố định.
    </p>

    <section aria-labelledby="content-cases">
      <h2 id="content-cases">Các mẫu văn bản</h2>

      <div class="cards">
        <article class="card" lang="vi">
          <h2>Tiếng Việt: nhãn dài</h2>
          <p>
            Xem lại và xác nhận tất cả thông tin đăng ký
            trước khi gửi yêu cầu hỗ trợ đến bộ phận quản lý.
          </p>
        </article>

        <article class="card" lang="de">
          <h2>Deutsch: langes Wort</h2>
          <p>Donaudampfschifffahrtsgesellschaftskapitän</p>
        </article>

        <article class="card" lang="ja">
          <h2>日本語</h2>
          <p>入力した内容を確認してから送信してください</p>
        </article>

        <article class="card" lang="th">
          <h2>ภาษาไทย</h2>
          <p>โปรดตรวจสอบข้อมูลการลงทะเบียนก่อนส่งแบบฟอร์ม</p>
        </article>

        <article class="card" lang="ar" dir="rtl">
          <h2>معلومات التسجيل</h2>
          <p>يرجى مراجعة بيانات التسجيل قبل الإرسال.</p>
          <p>رمز الدورة: <bdi>HTML-101</bdi></p>
        </article>
      </div>
    </section>

    <section aria-labelledby="url-test">
      <h2 id="url-test">URL dài</h2>
      <p class="long-token">
        https://example.org/tai-lieu/html/fundamentals/chuoi-rat-dai-khong-co-khoang-trang-de-kiem-tra-gioi-han
      </p>
    </section>

    <section aria-labelledby="form-test">
      <h2 id="form-test">Biểu mẫu thử nhãn dài</h2>

      <form action="/lien-he/gui-yeu-cau" method="post">
        <div class="field">
          <label for="contact-email">
            Địa chỉ email mà bạn muốn nhận phản hồi
            về yêu cầu hỗ trợ đã gửi (bắt buộc)
          </label>
          <input
            id="contact-email"
            name="email"
            type="email"
            autocomplete="email"
            required>
        </div>

        <div class="field">
          <label for="message">Nội dung cần hỗ trợ</label>
          <textarea
            id="message"
            name="message"
            aria-describedby="message-help"
            required></textarea>
          <p id="message-help">
            Mô tả vấn đề và các bước đã thử.
            Không gửi mật khẩu hoặc mã xác thực.
          </p>
        </div>

        <div class="actions">
          <button type="submit">
            Xem lại và gửi thông tin yêu cầu hỗ trợ
          </button>
        </div>
      </form>
    </section>

    <details>
      <summary>
        Cách kiểm tra giao diện khi tăng kích thước chữ
        hoặc chuyển sang ngôn ngữ khác
      </summary>
      <p>
        Thu nhỏ viewport, phóng to trang,
        dùng Tab để đi qua điều khiển và kiểm tra
        không có văn bản quan trọng nào bị cắt.
      </p>
    </details>
  </main>
</body>
</html>
```

### 10.1. Những điều mẫu này minh họa

1. Các thẻ có `lang` theo ngôn ngữ thực của nội dung; vùng Arabic còn có `dir="rtl"`.
2. Grid dùng `minmax(min(100%, 18rem), 1fr)` để card có thể co xuống theo vùng chứa, tránh min track lớn hơn viewport nhỏ.
3. `min-inline-size: 0` giúp phần tử bên trong bố cục co hợp lý.
4. Nội dung được phép **tăng chiều cao**, không bị giới hạn một số dòng cố định.
5. Các phần tử chứa chuỗi dài dùng `overflow-wrap: anywhere` nhằm chống tràn khi cần.
6. Các nút có thể xuống nhiều dòng, còn focus được đánh dấu rõ ràng.
7. Nhãn form là văn bản **hiển thị độc lập**, không bị rút gọn thành placeholder.
8. `<details>`/`<summary>` cung cấp cách mở hướng dẫn native bằng bàn phím.
9. Nội dung chính không cần JavaScript; khi CSS không tải, cấu trúc và thứ tự đọc vẫn có nghĩa.

### 10.2. Một giới hạn của trang mẫu

Trong ví dụ hoàn chỉnh, chuỗi URL bên trong `.long-token` được giữ **trên một dòng liên tục** để không vô tình thêm khoảng trắng giữa các phần của URL. Khi thay dữ liệu kiểm thử, hãy bảo đảm vẫn dán **toàn bộ chuỗi không có khoảng trắng** hoặc gán bằng `textContent` trong môi trường thử nghiệm. Đừng làm mất đặc điểm “khó ngắt” của dữ liệu chỉ để mã HTML trông dễ đọc hơn.

Ví dụ chuỗi liền:

```html
<p class="long-token">https://example.org/tai-lieu/html/fundamentals/chuoi-rat-dai-khong-co-khoang-trang-de-kiem-tra-gioi-han</p>
```

Các đường dẫn và email trong bài chỉ là dữ liệu minh họa. Không dùng token thực, ID bí mật hay thông tin cá nhân thật khi chia sẻ screenshot hoặc Network log.

## 11. Thiết kế để hoạt động ở viewport hẹp, zoom lớn và cỡ chữ khác nhau

### 11.1. Bài kiểm thử tối thiểu

Một giao diện nên được thử ít nhất tại các điều kiện:

| Điều kiện | Nội dung cần quan sát |
|---|---|
| Viewport desktop rộng | Bố cục chuẩn, không có chữ bị che và tên điều khiển đầy đủ. |
| Viewport tablet hẹp | Card hoặc hàng nút có xuống dòng thay vì chồng nhau không? |
| Viewport tương đương **320 CSS px** | Tác vụ và thông tin chính có dùng được mà không cuộn ngang toàn trang không? |
| Zoom tới **200%** | Nhãn, nút, lỗi và vùng focus có bị cắt không? |
| Zoom tới **400%** trong môi trường kiểm thử phù hợp | Nội dung có reflow, không cần cuộn theo hai chiều cho tác vụ văn bản thông thường không? |
| Tăng text spacing | Chữ có đủ chỗ theo line-height và spacing thay đổi không? |
| Dùng font fallback | Dấu tiếng Việt, ký tự CJK, Thai hoặc Arabic còn hiển thị được không? |
| Chuyển hướng RTL | Bố cục và thứ tự thông tin có hợp lý không? |
| Tắt CSS/JavaScript | Nội dung thiết yếu và form vẫn có cấu trúc có nghĩa không? |

Tiêu chí **WCAG Reflow (1.4.10)** thường được kiểm thử với chiều rộng tương đương **320 CSS px** đối với nội dung cuộn dọc thông thường, chẳng hạn khi phóng to tới 400% trong cấu hình viewport thích hợp. Không cần áp một ngưỡng tùy tiện cho mọi loại nội dung: bảng dữ liệu rộng, hình ảnh cần hai chiều hoặc vùng mã có thể thuộc những trường hợp cần xem xét riêng. Điều phải bảo đảm là **nội dung và chức năng thiết yếu không mất**.

### 11.2. Cách dùng Developer Tools

1. Mở trang thử trong trình duyệt mục tiêu.
2. Bật chế độ responsive/device toolbar, chọn một chiều rộng nhỏ và quan sát cả chiều **cuộn ngang**.
3. Chuyển giữa các chuỗi tiếng Việt, tiếng Đức, Nhật, Thái hoặc Arabic trong dữ liệu thử.
4. Phóng to trình duyệt; đừng chỉ giảm width bằng CSS, vì zoom có thể tác động cỡ font, viewport và điều khiển khác nhau.
5. Dùng Tab/Shift+Tab đến các liên kết và nút: focus có bị đẩy ra ngoài vùng nhìn thấy không?
6. Thử với trường email, textarea và một thông báo lỗi dài; người dùng có đọc đủ lời hướng dẫn để sửa không?
7. Tắt CSS; nếu nội dung vẫn đọc theo thứ tự logic, HTML nền đã hỗ trợ khả năng phục hồi tốt hơn.
8. Tắt JavaScript; nếu nội dung quan trọng chỉ xuất hiện sau khi fetch bản dịch, cần phương án hiển thị hoặc lỗi phù hợp.

### 11.3. Kiểm thử text spacing

Khi người dùng thay đổi khoảng cách dòng, chữ hoặc từ bằng công cụ trình duyệt/stylesheet tùy chọn, một giao diện có **chiều cao cố định** dễ làm dòng sau chồng lên dòng trước.

Kiểm tra:

- Chữ không bị cắt phía trên/dưới.
- Nút đủ cao khi nhãn tách nhiều dòng.
- Văn bản trong `label` không chồng lên input.
- Lỗi và hướng dẫn không bị phủ bởi nội dung tiếp theo.
- Hàng nút có thể chuyển dòng hoặc xếp dọc khi cần.

Đừng coi screenshot đẹp ở font mặc định là bằng chứng giao diện chịu được thay đổi khoảng cách chữ.

## 12. Kiểm tra DOM và CSS bằng Console

### 12.1. Phát hiện tràn ngang ở mức tài liệu

```js
const root = document.scrollingElement;

console.log({
  scrollWidth: root.scrollWidth,
  clientWidth: root.clientWidth,
  horizontalOverflow: root.scrollWidth > root.clientWidth
});
```

Nếu `horizontalOverflow` là `true`, trang có nội dung rộng hơn vùng cuộn đang xét. Nhưng **không phải mọi cuộn ngang đều là lỗi**: một vùng bảng rộng có thể được thiết kế cuộn riêng. Cần xác định **phần tử nào gây tràn ngoài ý muốn** và có mất nội dung hoặc chức năng không.

### 12.2. Tìm các phần tử vượt khỏi viewport

```js
const viewportWidth = document.documentElement.clientWidth;

const candidates = [...document.body.querySelectorAll("*")]
  .filter(element => {
    const rect = element.getBoundingClientRect();
    return rect.width > 0 &&
      (rect.right > viewportWidth + 1 || rect.left < -1);
  });

console.table(candidates.slice(0, 30).map(element => ({
  tag: element.tagName.toLowerCase(),
  className: String(element.className).slice(0, 50),
  text: element.textContent.trim().slice(0, 60)
})));
```

Đây là **công cụ tìm nghi phạm**, không phải bộ kiểm thử kết luận. Vùng nằm ngoài viewport có thể là điều hướng được bố trí có chủ đích, tooltip đang ẩn, phần tử biến đổi bằng transform, vùng RTL hoặc scroll container riêng. Hãy kiểm tra bằng Elements và thao tác người dùng trước khi sửa.

### 12.3. Xem kiểu ngắt dòng thực tế

```js
const element = document.querySelector(".long-token");
const style = getComputedStyle(element);

console.log({
  lang: element.lang || document.documentElement.lang,
  direction: style.direction,
  overflowWrap: style.overflowWrap,
  wordBreak: style.wordBreak,
  whiteSpace: style.whiteSpace,
  minWidth: style.minWidth
});
```

Giá trị `getComputedStyle()` giúp thấy CSS đã áp dụng nhưng **không tự chứng minh** người dùng đọc được nội dung. Hãy quan sát việc xuống dòng thật, kích thước hộp và thứ tự focus.

### 12.4. Kiểm tra ngôn ngữ ở vùng nội dung khác tiếng chính

```js
console.log("Ngôn ngữ trang:", document.documentElement.lang);
console.log("Hướng trang:", document.documentElement.dir || "(mặc định)");

console.table(
  [...document.querySelectorAll("[lang]")].map(element => ({
    element: element.tagName.toLowerCase(),
    lang: element.getAttribute("lang"),
    excerpt: element.textContent.trim().slice(0, 60)
  }))
);
```

Đoạn này tìm các khai báo `lang` có trong DOM; nó không thể tự xác định một đoạn văn có **đúng ngôn ngữ** hay không. Người kiểm thử vẫn phải đối chiếu nội dung thực tế.

### 12.5. Kiểm tra tên truy cập và chuỗi chưa dịch

Chọn một nút hoặc trường bằng **Elements → Accessibility**:

- **Name** có cùng ngôn ngữ với nhãn hiển thị không?
- `aria-label` có còn là chuỗi tiếng nguồn không?
- Mô tả từ `aria-describedby` có đầy đủ, không bị CSS cắt hoặc ẩn nhầm không?
- Role và trạng thái (required, invalid, expanded...) còn đúng không?
- Khi câu dịch dài hơn, người dùng bàn phím có thể nhìn thấy focus quanh toàn bộ nút không?

Một công cụ tự động tìm được vài chuỗi tiếng Anh trong bản tiếng Việt có thể giúp phát hiện lỗi, nhưng **không đủ để kiểm tra chất lượng bản dịch**. Tên sản phẩm, lệnh HTML hoặc thuật ngữ giữ nguyên có thể là chủ ý.

## 13. Pseudo-localization và kiểm thử trước khi có bản dịch thật

**Pseudo-localization** là tạo nội dung thử nhằm làm lộ lỗi bố cục/bản địa hóa trước khi bộ dịch hoàn tất. Nó có thể kéo dài chuỗi, thêm ký tự có dấu, đặt marker xung quanh văn bản hoặc thử chế độ RTL.

Ví dụ kiểm tra một nhãn được kéo dài có chủ đích:

```html
<button type="button">
  [!! Xác nhận và tiếp tục gửi toàn bộ thông tin đăng ký
  sau khi người dùng đã xem lại các mục bắt buộc !!]
</button>
```

Marker `[!!` và `!!]` giúp nhận biết đây là chuỗi giả lập. Nếu văn bản bị cắt, bạn nhìn thấy lỗi ngay.

### 13.1. Dùng chuỗi dài hơn như một bài kiểm tra sức chịu đựng

Một chiến lược thử:

1. Chọn các màn hình có **nút, menu, badge, bảng và form**.
2. Thay chuỗi hiển thị bằng văn bản thử dài hơn rõ rệt (ví dụ 30–50% cho một số mục), nhưng **không coi mức này là quy luật của mọi ngôn ngữ**.
3. Giữ tất cả chức năng bàn phím hoạt động.
4. Kiểm tra text clipping, chồng lớp, cuộn ngang, thứ tự tab và lỗi accessibility.
5. Sau đó thử với **bản dịch thật** bởi người có năng lực ngôn ngữ, vì pseudo-localization không thể mô phỏng chính xác quy tắc từ và dấu câu của mọi ngôn ngữ.

Không gửi chuỗi giả lập cho người dùng cuối hoặc dùng nó làm bằng chứng bản dịch đã đúng.

### 13.2. Tìm các chuỗi bị tách thành mảnh khó dịch

Các dấu hiệu code cần xem lại:

```js
// Trật tự bị ghép cứng theo tiếng nguồn
const info = "Đã tìm thấy " + count + " kết quả";

// Sử dụng kích thước cố định giả định mọi ngôn ngữ ngắn như nhau
button.style.width = "80px";
```

Bản sửa không phải chỉ tăng width lên 120px. Cần:

- Đưa thông điệp vào hệ thống bản địa hóa đúng ngữ cảnh.
- Cho nút co giãn và ngắt dòng.
- Xác định cách hiển thị số/ngày/đơn vị theo locale khi cần.
- Kiểm tra với dữ liệu thực sự dài và các chữ viết khác nhau.

### 13.3. Kiểm thử RTL không chỉ đảo `text-align`

Đặt `dir="rtl"` để kiểm tra hướng cơ bản của vùng Arabic là một bước tốt, nhưng chưa chứng minh giao diện RTL hoàn chỉnh. Cần kiểm tra:

- Thứ tự nội dung và focus.
- Dấu câu và các đoạn Latin lẫn trong câu Arabic.
- Icon mang hướng, ví dụ mũi tên sang bước tiếp theo.
- Breadcrumb và các chỉ báo “trước/sau”.
- Trường số, email, URL và mã tham chiếu.
- Text alignment dùng `start`/`end` khi phù hợp.
- Các phần tử có định vị trái/phải cố định bằng CSS.

Không tự đảo mọi hình ảnh hoặc dữ liệu kỹ thuật chỉ vì giao diện dùng RTL.

## 14. Tình huống kiểm thử thực tế: giao diện đăng ký đa ngôn ngữ

Giả sử hệ thống có một form đăng ký với ba bước:

1. Người dùng chọn khóa học.
2. Nhập họ tên, email và ghi chú.
3. Xem lại, xác nhận và gửi.

Khi chuyển giao diện tiếng Việt sang một bản dịch có nhãn dài hơn, một số lỗi có thể xuất hiện:

| Bước | Dữ liệu thử | Lỗi cần phát hiện | Kết quả mong đợi |
|---|---|---|---|
| Chọn khóa học | Tên khóa học là một từ ghép rất dài | Select hoặc card đẩy layout rộng ra. | Tên đầy đủ có thể đọc và chọn được. |
| Nhập tên | Tên Arabic lẫn ký tự Latin | Dấu câu và mã hiển thị sai thứ tự. | Dùng hướng/cô lập phù hợp, giá trị không bị thay đổi. |
| Nhập email | Email rất dài | Input/label bị cắt, người dùng không nhìn thấy dữ liệu. | Ô nhập co giãn hợp lý, có thể kiểm tra/sửa giá trị. |
| Nhập ghi chú | Câu tiếng Thái không có dấu cách | Textarea/đoạn xem trước tràn ngang. | Có thể nhập và đọc toàn bộ nội dung. |
| Xác nhận | Tên nút dịch dài hơn hai dòng | Nút chỉ cao một dòng, bị che chữ. | Nút mở rộng chiều cao, focus nhìn rõ. |
| Gửi | Thông báo lỗi server được dịch | Lỗi chỉ còn dấu “…” | Toàn bộ lỗi và cách sửa được hiển thị. |
| Nhận phản hồi | Kết nối chậm | Bản dịch loading/success không nhất quán. | Không tuyên bố thành công trước phản hồi server. |

### 14.1. Kiểm tra cả bản HTML không có JavaScript

Nếu form được server render:

```html
<form action="/dang-ky" method="post">
  <label for="full-name">Họ và tên (bắt buộc)</label>
  <input id="full-name" name="fullName" required>

  <label for="email">Email liên hệ (bắt buộc)</label>
  <input id="email"
         name="email"
         type="email"
         autocomplete="email"
         required>

  <button type="submit">
    Xem lại và gửi thông tin đăng ký
  </button>
</form>
```

Dù CSS/JavaScript tải lỗi, người dùng vẫn có thể đọc nhãn và dùng điều khiển native. Bản dịch của label/nút phải nằm trong **HTML được server trả về**, hoặc có chiến lược tải nội dung phù hợp nếu ứng dụng phụ thuộc client-side translation.

Nếu hệ thống chỉ tải chuỗi dịch sau khi JavaScript chạy mà không có dự phòng, người dùng mạng chậm có thể thấy giao diện trống, sai ngôn ngữ hoặc nút không có tên trong một thời gian. Kiểm thử cần quan sát **giai đoạn trước khi toàn bộ script hoàn tất**, không chỉ trang đã tải đầy đủ.

### 14.2. Lỗi phía server vẫn cần được dịch và giữ dữ liệu

Khi server phát hiện email không hợp lệ hoặc đã tồn tại, nên trả lại:

- Thông báo lỗi bằng ngôn ngữ giao diện đang dùng.
- Nhãn trường và hướng dẫn vẫn hiển thị.
- Dữ liệu không nhạy cảm người dùng đã nhập để họ sửa.
- Liên kết hoặc focus hợp lý tới trường lỗi.
- Trạng thái `aria-invalid` và `aria-describedby` khi phù hợp.

Không gắn `aria-label` ở ngôn ngữ khác với label hiển thị; và không dùng placeholder để thay phần hướng dẫn cần tồn tại khi người dùng đã nhập dữ liệu.

## 15. Ma trận kiểm thử và cách ghi lỗi

### 15.1. Ma trận tối thiểu

| Mã | Điều kiện | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| I01 | Tiếng Việt, viewport rộng | Đọc và dùng toàn bộ form | Không cắt, không mất chữ. |
| I02 | Nhãn dịch dài | Hiển thị menu/nút ở viewport nhỏ | Xuống dòng, không chồng lên điều khiển khác. |
| I03 | Từ ghép tiếng Đức | Đặt trong card/Flex/Grid | Không gây cuộn ngang ngoài ý muốn. |
| I04 | Câu Nhật/Trung | Xem ở vùng hẹp | Ngắt dòng hợp lý, không thêm khoảng trắng sai. |
| I05 | Câu Thái | Xem trên các trình duyệt mục tiêu | Nội dung nguyên vẹn và dễ đọc. |
| I06 | URL/email dài | Đặt trong thẻ và lỗi form | Ngắt/có thể đọc toàn bộ, không đổi dữ liệu. |
| I07 | Vùng Arabic RTL | Có mã Latin, email hoặc số | Thứ tự thị giác dễ hiểu, focus hợp lý. |
| I08 | 200%/400% zoom | Tab, nhập, gửi biểu mẫu | Chức năng và nhãn không bị che/cắt. |
| I09 | Tăng text spacing | Xem các nhãn/lỗi/nút | Nội dung không chồng lên nhau. |
| I10 | Chuyển ngôn ngữ giao diện | Kiểm tra DOM/Accessibility Tree | `lang`, tên điều khiển và lỗi đúng ngôn ngữ. |
| I11 | Tắt CSS | Dùng form và nội dung | Cấu trúc HTML vẫn có nghĩa. |
| I12 | Tắt JavaScript | Điều hướng và submit native | Dùng được khi có endpoint server; báo rõ giới hạn. |
| I13 | Font hoặc ảnh tải chậm | Đọc nhiều chữ viết | Nội dung chính không phụ thuộc font/ảnh riêng để hiện. |
| I14 | Server từ chối dữ liệu | Sửa lỗi bằng bàn phím | Lỗi dịch đủ, dữ liệu phù hợp được giữ lại. |

### 15.2. Mẫu ghi lỗi

Một báo cáo lỗi cần ghi:

- **Môi trường:** trình duyệt, OS, thiết bị hoặc kích thước viewport, mức zoom, font nếu liên quan.
- **Ngôn ngữ và hướng:** giá trị `lang`, `dir`; bản dịch hay dữ liệu thử nào.
- **Dữ liệu chính xác:** chuỗi gây lỗi (dùng dữ liệu giả, không chứa bí mật).
- **Các bước:** mở trang, chuyển ngôn ngữ, thu hẹp viewport, focus vào đâu, nhấn phím nào.
- **Kết quả mong đợi:** văn bản nguyên vẹn, có thể đọc và thao tác.
- **Kết quả thực tế:** chữ bị cắt ở đâu, có cuộn ngang hay focus bị che không.
- **Bằng chứng:** screenshot/video, Elements, computed styles hoặc log đã loại dữ liệu nhạy cảm.
- **Mức ảnh hưởng:** lỗi thẩm mỹ hay khiến người dùng không hoàn thành được tác vụ.

Ví dụ:

> **I06 — URL dài làm form tràn ngang ở viewport 320 CSS px.** Dùng chuỗi URL giả dài trong phần hướng dẫn tải tài liệu. Trên trình duyệt đang thử, phần tử con trong Flexbox không co nhỏ, làm nút “Gửi yêu cầu” nằm ngoài mép nhìn thấy. **Mong đợi:** văn bản có thể ngắt, toàn bộ nút nhìn thấy và focus được. **Hướng điều tra:** kiểm tra `min-width` của flex item và `overflow-wrap` tại chuỗi dài.

Không kết luận nguyên nhân chắc chắn chỉ từ triệu chứng; dùng DevTools để xác minh trước khi sửa.

## 16. Bài tập thực hành

### Bài 1 — Phân loại dữ liệu gây lỗi

Đánh giá các nội dung sau và cho biết **một kiểm thử phù hợp** cho mỗi loại:

1. Nút “Gửi”.
2. Nút “Xác nhận và gửi lại toàn bộ thông tin đăng ký đã chỉnh sửa”.
3. Từ `Donaudampfschifffahrtsgesellschaftskapitän`.
4. Chuỗi `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`.
5. Câu `入力した内容を確認してから送信してください`.
6. Câu tiếng Thái `โปรดตรวจสอบข้อมูลการลงทะเบียนก่อนส่งแบบฟอร์ม`.
7. Tên `فاطمة — HTML 101`.

Giải thích vì sao một chuỗi ASCII không có khoảng trắng không thể thay thế hoàn toàn việc thử tiếng Nhật, tiếng Thái hoặc Arabic.

### Bài 2 — Sửa CSS làm cắt bản dịch

Cho đoạn:

```html
<button class="action">Xem lại và xác nhận tất cả thông tin đăng ký</button>
```
```css
.action {
  width: 100px;
  height: 30px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
```

Hãy sửa để:

- Nút không bị giới hạn chiều cao cố định.
- Nhãn được phép xuống nhiều dòng.
- Không mất thông tin khi zoom.
- Có chỉ báo focus rõ.
- Vẫn co trong vùng chứa hẹp.

### Bài 3 — Fix Flexbox có URL dài

```html
<div class="download-row">
  <span aria-hidden="true">📄</span>
  <a href="/tai-lieu/html">
    https://example.org/tai-lieu/html/fundamentals/chuoi-rat-dai-khong-co-khoang-trang
  </a>
</div>
```
```css
.download-row {
  display: flex;
  gap: 0.75rem;
}
```

Hãy thêm CSS để liên kết có thể co và ngắt dòng, không đẩy toàn bộ trang rộng hơn viewport. Không biến liên kết thành button. Kiểm thử bằng Tab và Enter sau khi sửa.

### Bài 4 — Chọn `lang` và `dir`

Tạo một trang chính tiếng Việt có:

1. Đoạn tiếng Đức.
2. Đoạn tiếng Nhật.
3. Đoạn tiếng Thái.
4. Đoạn tiếng Arabic.
5. Một tên người dùng chưa biết hướng chữ nằm giữa câu tiếng Việt.

Hãy khai báo `lang` tại vùng phù hợp; đặt `dir="rtl"` cho đoạn Arabic và dùng `<bdi>` hoặc hướng tự động thích hợp cho tên chưa biết. Giải thích tại sao chỉ đặt `lang="ar"` không giải quyết mọi vấn đề hai chiều.

### Bài 5 — Rà soát một bản dịch giao diện

Một trang đã dịch nhãn nút “Lưu thay đổi” nhưng:

- Nút có `aria-label="Save changes"`.
- Thông báo lỗi server còn tiếng Anh.
- `<html lang="en">` dù hầu hết nội dung là tiếng Việt.
- Placeholder “Enter email” chưa dịch.
- CSS cắt thông báo lỗi còn một dòng.

Hãy liệt kê tối thiểu **năm thay đổi** cần thực hiện. Cho biết thay đổi nào thuộc HTML, CSS, hệ thống bản địa hóa hoặc server.

### Bài 6 — Pseudo-localization có giới hạn

Tạo ba chuỗi giả lập:

1. Nhãn nút dài hơn rõ rệt so với “Gửi”.
2. Tiêu đề card có từ ghép dài.
3. Lời báo lỗi gồm hai câu.

Thử ở viewport hẹp và zoom cao. Ghi chú:

- Có cần `overflow-wrap: anywhere` không?
- Có phần tử nào đang dùng `white-space: nowrap` gây hại?
- Có nội dung thiết yếu nào bị rút gọn bằng ellipsis?
- Liệu bản thử này đã đủ để kết luận sản phẩm dịch tốt sang tiếng Thái/Arabic chưa?

### Bài 7 — Phân tích tràn và accessibility

Dùng trang ở mục 10.

1. Đặt viewport hẹp và ghi `document.scrollingElement.scrollWidth` so với `clientWidth`.
2. Xem `getComputedStyle()` của phần tử URL dài.
3. Thử một chuỗi URL liên tục không có khoảng trắng.
4. Dùng Tab tới các nút và input, ghi vị trí focus.
5. Kiểm tra `lang` trên từng card bằng Elements.
6. Tắt CSS và JavaScript; so sánh nội dung còn nhìn thấy.
7. Nêu ít nhất một hạn chế của kết luận chỉ dựa vào Console.

### Bài 8 — Thiết kế test plan đa ngôn ngữ

Soạn bảng có ít nhất **10 kịch bản** cho một biểu mẫu đăng ký:

- Tiếng Việt dài.
- Tiếng Đức có từ ghép.
- Tiếng Nhật/Trung.
- Tiếng Thái.
- Arabic RTL có mã Latin.
- URL hoặc email dài.
- Zoom cao.
- Tăng text spacing.
- Lỗi server được dịch.
- Tắt JavaScript hoặc mạng tải chậm.

Mỗi dòng gồm **môi trường, dữ liệu, bước, kết quả mong đợi, kết quả quan sát và mức ảnh hưởng**. Nếu không có người đánh giá bản dịch thật, ghi **“chưa kiểm chứng chất lượng ngôn ngữ”**, không kết luận đạt toàn bộ i18n.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) kiểm tra nút ngắn; (2) kiểm tra xuống nhiều dòng; (3) từ ghép dài và hyphens; (4) chuỗi hoàn toàn không có điểm ngắt, `overflow-wrap`; (5) quy tắc ngắt dòng CJK; (6) phân đoạn từ tiếng Thái; (7) bidi và hướng chữ. ASCII không mô phỏng được toàn bộ quy tắc ngôn ngữ/đọc màn hình.

**Bài 2:** Một cách sửa:

```css
.action {
  box-sizing: border-box;
  max-inline-size: 100%;
  min-block-size: 2.75rem;
  padding: 0.65rem 1rem;
  white-space: normal;
  overflow-wrap: anywhere;
  font: inherit;
  line-height: 1.4;
}

.action:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Không cần `height: 30px` hay `overflow: hidden`.

**Bài 3:**

```css
.download-row {
  display: flex;
  gap: 0.75rem;
  max-width: 100%;
}

.download-row a {
  min-width: 0;
  overflow-wrap: anywhere;
}
```

Nên đặt `flex: 1 1 auto` trên link nếu bố cục cần nó chiếm vùng còn lại. Link vẫn là `a[href]` và dùng Enter.

**Bài 4:** `<html lang="vi">`; các đoạn có `lang="de"`, `lang="ja"`, `lang="th"`, `lang="ar" dir="rtl"`. Tên người dùng có thể đặt trong `<bdi>` để cô lập khỏi câu bao quanh. `lang` nêu ngôn ngữ, `dir` nêu hướng cơ sở.

**Bài 5:** Đổi `html lang` thành `vi`; dùng tên nút nhìn thấy thay vì aria-label lệch ngôn ngữ, hoặc dịch tên truy cập đúng; dịch lỗi ở server/hệ thống thông điệp; dịch placeholder; bỏ `nowrap`/ellipsis cho lỗi và cho phép nội dung tăng chiều cao. Kiểm tra lại tên truy cập và lỗi bằng công nghệ hỗ trợ.

**Bài 6:** Pseudo-localization tìm lỗi khoảng trống và tràn, nhưng không thay việc kiểm thử **bản dịch thật**, quy tắc xuống dòng CJK/Thai hay bidi Arabic. Không tự biến chuỗi test thành ngôn ngữ tự nhiên.

**Bài 7:** ScrollWidth lớn hơn clientWidth báo hiệu cần điều tra, không tự kết luận lỗi. Computed style có thể cho biết `overflow-wrap`, `white-space` và `min-width`; người dùng vẫn cần kiểm tra chức năng/đọc được văn bản. Tắt CSS/JS giúp kiểm tra HTML dự phòng.

**Bài 8:** Bảng phải chứa cả dữ liệu theo từng ngôn ngữ, tình huống responsive và kiểm thử trợ năng/lỗi form. Tách **kiểm thử kỹ thuật** khỏi **đánh giá đúng ngôn ngữ**. Khi chưa có người bản ngữ hoặc chuyên gia dịch, ghi rõ phần chưa kiểm chứng.

</details>

## 17. Checklist ngắn trước khi bàn giao

- [ ] `<html lang>` phản ánh ngôn ngữ chính; các đoạn đổi ngôn ngữ có `lang` phù hợp.
- [ ] Vùng RTL có hướng cơ sở và cách cô lập chuỗi Latin/ID khi cần.
- [ ] Nhãn dịch, link, nút, lỗi, mô tả, `alt` và tên truy cập đã được rà soát.
- [ ] Không có nội dung quan trọng bị cắt bởi width/height cố định, `nowrap`, ellipsis hoặc line-clamp.
- [ ] Những chuỗi không có điểm ngắt được xử lý bằng CSS phù hợp; không dùng `word-break: break-all` cho toàn trang một cách máy móc.
- [ ] Card/Flex/Grid có thể co ở viewport nhỏ; không có cuộn ngang ngoài ý muốn.
- [ ] Đã thử văn bản CJK, Thai và từ ghép dài với font/trình duyệt mục tiêu.
- [ ] Đã thử zoom, text spacing, bàn phím, focus và trình đọc màn hình khi có.
- [ ] CSS/JavaScript tải chậm hoặc lỗi không làm mất nội dung và thao tác thiết yếu.
- [ ] Có báo cáo lỗi đầy đủ và phân biệt rõ **kiểm thử bố cục** với **đánh giá chất lượng bản dịch**.

## 18. Ghi nhớ và tài liệu tham khảo

- Độ dài bản dịch **không được cố định theo tiếng nguồn**. Thiết kế cần linh hoạt và cho phép nội dung tăng chiều cao, xuống dòng, thay đổi font.
- Chữ **không có khoảng trắng** không phải lúc nào cũng là chuỗi không có cơ hội ngắt: CJK và Thai có quy tắc ngắt dòng/phân đoạn riêng. Kiểm thử với nội dung ngôn ngữ thật.
- `lang` khai báo ngôn ngữ, `dir` khai báo hướng chữ. Chúng có nhiệm vụ khác nhau và đều cần được kiểm tra.
- `overflow-wrap: anywhere` giúp chống tràn chuỗi khó ngắt; `min-width: 0` hoặc `minmax(0, 1fr)` giúp Flex/Grid co phù hợp. `word-break: break-all` không phải giải pháp toàn cục.
- `hyphens: auto` phụ thuộc ngôn ngữ, từ điển và trình duyệt; không bảo đảm ngắt hoàn hảo.
- Dịch cả thông tin **chỉ công nghệ hỗ trợ đọc được**, như `aria-label` và mô tả, không chỉ những chữ trong screenshot.
- Không rút gọn thông tin thiết yếu thành dấu ba chấm. Kiểm thử ở màn hình hẹp, zoom cao, text spacing và bằng bàn phím.
- Nội dung HTML có ngữ nghĩa và được cung cấp từ đầu giúp trang vẫn hữu ích khi script/font/ảnh tải chậm. Kiểm thử cùng server khi cần xác nhận kết quả gửi form.
- Pseudo-localization giúp phát hiện tràn bố cục, nhưng không chứng minh bản dịch chính xác hay quy tắc ngắt dòng bản địa đã tốt.

Tài liệu tham khảo:

- [HTML Standard — The lang and dir attributes](https://html.spec.whatwg.org/multipage/dom.html#the-lang-and-xml:lang-attributes)
- [MDN — HTML lang global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/lang)
- [MDN — HTML dir global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/dir)
- [MDN — CSS overflow-wrap](https://developer.mozilla.org/en-US/docs/Web/CSS/overflow-wrap)
- [MDN — CSS word-break](https://developer.mozilla.org/en-US/docs/Web/CSS/word-break)
- [MDN — CSS hyphens](https://developer.mozilla.org/en-US/docs/Web/CSS/hyphens)
- [MDN — CSS logical properties and values](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_logical_properties_and_values)
- [W3C Internationalization — Internationalization techniques](https://www.w3.org/International/techniques/)
- [W3C Internationalization — Working with language in HTML](https://www.w3.org/International/questions/qa-html-language-declarations)
- [W3C WCAG 2.2 — Understanding Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html)
- [W3C WCAG 2.2 — Understanding Text Spacing](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html)
- [W3C WAI — Understanding Language of Page](https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html)
