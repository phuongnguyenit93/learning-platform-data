# Phân biệt tách tiến trình với tự chủ về hợp đồng và thay đổi

Chia một ứng dụng thành nhiều tiến trình hoặc dịch vụ có thể tạo ranh giới triển khai và vận hành riêng. Nhưng việc chạy ở process, container hoặc máy chủ khác không tự động làm các thành phần ít phụ thuộc nhau. Nếu một dịch vụ phải biết schema database nội bộ của dịch vụ khác, phải triển khai cùng lúc với consumer, hoặc phải phối hợp thay đổi qua nhiều nhóm mỗi khi một trường API đổi, hệ thống vẫn có coupling mạnh dù đã được chia thành nhiều tiến trình.

**Tách tiến trình (process separation)** là quyết định triển khai các thành phần trong những tiến trình độc lập. Nó tạo ranh giới về bộ nhớ, lỗi, tài nguyên và thường cả giao tiếp mạng. **Tự chủ về hợp đồng và thay đổi (contract and change autonomy)** là khả năng một thành phần thay đổi implementation, phát hành phiên bản và vận hành mà không buộc các thành phần khác phải sửa hoặc triển khai đồng thời, miễn là nó vẫn giữ các cam kết đã công bố.

Hai khái niệm có liên quan nhưng không đồng nghĩa. Tách tiến trình có thể hỗ trợ cô lập lỗi và mở rộng độc lập. Tự chủ về thay đổi phụ thuộc vào hợp đồng ổn định, quyền sở hữu dữ liệu, quản lý tương thích, kiểm thử consumer và khả năng phối hợp khi có thay đổi phá vỡ cam kết. Một modular monolith có thể có ranh giới hợp đồng tốt; một hệ thống microservices có thể vẫn bị khóa chặt vào nhau.

## 1. Hai loại độc lập cần đánh giá riêng

Hãy xem hai dịch vụ: Order và Inventory.

Trong một hệ thống tách tiến trình, Order gọi Inventory qua HTTP. Điều đó tạo ranh giới mạng, nhưng nếu Order truy vấn trực tiếp bảng inventory_items, phụ thuộc vào tên cột hoặc yêu cầu Inventory phải triển khai cùng thời điểm khi schema đổi, hai dịch vụ vẫn phụ thuộc mạnh.

Ngược lại, nếu Order chỉ sử dụng API giữ hàng đã công bố, Inventory sở hữu dữ liệu tồn kho và thay đổi nội bộ mà không làm đổi hành vi API, hai thành phần có thể phát hành độc lập hơn.

| Khía cạnh | Tách tiến trình | Tự chủ về hợp đồng và thay đổi |
|---|---|---|
| Ranh giới | Bộ nhớ và vòng đời tiến trình riêng | Cam kết giao tiếp và quyền sở hữu rõ |
| Giao tiếp | IPC, HTTP, RPC, message broker hoặc file | API, command, event và schema có ngữ nghĩa ổn định |
| Triển khai | Có thể triển khai riêng về mặt kỹ thuật | Có thể phát hành mà không buộc consumer thay đổi cùng lúc |
| Dữ liệu | Có thể dùng database riêng hoặc chung | Owner và write authority được xác định |
| Lỗi | Có thể cô lập một phần lỗi tiến trình | Consumer xử lý lỗi và trạng thái theo hợp đồng |
| Thay đổi | Có thể vẫn yêu cầu phối hợp nhiều dịch vụ | Thay đổi nội bộ ít lan sang consumer |
| Bằng chứng | Process/container/deployment topology | Contract tests, compatibility policy, ownership và release history |

Tách tiến trình trả lời câu hỏi “các thành phần chạy ở đâu và lỗi được cô lập thế nào?”. Tự chủ về thay đổi trả lời câu hỏi “một thành phần có thể thay đổi mà các consumer vẫn hoạt động đúng không?”.

## 2. Tách tiến trình không tự tạo ra liên kết lỏng

Một hệ thống có thể có nhiều dịch vụ riêng nhưng vẫn dùng chung một schema database:

~~~text
Order Service --------+
                      |
Inventory Service ----+---- Shared Database
                      |
Payment Service ------+
~~~

Mỗi dịch vụ chạy trong một process, nhưng tất cả cùng đọc và ghi các bảng. Một migration đổi tên cột có thể làm nhiều dịch vụ hỏng. Một dịch vụ có thể vô tình cập nhật trạng thái do dịch vụ khác sở hữu, bỏ qua bất biến nghiệp vụ. Các nhóm cần thống nhất lịch triển khai vì một thay đổi schema ảnh hưởng tất cả.

Một tình huống khác: Order gọi Inventory qua HTTP, nhưng request phải gửi nguyên object nội bộ InventoryEntity do ORM tạo. Khi Inventory đổi cấu trúc entity, Order cũng phải cập nhật dù ý nghĩa nghiệp vụ không đổi. Ranh giới mạng không bảo vệ được consumer khỏi chi tiết nội bộ bị rò rỉ.

Các dấu hiệu này cho thấy hệ thống đã tách về mặt tiến trình nhưng chưa tách tốt về hợp đồng và quyền sở hữu.

## 3. Một modular monolith vẫn có thể có ranh giới tốt

Trong modular monolith, nhiều module chạy trong cùng một tiến trình và thường được đóng gói trong một ứng dụng triển khai chung. Điều đó không ngăn module có hợp đồng rõ ràng.

Ví dụ:

~~~text
+------------------------------------------------+
|                 Application                    |
|                                                |
|  +-------------+      +--------------------+   |
|  | Order       |----->| Inventory Contract  |   |
|  | Module      |      +--------------------+   |
|  +-------------+                 ^              |
|                                  | implements   |
|                        +--------------------+  |
|                        | Inventory Module   |  |
|                        | owns stock rules   |  |
|                        +--------------------+  |
+------------------------------------------------+
~~~

Order chỉ gọi năng lực công khai của Inventory. Nó không truy cập repository nội bộ hoặc sửa dữ liệu tồn kho trực tiếp. Module Inventory có thể thay cấu trúc bảng, thuật toán phân bổ hoặc cache mà không buộc Order thay đổi, miễn là hợp đồng giữ nguyên.

Lợi ích:
- Có thể kiểm thử module qua hợp đồng.
- Phụ thuộc mã nguồn có thể được kiểm soát bằng package boundary.
- Có thể thay implementation bên trong mà không sửa consumer.
- Không phải trả chi phí mạng và vận hành phân tán cho mọi lời gọi nội bộ.

Giới hạn:
- Các module thường được phát hành cùng một artifact.
- Lỗi process có thể ảnh hưởng toàn ứng dụng.
- Mở rộng theo module có thể khó nếu không tách deployment.
- Cần kiểm soát import, database access và các đường đi vòng qua ranh giới.

Điều này cho thấy độc lập về hợp đồng có thể tồn tại trước khi tách tiến trình. Có thể bắt đầu bằng ranh giới module rõ, sau đó chỉ tách process khi nhu cầu triển khai, mở rộng, bảo mật hoặc cô lập lỗi thực sự yêu cầu.

## 4. Hợp đồng công khai mới là ranh giới cộng tác

Một hợp đồng tốt mô tả điều consumer được phép dựa vào. Hợp đồng có thể gồm:

- Các thao tác hoặc message được hỗ trợ.
- Ý nghĩa của request và response.
- Điều kiện đầu vào và bất biến.
- Kết quả thành công, từ chối, lỗi và trạng thái chưa xác định.
- Ngữ nghĩa thời gian, timeout, retry và idempotency.
- Quyền truy cập, tenant và phạm vi dữ liệu.
- Tương thích phiên bản và chính sách ngừng hỗ trợ.

Ví dụ, Inventory công bố một hợp đồng giữ hàng:

~~~ts
type ReserveItemsCommand = Readonly<{
  orderId: string;
  items: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
  idempotencyKey: string;
}>;

type ReserveItemsResult =
  | Readonly<{
      status: "reserved";
      reservationId: string;
      expiresAt: string;
    }>
  | Readonly<{
      status: "rejected";
      reason: "insufficient-stock" | "invalid-quantity";
    }>;

interface InventoryPort {
  reserve(command: ReserveItemsCommand): Promise<ReserveItemsResult>;
}
~~~

Consumer dựa vào ý nghĩa “giữ các mặt hàng cho đơn hàng” và các kết quả được định nghĩa. Nó không cần biết Inventory đang dùng PostgreSQL, Redis, thuật toán phân bổ theo kho hay cấu trúc bảng nào.

Hợp đồng không cần phơi bày mọi chi tiết triển khai. Nếu consumer cần biết số lượng đã giữ, thời điểm hết hạn hoặc cách tra cứu trạng thái, những điều đó cần được biểu đạt. Nếu consumer không cần biết tên bảng, khóa cache hoặc thư viện ORM, không nên đưa chúng vào hợp đồng.

## 5. Tự chủ về thay đổi bắt đầu từ quyền sở hữu dữ liệu

Một dịch vụ khó thay đổi độc lập nếu các dịch vụ khác ghi trực tiếp vào dữ liệu nguồn của nó.

Ví dụ, Order Service cập nhật available_quantity trong bảng Inventory để giữ hàng. Khi Inventory bổ sung quy tắc hàng đang kiểm định hoặc giới hạn theo kho, Order vẫn có thể ghi theo logic cũ và tạo trạng thái sai.

Một ranh giới tốt phân định:

- Inventory sở hữu số lượng khả dụng, reservation và quy tắc phân bổ.
- Order sở hữu trạng thái đơn và quyết định nghiệp vụ của đơn.
- Payment sở hữu giao dịch, trạng thái thu tiền và hoàn tiền.
- Các dịch vụ khác yêu cầu thay đổi qua API hoặc command của owner.

Một database vật lý có thể được dùng chung trong giai đoạn chuyển đổi hoặc trong modular monolith. Tuy vậy, quyền ghi logic nên thuộc về owner. Nếu consumer cần đọc, hãy cung cấp query contract hoặc read model được hỗ trợ.

| Mô hình | Tác động đến tự chủ |
|---|---|
| Mỗi dịch vụ ghi bảng của mình, dịch vụ khác gọi API | Hỗ trợ quyền sở hữu và thay đổi độc lập |
| Nhiều dịch vụ cùng ghi một bảng nguồn | Thay schema hoặc quy tắc dễ gây phối hợp đồng thời |
| Consumer đọc view được công bố, không ghi nguồn | Có thể duy trì hợp đồng đọc ổn định |
| Consumer truy vấn bảng nội bộ tùy ý | Coupling với schema và quyết định lưu trữ |
| Read model riêng được cập nhật qua event | Tăng tự chủ truy vấn nhưng cần xử lý độ trễ và schema event |

Tách database vật lý có thể củng cố ranh giới, nhưng chỉ đổi connection string mà không thay đổi quyền sở hữu và hợp đồng chưa giải quyết được coupling.

## 6. Khả năng triển khai độc lập cần tương thích ngược

Một dịch vụ có thể có pipeline triển khai riêng nhưng vẫn không thể phát hành độc lập nếu mọi consumer phải nâng cấp cùng lúc.

Ví dụ, Inventory thay response từ:

~~~json
{
  "available": 12
}
~~~

sang:

~~~json
{
  "stock": {
    "quantity": 12,
    "unit": "piece"
  }
}
~~~

Nếu consumer cũ vẫn mong trường available, họ có thể hỏng ngay sau khi provider triển khai. Hai dịch vụ có pipeline riêng, nhưng thay đổi contract buộc phải phối hợp.

Một cách chuyển đổi an toàn hơn:

1. Provider bổ sung trường mới và tiếp tục trả trường cũ.
2. Consumer chuyển sang đọc trường mới.
3. Provider theo dõi việc sử dụng trường cũ và xác nhận các consumer đã di chuyển.
4. Sau thời gian thông báo và chính sách deprecation, provider mới loại bỏ trường cũ trong một phiên bản thay đổi phá vỡ có kiểm soát.

Không phải mọi thay đổi đều cần version API mới. Thêm một trường optional có thể tương thích nếu consumer được thiết kế để bỏ qua trường chưa biết và provider không thay đổi ý nghĩa trường cũ. Ngược lại, đổi đơn vị, ý nghĩa trạng thái, thứ tự sự kiện hoặc cách xử lý lỗi có thể phá vỡ consumer dù schema không đổi.

## 7. Phân loại thay đổi tương thích và phá vỡ

Một quy trình quản lý hợp đồng cần xem cả cấu trúc lẫn ngữ nghĩa.

| Thay đổi | Rủi ro tương thích | Ghi chú |
|---|---|---|
| Thêm trường optional với default rõ | Thường thấp | Consumer cũ cần bỏ qua trường lạ |
| Thêm một giá trị enum mới | Có thể cao | Consumer có thể dùng switch exhaustive hoặc từ chối giá trị chưa biết |
| Xóa hoặc đổi tên trường | Cao | Consumer hiện tại có thể không parse được |
| Đổi đơn vị từ đồng sang xu | Rất cao | Cấu trúc giống nhưng ý nghĩa thay đổi |
| Thay đổi ý nghĩa accepted | Rất cao | Consumer ra quyết định sai |
| Thay đổi quy tắc retry hoặc idempotency | Cao | Có thể tạo tác dụng phụ lặp |
| Thay đổi thứ tự event được bảo đảm | Cao | Consumer có thể xây dựng trạng thái sai |
| Giảm quyền hoặc thay đổi phạm vi dữ liệu | Cao | Luồng tích hợp có thể bị từ chối |
| Thay implementation database nhưng giữ hợp đồng | Thường thấp | Cần kiểm thử hành vi và hiệu năng cam kết |

Tương thích không chỉ là schema có parse được hay không. Một API có thể giữ nguyên JSON nhưng thay đổi ý nghĩa của trường. Đó vẫn là thay đổi phá vỡ hợp đồng hành vi.

## 8. Consumer-driven contract testing

Một cách kiểm chứng tự chủ về hợp đồng là ghi lại những điều consumer thực sự cần và kiểm tra provider có đáp ứng hay không.

**Consumer-driven contract test** mô tả request mà consumer gửi, response hoặc event mà consumer dựa vào, cùng các cam kết liên quan. Provider chạy kiểm thử này để xác nhận thay đổi implementation vẫn giữ hợp đồng.

Ví dụ, Order cần:
- Gửi reserve với orderId và danh sách mặt hàng.
- Nhận reserved cùng reservationId và expiry.
- Nhận rejected với reason được hỗ trợ.
- Gửi lại cùng idempotencyKey mà không tạo reservation trùng.

Consumer test có thể ghi rõ kỳ vọng:

~~~ts
const command: ReserveItemsCommand = {
  orderId: "O-100",
  items: [{ productId: "P-1", quantity: 2 }],
  idempotencyKey: "O-100-reserve"
};

const result = await inventory.reserve(command);

if (result.status === "reserved") {
  expect(result.reservationId).toBeTruthy();
  expect(result.expiresAt).toBeTruthy();
} else {
  expect([
    "insufficient-stock",
    "invalid-quantity"
  ]).toContain(result.reason);
}
~~~

Ví dụ minh họa kỳ vọng của consumer, không thay thế việc kiểm tra đầy đủ schema, xác thực và tác dụng phụ. Provider cần chạy contract suite với adapter hoặc service thật trong môi trường kiểm thử phù hợp.

Contract test giúp phát hiện thay đổi phá vỡ trước khi triển khai. Nó không chứng minh mọi khía cạnh phi chức năng như latency, throughput, bảo mật hoặc khả năng phục hồi. Các cam kết đó cần kiểm thử và giám sát riêng.

## 9. Event contract cũng cần được quản lý

Trong kiến trúc event-driven, provider phát sự kiện để consumer xây dựng read model hoặc tiếp tục quy trình. Tách tiến trình không làm event tự động trở thành hợp đồng ổn định.

Một event nên công bố:
- Tên và ý nghĩa sự kiện.
- Định danh event và aggregate/entity liên quan.
- Thời điểm xảy ra và phiên bản schema.
- Các trường có ngữ nghĩa ổn định.
- Quy tắc giao lại, trùng lặp và thứ tự.
- Cách consumer xử lý trường mới hoặc event chưa biết.
- Quyền sở hữu và chính sách lưu giữ dữ liệu.

Ví dụ:

~~~ts
type OrderConfirmedV1 = Readonly<{
  eventId: string;
  eventType: "order.confirmed";
  schemaVersion: 1;
  orderId: string;
  confirmedAt: string;
  totalMinor: number;
  currency: string;
}>;
~~~

Nếu provider đổi totalMinor từ đơn vị nhỏ nhất sang đơn vị lớn nhất nhưng không đổi tên hoặc version, consumer vẫn parse được nhưng tính toán sai. Đây là lỗi tương thích ngữ nghĩa.

Một consumer nên xử lý event idempotently vì broker có thể giao lại message. Nếu event có thể đến sai thứ tự, consumer cần version hoặc sequence để bỏ qua cập nhật cũ. Những cam kết này phải được công bố và kiểm thử.

## 10. Tự chủ không có nghĩa là không bao giờ phối hợp

Một thành phần không thể thay đổi tùy ý nếu thay đổi đó làm đổi hợp đồng mà consumer đang sử dụng. Tự chủ nghĩa là có thể thay đổi implementation trong phạm vi cam kết, đồng thời có quy trình minh bạch khi cần thay đổi hợp đồng.

Các trường hợp vẫn cần phối hợp:

- Thay đổi phá vỡ hợp đồng public.
- Thay đổi chính sách bảo mật hoặc quyền truy cập.
- Thay đổi ngữ nghĩa nghiệp vụ mà consumer dựa vào.
- Di chuyển dữ liệu hoặc thay đổi quy trình cần chuyển đổi đồng bộ.
- Thay đổi event ordering hoặc semantics của workflow.
- Thay đổi SLO hoặc giới hạn vận hành ảnh hưởng consumer.

Mục tiêu là giảm phối hợp không cần thiết và làm phần phối hợp bắt buộc trở nên có kế hoạch. Một quy trình deprecation tốt có thể gồm công bố thay đổi, thời hạn hỗ trợ, đo mức sử dụng, hướng dẫn migration và xác nhận consumer đã chuyển đổi.

## 11. Các phụ thuộc vận hành vẫn có thể khóa dịch vụ với nhau

Ngay cả khi hợp đồng API ổn định, hai dịch vụ có thể phụ thuộc vận hành quá chặt.

Ví dụ:
- Order không thể phục vụ request nếu Inventory chậm, dù có thể chấp nhận trạng thái pending.
- Một deployment yêu cầu khởi động đồng thời tất cả dịch vụ theo thứ tự cố định.
- Một dịch vụ cần credential hoặc secret của dịch vụ khác để khởi động.
- Retry không giới hạn làm provider quá tải và kéo consumer sụp theo.
- Một shared cache hoặc message broker là điểm lỗi chung không có phương án phục hồi.
- Consumer giả định provider luôn sẵn sàng và không xử lý timeout.

Tự chủ về thay đổi cần cả hợp đồng vận hành:
- Timeout và deadline.
- Retry có giới hạn, backoff và jitter.
- Circuit breaker hoặc bulkhead khi phù hợp.
- Idempotency và xử lý kết quả chưa xác định.
- Queue hoặc trạng thái pending khi nghiệp vụ cho phép bất đồng bộ.
- Health/readiness và quy trình khởi động.
- SLO, giới hạn tải và chính sách thay đổi có thông báo.

Không phải dịch vụ nào cũng cần mọi mẫu resilience. Hãy chọn theo mức độ quan trọng, khả năng chấp nhận lỗi và tác dụng phụ của từng thao tác.

## 12. Độc lập triển khai khác với độc lập phát triển và vận hành

Có nhiều chiều tự chủ:

| Chiều tự chủ | Ý nghĩa | Câu hỏi đánh giá |
|---|---|---|
| Mã nguồn | Có thể thay implementation mà không sửa module khác | Consumer có phụ thuộc chi tiết nội bộ không? |
| Hợp đồng | Có thể phát hành thay đổi tương thích | Có schema/API/event contract và chính sách version không? |
| Dữ liệu | Có quyền sở hữu và thay đổi nguồn dữ liệu riêng | Có module khác ghi trực tiếp không? |
| Triển khai | Có thể phát hành artifact riêng | Consumer có phải deploy cùng lúc không? |
| Mở rộng | Có thể tăng/giảm năng lực riêng | Tải của dịch vụ có bị ràng buộc vào dịch vụ khác không? |
| Vận hành | Có thể giám sát, phục hồi và xử lý lỗi riêng | Có runbook, SLO, alert và quyền truy cập phù hợp không? |
| Tổ chức | Nhóm chịu trách nhiệm rõ cho một năng lực | Ai sở hữu API, incident và thay đổi? |

Một dịch vụ có thể triển khai độc lập nhưng không tự chủ dữ liệu. Một module có thể dùng chung tiến trình nhưng tự chủ về hợp đồng và code. Vì vậy, không nên dùng số lượng service hoặc container làm thước đo duy nhất của mức độ liên kết lỏng.

## 13. Khi nào nên tách tiến trình?

Tách tiến trình có chi phí: giao tiếp mạng, serialization, triển khai, logging phân tán, bảo mật service-to-service, retry, quan sát và xử lý lỗi một phần. Chỉ nên tách khi lợi ích của ranh giới runtime đủ lớn.

Lý do có thể phù hợp:
- Thành phần cần mở rộng độc lập vì tải khác biệt rõ.
- Cần cô lập lỗi hoặc giới hạn blast radius.
- Có yêu cầu bảo mật, quyền truy cập hoặc mạng riêng.
- Vòng đời phát hành và vận hành thực sự khác.
- Nhóm sở hữu năng lực có thể chịu trách nhiệm từ phát triển đến production.
- Tác vụ nền hoặc workload cần tài nguyên riêng.

Lý do chưa đủ:
- Muốn “trông giống microservices”.
- Một module có nhiều class.
- Muốn thêm interface hoặc một endpoint mà chưa có ranh giới nghiệp vụ.
- Chỉ để tránh tổ chức package hoặc kiểm soát dependency trong monolith.
- Nghĩ rằng process riêng tự động giải quyết coupling dữ liệu và hợp đồng.

Có thể giữ một modular monolith trong khi củng cố hợp đồng, ownership và contract tests. Khi cần tách process, các ranh giới đã rõ sẽ giúp quá trình chuyển đổi dễ kiểm soát hơn.

## 14. Quy trình đánh giá tự chủ về hợp đồng và thay đổi

Khi xem xét một dịch vụ hoặc module, hãy thực hiện các bước:

1. **Xác định năng lực và owner:** mô tả trách nhiệm nghiệp vụ, dữ liệu và quyết định mà thành phần sở hữu.
2. **Liệt kê consumer:** tìm các thành phần gọi API, đọc event, truy vấn database hoặc phụ thuộc vào chi tiết nội bộ.
3. **Kiểm tra hợp đồng:** xác định request, response, event, lỗi, version, thời gian và quyền truy cập.
4. **Tìm coupling ẩn:** shared database writes, shared mutable model, SDK leakage, startup order và giả định vận hành.
5. **Phân loại thay đổi:** xác định thay đổi nào nội bộ, tương thích hay phá vỡ.
6. **Thiết lập kiểm thử:** unit test owner, consumer-driven contract test, integration test và compatibility checks.
7. **Thiết kế chuyển đổi:** thêm trường hoặc endpoint mới, hỗ trợ song song, deprecate có thời hạn và theo dõi consumer.
8. **Đánh giá vận hành:** timeout, retry, idempotency, readiness, observability, SLO và khả năng phục hồi.
9. **Quyết định ranh giới runtime:** chỉ tách tiến trình khi có nhu cầu triển khai, bảo mật, mở rộng hoặc cô lập lỗi rõ.
10. **Đo kết quả:** theo dõi số lần phải triển khai đồng thời, số consumer bị ảnh hưởng và thời gian cần để phát hành thay đổi tương thích.

Một ranh giới tốt làm cho thay đổi nội bộ có phạm vi ảnh hưởng dự đoán được. Nếu mỗi lần đổi một trường đều cần họp và phát hành nhiều dịch vụ cùng lúc, hãy xem lại hợp đồng và quyền sở hữu trước khi tách thêm process.

## 15. Ví dụ tổng hợp: từ shared database đến hợp đồng độc lập

Giả sử Order Service và Inventory Service ban đầu cùng cập nhật bảng tồn kho.

**Trạng thái ban đầu:**

~~~text
Order Service ------+
                    +---- inventory table
Inventory Service --+
~~~

Order giảm số lượng trực tiếp. Inventory cũng có job điều chỉnh tồn kho. Hai luồng có thể ghi đè nhau hoặc bỏ qua bất biến.

**Bước 1: xác định owner.**

Inventory trở thành owner của số lượng, reservation và quy tắc phân bổ. Order sở hữu trạng thái đơn.

**Bước 2: công bố write contract.**

Order gửi ReserveItemsCommand đến Inventory. Inventory kiểm tra và trả kết quả có reservationId hoặc reason từ chối.

**Bước 3: chuyển đường ghi.**

Order ngừng cập nhật bảng inventory trực tiếp. Các consumer khác cũng chuyển sang hợp đồng của Inventory. Có thể dùng adapter hoặc chuyển tiếp tạm thời trong giai đoạn migration.

**Bước 4: kiểm thử hợp đồng.**

Contract tests xác nhận request hợp lệ, kết quả, idempotency, expiry và lỗi. Inventory có thể thay schema mà test consumer vẫn pass nếu hợp đồng không đổi.

**Bước 5: đánh giá tách process.**

Nếu Inventory cần scale riêng, có yêu cầu cô lập hoặc nhóm vận hành riêng, có thể tách thành service. Nếu chưa có nhu cầu runtime, vẫn có thể giữ module trong cùng process và hưởng lợi từ ownership rõ ràng.

Kết quả quan trọng là Order không còn phụ thuộc vào cách Inventory lưu dữ liệu. Việc tách process có thể đến sau và không phải điều kiện duy nhất để đạt tự chủ về thay đổi.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Đếm service để đánh giá coupling | Nhiều process nhưng vẫn phụ thuộc schema và lịch triển khai | Đánh giá hợp đồng, ownership và thay đổi |
| Chia service nhưng dùng chung bảng ghi | Schema và bất biến thay đổi lan rộng | Đặt write authority tại owner |
| Công bố entity nội bộ làm API | Consumer bị khóa vào ORM/schema | Dùng DTO và contract có ngữ nghĩa |
| Chỉ kiểm tra schema, bỏ qua hành vi | Cùng JSON nhưng ý nghĩa thay đổi | Contract test hành vi và semantics |
| Thay API ngay lập tức | Consumer cũ hỏng khi provider deploy | Expand–migrate–contract và deprecation |
| Coi event là thông điệp bất biến nhưng không quản lý version | Consumer diễn giải sai khi schema hoặc semantics đổi | Schema version, compatibility và idempotency |
| Tách process trước khi rõ owner | Ranh giới mạng không giải quyết trách nhiệm mơ hồ | Xác định capability, data owner và contract trước |
| Không thiết kế lỗi mạng và retry | Một dịch vụ chậm kéo nhiều dịch vụ khác sụp | Timeout, retry có giới hạn, circuit breaker khi phù hợp |
| Gọi triển khai độc lập là tự chủ hoàn toàn | Bỏ qua dữ liệu, bảo mật và vận hành | Đánh giá nhiều chiều tự chủ |
| Không theo dõi consumer đang dùng hợp đồng | Không biết khi nào có thể loại bỏ phiên bản cũ | Telemetry, catalog và quy trình deprecation |

## 17. Checklist review

Trước khi tuyên bố một module hoặc service có thể thay đổi độc lập, hãy hỏi:

- [ ] Năng lực và owner của thành phần đã rõ chưa?
- [ ] Consumer chỉ phụ thuộc vào hợp đồng công khai hay còn đọc chi tiết nội bộ?
- [ ] Có module khác ghi trực tiếp vào dữ liệu nguồn không?
- [ ] API và event có ngữ nghĩa, lỗi, version và thời gian rõ không?
- [ ] Thay đổi tương thích và phá vỡ có được phân loại không?
- [ ] Có contract tests đại diện cho các consumer thực tế không?
- [ ] Provider có thể deploy mà consumer cũ vẫn hoạt động không?
- [ ] Có quy trình deprecation và migration cho thay đổi phá vỡ không?
- [ ] Timeout, retry, idempotency và kết quả chưa xác định được xử lý chưa?
- [ ] Có khả năng quan sát, phục hồi và quản lý SLO riêng không?
- [ ] Việc tách process có lợi ích runtime cụ thể hay chỉ tăng độ phức tạp?
- [ ] Có thể thay implementation mà không cần sửa consumer nếu hợp đồng giữ nguyên không?

## Kết luận

Tách tiến trình tạo ranh giới runtime, bộ nhớ và triển khai; nó không tự tạo ra quyền tự chủ về hợp đồng hoặc thay đổi. Một thành phần chỉ có thể thay đổi độc lập khi consumer dựa vào hợp đồng công khai có ngữ nghĩa ổn định, dữ liệu có owner và write authority rõ, thay đổi được quản lý tương thích, và các cam kết được kiểm thử. Modular monolith vẫn có thể đạt ranh giới hợp đồng tốt; microservices vẫn có thể coupling mạnh nếu chia sẻ schema, rò rỉ kiểu nội bộ hoặc phải deploy đồng thời. Hãy đánh giá độc lập về mã nguồn, hợp đồng, dữ liệu, triển khai và vận hành; chỉ tách process khi lợi ích cô lập, mở rộng hoặc phát hành riêng xứng đáng với chi phí phân tán.
