# Đánh giá xây lớp cách ly so với sử dụng trực tiếp một API ổn định

Khi tích hợp một thư viện hoặc dịch vụ bên ngoài, nhóm phát triển thường đứng trước hai lựa chọn: gọi API của nhà cung cấp trực tiếp từ nơi sử dụng, hoặc tạo một lớp trung gian như adapter, gateway hay wrapper để cách ly API đó. Lớp trung gian có thể bảo vệ mô hình nghiệp vụ khỏi kiểu dữ liệu, exception và quy ước của thư viện. Tuy nhiên, nó cũng tạo thêm mã, một hợp đồng cần duy trì và một điểm có thể làm sai lệch hành vi của API gốc.

Không phải mọi API bên ngoài đều cần một lớp bọc riêng. Một API nhỏ, ổn định, phù hợp với ngôn ngữ ứng dụng và có vòng đời tương thích rõ ràng đôi khi có thể được sử dụng trực tiếp ở đúng ranh giới. Ngược lại, nếu API thay đổi thường xuyên, làm lộ nhiều khái niệm của nhà cung cấp, hoặc không phù hợp với mô hình nghiệp vụ, gọi trực tiếp có thể khiến phụ thuộc lan rộng.

**Quyết định đúng phụ thuộc vào mức độ biến động, phạm vi sử dụng, mức độ phù hợp của hợp đồng, chi phí bảo trì và rủi ro khi thay đổi.** Bài học này giúp đánh giá khi nào nên xây lớp cách ly và khi nào sử dụng trực tiếp một API ổn định là hợp lý. Người học sẽ biết cách phân biệt abstraction có giá trị với wrapper chỉ chuyển tiếp lời gọi, xác định ranh giới đặt adapter, đo tác động thay đổi, quản lý phiên bản và kiểm thử lựa chọn kiến trúc.

## 1. Hai lựa chọn tích hợp

Giả sử một ứng dụng cần gửi email. Nhà cung cấp có một thư viện Java với API đơn giản:

~~~java
EmailClient client = EmailClient.create(apiKey);
client.send(message);
~~~

Ứng dụng có thể gọi API này trực tiếp trong một thành phần ở rìa:

~~~java
public class EmailNotificationAdapter {
    private final EmailClient client;

    public EmailNotificationAdapter(EmailClient client) {
        this.client = client;
    }

    public void send(EmailMessage message) {
        client.send(toProviderMessage(message));
    }
}
~~~

Ở đây đã có một adapter chuyển đổi kiểu dữ liệu. Nhưng nếu API của thư viện vốn đã phù hợp với nhu cầu và chỉ được dùng ở một vị trí hạ tầng, nhóm có thể quyết định giữ cách gọi trực tiếp trong integration component mà không xây thêm một tầng abstraction khác.

Hai lựa chọn cần phân biệt:

- **Sử dụng trực tiếp:** thành phần ở ranh giới sử dụng API của thư viện hoặc nhà cung cấp. Mã nghiệp vụ vẫn có thể gọi qua một port hoặc application service, nhưng không tạo thêm wrapper chỉ để đổi tên phương thức.
- **Xây lớp cách ly:** tạo một adapter, facade, gateway hoặc anti-corruption layer có hợp đồng do ứng dụng sở hữu. Lớp này chuyển đổi kiểu dữ liệu, ngữ nghĩa, lỗi và hành vi cần thiết để hạn chế phụ thuộc vào API bên ngoài.

### 1.1. Gọi trực tiếp không có nghĩa là để API lan khắp hệ thống

Một ứng dụng có thể sử dụng trực tiếp API ổn định tại một integration boundary. Điều đó khác với việc mọi module đều import SDK và tự gọi provider.

Ví dụ, application service phụ thuộc một interface hẹp, còn implementation duy nhất gọi API trực tiếp:

~~~java
public interface CurrencyRateQuery {
    ExchangeRate rateFor(Currency source, Currency target);
}

@Component
public class StableRateApiAdapter implements CurrencyRateQuery {
    private final StableRateClient client;

    public StableRateApiAdapter(StableRateClient client) {
        this.client = client;
    }

    @Override
    public ExchangeRate rateFor(Currency source, Currency target) {
        return client.getRate(source.getCode(), target.getCode());
    }
}
~~~

Trong ví dụ này, ứng dụng không cần một tầng wrapper thứ hai nếu API đã trả dữ liệu phù hợp và adapter chỉ chuyển đổi rất ít. Ranh giới vẫn rõ: application phụ thuộc CurrencyRateQuery, còn thư viện chỉ xuất hiện ở implementation tích hợp.

### 1.2. Lớp cách ly có thể giải quyết nhiều vấn đề

Một adapter có giá trị khi nó thực sự:

- chuyển đổi mô hình nhà cung cấp sang mô hình ứng dụng;
- gom nhiều lời gọi thành một capability mà caller cần;
- chuẩn hóa lỗi và trạng thái;
- quản lý retry, timeout hoặc idempotency theo hợp đồng;
- che giấu giao thức, SDK hoặc schema biến động;
- cung cấp một điểm thay thế khi đổi nhà cung cấp;
- bảo vệ quy tắc miền khỏi thuật ngữ và giả định bên ngoài.

Nếu lớp trung gian chỉ gọi tiếp một phương thức với cùng tham số và trả nguyên kết quả, nó có thể không tạo ra sự cách ly đáng kể.

## 2. Đánh giá mức độ ổn định của API

Trước khi quyết định, cần hiểu API sẽ được sử dụng ổn định đến mức nào. Không nên chỉ dựa vào lời giới thiệu của nhà cung cấp rằng API là stable.

### 2.1. Các dấu hiệu của một API ổn định

Một API có thể được xem là tương đối ổn định khi:

- có hợp đồng công khai và tài liệu rõ ràng;
- có chính sách versioning và deprecation;
- thay đổi phá vỡ được thông báo trước;
- kiểu dữ liệu và ngữ nghĩa ít phụ thuộc vào implementation nội bộ;
- lỗi và trạng thái được mô tả nhất quán;
- có bộ kiểm thử tương thích hoặc môi trường thử nghiệm;
- nhà cung cấp duy trì hỗ trợ trong khoảng thời gian phù hợp;
- API đáp ứng trực tiếp nhu cầu của ứng dụng mà không cần chuyển đổi phức tạp.

Ổn định không có nghĩa là không bao giờ thay đổi. Nó có nghĩa thay đổi được quản lý và caller có đủ thông tin để nâng cấp có kế hoạch.

### 2.2. Các dấu hiệu của API dễ biến động

Nên cân nhắc lớp cách ly khi:

- SDK phát hành thay đổi lớn thường xuyên;
- API trả về nhiều trạng thái hoặc exception riêng của provider;
- schema phụ thuộc phiên bản endpoint hoặc cấu hình tài khoản;
- tài liệu và hành vi thực tế thường không đồng nhất;
- provider có thể bị thay do chi phí, khu vực, năng lực hoặc yêu cầu hợp đồng;
- nhiều module sử dụng API theo những cách khác nhau;
- API yêu cầu caller hiểu chi tiết xác thực, retry, cursor hoặc webhook;
- thuật ngữ của provider không khớp mô hình nghiệp vụ.

### 2.3. Đánh giá cả ngữ nghĩa, không chỉ chữ ký

Một API có thể giữ nguyên method signature nhưng đổi ý nghĩa:

- trạng thái PENDING trước đây nghĩa là đã tiếp nhận, nay nghĩa là đang chờ xác thực;
- amount trước đây là số tiền theo đơn vị nhỏ nhất, nay là số thập phân;
- lỗi timeout trước đây xảy ra trước khi xử lý, nay có thể xảy ra sau khi giao dịch đã hoàn tất;
- một response thành công trước đây nghĩa là đã thu tiền, nay chỉ nghĩa là đã tạo yêu cầu.

Đây là thay đổi hợp đồng dù tên phương thức và kiểu dữ liệu không đổi. Lớp cách ly có thể tập trung việc diễn giải ngữ nghĩa, nhưng không thể tự suy ra một bảo đảm mà provider không cung cấp.

### 2.4. Bảng đánh giá ban đầu

| Tiêu chí | API ổn định, phù hợp | API biến động hoặc không phù hợp |
|---|---|---|
| Versioning | Chính sách rõ, có deprecation | Thay đổi bất ngờ hoặc khó theo dõi |
| Kiểu dữ liệu | Gần với mô hình ứng dụng | Nhiều kiểu và trạng thái riêng |
| Lỗi | Ngữ nghĩa rõ, nhất quán | Exception/mã lỗi khó diễn giải |
| Số caller | Một ranh giới nhỏ | Nhiều module phụ thuộc |
| Khả năng thay provider | Ít khả năng cần thay | Có thể cần thay hoặc hỗ trợ nhiều provider |
| Chuyển đổi | Gần như không cần | Mapping và policy đáng kể |
| Bảo trì | Chi phí thấp khi dùng trực tiếp | Chi phí thay đổi lan rộng |

Bảng này giúp định hướng, không phải quy tắc tự động. Quyết định cuối cùng cần xem xét tác động thực tế và chi phí vòng đời.

## 3. Đặt câu hỏi về phạm vi phụ thuộc

Một API ổn định có thể được dùng trực tiếp ở một adapter nhưng vẫn không nên xuất hiện trong nhiều module. Trước khi xây lớp cách ly, hãy xác định phụ thuộc hiện tại nằm ở đâu và có bao nhiêu caller.

### 3.1. Một caller hay nhiều caller?

Nếu chỉ một thành phần ở rìa dùng API, việc giữ một điểm tích hợp nhỏ có thể đã đủ. Nếu nhiều module tự gọi SDK, mỗi module có thể:

- cấu hình timeout khác nhau;
- xử lý exception khác nhau;
- ánh xạ trạng thái khác nhau;
- nâng cấp SDK ở thời điểm khác nhau;
- dùng sai quy tắc xác thực hoặc retry.

Một adapter chung có thể gom các quy tắc này. Nhưng nếu các caller cần capability khác nhau, không nên tạo một interface lớn phản ánh toàn bộ API provider. Hãy thiết kế port theo nhu cầu từng nhóm caller.

### 3.2. API có rò rỉ vào hợp đồng nghiệp vụ không?

Ví dụ không tốt:

~~~java
public void settle(
        ProviderPaymentIntent intent,
        ProviderCaptureOptions options) {
    // ...
}
~~~

Application service phải import kiểu của SDK. Nếu provider đổi tên resource hoặc cách biểu diễn capture, caller phải thay đổi.

Một hợp đồng thuộc ứng dụng có thể là:

~~~java
public interface PaymentCapture {
    CaptureResult capture(
        AuthorizationId authorizationId,
        Money amount,
        RequestId requestId
    );
}
~~~

Nếu kiểu provider chỉ xuất hiện bên trong implementation, caller ít phụ thuộc hơn.

### 3.3. Có thể giới hạn API ở một điểm duy nhất không?

Nếu API ổn định và nhóm muốn tránh abstraction dư thừa, có thể cho phép sử dụng trực tiếp bên trong một integration module. Điều kiện là module đó có ranh giới rõ và các module nghiệp vụ không import SDK.

Ví dụ:

~~~text
application/
    PaymentUseCase.java
    PaymentPort.java

integration/
    StableProviderClientConfiguration.java
    StableProviderPaymentAdapter.java
~~~

StableProviderPaymentAdapter có thể gọi API ổn định trực tiếp. Không nhất thiết phải tạo thêm ProviderClientWrapper, ProviderGatewayFacade và ProviderService nếu mỗi lớp chỉ chuyển tiếp lời gọi.

### 3.4. Tác động khi thay đổi

Hãy lập bản đồ thay đổi:

- thay SDK version;
- thay endpoint;
- thay authentication;
- thay schema response;
- thay provider;
- thay cách tính timeout/retry;
- thay quy tắc nghiệp vụ.

Nếu một thay đổi kỹ thuật chỉ ảnh hưởng integration module, ranh giới đang có hiệu quả. Nếu nó buộc domain hoặc nhiều caller sửa, cần tăng mức cách ly.

## 4. Lớp cách ly có giá trị gì?

Một lớp cách ly nên tạo ra lợi ích có thể chỉ ra và kiểm thử được. Không nên xây wrapper chỉ vì một API đến từ bên ngoài.

### 4.1. Chuyển đổi mô hình

Provider có thể dùng:

~~~java
ProviderPaymentResponse response = providerClient.createPayment(...);
~~~

Ứng dụng cần:

~~~java
public record PaymentResult(
    PaymentStatus status,
    PaymentId paymentId,
    Money amount
) {}
~~~

Adapter chuyển đổi response sang PaymentResult và giữ trạng thái riêng của provider ở bên trong. Đây là giá trị rõ ràng vì application không cần hiểu schema ngoài.

### 4.2. Chuẩn hóa lỗi

Provider SDK có thể ném:

- ProviderTimeoutException;
- ProviderRateLimitException;
- ProviderAuthenticationException;
- ProviderDeclinedException.

Hợp đồng ứng dụng có thể công bố:

- PaymentResultUnknown;
- PaymentTemporarilyUnavailable;
- PaymentIntegrationMisconfigured;
- PaymentDeclined.

Adapter ánh xạ theo ngữ nghĩa đã xác minh. Caller xử lý lỗi theo nhu cầu nghiệp vụ mà không import exception SDK.

### 4.3. Gom nhiều bước thành capability

API provider có thể yêu cầu:

1. lấy customer reference;
2. tạo payment intent;
3. xác nhận payment;
4. đọc lại trạng thái;
5. chuyển đổi response.

Nếu đây là một capability thống nhất đối với ứng dụng, adapter có thể đóng gói các bước và công bố một thao tác authorize. Điều này làm caller đơn giản hơn và đặt chi tiết giao thức ở đúng ranh giới.

Tuy nhiên, không gom các bước nếu chúng có ý nghĩa nghiệp vụ khác nhau hoặc cần caller điều phối riêng. Adapter không nên che giấu một quy trình mà caller cần kiểm soát.

### 4.4. Bảo vệ khỏi thay đổi nhà cung cấp

Nếu có khả năng thay provider, một port do ứng dụng sở hữu giúp giữ ổn định phía caller:

~~~mermaid
flowchart TD
    U["Checkout / Application"]
    P["PaymentPort"]
    A["Provider A Adapter"]
    B["Provider B Adapter"]
    C["Sandbox Adapter"]
    U --> P
    P -. "implemented by" .-> A
    P -. "implemented by" .-> B
    P -. "implemented by" .-> C
~~~

Không phải mọi provider đều có cùng capability. Port cần phản ánh những bảo đảm thật sự mà application cần; adapter không được giả vờ hỗ trợ tính năng mà provider không có.

### 4.5. Cung cấp điểm kiểm thử

Port cho phép unit test dùng fake hoặc stub mà không cần khởi động SDK, gọi mạng hoặc cấu hình credential. Adapter có thể được kiểm thử riêng với contract test và integration test.

Nhưng nếu API ổn định, nhỏ và chỉ được gọi ở một integration boundary, có thể kiểm thử trực tiếp thành phần tích hợp mà không thêm một lớp trung gian chỉ để tạo mock.

## 5. Chi phí của lớp cách ly

Abstraction không miễn phí. Mỗi lớp thêm vào tạo thêm mã, tên gọi, hợp đồng, test và trách nhiệm bảo trì.

### 5.1. Chi phí triển khai

Một wrapper có thể cần:

- interface và implementation;
- DTO request/response;
- mapper;
- exception hierarchy;
- configuration;
- unit test;
- contract test;
- tài liệu và versioning.

Nếu API chỉ có một phương thức ổn định và trả về kiểu phù hợp, chi phí này có thể lớn hơn lợi ích.

### 5.2. Chi phí đồng bộ abstraction với API gốc

Nếu wrapper chỉ sao chép mọi method, tham số và response của SDK, mỗi lần SDK thay đổi nhóm vẫn phải cập nhật wrapper. Abstraction khi đó không che giấu biến động; nó chỉ tạo thêm một tầng phải duy trì.

Một abstraction tốt chọn lọc capability mà ứng dụng cần. Nó không cần phản chiếu toàn bộ API của nhà cung cấp.

### 5.3. Nguy cơ abstraction leakage

Lớp trung gian có thể vẫn làm lộ:

- tên trạng thái của provider;
- mã lỗi riêng;
- kiểu request/response SDK;
- pagination cursor;
- token hoặc resource ID bên ngoài;
- quy tắc retry của thư viện;
- thuật ngữ không thuộc mô hình ứng dụng.

Khi caller vẫn phải hiểu các chi tiết này, lớp cách ly chưa hoàn thành vai trò.

### 5.4. Chi phí debug và quan sát

Thêm tầng có thể khiến stack trace dài hơn và khó xác định lỗi bắt đầu ở đâu. Adapter cần giữ nguyên cause, log có kiểm soát, correlation ID và metric cần thiết. Không nên chuyển lỗi rồi làm mất thông tin chẩn đoán.

### 5.5. Chi phí học và phối hợp

Một nhóm mới tham gia dự án cần hiểu thêm các lớp wrapper và quy ước chuyển đổi. Nếu abstraction có tên chung chung hoặc không phản ánh capability, nó có thể làm kiến trúc khó hiểu hơn.

## 6. Wrapper chuyển tiếp và abstraction có ý nghĩa

Sự khác biệt quan trọng không nằm ở số dòng code mà ở hợp đồng được tạo ra.

### 6.1. Wrapper chỉ chuyển tiếp

~~~java
public class PaymentClientWrapper {
    private final ProviderPaymentClient client;

    public ProviderResponse create(ProviderRequest request) {
        return client.create(request);
    }
}
~~~

Caller vẫn phải biết ProviderRequest và ProviderResponse. Wrapper chỉ đổi tên đường gọi và không tạo ra ranh giới ngữ nghĩa.

### 6.2. Abstraction theo nhu cầu ứng dụng

~~~java
public interface PaymentAuthorization {
    AuthorizationResult authorize(
        OrderId orderId,
        CustomerId customerId,
        Money amount,
        RequestId requestId
    );
}
~~~

Implementation chuyển các khái niệm ứng dụng sang request của provider, ánh xạ response và chuẩn hóa lỗi. Caller không biết provider sử dụng resource nào.

### 6.3. Không trừu tượng hóa quá mức

Một interface không tự động tốt hơn việc gọi trực tiếp. Nếu nó chỉ có một phương thức trùng tên, cùng tham số, cùng return type và không có mục tiêu thay thế hoặc kiểm thử rõ, cần hỏi abstraction đang bảo vệ điều gì.

Có thể giữ một class integration cụ thể với constructor injection ở application boundary. Nếu sau này có lý do thay thế hoặc cần hợp đồng ổn định, interface có thể được giới thiệu khi có nhu cầu thực tế.

### 6.4. Tạo abstraction từ nhu cầu, không từ catalog của provider

Không nên tạo:

~~~java
public interface ProviderPaymentApi {
    ProviderIntent createIntent(ProviderIntentRequest request);
    ProviderCharge createCharge(ProviderChargeRequest request);
    ProviderRefund createRefund(ProviderRefundRequest request);
    ProviderCustomer createCustomer(ProviderCustomerRequest request);
    // every method exposed by the vendor SDK
}
~~~

Đây là một bản sao của SDK. Hãy tách capability theo use case:

- PaymentAuthorization;
- PaymentCapture;
- PaymentRefund;
- PaymentMethodRegistration.

Chỉ công bố capability mà application thực sự cần.

## 7. Chọn vị trí của lớp cách ly

Khi quyết định cần adapter, đặt nó tại ranh giới phù hợp để không làm phụ thuộc lan vào phần lõi.

### 7.1. Adapter ở infrastructure boundary

Adapter thường nằm trong module tích hợp:

~~~text
payment/
    domain/
    application/
        PaymentAuthorization.java
    infrastructure/
        ProviderPaymentAdapter.java
        ProviderClientConfiguration.java
        ProviderResponseMapper.java
~~~

Application định nghĩa port. Infrastructure triển khai port và phụ thuộc SDK. Composition root tạo adapter và inject vào application service.

### 7.2. Chỉ cần một integration component

Nếu API ổn định và việc chuyển đổi tối thiểu, một thành phần ở rìa có thể gọi trực tiếp:

~~~java
@Component
public class StableRateIntegration implements CurrencyRateQuery {
    private final StableRateClient client;

    public StableRateIntegration(StableRateClient client) {
        this.client = client;
    }

    @Override
    public ExchangeRate rateFor(Currency from, Currency to) {
        return client.getRate(from.getCode(), to.getCode());
    }
}
~~~

Không cần tạo thêm StableRateClientWrapper nếu nó chỉ chuyển tiếp mọi phương thức mà không có mapping hoặc policy mới.

### 7.3. Adapter và facade

Adapter chuyển đổi giao diện của một bên thành hợp đồng mà bên kia mong đợi. Facade cung cấp một giao diện đơn giản hơn cho một tập chức năng phức tạp.

Một integration facade có thể gọi nhiều API provider để cung cấp capability đơn giản cho application. Nhưng nếu nó chỉ đổi tên một phương thức, không nên gọi nó là facade để tạo cảm giác có abstraction.

### 7.4. Anti-Corruption Layer

Anti-Corruption Layer (ACL) cần thiết khi mô hình hoặc ngôn ngữ của hệ thống ngoài khác đáng kể với miền ứng dụng. ACL có thể chuyển đổi khái niệm, trạng thái, đơn vị và quy tắc, bảo vệ domain khỏi mô hình bên ngoài.

Một API ổn định nhưng rất khác mô hình miền vẫn có thể cần ACL. Ngược lại, một API có phiên bản thay đổi nhưng có hợp đồng tương thích tốt và nằm ở một integration boundary hẹp có thể không cần một tầng ACL lớn.

## 8. Đánh giá rủi ro khi thay thư viện hoặc provider

Khả năng thay thế là một lý do thường được đưa ra để xây lớp cách ly. Cần đánh giá khả năng đó có thực tế và đáng chi phí hay không.

### 8.1. Tần suất thay đổi dự kiến

Hỏi:

- nhà cung cấp có lịch sử thay đổi phá vỡ không;
- thư viện có bị ngừng hỗ trợ không;
- có khả năng chuyển nhà cung cấp do giá hoặc chính sách không;
- ứng dụng có cần chạy nhiều provider đồng thời không;
- thay đổi có thường xuyên ảnh hưởng caller không.

Nếu xác suất thay đổi thấp, chi phí thay thế nhỏ và API ổn định, một lớp adapter tối giản có thể đủ.

### 8.2. Chi phí thay provider

Chi phí thay provider không chỉ là thay SDK:

- chuyển dữ liệu hoặc định danh;
- ánh xạ trạng thái và lỗi;
- chuyển credential và account;
- thay webhook;
- đối soát giao dịch;
- xử lý giao dịch đang pending;
- thay đổi vận hành, monitoring và support.

Một interface không tự làm những khác biệt này biến mất. Abstraction phải thể hiện capability và bảo đảm chung mà ứng dụng cần.

### 8.3. Capability mismatch

Provider A có thể hỗ trợ capture một phần, Provider B không hỗ trợ. Provider A có thể gửi webhook theo thứ tự, Provider B có thể giao lặp. Provider C có thể không cung cấp idempotency key.

Nếu port yêu cầu tất cả implementation hỗ trợ các capability đó, adapter không thể đáp ứng trung thực. Có thể:

- công bố capability rõ ràng;
- tách port theo tính năng;
- từ chối cấu hình provider không đáp ứng yêu cầu use case;
- điều chỉnh quy trình nghiệp vụ có chủ đích.

Không nên trả kết quả giả để ép mọi provider vừa một interface.

### 8.4. Chi phí duy trì adapter

Adapter cần được nâng cấp theo SDK, theo dõi security advisory, kiểm thử API và xử lý deprecation. Nếu nhóm không có nguồn lực duy trì adapter, lớp cách ly có thể trở thành điểm lỗi hoặc phụ thuộc cũ.

## 9. Versioning và tương thích

Một API ổn định thường có chính sách versioning. Lớp cách ly cần tôn trọng chính sách đó thay vì che giấu việc nâng cấp.

### 9.1. Version thư viện

Quản lý dependency version tập trung trong build system. Dùng version được hỗ trợ, đọc changelog và security advisory trước khi nâng cấp.

Không nên cập nhật tự động mọi major version trong production mà không chạy kiểm thử tương thích. Ngược lại, giữ một version quá cũ có thể tạo rủi ro bảo mật và bỏ lỡ bug fix.

### 9.2. Version API của nhà cung cấp

Một SDK có thể cho phép chọn API version riêng. Hãy xác định:

- version nào đang được dùng;
- version có được cấu hình theo account hay request không;
- thời hạn hỗ trợ;
- cách thử nghiệm version mới;
- cách rollback nếu tương thích lỗi.

Không để nhiều module tự chọn API version khác nhau nếu application cần một hợp đồng nhất quán.

### 9.3. Lớp cách ly không loại bỏ nhu cầu tương thích

Khi provider đổi response, adapter có thể được sửa để giữ nguyên PaymentResult. Nhưng nếu provider đổi ngữ nghĩa hoặc bỏ capability, application vẫn cần quyết định cách xử lý. Adapter chỉ tập trung tác động kỹ thuật; nó không thể bảo đảm tương thích khi năng lực thực tế thay đổi.

### 9.4. Expand-contract trong adapter

Có thể hỗ trợ hai phiên bản API trong một thời gian:

~~~text
PaymentPort
    |
    +-- ProviderV1Adapter
    |
    +-- ProviderV2Adapter
~~~

Hoặc một adapter có thể chọn client theo cấu hình nếu hai version có cùng ngữ nghĩa. Khi chuyển đổi, cần kiểm thử kết quả, trạng thái, lỗi và dữ liệu đối soát trước khi ngừng version cũ.

## 10. Hiệu năng và vận hành

Thêm một lớp trong cùng process thường có chi phí CPU nhỏ, nhưng các abstraction có thể kéo theo mapping, allocation, logging hoặc gọi dịch vụ bổ sung. Không nên mặc định wrapper sẽ chậm đáng kể; cũng không nên bỏ qua chi phí nếu nó thêm network hop hoặc truy vấn.

### 10.1. Chi phí trong process và chi phí mạng

Một mapper đổi DTO thường có chi phí nhỏ so với một HTTP request. Một facade gọi ba API tuần tự có thể làm latency tăng đáng kể.

Hãy phân biệt:

- abstraction nội bộ chỉ chuyển kiểu;
- wrapper thêm serialization hoặc validation;
- facade gọi nhiều dependency;
- adapter thêm cache, retry hoặc persistence;
- integration tạo network hop mới.

Đánh giá bằng profiling và metrics ở nơi cần, không suy đoán chỉ từ số lớp.

### 10.2. Không đặt retry ở nhiều tầng

Nếu SDK tự retry, adapter cũng retry và application service lại retry, tổng số request có thể nhân lên. Xác định tầng sở hữu retry và truyền deadline, idempotency xuyên suốt.

### 10.3. Quan sát lỗi

Lớp cách ly nên giữ:

- correlation ID;
- operation name;
- provider name và API version;
- latency;
- số lần retry;
- loại lỗi đã chuẩn hóa;
- nguyên nhân gốc được bảo vệ trong log.

Không log credential, token hoặc payload nhạy cảm. Không trả exception nội bộ ra caller công khai.

### 10.4. API ổn định vẫn cần resilience

Ổn định về hợp đồng không có nghĩa luôn sẵn sàng hoặc luôn nhanh. Dù gọi trực tiếp ở integration boundary, vẫn cần timeout, giới hạn tài nguyên và xử lý lỗi phù hợp.

Lớp cách ly có thể là nơi đặt những policy này, nhưng chỉ nên thêm khi nó có trách nhiệm rõ và không làm trùng lặp cơ chế của SDK hoặc framework.

## 11. Kiểm thử theo lựa chọn kiến trúc

Kiểm thử cần phản ánh lý do chọn gọi trực tiếp hay xây lớp cách ly.

### 11.1. Nếu sử dụng trực tiếp API ổn định

Có thể cần:

- unit test cho thành phần tích hợp;
- contract hoặc compatibility test với version được hỗ trợ;
- integration test với sandbox hoặc mock server;
- test timeout và lỗi;
- architecture test bảo đảm SDK chỉ xuất hiện ở integration boundary.

Không cần test một wrapper chỉ chuyển tiếp để chứng minh nó gọi đúng phương thức SDK.

### 11.2. Nếu xây adapter

Kiểm thử:

- request mapping;
- response mapping;
- chuyển đổi đơn vị và định danh;
- error translation;
- trạng thái chưa biết;
- timeout và idempotency;
- capability mismatch;
- contract test cho port;
- integration test với provider.

### 11.3. Contract test cho port

Nếu có nhiều adapter cùng triển khai một port, dùng chung bộ contract test:

~~~java
abstract class PaymentPortContract {
    protected abstract PaymentPort createPort();

    @Test
    void declinesInvalidAmount() {
        PaymentPort port = createPort();
        assertThatThrownBy(() ->
            port.authorize(paymentWithNegativeAmount())
        ).isInstanceOf(InvalidPaymentAmount.class);
    }

    @Test
    void returnsApplicationStatusForAuthorization() {
        PaymentPort port = createPort();
        AuthorizationResult result = port.authorize(validPayment());
        assertThat(result.status()).isIn(
            PaymentStatus.AUTHORIZED,
            PaymentStatus.DECLINED,
            PaymentStatus.PENDING
        );
    }
}
~~~

Đây là phác thảo. Contract test phải xác định chính xác các bảo đảm của port và dùng fixture phù hợp cho từng adapter. Nếu một provider không hỗ trợ capability bắt buộc, không nên làm test yếu đi để ép adapter qua.

### 11.4. Architecture test

Có thể kiểm tra SDK chỉ được import trong integration package:

~~~java
@AnalyzeClasses(packages = "com.example")
class IntegrationBoundaryTest {
    @ArchTest
    static final ArchRule applicationMustNotDependOnProviderSdk =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.vendor.sdk..");
}
~~~

Nếu quyết định gọi API trực tiếp trong một module integration, quy tắc này bảo vệ ranh giới mà không buộc phải tạo thêm wrapper.

### 11.5. Kiểm thử nâng cấp thư viện

Trước khi đổi version:

1. đọc changelog và deprecation;
2. chạy unit và contract tests;
3. chạy integration tests với sandbox;
4. kiểm tra exception, status và serialization;
5. kiểm tra timeout, retry và connection lifecycle;
6. triển khai thử ở môi trường có kiểm soát;
7. theo dõi latency và lỗi sau nâng cấp.

## 12. Ví dụ quyết định: dùng trực tiếp API ổn định

Một ứng dụng nội bộ cần đọc tỷ giá từ một dịch vụ công khai. API:

- chỉ có một endpoint GET;
- trả source currency, target currency, rate và timestamp;
- có versioning và deprecation rõ;
- thư viện Java được duy trì tốt;
- ứng dụng chỉ dùng ở một adapter;
- response gần với kiểu dữ liệu ứng dụng.

Trong tình huống này, một integration component có thể gọi client trực tiếp:

~~~java
@Component
public class ExchangeRateIntegration implements ExchangeRateQuery {
    private final StableExchangeRateClient client;

    public ExchangeRateIntegration(StableExchangeRateClient client) {
        this.client = client;
    }

    @Override
    public ExchangeRate rateFor(Currency from, Currency to) {
        StableRateResponse response =
            client.getRate(from.getCode(), to.getCode());

        return new ExchangeRate(
            from,
            to,
            response.rate(),
            response.timestamp()
        );
    }
}
~~~

Ở đây vẫn có một ranh giới application port và integration adapter, nhưng không cần thêm một lớp wrapper khác quanh StableExchangeRateClient. Mapping nhỏ được thực hiện ngay tại adapter. Nếu sau này API thay đổi hoặc có provider thứ hai, có thể mở rộng ranh giới theo nhu cầu.

## 13. Ví dụ quyết định: xây lớp cách ly cho API biến động

Một ứng dụng thanh toán dùng SDK có:

- nhiều loại resource và trạng thái;
- exception riêng cho từng endpoint;
- amount theo minor units;
- idempotency key;
- webhook có thể giao lặp;
- API version thay đổi;
- khả năng chuyển provider.

Nếu Checkout và Order trực tiếp dùng SDK, chi tiết này lan vào nhiều module.

Một port theo nhu cầu ứng dụng:

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(PaymentAuthorization request);
    CaptureResult capture(CaptureRequest request);
    RefundResult refund(RefundRequest request);
}
~~~

Adapter chịu trách nhiệm:

- ánh xạ Money sang minor units;
- chuyển CustomerId thành provider customer reference;
- chuyển trạng thái provider thành PaymentStatus;
- chuyển exception thành lỗi ứng dụng;
- truyền request ID thành idempotency key;
- xác minh và ánh xạ webhook;
- giữ SDK và API version ở infrastructure.

Khi provider thay đổi response hoặc SDK, phần lớn thay đổi nằm trong adapter. Nếu provider mới không hỗ trợ refund một phần, nhóm phải xử lý capability mismatch thay vì giả vờ kết quả giống provider cũ.

## 14. Ma trận ra quyết định

Có thể dùng ma trận sau trong review kiến trúc. Điểm cao thể hiện nhu cầu cách ly lớn hơn.

| Yếu tố | Nhu cầu cách ly thấp | Nhu cầu cách ly cao |
|---|---|---|
| API stability | Versioning và hỗ trợ rõ | Thay đổi thường xuyên, deprecate khó dự đoán |
| Domain fit | Kiểu và ngữ nghĩa phù hợp | Cần mapping và diễn giải nhiều |
| Consumer count | Một điểm tích hợp | Nhiều module hoặc nhiều ứng dụng |
| Vendor replacement | Khả năng thay thấp | Có nhiều provider hoặc rủi ro lock-in cao |
| Error handling | Lỗi đơn giản, ổn định | Nhiều lỗi riêng cần chuẩn hóa |
| Operational policy | Không có policy bổ sung | Cần retry, timeout, idempotency, rate limit |
| Testing | API có sandbox/contract test tốt | Khó kiểm thử nếu không có fake hoặc port |
| Change impact | Thay đổi chỉ nằm ở integration point | Thay đổi lan vào nghiệp vụ |

### 14.1. Quy tắc lựa chọn thực tế

**Ưu tiên sử dụng API trực tiếp tại một integration boundary khi:**

- API có hợp đồng ổn định;
- ngữ nghĩa và kiểu dữ liệu phù hợp;
- chỉ có một điểm sử dụng;
- không có chuyển đổi hoặc policy đáng kể;
- chi phí thay thế thấp hoặc có thể chấp nhận;
- thêm wrapper không tạo ra hợp đồng mới có giá trị.

**Ưu tiên xây lớp cách ly khi:**

- API làm lộ nhiều chi tiết provider vào nghiệp vụ;
- cần chuẩn hóa trạng thái, lỗi, đơn vị hoặc định danh;
- nhiều caller cần cùng một capability;
- provider hoặc thư viện có khả năng thay đổi/thay thế;
- cần kiểm thử phần nghiệp vụ mà không phụ thuộc SDK;
- cần quản lý các khác biệt giữa nhiều implementation.

**Có thể bắt đầu tối giản và mở rộng khi có bằng chứng:** giữ SDK trong một integration module, theo dõi thay đổi và consumer. Khi mapping, provider replacement hoặc policy phát sinh, mở rộng adapter thành abstraction có ý nghĩa. Không cần xây toàn bộ tầng trung gian trước khi có nhu cầu.

## 15. Những sai lầm thường gặp

### 15.1. Luôn bọc mọi API bên ngoài

Wrapper cho mọi thư viện tạo thêm lớp và hợp đồng không cần thiết. Hãy xác định thay đổi hoặc phụ thuộc nào được cách ly.

### 15.2. Gọi SDK trực tiếp từ domain hoặc application

Việc API ổn định không có nghĩa mọi module nên import SDK. Giữ API bên ngoài ở integration boundary và để application phụ thuộc hợp đồng của nó.

### 15.3. Tạo wrapper chỉ chuyển tiếp

Nếu wrapper giữ nguyên kiểu request, response, exception và method của provider, caller vẫn phụ thuộc như cũ. Hãy chuyển đổi theo nhu cầu ứng dụng hoặc bỏ lớp không tạo giá trị.

### 15.4. Sao chép toàn bộ SDK thành interface nội bộ

Interface có hàng chục phương thức provider làm lộ mô hình ngoài và buộc ứng dụng theo nhịp thay đổi của SDK. Thiết kế port theo capability của caller.

### 15.5. Tạo abstraction giả định mọi provider tương đương

Các provider có thể khác về idempotency, refund, settlement, webhook và trạng thái. Công bố capability và giới hạn thực tế.

### 15.6. Để lớp cách ly che mất lỗi

Không chuyển mọi exception thành một kết quả chung hoặc nuốt lỗi. Giữ phân loại đủ cho caller và nguyên nhân gốc cho chẩn đoán.

### 15.7. Coi API ổn định là không cần resilience

API có thể ổn định nhưng vẫn timeout, rate limit hoặc ngừng phục vụ. Cần timeout, retry và circuit breaker phù hợp ở ranh giới vận hành.

### 15.8. Tạo nhiều tầng facade/adapter không rõ trách nhiệm

Mỗi tầng phải có trách nhiệm riêng. Nếu các lớp chỉ gọi tiếp nhau, hãy gộp hoặc loại bỏ để đồ thị phụ thuộc dễ hiểu.

### 15.9. Không theo dõi version

Wrapper không tự động làm SDK an toàn khi nâng cấp. Quản lý version, changelog, compatibility test và thời hạn hỗ trợ.

### 15.10. Chỉ dựa vào dự đoán thay đổi

Không xây abstraction lớn chỉ vì có thể một ngày nào đó sẽ thay provider. Cân nhắc xác suất, chi phí thay đổi, rủi ro hiện tại và chi phí duy trì abstraction.

## 16. Quy trình đánh giá trước khi xây lớp cách ly

Trong một design review, có thể đi theo trình tự:

1. **Xác định vị trí sử dụng:** API được gọi ở domain, application hay integration boundary?
2. **Liệt kê phụ thuộc:** kiểu, exception, trạng thái, cấu hình, protocol và schema nào bị lộ?
3. **Đánh giá stability:** versioning, deprecation, compatibility và lịch sử thay đổi.
4. **Đánh giá domain fit:** API có diễn đạt đúng capability mà caller cần không?
5. **Đếm consumer:** một integration point hay nhiều module/ứng dụng?
6. **Ước lượng thay đổi:** một thay đổi SDK sẽ ảnh hưởng bao nhiêu thành phần?
7. **Xác định lợi ích adapter:** mapping, error translation, policy, provider substitution hoặc test seam nào cần thiết?
8. **Ước lượng chi phí:** mã, contract, test, versioning, debug và vận hành.
9. **Chọn mức tối thiểu:** gọi trực tiếp ở boundary, adapter nhỏ hoặc ACL đầy đủ.
10. **Định nghĩa hợp đồng:** nếu có adapter, chỉ công bố capability và bảo đảm ứng dụng cần.
11. **Kiểm thử:** architecture boundary, contract, compatibility và integration.
12. **Đánh giá lại khi có bằng chứng:** thay đổi provider, consumer hoặc chi phí bảo trì có thể làm quyết định cũ không còn phù hợp.

## 17. Checklist review

Trước khi quyết định sử dụng trực tiếp API hoặc xây lớp cách ly, hãy hỏi:

- [ ] API có versioning, deprecation và tài liệu tương thích rõ?
- [ ] Ngữ nghĩa, kiểu dữ liệu và lỗi có phù hợp với ứng dụng?
- [ ] SDK chỉ được sử dụng tại một integration boundary?
- [ ] Có nhiều caller đang phụ thuộc vào cùng API?
- [ ] Kiểu hoặc exception của provider có rò rỉ vào application/domain?
- [ ] Có nhu cầu mapping, chuẩn hóa lỗi hoặc gom nhiều bước?
- [ ] Có khả năng thay provider hoặc cần nhiều implementation?
- [ ] Lớp cách ly tạo hợp đồng theo nhu cầu hay chỉ chuyển tiếp?
- [ ] Chi phí duy trì wrapper có tương xứng với lợi ích?
- [ ] Có thể kiểm thử API và nâng cấp version an toàn?
- [ ] Timeout, retry, idempotency và quan sát được đặt ở tầng có owner rõ?
- [ ] Capability mismatch được công bố trung thực?
- [ ] Quyết định có thể được giải thích bằng tác động thay đổi và bằng chứng thực tế?

## 18. Ghi nhớ

- API ổn định không nhất thiết cần thêm một wrapper, nhưng vẫn nên được giới hạn ở integration boundary phù hợp.
- Gọi trực tiếp tại một điểm tích hợp khác với việc để SDK lan vào nhiều module nghiệp vụ.
- Lớp cách ly có giá trị khi chuyển đổi mô hình, ngữ nghĩa, lỗi, policy hoặc khả năng thay thế.
- Wrapper chỉ chuyển tiếp cùng kiểu dữ liệu và exception thường không tạo ra sự độc lập đáng kể.
- Abstraction nên phản ánh capability mà ứng dụng cần, không sao chép toàn bộ API của nhà cung cấp.
- Cân nhắc độ ổn định, mức phù hợp domain, số consumer, khả năng thay provider và chi phí duy trì.
- Một lớp cách ly không loại bỏ nhu cầu versioning, compatibility test, timeout hoặc resilience.
- Có thể bắt đầu bằng một integration boundary nhỏ rồi mở rộng khi có bằng chứng về nhu cầu.

Quyết định tốt không dựa trên việc luôn thêm abstraction hay luôn gọi API trực tiếp. Hãy chọn mức cách ly nhỏ nhất vẫn bảo vệ được hợp đồng nghiệp vụ, giới hạn tác động thay đổi và giữ chi phí bảo trì hợp lý.
