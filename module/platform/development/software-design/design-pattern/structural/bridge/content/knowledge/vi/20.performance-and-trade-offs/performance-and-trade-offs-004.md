# Đặt cache và xử lý theo lô ở nơi giữ đúng ngữ nghĩa hợp đồng

Bridge tách abstraction khỏi implementor, nhưng không quyết định mọi tối ưu hiệu năng phải đặt ở đâu. Cache và xử lý theo lô (batching) chỉ có ích khi chúng giữ nguyên ngữ nghĩa mà caller mong đợi. Đặt cache sai ranh giới có thể trả dữ liệu cũ hoặc trộn dữ liệu giữa tenant; đặt batching sai ranh giới có thể làm thay đổi thứ tự, cách báo lỗi hoặc tính nguyên tử của thao tác.

Nguyên tắc thực hành là đặt tối ưu tại lớp hiểu rõ dữ liệu và hợp đồng mà nó đang tối ưu. Abstraction hiểu ngữ nghĩa nghiệp vụ; implementor hiểu giao thức, định dạng và khả năng của backend. Một cache kết quả nghiệp vụ có thể thuộc abstraction, còn cache đầu ra đã định dạng thường thuộc implementor hoặc một decorator quanh implementor. Batching có thể bắt đầu từ API nghiệp vụ, nhưng chỉ implementor mới biết cách gom lời gọi để tận dụng bulk endpoint của backend.

## Hai chiều Bridge trong ví dụ xuất báo cáo

Giả sử ứng dụng có các loại báo cáo doanh thu và tồn kho, có thể xuất qua CSV hoặc JSON:

| Chiều | Vai trò Bridge | Ví dụ |
|---|---|---|
| Nội dung nghiệp vụ | Abstraction / Refined Abstraction | **Report**, **SalesReport**, **InventoryReport** |
| Cách xuất | Implementor / Concrete Implementor | **Exporter**, **CsvExporter**, **JsonExporter** |

**Report** quyết định dữ liệu nghiệp vụ nào cần được tạo. **Exporter** quyết định dữ liệu đó được biểu diễn hoặc chuyển đến backend như thế nào. Hai chiều có thể thay đổi độc lập.

~~~mermaid
classDiagram
    class Report {
        -Exporter exporter
        +export() String
        #createData() ReportData
    }
    class SalesReport
    class InventoryReport
    class Exporter {
        <<interface>>
        +export(data) String
        +exportBatch(data) List
    }
    class CsvExporter
    class JsonExporter
    class CachingExporter {
        -Exporter delegate
    }
    Report <|-- SalesReport
    Report <|-- InventoryReport
    Report o--> Exporter : composition
    Exporter <|.. CsvExporter
    Exporter <|.. JsonExporter
    Exporter <|.. CachingExporter
    CachingExporter o--> Exporter : decorates
~~~

Cache decorator và batch method không thay đổi hai chiều Bridge. Chúng bổ sung chính sách quanh hợp đồng implementor.

## Xác định cache đang lưu loại kết quả nào

Trước khi đặt cache, hãy phân biệt ít nhất hai loại dữ liệu:

- **Dữ liệu nghiệp vụ:** kết quả truy vấn hoặc tổng hợp mà **Report** tạo ra. Nếu dữ liệu này giống nhau bất kể định dạng CSV hay JSON, cache có thể nằm ở tầng truy vấn hoặc abstraction.
- **Đầu ra đã kết xuất:** chuỗi CSV, JSON hoặc artifact cụ thể. Nếu chi phí định dạng hoặc gọi backend cao, cache có thể nằm quanh **Exporter**, vì lớp đó biết định dạng và phiên bản backend.

Không nên dùng một cache chung cho hai loại kết quả nếu vòng đời hoặc khóa của chúng khác nhau. Ví dụ, cache **ReportData** có thể được tái sử dụng khi người dùng đổi từ CSV sang JSON; cache chuỗi CSV không thể được trả về cho yêu cầu JSON.

Một quyết định cache cần trả lời:

1. Kết quả có xác định (deterministic) từ các đầu vào đã biết không?
2. Đầu vào nào làm thay đổi kết quả?
3. Khi dữ liệu nguồn thay đổi, cache được vô hiệu hóa bằng cách nào?
4. Có tenant, người dùng, quyền truy cập, locale hoặc timezone nào ảnh hưởng đến đầu ra không?
5. Kết quả có phải là tác dụng phụ như gửi email, ghi file hoặc tính phí không?

Cache phù hợp nhất với phép tính có thể lặp lại và trả về cùng kết quả cho cùng đầu vào. Không cache một thao tác có tác dụng phụ như gửi thông báo hoặc ghi giao dịch chỉ vì lời gọi có cùng tham số; trả lại kết quả cũ không tương đương với thực hiện lại tác dụng phụ.

## Đặt cache ở abstraction khi cache dữ liệu nghiệp vụ

Nếu nhiều exporter cùng sử dụng một tập dữ liệu báo cáo, cache ở tầng dữ liệu nghiệp vụ giúp tái sử dụng kết quả trước bước định dạng. Ví dụ:

~~~java
abstract class Report {
    private final ReportDataRepository repository;

    protected Report(ReportDataRepository repository) {
        this.repository = repository;
    }

    protected final ReportData loadData(ReportQuery query) {
        return repository.load(query);
    }

    public abstract String export();
}
~~~

Một **CachingReportDataRepository** có thể bọc repository và cache theo khóa truy vấn, tenant, phạm vi quyền và phiên bản dữ liệu. **Report** không cần biết cache dùng LRU, TTL hay distributed cache nào.

Đặt cache tại đây khi kết quả được tái sử dụng độc lập với định dạng đầu ra. Không nên cache chuỗi CSV trong repository dữ liệu, vì như vậy repository phải biết backend và định dạng, làm rò rỉ trách nhiệm của implementor vào abstraction dữ liệu.

## Đặt cache quanh implementor khi cache đầu ra đã định dạng

Nếu việc kết xuất đắt và kết quả phụ thuộc vào exporter, có thể bọc implementor bằng **CachingExporter**. Trước tiên, mô hình dữ liệu cần bất biến và chứa đủ thông tin để xác định phiên bản nội dung:

~~~java
import java.util.List;
import java.util.Objects;

record ReportData(
        String tenantId,
        String reportId,
        long revision,
        String locale,
        String title,
        List<String> columns,
        List<List<String>> rows) {

    ReportData {
        tenantId = Objects.requireNonNull(tenantId);
        reportId = Objects.requireNonNull(reportId);
        locale = Objects.requireNonNull(locale);
        title = Objects.requireNonNull(title);
        columns = List.copyOf(columns);
        rows = rows.stream().map(List::copyOf).toList();
    }
}
~~~

Hợp đồng exporter có namespace ổn định cho định dạng và phiên bản kết xuất. Phương thức batch mặc định giữ thứ tự và gọi từng phần tử:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

interface Exporter {
    // Ví dụ: "json-v2" hoặc "csv-v1"; phải đổi khi ngữ nghĩa đầu ra đổi.
    String cacheNamespace();

    String export(ReportData data);

    default List<String> exportBatch(List<ReportData> batch) {
        List<ReportData> input = List.copyOf(batch);
        List<String> output = new ArrayList<>(input.size());
        for (ReportData item : input) {
            output.add(Objects.requireNonNull(export(item)));
        }
        return List.copyOf(output);
    }
}
~~~

Khóa cache phải chứa mọi yếu tố làm thay đổi đầu ra. Trong ví dụ này, cache được gắn với một exporter cụ thể và khóa gồm tenant, report id, revision, locale và namespace:

~~~java
record ExportCacheKey(
        String tenantId,
        String reportId,
        long revision,
        String locale,
        String exporterNamespace) {
}
~~~

Decorator sau cache kết quả của một exporter:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class CachingExporter implements Exporter {
    private final Exporter delegate;
    private final ConcurrentMap<ExportCacheKey, String> cache =
            new ConcurrentHashMap<>();

    CachingExporter(Exporter delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    public String cacheNamespace() {
        return delegate.cacheNamespace();
    }

    private ExportCacheKey key(ReportData data) {
        return new ExportCacheKey(
                data.tenantId(),
                data.reportId(),
                data.revision(),
                data.locale(),
                delegate.cacheNamespace());
    }

    @Override
    public String export(ReportData data) {
        ExportCacheKey key = key(data);
        return cache.computeIfAbsent(
                key,
                ignored -> Objects.requireNonNull(delegate.export(data)));
    }

    @Override
    public List<String> exportBatch(List<ReportData> batch) {
        List<ReportData> input = List.copyOf(batch);
        Map<ExportCacheKey, ReportData> misses = new LinkedHashMap<>();

        for (ReportData item : input) {
            ExportCacheKey key = key(item);
            if (!cache.containsKey(key)) {
                misses.putIfAbsent(key, item);
            }
        }

        if (!misses.isEmpty()) {
            List<ReportData> missingData =
                    new ArrayList<>(misses.values());
            List<String> rendered = delegate.exportBatch(missingData);
            if (rendered.size() != missingData.size()) {
                throw new IllegalStateException(
                        "Exporter must return one result per input item");
            }

            int index = 0;
            for (ExportCacheKey key : misses.keySet()) {
                cache.putIfAbsent(
                        key, Objects.requireNonNull(rendered.get(index++)));
            }
        }

        List<String> output = new ArrayList<>(input.size());
        for (ReportData item : input) {
            String value = cache.get(key(item));
            if (value == null) {
                throw new IllegalStateException(
                        "Missing cache value after batch export");
            }
            output.add(value);
        }
        return List.copyOf(output);
    }
}
~~~

**CachingExporter** giữ interface **Exporter**, vì vậy **Report** không cần biết nó đang dùng exporter gốc hay exporter đã được bọc. Trong batch, decorator chỉ gửi các cache miss xuống delegate, sau đó dựng lại kết quả theo đúng thứ tự đầu vào. Nếu cùng một khóa xuất hiện nhiều lần trong một batch, chỉ một mục được gửi xuống delegate và kết quả được dùng lại cho các vị trí tương ứng.

Đoạn code tập trung vào ngữ nghĩa cache và batch; nó chưa có giới hạn dung lượng hoặc TTL. **ConcurrentHashMap** không tự loại bỏ dữ liệu cũ, vì vậy ứng dụng thật cần chính sách eviction, TTL hoặc cache ngoài như Caffeine. Trong đường batch, hai thread có thể cùng thấy một cache miss và cùng tính lại một khóa; nếu chi phí đó đáng kể, cần cơ chế single-flight hoặc đồng bộ theo khóa.

## Khóa cache phải phản ánh ngữ nghĩa đầu ra

Khóa thiếu một trường có thể trả về dữ liệu không đúng:

| Trường bị bỏ khỏi khóa | Rủi ro |
|---|---|
| **tenantId** | Dữ liệu của tenant này có thể được trả cho tenant khác. |
| **reportId** | Hai báo cáo khác nhau có thể va chạm khóa. |
| **revision** hoặc content version | Thay đổi dữ liệu nhưng vẫn nhận đầu ra cũ. |
| **locale** hoặc timezone | Số, ngày tháng và nhãn có thể sai định dạng. |
| Exporter namespace/version | Đầu ra của CSV/JSON hoặc phiên bản định dạng khác bị dùng nhầm. |
| Quyền truy cập hoặc phạm vi dữ liệu | Có thể trả kết quả chứa thông tin người dùng không được phép xem. |

Nếu đầu ra phụ thuộc vào bộ lọc, tham số báo cáo, feature flag hoặc cấu hình hiển thị, những yếu tố đó cũng phải tham gia khóa. Một lựa chọn khác là đưa chúng vào một content fingerprint ổn định. Không dùng **toString()** của đối tượng làm khóa nếu định dạng đó không được định nghĩa ổn định.

Revision phải tăng mỗi khi bất kỳ dữ liệu hoặc thuộc tính nào ảnh hưởng đầu ra thay đổi. Nếu không thể bảo đảm điều đó, hãy dùng content hash hoặc cơ chế invalidation chủ động. Cache không có chính sách làm mới rõ ràng sẽ biến lỗi nhất quán thành lỗi khó chẩn đoán.

## Đặt batching ở implementor khi backend có bulk operation

Batching có ích khi backend có thể xử lý nhiều mục trong một request, giảm round trip, chi phí handshake hoặc overhead giao thức. Interface **Exporter** cung cấp **exportBatch**; mặc định gọi từng phần tử, còn implementor có thể override để dùng bulk API.

Ví dụ backend JSON từ xa:

~~~java
import java.util.List;
import java.util.Objects;

interface BulkJsonApi {
    // Hợp đồng: một kết quả cho mỗi đầu vào, giữ nguyên thứ tự.
    List<String> exportAll(List<ReportData> data);
}

final class RemoteJsonExporter implements Exporter {
    private final BulkJsonApi api;

    RemoteJsonExporter(BulkJsonApi api) {
        this.api = Objects.requireNonNull(api);
    }

    @Override
    public String cacheNamespace() {
        return "remote-json-v2";
    }

    @Override
    public String export(ReportData data) {
        return exportBatch(List.of(data)).get(0);
    }

    @Override
    public List<String> exportBatch(List<ReportData> batch) {
        List<ReportData> input = List.copyOf(batch);
        if (input.isEmpty()) {
            return List.of();
        }

        List<String> result = api.exportAll(input);
        if (result.size() != input.size()) {
            throw new IllegalStateException(
                    "Bulk API returned a different number of results");
        }
        return List.copyOf(result);
    }
}
~~~

Implementor biết bulk endpoint và chuyển cả danh sách trong một lần gọi. Abstraction chỉ cần biết hợp đồng **exportBatch** và không phải biết backend dùng HTTP, RPC hay một SDK cụ thể.

Hợp đồng batch ở ví dụ yêu cầu:

- Số kết quả bằng số phần tử đầu vào.
- Kết quả ở vị trí **i** tương ứng với đầu vào ở vị trí **i**.
- Không âm thầm bỏ qua phần tử.
- Nếu một phần tử thất bại, backend phải báo lỗi theo chính sách đã công bố; ví dụ này chọn fail toàn batch.

Nếu bulk API có thể trả kết quả từng phần, không nên ép nó vào hợp đồng all-or-nothing bằng cách bỏ qua lỗi. Hãy định nghĩa kiểu kết quả rõ ràng, ví dụ **BatchItemResult** gồm id, output hoặc lỗi cho từng phần tử. Caller khi đó có thể xử lý partial failure đúng cách.

Nếu backend trả kết quả không theo thứ tự, implementor phải ghép bằng id ổn định rồi dựng lại thứ tự đầu vào. Không dựa vào thứ tự phản hồi nếu giao thức không bảo đảm điều đó.

## Gom dữ liệu ở tầng nghiệp vụ, tối ưu request ở implementor

Abstraction hoặc application service có thể quyết định **những báo cáo nào thuộc cùng một lô nghiệp vụ**. Implementor quyết định **cách gửi lô đó hiệu quả đến backend**. Hai trách nhiệm này khác nhau.

Ví dụ một batch job nhận dữ liệu đã được tạo từ nhiều refined abstraction:

~~~java
import java.util.List;
import java.util.Objects;

final class ReportBatchJob {
    private final Exporter exporter;
    private final List<ReportData> reports;

    ReportBatchJob(Exporter exporter, List<ReportData> reports) {
        this.exporter = Objects.requireNonNull(exporter);
        this.reports = List.copyOf(reports);
    }

    List<String> run() {
        return exporter.exportBatch(reports);
    }
}
~~~

Composition root chọn exporter, tạo dữ liệu từ các loại báo cáo và đưa vào batch job:

~~~java
Exporter exporter = new CachingExporter(
        new RemoteJsonExporter(bulkJsonApi));

List<ReportData> data = List.of(
        salesReport.createData(),
        inventoryReport.createData());

ReportBatchJob job = new ReportBatchJob(exporter, data);
List<String> output = job.run();
~~~

Application service quyết định tập báo cáo nào thuộc cùng một yêu cầu. **CachingExporter** loại bỏ cache hit và **RemoteJsonExporter** gom cache miss vào bulk request. **Report** không cần chứa logic giao thức hoặc biết kích thước batch tối ưu của nhà cung cấp.

Trong hệ thống lớn, batch job còn cần giới hạn kích thước lô, thời gian chờ, backpressure và cách xử lý lỗi từng phần. Không nên gom toàn bộ dữ liệu vào một danh sách không giới hạn chỉ để giảm số request.

## Cache và batch có thể phối hợp theo thứ tự nào?

Với **CachingExporter** bọc **RemoteJsonExporter**, thứ tự xử lý là:

1. Nhận danh sách dữ liệu và tạo snapshot bất biến.
2. Tìm cache hit cho từng khóa.
3. Gom các cache miss, loại trùng khóa trong batch.
4. Gửi phần miss xuống **RemoteJsonExporter.exportBatch**.
5. Kiểm tra số lượng và thứ tự kết quả theo hợp đồng.
6. Lưu kết quả thành công vào cache.
7. Trả kết quả theo đúng thứ tự và số lượng đầu vào ban đầu.

~~~mermaid
sequenceDiagram
    participant C as ReportBatchJob
    participant K as CachingExporter
    participant R as RemoteJsonExporter
    participant A as BulkJsonApi
    C->>K: exportBatch(reports)
    K->>K: tra cache và gom miss
    K->>R: exportBatch(cache misses)
    R->>A: exportAll(misses)
    A-->>R: outputs theo thứ tự
    R-->>K: outputs
    K->>K: lưu kết quả thành công
    K-->>C: outputs theo thứ tự đầu vào
~~~

Nếu cache nằm bên ngoài một batch exporter, nó có thể cache cả kết quả của một batch, nhưng khóa khi đó phải đại diện chính xác cho toàn bộ danh sách, thứ tự và mọi ngữ cảnh ảnh hưởng. Cache từng phần tử thường linh hoạt hơn khi batch có các phần tử lặp lại hoặc chỉ một phần thay đổi.

## Khi cache hoặc batch đặt sai ranh giới

| Cách đặt sai | Hậu quả | Điều chỉnh |
|---|---|---|
| Cache đầu ra CSV ở abstraction **Report** | Đổi sang JSON nhưng vẫn có thể nhận chuỗi CSV. | Cache dữ liệu nghiệp vụ ở abstraction hoặc cache output trong exporter namespace tương ứng. |
| Cache chỉ theo report id | Trả dữ liệu cũ khi revision, tenant hoặc locale đổi. | Thêm mọi yếu tố ảnh hưởng kết quả vào cache key. |
| Cache thao tác có tác dụng phụ | Trả kết quả cũ mà không thực hiện side effect mới. | Chỉ cache phép biến đổi có thể lặp lại; dùng idempotency riêng cho command. |
| Batching trong lớp báo cáo bằng vòng lặp gọi exporter từng lần | Không giảm round trip nếu backend có bulk API. | Định nghĩa batch contract và override ở concrete implementor. |
| Backend tự gom các loại nghiệp vụ không liên quan | Mất ranh giới nghiệp vụ, khó kiểm soát quyền và lỗi. | Để application service chọn tập mục thuộc cùng batch. |
| Không bảo toàn thứ tự hoặc ánh xạ id | Output có thể gắn với sai báo cáo. | Yêu cầu thứ tự ổn định hoặc ghép lại theo id. |
| Nuốt lỗi một phần rồi trả danh sách ngắn | Caller không biết mục nào thất bại. | Chọn fail toàn batch hoặc kiểu kết quả từng phần có id và lỗi. |
| Batch không giới hạn | Tăng bộ nhớ, độ trễ và nguy cơ timeout. | Dùng chunk size, deadline, backpressure và giới hạn payload. |

## Đánh đổi hiệu năng cần đo

Cache và batching có chi phí riêng. Không nên thêm chúng chỉ vì số lời gọi trông nhiều:

- **Cache:** giảm tính toán hoặc round trip nhưng tiêu tốn bộ nhớ, cần invalidation và có thể trả dữ liệu cũ nếu khóa thiếu ngữ cảnh.
- **Batch:** giảm overhead mỗi phần tử nhưng có thể tăng latency của phần tử đầu tiên do phải chờ gom đủ batch; một lỗi có thể ảnh hưởng nhiều phần tử.
- **Decorator:** dễ bật tắt cache quanh implementor, nhưng thêm một tầng gọi và cần đo contention, eviction cùng hành vi khi delegate lỗi.
- **Batch API:** làm hợp đồng phong phú hơn; mọi implementor cần có fallback hoặc định nghĩa rõ khả năng batch được hỗ trợ.

Đo ít nhất: cache hit ratio, cache miss latency, eviction rate, số phần tử mỗi batch, request count, batch latency, p95/p99 latency, lỗi theo phần tử và kích thước payload. So sánh trước/sau trên dữ liệu gần với production, không suy luận hiệu quả chỉ từ số dòng code hoặc số lần gọi hàm trong một ví dụ nhỏ.

## Kiểm thử hợp đồng cache và batch

Một fake exporter cho phép xác nhận cache chỉ gọi delegate một lần cho cùng khóa:

~~~java
import java.util.List;

final class CountingExporter implements Exporter {
    int singleCalls;
    int batchCalls;

    @Override
    public String cacheNamespace() {
        return "counting-v1";
    }

    @Override
    public String export(ReportData data) {
        singleCalls++;
        return "output:" + data.reportId() + ":" + data.revision();
    }

    @Override
    public List<String> exportBatch(List<ReportData> batch) {
        batchCalls++;
        return batch.stream().map(this::export).toList();
    }
}
~~~

JUnit kiểm tra cache và bảo toàn thứ tự:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class ExportPerformanceContractTest {
    private ReportData report(String id, long revision) {
        return new ReportData(
                "tenant-a", id, revision, "vi-VN",
                "Report " + id,
                List.of("Value"),
                List.of(List.of("42")));
    }

    @Test
    void cacheHitKhongGoiLaiExporter() {
        CountingExporter delegate = new CountingExporter();
        CachingExporter cached = new CachingExporter(delegate);
        ReportData data = report("sales", 1);

        String first = cached.export(data);
        String second = cached.export(data);

        assertEquals(first, second);
        assertEquals(1, delegate.singleCalls);
    }

    @Test
    void revisionMoiTaoCacheEntryMoi() {
        CountingExporter delegate = new CountingExporter();
        CachingExporter cached = new CachingExporter(delegate);

        cached.export(report("sales", 1));
        cached.export(report("sales", 2));

        assertEquals(2, delegate.singleCalls);
    }

    @Test
    void batchTraKetQuaTheoDungThuTuDauVao() {
        CountingExporter delegate = new CountingExporter();
        CachingExporter cached = new CachingExporter(delegate);

        List<String> output = cached.exportBatch(List.of(
                report("sales", 1),
                report("inventory", 1)));

        assertEquals(
                List.of("output:sales:1", "output:inventory:1"),
                output);
    }

    @Test
    void cacheKeyCoTenantVaLocale() {
        CountingExporter delegate = new CountingExporter();
        CachingExporter cached = new CachingExporter(delegate);

        ReportData vi = report("sales", 1);
        ReportData otherTenant = new ReportData(
                "tenant-b", "sales", 1, "vi-VN",
                "Report sales", List.of("Value"), List.of(List.of("42")));
        ReportData english = new ReportData(
                "tenant-a", "sales", 1, "en-US",
                "Report sales", List.of("Value"), List.of(List.of("42")));

        cached.export(vi);
        cached.export(otherTenant);
        cached.export(english);

        assertEquals(3, delegate.singleCalls);
    }
}
~~~

Ngoài các test này, hãy kiểm tra delegate batch trả sai số lượng, lỗi giữa batch, duplicate key, cache eviction và truy cập đồng thời. Nếu hệ thống dùng partial failure, test phải xác nhận id và trạng thái của từng phần tử thay vì chỉ kiểm tra kích thước danh sách.

## Checklist chọn đúng vị trí cache và batching

Trước khi đưa tối ưu vào Bridge, hãy xác nhận:

1. Kết quả được cache là dữ liệu nghiệp vụ hay đầu ra của implementor?
2. Cache key chứa tenant, id, revision, locale và mọi ngữ cảnh ảnh hưởng đầu ra chưa?
3. Có chính sách invalidation, TTL và giới hạn dung lượng không?
4. Thao tác có thuần túy hoặc idempotent đủ để cache an toàn không?
5. Batch được hình thành theo một đơn vị nghiệp vụ rõ ràng chưa?
6. Implementor có bulk API thực sự để giảm round trip không?
7. Batch contract có giữ số lượng, thứ tự, ánh xạ id và ngữ nghĩa lỗi không?
8. Partial failure được biểu diễn rõ hay được định nghĩa là fail toàn batch?
9. Cache decorator có giữ nguyên interface implementor để thay thế được không?
10. Metrics có đủ để chứng minh tối ưu cải thiện latency, throughput và chi phí không?

Bridge giúp tách abstraction khỏi cách thực thi. Cache nên đặt tại ranh giới hiểu đầy đủ dữ liệu và ngữ cảnh của kết quả; batching nên được thực hiện tại implementor khi backend có khả năng bulk, trong khi application service xác định nhóm công việc thuộc cùng một lô. Khi hợp đồng giữ nguyên thứ tự, khóa, lỗi và tác dụng phụ, tối ưu hiệu năng sẽ không làm thay đổi ý nghĩa nghiệp vụ.
