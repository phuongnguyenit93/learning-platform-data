# Kiểm chứng ngoại lệ, trạng thái và tác dụng phụ khi chuẩn hóa giao diện

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện **Inconsistent Interfaces (giao diện thiếu thống nhất)** khi các thành phần cung cấp chức năng tương tự nhưng có tên, tham số, giá trị trả về, quy tắc lỗi hoặc tác dụng phụ khó đoán.
- Phân biệt **khác biệt cú pháp** với **khác biệt ngữ nghĩa**: hai API cùng trả `true` hoặc `SUCCESS` chưa chắc cùng cam kết một kết quả.
- Kiểm chứng ba chiều dễ gây hồi quy khi chuẩn hóa: **ngoại lệ và lỗi (exceptions/errors)**, **trạng thái và vòng đời (states/lifecycle)**, **tác dụng phụ và thời điểm thực hiện (side effects/timing)**.
- Xây dựng hợp đồng chung có ý nghĩa, sử dụng **Adapter/Anti-Corruption Layer** khi thích hợp và không che giấu trạng thái `PENDING` hoặc kết quả chưa xác định.
- Viết **characterization test, contract test, state-transition test và interaction test** cho dữ liệu sai, timeout, retry, idempotency và callback.
- Lựa chọn **Rename Method, Change Function Declaration, Introduce Parameter Object, Extract Interface, Adapter, Move Method hoặc giữ riêng giao diện** theo bằng chứng; tránh chuẩn hóa chỉ để mọi API “trông giống nhau”.
- Biết cách dừng: caller dễ hiểu hợp đồng, trạng thái được mô hình hóa trung thực, lỗi được phân loại đúng và tác dụng phụ không bị âm thầm đổi.

## 1. Giao diện thiếu thống nhất là gì?

Một hệ thống có thể cung cấp cùng một nhu cầu nghiệp vụ qua nhiều API nhưng mỗi API dùng quy ước khác nhau:

```java
boolean submitShipment(ShipmentOrder order);     // true nghĩa là gì?
String createTracking(ShipmentOrder order);      // Có chắc đã giao hàng?
String enqueueShipment(ShipmentOrder order);     // Trả tracking hay job ID?
void scheduleDispatch(ShipmentOrder order);      // Lỗi báo bằng cách nào?
```

Chỉ nhìn chữ ký đã thấy caller phải đoán:

- `submitShipment` trả `true` khi yêu cầu **được nhận**, khi **tạo vận đơn**, hay khi **hàng đã giao**?
- `createTracking` trả mã có thể sử dụng ngay hay chỉ là mã tra cứu một tác vụ bất đồng bộ?
- `enqueueShipment` có tác dụng phụ tạo lệnh vận chuyển ngay hay chỉ thêm vào hàng đợi nội bộ?
- `scheduleDispatch` ném ngoại lệ, ghi log, bỏ qua lỗi hay trả kết quả qua callback?

**Inconsistent Interfaces** là code smell khi sự khác biệt này buộc caller ghi logic đặc thù tại nhiều nơi, làm việc thay thế implementation và kiểm chứng hành vi khó khăn.

Tuy nhiên, **không phải mọi giao diện khác nhau đều cần có cùng chữ ký**. Nếu hai thao tác thực sự khác nghĩa hoặc khác vòng đời, ép chúng vào một API chung có thể nguy hiểm hơn giữ riêng.

> **Nguyên tắc chính:** chuẩn hóa phải dựa trên **hợp đồng quan sát được**, không chỉ trên tên phương thức, số lượng tham số hay kiểu trả về.

Trong module Code Smell, mục tiêu là xác định rủi ro về trách nhiệm và khả năng bảo trì, dùng ngữ cảnh, test, lịch sử và chỉ số để kiểm chứng trước khi refactor.

## 2. Ba chiều đặc biệt dễ bị thay đổi khi chuẩn hóa

### 2.1. Ngoại lệ và lỗi

Một API có thể:

- Ném `IllegalArgumentException` khi input sai.
- Ném ngoại lệ chuyên biệt khi nhà cung cấp từ chối dứt khoát.
- Trả một kết quả `REJECTED` thay vì ném ngoại lệ.
- Ném timeout dù yêu cầu **có thể đã được xử lý**.
- Trả mã lỗi trong body với HTTP 200.
- Tự retry một số lỗi trước khi trả kết quả.

Chuyển tất cả về `false` hoặc `null` sẽ làm mất khác biệt giữa **từ chối chắc chắn**, **tạm thời không khả dụng** và **chưa biết đã thực hiện hay chưa**.

### 2.2. Trạng thái và vòng đời

Các trạng thái có thể có ngữ nghĩa khác nhau:

- `VALIDATED`: input đã được kiểm tra.
- `ACCEPTED` hoặc `QUEUED`: yêu cầu đã được tiếp nhận để xử lý sau.
- `CONFIRMED` hoặc `LABEL_READY`: có vận đơn đã được tạo.
- `REJECTED`: nhà cung cấp từ chối yêu cầu.
- `UNKNOWN_OUTCOME`: chưa xác định được kết quả vì lỗi truyền thông.

**ACCEPTED không phải CONFIRMED.** Và có mã vận đơn **không đồng nghĩa hàng đã được giao**.

Nếu interface chung chỉ có `boolean success`, caller có thể thực hiện bước tiếp theo quá sớm.

### 2.3. Tác dụng phụ và thời điểm

Một lời gọi có thể:

- Tạo vận đơn tại nhà cung cấp.
- Giữ chỗ hoặc trừ hạn mức.
- Tạo một job để xử lý bất đồng bộ.
- Phát sự kiện, ghi audit hoặc gửi email.
- Phát sinh cước phí tại thời điểm khác nhau.
- Có khả năng được gửi lại hoặc callback lặp.

Khi chuẩn hóa, không được vô tình thay đổi **số lần gọi**, **thứ tự**, **thời điểm**, **cơ chế retry** hoặc **quyền thực thi side effect**.

## 3. Bảng kiểm tra hợp đồng trước khi sửa chữ ký

| Chiều hợp đồng | Câu hỏi cần trả lời | Ví dụ về nguy cơ khi chuẩn hóa |
| --- | --- | --- |
| Tên và đầu vào | Cùng đơn vị, định dạng, trường bắt buộc không? | Một API dùng gram, API khác dùng kg; thiếu quy đổi |
| Giá trị trả về | Mã trả về đại diện sự kiện nào? | Job ID bị coi là tracking ID |
| Trạng thái | Hoàn tất đồng bộ hay chỉ được xếp hàng? | `PENDING` bị gộp thành `SUCCESS` |
| Dữ liệu không hợp lệ | Báo lỗi lúc nào, kiểu gì? | Đổi lỗi parse thành lỗi bên thứ ba |
| Từ chối chắc chắn | Có thể retry không? | Retry yêu cầu đã bị từ chối vĩnh viễn |
| Timeout | Có thể đã tạo vận đơn chưa? | Tự gọi lại và tạo hai vận đơn |
| Tác dụng phụ | Tạo/chốt/hủy gì, ở thời điểm nào? | Gửi thông báo khi mới được tiếp nhận |
| Idempotency | Key có được nhà cung cấp hỗ trợ không? | Tin rằng chỉ truyền key là đủ chống lặp |
| Callback | Có thể trễ, lặp, mất thứ tự không? | `CONFIRMED` bị ghi đè lại bằng `PENDING` |
| Lỗi API | Kiểu Java, HTTP status và error code nào? | Giữ chữ ký nhưng thay lỗi consumer dựa vào |
| Transaction | Điểm commit nằm ở đâu? | Lưu DB thành công nhưng gọi API ngoài thất bại |
| Version | API cũ và mới cần sống song song không? | Xóa cách gọi đang có consumer ngoài |
| Observability | Log/metric/audit có còn đúng không? | Mất dấu kết quả chưa xác định |

**Không có quy tắc rằng tất cả giao diện phải phát cùng loại exception hoặc cùng state.** Chỉ chuẩn hóa những khía cạnh thật sự thuộc **một hợp đồng chung**.

## 4. Ví dụ xuyên suốt: hai nhà vận chuyển không có cùng thời điểm hoàn tất

Giả sử nền tảng đang tích hợp hai nhà vận chuyển **hư cấu**:

**Carrier A — đồng bộ:** lời gọi tạo nhãn vận chuyển, và khi thành công trả về một **tracking ID có hiệu lực**. Nếu lỗi sau khi gửi yêu cầu nhưng trước khi nhận phản hồi, kết quả có thể **chưa xác định**.

**Carrier B — bất đồng bộ:** lời gọi chỉ **đưa yêu cầu vào hàng đợi** và trả về một **submission ID**. Mã vận đơn chỉ xuất hiện ở callback hoặc truy vấn trạng thái sau đó.

Giả định phục vụ bài:

- Một đơn gửi có `orderId`, `destinationCode` và `idempotencyKey`.
- Những giá trị này đều là chuỗi không rỗng.
- Carrier A có thể trả tracking ID, từ chối chắc chắn hoặc timeout không rõ kết quả.
- Carrier B có thể trả `ACCEPTED` kèm submission ID hoặc `DECLINED` kèm reason; trạng thái khác phải được xử lý rõ.
- Cả hai có thể có tác dụng phụ ở hệ thống nhà vận chuyển.
- Không có kết quả nào mặc định chứng minh **đã giao hàng**, **đã thanh toán cước**, hoặc **đã trừ tồn kho**.

**Giả định đặc biệt về retry:** trong bài, việc truyền `idempotencyKey` là một phần hợp đồng ứng dụng, nhưng **không tự chứng minh nhà cung cấp hỗ trợ deduplication đúng**. Khả năng retry an toàn phải được xác minh bằng tài liệu và kiểm thử tích hợp của từng nhà cung cấp.

Đây là tình huống giả định để học chuẩn hóa, không phải thông tin về một dịch vụ vận chuyển thật.

## 5. Trước refactoring: giao diện và ý nghĩa bị phân tán

Hai SDK hư cấu:

```java
interface CarrierAClient {
    // Thành công: trả tracking ID đã tạo.
    String createLabel(
        String orderId,
        String destinationCode,
        String requestKey
    );
}

record CarrierBResponse(
    String state,
    String reference,
    String reasonCode
) {}

interface CarrierBClient {
    // ACCEPTED: reference là submission ID, chưa có tracking.
    // DECLINED: reasonCode là mã từ chối.
    CarrierBResponse enqueue(
        String orderId,
        String destinationCode,
        String requestKey
    );
}
```

Một service thiếu ranh giới chung có thể viết:

```java
boolean submitToCarrierA(CarrierAClient carrier, ShipmentCommand cmd) {
    String tracking = carrier.createLabel(
        cmd.orderId(), cmd.destinationCode(), cmd.idempotencyKey()
    );
    return tracking != null;
}

boolean submitToCarrierB(CarrierBClient carrier, ShipmentCommand cmd) {
    CarrierBResponse ack = carrier.enqueue(
        cmd.orderId(), cmd.destinationCode(), cmd.idempotencyKey()
    );
    return "ACCEPTED".equals(ack.state());
}
```

Đoạn này có một vấn đề **ngữ nghĩa**, không chỉ tên phương thức:

- Carrier A trả `true` khi đã có tracking ID.
- Carrier B trả `true` khi request **mới được nhận**.
- Caller nhận cùng `boolean` nhưng không biết nên tạo phiếu xuất kho ngay hay đợi callback.

Nếu caller làm:

```java
if (submitShipment(order)) {
    warehouse.releaseParcel(order.id());
}
```

thì đối với Carrier B có thể **giải phóng hàng quá sớm**. Điều này đặc biệt nguy hiểm nếu `releaseParcel` có side effect không dễ hoàn tác.

### 5.1. Dùng cùng tên `submit` vẫn không đủ

Có thể sửa tên hai hàm thành `submit(...)` và dùng chung `boolean`. Nhưng nếu `true` vẫn có hai ý nghĩa khác nhau, giao diện chỉ **trông đồng nhất** mà hợp đồng vẫn thiếu nhất quán.

### 5.2. Nhánh default có thể che trạng thái lạ

Ví dụ:

```java
return "ACCEPTED".equals(ack.state())
    ? SubmissionState.CONFIRMED
    : SubmissionState.REJECTED;
```

Ở đây `ACCEPTED` bị hiểu sai là `CONFIRMED`; mọi trạng thái mới như `PROCESSING` hoặc `RATE_LIMITED` bị gộp thành `REJECTED`. Một lỗi mapping như vậy có thể khiến hệ thống bỏ qua callback hoặc retry sai.

### 5.3. Tự bắt mọi exception cũng không an toàn

```java
try {
    carrier.createLabel(orderId, destination, requestKey);
    return true;
} catch (Exception ex) {
    return false;
}
```

Nếu exception là **timeout sau khi carrier đã nhận request**, `false` không có nghĩa “chưa tạo vận đơn”. Tự gửi lại với key mới có thể gây **hai vận đơn cho một đơn hàng**.

Cần một mô hình trung thực về **kết quả đã biết và chưa biết**, thay vì ép mọi failure vào một bit.

## 6. Thiết kế hợp đồng chung từ ngữ nghĩa, không từ SDK

Một hợp đồng chung có thể là:

```java
interface ShipmentGateway {
    SubmissionResult submit(ShipmentCommand command);
}
```

Nhưng `SubmissionResult` phải biểu diễn được ít nhất ba loại kết quả nghiệp vụ:

1. **Confirmed:** nhà cung cấp xác nhận đã có mã vận đơn.
2. **Pending:** nhà cung cấp đã tiếp nhận yêu cầu, đang chờ kết quả cuối.
3. **Rejected:** nhà cung cấp từ chối dứt khoát theo phản hồi đáng tin cậy.

Ngoài ra, những trường hợp **không biết kết quả do timeout** hoặc **nhà cung cấp trả trạng thái ngoài hợp đồng** phải có đường xử lý khác; đừng tự xem là Rejected.

### 6.1. Đầu vào có kiểu và bất biến cơ bản

Ví dụ Java 17:

```java
import java.util.Objects;

record ShipmentCommand(
    String orderId,
    String destinationCode,
    String idempotencyKey
) {
    ShipmentCommand {
        orderId = requireText(orderId, "orderId");
        destinationCode = requireText(
            destinationCode, "destinationCode"
        );
        idempotencyKey = requireText(
            idempotencyKey, "idempotencyKey"
        );
    }

    static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " must not be blank"
            );
        }
        return value;
    }
}
```

`ShipmentCommand` bảo vệ những điều kiện đúng **cho mọi loại nhà vận chuyển trong ví dụ**. Nếu mã đích cần quy tắc đặc thù từng vendor, adapter có thể chuyển đổi riêng; không nên nhồi toàn bộ định dạng vendor vào một domain command.

### 6.2. Kết quả là một tập biến thể có tên

```java
sealed interface SubmissionResult
    permits Confirmed, Pending, Rejected {}

record Confirmed(String trackingId)
    implements SubmissionResult {
    Confirmed {
        trackingId = ShipmentCommand.requireText(
            trackingId, "trackingId"
        );
    }
}

record Pending(String submissionId)
    implements SubmissionResult {
    Pending {
        submissionId = ShipmentCommand.requireText(
            submissionId, "submissionId"
        );
    }
}

record Rejected(String reasonCode)
    implements SubmissionResult {
    Rejected {
        reasonCode = ShipmentCommand.requireText(
            reasonCode, "reasonCode"
        );
    }
}
```

**Vì sao dùng biến thể thay cho một record với nhiều field nullable?**

Một record kiểu `(boolean success, String trackingId, String jobId, String error)` có thể cho phép những tổ hợp vô nghĩa: success nhưng có error; pending nhưng tracking ID; rejected nhưng không có reason. Các biến thể làm rõ dữ liệu **chỉ hợp lệ ở trạng thái tương ứng**.

Trong Java 17, `sealed interface` và `record` diễn đạt tập biến thể hữu hạn khá gọn. Không bắt buộc phải dùng các cấu trúc này nếu codebase có phiên bản Java khác; cùng hợp đồng có thể được biểu diễn bằng các class thông thường.

### 6.3. Kết quả chưa biết không phải một sự từ chối

Trong bài, `OutcomeUnknownException` biểu thị lỗi truyền thông khiến **chưa thể khẳng định request đã được áp dụng hay chưa**.

```java
final class OutcomeUnknownException extends RuntimeException {
    OutcomeUnknownException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class DependencyUnavailableException
    extends RuntimeException {
    DependencyUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class UnexpectedProviderStateException
    extends RuntimeException {
    UnexpectedProviderStateException(String message) {
        super(message);
    }
}
```

Đây là một **lựa chọn thiết kế minh họa**: exception biểu thị lỗi ở ranh giới kỹ thuật hoặc trạng thái chưa thể phân loại. Một hệ thống thực có thể biểu diễn `UNKNOWN_OUTCOME` như một biến thể kết quả, nhưng dù chọn cách nào cũng phải **không đồng nhất nó với REJECTED**.

Không tự động retry `OutcomeUnknownException` nếu chưa có cơ chế xác minh trạng thái và idempotency theo nhà cung cấp.

## 7. Adapter Carrier A: đồng bộ và trả tracking ID

Để minh họa, đặt các ngoại lệ SDK hư cấu có phân loại rõ:

```java
final class CarrierARejectedException
    extends RuntimeException {
    private final String reasonCode;

    CarrierARejectedException(String reasonCode) {
        super(reasonCode);
        this.reasonCode = reasonCode;
    }

    String reasonCode() {
        return reasonCode;
    }
}

final class CarrierATimeoutException extends RuntimeException {
    CarrierATimeoutException() {
        super("Carrier A timeout");
    }
}

final class CarrierARateLimitedException extends RuntimeException {
    CarrierARateLimitedException() {
        super("Carrier A rate limited");
    }
}
```

Giả định nghiệp vụ của ví dụ: `CarrierARejectedException` là **từ chối dứt khoát**; `CarrierARateLimitedException` được vendor bảo đảm rằng request **chưa được nhận để thực thi**; `CarrierATimeoutException` thì **không có bảo đảm như vậy**.

Nếu tài liệu thực tế không đưa ra bảo đảm tương ứng, adapter không được tự gán “retryable” hoặc “no side effect” chỉ từ tên exception.

```java
import java.util.Objects;

final class CarrierAAdapter implements ShipmentGateway {
    private final CarrierAClient client;

    CarrierAAdapter(CarrierAClient client) {
        this.client = Objects.requireNonNull(client, "client");
    }

    @Override
    public SubmissionResult submit(ShipmentCommand cmd) {
        Objects.requireNonNull(cmd, "cmd");

        try {
            String trackingId = client.createLabel(
                cmd.orderId(),
                cmd.destinationCode(),
                cmd.idempotencyKey()
            );
            return new Confirmed(trackingId);
        } catch (CarrierARejectedException ex) {
            return new Rejected(ex.reasonCode());
        } catch (CarrierATimeoutException ex) {
            throw new OutcomeUnknownException(
                "Carrier A result not confirmed", ex
            );
        } catch (CarrierARateLimitedException ex) {
            throw new DependencyUnavailableException(
                "Carrier A rejected request before acceptance",
                ex
            );
        }
    }
}
```

Đọc theo hợp đồng:

- Trả tracking ID hợp lệ → `Confirmed`.
- Từ chối có mã lý do → `Rejected`.
- Timeout → `OutcomeUnknownException`; **không kết luận chưa có vận đơn**.
- Rate limit được vendor xác nhận trước khi chấp nhận → báo dependency unavailable, để tầng điều phối quyết định retry theo chính sách.
- Mã tracking null/trống sẽ bị `Confirmed` từ chối bằng `IllegalArgumentException`, không tạo một “success không có mã”.

**Không bắt mọi `RuntimeException` rồi biến thành `Rejected`.** Làm vậy sẽ che cả lỗi lập trình, lỗi bất biến và hành vi SDK mới chưa hiểu.

## 8. Adapter Carrier B: tiếp nhận bất đồng bộ

Carrier B trả một acknowledgement với mã trạng thái:

```java
final class CarrierBTimeoutException extends RuntimeException {
    CarrierBTimeoutException() {
        super("Carrier B timeout");
    }
}
```

`CarrierBResponse` và `CarrierBClient` đã được định nghĩa ở mục 5. Adapter mới:

```java
import java.util.Objects;

final class CarrierBAdapter implements ShipmentGateway {
    private final CarrierBClient client;

    CarrierBAdapter(CarrierBClient client) {
        this.client = Objects.requireNonNull(client, "client");
    }

    @Override
    public SubmissionResult submit(ShipmentCommand cmd) {
        Objects.requireNonNull(cmd, "cmd");

        final CarrierBResponse response;
        try {
            response = client.enqueue(
                cmd.orderId(),
                cmd.destinationCode(),
                cmd.idempotencyKey()
            );
        } catch (CarrierBTimeoutException ex) {
            throw new OutcomeUnknownException(
                "Carrier B submission result unknown", ex
            );
        }

        if (response == null || response.state() == null) {
            throw new UnexpectedProviderStateException(
                "Carrier B omitted acknowledgement state"
            );
        }

        return switch (response.state()) {
            case "ACCEPTED" ->
                new Pending(response.reference());

            case "DECLINED" ->
                new Rejected(response.reasonCode());

            default ->
                throw new UnexpectedProviderStateException(
                    "Unsupported Carrier B state: "
                        + response.state()
                );
        };
    }
}
```

Ở đây:

- `ACCEPTED` → `Pending`, không phải `Confirmed`.
- `DECLINED` → `Rejected` **theo hợp đồng giả định rằng DECLINED là cuối cùng và request chưa tạo vận đơn**.
- State lạ → lỗi riêng, không biến thành một trạng thái “bình thường”.
- `response.reference()` phải là submission ID hợp lệ ở nhánh ACCEPTED; `reasonCode()` phải có giá trị ở nhánh DECLINED.
- Timeout vẫn có khả năng yêu cầu đã được xếp hàng; không khẳng định `Rejected`.

**Một điểm cần làm rõ khi tích hợp thật:** `ACCEPTED` có thể là chấp nhận về mặt giao thức chứ không phải nghiệp vụ, và có thể hết hạn. Hãy đọc chính xác tài liệu vendor và callback schema trước khi chốt mapping.

### 8.1. Vì sao không gom mọi trạng thái vào enum duy nhất của vendor?

Trong miền ứng dụng, điều quan trọng là **đã có nhãn vận chuyển có thể dùng chưa**. Carrier B có thể có thêm `QUEUED`, `PROCESSING`, `ASSIGNED`; Carrier A có thể dùng `CREATED` hoặc `READY`.

Không nhất thiết để domain biết mọi trạng thái của mọi SDK. Adapter chuyển sang **khái niệm miền vừa đủ**, giữ các raw state cần chẩn đoán qua logging/metadata an toàn.

Ngược lại, đừng **làm mất khác biệt có ý nghĩa nghiệp vụ**. Nếu `PROCESSING` và `QUEUED` cần cách xử lý timeout khác nhau, mô hình chung có thể cần thêm trạng thái hoặc metadata.

## 9. Sơ đồ trước và sau: sự khác biệt có được giữ lại?

```mermaid
flowchart TD
    subgraph Before["Trước: hai đường tích hợp riêng"]
        A["Checkout / Fulfillment"] --> B["Carrier A API: tracking ID"]
        A --> C["Carrier B API: ACK"]
        B --> D["boolean success?"]
        C --> D
    end
    subgraph After["Sau: cùng hợp đồng miền"]
        E["Ứng dụng"] --> F["ShipmentGateway.submit(command)"]
        F --> G["CarrierAAdapter"]
        F --> H["CarrierBAdapter"]
        G --> I["Confirmed(tracking)"]
        H --> J["Pending(submissionId)"]
        G --> K["Rejected(reason) / Unknown outcome"]
        H --> K
    end
```

Mục tiêu không phải có một giá trị trả về giống nhau mọi trường hợp; mục tiêu là **caller có thể diễn giải kết quả mà không cần biết SDK nào đã được gọi** và vẫn phân biệt những trạng thái mang ý nghĩa khác nhau.

## 10. Trạng thái ứng dụng: `PENDING` không được mở khóa bước tiếp theo

Một cách quản lý trạng thái của lệnh vận chuyển:

| Kết quả | Trạng thái lệnh vận chuyển trong ứng dụng | Có tracking ID dùng được? | Có được ra lệnh lấy hàng? |
| --- | --- | --- | --- |
| Chưa gửi | `NEW` | Không | Không |
| `Pending(submissionId)` | `SUBMISSION_PENDING` | Chưa | Không |
| `Confirmed(trackingId)` | `LABEL_READY` | Có | Có thể, sau các điều kiện khác |
| `Rejected(reasonCode)` | `SUBMISSION_REJECTED` | Không | Không |
| Timeout không rõ kết quả | `OUTCOME_UNRESOLVED` | Chưa biết | Không, cần đối soát |
| Callback xác nhận hợp lệ | `LABEL_READY` | Có | Có thể, sau các điều kiện khác |

**LABEL_READY không có nghĩa SHIPPED hoặc DELIVERED.** Những trạng thái sau đó thuộc vòng đời giao vận khác, không nên bị đồng nhất trong quá trình chuẩn hóa.

### 10.1. Một phép chiếu trạng thái đơn giản

```java
enum ShipmentState {
    NEW,
    SUBMISSION_PENDING,
    LABEL_READY,
    SUBMISSION_REJECTED,
    OUTCOME_UNRESOLVED
}

final class SubmissionStateMapper {
    ShipmentState afterSubmission(SubmissionResult result) {
        if (result instanceof Confirmed) {
            return ShipmentState.LABEL_READY;
        }
        if (result instanceof Pending) {
            return ShipmentState.SUBMISSION_PENDING;
        }
        if (result instanceof Rejected) {
            return ShipmentState.SUBMISSION_REJECTED;
        }
        throw new IllegalStateException(
            "Unknown submission result"
        );
    }

    boolean mayConsiderWarehouseRelease(ShipmentState state) {
        return state == ShipmentState.LABEL_READY;
    }
}
```

Đây là **phép ánh xạ minh họa**, chưa phải state machine đầy đủ, transaction workflow hoặc kiểm tra quyền thực tế. Khi một lần gửi ném `OutcomeUnknownException`, application service cần lưu trạng thái `OUTCOME_UNRESOLVED` **theo cơ chế lưu trữ nhất quán của hệ thống**, chứ không chỉ vứt exception ra ngoài và mất dấu yêu cầu.

### 10.2. Chuyển trạng thái phải có thứ tự

Một luồng Carrier B:

```text
NEW
  -> Gửi request có idempotencyKey
  -> ACCEPTED: SUBMISSION_PENDING
  -> Callback hợp lệ + tracking ID: LABEL_READY
  -> Bước kho vận sau đó, theo điều kiện nghiệp vụ
```

Những sự kiện đến trễ hoặc lặp cần xử lý:

- Callback có thể đến **trước khi ứng dụng lưu xong ACK**.
- Callback có thể được gửi **hai lần**.
- Truy vấn trạng thái có thể trả dữ liệu cũ hơn callback.
- Callback thất bại có thể đến sau một event khác; phải có quy tắc về thứ tự/phiên bản.
- Một callback không xác thực hoặc không gắn được với request có thể là dữ liệu sai, không được tự ghi trạng thái.

**Không cho state quay lùi chỉ vì một bản cập nhật trễ.** Cần thiết kế transition guards, versioning hoặc một nguồn sự thật có thẩm quyền theo hệ thống thật.

## 11. Contract test chung cho hai adapter

Contract test không có nghĩa **mọi provider phải cho cùng kết quả ở mọi trường hợp**. Nó bảo vệ **những cam kết chung** như:

- Lệnh hợp lệ được chuyển với đúng identity và idempotency key.
- Input không hợp lệ bị từ chối trước khi gọi nhà cung cấp.
- Adapter chỉ trả các biến thể kết quả đúng nghĩa.
- Không đưa `Pending` sang `Confirmed`.
- Không biến timeout thành từ chối chắc chắn.
- Không tự retry request không rõ kết quả.
- State lạ không bị âm thầm map vào default.

Những trường hợp chỉ có ở một vendor vẫn cần **adapter-specific tests**.

### 11.1. Test Carrier A với JUnit 5

Các kiểu trong mục 5–8 nằm trong cùng package để test có thể sử dụng.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class CarrierAAdapterTest {
    private final ShipmentCommand command =
        new ShipmentCommand(
            "ORD-101", "VN-SG", "REQ-101"
        );

    @Test
    void successfulCreateReturnsConfirmedTracking() {
        CarrierAClient client =
            (order, destination, key) -> "TRACK-A-101";

        ShipmentGateway gateway = new CarrierAAdapter(client);

        assertEquals(
            new Confirmed("TRACK-A-101"),
            gateway.submit(command)
        );
    }

    @Test
    void forwardsTheSameIdempotencyKey() {
        AtomicReference<String> capturedKey =
            new AtomicReference<>();

        CarrierAClient client = (order, destination, key) -> {
            capturedKey.set(key);
            return "TRACK-A-102";
        };

        new CarrierAAdapter(client).submit(command);

        assertEquals("REQ-101", capturedKey.get());
    }

    @Test
    void definiteRejectionHasItsOwnResult() {
        CarrierAClient client = (order, destination, key) -> {
            throw new CarrierARejectedException(
                "INVALID_ADDRESS"
            );
        };

        assertEquals(
            new Rejected("INVALID_ADDRESS"),
            new CarrierAAdapter(client).submit(command)
        );
    }

    @Test
    void timeoutIsUnknownAndNotSilentlyRetried() {
        AtomicInteger callCount = new AtomicInteger();

        CarrierAClient client = (order, destination, key) -> {
            callCount.incrementAndGet();
            throw new CarrierATimeoutException();
        };

        ShipmentGateway gateway = new CarrierAAdapter(client);

        assertThrows(
            OutcomeUnknownException.class,
            () -> gateway.submit(command)
        );
        assertEquals(1, callCount.get());
    }

    @Test
    void rejectsInvalidCommandBeforeCallingProvider() {
        AtomicInteger callCount = new AtomicInteger();

        CarrierAClient client = (order, destination, key) -> {
            callCount.incrementAndGet();
            return "TRACK";
        };

        assertThrows(
            IllegalArgumentException.class,
            () -> new ShipmentCommand(
                "ORD-101", "", "REQ-101"
            )
        );

        assertEquals(0, callCount.get());
    }
}
```

**Lưu ý về test cuối:** vì constructor của `ShipmentCommand` có validation, input sai không tạo được command. Test chứng minh lỗi bị chặn trước lời gọi vendor trong đường đi đó; nó không chứng minh không có caller khác gửi dữ liệu sai qua reflection hoặc tích hợp ngoài.

### 11.2. Test Carrier B giữ đúng trạng thái bất đồng bộ

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CarrierBAdapterTest {
    private final ShipmentCommand command =
        new ShipmentCommand(
            "ORD-202", "VN-HN", "REQ-202"
        );

    @Test
    void acceptedMeansPendingNotConfirmed() {
        CarrierBClient client =
            (order, destination, key) ->
                new CarrierBResponse(
                    "ACCEPTED", "JOB-B-202", null
                );

        SubmissionResult actual =
            new CarrierBAdapter(client).submit(command);

        assertEquals(new Pending("JOB-B-202"), actual);
        assertFalse(actual instanceof Confirmed);
    }

    @Test
    void declinedMapsToDefiniteRejection() {
        CarrierBClient client =
            (order, destination, key) ->
                new CarrierBResponse(
                    "DECLINED", null, "ADDRESS_UNAVAILABLE"
                );

        assertEquals(
            new Rejected("ADDRESS_UNAVAILABLE"),
            new CarrierBAdapter(client).submit(command)
        );
    }

    @Test
    void unknownStateDoesNotFallThroughToRejection() {
        CarrierBClient client =
            (order, destination, key) ->
                new CarrierBResponse(
                    "PROCESSING_V2", "JOB-B-202", null
                );

        assertThrows(
            UnexpectedProviderStateException.class,
            () -> new CarrierBAdapter(client).submit(command)
        );
    }

    @Test
    void missingAcknowledgementStateIsNotSuccess() {
        CarrierBClient client =
            (order, destination, key) ->
                new CarrierBResponse(
                    null, "JOB-B-202", null
                );

        assertThrows(
            UnexpectedProviderStateException.class,
            () -> new CarrierBAdapter(client).submit(command)
        );
    }

    @Test
    void timeoutDoesNotMeanTheProviderRejectedTheOrder() {
        CarrierBClient client =
            (order, destination, key) -> {
                throw new CarrierBTimeoutException();
            };

        assertThrows(
            OutcomeUnknownException.class,
            () -> new CarrierBAdapter(client).submit(command)
        );
    }
}
```

### 11.3. Test người sử dụng kết quả không hành động quá sớm

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SubmissionStateMapperTest {
    private final SubmissionStateMapper mapper =
        new SubmissionStateMapper();

    @Test
    void pendingMustNotReleaseWarehouseFlow() {
        ShipmentState state = mapper.afterSubmission(
            new Pending("JOB-55")
        );

        assertEquals(
            ShipmentState.SUBMISSION_PENDING, state
        );
        assertFalse(
            mapper.mayConsiderWarehouseRelease(state)
        );
    }

    @Test
    void confirmedCanProceedToOtherBusinessChecks() {
        ShipmentState state = mapper.afterSubmission(
            new Confirmed("TRACK-55")
        );

        assertEquals(ShipmentState.LABEL_READY, state);
        assertTrue(
            mapper.mayConsiderWarehouseRelease(state)
        );
    }

    @Test
    void rejectedDoesNotProceedToWarehouseFlow() {
        ShipmentState state = mapper.afterSubmission(
            new Rejected("INVALID_ADDRESS")
        );

        assertEquals(
            ShipmentState.SUBMISSION_REJECTED, state
        );
        assertFalse(
            mapper.mayConsiderWarehouseRelease(state)
        );
    }
}
```

Test này chỉ bảo vệ **điều kiện cần liên quan đến nhãn vận chuyển**. Ứng dụng thật còn phải kiểm tra thanh toán, tồn kho, quyền tác nghiệp, trạng thái giữ đơn và transaction trước khi thực hiện side effect của kho vận.

## 12. Test nào đặc biệt quan trọng cho ngoại lệ và lỗi?

Không nên chỉ viết `assertThrows(Exception.class, ...)`. Cần biết exception hoặc error result **cam kết điều gì**.

| Tình huống | Kết quả theo hợp đồng minh họa | Không được tự suy ra |
| --- | --- | --- |
| `orderId` rỗng | `IllegalArgumentException` khi tạo command | Nhà cung cấp đã được gọi |
| Carrier A từ chối với mã lý do dứt khoát | `Rejected(reason)` | Có thể retry ngay và chắc chắn thành công |
| Carrier A timeout sau khi gửi | `OutcomeUnknownException` | Vận đơn chắc chắn chưa được tạo |
| Carrier A rate limit trước khi nhận | `DependencyUnavailableException` | Mọi loại rate limit đều không có side effect |
| Carrier B `ACCEPTED` | `Pending(jobId)` | Đã có tracking ID |
| Carrier B `DECLINED` | `Rejected(reason)` | Đã đưa vào queue |
| Carrier B trạng thái mới | `UnexpectedProviderStateException` | Có thể coi là từ chối |
| Carrier B timeout | `OutcomeUnknownException` | Chưa xếp hàng |
| SDK ném lỗi lập trình không nhận diện | Không tự map thành `Rejected` | Tất cả `RuntimeException` là lỗi nghiệp vụ |

### 12.1. Đừng thay ngoại lệ thành giá trị khi chưa xét caller

Một SDK có thể ném `CarrierARejectedException`; adapter biến thành `Rejected`. Đây là **thay đổi hình thức lỗi có chủ đích** tại boundary.

Nếu trước đây caller **bắt exception** để thông báo hoặc quyết định retry, việc chuyển sang kết quả trả về đòi hỏi cập nhật caller và test. Không thể gọi đó là refactoring thuần túy nếu public contract đã đổi.

Một cách an toàn khi có API đã công bố: giữ **adapter tương thích** cho contract cũ và cung cấp **v2 API** cho kết quả nhiều trạng thái, theo chính sách phiên bản được xác nhận.

### 12.2. Phân biệt lỗi có thể retry với lỗi chưa biết kết quả

`DependencyUnavailableException` có thể báo một lỗi có khả năng retry **nếu bảo đảm chưa có side effect**. Nhưng khả năng retry còn tùy:

- Lỗi có phải tạm thời không?
- Provider có nhận idempotency key không?
- Có hạn mức hoặc retry-after không?
- Retry có thể làm tăng chi phí hay tạo bản ghi trùng không?
- Có cơ chế tra cứu trạng thái theo request key không?

`OutcomeUnknownException` còn đòi hỏi **reconciliation/đối soát** trước khi đưa ra hành động tiếp theo. Một exception class đơn lẻ không thể tự thực thi những bảo đảm đó.

## 13. Tác dụng phụ và quy tắc idempotency

Chuẩn hóa một thao tác có side effect cần xác định **ranh giới thực thi**.

### 13.1. Gửi yêu cầu hai lần không tự tương đương gửi một lần

Giả sử:

```java
try {
    gateway.submit(command);
} catch (OutcomeUnknownException ex) {
    gateway.submit(command);
}
```

Cách làm này **không an toàn theo mặc định**. Nếu lần đầu đã tạo vận đơn tại Carrier A hoặc đã enqueue ở Carrier B, lần thứ hai có thể tạo thêm yêu cầu.

Truyền cùng `idempotencyKey` là bước hữu ích **khi và chỉ khi vendor bảo đảm**:

- Cách so khớp key với nội dung request.
- Thời gian hiệu lực key.
- Phản hồi khi yêu cầu cùng key gửi lại.
- Hành vi khi timeout, retry và thay đổi tham số.
- Phạm vi deduplication giữa các vùng/cụm của vendor.

**Không tự thay đổi idempotency key khi retry cùng một thao tác nghiệp vụ.** Nhưng cũng không tin rằng mọi hệ thống đều bảo đảm exactly-once chỉ vì có key.

### 13.2. Bảng tác dụng phụ theo kết quả

| Kết quả được quan sát | Tác dụng phụ có thể đã xảy ra | Ứng dụng nên làm |
| --- | --- | --- |
| `Confirmed(tracking)` của A | Nhãn vận chuyển đã tạo | Ghi tracking, chuyển trạng thái phù hợp, kiểm tra bước kho |
| `Pending(job)` của B | Yêu cầu đã vào hàng đợi | Lưu job ID, chờ callback/truy vấn trạng thái |
| `Rejected(reason)` dứt khoát | Theo giả định: không tạo nhãn | Ghi reason, cho sửa input hoặc theo chính sách |
| Timeout không rõ kết quả | Có thể đã hoặc chưa tạo/enqueue | Ghi trạng thái chưa xác định, đối soát theo key |
| Unknown raw state | Không thể suy ra an toàn | Cách ly/quan sát, tra cứu contract, không default thành success |

**Bảng chỉ đúng khi các giả định vendor tương ứng đã được xác minh.** Đối với nhà cung cấp khác, “REJECTED” đôi khi vẫn có phí xử lý hoặc tác dụng phụ phụ trợ; không nên xóa dấu vết sự kiện chỉ vì không có tracking.

### 13.3. Ngữ nghĩa của một lần giao vận và một lần gọi HTTP

- Một nghiệp vụ gửi hàng có thể có **nhiều lần thử kỹ thuật**.
- Một lần thử HTTP có thể có **timeout**.
- Một lần request được chấp nhận có thể được xử lý **bất đồng bộ**.
- Một event callback có thể được **gửi lại**.
- Một nhãn vận chuyển có thể được tạo nhưng lô hàng chưa được bàn giao.

Chỉ khi phân biệt những cấp độ này mới thiết kế được API chung mà không che mất side effect.

## 14. Callback, trạng thái đến trễ và giao dịch

Đối với Carrier B, `Pending` không kết thúc quá trình.

### 14.1. Bảng chuyển trạng thái gợi ý

| Trạng thái hiện tại | Sự kiện | Chuyển phù hợp | Cần kiểm chứng |
| --- | --- | --- | --- |
| NEW | ACK ACCEPTED | SUBMISSION_PENDING | Submission ID gắn với request nào? |
| NEW | Timeout | OUTCOME_UNRESOLVED | Có lưu key để đối soát không? |
| SUBMISSION_PENDING | Callback confirmed có tracking | LABEL_READY | Callback đúng nguồn, đúng request, không trùng? |
| SUBMISSION_PENDING | Callback rejected dứt khoát | SUBMISSION_REJECTED | Có side effect/hoàn phí cần xử lý? |
| LABEL_READY | ACK ACCEPTED đến muộn | Giữ LABEL_READY | Không cho state lùi |
| LABEL_READY | Callback confirmed lặp | Giữ kết quả đã chốt hoặc xử lý idempotent | Có tracking khác đáng cảnh báo không? |
| OUTCOME_UNRESOLVED | Tra cứu xác nhận có tracking | LABEL_READY | Có cùng request key không? |
| OUTCOME_UNRESOLVED | Tra cứu không tìm thấy | **Chưa đủ kết luận** | Provider có bảo đảm kết quả truy vấn cuối cùng không? |

**Không được tự chuyển OUTCOME_UNRESOLVED → REJECTED chỉ vì một lần truy vấn chưa thấy dữ liệu**, nếu hệ thống đối tác có độ trễ đồng bộ hoặc eventual consistency.

### 14.2. Sơ đồ vòng đời

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> SUBMISSION_PENDING: ACK ACCEPTED
    NEW --> LABEL_READY: Tracking confirmed
    NEW --> SUBMISSION_REJECTED: Definitive rejection
    NEW --> OUTCOME_UNRESOLVED: Timeout / ambiguous
    SUBMISSION_PENDING --> LABEL_READY: Verified callback confirmed
    SUBMISSION_PENDING --> SUBMISSION_REJECTED: Verified callback rejected
    OUTCOME_UNRESOLVED --> LABEL_READY: Reconciliation confirms
    OUTCOME_UNRESOLVED --> SUBMISSION_PENDING: Reconciliation finds queued
    LABEL_READY --> LABEL_READY: Duplicate/late ACK ignored
```

Sơ đồ cố tình **không vẽ một chuyển đổi tự động sang SHIPPED**. Sẵn sàng nhãn chỉ là một điều kiện của quy trình kho/vận chuyển.

### 14.3. Không có transaction phân tán đơn giản

Một application service có thể:

1. Lưu yêu cầu kèm idempotency key.
2. Gửi đến carrier.
3. Lưu kết quả hoặc trạng thái chưa xác định.
4. Phát sự kiện nội bộ khi đạt trạng thái phù hợp.

Nếu database commit thành công nhưng HTTP thất bại, hoặc HTTP thành công nhưng database lỗi, hệ thống cần cơ chế phục hồi. Có thể cân nhắc **transactional outbox, inbox, reconciliation, unique constraints, optimistic locking hoặc saga** tùy yêu cầu.

Không tuyên bố một wrapper hoặc interface có thể khiến một giao dịch giữa DB và carrier **nguyên tử**. Việc chuẩn hóa interface chỉ làm hợp đồng dễ kiểm soát hơn; **đảm bảo giao dịch là vấn đề khác**.

## 15. Kiểm chứng thứ tự đánh giá và side effect

Một refactoring có thể thay đổi thứ tự kiểm tra:

```java
if (addressValidator.isValid(address)) {
    carrierClient.createLabel(...);
}
```

Nếu đổi sang:

```java
carrierClient.createLabel(...);
if (!addressValidator.isValid(address)) {
    throw new IllegalArgumentException("Invalid address");
}
```

thì có thể **tạo nhãn trước khi từ chối địa chỉ**. Kết quả trả về ở một số test có thể vẫn là exception, nhưng side effect đã khác.

Các bước cần cân nhắc:

- Kiểm tra input trước thao tác có side effect khi hợp đồng yêu cầu.
- Không tái sắp xếp các lời gọi network có tác dụng phụ chỉ để mã “ngắn hơn”.
- Không thay `if/else` lazy bằng cấu trúc **eager** gọi mọi provider rồi chọn một kết quả.
- Không bắt rộng rồi tiếp tục gọi provider khác nếu lần đầu có thể đã thực thi.
- Ghi rõ thời điểm tạo vận đơn, giữ chỗ, thu tiền, phát event và thông báo.

### Ví dụ về eager evaluation

```java
// Sai nếu gọi cả hai provider có side effect chỉ để chọn kết quả.
SubmissionResult a = carrierA.submit(command);
SubmissionResult b = carrierB.submit(command);

return selectedCarrier == Carrier.A ? a : b;
```

Đúng hơn khi **chỉ một provider được chọn**:

```java
return selectedCarrier == Carrier.A
    ? carrierA.submit(command)
    : carrierB.submit(command);
```

Trong Java, toán tử điều kiện `?:` chỉ đánh giá biểu thức ở nhánh được chọn. Điều này **khác** ví dụ gán trước cả hai kết quả.

Ngay cả khi hai provider có cùng interface, không có nghĩa được phép gọi cả hai cho một đơn.

## 16. API tương thích: chuẩn hóa có thể là breaking change

Giả sử interface cũ đã công bố:

```java
boolean createShipment(ShipmentOrder order);
```

Caller có thể đang hiểu `true` là **đã có vận đơn sẵn sàng**. Nếu implementation mới gộp cả Carrier B và trả `true` khi ACK ACCEPTED, đó là một **thay đổi ngữ nghĩa** dù chữ ký không đổi.

### 16.1. Không nên duy trì một boolean mơ hồ cho mọi nhà cung cấp

Một interface mới:

```java
SubmissionResult submit(ShipmentCommand command);
```

có thể diễn đạt tốt hơn, nhưng caller phải được chuyển sang xử lý `Confirmed`, `Pending` và `Rejected`.

Các hướng có thể cân nhắc:

- **V2 API** mang kiểu kết quả mới; API cũ được hỗ trợ trong thời gian xác định.
- **Compatibility adapter** cho các provider và trường hợp cũ mà nghĩa `boolean` được giữ đúng.
- **Từ chối cấu hình không tương thích** khi một provider bất đồng bộ không thể đáp ứng hợp đồng cũ.
- **Triển khai một luồng chờ xác nhận** nếu nghiệp vụ thật sự yêu cầu, có timeout và hợp đồng rõ; nhưng không giả vờ nó luôn đồng bộ hoặc đảm bảo thành công.

Không được trả `true` thay cho `Pending` chỉ để “không phá API”.

### 16.2. Những chiều tương thích phải kiểm tra

| Chiều | Câu hỏi |
| --- | --- |
| Source compatibility | Caller Java có còn biên dịch với tên/kiểu mới không? |
| Binary compatibility | Thư viện đã build sẵn có còn link đúng method/interface không? |
| Wire compatibility | HTTP field, JSON enum, error code, status có đổi không? |
| Behavioral compatibility | Cùng input có cùng trạng thái và tác dụng phụ được cam kết không? |
| Temporal compatibility | Kết quả hoàn tất tại cùng thời điểm hay chuyển sang async? |
| Operational compatibility | Retry, callback, rate limit, timeout, metrics và audit còn hợp lệ không? |
| Data compatibility | Các đơn lưu theo trạng thái cũ được đọc và chuyển tiếp thế nào? |

Đổi `boolean` sang một sealed result trong Java là thay đổi public signature; cần kế hoạch migration. **Giữ tên method không đảm bảo hợp đồng còn tương thích.**

## 17. Chuẩn hóa không đồng nghĩa đồng nhất hóa mọi API

Một số khác biệt nên được **giữ nguyên ở adapter hoặc ở interface riêng**.

### 17.1. Khi hợp đồng chung đủ giá trị

Nếu nhiều provider thực hiện **cùng một ý định nghiệp vụ** (gửi yêu cầu vận chuyển) và có thể quy về các kết quả miền trung thực, `ShipmentGateway` là abstraction hợp lý.

### 17.2. Khi không thể có một interface chung mà không đánh mất ý nghĩa

Nếu một API chỉ **ước tính phí** còn API khác **tạo vận đơn có thu phí**, đặt cùng method `executeShipment()` là sai. Chúng không phải hai implementation của cùng hành vi.

Tương tự, một API **tạo bản nháp** và một API **chốt thanh toán** không được gộp chỉ vì cùng nhận `Order`.

Trong tình huống này có thể:

- Giữ **hai interface phân biệt ý định**.
- Trích các value object hoặc helper chuyển đổi chung khi có lý do.
- Đặt một application service điều phối các bước khác nhau.
- Cho caller chọn chức năng bằng một hợp đồng rõ ràng, không dùng flag `commitNow` mơ hồ.

### 17.3. Tránh interface có quá nhiều khả năng tùy chọn

Một interface chung như:

```java
interface UniversalCarrierGateway {
    // Những implementation không hỗ trợ sẽ ném
    // UnsupportedOperationException ở nhiều chỗ.
    String createLabel(...);
    String enqueue(...);
    void cancel(...);
    String track(...);
    void printPaperLabel(...);
}
```

Đây là **phác thảo**, không phải Java hợp lệ đầy đủ vì `...` chỉ biểu thị tham số. Nó cho thấy một nguy cơ: ép các provider khác năng lực vào một interface lớn, rồi chỉ phát hiện không hỗ trợ tại runtime.

Một hướng phù hợp hơn là **hợp đồng nhỏ theo capability thực** hoặc **adapter có khả năng được kiểm chứng trước**. Không thêm nhiều interface chỉ vì dự đoán tương lai; phân tách khi có consumer/biến thể thật.

## 18. Kiểm chứng bằng mã nguồn, test, lịch sử và chỉ số

Một giả thuyết chẩn đoán có thể là:

> “Hai nhà vận chuyển được gọi qua API tên khác nhau. Các caller tự ánh xạ kết quả thành boolean, nhưng Carrier A trả tracking đã tạo còn Carrier B trả ACK bất đồng bộ. Tôi sẽ xác nhận loại lỗi, trạng thái, side effect và retry theo từng provider, viết characterization/contract test, rồi chuẩn hóa qua một kết quả miền giữ được khác biệt CONFIRMED/PENDING.”

### 18.1. Đọc mã nguồn và caller

Hãy kiểm tra:

1. Những interface nào đang được gọi cho cùng chức năng?
2. Caller **diễn giải giá trị trả về** như thế nào?
3. Đường nào gọi tiếp kho, thông báo, thanh toán hoặc cập nhật trạng thái?
4. SDK trả lỗi bằng exception, status code hay response body?
5. Có đoạn `catch (Exception) { return false; }` không?
6. Có đường timeout rồi gọi lại mà không đối soát không?
7. Idempotency key có được truyền xuyên mọi adapter không?
8. Trạng thái nào là cuối cùng, trạng thái nào chỉ trung gian?
9. Callback có cần xác minh chữ ký, request identity, thứ tự và phiên bản không?
10. Có consumer ngoài, DI registration hoặc reflection phụ thuộc API cũ không?

Đừng chỉ tìm tên method giống nhau. Nhiều bug nằm ở **consumer hiểu sai kết quả**, không ở lớp SDK.

### 18.2. Lập ma trận provider cụ thể

| Thuộc tính | Carrier A giả định | Carrier B giả định | Hợp đồng ứng dụng |
| --- | --- | --- | --- |
| Thành công ban đầu | Tracking đã tạo | Request vào queue | Confirmed hoặc Pending |
| Mã phản hồi | Tracking ID | Submission ID | Dữ liệu gắn với đúng biến thể |
| Từ chối dứt khoát | Exception có reason | DECLINED có reason | Rejected(reason) |
| Timeout | Chưa biết kết quả | Chưa biết kết quả | Outcome unresolved |
| Callback | Không cần để có tracking | Cần cho trạng thái cuối | Workflow xử lý riêng |
| Side effect | Tạo nhãn khi thành công | Enqueue rồi xử lý sau | Không coi hai thời điểm như nhau |
| Retry | Xác minh API idempotency | Xác minh API idempotency | Không tự retry unknown |
| Trạng thái lạ | Lỗi SDK cần phân tích | Unknown ACK state | Không fallback giả |
| Theo dõi | Tracking ID | Submission ID ban đầu | Cần mapping và đối soát |

Ma trận này dựa trên **giả định bài học**. Đối với hệ thống thực, phải điền từ tài liệu, code, log và test tích hợp; không lấy ma trận làm mô tả mặc định của vendor bất kỳ.

### 18.3. Test nào có sức chứng minh lớn?

- **Input và hợp đồng:** null, blank, mã không hỗ trợ, ID sai, đơn vị và kiểu.
- **Kết quả dứt khoát:** Confirmed với tracking, Rejected với reason.
- **Trạng thái trung gian:** Pending không kích hoạt hành động dành cho Confirmed.
- **Kết quả không rõ:** timeout không thành Rejected và không retry vô điều kiện.
- **State mới:** unknown provider state không lặng lẽ rơi vào default.
- **Side effect:** số lần gọi, idempotency key, thứ tự validate trước network.
- **Callback:** lặp, đến trễ, sai request, không hợp lệ, conflict version.
- **Integration:** adapter thật, response schema, DI wiring, timeout/rate limit.
- **Compatibility:** consumer cũ và dữ liệu đã lưu được xử lý theo kế hoạch.

### 18.4. Lịch sử thay đổi

Có thể đọc commit/PR, incident, log hoặc trace:

- Có lỗi do `ACCEPTED` bị hiểu thành `COMPLETED` không?
- Một lần đổi SDK đã làm thay đổi exception hoặc mã trạng thái mà caller không được cập nhật?
- Có sự cố tạo hai nhãn khi retry timeout?
- Có bug kho giải phóng hàng trước khi có tracking?
- Có lý do nghiệp vụ để hai provider giữ contract khác nhau không?
- Có caller công khai cần giữ nguyên cách xử lý lỗi cũ không?

Lịch sử sửa lỗi hỗ trợ định vị rủi ro; một commit thay nhiều file không tự chứng minh **Shotgun Surgery**. Cần xác định **cùng một quyết định có bị phân tán không**.

### 18.5. Chỉ số hỗ trợ — không đặt ngưỡng máy móc

| Chỉ số/tín hiệu | Gợi ý | Giới hạn |
| --- | --- | --- |
| Số adapter tự định nghĩa status/error mapping | Quy tắc có thể đang rải rác | Mỗi provider cần mapping riêng hợp lệ |
| Số caller tự so sánh raw status string | Logic vendor rò vào application | Có thể là code migration hoặc adapter đặc thù |
| Tỷ lệ timeout/unknown outcome | Nhu cầu đối soát và quan sát | Không chứng minh lỗi thuộc API abstraction |
| Số lần submit trùng theo request key | Nguy cơ side effect lặp | Cần phân biệt retry hợp lệ và trùng thật |
| Số callback trễ/lặp/out of order | Yêu cầu state machine rõ | Phụ thuộc độ đầy đủ của log và sampling |
| Số nhánh catch rộng, return false | Khả năng làm mất ngữ nghĩa lỗi | Cần đọc caller và hợp đồng thực |
| Số consumer phải đổi khi SDK thay | Độ rò rỉ chi tiết vendor | Public contract có thể phải đổi hợp lệ khi tính năng thay |
| Số public method không tương thích | Chi phí migration | Nhiều method có thể phục vụ mục đích khác nhau |
| Test coverage theo state transition | Phạm vi trạng thái được kiểm tra | Coverage cao không khẳng định expected result đúng |
| Độ phức tạp, LOC, co-change | Ưu tiên vùng cần kiểm chứng | Không đo trực tiếp tính đúng ngữ nghĩa |
| Latency/throughput khi thêm adapter | Đánh đổi hiệu năng | Phải đo trên workload thật, không tự suy từ thêm một lớp |

**Không có ngưỡng phổ quát** như “hai API khác tên là phải Extract Interface” hoặc “chỉ cần mapping sang enum là xong”. Chỉ số chỉ giúp ưu tiên điều tra.

## 19. Các kỹ thuật refactoring và điều kiện chọn

| Vấn đề đã được xác nhận | Hướng cải thiện | Rủi ro cần tránh |
| --- | --- | --- |
| Hai method cùng nghĩa, chỉ khác tên | **Rename Method / Change Function Declaration** | Phá API ngoài hoặc reflection |
| Tham số biểu diễn cùng khái niệm nhưng khác thứ tự | **Introduce Parameter Object / value object** | Che khác biệt đơn vị hoặc bất biến |
| Caller cần một ý định giống nhau qua nhiều provider | **Extract Interface + Adapter** | Ép trạng thái khác nhau vào boolean |
| SDK trả lỗi khác nhau | **Translate errors at boundary** | Chuyển timeout thành từ chối chắc chắn |
| SDK có lifecycle đồng bộ/bất đồng bộ khác nhau | **Sealed result / explicit state model** | Gọi pending là success hoàn tất |
| Một provider chỉ hỗ trợ một phần chức năng | **Segregate capability / separate interface** | Interface to với UnsupportedOperationException khắp nơi |
| Logic domain bị rải trong caller | **Move Method / Extract Policy** | Đưa I/O vào entity không phù hợp |
| Adapter chủ yếu forward nhưng có contract ổn định | **Giữ adapter, cải thiện contract** | Remove Middle Man làm rò vendor |
| API cũ được consumer dùng | **Version/compatibility adapter** | Xóa hoặc âm thầm đổi ngữ nghĩa |
| Hai hành vi thật sự khác mục đích | **Giữ interface riêng** | Generalization giả hoặc cờ `mode` quá rộng |

### 19.1. Phân biệt chuẩn hóa lỗi với nuốt lỗi

Một adapter có thể đưa `CarrierARejectedException` và response `DECLINED` của Carrier B về cùng `Rejected` **nếu chúng có cùng nghĩa nghiệp vụ**.

Nó không nên đổi mọi exception thành một `Rejected("PROVIDER_ERROR")`, vì như vậy có thể che timeout, mạng chập chờn hoặc lỗi lập trình.

### 19.2. Phân biệt chuẩn hóa tên với chuẩn hóa hành vi

Nếu hai interface đã có cùng hợp đồng và chỉ khác `get`/`find`, đổi tên có thể đủ.

Nếu chúng khác **điểm hoàn tất**, cần model kết quả khác nhau hoặc tách chức năng. Không dùng Adapter chỉ để che mismatch ngữ nghĩa.

### 19.3. Tránh Premature Generalization

Không cần một framework gồm registry, plugin loader, reflection, 20 interface và “universal shipment manager” cho hai nhà vận chuyển hư cấu.

Một interface hẹp và hai adapter có hợp đồng rõ có thể đủ. Nếu thực tế chỉ dùng một vendor và không có boundary cần cô lập, việc tạo interface cũng cần được biện minh bằng khả năng kiểm thử hoặc phụ thuộc tầng.

## 20. Quy trình chuẩn hóa giao diện có kiểm chứng

Một lộ trình thực dụng:

1. **Khoanh một ý định nghiệp vụ.** Ví dụ: “gửi yêu cầu tạo nhãn vận chuyển”, không gộp cả theo dõi, hủy và hoàn cước.
2. **Lập bản đồ caller và interface hiện có.** Ghi tên, kiểu, input, output, exceptions và side effects.
3. **Mô tả ngữ nghĩa của mỗi kết quả.** Phân biệt accepted, confirmed, rejected, unknown.
4. **Lập bảng lỗi và thời điểm side effect.** Điều gì xảy ra trước và sau khi caller nhận phản hồi?
5. **Ghi rõ hợp đồng dữ liệu và idempotency.** Một key tương ứng request gì; ai lưu và đối soát?
6. **Viết characterization test cho hành vi cũ.** Kể cả hành vi đáng nghi, đừng xóa bằng cách đổi expected result.
7. **Xác nhận những khác biệt có thể hợp nhất.** Dùng tài liệu vendor, log, test, chủ sở hữu nghiệp vụ và khả năng tương thích.
8. **Định nghĩa hợp đồng miền tối thiểu.** Chỉ nhóm những trạng thái có cùng nghĩa; không che trạng thái có ý nghĩa.
9. **Viết adapter riêng cho mỗi provider.** Map kết quả, lỗi, unit/format và side effects theo hợp đồng.
10. **Cho caller xử lý trạng thái tường minh.** Pending không giải phóng kho, unknown cần đối soát, rejected không retry mù quáng.
11. **Kiểm tra callback và integration.** Replay, trạng thái trễ, concurrency, transaction và DI.
12. **Chuyển caller theo kế hoạch.** Bảo vệ API cũ nếu đã công bố; chọn versioning/deprecation.
13. **Đo chi phí và đánh giá điểm dừng.** Đã giảm vendor-specific logic trong caller chưa? Có tạo abstraction thừa không?
14. **Dừng khi semantics minh bạch.** Một số API khác nhau vẫn nên tồn tại nếu chúng khác ý định thật.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Gặp các interface trông không nhất quán"] --> B{"Chúng thực hiện cùng ý định nghiệp vụ?"}
    B -->|"Không"| C["Giữ interface riêng; chỉ chia sẻ rule thật sự chung"]
    B -->|"Chưa rõ"| D["Đọc caller, vendor contract, lịch sử/test"]
    D --> B
    B -->|"Có"| E["Lập ma trận input, error, state, side effect"]
    E --> F{"Có thể có hợp đồng chung trung thực?"}
    F -->|"Không"| G["Tách capability hoặc diễn đạt workflow đa bước"]
    F -->|"Có"| H["Chọn kiểu input/result và adapter tối thiểu"]
    H --> I["Test Confirmed/Pending/Rejected/Unknown và retry"]
    G --> I
    I --> J["Kiểm tra state machine, callback, giao dịch"]
    J --> K{"Caller và API cũ tương thích theo hợp đồng?"}
    K -->|"Không"| L["Migration/versioning/adapter tương thích"]
    K -->|"Có"| M["Đánh giá coupling, test, vận hành và điểm dừng"]
    L --> M
```

Không nên biến sơ đồ thành quy tắc tự động. Một hệ thống thanh toán, vận chuyển hay sự kiện có thể cần biện pháp an toàn cao hơn tùy rủi ro.

## 21. Liên hệ với các code smell khác

| Code smell | Quan hệ với việc chuẩn hóa giao diện |
| --- | --- |
| **Duplicate Code** | Caller tự lặp mapping trạng thái và lỗi vendor; nên tập trung cùng quy tắc nếu thực sự chung |
| **Feature Envy** | Caller đọc sâu phản hồi SDK để tự quyết định vòng đời domain |
| **Shotgun Surgery** | Đổi một trạng thái vendor phải sửa nhiều service vì chi tiết vendor bị rò |
| **Long Method** | Một use case chứa parse, retry, state mapping, transaction và notification trong cùng hàm |
| **Large Class** | Một universal adapter ôm mọi chức năng của mọi vendor |
| **Middle Man** | Adapter chỉ forwarding có thể thừa nếu không có boundary, nhưng adapter có contract có thể nên giữ |
| **Inappropriate Intimacy** | Domain biết mã raw, field hoặc vòng đời nội bộ SDK |
| **Primitive Obsession** | Dùng `boolean success`, `String state`, `String id` không rõ ý nghĩa |
| **Data Clumps / Long Parameter List** | `orderId`, `destination`, `requestKey` đi cùng một request có thể thành command có bất biến |
| **Mutable Data / Global Data** | Retry state, request key và cấu hình provider bị chia sẻ không kiểm soát |
| **Repeated Conditionals** | Cây `if ("ACCEPTED")` được lặp tại controller, worker, email |
| **Premature Generalization** | Xây framework vendor đa năng trước khi có nhiều biến thể hoặc hợp đồng có giá trị |
| **Comments masking problems** | Comment “true có nghĩa chỉ đã enqueue với B” có thể che một interface mơ hồ |

Cùng một triệu chứng có thể liên quan nhiều smell, nhưng **kỹ thuật sửa phải nhắm đúng nguyên nhân**. Không nên đẩy mọi trạng thái/ngoại lệ vào một class “clean” nếu nó làm mất thông tin nghiệp vụ.

## 22. Sai lầm thường gặp

1. **“Chữ ký giống nhau là interface nhất quán.”** Còn ngữ nghĩa trạng thái, lỗi và side effect.
2. **“Mọi `SUCCESS` đều có nghĩa tác vụ đã hoàn tất.”** ACCEPTED/QUEUED có thể chỉ là bước trung gian.
3. **“Timeout nghĩa là thất bại và chưa xảy ra gì.”** Kết quả có thể chưa xác định.
4. **“Exception nào cũng map thành `false`.”** Làm mất phân biệt từ chối chắc chắn, lỗi tạm thời và lỗi lập trình.
5. **“Nhà cung cấp trả trạng thái lạ thì dùng default.”** Có thể che thay đổi protocol có ý nghĩa.
6. **“Có idempotency key là bảo đảm exactly-once.”** Cần xác minh cách nhà cung cấp xử lý key và phạm vi deduplication.
7. **“Callback lúc nào cũng đến một lần và đúng thứ tự.”** Cần xem duplicate, late, out-of-order và spoofing.
8. **“Pending có thể được dùng để mở khóa kho vận.”** Có thể giao hàng trước khi có nhãn hợp lệ.
9. **“Có tracking ID nghĩa là đã giao xong.”** Đó là các trạng thái khác nhau.
10. **“Adapter chữa được mọi lỗi transaction.”** DB và network không tự nguyên tử khi cùng một method Java.
11. **“Bắt mọi RuntimeException trong adapter giúp ổn định API.”** Có thể nuốt lỗi lập trình và mất dấu sự cố.
12. **“Chỉ cần chạy test happy path.”** Rủi ro lớn thường ở timeout, dữ liệu sai, callback và trạng thái biên.
13. **“Thêm enum là giải quyết được mọi state.”** Mapping và thời điểm hiệu lực vẫn phải được xác định.
14. **“Đổi boolean sang enum không phải breaking change.”** Có thể phá cả caller source và ngữ nghĩa.
15. **“Giữ method cũ nhưng đổi nghĩa true là tương thích.”** Behavioral compatibility quan trọng như signature.
16. **“Mọi nhà cung cấp phải có cùng mọi method.”** Năng lực khác nhau có thể cần interface riêng.
17. **“Chỉ cần đặt validation tại controller.”** Worker hoặc job khác có thể bỏ qua bất biến cốt lõi.
18. **“Retry mọi lỗi sẽ tăng độ tin cậy.”** Có thể tạo tác vụ trùng và chi phí ngoài ý muốn.
19. **“Một request đã được gửi là đủ để ghi đơn hoàn tất.”** Cần xác nhận trạng thái cuối theo hợp đồng.
20. **“Đổi API và đổi workflow cùng lúc vẫn chỉ là refactoring.”** Phải tách thay đổi cấu trúc khỏi thay đổi hành vi.
21. **“Có nhiều loại result nghĩa là thiết kế quá phức tạp.”** Nếu miền thật có các trạng thái khác nhau, biểu diễn rõ chúng có thể giảm lỗi.
22. **“Ít dòng code là ưu tiên tuyệt đối.”** Một adapter ngắn nhưng thiếu handling lỗi có thể đẩy gánh nặng sang mọi caller.
23. **“Unit test xanh chứng minh tích hợp bên ngoài an toàn.”** Cần contract/integration test, đối soát và kiểm chứng vận hành phù hợp.
24. **“Có thể map exception rate limit thành retryable chỉ từ tên.”** Cần xem khi nào nhà cung cấp đã nhận request.
25. **“Chuẩn hóa bằng cách luôn block đợi callback là đơn giản hơn.”** Có thể phát sinh timeout, giữ tài nguyên và thay đổi thời gian phản hồi.

## 23. Bài tập vận dụng

### Tình huống A — Hai API trả `boolean` khác nghĩa

Một nhà vận chuyển trả `true` khi đã tạo vận đơn; nhà vận chuyển khác trả `true` khi đã thêm yêu cầu vào queue.

Câu hỏi:

1. Hai ý nghĩa có thể dùng chung một field `success` không?
2. Nên có những trạng thái miền nào?
3. Khi nào hệ thống kho được phép tiếp tục?
4. Nếu nhà cung cấp thứ hai trả `false` khi tạm hết hạn mức, có nên coi đó là từ chối cuối cùng?
5. Những test nào chứng minh caller không xử lý `Pending` như `Confirmed`?

**Gợi ý:** xác định sự kiện thật đã xảy ra trước khi đặt tên cho kết quả.

### Tình huống B — Timeout rồi tự động retry

```java
try {
    carrier.createLabel(orderId);
} catch (RuntimeException ex) {
    carrier.createLabel(orderId);
}
```

Câu hỏi:

1. Nếu lần đầu thành công tại carrier nhưng response bị mất, kết quả nào có thể xảy ra?
2. Idempotency key cần gắn với đơn, request hay từng lần HTTP?
3. Có cơ chế nào tra cứu kết quả trước khi thử lại?
4. Loại exception nào phản ánh rõ *unknown outcome*?
5. Test nào chứng minh adapter không tự gọi lại sau timeout?

### Tình huống C — Trạng thái lạ ở callback

Carrier B gửi callback:

```json
{
  "submissionId": "JOB-B-202",
  "state": "PROCESSING_V2",
  "trackingId": null
}
```

Câu hỏi:

1. Có được map trạng thái này sang `REJECTED` hoặc `CONFIRMED` không?
2. Có cần lưu raw state để đối soát và theo dõi không?
3. Phân biệt trạng thái **chưa được phiên bản ứng dụng hỗ trợ** với dữ liệu **không hợp lệ** thế nào?
4. Những kiểm tra an ninh nào phải thực hiện trước khi chấp nhận callback?
5. Nếu callback đến trễ sau LABEL_READY, ứng dụng nên bảo vệ state bằng cách nào?

### Tình huống D — Adapter đổi cách báo lỗi

SDK cũ ném `InvalidAddressException`, SDK mới trả `Result(REJECTED, "INVALID_ADDRESS")`. Một caller cũ đang `catch (InvalidAddressException)`.

Câu hỏi:

1. Nếu adapter mới trả result thay vì throw, caller cũ có còn hoạt động đúng không?
2. Khi nào cần một compatibility adapter hoặc v2 API?
3. Những test nào bảo vệ source/behavioral compatibility?
4. Có nên chuyển mọi `Exception` thành `Rejected` không?
5. Từ chối dứt khoát khác timeout ở điểm nào?

### Tình huống E — Side effect bị thay đổi khi trích helper

Trước refactor, ứng dụng xác thực địa chỉ rồi mới gọi carrier. Sau refactor, một helper tạo nhãn trước rồi controller mới xác thực.

Câu hỏi:

1. Hai phiên bản có thể cùng ném exception nhưng side effect khác không?
2. Test tương tác nào cần ghi lại thứ tự gọi?
3. Có cần bù trừ/hủy nhãn nếu đã tạo trước khi phát hiện lỗi không?
4. Nên đặt validation ở boundary nào để tất cả đường vào được bảo vệ?
5. Khi nào thay đổi này là bugfix, khi nào là thay đổi contract?

### Tình huống F — Interface quá rộng

Một interface có `quote()`, `createLabel()`, `cancel()`, `track()`, `schedulePickup()`. Một số provider không hỗ trợ cancel hoặc pickup và ném `UnsupportedOperationException`.

Câu hỏi:

1. Những hành vi nào thực sự cùng một capability?
2. Có thể tách interface theo mục đích của consumer không?
3. Khi nào cần một API báo “không hỗ trợ” có chủ đích?
4. Nếu dùng decorator/adapter, làm sao tránh tạo Middle Man thừa?
5. Những tín hiệu lịch sử và test nào cho thấy cách chia mới có ích?

### Bài tập tổng hợp — Hồ sơ chuẩn hóa giao diện

Chọn hai API hư cấu cùng phục vụ một ý định nghiệp vụ. Điền bảng:

| Nội dung | Bằng chứng cần ghi |
| --- | --- |
| Ý định nghiệp vụ | Thao tác nào thật sự giống nhau? |
| Input và đơn vị | Trường bắt buộc, định dạng, giá trị mặc định |
| Kết quả trả về | Sự kiện thật đã xảy ra khi “thành công” |
| Trạng thái trung gian | Accepted, pending, confirmed, rejected, unknown |
| Ngoại lệ | Dứt khoát, tạm thời, chưa biết kết quả, lỗi lập trình |
| Side effects | Tạo/gửi/giữ/trừ gì, trước hay sau response |
| Idempotency | Key, deduplication, retry, reconciliation |
| Callback/event | Thứ tự, duplicate, xác thực, version |
| Consumer | Controller, worker, UI, kho, hóa đơn, đối tác |
| Public compatibility | Signature, error, wire, trạng thái và thời điểm |
| Test | Characterization, contract, mapping, interaction, integration |
| Chỉ số/lịch sử | Bug do drift, timeout, duplicate requests, co-change |
| Phương án | Adapter, v2 API, tách capability hoặc giữ riêng |
| Điểm dừng | Caller hiểu đúng trạng thái, policy rõ, không mất thông tin |

Kết luận bằng một trong các lựa chọn: **CHUẨN HÓA QUA ADAPTER / TÁCH HỢP ĐỒNG / GIỮ GIAO DIỆN RIÊNG / CẦN THÊM BẰNG CHỨNG**. Lý giải ít nhất **một rủi ro về exception, một rủi ro về state và một rủi ro về side effect**.

Một kết luận “giữ riêng” có thể là tốt nhất nếu hai thao tác thực sự khác nhau về ý định hoặc điểm hoàn tất.

## Ghi nhớ

**Chuẩn hóa giao diện không có nghĩa làm cho mọi phương thức giống tên và trả cùng một kiểu.** Hãy kiểm chứng **ngoại lệ nào khẳng định từ chối, lỗi nào để lại kết quả chưa biết; trạng thái nào đã hoàn tất, trạng thái nào chỉ được tiếp nhận; tác dụng phụ nào đã xảy ra và ở thời điểm nào**. Dùng hợp đồng miền và Adapter khi chúng giữ được những khác biệt có ý nghĩa, viết test cho timeout, pending, callback, retry, dữ liệu sai và tương thích API. Nếu một interface chung buộc phải che giấu sự khác biệt quan trọng, hãy **tách giao diện thay vì ép đồng nhất**. Mục tiêu là trách nhiệm rõ, caller xử lý đúng và refactoring an toàn, không phải thay đổi cú pháp một cách máy móc.
