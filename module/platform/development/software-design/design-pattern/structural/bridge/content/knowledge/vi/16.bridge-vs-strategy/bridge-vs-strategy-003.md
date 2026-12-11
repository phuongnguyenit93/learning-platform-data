# Phân tích ý định thiết kế khi cả hai mẫu đều dùng interface và delegation

Bridge và Strategy thường trông giống nhau trong mã Java: cả hai đều khai báo interface, giữ một tham chiếu đến interface đó và ủy quyền lời gọi cho đối tượng được tiêm vào. Chỉ nhìn thấy một field interface hoặc một lời gọi ủy quyền chưa đủ để kết luận mẫu thiết kế nào đang được dùng. Cần xem **điều gì đang biến đổi**, **ai sở hữu luồng nghiệp vụ** và **vì sao đối tượng được ủy quyền tồn tại**.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, Bridge tách một abstraction cấp cao khỏi cách thực thi cấp thấp để hai chiều có thể phát triển độc lập. Strategy đóng gói các thuật toán có thể thay thế cho cùng một công việc. Cả hai có thể dùng composition và delegation, nhưng ý định thiết kế khác nhau.

## Điểm giống nhau không đủ để phân loại

Hai mẫu thường có cấu trúc mã tối giản như sau:

~~~java
interface SomeBehavior {
    void execute();
}

final class Context {
    private final SomeBehavior behavior;

    Context(SomeBehavior behavior) {
        this.behavior = behavior;
    }

    void run() {
        behavior.execute();
    }
}
~~~

Đoạn mã trên chỉ cho biết **Context** ủy quyền cho một dependency. Nó chưa nói dependency đó đại diện cho:

- Một chiều triển khai độc lập của một abstraction lớn hơn, như thiết bị mà bộ điều khiển có thể điều khiển.
- Một thuật toán thay thế cho một bước cụ thể, như cách tính phí giao hàng.

Muốn phân biệt, hãy đọc tên miền, hợp đồng và các lý do khiến từng lớp phải thay đổi. Interface và delegation là kỹ thuật cấu trúc; Bridge và Strategy là cách tổ chức trách nhiệm để phục vụ những ý định khác nhau.

## Bridge: tách hai chiều biến thể độc lập

Hãy xét hệ thống điều khiển thiết bị. Ứng dụng có nhiều loại điều khiển và nhiều loại thiết bị:

- Loại điều khiển: cơ bản, nâng cao.
- Thiết bị: TV, radio.

Loại điều khiển quyết định người dùng có thể yêu cầu những thao tác nghiệp vụ nào. Thiết bị quyết định cách các thao tác đó được thực hiện trên phần cứng cụ thể. Cả hai chiều đều có thể phát triển riêng.

~~~mermaid
classDiagram
    class RemoteControl {
        -Device device
        +powerOn()
        +powerOff()
        +volumeUp()
    }
    class BasicRemote
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<interface>>
        +enable()
        +disable()
        +getVolume() int
        +setVolume(level)
    }
    class Television
    class Radio
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device : composition
    Device <|.. Television
    Device <|.. Radio
~~~

**RemoteControl** là abstraction. Nó điều phối thao tác điều khiển và giữ **Device** qua composition. **BasicRemote** và **AdvancedRemote** là refined abstraction. **Device** là implementor; **Television** và **Radio** là concrete implementor.

Mã Java rút gọn:

~~~java
interface Device {
    void enable();
    void disable();
    int getVolume();
    void setVolume(int level);
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    protected final Device device() {
        return device;
    }

    public final void powerOn() {
        device.enable();
    }

    public final void powerOff() {
        device.disable();
    }

    public final void volumeUp() {
        device.setVolume(device.getVolume() + 5);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}

final class Television implements Device {
    private int volume = 20;

    public void enable() { System.out.println("TV on"); }
    public void disable() { System.out.println("TV off"); }
    public int getVolume() { return volume; }
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}

final class Radio implements Device {
    private int volume = 30;

    public void enable() { System.out.println("Radio on"); }
    public void disable() { System.out.println("Radio off"); }
    public int getVolume() { return volume; }
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}
~~~

Tại composition root, có thể ghép các biến thể:

~~~java
Device tv = new Television();
Device radio = new Radio();

RemoteControl basicTvRemote = new BasicRemote(tv);
RemoteControl basicRadioRemote = new BasicRemote(radio);
AdvancedRemote advancedTvRemote = new AdvancedRemote(tv);
~~~

Các tổ hợp này không cần các lớp **BasicTvRemote**, **BasicRadioRemote** hay **AdvancedTvRemote**. Thêm một thiết bị mới chỉ cần một concrete implementor tương thích với **Device**; thêm một loại điều khiển mới chỉ cần một refined abstraction. Đây là lý do chính để dùng Bridge: tránh gắn hai chiều biến thể vào cùng một cây kế thừa và tránh tạo lớp cho từng tổ hợp.

## Strategy: thay thế thuật toán cho cùng một công việc

Xét một dịch vụ thanh toán đơn hàng cần tính phí giao hàng. Công việc của context luôn là tính phí, nhưng thuật toán có thể thay đổi theo lựa chọn của khách hàng hoặc chính sách hiện hành:

- Giao hàng tiêu chuẩn tính theo trọng lượng và khoảng cách.
- Giao hàng nhanh áp dụng hệ số và phụ phí.
- Giao hàng miễn phí trả về mức phí bằng không khi đơn hàng đủ điều kiện.

Ở đây ta không có hai hệ phân cấp nghiệp vụ cần phát triển độc lập. Ta có một context ổn định và một họ thuật toán thay thế nhau.

~~~mermaid
classDiagram
    class CheckoutService {
        -ShippingCostStrategy strategy
        +shippingCost(shipment) BigDecimal
    }
    class ShippingCostStrategy {
        <<interface>>
        +calculate(shipment) BigDecimal
    }
    class StandardShipping
    class ExpressShipping
    class FreeShipping
    CheckoutService o--> ShippingCostStrategy : delegates
    ShippingCostStrategy <|.. StandardShipping
    ShippingCostStrategy <|.. ExpressShipping
    ShippingCostStrategy <|.. FreeShipping
~~~

Ví dụ Java:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record Shipment(BigDecimal weightKg, BigDecimal distanceKm) {
    Shipment {
        Objects.requireNonNull(weightKg);
        Objects.requireNonNull(distanceKm);
        if (weightKg.signum() < 0 || distanceKm.signum() < 0) {
            throw new IllegalArgumentException(
                    "Weight and distance cannot be negative.");
        }
    }
}

interface ShippingCostStrategy {
    BigDecimal calculate(Shipment shipment);
}

final class StandardShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(Shipment shipment) {
        return shipment.weightKg()
                .multiply(new BigDecimal("2.00"))
                .add(shipment.distanceKm()
                        .multiply(new BigDecimal("0.50")));
    }
}

final class ExpressShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(Shipment shipment) {
        BigDecimal base = shipment.weightKg()
                .multiply(new BigDecimal("2.00"))
                .add(shipment.distanceKm()
                        .multiply(new BigDecimal("0.50")));
        return base.multiply(new BigDecimal("1.75"))
                .add(new BigDecimal("15.00"));
    }
}

final class FreeShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(Shipment shipment) {
        return BigDecimal.ZERO;
    }
}

final class CheckoutService {
    private final ShippingCostStrategy strategy;

    CheckoutService(ShippingCostStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy);
    }

    BigDecimal shippingCost(Shipment shipment) {
        return strategy.calculate(shipment);
    }
}
~~~

Client chọn chiến lược phù hợp rồi truyền vào context:

~~~java
Shipment shipment = new Shipment(
        new BigDecimal("3.0"),
        new BigDecimal("20.0"));

CheckoutService checkout =
        new CheckoutService(new ExpressShipping());

BigDecimal cost = checkout.shippingCost(shipment);
~~~

**CheckoutService** chỉ cần biết hợp đồng **ShippingCostStrategy**. Các chiến lược là những cách tính thay thế cho cùng một kết quả. Khi thêm thuật toán mới, ta thêm một lớp strategy và chọn nó ở nơi lắp ráp hoặc theo chính sách đơn hàng; không cần tạo **ExpressCheckoutService**, **StandardCheckoutService** hay **FreeCheckoutService**.

Ví dụ được rút gọn để tập trung vào ý định Strategy. Trong hệ thống thật, cần xác thực trọng lượng/khoảng cách, định nghĩa tiền tệ và quy tắc làm tròn trong hợp đồng nghiệp vụ.

## So sánh ý định thiết kế

| Câu hỏi | Bridge | Strategy |
|---|---|---|
| Vấn đề chính | Hai chiều biến thể cần phát triển độc lập. | Một công việc có nhiều thuật toán thay thế. |
| Điều được tách | Abstraction cấp cao và cơ chế thực thi cấp thấp. | Context và thuật toán thực hiện một nhiệm vụ. |
| Vai trò của interface | Implementor mô tả khả năng mà abstraction cần dùng. | Strategy mô tả hợp đồng của thuật toán thay thế. |
| Quan hệ kế thừa thường thấy | Có thể có cây refined abstraction riêng và các concrete implementor riêng. | Thường có một context và nhiều concrete strategy; không cần cây abstraction thứ hai. |
| Lý do thêm lớp mới | Thêm một biến thể nghiệp vụ hoặc một cách thực thi/platform mới. | Thêm một thuật toán hoặc chính sách cho cùng một tác vụ. |
| Cách client suy nghĩ | Chọn loại abstraction và ghép với implementor phù hợp. | Chọn thuật toán thích hợp cho context. |
| Dấu hiệu thiết kế | Có thể xuất hiện tích tổ hợp giữa hai chiều nếu dùng kế thừa. | Các thuật toán là những lựa chọn thay thế trong cùng một điểm mở rộng. |

Một Bridge có thể có nhiều concrete implementor để thay thế nhau, và một Strategy cũng có thể được thay lúc chạy. Vì vậy, chỉ hỏi “có thay được implementation không?” chưa đủ. Hãy hỏi “implementation đó là một chiều kiến trúc độc lập hay chỉ là thuật toán cho một thao tác?”.

## Một interface có thể là Strategy trong hệ thống này và Implementor trong hệ thống khác

Tên interface không quyết định mẫu thiết kế. Ví dụ, **Renderer** có thể là Strategy nếu context chỉ cần chọn một thuật toán định dạng cho một nhiệm vụ cố định. Nhưng trong mô hình hình học, nếu **Shape** và các refined abstraction có vòng đời, dữ liệu và hành vi riêng, còn renderer là chiều nền tảng hiển thị độc lập, quan hệ đó có thể là Bridge.

Hãy xem hai cách mô tả:

- **Strategy:** **ReportService** nhận **SortingStrategy** để sắp xếp các dòng báo cáo theo một thuật toán được chọn. Nhiệm vụ của strategy là thay đổi cách sắp xếp.
- **Bridge:** **SalesReport** và **InventoryReport** là các abstraction nghiệp vụ; **CsvExporter**, **HtmlExporter** và **JsonExporter** là các cách thực thi đầu ra. Loại báo cáo và định dạng có thể phát triển độc lập.

Ở ví dụ thứ hai, nếu dùng kế thừa cho mọi tổ hợp, số lớp tăng theo số loại báo cáo nhân với số định dạng. Bridge tách hai chiều để thêm định dạng mà không phải thêm lớp cho từng loại báo cáo.

## Khi nào cả Bridge và Strategy cùng xuất hiện?

Hai mẫu không loại trừ nhau. Một abstraction Bridge có thể sử dụng Strategy cho một chính sách riêng bên trong luồng nghiệp vụ. Ví dụ, **RemoteControl** có thể dùng **Device** làm implementor để gửi lệnh đến thiết bị, đồng thời dùng **VolumePolicy** làm Strategy để quyết định mức âm lượng kế tiếp:

~~~java
interface VolumePolicy {
    int nextLevel(int currentLevel);
}

final class StepByFive implements VolumePolicy {
    @Override
    public int nextLevel(int currentLevel) {
        return Math.min(100, currentLevel + 5);
    }
}

final class StepByTen implements VolumePolicy {
    @Override
    public int nextLevel(int currentLevel) {
        return Math.min(100, currentLevel + 10);
    }
}
~~~

Trong trường hợp đó:

- **Device** vẫn là implementor của Bridge: nó biểu diễn khả năng điều khiển thiết bị.
- **VolumePolicy** là Strategy: nó quyết định thuật toán thay đổi âm lượng.
- **RemoteControl** điều phối nghiệp vụ và gọi từng dependency cho đúng trách nhiệm.

Chỉ thêm Strategy nếu chính sách âm lượng thực sự cần thay đổi độc lập. Nếu mọi điều khiển đều tăng âm lượng theo một quy tắc cố định, tạo thêm interface và lớp strategy chỉ làm thiết kế phức tạp hơn.

## Quy trình quyết định mẫu phù hợp

Khi gặp một interface và một lời gọi ủy quyền, hãy đi qua các câu hỏi sau:

1. **Xác định lý do thay đổi.** Lớp được ủy quyền thay đổi vì thuật toán cần thay thế, hay vì nền tảng/cơ chế thực thi là một chiều phát triển riêng?
2. **Tìm abstraction cấp cao.** Có một hệ phân cấp nghiệp vụ với các biến thể riêng không? Nếu có, chúng có cần dùng chung một họ khả năng thực thi không?
3. **Đếm chiều biến thể.** Có hai trục có thể mở rộng độc lập và có nguy cơ tạo lớp cho từng tổ hợp không? Đây là dấu hiệu mạnh của Bridge.
4. **Xem ngữ nghĩa của interface.** Interface có mô tả một thuật toán hoàn chỉnh cho cùng một tác vụ, hay mô tả các thao tác nền tảng mà abstraction cần để thực hiện workflow của nó?
5. **Xem ai chọn đối tượng.** Lựa chọn strategy thường theo chính sách hoặc yêu cầu của từng lần xử lý. Implementor của Bridge thường được ghép với abstraction ở composition root hoặc cấu hình đối tượng.
6. **Thử mô tả thay đổi trong tương lai.** Nếu thêm một loại nghiệp vụ mới, có phải thêm strategy mới không? Nếu thêm một backend mới, có phải sửa mọi lớp nghiệp vụ không? Câu trả lời cho biết ranh giới hiện tại đã đúng chưa.

Không có quy tắc cứng rằng Bridge luôn được cấu hình lúc khởi tạo hoặc Strategy luôn được đổi lúc chạy. Cả hai đều có thể được tiêm qua constructor, được tạo bởi factory hoặc thay thế khi ứng dụng hoạt động. Hãy dùng mục đích và các chiều biến thể làm tiêu chí chính.

## Các dấu hiệu chọn nhầm

| Dấu hiệu | Có thể đang gặp vấn đề gì? | Hướng xem xét |
|---|---|---|
| Một **Context** có nhiều **if/else** để tạo từng thuật toán | Strategy chưa được tách hoặc lựa chọn bị phân tán. | Đưa thuật toán vào các concrete strategy và chọn ở nơi phù hợp. |
| Mỗi loại abstraction tự tạo backend cụ thể | Hai chiều Bridge vẫn bị ghép cứng. | Tiêm implementor qua interface và chuyển lựa chọn về composition root. |
| Tạo một Strategy cho mọi thao tác nhỏ, dù không có biến thể thực tế | Thiết kế bị chia quá vụn. | Giữ logic đơn giản trong context cho đến khi có nhu cầu thay thế rõ ràng. |
| Có các lớp như **BasicRemoteForTv**, **BasicRemoteForRadio** | Hai chiều có thể đang bị kết hợp bằng kế thừa. | Tách abstraction remote khỏi implementor device bằng Bridge. |
| Một interface strategy chứa nhiều thao tác nền tảng không liên quan đến thuật toán | Hợp đồng có thể đang đại diện cho implementor của một Bridge. | Xem lại abstraction cấp cao và các trách nhiệm độc lập. |
| Chỉ dựa vào tên **Strategy**, **Bridge** hoặc tên field để phân loại | Tên gọi không chứng minh ý định thiết kế. | Đọc call graph, constructor, các lớp triển khai và lý do thay đổi. |

## Bài tập phân loại

Với mỗi tình huống, xác định ý định chính và giải thích vì sao:

**Tình huống A:** Một ứng dụng có **VectorDocument** và **RasterDocument**. Mỗi loại tài liệu có thể được hiển thị bằng renderer trên desktop hoặc renderer trên web. Khi thêm loại tài liệu, nhóm nghiệp vụ muốn không phải sửa các renderer; khi thêm nền tảng, nhóm nền tảng muốn không phải sửa các lớp tài liệu.

**Tình huống B:** Một dịch vụ định tuyến có thể chọn đường ngắn nhất, đường tránh phí hoặc đường tránh tắc nghẽn. Mỗi yêu cầu chọn một chính sách tìm đường cho cùng thao tác **findRoute**.

**Tình huống C:** Một hệ thống xuất báo cáo có nhiều loại báo cáo và nhiều thuật toán nén đầu ra. Loại báo cáo tạo nội dung; cơ chế nén có thể thay đổi độc lập theo cấu hình.

Gợi ý phân tích:

- A có hai chiều loại tài liệu và nền tảng hiển thị cùng phát triển độc lập: ý định phù hợp với Bridge.
- B có một tác vụ tìm đường với các thuật toán thay thế: ý định phù hợp với Strategy.
- C cần xem ranh giới: nếu định dạng/đích xuất là một chiều implementor độc lập, Bridge có thể tách báo cáo khỏi backend; nếu chỉ có lựa chọn thuật toán nén cho cùng dữ liệu, nén có thể là Strategy. Một hệ thống cũng có thể dùng Bridge cho đầu ra và Strategy cho chính sách nén nếu hai trách nhiệm thực sự độc lập.

## Checklist review thiết kế

Trước khi kết luận một thiết kế là Bridge hay Strategy, hãy xác nhận:

- Mục tiêu thay đổi của mỗi interface được mô tả bằng một câu rõ ràng.
- Đã xác định được context/abstraction sở hữu luồng nghiệp vụ.
- Biết dependency được ủy quyền đại diện cho một chiều triển khai hay một thuật toán.
- Nếu là Bridge, hai chiều biến thể có lý do thực tế để phát triển độc lập.
- Nếu là Strategy, các implementation là những cách thay thế cho cùng một nhiệm vụ.
- Client và composition root chọn đối tượng ở đúng tầng.
- Không có lớp kết hợp theo từng cặp biến thể nếu Bridge có thể loại bỏ sự bùng nổ đó.
- Không tạo thêm abstraction hoặc strategy khi chưa có lý do thay đổi thực tế.

Bridge và Strategy đều có thể dùng interface, composition và delegation. Sự khác biệt nằm ở ý định: Bridge tổ chức hai chiều biến thể độc lập quanh một abstraction; Strategy đóng gói các thuật toán thay thế cho một công việc. Khi xác định được điều gì cần thay đổi độc lập, ta sẽ chọn được ranh giới đúng thay vì phân loại mẫu chỉ dựa trên hình dạng mã Java.
