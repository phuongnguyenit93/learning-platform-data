# Cách ly mô hình bên ngoài bằng lớp chuyển đổi ngữ nghĩa

Trong hệ thống phân tán, mỗi dịch vụ hoặc hệ thống đối tác thường có mô hình dữ liệu, thuật ngữ và quy tắc riêng. Một nền tảng bán hàng có thể gọi trạng thái thanh toán là `CAPTURED`, nhà cung cấp thanh toán dùng `SETTLED`, còn hệ thống kế toán ghi nhận `POSTED`. Các tên gọi này có vẻ tương tự nhưng có thể mô tả những thời điểm và cam kết nghiệp vụ khác nhau.

Nếu mô hình của hệ thống bên ngoài được đưa trực tiếp vào phần lõi, các quy tắc nghiệp vụ sẽ phụ thuộc vào cách đối tác tổ chức dữ liệu và quy trình. Khi đối tác đổi schema, tên trường, mã trạng thái hoặc cách diễn giải, thay đổi có thể lan qua nhiều module. Hệ thống cũng có nguy cơ vô tình áp dụng thuật ngữ bên ngoài cho nghiệp vụ nội bộ dù ý nghĩa không hoàn toàn tương đương.

**Lớp chuyển đổi ngữ nghĩa** (*Anti-Corruption Layer – ACL*) tạo một ranh giới để chuyển đổi mô hình, thuật ngữ và quy tắc của hệ thống bên ngoài sang ngôn ngữ của ứng dụng. ACL bảo vệ mô hình nội bộ khỏi bị chi phối bởi mô hình của đối tác, đồng thời chuyển yêu cầu từ ứng dụng sang định dạng mà đối tác hiểu.

ACL đặc biệt hữu ích khi tích hợp các hệ thống có vòng đời, mô hình dữ liệu hoặc cách diễn đạt nghiệp vụ khác nhau. Mục tiêu là giữ hợp đồng cộng tác rõ ràng, cô lập thay đổi tại biên và giảm tác động dây chuyền trong hệ thống phân tán.

## 1. Vì sao mô hình bên ngoài có thể làm hỏng ranh giới?

Giả sử ứng dụng quản lý đơn hàng tích hợp với nhà cung cấp thanh toán. SDK của đối tác trả về:

~~~json
{
  "transaction_ref": "tx-9382",
  "state": "SETTLED",
  "gross_amount": 4900,
  "currency_code": "USD",
  "settled_at": "2026-12-11T10:15:00Z"
}
~~~

Nếu use case nội bộ dùng trực tiếp DTO này:

~~~java
if (response.state().equals("SETTLED")) {
    order.markPaid(response.transaction_ref());
}
~~~

thì logic đơn hàng đã phụ thuộc vào tên trường, mã trạng thái, đơn vị tiền, cách biểu diễn thời gian và SDK của đối tác. Nếu đối tác đổi `state` thành `status`, đổi `SETTLED` thành `CAPTURED` hoặc trả số tiền theo đơn vị khác, phần nghiệp vụ có thể phải sửa.

Vấn đề lớn hơn là ứng dụng có thể hiểu `SETTLED` là "đã thanh toán hoàn tất", trong khi đối tác dùng nó để biểu thị "đã đối soát với mạng thanh toán". Hai khái niệm có liên quan nhưng không nhất thiết đồng nghĩa.

Ranh giới tích hợp cần chuyển đổi cả **cấu trúc dữ liệu** lẫn **ý nghĩa nghiệp vụ**. Chỉ đổi tên trường mà không kiểm tra semantics vẫn có thể đưa sai khái niệm vào phần lõi.

## 2. ACL đứng ở đâu trong kiến trúc?

ACL thường nằm giữa mô hình nội bộ và một hệ thống bên ngoài. Nó có thể được triển khai bằng adapter, translator, mapper, facade hoặc một nhóm thành phần phối hợp.

~~~mermaid
flowchart LR
    CORE[Application / Domain Model]
    PORT[Application-owned Port]
    ACL[Anti-Corruption Layer]
    SDK[External API / SDK]
    EXT[External System]

    CORE --> PORT
    PORT --> ACL
    ACL --> SDK
    SDK --> EXT
    EXT --> SDK
    SDK --> ACL
    ACL --> PORT
    PORT --> CORE
~~~

Phần lõi định nghĩa nhu cầu thông qua port của ứng dụng. ACL triển khai port và chuyển đổi giữa mô hình nội bộ với mô hình bên ngoài. SDK, giao thức và schema của đối tác được giữ phía ngoài ranh giới.

| Thành phần | Trách nhiệm |
|---|---|
| Domain model | Mô tả khái niệm và quy tắc thuộc miền của ứng dụng |
| Application port | Định nghĩa khả năng ứng dụng cần từ hệ thống ngoài |
| ACL / adapter | Chuyển đổi thuật ngữ, dữ liệu, trạng thái và lỗi qua ranh giới |
| External client | Giao tiếp theo giao thức hoặc SDK của đối tác |
| External system | Hệ thống sở hữu mô hình và quy tắc riêng |

ACL không nhất thiết là một service độc lập hoặc một máy chủ trung gian. Trong nhiều ứng dụng, nó chỉ là một adapter trong cùng tiến trình. Khi tích hợp phức tạp, ACL có thể gồm nhiều mapper, policy, translator và client. Điều quan trọng là có ranh giới rõ về nơi mô hình bên ngoài được phép xuất hiện.

## 3. Bắt đầu từ ngôn ngữ của miền nội bộ

Trước khi viết mapper, hãy xác định ứng dụng thực sự cần hiểu điều gì. Ví dụ, miền đơn hàng có thể phân biệt:

- `PaymentAuthorized`: nhà cung cấp đã cho phép giao dịch.
- `PaymentCaptured`: số tiền đã được ghi nhận theo hợp đồng thanh toán.
- `PaymentSettled`: khoản tiền đã được quyết toán theo quy trình của nhà cung cấp.
- `PaymentFailed`: thao tác thanh toán thất bại theo một lý do được phân loại.
- `PaymentOutcomeUnknown`: chưa thể xác định kết quả do timeout hoặc mất kết nối.

Các khái niệm này không nên bị gộp thành một cờ boolean `paid`. Use case cần quyết định bước tiếp theo dựa trên trạng thái có ý nghĩa phù hợp.

Ví dụ, hệ thống bán hàng có thể định nghĩa mô hình riêng:

~~~java
enum PaymentStatus {
    AUTHORIZED,
    CAPTURED,
    SETTLED,
    DECLINED,
    OUTCOME_UNKNOWN
}

record PaymentReference(String value) {}

record PaymentSnapshot(
        PaymentReference reference,
        PaymentStatus status,
        Money amount,
        Instant occurredAt) {
}
~~~

Đây là ngôn ngữ của ứng dụng. Nếu nhà cung cấp có thêm trạng thái `PENDING_REVIEW`, ACL phải quyết định trạng thái đó tương ứng với một khái niệm nội bộ hiện có, một trạng thái mới hay một trường hợp chưa thể diễn giải. Không nên tự động ánh xạ mọi trạng thái chưa biết thành `DECLINED` hoặc `SETTLED`.

Hãy hỏi chủ sở hữu nghiệp vụ về ý nghĩa và hệ quả của từng trạng thái. Một bản dịch từ điển không đủ nếu hai hệ thống có vòng đời khác nhau.

## 4. Thiết kế port theo nhu cầu nội bộ, không sao chép API đối tác

Một port tốt mô tả khả năng mà ứng dụng cần. Ví dụ, use case cần lấy trạng thái thanh toán theo mã tham chiếu:

~~~java
interface PaymentStatusPort {
    PaymentSnapshot findStatus(PaymentReference reference);
}
~~~

Port không cần phơi bày toàn bộ API của nhà cung cấp như tạo customer, cấu hình webhook, xuất báo cáo đối soát hoặc quản lý thiết bị thanh toán nếu use case hiện tại không cần những khả năng đó.

Nếu use case cần yêu cầu hoàn tiền, hãy định nghĩa một thao tác nghiệp vụ riêng:

~~~java
record RefundRequest(
        PaymentReference payment,
        Money amount,
        String reasonCode,
        String idempotencyKey) {
}

sealed interface RefundResult {
    record Accepted(RefundReference reference)
            implements RefundResult {}
    record Rejected(RefundRejectionReason reason)
            implements RefundResult {}
    record OutcomeUnknown()
            implements RefundResult {}
}

interface RefundPort {
    RefundResult refund(RefundRequest request);
}
~~~

Port thể hiện ngôn ngữ nội bộ: `Money`, `PaymentReference`, `RefundRejectionReason`. Adapter sẽ ánh xạ sang request và response của nhà cung cấp. Nếu API đối tác thay đổi cách đặt tên hoặc cấu trúc, phần lõi vẫn dùng hợp đồng đã định nghĩa.

Không nên tạo một interface khổng lồ có tất cả phương thức của SDK. Điều đó khiến abstraction bị chi phối bởi mô hình bên ngoài và làm mọi consumer phụ thuộc vào khả năng mà chúng không sử dụng.

## 5. Chuyển đổi dữ liệu theo cả hai chiều

ACL thường cần hai hướng chuyển đổi:

1. **Outbound translation:** chuyển yêu cầu và dữ liệu nội bộ thành request mà hệ thống ngoài hiểu.
2. **Inbound translation:** chuyển response, event hoặc lỗi bên ngoài thành kiểu và ý nghĩa nội bộ.

Ví dụ adapter thanh toán:

~~~java
final class AcmePaymentAdapter implements PaymentStatusPort {
    private final AcmeClient client;
    private final PaymentStatusTranslator translator;

    AcmePaymentAdapter(
            AcmeClient client,
            PaymentStatusTranslator translator) {
        this.client = client;
        this.translator = translator;
    }

    @Override
    public PaymentSnapshot findStatus(PaymentReference reference) {
        AcmeTransactionResponse response =
                client.getTransaction(reference.value());

        return translator.toInternal(response);
    }
}
~~~

Translator giữ quy tắc ánh xạ tập trung:

~~~java
final class PaymentStatusTranslator {
    PaymentSnapshot toInternal(AcmeTransactionResponse response) {
        PaymentStatus status = switch (response.state()) {
            case "AUTHORIZED" -> PaymentStatus.AUTHORIZED;
            case "CAPTURED" -> PaymentStatus.CAPTURED;
            case "SETTLED" -> PaymentStatus.SETTLED;
            case "DECLINED" -> PaymentStatus.DECLINED;
            default -> PaymentStatus.OUTCOME_UNKNOWN;
        };

        return new PaymentSnapshot(
                new PaymentReference(response.transactionRef()),
                status,
                Money.ofMinorUnits(
                        response.grossAmount(),
                        response.currencyCode()),
                response.occurredAt());
    }
}
~~~

Đây là ví dụ minh họa. Trong hệ thống thực tế, nhánh mặc định không nên tùy tiện chuyển một trạng thái mới thành `OUTCOME_UNKNOWN` nếu điều đó khiến nghiệp vụ tiếp tục theo một cách không an toàn. Có thể cần trả lỗi hợp đồng có cấu trúc, cách ly response, giữ mã gốc để chẩn đoán hoặc yêu cầu đối soát.

### Chuyển đổi tiền tệ và đơn vị

Không chỉ tên trường mới cần chuyển đổi. Nếu đối tác trả `gross_amount` theo đơn vị cent, trong khi ứng dụng dùng kiểu `Money`, adapter cần xác nhận đơn vị và currency. Không nên đổi số nguyên thành số thập phân bằng cách chia cho 100 nếu không kiểm tra currency, độ chính xác và quy tắc làm tròn. Các loại tiền có số chữ số thập phân khác nhau; một số hệ thống còn biểu diễn amount theo quy tắc riêng.

### Chuyển đổi thời gian

Đối tác có thể gửi thời gian theo epoch milliseconds, chuỗi local time hoặc timestamp có offset. Ứng dụng nên chuẩn hóa sang kiểu thời gian có semantics rõ, thường là `Instant` cho thời điểm tuyệt đối. Không được tự gán UTC cho một local timestamp nếu hợp đồng đối tác không nói vậy.

### Chuyển đổi định danh

Mã giao dịch bên ngoài không nhất thiết là định danh nội bộ. Nên dùng kiểu riêng như `ExternalPaymentId` và `PaymentReference`, hoặc lưu mapping giữa định danh nội bộ và định danh đối tác. Tránh để một chuỗi không phân biệt nguồn được sử dụng cho mọi loại ID.

## 6. Bảo vệ ngữ nghĩa khi ánh xạ trạng thái và lỗi

Ánh xạ trạng thái là phần dễ gây lỗi nghiệp vụ nhất. Một số mã có thể giống nhau về tên nhưng khác điều kiện chuyển trạng thái hoặc thời điểm có hiệu lực.

| Mã bên ngoài | Ý nghĩa theo đối tác | Xử lý nội bộ cần xác định |
|---|---|---|
| `AUTHORIZED` | Đã được cho phép | `AUTHORIZED` nếu ứng dụng có trạng thái tương ứng |
| `CAPTURED` | Đã ghi nhận khoản thu | `CAPTURED` theo hợp đồng nội bộ |
| `SETTLED` | Đã quyết toán | Chỉ ánh xạ `SETTLED` nếu nghĩa vụ quyết toán tương đương |
| `PENDING_REVIEW` | Đang kiểm tra | Trạng thái chờ riêng hoặc xử lý chưa xác định |
| `DECLINED` | Bị từ chối | `DECLINED` cùng lý do đã chuẩn hóa |

Không nên gom các trạng thái `AUTHORIZED`, `CAPTURED` và `SETTLED` vào một giá trị `PAID` nếu ứng dụng cần phân biệt các bước đó. Một quyết định như cho phép giao hàng có thể phụ thuộc vào `CAPTURED`, trong khi đối soát kế toán lại cần `SETTLED`.

Lỗi cũng cần được chuyển đổi theo ngữ nghĩa:

- Lỗi xác thực hoặc cấu hình: tích hợp không được phép thực hiện request.
- Lỗi nghiệp vụ: đối tác từ chối theo quy tắc như không đủ số dư.
- Lỗi tạm thời: giới hạn lưu lượng hoặc dịch vụ không khả dụng.
- Timeout không rõ kết quả: request có thể đã được xử lý nhưng response không đến.
- Lỗi schema: response thiếu trường bắt buộc hoặc có kiểu dữ liệu không hợp lệ.

Không nên để exception của SDK đi xuyên vào use case. ACL chuyển chúng thành lỗi nội bộ có cấu trúc, giữ thông tin kỹ thuật cần thiết cho log và trace nhưng không để phần lõi phụ thuộc vào tên exception của nhà cung cấp.

## 7. Cách ly event và message từ hệ thống ngoài

Một hệ thống bên ngoài có thể gửi webhook hoặc message với schema riêng. Ví dụ, webhook có thể dùng:

~~~json
{
  "type": "payment.completed",
  "data": {
    "id": "tx-9382",
    "status": "CAPTURED",
    "amount": 4900,
    "currency": "USD"
  }
}
~~~

Không nên đưa payload này trực tiếp vào domain event nội bộ. Adapter đầu vào cần:

1. Xác thực chữ ký và nguồn gửi theo hợp đồng bảo mật.
2. Kiểm tra schema và trường bắt buộc.
3. Chuyển mã event, ID, amount và timestamp sang kiểu nội bộ.
4. Xác định sự kiện có trùng hoặc đến sai thứ tự không.
5. Gọi use case hoặc phát domain event nội bộ theo quy tắc ứng dụng.

Ví dụ:

~~~java
final class AcmeWebhookAdapter {
    private final PaymentWebhookTranslator translator;
    private final ApplyPaymentUpdate useCase;

    void receive(AcmeWebhookPayload payload, String signature) {
        verifySignature(payload, signature);

        PaymentUpdate update = translator.toInternal(payload);
        useCase.apply(update);
    }
}
~~~

`PaymentWebhookTranslator` là ranh giới ngữ nghĩa. Phần lõi không cần biết đối tác gọi event là `payment.completed`, `charge.succeeded` hay `transaction.captured`.

Với webhook, cần xem xét giao nhận lặp, retry từ đối tác, thứ tự event và khả năng event cũ đến sau event mới. Nên lưu event ID hoặc khóa chống trùng, kiểm tra version hoặc trạng thái trước khi áp dụng và có cơ chế đối soát nếu webhook bị bỏ lỡ.

## 8. Không tạo một mô hình trung gian chung cho mọi hệ thống

Một sai lầm thường gặp là tạo một canonical model dùng chung cho tất cả tích hợp, sau đó yêu cầu mọi hệ thống chuyển sang mô hình đó. Một mô hình chuẩn hóa có thể hữu ích trong một số nền tảng, nhưng nếu nó cố gắng bao phủ mọi khái niệm của mọi đối tác, nó có thể trở thành một mô hình lớn, trừu tượng và khó thay đổi.

ACL nên chuyển đổi vào **mô hình của miền nội bộ có liên quan**, không nhất thiết vào một mô hình toàn cục. Một ứng dụng có thể có các khái niệm khác nhau cho thanh toán, vận chuyển và kế toán. Việc gom tất cả thành một `ExternalStatus` hoặc `GenericTransaction` có thể làm mất ý nghĩa.

Ví dụ, các trạng thái `ShipmentLabelCreated`, `ShipmentPickedUp`, `ShipmentDelivered`, `InvoicePosted` và `PaymentSettled` đại diện cho các sự kiện ở những miền khác nhau. Không nên gộp chúng thành một enum chung `COMPLETED`.

Một lớp chuyển đổi tốt giữ được khác biệt quan trọng, loại bỏ chi tiết không cần thiết và chỉ công khai những khái niệm mà consumer nội bộ cần.

## 9. ACL trong mô hình upstream và downstream

Trong tích hợp giữa hai bounded context, một bên có thể kiểm soát mô hình mà bên kia phải tuân theo. Bên cung cấp mô hình thường được gọi là *upstream*, còn bên tiêu thụ là *downstream*.

Nếu downstream chấp nhận trực tiếp mô hình upstream, thuật ngữ và cấu trúc của upstream có thể dần chi phối mô hình nội bộ. ACL giúp downstream bảo vệ ngôn ngữ và quy tắc của mình.

~~~mermaid
flowchart LR
    UP[Upstream Context]
    API[External Contract]
    ACL[Translation Boundary]
    DOWN[Downstream Domain]

    UP --> API
    API --> ACL
    ACL --> DOWN
~~~

ACL không nhằm phủ nhận mô hình của upstream hoặc sửa quy tắc của họ. Nó chỉ bảo vệ downstream khỏi phụ thuộc trực tiếp vào các quyết định mô hình của upstream.

Trong một số quan hệ cộng tác, hai bên có thể thống nhất một shared kernel hoặc một hợp đồng được quản trị chung. Khi hai bên thực sự cùng sở hữu mô hình và có quy trình thay đổi phối hợp, ACL riêng có thể không cần thiết cho mọi trường. Tuy nhiên, không nên mặc định có thể chia sẻ entity hoặc thư viện nội bộ chỉ vì hai hệ thống do cùng tổ chức phát triển.

## 10. Chọn phạm vi ACL phù hợp

ACL quá nhỏ có thể chỉ đổi tên field mà vẫn để lọt semantics bên ngoài. ACL quá lớn có thể trở thành một tầng trung gian phức tạp, sao chép toàn bộ mô hình đối tác và làm tăng chi phí bảo trì.

Có thể bắt đầu với các trách nhiệm sau:

| Trách nhiệm | Nên đặt ở đâu? |
|---|---|
| HTTP, SDK, serialization | External client / adapter |
| Mapping tên trường và kiểu dữ liệu | Translator / mapper |
| Mapping trạng thái và mã lỗi | Semantic translator / policy |
| Quy tắc nghiệp vụ nội bộ | Domain model / use case |
| Chọn nhà cung cấp và cấu hình endpoint | Composition Root / configuration |
| Retry, timeout, circuit breaker | Integration adapter hoặc hạ tầng tích hợp |
| Schema event công khai | Integration contract |
| Xác thực chữ ký webhook | Inbound adapter / security boundary |

Không cần tạo một lớp cho mỗi dòng mapping. Có thể dùng một translator có các phương thức nhỏ theo từng payload hoặc nhóm quy tắc. Tách riêng khi quy tắc có ý nghĩa, thay đổi độc lập hoặc cần kiểm thử riêng.

## 11. Tiến hóa schema và khả năng tương thích

Hệ thống bên ngoài có thể thêm trường, đổi mã, thay kiểu dữ liệu hoặc loại bỏ một endpoint. ACL là nơi thích hợp để hấp thụ các thay đổi tương thích, nhưng không thể tự động làm cho mọi thay đổi trở nên an toàn.

Các nguyên tắc:

- Trường mới không bắt buộc có thể được bỏ qua nếu không ảnh hưởng semantics.
- Trường bắt buộc bị thiếu cần tạo lỗi hợp đồng rõ ràng.
- Mã trạng thái mới cần được xử lý theo chính sách unknown-value.
- Đổi đơn vị hoặc ý nghĩa của trường phải được xác minh, không chỉ ép kiểu.
- Nếu schema có version, adapter cần biết phiên bản và chọn translator tương ứng.
- Khi có thay đổi phá vỡ tương thích, có thể cần adapter cho nhiều phiên bản trong giai đoạn chuyển đổi.

Ví dụ, nếu API v1 trả `amount` theo cent còn API v2 trả decimal theo currency, hai translator có thể cùng chuyển sang `Money` nội bộ:

~~~java
interface PaymentResponseTranslator<T> {
    PaymentSnapshot toInternal(T response);
}

final class V1PaymentTranslator
        implements PaymentResponseTranslator<V1PaymentResponse> {
    // Chuyển minor units sang Money.
}

final class V2PaymentTranslator
        implements PaymentResponseTranslator<V2PaymentResponse> {
    // Chuyển decimal và currency theo schema v2.
}
~~~

Phần lõi vẫn sử dụng `PaymentSnapshot`. Việc hỗ trợ hai schema được giữ ở biên tích hợp trong thời gian cần thiết.

Không nên âm thầm đặt giá trị mặc định cho trường bắt buộc khi không biết ý nghĩa. Một default sai có thể làm hệ thống ra quyết định nghiệp vụ không an toàn.

## 12. Kiểm thử ACL theo hợp đồng và ngữ nghĩa

ACL cần được kiểm thử như một thành phần có trách nhiệm bảo vệ mô hình nội bộ. Test không chỉ kiểm tra mapper có đổi tên field đúng hay không, mà còn xác minh ý nghĩa được giữ nguyên.

### Unit test cho translator

~~~java
@Test
void settledResponseMapsToInternalSettledStatus() {
    AcmeTransactionResponse response =
            new AcmeTransactionResponse(
                    "tx-9382",
                    "SETTLED",
                    4900,
                    "USD",
                    Instant.parse("2026-12-11T10:15:00Z"));

    PaymentSnapshot snapshot =
            translator.toInternal(response);

    assertEquals(PaymentStatus.SETTLED, snapshot.status());
    assertEquals(
            Money.ofMinorUnits(4900, "USD"),
            snapshot.amount());
    assertEquals("tx-9382", snapshot.reference().value());
}
~~~

Các test khác cần bao gồm mã trạng thái mới, mã lỗi, thiếu trường, sai kiểu, currency không hỗ trợ, timestamp không hợp lệ và dữ liệu null nếu schema cho phép.

### Contract test cho adapter

Contract test xác minh adapter giao tiếp đúng với API đối tác:

- Request gửi đúng endpoint, header và định dạng.
- Mã xác thực được cung cấp đúng cách.
- Response theo schema đã hỗ trợ được deserialize.
- Timeout và lỗi HTTP được chuyển thành kết quả nội bộ phù hợp.
- Webhook được xác thực và ánh xạ đúng event.
- Phiên bản schema cũ và mới được xử lý theo chính sách.

### Test hồi quy cho use case

Use case nên được kiểm thử bằng port nội bộ và fake implementation. Nhờ đó, test nghiệp vụ không phải tạo DTO của nhà cung cấp hoặc khởi động SDK. Khi đổi nhà cung cấp, cùng bộ test use case vẫn có thể chạy.

## 13. Quan sát và xử lý lỗi tại ranh giới

Một ACL có thể che giấu chi tiết triển khai khỏi phần lõi, nhưng không nên làm mất thông tin cần thiết cho vận hành. Khi tích hợp gặp lỗi, nhóm phát triển cần biết nguồn nào lỗi, loại lỗi gì, schema nào được nhận và translator nào được sử dụng.

Có thể ghi nhận:

- Tên hệ thống đối tác và operation.
- Correlation ID hoặc trace ID.
- Phiên bản schema hoặc loại webhook.
- Thời gian phản hồi và số lần retry.
- Nhóm lỗi nội bộ đã chuẩn hóa.
- Mã tham chiếu ngoài đã được bảo vệ theo chính sách dữ liệu.

Không ghi API key, access token, chữ ký webhook, dữ liệu thẻ hoặc payload nhạy cảm vào log. Nếu cần lưu payload để điều tra, phải áp dụng chính sách bảo mật, phân quyền, thời hạn lưu và che dữ liệu.

Khi gặp response không thể diễn giải, không nên âm thầm bỏ qua. Có thể cách ly message, ghi nhận lỗi hợp đồng, cảnh báo và chờ xử lý hoặc đối soát. Với thao tác tài chính, trạng thái chưa xác định cần được giữ rõ để tránh thực hiện hành động lặp.

## 14. Những sai lầm thường gặp

- **Đưa DTO của đối tác vào domain:** mô hình nội bộ bị ràng buộc với schema và SDK bên ngoài.
- **Chỉ đổi tên trường:** cấu trúc đã đổi nhưng ý nghĩa khác nhau vẫn bị gộp.
- **Ánh xạ nhiều trạng thái thành một boolean:** mất khác biệt nghiệp vụ như authorized, captured và settled.
- **Dùng một canonical model quá rộng:** mô hình chung trở nên khó hiểu và chứa khái niệm không thuộc miền nội bộ.
- **Để exception SDK lan qua port:** use case phải biết lỗi riêng của nhà cung cấp.
- **Đặt mapping rải rác trong nhiều use case:** các thành phần diễn giải cùng một mã theo cách khác nhau.
- **Bỏ qua giá trị chưa biết:** đối tác thêm trạng thái mới có thể làm ứng dụng lỗi hoặc xử lý sai.
- **Dùng default cho trường bắt buộc bị thiếu:** dữ liệu không hợp lệ trở thành dữ liệu có vẻ hợp lệ.
- **Đưa logic nghiệp vụ vào mapper:** translator trở thành nơi chứa quy tắc của miền thay vì chỉ chuyển đổi semantics qua ranh giới.
- **Không kiểm thử payload thực tế:** unit test mapper đạt nhưng tích hợp thật sai schema hoặc đơn vị.
- **Phụ thuộc trực tiếp vào event ngoài:** consumer nội bộ bị gắn với tên event và cấu trúc message của đối tác.

## 15. Quy trình xây dựng lớp chuyển đổi ngữ nghĩa

Khi tích hợp một hệ thống mới hoặc tách mô hình đối tác khỏi phần lõi, hãy thực hiện:

1. **Khảo sát hợp đồng ngoài:** xác định schema, thuật ngữ, trạng thái, đơn vị, lỗi và vòng đời của đối tác.
2. **Xác định ngôn ngữ nội bộ:** làm rõ các khái niệm và quy tắc mà miền ứng dụng thực sự cần.
3. **Định nghĩa port theo nhu cầu:** chỉ công khai các thao tác cần thiết cho use case.
4. **Thiết kế translator hai chiều:** chuyển request nội bộ sang mô hình ngoài và response/event ngoài về mô hình nội bộ.
5. **Bảo vệ semantics:** xác minh trạng thái, thời gian, tiền tệ, định danh và lỗi có ý nghĩa tương đương.
6. **Đặt SDK và schema ngoài tại biên:** không để DTO hoặc exception của đối tác lan vào domain/application.
7. **Quy định unknown-value và versioning:** xác định cách xử lý mã mới, trường thiếu và schema không tương thích.
8. **Kiểm thử translator và adapter:** dùng fixture đại diện, contract test và test lỗi thực tế.
9. **Quan sát vận hành:** theo dõi lỗi mapping, phiên bản schema, retry và trạng thái chưa xác định.
10. **Rà soát khi đối tác thay đổi:** cập nhật adapter trước, đánh giá tác động đến port và mô hình nội bộ sau.

## 16. Checklist

- [ ] Mô hình và thuật ngữ của đối tác không xuất hiện trực tiếp trong domain model.
- [ ] Ứng dụng sở hữu port và hợp đồng cộng tác của chính mình.
- [ ] ACL chuyển đổi cả cấu trúc lẫn ý nghĩa nghiệp vụ.
- [ ] Trạng thái bên ngoài được ánh xạ theo semantics, không chỉ theo tên.
- [ ] Tiền tệ, đơn vị, timestamp và định danh được chuẩn hóa rõ ràng.
- [ ] Exception và mã lỗi của SDK không lan qua ranh giới.
- [ ] Có chính sách cho giá trị chưa biết, trường thiếu và schema version mới.
- [ ] Webhook/message ngoài được xác thực, kiểm tra schema và chuyển đổi trước khi vào phần lõi.
- [ ] Mapping được tập trung và kiểm thử độc lập.
- [ ] Không tạo canonical model quá rộng hoặc mapper chứa quy tắc nghiệp vụ không thuộc trách nhiệm.
- [ ] Có log/trace đủ để điều tra nhưng không làm lộ bí mật hoặc dữ liệu nhạy cảm.
- [ ] Use case có thể kiểm thử bằng port giả mà không cần SDK hoặc hệ thống đối tác.

Cách ly mô hình bên ngoài bằng lớp chuyển đổi ngữ nghĩa giúp ứng dụng giữ quyền sở hữu ngôn ngữ và quy tắc của chính mình. ACL tiếp nhận schema, thuật ngữ, trạng thái và lỗi của đối tác rồi chuyển chúng thành hợp đồng nội bộ có ý nghĩa. Khi port được thiết kế theo nhu cầu ứng dụng, translator được kiểm thử và chi tiết bên ngoài được giữ tại biên, hệ thống có thể thay đổi nhà cung cấp hoặc thích nghi với schema mới mà giảm tác động dây chuyền đến phần lõi.

