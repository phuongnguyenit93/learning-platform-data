# Kiểm thử lỗi, tổ hợp không tương thích và thao tác thay implementation

Trong mẫu **Bridge (Cầu nối)**, Abstraction không làm việc trực tiếp với lớp triển khai cụ thể mà ủy quyền qua hợp đồng Implementor. Cấu trúc này cho phép thay đổi kiểu điều khiển và thiết bị theo hai chiều độc lập. Tuy nhiên, việc các lớp biên dịch được không bảo đảm mọi tổ hợp đều hợp lệ, mọi lỗi backend đều được xử lý đúng hoặc việc thay implementation trong lúc chạy luôn an toàn.

Bài học này tập trung vào ba nhóm kiểm thử: **lỗi khi thực hiện thao tác**, **tổ hợp abstraction–implementation không tương thích**, và **thao tác thay Implementor trên một Abstraction đang hoạt động**. Ví dụ Java dùng remote điều khiển TV và máy chiếu để thấy rõ mỗi loại lỗi xuất hiện ở đâu và điều kiện nào phải được giữ sau lỗi.

## 1. Xác định ranh giới và hành vi cần bảo vệ

Trong Bridge, Client gọi Abstraction; Abstraction điều phối hành vi cấp cao; Implementor thực hiện thao tác nền tảng. Vì vậy, kiểm thử cần bao phủ cả từng phía và điểm kết nối giữa chúng.

| Đối tượng kiểm thử | Câu hỏi cần trả lời | Dấu hiệu đạt yêu cầu |
|---|---|---|
| Implementor contract | Mọi backend có tuân thủ cùng ngữ nghĩa không? | Lệnh bật/tắt, trạng thái và quy ước lỗi nhất quán. |
| Abstraction | Có ủy quyền đúng qua interface không? | Gọi đúng thao tác, không kiểm tra tên lớp cụ thể. |
| Tổ hợp hai phía | Backend được chọn có đủ capability không? | Tổ hợp hợp lệ chạy được; tổ hợp sai bị từ chối rõ ràng. |
| Chuyển implementation | Có thể đổi thiết bị mà không để remote rơi vào trạng thái sai không? | Sau khi đổi thành công, lời gọi đi đến thiết bị mới. |
| Chuyển implementation thất bại | Tham chiếu cũ có được giữ không? | Thiết bị cũ vẫn là đích nhận lệnh khi việc đổi bị từ chối. |
| Lỗi backend | Nếu lệnh không thể thực hiện, Client nhận tín hiệu gì? | Không báo thành công giả; lỗi được truyền hoặc chuyển thành kết quả có nghĩa. |

Điểm quan trọng là phân biệt **hợp lệ về kiểu dữ liệu** với **hợp lệ về hành vi**. Một lớp có thể triển khai interface nhưng vẫn vi phạm hợp đồng, chẳng hạn `enable()` không thay đổi trạng thái như đã cam kết. Ngược lại, có thiết bị chỉ cung cấp bật/tắt và hoàn toàn không hỗ trợ điều chỉnh âm lượng; thiết kế cần phát hiện điều đó trước khi remote nâng cao gọi chức năng âm lượng.

## 2. Kiểm thử hợp đồng Implementor trước khi kiểm thử tổ hợp

Giả sử hợp đồng cơ bản chỉ yêu cầu bật/tắt:

```java
interface PowerDevice {
    boolean isEnabled();
    void enable();
    void disable();
}
```

Thiết bị hỗ trợ âm lượng dùng capability chuyên biệt:

```java
interface VolumeDevice extends PowerDevice {
    int volume();
    void setVolume(int percent);
}
```

Trong ví dụ, ta quy định:

- Thiết bị mới tạo ra có trạng thái tắt.
- Sau khi `enable()` thành công, `isEnabled()` trả về `true`; sau khi `disable()` thành công, kết quả là `false`.
- Với `VolumeDevice`, âm lượng được biểu diễn bằng số nguyên từ 0 đến 100. Giá trị ngoài khoảng bị từ chối bằng `IllegalArgumentException` và không làm thay đổi âm lượng đang có.
- Lỗi giao tiếp backend phải được báo rõ; lời gọi thất bại không được âm thầm xem như thành công.

Bộ kiểm thử hợp đồng có thể được chạy lại với TV, máy chiếu và bất kỳ thiết bị mới nào. Nó giúp phát hiện backend vi phạm ngữ nghĩa **trước** khi kiểm tra các tổ hợp remote–device.

> Quy ước trên là hợp đồng minh họa của bài học. Thiết bị thật có thể bật/tắt bất đồng bộ hoặc cần chờ xác nhận từ phần cứng. Khi đó, interface và kiểm thử phải diễn đạt rõ trạng thái mong muốn, trạng thái đã xác nhận và timeout, thay vì giả định mọi thao tác đều hoàn tất tức thì.

## 3. Nhận diện tổ hợp không tương thích

Xét hai kiểu remote và hai loại thiết bị:

- `BasicRemote` chỉ cần `PowerDevice`.
- `AdvancedRemote` cần `VolumeDevice` để thực hiện `mute()`.
- `Television` hỗ trợ nguồn và âm lượng.
- `Projector` trong ví dụ chỉ hỗ trợ nguồn.

Ma trận tương thích là:

| Tổ hợp | Kết quả mong đợi | Lý do |
|---|---|---|
| `BasicRemote` + `Television` | Hợp lệ | TV đáp ứng `PowerDevice`. |
| `BasicRemote` + `Projector` | Hợp lệ | Máy chiếu đáp ứng `PowerDevice`. |
| `AdvancedRemote` + `Television` | Hợp lệ | TV đáp ứng `VolumeDevice`. |
| `AdvancedRemote` + `Projector` | Không hợp lệ | Máy chiếu thiếu capability âm lượng. |

Có hai thời điểm phát hiện tổ hợp sai:

1. **Khi biên dịch:** constructor `AdvancedRemote(VolumeDevice)` không nhận được `Projector` nếu `Projector` chỉ triển khai `PowerDevice`. Java phát hiện lỗi kiểu trước khi chạy.
2. **Khi chạy:** nếu ứng dụng đọc cấu hình động và phương thức `connect(PowerDevice)` cho phép đổi thiết bị, cần kiểm tra capability trước khi gán tham chiếu mới. Nếu không tương thích, thông báo lỗi và giữ nguyên thiết bị cũ.

Không nên dựa vào các nhánh `instanceof Television` hoặc `instanceof Projector` trong mọi phương thức nghiệp vụ. Hợp đồng capability đủ để mô tả yêu cầu; kiểm tra capability có thể tập trung tại **ranh giới kết nối**, nơi đối tượng được chọn hoặc thay thế.

## 4. Quy tắc an toàn khi thay implementation

Một remote có thể giữ `PowerDevice` trong một trường và cung cấp phương thức `connect(...)` để thay thiết bị. Để kiểm thử dễ hiểu, ta xác định rõ các quy tắc:

1. Không cho phép kết nối với `null`.
2. Kiểm tra compatibility **trước khi** ghi tham chiếu mới.
3. Nếu kiểm tra thất bại, tham chiếu đến thiết bị cũ phải được giữ nguyên.
4. Nếu thay thành công, các lời gọi tiếp theo hướng đến thiết bị mới.
5. Việc chuyển kết nối không tự động bật, tắt hay thay đổi trạng thái thiết bị cũ hoặc mới, trừ khi API công bố rõ chính sách đó.

```mermaid
flowchart TD
    A[Client gọi connect ứng viên] --> B{Ứng viên null?}
    B -->|Có| C[Từ chối, giữ thiết bị cũ]
    B -->|Không| D{Đáp ứng capability?}
    D -->|Không| C
    D -->|Có| E[Gán tham chiếu Implementor mới]
    E --> F[Lời gọi tiếp theo đi tới thiết bị mới]
```

Việc cập nhật tham chiếu ở bước cuối giúp thao tác thay thiết bị có tính nguyên tử **về mặt kiểm tra hợp lệ và thay trường tham chiếu** trong ví dụ đơn luồng. Điều đó chưa có nghĩa một kết nối phần cứng phức tạp tự động có rollback toàn bộ. Với tài nguyên thật, còn phải kiểm tra khởi tạo, đóng tài nguyên, timeout và yêu cầu đồng bộ giữa các luồng.

## 5. Ví dụ Java hoàn chỉnh: kiểm thử contract, lỗi và thay thiết bị

Đoạn sau có thể lưu thành `BridgeTestingExample.java`. Tất cả lớp và phép thử nằm trong một tệp để dễ theo dõi. Chương trình không phụ thuộc JUnit; mỗi phép thử ném `AssertionError` nếu kết quả khác mong đợi.

```java
import java.util.Objects;
import java.util.function.Supplier;

public final class BridgeTestingExample {
    // Implementor contract và capability riêng.
    interface PowerDevice {
        boolean isEnabled();
        void enable();
        void disable();
    }

    interface VolumeDevice extends PowerDevice {
        int volume();
        void setVolume(int percent);
    }

    // Concrete Implementor có nguồn và âm lượng.
    static final class Television implements VolumeDevice {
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

        public void setVolume(int percent) {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException("Volume must be 0..100");
            }
            volume = percent;
        }
    }

    // Concrete Implementor chỉ có nguồn.
    static final class Projector implements PowerDevice {
        private boolean enabled;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }
    }

    static final class DeviceCommunicationException
            extends RuntimeException {
        DeviceCommunicationException(String message) {
            super(message);
        }
    }

    // Backend giả lập tình huống mất kết nối.
    static final class UnavailableDevice implements PowerDevice {
        public boolean isEnabled() {
            return false;
        }

        public void enable() {
            throw new DeviceCommunicationException("Backend unreachable");
        }

        public void disable() {
            throw new DeviceCommunicationException("Backend unreachable");
        }
    }

    // Abstraction của Bridge.
    static abstract class RemoteControl {
        private PowerDevice device;

        protected RemoteControl(PowerDevice initial) {
            device = Objects.requireNonNull(initial, "initial");
        }

        // Kiểm tra trước, thay tham chiếu sau.
        public final void connect(PowerDevice next) {
            Objects.requireNonNull(next, "next");
            validateCandidate(next);
            device = next;
        }

        protected void validateCandidate(PowerDevice next) {
            // BasicRemote chấp nhận mọi PowerDevice.
        }

        protected final PowerDevice device() {
            return device;
        }

        public final void power() {
            PowerDevice active = device;
            if (active.isEnabled()) {
                active.disable();
            } else {
                active.enable();
            }
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(PowerDevice initial) {
            super(initial);
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(VolumeDevice initial) {
            super(initial);
        }

        @Override
        protected void validateCandidate(PowerDevice next) {
            if (!(next instanceof VolumeDevice)) {
                throw new IllegalArgumentException(
                        "AdvancedRemote requires VolumeDevice");
            }
        }

        public void mute() {
            // An toàn vì constructor và connect bảo vệ invariant.
            ((VolumeDevice) device()).setVolume(0);
        }
    }

    // Helpers kiểm thử, không phụ thuộc framework.
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Wrong exception type: " + actual, actual);
        }
        throw new AssertionError(
                "Expected exception: " + expected.getSimpleName());
    }

    static void verifyPowerContract(
            Supplier<? extends PowerDevice> factory) {
        PowerDevice device = factory.get();
        check(!device.isEnabled(), "Device must start disabled");
        device.enable();
        check(device.isEnabled(), "enable() must turn it on");
        device.disable();
        check(!device.isEnabled(), "disable() must turn it off");
    }

    static void testCompatibleSwitch() {
        Television tv = new Television();
        Projector projector = new Projector();
        BasicRemote remote = new BasicRemote(tv);

        remote.power();
        check(tv.isEnabled(), "TV was not enabled");

        remote.connect(projector);
        check(tv.isEnabled(), "Switch must not change old device");
        check(!projector.isEnabled(), "New device must keep its state");

        remote.power();
        check(projector.isEnabled(), "Remote did not use new device");
    }

    static void testIncompatibleSwitch() {
        Television tv = new Television();
        Projector projector = new Projector();
        AdvancedRemote remote = new AdvancedRemote(tv);

        expectThrows(IllegalArgumentException.class,
                () -> remote.connect(projector));

        // Phải vẫn gọi được trên TV đã kết nối trước đó.
        remote.mute();
        check(tv.volume() == 0, "Old TV reference was lost");
        check(!projector.isEnabled(), "Rejected device was modified");
    }

    static void testNullSwitch() {
        Television tv = new Television();
        BasicRemote remote = new BasicRemote(tv);

        expectThrows(NullPointerException.class,
                () -> remote.connect(null));
        remote.power();
        check(tv.isEnabled(), "Null attempt must preserve old device");
    }

    static void testBackendFailure() {
        BasicRemote remote = new BasicRemote(new UnavailableDevice());
        expectThrows(DeviceCommunicationException.class, remote::power);
    }

    static void testVolumeContract() {
        Television tv = new Television();
        expectThrows(IllegalArgumentException.class,
                () -> tv.setVolume(101));
        check(tv.volume() == 20,
                "Invalid volume must not change current volume");
    }

    public static void main(String[] args) {
        verifyPowerContract(Television::new);
        verifyPowerContract(Projector::new);
        testCompatibleSwitch();
        testIncompatibleSwitch();
        testNullSwitch();
        testBackendFailure();
        testVolumeContract();
        System.out.println("All Bridge tests passed.");
    }
}
```

Biên dịch và chạy ví dụ bằng Java 8 trở lên:

```bash
javac BridgeTestingExample.java
java BridgeTestingExample
```

Nếu mọi phép kiểm tra đạt, chương trình in `All Bridge tests passed.`. Chỉ cần một điều kiện sai, chương trình ném `AssertionError` hoặc một exception không được mong đợi để chỉ ra lỗi.

Ví dụ giữ `connect(PowerDevice)` ở lớp cơ sở để minh họa việc kiểm tra compatibility **khi chạy**. Đồng thời, constructor của `AdvancedRemote` yêu cầu `VolumeDevice`, nên câu lệnh sau sẽ bị Java từ chối ngay khi biên dịch:

```java
// Không biên dịch: Projector không triển khai VolumeDevice.
// AdvancedRemote remote = new AdvancedRemote(new Projector());
```

Trong hệ thống không cần chuyển thiết bị động, có thể giữ tham chiếu Implementor là `final` và tạo RemoteControl mới mỗi khi đổi backend. Cách đó giảm số trạng thái cần kiểm thử. Chỉ thêm cơ chế `connect` khi nghiệp vụ thật sự cần thay implementation trên cùng đối tượng.

## 6. Đọc kết quả các phép thử

Các phép thử trong ví dụ nhắm vào các tình huống khác nhau:

| Phép thử | Kết quả mong đợi | Rủi ro được phát hiện |
|---|---|---|
| `verifyPowerContract` | TV và máy chiếu bật/tắt đúng. | Concrete Implementor vi phạm ngữ nghĩa chung. |
| `testCompatibleSwitch` | Remote đổi từ TV sang máy chiếu, lệnh tiếp theo đến máy chiếu. | Remote vẫn giữ hoặc gọi nhầm backend cũ. |
| `testIncompatibleSwitch` | AdvancedRemote từ chối máy chiếu và vẫn tắt tiếng được TV. | Gán tham chiếu trước khi kiểm tra capability. |
| `testNullSwitch` | Từ chối `null`, giữ kết nối cũ. | Remote rơi vào trạng thái không có Implementor. |
| `testBackendFailure` | Lỗi kết nối được truyền lên. | Bắt lỗi và báo thành công giả. |
| `testVolumeContract` | Âm lượng sai bị từ chối, giá trị cũ không đổi. | Concrete Implementor làm hỏng invariant trạng thái. |

Một phép thử chỉ thành công khi nó quan sát được hậu điều kiện có ý nghĩa. Ví dụ, chỉ kiểm tra `connect(projector)` không ném exception là chưa đủ; cần gọi tiếp một thao tác để xác minh remote thực sự sử dụng projector.

## 7. Kiểm thử lỗi thực thi và trạng thái sau lỗi

Trong thiết bị thật, lỗi có thể xuất hiện tại nhiều giai đoạn:

1. **Tạo backend:** thiếu cấu hình, sai thông tin kết nối hoặc không cấp phát được tài nguyên.
2. **Kiểm tra compatibility:** không có capability cần thiết hoặc phiên bản giao thức không tương thích.
3. **Kết nối/khởi tạo:** timeout, thiết bị từ chối kết nối hoặc quá trình chuẩn bị không hoàn tất.
4. **Gửi lệnh:** thiết bị mất kết nối giữa chừng, API trả lỗi hoặc trạng thái phần cứng chưa xác nhận.
5. **Đóng kết nối cũ:** giải phóng tài nguyên thất bại hoặc có thao tác còn đang chạy.

Các lỗi này không nhất thiết có cách xử lý giống nhau. Lỗi cấu hình hoặc capability có thể được từ chối trước khi thay tham chiếu. Lỗi thực thi sau khi đã gửi lệnh có thể khiến trạng thái phần cứng **chưa xác định**, nên không được tự ý giả định thao tác đã hoàn tất hay có thể rollback đơn giản.

Nếu API dùng exception, test cần kiểm tra **đúng loại lỗi** và hậu điều kiện trạng thái. Nếu API dùng `Result`, `CompletionStage` hoặc callback, test tương ứng phải xác minh kết quả thất bại, timeout và trạng thái đã báo cho Client.

## 8. Thay implementation có tài nguyên: kiểm thử quy trình prepare–commit

Ví dụ Java chỉ chuyển một tham chiếu trong bộ nhớ. Với backend có socket, driver hoặc phiên đăng nhập, thường cần một quy trình rõ ràng hơn:

```mermaid
flowchart TD
    A[Chọn backend ứng viên] --> B[Khởi tạo và kiểm tra capability]
    B --> C{Prepare thành công?}
    C -->|Không| D[Đóng ứng viên, giữ backend cũ]
    C -->|Có| E[Commit: thay backend đang dùng]
    E --> F[Giải phóng backend cũ theo chính sách]
```

Nên tách kiểm thử thành ba kịch bản:

- **Prepare thất bại:** backend cũ vẫn nhận lệnh; ứng viên mới được dọn tài nguyên.
- **Commit thành công:** lời gọi sau chuyển sang backend mới và trạng thái cũ được xử lý theo chính sách công bố.
- **Dọn backend cũ thất bại:** hệ thống ghi nhận lỗi và xử lý tài nguyên còn lại; không báo rằng mọi bước đã hoàn tất nếu thực tế chưa xong.

Không nên gọi việc thay tham chiếu là một giao dịch phần cứng toàn diện. Nếu hai thiết bị đã nhận các lệnh trước đó, thay tham chiếu không tự hoàn tác những tác dụng phụ này.

## 9. Kiểm thử ma trận tổ hợp khi có nhiều biến thể

Với `m` loại Abstraction và `n` loại Implementor, có thể có đến `m × n` tổ hợp cần xem xét. Bridge giảm số lớp kết hợp phải viết nhưng không tự bảo đảm mọi tổ hợp đều tương thích.

Khi lập ma trận test, hãy phân thành:

- **Tổ hợp được hỗ trợ:** chạy contract test, kiểm tra luồng nghiệp vụ và thao tác điển hình.
- **Tổ hợp không được hỗ trợ:** xác nhận bị từ chối ở constructor, factory hoặc `connect`, cùng thông điệp lỗi rõ ràng.
- **Tổ hợp phụ thuộc cấu hình:** thử cả cấu hình hợp lệ, thiếu thông số và sai phiên bản capability.

Nếu có nhiều backend, có thể dùng parameterized test để chạy lại cùng bộ kiểm thử cho từng factory. Ví dụ, JUnit 5 có thể cấp danh sách `Supplier<? extends PowerDevice>` cho một bộ contract test; mỗi backend mới chỉ cần được đăng ký vào danh sách kiểm thử. Trong thực tế, một số test cần chạy trên fake hoặc mock, còn các lỗi giao thức và trạng thái vật lý phải được kiểm tra bằng integration test riêng.

## 10. Các giới hạn của ví dụ đơn luồng

Mẫu `RemoteControl.connect` phía trên phù hợp để dạy kiểm tra trạng thái khi thay implementation trong **một luồng**. Nếu nhiều luồng có thể cùng gọi `power()` và `connect()`, cần thiết kế thêm cơ chế đồng bộ. Việc đọc biến tham chiếu vào `active` giữ lời gọi `power()` sử dụng cùng một đối tượng trong lần gọi đó, nhưng chưa bảo đảm chính sách chuyển đổi khi các luồng chạy đồng thời.

Trong hệ thống đồng thời, cần xác định:

- Có cho phép lệnh đang chạy trên backend cũ hoàn tất trước khi switch không?
- Có khóa hoặc trạng thái chuyển đổi để ngăn `connect` xen ngang các thao tác không?
- Khi một backend bị đóng, có lời gọi nào vẫn đang sử dụng nó không?
- Client có cần biết chính xác thời điểm bắt đầu sử dụng backend mới không?

Các câu trả lời quyết định test race condition, cancellation, timeout và tài nguyên cần bổ sung. Không nên dùng riêng `volatile` hoặc một phép gán tham chiếu để coi toàn bộ quá trình chuyển thiết bị là an toàn.

## 11. Những lỗi kiểm thử thường gặp

**Chỉ kiểm tra happy path.** Một tổ hợp TV–BasicRemote thành công không chứng minh Projector–AdvancedRemote hợp lệ. Cần kiểm thử cả tổ hợp bị từ chối.

**Chỉ kiểm tra exception mà bỏ qua state.** Sau khi `connect` thất bại, remote có thể đã trỏ đến ứng viên sai nếu code gán trước, kiểm tra sau. Luôn kiểm tra hậu điều kiện trên thiết bị cũ.

**Dùng `instanceof` lớp cụ thể ở mọi thao tác.** Điều đó kéo chi tiết backend về Abstraction. Nếu cần kiểm tra compatibility khi lắp ghép, hãy kiểm tra interface capability ở ranh giới kết nối.

**Giả định bắt exception là rollback.** Một lệnh đã gửi có thể đã làm phần cứng thay đổi trạng thái. Test cần phân biệt rollback tham chiếu trong bộ nhớ với việc phục hồi tác dụng phụ ngoài hệ thống.

**Dùng fake rồi kết luận backend thật đã được kiểm chứng.** Fake giúp xác minh điều phối và quy tắc lỗi, nhưng không mô phỏng đầy đủ timeout, giao thức hay tài nguyên thật. Cần integration test cho các giới hạn đó.

**Không kiểm tra backend cũ sau switch.** Nếu đổi implementation có chính sách giữ trạng thái cũ, test phải xác nhận thiết bị cũ không bị tác động ngoài ý muốn.

## 12. Checklist review

- Có contract test dùng chung cho mọi Concrete Implementor không?
- Tổ hợp hợp lệ và không hợp lệ đều được mô tả rõ bằng capability không?
- `null` và cấu hình sai bị từ chối trước khi thay tham chiếu không?
- Sau khi kết nối thất bại, remote vẫn dùng được Implementor cũ không?
- Sau khi kết nối thành công, các lời gọi tiếp theo đến đúng Implementor mới không?
- Lỗi backend có được báo rõ cho Client hoặc biểu diễn bằng kết quả thất bại không?
- Có phân biệt kiểm thử logic đơn luồng với kiểm thử backend có tài nguyên và đa luồng không?
- Ma trận tương thích được cập nhật khi thêm Refined Abstraction hoặc Concrete Implementor mới không?
- Các test đo hậu điều kiện và tác dụng phụ quan trọng thay vì chỉ kiểm tra không ném exception không?

## Kết luận

Kiểm thử Bridge cần bảo vệ cả hợp đồng Implementor, khả năng kết hợp giữa hai chiều biến thể và hành vi thay implementation. Hãy kiểm tra capability trước khi kết nối, bảo toàn tham chiếu cũ khi bị từ chối, xác nhận lời gọi đến backend mới sau khi chuyển thành công và không che giấu lỗi thực thi. Với backend có tài nguyên hoặc nhiều luồng, cần kiểm thử thêm quy trình chuẩn bị, commit, dọn tài nguyên và đồng bộ. Những kiểm tra này giúp Bridge giữ được sự độc lập giữa Abstraction và Implementation mà vẫn vận hành đúng khi cấu hình hoặc môi trường thay đổi.
