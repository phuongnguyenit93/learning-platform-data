# Đánh giá chi phí delegation và cấp phát đối tượng trong bối cảnh sử dụng thực tế

Bridge thêm một lớp tham chiếu và một bước ủy quyền: Abstraction giữ Implementor qua composition rồi gọi thao tác trên interface. Điều này có thể tạo thêm một lần indirection và thêm đối tượng trong object graph. Tuy nhiên, không thể kết luận Bridge chậm chỉ từ số lần gọi phương thức hoặc số lớp trong sơ đồ. JVM có thể tối ưu lời gọi đa hình, còn chi phí cấp phát phụ thuộc vào cách ứng dụng tạo và quản lý các đối tượng.

Đánh giá hiệu năng cần tách ba câu hỏi:

1. **Chi phí trên đường chạy nóng (hot path):** một lần gọi qua Abstraction/Implementor tốn thêm bao nhiêu so với cách thực hiện trực tiếp?
2. **Chi phí tạo và giữ đối tượng:** Bridge làm object graph lớn hơn bao nhiêu, các đối tượng sống trong bao lâu và tạo áp lực GC ra sao?
3. **Chi phí của công việc thực tế:** phần định dạng, I/O, tính toán, khóa hoặc giao tiếp thiết bị có lớn hơn nhiều so với bước ủy quyền hay không?

Chỉ đo trong workload đại diện mới cho biết đánh đổi có đáng kể với ứng dụng hay không.

## Những chi phí Bridge có thể thêm vào

Giả sử `RemoteControl` giữ một `Device` và ủy quyền thao tác bật nguồn:

```java
interface Device {
    void powerOn();
}

class Tv implements Device {
    @Override
    public void powerOn() {
        // Gửi lệnh bật nguồn đến thiết bị.
    }
}

class RemoteControl {
    private final Device device;

    RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    void turnOn() {
        device.powerOn();
    }
}
```

So với lời gọi trực tiếp `tv.powerOn()`, đường gọi qua Bridge có thêm lời gọi `RemoteControl.turnOn()` và lời gọi interface `Device.powerOn()`. Abstraction cũng giữ thêm một tham chiếu đến implementor. Đây là các nguồn chi phí có thể có, nhưng mức ảnh hưởng phụ thuộc vào JVM, kiểu thực tế của đối tượng và phần công việc mà phương thức thực hiện.

| Nguồn chi phí | Điều thực sự xảy ra | Khi nào cần quan tâm |
|---|---|---|
| Thêm tham chiếu | Abstraction giữ một field trỏ đến Implementor. | Khi có số lượng rất lớn abstraction tồn tại đồng thời và bộ nhớ là giới hạn. |
| Indirection / delegation | Lời gọi đi qua abstraction rồi đến interface implementor. | Khi thao tác rất nhỏ, được gọi cực nhiều lần trong vòng lặp nóng. |
| Dynamic dispatch | JVM chọn phương thức theo lớp runtime của implementor. | Khi call site có nhiều kiểu runtime và JIT khó tối ưu hơn. |
| Tạo object graph | Ứng dụng tạo abstraction và concrete implementor riêng. | Khi tạo cặp đối tượng cho mỗi phần tử hoặc mỗi request với tần suất cao. |
| Cấp phát tạm thời | Code có thể tạo request, wrapper, lambda hoặc collection cho mỗi lần ủy quyền. | Khi profiler cho thấy allocation rate và GC pause đáng kể. |
| Quản lý vòng đời | Đối tượng có thể giữ tham chiếu đến thiết bị, session hoặc tài nguyên. | Khi object sống lâu ngoài dự kiến hoặc giữ tài nguyên không được giải phóng. |

Điều quan trọng là phân biệt **một field tham chiếu** với **một lần cấp phát**. Gọi `device.powerOn()` không tự tạo một `Device` mới. Cấp phát xảy ra khi code tạo đối tượng, ví dụ `new Tv()` hoặc `new Command(...)`, chứ không phải cứ có delegation là có allocation.

## Chi phí runtime không đồng nghĩa với số lớp

Bridge có thể giảm số lớp kết hợp cần viết, nhưng số lớp và số instance là hai đại lượng khác nhau. Một ứng dụng có thể có hai concrete implementor class nhưng tạo hàng triệu instance nếu mỗi request đều khởi tạo một thiết bị giả lập mới. Ngược lại, ứng dụng có nhiều class nhưng chỉ tạo một vài instance trong suốt vòng đời.

Với một remote và một thiết bị, object graph thường có ít nhất hai đối tượng:

```mermaid
flowchart LR
    C[Client] --> R[RemoteControl]
    R -->|field Device| D[Tv]
    D --> S[Trạng thái thiết bị]
```

Nếu hệ thống cũ có một lớp `RemoteForTv` kết hợp cả hai vai trò trong cùng một instance, chuyển sang Bridge có thể làm tăng số instance cần tạo từ một lên hai. Nhưng nếu thiết bị đã tồn tại độc lập và được chia sẻ bởi nhiều remote, Bridge chỉ thêm abstraction instance và một tham chiếu. Vì vậy, hãy đo object graph thực tế thay vì suy ra chi phí từ sơ đồ UML.

## Delegation và dynamic dispatch trên JVM

Lời gọi interface có thể có chi phí dispatch, nhưng JIT compiler của JVM có thể tối ưu nhiều trường hợp. Khi một call site thường xuyên chỉ thấy một kiểu implementor (monomorphic call site), JVM có thể xác định kiểu thực tế, inline phương thức hoặc áp dụng tối ưu hóa khác. Khi call site thấy nhiều kiểu (polymorphic hoặc megamorphic), việc tối ưu có thể khó hơn, nhưng kết quả còn tùy profile runtime và JVM.

Do đó:

- Không giả định mọi lời gọi interface đều chậm hơn đáng kể so với lời gọi concrete.
- Không giả định JIT luôn inline được mọi lời gọi. Hãy xem kết quả benchmark và profile của ứng dụng thật.
- Không thêm `instanceof`, ép kiểu hoặc `switch` theo concrete class chỉ để tránh một interface call nhỏ; nhánh kiểu có thể làm code phức tạp và hạn chế khả năng mở rộng.
- Không đánh dấu mọi lớp và phương thức là `final` chỉ với hy vọng tăng tốc. Dùng `final` khi đó là quyết định đúng về hợp đồng và khả năng mở rộng; để JIT tối ưu dựa trên profile thực tế.

Nếu mỗi lần delegation thực hiện I/O, truy vấn cơ sở dữ liệu hoặc gọi API thiết bị, chi phí đó thường lớn hơn nhiều so với một lời gọi phương thức trong cùng tiến trình. Trong trường hợp này, tối ưu bước dispatch thường không làm thay đổi đáng kể thời gian đầu-cuối.

## Cấp phát đối tượng: tạo lúc nào và sống bao lâu?

Bridge không bắt buộc tạo implementor mới cho mỗi lời gọi. Thời điểm tạo nên theo vòng đời và trạng thái của implementation:

| Loại implementor | Cách quản lý thường phù hợp | Lưu ý |
|---|---|---|
| Stateless, thread-safe | Có thể dùng chung ở phạm vi ứng dụng hoặc container singleton. | Không giữ dữ liệu riêng của request trong field mutable. |
| Có trạng thái theo request | Tạo theo request hoặc use case. | Đảm bảo trạng thái không rò sang request khác. |
| Giữ tài nguyên như socket/session | Tạo theo phạm vi tài nguyên và đóng đúng lúc. | Cần quy định rõ bên sở hữu và bên giải phóng. |
| Nhẹ, tạo rẻ, sống ngắn | Cấp phát bình thường khi cần. | Không cần object pool nếu chưa đo thấy áp lực allocation. |

Một cách sử dụng kém hiệu quả là tạo toàn bộ cặp abstraction/implementor trong mỗi lần gọi:

```java
byte[] render(Request request) {
    ReportRenderer renderer = new HtmlReportRenderer();
    ReportView report = new SalesReport(renderer, request.getRevenue());
    return report.generate();
}
```

Đoạn code này có thể hợp lý nếu mỗi renderer/report mang trạng thái riêng theo request. Nhưng nếu `HtmlReportRenderer` stateless và thread-safe, có thể tạo nó một lần tại composition root rồi chia sẻ. `SalesReport` vẫn có thể được tạo theo request vì nó chứa dữ liệu báo cáo riêng.

```java
final class ReportService {
    private final ReportRenderer renderer;

    ReportService(ReportRenderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    byte[] render(Request request) {
        ReportView report =
                new SalesReport(renderer, request.getRevenue());
        return report.generate();
    }
}
```

Ở đây renderer được tạo và tiêm một lần; mỗi báo cáo vẫn có dữ liệu riêng. Chỉ chia sẻ implementor khi hợp đồng và implementation thực sự an toàn khi dùng chung. Nếu backend giữ trạng thái mutable cho từng tài liệu, cần tạo scope phù hợp hoặc tách state ra đối tượng riêng.

## Tránh allocation không cần thiết trên đường chạy nóng

Một interface method không tự tạo đối tượng. Allocation thường đến từ thiết kế quanh lời gọi, chẳng hạn tạo wrapper hoặc request object mỗi lần gọi:

```java
void draw(Point point) {
    backend.draw(new DrawRequest(point.x(), point.y(), "red"));
}
```

Nếu `DrawRequest` chỉ gom vài giá trị và được tạo hàng triệu lần trong một vòng lặp nóng, hãy đo allocation rate trước. Có thể truyền các giá trị trực tiếp nếu hợp đồng vẫn rõ ràng:

```java
void draw(Point point) {
    backend.draw(point.x(), point.y(), "red");
}
```

Tuy nhiên, không nên loại bỏ value object chỉ để tiết kiệm một allocation giả định. Request object có thể giúp hợp đồng dễ hiểu, dễ mở rộng và có thể được JIT tối ưu trong một số trường hợp nhờ escape analysis hoặc scalar replacement. Hãy giữ cấu trúc dễ bảo trì cho đến khi profiler chỉ ra allocation đó là vấn đề.

Các cách giảm allocation có thể cân nhắc khi có bằng chứng:

- Tái sử dụng implementor stateless, thread-safe thay vì tạo lại ở mỗi thao tác.
- Tạo wrapper hoặc converter ở đúng scope, không tạo lặp trong vòng lặp nóng nếu có thể tái sử dụng an toàn.
- Tránh tạo collection tạm chỉ để chuyển tiếp một hoặc hai giá trị.
- Không tạo lambda, stream hoặc chuỗi định dạng trong đường chạy nóng nếu chúng tạo allocation đáng kể và có cách đơn giản hơn.
- Không giữ object graph lớn hơn vòng đời cần thiết; giải phóng tham chiếu đến tài nguyên khi hoàn tất.

Object pooling không phải lựa chọn mặc định. Pool có thể thêm đồng bộ, quản lý trạng thái và nguy cơ dùng lại đối tượng khi vẫn còn tham chiếu. Với nhiều đối tượng Java nhỏ, cấp phát và thu gom trong young generation thường đã được tối ưu tốt. Chỉ dùng pool khi benchmark đại diện chứng minh nó có lợi.

## Thiết kế benchmark để đo delegation

Không nên dùng một vòng lặp `System.nanoTime()` tự viết để kết luận một interface call mất bao nhiêu nanosecond. Kết quả dễ bị ảnh hưởng bởi JIT warmup, dead-code elimination, constant folding, GC và cách JVM chạy benchmark.

Với Java, JMH (Java Microbenchmark Harness) là công cụ phù hợp cho microbenchmark. Một benchmark nhỏ có thể so sánh thao tác trực tiếp với thao tác qua Bridge:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

interface VolumeDevice {
    int getVolume();
    void setVolume(int volume);
}

class VolumeTv implements VolumeDevice {
    private int volume = 20;

    public int getVolume() {
        return volume;
    }

    public void setVolume(int volume) {
        this.volume = volume;
    }
}

class VolumeRemoteControl {
    private final VolumeDevice device;

    VolumeRemoteControl(VolumeDevice device) {
        this.device = device;
    }

    int volumeUpByOne() {
        int nextVolume = device.getVolume() + 1;
        device.setVolume(nextVolume);
        return nextVolume;
    }
}

@State(Scope.Thread)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class BridgeCallBenchmark {
    private VolumeTv tv;
    private VolumeRemoteControl remote;

    @Setup
    public void setup() {
        tv = new VolumeTv();
        remote = new VolumeRemoteControl(tv);
    }

    @Benchmark
    public int directCall() {
        int nextVolume = tv.getVolume() + 1;
        tv.setVolume(nextVolume);
        return nextVolume;
    }

    @Benchmark
    public int bridgeCall() {
        return remote.volumeUpByOne();
    }
}
```

Trong benchmark này, `VolumeRemoteControl.volumeUpByOne()` thực hiện cùng thao tác đọc và cập nhật âm lượng qua `VolumeDevice`. Cả hai phương thức đều đọc một lần, cập nhật một lần và trả về giá trị mới để JMH tiêu thụ, tránh việc JVM loại bỏ toàn bộ công việc. `@Setup` tạo object graph ngoài phần đo hot path.

Benchmark construction riêng nếu muốn đo chi phí tạo object graph:

```java
@Benchmark
public RemoteControl createBridgeGraph() {
    return new RemoteControl(new Tv());
}
```

JMH tiêu thụ giá trị trả về của benchmark; điều này giúp phép đo phản ánh việc tạo và trả về object graph. Không trộn phép đo construction vào benchmark delegation nếu mục tiêu là hiểu riêng chi phí mỗi lần gọi.

Khi chạy JMH, có thể dùng GC profiler:

```bash
java -jar target/benchmarks.jar BridgeCallBenchmark -prof gc
```

Các số liệu hữu ích gồm:

- **Score / time per operation:** thời gian trung bình hoặc phân phối tùy benchmark mode.
- **`gc.alloc.rate.norm`:** lượng byte cấp phát trung bình trên mỗi operation.
- **`gc.alloc.rate`:** tốc độ cấp phát theo thời gian.
- **GC count và GC time:** tần suất và thời gian hoạt động của garbage collector.

Không diễn giải một lần chạy đơn lẻ như kết luận cuối cùng. Chạy đủ warmup, measurement và nhiều fork; kiểm tra benchmark có thực hiện cùng công việc và dùng cùng dữ liệu hay không. Ghi lại JDK, JVM flags, CPU, hệ điều hành và phiên bản thư viện để có thể so sánh.

## Đo workload thực tế, không chỉ một lời gọi nhỏ

Microbenchmark trả lời câu hỏi hẹp về chi phí một thao tác. Nó không cho biết hiệu năng toàn hệ thống. Với ứng dụng thực, cần đo:

- Throughput: số yêu cầu hoặc tác vụ hoàn tất trong một đơn vị thời gian.
- Latency: p50, p95, p99 để thấy cả độ trễ ở đuôi phân phối.
- Allocation rate và heap occupancy dưới tải thực tế.
- GC pause và tần suất GC.
- CPU profile để xác định delegation có thực sự chiếm tỷ lệ đáng kể.
- Thời gian I/O, serialization, render hoặc gọi thiết bị, vốn có thể chi phối toàn bộ thao tác.

Java Flight Recorder (JFR), Java Mission Control hoặc profiler phù hợp có thể giúp xác định allocation và call path trong môi trường gần production. Hãy so sánh phiên bản trước và sau refactor với cùng dữ liệu, cấu hình, tải và môi trường. Nếu hệ thống có nhiều request đồng thời, benchmark phải mô phỏng concurrency và contention thay vì chỉ chạy một thread.

## Tránh benchmark sai lệch

Các lỗi sau thường tạo kết luận sai về chi phí Bridge:

- **Không có warmup:** lần chạy đầu bao gồm class loading, JIT compilation và khởi tạo runtime.
- **Dead-code elimination:** kết quả không được sử dụng nên JVM có thể loại bỏ công việc.
- **Constant folding:** đầu vào và kết quả quá cố định khiến JIT tính trước thay vì thực hiện công việc đại diện.
- **So sánh khác workload:** một bên làm nhiều validation hoặc formatting hơn bên kia.
- **Tính cả setup trong một phép đo hot path:** benchmark đang đo tạo object chứ không phải delegation.
- **Chỉ chạy một fork:** kết quả có thể phụ thuộc profile hoặc trạng thái JVM của lần chạy đó.
- **Dùng benchmark tổng hợp để kết luận về I/O:** microbenchmark không đại diện cho network, database hoặc phần cứng.
- **Đọc mỗi thời gian trung bình:** p95/p99 và GC pause có thể quan trọng hơn với hệ thống tương tác.

Hãy kiểm tra bytecode hoặc JIT compilation log khi cần hiểu tối ưu hóa, nhưng không cần làm điều đó cho mọi bài đo. Bắt đầu bằng benchmark và profiler tiêu chuẩn; đào sâu khi kết quả có dấu hiệu bất thường.

## Đánh đổi về hiệu năng và khả năng bảo trì

Bridge có thể thêm một reference, một lớp ủy quyền và một số instance. Đổi lại, nó giảm sự kết hợp cứng giữa hai chiều biến thể, làm cho việc thêm backend hoặc abstraction mới ít ảnh hưởng đến phần còn lại. Trong nhiều ứng dụng, lợi ích bảo trì và khả năng thay thế có giá trị lớn hơn một chi phí dispatch nhỏ.

| Tình huống | Đánh giá | Hướng xử lý |
|---|---|---|
| Mỗi thao tác thực hiện I/O hoặc gọi dịch vụ bên ngoài | Dispatch thường là phần nhỏ của tổng thời gian. | Ưu tiên timeout, batching, caching và hiệu quả I/O. |
| Phương thức được gọi hàng triệu lần trong vòng lặp rất nhỏ | Indirection có thể đáng đo. | Benchmark JMH; giữ interface nếu chi phí không đáng kể. |
| Tạo hàng triệu cặp abstraction/implementor ngắn hạn | Allocation và GC có thể đáng kể. | Kiểm tra scope, tái sử dụng implementor an toàn và đo allocation. |
| Implementor stateless, thread-safe | Có thể chia sẻ để tránh tạo lại. | Quản lý ở composition root hoặc dependency container. |
| Implementor có trạng thái riêng cho từng request | Chia sẻ có thể gây lỗi dữ liệu hoặc race condition. | Dùng request scope hoặc tách state khỏi implementation dùng chung. |
| Hợp đồng quá nhỏ khiến một thao tác nghiệp vụ gọi hàng trăm primitive | Overhead và độ phức tạp có thể tăng. | Nâng mức thao tác implementor lên đúng ngữ nghĩa, không tạo interface cho từng bước nhỏ. |

Không nên hy sinh ranh giới abstraction chỉ để loại bỏ một indirection chưa được đo. Ngược lại, cũng không nên giữ một Bridge quá phức tạp nếu hai chiều biến thể không thực sự cần độc lập và chi phí thiết kế vượt lợi ích.

## Quy trình đánh giá trước và sau khi áp dụng Bridge

1. **Xác định baseline.** Đo throughput, latency, allocation và bộ nhớ của đường xử lý hiện tại với workload đại diện.
2. **Mô tả thay đổi cấu trúc.** Ghi lại số loại abstraction, implementor, instance được tạo và vòng đời của từng loại.
3. **Đo hot path riêng.** Dùng JMH so sánh lời gọi trực tiếp và lời gọi qua Bridge với cùng thao tác.
4. **Đo construction riêng.** Đo tạo abstraction/implementor và so sánh với cách khởi tạo cũ.
5. **Profile ứng dụng dưới tải.** Xác định delegation, allocation và GC chiếm bao nhiêu trong tổng chi phí.
6. **Tối ưu đúng nút thắt.** Thay đổi scope, tái sử dụng đối tượng, giảm allocation hoặc gộp thao tác nếu dữ liệu chỉ ra vấn đề.
7. **Đo lại cùng điều kiện.** Xác nhận cải thiện không làm sai hành vi, thread safety hoặc khả năng mở rộng.

## Checklist quyết định

- Có bằng chứng delegation chiếm tỷ lệ đáng kể trong CPU profile hoặc latency không?
- Allocation đến từ Bridge object graph hay từ request/wrapper/collection được tạo trong mỗi lời gọi?
- Implementor có thể chia sẻ an toàn hay cần scope riêng?
- Call site là monomorphic, polymorphic hay megamorphic trong workload thực tế?
- Benchmark đã có warmup, nhiều fork, kết quả được tiêu thụ và workload tương đương chưa?
- Đã đo cả allocation và GC thay vì chỉ đo thời gian trung bình chưa?
- Lợi ích mở rộng độc lập có đáng với chi phí object graph và độ phức tạp mới không?

Bridge có chi phí cấu trúc thực: thêm tham chiếu, bước ủy quyền và có thể thêm instance. Nhưng mức chi phí thực tế không thể suy ra từ mẫu thiết kế; nó phải được đo trên JVM và workload cụ thể. Giữ hợp đồng rõ ràng, quản lý vòng đời đúng scope và tối ưu khi có số liệu là cách cân bằng hiệu năng với khả năng mở rộng của Bridge.
