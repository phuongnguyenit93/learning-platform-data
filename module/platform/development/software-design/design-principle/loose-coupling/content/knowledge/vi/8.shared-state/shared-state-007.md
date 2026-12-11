# Giảm phụ thuộc giữa kiểm thử do trạng thái còn sót lại

Một bài kiểm thử tốt cần có thể chạy độc lập, theo thứ tự bất kỳ và lặp lại với cùng kết quả khi điều kiện đầu vào không đổi. Điều này khó đạt được nếu một bài kiểm thử để lại trạng thái mà bài khác vô tình sử dụng. Trạng thái còn sót lại có thể nằm trong biến static, singleton, cache, cơ sở dữ liệu, tệp, biến môi trường, hàng đợi thông điệp hoặc dịch vụ dùng chung.

Khi một bài kiểm thử chỉ thành công sau khi một bài khác đã chạy trước, hai bài đang có phụ thuộc ẩn. Đây là một dạng liên kết giữa các kiểm thử: thay đổi thứ tự, chạy riêng một test, chạy song song hoặc chạy trên máy khác có thể làm kết quả khác đi. Những lỗi kiểu này thường tạo ra flaky test, khiến nhóm mất thời gian tìm nguyên nhân và làm giảm độ tin cậy của bộ kiểm thử.

Giảm phụ thuộc do trạng thái còn sót lại là thiết kế mỗi bài kiểm thử có dữ liệu, tài nguyên và vòng đời rõ ràng. Thành phần được kiểm thử nên nhận các phụ thuộc từ bên ngoài, trạng thái cần thiết phải được khởi tạo tường minh, và phần thay đổi trong quá trình chạy phải được cô lập hoặc dọn dẹp có kiểm soát.

## 1. Trạng thái còn sót lại tạo liên kết giữa các bài kiểm thử như thế nào?

Giả sử một test bật cờ tính năng trong biến dùng chung. Một test khác giả định cờ đó đang tắt. Nếu test bật cờ chạy trước, test còn lại thất bại; nếu chạy riêng, nó có thể thành công. Kết quả của test thứ hai không còn phụ thuộc chỉ vào dữ liệu nó tự tạo mà còn phụ thuộc vào lịch sử của tiến trình.

Một bài kiểm thử có thể vô tình làm thay đổi:

- **Trạng thái trong bộ nhớ:** biến static, singleton, registry toàn cục, cache, bộ đếm hoặc đối tượng fixture dùng chung.
- **Dữ liệu lưu trữ:** bản ghi trong database, file, thư mục, object storage hoặc dữ liệu thử nghiệm cố định.
- **Cấu hình tiến trình:** system property, biến môi trường, locale, timezone hoặc working directory.
- **Tài nguyên bên ngoài:** hàng đợi, topic, bucket, tài khoản sandbox, API bên thứ ba hoặc dữ liệu trong dịch vụ dùng chung.
- **Nguồn biến thiên:** đồng hồ hệ thống, số ngẫu nhiên, thứ tự dữ liệu hoặc trạng thái được tạo bởi luồng nền.

| Dấu hiệu | Hệ quả |
| --- | --- |
| Test A phải chạy trước Test B | Bộ kiểm thử phụ thuộc thứ tự |
| Chạy riêng test thì qua, chạy cả suite thì lúc qua lúc lỗi | Có thể có trạng thái rò rỉ hoặc tranh chấp tài nguyên |
| Test chỉ chạy ổn khi không bật parallel execution | Nhiều test đang dùng chung trạng thái có thể thay đổi |
| Phải chạy lại suite hoặc khởi động lại IDE mới hết lỗi | Trạng thái tiến trình hoặc môi trường chưa được cô lập |
| Test dùng ID cố định và dữ liệu từ lần chạy trước | Dữ liệu cũ ảnh hưởng kết quả mới |

Đây không chỉ là vấn đề của framework kiểm thử. Nó phản ánh cách ứng dụng quản lý trạng thái và cách test thiết lập ranh giới với các phụ thuộc.

## 2. Ví dụ: biến static làm hai test phụ thuộc nhau

Xét một registry cờ tính năng đơn giản:

~~~java
public final class FeatureFlags {
    private static final Set<String> enabled = new HashSet<>();

    private FeatureFlags() {}

    public static void enable(String name) {
        enabled.add(name);
    }

    public static void disable(String name) {
        enabled.remove(name);
    }

    public static boolean isEnabled(String name) {
        return enabled.contains(name);
    }
}
~~~

Hai bài kiểm thử có thể trông độc lập:

~~~java
@Test
void enablesNewCheckout() {
    FeatureFlags.enable("new-checkout");
    assertTrue(FeatureFlags.isEnabled("new-checkout"));
}

@Test
void legacyCheckoutIsUsedByDefault() {
    assertFalse(FeatureFlags.isEnabled("new-checkout"));
}
~~~

Test thứ nhất thay đổi trạng thái static và không khôi phục nó. Test thứ hai giả định trạng thái ban đầu nhưng không tự thiết lập giả định đó. Nếu thứ tự chạy thay đổi, kết quả cũng thay đổi.

Có thể sửa tạm bằng cách xóa cờ sau mỗi test, nhưng cách tốt hơn là làm cho trạng thái trở thành phụ thuộc có thể cung cấp:

~~~java
public interface FeatureFlagStore {
    boolean isEnabled(String name);
}

public final class CheckoutPolicy {
    private final FeatureFlagStore flags;

    public CheckoutPolicy(FeatureFlagStore flags) {
        this.flags = flags;
    }

    public CheckoutMode mode() {
        return flags.isEnabled("new-checkout")
                ? CheckoutMode.NEW
                : CheckoutMode.LEGACY;
    }
}
~~~

Trong test, mỗi bài tạo một store riêng:

~~~java
final class InMemoryFeatureFlagStore implements FeatureFlagStore {
    private final Set<String> enabled = new HashSet<>();

    void enable(String name) {
        enabled.add(name);
    }

    @Override
    public boolean isEnabled(String name) {
        return enabled.contains(name);
    }
}

@Test
void newCheckoutCanBeEnabled() {
    var flags = new InMemoryFeatureFlagStore();
    flags.enable("new-checkout");
    var policy = new CheckoutPolicy(flags);

    assertEquals(CheckoutMode.NEW, policy.mode());
}

@Test
void legacyCheckoutIsDefaultForAnEmptyStore() {
    var flags = new InMemoryFeatureFlagStore();
    var policy = new CheckoutPolicy(flags);

    assertEquals(CheckoutMode.LEGACY, policy.mode());
}
~~~

Mỗi test có một object graph mới và tự khai báo trạng thái ban đầu. Constructor injection giúp lộ rõ phụ thuộc, còn implementation trong bộ nhớ tạo ranh giới dễ kiểm soát. Trong production, composition root có thể cung cấp implementation đọc cấu hình thật.

## 3. Tạo dữ liệu độc lập cho từng test

Một test nên tự chuẩn bị dữ liệu mà nó cần thay vì dựa vào dữ liệu được test khác tạo ra. Điều này thường được gọi là arrange-act-assert:

1. **Arrange:** tạo trạng thái ban đầu và phụ thuộc cho test.
2. **Act:** thực hiện hành vi cần kiểm tra.
3. **Assert:** xác nhận kết quả và các tác động quan trọng.

Ví dụ, một test đơn hàng nên tự tạo đơn hàng với trạng thái, tổng tiền và khách hàng phù hợp. Nó không nên giả định rằng một test trước đó đã thêm đơn hàng có mã ORD-100.

Factory hoặc builder có thể giúp tạo dữ liệu hợp lệ:

~~~java
Order order = anOrder()
        .withStatus(OrderStatus.PENDING)
        .withTotal(Money.of(250_000, "VND"))
        .build();
~~~

Factory nên tạo object mới cho mỗi test, tránh trả về một fixture mutable dùng chung. Có thể chia sẻ hàm tạo dữ liệu, nhưng không nên chia sẻ cùng một instance có trạng thái thay đổi.

Một bộ fixture dùng chung là hữu ích khi nó chỉ chứa dữ liệu bất biến. Nếu test có thể thay đổi danh sách, map hoặc thuộc tính trong fixture, hãy tạo bản sao độc lập hoặc dựng fixture mới.

## 4. Cô lập dữ liệu cơ sở dữ liệu

Cơ sở dữ liệu dùng chung là một nguồn trạng thái còn sót lại phổ biến. Các test có thể ghi cùng một bản ghi, dùng chung khóa chính cố định hoặc phụ thuộc vào thứ tự seed dữ liệu.

Ví dụ, hai test cùng sử dụng order ID 100:

- Test A tạo đơn hàng và xác nhận trạng thái PENDING.
- Test B tạo lại đơn hàng ID 100 với trạng thái PAID.
- Nếu bản ghi của A chưa được xóa, test B có thể lỗi unique constraint hoặc đọc nhầm dữ liệu.

Một số chiến lược cô lập:

| Chiến lược | Cách hoạt động | Điều cần lưu ý |
| --- | --- | --- |
| ID duy nhất cho từng test | Dùng UUID hoặc namespace riêng cho bản ghi | Cần dọn dữ liệu sau test hoặc dùng schema tạm |
| Transaction rollback | Chạy test trong transaction và rollback khi kết thúc | Chỉ cô lập được ghi trong transaction đó; kết nối khác hoặc worker bất đồng bộ có thể không nằm trong transaction |
| Schema/database riêng | Mỗi test hoặc mỗi worker có vùng dữ liệu độc lập | Tốn tài nguyên và thời gian khởi tạo |
| Container dùng riêng cho suite | Dựng database sạch cho một lần chạy suite | Test trong suite vẫn cần tránh ghi đè dữ liệu lẫn nhau |
| Cleanup theo khóa sở hữu | Xóa dữ liệu do test tạo bằng ID hoặc run ID riêng | Cleanup phải an toàn và không xóa dữ liệu của test khác |

Với database quan hệ, transaction rollback rất hữu ích cho test tích hợp. Tuy nhiên, nó không tự cô lập mọi tác động. Nếu code mở kết nối khác, commit transaction riêng, gửi message cho worker hoặc gọi dịch vụ ngoài, tác động đó có thể tồn tại sau rollback.

Ví dụ dùng ID duy nhất:

~~~java
@Test
void findsAnOrderByItsId() {
    OrderId orderId = OrderId.of(UUID.randomUUID());
    Order order = anOrder().withId(orderId).build();

    repository.save(order);

    Optional<Order> found = repository.findById(orderId);

    assertTrue(found.isPresent());
    assertEquals(orderId, found.orElseThrow().id());
}
~~~

Nếu dùng database thật trong test, cần có cơ chế dọn dữ liệu tương ứng hoặc database/schema riêng. Không dựa vào việc test khác sẽ xóa bản ghi thay mình.

## 5. Dọn dẹp tài nguyên và khôi phục trạng thái

Một test có thể cần thay đổi tài nguyên dùng chung vì không thể tạo mới cho mỗi lần chạy. Khi đó, phải khôi phục trạng thái một cách có chủ đích và bảo đảm cleanup chạy cả khi assertion hoặc thao tác test thất bại.

Với JUnit, có thể dùng lifecycle hook:

~~~java
private Locale originalLocale;

@BeforeEach
void rememberEnvironment() {
    originalLocale = Locale.getDefault();
}

@AfterEach
void restoreEnvironment() {
    Locale.setDefault(originalLocale);
}
~~~

Ví dụ này lưu và phục hồi locale. Có thể áp dụng nguyên tắc tương tự với system property, timezone hoặc các cấu hình tiến trình khác. Tuy nhiên, thay đổi trạng thái toàn cục vẫn nguy hiểm khi test chạy song song: một test có thể đọc giá trị trong lúc test khác đang thay đổi nó. Với các trạng thái như vậy, tốt hơn là truyền cấu hình trực tiếp vào thành phần hoặc chạy test cần thay đổi toàn cục trong một tiến trình cô lập.

Với tệp tạm, tạo thư mục riêng cho mỗi test:

~~~java
@TempDir
Path temporaryDirectory;

@Test
void writesExportIntoItsOwnTemporaryDirectory() throws IOException {
    Path output = temporaryDirectory.resolve("orders.csv");

    exporter.export(sampleOrders(), output);

    assertTrue(Files.exists(output));
}
~~~

Framework sẽ quản lý thư mục tạm theo vòng đời test. Cách này tránh hai test ghi cùng một đường dẫn cố định trong thư mục làm việc.

Nếu phải tự quản lý tài nguyên, dùng cấu trúc đảm bảo đóng hoặc phục hồi trong mọi nhánh:

~~~java
var previous = configuration.currentValue();
try {
    configuration.setValue("test-mode");
    runScenario();
} finally {
    configuration.setValue(previous);
}
~~~

Cleanup nên dựa trên tài nguyên mà test sở hữu. Không dùng lệnh xóa diện rộng hoặc xóa tất cả dữ liệu của môi trường dùng chung chỉ để làm test sạch.

## 6. Cô lập đồng hồ, số ngẫu nhiên và cấu hình

Một test có thể phụ thuộc vào thời điểm thực tế, múi giờ máy chạy hoặc số ngẫu nhiên. Các yếu tố này làm kết quả khó lặp lại.

### Đồng hồ hệ thống

Thay vì gọi trực tiếp thời gian hiện tại trong logic nghiệp vụ, truyền Clock:

~~~java
public final class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Test có thể dùng đồng hồ cố định:

~~~java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-12-01T10:00:00Z"),
        ZoneOffset.UTC
);

var policy = new SubscriptionPolicy(fixedClock);
assertTrue(policy.isExpired(Instant.parse("2026-12-01T09:00:00Z")));
~~~

Mỗi test chọn thời điểm riêng, không phụ thuộc đồng hồ máy hoặc phải chờ một khoảng thời gian thực.

### Số ngẫu nhiên và định danh

Nếu hành vi cần kiểm tra phụ thuộc vào số ngẫu nhiên, truyền generator hoặc supplier từ bên ngoài. Trong test, dùng nguồn xác định trước. Không nên dựa vào UUID ngẫu nhiên để khẳng định một giá trị cụ thể, trừ khi test chỉ cần bảo đảm định danh khác nhau và hợp lệ.

### Cấu hình

Truyền cấu hình như object bất biến hoặc tham số khởi tạo. Hạn chế đọc trực tiếp biến môi trường và system property ở sâu trong logic. Test có thể tạo cấu hình riêng cho từng trường hợp, còn ứng dụng thật đọc môi trường tại composition root rồi chuyển thành object cấu hình.

## 7. Cache, singleton và trạng thái trong bộ nhớ

Cache hoặc singleton có thể giữ dữ liệu giữa các test trong cùng một tiến trình. Một test làm nóng cache, test khác kỳ vọng cache rỗng; hoặc một test thay đổi singleton, test khác nhận lại instance đã bị biến đổi.

Có một số hướng xử lý:

- Tạo instance mới cho mỗi test nếu vòng đời thành phần cho phép.
- Inject cache hoặc registry qua interface để test dùng implementation riêng.
- Cung cấp thao tác reset rõ ràng và gọi nó trong setup/teardown nếu trạng thái toàn cục không thể tránh.
- Đặt cache trong phạm vi test hoặc worker thay vì static toàn tiến trình.
- Xác định rõ test nào kiểm tra hành vi cache, test nào chỉ cần một nguồn dữ liệu giả.

Không nên xóa toàn bộ cache toàn cục sau mọi test nếu cache đang được dùng bởi các test song song. Reset toàn cục có thể làm test khác mất dữ liệu giữa chừng. Khi cần test cache dùng chung, hãy cô lập tiến trình hoặc khóa tài nguyên một cách tường minh.

## 8. Hàng đợi, sự kiện và công việc bất đồng bộ

Test sử dụng message broker hoặc worker bất đồng bộ thường gặp trạng thái còn sót lại dưới dạng message chưa được tiêu thụ, consumer offset, retry queue hoặc tác vụ vẫn đang chạy.

Các biện pháp thường dùng:

- Dùng topic, queue hoặc routing key riêng theo test hoặc theo worker.
- Gắn run ID và correlation ID duy nhất vào message.
- Chờ điều kiện hoàn thành có timeout thay vì sleep một khoảng thời gian tùy ý.
- Kiểm tra đúng message thuộc test hiện tại, không lấy message đầu tiên trong queue dùng chung.
- Dọn queue hoặc namespace do test tạo sau khi hoàn tất.
- Dừng worker và đóng connection trong teardown.
- Kiểm tra cả trường hợp xử lý lặp hoặc message đến trễ nếu đó là hành vi cần bảo đảm.

Ví dụ, test đặt hàng nên lọc event theo order ID mà test vừa tạo. Nếu test chỉ đọc “event kế tiếp” từ một queue dùng chung, nó có thể nhận event do test khác phát ra và đưa ra kết luận sai.

Với tác vụ nền, test cần một cách quan sát trạng thái hoàn thành như future, latch, callback hoặc endpoint kiểm tra. Sleep cố định thường làm test chậm và vẫn không bảo đảm tác vụ đã xong.

## 9. Trạng thái dùng chung và chạy kiểm thử song song

Chạy song song giúp rút ngắn thời gian suite nhưng làm lộ các giả định về tài nguyên dùng chung. Hai test có thể cùng ghi một file, cập nhật một bản ghi, thay đổi system property hoặc dùng cùng một tài khoản sandbox.

Để hỗ trợ chạy song song:

- Mỗi test tạo ID và tên tài nguyên riêng.
- Không chia sẻ object mutable giữa các test.
- Mỗi test có transaction, schema hoặc namespace dữ liệu phù hợp.
- Các test không thay đổi trạng thái toàn cục cùng lúc.
- Tài nguyên bên ngoài có thể được phân vùng theo worker.
- Cleanup chỉ xóa tài nguyên mà test sở hữu.

Nếu một tài nguyên không thể cô lập và buộc phải dùng chung, có thể đánh dấu nhóm test chạy tuần tự hoặc dùng khóa có phạm vi rõ ràng. Đây nên là giải pháp cho một ranh giới thực sự không thể phân vùng, không phải cách che giấu mọi phụ thuộc trạng thái.

Sơ đồ dưới đây minh họa sự khác nhau:

~~~mermaid
flowchart TB
    subgraph BAD["Không cô lập"]
        A[Test A] --> S[(Shared mutable state)]
        B[Test B] --> S
        C[Test C] --> S
    end
    subgraph GOOD["Cô lập theo test"]
        D[Test A] --> SA[(State A)]
        E[Test B] --> SB[(State B)]
        F[Test C] --> SC[(State C)]
    end
~~~

Trong mô hình cô lập, các test có thể chạy theo thứ tự bất kỳ hoặc song song mà không ghi đè trạng thái của nhau. Nếu cần kiểm tra tương tác giữa nhiều thành phần dùng chung một tài nguyên, hãy viết một test tích hợp riêng với phạm vi và dữ liệu được kiểm soát.

## 10. Phân biệt setup, teardown và reset trạng thái

Ba thao tác này giải quyết những nhu cầu khác nhau:

| Thao tác | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Setup | Tạo trạng thái ban đầu riêng cho test | Tạo repository giả, cấu hình, đơn hàng và thư mục tạm |
| Teardown | Giải phóng tài nguyên do test tạo | Đóng client, dừng worker, xóa file hoặc dữ liệu theo run ID |
| Reset | Đưa một thành phần dùng chung về trạng thái xác định | Xóa cache hoặc khôi phục registry trong test tuần tự |

Setup là nền tảng quan trọng nhất: test phải tự tạo những điều kiện mà nó cần. Teardown giúp tránh rò rỉ tài nguyên. Reset hữu ích khi không thể tạo instance mới, nhưng không nên là lý do để tiếp tục dựa vào trạng thái toàn cục trong thiết kế mới.

Cleanup cần có tính an toàn khi test thất bại giữa chừng. Có thể dùng finally, resource scope hoặc lifecycle hook để bảo đảm đóng tài nguyên. Với dữ liệu bên ngoài, nên ghi lại định danh tài nguyên đã tạo để cleanup có thể nhắm đúng đối tượng.

Không nên để teardown của Test B xóa dữ liệu mà Test A đang dùng. Đây là lý do việc chia sẻ namespace và dùng ID cố định thường gây lỗi khó tái hiện.

## 11. Cách phát hiện test đang phụ thuộc vào trạng thái còn sót lại

Khi gặp test chập chờn hoặc chỉ lỗi trong toàn suite, hãy điều tra theo trình tự:

1. Chạy test thất bại riêng lẻ để xác nhận nó có tự thiết lập trạng thái cần thiết không.
2. Chạy test đó sau các test nghi vấn để xem có quan hệ thứ tự hay không.
3. Chạy lặp hoặc xáo trộn thứ tự test nếu framework hỗ trợ.
4. Tìm biến static, singleton, cache, system property, thư mục cố định, ID cố định và tài nguyên ngoài dùng chung.
5. Kiểm tra setup và teardown có chạy trong cả trường hợp assertion thất bại hay không.
6. Bật chạy song song có kiểm soát để tìm tranh chấp tài nguyên.
7. Xác định test nào tạo trạng thái, test nào tiêu thụ trạng thái và ranh giới nào đang thiếu.

Có thể dùng tìm kiếm mã nguồn để rà soát những điểm có nguy cơ như static mutable field, global registry, thời gian hệ thống hoặc truy cập trực tiếp biến môi trường. Tuy nhiên, không phải mọi biến static đều gây rò rỉ: hằng số bất biến và hàm thuần thường an toàn. Cần xem liệu giá trị có thể thay đổi trong quá trình chạy hay không.

Không nên sửa lỗi bằng cách cố định thứ tự test hoặc thêm sleep tùy tiện. Những biện pháp đó thường che triệu chứng và làm suite mong manh hơn. Hãy sửa nơi trạng thái được tạo, chia sẻ hoặc dọn dẹp.

## 12. Những anti-pattern thường gặp

| Anti-pattern | Vì sao gây vấn đề | Hướng thay thế |
| --- | --- | --- |
| Test dựa vào dữ liệu do test khác tạo | Phụ thuộc thứ tự và lịch sử chạy | Tự tạo fixture trong từng test |
| Biến static mutable dùng chung | Trạng thái sống lâu hơn test | Inject dependency hoặc tạo instance riêng |
| ID cố định trong database | Va chạm giữa test và giữa các lần chạy | ID duy nhất hoặc namespace riêng |
| Cleanup xóa toàn bộ bảng dùng chung | Có thể xóa dữ liệu của test khác | Xóa theo run ID hoặc dùng schema riêng |
| Thay đổi system property mà không khôi phục | Ảnh hưởng test sau và tiến trình | Truyền config hoặc lưu/khôi phục có kiểm soát |
| Dùng sleep để chờ worker | Không xác nhận điều kiện thực sự hoàn tất | Chờ tín hiệu với timeout |
| Khóa toàn bộ suite để test qua | Che giấu trạng thái dùng chung | Cô lập tài nguyên; chỉ tuần tự hóa nơi thật sự cần |
| Một fixture mutable dùng chung | Test này sửa dữ liệu của test khác | Tạo bản sao hoặc fixture mới |

Đặt thứ tự chạy cố định có thể hữu ích để tái hiện lỗi trong lúc điều tra, nhưng không phải giải pháp cuối cùng. Một suite khỏe mạnh nên cho phép chạy từng test và thay đổi thứ tự mà vẫn giữ kết quả nhất quán.

## 13. Liên hệ giữa cô lập kiểm thử và liên kết lỏng

Kiểm thử độc lập là một dấu hiệu cho thấy ranh giới phụ thuộc được thiết kế tốt. Khi một service nhận repository, clock, client hoặc cấu hình qua constructor, test có thể cung cấp implementation riêng và kiểm soát trạng thái. Điều này đồng thời làm rõ thành phần cần gì để hoạt động.

Một số nguyên tắc thiết kế hỗ trợ trực tiếp:

- **Dependency Injection:** đưa phụ thuộc từ bên ngoài vào thay vì tự tìm hoặc tự tạo singleton toàn cục.
- **Encapsulation:** giữ trạng thái bên trong thành phần sở hữu nó và chỉ cung cấp thao tác công khai cần thiết.
- **Dependency Inversion:** logic nghiệp vụ phụ thuộc vào hợp đồng ổn định, cho phép test thay implementation.
- **Pure function và immutable data:** giảm tác động phụ và loại bỏ nhiều nguồn trạng thái có thể thay đổi.
- **Port và adapter:** cô lập database, clock, filesystem, broker hoặc API ngoài để test có thể dùng fake hoặc sandbox riêng.

Không cần mock mọi dependency. Nếu một thành phần nhỏ, thuần và nhanh, dùng implementation thật trong bộ nhớ có thể đơn giản hơn. Điều cần tránh là phụ thuộc ẩn hoặc trạng thái mutable dùng chung khiến test không kiểm soát được điều kiện đầu vào.

## 14. Checklist cho một test độc lập

Trước khi xem một bài kiểm thử là độc lập, hãy tự hỏi:

- Test có tự tạo mọi dữ liệu mà nó cần không?
- Test có thể chạy riêng mà không cần chạy một test khác trước không?
- Nó có dùng object mutable, cache hoặc singleton được chia sẻ không?
- Tài nguyên bên ngoài có namespace hoặc định danh riêng không?
- Thay đổi cấu hình, locale, timezone hoặc đồng hồ có được cô lập không?
- Cleanup có chỉ tác động lên tài nguyên do test sở hữu không?
- Test có thể chạy lặp lại với cùng kết quả khi đầu vào giống nhau không?
- Test có thể chạy song song an toàn hoặc có lý do rõ ràng để chạy tuần tự không?
- Lỗi bất đồng bộ được chờ bằng điều kiện hoàn thành thay vì thời gian ngủ cố định không?
- Phụ thuộc có được truyền vào tường minh để dễ thay thế và kiểm soát không?

Nếu câu trả lời chưa rõ, hãy xác định trạng thái nào đang được chia sẻ và chọn cách cô lập phù hợp với vòng đời của nó.

## 15. Kết luận

Trạng thái còn sót lại tạo ra phụ thuộc ẩn giữa các bài kiểm thử. Một test có thể thất bại vì test trước đã thay đổi biến toàn cục, dữ liệu database, file, cache, cấu hình hoặc message queue. Chạy song song và thay đổi thứ tự thường làm những phụ thuộc này lộ rõ.

Để giảm liên kết giữa các test, hãy thiết lập dữ liệu riêng cho mỗi test, truyền phụ thuộc qua interface hoặc constructor, dùng ID và namespace riêng, cô lập đồng hồ và cấu hình, đồng thời dọn dẹp đúng tài nguyên sở hữu. Reset trạng thái dùng chung chỉ nên là biện pháp có kiểm soát khi không thể tạo instance mới. Một bộ kiểm thử độc lập, lặp lại được và có thể chạy theo thứ tự bất kỳ là bằng chứng quan trọng cho thấy các thành phần và ranh giới của hệ thống đang được thiết kế rõ ràng.
