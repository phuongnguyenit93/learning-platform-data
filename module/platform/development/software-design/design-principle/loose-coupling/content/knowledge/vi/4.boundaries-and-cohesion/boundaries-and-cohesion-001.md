# Nhóm trách nhiệm có lý do thay đổi liên quan với nhau

## Mục tiêu

Một hệ thống dễ bảo trì cần có ranh giới thành phần hợp lý. Khi một quy tắc nghiệp vụ thay đổi, người phát triển nên tìm được nơi sở hữu quy tắc đó và sửa trong phạm vi có thể dự đoán. Nếu một lớp hoặc module gom nhiều trách nhiệm chỉ vì chúng cùng xuất hiện trong một luồng xử lý, một thay đổi nhỏ có thể kéo theo nhiều phần không liên quan.

Nguyên tắc **nhóm trách nhiệm có lý do thay đổi liên quan với nhau** giúp xác định mức độ gắn kết (cohesion) và ranh giới thành phần. Các trách nhiệm nên ở gần nhau khi chúng phục vụ cùng một chính sách, cùng bảo vệ một bất biến hoặc thường thay đổi vì cùng một nhu cầu. Những trách nhiệm thay đổi vì các chính sách, chủ sở hữu hoặc tác nhân khác nhau nên có ranh giới riêng, dù chúng có thể cộng tác trong cùng một quy trình.

Trong thiết kế liên kết lỏng, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Bài học này giải thích cách nhóm trách nhiệm theo lý do thay đổi, cách nhận ra nhóm quá rộng hoặc quá vụn, và cách kiểm tra ranh giới sau khi thiết kế.

Sau bài học, bạn có thể:

- Phân biệt gắn kết nội bộ với liên kết giữa các thành phần.
- Xác định trách nhiệm nào có cùng chính sách hoặc nguồn thay đổi.
- Tổ chức lớp và module quanh một nhóm trách nhiệm có ý nghĩa.
- Đánh giá ranh giới bằng kịch bản thay đổi, quyền sở hữu và kiểm thử.

## 1. Gắn kết là sự liên quan bên trong một thành phần

**Gắn kết (cohesion)** mô tả mức độ các phần tử bên trong một thành phần cùng phục vụ một mục đích có ý nghĩa. Một module có gắn kết tốt tập trung vào một nhóm trách nhiệm liên quan; dữ liệu, quy tắc và thao tác của nó cùng hỗ trợ mục đích đó.

**Liên kết (coupling)** mô tả mức độ một thành phần bị ràng buộc bởi thành phần khác. Nếu một module cần biết nhiều chi tiết nội bộ của module bên cạnh, thay đổi ở bên này dễ lan sang bên kia.

Hai khái niệm có liên quan nhưng trả lời hai câu hỏi khác nhau:

| Khái niệm | Câu hỏi cần đặt ra | Dấu hiệu thiết kế tốt |
|---|---|---|
| Gắn kết | Những trách nhiệm trong thành phần này có thuộc cùng một mục đích và lý do thay đổi không? | Quy tắc và dữ liệu liên quan được đặt gần nhau, dễ hiểu và có chủ sở hữu |
| Liên kết | Thành phần này cần biết bao nhiêu về thành phần cộng tác? | Hợp đồng rõ ràng, phụ thuộc có phạm vi và ít để lộ chi tiết triển khai |

Một module có thể gắn kết nội bộ tốt nhưng vẫn liên kết chặt với module khác nếu nó sử dụng trạng thái nội bộ hoặc kiểu dữ liệu riêng của module đó. Ngược lại, các module có thể giao tiếp qua interface nhỏ nhưng mỗi module vẫn kém gắn kết nếu bên trong gom những trách nhiệm không liên quan.

Thiết kế tốt thường tìm cách tăng gắn kết có ý nghĩa bên trong từng ranh giới và kiểm soát liên kết giữa các ranh giới. Không nên chỉ đếm số lớp, số interface hoặc số lời gọi để đánh giá hai thuộc tính này.

## 2. “Một lý do thay đổi” có nghĩa gì?

Nguyên tắc Single Responsibility Principle (SRP) thường được diễn đạt là một thành phần nên có một lý do để thay đổi. Cụm từ này không có nghĩa một lớp chỉ được có một phương thức, hoặc mọi thay đổi phải do một người duy nhất yêu cầu.

Một **lý do thay đổi** thường bắt nguồn từ một chính sách, quy tắc nghiệp vụ, nguồn quyết định hoặc nhóm tác nhân có cùng mối quan tâm. Ví dụ:

- Bộ phận tiếp thị thay đổi cách áp dụng mã khuyến mãi.
- Cơ quan quản lý thay đổi quy tắc thuế.
- Bộ phận vận hành kho thay đổi quy trình giữ hàng.
- Bộ phận chăm sóc khách hàng thay đổi nội dung thông báo.
- Đội nền tảng thay đổi cách ghi log hoặc cấu hình kết nối.

Các thay đổi có thể xảy ra trong cùng một luồng nghiệp vụ nhưng có lý do độc lập. Chẳng hạn, một đơn hàng có thể vừa cần tính giảm giá, tính thuế, giữ hàng, thu tiền và gửi email. Chúng cùng góp phần hoàn tất đơn hàng, nhưng chính sách giảm giá, thuế, kho, thanh toán và nội dung email có thể thay đổi theo những nguồn khác nhau.

Vì vậy, không nên gom tất cả vào một lớp chỉ vì chúng cùng được gọi trong use case “đặt hàng”. Cũng không nên tách mọi thao tác thành một lớp riêng. Cần tìm nhóm quy tắc có quan hệ nội tại, cùng bảo vệ một khái niệm hoặc cùng thay đổi vì một chính sách.

## 3. Nhận diện trách nhiệm nên được nhóm cùng nhau

Khi quyết định nhóm trách nhiệm, hãy xem xét một số tín hiệu sau.

### 3.1. Cùng phục vụ một chính sách hoặc mục đích

Các thao tác nên ở cùng một thành phần khi chúng cùng hiện thực một quy tắc hoặc khả năng nghiệp vụ. Ví dụ, xác định điều kiện áp dụng mã khuyến mãi, kiểm tra thời hạn khuyến mãi và tính số tiền giảm đều thuộc chính sách khuyến mãi.

Nếu quy tắc khuyến mãi thay đổi, người phát triển có thể cập nhật cùng một nơi và kiểm tra toàn bộ hành vi liên quan.

### 3.2. Cùng bảo vệ một bất biến

Một bất biến là điều kiện phải luôn đúng đối với trạng thái hoặc khái niệm nghiệp vụ. Ví dụ, tổng tiền đơn hàng phải được tính từ các dòng hàng hợp lệ, số lượng giữ hàng không được vượt tồn kho khả dụng, hoặc trạng thái đơn hàng chỉ được chuyển theo những bước hợp lệ.

Dữ liệu và thao tác duy trì bất biến nên được đặt cùng nhau. Nếu nhiều module có thể tự sửa trạng thái đó, quy tắc bị phân tán và khó bảo đảm.

### 3.3. Cùng một nguồn thay đổi hoặc quyền sở hữu

Nếu các thay đổi thường được quyết định bởi cùng một chính sách hoặc nhóm chủ sở hữu, đó là dấu hiệu trách nhiệm có thể thuộc cùng một ranh giới. Ngược lại, nếu hai nhóm có quyền quyết định độc lập và lịch thay đổi khác nhau, việc gom mã của họ vào một module chung có thể tạo ra phối hợp không cần thiết.

Quyền sở hữu không chỉ là tên nhóm. Hãy xác định ai có quyền thay đổi quy tắc, dữ liệu nào thuộc trách nhiệm của thành phần và ai bảo đảm hợp đồng với bên sử dụng.

### 3.4. Thay đổi thường cần được xem xét và kiểm thử cùng nhau

Nếu nhiều quy tắc luôn cần thay đổi đồng thời vì cùng một quyết định, chúng có thể thuộc cùng một nhóm trách nhiệm. Nếu một quy tắc thay đổi thường xuyên mà không cần sửa phần còn lại, ranh giới hiện tại có thể đang gom các chính sách khác nhau.

Đây là bằng chứng cần quan sát theo thời gian. Không nên chỉ dựa vào tên lớp hoặc một lần thay đổi đơn lẻ để kết luận kiến trúc đúng hay sai.

## 4. Ví dụ: một lớp quản lý đơn hàng ôm quá nhiều trách nhiệm

Giả sử ứng dụng ban đầu có lớp `OrderManager` vừa tính tiền, lưu đơn hàng, giữ hàng và gửi thông báo:

~~~java
class OrderManager {
    private final OrderRepository repository;
    private final InventoryClient inventory;
    private final MailClient mail;

    Receipt placeOrder(Order order) {
        // Quy tắc khuyến mãi
        Money discount = order.subtotal().multiply(0.10);
        Money total = order.subtotal().subtract(discount);

        // Ghi dữ liệu đơn hàng
        repository.save(order.withTotal(total));

        // Quy trình giữ hàng
        inventory.reserve(order.items());

        // Nội dung email
        mail.send(
            order.customerEmail(),
            "Đơn hàng đã được tiếp nhận",
            "Cảm ơn bạn đã mua hàng"
        );

        return Receipt.from(order, total);
    }
}
~~~

Lớp này có nhiều lý do thay đổi:

- Tiếp thị điều chỉnh chính sách khuyến mãi.
- Nhóm dữ liệu thay đổi cách lưu và truy vấn đơn hàng.
- Vận hành kho thay đổi quy tắc giữ hàng.
- Chăm sóc khách hàng thay đổi nội dung hoặc kênh thông báo.

Một thay đổi ở bất kỳ chính sách nào cũng có thể yêu cầu sửa và kiểm thử `OrderManager`. Lớp này còn phụ thuộc trực tiếp vào chi tiết của kho, email và lưu trữ. Nó vừa có gắn kết nội bộ thấp vừa có nhiều liên kết triển khai.

Vấn đề không phải lớp có bốn phương thức hay bốn trường. Vấn đề là nó sở hữu nhiều chính sách độc lập và trộn chúng trong cùng một nơi.

## 5. Nhóm theo lý do thay đổi và để use case điều phối

Có thể phân chia trách nhiệm thành các thành phần tập trung vào chính sách của chúng:

- `PromotionPolicy` sở hữu quy tắc khuyến mãi.
- `OrderRepository` sở hữu cách lưu và truy xuất đơn hàng.
- `InventoryPort` thể hiện khả năng giữ hàng mà nghiệp vụ đơn hàng cần.
- `NotificationPort` thể hiện khả năng gửi thông báo.
- `PlaceOrderService` điều phối use case đặt hàng và phối hợp các thành phần.

Ví dụ:

~~~java
interface PromotionPolicy {
    Money discountFor(OrderDraft order);
}

interface InventoryPort {
    ReservationResult reserve(OrderItems items);
}

interface NotificationPort {
    void orderAccepted(OrderConfirmation confirmation);
}

final class PlaceOrderService {
    private final PromotionPolicy promotions;
    private final InventoryPort inventory;
    private final OrderRepository orders;
    private final NotificationPort notifications;

    PlaceOrderService(
        PromotionPolicy promotions,
        InventoryPort inventory,
        OrderRepository orders,
        NotificationPort notifications
    ) {
        this.promotions = promotions;
        this.inventory = inventory;
        this.orders = orders;
        this.notifications = notifications;
    }

    Receipt place(OrderDraft draft) {
        Money discount = promotions.discountFor(draft);
        Order order = draft.confirmWithDiscount(discount);

        ReservationResult reservation = inventory.reserve(order.items());
        if (!reservation.accepted()) {
            throw new ReservationRejectedException();
        }

        orders.save(order);
        notifications.orderAccepted(
            OrderConfirmation.from(order, reservation.reference())
        );

        return Receipt.from(order);
    }
}
~~~

`PlaceOrderService` vẫn có trách nhiệm điều phối luồng đặt hàng. Nó không cần sở hữu cách tính khuyến mãi, cách giữ hàng, cách gửi email hoặc chi tiết lưu trữ. Những thành phần đó có hợp đồng riêng và có thể thay đổi triển khai độc lập trong giới hạn hợp đồng.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    U[Use case: PlaceOrderService]
    P[PromotionPolicy]
    I[InventoryPort]
    R[OrderRepository]
    N[NotificationPort]
    U --> P
    U --> I
    U --> R
    U --> N
~~~

Trong ứng dụng thực tế, các interface có thể được triển khai bởi adapter cụ thể. Ví dụ, `SqlOrderRepository`, `WarehouseInventoryAdapter` hoặc `EmailNotificationAdapter`. Dependency injection cung cấp các triển khai tại composition root. Use case phụ thuộc vào hợp đồng thể hiện nhu cầu của nó, còn adapter đóng gói chi tiết kỹ thuật. Đây là cách áp dụng **Dependency Inversion Principle (DIP)**: chính sách nghiệp vụ cấp cao và chi tiết triển khai cấp thấp cùng hướng đến abstraction phù hợp. DI là cơ chế cung cấp adapter cụ thể cho hợp đồng đó tại điểm khởi tạo; bản thân DI không thay thế việc thiết kế một hợp đồng có ý nghĩa.

Lưu ý rằng `PlaceOrderService` có thể cần phối hợp với nhiều thành phần vì đó là trách nhiệm của use case. Việc điều phối không tự động làm lớp kém gắn kết. Nó trở thành vấn đề khi lớp điều phối bắt đầu sở hữu quy tắc nội bộ của tất cả các thành phần hoặc biết quá nhiều chi tiết triển khai.

## 6. Không nhóm trách nhiệm chỉ vì chúng cùng xuất hiện trong một quy trình

Một luồng nghiệp vụ thường kết hợp nhiều chính sách. Quan hệ “được gọi cùng nhau” không đủ chứng minh hai trách nhiệm nên thuộc cùng một module.

Ví dụ, khi khách đặt hàng:

- Quy tắc giảm giá do tiếp thị quản lý.
- Quy tắc thuế do quy định pháp lý và thị trường chi phối.
- Quy tắc giữ hàng do vận hành kho quản lý.
- Quy tắc gửi email do chăm sóc khách hàng quản lý.

Tất cả có thể được điều phối bởi `PlaceOrderService`, nhưng không nhất thiết thuộc cùng một thành phần chính sách. Nếu thuế thay đổi vì quy định mới, không nên buộc nhóm khuyến mãi sửa hoặc phát hành lại chỉ vì hai quy tắc cùng nằm trong `PricingManager`.

Một cách tổ chức có thể là:

~~~java
interface DiscountPolicy {
    Money discountFor(OrderDraft order);
}

interface TaxPolicy {
    TaxAmount taxFor(TaxableOrder order);
}

final class OrderPricing {
    private final DiscountPolicy discounts;
    private final TaxPolicy taxes;

    OrderPricing(DiscountPolicy discounts, TaxPolicy taxes) {
        this.discounts = discounts;
        this.taxes = taxes;
    }

    PriceBreakdown calculate(OrderDraft order) {
        Money discount = discounts.discountFor(order);
        TaxableOrder taxable = order.afterDiscount(discount);
        TaxAmount tax = taxes.taxFor(taxable);

        return PriceBreakdown.of(discount, tax);
    }
}
~~~

`OrderPricing` có thể là một thành phần gắn kết nếu trách nhiệm của nó là phối hợp tính giá và tạo bảng phân rã giá. Các chính sách giảm giá và thuế vẫn có thể được triển khai riêng do chúng có nguồn thay đổi độc lập. Ranh giới hợp lý phụ thuộc vào cách nhóm sở hữu quy tắc, mức độ thay đổi và yêu cầu kiểm thử.

## 7. Tránh chia nhỏ quá mức

Chia một lớp lớn thành nhiều lớp nhỏ không tự động cải thiện thiết kế. Nếu mỗi phương thức được chuyển vào một lớp riêng nhưng tất cả các lớp luôn thay đổi cùng nhau, cần truyền nhiều đối tượng qua lại và không có hợp đồng có ý nghĩa, hệ thống có thể trở nên khó hiểu hơn.

Dấu hiệu phân chia quá vụn gồm:

- Một lớp chỉ chuyển tiếp lời gọi mà không bảo vệ quy tắc hoặc che giấu chi tiết nào.
- Các lớp luôn được sửa cùng nhau vì chúng thực hiện một chính sách duy nhất.
- Một thay đổi nhỏ yêu cầu cập nhật nhiều interface, factory và adapter.
- Dữ liệu phải đi qua nhiều tầng chỉ để thực hiện một thao tác đơn giản.
- Người đọc khó xác định nơi thực sự sở hữu bất biến hoặc quyết định nghiệp vụ.

Một abstraction đáng có khi nó biểu diễn một khả năng, chính sách hoặc ranh giới có ý nghĩa; có thể thay đổi hoặc kiểm thử độc lập; và giảm hiểu biết cần thiết giữa bên sử dụng với bên cung cấp. Nếu không có lợi ích đó, một lớp hoặc module đơn giản có thể là lựa chọn phù hợp.

## 8. Đánh giá ranh giới bằng kịch bản thay đổi

Không thể xác định nhóm trách nhiệm chỉ từ tên gọi. Hãy chọn các thay đổi có khả năng xảy ra và kiểm tra phạm vi ảnh hưởng.

| Kịch bản thay đổi | Nơi nên sở hữu trách nhiệm | Điều cần quan sát |
|---|---|---|
| Thay mức giảm giá theo chiến dịch | `PromotionPolicy` | Có phải sửa logic thuế, lưu trữ hoặc thông báo không? |
| Thay quy tắc thuế theo thị trường | `TaxPolicy` | Có thể kiểm tra riêng quy tắc thuế và hợp đồng giá không? |
| Thay cách lưu đơn hàng từ SQL sang kho khác | `OrderRepository`/adapter | Use case có phải biết chi tiết cơ sở dữ liệu không? |
| Thay nhà cung cấp giữ hàng | Adapter triển khai `InventoryPort` | Quy tắc đặt hàng có giữ nguyên khi hợp đồng không đổi không? |
| Thay nội dung email | Adapter hoặc chính sách thông báo | Có cần sửa quy tắc khuyến mãi hay giữ hàng không? |

Có thể thực hiện đánh giá theo trình tự:

1. Liệt kê các trách nhiệm hiện có và quy tắc mà mỗi trách nhiệm bảo vệ.
2. Xác định nguồn thay đổi: chính sách, nhóm chủ sở hữu, quy định bên ngoài hoặc chi tiết kỹ thuật.
3. Nhóm các trách nhiệm có cùng mục đích, cùng bất biến hoặc thường thay đổi theo cùng một quyết định.
4. Đặt ranh giới giữa những nhóm có lý do thay đổi độc lập.
5. Xác định hợp đồng tối thiểu mà các nhóm cần để cộng tác.
6. Kiểm tra một số kịch bản thay đổi để xem phạm vi sửa mã và phát hành có đúng như dự kiến không.
7. Điều chỉnh nếu một chính sách bị phân tán hoặc một module phải biết quá nhiều về module khác.

Một cách ghi nhận hữu ích cho mỗi thành phần:

| Câu hỏi | Nội dung cần xác định |
|---|---|
| Mục đích của thành phần là gì? | Một câu mô tả trách nhiệm chính |
| Quy tắc hoặc bất biến nào thuộc về nó? | Dữ liệu và hành vi mà thành phần phải bảo vệ |
| Ai quyết định thay đổi? | Tác nhân, chính sách hoặc nhóm sở hữu |
| Những thay đổi nào nên không ảnh hưởng đến nó? | Các kịch bản ngoài trách nhiệm |
| Hợp đồng với bên khác là gì? | API, interface, sự kiện hoặc kiểu dữ liệu |
| Có thể kiểm thử độc lập ở đâu? | Unit test và kiểm thử hợp đồng tại ranh giới |

## 9. Kiểm thử để bảo vệ nhóm trách nhiệm

Kiểm thử nên phản ánh ranh giới và lý do tồn tại của thành phần:

- **Unit test cho chính sách:** kiểm tra quy tắc khuyến mãi, thuế hoặc chuyển trạng thái đơn hàng mà không cần khởi tạo hệ thống bên ngoài.
- **Contract test cho adapter:** xác nhận adapter lưu trữ, kho hoặc thông báo tuân thủ hợp đồng được công bố.
- **Integration test:** kiểm tra cấu hình và giao tiếp thật với cơ sở dữ liệu, dịch vụ kho hoặc nhà cung cấp.
- **Kiểm thử luồng nghiệp vụ:** xác nhận `PlaceOrderService` phối hợp các kết quả theo đúng trình tự và xử lý thất bại phù hợp.

Nếu một thay đổi về nội dung email làm hỏng kiểm thử tính thuế, đó có thể là tín hiệu các trách nhiệm hoặc fixture kiểm thử đang bị trộn lẫn. Nếu thay adapter kho khiến toàn bộ unit test của chính sách đơn hàng phải thay đổi, use case có thể đang phụ thuộc vào chi tiết triển khai. Kiểm thử ranh giới giúp phát hiện nơi hợp đồng chưa đủ rõ.

Không nên mock mọi đối tượng. Hãy dùng bản giả lập tại những ranh giới cần kiểm soát, và kiểm thử tích hợp ở nơi cần xác nhận hành vi thật. Mục tiêu là kiểm tra trách nhiệm và hợp đồng, không phải tạo nhiều lớp mock nhất có thể.

## 10. Những sai lầm thường gặp

**Đồng nhất một trách nhiệm với một phương thức.** Một trách nhiệm có thể cần nhiều thao tác, kiểu dữ liệu và quy tắc phối hợp. Điều quan trọng là chúng cùng phục vụ một mục đích.

**Gom mọi thứ liên quan đến một danh từ.** Các lớp mang tên `Order`, `Customer` hoặc `Payment` không nhất thiết phải chứa mọi quy tắc liên quan đến danh từ đó. Hãy xem xét chính sách và nguồn thay đổi cụ thể.

**Gom theo trình tự gọi.** Các bước xuất hiện trong cùng use case có thể thuộc các chủ sở hữu và chính sách khác nhau. Use case điều phối chúng; mỗi thành phần vẫn sở hữu quy tắc riêng.

**Tách theo sơ đồ tổ chức một cách cứng nhắc.** Nhóm phát triển là một tín hiệu về quyền sở hữu, nhưng kiến trúc vẫn phải phản ánh mô hình nghiệp vụ và hợp đồng ổn định. Không nên tạo module chỉ để phản chiếu tên phòng ban nếu trách nhiệm không có ranh giới rõ.

**Tạo interface cho mọi lớp.** Interface hữu ích khi nó biểu diễn một hợp đồng cần bảo vệ hoặc một triển khai cần thay thế. Nếu chỉ thêm một tầng chuyển tiếp không có giá trị, chi phí bảo trì có thể tăng.

**Để quy tắc nghiệp vụ rải rác.** Nếu nhiều module tự tính cùng một chính sách hoặc cùng sửa một trạng thái, không có nơi nào thực sự sở hữu quy tắc. Hãy đưa dữ liệu và hành vi bảo vệ bất biến về đúng thành phần.

## Kết luận

Nhóm trách nhiệm tốt dựa trên mục đích, chính sách, bất biến và lý do thay đổi có liên quan. Các phần tử trong cùng một thành phần nên cùng phục vụ một trách nhiệm có ý nghĩa; các chính sách thay đổi độc lập cần hợp đồng và ranh giới phù hợp để giới hạn tác động dây chuyền. Hãy dùng kịch bản thay đổi thực tế, quyền sở hữu và kiểm thử ranh giới để đánh giá quyết định. Cách tổ chức này tạo ra thành phần có gắn kết tốt, cộng tác qua hợp đồng rõ ràng và dễ bảo trì khi triển khai thay đổi.
