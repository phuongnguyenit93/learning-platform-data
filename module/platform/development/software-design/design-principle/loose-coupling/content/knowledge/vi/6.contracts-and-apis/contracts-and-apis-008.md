# Thiết kế lỗi có ý nghĩa và giới hạn xử lý phía bên gọi

Lỗi là một phần của hợp đồng cộng tác giữa các thành phần. Khi một thao tác thất bại, bên gọi cần biết điều gì đã xảy ra, liệu có thể thử lại hay không, có thể làm gì tiếp theo và trách nhiệm xử lý thuộc về thành phần nào. Nếu một API chỉ trả về thông báo chung như “đã xảy ra lỗi”, hoặc để lộ nguyên xi ngoại lệ của thư viện bên dưới, consumer khó xử lý đúng và dễ bị gắn chặt vào chi tiết triển khai.

Thiết kế lỗi có ý nghĩa giúp một thành phần thông báo thất bại bằng ngôn ngữ ổn định, phù hợp với hợp đồng mà nó sở hữu. Giới hạn xử lý phía bên gọi có nghĩa là mỗi lớp chỉ xử lý lỗi mà nó có đủ ngữ cảnh và quyền quyết định. Lớp thấp có thể chuyển lỗi kỹ thuật thành lỗi của hợp đồng; dịch vụ nghiệp vụ quyết định hành vi nghiệp vụ; API biên chuyển lỗi thành phản hồi phù hợp; giao diện người dùng trình bày thông tin an toàn và hữu ích.

Mục tiêu là giữ cho lỗi có thể hiểu, có thể quan sát và có thể xử lý, đồng thời không để các chi tiết nội bộ lan qua ranh giới mô-đun.

## 1. Vì sao lỗi thuộc về hợp đồng?

Một hợp đồng thường mô tả đầu vào, đầu ra và hành vi của thao tác khi thành công. Nhưng trong hệ thống thực, thao tác có thể thất bại vì dữ liệu không hợp lệ, trạng thái không cho phép, quyền truy cập bị từ chối, tài nguyên không sẵn sàng hoặc một phụ thuộc bên ngoài gặp sự cố. Nếu không mô tả các trường hợp đó, consumer phải suy đoán từ thông báo, mã lỗi riêng của nhà cung cấp hoặc ngoại lệ bất ngờ.

Ví dụ, một thao tác thu tiền có thể trả về:

- Thành công: yêu cầu đã được chấp thuận theo ý nghĩa được hợp đồng định nghĩa.
- Đang xử lý: kết quả cuối cùng chưa có; consumer cần theo dõi hoặc chờ sự kiện.
- Bị từ chối: giao dịch không được chấp thuận và không nên tự động gửi lại như lỗi mạng.
- Không hợp lệ: số tiền hoặc định danh yêu cầu không đáp ứng điều kiện đầu vào.
- Tạm thời không khả dụng: phụ thuộc chưa thể phục vụ; có thể thử lại theo chính sách.

Các trường hợp này dẫn đến hành động khác nhau. Nếu tất cả đều được biểu diễn bằng một chuỗi lỗi duy nhất, consumer không thể phân biệt việc cần sửa dữ liệu, yêu cầu xác thực, chờ kết quả hay thử lại sau.

Một hợp đồng lỗi rõ ràng thường xác định:

1. **Loại lỗi:** tên hoặc mã ổn định để consumer phân loại.
2. **Ý nghĩa:** điều kiện nào gây ra lỗi và trạng thái nghiệp vụ sau lỗi là gì.
3. **Khả năng phục hồi:** lỗi có thể thử lại, cần thay đổi đầu vào, cần xác thực lại hay cần can thiệp thủ công.
4. **Phạm vi trách nhiệm:** thành phần nào được phép quyết định cách xử lý.
5. **Thông tin chẩn đoán:** mã tương quan hoặc định danh hỗ trợ điều tra mà không tiết lộ dữ liệu nhạy cảm.

Không phải mọi lỗi nội bộ đều cần trở thành một loại lỗi công khai. Hợp đồng nên công bố những khác biệt mà consumer cần để hành động, không công khai toàn bộ cây ngoại lệ của hệ thống.

## 2. Phân loại lỗi theo ý nghĩa

Một cách thực tế để thiết kế lỗi là phân biệt lỗi theo nguyên nhân và hành động cần thiết. Các nhóm dưới đây là gợi ý; một hệ thống có thể dùng tên và mã riêng miễn là ngữ nghĩa nhất quán.

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
| --- | --- | --- |
| Lỗi xác thực đầu vào | Thiếu trường bắt buộc, định dạng sai, số tiền âm | Trả lỗi cho bên gửi để sửa dữ liệu |
| Lỗi quy tắc nghiệp vụ | Đơn hàng đã hủy, hạn mức bị vượt | Giải thích điều kiện không được đáp ứng; không thử lại vô điều kiện |
| Lỗi xác thực danh tính hoặc quyền | Token hết hạn, người dùng không có quyền | Đăng nhập lại hoặc yêu cầu quyền phù hợp; không lặp vô hạn |
| Lỗi xung đột trạng thái | Phiên bản dữ liệu cũ, tài nguyên đã được cập nhật | Đọc trạng thái mới hoặc yêu cầu giải quyết xung đột |
| Lỗi tạm thời của phụ thuộc | Timeout, giới hạn tải tạm thời, dịch vụ không sẵn sàng | Thử lại có giới hạn nếu thao tác an toàn |
| Lỗi cấu hình hoặc triển khai | Thiếu cấu hình, chứng thư không hợp lệ | Báo vận hành hoặc sửa cấu hình; không yêu cầu người dùng gửi lại |
| Lỗi không mong đợi | Vi phạm bất biến do bug, lỗi lập trình | Ghi nhận đầy đủ cho chẩn đoán, trả phản hồi an toàn |

Điểm quan trọng là không suy ra khả năng thử lại chỉ từ tên lỗi hoặc mã HTTP. Ví dụ, HTTP 503 thường chỉ ra dịch vụ tạm thời không sẵn sàng, nhưng một yêu cầu thanh toán có thể đã được xử lý trước khi kết nối bị ngắt. Gửi lại ngay có thể tạo giao dịch trùng nếu không có idempotency. Ngược lại, HTTP 409 có thể đại diện cho xung đột cần đọc lại trạng thái thay vì thử lại cùng yêu cầu.

Do đó, hợp đồng cần diễn tả cả loại lỗi và ngữ cảnh thao tác. Mã lỗi là tín hiệu cho consumer; chính sách thử lại phải tính đến tính chất của thao tác, trạng thái có thể đã thay đổi và bảo đảm chống thực hiện trùng.

## 3. Tạo mô hình lỗi ổn định ở ranh giới

Không nên để consumer phụ thuộc trực tiếp vào ngoại lệ của SDK, driver cơ sở dữ liệu hoặc framework. Những ngoại lệ đó phản ánh cách implementation hoạt động, có thể thay đổi theo phiên bản thư viện và thường chứa thông tin không phù hợp để công khai.

Ví dụ, adapter thanh toán có thể nhận một timeout từ SDK. Hợp đồng của mô-đun không cần trả về nguyên đối tượng ngoại lệ của SDK. Adapter có thể ánh xạ nó thành lỗi thuộc hợp đồng như PaymentTemporarilyUnavailable, kèm mã tương quan để truy vết.

~~~java
public enum PaymentErrorCode {
    INVALID_REQUEST,
    PAYMENT_DECLINED,
    PAYMENT_PENDING,
    PROVIDER_UNAVAILABLE,
    PROVIDER_CONFIGURATION_ERROR
}

public record PaymentFailure(
        PaymentErrorCode code,
        boolean retryable,
        String correlationId
) {}
~~~

Đây là một mô hình minh họa. Trong hệ thống thật, trường retryable chỉ nên được cung cấp nếu provider có thể xác định đáng tin cậy khả năng phục hồi theo hợp đồng. Nếu khả năng thử lại phụ thuộc vào idempotency, trạng thái giao dịch hoặc thời điểm timeout, nên diễn tả rõ điều kiện đó thay vì trả về một boolean quá đơn giản.

Một adapter có thể ánh xạ lỗi:

~~~java
public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    @Override
    public PaymentOutcome collect(OrderId orderId, Money amount) {
        try {
            ProviderResponse response = client.collect(
                    orderId.value(),
                    amount.toMinorUnits()
            );
            return PaymentOutcomeMapper.from(response);
        } catch (ProviderTimeoutException ex) {
            throw new PaymentTemporarilyUnavailableException(
                    createCorrelationId(),
                    ex
            );
        } catch (ProviderDeclinedException ex) {
            throw new PaymentDeclinedException(
                    safeProviderReason(ex),
                    ex
            );
        }
    }
}
~~~

Trong ví dụ, ngoại lệ riêng của provider được chuyển thành ngoại lệ thuộc hợp đồng thanh toán. Nguyên nhân gốc có thể được giữ lại cho log nội bộ, nhưng không nên đưa message, stack trace hoặc dữ liệu nhạy cảm của ngoại lệ gốc vào phản hồi gửi cho consumer.

Ánh xạ phải giữ đúng ý nghĩa. Không nên biến mọi lỗi thành “provider unavailable” chỉ để đơn giản hóa API, vì điều đó khiến consumer thử lại một giao dịch đã bị từ chối hoặc che khuất lỗi cấu hình cần được sửa.

## 4. Chọn cách biểu diễn lỗi: exception hay kết quả tường minh?

Không có một cách biểu diễn duy nhất phù hợp cho mọi loại lỗi. Hãy chọn dựa trên ngôn ngữ, quy ước của codebase và việc thất bại có phải một kết quả dự kiến của thao tác hay không.

### Dùng exception cho tình huống không thể hoàn thành thao tác theo luồng thông thường

Exception thường phù hợp với lỗi không thể xử lý ngay tại điểm gọi hoặc cần truyền lên ranh giới có đủ ngữ cảnh. Ví dụ: không kết nối được database, cấu hình thiếu, hoặc một thao tác không thể tiếp tục vì lỗi hạ tầng.

Ưu điểm là không phải truyền một nhánh lỗi qua mọi phương thức trung gian. Tuy nhiên, exception cần có loại rõ ràng, không dùng một lớp chung cho mọi thất bại và không nên bị bắt rồi bỏ qua.

### Dùng Result hoặc kiểu dữ liệu phân biệt cho kết quả dự kiến

Với các kết quả nghiệp vụ bình thường như được chấp thuận, bị từ chối hoặc đang chờ, một kiểu dữ liệu tường minh có thể giúp consumer xử lý đầy đủ mọi nhánh:

~~~java
public sealed interface PaymentOutcome {
    record Approved(PaymentTransactionId transactionId)
            implements PaymentOutcome {}

    record Pending(PaymentRequestId requestId)
            implements PaymentOutcome {}

    record Declined(DeclineReason reason)
            implements PaymentOutcome {}
}

public interface PaymentPort {
    PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    );
}
~~~

Consumer có thể xử lý các trạng thái:

~~~java
PaymentOutcome outcome =
        paymentPort.collect(order.id(), order.total(), requestId);

switch (outcome) {
    case PaymentOutcome.Approved approved ->
            order.markPaid(approved.transactionId());
    case PaymentOutcome.Pending pending ->
            order.markPaymentPending(pending.requestId());
    case PaymentOutcome.Declined declined ->
            order.recordPaymentDecline(declined.reason());
}
~~~

Ví dụ dùng sealed interface của Java hiện đại; cú pháp cụ thể phụ thuộc phiên bản Java và cách khai báo kiểu trong dự án. Ý tưởng là các kết quả nghiệp vụ được mô hình hóa rõ để consumer không nhầm lẫn từ chối hợp lệ với sự cố kỹ thuật.

Một quy tắc hữu ích:

- Dùng kiểu kết quả tường minh cho những trạng thái dự kiến mà luồng nghiệp vụ cần phân nhánh.
- Dùng exception cho lỗi bất thường hoặc không thể tiếp tục theo hợp đồng thông thường.
- Tránh biểu diễn cùng một loại thất bại vừa bằng giá trị đặc biệt như null, vừa bằng exception, vừa bằng mã lỗi chuỗi.

Nếu ngôn ngữ hoặc codebase dùng Result/Either cho cả lỗi kỹ thuật, vẫn có thể áp dụng nhất quán. Điều cần giữ là consumer phân biệt được các trường hợp và compiler hoặc kiểm thử giúp phát hiện nhánh chưa xử lý.

## 5. Giới hạn xử lý theo từng ranh giới

Một lỗi có thể đi qua nhiều lớp. Mỗi lớp có trách nhiệm riêng; xử lý quá sớm có thể làm mất ngữ cảnh, còn xử lý quá muộn có thể khiến consumer phải biết chi tiết nội bộ.

~~~mermaid
flowchart TB
    A[Provider SDK hoặc Database Driver]
    B[Adapter / Infrastructure Boundary]
    C[Application hoặc Domain Service]
    D[API Boundary]
    E[Client hoặc UI]
    A -->|Ngoại lệ kỹ thuật| B
    B -->|Lỗi theo hợp đồng| C
    C -->|Quyết định nghiệp vụ| D
    D -->|Mã lỗi và phản hồi an toàn| E
~~~

### Tầng hạ tầng hoặc adapter

Tầng này biết SDK, driver và giao thức cụ thể. Nó có thể:

- Bắt các ngoại lệ đã biết từ thư viện mà nó tích hợp.
- Chuyển chúng thành lỗi thuộc hợp đồng của mô-đun.
- Bổ sung mã tương quan hoặc thông tin chẩn đoán nội bộ.
- Giữ nguyên nguyên nhân gốc để log hoặc điều tra.

Tầng này thường không nên quyết định hiển thị thông báo nào cho người dùng cuối, hoàn tiền đơn hàng hay yêu cầu người dùng đăng nhập lại. Nó không sở hữu đủ ngữ cảnh cho các quyết định đó.

### Tầng ứng dụng hoặc nghiệp vụ

Tầng này biết ca sử dụng, trạng thái hiện tại và chính sách miền. Nó có thể:

- Chọn nhánh nghiệp vụ cho kết quả pending, declined hoặc conflict.
- Thực hiện thao tác bù trừ nếu quy trình yêu cầu.
- Quyết định có thể thử lại hay cần chờ sự kiện.
- Chuyển lỗi lên tầng giao tiếp nếu không có hành động nghiệp vụ nào phù hợp.

Tầng này không nên phụ thuộc vào tên exception của một SDK cụ thể. Nó cần làm việc với loại lỗi và ngữ nghĩa mà adapter công bố.

### Tầng API hoặc giao tiếp

Tầng biên chuyển kết quả nội bộ thành giao thức mà consumer bên ngoài hiểu. Với HTTP, nó có thể ánh xạ loại lỗi sang status code, error code ổn định, nội dung phản hồi và correlation ID. Tầng này cần tránh gửi stack trace, câu lệnh SQL, đường dẫn nội bộ, token hoặc dữ liệu cá nhân không cần thiết.

### Consumer hoặc giao diện người dùng

Consumer quyết định hành động nằm trong quyền của nó: sửa dữ liệu, yêu cầu xác thực lại, thông báo trạng thái, chờ kết quả hoặc hiển thị mã hỗ trợ. Nó không nên tự suy luận từ chuỗi message nội bộ hoặc thử lại vô hạn chỉ vì nhận một lỗi.

## 6. Xử lý lỗi HTTP và API công khai

Đối với API HTTP, status code là một phần của hợp đồng nhưng thường chưa đủ. Consumer cần một error code ổn định để phân biệt các trường hợp trong cùng một status code.

Ví dụ, phản hồi lỗi có thể có cấu trúc:

~~~json
{
  "type": "https://api.example.com/problems/payment-declined",
  "title": "Payment was declined",
  "status": 422,
  "code": "PAYMENT_DECLINED",
  "correlationId": "req-7f31",
  "detail": "The payment provider did not approve this transaction."
}
~~~

Đây là ví dụ minh họa theo cấu trúc problem details. Hợp đồng thực tế cần quy định trường nào bắt buộc, ngôn ngữ của title/detail, mã code ổn định và cách xử lý phiên bản. Không nên dùng detail làm khóa logic vì nội dung có thể được biên tập hoặc dịch.

Một số ánh xạ thường gặp:

| Tình huống | HTTP thường dùng | Lưu ý cho consumer |
| --- | --- | --- |
| Request không hợp lệ | 400 | Sửa cấu trúc hoặc dữ liệu gửi lên |
| Chưa xác thực | 401 | Cung cấp hoặc làm mới thông tin xác thực |
| Không đủ quyền | 403 | Không lặp lại cùng yêu cầu nếu quyền chưa đổi |
| Không tìm thấy tài nguyên | 404 | Kiểm tra định danh hoặc trạng thái tài nguyên |
| Xung đột trạng thái | 409 | Đọc lại trạng thái hoặc giải quyết xung đột |
| Quy tắc nghiệp vụ không cho phép | 422 trong một số API | Xem error code và quy tắc cụ thể |
| Giới hạn tốc độ | 429 | Tuân thủ Retry-After nếu được cung cấp |
| Lỗi máy chủ hoặc phụ thuộc tạm thời | 500, 502, 503, 504 tùy trường hợp | Chỉ thử lại nếu thao tác an toàn và chính sách cho phép |

Không có một ánh xạ duy nhất đúng cho mọi API. Điều quan trọng là cùng một API phải dùng nhất quán và tài liệu hóa cách consumer diễn giải. Ví dụ, 401 và 403 có ý nghĩa khác nhau; 409 không tự động đồng nghĩa có thể gửi lại cùng request; 500 không bảo đảm thao tác chưa được thực hiện.

## 7. Giới hạn retry và tránh xử lý trùng

Thử lại (retry) có thể giúp vượt qua lỗi tạm thời, nhưng nếu mọi tầng đều tự retry, số lần gọi có thể nhân lên nhanh chóng. Ví dụ, API gateway thử ba lần, application service thử ba lần và HTTP client thử ba lần có thể tạo tối đa nhiều lần gọi đến phụ thuộc. Điều này làm tăng tải đúng lúc hệ thống đang gặp sự cố.

Một chính sách retry cần xác định:

- **Loại lỗi được thử lại:** timeout hoặc giới hạn tải có thể được thử lại; lỗi đầu vào hoặc từ chối nghiệp vụ thường không.
- **Số lần tối đa:** giới hạn rõ để tránh lặp vô hạn.
- **Khoảng chờ:** dùng exponential backoff và jitter để giảm việc nhiều client thử lại đồng thời.
- **Deadline:** tổng thời gian thử lại phải nằm trong thời hạn mà consumer có thể chờ.
- **Idempotency:** thao tác có thể được gửi lại mà không tạo tác động trùng hay không?
- **Nơi sở hữu retry:** chọn một tầng phù hợp với ngữ cảnh và tránh nhiều tầng retry chồng lặp.

Ví dụ, khi thu tiền, client gửi một request ID ổn định cho cùng một ý định thanh toán. Provider hoặc adapter cần dùng khóa idempotency theo hợp đồng để nhận diện lần gửi lại là cùng một thao tác. Nếu kết nối bị ngắt sau khi provider đã thu tiền nhưng trước khi trả kết quả, consumer có thể truy vấn trạng thái hoặc gửi lại với cùng khóa theo chính sách đã định nghĩa.

Không nên tạo request ID mới mỗi lần retry một ý định cũ. Làm vậy có thể khiến provider xem đó là giao dịch mới. Với thao tác không idempotent và không có cơ chế tra cứu kết quả, consumer có thể cần dừng và yêu cầu đối soát thay vì thử lại mù quáng.

### Ví dụ retry có giới hạn

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return paymentPort.collect(orderId, amount, requestId);
    } catch (PaymentTemporarilyUnavailableException ex) {
        if (attempt == maxAttempts || !deadline.hasTimeRemaining()) {
            throw ex;
        }
        sleep(backoffWithJitter(attempt));
    }
}
throw new IllegalStateException("Unreachable");
~~~

Đây là pseudocode minh họa chính sách. Trong ứng dụng thật, cần dùng cơ chế chờ không chặn phù hợp với runtime, xử lý cancellation và giữ nguyên request ID qua mọi lần thử. Chỉ retry lỗi được hợp đồng xác định là an toàn để retry.

## 8. Không nuốt lỗi và không bắt quá rộng

Một lỗi bị bắt rồi bỏ qua làm cho bên gọi tin rằng thao tác có thể đã thành công. Ví dụ, nếu hệ thống không lưu được đơn hàng nhưng chỉ ghi log rồi trả về Receipt thành công, trạng thái đơn hàng và thanh toán có thể mất đồng bộ.

~~~java
try {
    orderRepository.save(order);
} catch (Exception ex) {
    logger.warn("Could not save order");
}
return Receipt.created(order.id());
~~~

Đoạn mã trên có vấn đề: mọi exception đều bị bỏ qua và phương thức vẫn báo thành công. Bên gọi không thể biết thao tác lưu đã thất bại.

Một cách xử lý tốt hơn là để lỗi đi lên ranh giới có thể quyết định:

~~~java
try {
    orderRepository.save(order);
} catch (OrderStorageException ex) {
    throw new OrderPersistenceUnavailableException(
            correlationId,
            ex
    );
}
return Receipt.created(order.id());
~~~

Nếu tầng hiện tại không thể khôi phục, nó nên chuyển tiếp lỗi có ý nghĩa thay vì giả vờ thành công. Chỉ bắt loại lỗi mà tầng đó hiểu và có thể xử lý. Bắt Exception hoặc Throwable quá rộng thường che mất lỗi lập trình, lỗi nghiêm trọng của runtime hoặc các tình huống không nên được phục hồi tại chỗ.

Một số nguyên tắc:

- Không dùng null, chuỗi rỗng hoặc giá trị mặc định để che giấu thất bại.
- Không log rồi tiếp tục nếu trạng thái nghiệp vụ chưa được bảo đảm.
- Không bắt một lỗi chỉ để ném lại cùng lỗi mà không bổ sung ngữ cảnh hoặc thay đổi trách nhiệm.
- Khi chuyển đổi lỗi, giữ nguyên nguyên nhân gốc cho chẩn đoán nội bộ.
- Không trả thông tin nội bộ hoặc dữ liệu nhạy cảm trong message gửi cho consumer.
- Dùng log có cấu trúc và correlation ID để nối các sự kiện qua nhiều dịch vụ.

## 9. Xử lý lỗi một phần và thao tác nhiều bước

Một quy trình phân tán có thể hoàn thành một số bước rồi thất bại ở bước tiếp theo. Ví dụ, hệ thống đã giữ chỗ hàng nhưng thanh toán thất bại; hoặc thanh toán đã thành công nhưng việc phát hành hóa đơn tạm thời không khả dụng.

Trong tình huống này, một lỗi tổng quát không đủ để mô tả trạng thái. Hợp đồng cần cho biết bước nào đã hoàn tất, bước nào đang chờ và liệu có hành động bù trừ hay tiếp tục được thực hiện.

Các kỹ thuật có thể dùng:

- **Transaction:** dùng khi các thao tác nằm trong cùng ranh giới tài nguyên hỗ trợ transaction.
- **Compensation:** thực hiện hành động bù trừ cho bước đã hoàn thành nếu bước sau thất bại và nghiệp vụ cho phép.
- **Saga hoặc workflow:** quản lý trạng thái của quy trình nhiều bước qua thời gian, gồm cả retry và compensation.
- **Outbox/inbox hoặc xử lý idempotent:** giúp quản lý việc ghi dữ liệu và phát/nhận sự kiện trong hệ thống bất đồng bộ.

Không nên giả định một transaction cơ sở dữ liệu có thể bao trùm API của nhà cung cấp bên ngoài. Với thanh toán, nếu đã thu tiền nhưng không thể xác nhận đơn hàng, quy trình có thể cần trạng thái chờ đối soát hoặc thao tác hoàn tiền. Đây là quyết định nghiệp vụ, không thể giải quyết chỉ bằng việc bắt exception ở controller.

## 10. Quan sát và bảo mật khi công bố lỗi

Lỗi cần đủ thông tin để vận hành và hỗ trợ người dùng, nhưng không được tiết lộ dữ liệu nhạy cảm. Có thể tách thông tin thành hai lớp:

| Thông tin nội bộ cho log/trace | Thông tin công khai cho consumer |
| --- | --- |
| Stack trace và nguyên nhân gốc | Error code ổn định |
| Tên dịch vụ, host và dependency cụ thể | Mô tả an toàn, không lộ hạ tầng |
| Request ID, trace ID, span ID | Correlation ID hoặc support reference |
| Thông tin chẩn đoán đã kiểm soát | Hướng xử lý phù hợp với consumer |
| Chi tiết retry và timeout | Trạng thái retry hoặc thời điểm thử lại nếu hợp đồng cho phép |

Tránh ghi token, mật khẩu, số thẻ, dữ liệu cá nhân đầy đủ hoặc payload nhạy cảm vào log. Nếu cần chẩn đoán, hãy che hoặc băm định danh phù hợp, giới hạn quyền truy cập log và thiết lập thời gian lưu giữ. Thông báo cho người dùng nên đủ rõ để họ biết hành động tiếp theo nhưng không đưa ra chi tiết có thể hỗ trợ tấn công hoặc làm lộ dữ liệu của người khác.

Một correlation ID giúp người hỗ trợ tìm log của một yêu cầu. Nó không nên được dùng như bằng chứng xác thực hay thay thế định danh giao dịch. Tránh trả stack trace hoặc message nguyên bản của exception qua API công khai.

## 11. Ví dụ xuyên suốt: API đặt hàng gọi dịch vụ thanh toán

Giả sử người dùng gửi yêu cầu đặt hàng. Orders xác thực dữ liệu, giữ chỗ hàng và gọi PaymentPort. Có thể thiết kế hợp đồng lỗi và giới hạn trách nhiệm như sau:

1. **Payment adapter:** nhận timeout hoặc lỗi từ provider, ánh xạ sang lỗi hợp đồng như PAYMENT_PROVIDER_UNAVAILABLE hoặc PAYMENT_RESULT_UNKNOWN. Giữ nguyên nguyên nhân gốc trong log nội bộ.
2. **Order application service:** biết đơn hàng đã giữ chỗ hay chưa và quyết định đánh dấu thanh toán đang chờ, giải phóng hàng hoặc bắt đầu quy trình đối soát theo chính sách.
3. **API controller:** ánh xạ lỗi miền sang status code và error code công khai; không tự quyết định quy tắc giữ chỗ hoặc hoàn tiền.
4. **Client:** dựa vào error code và trạng thái để hiển thị thông báo, yêu cầu sửa dữ liệu, xác thực lại hoặc truy vấn trạng thái. Client không tự gửi lại một yêu cầu thanh toán với khóa mới.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as Orders API
    participant O as Order Service
    participant P as Payment Adapter
    participant V as Provider
    U->>API: POST /orders
    API->>O: createOrder(command)
    O->>P: collect(orderId, amount, requestId)
    P->>V: provider request
    V--xP: timeout / unknown result
    P-->>O: PaymentResultUnknown
    O->>O: mark payment pending / schedule reconciliation
    O-->>API: OrderPaymentPending
    API-->>U: 202 Accepted + order reference
    U->>API: GET /orders/{id}
    API-->>U: current payment status
~~~

Sơ đồ minh họa một chính sách có thể áp dụng khi kết quả thanh toán chưa xác định. Trong hệ thống thực, status code và trạng thái đơn hàng cần phản ánh đúng hợp đồng. Nếu hệ thống không thể bảo đảm rằng yêu cầu đã được tiếp nhận để xử lý bất đồng bộ, không nên trả 202 Accepted chỉ vì gặp timeout.

Ví dụ này cho thấy ranh giới xử lý lỗi được phân chia theo quyền quyết định. Adapter hiểu lỗi provider; Order Service hiểu quy trình đơn hàng; API hiểu giao thức HTTP; client hiểu trải nghiệm người dùng.

## 12. Checklist thiết kế hợp đồng lỗi

Trước khi công bố một API hoặc interface, hãy kiểm tra:

- Các trường hợp thất bại quan trọng đã được phân loại theo ý nghĩa chưa?
- Consumer có thể phân biệt lỗi đầu vào, lỗi nghiệp vụ, lỗi quyền, xung đột và lỗi tạm thời không?
- Mã lỗi có ổn định và không phụ thuộc vào câu chữ thông báo không?
- Hợp đồng có nói rõ trạng thái sau lỗi và điều kiện thử lại không?
- Thao tác có an toàn khi gửi lại không; có cần idempotency key không?
- Ngoại lệ của SDK hoặc driver có bị lộ ra ngoài ranh giới không?
- Mỗi tầng chỉ xử lý lỗi mà nó có ngữ cảnh và quyền quyết định không?
- Có lỗi nào bị nuốt, chuyển thành thành công giả hoặc bị bắt quá rộng không?
- Log có correlation ID và giữ nguyên nguyên nhân gốc mà không ghi dữ liệu nhạy cảm không?
- Consumer có thể kiểm thử các nhánh lỗi bằng contract test hoặc test tích hợp không?

Không cần công bố hàng chục mã lỗi nếu consumer chỉ cần một vài quyết định khác nhau. Hãy chọn mức chi tiết đủ để consumer hành động đúng, giữ các chi tiết chẩn đoán sâu ở nội bộ và duy trì ngữ nghĩa nhất quán qua các implementation.

## 13. Kết luận

Thiết kế lỗi có ý nghĩa là thiết kế một phần của hợp đồng: consumer biết loại thất bại, trạng thái liên quan và hành động hợp lệ tiếp theo. Lỗi nên được phân loại theo ngữ nghĩa, ánh xạ qua ranh giới để che giấu ngoại lệ của implementation, và công bố bằng mã ổn định cùng thông tin an toàn.

Giới hạn xử lý phía bên gọi giúp mỗi tầng làm đúng phần việc của mình: adapter hiểu lỗi kỹ thuật, dịch vụ nghiệp vụ quyết định quy tắc và trạng thái, API chuyển đổi sang giao thức công khai, còn consumer thực hiện hành động trong phạm vi của nó. Khi retry, compensation, idempotency và quan sát được quy định rõ, hệ thống có thể phục hồi tốt hơn mà không làm các thành phần phụ thuộc vào chi tiết nội bộ của nhau.
