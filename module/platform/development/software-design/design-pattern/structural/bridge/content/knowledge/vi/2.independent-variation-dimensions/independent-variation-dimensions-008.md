# Xử lý ma trận không đầy đủ khi chỉ một số tổ hợp có ý nghĩa

Bridge tách abstraction và implementation thành hai chiều biến thể có thể mở rộng độc lập. Tuy nhiên, **độc lập không có nghĩa mọi abstraction đều tương thích với mọi implementation**. Trong nhiều miền nghiệp vụ, chỉ một số tổ hợp có ý nghĩa hoặc được hệ thống hỗ trợ. Thiết kế Bridge tốt cần biểu diễn đúng các tổ hợp hợp lệ, đồng thời phát hiện sớm những tổ hợp không hợp lệ.

Ví dụ, một bộ điều khiển thiết bị có thể chỉ bật và tắt mọi thiết bị. Bộ điều khiển chỉnh độ sáng chỉ dùng được với đèn có khả năng điều chỉnh độ sáng; bộ điều khiển nhiệt độ chỉ dùng được với bộ điều nhiệt. Ta vẫn muốn phát triển các loại bộ điều khiển và thiết bị riêng, nhưng không nên giả định rằng mọi loại bộ điều khiển đều có thể kết nối với mọi thiết bị.

## Ma trận đầy đủ và ma trận không đầy đủ

Gọi `A` là tập các biến thể abstraction và `I` là tập các biến thể implementation. Nếu kết hợp mọi phần tử của hai tập, ta có tích Descartes `A × I`. Tập này mô tả tất cả cặp có thể thử ghép về mặt cấu trúc. Trong thực tế, tập cặp được hỗ trợ thường chỉ là một tập con:

\[
  C \subseteq A \times I
\]

`C` là tập các cặp tương thích. Bridge cho phép hai chiều được thiết kế và mở rộng riêng; nó không tự tạo ra khả năng tương thích về nghiệp vụ, phần cứng hoặc giao thức giữa mọi cặp.

Ví dụ với hệ thống nhà thông minh:

| Abstraction / Implementation | Đèn thông minh | Ổ cắm thông minh | Bộ điều nhiệt |
|---|:---:|:---:|:---:|
| `PowerController` | Có | Có | Có |
| `DimmerController` | Có | Không | Không |
| `ThermostatController` | Không | Không | Có |

`PowerController` chỉ cần khả năng bật/tắt nên có thể dùng với cả ba thiết bị. `DimmerController` cần thao tác điều chỉnh độ sáng, vì vậy chỉ kết hợp với đèn có capability tương ứng. `ThermostatController` cần thao tác đặt nhiệt độ, chỉ bộ điều nhiệt cung cấp được.

Ma trận không đầy đủ có thể xuất hiện vì nhiều lý do:

- **Khả năng phần cứng:** thiết bị không có cảm biến, động cơ hoặc bộ phận cần thiết cho thao tác.
- **Khác biệt giao thức:** một backend không hỗ trợ lệnh hoặc phiên bản giao thức mà abstraction yêu cầu.
- **Quy tắc nghiệp vụ:** một loại dịch vụ chỉ được phép chạy trên một số nhà cung cấp hoặc gói sản phẩm.
- **Ràng buộc vận hành:** một tổ hợp có thể hợp lệ về kỹ thuật nhưng không được triển khai ở môi trường hiện tại.

Trước khi viết lớp, cần xác định lý do một ô trong ma trận không hợp lệ. Nếu đó là thiếu capability ổn định của implementation, hãy biểu diễn capability bằng interface. Nếu đó là chính sách phụ thuộc cấu hình hoặc môi trường, hãy kiểm tra chính sách tại điểm lắp ghép đối tượng.

## Biểu diễn capability bằng interface nhỏ

Một lỗi phổ biến là tạo một interface `Device` chứa mọi thao tác có thể có:

```java
interface Device {
    void turnOn();
    void turnOff();
    void setBrightness(int percent);
    void setTargetTemperature(int celsius);
}
```

Interface này buộc ổ cắm phải có `setBrightness()` và đèn phải có `setTargetTemperature()`, dù hai thao tác đó không có ý nghĩa với chúng. Nếu lớp không hỗ trợ phải để phương thức rỗng hoặc ném `UnsupportedOperationException`, hợp đồng đã mô tả sai khả năng thực tế của implementation.

Hãy tách hợp đồng theo nhóm thao tác có ý nghĩa. Interface cơ sở thể hiện capability chung; interface chuyên biệt mở rộng nó khi có thêm khả năng:

```java
interface Switchable {
    void turnOn();
    void turnOff();
    boolean isOn();
}

interface Dimmable extends Switchable {
    void setBrightness(int percent);
}

interface TemperatureAdjustable extends Switchable {
    void setTargetTemperature(int celsius);
}
```

Quan hệ kế thừa interface ở đây thể hiện một capability chuyên biệt bao gồm capability cơ sở. Đèn có thể được bật/tắt và điều chỉnh độ sáng; bộ điều nhiệt có thể được bật/tắt và đặt nhiệt độ; ổ cắm chỉ cần hỗ trợ bật/tắt.

```mermaid
classDiagram
    class Switchable {
        <<interface>>
        +turnOn()
        +turnOff()
        +isOn() boolean
    }
    class Dimmable {
        <<interface>>
        +setBrightness(percent)
    }
    class TemperatureAdjustable {
        <<interface>>
        +setTargetTemperature(celsius)
    }
    class PowerController {
        -Switchable device
        +turnOn()
        +turnOff()
    }
    class DimmerController {
        -Dimmable lamp
        +setBrightness(percent)
    }
    class ThermostatController {
        -TemperatureAdjustable thermostat
        +setTargetTemperature(celsius)
    }
    Dimmable --|> Switchable
    TemperatureAdjustable --|> Switchable
    PowerController --> Switchable : composition
    DimmerController --|> PowerController
    DimmerController --> Dimmable : capability
    ThermostatController --|> PowerController
    ThermostatController --> TemperatureAdjustable : capability
```

Trong cấu trúc này, `PowerController` là abstraction cơ sở và giữ tham chiếu `Switchable`. `DimmerController` và `ThermostatController` là các abstraction mở rộng, mỗi lớp yêu cầu một capability cụ thể. Các lớp thiết bị hiện thực interface capability tương ứng và đóng vai trò concrete implementor.

## Ví dụ Java: chỉ cho phép các cặp có capability phù hợp

Ví dụ sau minh họa ba loại thiết bị. Mỗi abstraction nhận implementation qua constructor và giữ hợp đồng cần thiết. Java kiểm tra kiểu tham số khi biên dịch, do đó nhiều tổ hợp không hợp lệ bị từ chối ngay tại nơi tạo đối tượng.

```java
import java.util.Objects;

interface Switchable {
    void turnOn();
    void turnOff();
    boolean isOn();
}

interface Dimmable extends Switchable {
    void setBrightness(int percent);
}

interface TemperatureAdjustable extends Switchable {
    void setTargetTemperature(int celsius);
}

class SmartLamp implements Dimmable {
    private boolean on;
    private int brightness = 50;

    @Override
    public void turnOn() {
        on = true;
        System.out.println("Đèn: bật");
    }

    @Override
    public void turnOff() {
        on = false;
        System.out.println("Đèn: tắt");
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public void setBrightness(int percent) {
        brightness = Math.max(0, Math.min(100, percent));
        System.out.println("Đèn: độ sáng = " + brightness + "%");
    }
}

class SmartPlug implements Switchable {
    private boolean on;

    @Override
    public void turnOn() {
        on = true;
        System.out.println("Ổ cắm: bật");
    }

    @Override
    public void turnOff() {
        on = false;
        System.out.println("Ổ cắm: tắt");
    }

    @Override
    public boolean isOn() {
        return on;
    }
}

class SmartThermostat implements TemperatureAdjustable {
    private boolean on;
    private int targetTemperature = 24;

    @Override
    public void turnOn() {
        on = true;
        System.out.println("Bộ điều nhiệt: bật");
    }

    @Override
    public void turnOff() {
        on = false;
        System.out.println("Bộ điều nhiệt: tắt");
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public void setTargetTemperature(int celsius) {
        targetTemperature = Math.max(16, Math.min(30, celsius));
        System.out.println("Bộ điều nhiệt: mục tiêu = "
                + targetTemperature + "°C");
    }
}

// Abstraction: chỉ cần capability bật/tắt.
class PowerController {
    private final Switchable device;

    public PowerController(Switchable device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public void turnOn() {
        device.turnOn();
    }

    public void turnOff() {
        device.turnOff();
    }
}

// Refined Abstraction: yêu cầu thêm capability điều chỉnh độ sáng.
class DimmerController extends PowerController {
    private final Dimmable lamp;

    public DimmerController(Dimmable lamp) {
        super(lamp);
        this.lamp = lamp;
    }

    public void setBrightness(int percent) {
        lamp.setBrightness(percent);
    }
}

// Refined Abstraction: yêu cầu capability đặt nhiệt độ.
class ThermostatController extends PowerController {
    private final TemperatureAdjustable thermostat;

    public ThermostatController(TemperatureAdjustable thermostat) {
        super(thermostat);
        this.thermostat = thermostat;
    }

    public void setTargetTemperature(int celsius) {
        thermostat.setTargetTemperature(celsius);
    }
}

public class BridgeCompatibilityDemo {
    public static void main(String[] args) {
        SmartLamp lamp = new SmartLamp();
        SmartPlug plug = new SmartPlug();
        SmartThermostat thermostat = new SmartThermostat();

        DimmerController dimmer = new DimmerController(lamp);
        dimmer.turnOn();
        dimmer.setBrightness(70);

        PowerController plugController = new PowerController(plug);
        plugController.turnOn();

        ThermostatController thermostatController =
                new ThermostatController(thermostat);
        thermostatController.turnOn();
        thermostatController.setTargetTemperature(22);

        // Không biên dịch: SmartPlug không hiện thực Dimmable.
        // DimmerController invalidDimmer = new DimmerController(plug);

        // Không biên dịch: SmartLamp không hiện thực TemperatureAdjustable.
        // ThermostatController invalidThermostat =
        //         new ThermostatController(lamp);
    }
}
```

Các tổ hợp hợp lệ trong ví dụ:

- `PowerController` với `SmartLamp`, `SmartPlug` hoặc `SmartThermostat`.
- `DimmerController` với `SmartLamp` hoặc một implementation khác của `Dimmable`.
- `ThermostatController` với `SmartThermostat` hoặc một implementation khác của `TemperatureAdjustable`.

Hai lời gọi bị chú thích trong `main` cho thấy trình biên dịch từ chối những cặp thiếu capability. Đây là lợi ích của việc thể hiện ràng buộc bằng kiểu: lỗi được phát hiện tại nơi lắp ghép, trước khi thao tác được gọi.

## Khi cần kiểm tra tương thích lúc chạy

Kiểm tra kiểu lúc biên dịch phù hợp khi ứng dụng biết trước các lớp và hợp đồng. Với plugin, driver hoặc cấu hình được nạp từ bên ngoài, chương trình có thể chỉ biết implementation tại thời điểm chạy. Khi đó, điểm lắp ghép cần kiểm tra cặp abstraction/implementation trước khi đưa vào sử dụng.

Có thể xây dựng một factory hoặc registry mô tả các capability mà implementation cung cấp. Quy trình nên gồm:

1. Đọc loại abstraction mà cấu hình yêu cầu và định danh implementation được chọn.
2. Lấy metadata capability hoặc hợp đồng mà implementation công bố.
3. Kiểm tra implementation có đáp ứng mọi capability bắt buộc của abstraction không.
4. Nếu hợp lệ, tạo và kết nối đối tượng; nếu không, trả lỗi cấu hình có tên capability còn thiếu và cặp đang được yêu cầu.

Ví dụ thông báo lỗi hữu ích là: `Không thể tạo DimmerController với SmartPlug: thiếu capability Dimmable`. Thông báo như vậy giúp người cấu hình biết phải chọn thiết bị khác hoặc abstraction khác.

Kiểm tra runtime chỉ nên tập trung ở composition root, factory hoặc plugin loader. Tránh để mỗi phương thức nghiệp vụ tự dò kiểu bằng nhiều nhánh `instanceof`, vì khi đó logic tương thích bị phân tán và khó kiểm tra. Nếu ma trận phụ thuộc vào quy tắc kinh doanh như gói thuê bao, khu vực hoặc phiên bản giao thức, hãy đặt quy tắc đó trong một compatibility policy rõ ràng; interface capability đơn thuần không thể diễn đạt mọi điều kiện theo ngữ cảnh.

Không nên dùng implementation giả với phương thức rỗng, trả về giá trị mặc định hoặc ném `UnsupportedOperationException` để lấp các ô không hợp lệ. Cách đó làm cho đối tượng có vẻ tương thích ở thời điểm kết nối nhưng thất bại muộn hơn khi thao tác được gọi.

## Refactor khi hệ thống đã có nhiều lớp kết hợp

Giả sử hệ thống cũ có `DimmerForLamp`, `DimmerForPlug`, `ThermostatForLamp` và `ThermostatForDevice`. Một số lớp tồn tại chỉ vì cấu trúc kế thừa cho phép tạo tổ hợp, dù tổ hợp đó không có ý nghĩa. Có thể refactor theo các bước sau:

1. **Lập ma trận tương thích từ yêu cầu thực tế.** Liệt kê từng abstraction và implementation; đánh dấu cặp hợp lệ, không hợp lệ và cặp chưa rõ. Xác nhận nguyên nhân với quy tắc nghiệp vụ hoặc khả năng kỹ thuật.
2. **Tìm capability chung và capability chuyên biệt.** Đưa thao tác bật/tắt vào `Switchable`, độ sáng vào `Dimmable`, nhiệt độ vào `TemperatureAdjustable`. Giữ mỗi interface nhỏ và có ý nghĩa.
3. **Cho concrete implementor hiện thực đúng khả năng của nó.** `SmartPlug` chỉ cần `Switchable`; `SmartLamp` hiện thực `Dimmable`; bộ điều nhiệt hiện thực `TemperatureAdjustable`.
4. **Đưa hợp đồng cần thiết vào constructor của abstraction.** `PowerController` nhận `Switchable`; `DimmerController` nhận `Dimmable`; `ThermostatController` nhận `TemperatureAdjustable`.
5. **Tập trung việc chọn cặp ở điểm lắp ghép.** Cấu hình ứng dụng hoặc factory tạo những cặp được hỗ trợ. Với cấu hình động, kiểm tra capability trước khi kết nối.
6. **Xóa các lớp tổ hợp không còn cần thiết sau khi chuyển caller.** Không giữ lớp chỉ để biểu diễn một cặp bị cấm hoặc để che giấu một thao tác không được hỗ trợ.

Sau refactor, hai chiều vẫn có thể mở rộng riêng. Thêm một loại thiết bị mới không bắt buộc phải thêm mọi loại controller; thêm một controller mới cũng không bắt buộc phải tạo phiên bản cho mọi thiết bị. Chỉ các cặp đáp ứng hợp đồng và chính sách tương thích mới được lắp ghép.

## Mở rộng một chiều mà không làm đầy ma trận

Giả sử sau này hệ thống có quạt thông minh với khả năng điều chỉnh tốc độ. Ta thêm capability và implementation tương ứng:

```java
interface SpeedAdjustable extends Switchable {
    void setSpeed(int level);
}

class SmartFan implements SpeedAdjustable {
    private boolean on;
    private int speed;

    @Override
    public void turnOn() {
        on = true;
    }

    @Override
    public void turnOff() {
        on = false;
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public void setSpeed(int level) {
        speed = Math.max(0, Math.min(5, level));
    }
}
```

Sau đó thêm `FanSpeedController extends PowerController`, nhận `SpeedAdjustable` qua constructor. `SmartFan` không cần hiện thực `Dimmable` hay `TemperatureAdjustable`; các controller độ sáng và nhiệt độ cũng không cần biết đến quạt. Đây là cách hai chiều phát triển độc lập trong phạm vi các capability tương thích.

Nếu một implementation mới hỗ trợ nhiều capability, nó có thể hiện thực nhiều interface. Ví dụ một bộ điều khiển môi trường có thể vừa điều chỉnh nhiệt độ vừa điều chỉnh tốc độ quạt. Điều đó mở rộng tập cặp hợp lệ một cách tường minh, không cần thêm lớp riêng cho từng tổ hợp.

## Phân biệt với Adapter và Strategy

| Mẫu | Vấn đề được giải quyết | Cách xử lý ma trận không đầy đủ |
|---|---|---|
| **Bridge** | Tách hai chiều biến thể để chúng có thể mở rộng độc lập. | Xác định tập cặp tương thích; dùng interface capability và kiểm tra tại điểm lắp ghép. |
| **Adapter** | Làm cho một lớp có interface hiện tại tương thích với interface client cần. | Bọc lớp cũ và chuyển đổi lời gọi; Adapter không tự quyết định mọi tổ hợp nghiệp vụ có hợp lệ hay không. |
| **Strategy** | Thay thế một thuật toán hoặc chính sách có cùng hợp đồng. | Chọn một chiến lược phù hợp cho context; Strategy không nhằm quản lý hai hệ phân cấp abstraction và implementation. |

Nếu có thư viện thiết bị cũ với `enablePower()` thay vì `turnOn()`, có thể tạo `LegacyPlugAdapter implements Switchable` để chuyển lời gọi. Adapter làm cho thư viện đáp ứng hợp đồng cần thiết; Bridge vẫn dùng hợp đồng đó để kết nối controller với implementation. Nếu cần chọn thuật toán điều khiển nhiệt độ như `EnergySavingPolicy` hoặc `ComfortPolicy`, đó là một chiều chiến lược có thể dùng Strategy bên trong controller.

## Kiểm tra thiết kế trước khi hoàn tất

Khi thiết kế Bridge với ma trận không đầy đủ, hãy kiểm tra các câu hỏi sau:

- Mỗi abstraction yêu cầu những capability nào? Có thao tác nào chỉ một số implementation hỗ trợ không?
- Mỗi concrete implementor công bố đúng capability mà nó thực sự thực hiện không?
- Các cặp không hợp lệ bị từ chối ở thời điểm biên dịch hay tại composition root trước khi chạy nghiệp vụ?
- Có phương thức rỗng, giá trị giả hoặc `UnsupportedOperationException` nào đang che giấu một cặp không tương thích không?
- Quy tắc tương thích có phụ thuộc cấu hình hoặc nghiệp vụ không, và đã được đặt ở một nơi có thể kiểm thử chưa?
- Khi thêm một abstraction hoặc implementation mới, có phải sửa hàng loạt lớp ở chiều còn lại không?

Một Bridge được thiết kế đúng không cần làm cho ma trận trở thành đầy đủ. Nó cần giữ hai chiều biến thể tách biệt, diễn đạt rõ các capability cần thiết và chỉ cho phép những tổ hợp mà hệ thống thực sự hỗ trợ.
