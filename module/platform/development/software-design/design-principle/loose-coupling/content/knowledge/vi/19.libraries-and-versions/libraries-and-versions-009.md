# Kiểm chứng nâng cấp thư viện bằng hợp đồng và kịch bản sử dụng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao nâng cấp thư viện cần kiểm tra hành vi mà ứng dụng đang dựa vào, không chỉ kiểm tra mã có biên dịch.
- Xác định hợp đồng của một thư viện qua góc nhìn consumer và ranh giới adapter.
- Ghi lại hành vi hiện tại bằng các kịch bản sử dụng có ý nghĩa nghiệp vụ.
- Xây dựng contract test để so sánh implementation trước và sau nâng cấp.
- Phân biệt tương thích source, binary, runtime, schema và behavioral compatibility.
- Kiểm tra các thay đổi về lỗi, null, thời gian, concurrency, lifecycle và side effect.
- Lập kế hoạch nâng cấp, rollout và rollback với phạm vi ảnh hưởng có thể quan sát.

## 1. Nâng cấp thư viện là một thay đổi tại ranh giới phụ thuộc

Ứng dụng thường phụ thuộc vào thư viện để thực hiện một capability như truy cập database, serialize JSON, gửi HTTP request, xử lý ngày giờ, xác thực hoặc thanh toán. Khi nâng cấp phiên bản, nhóm phát triển thay đổi một thành phần nằm ngoài quyền kiểm soát trực tiếp của mình.

Một phiên bản mới có thể:

- Đổi hoặc xóa method, constructor, class và package.
- Thay đổi kiểu dữ liệu, giá trị mặc định hoặc cách biểu diễn kết quả.
- Thay đổi thứ tự gọi callback hoặc thời điểm hoàn thành thao tác.
- Thay đổi cách xử lý timeout, retry, exception hoặc null.
- Thay đổi hành vi thread-safety, connection pool, cache hoặc resource lifecycle.
- Kéo theo phiên bản mới của dependency bắc cầu, runtime hoặc framework.
- Sửa lỗi cũ nhưng làm lộ ra giả định sai mà ứng dụng đang dựa vào.

Vì vậy, việc nâng cấp không chỉ là thay số phiên bản trong file cấu hình. Cần xác minh rằng những cam kết mà ứng dụng cần vẫn được giữ sau khi thay implementation.

Trong thiết kế liên kết lỏng, ứng dụng nên phụ thuộc vào một hợp đồng có ý nghĩa với consumer. Thư viện bên ngoài được đặt phía sau adapter hoặc port khi điều đó giúp bảo vệ mô hình nghiệp vụ. Hợp đồng này tạo ra một điểm kiểm tra ổn định: có thể thay phiên bản hoặc nhà cung cấp mà không bắt mọi consumer hiểu API nội bộ của thư viện.

## 2. Phân biệt tương thích API với tương thích hành vi

Một thư viện mới có thể tương thích ở một khía cạnh nhưng không tương thích ở khía cạnh khác.

| Loại tương thích | Câu hỏi cần kiểm tra | Ví dụ thay đổi có thể ảnh hưởng |
| --- | --- | --- |
| Source compatibility | Mã nguồn ứng dụng còn biên dịch được không? | Đổi tên method, tham số hoặc package. |
| Binary compatibility | Bytecode đã biên dịch có thể liên kết với thư viện mới không? | Xóa method hoặc thay đổi chữ ký ở mức JVM. |
| Runtime compatibility | Ứng dụng có khởi động và chạy trong runtime hiện tại không? | Yêu cầu JDK mới, class loading hoặc module thay đổi. |
| Behavioral compatibility | Kết quả và tác dụng phụ còn đúng với điều consumer dựa vào không? | Timeout, retry, null, thứ tự hoặc quy tắc làm tròn thay đổi. |
| Data/schema compatibility | Dữ liệu đã lưu hoặc message cũ còn đọc được không? | Đổi định dạng serialization, enum hoặc schema. |
| Operational compatibility | Hệ thống còn đáp ứng yêu cầu vận hành không? | Pool mặc định, metric, log, memory hoặc latency thay đổi. |

Mã biên dịch thành công chỉ chứng minh một phần source compatibility. Nó không chứng minh ứng dụng giữ nguyên semantics. Ví dụ, method charge() vẫn tồn tại nhưng phiên bản mới có thể trả về trạng thái PENDING trong trường hợp trước đây adapter chỉ trả về sau khi biết kết quả cuối cùng. Consumer tiếp tục biên dịch nhưng có thể đánh dấu đơn hàng đã thanh toán quá sớm.

Tương tự, một thư viện có thể giữ API nhưng đổi giá trị mặc định của timeout hoặc chuyển callback từ đồng bộ sang bất đồng bộ. Các thay đổi này có thể phá giả định của ứng dụng mà compiler không phát hiện.

## 3. Xác định hợp đồng từ nhu cầu của consumer

Trước khi đọc migration guide hoặc sửa dependency, hãy xác định ứng dụng thực sự cần gì từ thư viện.

Giả sử ứng dụng cần một capability thanh toán. Consumer có thể dựa vào các cam kết:

- Một yêu cầu thanh toán gắn với một order ID và một idempotency key.
- Số tiền có đơn vị và currency rõ ràng.
- Kết quả phân biệt được đã chấp nhận, bị từ chối và chưa xác định.
- Lỗi timeout không bị hiểu nhầm thành giao dịch chắc chắn thất bại.
- Retry cùng một ý định không tạo thêm giao dịch.
- Dữ liệu nhạy cảm không xuất hiện trong log hoặc exception message.
- Kết nối được đóng đúng cách và thao tác có giới hạn thời gian.

Đây mới là hợp đồng của consumer. API cụ thể của SDK chỉ là một cách triển khai hợp đồng đó.

### 3.1. Hợp đồng cần mô tả nhiều hơn chữ ký method

Với mỗi capability, hãy ghi nhận:

1. **Input:** trường bắt buộc, đơn vị, miền giá trị, nullability và validation.
2. **Output:** kết quả, trạng thái, kiểu dữ liệu và điều kiện hoàn tất.
3. **Error:** loại lỗi, nguyên nhân, lỗi có thể retry và cách phân biệt kết quả không xác định.
4. **Side effect:** dữ liệu được ghi, message được phát hoặc tác vụ bên ngoài được thực hiện.
5. **Timing:** synchronous hay asynchronous, timeout, deadline và thứ tự.
6. **Concurrency:** có thể gọi đồng thời trên cùng instance hay không.
7. **Lifecycle:** ai tạo, đóng, dispose hoặc tái sử dụng resource.
8. **Consistency:** kết quả phản ánh snapshot nào và có thể stale trong bao lâu.
9. **Security:** dữ liệu nào được gửi, lưu hoặc ghi log.
10. **Observability:** correlation ID, metric và thông tin chẩn đoán nào được bảo đảm.

Không phải mọi hợp đồng đều cần quy định tất cả các mục. Hãy ghi rõ những điều consumer thực sự dựa vào và những giới hạn cần thiết để sử dụng implementation an toàn.

### 3.2. Phân biệt bảo đảm với chi tiết triển khai

Ví dụ, consumer cần biết một khoản thanh toán được chấp nhận hay bị từ chối. Consumer không cần biết SDK gọi endpoint nào, dùng class request nào hoặc lưu connection pool ra sao.

Nếu một chi tiết không ảnh hưởng đến cách consumer sử dụng capability, không cần biến nó thành hợp đồng. Ngược lại, nếu consumer dựa vào một hành vi để tránh thu tiền hai lần, hành vi đó cần được kiểm chứng dù thư viện không nêu rõ trong tên method.

## 4. Đặt thư viện sau adapter để cô lập thay đổi

Một adapter chuyển API của thư viện thành hợp đồng do ứng dụng sở hữu. Nó có thể chuyển đổi kiểu dữ liệu, exception, đơn vị, trạng thái và lifecycle.

Ví dụ, consumer dùng một port:

~~~java
public interface PaymentGateway {
    PaymentResult charge(ChargeCommand command);
}

public record ChargeCommand(
    String orderId,
    Money amount,
    String idempotencyKey
) {}

public sealed interface PaymentResult {
    record Approved(String paymentReference) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
    record Unknown(String correlationReference) implements PaymentResult {}
}
~~~

Adapter dùng SDK của nhà cung cấp:

~~~java
public final class VendorPaymentGateway implements PaymentGateway {
    private final VendorClient client;

    public VendorPaymentGateway(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeCommand command) {
        try {
            VendorResponse response = client.createPayment(
                new VendorRequest(
                    command.orderId(),
                    command.amount().minorUnits(),
                    command.amount().currency(),
                    command.idempotencyKey()
                )
            );

            return switch (response.status()) {
                case ACCEPTED ->
                    new PaymentResult.Approved(response.reference());
                case REJECTED ->
                    new PaymentResult.Declined(response.reasonCode());
                case PROCESSING ->
                    new PaymentResult.Unknown(response.reference());
            };
        } catch (VendorTimeoutException exception) {
            return new PaymentResult.Unknown(command.idempotencyKey());
        } catch (VendorDeclinedException exception) {
            return new PaymentResult.Declined(mapReason(exception));
        }
    }
}
~~~

Đây là ví dụ minh họa; kiểu và exception cụ thể phụ thuộc SDK thực tế. Điểm quan trọng là consumer chỉ thấy PaymentGateway và PaymentResult. Nếu SDK đổi tên response hoặc chuyển từ exception sang status, adapter là nơi được cập nhật.

Adapter không nên chỉ đổi tên class rồi chuyển tiếp toàn bộ kiểu của thư viện. Nếu chữ ký port vẫn dùng VendorRequest hoặc VendorResponse, consumer vẫn phụ thuộc vào provider và ranh giới chưa bảo vệ được ứng dụng.

## 5. Ghi lại baseline trước khi nâng cấp

Một contract test có giá trị khi ta biết hợp đồng đã được thực hiện như thế nào trước thay đổi. Baseline là bằng chứng về hành vi hiện tại mà ứng dụng đang dựa vào.

Baseline không có nghĩa mọi hành vi cũ đều đúng. Nó giúp phân biệt:

- Hành vi được yêu cầu và phải giữ.
- Hành vi ngoài ý muốn cần sửa.
- Hành vi chưa được xác định và cần quyết định trước khi nâng cấp.

### 5.1. Thu thập kịch bản sử dụng thực tế

Chọn các luồng có ý nghĩa nghiệp vụ, không chỉ các method công khai của thư viện:

- Tạo thanh toán thành công.
- Thanh toán bị từ chối.
- Request timeout sau khi provider có thể đã xử lý.
- Retry cùng idempotency key.
- Hai request đến đồng thời cho cùng một order.
- Số tiền biên, currency khác nhau và quy tắc làm tròn.
- Cấu hình thiếu hoặc credential hết hạn.
- Provider trả response không đầy đủ hoặc không nhận diện.
- Đóng client khi ứng dụng dừng.

Nếu thư viện dùng cho JSON serialization, kịch bản có thể gồm dữ liệu null, field không biết, enum mới, ngày giờ có timezone, số lớn và dữ liệu đã lưu từ phiên bản trước. Nếu thư viện truy cập database, cần thêm transaction, timeout, pool exhaustion và xử lý connection bị ngắt.

### 5.2. Ghi kết quả quan sát được

Với mỗi kịch bản, lưu:

- Input đã chuẩn hóa.
- Kết quả mà consumer quan sát.
- Exception hoặc error category.
- Side effect được xác nhận.
- Thời gian xử lý hoặc timeout nếu là yêu cầu.
- Log/metric cần có và dữ liệu không được phép xuất hiện.

Không nhất thiết lưu mọi byte của response từ provider. Hãy ghi lại kết quả theo hợp đồng của ứng dụng, loại bỏ token, PII và bí mật.

### 5.3. Dùng characterization test khi hành vi cũ chưa được tài liệu hóa

Characterization test ghi lại hành vi thực tế của implementation hiện tại. Nó hữu ích với hệ thống lâu năm khi tài liệu thư viện hoặc adapter không đầy đủ.

Sau khi ghi nhận, nhóm phải phân loại từng hành vi. Nếu test ghi lại một bug, không nên mặc nhiên biến bug đó thành hợp đồng lâu dài. Hãy sửa hoặc loại trừ có chủ đích trước khi dùng bộ test làm chuẩn so sánh phiên bản mới.

## 6. Thiết kế contract test có thể chạy trên nhiều implementation

Contract test xác minh một implementation thực hiện đúng cam kết mà consumer cần. Cùng một bộ test nên chạy được với implementation hiện tại, implementation sau nâng cấp và fake phù hợp.

Ví dụ, một bộ kiểm thử cho PaymentGateway:

~~~java
abstract class PaymentGatewayContract {

    protected abstract PaymentGateway gateway();

    @Test
    void returnsApprovedWhenProviderAcceptsPayment() {
        ChargeCommand command = approvedCommand("order-100");

        PaymentResult result = gateway().charge(command);

        assertThat(result)
            .isInstanceOf(PaymentResult.Approved.class);
    }

    @Test
    void mapsDeclineWithoutTreatingItAsTechnicalFailure() {
        ChargeCommand command = declinedCommand("order-101");

        PaymentResult result = gateway().charge(command);

        assertThat(result)
            .isInstanceOf(PaymentResult.Declined.class);
    }

    @Test
    void repeatedCommandWithSameKeyDoesNotCreateAnotherCharge() {
        ChargeCommand command = approvedCommand("order-102");

        PaymentResult first = gateway().charge(command);
        PaymentResult second = gateway().charge(command);

        assertThat(second).isEqualTo(first);
    }
}
~~~

Lớp test trừu tượng mô tả hợp đồng. Các lớp con cung cấp implementation hoặc fixture cụ thể. Với provider thật, test có thể chạy trên sandbox; với fake, test chạy nhanh và tập trung vào consumer contract.

Trong hệ thống thực tế, test idempotency cần xác minh side effect hoặc số giao dịch được tạo, không chỉ so sánh hai object kết quả. Ví dụ trên minh họa cấu trúc suite; fixture phải cung cấp bằng chứng phù hợp với hệ thống.

### 6.1. Kiểm tra kết quả thay vì chi tiết nội bộ

Nên kiểm tra:

- Consumer nhận đúng trạng thái nghiệp vụ.
- Amount và currency được giữ đúng.
- Timeout trở thành kết quả chưa xác định theo hợp đồng.
- Lỗi provider được ánh xạ sang error category ổn định.
- Một request lặp không tạo side effect thứ hai.

Tránh kiểm tra:

- SDK gọi private helper nào.
- Một class nội bộ được tạo bao nhiêu lần nếu số lần đó không phải hợp đồng.
- Tên biến hoặc cấu trúc object trung gian.
- Thứ tự gọi method nội bộ không quan sát được từ consumer.

Test quá sát cấu trúc implementation sẽ thất bại khi refactor dù hành vi vẫn đúng. Nó tạo coupling giữa test và chi tiết mà adapter đang cố che giấu.

## 7. Xây dựng ma trận kịch bản sử dụng

Một kịch bản tốt nêu rõ trạng thái ban đầu, hành động, kết quả kỳ vọng và side effect có thể quan sát.

| Nhóm kịch bản | Điều kiện | Điều cần xác minh |
| --- | --- | --- |
| Thành công | Provider chấp nhận yêu cầu hợp lệ. | Kết quả Approved, reference và amount chính xác. |
| Từ chối nghiệp vụ | Provider từ chối do quy tắc thanh toán. | Kết quả Declined, mã lý do được ánh xạ ổn định. |
| Timeout | Response không đến đúng hạn. | Không kết luận nhầm là Declined hoặc Failed chắc chắn. |
| Retry | Cùng ý định được gửi lại. | Idempotency giữ nguyên, không phát sinh side effect trùng. |
| Input biên | Amount nhỏ nhất/lớn nhất, currency hoặc dữ liệu thiếu. | Validation và đơn vị được giữ đúng. |
| Response lạ | Provider thêm status hoặc thiếu trường. | Adapter xử lý an toàn, không đoán trạng thái thành công. |
| Concurrency | Nhiều request cùng lúc. | Không chia sẻ trạng thái sai hoặc tạo duplicate. |
| Lifecycle | Ứng dụng khởi động và dừng. | Client được cấu hình, tái sử dụng và đóng đúng cách. |
| Security | Lỗi có chứa thông tin nhạy cảm từ provider. | Secret/PII không bị đưa vào log hoặc error trả cho consumer. |
| Hiệu năng | Tải đại diện và provider chậm. | Latency, timeout, pool và memory trong giới hạn. |

Không phải mọi thư viện đều cần mọi hàng trong bảng. Hãy chọn những kịch bản tương ứng với capability và rủi ro của thư viện đang nâng cấp.

## 8. Kiểm tra thay đổi hành vi thường bị bỏ sót

### 8.1. Null, empty và missing

Một phiên bản mới có thể phân biệt trường không xuất hiện, null và chuỗi rỗng theo cách khác trước. Với JSON mapper hoặc SDK tạo request, điều này có thể thay đổi payload gửi ra ngoài.

Kiểm tra:

- Trường null có được serialize hay bị bỏ qua?
- Field không biết có bị từ chối hay được bỏ qua?
- Collection rỗng có khác collection không được cung cấp?
- Default value có được áp dụng ở client hay provider?

### 8.2. Exception và error mapping

Thư viện có thể thay một exception cụ thể bằng exception cha, đổi error code hoặc trả status thay vì ném lỗi. Nếu adapter bắt đúng class cũ, lỗi mới có thể lọt ra ngoài hoặc bị ánh xạ sai.

Consumer cần các nhóm lỗi ổn định như validation, authentication, transient failure, permanent rejection và unknown outcome. Adapter chuyển đổi từ error model của thư viện sang các nhóm này.

Không gom mọi exception thành một lỗi chung nếu consumer cần phân biệt lỗi có thể retry và lỗi nghiệp vụ. Ngược lại, không làm lộ toàn bộ hierarchy exception của provider nếu consumer không cần.

### 8.3. Timeout, retry và idempotency

Phiên bản mới có thể thêm retry mặc định hoặc retry cả lỗi mà trước đây không retry. Điều đó có thể làm tăng độ trễ, tạo tải hoặc lặp side effect nếu thao tác không idempotent.

Kiểm tra:

- Timeout áp dụng cho một lần gọi hay toàn bộ retry sequence?
- Retry có dùng cùng idempotency key không?
- Lỗi nào được retry?
- Backoff và số lần retry có thay đổi không?
- Caller có thể bị timeout trong khi thư viện vẫn tiếp tục xử lý không?

Không để cả thư viện, adapter và consumer tự retry độc lập mà không có ngân sách retry chung. Nhiều tầng retry có thể nhân số lần gọi ngoài dự kiến.

### 8.4. Thread-safety và concurrency

Thư viện có thể đổi client từ thread-safe sang yêu cầu một instance cho mỗi thread, hoặc ngược lại. Một thay đổi như vậy ảnh hưởng cách Spring singleton bean dùng client.

Xác minh:

- Client có thể được chia sẻ giữa nhiều thread không?
- Request builder hoặc mutable configuration có được tái sử dụng an toàn không?
- Callback có chạy trên thread khác không?
- Có cần đồng bộ hóa hoặc giới hạn concurrency?
- Connection pool có giới hạn và được đóng đúng cách không?

Không suy luận thread-safety chỉ từ việc class có tên Client hoặc được đăng ký thành singleton.

### 8.5. Thời gian, timezone và số học

Thư viện xử lý ngày giờ có thể đổi cách parse timezone, daylight saving hoặc precision. Thư viện tiền tệ có thể đổi rounding mode hoặc cách biểu diễn số thập phân.

Kịch bản cần bao gồm:

- Thời điểm ở UTC và timezone địa phương.
- Thời điểm gần ranh giới ngày hoặc chuyển DST.
- Giá trị âm, zero, số lớn và precision biên.
- Quy tắc làm tròn tại đúng vị trí nghiệp vụ yêu cầu.
- Serialization/deserialization của dữ liệu cũ.

Một thay đổi precision nhỏ có thể tạo chênh lệch tài chính hoặc sai thời điểm hết hạn dù mọi method vẫn biên dịch.

### 8.6. Resource lifecycle

Kiểm tra client, stream, connection, executor và file handle được tạo và giải phóng ở đâu. Một phiên bản mới có thể bắt đầu tạo thread nền hoặc yêu cầu gọi close() tường minh.

Trong Spring, bean sở hữu resource có thể dùng destroy method hoặc cơ chế lifecycle phù hợp. Đảm bảo không đóng client dùng chung sau mỗi request và không giữ resource sau khi ApplicationContext dừng.

## 9. Kiểm tra dependency bắc cầu và môi trường runtime

Một dependency trực tiếp có thể kéo theo nhiều thư viện khác. Nâng cấp một package có thể đổi phiên bản logging, HTTP client, JSON mapper, Netty, JDBC driver hoặc thư viện mã hóa.

Trước khi nâng cấp, hãy kiểm tra:

- Dependency trực tiếp và transitive dependencies.
- Phiên bản bị conflict hoặc bị override.
- JDK tối thiểu và runtime được hỗ trợ.
- Spring Framework hoặc framework tích hợp có tương thích không.
- Phiên bản plugin, compiler và test engine nếu có liên quan.
- License, security advisory và nguồn phát hành.
- Thay đổi module system, reflection hoặc native library nếu ứng dụng sử dụng.

Một thư viện có thể biên dịch độc lập nhưng không tương thích với phiên bản framework hoặc JDK mà ứng dụng đang chạy. Cần kiểm tra toàn bộ dependency graph và runtime của ứng dụng.

Không nên nâng cấp hàng loạt dependency không liên quan trong cùng một thay đổi nếu mục tiêu là xác minh một thư viện cụ thể. Khi nhiều biến cùng thay đổi, khó xác định nguyên nhân nếu test hoặc production behavior thay đổi.

## 10. Phân loại kết quả kiểm thử sau nâng cấp

Khi chạy cùng bộ contract và scenario suite trên phiên bản mới, mỗi khác biệt cần được phân loại:

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| Pass không đổi | Hành vi quan sát được vẫn đúng. | Giữ test và ghi nhận bằng chứng. |
| Khác biệt được mong đợi | Thay đổi có chủ đích và đã được chấp thuận. | Cập nhật hợp đồng, consumer và test cùng nhau. |
| Regression | Hành vi bắt buộc bị phá vỡ. | Sửa adapter, cấu hình hoặc chờ bản vá trước rollout. |
| Behavior chưa xác định | Tài liệu và test chưa nói rõ điều cần xảy ra. | Làm rõ quyết định với owner nghiệp vụ trước khi tiếp tục. |
| Test phụ thuộc implementation | Test thất bại vì cấu trúc nội bộ đổi, dù contract có thể còn đúng. | Chuyển test sang quan sát hành vi; không bỏ qua lỗi trước khi phân tích. |

Không nên tự động cập nhật expected result để làm test xanh. Trước khi chấp nhận khác biệt, hãy xác định nó có ảnh hưởng đến nghiệp vụ, dữ liệu, bảo mật hoặc vận hành không.

### 10.1. So sánh kết quả theo contract

Có thể chạy cùng test suite trên hai implementation:

~~~java
class OldVersionPaymentGatewayTest extends PaymentGatewayContract {
    @Override
    protected PaymentGateway gateway() {
        return oldVersionFixture().gateway();
    }
}

class NewVersionPaymentGatewayTest extends PaymentGatewayContract {
    @Override
    protected PaymentGateway gateway() {
        return newVersionFixture().gateway();
    }
}
~~~

Hai implementation nhận cùng kịch bản. Nếu kết quả khác nhau, nhóm có thể phân tích xem đó là regression hay thay đổi có chủ đích. Fixture có thể dùng fake provider, sandbox hoặc test container tùy khả năng thư viện.

## 11. Các lớp kiểm thử cần phối hợp

Không một loại test nào thay thế được toàn bộ các loại còn lại.

### 11.1. Compile-time và static checks

Xác minh API thay đổi có thể được chuyển đổi, generic/type inference đúng, annotation và cấu hình còn hợp lệ. Static analysis có thể phát hiện deprecated API hoặc pattern sử dụng không còn được khuyến nghị.

### 11.2. Unit test của adapter

Dùng fake client hoặc stub để kiểm tra mapping request, response, exception, default và cấu hình. Các test này nhanh và giúp xác định adapter chuyển đổi đúng.

### 11.3. Consumer contract test

Chạy cùng hợp đồng trên implementation cũ và mới. Đây là lớp kiểm tra quan trọng để bảo vệ cách ứng dụng sử dụng capability.

### 11.4. Integration test với dependency thật

Dùng sandbox, database test instance, mock HTTP server hoặc môi trường tương thích để kiểm tra serialization, protocol, authentication, transaction và resource lifecycle thực tế.

### 11.5. End-to-end scenario

Chạy các luồng nghiệp vụ đại diện qua application boundary. Ví dụ, đặt hàng rồi thanh toán, xử lý từ chối và retry sau timeout. E2E test xác minh các thành phần tích hợp đúng, nhưng nên giới hạn số lượng để tránh suite chậm và khó chẩn đoán.

### 11.6. Performance và resilience test

Đo latency, throughput, memory, thread, connection pool và behavior khi provider chậm hoặc mất kết nối. Một phiên bản mới có thể đúng chức năng nhưng làm tăng tail latency hoặc tiêu thụ resource đáng kể.

## 12. Quy trình nâng cấp có kiểm soát

Một quy trình có thể thực hiện theo các bước sau:

1. **Xác định lý do nâng cấp:** security fix, bug fix, tính năng mới, hỗ trợ runtime hoặc hết thời gian hỗ trợ.
2. **Xác định phạm vi:** thư viện trực tiếp, dependency bắc cầu, framework và JDK bị ảnh hưởng.
3. **Đọc tài liệu phiên bản:** release notes, migration guide, deprecation và breaking changes.
4. **Xác định consumer contract:** liệt kê hành vi ứng dụng cần giữ và các giả định phải làm rõ.
5. **Chụp baseline:** chạy contract/scenario suite trên phiên bản hiện tại và lưu kết quả an toàn.
6. **Nâng cấp cô lập:** thay một dependency hoặc một nhóm có quan hệ bắt buộc, giữ các thay đổi không liên quan ở ngoài phạm vi.
7. **Chuyển đổi adapter:** sửa mapping và cấu hình ở ranh giới thư viện.
8. **Chạy kiểm thử theo tầng:** compile, unit, contract, integration, end-to-end và performance phù hợp.
9. **Phân loại sai khác:** pass, expected change, regression hoặc behavior chưa xác định.
10. **Kiểm tra dữ liệu và vận hành:** schema cũ, cache, pool, metric, log, resource và security.
11. **Triển khai theo giai đoạn:** canary hoặc một nhóm instance/tenant trước nếu kiến trúc cho phép.
12. **Theo dõi và quyết định:** so sánh error rate, latency, timeout, side effect và business metric với baseline.
13. **Giữ đường rollback:** biết phiên bản dependency, cấu hình và dữ liệu nào có thể quay lại an toàn.

Nếu nâng cấp có migration dữ liệu không tương thích ngược, rollback ứng dụng có thể không đủ. Cần kế hoạch forward-fix hoặc migration hai chiều được kiểm chứng trước khi rollout.

## 13. Rollout và rollback cũng là một phần của hợp đồng vận hành

Một bản nâng cấp có thể vượt qua test nhưng vẫn gặp lỗi khi chạy với traffic thật, cấu hình thật hoặc dữ liệu hiếm.

### 13.1. Canary hoặc staged rollout

Triển khai phiên bản mới cho một tỷ lệ nhỏ traffic hoặc một nhóm instance trước. Theo dõi:

- Tỷ lệ exception theo loại.
- Timeout và retry.
- Latency p50, p95 và p99.
- Connection pool, thread và memory.
- Tỷ lệ kết quả nghiệp vụ khác thường.
- Số side effect trùng hoặc thiếu.

Chỉ tăng phạm vi khi các chỉ số phù hợp với tiêu chí đã định trước.

### 13.2. So sánh hành vi thực tế có kiểm soát

Với hệ thống có thể chạy shadow traffic, có thể gửi cùng input đến implementation mới để so sánh kết quả mà không thực hiện side effect thật. Không gửi lệnh thanh toán, email hoặc thao tác ghi hai lần chỉ để so sánh.

Nếu dùng shadow mode, loại bỏ hoặc giả lập side effect và dữ liệu nhạy cảm. Chỉ so sánh những trường được phép và có ngữ nghĩa tương đương.

### 13.3. Rollback

Trước khi rollout, xác định:

- Phiên bản dependency cũ còn được lưu và có thể khôi phục không?
- Cấu hình mới có tương thích với phiên bản cũ không?
- Dữ liệu đã ghi bởi phiên bản mới có đọc được bởi phiên bản cũ không?
- Có event hoặc message schema mới đã phát ra mà consumer cũ không hiểu không?
- Migration có thể đảo ngược an toàn không?

Rollback là một kịch bản sử dụng cần kiểm chứng, không chỉ là một lệnh deploy. Với thay đổi dữ liệu không đảo ngược, có thể cần forward-fix thay vì quay về binary cũ.

## 14. Ví dụ: nâng cấp SDK thanh toán mà không đổi hợp đồng consumer

Giả sử phiên bản SDK cũ ném exception khi payment bị từ chối. Phiên bản mới trả response có trạng thái REJECTED và chỉ ném exception cho lỗi giao tiếp.

Nếu consumer gọi SDK trực tiếp, nhiều service có thể phải sửa catch block. Nếu SDK được đặt sau PaymentGateway, adapter có thể chuyển đổi cả hai dạng sang cùng hợp đồng:

~~~java
PaymentResult charge(ChargeCommand command) {
    try {
        VendorResponse response = client.createPayment(toVendorRequest(command));

        if (response.isAccepted()) {
            return new PaymentResult.Approved(response.reference());
        }
        if (response.isRejected()) {
            return new PaymentResult.Declined(mapReason(response));
        }
        return new PaymentResult.Unknown(response.reference());
    } catch (VendorDeclinedException exception) {
        return new PaymentResult.Declined(mapReason(exception));
    } catch (VendorTimeoutException exception) {
        return new PaymentResult.Unknown(command.idempotencyKey());
    }
}
~~~

Sau nâng cấp, contract test xác minh:

- Một payment được chấp nhận vẫn trả Approved.
- Một payment bị từ chối vẫn trả Declined với nhóm lý do ổn định.
- Timeout vẫn trả Unknown, không bị hiểu thành Declined.
- Retry cùng idempotency key không tạo khoản thu thứ hai.
- Exception message không làm lộ credential hoặc thông tin thanh toán.

Consumer như CheckoutService tiếp tục dùng PaymentGateway. Nó không cần biết phiên bản SDK mới đã đổi exception thành response status.

Nếu nghiệp vụ cần thay đổi để xử lý trạng thái PROCESSING, hãy cập nhật hợp đồng và consumer có chủ đích. Adapter không nên âm thầm chuyển PROCESSING thành Approved chỉ để giữ test cũ màu xanh.

## 15. Ví dụ khác: nâng cấp JSON mapper

Một JSON mapper có thể thay đổi default về:

- Serialize null fields.
- Xử lý unknown properties.
- Enum chưa biết.
- Date/time và timezone.
- Polymorphic type metadata.
- Number precision.

Kịch bản sử dụng nên dựa trên payload thực tế mà ứng dụng phải đọc và ghi:

~~~java
class CustomerProfileContractTest {

    @Test
    void readsPayloadWithoutOptionalNickname() {
        String json = """
            {
              "customerId": "c-10",
              "displayName": "Lan"
            }
            """;

        CustomerProfile profile = mapper().readValue(
            json,
            CustomerProfile.class
        );

        assertThat(profile.nickname()).isNull();
    }

    @Test
    void preservesInstantWhenWritingAndReading() {
        Instant createdAt = Instant.parse("2026-12-11T09:30:00Z");

        String json = mapper().writeValueAsString(
            new AuditRecord(createdAt)
        );

        AuditRecord restored = mapper().readValue(
            json,
            AuditRecord.class
        );

        assertThat(restored.createdAt()).isEqualTo(createdAt);
    }
}
~~~

Ngoài test round-trip, cần fixture của dữ liệu đã lưu từ phiên bản cũ. Round-trip bằng cùng mapper mới chỉ chứng minh mapper mới đọc được output do chính nó tạo; nó không chứng minh dữ liệu cũ vẫn tương thích.

Nếu dữ liệu lưu trữ phải tồn tại lâu, hãy kiểm tra backward compatibility và chính sách migration. Có thể cần đọc được nhiều schema version trong khi chỉ ghi schema mới.

## 16. Tiêu chí chấp nhận nâng cấp

Trước khi nâng cấp, xác định điều kiện pass có thể quan sát:

| Nhóm | Ví dụ tiêu chí |
| --- | --- |
| Chức năng | Tất cả consumer contract scenarios bắt buộc đều pass. |
| Tương thích | Dữ liệu và message cũ vẫn được đọc theo cam kết. |
| Lỗi | Error category và unknown outcome được ánh xạ đúng. |
| Side effect | Không có duplicate charge, message hoặc write ngoài ý muốn. |
| Hiệu năng | p95/p99 và throughput trong ngưỡng đã thống nhất. |
| Resource | Không tăng bất thường thread, connection hoặc memory. |
| Bảo mật | Không lộ secret/PII; cấu hình TLS và authentication vẫn đúng. |
| Vận hành | Metric, log, trace và health check vẫn có đủ tín hiệu. |
| Rollback | Có thể quay lại hoặc có kế hoạch forward-fix đã được kiểm chứng. |

Ngưỡng cụ thể cần lấy từ yêu cầu của hệ thống. Không nên đặt con số tùy ý chỉ để có một tiêu chí hình thức.

## 17. Những sai lầm thường gặp

**Chỉ kiểm tra ứng dụng có biên dịch.** Compile không phát hiện thay đổi semantics, timeout, retry hoặc side effect. Chạy contract và scenario test.

**Đọc release notes nhưng không kiểm tra cách ứng dụng sử dụng thư viện.** Tài liệu mô tả thay đổi chung; ứng dụng có thể dựa vào một hành vi ít được chú ý. Dùng consumer scenarios để kiểm chứng.

**Mock mọi lời gọi SDK và gọi đó là integration test.** Mock chỉ xác minh cách adapter tương tác với mock. Cần test với SDK thật, sandbox hoặc HTTP fixture tương thích cho các giao thức quan trọng.

**Cập nhật expected result để test pass mà không phân tích.** Khác biệt có thể là regression. Phân loại trước khi chấp nhận.

**Kiểm tra quá sâu private implementation.** Test gắn với class nội bộ làm refactor trở nên đắt đỏ. Kiểm tra hành vi tại port hoặc public boundary.

**Nâng cấp nhiều dependency không liên quan cùng lúc.** Khi có lỗi, khó quy nguyên nhân. Cô lập thay đổi và ghi lại dependency graph.

**Bỏ qua dependency bắc cầu.** Thư viện trực tiếp có thể kéo theo thay đổi runtime, HTTP client hoặc serialization. Kiểm tra toàn bộ graph.

**Không kiểm tra dữ liệu đã tồn tại.** Mapper mới có thể đọc được dữ liệu mới nhưng thất bại với record cũ. Dùng fixture lịch sử và migration test.

**Cho phép retry mặc định mà không xem xét idempotency.** Một thao tác có side effect có thể bị thực hiện nhiều lần. Kiểm tra key và retry policy.

**Không có tiêu chí rollback.** Khi production behavior khác dự kiến, nhóm không biết khi nào dừng rollout hoặc dữ liệu có thể quay lại an toàn không.

## 18. Checklist review

- Lý do nâng cấp và phạm vi dependency đã rõ chưa?
- Đã kiểm tra release notes, migration guide và breaking changes chưa?
- Consumer contract đã được mô tả bằng input, output, lỗi, timing và side effect chưa?
- Adapter có che kiểu dữ liệu và exception của thư viện khỏi consumer không?
- Baseline của phiên bản hiện tại đã được ghi nhận chưa?
- Scenario suite có bao gồm happy path, boundary, error, timeout, retry và concurrency không?
- Có test null, missing, timezone, precision và dữ liệu lịch sử khi phù hợp không?
- Contract test có thể chạy trên cả implementation cũ và mới không?
- Integration test có xác minh protocol và resource lifecycle thực tế không?
- Dependency bắc cầu, JDK và framework có tương thích không?
- Các khác biệt được phân loại là expected change, regression hay behavior chưa rõ chưa?
- Có tiêu chí hiệu năng, bảo mật và vận hành có thể đo không?
- Rollout có canary hoặc bước triển khai giới hạn khi cần không?
- Rollback hoặc forward-fix có được kiểm chứng với dữ liệu và schema mới không?

Nâng cấp thư viện an toàn đòi hỏi kiểm chứng những gì consumer thực sự dựa vào. Hãy đặt dependency sau một hợp đồng có ý nghĩa, ghi lại baseline bằng kịch bản sử dụng, chạy cùng contract suite trên phiên bản mới và phân tích mọi khác biệt trước khi chấp nhận. Kiểm tra cả API, hành vi, dữ liệu, runtime và vận hành; sau đó rollout có tiêu chí quan sát và đường phục hồi rõ ràng. Cách làm này giữ thay đổi của thư viện ở ranh giới của nó và giảm tác động dây chuyền lên các thành phần còn lại.
