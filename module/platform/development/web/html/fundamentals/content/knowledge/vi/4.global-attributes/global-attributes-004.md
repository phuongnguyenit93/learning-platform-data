# Dùng `translate` để giữ nguyên mã sản phẩm và thuật ngữ trong đoạn văn được dịch

Một trang WEB_HTML có thể phục vụ nhiều ngôn ngữ: phần hướng dẫn sử dụng được dịch sang ngôn ngữ của khách hàng, nhưng **mã sản phẩm**, **mã linh kiện** và một số **tên tính năng hoặc thuật ngữ đã được chuẩn hóa** cần giữ nguyên. Nếu công cụ dịch tự động đổi cả những chuỗi này, người dùng có thể không tìm thấy đúng mặt hàng, nhập sai mã khi liên hệ hỗ trợ hoặc hiểu nhầm tên nút trong giao diện.

Trong chương **Thuộc tính toàn cục**, thuộc tính HTML `translate` giúp đánh dấu phần nội dung nên hoặc không nên dịch. Bài này tập trung vào cách **giữ nguyên một chuỗi ngắn bên trong câu vẫn cần dịch**, đồng thời duy trì HTML đúng ngữ nghĩa, khả năng tiếp cận và nội dung dễ hiểu khi JavaScript hoặc công cụ dịch không hoạt động.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của thuộc tính toàn cục `translate` và các giá trị `yes`, `no`.
- Đánh dấu chính xác mã sản phẩm hoặc thuật ngữ cần giữ nguyên trong một đoạn văn vẫn được phép dịch.
- Hiểu cơ chế kế thừa `translate` và dùng `translate="yes"` để cho phép dịch lại một phần nội dung khi cần.
- Phân biệt `translate` với `lang`, phần tử ngữ nghĩa như `<code>` và giải pháp quản lý thuật ngữ của hệ thống dịch.
- Tự kiểm tra trang đã đánh dấu đúng mà không vô tình chặn dịch thông tin thiết yếu cho người dùng.

## 2. `translate` là thuộc tính gì?

`translate` là **thuộc tính toàn cục** (*global attribute*) của HTML: nó có thể được đặt trên các phần tử HTML để thể hiện nội dung của phần tử đó có nên được dịch khi bản địa hóa trang hay không. Hai giá trị thường dùng là:

| Cú pháp | Ý nghĩa | Tình huống phù hợp |
|---|---|---|
| `translate="yes"` | Cho phép dịch văn bản của phần tử và các giá trị thuộc tính thuộc loại có thể dịch. | Mô tả, hướng dẫn, nhãn dành cho người đọc. |
| `translate="no"` | Yêu cầu giữ nguyên văn bản và các giá trị thuộc tính có thể dịch trong phạm vi phần tử. | SKU, mã phiên bản, tên thương mại không được địa phương hóa. |
| Không khai báo `translate` | Thông thường kế thừa trạng thái dịch từ phần tử cha; nếu không có chỉ định ở tổ tiên, nội dung được xem là có thể dịch. | Phần lớn văn bản thông thường. |

Ví dụ đơn giản:

```html
<p>Nhập mã <span translate="no">SP-X200-VN</span> khi yêu cầu bảo hành.</p>
```

Đoạn `<p>` vẫn có thể được dịch sang ngôn ngữ khác, nhưng `SP-X200-VN` được đánh dấu **không dịch**. Ví dụ, khi bản địa hóa sang tiếng Anh, kết quả mong muốn về nội dung là:

> Enter code **SP-X200-VN** when requesting warranty service.

Không nên hiểu `translate="no"` là một khóa bảo vệ dữ liệu tuyệt đối: đây là **tín hiệu theo chuẩn HTML** để trình duyệt và hệ thống dịch có thể tuân theo. Một tiện ích dịch, dịch vụ nội dung hoặc quy trình biên tập không hỗ trợ thuộc tính này vẫn có thể sửa chuỗi. Với những mã mang ý nghĩa vận hành, cần kiểm thử trên công cụ dịch thực tế và dùng thêm danh mục thuật ngữ bảo vệ (*do-not-translate glossary*) khi hệ thống có hỗ trợ.

### Vì sao chỉ bọc đúng chuỗi cần giữ nguyên?

Xét hai cách viết:

```html
<!-- Không phù hợp: cả hướng dẫn tiếng Việt đều bị yêu cầu giữ nguyên. -->
<p translate="no">
  Nhập mã SP-X200-VN khi yêu cầu bảo hành.
</p>

<!-- Phù hợp: câu được dịch, chỉ mã sản phẩm giữ nguyên. -->
<p>
  Nhập mã <span translate="no">SP-X200-VN</span>
  khi yêu cầu bảo hành.
</p>
```

Ở cách thứ nhất, người đọc ngôn ngữ khác có nguy cơ vẫn gặp toàn bộ câu tiếng Việt. Cách thứ hai tạo **ranh giới dịch tối thiểu** quanh chuỗi cần bảo vệ, nên giữ được khả năng dịch câu tự nhiên.

`<span>` là phần tử nội tuyến không mang ngữ nghĩa riêng; nó thích hợp khi chỉ cần gắn một thuộc tính cho một phần của câu. Nếu chuỗi là một đoạn mã hoặc lệnh máy tính, có thể chọn `<code>` để truyền đạt đúng ngữ nghĩa thay vì chỉ dùng `<span>`.

## 3. Bài toán thực tế: đoạn hướng dẫn có mã sản phẩm và thuật ngữ cố định

Giả sử tài liệu hỗ trợ của một ứng dụng bán thiết bị có những chuỗi sau:

- **`AX-500-VN`** là mã sản phẩm mà khách hàng phải sao chép chính xác.
- **`Quick Pair`** là tên chính thức của tính năng được giữ nguyên ở mọi thị trường.
- Phần còn lại của hướng dẫn cần được dịch theo ngôn ngữ người dùng.

Một đoạn HTML có thể được viết như sau:

```html
<p>
  Để kết nối thiết bị <span translate="no">AX-500-VN</span>,
  hãy mở tính năng
  <span lang="en" translate="no">Quick Pair</span>
  rồi làm theo hướng dẫn trên màn hình.
</p>
```

Khi dịch sang tiếng Anh, kết quả nội dung mong muốn là một câu tương đương với:

> To connect device **AX-500-VN**, open **Quick Pair** and follow the on-screen instructions.

Trong đoạn này:

1. Phần văn bản tiếng Việt nằm ngoài các `span` vẫn được phép dịch.
2. `AX-500-VN` là định danh sản phẩm; giữ nguyên từng ký tự, kể cả dấu gạch nối và hậu tố `VN`.
3. `Quick Pair` là tên tính năng; `translate="no"` cho biết không nên dịch thành một cụm từ mô tả khác.
4. `lang="en"` thông báo **ngôn ngữ của tên tính năng** là tiếng Anh, có thể hữu ích cho công cụ đọc màn hình. Nó không tự chặn dịch; nhiệm vụ đó do `translate="no"` đảm nhận.

Không phải thuật ngữ kỹ thuật nào cũng nên khóa dịch. Chẳng hạn, một câu giải thích “cây đối tượng tài liệu” cho người mới học cần được dịch tự nhiên; chỉ nên giữ nguyên chữ viết tắt **DOM** nếu đó là thuật ngữ chuẩn mà tài liệu sử dụng. Quyết định giữ nguyên hay dịch phải dựa vào **quy ước thuật ngữ và nhu cầu người đọc**, không dựa vào việc chuỗi trông có vẻ “kỹ thuật”.

## 4. Cơ chế kế thừa và ghi đè

`translate` hoạt động theo phạm vi: trạng thái dịch của phần tử cha thường được kế thừa xuống phần tử con, trừ khi phần tử con khai báo trạng thái khác.

```html
<section translate="no">
  <h2>Quick Pair</h2>
  <p>AX-500-VN</p>
  <p translate="yes">
    Hãy giữ thiết bị gần điện thoại trong lúc kết nối.
  </p>
</section>
```

Trong ví dụ:

- Tiêu đề `Quick Pair` và mã `AX-500-VN` nằm trong phạm vi `translate="no"`, nên được yêu cầu giữ nguyên.
- Đoạn hướng dẫn có `translate="yes"` chủ động **bật lại khả năng dịch** mặc dù nó nằm dưới phần tử cha được đánh dấu `no`.

Đó là một tình huống có thể gặp ở các khối dữ liệu được nhập từ hệ thống khác. Tuy nhiên, đối với trang mới, nên ưu tiên cấu trúc đơn giản hơn: đặt `translate="no"` trực tiếp trên từng mã hoặc tên cần bảo vệ, vì dễ bảo trì và ít nguy cơ giữ nguyên nhầm cả hướng dẫn.

### Chỉ dùng giá trị rõ ràng

Đối với bài toán này, hãy viết tường minh `translate="no"` hoặc `translate="yes"`. Tránh nhầm với những kiểu viết không có ý nghĩa theo cách sử dụng trên:

```html
<!-- Sai ý định: đây không phải cách biểu diễn "không dịch". -->
<span translate="false">AX-500-VN</span>

<!-- Cách nên dùng. -->
<span translate="no">AX-500-VN</span>
```

`translate` không phải thuộc tính boolean như `disabled` hoặc `hidden`, nên **`false` không thay thế cho `no`**. Giá trị rỗng `translate=""` được hiểu là trạng thái cho phép dịch, không phải trạng thái khóa dịch; dùng `yes` khi cần thể hiện ý định rõ ràng.

## 5. `translate` có tác động đến các thuộc tính chứa văn bản không?

Khả năng dịch không chỉ liên quan đến văn bản nằm giữa thẻ mở và thẻ đóng. Một số thuộc tính HTML chứa lời văn dành cho người đọc, chẳng hạn `title`, `alt` của ảnh và `placeholder` của ô nhập liệu, cũng có thể cần bản địa hóa. Phạm vi `translate="no"` có thể khiến các giá trị thuộc tính thuộc loại có thể dịch cũng được yêu cầu giữ nguyên.

Ví dụ cần tránh:

```html
<!-- Không phù hợp nếu lời mô tả thay thế cần dịch. -->
<img
  src="/images/ax-500-vn.jpg"
  alt="Hình chụp mặt trước của sản phẩm AX-500-VN"
  translate="no">
```

Chuỗi `AX-500-VN` cần giữ nguyên, nhưng cả câu `alt` vẫn nên được dịch để người dùng công nghệ hỗ trợ hiểu nội dung hình ảnh. Khác với văn bản bên trong `<p>`, không thể chèn `<span translate="no">` vào **giữa một giá trị thuộc tính**. Một cách thiết kế rõ ràng hơn là:

```html
<figure>
  <img
    src="/images/ax-500-vn.jpg"
    alt="Thiết bị chụp từ mặt trước">
  <figcaption>
    Mẫu <span translate="no">AX-500-VN</span>, nhìn từ mặt trước.
  </figcaption>
</figure>
```

Trong trường hợp này, `alt` mô tả hình ảnh theo cách có thể dịch; `figcaption` hiển thị mã sản phẩm để người đọc đối chiếu và giữ nguyên riêng mã đó. Khi nội dung `alt` bắt buộc phải chứa mã, quy trình bản địa hóa vẫn phải giữ chính xác mã trong bản dịch của `alt`, ví dụ bằng quy tắc thuật ngữ hoặc kiểm tra tự động sau dịch. **Đừng xóa thông tin cần thiết khỏi văn bản thay thế chỉ để làm cho `translate` dễ xử lý hơn**: nếu mã cần thiết để hiểu ảnh, hãy giữ mã trong `alt` và bảo vệ nó ở quy trình dịch.

Với `title`, `placeholder`, tên nút hoặc nhãn truy cập, áp dụng cùng nguyên tắc: lời hướng dẫn và mô tả dành cho con người nên được dịch; các định danh cố định cần được bảo toàn bằng quy tắc phù hợp. Cẩn thận khi đặt `translate="no"` trên cả thành phần giao diện vì có thể làm một nhãn quan trọng không được dịch.

## 6. Phân biệt `translate`, `lang` và ngữ nghĩa của phần tử

| Công cụ | Trả lời câu hỏi | Ví dụ | Điều nó **không** tự làm |
|---|---|---|---|
| `translate="no"` | Đoạn này có nên được dịch không? | `<span translate="no">AX-500-VN</span>` | Không tự xác định ngôn ngữ hoặc đảm bảo mọi công cụ dịch tuân thủ. |
| `lang="en"` | Nội dung này thuộc ngôn ngữ nào? | `<span lang="en">Quick Pair</span>` | Không tự yêu cầu giữ nguyên khi dịch. |
| `<code>` | Nội dung này là một đoạn mã hoặc ký hiệu liên quan đến máy tính? | `<code translate="no">npm run build</code>` | Không phải cơ chế khóa dịch đáng tin cậy nếu không gắn `translate` hoặc cấu hình công cụ. |
| Danh mục thuật ngữ của hệ thống dịch | Những chuỗi nào phải giữ nguyên trong tất cả bản dịch? | Quy tắc không dịch `AX-500-VN` | Không thay thế cấu trúc HTML và ngữ nghĩa khi hiển thị trên trang. |

Ví dụ kết hợp:

```html
<p>
  Bật <span lang="en" translate="no">Quick Pair</span> rồi nhập
  mã <span translate="no">AX-500-VN</span>.
</p>
```

Ở đây `lang` giúp xác định cụm tiếng Anh; `translate` thể hiện chính sách dịch; còn `<span>` cho phép đánh dấu riêng một chuỗi trong câu mà không gán thêm ngữ nghĩa không cần thiết. Đừng mặc định mọi tên tiếng Anh phải dùng `lang="en"`: chỉ thêm nhãn ngôn ngữ khi có ý nghĩa đối với cách phát âm hoặc diễn giải nội dung. Với mã gồm chữ số và ký hiệu như `AX-500-VN`, thường không cần gắn ngôn ngữ.

### Mã sản phẩm trong biểu mẫu

Khi một mã xuất hiện trong biểu mẫu, nhãn và hướng dẫn nên được dịch, còn **giá trị định danh** phải được giữ nguyên trong dữ liệu được gửi:

```html
<form action="/bao-hanh" method="post">
  <label for="ma-san-pham">Mã sản phẩm</label>
  <input
    id="ma-san-pham"
    name="sku"
    value="AX-500-VN"
    required>
  <p>
    Kiểm tra rằng mã trên thiết bị trùng với
    <span translate="no">AX-500-VN</span>.
  </p>
  <button type="submit">Tiếp tục</button>
</form>
```

Trong ví dụ này, `name="sku"` và giá trị trường dữ liệu là một phần của giao tiếp với máy chủ; còn nội dung `<label>`, `<p>` và `<button>` là văn bản cần dịch. Thuộc tính `translate` bảo vệ **mã đang hiển thị trong câu hướng dẫn**, không phải thay thế cho việc kiểm tra chính xác mã ở phía máy chủ. Đường dẫn `/bao-hanh` chỉ mang tính minh họa; một hệ thống thực tế cần cung cấp điểm xử lý biểu mẫu tương ứng.

## 7. Kiểm tra trên trang và trong quy trình bản địa hóa

Đánh dấu đúng trong mã nguồn là bước đầu. Sau đó, hãy kiểm chứng bằng chính trình duyệt hoặc nền tảng dịch mà sản phẩm đang dùng:

1. **Chuẩn bị bản gốc:** tạo đoạn văn bằng ngôn ngữ nguồn, đặt `translate="no"` quanh mỗi SKU và tên cố định. Khai báo ngôn ngữ trang bằng `lang`, chẳng hạn `<html lang="vi">`.
2. **Dịch thử:** sử dụng tính năng dịch trang hoặc bản dựng đa ngôn ngữ của sản phẩm. Không giả định mọi công cụ đều hỗ trợ `translate` giống nhau.
3. **Đối chiếu:** kiểm tra mã ký tự, chữ hoa/chữ thường, dấu gạch nối và khoảng trắng của `AX-500-VN`; kiểm tra cụm `Quick Pair` giữ nguyên; xác nhận phần hướng dẫn đã được dịch.
4. **Kiểm tra tiếp cận:** đọc lại nhãn, chú thích, văn bản thay thế và thông báo lỗi ở ngôn ngữ đích; bảo đảm việc khóa dịch không làm những nội dung đó vẫn ở ngôn ngữ nguồn.
5. **Kiểm tra dữ liệu sau dịch:** nếu có sao chép mã vào biểu mẫu, lọc/tìm kiếm hoặc gửi yêu cầu hỗ trợ, xác nhận hệ thống nhận đúng mã ban đầu.

Bạn có thể xem các phần tử đã được đánh dấu trực tiếp trong Console của trình duyệt:

```js
const protectedNodes = document.querySelectorAll('[translate="no"]');

for (const node of protectedNodes) {
  console.log(node.tagName, node.textContent.trim());
}
```

Đoạn mã này giúp rà soát các **phần tử được khai báo trực tiếp** `translate="no"`; nó không liệt kê mọi phần tử đang kế thừa trạng thái từ phần tử cha và **không chứng minh công cụ dịch đã tuân thủ**. Việc xác nhận cuối cùng cần dựa vào kết quả dịch và kiểm thử giao diện thực tế.

### Ví dụ tài liệu tự chứa

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn kích hoạt thiết bị</title>
</head>
<body>
  <main>
    <h1>Hướng dẫn kích hoạt thiết bị</h1>
    <p>
      Với sản phẩm <span translate="no">AX-500-VN</span>,
      hãy chọn tính năng
      <span lang="en" translate="no">Quick Pair</span>
      trong ứng dụng để bắt đầu ghép nối.
    </p>
    <p>Nếu không kết nối được, hãy xem hướng dẫn hỗ trợ.</p>
  </main>
</body>
</html>
```

Trang này có nội dung chính trong HTML nên người dùng vẫn đọc được khi JavaScript bị tắt hoặc tải lỗi. `translate` chỉ cung cấp tín hiệu cho quá trình dịch, không yêu cầu tải thư viện bổ sung hay chạy script để hiển thị mã.

## 8. Lỗi thường gặp

| Lỗi | Vì sao có vấn đề | Cách sửa |
|---|---|---|
| Đặt `translate="no"` trên toàn bộ `<body>` để bảo vệ vài mã | Toàn bộ hướng dẫn, nhãn và mô tả có thể bị bỏ qua khi dịch. | Bọc riêng từng mã/tên bằng `<span>` hoặc `<code>`. |
| Viết `translate="false"` thay cho `translate="no"` | Dùng sai giá trị của thuộc tính, không thể coi là lệnh tắt dịch. | Dùng chính xác `translate="no"`. |
| Chỉ đặt `lang="en"` trên một tên tính năng và cho rằng tên sẽ không dịch | `lang` đánh dấu ngôn ngữ, không quy định việc dịch. | Kết hợp `lang` và `translate` khi cả hai cùng cần thiết. |
| Khóa dịch mọi từ tiếng Anh trong câu | Có thể khiến lời hướng dẫn trở nên khó hiểu, lẫn lộn ngôn ngữ. | Chỉ giữ nguyên tên chuẩn hóa; dịch các từ có nghĩa mô tả thông thường. |
| Dùng `translate="no"` để bảo vệ một phần `alt` hoặc `placeholder` | Giá trị thuộc tính là một chuỗi; không thể chèn thẻ con để khóa một đoạn. | Đổi cấu trúc nếu phù hợp, hoặc dùng quy tắc bảo vệ thuật ngữ trong công cụ dịch. |
| Tin rằng mọi bản dịch sẽ bảo toàn SKU chỉ vì có `translate="no"` | Công cụ dịch/CMS có thể bỏ qua tín hiệu. | Kiểm thử end-to-end và kiểm tra mã sau dịch. |

## 9. Bài tập thực hành

**Bài 1 — Sửa phạm vi dịch.** Trong mã sau, hãy để câu hướng dẫn có thể dịch nhưng vẫn giữ nguyên mã `KB-72-PRO`:

```html
<p translate="no">Đăng ký bảo hành cho sản phẩm KB-72-PRO trong vòng 30 ngày.</p>
```

**Bài 2 — Hai vai trò khác nhau.** Tài liệu tiếng Việt có tên tính năng tiếng Anh `Smart Link` được doanh nghiệp quy định giữ nguyên. Viết một câu HTML dùng cả `lang` và `translate` đúng mục đích; giải thích vì sao chỉ dùng `lang` là chưa đủ.

**Bài 3 — Chẩn đoán lỗi bản địa hóa.** Một trang có ảnh với `alt="Hướng dẫn mở hộp sản phẩm KB-72-PRO"` và `translate="no"` ngay trên `<img>`. Khi dịch sang ngôn ngữ khác, văn bản thay thế vẫn bằng tiếng Việt. Hãy nêu nguyên nhân và đề xuất cách bảo toàn mã mà không bỏ dịch lời mô tả cần thiết.

**Bài 4 — Kiểm tra thực tế.** Tạo một file HTML với mã `KB-72-PRO` và tên tính năng `Smart Link` trong đoạn tiếng Việt, áp dụng `translate="no"` đúng vị trí, sau đó dịch thử bằng công cụ bạn dùng. Ghi nhận phần nào đã được dịch, phần nào còn nguyên và công cụ có tôn trọng thuộc tính không.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:**

```html
<p>
  Đăng ký bảo hành cho sản phẩm
  <span translate="no">KB-72-PRO</span>
  trong vòng 30 ngày.
</p>
```

**Bài 2:** Có thể viết `<p>Chọn <span lang="en" translate="no">Smart Link</span> để kết nối.</p>`. `lang="en"` xác định ngôn ngữ của cụm; `translate="no"` mới biểu thị ý định giữ nguyên tên tính năng khi dịch.

**Bài 3:** `translate="no"` trên ảnh có thể yêu cầu giữ nguyên cả giá trị `alt` có thể dịch. Có thể chuyển mã sang chú thích với một phần tử con `translate="no"` và dùng `alt` mô tả hình ảnh có thể dịch; nếu mã bắt buộc xuất hiện trong `alt`, cần quy tắc thuật ngữ và kiểm tra bản dịch của `alt`.

**Bài 4:** Nội dung câu phải vẫn dễ hiểu ở ngôn ngữ đích, hai chuỗi cố định phải không đổi. Nếu công cụ không làm theo, kết luận đúng là **công cụ hoặc quy trình chưa tôn trọng tín hiệu**, không phải đổi sang `translate="false"`.

</details>

## 10. Ghi nhớ

- Dùng **`translate="no"` trên phạm vi nhỏ nhất** chứa chuỗi cần giữ nguyên, như SKU, định danh hoặc tên tính năng cố định.
- Để phần còn lại của đoạn văn được dịch; dùng **`translate="yes"`** khi cần bật lại khả năng dịch trong một vùng kế thừa `no`.
- `translate` nói về **có dịch hay không**, còn `lang` nói về **ngôn ngữ của nội dung**; ngữ nghĩa `<code>` và `<span>` giải quyết nhu cầu khác.
- Đối với `alt`, `title`, `placeholder` và nhãn truy cập, đừng chặn dịch toàn bộ lời mô tả chỉ để giữ một mã nhỏ.
- Kiểm thử trên công cụ dịch thực tế và dùng quy tắc thuật ngữ nếu cần bảo vệ chính xác các định danh xuyên suốt hệ thống.
