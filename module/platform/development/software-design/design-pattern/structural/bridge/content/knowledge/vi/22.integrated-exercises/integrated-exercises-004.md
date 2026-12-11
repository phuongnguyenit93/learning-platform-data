# Bài tập mở rộng điều khiển và thiết bị trong hai nhánh độc lập

Bài tập này giúp bạn thiết kế và mở rộng một Bridge có hai hệ phân cấp: **loại điều khiển từ xa** và **loại thiết bị**. Mục tiêu là thêm remote hoặc thiết bị mới mà không tạo một lớp riêng cho từng cặp, đồng thời thể hiện rõ những thiết bị có capability khác nhau.

Bạn sẽ đi từ yêu cầu, lập ma trận tương thích, nhận diện thiết kế kế thừa gây bùng nổ lớp, xây dựng hợp đồng implementation, refactor bằng composition, rồi kiểm thử các tổ hợp hợp lệ. Phần lời giải tham khảo dùng Java; bạn có thể tự làm các nhiệm vụ trước khi xem code.

## 1. Bối cảnh bài toán

Một ứng dụng điều khiển thiết bị giải trí trong phòng khách cần hỗ trợ:

**Các loại điều khiển:**

- `BasicRemoteControl`: bật/tắt thiết bị và tăng/giảm âm lượng.
- `PresetRemoteControl`: có thao tác cơ bản và chọn kênh hoặc preset.
- `PlaybackRemoteControl`: có thao tác cơ bản và phát/tạm dừng nội dung.

**Các loại thiết bị:**

- `Television`: bật/tắt, điều chỉnh âm lượng và chọn kênh.
- `Radio`: bật/tắt, điều chỉnh âm lượng và chọn preset đài.
- `SmartSpeaker`: bật/tắt, điều chỉnh âm lượng, phát và tạm dừng nội dung âm thanh.

Các thiết bị có giới hạn âm lượng riêng. TV dùng thang 0–100, radio 0–30 và loa thông minh 0–20. Remote gửi thao tác theo ý nghĩa chung; thiết bị chịu trách nhiệm áp dụng giới hạn thực tế.

## 2. Phân tích hai nhánh và ma trận tương thích

Trước khi viết lớp, hãy xác định hai chiều thay đổi:

| Nhánh | Các biến thể | Lý do thay đổi |
|---|---|---|
| Abstraction — remote | Basic, Preset, Playback | Tập thao tác cấp cao mà người dùng có thể thực hiện. |
| Implementation — device | Television, Radio, SmartSpeaker | Phần cứng và khả năng thực hiện thao tác. |

Không phải mọi cặp đều hợp lệ. Basic remote chỉ cần khả năng chung của `Device`; preset remote cần thiết bị có `TunableDevice`; playback remote cần `PlaybackDevice`.

| Remote / Device | Television | Radio | SmartSpeaker |
|---|---:|---:|---:|
| BasicRemoteControl | Có | Có | Có |
| PresetRemoteControl | Có | Có | Không |
| PlaybackRemoteControl | Không | Không | Có |

Ma trận là một phần của yêu cầu sản phẩm. Bridge cho phép ghép hai chiều, còn hợp đồng capability xác định tổ hợp nào có thể được tạo.

```mermaid
flowchart TB
    subgraph A[Abstraction: Remote]
        B[BasicRemoteControl]
        P[PresetRemoteControl]
        L[PlaybackRemoteControl]
        B --> P
        B --> L
    end
    subgraph I[Implementation: Device]
        D[Device]
        T[TunableDevice]
        M[PlaybackDevice]
        TV[Television]
        R[Radio]
        S[SmartSpeaker]
        D --> T
        D --> M
        T --> TV
        T --> R
        M --> S
    end
    B -. composition .-> D
    P -. yêu cầu .-> T
    L -. yêu cầu .-> M
```

## 3. Bài tập A — Tính chi phí của kế thừa kết hợp

Giả sử phiên bản đầu được viết bằng các lớp như `BasicRemoteForTV`, `BasicRemoteForRadio`, `BasicRemoteForSpeaker`, `PresetRemoteForTV`, `PresetRemoteForRadio` và `PlaybackRemoteForSpeaker`.

Hãy trả lời:

1. Vì sao các lớp này đang trộn hai lý do thay đổi?
2. Nếu thêm `Projector` chỉ hỗ trợ nguồn và âm lượng, cần tạo bao nhiêu lớp remote mới theo cách cũ?
3. Nếu thêm `VoiceRemoteControl` hỗ trợ thao tác nguồn và âm lượng bằng giọng nói, có cần tạo một lớp mới cho từng thiết bị không?
4. Những hành vi nào thuộc remote, những hành vi nào thuộc device?

**Gợi ý:** Nếu có `m` loại remote và `n` loại thiết bị, thiết kế một lớp cho mỗi cặp có thể tăng đến `m × n`. Trong bài toán này, remote quyết định thao tác cấp cao; device quyết định cách thực thi, trạng thái nguồn, giới hạn âm lượng và khả năng riêng.

## 4. Bài tập B — Thiết kế implementor contract

Hãy định nghĩa hợp đồng nhỏ nhất đáp ứng yêu cầu:

- Mọi thiết bị đều bật/tắt và đọc/đặt âm lượng.
- Chỉ thiết bị có khả năng dò kênh/preset mới cung cấp `selectPreset`.
- Chỉ thiết bị có khả năng phát nội dung mới cung cấp `play` và `pause`.

Không thêm `selectPreset`, `play` hoặc `pause` vào interface chung nếu mọi thiết bị không hỗ trợ chúng. Không yêu cầu thiết bị triển khai phương thức rỗng chỉ để thỏa mãn một interface quá rộng.

### Lời giải tham khảo: tách capability

```java
interface Device {
    void powerOn();
    void powerOff();
    int volumeLevel();
    void setVolume(int level);
}

interface TunableDevice extends Device {
    void selectPreset(int preset);
}

interface PlaybackDevice extends Device {
    void play();
    void pause();
}
```

`TunableDevice` và `PlaybackDevice` mở rộng hợp đồng chung `Device`. Một concrete device triển khai đúng capability mà nó thực sự có. Nếu một thiết bị trong tương lai hỗ trợ cả hai nhóm, nó có thể triển khai cả hai interface.

## 5. Bài tập C — Thiết kế abstraction và ủy quyền bằng composition

Yêu cầu remote:

- Lưu một tham chiếu đến `Device`.
- `powerOn`, `powerOff`, `volumeUp`, `volumeDown` ủy quyền đến device.
- Preset remote chỉ nhận `TunableDevice`.
- Playback remote chỉ nhận `PlaybackDevice`.
- Remote không kiểm tra `instanceof Television`, `instanceof Radio` hoặc `instanceof SmartSpeaker` để chọn cách gửi lệnh.

### Lời giải tham khảo

```java
import java.util.Objects;

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }

    public final void volumeUp() {
        device.setVolume(device.volumeLevel() + 1);
    }

    public final void volumeDown() {
        device.setVolume(device.volumeLevel() - 1);
    }
}

class BasicRemoteControl extends RemoteControl {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

final class PresetRemoteControl extends BasicRemoteControl {
    private final TunableDevice tunableDevice;

    PresetRemoteControl(TunableDevice device) {
        super(device);
        this.tunableDevice = device;
    }

    public void selectPreset(int preset) {
        tunableDevice.selectPreset(preset);
    }
}

final class PlaybackRemoteControl extends BasicRemoteControl {
    private final PlaybackDevice playbackDevice;

    PlaybackRemoteControl(PlaybackDevice device) {
        super(device);
        this.playbackDevice = device;
    }

    public void play() {
        playbackDevice.play();
    }

    public void pause() {
        playbackDevice.pause();
    }
}
```

Constructor của `PresetRemoteControl` nhận `TunableDevice`, vì vậy `SmartSpeaker` không thể được truyền vào nếu nó chỉ triển khai `Device`. Tương tự, `PlaybackRemoteControl` không thể nhận TV hoặc radio trong mô hình capability của bài tập.

## 6. Bài tập D — Triển khai ba loại thiết bị

Tạo một lớp cơ sở dùng chung để quản lý trạng thái nguồn và giới hạn âm lượng. Sau đó, mỗi thiết bị bổ sung capability riêng.

### Lớp cơ sở cho trạng thái chung

```java
abstract class AbstractDevice implements Device {
    private final int maxVolume;
    private int volume;
    private boolean poweredOn;

    protected AbstractDevice(int initialVolume, int maxVolume) {
        if (maxVolume <= 0 || initialVolume < 0 || initialVolume > maxVolume) {
            throw new IllegalArgumentException("Giới hạn âm lượng không hợp lệ");
        }
        this.volume = initialVolume;
        this.maxVolume = maxVolume;
    }

    @Override
    public void powerOn() {
        poweredOn = true;
    }

    @Override
    public void powerOff() {
        poweredOn = false;
    }

    @Override
    public int volumeLevel() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(maxVolume, level));
    }

    protected boolean isPoweredOn() {
        return poweredOn;
    }
}
```

### Television và Radio hỗ trợ chọn preset

```java
final class Television extends AbstractDevice implements TunableDevice {
    private int channel = 1;

    Television() {
        super(10, 100);
    }

    @Override
    public void selectPreset(int preset) {
        if (!isPoweredOn()) {
            throw new IllegalStateException("TV chưa bật nguồn");
        }
        if (preset < 1 || preset > 999) {
            throw new IllegalArgumentException("Kênh TV không hợp lệ");
        }
        channel = preset;
    }

    int currentChannel() {
        return channel;
    }
}

final class Radio extends AbstractDevice implements TunableDevice {
    private int preset = 1;

    Radio() {
        super(5, 30);
    }

    @Override
    public void selectPreset(int preset) {
        if (!isPoweredOn()) {
            throw new IllegalStateException("Radio chưa bật nguồn");
        }
        if (preset < 1 || preset > 20) {
            throw new IllegalArgumentException("Preset radio không hợp lệ");
        }
        this.preset = preset;
    }

    int currentPreset() {
        return preset;
    }
}
```

### SmartSpeaker hỗ trợ phát và tạm dừng

```java
final class SmartSpeaker extends AbstractDevice implements PlaybackDevice {
    private boolean playing;

    SmartSpeaker() {
        super(8, 20);
    }

    @Override
    public void play() {
        if (!isPoweredOn()) {
            throw new IllegalStateException("Loa chưa bật nguồn");
        }
        playing = true;
    }

    @Override
    public void pause() {
        playing = false;
    }

    boolean isPlaying() {
        return playing;
    }
}
```

`AbstractDevice` chỉ chứa hành vi thật sự chung. Nó không biết kênh TV, preset radio hoặc trạng thái phát nội dung. Các capability nằm ở đúng concrete device.

## 7. Bài tập E — Lắp ghép các cặp hợp lệ

Tạo các remote sau và thử thao tác:

```java
public class RemoteDeviceExercise {
    public static void main(String[] args) {
        Television tv = new Television();
        Radio radio = new Radio();
        SmartSpeaker speaker = new SmartSpeaker();

        BasicRemoteControl tvBasic = new BasicRemoteControl(tv);
        BasicRemoteControl radioBasic = new BasicRemoteControl(radio);
        BasicRemoteControl speakerBasic = new BasicRemoteControl(speaker);

        PresetRemoteControl tvPreset = new PresetRemoteControl(tv);
        PresetRemoteControl radioPreset = new PresetRemoteControl(radio);
        PlaybackRemoteControl speakerPlayback =
            new PlaybackRemoteControl(speaker);

        tvBasic.powerOn();
        tvBasic.volumeUp();
        tvPreset.selectPreset(7);

        radioBasic.powerOn();
        radioPreset.selectPreset(3);

        speakerBasic.powerOn();
        speakerPlayback.volumeDown();
        speakerPlayback.play();
        speakerPlayback.pause();

        System.out.println("TV channel: " + tv.currentChannel());
        System.out.println("Radio preset: " + radio.currentPreset());
        System.out.println("Speaker playing: " + speaker.isPlaying());
    }
}
```

Các dòng sau phải không biên dịch trong thiết kế này:

```java
// SmartSpeaker không phải TunableDevice:
// new PresetRemoteControl(speaker);

// Television không phải PlaybackDevice:
// new PlaybackRemoteControl(tv);
```

Đây là kiểm tra capability bằng kiểu tại thời điểm biên dịch. Remote không cần chờ đến lúc người dùng nhấn nút mới phát hiện thiết bị không hỗ trợ thao tác.

## 8. Bài tập F — Mở rộng độc lập từng nhánh

Thực hiện lần lượt các yêu cầu sau mà không tạo lớp riêng cho từng cặp remote/device.

### Mở rộng nhánh thiết bị

Thêm `Projector` chỉ triển khai `Device`. Projector có thể bật/tắt và điều chỉnh âm lượng nhưng không chọn preset, không phát/tạm dừng nội dung.

Kết quả mong đợi:

- `BasicRemoteControl` điều khiển được projector.
- `PresetRemoteControl` không nhận projector.
- `PlaybackRemoteControl` không nhận projector.
- Không sửa mã của các remote hiện có.

Thêm `InternetRadio` triển khai `TunableDevice`. Nó có thể dùng `PresetRemoteControl` ngay mà không cần tạo `PresetRemoteForInternetRadio`.

### Mở rộng nhánh remote

Thêm `VoiceRemoteControl` với thao tác `executeVoiceCommand(String command)`. Remote chuyển các lệnh đã nhận diện như `power on`, `power off`, `volume up` thành thao tác chung trên `Device`.

Một cách triển khai có thể dùng một parser hoặc Strategy riêng để diễn giải câu lệnh, nhưng `VoiceRemoteControl` không cần biết thiết bị là TV, radio hay loa. Nếu remote cần lệnh preset hoặc playback, hãy yêu cầu capability tương ứng trong constructor hoặc cung cấp các biến thể remote có hợp đồng rõ ràng.

### Kiểm tra chi phí mở rộng

| Thay đổi | Lớp cần thêm | Lớp hiện có cần sửa |
|---|---|---|
| Thêm `Projector` | `Projector` | Không cần sửa remote. |
| Thêm `InternetRadio` | `InternetRadio` | Không cần sửa `PresetRemoteControl`. |
| Thêm `VoiceRemoteControl` | `VoiceRemoteControl` và parser nếu cần | Không cần sửa các device. |
| Thêm thao tác chung thực sự mới cho mọi thiết bị | Hợp đồng `Device` và các concrete device | Cần cập nhật implementor theo hợp đồng mới. |

Bridge không đảm bảo mọi thay đổi luôn chỉ thêm một lớp. Khi hợp đồng chung thực sự thay đổi, các implementor phải được cập nhật. Mục tiêu là tách các biến thể độc lập và làm rõ nơi chịu trách nhiệm cho thay đổi đó.

## 9. Bài tập G — Viết kiểm thử

Hãy viết unit test cho từng abstraction bằng fake device, sau đó kiểm tra các concrete device. Ví dụ dưới đây dùng JUnit 5.

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RemoteControlTest {
    @Test
    void basicRemoteDelegatesPowerAndVolume() {
        Television tv = new Television();
        BasicRemoteControl remote = new BasicRemoteControl(tv);

        remote.powerOn();
        remote.volumeUp();

        assertEquals(11, tv.volumeLevel());
    }

    @Test
    void presetRemoteSelectsTvChannel() {
        Television tv = new Television();
        PresetRemoteControl remote = new PresetRemoteControl(tv);

        remote.powerOn();
        remote.selectPreset(12);

        assertEquals(12, tv.currentChannel());
    }

    @Test
    void radioUsesItsOwnVolumeLimit() {
        Radio radio = new Radio();
        BasicRemoteControl remote = new BasicRemoteControl(radio);

        remote.powerOn();
        for (int i = 0; i < 50; i++) {
            remote.volumeUp();
        }

        assertEquals(30, radio.volumeLevel());
    }

    @Test
    void playbackRemoteControlsSmartSpeaker() {
        SmartSpeaker speaker = new SmartSpeaker();
        PlaybackRemoteControl remote = new PlaybackRemoteControl(speaker);

        remote.powerOn();
        remote.play();
        assertTrue(speaker.isPlaying());

        remote.pause();
        assertFalse(speaker.isPlaying());
    }

    @Test
    void selectingPresetWhileTvIsOffIsRejected() {
        Television tv = new Television();
        PresetRemoteControl remote = new PresetRemoteControl(tv);

        assertThrows(IllegalStateException.class,
                     () -> remote.selectPreset(4));
    }
}
```

Các test trên kiểm tra hành vi quan sát được của thiết bị và việc remote ủy quyền. Trong dự án thật, nên bổ sung fake `Device` để xác minh chính xác lệnh được gửi, kiểm thử constructor với capability phù hợp và contract tests cho từng nhóm thiết bị.

### Những trường hợp cần bổ sung

- Âm lượng ở mức 0 rồi gọi `volumeDown()` không được xuống dưới 0.
- Âm lượng ở mức tối đa rồi gọi `volumeUp()` không được vượt giới hạn thiết bị.
- Gọi `powerOff()` khi thiết bị đã tắt có hành vi ổn định.
- TV từ chối kênh ngoài miền hợp lệ.
- Radio từ chối preset ngoài miền hợp lệ.
- Smart speaker từ chối `play()` khi chưa bật nguồn.
- Thêm thiết bị mới không làm thay đổi test của các remote hiện có.

## 10. Bài tập H — Đánh giá một thiết kế sai

Xem đoạn mã sau:

```java
void selectChannel(int channel) {
    if (device instanceof Television) {
        ((Television) device).selectChannel(channel);
    } else if (device instanceof Radio) {
        ((Radio) device).selectPreset(channel);
    } else {
        throw new UnsupportedOperationException();
    }
}
```

Hãy giải thích:

1. Vì sao remote đang phụ thuộc concrete device?
2. Điều gì xảy ra khi thêm `InternetRadio`?
3. Interface nào nên thể hiện khả năng chọn preset?
4. Constructor của remote nên nhận kiểu nào?

**Lời giải:** Cả TV và radio đều hỗ trợ ý nghĩa chọn kênh/preset, vì vậy khả năng đó thuộc `TunableDevice`. `PresetRemoteControl` nhận `TunableDevice` và gọi `selectPreset` trực tiếp. `Television`, `Radio` và `InternetRadio` tự ánh xạ thao tác đó theo semantics của chúng. Không cần kiểm tra concrete type trong remote.

Nếu tên hoặc semantics khác nhau đến mức TV chọn channel còn radio chọn station preset, hãy cân nhắc đặt tên operation trung lập như `selectPreset` chỉ khi miền nghiệp vụ thực sự coi chúng tương đương. Nếu không, hãy tách capability hoặc abstraction rõ ràng thay vì ép hai hành vi khác nhau vào một tên chung.

## 11. Bài tập I — Chọn Bridge, Strategy hay Adapter

Với mỗi thay đổi, chọn cấu trúc phù hợp và giải thích:

| Thay đổi | Hướng xử lý |
|---|---|
| Thêm một loại thiết bị hỗ trợ `Device` nhưng không có preset | Concrete implementor mới; basic remote dùng được ngay. |
| Thêm một loại remote có giao diện lệnh bằng giọng nói | Refined abstraction mới; có thể dùng Strategy cho cách diễn giải câu lệnh. |
| SDK TV cũ có `setChannel(int)` thay vì `selectPreset(int)` | Adapter triển khai `TunableDevice` và chuyển lời gọi sang SDK cũ. |
| Cần thay thuật toán nhận diện câu lệnh giọng nói | Strategy cho thuật toán nhận diện, nếu đây là trách nhiệm cần thay thế độc lập. |
| Chỉ đổi màu hoặc nhãn nút trên remote | Cấu hình hoặc UI model; không nhất thiết tạo Bridge abstraction mới. |

Adapter xử lý khác biệt API của một thiết bị hiện có. Bridge vẫn tách loại remote khỏi loại thiết bị. Strategy có thể được sử dụng bên trong remote hoặc adapter khi cần thay một thuật toán, nhưng không thay thế vai trò tách hai hierarchy của Bridge.

## 12. Tiêu chí hoàn thành bài tập

Bạn hoàn thành bài khi có thể chứng minh:

- [ ] Xác định đúng hai nhánh biến thể và lý do thay đổi của từng nhánh.
- [ ] Vẽ được ma trận remote/device và đánh dấu các cặp không hợp lệ.
- [ ] Định nghĩa `Device` cùng các capability interface cần thiết.
- [ ] Xây dựng remote bằng composition và ủy quyền qua interface.
- [ ] Triển khai TV, radio và smart speaker với giới hạn và hành vi riêng.
- [ ] Tạo các tổ hợp hợp lệ mà không viết lớp riêng cho từng cặp.
- [ ] Thêm một remote hoặc device mới mà không sửa nhánh còn lại.
- [ ] Viết test cho ủy quyền, capability, giới hạn âm lượng và lỗi trạng thái.
- [ ] Giải thích được khi nào cần Bridge, Adapter hoặc Strategy.

## 13. Câu hỏi tự đánh giá

**Câu 1.** Vì sao `PresetRemoteControl` nên nhận `TunableDevice` thay vì `Device`?

**Đáp án:** Vì thao tác chọn preset không tồn tại trên mọi thiết bị. Kiểu constructor thể hiện capability bắt buộc và ngăn tổ hợp sai ngay lúc biên dịch.

**Câu 2.** Thêm `InternetRadio` có cần sửa `PresetRemoteControl` không?

**Đáp án:** Không, nếu `InternetRadio` triển khai đúng `TunableDevice` và tuân thủ semantics của hợp đồng.

**Câu 3.** Vì sao không tạo `PresetRemoteForTV` và `PresetRemoteForRadio`?

**Đáp án:** Vì remote biểu diễn tập thao tác cấp cao, còn device thực hiện thao tác. Composition cho phép kết hợp một remote với nhiều implementor tương thích.

**Câu 4.** Có phải mọi tổ hợp giữa remote và device đều cần được hỗ trợ?

**Đáp án:** Không. Capability interface và ma trận tương thích xác định tổ hợp hợp lệ. Bridge tách hai nhánh nhưng không xóa các ràng buộc nghiệp vụ hoặc kỹ thuật.

**Câu 5.** Khi nào `instanceof` có thể xuất hiện hợp lý?

**Đáp án:** Có thể ở ranh giới plugin hoặc composition root để phân loại provider chưa đồng nhất. Không nên dùng trong abstraction để chọn cách thực hiện thao tác backend.

Bài tập này hoàn tất khi hai nhánh có thể phát triển riêng: remote mới sử dụng được device hiện có nếu hợp đồng capability phù hợp; device mới được remote hiện có điều khiển nếu nó triển khai đúng interface. Khi đó, Bridge giúp kiểm soát sự tăng trưởng của hệ thống mà vẫn giữ rõ những tổ hợp được phép và hành vi riêng của từng thiết bị.
