# Biểu mẫu tên người, địa chỉ và cấu trúc dữ liệu theo nhiều vùng

Một biểu mẫu đặt hàng được thiết kế cho duy nhất một địa phương có thể trông rất hợp lý:

```html
<label for="first">First name</label>
<input id="first" name="firstName" required>

<label for="last">Last name</label>
<input id="last" name="lastName" required>

<label for="zip">ZIP code (5 digits)</label>
<input id="zip" name="zip" pattern="[0-9]{5}" required>
```

Nhưng khi dùng nó cho người học ở Việt Nam, Nhật Bản, Hoa Kỳ hay một vùng khác, các giả định bắt đầu gây trở ngại:

- **Tên người** không luôn gồm đúng hai phần “first name” và “last name”, cũng không luôn được viết theo thứ tự tên trước họ.
- Người dùng có thể dùng chữ Việt có dấu, chữ Hán, Kana, chữ Ả Rập, dấu nháy, dấu nối, khoảng trắng đặc biệt hoặc tên rất ngắn.
- **Địa chỉ** có thể viết theo thứ tự từ vùng rộng tới vị trí cụ thể hoặc ngược lại; có nơi không dùng cùng số cấp hành chính.
- **Mã bưu chính** có thể chứa chữ, khoảng trắng, dấu nối, số 0 ở đầu hoặc không cần thiết trong mọi tình huống.
- Một giao diện chỉ biết “State → City → ZIP” không thể dùng làm chuẩn phổ quát cho toàn thế giới.

Trong mô-đun **WEB_HTML**, chủ đề này không chỉ là “dịch nhãn form”. Nó liên quan đến **ngữ nghĩa HTML, khả năng tiếp cận, kiểu điều khiển, autocomplete, Unicode, mô hình lưu trữ và cách trình duyệt thu thập/gửi dữ liệu**. Mục tiêu là thiết kế form mà nhiều người có thể điền đúng **theo cách tên và địa chỉ thật của họ được sử dụng**, trong khi máy chủ vẫn nhận dữ liệu đủ tin cậy để xử lý.

Nguyên tắc dẫn đường:

> **Chỉ yêu cầu cấu trúc dữ liệu chi tiết khi có nhu cầu nghiệp vụ rõ ràng; đừng buộc con người và địa chỉ của họ phải khớp một khuôn mẫu địa phương duy nhất.**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao tên người và địa chỉ không có một cấu trúc cố định cho mọi quốc gia, ngôn ngữ và vùng.
2. Thiết kế trường **“Họ và tên” / “Tên đầy đủ”** không làm mất thông tin, và biết khi nào mới nên tách `given-name`, `family-name`, `additional-name`.
3. Sử dụng `autocomplete="name"`, `given-name`, `family-name`, `street-address`, `address-level1` đến `address-level4`, `postal-code` và `country` đúng mục đích.
4. Phân biệt **mã quốc gia**, **tên quốc gia**, **ngôn ngữ hiển thị** và **locale** của giao diện.
5. Chọn `type="text"` cho mã bưu chính, tránh ép định dạng số hoặc regex chung cho toàn cầu.
6. Viết form tên/địa chỉ có nhãn truy cập, nhóm trường và lời hướng dẫn rõ ràng.
7. Hiểu cách HTML, DOM và `FormData` giữ những chuỗi Unicode đã nhập khi gửi biểu mẫu.
8. Thiết kế mô hình dữ liệu giữ **giá trị gốc** và các thành phần có cấu trúc khi thực sự cần, tránh đoán cách tách tên.
9. Thử nghiệm với tên và địa chỉ đa ngôn ngữ, dữ liệu từ các vùng khác nhau, bàn phím và tình huống mất JavaScript.
10. Xây một form giao hàng đa vùng thực tế cùng quy tắc xác thực phía máy chủ và phương án fallback.

## 2. Tư duy nền tảng: thiết kế theo nhu cầu, không theo giả định

Hãy bắt đầu bằng câu hỏi: **Hệ thống cần dữ liệu này để làm gì?**

| Tình huống | Dữ liệu thường đủ | Không nên mặc định |
| --- | --- | --- |
| Hiển thị tên người học trên trang cá nhân | Tên hiển thị do người dùng nhập | Phải có họ và tên tách đôi |
| Gửi email xác nhận bài học | Email và tên xưng hô tùy chọn | Cần địa chỉ nhà |
| Cấp chứng nhận với tên theo giấy tờ | Tên chính thức do người dùng xác nhận; có thể có trường hỗ trợ đối chiếu | Tự cắt theo dấu cách để suy ra họ |
| Gửi vật phẩm tới địa chỉ giao hàng | Người nhận, quốc gia/vùng, dòng địa chỉ và các thành phần theo quy trình giao nhận | Mọi quốc gia đều có 5 chữ số mã bưu chính |
| Xuất hóa đơn | Thông tin pháp lý theo vùng và loại khách hàng | Giống hệt địa chỉ giao hàng |
| Phân tích dữ liệu theo địa bàn | Mã vùng được ánh xạ từ danh mục có quản trị, nếu khả dụng | Tên do người dùng gõ là mã định danh hành chính ổn định |

Càng nhiều trường, càng nhiều khả năng người dùng điền sai, bỏ cuộc hoặc bị buộc chọn một giá trị không đúng. Một cấu trúc **ít trường nhưng đủ thông tin** thường tốt hơn một biểu mẫu dài chỉ để “chuẩn hóa” khi chưa có người tiêu thụ dữ liệu ấy.

### Ba mức cấu trúc có thể lựa chọn

```text
Mức A — Tối giản
Tên đầy đủ | Địa chỉ dạng văn bản | Quốc gia
→ Dễ điền, ít giả định, phù hợp nhiều trường hợp.

Mức B — Có cấu trúc cần thiết
Tên đầy đủ | Quốc gia | Dòng địa chỉ | Vùng hành chính | Mã bưu chính
→ Phù hợp quy trình giao nhận cần một số thành phần.

Mức C — Chi tiết theo nghiệp vụ và vùng
Tên pháp lý / thành phần tên đã xác nhận
Quốc gia + các cấp hành chính + mã khu vực + dữ liệu kiểm chứng
→ Chỉ dùng khi có yêu cầu pháp lý, logistics hoặc đối soát rõ.
```

Đừng nhảy thẳng lên mức C chỉ vì cơ sở dữ liệu hiện có nhiều cột.

## 3. Tên người trên thế giới không phải luôn có “first” và “last”

Sự khác biệt có thể liên quan đến:

- **Số lượng thành phần:** một, hai, ba hay nhiều phần.
- **Thứ tự:** họ trước tên hoặc tên trước họ; có thể khác giữa văn bản chính thức và cách hiển thị quốc tế.
- **Cấu tạo:** họ ghép, nhiều tên gọi, thành phần theo cha/mẹ, hậu tố, tên theo gia đình.
- **Hệ chữ viết:** Latin có dấu, Han, Kana, Hangul, Arabic và nhiều hệ khác.
- **Tình huống sử dụng:** tên muốn được gọi, tên trên giấy tờ, tên dùng để giao hàng.
- **Thay đổi theo thời gian:** người dùng có thể đổi tên; không nên coi tên là ID bất biến.

Các tên mẫu minh họa:

| Tên được nhập | Điều không được suy luận tự động |
| --- | --- |
| `Nguyễn Thị Mai` | Không nên cắt từ cuối/từ đầu bằng một quy tắc toàn cầu rồi coi đó là dữ liệu đã xác nhận. |
| `Lê Minh Anh` | “Minh” là phần nào cần do chính người dùng/nghiệp vụ xác định, không dựa vào số từ. |
| `李明` | Không nên giả định người dùng sẽ điền chữ Latin hoặc dấu cách. |
| `Ana María García López` | Không thể giả định chỉ có một họ gồm từ cuối. |
| `O'Connor` | Dấu nháy không tự làm tên không hợp lệ. |
| `D’Arcy` | Dấu nháy cong và thẳng là các ký tự khác nhau, có thể cùng có ý nghĩa hợp lệ. |
| `A` | Tên một ký tự không mặc định là lỗi. |

Những ví dụ không nhằm định nghĩa chính xác phong tục tên của từng cá nhân; chúng cho thấy **phép tách bằng một công thức đơn giản không đủ tin cậy**.

**Không dùng tên để suy đoán giới, quốc tịch, tình trạng hôn nhân hoặc quyền truy cập.** Đây là dữ liệu hiển thị/định danh con người; mục đích cụ thể cần được giải thích minh bạch.

## 4. Mẫu đơn giản: thu một trường tên đầy đủ

Nếu ứng dụng chỉ cần hiển thị tên và gọi người dùng đúng cách, đây thường là điểm khởi đầu tốt:

```html
<form action="/ho-so" method="post">
  <label for="ho-ten">Tên đầy đủ bạn muốn hiển thị</label>
  <input id="ho-ten"
         name="displayName"
         type="text"
         autocomplete="name"
         dir="auto"
         required>

  <button type="submit">Lưu tên hiển thị</button>
</form>
```

Từng thành phần:

- `label` cho biết người dùng đang nhập **tên dùng để hiển thị**, không phải tên pháp lý.
- `type="text"` chấp nhận chuỗi; không ép tên thành số/email.
- `autocomplete="name"` gợi ý cho tính năng tự điền rằng đây là **tên đầy đủ**.
- `dir="auto"` có thể giúp hiển thị chuỗi theo hướng văn bản phù hợp khi dữ liệu không rõ hướng LTR/RTL.
- `required` yêu cầu một giá trị theo kiểm tra trình duyệt, nhưng không xác thực được tên “đúng về đời thực”.
- `name="displayName"` là khóa dữ liệu gửi; **không đồng nghĩa với autocomplete token `name`**.

### Đặt tên trường theo mục đích thật

| Nhãn hiển thị | Khi phù hợp |
| --- | --- |
| “Tên hiển thị” | Tên xuất hiện trên tài khoản hoặc bình luận |
| “Tên người nhận hàng” | Tên cần dùng khi giao hàng |
| “Tên trên chứng nhận” | Tên mà người dùng kiểm tra cẩn thận trước khi in |
| “Họ và tên theo giấy tờ” | Chỉ khi nghiệp vụ cần tên pháp lý, có hướng dẫn và xử lý dữ liệu thích hợp |

Đừng hỏi “Tên pháp lý” rồi dùng nó làm tên hiển thị công khai khi người dùng không mong muốn.

### Một trường tên không phải mất cấu trúc

Nếu nghiệp vụ về sau cần tách tên, bạn vẫn có thể lưu nguyên **chuỗi do người dùng cung cấp** rồi yêu cầu họ **xác nhận từng thành phần** trong bước riêng. Tách tự động trong nền mà không cho người dùng sửa có thể tạo sai lệch khó phát hiện.

## 5. Khi nào thật sự cần tách thành phần tên?

Có những tình huống cần xuất dữ liệu theo hợp đồng tích hợp hoặc quy định biểu mẫu cụ thể. Khi ấy, hãy **giải thích rõ mỗi trường là gì**, cho phép phần không áp dụng và lưu chuỗi gốc nếu có thể.

```html
<fieldset>
  <legend>Tên theo yêu cầu chứng nhận</legend>

  <p>
    Chỉ điền các thành phần phù hợp với tên của bạn.
    Nếu không chắc cách tách, hãy xem hướng dẫn của đơn vị cấp.
  </p>

  <label for="given">Tên gọi theo mẫu cấp chứng nhận</label>
  <input id="given"
         name="givenName"
         type="text"
         autocomplete="given-name"
         dir="auto">

  <label for="additional">Thành phần tên bổ sung (nếu có)</label>
  <input id="additional"
         name="additionalName"
         type="text"
         autocomplete="additional-name"
         dir="auto">

  <label for="family">Họ hoặc tên gia đình (nếu có)</label>
  <input id="family"
         name="familyName"
         type="text"
         autocomplete="family-name"
         dir="auto">
</fieldset>
```

Đây là ví dụ **có điều kiện**: không được mặc định áp dụng cho mọi người hoặc mọi chương trình học.

### Các token autocomplete liên quan tới tên

| Token | Mục đích gợi ý tự điền |
| --- | --- |
| `name` | Tên đầy đủ |
| `honorific-prefix` | Danh xưng đứng trước tên, nếu thật sự cần |
| `given-name` | Thành phần tên gọi |
| `additional-name` | Thành phần tên bổ sung |
| `family-name` | Họ/tên gia đình |
| `honorific-suffix` | Hậu tố, nếu có |
| `nickname` | Tên gọi thân mật |
| `organization` | Tên tổ chức, không phải họ người |
| `organization-title` | Chức danh trong tổ chức, không phải danh xưng trước tên |

**Không có yêu cầu phải dùng hết các token này.** Chúng là *gợi ý ngữ nghĩa cho trình duyệt*, không phải lược đồ cơ sở dữ liệu bắt buộc.

### Không dùng danh xưng để suy luận giới

```html
<label for="danh-xung">Danh xưng (tùy chọn)</label>
<input id="danh-xung"
       name="honorific"
       type="text"
       autocomplete="honorific-prefix">
```

Nếu thật sự cần danh xưng, hãy để người dùng chủ động nhập hoặc chọn các phương án phù hợp vùng/ngôn ngữ, có lựa chọn không khai báo. Đừng dùng bắt buộc “Mr/Mrs” như cách thu thập giới hoặc tình trạng hôn nhân.

## 6. Đừng tự tách tên bằng dấu cách

Cách làm có vẻ đơn giản:

```js
// Không phù hợp để tách tên toàn cầu.
const parts = fullName.trim().split(/\s+/);
const givenName = parts[0];
const familyName = parts.at(-1);
```

Vấn đề:

- Một số tên viết **không có dấu cách** giữa các thành phần.
- Tên ghép có thể chứa **nhiều khoảng trắng hoặc nhiều từ**.
- Phần đầu/đầu cuối **không mang cùng một ý nghĩa** trong mọi thứ tự văn hóa.
- Có người chỉ cung cấp **một tên**.
- Một số tiền tố/hậu tố hoặc danh xưng không nên bị coi là họ/tên chính.

Thay vì tách tùy tiện, ưu tiên:

```text
Người dùng nhập tên đầy đủ
           |
           v
Lưu nguyên bản có thể hiển thị lại
           |
      Có yêu cầu bắt buộc tách?
        /            \
      Không           Có
       |               |
       v               v
Dùng fullName     Hiển thị các trường
cho giao diện     thành phần rõ nghĩa
                       |
                       v
              Người dùng xác nhận/sửa
```

Tự động gợi ý có thể hỗ trợ người dùng, nhưng **không biến kết quả suy đoán thành dữ liệu pháp lý đã xác nhận**.

## 7. Unicode và UTF-8: điều kiện nền tảng

Một form đa vùng phải cho phép nhập **nhiều hệ chữ viết** mà không làm mất ký tự.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Hồ sơ học viên</title>
</head>
<body>
  <form action="/ho-so" method="post" accept-charset="UTF-8">
    <label for="ten">Tên hiển thị</label>
    <input id="ten"
           name="displayName"
           type="text"
           autocomplete="name"
           dir="auto">
    <button type="submit">Lưu</button>
  </form>
</body>
</html>
```

Giải thích:

- `<meta charset="utf-8">` giúp trình duyệt giải mã tài liệu đúng.
- Trong HTML hiện đại, **UTF-8** là lựa chọn nền tảng cho dữ liệu biểu mẫu; `accept-charset="UTF-8"` làm ý định rõ, không thay việc cấu hình server đúng.
- Endpoint, framework, dữ liệu ứng dụng và cơ sở dữ liệu phải **lưu/đọc Unicode tương thích**, không chỉ giao diện HTML.
- Server phải trả trang kết quả với khai báo encoding phù hợp và xử lý dữ liệu sau giải mã.

### “Chữ có dấu” không phải lỗi

Không đặt các ràng buộc tùy tiện:

```html
<!-- Sai nếu dùng cho tên người đa vùng -->
<input name="fullName"
       type="text"
       pattern="[A-Za-z ]+"
       required>
```

Regex trên loại bỏ rất nhiều tên hợp lệ: chữ Việt có dấu, chữ Hán, Kana, Arabic, dấu nối, dấu nháy và nhiều ký tự khác.

Nếu cần giới hạn ký tự do hệ thống tích hợp cũ, hãy giải thích **tại sao**, cung cấp trường phiên âm riêng khi thực sự cần và **giữ bản gốc** thay vì âm thầm sửa tên người dùng.

### Giới hạn độ dài phải dựa trên nhu cầu thật

Đừng đặt `maxlength="20"` chỉ vì phần lớn tên trong mẫu thử ngắn. Nếu cần giới hạn để bảo vệ hệ thống, hãy chọn giới hạn đủ rộng và kiểm thử với tên dài. Trong HTML, `maxlength` liên quan đến **độ dài theo UTF-16 code units**, không phải số ký tự người dùng cảm nhận bằng mắt, và **không phải số byte UTF-8**.

Một ký tự có thể được biểu diễn bằng nhiều code unit hoặc một chuỗi nhiều code point; do đó đừng dựa vào `string.length` đơn giản để xác định “số chữ trong tên”.

## 8. Chuẩn hóa văn bản: giữ nguyên bản gốc trước

Dữ liệu Unicode có thể có những biểu diễn tương đương về mặt hiển thị. Ví dụ, một ký tự có dấu có thể ở dạng code point dựng sẵn hoặc ký tự cơ sở kèm dấu kết hợp.

Khi nghiệp vụ cần so khớp/tìm kiếm, có thể cân nhắc chuẩn hóa Unicode như **NFC** trong một bước có kiểm soát. Nhưng phải phân biệt:

| Biến đổi | Mục đích khả dĩ | Rủi ro |
| --- | --- | --- |
| Unicode NFC | Đồng nhất một số dạng biểu diễn tương đương | Không giải quyết mọi khác biệt cách viết tên |
| Bỏ khoảng trắng thừa ở đầu/cuối | Làm sạch dữ liệu biểu mẫu khi phù hợp | Có thể che mất thông tin gốc nếu dùng không có kiểm soát |
| Viết hoa toàn bộ | Có thể phục vụ một khuôn mẫu in ấn | Không nên ghi đè tên mà người dùng đã nhập |
| Bỏ dấu | Tạo khóa tìm kiếm phụ trong vài hệ thống | Có thể biến hai tên khác nhau thành cùng một chuỗi |
| Phiên âm/transliterate | Hỗ trợ hệ thống không hỗ trợ một hệ chữ | Có thể mất thông tin; cần sự xác nhận trong nhiều nghiệp vụ |
| Tách từ rồi hoán đổi | Giả định thứ tự tên | Rất dễ sai cho người dùng đa vùng |

Mô hình an toàn thường là:

```text
fullNameOriginal   ← Chuỗi do người dùng cung cấp
displayName        ← Cách người dùng muốn được gọi
searchKey          ← Giá trị chuẩn hóa/phụ trợ cho tìm kiếm (nếu cần)
verifiedNameParts  ← Chỉ có khi được xác nhận cho nghiệp vụ cụ thể
```

Không coi `searchKey` là tên để in chứng nhận. **Tên dùng hiển thị/in cần do nghiệp vụ và người dùng quyết định**.

## 9. Tên hiển thị, tên người nhận và tên pháp lý là các mục đích khác nhau

Một người dùng có thể muốn được gọi bằng tên khác với tên in trên chứng từ hoặc tên được bưu tá sử dụng.

```html
<fieldset>
  <legend>Thông tin người nhận</legend>

  <label for="ten-nhan">Tên người nhận hàng</label>
  <input id="ten-nhan"
         name="recipientName"
         type="text"
         autocomplete="shipping name"
         dir="auto"
         required>

  <label for="ten-goi">Tên muốn được gọi (tùy chọn)</label>
  <input id="ten-goi"
         name="preferredName"
         type="text"
         autocomplete="nickname"
         dir="auto">
</fieldset>
```

Điều này không bắt buộc phải hỏi cả hai trường. Chỉ thu thập tên muốn được gọi nếu ứng dụng thực sự có mục đích tương ứng.

### Tách dữ liệu theo ngữ cảnh

- **Tên hiển thị:** phục vụ UI, có thể chỉnh sửa.
- **Tên nhận hàng:** phục vụ người giao hàng, nên được xác nhận theo đơn.
- **Tên pháp lý:** dùng trong chứng từ/pháp lý, cần bảo vệ riêng và kiểm tra theo quy trình.
- **Mã người dùng:** nên là định danh ổn định do hệ thống quản lý, **không dùng tên làm khóa chính**.

Đổi tên hiển thị không được làm thay đổi mã hồ sơ hoặc phá liên kết các bản ghi lịch sử.

## 10. Địa chỉ không có cùng cấu trúc khắp thế giới

Một địa chỉ có thể gồm các thành phần:

- Số nhà, tên đường hoặc tên lối đi.
- Tên tòa nhà, tầng, căn hộ, phòng.
- Thôn/xóm, khu phố, khu vực hoặc đơn vị địa phương tương đương.
- Đô thị, thị trấn, vùng hành chính.
- Vùng rộng hơn như tỉnh, bang hoặc đơn vị tương đương.
- Mã bưu chính nếu áp dụng.
- Quốc gia/vùng lãnh thổ.

Nhưng:

- Không nơi nào cũng dùng **đường có tên**.
- Số nhà có thể đứng **trước hoặc sau tên đường**.
- Có nơi địa chỉ dựa trên **khu, lô, tòa nhà** hơn là phố.
- Thứ tự viết có thể đi từ **quốc gia/vùng rộng tới vị trí cụ thể**, hoặc ngược lại.
- Số lượng cấp hành chính khác nhau, đồng thời **có thể thay đổi theo thời gian**.
- Một mã bưu chính có thể giúp định tuyến nhưng **không đủ thay thế địa chỉ cụ thể**.

Vì vậy, không nên biến một ví dụ địa chỉ của một quốc gia thành tiêu chuẩn kiểm tra cho mọi nước.

### Địa chỉ là dữ liệu có ngữ cảnh sử dụng

“Địa chỉ liên hệ” có thể khác “địa chỉ giao hàng” và “địa chỉ trên hóa đơn”. Hãy hỏi người dùng **địa chỉ dùng cho mục đích nào**, không chỉ nhãn mơ hồ “Địa chỉ” nếu form yêu cầu nhiều địa chỉ.

## 11. Có nên dùng một `textarea` cho địa chỉ không?

Nếu sản phẩm cần hỗ trợ nhiều địa phương nhưng chưa có dịch vụ tra cứu địa chỉ toàn cầu đáng tin cậy, một trường văn bản nhiều dòng có thể **tốt hơn việc ép vào bốn ô không phù hợp**.

```html
<label for="dia-chi">Địa chỉ giao hàng</label>
<textarea id="dia-chi"
          name="streetAddress"
          rows="4"
          autocomplete="shipping street-address"
          required></textarea>
```

Ưu điểm:

- Người dùng có thể viết số nhà, tên đường, tòa nhà và chỉ dẫn theo cách địa phương thường dùng.
- Không bị giới hạn vào đúng hai dòng.
- Có thể sử dụng `autocomplete` phù hợp.
- Không cần JavaScript để hiện/ẩn các trường lồng nhau.

Hạn chế:

- Hệ thống xử lý vận chuyển có thể cần một số thành phần riêng.
- Tìm kiếm, lọc, kiểm tra hoặc đồng bộ với nhà vận chuyển có thể khó hơn.
- Cần hướng dẫn người dùng **không lặp quốc gia, địa phương và mã bưu chính** nếu đã có ô riêng.

`street-address` theo chuẩn là phần **địa chỉ đường/điểm đến bên trong đơn vị địa phương**, không được hiểu là một trường nhập toàn bộ quốc gia, tỉnh, mã bưu chính và mọi thông tin khác.

### Một trường “Địa chỉ đầy đủ” linh hoạt

Với form chỉ thu thông tin liên hệ không cần tính giá cước theo từng khu, có thể chọn một trường `textarea` chứa **toàn bộ địa chỉ được người dùng viết**, kèm quốc gia riêng; hãy đặt tên `addressFullText` nếu dữ liệu không khớp chính xác ý nghĩa token `street-address`.

Không dùng `autocomplete="street-address"` cho trường được mô tả là chứa cả nước/mã bưu chính theo nghĩa đầy đủ, rồi mong autofill tự hiểu phân tách đó.

## 12. `street-address` và `address-line1/2/3`: chọn một kiểu

Hai mô hình nhập phổ biến:

**Mẫu A — Một trường nhiều dòng:**

```html
<label for="street">Địa chỉ chi tiết</label>
<textarea id="street"
          name="streetAddress"
          autocomplete="shipping street-address"
          rows="3"></textarea>
```

**Mẫu B — Các dòng riêng:**

```html
<label for="line1">Địa chỉ dòng 1</label>
<input id="line1"
       name="addressLine1"
       type="text"
       autocomplete="shipping address-line1">

<label for="line2">Tòa nhà, căn hộ hoặc thông tin bổ sung (nếu có)</label>
<input id="line2"
       name="addressLine2"
       type="text"
       autocomplete="shipping address-line2">

<label for="line3">Địa chỉ dòng 3 (nếu có)</label>
<input id="line3"
       name="addressLine3"
       type="text"
       autocomplete="shipping address-line3">
```

Theo chuẩn, `address-line1`/`address-line2`/`address-line3` biểu diễn từng dòng của địa chỉ đường và **nên dùng thay cho** `street-address` khi cấu trúc chia dòng được lựa chọn.

**Tránh đưa cả hai kiểu cùng lúc** cho một địa chỉ rồi đánh dấu tất cả required: trình duyệt có thể tự điền sai/nhân đôi dữ liệu và người dùng không biết trường nào là nguồn sự thật.

### Dòng 2 không phải bắt buộc ở mọi nơi

Những người không có căn hộ/tòa nhà riêng không nên phải nhập “N/A” vào trường thông tin bổ sung. Hãy để `address-line2`/`3` tùy chọn khi không có yêu cầu nghiệp vụ đặc biệt.

## 13. `address-level1` đến `address-level4` là các cấp *tương đối*

Các token hành chính trong `autocomplete` không gắn cố định vào một tên tiếng Việt hoặc tiếng Anh trên mọi quốc gia.

| Token | Ý nghĩa cấp độ khái quát | Có thể tương ứng tùy nơi |
| --- | --- | --- |
| `address-level1` | Vùng hành chính rộng nhất dưới quốc gia | Tỉnh, bang, prefecture, canton... |
| `address-level2` | Cấp dưới `level1` | Thành phố, thị trấn, địa phương... |
| `address-level3` | Cấp chi tiết tiếp theo nếu vùng có | Đơn vị địa phương nhỏ hơn |
| `address-level4` | Cấp chi tiết nhất trong hệ bốn cấp | Đơn vị còn nhỏ hơn nữa |
| `postal-code` | Mã bưu chính nếu áp dụng | ZIP/postcode/các hệ mã địa phương |
| `country` | Mã quốc gia/vùng lãnh thổ | Ví dụ `VN`, `JP`, `US` |

**Không đồng nhất `address-level2` với chữ “quận/huyện” cho mọi nơi.** Cấp hành chính và tên gọi thực tế phải dựa vào cấu trúc của quốc gia/vùng đang chọn, có thể khác ngay giữa các địa phương và thay đổi theo thời gian.

### Ví dụ một form theo vùng đã xác định

```html
<label for="region">Tỉnh/bang/vùng tương đương</label>
<input id="region"
       name="region"
       autocomplete="shipping address-level1">

<label for="locality">Thành phố/địa phương tương đương</label>
<input id="locality"
       name="locality"
       autocomplete="shipping address-level2">
```

Đây là **nhãn tổng quát** để tránh giả định quá chặt; với sản phẩm chỉ phục vụ một quốc gia, nên dùng cách gọi cụ thể và chính xác theo dữ liệu vùng hiện hành.

Không nên tự động yêu cầu `address-level3` và `level4` chỉ vì HTML có những token đó.

## 14. Quốc gia: mã máy đọc và nhãn con người phải khác nhau

Trong một ứng dụng có danh mục quốc gia/vùng lãnh thổ được quản trị, người dùng nên nhìn thấy **tên dễ hiểu**, còn dữ liệu gửi có thể dùng **mã ổn định**.

```html
<label for="quoc-gia">Quốc gia/vùng lãnh thổ giao hàng</label>
<select id="quoc-gia"
        name="countryCode"
        autocomplete="shipping country"
        required>
  <option value="">-- Chọn quốc gia/vùng --</option>
  <option value="VN">Việt Nam</option>
  <option value="JP">Nhật Bản</option>
  <option value="US">Hoa Kỳ</option>
</select>
```

Trong ví dụ:

- `value="VN"`, `"JP"`, `"US"` là mã minh họa theo **ISO 3166-1 alpha-2**.
- Người dùng chọn nhãn bằng ngôn ngữ giao diện.
- Máy chủ nhận `countryCode=JP` chứ không phải chuỗi nhãn “Nhật Bản”.
- `autocomplete="shipping country"` giúp trình duyệt nhận biết mục đích quốc gia trong một địa chỉ giao hàng.

**Quan trọng:** danh sách trên **chỉ hỗ trợ ba thị trường** để minh họa, không phải một bộ chọn quốc gia toàn cầu. Ứng dụng toàn cầu cần danh sách quốc gia/vùng đầy đủ, được quản trị cập nhật, và xử lý các vùng lãnh thổ/khả năng giao hàng theo nghiệp vụ.

### `country` khác `country-name`

- `autocomplete="country"`: trường mong nhận **mã quốc gia**.
- `autocomplete="country-name"`: trường mong nhận **tên quốc gia** dạng văn bản.

Nếu form dùng:

```html
<label for="country-text">Quốc gia hoặc vùng lãnh thổ</label>
<input id="country-text"
       name="countryName"
       type="text"
       autocomplete="country-name">
```

thì backend phải **đối chiếu tên đã nhập** nếu cần chuyển sang mã; có thể có cách viết khác ngôn ngữ, lỗi chính tả và tên tương tự. Đừng biến việc so khớp này thành phép tính chính xác tuyệt đối chỉ bằng so sánh chuỗi.

## 15. Mã bưu chính là chuỗi, không phải số lượng

Đây là một trong những lỗi đa vùng dễ mắc nhất:

```html
<!-- Sai nếu dùng cho mã bưu chính trên phạm vi toàn cầu -->
<label for="post">Mã bưu chính</label>
<input id="post"
       name="postalCode"
       type="number"
       min="0">
```

**Vì sao `type="number"` không phù hợp?**

- Mã bưu chính là **mã định danh**, không phải số đem cộng/trừ.
- Một số nơi mã có **chữ cái**.
- Một số mã có **số 0 ở đầu** cần được giữ nguyên.
- Mã có thể chứa khoảng trắng hoặc dấu nối theo quy ước.
- Không phải vùng nào cũng có hoặc cần mã bưu chính cho địa chỉ người dùng nhập.

Sửa:

```html
<label for="postal">Mã bưu chính (nếu địa chỉ có)</label>
<input id="postal"
       name="postalCode"
       type="text"
       autocomplete="shipping postal-code">
```

### Có nên dùng `inputmode="numeric"`?

Chỉ nên khi **biết chắc** hệ mã của vùng đang phục vụ chỉ dùng chữ số và kiểu bàn phím đó không cản trở người dùng. Trên form toàn cầu, `inputmode="numeric"` có thể gây bất tiện khi cần chữ hoặc dấu.

Không đặt một `pattern="[0-9]{5}"` toàn cục. Với ứng dụng chỉ phục vụ một thị trường xác định, có thể kiểm tra định dạng **theo quy tắc hiện hành của thị trường đó**, đồng thời giữ xử lý lỗi và xác thực ở máy chủ.

### Mã bưu chính có bắt buộc không?

Không bắt buộc trên toàn cầu. Xác định theo:

- Quốc gia/vùng giao hàng.
- Nhà vận chuyển hoặc loại dịch vụ.
- Địa chỉ cụ thể.
- Yêu cầu bắt buộc từ hệ thống tích hợp.

Một số quốc gia có mã bưu chính thông dụng nhưng không phải mọi tác vụ đều cần; đừng ép mọi người điền “00000” hoặc “N/A” để qua form.

## 16. Ba ví dụ địa chỉ để thấy khác biệt trong tổ chức trường

Các ví dụ chỉ minh họa **thứ tự và trường**, không nhằm mô tả một chuẩn bưu chính pháp lý đầy đủ tại thời điểm triển khai. Không dùng địa chỉ minh họa làm dữ liệu khách hàng thật.

### Ví dụ A — Dữ liệu gửi tại Việt Nam

```text
recipientName: Nguyễn Thị Mai
countryCode: VN
streetAddress: 12 đường Ví Dụ, tòa nhà A, phòng 305
locality: Địa phương phù hợp theo địa chỉ hiện tại
region: Tỉnh/thành tương ứng
postalCode: [để trống nếu nghiệp vụ không yêu cầu]
```

Ứng dụng cần hiểu danh mục địa bàn **đang được sử dụng vào thời điểm giao dịch**. Không khóa cứng một thứ tự “tỉnh → quận/huyện → phường/xã” cho mọi thời kỳ hoặc mọi quy trình.

### Ví dụ B — Dữ liệu giao hàng tại Nhật Bản

```text
recipientName: 山田花子
countryCode: JP
region: Tokyo / prefecture tương ứng
locality: Thành phố hoặc khu vực tương ứng
streetAddress: Thông tin khu, số, tòa nhà và phòng
postalCode: Mã theo quy tắc địa phương
```

Ở một số cách viết Nhật Bản, địa chỉ thường được trình bày **từ vùng rộng tới vị trí chi tiết**, trái với cách viết quen thuộc ở nhiều biểu mẫu tiếng Anh. **Đừng tự đảo chuỗi mà người dùng đã xác nhận** chỉ vì muốn in theo bố cục Anh/Mỹ.

### Ví dụ C — Dữ liệu giao hàng tại Hoa Kỳ

```text
recipientName: Morgan Lee
countryCode: US
streetAddress: 18 Example Avenue, Apartment 2
locality: Example City
region: Bang tương ứng
postalCode: Mã theo quy tắc địa phương
```

Trong một form phục vụ riêng Hoa Kỳ, có thể đặt nhãn “State” và “ZIP code”, nhưng những nhãn đó **không nên trở thành nhãn mặc định của mọi quốc gia**.

### Rút ra điều gì?

Lược đồ chung có thể lưu `countryCode`, `streetAddress`, `region`, `locality` và `postalCode`; nhưng **giao diện, thứ tự và bắt buộc/không bắt buộc** của những trường ấy cần tương ứng với địa chỉ của từng vùng và yêu cầu giao nhận.

## 17. Chọn thứ tự hiển thị theo vùng nhưng giữ dữ liệu nhất quán

Giả sử có cùng các thành phần:

```text
countryCode
region
locality
streetAddress
postalCode
```

Hai cách hiển thị có thể khác:

```text
Giao diện thứ tự A:
Tên người nhận
Địa chỉ chi tiết
Thành phố/địa phương
Tỉnh/bang
Mã bưu chính
Quốc gia

Giao diện thứ tự B:
Quốc gia
Mã bưu chính
Tỉnh/prefecture
Thành phố/địa phương
Địa chỉ khu/số nhà/tòa nhà
Tên người nhận
```

Không có lý do kỹ thuật buộc các control phải được sắp xếp trên màn hình giống tên cột trong database. Nhưng khi thay thứ tự:

1. Chọn thứ tự **DOM có ý nghĩa** như thứ tự người dùng đọc và Tab.
2. **Không chỉ dùng CSS `order` để đảo giao diện** nếu thứ tự bàn phím/đọc trở nên mâu thuẫn.
3. Giữ `name` hoặc contract dữ liệu ổn định theo giao thức backend.
4. Bảo đảm nhãn trường sau khi đổi vùng vẫn phù hợp.
5. Kiểm thử autofill và khi lỗi JavaScript.

Nếu triển khai biến thể dựa vào JS, cần tránh việc **xóa và tạo lại các input** làm mất giá trị người dùng đã gõ. Một thiết kế ít trường, dùng được không có JS, thường an toàn hơn để bắt đầu.

## 18. `autocomplete`: gợi ý ngữ nghĩa cho trình duyệt

`autocomplete` giúp trình duyệt **nhận diện loại dữ liệu** người dùng sắp điền; nó không bắt buộc trình duyệt phải tự điền và không có nghĩa hệ thống đã xác minh dữ liệu.

Các token thường dùng:

| Token | Ý nghĩa |
| --- | --- |
| `name` | Tên đầy đủ |
| `given-name` | Thành phần tên gọi |
| `additional-name` | Thành phần tên bổ sung |
| `family-name` | Thành phần họ/tên gia đình |
| `nickname` | Tên gọi tùy chọn |
| `organization` | Tổ chức |
| `street-address` | Phần địa chỉ đường/điểm nhận nhiều dòng |
| `address-line1` | Dòng 1 địa chỉ |
| `address-line2` | Dòng bổ sung |
| `address-line3` | Dòng bổ sung thứ ba |
| `address-level1` … `address-level4` | Các cấp hành chính từ rộng đến chi tiết |
| `postal-code` | Mã bưu chính |
| `country` | Mã quốc gia |
| `country-name` | Tên quốc gia |
| `email` | Email |
| `tel` | Số điện thoại |
| `language` | Ngôn ngữ ưu tiên của người dùng (khi thật sự thu thập) |

### Thứ tự token có quy tắc

```html
<!-- Nhóm giao hàng: đúng thứ tự -->
<input name="recipientName" autocomplete="shipping name">

<!-- Một nhóm tách biệt trong form phức tạp -->
<input name="billingPostalCode"
       autocomplete="section-invoice billing postal-code">
```

Cú pháp chi tiết theo thứ tự khái quát:

```text
[section-<id>] [shipping|billing] <tên-trường-autofill>
```

Ví dụ:

```html
<textarea name="shippingStreet"
          autocomplete="section-destination shipping street-address"></textarea>

<input name="billingRegion"
       autocomplete="section-invoice billing address-level1">
```

`section-*` phải đứng trước khi dùng; `shipping` hoặc `billing` định rõ nhóm mục đích; token cuối mô tả loại dữ liệu.

**Không đặt `autocomplete="city"` hoặc `"state"` chỉ vì đó là nhãn tiếng Anh quen thuộc.** Theo token hiện hành, dùng `address-level2` và `address-level1` khi đúng ý nghĩa. Một số tài liệu cũ hoặc wiki nháp có tên khác; khi triển khai hãy theo HTML Standard/MDN hiện hành.

## 19. Giao hàng và hóa đơn: hai bộ dữ liệu không nên trộn

Một đơn hàng có thể giao tới người nhận A nhưng lập hóa đơn theo địa chỉ B. Phải giữ đúng nguồn dữ liệu.

```html
<fieldset>
  <legend>Địa chỉ giao hàng</legend>

  <label for="ship-name">Tên người nhận</label>
  <input id="ship-name"
         name="shippingName"
         autocomplete="section-shipping shipping name">

  <label for="ship-street">Địa chỉ chi tiết</label>
  <textarea id="ship-street"
            name="shippingStreet"
            autocomplete="section-shipping shipping street-address"></textarea>
</fieldset>

<fieldset>
  <legend>Địa chỉ trên hóa đơn</legend>

  <label for="bill-name">Tên liên hệ trên hóa đơn</label>
  <input id="bill-name"
         name="billingName"
         autocomplete="section-billing billing name">

  <label for="bill-street">Địa chỉ chi tiết trên hóa đơn</label>
  <textarea id="bill-street"
            name="billingStreet"
            autocomplete="section-billing billing street-address"></textarea>
</fieldset>
```

Sử dụng `section-shipping` và `section-billing` giúp phân biệt **hai phạm vi tự điền**, đặc biệt khi tên các trường giống nhau. Tuy nhiên, việc trình duyệt có tự điền đúng từng ô hay không còn phụ thuộc engine, dữ liệu đã lưu và quyền người dùng.

### “Địa chỉ hóa đơn giống giao hàng” cần có cơ chế rõ

Một checkbox có thể giúp người dùng tránh nhập lại, nhưng **nó không tự sao chép dữ liệu**:

```html
<label>
  <input type="checkbox"
         name="sameAsShipping"
         value="yes">
  Địa chỉ trên hóa đơn giống địa chỉ giao hàng
</label>
```

Để có chức năng thật:

- Máy chủ có thể nhận `sameAsShipping=yes` và dùng địa chỉ giao hàng khi xử lý hóa đơn.
- Hoặc JavaScript sao chép giá trị/tạm ẩn nhóm billing, nhưng phải **không làm mất nội dung đã nhập** và cần có fallback.
- Không chỉ gắn `disabled` lên nhóm billing rồi mong dữ liệu ấy được gửi: control disabled **không tham gia gửi form**.

Với form HTML thuần, giải pháp đơn giản là **để máy chủ hiểu checkbox và các trường shipping** theo hợp đồng rõ ràng.

## 20. Ngôn ngữ giao diện, quốc gia địa chỉ và locale khác nhau

Đừng coi `lang="vi"` đồng nghĩa người dùng sống ở Việt Nam, hoặc `countryCode="JP"` có nghĩa tên người nhận bắt buộc viết bằng tiếng Nhật.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Ngôn ngữ giao diện | Văn bản đang hiển thị bằng ngôn ngữ nào? | `<html lang="vi">` |
| Quốc gia/vùng địa chỉ | Địa chỉ nhận hàng ở đâu? | `countryCode=JP` |
| Locale định dạng | Nên trình bày số, ngày, đơn vị theo quy ước nào? | `vi-VN`, `ja-JP`, `en-US` |
| Hệ chữ người dùng nhập | Họ viết tên/địa chỉ bằng hệ chữ gì? | Latin, Han, Arabic… |
| Hướng viết | Văn bản theo trái→phải hay phải→trái? | `dir="ltr"`, `dir="rtl"`, `dir="auto"` |

Một người dùng có thể truy cập giao diện tiếng Việt, gửi hàng tới Nhật Bản và nhập tên người nhận bằng chữ Nhật. **Không tự sửa tên theo ngôn ngữ giao diện**.

### Locale không nên là một cột suy ra từ IP

Ứng dụng có thể hỏi lựa chọn ngôn ngữ/định dạng, dùng cài đặt tài khoản hoặc gợi ý từ trình duyệt, nhưng **không phải lúc nào cũng có thể xác định chính xác vùng từ IP**. Nên cho người dùng lựa chọn và sửa, nhất là đối với giao hàng và thông tin pháp lý.

### `lang` và `dir` khác nhau

- `lang` mô tả **ngôn ngữ** để công nghệ hỗ trợ, trình duyệt xử lý phù hợp.
- `dir` mô tả **hướng văn bản**.
- Một trang tiếng Việt có thể chứa tên người dùng viết bằng chữ phải→trái; chỉ có `lang="vi"` chưa giải quyết hiển thị hỗn hợp hai hướng.

## 21. Chuỗi nhiều hướng: `dir="auto"` và `<bdi>`

Khi dữ liệu tên/địa chỉ có thể được nhập bằng chữ Arabic/Hebrew hoặc trộn với mã Latin, cần nghĩ đến **Unicode bidirectional text**.

Với đầu vào:

```html
<label for="recipient">Tên người nhận</label>
<input id="recipient"
       name="recipientName"
       type="text"
       dir="auto"
       autocomplete="shipping name">
```

`dir="auto"` cho trình duyệt chọn hướng cơ sở từ nội dung theo cơ chế chuẩn. Đây là **heuristic**, không phải phép phát hiện chính xác ngôn ngữ hoặc quốc gia.

Khi hiển thị chuỗi do người dùng cung cấp giữa văn bản tiếng Việt:

```html
<p>
  Người nhận:
  <bdi>ليلى أحمد</bdi>
  — mã đơn hàng #A102
</p>
```

`<bdi>` (*bidirectional isolation*) giúp cách sắp xếp chữ theo hai hướng **không làm rối** những phần ở xung quanh. Khi render tên lấy từ server, phải **escape HTML đúng cách**; không chèn chuỗi người dùng vào `innerHTML` không được kiểm soát.

### `dirname` nếu cần lưu thông tin hướng

```html
<label for="name-dir">Tên người nhận</label>
<input id="name-dir"
       name="recipientName"
       type="text"
       dir="auto"
       dirname="recipientDirection">
```

Khi gửi form, trình duyệt có thể gửi thêm trường `recipientDirection` chứa `ltr` hoặc `rtl`, bên cạnh `recipientName`. Đây chỉ là thông tin **hướng hiển thị**, không phải tên ngôn ngữ hoặc dữ liệu tin cậy để phân quyền. Chỉ thêm `dirname` nếu ứng dụng thật sự cần dùng, và kiểm tra trên trình duyệt mục tiêu.

### Không áp dụng `dir="rtl"` cho mọi trường chỉ vì địa chỉ ở vùng RTL

Tên riêng, số điện thoại, mã bưu chính hoặc email trong cùng trang có thể có hướng khác. Dùng cơ chế phù hợp từng trường; kiểm tra hiển thị thực tế, đặc biệt với dấu câu và chuỗi trộn.

## 22. Số điện thoại, email và thông tin liên hệ

Mặc dù trọng tâm là tên/địa chỉ, form giao hàng thường cần thêm thông tin liên hệ.

```html
<label for="phone">Số điện thoại liên hệ</label>
<input id="phone"
       name="phone"
       type="tel"
       autocomplete="shipping tel">

<label for="email">Email nhận xác nhận</label>
<input id="email"
       name="email"
       type="email"
       autocomplete="shipping email">
```

- `type="tel"` thường mở bàn phím điện thoại phù hợp trên thiết bị di động, **không tự xác thực số điện thoại quốc tế**.
- `type="email"` cung cấp hành vi và kiểm tra định dạng email của trình duyệt, nhưng không chứng minh email tồn tại hoặc người dùng sở hữu địa chỉ ấy.
- Không dùng `type="number"` cho số điện thoại: dấu `+`, số 0 đầu và các ký tự định dạng có thể có ý nghĩa.
- Không ép mọi số điện thoại vào một độ dài cố định hoặc một mã quốc gia vì giao hàng có thể cần liên hệ ở vùng khác.

Nếu hệ thống yêu cầu số liên hệ quốc tế chuẩn hóa, nên có quy trình xác nhận mã quốc gia và định dạng ở backend, không chỉ dựa vào `pattern` viết cho một địa phương.

### Không thu thập thêm thông tin nếu không dùng

Nếu dịch vụ chỉ cấp bài học điện tử, thường không cần số điện thoại giao hàng hay địa chỉ nhà. Nguyên tắc **tối thiểu hóa dữ liệu** giảm rủi ro, công sức nhập và trách nhiệm bảo vệ.

## 23. Mô hình dữ liệu: giữ bản gốc và thông tin có cấu trúc

HTML form là giao diện nhập, còn **hợp đồng dữ liệu** phải được thiết kế độc lập và rõ mục đích.

Ví dụ một đối tượng dữ liệu phía ứng dụng (mang tính minh họa, không phải chuẩn dữ liệu duy nhất):

```json
{
  "recipient": {
    "displayNameOriginal": "Nguyễn Thị Mai",
    "nameParts": null
  },
  "shippingAddress": {
    "countryCode": "VN",
    "streetAddress": "12 đường Ví Dụ, tòa nhà A, phòng 305",
    "region": "",
    "locality": "",
    "postalCode": ""
  },
  "contact": {
    "phone": "",
    "email": ""
  }
}
```

Điều quan trọng:

- `displayNameOriginal` giữ tên do người dùng cung cấp.
- `nameParts: null` nghĩa là **chưa thu/thẩm định các thành phần**, không phải “không có họ”.
- `countryCode` có thể là mã ISO nếu được chọn trong danh mục hợp lệ.
- `postalCode` vẫn là **chuỗi**, kể cả khi chỉ gồm chữ số.
- `region`/`locality` có thể rỗng khi ứng dụng chưa yêu cầu; server cần kiểm tra theo loại đơn hàng/địa bàn.
- Giá trị rỗng, thiếu field và `null` có **ngữ nghĩa khác nhau** trong hợp đồng dữ liệu; cần quy định rõ.

### Không dùng tên/địa chỉ làm ID chính

Tên có thể đổi hoặc trùng nhau; địa chỉ có thể chỉnh sửa. Hồ sơ người dùng/đơn hàng cần **định danh hệ thống** riêng. Nếu doanh nghiệp muốn lập chỉ mục địa chỉ hay tìm trùng, hãy dùng công cụ/khóa bổ trợ phù hợp và luôn có cơ chế sửa lỗi.

### Không tự bỏ thông tin người dùng khi chuẩn hóa

Ví dụ, nếu dữ liệu “Tòa A, tầng 7” được nhập vào `streetAddress`, một bộ phân tách tự động không nên âm thầm xóa tầng vì không khớp mô hình đường phố của một vùng khác.

## 24. HTML và dữ liệu gửi: `FormData` không tự chuẩn hóa vùng

Một form có thể gửi:

```html
<form id="contact" action="/ho-so" method="post">
  <label for="full-name">Tên người nhận</label>
  <input id="full-name" name="recipientName"
         type="text"
         autocomplete="name"
         value="Nguyễn Thị Mai">

  <label for="country">Quốc gia</label>
  <select id="country" name="countryCode">
    <option value="VN" selected>Việt Nam</option>
    <option value="JP">Nhật Bản</option>
  </select>

  <label for="postal">Mã bưu chính (nếu có)</label>
  <input id="postal" name="postalCode" type="text"
         autocomplete="postal-code"
         value="00123">

  <button type="submit">Lưu thông tin</button>
</form>
```

Kiểm tra trong Console mà **không gửi HTTP request**:

```js
const form = document.querySelector("#contact");
const data = new FormData(form);

console.log([...data.entries()]);
// [
//   ["recipientName", "Nguyễn Thị Mai"],
//   ["countryCode", "VN"],
//   ["postalCode", "00123"]
// ]
```

`FormData` thu các cặp tên–giá trị đủ điều kiện **ở thời điểm gọi**; nó không tự chuẩn hóa tên, không cắt khoảng trắng theo phong tục vùng và không tự biết mã bưu chính nào hợp lệ.

### Khi gửi GET/POST

- GET thường đưa dữ liệu tên/địa chỉ vào **URL query** — điều này có thể làm lộ dữ liệu riêng tư trong lịch sử, log hoặc liên kết chia sẻ.
- POST thường đưa dữ liệu form vào **request body**, thích hợp hơn với tác vụ lưu thông tin; nhưng vẫn cần **HTTPS**, kiểm tra quyền và xử lý server.
- `autocomplete` chỉ là **gợi ý tự điền**, không thay thế `name` để gửi dữ liệu.
- Giá trị từ input bị `disabled` sẽ **không được gửi** theo cơ chế form; đừng dùng disabled cho trường backend bắt buộc phải nhận.

**Ưu tiên POST cho việc thu địa chỉ cá nhân**, với cơ chế bảo vệ phù hợp; không đặt tên/địa chỉ nhạy cảm vào URL chỉ vì muốn thử nhanh.

## 25. Xác thực theo vùng: ít luật giả định, nhiều phản hồi hữu ích

### Client-side validation hỗ trợ trải nghiệm

HTML có thể dùng `required` cho các trường thật sự thiết yếu:

```html
<label for="recipient-required">Tên người nhận</label>
<input id="recipient-required"
       name="recipientName"
       type="text"
       required>

<label for="address-required">Địa chỉ chi tiết</label>
<textarea id="address-required"
          name="streetAddress"
          required></textarea>
```

Nhưng:

- `required` chỉ kiểm tra điều kiện theo HTML, **không xác minh một tên thật**.
- Không nên quy định “ít nhất hai từ” cho tên người.
- Không dùng `type="number"` cho mã bưu chính.
- Không tạo regex mã bưu chính toàn cầu.
- Nếu quốc gia không yêu cầu mã trong quy trình, không đặt `required` cố định.
- Với vùng có nhiều cấp hành chính, không ép toàn bộ level1–level4 thành bắt buộc nếu không có dữ liệu thực tế chứng minh cần.

### Server-side validation là bắt buộc

Máy chủ cần kiểm tra:

1. Quyền cập nhật địa chỉ/hồ sơ.
2. Quốc gia/vùng có thuộc phạm vi dịch vụ hỗ trợ không.
3. Tên người nhận/địa chỉ có dữ liệu đủ để xử lý.
4. Mã bưu chính có cần và có phù hợp theo loại địa chỉ/nhà vận chuyển không.
5. Độ dài, ký tự điều khiển và các đầu vào nguy hiểm theo **quy tắc dữ liệu**, không vì định kiến ngôn ngữ.
6. Dữ liệu tham chiếu hành chính có cập nhật không.
7. Các trường liên hệ có được xử lý theo mục đích và quyền riêng tư không.
8. Trường nào do hệ thống tính/đối soát phải được lấy từ nguồn tin cậy, không từ một input readonly/hidden tùy ý.

### Đừng âm thầm “sửa” tên

Nếu một tên không khớp quy định của đối tác vận chuyển, nên báo rõ trường nào cần kiểm tra hoặc đề nghị người dùng cung cấp **bản phiên âm bổ sung**, thay vì tự động xóa dấu/đổi thứ tự mà không có thông báo.

## 26. Dùng danh mục hành chính: có lợi nhưng phải có nguồn và cập nhật

Một biểu mẫu theo một quốc gia cụ thể có thể cung cấp dropdown tỉnh/bang/thành phố để giảm lỗi gõ và giúp khớp mã đơn vị. Tuy nhiên, hệ thống phải tính đến:

- Danh mục cấp hành chính **thay đổi theo thời gian**.
- Tên địa danh có thể có **nhiều cách viết/ngôn ngữ**.
- Một số địa chỉ hợp lệ không khớp danh mục ngay lập tức do dữ liệu chưa cập nhật.
- Người dùng đang ở vùng không nằm trong thị trường hỗ trợ hoặc có địa chỉ giao hàng đặc biệt.
- “Quận/huyện” không tồn tại theo cùng kiểu tại mọi quốc gia.
- Một menu chọn phụ thuộc JavaScript có thể **không hoạt động khi script lỗi**.

### Phương án nền tảng không phụ thuộc JS

```html
<label for="region-text">Tỉnh/bang/vùng tương đương</label>
<input id="region-text"
       name="region"
       type="text"
       autocomplete="shipping address-level1">

<label for="locality-text">Thành phố hoặc địa phương</label>
<input id="locality-text"
       name="locality"
       type="text"
       autocomplete="shipping address-level2">
```

Hãy cho người dùng nhập **văn bản có thể sửa được** rồi server đối soát và đề nghị điều chỉnh khi cần. Với sản phẩm có danh mục chính xác, có thể thêm giao diện chọn gợi ý, nhưng **không xóa đường nhập tay hợp lệ** chỉ vì backend chưa tìm được địa danh.

### Không biến mã địa phương thành nhãn

Nếu danh mục trả mã `"REGION-123"`, giao diện nên hiện tên địa phương phù hợp ngôn ngữ người dùng. Mã được gửi trong `value` có thể là dữ liệu máy đọc, còn tên cần giữ dễ hiểu đối với con người.

## 27. Thiết kế tăng cường dần khi thay đổi quốc gia

Một giao diện nâng cao có thể đổi nhãn từ “Tỉnh/bang/vùng” thành “Prefecture” khi quốc gia thay đổi. Nhưng **bản HTML ban đầu vẫn phải có nhãn đủ khái quát để dùng không cần script**.

HTML:

```html
<label for="country-ui">Quốc gia/vùng</label>
<select id="country-ui" name="countryCode" required>
  <option value="">-- Chọn --</option>
  <option value="VN">Việt Nam</option>
  <option value="JP">Nhật Bản</option>
  <option value="US">Hoa Kỳ</option>
</select>

<label id="region-label" for="region-ui">
  Tỉnh/bang/vùng tương đương
</label>
<input id="region-ui"
       name="region"
       autocomplete="shipping address-level1">
```

JavaScript **không bắt buộc**, chỉ nâng cấp nhãn:

```js
const country = document.querySelector("#country-ui");
const regionLabel = document.querySelector("#region-label");

const labels = {
  VN: "Tỉnh/thành hoặc đơn vị tương ứng",
  JP: "Prefecture/đơn vị tương ứng",
  US: "State",
};

function syncRegionLabel() {
  regionLabel.textContent =
    labels[country.value] || "Tỉnh/bang/vùng tương đương";
}

country.addEventListener("change", syncRegionLabel);
syncRegionLabel();
```

Ưu điểm:

- Giá trị `input#region-ui` **không bị xóa hoặc tạo lại** khi đổi quốc gia.
- `label for`/`id` vẫn kết nối đúng.
- Nếu script không tải, form vẫn có nhãn tổng quát và input hoạt động.
- Không tự làm một trường `required` chỉ vì vừa đổi quốc gia; quy tắc required phải theo đúng nghiệp vụ.
- Ví dụ chỉ hỗ trợ ba quốc gia trong select; sản phẩm thực tế cần dữ liệu quốc gia đủ phạm vi kinh doanh.

### Những việc nâng cao cần cân nhắc thêm

Nếu thật sự phải thay số lượng trường theo vùng, nên dùng **schema theo quốc gia** đã được duyệt, giữ lại dữ liệu người dùng khi chuyển vùng, cập nhật nhãn và autocomplete token đúng và kiểm thử khả năng tiếp cận. Không dùng `innerHTML` với dữ liệu người dùng không được xử lý an toàn.

## 28. Khả năng tiếp cận của form đa vùng

### Mỗi điều khiển cần một nhãn rõ

```html
<label for="street-a11y">Địa chỉ chi tiết</label>
<textarea id="street-a11y"
          name="streetAddress"
          autocomplete="street-address"
          aria-describedby="street-help"></textarea>

<p id="street-help">
  Ghi số nhà, đường, tòa nhà, tầng hoặc căn hộ nếu có.
</p>
```

`aria-describedby` liên kết hướng dẫn bổ sung, không thay nhãn. Trường phải có tên truy cập lấy từ `label` hoặc cơ chế phù hợp.

### Dùng `fieldset`/`legend` để nhóm

```html
<fieldset>
  <legend>Thông tin giao hàng</legend>
  <!-- Các label/input của người nhận và địa chỉ -->
</fieldset>
```

`legend` cho biết các trường cùng phục vụ câu hỏi/tác vụ nào. Nếu có hai nhóm giao hàng và hóa đơn, tên nhóm giúp người dùng trình đọc màn hình phân biệt.

### Thông báo lỗi phải nói rõ điều gì cần sửa

Đừng chỉ báo “Địa chỉ không hợp lệ” khi người dùng đã điền theo quy tắc địa phương. Nên báo:

> “Chúng tôi chưa xác định được mã bưu chính cho quốc gia đã chọn. Bạn có thể kiểm tra lại hoặc tiếp tục bằng địa chỉ chi tiết để chúng tôi xác nhận thủ công.”

Chỉ đưa một thông báo như vậy khi **hệ thống thật sự có quy trình xác nhận thủ công**. Đừng hứa một cách phục hồi không được backend hỗ trợ.

### Không chỉ dựa vào màu, placeholder hoặc cờ đỏ

Nhãn “Mã bưu chính (nếu có)” rõ hơn một placeholder “12345”; các trường bắt buộc phải được diễn đạt bằng chữ và thuộc tính HTML phù hợp, không chỉ dấu hoa thị thiếu giải thích.

### Bàn phím và thứ tự DOM

Nếu giao diện đổi thứ tự theo quốc gia, hãy bảo đảm **thứ tự Tab/đọc** vẫn tương ứng. Không dùng CSS `order` để thay đổi hình thức mà không kiểm tra thứ tự DOM.

## 29. Bảo mật và quyền riêng tư của tên, địa chỉ

Tên và địa chỉ liên hệ có thể là **dữ liệu cá nhân**. Form đúng HTML vẫn cần một hệ thống xử lý dữ liệu an toàn.

Nên:

1. Giải thích vì sao cần tên/địa chỉ và giữ trong bao lâu theo chính sách áp dụng.
2. Dùng HTTPS khi truyền dữ liệu.
3. Chỉ yêu cầu các trường phục vụ mục đích rõ ràng.
4. Hạn chế truy cập ở backend theo vai trò/quyền.
5. Không đưa dữ liệu địa chỉ riêng tư vào URL GET và log công khai.
6. Escape khi hiển thị lại chuỗi người dùng để tránh XSS.
7. Không dùng tên/địa chỉ để suy ra giới, dân tộc hoặc quyền của người dùng.
8. Cho phép chỉnh sửa khi người dùng phát hiện lỗi, theo quy trình và nghĩa vụ pháp lý của hệ thống.
9. Không mặc định công khai tên người nhận và địa chỉ trên trang kết quả.
10. Kiểm tra mã quốc gia và vùng từ đầu vào; không tin tuyệt đối vào `select`, input disabled hay hidden.

### Tên có thể chứa ký tự giống dấu HTML

Nếu người dùng nhập tên chứa `&`, dấu nháy hoặc ký tự đặc biệt, việc hiển thị lại phải dùng API/escaping an toàn:

```js
const nameToShow = "A&B"; // Ví dụ dữ liệu đã được server xác thực.
document.querySelector("#recipient-output").textContent = nameToShow;
```

`textContent` hiển thị văn bản mà không phân tích nó thành HTML. Khi render server-side, framework/templating phải escape dữ liệu tương ứng, không chèn trực tiếp chuỗi vào HTML.

## 30. Mẫu HTML hoàn chỉnh: địa chỉ giao hàng đa vùng

Mẫu này ưu tiên một form **tự chứa, không phụ thuộc JavaScript**, dùng được cho nhiều cách viết tên/địa chỉ. Các URL và dữ liệu giao hàng chỉ minh họa; ứng dụng thật cần endpoint xác thực và quản lý phạm vi quốc gia được hỗ trợ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thông tin người nhận và địa chỉ giao hàng</title>

  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 44rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #17212b;
      background: #fff;
    }

    label {
      display: block;
      margin-top: 1rem;
      font-weight: 600;
    }

    input, textarea, button {
      font: inherit;
      width: 100%;
      box-sizing: border-box;
      padding: 0.55rem;
    }

    fieldset {
      margin: 1rem 0;
      padding: 1rem;
    }

    input:focus-visible,
    textarea:focus-visible,
    button:focus-visible {
      outline: 3px solid #2459a4;
      outline-offset: 2px;
    }

    .note {
      font-size: 0.95rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Thông tin giao hàng</h1>

    <p>
      Ghi tên và địa chỉ theo cách được sử dụng
      tại nơi nhận hàng. Những trường ghi “nếu có”
      không bắt buộc.
    </p>

    <form action="/giao-hang/luu"
          method="post"
          accept-charset="UTF-8">
      <fieldset>
        <legend>Người nhận</legend>

        <label for="recipient-name">Tên người nhận hàng</label>
        <input id="recipient-name"
               name="recipientName"
               type="text"
               autocomplete="shipping name"
               dir="auto"
               required>

        <label for="recipient-phone">
          Điện thoại liên hệ (nếu có)
        </label>
        <input id="recipient-phone"
               name="phone"
               type="tel"
               autocomplete="shipping tel">
      </fieldset>

      <fieldset>
        <legend>Địa chỉ</legend>

        <label for="country-name">
          Quốc gia hoặc vùng lãnh thổ nhận hàng
        </label>
        <input id="country-name"
               name="countryName"
               type="text"
               autocomplete="shipping country-name"
               aria-describedby="country-help"
               required>
        <p id="country-help" class="note">
          Viết tên quốc gia theo cách bạn biết.
          Hệ thống sẽ kiểm tra phạm vi giao hàng
          trước khi xác nhận.
        </p>

        <label for="street-address">
          Địa chỉ chi tiết
        </label>
        <textarea id="street-address"
                  name="streetAddress"
                  autocomplete="shipping street-address"
                  aria-describedby="street-help"
                  dir="auto"
                  rows="4"
                  required></textarea>
        <p id="street-help" class="note">
          Số nhà, đường, khu, tòa nhà, tầng hoặc
          căn hộ khi phù hợp. Không cần nhắc lại
          quốc gia trong ô này.
        </p>

        <label for="locality">
          Thành phố hoặc địa phương (nếu có)
        </label>
        <input id="locality"
               name="locality"
               type="text"
               autocomplete="shipping address-level2"
               dir="auto">

        <label for="region">
          Tỉnh, bang hoặc vùng tương đương (nếu có)
        </label>
        <input id="region"
               name="region"
               type="text"
               autocomplete="shipping address-level1"
               dir="auto">

        <label for="postal-code">
          Mã bưu chính (nếu địa chỉ có)
        </label>
        <input id="postal-code"
               name="postalCode"
               type="text"
               autocomplete="shipping postal-code">
      </fieldset>

      <button type="submit">Lưu thông tin giao hàng</button>
    </form>
  </main>
</body>
</html>
```

### Vì sao mẫu này linh hoạt?

- Chỉ có **một ô tên người nhận**, không ép họ/tên theo kiểu Anh.
- `country-name` cho phép nhập quốc gia/vùng như văn bản, không giả vờ danh sách ba nước là đủ cho toàn cầu.
- `street-address` có nhiều dòng để chứa thông tin địa phương.
- `locality` và `region` để tùy chọn trong mẫu minh họa, không giả định nước nào cũng có cùng cấu trúc.
- `postalCode` là chuỗi và không có regex toàn cầu.
- `autocomplete` có ngữ nghĩa phù hợp; hỗ trợ tự điền là **khả năng**, không phải bảo đảm.
- `dir="auto"` giúp một số chuỗi có hướng khác tiếng Việt hiển thị thuận hơn.
- `label`/`fieldset`/`legend` tạo cấu trúc trợ năng.
- Form POST hoạt động theo HTML gốc nếu server có endpoint tương ứng; CSS/JS không phải điều kiện để thu dữ liệu.

### Giới hạn của mẫu này

Một ứng dụng vận chuyển thật có thể cần:

- Danh mục quốc gia/vùng được hỗ trợ thay vì ô nhập văn bản tự do.
- Một số thành phần hành chính bắt buộc theo quốc gia/dịch vụ.
- Mã vùng theo nhà vận chuyển và quy tắc giao hàng.
- Kiểm tra địa chỉ có tồn tại hoặc có thể giao tới.
- Mẫu nhập thứ tự khác nhau theo vùng.
- Xác nhận thông tin ở bước tiếp theo.

Tất cả phải dựa trên yêu cầu dịch vụ và dữ liệu địa phương đáng tin cậy, không chỉ một danh sách regex. **Không tuyên bố form này một mình xác minh được mọi địa chỉ trên thế giới.**

## 31. Kiểm thử đa vùng: ma trận tình huống

Trước khi xuất bản, thử **dữ liệu đa dạng**, không chỉ tên/địa chỉ của nhóm phát triển.

| Tình huống | Đầu vào/điều kiện thử | Cần kiểm tra |
| --- | --- | --- |
| Tên tiếng Việt có dấu | `Nguyễn Thị Mai` | Lưu, hiển thị và tìm lại đúng dấu |
| Tên rất ngắn | `A` | Không bị từ chối chỉ vì ít ký tự |
| Tên không dấu cách | `李明` | Không buộc có hai từ |
| Tên có dấu nháy | `O'Connor` | Không bị cắt/lỗi HTML/SQL |
| Tên nhiều thành phần | `Ana María García López` | Không tự lấy từ cuối làm họ |
| Hướng RTL | Tên bằng Arabic hoặc Hebrew | Hiển thị không đảo dấu câu/mã |
| Ký tự kết hợp | Văn bản Unicode có dấu kết hợp | Không mất dữ liệu khi gửi/lưu |
| Địa chỉ căn hộ | Có tòa nhà/tầng/căn hộ | Không mất phần bổ sung |
| Vùng ít cấp hành chính | Không có level3/level4 | Không bắt điền “N/A” |
| Mã bưu chính có chữ | Mã địa phương chứa chữ | Không bị `type=number` cấm |
| Mã bưu chính có số 0 đầu | `00123` trong tình huống minh họa | Không bị chuyển thành `123` |
| Không cần mã bưu chính | Trường hợp dịch vụ cho phép | Có thể bỏ trống |
| Shipping khác billing | Hai bộ địa chỉ | Autofill không điền lẫn |
| Bật autocomplete | Dữ liệu trình duyệt đã lưu | Điền đúng trường khi UA hỗ trợ |
| Tắt autocomplete/autofill | Người dùng nhập tay | Form vẫn hoạt động |
| Tắt JavaScript | Gửi POST bình thường | Không mất trường hoặc nhãn |
| CSS không tải | Đọc theo DOM | Thứ tự và nhãn vẫn hợp lý |
| Mạng chậm/mất kết nối | Gửi và gặp lỗi | Không báo lưu thành công giả |
| Trình đọc màn hình | Duyệt label/legend | Có tên và nhóm rõ nghĩa |
| Thu hẹp viewport | Mobile/zoom | Không bị che trường/nút |
| Thay quốc gia sau khi nhập | Đổi country | Không xóa tên/địa chỉ đã gõ |
| Server từ chối | Quốc gia chưa được hỗ trợ | Báo lý do, cho sửa, không giả thành công |

### DevTools: kiểm tra cấu trúc và dữ liệu gửi

Với form mẫu hoặc form đang thử:

```js
const form = document.querySelector("form");
const data = new FormData(form);

for (const [key, value] of data.entries()) {
  console.log(key, value);
}
```

Quan sát tên trường, giá trị Unicode và mã bưu chính có số 0 đầu. `FormData` **không chứng minh server đã nhận**; khi cần thử end-to-end, dùng endpoint test và xem Network/response.

**Không dùng dữ liệu cá nhân thật để chia sẻ ảnh chụp DevTools hoặc log kiểm thử** nếu không có lý do và biện pháp bảo vệ phù hợp.

## 32. Những lỗi thường gặp và cách sửa

### Lỗi 1: Hai trường “First name” và “Last name” bắt buộc trên toàn cầu

```html
<input name="firstName" required>
<input name="lastName" required>
```

**Sửa:** khi không có yêu cầu tách rõ, dùng một trường tên đầy đủ `autocomplete="name"`. Nếu cần thành phần, đặt tên chính xác và để người dùng tự xác nhận.

### Lỗi 2: Dùng `pattern="[A-Za-z ]+"` cho họ tên

Loại mất nhiều tên hợp lệ và chữ có dấu. **Sửa:** cho phép Unicode phù hợp, xử lý độ dài và dữ liệu nguy hiểm tại server thay vì ép bộ chữ Latin ASCII.

### Lỗi 3: Tự hoán đổi thứ tự tên theo dấu cách

Một vài trường hợp trùng với kỳ vọng không chứng minh thuật toán đúng. **Sửa:** giữ tên gốc, yêu cầu xác nhận nếu có nhu cầu tạo các thành phần.

### Lỗi 4: Dùng `type="number"` cho postal code

Mất số 0 đầu, không nhập được chữ. **Sửa:** `type="text"` và token `postal-code`.

### Lỗi 5: Bắt mọi quốc gia dùng ZIP năm chữ số

```html
<input name="postalCode"
       pattern="[0-9]{5}"
       required>
```

**Sửa:** áp dụng quy tắc địa phương khi thật sự cần; không gắn pattern toàn cầu. Đừng đẩy người dùng phải gõ mã giả chỉ để gửi.

### Lỗi 6: “State” và “ZIP” là nhãn cho mọi địa chỉ

**Sửa:** dùng nhãn tổng quát “Tỉnh/bang/vùng”, “Mã bưu chính”; có thể địa phương hóa nhãn theo quốc gia khi có dữ liệu.

### Lỗi 7: Luôn yêu cầu đủ bốn cấp `address-level`

Không phải quốc gia nào cũng có bốn cấp cần thu. **Sửa:** chỉ hỏi các cấp phục vụ nghiệp vụ.

### Lỗi 8: Có `autocomplete` nhưng thiếu `name` và `label`

Autofill có thể vẫn hoạt động trên một số môi trường, nhưng form không thể dựa vào đó để gửi dữ liệu đúng. **Sửa:** dùng `name` cho contract, `label` cho khả năng tiếp cận, `autocomplete` cho gợi ý tự điền.

### Lỗi 9: Dùng token không chuẩn như `autocomplete="province"`

**Sửa:** dùng `address-level1` theo HTML Standard; địa chỉ label có thể hiển thị chữ “Tỉnh” khi phù hợp.

### Lỗi 10: Coi `country-name` và `country` là cùng kiểu

Một bên là tên văn bản, bên kia là mã. **Sửa:** dùng đúng token theo `value`/contract backend.

### Lỗi 11: Đổi quốc gia bằng JavaScript rồi xóa dữ liệu đã nhập

**Sửa:** giữ state, không hủy/recreate input một cách tùy tiện; xác nhận trước khi bỏ dữ liệu; có fallback.

### Lỗi 12: Gắn `disabled` cho trường vẫn cần gửi

Trường disabled bị loại khỏi FormData. **Sửa:** xác định yêu cầu dữ liệu, thiết kế trường read-only (nếu phù hợp) hoặc để server suy ra nguồn tin cậy; không dùng CSS như một cách khóa dữ liệu.

### Lỗi 13: Để mọi địa chỉ trong request GET

**Sửa:** dùng POST + HTTPS cho việc lưu dữ liệu cá nhân và chính sách bảo vệ tương ứng.

### Lỗi 14: Dùng `<address>` như container bất kỳ cho form địa chỉ

`<address>` trong HTML dùng cho **thông tin liên hệ của article hoặc phần tử body gần nhất theo ngữ nghĩa**, không phải phần tử “bọc một cụm trường địa chỉ” chung của mọi form.

```html
<!-- Không nên dùng address như container form mặc định -->
<address>
  <input name="shippingStreet">
</address>
```

**Sửa:** dùng `fieldset`/`legend` để nhóm trường nhập giao hàng; `address` chỉ khi nội dung thật sự là thông tin liên hệ theo ý nghĩa phần tử.

### Lỗi 15: Bỏ dấu hoặc chuyển tên thành ASCII trước khi lưu

**Sửa:** lưu nguyên bản Unicode phù hợp, tạo khóa tìm kiếm/phiên âm riêng khi có nhu cầu có thể giải thích.

### Lỗi 16: Tin autofill là nguồn sự thật

Autofill có thể cung cấp dữ liệu cũ hoặc không phù hợp đơn hiện tại. **Sửa:** người dùng phải xem và xác nhận; máy chủ kiểm tra điều kiện giao hàng.

### Lỗi 17: Dùng IP/`lang` để tự chọn quốc gia giao hàng mà không cho sửa

**Sửa:** gợi ý khi hợp lý, nhưng luôn cho người dùng xác nhận nơi nhận thực tế.

### Lỗi 18: Giả định mã hành chính không bao giờ thay đổi

**Sửa:** quản trị danh mục, lưu lịch sử/phiên bản nếu nghiệp vụ cần, có cơ chế sửa địa chỉ không còn khớp.

## 33. Bài thực hành: một form phục vụ ba vùng

**Bối cảnh:** một nền tảng học tập muốn gửi bộ tài liệu giấy tới người học ở Việt Nam, Nhật Bản và Hoa Kỳ (ba thị trường hỗ trợ của ví dụ). Hệ thống bắt buộc nhận:

- Tên người nhận **một trường**, không tự chia họ/tên.
- Quốc gia bằng **mã** `VN`, `JP` hoặc `US`.
- Địa chỉ chi tiết **nhiều dòng**.
- Địa phương và vùng hành chính: có thể điền khi phù hợp.
- Mã bưu chính: **chuỗi**, và có thể để trống trong form cơ bản; server áp dụng điều kiện theo nơi giao/nhà vận chuyển.
- Email liên hệ tùy chọn.
- Form POST có nhãn, khả năng truy cập bàn phím và không phụ thuộc JavaScript.

Mã ban đầu có lỗi:

```html
<form action="/giao-hang/luu" method="get">
  <label>First name <input name="first" required></label>
  <label>Last name <input name="last" required></label>

  <label>State <input name="state" required></label>
  <label>ZIP <input name="zip"
                    type="number"
                    required></label>

  <button type="button">Save</button>
</form>
```

**Yêu cầu:**

1. Thay hai trường bắt buộc `first/last` bằng một trường tên người nhận có `autocomplete` thích hợp.
2. Sửa form thành POST, nút `type="submit"` và thêm `<meta charset="utf-8">` trong tài liệu hoàn chỉnh.
3. Dùng `select` cho ba quốc gia; gửi mã thay vì nhãn người dùng nhìn.
4. Dùng `textarea` cho phần địa chỉ chi tiết với `autocomplete="shipping street-address"`.
5. Đặt hai trường `region` và `locality` có autocomplete level phù hợp, không ép level3/4.
6. Sửa mã bưu chính thành `type="text"`, không dùng regex năm chữ số toàn cầu.
7. Thêm `fieldset/legend` và nhãn tương ứng; không dùng placeholder làm nhãn.
8. Dự đoán dữ liệu `FormData` khi người dùng nhập tên `Nguyễn Thị Mai`, chọn `JP` và mã bưu chính `00123` trong tình huống kiểm thử (mã chỉ dùng minh họa, không xác thực bưu chính của JP).
9. Nêu ít nhất bốn kiểm tra phía server.
10. Giải thích vì sao UI vẫn hoạt động khi script tắt và cần gì để thực sự giao hàng.
11. Đề xuất một cách thêm địa chỉ hóa đơn mà không khiến autofill trộn dữ liệu.
12. Nêu hai vấn đề bảo mật/quyền riêng tư của form địa chỉ.

<details>
<summary>Đáp án gợi ý và cách đối chiếu</summary>

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Giao tài liệu học</title>
</head>
<body>
  <main>
    <h1>Thông tin giao tài liệu</h1>

    <form id="shipping-form"
          action="/giao-hang/luu"
          method="post">
      <fieldset>
        <legend>Người nhận</legend>

        <label for="ship-name">Tên người nhận</label>
        <input id="ship-name"
               name="recipientName"
               autocomplete="shipping name"
               type="text"
               dir="auto"
               required>

        <label for="ship-email">Email liên hệ (nếu có)</label>
        <input id="ship-email"
               name="email"
               type="email"
               autocomplete="shipping email">
      </fieldset>

      <fieldset>
        <legend>Địa chỉ giao hàng</legend>

        <label for="ship-country">Quốc gia nhận</label>
        <select id="ship-country"
                name="countryCode"
                autocomplete="shipping country"
                required>
          <option value="">-- Chọn --</option>
          <option value="VN">Việt Nam</option>
          <option value="JP">Nhật Bản</option>
          <option value="US">Hoa Kỳ</option>
        </select>

        <label for="ship-street">Địa chỉ chi tiết</label>
        <textarea id="ship-street"
                  name="streetAddress"
                  autocomplete="shipping street-address"
                  rows="4"
                  required></textarea>

        <label for="ship-locality">
          Thành phố/địa phương (nếu có)
        </label>
        <input id="ship-locality"
               name="locality"
               autocomplete="shipping address-level2">

        <label for="ship-region">
          Tỉnh/bang/vùng tương đương (nếu có)
        </label>
        <input id="ship-region"
               name="region"
               autocomplete="shipping address-level1">

        <label for="ship-postal">
          Mã bưu chính (nếu có)
        </label>
        <input id="ship-postal"
               name="postalCode"
               type="text"
               autocomplete="shipping postal-code">
      </fieldset>

      <button type="submit">Lưu địa chỉ giao hàng</button>
    </form>
  </main>
</body>
</html>
```

**FormData kiểm thử:**

```js
const form = document.querySelector("#shipping-form");
console.log([...new FormData(form).entries()]);
```

Nếu người dùng nhập tên `Nguyễn Thị Mai`, chọn `JP`, nhập địa chỉ chi tiết `Tòa nhà ví dụ, phòng 12` và điền mã `00123`, các trường chính tương đương:

```text
recipientName = Nguyễn Thị Mai
email = ""
countryCode = JP
streetAddress = Tòa nhà ví dụ, phòng 12
locality = ""
region = ""
postalCode = 00123
```

**`00123` là dữ liệu kiểm tra việc giữ số 0 đầu, không được coi là mã bưu chính hợp lệ cho quốc gia JP.** FormData thu nguyên chuỗi; server phải áp dụng quy tắc địa chỉ/vận chuyển thực tế.

**Kiểm tra server nên có:**

1. Mã quốc gia thuộc đúng danh mục được hỗ trợ.
2. Tên và địa chỉ không rỗng/không vượt giới hạn dữ liệu.
3. Cấu trúc địa chỉ có đủ để nhà vận chuyển xử lý tại vùng đã chọn.
4. Mã bưu chính, nếu cần, phù hợp phạm vi quốc gia/vùng và quy định nhà vận chuyển.
5. Quyền của người dùng, bảo vệ CSRF khi có trạng thái đăng nhập bằng cookie và quy tắc nghiệp vụ khác.
6. Escape dữ liệu khi hiển thị; không tin `value` của select chỉ vì do HTML tạo ra.

**Vì sao dùng được khi script tắt?** Vì form có `action`, `method`, `name`, label và nút submit HTML gốc. Nhưng **để thật sự giao hàng**, hệ thống còn phải xử lý request, đối soát địa chỉ, tạo đơn, xác nhận và kết nối nghiệp vụ vận chuyển.

**Nếu cần billing:** tạo nhóm riêng `fieldset` với `autocomplete="section-billing billing ..."` và contract backend riêng; thêm checkbox “Giống giao hàng” nếu server có quy tắc tương ứng.

**Quyền riêng tư:** không đưa địa chỉ vào GET; không hiển thị tên/địa chỉ công khai hoặc ghi log ngoài phạm vi cần thiết; dùng HTTPS và phân quyền.

</details>

## 34. Danh sách kiểm tra trước khi xuất bản

- [ ] Đã xác định rõ tên/địa chỉ được dùng cho mục đích nào?
- [ ] Không thu thập trường thừa chỉ vì hệ thống dữ liệu có sẵn cột?
- [ ] Tên đầy đủ được cho phép khi không cần tách thành phần?
- [ ] Nếu tách tên, các thành phần có nhãn rõ và được người dùng xác nhận?
- [ ] Không suy luận họ/tên toàn cầu từ vị trí từ đầu/cuối hoặc dấu cách?
- [ ] Không bắt tên phải có tối thiểu hai từ hoặc chỉ chứa ASCII?
- [ ] Hệ thống hỗ trợ Unicode/UTF-8 từ HTML tới server và lưu trữ?
- [ ] Không âm thầm bỏ dấu, đổi thứ tự hoặc ép viết hoa tên người dùng?
- [ ] Đã tách tên hiển thị, tên người nhận và tên pháp lý theo mục đích?
- [ ] Địa chỉ có đủ chỗ cho tòa nhà, căn hộ và thông tin địa phương?
- [ ] Đã chọn `street-address` hoặc `address-line1/2/3` phù hợp, không nhập trùng?
- [ ] `address-level1` đến `level4` chỉ được dùng khi đúng cấu trúc vùng?
- [ ] Không gắn nhãn “State/ZIP” cho mọi quốc gia?
- [ ] Mã bưu chính là chuỗi `type="text"`, có thể giữ số 0 đầu và chữ?
- [ ] Không dùng một regex bưu chính cho mọi vùng?
- [ ] Quốc gia có mã/tên tách rõ, danh mục được cập nhật và phạm vi hỗ trợ minh bạch?
- [ ] `autocomplete` có token hiện hành và thứ tự đúng, phân biệt shipping/billing?
- [ ] Không coi autocomplete là dữ liệu đã xác thực?
- [ ] `lang` của trang, `dir` của dữ liệu và locale định dạng được xử lý riêng?
- [ ] Các giá trị RTL hoặc hỗn hợp hướng được hiển thị đúng khi cần?
- [ ] `label`, `fieldset`/`legend` và hướng dẫn lỗi đủ rõ cho bàn phím/trình đọc màn hình?
- [ ] Không dùng placeholder làm nguồn tên duy nhất?
- [ ] Thay đổi quốc gia có giữ nguyên dữ liệu đã nhập, không xóa bất ngờ?
- [ ] Giao diện cơ bản gửi form không cần JavaScript?
- [ ] Khi gửi dữ liệu cá nhân, đã dùng POST/HTTPS và kiểm tra quyền phía server?
- [ ] Đã kiểm tra FormData giữ tên Unicode và mã bưu chính có số 0 đầu?
- [ ] Danh mục hành chính được quản trị theo thời điểm thay đổi?
- [ ] Đã thử nhiều cấu trúc tên/địa chỉ thật từ các vùng khác nhau?
- [ ] Lỗi server được giải thích để người dùng có cách sửa thay vì ép dữ liệu giả?
- [ ] Có phương án tiếp nhận địa chỉ chưa khớp danh mục nếu nghiệp vụ cho phép?

## 35. Ghi nhớ

- **Không có một mẫu tên/địa chỉ toàn cầu**. Đừng tự mặc định tên người gồm đúng “first/last” hoặc địa chỉ luôn có bang, thành phố, ZIP.
- **Ưu tiên trường tên đầy đủ** với `autocomplete="name"` khi chưa có nhu cầu bắt buộc tách thành phần. Nếu cần tách, hãy để người dùng xác nhận.
- **Giữ Unicode/UTF-8** từ HTML đến backend; đừng ép ASCII, bỏ dấu hoặc hoán đổi chuỗi tên tự động.
- **`street-address`** dùng cho phần địa chỉ chi tiết có thể nhiều dòng; **`address-line1/2/3`** dùng khi cần chia từng dòng.
- **`address-level1` đến `address-level4`** biểu thị các cấp hành chính tương đối, không cố định là “tỉnh/quận/phường” cho mọi nước.
- **`country`** kỳ vọng mã quốc gia; **`country-name`** kỳ vọng tên quốc gia. Dữ liệu gửi và nhãn hiển thị cần được thiết kế theo hợp đồng rõ.
- **Mã bưu chính là chuỗi**, nên dùng `type="text"`. Không dùng `type="number"` hay regex năm chữ số toàn cầu.
- `autocomplete` là **gợi ý tự điền**, không thay nhãn, `name` gửi form hoặc xác thực server. Dùng `shipping`/`billing` và `section-*` khi có nhiều nhóm.
- Ngôn ngữ trang (`lang`), địa điểm giao hàng, locale và hướng văn bản (`dir`) là **những khái niệm khác nhau**.
- **HTML ngữ nghĩa + nhãn/fieldset + form POST** tạo nền tảng dùng được khi script/CSS lỗi; máy chủ vẫn phải kiểm tra địa chỉ, quyền, an toàn dữ liệu và trạng thái giao dịch.

**Tài liệu tham khảo:**

- [W3C Internationalization – Personal names around the world](https://www.w3.org/International/questions/qa-personal-names): biến thể tên người, cách đặt câu hỏi và lưu trữ tên.
- [W3C – Internationalization Best Practices for Spec Developers](https://www.w3.org/TR/international-specs/): các giả định về tên và dữ liệu đa vùng cần tránh.
- [W3C – Internationalization Quick Tips for the Web](https://www.w3.org/International/quicktips/): Unicode/UTF-8, form và định dạng địa phương.
- [WHATWG HTML Living Standard – Form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html): token `autocomplete`, thứ tự, địa chỉ và dữ liệu gửi.
- [MDN – autocomplete](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/autocomplete): các token chuẩn và cách dùng cho địa chỉ, tên.
- [MDN – input type=text](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/text): kiểu nhập văn bản và giới hạn.
- [MDN – input type=tel](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/tel): số điện thoại và bàn phím.
- [MDN – dir](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/dir): hướng chữ LTR/RTL/auto.
- [MDN – dirname](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/dirname): gửi hướng văn bản khi cần.
- [W3C WAI – Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn và nhóm điều khiển.
- [W3C WCAG 2.2 Quick Reference](https://www.w3.org/WAI/WCAG22/quickref/): kiểm tra khả năng tiếp cận kết hợp thử nghiệm.
