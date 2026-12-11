# Loại bỏ yêu cầu gọi theo thứ tự ngầm trong một API

Một API có thể buộc consumer gọi nhiều method theo một trình tự mà chỉ implementation mới biết. Ví dụ, consumer phải gọi `setDestination()` trước `open()`, gọi `open()` trước `write()` và gọi `close()` sau cùng. Nếu bỏ sót hoặc đảo thứ tự, chương trình lỗi ở runtime dù từng method đều có vẻ hợp lệ khi đọc riêng lẻ. Đây là **temporal coupling**: tính đúng đắn của một thao tác phụ thuộc vào thời điểm hoặc thứ tự thao tác khác đã xảy ra.

Trong bài thực hành này, bạn sẽ refactor một API ghi báo cáo đang yêu cầu consumer nhớ thứ tự gọi ngầm. Mục tiêu là chuyển dữ liệu và cấu hình cần thiết thành đầu vào tường minh, để một thao tác công khai tự quản lý chuỗi bước nội bộ. Với workflow thực sự cần nhiều giai đoạn, bài học cũng chỉ ra cách biểu diễn trạng thái và chuyển tiếp một cách rõ ràng để consumer không thể vô tình gọi bước chưa hợp lệ.

Bài tập thuộc module thiết kế thành phần liên kết lỏng: giảm phụ thuộc vào trạng thái nội bộ, giữ hợp đồng cộng tác rõ ràng, kiểm soát vòng đời tài nguyên và kiểm thử độc lập qua ranh giới. Các ví dụ dùng Java thuần; nguyên tắc áp dụng tương tự khi dùng framework hoặc DI container.

## 1. Mục tiêu thực hành

Sau khi hoàn thành, bạn có thể:

- Nhận diện API có yêu cầu gọi method theo thứ tự ngầm.
- Phân biệt thứ tự bắt buộc bởi nghiệp vụ với thứ tự chỉ do cách triển khai.
- Loại bỏ trạng thái cấu hình mutable được giữ giữa nhiều lời gọi.
- Thiết kế một operation tự quản lý toàn bộ trình tự nội bộ cần thiết.
- Đưa input, cấu hình và dependency cần thiết vào hợp đồng tường minh.
- Quản lý tài nguyên bằng owner và `try-with-resources`.
- Kiểm thử hành vi khi consumer gọi API từ trạng thái ban đầu, gọi nhiều lần và khi xảy ra lỗi.
- Biểu diễn workflow nhiều giai đoạn bằng trạng thái tường minh khi không thể gộp thành một operation.

## 2. Tình huống

Một ứng dụng xuất báo cáo cuối ngày. API cũ cho phép tạo `ReportWriter`, cấu hình thư mục và định dạng, mở file, ghi từng dòng rồi đóng writer. Consumer phải nhớ đúng thứ tự. API không thể hiện đầy đủ trình tự này trong chữ ký method.

Ví dụ cách dùng hiện tại:

```java
ReportWriter writer = new ReportWriter();
writer.setDestination(Path.of("out/daily-report.csv"));
writer.setFormat(ReportFormat.CSV);
writer.open();
writer.write(new ReportRow("ORD-101", 250_000));
writer.write(new ReportRow("ORD-102", 175_000));
writer.finish();
```

Đoạn code có vẻ dễ hiểu, nhưng correctness phụ thuộc vào những quy tắc không thể hiện rõ:

1. Phải cấu hình destination trước khi `open()`.
2. Phải chọn format trước khi `open()` vì header được ghi khi mở file.
3. Chỉ được gọi `write()` sau `open()`.
4. Không được gọi `write()` sau `finish()`.
5. Phải gọi `finish()` kể cả khi consumer đã ghi xong; nếu quên, file có thể chưa flush hoặc đóng.
6. Không được tái sử dụng writer cho báo cáo khác nếu state cũ chưa được reset.
7. Nếu một lần `write()` ném exception, consumer phải biết ai chịu trách nhiệm đóng tài nguyên.

API đã biến thứ tự gọi thành một phần kiến thức mà mọi consumer phải tự ghi nhớ. Khi thêm consumer mới, mỗi nơi có thể thực hiện trình tự khác nhau.

## 3. Mã ban đầu: API giữ state và yêu cầu thứ tự ngầm

Đây là implementation rút gọn để minh họa vấn đề:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

enum ReportFormat {
    CSV,
    TEXT
}

record ReportRow(String orderId, long amountMinorUnits) {}

final class ReportWriter {
    private Path destination;
    private ReportFormat format;
    private BufferedWriter writer;

    void setDestination(Path destination) {
        this.destination = destination;
    }

    void setFormat(ReportFormat format) {
        this.format = format;
    }

    void open() throws IOException {
        if (destination == null || format == null) {
            throw new IllegalStateException("Configure destination and format first");
        }
        writer = Files.newBufferedWriter(destination);
        writer.write(format == ReportFormat.CSV
            ? "order_id,amount_minor_units"
            : "Order ID | Amount");
        writer.newLine();
    }

    void write(ReportRow row) throws IOException {
        if (writer == null) {
            throw new IllegalStateException("Call open() before write()");
        }
        String line = format == ReportFormat.CSV
            ? row.orderId() + "," + row.amountMinorUnits()
            : row.orderId() + " | " + row.amountMinorUnits();
        writer.write(line);
        writer.newLine();
    }

    Path finish() throws IOException {
        if (writer == null) {
            throw new IllegalStateException("No report is open");
        }
        writer.close();
        writer = null;
        return destination;
    }
}
```

Implementation kiểm tra một vài trạng thái sai và ném exception dễ hiểu hơn `NullPointerException`. Tuy vậy, consumer vẫn phải biết protocol của object. Kiểm tra runtime chỉ phát hiện một số trình tự sai sau khi chương trình chạy; nó không xóa temporal coupling.

## 4. Bài tập A — Liệt kê mọi giả định về thứ tự

Trước khi sửa code, hãy ghi lại hợp đồng ngầm của `ReportWriter`.

| Method | Điều kiện cần trước khi gọi | Tác động trạng thái | Điều gì xảy ra nếu gọi sai? |
|---|---|---|---|
| `setDestination` | Chưa mở writer | Thay destination | Có thể làm destination không khớp file đang mở |
| `setFormat` | Chưa mở writer | Thay format | Header và dữ liệu có thể dùng hai format khác nhau |
| `open` | Destination và format đã có | Tạo file và writer | Thiếu cấu hình thì lỗi |
| `write` | Writer đang mở | Ghi thêm một dòng | Lỗi nếu chưa mở hoặc đã đóng |
| `finish` | Writer đang mở | Flush/close và kết thúc | Lỗi nếu chưa mở; có thể rò resource nếu bị bỏ qua |

Hãy trả lời:

1. Consumer phải biết bao nhiêu điều về trạng thái nội bộ của `ReportWriter`?
2. Method nào tạo ra trạng thái mà method khác phụ thuộc?
3. Có thể đưa cấu hình và dữ liệu vào một request bất biến không?
4. Có lý do nghiệp vụ nào buộc consumer phải điều khiển riêng `open`, `write` và `finish` không?
5. Nếu ghi file thất bại giữa chừng, ai chịu trách nhiệm đóng writer?

**Kết quả mong đợi:** bạn nhận ra phần lớn trình tự chỉ là chi tiết triển khai của việc xuất báo cáo. Consumer chỉ cần yêu cầu “xuất báo cáo này tới đích này theo định dạng này”.

## 5. Phân biệt thứ tự ngầm với thứ tự nghiệp vụ thực sự cần thiết

Không phải mọi trình tự đều nên bị loại bỏ. Có hai tình huống khác nhau:

| Tình huống | Ví dụ | Hướng thiết kế |
|---|---|---|
| Thứ tự là chi tiết triển khai | Mở file, ghi header, ghi dòng, flush, đóng file | Gộp vào một operation; implementation tự điều phối |
| Thứ tự là quy tắc nghiệp vụ | Xác thực lệnh trước khi phê duyệt; reserve trước khi capture | Biểu diễn prerequisite và trạng thái rõ ràng |

Nếu consumer không có lý do nghiệp vụ để gọi `open()` trước `write()`, không nên bắt consumer điều khiển vòng đời file. Nếu một giao dịch phải được xác thực trước khi capture, thứ tự đó là một phần của workflow và cần được mô hình hóa, không thể đơn giản bỏ đi.

Nguyên tắc thực hành: **ẩn thứ tự kỹ thuật, công bố thứ tự nghiệp vụ**. Một API tốt không yêu cầu caller biết bước nội bộ nào phải chạy trước; nhưng nó phải thể hiện rõ prerequisite mà caller thực sự chịu trách nhiệm.

## 6. Bài tập B — Thiết kế API theo một yêu cầu hoàn chỉnh

Thay vì yêu cầu consumer cấu hình và điều khiển writer, hãy định nghĩa request chứa mọi input cần cho một lần xuất báo cáo:

```java
import java.nio.file.Path;
import java.util.List;
import java.util.Objects;

record ReportRequest(
    Path destination,
    ReportFormat format,
    List<ReportRow> rows
) {
    ReportRequest {
        Objects.requireNonNull(destination, "destination");
        Objects.requireNonNull(format, "format");
        rows = List.copyOf(Objects.requireNonNull(rows, "rows"));
    }
}
```

`List.copyOf` tạo snapshot không thể sửa qua tham chiếu list ban đầu. Request vì vậy không thay đổi nếu caller tiếp tục sửa collection sau khi tạo request.

API mới chỉ cần một operation:

```java
import java.io.IOException;
import java.nio.file.Path;

public interface ReportGenerator {
    Path generate(ReportRequest request) throws IOException;
}
```

Consumer gọi:

```java
ReportRequest request = new ReportRequest(
    Path.of("out/daily-report.csv"),
    ReportFormat.CSV,
    List.of(
        new ReportRow("ORD-101", 250_000),
        new ReportRow("ORD-102", 175_000)
    )
);

Path generatedFile = reportGenerator.generate(request);
```

Consumer không cần gọi `open()`, `write()` hoặc `finish()`. API nhận đủ dữ liệu cho một lần thực hiện và tự đảm bảo vòng đời tài nguyên bên trong.

## 7. Bài tập C — Tách rendering khỏi việc ghi file

Để test nghiệp vụ xuất báo cáo mà không phụ thuộc filesystem, tách hai trách nhiệm bằng các hợp đồng nhỏ:

```java
import java.io.IOException;
import java.nio.file.Path;

public interface ReportRenderer {
    String render(ReportRequest request);
}

public interface ReportStore {
    void write(Path destination, String content) throws IOException;
}
```

`ReportRenderer` chuyển request thành nội dung. `ReportStore` chịu trách nhiệm lưu nội dung vào đích. `ReportGenerator` điều phối hai collaborator:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Objects;

public final class DefaultReportGenerator implements ReportGenerator {
    private final ReportRenderer renderer;
    private final ReportStore store;

    public DefaultReportGenerator(ReportRenderer renderer, ReportStore store) {
        this.renderer = Objects.requireNonNull(renderer);
        this.store = Objects.requireNonNull(store);
    }

    @Override
    public Path generate(ReportRequest request) throws IOException {
        Objects.requireNonNull(request, "request");
        String content = renderer.render(request);
        store.write(request.destination(), content);
        return request.destination();
    }
}
```

Không có trạng thái `opened`, `configured` hoặc `finished` trong service. Mỗi lời gọi `generate` chứa đủ dữ liệu để thực hiện độc lập. Service không giữ request trước đó, nên có thể dùng lại cho nhiều báo cáo nếu các collaborator đáp ứng hợp đồng thread-safety phù hợp.

## 8. Renderer không giữ cấu hình mutable giữa các lần gọi

Một renderer đơn giản có thể dựa vào format của request:

```java
public final class DefaultReportRenderer implements ReportRenderer {
    @Override
    public String render(ReportRequest request) {
        StringBuilder result = new StringBuilder();
        if (request.format() == ReportFormat.CSV) {
            result.append("order_id,amount_minor_units\n");
            for (ReportRow row : request.rows()) {
                result.append(row.orderId())
                    .append(',')
                    .append(row.amountMinorUnits())
                    .append('\n');
            }
        } else {
            result.append("Order ID | Amount\n");
            for (ReportRow row : request.rows()) {
                result.append(row.orderId())
                    .append(" | ")
                    .append(row.amountMinorUnits())
                    .append('\n');
            }
        }
        return result.toString();
    }
}
```

Renderer không có setter để thay format. Hai request có thể dùng hai format khác nhau mà không cần gọi `setFormat()` trước. Đây là ví dụ về việc chuyển cấu hình từ state tồn tại qua nhiều method thành input của operation.

Trong hệ thống thực tế, cần escape dấu phẩy, dấu nháy và newline theo chuẩn CSV; bài tập đang tập trung vào API và thứ tự gọi. Hãy bổ sung CSV encoder đúng chuẩn nếu triển khai thành tính năng production.

## 9. Store sở hữu vòng đời file

Implementation lưu file nên tự mở và đóng writer trong cùng operation:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FileReportStore implements ReportStore {
    @Override
    public void write(Path destination, String content) throws IOException {
        Path absolute = destination.toAbsolutePath();
        Path parent = absolute.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        try (BufferedWriter writer = Files.newBufferedWriter(
            absolute,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE
        )) {
            writer.write(content);
        }
    }
}
```

`try-with-resources` bảo đảm writer được đóng khi ghi thành công hoặc phát sinh exception. Consumer không phải nhớ gọi `close()`. Store là owner của writer vì store tạo và sử dụng nó bên trong một operation.

Nếu ứng dụng cần ghi file lớn theo streaming để tránh giữ toàn bộ nội dung trong bộ nhớ, vẫn có thể giữ một operation công khai. Ví dụ, store nhận một callback `ContentWriter` và tự mở/đóng stream trong khi gọi callback. Hợp đồng callback phải quy định rõ callback chỉ được dùng trong phạm vi lời gọi, không được giữ writer để dùng sau đó.

## 10. Bài tập D — Kiểm thử không phụ thuộc thứ tự gọi

Trước tiên, tạo fake store để quan sát kết quả mà không cần filesystem:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryReportStore implements ReportStore {
    private final Map<Path, String> files = new HashMap<>();

    @Override
    public void write(Path destination, String content) {
        files.put(destination, content);
    }

    String contentAt(Path destination) {
        return files.get(destination);
    }
}
```

Test có thể khởi tạo generator với renderer và store thay thế:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void generatesReportFromOneCompleteRequest() throws IOException {
    InMemoryReportStore store = new InMemoryReportStore();
    ReportGenerator generator = new DefaultReportGenerator(
        new DefaultReportRenderer(),
        store
    );
    Path destination = Path.of("reports/daily.csv");
    ReportRequest request = new ReportRequest(
        destination,
        ReportFormat.CSV,
        List.of(new ReportRow("ORD-1", 1200))
    );

    Path result = generator.generate(request);

    assertEquals(destination, result);
    assertEquals(
        "order_id,amount_minor_units\nORD-1,1200\n",
        store.contentAt(destination)
    );
}
```

Test không cần gọi `open()` hoặc `finish()`. Nó chỉ cung cấp một request hoàn chỉnh rồi xác minh kết quả quan sát được.

### 10.1. Gọi liên tiếp với cấu hình khác nhau

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void sameGeneratorCanHandleDifferentFormatsWithoutReset() throws IOException {
    InMemoryReportStore store = new InMemoryReportStore();
    ReportGenerator generator = new DefaultReportGenerator(
        new DefaultReportRenderer(), store
    );

    ReportRequest csv = new ReportRequest(
        Path.of("reports/a.csv"), ReportFormat.CSV,
        List.of(new ReportRow("A-1", 100))
    );
    ReportRequest text = new ReportRequest(
        Path.of("reports/b.txt"), ReportFormat.TEXT,
        List.of(new ReportRow("B-1", 200))
    );

    generator.generate(csv);
    generator.generate(text);

    assertTrue(store.contentAt(csv.destination()).startsWith("order_id,"));
    assertTrue(store.contentAt(text.destination()).startsWith("Order ID |"));
}
```

Không cần gọi `reset()` giữa hai lần. Cấu hình thuộc từng request, không nằm trong state mutable của generator.

### 10.2. Request không bị thay đổi sau khi tạo

```java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void requestCopiesTheRowsList() {
    List<ReportRow> source = new ArrayList<>();
    source.add(new ReportRow("ORD-1", 100));

    ReportRequest request = new ReportRequest(
        Path.of("report.csv"), ReportFormat.CSV, source
    );
    source.add(new ReportRow("ORD-2", 200));

    assertEquals(1, request.rows().size());
}
```

Test xác minh snapshot input không thay đổi khi caller sửa collection ban đầu.

## 11. Kiểm tra lỗi và đảm bảo không để lại state dở dang

Một API có thứ tự ngầm thường để lại state một phần nếu bước giữa thất bại. Với API mới, mỗi operation cần xác định kết quả và side effect khi lỗi xảy ra.

Hãy kiểm tra ít nhất các trường hợp:

- Request null hoặc thiếu dữ liệu bắt buộc bị từ chối trước khi ghi file.
- Renderer lỗi thì store không được gọi.
- Store lỗi thì exception được truyền hoặc chuyển thành lỗi có ý nghĩa.
- Writer vẫn được đóng khi `write()` ném exception.
- Lần gọi tiếp theo không kế thừa state dở dang của lần gọi trước.
- File đích được tạo hoặc ghi đè theo semantics đã công bố.

Có thể dùng fake renderer để xác minh thứ tự nội bộ được kiểm soát bởi service:

```java
final class FailingReportRenderer implements ReportRenderer {
    @Override
    public String render(ReportRequest request) {
        throw new IllegalStateException("Rendering failed");
    }
}
```

Một store ghi nhận lời gọi giúp kiểm tra thứ tự điều phối:

```java
final class RecordingReportStore implements ReportStore {
    private int writes;

    @Override
    public void write(Path destination, String content) {
        writes++;
    }

    int writes() {
        return writes;
    }
}
```

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void storeIsNotCalledWhenRenderingFails() {
    RecordingReportStore store = new RecordingReportStore();
    ReportGenerator generator = new DefaultReportGenerator(
        new FailingReportRenderer(), store
    );
    ReportRequest request = new ReportRequest(
        Path.of("reports/fail.csv"), ReportFormat.CSV,
        List.of(new ReportRow("ORD-9", 900))
    );

    assertThrows(IllegalStateException.class, () -> generator.generate(request));
    assertEquals(0, store.writes());
}
```

Test xác minh store không nhận lời gọi khi render thất bại. Không nên để consumer tự gọi `cleanup()` theo một protocol khác sau khi operation lỗi; operation sở hữu tài nguyên phải tự dọn phần nó đã tạo.

## 12. Khi workflow nhiều bước là thật sự cần thiết

Một số nghiệp vụ thực sự có nhiều giai đoạn mà người gọi phải quan sát hoặc quyết định giữa các bước. Ví dụ, chuyển tiền có thể cần tạo yêu cầu, xác thực, chờ phê duyệt và thực thi. Không nên gộp các bước thành một method nếu người dùng hoặc hệ thống phải đưa ra quyết định ở giữa.

Trong trường hợp đó, đừng để API biểu diễn trạng thái bằng các setter và boolean mơ hồ:

```java
transfer.setValidated(true);
transfer.setApproved(true);
transfer.execute();
```

Hãy biểu diễn trạng thái bằng type hoặc đối tượng riêng:

```java
public record TransferDraft(
    AccountId source,
    AccountId destination,
    Money amount
) {}

public record ValidatedTransfer(TransferDraft draft, ValidationToken token) {}

public record ApprovedTransfer(ValidatedTransfer transfer, ApprovalId approvalId) {}

public interface TransferWorkflow {
    ValidatedTransfer validate(TransferDraft draft);
    ApprovedTransfer approve(ValidatedTransfer transfer, ApprovalId approvalId);
    TransferReceipt execute(ApprovedTransfer transfer);
}
```

Consumer không thể truyền `TransferDraft` trực tiếp vào `execute()` vì method yêu cầu `ApprovedTransfer`. Trạng thái và prerequisite được thể hiện trong kiểu dữ liệu, giúp compiler phát hiện một số cách dùng sai.

Đối với workflow kéo dài qua nhiều request hoặc process, các record có thể cần được lưu bền vững và tái tạo từ state store. Type-state trong bộ nhớ chỉ bảo vệ cách dùng trong phạm vi compile-time; nó không thay thế kiểm tra quyền, tính hợp lệ hoặc trạng thái bền vững tại runtime.

## 13. So sánh ba cách thiết kế API

| Cách thiết kế | Ví dụ | Khi phù hợp | Rủi ro |
|---|---|---|---|
| API stateful với thứ tự ngầm | `setConfig()`, `open()`, `write()`, `finish()` | Hiếm khi phù hợp cho consumer phổ thông | Caller phải nhớ protocol và cleanup |
| Một operation nhận request đầy đủ | `generate(ReportRequest)` | Một lần thực hiện có thể được điều phối bên trong | Request có thể quá lớn nếu gộp nhiều trách nhiệm |
| API nhiều giai đoạn với state tường minh | `validate(Draft) -> approve(Validated) -> execute(Approved)` | Workflow có quyết định hoặc trạng thái nghiệp vụ thực sự | Nhiều type hơn; cần quản lý state qua process nếu kéo dài |

Không có một hình thức API phù hợp mọi tình huống. Chọn hình thức thể hiện đúng trách nhiệm và prerequisite. Đừng bắt consumer quản lý lifecycle kỹ thuật nếu implementation có thể tự làm; đừng che giấu một bước nghiệp vụ mà caller phải quyết định.

## 14. Những cách refactor dễ mắc lỗi

| Cách làm | Vì sao chưa đủ | Cách cải thiện |
|---|---|---|
| Đổi `open()` thành `start()` nhưng vẫn cần gọi trước `write()` | Chỉ đổi tên, protocol vẫn ngầm | Gộp trình tự kỹ thuật vào một operation |
| Thêm nhiều `if (state == ...)` trong mọi method | Consumer vẫn phải xử lý trạng thái runtime | Ẩn state machine hoặc dùng state type tường minh |
| Dùng singleton writer để mọi nơi gọi chung | State và thứ tự của caller tiếp tục ảnh hưởng lẫn nhau | Tạo operation stateless hoặc instance theo request |
| Thêm `reset()` sau mỗi lần dùng | Caller vẫn phải nhớ thêm một bước | Mỗi request tự chứa input, không giữ state giữa lần gọi |
| Đưa tất cả bước vào một method khổng lồ | Có thể trộn nhiều trách nhiệm và khó kiểm thử | Tách collaborator nội bộ nhưng giữ một API use case rõ |
| Tạo interface cho từng method | Tăng indirection mà không làm rõ hợp đồng | Tạo port theo trách nhiệm và consumer thực tế |
| Chỉ test đường chạy thành công | Không phát hiện resource leak hoặc state dở dang | Test lỗi ở từng bước và lần gọi tiếp theo |
| Dùng type-state cho mọi thao tác | Làm API phức tạp không cần thiết | Chỉ dùng khi các giai đoạn có ý nghĩa nghiệp vụ rõ |

## 15. Bài tập E — Thực hiện refactor

Hãy hoàn thành các nhiệm vụ sau trên mã ban đầu:

1. Ghi lại protocol gọi method và các trạng thái mà `ReportWriter` giữ.
2. Tạo `ReportRequest` bất biến gồm destination, format và danh sách row.
3. Định nghĩa `ReportGenerator.generate(request)` là operation công khai duy nhất cho một lần xuất báo cáo.
4. Tách `ReportRenderer` và `ReportStore` theo hai trách nhiệm khác nhau.
5. Đưa việc mở, ghi, flush và đóng file vào `FileReportStore`.
6. Dùng `try-with-resources` để bảo đảm cleanup khi có exception.
7. Viết fake store để kiểm thử mà không cần filesystem.
8. Viết test cho hai request khác format được xử lý liên tiếp mà không reset.
9. Viết test renderer lỗi thì store không được gọi.
10. Viết test xác minh list input được snapshot và request không bị caller sửa sau khi tạo.
11. Nếu bài toán của bạn có workflow nhiều giai đoạn thực sự, mô hình hóa prerequisite bằng state type hoặc trạng thái được kiểm tra rõ ràng.

## 16. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Consumer không cần nhớ thứ tự kỹ thuật | Chỉ gọi `generate(request)` cho một lần xuất |
| Request chứa đủ input | Destination, format và dữ liệu được cung cấp cùng lúc |
| Không giữ state giữa các request | Hai request khác format chạy liên tiếp đúng |
| Resource có owner | Store mở và đóng writer trong cùng operation |
| Cleanup an toàn khi lỗi | Test hoặc kiểm tra xác nhận writer được đóng khi ghi thất bại |
| Consumer độc lập filesystem | Use case test chạy với fake store |
| Hợp đồng rõ | Nullability, exception và overwrite behavior được xác định |
| Workflow thực sự nhiều giai đoạn vẫn an toàn | State/prerequisite được biểu diễn rõ thay vì boolean hoặc thứ tự ngầm |

## 17. Gợi ý triển khai theo từng bước nhỏ

Nếu chưa biết bắt đầu từ đâu, hãy thực hiện theo trình tự:

1. Tạo request object trước, giữ nguyên API cũ tạm thời.
2. Viết renderer thuần nhận request và trả nội dung.
3. Viết store sở hữu file writer và cleanup.
4. Tạo `ReportGenerator` nhận renderer và store qua constructor.
5. Viết test cho API mới trước khi chuyển consumer.
6. Chuyển một consumer sang `generate(request)` và xác nhận output tương đương.
7. Chuyển các consumer còn lại.
8. Xóa setter và lifecycle method cũ khi không còn caller.
9. Chạy lại test của use case và integration test cho file store trong pipeline dự án.

Không giữ song song hai API lâu hơn cần thiết. Nếu phải hỗ trợ consumer cũ trong giai đoạn chuyển đổi, đánh dấu API cũ deprecated, ghi rõ thời điểm loại bỏ và tránh để implementation mới tiếp tục phụ thuộc vào protocol cũ.

## 18. Câu hỏi tự đánh giá

1. Điều gì khiến `ReportWriter` có temporal coupling dù mỗi method có tên rõ ràng?
2. Vì sao chuyển `open()` thành `start()` không giải quyết vấn đề?
3. Những input nào nên thuộc `ReportRequest` thay vì field mutable của service?
4. Vì sao `ReportStore` nên sở hữu `BufferedWriter`?
5. Nếu renderer lỗi, store có nên được gọi không? Vì sao?
6. Làm thế nào để bảo đảm một request không bị ảnh hưởng bởi việc caller sửa list sau khi tạo?
7. Khi nào nên gộp nhiều bước vào một operation và khi nào nên biểu diễn state transition riêng?
8. Type-state giúp gì và không giúp gì khi workflow kéo dài qua nhiều process?
9. Những test nào chứng minh API không còn phụ thuộc vào thứ tự gọi ngầm?
10. Khi nào việc thêm abstraction làm tăng độ phức tạp mà không giảm coupling?

## 19. Checklist rà soát API trước khi hoàn tất

- API có yêu cầu gọi `initialize`, `configure`, `open`, `start` hoặc `reset` trước một method khác không?
- Caller có phải nhớ gọi `close`, `finish`, `commit` hoặc `cleanup` để tránh rò tài nguyên không?
- Có thể nhận tất cả input cần thiết qua một request bất biến không?
- Trạng thái nội bộ có thể được giữ bên trong một operation không?
- Nếu nhiều bước là quy tắc nghiệp vụ, prerequisite có được biểu diễn tường minh không?
- Gọi operation hai lần có tạo kết quả độc lập hoặc có semantics idempotent rõ ràng không?
- Một request lỗi có ảnh hưởng tới lần gọi kế tiếp không?
- Tài nguyên được tạo và đóng bởi cùng owner không?
- Test có thể gọi API từ trạng thái mới mà không chạy setup protocol không?
- Test có bao phủ lỗi giữa chừng và cleanup không?
- Consumer có cần biết implementation detail hoặc state transition nội bộ không?

## Kết luận

Một API liên kết lỏng không bắt consumer ghi nhớ trình tự kỹ thuật ẩn trong implementation. Với một thao tác có thể hoàn tất trong một lần yêu cầu, hãy nhận input đầy đủ qua request và để implementation tự điều phối các bước, quản lý tài nguyên và cleanup. Khi thứ tự là quy tắc nghiệp vụ thực sự, hãy thể hiện prerequisite bằng hợp đồng và trạng thái tường minh để cách dùng sai dễ bị phát hiện. Kiểm thử nhiều request liên tiếp, các nhánh lỗi và khả năng thay collaborator sẽ cho thấy API đã giảm temporal coupling hay chỉ chuyển protocol sang một chỗ khác.
