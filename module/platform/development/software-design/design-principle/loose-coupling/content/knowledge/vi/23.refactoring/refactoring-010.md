# Phá chu trình bằng thay đổi trách nhiệm hoặc điểm phối hợp

Một dependency cycle xuất hiện khi các thành phần phụ thuộc lẫn nhau theo một vòng khép kín. Module Order gọi Customer để kiểm tra hạn mức; Customer lại gọi Order để lấy các đơn đang mở. Ở mức package, hai module import lẫn nhau. Ở mức runtime, hai service có thể gọi qua lại. Ở mức dữ liệu, mỗi bên có thể đọc hoặc ghi bảng của bên kia. Dù vòng nằm ở dạng nào, một thay đổi nhỏ cũng có thể buộc nhiều thành phần hiểu và thay đổi cùng nhau.

**Phá chu trình bằng thay đổi trách nhiệm hoặc điểm phối hợp** là quá trình xác định vì sao vòng phụ thuộc tồn tại, sau đó đặt lại quyền sở hữu hoặc đưa việc điều phối về một điểm có trách nhiệm rõ ràng. Có thể chuyển một quyết định về đúng domain owner, định nghĩa port ở phía consumer, tách một capability ổn định, hoặc dùng một application orchestrator/mediator khi một use case thực sự cần phối hợp nhiều thành phần.

Không nên phá vòng chỉ bằng cách thêm một interface hoặc chuyển import sang package trung gian. Nếu hai thành phần vẫn phải biết chi tiết nội bộ của nhau, vòng coupling chỉ bị che đi. Một refactor có ích phải làm rõ ai sở hữu quyết định, ai cung cấp năng lực, ai điều phối luồng và hợp đồng nào được phép đi qua ranh giới.

## 1. Chu trình phụ thuộc gây ra vấn đề gì?

Một đồ thị phụ thuộc tốt thường có hướng dễ hiểu: consumer phụ thuộc vào contract của provider, còn provider không cần biết consumer cụ thể. Khi A phụ thuộc B và B lại phụ thuộc A, hai thành phần không còn thay đổi độc lập.

~~~text
+---------+       +----------+
|  Order  |------>| Customer |
|         |<------|          |
+---------+       +----------+
      A                B
       \______________/
          dependency cycle
~~~

Các hậu quả thường gặp:

- **Thay đổi lan truyền:** sửa một API hoặc model có thể buộc module còn lại sửa theo.
- **Khó khởi tạo và kiểm thử:** tạo A cần B, tạo B lại cần A; test phải dựng cả hai hoặc dùng mock phức tạp.
- **Build và package khó kiểm soát:** module không thể được build, đóng gói hoặc phát hành độc lập.
- **Ownership mơ hồ:** không rõ ai quyết định semantics của một dữ liệu hoặc hành vi.
- **Lỗi khó định vị:** một lời gọi qua lại tạo trace dài hoặc vòng lặp runtime.
- **Tái sử dụng khó:** không thể dùng một module riêng vì nó kéo theo toàn bộ vòng.
- **Thay đổi tổ chức bị khóa:** hai nhóm phải phối hợp ngay cả khi chỉ một bên muốn đổi implementation.

Không phải mọi vòng đều có mức nguy hiểm như nhau. Một vòng import chỉ tồn tại trong test helper có thể ít rủi ro hơn một vòng runtime giữa hai service quan trọng. Cần xác định dạng vòng, phạm vi và hậu quả trước khi chọn cách phá.

## 2. Phân biệt các loại chu trình

Một chu trình có thể xuất hiện ở nhiều lớp và cần cách xử lý tương ứng.

| Loại chu trình | Ví dụ | Tác động chính | Hướng điều tra |
|---|---|---|---|
| Source/package | Order imports Customer; Customer imports Order | Build, test, package và thay đổi mã nguồn | Dependency graph, import rules |
| Runtime call | Order gọi Customer, Customer gọi ngược Order trong cùng request | Latency, recursion, lỗi dây chuyền | Trace, call graph, timeout |
| Data ownership | Order ghi bảng Customer; Customer ghi bảng Order | Bất biến và migration bị chia sẻ | Write paths, schema access, owner |
| Domain responsibility | Cả hai module cùng quyết định trạng thái tín dụng | Quy tắc nghiệp vụ trùng hoặc mâu thuẫn | Domain model, decision ownership |
| Event/workflow | Order phát event, Customer phát event kích hoạt lại Order không có guard | Vòng xử lý message | Event flow, idempotency, correlation |
| Build/release | Hai package chỉ build được khi cùng version | Triển khai và version bị khóa | Build graph, release history |
| Organizational | Hai nhóm phải cùng duyệt mọi thay đổi | Thời gian chờ và coordination cost | Ownership, change records |

Đồ thị import chỉ cho thấy dependency tĩnh. Nó không phát hiện đầy đủ runtime cycle, shared database writes hoặc vòng event. Một cuộc điều tra tốt kết hợp static analysis với trace, dữ liệu truy cập và lịch sử thay đổi.

## 3. Tìm nguyên nhân trước khi chọn cách phá vòng

Hãy bắt đầu từ một đường đi cụ thể thay vì nhìn tên package rồi tự suy đoán trách nhiệm.

Với mỗi cạnh A → B, hãy hỏi:

1. A cần dữ liệu, quyết định hay hành động nào từ B?
2. A có thực sự cần B hay chỉ cần một phần nhỏ của capability?
3. B có gọi ngược A vì cần một dữ liệu do A sở hữu, hay vì B đang làm thay một quyết định của A?
4. Dữ liệu nào có một owner rõ ràng?
5. Có thể thay lời gọi trực tiếp bằng một contract, event hoặc read model không?
6. Ai phải thay đổi khi semantics của hành vi đó đổi?

Lập bảng cạnh giúp nhìn rõ lý do:

| Cạnh | Lý do hiện tại | Dữ liệu/hành vi cần | Owner dự kiến |
|---|---|---|---|
| Order → Customer | Kiểm tra hạn mức | Credit availability | Customer/Credit domain |
| Customer → Order | Đếm đơn chưa thanh toán | Open order exposure | Có thể là Order, hoặc một policy được phối hợp |
| Order → Customer | Cập nhật trạng thái hồ sơ | Customer profile update | Customer |
| Customer → Order | Gọi xác nhận đơn | Order confirmation | Order |

Nếu một cạnh chỉ tồn tại để lấy một trường nội bộ, có thể consumer đang phụ thuộc quá sâu. Nếu một module gọi ngược chỉ để hoàn tất use case của module kia, có thể điểm điều phối đang đặt sai.

## 4. Ví dụ: Order và Customer phụ thuộc lẫn nhau

Giả sử ban đầu có hai service:

~~~ts
class OrderService {
  constructor(private readonly customers: CustomerService) {}

  async placeOrder(command: PlaceOrder): Promise<void> {
    const customer = await this.customers.getCustomer(command.customerId);
    await this.customers.ensureCreditAvailable(
      customer.id,
      command.totalMinor
    );

    await this.saveOrder(command);
  }
}

class CustomerService {
  constructor(private readonly orders: OrderService) {}

  async ensureCreditAvailable(
    customerId: string,
    amountMinor: number
  ): Promise<void> {
    const exposure = await this.orders.getUnpaidTotal(customerId);

    if (exposure + amountMinor > await this.getCreditLimit(customerId)) {
      throw new CreditLimitExceededError();
    }
  }
}
~~~

Vòng này có thể được tạo ra vì mỗi service đang biết quá nhiều về service còn lại:
- Order lấy Customer entity thay vì chỉ yêu cầu một quyết định tín dụng.
- Customer gọi OrderService để truy vấn một dữ liệu cần cho quyết định.
- Quy tắc tín dụng và dữ liệu công nợ chưa có ownership rõ.
- Cùng một use case bị chia giữa hai application service.

Không thể chọn giải pháp chỉ dựa trên tên hai module. Cần xác định nghiệp vụ nào sở hữu quyết định hạn mức và nguồn dữ liệu nào có thẩm quyền. Nếu Credit là capability riêng, có thể tách nó thành owner rõ ràng. Nếu quyết định hạn mức là một policy của Customer nhưng cần exposure từ Order, có thể đưa orchestration lên application use case và truyền dữ liệu cần thiết qua contract.

## 5. Cách thứ nhất: chuyển quyết định về đúng domain owner

Một nguyên tắc quan trọng là thành phần sở hữu dữ liệu hoặc quy tắc phải giữ quyền quyết định đối với chúng.

Ví dụ:
- Order sở hữu trạng thái đơn, tổng tiền và trạng thái thanh toán của đơn.
- Customer sở hữu hồ sơ và chính sách hạn mức khách hàng.
- Credit domain có thể sở hữu hạn mức, exposure và quyết định khả dụng tín dụng nếu đây là một capability độc lập trong nghiệp vụ.

Nếu Customer chỉ cần một quyết định canAcceptExposure, hãy công bố capability đó thay vì cho Customer gọi repository hoặc service nội bộ của Order. Nếu Credit domain cần tổng exposure, phải xác định nguồn dữ liệu có thẩm quyền và cách cập nhật exposure; không được để hai module cùng tự tính theo dữ liệu riêng.

Một contract có thể là:

~~~ts
type CreditAssessment = Readonly<{
  customerId: string;
  requestedAmountMinor: number;
  orderExposureMinor: number;
}>;

type CreditDecision =
  | Readonly<{ allowed: true; availableMinor: number }>
  | Readonly<{ allowed: false; reason: "limit-exceeded" | "account-blocked" }>;

interface CreditPolicy {
  assess(input: CreditAssessment): Promise<CreditDecision>;
}
~~~

Application use case có thể lấy dữ liệu cần thiết từ các owner rồi gọi policy. Tuy nhiên, nếu assessment là quyết định được Customer/Credit domain sở hữu, contract phải được đặt tại ranh giới đúng và implementation cần bảo vệ invariant ở owner đó.

Đừng chuyển logic chỉ để làm dependency graph thành một chiều nếu điều đó khiến module mới phải sở hữu dữ liệu mà nó không có quyền quyết định.

## 6. Cách thứ hai: đặt port ở phía consumer bằng Dependency Inversion

Một vòng package thường xuất hiện khi module provider import consumer để gọi ngược một hành vi. Có thể phá vòng bằng cách để consumer định nghĩa port mô tả năng lực nó cần, còn implementation nằm ở phía ngoài và được tiêm vào.

Ví dụ, Order cần biết liệu một khách hàng có thể đặt đơn hay không. Order định nghĩa port của chính mình:

~~~ts
// order/application/CustomerEligibilityPort.ts
export interface CustomerEligibilityPort {
  canPlaceOrder(customerId: string): Promise<boolean>;
}
~~~

Use case Order chỉ phụ thuộc vào port:

~~~ts
// order/application/PlaceOrderHandler.ts
class PlaceOrderHandler {
  constructor(
    private readonly eligibility: CustomerEligibilityPort,
    private readonly orders: OrderRepository
  ) {}

  async execute(command: PlaceOrder): Promise<void> {
    const allowed = await this.eligibility.canPlaceOrder(command.customerId);

    if (!allowed) {
      throw new CustomerNotEligibleError();
    }

    await this.orders.save(Order.create(command));
  }
}
~~~

Adapter ở infrastructure có thể gọi public contract của Customer:

~~~ts
// order/infrastructure/CustomerEligibilityAdapter.ts
class CustomerEligibilityAdapter implements CustomerEligibilityPort {
  constructor(private readonly customers: CustomerQueries) {}

  async canPlaceOrder(customerId: string): Promise<boolean> {
    const customer = await this.customers.getEligibility(customerId);
    return customer.status === "active" && !customer.orderBlocked;
  }
}
~~~

Đồ thị source code trở thành:

~~~text
Order Application ---> CustomerEligibilityPort
                              ^
                              |
Order Infrastructure --------+
       |
       +--------------------> Customer Public Contract
~~~

Customer không cần import Order. Order application phụ thuộc abstraction do chính nó sở hữu; adapter thực hiện chi tiết giao tiếp. Đây là Dependency Inversion, không chỉ là thêm interface ở phía provider.

Nếu Customer cần gọi lại Order để thực hiện hành động khác, phải kiểm tra xem đó là một use case độc lập hay là điều phối bị đặt sai. Port giải quyết một cạnh, nhưng không tự động giải quyết mọi cạnh trong chu trình.

## 7. Cách thứ ba: đưa điều phối về application use case

Khi một nghiệp vụ thực sự cần phối hợp nhiều owner, một application orchestrator có thể điều phối thứ tự gọi mà không để các domain service gọi qua lại.

Ví dụ, đặt đơn cần:
1. Đọc trạng thái đủ điều kiện của khách hàng.
2. Đánh giá tín dụng.
3. Giữ hàng.
4. Tạo đơn.
5. Ghi nhận kết quả.

Application use case sở hữu trình tự:

~~~ts
interface CustomerQueries {
  getEligibility(customerId: string): Promise<CustomerEligibility>;
}

interface CreditAssessmentPort {
  assess(command: CreditAssessment): Promise<CreditDecision>;
}

interface InventoryPort {
  reserve(command: ReserveItems): Promise<ReservationResult>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

class PlaceOrderHandler {
  constructor(
    private readonly customers: CustomerQueries,
    private readonly credit: CreditAssessmentPort,
    private readonly inventory: InventoryPort,
    private readonly orders: OrderRepository
  ) {}

  async execute(command: PlaceOrder): Promise<void> {
    const customer = await this.customers.getEligibility(command.customerId);
    if (!customer.canOrder) {
      throw new CustomerNotEligibleError();
    }

    const decision = await this.credit.assess({
      customerId: command.customerId,
      requestedAmountMinor: command.totalMinor,
      orderExposureMinor: command.currentExposureMinor
    });

    if (!decision.allowed) {
      throw new CreditLimitExceededError(decision.reason);
    }

    const reservation = await this.inventory.reserve(command.items);
    if (!reservation.reserved) {
      throw new InventoryUnavailableError();
    }

    await this.orders.save(Order.create(command, reservation.id));
  }
}
~~~

Ví dụ minh họa điểm điều phối, không phải một transaction phân tán hoàn chỉnh. Trong thực tế, nếu reservation thành công nhưng lưu Order thất bại, cần hành động bù hoặc workflow bền vững. Hợp đồng phải nói rõ trạng thái pending, timeout, idempotency và compensation.

Điểm quan trọng: Customer, Credit và Inventory không cần gọi ngược Order. Chúng cung cấp capability; application handler điều phối use case. Điều phối ở application layer không có nghĩa handler được phép truy cập bảng nội bộ hoặc chứa mọi quy tắc domain.

## 8. Khi nào dùng Mediator hoặc coordinator?

Mediator phù hợp khi nhiều thành phần cần gửi thông điệp hoặc yêu cầu cộng tác mà không cần biết trực tiếp nhau. Coordinator phù hợp khi một use case có trình tự hoặc trạng thái điều phối rõ.

Ví dụ các thành phần UI gửi event đến mediator:

~~~text
Component A ----+
                |
Component B ----+----> Mediator ----> Handler
                |
Component C ----+
~~~

Trong backend, một coordinator có thể quản lý workflow:

~~~text
PlaceOrder Workflow
   |
   +--> Assess Credit
   |
   +--> Reserve Inventory
   |
   +--> Persist Order
   |
   +--> Publish OrderPlaced
~~~

Chọn mediator/coordinator khi:
- Có một use case cần phối hợp nhiều participant.
- Trình tự, điều kiện và xử lý lỗi thuộc về một workflow.
- Các participant không cần biết danh tính hoặc API nội bộ của nhau.
- Có thể kiểm thử coordinator bằng fake ports.
- Trạng thái workflow và owner được xác định rõ.

Tránh dùng mediator như một event bus toàn cục cho mọi lời gọi. Một mediator biết tất cả module và điều phối mọi hành động có thể trở thành god object hoặc service locator, làm dependency khó nhìn thấy hơn.

Một coordinator tốt có phạm vi use case cụ thể, dependency được khai báo tường minh và trạng thái có thể quan sát. Nếu nó chứa quy tắc thuộc domain owner, hãy chuyển quy tắc về owner.

## 9. Cách thứ tư: dùng event để bỏ lời gọi ngược khi không cần phản hồi tức thời

Có những vòng phụ thuộc xuất hiện vì module A thông báo một thay đổi và module B phản ứng, sau đó B lại gọi A để hoàn tất quy trình. Nếu consumer không cần phản hồi đồng bộ, event có thể thay lời gọi trực tiếp.

Ví dụ:
- Order phát OrderPlaced.
- Inventory nhận event để tạo reservation hoặc đồng bộ projection.
- Inventory phát InventoryReserved hoặc ReservationRejected.
- Order workflow nhận kết quả và cập nhật trạng thái.

~~~text
Order
  |
  | OrderPlaced
  v
Event Broker
  |
  v
Inventory
  |
  | InventoryReserved / ReservationRejected
  v
Event Broker
  |
  v
Order Workflow
~~~

Event giúp publisher không cần biết consumer cụ thể. Nhưng nó không xóa trách nhiệm điều phối. Hệ thống vẫn phải quản lý:
- Event schema và version.
- Correlation ID và causation ID.
- Idempotency khi message được giao lặp.
- Ordering hoặc version khi event đến trễ.
- Retry, dead-letter và poison message.
- Trạng thái pending và timeout của workflow.
- Transactional outbox/inbox khi cần độ tin cậy.
- Cơ chế bù khi một bước đã hoàn tất nhưng bước sau thất bại.

Cần tránh event ping-pong: A phát event, B phát event làm A kích hoạt lại cùng hành động, rồi vòng lặp tiếp tục. Event cần biểu đạt sự kiện đã xảy ra, không phải một lời gọi RPC được đổi tên. Hãy xác định owner của mỗi transition và dùng correlation/version để ngăn xử lý lặp.

## 10. Cách thứ năm: tách capability hoặc abstraction ổn định

Một vòng có thể là dấu hiệu hai module đang gánh một capability thứ ba. Ví dụ Order và Customer cùng phụ thuộc vào CreditLimit, Exposure và CreditDecision. Nếu các khái niệm này có vòng đời, dữ liệu và quy tắc riêng, có thể tách thành Credit capability.

~~~text
       Order ----+
                 |
                 v
             Credit
                 ^
                 |
      Customer --+
~~~

Cách này có thể làm đồ thị một chiều, nhưng chỉ có ích khi Credit thực sự có ownership:
- Ai sở hữu hạn mức và exposure?
- Ai cập nhật dữ liệu?
- Ai quyết định credit decision?
- Consumer được query hay command những gì?
- Những invariant nào được bảo vệ trong Credit?
- Khi Credit thay đổi, consumer nào cần biết?

Không nên tạo Common, Shared, Core hoặc Utils package chỉ để chứa interface chung rồi cho mọi module phụ thuộc vào đó. Nếu abstraction không có owner và semantics ổn định, nó trở thành điểm coupling mới.

Tách capability có thể là module nội bộ trước, sau đó mới thành service riêng nếu có nhu cầu runtime. Không cần tách process chỉ để phá vòng compile-time.

## 11. Phá vòng do dữ liệu và ownership

Nếu vòng xuất hiện vì hai module ghi dữ liệu của nhau, chỉ chuyển interface là chưa đủ.

Ví dụ:
- Order cập nhật customer.credit_used.
- Customer cập nhật order.credit_status.
- Cả hai cùng quyết định một phần trạng thái tín dụng.

Cần xác định write authority:
- Credit/Customer owner quản lý hạn mức và số dư exposure nếu đó là capability của họ.
- Order owner quản lý trạng thái đơn.
- Thay đổi ở một bên được yêu cầu qua command/event contract.
- Consumer có thể duy trì read model riêng nhưng không ghi vào nguồn dữ liệu của owner.

Có thể sử dụng read model hoặc projection để tránh query ngược thường xuyên, nhưng phải công bố freshness và consistency semantics. Nếu dữ liệu phải tuyệt đối mới trước khi chấp nhận quyết định, một projection eventual consistency có thể không đủ; cần query có thẩm quyền hoặc transaction/locking trong owner phù hợp.

Một ranh giới dữ liệu tốt làm rõ ai có quyền ghi, ai chỉ đọc, và cách consumer biết dữ liệu đã cập nhật đến phiên bản nào.

## 12. Phân biệt vòng phụ thuộc thật với vòng điều phối hợp lệ

Một workflow có thể có bước phản hồi về thành phần ban đầu mà không tạo dependency cycle ở source code. Ví dụ Order phát event và sau đó nhận kết quả từ Inventory. Đây là một vòng đời nghiệp vụ, nhưng các module có thể vẫn phụ thuộc vào contract một chiều.

Cần phân biệt:

- **Dependency cycle:** A cần B và B cần A để compile hoặc gọi trực tiếp.
- **Workflow loop:** một quy trình có nhiều bước và kết quả quay về điểm khởi tạo.
- **Feedback loop:** output của một thành phần được dùng làm input cho lần xử lý tiếp theo.
- **Retry loop:** một thao tác được thử lại theo chính sách.
- **Event cycle:** các event kích hoạt lẫn nhau không có điều kiện dừng.

Workflow loop có thể hợp lệ nếu có trạng thái, điều kiện hoàn tất và owner. Dependency cycle thường là vấn đề cấu trúc nếu khiến các module không thể thay đổi độc lập. Event cycle hoặc retry loop có thể gây tải và side effect nếu thiếu idempotency hoặc guard.

Đừng phá một workflow nghiệp vụ chỉ vì sơ đồ có mũi tên quay lại. Hãy phá dependency trực tiếp và bảo vệ workflow bằng contract, state machine và kiểm thử.

## 13. Quy trình refactor an toàn theo từng bước

Một lần phá chu trình có thể ảnh hưởng nhiều consumer. Thực hiện theo trình tự để giảm rủi ro:

1. **Chụp hiện trạng:** lưu dependency graph, đường runtime, data access và test hiện có.
2. **Chọn một cycle cụ thể:** ghi rõ các node, cạnh và lý do mỗi cạnh tồn tại.
3. **Xác định owner:** quyết định ai sở hữu dữ liệu, invariant và hành vi.
4. **Chọn chiến lược:** chuyển trách nhiệm, port ở consumer, coordinator, event hoặc capability riêng.
5. **Thiết kế contract:** chỉ đưa dữ liệu và thao tác cần thiết vào public API.
6. **Viết test bảo vệ:** test hành vi, contract, ownership và quy tắc dependency.
7. **Thêm đường mới song song:** adapter/facade có thể chuyển tiếp sang implementation cũ trong giai đoạn migration.
8. **Chuyển consumer từng bước:** theo dõi call path và dữ liệu thực tế.
9. **Loại đường cũ:** xóa import, repository access hoặc lời gọi ngược đã không còn cần.
10. **Bật architecture rule:** chặn việc tạo lại cycle.
11. **Đo sau refactor:** kiểm tra số cycle, module bị chạm, test scope và thời gian thay đổi.
12. **Theo dõi vận hành:** xác nhận latency, error rate, workflow state và data consistency không xấu đi.

Nếu không thể chuyển đổi đồng loạt, có thể dùng strangler approach: giữ một façade tương thích, chuyển từng consumer sang contract mới và chỉ loại đường cũ sau khi xác nhận không còn traffic.

## 14. Kiểm thử sau khi phá chu trình

Không chỉ kiểm tra dependency graph đã hết vòng. Cần chứng minh semantics vẫn đúng và mỗi thành phần có thể được kiểm thử độc lập.

| Loại test | Điều cần xác nhận |
|---|---|
| Unit test domain owner | Invariant và quyết định thuộc owner vẫn đúng |
| Application test | Coordinator gọi các port theo đúng điều kiện và thứ tự |
| Contract test | Consumer và provider hiểu cùng request, result và error |
| Architecture test | Không có import ngược hoặc cycle bị cấm |
| Integration test | Adapter, persistence và message flow hoạt động đúng |
| Failure-path test | Timeout, partial failure, retry và compensation đúng |
| Regression test | Các use case cũ vẫn giữ behavior đã cam kết |
| Observability check | Correlation ID, trace và ownership đủ để chẩn đoán |

Ví dụ architecture test:

~~~ts
it("does not allow Customer to import Order internals", async () => {
  const dependencies = await analyzeDependencies("src/modules/customer");

  expect(
    dependencies.filter(path =>
      path.startsWith("src/modules/order/internal/")
    )
  ).toEqual([]);
});
~~~

Đây là pseudo-code; analyzeDependencies đại diện cho helper hoặc công cụ phân tích dependency của dự án. Nên có fixture vi phạm để xác nhận rule bắt được import ngược và fixture hợp lệ để bảo đảm public contract vẫn được phép dùng.

Application test của coordinator nên kiểm tra kết quả quan sát được, không khóa chặt vào số lần gọi helper nội bộ. Nếu thứ tự là điều kiện nghiệp vụ, assert thứ tự qua fake ports hoặc trạng thái workflow.

## 15. Các cách phá vòng và trade-off

| Cách làm | Phù hợp khi | Rủi ro cần kiểm soát |
|---|---|---|
| Chuyển trách nhiệm về domain owner | Một module đang quyết định hoặc ghi dữ liệu không thuộc nó | Owner mới có thể bị phình nếu phạm vi quá rộng |
| Port ở phía consumer (DIP) | Consumer cần một capability nhưng source import đang đi ngược | Port có thể bị thiết kế quá rộng hoặc sao chép API provider |
| Application orchestrator | Một use case cần phối hợp nhiều owner | God handler và logic domain bị kéo lên application |
| Mediator | Nhiều participant cần cộng tác mà không biết nhau | Service locator/event bus toàn cục, luồng khó truy vết |
| Event-driven | Không cần phản hồi đồng bộ và chấp nhận eventual consistency | Duplicate, ordering, retry và workflow state |
| Tách capability | Có domain concept, data và invariant độc lập | Tạo module trung gian không có ownership |
| Read model/projection | Consumer cần dữ liệu đọc tổng hợp | Staleness và đồng bộ dữ liệu |
| Callback/strategy | Chỉ cần đảo một hành vi nhỏ tại điểm biến đổi | Callback có thể che giấu dependency hoặc vòng gọi runtime |

Chọn cách đơn giản nhất bảo vệ được ownership và contract. Một port nhỏ có thể đủ cho một cạnh. Một workflow coordinator có thể cần thiết cho use case nhiều bước. Event không phải mặc định tốt hơn lời gọi trực tiếp; hãy chọn theo yêu cầu đồng bộ và consistency.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ thêm interface để hết import cycle | Runtime và ownership cycle vẫn còn | Kiểm tra cả call graph, data và semantics |
| Đưa mọi interface vào Shared/Core | Tạo điểm coupling mới không có owner | Đặt port theo consumer hoặc capability owner |
| Tạo mediator toàn cục | Luồng điều khiển ẩn và khó trace | Coordinator theo use case với dependency tường minh |
| Chuyển toàn bộ logic sang orchestrator | Application layer trở thành god object | Giữ invariant tại domain owner |
| Dùng event cho thao tác cần kết quả ngay | Consumer không biết trạng thái quyết định | Dùng command/query đồng bộ khi phù hợp |
| Dùng shared database để tránh API | Ownership và migration vẫn bị chia sẻ | Chuyển write authority về owner |
| Phá workflow loop hợp lệ | Mất quy trình nghiệp vụ cần feedback | Phân biệt workflow với dependency cycle |
| Không xử lý partial failure | Một bước thành công, bước khác thất bại để lại trạng thái dở | Workflow state, compensation và idempotency |
| Không xóa đường cũ sau migration | Hai cách cộng tác tồn tại lâu dài | Theo dõi traffic và xóa compatibility path |
| Không có architecture test | Cycle có thể quay lại trong pull request sau | Thêm rule CI cho dependency direction |

## 17. Ví dụ lựa chọn chiến lược

Giả sử Customer gọi Order chỉ để lấy tổng số đơn chưa thanh toán, còn Order gọi Customer để xác minh trạng thái khách hàng.

Trước hết hãy hỏi dữ liệu nào có owner:
- Order sở hữu từng đơn và trạng thái thanh toán.
- Customer sở hữu trạng thái tài khoản.
- Credit policy có thể cần một tổng exposure được cập nhật từ các thay đổi Order.

Nếu Customer chỉ cần hiển thị lịch sử đơn, có thể dùng Order query contract hoặc projection; Customer không cần import OrderRepository. Nếu quyết định tín dụng cần tổng exposure mới nhất, cần một contract có thẩm quyền hoặc một Credit owner quản lý exposure. Nếu use case đặt đơn cần phối hợp kiểm tra Customer, Credit và Inventory, application coordinator có thể điều phối.

Ba giải pháp không tương đương:
- Query contract giải quyết nhu cầu đọc.
- Credit capability giải quyết ownership của quyết định tín dụng.
- Coordinator giải quyết trình tự use case.

Có thể cần kết hợp chúng, nhưng phải giữ rõ mỗi abstraction giải quyết vấn đề nào. Không tạo một CustomerOrderManager mới chỉ để chứa mọi thao tác qua lại nếu nó không có capability hoặc ownership thực sự.

## 18. Đo hiệu quả sau refactor

Sau khi phá vòng, so sánh với baseline trước đó:

- Số dependency cycles ở source graph.
- Số lời gọi runtime qua lại trong một request.
- Số module truy cập dữ liệu ngoài owner.
- Số module/consumer phải thay đổi cho một thay đổi tương đương.
- Số test cần chạy và thời gian feedback.
- Số dependency phải mock để test một module.
- Thời gian khởi tạo và độ phức tạp composition root.
- Thời gian chẩn đoán lỗi và số nhóm cần phối hợp.
- Latency, error rate và tính nhất quán dữ liệu.
- Số lần phải deploy đồng thời.

Không nên chỉ đo số cycle về 0. Một refactor có thể xóa import cycle nhưng tạo một orchestrator rất lớn, khiến thay đổi vẫn phải đi qua một điểm trung tâm. Cần kiểm tra change amplification và ownership sau khi refactor.

Ví dụ kết quả tốt:
- Customer không còn import Order internals.
- Order application chỉ phụ thuộc CustomerEligibilityPort.
- Adapter ánh xạ Customer public contract.
- Credit policy có owner và contract riêng.
- Use case test không cần khởi tạo cả hai service.
- Thay đổi schema nội bộ của Customer không buộc Order sửa.
- Workflow vẫn xử lý timeout và partial failure đúng.

## 19. Checklist review

Trước khi chấp nhận một refactor phá chu trình, hãy hỏi:

- [ ] Đã xác định đúng loại cycle: source, runtime, data, domain, event hay release?
- [ ] Mỗi cạnh trong cycle có lý do và dữ liệu/hành vi cần thiết rõ chưa?
- [ ] Owner của dữ liệu, invariant và quyết định đã được xác định chưa?
- [ ] Có thể chuyển trách nhiệm về đúng owner thay vì thêm một lớp trung gian không?
- [ ] Port có nằm ở phía consumer khi áp dụng Dependency Inversion không?
- [ ] Coordinator chỉ điều phối use case và không chiếm logic domain của owner chứ?
- [ ] Event có thực sự phù hợp với yêu cầu bất đồng bộ và consistency không?
- [ ] Public contract có tránh lộ internal entity, repository và SDK type không?
- [ ] Shared database write path đã được loại bỏ hoặc kiểm soát chưa?
- [ ] Timeout, retry, idempotency và compensation có được xác định không?
- [ ] Unit, contract, architecture và integration tests bảo vệ hành vi mới chưa?
- [ ] Đường cũ đã được loại bỏ sau khi consumer chuyển đổi chưa?
- [ ] CI có rule ngăn dependency cycle quay lại không?
- [ ] Đã đo change amplification, test scope, diagnosis time và runtime guardrails chưa?

## Kết luận

Phá chu trình phụ thuộc hiệu quả bắt đầu bằng việc tìm lý do từng cạnh tồn tại và xác định ai sở hữu dữ liệu, invariant và quyết định. Chuyển trách nhiệm về domain owner khi hành vi đang nằm sai chỗ; đặt port ở phía consumer khi cần đảo chiều source dependency; dùng application coordinator khi một use case thực sự phải phối hợp nhiều owner; và dùng event khi nghiệp vụ chấp nhận bất đồng bộ. Một interface hoặc mediator không tự làm coupling biến mất nếu semantics và ownership vẫn vòng quanh. Refactor cần được bảo vệ bằng contract tests, architecture rules và kiểm thử failure path, sau đó đo lại phạm vi thay đổi, kiểm thử và chẩn đoán. Kết quả mong muốn là mỗi thành phần có thể thay đổi trong trách nhiệm của mình, còn việc phối hợp đi qua một hợp đồng có owner và ngữ nghĩa rõ ràng.
