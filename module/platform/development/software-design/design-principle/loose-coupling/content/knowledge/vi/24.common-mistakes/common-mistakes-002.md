# Tạo nhiều lớp chuyển tiếp nhưng không che giấu chi tiết

Khi muốn giảm liên kết giữa các thành phần, nhóm phát triển thường thêm interface, service, manager, helper, gateway hoặc wrapper vào giữa caller và dependency. Mỗi lớp có thể làm sơ đồ kiến trúc trông có vẻ tách biệt hơn. Nhưng nếu một lời gọi chỉ đi qua nhiều phương thức chuyển tiếp, mọi lớp vẫn dùng cùng kiểu dữ liệu, cùng exception và cùng khái niệm của implementation bên dưới, phụ thuộc thực tế chưa được cách ly.

**Một lớp trung gian chỉ tạo giá trị khi nó sở hữu một trách nhiệm hoặc ranh giới rõ ràng: chuyển đổi hợp đồng, áp dụng policy, điều phối capability, quản lý tài nguyên hoặc bảo vệ một quy tắc.** Lớp chỉ đổi tên phương thức rồi chuyển nguyên tham số và kết quả thường không tạo abstraction hữu ích. Nó làm call chain dài hơn, tăng chi phí đọc, debug, kiểm thử và bảo trì, trong khi caller vẫn phải biết chi tiết của dependency.

Bài học này giúp nhận diện chuỗi lớp chuyển tiếp (pass-through layers), phân biệt wrapper rỗng với adapter, facade, decorator và proxy có trách nhiệm, đánh giá abstraction leakage, lần theo tác động của thay đổi và rút gọn kiến trúc mà vẫn giữ hợp đồng cộng tác rõ ràng. Nội dung hướng tới thiết kế thành phần liên kết lỏng để thay đổi implementation không tạo tác động dây chuyền.

## 1. Nhận diện lớp chuyển tiếp không tạo giá trị

Một lớp chuyển tiếp nhận lời gọi từ caller, gọi ngay dependency tiếp theo và trả lại kết quả gần như nguyên vẹn. Nó không thay đổi hợp đồng, không bảo vệ quy tắc, không kiểm soát tài nguyên và không thêm hành vi có ý nghĩa.

Ví dụ:

~~~java
public class PaymentService {
    private final PaymentClient client;

    public PaymentService(PaymentClient client) {
        this.client = client;
    }

    public PaymentResponse create(PaymentRequest request) {
        return client.create(request);
    }
}
~~~

Nếu PaymentService không làm gì ngoài chuyển tiếp, caller vẫn cần biết PaymentRequest và PaymentResponse của client. Khi client đổi tên kiểu hoặc thay exception, PaymentService và caller vẫn có thể phải đổi theo. Lớp trung gian không tạo ra ranh giới có ý nghĩa.

### 1.1. Dấu hiệu của pass-through layer

Một lớp có nguy cơ chỉ chuyển tiếp khi:

- phương thức công khai gần như trùng tên và chữ ký với dependency;
- tham số được truyền nguyên vẹn xuống lớp dưới;
- kết quả được trả nguyên vẹn lên caller;
- exception của dependency đi xuyên qua không có quy ước;
- lớp không sở hữu policy, state, mapping hoặc lifecycle;
- bỏ lớp đó đi không làm thay đổi hành vi hay vị trí của một trách nhiệm;
- caller vẫn import kiểu hoặc package của implementation bên dưới.

Một dấu hiệu riêng lẻ chưa đủ kết luận. Ví dụ, một lớp chỉ chuyển tiếp có thể là điểm instrumentation hoặc decorator trong một hệ thống có chủ đích. Cần xem mục tiêu và trách nhiệm của nó.

### 1.2. Nhiều lớp không đồng nghĩa với nhiều ranh giới

Một call chain có thể trông như sau:

~~~text
CheckoutController
    -> CheckoutService
        -> PaymentManager
            -> PaymentFacade
                -> PaymentGateway
                    -> PaymentClient
                        -> Provider SDK
~~~

Nếu PaymentManager và PaymentFacade chỉ truyền nguyên ProviderRequest, ProviderResponse và ProviderException, caller vẫn bị ràng buộc vào API ngoài. Những lớp này chưa tạo ranh giới hợp đồng.

### 1.3. Độ dài call chain không phải thước đo duy nhất

Không phải mọi call chain dài đều xấu. Một quy trình có thể đi qua nhiều thành phần vì mỗi thành phần có trách nhiệm khác nhau:

- controller chuyển HTTP input thành command;
- application service điều phối use case;
- domain service thực thi quy tắc;
- repository lưu aggregate;
- adapter chuyển đổi sang database hoặc API ngoài.

Điều cần đánh giá là mỗi lớp có lý do tồn tại độc lập và có bảo vệ một hợp đồng hay không. Một hệ thống có nhiều lớp trách nhiệm rõ vẫn có thể dễ hiểu; một hệ thống ít lớp nhưng để SDK lan khắp domain vẫn có thể liên kết chặt.

## 2. Phân biệt số lớp với mức độ cách ly

Số lượng lớp là đặc điểm cấu trúc. Mức độ cách ly phụ thuộc vào điều caller biết, điều caller được phép làm và phạm vi thay đổi khi implementation đổi.

### 2.1. Chuỗi chuyển tiếp giữ nguyên chi tiết

~~~mermaid
flowchart LR
    A["Checkout"] --> B["PaymentService"]
    B --> C["PaymentManager"]
    C --> D["PaymentClient"]
    D --> E["Provider SDK"]
~~~

Nếu các lớp B và C chỉ gọi tiếp cùng một phương thức với cùng dữ liệu, caller vẫn bị ràng buộc vào mô hình của Provider SDK. Các lớp này chưa tạo hợp đồng riêng.

### 2.2. Một adapter có hợp đồng thuộc ứng dụng

~~~mermaid
flowchart LR
    A["Checkout"]
    P["PaymentPort"]
    D["Provider Adapter"]
    S["Provider SDK"]
    A --> P
    D -. "implements" .-> P
    D --> S
~~~

Checkout chỉ biết PaymentPort với kiểu dữ liệu thuộc ứng dụng. Adapter chuyển đổi sang SDK, ánh xạ kết quả và chuẩn hóa lỗi. Khi SDK thay đổi, tác động chủ yếu nằm trong adapter.

### 2.3. Đặt câu hỏi về khả năng thay đổi

Hãy tưởng tượng đổi Provider A sang Provider B:

- Có phải sửa CheckoutService không?
- Có phải đổi DTO mà domain đang dùng không?
- Exception của Provider A có xuất hiện trong controller không?
- Có phải thay đổi mọi module đang gọi PaymentClient?
- Có phải cập nhật nhiều lớp chỉ vì tên phương thức SDK đổi?

Nếu câu trả lời là có, các lớp trung gian chưa bảo vệ được caller. Đếm số lớp không thay thế được việc truy vết phụ thuộc và tác động thay đổi.

## 3. Vì sao wrapper rỗng thường làm thiết kế tệ hơn?

Mỗi lớp thêm vào có chi phí. Nó tạo thêm tên, file, API, điểm đặt breakpoint, cấu hình, test và trách nhiệm review.

### 3.1. Tăng chi phí đọc và lần theo luồng

Người đọc phải mở nhiều file để tìm nơi hành vi thực sự diễn ra. Nếu tên lớp chung chung như Manager, Helper hoặc Processor, vai trò còn khó hiểu hơn.

### 3.2. Tăng số điểm cần sửa mà không giảm phạm vi thay đổi

Nếu SDK đổi phương thức createPayment thành authorize, nhóm có thể phải đổi:

- PaymentClientWrapper;
- PaymentGateway;
- PaymentManager;
- PaymentService;
- test của từng lớp.

Nếu các lớp chỉ chuyển tiếp, việc thêm chúng không làm giảm tác động của thay đổi. Nó chỉ nhân số nơi phải cập nhật.

### 3.3. Tạo ảo giác có abstraction

Một interface tên PaymentService không phải abstraction hữu ích nếu nó chỉ phản chiếu nguyên API của SDK. Caller vẫn phụ thuộc vào khái niệm, trạng thái và lỗi của nhà cung cấp.

Abstraction cần mô tả nhu cầu của phía sử dụng. Nó không nên là bản sao đổi tên của implementation.

### 3.4. Làm mờ nơi đặt policy

Nếu retry nằm ở wrapper, timeout nằm ở manager, mapping lỗi nằm ở service và circuit breaker nằm ở client config mà không có owner rõ, khó biết policy nào có hiệu lực và liệu chúng có bị áp dụng nhiều lần.

### 3.5. Làm test kiểm tra sự chuyển tiếp thay vì hành vi

Test cho từng wrapper có thể chỉ xác nhận phương thức lớp dưới đã được gọi. Nhiều test như vậy tạo cảm giác coverage cao nhưng không kiểm tra hợp đồng ứng dụng hoặc hành vi nghiệp vụ.

### 3.6. Tăng nguy cơ cấu hình sai

Mỗi lớp có thể thêm dependency, qualifier, property hoặc lifecycle riêng. Nếu các lớp chỉ chuyển tiếp, cấu hình tăng mà không tạo năng lực mới.

## 4. Phân biệt các loại lớp trung gian

Không nên gộp mọi lớp ở giữa thành wrapper rỗng. Adapter, facade, decorator và proxy có mục tiêu khác nhau. Một lớp có thể kết hợp nhiều vai trò, nhưng trách nhiệm phải rõ.

### 4.1. Adapter: chuyển đổi hợp đồng

Adapter chuyển giao diện hoặc mô hình của một bên sang hợp đồng mà bên kia cần.

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(PaymentAuthorization request);
}

public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }

    @Override
    public AuthorizationResult authorize(PaymentAuthorization request) {
        ProviderRequest providerRequest = new ProviderRequest(
            request.orderId().value(),
            request.amount().minorUnits(),
            request.amount().currency().code()
        );

        ProviderResponse response = client.create(providerRequest);
        return PaymentMapper.toApplicationResult(response);
    }
}
~~~

Adapter có trách nhiệm mapping và bảo vệ caller khỏi kiểu của provider. Đây là một lý do cụ thể để tồn tại.

### 4.2. Facade: cung cấp capability đơn giản hơn

Facade gom một quy trình hoặc nhiều API phức tạp thành một capability dễ dùng:

~~~java
public class CheckoutPaymentFacade {
    private final CustomerReferenceQuery customers;
    private final PaymentAuthorization payments;

    public CheckoutPaymentFacade(
            CustomerReferenceQuery customers,
            PaymentAuthorization payments) {
        this.customers = customers;
        this.payments = payments;
    }

    public AuthorizationResult authorize(OrderPayment command) {
        CustomerReference reference =
            customers.referenceFor(command.customerId());
        return payments.authorize(
            command.toAuthorization(reference)
        );
    }
}
~~~

Facade có thể tạo giá trị nếu caller thực sự cần một thao tác ở mức cao hơn và orchestration đó thuộc trách nhiệm của facade. Nếu nó chỉ gọi một method khác cùng chữ ký, nó không đơn giản hóa gì.

### 4.3. Decorator: bổ sung hành vi quanh một hợp đồng

Decorator giữ cùng interface nhưng thêm một hành vi như metric, cache hoặc policy:

~~~java
public final class TimedPaymentPort implements PaymentPort {
    private final PaymentPort delegate;
    private final Timer timer;

    public TimedPaymentPort(PaymentPort delegate, Timer timer) {
        this.delegate = delegate;
        this.timer = timer;
    }

    @Override
    public AuthorizationResult authorize(PaymentAuthorization request) {
        return timer.record(
            () -> delegate.authorize(request)
        );
    }
}
~~~

Decorator chuyển tiếp lời gọi nhưng có mục đích rõ: đo thời gian thực thi. Nó nên giữ đúng semantics của hợp đồng và không tự ý thay đổi kết quả.

### 4.4. Proxy: kiểm soát truy cập hoặc thực thi

Proxy đại diện cho một đối tượng khác và có thể kiểm soát quyền truy cập, lazy loading, remote invocation hoặc transaction boundary. Proxy thường do framework tạo tự động.

Một proxy có giá trị khi hành vi kiểm soát là trách nhiệm được xác định. Không nên thêm proxy thủ công nếu framework đã cung cấp cơ chế tương đương và lớp mới không thêm chính sách.

### 4.5. Anti-Corruption Layer: bảo vệ mô hình miền

ACL chuyển đổi ngôn ngữ, trạng thái và mô hình của hệ thống ngoài để domain không phải sử dụng khái niệm của bên kia. Nó có thể gồm adapter, mapper, translator và facade.

ACL phù hợp khi mô hình ngoài khác đáng kể hoặc có nguy cơ làm sai lệch ngôn ngữ nghiệp vụ. Một wrapper chỉ đổi tên method không phải ACL.

## 5. Phát hiện abstraction leakage

Abstraction leakage xảy ra khi chi tiết mà abstraction được cho là che giấu vẫn xuất hiện trong hợp đồng hoặc hành vi của caller.

### 5.1. Kiểu dữ liệu của provider xuất hiện ở caller

~~~java
public interface PaymentPort {
    ProviderPaymentResponse create(
        ProviderPaymentRequest request
    );
}
~~~

Interface này không che giấu SDK. Caller vẫn cần biết kiểu request và response của provider.

Hợp đồng thuộc ứng dụng nên dùng các kiểu như PaymentAuthorization và AuthorizationResult.

### 5.2. Exception của provider đi xuyên qua

Nếu caller phải bắt ProviderRateLimitException hoặc ProviderDeclinedException, nó vẫn phụ thuộc vào cách provider biểu diễn lỗi.

Adapter nên ánh xạ lỗi theo ngữ nghĩa mà caller cần:

- PaymentDeclined;
- PaymentTemporarilyUnavailable;
- PaymentResultUnknown;
- PaymentConfigurationError.

Không gom mọi lỗi thành một exception chung nếu caller cần phân biệt cách xử lý. Cũng không được tự suy đoán kết quả thành công khi provider trả trạng thái chưa xác định.

### 5.3. Trạng thái và thuật ngữ riêng bị lộ

Một interface có thể dùng kiểu PaymentStatus nhưng chứa giá trị như PROVIDER_CAPTURE_PENDING_REVIEW hoặc ACME_RISK_HOLD. Khi caller cần hiểu ý nghĩa riêng của provider, abstraction chưa bảo vệ miền.

Hãy ánh xạ trạng thái sang ngôn ngữ ứng dụng nếu có thể. Nếu trạng thái không thể ánh xạ an toàn, hợp đồng cần biểu diễn rõ một trạng thái chưa xác định hoặc capability riêng.

### 5.4. Caller phải biết thứ tự gọi nội bộ

Ví dụ, caller phải gọi createIntent, sau đó attachCustomer, rồi confirm, rồi pollStatus. Nếu đó là một quy trình thống nhất mà caller không cần điều phối, chi tiết trình tự có thể đang bị lộ.

Một capability cấp cao có thể gom các bước. Nhưng nếu mỗi bước có quyết định nghiệp vụ hoặc transaction riêng, không nên giấu chúng trong facade.

### 5.5. Cấu hình provider rò rỉ vào application

Nếu application service nhận provider account, SDK timeout type hoặc endpoint URL, nó đang biết chi tiết triển khai.

Những giá trị hạ tầng nên được xử lý trong adapter và composition root. Application chỉ nhận dữ liệu hoặc policy thuộc phạm vi nghiệp vụ.

### 5.6. Test buộc phải mock nhiều lớp chuyển tiếp

Nếu unit test Checkout cần mock PaymentService, PaymentManager, PaymentFacade và PaymentClient chỉ để đi qua một lời gọi, kiến trúc có thể có quá nhiều tầng không mang ý nghĩa.

Một port rõ và một fake phù hợp thường đủ để kiểm tra use case. Adapter được kiểm thử riêng tại ranh giới tích hợp.

## 6. Lần theo call chain để tìm lớp dư thừa

Khi review một chuỗi lớp, đừng xóa ngay lớp có tên chung chung. Hãy truy vết từ caller tới nơi hành vi thực sự được thực hiện.

### 6.1. Ghi lại trách nhiệm từng lớp

Ví dụ:

| Lớp | Câu hỏi cần trả lời |
|---|---|
| CheckoutController | Chuyển HTTP request thành command? |
| CheckoutService | Điều phối use case? |
| PaymentManager | Sở hữu policy nào? |
| PaymentFacade | Gom capability nào? |
| PaymentGateway | Chuyển hợp đồng sang provider? |
| PaymentClient | Gửi request theo giao thức nào? |

Nếu không thể mô tả trách nhiệm khác biệt của một lớp ngoài việc gọi lớp tiếp theo, hãy xem xét nó có cần tồn tại không.

### 6.2. So sánh chữ ký qua các tầng

Tìm các phương thức có cùng số lượng tham số, cùng kiểu tham số, cùng kiểu trả về, cùng tên hoặc tên gần giống, và thân phương thức chỉ gọi delegate.

Đây là heuristic hữu ích để phát hiện pass-through, nhưng không phải bằng chứng cuối cùng. Một decorator hoặc proxy có thể cố ý giữ nguyên chữ ký.

### 6.3. Tìm kiểu của implementation bị lộ

Lần theo import và public method signature:

- SDK types;
- provider exceptions;
- ORM entities;
- framework-specific response;
- database row models;
- transport DTO.

Nếu các kiểu này đi qua nhiều tầng tới application hoặc domain, ranh giới có thể đang rò rỉ.

### 6.4. Tìm nơi policy thực sự nằm

Xác định lớp nào chịu trách nhiệm cho retry, timeout, authorization, mapping, validation, transaction, cache, logging/metrics và lifecycle.

Nếu một policy được chia nhỏ hoặc lặp lại ở nhiều lớp, cần làm rõ owner. Không nên gom mọi policy vào một lớp chỉ để giảm số file; mỗi policy nên nằm tại ranh giới có đủ ngữ cảnh và quyền kiểm soát.

### 6.5. Dùng thay đổi giả định để kiểm tra

Giả sử SDK đổi một kiểu response:

1. xác định file đầu tiên phải sửa;
2. lần theo các lớp bị ảnh hưởng;
3. xem caller có phải sửa không;
4. xem test nào thất bại;
5. phân loại thay đổi ở adapter, contract, application hay domain.

Một ranh giới tốt thường giới hạn thay đổi kỹ thuật trong adapter và composition root khi hợp đồng không đổi.

## 7. Ví dụ: chuỗi PaymentService, Manager và Gateway

Giả sử code hiện tại:

~~~java
public class CheckoutService {
    private final PaymentManager paymentManager;

    public CheckoutService(PaymentManager paymentManager) {
        this.paymentManager = paymentManager;
    }

    public PaymentResponse pay(PaymentRequest request) {
        return paymentManager.pay(request);
    }
}

public class PaymentManager {
    private final PaymentGateway gateway;

    public PaymentManager(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public PaymentResponse pay(PaymentRequest request) {
        return gateway.pay(request);
    }
}

public class PaymentGateway {
    private final ProviderClient client;

    public PaymentGateway(ProviderClient client) {
        this.client = client;
    }

    public PaymentResponse pay(PaymentRequest request) {
        return client.pay(request);
    }
}
~~~

Giả sử PaymentRequest và PaymentResponse là kiểu của provider. Cả ba lớp chỉ chuyển tiếp.

### 7.1. Vấn đề

- CheckoutService vẫn phụ thuộc kiểu request/response của provider.
- PaymentManager không sở hữu policy nào.
- PaymentGateway không chuyển đổi hợp đồng.
- đổi SDK có thể làm thay đổi chữ ký của cả ba lớp.
- test phải mock nhiều lớp nhưng không kiểm tra hành vi có ý nghĩa.

### 7.2. Tạo port theo nhu cầu ứng dụng

~~~java
public interface PaymentPort {
    PaymentResult pay(PaymentCommand command);
}
~~~

### 7.3. Giữ application service tập trung vào use case

~~~java
public class CheckoutService {
    private final PaymentPort payments;

    public CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        PaymentResult payment = payments.pay(
            command.toPaymentCommand()
        );

        return CheckoutResult.from(payment);
    }
}
~~~

### 7.4. Chuyển đổi tại adapter

~~~java
public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult pay(PaymentCommand command) {
        ProviderRequest request = ProviderMapper.toRequest(command);
        try {
            ProviderResponse response = client.pay(request);
            return ProviderMapper.toResult(response);
        } catch (ProviderDeclinedException e) {
            throw new PaymentDeclined(e.code());
        } catch (ProviderTimeoutException e) {
            throw new PaymentResultUnknown(command.requestId(), e);
        }
    }
}
~~~

Ở đây ba lớp chuyển tiếp được thay bằng một port có ý nghĩa và một adapter thực hiện chuyển đổi. Nếu cần retry hoặc metric, có thể thêm decorator riêng với trách nhiệm rõ.

### 7.5. Không phải lúc nào cũng cần gộp mọi lớp

Nếu PaymentManager thực sự điều phối nhiều capability, kiểm tra hạn mức, ghi audit và quản lý trạng thái use case, nó có thể là application service hợp lệ. Nếu PaymentGateway quản lý giao thức và chuyển đổi lỗi, nó có thể là adapter hợp lệ.

Quyết định dựa trên trách nhiệm thực tế, không dựa trên tên hoặc số lớp.

## 8. Khi nhiều tầng là hợp lý

Một kiến trúc có thể cần nhiều lớp nếu mỗi lớp bảo vệ một ranh giới hoặc sở hữu một policy riêng.

### 8.1. Tách transport, application, domain và infrastructure

~~~text
HTTP Controller
    -> Application Use Case
        -> Domain Model
        -> Application Port
            <- Infrastructure Adapter
                -> External SDK
~~~

Mỗi tầng có mục tiêu khác nhau:

- controller xử lý transport;
- application use case điều phối;
- domain model giữ invariant;
- port định nghĩa nhu cầu;
- adapter chuyển đổi giao thức.

Đây không phải chuỗi wrapper nếu hợp đồng và trách nhiệm mỗi tầng khác nhau.

### 8.2. Tách policy khỏi mechanism

Một decorator có thể áp dụng timeout hoặc metric; adapter thực hiện giao tiếp; application service quyết định use case. Nhiều lớp hợp lý khi ranh giới policy/mechanism rõ và không lặp trách nhiệm.

### 8.3. Tách ownership theo module

Một module có thể công bố port; module tích hợp cung cấp adapter; composition root kết nối chúng. Các module có thể được phát triển và kiểm thử độc lập.

### 8.4. Tách để quản lý vòng đời tài nguyên

Một lớp client factory có thể quản lý connection pool hoặc lifecycle SDK. Nếu trách nhiệm tạo và đóng tài nguyên thực sự khác với trách nhiệm adapter, lớp riêng có lý do tồn tại.

### 8.5. Tách để kiểm soát bảo mật

Một authorization boundary hoặc credential provider có thể được tách để quản lý quyền và secret. Không gộp nó vào wrapper chung nếu trách nhiệm bảo mật cần được review và kiểm thử riêng.

## 9. Tiêu chí quyết định giữ, gộp hay loại bỏ lớp

Đánh giá mỗi lớp bằng giá trị mà nó tạo ra cho ranh giới.

| Câu hỏi | Giữ lớp khi | Xem xét gộp/bỏ khi |
|---|---|---|
| Có trách nhiệm riêng? | Có policy hoặc capability rõ | Chỉ gọi tiếp |
| Có thay đổi hợp đồng? | Chuyển đổi kiểu/ngữ nghĩa | Chữ ký trùng với lớp dưới |
| Có che giấu chi tiết? | Caller không biết SDK/schema | Kiểu provider vẫn rò rỉ |
| Có quản lý tài nguyên? | Có lifecycle hoặc giới hạn rõ | Không sở hữu resource |
| Có giảm tác động thay đổi? | Sửa đổi được giới hạn tại lớp | Mọi caller vẫn sửa theo |
| Có test độc lập có ý nghĩa? | Test xác minh policy hoặc mapping | Test chỉ verify delegate call |
| Có tên phản ánh vai trò? | Caller hiểu lý do tồn tại | Tên chung, không có contract |

### 9.1. Không dùng số dòng làm tiêu chí

Một adapter chỉ có 15 dòng mapping vẫn có thể tạo ranh giới rất giá trị. Một manager 200 dòng có thể chỉ chứa nhiều lời gọi chuyển tiếp. Đánh giá theo semantics, ownership và change impact.

### 9.2. Không tạo abstraction cho tương lai giả định

Nếu chưa có lý do thay thế, không có khác biệt hợp đồng và không có policy, thêm interface hoặc ba lớp wrapper chỉ để "dễ mở rộng sau này" có thể làm tăng chi phí hiện tại.

Có thể bắt đầu bằng một integration class được giới hạn ở module hạ tầng. Khi xuất hiện nhu cầu thay implementation hoặc nhiều consumer, tạo port và adapter theo bằng chứng thực tế.

### 9.3. Không xóa lớp chỉ vì hiện tại nó mỏng

Một lớp mỏng có thể là điểm mở rộng chủ ý, security boundary, transaction boundary hoặc decorator. Trước khi bỏ, kiểm tra annotation, proxy, lifecycle, metrics, tracing và các side effect.

### 9.4. Chú ý hành vi framework

Trong Spring, một lớp có thể mang @Transactional, @Cacheable, @Retryable hoặc security annotation. Bỏ hoặc gộp lớp có thể làm thay đổi vị trí proxy áp dụng hoặc self-invocation behavior.

Hãy kiểm tra hành vi framework và test tương ứng trước khi refactor.

## 10. Refactor chuỗi wrapper an toàn

Mục tiêu là giảm lớp không có trách nhiệm mà vẫn giữ hành vi, hợp đồng và các policy cần thiết.

### 10.1. Bước 1: xác định caller và contract

Liệt kê caller, public API, kiểu dữ liệu, exception và side effect. Xác định điều gì caller được phép dựa vào.

### 10.2. Bước 2: lập bảng trách nhiệm

Với từng lớp, ghi trách nhiệm, dependency, policy, state, lifecycle, test và caller. Nếu một hàng không có trách nhiệm ngoài forwarding, đánh dấu ứng viên cần xem xét.

### 10.3. Bước 3: tìm chi tiết bị rò rỉ

Tìm kiểu SDK, DTO provider, ORM entity, exception và trạng thái nội bộ xuất hiện trong public signature hoặc application code.

### 10.4. Bước 4: định nghĩa abstraction thuộc phía caller

Port nên mô tả capability và semantics caller cần. Tránh sao chép API provider.

### 10.5. Bước 5: chuyển mapping vào adapter

Đưa mapping request/response, lỗi và trạng thái vào integration boundary. Giữ nguyên hành vi nghiệp vụ đã được kiểm chứng.

### 10.6. Bước 6: giữ policy ở đúng owner

Không chuyển retry, timeout, transaction, authorization hoặc cache một cách máy móc. Xác định lớp nào có đủ ngữ cảnh và quyền kiểm soát policy đó.

### 10.7. Bước 7: cập nhật composition root

Lắp ráp implementation qua constructor injection hoặc cấu hình. Caller không tự tạo SDK hoặc tra cứu container.

### 10.8. Bước 8: refactor từng bước

Có thể thay một call path tại một thời điểm:

1. thêm port;
2. thêm adapter;
3. chuyển một caller;
4. chạy test;
5. chuyển caller tiếp theo;
6. xóa wrapper không còn được dùng.

Không xóa đồng loạt lớp trước khi xác nhận không còn consumer hoặc side effect.

### 10.9. Bước 9: kiểm thử và so sánh

Chạy unit test, contract test, integration test và architecture test phù hợp. So sánh kết quả, lỗi, transaction, metrics và cấu hình.

### 10.10. Bước 10: xóa code chết có bằng chứng

Tìm reference, wiring, reflection config và test fixture. Chỉ xóa lớp khi xác nhận không còn điểm đăng ký hoặc caller.

## 11. Kiểm thử đúng trách nhiệm của từng lớp

Test nên xác minh điều lớp đó sở hữu. Không cần test mọi lớp bằng một mock của lớp kế tiếp.

### 11.1. Application service test

Test use case với port fake:

~~~java
class CheckoutServiceTest {
    @Test
    void returnsCheckoutResultAfterPayment() {
        FakePaymentPort payments = new FakePaymentPort();
        CheckoutService service = new CheckoutService(payments);

        CheckoutResult result = service.checkout(validCheckout());

        assertThat(result.paymentStatus())
            .isEqualTo(PaymentStatus.AUTHORIZED);
    }
}
~~~

Test này kiểm tra orchestration và contract mà Checkout dùng.

### 11.2. Adapter test

Adapter test xác minh mapping request, mapping response, đơn vị và định danh, error translation, timeout hoặc retry policy nếu adapter sở hữu, và việc không làm lộ kiểu SDK.

Có thể dùng mock server hoặc fake client theo hợp đồng của SDK.

### 11.3. Decorator test

Decorator test kiểm tra hành vi bổ sung như metric, cache, retry hoặc authorization. Không cần viết test chỉ xác nhận mọi method gọi delegate nếu không có semantics riêng.

### 11.4. Context test

Kiểm tra composition root cung cấp đúng implementation, qualifier và profile. Context test không thay thế test hành vi của adapter hoặc use case.

### 11.5. Architecture test

Kiểm tra application/domain không import SDK, package nội bộ của module khác hoặc framework bị cấm. Test bảo vệ ranh giới theo quy tắc đã định nghĩa.

## 12. Đo tác động của việc loại bỏ wrapper

Refactor cần được đánh giá qua độ rõ ràng và phạm vi thay đổi, không chỉ qua số file bị xóa.

### 12.1. Chỉ số cấu trúc

Có thể theo dõi:

- số tầng chuyển tiếp trên một call path;
- số wrapper không có mapping hoặc policy;
- số public type của provider bị lộ;
- số nơi import SDK;
- số interface chỉ có một method chuyển tiếp.

Đây là tín hiệu để review, không phải mục tiêu tối ưu tuyệt đối. Một số adapter nhỏ hoặc decorator có chủ đích vẫn cần tồn tại.

### 12.2. Chỉ số tác động thay đổi

Khi nâng cấp SDK hoặc thay implementation, đo số module phải sửa, số consumer phải build/release lại, số public contract thay đổi, số test phải cập nhật, thời gian tích hợp và số ngoại lệ riêng của provider lan vào caller.

### 12.3. Chỉ số khả năng hiểu và debug

Có thể đánh giá bằng review:

- người đọc có tìm được nơi mapping không;
- owner của retry/timeout có rõ không;
- trace có thể xác định adapter và provider;
- lỗi có giữ nguyên cause;
- tên lớp có phản ánh capability;
- test có tập trung vào hành vi thay vì forwarding.

Không nên dùng một chỉ số đơn giản thay cho đánh giá định tính về tính dễ hiểu.

## 13. Những sai lầm thường gặp

### 13.1. Tạo interface cho mọi class

Interface không tự tạo loose coupling. Nếu không có hợp đồng độc lập hoặc điểm thay thế có ý nghĩa, interface có thể chỉ tăng số file và indirection.

### 13.2. Đổi tên wrapper rồi gọi đó là abstraction

Một lớp PaymentManager đổi tên create thành process nhưng vẫn dùng ProviderRequest và ProviderResponse không bảo vệ caller.

### 13.3. Mỗi tầng lại có DTO giống hệt nhau

Tạo ControllerRequest, ServiceRequest, ManagerRequest và GatewayRequest có cùng field nhưng không có khác biệt ngữ nghĩa tạo mapping lặp. Chỉ tách DTO khi chúng đại diện cho hợp đồng hoặc vòng đời khác nhau.

### 13.4. Exception đi xuyên qua tất cả tầng

Nếu mọi tầng chỉ khai báo throws ProviderException, abstraction vẫn rò rỉ. Chuẩn hóa lỗi ở boundary theo ngữ nghĩa caller cần và giữ nguyên cause để chẩn đoán.

### 13.5. Đưa mọi policy vào một facade

Facade quá lớn có thể trở thành God Object. Chỉ gom những capability có quan hệ rõ và giữ policy ở owner phù hợp.

### 13.6. Gộp lớp làm mất transaction hoặc security boundary

Một lớp mỏng có thể mang proxy hoặc annotation quan trọng. Refactor mà không kiểm tra có thể làm mất transaction, authorization, cache hoặc retry.

### 13.7. Xóa wrapper mà để SDK lan vào domain

Loại bỏ lớp trung gian không có nghĩa gọi SDK trực tiếp ở mọi nơi. Hãy giữ một integration boundary phù hợp và để domain/application phụ thuộc hợp đồng của mình.

### 13.8. Mock mọi lớp trong call chain

Test xác minh từng forwarding method thường gắn chặt vào cấu trúc hiện tại. Test theo hành vi và contract sẽ ít phụ thuộc vào số tầng.

### 13.9. Giữ lớp chỉ vì đã có lâu

Lịch sử tồn tại không chứng minh lớp còn cần thiết. Review trách nhiệm hiện tại và tác động khi thay đổi.

### 13.10. Xóa lớp chỉ vì muốn ít file hơn

Ít file không phải mục tiêu kiến trúc. Giữ adapter, decorator, policy hoặc boundary có trách nhiệm rõ ràng.

## 14. Quy trình review một chuỗi lớp

Khi gặp một call chain dài, có thể dùng quy trình:

1. **Bắt đầu từ caller:** xác định use case và hợp đồng caller cần.
2. **Lần từng lời gọi:** ghi input, output và dependency của mỗi tầng.
3. **Tìm chuyển tiếp thuần túy:** đánh dấu method chỉ gọi delegate.
4. **Tìm chi tiết bị lộ:** kiểu SDK, exception, schema, trạng thái và cấu hình.
5. **Tìm policy:** xác định retry, timeout, mapping, transaction, cache và security nằm ở đâu.
6. **Xác định ownership:** lớp nào thực sự sở hữu trách nhiệm và dữ liệu?
7. **Thử thay implementation:** xem lớp nào cần sửa khi dependency đổi.
8. **Phân loại lớp:** adapter, facade, decorator, proxy, application service hoặc wrapper không có trách nhiệm.
9. **Chọn refactor nhỏ nhất:** gộp, bỏ, đổi hợp đồng hoặc giữ lớp có lý do.
10. **Kiểm tra framework behavior:** proxy, annotation, lifecycle và transaction.
11. **Chạy test theo trách nhiệm:** use case, adapter, decorator, context và architecture.
12. **Đo change impact:** caller, module, test và cấu hình bị tác động.

## 15. Checklist review

Trước khi giữ hoặc thêm một lớp trung gian, hãy hỏi:

- [ ] Lớp có trách nhiệm riêng có thể mô tả bằng một câu rõ?
- [ ] Nó có chuyển đổi hợp đồng hoặc ngữ nghĩa?
- [ ] Nó có áp dụng policy mà owner đã xác định?
- [ ] Nó có quản lý resource hoặc lifecycle?
- [ ] Nó có che giấu kiểu, exception và trạng thái của implementation?
- [ ] Caller chỉ biết abstraction thuộc phía sử dụng?
- [ ] Public signature có còn lộ SDK hoặc schema nội bộ?
- [ ] Bỏ lớp có làm mất transaction, security, cache, retry hoặc metrics?
- [ ] Nhiều tầng có thực sự sở hữu các trách nhiệm khác nhau?
- [ ] DTO và exception có bị sao chép không cần thiết qua nhiều tầng?
- [ ] Test kiểm tra hành vi thay vì chỉ verify delegate call?
- [ ] Thay implementation có giới hạn thay đổi trong adapter/composition root?
- [ ] Tên lớp phản ánh capability và ownership?
- [ ] Có thể đơn giản hóa mà vẫn giữ hợp đồng và quan sát cần thiết?

## 16. Ghi nhớ

- Nhiều lớp chuyển tiếp không tự tạo ra liên kết lỏng.
- Pass-through layer thường giữ nguyên kiểu, exception và ngữ nghĩa của implementation bên dưới.
- Adapter chuyển đổi hợp đồng; facade đơn giản hóa capability; decorator bổ sung hành vi; proxy kiểm soát truy cập hoặc thực thi.
- Abstraction có giá trị khi caller không phải biết chi tiết triển khai và thay đổi được giới hạn ở ranh giới.
- Tìm abstraction leakage trong public signature, exception, trạng thái, cấu hình và thứ tự gọi.
- Đánh giá lớp theo trách nhiệm, ownership, policy, lifecycle và tác động thay đổi, không chỉ số dòng hoặc số file.
- Refactor cần giữ các boundary quan trọng như transaction, security, retry và observability.
- Test nên xác minh hành vi của use case và contract của adapter, không nhân test chỉ để kiểm tra forwarding.

Mục tiêu không phải giảm số lớp bằng mọi giá. Mục tiêu là mỗi lớp có một lý do tồn tại rõ ràng và hợp đồng giúp caller tránh phụ thuộc vào chi tiết mà nó không sở hữu. Khi một lớp chỉ chuyển tiếp mà không bảo vệ điều gì, hãy cân nhắc loại bỏ nó; khi lớp thực sự chuyển đổi hoặc giữ một policy, hãy giữ ranh giới đó rõ ràng và có thể kiểm thử.
