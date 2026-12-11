# Dùng kiểm thử tham số hóa JUnit để bao phủ các tổ hợp hợp lệ

Bridge tách **Abstraction** khỏi **Implementor** để hai chiều biến thể phát triển độc lập. Trong Java, Abstraction thường giữ một tham chiếu đến interface Implementor qua composition, còn client chọn ConcreteImplementor khi khởi tạo. Vì có thể ghép nhiều biến thể ở cả hai phía, kiểm thử từng class riêng lẻ chưa đủ: cần xác nhận các **cặp abstraction–implementation được hỗ trợ** hoạt động đúng khi kết hợp.

JUnit Jupiter cung cấp `@ParameterizedTest` và `@MethodSource` để chạy cùng một kiểm thử với nhiều bộ tham số. Ta có thể định nghĩa rõ ma trận tổ hợp hợp lệ, tạo đối tượng mới cho từng dòng và kiểm tra hành vi ủy quyền của Bridge. Cách này giảm mã kiểm thử lặp lại và giúp người bảo trì nhìn thấy ngay tổ hợp nào đã được kiểm chứng.

## 1. Xác định ma trận tương thích trước khi viết test

Giả sử hệ thống có hai loại báo cáo:

- `PublicReport`: báo cáo công khai, có thể lưu trên backend thông thường.
- `ConfidentialReport`: báo cáo mật, yêu cầu backend có khả năng mã hóa khi lưu.

Hệ thống có hai cách lưu:

- `LocalReportStore`: lưu cục bộ, chỉ cam kết khả năng ghi.
- `SecureReportStore`: kho lưu trữ bảo mật, cam kết khả năng ghi và mã hóa khi lưu.

Ta có hai chiều của Bridge: loại báo cáo là chiều Abstraction và backend lưu trữ là chiều Implementor. Tuy nhiên, không phải mọi cặp đều được phép:

| Loại báo cáo | `LocalReportStore` | `SecureReportStore` |
|---|---|---|
| `PublicReport` | Hợp lệ | Hợp lệ |
| `ConfidentialReport` | Không hợp lệ: thiếu mã hóa khi lưu | Hợp lệ |

Vậy có ba tổ hợp hợp lệ và một tổ hợp không hợp lệ. Test nên phản ánh đúng quy tắc này: kiểm thử tham số hóa tích cực cho ba cặp hợp lệ; kiểm thử từ chối cho cặp còn lại. Không tự động tạo toàn bộ tích Descartes rồi mặc định rằng mọi cặp đều hoạt động.

Khi mở rộng Bridge, ma trận tương thích là một phần của hợp đồng thiết kế. Nó giúp xác định phạm vi kiểm thử mà không che giấu những giới hạn nghiệp vụ hoặc kỹ thuật của từng backend.

## 2. Mã Java mẫu: Abstraction và Implementor có thể kiểm thử độc lập

Ví dụ dưới đây tập trung vào quan hệ Bridge. Hai ConcreteImplementor dùng một `Consumer<String>` để ghi nhận đầu ra, nhờ đó test có thể quan sát thao tác lưu mà không cần hệ thống tệp hoặc dịch vụ bên ngoài. Prefix `LOCAL|` và `SECURE|` chỉ giúp phân biệt đường thực thi trong ví dụ; **prefix `SECURE|` không phải là cơ chế mã hóa**.

```java
import java.util.Objects;
import java.util.Set;
import java.util.function.Consumer;

enum StoreCapability {
    WRITE,
    ENCRYPTION_AT_REST
}

interface ReportStore {
    Set<StoreCapability> capabilities();
    void save(String content);
}

final class LocalReportStore implements ReportStore {
    private final Consumer<String> output;

    LocalReportStore(Consumer<String> output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    @Override
    public Set<StoreCapability> capabilities() {
        return Set.of(StoreCapability.WRITE);
    }

    @Override
    public void save(String content) {
        output.accept("LOCAL|" + content);
    }
}

final class SecureReportStore implements ReportStore {
    private final Consumer<String> output;

    SecureReportStore(Consumer<String> output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    @Override
    public Set<StoreCapability> capabilities() {
        return Set.of(
                StoreCapability.WRITE,
                StoreCapability.ENCRYPTION_AT_REST);
    }

    @Override
    public void save(String content) {
        output.accept("SECURE|" + content);
    }
}

abstract class Report {
    private final ReportStore store;

    protected Report(ReportStore store, boolean requiresEncryption) {
        this.store = Objects.requireNonNull(store, "store");
        if (!store.capabilities().contains(StoreCapability.WRITE)) {
            throw new IllegalArgumentException("Store must support writing");
        }
        if (requiresEncryption && !store.capabilities().contains(
                StoreCapability.ENCRYPTION_AT_REST)) {
            throw new IllegalArgumentException(
                    "Store must support encryption at rest");
        }
    }

    protected abstract String format(String content);

    public final void publish(String content) {
        Objects.requireNonNull(content, "content");
        store.save(format(content));
    }
}

final class PublicReport extends Report {
    PublicReport(ReportStore store) {
        super(store, false);
    }

    @Override
    protected String format(String content) {
        return "[PUBLIC] " + content;
    }
}

final class ConfidentialReport extends Report {
    ConfidentialReport(ReportStore store) {
        super(store, true);
    }

    @Override
    protected String format(String content) {
        return "[CONFIDENTIAL] " + content;
    }
}
```

`Report` là Abstraction: nó kiểm tra năng lực cần thiết, định dạng nội dung qua lớp con rồi gọi `store.save()`. `PublicReport` và `ConfidentialReport` là RefinedAbstraction. `ReportStore` là Implementor; hai backend triển khai hợp đồng này. Constructor injection giữ cho Abstraction không phụ thuộc vào tên hoặc kiểu của backend cụ thể.

Trong ứng dụng thật, `SecureReportStore` phải thực sự áp dụng mã hóa, quản lý khóa và kiểm soát lưu trữ. Mã mô phỏng ở đây chỉ phục vụ kiểm tra logic ghép cặp và ủy quyền. **Kiểm thử ma trận không thay thế kiểm thử tích hợp về bảo mật của backend.**

## 3. Dùng `@MethodSource` cho các tổ hợp hợp lệ

Ta muốn chạy cùng một phép kiểm tra ba lần, tương ứng với ba ô hợp lệ trong bảng. `@MethodSource` cho phép cung cấp một `Stream<Arguments>` gồm loại báo cáo, loại backend và kết quả mong đợi.

Ví dụ dưới đây là lớp kiểm thử JUnit Jupiter. Đặt nó trong cùng package với các class của ví dụ, chẳng hạn file `BridgeCombinationTest.java`. Dự án cần có JUnit Jupiter và module tham số hóa `junit-jupiter-params` trên test classpath.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.EnumSource;
import org.junit.jupiter.params.provider.MethodSource;

class BridgeCombinationTest {
    enum ReportKind { PUBLIC, CONFIDENTIAL }
    enum StoreKind { LOCAL, SECURE }

    private static ReportStore newStore(
            StoreKind kind, Consumer<String> output) {
        switch (kind) {
            case LOCAL:
                return new LocalReportStore(output);
            case SECURE:
                return new SecureReportStore(output);
            default:
                throw new AssertionError("Unexpected store: " + kind);
        }
    }

    private static Report newReport(ReportKind kind, ReportStore store) {
        switch (kind) {
            case PUBLIC:
                return new PublicReport(store);
            case CONFIDENTIAL:
                return new ConfidentialReport(store);
            default:
                throw new AssertionError("Unexpected report: " + kind);
        }
    }

    private static Stream<Arguments> validPairs() {
        return Stream.of(
            Arguments.of(ReportKind.PUBLIC, StoreKind.LOCAL,
                    "LOCAL|[PUBLIC] Tổng doanh thu"),
            Arguments.of(ReportKind.PUBLIC, StoreKind.SECURE,
                    "SECURE|[PUBLIC] Tổng doanh thu"),
            Arguments.of(ReportKind.CONFIDENTIAL, StoreKind.SECURE,
                    "SECURE|[CONFIDENTIAL] Tổng doanh thu")
        );
    }

    @ParameterizedTest(name = "{index}: {0} + {1}")
    @MethodSource("validPairs")
    void publishesWithEverySupportedPair(
            ReportKind reportKind,
            StoreKind storeKind,
            String expectedOutput) {

        List<String> actualOutput = new ArrayList<>();
        ReportStore store = newStore(storeKind, actualOutput::add);
        Report report = newReport(reportKind, store);

        report.publish("Tổng doanh thu");

        assertEquals(List.of(expectedOutput), actualOutput);
    }

    private static Stream<Arguments> invalidPairs() {
        return Stream.of(
            Arguments.of(ReportKind.CONFIDENTIAL, StoreKind.LOCAL)
        );
    }

    @ParameterizedTest(name = "reject: {0} + {1}")
    @MethodSource("invalidPairs")
    void rejectsUnsupportedPairsBeforePublishing(
            ReportKind reportKind, StoreKind storeKind) {

        List<String> actualOutput = new ArrayList<>();
        ReportStore store = newStore(storeKind, actualOutput::add);

        assertThrows(IllegalArgumentException.class,
                () -> newReport(reportKind, store));
        assertTrue(actualOutput.isEmpty());
    }

    @ParameterizedTest(name = "store contract: {0}")
    @EnumSource(StoreKind.class)
    void everyStoreSupportsBasicWrite(StoreKind storeKind) {
        List<String> actualOutput = new ArrayList<>();
        ReportStore store = newStore(storeKind, actualOutput::add);

        assertTrue(store.capabilities().contains(StoreCapability.WRITE));
        store.save("probe");

        assertEquals(1, actualOutput.size());
        assertTrue(actualOutput.get(0).endsWith("|probe"));
    }
}
```

Ba phương thức kiểm thử có nhiệm vụ riêng:

1. `publishesWithEverySupportedPair()` chạy ba lần. Mỗi lần tạo một `ReportStore` và một `Report` mới, gọi `publish()` và so sánh chính xác nội dung được chuyển tới backend.
2. `rejectsUnsupportedPairsBeforePublishing()` chạy trên những cặp bị cấm. Nó xác nhận hệ thống từ chối ghép ngay khi khởi tạo và chưa ghi dữ liệu.
3. `everyStoreSupportsBasicWrite()` chạy một lần cho mỗi giá trị `StoreKind`. Đây là kiểm thử hợp đồng cơ bản ở phía Implementor, tách biệt với ma trận Bridge.

JUnit lấy từng bộ tham số trong `validPairs()` để gọi phương thức test. Thuộc tính `name = "{index}: {0} + {1}"` giúp bản báo cáo kết quả hiển thị rõ cặp đang chạy. Khi một cặp thất bại, ta dễ xác định ngay đó là lỗi ở `PUBLIC + LOCAL`, `PUBLIC + SECURE` hay `CONFIDENTIAL + SECURE`.

## 4. Vì sao đặt dữ liệu test trong `@MethodSource`?

Với hai tham số chuỗi hoặc số đơn giản, `@CsvSource` có thể đủ. Nhưng kiểm thử Bridge thường cần enum, factory, cấu hình, dữ liệu kỳ vọng và cả cặp bất hợp lệ. `@MethodSource` phù hợp vì có thể biểu diễn từng tổ hợp dưới dạng `Arguments` mà không phải ép mọi thứ thành chuỗi CSV.

Trong ví dụ, `ReportKind` và `StoreKind` là enum dành riêng cho phép thử. Hai hàm `newReport()` và `newStore()` thực hiện việc lắp ghép tại test composition root. Chúng không phải là một phần của Abstraction. Điều này giữ cho `Report` tiếp tục chỉ phụ thuộc vào interface `ReportStore`.

Không truyền đối tượng `Report` đã được tạo sẵn từ `validPairs()` nếu đối tượng đó có trạng thái dùng chung. Khi JUnit chạy nhiều tham số, đặc biệt lúc bật parallel execution, test cần dữ liệu độc lập. Tạo đối tượng mới trong mỗi lần test, như ví dụ, giúp tránh tình trạng đầu ra hoặc trạng thái từ một tổ hợp ảnh hưởng đến tổ hợp khác.

### Chọn dữ liệu kỳ vọng như thế nào?

Mỗi dòng `validPairs()` chứa đủ thông tin để xác định kết quả mong đợi. Không nên chỉ kiểm tra `assertDoesNotThrow()` hoặc `assertNotNull()`: những assertion đó không chứng minh Abstraction đã định dạng đúng và ủy quyền đúng cho ConcreteImplementor.

Assertion `assertEquals(List.of(expectedOutput), actualOutput)` xác nhận đồng thời rằng:

- Chỉ có một thao tác lưu được gọi.
- Tên backend được mô phỏng đúng qua prefix `LOCAL|` hoặc `SECURE|`.
- RefinedAbstraction tạo đúng tiền tố nội dung `[PUBLIC]` hoặc `[CONFIDENTIAL]`.
- Nội dung ban đầu được giữ và truyền qua Implementor.

Trong hệ thống thật, nên xác nhận những kết quả có ý nghĩa với hợp đồng: tên tài liệu, dữ liệu lưu, trạng thái giao dịch hoặc thông tin kết quả, tùy loại Bridge đang kiểm thử. Tránh buộc test cấp abstraction phụ thuộc vào chi tiết nội bộ của một SDK cụ thể.

## 5. Kiểm thử cặp không hợp lệ là một phần của độ bao phủ

Một sai lầm thường gặp là chạy kiểm thử chỉ trên ma trận hợp lệ rồi bỏ qua các cặp bị cấm. Với Bridge, kiểm thử từ chối quan trọng vì composition cho phép client truyền các implementation khác nhau vào constructor. Nếu thiếu kiểm tra tương thích, một `ConfidentialReport` có thể nhận backend không đáp ứng chính sách lưu dữ liệu mật.

Trong ví dụ, constructor của `Report` kiểm tra capability trước khi lưu nên phép thử `CONFIDENTIAL + LOCAL` phải ném `IllegalArgumentException`. Điều kiện `actualOutput.isEmpty()` xác nhận không có tác dụng phụ ghi dữ liệu. Với hệ thống nhận nhiều tham số theo request, cần kiểm tra cả các quy tắc phụ thuộc ngữ cảnh như tenant, vùng lưu trữ hoặc hạn mức ngay trước thao tác có tác dụng phụ.

Không nên thay `invalidPairs()` bằng một danh sách tĩnh các tên class rồi dùng `instanceof` trong Abstraction. Quy tắc tương thích phải dựa trên capability hoặc policy có ý nghĩa. Danh sách test chỉ là biểu diễn các trường hợp cần xác minh, không phải nguồn chân lý thay thế cho quy tắc nghiệp vụ.

## 6. Chỉ ma trận test vẫn chưa đủ để kiểm chứng toàn bộ backend

Kiểm thử tham số hóa trên mẫu mô phỏng giúp xác nhận hai chiều được ghép đúng và hợp đồng `publish()` được tuân thủ. Nó không xác nhận rằng `SecureReportStore` thật sự mã hóa dữ liệu, khóa mã hóa được quản lý đúng hoặc backend chịu được lỗi mạng.

Nên tách các mức kiểm thử:

| Mức kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Unit test Abstraction | Xác nhận quy tắc định dạng và ủy quyền qua interface | `PublicReport` gửi đúng nội dung đến fake store |
| Contract test Implementor | Xác nhận mọi backend tuân thủ cùng hợp đồng | Mỗi store lưu một nội dung đúng một lần và báo lỗi nhất quán |
| Parameterized combination test | Xác nhận các cặp hợp lệ hoạt động khi ghép | Ba dòng trong `validPairs()` |
| Negative compatibility test | Chặn cặp không hợp lệ trước khi có tác dụng phụ | `ConfidentialReport + LocalReportStore` bị từ chối |
| Integration test backend | Kiểm chứng hành vi với thư viện và hạ tầng thật | Dữ liệu mật được mã hóa, lưu và đọc lại đúng |

Nhờ phân chia như vậy, khi một parameterized test thất bại, ta dễ xác định phần cần điều tra. Lỗi trong định dạng thường thuộc RefinedAbstraction; lỗi gọi backend thường thuộc ConcreteImplementor; lỗi chấp nhận sai cặp thường thuộc capability hoặc policy lắp ghép.

## 7. Quản lý ma trận khi thêm biến thể

Giả sử bổ sung `ArchiveReport` hoặc `RemoteReportStore`. Cần xác định rõ các cặp hợp lệ trước khi thêm dữ liệu vào `@MethodSource`:

1. Ghi yêu cầu của biến thể mới: cần những thao tác hoặc capability nào?
2. So sánh yêu cầu đó với các Implementor hiện có.
3. Thêm từng cặp hợp lệ vào `validPairs()` với kết quả mong đợi rõ ràng.
4. Thêm cặp bị cấm vào `invalidPairs()` và kiểm tra fail fast.
5. Bổ sung contract test cho ConcreteImplementor mới, gồm lỗi và vòng đời tài nguyên.
6. Kiểm tra lại các cặp được sử dụng thật trong cấu hình hoặc composition root.

Việc có `@MethodSource` không tự đảm bảo dữ liệu test đầy đủ. Nếu quên thêm một cặp vào nguồn tham số, JUnit không tự phát hiện được tổ hợp còn thiếu. Với ma trận lớn, có thể duy trì một mô hình tương thích có cấu trúc dùng chung cho cấu hình và kiểm thử, nhưng cần tránh để test chỉ sao chép máy móc kết quả của mã sản phẩm. Phải có kỳ vọng độc lập từ đặc tả nghiệp vụ.

Khi tất cả cặp đều hợp lệ, có thể sinh tích Descartes trong nguồn tham số. Khi chỉ một phần cặp hợp lệ, hãy lọc theo quy tắc được công bố hoặc liệt kê rõ những cặp được hỗ trợ. Đừng dùng `@EnumSource` trên một chiều rồi cho rằng đã bao phủ các tổ hợp hai chiều.

## 8. Các lỗi thường gặp với kiểm thử tham số hóa Bridge

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm thử từng Abstraction một lần | Bỏ sót lỗi xảy ra khi ghép với backend khác | Dùng nguồn tham số cho từng cặp hợp lệ |
| Lấy tích Descartes mọi class | Chạy cả các cặp không được hỗ trợ | Xây dựng ma trận tương thích trước |
| Test chỉ kiểm tra không có exception | Không phát hiện sai định dạng hoặc sai đường ủy quyền | Assert dữ liệu đầu ra và số lần gọi |
| Dùng chung đối tượng mutable giữa các dòng test | Test ảnh hưởng qua lại hoặc flaky khi chạy song song | Tạo đối tượng mới cho mỗi lần test |
| Chỉ kiểm thử cặp hợp lệ | Cấu hình sai có thể đi vào runtime | Thêm nguồn tham số cho các cặp phải từ chối |
| Test kiểm tra tên class concrete trong Abstraction | Test khóa thiết kế vào implementation cụ thể | Kiểm tra hành vi qua interface và capability |
| Coi mock/fake là bằng chứng backend an toàn | Bỏ sót lỗi mã hóa, I/O hoặc tích hợp thực | Bổ sung integration/contract test cho backend thật |
| Nguồn tham số không cập nhật khi thêm biến thể | Ma trận thực tế và ma trận test lệch nhau | Rà soát nguồn tham số khi thêm Abstraction/Implementor |

## 9. Checklist hoàn tất kiểm thử

- [ ] Đã xác định hai chiều biến thể của Bridge và các cặp được hỗ trợ.
- [ ] Có một `@MethodSource` liệt kê các tổ hợp hợp lệ với kỳ vọng độc lập.
- [ ] Mỗi lần chạy `@ParameterizedTest` tạo instance mới của Abstraction và Implementor.
- [ ] Assertion kiểm tra đúng kết quả và hành vi ủy quyền, không chỉ kiểm tra không ném lỗi.
- [ ] Các cặp không tương thích được kiểm thử từ chối trước tác dụng phụ.
- [ ] Các ConcreteImplementor có kiểm thử hợp đồng riêng, bao gồm trường hợp lỗi.
- [ ] Các cam kết quan trọng như mã hóa, giao dịch hoặc tài nguyên được kiểm thử với implementation thật.
- [ ] Nguồn dữ liệu test được cập nhật khi thêm hoặc thay đổi một chiều biến thể.
- [ ] Test report hiển thị được cặp tham số thất bại để dễ chẩn đoán.

Kiểm thử tham số hóa JUnit giúp chuyển ma trận ghép Bridge thành những ca kiểm thử dễ đọc và dễ mở rộng. Giá trị của cách làm này nằm ở việc kiểm tra **đúng các cặp được phép**, xác nhận Abstraction ủy quyền đúng qua Implementor và từ chối các cặp không phù hợp. Khi kết hợp với contract test và integration test cho từng backend, ta vừa giữ được khả năng thay thế của Bridge vừa kiểm chứng được các cam kết kỹ thuật và nghiệp vụ của hệ thống.
