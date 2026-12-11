# Đo phụ thuộc đi vào và đi ra theo cấp phân tích

Muốn đánh giá một thiết kế có liên kết lỏng hay không, cần quan sát thành phần đang phụ thuộc vào ai và những thành phần nào phụ thuộc vào nó. Hai hướng này thường được đo bằng **phụ thuộc đi vào** (afferent coupling, Ca) và **phụ thuộc đi ra** (efferent coupling, Ce). Ở mức đơn giản, Ca cho biết có bao nhiêu thành phần khác cần biết đến một thành phần; Ce cho biết thành phần đó cần biết đến bao nhiêu thành phần khác để thực hiện trách nhiệm của mình.

Một lớp có nhiều phụ thuộc đi ra có thể đang điều phối quá nhiều collaborator. Một package có nhiều phụ thuộc đi vào có thể là nền tảng quan trọng mà nhiều module dựa vào, nên thay đổi ở đó cần được kiểm soát kỹ. Tuy nhiên, số lượng phụ thuộc không tự chứng minh thiết kế tốt hay xấu. Cần đo ở đúng cấp phân tích, xác định chính xác cạnh phụ thuộc nào được tính và đọc kết quả cùng với trách nhiệm, mức ổn định và hướng phụ thuộc.

Bài học này trình bày cách đo Ca và Ce ở cấp lớp, module và package/component; cách tính các chỉ số dẫn xuất; cách nhận diện chu trình và vùng có tác động thay đổi lớn; cùng cách dùng metrics để định hướng refactor mà không biến con số thành mục tiêu hình thức.

## 1. Hiểu phụ thuộc đi vào và đi ra

### 1.1. Phụ thuộc đi ra (Ce)

Ce là số thành phần khác biệt mà một thành phần đang phụ thuộc trực tiếp vào. Nó cho biết thành phần phải biết đến bao nhiêu collaborator hoặc abstraction bên ngoài phạm vi đang đo.

Ví dụ, OrderCheckout gọi trực tiếp:

- OrderRepository để lưu đơn.
- InventoryReservation để giữ hàng.
- PaymentAuthorization để ủy quyền thanh toán.
- Clock để lấy thời gian hiện tại.

Nếu đang đo OrderCheckout ở cấp lớp và tính các dependency trực tiếp, Ce bằng 4. Nếu Clock được cung cấp qua một abstraction nội bộ thì nó vẫn là một dependency; việc dùng interface không làm cạnh phụ thuộc biến mất.

Ce cao có thể báo hiệu một lớp có nhiều trách nhiệm hoặc phải điều phối nhiều khả năng. Nhưng một orchestrator thực sự có thể cần nhiều collaborator độc lập. Cần kiểm tra các phụ thuộc có cùng phục vụ một use case gắn kết hay đang kéo các lý do thay đổi không liên quan vào cùng một thành phần.

### 1.2. Phụ thuộc đi vào (Ca)

Ca là số thành phần khác phụ thuộc trực tiếp vào thành phần đang đo. Nó cho biết có bao nhiêu consumer bị ảnh hưởng tiềm tàng nếu thành phần đó thay đổi hợp đồng hoặc hành vi.

Ví dụ, một package OrderContracts được sử dụng bởi:

- Checkout module.
- Fulfillment module.
- Customer Support module.
- Reporting module.

Ở cấp package, Ca của OrderContracts bằng 4 nếu bốn package đó có cạnh phụ thuộc trực tiếp tới nó.

Ca cao có thể cho thấy một thành phần có vai trò dùng chung và phạm vi ảnh hưởng lớn. Một thay đổi breaking ở đó có thể buộc nhiều consumer điều chỉnh. Vì vậy, thành phần có Ca cao thường cần hợp đồng ổn định, quản lý phiên bản và kiểm thử tương thích tốt.

### 1.3. Hướng cạnh phải được quy ước nhất quán

Trong bài học này, mũi tên được vẽ từ consumer đến dependency:

~~~mermaid
flowchart LR
    CHECKOUT[Checkout] --> CONTRACTS[Order Contracts]
    FULFILLMENT[Fulfillment] --> CONTRACTS
    SUPPORT[Customer Support] --> CONTRACTS
    REPORTING[Reporting] --> CONTRACTS
    CHECKOUT --> INVENTORY[Inventory Port]
    CHECKOUT --> PAYMENT[Payment Port]
~~~

Với cách vẽ này:

- Ca của Order Contracts là số thành phần có mũi tên đi vào nó.
- Ce của Checkout là số thành phần mà Checkout có mũi tên đi ra.
- Một cạnh biểu diễn quan hệ phụ thuộc trực tiếp, không phải số lần gọi phương thức trong runtime.

Một số công cụ hiển thị đồ thị theo hướng ngược lại. Khi đọc báo cáo, hãy xác nhận quy ước trước khi diễn giải Ca và Ce.

### 1.4. Ca/Ce không phải số lần gọi

Nếu Checkout gọi PaymentAuthorization 100 lần trong một request, đó vẫn là một dependency trực tiếp khi đếm theo thành phần khác biệt. Nếu mười lớp khác nhau cùng phụ thuộc vào PaymentAuthorization, Ca của abstraction đó có thể là 10.

Cần phân biệt:

- **Số dependency khác biệt:** số thành phần trực tiếp được kết nối.
- **Fan-in/fan-out theo reference:** số kiểu hoặc module tham chiếu đến một thành phần.
- **Tần suất gọi runtime:** số lần lời gọi xảy ra trong một khoảng thời gian.
- **Mức độ quan trọng của dependency:** hậu quả khi dependency không sẵn sàng hoặc thay đổi.

Ca/Ce thường đo cấu trúc phụ thuộc tĩnh. Chúng không thay thế profiling, tracing hoặc đo tần suất giao tiếp runtime.

## 2. Xác định cấp phân tích trước khi đếm

Cùng một codebase có thể được đo ở nhiều cấp. Một con số Ca hoặc Ce chỉ có ý nghĩa khi biết đơn vị được đếm là gì.

### 2.1. Cấp lớp (class level)

Ở cấp lớp, đơn vị phân tích là một class, interface hoặc type được xác định theo quy ước của dự án.

Ví dụ:

~~~ts
class PlaceOrder {
  constructor(
    private readonly inventory: InventoryReservation,
    private readonly payment: PaymentAuthorization,
    private readonly orders: OrderRepository,
  ) {}

  async execute(input: PlaceOrderInput): Promise<Order> {
    const reservation = await this.inventory.reserve(input);
    const authorization = await this.payment.authorize(input);

    const order = createConfirmedOrder(
      input,
      reservation,
      authorization,
    );

    await this.orders.save(order);
    return order;
  }
}
~~~

Nếu chỉ đếm các kiểu mà PlaceOrder tham chiếu trực tiếp, Ce của nó gồm InventoryReservation, PaymentAuthorization, OrderRepository và các kiểu đầu vào/đầu ra nếu quy ước tính cả type reference. Một báo cáo khác có thể chỉ tính collaborator được gọi, không tính DTO hoặc primitive type.

Vì vậy, khi đo ở cấp lớp, hãy ghi rõ có tính:

- Constructor parameters.
- Field types.
- Method parameters và return types.
- Kế thừa và interface implementation.
- Import chỉ dùng ở compile time.
- Static/global dependency.
- Các lời gọi tới class khác.

Để so sánh giữa các module, phải dùng cùng một quy ước.

### 2.2. Cấp module (module level)

Ở cấp module, gom các lớp thuộc cùng một ranh giới chức năng. Một module có thể là thư mục theo feature, package nội bộ hoặc bounded context tùy cấu trúc repository.

Ví dụ:

~~~text
checkout/
  PlaceOrder
  CheckoutValidator
  OrderPricing
  CheckoutController

inventory/
  InventoryReservation
  StockRepository

payments/
  PaymentAuthorization
  PaymentAdapter
~~~

Nếu Checkout có bốn lớp nội bộ và chúng gọi lẫn nhau, các cạnh bên trong Checkout không được tính là phụ thuộc đi ra khỏi module khi đo coupling giữa các module. Module Checkout phụ thuộc ra ngoài vào Inventory và Payments; nếu chỉ đếm module-level dependency, Ce của Checkout là 2.

Cách gom này cho thấy coupling ở ranh giới module. Nó tránh để số lượng class nội bộ làm tăng giả tạo mức phụ thuộc bên ngoài của module.

### 2.3. Cấp package hoặc component

Ở cấp package/component, đơn vị phân tích thường là package có thể build, version hoặc triển khai tương đối độc lập.

Ví dụ:

~~~text
application
  -> domain-contracts
  -> persistence-adapter
  -> payment-adapter

persistence-adapter
  -> domain-contracts
  -> database-driver

payment-adapter
  -> domain-contracts
  -> vendor-payment-sdk
~~~

Nếu application phụ thuộc domain-contracts, persistence-adapter và payment-adapter, Ce của application là 3 theo đồ thị package. Ca của domain-contracts là 3 nếu ba package khác có cạnh phụ thuộc trực tiếp tới nó.

Ở cấp component, một component có thể là service triển khai độc lập. Khi đó, cạnh có thể biểu diễn lời gọi API, message contract hoặc sự phụ thuộc triển khai/runtime. Phải tách các loại cạnh này vì import package và gọi service qua mạng không có cùng ngữ nghĩa.

### 2.4. Không cộng số liệu ở các cấp khác nhau

Không cộng Ca của class với Ce của package rồi so sánh thành một chỉ số duy nhất. Đơn vị và phạm vi khác nhau.

Có thể tạo bảng theo cấp:

| Cấp | Đơn vị đếm | Câu hỏi chính |
|---|---|---|
| Class | Class/type | Lớp này biết bao nhiêu collaborator và có bao nhiêu client? |
| Module | Feature/module nội bộ | Module này phụ thuộc vào bao nhiêu module khác? |
| Package | Package buildable | Thay package này có thể ảnh hưởng bao nhiêu package? |
| Component/service | Service hoặc component triển khai | Bao nhiêu consumer phụ thuộc vào capability/API này? |

Khi so sánh theo thời gian, hãy giữ nguyên định nghĩa cấp phân tích và cách xác định cạnh.

## 3. Quy tắc đếm dependency nhất quán

### 3.1. Đếm dependency trực tiếp

Nếu module A import B, còn B import C, thì A có dependency trực tiếp đến B. C là dependency bắc cầu của A qua B, trừ khi A cũng tham chiếu C trực tiếp.

~~~mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
~~~

Ở cấp module, Ce của A bằng 1 trong đồ thị này. Không tính C vào Ce trực tiếp của A chỉ vì C xuất hiện trong cây dependency bắc cầu.

Có thể đo thêm transitive reachability để hiểu phạm vi ảnh hưởng sâu, nhưng phải đặt tên riêng. Không trộn trực tiếp và bắc cầu trong cùng một số Ca/Ce.

### 3.2. Đếm thành phần khác biệt, không đếm reference lặp

Nếu một lớp dùng ba method từ cùng một repository, nó vẫn có một dependency đến repository đó. Nếu một module import cùng package ở mười file, module-level Ce vẫn tính package đó một lần.

Đây là cách đếm theo tập dependency khác biệt:

\[
Ce(X) = |\{Y \mid X \rightarrow Y\}|
\]

\[
Ca(X) = |\{Y \mid Y \rightarrow X\}|
\]

Trong đó X và Y là các đơn vị ở cùng cấp phân tích và mũi tên biểu diễn phụ thuộc trực tiếp.

### 3.3. Xác định loại cạnh

Không phải mọi quan hệ đều có cùng ý nghĩa. Có thể phân loại:

- Compile-time dependency: import hoặc tham chiếu kiểu.
- Runtime dependency: object được gọi hoặc sử dụng lúc chạy.
- Data dependency: module đọc hoặc ghi dữ liệu của module khác.
- Deployment dependency: component cần một service hoặc package có mặt khi triển khai.
- Build/plugin dependency: công cụ build hoặc plugin cần thiết để tạo artifact.
- Test-only dependency: chỉ xuất hiện trong kiểm thử.

Một báo cáo tổng hợp có thể đếm nhiều loại cạnh, nhưng khi đánh giá coupling nghiệp vụ, cần lọc đúng loại. Ví dụ, test module dùng test framework không nên được coi giống dependency runtime của domain module.

### 3.4. Phân biệt interface và implementation dependency

Nếu Checkout phụ thuộc vào interface PaymentAuthorization, còn adapter Stripe triển khai interface đó, có hai quan hệ cần phân biệt:

- Checkout phụ thuộc vào abstraction để gọi capability.
- Stripe adapter phụ thuộc vào abstraction để thực thi hợp đồng.

Nếu Checkout import trực tiếp Stripe SDK hoặc tạo StripePaymentClient, đó là dependency implementation cụ thể và làm tăng coupling tới vendor.

Dependency Injection có thể thay đổi nơi implementation được lắp ghép, nhưng không tự loại bỏ mọi cạnh. Cần đo cả source-level reference và wiring ở composition root khi chúng liên quan đến câu hỏi đang phân tích.

## 4. Ví dụ tính Ca và Ce ở cấp module

Giả sử có năm module:

- Checkout.
- Orders.
- Inventory.
- Payments.
- Notifications.

Đồ thị phụ thuộc trực tiếp:

~~~mermaid
flowchart TD
    CHECKOUT[Checkout] --> ORDERS[Orders]
    CHECKOUT --> INVENTORY[Inventory]
    CHECKOUT --> PAYMENTS[Payments]
    ORDERS --> NOTIFICATIONS[Notifications]
    INVENTORY --> ORDERS
    PAYMENTS --> ORDERS
~~~

Từ đồ thị, đếm các cạnh đi vào và đi ra:

| Module | Ca | Ce | Diễn giải |
|---|---:|---:|---|
| Checkout | 0 | 3 | Không module nào trong tập phụ thuộc vào Checkout; Checkout dùng ba module |
| Orders | 3 | 1 | Checkout, Inventory và Payments phụ thuộc vào Orders; Orders dùng Notifications |
| Inventory | 1 | 1 | Checkout phụ thuộc vào Inventory; Inventory dùng Orders |
| Payments | 1 | 1 | Checkout phụ thuộc vào Payments; Payments dùng Orders |
| Notifications | 1 | 0 | Orders phụ thuộc vào Notifications; Notifications không có dependency module-level trong tập |

Lưu ý: con số chỉ đúng theo đồ thị minh họa và phạm vi năm module. Nếu có module khác ngoài tập, Ca có thể thay đổi. Cạnh đến thư viện ngoài cũng không được tính vào bảng module nội bộ này.

### 4.1. Đọc Ca cao ở Orders

Orders có Ca bằng 3. Điều đó cho biết ba module khác trực tiếp phụ thuộc vào nó. Nếu thay đổi hợp đồng Order hoặc cách lưu trạng thái, Checkout, Inventory và Payments có thể cần điều chỉnh.

Không có nghĩa phải làm Orders bất biến. Thay vào đó:

- Giữ API và domain contract ổn định.
- Thêm trường theo hướng tương thích khi có thể.
- Dùng versioning hoặc adapter khi có breaking change.
- Có contract test cho consumer.
- Tránh làm lộ cấu trúc persistence ra module khác.

Ca cao khiến thay đổi cần được phối hợp kỹ hơn.

### 4.2. Đọc Ce cao ở Checkout

Checkout có Ce bằng 3. Nó phụ thuộc vào Orders, Inventory và Payments. Đây có thể là mức hợp lý cho một use case điều phối đặt hàng.

Nếu Ce tiếp tục tăng do Checkout tự đọc Customer, gọi Email, ghi Analytics, truy vấn Pricing, thao tác database và điều khiển nhiều SDK, cần xem xét trách nhiệm nào thuộc quy trình chính và trách nhiệm nào có thể được tách thành capability hoặc event consumer.

Không tách chỉ để giảm Ce. Nếu một workflow thực sự phải điều phối ba bước bắt buộc, việc giữ các port đó trong một use case có thể làm luồng nghiệp vụ rõ hơn.

## 5. Các chỉ số dẫn xuất từ Ca và Ce

### 5.1. Instability (I)

Một chỉ số thường dùng ở cấp package là Instability:

\[
I = \frac{Ce}{Ca + Ce}
\]

I nằm trong khoảng từ 0 đến 1 khi tổng Ca + Ce lớn hơn 0.

- I gần 0: package có nhiều phụ thuộc đi vào và ít phụ thuộc đi ra; tương đối ổn định theo cấu trúc phụ thuộc.
- I gần 1: package có nhiều phụ thuộc đi ra và ít consumer phụ thuộc vào nó; tương đối dễ thay đổi hơn về mặt cấu trúc.

Nếu Ca = 0 và Ce = 0, công thức không xác định. Không tự gán I = 0 hoặc I = 1; ghi N/A hoặc chọn quy ước được tài liệu hóa.

Instability không đo số lỗi, tần suất deploy hoặc xác suất thay đổi. Nó mô tả vị trí tương đối trong đồ thị phụ thuộc.

### 5.2. Tính I từ ví dụ

Với module Orders:

- Ca = 3.
- Ce = 1.

\[
I_{Orders} = \frac{1}{3 + 1} = 0.25
\]

Orders có I = 0.25 trong đồ thị minh họa. Nó có nhiều consumer hơn dependency đi ra, nên tương đối ổn định theo cấu trúc.

Với Checkout:

- Ca = 0.
- Ce = 3.

\[
I_{Checkout} = \frac{3}{0 + 3} = 1
\]

Checkout có I = 1. Điều đó không có nghĩa Checkout được thiết kế tệ; nó có thể là module ở rìa ứng dụng, phụ thuộc vào các capability khác và không được module nội bộ nào sử dụng.

### 5.3. Abstractness (A) và Distance from Main Sequence (D)

Ở cấp package, có thể kết hợp Instability với mức trừu tượng:

\[
A = \frac{\text{số type trừu tượng}}{\text{tổng số type}}
\]

\[
D = |A + I - 1|
\]

Trong cách đo phổ biến, abstract type có thể là interface hoặc abstract class; quy tắc phân loại phải được thống nhất với ngôn ngữ và công cụ. D gần 0 biểu thị package nằm gần đường cân bằng giữa mức trừu tượng và độ ổn định theo mô hình này.

Không nên coi D thấp là bằng chứng tự động về chất lượng. Một package domain nhỏ, cụ thể có thể hợp lý; một package abstraction quá mức cũng có thể làm thiết kế khó hiểu. Chỉ số này là góc nhìn bổ sung, không thay thế đánh giá hợp đồng và trách nhiệm.

### 5.4. Không dùng một chỉ số làm điểm chất lượng tổng thể

Ca, Ce, I và D giúp đặt câu hỏi:

- Ai phụ thuộc vào package này?
- Package đang phụ thuộc vào những ai?
- Thay đổi có thể lan tới bao nhiêu consumer?
- Một package ổn định có đang làm lộ abstraction phù hợp không?
- Package ở rìa có đang gom quá nhiều trách nhiệm không?

Chúng không trả lời trực tiếp:

- Hợp đồng có đúng nghiệp vụ không?
- Dependency có thể thay thế an toàn không?
- Module có cohesive không?
- Runtime có chịu được lỗi không?
- Test có bao phủ các ranh giới quan trọng không?

Cần kết hợp với các bằng chứng đó.

## 6. Đo theo cấp lớp, module và package

### 6.1. Ví dụ cùng một hệ thống ở ba cấp

Giả sử module Checkout có bốn lớp:

- CheckoutController.
- PlaceOrder.
- CheckoutValidator.
- OrderMapper.

PlaceOrder dùng InventoryReservation, PaymentAuthorization và OrderRepository. CheckoutController dùng PlaceOrder. CheckoutValidator và OrderMapper được dùng nội bộ trong Checkout.

Ở cấp lớp, PlaceOrder có thể có Ce bằng 3 collaborator chính; Ca phụ thuộc vào số class gọi trực tiếp nó.

Ở cấp module, các cạnh giữa CheckoutController, PlaceOrder, CheckoutValidator và OrderMapper được gom vào nội bộ Checkout. Nếu Checkout chỉ phụ thuộc ra Inventory, Payments và Orders, Ce của module là 3.

Ở cấp package, nếu các module trên cùng được đóng gói trong một package checkout-app, số cạnh có thể tiếp tục được gom theo package. Nếu package checkout-app chỉ phụ thuộc vào application-contracts và adapter APIs, Ce ở cấp package sẽ khác với Ce ở cấp module.

Cùng một hệ thống tạo ra số khác nhau vì đơn vị phân tích khác nhau; không có mâu thuẫn.

### 6.2. Bảng phân tích minh họa

| Thành phần | Class-level Ca/Ce | Module-level Ca/Ce | Package-level Ca/Ce |
|---|---|---|---|
| PlaceOrder | Ca theo class gọi; Ce theo collaborator trực tiếp | Được tính trong Checkout | Được tính trong checkout-app |
| Checkout | Không áp dụng nếu module có nhiều class | Ca theo module sử dụng; Ce theo module bên ngoài | Ca/Ce theo package phụ thuộc |
| Order Contracts | Ca theo class consumer | Ca theo module consumer | Ca theo package consumer |
| Payment Adapter | Ca theo class gọi port/adapter | Ca theo module sử dụng | Ca theo package sử dụng |

Đây là bảng khung để phân tích; số cụ thể phải lấy từ dependency graph của codebase.

### 6.3. Khi nào nên ưu tiên cấp nào?

- Dùng class-level khi một class có constructor quá lớn, nhiều collaborator hoặc khó unit test.
- Dùng module-level khi cần đánh giá ranh giới feature và mức phụ thuộc giữa các phần trong ứng dụng.
- Dùng package-level khi quản lý phiên bản, API công khai, build graph hoặc khả năng phát hành độc lập.
- Dùng component/service-level khi cần đánh giá API mạng, event contract, deployment dependency và tác động vận hành.

Đừng dùng package-level Ca/Ce để kết luận một class cụ thể có quá nhiều trách nhiệm. Hãy đo ở cấp phù hợp với câu hỏi.

## 7. Phân tích chiều hướng phụ thuộc

### 7.1. Hướng phụ thuộc quan trọng hơn số lượng đơn thuần

Một module có Ce bằng 5 có thể hợp lý nếu nó phụ thuộc vào năm abstraction ổn định. Một module có Ce bằng 2 vẫn có thể bị coupling chặt nếu hai dependency đó là implementation cụ thể rất dễ thay đổi và rò rỉ type vào public API.

Khi xem từng cạnh, hãy hỏi:

- Consumer phụ thuộc vào abstraction hay implementation?
- Ai sở hữu hợp đồng?
- Hợp đồng có phản ánh nhu cầu của consumer không?
- Dependency có nằm ở tầng ổn định hơn không?
- Thay implementation có buộc consumer đổi theo không?

Dependency Inversion hướng đến việc đặt abstraction ở ranh giới phù hợp để policy cấp cao không bị phụ thuộc vào chi tiết hạ tầng.

### 7.2. Dependency Injection thay đổi wiring, không xóa dependency

Ví dụ:

~~~ts
class PlaceOrder {
  constructor(
    private readonly payments: PaymentAuthorization,
  ) {}
}

class StripePaymentAdapter implements PaymentAuthorization {
  // Triển khai hợp đồng bằng SDK của provider.
}

const placeOrder = new PlaceOrder(
  new StripePaymentAdapter(),
);
~~~

PlaceOrder vẫn có một dependency tới PaymentAuthorization. Composition root có dependency tới StripePaymentAdapter để lắp ghép implementation.

Điều được cải thiện là PlaceOrder không phụ thuộc trực tiếp vào Stripe SDK. Đồ thị source-level và wiring graph cần được đọc riêng để hiểu cả hướng phụ thuộc kiến trúc lẫn nơi chọn implementation.

### 7.3. Tìm cạnh đi ngược tầng

Ví dụ, Domain import trực tiếp database adapter hoặc framework HTTP có thể tạo dependency đi ngược hướng kiến trúc mong muốn.

~~~mermaid
flowchart TD
    APP[Application] --> DOMAIN[Domain]
    INFRA[Infrastructure] --> DOMAIN
    DOMAIN -. dependency ngược cần xem xét .-> INFRA
~~~

Trong kiến trúc phân lớp hoặc hexagonal, application/domain thường sở hữu port; infrastructure triển khai port. Nếu domain import adapter, có thể cần chuyển abstraction vào phía trong và để adapter phụ thuộc vào abstraction đó.

Không phải mọi import giữa các tầng đều sai; cần dựa trên quy ước kiến trúc của dự án. Metrics giúp phát hiện cạnh để review, không tự quyết định cạnh đó hợp lệ hay không.

## 8. Phát hiện chu trình và cụm phụ thuộc

### 8.1. Chu trình làm thay đổi khó cô lập

Một chu trình xuất hiện khi A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A.

~~~mermaid
flowchart LR
    A[Orders] --> B[Inventory]
    B --> C[Payments]
    C --> A
~~~

Chu trình có thể gây:

- Khó xác định thứ tự build hoặc khởi tạo.
- Khó tách package hoặc triển khai độc lập.
- Thay đổi nhỏ lan qua nhiều module.
- Test cần dựng nhiều module cùng lúc.
- Khó thay một implementation mà không tác động phần còn lại.

Cần phân biệt chu trình compile-time với vòng gọi runtime. Hai loại có thể liên quan nhưng không nhất thiết giống nhau.

### 8.2. Dùng Ca/Ce để tìm điểm trung tâm, rồi kiểm tra chu trình

Một package có Ca cao có thể là điểm trung tâm của nhiều consumer. Một nhóm package có Ce cao lẫn Ca cao có thể tạo thành vùng coupling dày.

Hãy kết hợp:

- Ca/Ce theo package.
- Danh sách dependency path.
- Phân tích strongly connected components (SCC).
- Số cạnh nội bộ và cạnh đi qua ranh giới.
- Mức độ thay đổi đồng thời trong lịch sử nếu có dữ liệu.

Không phải mọi chu trình đều cần xóa ngay. Có thể có package nhóm theo một đơn vị phát hành chung. Tuy nhiên, nếu chu trình cản trở test, build hoặc thay đổi độc lập, cần xem xét tách abstraction hoặc chuyển trách nhiệm.

### 8.3. Phá chu trình bằng abstraction hoặc event

Nếu Orders và Inventory phụ thuộc trực tiếp lẫn nhau, có thể:

- Đưa một hợp đồng ổn định về module sở hữu phù hợp.
- Tách workflow orchestration sang application layer.
- Phát event khi một trạng thái đã xảy ra thay vì gọi ngược vào module nguồn.
- Dùng query/read model riêng khi chỉ cần dữ liệu đọc.
- Chuyển logic về module thực sự sở hữu quy tắc đó.

Không chuyển mọi lời gọi thành event chỉ để xóa cạnh. Nếu caller cần kết quả đồng bộ, abstraction hoặc orchestration có thể phù hợp hơn.

## 9. Từ metrics đến quyết định refactor

### 9.1. Ưu tiên theo tác động thay đổi

Một thành phần có Ca cao thường có nhiều consumer trực tiếp. Trước khi thay đổi nó, cần xem:

- Có breaking change không?
- Consumer nào bị ảnh hưởng?
- Có thể thêm API mới theo hướng tương thích không?
- Có cần adapter hoặc version transition không?
- Có contract test cho consumer chính không?

Một thành phần có Ce cao thường có nhiều nguồn phụ thuộc đi ra. Hãy xem liệu nó có đang điều phối quá nhiều trách nhiệm hoặc phụ thuộc vào nhiều implementation dễ thay đổi không.

### 9.2. Kết hợp metrics với volatility

Một package có Ca cao nhưng hiếm khi thay đổi có thể ổn định và phù hợp làm shared contract. Một package có Ca cao và thay đổi liên tục có thể là nguồn tác động dây chuyền.

Có thể bổ sung dữ liệu lịch sử:

- Số lần thay đổi trong một khoảng thời gian.
- Số consumer phải sửa cùng một thay đổi.
- Số pull request chạm đồng thời nhiều module.
- Tần suất lỗi sau nâng phiên bản.
- Số lần breaking change hoặc hotfix.

Những dữ liệu này giúp phân biệt coupling có rủi ro thực tế với coupling chỉ tồn tại trong đồ thị tĩnh.

### 9.3. Không refactor chỉ để làm đẹp con số

Ví dụ, giảm Ce của một lớp bằng cách chuyển mọi dependency vào một ApplicationServices object có thể làm con số Ce từ 8 xuống 1, nhưng dependency thực tế vẫn tồn tại và còn bị ẩn.

Tương tự, tách một module thành nhiều package nhỏ có thể làm Ca/Ce thay đổi mà không làm giảm kiến thức cần biết hoặc số lý do thay đổi.

Refactor có giá trị khi:

- Hợp đồng trở nên nhỏ và rõ hơn.
- Implementation có thể thay thế độc lập.
- Consumer không còn biết chi tiết không thuộc trách nhiệm.
- Chu trình hoặc dependency ngược được loại bỏ có chủ đích.
- Test có thể tập trung vào ranh giới ổn định.
- Thay đổi thực tế lan ít hơn.

### 9.4. Ví dụ quyết định dựa trên Ca/Ce

Giả sử một package SharedModels có Ca = 18, Ce = 2 và thường xuyên thay đổi. Nó đang chứa DTO, database entity, HTTP response type và enum nội bộ được nhiều module dùng.

Đây là tín hiệu cần xem xét vì:

- Nhiều consumer phụ thuộc vào cùng package.
- Package thay đổi thường xuyên.
- Các kiểu dữ liệu có thể thuộc những bounded context khác nhau.
- Một thay đổi persistence hoặc API có thể buộc nhiều module sửa.

Hướng xử lý có thể là tách hợp đồng theo capability, giữ domain contract ổn định, chuyển đổi dữ liệu tại adapter và loại bỏ việc chia sẻ entity nội bộ. Sau refactor, cần đo lại graph và theo dõi số consumer thực tế phải sửa.

## 10. Thu thập metrics từ công cụ

### 10.1. Phân tích source dependency

Tùy ngôn ngữ và build system, có thể dùng:

- Công cụ dependency graph của IDE.
- Static analysis hoặc architecture testing.
- Package manager dependency tree.
- Công cụ phân tích import và module boundary.
- Build graph của Maven, Gradle, Bazel hoặc .NET.
- Công cụ đo code metrics cho class/package.

Cần xác định công cụ đang đếm import, type reference, method call hay package edge. Các báo cáo có thể cho kết quả khác nhau dù cùng phân tích một repository.

### 10.2. Ví dụ lệnh quan sát dependency graph

Với Maven:

~~~bash
mvn dependency:tree
~~~

Với Gradle:

~~~bash
./gradlew dependencies
~~~

Với Node.js:

~~~bash
npm ls --all
~~~

Các lệnh này chủ yếu cho biết dependency/build graph. Chúng không tự động cung cấp mọi Ca/Ce ở cấp class hoặc module. Cần dùng static analysis hoặc xuất graph rồi tổng hợp theo quy ước của dự án.

### 10.3. Kiểm tra dependency bằng architecture test

Có thể viết quy tắc kiến trúc để ngăn tầng domain import infrastructure hoặc để module chỉ phụ thuộc vào các package được cho phép.

Ví dụ khái niệm:

~~~text
Rule:
  domain/*
  MUST NOT depend on:
    infrastructure/*
    web-framework/*
    vendor-sdk/*
~~~

Architecture test có thể kiểm tra quy tắc này trong CI. Khi một cạnh mới vi phạm, pipeline báo lỗi sớm trước khi coupling lan rộng.

### 10.4. Đo lại theo cùng một snapshot

Khi so sánh metrics trước và sau refactor:

- Dùng cùng commit base hoặc cùng branch snapshot.
- Dùng cùng phiên bản tool.
- Giữ cùng bộ lọc source/test/generated code.
- Giữ cùng cách gom class/module/package.
- Ghi rõ dependency nào bị loại khỏi phạm vi.
- Lưu kết quả để so sánh theo thời gian.

Nếu thay đổi cách đo, hãy ghi nhận phiên bản phương pháp. Không so sánh hai số liệu khác định nghĩa như thể chúng tương đương.

## 11. Quy trình đo và đánh giá

Có thể thực hiện một vòng đo có kiểm soát:

1. **Chọn câu hỏi:** muốn đánh giá một class, module, package hay service?
2. **Xác định đơn vị:** ghi rõ những file, class hoặc package thuộc phạm vi.
3. **Quy định cạnh:** chọn compile-time, runtime, API, data hoặc deployment dependency.
4. **Lọc phạm vi:** quyết định có tính generated code, test-only và third-party dependency hay không.
5. **Dựng graph:** thu thập dependency trực tiếp và đường dẫn nguồn gốc.
6. **Tính Ca/Ce:** đếm thành phần khác biệt theo hướng vào và ra.
7. **Tính chỉ số dẫn xuất:** dùng Instability hoặc Abstractness/Distance nếu phù hợp.
8. **Tìm chu trình và dependency ngược:** kiểm tra SCC và ranh giới tầng.
9. **Kết hợp volatility và ownership:** xem ai sở hữu hợp đồng, ai thay đổi và consumer nào bị ảnh hưởng.
10. **Chọn hành động:** giữ nguyên, cải thiện hợp đồng, tách trách nhiệm, chuyển adapter hoặc phá chu trình.
11. **Kiểm thử:** contract, architecture, integration và regression test.
12. **Đo lại:** so sánh theo cùng quy ước và theo dõi tác động thực tế.

## 12. Những sai lầm khi diễn giải metrics

### 12.1. Coi Ce cao luôn là xấu

Một composition root hoặc application orchestrator có thể có Ce cao có chủ đích. Cần đánh giá trách nhiệm và tính gắn kết của các dependency.

### 12.2. Coi Ca cao là cấm thay đổi

Package có Ca cao vẫn có thể thay đổi. Điều đó chỉ có nghĩa phạm vi consumer tiềm năng lớn hơn và cần quản lý tương thích tốt hơn.

### 12.3. Đếm cả dependency bắc cầu vào Ce trực tiếp

Nếu A phụ thuộc B và B phụ thuộc C, không tự động tính C là dependency trực tiếp của A. Báo cáo transitive reachability riêng nếu cần.

### 12.4. Đếm số lần gọi thay vì số dependency

Một collaborator được gọi nhiều lần không làm tăng số dependency khác biệt. Nếu cần tần suất, dùng runtime telemetry riêng.

### 12.5. So sánh số liệu giữa cấp khác nhau

Class-level Ce và package-level Ce không cùng đơn vị. Đừng xếp hạng chúng trên cùng một thang mà không chuẩn hóa phương pháp.

### 12.6. Tối ưu con số thay vì giảm coupling thực

Gom dependency vào service locator, tạo package trung gian hoặc tách file có thể làm metrics đẹp hơn mà không thay đổi dependency thực. Đánh giá kiến thức, hợp đồng và tác động thay đổi thực tế.

### 12.7. Bỏ qua dependency runtime hoặc data

Static import graph có thể không thấy lời gọi qua reflection, plugin, message broker hoặc truy vấn database trực tiếp. Bổ sung runtime/deployment map khi câu hỏi yêu cầu.

## 13. Checklist đánh giá Ca/Ce

- [ ] Cấp phân tích class, module, package hay component đã được xác định chưa?
- [ ] Quy ước hướng cạnh consumer-to-dependency có rõ không?
- [ ] Ca và Ce đếm dependency trực tiếp khác biệt hay đang trộn reference lặp?
- [ ] Dependency bắc cầu được báo riêng thay vì cộng vào số trực tiếp chưa?
- [ ] Compile-time, runtime, data và deployment edge có được phân loại không?
- [ ] Test-only và generated code có được xử lý nhất quán không?
- [ ] Thành phần có Ca cao đã được xem xét về phạm vi consumer và compatibility chưa?
- [ ] Thành phần có Ce cao đã được xem xét về trách nhiệm và tính gắn kết chưa?
- [ ] Có phân biệt abstraction dependency với implementation dependency không?
- [ ] Có kiểm tra dependency ngược tầng và chu trình không?
- [ ] Instability chỉ được tính khi Ca + Ce khác 0 và được diễn giải đúng ngữ cảnh không?
- [ ] Metrics có được kết hợp với volatility, ownership và test evidence không?
- [ ] Có architecture/contract test bảo vệ ranh giới quan trọng không?
- [ ] So sánh trước/sau có dùng cùng phương pháp và snapshot không?

**Kết luận:** Ca cho biết có bao nhiêu thành phần phụ thuộc vào một thành phần; Ce cho biết thành phần đó phụ thuộc trực tiếp vào bao nhiêu thành phần khác. Hãy đo ở cấp class, module, package hoặc component phù hợp với câu hỏi, thống nhất cách đếm cạnh và tách dependency trực tiếp khỏi bắc cầu. Dùng Instability, Abstractness và phân tích chu trình như góc nhìn bổ sung, rồi kết hợp với volatility, ownership, hợp đồng và kiểm thử. Metrics có ích khi giúp tìm đúng ranh giới cần xem xét và giảm tác động thay đổi thực tế, không phải khi chỉ được tối ưu để đạt một con số đẹp.

