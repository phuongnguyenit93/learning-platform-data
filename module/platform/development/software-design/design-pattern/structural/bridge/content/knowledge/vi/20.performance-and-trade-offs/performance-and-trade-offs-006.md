# Đo hiệu năng bằng kịch bản đại diện trước khi tối ưu cấu trúc Bridge

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định chi phí runtime có thể xuất hiện khi Abstraction ủy quyền qua Implementor.
- Phân biệt chi phí dispatch với chi phí thực tế của backend như I/O, mạng hoặc phần cứng.
- Thiết kế benchmark công bằng để so sánh đường gọi trực tiếp và đường gọi qua Bridge.
- Sử dụng JMH để đo thời gian, throughput và chi phí khởi tạo.
- Cân nhắc hiệu năng cùng khả năng mở rộng, kiểm thử và bảo trì trước khi tối ưu.

## Bridge có thể tạo ra chi phí gì?

Bridge nối Abstraction với Implementor bằng composition. Một lời gọi nghiệp vụ thường đi từ client đến Abstraction, sau đó Abstraction gọi một phương thức qua tham chiếu Implementor. So với việc thực hiện mọi thao tác trực tiếp trong một lớp, cấu trúc này có thể thêm một bước ủy quyền hoặc một lời gọi phương thức ảo.

Ví dụ, khi client gọi `remote.volumeUp()`, luồng có thể là:

1. Client gọi phương thức trên `RemoteControl`.
2. `RemoteControl` đọc mức âm lượng qua `Device.volume()`.
3. `RemoteControl` tính mức mới.
4. `RemoteControl` gọi `Device.setVolume(level)`.
5. Concrete Implementor thực hiện thao tác thiết bị.

Các chi phí có thể xuất hiện gồm:

- **Lời gọi gián tiếp:** Abstraction gọi qua interface hoặc abstract class thay vì gọi trực tiếp phương thức cụ thể.
- **Tham chiếu bổ sung:** mỗi Abstraction thường giữ một tham chiếu Implementor.
- **Khởi tạo object graph:** composition root có thể tạo thêm đối tượng Abstraction và Concrete Implementor.
- **Chi phí điều phối:** một hành vi mức cao có thể gọi nhiều thao tác Implementor hoặc chuyển đổi dữ liệu giữa hai phía.

Đây là những khả năng cần đo, không phải bằng chứng rằng Bridge luôn chậm. Trên JVM, JIT compiler có thể inline phương thức và tối ưu lời gọi interface khi call site có kiểu runtime ổn định. Một Bridge nhỏ, monomorphic và dễ inline có thể có chi phí runtime rất thấp. Call site gặp nhiều kiểu triển khai, tạo nhiều đối tượng hoặc thực hiện logic điều phối phức tạp có thể tạo ra chi phí đáng kể hơn.

## Phân biệt chi phí Bridge với chi phí backend

Trong hệ thống thực tế, thời gian thực hiện công việc thường lớn hơn thời gian ủy quyền giữa các lớp. Một renderer có thể tạo chuỗi SVG trong bộ nhớ hoặc gửi lệnh đến dịch vụ từ xa. Một kho lưu trữ có thể ghi tệp, gọi mạng hoặc chờ cơ sở dữ liệu.

Nếu thao tác Implementor mất vài mili giây vì I/O, một lời gọi interface bổ sung thường chỉ chiếm phần nhỏ tổng thời gian. Nếu thao tác chỉ là phép tính số học rất ngắn được gọi hàng triệu lần, chi phí dispatch và allocation có thể đáng quan tâm hơn.

| Thành phần | Ví dụ | Cách xem xét |
|---|---|---|
| Dispatch và ủy quyền | Gọi `Device.setVolume()` qua interface | So sánh với đường gọi trực tiếp có cùng công việc |
| Logic Abstraction | Tính `Math.min(100, volume + 10)` | Đo riêng nếu đây là phần nóng |
| Logic Concrete Implementor | Chuyển đổi dữ liệu hoặc tạo lệnh thiết bị | Benchmark riêng và profile |
| I/O hoặc phần cứng | Ghi tệp, gửi HTTP, điều khiển thiết bị | Đo latency và throughput ở cấp tích hợp |
| Khởi tạo object graph | Tạo Remote và Device | Đo riêng nếu tần suất khởi tạo có ý nghĩa |
| Bộ nhớ | Object, buffer và dữ liệu trung gian | Quan sát allocation rate, heap và GC |

Không nên kết luận Bridge là nguyên nhân của độ trễ chỉ vì một request đi qua nhiều lớp. Hãy profile để tìm phần thực sự tiêu tốn CPU, cấp phát bộ nhớ hoặc chờ I/O.

## Xác định câu hỏi benchmark trước khi viết mã

Một benchmark hữu ích bắt đầu từ giả thuyết có thể kiểm chứng:

- Đường gọi qua `Device` có khác biệt đáng kể so với đường gọi trực tiếp đến lớp thiết bị không?
- Một call site chỉ gặp một Concrete Implementor có hành vi khác với call site gặp nhiều triển khai không?
- Việc tạo Remote và Device cho mỗi request có tốn kém hơn việc tái sử dụng object graph không?
- Một Abstraction phối hợp nhiều thao tác có làm tăng allocation hoặc thời gian xử lý trong workload thực không?

Xác định rõ metric cần quan sát:

- **Latency:** thời gian hoàn thành một thao tác hoặc chuỗi thao tác.
- **Throughput:** số thao tác hoàn thành trong một đơn vị thời gian.
- **Allocation rate:** lượng bộ nhớ cấp phát theo thời gian hoặc mỗi thao tác.
- **GC behavior:** tần suất và thời gian dừng do garbage collection.
- **CPU utilization:** phần CPU được sử dụng cho công việc.
- **Tail latency:** các percentile như p95 hoặc p99 trong hệ thống có tải và độ trễ biến động.

Không phải benchmark nào cũng cần đo tất cả chỉ số. Với phép đo dispatch nhỏ, average time và allocation có thể đủ cho giả thuyết ban đầu. Với dịch vụ có tải đồng thời, throughput và tail latency cũng rất quan trọng.

## Thiết kế phép so sánh công bằng

Để so sánh Bridge với đường gọi trực tiếp, hai bên phải làm cùng một công việc. Nếu phiên bản trực tiếp chỉ đọc một trường còn phiên bản Bridge thực hiện thêm xác thực, logging và chuyển đổi dữ liệu, kết quả không thể dùng để kết luận về chi phí của Bridge.

Một benchmark dispatch nên giữ các yếu tố sau tương đương:

1. Cùng dữ liệu đầu vào và trạng thái ban đầu.
2. Cùng thuật toán và số thao tác nghiệp vụ.
3. Cùng kiểu Concrete Implementor nếu mục tiêu là cô lập chi phí của lời gọi interface.
4. Cùng cách tiêu thụ kết quả để tránh compiler loại bỏ công việc không quan sát được.
5. Cùng JVM, tham số runtime, máy và tải nền.
6. Tách khởi tạo khỏi phép đo thao tác nếu ứng dụng tái sử dụng đối tượng trong thời gian dài.

Cũng cần đo kịch bản polymorphic nếu ứng dụng thực tế dùng nhiều Concrete Implementor tại cùng một call site. Benchmark chỉ dùng một implementation đại diện cho trường hợp monomorphic; nó không thể trả lời đầy đủ câu hỏi về call site có nhiều kiểu runtime.

## Dùng JMH thay cho phép đo thủ công

JMH (Java Microbenchmark Harness) là công cụ chuyên dụng để viết microbenchmark trên JVM. JMH quản lý warmup, measurement iteration, fork và cách thu thập kết quả. Những cơ chế này giúp giảm sai lệch phổ biến do JIT compilation, dead-code elimination, constant folding và trạng thái JVM.

Không nên đo bằng cách gọi `System.nanoTime()` quanh một vòng lặp ngắn rồi lấy trung bình. Kết quả có thể bị ảnh hưởng bởi warmup, JIT compilation, scheduling, GC và chi phí của chính phép đo.

Ví dụ dưới đây so sánh hai đường thực hiện cùng chuỗi thao tác: đặt âm lượng về 40, tăng 10 và đọc kết quả. Một đường giữ kiểu thiết bị cụ thể; đường còn lại giữ Implementor qua interface `Device`. Đối tượng được tạo ở setup để benchmark tập trung vào thao tác runtime.

### Mã benchmark JMH

Ví dụ yêu cầu dependency JMH trong module benchmark, gồm `jmh-core` và annotation processor `jmh-generator-annprocess`.

```java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
@State(Scope.Thread)
public class BridgeDispatchBenchmark {

    private InMemoryDevice directDevice;
    private InMemoryDevice bridgeDevice;
    private DirectControl direct;
    private BridgeControl bridge;

    @Setup(Level.Trial)
    public void setUp() {
        directDevice = new InMemoryDevice();
        bridgeDevice = new InMemoryDevice();
        direct = new DirectControl(directDevice);
        bridge = new BridgeControl(bridgeDevice);
    }

    @Benchmark
    public int directConcreteDispatch() {
        direct.setVolume(40);
        direct.volumeUp();
        return direct.volume();
    }

    @Benchmark
    public int bridgeInterfaceDispatch() {
        bridge.setVolume(40);
        bridge.volumeUp();
        return bridge.volume();
    }

    interface Device {
        int volume();
        void setVolume(int level);
    }

    static final class InMemoryDevice implements Device {
        private int volume;

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int level) {
            volume = level;
        }
    }

    // Baseline: tham chiếu có kiểu concrete.
    static final class DirectControl {
        private final InMemoryDevice device;

        DirectControl(InMemoryDevice device) {
            this.device = device;
        }

        void setVolume(int level) {
            device.setVolume(level);
        }

        void volumeUp() {
            device.setVolume(Math.min(100, device.volume() + 10));
        }

        int volume() {
            return device.volume();
        }
    }

    // Bridge-like path: Abstraction phụ thuộc Implementor contract.
    static final class BridgeControl {
        private final Device device;

        BridgeControl(Device device) {
            this.device = device;
        }

        void setVolume(int level) {
            device.setVolume(level);
        }

        void volumeUp() {
            device.setVolume(Math.min(100, device.volume() + 10));
        }

        int volume() {
            return device.volume();
        }
    }
}
```

Hai benchmark method trả về giá trị âm lượng để kết quả được tiêu thụ bởi JMH. Mỗi invocation thực hiện cùng chuỗi thao tác và kết thúc ở mức 50. `@Setup(Level.Trial)` tạo object graph trước các iteration đo, vì vậy phép đo không cộng chi phí khởi tạo vào thời gian xử lý mỗi invocation.

Đây là benchmark dispatch monomorphic: mỗi trường `Device` chỉ trỏ đến `InMemoryDevice`. JVM có thể nhận ra kiểu runtime ổn định và inline lời gọi interface. Kết quả trả lời câu hỏi về trường hợp một Abstraction được gắn với một implementation ổn định; nó không đại diện cho mọi hệ thống Bridge.

Đường trực tiếp là baseline tối giản để so sánh cách gọi đến cùng lớp thiết bị. Nó không phải thiết kế nghiệp vụ đầy đủ thay thế Bridge. Mục đích là cô lập phần khác biệt liên quan đến kiểu tham chiếu và cấu trúc ủy quyền.

### Chạy benchmark và đọc kết quả

Khi cấu hình JMH trong một dự án Maven, có thể đóng gói benchmark thành executable jar rồi chạy class benchmark. Tên artifact và đường dẫn jar phụ thuộc cấu hình dự án:

```bash
java -jar target/benchmarks.jar BridgeDispatchBenchmark
```

JMH sẽ thực hiện warmup và measurement theo annotation. Bảng kết quả AverageTime thường biểu diễn thời gian trung bình cho một operation; giá trị thấp hơn nghĩa là benchmark hoàn thành nhanh hơn trong điều kiện đã đo.

Không nên chỉ nhìn một con số. Hãy xem:

- Kết quả giữa các fork có ổn định không.
- Sai số hoặc độ phân tán có lớn so với chênh lệch quan sát không.
- Có tiến trình nền, CPU throttling hoặc GC bất thường không.
- Chênh lệch có lặp lại trên máy và phiên bản JVM mục tiêu không.
- Kết quả có ảnh hưởng đến latency hoặc throughput mà người dùng thực sự quan sát không.

Nếu hai đường có kết quả gần nhau trong sai số đo, không có bằng chứng thuyết phục rằng dispatch của Bridge tạo ra khác biệt có ý nghĩa trong kịch bản này. Nếu có khác biệt lặp lại, cần profile để xác định nó đến từ dispatch, allocation, logic khác hay điều kiện benchmark.

## Đo thêm trường hợp polymorphic

Trong production, một `RemoteControl` có thể được tạo với TV hoặc Radio. Nếu cùng một call site trong `RemoteControl` thường xuyên gặp nhiều lớp Concrete Implementor, call site có thể trở thành polymorphic hoặc megamorphic tùy số kiểu và profile runtime.

Để đánh giá tình huống đó:

- Tạo ít nhất hai Concrete Implementor có chi phí thao tác tương đương.
- Dùng phân bố lời gọi gần với production, ví dụ 80% TV và 20% Radio nếu đó là lưu lượng thực tế.
- Giữ cùng phân bố dữ liệu giữa các lần chạy.
- Không đặt nhánh `if` hoặc logic chọn thiết bị khác nhau chỉ ở một phía benchmark.
- Profile để xác định JIT có inline hoặc dùng inline cache cho call site hay không.

Benchmark polymorphic cần được thiết kế cẩn thận vì bản thân việc chọn implementation cũng có thể thêm nhánh và truy cập mảng. Hãy đo baseline chọn phần tử tương ứng nếu cần tách riêng chi phí lựa chọn khỏi dispatch. Không lấy benchmark synthetic với phân bố kiểu tùy tiện làm đại diện cho production.

## Đo chi phí khởi tạo riêng với chi phí thao tác

Bridge thường tạo một object Abstraction và một object Implementor. Nhưng các đối tượng này thường được khởi tạo một lần ở composition root rồi tái sử dụng cho nhiều request. Nếu benchmark tạo mới toàn bộ object graph trong mỗi invocation trong khi production tái sử dụng, kết quả sẽ phóng đại chi phí thường xuyên.

Nếu ứng dụng thật sự tạo Bridge cho mỗi request hoặc mỗi phiên, hãy đo riêng chi phí khởi tạo. Ví dụ có thể bổ sung các benchmark method trả về object mới:

```java
@Benchmark
public BridgeControl createBridgeGraph() {
    return new BridgeControl(new InMemoryDevice());
}

@Benchmark
public DirectControl createDirectGraph() {
    return new DirectControl(new InMemoryDevice());
}
```

Đặt các method này trong benchmark class phù hợp với visibility của các lớp lồng nhau. Kết quả trả về để JMH có thể quan sát object được tạo. Phép đo này trả lời câu hỏi về allocation và wiring, không phải thời gian gọi `volumeUp()` sau khi object đã tồn tại.

Nếu backend mở kết nối hoặc khởi tạo SDK, hãy đo thời gian startup ở benchmark hoặc bài kiểm thử hiệu năng tích hợp riêng. Không gộp chi phí mạng, DNS, TLS hoặc khởi tạo driver vào microbenchmark chỉ nhằm so sánh dispatch.

## Đo allocation và garbage collection

Một Bridge đơn giản thường chỉ thêm một tham chiếu đến Implementor; việc giữ tham chiếu không tự tạo allocation mỗi lần gọi. Allocation tăng khi code tạo object mới trong đường nóng, ví dụ tạo wrapper, collection, buffer hoặc object chuyển đổi cho từng thao tác.

Có thể dùng profiler tích hợp với JMH hoặc công cụ như Java Flight Recorder để quan sát allocation và GC. Hãy kiểm tra:

- Bytes allocated per operation.
- Tỷ lệ tạo object theo request.
- Tần suất và thời gian GC.
- Object nào chiếm phần lớn allocation.
- Có thể tái sử dụng buffer hoặc object an toàn không.

Không tối ưu bằng cách chia sẻ một object có trạng thái giữa các luồng nếu điều đó làm sai ngữ nghĩa hoặc tạo race condition. Vòng đời và thread safety của Implementor phải theo hợp đồng ứng dụng.

## Đo workload đại diện ở cấp hệ thống

Microbenchmark giúp trả lời câu hỏi hẹp về một đoạn code. Nó không thay thế benchmark ở cấp use case. Một ứng dụng dùng Bridge để xuất báo cáo cần được đo bằng workload gần với hành vi thực tế:

- Kích thước báo cáo nhỏ, trung bình và lớn.
- Tần suất xuất đồng thời.
- Các renderer hoặc backend thực tế.
- Dữ liệu đầu vào và mức độ phức tạp của định dạng.
- Thời gian tạo nội dung, ghi file hoặc gửi dữ liệu.
- Lỗi, retry và timeout nếu backend có thể thất bại.

Với dịch vụ điều khiển thiết bị, hãy đo cả thời gian gửi lệnh và phản hồi thiết bị. Nếu thiết bị phản hồi sau 40 ms, chênh lệch dispatch vài nano giây giữa hai cách tổ chức không phải nơi tối ưu có tác động lớn nhất.

| Mục tiêu | Metric phù hợp |
|---|---|
| Giảm thời gian xử lý một lệnh nội bộ | Average time hoặc latency distribution |
| Tăng số request xử lý mỗi giây | Throughput |
| Giảm bộ nhớ khi tải cao | Allocation rate, heap và GC |
| Đáp ứng yêu cầu p99 | Tail latency trong tải gần production |
| Giảm thời gian khởi động | Startup time và thời gian khởi tạo dependency |

## Những đánh đổi của Bridge ngoài thời gian chạy

Hiệu năng không phải tiêu chí duy nhất. Bridge có thể làm tăng số kiểu và số quan hệ trong object graph, nhưng đổi lại nó cô lập thay đổi và cho phép kiểm thử hai chiều độc lập.

| Khía cạnh | Lợi ích | Chi phí hoặc rủi ro |
|---|---|---|
| Khả năng mở rộng | Thêm abstraction hoặc implementation mà ít ảnh hưởng phía kia | Phải duy trì hợp đồng Implementor ổn định |
| Kiểm thử | Có thể inject fake hoặc stub để test Abstraction | Cần contract test cho từng Concrete Implementor |
| Bảo trì | Logic nghiệp vụ và chi tiết backend có ranh giới rõ | Người đọc cần hiểu vai trò và luồng ủy quyền |
| Số lớp | Tránh lớp kết hợp tăng theo tích hai chiều | Có thêm interface, lớp cơ sở và factory |
| Runtime | JIT có thể tối ưu lời gọi interface; backend có thể thay thế | Có thể có dispatch, allocation và indirection bổ sung |
| Vòng đời | Composition root quản lý implementation tập trung | Phải xác định scope, ownership và thread safety |

Nếu chỉ có một abstraction, một implementation và không có dự định mở rộng, Bridge có thể tạo thêm cấu trúc không cần thiết. Nếu hai chiều thay đổi độc lập và số tổ hợp tăng, chi phí cấu trúc có thể được bù bằng khả năng phát triển và bảo trì.

## Tránh các sai lầm khi benchmark

Một số lỗi thường khiến kết luận về Bridge không đáng tin cậy:

- **Đo trước khi warmup:** lần gọi đầu có thể bao gồm class loading, JIT compilation và khởi tạo runtime.
- **Đặt công việc quá nhỏ trong vòng lặp thủ công:** overhead của timer và tối ưu hóa compiler có thể lấn át công việc cần đo.
- **So sánh hai đoạn code không tương đương:** khác thuật toán, dữ liệu hoặc số lời gọi khiến kết quả không còn cô lập được Bridge.
- **Để compiler loại bỏ kết quả:** nếu kết quả không được tiêu thụ, JIT có thể loại bỏ một phần hoặc toàn bộ phép tính.
- **Chỉ chạy một lần:** scheduling, nhiệt độ CPU, GC và tiến trình nền có thể làm sai lệch kết quả.
- **Trộn startup với steady state:** tạo object graph trong benchmark thao tác dù production tái sử dụng object.
- **Dùng một kiểu runtime để kết luận cho mọi call site:** benchmark monomorphic không đại diện cho call site polymorphic.
- **Tối ưu theo số đo không có ý nghĩa người dùng:** chênh lệch nhỏ trong microbenchmark có thể không ảnh hưởng latency hoặc throughput của hệ thống.

## Quy trình quyết định có nên tối ưu Bridge

Có thể áp dụng trình tự sau trước khi thay đổi thiết kế:

1. **Xác định use case chậm.** Dùng metric hoặc profiling để tìm đường thực thi thực sự có vấn đề.
2. **Đặt giả thuyết cụ thể.** Ví dụ, allocation do tạo wrapper mỗi request có thể làm tăng GC.
3. **Tạo baseline.** Đo phiên bản hiện tại bằng workload, JVM và môi trường đã ghi nhận.
4. **Thiết kế phép đo cô lập.** So sánh hai đường thực hiện cùng công việc và tách riêng startup với steady state.
5. **Đo nhiều lần.** Dùng warmup, measurement iteration và nhiều fork; xem sai số và độ ổn định.
6. **Profile khi có chênh lệch.** Xác định chi phí đến từ dispatch, allocation, backend hay I/O.
7. **Thử tối ưu nhỏ.** Chỉ thay đổi phần đã xác định là bottleneck và giữ hợp đồng Bridge.
8. **Đo lại workload đại diện.** Xác minh cải thiện microbenchmark có chuyển thành lợi ích ở cấp hệ thống không.
9. **Đánh giá đánh đổi.** So sánh lợi ích hiệu năng với độ phức tạp, khả năng thay thế và chi phí bảo trì.

Các tối ưu như giảm allocation trong đường nóng, tái sử dụng object an toàn hoặc thu gọn các thao tác nhỏ có thể phù hợp nếu profile chứng minh chúng quan trọng. Không nên bỏ interface hoặc ghép hai chiều trở lại chỉ vì giả định rằng một lời gọi interface chắc chắn chậm.

## Ghi nhớ

Bridge có thể thêm một lớp ủy quyền, tham chiếu và chi phí khởi tạo, nhưng JIT có thể tối ưu nhiều lời gọi interface khi kiểu runtime ổn định. Hãy đo bằng JMH cho câu hỏi microbenchmark và bằng workload đại diện cho hiệu năng hệ thống. Tách dispatch, logic nghiệp vụ, allocation, startup và I/O thành những phép đo phù hợp. Chỉ tối ưu khi có bằng chứng về bottleneck và lợi ích đo được; cân nhắc cả khả năng mở rộng, kiểm thử và bảo trì mà Bridge mang lại.
