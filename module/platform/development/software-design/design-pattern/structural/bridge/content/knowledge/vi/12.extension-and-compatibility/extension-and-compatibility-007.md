# Duy trì tương thích nguồn và hành vi khi tiến hóa API Java

## Vì sao tiến hóa API cần được kiểm soát?

Bridge tách hai chiều thay đổi: phía **Abstraction** biểu diễn hành vi cấp cao mà client sử dụng; phía **Implementor** định nghĩa hợp đồng để thực hiện hành vi đó. Theo thời gian, cả hai phía đều có thể cần thêm khả năng. Một thay đổi nhỏ trong interface Implementor có thể ảnh hưởng đến mọi Concrete Implementor, kể cả các lớp do nhóm khác hoặc thư viện bên ngoài cung cấp.

Ví dụ, một hệ thống điều khiển thiết bị ban đầu chỉ cần bật và tắt nguồn:

```java
interface PowerDevice {
    void powerOn();
    void powerOff();
}
```

Sau đó, sản phẩm muốn thêm âm lượng, chuyển kênh và tắt tiếng. Nếu thêm tất cả phương thức vào `PowerDevice`, mọi thiết bị cũ phải triển khai chúng. Máy chiếu không có âm thanh có thể phải viết `mute()` rỗng hoặc ném `UnsupportedOperationException`; một thiết bị chỉ có nguồn lại phải giả vờ có điều khiển kênh.

Một API được tiến hóa tốt cần giữ cho client hiện có tiếp tục biên dịch và chạy khi có thể, đồng thời cho phép các implementation mới cung cấp năng lực mới. Để làm được điều đó, cần phân biệt ba loại tương thích và xác định thay đổi nào đang tác động đến hợp đồng Bridge.

## Ba loại tương thích cần phân biệt

| Loại tương thích | Câu hỏi cần trả lời | Ví dụ thay đổi có thể gây lỗi |
|---|---|---|
| **Tương thích nguồn (source compatibility)** | Mã nguồn client và Concrete Implementor cũ có biên dịch lại mà không cần sửa không? | Thêm phương thức abstract vào interface khiến lớp triển khai cũ thiếu phương thức; thêm overload có thể làm lời gọi cũ trở nên mơ hồ. |
| **Tương thích nhị phân (binary compatibility)** | Tệp `.class` đã biên dịch có tiếp tục liên kết và chạy với thư viện mới không? | Xóa hoặc đổi chữ ký phương thức mà bytecode cũ gọi; thêm phương thức abstract vào interface cũ rồi gọi phương thức đó trên implementation cũ có thể dẫn đến `AbstractMethodError`. |
| **Tương thích hành vi (behavioral compatibility)** | Client có còn quan sát được hành vi mà hợp đồng trước đó cam kết không? | Đổi đơn vị âm lượng, đổi ý nghĩa giá trị trả về, thay quy tắc xử lý lỗi hoặc thay thứ tự thao tác. |

Ba loại tương thích không đồng nghĩa với nhau. Một thư viện có thể vẫn tương thích nhị phân nhưng làm thay đổi hành vi. Ngược lại, một thay đổi có thể khiến mã nguồn không biên dịch lại nhưng các client đã biên dịch vẫn chạy được nếu đường gọi cũ chưa bị thay đổi. Khi phát hành thư viện Java, cần xem xét riêng cả ba góc độ.

## Vì sao thêm phương thức abstract vào Implementor có thể phá vỡ client?

Giả sử phiên bản đầu của API có `PowerDevice`:

```java
public interface PowerDevice {
    void powerOn();
    void powerOff();
}

public final class Projector implements PowerDevice {
    @Override
    public void powerOn() { /* gửi lệnh bật máy chiếu */ }

    @Override
    public void powerOff() { /* gửi lệnh tắt máy chiếu */ }
}
```

Một thư viện bên thứ ba có thể đã biên dịch `Projector` và phát hành tệp `.jar`. Nếu phiên bản tiếp theo sửa `PowerDevice` thành:

```java
public interface PowerDevice {
    void powerOn();
    void powerOff();
    void setBrightness(int level); // Phương thức abstract mới
}
```

Mã nguồn `Projector` cũ không còn biên dịch khi được biên dịch lại vì thiếu `setBrightness`. Một tệp `.class` cũ có thể vẫn được nạp, nhưng khi client gọi `setBrightness()` trên đối tượng `Projector` đó, JVM không tìm thấy phần triển khai và có thể ném `AbstractMethodError`.

Vấn đề thiết kế sâu hơn là không phải mọi `PowerDevice` đều có độ sáng. Interface cũ mô tả năng lực nguồn; thêm độ sáng vào đó đã làm thay đổi ý nghĩa của hợp đồng và ép các implementation không liên quan phải nhận trách nhiệm mới.

## Mở rộng bằng capability interface riêng

Nếu độ sáng là năng lực tùy chọn, hãy tạo interface mới cho năng lực đó. Giữ nguyên `PowerDevice` để các implementation cũ tiếp tục đáp ứng hợp đồng nguồn.

```java
public interface BrightnessDevice extends PowerDevice {
    // Hợp đồng: mức độ sáng nằm trong khoảng 0..100.
    int getBrightness();
    void setBrightness(int level);
}
```

Chỉ các thiết bị có thể điều chỉnh độ sáng mới triển khai `BrightnessDevice`. Một máy chiếu hỗ trợ độ sáng có thể triển khai interface này; một ổ cắm thông minh chỉ bật/tắt vẫn chỉ cần `PowerDevice`.

Abstraction mới cũng khai báo đúng năng lực mà nó cần:

```java
public class PowerRemote<D extends PowerDevice> {
    private final D device;

    public PowerRemote(D device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }
}

public final class BrightnessRemote<D extends BrightnessDevice>
        extends PowerRemote<D> {
    private final D brightnessDevice;

    public BrightnessRemote(D device) {
        super(device);
        this.brightnessDevice = device;
    }

    public void brighter() {
        long requested = (long) brightnessDevice.getBrightness() + 10;
        int bounded = (int) Math.max(0, Math.min(100, requested));
        brightnessDevice.setBrightness(bounded);
    }
}
```

`PowerRemote` vẫn dùng được với mọi thiết bị cũ triển khai `PowerDevice`. `BrightnessRemote` chỉ có thể được tạo với kiểu đáp ứng `BrightnessDevice`; lỗi ghép nhầm thiết bị được phát hiện lúc biên dịch. Hai hệ phân cấp tiếp tục kết nối bằng composition và interface.

```mermaid
classDiagram
    class PowerDevice {
        <<interface>>
        +powerOn()
        +powerOff()
    }
    class BrightnessDevice {
        <<interface>>
        +getBrightness() int
        +setBrightness(level)
    }
    class LegacyOutlet
    class SmartProjector
    class PowerRemote~D~
    class BrightnessRemote~D~

    PowerDevice <|.. LegacyOutlet
    PowerDevice <|-- BrightnessDevice
    BrightnessDevice <|.. SmartProjector
    PowerRemote <|-- BrightnessRemote
    PowerRemote --> PowerDevice : giữ Implementor
    BrightnessRemote ..> BrightnessDevice : yêu cầu thêm năng lực
```

Đây là cách mở rộng thường phù hợp với Bridge: bổ sung một nhánh capability cho phía Implementor và một Refined Abstraction cho client cần capability đó, thay vì làm hợp đồng cũ rộng dần.

## Khi nào có thể dùng default method?

Java cho phép interface khai báo `default` method. Đây là công cụ hữu ích khi hành vi mới có thể được suy ra một cách đúng đắn từ các thao tác cũ mà mọi implementation đã cam kết cung cấp.

Ví dụ, giả sử `VolumeDevice` đã có `getVolume()` và `setVolume(int)`. Hợp đồng quy định mức âm lượng nằm trong khoảng từ 0 đến 100 và `setVolume()` luôn giới hạn giá trị vào khoảng đó. Ta có thể thêm một thao tác điều chỉnh mặc định:

```java
public interface VolumeDevice extends PowerDevice {
    int getVolume();

    // Hợp đồng: giá trị được giới hạn trong khoảng 0..100.
    void setVolume(int level);

    default void adjustVolume(int delta) {
        long requested = (long) getVolume() + delta;
        int bounded = (int) Math.max(0, Math.min(100, requested));
        setVolume(bounded);
    }
}
```

`adjustVolume()` được xây dựng từ hai thao tác đã có và giữ đúng quy tắc giới hạn của hợp đồng. Implementation cũ của `VolumeDevice` không cần thêm mã để có phương thức mới.

Default method chỉ phù hợp khi có một hành vi mặc định có ý nghĩa cho mọi implementation của interface. Không nên thêm phương thức mặc định rỗng hoặc luôn ném `UnsupportedOperationException` chỉ để tránh sửa các lớp cũ. Ví dụ, không thể mặc định `mute()` cho mọi `PowerDevice` vì một số thiết bị không có loa hoặc đầu ra âm thanh.

Default method cũng có những giới hạn cần lưu ý:

- Một lớp triển khai nhiều interface có thể gặp xung đột nếu các interface cung cấp default method cùng chữ ký mà không có quy tắc phân giải rõ ràng.
- Một phương thức cùng chữ ký đã được kế thừa từ lớp cha có thể được ưu tiên hơn default method của interface.
- Default method gọi nhiều thao tác riêng rẽ không tự động trở thành thao tác nguyên tử. Nếu cần bảo đảm đồng thời, Implementor phải cung cấp thao tác nguyên tử hoặc cơ chế đồng bộ phù hợp.
- Thêm default method vào interface vẫn có thể làm mã nguồn client gặp xung đột khi client có phương thức cùng chữ ký hoặc triển khai nhiều interface liên quan.

Vì vậy, hãy dùng default method để bổ sung tiện ích có thể suy ra từ hợp đồng hiện tại, không dùng nó để che giấu một năng lực mới mà chỉ một số implementation có.

## Giữ implementation cũ bằng Adapter

Một thư viện có thể đã cung cấp nhiều Concrete Implementor cũ. Ta không nhất thiết phải sửa mã nguồn của chúng nếu có thể chuyển đổi API cũ sang capability interface mới một cách trung thực.

Giả sử thư viện điều khiển radio cũ có API:

```java
final class LegacyRadio {
    void turnOn() { /* bật radio */ }
    void turnOff() { /* tắt radio */ }
    boolean isOn() { return true; }
    int getLevel() { return 12; }       // Thang 0..30
    void setLevel(int level) { /* đặt mức 0..30 */ }
}
```

API này không triển khai `VolumeDevice`, nhưng nó có hành vi tương đương. Một Adapter có thể chuyển đổi tên phương thức và thang đo:

```java
interface PowerDevice {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

interface VolumeDevice extends PowerDevice {
    int getVolume();              // Thang chuẩn 0..100
    void setVolume(int level);    // Nhận giá trị 0..100

    default void adjustVolume(int delta) {
        long requested = (long) getVolume() + delta;
        setVolume((int) Math.max(0, Math.min(100, requested)));
    }
}

final class LegacyRadioAdapter implements VolumeDevice {
    private final LegacyRadio adaptee;

    LegacyRadioAdapter(LegacyRadio adaptee) {
        this.adaptee = java.util.Objects.requireNonNull(adaptee);
    }

    @Override
    public void powerOn() {
        adaptee.turnOn();
    }

    @Override
    public void powerOff() {
        adaptee.turnOff();
    }

    @Override
    public boolean isPoweredOn() {
        return adaptee.isOn();
    }

    @Override
    public int getVolume() {
        return (int) Math.round(adaptee.getLevel() * 100.0 / 30.0);
    }

    @Override
    public void setVolume(int level) {
        int normalized = Math.max(0, Math.min(100, level));
        int legacyLevel = (int) Math.round(normalized * 30.0 / 100.0);
        adaptee.setLevel(legacyLevel);
    }
}
```

`LegacyRadioAdapter` triển khai capability interface mới và ủy quyền đến đối tượng `LegacyRadio`. Client sử dụng adapter như một `VolumeDevice`; lớp cũ không phải thay đổi. Việc chuyển đổi thang đo là một phần của Adapter và cần được kiểm thử vì phép ánh xạ giữa 31 mức cũ và 101 mức chuẩn có thể làm tròn.

Adapter chỉ hợp lệ khi hành vi cũ thực sự có thể ánh xạ sang hợp đồng mới. Nếu thiết bị không có âm lượng, không có cách chuyển đổi trung thực nào để tạo ra `VolumeDevice`.

## Những thay đổi có nguy cơ phá vỡ tương thích

| Thay đổi API | Ảnh hưởng thường gặp | Cách cân nhắc trong Bridge |
|---|---|---|
| Thêm phương thức abstract vào Implementor interface hiện có | Implementation cũ phải biên dịch lại và bổ sung phương thức; binary cũ có thể lỗi khi gọi phương thức mới. | Nếu là năng lực tùy chọn, tạo capability interface riêng. Nếu là bắt buộc, lên kế hoạch phiên bản phá vỡ tương thích và cập nhật mọi implementation. |
| Thêm default method có triển khai đúng nghĩa | Thường giữ được tương thích nguồn và nhị phân, nhưng có thể phát sinh xung đột method. | Chỉ dùng khi hành vi mặc định hợp lệ với mọi implementation. |
| Thêm capability interface mới | Các implementation cũ không bị buộc triển khai interface mới. | Tạo Refined Abstraction chỉ nhận kiểu có capability đó. |
| Xóa hoặc đổi tên phương thức public | Client cũ có thể không biên dịch hoặc không liên kết được. | Giữ phương thức cũ trong giai đoạn chuyển tiếp; thêm API mới và đánh dấu phương thức cũ `@Deprecated`. |
| Đổi kiểu tham số hoặc kiểu trả về | Có thể phá vỡ source và binary vì chữ ký thay đổi. | Thêm overload hoặc API mới có chủ đích; kiểm tra cả trường hợp overload mơ hồ. |
| Thêm checked exception vào khai báo phương thức | Mã nguồn caller có thể phải bắt hoặc khai báo exception mới. | Dùng kiểu lỗi đã công bố hoặc tạo phương thức mới nếu hợp đồng lỗi cần thay đổi. |
| Đổi đơn vị, giá trị mặc định hoặc ý nghĩa kết quả | Có thể vẫn biên dịch và liên kết nhưng phá vỡ hành vi. | Giữ ngữ nghĩa cũ hoặc tạo API mới với tên và hợp đồng rõ ràng. |
| Thêm overload nhận kiểu rộng hơn | Lời gọi cũ, nhất là truyền `null` hoặc lambda, có thể trở nên mơ hồ khi biên dịch lại. | Kiểm tra khả năng phân giải overload trên mã nguồn client hiện có. |

Không có một quy tắc duy nhất bảo đảm mọi thay đổi đều an toàn. Cần xem chữ ký bytecode, cách biên dịch Java và hành vi mà client quan sát. Khi phát hành thư viện dùng chung, nên kiểm tra API bằng công cụ phân tích tương thích nhị phân và duy trì bộ mã client mẫu để biên dịch lại.

## Một quy trình tiến hóa API an toàn

Khi cần thêm năng lực mới cho hệ thống Bridge, có thể thực hiện theo các bước sau:

1. **Xác định năng lực mới có bắt buộc hay tùy chọn.** Nếu chỉ một số thiết bị hỗ trợ, không đưa nó vào interface cốt lõi.
2. **Giữ nguyên hợp đồng cũ.** Tránh đổi chữ ký hoặc thay ý nghĩa của thao tác hiện có trong cùng một phiên bản tương thích.
3. **Tạo capability interface riêng.** Đặt các thao tác liên quan trong một hợp đồng nhỏ có ngữ nghĩa rõ.
4. **Tạo Refined Abstraction tương ứng.** Loại điều khiển mới chỉ nhận Implementor có capability cần thiết.
5. **Bổ sung Concrete Implementor mới hoặc Adapter.** Implementation mới triển khai capability trực tiếp; implementation cũ chỉ được bọc nếu hành vi cũ ánh xạ trung thực.
6. **Duy trì API chuyển tiếp.** Nếu cần thay thế một phương thức cũ, đánh dấu deprecated, cung cấp đường di chuyển và giữ nó trong khoảng phiên bản đã công bố.
7. **Kiểm thử tương thích nguồn, nhị phân và hành vi.** Dùng client cũ, implementation cũ, contract tests và kiểm thử tích hợp với từng backend.
8. **Chỉ loại bỏ API cũ trong phiên bản phá vỡ tương thích đã công bố.** Ghi rõ thay đổi và hướng nâng cấp.

## Kiểm thử tương thích cho Bridge

Một bộ kiểm thử tốt nên có nhiều lớp:

- **Kiểm thử nguồn:** biên dịch lại client cũ và các Concrete Implementor mẫu với phiên bản API mới. Nếu yêu cầu tương thích nguồn, các dự án này phải biên dịch mà không sửa mã.
- **Kiểm thử nhị phân:** chạy một client hoặc implementation đã biên dịch trước đó với thư viện mới. Kiểm tra các đường gọi cũ vẫn liên kết và hoạt động.
- **Contract tests:** chạy cùng bộ kiểm thử ngữ nghĩa trên từng Concrete Implementor và Adapter.
- **Kiểm thử capability:** xác nhận chỉ thiết bị có capability mới tạo được Refined Abstraction yêu cầu capability đó.
- **Kiểm thử hành vi:** xác nhận đơn vị, giới hạn, thứ tự thao tác, lỗi và trạng thái sau lời gọi vẫn đúng như hợp đồng.
- **Kiểm thử chuyển tiếp:** xác nhận API deprecated vẫn ủy quyền đúng cho hành vi mới trong giai đoạn di chuyển.

Ví dụ, khi thêm `VolumeDevice`, hãy kiểm tra `PowerRemote` cũ vẫn dùng được với `Projector` chỉ có nguồn; `VolumeRemote` hoạt động với TV và radio có âm lượng; Adapter của `LegacyRadio` ánh xạ đúng thang đo; và không có đường gọi nào giả định mọi `PowerDevice` đều có âm lượng.

## Lỗi thiết kế thường gặp

- **Mở rộng interface cốt lõi cho mọi tính năng mới:** các implementation cũ bị buộc cung cấp năng lực không liên quan.
- **Dùng default method rỗng để giữ tương thích:** chương trình biên dịch được nhưng client nhận hành vi không đúng cam kết.
- **Nhầm tương thích nhị phân với tương thích hành vi:** bytecode chạy được không có nghĩa đơn vị, kết quả hoặc quy tắc lỗi vẫn đúng.
- **Dùng Adapter để giả lập năng lực không tồn tại:** adapter chỉ chuyển đổi một hành vi tương đương đã có.
- **Xóa API deprecated quá sớm:** client và plugin bên ngoài chưa có thời gian di chuyển.
- **Không kiểm tra overload mới:** một lời gọi cũ có thể trở nên mơ hồ khi biên dịch lại.
- **Không có contract tests chung:** các Concrete Implementor dần diễn giải interface theo những cách khác nhau.

## Ghi nhớ

Tiến hóa API Bridge cần bảo vệ cả chữ ký lẫn ngữ nghĩa hợp đồng. Giữ interface cốt lõi ổn định, mở rộng năng lực tùy chọn bằng capability interface và tạo Refined Abstraction phù hợp. Default method chỉ nên cung cấp hành vi có thể suy ra một cách đúng đắn cho mọi implementation. Adapter giúp giữ implementation cũ khi API cũ có hành vi tương đương. Trước khi phát hành, kiểm tra riêng tương thích nguồn, nhị phân và hành vi để client có thể nâng cấp mà không gặp thay đổi bất ngờ.
