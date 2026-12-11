# Loại bỏ lớp tổ hợp dư thừa sau khi kiểm thử hồi quy và so sánh hành vi

Khi refactor một cây kế thừa sang **Bridge (Cầu nối)**, việc tạo interface Implementor và các lớp thiết bị mới chưa có nghĩa là có thể xóa ngay những lớp tổ hợp cũ. Các lớp cũ có thể đang chứa những hành vi nhỏ mà tài liệu thiết kế không ghi lại: giá trị mặc định, giới hạn trạng thái, thứ tự thao tác hoặc quy tắc xử lý lỗi.

Muốn loại bỏ lớp tổ hợp an toàn, trước hết cần ghi nhận hành vi hiện tại bằng kiểm thử hồi quy, sau đó chạy cùng kịch bản trên thiết kế Bridge và so sánh kết quả. Chỉ khi hành vi được bảo toàn trong phạm vi yêu cầu, Client đã chuyển sang abstraction mới và không còn tham chiếu đến lớp cũ, ta mới xóa các lớp tổ hợp dư thừa.

## 1. Xác định lớp nào thực sự dư thừa

Giả sử hệ thống điều khiển có hai kiểu remote và hai loại thiết bị:

- Kiểu remote: `Basic` và `Advanced`.
- Loại thiết bị: `Television` và `Radio`.

Thiết kế cũ tạo bốn lớp kết hợp:

```text
BasicTelevisionRemote
AdvancedTelevisionRemote
BasicRadioRemote
AdvancedRadioRemote
```

Các lớp này có thể lặp lại hành vi bật/tắt và điều chỉnh âm lượng. Khác biệt giữa `Basic` và `Advanced` thuộc chiều abstraction; khác biệt giữa TV và radio thuộc chiều implementation. Bridge tách hai chiều đó để có thể kết hợp bằng composition.

Tuy nhiên, trước khi xóa lớp cũ, hãy xác định chúng có chứa hành vi nào ngoài việc kết hợp hai lựa chọn hay không. Ví dụ, `AdvancedRadioRemote` có thể đang giới hạn âm lượng theo cách riêng, còn `BasicTelevisionRemote` có thể có một giá trị khởi tạo khác. Những quy tắc đó phải được chuyển vào đúng abstraction hoặc Concrete Implementor trước khi lớp cũ bị loại bỏ.

## 2. Ghi nhận hành vi hiện tại bằng characterization tests

Characterization test ghi lại điều hệ thống hiện tại thực sự làm. Nó đặc biệt hữu ích khi refactor mã cũ mà không có đặc tả đầy đủ.

Trước khi thay đổi, hãy liệt kê các kịch bản quan trọng:

| Kịch bản | Thao tác | Hành vi cần ghi nhận |
|---|---|---|
| TV cơ bản | Bật nguồn, tăng âm lượng | Trạng thái nguồn và âm lượng cuối cùng |
| Radio cơ bản | Bật nguồn, tăng âm lượng | Trạng thái nguồn và âm lượng cuối cùng |
| TV nâng cao | Bật nguồn, tăng âm lượng, tắt tiếng | Trạng thái nguồn và âm lượng bằng 0 |
| Radio nâng cao | Bật nguồn, tăng âm lượng, tắt tiếng | Trạng thái nguồn và âm lượng bằng 0 |
| Giới hạn âm lượng | Tăng trên mức tối đa hoặc giảm dưới mức tối thiểu | Âm lượng không vượt ngoài miền hợp lệ |
| Bật/tắt nhiều lần | Gửi hai lệnh nguồn liên tiếp | Thiết bị trở về trạng thái ban đầu |

Nên kiểm tra cả trạng thái quan sát được và tác dụng phụ quan trọng. Nếu thao tác bật nguồn gửi lệnh đến phần cứng, test cần xác nhận lệnh được gửi đúng và đúng thứ tự, không chỉ kiểm tra một biến boolean trong bộ nhớ.

Các test ban đầu có thể phản ánh cả hành vi mong muốn lẫn hành vi cũ không còn phù hợp. Hãy phân loại rõ: hành vi nào phải giữ để tương thích, hành vi nào là lỗi đã biết và được phép sửa trong phạm vi refactor. Không nên vô tình biến một lỗi cũ thành hợp đồng mới chỉ vì characterization test ghi nhận nó.

## 3. Thiết kế Bridge sau khi xác định hành vi cần giữ

Sau khi biết hành vi cần bảo toàn, tạo hợp đồng Implementor chứa những thao tác nền tảng mà abstraction sử dụng:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
}
```

TV và radio hiện thực hợp đồng, đồng thời giữ trạng thái riêng:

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
        volume = Math.max(0, Math.min(100, value));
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
        volume = Math.max(0, Math.min(100, value));
    }
}
```

Abstraction giữ tham chiếu đến `Device` bằng composition. Các kiểu remote mở rộng hành vi cấp cao:

```java
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.volume() + 5);
    }

    protected final void muteDevice() {
        device.setVolume(0);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        muteDevice();
    }
}
```

Giờ đây `BasicRemote` có thể kết hợp với TV hoặc radio. `AdvancedRemote` cũng có thể kết hợp với cả hai. Không cần tạo một lớp remote riêng cho từng cặp.

## 4. So sánh hành vi cũ và mới trong cùng kịch bản

Đừng chỉ kiểm tra rằng lớp mới biên dịch hoặc có cùng tên phương thức. Hãy chạy cùng một chuỗi thao tác trên implementation cũ và Bridge mới, sau đó so sánh trạng thái quan sát được.

Ví dụ dưới đây là một chương trình Java độc lập để minh họa cách so sánh. Các lớp `Legacy...` mô phỏng thiết kế kế thừa trước refactor; các lớp `Device`, `Television`, `Radio`, `RemoteControl` và remote mới là thiết kế Bridge sau refactor. Có thể lưu thành `BridgeRegressionRefactor.java`.

```java
public final class BridgeRegressionRefactor {
    // ---------- Thiết kế cũ: lớp tổ hợp ----------
    interface LegacyRemote {
        void power();
        void volumeUp();
        boolean isEnabled();
        int volume();
    }

    interface LegacyAdvancedRemote extends LegacyRemote {
        void mute();
    }

    static abstract class LegacyTelevision {
        private boolean enabled;
        private int volume = 20;

        public void power() {
            enabled = !enabled;
        }

        public void volumeUp() {
            volume = Math.min(100, volume + 5);
        }

        public void mute() {
            volume = 0;
        }

        public boolean isEnabled() {
            return enabled;
        }

        public int volume() {
            return volume;
        }
    }

    static final class LegacyBasicTelevisionRemote
            extends LegacyTelevision implements LegacyRemote {
    }

    static final class LegacyAdvancedTelevisionRemote
            extends LegacyTelevision implements LegacyAdvancedRemote {
    }

    static abstract class LegacyRadio {
        private boolean enabled;
        private int volume = 10;

        public void power() {
            enabled = !enabled;
        }

        public void volumeUp() {
            volume = Math.min(100, volume + 5);
        }

        public void mute() {
            volume = 0;
        }

        public boolean isEnabled() {
            return enabled;
        }

        public int volume() {
            return volume;
        }
    }

    static final class LegacyBasicRadioRemote
            extends LegacyRadio implements LegacyRemote {
    }

    static final class LegacyAdvancedRadioRemote
            extends LegacyRadio implements LegacyAdvancedRemote {
    }

    // ---------- Thiết kế mới: Bridge ----------
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int value);
    }

    static final class Television implements Device {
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
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static final class Radio implements Device {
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
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = java.util.Objects.requireNonNull(device);
        }

        public final void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public final void volumeUp() {
            device.setVolume(device.volume() + 5);
        }

        protected final void muteDevice() {
            device.setVolume(0);
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            muteDevice();
        }
    }

    // ---------- Kịch bản hồi quy dùng chung ----------
    static String state(String kind, boolean enabled, int volume) {
        return kind + "|enabled=" + enabled + "|volume=" + volume;
    }

    static String runLegacyBasic(String kind, LegacyRemote remote) {
        remote.power();
        remote.volumeUp();
        return state(kind, remote.isEnabled(), remote.volume());
    }

    static String runBridgeBasic(String kind, Device device) {
        RemoteControl remote = new BasicRemote(device);
        remote.power();
        remote.volumeUp();
        return state(kind, device.isEnabled(), device.volume());
    }

    static String runLegacyAdvanced(
            String kind, LegacyAdvancedRemote remote) {
        remote.power();
        remote.volumeUp();
        remote.mute();
        return state(kind, remote.isEnabled(), remote.volume());
    }

    static String runBridgeAdvanced(String kind, Device device) {
        AdvancedRemote remote = new AdvancedRemote(device);
        remote.power();
        remote.volumeUp();
        remote.mute();
        return state(kind, device.isEnabled(), device.volume());
    }

    static void assertSame(String scenario, String before, String after) {
        if (!before.equals(after)) {
            throw new AssertionError(
                    scenario + " differs: before=" + before
                            + ", after=" + after);
        }
        System.out.println("PASS " + scenario + ": " + after);
    }

    public static void main(String[] args) {
        assertSame("TV / Basic",
                runLegacyBasic("TV", new LegacyBasicTelevisionRemote()),
                runBridgeBasic("TV", new Television()));

        assertSame("Radio / Basic",
                runLegacyBasic("Radio", new LegacyBasicRadioRemote()),
                runBridgeBasic("Radio", new Radio()));

        assertSame("TV / Advanced",
                runLegacyAdvanced("TV", new LegacyAdvancedTelevisionRemote()),
                runBridgeAdvanced("TV", new Television()));

        assertSame("Radio / Advanced",
                runLegacyAdvanced("Radio", new LegacyAdvancedRadioRemote()),
                runBridgeAdvanced("Radio", new Radio()));

        System.out.println("All regression comparisons passed.");
    }
}
```

Chạy bằng Java 8 trở lên:

```bash
javac BridgeRegressionRefactor.java
java BridgeRegressionRefactor
```

Mỗi kịch bản thực hiện cùng chuỗi thao tác trên lớp cũ và lớp Bridge mới, rồi so sánh trạng thái nguồn và âm lượng. Nếu có khác biệt, test nêu rõ kịch bản và giá trị trước/sau để ta điều tra. Trong dự án thật, nên dùng framework kiểm thử đang có, so sánh thêm giá trị trả về, exception, lời gọi backend và các tác dụng phụ quan trọng.

## 5. Mở rộng kiểm thử trước khi xóa lớp cũ

Bốn kịch bản trên chỉ là điểm khởi đầu. Trước khi loại bỏ lớp tổ hợp, hãy kiểm tra thêm các trường hợp biên và hành vi có ý nghĩa trong hệ thống:

- Âm lượng ở 0 và 100; tăng hoặc giảm vượt giới hạn.
- Gửi lệnh nguồn nhiều lần và xác nhận trạng thái chuyển đúng.
- Thiết bị không kết nối được hoặc từ chối thao tác.
- Khởi tạo remote với implementor `null` hoặc cấu hình không hợp lệ.
- Các trạng thái riêng như kênh TV hoặc tần số radio nếu chúng thuộc phạm vi refactor.
- Thứ tự gọi backend nếu thao tác có tác dụng phụ bên ngoài.
- Tương thích với Client cũ, cấu hình cũ và các module đang phụ thuộc API hiện tại.

Đối với thiết bị thật, có thể dùng fake hoặc mock implementor để kiểm tra logic abstraction, sau đó chạy integration test trên adapter/backend. Test so sánh trạng thái không thay thế kiểm thử giao thức hoặc phần cứng.

## 6. Xóa lớp tổ hợp theo từng bước có kiểm soát

Khi các test hồi quy đã xanh, việc loại bỏ lớp cũ nên diễn ra theo trình tự:

1. **Tạo contract và Concrete Implementor mới.** Giữ nguyên lớp cũ trong lúc xây dựng và kiểm thử Bridge.
2. **Chuyển một Client hoặc một luồng sử dụng.** Cho luồng đó nhận abstraction mới qua constructor hoặc dependency injection.
3. **Chạy so sánh hành vi.** Dùng cùng fixture và kịch bản trên luồng cũ và mới; điều tra mọi khác biệt trước khi chuyển tiếp.
4. **Tìm toàn bộ tham chiếu còn lại.** Kiểm tra import, constructor, factory, cấu hình, reflection, serialization và nơi đăng ký plugin. Một lớp có thể được tạo gián tiếp mà không xuất hiện trong lời gọi `new` trực tiếp.
5. **Chuyển các Client còn lại.** Chỉ thay điểm ghép nối; tránh thêm nhánh kiểm tra Concrete Implementor trong nghiệp vụ.
6. **Xác nhận không còn người dùng lớp cũ.** Dùng tìm kiếm mã nguồn và kiểm tra build để xác nhận không còn tham chiếu hoặc cấu hình cần giữ.
7. **Xóa lớp tổ hợp dư thừa.** Xóa từng nhóm nhỏ sau khi mọi luồng sử dụng đã chuyển và test liên quan vẫn xanh.
8. **Chạy lại toàn bộ kiểm thử hồi quy.** Xác nhận việc xóa lớp cũ không làm thay đổi hành vi hoặc đóng gói.

Không xóa lớp chỉ vì nó có tên giống một lớp mới. Nếu lớp cũ còn chứa quy tắc nghiệp vụ cần thiết, hãy chuyển quy tắc đó vào đúng abstraction, implementor hoặc collaborator trước. Cũng không nên giữ lớp cũ chỉ làm wrapper chuyển tiếp vô thời hạn nếu không còn yêu cầu tương thích hoặc migration.

## 7. Tiêu chí quyết định có thể xóa lớp cũ

| Điều kiện | Bằng chứng cần có |
|---|---|
| Hành vi đã được ghi nhận | Characterization tests bao phủ các luồng đang sử dụng. |
| Bridge mới tương đương | Cùng kịch bản cho kết quả và tác dụng phụ phù hợp. |
| Client đã chuyển đổi | Các luồng nghiệp vụ dùng abstraction mới qua composition. |
| Không còn phụ thuộc lớp cũ | Không còn tham chiếu mã nguồn, cấu hình hoặc cơ chế nạp lớp cần giữ. |
| Contract ổn định | Concrete Implementor đáp ứng cùng ngữ nghĩa và quy ước lỗi. |
| Kiểm thử sau xóa thành công | Build và regression suite chạy qua sau khi lớp cũ được loại bỏ. |

Nếu một điều kiện chưa có bằng chứng, tiếp tục giữ lớp cũ trong giai đoạn migration hoặc xác định rõ phạm vi tương thích cần duy trì. Không nên đánh đồng việc test một ví dụ đơn lẻ chạy đúng với việc toàn bộ hệ thống đã tương thích.

## 8. Phân biệt khác biệt được phép với hồi quy ngoài ý muốn

Refactor đôi khi đi cùng thay đổi yêu cầu. Ví dụ, trước đây radio cho phép âm lượng vượt 100 nhưng yêu cầu mới quy định giới hạn 100. Khi đó, kết quả trước và sau sẽ khác nhau một cách có chủ ý.

Hãy ghi rõ mỗi khác biệt thuộc loại nào:

- **Hồi quy ngoài ý muốn:** hành vi đã cam kết bị thay đổi do refactor. Cần sửa implementation mới hoặc điều chỉnh đường chuyển đổi.
- **Sửa lỗi có chủ ý:** hành vi cũ không đúng yêu cầu; thay đổi phải có quyết định và test mới mô tả hành vi mong muốn.
- **Thay đổi hợp đồng:** API hoặc semantics công khai được thay đổi; cần đánh giá versioning và ảnh hưởng đến Client.
- **Khác biệt môi trường:** backend thật có độ trễ, lỗi kết nối hoặc hành vi vật lý khác fake; cần integration test và xử lý bất đồng bộ phù hợp.

Không nên làm cho test so sánh luôn xanh bằng cách bỏ qua những trường khác biệt mà không giải thích. Mỗi ngoại lệ phải có lý do nghiệp vụ hoặc hợp đồng rõ ràng.

## 9. Những lỗi thường gặp khi dọn lớp sau refactor

**Xóa lớp cũ ngay sau khi code mới biên dịch.** Biên dịch chỉ xác nhận kiểu và chữ ký, không xác nhận hành vi. Hãy chạy regression tests và so sánh trạng thái trước khi xóa.

**Chỉ so sánh kết quả cuối.** Hai luồng có thể cho cùng trạng thái nhưng gọi backend sai thứ tự hoặc phát sinh tác dụng phụ khác. Hãy kiểm tra các tương tác quan trọng và lỗi có thể quan sát.

**Bỏ qua nơi khởi tạo gián tiếp.** Factory, dependency injection, reflection hoặc file cấu hình có thể vẫn tham chiếu lớp cũ. Kiểm tra các đường tạo đối tượng, không chỉ tìm `new`.

**Giữ logic đặc thù trong lớp cũ rồi xóa nó.** Trước khi xóa, xác định từng phương thức và trạng thái còn cần thiết, sau đó chuyển chúng vào đúng trách nhiệm.

**Giữ wrapper cũ không có thời hạn.** Nếu wrapper chỉ tồn tại để tương thích migration, hãy ghi rõ người dùng còn lại và điều kiện loại bỏ. Nếu không còn ai cần nó, xóa để tránh duy trì hai đường đi.

**Sửa test để che giấu khác biệt.** Test phải phản ánh hợp đồng và hành vi mong muốn. Nếu yêu cầu thay đổi, cập nhật đặc tả và test có chủ đích; không hạ tiêu chuẩn chỉ để refactor được thông qua.

## 10. Checklist review cuối cùng

- Các lớp tổ hợp cũ và những trách nhiệm của chúng đã được liệt kê.
- Characterization tests được tạo trước khi thay đổi.
- Bridge mới giữ hành vi chung qua Abstraction và Implementor contract.
- Cùng kịch bản cũ/mới đã được chạy và so sánh.
- Mọi khác biệt đều được phân loại và giải thích.
- Các Client, factory, cấu hình và cơ chế nạp lớp đã được chuyển đổi.
- Không còn tham chiếu cần thiết đến lớp tổ hợp cũ.
- Build và regression suite vẫn thành công sau khi xóa.
- Các test quan trọng được giữ lại để ngăn hồi quy trong những thay đổi sau.

## Kết luận

Chỉ loại bỏ lớp tổ hợp dư thừa sau khi đã ghi nhận hành vi cũ, triển khai Bridge mới và so sánh cùng kịch bản bằng kiểm thử hồi quy. Khi kết quả, tác dụng phụ và hợp đồng đều được xác nhận, hãy chuyển Client sang abstraction mới, tìm hết tham chiếu còn lại rồi xóa các lớp cũ theo từng bước. Cách làm này giúp giảm số lớp kết hợp mà vẫn bảo toàn hành vi mà hệ thống đang dựa vào.
