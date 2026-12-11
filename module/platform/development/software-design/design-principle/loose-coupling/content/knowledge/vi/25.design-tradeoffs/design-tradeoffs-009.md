# Ưu tiên giảm liên kết tại những điểm thay đổi có rủi ro cao

Giảm liên kết giúp hệ thống dễ thay đổi và hạn chế tác động dây chuyền, nhưng mỗi ranh giới trừu tượng cũng có chi phí thiết kế, triển khai và bảo trì. Vì vậy, không nên phân bổ công sức đồng đều cho mọi phụ thuộc. Hãy ưu tiên những điểm mà thay đổi có khả năng xảy ra, gây hậu quả lớn hoặc lan rộng qua nhiều thành phần.

Trong thiết kế thành phần liên kết lỏng, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Encapsulation giữ chi tiết bên trong thành phần; Dependency Inversion giúp chính sách nghiệp vụ phụ thuộc vào hợp đồng ổn định; dependency injection cho phép chọn triển khai ở ranh giới khởi tạo. Bài học này trình bày cách xác định điểm cần ưu tiên, lựa chọn mức giảm liên kết phù hợp và kiểm chứng hiệu quả.

## 1. Vì sao cần ưu tiên theo rủi ro?

Một hệ thống thường có nhiều loại phụ thuộc: thư viện nội bộ, cơ sở dữ liệu, dịch vụ bên ngoài, định dạng sự kiện, cấu hình triển khai và quy tắc nghiệp vụ dùng chung. Mọi phụ thuộc đều có thể thay đổi, nhưng chi phí và hậu quả không giống nhau.

Ví dụ, thay một thư viện định dạng ngày ở một module nhỏ có thể chỉ cần sửa một vài dòng. Thay nhà cung cấp thanh toán có thể ảnh hưởng đến quy trình đặt hàng, đối soát, hoàn tiền, xử lý lỗi, kiểm thử tích hợp và vận hành. Nếu cả hai đều được trừu tượng hóa với cùng mức đầu tư, nhóm có thể tốn công ở nơi ít rủi ro trong khi điểm có hậu quả lớn vẫn kết nối chặt.

Một điểm thay đổi có rủi ro cao thường có một hoặc nhiều dấu hiệu:

- Thay đổi xảy ra thường xuyên hoặc phụ thuộc vào lộ trình của nhà cung cấp bên ngoài.
- Lỗi tại điểm đó ảnh hưởng đến tiền, dữ liệu quan trọng, quyền truy cập, tính sẵn sàng hoặc cam kết với khách hàng.
- Một thay đổi nhỏ có thể lan qua nhiều module, nhóm phát triển hoặc hệ thống triển khai độc lập.
- Hợp đồng dữ liệu hoặc giao thức chưa ổn định, khó dự đoán thay đổi tiếp theo.
- Khó kiểm thử đầy đủ, khó phát hiện lỗi hoặc khó quay lui khi triển khai.
- Một thành phần biết quá nhiều chi tiết của thành phần khác, khiến thay đổi phải sửa đồng thời nhiều nơi.

Ưu tiên giảm liên kết ở những nơi này giúp giới hạn phạm vi thay đổi, giảm số thành phần phải phối hợp và làm rõ nơi chịu trách nhiệm chuyển đổi giữa hợp đồng nội bộ với chi tiết bên ngoài.

## 2. Đánh giá rủi ro tại một điểm thay đổi

Trước khi thiết kế interface hay adapter, hãy mô tả thay đổi có thể xảy ra và hậu quả của nó. Có thể dùng bốn chiều đánh giá để so sánh tương đối giữa các điểm trong hệ thống.

| Chiều đánh giá | Câu hỏi cần trả lời | Dấu hiệu rủi ro tăng |
|---|---|---|
| Khả năng thay đổi | Thành phần hoặc hợp đồng này thay đổi thường xuyên đến đâu? | API bên ngoài đổi phiên bản, quy tắc nghiệp vụ đổi liên tục, nhiều yêu cầu thay đổi gần đây |
| Tác động nghiệp vụ | Nếu thay đổi sai hoặc lỗi, điều gì xảy ra? | Mất tiền, sai dữ liệu, gián đoạn dịch vụ, vi phạm cam kết hoặc ảnh hưởng nhiều khách hàng |
| Phạm vi lan truyền | Bao nhiêu thành phần phụ thuộc trực tiếp hoặc gián tiếp? | Nhiều module gọi chung một client, nhiều dịch vụ cùng đọc một schema, thay đổi cần phối hợp nhiều nhóm |
| Khả năng kiểm soát | Có thể phát hiện, kiểm thử và quay lui lỗi dễ đến đâu? | Thiếu môi trường thử nghiệm, hợp đồng không có kiểm thử, lỗi chỉ xuất hiện sau triển khai, rollback phức tạp |

Có thể chấm mỗi chiều từ 1 đến 5 để tạo một bảng xếp hạng nội bộ. Điểm 1 biểu thị mức thấp, điểm 5 biểu thị mức cao. Một cách sàng lọc đơn giản là:

\[
R = L \times I \times B
\]

Trong đó:

- \(L\): khả năng hoặc tần suất thay đổi.
- \(I\): mức độ ảnh hưởng nếu thay đổi gây lỗi.
- \(B\): độ rộng của phạm vi bị tác động.

Chỉ số này giúp so sánh tương đối giữa các điểm thay đổi trong cùng một hệ thống. Nó không phải xác suất thống kê, cũng không thay thế phân tích chuyên môn. Chiều khả năng kiểm soát được dùng để điều chỉnh thứ tự ưu tiên: nếu một điểm khó kiểm thử hoặc khó quay lui, cần nâng mức chú ý dù tích số không đứng đầu. Với rủi ro nghiêm trọng như mất dữ liệu, sai lệch giao dịch hoặc lộ thông tin, nhóm có thể đặt ngưỡng ưu tiên bắt buộc thay vì để điểm trung bình che khuất hậu quả.

Ví dụ bảng đánh giá ban đầu:

| Điểm thay đổi | L: thay đổi | I: ảnh hưởng | B: lan truyền | R = L × I × B | Nhận định |
|---|---:|---:|---:|---:|---|
| Nhà cung cấp thanh toán | 4 | 5 | 5 | 100 | Ưu tiên rất cao |
| Schema sự kiện đơn hàng dùng chung | 4 | 4 | 4 | 64 | Ưu tiên cao |
| Thư viện định dạng ngày ở một module | 2 | 1 | 1 | 2 | Có thể xử lý khi phát sinh |
| Mẫu email nội bộ | 3 | 2 | 2 | 12 | Ưu tiên vừa phải |

Các con số trên chỉ minh họa cách so sánh. Nhóm cần thống nhất thang điểm và dùng bằng chứng thực tế như lịch sử thay đổi, sự cố, số lượng consumer, thời gian khôi phục và kết quả kiểm thử. Không nên coi một điểm số là kết luận tự động về kiến trúc.

## 3. Lập bản đồ nơi thay đổi có thể lan tới

Rủi ro không chỉ nằm ở thành phần thường xuyên thay đổi. Nó còn phụ thuộc vào số lượng và mức độ gắn kết của các thành phần sử dụng nó. Trước khi chọn điểm giảm liên kết, hãy lần theo một thay đổi cụ thể:

1. Xác định nguồn thay đổi: nhà cung cấp, schema, thư viện, quy định nghiệp vụ hay cấu hình.
2. Tìm các thành phần gọi trực tiếp, đọc dữ liệu hoặc phụ thuộc vào hành vi của nguồn đó.
3. Tiếp tục lần theo các phụ thuộc gián tiếp, đặc biệt là các module dùng chung kiểu dữ liệu hoặc bảng dữ liệu.
4. Ghi nhận nơi chuyển đổi dữ liệu, xử lý lỗi và quyết định nghiệp vụ.
5. Đánh dấu các kiểm thử, quy trình triển khai và nhóm chịu trách nhiệm liên quan.

Một sơ đồ phụ thuộc có thể giúp thảo luận phạm vi:

```mermaid
flowchart LR
    A[Payment Adapter] -->|HTTP hoặc SDK| B[Nhà cung cấp thanh toán]
    A -. implements .-> C[Hợp đồng PaymentGateway]
    D[Payment Service] -->|depends on| C
    E[Order Service] --> D[Payment Service]
    F[Reconciliation] --> D
    G[Refund Workflow] --> D
    H[Application Configuration] --> A
```

Sơ đồ thể hiện hướng phụ thuộc ở mức khái niệm: adapter che giấu giao thức nhà cung cấp và thực hiện hợp đồng mà dịch vụ nghiệp vụ sử dụng. Khi nhà cung cấp đổi API, phần chuyển đổi chính nằm ở adapter. Các thành phần nghiệp vụ vẫn có thể cần thay đổi nếu chính sách thanh toán hoặc hợp đồng nội bộ thay đổi, nhưng không cần biết chi tiết giao thức của nhà cung cấp.

Khi lập bản đồ, đừng chỉ đếm số mũi tên. Một phụ thuộc đơn lẻ vào dữ liệu có ý nghĩa không rõ ràng có thể nguy hiểm hơn nhiều phụ thuộc vào một hợp đồng ổn định. Hãy ghi cả ý nghĩa của phụ thuộc, quyền sở hữu dữ liệu và giả định mà consumer đang dựa vào.

## 4. Chọn điểm giảm liên kết có giá trị cao

Sau khi đánh giá, hãy chọn một điểm có thể cô lập bằng một hợp đồng rõ ràng. Một số vị trí thường đáng xem xét:

| Điểm thay đổi | Vì sao có thể rủi ro cao | Ranh giới có thể cân nhắc |
|---|---|---|
| Dịch vụ bên ngoài như thanh toán, vận chuyển, định danh | API, giới hạn tốc độ, xác thực và cách biểu diễn lỗi do bên khác kiểm soát | Port/interface nội bộ và adapter cho từng nhà cung cấp |
| Schema sự kiện hoặc API được nhiều consumer sử dụng | Thay đổi cấu trúc có thể làm hỏng nhiều consumer triển khai độc lập | Hợp đồng phiên bản hóa, schema registry hoặc lớp chuyển đổi tương thích |
| Cơ sở dữ liệu dùng chung giữa nhiều module | Các module có thể phụ thuộc ngầm vào bảng và truy vấn của nhau | Quyền sở hữu dữ liệu, repository hoặc API truy cập theo miền |
| Quy tắc nghiệp vụ hay thay đổi | Nhiều thành phần có thể sao chép cùng một quy tắc | Thành phần miền sở hữu quy tắc và hợp đồng truy vấn/ra lệnh rõ ràng |
| Hệ thống cũ khó thay thế | Giao diện cũ và hành vi đặc thù có thể rò vào mã mới | Anti-corruption layer hoặc adapter chuyển đổi mô hình |

Không phải mọi vị trí đều cần cùng một kỹ thuật. Nếu rủi ro đến từ giao thức nhà cung cấp, adapter thường phù hợp. Nếu rủi ro đến từ schema dùng chung, cần xác định quyền sở hữu dữ liệu và chiến lược tương thích. Nếu rủi ro đến từ quy tắc bị sao chép, việc tạo thêm adapter không giải quyết được vấn đề; cần đưa quy tắc về thành phần có trách nhiệm rõ ràng.

## 5. Ví dụ: ưu tiên tách phụ thuộc ở cổng thanh toán

Giả sử OrderService gọi trực tiếp SDK của một nhà cung cấp thanh toán. Khi SDK thay đổi, dịch vụ nghiệp vụ phải cập nhật kiểu yêu cầu, mã lỗi và cách xác thực. Nhiều kiểm thử cũng cần dựng đối tượng SDK. Rủi ro cao vì thanh toán ảnh hưởng đến tiền, trạng thái đơn hàng và quy trình hoàn tiền.

**Trước khi giảm liên kết:**

```java
final class OrderService {
    private final AcmePayClient client;

    OrderService(AcmePayClient client) {
        this.client = client;
    }

    PaymentResult pay(Order order) {
        var request = new AcmePayRequest(
            order.id(),
            order.totalMinorUnits(),
            order.currency()
        );

        var response = client.charge(request);
        return new PaymentResult(response.transactionId(), response.approved());
    }
}
```

OrderService biết kiểu request và response riêng của AcmePay. Nếu thay nhà cung cấp, mã nghiệp vụ và kiểm thử của nó có thể phải sửa theo SDK mới.

**Sau khi tạo hợp đồng nội bộ:**

```java
record PaymentCommand(
    String orderId,
    long amountMinor,
    String currency,
    String idempotencyKey
) {}

record PaymentOutcome(
    String transactionId,
    PaymentStatus status
) {}

interface PaymentGateway {
    PaymentOutcome charge(PaymentCommand command);
}

final class OrderService {
    private final PaymentGateway paymentGateway;

    OrderService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    PaymentOutcome pay(Order order) {
        var command = new PaymentCommand(
            order.id(),
            order.totalMinorUnits(),
            order.currency(),
            order.paymentAttemptKey()
        );
        return paymentGateway.charge(command);
    }
}
```

Adapter giữ phần tích hợp với nhà cung cấp:

```java
final class AcmePayAdapter implements PaymentGateway {
    private final AcmePayClient client;

    AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome charge(PaymentCommand command) {
        var request = new AcmePayRequest(
            command.orderId(),
            command.amountMinor(),
            command.currency(),
            command.idempotencyKey()
        );

        var response = client.charge(request);

        return new PaymentOutcome(
            response.transactionId(),
            mapStatus(response.status())
        );
    }
}
```

Ứng dụng chọn adapter ở nơi khởi tạo:

```java
PaymentGateway gateway = new AcmePayAdapter(acmePayClient);
OrderService orderService = new OrderService(gateway);
```

Ví dụ minh họa Dependency Inversion: OrderService phụ thuộc vào hợp đồng PaymentGateway do chính sách nội bộ sử dụng. Dependency injection đưa adapter cụ thể vào lúc khởi tạo. Encapsulation giữ SDK, kiểu dữ liệu và cách ánh xạ phản hồi bên trong AcmePayAdapter.

Với nghiệp vụ thanh toán, hợp đồng phải quy định rõ hơn tên phương thức. Cần xác định đơn vị tiền và cách làm tròn, trạng thái thành công/từ chối/chưa xác định, mã giao dịch, lỗi có thể thử lại, timeout và khóa idempotency. Khi timeout, không thể mặc định giao dịch thất bại: nhà cung cấp có thể đã xử lý thanh toán nhưng phản hồi chưa về. Việc thử lại phải dùng cùng khóa idempotency hoặc truy vấn trạng thái giao dịch theo hợp đồng đã thống nhất để tránh thu tiền hai lần.

## 6. Xác định mức đầu tư phù hợp với rủi ro

Điểm rủi ro cao đáng được bảo vệ tốt hơn, nhưng mức trừu tượng phải tương xứng với giá trị thu được. Có thể chọn mức đầu tư theo các mức sau:

| Mức đầu tư | Khi nào phù hợp | Ví dụ |
|---|---|---|
| Giữ nguyên và ghi nhận | Phụ thuộc ổn định, ít thay đổi, hậu quả thấp | Thư viện nhỏ chỉ dùng trong một module |
| Đóng gói bằng một lớp nội bộ | Có chi tiết kỹ thuật lặp lại nhưng chưa cần nhiều triển khai | Bọc client để gom cấu hình và xử lý lỗi |
| Tạo hợp đồng và adapter | Có khả năng thay triển khai hoặc cần kiểm thử độc lập | Cổng thanh toán, vận chuyển, gửi thông báo |
| Quản lý hợp đồng phiên bản hóa | Nhiều consumer độc lập hoặc thay đổi không thể triển khai đồng thời | API công khai, sự kiện đơn hàng |
| Tách quyền sở hữu và ranh giới dữ liệu | Phụ thuộc dữ liệu xuyên module gây thay đổi dây chuyền | Các miền cùng truy vấn và cập nhật một nhóm bảng |

Một số câu hỏi giúp quyết định có nên tạo abstraction:

- Có ít nhất hai triển khai thực tế hoặc một khả năng thay đổi có căn cứ không?
- Thành phần nghiệp vụ có đang phụ thuộc vào giao thức, SDK hoặc mô hình dữ liệu bên ngoài không?
- Hợp đồng mới có thể mô tả ổn định nhu cầu của bên gọi không?
- Có thể kiểm thử hợp đồng mà không khởi động toàn bộ hệ thống ngoài không?
- Ai sở hữu hợp đồng và chịu trách nhiệm khi nó thay đổi?
- Chi phí duy trì abstraction có nhỏ hơn chi phí phối hợp và sửa lỗi mà nó giảm được không?

Không cần tạo interface cho mọi lớp. Một interface chỉ có một triển khai vẫn có thể hữu ích nếu nó tạo ranh giới đúng tại một điểm có rủi ro thay đổi cao. Ngược lại, nhiều interface tổng quát nhưng không có hợp đồng nghiệp vụ rõ ràng có thể làm việc điều hướng mã nguồn khó hơn mà không giảm được phạm vi ảnh hưởng.

## 7. Triển khai ưu tiên theo từng bước

Để tránh biến việc giảm liên kết thành một đợt tái cấu trúc rộng khó kiểm soát, hãy chia thành các thay đổi nhỏ có thể kiểm chứng:

1. **Chọn một kịch bản thay đổi:** mô tả thay đổi có thể xảy ra, lý do và hậu quả nếu xử lý sai.
2. **Thu thập baseline:** ghi nhận các thành phần đang phụ thuộc, kiểm thử hiện có, số file thường phải sửa và sự cố liên quan.
3. **Xác định hợp đồng:** mô tả dữ liệu đầu vào, kết quả, lỗi, tính nhất quán và trách nhiệm của bên gọi/bên cung cấp.
4. **Tách chi tiết triển khai:** đưa SDK, giao thức, schema bên ngoài và chuyển đổi lỗi vào adapter hoặc lớp biên thích hợp.
5. **Đưa phụ thuộc vào từ ngoài:** cấu hình dependency injection ở composition root để lựa chọn triển khai.
6. **Kiểm thử ranh giới:** kiểm thử nghiệp vụ với fake hoặc stub; kiểm thử hợp đồng cho adapter; kiểm thử tích hợp với môi trường thử nghiệm.
7. **Triển khai có kiểm soát:** dùng feature flag, canary hoặc lộ trình chuyển đổi từng phần khi rủi ro vận hành yêu cầu.
8. **Đo lại và điều chỉnh:** so sánh phạm vi diff, số thành phần cần sửa, thời gian xử lý, lỗi và khả năng quay lui.

Không phải dự án nào cũng cần feature flag hay canary. Chọn cơ chế phát hành dựa trên tác động và khả năng khôi phục. Với thay đổi hợp đồng dữ liệu dùng chung, có thể cần triển khai consumer tương thích trước, sau đó mới phát hành producer thay đổi và cuối cùng loại bỏ trường cũ. Với adapter thanh toán, cần đối soát kết quả và có cách truy vấn giao dịch trước khi tự động thử lại.

## 8. Kiểm chứng rằng ưu tiên đã tạo ra lợi ích

Sau một thay đổi thật, hãy so sánh trước và sau trên cùng một loại công việc. Các chỉ số hữu ích gồm:

| Bằng chứng | Cách thu thập | Điều cần quan sát |
|---|---|---|
| Phạm vi thay đổi | Đếm file và module bị sửa trong diff | Chi tiết nhà cung cấp có được giữ ở adapter không |
| Mức lan truyền | Đếm consumer phải cập nhật cùng lúc | Có giảm số thành phần cần phối hợp không |
| Độ ổn định của hợp đồng | Theo dõi thay đổi interface và kiểm thử hợp đồng | Bên gọi có ít phụ thuộc vào cấu trúc bên ngoài hơn không |
| Thời gian xử lý thay đổi | Ghi thời gian từ lúc bắt đầu đến khi kiểm thử và triển khai đạt | Có giảm thời gian phối hợp hoặc sửa lỗi không |
| Chất lượng kiểm thử | Kết quả kiểm thử đơn vị, hợp đồng, tích hợp và hồi quy | Lỗi có được phát hiện ở đúng ranh giới không |
| Khả năng phục hồi | Thử rollback, chuyển lại adapter hoặc truy vấn trạng thái | Có thể khôi phục mà không làm sai trạng thái nghiệp vụ không |

Ví dụ, nếu trước đây thay SDK thanh toán khiến OrderService, RefundWorkflow và nhiều kiểm thử nghiệp vụ phải sửa, còn sau tái cấu trúc chỉ adapter và cấu hình thay đổi trong khi kiểm thử nghiệp vụ vẫn chạy đạt, đó là bằng chứng về giảm phạm vi ảnh hưởng. Nếu thời gian triển khai giảm nhưng lỗi giao dịch tăng, thiết kế chưa đạt mục tiêu tổng thể; cần xem lại hợp đồng, xử lý timeout, idempotency và kiểm thử tích hợp.

Không nên chỉ dùng số dòng code hoặc số interface làm thước đo. Một adapter có thể thêm mã nhưng giảm phụ thuộc và rủi ro. Ngược lại, một thay đổi chỉ chạm một file vẫn có thể nguy hiểm nếu file đó định nghĩa schema mà nhiều hệ thống ngầm phụ thuộc.

## 9. Khi nào cần xem lại thứ tự ưu tiên?

Thứ tự ưu tiên thay đổi khi bối cảnh thay đổi. Một thành phần trước đây ổn định có thể trở thành rủi ro cao khi:

- Nhà cung cấp công bố phiên bản API sắp ngừng hỗ trợ.
- Một nhóm mới bắt đầu sử dụng schema hoặc thư viện dùng chung.
- Tần suất yêu cầu thay đổi nghiệp vụ tăng rõ rệt.
- Sự cố cho thấy một lỗi nhỏ đã lan sang nhiều dịch vụ.
- Hệ thống mở rộng quy mô hoặc chuyển sang triển khai độc lập.
- Nhóm không còn khả năng kiểm thử hoặc khôi phục an toàn ở ranh giới hiện tại.

Hãy xem lại danh sách rủi ro trong các buổi kiến trúc, sau sự cố lớn hoặc khi kế hoạch sản phẩm thay đổi. Bằng chứng mới có thể khiến một điểm tăng hoặc giảm mức ưu tiên. Đừng giữ nguyên một bảng điểm chỉ vì nó đã được lập ở đầu dự án.

## 10. Nguyên tắc ra quyết định

Ưu tiên giảm liên kết tại nơi thay đổi có khả năng xảy ra, hậu quả lớn và phạm vi lan truyền rộng. Bắt đầu từ ranh giới có bằng chứng về rủi ro, xác định hợp đồng cộng tác đủ rõ, rồi chọn kỹ thuật tương xứng với vấn đề. Dùng encapsulation để giữ chi tiết, Dependency Inversion để bảo vệ chính sách nghiệp vụ và dependency injection để thay đổi triển khai có kiểm soát.

Một thiết kế tốt không loại bỏ mọi phụ thuộc. Nó đặt phụ thuộc ở nơi có thể hiểu, kiểm thử và quản lý; đồng thời giúp nhóm tập trung công sức vào những thay đổi có thể gây tổn thất lớn nhất. Sau mỗi lần thay đổi, hãy kiểm tra xem phạm vi ảnh hưởng có thực sự nhỏ hơn và hành vi quan trọng có được giữ nguyên hay không.
