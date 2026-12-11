# Bridge và Factory Method: cung cấp điểm tạo implementation cho lớp sử dụng

## Vì sao kết hợp Bridge với Factory Method?

Trong mẫu **Bridge**, abstraction giữ một tham chiếu đến interface `Implementor`. Client có thể kết hợp một loại abstraction với nhiều concrete implementor tương thích. Tuy nhiên, ở đâu đó trong ứng dụng vẫn phải quyết định tạo `Television`, `Radio` hay một implementation khác và truyền đối tượng đó vào remote.

Nếu mọi client đều tự viết `new Television()` hoặc `new Radio()`, quyết định tạo concrete class sẽ lan ra nhiều nơi. Khi cách khởi tạo thay đổi, các client phải sửa theo. Ta có thể kết hợp Bridge với **Factory Method** để tập trung điểm tạo implementation: creator khai báo một factory method trả về `Device`, còn concrete creator quyết định tạo thiết bị nào.

Hai mẫu giải quyết hai phần khác nhau của bài toán:

- **Bridge** tách hai chiều biến thể trong cấu trúc đối tượng: loại remote và loại thiết bị.
- **Factory Method** tách quyết định tạo concrete implementor khỏi mã sử dụng nó.

Factory Method không thay thế Bridge. Nó cung cấp một cách tạo đối tượng để nối hai phía của Bridge. Sau khi được tạo, `Device` vẫn được truyền vào abstraction bằng composition và các lệnh vẫn được delegate qua interface.

Sau bài học, bạn có thể:

- Xác định vai trò Bridge và Factory Method trong cùng một thiết kế.
- Dùng factory method trả về interface `Implementor` thay vì một concrete class.
- Tạo nhiều concrete creator cho các backend khác nhau mà không tạo creator riêng cho từng cặp remote–device.
- Giữ client phụ thuộc vào abstraction và creator contract.
- Đánh giá nơi đặt factory, phạm vi vòng đời đối tượng và khi nào không cần Factory Method.

## Bài toán ví dụ: tạo thiết bị cho nhiều loại remote

Ứng dụng điều khiển có hai chiều biến thể:

- **Abstraction:** `BasicRemote` và `AdvancedRemote` cung cấp các mức điều khiển khác nhau.
- **Implementation:** `Television` và `Radio` thực hiện thao tác nguồn và âm lượng theo phần cứng riêng.

Ma trận tổ hợp cần hỗ trợ:

| Remote / Device | Television | Radio |
| --- | --- | --- |
| `BasicRemote` | Bật/tắt TV | Bật/tắt Radio |
| `AdvancedRemote` | Bật/tắt, tăng âm lượng, mute TV | Bật/tắt, tăng âm lượng, mute Radio |

Bridge cho phép tạo bốn tổ hợp này mà không cần các lớp `BasicRemoteForTV`, `BasicRemoteForRadio`, `AdvancedRemoteForTV` và `AdvancedRemoteForRadio`.

Nhưng client vẫn cần một nơi để tạo thiết bị. Factory Method có thể tạo ra một `Device` phù hợp, sau đó client đưa nó vào remote. Creator chỉ cần biết cách tạo `Device`; nó không cần biết remote sẽ là basic hay advanced.

## Phân vai hai mẫu trong cùng thiết kế

| Vai trò | Thành phần | Trách nhiệm |
| --- | --- | --- |
| Bridge `Abstraction` | `RemoteControl` | Giữ tham chiếu `Device` và cung cấp lệnh điều khiển chung. |
| Bridge `RefinedAbstraction` | `BasicRemote`, `AdvancedRemote` | Mở rộng hành vi điều khiển. |
| Bridge `Implementor` | `Device` | Hợp đồng thao tác nền tảng của thiết bị. |
| Bridge `ConcreteImplementor` | `Television`, `Radio` | Thực hiện thao tác theo phần cứng. |
| Factory Method `Product` | `Device` | Kiểu sản phẩm mà factory method trả về. |
| Factory Method `Creator` | `DeviceCreator` | Khai báo factory method `createDevice()` và công bố thao tác tạo sản phẩm. |
| Factory Method `ConcreteCreator` | `TelevisionCreator`, `RadioCreator` | Quyết định concrete implementor nào được tạo. |

Trong ví dụ này, cùng một interface `Device` đóng hai vai trò liên quan: nó là `Implementor` của Bridge và là `Product` của Factory Method. Đây là điểm kết nối giữa hai mẫu.

## Java: Factory Method tạo Implementor cho Bridge

Ví dụ hoàn chỉnh sau có thể đặt trong một file `BridgeFactoryMethodExample.java`. Factory method được khai báo trong `DeviceCreator`; các concrete creator ghi đè phương thức để tạo TV hoặc Radio. Client nhận `Device` qua kiểu interface rồi kết nối nó với một remote.

```java
import java.util.Objects;

public class BridgeFactoryMethodExample {
    // Bridge Implementor và Factory Method Product.
    interface Device {
        void powerOn();
        void powerOff();
        boolean isPoweredOn();
        int getVolume();
        void setVolume(int value);
    }

    // Bridge ConcreteImplementor.
    static final class Television implements Device {
        private boolean poweredOn;
        private int volume = 20;

        @Override
        public void powerOn() {
            poweredOn = true;
        }

        @Override
        public void powerOff() {
            poweredOn = false;
        }

        @Override
        public boolean isPoweredOn() {
            return poweredOn;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    // Bridge ConcreteImplementor khác, cùng tuân thủ Device.
    static final class Radio implements Device {
        private boolean poweredOn;
        private int volume = 10;

        @Override
        public void powerOn() {
            poweredOn = true;
        }

        @Override
        public void powerOff() {
            poweredOn = false;
        }

        @Override
        public boolean isPoweredOn() {
            return poweredOn;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }
    }

    // Bridge Abstraction.
    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final Device device() {
            return device;
        }

        public final void togglePower() {
            if (device.isPoweredOn()) {
                device.powerOff();
            } else {
                device.powerOn();
            }
        }
    }

    // Bridge RefinedAbstraction thứ nhất.
    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Bridge RefinedAbstraction thứ hai.
    static final class AdvancedRemote extends RemoteControl {
        private boolean muted;
        private int previousVolume;

        AdvancedRemote(Device device) {
            super(device);
        }

        public void volumeUp() {
            device().setVolume(device().getVolume() + 10);
        }

        public void mute() {
            if (muted) {
                return;
            }

            int currentVolume = device().getVolume();
            device().setVolume(0);
            previousVolume = currentVolume;
            muted = true;
        }

        public void unmute() {
            if (!muted) {
                return;
            }

            device().setVolume(previousVolume);
            muted = false;
        }
    }

    // Factory Method Creator: khai báo điểm tạo Product là Device.
    static abstract class DeviceCreator {
        protected abstract Device createDevice();

        // Public operation gọi factory method và trả Product qua interface.
        public final Device create() {
            return Objects.requireNonNull(
                    createDevice(), "factory method must return a device");
        }
    }

    // Factory Method ConcreteCreator thứ nhất.
    static final class TelevisionCreator extends DeviceCreator {
        @Override
        protected Device createDevice() {
            return new Television();
        }
    }

    // Factory Method ConcreteCreator thứ hai.
    static final class RadioCreator extends DeviceCreator {
        @Override
        protected Device createDevice() {
            return new Radio();
        }
    }

    public static void main(String[] args) {
        DeviceCreator televisionCreator = new TelevisionCreator();
        DeviceCreator radioCreator = new RadioCreator();

        // Factory Method tạo Product; Bridge nối Product vào Abstraction.
        BasicRemote basicTv = new BasicRemote(televisionCreator.create());
        AdvancedRemote advancedTv =
                new AdvancedRemote(televisionCreator.create());
        BasicRemote basicRadio = new BasicRemote(radioCreator.create());
        AdvancedRemote advancedRadio =
                new AdvancedRemote(radioCreator.create());

        basicTv.togglePower();
        advancedTv.togglePower();
        advancedTv.volumeUp();
        advancedTv.mute();
        advancedTv.unmute();

        basicRadio.togglePower();
        advancedRadio.togglePower();
        advancedRadio.volumeUp();
        advancedRadio.mute();
        advancedRadio.unmute();
    }
}
```

### Luồng khởi tạo

1. Client chọn một `DeviceCreator`, ví dụ `TelevisionCreator`.
2. Client gọi `create()`. Phương thức này gọi factory method `createDevice()` được concrete creator ghi đè.
3. Concrete creator tạo `Television` nhưng trả về kiểu `Device`.
4. Client truyền `Device` vào constructor của `BasicRemote` hoặc `AdvancedRemote`.
5. Remote sử dụng implementor qua composition và delegation; nó không biết concrete class nào đã được tạo.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as TelevisionCreator
    participant A as AdvancedRemote
    participant D as Television
    C->>F: create()
    F->>F: createDevice()
    F-->>C: Device reference
    C->>A: new AdvancedRemote(device)
    A->>A: Store Device reference
    C->>A: togglePower()
    A->>D: isPoweredOn()
    D-->>A: false
    A->>D: powerOn()
```

Factory Method quyết định **đối tượng nào được tạo**. Bridge quyết định **abstraction sử dụng đối tượng đó qua hợp đồng nào**. Sau khi khởi tạo, remote không cần giữ tham chiếu đến creator.

## Vì sao không tạo factory cho từng cặp?

Không nên tạo `BasicRemoteForTVFactory`, `AdvancedRemoteForTVFactory`, `BasicRemoteForRadioFactory` và `AdvancedRemoteForRadioFactory`. Cách đó lại ghép hai chiều biến thể vào từng cặp và đưa vấn đề tổ hợp trở lại tầng tạo đối tượng.

Trong ví dụ, `TelevisionCreator` tạo `Device` của TV. Cùng creator đó có thể cung cấp implementor cho mọi refined abstraction tương thích. Khi thêm `VoiceRemote`, không cần tạo `VoiceRemoteTelevisionCreator` và `VoiceRemoteRadioCreator`; chỉ cần truyền `Device` được tạo vào constructor của `VoiceRemote`.

| Thay đổi | Thành phần cần thêm hoặc sửa |
| --- | --- |
| Thêm loại remote mới | Thêm refined abstraction; creator hiện tại vẫn tạo `Device`. |
| Thêm loại thiết bị mới | Thêm concrete implementor và concrete creator tương ứng. |
| Thay cách khởi tạo TV | Sửa `TelevisionCreator.createDevice()` hoặc cấu hình nội bộ của creator. |
| Dùng remote với thiết bị khác | Tạo `Device` từ creator khác và truyền vào remote. |

## Khi nào Factory Method phù hợp ở đây?

Factory Method có ích khi quyết định concrete implementor thay đổi theo môi trường, cấu hình hoặc loại ứng dụng, và muốn đặt quyết định đó trong một creator có thể mở rộng.

Ví dụ:

- Ứng dụng desktop tạo `LocalDevice` để điều khiển thiết bị kết nối trực tiếp.
- Ứng dụng cloud tạo `NetworkDevice` để gửi lệnh qua API.
- Một phiên bản sản phẩm tạo `Television`, phiên bản khác tạo `Radio`.
- Môi trường kiểm thử tạo `FakeDevice` để kiểm thử remote mà không cần phần cứng.

Concrete creator có thể được chọn ở composition root, nơi khởi tạo ứng dụng. Các lớp nghiệp vụ nhận creator hoặc sản phẩm qua constructor, không tự đọc biến môi trường hoặc tự tạo concrete backend.

Không cần Factory Method nếu chỉ có một implementation cố định, việc tạo đối tượng đơn giản và không có biến thể tạo cần mở rộng. Khi đó, client có thể khởi tạo concrete implementor tại composition root rồi truyền vào Bridge. Mẫu thiết kế nên phản ánh một điểm biến thiên thực tế.

## Factory Method khác Simple Factory và Abstract Factory

Các tên gọi dễ bị dùng lẫn. Hãy phân biệt ý định:

| Cách tạo | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Khởi tạo trực tiếp | Composition root gọi `new Television()` rồi inject `Device`. | Một hoặc vài implementation cố định, không cần cơ chế tạo có thể mở rộng. |
| Simple Factory | Một lớp có điều kiện hoặc registry chọn concrete class theo tham số. | Có một điểm chọn tập trung, nhưng không cần cây Creator kế thừa. |
| Factory Method | Creator định nghĩa phương thức tạo sản phẩm; concrete creator ghi đè để chọn loại sản phẩm. | Các biến thể tạo cần được mở rộng qua các creator. |
| Abstract Factory | Một factory tạo cả họ sản phẩm liên quan có thể dùng cùng nhau. | Cần tạo nhiều sản phẩm phối hợp, ví dụ thiết bị, giao diện và bộ giao thức theo cùng nhà cung cấp. |

Trong ví dụ, `DeviceCreator.createDevice()` là Factory Method vì concrete creator ghi đè phương thức để tạo `Device` cụ thể. Nếu thay bằng `DeviceFactory.create(String type)` với `switch` theo chuỗi, đó là Simple Factory theo cách gọi thông dụng, không phải cấu trúc Factory Method kinh điển.

## Kiểm thử hai mẫu riêng và khi kết hợp

Kiểm thử cần xác nhận cả việc tạo đúng implementor lẫn việc abstraction sử dụng implementor qua hợp đồng.

**Kiểm thử Factory Method:**

- `TelevisionCreator.create()` trả về một đối tượng thực hiện `Device` với hành vi của TV.
- `RadioCreator.create()` trả về một đối tượng thực hiện `Device` với giới hạn âm lượng của Radio.
- Creator không trả về `null`.
- Mỗi lần gọi tạo một instance mới nếu hợp đồng factory quy định scope prototype như ví dụ.

**Kiểm thử Bridge:**

- `BasicRemote` và `AdvancedRemote` hoạt động với mọi `Device` tương thích.
- Remote gọi đúng thao tác qua interface và không ép kiểu sang `Television` hoặc `Radio`.
- Các chính sách mute, volume và power vẫn thuộc abstraction.

**Kiểm thử kết hợp:**

- Dùng creator tạo implementor, truyền implementor vào nhiều loại remote và xác nhận các tổ hợp hợp lệ hoạt động.
- Thay concrete creator bằng creator tạo `FakeDevice`; các kiểm thử remote không cần thay đổi.
- Xác nhận lỗi khởi tạo từ creator được truyền lên composition root theo hợp đồng, không bị che giấu bằng một implementor giả.

Ví dụ kiểm thử có thể xác nhận factory và Bridge riêng biệt:

```java
DeviceCreator creator = new TelevisionCreator();
Device device = creator.create();
AdvancedRemote remote = new AdvancedRemote(device);

remote.togglePower();
remote.volumeUp();
```

Client chỉ cần biết kiểu `Device` và `AdvancedRemote`. Nếu dùng mock hoặc fake, có thể xác nhận `togglePower()` gọi `isPoweredOn()` rồi `powerOn()` mà không tạo một TV thật.

## Vòng đời và phạm vi của implementation được tạo

Factory Method quyết định cách tạo đối tượng, nhưng không tự động giải quyết quyền sở hữu tài nguyên. Cần xác định rõ:

- Mỗi lần gọi factory method tạo instance mới hay trả về instance dùng chung.
- Ai đóng implementation nếu nó giữ socket, file, session hoặc tài nguyên native.
- Remote sở hữu implementation hay chỉ mượn nó.
- Nếu nhiều remote dùng chung một implementation, ai quản lý vòng đời và an toàn đa luồng.

Ví dụ Java ở trên tạo instance mới mỗi lần gọi `create()`, và `Device` không giữ tài nguyên cần đóng. Với backend thực tế, có thể dùng `AutoCloseable`, một lifecycle manager hoặc dependency injection container. Không để mỗi remote tự đóng một implementation dùng chung.

Nếu creator trả về singleton hoặc pooled resource, phải ghi rõ hợp đồng đó. Một lời gọi `create()` không có nghĩa bắt buộc phải trả instance mới; tên và tài liệu của factory cần làm rõ phạm vi chia sẻ.

## Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Factory trả về concrete class thay vì `Device` | Client và abstraction vẫn phụ thuộc implementation cụ thể | Khai báo kiểu trả về bằng implementor interface. |
| Remote tự gọi `new Television()` | Quyết định backend lan vào abstraction | Tạo implementation ở creator hoặc composition root rồi inject. |
| Tạo một creator cho từng cặp remote–device | Số creator tăng theo tích hai chiều | Creator chỉ tạo implementor; refined abstraction được chọn độc lập. |
| Đưa logic mute hoặc toggle vào creator | Creator trộn trách nhiệm tạo đối tượng với chính sách điều khiển | Giữ hành vi trong Bridge abstraction. |
| Dùng Factory Method khi chỉ có một implementation cố định | Tạo thêm lớp creator mà không có điểm biến thiên thực tế | Khởi tạo trực tiếp tại composition root. |
| Nhầm Factory Method với Simple Factory | Không rõ nơi mở rộng lựa chọn tạo | Xác định có cần concrete creator ghi đè factory method hay chỉ cần một điểm chọn. |
| Không quy định scope và ownership | Rò rỉ hoặc đóng nhầm implementation được chia sẻ | Tài liệu hóa instance lifecycle và chỉ định owner. |

## Quy trình kết hợp Bridge và Factory Method

1. **Xác định hai chiều Bridge.** Liệt kê refined abstraction và concrete implementor cần hỗ trợ.
2. **Ổn định implementor contract.** Đưa vào interface những thao tác nền tảng mà abstraction thực sự cần.
3. **Tạo abstraction bằng composition.** Constructor nhận implementor qua interface và không tự tạo concrete class.
4. **Xác định biến thể khởi tạo.** Nếu việc chọn concrete implementor thay đổi theo môi trường hoặc sản phẩm, thêm Factory Method.
5. **Định nghĩa Creator.** Khai báo factory method trả về `Implementor`, không trả về một concrete implementor cụ thể.
6. **Tạo ConcreteCreator.** Mỗi creator quyết định loại implementor cần tạo.
7. **Nối ở composition root.** Client lấy implementor từ creator rồi truyền vào refined abstraction.
8. **Kiểm thử riêng và kết hợp.** Kiểm thử quy tắc tạo, hành vi Bridge, các tổ hợp hợp lệ và vòng đời tài nguyên.

## Checklist hoàn tất

- [ ] `Implementor` là interface ổn định được dùng bởi Bridge.
- [ ] Factory Method trả về kiểu `Implementor`.
- [ ] Concrete creator là nơi quyết định concrete implementor.
- [ ] Abstraction nhận implementor qua constructor hoặc cơ chế injection rõ ràng.
- [ ] Remote không tạo concrete backend và không kiểm tra loại concrete implementor.
- [ ] Không có creator riêng cho từng cặp abstraction–implementation.
- [ ] Chính sách điều khiển vẫn ở abstraction; chi tiết thiết bị vẫn ở concrete implementor.
- [ ] Scope, ownership và lỗi khởi tạo được quy định.
- [ ] Có kiểm thử cho creator, Bridge và các tổ hợp được hỗ trợ.

Bridge tách cấu trúc và hành vi của hai chiều biến thể; Factory Method cung cấp điểm mở rộng để tạo implementor phù hợp. Khi factory trả về interface và abstraction nhận đối tượng đó qua composition, client có thể chọn backend mà không làm rò rỉ concrete class vào logic điều khiển, đồng thời tránh tạo lớp riêng cho từng tổ hợp remote–device.
