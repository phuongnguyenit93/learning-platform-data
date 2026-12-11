# So sánh ví dụ Java tách backend với ví dụ thay thuật toán xử lý

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích Bridge tách abstraction và implementation thành hai chiều biến thể độc lập.
- Giải thích Strategy đóng gói một nhóm thuật toán có thể thay thế trong cùng một ngữ cảnh.
- Đọc và phân biệt hai ví dụ Java: điều khiển thiết bị qua backend và tính phí vận chuyển bằng chiến lược.
- Nhận biết điểm giống nhau về composition, interface và ủy quyền nhưng không nhầm lẫn ý định thiết kế.
- Chọn Bridge, Strategy hoặc kết hợp cả hai theo cấu trúc biến thể thực tế.

## Hai mẫu cùng dùng composition nhưng giải quyết hai câu hỏi khác nhau

Bridge và Strategy thường có hình thức mã tương tự: một lớp giữ tham chiếu đến interface, sau đó ủy quyền công việc cho đối tượng được inject. Cả hai có thể dùng constructor injection, có thể thay đối tượng được giữ và đều giúp giảm phụ thuộc vào lớp cụ thể.

Điểm khác nhau nằm ở câu hỏi thiết kế:

- **Bridge hỏi:** Làm thế nào để tách hai chiều biến thể — phần abstraction mà client sử dụng và phần implementation thực hiện công việc — để mỗi chiều có thể mở rộng độc lập?
- **Strategy hỏi:** Làm thế nào để đóng gói một thuật toán hoặc chính sách có thể thay thế, để cùng một ngữ cảnh có thể dùng cách xử lý khác nhau?

Bridge thường tạo hai hệ phân cấp hoặc hai nhóm kiểu có vai trò riêng. Strategy thường tạo một interface chiến lược cùng nhiều thuật toán cụ thể; một Context sử dụng một chiến lược tại một thời điểm. Strategy không tự động tạo ra một chiều abstraction thứ hai.

## Bridge: tách kiểu điều khiển khỏi loại thiết bị

Hãy xét ứng dụng điều khiển thiết bị. Người dùng có thể dùng điều khiển cơ bản hoặc nâng cao; thiết bị có thể là TV hoặc Radio. Hai chiều thay đổi độc lập:

- **Abstraction:** loại điều khiển và các tính năng người dùng gọi.
- **Implementation:** thiết bị cụ thể và cách thiết bị thực hiện thao tác.

Nếu tạo một lớp cho mỗi cặp, ta có `BasicRemoteTV`, `BasicRemoteRadio`, `AdvancedRemoteTV` và `AdvancedRemoteRadio`. Khi thêm kiểu điều khiển hoặc thiết bị, số lớp kết hợp tiếp tục tăng.

Bridge tạo một hợp đồng `Device`. `RemoteControl` giữ một `Device` bằng composition; các lớp con của RemoteControl bổ sung tính năng điều khiển. TV và Radio cài đặt hợp đồng Device riêng.

```mermaid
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
        +powerOn()
        +powerOff()
        +volume()
        +setVolume(level)
    }
    class Television
    class Radio
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device
    Device <|.. Television
    Device <|.. Radio
```

Trong cấu trúc này, thêm `VoiceRemote` chỉ mở rộng phía Abstraction. Thêm `Projector` tương thích chỉ mở rộng phía Implementor. Không cần tạo lớp riêng cho mọi cặp.

## Ví dụ Java: Bridge tách backend thiết bị

```java
import java.util.Objects;

// Implementor: hợp đồng chung của thiết bị.
interface Device {
    void powerOn();
    void powerOff();
    int volume();
    void setVolume(int level);
}

// Concrete Implementor A.
final class Television implements Device {
    private int volume = 20;

    @Override
    public void powerOn() {
        System.out.println("TV bật");
    }

    @Override
    public void powerOff() {
        System.out.println("TV tắt");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        checkVolume(level);
        volume = level;
        System.out.println("TV âm lượng: " + volume);
    }

    private void checkVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
    }
}

// Concrete Implementor B.
final class Radio implements Device {
    private int volume = 15;

    @Override
    public void powerOn() {
        System.out.println("Radio bật");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio tắt");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
        volume = level;
        System.out.println("Radio âm lượng: " + volume);
    }
}

// Abstraction: API điều khiển giữ tham chiếu đến Implementor.
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction: biến thể tính năng điều khiển.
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
        setVolume(0);
    }
}

public class BridgeBackendDemo {
    public static void main(String[] args) {
        RemoteControl basicForTv = new BasicRemote(new Television());
        RemoteControl basicForRadio = new BasicRemote(new Radio());
        AdvancedRemote advancedForTv = new AdvancedRemote(new Television());
        AdvancedRemote advancedForRadio = new AdvancedRemote(new Radio());

        basicForTv.powerOn();
        basicForRadio.volumeUp();
        advancedForTv.mute();
        advancedForRadio.powerOn();
    }
}
```

Đọc mã theo vai trò:

- `RemoteControl` là Abstraction; `BasicRemote` và `AdvancedRemote` là Refined Abstraction.
- `Device` là Implementor; `Television` và `Radio` là Concrete Implementor.
- `RemoteControl` không chứa nhánh `if (device instanceof Television)` để xử lý riêng từng thiết bị.
- Mỗi kiểu điều khiển có thể ghép với mỗi thiết bị tương thích thông qua constructor.

Mục tiêu ở đây là duy trì hai chiều biến thể độc lập. Nếu thêm một thiết bị mới tuân thủ `Device`, các lớp điều khiển hiện tại tiếp tục hoạt động. Nếu thêm một kiểu điều khiển mới, các thiết bị không cần thay đổi.

## Strategy: thay thuật toán trong cùng một ngữ cảnh

Bây giờ xét một bài toán khác: dịch vụ tính phí vận chuyển. Một đơn hàng có thể được tính theo cách tiết kiệm, nhanh hoặc nhận tại điểm lấy hàng. Các cách tính này là những thuật toán thay thế cho cùng một mục đích: tính phí vận chuyển.

Context `ShippingQuoteService` cần một kết quả phí. Nó không cần biết công thức của từng chính sách. Interface `ShippingCostStrategy` khai báo thuật toán; mỗi Concrete Strategy cài đặt một công thức riêng.

```mermaid
classDiagram
    class ShippingQuoteService {
        -ShippingCostStrategy strategy
        +quote(weight, distance) BigDecimal
        +changeStrategy(strategy)
    }
    class ShippingCostStrategy {
        <<interface>>
        +calculate(weight, distance) BigDecimal
    }
    class EconomyShipping
    class ExpressShipping
    class PickupShipping
    ShippingQuoteService o--> ShippingCostStrategy
    ShippingCostStrategy <|.. EconomyShipping
    ShippingCostStrategy <|.. ExpressShipping
    ShippingCostStrategy <|.. PickupShipping
```

Ở đây, ba chiến lược là ba cách thực hiện cùng một phép tính. Ta có thể thay chiến lược khi tạo Context hoặc thay nó khi chính sách của đơn hàng thay đổi. Không có hai hệ phân cấp độc lập như Bridge trong ví dụ này.

## Ví dụ Java: Strategy thay thuật toán tính phí

```java
import java.math.BigDecimal;
import java.util.Objects;

// Strategy: hợp đồng cho các thuật toán tính phí vận chuyển.
interface ShippingCostStrategy {
    BigDecimal calculate(BigDecimal weightKg, BigDecimal distanceKm);
}

// Concrete Strategy A.
final class EconomyShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(BigDecimal weightKg, BigDecimal distanceKm) {
        return weightKg.multiply(new BigDecimal("1200"))
                .add(distanceKm.multiply(new BigDecimal("80")));
    }
}

// Concrete Strategy B.
final class ExpressShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(BigDecimal weightKg, BigDecimal distanceKm) {
        return weightKg.multiply(new BigDecimal("2500"))
                .add(distanceKm.multiply(new BigDecimal("150")))
                .add(new BigDecimal("20000"));
    }
}

// Concrete Strategy C.
final class PickupShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(BigDecimal weightKg, BigDecimal distanceKm) {
        return BigDecimal.ZERO;
    }
}

// Context: dùng thuật toán được inject, không chứa công thức cụ thể.
final class ShippingQuoteService {
    private ShippingCostStrategy strategy;

    ShippingQuoteService(ShippingCostStrategy strategy) {
        changeStrategy(strategy);
    }

    public void changeStrategy(ShippingCostStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy);
    }

    public BigDecimal quote(BigDecimal weightKg, BigDecimal distanceKm) {
        if (weightKg == null || distanceKm == null
                || weightKg.signum() < 0 || distanceKm.signum() < 0) {
            throw new IllegalArgumentException(
                    "Khối lượng và khoảng cách phải không âm");
        }
        return strategy.calculate(weightKg, distanceKm);
    }
}

public class StrategyAlgorithmDemo {
    public static void main(String[] args) {
        BigDecimal weight = new BigDecimal("2.5");
        BigDecimal distance = new BigDecimal("12");

        ShippingQuoteService quoteService =
                new ShippingQuoteService(new EconomyShipping());
        System.out.println("Economy: " + quoteService.quote(weight, distance));

        // Cùng Context, thay thuật toán theo lựa chọn của khách hàng.
        quoteService.changeStrategy(new ExpressShipping());
        System.out.println("Express: " + quoteService.quote(weight, distance));

        quoteService.changeStrategy(new PickupShipping());
        System.out.println("Pickup: " + quoteService.quote(weight, distance));
    }
}
```

Trong ví dụ:

- `ShippingQuoteService` là Context.
- `ShippingCostStrategy` là Strategy interface.
- `EconomyShipping`, `ExpressShipping` và `PickupShipping` là Concrete Strategy.
- Mỗi chiến lược cung cấp một thuật toán khác nhau cho cùng một thao tác `calculate`.

Khi khách hàng đổi từ giao hàng tiết kiệm sang giao hàng nhanh, Context sử dụng một chiến lược khác. Dữ liệu đầu vào và mục đích nghiệp vụ vẫn là tính phí vận chuyển; chỉ thuật toán được chọn thay đổi.

## So sánh Bridge và Strategy

| Tiêu chí | Bridge | Strategy |
|---|---|---|
| Mục tiêu | Tách abstraction khỏi implementation để hai chiều biến thể phát triển độc lập | Đóng gói các thuật toán hoặc chính sách có thể thay thế |
| Câu hỏi thiết kế | Có những loại abstraction nào và mỗi loại có thể dùng những implementation nào? | Có những cách xử lý nào cho cùng một công việc? |
| Cấu trúc điển hình | Hai nhóm kiểu: Abstraction/Refined Abstraction và Implementor/Concrete Implementor | Context, Strategy và các Concrete Strategy |
| Thành phần giữ dependency | Abstraction giữ Implementor | Context giữ Strategy |
| Số chiều biến thể được tách rõ | Hai chiều | Một nhóm biến thể thuật toán; Context có thể không có hệ phân cấp |
| Ví dụ | Basic/Advanced Remote kết hợp TV/Radio | Dịch vụ báo giá chọn Economy/Express/Pickup |
| Lợi ích chính | Thêm biến thể ở một chiều mà không nhân lớp theo chiều kia | Thêm hoặc thay thuật toán mà không sửa Context |

Hai mẫu không khác nhau ở việc có dùng interface hay composition. Điểm phân biệt là cấu trúc biến thể mà ta muốn quản lý. Bridge chủ động tạo hai phía độc lập. Strategy tập trung đóng gói các thuật toán có thể hoán đổi trong một ngữ cảnh.

## Khi nào Strategy là đủ, khi nào cần Bridge?

**Strategy thường là đủ** khi một đối tượng cần chọn một trong nhiều thuật toán để thực hiện cùng một công việc. Ví dụ:

- Chọn thuật toán sắp xếp hoặc lọc.
- Chọn chính sách tính phí, giảm giá hoặc thuế.
- Chọn cách nén hoặc mã hóa dữ liệu.
- Chọn quy tắc xác thực cho một quy trình.

Trong các trường hợp này, Context thường giữ một Strategy. Không cần tạo một hệ phân cấp abstraction riêng chỉ để có thể thay thuật toán.

**Bridge phù hợp** khi có hai chiều biến thể độc lập cần được mô hình hóa rõ. Ví dụ:

- Nhiều loại báo cáo cần xuất qua nhiều định dạng.
- Nhiều loại điều khiển cần thao tác trên nhiều thiết bị.
- Nhiều loại hình cần được vẽ bằng nhiều renderer.
- Nhiều abstraction nghiệp vụ cần dùng nhiều backend lưu trữ.

Nếu chỉ có một chiều thuật toán thay đổi và không có một abstraction thứ hai cần mở rộng độc lập, dùng Bridge có thể làm thiết kế phức tạp hơn mức cần thiết.

## Có thể kết hợp Bridge và Strategy không?

Có. Một hệ thống có thể dùng Bridge để tách hai chiều kiến trúc, đồng thời dùng Strategy bên trong một phía để thay đổi thuật toán.

Ví dụ, một ứng dụng báo cáo có các loại báo cáo khác nhau và nhiều backend lưu trữ. Bridge tách `Report` khỏi `ReportStore`. Bên trong `Report`, ứng dụng có thể chọn một `FormattingStrategy` để định dạng dữ liệu theo quy tắc khác nhau. Hai quyết định có phạm vi riêng:

- Bridge quyết định báo cáo nào làm việc với backend lưu trữ nào.
- Strategy quyết định dữ liệu của báo cáo được định dạng theo thuật toán nào.

Không nên dùng Strategy để thay thế Bridge nếu vấn đề thực tế là hai chiều lớp đang bị ghép. Cũng không nên tạo Bridge chỉ vì có nhiều chiến lược thuật toán. Hãy xác định số chiều biến thể độc lập và lý do thay đổi của từng chiều.

## Cách lựa chọn bằng câu hỏi chẩn đoán

Hãy trả lời lần lượt:

1. **Các lớp có đang kết hợp hai nhóm thay đổi độc lập không?** Nếu có, xem xét Bridge.
2. **Một phần mã chỉ cần chọn một thuật toán khác để hoàn thành cùng một mục đích?** Nếu có, xem xét Strategy.
3. **Khi thêm một biến thể, có phải tạo lớp cho mọi tổ hợp với nhóm kia không?** Đây là dấu hiệu mạnh cho thấy Bridge có thể giúp tách hai chiều.
4. **Khi thay thuật toán, Context có thể giữ nguyên và chỉ nhận Strategy khác không?** Đây là cấu trúc điển hình của Strategy.
5. **Có cả hai nhu cầu trong cùng một hệ thống không?** Có thể dùng Bridge ở ranh giới kiến trúc và Strategy bên trong một phía, nhưng mỗi mẫu phải giải quyết một trách nhiệm rõ ràng.

| Tình huống | Mẫu nên cân nhắc |
|---|---|
| Một dịch vụ tính phí có nhiều công thức | Strategy |
| Một RemoteControl có nhiều loại tính năng và nhiều loại thiết bị | Bridge |
| Một renderer cần chọn giữa hai thuật toán raster hóa nhưng vẫn thuộc một hệ Shape/Renderer | Strategy bên trong Concrete Implementor, nếu hai thuật toán chỉ là cách xử lý của cùng backend |
| Nhiều loại báo cáo và nhiều backend lưu trữ | Bridge |
| Nhiều loại báo cáo, nhiều backend và nhiều chính sách định dạng | Bridge kết hợp Strategy khi chính sách định dạng thực sự cần hoán đổi |

## Những nhầm lẫn thường gặp

- **Gọi mọi dependency được inject là Bridge:** một Context giữ Strategy qua constructor vẫn có thể chỉ là Strategy; cần có hai chiều biến thể mới là lý do chính để dùng Bridge.
- **Coi Strategy là một hệ phân cấp abstraction thứ hai:** Strategy interface thường đại diện cho một nhóm thuật toán, không tự tạo ra hệ phân cấp nghiệp vụ độc lập.
- **Dùng Bridge cho một thuật toán duy nhất có thể thay thế:** nếu chỉ cần chọn một cách tính hoặc xử lý, Strategy đơn giản và trực tiếp hơn.
- **Cho rằng Bridge không thể thay implementation lúc chạy:** Bridge có thể được lắp ráp với implementation khác hoặc hỗ trợ thay thế có kiểm soát; vòng đời và trạng thái phải được quy định riêng.
- **Cho rằng Strategy luôn phải thay đổi lúc chạy:** chiến lược có thể được chọn khi khởi tạo hoặc thay đổi khi cần; khả năng thay nóng không phải điều kiện bắt buộc của mẫu.
- **Gộp hai ý định vào một interface quá rộng:** nếu một interface vừa mô tả backend vừa chứa nhiều thuật toán không liên quan, hãy xem lại ranh giới trách nhiệm.

## Kiểm thử theo trách nhiệm

Với Bridge, nên kiểm thử:

1. Các Refined Abstraction gọi đúng thao tác của Implementor.
2. Mỗi Concrete Implementor tuân thủ cùng hợp đồng và tạo kết quả đúng.
3. Các cặp Abstraction–Implementor được hỗ trợ hoạt động đúng khi ghép với nhau.

Với Strategy, nên kiểm thử:

1. Mỗi Concrete Strategy cho kết quả đúng với bộ dữ liệu đầu vào đại diện và biên.
2. Context chuyển tiếp đầu vào đến Strategy và trả lại kết quả đúng.
3. Việc đổi Strategy thay đổi thuật toán được dùng mà không làm sai trạng thái hoặc quy tắc chung của Context.

Trong ví dụ vận chuyển, có thể kiểm tra cùng một khối lượng và khoảng cách với cả ba chiến lược để xác minh kết quả khác nhau theo chính sách. Trong ví dụ điều khiển, dùng fake `Device` để xác minh `AdvancedRemote.mute()` gọi `setVolume(0)` và chạy contract test riêng cho TV, Radio.

## Ghi nhớ

Bridge tách hai chiều biến thể: hệ Abstraction và hệ Implementor, được nối bằng composition. Strategy đóng gói nhiều thuật toán có thể thay thế cho cùng một công việc trong một Context. Cả hai cùng có thể dùng interface và ủy quyền, nhưng Bridge tổ chức hai hệ phân cấp độc lập còn Strategy tập trung vào lựa chọn hành vi. Hãy dùng Bridge khi cần tách backend khỏi abstraction; dùng Strategy khi cần thay thuật toán; kết hợp chúng khi hệ thống thực sự có cả hai nhu cầu.
