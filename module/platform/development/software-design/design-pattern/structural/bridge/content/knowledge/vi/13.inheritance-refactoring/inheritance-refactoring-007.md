# Chọn thứ tự chuyển đổi từng nhánh để giảm phạm vi thay đổi

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận diện hai nhánh biến thể đang bị ghép trong một hệ kế thừa.
- Đánh giá nhánh nào nên tách trước dựa trên mức độ biến động, phạm vi phụ thuộc và độ ổn định của hợp đồng.
- Refactor từng bước từ các lớp kết hợp sang Bridge mà vẫn giữ được caller cũ hoạt động trong giai đoạn chuyển tiếp.
- Dùng facade tương thích, factory và composition root để di trú dần.
- Xác định thời điểm an toàn để loại bỏ các lớp kết hợp cũ.

## Vì sao thứ tự refactor quan trọng?

Một hệ thống có thể đã tích lũy nhiều lớp con đại diện cho từng tổ hợp giữa hai chiều biến thể. Ví dụ, ứng dụng điều khiển thiết bị có `BasicRemoteTV`, `AdvancedRemoteTV`, `BasicRemoteRadio` và `AdvancedRemoteRadio`. Mỗi lớp vừa thể hiện tính năng của điều khiển, vừa chứa cách thao tác với thiết bị.

Chuyển toàn bộ cấu trúc sang Bridge trong một lần thường tạo ra phạm vi thay đổi lớn: nhiều lớp, nhiều caller và nhiều điểm khởi tạo cùng phải thay đổi. Nếu phát sinh lỗi, khó xác định lỗi đến từ việc tách abstraction, tách implementation hay từ cách ghép hai phần.

Refactor an toàn nên tách từng nhánh theo một trình tự có chủ đích. Sau mỗi bước, mã vẫn biên dịch được, hành vi hiện tại vẫn được bảo toàn và có thể kiểm tra phạm vi thay đổi trước khi chuyển sang bước tiếp theo.

Trong bài này, “nhánh” chỉ hai chiều biến thể của thiết kế:

- **Nhánh abstraction:** các kiểu điều khiển và chức năng người dùng nhìn thấy.
- **Nhánh implementation:** các loại thiết bị và cách thực hiện thao tác trên từng thiết bị.

Không có một thứ tự cố định phù hợp cho mọi hệ thống. Hãy chọn nhánh có ranh giới rõ, nhiều mã lặp hoặc mức thay đổi cao hơn để tách trước, đồng thời giữ một đường tương thích cho phần còn lại.

## Khảo sát trước khi thay đổi

Trước khi refactor, lập bản đồ các lớp và caller hiện tại. Với mỗi lớp kết hợp, ghi nhận:

- Tính năng điều khiển nào được cung cấp.
- Thiết bị cụ thể nào được thao tác.
- Phần mã nào là quy tắc chung của điều khiển.
- Phần mã nào phụ thuộc vào phần cứng, SDK hoặc giao thức thiết bị.
- Caller nào đang khởi tạo lớp và những API công khai nào đang được sử dụng.
- Những tổ hợp nào thực sự được hỗ trợ trong nghiệp vụ.

Ví dụ, ma trận sau giúp nhìn rõ hai chiều và phạm vi cần chuyển đổi:

| Lớp hiện tại | Nhánh abstraction | Nhánh implementation |
|---|---|---|
| `BasicRemoteTV` | Basic | Television |
| `AdvancedRemoteTV` | Advanced | Television |
| `BasicRemoteRadio` | Basic | Radio |
| `AdvancedRemoteRadio` | Advanced | Radio |

Sau đó, đánh dấu các điểm có rủi ro cao:

- Lớp có nhiều caller hoặc được dùng qua nhiều module.
- Lớp chứa logic nghiệp vụ và mã thiết bị trộn lẫn.
- Lớp thường xuyên thay đổi do yêu cầu riêng của một thiết bị.
- Các lớp cùng một nhánh sao chép nhiều mã giống nhau.
- Có tổ hợp không hợp lệ nhưng hiện chưa được kiểm tra rõ ràng.

Nên có kiểm thử đặc trưng (characterization tests) trước khi di chuyển. Các kiểm thử này ghi nhận hành vi quan sát được của hệ thống hiện tại, ví dụ bật/tắt, tăng âm lượng, tắt tiếng và các giá trị biên. Mục tiêu là bảo vệ hành vi hiện hữu trong quá trình thay đổi cấu trúc, kể cả khi mã cũ chưa được tổ chức tốt.

## Chọn nhánh nào trước?

Hãy dựa vào nơi có nhiều phụ thuộc và nơi hợp đồng có thể ổn định trước. Bảng sau gợi ý cách lựa chọn:

| Tình trạng hiện tại | Nhánh nên tách trước | Lý do |
|---|---|---|
| Mã điều khiển phần cứng bị lặp trong nhiều lớp; các thiết bị thay đổi thường xuyên | Implementation | Gom thao tác thiết bị vào hợp đồng `Device`, giảm mã phụ thuộc phần cứng và cho phép kiểm thử riêng từng thiết bị. |
| API nghiệp vụ đã rõ; các thiết bị đã được đóng gói sau interface ổn định | Abstraction | Tách các biến thể chức năng điều khiển mà không phải di chuyển lại mã thiết bị đã có ranh giới tốt. |
| Cả hai nhánh đều thay đổi nhiều và chưa rõ hợp đồng | Một lát cắt dọc nhỏ (vertical slice) | Chọn một cặp đại diện, tách cả hai phần trong phạm vi nhỏ để kiểm chứng hợp đồng trước khi nhân rộng. |
| Một nhánh chỉ có một biến thể và ít khả năng mở rộng | Chưa tách nhánh đó | Không cần tạo thêm hệ phân cấp nếu chưa có lý do thay đổi độc lập. |

Một cách đánh giá thực tế là xem xét ba yếu tố:

1. **Fan-out:** một thay đổi ở nhánh này ảnh hưởng đến bao nhiêu lớp hoặc caller?
2. **Tần suất thay đổi:** nhánh nào thường xuyên nhận yêu cầu mới hoặc sửa lỗi?
3. **Độ ổn định của hợp đồng:** có thể định nghĩa một interface nhỏ, rõ nghĩa mà các biến thể hiện tại đều đáp ứng không?

Nhánh có fan-out cao và có hợp đồng đủ ổn định thường là ứng viên tốt để tách trước. Nếu fan-out cao nhưng các lớp chưa có ngữ nghĩa chung, hãy làm một lát cắt nhỏ để xác minh hợp đồng thay vì vội tạo interface tổng quát.

## Quy trình mặc định: tách implementation trước

Trong ví dụ Remote Control, mã thao tác TV và Radio thường bị lặp trong nhiều lớp điều khiển. Vì vậy, ta tách nhánh implementation trước. Các lớp điều khiển cũ vẫn tồn tại trong thời gian chuyển tiếp nhưng ủy quyền thao tác thiết bị qua `Device`.

### Bước 1: xác định hợp đồng thiết bị

Tìm các thao tác mà mọi thiết bị thuộc nhóm này phải hỗ trợ với cùng ngữ nghĩa. Ví dụ:

```java
interface Device {
    void powerOn();
    void powerOff();
    int volume();
    void setVolume(int level);
}
```

Hợp đồng này là Implementor. Nó không nên chứa thao tác riêng của một nhà cung cấp hoặc một thiết bị. Nếu có thiết bị không hỗ trợ âm lượng, hãy tách `VolumeDevice` thành capability riêng thay vì bắt thiết bị đó cài đặt một phương thức không có ý nghĩa.

### Bước 2: chuyển logic thiết bị vào Concrete Implementor

Tạo các lớp cụ thể chịu trách nhiệm cho từng thiết bị:

```java
final class Television implements Device {
    private int volume = 20;

    @Override
    public void powerOn() {
        System.out.println("TV bật");
    }

    @Override
    public void powerOff() {
        System.out.println("TV tắt");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        checkVolume(level);
        volume = level;
    }

    private void checkVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
    }
}

final class Radio implements Device {
    private int volume = 15;

    @Override
    public void powerOn() {
        System.out.println("Radio bật");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio tắt");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
        volume = level;
    }
}
```

Sau bước này, chi tiết thao tác TV và Radio đã có chỗ riêng. Tuy nhiên, các lớp kết hợp vẫn có thể còn tồn tại vì caller cũ đang sử dụng tên và constructor của chúng.

### Bước 3: giữ lớp cũ làm facade tương thích

Để giảm phạm vi thay đổi, có thể giữ các lớp cũ như một lớp chuyển tiếp mỏng. Chúng tạo đúng thiết bị rồi ủy quyền cho logic chung:

```java
abstract class LegacyRemoteFacade {
    private final Device device;

    protected LegacyRemoteFacade(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }
}

// Giữ API cũ để caller hiện tại chưa cần thay đổi ngay.
final class BasicRemoteTV extends LegacyRemoteFacade {
    BasicRemoteTV() {
        super(new Television());
    }
}

final class AdvancedRemoteTV extends LegacyRemoteFacade {
    AdvancedRemoteTV() {
        super(new Television());
    }

    public void mute() {
        setVolume(0);
    }
}
```

Các lớp `BasicRemoteRadio` và `AdvancedRemoteRadio` có thể dùng cùng cách chuyển tiếp với `new Radio()`. Trong giai đoạn này, tên lớp cũ vẫn hoạt động, nhưng logic thiết bị đã được tập trung vào Concrete Implementor. Đây là bước trung gian để giảm rủi ro cho caller.

### Bước 4: tách nhánh abstraction

Khi hợp đồng `Device` đã ổn định và các lớp thiết bị đã được kiểm thử độc lập, tạo Abstraction chung cho điều khiển:

```java
abstract class RemoteControl {
    protected final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected final void setVolume(int level) {
        device.setVolume(level);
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
        setVolume(0);
    }
}
```

Lúc này, `BasicRemote` và `AdvancedRemote` chỉ thể hiện biến thể tính năng điều khiển. `Television` và `Radio` chỉ thể hiện biến thể thiết bị. Mỗi chiều có thể được mở rộng độc lập.

### Bước 5: chuyển composition root sang cấu trúc mới

Thay vì khởi tạo lớp kết hợp, caller mới ghép hai đối tượng bằng constructor:

```java
RemoteControl basicTv = new BasicRemote(new Television());
RemoteControl basicRadio = new BasicRemote(new Radio());
AdvancedRemote advancedTv = new AdvancedRemote(new Television());
AdvancedRemote advancedRadio = new AdvancedRemote(new Radio());

basicTv.powerOn();
advancedRadio.powerOn();
advancedRadio.mute();
```

Factory hoặc cấu hình ứng dụng có thể đảm nhiệm việc chọn thiết bị và kiểu điều khiển. Các lớp nghiệp vụ chỉ nhận `RemoteControl` hoặc một kiểu refined phù hợp, không tự tạo lớp kết hợp.

### Bước 6: loại bỏ facade cũ khi caller đã di trú

Chỉ xóa `BasicRemoteTV`, `AdvancedRemoteTV` và các lớp kết hợp tương tự sau khi:

- Không còn caller trực tiếp khởi tạo chúng.
- Các điểm tích hợp bên ngoài đã chuyển sang API mới hoặc có kế hoạch tương thích rõ ràng.
- Kiểm thử hành vi cũ đã được chuyển sang kiểm thử Abstraction, Implementor và các cặp kết hợp.
- Cấu hình, factory và tài liệu sử dụng đã trỏ đến cấu trúc mới.

Nếu lớp cũ là API công khai được module khác sử dụng, có thể giữ facade đã đánh dấu deprecated trong một chu kỳ phát hành. Facade chỉ chuyển tiếp sang Bridge mới và không tiếp tục chứa logic nghiệp vụ hoặc logic thiết bị.

## Khi nào nên tách abstraction trước?

Thứ tự ngược lại phù hợp nếu các thiết bị đã được đóng gói sau một interface ổn định, nhưng logic điều khiển bị lặp trong nhiều lớp theo từng thiết bị. Khi đó, có thể:

1. Xác định API nghiệp vụ chung cho điều khiển.
2. Tạo Abstraction và các Refined Abstraction tương ứng với tính năng.
3. Giữ các cổng thiết bị hiện tại sau một hợp đồng tạm thời ổn định.
4. Chuyển từng lớp điều khiển sang dùng Abstraction mới.
5. Sau khi caller đã dùng API điều khiển chung, chuẩn hóa nhánh thiết bị thành Implementor và Concrete Implementor.

Ví dụ, nếu ứng dụng đã có `TelevisionPort` và `RadioPort` với hợp đồng thống nhất, ta có thể chuyển `BasicRemote` và `AdvancedRemote` sang nhận một cổng thiết bị chung trước. Sau đó, các cổng hiện tại có thể được hợp nhất hoặc đổi tên thành `Device` nếu ngữ nghĩa phù hợp. Không cần tạo một interface mới chỉ để đổi tên; chỉ chuẩn hóa khi hợp đồng hiện tại chưa diễn đạt đúng thao tác chung.

Không nên chọn abstraction trước chỉ vì các lớp điều khiển có tên giống nhau. Nếu mỗi lớp vẫn gọi trực tiếp API riêng của TV hoặc Radio, cần có một ranh giới implementation đủ rõ trước khi các Refined Abstraction có thể dùng chung.

## Chuyển đổi theo lát cắt dọc khi cả hai nhánh đều rủi ro

Nếu cả hai chiều đều có nhiều phụ thuộc và hợp đồng chưa rõ, đừng chuyển đồng loạt toàn bộ hierarchy. Chọn một cặp đại diện, chẳng hạn `AdvancedRemoteTV`, rồi đưa cặp đó qua toàn bộ luồng Bridge:

1. Xác định thao tác nghiệp vụ mà caller cần.
2. Định nghĩa hợp đồng Implementor nhỏ nhất đủ cho thao tác đó.
3. Tạo một Concrete Implementor cho TV.
4. Tạo `AdvancedRemote` giữ implementor bằng composition.
5. Chạy kiểm thử đặc trưng và kiểm thử hợp đồng trên cặp mới.
6. So sánh phạm vi thay đổi và khả năng mở rộng trước khi chuyển cặp tiếp theo.

Khi lát cắt đầu tiên chứng minh được ranh giới phù hợp, áp dụng cùng cấu trúc cho Radio và các kiểu điều khiển còn lại. Nếu trong quá trình đó xuất hiện thao tác không dùng chung hoặc capability khác nhau, điều chỉnh hợp đồng trước khi nhân rộng.

## Quản lý caller và trạng thái chuyển tiếp

Một đợt refactor có thể cần nhiều phiên bản API tồn tại đồng thời. Hãy phân loại caller:

| Nhóm caller | Cách chuyển đổi |
|---|---|
| Caller nội bộ dễ cập nhật | Chuyển trực tiếp sang Abstraction mới khi lớp mới đã sẵn sàng |
| Caller ở module khác nhưng cùng repository | Dùng facade hoặc constructor chuyển tiếp, sau đó di trú theo từng module |
| Caller bên ngoài hoặc API công khai | Giữ compatibility wrapper theo chính sách versioning của sản phẩm |
| Caller chỉ dùng một phần tính năng | Inject abstraction/capability tối thiểu mà caller cần |

Nếu đối tượng cũ lưu trạng thái như âm lượng, nguồn đang bật hoặc kênh hiện tại, cần xác định trạng thái đó nằm ở đâu sau refactor. Thông thường, trạng thái thuộc thiết bị nên được giữ trong Concrete Implementor; trạng thái của phiên điều khiển hoặc quy tắc tương tác thuộc Abstraction. Khi chuyển một đối tượng đang hoạt động, hãy định nghĩa rõ cách sao chép hoặc chuyển giao trạng thái. Không tạo một `Device` mới rồi mặc định rằng nó sẽ giữ trạng thái của đối tượng cũ.

## Kiểm tra sau mỗi bước

Sau từng bước nhỏ, xác minh đúng phạm vi vừa thay đổi:

- **Sau khi tách Implementor:** mỗi thiết bị vượt qua contract test; lớp cũ chuyển tiếp đúng thao tác.
- **Sau khi tách Abstraction:** các kiểu điều khiển giữ nguyên hành vi; không còn phụ thuộc trực tiếp vào lớp thiết bị cụ thể.
- **Sau khi đổi wiring:** factory tạo đúng cặp; cấu hình không hợp lệ bị từ chối sớm.
- **Sau khi chuyển caller:** không còn khởi tạo lớp kết hợp ở nhóm caller đã di trú.
- **Trước khi xóa facade:** tìm toàn bộ tham chiếu, kiểm tra API công khai và chạy kiểm thử tích hợp liên quan.

Nên dùng tìm kiếm mã nguồn để xác định nơi còn tham chiếu đến tên lớp cũ. Không xóa lớp chỉ vì một module đã chuyển xong nếu vẫn còn caller ở module khác. Mỗi bước cần có thay đổi nhỏ, có thể review và có thể hoàn tác độc lập.

## Những sai lầm cần tránh

- **Tách cả hai nhánh cùng lúc trên toàn bộ hệ thống:** làm thay đổi quá nhiều lớp và khiến lỗi khó khoanh vùng.
- **Tạo interface tổng quát quá sớm:** hợp đồng có thể chứa phương thức không có ý nghĩa với mọi triển khai.
- **Giữ hai nguồn logic:** facade cũ và Bridge mới cùng chứa logic điều khiển hoặc thiết bị, khiến hành vi lệch nhau.
- **Di chuyển caller trước khi có đường tương thích:** tạo một thay đổi lớn không cần thiết ở các module phụ thuộc.
- **Xóa lớp cũ ngay sau khi tạo lớp mới:** có thể phá vỡ API công khai hoặc caller chưa được tìm thấy.
- **Chuyển trạng thái không có quy tắc:** tạo implementation mới nhưng bỏ mất trạng thái đang hoạt động.
- **Dùng `instanceof` để bù cho hợp đồng yếu:** khiến Abstraction phụ thuộc vào Concrete Implementor và làm mất lợi ích của Bridge.

## Ghi nhớ

Hãy chọn thứ tự refactor theo fan-out, tần suất thay đổi và độ ổn định của hợp đồng. Trong ví dụ điều khiển thiết bị, tách implementation trước giúp gom thao tác TV và Radio vào `Device`; các lớp cũ có thể tạm thời làm facade. Sau đó tách `RemoteControl` và các Refined Abstraction, chuyển wiring sang composition root rồi loại bỏ facade khi caller đã di trú. Nếu nhánh abstraction đã rõ và thiết bị đã được đóng gói tốt, có thể đảo thứ tự. Khi cả hai nhánh đều rủi ro, hãy chuyển một lát cắt dọc nhỏ trước để kiểm chứng thiết kế.
