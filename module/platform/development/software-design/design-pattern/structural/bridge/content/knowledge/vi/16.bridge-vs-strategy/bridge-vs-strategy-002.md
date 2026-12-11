# Đối chiếu vai trò Abstraction và Implementor với Context và Strategy

Bridge và Strategy đều thường dùng composition: một đối tượng giữ tham chiếu đến một interface và ủy quyền công việc cho đối tượng được kết nối. Vì có cấu trúc nhìn qua khá giống nhau, hai mẫu dễ bị nhầm lẫn khi đọc mã Java. Điểm phân biệt nằm ở mục đích và số chiều biến thể mà thiết kế muốn tách.

Trong **Bridge**, `Abstraction` và `Implementor` là hai vai trò thuộc hai hệ phân cấp có thể phát triển độc lập. Abstraction cung cấp API cấp cao; Implementor định nghĩa các thao tác nền tảng mà API đó cần. Trong **Strategy**, `Context` sử dụng một `Strategy` để thay đổi thuật toán hoặc chính sách thực hiện một công việc. Strategy tập trung vào một họ thuật toán có thể thay thế.

Vì vậy, có thể thấy sự tương đồng về cách ủy quyền nhưng không nên coi `Abstraction` là một tên khác của `Context`, hoặc `Implementor` là một tên khác của `Strategy`. Hãy xác định mẫu theo vấn đề thiết kế mà các lớp đang giải quyết.

## 1. Điểm giống nhau: composition và ủy quyền

Cả hai mẫu thường có một đối tượng giữ tham chiếu đến interface:

- Abstraction giữ một Implementor và gọi các thao tác của nó.
- Context giữ một Strategy và gọi thuật toán được chọn.

Client có thể cung cấp implementation cụ thể khi tạo đối tượng. Nhờ vậy, lớp sử dụng interface không cần phụ thuộc trực tiếp vào từng lớp cụ thể.

Đây là điểm giống nhau ở mức cấu trúc. Một trường interface và một lời gọi ủy quyền chưa đủ để kết luận mã đang dùng Bridge hay Strategy. Cần xem interface đó biểu diễn điều gì, các biến thể nào đang được tách và chúng có thể phát triển độc lập ra sao.

## 2. Vai trò trong Bridge

Bridge tách hai chiều thay đổi:

| Vai trò | Trách nhiệm |
|---|---|
| **Abstraction** | Cung cấp API cấp cao mà client sử dụng; giữ tham chiếu đến Implementor và điều phối thao tác |
| **RefinedAbstraction** | Mở rộng hoặc chuyên biệt hóa API cấp cao của Abstraction |
| **Implementor** | Khai báo hợp đồng cho các thao tác nền tảng mà Abstraction cần |
| **ConcreteImplementor** | Thực hiện các thao tác nền tảng theo một thiết bị, nền tảng hoặc công nghệ cụ thể |

Sơ đồ quan hệ:

~~~mermaid
classDiagram
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction
    class Implementor {
        <<interface>>
        +operationImpl()
    }
    class ConcreteImplementorA
    class ConcreteImplementorB
    Abstraction *--> Implementor : composition
    RefinedAbstraction --|> Abstraction
    ConcreteImplementorA ..|> Implementor
    ConcreteImplementorB ..|> Implementor
~~~

Hai hệ phân cấp có lý do tồn tại riêng:

- Phía Abstraction thay đổi khi API cấp cao hoặc các biến thể chức năng thay đổi.
- Phía Implementor thay đổi khi có thiết bị, nền tảng hoặc cách thực hiện nền tảng mới.

Client có thể kết hợp một RefinedAbstraction với bất kỳ ConcreteImplementor nào tương thích với hợp đồng. Đó là khả năng kết hợp hai chiều mà Bridge muốn bảo vệ.

## 3. Vai trò trong Strategy

Strategy đóng gói một họ thuật toán có cùng mục đích nhưng có cách thực hiện khác nhau:

| Vai trò | Trách nhiệm |
|---|---|
| **Context** | Giữ Strategy và gọi thuật toán khi cần; cung cấp dữ liệu hoặc trạng thái cho thuật toán |
| **Strategy** | Khai báo hợp đồng chung cho một thuật toán hoặc chính sách |
| **ConcreteStrategy** | Cung cấp một cách tính toán hoặc quyết định cụ thể |

Sơ đồ quan hệ:

~~~mermaid
classDiagram
    class Context {
        -Strategy strategy
        +execute()
    }
    class Strategy {
        <<interface>>
        +algorithm()
    }
    class ConcreteStrategyA
    class ConcreteStrategyB
    Context *--> Strategy : composition
    ConcreteStrategyA ..|> Strategy
    ConcreteStrategyB ..|> Strategy
~~~

Context thường là nơi giữ dữ liệu hoặc điều phối luồng sử dụng thuật toán. Khi cần thay cách tính, client chọn một ConcreteStrategy khác. Mẫu này không yêu cầu một hệ phân cấp Context song song với các thuật toán.

Ví dụ, một `CheckoutContext` có thể dùng `NoDiscountStrategy`, `PercentageDiscountStrategy` hoặc `ThresholdDiscountStrategy`. Các chiến lược cùng trả lời một câu hỏi: khoản giảm giá được tính như thế nào?

## 4. So sánh vai trò tương ứng và điểm khác biệt

| Câu hỏi | Bridge | Strategy |
|---|---|---|
| Đối tượng giữ tham chiếu | Abstraction | Context |
| Interface được tham chiếu | Implementor | Strategy |
| Các lớp triển khai interface | ConcreteImplementor | ConcreteStrategy |
| Có hệ phân cấp cấp cao riêng? | Thường có Abstraction và RefinedAbstraction | Không phải cấu trúc cốt lõi của mẫu |
| Điều gì thay đổi? | Cả API cấp cao và cách thực hiện nền tảng | Thuật toán hoặc chính sách cho một công việc |
| Mục tiêu chính | Tách hai chiều biến thể để chúng phát triển độc lập | Đóng gói và thay thế một họ thuật toán |
| Client thường lựa chọn | Một biến thể Abstraction và một ConcreteImplementor | Context và ConcreteStrategy phù hợp |

Có thể dùng cách đối chiếu sau để ghi nhớ:

- `Abstraction` gần với `Context` ở chỗ đều là đối tượng sử dụng một interface qua composition.
- `Implementor` gần với `Strategy` ở chỗ đều là hợp đồng được một hoặc nhiều lớp cụ thể thực hiện.
- Nhưng **Implementor mô tả các thao tác nền tảng mà abstraction cần**, còn **Strategy mô tả một thuật toán hoặc chính sách có thể thay thế**.
- Bridge chủ động tách hai hệ phân cấp; Strategy chủ yếu tách một họ thuật toán khỏi Context.

Không nên dùng bảng vai trò như phép đổi tên một-một. Một interface có thể mang dáng vẻ giống Strategy nhưng nếu nó đại diện cho một chiều triển khai độc lập của một API cấp cao thì vai trò của nó trong thiết kế tổng thể là Implementor.

## 5. Ví dụ Bridge: remote điều khiển nhiều thiết bị

Giả sử ứng dụng có hai loại điều khiển và hai loại thiết bị. Điều khiển cơ bản cung cấp bật/tắt và tăng âm lượng; điều khiển nâng cao bổ sung tắt tiếng. TV và radio cùng thực hiện hợp đồng thiết bị.

~~~java
interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}

final class Tv implements Device {
    private boolean on;
    private int volume = 20;

    public void powerOn() { on = true; }
    public void powerOff() { on = false; }
    public boolean isOn() { return on; }
    public int getVolume() { return volume; }

    public void setVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException("volume out of range");
        }
        this.volume = volume;
    }
}

final class Radio implements Device {
    private boolean on;
    private int volume = 10;

    public void powerOn() { on = true; }
    public void powerOff() { on = false; }
    public boolean isOn() { return on; }
    public int getVolume() { return volume; }

    public void setVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException("volume out of range");
        }
        this.volume = volume;
    }
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    protected final void changeVolume(int delta) {
        int next = Math.max(0, Math.min(100, device.getVolume() + delta));
        device.setVolume(next);
    }

    protected final void muteDevice() {
        device.setVolume(0);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) { super(device); }

    public void volumeUp() {
        changeVolume(10);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) { super(device); }

    public void volumeUp() {
        changeVolume(5);
    }

    public void mute() {
        muteDevice();
    }
}

class BridgeExample {
    public static void main(String[] args) {
        RemoteControl basicForTv = new BasicRemote(new Tv());
        RemoteControl advancedForRadio = new AdvancedRemote(new Radio());

        basicForTv.pressPower();
        basicForTv.volumeUp();
        advancedForRadio.mute();
    }
}
~~~

Trong ví dụ:

- `RemoteControl` là Abstraction vì nó cung cấp hành vi điều khiển cấp cao và giữ tham chiếu `Device`.
- `BasicRemote` và `AdvancedRemote` là RefinedAbstraction vì chúng mở rộng cách điều khiển.
- `Device` là Implementor vì nó khai báo các thao tác nền tảng mà remote cần.
- `Tv` và `Radio` là ConcreteImplementor vì chúng thực hiện hợp đồng thiết bị.

Hai chiều có thể mở rộng riêng. Có thể thêm `VoiceRemote` mà không sửa `Tv` hoặc `Radio`; cũng có thể thêm `Projector` thực hiện `Device` mà không tạo `BasicRemoteForProjector` hay `AdvancedRemoteForProjector`.

Ma trận kết hợp:

| | TV | Radio |
|---|---|---|
| BasicRemote | BasicRemote + Tv | BasicRemote + Radio |
| AdvancedRemote | AdvancedRemote + Tv | AdvancedRemote + Radio |

Bridge giúp tránh phải tạo một lớp riêng cho mỗi ô trong ma trận.

## 6. Ví dụ Strategy: thay thuật toán giảm giá

Bây giờ xét một bài toán khác. Một quy trình thanh toán cần tính số tiền giảm giá. Quy tắc giảm giá có thể thay đổi theo chương trình bán hàng, nhưng Context vẫn thực hiện cùng một nhiệm vụ: tính tổng tiền phải trả.

~~~java
interface DiscountStrategy {
    double discountFor(double subtotal);
}

final class NoDiscountStrategy implements DiscountStrategy {
    @Override
    public double discountFor(double subtotal) {
        return 0;
    }
}

final class PercentageDiscountStrategy implements DiscountStrategy {
    private final double percentage;

    PercentageDiscountStrategy(double percentage) {
        if (percentage < 0 || percentage > 100) {
            throw new IllegalArgumentException("percentage out of range");
        }
        this.percentage = percentage;
    }

    @Override
    public double discountFor(double subtotal) {
        return subtotal * percentage / 100.0;
    }
}

final class ThresholdDiscountStrategy implements DiscountStrategy {
    private final double threshold;
    private final double discount;

    ThresholdDiscountStrategy(double threshold, double discount) {
        if (threshold < 0 || discount < 0) {
            throw new IllegalArgumentException("values must not be negative");
        }
        this.threshold = threshold;
        this.discount = discount;
    }

    @Override
    public double discountFor(double subtotal) {
        return subtotal >= threshold ? discount : 0;
    }
}

final class CheckoutContext {
    private final DiscountStrategy strategy;

    CheckoutContext(DiscountStrategy strategy) {
        this.strategy = java.util.Objects.requireNonNull(
                strategy, "strategy"
        );
    }

    public double totalAfterDiscount(double subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        double discount = strategy.discountFor(subtotal);
        if (discount < 0 || discount > subtotal) {
            throw new IllegalStateException("strategy returned invalid discount");
        }
        return subtotal - discount;
    }
}

class StrategyExample {
    public static void main(String[] args) {
        CheckoutContext regular =
                new CheckoutContext(new NoDiscountStrategy());
        CheckoutContext member =
                new CheckoutContext(new PercentageDiscountStrategy(10));
        CheckoutContext promotion =
                new CheckoutContext(new ThresholdDiscountStrategy(500, 50));

        System.out.println(regular.totalAfterDiscount(600));
        System.out.println(member.totalAfterDiscount(600));
        System.out.println(promotion.totalAfterDiscount(600));
    }
}
~~~

Trong ví dụ:

- `CheckoutContext` là Context vì nó điều phối phép tính tổng tiền và gọi chiến lược giảm giá.
- `DiscountStrategy` là Strategy vì nó khai báo thuật toán tính mức giảm.
- `NoDiscountStrategy`, `PercentageDiscountStrategy` và `ThresholdDiscountStrategy` là ConcreteStrategy.

Các chiến lược đều trả lời cùng một câu hỏi bằng các thuật toán khác nhau. Không có một hệ phân cấp `CheckoutContext` song song với các thuật toán. Thêm một thuật toán giảm giá mới chỉ cần thêm ConcreteStrategy tương thích.

## 7. Khi nào chọn Bridge, khi nào chọn Strategy?

Hãy dựa vào lý do thay đổi:

**Chọn Bridge khi có hai chiều biến thể độc lập.** Ví dụ, loại điều khiển có thể tăng trong khi danh sách thiết bị cũng tăng. Nếu ghép từng cặp bằng kế thừa, mỗi chiều mới buộc phải tạo nhiều lớp kết hợp. Bridge tạo hai hệ phân cấp riêng và nối chúng bằng composition.

**Chọn Strategy khi một hành vi có nhiều thuật toán thay thế.** Ví dụ, quy tắc giảm giá, cách sắp xếp, chính sách định tuyến hoặc thuật toán nén có thể thay đổi mà Context vẫn giữ cùng API và trách nhiệm.

Một số câu hỏi giúp quyết định:

| Câu hỏi | Nếu câu trả lời là có, hãy cân nhắc |
|---|---|
| Có nhiều biến thể của API cấp cao và nhiều cách thực hiện nền tảng, cả hai cần mở rộng riêng? | Bridge |
| Chỉ cần thay một thuật toán hoặc chính sách trong cùng một Context? | Strategy |
| Có đang tạo lớp cho từng tổ hợp của hai chiều? | Bridge |
| Client chỉ cần chọn một cách tính trong một họ thuật toán? | Strategy |
| Interface được ủy quyền đại diện cho thao tác nền tảng của một abstraction? | Bridge |
| Interface được ủy quyền đại diện cho một thuật toán có thể hoán đổi? | Strategy |

Đừng chọn mẫu chỉ vì nhìn thấy một trường interface. Hãy mô tả hai hoặc nhiều lý do thay đổi của hệ thống, rồi xác định chúng có tạo thành hai chiều độc lập hay một họ thuật toán.

## 8. Có thể kết hợp Bridge và Strategy không?

Có. Hai mẫu không loại trừ nhau vì chúng giải quyết các vấn đề ở hai mức khác nhau.

Ví dụ, một hệ thống thiết bị có thể dùng Bridge để tách loại remote khỏi loại thiết bị. Bên trong `AdvancedRemote`, ứng dụng có thể dùng một Strategy để quyết định bước thay đổi âm lượng:

- Bridge cho phép `AdvancedRemote` làm việc với TV, radio hoặc thiết bị khác qua `Device`.
- Strategy cho phép chọn cách thay đổi âm lượng theo bước cố định, theo chế độ ban đêm hoặc theo chính sách trợ năng.

Khi kết hợp, hãy đặt mỗi interface ở đúng trách nhiệm. `Device` vẫn mô tả thao tác thiết bị; `VolumeAdjustmentStrategy` chỉ mô tả thuật toán tính mức âm lượng mới. Đừng gộp hai interface thành một hợp đồng lớn chỉ vì cả hai đều được gọi từ remote.

Một dấu hiệu cho thấy hai mẫu đang được kết hợp đúng là có thể thay thiết bị mà không thay thuật toán âm lượng, và có thể thay thuật toán âm lượng mà không sửa lớp TV hoặc radio.

## 9. Những nhầm lẫn thường gặp

**Gọi mọi interface được ủy quyền là Strategy.** Interface có thể chỉ là hợp đồng nền tảng của Bridge. Hãy xem nó biểu diễn thuật toán hay một chiều triển khai riêng.

**Cho rằng Abstraction và Context giống hệt nhau.** Cả hai có thể giữ một tham chiếu và ủy quyền, nhưng Bridge còn có RefinedAbstraction và một chiều Implementor được thiết kế để phát triển độc lập.

**Cho rằng Implementor luôn là thuật toán.** Implementor có thể đại diện cho thiết bị, nền tảng đồ họa, hệ thống lưu trữ hoặc API cấp thấp. Nó không nhất thiết là một thuật toán được lựa chọn để thay đổi chính sách.

**Cho rằng Strategy luôn thay đổi lúc chạy.** Có thể chọn Strategy khi khởi tạo Context và giữ cố định trong suốt vòng đời. Khả năng thay đổi lúc chạy là lựa chọn triển khai, không phải điều kiện bắt buộc của mẫu.

**Dùng Bridge khi chỉ có một họ thuật toán.** Nếu chỉ cần thay cách tính và không có chiều abstraction thứ hai cần phát triển riêng, Strategy thường mô tả vấn đề trực tiếp hơn.

**Dùng Strategy để che giấu hai hệ phân cấp độc lập.** Nếu các biến thể cấp cao đang bị ghép vào từng backend, chỉ trích xuất một Strategy có thể chưa giải quyết được sự bùng nổ lớp kết hợp. Hãy xem xét Bridge.

## 10. Checklist nhận diện mẫu từ mã Java

Khi xem một thiết kế có composition và interface, hãy kiểm tra:

1. Đối tượng giữ tham chiếu là API cấp cao cần thao tác nền tảng, hay Context cần một thuật toán?
2. Interface được ủy quyền mô tả các thao tác của một nền tảng/thiết bị, hay một họ thuật toán có cùng mục đích?
3. Có hệ phân cấp Abstraction với các RefinedAbstraction cần phát triển riêng không?
4. Có nhiều ConcreteImplementor có thể kết hợp với mỗi RefinedAbstraction không?
5. Nếu thêm một implementation mới, có phải tạo lại mọi lớp cấp cao không?
6. Nếu thêm một biến thể cấp cao, có phải sửa các implementation không?
7. Nếu chỉ thay thuật toán, Context có thể giữ nguyên không?
8. Các interface có trách nhiệm riêng và không bị gộp thành một hợp đồng quá rộng không?

Nếu câu trả lời cho thấy hai chiều biến thể cần kết hợp độc lập, Bridge phù hợp. Nếu vấn đề chỉ là đóng gói và thay thế một thuật toán trong Context, Strategy phù hợp. Nếu cả hai nhu cầu cùng xuất hiện, có thể dùng Strategy bên trong một nhánh của Bridge và giữ ranh giới trách nhiệm riêng cho từng mẫu.
