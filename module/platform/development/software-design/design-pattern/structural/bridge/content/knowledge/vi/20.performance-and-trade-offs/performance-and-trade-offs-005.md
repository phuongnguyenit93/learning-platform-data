# Cân nhắc dùng chung implementation với chi phí đồng bộ và quản lý vòng đời

## Bài toán: một backend, nhiều abstraction

Trong mẫu **Bridge**, mỗi abstraction giữ một tham chiếu đến interface `Implementor`. Nhờ composition, nhiều abstraction có thể dùng cùng một ConcreteImplementor instance. Ví dụ, một `BasicRemote` và một `AdvancedRemote` cùng điều khiển một TV mạng.

Dùng chung implementation có thể giảm số kết nối, bộ nhớ và chi phí khởi tạo. Nó cũng phản ánh đúng thực tế khi nhiều giao diện điều khiển cùng tác động lên một thiết bị vật lý. Tuy nhiên, chia sẻ instance làm phát sinh các câu hỏi về trạng thái, đồng thời và vòng đời:

- Nhiều luồng có thể gọi cùng một instance cùng lúc không?
- Nếu các lời gọi cùng sửa một trạng thái, ai đảm bảo thứ tự và tính nhất quán?
- Chi phí chờ lock có lớn hơn chi phí tạo các instance riêng không?
- Ai là chủ sở hữu duy nhất được phép đóng backend?
- Nếu backend bị đóng hoặc lỗi, mọi abstraction đang dùng nó sẽ bị ảnh hưởng ra sao?

Không có quy tắc rằng Bridge luôn phải dùng chung một implementation hoặc luôn phải tạo instance riêng. Quyết định phụ thuộc vào ngữ nghĩa của tài nguyên, khả năng an toàn đa luồng và chi phí vận hành.

Sau bài học, bạn có thể:

- Phân biệt dùng chung một instance với dùng chung một lớp implementation.
- Nhận diện implementation bất biến, không trạng thái và implementation có trạng thái.
- Cân nhắc lợi ích giảm khởi tạo với chi phí đồng bộ và contention.
- Chọn chia sẻ, tạo instance riêng hoặc dùng pool theo yêu cầu.
- Thiết kế ownership và vòng đời khi nhiều abstraction cùng mượn backend.
- Đo hiệu năng bằng tải đại diện thay vì dựa vào suy đoán.

## Dùng chung một instance khác với dùng chung một kiểu lớp

Hai remote cùng được tạo từ lớp `AdvancedRemote` không có nghĩa chúng phải dùng cùng một thiết bị. Tương tự, hai thiết bị cùng là `NetworkDevice` không có nghĩa chúng chia sẻ một kết nối.

Cần phân biệt:

| Khái niệm | Ví dụ | Điều được chia sẻ |
| --- | --- | --- |
| Dùng chung kiểu lớp | Hai đối tượng `NetworkDevice` được tạo riêng | Mã và cấu trúc lớp; trạng thái instance tách biệt. |
| Dùng chung một instance | `BasicRemote` và `AdvancedRemote` cùng giữ một tham chiếu `Device` | Trạng thái và tài nguyên của chính đối tượng đó. |
| Dùng chung dependency bên trong | Nhiều backend dùng cùng connection pool | Tài nguyên cấp thấp được chia sẻ; cần hợp đồng thread-safety và ownership. |
| Dùng pool instance | Mỗi thao tác mượn một connection trong pool | Instance được tái sử dụng theo từng lượt mượn; cần checkout, release và reset đúng cách. |

Ví dụ, hai remote điều khiển cùng một TV nên nhìn thấy cùng trạng thái nguồn và âm lượng. Ngược lại, hai TV riêng biệt thường cần hai instance `NetworkDevice` để trạng thái và kết nối không bị trộn lẫn.

Đừng dùng từ “singleton” như một giải pháp mặc định cho mọi trường hợp. Singleton làm phạm vi chia sẻ rộng hơn, khiến test và vòng đời khó cô lập. Hãy truyền rõ instance cần chia sẻ ở composition root.

## Khi implementation không trạng thái có thể được chia sẻ?

Một implementation không trạng thái không giữ dữ liệu thay đổi theo từng client giữa các lời gọi. Nó có thể giữ cấu hình bất biến và dependency an toàn khi dùng đồng thời.

Ví dụ, renderer chỉ chuyển dữ liệu hình thành chuỗi theo cấu hình bất biến:

~~~java
interface Renderer {
    String render(String content);
}

final class PrefixRenderer implements Renderer {
    private final String prefix;

    PrefixRenderer(String prefix) {
        this.prefix = java.util.Objects.requireNonNull(prefix);
    }

    @Override
    public String render(String content) {
        return prefix + content;
    }
}
~~~

`PrefixRenderer` không lưu nội dung của lần render trước. Mỗi lời gọi dùng tham số riêng và tạo kết quả riêng. Một instance có thể được chia sẻ cho nhiều abstraction nếu các dependency mà nó sử dụng cũng an toàn khi gọi đồng thời.

Tuy vậy, “không có mutable field” chưa đủ để kết luận thread-safe. Implementation có thể gọi một thư viện không an toàn đa luồng, dùng buffer tĩnh hoặc ghi vào tài nguyên dùng chung. Phải xem toàn bộ call path và hợp đồng của dependency.

Các dấu hiệu thuận lợi cho chia sẻ:

- Cấu hình được giữ trong field `final` và không thay đổi sau khởi tạo.
- Dữ liệu từng request được truyền qua tham số hoặc biến cục bộ.
- Không lưu “request gần nhất”, trạng thái người dùng hoặc kết quả tạm vào field dùng chung.
- Dependency bên trong có cam kết thread-safe hoặc được bảo vệ phù hợp.
- Vòng đời của đối tượng dài hơn tất cả các abstraction đang sử dụng nó.

Một implementation như vậy thường không cần lock ở mỗi lời gọi. Việc tạo một instance dùng chung có thể giảm allocation và chi phí khởi tạo, nhưng lợi ích thực tế cần được đo.

## Implementation có trạng thái: chia sẻ có chủ đích

Một ConcreteImplementor có trạng thái có thể lưu trạng thái nguồn, âm lượng, mã phiên, bộ đệm hoặc tiến trình giao thức. Khi nhiều abstraction dùng chung instance, chúng cùng quan sát và thay đổi trạng thái đó.

Điều này có thể là mục tiêu đúng. Nếu hai remote điều khiển cùng một thiết bị vật lý, chúng phải nhìn thấy cùng trạng thái thiết bị. Tạo một backend độc lập cho mỗi remote có thể khiến mô hình trong bộ nhớ sai lệch so với thiết bị thật.

Nhưng chia sẻ state đòi hỏi quy tắc phối hợp:

- Các thao tác đọc và ghi phải quan sát trạng thái nhất quán.
- Một thao tác nhiều bước cần tính nguyên tử nếu các bước không được phép xen kẽ.
- Không được lưu state riêng của từng remote vào một field dùng chung của backend nếu state đó thực sự thuộc từng remote.
- Không được lưu state cần chia sẻ ở mỗi remote rồi giả định chúng luôn đồng bộ.

Ví dụ, hai `AdvancedRemote` cùng giữ `previousVolume` riêng có thể xung đột khi một remote mute, remote còn lại thay đổi âm lượng, rồi remote đầu unmute. Nếu mute là trạng thái chung của thiết bị, cần quản lý nó ở một nơi chung hoặc định nghĩa chính sách điều khiển để giải quyết xung đột.

## Java: hai remote cùng điều khiển một backend có trạng thái

Ví dụ sau cho thấy một `NetworkDevice` được chia sẻ giữa `BasicRemote` và `AdvancedRemote`. Backend dùng `ReentrantLock` để bảo vệ trạng thái và đảm bảo mỗi lệnh nền tảng là nguyên tử. Một owner duy nhất đóng thiết bị khi cả hai remote không còn sử dụng.

~~~java
import java.io.IOException;
import java.util.Objects;
import java.util.concurrent.locks.ReentrantLock;

public class BridgeSharedImplementorExample {
    interface Device {
        boolean togglePower() throws IOException;
        void increaseVolume(int step) throws IOException;
        int volume() throws IOException;
        int maxVolume();
    }

    interface DeviceConnection {
        void send(String command) throws IOException;
        void close() throws IOException;
    }

    // ConcreteImplementor có state và sở hữu connection.
    static final class NetworkDevice implements Device, AutoCloseable {
        private final DeviceConnection connection;
        private final int maxVolume;
        private final ReentrantLock lock = new ReentrantLock();

        private boolean poweredOn;
        private int currentVolume = 15;
        private boolean closed;

        NetworkDevice(DeviceConnection connection, int maxVolume) {
            this.connection = Objects.requireNonNull(connection);
            if (maxVolume <= 0) {
                throw new IllegalArgumentException("maxVolume must be positive");
            }
            this.maxVolume = maxVolume;
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("device is closed");
            }
        }

        @Override
        public boolean togglePower() throws IOException {
            lock.lock();
            try {
                ensureOpen();
                boolean nextState = !poweredOn;
                connection.send(nextState ? "POWER_ON" : "POWER_OFF");
                poweredOn = nextState;
                return poweredOn;
            } finally {
                lock.unlock();
            }
        }

        @Override
        public void increaseVolume(int step) throws IOException {
            if (step <= 0) {
                throw new IllegalArgumentException("step must be positive");
            }

            lock.lock();
            try {
                ensureOpen();
                long requested = (long) currentVolume + step;
                int nextVolume = (int) Math.min(maxVolume, requested);

                connection.send("VOLUME " + nextVolume);
                currentVolume = nextVolume;
            } finally {
                lock.unlock();
            }
        }

        @Override
        public int volume() throws IOException {
            lock.lock();
            try {
                ensureOpen();
                return currentVolume;
            } finally {
                lock.unlock();
            }
        }

        @Override
        public int maxVolume() {
            return maxVolume;
        }

        @Override
        public void close() throws IOException {
            lock.lock();
            try {
                if (closed) {
                    return;
                }

                // Chính sách terminal-close: không nhận thao tác mới sau đây.
                closed = true;
                connection.close();
            } finally {
                lock.unlock();
            }
        }
    }

    // Bridge Abstraction.
    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device);
        }

        protected final Device device() {
            return device;
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }

        boolean togglePower() throws IOException {
            return device().togglePower();
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        void volumeUp() throws IOException {
            device().increaseVolume(5);
        }
    }

    public static void main(String[] args) throws IOException {
        DeviceConnection connection = openConnection();

        // NetworkDevice nhận ownership của connection.
        try (NetworkDevice sharedDevice =
                     new NetworkDevice(connection, 100)) {
            // Hai abstraction mượn cùng một implementor instance.
            BasicRemote basicRemote = new BasicRemote(sharedDevice);
            AdvancedRemote advancedRemote = new AdvancedRemote(sharedDevice);

            basicRemote.togglePower();
            advancedRemote.volumeUp();
            basicRemote.togglePower();

            System.out.println("Volume: " + sharedDevice.volume());
        }
        // Owner đóng NetworkDevice; nó đóng connection đúng một lần.
    }

    private static DeviceConnection openConnection() {
        return new DeviceConnection() {
            @Override
            public void send(String command) {
                System.out.println("Send: " + command);
            }

            @Override
            public void close() {
                System.out.println("Connection closed");
            }
        };
    }
}
~~~

### Điều gì được bảo vệ bởi lock?

`togglePower()` thực hiện đọc trạng thái, quyết định lệnh và cập nhật trạng thái trong cùng một vùng khóa. Nếu remote thứ nhất và remote thứ hai cùng gọi, hai lần chuyển trạng thái được thực hiện tuần tự; không có tình huống cả hai cùng đọc trạng thái cũ rồi cùng gửi một lệnh bật.

`increaseVolume(step)` cũng tính và cập nhật âm lượng trong cùng vùng khóa. Nếu chỉ viết ở abstraction thành `device.volume()` rồi `device.setVolume(current + step)`, hai remote có thể đọc cùng một giá trị và ghi đè kết quả của nhau. Đưa thao tác nguyên tử vào hợp đồng implementor giúp backend kiểm soát state đúng chỗ.

Lock cũng được dùng trong `close()`. Vì vậy, `close()` chờ thao tác đang giữ lock kết thúc, rồi đánh dấu thiết bị đã đóng và giải phóng connection. Các lệnh mới sau đó bị từ chối.

Đây là một lựa chọn đơn giản để minh họa tính nhất quán. Nếu `connection.send()` có độ trễ lớn, giữ lock trong suốt I/O sẽ khiến các lệnh khác phải chờ. Với backend thực tế, có thể cần một hàng đợi lệnh tuần tự, actor hoặc executor riêng để giữ thứ tự mà không khóa luồng gọi trong thời gian I/O.

## Chi phí đồng bộ và contention

Đồng bộ hóa có chi phí, nhưng không nên đánh đồng mọi lock với hiệu năng kém. Một lock không tranh chấp thường có chi phí nhỏ so với I/O mạng hoặc thao tác thiết bị. Chi phí đáng kể xuất hiện khi nhiều luồng thường xuyên cùng chờ một vùng khóa.

Các yếu tố cần xem xét:

| Yếu tố | Hệ quả có thể xảy ra |
| --- | --- |
| Lock không tranh chấp | Có thêm chi phí vào/ra vùng khóa, thường nhỏ trong thao tác I/O. |
| Nhiều luồng cùng tranh chấp | Luồng phải chờ, làm tăng latency và giảm throughput. |
| Vùng khóa dài | Nhiều thao tác không liên quan bị tuần tự hóa. |
| I/O bên trong lock | Một lời gọi chậm giữ lock và chặn các caller khác. |
| Lock lồng nhau | Có nguy cơ deadlock nếu thứ tự lấy lock không nhất quán. |
| Lock quá rộng | An toàn dễ hiểu hơn nhưng giảm mức song song. |
| Lock quá hẹp | Có thể bảo vệ từng field nhưng để lọt race condition giữa nhiều bước. |

Chọn phạm vi khóa theo **bất biến cần bảo vệ**, không chỉ theo từng field. Nếu thao tác cần đọc, quyết định và ghi như một đơn vị, khóa phải bao trùm toàn bộ đơn vị đó hoặc backend phải cung cấp một primitive nguyên tử tương đương.

### Các lựa chọn thay thế

- **Immutable/stateless implementation:** không cần khóa state nội bộ nếu mọi dependency cũng an toàn đa luồng.
- **Instance riêng theo client hoặc session:** giảm tranh chấp và cô lập state, đổi lại tăng số object và tài nguyên.
- **Lock theo tài nguyên:** nếu backend quản lý nhiều thiết bị độc lập, mỗi thiết bị có thể có lock riêng để các thiết bị khác nhau hoạt động song song.
- **Concurrent data structure hoặc atomic operation:** phù hợp với state đơn giản và thao tác có thể biểu diễn bằng primitive nguyên tử.
- **Single-thread executor hoặc actor:** tuần tự hóa lệnh của một thiết bị trong một hàng đợi, phù hợp khi thứ tự thao tác quan trọng.
- **Connection pool:** cho phép nhiều thao tác mượn các kết nối độc lập trong giới hạn, nhưng cần quản lý checkout, timeout, release và reset state.

Không chọn cơ chế chỉ dựa vào tên gọi. Một pool không làm cho một thiết bị vật lý có thể nhận hai lệnh xung đột cùng lúc; pool chỉ có ích khi backend thực sự có nhiều tài nguyên độc lập có thể hoạt động song song.

## Chia sẻ, tạo riêng hay dùng pool?

| Chiến lược | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| Một instance dùng chung | State hoặc tài nguyên đại diện cho cùng một thiết bị; instance thread-safe hoặc tự điều phối | Ít tài nguyên và state thống nhất, nhưng có thể contention và một điểm lỗi chung. |
| Instance riêng theo client | State cần cô lập, backend rẻ để tạo hoặc client có phiên riêng | Ít chia sẻ state và ít tranh chấp, nhưng tốn bộ nhớ/kết nối và có thể không phản ánh một thiết bị vật lý duy nhất. |
| Pool instance | Khởi tạo đắt, có nhiều tài nguyên độc lập và có thể cho mượn từng cái | Tăng thông lượng trong giới hạn pool, nhưng thêm logic quản lý, timeout, reset và đóng tài nguyên. |
| Một instance stateless dùng chung | Cấu hình bất biến, dependency an toàn đồng thời | Thường đơn giản và tiết kiệm allocation; vẫn phải kiểm tra dependency. |

Hãy hỏi trước khi chọn:

1. Các abstraction đang điều khiển **cùng một thực thể** hay những thực thể độc lập?
2. State cần được chia sẻ để phản ánh đúng nghiệp vụ hay cần được cô lập theo client?
3. Tạo instance mới có thực sự đắt không? Chi phí nằm ở object Java, socket, xác thực hay kết nối phần cứng?
4. Backend có thể xử lý song song nhiều lệnh không, hay giao thức yêu cầu tuần tự?
5. Ai là owner và khi nào tài nguyên được đóng?

Nếu nhiều remote điều khiển cùng một TV, một backend stateful dùng chung thường phản ánh đúng mô hình. Nếu mỗi remote đại diện cho một TV riêng, mỗi TV cần một backend riêng. Nếu backend là renderer không trạng thái, một instance dùng chung thường hợp lý khi các dependency thread-safe.

## Quản lý vòng đời khi nhiều abstraction cùng mượn backend

Khi nhiều remote giữ cùng một implementor, mỗi remote không được tự đóng nó. Nếu remote đầu tiên kết thúc và gọi `device.close()`, remote thứ hai sẽ gặp lỗi khi tiếp tục điều khiển.

Một quy tắc dễ kiểm tra:

- Composition root hoặc lifecycle manager tạo backend và giữ ownership.
- Các abstraction nhận backend như dependency borrowed.
- Owner chỉ đóng backend sau khi tất cả abstraction và thao tác đang chạy đã kết thúc.
- Việc thay backend cần chặn caller mới, chờ in-flight calls, đổi tham chiếu rồi mới đóng instance cũ nếu owner chịu trách nhiệm.

Nếu cần cho borrower tự đăng ký và hủy đăng ký, có thể dùng lease hoặc reference-counting manager. Cần bảo đảm mỗi lease chỉ được release một lần và tài nguyên chỉ đóng khi không còn lease. Không tự viết bộ đếm đơn giản nếu ứng dụng đã có container hoặc pool quản lý vòng đời.

### Ví dụ thứ tự kết thúc

~~~mermaid
sequenceDiagram
    participant O as Composition root / Owner
    participant D as Shared Device
    participant R1 as BasicRemote
    participant R2 as AdvancedRemote

    O->>D: create and own
    O->>R1: inject borrowed reference
    O->>R2: inject borrowed reference
    R1->>D: togglePower()
    R2->>D: increaseVolume()
    R1-->>O: no longer used
    R2-->>O: no longer used
    O->>D: close()
    D-->>O: resources released
~~~

Thứ tự quan trọng là backend sống lâu hơn mọi borrower. Nếu abstraction có thể được giữ lại sau khi owner đóng backend, cần cơ chế lifecycle hoặc trạng thái đóng để các lời gọi sau thất bại rõ ràng.

## Đừng chia sẻ state nghiệp vụ của remote một cách vô tình

Backend dùng chung không có nghĩa mọi state đều phải chuyển xuống backend. Cần phân loại state theo ý nghĩa:

| State | Vị trí thường phù hợp |
| --- | --- |
| Nguồn đang bật/tắt của thiết bị vật lý | ConcreteImplementor dùng chung cho thiết bị đó. |
| Âm lượng hiện tại của thiết bị | ConcreteImplementor dùng chung cho thiết bị đó. |
| Socket hoặc session của backend | ConcreteImplementor sở hữu hoặc lifecycle manager. |
| Cách remote hiển thị menu hoặc lựa chọn người dùng | Abstraction hoặc đối tượng giao diện tương ứng. |
| Mức âm lượng cần khôi phục khi mute | Cần quyết định theo chính sách: nếu mute là trạng thái chung của thiết bị, quản lý chung; nếu là thao tác riêng theo phiên, lưu ở abstraction/session tương ứng. |
| Bộ đếm request hoặc correlation ID | Theo request hoặc session, không phải field dùng chung nếu không có lý do. |

Ví dụ, hai remote cùng dùng một thiết bị nhưng mỗi remote lưu `previousVolume` riêng có thể không nhất quán. Một remote mute tại mức 30, remote kia thay đổi âm lượng, rồi remote đầu khôi phục 30. Kết quả có thể ghi đè thay đổi mới hơn.

Có ba hướng xử lý tùy nghiệp vụ:

- Chỉ một abstraction quản lý mute cho mỗi thiết bị.
- Chuyển trạng thái mute và mức âm lượng khôi phục vào một state object dùng chung.
- Định nghĩa chính sách xung đột rõ ràng, chẳng hạn thay đổi âm lượng khi mute cập nhật mức sẽ khôi phục.

Đừng chọn một hướng chỉ để tránh lock. Trước tiên phải xác định state đó thuộc về thiết bị, remote hay phiên người dùng.

## Đo hiệu năng thay vì đoán

Một Bridge bổ sung một lời gọi qua interface và một tham chiếu đối tượng. Trên JVM hiện đại, JIT có thể tối ưu lời gọi ảo khi kiểu đích đủ ổn định. Trong nhiều ứng dụng, chi phí này nhỏ hơn nhiều so với I/O, serialization hoặc xử lý thiết bị.

Tuy nhiên, không nên kết luận Bridge luôn miễn phí. Với đường chạy cực nóng, dữ liệu lớn hoặc số lượng đối tượng rất cao, chi phí dispatch và allocation đáng đo. Cũng không nên bỏ Bridge chỉ vì một microbenchmark đo được chênh lệch nhỏ mà không phản ánh tải thực tế.

Khi đo, cần so sánh các phương án trong cùng điều kiện:

- Cùng công việc nghiệp vụ và cùng số lượng request.
- Một instance chia sẻ có lock so với instance riêng, nếu cả hai đều đúng ngữ nghĩa.
- Số luồng và mức tranh chấp gần với môi trường chạy thật.
- Latency trung vị và các percentile cao như p95/p99, không chỉ throughput trung bình.
- Allocation, số kết nối, thời gian chờ lock và tỷ lệ lỗi.
- Chi phí khởi tạo riêng biệt với chi phí xử lý mỗi lời gọi.

Có thể dùng JMH cho benchmark JVM và profiler/Java Flight Recorder để quan sát allocation, CPU, lock contention và thời gian I/O. Tránh viết vòng lặp `System.nanoTime()` tự chế rồi kết luận từ một lần chạy: JIT warmup, dead-code elimination, GC và tải máy có thể làm kết quả sai lệch.

Một cách đọc kết quả:

| Quan sát | Hướng điều tra |
| --- | --- |
| CPU thấp nhưng p99 cao | Lock contention, hàng đợi hoặc I/O chậm. |
| Allocation cao khi tạo instance riêng | Chi phí object, buffer, pool hoặc handshake kết nối. |
| Throughput giảm khi tăng số luồng | Vùng khóa tuần tự hóa hoặc backend không hỗ trợ song song. |
| Lock chờ lâu | Thu hẹp vùng khóa, chuyển I/O ra khỏi lock nếu vẫn giữ được tính đúng, hoặc dùng queue/actor. |
| CPU cao trong dispatch nhưng không có I/O | Benchmark đường nóng và xem profile/JIT trước khi đổi cấu trúc. |
| Lỗi tăng khi chia sẻ | Race condition, state không cô lập hoặc vòng đời đóng sai. |

Hiệu năng cần được đánh giá cùng tính đúng đắn. Một thiết kế có throughput cao nhưng đôi khi gửi lệnh sai thứ tự hoặc đóng connection khi đang sử dụng không phải là một tối ưu chấp nhận được.

## Kiểm thử chia sẻ và đồng thời

Kiểm thử nên bao gồm cả ngữ nghĩa chia sẻ lẫn an toàn đa luồng:

1. Hai remote cùng tham chiếu một device phải quan sát cùng trạng thái nguồn và âm lượng.
2. Gọi `togglePower()` đồng thời không được làm mất một lần chuyển trạng thái nếu hợp đồng định nghĩa mỗi lời gọi là một thao tác nguyên tử.
3. Các lần tăng âm lượng đồng thời không được ghi đè lẫn nhau.
4. Đóng backend chỉ xảy ra sau khi owner xác nhận các borrower đã kết thúc.
5. Một borrower kết thúc không được đóng backend dùng chung.
6. Lời gọi sau khi backend đã đóng phải thất bại rõ ràng.
7. Backend stateless dùng chung phải vượt qua kiểm thử đồng thời trên các dependency thực tế hoặc fake tương ứng.

Dùng `CountDownLatch`, barrier hoặc công cụ kiểm thử concurrency để điều phối luồng. Tránh dựa vào `Thread.sleep()` để tạo race condition một cách ngẫu nhiên. Nếu hợp đồng yêu cầu thứ tự cụ thể, test nên đồng bộ tại các điểm kiểm soát để tái hiện tình huống.

Đối với ứng dụng có tải cao, kiểm thử tải và benchmark bổ sung cho unit test. Unit test chứng minh một số quy tắc; chúng không chứng minh hiệu năng hoặc khả năng chịu tải của hệ thống.

## Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chia sẻ singleton mutable mà không bảo vệ state | Race condition và dữ liệu không nhất quán | Dùng lock, atomic operation, actor hoặc instance riêng. |
| Tạo một backend riêng cho mỗi remote dù cùng điều khiển một thiết bị | State bị phân tán và lệnh có thể mâu thuẫn | Chia sẻ một owner/backend đại diện cho thiết bị vật lý. |
| Khóa từng getter/setter nhưng để thao tác nhiều bước ở abstraction | Hai luồng có thể xen kẽ giữa đọc và ghi | Cung cấp primitive nguyên tử trong implementor hoặc khóa toàn bộ thao tác. |
| Giữ lock trong I/O dài mà không đánh giá | Caller khác phải chờ, p99 tăng | Đo contention; cân nhắc command queue hoặc actor. |
| Remote tự đóng backend dùng chung | Các remote còn lại dùng tài nguyên đã đóng | Chỉ owner hoặc lifecycle manager được đóng. |
| Dùng pool cho một tài nguyên không thể song song | Tăng phức tạp mà không tăng thông lượng | Chọn tuần tự hóa lệnh hoặc một instance chia sẻ. |
| Chia sẻ state mute hoặc request giữa các remote không rõ chính sách | Một remote ghi đè state của remote khác | Xác định state thuộc thiết bị, abstraction hay session. |
| Tối ưu dispatch trước khi đo | Tăng độ phức tạp mà không cải thiện đáng kể | Profile và benchmark tải đại diện trước khi thay đổi. |

## Quy trình ra quyết định

1. **Xác định thực thể nghiệp vụ.** Các abstraction có điều khiển cùng một thiết bị hay các thiết bị độc lập?
2. **Phân loại state.** State nào bất biến, state nào thuộc thiết bị, state nào thuộc remote hoặc session?
3. **Kiểm tra thread-safety.** Implementation và mọi dependency bên trong có hỗ trợ lời gọi đồng thời không?
4. **Xác định primitive nguyên tử.** Các thao tác nhiều bước nào cần được thực hiện như một đơn vị?
5. **Chọn ownership.** Một owner duy nhất tạo và đóng backend; abstraction khác chỉ mượn nếu phù hợp.
6. **Chọn chiến lược.** Dùng chung, tạo riêng hoặc pool theo chi phí và ngữ nghĩa thực tế.
7. **Đo tải.** So sánh throughput, latency, contention, allocation và tài nguyên mở.
8. **Kiểm thử vòng đời.** Xác nhận không đóng sớm, không rò rỉ và không sử dụng sau close.

## Checklist trước khi chia sẻ implementation

- [ ] Đã phân biệt dùng chung instance với dùng chung kiểu lớp.
- [ ] Đã xác định state nào cần chia sẻ và state nào cần cô lập.
- [ ] Implementation không trạng thái chỉ được chia sẻ khi dependency bên trong an toàn đa luồng.
- [ ] State mutable có cơ chế đồng bộ phù hợp với bất biến cần bảo vệ.
- [ ] Thao tác nhiều bước cần tính nguyên tử được đóng gói trong implementor hoặc cơ chế phối hợp tương đương.
- [ ] Có một owner rõ ràng chịu trách nhiệm đóng backend.
- [ ] Các abstraction mượn backend không tự giải phóng tài nguyên dùng chung.
- [ ] Đã cân nhắc instance riêng hoặc pool khi chia sẻ tạo contention.
- [ ] Hiệu năng được đo với tải đại diện và các percentile latency.
- [ ] Có kiểm thử đồng thời, ownership và hành vi sau khi đóng.

Chia sẻ ConcreteImplementor có thể tiết kiệm tài nguyên và giữ trạng thái của một thiết bị nhất quán giữa nhiều abstraction. Đổi lại, nó tạo ra chi phí phối hợp, contention và trách nhiệm vòng đời chung. Khi state, thread-safety và ownership được xác định rõ, ta có thể chọn đúng giữa một instance dùng chung, các instance riêng hoặc pool, rồi xác nhận quyết định bằng kiểm thử và số liệu hiệu năng.
