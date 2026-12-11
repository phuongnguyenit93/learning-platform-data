# Giải thích vì sao thay đối tượng khi chạy không phải tiêu chí riêng của Bridge hay Strategy

Bridge và Strategy đều thường dùng composition, interface và ủy quyền. Cả hai đều có thể thay đối tượng được giữ bên trong khi chương trình đang chạy. Vì vậy, câu hỏi “có thay implementation hoặc strategy lúc runtime được không?” không đủ để phân biệt hai mẫu.

Điểm phân biệt nằm ở **mục đích và các chiều biến thể mà thiết kế cần tách**:

- **Bridge** tách hai chiều biến thể độc lập: abstraction ở mức cao và implementation ở mức nền tảng. Mỗi phía có thể có hệ phân cấp riêng và phát triển mà không cần tạo lớp cho từng tổ hợp.
- **Strategy** đóng gói nhiều thuật toán hoặc chính sách có thể thay thế cho cùng một nhiệm vụ. Context ủy quyền phần tính toán hoặc quyết định đó cho một strategy được chọn.

Thời điểm chọn đối tượng là một quyết định triển khai. Bridge có thể được nối cố định lúc khởi tạo hoặc thay implementor lúc chạy. Strategy có thể được chọn khi tạo context hoặc thay thuật toán trong lúc xử lý. Hãy nhận diện mẫu qua vấn đề thiết kế mà nó giải quyết, không qua việc có một setter hay phương thức `switch` hay không.

## Hai mẫu có cơ chế giống nhau nhưng ý định khác nhau

Cả hai thường có một đối tượng giữ tham chiếu interface và gọi phương thức qua interface đó:

```mermaid
flowchart LR
    subgraph Bridge
        A[Abstraction] -->|ủy quyền| I[Implementor interface]
        RA[Refined Abstraction] -. kế thừa .-> A
        I -. hiện thực .-> CI1[Concrete Implementor A]
        I -. hiện thực .-> CI2[Concrete Implementor B]
    end
    subgraph Strategy
        C[Context] -->|ủy quyền| S[Strategy interface]
        S -. hiện thực .-> S1[Concrete Strategy A]
        S -. hiện thực .-> S2[Concrete Strategy B]
    end
```

Sơ đồ cho thấy cả hai cùng dựa trên đa hình, nhưng cấu trúc Bridge có hai phía biến thể: hệ phân cấp abstraction và hệ phân cấp implementor. Strategy tập trung vào một nhóm thuật toán thay thế được mà context sử dụng cho một hành vi.

## Bridge: tách hai chiều biến thể

Hãy xét hệ thống điều khiển thiết bị. Một chiều thay đổi là loại điều khiển: cơ bản hoặc nâng cao. Chiều còn lại là thiết bị: TV, radio hoặc máy chiếu. Loại điều khiển mô tả chức năng mức cao; loại thiết bị quyết định cách thực hiện thao tác nền tảng.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +togglePower()
        +volumeUp()
        +connectTo(device)
    }
    class AdvancedRemoteControl {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isEnabled()
        +getVolume()
        +setVolume(value)
    }
    class Tv
    class Radio
    RemoteControl <|-- AdvancedRemoteControl
    RemoteControl --> Device : composition
    Device <|.. Tv
    Device <|.. Radio
```

`RemoteControl` là Abstraction, `AdvancedRemoteControl` là Refined Abstraction, `Device` là Implementor và `Tv`/`Radio` là Concrete Implementor. Hai hệ phân cấp có thể mở rộng riêng: thêm loại remote mà không tạo một phiên bản cho từng thiết bị; thêm thiết bị mà không tạo một phiên bản cho từng loại remote.

Ví dụ Java rút gọn:

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();
    int getVolume();
    void setVolume(int volume);
}

class Tv implements Device {
    private boolean enabled;
    private int volume = 20;

    public void powerOn() { enabled = true; }
    public void powerOff() { enabled = false; }
    public boolean isEnabled() { return enabled; }
    public int getVolume() { return volume; }
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

class Radio implements Device {
    private boolean enabled;
    private int volume = 10;

    public void powerOn() { enabled = true; }
    public void powerOff() { enabled = false; }
    public boolean isEnabled() { return enabled; }
    public int getVolume() { return volume; }
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

class RemoteControl {
    private Device device;

    RemoteControl(Device device) {
        connectTo(device);
    }

    public void connectTo(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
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

    protected Device device() {
        return device;
    }
}

class AdvancedRemoteControl extends RemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

Ở đây, thay thiết bị đang kết nối là có thể:

```java
RemoteControl remote = new AdvancedRemoteControl(new Tv());
remote.togglePower();

remote.connectTo(new Radio());
remote.togglePower();
```

Lời gọi `connectTo` cho thấy implementor có thể thay đổi lúc chạy. Tuy nhiên, thiết kế vẫn là Bridge vì mục tiêu chính là tách loại điều khiển khỏi loại thiết bị. Nếu bỏ `connectTo` và truyền một `Device` cố định qua constructor, cấu trúc vẫn là Bridge: hai chiều biến thể vẫn tách biệt dù cặp được chọn một lần.

## Strategy: thay một thuật toán hoặc chính sách

Giả sử một hệ thống thanh toán cần áp dụng các chính sách giảm giá khác nhau: không giảm, giảm theo phần trăm hoặc giảm một số tiền cố định. Các chính sách này là những cách thực hiện thay thế cho cùng một nhiệm vụ: tính số tiền khách phải trả.

```mermaid
classDiagram
    class Checkout {
        -DiscountStrategy strategy
        +totalFor(subtotal)
        +setStrategy(strategy)
    }
    class DiscountStrategy {
        <<interface>>
        +finalPrice(subtotal) Money
    }
    class NoDiscount
    class PercentageDiscount
    class FixedDiscount
    Checkout --> DiscountStrategy : ủy quyền
    DiscountStrategy <|.. NoDiscount
    DiscountStrategy <|.. PercentageDiscount
    DiscountStrategy <|.. FixedDiscount
```

Ví dụ Java:

```java
import java.math.BigDecimal;
import java.util.Objects;

interface DiscountStrategy {
    BigDecimal finalPrice(BigDecimal subtotal);
}

class NoDiscount implements DiscountStrategy {
    public BigDecimal finalPrice(BigDecimal subtotal) {
        return subtotal;
    }
}

class PercentageDiscount implements DiscountStrategy {
    private final BigDecimal rate;

    PercentageDiscount(BigDecimal rate) {
        this.rate = rate;
    }

    public BigDecimal finalPrice(BigDecimal subtotal) {
        return subtotal.multiply(BigDecimal.ONE.subtract(rate));
    }
}

class FixedDiscount implements DiscountStrategy {
    private final BigDecimal amount;

    FixedDiscount(BigDecimal amount) {
        this.amount = amount;
    }

    public BigDecimal finalPrice(BigDecimal subtotal) {
        BigDecimal result = subtotal.subtract(amount);
        return result.max(BigDecimal.ZERO);
    }
}

class Checkout {
    private DiscountStrategy strategy;

    Checkout(DiscountStrategy strategy) {
        setStrategy(strategy);
    }

    public void setStrategy(DiscountStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy);
    }

    public BigDecimal totalFor(BigDecimal subtotal) {
        return strategy.finalPrice(subtotal);
    }
}
```

Context `Checkout` chỉ biết interface `DiscountStrategy`. Nó không cần biết cách tính giảm giá theo phần trăm hay số tiền cố định. Có thể thay chiến lược khi chạy:

```java
Checkout checkout = new Checkout(new NoDiscount());
BigDecimal subtotal = new BigDecimal("100.00");

BigDecimal normalTotal = checkout.totalFor(subtotal);

checkout.setStrategy(
        new PercentageDiscount(new BigDecimal("0.10")));
BigDecimal discountedTotal = checkout.totalFor(subtotal);
```

Lần gọi đầu dùng `NoDiscount`; lần gọi sau dùng `PercentageDiscount`. Đây là Strategy vì các đối tượng thay thế là những thuật toán/chính sách khác nhau cho cùng một hành vi tính giá cuối cùng. Không có hai hệ phân cấp abstraction và implementation độc lập cần được kết nối như trong Bridge.

## Cả hai mẫu đều có thể thay đối tượng lúc runtime

Bảng sau tách đặc điểm cốt lõi khỏi thời điểm chọn đối tượng:

| Câu hỏi | Bridge | Strategy |
|---|---|---|
| Vấn đề chính | Hai chiều biến thể cần phát triển độc lập. | Nhiều thuật toán/chính sách thay thế cho cùng một nhiệm vụ. |
| Phía được tách | Abstraction và Implementor, thường mỗi phía có thể có hệ phân cấp riêng. | Context và thuật toán được đóng gói trong Strategy. |
| Vai trò của interface được giữ | Implementor contract biểu diễn thao tác nền tảng mà abstraction cần. | Strategy contract biểu diễn thuật toán hoặc chính sách có thể thay thế. |
| Có thể thay đối tượng lúc chạy? | Có, ví dụ đổi `Device` mà remote đang điều khiển. | Có, ví dụ đổi `DiscountStrategy` trước lần tính tiếp theo. |
| Có thể chọn một lần lúc khởi tạo? | Có. Bridge vẫn tồn tại nếu implementor được truyền qua constructor và giữ cố định. | Có. Context có thể nhận strategy qua constructor và không cung cấp setter. |
| Dấu hiệu mở rộng | Thêm loại abstraction hoặc loại implementor mà không tạo mọi lớp kết hợp. | Thêm thuật toán mới mà không viết nhánh điều kiện mới trong context. |

Vì vậy, “có thể thay đối tượng lúc runtime” là một khả năng của thiết kế dựa trên composition và đa hình. Nó không phải định nghĩa riêng của Strategy, cũng không phải điều kiện bắt buộc của Bridge.

## So sánh bằng hai tình huống dễ nhầm

### Tình huống A: thay TV bằng radio

Một `RemoteControl` điều khiển TV rồi chuyển sang radio. Nếu các thiết bị hiện thực cùng interface `Device`, abstraction vẫn sử dụng cùng các thao tác mức cao. Điều được thay là implementor ở một trong hai chiều độc lập. Đây là một cách sử dụng Bridge.

### Tình huống B: thay cách tính giảm giá

Một `Checkout` tính giá theo chính sách thành viên, rồi đổi sang chính sách khuyến mãi theo mùa. Context vẫn thực hiện nhiệm vụ tính tổng tiền; chỉ thuật toán được ủy quyền thay đổi. Đây là Strategy.

Hai tình huống đều thay tham chiếu đang được giữ, nhưng câu hỏi thiết kế khác nhau: tình huống A kết nối hai chiều biến thể; tình huống B chọn một cách thực hiện cho một hành vi.

## Một hệ thống có thể dùng cả Bridge và Strategy

Hai mẫu không loại trừ nhau. Ví dụ, một ứng dụng điều khiển thiết bị có thể dùng Bridge để tách loại remote khỏi loại thiết bị, đồng thời dùng Strategy để thay chính sách điều chỉnh âm lượng.

- `RemoteControl` và `Device` tạo thành Bridge.
- `VolumePolicy` với các implementation như `LinearVolumePolicy` và `QuietHoursVolumePolicy` tạo thành Strategy.
- `RemoteControl.volumeUp()` có thể ủy quyền việc tính mức âm lượng mới cho `VolumePolicy`, sau đó gửi kết quả đến `Device.setVolume()`.

Không nên thêm Strategy chỉ vì có thể đặt thêm một interface vào hệ thống. Chỉ tách chính sách thành Strategy khi thật sự có các thuật toán thay thế cần được lựa chọn hoặc phát triển độc lập.

## Cách xác định đúng mẫu trước khi viết code

Hãy trả lời các câu hỏi theo thứ tự:

1. **Có hai chiều biến thể độc lập không?** Ví dụ loại điều khiển và loại thiết bị đều có thể tăng thêm mà không phụ thuộc một-một. Nếu có, Bridge có thể phù hợp.
2. **Hay chỉ có nhiều cách làm một việc?** Ví dụ nhiều thuật toán tính phí vận chuyển cùng đáp ứng `calculate()`. Nếu đúng, Strategy thường phù hợp hơn.
3. **Interface đang mô tả điều gì?** Nếu nó là hợp đồng nền tảng mà một hierarchy abstraction cần, đó là vai trò Implementor của Bridge. Nếu nó mô tả một thuật toán hoặc chính sách thay thế, đó là vai trò Strategy.
4. **Điều gì thay đổi khi thêm biến thể?** Nếu thêm backend không cần sửa abstraction và thêm abstraction không cần sửa backend, cấu trúc đang thể hiện mục tiêu của Bridge. Nếu chỉ thêm một thuật toán mà context không cần sửa, cấu trúc đang thể hiện mục tiêu của Strategy.
5. **Thời điểm thay đổi có thực sự là yêu cầu không?** Nếu có, thiết kế có thể cung cấp setter hoặc phương thức thay thế tham chiếu. Nếu không, constructor injection với trường `final` thường làm dependency rõ ràng hơn.

Không dùng tên phương thức như `setStrategy`, `connectTo`, `switchImplementation` làm bằng chứng duy nhất. Tên gọi có thể khác nhau; ý định và cấu trúc trách nhiệm mới là tiêu chí phân loại.

## Các lỗi phân loại thường gặp

- **Gọi mọi dependency có thể thay lúc chạy là Strategy.** Một backend của Bridge cũng có thể được thay lúc chạy; cần xem hệ thống có hai chiều biến thể độc lập hay không.
- **Cho rằng Bridge bắt buộc có setter.** Bridge vẫn đúng khi implementor được cố định trong constructor. Setter chỉ cần khi nghiệp vụ yêu cầu thay kết nối sau khi tạo.
- **Cho rằng Strategy bắt buộc thay giữa chừng.** Strategy có thể được chọn một lần theo cấu hình và giữ cố định trong suốt vòng đời context.
- **Đưa cả hierarchy abstraction vào Strategy.** Nếu mỗi strategy chỉ tồn tại để ghép với một loại abstraction cụ thể và phải nhân bản theo loại abstraction, có thể đang cần Bridge hoặc một ranh giới khác.
- **Dùng Bridge cho một thuật toán đơn lẻ.** Nếu chỉ cần thay cách sắp xếp hoặc tính giá, một Strategy đơn giản có thể đủ; không cần tạo thêm hệ phân cấp abstraction.
- **Tạo hai interface có tên khác nhau nhưng cùng trách nhiệm.** Đừng phân loại theo tên `Implementor` hay `Strategy`; hãy kiểm tra hợp đồng thực sự biểu diễn hành vi nào.

## Kiểm thử khả năng thay thế và mục đích của mẫu

Kiểm thử runtime substitution có ích cho cả hai mẫu nhưng không tự chứng minh mẫu nào đang được sử dụng.

- Với Bridge, kiểm tra cùng một refined abstraction hoạt động với nhiều concrete implementor phù hợp; đồng thời kiểm tra một implementor có thể kết hợp với nhiều biến thể abstraction nếu ma trận tương thích cho phép.
- Với Strategy, kiểm tra context cho kết quả đúng với từng thuật toán và việc đổi strategy làm thay đổi phần tính toán dự kiến mà không thay đổi trách nhiệm còn lại của context.
- Với cả hai, kiểm tra tham chiếu `null`, lỗi từ đối tượng được ủy quyền và quy tắc vòng đời khi thay dependency.

Một thiết kế được phân loại đúng khi cấu trúc của nó phản ánh lý do thay đổi trong miền nghiệp vụ. Bridge giữ hai trục abstraction/implementation độc lập. Strategy đóng gói những cách thực hiện có thể thay thế cho một nhiệm vụ. Việc thay đối tượng lúc runtime chỉ là một lựa chọn sử dụng composition và đa hình mà cả hai mẫu đều có thể hỗ trợ.
