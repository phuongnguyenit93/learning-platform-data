# Abstraction: cung cấp API cấp cao và giữ tham chiếu đến Implementor

## Vai trò của Abstraction trong Bridge

Trong mẫu Bridge, **Abstraction** là phía cung cấp giao diện mà client sử dụng để yêu cầu một công việc ở mức nghiệp vụ. Nó giữ một tham chiếu đến **Implementor** và ủy quyền những thao tác phụ thuộc vào cách thực hiện cho đối tượng đó.

Ví dụ, client muốn bật thiết bị và tăng âm lượng. Client nên gọi `turnOn()` và `volumeUp()` trên một điều khiển từ xa. Nó không cần biết thiết bị là TV hay radio, cũng không cần biết mỗi thiết bị gửi lệnh đến phần cứng theo cách nào. `RemoteControl` đóng vai trò Abstraction; một đối tượng `Device` được giữ bên trong sẽ thực hiện các thao tác cụ thể.

Abstraction có ba trách nhiệm chính:

1. **Cung cấp API cấp cao:** đặt tên và tổ chức các thao tác theo nhu cầu của client, chẳng hạn `turnOn()`, `turnOff()` hoặc `volumeUp()`.
2. **Giữ tham chiếu đến Implementor:** phụ thuộc vào hợp đồng chung, thường là một interface, thay vì gắn chặt với một lớp triển khai cụ thể.
3. **Điều phối và ủy quyền:** xử lý quy tắc thuộc về abstraction, sau đó gọi Implementor để thực hiện phần việc kỹ thuật.

Abstraction không nhất thiết phải là một lớp có từ khóa `abstract` trong Java. Đây là tên một vai trò trong cấu trúc mẫu thiết kế. Nó có thể là lớp cụ thể; các lớp con mở rộng API của nó được gọi là **Refined Abstraction**.

## Vị trí của Abstraction trong cấu trúc

Bridge có hai phía biến thể. Phía Abstraction biểu diễn API và các mở rộng nghiệp vụ. Phía Implementor biểu diễn hợp đồng cho cách thực hiện. Hai phía liên kết bằng một tham chiếu composition.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +turnOn()
        +turnOff()
        +volumeUp()
        +volumeDown()
    }
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isOn()
        +getVolume()
        +setVolume(value)
    }
    class Tv
    class Radio

    RemoteControl <|-- AdvancedRemote
    RemoteControl --> Device : giữ tham chiếu và ủy quyền
    Device <|.. Tv
    Device <|.. Radio
```

| Thành phần | Trách nhiệm |
|---|---|
| Abstraction (`RemoteControl`) | Cung cấp API điều khiển chung và giữ một `Device`. |
| Refined Abstraction (`AdvancedRemote`) | Mở rộng API cấp cao, ví dụ thêm thao tác tắt tiếng. |
| Implementor (`Device`) | Khai báo hợp đồng thao tác mà Abstraction cần. |
| Concrete Implementor (`Tv`, `Radio`) | Thực hiện hợp đồng theo đặc điểm của từng thiết bị. |

Điểm quan trọng là `RemoteControl` tham chiếu đến `Device`, không tham chiếu trực tiếp đến `Tv` hoặc `Radio`. Vì vậy, cùng một API có thể điều khiển nhiều loại thiết bị tương thích.

## Luồng cộng tác khi client gọi Abstraction

Khi client gọi một thao tác, lời gọi đi qua Abstraction trước. Abstraction có thể áp dụng quy tắc chung rồi chuyển tiếp công việc đến Implementor.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as RemoteControl (Abstraction)
    participant I as Device (Implementor)
    participant D as Tv hoặc Radio

    C->>A: volumeUp()
    A->>I: getVolume()
    I->>D: đọc mức âm lượng
    D-->>I: mức âm lượng hiện tại
    I-->>A: giá trị hiện tại
    A->>I: setVolume(giá trị mới)
    I->>D: cập nhật âm lượng
    D-->>I: hoàn tất
    I-->>A: hoàn tất
    A-->>C: kết thúc lời gọi
```

Client chỉ biết API cấp cao. Abstraction biết hợp đồng Implementor. Concrete Implementor biết chi tiết của thiết bị. Mỗi đối tượng tập trung vào phần trách nhiệm của mình.

## Ví dụ Java: điều khiển TV và radio

Ví dụ sau đặt các kiểu trong một lớp bao ngoài để có thể biên dịch thành một tệp `BridgeAbstractionDemo.java`. `Device` là Implementor; `Tv` và `Radio` là hai Concrete Implementor. `RemoteControl` là Abstraction và `AdvancedRemote` là Refined Abstraction.

```java
import java.util.Objects;

public class BridgeAbstractionDemo {
    // Implementor: hợp đồng thao tác mà điều khiển từ xa cần.
    interface Device {
        void powerOn();
        void powerOff();
        boolean isOn();
        int getVolume();
        void setVolume(int volume);
    }

    // Concrete Implementor thứ nhất.
    static final class Tv implements Device {
        private boolean on;
        private int volume = 20;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("TV: da bat");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("TV: da tat");
        }

        @Override
        public boolean isOn() {
            return on;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int volume) {
            this.volume = volume;
            System.out.println("TV: am luong = " + volume);
        }
    }

    // Concrete Implementor thứ hai.
    static final class Radio implements Device {
        private boolean on;
        private int volume = 10;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("Radio: da bat");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("Radio: da tat");
        }

        @Override
        public boolean isOn() {
            return on;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int volume) {
            this.volume = volume;
            System.out.println("Radio: am luong = " + volume);
        }
    }

    // Abstraction: API cấp cao, có tham chiếu đến Implementor.
    static class RemoteControl {
        private final Device device;

        RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device khong duoc null");
        }

        public void turnOn() {
            device.powerOn();
        }

        public void turnOff() {
            device.powerOff();
        }

        public void volumeUp() {
            changeVolume(10);
        }

        public void volumeDown() {
            changeVolume(-10);
        }

        protected void setVolume(int volume) {
            if (!device.isOn()) {
                System.out.println("Hay bat thiet bi truoc khi doi am luong");
                return;
            }

            int boundedVolume = Math.max(0, Math.min(100, volume));
            device.setVolume(boundedVolume);
        }

        private void changeVolume(int delta) {
            setVolume(device.getVolume() + delta);
        }
    }

    // Refined Abstraction: bổ sung một thao tác cấp cao.
    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            setVolume(0);
        }
    }

    public static void main(String[] args) {
        RemoteControl tvRemote = new RemoteControl(new Tv());
        tvRemote.turnOn();
        tvRemote.volumeUp();

        AdvancedRemote radioRemote = new AdvancedRemote(new Radio());
        radioRemote.turnOn();
        radioRemote.volumeUp();
        radioRemote.mute();
        radioRemote.turnOff();
    }
}
```

Trong mã trên, API `turnOn()`, `turnOff()` và `volumeUp()` không thay đổi theo loại thiết bị. `RemoteControl` đọc mức âm lượng hiện tại qua `Device`, áp dụng bước tăng và giới hạn giá trị trong khoảng từ 0 đến 100, rồi yêu cầu Implementor cập nhật. Quy tắc điều phối này thuộc về Abstraction; cách TV hoặc radio thực hiện `setVolume()` thuộc về Concrete Implementor.

`AdvancedRemote` mở rộng API bằng `mute()`. Nó dùng lại tham chiếu `Device` và phương thức `setVolume()` được kế thừa. Không cần tạo `AdvancedTvRemote` và `AdvancedRadioRemote` chỉ để kết hợp hai chiều biến thể.

## Vì sao Abstraction giữ interface thay vì lớp cụ thể?

Nếu `RemoteControl` giữ trường kiểu `Tv`, nó sẽ không thể điều khiển `Radio` qua cùng hợp đồng. Nếu nó giữ trường kiểu `Radio`, vấn đề tương tự xuất hiện theo chiều ngược lại. Việc phụ thuộc vào `Device` cho phép Abstraction làm việc với bất kỳ Concrete Implementor nào đáp ứng hợp đồng đó.

Thiết kế này cũng ngăn Abstraction phải rải các nhánh kiểm tra loại thiết bị:

```java
// Cách thiết kế dễ tạo phụ thuộc ngược vào lớp cụ thể:
if (device instanceof Tv) {
    // xử lý riêng cho TV
} else if (device instanceof Radio) {
    // xử lý riêng cho radio
}
```

Nếu mỗi lần thêm thiết bị mới lại phải sửa `RemoteControl` để nhận diện lớp cụ thể, hai phía chưa được tách độc lập. Hãy xem xét mở rộng hợp đồng `Device` nếu Abstraction thực sự cần một khả năng chung mới, hoặc để Concrete Implementor tự xử lý khác biệt bên trong phần hiện thực của nó.

## Khởi tạo và thay đổi Implementor

Constructor injection là cách đơn giản để ghép hai phía: nơi tạo đối tượng chọn Concrete Implementor, còn Abstraction chỉ nhận interface.

```java
RemoteControl remoteForTv = new RemoteControl(new Tv());
RemoteControl remoteForRadio = new RemoteControl(new Radio());
```

Hai đối tượng có cùng API nhưng ủy quyền đến các cách thực hiện khác nhau. Khi muốn chuyển sang thiết bị khác, client có thể tạo Abstraction mới với Concrete Implementor phù hợp. Cách này giữ tham chiếu ổn định trong suốt vòng đời của đối tượng và giúp việc kiểm thử dễ dự đoán.

Nếu yêu cầu nghiệp vụ đòi hỏi đổi Implementor trên chính một Abstraction đang tồn tại, có thể thiết kế một phương thức kết nối lại, ví dụ `connect(Device newDevice)`. Khi đó, tham chiếu không còn `final`; phương thức cần từ chối giá trị `null` và xác định rõ trạng thái điều khiển nào được giữ lại khi chuyển thiết bị. Không nên thêm khả năng thay đổi động chỉ vì Bridge có composition: hãy chọn vòng đời đối tượng phù hợp với yêu cầu thực tế.

## Ranh giới trách nhiệm cần giữ

| Nên đặt trong Abstraction | Nên đặt trong Concrete Implementor |
|---|---|
| API cấp cao mà client gọi. | Chi tiết giao tiếp với thiết bị, nền tảng hoặc nhà cung cấp. |
| Quy tắc điều phối chung giữa các thao tác. | Cách thực hiện từng thao tác theo hợp đồng. |
| Kiểm tra và duy trì bất biến thuộc nghiệp vụ chung. | Xử lý chi tiết kỹ thuật và lỗi riêng của cách triển khai. |
| Giữ tham chiếu đến interface Implementor. | Hiện thực interface đó. |

Một dấu hiệu thiết kế tốt là có thể thay `Tv` bằng `Radio` mà không phải sửa mã của `RemoteControl`. Ngược lại, nếu Abstraction chứa nhiều chi tiết như giao thức thiết bị, tên thư viện hoặc câu lệnh phần cứng cụ thể, cần xem xét chuyển các chi tiết ấy xuống Concrete Implementor.

## Kiểm thử Abstraction độc lập

Vì Abstraction phụ thuộc vào interface, có thể viết một Implementor giả (fake) để kiểm tra cách nó điều phối lời gọi mà không cần thiết bị thật. Ví dụ, một `FakeDevice` ghi nhận số lần `powerOn()` hoặc giá trị truyền vào `setVolume()`. Các kiểm thử có thể xác nhận:

- `turnOn()` gọi `powerOn()` đúng một lần.
- `volumeUp()` đọc mức hiện tại, tăng theo bước quy định và gọi `setVolume()` với giá trị đã giới hạn.
- `mute()` của `AdvancedRemote` yêu cầu mức âm lượng bằng 0.
- Khi thiết bị chưa bật, Abstraction áp dụng đúng quy tắc đã định nghĩa cho thao tác đổi âm lượng.

Nhờ kiểm thử qua interface, ta kiểm tra được logic cấp cao của Abstraction độc lập với cách TV hay radio thực hiện công việc.

## Những lỗi thiết kế thường gặp

- **Abstraction khởi tạo Concrete Implementor bên trong:** ví dụ tự gọi `new Tv()` trong constructor mặc định. Điều này khiến client khó chọn cách triển khai và làm giảm khả năng thay thế.
- **Abstraction tham chiếu lớp cụ thể:** một trường kiểu `Tv` hoặc `Radio` làm mất tính độc lập giữa hai phía.
- **Đưa chi tiết kỹ thuật lên API cấp cao:** nếu `RemoteControl` phải biết giao thức riêng của từng thiết bị, ranh giới trách nhiệm đã bị xóa nhòa.
- **Tạo Refined Abstraction cho mọi tổ hợp:** các lớp như `AdvancedTvRemote` và `AdvancedRadioRemote` tái tạo vấn đề bùng nổ lớp con mà Bridge cần giải quyết.
- **Đưa mọi logic vào Implementor:** Abstraction vẫn cần chịu trách nhiệm về quy tắc cấp cao chung; Implementor tập trung vào cách thực hiện hợp đồng.

## Ghi nhớ

Abstraction là điểm vào cấp cao của một phía trong Bridge. Nó định nghĩa các thao tác client cần, giữ tham chiếu đến interface Implementor và ủy quyền phần thực hiện tương ứng. Refined Abstraction có thể mở rộng API mà vẫn dùng cùng cơ chế kết nối. Khi Abstraction không phụ thuộc vào lớp triển khai cụ thể, ta có thể kết hợp và thay thế các Concrete Implementor mà không phải tạo một lớp cho từng tổ hợp biến thể.
