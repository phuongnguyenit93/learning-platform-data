# Bài tập refactor cây kế thừa tổ hợp sang Bridge và giữ kiểm thử hồi quy

Bài thực hành này yêu cầu chuyển một thiết kế điều khiển thiết bị đang dùng kế thừa tổ hợp sang **Bridge (Cầu nối)**. Trong thiết kế ban đầu, kiểu remote và loại thiết bị bị ghép vào cùng một lớp. Khi thêm remote hoặc thiết bị mới, số lớp kết hợp tăng lên và các hành vi chung bị lặp lại.

Mục tiêu không chỉ là làm cho cây kế thừa nhỏ hơn. Sau refactor, Client phải tiếp tục quan sát được hành vi cũ: bật/tắt đúng, tăng âm lượng đúng giới hạn, tắt tiếng đúng và giữ giá trị khởi tạo theo từng loại thiết bị. Ta sẽ ghi nhận hành vi bằng kiểm thử hồi quy, tách Abstraction khỏi Implementor, chuyển Client sang composition rồi so sánh kết quả trước và sau.

## 1. Bối cảnh và yêu cầu bài tập

Một ứng dụng có hai loại thiết bị:

- `Television`: trạng thái ban đầu tắt, âm lượng ban đầu là 20.
- `Radio`: trạng thái ban đầu tắt, âm lượng ban đầu là 10.

Ứng dụng có hai kiểu remote:

- `Basic`: bật/tắt thiết bị và tăng âm lượng thêm 5.
- `Advanced`: có các thao tác của Basic và thêm `mute()` để đưa âm lượng về 0.

Thiết kế cũ có bốn lớp kết hợp:

```text
LegacyBasicTelevisionRemote
LegacyAdvancedTelevisionRemote
LegacyBasicRadioRemote
LegacyAdvancedRadioRemote
```

Hai chiều biến thể đang bị ghép trong cùng một cây kế thừa:

1. **Abstraction:** kiểu remote, Basic hoặc Advanced.
2. **Implementation:** loại thiết bị, Television hoặc Radio.

Khi thêm một kiểu remote hoặc một loại thiết bị, số lớp kết hợp có thể tăng theo tích của hai chiều. Bài tập sẽ tách chúng để một remote có thể điều khiển nhiều loại thiết bị thông qua cùng hợp đồng `Device`.

## 2. Kết quả cần đạt

Sau khi hoàn thành, thiết kế phải đáp ứng các điều kiện sau:

- `RemoteControl` là Abstraction và giữ `Device` bằng composition.
- `BasicRemote` và `AdvancedRemote` là các Refined Abstraction.
- `Television` và `Radio` là các Concrete Implementor.
- Abstraction không import hoặc kiểm tra lớp thiết bị cụ thể.
- Client nhận abstraction qua constructor hoặc factory, không tự tạo backend ở từng nơi sử dụng.
- Các kịch bản hồi quy trước và sau refactor cho kết quả tương đương.
- Không xóa lớp cũ trước khi test so sánh hành vi chạy thành công và các Client đã chuyển sang Bridge.

## 3. Bước 1 — Đọc thiết kế cũ và tìm hai chiều biến thể

Trong thiết kế cũ, phần điều khiển và trạng thái thiết bị cùng nằm trong lớp kế thừa. Các lớp Basic và Advanced của TV đều kế thừa logic của TV; các lớp Basic và Advanced của radio kế thừa logic của radio.

```mermaid
classDiagram
    class LegacyTelevisionBase {
        -enabled
        -volume
        +power()
        +volumeUp()
    }
    class LegacyRadioBase {
        -enabled
        -volume
        +power()
        +volumeUp()
    }
    class LegacyBasicTelevisionRemote
    class LegacyAdvancedTelevisionRemote {
        +mute()
    }
    class LegacyBasicRadioRemote
    class LegacyAdvancedRadioRemote {
        +mute()
    }
    LegacyTelevisionBase <|-- LegacyBasicTelevisionRemote
    LegacyTelevisionBase <|-- LegacyAdvancedTelevisionRemote
    LegacyRadioBase <|-- LegacyBasicRadioRemote
    LegacyRadioBase <|-- LegacyAdvancedRadioRemote
```

Mô hình legacy rút gọn dưới đây thể hiện cách lớp con gắn cứng kiểu remote với loại thiết bị. `LegacyDeviceBase` chứa trạng thái và thao tác phần cứng; mỗi lớp kết hợp kế thừa một nhánh thiết bị rồi công bố API Basic hoặc Advanced.

```java
interface BasicOperations {
    void power();
    void volumeUp();
    boolean isEnabled();
    int volume();
}

interface AdvancedOperations extends BasicOperations {
    void mute();
}

abstract class LegacyDeviceBase {
    private boolean enabled;
    private int volume;

    protected LegacyDeviceBase(int initialVolume) {
        volume = initialVolume;
    }

    public void power() {
        enabled = !enabled;
    }

    public void volumeUp() {
        volume = Math.min(100, volume + 5);
    }

    public boolean isEnabled() {
        return enabled;
    }

    public int volume() {
        return volume;
    }

    protected void setVolume(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = value;
    }
}

abstract class LegacyTelevisionBase extends LegacyDeviceBase {
    protected LegacyTelevisionBase() {
        super(20);
    }
}

abstract class LegacyRadioBase extends LegacyDeviceBase {
    protected LegacyRadioBase() {
        super(10);
    }
}

final class LegacyBasicTelevisionRemote extends LegacyTelevisionBase
        implements BasicOperations { }

final class LegacyAdvancedTelevisionRemote extends LegacyTelevisionBase
        implements AdvancedOperations {
    public void mute() {
        setVolume(0);
    }
}

final class LegacyBasicRadioRemote extends LegacyRadioBase
        implements BasicOperations { }

final class LegacyAdvancedRadioRemote extends LegacyRadioBase
        implements AdvancedOperations {
    public void mute() {
        setVolume(0);
    }
}
```

Hãy trả lời các câu hỏi trước khi sửa mã:

1. Phương thức nào thuộc hành vi remote và phương thức nào thay đổi trạng thái thiết bị?
2. Vì sao `power()` và `volumeUp()` xuất hiện ở cả hai nhánh TV và radio?
3. Nếu thêm `VoiceRemote`, cần tạo bao nhiêu lớp mới trong thiết kế cũ?
4. Nếu thêm `Projector`, có nên tạo `BasicProjectorRemote` và `AdvancedProjectorRemote` không?
5. Hợp đồng nền tảng tối thiểu mà các remote cần là gì?

**Gợi ý:** `power()` và `volumeUp()` là thao tác cấp cao của remote nhưng được thực hiện trên thiết bị. Remote không cần biết thiết bị là TV hay radio; nó cần một hợp đồng có thể đọc trạng thái nguồn, bật/tắt và đọc/cập nhật âm lượng.

## 4. Bước 2 — Ghi nhận hành vi cũ bằng characterization tests

Trước khi refactor, hãy ghi nhận hành vi quan sát được của bốn lớp cũ. Bảng dưới đây là các kết quả cần giữ theo yêu cầu bài tập:

| Kịch bản | Trạng thái ban đầu | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| Basic + TV | Tắt, volume 20 | `power()`, `volumeUp()` | Bật, volume 25 |
| Advanced + TV | Tắt, volume 20 | `power()`, `volumeUp()`, `mute()` | Bật, volume 0 |
| Basic + Radio | Tắt, volume 10 | `power()`, `volumeUp()` | Bật, volume 15 |
| Advanced + Radio | Tắt, volume 10 | `power()`, `volumeUp()`, `mute()` | Bật, volume 0 |

Đây là các hành vi cần so sánh, không phải giả định rằng mọi hành vi cũ đều đúng. Nếu hệ thống thực tế có quy tắc khác, hãy ghi lại quy tắc đã được chấp nhận và điều chỉnh test trước khi refactor.

Kiểm thử hồi quy nên quan sát ít nhất:

- Trạng thái nguồn sau từng lệnh.
- Giá trị âm lượng sau khi tăng hoặc tắt tiếng.
- Giới hạn âm lượng không vượt quá 100.
- Giá trị khởi tạo khác nhau giữa TV và radio.
- Thứ tự gọi backend nếu lệnh có tác dụng phụ bên ngoài.

Không nên chỉ kiểm tra mã biên dịch. Một refactor có thể giữ nguyên chữ ký nhưng thay đổi trạng thái cuối hoặc thứ tự lệnh.

## 5. Bước 3 — Tạo Implementor contract nhỏ và ổn định

Từ nhu cầu của remote, rút ra interface `Device`:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
}
```

Contract chỉ chứa các thao tác mà cả TV và radio đều hỗ trợ trong bài tập. Nó không chứa `selectChannel()` hoặc `tune()` vì các hành vi đó không cần thiết cho hai kiểu remote đang xét.

Các quy tắc của contract:

- Thiết bị mới tạo có trạng thái tắt.
- `enable()` đưa trạng thái nguồn thành bật; `disable()` đưa về tắt.
- `setVolume()` chỉ nhận giá trị từ 0 đến 100.
- `volume()` trả về giá trị hiện tại.
- Nếu giá trị âm lượng không hợp lệ, ném `IllegalArgumentException` và giữ nguyên âm lượng cũ.

Nếu một thiết bị trong hệ thống thực tế không có âm lượng, không ép nó triển khai `Device` này bằng phương thức giả. Khi đó cần tách `PowerDevice` và `VolumeDevice`, rồi ràng buộc `AdvancedRemote` vào capability âm lượng. Trong phạm vi bài tập hiện tại, cả TV và radio đều hỗ trợ âm lượng.

## 6. Bước 4 — Tạo Concrete Implementor

`Television` và `Radio` hiện thực cùng contract nhưng tự quản lý trạng thái của mình:

```java
final class Television implements Device {
    private boolean enabled;
    private int volume = 20;

    public boolean isEnabled() {
        return enabled;
    }

    public void enable() {
        enabled = true;
    }

    public void disable() {
        enabled = false;
    }

    public int volume() {
        return volume;
    }

    public void setVolume(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = value;
    }
}

final class Radio implements Device {
    private boolean enabled;
    private int volume = 10;

    public boolean isEnabled() {
        return enabled;
    }

    public void enable() {
        enabled = true;
    }

    public void disable() {
        enabled = false;
    }

    public int volume() {
        return volume;
    }

    public void setVolume(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = value;
    }
}
```

Hai Concrete Implementor có cùng ngữ nghĩa cho các phương thức trong contract, nhưng trạng thái ban đầu khác nhau. Dữ liệu vẫn thuộc về từng thiết bị, không chuyển lên remote. Nhờ đó, hai đối tượng TV khác nhau cũng có trạng thái độc lập.

## 7. Bước 5 — Tách Abstraction khỏi thiết bị bằng composition

Abstraction giữ một `Device` và ủy quyền các thao tác nền tảng:

```java
import java.util.Objects;

interface BasicOperations {
    void power();
    void volumeUp();
    boolean isEnabled();
    int volume();
}

interface AdvancedOperations extends BasicOperations {
    void mute();
}

abstract class RemoteControl implements BasicOperations {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    @Override
    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    @Override
    public final void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 5));
    }

    protected final void muteDevice() {
        device.setVolume(0);
    }

    @Override
    public final boolean isEnabled() {
        return device.isEnabled();
    }

    @Override
    public final int volume() {
        return device.volume();
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl implements AdvancedOperations {
    AdvancedRemote(Device device) {
        super(device);
    }

    @Override
    public void mute() {
        muteDevice();
    }
}
```

`RemoteControl` không kế thừa từ TV hoặc radio. Nó chỉ biết `Device`. `BasicRemote` và `AdvancedRemote` biểu diễn chiều abstraction; `Television` và `Radio` biểu diễn chiều implementation.

## 8. Bước 6 — Ghép hai chiều tại composition root

Điểm khởi tạo tạo thiết bị cụ thể và truyền nó vào remote:

```java
Television tv = new Television();
Radio radio = new Radio();

BasicRemote basicTv = new BasicRemote(tv);
AdvancedRemote advancedTv = new AdvancedRemote(new Television());
BasicRemote basicRadio = new BasicRemote(radio);
AdvancedRemote advancedRadio = new AdvancedRemote(new Radio());
```

Client sử dụng abstraction:

```java
basicTv.power();
basicTv.volumeUp();

advancedTv.power();
advancedTv.volumeUp();
advancedTv.mute();

basicRadio.power();
basicRadio.volumeUp();

advancedRadio.power();
advancedRadio.volumeUp();
advancedRadio.mute();
```

Không còn cần bốn lớp `BasicTelevisionRemote`, `AdvancedTelevisionRemote`, `BasicRadioRemote` và `AdvancedRadioRemote`. Hai loại remote có thể kết hợp với hai loại thiết bị bằng constructor.

## 9. Bước 7 — So sánh hành vi trước và sau refactor

Hãy dùng cùng một chuỗi thao tác trên lớp cũ và lớp mới. Ví dụ kiểm thử sau có thể được đặt trong cùng một tệp với các lớp ở trên hoặc trong test source riêng. Phần legacy bên dưới mô phỏng hành vi cũ; phần Bridge là thiết kế mới.

```java
final class BridgeRegressionChecks {
    private BridgeRegressionChecks() { }

    static String snapshot(BasicOperations remote) {
        return "enabled=" + remote.isEnabled()
                + ",volume=" + remote.volume();
    }

    static String runBasic(BasicOperations remote) {
        remote.power();
        remote.volumeUp();
        return snapshot(remote);
    }

    static String runAdvanced(AdvancedOperations remote) {
        remote.power();
        remote.volumeUp();
        remote.mute();
        return snapshot(remote);
    }

    static void assertSame(String scenario, String before, String after) {
        if (!before.equals(after)) {
            throw new AssertionError(scenario + " differs: before=" + before
                    + ", after=" + after);
        }
        System.out.println("PASS " + scenario + ": " + after);
    }

    public static void main(String[] args) {
        assertSame("Basic + TV",
                runBasic(new LegacyBasicTelevisionRemote()),
                runBasic(new BasicRemote(new Television())));
        assertSame("Advanced + TV",
                runAdvanced(new LegacyAdvancedTelevisionRemote()),
                runAdvanced(new AdvancedRemote(new Television())));
        assertSame("Basic + Radio",
                runBasic(new LegacyBasicRadioRemote()),
                runBasic(new BasicRemote(new Radio())));
        assertSame("Advanced + Radio",
                runAdvanced(new LegacyAdvancedRadioRemote()),
                runAdvanced(new AdvancedRemote(new Radio())));
    }
}
```

Các interface `BasicOperations` và `AdvancedOperations` được khai báo ở phần Abstraction. Lớp legacy và lớp Bridge đều cung cấp cùng API quan sát được, nên test có thể chạy cùng kịch bản trên hai thiết kế. Nếu production API không nên triển khai interface kiểm thử, hãy dùng test adapter mỏng ở test source để chuẩn hóa lời gọi thay vì đưa phụ thuộc kiểm thử vào mã nghiệp vụ.

Kết quả so sánh cần tương ứng với bảng ban đầu:

| Kịch bản | Legacy | Bridge | Kết quả |
|---|---|---|---|
| Basic + TV | `enabled=true, volume=25` | `enabled=true, volume=25` | PASS |
| Advanced + TV | `enabled=true, volume=0` | `enabled=true, volume=0` | PASS |
| Basic + Radio | `enabled=true, volume=15` | `enabled=true, volume=15` | PASS |
| Advanced + Radio | `enabled=true, volume=0` | `enabled=true, volume=0` | PASS |

Chỉ đánh dấu một kịch bản PASS sau khi chạy cả hai phía trên fixture tương đương. Không so sánh hai đối tượng đã dùng trước đó hoặc chia sẻ trạng thái giữa Legacy và Bridge; mỗi lần chạy phải tạo fixture mới với cùng giá trị ban đầu.

## 10. Bước 8 — Kiểm tra các trường hợp biên

Ngoài bốn luồng chính, bổ sung các kiểm thử sau:

| Trường hợp | Hành vi mong đợi |
|---|---|
| Tăng âm lượng từ 98 | Giá trị không vượt 100. |
| Tăng âm lượng từ 100 | Vẫn là 100. |
| Đặt âm lượng bằng -1 | Ném `IllegalArgumentException`, giữ nguyên giá trị trước đó. |
| Đặt âm lượng bằng 101 | Ném `IllegalArgumentException`, giữ nguyên giá trị trước đó. |
| Gọi `power()` hai lần | Trạng thái nguồn trở về ban đầu. |
| Constructor nhận `null` | Bị từ chối rõ ràng. |
| Tạo hai TV riêng biệt | Thay đổi âm lượng của TV thứ nhất không làm đổi TV thứ hai. |

Kiểm thử cần quan sát cả exception lẫn trạng thái sau exception. Ví dụ, nếu `setVolume(101)` ném lỗi nhưng đã ghi giá trị 101 trước khi kiểm tra, contract vẫn bị vi phạm.

## 11. Bước 9 — Chuyển Client và loại bỏ lớp tổ hợp cũ

Sau khi kiểm thử so sánh hành vi thành công, chuyển các Client từ lớp kết hợp sang API abstraction. Thực hiện theo thứ tự:

1. Tạo Concrete Implementor và Refined Abstraction mới.
2. Cập nhật factory hoặc composition root để ghép thiết bị với remote.
3. Chuyển từng Client sang nhận `RemoteControl` hoặc kiểu Refined Abstraction phù hợp.
4. Tìm các tham chiếu còn lại đến lớp legacy trong constructor, factory, cấu hình, reflection và dependency injection.
5. Chạy lại kiểm thử hồi quy và kiểm thử tích hợp sau mỗi nhóm chuyển đổi.
6. Chỉ xóa lớp tổ hợp cũ khi không còn Client hoặc cấu hình nào sử dụng nó.

Không xóa lớp cũ ngay sau khi ví dụ mới biên dịch. Lớp cũ có thể còn được tạo gián tiếp hoặc chứa một quy tắc nghiệp vụ chưa được chuyển. Nếu phải duy trì API cũ trong một giai đoạn, có thể giữ adapter chuyển tiếp có thời hạn và ghi rõ điều kiện loại bỏ.

## 12. Tiêu chí hoàn thành bài tập

| Tiêu chí | Bằng chứng |
|---|---|
| Nhận diện hai chiều biến thể | Chỉ ra được kiểu remote và loại thiết bị trong cây cũ. |
| Implementor contract hợp lý | `Device` chỉ chứa các thao tác chung cần thiết trong phạm vi bài tập. |
| Bridge được hình thành | `RemoteControl` giữ `Device` qua composition. |
| Refined Abstraction rõ ràng | Basic và Advanced biểu diễn hành vi điều khiển khác nhau. |
| Concrete Implementor độc lập | TV và radio tự sở hữu trạng thái riêng. |
| Hành vi được bảo toàn | Bốn kịch bản Legacy/Bridge có kết quả tương đương. |
| Trường hợp biên được kiểm tra | Âm lượng, bật/tắt, null và trạng thái độc lập có test. |
| Client được chuyển đổi | Client không phụ thuộc lớp thiết bị cụ thể. |
| Lớp cũ được loại bỏ an toàn | Không còn tham chiếu sau khi test hồi quy và build thành công. |

## 13. Câu hỏi tự đánh giá

1. Vì sao `BasicTelevisionRemote` và `BasicRadioRemote` là dấu hiệu hai chiều biến thể đang bị ghép?
2. Nếu thêm `VoiceRemote`, cần thêm lớp nào trong thiết kế Bridge?
3. Nếu thêm `Projector`, có cần sửa `RemoteControl` không? Vì sao?
4. Tại sao trạng thái âm lượng phải nằm trong Concrete Implementor thay vì nằm trong remote?
5. Vì sao phải tạo fixture mới có cùng trạng thái ban đầu khi so sánh Legacy và Bridge?
6. Điều gì có thể xảy ra nếu xóa lớp legacy trước khi tìm hết tham chiếu từ factory hoặc reflection?

## Kết luận

Refactor cây kế thừa tổ hợp sang Bridge bằng cách tách kiểu remote khỏi loại thiết bị, tạo Implementor contract cho thao tác nền tảng và ghép hai phía bằng composition. Kiểm thử hồi quy phải ghi nhận hành vi cũ trước khi sửa, sau đó chạy cùng kịch bản trên thiết kế mới và so sánh trạng thái, lỗi cùng tác dụng phụ quan trọng. Chỉ chuyển toàn bộ Client và xóa lớp tổ hợp khi đã có bằng chứng rằng hành vi được bảo toàn và không còn phụ thuộc cũ. Cách làm này giảm số lớp kết hợp mà vẫn giữ hệ thống hoạt động ổn định.
