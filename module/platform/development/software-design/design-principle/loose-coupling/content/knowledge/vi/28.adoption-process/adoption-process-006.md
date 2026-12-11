# Triển khai tối thiểu cùng kiểm thử bảo vệ hành vi

## Mục tiêu

Khi cải thiện thiết kế một hệ thống đang hoạt động, thay đổi kiến trúc lớn cùng lúc có thể tạo ra nhiều rủi ro: hành vi cũ bị thay đổi ngoài ý muốn, phạm vi review khó kiểm soát, lỗi khó khoanh vùng và việc rollback trở nên phức tạp. Nhưng chỉ sửa một vài dòng mà không có kiểm thử bảo vệ cũng có thể làm hỏng những hành vi mà người dùng đang dựa vào.

Cách tiếp cận an toàn là hiểu hành vi hiện tại, tạo một điểm tách nhỏ, triển khai thay đổi tối thiểu và dùng kiểm thử để chứng minh hành vi cần giữ vẫn đúng. Với thiết kế liên kết lỏng, ta ưu tiên thay đổi từng ranh giới: tách một dependency, đưa một hợp đồng vào đúng chỗ, thay một adapter hoặc chuyển một luồng qua abstraction mới. Sau mỗi bước, hệ thống vẫn có thể build, chạy và được đánh giá độc lập.

Kiểm thử bảo vệ hành vi (characterization hoặc regression tests) ghi nhận những điều hệ thống đang thực sự làm. Chúng đặc biệt hữu ích khi code hiện tại thiếu tài liệu hoặc có nhiều caller. Kiểm thử hợp đồng (contract tests) xác nhận hai phía vẫn giao tiếp theo cam kết. Unit và integration tests kiểm tra logic cùng adapter trong phạm vi phù hợp.

Bài học này trình bày cách chọn phạm vi nhỏ, ghi nhận hành vi trước khi refactor, tạo seam để thay đổi dependency, kiểm thử trước và sau, rồi triển khai theo từng bước có thể quan sát và rollback.

Sau bài học, bạn có thể:

- Xác định phạm vi thay đổi nhỏ nhưng có giá trị kiến trúc.
- Ghi nhận hành vi hiện tại trước khi sửa code.
- Phân biệt characterization test, regression test, unit test, integration test và contract test.
- Tạo seam để thay một dependency mà không viết lại use case.
- Dùng adapter, port và dependency injection trong refactor từng bước.
- Giữ API, dữ liệu và semantics tương thích trong thời gian chuyển đổi.
- Chọn test đủ bảo vệ rủi ro mà không tạo bộ test trùng lặp.
- Rollout, quan sát và rollback thay đổi một cách có kiểm soát.

## 1. Bắt đầu từ hành vi đang tồn tại

Trước khi thay cấu trúc, hãy xác định hệ thống đang làm gì ở góc nhìn caller và người dùng. Đừng bắt đầu bằng việc di chuyển class hoặc đổi tên package nếu chưa hiểu những hành vi cần giữ.

Ví dụ, một use case đặt hàng có thể:

1. Kiểm tra giỏ hàng không rỗng.
2. Tính tổng tiền theo quy tắc hiện tại.
3. Kiểm tra tồn kho.
4. Yêu cầu thanh toán.
5. Lưu đơn hàng.
6. Phát sự kiện OrderPlaced.
7. Gửi thông báo xác nhận.

Một refactor nhằm tách payment provider có thể chỉ cần thay bước 4. Nếu đồng thời thay cách tính tiền, mô hình tồn kho và notification flow, khi test fail sẽ khó biết nguyên nhân.

Hãy ghi lại:

- Đầu vào hợp lệ và không hợp lệ.
- Kết quả thành công và lỗi có ý nghĩa.
- Thứ tự các side effect.
- Những dữ liệu được lưu hoặc phát ra ngoài.
- Các trường hợp retry và timeout.
- Quy tắc nghiệp vụ có thể không được ghi trong tài liệu.
- Các caller đang dựa vào hành vi hiện tại.

Không phải mọi chi tiết implementation đều cần giữ. Mục tiêu là nhận diện hành vi quan sát được và các invariant quan trọng.

## 2. Chọn một thay đổi có phạm vi rõ

Một bước refactor tốt có một mục tiêu dễ diễn đạt và một ranh giới có thể kiểm chứng.

Ví dụ về phạm vi phù hợp:

- Thay một lời gọi SDK thanh toán trực tiếp bằng PaymentPort.
- Tách JPA entity khỏi response API.
- Đưa logic gửi email ra khỏi use case.
- Thay service locator bằng constructor injection ở một service.
- Chuyển một consumer khỏi shared entity sang DTO nhỏ.
- Bảo vệ dependency direction giữa domain và adapter bằng architecture test.

Ví dụ về phạm vi quá rộng cho một bước:

- Chuyển toàn bộ ứng dụng sang microservices.
- Thay database, API và transaction model cùng lúc.
- Viết lại mọi use case trong khi thay framework.
- Đổi toàn bộ event schema và cơ chế retry trong cùng một release.

Hãy dùng một câu mô tả kết quả mong đợi: “Use case thanh toán chỉ phụ thuộc PaymentPort; adapter hiện tại vẫn trả cùng kết quả và lỗi có ý nghĩa như trước.” Câu này xác định cả thay đổi cấu trúc lẫn hành vi phải giữ.

## 3. Phân biệt các loại kiểm thử bảo vệ

Các loại test có vai trò khác nhau. Chọn test theo rủi ro và phạm vi thay đổi.

| Loại kiểm thử | Mục đích | Ví dụ |
|---|---|---|
| Characterization test | Ghi nhận hành vi hiện tại của code khó hiểu hoặc thiếu tài liệu | Với input mẫu, hệ thống hiện tính phí và trả trạng thái nào |
| Regression test | Ngăn lỗi đã biết tái xuất hiện | Khi payment bị từ chối, đơn không được đánh dấu đã thanh toán |
| Unit test | Kiểm tra logic nhỏ trong isolation | Domain không cho xác nhận đơn đã hủy |
| Integration test | Kiểm tra adapter với hạ tầng hoặc framework | Repository ánh xạ đúng với database |
| Contract test | Kiểm tra provider đáp ứng kỳ vọng consumer | API vẫn trả trường và semantics đã công bố |
| End-to-end test | Kiểm tra một luồng nghiệp vụ qua nhiều thành phần | Người dùng đặt hàng và nhận được kết quả đúng |

Characterization test không tự khẳng định hành vi hiện tại là đúng theo nghiệp vụ. Nó chỉ ghi nhận điều đang xảy ra. Nếu phát hiện hành vi sai, hãy xác định với owner nghiệp vụ trước khi quyết định giữ hay sửa.

Regression test nên mô tả hành vi cần bảo vệ sau khi đã xác nhận. Một test có thể bắt đầu như characterization test rồi được chỉnh thành regression test khi semantics mong muốn đã rõ.

## 4. Tạo characterization test trước khi refactor

Giả sử code hiện tại gọi trực tiếp payment SDK:

~~~java
final class CheckoutService {
    private final LegacyPaymentClient client;
    private final OrderRepository orders;

    CheckoutService(
        LegacyPaymentClient client,
        OrderRepository orders
    ) {
        this.client = client;
        this.orders = orders;
    }

    CheckoutResult checkout(CheckoutCommand command) {
        LegacyPaymentResponse response =
            client.charge(command.amount(), command.cardToken());

        if (response.approved()) {
            Order order = Order.from(command);
            order.markPaid(response.reference());
            orders.save(order);
            return CheckoutResult.success(order.id());
        }

        return CheckoutResult.declined(response.reasonCode());
    }
}
~~~

Trước khi thay client, hãy ghi nhận các kết quả quan sát được:

- Approved tạo order ở trạng thái đã thanh toán.
- Declined không lưu order đã thanh toán.
- Provider reference được lưu chính xác.
- Mã từ chối được chuyển thành kết quả ứng dụng.
- Timeout hoặc lỗi mạng được xử lý theo semantics hiện tại.
- Cùng idempotency key không tạo giao dịch trùng nếu provider hỗ trợ.

Test có thể dùng fake LegacyPaymentClient hoặc sandbox test. Không cần xác nhận mọi chi tiết nội bộ như số lần gọi private helper nếu chúng không phải hợp đồng.

~~~java
@Test
void approvedPaymentCreatesPaidOrder() {
    LegacyPaymentClient client = approvedClient("pay-123");
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    CheckoutService service = new CheckoutService(client, orders);

    CheckoutResult result = service.checkout(sampleCommand());

    assertTrue(result.success());
    assertEquals(
        OrderStatus.PAID,
        orders.find(result.orderId()).orElseThrow().status()
    );
}
~~~

Test này giúp phát hiện nếu refactor vô tình đổi thứ tự lưu hoặc bỏ mất payment reference.

## 5. Không đóng băng mọi hành vi cũ

Một characterization test có thể ghi nhận cả bug. Nếu tự động biến tất cả hành vi thành yêu cầu lâu dài, nhóm sẽ giữ lại lỗi chỉ vì test đang pass.

Hãy phân loại phát hiện:

| Hành vi quan sát được | Quyết định |
|---|---|
| Quy tắc nghiệp vụ đã xác nhận | Bảo vệ bằng regression test |
| Hành vi tương thích mà consumer đang dùng | Giữ trong thời gian migration hoặc deprecate có kế hoạch |
| Bug đã biết | Tạo test thể hiện hành vi đúng rồi sửa bug |
| Chi tiết implementation không quan sát được | Không cần đóng băng |
| Hành vi chưa rõ semantics | Trao đổi owner, không tự đoán |

Ví dụ, hệ thống hiện trả HTTP 200 với body chứa lỗi khi payment provider timeout. Characterization test có thể ghi nhận điều đó, nhưng không nên mặc nhiên xem đây là contract tốt. Hãy kiểm tra API contract và quyết định liệu cần sửa thành status phù hợp hay phải giữ tương thích trong giai đoạn chuyển đổi.

## 6. Tạo seam nhỏ trước khi thay implementation

Seam là điểm mà qua đó có thể thay một phần triển khai mà caller không cần biết chi tiết. Một port nhỏ có thể tạo seam giữa use case và provider:

~~~java
public interface PaymentPort {
    PaymentResult authorize(PaymentRequest request);
}
~~~

Use case nhận port qua constructor:

~~~java
final class CheckoutService {
    private final PaymentPort payments;
    private final OrderRepository orders;

    CheckoutService(
        PaymentPort payments,
        OrderRepository orders
    ) {
        this.payments = payments;
        this.orders = orders;
    }
}
~~~

Adapter hiện tại bao bọc SDK cũ:

~~~java
final class LegacyPaymentAdapter implements PaymentPort {
    private final LegacyPaymentClient client;

    LegacyPaymentAdapter(LegacyPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        LegacyPaymentResponse response =
            client.charge(request.amount(), request.paymentToken());

        return PaymentResult.fromLegacy(response);
    }
}
~~~

Đây là bước chuyển đổi nhỏ: use case dùng contract mới nhưng provider vẫn là hệ thống cũ. Khi adapter được kiểm thử và wiring ổn định, có thể thay implementation ở một bước riêng.

Đừng đưa API của SDK cũ vào PaymentPort. Nếu port chỉ sao chép kiểu dữ liệu và method của provider, abstraction chưa bảo vệ use case khỏi thay đổi của nhà cung cấp.

## 7. Dùng Dependency Injection để giữ lựa chọn ở composition root

Application service không nên tự tìm adapter bằng service locator hoặc tự khởi tạo SDK. Composition root chọn implementation và truyền vào constructor.

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(LegacyPaymentClient client) {
        return new LegacyPaymentAdapter(client);
    }
}
~~~

Khi thêm provider mới, có thể tạo adapter khác và thay binding theo cấu hình:

~~~java
@Bean
@ConditionalOnProperty(
    name = "payment.provider",
    havingValue = "new-provider"
)
PaymentPort newPaymentPort(NewProviderClient client) {
    return new NewProviderPaymentAdapter(client);
}
~~~

Cần bảo đảm chỉ có một binding phù hợp cho môi trường đang chạy, cấu hình không hợp lệ được phát hiện lúc startup và không có fallback im lặng sang provider khác.

Đối với thay đổi tối thiểu, chưa cần thêm framework hoặc plugin registry nếu một binding đơn giản đã đáp ứng. Hãy chọn cơ chế nhỏ nhất đủ làm rõ dependency và lựa chọn implementation.

## 8. Giữ hợp đồng ổn định trong khi thay adapter

Port cần định nghĩa semantics chứ không chỉ kiểu dữ liệu. Với thanh toán, PaymentResult có thể cần phân biệt:

- AUTHORIZED: provider đã xác nhận ủy quyền.
- DECLINED: provider từ chối rõ ràng.
- PENDING: yêu cầu đang xử lý.
- UNKNOWN: không xác định được kết quả do timeout hoặc mất kết nối.

Không ánh xạ timeout thành DECLINED nếu giao dịch có thể đã được xử lý ở provider. Nếu use case retry sai cách, có thể tạo giao dịch trùng.

Một contract nhỏ:

~~~java
public enum PaymentOutcome {
    AUTHORIZED,
    DECLINED,
    PENDING,
    UNKNOWN
}

public record PaymentResult(
    PaymentOutcome outcome,
    String providerReference,
    String reasonCode
) {}
~~~

Adapter chịu trách nhiệm chuyển status và lỗi riêng của SDK sang các giá trị ứng dụng. Nếu provider mới không hỗ trợ một guarantee mà use case cần, cần đánh giá trước khi thay adapter; không được giả vờ hai implementation tương đương.

## 9. Kiểm thử adapter bằng contract chung

Khi có nhiều adapter, một bộ test chung có thể xác nhận mỗi adapter đáp ứng semantics của port.

~~~java
abstract class PaymentPortContractTest {
    protected abstract PaymentPort paymentPort();

    @Test
    void mapsApprovedPayment() {
        PaymentResult result =
            paymentPort().authorize(samplePaymentRequest());

        assertEquals(PaymentOutcome.AUTHORIZED, result.outcome());
        assertNotNull(result.providerReference());
    }

    @Test
    void preservesDeclinedOutcome() {
        PaymentResult result =
            paymentPort().authorize(declinedPaymentRequest());

        assertEquals(PaymentOutcome.DECLINED, result.outcome());
    }
}
~~~

Mỗi adapter cung cấp fixture hoặc sandbox riêng để chạy cùng contract. Ngoài ra, cần integration test cho hành vi riêng như authentication, serialization, timeout, idempotency và webhook.

Không nên chỉ chạy test chung trên mock adapter. Test phải đi qua code mapping của adapter; nếu không, nó không chứng minh provider-specific response được chuyển đổi đúng.

## 10. Kiểm thử ranh giới dữ liệu và API

Nếu refactor thay shared entity bằng DTO hoặc event contract, hãy bảo vệ cả cấu trúc lẫn semantics.

Ví dụ API trước đây trả toàn bộ OrderEntity. Thay đổi tối thiểu có thể tạo response riêng:

~~~java
public record OrderSummaryResponse(
    UUID orderId,
    String orderNumber,
    String status,
    BigDecimal total,
    String currency
) {}
~~~

Test nên xác nhận:

- Field công khai có tên và kiểu đúng.
- Trường nhạy cảm hoặc nội bộ không bị lộ.
- Status có semantics ổn định.
- Nullability và định dạng thời gian được định nghĩa.
- Consumer cũ vẫn hoạt động trong thời gian migration nếu cần.

Contract test không cần kiểm tra annotation JPA hoặc cấu trúc bảng. Integration test persistence có trách nhiệm riêng với mapping database.

## 11. Dùng test để bảo vệ thứ tự side effect

Một refactor nhỏ có thể vô tình thay đổi thứ tự thao tác. Ví dụ, trước đây order chỉ được lưu sau khi payment được authorize; sau refactor, code có thể lưu trước khi gọi provider.

Nếu thứ tự này ảnh hưởng đến trạng thái và recovery, hãy test rõ:

~~~java
@Test
void doesNotSavePaidOrderWhenPaymentIsDeclined() {
    RecordingOrderRepository orders = new RecordingOrderRepository();
    PaymentPort payments = request -> PaymentResult.declined("LIMIT");

    CheckoutService service = new CheckoutService(payments, orders);

    CheckoutResult result = service.checkout(sampleCommand());

    assertTrue(result.declined());
    assertEquals(0, orders.saveCalls());
}
~~~

Test này bảo vệ một hành vi quan trọng, nhưng không nên giả định mọi side effect luôn có thể được gom vào một transaction. Với remote provider, cần thiết kế trạng thái trung gian, idempotency và compensation phù hợp.

## 12. Chia refactor thành các bước có thể kiểm chứng

Một quy trình triển khai tối thiểu:

1. **Ghi nhận hành vi:** thêm characterization tests cho các luồng thành công, lỗi và biên quan trọng.
2. **Xác nhận semantics:** phân biệt quy tắc cần giữ với bug cần sửa.
3. **Chọn seam:** xác định dependency hoặc boundary gây coupling lớn nhất.
4. **Định nghĩa port:** tạo contract nhỏ theo nhu cầu consumer.
5. **Bọc implementation cũ:** tạo adapter giữ hành vi hiện tại.
6. **Inject dependency:** chuyển một use case sang constructor injection.
7. **Chạy test:** unit, contract, integration và build phù hợp.
8. **Chuyển caller tiếp theo:** từng nhóm nhỏ, không đổi nhiều boundary cùng lúc.
9. **Quan sát:** so sánh kết quả nghiệp vụ, lỗi, latency và metric.
10. **Loại bỏ đường cũ:** chỉ xóa implementation hoặc shared dependency sau khi không còn caller.
11. **Ghi nhận quyết định:** cập nhật contract, ownership và hướng dẫn vận hành.

~~~mermaid
flowchart TD
    A[Understand current behavior] --> B[Add characterization tests]
    B --> C[Define a narrow port]
    C --> D[Wrap current implementation]
    D --> E[Inject into one use case]
    E --> F[Run regression and boundary tests]
    F --> G{Behavior preserved?}
    G -->|No| H[Investigate and correct]
    H --> F
    G -->|Yes| I[Roll out to next caller]
    I --> J[Remove obsolete path when unused]
~~~

Mỗi bước nên để code ở trạng thái build được và có thể review. Nếu cần nhiều commit, hãy tổ chức commit theo thay đổi có ý nghĩa để reviewer thấy lúc nào contract được tạo, lúc nào caller chuyển và lúc nào đường cũ được gỡ.

## 13. Giữ tương thích bằng expand-and-contract

Khi thay một contract đang được nhiều consumer sử dụng, không nên xóa trường hoặc endpoint ngay. Có thể dùng quy trình expand-and-contract:

1. Thêm contract mới trong khi vẫn hỗ trợ contract cũ.
2. Triển khai provider có thể phục vụ cả hai.
3. Chuyển consumer theo từng nhóm.
4. Theo dõi việc sử dụng contract cũ.
5. Xác nhận không còn consumer được hỗ trợ dùng đường cũ.
6. Gỡ contract cũ trong một thay đổi riêng.

Ví dụ, API đang trả field status và consumer mới muốn dùng state. Provider có thể tạm thời trả cả hai field với semantics tương đương. Consumer chuyển dần sang state. Sau khi có bằng chứng các consumer đã chuyển, status mới được deprecate và xóa.

Không giữ hai field lâu dài mà không có kế hoạch kết thúc. Expand-and-contract là chiến lược chuyển đổi có thời hạn, không phải lý do để duy trì mọi API cũ mãi mãi.

## 14. Feature flag và canary có thể giúp rollout

Nếu thay đổi có thể ảnh hưởng nhiều request, có thể dùng feature flag để chọn implementation hoặc route một phần traffic sang adapter mới.

Ví dụ:

~~~yaml
payment:
  provider: legacy
  new-provider:
    enabled: false
~~~

Khi bật dần, hãy xác định:

- Điều kiện chọn implementation.
- Đối tượng hoặc tỷ lệ traffic được chuyển.
- Cách giữ một giao dịch nhất quán với provider đã khởi tạo.
- Metric nào xác nhận adapter mới hoạt động đúng.
- Điều kiện tự động hoặc thủ công dừng rollout.
- Cách xử lý giao dịch đang pending khi rollback.

Không nên dùng flag để che giấu hai semantics khác nhau. Nếu provider mới xử lý authorization và capture khác provider cũ, cần contract và migration rõ trước khi chia traffic.

Flag cũng tạo thêm trạng thái cấu hình. Phải có owner, default an toàn và ngày loại bỏ sau khi chuyển đổi xong.

## 15. Đo lường hành vi trước và sau

Kiểm thử tự động là một phần bằng chứng. Với thay đổi có rủi ro vận hành, hãy so sánh metric trước và sau:

- Tỷ lệ use case thành công.
- Tỷ lệ payment decline, pending và unknown.
- Số lỗi adapter theo loại.
- Latency percentile và timeout.
- Số lần retry và idempotency conflict.
- Số consumer còn gọi đường cũ.
- Số lỗi contract trong CI.
- Số lần phải deploy đồng thời.
- Kết quả nghiệp vụ như số đơn đã xác nhận hoặc số thông báo được tạo.

Không chỉ nhìn tổng số lỗi. Hãy phân nhóm theo adapter, phiên bản, loại request và giai đoạn rollout để xác định thay đổi có gây regression hay không.

Đối với dữ liệu nhạy cảm, dùng correlation ID và metadata an toàn; không ghi token, thông tin thẻ hoặc nội dung riêng tư vào log.

## 16. Khi test hiện tại khó viết

Code legacy có thể không có seam, phụ thuộc static state hoặc khởi tạo nhiều hạ tầng trong constructor. Đừng cố viết một unit test lớn giả lập toàn bộ hệ thống ngay lập tức.

Có thể tiến hành theo các bước:

- Dùng một integration test ở boundary hiện có để ghi nhận hành vi quan trọng.
- Tạo một wrapper nhỏ quanh dependency khó thay thế.
- Inject wrapper vào một caller.
- Dùng fake cho logic application sau khi seam xuất hiện.
- Chuyển test từ quan sát toàn bộ implementation sang contract tại boundary.
- Giữ một số end-to-end tests cho hành trình có rủi ro cao.

Nếu test chỉ pass khi chạy toàn bộ context, có thể cần một composition test để bảo vệ wiring và một số unit tests cho logic thuần. Không nhất thiết phải biến mọi class thành unit-testable ngay trong một bước.

## 17. Tiêu chí dừng và rollback

Một bước refactor có thể dừng khi:

- Build và các test phù hợp pass.
- Hành vi quan trọng được bảo vệ.
- Contract mới được kiểm thử.
- Dependency mới được wiring tường minh.
- Không còn caller nào vô tình dùng đường cũ trong phạm vi đã chuyển.
- Metric không cho thấy regression đáng kể.
- Có thể giải thích cách rollback nếu phát hiện vấn đề.

Rollback không phải lúc nào cũng chỉ là đổi config. Nếu adapter mới đã ghi dữ liệu theo schema khác hoặc đã tạo side effect không thể đảo ngược, cần kế hoạch phục hồi dữ liệu và xử lý giao dịch đang chạy.

Trước khi rollout, xác định:
- Dữ liệu nào đã thay đổi?
- Có thể đọc bằng implementation cũ không?
- Có cần dual-read hoặc backfill không?
- Request đang xử lý dở được hoàn tất ở provider nào?
- Có thể retry mà không tạo side effect trùng không?
- Ai quyết định dừng rollout?

## 18. Những sai lầm thường gặp

**Refactor trước rồi mới viết test.** Khó phân biệt regression với hành vi cũ. Ghi nhận hành vi quan trọng trước khi thay đổi.

**Đóng băng mọi hành vi hiện tại.** Test có thể giữ lại bug. Xác nhận semantics với owner và phân loại điều cần giữ.

**Thay quá nhiều boundary cùng lúc.** Khi lỗi xuất hiện, phạm vi tìm nguyên nhân quá rộng. Chọn một seam và một use case trước.

**Chỉ test happy path.** Lỗi, timeout và dữ liệu biên thường là nơi semantics bị đổi. Bảo vệ các nhánh có tác động nghiệp vụ.

**Test implementation thay vì contract.** Test phụ thuộc chi tiết nội bộ làm refactor khó. Kiểm tra hành vi quan sát được tại ranh giới.

**Dùng mock không phản ánh provider thật.** Contract test có thể pass nhưng adapter mapping sai. Bổ sung integration hoặc sandbox test phù hợp.

**Tạo port sao chép API SDK.** Use case vẫn bị khóa vào provider. Định nghĩa contract theo nhu cầu nghiệp vụ.

**Giữ đường cũ vô thời hạn.** Adapter và flag không được gỡ khiến hệ thống phức tạp dần. Theo dõi caller và đặt tiêu chí retire.

**Rollback mà không xét side effect.** Có thể tạo giao dịch hoặc thông báo trùng. Dùng idempotency và quy trình phục hồi rõ.

**Thêm test quá nhiều nhưng không có mục tiêu.** Pipeline chậm và test flaky. Chọn test theo rủi ro và tầng chịu trách nhiệm.

## 19. Checklist review trước khi merge

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Phạm vi thay đổi có nhỏ và rõ không? | Mô tả một boundary hoặc use case |
| Hành vi trước refactor đã được ghi nhận chưa? | Characterization/regression tests |
| Bug cũ đã được phân loại chưa? | Quyết định semantics với owner |
| Port có thuộc application và đủ nhỏ không? | Chữ ký không lộ SDK/ORM |
| Adapter cũ có giữ hành vi không? | Contract và integration tests |
| Dependency được inject ở đâu? | Composition-root wiring |
| Lỗi và side effect có được kiểm tra không? | Tests cho decline, timeout, retry |
| Consumer cũ có còn tương thích không? | Contract matrix hoặc migration plan |
| Có metric và rollback plan không? | Dashboard, ngưỡng dừng và hướng phục hồi |
| Đường cũ có tiêu chí loại bỏ không? | Caller inventory và điều kiện retire |

## 20. Bài tập áp dụng

Chọn một use case đang phụ thuộc trực tiếp vào implementation cụ thể, ví dụ repository, payment SDK hoặc notification client.

Thực hiện:

1. Vẽ dependency graph hiện tại.
2. Liệt kê hành vi thành công, lỗi và side effect cần giữ.
3. Viết ít nhất một test bảo vệ mỗi hành vi quan trọng.
4. Xác định một port nhỏ theo nhu cầu use case.
5. Bọc implementation hiện tại bằng adapter.
6. Chuyển đúng một use case sang constructor injection.
7. Chạy test trước/sau và xác nhận kết quả tương đương.
8. Thêm contract test cho adapter.
9. Ghi lại caller còn dùng đường cũ và kế hoạch chuyển tiếp.
10. Viết điều kiện rollback và metric cần theo dõi.

Đầu ra cần có:

- Sơ đồ dependency trước và sau.
- Bảng hành vi được bảo vệ.
- Port và adapter mới.
- Test kết quả trước/sau.
- Kết quả build và kiểm thử liên quan.
- Danh sách rủi ro còn lại.
- Kế hoạch chuyển caller tiếp theo và loại bỏ đường cũ.

**Tiêu chí hoàn thành:** thay đổi có phạm vi nhỏ, hành vi quan trọng được kiểm thử, dependency được thể hiện tường minh và adapter có thể thay thế trong phạm vi contract đã xác định. Không yêu cầu tái cấu trúc toàn bộ module trong một lần.

## Kết luận

Triển khai tối thiểu cùng kiểm thử bảo vệ hành vi giúp cải thiện coupling mà vẫn kiểm soát rủi ro của hệ thống đang chạy. Hãy hiểu và ghi nhận hành vi trước, chọn một boundary có giá trị, tạo port nhỏ, bọc implementation hiện tại và chuyển từng caller qua dependency injection. Unit, regression, integration và contract tests bảo vệ các thuộc tính khác nhau; hãy chọn chúng theo rủi ro. Rollout theo bước, theo dõi metric và chuẩn bị rollback trước khi gỡ đường cũ. Một thay đổi nhỏ có bằng chứng tốt tạo nền tảng an toàn cho các bước thiết kế tiếp theo.
