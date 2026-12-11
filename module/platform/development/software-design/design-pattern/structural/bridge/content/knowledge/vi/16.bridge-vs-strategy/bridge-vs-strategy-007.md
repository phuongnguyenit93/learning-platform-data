# Kết hợp Strategy trong abstraction hoặc implementation để thay một thuật toán nội bộ

Bridge và Strategy có thể xuất hiện cùng nhau trong một thiết kế vì chúng giải quyết hai vấn đề khác nhau. Bridge tách hành vi cấp cao khỏi cơ chế triển khai để hai chiều biến thể có thể phát triển độc lập. Strategy đóng gói một họ thuật toán có thể thay thế cho cùng một nhiệm vụ. Một đối tượng Abstraction hoặc Concrete Implementor của Bridge có thể giữ Strategy bên trong để thay thuật toán mà không làm thay đổi hợp đồng Bridge.

Bài học này dùng hệ thống xuất báo cáo. Abstraction đại diện cho loại báo cáo; Implementor đại diện cho nơi nhận và lưu kết quả. Ta đặt một Strategy ở phía Abstraction để quyết định nội dung nào được đưa vào báo cáo, và một Strategy khác bên trong Concrete Implementor để quyết định cách nén dữ liệu khi lưu. Hai Strategy thay đổi thuật toán nội bộ của từng phía mà không thay thế quan hệ Bridge.

## 1. Phân biệt hai mục tiêu trước khi kết hợp

Bridge tập trung vào hai chiều thay đổi độc lập:

- **Abstraction:** loại báo cáo và hành vi cấp cao, chẳng hạn báo cáo doanh thu hoặc báo cáo sự cố.
- **Implementor:** cách chuyển kết quả báo cáo đến nơi lưu hoặc nơi nhận, chẳng hạn console hoặc kho nhớ.

Strategy tập trung vào một nhiệm vụ có nhiều thuật toán tương đương về mục đích:

- Chính sách chọn nội dung: hiển thị tất cả mục hoặc chỉ các mục công khai.
- Cách nén dữ liệu: không nén hoặc nén bằng GZIP.

| Mẫu | Câu hỏi thiết kế | Vai trò trong ví dụ |
|---|---|---|
| Bridge | Làm sao tách loại báo cáo khỏi nơi nhận kết quả? | `ReportExporter` giữ `ReportDestination`. |
| Strategy ở phía Abstraction | Có những thuật toán nào để chọn nội dung báo cáo? | `VisibilityPolicy` lọc các mục trước khi xuất. |
| Strategy ở phía Implementor | Có những thuật toán nào để mã hóa dữ liệu lưu trữ? | `CompressionStrategy` nén nội dung bên trong `MemoryReportDestination`. |

Không nên xem `VisibilityPolicy` hoặc `CompressionStrategy` là Implementor của Bridge. Chúng không phải hợp đồng nối hai chiều chính. Chúng là các collaborator chuyên biệt để thay thuật toán trong một trách nhiệm cụ thể.

## 2. Đặt Strategy bên trong Abstraction

Một thuật toán thuộc phía Abstraction khi nó ảnh hưởng đến chính sách hoặc hành vi cấp cao mà client yêu cầu. Trong hệ thống báo cáo, việc chọn mục nào được phép xuất là chính sách nội dung. Nó không phụ thuộc vào kết quả sẽ được gửi đến console hay kho lưu trữ.

Ta có thể định nghĩa:

```java
interface VisibilityPolicy {
    List<Entry> select(List<Entry> entries);
}
```

Các Strategy cụ thể có thể là:

- `AllEntriesPolicy`: giữ lại mọi mục.
- `PublicOnlyPolicy`: loại bỏ các mục được đánh dấu là bí mật.

`ReportExporter` giữ một `VisibilityPolicy` và sử dụng nó trước khi ủy quyền kết quả cho `ReportDestination`. Khi thay `AllEntriesPolicy` bằng `PublicOnlyPolicy`, quy tắc chọn nội dung thay đổi nhưng loại báo cáo và implementor đích vẫn giữ nguyên.

```mermaid
flowchart TD
    CLIENT[Client] --> ABS[ReportExporter<br/>Abstraction]
    ABS --> POLICY[VisibilityPolicy<br/>Strategy nội bộ]
    POLICY --> DATA[Danh sách mục được chọn]
    DATA --> IMPL[ReportDestination<br/>Implementor]
    IMPL --> DEST1[ConsoleDestination]
    IMPL --> DEST2[MemoryReportDestination]
```

Strategy ở phía Abstraction nên mô tả thuật toán cấp cao có ý nghĩa trong ngữ cảnh nghiệp vụ. Ví dụ, chính sách che dữ liệu nhạy cảm hoặc chọn khoảng thời gian báo cáo thường thuộc phía này. Quy tắc nén byte, ghi file hoặc quản lý kết nối thuộc cơ chế triển khai và thường không nên xuất hiện trong API của Abstraction.

## 3. Đặt Strategy bên trong Concrete Implementor

Một thuật toán thuộc phía triển khai khi nó quyết định cách Concrete Implementor thực hiện nhiệm vụ kỹ thuật của mình. `MemoryReportDestination` có trách nhiệm lưu nội dung. Nó có thể lưu nguyên văn hoặc nén nội dung trước khi ghi vào bộ nhớ.

Ta định nghĩa:

```java
interface CompressionStrategy {
    byte[] compress(byte[] input);
}
```

`NoCompression` trả về bản sao dữ liệu ban đầu; `GzipCompression` nén byte bằng GZIP. `MemoryReportDestination` giữ một `CompressionStrategy` và sử dụng nó trước khi lưu. Abstraction vẫn chỉ gọi `ReportDestination.write(...)`; nó không cần biết dữ liệu có được nén hay không.

```mermaid
flowchart TD
    ABS[ReportExporter<br/>Abstraction] --> IMPL[MemoryReportDestination<br/>Concrete Implementor]
    IMPL --> COMP[CompressionStrategy<br/>Strategy nội bộ]
    COMP --> RAW[NoCompression]
    COMP --> GZIP[GzipCompression]
    IMPL --> STORE[(Byte storage)]
```

Khi đổi `NoCompression` sang `GzipCompression`, cơ chế lưu thay đổi bên trong implementor. Hợp đồng `ReportDestination` và API của `ReportExporter` không cần thay đổi.

## 4. Cấu trúc kết hợp tổng thể

Trong ví dụ, Bridge có một đường nối chính: `ReportExporter` giữ `ReportDestination`. Hai Strategy được đặt bên trong hai phía khác nhau:

```mermaid
classDiagram
    class ReportExporter {
        <<Abstraction>>
        -ReportDestination destination
        -VisibilityPolicy visibilityPolicy
        +export(data)
        +changeVisibilityPolicy(policy)
    }
    class SalesReportExporter {
        <<Refined Abstraction>>
    }
    class IncidentReportExporter {
        <<Refined Abstraction>>
    }
    class ReportDestination {
        <<Implementor>>
        +write(key, content)
    }
    class ConsoleDestination {
        <<Concrete Implementor>>
    }
    class MemoryReportDestination {
        <<Concrete Implementor>>
        -CompressionStrategy compressionStrategy
        +changeCompressionStrategy(strategy)
    }
    class VisibilityPolicy {
        <<Strategy>>
        +select(entries)
    }
    class CompressionStrategy {
        <<Strategy>>
        +compress(bytes)
    }
    ReportExporter <|-- SalesReportExporter
    ReportExporter <|-- IncidentReportExporter
    ReportDestination <|.. ConsoleDestination
    ReportDestination <|.. MemoryReportDestination
    ReportExporter o--> ReportDestination : Bridge composition
    ReportExporter o--> VisibilityPolicy : internal algorithm
    MemoryReportDestination o--> CompressionStrategy : internal algorithm
```

Sơ đồ giúp phân biệt ba quan hệ:

1. Kế thừa từ `ReportExporter` đến các refined abstraction thể hiện chiều biến thể của Abstraction.
2. Composition từ `ReportExporter` đến `ReportDestination` là điểm nối Bridge.
3. Composition đến các Strategy chỉ thay thuật toán nội bộ của một trách nhiệm cụ thể.

## 5. Ví dụ Java hoàn chỉnh

Ví dụ dưới đây dùng Java 17. Chương trình kết hợp Bridge với hai Strategy: `VisibilityPolicy` trong Abstraction và `CompressionStrategy` trong Concrete Implementor. Các Strategy có thể được thay lúc chạy bằng phương thức cấu hình tương ứng. Ví dụ chạy đơn luồng để tập trung vào quan hệ thiết kế.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.zip.GZIPOutputStream;

public class BridgeWithStrategyDemo {
    record Entry(String text, boolean confidential) {
        Entry {
            Objects.requireNonNull(text, "text");
        }
    }

    record ReportData(String id, String title, List<Entry> entries) {
        ReportData {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(title, "title");
            entries = List.copyOf(entries);
        }
    }

    // Strategy ở phía Abstraction: chọn mục nào được xuất.
    interface VisibilityPolicy {
        List<Entry> select(List<Entry> entries);
    }

    static final class AllEntriesPolicy implements VisibilityPolicy {
        @Override
        public List<Entry> select(List<Entry> entries) {
            return List.copyOf(entries);
        }
    }

    static final class PublicOnlyPolicy implements VisibilityPolicy {
        @Override
        public List<Entry> select(List<Entry> entries) {
            return entries.stream()
                .filter(entry -> !entry.confidential())
                .toList();
        }
    }

    // Strategy bên trong Concrete Implementor: cách nén byte.
    interface CompressionStrategy {
        byte[] compress(byte[] input);
    }

    static final class NoCompression implements CompressionStrategy {
        @Override
        public byte[] compress(byte[] input) {
            return input.clone();
        }
    }

    static final class GzipCompression implements CompressionStrategy {
        @Override
        public byte[] compress(byte[] input) {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
                gzip.write(input);
            } catch (IOException exception) {
                throw new UncheckedIOException("Không thể nén nội dung báo cáo", exception);
            }
            return output.toByteArray();
        }
    }

    // Implementor của Bridge: nơi nhận nội dung báo cáo.
    interface ReportDestination {
        void write(String key, String content);
    }

    static final class ConsoleDestination implements ReportDestination {
        @Override
        public void write(String key, String content) {
            System.out.println("--- " + key + " ---");
            System.out.println(content);
        }
    }

    // Concrete Implementor có Strategy riêng cho cơ chế lưu trữ.
    static final class MemoryReportDestination implements ReportDestination {
        private final Map<String, byte[]> storage = new LinkedHashMap<>();
        private volatile CompressionStrategy compressionStrategy;

        MemoryReportDestination(CompressionStrategy compressionStrategy) {
            this.compressionStrategy = Objects.requireNonNull(
                compressionStrategy, "compressionStrategy"
            );
        }

        @Override
        public void write(String key, String content) {
            CompressionStrategy selected = compressionStrategy;
            byte[] input = content.getBytes(StandardCharsets.UTF_8);
            storage.put(key, selected.compress(input));
        }

        public void changeCompressionStrategy(CompressionStrategy strategy) {
            compressionStrategy = Objects.requireNonNull(strategy, "strategy");
        }

        public int storedSize(String key) {
            byte[] bytes = storage.get(key);
            if (bytes == null) {
                throw new IllegalArgumentException("Không tìm thấy báo cáo: " + key);
            }
            return bytes.length;
        }
    }

    // Abstraction: phối hợp chính sách nội dung với Implementor.
    abstract static class ReportExporter {
        private final ReportDestination destination;
        private volatile VisibilityPolicy visibilityPolicy;

        protected ReportExporter(
            ReportDestination destination,
            VisibilityPolicy visibilityPolicy
        ) {
            this.destination = Objects.requireNonNull(destination, "destination");
            this.visibilityPolicy = Objects.requireNonNull(
                visibilityPolicy, "visibilityPolicy"
            );
        }

        public final void export(ReportData data) {
            VisibilityPolicy selectedPolicy = visibilityPolicy;
            List<Entry> selectedEntries = selectedPolicy.select(data.entries());

            StringBuilder document = new StringBuilder()
                .append(reportType())
                .append(" report: ")
                .append(data.title())
                .append('\n');

            for (Entry entry : selectedEntries) {
                document.append("- ").append(entry.text()).append('\n');
            }

            destination.write(reportType().toLowerCase() + "-" + data.id(),
                document.toString());
        }

        public final void changeVisibilityPolicy(VisibilityPolicy policy) {
            visibilityPolicy = Objects.requireNonNull(policy, "policy");
        }

        protected abstract String reportType();
    }

    // Refined Abstraction.
    static final class SalesReportExporter extends ReportExporter {
        SalesReportExporter(
            ReportDestination destination,
            VisibilityPolicy visibilityPolicy
        ) {
            super(destination, visibilityPolicy);
        }

        @Override
        protected String reportType() {
            return "SALES";
        }
    }

    // Refined Abstraction khác, dùng lại các implementor và Strategy.
    static final class IncidentReportExporter extends ReportExporter {
        IncidentReportExporter(
            ReportDestination destination,
            VisibilityPolicy visibilityPolicy
        ) {
            super(destination, visibilityPolicy);
        }

        @Override
        protected String reportType() {
            return "INCIDENT";
        }
    }

    public static void main(String[] args) {
        ReportData data = new ReportData(
            "2026-12",
            "Tổng kết tháng",
            List.of(
                new Entry("Doanh thu đạt 250 triệu đồng", false),
                new Entry("Thông tin định danh khách hàng", true)
            )
        );

        MemoryReportDestination archive =
            new MemoryReportDestination(new NoCompression());
        ReportExporter sales = new SalesReportExporter(
            archive, new AllEntriesPolicy()
        );

        // Cùng Bridge composition, thuật toán chọn nội dung là AllEntries.
        sales.export(data);
        int plainSize = archive.storedSize("sales-2026-12");

        // Thay Strategy bên trong Concrete Implementor.
        archive.changeCompressionStrategy(new GzipCompression());
        sales.export(data);
        int compressedSize = archive.storedSize("sales-2026-12");

        // Thay Strategy bên trong Abstraction.
        sales.changeVisibilityPolicy(new PublicOnlyPolicy());
        sales.export(data);

        System.out.println("Plain bytes: " + plainSize);
        System.out.println("GZIP bytes: " + compressedSize);

        // Abstraction khác, Implementor khác, cùng hợp đồng Bridge.
        ReportExporter incident = new IncidentReportExporter(
            new ConsoleDestination(), new AllEntriesPolicy()
        );
        incident.export(data);
    }
}
```

Lưu mã vào `BridgeWithStrategyDemo.java`, biên dịch và chạy bằng JDK 17 trở lên:

```bash
javac BridgeWithStrategyDemo.java
java BridgeWithStrategyDemo
```

Kết quả minh họa cho thấy cùng `SalesReportExporter` và cùng `MemoryReportDestination` có thể dùng `NoCompression` rồi chuyển sang `GzipCompression`. Sau đó, chính sách nội dung của exporter đổi từ `AllEntriesPolicy` sang `PublicOnlyPolicy`. Quan hệ Bridge giữa exporter và destination không đổi trong cả hai lần thay Strategy.

Kích thước GZIP không nhất thiết luôn nhỏ hơn dữ liệu gốc với nội dung rất ngắn; phần header và metadata của định dạng nén cũng chiếm byte. Ví dụ đo kích thước để minh họa nơi thuật toán được thay, không khẳng định GZIP luôn tiết kiệm dung lượng.

## 6. Lần theo hai loại thay thế Strategy

### Thay Strategy trong Abstraction

Khi gọi `sales.changeVisibilityPolicy(new PublicOnlyPolicy())`:

1. Client chọn một chính sách nội dung mới.
2. `ReportExporter` thay tham chiếu `VisibilityPolicy` nội bộ.
3. Lần gọi `export()` tiếp theo dùng chính sách mới để chọn các mục.
4. Kết quả vẫn được gửi qua cùng `ReportDestination`.

Định dạng hoặc nơi nhận kết quả không bị thay đổi. Đây là thay đổi thuật toán chính sách của Abstraction.

### Thay Strategy trong Concrete Implementor

Khi gọi `archive.changeCompressionStrategy(new GzipCompression())`:

1. Client cấu hình một thuật toán nén khác cho kho lưu trữ.
2. `MemoryReportDestination` thay tham chiếu `CompressionStrategy` nội bộ.
3. Lần gọi `write(...)` tiếp theo chuyển nội dung sang byte rồi dùng GZIP trước khi lưu.
4. `ReportExporter` vẫn gọi đúng hợp đồng `ReportDestination.write(...)`.

Đây là thay đổi thuật toán lưu trữ bên trong Concrete Implementor. Abstraction không cần biết thuật toán nén nào đang được dùng.

## 7. Khi nào nên đặt Strategy ở phía nào?

Hãy dựa vào trách nhiệm của thuật toán:

| Thuật toán quyết định... | Vị trí phù hợp | Ví dụ |
|---|---|---|
| Nội dung hoặc chính sách mà client yêu cầu | Abstraction | Lọc dữ liệu bí mật, chọn kỳ báo cáo, tính mức ưu tiên. |
| Cách thực hiện một thao tác kỹ thuật | Concrete Implementor | Nén byte, retry kết nối, chia lô ghi, chọn bộ mã hóa. |
| Một nhiệm vụ được nhiều phía dùng chung nhưng có cùng ngữ nghĩa | Thành phần Strategy riêng, được truyền vào nơi cần dùng | Chính sách chuẩn hóa tên file được nhiều destination sử dụng. |
| Toàn bộ cơ chế triển khai có nhiều biến thể độc lập với abstraction | Implementor của Bridge | Lưu vào file, gửi qua HTTP, ghi vào kho đối tượng. |

Một phép thử hữu ích là hỏi: nếu thay thuật toán này, client có đang yêu cầu một hành vi nghiệp vụ khác không? Nếu có, thuật toán có thể thuộc phía Abstraction. Nếu client vẫn yêu cầu cùng một hành vi nhưng hệ thống thực hiện kỹ thuật theo cách khác, thuật toán thường thuộc phía Implementor.

Ví dụ, “chỉ xuất dữ liệu công khai” là chính sách nghiệp vụ, còn “nén dữ liệu trước khi lưu” là chi tiết kỹ thuật. Đặt chúng đúng phía giúp API không bị rò rỉ chi tiết triển khai.

## 8. Strategy không phải là Implementor của Bridge

Hai interface có thể trông giống nhau vì đều được hiện thực bởi nhiều lớp và có thể được thay qua composition. Tuy nhiên, chúng có vai trò khác nhau:

| Tiêu chí | Implementor của Bridge | Strategy |
|---|---|---|
| Mục đích | Tạo ranh giới giữa abstraction và cơ chế triển khai. | Đóng gói các thuật toán thay thế cho một nhiệm vụ. |
| Phạm vi | Một chiều biến thể chính trong cấu trúc Bridge. | Một điểm thay thế thuật toán bên trong context. |
| Quan hệ | Abstraction giữ Implementor và ủy quyền hành vi nền tảng. | Context giữ Strategy và gọi thuật toán được chọn. |
| Câu hỏi thiết kế | “Cơ chế triển khai nào có thể phục vụ abstraction này?” | “Thuật toán nào có thể thực hiện nhiệm vụ này?” |
| Trong ví dụ | `ReportDestination` | `VisibilityPolicy`, `CompressionStrategy` |

`MemoryReportDestination` là Concrete Implementor vì nó hiện thực `ReportDestination`. `GzipCompression` không phải Concrete Implementor của Bridge; nó chỉ hiện thực `CompressionStrategy` để thay thuật toán nén nội bộ của `MemoryReportDestination`.

Tương tự, `PublicOnlyPolicy` không phải một loại `ReportExporter`. Nó không thay thế `SalesReportExporter` hay `IncidentReportExporter`; nó chỉ quyết định tập mục mà exporter sử dụng.

## 9. Khi nào kết hợp cả hai mẫu là hợp lý?

Kết hợp Bridge và Strategy có ích khi:

- Hệ thống đã có hai chiều biến thể độc lập cần được tách bằng Bridge.
- Một phía của Bridge có một thuật toán nội bộ với nhiều cách thực hiện hợp lệ.
- Thuật toán đó có thể được kiểm thử và thay thế riêng mà không làm thay đổi hợp đồng Bridge.
- Cấu hình thuật toán không buộc các lớp phải biết concrete class của phía còn lại.

Không nên thêm Strategy chỉ vì một phương thức có vài dòng `if`. Nếu thuật toán không có khả năng thay đổi độc lập, không có nhiều cách thực hiện thực tế hoặc không cần kiểm thử riêng, một phương thức nội bộ đơn giản có thể dễ đọc hơn.

## 10. Các lỗi thiết kế khi kết hợp Bridge và Strategy

- **Dùng Strategy thay cho Implementor:** nếu một Strategy bị buộc phải đại diện cho toàn bộ cơ chế lưu trữ, Bridge có thể bị mất ranh giới rõ ràng giữa abstraction và implementation.
- **Đưa chi tiết kỹ thuật vào Strategy của Abstraction:** ví dụ `VisibilityPolicy` biết GZIP hoặc đường dẫn lưu file. Điều này làm chính sách nghiệp vụ phụ thuộc cơ chế triển khai.
- **Đưa chính sách nghiệp vụ xuống Strategy của implementor:** ví dụ `CompressionStrategy` tự quyết định ẩn dữ liệu khách hàng. Điều này trộn chính sách nội dung với kỹ thuật nén.
- **Tạo một Strategy cho mọi cặp Bridge:** các lớp như `SalesHtmlPublicGzipStrategy` hoặc `IncidentPdfPrivateZipStrategy` thường là dấu hiệu các chiều đã bị ghép trở lại.
- **Thay Strategy trong lúc một thao tác đang chạy mà không xác định quy tắc:** mỗi thao tác nên dùng một tham chiếu Strategy nhất quán. Nếu nhiều luồng cùng cấu hình hoặc thực thi, cần chính sách đồng bộ và an toàn trạng thái.
- **Để Strategy rỗng hoặc trả kết quả giả:** một thuật toán không hỗ trợ yêu cầu nên báo lỗi rõ ràng hoặc không được cung cấp như lựa chọn hợp lệ.

## 11. Kiểm thử Bridge và Strategy riêng biệt

Hai ranh giới cho phép kiểm thử theo các mức khác nhau:

1. **Kiểm thử Strategy:** xác nhận `PublicOnlyPolicy` loại đúng mục bí mật; xác nhận `GzipCompression` tạo dữ liệu có thể giải nén về nội dung ban đầu.
2. **Kiểm thử Concrete Implementor:** xác nhận `MemoryReportDestination` lưu đúng key và dùng Strategy nén đã cấu hình.
3. **Kiểm thử Abstraction:** truyền một `ReportDestination` giả và một `VisibilityPolicy` giả để xác nhận `ReportExporter` gửi đúng nội dung đã chọn.
4. **Kiểm thử tổ hợp Bridge:** kết hợp nhiều loại exporter với nhiều destination để xác nhận hai chiều vẫn có thể dùng chéo.
5. **Kiểm thử thay Strategy:** thay chính sách nội dung hoặc thuật toán nén rồi xác nhận lần gọi kế tiếp dùng thuật toán mới, trong khi hợp đồng Bridge không đổi.

Không cần lặp lại mọi tổ hợp của tất cả Strategy nếu chúng độc lập và đã có contract test. Tập trung kiểm tra các điểm kết nối và một số tổ hợp đại diện, đặc biệt khi có trạng thái hoặc side effect.

## 12. Quy trình thiết kế

Khi muốn kết hợp Strategy trong một Bridge, hãy thực hiện theo trình tự:

1. Xác định hai chiều biến thể chính và thiết kế Abstraction–Implementor trước.
2. Liệt kê thuật toán nội bộ nào có nhiều cách thực hiện và có lý do thay đổi riêng.
3. Xác định thuật toán thuộc chính sách cấp cao hay cơ chế kỹ thuật.
4. Đặt Strategy ở phía Abstraction hoặc bên trong Concrete Implementor theo trách nhiệm đó.
5. Giữ hợp đồng Bridge độc lập với các concrete Strategy.
6. Quyết định Strategy được cố định khi khởi tạo hay có thể thay lúc chạy.
7. Kiểm thử Strategy riêng, sau đó kiểm thử cách Bridge sử dụng Strategy.
8. Kiểm tra xem số lượng tổ hợp có tăng thành các lớp kết hợp riêng hay không; nếu có, xem lại ranh giới.

## 13. Ghi nhớ

- Bridge tách hai chiều biến thể chính; Strategy thay một thuật toán bên trong một trách nhiệm cụ thể.
- Strategy có thể nằm trong Abstraction khi thuật toán quyết định chính sách cấp cao, hoặc trong Concrete Implementor khi thuật toán quyết định cách thực thi kỹ thuật.
- `ReportDestination` là Implementor của Bridge; `VisibilityPolicy` và `CompressionStrategy` là các Strategy nội bộ.
- Thay Strategy không nhất thiết thay Abstraction hoặc Implementor; hợp đồng Bridge có thể giữ nguyên.
- Giữ chính sách nghiệp vụ ở phía Abstraction và chi tiết kỹ thuật ở phía Implementor.
- Kết hợp hai mẫu khi mỗi mẫu giải quyết một lý do thay đổi thực sự; tránh tạo Strategy hoặc lớp kết hợp chỉ để tăng số lượng abstraction.
