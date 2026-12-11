# Ý định của Bridge: tách abstraction và implementation thành hai chiều biến thể độc lập

Bridge là mẫu thiết kế cấu trúc giúp tách **abstraction** (phần mô tả chức năng ở mức cao) khỏi **implementation** (phần thực hiện các thao tác ở mức thấp), để hai phần có thể thay đổi và mở rộng độc lập. Bridge tạo liên kết giữa chúng bằng **composition**: abstraction giữ một tham chiếu đến một interface implementation và ủy quyền các thao tác phù hợp cho đối tượng đó.

Trong nhóm Structural Design Patterns, Bridge giải quyết một vấn đề thường xuất hiện khi kế thừa được dùng để biểu diễn đồng thời nhiều chiều biến thể. Khi số loại abstraction và số cách triển khai cùng tăng, số lớp kết hợp có thể tăng theo tích của hai chiều. Bridge tách chúng thành hai hệ phân cấp riêng, giảm phụ thuộc và giúp thêm biến thể mà không phải tạo lớp cho mọi tổ hợp.

## Vấn đề: một hệ phân cấp phải gánh hai chiều biến thể

Giả sử ứng dụng có các bộ điều khiển thiết bị. Một chiều là **loại bộ điều khiển**: cơ bản, nâng cao, điều khiển bằng giọng nói. Chiều còn lại là **thiết bị được điều khiển**: TV, radio, máy chiếu. Mỗi loại bộ điều khiển có thể hoạt động với mỗi loại thiết bị.

Nếu mô hình hóa từng tổ hợp bằng kế thừa, ta có thể tạo các lớp như `BasicRemoteForTv`, `AdvancedRemoteForTv`, `BasicRemoteForRadio`, `AdvancedRemoteForRadio` và tiếp tục bổ sung lớp khi có thiết bị hoặc bộ điều khiển mới. Với `m` loại bộ điều khiển và `n` loại thiết bị, cách tổ chức này có thể dẫn đến khoảng `m × n` lớp kết hợp. Khi thêm một thiết bị, nhiều lớp điều khiển cũ phải được mở rộng hoặc sao chép; khi thêm một loại điều khiển, ta lại phải tạo biến thể cho từng thiết bị.

Vấn đề không nằm ở việc kế thừa luôn xấu. Vấn đề là hai chiều thay đổi độc lập đang bị buộc vào cùng một trục kế thừa. Một thay đổi ở chiều này làm lan rộng số lớp và phạm vi cần bảo trì ở chiều kia.

## Ý định và cấu trúc của Bridge

Bridge tách hai chiều thành hai hệ phân cấp có thể phát triển riêng:

- **Abstraction** định nghĩa giao diện chức năng mà phía sử dụng cần, đồng thời giữ một tham chiếu đến `Implementor`.
- **Refined Abstraction** mở rộng chức năng của abstraction mà không cần biết implementation cụ thể.
- **Implementor** khai báo các thao tác nền tảng mà abstraction cần ủy quyền.
- **Concrete Implementor** cung cấp cách thực hiện các thao tác đó cho từng nền tảng, thiết bị hoặc cơ chế cụ thể.

```mermaid
classDiagram
    direction LR
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +extendedOperation()
    }
    class Implementor {
        <<interface>>
        +operationImpl()
    }
    class ConcreteImplementorA {
        +operationImpl()
    }
    class ConcreteImplementorB {
        +operationImpl()
    }
    Abstraction <|-- RefinedAbstraction
    Abstraction *-- Implementor : composition / ủy quyền
    Implementor <|.. ConcreteImplementorA
    Implementor <|.. ConcreteImplementorB
```

Hai mối quan hệ cần được phân biệt:

1. `RefinedAbstraction` kế thừa `Abstraction` để bổ sung hoặc điều chỉnh chức năng mức cao.
2. `Abstraction` kết hợp với `Implementor` để sử dụng một cách triển khai. Quan hệ này là composition, không phải kế thừa.

Từ đó, có thể thêm một `RefinedAbstraction` mới mà không tạo thêm `ConcreteImplementor`, hoặc thêm một `ConcreteImplementor` mới mà không sửa các abstraction hiện có, miễn là chúng cùng tuân theo hợp đồng `Implementor`.

Từ “abstraction” trong tên mẫu không có nghĩa bắt buộc lớp Java phải khai báo bằng từ khóa `abstract`. Nó chỉ phần API hoặc khái niệm ở mức cao mà client làm việc cùng. Tương tự, “implementation” là hợp đồng thao tác nền tảng và các lớp hiện thực nó, không nhất thiết chỉ là chi tiết hệ điều hành.

## Ví dụ Java: bộ điều khiển và thiết bị

Ta tiếp tục dùng hai chiều biến thể: bộ điều khiển cơ bản/nâng cao và thiết bị TV/radio. Bộ điều khiển cung cấp thao tác mức cao như bật tắt, tăng âm lượng, chuyển kênh. Mỗi thiết bị tự quyết định cách thực hiện các thao tác nền tảng.

Trong ví dụ này, `Device` là `Implementor`; `Tv` và `Radio` là `Concrete Implementor`; `RemoteControl` là `Abstraction`; `AdvancedRemoteControl` là `Refined Abstraction`.

```java
import java.util.Objects;

// Implementor: hợp đồng thao tác mà bộ điều khiển cần.
interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();
    int getVolume();
    void setVolume(int volume);
    int getChannel();
    void setChannel(int channel);
}

// Concrete Implementor A.
class Tv implements Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("TV: bật nguồn");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("TV: tắt nguồn");
    }

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: âm lượng = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("TV: kênh = " + this.channel);
    }
}

// Concrete Implementor B.
class Radio implements Device {
    private boolean enabled;
    private int volume = 10;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("Radio: bật nguồn");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("Radio: tắt nguồn");
    }

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("Radio: âm lượng = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("Radio: kênh = " + this.channel);
    }
}

// Abstraction: giữ một Device và ủy quyền thao tác nền tảng cho nó.
class RemoteControl {
    private Device device;

    public RemoteControl(Device device) {
        connectTo(device);
    }

    // Có thể thay implementation khi ứng dụng cần đổi thiết bị đang điều khiển.
    public void connectTo(Device device) {
        this.device = Objects.requireNonNull(device, "device must not be null");
    }

    public void togglePower() {
        if (device.isEnabled()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    public void volumeDown() {
        device.setVolume(device.getVolume() - 10);
    }

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    protected Device device() {
        return device;
    }
}

// Refined Abstraction: bổ sung chức năng mức cao, không phụ thuộc vào TV hay radio.
class AdvancedRemoteControl extends RemoteControl {
    public AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        Device tv = new Tv();
        Device radio = new Radio();

        AdvancedRemoteControl remote = new AdvancedRemoteControl(tv);
        remote.togglePower();
        remote.volumeUp();
        remote.channelUp();

        // Giữ nguyên abstraction, thay đối tượng implementation được kết nối.
        remote.connectTo(radio);
        remote.togglePower();
        remote.mute();
    }
}
```

Kết quả minh họa:

```text
TV: bật nguồn
TV: âm lượng = 30
TV: kênh = 2
Radio: bật nguồn
Radio: âm lượng = 0
```

Điểm quan trọng là `RemoteControl` không gọi `new Tv()` hoặc `new Radio()`, cũng không kiểm tra kiểu bằng `instanceof`. Nó chỉ biết interface `Device`. Vì vậy, cùng một đối tượng `AdvancedRemoteControl` có thể làm việc với TV rồi chuyển sang radio bằng `connectTo`. Việc đổi implementation không làm thay đổi API mà client đang gọi.

Phương thức `connectTo` trong ví dụ cho thấy khả năng thay implementation khi chạy. Bridge không bắt buộc phải cho phép thay đổi tham chiếu sau khi khởi tạo. Nếu ứng dụng chỉ cần chọn implementation một lần, có thể giữ trường `device` là `final` và chỉ truyền đối tượng qua constructor. Dù chọn cách nào, abstraction vẫn phụ thuộc vào interface thay vì lớp cụ thể.

## Refactor từ kế thừa sang Bridge

Khi gặp một hệ thống có nhiều lớp kiểu `BasicRemoteForTv`, `AdvancedRemoteForTv`, `BasicRemoteForRadio`, hãy kiểm tra xem tên lớp có đang ghép hai chiều biến thể vào cùng một kiểu hay không. Có thể refactor theo trình tự sau:

1. **Liệt kê các chiều thay đổi độc lập.** Trong ví dụ, một chiều là chức năng bộ điều khiển; chiều kia là loại thiết bị. Đừng tách những khác biệt vốn luôn thay đổi cùng nhau chỉ để áp dụng mẫu.
2. **Xác định thao tác nền tảng tối thiểu.** Từ những gì abstraction đang làm với các lớp con, rút ra một interface như `Device`. Chỉ đưa vào hợp đồng các thao tác mà abstraction thực sự cần.
3. **Tạo các Concrete Implementor.** Cho mỗi thiết bị hiện thực interface. Chuyển phần mã phụ thuộc vào thiết bị cụ thể vào đúng lớp thiết bị đó.
4. **Đưa tham chiếu Implementor vào Abstraction.** Thay các lời gọi trực tiếp hoặc nhánh điều kiện theo từng thiết bị bằng lời gọi qua interface. Truyền đối tượng qua constructor để dependency rõ ràng.
5. **Giữ các biến thể mức cao trong hệ phân cấp Abstraction.** Chuyển phần mở rộng như `mute()` vào `AdvancedRemoteControl`; lớp này sử dụng hợp đồng chung thay vì tạo phiên bản riêng cho từng thiết bị.
6. **Kiểm tra các tổ hợp cần hỗ trợ.** Tạo từng loại bộ điều khiển với từng loại thiết bị phù hợp. Nếu một thao tác không có ý nghĩa trên một thiết bị, cần xem lại ranh giới interface hoặc mô hình capability thay vì thêm kiểm tra kiểu rải rác.

Sau refactor, số lớp thường gần với tổng số loại abstraction và số loại implementation, thay vì phải tạo lớp cho từng cặp. Ví dụ có ba loại bộ điều khiển và bốn loại thiết bị thì ta có thể duy trì ba biến thể abstraction cùng bốn concrete implementor. Con số thực tế còn tùy các yêu cầu đặc thù của từng tổ hợp, nhưng hai chiều đã có chỗ mở rộng riêng.

## Phân biệt Bridge với Adapter và Strategy

Ba mẫu này có thể cùng sử dụng composition và ủy quyền, nhưng giải quyết những mục tiêu khác nhau.

| Mẫu | Câu hỏi chính | Mục tiêu | Ví dụ |
|---|---|---|---|
| **Bridge** | Làm sao để hai chiều biến thể phát triển độc lập? | Tách abstraction khỏi implementation thành hai hệ phân cấp liên kết qua interface. | Một API điều khiển dùng được với nhiều thiết bị; loại API và loại thiết bị có thể mở rộng riêng. |
| **Adapter** | Làm sao dùng một lớp có interface không tương thích với interface client mong đợi? | Chuyển đổi interface hiện có sang interface mà client cần. | Bọc thư viện thiết bị cũ có phương thức `startDevice()` để nó đáp ứng interface `Device` có `powerOn()`. |
| **Strategy** | Làm sao thay đổi một thuật toán hoặc chính sách có thể hoán đổi? | Đóng gói các thuật toán cùng hợp đồng và cho context chọn một chiến lược. | `ShippingCalculator` dùng `StandardShipping`, `ExpressShipping` hoặc `FreeShipping`. |

### Bridge và Adapter

Adapter thường xuất hiện khi đã có một lớp hoặc thư viện hữu ích nhưng interface của nó không khớp với code đang sử dụng. Adapter đứng giữa để chuyển lời gọi hoặc dữ liệu từ interface này sang interface kia. Bridge thường được thiết kế ngay trong cấu trúc của hệ thống để hai chiều abstraction và implementation có thể thay đổi độc lập từ đầu.

Ví dụ, nếu `LegacyRadio` chỉ có `turnOnReceiver()` và `setFrequency()`, một `LegacyRadioAdapter` có thể chuyển các thao tác đó sang `Device`. Adapter giải quyết sự không tương thích của `LegacyRadio`; Bridge là cấu trúc `RemoteControl` kết hợp với `Device` để nhiều loại điều khiển và thiết bị cùng phát triển.

### Bridge và Strategy

Strategy cũng thường dùng composition: một context giữ tham chiếu đến interface chiến lược và ủy quyền một thuật toán. Điểm tập trung của Strategy là lựa chọn giữa các cách thực hiện một hành vi, chẳng hạn các chính sách tính phí vận chuyển. Bridge tập trung vào việc tách hai hệ phân cấp có vòng đời thay đổi riêng: abstraction ở một phía và implementation ở phía kia.

Trong ví dụ bộ điều khiển, nếu chỉ có một `RemoteControl` cố định và ta muốn thay thuật toán điều chỉnh âm lượng giữa `LinearVolumePolicy` và `AdaptiveVolumePolicy`, đó là tình huống gần với Strategy. Nếu ta cần nhiều loại bộ điều khiển đồng thời hỗ trợ nhiều loại thiết bị, hai chiều cùng mở rộng độc lập, Bridge là cách nhìn phù hợp hơn. Một hệ thống vẫn có thể dùng Strategy bên trong một phía của Bridge nếu mỗi mẫu giải quyết một phần vấn đề riêng.

## Khi nào nên dùng Bridge?

Bridge phù hợp khi:

- Có ít nhất hai chiều biến thể thực sự độc lập và cả hai dự kiến sẽ tiếp tục mở rộng.
- Kế thừa đang tạo ra nhiều lớp chỉ khác nhau bởi một tổ hợp giữa hai chiều.
- Muốn thay đổi implementation mà client vẫn dùng cùng abstraction.
- Muốn tách API nghiệp vụ khỏi chi tiết nền tảng, nhà cung cấp, giao thức hoặc cơ chế lưu trữ.

Một số ví dụ thường gặp là API đồ họa chạy trên nhiều renderer, thông báo gửi qua nhiều kênh, hoặc lớp dịch vụ làm việc với nhiều backend lưu trữ. Trong các trường hợp đó, abstraction mô tả điều client cần; implementation cung cấp cách thực hiện trên từng nền tảng hoặc dịch vụ.

Bridge có thể chưa cần thiết nếu chỉ có một implementation ổn định, chỉ có một chiều biến thể, hoặc các biến thể luôn gắn chặt với nhau. Thêm interface, lớp và một tầng ủy quyền cũng làm hệ thống phức tạp hơn. Hãy dùng mẫu khi lợi ích từ việc tách hai chiều lớn hơn chi phí cấu trúc bổ sung.

## Những lỗi thiết kế cần tránh

- **Abstraction tự khởi tạo lớp cụ thể.** Nếu `RemoteControl` tự tạo `Tv`, nó lại phụ thuộc vào implementation cụ thể. Hãy nhận interface qua constructor hoặc một điểm lắp ghép có chủ đích.
- **Dùng `instanceof` để chọn implementation.** Các nhánh `if (device instanceof Tv)` khiến abstraction biết quá nhiều về concrete implementor và làm việc thêm thiết bị trở nên khó khăn.
- **Đưa mọi chi tiết vào Implementor.** Interface nên biểu diễn đúng các thao tác nền tảng abstraction cần. Một hợp đồng quá rộng buộc các implementation hỗ trợ những thao tác vô nghĩa; một hợp đồng quá hẹp khiến abstraction phải truy cập chi tiết cụ thể.
- **Tạo lớp cho từng cặp biến thể.** Nếu vẫn có `AdvancedRemoteForTv` và `AdvancedRemoteForRadio` chỉ để kết hợp hai chiều, việc tách Bridge chưa đạt mục tiêu.
- **Nhầm Bridge với yêu cầu phải đổi implementation lúc chạy.** Khả năng thay tham chiếu là một lựa chọn. Giá trị cốt lõi của mẫu là hai hệ phân cấp có thể thay đổi độc lập, kể cả khi implementation được chọn một lần lúc khởi tạo.

Khi đọc hoặc thiết kế một cấu trúc Bridge, hãy tự kiểm tra: abstraction đang giữ interface nào, concrete implementor nào hiện thực interface đó, và liệu có thể thêm một biến thể ở mỗi phía mà không phải sửa hoặc nhân bản lớp ở phía còn lại hay không. Nếu câu trả lời rõ ràng, ranh giới giữa hai chiều đã được đặt đúng chỗ.
