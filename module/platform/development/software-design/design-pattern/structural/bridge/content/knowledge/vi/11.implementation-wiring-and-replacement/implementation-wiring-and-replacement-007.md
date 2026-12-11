# Kiểm tra tương thích và chuyển trạng thái khi thay implementation đang sử dụng

Trong mẫu **Bridge**, abstraction giữ một tham chiếu đến hợp đồng implementation. Khi khởi tạo ứng dụng, client chọn một concrete implementor và truyền nó vào abstraction bằng composition. Nếu cần thay implementation trong lúc chương trình đang chạy, việc thay tham chiếu mới chỉ là một phần của công việc: implementation mới phải tương thích với hợp đồng, được khởi tạo thành công và nhận được phần trạng thái có thể chuyển giao trước khi trở thành implementation đang hoạt động.

Một quy trình thay thế an toàn cần trả lời ba câu hỏi: **implementation mới có đáp ứng yêu cầu hiện tại không, trạng thái nào thuộc abstraction và có thể chuyển sang implementation mới, và thời điểm nào có thể ngừng sử dụng implementation cũ?** Nếu bỏ qua các câu hỏi này, ứng dụng có thể mất cấu hình, làm gián đoạn thao tác đang chạy hoặc để lại tài nguyên chưa được giải phóng.

## 1. Hai thời điểm lắp ghép implementation

Bridge thường được lắp ghép theo một trong hai thời điểm:

- **Khi khởi tạo ứng dụng:** factory hoặc dependency injection container chọn concrete implementor dựa trên cấu hình, môi trường hoặc nền tảng chạy. Constructor của abstraction nhận interface và lưu tham chiếu đó.
- **Trong thời gian chạy:** ứng dụng thay concrete implementor đang được sử dụng khi người dùng đổi thiết bị, chuyển backend, thay renderer hoặc chuyển sang một dịch vụ dự phòng.

Lắp ghép lúc khởi tạo thường đơn giản: đối tượng có phụ thuộc rõ ràng và có thể giữ tham chiếu bất biến. Thay thế lúc chạy cần thêm quy tắc tương thích, quản lý vòng đời, chuyển trạng thái và đồng bộ truy cập.

Ví dụ, một bộ điều khiển âm thanh có thể phát qua loa có dây hoặc loa Bluetooth. `AudioController` là abstraction; `AudioOutput` là implementor; `WiredAudioOutput` và `BluetoothAudioOutput` là các concrete implementor. Bộ điều khiển giữ các thiết lập nghe của người dùng, còn mỗi đầu ra sở hữu kết nối và tài nguyên riêng.

```mermaid
flowchart TB
    C[Client / Composition root]
    subgraph A[Chiều abstraction]
        AC[AudioController]
        B[BasicAudioController]
        N[CinemaAudioController]
        AC --> B
        AC --> N
    end
    subgraph I[Chiều implementation]
        O[AudioOutput]
        W[WiredAudioOutput]
        BT[BluetoothAudioOutput]
        O --> W
        O --> BT
    end
    C --> AC
    AC -. giữ tham chiếu .-> O
    C -. thay output khi chạy .-> BT
```

Khi người dùng chuyển từ loa có dây sang Bluetooth, `AudioController` vẫn giữ vai trò và API cấp cao. Concrete implementor thay đổi phía sau interface.

## 2. Kiểm tra tương thích trước khi lắp ghép

Không nên coi mọi lớp triển khai cùng một interface là có thể thay thế an toàn trong mọi tình huống. Một implementation phải đáp ứng cả hợp đồng hành vi lẫn yêu cầu cụ thể của abstraction đang sử dụng.

### Tương thích về hợp đồng

Các implementation cần thống nhất ý nghĩa của phương thức, không chỉ thống nhất chữ ký. Ví dụ, `setVolume(50)` cần có ý nghĩa nhất quán là đặt mức âm lượng logic ở 50 phần trăm. Nếu một implementation hiểu 50 là mức phần cứng trong thang 0–100 và implementation khác hiểu 50 là mức trong thang 0–255, việc thay thế có thể làm âm lượng thay đổi ngoài dự kiến.

Hợp đồng cần xác định:

- Đơn vị và miền giá trị của tham số.
- Kết quả mong đợi sau khi gọi phương thức.
- Phương thức là đồng bộ hay bất đồng bộ.
- Cách báo lỗi, timeout và trạng thái chưa sẵn sàng.
- Quyền sở hữu dữ liệu và tài nguyên truyền vào.
- Những bảo đảm về thứ tự thao tác và tính lặp an toàn nếu có.

### Tương thích về khả năng

Một abstraction có thể yêu cầu định dạng, giao thức hoặc tính năng cụ thể. Với ví dụ âm thanh, đầu ra phải hỗ trợ tần số lấy mẫu và số kênh mà bộ điều khiển đang sử dụng. Nếu abstraction đang ở chế độ âm thanh rạp chiếu phim, implementation mới cũng cần hỗ trợ chế độ dải động mà trạng thái hiện tại yêu cầu.

| Yêu cầu hiện tại | Đầu ra có dây | Đầu ra Bluetooth |
|---|---|---|
| Âm thanh stereo 48 kHz | Hỗ trợ trong ví dụ | Hỗ trợ trong ví dụ |
| Âm thanh stereo 96 kHz | Hỗ trợ trong ví dụ | Không hỗ trợ trong ví dụ |
| Âm lượng và tắt tiếng | Hỗ trợ | Hỗ trợ |
| Chế độ dải động ban đêm | Hỗ trợ | Hỗ trợ trong ví dụ |

Các giá trị trong bảng là giả định của ví dụ. Trong ứng dụng thực tế, khả năng phải đến từ đặc tả, cấu hình hoặc kiểm tra thiết bị tại thời điểm kết nối.

### Tương thích về vận hành

Một implementation có thể đáp ứng đúng chức năng nhưng không phù hợp với yêu cầu vận hành. Ví dụ, đầu ra Bluetooth có độ trễ cao hơn mức ứng dụng cho phép khi phát âm thanh tương tác. Các tiêu chí như độ trễ, thông lượng, khả năng chịu lỗi, bảo mật, giới hạn bộ nhớ và khả năng phục hồi kết nối cũng có thể là điều kiện tương thích.

Hãy kiểm tra những điều kiện này trước khi đổi implementation. Nếu không đáp ứng, giữ implementation cũ và báo lý do rõ ràng.

## 3. Phân biệt trạng thái có thể chuyển và trạng thái không thể chuyển

Không phải mọi trạng thái nằm trong implementation cũ đều có thể sao chép sang implementation mới. Trước khi thay thế, hãy phân loại trạng thái theo chủ sở hữu và ý nghĩa.

| Nhóm trạng thái | Ví dụ | Cách xử lý khi thay implementation |
|---|---|---|
| Trạng thái logic do abstraction sở hữu | Âm lượng người dùng chọn, trạng thái tắt tiếng, chế độ nghe | Chụp snapshot và áp dụng lên implementation mới nếu hợp đồng hỗ trợ. |
| Trạng thái riêng của implementation | Handle Bluetooth, socket, codec đang mở, buffer phần cứng, ID phiên của nhà cung cấp | Tạo lại hoặc khởi tạo mới; không sao chép trực tiếp. |
| Trạng thái phiên có thể cần di chuyển | Vị trí phát, tác vụ đang xử lý, offset của luồng dữ liệu | Chỉ chuyển khi có hợp đồng checkpoint/restore và quy tắc nhất quán rõ ràng. |
| Trạng thái bên ngoài | Hàng đợi bền vững, bản ghi trong cơ sở dữ liệu, trạng thái của thiết bị từ xa | Đọc lại từ nguồn có thẩm quyền hoặc dùng giao thức đồng bộ riêng. |

Ví dụ, mức âm lượng 65 phần trăm và trạng thái tắt tiếng là ý định của người dùng, nên có thể thuộc abstraction. Kết nối Bluetooth, bộ đệm âm thanh và handle của driver thuộc implementation cũ; chúng không có ý nghĩa khi chuyển sang đầu ra có dây.

Nếu trạng thái cần chuyển là dữ liệu nghiệp vụ hoặc trạng thái phiên quan trọng, đừng dựa vào việc đọc các trường riêng của concrete implementor. Hãy định nghĩa một snapshot trung lập và quy tắc khôi phục rõ ràng trong hợp đồng.

## 4. Quy trình thay thế an toàn

Một lần thay implementation nên đi qua các bước sau:

1. **Tạo ứng viên mới:** factory hoặc dependency injection tạo concrete implementor mới với cấu hình cần thiết.
2. **Kiểm tra tương thích:** xác minh ứng viên hỗ trợ hợp đồng, định dạng và các thiết lập hiện tại.
3. **Khởi tạo ứng viên:** mở kết nối, tạo tài nguyên hoặc chuẩn bị backend mới trong khi implementation cũ vẫn hoạt động.
4. **Chuyển trạng thái có thể mang theo:** áp dụng snapshot trung lập như âm lượng, chế độ nghe hoặc checkpoint được hợp đồng hỗ trợ.
5. **Chuyển điểm sử dụng:** cập nhật tham chiếu trong abstraction để các thao tác mới đi đến implementation mới.
6. **Kết thúc implementation cũ:** ngừng nhận thao tác mới, chờ thao tác đang chạy hoàn tất nếu cần, rồi đóng tài nguyên cũ.
7. **Báo cáo kết quả:** nếu ứng viên thất bại trước bước chuyển điểm sử dụng, giữ nguyên implementation cũ và báo lỗi. Nếu việc dọn dẹp cũ thất bại sau khi đã chuyển, báo riêng lỗi dọn dẹp vì implementation mới đã hoạt động.

Đây là cách chuyển đổi theo kiểu **prepare rồi commit**. Việc chuẩn bị và kiểm tra xảy ra trước khi thay tham chiếu đang hoạt động. Điều đó giúp tránh khoảng thời gian mà abstraction không có implementation hợp lệ.

```mermaid
flowchart TD
    A[Tạo implementation ứng viên] --> B{Đáp ứng hợp đồng và cấu hình?}
    B -- Không --> X[Giữ implementation cũ và báo lỗi]
    B -- Có --> C[Khởi tạo ứng viên]
    C --> D{Khởi tạo thành công?}
    D -- Không --> X
    D -- Có --> E[Áp dụng trạng thái có thể chuyển]
    E --> F{Áp dụng thành công?}
    F -- Không --> G[Đóng ứng viên, giữ implementation cũ]
    G --> X
    F -- Có --> H[Chuyển tham chiếu đang hoạt động]
    H --> I[Drain thao tác cũ và đóng implementation cũ]
    I --> J[Hoàn tất thay thế]
```

## 5. Ví dụ Java: thay đầu ra đang hoạt động và giữ thiết lập người dùng

Ví dụ dưới đây dùng `AudioController` làm abstraction và `AudioOutput` làm implementor. Trạng thái âm lượng, tắt tiếng và chế độ dải động thuộc abstraction. Đầu ra có dây và Bluetooth tự quản lý kết nối cùng tài nguyên riêng.

### Hợp đồng và mô hình trạng thái trung lập

```java
import java.util.Objects;

enum DynamicRangeMode {
    STANDARD,
    NIGHT
}

record AudioFormat(int sampleRateHz, int channels) {
    AudioFormat {
        if (sampleRateHz <= 0 || channels <= 0) {
            throw new IllegalArgumentException("Định dạng âm thanh không hợp lệ");
        }
    }
}

record PlaybackSettings(
    int volumePercent,
    boolean muted,
    DynamicRangeMode dynamicRangeMode
) {
    PlaybackSettings {
        if (volumePercent < 0 || volumePercent > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
        Objects.requireNonNull(dynamicRangeMode);
    }
}

interface AudioOutput extends AutoCloseable {
    boolean supports(AudioFormat format, PlaybackSettings settings);
    void open(AudioFormat format);
    void apply(PlaybackSettings settings);
    void play(byte[] frame);
    @Override
    void close();
}
```

`supports` kiểm tra khả năng của ứng viên với cả định dạng và trạng thái hiện tại. `PlaybackSettings` là snapshot bất biến, không chứa handle, codec hoặc đối tượng của thư viện âm thanh.

### Hai concrete implementor

```java
final class WiredAudioOutput implements AudioOutput {
    @Override
    public boolean supports(AudioFormat format, PlaybackSettings settings) {
        return format.channels() <= 2 && format.sampleRateHz() <= 192_000;
    }

    @Override
    public void open(AudioFormat format) {
        System.out.println("Mở đầu ra có dây: " + format);
    }

    @Override
    public void apply(PlaybackSettings settings) {
        System.out.println("Áp dụng thiết lập cho đầu ra có dây: " + settings);
    }

    @Override
    public void play(byte[] frame) {
        System.out.println("Phát " + frame.length + " byte qua đầu ra có dây");
    }

    @Override
    public void close() {
        System.out.println("Đóng đầu ra có dây");
    }
}

final class BluetoothAudioOutput implements AudioOutput {
    @Override
    public boolean supports(AudioFormat format, PlaybackSettings settings) {
        return format.channels() <= 2 && format.sampleRateHz() <= 48_000;
    }

    @Override
    public void open(AudioFormat format) {
        System.out.println("Kết nối đầu ra Bluetooth: " + format);
    }

    @Override
    public void apply(PlaybackSettings settings) {
        System.out.println("Áp dụng thiết lập cho Bluetooth: " + settings);
    }

    @Override
    public void play(byte[] frame) {
        System.out.println("Gửi " + frame.length + " byte qua Bluetooth");
    }

    @Override
    public void close() {
        System.out.println("Ngắt kết nối Bluetooth");
    }
}
```

Các phương thức `open`, `apply`, `play` và `close` chỉ in thông tin để minh họa vị trí tích hợp. Trong sản phẩm, chúng gọi API âm thanh hoặc driver thực tế. Quy tắc giới hạn sample rate là giả định của ví dụ.

### Abstraction quản lý trạng thái và thay thế

```java
final class OutputReplacementException extends RuntimeException {
    OutputReplacementException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class OutputCleanupException extends RuntimeException {
    OutputCleanupException(String message, Throwable cause) {
        super(message, cause);
    }
}

abstract class AudioController implements AutoCloseable {
    private final AudioFormat format;
    private PlaybackSettings settings = new PlaybackSettings(
        50, false, DynamicRangeMode.STANDARD
    );
    private AudioOutput output;
    private boolean closed;

    protected AudioController(AudioOutput initialOutput, AudioFormat format) {
        this.format = Objects.requireNonNull(format);
        this.output = prepare(initialOutput, format, settings);
    }

    public synchronized void setVolumePercent(int volumePercent) {
        updateSettings(new PlaybackSettings(
            volumePercent, settings.muted(), settings.dynamicRangeMode()
        ));
    }

    public synchronized void setMuted(boolean muted) {
        updateSettings(new PlaybackSettings(
            settings.volumePercent(), muted, settings.dynamicRangeMode()
        ));
    }

    protected final synchronized void setDynamicRangeMode(DynamicRangeMode mode) {
        updateSettings(new PlaybackSettings(
            settings.volumePercent(), settings.muted(), mode
        ));
    }

    public synchronized PlaybackSettings settings() {
        ensureOpen();
        return settings;
    }

    public synchronized void play(byte[] frame) {
        ensureOpen();
        output.play(Objects.requireNonNull(frame).clone());
    }

    public synchronized void replaceOutput(AudioOutput candidate) {
        ensureOpen();
        Objects.requireNonNull(candidate);
        if (candidate == output) {
            return;
        }

        // Chuẩn bị xong ứng viên trước khi đổi tham chiếu đang hoạt động.
        AudioOutput prepared = prepare(candidate, format, settings);
        AudioOutput previous = output;
        output = prepared;

        // Từ đây output mới đã hoạt động; lỗi đóng output cũ là lỗi dọn dẹp.
        try {
            previous.close();
        } catch (RuntimeException cleanupFailure) {
            throw new OutputCleanupException(
                "Đã chuyển sang output mới nhưng không đóng được output cũ.",
                cleanupFailure
            );
        }
    }

    private void updateSettings(PlaybackSettings next) {
        ensureOpen();
        if (!output.supports(format, next)) {
            throw new IllegalArgumentException(
                "Output hiện tại không hỗ trợ thiết lập được yêu cầu"
            );
        }
        output.apply(next);
        settings = next;
    }

    private static AudioOutput prepare(
        AudioOutput candidate,
        AudioFormat format,
        PlaybackSettings settings
    ) {
        Objects.requireNonNull(candidate);
        if (!candidate.supports(format, settings)) {
            throw new IllegalArgumentException(
                "Implementation không tương thích với định dạng hoặc trạng thái hiện tại"
            );
        }

        try {
            candidate.open(format);
            candidate.apply(settings);
            return candidate;
        } catch (RuntimeException failure) {
            try {
                candidate.close();
            } catch (RuntimeException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw new OutputReplacementException(
                "Không thể chuẩn bị implementation mới.", failure
            );
        }
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("AudioController đã đóng");
        }
    }

    @Override
    public synchronized void close() {
        if (!closed) {
            closed = true;
            AudioOutput previous = output;
            output = null;
            previous.close();
        }
    }
}

final class BasicAudioController extends AudioController {
    BasicAudioController(AudioOutput output, AudioFormat format) {
        super(output, format);
    }
}

final class CinemaAudioController extends AudioController {
    CinemaAudioController(AudioOutput output, AudioFormat format) {
        super(output, format);
    }

    public void setNightMode(boolean enabled) {
        setDynamicRangeMode(
            enabled ? DynamicRangeMode.NIGHT : DynamicRangeMode.STANDARD
        );
    }
}
```

Các điểm quan trọng trong cách triển khai:

- `AudioController` giữ trạng thái logic bất biến theo kiểu snapshot. Khi thay output, snapshot hiện tại được áp dụng lên ứng viên.
- `prepare` kiểm tra tương thích, mở ứng viên và áp dụng trạng thái trước khi trả về. Nếu bước chuẩn bị thất bại, ứng viên được đóng và `output` cũ vẫn được giữ.
- `replaceOutput` chỉ cập nhật tham chiếu sau khi ứng viên đã sẵn sàng. Sau thời điểm đó, lỗi đóng output cũ là lỗi dọn dẹp; output mới vẫn đang hoạt động.
- Các phương thức thay đổi trạng thái, phát dữ liệu và thay output được đồng bộ bằng `synchronized`. Điều này tuần tự hóa các thao tác đồng bộ trên cùng controller trong ví dụ.
- `close` kết thúc vòng đời controller và output hiện tại. Không được gọi `play` hoặc `replaceOutput` sau khi đã đóng.

Ví dụ giữ khóa trong lúc `prepare` để làm rõ thứ tự và bảo đảm các thao tác trên controller không xen vào giữa quá trình thay output. Vì `open` có thể chờ phần cứng hoặc mạng, không nên dùng nguyên cách giữ khóa này cho một backend chậm hoặc bất đồng bộ. Trong ứng dụng thực tế, có thể chuẩn bị ứng viên bên ngoài vùng khóa, sau đó vào vùng commit để kiểm tra lại trạng thái hiện tại, áp dụng snapshot mới nhất và đổi tham chiếu. Nếu thiết lập thay đổi trong lúc chuẩn bị, ứng viên cần được cập nhật hoặc việc commit phải bị hủy.

### Lắp ghép lúc khởi tạo và thay thế lúc chạy

```java
public class OutputReplacementDemo {
    public static void main(String[] args) {
        AudioFormat format = new AudioFormat(48_000, 2);

        CinemaAudioController controller = new CinemaAudioController(
            new WiredAudioOutput(), format
        );

        controller.setVolumePercent(72);
        controller.setMuted(false);
        controller.setNightMode(true);

        // Ứng viên Bluetooth được kiểm tra và nhận thiết lập hiện tại.
        controller.replaceOutput(new BluetoothAudioOutput());
        controller.play(new byte[] { 1, 2, 3, 4 });

        controller.close();
    }
}
```

Trong ví dụ, `CinemaAudioController` tiếp tục giữ chế độ nghe, âm lượng và trạng thái tắt tiếng khi chuyển từ đầu ra có dây sang Bluetooth. Nếu đổi định dạng thành stereo 96 kHz, `BluetoothAudioOutput.supports` trả về `false`; controller giữ đầu ra có dây đang hoạt động và từ chối ứng viên.

## 6. Trạng thái nào không nên chuyển?

Việc chuyển trạng thái cần dựa trên ngữ nghĩa, không dựa trên khả năng truy cập trường dữ liệu của lớp cũ.

**Có thể chuyển khi hợp đồng cho phép:**

- Thiết lập người dùng như âm lượng, tắt tiếng hoặc chế độ nghe.
- Cấu hình logic dùng chung như định dạng đầu vào hoặc mức chất lượng mong muốn.
- Checkpoint của một tác vụ nếu có định dạng snapshot trung lập và implementation mới có thể khôi phục chính xác.

**Không nên sao chép trực tiếp:**

- Socket, file handle, kết nối Bluetooth, connection pool hoặc session của thư viện.
- Buffer nội bộ, con trỏ bộ nhớ, thread, lock hoặc callback gắn với implementation cũ.
- ID tài nguyên riêng của nhà cung cấp nếu implementation mới không có cùng namespace.
- Trạng thái chưa xác nhận của thao tác bất đồng bộ nếu chưa có quy tắc xử lý hoặc hủy rõ ràng.

Nếu người dùng cần tiếp tục phát từ cùng vị trí, cần một hợp đồng riêng như `PlaybackCheckpoint exportCheckpoint()` và `restore(PlaybackCheckpoint)`. Hợp đồng phải định nghĩa thời điểm checkpoint, độ chính xác, cách xử lý dữ liệu chưa phát và hành vi khi implementation mới không thể khôi phục. Không nên thêm một phương thức `copyStateFrom(oldImplementation)` vì nó làm các concrete implementor phụ thuộc trực tiếp vào nhau.

## 7. Đồng bộ và thao tác đang chạy

Ví dụ Java dùng `synchronized` để minh họa cách tuần tự hóa thao tác. Trong hệ thống thực tế, cần xác định rõ `play` có hoàn tất việc sử dụng dữ liệu trước khi trả về hay chỉ xếp dữ liệu vào hàng đợi.

- Nếu phương thức là đồng bộ và đã tiêu thụ dữ liệu khi trả về, khóa có thể bảo đảm không thay output giữa thao tác phát.
- Nếu implementation xử lý bất đồng bộ, cần biết những thao tác nào đang chạy, cách drain hàng đợi, cách hủy và cách chờ hoàn tất trước khi đóng output cũ.
- Nếu có nhiều luồng hoặc callback từ thiết bị, một khóa đơn giản có thể không đủ. Có thể cần trạng thái chuyển tiếp như `ACTIVE`, `SWITCHING`, `CLOSED`, một executor tuần tự hoặc cơ chế read/write lock.
- Không giữ khóa ứng dụng quá lâu khi chờ mạng hoặc phần cứng nếu việc đó làm nghẽn các thao tác khác. Cần tách bước chuẩn bị không chặn khỏi thời điểm commit và định nghĩa cách xử lý lệnh đến trong lúc chuyển.

Tương tự, `updateSettings` chỉ cập nhật snapshot logic sau khi `output.apply` trả về thành công. Hợp đồng thực tế cần quy định `apply` có tính nguyên tử hay không. Nếu thiết bị đã áp dụng một phần thiết lập rồi báo lỗi, implementation cần có cách khôi phục hoặc đồng bộ lại trạng thái; abstraction không nên giả định phần cứng đã trở về trạng thái cũ.

Với một hệ thống có thao tác dài, quy trình thường là: ngừng nhận việc mới, drain hoặc checkpoint công việc đang chạy, chuẩn bị implementation mới, chuyển tham chiếu, rồi giải phóng implementation cũ. Chính sách có thể khác nếu sản phẩm ưu tiên chuyển nhanh và chấp nhận hủy thao tác đang chạy.

## 8. Lắp ghép bằng factory và dependency injection

Abstraction không nên tự chọn concrete implementor bằng các nhánh `if` dựa trên tên thư viện hoặc nền tảng. Hãy đặt lựa chọn tại composition root hoặc factory.

```java
interface AudioOutputFactory {
    AudioOutput create(String outputType);
}

final class DefaultAudioOutputFactory implements AudioOutputFactory {
    @Override
    public AudioOutput create(String outputType) {
        return switch (outputType) {
            case "wired" -> new WiredAudioOutput();
            case "bluetooth" -> new BluetoothAudioOutput();
            default -> throw new IllegalArgumentException(
                "Loại output không được hỗ trợ: " + outputType
            );
        };
    }
}
```

Ở thời điểm khởi tạo, cấu hình chọn `outputType` và factory tạo implementor. Khi thay lúc chạy, cùng factory có thể tạo ứng viên mới rồi truyền vào `replaceOutput`. Nếu dùng dependency injection container, container có thể cung cấp factory hoặc các implementation cụ thể theo profile môi trường.

Hãy giữ các quy tắc lựa chọn và lắp ghép ở một nơi. `AudioController` chỉ cần biết `AudioOutput`; nó không cần biết chuỗi cấu hình `"wired"`, `"bluetooth"`, tên driver hoặc cách khởi tạo SDK.

## 9. Kiểm thử thay implementation

Kiểm thử cần xác minh cả trường hợp thành công lẫn thất bại. Một bộ kiểm thử hữu ích có thể bao gồm:

1. **Khởi tạo thành công:** abstraction nhận implementor ban đầu, mở nó và áp dụng thiết lập mặc định.
2. **Thay thế thành công:** ứng viên tương thích được mở, nhận snapshot hiện tại, trở thành output đang hoạt động, sau đó output cũ được đóng.
3. **Không tương thích:** ứng viên không hỗ trợ định dạng hoặc trạng thái; output cũ vẫn nhận được thao tác tiếp theo.
4. **Lỗi mở kết nối:** ứng viên được dọn dẹp; tham chiếu cũ không đổi.
5. **Lỗi áp dụng trạng thái:** ứng viên được đóng; thiết lập và output cũ vẫn được giữ.
6. **Lỗi đóng output cũ:** output mới vẫn là output hoạt động; lỗi dọn dẹp được báo riêng.
7. **Trạng thái được giữ:** âm lượng, tắt tiếng và chế độ nghe không thay đổi sau khi chuyển.
8. **Định dạng không hỗ trợ:** thử chuyển từ 48 kHz sang 96 kHz với Bluetooth và xác nhận ứng viên bị từ chối.
9. **Vòng đời:** sau khi controller đóng, thao tác phát và thay thế đều bị từ chối.
10. **Đồng thời:** nếu sản phẩm hỗ trợ nhiều luồng, kiểm tra lệnh phát đang chạy trong khi có yêu cầu thay output.

Nên dùng fake implementation có thể cấu hình để trả về không tương thích, ném lỗi ở `open`, lỗi ở `apply` hoặc lỗi ở `close`. Nhờ vậy có thể kiểm tra thứ tự sự kiện và xác nhận output cũ không bị đóng quá sớm.

## 10. Lỗi thường gặp khi thay implementation

- **Gán tham chiếu trước khi chuẩn bị ứng viên:** ứng dụng có thể trỏ đến implementation chưa mở được hoặc chưa nhận trạng thái.
- **Đóng implementation cũ quá sớm:** nếu ứng viên thất bại, hệ thống không còn đầu ra đang hoạt động để quay lại.
- **Sao chép trạng thái nội bộ:** chuyển socket, buffer hoặc handle sang implementation khác làm rò rỉ chi tiết và thường không hợp lệ.
- **Giả định cùng interface đồng nghĩa cùng khả năng:** interface chung không bảo đảm cùng định dạng, giới hạn, độ trễ hoặc chế độ vận hành.
- **Không phân biệt lỗi trước và sau commit:** lỗi chuẩn bị cần giữ output cũ; lỗi dọn dẹp sau commit cần được báo như lỗi tài nguyên cũ.
- **Thay tham chiếu mà không đồng bộ:** luồng khác có thể dùng output trong lúc nó đang bị đóng.
- **Để abstraction tự khởi tạo lớp cụ thể:** điều này khiến việc thêm hoặc thay implementation buộc sửa logic cấp cao.
- **Không có chính sách cho thao tác đang chạy:** dữ liệu đang phát hoặc yêu cầu đang xử lý có thể bị mất hoặc chạy trên cả hai implementation.

## 11. Phân biệt thay implementation với thay abstraction

Thay implementation nghĩa là giữ nguyên API và ý nghĩa cấp cao, nhưng thay cách thực hiện phía sau hợp đồng. Ví dụ, `CinemaAudioController` vẫn cung cấp chế độ nghe ban đêm nhưng chuyển từ đầu ra có dây sang Bluetooth.

Nếu yêu cầu mới thay đổi ý nghĩa hoặc tập hành vi của bộ điều khiển, có thể cần một refined abstraction mới. Nếu chỉ thay thuật toán lựa chọn đầu ra, Strategy có thể giải quyết riêng phần chính sách đó. Nếu một API thiết bị cũ không khớp với `AudioOutput`, Adapter có thể chuyển đổi API cũ sang hợp đồng chung. Bridge vẫn giữ vai trò tách hai hệ biến thể và cho phép thay concrete implementor mà không thay API của abstraction.

## 12. Quy trình review trước khi cho phép thay thế

Trước khi đưa cơ chế thay implementation vào sản phẩm, hãy kiểm tra:

1. Hợp đồng implementor có định nghĩa rõ ý nghĩa, đơn vị, lỗi, tính đồng bộ và quyền sở hữu tài nguyên không?
2. Ứng viên có đáp ứng định dạng, khả năng và giới hạn vận hành hiện tại không?
3. Trạng thái nào thuộc abstraction, trạng thái nào riêng của implementation và trạng thái nào nằm ở hệ thống bên ngoài?
4. Có snapshot trung lập cho phần trạng thái cần giữ không?
5. Ứng viên có được chuẩn bị đầy đủ trước khi cập nhật tham chiếu đang hoạt động không?
6. Nếu chuẩn bị thất bại, implementation cũ có tiếp tục hoạt động không?
7. Nếu đóng implementation cũ thất bại sau commit, hệ thống báo lỗi và ghi nhận tài nguyên còn tồn tại như thế nào?
8. Thao tác đang chạy được drain, hoàn tất, chuyển tiếp hay hủy theo chính sách nào?
9. Các kiểm thử đã bao phủ thành công, không tương thích, lỗi khởi tạo, lỗi áp dụng trạng thái, lỗi dọn dẹp và truy cập đồng thời chưa?

## 13. Tự kiểm tra

**Tình huống A:** `WiredAudioOutput` đang phát ở 48 kHz. Người dùng chuyển sang Bluetooth. Có nên sao chép buffer và kết nối nội bộ từ output cũ sang output mới không?

**Gợi ý trả lời:** Không. Đây là trạng thái riêng của implementation. Hãy tạo kết nối Bluetooth mới và chuyển các thiết lập logic trung lập. Nếu cần tiếp tục đúng vị trí phát, định nghĩa checkpoint/restore riêng cho phiên phát.

**Tình huống B:** Ứng dụng đang dùng 96 kHz và Bluetooth chỉ hỗ trợ tối đa 48 kHz. Cần làm gì trước khi thay output?

**Gợi ý trả lời:** Kiểm tra khả năng trước khi mở hoặc commit ứng viên. Nếu không tương thích, giữ output có dây đang hoạt động và báo rằng định dạng hiện tại không được hỗ trợ. Chỉ đổi định dạng nếu sản phẩm có chính sách chuyển đổi chất lượng được xác định rõ.

**Tình huống C:** Ứng viên mới đã mở và nhận thiết lập thành công, nhưng việc đóng output cũ thất bại. Output nào đang hoạt động?

**Gợi ý trả lời:** Output mới đã được commit và đang hoạt động. Đây là lỗi dọn dẹp tài nguyên cũ, cần được báo và theo dõi riêng; không nên giả vờ rằng việc thay thế chưa xảy ra.

**Tình huống D:** Một lớp `AudioController` tự kiểm tra `if (type.equals("bluetooth"))` rồi tạo `new BluetoothAudioOutput()`. Vấn đề nằm ở đâu?

**Gợi ý trả lời:** Abstraction đang phụ thuộc concrete implementor và biết chi tiết cấu hình. Hãy chuyển việc lựa chọn sang factory hoặc composition root, sau đó truyền `AudioOutput` qua constructor hoặc phương thức thay thế.

Thay implementation trong Bridge là một thao tác có vòng đời và quy tắc tương thích. Khi chuẩn bị ứng viên, chuyển trạng thái logic có thể mang theo, commit tham chiếu rồi mới giải phóng implementation cũ, abstraction có thể đổi cách thực hiện mà vẫn giữ API cấp cao ổn định.
