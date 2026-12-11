# Phân tích phạm vi thay đổi khi hợp đồng Implementor cần mở rộng

Trong Bridge, hợp đồng **Implementor** là điểm kết nối giữa phía **Abstraction** và các lớp **ConcreteImplementor**. Khi cần bổ sung một thao tác hoặc thay đổi ý nghĩa của thao tác hiện có, phạm vi ảnh hưởng phụ thuộc vào cách hợp đồng được thiết kế và cách các lớp đang sử dụng nó.

Một thay đổi nhỏ trong interface có thể tác động đến nhiều module: mọi lớp triển khai, các abstraction gọi interface, factory tạo implementation, bộ kiểm thử hợp đồng và những tích hợp bên ngoài. Vì vậy, trước khi sửa Implementor, cần xác định ai phụ thuộc vào hợp đồng và tính năng mới có thật sự là khả năng chung của mọi implementation hay chỉ là khả năng tùy chọn.

Bài học này hướng dẫn cách đánh giá phạm vi thay đổi, phân biệt thay đổi tương thích và không tương thích trong Java, lựa chọn giữa default method, capability interface và phiên bản hợp đồng, rồi lập kế hoạch chuyển đổi có kiểm soát.

## 1. Hợp đồng Implementor là ranh giới phụ thuộc chung

Giả sử một hệ thống điều khiển có:

- **RemoteControl** là Abstraction.
- **Device** là Implementor.
- **Tv**, **Radio** và **Projector** là các ConcreteImplementor.

Các remote gọi những thao tác được khai báo trong Device. Các thiết bị thực hiện những thao tác đó bằng cách riêng. Nếu hợp đồng thay đổi, cần xem xét cả hai phía:

| Thành phần | Phụ thuộc vào hợp đồng ở điểm nào? | Tác động khi hợp đồng thay đổi |
|---|---|---|
| ConcreteImplementor | Phải cung cấp các phương thức và ngữ nghĩa đã cam kết | Có thể cần sửa mã và kiểm thử từng thiết bị |
| Abstraction | Gọi các phương thức và dựa vào kết quả của chúng | Có thể cần thay đổi luồng điều khiển hoặc xử lý kết quả |
| Factory / composition root | Tạo và lắp ráp implementation | Có thể cần cập nhật cách chọn hoặc khởi tạo implementation |
| Test doubles | Giả lập hợp đồng để kiểm thử abstraction | Có thể cần bổ sung hành vi hoặc cập nhật kỳ vọng |
| Module tích hợp bên ngoài | Biên dịch và chạy dựa trên interface công khai | Có thể bị ảnh hưởng về source compatibility hoặc hành vi lúc chạy |

Không phải mọi thay đổi đều tác động đến tất cả thành phần. Chẳng hạn, thêm một interface riêng cho khả năng điều chỉnh độ sáng có thể chỉ ảnh hưởng đến các thiết bị hỗ trợ khả năng đó và abstraction mới sử dụng nó. Mục tiêu của phân tích phạm vi là giới hạn thay đổi vào đúng nhóm phụ thuộc.

## 2. Phân loại thay đổi trước khi sửa hợp đồng

Hãy xác định loại thay đổi đang được yêu cầu:

| Loại thay đổi | Ví dụ | Rủi ro chính |
|---|---|---|
| Thêm thao tác chung | Thêm togglePower() có thể suy ra từ các thao tác hiện có | Có thể tạo xung đột default method hoặc thay đổi kỳ vọng về tính nguyên tử |
| Thêm khả năng tùy chọn | Chỉ một số thiết bị hỗ trợ điều chỉnh độ sáng | Ép mọi implementation không có khả năng đó phải cung cấp phương thức giả |
| Thay đổi chữ ký | Đổi setVolume(int) thành setVolume(Volume) | Caller và ConcreteImplementor cần sửa |
| Thay đổi ngữ nghĩa | Đổi thang âm lượng từ 0–100 sang 0–1 | Mã có thể biên dịch nhưng hành vi sai |
| Thay đổi lỗi hoặc vòng đời | Đổi exception, tính đồng bộ hoặc quyền sở hữu tài nguyên | Caller có thể xử lý lỗi hoặc tài nguyên không đúng |
| Bỏ thao tác cũ | Xóa getVolume() | Có thể làm hỏng source compatibility và binary compatibility |

Một chữ ký không đổi không có nghĩa là hợp đồng không đổi. Ví dụ, nếu getVolume() trước đây trả về phần trăm nhưng nay trả về mức từ 0 đến 1, mã cũ vẫn biên dịch nhưng kết quả có ý nghĩa khác. Đây là thay đổi ngữ nghĩa và cần được xem như thay đổi hợp đồng.

## 3. Thêm phương thức abstract vào interface có thể ảnh hưởng toàn bộ implementation

Giả sử phiên bản đầu của Device chỉ có thao tác nguồn và âm lượng:

~~~java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}
~~~

Các lớp Tv và Radio đều thực hiện đầy đủ interface này. Sau đó, yêu cầu mới muốn thêm khả năng điều chỉnh độ sáng:

~~~java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);

    void setBrightness(int percent);
}
~~~

Khi biên dịch lại, mọi lớp cụ thể implements Device đều phải cung cấp setBrightness(int). Radio có thể không có màn hình, vì vậy không thể thực hiện thao tác này theo đúng nghĩa. Nếu thêm phương thức chỉ để trả về hoặc bỏ qua thao tác, lớp vẫn có chữ ký phù hợp nhưng vi phạm kỳ vọng của caller.

Về tương thích:

- **Source compatibility:** mã nguồn của implementation cũ sẽ không biên dịch lại cho đến khi cung cấp phương thức mới hoặc thay đổi quan hệ interface.
- **Binary compatibility:** lớp đã biên dịch trước đó nhìn chung vẫn có thể được nạp và dùng với caller cũ. Tuy nhiên, nếu caller mới gọi phương thức abstract mà lớp cũ chưa hiện thực, JVM có thể ném AbstractMethodError.
- **Behavioral compatibility:** kể cả khi mọi lớp đã biên dịch, một implementation giả vờ hỗ trợ độ sáng hoặc trả kết quả không đúng vẫn làm hỏng hợp đồng.

Vì vậy, thêm một phương thức abstract vào interface dùng chung là thay đổi có phạm vi rộng. Chỉ làm khi khả năng mới thực sự bắt buộc đối với mọi implementation thuộc hợp đồng đó và có kế hoạch cập nhật toàn bộ bên triển khai.

## 4. Dùng default method khi hành vi có thể suy ra an toàn

Java hỗ trợ default method trong interface từ Java 8. Đây là lựa chọn phù hợp khi phương thức mới có một cách triển khai mặc định đúng cho mọi đối tượng dựa trên các phương thức đã có.

Ví dụ, nếu hợp đồng đã định nghĩa isOn(), powerOn() và powerOff(), ta có thể cung cấp thao tác tiện ích togglePower():

~~~java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);

    default void togglePower() {
        if (isOn()) {
            powerOff();
        } else {
            powerOn();
        }
    }
}
~~~

Các ConcreteImplementor hiện có không cần viết lại phương thức này. Hành vi mặc định được xây dựng từ các thao tác nền tảng đã có.

Tuy nhiên, cần ghi rõ giới hạn: togglePower() ở trên gồm một lần đọc trạng thái và một lời gọi thay đổi nguồn. Nó không bảo đảm tính nguyên tử nếu nhiều luồng cùng điều khiển một thiết bị. Nếu một backend có thao tác bật/tắt nguyên tử riêng, lớp đó có thể override default method để cung cấp hành vi phù hợp hơn.

Default method không phải cách né mọi thay đổi hợp đồng. Chỉ dùng khi:

- Hành vi mặc định có ý nghĩa đúng với tất cả implementation.
- Có thể xây dựng nó từ những thao tác hiện có mà không cần biết lớp cụ thể.
- Ngữ nghĩa, lỗi và yêu cầu đồng bộ của phương thức mới được mô tả rõ.
- Không có xung đột phương thức mặc định đáng kể trong các interface mà implementation đang thực hiện.

Nếu phương thức mới chỉ có ý nghĩa với TV hoặc máy chiếu, default method không nên giả vờ cung cấp tính năng đó cho radio.

### Những giới hạn của default method

Một lớp có thể thực hiện nhiều interface cùng khai báo default method có cùng chữ ký. Nếu hai phương thức mặc định không có quan hệ kế thừa ưu tiên, lớp cụ thể phải override để giải quyết xung đột. Ngoài ra, phương thức đã có trong lớp thường được ưu tiên hơn phương thức mặc định của interface.

Thêm default method cũng có thể làm thay đổi cách một lời gọi được phân giải ở lớp triển khai có cấu trúc interface phức tạp. Vì vậy, vẫn cần kiểm tra các interface liên quan và chạy bộ kiểm thử trên mọi implementation.

## 5. Tách capability interface cho khả năng tùy chọn

Nếu một thao tác chỉ có ý nghĩa với một nhóm implementation, hãy biểu diễn nó bằng một interface năng lực riêng. Cách này giữ Device nhỏ và không buộc những thiết bị không hỗ trợ phải cung cấp phương thức giả.

Ví dụ, độ sáng chỉ áp dụng cho thiết bị có màn hình:

~~~java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}

public interface BrightnessAdjustable extends Device {
    int getBrightness();
    void setBrightness(int percent);
}
~~~

Tv có thể thực hiện BrightnessAdjustable; Radio chỉ cần thực hiện Device. Một remote cần điều chỉnh độ sáng nhận đúng loại capability:

~~~java
import java.util.Objects;

final class BrightnessRemote {
    private final BrightnessAdjustable device;

    BrightnessRemote(BrightnessAdjustable device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public void brightnessUp() {
        int current = device.getBrightness();
        if (current < 0 || current > 100) {
            throw new IllegalStateException(
                    "Device returned brightness outside 0..100"
            );
        }
        device.setBrightness(Math.min(100, current + 5));
    }
}
~~~

Ở đây, kiểu tham số của BrightnessRemote bảo đảm ngay từ lúc biên dịch rằng remote chỉ nhận thiết bị có khả năng điều chỉnh độ sáng. Không cần kiểm tra instanceof bên trong từng thao tác.

Nếu ứng dụng đang có một biến kiểu Device và muốn xem thiết bị có hỗ trợ độ sáng hay không, có thể kiểm tra capability ở nơi lắp ráp:

~~~java
import java.util.Objects;
import java.util.Optional;

final class BrightnessRemoteFactory {
    static Optional<BrightnessRemote> forDevice(Device device) {
        Objects.requireNonNull(device, "device");
        if (device instanceof BrightnessAdjustable) {
            BrightnessAdjustable adjustable =
                    (BrightnessAdjustable) device;
            return Optional.of(new BrightnessRemote(adjustable));
        }
        return Optional.empty();
    }
}
~~~

Caller phải xử lý trường hợp không có capability. Không tạo một adapter giả trả về 0 hoặc bỏ qua lệnh setBrightness, vì như vậy caller sẽ tưởng thiết bị đã thực hiện thao tác.

### Khi nào capability interface phù hợp?

- Tính năng chỉ có ý nghĩa với một số ConcreteImplementor.
- Nhóm thiết bị hỗ trợ tính năng có thể được xác định bằng kiểu Java.
- Các abstraction cần tính năng đó có thể nhận capability riêng.
- Không muốn làm interface nền tảng phình to hoặc buộc implementation không phù hợp cung cấp phương thức giả.

Capability interface cũng giúp mở rộng theo nhiều chiều. Một thiết bị có thể thực hiện đồng thời BrightnessAdjustable, ChannelSelectable và NetworkConfigurable mà không cần tạo một interface khổng lồ cho mọi tổ hợp.

## 6. Dùng phiên bản hợp đồng khi ngữ nghĩa cũ cần thay đổi

Capability interface phù hợp khi thêm một khả năng tùy chọn. Nếu cần thay đổi sâu ngữ nghĩa hoặc chữ ký của hợp đồng chung, hãy cân nhắc tạo phiên bản mới thay vì âm thầm đổi ý nghĩa của interface cũ.

Ví dụ, hợp đồng cũ dùng tên phương thức chung getVolume(). Phiên bản mới muốn nói rõ giá trị là phần trăm:

~~~java
public interface Device {
    int getVolume();
    void setVolume(int volume);
}

public interface DeviceV2 extends Device {
    int getVolumePercent();
    void setVolumePercent(int percent);
}
~~~

DeviceV2 là hợp đồng dành cho các implementation đã xác nhận hỗ trợ ngữ nghĩa phần trăm. Các implementation cũ vẫn có thể tiếp tục thực hiện Device để phục vụ caller cũ. Caller mới cần ngữ nghĩa mới thì nhận DeviceV2.

Nếu và chỉ nếu Device.getVolume() vốn đã có cùng đơn vị phần trăm, có thể chọn định nghĩa DeviceV2 với default method để ánh xạ hai tên:

~~~java
public interface DeviceV2 extends Device {
    default int getVolumePercent() {
        return getVolume();
    }

    default void setVolumePercent(int percent) {
        setVolume(percent);
    }
}
~~~

Ví dụ trên giả định hai phương thức cũ và mới có cùng miền giá trị và ngữ nghĩa. Nếu trước đây getVolume() trả về thang 0–10, không được dùng cách ánh xạ trực tiếp này. Cần chuyển đổi rõ ràng trong implementation mới hoặc adapter và xác thực dữ liệu theo hợp đồng mới.

Phiên bản mới không tự động làm mọi implementation cũ trở thành DeviceV2. Đây là chủ ý: caller mới chỉ sử dụng những implementation đã đáp ứng hợp đồng mới.

Không cần tạo DeviceV2 chỉ để thêm một phương thức tiện ích có thể triển khai an toàn bằng default method. Versioning phù hợp khi có thay đổi không tương thích hoặc cần một giai đoạn cùng tồn tại giữa hai hợp đồng.

## 7. Dùng Adapter để giữ lại implementation có API cũ

Đôi khi backend hoặc thư viện cũ có API khác tên hoặc khác cấu trúc với Implementor hiện tại. Adapter có thể chuyển đổi giao diện cũ sang hợp đồng mà Bridge đang sử dụng.

Ví dụ, thư viện thiết bị cũ cung cấp:

~~~java
interface LegacyAudioDevice {
    void switchOn();
    void switchOff();
    boolean powered();
    int volumeLevel();
    void changeVolume(int level);
}
~~~

Ta có thể viết adapter thực hiện Device:

~~~java
import java.util.Objects;

final class LegacyAudioDeviceAdapter implements Device {
    private final LegacyAudioDevice legacy;

    LegacyAudioDeviceAdapter(LegacyAudioDevice legacy) {
        this.legacy = Objects.requireNonNull(legacy, "legacy");
    }

    @Override
    public void powerOn() {
        legacy.switchOn();
    }

    @Override
    public void powerOff() {
        legacy.switchOff();
    }

    @Override
    public boolean isOn() {
        return legacy.powered();
    }

    @Override
    public int getVolume() {
        int volume = legacy.volumeLevel();
        if (volume < 0 || volume > 100) {
            throw new IllegalStateException(
                    "Legacy device returned volume outside 0..100"
            );
        }
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException(
                    "volume must be between 0 and 100"
            );
        }
        legacy.changeVolume(volume);
    }
}
~~~

LegacyAudioDeviceAdapter giữ API cũ ở bên trong và cung cấp API Device ở bên ngoài. RemoteControl không cần biết thiết bị đến từ thư viện cũ.

Ví dụ giả định API cũ cũng dùng thang âm lượng 0–100. Nếu thư viện cũ dùng thang khác, adapter phải chuyển đổi cả chiều đọc lẫn chiều ghi và kiểm thử ranh giới làm tròn trước khi công bố nó là Device.

Adapter chỉ có thể chuyển đổi những gì backend thực sự hỗ trợ. Nếu thư viện cũ không có khả năng điều chỉnh độ sáng, không thể biến nó thành BrightnessAdjustable bằng cách trả về giá trị mặc định hoặc bỏ qua lệnh. Caller cần nhận biết thiết bị không có capability đó.

Bridge và Adapter giải quyết hai việc khác nhau nhưng có thể xuất hiện cùng nhau: Bridge tách hai chiều biến thể trong thiết kế; Adapter giúp một API cũ hoặc không tương thích tham gia vào hợp đồng của Bridge.

## 8. Lập kế hoạch thay đổi theo phạm vi ảnh hưởng

Trước khi sửa hợp đồng, hãy lập danh sách các phụ thuộc:

1. **Tìm mọi implementation.** Tìm các lớp implements Device trong module hiện tại, module khác và các plugin được nạp bên ngoài.
2. **Tìm mọi caller.** Xác định abstraction, service, factory và client gọi phương thức bị thay đổi.
3. **Tìm test doubles.** Bao gồm fake, mock, stub và bộ kiểm thử hợp đồng dùng chung.
4. **Xác định mức tương thích cần giữ.** Có cần hỗ trợ source code cũ, binary đã biên dịch hay chỉ cần cập nhật đồng loạt trong một lần phát hành?
5. **Chọn cách mở rộng.** Dùng default method cho hành vi chung có thể suy ra; capability interface cho tính năng tùy chọn; phiên bản hợp đồng cho thay đổi ngữ nghĩa hoặc chữ ký không tương thích.
6. **Triển khai các implementation trước khi bật caller mới.** Bảo đảm mọi backend được chọn đều đáp ứng hợp đồng mà abstraction mới yêu cầu.
7. **Kiểm thử và phát hành theo giai đoạn.** Chạy contract tests, kiểm thử tích hợp và kiểm tra tương thích với các module tiêu thụ.
8. **Loại bỏ API cũ sau thời gian chuyển đổi.** Đánh dấu deprecated, cung cấp hướng dẫn thay thế và chỉ xóa khi đã xác nhận không còn caller cần giữ.

Một bảng impact analysis có thể dùng trong pull request:

| Khu vực | Câu hỏi cần trả lời | Bằng chứng cần có |
|---|---|---|
| Interface | Chữ ký hoặc ngữ nghĩa nào thay đổi? | Diff và tài liệu hợp đồng |
| ConcreteImplementor | Những lớp nào phải cập nhật? | Danh sách implementation và kết quả biên dịch |
| Abstraction | Caller mới yêu cầu capability nào? | Diff của abstraction và factory |
| Tích hợp ngoài | Có implementation do module khác cung cấp không? | Danh sách plugin hoặc consumer |
| Kiểm thử | Mọi implementation có cùng hành vi không? | Kết quả contract tests |
| Phát hành | Có cần giai đoạn tương thích hoặc version mới không? | Kế hoạch migration và deprecation |

Không nên bắt đầu bằng việc sửa interface rồi chờ compiler chỉ ra lỗi. Compiler tìm được các lớp Java đang biên dịch cùng source tree, nhưng không thể liệt kê đầy đủ plugin, binary cũ, cấu hình runtime hoặc kỳ vọng ngữ nghĩa trong các hệ thống bên ngoài.

## 9. Kiểm thử hợp đồng sau khi mở rộng

Một bộ kiểm thử hợp đồng dùng chung giúp xác nhận mỗi ConcreteImplementor vẫn đáp ứng cùng quy tắc. Ví dụ, với Device, các kiểm tra có thể xác nhận:

- powerOn() và powerOff() cập nhật trạng thái theo đúng quy ước.
- getVolume() luôn trả về giá trị trong miền 0–100.
- setVolume() từ chối giá trị ngoài miền.
- Phương thức mới như togglePower() có hành vi đúng theo tài liệu.
- Nếu implementation override default method, kết quả vẫn tuân theo cùng ngữ nghĩa.

Có thể tổ chức test bằng một factory trả về từng implementation:

~~~java
import java.util.List;
import java.util.function.Supplier;

class DeviceContractCases {
    static List<Supplier<Device>> implementations(
            Supplier<Device> tvFactory,
            Supplier<Device> radioFactory,
            Supplier<Device> legacyAudioFactory
    ) {
        return List.of(
                tvFactory,
                radioFactory,
                legacyAudioFactory
        );
    }
}
~~~

Composition root hoặc test setup truyền factory tương ứng với các implementation thật của dự án. Mỗi test tạo một instance mới từ từng supplier rồi chạy cùng các kỳ vọng. Nếu một implementation không hỗ trợ thao tác thuộc hợp đồng chung, cần xem lại ranh giới interface hoặc phân loại capability trước khi đánh dấu test là bỏ qua.

Với capability interface, có thể có một bộ test riêng chỉ chạy cho các implementation BrightnessAdjustable. Điều đó giúp phân biệt rõ hợp đồng chung của mọi thiết bị và hợp đồng của nhóm thiết bị có màn hình.

## 10. Những lỗi thường gặp khi mở rộng Implementor

**Thêm mọi tính năng vào interface nền tảng.** Device dần trở thành một interface lớn, buộc radio, TV và máy chiếu phải cung cấp các thao tác không liên quan. Hãy tách capability theo nhóm chức năng có ý nghĩa.

**Dùng default method để che giấu việc backend không hỗ trợ.** Một phương thức mặc định trả về 0 hoặc không làm gì khiến caller tưởng tính năng đã được thực hiện. Default method chỉ phù hợp khi có hành vi mặc định đúng và có thể giải thích.

**Đổi đơn vị nhưng giữ nguyên tên phương thức.** Mã biên dịch thành công nhưng kết quả sai. Đơn vị, miền giá trị và quy tắc làm tròn là một phần của hợp đồng.

**Tạo adapter giả cho khả năng không tồn tại.** Adapter có thể đổi tên hoặc chuyển đổi API, nhưng không thể tự tạo ra khả năng phần cứng hoặc backend không hỗ trợ.

**Chỉ cập nhật implementation trong module đang mở.** Các plugin hoặc consumer được phát hành độc lập có thể vẫn dùng binary cũ. Hãy xác định phạm vi phát hành và tương thích trước khi thay đổi.

**Bỏ qua xung đột default method.** Một lớp có thể nhận nhiều default method cùng chữ ký từ các interface khác nhau. Cần kiểm tra và override rõ ràng nếu có xung đột.

## 11. Checklist trước khi thay đổi hợp đồng

Trước khi mở rộng Implementor, hãy tự kiểm tra:

1. Tính năng mới có thực sự áp dụng cho mọi implementation hiện tại và tương lai không?
2. Thay đổi là bổ sung hành vi chung, thêm capability tùy chọn hay đổi ngữ nghĩa/chữ ký?
3. Nếu thêm abstract method, đã liệt kê mọi ConcreteImplementor và consumer cần cập nhật chưa?
4. Nếu dùng default method, hành vi mặc định có đúng, an toàn và không che giấu việc thiếu capability không?
5. Nếu dùng capability interface, caller có thể yêu cầu đúng loại capability ngay ở kiểu dữ liệu không?
6. Nếu dùng phiên bản hợp đồng mới, có lộ trình cùng tồn tại và chuyển đổi rõ ràng không?
7. Adapter có chuyển đổi được API thực tế mà không giả mạo khả năng không?
8. Các thay đổi về đơn vị, null, lỗi, đồng bộ và vòng đời đã được ghi lại chưa?
9. Mọi ConcreteImplementor có chạy qua contract tests và kiểm thử backend riêng không?
10. Phạm vi source compatibility, binary compatibility và behavioral compatibility đã được đánh giá chưa?

Khi hợp đồng Implementor cần mở rộng, hãy chọn cách thay đổi theo bản chất của tính năng và những bên đang phụ thuộc vào nó. Default method phù hợp với hành vi chung có thể suy ra; capability interface phù hợp với khả năng tùy chọn; phiên bản hợp đồng phù hợp với thay đổi không tương thích; Adapter phù hợp để tích hợp API cũ. Phân loại đúng ngay từ đầu giúp giữ Bridge mở rộng được mà không buộc các abstraction và ConcreteImplementor không liên quan phải thay đổi theo.
