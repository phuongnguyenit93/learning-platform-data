# Quan hệ kế thừa bên trong từng chiều và composition giữa hai chiều

Trong mẫu thiết kế **Bridge**, mỗi chiều biến thể có một hệ kiểu riêng, còn hai hệ kiểu được nối với nhau bằng một quan hệ has-a và ủy quyền. Phía abstraction dùng kế thừa để tạo các biến thể chức năng cấp cao. Phía implementor định nghĩa hợp đồng triển khai và có thể có các lớp triển khai cụ thể kế thừa hoặc thực hiện hợp đồng đó. Một abstraction giữ tham chiếu đến implementor phù hợp và chuyển giao phần công việc thuộc về chiều triển khai.

Điểm cốt lõi của cấu trúc này là **kế thừa diễn ra bên trong từng chiều; composition kết nối hai chiều**. Nhờ vậy, ta có thể mở rộng loại chức năng và cách thực hiện mà không phải tạo một lớp con cho từng tổ hợp.

## 1. Hai hệ phân cấp và mối nối giữa chúng

Xét một thiết bị điện tử có thể được điều khiển bằng nhiều loại điều khiển từ xa. Chiều chức năng gồm điều khiển cơ bản và điều khiển nâng cao. Chiều triển khai gồm TV và radio. Điều khiển cơ bản có thể bật/tắt, tăng âm lượng và chuyển kênh; điều khiển nâng cao có thêm chức năng tắt tiếng. Cả hai loại điều khiển đều có thể làm việc với TV hoặc radio.

Bridge phân chia các vai trò như sau:

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| Abstraction | Định nghĩa thao tác cấp cao và giữ tham chiếu đến implementor | **Remote** |
| Refined Abstraction | Mở rộng hành vi điều khiển ở chiều chức năng | **BasicRemote**, **AdvancedRemote** |
| Implementor | Định nghĩa hợp đồng thao tác mà abstraction cần | **Device** |
| Concrete Implementor | Thực hiện hợp đồng theo từng loại thiết bị | **Tv**, **Radio** |

Hai quan hệ kế thừa nằm riêng trong hai hệ phân cấp:

- **BasicRemote** và **AdvancedRemote** mở rộng **Remote**. Chúng kế thừa phần điều khiển chung rồi bổ sung hoặc điều chỉnh chức năng cấp cao.
- **Tv** và **Radio** mở rộng **Device**. Chúng kế thừa trạng thái và thao tác chung của thiết bị, đồng thời cung cấp đặc điểm riêng của từng loại.

Quan hệ nối hai hệ phân cấp là **Remote** giữ một đối tượng **Device**. Khi điều khiển cần thay đổi âm lượng, **Remote** gọi thao tác trên **Device**; nó không cần biết đối tượng thực tế là TV hay radio.

~~~mermaid
classDiagram
    class Remote {
        <<Abstraction>>
        #Device device
        +togglePower()
        +volumeUp()
        +channelUp()
    }
    class BasicRemote {
        <<RefinedAbstraction>>
        +kind()
    }
    class AdvancedRemote {
        <<RefinedAbstraction>>
        +mute()
        +kind()
    }
    class Device {
        <<Implementor>>
        +enable()
        +disable()
        +setVolume(value)
        +setChannel(value)
    }
    class Tv {
        <<ConcreteImplementor>>
        +name()
    }
    class Radio {
        <<ConcreteImplementor>>
        +name()
    }

    Remote <|-- BasicRemote
    Remote <|-- AdvancedRemote
    Device <|-- Tv
    Device <|-- Radio
    Remote --> Device : has-a / delegates
~~~

Sơ đồ có ba loại đường quan hệ cần đọc đúng:

1. Mũi tên tam giác rỗng từ lớp con lên lớp cha biểu diễn kế thừa. Đây là quan hệ giữa các biến thể trong cùng một chiều.
2. Đường nối từ **Remote** đến **Device** biểu diễn việc abstraction giữ tham chiếu đến implementor. Đây là mối nối giữa hai chiều.
3. Không có lớp **TvRemote** hoặc **RadioRemote** trong thiết kế. Các tổ hợp được tạo bằng cách ghép một đối tượng ở phía điều khiển với một đối tượng ở phía thiết bị.

## 2. Kế thừa ở chiều abstraction

Abstraction định nghĩa cách client yêu cầu chức năng cấp cao. Nó có thể là một abstract class hoặc interface; trong ví dụ, **Remote** là abstract class vì các loại điều khiển chia sẻ một số thao tác và cùng giữ một tham chiếu **Device**.

**Remote** cung cấp thao tác chung như bật/tắt nguồn, tăng âm lượng và chuyển kênh. Các lớp con biểu diễn biến thể của cách điều khiển. **BasicRemote** giữ bộ thao tác cơ bản. **AdvancedRemote** mở rộng chức năng bằng thao tác tắt tiếng.

Kế thừa ở phía này có ý nghĩa khi các biến thể thực sự cùng là một loại abstraction và có thể dùng chung hợp đồng cấp cao. Lớp con nên bổ sung hành vi của điều khiển, chẳng hạn chế độ điều khiển, phím tắt hoặc quy tắc thao tác. Nó không nên chứa mã riêng để bật TV hay radio, bởi đó là trách nhiệm của chiều implementor.

Nếu các biến thể chức năng có hợp đồng hoàn toàn khác nhau và không có hành vi chung hợp lý, không cần ép chúng vào một cây kế thừa. Có thể dùng interface, các abstraction độc lập hoặc một cấu trúc khác phù hợp hơn.

## 3. Kế thừa hoặc thực hiện hợp đồng ở chiều implementor

Implementor mô tả những thao tác mà abstraction cần để hoàn thành chức năng. Trong ví dụ, **Device** cung cấp các thao tác về nguồn, âm lượng và kênh. **Tv** và **Radio** cung cấp cách thực hiện cụ thể.

Java có thể biểu diễn chiều này bằng interface:

~~~java
interface Device {
    void enable();
    void disable();
    void setVolume(int value);
    void setChannel(int value);
}
~~~

Mỗi lớp cụ thể **implements Device** và tự quyết định cách thực hiện các thao tác. Nếu nhiều thiết bị có trạng thái và hành vi chung, implementor cũng có thể là abstract class để **Tv** và **Radio** kế thừa phần dùng chung. Ví dụ bên dưới dùng abstract class để làm rõ quan hệ kế thừa ở cả hai chiều.

Điều quan trọng là abstraction chỉ biết kiểu **Device**. Nó không gọi phương thức riêng của **Tv** hoặc **Radio**, và không cần kiểm tra kiểu đối tượng bằng **instanceof** để quyết định cách điều khiển. Nếu một thiết bị mới tuân thủ hợp đồng **Device**, abstraction hiện tại có thể làm việc với thiết bị đó.

## 4. Composition nối hai chiều

**Remote** có một trường kiểu **Device**. Đây là quan hệ has-a: một điều khiển có một thiết bị đích để thao tác. Các phương thức chung của **Remote** đọc hoặc cập nhật trạng thái thông qua tham chiếu đó.

Ví dụ, **volumeUp()** không tự lưu và cập nhật một biến âm lượng riêng. Nó đọc mức âm lượng hiện tại từ **Device**, tính mức mới rồi gọi **setVolume()**. Như vậy, phần điều khiển quyết định **yêu cầu gì**, còn thiết bị quyết định **thực hiện yêu cầu đó như thế nào**.

Composition ở đây không có nghĩa phải kế thừa từ lớp của chiều còn lại. **Remote** không mở rộng **Device**, và **Tv** không mở rộng **Remote**. Hai hệ phân cấp giữ độc lập; đối tượng được kết nối bằng một tham chiếu có kiểu trừu tượng.

Trong UML, đường nối thường được thể hiện bằng association hoặc aggregation tùy cách mô hình hóa quyền sở hữu. Mẫu Bridge yêu cầu abstraction giữ và sử dụng implementor; nó không bắt buộc implementor phải có vòng đời phụ thuộc độc quyền vào abstraction. Ví dụ truyền **Device** vào constructor cho phép client quản lý vòng đời thiết bị và ghép đối tượng rõ ràng.

## 5. Ví dụ Java hoàn chỉnh

Đoạn mã sau có thể đặt trong tệp **BridgeStructureDemo.java**. Nó dùng abstract class ở mỗi chiều để thể hiện hai quan hệ kế thừa riêng biệt, đồng thời dùng composition để kết nối chúng.

~~~java
import java.util.Objects;

// Implementor: hợp đồng thao tác chung của các thiết bị.
abstract class Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

    public boolean isEnabled() {
        return enabled;
    }

    public void enable() {
        enabled = true;
    }

    public void disable() {
        enabled = false;
    }

    public int getVolume() {
        return volume;
    }

    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }

    public int getChannel() {
        return channel;
    }

    public void setChannel(int value) {
        channel = Math.max(1, value);
    }

    public abstract String name();
}

// Concrete Implementors: mỗi lớp cung cấp một loại thiết bị.
final class Tv extends Device {
    @Override
    public String name() {
        return "TV";
    }
}

final class Radio extends Device {
    @Override
    public String name() {
        return "Radio";
    }
}

// Abstraction: giữ Device và ủy quyền các thao tác thiết bị.
abstract class Remote {
    protected final Device device;

    protected Remote(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public void togglePower() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    public String deviceName() {
        return device.name();
    }

    public abstract String kind();
}

// Refined Abstractions: các biến thể ở chiều chức năng.
final class BasicRemote extends Remote {
    public BasicRemote(Device device) {
        super(device);
    }

    @Override
    public String kind() {
        return "Điều khiển cơ bản";
    }
}

final class AdvancedRemote extends Remote {
    public AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        device.setVolume(0);
    }

    @Override
    public String kind() {
        return "Điều khiển nâng cao";
    }
}

public class BridgeStructureDemo {
    public static void main(String[] args) {
        // Ghép hai biến thể thuộc hai chiều khác nhau.
        BasicRemote tvRemote = new BasicRemote(new Tv());
        AdvancedRemote radioRemote = new AdvancedRemote(new Radio());

        tvRemote.togglePower();
        tvRemote.volumeUp();
        tvRemote.channelUp();

        radioRemote.togglePower();
        radioRemote.volumeUp();
        radioRemote.mute();

        System.out.println(tvRemote.kind() + " -> "
                + tvRemote.deviceName());
        System.out.println("TV volume: "
                + tvRemote.device.getVolume());

        System.out.println(radioRemote.kind() + " -> "
                + radioRemote.deviceName());
        System.out.println("Radio volume: "
                + radioRemote.device.getVolume());
    }
}
~~~

Hãy lần theo từng quan hệ trong mã:

- **BasicRemote** và **AdvancedRemote** mở rộng **Remote**, tạo cây kế thừa của chiều chức năng.
- **Tv** và **Radio** mở rộng **Device**, tạo cây kế thừa của chiều thiết bị.
- Trường **Remote.device** có kiểu **Device**, nên **Remote** không phụ thuộc vào lớp cụ thể **Tv** hoặc **Radio**.
- Constructor của các lớp điều khiển nhận **Device**. Client quyết định ghép thiết bị nào với loại điều khiển nào.
- **togglePower()**, **volumeUp()** và **channelUp()** gọi phương thức qua **Device**. Đây là delegation qua composition.
- **mute()** chỉ thuộc **AdvancedRemote**, vì đó là một tính năng của loại điều khiển. Nó vẫn thao tác lên thiết bị thông qua hợp đồng **Device**.

Hai đối tượng được tạo trong **main** minh họa hai tổ hợp: điều khiển cơ bản với TV và điều khiển nâng cao với radio. Có thể tạo **AdvancedRemote(new Tv())** hoặc **BasicRemote(new Radio())** mà không cần thêm lớp kết hợp nào.

## 6. Vì sao không tạo lớp con cho từng tổ hợp

Giả sử có 3 loại điều khiển và 4 loại thiết bị. Nếu mỗi lớp phải đại diện cho một tổ hợp, thiết kế có thể cần tới 3 × 4 = 12 lớp như **BasicTvRemote**, **BasicRadioRemote**, **AdvancedTvRemote** và **AdvancedRadioRemote**. Khi thêm loại điều khiển hoặc thiết bị, số lớp kết hợp tiếp tục tăng.

Với Bridge, ta tổ chức các biến thể trong từng chiều riêng. Ví dụ có 3 lớp điều khiển và 4 lớp thiết bị thì số lớp biến thể cốt lõi xấp xỉ 3 + 4, ngoài các lớp abstraction/implementor chung. Các tổ hợp được tạo bằng cách kết nối đối tượng lúc khởi tạo.

| Khi thêm... | Cách gộp hai chiều vào một cây lớp | Cách tổ chức bằng Bridge |
|---|---|---|
| Một loại điều khiển | Tạo lớp kết hợp mới cho từng thiết bị | Thêm refined abstraction |
| Một loại thiết bị | Tạo lớp kết hợp mới cho từng điều khiển | Thêm concrete implementor |
| Một tổ hợp được phép | Cần một lớp riêng cho tổ hợp | Ghép hai đối tượng ở nơi tạo đối tượng |

Không phải mọi hệ thống đều cần Bridge. Nếu chỉ có một loại điều khiển và một loại thiết bị, hai chiều không có khả năng thay đổi độc lập hoặc không dự kiến mở rộng, cấu trúc nhiều lớp có thể làm tăng độ phức tạp mà không đem lại lợi ích tương xứng.

## 7. Thay thế implementor và quản lý đối tượng

Vì **Remote** phụ thuộc vào kiểu **Device**, cùng một refined abstraction có thể làm việc với nhiều concrete implementor. Ở ví dụ trên, ta tạo điều khiển với thiết bị mong muốn ngay tại constructor. Đây là hình thức thay thế cách triển khai tại thời điểm tạo đối tượng.

Trường **device** được khai báo **final**, vì vậy thiết bị gắn với điều khiển không thể đổi sau khi đối tượng được tạo. Điều này giúp mối ghép ổn định và dễ hiểu. Nếu yêu cầu sản phẩm cần chuyển thiết bị đích khi chương trình đang chạy, có thể thay trường bằng một tham chiếu có thể cập nhật và cung cấp phương thức thay thế với kiểm tra phù hợp. Khả năng thay đổi nóng là một quyết định bổ sung của thiết kế, không phải điều kiện để cấu trúc Bridge được xem là Bridge.

Một cách khác là tạo một refined abstraction mới với implementor khác. Cách này phù hợp khi việc đổi thiết bị cũng có nghĩa là tạo một phiên điều khiển mới. Dù chọn cách nào, abstraction vẫn nên làm việc qua kiểu **Device** để không phụ thuộc vào lớp cụ thể.

Với dependency injection, constructor là điểm ghép nối tự nhiên: factory hoặc composition root tạo **Tv**/**Radio**, sau đó truyền vào **BasicRemote**/**AdvancedRemote**. Quyết định ghép lớp cụ thể nằm ở tầng khởi tạo ứng dụng; các lớp nghiệp vụ chỉ nhìn thấy hợp đồng trừu tượng.

## 8. Các lỗi cấu trúc thường gặp

- **Kế thừa chéo giữa hai chiều.** Tạo **TvRemote extends Tv** hoặc **AdvancedTvRemote extends BasicTvRemote** làm lẫn quan hệ chức năng và thiết bị. Hãy giữ hai cây riêng rồi nối bằng tham chiếu **Device**.
- **Abstraction giữ lớp cụ thể.** Khai báo **private Tv tv** trong **Remote** khiến abstraction không thể làm việc với radio. Trường phụ thuộc nên dùng kiểu implementor chung.
- **Concrete implementor phụ thuộc vào refined abstraction.** Nếu **Tv** phải biết **AdvancedRemote** là gì, chiều triển khai đã bị kéo ngược vào chiều chức năng.
- **Đặt tính năng sai chiều.** **mute()** là khả năng của loại điều khiển trong ví dụ; thao tác thực thi việc thay đổi âm lượng vẫn thuộc **Device**. Nếu thiết bị có quy tắc âm thanh riêng, quy tắc đó được xử lý bên phía implementor.
- **Để abstraction kiểm tra lớp cụ thể.** Các nhánh như **if (device instanceof Tv)** thường cho thấy hợp đồng **Device** chưa cung cấp đúng thao tác mà abstraction cần.
- **Tạo quá nhiều lớp chung không có hành vi chung.** Chỉ giữ abstract class khi có hợp đồng hoặc trạng thái chung có ý nghĩa. Nếu không, interface có thể đơn giản và linh hoạt hơn.

## 9. Tự kiểm tra sơ đồ

Một ứng dụng có nhiều loại trình xem nội dung như trình xem cơ bản và trình xem có chú thích. Nội dung có thể đến từ tệp cục bộ, máy chủ hoặc bộ nhớ đệm. Nếu dùng Bridge, hãy xác định:

1. Hai lớp nào thuộc chiều abstraction?
2. Kiểu implementor nào mô tả thao tác lấy nội dung?
3. Lớp nào kế thừa trong từng chiều?
4. Trường nào nối hai chiều bằng composition?

**Gợi ý:** Trình xem cơ bản và trình xem có chú thích là các refined abstraction cùng mở rộng **Viewer**. Các nguồn nội dung thực hiện hợp đồng **ContentSource**, chẳng hạn **LocalFileSource**, **RemoteSource** và **CacheSource**. **Viewer** giữ một **ContentSource** và gọi nó để lấy nội dung. Một trình xem có chú thích có thể kết hợp với bất kỳ nguồn nội dung nào đáp ứng hợp đồng, miễn là tổ hợp đó được ứng dụng cho phép.

Khi đọc một sơ đồ Bridge, hãy xác định trước hai cây kiểu, đánh dấu các quan hệ kế thừa hoặc thực hiện interface trong từng cây, rồi tìm tham chiếu từ abstraction đến implementor. Nếu bạn phải tạo một lớp mới chỉ để ghép một biến thể chức năng với một biến thể triển khai, hãy kiểm tra xem mối ghép đó có thể được biểu diễn bằng composition và delegation hay không.
