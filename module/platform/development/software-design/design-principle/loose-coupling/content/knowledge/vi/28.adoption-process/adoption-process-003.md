# Chọn ranh giới phù hợp với tính gắn kết của trách nhiệm

Bài học này thuộc module SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING, trong chương **Quy trình áp dụng**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này trình bày cách chọn ranh giới class, package, module và service dựa trên tính gắn kết của trách nhiệm: những dữ liệu, quy tắc và quyết định nào nên nằm cùng nhau để thay đổi có thể được thực hiện trong phạm vi nhỏ, dễ hiểu và có thể kiểm thử.

## 1. Ranh giới trách nhiệm giải quyết vấn đề gì?

Khi một hệ thống lớn dần, code thường được chia thành class, package, module hoặc service. Việc chia thư mục hay tách repository tự nó không tạo ra ranh giới thiết kế tốt. Ranh giới tốt phải cho biết:

- Thành phần chịu trách nhiệm về quyết định nghiệp vụ nào.
- Dữ liệu và invariant nào thuộc quyền sở hữu của thành phần.
- Những thao tác nào được phép thực hiện từ bên ngoài.
- Thay đổi nào có thể được giữ bên trong mà không buộc consumer sửa theo.
- Các thành phần cộng tác với nhau qua contract nào.

Nếu các chức năng luôn thay đổi cùng nhau nhưng bị đặt ở nhiều module, một thay đổi nhỏ có thể cần sửa nhiều nơi. Nếu những trách nhiệm thay đổi độc lập bị gom vào cùng một module, module đó sẽ có nhiều lý do thay đổi và dễ tạo side effect ngoài dự kiến.

Mục tiêu là đặt những thứ có lý do thay đổi cùng nhau trong một ranh giới, đồng thời giữ các trách nhiệm có lý do thay đổi khác nhau ở những ranh giới rõ ràng.

## 2. Cohesion là gì?

Cohesion (tính gắn kết) mô tả mức độ các phần tử bên trong một thành phần cùng phục vụ một mục đích có ý nghĩa. Một module có cohesion tốt có thể được giải thích bằng một trách nhiệm hoặc một capability tương đối rõ ràng.

Ví dụ, module Order Lifecycle có thể sở hữu:

- Tạo đơn hàng.
- Kiểm tra trạng thái hợp lệ trước khi xác nhận.
- Chuyển trạng thái từ Draft sang Placed hoặc Cancelled.
- Bảo vệ invariant về tổng tiền và trạng thái đơn.

Các thao tác này cùng phục vụ vòng đời đơn hàng. Trong khi đó, gửi email marketing, tạo báo cáo tài chính và đồng bộ danh mục sản phẩm có thể có lý do thay đổi khác nhau dù chúng đều được kích hoạt sau khi đơn hàng được tạo.

Cohesion không chỉ là các hàm cùng nằm trong một file hoặc cùng truy cập một bảng. Cần xem chúng có cùng ngôn ngữ nghiệp vụ, cùng dữ liệu sở hữu, cùng invariant và thường thay đổi cùng nhau hay không.

## 3. Cohesion và coupling bổ trợ cho nhau

Cohesion xem xét quan hệ bên trong một thành phần; coupling xem xét sự phụ thuộc giữa các thành phần.

| Thiết kế | Cohesion bên trong | Coupling bên ngoài | Hệ quả |
| --- | --- | --- | --- |
| Trách nhiệm liên quan nằm cùng nhau, contract hẹp | Cao | Thấp hoặc được kiểm soát | Thay đổi thường khu trú trong module |
| Trách nhiệm không liên quan bị gom chung | Thấp | Có thể cao do nhiều consumer dùng chung module | Một thay đổi dễ ảnh hưởng nhiều caller |
| Một trách nhiệm bị xé qua nhiều module | Thấp ở từng phần | Cao | Một quy tắc cần phối hợp nhiều nơi |
| Module gắn kết nhưng công khai nhiều chi tiết | Cao | Cao | Bên trong rõ ràng nhưng consumer vẫn phụ thuộc implementation |

Thiết kế tốt thường tìm cách tăng cohesion và giảm coupling không cần thiết. Tuy nhiên, không nên tối đa hóa một chỉ số bằng mọi giá. Một module có thể cần cộng tác với một số module khác để hoàn thành capability của nó; điều quan trọng là contract và ownership rõ ràng.

## 4. Xác định trách nhiệm bằng lý do thay đổi

Một cách thực tế để xác định cohesion là hỏi: điều gì khiến phần code này phải thay đổi?

Ví dụ trong một hệ thống thương mại:

- Chính sách giá thay đổi khi quy định khuyến mãi hoặc cách tính chiết khấu đổi.
- Quy trình giao hàng thay đổi khi nhà vận chuyển, vùng phục vụ hoặc cách theo dõi đổi.
- Chính sách thuế thay đổi khi quy định thuế hoặc cách làm tròn đổi.
- Quy tắc vòng đời đơn hàng thay đổi khi nghiệp vụ cho phép hoặc cấm một chuyển trạng thái.
- Email template thay đổi khi nội dung giao tiếp hoặc nhận diện thương hiệu đổi.

Nếu một class chứa tất cả các quyết định này, nó có nhiều lý do thay đổi độc lập. Khi thay một email template, không nên phải kiểm thử lại toàn bộ logic tính thuế chỉ vì hai trách nhiệm cùng nằm trong một class.

Ngược lại, không nên tách một quy tắc thành nhiều module chỉ vì có thể đặt tên cho nhiều class. Nếu các quyết định luôn phải được thay đổi và kiểm thử cùng nhau để giữ một invariant, chúng có thể thuộc cùng một boundary.

## 5. Dùng dữ liệu, hành vi và invariant để tìm ranh giới

Khi xem xét một nhóm chức năng, hãy tìm ba mối liên hệ:

1. **Dữ liệu:** các thao tác có cùng sở hữu hoặc đọc/ghi cùng một nhóm dữ liệu nghiệp vụ không?
2. **Hành vi:** các thao tác có cùng thực thi một capability hoặc một vòng đời không?
3. **Invariant:** có quy tắc nào yêu cầu các thay đổi phải được bảo vệ cùng nhau không?

Ví dụ, thay đổi trạng thái đơn hàng và ghi thời điểm xác nhận có thể phải xảy ra cùng transaction để tránh trạng thái đã xác nhận nhưng thiếu timestamp. Hai thao tác này nên nằm trong cùng boundary nghiệp vụ hoặc cùng một use case có quyền sở hữu invariant.

Ngược lại, gửi email xác nhận thường không phải invariant của transaction tạo đơn. Đơn hàng có thể đã được tạo hợp lệ dù email provider tạm thời không hoạt động. Việc gửi thông báo có thể được xử lý qua event/outbox riêng.

Đừng lấy việc hai chức năng cùng dùng một bảng làm bằng chứng duy nhất rằng chúng phải ở cùng module. Cần xác định ai sở hữu dữ liệu và ai có quyền thay đổi invariant.

## 6. Ví dụ một module có trách nhiệm quá rộng

Một class OrderService có thể bắt đầu đơn giản rồi dần tích lũy:

~~~java
public class OrderService {
    public Order placeOrder(PlaceOrderRequest request) {
        // Validate customer and order lines.
        // Calculate discounts and tax.
        // Reserve inventory.
        // Authorize payment.
        // Persist order.
        // Create shipment.
        // Send confirmation email.
        // Update analytics.
        return null;
    }

    public void calculateMonthlyRevenue() {
        // Reporting logic.
    }

    public void sendMarketingCampaign() {
        // Marketing communication.
    }
}
~~~

Class này chứa logic vòng đời đơn hàng, giá, kho, thanh toán, giao vận, thông báo, báo cáo và marketing. Những trách nhiệm đó có thể thay đổi theo các lịch khác nhau và có các failure semantics khác nhau.

Hệ quả:

- Một thay đổi về email có thể buộc build và test module xử lý đơn hàng.
- Một thay đổi về cách tính báo cáo có thể làm class nghiệp vụ lớn hơn dù không liên quan đến đặt hàng.
- Test cần nhiều dependency hơn để kiểm tra một quy tắc nhỏ.
- Nhiều nhóm có thể cùng sửa một class và tạo conflict.
- Caller khó biết phương thức nào là capability cốt lõi và phương thức nào chỉ là tiện ích.

Đây là dấu hiệu module đang được nhóm theo lịch sử phát triển hoặc theo danh từ chung, thay vì theo tính gắn kết của trách nhiệm.

## 7. Chia theo capability, không chia máy móc theo động từ

Tách mỗi phương thức thành một service riêng không tự động tạo cohesion. Ví dụ PlaceOrderService, ValidateOrderService, CalculateOrderService và SaveOrderService có thể tạo thành một chuỗi class nhỏ nhưng vẫn buộc caller điều phối mọi bước.

Hãy nhóm theo capability có ý nghĩa và giữ orchestration ở nơi sở hữu use case:

~~~java
public final class PlaceOrder {
    private final OrderRepository orders;
    private final PricingPolicy pricing;
    private final InventoryReservation inventory;

    public PlaceOrder(
        OrderRepository orders,
        PricingPolicy pricing,
        InventoryReservation inventory
    ) {
        this.orders = orders;
        this.pricing = pricing;
        this.inventory = inventory;
    }

    public OrderId execute(PlaceOrderCommand command) {
        // Validate command and coordinate the order placement use case.
        // Domain invariants stay with the Order aggregate.
        return placeAccordingToBusinessRules(command);
    }
}
~~~

Trong ví dụ, PlaceOrder là một use case có trách nhiệm điều phối. PricingPolicy và InventoryReservation là collaborator thể hiện capability riêng. Order aggregate giữ các invariant thuộc vòng đời đơn hàng. Không cần tách thêm class cho từng dòng code nếu chúng không có trách nhiệm hoặc lý do thay đổi độc lập.

## 8. Phân biệt layer với responsibility boundary

Layer thường được chia theo loại kỹ thuật:

- Presentation/API.
- Application/use case.
- Domain.
- Infrastructure.

Các layer giúp kiểm soát hướng phụ thuộc, nhưng không tự xác định cohesion nghiệp vụ. Một package infrastructure có thể chứa adapter của nhiều capability khác nhau; một domain layer có thể có nhiều bounded context hoặc module.

Ví dụ, việc tất cả repository implementation nằm trong package infrastructure không có nghĩa chúng phải cùng một module. Có thể tổ chức theo feature/capability để code của Order không phụ thuộc implementation của Marketing.

Layer trả lời câu hỏi code thuộc loại gì và được phép phụ thuộc vào đâu. Responsibility boundary trả lời câu hỏi thành phần sở hữu quyết định nghiệp vụ nào và thay đổi nào nên được khu trú ở đó.

## 9. Chọn ranh giới class và object

Ở cấp class, cohesion thường thể hiện qua việc các field và method cùng phục vụ một trách nhiệm.

Dấu hiệu class có cohesion thấp:

- Nhiều nhóm method sử dụng các nhóm field không giao nhau.
- Một số method chỉ có ý nghĩa trong một vài trạng thái hoặc nhánh điều kiện.
- Class có nhiều constructor hoặc cấu hình tùy chọn cho các nhóm chức năng khác nhau.
- Tên class phải dùng các từ chung chung như Manager, Helper hoặc Util vì khó diễn đạt trách nhiệm.
- Thay đổi một nhóm method thường không liên quan đến các method còn lại.

Ví dụ, CustomerProfile có thể sở hữu thông tin hồ sơ và quy tắc cập nhật hồ sơ. Việc gửi chiến dịch marketing cho khách hàng nên được điều phối bởi capability Marketing, sử dụng một contract cần thiết để lấy thông tin liên hệ.

Không nên tách class chỉ vì một method có vài dòng. Một method nhỏ có thể là phần tự nhiên của invariant hoặc abstraction mà class đang sở hữu.

## 10. Chọn ranh giới package và module

Ở cấp package/module, hãy xem các class có cần thay đổi, build, version và kiểm thử cùng nhau không.

Một module có cohesion tốt thường có:

- API công khai nhỏ, thể hiện capability của module.
- Implementation nội bộ được encapsulate.
- Dữ liệu và invariant có owner rõ ràng.
- Test tập trung vào hành vi mà module cam kết.
- Consumer không cần import class nội bộ để sử dụng capability.
- Thay đổi implementation không làm consumer phụ thuộc vào cấu trúc thư mục.

Một package có nhiều class không nhất thiết thiếu cohesion. Ngược lại, một package chỉ có hai class cũng có thể có boundary sai nếu chúng thuộc hai lý do thay đổi khác nhau.

Hãy đánh giá theo contract và luồng thay đổi, không theo số lượng file.

## 11. Chọn ranh giới service và bounded context

Khi cân nhắc tách deployable service, cần thận trọng hơn vì chi phí giao tiếp mạng, vận hành, quan sát, bảo mật và nhất quán dữ liệu tăng lên.

Bounded context trong Domain-Driven Design là ranh giới nơi một mô hình và ngôn ngữ nghiệp vụ có ý nghĩa nhất quán. Một từ như Customer có thể mang ý nghĩa khác nhau trong Sales, Billing và Support. Không nên ép các context dùng chung một model chỉ vì cùng gọi đối tượng đó là Customer.

Một service có thể phù hợp với một bounded context hoặc một capability có ownership rõ. Nhưng không có quy tắc rằng mỗi bounded context bắt buộc là một microservice. Context có thể là module trong cùng ứng dụng khi nhu cầu triển khai độc lập chưa đủ mạnh.

Trước khi tách service, cần trả lời:

- Ai sở hữu dữ liệu và quyết định nghiệp vụ?
- Có thể triển khai và vận hành độc lập không?
- Các thay đổi có thường xuyên cần transaction xuyên service không?
- Contract giữa hai bên có ổn định và đủ nhỏ không?
- Có đội ngũ chịu trách nhiệm rõ cho service không?
- Chi phí latency, retry, observability và incident có được chấp nhận không?

## 12. Giữ invariant cùng nơi sở hữu dữ liệu

Một quy tắc quan trọng khi chọn boundary là đặt hành vi bảo vệ invariant gần dữ liệu được bảo vệ.

Ví dụ, Order aggregate có thể bảo đảm:

- Không xác nhận đơn hàng rỗng.
- Không chuyển từ Cancelled sang Shipped.
- Tổng tiền phù hợp với các dòng hàng và chính sách đã áp dụng tại thời điểm đặt.
- Chỉ cho phép các chuyển trạng thái hợp lệ.

Nếu các invariant này bị phân tán qua nhiều service và mỗi service cập nhật database riêng, hệ thống cần giao thức phối hợp để tránh trạng thái mâu thuẫn. Khi đó một thay đổi nhỏ có thể cần nhiều transaction và compensation.

Không có nghĩa mọi dữ liệu liên quan phải nằm trong một aggregate lớn. Chỉ giữ cùng boundary những invariant cần được bảo vệ nguyên tử. Những quy trình dài qua nhiều owner có thể được mô hình hóa thành saga hoặc workflow với trạng thái và compensation rõ ràng.

## 13. Cohesion theo dữ liệu không đồng nghĩa với shared database

Hai module cùng đọc một bảng không nhất thiết có cohesion tốt nếu chúng sở hữu hai quy tắc nghiệp vụ khác nhau. Ngược lại, một capability có thể phối hợp nhiều bảng nhưng vẫn có cohesion cao vì các bảng phục vụ cùng một invariant.

Rủi ro xuất hiện khi nhiều module cùng ghi trực tiếp vào bảng của nhau:

- Không rõ module nào sở hữu schema và migration.
- Một thay đổi column làm nhiều consumer phải cập nhật.
- Business rule có thể bị bypass bởi code ghi trực tiếp.
- Transaction và locking trở thành phụ thuộc ngầm.
- Test khó xác định module nào chịu trách nhiệm cho dữ liệu sai.

Hãy xác định data ownership. Module sở hữu dữ liệu cung cấp operation hoặc contract để module khác yêu cầu thay đổi. Consumer có thể nhận read model, event hoặc API phù hợp mà không tự sửa bảng nội bộ của provider.

## 14. Đánh giá cohesion bằng lịch sử thay đổi

Code structure cho thấy quan hệ tĩnh; lịch sử Git cho thấy các file thường thay đổi cùng nhau.

Một cách kiểm tra thực tế:

1. Chọn một khoảng thời gian hoặc nhóm release đại diện.
2. Nhóm file theo capability/module.
3. Xem các commit thay đổi từng nhóm file.
4. Tìm file hoặc nhóm file thường xuyên phải sửa cùng nhau.
5. Xác định chúng có cùng lý do nghiệp vụ hay chỉ tình cờ nằm trong một feature lớn.
6. Kiểm tra những thay đổi buộc sửa nhiều module và lý do phụ thuộc.

Nếu OrderPolicy, OrderState và OrderRepository thường thay đổi cùng nhau vì quy tắc vòng đời đơn hàng, đó là tín hiệu chúng có thể thuộc cùng một capability. Nếu EmailTemplate thường đổi độc lập và không làm thay đổi quy tắc đơn hàng, việc nó nằm trong module Order có thể là dấu hiệu boundary quá rộng.

Co-change là bằng chứng tương quan, không phải chứng minh nhân quả. Một commit lớn có thể sửa nhiều file vì refactor hoặc format. Cần đọc lý do thay đổi và xác minh với người hiểu domain.

## 15. Dùng metric như tín hiệu, không dùng như mục tiêu

Một số metric có thể hỗ trợ đánh giá:

| Metric | Gợi ý quan sát | Giới hạn |
| --- | --- | --- |
| Fan-in | Bao nhiêu module phụ thuộc vào module này | Fan-in cao có thể là capability nền tảng ổn định |
| Fan-out | Module cần bao nhiêu dependency trực tiếp | Dependency có thể nhỏ và contract ổn định |
| Transitive dependency count | Mạng lưới phụ thuộc mà module phải biết | Không phản ánh mức contract exposure |
| Co-change frequency | Các file/module thường thay đổi cùng nhau | Có thể bị nhiễu bởi commit lớn |
| Change failure propagation | Thay đổi ở module này làm consumer khác lỗi bao nhiêu lần | Cần phân loại lỗi và thay đổi thực tế |
| LCOM | Các method có chia sẻ field hay không | Chỉ đo một khía cạnh cấu trúc, không hiểu ý nghĩa nghiệp vụ |

LCOM (Lack of Cohesion of Methods) có nhiều biến thể công thức. Kết quả phụ thuộc cách định nghĩa method, field, access và inheritance. Một class domain có nhiều method không trực tiếp dùng cùng field vẫn có thể cohesive vì chúng cùng bảo vệ một invariant. Không nên đặt ngưỡng LCOM duy nhất làm tiêu chí tự động tách class.

Hãy dùng metric để tìm nơi cần xem xét, sau đó đánh giá contract, ownership, invariants và lịch sử thay đổi.

## 16. Ranh giới tốt làm giảm phạm vi thay đổi

Một cách đánh giá boundary là thử một số thay đổi giả định:

- Đổi database adapter của Order, consumer nào phải sửa?
- Đổi chính sách giảm giá, module nào bị ảnh hưởng?
- Thay nhà vận chuyển, có phải thay domain model Order không?
- Đổi email provider, có phải build lại module tính giá không?
- Thay cách lưu audit, có ảnh hưởng use case đặt hàng không?

Nếu thay đổi một implementation buộc sửa nhiều consumer dù contract không đổi, có thể có rò rỉ implementation hoặc dependency direction chưa đúng.

Nếu một thay đổi nghiệp vụ thật sự làm nhiều capability phải thay đổi cùng nhau, có thể boundary đang chia nhỏ một invariant chung. Không phải mọi thay đổi nhiều file đều là coupling xấu; cần phân biệt thay đổi kỹ thuật với thay đổi business rule.

## 17. Ví dụ phân ranh giới cho hệ thống bán hàng

Một hệ thống có thể bắt đầu với các capability:

| Capability | Trách nhiệm sở hữu | Dữ liệu/invariant tiêu biểu |
| --- | --- | --- |
| Catalog | Mô tả sản phẩm và trạng thái khả dụng để bán | Product identity, attributes, publication |
| Pricing | Tính giá và áp dụng chính sách giá | Price rules, discount eligibility, rounding |
| Ordering | Quản lý vòng đời đơn hàng | Order state, order lines, placement rules |
| Inventory | Giữ và giải phóng tồn kho | Available quantity, reservation state |
| Payment | Theo dõi authorization/capture/refund | Payment state, provider reference |
| Fulfillment | Điều phối đóng gói và giao hàng | Shipment state, tracking reference |
| Notification | Chuyển thông điệp đến người nhận | Delivery request, channel preference |

Không nhất thiết mỗi capability phải là một microservice. Ban đầu chúng có thể là module độc lập trong một ứng dụng. Khi có nhu cầu triển khai, scale hoặc ownership riêng, một số module mới được tách ra service.

Điều quan trọng là capability có owner và contract rõ trước khi quyết định nơi deploy.

## 18. Khi nào nên gộp hai trách nhiệm?

Hai nhóm chức năng có thể nên ở cùng boundary khi:

- Chúng cùng bảo vệ một invariant cần atomicity.
- Chúng có cùng ngôn ngữ nghiệp vụ và cùng owner.
- Hầu hết thay đổi ở nhóm này luôn cần thay đổi nhóm kia.
- Việc tách tạo nhiều lời gọi qua mạng hoặc transaction phân tán mà không mang lại quyền sở hữu rõ hơn.
- Một nhóm không có ý nghĩa độc lập với nhóm còn lại.
- Contract giữa hai nhóm sẽ chỉ là bản sao của model nội bộ.

Ví dụ, kiểm tra điều kiện chuyển trạng thái và cập nhật trạng thái Order thường nên nằm trong cùng aggregate hoặc use case sở hữu vòng đời đơn hàng. Tách chúng thành hai service từ xa có thể tạo một khoảng trống giữa check và update.

## 19. Khi nào nên tách hai trách nhiệm?

Tách boundary có thể phù hợp khi:

- Các trách nhiệm có lý do thay đổi khác nhau.
- Một nhóm có thể được tái sử dụng hoặc thay thế độc lập.
- Một nhóm có dữ liệu và invariant riêng.
- Nhóm có security boundary hoặc quyền sở hữu khác.
- Nhóm có yêu cầu scale, availability hoặc deployment riêng.
- Contract có thể ổn định và đủ nhỏ.
- Lợi ích độc lập lớn hơn chi phí giao tiếp và vận hành.

Ví dụ, Notification có thể thay SMTP provider hoặc template mà không thay đổi quy tắc tính giá. Nếu Notification sở hữu retry, delivery status và channel preference riêng, nó có thể là module riêng. Tách thành service riêng chỉ khi nhu cầu vận hành/ownership chứng minh lợi ích đó.

## 20. Tránh phân rã quá mức

Over-decomposition xảy ra khi hệ thống bị chia thành quá nhiều module hoặc service nhỏ mà mỗi phần không có trách nhiệm đủ độc lập.

Dấu hiệu:

- Một use case đơn giản phải gọi qua nhiều service.
- Các service luôn được triển khai cùng nhau.
- Một thay đổi contract buộc cập nhật tất cả service.
- Nhiều service cùng ghi một database hoặc cùng sở hữu một entity.
- Mỗi module chỉ chuyển tiếp lời gọi mà không bảo vệ invariant hay cung cấp capability.
- Chi phí tracing, retry, versioning và vận hành lớn hơn lợi ích tách biệt.

Nếu hai thành phần luôn thay đổi cùng nhau và không có lý do độc lập, có thể chúng đang bị tách quá sớm. Hãy cân nhắc giữ chúng trong cùng process/module với interface nội bộ rõ ràng.

## 21. Tránh gom quá nhiều trách nhiệm

Under-decomposition xảy ra khi một module trở thành nơi chứa nhiều capability không liên quan vì thuận tiện hoặc do lịch sử.

Dấu hiệu:

- Class hoặc package có nhiều nhóm method không chia sẻ dữ liệu/quy tắc.
- Một thay đổi nhỏ thường xuyên ảnh hưởng nhiều team.
- Module cần dependency vào nhiều framework/provider khác nhau.
- Test setup rất lớn dù chỉ kiểm tra một hành vi nhỏ.
- API công khai quá rộng và có nhiều caller chỉ dùng một phần.
- Một số phần cần scale hoặc security policy khác nhau.

Không cần tách ngay thành service. Có thể bắt đầu bằng package boundary, module nội bộ, port/adapters và data ownership. Chỉ chuyển boundary thành process riêng khi có lý do triển khai độc lập.

## 22. Team ownership là tín hiệu bổ sung

Ranh giới phần mềm thường dễ duy trì hơn khi có owner rõ. Một capability có thể được một team chịu trách nhiệm về contract, dữ liệu, vận hành và thay đổi.

Nếu nhiều team cùng sửa một module lớn, thay đổi có thể chồng chéo và quyết định ownership khó rõ. Ngược lại, chia service theo team mà không có cohesion nghiệp vụ có thể tạo boundary giả và tăng giao tiếp tổ chức.

Hãy dùng team ownership như một tín hiệu bổ sung sau khi hiểu domain và invariant. Không nên chia module chỉ để mỗi team có một repository riêng.

## 23. Quy trình chọn boundary từ trách nhiệm thực tế

Một quy trình thực hành:

1. **Liệt kê use case:** ghi những hành động và quyết định mà hệ thống cần hỗ trợ.
2. **Nhóm theo ngôn ngữ nghiệp vụ:** tìm các khái niệm và quy tắc cùng thuộc một capability.
3. **Xác định data ownership:** ai là nguồn dữ liệu chuẩn và ai có quyền thay đổi?
4. **Ghi invariant:** quy tắc nào cần được bảo vệ trong cùng transaction hoặc aggregate?
5. **Tìm lý do thay đổi:** nhóm chức năng nào thường đổi vì cùng một quyết định?
6. **Vẽ dependency graph:** xác định consumer, provider, chiều phụ thuộc và contract bị lộ.
7. **Đánh giá cohesion/coupling:** dùng code review, co-change và metric như tín hiệu.
8. **Chọn mức boundary:** class, package, module trong process hay deployable service.
9. **Định nghĩa public contract:** chỉ công khai capability mà consumer cần.
10. **Thiết kế test boundary:** business tests, contract tests và adapter integration tests.
11. **Thử một thay đổi đại diện:** kiểm tra phạm vi code cần sửa khi implementation hoặc policy đổi.
12. **Quan sát sau refactor:** theo dõi co-change, build impact, incident và thời gian hoàn thành thay đổi.

Không cần hoàn thành toàn bộ sơ đồ kiến trúc trước khi bắt đầu. Chọn một vùng có pain point rõ, xác định boundary nhỏ nhất có ý nghĩa rồi kiểm chứng bằng thay đổi thực tế.

## 24. Ví dụ quy trình: tách Notification khỏi Ordering

Giả sử module Ordering đang trực tiếp gọi SMTP client sau khi tạo đơn. Việc đổi email provider thường xuyên buộc team Ordering sửa code và test.

Có thể thực hiện:

1. Xác định capability Ordering sở hữu: tạo đơn và quản lý trạng thái đơn.
2. Xác định Notification sở hữu: channel, template, delivery attempt và retry.
3. Định nghĩa event OrderPlaced hoặc port NotificationRequest theo contract cần thiết.
4. Ghi event/outbox trong transaction tạo đơn nếu không được mất thông báo.
5. Notification consumer nhận event, kiểm tra idempotency và tạo delivery request.
6. SMTP/HTTP provider được encapsulate trong adapter của Notification.
7. Kiểm thử Ordering độc lập với provider; contract/integration test bảo vệ Notification adapter.
8. Đo xem thay đổi template/provider còn yêu cầu sửa Ordering hay không.

Nếu notification chỉ là một hàm thuần trong cùng module và không có lý do thay đổi độc lập, không cần tách thành service. Ranh giới có thể bắt đầu bằng module hoặc package.

## 25. Refactor boundary an toàn

Khi chuyển trách nhiệm giữa các module:

- Viết characterization tests cho hành vi hiện tại.
- Xác định dữ liệu và invariant thuộc owner nào.
- Tạo API/port công khai trước khi chuyển caller.
- Chuyển implementation theo từng bước nhỏ.
- Tránh để hai module cùng ghi một nguồn dữ liệu trong giai đoạn chuyển đổi nếu không có quy tắc đồng bộ rõ.
- Dùng adapter tương thích tạm thời nếu nhiều caller chưa thể chuyển cùng lúc.
- Cập nhật contract tests và integration tests.
- Xóa đường truy cập nội bộ cũ khi không còn consumer.
- Theo dõi logs, metrics và lỗi ở boundary mới.

Không nên đổi tên package hoặc di chuyển file rồi gọi đó là refactor boundary nếu ownership, contract và dependency direction vẫn giữ nguyên.

## 26. Kiểm thử cohesion và ranh giới

Test nên phản ánh trách nhiệm của boundary:

| Loại test | Điều cần xác minh |
| --- | --- |
| Domain test | Invariant và quy tắc thuộc domain được bảo vệ |
| Use case test | Capability được điều phối đúng qua các port |
| Contract test | Consumer và provider hiểu cùng semantics |
| Adapter integration test | Mapping, protocol, persistence và lỗi kỹ thuật đúng |
| Architecture test | Hướng phụ thuộc giữa module tuân theo boundary |
| End-to-end test | Luồng quan trọng hoạt động sau khi lắp ghép |

Architecture test có thể ngăn module Ordering import trực tiếp class nội bộ của Notification hoặc module Catalog. Nhưng test cấu trúc không thể tự chứng minh cohesion nghiệp vụ; cần kết hợp review và lịch sử thay đổi.

Không nên chỉ viết test cho từng method riêng lẻ rồi kết luận boundary tốt. Test cần chứng minh contract và invariant mà module sở hữu.

## 27. Anti-pattern thường gặp

**Chia theo số lượng class:** một class cho mỗi method làm object graph phức tạp mà không tạo ownership. Chia theo capability và lý do thay đổi.

**Gom theo danh từ chung:** tất cả thứ liên quan Order vào một module dù có lý do thay đổi khác nhau. Phân tích vòng đời, pricing, fulfillment và notification riêng.

**Tách service theo team trước khi hiểu domain:** tạo boundary tổ chức không khớp invariant. Xác định ownership nghiệp vụ trước.

**Dùng shared database để giả vờ có boundary:** nhiều module ghi trực tiếp cùng bảng làm lộ schema và tạo coupling. Quy định data owner và contract truy cập.

**Tách invariant qua network call:** check ở service này rồi update ở service khác tạo race window. Giữ invariant trong owner hoặc dùng workflow/compensation có chủ đích.

**Dựa vào LCOM hoặc fan-out đơn lẻ:** metric không hiểu semantics. Kết hợp contract, co-change và domain review.

**Tạo interface cho mọi dependency:** abstraction thừa làm khó điều hướng code. Tạo port tại ranh giới có lý do thay đổi hoặc kiểm soát.

**Không đo sau refactor:** boundary mới có thể giảm coupling trong code nhưng tăng latency và chi phí vận hành. Đo thay đổi thực tế.

## 28. Checklist tự đánh giá

Trước khi chốt một ranh giới, hãy xác nhận:

- [ ] Có thể mô tả trách nhiệm của thành phần bằng một capability rõ ràng.
- [ ] Dữ liệu và invariant có owner cụ thể.
- [ ] Các hành vi bên trong có cùng ngôn ngữ và lý do thay đổi.
- [ ] Những quyết định thay đổi độc lập không bị gom chung vô cớ.
- [ ] Một invariant không bị chia qua nhiều boundary không cần thiết.
- [ ] Consumer chỉ phụ thuộc public contract cần thiết.
- [ ] Implementation và framework details được encapsulate.
- [ ] Dependency direction không tạo vòng hoặc phụ thuộc ngược ngoài ý muốn.
- [ ] Boundary được chọn ở mức class/package/module/service phù hợp.
- [ ] Chi phí network, transaction, deployment và observability đã được cân nhắc.
- [ ] Test bao phủ domain invariant, use case, contract và adapter.
- [ ] Co-change và metric được dùng như tín hiệu, không phải tiêu chí duy nhất.
- [ ] Có thể thay một implementation hoặc policy mà không sửa consumer không liên quan.
- [ ] Sau refactor có cách quan sát liệu phạm vi thay đổi có thực sự giảm không.

## 29. Kết luận

Ranh giới phù hợp được xác định bởi tính gắn kết của trách nhiệm: dữ liệu, hành vi, invariant và quyết định nào cần thuộc cùng một owner để thay đổi an toàn. Cohesion cao giúp một module có mục đích rõ; coupling thấp giúp consumer không phải biết chi tiết nội bộ. Hai yếu tố cần được đánh giá cùng nhau.

Hãy bắt đầu từ use case, ngôn ngữ nghiệp vụ, data ownership, invariant và lý do thay đổi. Dùng lịch sử co-change, dependency metrics và test architecture như bằng chứng hỗ trợ, không thay thế phán đoán domain. Chọn mức boundary nhỏ nhất có ý nghĩa: class, package, module trong process hoặc service độc lập tùy chi phí và nhu cầu thực tế. Một ranh giới tốt cho phép trách nhiệm thay đổi bên trong mà contract bên ngoài vẫn ổn định, qua đó giảm số thành phần phải phối hợp trong mỗi lần thay đổi.
