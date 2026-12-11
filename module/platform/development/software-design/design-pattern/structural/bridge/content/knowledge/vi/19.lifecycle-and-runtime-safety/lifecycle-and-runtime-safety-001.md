# Quản lý vòng đời tài nguyên backend với AutoCloseable khi phù hợp

## Vì sao Bridge cần quản lý vòng đời tài nguyên?

Trong mẫu **Bridge**, abstraction giữ một tham chiếu đến interface `Implementor` và chuyển các thao tác nền tảng qua interface đó. ConcreteImplementor có thể là một đối tượng thuần Java không giữ tài nguyên bên ngoài, nhưng cũng có thể mở socket, giữ phiên đăng nhập, sở hữu stream, handle native hoặc kết nối đến thiết bị.

Khi backend giữ tài nguyên, việc tạo đối tượng mới chỉ là một nửa công việc. Ứng dụng còn phải xác định ai đóng tài nguyên, thời điểm đóng và cách xử lý lỗi khi giải phóng. Nếu đóng quá sớm, một thao tác đang chạy có thể thất bại. Nếu không đóng, ứng dụng có thể rò rỉ socket, file descriptor hoặc phiên kết nối. Nếu abstraction đóng một implementation được chia sẻ, các client khác có thể bị ảnh hưởng.

Java cung cấp interface `AutoCloseable` để biểu diễn đối tượng có vòng đời kết thúc rõ ràng. Cơ chế *try-with-resources* tự gọi `close()` khi rời khỏi khối, kể cả khi thân khối ném exception. Tuy nhiên, không phải mọi `Implementor` đều cần triển khai `AutoCloseable`. Chỉ nên thêm khả năng đóng khi đối tượng thực sự sở hữu tài nguyên hoặc có một thao tác kết thúc vòng đời có ý nghĩa.

Sau bài học, bạn có thể:

- Xác định backend nào cần quản lý vòng đời tài nguyên và backend nào không cần.
- Dùng `AutoCloseable` và try-with-resources đúng chỗ trong một thiết kế Bridge.
- Phân biệt implementation được sở hữu với implementation được mượn.
- Tránh đóng nhầm tài nguyên dùng chung hoặc đóng khi vẫn còn thao tác đang chạy.
- Thiết kế hành vi `close()`, xử lý exception và kiểm thử giải phóng tài nguyên.
- Chọn nơi chịu trách nhiệm đóng tài nguyên: concrete implementor, abstraction hay thành phần quản lý vòng đời bên ngoài.

## Xác định ai sở hữu tài nguyên

Trước khi thêm `AutoCloseable`, hãy trả lời: **đối tượng nào đã tạo hoặc nhận quyền sở hữu tài nguyên, và đối tượng nào chỉ sử dụng nó?**

| Tình huống | Quyền sở hữu thường phù hợp | Trách nhiệm kết thúc |
| --- | --- | --- |
| ConcreteImplementor tự mở socket và giữ socket trong suốt phiên | ConcreteImplementor sở hữu socket | ConcreteImplementor đóng socket trong `close()`. |
| ConcreteImplementor nhận một connection pool dùng chung từ container | Container sở hữu pool; implementor chỉ mượn | Container đóng pool; implementor không đóng pool dùng chung. |
| Abstraction tạo riêng một ManagedImplementor chỉ để phục vụ chính nó | Abstraction sở hữu implementation | Abstraction đóng implementation khi kết thúc hoặc thay thế. |
| Abstraction nhận một implementation do ứng dụng quản lý | Ứng dụng sở hữu; abstraction mượn | Composition root hoặc lifecycle manager đóng sau khi mọi borrower kết thúc. |
| Một phương thức mở file tạm thời, đọc xong rồi trả kết quả | Phương thức sở hữu file handle tạm thời | Dùng try-with-resources ngay trong phương thức. |

Quyền sở hữu phải có một chủ thể rõ ràng. Nếu cả abstraction lẫn dependency injection container đều nghĩ mình phải đóng cùng một connection pool, có thể xảy ra double-close. Nếu cả hai đều cho rằng bên kia sẽ đóng, tài nguyên sẽ bị rò rỉ.

Một quy tắc thực tế:

- **Owned:** thành phần tạo hoặc nhận quyền sở hữu có trách nhiệm giải phóng.
- **Borrowed:** thành phần chỉ sử dụng tài nguyên và không tự giải phóng tài nguyên đó.
- **Shared:** nhiều borrower cùng sử dụng; một owner bên ngoài quản lý vòng đời sau khi các borrower kết thúc.

Không suy ra ownership chỉ từ việc một đối tượng được truyền vào constructor. Constructor injection mô tả cách nhận dependency, không tự quyết định ai phải đóng dependency.

## Không bắt buộc mọi Implementor phải AutoCloseable

Giả sử `Device` mô tả thao tác nguồn và âm lượng. Một thiết bị mô phỏng trong bộ nhớ có thể không giữ tài nguyên cần đóng. Một thiết bị mạng lại giữ kết nối lâu dài.

Có hai cách thiết kế phổ biến:

1. Giữ interface `Device` nhỏ, chỉ mô tả hành vi Bridge. Các implementation có tài nguyên triển khai thêm interface quản lý vòng đời.
2. Cho `Device` kế thừa `AutoCloseable` nếu mọi implementation đều có một thao tác kết thúc hợp lệ và hợp đồng chung thực sự cần client đóng chúng.

Với trường hợp thiết bị mạng và thiết bị trong bộ nhớ có nhu cầu khác nhau, cách thứ nhất tránh ép implementation đơn giản phải có phương thức `close()` rỗng.

Ví dụ:

~~~java
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

// Capability tùy chọn dành cho implementation sở hữu tài nguyên.
interface ManagedDevice extends Device, AutoCloseable {
    @Override
    void close() throws java.io.IOException;
}
~~~

`ManagedDevice` biểu thị một thiết bị vừa đáp ứng hợp đồng Bridge vừa có vòng đời cần kết thúc. `Device` thuần không có nghĩa vụ đóng. Một abstraction có thể làm việc với cả hai loại, nhưng chỉ được đóng khi nó có ownership được xác nhận.

Nếu tất cả backend trong hệ thống đều sở hữu tài nguyên và client phải đóng chúng qua cùng hợp đồng, có thể khai báo `interface Device extends AutoCloseable`. Khi đó, `close()` là một phần của API và mỗi implementation phải thực hiện đúng ngữ nghĩa. Hãy chọn theo vòng đời thực tế, không theo mong muốn làm sơ đồ lớp đồng nhất.

## ConcreteImplementor tự quản lý tài nguyên của nó

Khi concrete implementor tự mở socket hoặc phiên, chính nó nên biết cách đóng tài nguyên. Abstraction không nên biết chi tiết socket, giao thức hoặc thư viện của nhà cung cấp.

Ví dụ dưới đây mô phỏng một TV mạng giữ một kết nối trong suốt vòng đời. `NetworkTelevision` sở hữu `DeviceConnection` và triển khai `ManagedDevice`.

~~~java
import java.io.IOException;
import java.util.Objects;

interface Device {
    void powerOn() throws IOException;
    void powerOff() throws IOException;
    boolean isPoweredOn();
}

interface ManagedDevice extends Device, AutoCloseable {
    @Override
    void close() throws IOException;
}

interface DeviceConnection extends AutoCloseable {
    void send(String command) throws IOException;

    @Override
    void close() throws IOException;
}

final class NetworkTelevision implements ManagedDevice {
    private final DeviceConnection connection;
    private boolean poweredOn;
    private boolean closed;

    NetworkTelevision(DeviceConnection connection) {
        this.connection = Objects.requireNonNull(connection, "connection");
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("device is closed");
        }
    }

    @Override
    public synchronized void powerOn() throws IOException {
        ensureOpen();
        connection.send("POWER_ON");
        poweredOn = true;
    }

    @Override
    public synchronized void powerOff() throws IOException {
        ensureOpen();
        connection.send("POWER_OFF");
        poweredOn = false;
    }

    @Override
    public synchronized boolean isPoweredOn() {
        ensureOpen();
        return poweredOn;
    }

    @Override
    public synchronized void close() throws IOException {
        if (closed) {
            return;
        }

        // Ngăn các thao tác mới trước khi giải phóng tài nguyên.
        closed = true;
        connection.close();
    }
}
~~~

Trong ví dụ, `NetworkTelevision` sở hữu connection vì nó nhận connection dành riêng cho phiên của mình. Khi thiết bị được đóng, connection cũng được đóng. Trạng thái `closed` làm cho các lần gọi `close()` tiếp theo không đóng connection lần nữa; các thao tác khác bị từ chối sau khi thiết bị đóng.

Nếu `connection.close()` ném `IOException`, đối tượng vẫn ở trạng thái đóng và không nhận thao tác mới. Đây là chính sách terminal-close: caller nhận lỗi cleanup, còn đối tượng không thử sử dụng lại một connection có trạng thái không xác định. Nếu hệ thống cần retry việc giải phóng, hãy thiết kế riêng trạng thái `CLOSING`/`CLOSE_FAILED` và quy tắc retry; không tự động gọi lại một thao tác đóng mà chưa biết backend có an toàn khi retry hay không.

Việc dùng `synchronized` trong ví dụ bảo vệ trạng thái đơn giản của lớp. Nó không thay thế thiết kế vòng đời tổng thể: nếu một lời gọi đang chờ I/O lâu, `close()` cũng phải chờ monitor. Với backend có thao tác bất đồng bộ hoặc I/O dài, cần cơ chế hủy, timeout hoặc drain phù hợp với giao thức.

Nếu constructor mở connection bên trong thay vì nhận connection đã tạo, constructor phải tự xử lý trường hợp khởi tạo dở dang. Ví dụ, nếu mở socket thành công nhưng bước xác thực thất bại, constructor cần đóng socket trước khi ném lỗi để tránh rò rỉ tài nguyên. Có thể dùng biến cục bộ và try-with-resources trong quá trình khởi tạo rồi chỉ chuyển quyền sở hữu sau khi mọi bước thành công.

## Dùng try-with-resources ở composition root

Nếu ứng dụng sở hữu concrete implementor, nơi khởi tạo có thể mở và đóng nó bằng try-with-resources. Remote chỉ sử dụng qua interface.

~~~java
public final class RemoteApplication {
    public static void main(String[] args) throws java.io.IOException {
        try (NetworkTelevision television =
                     new NetworkTelevision(createConnection());
             RemoteControl remote = RemoteControl.borrowing(television)) {
            remote.turnOn();
            remote.turnOff();
        }
        // NetworkTelevision.close() đóng connection khi rời khối.
    }

    private static DeviceConnection createConnection() {
        // Thay bằng implementation kết nối thật trong ứng dụng.
        return new DeviceConnection() {
            @Override
            public void send(String command) { }

            @Override
            public void close() { }
        };
    }
}
~~~

Trong ví dụ trên, `NetworkTelevision` sở hữu connection. Try-with-resources đóng thiết bị; thiết bị đóng connection. Không cần đóng connection lần nữa ở caller vì ownership đã được chuyển cho thiết bị.

Nếu caller vẫn cần sử dụng connection sau khi thiết bị kết thúc, thiết bị không nên tự nhận ownership. Hãy truyền một connection borrowed và ghi rõ ai đóng nó. Có thể tách hai constructor hoặc factory method như `owning(connection)` và `borrowing(connection)` để tránh một boolean khó hiểu.

## Khi nào abstraction nên triển khai AutoCloseable?

Có hai trường hợp khác nhau:

- Abstraction **sở hữu** implementor và phải đóng nó khi abstraction kết thúc. Khi đó, abstraction có thể triển khai `AutoCloseable` và delegate việc đóng cho implementor.
- Abstraction chỉ **mượn** implementor. Khi đó, việc abstraction đóng không được kéo theo đóng backend. Có thể abstraction không cần triển khai `AutoCloseable`, hoặc triển khai để kết thúc state riêng nhưng phải để nguyên dependency borrowed.

Nếu một lớp abstraction có thể nhận cả owned và borrowed backend, hợp đồng ownership phải được biểu diễn rõ. Không nên để một phương thức `close()` lúc thì đóng backend, lúc thì không dựa trên một quy ước không được tài liệu hóa.

Ví dụ dưới đây dùng hai factory method rõ nghĩa. `RemoteControl.owning` chỉ nhận `ManagedDevice`; `RemoteControl.borrowing` nhận `Device` bất kỳ nhưng không đóng dependency.

~~~java
import java.io.IOException;
import java.util.Objects;

final class RemoteControl implements AutoCloseable {
    private final Device device;
    private final ManagedDevice ownedResource;
    private boolean closed;

    private RemoteControl(Device device, ManagedDevice ownedResource) {
        this.device = Objects.requireNonNull(device, "device");
        this.ownedResource = ownedResource;
    }

    static RemoteControl owning(ManagedDevice device) {
        Objects.requireNonNull(device, "device");
        return new RemoteControl(device, device);
    }

    static RemoteControl borrowing(Device device) {
        return new RemoteControl(device, null);
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("remote is closed");
        }
    }

    public void turnOn() throws IOException {
        ensureOpen();
        device.powerOn();
    }

    public void turnOff() throws IOException {
        ensureOpen();
        device.powerOff();
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }

        // Đánh dấu trước để không nhận thao tác mới trong lúc cleanup.
        closed = true;

        if (ownedResource != null) {
            ownedResource.close();
        }
    }
}
~~~

Cách dùng:

~~~java
// Remote sở hữu thiết bị: đóng remote sẽ đóng thiết bị.
try (RemoteControl remote =
             RemoteControl.owning(openNetworkTelevision())) {
    remote.turnOn();
}

// Remote chỉ mượn thiết bị: owner bên ngoài đóng thiết bị.
try (NetworkTelevision sharedTelevision = openNetworkTelevision();
     RemoteControl remote = RemoteControl.borrowing(sharedTelevision)) {
    remote.turnOn();
}
// Đóng theo thứ tự ngược: remote kết thúc trước, rồi owner đóng TV.
~~~

Trong ví dụ này, `RemoteControl.close()` cũng dùng chính sách terminal-close: remote đánh dấu đã đóng trước khi delegate cleanup. Nếu `ownedResource.close()` ném `IOException`, lỗi được truyền cho caller và remote không nhận thêm thao tác; không tự động thử đóng lại ở lần gọi `close()` sau. Chính sách retry cleanup, nếu cần, phải được thiết kế riêng theo khả năng retry của backend.

Trong ví dụ thứ hai, thứ tự khai báo tài nguyên trong try-with-resources rất quan trọng: Java đóng theo thứ tự ngược với thứ tự mở. Remote borrowed kết thúc trước khi TV được owner đóng. Nếu nhiều remote cùng mượn một thiết bị, owner phải đợi tất cả borrower kết thúc.

Ví dụ trên cho thấy ownership, nhưng một ứng dụng có nhiều luồng cần thêm đồng bộ hóa để không có thao tác `turnOn()` chạy đồng thời với `close()`. Không nên xem một boolean `closed` đơn giản là đủ cho mọi mô hình đồng thời.

## Try-with-resources và xử lý exception

Try-with-resources bảo đảm gọi `close()` khi rời khỏi khối, dù thân khối hoàn thành bình thường hay ném exception.

~~~java
try (NetworkTelevision television =
             new NetworkTelevision(connection)) {
    television.powerOn();
    performWork();
} // close() luôn được gọi nếu tài nguyên đã được khởi tạo thành công.
~~~

Nếu thân khối ném exception và `close()` cũng ném exception, exception từ thân khối là **primary exception**; lỗi đóng được gắn vào danh sách *suppressed exceptions*. Điều này giữ lại nguyên nhân chính khiến thao tác thất bại, đồng thời không làm mất lỗi cleanup.

Có thể xem các suppressed exception bằng `Throwable.getSuppressed()`. Khi ghi log, cần giữ cả exception chính và các lỗi suppressed để chẩn đoán.

Một số quy tắc:

- Ưu tiên try-with-resources thay cho khối `finally` thủ công khi tài nguyên triển khai `AutoCloseable`.
- Khai báo tài nguyên trong thứ tự phụ thuộc: tài nguyên được mở trước thường được đóng sau.
- `close()` nên giải phóng tài nguyên và có hành vi lặp lại an toàn nếu hợp đồng cho phép.
- Không bắt rồi bỏ qua lỗi đóng; ít nhất phải chuyển lỗi đến nơi có trách nhiệm xử lý hoặc ghi nhận.
- Không để abstraction bắt mọi exception của backend rồi trả kết quả thành công giả.
- Nếu có nhiều tài nguyên phụ thuộc, đóng theo thứ tự ngược với thứ tự tạo để giải phóng đúng quan hệ phụ thuộc.

`AutoCloseable.close()` có thể ném `Exception`, nhưng implementation nên khai báo loại exception hẹp nhất có ý nghĩa, chẳng hạn `IOException`. Nếu interface chung không cần checked exception, có thể định nghĩa hợp đồng `close()` không ném checked exception và ánh xạ lỗi cleanup sang kiểu lỗi runtime ổn định. Quyết định này phải nhất quán với API của module.

## Đóng tài nguyên tạm thời bên trong phương thức

Không phải tài nguyên nào cũng cần kéo dài bằng vòng đời ConcreteImplementor. Nếu một thao tác chỉ mở file, đọc dữ liệu rồi đóng ngay, dùng try-with-resources bên trong phương thức implementation.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class FileConfigurationReader {
    String readFirstLine(Path path) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    }
}
~~~

Ở đây, `FileConfigurationReader` không nhất thiết phải triển khai `AutoCloseable` vì nó không giữ reader sau khi phương thức kết thúc. Reader được tạo và giải phóng trong cùng một phạm vi.

Ngược lại, nếu ConcreteImplementor giữ một socket giữa nhiều lệnh `powerOn`, `powerOff` hoặc `setVolume`, tài nguyên thuộc vòng đời đối tượng và cần một thao tác đóng rõ ràng.

Hãy chọn phạm vi nhỏ nhất đáp ứng yêu cầu: tài nguyên theo thao tác được đóng trong thao tác; tài nguyên theo phiên được đóng khi phiên kết thúc; tài nguyên dùng chung được đóng bởi owner ở cấp cao hơn.

## Thay thế implementation và đóng backend cũ

Bridge cho phép thay implementation, nhưng không được đóng backend cũ khi vẫn còn lời gọi đang sử dụng nó. Nếu abstraction sở hữu backend, quy trình thay thế thường gồm:

1. Tạo và xác thực implementation mới.
2. Ngăn các lời gọi mới đi vào implementation cũ.
3. Chờ các lời gọi đang chạy hoàn tất hoặc hủy chúng theo hợp đồng.
4. Chuyển bridge reference sang implementation mới.
5. Đóng implementation cũ nếu abstraction thực sự sở hữu nó.
6. Báo rõ lỗi cleanup nếu đóng backend cũ thất bại.

Nếu abstraction chỉ mượn implementation, bước đóng không thuộc trách nhiệm của abstraction. Nếu backend được chia sẻ bởi nhiều abstraction, cần một lifecycle manager, lease hoặc reference-counting mechanism được thiết kế rõ; mỗi borrower không thể tự đóng backend dùng chung.

Đừng chỉ gán field sang implementation mới rồi gọi `old.close()` ngay nếu có thể có lời gọi đồng thời. Dùng lock, cơ chế đếm lượt sử dụng hoặc một chiến lược drain để bảo đảm không có thao tác còn tham chiếu backend cũ.

## Kiểm thử vòng đời tài nguyên

Kiểm thử nên xác nhận không chỉ kết quả nghiệp vụ mà còn quyền sở hữu và số lần giải phóng.

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Đóng owned implementor | Tài nguyên được đóng đúng một lần. |
| Đóng abstraction sở hữu implementor | Abstraction delegate đúng một lần đến `close()`. |
| Đóng abstraction mượn implementor | Backend borrowed vẫn sử dụng được. |
| Gọi `close()` lặp lại | Hành vi tuân thủ hợp đồng, thường là không giải phóng hai lần. |
| Thao tác sau khi đóng | Bị từ chối rõ ràng, không dùng tài nguyên đã giải phóng. |
| Thân try block ném lỗi và cleanup cũng lỗi | Exception chính vẫn được giữ; lỗi cleanup xuất hiện trong suppressed list. |
| Constructor thất bại sau khi mở một tài nguyên | Tài nguyên đã mở được đóng trước khi lỗi khởi tạo truyền ra. |
| Thay backend trong lúc có thao tác đang chạy | Backend cũ chỉ đóng sau khi không còn thao tác sử dụng nó. |
| Backend được chia sẻ | Một borrower kết thúc không làm hỏng các borrower còn lại. |

Có thể dùng một test double đếm số lần đóng:

~~~java
final class CountingDevice implements ManagedDevice {
    private int closeCalls;
    private boolean on;
    private boolean closed;

    @Override
    public void powerOn() {
        ensureOpen();
        on = true;
    }

    @Override
    public void powerOff() {
        ensureOpen();
        on = false;
    }

    @Override
    public boolean isPoweredOn() {
        ensureOpen();
        return on;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            closeCalls++;
        }
    }

    int closeCalls() {
        return closeCalls;
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("device is closed");
        }
    }
}
~~~

Test có thể tạo `RemoteControl.owning(device)`, gọi `close()` hai lần và xác nhận `closeCalls()` bằng 1. Một test khác tạo `RemoteControl.borrowing(device)`, đóng remote và xác nhận `closeCalls()` vẫn bằng 0. Sau đó owner gọi `device.close()` và xác nhận tài nguyên được giải phóng.

Đối với race condition, dùng `CountDownLatch` hoặc barrier để giữ một thao tác đang chạy trong khi luồng khác yêu cầu đóng. Xác nhận close chỉ hoàn tất sau khi thao tác được cho phép kết thúc. Tránh dùng `Thread.sleep()` để đoán thứ tự thực thi.

## Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Mọi `Implementor` đều bị ép triển khai `AutoCloseable` dù không có tài nguyên | Interface chứa thao tác rỗng, không có ý nghĩa | Dùng capability riêng như `ManagedDevice` khi cần. |
| Abstraction luôn đóng backend trong `close()` | Backend borrowed hoặc shared bị đóng nhầm | Biểu diễn ownership rõ và chỉ đóng owned resource. |
| Không đóng backend giữ socket hoặc session | Rò rỉ tài nguyên và cạn kết nối | Đặt lifecycle owner và dùng try-with-resources. |
| Gọi `close()` ngay sau khi đổi field trong môi trường đa luồng | Thao tác đang chạy trên backend cũ bị lỗi | Drain hoặc chờ in-flight call hoàn tất. |
| Nuốt exception từ `close()` | Không phát hiện tài nguyên chưa được giải phóng | Báo hoặc ghi nhận cleanup failure, giữ nguyên exception chính. |
| Đóng cả connection pool được inject từ container | Các thành phần khác mất kết nối | Xem pool là borrowed; container là owner. |
| Đóng tài nguyên tạm thời quá muộn | Giữ file hoặc socket lâu hơn cần thiết | Thu hẹp phạm vi và dùng try-with-resources trong phương thức. |
| Constructor mở tài nguyên rồi thất bại nhưng không cleanup | Rò rỉ trong quá trình khởi tạo | Đóng tài nguyên đã mở trước khi ném lỗi. |

## Quy trình thiết kế và triển khai

1. **Kiểm kê tài nguyên.** Ghi rõ socket, stream, file, session, thread, pool hoặc native handle mà concrete implementor sử dụng.
2. **Phân loại vòng đời.** Xác định tài nguyên theo thao tác, theo phiên, theo instance hay dùng chung toàn ứng dụng.
3. **Chỉ định owner.** Mỗi tài nguyên có một thành phần chịu trách nhiệm đóng cuối cùng.
4. **Chọn hợp đồng.** Giữ `Implementor` nhỏ; thêm `AutoCloseable` hoặc capability quản lý vòng đời khi cần.
5. **Viết close an toàn.** Chặn thao tác mới sau khi đóng, giải phóng tài nguyên và quy định hành vi khi gọi lặp.
6. **Kết nối ownership.** Dùng factory hoặc API thể hiện rõ owned/borrowed; không dựa vào quy ước ngầm.
7. **Đóng ở đúng phạm vi.** Dùng try-with-resources tại composition root hoặc ngay trong phương thức tạo tài nguyên tạm thời.
8. **Xử lý đồng thời và thay thế.** Chờ hoặc hủy thao tác đang chạy trước khi đóng backend.
9. **Kiểm thử vòng đời.** Kiểm tra đóng đúng một lần, borrowed không bị đóng, cleanup exception và constructor failure.

## Checklist trước khi hoàn tất

- [ ] Đã xác định tài nguyên nào được concrete implementor sở hữu.
- [ ] Đã phân biệt owned, borrowed và shared.
- [ ] Không ép mọi implementor triển khai `AutoCloseable` nếu hợp đồng không cần.
- [ ] `close()` có ngữ nghĩa và hành vi khi gọi lặp rõ ràng.
- [ ] Try-with-resources được dùng cho tài nguyên có phạm vi kết thúc xác định.
- [ ] Abstraction không đóng nhầm dependency borrowed.
- [ ] Tài nguyên được giải phóng đúng thứ tự và exception cleanup không bị nuốt.
- [ ] Không đóng backend khi còn thao tác đang sử dụng nó.
- [ ] Có kiểm thử cho ownership, cleanup, constructor failure và thay thế backend.

Bridge tách abstraction khỏi cách triển khai; `AutoCloseable` bổ sung quy tắc kết thúc vòng đời cho những implementation thực sự sở hữu tài nguyên. Khi quyền sở hữu và thời điểm đóng được xác định rõ, abstraction có thể sử dụng hoặc thay thế backend mà không rò rỉ tài nguyên, đóng nhầm dependency dùng chung hay làm hỏng thao tác đang chạy.
