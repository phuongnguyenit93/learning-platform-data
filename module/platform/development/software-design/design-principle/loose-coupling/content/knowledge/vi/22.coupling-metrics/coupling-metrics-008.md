# Đánh giá khả năng thay thế qua thử nghiệm có kiểm soát

Một thiết kế được gọi là liên kết lỏng khi một thành phần có thể thay đổi hoặc được thay bằng implementation khác mà các thành phần cộng tác không phải sửa theo ngoài phạm vi hợp đồng đã thống nhất. Tuy nhiên, chỉ nhìn vào interface, số lượng dependency hoặc sơ đồ kiến trúc chưa đủ để chứng minh khả năng thay thế. Một interface có thể trông nhỏ nhưng vẫn làm lộ trạng thái của nhà cung cấp, giả định về thứ tự gọi, đơn vị dữ liệu hoặc hành vi lỗi. Một adapter có thể được thay trong unit test nhưng thất bại khi kết nối database, message broker hay dịch vụ thật.

**Thử nghiệm có kiểm soát (controlled substitution experiment) là cách kiểm tra khả năng thay thế bằng cách thay một implementation trong phạm vi xác định, giữ nguyên hợp đồng và các điều kiện liên quan, rồi đo xem hành vi, tác động lên consumer và chi phí thay đổi có nằm trong giới hạn chấp nhận hay không.**

Thử nghiệm này biến nhận định kiến trúc thành bằng chứng. Nhóm có thể kiểm tra một adapter có thực sự thay được không, một implementation mới có giữ đúng ngữ nghĩa không, consumer nào bị ảnh hưởng, và thay đổi có làm tăng độ phức tạp hoặc rủi ro vận hành không. Bài học này tập trung vào cách đặt giả thuyết, thiết lập baseline, chọn biến cần kiểm soát, thiết kế test contract, đo kết quả và diễn giải giới hạn của bằng chứng.

## 1. Khả năng thay thế có nghĩa gì?

Khả năng thay thế (replaceability) là mức độ một implementation có thể được đổi sang implementation khác mà caller vẫn sử dụng cùng hợp đồng và không cần biết chi tiết thay đổi. Việc thay thế có thể xảy ra vì:

- đổi thư viện hoặc phiên bản;
- thay nhà cung cấp bên ngoài;
- chuyển database hoặc message broker;
- thay thuật toán;
- thay adapter để hỗ trợ môi trường khác;
- chuyển từ fake sang implementation thật;
- tách một module hoặc dịch vụ;
- thay một thành phần chậm hoặc không còn được hỗ trợ.

Khả năng thay thế không có nghĩa hai implementation phải giống nhau ở mọi chi tiết. Chúng phải đáp ứng cùng các bảo đảm mà caller dựa vào.

### 1.1. Hợp đồng là cơ sở để so sánh

Giả sử Checkout cần khả năng authorize thanh toán. Hợp đồng có thể quy định:

- nhận OrderId, CustomerId, Money và RequestId;
- từ chối số tiền không hợp lệ;
- cùng một RequestId không tạo hai lần authorization;
- kết quả có trạng thái Authorized, Declined hoặc Pending;
- lỗi tạm thời được phân biệt với từ chối nghiệp vụ;
- thời gian chờ có giới hạn;
- caller có cách truy vấn kết quả khi request timeout và trạng thái chưa rõ.

Hai provider có thể dùng API, SDK và schema khác nhau nhưng vẫn thực hiện hợp đồng này. Nếu một provider không hỗ trợ idempotency hoặc không thể biểu diễn Pending, nó chưa chắc là implementation thay thế phù hợp.

### 1.2. Thay implementation khác với thay hợp đồng

Nếu Checkout phải đổi tên method, thay kiểu dữ liệu hoặc tự xử lý thêm trạng thái khi chuyển provider, có thể hợp đồng đang phản ánh chi tiết implementation cũ.

Đôi khi thay đổi hợp đồng là cần thiết vì nhu cầu nghiệp vụ đã đổi. Nhưng cần phân biệt:

- thay implementation trong khi hợp đồng giữ nguyên;
- mở rộng hợp đồng tương thích;
- thay đổi phá vỡ hợp đồng và cần điều phối consumer.

Thử nghiệm có kiểm soát cần nêu rõ trường hợp nào đang được đánh giá.

### 1.3. Khả năng thay thế có nhiều chiều

Không nên chỉ đo việc code có compile sau khi thay adapter. Hãy xem:

| Chiều đánh giá | Câu hỏi |
|---|---|
| Hành vi | Implementation mới có giữ các kết quả và quy tắc được cam kết? |
| Hợp đồng | Caller có phải đổi chữ ký hoặc cách hiểu dữ liệu? |
| Phạm vi thay đổi | Bao nhiêu module, consumer hoặc cấu hình bị tác động? |
| Vận hành | Timeout, retry, throughput và phục hồi có đạt yêu cầu? |
| Dữ liệu | Định danh, trạng thái và lịch sử có được bảo toàn? |
| Kiểm thử | Bộ test chung có thể chạy với cả hai implementation? |
| Triển khai | Có thể chuyển đổi và rollback trong phạm vi cho phép? |
| Bảo trì | Chi phí adapter và khác biệt riêng có chấp nhận được? |

## 2. Vì sao cần thử nghiệm có kiểm soát?

Một kiến trúc có thể có nhiều dấu hiệu tốt nhưng vẫn chứa phụ thuộc ẩn. Thử nghiệm thay thế giúp kiểm tra các giả định bằng hành động thực tế.

### 2.1. Interface không tự chứng minh hành vi tương đương

Hai lớp cùng implement PaymentPort có thể khác nhau:

- một lớp coi timeout là thất bại, lớp kia coi là trạng thái chưa xác định;
- một lớp trả amount theo đơn vị nhỏ nhất, lớp kia trả đơn vị tiền tệ chính;
- một lớp xử lý duplicate request, lớp kia tạo giao dịch mới;
- một lớp phát event sau commit, lớp kia phát trước commit;
- một lớp retry tự động, lớp kia không retry.

Chữ ký Java giống nhau nhưng hành vi không tương đương. Contract test và integration test cần kiểm tra các bảo đảm quan trọng.

### 2.2. Thay trong test có thể khác thay trong production

Một fake adapter có thể thay dễ dàng trong unit test vì không có network, authentication, transaction hoặc resource lifecycle. Khi dùng implementation thật, ứng dụng có thể cần:

- cấu hình endpoint;
- secret và credential;
- connection pool;
- schema migration;
- message subscription;
- rate limit;
- timeout và retry;
- quyền truy cập và network policy.

Thử nghiệm phải xác định rõ phạm vi: kiểm tra hợp đồng trong process, tích hợp môi trường thử nghiệm hay chuyển đổi production có kiểm soát.

### 2.3. Thử nghiệm giúp phát hiện chi phí chuyển đổi

Một implementation có thể hoạt động đúng nhưng đòi hỏi sửa hàng chục consumer, thêm mapping phức tạp hoặc thay đổi quy trình vận hành. Đó là bằng chứng khả năng thay thế còn thấp hoặc ranh giới chưa đúng.

Đo số consumer bị sửa, thời gian tích hợp, số ngoại lệ và mức thay đổi cấu hình giúp biến đánh giá này thành dữ liệu có thể so sánh.

## 3. Đặt giả thuyết và tiêu chí thành công

Một thử nghiệm tốt bắt đầu bằng câu hỏi có thể kiểm chứng, không phải bằng quyết định đã chọn sẵn một implementation.

### 3.1. Viết giả thuyết rõ

Ví dụ:

> Nếu thay Provider A Adapter bằng Provider B Adapter trong cùng PaymentPort, Checkout và Order không cần sửa mã nguồn; cả hai adapter vượt qua cùng contract test; các trạng thái thanh toán và quy tắc idempotency giữ nguyên; latency p95 không vượt ngân sách đã xác định.

Giả thuyết này chỉ rõ:

- thành phần được thay;
- ranh giới cần giữ;
- consumer cần quan sát;
- hành vi phải tương đương;
- chỉ số vận hành cần đo.

### 3.2. Xác định điều gì được giữ cố định

Trong thử nghiệm thay implementation, cần giữ ổn định:

- phiên bản application caller;
- input fixture;
- hợp đồng và phiên bản schema;
- dữ liệu khởi tạo;
- điều kiện mạng và môi trường;
- workload;
- cấu hình timeout và retry nếu đang so sánh implementation;
- cách đo và khoảng thời gian quan sát.

Nếu thay đồng thời caller, schema và adapter, không thể xác định thay đổi nào gây ra kết quả.

### 3.3. Xác định điều gì được phép thay

Biến độc lập chính thường là implementation hoặc adapter. Có thể thêm biến phụ như cấu hình endpoint, phiên bản SDK hoặc loại provider, nhưng nên thay từng yếu tố hoặc ghi rõ thiết kế thí nghiệm nếu cần kiểm tra nhiều yếu tố.

### 3.4. Tiêu chí pass/fail trước khi chạy

Ví dụ:

| Tiêu chí | Ngưỡng minh họa |
|---|---|
| Consumer source changes | 0 thay đổi trong Checkout và Order |
| Contract tests | 100% test bắt buộc pass |
| Idempotency | Không tạo giao dịch trùng trong kịch bản duplicate |
| Error semantics | Phân biệt Declined, Pending và TemporaryFailure |
| Latency p95 | Trong ngân sách use case |
| Data integrity | Không mất hoặc nhân đôi định danh giao dịch |
| Rollback | Chuyển lại implementation cũ theo runbook |

Các ngưỡng phải xuất phát từ SLO, yêu cầu nghiệp vụ và rủi ro thực tế. Không dùng con số minh họa làm chuẩn chung cho mọi hệ thống.

## 4. Thiết lập baseline

Baseline là trạng thái tham chiếu trước khi thay đổi. Nếu không biết hành vi hiện tại, nhóm khó xác định implementation mới đã giữ được điều gì.

### 4.1. Baseline hành vi

Ghi lại:

- input hợp lệ và không hợp lệ;
- kết quả thành công;
- trạng thái từ chối;
- lỗi tạm thời;
- timeout và kết quả chưa xác định;
- duplicate request;
- dữ liệu được lưu;
- event được phát;
- thứ tự các tác dụng phụ.

Không chỉ lưu response mẫu. Hãy ghi cả các bảo đảm mà caller cần dựa vào.

### 4.2. Baseline cấu trúc phụ thuộc

Chụp lại dependency graph hoặc danh sách consumer trước thử nghiệm:

- module nào phụ thuộc port;
- module nào import SDK;
- package nào truy cập schema;
- cấu hình nào chọn implementation;
- test nào chỉ chạy với implementation hiện tại;
- script hoặc batch job nào dùng API.

Điều này giúp xác định thay đổi có làm lộ phụ thuộc ẩn hoặc buộc consumer sửa hay không.

### 4.3. Baseline vận hành

Thu thập các chỉ số phù hợp:

- latency p50, p95, p99;
- tỷ lệ thành công và lỗi theo loại;
- timeout;
- retry count;
- throughput;
- connection và thread pool saturation;
- queue backlog;
- chi phí hoặc giới hạn provider;
- thời gian phục hồi khi dependency lỗi.

Không cần đo mọi chỉ số nếu không liên quan đến giả thuyết. Chọn ít chỉ số nhưng có ý nghĩa.

### 4.4. Baseline dữ liệu

Với hệ thống có state, xác định:

- nguồn dữ liệu có thẩm quyền;
- định danh giao dịch;
- trạng thái trước và sau;
- quy tắc lưu lịch sử;
- event hoặc audit record;
- dữ liệu có thể được tạo lại hay không.

Không thử thay implementation trên dữ liệu production có tác dụng phụ nếu chưa có kế hoạch bảo vệ, quyền và điều kiện rollback phù hợp.

## 5. Thiết kế thử nghiệm theo từng cấp độ

Thử nghiệm nên tiến hành từ phạm vi nhỏ tới phạm vi có rủi ro cao hơn. Mỗi cấp độ cung cấp một loại bằng chứng.

~~~mermaid
flowchart TD
    A["Xác định hợp đồng và giả thuyết"]
    B["Unit / contract tests"]
    C["Integration environment"]
    D["Consumer compatibility"]
    E["Controlled traffic or shadow test"]
    F["Canary / staged rollout"]
    G["Observe and decide"]
    H["Accept or rollback"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

### 5.1. Cấp 1: contract test trong process

Chạy cùng một bộ test với từng implementation. Đây là cách nhanh để phát hiện khác biệt về kết quả, lỗi và trạng thái.

### 5.2. Cấp 2: integration test

Kết nối adapter với sandbox, test database hoặc mock server có hành vi thực tế hơn. Kiểm tra serialization, authentication, transaction và resource lifecycle.

### 5.3. Cấp 3: consumer compatibility

Giữ nguyên caller và thay implementation ở composition root. Xác nhận các module phụ thuộc không cần sửa hoặc chỉ cần thay đổi cấu hình đã dự kiến.

### 5.4. Cấp 4: shadow hoặc replay test

Gửi cùng input tới implementation mới trong môi trường được kiểm soát, nhưng chỉ một implementation có quyền tạo tác dụng phụ thật. So sánh kết quả đã chuẩn hóa.

Với thao tác có tác dụng phụ như thu tiền, gửi email hoặc ghi dữ liệu, không gửi lặp request thật chỉ để so sánh. Dùng sandbox, dry-run, replay dữ liệu đã ẩn danh hoặc một đường quan sát không commit.

### 5.5. Cấp 5: canary hoặc staged rollout

Nếu đã có đủ bằng chứng và được phê duyệt theo quy trình triển khai, chuyển một phần traffic hoặc một nhóm tenant sang implementation mới. Theo dõi metric và có điều kiện dừng, rollback cụ thể.

STEP 4 chỉ mô tả thiết kế thử nghiệm và tiêu chí. Việc triển khai thật cần được thực hiện theo quyền và quy trình release của hệ thống.

## 6. Contract test dùng chung cho các implementation

Contract test là trung tâm của thử nghiệm thay thế. Nó mô tả những bảo đảm mà mọi implementation phải đáp ứng.

### 6.1. Định nghĩa port theo nhu cầu caller

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(PaymentAuthorization request);
    CaptureResult capture(CaptureRequest request);
    PaymentStatusResult statusOf(PaymentId paymentId);
}
~~~

Port nên dùng kiểu thuộc ứng dụng. Không đưa ProviderRequest, ProviderResponse hoặc exception SDK vào chữ ký.

### 6.2. Tạo contract test suite

~~~java
abstract class PaymentPortContractTest {
    protected abstract PaymentPort createPaymentPort();

    @Test
    void rejectsNegativeAmount() {
        PaymentPort port = createPaymentPort();

        assertThatThrownBy(() ->
            port.authorize(paymentWithAmount(Money.usd("-1.00")))
        ).isInstanceOf(InvalidPaymentAmount.class);
    }

    @Test
    void repeatedRequestIdDoesNotCreateSecondAuthorization() {
        PaymentPort port = createPaymentPort();
        PaymentAuthorization request =
            validAuthorization().withRequestId(RequestId.of("request-42"));

        AuthorizationResult first = port.authorize(request);
        AuthorizationResult second = port.authorize(request);

        assertThat(second.paymentId()).isEqualTo(first.paymentId());
    }
}
~~~

Đây là phác thảo. Contract thật cần định nghĩa rõ phạm vi idempotency, thời hạn lưu key, hành vi khi cùng key nhưng payload khác, và cách kiểm tra số tác dụng phụ.

### 6.3. Chạy cùng contract cho từng adapter

~~~java
class ProviderAPaymentContractTest extends PaymentPortContractTest {
    @Override
    protected PaymentPort createPaymentPort() {
        return new ProviderAPaymentAdapter(providerASandbox());
    }
}

class ProviderBPaymentContractTest extends PaymentPortContractTest {
    @Override
    protected PaymentPort createPaymentPort() {
        return new ProviderBPaymentAdapter(providerBSandbox());
    }
}
~~~

Một bộ test chung giúp phát hiện implementation nào không đáp ứng hợp đồng. Tuy nhiên, không nên làm suy yếu contract để một implementation pass. Nếu provider không hỗ trợ một capability, hãy tách capability hoặc loại provider đó khỏi lựa chọn cho use case cần bảo đảm này.

### 6.4. Phân biệt contract chung và đặc tính riêng

Không phải mọi hành vi riêng của provider đều cần trở thành hợp đồng chung. Ví dụ:

- mã giao dịch riêng của provider;
- thời gian xử lý trung bình;
- giới hạn request riêng;
- loại webhook đặc thù.

Đặc tính riêng có thể được kiểm thử trong adapter test hoặc tài liệu capability. Contract chung chỉ chứa điều caller có quyền dựa vào.

## 7. Kiểm tra ngữ nghĩa và các trường hợp biên

Thay thế thường thất bại ở ngữ nghĩa, không phải ở chữ ký phương thức.

### 7.1. Giá trị và đơn vị

Kiểm tra:

- tiền theo major/minor unit;
- timezone và định dạng thời gian;
- làm tròn;
- độ chính xác số;
- null, empty và missing field;
- encoding;
- định danh nội bộ so với định danh provider.

Ví dụ, 12.50 USD không được chuyển thành 1250.00 USD hoặc 12 USD khi thay SDK.

### 7.2. Trạng thái

Hai provider có thể có state machine khác nhau. Hợp đồng ứng dụng cần định nghĩa trạng thái ổn định:

| Trạng thái ứng dụng | Ý nghĩa |
|---|---|
| Pending | Chưa có kết quả cuối cùng |
| Authorized | Đã được cấp phép thanh toán |
| Captured | Tiền đã được thu |
| Declined | Bị từ chối theo kết quả nghiệp vụ |
| Failed | Thao tác thất bại theo định nghĩa hợp đồng |
| Unknown | Caller chưa thể xác định kết quả |

Không gộp Pending và Failed nếu caller cần xử lý khác nhau. Timeout sau khi gửi request có thể dẫn tới Unknown thay vì Failed.

### 7.3. Lỗi và retry

Kiểm tra:

- lỗi xác thực;
- rate limit;
- lỗi mạng trước khi gửi;
- timeout sau khi gửi;
- server error;
- business decline;
- response không hợp lệ;
- lỗi khi truy vấn trạng thái.

Hai adapter phải giữ cùng ngữ nghĩa mà caller dựa vào, dù exception gốc khác nhau.

### 7.4. Idempotency và duplicate delivery

Thử:

- gửi lại cùng RequestId;
- gửi đồng thời hai request cùng key;
- cùng key nhưng payload khác;
- timeout rồi truy vấn trạng thái;
- webhook giao lặp;
- event đến sai thứ tự.

Kết quả cần khớp bảo đảm hợp đồng. Chỉ kiểm tra response giống nhau là chưa đủ nếu hệ thống vẫn tạo hai giao dịch.

### 7.5. Ordering và consistency

Nếu implementation mới phát event trước commit hoặc cập nhật read model trễ hơn, consumer có thể quan sát khác biệt. Hợp đồng cần nêu rõ:

- khi nào kết quả được xem là có hiệu lực;
- event có thể đến lặp hay sai thứ tự không;
- query status có tính nhất quán đến mức nào;
- consumer cần retry hoặc deduplicate ra sao.

## 8. Giữ caller cố định để đo tác động thay thế

Để biết abstraction có bảo vệ caller không, giữ nguyên caller trong thử nghiệm.

### 8.1. Thay tại composition root

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(ProviderBClient client) {
        return new ProviderBPaymentAdapter(client);
    }
}
~~~

Nếu CheckoutService vẫn compile và test mà không thay đổi, đó là bằng chứng ban đầu rằng caller phụ thuộc port thay vì implementation cụ thể.

### 8.2. Không sửa caller để thích nghi trong lượt thử đầu

Nếu cần sửa CheckoutService để gọi method hoặc kiểu riêng của Provider B, ghi nhận đó là contract leakage hoặc mismatch. Không âm thầm sửa caller rồi kết luận thay thế thành công.

Có thể mở một nhánh thử nghiệm thứ hai để đánh giá thay đổi hợp đồng, nhưng phải phân biệt rõ kết quả đó với phép thử thay implementation.

### 8.3. Đo phạm vi thay đổi

Ghi lại:

- số file production phải sửa;
- số module hoặc package phải sửa;
- số consumer phải release lại;
- số migration hoặc cấu hình mới;
- số exception hoặc mapping đặc thù;
- số test phải thay;
- số thao tác thủ công khi triển khai.

Không chỉ đếm dòng code. Một thay đổi một dòng trong schema dùng chung có thể ảnh hưởng nhiều dịch vụ hơn một adapter vài trăm dòng.

### 8.4. Phân biệt thay đổi bắt buộc và thay đổi do công cụ

Một số file có thể cần cập nhật version hoặc wiring ở composition root. Điều đó không nhất thiết là coupling xấu. Hãy phân loại:

- thay đổi ở composition root được dự kiến;
- thay đổi bên trong adapter;
- thay đổi contract;
- thay đổi caller;
- thay đổi dữ liệu hoặc vận hành.

Mục tiêu là caller và domain không bị buộc biết chi tiết implementation mới khi hợp đồng vẫn giữ nguyên.

## 9. Kiểm soát biến và môi trường thử nghiệm

Thử nghiệm có kiểm soát cần tránh việc nhiều yếu tố thay đổi cùng lúc làm sai lệch kết luận.

### 9.1. Dùng cùng input và workload

Với hai implementation, dùng cùng tập fixture hoặc bản ghi đã ẩn danh, cùng thứ tự request khi cần kiểm tra ordering, cùng concurrency và cùng thời gian đo.

Nếu workload khác nhau, so sánh latency hoặc error rate không có ý nghĩa trực tiếp.

### 9.2. Cô lập dữ liệu và tác dụng phụ

Dùng:

- sandbox riêng;
- database/schema test;
- tài khoản thử nghiệm;
- namespace hoặc tenant riêng;
- queue riêng;
- mock server;
- dữ liệu replay đã ẩn danh.

Không để thử nghiệm provider mới tác động vào giao dịch hoặc dữ liệu của người dùng thật.

### 9.3. Kiểm soát phiên bản

Ghi rõ:

- commit application;
- version adapter;
- SDK version;
- API version;
- schema version;
- cấu hình và feature flag;
- môi trường chạy;
- test suite và seed.

Không thể tái hiện kết quả nếu thiếu các thông tin này.

### 9.4. Chỉ thay một biến chính mỗi lượt

Ví dụ, nếu muốn đo ảnh hưởng của Provider B, giữ nguyên application và workload. Nếu đồng thời thay database, retry policy và API version, kết quả không cho biết yếu tố nào tạo khác biệt.

Nếu cần factorial experiment với nhiều biến, xác định trước ma trận kết hợp, số lần chạy và cách phân tích.

### 9.5. Lặp lại đủ để phân biệt tín hiệu và nhiễu

Một lần chạy pass không chứng minh độ ổn định. Lặp lại theo workload và khoảng thời gian phù hợp, đặc biệt với latency, concurrency và lỗi hiếm.

Không tăng số lần chạy một cách máy móc. Xác định trước điều kiện dừng và mức độ tin cậy cần thiết.

## 10. Đo kết quả thay thế

Kết quả nên kết hợp kiểm tra nhị phân của hợp đồng với các chỉ số định lượng.

### 10.1. Contract pass rate

Tỷ lệ contract test pass:

\[
ContractPassRate = \frac{PassedContractTests}{TotalRequiredContractTests}
\]

Một implementation chỉ được xem là đáp ứng hợp đồng khi tất cả test bắt buộc pass. Không dùng tỷ lệ trung bình để che một vi phạm nghiêm trọng như idempotency hoặc quyền truy cập.

### 10.2. Consumer change count

Đếm số consumer cần thay đổi để thay implementation:

\[
ConsumerChangeCount = \left|\{c \mid c\ cần\ sửa\}\right|
\]

Nếu thay implementation mà hợp đồng không đổi, mục tiêu thường là không phải sửa consumer. Cấu hình composition root hoặc adapter có thể cần đổi.

### 10.3. Change surface

Đo phạm vi thay đổi theo:

- file;
- module;
- package;
- API contract;
- database schema;
- deployment unit;
- team cần phối hợp.

Nên phân biệt file test, wiring và mã nghiệp vụ để tránh một con số đơn giản làm sai kết luận.

### 10.4. Adaptation effort

Ghi thời gian từ khi bắt đầu tích hợp đến khi adapter mới vượt qua contract test và consumer test. Tách thời gian:

- đọc tài liệu và hiểu capability;
- mapping dữ liệu;
- xử lý lỗi;
- cấu hình;
- sửa caller;
- kiểm thử;
- vận hành và triển khai.

Thời gian phụ thuộc kinh nghiệm nhóm và độ phức tạp provider, nên cần ghi bối cảnh khi so sánh giữa các lần.

### 10.5. Behavioral divergence

Đếm và phân loại khác biệt giữa hai implementation:

- kết quả khác;
- trạng thái khác;
- side effect khác;
- thứ tự event khác;
- lỗi khác;
- dữ liệu lưu khác;
- timing khác.

Một khác biệt chỉ được chấp nhận khi hợp đồng cho phép và caller xử lý đúng.

### 10.6. Operational metrics

Đo latency percentile, throughput, timeout, retry, saturation, queue lag và error rate theo cùng workload. Dùng cùng cửa sổ đo và loại bỏ thời gian warm-up nếu chính sách thí nghiệm quy định.

### 10.7. Risk and recovery

Ghi:

- số lỗi nghiêm trọng;
- khả năng phát hiện lỗi;
- thời gian rollback;
- dữ liệu cần đối soát;
- tác động tới consumer;
- khả năng khôi phục trạng thái.

Khả năng thay thế tốt còn bao gồm khả năng quay lại implementation cũ khi thử nghiệm thất bại.

## 11. Shadow testing và so sánh kết quả

Shadow testing gửi cùng input tới implementation mới để so sánh kết quả, trong khi implementation hiện tại vẫn là nguồn quyết định chính.

### 11.1. Luồng shadow

~~~mermaid
flowchart TD
    R["Incoming Request"]
    C["Normalize Input"]
    A["Current Implementation"]
    B["Candidate Implementation"]
    D["Compare Normalized Results"]
    O["Return Current Result"]
    M["Metrics / Difference Log"]
    R --> C
    C --> A
    C --> B
    A --> D
    B --> D
    A --> O
    D --> M
~~~

Candidate result không được ghi dữ liệu hoặc tạo side effect có thể nhìn thấy đối với người dùng nếu thử nghiệm chỉ nhằm so sánh.

### 11.2. Chuẩn hóa trước khi so sánh

Hai provider có thể trả:

- ID khác nhau;
- timestamp khác nhau;
- trường metadata riêng;
- thứ tự phần tử khác;
- định dạng decimal khác.

So sánh cần loại bỏ khác biệt không thuộc hợp đồng và giữ lại khác biệt có ý nghĩa. Không normalize quá mức khiến lỗi ngữ nghĩa bị che.

### 11.3. Tránh gọi lặp side effect

Không gửi hai lệnh thu tiền, đặt hàng hoặc gửi email thật chỉ để đối chiếu. Có thể:

- chạy candidate trong sandbox;
- dùng API dry-run nếu provider hỗ trợ;
- dùng mock server;
- replay input đã ẩn danh trong môi trường riêng;
- chỉ shadow các thao tác đọc;
- dùng bản ghi đã scrub và chặn outbound side effect.

### 11.4. Giới hạn dữ liệu và quyền

Shadow input có thể chứa dữ liệu cá nhân hoặc bí mật. Cần tối thiểu hóa dữ liệu, ẩn danh, giới hạn quyền truy cập, thời gian lưu và log. Không sao chép payload production sang môi trường thử nghiệm nếu chưa có cơ chế bảo vệ được phê duyệt.

### 11.5. Phân tích sai khác

Mỗi sai khác nên được phân loại:

- sai mapping;
- khác biệt được hợp đồng cho phép;
- khác biệt do dữ liệu hoặc timing;
- capability không tương đương;
- lỗi adapter;
- lỗi provider;
- không đủ bằng chứng.

Không chỉ báo một tỷ lệ khác biệt tổng. Hãy giữ ví dụ tái hiện được và mức độ ảnh hưởng.

## 12. Canary và staged rollout

Sau khi contract và integration test đạt, canary có thể kiểm tra candidate với một phần traffic thật. Đây là thử nghiệm vận hành có rủi ro cao hơn và cần kiểm soát release.

### 12.1. Chọn phạm vi nhỏ

Có thể bắt đầu bằng:

- tenant nội bộ;
- nhóm tài khoản thử nghiệm;
- một phần traffic đọc;
- một vùng hoặc một instance;
- một loại request không tạo tác dụng phụ quan trọng.

Phạm vi cần đủ đại diện để quan sát, nhưng đủ nhỏ để giới hạn tác động.

### 12.2. Xác định guardrail

Ví dụ:

- error rate không tăng vượt ngưỡng;
- latency p95/p99 nằm trong SLO;
- không có duplicate transaction;
- không có data integrity violation;
- circuit breaker không mở bất thường;
- không tăng backlog hoặc retry storm;
- support và business metric không suy giảm.

### 12.3. Điều kiện dừng

Trước khi bắt đầu, xác định ai có quyền dừng, metric nào kích hoạt dừng, cách chuyển traffic về implementation cũ và cách xử lý request đang chạy.

Không đợi đến khi lỗi lan rộng mới quyết định rollback.

### 12.4. Rollback phải được thử

Một cấu hình có thể chuyển provider mới sang provider cũ, nhưng dữ liệu đã tạo bởi provider mới có thể không đọc được bởi provider cũ. Cần thử:

- mapping ID;
- trạng thái giao dịch đang pending;
- webhook còn đến;
- request đang xử lý;
- dữ liệu cần reconciliation;
- khả năng tiếp tục thao tác với resource cũ.

Rollback không chỉ là đổi một property nếu hai provider có state khác nhau.

## 13. Đánh giá khả năng thay thế ở các loại ranh giới

Thử nghiệm cần phù hợp với loại dependency được thay.

### 13.1. Thay thư viện trong process

Kiểm tra:

- API công khai mà application sử dụng;
- kiểu và exception rò rỉ;
- version compatibility;
- resource lifecycle;
- thread safety;
- hiệu năng và memory;
- license và security advisory.

Giữ caller cố định, thay adapter hoặc implementation tại composition root.

### 13.2. Thay database adapter

Kiểm tra:

- repository contract;
- transaction semantics;
- isolation level;
- locking;
- unique constraint;
- precision và timezone;
- pagination và ordering;
- migration và dữ liệu lịch sử.

Hai database có thể cùng hỗ trợ SQL nhưng khác semantics. Contract test trong memory database không thay thế integration test với engine mục tiêu.

### 13.3. Thay message broker

Kiểm tra:

- delivery guarantee;
- ordering;
- duplicate delivery;
- retry và dead-letter behavior;
- partition/key semantics;
- acknowledgement;
- schema compatibility;
- consumer offset và replay.

Một port chỉ có publish/subscribe chưa chắc thể hiện các bảo đảm vận hành mà consumer cần.

### 13.4. Thay dịch vụ ngoài

Kiểm tra:

- authentication;
- rate limit;
- timeout;
- idempotency;
- webhook;
- trạng thái cuối cùng;
- dữ liệu và định danh;
- hỗ trợ và SLA.

Sandbox và canary cần có guardrail, không dùng side effect thật để tạo dữ liệu so sánh.

### 13.5. Thay thuật toán

Giữ input và invariant, so sánh kết quả với reference implementation. Với thuật toán gần đúng, xác định tolerance và phân phối kết quả trước. Không đòi hỏi output giống từng bit nếu hợp đồng chỉ cam kết sai số hoặc tính chất.

## 14. Khi thử nghiệm thất bại, diễn giải thế nào?

Fail không có nghĩa mọi abstraction đều vô dụng. Nó là bằng chứng cho thấy một hoặc nhiều giả định chưa đúng.

### 14.1. Caller phải sửa

Có thể:

- port đang phản ánh provider cũ;
- kiểu dữ liệu công khai làm lộ implementation;
- caller tự dựa vào exception hoặc trạng thái riêng;
- nhiều module truy cập SDK trực tiếp;
- composition root chưa là nơi duy nhất chọn implementation.

Hãy truy vết chính xác dependency bị lộ và xem có nên thay hợp đồng hoặc di chuyển mapping.

### 14.2. Contract test không pass

Có thể:

- implementation mới không đáp ứng capability;
- contract chưa định nghĩa đủ;
- test đang kiểm tra chi tiết riêng của provider cũ;
- mapping hoặc error translation sai;
- assumption về timing hoặc consistency không đúng.

Không xóa assertion chỉ để làm candidate pass. Xem lại liệu assertion là bảo đảm nghiệp vụ hay chi tiết không cần thiết.

### 14.3. Hiệu năng không đạt

Candidate có thể cần nhiều network hop, latency provider cao hoặc connection pool chưa đúng. Cần phân biệt giới hạn của provider với lỗi cấu hình hoặc adapter.

Nếu hợp đồng yêu cầu latency thấp hơn khả năng provider, implementation đó không phù hợp cho use case dù API có cùng chữ ký.

### 14.4. Dữ liệu không tương thích

Nếu ID, trạng thái hoặc lịch sử không thể chuyển đổi, cần đánh giá migration và ownership. Một adapter không thể giải quyết hoàn toàn khác biệt dữ liệu đã tồn tại nếu thiếu quy trình chuyển đổi.

### 14.5. Phạm vi thử nghiệm chưa đủ

Test có thể chỉ bao phủ happy path, một profile hoặc một loại tenant. Hãy ghi rõ giới hạn và mở rộng ma trận trước khi kết luận.

## 15. Tránh kết luận sai từ thử nghiệm

Một thử nghiệm có kiểm soát vẫn có thể bị thiết kế sai.

### 15.1. Chỉ kiểm tra compile

Compile chứng minh caller tương thích về kiểu, không chứng minh semantics, side effects, performance hoặc failure behavior.

### 15.2. Chỉ kiểm tra happy path

Hai adapter có thể cùng trả thành công nhưng khác ở duplicate, timeout, decline, retry hoặc trạng thái pending. Bao phủ các trường hợp có tác động nghiệp vụ.

### 15.3. Thay nhiều yếu tố cùng lúc

Nếu đổi adapter, schema, caller và retry policy trong một lượt, không biết nguyên nhân khác biệt. Chia thử nghiệm hoặc thiết kế ma trận biến có kiểm soát.

### 15.4. So sánh dữ liệu không tương đương

Dùng input khác nhau, workload khác hoặc môi trường không cùng điều kiện làm kết quả không thể so sánh. Ghi lại seed, version và cấu hình.

### 15.5. Bỏ qua trạng thái chưa xác định

Timeout có thể xảy ra sau khi provider đã thực hiện tác vụ. Coi mọi timeout là thất bại và retry có thể tạo duplicate. Contract cần thể hiện Unknown và cách truy vấn.

### 15.6. Coi fake test là bằng chứng production

Fake kiểm tra logic caller và contract trong phạm vi fake mô phỏng. Nó không chứng minh network, credential, rate limit hoặc semantics của provider thật.

### 15.7. Chỉ đo số dòng code

Một adapter nhiều dòng có thể cô lập tốt một SDK phức tạp. Một thay đổi một dòng có thể tác động nhiều consumer. Đo change surface và consumer impact, không chỉ LOC.

### 15.8. Bỏ qua rollback

Thay thế thành công trong test nhưng không thể quay lại sau khi tạo dữ liệu mới là rủi ro release. Cần kiểm tra tương thích ngược và khả năng phục hồi.

## 16. Quy trình thực hiện controlled substitution experiment

Có thể dùng quy trình sau cho một lần đánh giá adapter hoặc dependency:

1. **Xác định mục tiêu:** thay implementation nào và lý do?
2. **Định nghĩa hợp đồng:** liệt kê hành vi, dữ liệu, lỗi và bảo đảm caller dựa vào.
3. **Đặt giả thuyết:** nêu rõ caller nào phải giữ nguyên và metric nào phải đạt.
4. **Chọn phạm vi:** unit, contract, integration, shadow hay canary.
5. **Thiết lập baseline:** lưu version, cấu hình, workload, kết quả và dependency graph.
6. **Kiểm soát biến:** chỉ thay implementation chính; giữ input và môi trường so sánh.
7. **Chuẩn bị dữ liệu an toàn:** fixture riêng, sandbox, namespace và side-effect guard.
8. **Chạy contract test:** dùng cùng bộ test bắt buộc cho cả implementation.
9. **Chạy integration test:** xác minh giao thức, transaction, authentication và lifecycle.
10. **Giữ caller cố định:** thay ở composition root và ghi nhận mọi thay đổi caller cần thiết.
11. **Đo hành vi và vận hành:** correctness, latency, error, retry, data integrity và resource use.
12. **Thử rollback:** xác nhận có thể quay lại trong điều kiện đã định.
13. **Phân tích sai khác:** phân loại lỗi, khác biệt hợp lệ và giới hạn bằng chứng.
14. **Ra quyết định:** accept, reject, redesign contract hoặc cần thêm thử nghiệm.
15. **Lưu kết quả:** giả thuyết, cấu hình, version, seed, metric, log đã làm sạch và người chịu trách nhiệm.

## 17. Mẫu ghi nhận kết quả thử nghiệm

Một báo cáo ngắn nên đủ để người khác hiểu điều gì đã được kiểm tra và giới hạn ở đâu.

| Trường | Nội dung cần ghi |
|---|---|
| Mục tiêu | Implementation và lý do thay |
| Hợp đồng | Port, version và các bảo đảm |
| Baseline | Implementation hiện tại, commit và metric |
| Candidate | Implementation mới, SDK/API version |
| Caller | Module được giữ nguyên và thay đổi phát sinh |
| Môi trường | Sandbox, database, profile và workload |
| Test | Contract, integration, shadow hoặc canary |
| Kết quả | Pass/fail và sai khác quan sát được |
| Metric | Latency, error, throughput, resource và data |
| Rollback | Điều kiện, thao tác và kết quả kiểm tra |
| Giới hạn | Trường hợp chưa được bao phủ |
| Quyết định | Chấp nhận, từ chối hoặc thử tiếp |

Không ghi secret, token, dữ liệu cá nhân hoặc payload nhạy cảm trong báo cáo. Dùng ID đã ẩn danh và tham chiếu đến hệ thống lưu trữ được kiểm soát nếu cần.

## 18. Checklist review

Trước khi kết luận một implementation có thể thay thế, hãy hỏi:

- [ ] Hợp đồng và các bảo đảm caller dựa vào đã được định nghĩa?
- [ ] Giả thuyết và tiêu chí pass/fail được xác định trước?
- [ ] Baseline về hành vi, phụ thuộc, dữ liệu và vận hành đã được ghi?
- [ ] Caller được giữ cố định trong phép thử thay implementation?
- [ ] Contract test chung chạy với cả implementation?
- [ ] Đã kiểm tra lỗi, timeout, duplicate, idempotency và trạng thái chưa xác định?
- [ ] Đã kiểm tra dữ liệu, đơn vị, ordering và consistency?
- [ ] Môi trường, workload, version và cấu hình có thể tái hiện?
- [ ] Side effect được cô lập hoặc chặn trong shadow test?
- [ ] Số consumer và phạm vi thay đổi đã được đo?
- [ ] Latency, throughput, error và resource use đạt ngưỡng?
- [ ] Capability mismatch được nhận diện trung thực?
- [ ] Rollback và reconciliation đã được kiểm tra?
- [ ] Kết quả nêu rõ giới hạn và phần chưa được thử?
- [ ] Quyết định được lưu cùng bằng chứng?

## 19. Ghi nhớ

- Khả năng thay thế được chứng minh bằng hành vi và phạm vi thay đổi, không chỉ bằng việc hai lớp cùng implement một interface.
- Hợp đồng cần mô tả kết quả, lỗi, trạng thái, dữ liệu, idempotency và các bảo đảm caller thực sự dựa vào.
- Thử nghiệm có kiểm soát cần giả thuyết, baseline, biến được giữ cố định và tiêu chí thành công xác định trước.
- Contract test dùng chung phát hiện khác biệt hành vi giữa các implementation.
- Giữ caller cố định giúp đo abstraction có thực sự cô lập thay đổi hay không.
- Shadow test và canary cần sandbox, side-effect guard, guardrail và rollback rõ ràng.
- Đo consumer change count, change surface, adaptation effort, behavioral divergence và operational metrics.
- Thay database, broker, provider hoặc thuật toán cần kiểm tra semantics riêng của từng loại ranh giới.
- Kết quả pass chỉ có ý nghĩa trong phạm vi input, cấu hình, môi trường và workload đã thử.

Một thử nghiệm thay thế có kiểm soát biến lời hứa về liên kết lỏng thành bằng chứng có thể review. Khi implementation mới giữ được hợp đồng, caller không phải biết chi tiết thay đổi, dữ liệu và vận hành vẫn trong giới hạn, nhóm có cơ sở đáng tin cậy hơn để quyết định có nên chấp nhận việc thay thế hay cần cải thiện ranh giới trước.
