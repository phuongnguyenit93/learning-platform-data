# Thiết kế API từ nhu cầu của bên sử dụng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Khám phá mục tiêu, ngữ cảnh và các quyết định mà bên sử dụng cần thực hiện trước khi thiết kế API.
- Chuyển nhu cầu của consumer thành hợp đồng có thao tác, dữ liệu, kết quả và ngữ nghĩa rõ ràng.
- Chọn mức trừu tượng phù hợp để API không làm lộ chi tiết triển khai nội bộ.
- Thiết kế cách biểu diễn lỗi, phân trang, tính lặp an toàn và thay đổi phiên bản.
- Kiểm chứng API bằng ví dụ sử dụng, contract test và phản hồi từ consumer.

## 1. Bắt đầu từ công việc của consumer

API là điểm giao tiếp giữa một bên cung cấp khả năng và một bên sử dụng khả năng đó. Bên sử dụng có thể là giao diện web, ứng dụng di động, một dịch vụ nội bộ, đối tác bên ngoài hoặc một nhóm phát triển khác. Mỗi consumer có mục tiêu, kiến thức và giới hạn riêng.

Thiết kế API từ nhu cầu của bên sử dụng nghĩa là bắt đầu bằng câu hỏi: **consumer cần hoàn thành công việc gì, cần thông tin nào để làm việc đó và cần hiểu kết quả ra sao?** Sau đó mới chọn endpoint, phương thức, kiểu dữ liệu hoặc giao thức.

Ví dụ, màn hình quản lý đơn hàng cần hiển thị danh sách đơn gần đây với mã đơn, ngày tạo, trạng thái và tổng tiền. Consumer không cần nhận toàn bộ cấu trúc nội bộ của đơn hàng, lịch sử xử lý kho, đối tượng ORM hay thông tin kết nối cơ sở dữ liệu. Một API tốt trả đúng dữ liệu và ngữ nghĩa cần thiết cho công việc đó.

Nếu thiết kế API theo cấu trúc database hoặc lớp nội bộ, consumer sẽ bị ràng buộc vào những quyết định mà nhà cung cấp có thể muốn thay đổi. Khi schema được chuẩn hóa lại, đổi ORM hoặc tách module, API cũng có thể phải đổi theo dù công việc của consumer không thay đổi.

## 2. Khám phá nhu cầu trước khi chọn hình dạng API

Trước khi thiết kế endpoint hoặc interface, hãy xác định consumer và tình huống sử dụng cụ thể.

### 2.1. Xác định ai đang sử dụng API

Hãy làm rõ:

- Consumer là ứng dụng, dịch vụ hay nhóm nào?
- Consumer chạy trong môi trường nào: trình duyệt, thiết bị di động, backend nội bộ hay hệ thống đối tác?
- Ai sở hữu consumer và ai sở hữu API?
- Consumer có thể triển khai đồng thời với provider hay cần tương thích với nhiều phiên bản?
- Consumer có giới hạn về băng thông, độ trễ, bộ nhớ, quyền truy cập hoặc khả năng kết nối không?

Những câu trả lời này ảnh hưởng đến cách thiết kế. Ứng dụng di động có thể giữ phiên bản cũ trong thời gian dài, vì vậy API cần chiến lược tương thích rõ. Một dịch vụ nội bộ có thể được triển khai đồng bộ hơn, nhưng vẫn cần hợp đồng để giảm phụ thuộc giữa các nhóm.

### 2.2. Mô tả công việc, không bắt đầu bằng danh sách trường

Hãy mô tả tác vụ theo ngôn ngữ của consumer. Ví dụ:

> Nhân viên hỗ trợ cần tìm các đơn hàng của một khách hàng, xem trạng thái giao hàng và mở chi tiết của một đơn cụ thể.

Từ tác vụ này, ta có thể xác định các khả năng cần có:

- Tìm đơn hàng theo khách hàng.
- Lọc theo trạng thái hoặc khoảng thời gian.
- Nhận danh sách có phân trang.
- Xem chi tiết một đơn hàng.
- Hiểu rõ trường hợp không tìm thấy hoặc không có quyền xem.

Mô tả công việc giúp phân biệt dữ liệu cần thiết với dữ liệu chỉ tình cờ tồn tại trong hệ thống. Nó cũng cho biết consumer cần một thao tác nghiệp vụ hoàn chỉnh hay nhiều thao tác mức thấp.

### 2.3. Viết ví dụ sử dụng trước khi chốt hợp đồng

Một ví dụ request và response giúp phát hiện những giả định chưa được nói ra:

```http
GET /v1/customers/cus_42/orders?status=shipped&limit=20
Authorization: Bearer <token>
```

```json
{
  "items": [
    {
      "id": "ord_1042",
      "createdAt": "2026-12-11T08:30:00Z",
      "status": "shipped",
      "total": {
        "amountMinor": 125500,
        "currency": "VND"
      }
    }
  ],
  "nextCursor": null
}
```

Khi xem ví dụ, hãy hỏi: `limit` tối đa là bao nhiêu? Nếu `status` không hợp lệ thì lỗi thế nào? Danh sách rỗng được biểu diễn ra sao? `createdAt` dùng múi giờ nào? `amountMinor` là đơn vị nhỏ nhất của loại tiền nào? Những câu hỏi này biến các giả định thành phần có thể xác nhận của hợp đồng.

## 3. Thiết kế hợp đồng theo ngôn ngữ của consumer

Hợp đồng API mô tả cách consumer yêu cầu một khả năng và cách provider phản hồi. Một hợp đồng tốt thể hiện đúng nhu cầu của consumer mà không buộc consumer biết cấu trúc nội bộ của provider.

### 3.1. Chọn thao tác theo ý nghĩa công việc

Tên thao tác nên diễn đạt điều consumer muốn làm. Với REST, tài nguyên và HTTP method thường tạo nên hình dạng API. Với RPC hoặc message-based API, tên lệnh và sự kiện có thể diễn đạt trực tiếp hơn.

Ví dụ, nếu consumer muốn xem đơn hàng, một API tài nguyên có thể là:

```http
GET /v1/orders/ord_1042
```

Nếu consumer muốn hủy đơn, API có thể thể hiện đây là một hành động nghiệp vụ:

```http
POST /v1/orders/ord_1042/cancellation
Content-Type: application/json

{
  "reason": "customer_request"
}
```

Tên và hình dạng cần nhất quán với quy ước API của hệ thống. Quan trọng hơn, consumer hiểu được thao tác có ý nghĩa gì và điều kiện nào có thể khiến nó bị từ chối.

### 3.2. Chỉ công khai dữ liệu consumer cần

Không nên trả nguyên một đối tượng nội bộ chỉ vì nó đã có sẵn. Hãy tạo response model phù hợp với công việc của consumer:

```ts
type OrderSummaryResponse = {
  id: string;
  createdAt: string;
  status: "pending" | "paid" | "shipped" | "cancelled";
  total: {
    amountMinor: number;
    currency: string;
  };
};
```

Response này không để lộ tên bảng, khóa ngoại, trường audit nội bộ hoặc cấu trúc quan hệ ORM. Provider có thể thay đổi cách lưu trữ mà vẫn tạo ra cùng response model.

Tuy nhiên, không nên loại bỏ thông tin mà consumer cần để đưa ra quyết định. Nếu giao diện cần biết một đơn hàng có thể hủy hay không, API có thể trả một capability hoặc trạng thái phù hợp, thay vì bắt consumer tự suy luận từ nhiều trường nội bộ.

### 3.3. Thiết kế theo nhu cầu nhưng giữ ngữ nghĩa nhất quán

Một API có thể được tối ưu cho một consumer hoặc một nhóm tác vụ. Ví dụ, một màn hình tổng quan có thể cần dữ liệu tổng hợp từ nhiều nguồn. API tổng hợp giúp giảm số lượt gọi và giữ logic kết hợp ở phía provider.

Nhưng nếu mỗi consumer yêu cầu một endpoint hoàn toàn riêng với các quy tắc trùng lặp, chi phí bảo trì sẽ tăng. Hãy tìm khả năng chung, mô hình response ổn định và điểm mở rộng hợp lý. Chỉ tạo API chuyên biệt khi nó phản ánh một công việc thực sự khác biệt hoặc có yêu cầu hiệu năng, bảo mật hay vòng đời riêng.

## 4. API là hợp đồng ngữ nghĩa, không chỉ là chữ ký

Hai API có cùng tên phương thức và kiểu dữ liệu vẫn có thể không tương thích nếu cách hiểu về hành vi khác nhau. Hợp đồng cần mô tả cả ngữ nghĩa.

### 4.1. Đầu vào và điều kiện hợp lệ

Với mỗi trường đầu vào, xác định:

- Trường bắt buộc hay tùy chọn.
- Kiểu dữ liệu, giới hạn độ dài, khoảng giá trị và định dạng.
- Giá trị mặc định nếu được phép bỏ qua.
- Ý nghĩa của `null`, chuỗi rỗng và trường không xuất hiện.
- Quy tắc xác thực liên quan đến quyền sở hữu hoặc trạng thái nghiệp vụ.

Ví dụ, `limit` trong API danh sách nên có giới hạn tối đa. Nếu consumer gửi `limit=100000`, provider có thể từ chối với lỗi validation hoặc áp dụng giới hạn tối đa theo hợp đồng. Không nên để mỗi implementation tự chọn cách xử lý.

### 4.2. Kết quả và điều kiện hoàn tất

Hãy nói rõ khi nào thao tác được xem là thành công. Với lệnh tạo thanh toán, response có nghĩa là yêu cầu đã được tiếp nhận, giao dịch đã được xác nhận hay tiền đã được thu thành công? Những trạng thái này khác nhau.

Với thao tác bất đồng bộ, response có thể trả `operationId` và trạng thái `accepted`. Consumer sau đó dùng API truy vấn trạng thái hoặc nhận webhook. Hợp đồng cần giải thích vòng đời thao tác và cách nhận kết quả cuối cùng.

### 4.3. Tác dụng phụ và tính lặp an toàn

Consumer có thể gửi lại request khi mạng timeout. Nếu request đầu đã được xử lý nhưng response bị mất, gửi lại có thể tạo tác dụng phụ trùng lặp.

Với thao tác tạo giao dịch hoặc tạo tài nguyên, hãy cân nhắc idempotency key:

```http
POST /v1/payments
Idempotency-Key: 4d6a2d8e-8f7a-4c18-ae6f-8b1d9d0c5a11
Content-Type: application/json

{
  "orderId": "ord_1042",
  "amountMinor": 125500,
  "currency": "VND"
}
```

Hợp đồng cần xác định phạm vi duy nhất của key, thời gian lưu key, cách xử lý khi cùng key nhưng payload khác và response được trả lại khi request đã xử lý trước đó. Chỉ thêm header mà không định nghĩa ngữ nghĩa không tạo ra idempotency.

## 5. Thiết kế lỗi để consumer có thể phản ứng

Lỗi là một phần của hợp đồng. Consumer cần phân biệt lỗi có thể sửa bằng cách thay request, lỗi do quyền truy cập, lỗi tạm thời và lỗi hệ thống.

Một response lỗi có cấu trúc nhất quán có thể là:

```json
{
  "error": {
    "code": "ORDER_CANNOT_BE_CANCELLED",
    "message": "The order has already shipped.",
    "requestId": "req_7f21"
  }
}
```

`code` nên ổn định và có ý nghĩa đối với consumer. `message` hỗ trợ chẩn đoán hoặc hiển thị theo chính sách sản phẩm, nhưng consumer không nên phân tích chuỗi thông báo để quyết định logic. `requestId` giúp đối chiếu log khi cần hỗ trợ.

Với HTTP API, cần dùng status code phù hợp và thống nhất. Ví dụ:

| Mã HTTP | Ý nghĩa thường gặp | Phản ứng có thể có của consumer |
| --- | --- | --- |
| 400 | Request không hợp lệ | Sửa dữ liệu hoặc tham số. |
| 401 | Thiếu hoặc không hợp lệ thông tin xác thực | Làm mới hoặc cung cấp thông tin xác thực. |
| 403 | Không được phép thực hiện thao tác | Hiển thị quyền bị từ chối hoặc yêu cầu quyền phù hợp. |
| 404 | Tài nguyên không tồn tại hoặc không được công khai | Hiển thị trạng thái không tìm thấy theo hợp đồng. |
| 409 | Xung đột trạng thái hoặc điều kiện hiện tại | Làm mới dữ liệu hoặc yêu cầu hành động khác. |
| 429 | Vượt giới hạn tốc độ | Tôn trọng `Retry-After` nếu được cung cấp. |
| 500/503 | Lỗi hệ thống hoặc dịch vụ tạm thời không sẵn sàng | Retry có giới hạn khi thao tác an toàn. |

Không nên để consumer phải hiểu exception class, mã lỗi database hoặc thông báo của SDK. Provider nên ánh xạ lỗi nội bộ thành mã lỗi công khai có chủ đích. Đồng thời, không trả stack trace, câu truy vấn hoặc dữ liệu nhạy cảm trong response.

## 6. Phân trang, lọc và sắp xếp theo cách consumer có thể sử dụng

API danh sách thường cần phân trang để giới hạn dữ liệu và tài nguyên. Consumer cần hiểu rõ cách đi qua các trang và điều gì xảy ra khi dữ liệu thay đổi trong lúc đọc.

### 6.1. Offset pagination

Ví dụ:

```http
GET /v1/orders?offset=40&limit=20
```

Offset dễ hiểu và phù hợp với tập dữ liệu nhỏ hoặc truy vấn đơn giản. Tuy nhiên, khi dữ liệu được thêm hoặc xóa giữa các lần gọi, consumer có thể thấy bản ghi lặp hoặc bị bỏ qua. Truy vấn offset lớn cũng có thể tốn kém.

### 6.2. Cursor pagination

Ví dụ:

```http
GET /v1/orders?limit=20&cursor=eyJjcmVhdGVkQXQiOi...
```

Response có thể trả cursor cho trang kế tiếp:

```json
{
  "items": [],
  "nextCursor": "eyJjcmVhdGVkQXQiOi..."
}
```

Cursor pagination thường phù hợp với danh sách lớn hoặc dữ liệu thay đổi liên tục. Cursor nên được xem là giá trị opaque: consumer lưu và gửi lại, không giải mã hay tự tạo. Hợp đồng cần xác định thứ tự sắp xếp ổn định, giới hạn trang và cách cursor hết hạn hoặc không còn hợp lệ.

### 6.3. Bộ lọc và sắp xếp

Chỉ cung cấp bộ lọc mà consumer có nhu cầu thực tế. Đặt tên rõ ràng, xác định cách kết hợp nhiều bộ lọc và quy tắc múi giờ cho khoảng thời gian. Với sắp xếp, hãy công bố các trường được phép và thứ tự mặc định. Một thứ tự ổn định giúp phân trang không bỏ sót hoặc lặp dữ liệu ngoài dự kiến.

## 7. Bảo mật và quyền truy cập là một phần của API

API phải thể hiện rõ ai được phép thực hiện thao tác nào trên tài nguyên nào. Xác thực xác định danh tính của caller; phân quyền xác định caller có quyền làm gì.

Khi thiết kế API, hãy xác định:

- Consumer cần token, API key, chứng chỉ hay cơ chế xác thực nào?
- Quyền được kiểm tra ở cấp tài nguyên, hành động hay phạm vi dữ liệu?
- API có nguy cơ để lộ sự tồn tại của tài nguyên mà caller không được xem không?
- Trường dữ liệu nào nhạy cảm và không được trả về theo mặc định?
- Có giới hạn tốc độ, kích thước request hoặc chống lạm dụng không?

Không nên dựa vào việc giao diện ẩn nút để bảo vệ thao tác. Provider phải kiểm tra quyền ở phía server trên mỗi request phù hợp. Response cũng nên tránh tiết lộ dữ liệu nội bộ hoặc phân biệt quá chi tiết giữa “không tồn tại” và “không có quyền” nếu điều đó làm lộ thông tin tài nguyên.

## 8. Giữ API ổn định khi triển khai thay đổi

API là hợp đồng giữa các thành phần có thể phát hành ở những thời điểm khác nhau. Một thay đổi trong provider có thể phá vỡ consumer dù provider vẫn biên dịch và chạy tốt.

### 8.1. Nhận biết thay đổi tương thích

| Thay đổi | Rủi ro đối với consumer | Cách tiếp cận |
| --- | --- | --- |
| Thêm trường response tùy chọn | Thường thấp nếu consumer bỏ qua trường chưa biết. | Công bố ý nghĩa và giữ khả năng mở rộng. |
| Thêm giá trị enum | Có thể cao nếu consumer giả định tập giá trị đóng. | Hướng dẫn consumer xử lý giá trị chưa biết. |
| Xóa hoặc đổi tên trường | Cao vì consumer hiện tại có thể không đọc được dữ liệu. | Phiên bản hóa hoặc giai đoạn chuyển tiếp. |
| Đổi ý nghĩa của trường | Cao vì dữ liệu được diễn giải khác đi. | Thiết kế hợp đồng mới hoặc trường mới với ngữ nghĩa rõ. |
| Thay đổi quy tắc lỗi | Có thể làm consumer retry hoặc hiển thị sai. | Giữ mã lỗi và ngữ nghĩa ổn định; công bố thay đổi có kiểm soát. |
| Thay đổi cách phân trang | Có thể làm consumer lặp hoặc bỏ sót dữ liệu. | Duy trì cursor/offset cũ trong giai đoạn tương thích nếu cần. |

Thêm một trường có vẻ là thay đổi cộng thêm, nhưng vẫn có thể gây vấn đề nếu consumer dùng giải mã nghiêm ngặt hoặc schema đóng. Hãy xem cả hành vi thực tế của consumer và quy tắc tương thích đã thống nhất.

### 8.2. Phiên bản hóa có chủ đích

Có thể quản lý phiên bản qua URL như `/v1/orders`, header hoặc schema version tùy giao thức và chính sách hệ thống. Không nên tăng phiên bản cho mọi thay đổi nhỏ. Phiên bản mới thường phù hợp khi cần thay đổi ngữ nghĩa hoặc cấu trúc theo cách không thể giữ tương thích.

Khi có phiên bản cũ và mới cùng tồn tại, cần xác định thời gian hỗ trợ, kế hoạch chuyển consumer, khả năng quan sát việc sử dụng phiên bản và thời điểm ngừng hỗ trợ. Một phiên bản không có chính sách vòng đời sẽ trở thành gánh nặng bảo trì.

### 8.3. Tránh để API phản ánh cấu trúc nội bộ

Nếu response trực tiếp dùng entity ORM, đổi tên cột có thể làm thay đổi API. Nếu API trả về tên class hoặc enum nội bộ, refactor domain có thể phá consumer. Hãy dùng request/response model dành cho hợp đồng và ánh xạ tại ranh giới. Mô hình nội bộ có thể thay đổi độc lập khi ngữ nghĩa công khai được giữ nguyên.

## 9. Kiểm thử API từ góc nhìn consumer

Kiểm thử API không chỉ xác minh endpoint trả HTTP 200. Nó cần chứng minh consumer có thể hoàn thành công việc theo hợp đồng đã công bố.

### 9.1. Ví dụ hợp đồng và schema validation

Lưu các ví dụ request/response hợp lệ và lỗi. Xác minh kiểu, trường bắt buộc, giá trị enum, định dạng ngày giờ và quy tắc nullability. Ví dụ cần đại diện cho những trường hợp consumer thực sự gặp, không chỉ response thành công đơn giản.

### 9.2. Consumer-driven contract test

Consumer-driven contract test ghi nhận các giả định mà consumer dựa vào, chẳng hạn:

- Consumer gọi endpoint với tham số nào.
- Consumer cần những trường response nào.
- Consumer xử lý mã lỗi nào.
- Consumer có phụ thuộc vào thứ tự hoặc ngữ nghĩa trạng thái không.

Provider chạy kiểm thử để xác minh các giả định này vẫn được đáp ứng trước khi phát hành. Cách làm này giúp phát hiện thay đổi phá vỡ consumer sớm, đặc biệt khi nhiều nhóm phát triển độc lập.

### 9.3. Integration test và kiểm thử luồng sử dụng

Integration test kiểm tra endpoint, xác thực, serialization, database và các adapter thực tế. Kiểm thử luồng sử dụng xác minh consumer hoàn thành tác vụ từ đầu đến cuối, chẳng hạn nhân viên tìm đơn hàng, mở chi tiết và hủy một đơn đủ điều kiện.

Không nên mock toàn bộ provider trong mọi kiểm thử consumer. Mock hữu ích để kiểm tra xử lý giao diện hoặc lỗi, nhưng cần có kiểm thử tích hợp để xác nhận hợp đồng thực tế giữa hai bên.

## 10. Quy trình thiết kế API từ nhu cầu consumer

Có thể áp dụng quy trình sau khi thiết kế một API mới hoặc cải thiện API hiện tại:

1. **Xác định consumer:** ai sử dụng, ai sở hữu và những giới hạn môi trường nào ảnh hưởng đến họ?
2. **Mô tả tác vụ:** consumer muốn hoàn thành công việc gì và cần đưa ra quyết định nào?
3. **Viết ví dụ sử dụng:** phác thảo request, response và các tình huống lỗi trước khi chốt endpoint.
4. **Chọn thao tác và tài nguyên:** dùng tên theo ngôn ngữ công việc, tránh để lộ tên bảng, lớp hoặc phương thức nội bộ.
5. **Định nghĩa ngữ nghĩa:** xác định điều kiện đầu vào, kết quả, trạng thái hoàn tất, lỗi, tác dụng phụ và tính lặp an toàn.
6. **Thiết kế truy vấn:** chọn bộ lọc, phân trang và sắp xếp có giới hạn, ổn định và có ý nghĩa với consumer.
7. **Xác định bảo mật:** mô tả xác thực, phân quyền, dữ liệu nhạy cảm và giới hạn sử dụng.
8. **Đánh giá tương thích:** xem thay đổi ảnh hưởng thế nào đến consumer hiện tại và kế hoạch phiên bản.
9. **Kiểm thử hợp đồng:** xác minh ví dụ, schema và giả định của consumer bằng contract test và integration test.
10. **Thu thập phản hồi:** cho consumer thử hợp đồng trước khi triển khai rộng; điều chỉnh những điểm gây hiểu nhầm hoặc buộc họ biết chi tiết nội bộ.

## 11. Checklist review API

- API có bắt đầu từ một công việc cụ thể của consumer không?
- Mỗi trường request và response có lý do sử dụng rõ ràng không?
- Tên tài nguyên và thao tác có diễn đạt ngôn ngữ của consumer không?
- Hợp đồng có tránh để lộ entity, schema, SDK hoặc cấu trúc lưu trữ nội bộ không?
- Đầu vào, kết quả, lỗi và tác dụng phụ đã được định nghĩa chưa?
- Consumer có biết cách xử lý timeout, retry, idempotency và phân trang không?
- Quyền truy cập và dữ liệu nhạy cảm được kiểm tra ở provider chưa?
- Thay đổi API có giữ tương thích với consumer đang triển khai không?
- Có contract test dựa trên giả định thực tế của consumer không?
- Consumer có thể hoàn thành tác vụ mà không phải hiểu cách provider triển khai bên trong không?

Thiết kế API từ nhu cầu của bên sử dụng giúp hợp đồng phản ánh công việc thực tế và giữ chi tiết triển khai ở phía provider. Khi thao tác, dữ liệu, lỗi và cam kết được mô tả rõ, consumer có thể sử dụng API ổn định trong khi provider thay đổi cấu trúc nội bộ, công nghệ hoặc cách tổ chức module với phạm vi ảnh hưởng được kiểm soát.
