# Để abstraction và implementation gọi ngược lẫn nhau tạo phụ thuộc vòng

Trong Bridge, Abstraction gọi các thao tác của Implementor qua một hợp đồng ổn định. ConcreteImplementor thực hiện hợp đồng đó và không cần biết lớp Abstraction cụ thể nào đang sử dụng nó. Nếu backend giữ tham chiếu đến Abstraction rồi gọi ngược vào lớp này, ranh giới phụ thuộc bắt đầu bị xói mòn. Thiết kế có thể trở nên khó thay thế, khó kiểm thử và dễ phát sinh vòng gọi khó kiểm soát.

Lỗi thường xuất hiện khi một thiết bị muốn báo trạng thái cho remote, một repository muốn gọi service để thông báo hoàn tất, hoặc một renderer muốn yêu cầu abstraction xử lý thêm dữ liệu. Nhu cầu trao đổi hai chiều có thể là hợp lệ, nhưng không nên buộc implementation biết lớp cấp cao cụ thể. Hãy ưu tiên kết quả trả về; nếu cần thông báo, dùng một hợp đồng sự kiện hoặc callback trung lập được đặt ở ranh giới chung.

Bài học này phân biệt phụ thuộc mã nguồn với luồng gọi runtime, nhận diện dấu hiệu phụ thuộc vòng, sửa hướng phụ thuộc của Bridge, thiết kế callback có kiểm soát và quản lý vòng đời listener để tránh rò rỉ hoặc gọi lặp.

## 1. Hướng phụ thuộc mà Bridge cần giữ

Bridge có một hợp đồng Implementor mô tả các thao tác nền tảng. Abstraction giữ tham chiếu đến hợp đồng đó. ConcreteImplementor thực hiện cùng hợp đồng nhưng không phụ thuộc vào Abstraction.

Ví dụ điều khiển thiết bị:

- `RemoteControl` cung cấp hành vi cấp cao như bật/tắt thiết bị.
- `Device` định nghĩa các thao tác nền tảng như `powerOn`, `powerOff` và `isOn`.
- `Tv` hoặc `Radio` thực hiện hợp đồng `Device`.

Sơ đồ phụ thuộc mã nguồn mong muốn:

~~~mermaid
flowchart TB
    A[Abstraction: RemoteControl] --> C[Bridge contract: Device]
    I[ConcreteImplementor: Tv / Radio] --> C
    R[Composition root] --> A
    R --> I
    I --> SDK[Device SDK or hardware API]
~~~

Abstraction và ConcreteImplementor cùng phụ thuộc vào hợp đồng. Composition root biết cả hai và lắp chúng lại. Abstraction không cần import `Tv` hoặc `Radio`; ConcreteImplementor không cần import `RemoteControl`.

Đây là hướng phụ thuộc ở mức mã nguồn. Khi chạy, lời gọi đi từ remote đến thiết bị là bình thường:

~~~mermaid
sequenceDiagram
    participant Client
    participant Remote as RemoteControl
    participant Device as Concrete Device
    Client->>Remote: pressPower()
    Remote->>Device: isOn()
    Device-->>Remote: current state
    Remote->>Device: powerOn() / powerOff()
    Device-->>Remote: return
    Remote-->>Client: return
~~~

Luồng gọi runtime một chiều như vậy là cấu trúc tự nhiên của Bridge.

## 2. Nhận diện phụ thuộc vòng

Một dấu hiệu rõ ràng là hợp đồng Implementor bắt đầu nhận kiểu của Abstraction:

~~~java
// Thiết kế không tốt: hợp đồng thiết bị biết lớp điều khiển.
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();

    void setRemote(RemoteControl remote);
}

public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = device;
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public abstract void onDeviceStateChanged(boolean poweredOn);
}
~~~

`RemoteControl` cần `Device` để thực hiện thao tác. Ngược lại, `Device` yêu cầu một `RemoteControl` cụ thể để gọi lại. Hợp đồng nền tảng giờ biết về API cấp cao, nên một backend khác muốn thực hiện `Device` cũng phải hiểu kiểu điều khiển của ứng dụng.

Vấn đề còn rõ hơn nếu ConcreteImplementor import và giữ `RemoteControl`:

~~~java
final class NetworkDevice implements Device {
    private RemoteControl remote;

    @Override
    public void setRemote(RemoteControl remote) {
        this.remote = remote;
    }

    void receivePowerNotification(boolean poweredOn) {
        if (remote != null) {
            remote.onDeviceStateChanged(poweredOn);
        }
    }

    // Các thao tác Device khác...
}
~~~

`NetworkDevice` đã biết lớp cấp cao cụ thể. Việc thay remote, dùng thiết bị trong một ứng dụng khác hoặc kiểm thử backend độc lập đều trở nên khó khăn. ConcreteImplementor không còn là một thành phần nền tảng có thể tái sử dụng.

### Phân biệt hai loại vòng

Không nên đánh đồng mọi lời gọi ngược với một vòng phụ thuộc mã nguồn:

| Khái niệm | Điều gì tạo ra nó? | Hệ quả |
|---|---|---|
| Phụ thuộc mã nguồn | Interface hoặc module ở tầng thấp tham chiếu kiểu của tầng cao, trong khi tầng cao cũng cần interface tầng thấp | Khó tách module, khó biên dịch/phát hành độc lập, ranh giới kiến trúc bị đảo lộn |
| Callback runtime | Abstraction gọi Implementor, rồi Implementor gọi một listener hoặc callback | Có thể hợp lệ nếu callback dùng hợp đồng trung lập; cần quản lý reentrancy, thread và vòng đời |
| Vòng gọi đệ quy | Callback gọi lại thao tác khiến backend phát cùng callback thêm lần nữa | Có thể lặp vô hạn hoặc tạo trạng thái khó dự đoán |
| Vòng chờ đồng bộ | Một bên giữ lock khi gọi bên kia và callback cố lấy lại lock hoặc lock khác | Có thể deadlock hoặc làm tăng độ trễ |

Một callback runtime không tự động tạo ra phụ thuộc mã nguồn vòng. Nếu ConcreteImplementor chỉ biết một interface listener trung lập, còn Abstraction thực hiện interface đó, hướng phụ thuộc mã nguồn vẫn có thể một chiều về hợp đồng chung.

## 3. Tại sao gọi ngược trực tiếp làm thiết kế mong manh?

Khi implementation biết Abstraction cụ thể, một số vấn đề thường xuất hiện:

- **Mất khả năng thay thế:** backend chỉ dùng được với một loại remote hoặc service đã biết.
- **Khó kiểm thử:** muốn kiểm thử backend phải tạo hoặc giả lập cả hệ phân cấp Abstraction.
- **Khó tái sử dụng:** cùng một ConcreteImplementor không thể được dùng trong ứng dụng khác nếu ứng dụng đó không có lớp cấp cao tương ứng.
- **Khó thay đổi hợp đồng:** thay tên hoặc chữ ký phương thức của Abstraction có thể buộc sửa backend.
- **Vòng gọi khó kiểm soát:** callback có thể gọi lại đúng thao tác vừa phát ra sự kiện.
- **Rủi ro đồng bộ:** backend có thể gọi listener trong khi vẫn giữ lock nội bộ.
- **Rò rỉ vòng đời:** backend giữ tham chiếu đến Abstraction lâu hơn dự kiến và ngăn đối tượng được thu hồi.

Hãy coi việc backend gọi ngược vào lớp cấp cao cụ thể là tín hiệu cần xem xét lại ranh giới. Có thể nhu cầu thông báo là thật, nhưng kiểu mà backend cần biết nên là một hợp đồng nhỏ mô tả sự kiện, không phải toàn bộ Abstraction.

## 4. Ưu tiên kết quả trả về khi không cần callback

Trước khi thêm listener, hãy xem liệu kết quả của thao tác có thể được trả trực tiếp hay không. Nếu Abstraction chỉ cần biết thiết bị đã bật hay chưa, Implementor có thể trả trạng thái:

~~~java
public interface Device {
    boolean isOn();
    boolean setPower(boolean enabled);
}

public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public final boolean pressPower() {
        boolean requestedState = !device.isOn();
        return device.setPower(requestedState);
    }
}
~~~

`setPower` trả về trạng thái thực tế sau thao tác. Abstraction không cần đăng ký listener, không cần backend giữ tham chiếu đến nó và không cần xử lý callback đồng bộ.

Cách này phù hợp khi:

- Thao tác hoàn tất trong lời gọi hiện tại.
- Kết quả có thể biểu diễn bằng giá trị trả về hoặc exception.
- Không có nhu cầu thông báo nhiều thay đổi độc lập sau khi phương thức kết thúc.

Đừng tạo callback chỉ để gửi lại kết quả mà caller có thể nhận trực tiếp. Một giá trị trả về đơn giản thường dễ đọc, dễ kiểm thử và dễ kiểm soát hơn.

## 5. Khi cần thông báo, đặt callback contract ở tầng trung lập

Có những trường hợp backend nhận sự kiện bất đồng bộ từ phần cứng hoặc dịch vụ từ xa. Khi đó, Abstraction cần được thông báo sau khi lệnh ban đầu đã kết thúc. Có thể dùng callback, nhưng interface callback phải nằm trong một package hợp đồng trung lập mà cả hai phía cùng phụ thuộc.

Ví dụ, module hợp đồng có ba kiểu:

~~~java
// Package bridge.contract
public interface DeviceEventListener {
    void onPowerStateChanged(boolean poweredOn);
}

public interface ListenerRegistration extends AutoCloseable {
    @Override
    void close();
}

public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();

    ListenerRegistration addListener(DeviceEventListener listener);
}
~~~

`DeviceEventListener` chỉ mô tả sự kiện thiết bị. Nó không import `RemoteControl`, không biết loại remote, không biết UI và không chứa lệnh nghiệp vụ cấp cao.

Sơ đồ phụ thuộc sau khi tách callback:

~~~mermaid
flowchart TB
    A[Abstraction: RemoteControl] --> P[Shared contracts: Device and DeviceEventListener]
    I[ConcreteImplementor: MemoryDevice / NetworkDevice] --> P
    R[Composition root] --> A
    R --> I
    A -. implements listener .-> P
    I -. invokes listener contract .-> P
~~~

Hai phía cùng biết hợp đồng trung lập. ConcreteImplementor gọi phương thức của `DeviceEventListener`, không gọi phương thức của `RemoteControl`. Khi cần thay `RemoteControl` bằng một abstraction khác, backend không cần sửa.

## 6. Đăng ký listener sau khi đối tượng đã khởi tạo

Abstraction có thể thực hiện callback contract. Tuy nhiên, không nên truyền `this` vào backend ngay trong constructor. Backend có thể phát sự kiện trước khi lớp con khởi tạo xong; đây là lỗi escape this.

Ví dụ, hãy tách việc tạo đối tượng và đăng ký listener:

~~~java
import java.util.Objects;

public abstract class RemoteControl
        implements DeviceEventListener, AutoCloseable {

    private final Device device;
    private ListenerRegistration registration;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    // Gọi sau khi constructor của lớp cụ thể đã hoàn tất.
    public final synchronized void startListening() {
        if (registration != null) {
            throw new IllegalStateException("listener already registered");
        }
        registration = device.addListener(this);
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    @Override
    public final void onPowerStateChanged(boolean poweredOn) {
        // Chuyển sự kiện sang hook cấp cao nếu thật sự cần.
        onDevicePowerChanged(poweredOn);
    }

    protected void onDevicePowerChanged(boolean poweredOn) {
        // Mặc định không làm gì.
    }

    @Override
    public final synchronized void close() {
        if (registration != null) {
            registration.close();
            registration = null;
        }
    }
}
~~~

Composition root tạo remote hoàn chỉnh rồi mới gọi `startListening()`:

~~~java
Device device = new MemoryDevice();
RemoteControl remote = new BasicRemote(device);
remote.startListening();

// Khi remote không còn được sử dụng:
remote.close();
~~~

`ListenerRegistration` là handle để hủy đăng ký. `close()` nên idempotent: gọi nhiều lần vẫn an toàn. Nếu backend có thể phát callback đồng thời với lúc đóng, hợp đồng cần quy định liệu callback đang chạy có được hoàn tất hay phải bị loại bỏ; ứng dụng có thể cần một cờ đóng hoặc cơ chế đồng bộ bổ sung.

Không nên để backend giữ listener vĩnh viễn. Nếu không hủy đăng ký, listener có thể giữ tham chiếu đến remote, từ đó giữ cả những đối tượng khác mà remote đang tham chiếu.

## 7. ConcreteImplementor chỉ gọi callback contract

Một implementation đơn giản có thể lưu danh sách listener và phát sự kiện sau khi cập nhật trạng thái:

~~~java
import java.util.Objects;
import java.util.concurrent.CopyOnWriteArrayList;

final class MemoryDevice implements Device {
    private final CopyOnWriteArrayList<DeviceEventListener> listeners =
            new CopyOnWriteArrayList<>();

    private volatile boolean poweredOn;

    @Override
    public void powerOn() {
        boolean changed;
        synchronized (this) {
            changed = !poweredOn;
            poweredOn = true;
        }
        if (changed) {
            notifyListeners(true);
        }
    }

    @Override
    public void powerOff() {
        boolean changed;
        synchronized (this) {
            changed = poweredOn;
            poweredOn = false;
        }
        if (changed) {
            notifyListeners(false);
        }
    }

    @Override
    public boolean isOn() {
        return poweredOn;
    }

    @Override
    public ListenerRegistration addListener(
            DeviceEventListener listener
    ) {
        DeviceEventListener checked =
                Objects.requireNonNull(listener, "listener");
        listeners.add(checked);
        return () -> listeners.remove(checked);
    }

    private void notifyListeners(boolean state) {
        for (DeviceEventListener listener : listeners) {
            listener.onPowerStateChanged(state);
        }
    }
}
~~~

Implementation chỉ biết `DeviceEventListener`. Nó không import hoặc ép kiểu listener thành `RemoteControl`. Danh sách `CopyOnWriteArrayList` phù hợp với ví dụ có nhiều lần duyệt listener và ít thay đổi đăng ký; hệ thống có tải hoặc tần suất đăng ký khác cần chọn cấu trúc phù hợp.

Ở đây trạng thái được cập nhật trong vùng đồng bộ, nhưng listener được gọi sau khi thoát khỏi lock. Quy tắc này quan trọng: không gọi code bên ngoài khi đang giữ lock nội bộ. Callback có thể thực hiện công việc chậm, gọi một thành phần khác hoặc phát sinh exception.

Trong hệ thống thật, cần xác định rõ:

- Callback chạy trên thread nào: thread backend, event loop hay executor riêng.
- Listener có thể ném exception hay không; một listener lỗi có được ngăn các listener khác nhận sự kiện không.
- Việc hủy đăng ký có bảo đảm không có callback mới sau khi trả về hay chỉ ngăn các lần phát sau.
- Thứ tự sự kiện có được bảo đảm không.
- Có cần giới hạn hàng đợi hoặc bỏ sự kiện khi consumer quá chậm không.

Đây là một phần của hợp đồng runtime, không nên để mỗi ConcreteImplementor tự quyết định khác nhau mà không thông báo.

## 8. Tránh callback tạo vòng gọi hoặc deadlock

Một callback nên mang ý nghĩa thông báo về điều đã xảy ra. Nó không nên âm thầm trở thành một kênh ra lệnh ngược vào chính backend.

Luồng nguy hiểm có thể là:

~~~mermaid
sequenceDiagram
    participant A as Abstraction
    participant I as Implementor
    A->>I: powerOn()
    I->>A: onPowerStateChanged(true)
    A->>I: powerOff()
    I->>A: onPowerStateChanged(false)
    A->>I: powerOn()
    Note over A,I: Callback lặp có thể tạo vòng gọi vô hạn
~~~

Ví dụ, `onPowerStateChanged(true)` gọi `pressPower()` để "đồng bộ" giao diện; `pressPower()` lại gọi `powerOff()`, phát callback mới và tiếp tục. Kết quả là một sự kiện quan sát trở thành lệnh điều khiển.

Để giảm rủi ro:

1. Đặt tên callback theo sự kiện đã xảy ra, ví dụ `onPowerStateChanged`, không dùng tên lệnh như `togglePower`.
2. Callback cập nhật trạng thái quan sát hoặc thông báo cho tầng UI; không tự động gọi lại thao tác vừa phát sự kiện.
3. Nếu cần phản hồi thành lệnh mới, đưa lệnh đó vào hàng đợi hoặc luồng xử lý riêng với điều kiện kết thúc rõ ràng.
4. Không gọi listener khi đang giữ lock của backend.
5. Xác định thread callback và chính sách exception.
6. Có giới hạn hoặc cơ chế phát hiện nếu sự kiện có thể kích hoạt chuỗi sự kiện khác.

Một callback runtime hai chiều có thể hợp lệ, nhưng phải là giao tiếp có chủ đích, có hợp đồng và có giới hạn. Nó không nên làm đảo ngược phụ thuộc mã nguồn.

## 9. Khi nào nên dùng event publisher thay cho listener trực tiếp?

Nếu backend cần phát nhiều loại sự kiện, hoặc nhiều thành phần cần nhận cùng một sự kiện, một event publisher trung lập có thể phù hợp hơn:

~~~java
public interface DeviceEventPublisher {
    void publish(DeviceEvent event);
}

public final class DeviceEvent {
    private final String deviceAlias;
    private final String eventType;
    private final boolean poweredOn;

    public DeviceEvent(
            String deviceAlias,
            String eventType,
            boolean poweredOn
    ) {
        this.deviceAlias = deviceAlias;
        this.eventType = eventType;
        this.poweredOn = poweredOn;
    }

    public String deviceAlias() { return deviceAlias; }
    public String eventType() { return eventType; }
    public boolean poweredOn() { return poweredOn; }
}
~~~

ConcreteImplementor phụ thuộc vào `DeviceEventPublisher` và `DeviceEvent`, không phụ thuộc vào lớp nhận sự kiện. Adapter ở composition root có thể chuyển sự kiện sang event bus hoặc message broker. Abstraction đăng ký consumer ở tầng ứng dụng.

Không phải lúc nào cũng cần event bus. Nếu chỉ có một consumer, callback contract nhỏ thường dễ hiểu hơn. Nếu có nhiều consumer, cần buffering, retry, durable delivery hoặc xử lý bất đồng bộ, event publisher có thể diễn đạt nhu cầu tốt hơn.

Khi dùng event bus, cần quyết định:

- Sự kiện chỉ tồn tại trong bộ nhớ hay phải được lưu bền vững?
- Consumer lỗi có được retry không?
- Sự kiện có thể được gửi nhiều lần không và consumer có idempotent không?
- Thứ tự sự kiện được đảm bảo ở phạm vi nào?
- Ai sở hữu subscription và hủy đăng ký khi nào?

Đừng đưa message broker hoặc SDK cụ thể vào hợp đồng Bridge nếu Abstraction chỉ cần một sự kiện trung lập.

## 10. Kiểm tra phụ thuộc ở package và module

Hãy vẽ đồ thị phụ thuộc mã nguồn, không chỉ sequence diagram. Sequence diagram mô tả ai gọi ai lúc chạy; dependency diagram mô tả module nào cần biết kiểu của module nào khi biên dịch.

Một cấu trúc package có thể là:

~~~text
bridge.contract
  Device
  DeviceEventListener
  ListenerRegistration

bridge.abstraction
  RemoteControl
  BasicRemote
  AdvancedRemote

bridge.backend.memory
  MemoryDevice

bridge.backend.network
  NetworkDevice

application.bootstrap
  DeviceFactory
  ApplicationConfiguration
~~~

Hướng phụ thuộc:

- `bridge.abstraction` phụ thuộc `bridge.contract`.
- `bridge.backend.memory` và `bridge.backend.network` phụ thuộc `bridge.contract`.
- `application.bootstrap` phụ thuộc vào các module cần thiết để lắp ráp.
- `bridge.backend.*` không phụ thuộc `bridge.abstraction`.
- `bridge.contract` không phụ thuộc `bridge.abstraction` hoặc bất kỳ backend cụ thể nào.

Trong Java, compiler có thể biên dịch các lớp tham chiếu lẫn nhau nếu chúng cùng nằm trong một lần biên dịch. Điều đó không có nghĩa kiến trúc không có vòng phụ thuộc. Khi tách package thành module, vòng có thể ngăn việc khai báo module dependency; ngay cả khi chưa dùng Java Platform Module System, vòng package vẫn làm tăng coupling và khó bảo trì.

## 11. Kiểm thử để phát hiện phụ thuộc vòng

Cần kiểm tra cả hành vi runtime và hướng phụ thuộc mã nguồn.

**Kiểm thử hợp đồng:**

- Abstraction gọi đúng thao tác trên Implementor.
- ConcreteImplementor hoạt động khi không có Abstraction cụ thể nào được tạo.
- Callback chỉ phát sự kiện đã định nghĩa và không gọi lệnh ngược ngoài ý muốn.
- Hủy đăng ký ngăn các lần thông báo tiếp theo theo đúng hợp đồng.
- Listener lỗi không làm trạng thái backend bị cập nhật dở dang.
- Backend không gọi listener trong khi giữ lock nội bộ.

**Kiểm tra kiến trúc:**

- Tìm import `RemoteControl`, `BasicRemote` hoặc package abstraction bên trong package backend.
- Tìm kiểu của abstraction trong chữ ký interface Implementor.
- Kiểm tra module contract không khai báo dependency đến module backend hoặc abstraction.
- Dùng công cụ kiểm tra kiến trúc như ArchUnit để cấm dependency từ package backend sang package abstraction.

Ví dụ quy tắc ArchUnit:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.lang.ArchRule;

class BridgeDependencyRules {
    static void verify(JavaClasses classes) {
        ArchRule backendMustNotDependOnAbstraction =
                noClasses()
                        .that().resideInAPackage("..bridge.backend..")
                        .should().dependOnClassesThat()
                        .resideInAPackage("..bridge.abstraction..");

        backendMustNotDependOnAbstraction.check(classes);
    }
}
~~~

Quy tắc này minh họa kiểm tra kiến trúc; cách tích hợp vào JUnit và cấu hình package cần khớp với dự án thực tế. Có thể bổ sung quy tắc cấm `bridge.contract` phụ thuộc vào cả `bridge.backend` và `bridge.abstraction`.

## 12. Quy trình refactor khi đã có gọi ngược

Khi phát hiện backend đang gọi trực tiếp Abstraction, hãy refactor theo từng bước:

1. **Tìm mọi tham chiếu ngược.** Tìm import, field, constructor parameter và callback có kiểu Abstraction trong Implementor hoặc ConcreteImplementor.
2. **Xác định lý do callback tồn tại.** Backend đang trả kết quả, báo trạng thái bất đồng bộ, yêu cầu lệnh mới hay chỉ cập nhật giao diện?
3. **Ưu tiên bỏ callback nếu không cần.** Chuyển kết quả đồng bộ thành giá trị trả về hoặc exception theo hợp đồng.
4. **Nếu cần thông báo, trích xuất event contract trung lập.** Đặt interface listener và kiểu sự kiện trong module contract.
5. **Cho Abstraction hoặc adapter thực hiện contract đó.** ConcreteImplementor chỉ gọi interface listener, không gọi lớp cấp cao cụ thể.
6. **Chuyển việc đăng ký ra khỏi constructor.** Đăng ký sau khi object được tạo hoàn chỉnh và giữ handle để hủy đăng ký.
7. **Xác định chính sách thread và reentrancy.** Không gọi callback khi giữ lock; quy định thứ tự, exception và hành vi khi close.
8. **Cập nhật composition root.** Nơi lắp ráp tạo và kết nối các đối tượng theo hợp đồng mới.
9. **Thêm kiểm thử hành vi và kiến trúc.** Xác nhận backend độc lập, callback đúng vòng đời và không còn dependency ngược.
10. **Xóa API callback cũ sau khi caller đã chuyển đổi.** Không giữ hai cơ chế song song vô thời hạn nếu không có nhu cầu tương thích.

Không nên sửa bằng cách chuyển `RemoteControl` sang một package khác nhưng vẫn để `Device` nhận trực tiếp kiểu `RemoteControl`. Vấn đề nằm ở hướng phụ thuộc và trách nhiệm của hợp đồng, không chỉ ở vị trí file.

## 13. Những lỗi thường gặp khi sửa phụ thuộc vòng

**Đổi tên Abstraction thành Listener rồi giữ nguyên phụ thuộc.** Một interface callback vẫn tạo coupling nếu nó chứa các phương thức nghiệp vụ cấp cao và nằm trong module abstraction mà backend phải phụ thuộc.

**Đưa toàn bộ Abstraction vào Implementor contract.** Backend không cần biết tất cả hành vi của remote; nó chỉ cần biết sự kiện hoặc lệnh tối thiểu liên quan.

**Gọi callback trong constructor.** Đối tượng cấp cao có thể chưa được khởi tạo hoàn chỉnh. Hãy đăng ký sau khi tạo xong.

**Không hủy đăng ký listener.** Backend có thể giữ remote lâu hơn vòng đời dự kiến và gây rò rỉ bộ nhớ.

**Gọi listener khi đang giữ lock.** Callback có thể gọi lại backend hoặc chờ tài nguyên khác, gây deadlock hoặc nghẽn.

**Dùng callback cho kết quả đồng bộ.** Nếu phương thức có thể trả kết quả trực tiếp, callback chỉ làm luồng điều khiển phức tạp hơn.

**Coi mọi callback là bất đồng bộ.** Listener có thể được gọi ngay trên thread backend. Hợp đồng phải mô tả rõ thread thực thi.

**Dùng event bus quá sớm.** Một event bus có retry, queue và serialization có thể tạo thêm chi phí nếu chỉ cần một listener đơn giản.

## 14. Checklist giữ hướng phụ thuộc một chiều

Trước khi hoàn tất Bridge, hãy kiểm tra:

1. Abstraction chỉ biết Implementor contract, không import ConcreteImplementor.
2. ConcreteImplementor chỉ biết Implementor contract và các API nền tảng cần thiết.
3. Implementor contract không tham chiếu lớp Abstraction cụ thể.
4. Nếu cần callback, interface listener nằm trong contract trung lập và chỉ mô tả sự kiện cần thiết.
5. Callback không được dùng như một kênh lệnh ngược không giới hạn.
6. Kết quả đồng bộ được trả về trực tiếp khi phù hợp.
7. Listener được đăng ký sau khi đối tượng đã khởi tạo hoàn chỉnh.
8. Có handle hủy đăng ký và quy tắc rõ cho callback đang chạy khi close.
9. ConcreteImplementor gọi listener ngoài vùng lock nội bộ.
10. Thread, thứ tự, exception và reentrancy của callback được mô tả.
11. Composition root chịu trách nhiệm lắp ráp các thành phần.
12. Có kiểm thử hành vi và quy tắc kiến trúc ngăn dependency từ backend sang abstraction.

Bridge không yêu cầu mọi lời gọi runtime phải đi theo một đường duy nhất. Nó yêu cầu ranh giới kiểu và trách nhiệm không bị đảo lộn. Khi cần thông báo ngược, hãy để backend phát ra một sự kiện qua hợp đồng trung lập; giữ Abstraction và ConcreteImplementor độc lập ở mức mã nguồn, đồng thời kiểm soát rõ vòng đời và luồng callback.
