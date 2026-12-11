# Đánh giá chất lượng chỉ bằng số import, interface hoặc mô-đun

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao số import, interface hoặc module không đủ để kết luận thiết kế có liên kết lỏng.
- Phân biệt coupling cấu trúc với coupling về semantics, dữ liệu, thời gian, triển khai và vận hành.
- Đọc các chỉ số như fan-in, fan-out, CBO, afferent/efferent coupling, instability và cohesion theo đúng giới hạn.
- Nhận diện trường hợp số lượng thấp nhưng coupling vẫn cao, hoặc số lượng cao nhưng boundary vẫn tốt.
- Kết hợp metrics với ownership, dependency graph, kịch bản thay đổi và contract tests.
- Đánh giá một abstraction theo khả năng bảo vệ quyết định dễ thay đổi, không theo số interface được tạo ra.
- Xây dựng quy trình review và theo dõi chất lượng kiến trúc mà không biến metric thành mục tiêu hình thức.

## 1. Vì sao đếm import, interface hoặc module dễ dẫn đến kết luận sai?

Một hệ thống có ít import chưa chắc có liên kết lỏng. Một class có thể chỉ import một service, nhưng service đó trả về toàn bộ object graph nội bộ và yêu cầu consumer hiểu nhiều trạng thái, thứ tự gọi và quy tắc ẩn.

Ngược lại, một module có thể import nhiều kiểu dữ liệu ổn định, mỗi kiểu đại diện cho một hợp đồng nhỏ và rõ. Số import cao hơn không tự động khiến module khó thay đổi.

Số interface cũng không phải thước đo trực tiếp của abstraction. Một interface có thể chỉ đổi tên method của implementation mà không che giấu bất kỳ quyết định nào. Một class cụ thể có thể đã đủ ổn định và cohesive để được sử dụng trực tiếp trong phạm vi nội bộ.

Tương tự, chia một ứng dụng thành nhiều module không tự động tạo ra kiến trúc tốt. Nếu các module luôn phải thay đổi cùng nhau, import lẫn nhau hoặc chia sẻ cùng trạng thái, số module tăng nhưng chi phí phối hợp vẫn cao.

Chất lượng liên kết cần được đánh giá bằng câu hỏi thực tế:

- Thành phần nào phụ thuộc vào quyết định nào?
- Hợp đồng nào ổn định và ai sở hữu nó?
- Khi một quyết định thay đổi, cần sửa và kiểm thử bao nhiêu thành phần?
- Các thành phần có thể thay implementation độc lập không?
- Một thay đổi có lan qua ranh giới module, team hoặc deployment không?
- Mỗi module có một trách nhiệm và lý do thay đổi đủ thống nhất không?

Metrics có ích khi giúp phát hiện vùng cần điều tra. Chúng không thay thế việc hiểu ngữ nghĩa và đường lan truyền của thay đổi.

## 2. Phân biệt các dạng coupling

Trước khi đo, cần xác định đang đo loại quan hệ nào. Một con số có thể phản ánh một phần coupling nhưng bỏ sót phần khác.

| Dạng coupling | Mối quan hệ | Ví dụ |
| --- | --- | --- |
| Structural coupling | Tham chiếu kiểu, import, kế thừa hoặc gọi method | Checkout import InventoryService. |
| Contract coupling | Cùng phụ thuộc vào schema, method signature và semantics | Consumer hiểu PaymentResult có trạng thái Unknown. |
| Data coupling | Cùng phụ thuộc vào cấu trúc hoặc quyền sở hữu dữ liệu | Hai service cùng ghi một bảng. |
| Temporal coupling | Phụ thuộc vào thời điểm hoặc thứ tự thực hiện | Handler phải chạy sau OrderSubmitted. |
| Runtime coupling | Phụ thuộc vào wiring, discovery hoặc lookup lúc chạy | Global event bus tìm subscriber bằng reflection. |
| Deployment coupling | Phải build, release hoặc restart cùng nhau | Một thay đổi API buộc deploy đồng thời nhiều service. |
| Operational coupling | Dùng chung tài nguyên hoặc ảnh hưởng vận hành lẫn nhau | Hai module dùng chung executor hoặc connection pool. |
| Semantic coupling | Cùng dựa vào giả định hoặc quy tắc không được công bố | Hai consumer tự tính cùng một công thức giá. |

Số import thường phản ánh một phần structural coupling. Nó không trực tiếp đo được semantic coupling, temporal coupling, shared-state coupling hoặc chi phí phối hợp khi deploy.

Một review tốt nên nêu rõ phạm vi đo. Ví dụ: “CBO của package tăng” là một tín hiệu cấu trúc; “thay đổi quy tắc tính giá làm sáu consumer phải sửa” là bằng chứng về change coupling.

## 3. Số import không đồng nghĩa với số phụ thuộc có ý nghĩa

Một import có thể đại diện cho nhiều loại quan hệ:

- Một value object ổn định như Money.
- Một interface do consumer sở hữu.
- Một entity persistence chứa nhiều quan hệ.
- Một class framework có lifecycle phức tạp.
- Một implementation cụ thể của thư viện bên ngoài.

Đếm mỗi import như nhau sẽ bỏ qua sự khác biệt về độ ổn định và mức độ ràng buộc.

Ví dụ, hai class sau có thể có cùng số import:

~~~java
class CheckoutSummary {
    private final MoneyFormatter formatter;
    private final CurrencyPolicy currencyPolicy;
}
~~~

~~~java
class CheckoutService {
    private final GlobalOrderService orderService;
    private final ApplicationContext context;
}
~~~

Class thứ nhất có thể phụ thuộc vào hai hợp đồng nhỏ, ổn định và được inject rõ. Class thứ hai chỉ có hai import, nhưng GlobalOrderService có thể phơi bày nhiều trách nhiệm, còn ApplicationContext cho phép resolve dependency ẩn tại runtime.

Số lượng bằng nhau không có nghĩa coupling bằng nhau.

### 3.1. Import type không phản ánh độ rộng của contract

Một interface có thể chứa hàng chục method, nhiều trạng thái và kiểu dữ liệu. Một import duy nhất có thể buộc consumer biết rất nhiều chi tiết.

Ngược lại, nhiều import có thể là các kiểu immutable nhỏ, không mang hành vi và thay đổi rất hiếm.

Khi review, hãy xem:

- Số method và trách nhiệm của API.
- Kiểu dữ liệu đi qua boundary.
- Các trạng thái và lỗi mà consumer phải hiểu.
- Những quyết định nội bộ đang bị công khai.
- Tần suất thay đổi và phạm vi consumer bị ảnh hưởng.

### 3.2. Import tĩnh và phụ thuộc ẩn

Đếm import còn bỏ sót các dependency được tạo qua:

- Reflection và class name trong cấu hình.
- Service Locator hoặc ApplicationContext lookup.
- Static singleton và global registry.
- Topic string trong event bus.
- Annotation scanning và plugin discovery.
- SQL, stored procedure hoặc shared database schema.
- File, environment variable và cache key được chia sẻ.

Một class có rất ít import vẫn có thể phụ thuộc vào nhiều thành phần tại runtime. Cần kết hợp static analysis với cấu hình, dependency injection graph và tracing.

## 4. Số interface không đo được chất lượng abstraction

Interface là công cụ thể hiện hợp đồng. Nó có giá trị khi làm rõ capability, giới hạn kiến thức consumer hoặc đảo hướng phụ thuộc. Tạo interface chỉ để tăng số lượng abstraction có thể làm hệ thống khó hiểu hơn.

### 4.1. Interface chỉ đổi tên implementation

Ví dụ:

~~~java
interface OrderService {
    void confirm(String id);
}

class OrderServiceImpl implements OrderService {
    public void confirm(String id) {
        // xử lý đơn hàng
    }
}
~~~

Nếu chỉ có một implementation, không có boundary cần bảo vệ và interface không thể hiện một capability ổn định, interface này có thể chỉ thêm indirection.

Nó không tự động làm coupling giảm. Consumer vẫn phụ thuộc vào cùng semantics, cùng model và cùng lifecycle.

### 4.2. Interface có ý nghĩa khi bảo vệ một quyết định dễ thay đổi

Ví dụ:

~~~java
interface PaymentGateway {
    PaymentResult charge(ChargeCommand command);
}
~~~

Application core cần capability thanh toán. Adapter có thể dùng SDK của nhà cung cấp A, REST API của nhà cung cấp B hoặc fake trong test. Consumer phụ thuộc vào hợp đồng nội bộ, không phụ thuộc kiểu request/response của provider.

Interface này có giá trị vì nó bảo vệ một boundary có lý do thay đổi độc lập.

### 4.3. Interface quá rộng cũng tạo coupling

Một interface như ExternalPlatformManager có thể gom thanh toán, gửi email, quản lý tài khoản, tạo báo cáo và đồng bộ dữ liệu. Consumer chỉ cần một capability nhưng phải phụ thuộc vào contract lớn.

Interface Segregation khuyến khích contract theo nhu cầu consumer. Tuy nhiên, tách một interface thành nhiều interface nhỏ chỉ có ý nghĩa nếu mỗi interface thể hiện một capability cohesive và có consumer thực sự.

### 4.4. Không phải mọi class đều cần interface

Một value object, domain policy nội bộ hoặc class immutable có thể được dùng trực tiếp nếu nó ổn định và cùng ownership với consumer.

Hãy tạo abstraction khi có một ranh giới cần bảo vệ, nhiều implementation có ý nghĩa, một dependency không ổn định hoặc một hợp đồng mà consumer cần sở hữu. Tránh đặt interface trước mọi class theo một quy tắc máy móc.

## 5. Số module không đo được mức độc lập

Module là ranh giới tổ chức code, dependency, build hoặc deployment. Một module có thể giúp kiểm soát API và ownership. Nhưng số module cao không tự chứng minh hệ thống modular.

Một thiết kế có thể chia thành nhiều module nhưng vẫn:

- Import implementation của nhau theo hai chiều.
- Chia sẻ entity hoặc database schema.
- Cùng thay đổi mỗi khi một quy tắc nghiệp vụ đổi.
- Phải deploy đồng thời.
- Dùng một global event bus mà subscriber không thể liệt kê.
- Có một module Common chứa phần lớn logic và kiểu dữ liệu.

Đây là modularity bề ngoài: cấu trúc folder hoặc build module tách biệt nhưng ranh giới thay đổi không độc lập.

Ngược lại, một module lớn có thể có package boundaries rõ, ownership nhất quán và các capability bên trong cohesive. Nếu chưa có nhu cầu build hoặc deploy độc lập, việc chia nhỏ có thể tăng chi phí điều phối mà không giảm coupling.

### 5.1. Module count và module independence

Để đánh giá độc lập, hãy hỏi:

- Module có public API nhỏ và rõ không?
- Module có thể được kiểm thử riêng không?
- Thay đổi implementation nội bộ có giữ nguyên contract không?
- Có thể build mà không cần phụ thuộc ngược không?
- Có owner chịu trách nhiệm schema và invariant không?
- Có thể release độc lập mà không cần phối hợp đồng bộ không?

Một module độc lập không nhất thiết không có dependency. Nó có dependency được định nghĩa rõ, có hướng và có hợp đồng đủ ổn định.

## 6. Fan-in và fan-out

Fan-in và fan-out giúp hiểu một thành phần đang được dùng và đang phụ thuộc vào những ai.

- **Fan-in:** số thành phần phụ thuộc vào thành phần đang xét.
- **Fan-out:** số thành phần mà thành phần đang xét phụ thuộc.

Fan-in cao có thể cho thấy một abstraction được dùng rộng. Nếu nó ổn định, cohesive và có contract tốt, đây có thể là một điểm tái sử dụng có giá trị. Nếu nó thay đổi thường xuyên, mỗi thay đổi có thể ảnh hưởng nhiều consumer.

Fan-out cao có thể cho thấy một thành phần biết quá nhiều collaborator. Tuy nhiên, application service điều phối một use case nhiều bước có thể có fan-out cao một cách hợp lý. Cần xem nó có chỉ điều phối hay đang chứa logic và giả định của mọi collaborator.

Ví dụ:

~~~text
CheckoutApplication
  -> OrderRepository
  -> PricingPolicy
  -> InventoryReservation
  -> PaymentGateway
  -> ShippingQuote
  -> CustomerNotification
~~~

Fan-out sáu không tự động là lỗi. Nếu CheckoutApplication chỉ điều phối một use case, mỗi collaborator có hợp đồng rõ và test kiểm tra đúng trình tự, thiết kế có thể phù hợp.

Nếu CheckoutApplication phải biết bảng tồn kho, exception của payment SDK, cấu trúc địa chỉ của hãng vận chuyển và quy tắc email, nó đang gánh quá nhiều kiến thức. Vấn đề là mức độ hiểu implementation, không chỉ số dependency.

## 7. CBO và các chỉ số coupling ở cấp class

Coupling Between Objects (CBO) thường ước lượng số class khác nhau mà một class có quan hệ coupling theo định nghĩa của công cụ hoặc phương pháp đo.

CBO cao có thể báo hiệu class:

- Dùng nhiều collaborator.
- Biết nhiều kiểu dữ liệu bên ngoài.
- Khó cô lập khi kiểm thử.
- Có nhiều lý do thay đổi.

Nhưng cách tính CBO khác nhau giữa công cụ. Có công cụ tính type reference, field, method parameter, method call, inheritance hoặc annotation theo cách khác nhau.

Một class có CBO cao vì dùng nhiều value object ổn định có thể dễ bảo trì hơn class CBO thấp nhưng phụ thuộc vào một global service phức tạp.

Hãy xem CBO như một cảnh báo để đọc code và kiểm tra trách nhiệm, không phải ngưỡng chất lượng tuyệt đối.

## 8. Afferent và efferent coupling

Ở cấp package hoặc module, hai chỉ số thường được dùng:

- **Afferent coupling (Ca):** số package/module bên ngoài phụ thuộc vào package/module đang xét.
- **Efferent coupling (Ce):** số package/module bên ngoài mà package/module đang xét phụ thuộc.

Ca cao có thể cho thấy module có nhiều consumer. Thay đổi public contract của nó có thể lan rộng.

Ce cao có thể cho thấy module phụ thuộc vào nhiều module khác. Nó có thể khó build, test hoặc thay implementation độc lập.

Ví dụ:

| Module | Ca | Ce | Cách đọc ban đầu |
| --- | ---: | ---: | --- |
| DomainContracts | 18 | 2 | Nhiều consumer, ít dependency ra ngoài; cần bảo vệ contract ổn định. |
| ReportingAdapter | 2 | 14 | Phụ thuộc nhiều module; cần xem có đang gom quá nhiều tích hợp không. |
| SharedKernel | 24 | 11 | Được dùng rộng và phụ thuộc khá nhiều; cần xem phạm vi trách nhiệm có quá rộng không. |

Các con số chỉ mang tính minh họa. Một SharedKernel có Ca cao và Ce cao có thể trở thành điểm lan truyền thay đổi. Nhưng chỉ số không cho biết từng dependency là type ổn định hay implementation dễ thay đổi.

### 8.1. Không nhầm Ca với chất lượng

Ca cao có thể phản ánh abstraction ổn định được nhiều module tái sử dụng. Nó cũng có thể phản ánh một module chứa các type chung mà mọi nơi phải import vì ownership không rõ.

Hãy xem consumer có phụ thuộc vào phần API tối thiểu hay phải kéo toàn bộ module vào.

### 8.2. Không nhầm Ce với trách nhiệm

Ce cao có thể là dấu hiệu application layer điều phối nhiều capability. Nó cũng có thể cho thấy một module đang làm quá nhiều việc không liên quan.

Kiểm tra cohesion, change history và use case thay vì chỉ giảm số dependency.

## 9. Instability và Abstractness

Một số phương pháp đo package dùng Instability và Abstractness.

Instability:

$$
I = \frac{C_e}{C_a + C_e}
$$

Trong đó Ce là efferent coupling và Ca là afferent coupling. Khi tổng Ca + Ce bằng 0, chỉ số không xác định và cần công cụ quy ước cách xử lý.

- I gần 0: package được nhiều package khác phụ thuộc và ít phụ thuộc ra ngoài.
- I gần 1: package phụ thuộc nhiều package khác và ít package phụ thuộc vào nó.

Abstractness:

$$
A = \frac{N_a}{N_c}
$$

Trong đó Na là số type abstract/interface và Nc là tổng số type được tính trong package theo quy ước của công cụ. Nếu package không có type, cần xử lý riêng theo công cụ.

Abstractness cao nghĩa package có tỷ lệ type abstraction cao hơn. Nó không chứng minh các abstraction đó hữu ích.

### 9.1. Distance from the Main Sequence

Một chỉ số thường được dùng trong metric package là:

$$
D = |A + I - 1|
$$

Nó đo khoảng cách của package so với đường cân bằng giữa abstractness và instability trong mô hình này. Giá trị gần 0 nằm gần đường đó; giá trị lớn có thể gợi ý package quá concrete nhưng được phụ thuộc rộng, hoặc quá abstract nhưng ít được sử dụng.

Đây là heuristic, không phải định luật chất lượng. Một package nghiệp vụ nhỏ có thể concrete và ổn định theo cách hợp lý. Một package contract có thể abstract nhiều vì mục đích thiết kế. Hãy đọc bối cảnh trước khi thay đổi.

## 10. Cohesion: mặt còn lại của coupling

Giảm coupling mà không xem cohesion có thể dẫn đến chia nhỏ một trách nhiệm thống nhất thành nhiều class hoặc module.

Cohesion mô tả mức độ các phần tử trong một thành phần cùng phục vụ một mục đích hoặc một nhóm thay đổi liên quan.

Một module có cohesion tốt thường:

- Có trách nhiệm có thể mô tả bằng một mục đích rõ.
- Sở hữu dữ liệu và invariant nhất quán.
- Có các method cùng phục vụ một capability.
- Thay đổi vì một nhóm lý do liên quan.
- Không phải phối hợp với nhiều module để duy trì một invariant đơn giản.

### 10.1. LCOM và giới hạn của nó

Lack of Cohesion of Methods (LCOM) là họ metric đo mức độ các method trong class dùng chung field hoặc có quan hệ với nhau. Có nhiều biến thể LCOM với cách tính khác nhau.

LCOM cao có thể gợi ý class chứa nhiều nhóm trách nhiệm ít liên quan. Tuy nhiên:

- Class stateless có thể có ít field dùng chung nhưng vẫn cohesive theo capability.
- Một class có nhiều method cùng dùng một field có thể vẫn chứa nhiều trách nhiệm khác nhau.
- Kết quả phụ thuộc biến thể metric và cách tool xử lý inheritance, method và field.

Hãy kết hợp LCOM với câu hỏi: “Class này có bao nhiêu lý do độc lập để thay đổi?” và “Các method có cùng phục vụ một use case hoặc invariant không?”

### 10.2. Chia nhỏ có thể làm cohesion giảm

Nếu một quy trình nghiệp vụ có một invariant thống nhất nhưng bị tách thành nhiều service chỉ để giảm fan-out, các thành phần có thể phải gọi lẫn nhau qua nhiều bước. Số class tăng, coupling runtime và orchestration tăng, còn trách nhiệm bị phân tán.

Mục tiêu là mỗi boundary có một nhóm thay đổi thống nhất. Không tối ưu số class bằng cách phá vỡ ownership.

## 11. Đo change coupling và change propagation

Một cách đánh giá thực tế hơn là quan sát khi một yêu cầu thay đổi xuất hiện, có bao nhiêu thành phần phải thay đổi cùng.

Ví dụ: thay quy tắc làm tròn tiền.

- Nếu chỉ MoneyPolicy và adapter liên quan thay đổi, boundary có thể đang bảo vệ consumer tốt.
- Nếu Checkout, Order, Invoice, Report, Notification và API Controller đều phải sửa công thức, quy tắc đang bị sao chép hoặc rò rỉ.
- Nếu mọi module đều phải đổi vì một field chung, shared contract có thể quá rộng hoặc semantics không ổn định.

### 11.1. Change coupling từ lịch sử version control

Có thể phân tích các file thường xuyên được sửa cùng nhau trong cùng commit hoặc pull request. Những file đồng thay đổi thường xuyên có thể cho thấy:

- Một trách nhiệm đang bị phân tán.
- Các module có dependency ngầm.
- Một contract thay đổi kéo theo nhiều consumer.
- Một workflow có ownership chưa rõ.

Nhưng co-change không chứng minh dependency trực tiếp. Nhiều file có thể cùng thay đổi vì một tính năng lớn hoặc một đợt refactor. Cần đối chiếu với dependency graph và nội dung thay đổi.

### 11.2. Change propagation

Ghi lại một thay đổi đại diện và theo dõi:

1. Thành phần nào sở hữu quyết định ban đầu?
2. Những consumer nào phải biết thay đổi?
3. Có consumer nào chỉ sửa vì dùng implementation detail?
4. Có contract nào cần version hoặc migration?
5. Có bao nhiêu test và deployment bị ảnh hưởng?

Đây là bằng chứng gần với chi phí bảo trì hơn một con số import đơn lẻ.

## 12. Hai thiết kế có metrics tương tự nhưng rủi ro khác nhau

Giả sử hai module đều có fan-out bằng bốn và cùng có hai interface.

### Thiết kế A: boundary rõ

- Module Checkout phụ thuộc vào OrderRepository, PricingPolicy, InventoryReservation và PaymentGateway.
- Mỗi dependency có một contract nhỏ, do consumer cần.
- Adapter che giấu database, inventory API và payment SDK.
- Checkout chỉ điều phối use case.
- Test dùng fake cho port; adapter có contract test riêng.

### Thiết kế B: abstraction hình thức

- Module Checkout cũng phụ thuộc vào bốn interface.
- Các interface chỉ đổi tên class implementation.
- DTO của provider được truyền xuyên suốt.
- Consumer tự điều khiển thứ tự nhiều method.
- Exception của SDK bị catch ở nhiều use case.
- Mọi module dùng chung một OrderEntity và tự sửa trạng thái.

Metrics thô có thể giống nhau, nhưng Thiết kế B có coupling semantics và data cao hơn nhiều. Thay SDK hoặc schema sẽ lan sang consumer.

### 12.1. Bảng so sánh chất lượng

| Tiêu chí | Thiết kế A | Thiết kế B |
| --- | --- | --- |
| Số dependency | 4 | 4 |
| Số interface | 2 | 2 |
| Ownership | Rõ theo capability | Chia sẻ và chồng lấn |
| Kiểu qua boundary | Model nội bộ ổn định | Kiểu SDK/entity |
| Error handling | Chuẩn hóa tại adapter | Consumer tự xử lý exception provider |
| Thay implementation | Chủ yếu sửa adapter | Sửa nhiều consumer |
| Testability | Consumer test độc lập | Test phải biết nhiều chi tiết |
| Change propagation | Có giới hạn | Lan rộng |

Số lượng không cho biết chất lượng của quan hệ. Cần đánh giá semantics, ownership và khả năng thay đổi.

## 13. Metrics có thể bị tối ưu sai như thế nào?

Khi một metric trở thành mục tiêu cứng, nhóm có thể tối ưu con số thay vì cải thiện thiết kế.

### 13.1. Giảm import bằng Service Locator

Thay constructor injection bằng:

~~~java
var payment = GlobalContext.get(PaymentService.class);
~~~

Số import hoặc constructor parameter có thể giảm. Nhưng dependency bị ẩn trong runtime lookup và khó test hơn.

### 13.2. Tăng interface count bằng wrapper rỗng

Tạo một interface cho mỗi class rồi để implementation chỉ chuyển tiếp từng method. Số interface tăng nhưng không có boundary mới, không có consumer contract rõ và không có khả năng thay implementation thực tế.

### 13.3. Tăng module count bằng cách chia folder

Chuyển class sang module mới nhưng vẫn import qua lại hoặc chia sẻ database. Số module tăng nhưng dependency graph không trở nên độc lập.

### 13.4. Giảm CBO bằng cách gom mọi thứ vào một facade

Một class facade có thể làm consumer chỉ import một kiểu, nhưng facade trở thành điểm tập trung nhiều trách nhiệm, nhiều state và nhiều lý do thay đổi.

### 13.5. Giảm fan-out bằng event bus toàn cục

Thay nhiều method call bằng một lệnh publish. Fan-out tĩnh của publisher giảm, nhưng subscriber graph và side effect bị che khuất nếu không có catalog và tracing.

Một metric thấp hơn sau refactor không chứng minh coupling thực sự giảm. Cần kiểm tra loại dependency nào đã biến mất và loại nào chỉ bị chuyển sang runtime.

## 14. Kết hợp metrics với dependency graph

Dependency graph giúp thấy hướng phụ thuộc và các cụm liên kết. Metrics giúp ưu tiên vùng có nhiều cạnh hoặc nhiều consumer.

Khi phân tích graph, hãy xem:

- Node là class, package, module hay service?
- Edge biểu diễn import, type reference, runtime call, event, data hay deployment?
- Có chu trình trực tiếp hoặc gián tiếp không?
- Module nào có fan-in hoặc fan-out cao?
- Có hub module mà mọi thành phần đều phụ thuộc không?
- Có một module nhỏ nhưng là điểm thay đổi lan rộng không?
- Các dependency có đi theo hướng từ consumer đến abstraction ổn định không?

### 14.1. Fan-in cao cần contract ổn định

Module có nhiều consumer nên có API nhỏ, semantics rõ và chính sách tương thích. Thay đổi nội bộ không nên buộc mọi consumer cập nhật.

### 14.2. Fan-out cao cần kiểm tra trách nhiệm

Module phụ thuộc nhiều nơi có thể là application orchestrator hợp lý. Nhưng nếu nó chứa quy tắc của tất cả provider, cần tách ownership và chuyển logic về đúng thành phần.

### 14.3. Chu trình cần phân tích riêng

Số cạnh thấp vẫn có thể tạo chu trình. Một vòng A → B → C → A có thể khóa thứ tự build, khởi tạo hoặc thay đổi. SCC và topological sort giúp phát hiện điều này.

Không dùng tổng số dependency để thay cho kiểm tra chu trình.

## 15. Đánh giá bằng kịch bản thay đổi

Đây là cách thực tế để xác minh abstraction có bảo vệ consumer hay không.

Chọn một quyết định dễ thay đổi và giả lập hoặc thực hiện thay đổi:

| Kịch bản | Điều cần quan sát |
| --- | --- |
| Thay payment SDK | Consumer có phải import kiểu hoặc exception mới không? |
| Đổi database adapter | Domain/application có phải biết SQL hoặc ORM mới không? |
| Đổi cách tính giá | Bao nhiêu module phải sửa cùng một quy tắc? |
| Thêm subscriber event | Fan-out, side effect và schema có được nhìn thấy không? |
| Đổi cấu trúc entity | API consumer có bị ảnh hưởng dù semantics giữ nguyên không? |
| Thêm một implementation | Composition root có thể lắp adapter mà không sửa consumer không? |
| Tách module deploy | Có dependency runtime hoặc shared state buộc release đồng thời không? |

Ghi nhận:

- Số module và file thực sự phải sửa.
- Số consumer cần thay đổi contract.
- Test nào phải cập nhật và vì sao.
- Có cần thay đổi dữ liệu hoặc migration không.
- Có cần deploy đồng thời không.
- Có phát sinh giả định mới hoặc dependency ẩn không.

Không phải mọi thay đổi lan rộng đều là lỗi. Nếu semantics của hợp đồng thay đổi, consumer cần cập nhật. Điều cần giảm là thay đổi lan rộng do implementation detail thay đổi trong khi hợp đồng không đổi.

## 16. Dùng contract tests và architecture tests để bổ sung metrics

### 16.1. Contract test

Contract test xác minh consumer dựa vào những bảo đảm nào:

- Input hợp lệ và giới hạn của nó.
- Output và semantics.
- Error category và retry behavior.
- Timing, ordering hoặc idempotency khi cần.
- Kiểu dữ liệu công khai và compatibility.

Nếu adapter thay implementation mà contract suite vẫn pass, đó là bằng chứng boundary đang bảo vệ consumer.

### 16.2. Architecture test

Architecture test có thể kiểm tra:

- Domain không import persistence hoặc web framework.
- Module không phụ thuộc implementation package của module khác.
- Dependency direction không tạo chu trình.
- UI không dùng ORM entity.
- Adapter triển khai port và application core chỉ phụ thuộc port.
- Shared contract không chứa service implementation.

Các rule này biến boundary thành điều có thể kiểm tra tự động trong CI.

### 16.3. Test thay đổi

Một test có thể chạy consumer với fake adapter hoặc nhiều implementation. Khi thêm provider mới, cùng một contract suite chạy trên implementation mới giúp phát hiện sai khác.

Test không thể đo hết coupling, nhưng nó cho biết consumer có bị ràng buộc vào chi tiết implementation hay không.

## 17. Quy trình đánh giá chất lượng liên kết

1. **Xác định phạm vi:** class, package, module, service hoặc hệ thống.
2. **Chọn metrics phù hợp:** import, CBO, fan-in, fan-out, Ca, Ce, instability hoặc cohesion.
3. **Đọc cách tool tính metric:** ghi rõ type reference, method call, inheritance và package boundary nào được tính.
4. **Vẽ dependency graph:** đưa vào cả cạnh runtime, event hoặc data nếu chúng thuộc phạm vi.
5. **Xác định ownership:** ai sở hữu capability, schema, invariant và contract?
6. **Kiểm tra semantics:** consumer phải biết bao nhiêu trạng thái, field, thứ tự và quy tắc?
7. **Đánh giá cohesion:** các class/module có một lý do thay đổi thống nhất không?
8. **Kiểm tra change history:** các thành phần nào thường xuyên thay đổi cùng nhau?
9. **Chạy kịch bản thay đổi:** thay một implementation trong khi giữ contract.
10. **Chạy contract và architecture tests:** xác minh boundary và hướng dependency.
11. **Ưu tiên vấn đề:** tập trung vào vùng có change propagation lớn hoặc ownership không rõ.
12. **Theo dõi xu hướng:** so sánh metrics và bằng chứng thay đổi qua nhiều lần phát hành.

### 17.1. Ghi chú metric để kết quả có thể diễn giải

Một báo cáo nên ghi:

- Tên metric và định nghĩa.
- Công cụ và phiên bản.
- Phạm vi source/module được phân tích.
- Quy tắc loại trừ generated code, test code hoặc framework.
- Baseline và thời điểm đo.
- Ngưỡng dùng để cảnh báo, nếu có.
- Các giới hạn và giả định.

Không so sánh trực tiếp hai báo cáo nếu tool, phạm vi hoặc cách tính khác nhau mà chưa chuẩn hóa.

## 18. Những sai lầm thường gặp

**Dùng số import làm điểm chất lượng.** Import không cho biết semantics hoặc độ ổn định. Xem loại dependency và change propagation.

**Càng nhiều interface càng tốt.** Interface rỗng hoặc trùng implementation chỉ thêm indirection. Tạo abstraction khi có boundary cần bảo vệ.

**Càng nhiều module càng modular.** Module vẫn có thể phụ thuộc vòng, chia sẻ state hoặc release cùng nhau. Đánh giá independence và ownership.

**Giảm fan-out bằng global event bus.** Subscriber graph và side effect có thể bị ẩn. Dùng event catalog, contract và tracing.

**Dùng một ngưỡng CBO cho mọi class.** Application service, adapter và domain entity có trách nhiệm khác nhau. Đặt ngưỡng theo vai trò và bối cảnh.

**Coi Ca cao là tốt hoặc xấu tuyệt đối.** Nhiều consumer có thể là dấu hiệu contract quan trọng hoặc một shared module quá rộng. Kiểm tra API và stability.

**Chia class để giảm LCOM mà không xem use case.** Tách một invariant thống nhất có thể làm logic phân tán. Đánh giá cohesion theo trách nhiệm và lý do thay đổi.

**Tối ưu metric mà không chạy kịch bản thay đổi.** Con số có thể đẹp hơn trong khi consumer vẫn phải sửa. Thử thay implementation và quan sát phạm vi tác động.

**So sánh metrics không cùng cách tính.** Kết quả không còn ý nghĩa nếu phạm vi hoặc tool khác nhau. Ghi rõ phương pháp và baseline.

## 19. Checklist review

- Đã xác định rõ metric đang đo loại coupling nào chưa?
- Số import có bao gồm dependency ẩn qua reflection, registry hoặc cấu hình không?
- Các import có phải kiểu ổn định, hay implementation detail của provider?
- Interface có đại diện cho capability và hợp đồng thực sự không?
- Consumer có phải biết nhiều method, trạng thái hoặc thứ tự thao tác không?
- Module có ownership và lý do thay đổi thống nhất không?
- Fan-in và fan-out có phản ánh consumer/provider thực tế không?
- Ca, Ce, instability, abstractness và cohesion được diễn giải đúng phạm vi không?
- Có chu trình hoặc shared-state dependency mà metric tổng không phát hiện không?
- Các thành phần nào thường xuyên thay đổi cùng nhau?
- Khi thay implementation nhưng giữ contract, consumer có phải sửa không?
- Contract test và architecture test có bảo vệ boundary không?
- Báo cáo có ghi tool, phiên bản, phạm vi và cách tính metric không?
- Nhóm có đang tối ưu con số thay vì giảm chi phí thay đổi không?

Số import, interface và module hữu ích để mô tả một phần cấu trúc, nhưng không đo trực tiếp chất lượng cộng tác. Một dependency ít nhưng phơi bày nhiều trạng thái và quy tắc có thể ràng buộc consumer mạnh hơn nhiều dependency nhỏ, ổn định. Hãy kết hợp coupling metrics với cohesion, ownership, dependency graph, lịch sử thay đổi và kịch bản thay implementation. Chất lượng liên kết được thể hiện rõ nhất khi một quyết định nội bộ có thể thay đổi mà các consumer vẫn sử dụng hợp đồng ổn định của mình.
