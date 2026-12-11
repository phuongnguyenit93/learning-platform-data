# Ý nghĩa của abstraction và implementation trong Bridge so với từ khóa của Java

Trong mẫu thiết kế Bridge, **abstraction** và **implementation** là hai vai trò ở mức thiết kế. Abstraction mô tả hành vi cấp cao mà ứng dụng muốn sử dụng; implementation cung cấp các thao tác nền tảng để hành vi đó hoạt động trên những nền tảng, thiết bị hoặc cơ chế khác nhau. Bridge nối hai phía bằng composition để mỗi phía có thể phát triển độc lập.

Hai từ này dễ gây nhầm lẫn với từ khóa **abstract** và **implements** của Java. Chúng có liên quan về cách ta thường cài đặt mẫu, nhưng không đồng nghĩa: Bridge là một cách tổ chức các lớp và mối quan hệ giữa chúng, còn **abstract** và **implements** là cú pháp của ngôn ngữ.

## 1. Vì sao Bridge tách abstraction và implementation?

Giả sử ta xây dựng bộ điều khiển cho nhiều thiết bị. Người dùng cần các thao tác cấp cao như bật/tắt nguồn, tăng âm lượng hoặc tắt tiếng. Các thiết bị như TV và radio lại có cách thực hiện những thao tác đó riêng.

Nếu dùng kế thừa để kết hợp mọi biến thể, số lớp có thể tăng rất nhanh:

| Loại điều khiển | Thiết bị | Lớp kết hợp nếu thiết kế bằng kế thừa |
|---|---|---|
| Điều khiển cơ bản | TV | BasicRemoteForTv |
| Điều khiển nâng cao | TV | AdvancedRemoteForTv |
| Điều khiển cơ bản | Radio | BasicRemoteForRadio |
| Điều khiển nâng cao | Radio | AdvancedRemoteForRadio |

Khi bổ sung một kiểu điều khiển hoặc một thiết bị, ta lại phải tạo thêm các lớp kết hợp. Với **m** kiểu abstraction và **n** kiểu implementation, cách kết hợp trực tiếp có thể dẫn đến khoảng **m × n** lớp.

Bridge chia vấn đề thành hai chiều:

- **Chiều abstraction:** các chức năng mà phía người dùng nhìn thấy, chẳng hạn điều khiển cơ bản và điều khiển nâng cao.
- **Chiều implementation:** cách các thao tác nền tảng được thực hiện, chẳng hạn trên TV hoặc radio.

Mỗi chiều có hệ phân cấp riêng. Abstraction giữ một tham chiếu đến implementation và ủy quyền các thao tác phù hợp cho đối tượng đó. Nhờ vậy, ta có thể kết hợp một kiểu điều khiển với nhiều thiết bị mà không cần tạo lớp riêng cho từng cặp.

## 2. Abstraction là gì trong Bridge?

**Abstraction** là lớp hoặc giao diện đại diện cho chức năng cấp cao mà client sử dụng. Nó quyết định API mà client nhìn thấy và điều phối cách gọi các thao tác nền tảng.

Ví dụ, **RemoteControl** cung cấp **togglePower()** và **volumeUp()**. Client chỉ cần biết cách dùng điều khiển; nó không cần biết thiết bị đang là TV hay radio.

Trong cấu trúc Bridge:

- **Abstraction** định nghĩa API cấp cao và giữ tham chiếu đến một đối tượng thuộc vai trò **Implementor**.
- **RefinedAbstraction** mở rộng hoặc chuyên biệt hóa hành vi của **Abstraction**. Ví dụ, **AdvancedRemoteControl** bổ sung thao tác tắt tiếng.
- Abstraction thường ủy quyền một phần công việc cho đối tượng implementation mà nó đang nắm giữ.

Abstraction không nhất thiết phải là một lớp trừu tượng trong Java. Nó có thể là một lớp thông thường, một **abstract class** hoặc một **interface**, tùy thiết kế. Điều quyết định vai trò của nó là vị trí trong cấu trúc Bridge: nó đại diện cho API cấp cao và kết nối với phía implementation.

## 3. Implementation là gì trong Bridge?

**Implementation** là phía cung cấp các thao tác nền tảng mà abstraction cần để thực hiện hành vi của mình. Trong mô tả GoF, vai trò giao tiếp này thường được gọi là **Implementor**.

Ví dụ, abstraction **RemoteControl** cần một hợp đồng để bật/tắt thiết bị và đọc hoặc thay đổi âm lượng. Giao diện **Device** định nghĩa hợp đồng đó. **Tv** và **Radio** là các **ConcreteImplementor**, mỗi lớp thực hiện hợp đồng theo cách phù hợp với thiết bị.

Implementation trong Bridge không có nghĩa là toàn bộ mã cài đặt phải nằm trong một lớp cụ thể duy nhất. Thông thường, **Implementor** là một interface hoặc abstract class mô tả những thao tác mà abstraction cần; các **ConcreteImplementor** mới cung cấp cách thực hiện cụ thể.

## 4. Cấu trúc và quan hệ giữa hai phía

Sơ đồ dưới đây thể hiện các vai trò thường gặp:

~~~mermaid
classDiagram
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +operation()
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
    Abstraction *--> Implementor : giữ tham chiếu
    RefinedAbstraction --|> Abstraction
    ConcreteImplementorA ..|> Implementor
    ConcreteImplementorB ..|> Implementor
~~~

Có hai loại quan hệ khác nhau:

1. **RefinedAbstraction** kế thừa **Abstraction** để mở rộng phía API cấp cao.
2. **Abstraction** chứa tham chiếu đến **Implementor** để sử dụng một implementation. Đây là quan hệ composition/ủy quyền, không phải kế thừa giữa hai phía.

Các **ConcreteImplementor** cùng tuân theo hợp đồng **Implementor**, nên abstraction không phải phụ thuộc trực tiếp vào từng lớp thiết bị cụ thể.

## 5. Ví dụ Bridge bằng Java

Ví dụ sau xây dựng hai loại điều khiển và hai thiết bị. **RemoteControl** là abstraction; **AdvancedRemoteControl** là refined abstraction; **Device** là implementor; **Tv** và **Radio** là concrete implementor.

~~~java
import java.util.Objects;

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

    @Override
    public void powerOn() {
        on = true;
        System.out.println("TV: bật nguồn");
    }

    @Override
    public void powerOff() {
        on = false;
        System.out.println("TV: tắt nguồn");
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
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: âm lượng = " + this.volume);
    }
}

final class Radio implements Device {
    private boolean on;
    private int volume = 10;

    @Override
    public void powerOn() {
        on = true;
        System.out.println("Radio: bật nguồn");
    }

    @Override
    public void powerOff() {
        on = false;
        System.out.println("Radio: tắt nguồn");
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
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("Radio: âm lượng = " + this.volume);
    }
}

class RemoteControl {
    private Device device;

    RemoteControl(Device device) {
        connect(device);
    }

    public void connect(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public void togglePower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.getVolume() + 10));
    }

    protected void setVolume(int volume) {
        device.setVolume(volume);
    }
}

final class AdvancedRemoteControl extends RemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        RemoteControl basic = new RemoteControl(new Tv());
        basic.togglePower();
        basic.volumeUp();

        // Có thể kết nối cùng kiểu điều khiển với implementation khác.
        basic.connect(new Radio());
        basic.togglePower();
        basic.volumeUp();

        AdvancedRemoteControl advanced =
                new AdvancedRemoteControl(new Tv());
        advanced.togglePower();
        advanced.mute();
    }
}
~~~

### Đọc ví dụ theo vai trò

| Thành phần | Vai trò Bridge | Trách nhiệm |
|---|---|---|
| **RemoteControl** | Abstraction | Cung cấp thao tác điều khiển cấp cao |
| **AdvancedRemoteControl** | RefinedAbstraction | Bổ sung hành vi như **mute()** |
| **Device** | Implementor | Khai báo các thao tác thiết bị mà abstraction cần |
| **Tv** | ConcreteImplementor | Thực hiện hợp đồng cho TV |
| **Radio** | ConcreteImplementor | Thực hiện hợp đồng cho radio |

Điểm kết nối nằm ở trường **device** trong **RemoteControl**. Lớp điều khiển gọi các phương thức của **Device**; đối tượng thực tế nhận lời gọi là **Tv** hoặc **Radio**. Phía điều khiển không cần chứa nhánh **if** để kiểm tra loại thiết bị.

**AdvancedRemoteControl** kế thừa **RemoteControl**, nhưng không cần biết thiết bị cụ thể. Nó dùng thao tác được cung cấp ở phía abstraction, còn thao tác đặt âm lượng cuối cùng được ủy quyền đến **Device**.

Lệnh **basic.connect(new Radio())** cho thấy có thể thay implementation trong lúc chạy. Trong một thiết kế khác, ta cũng có thể cố định implementation ngay khi khởi tạo và không cung cấp phương thức đổi thiết bị. Bridge không bắt buộc phải hỗ trợ thay thế lúc chạy; yêu cầu cốt lõi là hai chiều có thể được phát triển và kết hợp độc lập.

## 6. Abstraction và implementation khác gì abstract và implements của Java?

Đây là điểm cần phân biệt rõ khi đọc tài liệu hoặc đặt tên lớp:

| Khái niệm | Ý nghĩa | Có bắt buộc dùng cú pháp Java tương ứng không? |
|---|---|---|
| Abstraction trong Bridge | Vai trò API cấp cao, điều phối hành vi và giữ tham chiếu đến implementor | Không. Có thể là lớp thường, abstract class hoặc interface |
| Implementation/Implementor trong Bridge | Vai trò hợp đồng cho các thao tác nền tảng mà abstraction sử dụng | Không. Thường là interface hoặc abstract class, nhưng tên vai trò không phải từ khóa |
| **abstract** | Từ khóa khai báo lớp hoặc phương thức trừu tượng trong Java | Có, khi muốn khai báo lớp/phương thức theo cú pháp đó |
| **implements** | Từ khóa để một lớp khai báo rằng nó thực hiện một interface | Có, khi lớp Java triển khai interface |

Ví dụ:

- **RemoteControl** có thể là lớp Java bình thường nhưng vẫn giữ vai trò **Abstraction** của Bridge.
- **Device** có thể là interface và giữ vai trò **Implementor**.
- **Tv implements Device** dùng từ khóa **implements** để tuân thủ hợp đồng Java. Vì vậy **Tv** là một **ConcreteImplementor**.
- **AdvancedRemoteControl extends RemoteControl** dùng **extends** cho quan hệ giữa hai abstraction. Quan hệ kế thừa này không biến **AdvancedRemoteControl** thành implementation.

Nói cách khác, hãy xác định vai trò dựa trên trách nhiệm và quan hệ của lớp trong thiết kế. Đừng kết luận rằng một lớp là abstraction chỉ vì tên hoặc khai báo của nó có từ khóa **abstract**; cũng đừng cho rằng mọi lớp có **implements** đều là phía implementation của một Bridge. Một lớp có thể triển khai interface trong nhiều mẫu thiết kế khác nhau.

## 7. Bridge khác Adapter và Strategy như thế nào?

Ba mẫu này đều có thể dùng interface và composition, nhưng giải quyết các vấn đề khác nhau:

| Mẫu | Vấn đề chính | Câu hỏi thiết kế |
|---|---|---|
| Bridge | Hai chiều biến thể cần phát triển độc lập | Làm sao để API cấp cao kết hợp được với nhiều implementation? |
| Adapter | Hai giao diện hiện có không tương thích | Làm sao để client đang dùng giao diện A gọi được thành phần chỉ cung cấp giao diện B? |
| Strategy | Một hành vi có nhiều thuật toán có thể thay thế | Làm sao để thay thuật toán mà không sửa context? |

Adapter thường được đưa vào để kết nối các thành phần đã có nhưng không khớp giao diện. Bridge thường được thiết kế ngay từ đầu để tách hai chiều thay đổi. Strategy tập trung đóng gói một họ thuật toán; nó không nhất thiết tạo ra hai hệ phân cấp độc lập như Bridge.

Một hệ thống có thể dùng nhiều mẫu cùng lúc. Ví dụ, một Bridge có thể sử dụng Strategy bên trong một concrete implementation. Hãy chọn mẫu theo nguyên nhân thay đổi của hệ thống, không chỉ theo việc mã có interface hoặc composition.

## 8. Khi nào nên dùng Bridge?

Bridge phù hợp khi:

- Có hai chiều biến thể độc lập, chẳng hạn loại điều khiển và loại thiết bị, giao diện báo cáo và định dạng xuất, hoặc API dịch vụ và nhà cung cấp dịch vụ.
- Cả hai chiều đều có khả năng mở rộng trong tương lai.
- Nếu ghép mọi biến thể bằng kế thừa, số lớp kết hợp sẽ tăng theo tích của số biến thể ở mỗi chiều.
- Muốn abstraction phụ thuộc vào hợp đồng ổn định thay vì phụ thuộc trực tiếp vào từng lớp triển khai.

Bridge có thể làm thiết kế ban đầu nhiều lớp và nhiều interface hơn. Nếu hệ thống chỉ có một abstraction và một implementation ổn định, việc thêm Bridge có thể tạo độ phức tạp không cần thiết. Hãy dùng nó khi hai chiều thay đổi độc lập là nhu cầu thực tế.

## 9. Những nhầm lẫn thường gặp

**Cho rằng Bridge bắt buộc phải có abstract class.** Không đúng. Vai trò abstraction có thể được cài đặt bằng lớp thường hoặc interface. Từ khóa Java không quyết định mẫu thiết kế.

**Cho rằng implementation phải là một lớp cụ thể.** Trong cấu trúc phổ biến, **Implementor** là hợp đồng; các lớp cụ thể như **Tv** và **Radio** mới thực hiện hợp đồng đó.

**Dùng kế thừa để nối abstraction với implementation.** Nếu **RemoteControlForTv** kế thừa **Tv**, hai chiều lại bị ghép chặt. Bridge dùng composition: **RemoteControl** giữ một **Device**.

**Nhầm Bridge với việc chỉ tiêm dependency.** Dependency injection có thể là cách cung cấp đối tượng **Implementor**, nhưng chỉ tiêm một dependency chưa đủ để tạo thành Bridge. Thiết kế cần có hai chiều trách nhiệm có thể phát triển độc lập.

**Đưa logic phân nhánh theo từng implementation vào abstraction.** Nếu **RemoteControl** liên tục kiểm tra **instanceof Tv** hoặc **instanceof Radio**, abstraction đang biết quá nhiều về concrete implementor. Hãy đặt thao tác riêng của từng loại vào lớp triển khai phù hợp và giữ hợp đồng chung ở **Device**.

## 10. Tự kiểm tra thiết kế

Khi đọc hoặc refactor một thiết kế theo Bridge, hãy thử trả lời:

1. Client đang sử dụng API cấp cao nào? Đó là phía abstraction.
2. Những thao tác nền tảng nào API cấp cao cần gọi? Chúng tạo thành hợp đồng implementor.
3. Có ít nhất hai cách triển khai hợp đồng đó hoặc khả năng thực tế sẽ có thêm cách triển khai không?
4. Có thể thêm một biến thể abstraction mà không sửa các concrete implementor không?
5. Có thể thêm một concrete implementor mà không phải tạo lại mọi lớp abstraction không?
6. Mối nối giữa hai phía có phải là tham chiếu/ủy quyền qua composition không?

Nếu các câu trả lời cho thấy hai chiều có thể thay đổi độc lập, Bridge có thể là lựa chọn phù hợp. Khi giải thích mã Java, hãy gọi tên vai trò thiết kế trước, rồi mới chỉ ra cú pháp như **abstract**, **interface**, **implements** hoặc **extends** đang được dùng để cài đặt vai trò đó.
