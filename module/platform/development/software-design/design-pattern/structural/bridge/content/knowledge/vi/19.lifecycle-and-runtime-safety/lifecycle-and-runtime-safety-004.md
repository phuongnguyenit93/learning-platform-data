# Đặt retry và timeout đúng trách nhiệm, xét tính lặp an toàn của thao tác

Trong mẫu thiết kế **Bridge**, abstraction cung cấp API cấp cao cho client, còn implementor chịu trách nhiệm thực hiện thao tác qua một công nghệ hoặc thiết bị cụ thể. Sự phân tách này trở nên đặc biệt quan trọng khi implementor gọi mạng, điều khiển thiết bị, ghi dữ liệu hoặc phụ thuộc vào dịch vụ bên ngoài: các thao tác đó có thể **chậm, hết thời gian chờ hoặc trả về lỗi tạm thời**.

Khi gặp lỗi, ta thường nghĩ đến hai cơ chế: **timeout** để giới hạn thời gian chờ và **retry** để thử lại. Nhưng đặt chúng sai tầng có thể khiến một yêu cầu bị lặp nhiều lần, mất kiểm soát thời gian hoặc tạo tác dụng phụ ngoài ý muốn. Một thao tác như đặt nguồn điện về ON khác bản chất với thao tác đảo trạng thái nguồn; đặt âm lượng thành 30 khác với tăng âm lượng thêm 5.

Bài này hướng dẫn cách phân trách nhiệm retry/timeout giữa abstraction và implementor của Bridge, cách sử dụng một ngân sách thời gian chung và cách kiểm tra tính **idempotent** (lặp lại an toàn) trước khi cho phép retry.

## 1. Hai chiều Bridge và các ranh giới chịu lỗi

Xét hệ thống điều khiển thiết bị:

- **Remote** là abstraction: client yêu cầu bật thiết bị, đọc trạng thái hoặc tăng âm lượng.
- **BasicRemote** và **AdvancedRemote** là refined abstraction: thêm các cách điều khiển nghiệp vụ.
- **Device** là implementor contract: đọc trạng thái, đặt nguồn và đặt mức âm lượng đích.
- **NetworkDevice** là concrete implementor: chuyển các thao tác sang lời gọi mạng hoặc SDK.
- **DeviceTransport** là tầng giao tiếp bên trong NetworkDevice: gửi từng yêu cầu và áp dụng timeout cho lời gọi thực tế.

~~~mermaid
classDiagram
    class Remote {
        <<Abstraction>>
        #Device device
        +powerOn(operationId, budget)
        +volumeUp(budget)
    }
    class BasicRemote
    class AdvancedRemote
    class Device {
        <<Implementor>>
        +readState(budget) DeviceState
        +setPower(on, operationId, budget)
        +setVolume(level, operationId, budget)
    }
    class NetworkDevice {
        -DeviceTransport transport
        -retryTransient(...)
    }
    class DeviceTransport {
        <<Transport>>
        +read(timeout)
        +writePower(on, key, timeout)
        +writeVolume(level, key, timeout)
    }

    Remote <|-- BasicRemote
    Remote <|-- AdvancedRemote
    Device <|.. NetworkDevice
    Remote --> Device : Bridge composition
    NetworkDevice --> DeviceTransport : delegates I/O
~~~

Bridge giữ Remote độc lập với giao thức mạng hoặc hãng thiết bị. NetworkDevice có thể chuyển sang một transport khác mà Remote không cần thay đổi, miễn là hợp đồng Device và ngữ nghĩa lỗi vẫn được giữ.

## 2. Timeout có nhiều cấp khác nhau

**Timeout** không phải một con số duy nhất. Trong một yêu cầu đi qua nhiều tầng, cần phân biệt:

| Loại thời hạn | Ai thường quyết định | Ý nghĩa |
|---|---|---|
| **Deadline toàn thao tác** | Request handler hoặc abstraction điều phối | Tổng thời gian được phép dành cho một yêu cầu nghiệp vụ |
| **Timeout mỗi lần gọi I/O** | Concrete implementor hoặc transport | Giới hạn thời gian chờ một lần kết nối/đọc/ghi |
| **Thời gian lùi giữa các lần thử** | Tầng được giao quyền retry | Khoảng chờ trước khi thử lại để tránh gây thêm tải |
| **Thời hạn từ phía caller** | Client hoặc tầng điều phối phía trên | Giới hạn ngoài cùng phải được tôn trọng và truyền xuống |

Ví dụ, client cho thao tác bật TV ngân sách **700 ms**. NetworkDevice có thể giới hạn mỗi lần gọi mạng ở **180 ms**, retry tối đa 3 lần với khoảng lùi. Dù còn lượt retry, nó vẫn phải dừng khi hết 700 ms.

Nếu mỗi tầng tự áp dụng timeout 700 ms rồi tự retry, tổng thời gian có thể vượt yêu cầu ban đầu. Cách đúng là giữ một **deadline hoặc ngân sách còn lại**, truyền xuống các lời gọi con và lấy thời gian chờ mỗi lần không lớn hơn ngân sách còn lại.

Một timeout chỉ nói rằng **phía gọi chưa xác nhận được kết quả đúng hạn**. Nó không tự chứng minh rằng lệnh chưa được thực thi. Thiết bị có thể đã bật nguồn nhưng phản hồi xác nhận bị mất trên đường mạng.

## 3. Retry là quyết định dựa trên ngữ nghĩa, không chỉ dựa trên exception

Trước khi retry, hãy trả lời ba câu hỏi:

1. **Lỗi có khả năng tạm thời không?** Ví dụ mất kết nối ngắn, HTTP 503 hoặc giới hạn tốc độ có hướng dẫn thử lại. Sai dữ liệu, thiếu quyền và vi phạm hợp đồng thường không thể sửa bằng retry.
2. **Lặp thao tác có an toàn không?** Đặc biệt khi phản hồi bị mất sau khi server đã xử lý xong.
3. **Còn đủ ngân sách thời gian và số lần thử không?** Retry sau deadline không còn mang lại giá trị cho yêu cầu hiện tại.

Một bảng quyết định thường gặp:

| Thao tác | Có thể retry mù quáng? | Lý do |
|---|---|---|
| Đọc trạng thái thiết bị | Thường có, nếu thao tác đọc không có tác dụng phụ | Nhiều lần đọc không tạo thêm một lệnh thay đổi trạng thái |
| Đặt nguồn thành ON | Có điều kiện | Gửi lại trạng thái đích có thể an toàn; phải xem xét các tác dụng phụ và cơ chế xác nhận của thiết bị |
| Đặt âm lượng bằng 30 | Có điều kiện | Lặp lại cùng giá trị đích thường giữ cùng trạng thái cuối |
| Đảo nguồn (toggle) | Không | Gửi hai lần có thể bật rồi tắt |
| Tăng âm lượng thêm 5 | Không | Hai lần thực hiện có thể tăng tổng cộng 10 |
| Thu tiền hoặc tạo đơn hàng | Không, trừ khi có cơ chế idempotency thích hợp | Timeout sau khi commit có thể dẫn đến xử lý trùng |

**Idempotent** có nghĩa là lặp lại cùng thao tác với cùng dữ liệu không tạo thêm thay đổi có ý nghĩa so với một lần thực hiện. Đây là thuộc tính của **hành vi thực tế**, không chỉ của tên phương thức. Chẳng hạn, setPower(true) có thể không idempotent nếu mỗi lần gọi còn tạo một phiên mới, phát thông báo hoặc ghi giao dịch tính phí.

Đối với thao tác có tác dụng phụ, một **idempotency key** là mã định danh duy nhất của yêu cầu logic. Server hoặc thiết bị cần ghi nhận mã này để nhận ra những lần gửi lại cùng yêu cầu, không thực hiện lại tác dụng phụ và trả về kết quả nhất quán. Chỉ thêm tham số key vào chữ ký Java **không đủ**; phía nhận phải thực sự hỗ trợ lưu và đối chiếu key.

## 4. Đặt trách nhiệm ở đúng tầng

Các tầng có trách nhiệm riêng:

| Tầng | Nên chịu trách nhiệm | Không nên tự làm |
|---|---|---|
| Client hoặc request handler | Quyết định deadline bên ngoài, sinh/giữ idempotency key qua các lần gửi lại cùng yêu cầu | Retry mọi thao tác bất kể tác dụng phụ |
| **Remote (abstraction)** | Diễn đạt ý định nghiệp vụ, phối hợp các bước, chia ngân sách chung | Bắt lỗi mạng rồi retry cả chuỗi nghiệp vụ một cách mù quáng |
| **Device (implementor contract)** | Quy định ngữ nghĩa thao tác, lỗi, tham số budget và key | Rò rỉ exception/kiểu dữ liệu riêng của SDK |
| **NetworkDevice (concrete implementor)** | Phân loại lỗi có thể retry, áp dụng giới hạn số lần thử và backoff tại ranh giới I/O | Retry vô hạn hoặc tạo key mới ở mỗi lượt |
| **DeviceTransport** | Thực hiện một lời gọi thực tế và cưỡng chế per-attempt timeout | Tự retry thêm nếu NetworkDevice đã là chủ sở hữu retry |

Đây là một cách phân trách nhiệm phù hợp cho ví dụ, không phải quy luật cứng rằng mọi Bridge đều phải retry trong implementor. Trong hệ thống khác, một tầng điều phối chuyên biệt có thể sở hữu chính sách retry. Điều quan trọng là **mỗi thao tác có một nơi chịu trách nhiệm retry rõ ràng** và các tầng khác phải biết chính sách đó.

Nếu request handler retry 3 lần, Remote retry 3 lần và SDK cũng retry 3 lần, một yêu cầu có thể sinh tới **27 lần gọi thực tế** trong tình huống xấu. Vì vậy, hãy tránh cấu hình retry chồng nhau mà không tính tổng số lần thử.

## 5. Nguy hiểm của timeout sau khi đã thực thi

Xét thao tác bật nguồn:

~~~mermaid
sequenceDiagram
    participant Client
    participant Remote
    participant Device as NetworkDevice
    participant Server as Device Server
    Client->>Remote: powerOn(key=K, budget)
    Remote->>Device: setPower(ON, K, remaining)
    Device->>Server: setPower(ON, K)
    Server->>Server: Ghi nhận K và bật nguồn
    Server--xDevice: Phản hồi bị mất
    Note over Device: Timeout, kết quả chưa xác định
    Device->>Server: setPower(ON, K) lần thử lại
    Server->>Server: K đã xử lý, không thực thi lại
    Server-->>Device: Thành công trước đó
    Device-->>Remote: Thành công
    Remote-->>Client: Thành công
~~~

Ở đây, retry an toàn vì **cùng key K** được dùng ở cả hai lần gửi và phía nhận có cơ chế loại bỏ yêu cầu trùng. Nếu NetworkDevice tạo key mới trong mỗi lượt, phía nhận có thể xem đó là hai thao tác độc lập.

Nếu không có hỗ trợ idempotency từ thiết bị hoặc dịch vụ nhận, một timeout sau khi gửi lệnh có thể tạo trạng thái **không rõ đã thực hiện hay chưa**. Khi đó, tùy loại thao tác, có thể đọc lại trạng thái, đối soát theo mã giao dịch hoặc trả trạng thái chưa xác định cho tầng nghiệp vụ. Không nên biến mọi timeout thành lời gọi lại ngay lập tức.

Đọc lại trạng thái cũng có giới hạn: dữ liệu có thể đến chậm, bị cache, hoặc một người dùng khác đã thay đổi thiết bị. Phải xác định cơ chế xác nhận phù hợp với từng backend.

## 6. Ví dụ Java: timeout từng lần gọi và retry có giới hạn

Ví dụ dưới dùng Java 11 trở lên. **BasicRemote** là refined abstraction. **Device** là implementor contract. **NetworkDevice** retry những lỗi được phân loại là tạm thời, giữ nguyên idempotency key và luôn truyền thời gian còn lại xuống transport. **FakeTransport** chỉ mô phỏng việc thiết bị đã nhận lệnh nhưng xác nhận của lần đầu bị mất; nó không thực hiện I/O mạng thật.

~~~java
import java.time.Duration;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class BridgeRetryTimeoutDemo {
    static final class DeviceState {
        final boolean poweredOn;
        final int volume;

        DeviceState(boolean poweredOn, int volume) {
            this.poweredOn = poweredOn;
            this.volume = volume;
        }
    }

    // Implementor contract: budget là thời gian còn lại cho thao tác.
    interface Device {
        DeviceState readState(Duration budget);
        void setPower(boolean on, String operationId, Duration budget);
        void setVolume(int target, String operationId, Duration budget);
    }

    // Abstraction: diễn đạt các thao tác có ý nghĩa với người dùng.
    abstract static class Remote {
        protected final Device device;

        Remote(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        // Caller cung cấp key và có thể giữ nguyên qua retry ở tầng trên.
        public final void powerOn(String operationId, Duration budget) {
            device.setPower(true, operationId, budget);
        }

        // read-modify-write: không nên retry toàn bộ volumeUp một cách mù quáng.
        public final void volumeUp(Duration budget) {
            long started = System.nanoTime();
            DeviceState state = device.readState(remaining(started, budget));
            int target = Math.min(100, state.volume + 5);

            // Key chỉ bảo vệ việc gửi lại lệnh setVolume trong lần gọi này.
            String key = UUID.randomUUID().toString();
            device.setVolume(target, key, remaining(started, budget));
        }
    }

    static final class BasicRemote extends Remote {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Lỗi tạm thời: chỉ loại lỗi này được phép đi vào chính sách retry.
    static final class TransientTransportException extends RuntimeException {
        TransientTransportException(String message) {
            super(message);
        }
    }

    static final class DeadlineExceededException extends RuntimeException {
        DeadlineExceededException(String message) {
            super(message);
        }
    }

    static Duration remaining(long started, Duration budget) {
        Objects.requireNonNull(budget, "budget");
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long left = budget.toNanos() - (System.nanoTime() - started);
        if (left <= 0) {
            throw new DeadlineExceededException("Operation deadline reached");
        }
        return Duration.ofNanos(left);
    }

    // Mỗi phương thức ở transport chỉ gửi một lần, với timeout riêng.
    interface DeviceTransport {
        DeviceState read(Duration attemptTimeout);
        void writePower(
                boolean on, String key, Duration attemptTimeout);
        void writeVolume(
                int target, String key, Duration attemptTimeout);
    }

    // Concrete Implementor: duy nhất nơi này điều phối retry cho I/O.
    static final class NetworkDevice implements Device {
        private static final int MAX_ATTEMPTS = 3;
        private static final Duration PER_ATTEMPT = Duration.ofMillis(180);
        private final DeviceTransport transport;

        NetworkDevice(DeviceTransport transport) {
            this.transport = Objects.requireNonNull(transport, "transport");
        }

        @Override
        public DeviceState readState(Duration budget) {
            // Giả định read() không có tác dụng phụ.
            return retryTransient(budget, timeout -> transport.read(timeout));
        }

        @Override
        public void setPower(
                boolean on, String operationId, Duration budget) {
            requireKey(operationId);
            retryTransient(budget, timeout -> {
                transport.writePower(on, operationId, timeout);
                return null;
            });
        }

        @Override
        public void setVolume(
                int target, String operationId, Duration budget) {
            if (target < 0 || target > 100) {
                throw new IllegalArgumentException("volume must be 0..100");
            }
            requireKey(operationId);
            retryTransient(budget, timeout -> {
                transport.writeVolume(target, operationId, timeout);
                return null;
            });
        }

        private void requireKey(String key) {
            if (key == null || key.isBlank()) {
                throw new IllegalArgumentException("operationId is required");
            }
        }

        @FunctionalInterface
        interface Attempt<T> {
            T run(Duration timeout);
        }

        private <T> T retryTransient(Duration budget, Attempt<T> work) {
            long started = System.nanoTime();

            for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
                Duration left = remaining(started, budget);
                Duration perAttempt =
                        left.compareTo(PER_ATTEMPT) < 0 ? left : PER_ATTEMPT;
                try {
                    return work.run(perAttempt);
                } catch (TransientTransportException failure) {
                    if (attempt == MAX_ATTEMPTS) {
                        throw failure;
                    }

                    long backoffMillis = 50L * (1L << (attempt - 1));
                    Duration afterFailure = remaining(started, budget);
                    if (afterFailure.toNanos()
                            <= Duration.ofMillis(backoffMillis).toNanos()) {
                        throw new DeadlineExceededException(
                                "No time left for another attempt");
                    }

                    try {
                        Thread.sleep(backoffMillis);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(
                                "Retry interrupted", interrupted);
                    }
                }
            }
            throw new AssertionError("Unreachable");
        }
    }

    // Mô phỏng phía nhận có lưu key để không lặp tác dụng phụ.
    // Chỉ dùng tuần tự trong ví dụ; không mô phỏng thread safety hay timeout thật.
    static final class FakeTransport implements DeviceTransport {
        private final Set<String> processedKeys = new HashSet<>();
        private boolean poweredOn;
        private int volume = 20;
        private boolean dropFirstPowerAcknowledgement = true;

        @Override
        public DeviceState read(Duration attemptTimeout) {
            return new DeviceState(poweredOn, volume);
        }

        @Override
        public void writePower(
                boolean on, String key, Duration attemptTimeout) {
            if (processedKeys.add(key)) {
                poweredOn = on;
            }

            // Lệnh đã được áp dụng, nhưng phản hồi đầu tiên bị mất.
            if (dropFirstPowerAcknowledgement) {
                dropFirstPowerAcknowledgement = false;
                throw new TransientTransportException("ACK lost");
            }
        }

        @Override
        public void writeVolume(
                int target, String key, Duration attemptTimeout) {
            if (processedKeys.add(key)) {
                volume = target;
            }
        }
    }

    public static void main(String[] args) {
        FakeTransport transport = new FakeTransport();
        Remote remote = new BasicRemote(new NetworkDevice(transport));

        // Key đại diện cho một yêu cầu bật nguồn logic.
        String requestId = UUID.randomUUID().toString();
        remote.powerOn(requestId, Duration.ofMillis(700));
        remote.volumeUp(Duration.ofMillis(700));

        DeviceState result = transport.read(Duration.ofMillis(100));
        System.out.println(
                "Power=" + result.poweredOn + ", volume=" + result.volume);
        // Power=true, volume=25
    }
}
~~~

### Điều ví dụ bảo đảm và điều nó chưa bảo đảm

- **Bridge:** Remote chỉ biết hợp đồng Device; NetworkDevice che giấu giao thức truyền lệnh.
- **Retry có giới hạn:** tối đa ba lần cho một lời gọi Device, chỉ với TransientTransportException. Lỗi tham số không được retry.
- **Timeout có ngân sách:** mỗi lần gọi transport nhận timeout không vượt quá 180 ms và cũng không vượt quá phần ngân sách còn lại. Transport thật phải thực sự thực thi timeout được truyền vào.
- **Key ổn định:** khi setPower được thử lại, cùng operationId được dùng; FakeTransport nhận ra lần gửi trùng.
- **Lệnh đã thực hiện nhưng mất ACK:** lần thử đầu bật nguồn, sau đó phát sinh lỗi giả lập; lần gửi lại dùng cùng key nên không bật thêm lần nữa.
- **volumeUp không idempotent ở cấp nghiệp vụ:** chỉ lệnh setVolume với giá trị đã tính là lệnh có thể gửi lại trong vòng retry nội bộ; gọi lại toàn bộ volumeUp sẽ đọc trạng thái mới và tăng thêm 5 lần nữa.

Ví dụ không có mạng thật, không dùng jitter và không xử lý nhiều luồng trong FakeTransport. Với hệ thống thật, transport phải cưỡng chế timeout, phía nhận phải lưu idempotency key đủ lâu và cơ chế đồng thời phải được thiết kế theo thiết bị hoặc dịch vụ thực tế.

## 7. Cẩn thận với thao tác read-modify-write

**volumeUp()** có hai bước: đọc mức hiện tại, sau đó đặt mức mới. Đây là một thao tác **read-modify-write**. Dù mỗi lệnh setVolume với giá trị đích cụ thể có thể gửi lại an toàn, toàn bộ chuỗi vẫn không tự động idempotent.

Giả sử âm lượng ban đầu là 20:

1. Lần đầu gọi volumeUp đọc 20 và đặt thành 25.
2. Phản hồi cho client bị mất sau khi lệnh đã hoàn thành.
3. Client gọi lại volumeUp, đọc 25 rồi đặt thành 30.

Kết quả là âm lượng tăng 10 dù người dùng chỉ định tăng 5 một lần.

Ngoài ra, hai remote gọi volumeUp đồng thời có thể cùng đọc 20 và cùng đặt 25, khiến một lần tăng bị mất. Retry không giải quyết được xung đột đồng thời này. Nếu cần bảo đảm **tăng đúng một lần**, có thể:

- Chuyển thao tác tăng vào thiết bị/dịch vụ nhận và dùng một idempotency key cho chính lệnh tăng.
- Dùng thao tác compare-and-set dựa trên phiên bản trạng thái, rồi giải quyết xung đột theo quy tắc nghiệp vụ.
- Đặt các thay đổi âm lượng của một thiết bị qua hàng đợi tuần tự.

Mỗi lựa chọn có trade-off riêng. Chọn theo yêu cầu về độ chính xác, độ trễ và khả năng hỗ trợ của backend.

## 8. Timeout và hủy không đồng nghĩa với rollback

Khi deadline hết, phần mềm phía gọi có thể dừng chờ, trả lỗi hoặc gửi tín hiệu hủy. Nhưng những việc đó không bảo đảm thiết bị hoặc server đã hoàn tác lệnh trước đó.

Ví dụ, request thu tiền có thể đã được ghi nhận trước khi client timeout. Việc đóng kết nối không tự động hủy giao dịch. Tương tự, lệnh bật thiết bị có thể đã được áp dụng dù Remote nhận được timeout.

Vì vậy, hợp đồng Device nên mô tả rõ các khả năng quan sát lỗi:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Thành công được xác nhận | Phía nhận trả kết quả hợp lệ | Tiếp tục quy trình |
| Thất bại chắc chắn trước khi gửi | Không có tác dụng phụ nào được tạo | Có thể sửa lỗi hoặc retry theo chính sách |
| Timeout sau khi đã gửi | Không rõ phía nhận có thực hiện hay chưa | Đối soát, tra cứu bằng key hoặc xử lý kết quả chưa xác định |
| Lỗi nghiệp vụ chắc chắn | Dữ liệu không hợp lệ, thiếu quyền, xung đột | Không retry mù quáng |
| Đã hủy phía client | Client không chờ kết quả nữa | Vẫn cần kiểm tra trạng thái phía nhận nếu có tác dụng phụ |

Trong API thực tế, có thể định nghĩa các loại lỗi như **TransientFailure**, **DeadlineExceeded**, **PermanentFailure** và **UnknownOutcome**. Concrete implementor chuyển lỗi đặc thù của SDK sang những khái niệm được hợp đồng công bố để abstraction xử lý nhất quán.

## 9. Quy tắc backoff, jitter và giới hạn retry

Retry không nên diễn ra liên tiếp với tốc độ tối đa. Nếu nhiều client đồng thời nhận lỗi, việc thử lại ngay có thể gây thêm tải lên hệ thống đang gặp sự cố.

Một chính sách phổ biến là:

- Giới hạn số lần thử, ví dụ tối đa 3 lần gồm cả lần đầu.
- Dùng **exponential backoff**: các khoảng lùi như 50 ms, 100 ms, 200 ms.
- Thêm **jitter** (độ lệch ngẫu nhiên có giới hạn) để các client không cùng gửi lại tại một thời điểm.
- Tôn trọng **Retry-After** nếu giao thức hỗ trợ và thời điểm đó còn nằm trong deadline.
- Dừng khi hết ngân sách thời gian, bị hủy, hoặc gặp lỗi không thể retry.
- Kết hợp circuit breaker hoặc giới hạn số yêu cầu đồng thời nếu có nguy cơ làm quá tải backend.

**Không có bộ giá trị cố định nào đúng cho mọi hệ thống.** Timeout và backoff cần dựa trên độ trễ thực tế, mức chấp nhận lỗi, chi phí thao tác và mục tiêu thời gian phản hồi. Đặc biệt, nếu request đã bị hủy, đừng tiếp tục retry chỉ vì còn số lần thử theo cấu hình.

Trong Java, Thread.sleep như ví dụ chỉ phù hợp để minh họa hoặc dùng trong mã đồng bộ có số lượng luồng được kiểm soát. Với HTTP client bất đồng bộ hoặc event loop, hãy dùng bộ lập lịch không chặn luồng và cơ chế hủy phù hợp.

## 10. Thay ConcreteImplementor mà vẫn giữ ngữ nghĩa vận hành

Bridge cho phép thay NetworkDevice bằng UsbDevice, BluetoothDevice hoặc một backend giả lập, nhưng **mọi implementor phải tuân thủ cùng hợp đồng**:

- readState trả về trạng thái có ý nghĩa như nhau.
- setPower(true) có nghĩa là đặt trạng thái mong muốn thành ON.
- setVolume(target) đặt một mức tuyệt đối, không tăng tương đối.
- Timeout và lỗi được chuyển thành các loại mà tầng trên hiểu.
- Khi nhận cùng operationId, phải tuân thủ ngữ nghĩa lặp an toàn đã công bố; nếu backend không hỗ trợ, hợp đồng phải nói rõ giới hạn và tầng điều phối phải có chiến lược khác.

Không nên giả định rằng BluetoothDevice cũng có thể retry y như NetworkDevice. Một transport cục bộ có thể thất bại theo cách khác, có giới hạn tốc độ gửi lệnh khác hoặc không hỗ trợ deduplication. Concrete implementor có thể sử dụng chính sách nội bộ khác nhau, nhưng không được tự làm thay đổi ý nghĩa nghiệp vụ mà Remote kỳ vọng.

Nếu một backend không thể đáp ứng khả năng bắt buộc, hãy tách capability hoặc điều chỉnh hợp đồng. Đừng âm thầm ném UnsupportedOperationException cho thao tác mà Device đã cam kết thực hiện.

## 11. Lỗi thiết kế thường gặp

- **Retry cả thao tác toggle.** Hai lần gọi có thể triệt tiêu tác dụng của nhau. Hãy ưu tiên lệnh đặt trạng thái đích và key ổn định.
- **Sinh key mới cho mỗi attempt.** Mỗi lần retry bị phía nhận hiểu là một yêu cầu mới, làm mất ý nghĩa idempotency.
- **Dùng key mà phía nhận không lưu.** Tham số chỉ là chuỗi dữ liệu nếu server không thực thi deduplication.
- **Nhiều tầng cùng retry.** Số lượt I/O tăng theo cấp số nhân và có thể vượt deadline.
- **Reset timeout khi retry.** Mỗi attempt lại nhận toàn bộ ngân sách ban đầu, khiến thời gian end-to-end quá dài.
- **Retry cả lỗi dữ liệu hoặc thiếu quyền.** Những lỗi không tạm thời không tự biến mất chỉ vì thử lại.
- **Cho rằng timeout nghĩa là thất bại chắc chắn.** Lệnh có thể đã thành công, chỉ có phản hồi bị mất.
- **Cho rằng đọc rồi đặt lại là nguyên tử.** Hai remote có thể ghi đè trạng thái của nhau.
- **Cập nhật giao diện Device theo exception của SDK.** Làm abstraction phụ thuộc công nghệ; hãy chuẩn hóa lỗi ở implementor.
- **Không theo dõi thời gian và số lần thử.** Không thể biết retry có giúp tăng tỷ lệ thành công hay đang gây thêm tải.

## 12. Gợi ý refactor một Bridge hiện có

Giả sử Remote hiện bắt mọi exception rồi gọi lại Device.togglePower() ba lần. Có thể refactor theo trình tự:

1. Ghi lại **ý nghĩa nghiệp vụ** của từng phương thức: đọc, đặt trạng thái đích, tăng tương đối hay tạo mới một thực thể.
2. Đánh dấu những phương thức không idempotent; thay toggle bằng setPower(target) nếu backend hỗ trợ.
3. Xác định nơi sở hữu deadline tổng và truyền ngân sách còn lại xuống implementor.
4. Chỉ định **một tầng** chịu trách nhiệm retry cho từng lời gọi I/O; tắt retry ẩn ở các tầng còn lại hoặc tính chúng trong chính sách chung.
5. Chuẩn hóa lỗi tạm thời, lỗi vĩnh viễn, timeout và kết quả không xác định trong implementor contract.
6. Đảm bảo idempotency key được tạo ở ranh giới của **yêu cầu logic** và giữ nguyên qua những lần gửi lại của chính yêu cầu đó.
7. Bổ sung backoff, jitter, giới hạn số lần thử và cơ chế hủy.
8. Kiểm tra tình huống mất ACK sau khi thực hiện, hai lời gọi đồng thời, hết deadline và thay backend.

Nếu thao tác có tác dụng phụ không thể deduplicate, hãy ưu tiên cơ chế đối soát hoặc trả trạng thái chưa xác định cho tầng nghiệp vụ thay vì tự động retry không giới hạn.

## 13. Tự kiểm tra

**Tình huống A:** Remote gọi togglePower(). NetworkDevice timeout ngay sau khi thiết bị đã đảo nguồn. Có nên retry cùng lệnh toggle không?

**Gợi ý:** Không nên retry mù quáng. Toggle không idempotent. Cần lệnh đặt trạng thái đích, cơ chế kiểm tra/đối soát hoặc idempotency được backend thực sự hỗ trợ.

**Tình huống B:** Mỗi attempt có timeout 250 ms, deadline toàn thao tác là 500 ms. Sau attempt đầu hết 250 ms và backoff 100 ms, attempt thứ hai có thể dùng timeout 250 ms không?

**Gợi ý:** Không. Chỉ còn khoảng 150 ms trước deadline (bỏ qua overhead), nên attempt thứ hai phải dùng timeout không lớn hơn phần thời gian còn lại.

**Tình huống C:** Một lời gọi API bị retry ở request handler hai lần, Remote ba lần và SDK ba lần. Có thể xảy ra bao nhiêu lần gọi SDK?

**Gợi ý:** Nếu các mức tính theo số lần thử tối đa tương ứng, có thể có tới 2 × 3 × 3 = 18 lượt. Cần đặt một chủ sở hữu retry và tính ngân sách tổng.

**Tình huống D:** Lệnh setVolume(40) có cùng idempotency key ở hai lần gửi, nhưng server không lưu key và còn phát một sự kiện tính phí mỗi lần. Lệnh có idempotent không?

**Gợi ý:** Không. Trạng thái âm lượng cuối có thể bằng nhau, nhưng tác dụng phụ tính phí bị lặp. Phải đánh giá toàn bộ hành vi, không chỉ giá trị cuối.

**Tình huống E:** Người dùng bấm tăng âm lượng một lần, thao tác đã hoàn tất nhưng phản hồi bị mất. Client tự gọi lại toàn bộ volumeUp(). Điều gì có thể xảy ra?

**Gợi ý:** Âm lượng có thể tăng lần thứ hai. Một key dùng cho lệnh setVolume bên trong lần gọi đầu không tự bảo vệ toàn bộ thao tác read-modify-write. Cần cơ chế deduplication ở cấp thao tác tăng hoặc chiến lược đồng bộ phù hợp.

Khi đặt retry và timeout trong Bridge, hãy bắt đầu từ **ngữ nghĩa thao tác và ranh giới trách nhiệm**. Abstraction điều phối yêu cầu nghiệp vụ và ngân sách thời gian; implementor che giấu lỗi đặc thù của backend và có thể thực hiện retry I/O theo chính sách thống nhất; transport áp dụng timeout cho từng lần gọi. Retry chỉ an toàn khi lỗi có thể phục hồi, còn thời gian và hành vi lặp được bảo đảm bởi hợp đồng thực tế.
