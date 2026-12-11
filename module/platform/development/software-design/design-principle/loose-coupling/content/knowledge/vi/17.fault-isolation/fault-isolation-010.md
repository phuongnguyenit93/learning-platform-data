# Kiểm thử thành phần phụ thuộc bị chậm, lỗi hoặc không sẵn sàng

Một service có thể hoạt động đúng khi mọi dependency phản hồi nhanh và ổn định, nhưng thất bại khi một dịch vụ bên ngoài chậm, trả lỗi hoặc tạm thời không thể kết nối. Những tình huống này thường khó phát hiện bằng unit test chỉ kiểm tra đường đi thành công. Nếu không kiểm thử failure mode, hệ thống có thể giữ request quá lâu, retry vô hạn, làm cạn thread/connection pool hoặc khiến một chức năng phụ trợ làm gián đoạn cả luồng nghiệp vụ chính.

Kiểm thử dependency failure cần xác minh cách thành phần phản ứng khi cộng tác không diễn ra như mong đợi: timeout có giới hạn, lỗi được phân loại đúng, retry an toàn, circuit breaker và bulkhead hoạt động, fallback giữ đúng ngữ nghĩa, trạng thái không bị cập nhật sai và hệ thống phục hồi sau khi dependency trở lại. Mục tiêu là chứng minh lỗi được giữ trong phạm vi dự kiến, đồng thời các chức năng không liên quan vẫn tiếp tục hoạt động.

Trong module thiết kế phần mềm liên kết lỏng, khả năng kiểm thử độc lập đến từ hợp đồng rõ ràng và phụ thuộc được inject qua ranh giới. Một dependency có thể được thay bằng fake, stub hoặc fault-injection proxy để tạo tình huống chậm/lỗi một cách có kiểm soát. Sau bài học này, bạn có thể:

- Phân loại các trạng thái dependency: chậm, timeout, lỗi tạm thời, lỗi vĩnh viễn và không sẵn sàng.
- Thiết kế test double có thể điều khiển thời gian phản hồi và kết quả lỗi.
- Kiểm thử timeout, deadline, retry, circuit breaker, bulkhead và fallback.
- Xác minh lỗi dependency không làm hỏng trạng thái nghiệp vụ hoặc chức năng không liên quan.
- Kiểm thử phục hồi, idempotency và xử lý kết quả không xác định.
- Chọn unit, integration, contract, load và fault-injection test phù hợp.

## 1. Vì sao phải kiểm thử dependency failure?

Giả sử `CheckoutService` cần gọi `InventoryGateway` để giữ hàng. Unit test thông thường có thể dùng một fake luôn trả về “còn hàng”. Test đó chứng minh luồng thành công, nhưng không cho biết hệ thống xử lý thế nào khi inventory chậm hoặc ngừng hoạt động.

Một số failure mode thường gặp:

| Tình huống | Điều có thể xảy ra | Điều cần kiểm thử |
|---|---|---|
| Dependency phản hồi chậm | Request giữ thread và connection lâu | Timeout/deadline có giới hạn; caller dừng chờ đúng lúc |
| Dependency timeout | Không biết thao tác phía server đã hoàn tất chưa | Trạng thái không xác định, idempotency và đối soát |
| Dependency trả lỗi 5xx | Lỗi tạm thời hoặc sự cố kéo dài | Retry có giới hạn, backoff và circuit breaker |
| Dependency trả lỗi nghiệp vụ 4xx | Request không hợp lệ hoặc không được phép | Không retry lỗi không thể tự hết |
| DNS/connect failure | Không thiết lập được kết nối | Fail fast, thông báo lỗi đúng và tài nguyên được giải phóng |
| Dependency quá tải | Queue và pool tăng, request mới bị chặn | Backpressure, bulkhead và từ chối có kiểm soát |
| Dependency phục hồi | Hệ thống cần trở lại hoạt động bình thường | Circuit half-open, retry backlog và không lặp side effect |

Một test chỉ xác nhận “có exception” là chưa đủ. Cần xác minh cả thời gian chờ, số lần gọi, trạng thái dữ liệu, tài nguyên được giải phóng và tác động lên các luồng khác.

## 2. Xác định hợp đồng khi dependency thất bại

Trước khi viết test, hãy xác định caller được phép kỳ vọng điều gì. Ví dụ, `InventoryGateway` có hợp đồng:

```java
interface InventoryGateway {
    ReservationResult reserve(ReservationRequest request);
}
```

Hợp đồng có thể phân biệt:

- `Reserved`: giữ hàng đã được xác nhận.
- `InsufficientStock`: nghiệp vụ từ chối vì không đủ tồn kho.
- `InventoryUnavailable`: không thể xác nhận do dependency không sẵn sàng.
- `ReservationOutcomeUnknown`: request có thể đã được xử lý nhưng caller không nhận được kết quả chắc chắn.

Phân biệt này quan trọng. Không đủ hàng là kết quả nghiệp vụ; không kết nối được inventory là lỗi hạ tầng; timeout sau khi gửi lệnh có thể là trạng thái chưa xác định. Nếu tất cả đều bị gom thành một exception chung, caller dễ retry sai hoặc báo kết quả không chính xác.

Hợp đồng cũng nên quy định:

- Thời gian chờ tối đa hoặc deadline được truyền vào.
- Lỗi nào có thể retry và giới hạn retry.
- Request có idempotency key hay không.
- Sau timeout, caller có thể tra cứu kết quả bằng cách nào.
- Khi thất bại, có bảo đảm không có side effect hay không.
- Chức năng nào được phép fallback và chức năng nào phải dừng an toàn.

## 3. Dùng dependency injection để kiểm soát tình huống kiểm thử

Một service tạo client cụ thể bên trong sẽ khó kiểm soát trong test:

```java
final class CheckoutService {
    private final InventoryHttpClient inventory = new InventoryHttpClient();

    CheckoutResult checkout(Order order) {
        return inventory.reserve(toRequest(order));
    }
}
```

Caller không thể thay client để mô phỏng timeout hoặc lỗi mà không đụng đến mạng thật. Hãy inject abstraction:

```java
final class CheckoutService {
    private final InventoryGateway inventory;

    CheckoutService(InventoryGateway inventory) {
        this.inventory = Objects.requireNonNull(inventory);
    }

    CheckoutResult checkout(Order order) {
        ReservationResult result = inventory.reserve(toRequest(order));
        return mapResult(result);
    }
}
```

Trong production, composition root cung cấp adapter HTTP. Trong unit test, test cung cấp fake có thể điều khiển kết quả. Hợp đồng là ranh giới chung, nên test không cần biết SDK hoặc HTTP client cụ thể.

Dependency injection không tự làm test tốt hơn nếu service vẫn phụ thuộc vào kiểu cụ thể hoặc nếu fake không mô phỏng đúng semantics. Điều quan trọng là abstraction thể hiện nhu cầu của caller và cho phép thay implementation mà không đổi hành vi mong đợi.

## 4. Tạo fake có thể điều khiển kết quả và độ trễ

Một fake đơn giản có thể cấu hình kết quả để kiểm thử từng nhánh:

```java
final class ControllableInventoryGateway implements InventoryGateway {
    private ReservationResult nextResult;
    private RuntimeException nextFailure;
    private int callCount;

    void returnNext(ReservationResult result) {
        this.nextResult = result;
        this.nextFailure = null;
    }

    void failNext(RuntimeException failure) {
        this.nextFailure = failure;
        this.nextResult = null;
    }

    int callCount() {
        return callCount;
    }

    @Override
    public ReservationResult reserve(ReservationRequest request) {
        callCount++;
        if (nextFailure != null) throw nextFailure;
        return nextResult;
    }
}
```

Fake này hữu ích cho lỗi tức thời và kiểm tra số lần gọi. Để kiểm thử thời gian chờ, có thể tạo fake bất đồng bộ trả về `CompletableFuture` chưa hoàn tất, hoặc dùng latch/barrier để test điều khiển chính xác thời điểm phản hồi.

Không nên dựa vào `Thread.sleep()` dài trong unit test để mô phỏng dependency chậm. Sleep khiến test chậm và không ổn định theo tải máy. Ưu tiên clock/ scheduler giả, future có thể chủ động hoàn tất hoặc một test server có thể điều khiển response delay. Nếu cần kiểm tra timeout thực của HTTP client, hãy dùng integration test với thời gian chờ nhỏ, có biên an toàn và tránh phụ thuộc timing quá sát.

## 5. Kiểm thử dependency chậm và timeout

Một dependency chậm có thể nguy hiểm ngay cả khi cuối cùng nó trả kết quả thành công. Nếu caller chờ lâu hơn deadline, tài nguyên vẫn bị chiếm và người dùng nhận response quá muộn.

Test nên xác minh:

- Request hoàn tất trong giới hạn deadline đã định.
- Caller không tiếp tục chờ sau khi timeout.
- Cancellation được truyền xuống dependency nếu client hỗ trợ.
- Thread, connection và permit được giải phóng sau timeout.
- Không có retry vượt quá ngân sách thời gian.
- Kết quả đến muộn không ghi đè trạng thái đã được xử lý theo timeout.

Ví dụ với một gateway bất đồng bộ:

```java
interface AsyncInventoryGateway {
    CompletionStage<ReservationResult> reserve(ReservationRequest request);
}

final class CheckoutService {
    private final AsyncInventoryGateway inventory;
    private final Duration timeout;

    CheckoutService(AsyncInventoryGateway inventory, Duration timeout) {
        this.inventory = inventory;
        this.timeout = timeout;
    }

    CompletionStage<ReservationResult> reserveWithTimeout(ReservationRequest request) {
        return inventory.reserve(request)
            .toCompletableFuture()
            .orTimeout(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

Unit test có thể giữ future chưa hoàn tất, xác minh timeout được phát ra, rồi hoàn tất future muộn để kiểm tra kết quả muộn không gây side effect ngoài ý muốn. Lưu ý `orTimeout` thay đổi trạng thái của future; việc hủy request mạng thực sự còn phụ thuộc implementation client và cần được kiểm tra riêng.

## 6. Phối hợp timeout với deadline tổng thể

Một request có thể gọi nhiều dependency. Nếu mỗi bước dùng timeout độc lập dài bằng timeout toàn request, tổng thời gian có thể vượt deadline.

Ví dụ, checkout có deadline 1,5 giây, gồm inventory, pricing và payment. Test nên xác minh thời gian còn lại được truyền xuống các bước tiếp theo thay vì mỗi bước bắt đầu lại một ngân sách mới.

| Bước | Ngân sách minh họa | Điều cần xác minh |
|---|---:|---|
| Inventory | 400 ms | Không chờ quá phần deadline được cấp |
| Pricing | 300 ms | Nhận thời gian còn lại, không reset thành 1,5 giây |
| Payment | Phần còn lại | Không khởi chạy khi deadline đã hết |
| Response/cleanup | Phần dự phòng | Có thời gian giải phóng tài nguyên và trả kết quả |

Trong test, dùng clock giả hoặc deadline object có thể kiểm soát để xác minh ngân sách được giảm qua từng lời gọi. Không chỉ đo thời gian thực của toàn test; hãy kiểm tra đối số timeout/deadline mà caller truyền cho dependency.

## 7. Kiểm thử phân loại lỗi và chính sách retry

Retry chỉ nên áp dụng với lỗi có khả năng tạm thời và thao tác có thể lặp an toàn. Một ma trận kiểm thử có thể là:

| Kết quả dependency | Retry? | Assertion cần có |
|---|---|---|
| Connection reset | Có thể, theo giới hạn | Số lần gọi không vượt cấu hình; backoff được áp dụng |
| HTTP 503 | Có thể, theo chính sách | Retry có giới hạn và dừng khi thành công hoặc hết budget |
| HTTP 429 | Theo `Retry-After`/rate limit | Không retry sớm hơn chính sách |
| HTTP 400 / validation | Không | Chỉ một lần gọi; lỗi được ánh xạ về validation |
| HTTP 401/403 | Không retry mù quáng | Báo lỗi xác thực/quyền; không tạo retry storm |
| Insufficient stock | Không | Trả kết quả nghiệp vụ; không xem là lỗi hạ tầng |
| Timeout với outcome unknown | Không retry nếu chưa bảo đảm idempotency | Tra cứu trạng thái hoặc dùng cùng idempotency key |

Ví dụ test giới hạn retry:

```java
@Test
void retriesTemporaryFailureOnlyWithinConfiguredLimit() {
    ControllableInventoryGateway gateway = new ControllableInventoryGateway();
    gateway.failWithSequence(
        new TransientDependencyException(),
        new TransientDependencyException(),
        new ReservationAccepted()
    );
    CheckoutService service = serviceWithRetry(gateway, 3);

    ReservationResult result = service.reserve(request());

    assertInstanceOf(ReservationAccepted.class, result);
    assertEquals(3, gateway.callCount());
}
```

Test cần kiểm tra cả trường hợp hết số lần thử: service trả lỗi phù hợp, không tiếp tục retry vô hạn và không để trạng thái đơn hàng ở trạng thái thành công giả.

## 8. Kiểm thử idempotency khi kết quả không xác định

Timeout không chứng minh rằng server chưa thực hiện thao tác. Ví dụ, inventory có thể đã giữ hàng nhưng response bị mất. Nếu caller gửi một lệnh mới với ID khác, có thể giữ hàng hai lần.

Với thao tác có side effect, hãy dùng idempotency key hoặc command ID ổn định qua các lần retry. Test nên xác minh:

- Retry cùng key không tạo thêm reservation/thanh toán.
- Cùng key và cùng payload trả về kết quả tương đương.
- Cùng key nhưng payload khác bị từ chối hoặc xử lý theo hợp đồng rõ.
- Caller có thể truy vấn kết quả của command chưa rõ trạng thái.
- Khi không thể xác minh kết quả, hệ thống giữ trạng thái `PENDING`/`UNKNOWN` thay vì báo thất bại chắc chắn hoặc thành công giả.

Đừng kiểm thử chỉ bằng cách xác nhận số lần HTTP request. Một retry có thể tạo nhiều request mạng nhưng chỉ một side effect nghiệp vụ nếu idempotency được thực hiện đúng. Ngược lại, một request duy nhất cũng có thể đã tạo side effect trước khi client timeout.

## 9. Kiểm thử circuit breaker

Circuit breaker bảo vệ caller khỏi việc tiếp tục gọi dependency liên tục khi nó đang lỗi. Test cần kiểm tra các trạng thái và chuyển đổi:

- **Closed:** request được chuyển tới dependency; lỗi được ghi nhận.
- **Open:** khi đạt ngưỡng, lời gọi mới bị từ chối nhanh hoặc đi qua fallback, không gọi dependency.
- **Half-open:** sau thời gian chờ, chỉ số probe giới hạn được phép thử.
- **Recovery:** probe thành công đưa circuit về closed; thất bại đưa circuit trở lại open.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: đạt ngưỡng lỗi
    Open --> HalfOpen: hết thời gian open
    HalfOpen --> Closed: probe thành công
    HalfOpen --> Open: probe thất bại
```

Để test ổn định, nên inject clock hoặc scheduler giả để tiến thời gian thay vì chờ thời gian open thực. Xác minh số lần probe trong half-open không vượt giới hạn và lỗi nghiệp vụ như “không đủ tồn kho” không bị tính nhầm là lỗi hạ tầng.

## 10. Kiểm thử bulkhead và tài nguyên có giới hạn

Bulkhead giới hạn số request đồng thời hoặc chia pool theo dependency/workload. Test nên tạo tình huống một nhóm request chiếm hết capacity của chính nó, rồi xác minh nhóm khác vẫn có thể hoạt động.

Ví dụ, hệ thống dùng pool riêng cho recommendation và checkout:

```mermaid
flowchart TD
    App[Application] --> RB[Recommendation bulkhead]
    App --> CB[Checkout bulkhead]
    RB --> Slow[Slow recommendation]
    CB --> Pay[Payment service]
```

Kịch bản kiểm thử:

1. Cấu hình recommendation bulkhead chỉ cho phép một lời gọi đồng thời.
2. Giữ lời gọi đầu tiên chưa hoàn tất để chiếm permit.
3. Gửi lời gọi recommendation thứ hai và xác minh bị từ chối/chờ theo chính sách.
4. Gửi một thao tác checkout qua bulkhead riêng.
5. Xác minh checkout vẫn hoàn tất trong giới hạn dù recommendation đang bị chặn.
6. Giải phóng lời gọi đầu tiên và xác minh permit được trả lại.

Ngoài kết quả nghiệp vụ, kiểm tra active count, queue depth, rejection count và việc permit/connection được giải phóng sau exception hoặc cancellation. Test cũng cần phát hiện resource leak nếu một nhánh lỗi bỏ quên thao tác release.

## 11. Kiểm thử fallback và graceful degradation

Fallback chỉ đúng khi kết quả thay thế giữ được ngữ nghĩa an toàn. Ví dụ, nếu recommendation lỗi, có thể hiển thị trang mà không có gợi ý. Nhưng nếu payment provider không phản hồi, không thể tự coi giao dịch là thành công.

| Dependency | Fallback có thể phù hợp | Fallback nguy hiểm |
|---|---|---|
| Recommendation | Danh sách gợi ý rỗng hoặc cache gần nhất | Tự tạo sản phẩm giả và hiển thị như dữ liệu thật |
| Currency display rate | Hiển thị giá gốc hoặc báo chưa có tỷ giá | Dùng tỷ giá cũ không giới hạn mà không thông báo |
| Payment | Giữ trạng thái pending/unknown và cho phép đối soát | Báo paid khi chưa có xác nhận |
| Inventory | Báo chưa thể xác nhận hoặc đưa vào quy trình kiểm tra | Giả định còn hàng và xác nhận đơn chắc chắn |
| Analytics | Ghi event vào queue để xử lý sau | Chặn checkout cho đến khi analytics hoạt động |

Test nên xác minh fallback được kích hoạt đúng lỗi, không che giấu lỗi không liên quan và không tạo side effect không được phép. Cũng cần kiểm tra metric/log ghi nhận fallback để vận hành biết hệ thống đang ở chế độ suy giảm.

## 12. Kiểm thử dependency không sẵn sàng khi khởi động

Dependency có thể không truy cập được khi ứng dụng khởi động. Cần phân biệt:

- **Cấu hình không hợp lệ:** URL sai, timeout không dương, thiếu credential reference. Đây là lỗi cần phát hiện sớm và thường nên ngăn ứng dụng khởi tạo.
- **Dependency tạm thời không sẵn sàng:** database hoặc API đang khởi động/bảo trì. Ứng dụng có thể retry có giới hạn hoặc chưa nhận traffic cho đến khi readiness đạt.
- **Dependency tùy chọn:** chức năng phụ trợ không có cũng không ngăn phần cốt lõi hoạt động.

Không nên gọi mạng vô hạn trong constructor. Hãy kiểm tra cấu hình ở giai đoạn tạo object và kiểm tra khả năng kết nối qua startup check/readiness probe có timeout và chính sách rõ ràng.

Test cần xác minh:

- Cấu hình sai làm startup fail với thông báo có ích.
- Dependency bắt buộc chưa sẵn sàng khiến ứng dụng không báo readiness hoặc xử lý theo chính sách retry đã định.
- Dependency tùy chọn lỗi không ngăn các chức năng cốt lõi.
- Khi dependency phục hồi, readiness được cập nhật và ứng dụng bắt đầu xử lý bình thường.
- Shutdown/cleanup vẫn giải phóng tài nguyên nếu startup thất bại giữa chừng.

## 13. Dùng stub server và fault injection cho integration test

Fake trong unit test kiểm soát logic của caller, nhưng không kiểm tra đầy đủ HTTP client, serialization, DNS, TLS, timeout socket hoặc mapping status code. Integration test có thể dùng stub server hoặc proxy thử nghiệm để tạo response thực tế.

Các kịch bản có thể cấu hình:

- Trả HTTP 200 với response hợp lệ.
- Trả 4xx hoặc 5xx.
- Trì hoãn response lâu hơn timeout.
- Đóng kết nối trước khi gửi body.
- Gửi body không hợp lệ hoặc bị cắt giữa chừng.
- Trả 429 kèm `Retry-After`.
- Trả response thành công sau khi client đã timeout để kiểm tra xử lý kết quả đến muộn.

Fault injection ở tầng mạng có thể mô phỏng packet loss, latency, connection reset hoặc DNS failure. Chỉ chạy các kịch bản này trong môi trường test/staging hoặc phạm vi được kiểm soát. Không nên tạo lỗi mạng trên dependency production thật nếu chưa có kế hoạch vận hành và quyền phù hợp.

## 14. Kiểm thử phục hồi sau khi dependency hoạt động trở lại

Một hệ thống không chỉ cần thất bại an toàn mà còn phải phục hồi đúng. Khi dependency trở lại, cần tránh hai thái cực: tiếp tục từ chối mọi request dù dependency đã khỏe, hoặc gửi một đợt retry dồn dập làm dependency quá tải lần nữa.

Test phục hồi nên xác minh:

- Circuit breaker chuyển từ open sang half-open và closed đúng điều kiện.
- Retry queue được xử lý theo tốc độ giới hạn.
- Backoff/jitter không làm toàn bộ consumer retry cùng lúc.
- Request mới có thể thành công sau khi dependency phục hồi.
- Những request trước đó có trạng thái không xác định được đối soát hoặc truy vấn lại an toàn.
- Không gửi side effect trùng lặp khi replay backlog.
- Pool, permit, connection và queue trở về mức bình thường.

Nếu hệ thống có dead-letter queue, cần kiểm tra quy trình redrive: message được xác minh, xử lý lại có kiểm soát và không bỏ qua lỗi dữ liệu vĩnh viễn.

## 15. Kiểm thử lỗi không làm ảnh hưởng chức năng không liên quan

Đây là kiểm tra quan trọng để chứng minh failure isolation. Nếu recommendation bị chậm, checkout vẫn phải hoàn tất. Nếu báo cáo làm đầy pool của nó, đăng nhập hoặc thanh toán không nên bị chặn bởi pool đó.

Một test có thể tổ chức như sau:

1. Dùng fake recommendation giữ lời gọi ở trạng thái pending.
2. Gửi request tải trang sản phẩm để chiếm capacity của recommendation bulkhead.
3. Gửi request checkout không phụ thuộc recommendation.
4. Xác minh checkout trả kết quả trong deadline và không chờ recommendation.
5. Xác minh recommendation request được timeout/fallback theo chính sách.
6. Giải phóng fake và xác minh tài nguyên được trả lại.

Test này không chỉ chứng minh fallback hoạt động mà còn chứng minh ranh giới tài nguyên thực sự cô lập hai workload.

## 16. Test matrix cho dependency failure

Một ma trận giúp tránh chỉ kiểm tra một vài trường hợp dễ gặp:

| Trạng thái dependency | Kết quả mong đợi | Kiểm tra bổ sung |
|---|---|---|
| Nhanh và thành công | Luồng bình thường hoàn tất | Kết quả và side effect đúng |
| Chậm nhưng trong deadline | Có thể hoàn tất hoặc dùng fallback theo ngưỡng | Không vượt deadline tổng thể |
| Chậm quá timeout | Caller kết thúc có kiểm soát | Tài nguyên được giải phóng; kết quả muộn không phá trạng thái |
| Lỗi tạm thời rồi thành công | Retry trong giới hạn | Backoff, số lần gọi và idempotency |
| Lỗi liên tục | Circuit mở hoặc trả lỗi nhanh | Không tạo retry storm |
| Lỗi nghiệp vụ | Trả kết quả nghiệp vụ | Không retry như lỗi hạ tầng |
| Không thể kết nối | Fail fast hoặc readiness false | Thông báo và metric chính xác |
| Quá tải | Backpressure/rejection | Queue/pool không tăng vô hạn |
| Phục hồi | Hệ thống trở lại bình thường | Probe, backlog và side effect không trùng |
| Một dependency lỗi, dependency khác khỏe | Chức năng độc lập tiếp tục | Bulkhead và tài nguyên riêng hoạt động |

Không phải mọi service cần tất cả test ở cùng một mức. Hãy chọn theo mức độ quan trọng, tác dụng phụ, SLO và hậu quả khi lỗi.

## 17. Chọn đúng mức kiểm thử

| Mức kiểm thử | Dùng để xác minh | Ví dụ phù hợp |
|---|---|---|
| Unit test | Logic phân loại lỗi, fallback, retry policy và trạng thái | Fake gateway trả timeout/5xx/4xx theo kịch bản |
| Contract test | Adapter và implementation tuân thủ hợp đồng | Mapping lỗi provider sang lỗi ứng dụng |
| Integration test | HTTP client, serialization, timeout và kết nối thật trong môi trường test | Stub server trả chậm hoặc ngắt kết nối |
| Component test | Service cùng resilience layer và resource pool | Circuit breaker, bulkhead, queue và fallback phối hợp |
| Load/saturation test | Hệ thống chịu tải và giữ giới hạn tài nguyên | Tăng concurrency đến khi bulkhead từ chối theo capacity |
| Fault-injection/chaos test | Failure boundary trong môi trường gần thực tế | Tắt một dependency test và quan sát các chức năng khác |

Unit test nên chiếm phần lớn vì nhanh và ổn định. Integration/fault-injection test ít hơn nhưng kiểm tra những điều fake không thể chứng minh, đặc biệt là hành vi mạng và cấu hình runtime.

## 18. Tránh test không ổn định và assertion thiếu ý nghĩa

Một số lỗi thường gặp khi kiểm thử dependency failure:

- Dùng sleep dài và kỳ vọng timing chính xác, khiến test flaky trên máy CI.
- Dùng mạng internet hoặc dịch vụ bên ngoài thật cho unit test.
- Chỉ assert exception mà không kiểm tra số lần gọi, deadline, trạng thái và resource cleanup.
- Retry test không kiểm soát jitter hoặc clock nên kết quả khó lặp lại.
- Test fallback nhưng không kiểm tra fallback có đúng ngữ nghĩa nghiệp vụ.
- Mock sâu implementation nội bộ thay vì kiểm thử qua port/hợp đồng.
- Chạy fault injection trên môi trường dùng chung mà không giới hạn phạm vi.
- Không reset fake, clock, circuit state hoặc queue giữa các test.

Để test đáng tin cậy:

- Inject clock, scheduler và policy thay vì hard-code thời gian.
- Dùng future/latch hoặc stub server có điều khiển thay cho sleep dài.
- Assert các điều quan sát được từ hợp đồng.
- Dọn tài nguyên trong `finally`/lifecycle hook.
- Tách test unit nhanh khỏi test integration cần container hoặc mạng.
- Đặt giới hạn thời gian cho chính test để lỗi treo không làm kẹt cả pipeline.

## 19. Ví dụ tổng hợp: checkout khi inventory chậm hoặc không sẵn sàng

Giả sử checkout cần xác nhận tồn kho trước khi thu tiền. Chính sách là:

- Inventory phản hồi trong deadline và xác nhận giữ hàng: tiếp tục thanh toán.
- Inventory báo không đủ hàng: trả kết quả nghiệp vụ, không retry.
- Inventory tạm thời không sẵn sàng: retry tối đa theo budget; nếu vẫn thất bại, trả trạng thái chưa thể xác nhận.
- Timeout sau khi gửi yêu cầu giữ hàng: dùng cùng idempotency key hoặc tra cứu reservation để tránh giữ trùng.
- Recommendation lỗi: bỏ qua gợi ý; không ảnh hưởng checkout.

Test nên xác minh từng nhánh và trạng thái cuối của đơn. Đặc biệt, không được thu tiền nếu chưa có kết quả giữ hàng hợp lệ; cũng không được giả định reservation thất bại chỉ vì response timeout.

```mermaid
flowchart TD
    Start[Checkout request] --> Inv[Call Inventory with deadline]
    Inv -->|Reserved| Pay[Continue payment]
    Inv -->|Insufficient stock| Reject[Return business rejection]
    Inv -->|Transient failure| Retry{Retry budget left?}
    Retry -->|Yes| Inv
    Retry -->|No| Pending[Return unavailable / pending]
    Inv -->|Timeout unknown| Reconcile[Lookup by idempotency key]
    Reconcile --> Pay
    Reconcile --> Pending
```

Trong test, dùng fake inventory để tạo lần lượt các kết quả, fake payment để xác minh payment chỉ được gọi khi reservation đã được xác nhận, và kiểm tra trạng thái đơn sau mỗi tình huống. Với HTTP adapter, bổ sung integration test để xác minh timeout và mapping status code thực tế.

## 20. Quy trình xây dựng bộ kiểm thử dependency failure

Khi một thành phần phụ thuộc vào API, database, broker hoặc dịch vụ khác, hãy thực hiện:

1. **Xác định dependency và hợp đồng.** Liệt kê kết quả thành công, lỗi nghiệp vụ, lỗi tạm thời, timeout và trạng thái không xác định.
2. **Xác định failure impact.** Caller giữ tài nguyên nào, side effect nào có thể đã xảy ra và chức năng nào không liên quan cần tiếp tục.
3. **Tạo seam kiểm thử.** Inject port/client; chuẩn bị fake có thể điều khiển kết quả, độ trễ và số lần gọi.
4. **Kiểm thử timeout/deadline.** Xác minh giới hạn thời gian, cancellation và cleanup.
5. **Kiểm thử retry/idempotency.** Xác minh lỗi nào retry, số lần, backoff và không tạo side effect trùng.
6. **Kiểm thử circuit/bulkhead/backpressure.** Xác minh lời gọi bị chặn đúng lúc và tài nguyên của workload khác vẫn còn.
7. **Kiểm thử fallback và trạng thái nghiệp vụ.** Không báo thành công giả hoặc làm mất trạng thái chưa xác định.
8. **Kiểm thử phục hồi.** Dependency hoạt động lại thì circuit, queue và request mới trở lại bình thường.
9. **Kiểm thử adapter bằng stub/fault injection.** Xác minh HTTP, serialization, network timeout và lỗi thực tế.
10. **Theo dõi trong vận hành.** Đối chiếu test với metric latency, retry, saturation, circuit state và consumer lag.

Hãy ưu tiên test cho dependency có ảnh hưởng lớn, side effect khó đảo ngược hoặc nằm trên đường đi cốt lõi. Với chức năng bổ trợ, cần chứng minh lỗi được bỏ qua hoặc suy giảm có kiểm soát. Với chức năng bắt buộc, cần chứng minh hệ thống dừng an toàn và có thể phục hồi.

## Ghi nhớ

Kiểm thử dependency chậm, lỗi hoặc không sẵn sàng phải xác minh hành vi của cả ranh giới cộng tác, không chỉ xác nhận một exception. Dùng dependency injection để thay implementation bằng fake có thể điều khiển, kiểm thử timeout/deadline, phân loại lỗi, retry có giới hạn, idempotency, circuit breaker, bulkhead, backpressure và fallback. Kiểm tra cả trạng thái nghiệp vụ, side effect, tài nguyên được giải phóng, chức năng không liên quan và khả năng phục hồi. Unit test nên điều khiển clock/future thay vì dựa vào sleep; integration test dùng stub server hoặc fault injection để xác minh client và mạng thật trong môi trường kiểm soát. Một bộ test tốt chứng minh lỗi dependency được giới hạn trong failure boundary đã thiết kế và hệ thống trở lại hoạt động an toàn khi dependency phục hồi.
