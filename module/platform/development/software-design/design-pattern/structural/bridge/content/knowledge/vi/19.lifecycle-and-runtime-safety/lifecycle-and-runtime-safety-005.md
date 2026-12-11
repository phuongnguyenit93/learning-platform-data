# Phân tích an toàn luồng khi nhiều abstraction dùng chung implementation có trạng thái

Trong Bridge, mỗi abstraction giữ một implementor qua composition. Quan hệ này không bắt buộc mỗi abstraction phải có một implementor riêng: nhiều abstraction có thể cùng tham chiếu đến một instance. Nếu implementor có trạng thái thay đổi, các lời gọi đồng thời từ nhiều abstraction có thể tranh chấp dữ liệu, ghi đè cấu hình hoặc quan sát trạng thái chưa nhất quán.

Vì vậy, khi chia sẻ implementor, cần xác định rõ ai sở hữu trạng thái, thao tác nào phải nguyên tử, cách đồng bộ nằm ở đâu và ai quản lý vòng đời tài nguyên. Khóa riêng từng abstraction thường không bảo vệ được trạng thái dùng chung, bởi các abstraction khác nhau không dùng cùng một khóa. Bài học này phân tích các rủi ro đó bằng một kho báo cáo được nhiều abstraction dùng chung, sau đó xây dựng cách triển khai an toàn và cách kiểm thử dưới tải đồng thời.

## 1. Chia sẻ implementor có nghĩa là chia sẻ trạng thái

Giả sử ứng dụng có `SalesReportExporter` và `IncidentReportExporter`. Cả hai đều là refined abstraction của `ReportExporter`, và cả hai cùng ghi kết quả vào một `SharedMemoryDestination`.

```mermaid
classDiagram
    class ReportExporter {
        <<Abstraction>>
        -ReportDestination destination
        +export(data)
    }
    class SalesReportExporter {
        <<Refined Abstraction>>
    }
    class IncidentReportExporter {
        <<Refined Abstraction>>
    }
    class ReportDestination {
        <<Implementor>>
        +write(key, data)
    }
    class SharedMemoryDestination {
        <<Stateful Concrete Implementor>>
        -Map storage
        -long nextSequence
    }
    ReportExporter <|-- SalesReportExporter
    ReportExporter <|-- IncidentReportExporter
    ReportDestination <|.. SharedMemoryDestination
    ReportExporter o--> ReportDestination : composition
```

Composition root tạo một destination rồi truyền cùng instance đó vào cả hai exporter:

```java
SharedMemoryDestination shared = new SharedMemoryDestination();
ReportExporter sales = new SalesReportExporter(shared);
ReportExporter incidents = new IncidentReportExporter(shared);
```

Hai abstraction có thể chạy trên hai luồng khác nhau nhưng cùng gọi `write(...)` trên một đối tượng. Vì vậy, trạng thái như map lưu báo cáo, bộ đếm sequence, bộ đệm, cache hoặc cấu hình bên trong destination là trạng thái dùng chung.

Hãy phân biệt ba trường hợp:

| Cách wiring | Trạng thái được chia sẻ? | Hệ quả |
|---|---|---|
| Mỗi abstraction nhận một instance implementor riêng | Thường không chia sẻ trạng thái trong bộ nhớ giữa hai instance | Có thể giảm tranh chấp, nhưng tăng số tài nguyên và cần quản lý vòng đời riêng. |
| Nhiều abstraction nhận cùng một instance | Có | Implementor phải hỗ trợ cách truy cập đồng thời mà ứng dụng cho phép. |
| Nhiều abstraction nhận các wrapper khác nhau nhưng wrapper cùng gọi một backend dùng chung | Có ở backend | Khóa riêng trong từng wrapper không bảo vệ được trạng thái chung ở backend. |

Chia sẻ một implementor là lựa chọn hợp lệ và thường cần thiết khi nó đại diện cho một kho dữ liệu, connection pool, thiết bị hoặc dịch vụ dùng chung. Điều quan trọng là hợp đồng và cách triển khai phải quy định rõ khả năng truy cập đồng thời.

## 2. Những lỗi có thể xảy ra khi implementor có trạng thái

### Mất cập nhật ở bộ đếm

Giả sử implementor cấp số thứ tự cho mỗi báo cáo:

```java
long nextSequence;

long next() {
    return ++nextSequence;
}
```

Phép `++` không phải một thao tác nguyên tử. Hai luồng có thể cùng đọc giá trị cũ, cùng tính ra một giá trị mới và ghi lại. Kết quả có thể có số thứ tự trùng hoặc mất một lần tăng.

### Cấu trúc dữ liệu không an toàn luồng

Nếu implementor dùng `HashMap` thông thường và nhiều luồng cùng gọi `put`, `get` hoặc duyệt map mà không đồng bộ, dữ liệu có thể bị mất hoặc quan sát không nhất quán. Việc mỗi exporter có một khóa riêng không giải quyết vấn đề vì cả hai vẫn truy cập cùng map.

### Cập nhật nhiều trường không nhất quán

Một implementor có thể giữ `compression`, `charset` và `formatVersion`. Nếu các trường được cập nhật độc lập trong khi luồng khác đang ghi dữ liệu, một thao tác có thể dùng cấu hình pha trộn: codec mới nhưng version cũ. `volatile` trên từng trường chỉ đảm bảo khả năng nhìn thấy giá trị mới; nó không làm cho cả nhóm cập nhật trở thành một giao dịch nguyên tử.

### Thao tác nhiều bước bị xen kẽ

Giả sử `write` thực hiện ba bước: cấp sequence, ghi metadata và ghi payload. Nếu các luồng xen kẽ giữa các bước, metadata của báo cáo này có thể gắn với payload của báo cáo khác. Mỗi lời gọi phương thức riêng lẻ có thể an toàn, nhưng toàn bộ thao tác nghiệp vụ vẫn không nguyên tử.

### Đóng tài nguyên quá sớm

Nếu hai abstraction cùng dùng một implementor có connection hoặc file handle, một abstraction gọi `close()` khi kết thúc có thể làm abstraction còn lại thất bại. Chia sẻ instance cũng đồng nghĩa cần xác định rõ ai sở hữu và đóng tài nguyên đó.

## 3. Vì sao khóa ở abstraction thường không đủ?

Một lỗi phổ biến là đồng bộ hóa phương thức của từng lớp con:

```java
 synchronized void export(ReportData data) {
     destination.write(data);
 }
```

Nếu `sales` và `incidents` là hai đối tượng khác nhau, mỗi đối tượng có monitor `this` riêng. Hai luồng gọi hai exporter vẫn có thể chạy đồng thời và cùng truy cập destination. Khóa không được chia sẻ nên không bảo vệ trạng thái implementor.

Khóa cần đặt ở ranh giới sở hữu trạng thái cần bảo vệ. Nếu map và sequence thuộc `SharedMemoryDestination`, chính implementor phải phối hợp các thao tác truy cập chúng. Một lựa chọn khác là dùng cấu trúc dữ liệu đồng thời phù hợp, nhưng vẫn phải xem xét các bất biến trải qua nhiều thao tác.

```mermaid
flowchart TD
    A[SalesReportExporter] -->|lock A| D[SharedMemoryDestination]
    B[IncidentReportExporter] -->|lock B| D
    D --> S[Map và sequence dùng chung]
    NOTE[Hai lock khác nhau không tuần tự hóa truy cập vào cùng trạng thái]
    A -.-> NOTE
    B -.-> NOTE
```

Đừng khóa rộng toàn bộ abstraction chỉ để bảo vệ một map bên trong implementor. Cách đó có thể làm giảm song song ở mỗi exporter nhưng vẫn không giải quyết được những đường truy cập khác đến cùng implementor.

## 4. Chọn chiến lược an toàn theo loại trạng thái

Không phải mọi implementor đều cần `synchronized`. Trước tiên hãy xác định trạng thái có thực sự thay đổi và được chia sẻ hay không.

| Loại implementor | Cách thiết kế thường phù hợp | Điều cần kiểm tra |
|---|---|---|
| Stateless, chỉ tính toán từ tham số | Có thể chia sẻ instance nếu các dependency cũng an toàn luồng | Không giữ buffer hoặc biến mutable dùng chung giữa các lần gọi. |
| Có cấu hình bất biến sau constructor | Constructor injection và trường `final` | Đối tượng cấu hình được truyền vào cũng phải bất biến hoặc an toàn luồng. |
| Có trạng thái mutable nhỏ với bất biến nhiều bước | Khóa riêng bên trong implementor | Mọi truy cập liên quan phải dùng cùng khóa và cùng phạm vi nguyên tử. |
| Có nhiều thao tác độc lập theo key | `ConcurrentHashMap`, atomic operation hoặc partition theo key | Các bất biến xuyên nhiều key có cần giao dịch hay không. |
| Có buffer hoặc phiên làm việc riêng cho từng request | Tạo state cục bộ theo lần gọi hoặc instance riêng | Không tái sử dụng mutable buffer giữa các luồng nếu không có đồng bộ. |
| Là tài nguyên đắt tiền dùng chung như connection pool | Dùng pool/client có hợp đồng thread-safe và một chủ sở hữu vòng đời | Không để từng abstraction tự đóng tài nguyên dùng chung. |

### Ưu tiên loại bỏ trạng thái mutable không cần thiết

Một renderer chỉ nhận dữ liệu, tạo kết quả cục bộ rồi trả về thường dễ chia sẻ hơn một renderer giữ `StringBuilder` hoặc buffer làm trường instance. Biến cục bộ thuộc về từng lần gọi nên không bị luồng khác ghi đè.

### Dùng cấu trúc đồng thời khi thao tác độc lập

`ConcurrentHashMap` phù hợp khi mỗi key được cập nhật độc lập và không cần một giao dịch bao trùm map cùng bộ đếm. Các phương thức như `computeIfAbsent` hoặc `merge` cung cấp tính nguyên tử cho thao tác tương ứng trên một key. Chúng không tự động làm cho một chuỗi nhiều phương thức trên nhiều cấu trúc dữ liệu trở thành nguyên tử.

### Dùng khóa khi cần bảo vệ một bất biến chung

Nếu sequence và map phải được cập nhật như một đơn vị, khóa riêng trong implementor có thể là lựa chọn rõ ràng. Giữ vùng khóa ngắn, chỉ bao quanh trạng thái cần bảo vệ và tránh gọi callback hoặc thực hiện I/O chậm trong khi đang giữ khóa.

## 5. Ví dụ Java: implementor dùng chung với khóa nội bộ

Ví dụ sau dùng Java 17. Hai refined abstraction dùng chung một `SharedMemoryDestination`. Destination giữ map và bộ đếm sequence. Một khóa riêng bảo vệ thao tác cấp sequence cùng ghi bản ghi, và cũng bảo vệ việc tạo snapshot nhất quán.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class SharedImplementorSafetyDemo {
    record ReportData(String title, List<String> lines) {
        ReportData {
            Objects.requireNonNull(title, "title");
            lines = List.copyOf(lines);
        }
    }

    record StoredReport(long sequence, String key, String title, List<String> lines) {
        StoredReport {
            lines = List.copyOf(lines);
        }
    }

    interface ReportDestination {
        void write(String key, ReportData data);
    }

    static final class SharedMemoryDestination implements ReportDestination {
        private final Object lock = new Object();
        private final Map<String, StoredReport> reports = new LinkedHashMap<>();
        private long nextSequence;

        @Override
        public void write(String key, ReportData data) {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(data, "data");

            // Cấp số và ghi bản ghi là một thao tác nguyên tử trong implementor.
            synchronized (lock) {
                long sequence = ++nextSequence;
                StoredReport stored = new StoredReport(
                    sequence, key, data.title(), data.lines()
                );
                reports.put(key, stored);
            }
        }

        public List<StoredReport> snapshot() {
            synchronized (lock) {
                return List.copyOf(reports.values());
            }
        }
    }

    // Abstraction: không tự quản lý map hoặc sequence.
    abstract static class ReportExporter {
        private final ReportDestination destination;
        private final String keyPrefix;

        protected ReportExporter(ReportDestination destination, String keyPrefix) {
            this.destination = Objects.requireNonNull(destination, "destination");
            this.keyPrefix = Objects.requireNonNull(keyPrefix, "keyPrefix");
        }

        public final void export(String id, ReportData data) {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(data, "data");
            destination.write(keyPrefix + ":" + id, data);
        }
    }

    static final class SalesReportExporter extends ReportExporter {
        SalesReportExporter(ReportDestination destination) {
            super(destination, "sales");
        }
    }

    static final class IncidentReportExporter extends ReportExporter {
        IncidentReportExporter(ReportDestination destination) {
            super(destination, "incident");
        }
    }

    public static void main(String[] args) throws Exception {
        // Một implementor được chia sẻ bởi hai abstraction.
        SharedMemoryDestination shared = new SharedMemoryDestination();
        ReportExporter sales = new SalesReportExporter(shared);
        ReportExporter incidents = new IncidentReportExporter(shared);

        int taskCount = 100;
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> jobs = new ArrayList<>();

        for (int i = 0; i < taskCount; i++) {
            final int taskId = i;
            jobs.add(pool.submit(() -> {
                start.await();
                ReportData data = new ReportData(
                    "Report " + taskId,
                    List.of("Entry " + taskId)
                );

                if ((taskId & 1) == 0) {
                    sales.export("job-" + taskId, data);
                } else {
                    incidents.export("job-" + taskId, data);
                }
                return null;
            }));
        }

        start.countDown();
        try {
            for (Future<?> job : jobs) {
                job.get();
            }
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }

        List<StoredReport> snapshot = shared.snapshot();
        long distinctSequences = snapshot.stream()
            .map(StoredReport::sequence)
            .distinct()
            .count();

        if (snapshot.size() != taskCount || distinctSequences != taskCount) {
            throw new AssertionError("Mất bản ghi hoặc sequence bị trùng");
        }

        System.out.println("Stored reports: " + snapshot.size());
        System.out.println("Unique sequences: " + distinctSequences);
    }
}
```

Lưu mã vào `SharedImplementorSafetyDemo.java`, sau đó biên dịch và chạy bằng JDK 17 trở lên:

```bash
javac SharedImplementorSafetyDemo.java
java SharedImplementorSafetyDemo
```

Kết quả mong đợi:

```text
Stored reports: 100
Unique sequences: 100
```

Các task bắt đầu gần như đồng thời nhờ `CountDownLatch`. Một nửa gọi exporter doanh thu, nửa còn lại gọi exporter sự cố. Cả hai cùng ghi vào một map và bộ đếm. Khóa nằm trong `SharedMemoryDestination`, vì đó là nơi sở hữu trạng thái dùng chung. Phương thức `snapshot()` cũng dùng cùng khóa để tạo bản sao nhất quán.

## 6. Điều gì được bảo vệ và điều gì không?

Trong ví dụ, vùng `synchronized (lock)` bảo vệ hai thao tác liên quan:

1. Tăng `nextSequence`.
2. Ghi `StoredReport` tương ứng vào map.

Hai thao tác nằm trong cùng vùng khóa để không có luồng khác chen vào giữa và phá vỡ quan hệ giữa sequence và bản ghi. `snapshot()` cũng dùng khóa đó nên không duyệt `LinkedHashMap` đồng thời với thao tác ghi.

Khóa này không làm cho mọi thứ trong ứng dụng tự động an toàn luồng. Nó chỉ bảo vệ trạng thái được truy cập dưới cùng khóa. Các đối tượng `ReportData` và `StoredReport` dùng `List.copyOf` để tránh người gọi thay đổi danh sách sau khi gửi hoặc sau khi lưu. Các exporter trong ví dụ giữ dependency bất biến và không có trạng thái mutable riêng.

Nếu một lớp khác truy cập trực tiếp `reports` hoặc `nextSequence` mà không dùng khóa, bảo đảm sẽ bị phá vỡ. Vì vậy, giữ các trường mutable ở chế độ `private` và chỉ cung cấp phương thức có đồng bộ phù hợp.

## 7. Vì sao chỉ dùng `volatile` hoặc `ConcurrentHashMap` có thể chưa đủ?

### `volatile` bảo đảm khả năng nhìn thấy, không bảo đảm chuỗi thao tác nguyên tử

Nếu viết:

```java
private volatile long nextSequence;

long next() {
    return ++nextSequence;
}
```

`volatile` đảm bảo các luồng có quy tắc đọc/ghi phù hợp với biến đó, nhưng `++` vẫn là đọc, cộng và ghi. Nhiều luồng vẫn có thể lấy cùng một giá trị cũ. Hãy dùng `AtomicLong.incrementAndGet()` nếu chỉ cần bộ đếm độc lập, hoặc khóa nếu bộ đếm phải nhất quán cùng một cấu trúc dữ liệu khác.

### `ConcurrentHashMap` bảo vệ thao tác map, không bảo vệ toàn bộ bất biến nghiệp vụ

Thay `LinkedHashMap` bằng `ConcurrentHashMap` có thể làm cho thao tác map riêng lẻ an toàn hơn. Nhưng nếu một yêu cầu cần cấp sequence, ghi metadata, ghi payload và cập nhật index như một giao dịch, cấu trúc map đồng thời không tự động biến toàn bộ chuỗi đó thành nguyên tử.

Hãy chọn công cụ theo bất biến cần bảo vệ:

| Bất biến | Công cụ có thể phù hợp |
|---|---|
| Chỉ cần số tăng duy nhất, không liên kết với cập nhật khác | `AtomicLong`. |
| Mỗi key được cập nhật độc lập | `ConcurrentHashMap` với `compute`, `merge` hoặc thao tác nguyên tử theo key. |
| Sequence và bản ghi phải được cập nhật cùng nhau | Một khóa chung bao quanh cả hai bước hoặc một transaction phù hợp. |
| Snapshot phải phản ánh một thời điểm nhất quán | Khóa chung khi sao chép, snapshot bất biến hoặc cấu trúc hỗ trợ snapshot theo yêu cầu. |

## 8. Cấu hình runtime và snapshot nhất quán

Một implementor có trạng thái có thể cho phép thay cấu hình lúc chạy, ví dụ đổi thuật toán nén hoặc endpoint. Nếu cấu hình gồm nhiều trường, đừng đọc từng trường rời rạc trong suốt một thao tác dài. Luồng khác có thể cập nhật cấu hình giữa các lần đọc.

Một cách rõ ràng là gom cấu hình vào một đối tượng bất biến và thay toàn bộ tham chiếu bằng `AtomicReference`:

```java
record DestinationConfig(String endpoint, String format, int timeoutMillis) { }

final class ConfiguredDestination {
    private final java.util.concurrent.atomic.AtomicReference<DestinationConfig> config;

    ConfiguredDestination(DestinationConfig initial) {
        config = new java.util.concurrent.atomic.AtomicReference<>(initial);
    }

    void reconfigure(DestinationConfig next) {
        config.set(next);
    }

    void write(String content) {
        DestinationConfig selected = config.get();
        // Toàn bộ lần ghi dùng cùng endpoint, format và timeout snapshot.
        send(selected.endpoint(), selected.format(), content,
            selected.timeoutMillis());
    }

    private void send(String endpoint, String format, String content, int timeout) {
        // Phần giao tiếp được lược giản cho ví dụ.
    }
}
```

`AtomicReference.get()` lấy một tham chiếu cấu hình. Vì `DestinationConfig` là record bất biến, lần ghi sử dụng một bộ giá trị nhất quán. Nếu đọc ba trường từ ba biến `volatile` riêng, một thao tác có thể kết hợp endpoint mới với format cũ.

Tương tự, nếu abstraction cho phép thay Strategy hoặc implementor, hãy chụp một tham chiếu vào biến cục bộ ở đầu thao tác. Mỗi lần gọi nên dùng một cấu hình nhất quán từ đầu đến cuối. `volatile` hoặc `AtomicReference` giúp công bố tham chiếu mới; chúng không tự làm cho các đối tượng mutable bên trong tham chiếu trở nên thread-safe.

## 9. Quản lý vòng đời khi nhiều abstraction dùng chung tài nguyên

Một implementor có thể đại diện cho file, socket, connection pool, client HTTP hoặc phiên làm việc với thiết bị. Khi nhiều abstraction cùng dùng instance đó, cần có một chủ sở hữu vòng đời rõ ràng.

Ví dụ, nếu `SalesReportExporter.close()` đóng `SharedFileDestination`, `IncidentReportExporter` có thể mất khả năng ghi dù nó vẫn đang hoạt động. Thông thường, composition root hoặc tầng ứng dụng tạo và đóng implementor dùng chung; các abstraction chỉ sử dụng dependency được truyền vào.

Các nguyên tắc cần xác định:

- Ai tạo implementor và ai chịu trách nhiệm gọi `close()`?
- Implementor có thể được chia sẻ đồng thời hay chỉ dùng tuần tự?
- Khi ứng dụng dừng, có cần chờ các thao tác đang chạy hoàn tất không?
- Nếu thay implementor lúc chạy, instance cũ được đóng khi nào và làm sao biết không còn lời gọi đang dùng?
- Các abstraction có được phép tự đóng dependency hay chỉ đóng tài nguyên do chính chúng sở hữu?

Không nên để từng abstraction tự đóng một dependency dùng chung trừ khi có cơ chế ownership hoặc reference counting được thiết kế rõ. Với connection pool hoặc client dùng chung, tầng ứng dụng thường quản lý vòng đời và đóng sau khi đã ngừng nhận công việc, chờ tác vụ hoàn tất rồi mới giải phóng tài nguyên.

## 10. Trạng thái trong Strategy cũng cần được xem xét

Nếu implementor giữ một Strategy và Strategy đó có buffer hoặc bộ đếm mutable, Strategy cũng có thể được chia sẻ giữa nhiều lần gọi. Đừng chỉ kiểm tra `SharedMemoryDestination` rồi giả định các collaborator của nó đều an toàn.

Hãy rà soát toàn bộ đồ thị đối tượng được chia sẻ:

- Abstraction có mutable state dùng chung không?
- Implementor có map, cache, counter hoặc buffer dùng chung không?
- Strategy có lưu dữ liệu tạm qua nhiều lần gọi không?
- Serializer, logger hoặc client mạng được inject vào implementor có hợp đồng thread-safe không?
- Các collection được truyền từ client có thể bị thay đổi sau khi lời gọi bắt đầu không?

Nếu Strategy chỉ cần dữ liệu tạm, ưu tiên tạo biến cục bộ trong mỗi lần `execute`. Nếu Strategy giữ trạng thái phiên, cân nhắc instance riêng theo phiên hoặc một cơ chế đồng bộ có chủ đích. `ThreadLocal` chỉ nên dùng khi vòng đời dữ liệu thực sự gắn với thread và có cách dọn dẹp rõ ràng; nó không phải cách sửa mặc định cho mọi race condition.

## 11. Kiểm thử khi nhiều abstraction chia sẻ implementor

Unit test từng exporter riêng lẻ có thể đều thành công nhưng không phát hiện lỗi khi chúng cùng ghi vào một instance. Cần có kiểm thử ở mức chia sẻ:

1. Tạo đúng một implementor có trạng thái.
2. Tạo ít nhất hai abstraction khác nhau và truyền cùng instance implementor vào cả hai.
3. Khởi chạy nhiều tác vụ đồng thời bằng executor và đồng bộ thời điểm bắt đầu bằng latch hoặc barrier.
4. Gửi các key khác nhau để tránh ghi đè có chủ ý.
5. Chờ tất cả Future hoàn tất; không dùng `Thread.sleep` để phỏng đoán thời điểm chạy.
6. Kiểm tra số bản ghi, tính duy nhất của sequence và tính toàn vẹn của dữ liệu.
7. Lặp lại kiểm thử đủ nhiều lần và ở tải phù hợp với mục tiêu của ứng dụng.

Ngoài kiểm thử stress, có thể kiểm tra riêng:

| Kiểm thử | Điều cần xác nhận |
|---|---|
| Hai abstraction dùng cùng destination | Không mất bản ghi và không có sequence trùng. |
| Nhiều luồng gọi `snapshot()` trong khi ghi | Snapshot không ném lỗi do duyệt collection đồng thời và tuân theo hợp đồng nhất quán đã chọn. |
| Cập nhật cấu hình khi có lời gọi đang chạy | Mỗi lần ghi dùng một snapshot cấu hình, không pha trộn trường. |
| Đóng ứng dụng khi còn tác vụ | Tác vụ đang chạy được hoàn tất hoặc hủy theo chính sách trước khi tài nguyên bị đóng. |
| Strategy có trạng thái được chia sẻ | Không rò dữ liệu giữa các request và không có race condition. |

Kiểm thử đồng thời không chứng minh tuyệt đối rằng không có race condition, nhưng có thể phát hiện nhiều lỗi thực tế và bảo vệ các bất biến quan trọng. Hãy kết hợp review điểm truy cập mutable, công cụ phân tích tĩnh hoặc stress test phù hợp với nền tảng.

## 12. Checklist thiết kế an toàn luồng cho Bridge

Trước khi chia sẻ một implementor có trạng thái giữa nhiều abstraction, hãy trả lời:

1. Implementor có giữ trạng thái mutable nào? Ai là chủ sở hữu trạng thái đó?
2. Những abstraction nào có thể gọi cùng instance và có thể gọi đồng thời không?
3. Bất biến nào phải được giữ nguyên qua nhiều trường hoặc nhiều bước?
4. Khóa hoặc cấu trúc dữ liệu đồng thời được đặt ngay tại nơi sở hữu trạng thái chưa?
5. Có đường truy cập nào bỏ qua cơ chế đồng bộ không?
6. Có thể loại bỏ mutable state bằng dữ liệu bất biến hoặc biến cục bộ không?
7. Nếu cấu hình thay lúc chạy, mỗi thao tác có dùng một snapshot nhất quán không?
8. Strategy và dependency lồng bên trong có an toàn khi chia sẻ không?
9. Ai sở hữu và đóng tài nguyên dùng chung?
10. Có kiểm thử nhiều abstraction gọi cùng implementor dưới tải đồng thời không?

## 13. Ghi nhớ

- Nhiều abstraction có thể chia sẻ cùng một implementor; khi đó trạng thái bên trong implementor cũng được chia sẻ.
- Đồng bộ ở từng abstraction thường không bảo vệ được implementor dùng chung nếu các abstraction có khóa khác nhau.
- Bảo vệ trạng thái tại nơi sở hữu nó: dùng dữ liệu bất biến, biến cục bộ, atomic operation, collection đồng thời hoặc khóa chung tùy bất biến.
- `volatile` bảo đảm khả năng nhìn thấy một tham chiếu hoặc giá trị, nhưng không biến chuỗi thao tác nhiều bước thành nguyên tử.
- Chụp một snapshot cấu hình bất biến cho mỗi thao tác để tránh dùng cấu hình pha trộn khi runtime reconfiguration xảy ra.
- Quản lý vòng đời implementor dùng chung ở một chủ sở hữu rõ ràng; không để một abstraction đóng tài nguyên mà abstraction khác vẫn đang dùng.
- Kiểm thử nhiều abstraction cùng gọi một instance implementor, kiểm tra dữ liệu, sequence, snapshot và vòng đời dưới tải đồng thời.
