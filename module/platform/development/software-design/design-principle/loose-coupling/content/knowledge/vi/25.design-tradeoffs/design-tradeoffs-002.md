# Cân bằng hợp đồng ổn định với nhu cầu diễn đạt đặc thù

Một hợp đồng cộng tác tốt cần đủ ổn định để consumer có thể dựa vào lâu dài, đồng thời đủ rõ để diễn đạt nhu cầu thật của từng bối cảnh. Nếu hợp đồng thay đổi theo mọi yêu cầu riêng, mỗi consumer có thể buộc các thành phần khác nâng cấp và phối hợp phát hành. Nếu hợp đồng bị tổng quát hóa quá mức để phục vụ mọi trường hợp, nó có thể biến thành một API lớn với nhiều trường tùy chọn, cờ điều khiển và quy tắc ngầm khó hiểu.

Đây là một đánh đổi trung tâm của thiết kế liên kết lỏng. Mục tiêu không phải là tạo ra một hợp đồng duy nhất cho mọi nhu cầu, cũng không phải tạo một interface riêng cho từng trường hợp nhỏ. Cần xác định phần ngữ nghĩa thực sự chung, giữ phần đó ổn định, rồi diễn đạt khác biệt qua extension point, capability interface, adapter hoặc hợp đồng chuyên biệt có ownership rõ.

Bài học này hướng dẫn cách nhận diện phần ổn định và phần biến động, lựa chọn mức trừu tượng phù hợp, quản lý version và tương thích, đồng thời tránh hai cực: API tổng quát nhưng mơ hồ và API đặc thù nhưng gây phụ thuộc chặt.

## 1. Hợp đồng ổn định có ý nghĩa gì?

Hợp đồng là những điều mà hai thành phần thống nhất khi cộng tác. Nó có thể bao gồm:

- Chữ ký API hoặc interface.
- Cấu trúc dữ liệu, schema và định dạng message.
- Ngữ nghĩa của trường và kết quả.
- Quy tắc lỗi, timeout, retry và idempotency.
- Bất biến dữ liệu và điều kiện trước/sau.
- Thứ tự hoặc tính nguyên tử của tác động.
- Cam kết tương thích và vòng đời hỗ trợ.

Một hợp đồng ổn định không có nghĩa là nó không bao giờ thay đổi. Nó có nghĩa là thay đổi được kiểm soát, có lý do, có lộ trình và không làm consumer bất ngờ. Consumer có thể phát triển độc lập vì biết chính xác điều gì được bảo đảm và điều gì có thể thay đổi.

Ví dụ, PaymentPort có thể cam kết:

- Nhận một yêu cầu thanh toán có định danh đơn hàng, số tiền và khóa idempotency.
- Trả về kết quả được phân loại rõ: approved, declined hoặc trạng thái chưa xác định.
- Không diễn giải timeout như thể giao dịch chắc chắn thất bại.
- Cùng một idempotency key không tạo ra nhiều lần thu tiền ngoài ý muốn.

Những điều này có ý nghĩa với mọi consumer của năng lực thanh toán. Chi tiết riêng như trả góp, tokenization hoặc thanh toán định kỳ có thể không phải nhu cầu chung của mọi consumer.

## 2. Phân biệt phần chung và nhu cầu đặc thù

Trước khi thiết kế interface hoặc schema, hãy liệt kê các consumer và lý do họ cần hợp đồng. Sau đó phân loại từng yêu cầu:

| Loại yêu cầu | Đặc điểm | Hướng thiết kế |
| --- | --- | --- |
| Ngữ nghĩa chung, được nhiều consumer cần | Ổn định và có cùng cách hiểu | Đưa vào core contract |
| Khác biệt về implementation | Consumer không cần biết | Giữ sau adapter |
| Capability chỉ một số consumer cần | Có ý nghĩa riêng, không phổ biến | Hợp đồng mở rộng hoặc port chuyên biệt |
| Quy tắc nghiệp vụ của một bounded context | Có owner và ngữ nghĩa cục bộ | Giữ trong mô hình/domain riêng |
| Tùy chọn kỹ thuật của adapter | Không phải quyết định của consumer | Cấu hình adapter |
| Trường hợp chưa rõ ngữ nghĩa | Dễ trở thành cờ tùy chọn mơ hồ | Làm rõ trước khi đưa vào contract |

Ví dụ, nhiều dịch vụ cần yêu cầu một khoản thanh toán và nhận kết quả. Chỉ một số luồng cần chia khoản tiền thành nhiều kỳ. Không nên thêm hàng loạt trường installmentCount, firstPaymentDate, financingPlan, creditScore vào mọi PaymentRequest nếu các trường đó không có ý nghĩa với thanh toán thông thường.

Hãy giữ core contract tập trung vào năng lực chung. Diễn đạt nhu cầu trả góp qua capability riêng, có thể kiểm thử và quản lý độc lập.

## 3. Bắt đầu từ consumer và ngữ cảnh sử dụng

Một hợp đồng chỉ có ý nghĩa khi biết ai sử dụng nó và để làm gì. Cùng một từ như Customer, Order hoặc Payment có thể mang ý nghĩa khác nhau ở các bounded context.

Ví dụ:

- Checkout cần biết người mua, số tiền phải trả và kết quả thanh toán.
- Risk cần biết tín hiệu rủi ro và quyết định cho phép hay từ chối.
- Accounting cần biết bút toán, tài khoản và thời điểm ghi nhận.
- Refund cần biết khoản thanh toán gốc, số tiền hoàn và trạng thái hoàn tiền.

Nếu dùng một PaymentContext khổng lồ chứa mọi trường của bốn luồng, mỗi thay đổi của Accounting có thể làm Checkout phải cập nhật dependency dù không dùng thông tin đó.

Một cách tiếp cận tốt:

1. Xác định consumer và quyết định mà consumer cần thực hiện.
2. Xác định dữ liệu tối thiểu có ngữ nghĩa rõ để đưa ra quyết định.
3. Xác định điều gì là bất biến của hợp đồng.
4. Đặt dữ liệu đặc thù trong hợp đồng hoặc mô hình thuộc đúng bounded context.
5. Dùng adapter để chuyển đổi giữa mô hình bên ngoài và mô hình nội bộ.

Consumer nên phụ thuộc vào khái niệm mà nó hiểu, không phụ thuộc vào mô hình tổng hợp chỉ vì mô hình đó đã tồn tại.

## 4. Giữ core contract nhỏ nhưng có ngữ nghĩa đầy đủ

Một interface ổn định thường có ít operation, nhưng mỗi operation cần mô tả đủ ý nghĩa để consumer không phải đoán.

Ví dụ:

~~~java
public interface PaymentPort {
    PaymentOutcome charge(PaymentRequest request);
}

public record PaymentRequest(
        OrderId orderId,
        Money amount,
        IdempotencyKey idempotencyKey
) {}

public sealed interface PaymentOutcome
        permits PaymentAuthorized, PaymentCaptured,
                PaymentDeclined, PaymentPending, PaymentUnknown {}
~~~

Core contract nêu được yêu cầu thanh toán và các loại kết quả quan trọng. Nó không cần bộc lộ SDK của nhà cung cấp, HTTP response, database entity hoặc cấu trúc nội bộ của adapter.

Một hợp đồng nhỏ nhưng mơ hồ vẫn không ổn. Ví dụ, boolean charge(...) không cho biết false nghĩa là bị từ chối, timeout hay lỗi kỹ thuật. Consumer có thể xử lý sai khi giao dịch đã được provider nhận nhưng phản hồi bị mất.

Do đó, hãy tối ưu cho **ít khái niệm nhưng đủ ngữ nghĩa**, không phải ít dòng code hoặc ít tham số bằng mọi giá.

## 5. Mở rộng bằng capability interface

Khi một số consumer cần khả năng đặc thù, có thể định nghĩa interface riêng cho capability đó. Consumer thông thường chỉ phụ thuộc vào core contract; consumer có nhu cầu chuyên biệt phụ thuộc thêm capability tương ứng.

Ví dụ:

~~~java
public interface PaymentPort {
    PaymentOutcome charge(PaymentRequest request);
}

public interface InstallmentPaymentPort {
    InstallmentPlan createPlan(InstallmentRequest request);
}
~~~

Checkout thông thường chỉ cần PaymentPort:

~~~java
public final class StandardCheckout {
    private final PaymentPort payments;

    public StandardCheckout(PaymentPort payments) {
        this.payments = payments;
    }
}
~~~

Luồng trả góp phụ thuộc vào capability chuyên biệt:

~~~java
public final class InstallmentCheckout {
    private final PaymentPort payments;
    private final InstallmentPaymentPort installments;

    public InstallmentCheckout(
            PaymentPort payments,
            InstallmentPaymentPort installments
    ) {
        this.payments = payments;
        this.installments = installments;
    }
}
~~~

Việc tách capability giúp consumer không phải biết các method không liên quan. Adapter hoặc provider có thể triển khai cả hai interface nếu thực sự hỗ trợ.

Không nên tạo interface mới cho từng method hoặc từng consumer nếu chúng cùng một capability và cùng vòng đời thay đổi. Tách khi có khác biệt về ngữ nghĩa, quyền, owner hoặc khả năng hỗ trợ.

## 6. Mở rộng qua strategy hoặc policy khi khác biệt là quy tắc

Không phải mọi nhu cầu đặc thù đều cần thay đổi contract của service. Nếu khác biệt là một quy tắc có thể thay thế, dùng strategy hoặc policy:

~~~java
public interface ShippingEligibilityPolicy {
    EligibilityResult evaluate(ShippingRequest request);
}
~~~

Các bounded context hoặc thị trường có thể cung cấp policy phù hợp:

~~~java
public final class DomesticShippingPolicy
        implements ShippingEligibilityPolicy {
    @Override
    public EligibilityResult evaluate(ShippingRequest request) {
        // Quy tắc vận chuyển nội địa
        ...
    }
}
~~~

~~~java
public final class CrossBorderShippingPolicy
        implements ShippingEligibilityPolicy {
    @Override
    public EligibilityResult evaluate(ShippingRequest request) {
        // Quy tắc vận chuyển xuyên biên giới
        ...
    }
}
~~~

Application service phụ thuộc vào policy interface. Quy tắc đặc thù được đặt trong implementation có ownership phù hợp. Điều này giúp core flow ổn định mà không biến một method thành tập hợp nhiều cờ như isDomestic, requiresCustoms, usePartnerRate và specialHandling.

Strategy phù hợp khi khác biệt là hành vi có thể thay thế. Nếu khác biệt là một khái niệm nghiệp vụ mới với dữ liệu và vòng đời riêng, hãy xem xét model hoặc port chuyên biệt thay vì ép vào một strategy tổng quát.

## 7. Adapter chuyển đổi giữa hợp đồng chung và mô hình đặc thù

Một hệ thống bên ngoài có thể cung cấp dữ liệu rất rộng hoặc mang semantics riêng. Adapter giúp cô lập những chi tiết đó:

~~~mermaid
flowchart LR
    U[Application use case]
    P[Stable port]
    A[Provider adapter]
    X[External provider API]
    U --> P
    P --> A
    A --> X
    A -. "Mapping / translation" .-> M[Internal model]
~~~

Ví dụ provider trả về nhiều trạng thái:

~~~java
enum ProviderPaymentStatus {
    ACCEPTED,
    CAPTURED,
    REJECTED,
    REVIEW,
    UNKNOWN_PROVIDER_STATE
}
~~~

Adapter ánh xạ trạng thái provider sang ngữ nghĩa nội bộ:

~~~java
PaymentOutcome map(ProviderPaymentResponse response) {
    return switch (response.status()) {
        case ACCEPTED ->
                new PaymentAuthorized(response.reference());
        case CAPTURED ->
                new PaymentCaptured(response.reference());
        case REJECTED ->
                new PaymentDeclined(response.reasonCode());
        case REVIEW ->
                new PaymentPending(response.reference());
        case UNKNOWN_PROVIDER_STATE ->
                new PaymentUnknown(response.reference());
    };
}
~~~

Ví dụ cần được điều chỉnh theo semantics thật của provider. ACCEPTED được ánh xạ thành authorized, còn CAPTURED là đã thu tiền; REVIEW vẫn đang chờ và trạng thái không nhận diện được cần được giữ thành unknown để xử lý hoặc đối soát. Không được gộp trạng thái chỉ để làm interface nhỏ hơn nếu consumer cần phân biệt chúng để ra quyết định đúng.

Adapter bảo vệ core khỏi kiểu dữ liệu và thuật ngữ của provider, nhưng không được làm mất thông tin nghiệp vụ quan trọng. Nếu core cần phân biệt một kết quả, hãy biểu diễn rõ trong hợp đồng nội bộ.

## 8. Khi nào nên tạo hợp đồng đặc thù?

Một hợp đồng đặc thù có thể hợp lý khi:

- Chỉ một bounded context sở hữu khái niệm đó.
- Consumer cần một hành vi hoặc dữ liệu không có ngữ nghĩa chung.
- Nhu cầu có vòng đời thay đổi khác với core contract.
- Quyền truy cập hoặc rủi ro của capability khác đáng kể.
- Việc thêm nó vào hợp đồng chung sẽ tạo nhiều trường tùy chọn hoặc trạng thái không hợp lệ.
- Có thể xác định owner và consumer cụ thể.

Ví dụ, RefundPort có thể là hợp đồng riêng thay vì thêm refund() vào mọi interface thanh toán nếu refund có quy trình, trạng thái, quyền và semantics riêng.

Ngược lại, không nên tạo một interface riêng chỉ vì một consumer muốn đổi tên method hoặc truyền thêm một tham số kỹ thuật không có ngữ nghĩa. Khi đó, có thể dùng adapter, method overload hoặc cấu hình nội bộ mà không thay đổi hợp đồng công khai.

## 9. Tránh hợp đồng tổng quát với quá nhiều trường tùy chọn

Một API tổng quát có thể trông linh hoạt:

~~~java
public record PaymentRequest(
        OrderId orderId,
        Money amount,
        boolean installment,
        Integer installmentCount,
        LocalDate firstDueDate,
        String financingPlan,
        String walletToken,
        String bankCode,
        String recurringSchedule,
        String merchantSpecificData
) {}
~~~

Nhưng nó tạo ra nhiều trạng thái kết hợp:

- installment = false nhưng installmentCount vẫn có giá trị.
- financingPlan có thể không hợp lệ với walletToken.
- bankCode bắt buộc ở provider này nhưng không được dùng ở provider khác.
- recurringSchedule có thể có ngữ nghĩa khác nhau giữa consumer.
- merchantSpecificData không có schema hoặc owner rõ.

Consumer phải hiểu các quy tắc ngầm và kiểm tra tổ hợp trường. Một thay đổi ở capability trả góp có thể tác động mọi consumer của PaymentRequest.

Có thể tách phần chung và phần chuyên biệt:

~~~java
public record PaymentRequest(
        OrderId orderId,
        Money amount,
        IdempotencyKey idempotencyKey
) {}

public record InstallmentRequest(
        PaymentRequest payment,
        int installmentCount,
        LocalDate firstDueDate,
        FinancingPlanId planId
) {}
~~~

InstallmentRequest chỉ được dùng bởi capability trả góp. Nếu một provider cần dữ liệu riêng, adapter có thể giữ cấu hình nội bộ hoặc dùng một hợp đồng provider-specific tại ranh giới adapter. Tránh biến Map<String, Object> thành nơi chứa các field không được quản lý.

## 10. Đừng tổng quát hóa chỉ để tránh lặp lại

Hai consumer có thể có code giống nhau nhưng lý do thay đổi khác nhau. Nếu gom chúng vào một interface chung, một thay đổi ở consumer A có thể ảnh hưởng consumer B.

Ví dụ, CustomerAddress trong checkout và CustomerAddress trong tax calculation có thể có một số trường trùng nhau, nhưng:

- Checkout quan tâm địa chỉ giao hàng và hướng dẫn giao nhận.
- Tax calculation quan tâm jurisdiction, mã vùng và quy tắc xác định nơi tính thuế.

Một kiểu dùng chung với hàng chục field tùy chọn có thể kết hợp hai mô hình có ngữ nghĩa khác nhau. Có thể chia thành:

~~~java
public record DeliveryAddress(
        String recipient,
        String street,
        String district,
        String postalCode
) {}

public record TaxLocation(
        CountryCode country,
        RegionCode region,
        PostalCode postalCode
) {}
~~~

Nếu có phần dữ liệu thật sự chung, có thể tạo value object nhỏ như PostalCode hoặc CountryCode. Không cần tạo một CustomerAddress tổng quát chỉ để tránh lặp vài field.

Nguyên tắc là chia sẻ khái niệm khi semantics thực sự giống nhau, không chỉ vì tên hoặc cấu trúc dữ liệu giống nhau.

## 11. Giữ ổn định bằng versioning và thay đổi tương thích

Khi hợp đồng cần phát triển, hãy ưu tiên thay đổi cho phép consumer nâng cấp theo nhịp riêng:

- Thêm field optional có default semantics rõ.
- Thêm endpoint hoặc operation mới trong khi giữ operation cũ.
- Deprecate API cũ trước khi loại bỏ.
- Dùng expand-contract cho schema.
- Chạy contract test trên các consumer quan trọng.
- Công bố thời gian hỗ trợ và migration guide.

Ví dụ thêm phương thức tìm kiếm mới:

~~~java
public interface CustomerDirectory {
    Optional<CustomerSummary> findById(CustomerId id);

    default List<CustomerSummary> findByEmail(EmailAddress email) {
        throw new UnsupportedOperationException(
                "Email search is not supported"
        );
    }
}
~~~

Đây chỉ là ví dụ minh họa và không phải cách mặc định để thêm capability. Một default method ném UnsupportedOperationException có thể khiến consumer tưởng mọi implementation đều hỗ trợ. Nếu capability không được bảo đảm cho tất cả provider, interface riêng như CustomerSearchByEmail thường diễn đạt chính xác hơn.

SemVer có thể hỗ trợ phân loại thay đổi:

| Thay đổi | Version thường dùng | Điều cần xác minh |
| --- | --- | --- |
| Sửa lỗi giữ nguyên contract | PATCH | Không đổi semantics ngoài ý muốn |
| Thêm capability tương thích | MINOR | Consumer cũ tiếp tục hoạt động |
| Xóa method hoặc đổi semantics không tương thích | MAJOR | Migration và consumer impact |
| Thêm field optional | Thường MINOR | Serializer, default và unknown field |
| Đổi field optional thành bắt buộc | Có thể MAJOR | Consumer và dữ liệu cũ |

Tăng version không tự làm thay đổi an toàn. Cần test source/binary compatibility, schema compatibility và semantics theo cách consumer sử dụng.

## 12. Quản lý trường mở rộng và extension point

Một số hợp đồng cần khả năng mở rộng trong tương lai. Có thể dùng extension point nhưng phải đặt giới hạn rõ.

### Extension interface

Khi cần thêm capability độc lập, consumer có thể phụ thuộc vào interface chuyên biệt.

### Strategy registry

Khi cần chọn hành vi theo loại hoặc key, một registry hẹp có thể trả về strategy tương ứng. Registry chỉ nên quản lý một họ capability có ngữ nghĩa thống nhất.

### Typed extension data

Khi một thao tác có phần dữ liệu mở rộng thuộc một loại đã biết, dùng kiểu cụ thể thay vì map tùy ý:

~~~java
public sealed interface DeliveryPreference
        permits StandardDelivery, ScheduledDelivery {}

public record StandardDelivery() implements DeliveryPreference {}

public record ScheduledDelivery(
        LocalDate date,
        TimeWindow window
) implements DeliveryPreference {}
~~~

Consumer có thể xử lý các biến thể đã được định nghĩa và compiler giúp phát hiện trường hợp chưa xử lý. Nếu extension đến từ plugin ngoài và không thể liệt kê trước, cần schema/version/validation rõ và giữ việc giải mã ở adapter.

### Map hoặc metadata tùy ý

Map mở như Map<String, Object> chỉ phù hợp ở ranh giới thật sự cần metadata mở, ví dụ header hoặc extension do bên thứ ba định nghĩa. Nó cần namespace, schema, giới hạn kích thước, quy tắc unknown key và validation. Không dùng map mở làm mô hình nghiệp vụ chính vì contract trở nên không thể khám phá bằng kiểu.

## 13. Đặt ranh giới theo lý do thay đổi

Một cách kiểm tra hợp đồng có đang bị tổng quát hóa quá mức là xem các phần của nó thay đổi vì cùng một lý do hay không.

Nếu trường installmentCount chỉ thay đổi khi sản phẩm tài chính thay đổi, còn idempotencyKey thay đổi theo quy tắc xử lý thanh toán chung, chúng có thể thuộc các capability khác nhau.

Hãy xem xét:

- Các consumer có cùng cách diễn giải field không?
- Các phần có cùng owner không?
- Các phần có cùng tốc độ và chính sách version không?
- Một thay đổi có thường buộc consumer không liên quan nâng cấp không?
- Có consumer nào chỉ dùng một phần nhỏ của contract lớn không?
- Các trường tùy chọn có tạo ra tổ hợp không hợp lệ không?

Nếu nhiều phần có lý do thay đổi độc lập, tách chúng thành capability hoặc hợp đồng riêng. Nếu chúng luôn thay đổi cùng nhau và có cùng semantics, giữ chung có thể đơn giản hơn.

## 14. Dùng adapter để bảo vệ nhu cầu đặc thù của consumer

Consumer đôi khi cần một mô hình dễ sử dụng hơn API ngoài. Adapter có thể chuyển đổi một hợp đồng chung thành mô hình đặc thù nội bộ:

~~~java
public interface ShippingQuotePort {
    ShippingQuote quote(ShippingRequest request);
}

public record ShippingRequest(
        DeliveryAddress destination,
        List<Parcel> parcels
) {}
~~~

Một use case giao hàng theo lịch có thể giữ dữ liệu lịch trong mô hình của chính nó rồi chuyển đổi sang request chung và dùng capability riêng để đặt lịch:

~~~java
public interface ScheduledDeliveryPort {
    ScheduleResult schedule(
            ShippingQuoteId quoteId,
            DeliverySchedule schedule
    );
}
~~~

Use case phụ thuộc vào hai hợp đồng vì nó thực sự cần hai năng lực. Consumer giao hàng tiêu chuẩn chỉ cần ShippingQuotePort. Provider adapter có thể triển khai ScheduledDeliveryPort khi hỗ trợ lịch giao.

Không nên đưa DeliverySchedule vào mọi ShippingRequest nếu nhiều consumer không có khái niệm đó. Cũng không nên làm adapter tự suy đoán ngày giao từ một chuỗi tùy ý. Dữ liệu đặc thù phải được truyền qua một hợp đồng có kiểu và ngữ nghĩa rõ.

## 15. Đánh giá chi phí của hai cực thiết kế

| Lựa chọn | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Một contract tổng quát cho mọi consumer | Ít interface, dễ chia sẻ ban đầu | Nhiều field tùy chọn, semantics mơ hồ, thay đổi lan rộng |
| Interface riêng cho mọi trường hợp | Consumer có API sát nhu cầu | Trùng lặp, nhiều version và nhiều adapter phải duy trì |
| Core contract + capability extension | Giữ phần chung ổn định và tách nhu cầu riêng | Cần xác định đúng ranh giới và quản lý capability |
| Consumer-specific adapter | Bảo vệ mô hình nội bộ và cô lập provider | Thêm mapping và cần test mapping |
| Context object tổng quát | Dễ truyền dữ liệu và dependency | Có thể biến thành service locator hoặc data bag |
| Typed request theo nghiệp vụ | Ngữ nghĩa rõ, compiler hỗ trợ | Có thể cần nhiều kiểu cho các use case khác nhau |

Không có lựa chọn tối ưu trong mọi trường hợp. Hãy so sánh chi phí thay đổi, chi phí vận hành, khả năng test và số consumer bị ảnh hưởng qua nhiều lần phát triển, thay vì chỉ đếm số interface.

## 16. Ví dụ quyết định: một API hay hai capability?

Giả sử một hệ thống giao hàng có hai nhu cầu:

- Tính giá và thời gian giao tiêu chuẩn.
- Đặt một khung giờ giao cụ thể và giữ chỗ.

Phương án A: một interface tổng quát:

~~~java
public interface ShippingService {
    ShippingResult execute(
            ShippingRequest request,
            boolean schedule,
            LocalDate date,
            TimeWindow window,
            boolean reserveSlot
    );
}
~~~

Consumer phải biết tổ hợp tham số nào hợp lệ. Implementation có thể có nhiều nhánh và trạng thái không hợp lệ như schedule = false nhưng vẫn truyền date/window.

Phương án B: hai capability:

~~~java
public interface ShippingQuotePort {
    ShippingQuote quote(ShippingRequest request);
}

public interface DeliverySchedulingPort {
    ScheduleResult reserve(
            ShippingQuoteId quoteId,
            DeliverySchedule schedule
    );
}
~~~

Consumer tiêu chuẩn chỉ cần quote. Consumer cần đặt lịch phụ thuộc thêm DeliverySchedulingPort. Hợp đồng thể hiện rõ hành động và dữ liệu có ngữ nghĩa riêng.

Phương án B thường phù hợp hơn nếu quote và scheduling có owner, quyền, lifecycle hoặc semantics khác nhau. Nếu mọi quote luôn phải được đặt lịch trong cùng một thao tác và hai hành vi không thể tách, một use case facade có thể điều phối cả hai. Quyết định cần dựa trên nghiệp vụ thực tế, không dựa vào số method.

## 17. Kiểm thử để bảo vệ phần chung và phần đặc thù

Khi có core contract và extension, cần kiểm thử cả hai:

- Contract test của core chạy trên mọi implementation được hỗ trợ.
- Test riêng cho capability chuyên biệt.
- Adapter test xác minh mapping giữa provider model và internal model.
- Consumer test xác minh use case chỉ phụ thuộc capability nó cần.
- Compatibility test xác nhận consumer cũ vẫn hoạt động khi extension được thêm.

Ví dụ, nếu PaymentPort có hai adapter, contract suite cần chạy trên cả hai. Nếu chỉ một adapter hỗ trợ InstallmentPaymentPort, test của capability trả góp chỉ chạy trên adapter đó và consumer chuyên biệt.

Không nên giả định một fake implementation đại diện đầy đủ cho provider thật. Contract test giúp chia sẻ các assertion về hành vi; integration test vẫn cần xác minh protocol, transaction và error mapping thực tế.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đưa mọi nhu cầu vào một interface | API phình to và consumer phụ thuộc phần không dùng | Giữ core contract và tách capability |
| Thêm nhiều field tùy chọn | Tổ hợp dữ liệu không hợp lệ và semantics khó hiểu | Typed request theo use case |
| Tạo interface riêng cho từng consumer nhỏ | Trùng lặp và tăng chi phí duy trì | Chia sẻ khi ngữ nghĩa và lý do thay đổi thực sự chung |
| Dùng map tùy ý làm domain model | Không kiểm tra kiểu, khó khám phá và version | Dùng kiểu dữ liệu rõ; giới hạn map ở adapter |
| Adapter làm mất khác biệt nghiệp vụ | Consumer ra quyết định sai | Giữ đủ semantics trong internal contract |
| Gộp trạng thái chỉ để contract nhỏ | Mơ hồ giữa pending, declined, authorized và captured | Biểu diễn kết quả theo ý nghĩa thực |
| Dùng default method giả hỗ trợ capability | Consumer gọi được API nhưng runtime thất bại | Interface capability riêng hoặc capability discovery rõ |
| Chia sẻ DTO giữa bounded context khác nghĩa | Thay đổi một nhóm lan sang nhóm khác | Mô hình nội bộ và adapter mapping |
| Versioning nhưng không test consumer | Có thể giữ binary nhưng phá semantics | Contract, compatibility và consumer tests |

## 19. Quy trình thiết kế hoặc thay đổi một hợp đồng

Khi một consumer yêu cầu thêm khả năng hoặc biểu đạt đặc thù, hãy làm theo:

1. **Xác định consumer.** Ai cần khả năng này và họ đang giải quyết quyết định nào?
2. **Viết semantics.** Mô tả đầu vào, đầu ra, lỗi, side effect và invariant bằng ngôn ngữ nghiệp vụ.
3. **Tách phần chung.** Những điều nào được tất cả consumer hiểu và cần giữ ổn định?
4. **Nhận diện khác biệt.** Phần nào chỉ thuộc một bounded context, provider hoặc capability?
5. **Chọn cách mở rộng.** Capability interface, strategy, adapter, typed extension hoặc contract riêng.
6. **Kiểm tra cohesion.** Các field và operation trong một contract có cùng lý do thay đổi không?
7. **Đánh giá consumer impact.** Thay đổi có buộc consumer không dùng capability nâng cấp không?
8. **Định nghĩa compatibility.** Source, binary, schema và semantic compatibility cần được bảo đảm tới đâu?
9. **Viết contract test.** Kiểm tra hành vi chung và riêng trên implementation liên quan.
10. **Công bố migration.** Version, deprecation, thời gian hỗ trợ và cách rollback.

Checklist review:

- Hợp đồng có thể được diễn giải rõ mà không cần đọc implementation không?
- Core contract chỉ chứa semantics thật sự chung không?
- Nhu cầu đặc thù có owner và consumer rõ không?
- Có field tùy chọn nào tạo tổ hợp không hợp lệ không?
- Có thể dùng capability interface thay cho cờ điều khiển không?
- Adapter có giữ đủ thông tin nghiệp vụ khi mapping không?
- Consumer có bị buộc phụ thuộc vào extension không sử dụng không?
- Version và deprecation policy đã rõ chưa?
- Contract test có bao phủ mọi implementation được hỗ trợ không?
- Có lộ trình chuyển đổi cho consumer hiện tại không?

## 20. Kết luận

Hợp đồng ổn định cần bảo vệ ngữ nghĩa chung mà nhiều consumer dựa vào, còn nhu cầu đặc thù cần được diễn đạt tại đúng ranh giới và đúng owner. Một contract tổng quát chứa mọi trường hợp sẽ tạo API mơ hồ và kéo các consumer không liên quan vào cùng vòng đời thay đổi. Quá nhiều interface riêng lại làm tăng trùng lặp và chi phí quản lý.

Hãy bắt đầu từ consumer, xác định phần semantics chung, giữ core contract nhỏ nhưng đầy đủ, rồi mở rộng bằng capability interface, strategy, adapter hoặc hợp đồng chuyên biệt khi có lý do thay đổi độc lập. Dùng versioning, contract test và migration có kiểm soát để consumer có thể nâng cấp theo nhịp riêng. Cân bằng tốt giúp hợp đồng vừa ổn định vừa diễn đạt chính xác nhu cầu, nhờ đó giảm phối hợp không cần thiết mà vẫn giữ thiết kế rõ ràng.
