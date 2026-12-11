# Phân biệt hợp đồng cú pháp với hợp đồng hành vi

Một interface có thể biên dịch thành công nhưng hai thành phần vẫn không cộng tác đúng. Ví dụ, phương thức giữ hàng nhận đúng tham số và trả về đúng kiểu kết quả, nhưng lại cho phép hai đơn hàng cùng giữ một đơn vị hàng cuối cùng. Về cú pháp, provider đáp ứng interface; về hành vi, nó vi phạm điều consumer cần.

Trong thiết kế liên kết lỏng, hợp đồng cộng tác cần mô tả cả **hình thức giao tiếp** và **cam kết về kết quả, trạng thái cùng cách xử lý**. Hợp đồng cú pháp cho biết một bên có thể gọi hoặc trao đổi dữ liệu theo cấu trúc nào. Hợp đồng hành vi cho biết khi được sử dụng đúng cách, bên cung cấp phải làm gì, trong điều kiện nào, và consumer có thể dựa vào những kết quả nào.

Phân biệt hai lớp hợp đồng giúp tránh một nhầm lẫn phổ biến: chữ ký phương thức, schema hay tài liệu API đầy đủ về cấu trúc chưa đủ để bảo đảm hành vi ổn định. Muốn giảm tác động dây chuyền khi thay đổi triển khai, cần xác định rõ cả hai lớp cam kết và kiểm thử chúng ở ranh giới.

## 1. Hợp đồng cú pháp là gì?

**Hợp đồng cú pháp (syntactic contract)** mô tả hình thức mà các thành phần phải tuân theo để giao tiếp được với nhau. Nó xác định tên thao tác, kiểu dữ liệu, tham số, giá trị trả về, cấu trúc thông điệp, endpoint hoặc định dạng trao đổi.

Trong một ngôn ngữ có kiểu tĩnh, interface là ví dụ quen thuộc:

~~~ts
interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
}
~~~

Hợp đồng này cho biết consumer có thể gọi hai thao tác:

- Gọi **save** với một đối tượng Order và nhận về một Promise không mang giá trị kết quả.
- Gọi **findById** với một mã định danh và nhận về một Order hoặc null.

Trình biên dịch có thể kiểm tra một lớp triển khai có khai báo đúng tên phương thức, kiểu tham số và kiểu trả về hay không. Nó cũng giúp consumer phát hiện nhiều lỗi như truyền nhầm kiểu dữ liệu hoặc gọi một phương thức không tồn tại.

Hợp đồng cú pháp thường bao gồm:

| Thành phần | Nội dung được quy định | Ví dụ |
|---|---|---|
| Tên và thao tác | Các khả năng có thể gọi | save, findById |
| Tham số | Số lượng, thứ tự, tên và kiểu | id: string |
| Kết quả | Kiểu trả về và cấu trúc dữ liệu | Promise<Order \| null> |
| Schema | Trường, kiểu, bắt buộc hoặc tùy chọn | orderId, amount, currency |
| Giao thức | Cách gửi và nhận dữ liệu | HTTP method, endpoint, content type |
| Định dạng | Cách biểu diễn dữ liệu | JSON, Avro, Protobuf |
| Phiên bản | Phiên bản của giao diện hoặc schema | /v1/orders |

Ở API HTTP, OpenAPI specification hoặc JSON Schema có thể mô tả nhiều phần của hợp đồng cú pháp. Chúng cho biết endpoint nào tồn tại, request có trường gì, response có cấu trúc nào và kiểu dữ liệu nào được chấp nhận.

Tuy nhiên, cú pháp chỉ mô tả hình thức. Nó không tự bảo đảm rằng provider thực hiện đúng nghiệp vụ hoặc consumer diễn giải kết quả giống nhau.

## 2. Hợp đồng hành vi là gì?

**Hợp đồng hành vi (behavioral contract)** mô tả những cam kết về cách một thành phần hoạt động khi consumer sử dụng nó theo điều kiện đã quy định. Nó làm rõ ý nghĩa của thao tác, trạng thái trước và sau, điều kiện thành công, lỗi có thể xảy ra và những thuộc tính mà consumer được phép dựa vào.

Một hợp đồng hành vi có thể bao gồm:

- **Tiền điều kiện (precondition):** điều kiện đầu vào hoặc trạng thái phải đúng trước khi thao tác được gọi.
- **Hậu điều kiện (postcondition):** điều gì phải đúng sau khi thao tác hoàn tất.
- **Bất biến (invariant):** điều kiện phải luôn được duy trì đối với trạng thái hợp lệ.
- **Ngữ nghĩa kết quả:** thành công, từ chối, không tìm thấy hoặc đang xử lý có nghĩa gì.
- **Tác dụng phụ:** dữ liệu nào được tạo, sửa, phát sự kiện hoặc gửi ra ngoài.
- **Thứ tự và thời điểm:** thao tác hoàn tất đồng bộ hay bất đồng bộ, khi nào kết quả có hiệu lực.
- **Lỗi và khả năng phục hồi:** lỗi nào có thể xảy ra, có thể thử lại hay không và cách consumer xử lý.
- **Tính lặp và đồng thời:** gọi lại có tạo tác dụng phụ trùng lặp không, các yêu cầu cạnh tranh được xử lý thế nào.

Ví dụ, hợp đồng cú pháp của thao tác giữ hàng có thể là:

~~~ts
type ReserveRequest = {
  orderId: string;
  productId: string;
  quantity: number;
};

type ReserveResult =
  | { accepted: true; reservationId: string }
  | { accepted: false; reason: "insufficient-stock" };

interface Inventory {
  reserve(request: ReserveRequest): Promise<ReserveResult>;
}
~~~

Hợp đồng hành vi cần giải thích thêm:

1. **quantity** phải là số nguyên dương.
2. Provider chỉ chấp nhận giữ hàng khi số lượng khả dụng đủ tại thời điểm quyết định.
3. Nếu trả về **accepted: true**, provider đã ghi nhận một reservation có định danh và số lượng đó được giữ theo chính sách đã công bố.
4. Nếu trả về **accepted: false**, không có reservation mới được tạo.
5. Tổng số lượng đang giữ và đã phân bổ không được vượt quá lượng có thể phân bổ.
6. Hai yêu cầu đồng thời không được cùng giữ thành công vượt quá số lượng thực có.
7. Consumer có thể giải phóng hoặc xác nhận reservation theo các thao tác được hợp đồng công bố.

Các điều kiện này không được thể hiện đầy đủ trong chữ ký TypeScript. Chúng cần được viết thành tài liệu hợp đồng, thể hiện qua mô hình dữ liệu và được kiểm thử.

## 3. Cùng cú pháp nhưng khác hành vi

Giả sử có hai triển khai cùng đáp ứng interface Inventory:

~~~ts
class InventoryA implements Inventory {
  async reserve(request: ReserveRequest): Promise<ReserveResult> {
    // Kiểm tra số lượng và giữ hàng trong một thao tác nguyên tử.
    return { accepted: true, reservationId: "r-101" };
  }
}

class InventoryB implements Inventory {
  async reserve(request: ReserveRequest): Promise<ReserveResult> {
    // Đọc số lượng trước, sau đó mới cập nhật ở một thao tác riêng.
    return { accepted: true, reservationId: "r-102" };
  }
}
~~~

Cả hai có thể biên dịch vì cùng khai báo phương thức đúng kiểu. Nhưng nếu InventoryB kiểm tra và cập nhật tách rời mà không có khóa, transaction hoặc cơ chế đồng bộ phù hợp, hai yêu cầu đồng thời có thể cùng đọc thấy một đơn vị hàng còn trống và đều trả về thành công.

Như vậy:

- Hợp đồng cú pháp được đáp ứng.
- Hợp đồng hành vi bị vi phạm.
- Consumer có thể nhận hai kết quả thành công trong khi hệ thống không có đủ hàng để thực hiện cả hai.

Một ví dụ khác là phương thức save trả về Promise<void>. Một triển khai hoàn tất Promise sau khi dữ liệu được ghi bền vững; triển khai khác hoàn tất ngay khi dữ liệu được đưa vào bộ đệm trong bộ nhớ. Chữ ký giống nhau, nhưng ý nghĩa “đã lưu” khác nhau. Nếu consumer cần dữ liệu tồn tại sau khi tiến trình khởi động lại, hai triển khai không tương đương về hành vi.

Hợp đồng hành vi cần nói rõ Promise hoàn tất ở thời điểm nào, dữ liệu đã được xác nhận bền vững hay mới chỉ được tiếp nhận, và lỗi có thể xuất hiện sau thời điểm trả kết quả hay không.

## 4. Cùng hành vi mong muốn nhưng khác cú pháp

Hai API có thể cung cấp cùng năng lực nghiệp vụ nhưng dùng hình thức giao tiếp khác nhau.

~~~ts
interface EmailSender {
  send(to: string, subject: string, body: string): Promise<void>;
}
~~~

Một API khác có thể dùng đối tượng:

~~~ts
type EmailMessage = {
  recipient: string;
  subject: string;
  content: string;
};

interface EmailDelivery {
  deliver(message: EmailMessage): Promise<DeliveryReceipt>;
}
~~~

Hai interface khác tên phương thức, cấu trúc tham số và kiểu kết quả. Chúng không tương thích cú pháp trực tiếp. Tuy nhiên, nếu cả hai đều bảo đảm gửi thông điệp đến người nhận theo cùng chính sách đã thỏa thuận, chúng có thể biểu đạt một năng lực hành vi tương đương.

Một adapter có thể chuyển đổi giữa hai hình thức:

~~~ts
class EmailSenderAdapter implements EmailSender {
  constructor(private readonly delivery: EmailDelivery) {}

  async send(
    to: string,
    subject: string,
    body: string
  ): Promise<void> {
    await this.delivery.deliver({
      recipient: to,
      subject,
      content: body
    });
  }
}
~~~

Adapter giữ ổn định hợp đồng mà consumer đang sử dụng trong khi chuyển đổi sang provider có cú pháp khác. Tuy nhiên, adapter chỉ đúng nếu nó bảo toàn ngữ nghĩa: chẳng hạn, nếu Delivery trả về trạng thái bị từ chối thay vì ném lỗi, adapter cần ánh xạ kết quả đó theo cam kết của EmailSender.

Ví dụ cho thấy cú pháp và hành vi có quan hệ nhưng không đồng nhất. Thay đổi cú pháp có thể cần adapter hoặc cập nhật consumer ngay cả khi ý nghĩa nghiệp vụ không đổi. Thay đổi hành vi có thể làm hỏng consumer dù không cần sửa một dòng mã nào.

## 5. Các lớp cam kết trong hợp đồng API

Với API HTTP, hợp đồng cú pháp thường thể hiện qua method, path, header, request schema và response schema. Hợp đồng hành vi bổ sung ý nghĩa nghiệp vụ và cách API hoạt động trong các tình huống cụ thể.

Ví dụ:

~~~http
POST /v1/inventory/reservations
Content-Type: application/json

{
  "orderId": "O-123",
  "productId": "P-456",
  "quantity": 2
}
~~~

Response thành công:

~~~http
201 Created
Content-Type: application/json

{
  "reservationId": "R-789",
  "status": "accepted"
}
~~~

Response từ chối:

~~~http
409 Conflict
Content-Type: application/json

{
  "code": "INSUFFICIENT_STOCK",
  "message": "Not enough available quantity"
}
~~~

Phần cú pháp xác định endpoint, phương thức HTTP, trường request, trường response và mã trạng thái được sử dụng. Hợp đồng hành vi cần làm rõ:

- Yêu cầu hợp lệ khi nào?
- Khi nào provider trả 201 và reservation thực sự có hiệu lực?
- 409 có bảo đảm không tạo reservation hay không?
- Nếu client timeout sau khi server đã xử lý thành công, gửi lại yêu cầu có tạo reservation thứ hai không?
- Reservation hết hạn khi nào?
- Consumer có thể hủy hoặc xác nhận reservation trong những trạng thái nào?
- Các trạng thái có được đọc ngay sau khi tạo hay cần chờ đồng bộ?

Nếu API hỗ trợ idempotency key, hợp đồng phải nêu rõ phạm vi và thời gian hiệu lực của key, cách xử lý request lặp và liệu cùng một key với payload khác có bị từ chối hay không. Chỉ thêm trường **Idempotency-Key** vào header chưa đủ để consumer biết cam kết thực tế.

## 6. Các cam kết hành vi thường bị bỏ sót

### Ý nghĩa của thành công

Một phương thức trả về thành công có thể có nhiều cách diễn giải. “Đã tiếp nhận”, “đã xử lý”, “đã lưu bền vững” và “đã hoàn tất nghiệp vụ” là các trạng thái khác nhau.

Nếu provider chỉ tiếp nhận thông điệp vào hàng đợi, consumer không nên hiểu rằng tác vụ đã hoàn thành. Hợp đồng nên nêu rõ trạng thái được trả về và sự kiện hoặc cơ chế nào thông báo kết quả cuối cùng.

### Ngữ nghĩa lỗi

Một exception tổng quát hoặc mã HTTP 500 không cho consumer biết có nên thử lại hay yêu cầu người dùng sửa dữ liệu. Hợp đồng nên phân biệt lỗi đầu vào, lỗi nghiệp vụ, lỗi tạm thời và kết quả chưa xác định.

Ví dụ, lỗi “không đủ hàng” thường không nên thử lại ngay một cách vô hạn. Lỗi timeout khi gọi provider có thể để lại kết quả chưa biết: yêu cầu có thể đã được xử lý nhưng phản hồi bị mất. Consumer cần một cách truy vấn trạng thái hoặc gửi lại an toàn theo chính sách idempotency.

### Thứ tự và thời điểm

Một API bất đồng bộ có thể trả về trước khi công việc hoàn tất. Hợp đồng cần xác định consumer nhận được mã theo dõi nào, cách truy vấn trạng thái và những đảm bảo về thứ tự xử lý.

Với sự kiện, publisher có thể bảo đảm sự kiện được ghi vào outbox cùng giao dịch nghiệp vụ, nhưng việc giao nhận đến subscriber có thể diễn ra sau đó. Consumer cần biết sự kiện có thể đến trễ, lặp hoặc sai thứ tự hay không.

### Tính nhất quán và khả năng đọc lại

Một thao tác ghi có thể hoàn tất trước khi mọi bản đọc phản ánh dữ liệu mới. Nếu consumer dựa vào read-after-write consistency, đây là một phần của hợp đồng hành vi.

Không nên để consumer vô tình dựa vào hành vi của một triển khai cụ thể như cơ sở dữ liệu hiện tại có độ trễ thấp. Hãy công bố mức nhất quán mà provider thực sự cam kết.

### Đồng thời và tính nguyên tử

Một thao tác giữ hàng hoặc chuyển tiền thường cần đảm bảo không có hai yêu cầu cạnh tranh cùng vượt qua một điều kiện. Hợp đồng có thể yêu cầu thao tác có hiệu lực nguyên tử đối với một khóa nghiệp vụ hoặc một tài nguyên cụ thể.

Chữ ký phương thức không thể biểu đạt đầy đủ điều này. Cần mô tả phạm vi đồng bộ, kết quả khi xung đột và cách consumer xử lý tranh chấp.

## 7. Hợp đồng hành vi và nguyên tắc thay thế Liskov

Nguyên tắc thay thế Liskov (Liskov Substitution Principle - LSP) nói rằng một implementation hoặc kiểu con có thể thay thế kiểu cơ sở mà không làm hỏng tính đúng đắn mà consumer mong đợi.

Một cách thực tế để hiểu LSP là: implementation thay thế phải giữ các cam kết hành vi của abstraction.

Ví dụ, interface Repository quy định rằng save hoàn tất khi dữ liệu đã được lưu bền vững. Một implementation chỉ ghi vào bộ nhớ tạm rồi trả về thành công không thể thay thế implementation thật nếu consumer dựa vào cam kết bền vững đó.

Một implementation thay thế không nên:

- Đòi hỏi tiền điều kiện nghiêm ngặt hơn những gì hợp đồng cho phép.
- Làm yếu hậu điều kiện mà consumer dựa vào.
- Vi phạm bất biến được công bố.
- Thay đổi ý nghĩa của kết quả hoặc lỗi theo cách không tương thích.
- Tạo tác dụng phụ hoặc thứ tự xử lý trái với cam kết.

Ví dụ, nếu hợp đồng cho phép gọi release nhiều lần và cam kết thao tác lặp lại không gây hại, một implementation không thể tùy tiện ném lỗi khi reservation đã được giải phóng nếu consumer được phép retry.

LSP không yêu cầu mọi implementation có cùng cách thực hiện nội bộ. Chúng có thể dùng database, tệp, bộ nhớ hoặc API bên ngoài khác nhau. Điều cần giữ là hành vi quan sát được theo hợp đồng.

## 8. Ghi hợp đồng hành vi một cách rõ ràng

Không phải mọi dự án đều cần một tài liệu dài cho mỗi phương thức. Tuy nhiên, với ranh giới quan trọng, đặc biệt là API công khai, sự kiện liên dịch vụ hoặc thao tác có tác dụng phụ, nên ghi rõ các cam kết mà consumer cần dựa vào.

Một mẫu ghi nhận:

| Nội dung | Câu hỏi | Ví dụ cho thao tác reserve |
|---|---|---|
| Cú pháp | Gọi bằng dữ liệu nào? | orderId, productId, quantity |
| Tiền điều kiện | Điều gì phải đúng trước khi gọi? | quantity là số nguyên dương |
| Hậu điều kiện thành công | Điều gì đúng nếu thành công? | reservation được tạo và giữ lượng hàng |
| Hậu điều kiện từ chối | Điều gì đúng nếu không chấp nhận? | không tạo reservation |
| Bất biến | Điều gì luôn phải được duy trì? | không giữ vượt lượng khả dụng |
| Lỗi | Các trường hợp lỗi nào có thể xảy ra? | dữ liệu sai, xung đột, timeout |
| Tính lặp | Gửi lại cùng yêu cầu có an toàn không? | cùng idempotency key trả về cùng kết quả |
| Thời điểm | Khi nào kết quả có hiệu lực? | sau khi thao tác được xác nhận |
| Quan sát | Consumer theo dõi trạng thái ra sao? | reservationId và API truy vấn trạng thái |

Có thể ghi một phần hợp đồng ngay trong interface hoặc tài liệu API:

~~~ts
interface Inventory {
  /**
   * Creates a reservation for the requested quantity.
   *
   * Preconditions:
   * - quantity is a positive integer.
   *
   * Behavior:
   * - A successful result represents a persisted reservation.
   * - Concurrent requests must not reserve more than available stock.
   * - A rejected result does not create a reservation.
   * - Repeating a request with the same idempotency key returns
   *   the original outcome within the documented retention period.
   */
  reserve(
    request: ReserveRequest,
    idempotencyKey: string
  ): Promise<ReserveResult>;
}
~~~

Tài liệu cần phù hợp với hành vi thật và có thể được kiểm thử. Một comment mô tả cam kết nhưng implementation không tuân thủ sẽ tạo ra hợp đồng sai lệch. Nên xem hợp đồng là một phần của thiết kế và phát hành, có chủ sở hữu và quy trình cập nhật.

## 9. Kiểm thử hợp đồng cú pháp và hành vi

Hai lớp hợp đồng cần những loại kiểm thử khác nhau, dù một số công cụ có thể hỗ trợ cả hai.

### Kiểm thử cú pháp

Mục tiêu là phát hiện sai lệch về cấu trúc và khả năng giao tiếp:

- Type checking xác nhận implementation đáp ứng interface.
- Schema validation xác nhận request và response đúng cấu trúc.
- API specification validation xác nhận endpoint, method và kiểu dữ liệu.
- Serialization test xác nhận dữ liệu được mã hóa và giải mã đúng.
- Compatibility check xác nhận thay đổi schema có làm hỏng consumer hiện tại không.

Các kiểm thử này hữu ích để phát hiện lỗi trước khi chạy nghiệp vụ, nhưng không chứng minh provider làm đúng cam kết.

### Kiểm thử hành vi

Mục tiêu là xác nhận kết quả và trạng thái phù hợp với hợp đồng:

- Đầu vào hợp lệ tạo ra hậu điều kiện đã cam kết.
- Đầu vào không hợp lệ bị từ chối theo quy tắc.
- Lỗi và timeout được biểu diễn đúng.
- Tác dụng phụ chỉ xảy ra trong các trường hợp đã công bố.
- Các bất biến vẫn đúng khi nhiều yêu cầu chạy đồng thời.
- Thao tác lặp lại tuân thủ chính sách idempotency.
- Các implementation khác nhau có hành vi quan sát được tương đương.

Ví dụ kiểm thử hành vi cho Inventory:

~~~ts
it("does not reserve more than available stock", async () => {
  const inventory = createInventory({ productId: "P-1", available: 1 });

  const results = await Promise.all([
    inventory.reserve({ orderId: "O-1", productId: "P-1", quantity: 1 }),
    inventory.reserve({ orderId: "O-2", productId: "P-1", quantity: 1 })
  ]);

  expect(results.filter(result => result.accepted)).toHaveLength(1);
});
~~~

Kiểm thử này xác nhận một cam kết hành vi dưới điều kiện cạnh tranh. Nó không chỉ kiểm tra rằng hàm có thể được gọi và trả về đúng kiểu.

### Contract test giữa consumer và provider

Consumer-driven contract test ghi nhận những phần của hợp đồng mà consumer thực sự sử dụng. Provider chạy kiểm thử hoặc xác minh để chứng minh mình vẫn đáp ứng những kỳ vọng đó.

Một bộ kiểm thử hợp đồng tốt nên kiểm tra cả cấu trúc và ngữ nghĩa quan trọng. Ví dụ, response có trường reservationId đúng kiểu là kiểm tra cú pháp; reservationId đó đại diện cho một reservation đã được ghi nhận theo cam kết là kiểm tra hành vi.

Không nên biến contract test thành bản sao của implementation. Hãy kiểm tra hành vi quan sát được và các cam kết công khai, để provider có thể thay đổi cấu trúc nội bộ mà không buộc consumer sửa kiểm thử.

## 10. Thay đổi hợp đồng mà không gây tác động dây chuyền

Khi một hợp đồng thay đổi, trước hết hãy xác định thay đổi thuộc lớp cú pháp hay lớp hành vi.

| Loại thay đổi | Ví dụ | Rủi ro với consumer |
|---|---|---|
| Cú pháp phá vỡ tương thích | Đổi tên phương thức, xóa trường bắt buộc, đổi kiểu | Consumer có thể không biên dịch hoặc không parse được |
| Cú pháp bổ sung tương thích | Thêm trường tùy chọn có mặc định | Consumer cũ có thể tiếp tục hoạt động nếu schema cho phép |
| Hành vi phá vỡ tương thích | Thay ý nghĩa success, đổi chính sách retry, giảm độ bền dữ liệu | Consumer vẫn chạy nhưng xử lý sai nghiệp vụ |
| Hành vi bổ sung tương thích | Thêm một kết quả hoặc trạng thái mới mà consumer có thể bỏ qua an toàn | Consumer cần được xác minh cách xử lý giá trị mới |
| Thay đổi triển khai nội bộ | Đổi database hoặc thuật toán nhưng giữ nguyên cam kết | Consumer không cần biết nếu hợp đồng được giữ đúng |

Một thay đổi cú pháp có thể được chuyển đổi bằng adapter hoặc phiên bản API mới. Một thay đổi hành vi cần đánh giá consumer dựa vào cam kết nào, kể cả khi chữ ký và schema không đổi.

Quy trình xử lý:

1. Xác định hợp đồng và provider sở hữu nó.
2. Liệt kê consumer trực tiếp và các tích hợp bên ngoài có thể chưa quan sát được.
3. Ghi rõ phần cú pháp và phần hành vi đang thay đổi.
4. Kiểm tra tương thích với cách từng consumer sử dụng hợp đồng.
5. Nếu cần, hỗ trợ song song phiên bản hoặc chuyển đổi qua adapter.
6. Chạy kiểm thử cú pháp, hành vi và contract test.
7. Chỉ loại bỏ cam kết hoặc phiên bản cũ khi đã có bằng chứng consumer chuyển đổi.

Ví dụ, đổi kiểu trường quantity từ số sang chuỗi có thể phá vỡ cú pháp. Nhưng giữ nguyên kiểu số mà thay đổi ý nghĩa từ “số lượng yêu cầu” sang “số lượng đã xác nhận” là phá vỡ hành vi. Cả hai đều cần quản lý như thay đổi hợp đồng.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho rằng biên dịch thành công nghĩa là hợp đồng đúng | Bỏ sót sai lệch ngữ nghĩa và bất biến | Kiểm thử hành vi và ghi hậu điều kiện |
| Chỉ tài liệu hóa tên và kiểu tham số | Consumer không biết ý nghĩa thành công, lỗi và thời điểm | Ghi rõ ngữ nghĩa, tác dụng phụ và điều kiện |
| Dựa vào hành vi ngẫu nhiên của implementation | Thay công nghệ làm consumer hỏng | Công bố hành vi được cam kết, không dựa vào chi tiết tình cờ |
| Dùng mock quá chi tiết | Kiểm thử bị khóa vào cấu trúc nội bộ | Kiểm tra kết quả và hợp đồng quan sát được |
| Thêm trường hoặc trạng thái mà không xem consumer | Consumer có thể không xử lý giá trị mới | Đánh giá tương thích và kiểm thử consumer |
| Gọi timeout là thất bại chắc chắn | Có thể thử lại một thao tác đã thành công và tạo tác dụng phụ trùng | Quy định idempotency và cách truy vấn trạng thái |
| Dùng comment thay cho kiểm thử | Cam kết có thể lệch với hành vi thật | Tự động hóa kiểm thử hợp đồng quan trọng |

## 12. Quy trình thực hành

Khi thiết kế hoặc xem xét một hợp đồng cộng tác, hãy dùng các bước sau:

1. **Mô tả năng lực:** consumer cần provider thực hiện việc gì?
2. **Xác định cú pháp:** thao tác, schema, kiểu dữ liệu, endpoint và phiên bản nào được công bố?
3. **Xác định hành vi:** tiền điều kiện, hậu điều kiện, bất biến, lỗi, tác dụng phụ và thời điểm có hiệu lực là gì?
4. **Xác định consumer:** những thành phần nào dựa vào cấu trúc hoặc ngữ nghĩa nào?
5. **Đánh giá khả năng thay thế:** một implementation khác có thể đáp ứng cùng cam kết không?
6. **Chọn kiểm thử phù hợp:** type checking và schema validation cho cú pháp; unit, integration và contract test cho hành vi.
7. **Quản lý thay đổi:** đánh giá riêng thay đổi cú pháp và hành vi, lập kế hoạch tương thích cho consumer.

## Kết luận

Hợp đồng cú pháp quy định cách các thành phần giao tiếp: tên thao tác, kiểu dữ liệu, schema, endpoint và định dạng. Hợp đồng hành vi quy định ý nghĩa của sự cộng tác: điều kiện, kết quả, bất biến, lỗi, tác dụng phụ, thứ tự và thời điểm. Hai triển khai có thể cùng cú pháp nhưng khác hành vi; hai API có thể khác cú pháp nhưng cung cấp năng lực hành vi tương đương qua adapter. Muốn giữ liên kết lỏng, cần mô tả và kiểm thử cả hai lớp cam kết, để consumer dựa vào hành vi được công bố thay vì giả định về chi tiết triển khai.
