# Phân biệt bộ khung Bridge với việc ghép hai interface không có hai chiều biến thể

Mẫu **Bridge** có một cấu trúc nhận diện được: một hệ phân cấp abstraction giữ tham chiếu đến một interface implementation, còn các implementation cụ thể tạo thành một hệ phân cấp riêng. Hai phía có thể phát triển độc lập và được kết hợp bằng composition. Vì vậy, một lớp chỉ có hai trường interface chưa đủ để kết luận thiết kế đang dùng Bridge.

Điểm cốt lõi nằm ở **vai trò của các thành phần và quan hệ giữa chúng**. Phía abstraction biểu diễn các khái niệm cấp cao mà client sử dụng. Phía implementation cung cấp những thao tác nền tảng mà abstraction cần ủy quyền. Cả hai phía đều có những biến thể có ý nghĩa, và client có thể kết hợp một biến thể ở phía này với một biến thể ở phía kia.

## 1. Các thành phần trong bộ khung Bridge

Bridge thường có năm vai trò:

| Thành phần | Trách nhiệm | Câu hỏi cần trả lời |
|---|---|---|
| **Abstraction** | Cung cấp API cấp cao cho client và giữ tham chiếu đến `Implementor`. | Client muốn thực hiện khái niệm hoặc nghiệp vụ nào? |
| **Refined Abstraction** | Mở rộng abstraction bằng các hành vi hoặc quy tắc cấp cao hơn. | Có những biến thể nào của khái niệm cấp cao? |
| **Implementor** | Định nghĩa hợp đồng cho các thao tác nền tảng mà abstraction sử dụng. | Abstraction cần những khả năng kỹ thuật nào? |
| **Concrete Implementor** | Hiện thực hợp đồng theo một nền tảng, thiết bị hoặc cơ chế cụ thể. | Có những cách thực hiện nào cho cùng hợp đồng đó? |
| **Client** | Làm việc thông qua API abstraction và cung cấp một implementor thích hợp khi lắp ghép đối tượng. | Cặp biến thể nào cần được sử dụng trong tình huống này? |

Sơ đồ lớp tổng quát:

```mermaid
classDiagram
    class Client
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +operation()
    }
    class Implementor {
        <<interface>>
        +primitiveOperation()
    }
    class ConcreteImplementorA {
        +primitiveOperation()
    }
    class ConcreteImplementorB {
        +primitiveOperation()
    }
    Abstraction <|-- RefinedAbstraction
    Implementor <|.. ConcreteImplementorA
    Implementor <|.. ConcreteImplementorB
    Abstraction --> Implementor : ủy quyền
    Client ..> Abstraction : sử dụng
```

`Abstraction` không cần biết lớp cụ thể nào đang thực hiện thao tác. Nó chỉ gọi các phương thức của `Implementor`. Các lớp `ConcreteImplementor` đáp ứng cùng hợp đồng nhưng có thể khác nhau về nền tảng hoặc cách xử lý. `RefinedAbstraction` kế thừa API cấp cao và có thể bổ sung hành vi mà không phải kế thừa từ một lớp implementation cụ thể.

Hai hệ phân cấp không cần có số lớp bằng nhau, tên tương ứng hay cấu trúc giống nhau. Điều quan trọng là mỗi hệ phân cấp có lý do thay đổi riêng và có thể kết hợp qua hợp đồng implementation ổn định.

## 2. Ví dụ cấu trúc: điều khiển từ xa và thiết bị

Một điều khiển từ xa có thể cung cấp các chức năng cấp cao như bật, tắt, đổi kênh và điều chỉnh âm lượng. Các thiết bị như TV và radio đều có thể đáp ứng những thao tác nền tảng đó, nhưng cách thực hiện cụ thể của chúng khác nhau.

Ta có hai phía:

- **Abstraction:** `RemoteControl`, `BasicRemoteControl`, `AdvancedRemoteControl`.
- **Implementation:** `Device`, `Television`, `Radio`.

Một điều khiển cơ bản hoặc nâng cao có thể làm việc với TV hoặc radio. Khi thêm một loại điều khiển, không cần tạo lớp riêng cho từng thiết bị. Khi thêm một thiết bị, không cần sửa từng loại điều khiển.

```mermaid
flowchart TB
    subgraph A[Chiều abstraction]
        RC[RemoteControl]
        RC --> B[BasicRemoteControl]
        B --> AR[AdvancedRemoteControl]
    end
    subgraph I[Chiều implementation]
        D[Device]
        D --> TV[Television]
        D --> RA[Radio]
    end
    B -. giữ tham chiếu .-> D
    AR -. dùng cùng hợp đồng .-> D
```

Ví dụ Java sau thể hiện đầy đủ các vai trò trong một file. `Device` là hợp đồng implementation; `RemoteControl` giữ một `Device`; hai lớp điều khiển mở rộng abstraction; TV và radio là các implementation cụ thể.

```java
import java.util.Objects;

interface Device {
    void turnOn();
    void turnOff();
    void setChannel(int channel);
    void setVolume(int volume);
    int getVolume();
}

class Television implements Device {
    private int volume = 10;

    @Override
    public void turnOn() {
        System.out.println("TV: bật nguồn");
    }

    @Override
    public void turnOff() {
        System.out.println("TV: tắt nguồn");
    }

    @Override
    public void setChannel(int channel) {
        System.out.println("TV: chuyển đến kênh " + channel);
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: âm lượng " + this.volume);
    }

    @Override
    public int getVolume() {
        return volume;
    }
}

class Radio implements Device {
    private int volume = 5;

    @Override
    public void turnOn() {
        System.out.println("Radio: bật nguồn");
    }

    @Override
    public void turnOff() {
        System.out.println("Radio: tắt nguồn");
    }

    @Override
    public void setChannel(int channel) {
        System.out.println("Radio: dò tần số " + channel);
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(30, volume));
        System.out.println("Radio: âm lượng " + this.volume);
    }

    @Override
    public int getVolume() {
        return volume;
    }
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void turnOn() {
        device.turnOn();
    }

    public void turnOff() {
        device.turnOff();
    }

    public void setChannel(int channel) {
        device.setChannel(channel);
    }

    public void setVolume(int volume) {
        device.setVolume(volume);
    }

    protected Device device() {
        return device;
    }
}

class BasicRemoteControl extends RemoteControl {
    BasicRemoteControl(Device device) {
        super(device);
    }

    public void volumeUp() {
        setVolume(device().getVolume() + 1);
    }
}

class AdvancedRemoteControl extends BasicRemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}

public class BridgeStructureDemo {
    public static void main(String[] args) {
        BasicRemoteControl tvRemote =
            new BasicRemoteControl(new Television());
        tvRemote.turnOn();
        tvRemote.setChannel(7);
        tvRemote.volumeUp();

        AdvancedRemoteControl radioRemote =
            new AdvancedRemoteControl(new Radio());
        radioRemote.turnOn();
        radioRemote.setChannel(101);
        radioRemote.mute();

        // Cùng một loại điều khiển có thể dùng với thiết bị khác.
        BasicRemoteControl radioWithBasicRemote =
            new BasicRemoteControl(new Radio());
        radioWithBasicRemote.turnOn();
    }
}
```

Khi gọi `tvRemote.setChannel(7)`, client chỉ biết API của `RemoteControl`. Lệnh được ủy quyền qua `Device` đến `Television`. Với `radioRemote`, cùng lời gọi được chuyển đến `Radio`. Điều khiển không cần chứa nhánh `if` để kiểm tra loại thiết bị.

Ma trận kết hợp cho ví dụ này:

| Abstraction | `Television` | `Radio` |
|---|---|---|
| `BasicRemoteControl` | Điều khiển TV cơ bản | Điều khiển radio cơ bản |
| `AdvancedRemoteControl` | Điều khiển TV nâng cao | Điều khiển radio nâng cao |

Ma trận cho thấy hai phía có thể được kết hợp theo nhu cầu. Nếu thêm `Projector` triển khai `Device`, các loại điều khiển hiện có có thể sử dụng nó. Nếu thêm `VoiceRemoteControl`, lớp mới có thể nhận bất kỳ `Device` nào đáp ứng hợp đồng.

## 3. Vì sao hai interface được ghép chưa chắc là Bridge?

Composition là kỹ thuật nền tảng của Bridge, nhưng nó cũng xuất hiện trong nhiều thiết kế khác. Một lớp có thể giữ nhiều collaborator vì mỗi collaborator cung cấp một dịch vụ riêng. Điều đó chưa tạo ra bộ khung abstraction/implementor của Bridge.

Ví dụ:

```java
interface PaymentGateway {
    void charge(String accountId, long amount);
}

interface AuditLogger {
    void record(String event);
}

class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final AuditLogger auditLogger;

    CheckoutService(PaymentGateway paymentGateway, AuditLogger auditLogger) {
        this.paymentGateway = paymentGateway;
        this.auditLogger = auditLogger;
    }

    void checkout(String accountId, long amount) {
        paymentGateway.charge(accountId, amount);
        auditLogger.record("Đã xử lý thanh toán cho " + accountId);
    }
}
```

`CheckoutService` có hai dependency interface và có thể nhận nhiều implementation của từng dependency. Đây là composition và dependency injection thông thường. `PaymentGateway` thực hiện thanh toán; `AuditLogger` ghi sự kiện. Hai interface đại diện cho hai trách nhiệm khác nhau, không phải hợp đồng implementation mà một hierarchy abstraction duy nhất ủy quyền để thực hiện cùng một khái niệm cấp cao.

Trong ví dụ này, không có một họ `CheckoutService` với các abstraction tinh chỉnh như `SubscriptionCheckout` và `OneTimeCheckout` cùng dựa trên một hợp đồng implementor chung. Việc thay logger không phải là thay cách thực hiện thao tác nền tảng của abstraction thanh toán. Hai dependency có thể thay thế độc lập, nhưng cấu trúc đó tự nó không phải Bridge.

Hãy so sánh với ví dụ điều khiển từ xa:

| Câu hỏi cấu trúc | `CheckoutService` | `RemoteControl` |
|---|---|---|
| Có một abstraction cấp cao rõ ràng không? | Có một service điều phối, nhưng ví dụ chưa có hierarchy abstraction được tách riêng. | Có `RemoteControl` và các lớp điều khiển tinh chỉnh. |
| Interface được giữ có cùng vai trò implementation không? | Không; gateway và logger có hai trách nhiệm riêng. | Có; mọi `Device` đều cung cấp thao tác thiết bị mà điều khiển cần. |
| Có hai hệ phân cấp biến thể tương ứng không? | Không được thể hiện trong ví dụ. | Có các loại điều khiển và các loại thiết bị. |
| Abstraction ủy quyền thao tác nền tảng qua implementor? | Không; service phối hợp hai collaborator riêng. | Có; điều khiển ủy quyền thao tác thiết bị qua `Device`. |

Một thiết kế có thể có nhiều interface, nhiều implementation hoặc nhiều collaborator mà vẫn chỉ là composition thông thường. Muốn gọi đó là Bridge, cần xác định được vai trò của `Abstraction`, `RefinedAbstraction`, `Implementor` và `ConcreteImplementor`, đồng thời giải thích được vì sao hai hệ phân cấp cần thay đổi độc lập.

## 4. Các dấu hiệu cấu trúc cần kiểm tra

Khi đọc một thiết kế hoặc review một pull request, hãy kiểm tra các điểm sau:

1. **Abstraction giữ implementor qua interface.** Phía cấp cao không tạo trực tiếp hoặc phụ thuộc vào lớp implementation cụ thể.
2. **Implementor có hợp đồng rõ ràng.** Các concrete implementor có thể được thay thế tại cùng vị trí mà không buộc client biết lớp cụ thể.
3. **Có biến thể ở cả hai phía.** Có lý do thực tế để mở rộng abstraction và implementation riêng. Một interface chỉ có một implementation cố định có thể chưa cần một Bridge hoàn chỉnh.
4. **Abstraction ủy quyền các thao tác phù hợp.** Nó sử dụng implementor để thực hiện phần việc nền tảng, đồng thời giữ trách nhiệm cấp cao của mình.
5. **Client phụ thuộc abstraction.** Client có thể chọn hoặc nhận một implementor khi lắp ghép đối tượng, sau đó gọi API cấp cao.
6. **Có thể kiểm tra các tổ hợp.** Cùng một refined abstraction có thể dùng với nhiều concrete implementor; cùng một concrete implementor có thể dùng với nhiều refined abstraction.

Không cần mỗi lớp đều có nhiều phương thức ủy quyền hoặc mọi tổ hợp đều được dùng trong sản phẩm. Tuy nhiên, nếu không thể chỉ ra hai phía thay đổi độc lập hoặc không có hợp đồng implementation chung, tên Bridge có thể đang được dùng quá rộng.

## 5. Refactor một cấu trúc ghép chặt thành Bridge

Giả sử ban đầu ứng dụng có `TelevisionRemote` gọi trực tiếp `Television` và sau đó xuất hiện `RadioRemote` gọi trực tiếp `Radio`. Nếu tiếp tục thêm các loại điều khiển và thiết bị bằng kế thừa, số lớp kết hợp sẽ tăng nhanh.

Có thể refactor theo trình tự:

1. **Xác định hai lý do thay đổi.** Loại điều khiển thay đổi theo chức năng người dùng; thiết bị thay đổi theo phần cứng hoặc nền tảng.
2. **Trích xuất implementor.** Tạo `Device` chỉ chứa các thao tác nền tảng mà điều khiển cần.
3. **Tạo concrete implementor.** Chuyển mã thao tác thiết bị vào `Television`, `Radio` hoặc các lớp tương ứng.
4. **Tạo abstraction.** Đưa các thao tác cấp cao vào `RemoteControl` và truyền `Device` qua constructor.
5. **Tạo refined abstraction.** Chuyển phần khác biệt giữa các loại điều khiển vào `BasicRemoteControl`, `AdvancedRemoteControl` hoặc các biến thể có ý nghĩa.
6. **Lắp ghép ở ranh giới ứng dụng.** Tạo cặp điều khiển và thiết bị bằng factory, dependency injection hoặc mã khởi tạo ứng dụng.
7. **Kiểm tra khả năng kết hợp.** Thử dùng một loại điều khiển với hai thiết bị và dùng hai loại điều khiển với cùng một thiết bị.

Khi refactor, hãy giữ quy tắc nghiệp vụ cấp cao trong abstraction và thao tác phụ thuộc thiết bị trong implementor. Nếu đưa logic như “điều khiển nâng cao có nút tắt tiếng” vào `Television`, abstraction sẽ lại phụ thuộc vào một loại thiết bị. Nếu đưa chi tiết giao tiếp phần cứng vào `RemoteControl`, hai chiều chưa được tách đúng.

## 6. Phân biệt cấu trúc Bridge với Strategy và Adapter

Các mẫu này đều có thể dùng interface và ủy quyền, nhưng mục tiêu cấu trúc khác nhau:

| Mẫu | Cấu trúc đặc trưng | Mục tiêu |
|---|---|---|
| **Bridge** | Abstraction hierarchy giữ tham chiếu đến implementor hierarchy. | Cho hai hệ phân cấp biến thể độc lập và kết hợp được với nhau. |
| **Strategy** | Một context giữ một strategy interface với nhiều thuật toán thay thế. | Thay thuật toán hoặc chính sách cho một trách nhiệm. Không bắt buộc có một hierarchy abstraction thứ hai. |
| **Adapter** | Một adapter bao một đối tượng có interface khác và chuyển đổi lời gọi. | Làm cho interface hiện có tương thích với interface client mong đợi. |

Ví dụ, `RemoteControl` và `Device` là Bridge khi cả loại điều khiển lẫn loại thiết bị đều là những chiều biến thể có ý nghĩa. Một `SortContext` giữ `SortStrategy` thường là Strategy vì trọng tâm là thay thuật toán sắp xếp. Một `LegacyDeviceAdapter` chuyển API của thiết bị cũ sang `Device` là Adapter; adapter đó có thể được dùng như một `ConcreteImplementor` phía sau Bridge.

## 7. Tự kiểm tra cấu trúc

**Tình huống A:** Một `ReportService` có hai trường `ReportRepository` và `EmailSender`. Có thể kết luận đây là Bridge vì có hai interface không?

**Gợi ý trả lời:** Chưa thể. Repository lưu hoặc truy xuất báo cáo; sender gửi email. Đây là hai collaborator có trách nhiệm riêng. Cần chỉ ra thêm abstraction hierarchy, implementor contract và các concrete implementor có thể kết hợp độc lập trước khi gọi cấu trúc đó là Bridge.

**Tình huống B:** Một `RemoteControl` giữ `Device`; có `BasicRemoteControl` và `AdvancedRemoteControl`, cùng `Television` và `Radio`. Đây có phải cấu trúc Bridge không?

**Gợi ý trả lời:** Có. `RemoteControl` là abstraction, các loại điều khiển là refined abstraction, `Device` là implementor và TV/radio là concrete implementor. Hai phía có thể mở rộng riêng và được kết hợp bằng composition.

**Tình huống C:** Một ứng dụng chỉ có `ImageViewer` giữ một `ImageDecoder`, và hiện chỉ có một decoder duy nhất. Có cần Bridge không?

**Gợi ý trả lời:** Chưa chắc. Nếu chưa có hai chiều biến thể với lý do thay đổi độc lập, một dependency interface đơn giản có thể đủ. Chỉ nên phát triển thành Bridge khi có nhu cầu thực tế để các loại viewer và decoder tiến hóa riêng.

Khi nhận diện Bridge, đừng đếm số interface hoặc số trường trong một lớp. Hãy vẽ hai hệ phân cấp, đánh dấu abstraction giữ implementor ở đâu, rồi thử kết hợp các biến thể theo cả hai hướng. Nếu không thể chỉ ra bộ khung đó, thiết kế có thể chỉ đang dùng composition thông thường.
