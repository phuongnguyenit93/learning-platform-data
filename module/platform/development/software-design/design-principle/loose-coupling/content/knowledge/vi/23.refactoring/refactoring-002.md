# Bổ sung kiểm thử đặc trưng trước khi đổi cấu trúc

**Chương:** Tái cấu trúc  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Khi tái cấu trúc một hệ thống đang chạy, khó khăn lớn thường không nằm ở việc viết lại class hay chia package. Khó khăn là xác định chính xác hệ thống hiện tại đang làm gì và phần hành vi nào caller đang dựa vào. Một đoạn code cũ có thể chứa quy tắc nghiệp vụ chưa được tài liệu hóa, xử lý biên hình thành qua nhiều năm, định dạng dữ liệu mà hệ thống khác đang đọc hoặc tác dụng phụ mà vận hành đang phụ thuộc. Nếu thay đổi cấu trúc trước khi hiểu các hành vi đó, một refactor tưởng như an toàn có thể vô tình làm thay đổi kết quả.

**Kiểm thử đặc trưng** (*characterization testing*) là cách viết test để ghi nhận hành vi quan sát được của implementation hiện tại. Test giúp trả lời: với đầu vào và trạng thái cụ thể, hệ thống đang trả kết quả gì, thay đổi dữ liệu nào, phát thông điệp nào và tương tác với dependency ra sao? Sau khi có baseline, nhóm có thể thay đổi cấu trúc từng bước và chạy lại test để phát hiện khác biệt.

Kiểm thử đặc trưng đặc biệt hữu ích khi hệ thống thiếu test, tài liệu không đầy đủ, code khó đọc hoặc có nhiều dependency. Nó tạo lưới an toàn cho quá trình cải thiện encapsulation, đưa dependency qua port, tách adapter và giảm coupling. Tuy nhiên, test ghi nhận hành vi hiện tại không tự chứng minh hành vi đó đúng. Nhóm cần phân biệt hành vi được xác nhận là hợp đồng cần giữ với hành vi bất thường cần sửa theo quyết định nghiệp vụ.

## 1. Kiểm thử đặc trưng là gì?

Một test thông thường thường bắt đầu từ yêu cầu hoặc đặc tả: với đầu vào X, hệ thống phải trả kết quả Y. Kiểm thử đặc trưng bắt đầu từ implementation đang tồn tại: với đầu vào X, hệ thống thực tế trả kết quả nào?

Ví dụ, tài liệu nghiệp vụ chỉ nói “đơn hàng nội thành được miễn phí giao hàng từ một ngưỡng nhất định”, nhưng code cũ có thể:

- dùng ngưỡng khác nhau theo khu vực;
- tính phí theo tổng tiền trước hoặc sau giảm giá;
- xử lý mã khu vực không nhận diện bằng một mức phí mặc định;
- làm tròn tiền ở từng dòng hàng thay vì cuối hóa đơn;
- trả `null` trong một trường hợp dữ liệu thiếu;
- áp dụng một ngoại lệ tồn tại từ lâu cho nhóm khách hàng cụ thể.

Characterization test ghi lại các kết quả thực tế này trước khi thay đổi cách tổ chức code. Khi test chạy ổn định, nhóm có thể tách logic tính phí khỏi controller hoặc thay implementation mà vẫn kiểm tra được những trường hợp đã quan sát.

### 1.1. Test đặc trưng và test đặc tả khác nhau

| Khía cạnh | Characterization test | Test đặc tả/acceptance test |
|---|---|---|
| Điểm xuất phát | Hành vi đang chạy | Quy tắc được yêu cầu |
| Câu hỏi | “Hiện tại hệ thống làm gì?” | “Hệ thống cần làm gì?” |
| Kết quả ban đầu | Có thể ghi nhận cả hành vi lạ hoặc lỗi | Phải phản ánh hành vi được chấp nhận |
| Mục tiêu chính | Bảo vệ baseline khi thay đổi cấu trúc | Xác minh hệ thống đáp ứng yêu cầu |
| Cách dùng | Trước và trong refactor | Phát triển tính năng, sửa lỗi và xác nhận nghiệp vụ |

Hai loại test có thể cùng tồn tại. Khi đã hiểu và xác nhận hành vi hiện tại, nhóm có thể chuyển các trường hợp quan trọng thành test đặc tả có tên và assertion diễn đạt quy tắc nghiệp vụ. Characterization test còn lại giúp phát hiện những khác biệt chưa được giải thích trong quá trình chuyển đổi.

### 1.2. Vì sao cần test trước khi đổi cấu trúc?

Refactor lý tưởng thay đổi cấu trúc bên trong nhưng giữ hành vi quan sát được. Nếu không có baseline, nhóm không có bằng chứng đáng tin cậy để phân biệt:

- khác biệt do refactor vô tình gây ra;
- lỗi đã tồn tại trước khi refactor;
- thay đổi hành vi được chủ động yêu cầu;
- khác biệt do dữ liệu, môi trường hoặc dependency ngoài kiểm soát.

Test đặc trưng cung cấp mốc so sánh trước khi code thay đổi. Nó không loại bỏ mọi rủi ro, nhưng làm cho khác biệt dễ phát hiện, tái hiện và thảo luận hơn.

## 2. Chọn đúng hành vi cần ghi nhận

Không nên cố viết test cho mọi dòng code của hệ thống cũ. Bắt đầu từ hành vi có giá trị với caller và có rủi ro bị ảnh hưởng khi tái cấu trúc.

Các câu hỏi cần trả lời:

- Ai gọi thành phần này và họ quan sát được điều gì?
- Những đầu vào nào đại diện cho các nhánh nghiệp vụ quan trọng?
- Kết quả nào được trả về hoặc lưu lại?
- Có event, email, payment, file hoặc tác dụng phụ nào được tạo không?
- Hệ thống phản ứng thế nào khi dữ liệu thiếu, sai hoặc ở trạng thái bất thường?
- Dependency nào có thể làm kết quả thay đổi theo thời gian hoặc môi trường?
- Hành vi nào đang được tài liệu hoặc consumer bên ngoài dựa vào?

### 2.1. Ưu tiên theo rủi ro

Một cách thực tế là ưu tiên các luồng:

1. ảnh hưởng tới tiền, quyền truy cập, dữ liệu quan trọng hoặc trạng thái nghiệp vụ;
2. được nhiều consumer sử dụng;
3. có nhiều nhánh điều kiện hoặc quy tắc khó hiểu;
4. đang được sửa thường xuyên;
5. phụ thuộc vào SDK, database, filesystem hoặc service bên ngoài;
6. khó khôi phục nếu thay đổi gây lỗi production.

Một helper thuần túy chỉ định dạng chuỗi ít quan trọng hơn luồng thanh toán hoặc chuyển trạng thái đơn hàng. Test trước những nơi có rủi ro thay đổi cao và có tác động lớn.

### 2.2. Bắt đầu ở public entry point

Ưu tiên gọi public method, application service hoặc API mà caller thực sự sử dụng. Test qua entry point cho biết hành vi tổng hợp của các lớp cộng tác với nhau.

Nếu test phải gọi private method, đọc field private hoặc sửa trạng thái nội bộ bằng reflection, có thể test đang nhắm sai ranh giới. Một private helper chỉ cần được kiểm tra gián tiếp qua hành vi công khai của thành phần sở hữu nó.

Trong trường hợp không có seam để kiểm soát dependency, có thể cần tạo một điểm quan sát hoặc injection nhỏ trước khi viết test. Nhưng thay đổi này phải được giữ tối thiểu và có kiểm soát; không nên bắt đầu bằng một đợt thiết kế lại lớn rồi mới gọi các test đó là baseline.

## 3. Ví dụ: ghi nhận hành vi tính phí giao hàng cũ

Giả sử hệ thống có service cũ tính phí vận chuyển. Tài liệu chỉ mô tả chung, còn implementation đang hoạt động như sau:

```java
public class LegacyShippingFeeService {
    public BigDecimal calculate(String zone, BigDecimal subtotal) {
        if (subtotal == null) {
            return new BigDecimal("45000");
        }

        if ("CITY".equals(zone)) {
            if (subtotal.compareTo(new BigDecimal("500000")) >= 0) {
                return BigDecimal.ZERO;
            }
            return new BigDecimal("25000");
        }

        if ("REMOTE".equals(zone)) {
            return new BigDecimal("65000");
        }

        return new BigDecimal("45000");
    }
}
```

Ta chưa biết liệu `subtotal == null` trả về 45.000 có phải quy tắc hợp lệ hay lỗi cũ. Trước khi sửa, hãy ghi nhận đúng kết quả hiện tại:

```java
class LegacyShippingFeeServiceCharacterizationTest {
    private final LegacyShippingFeeService service =
        new LegacyShippingFeeService();

    @Test
    void cityOrderBelowThresholdPaysStandardCityFee() {
        assertThat(service.calculate("CITY", new BigDecimal("499999")))
            .isEqualByComparingTo("25000");
    }

    @Test
    void cityOrderAtThresholdHasNoShippingFee() {
        assertThat(service.calculate("CITY", new BigDecimal("500000")))
            .isEqualByComparingTo("0");
    }

    @Test
    void remoteZoneUsesRemoteFee() {
        assertThat(service.calculate("REMOTE", new BigDecimal("100000")))
            .isEqualByComparingTo("65000");
    }

    @Test
    void unknownZoneUsesFallbackFee() {
        assertThat(service.calculate("UNKNOWN", new BigDecimal("100000")))
            .isEqualByComparingTo("45000");
    }

    @Test
    void nullSubtotalUsesCurrentFallbackBehavior() {
        assertThat(service.calculate("CITY", null))
            .isEqualByComparingTo("45000");
    }
}
```

Các test trên mô tả implementation hiện tại, kể cả trường hợp null có thể đáng ngờ. Không nên tự động xem kết quả đó là quy tắc nghiệp vụ đúng. Ghi chú trường hợp cần xác nhận với owner hoặc tài liệu có thẩm quyền.

### 3.1. Sau khi ghi baseline, mới quyết định hành vi cần giữ

Giả sử product owner xác nhận:

- `CITY` miễn phí từ 500.000 trở lên;
- `REMOTE` luôn thu 65.000;
- zone không được nhận diện phải bị từ chối;
- subtotal bắt buộc, không được null.

Khi đó, hai test `unknown zone` và `null subtotal` đang ghi nhận hành vi cũ nhưng không phải hành vi mong muốn. Có thể giữ chúng trong một bộ characterization test tạm thời để làm rõ khác biệt, sau đó cập nhật thành test đặc tả mới với kết quả validation error. Thay đổi đó là sửa lỗi có chủ đích, không phải refactor thuần túy.

Hãy ghi rõ trong pull request hoặc refactoring note trường hợp nào được giữ nguyên, trường hợp nào thay đổi theo quyết định nghiệp vụ và vì sao. Điều này ngăn nhóm vô tình hợp thức hóa bug chỉ vì test cũ đang pass.

## 4. Ghi nhận hành vi qua ví dụ đầu vào và đầu ra

Một characterization test hữu ích thường có tên mô tả trường hợp và assertion trên kết quả quan sát được.

### 4.1. Chọn tập đầu vào có ý nghĩa

Với hàm tính phí, tập đầu vào nên bao gồm:

- mỗi nhóm zone đang được hỗ trợ;
- ngay dưới, đúng tại và ngay trên ngưỡng;
- số tiền bằng 0 và giá trị biên hợp lệ;
- dữ liệu null hoặc thiếu;
- mã zone không biết;
- chữ hoa/chữ thường hoặc khoảng trắng nếu input hiện có thể chứa chúng.

Không cần liệt kê vô hạn mọi số tiền. Hãy chọn giá trị ở các điểm mà điều kiện rẽ nhánh thay đổi kết quả.

### 4.2. Dùng parameterized test cho các trường hợp tương tự

```java
@ParameterizedTest
@CsvSource({
    "CITY, 499999, 25000",
    "CITY, 500000, 0",
    "CITY, 500001, 0",
    "REMOTE, 100000, 65000",
    "SUBURB, 100000, 45000"
})
void recordsCurrentShippingFeeBehavior(
    String zone,
    String subtotal,
    String expectedFee
) {
    var actual = service.calculate(zone, new BigDecimal(subtotal));

    assertThat(actual).isEqualByComparingTo(expectedFee);
}
```

Parameterized test làm rõ bảng hành vi và giúp bổ sung trường hợp biên mà không lặp nhiều boilerplate. Nếu một trường hợp có ý nghĩa khác biệt hoặc cần setup riêng, một test độc lập với tên rõ có thể dễ đọc hơn.

### 4.3. Không chỉ kiểm tra giá trị trả về

Một use case có thể tạo tác dụng phụ mà caller hoặc hệ thống khác quan sát được. Hãy kiểm tra những gì thuộc hợp đồng:

- bản ghi được lưu với trạng thái nào;
- event nào được phát và payload có ý nghĩa gì;
- email hoặc notification được xếp hàng hay không;
- reservation được tạo hoặc giải phóng;
- file được ghi với key và metadata nào;
- lỗi nào được trả khi dependency từ chối.

Không nên kiểm tra mọi method nội bộ được gọi. Chỉ xác minh interaction nếu nó có ý nghĩa đối với hợp đồng, ví dụ không được phát `OrderConfirmed` khi reservation thất bại.

## 5. Ghi nhận output phức tạp bằng golden master

Với hệ thống có response lớn, báo cáo hoặc nội dung được sinh ra phức tạp, việc viết từng assertion có thể tốn nhiều thời gian. Có thể lưu output đại diện làm baseline, thường gọi là golden master hoặc approval/snapshot test.

Ví dụ, một báo cáo JSON có thể được ghi lại:

```java
@Test
void recordsCurrentMonthlyStatementShape() throws Exception {
    var statement = legacyStatementService.generate(fixedRequest());

    var normalized = normalizeVolatileFields(statement);
    assertThat(normalized).isEqualTo(readFixture("monthly-statement.json"));
}
```

Golden master hữu ích khi output có nhiều trường và quy tắc định dạng. Tuy nhiên, nó có thể đóng băng cả dữ liệu ngẫu nhiên hoặc lỗi không mong muốn nếu không xem xét fixture.

### 5.1. Chuẩn hóa dữ liệu không ổn định

Trước khi so sánh snapshot, có thể chuẩn hóa:

- timestamp được sinh tự động;
- UUID ngẫu nhiên;
- thứ tự phần tử nếu thứ tự không thuộc hợp đồng;
- đường dẫn tạm hoặc host cụ thể của môi trường;
- trường trace/correlation thay đổi mỗi lần chạy.

Chỉ chuẩn hóa trường mà caller không được phép dựa vào. Nếu thứ tự dòng hóa đơn hoặc timestamp là một phần của hợp đồng, không được loại bỏ chúng khỏi snapshot chỉ để test dễ pass.

### 5.2. Review fixture như review code

Khi golden master thay đổi, hãy xem diff và hỏi:

- Trường nào đổi và vì sao?
- Đây là khác biệt do refactor, dữ liệu fixture hay thay đổi yêu cầu?
- Consumer có quan sát được thay đổi này không?
- Có field nhạy cảm nào vô tình được ghi vào fixture không?
- Fixture có chứa quá nhiều dữ liệu khiến review khó hiểu không?

Không chấp nhận cập nhật toàn bộ snapshot một cách máy móc. Một diff lớn có thể che giấu thay đổi quan trọng.

## 6. Tạo seam để kiểm soát dependency ngoài

Code cũ thường gọi trực tiếp database, HTTP client, filesystem, static utility hoặc system clock. Điều này làm test khó tái lập vì kết quả phụ thuộc môi trường.

**Seam** là điểm mà tại đó có thể thay thế hành vi hoặc dependency mà không phải viết lại toàn bộ thành phần. Trong quá trình chuẩn bị refactor, seam giúp test chạy lặp lại với dữ liệu và dependency có kiểm soát.

Ví dụ, thay vì gọi thời gian hệ thống trực tiếp:

```java
public class ExpirationService {
    public boolean isExpired(Instant expiresAt) {
        return Instant.now().isAfter(expiresAt);
    }
}
```

có thể dùng `Clock` đã có sẵn trong Java:

```java
public class ExpirationService {
    private final Clock clock;

    public ExpirationService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return clock.instant().isAfter(expiresAt);
    }
}
```

Test cố định thời gian:

```java
@Test
void recordsExpirationAtTheBoundary() {
    var fixedTime = Instant.parse("2026-12-11T10:00:00Z");
    var service = new ExpirationService(
        Clock.fixed(fixedTime, ZoneOffset.UTC)
    );

    assertThat(service.isExpired(fixedTime.minusSeconds(1))).isTrue();
    assertThat(service.isExpired(fixedTime)).isFalse();
    assertThat(service.isExpired(fixedTime.plusSeconds(1))).isFalse();
}
```

Việc đưa `Clock` vào constructor là một thay đổi cấu trúc nhỏ để tạo seam. Cần xác định hành vi hiện tại ở thời điểm biên trước khi sửa điều kiện so sánh. Trong ví dụ, thời điểm bằng `expiresAt` chưa được coi là expired vì code dùng `isAfter`, không phải `!isBefore`.

### 6.1. Seam cho database và service ngoài

Nếu service gọi repository trực tiếp, có thể dùng database test hoặc fake repository phù hợp. Nếu gọi HTTP provider, có thể dùng stub server hoặc fake port. Chọn mức thay thế dựa trên điều cần ghi nhận:

- muốn ghi hành vi tổng thể của use case: dùng fake port hoặc sandbox;
- muốn xác minh mapping HTTP và error contract: dùng stub HTTP server;
- muốn xác minh query, transaction và constraint: dùng database integration test;
- muốn xác minh tương tác thật với provider: dùng sandbox hoặc môi trường tích hợp có dữ liệu kiểm soát.

Không thay tất cả dependency bằng mock nếu điều đó khiến test không còn phản ánh semantics quan trọng như transaction, serialization hoặc idempotency.

### 6.2. Tạo seam mà không refactor quá sớm

Nếu một dependency tĩnh làm test không thể kiểm soát, có thể bọc đúng dependency đó bằng một interface nhỏ hoặc constructor injection. Ghi lại đây là bước tạo seam, chạy test baseline và tránh đồng thời thay đổi thuật toán nghiệp vụ. Khi đã có test, tiếp tục tái cấu trúc từng phần.

Không nên tạo một framework plugin hoặc dependency injection container mới chỉ để test một method. Chọn seam nhỏ nhất có thể thay thế được hành vi gây khó kiểm soát.

## 7. Kiểm thử hệ thống cũ có dữ liệu và tác dụng phụ thật

Một số hành vi chỉ xuất hiện khi có dữ liệu thực tế, transaction hoặc dependency bên ngoài. Cần tạo môi trường test an toàn và tái lập.

### 7.1. Dùng fixture đại diện

Fixture nên bao gồm dữ liệu bình thường và các trường hợp có ý nghĩa:

- dữ liệu tối thiểu;
- dữ liệu đầy đủ với quan hệ;
- bản ghi thiếu hoặc null;
- trạng thái cũ hoặc bất thường;
- giá trị biên và dữ liệu lớn;
- encoding, timezone hoặc locale đặc biệt nếu có liên quan.

Không sao chép dữ liệu cá nhân hoặc dữ liệu production nhạy cảm vào test. Tạo dữ liệu tổng hợp hoặc đã được ẩn danh theo chính sách của tổ chức.

### 7.2. Database baseline

Nếu hành vi phụ thuộc SQL, transaction isolation, constraint hoặc trigger, một fake repository có thể không đủ. Dùng database test tương thích với hệ quản trị thực tế để ghi nhận:

- bản ghi được tạo/cập nhật/xóa;
- giá trị mặc định và nullability;
- quan hệ và cascade;
- thứ tự hoặc tính nhất quán mà caller quan sát được;
- rollback khi một bước thất bại.

Không nên chỉ dùng H2 để kết luận hành vi tương đương PostgreSQL, MySQL hoặc SQL Server nếu code phụ thuộc tính năng riêng của database. Chọn môi trường test có semantics gần production cho những phần quan trọng.

### 7.3. Kiểm soát tác dụng phụ bên ngoài

Email, SMS, payment, object storage và webhook nên được chuyển tới sandbox, fake hoặc endpoint test. Không để characterization test gửi email thật, thu tiền thật hoặc ghi đè file người dùng. Ghi nhận payload và tác dụng phụ ở ranh giới mà hệ thống thực sự cam kết.

### 7.4. Không dựa vào trạng thái còn sót từ test trước

Mỗi test phải thiết lập dữ liệu và dependency riêng, có cleanup rõ ràng hoặc chạy trong transaction được rollback nếu phù hợp. Test phụ thuộc thứ tự chạy có thể tạo baseline sai và gây lỗi ngẫu nhiên trên CI.

## 8. Phân biệt hành vi hiện tại với hành vi được chấp nhận

Đây là bước quan trọng nhất khi dùng characterization testing. Hệ thống cũ có thể đang làm điều sai nhưng người dùng chưa báo lỗi vì ít gặp hoặc có workaround.

Hãy phân loại kết quả ghi nhận:

| Phân loại | Ý nghĩa | Cách xử lý |
|---|---|---|
| Hành vi được xác nhận | Owner/contract xác nhận cần giữ | Chuyển thành regression/spec test ổn định |
| Hành vi chưa rõ | Chưa biết có phải cam kết hay không | Giữ baseline tạm thời, tìm owner hoặc dữ liệu bổ sung |
| Bug đã biết | Hành vi hiện tại sai và có quyết định sửa | Ghi rõ thay đổi, thêm test cho hành vi mong muốn |
| Hành vi không thể tái lập | Kết quả phụ thuộc môi trường hoặc race | Tạo seam, bổ sung telemetry và test có kiểm soát |
| Hành vi không còn được sử dụng | Không có consumer hợp lệ hoặc đã deprecate | Xác nhận consumer trước khi bỏ |

Không nên xóa một characterization test chỉ vì nó “trông kỳ lạ”. Trước hết phải hiểu tại sao nó tồn tại và ai có thể bị ảnh hưởng. Ngược lại, cũng không nên giữ mãi một test ghi nhận bug đã được xác nhận cần sửa mà không chuyển nó thành test đặc tả mới.

### 8.1. Ghi lại ngoại lệ và quyết định

Với hành vi chưa rõ, ghi một chú thích ngắn trong test hoặc issue/refactoring note:

- đầu vào gây ra khác biệt;
- kết quả hiện tại;
- consumer hoặc owner cần xác nhận;
- quyết định tạm thời;
- điều kiện để xóa hoặc thay test baseline.

Không cần nhúng toàn bộ thảo luận nghiệp vụ vào tên test. Nhưng phải đủ thông tin để reviewer hiểu vì sao một kết quả bất thường đang được bảo vệ.

## 9. Quy trình refactor an toàn với characterization tests

Sau khi có baseline, tiến hành refactor theo từng bước nhỏ.

```mermaid
flowchart TD
    A["Chọn luồng có rủi ro"] --> B["Gọi public entry point và quan sát"]
    B --> C["Viết characterization tests"]
    C --> D["Chạy test và lưu baseline"]
    D --> E["Phân loại hành vi: giữ, chưa rõ, bug"]
    E --> F["Thay đổi cấu trúc nhỏ"]
    F --> G{"Test có còn pass?"}
    G -->|"Có"| H["Review diff và tiếp tục bước nhỏ"]
    H --> F
    G -->|"Không"| I["Phân tích khác biệt"]
    I --> J{"Thay đổi có chủ đích?"}
    J -->|"Không"| K["Sửa refactor để giữ hành vi"]
    J -->|"Có"| L["Cập nhật đặc tả và test được duyệt"]
    K --> F
    L --> F
```

### 9.1. Một vòng lặp nhỏ

1. Chọn một hành vi hoặc một nhóm lớp có ranh giới rõ.
2. Chạy test hiện tại và ghi nhận kết quả.
3. Thay đổi một phần cấu trúc, ví dụ đưa SDK call vào adapter hoặc tách mapper.
4. Chạy lại characterization tests.
5. Nếu khác biệt, xác định nguyên nhân trước khi sửa test.
6. Khi hành vi vẫn được giữ, commit thay đổi nhỏ và tiếp tục.

Không nên kết hợp đổi tên hàng loạt, thay framework, thay schema và thay thuật toán trong một lần nếu mục tiêu là refactor giữ hành vi. Nhiều thay đổi đồng thời khiến khó xác định nguồn khác biệt.

### 9.2. Khi test thất bại

Một test fail không tự chứng minh refactor sai. Hãy so sánh:

- input và fixture có giống baseline không;
- environment, timezone, locale và clock có ổn định không;
- dependency ngoài có trả cùng dữ liệu không;
- khác biệt nằm ở kết quả công khai hay chỉ ở thứ tự nội bộ không được cam kết;
- thay đổi có nằm trong phạm vi được phê duyệt không.

Nếu khác biệt không được chủ đích, sửa implementation để giữ hành vi. Nếu khác biệt được chủ đích, cập nhật test đặc tả và ghi rõ lý do; không chỉ thay expected value để CI xanh.

## 10. Characterization testing trong refactor giảm coupling

Trong thiết kế liên kết lỏng, các thay đổi thường gặp bao gồm đưa dependency vào constructor, tạo port, tách adapter, chuyển DTO, ẩn entity và chia module. Những thay đổi đó có thể giữ nguyên hành vi caller trong khi thay đổi đường đi nội bộ.

### 10.1. Tách SDK ra khỏi application service

Trước refactor, use case gọi SDK trực tiếp. Characterization tests ghi lại:

- dữ liệu request được gửi;
- đơn vị tiền và currency;
- mapping trạng thái;
- lỗi provider và kết quả caller nhận;
- idempotency key;
- trạng thái đơn hàng sau từng kết quả.

Sau khi tạo `PaymentGateway` port và `PaymentSdkAdapter`, chạy cùng test use case với fake port và adapter contract test. Nếu caller vẫn nhận đúng trạng thái và tác dụng phụ, việc tách dependency đã được kiểm chứng ở các ranh giới tương ứng.

### 10.2. Ẩn JPA entity khỏi API

Trước refactor, controller trả entity. Test baseline ghi lại JSON response mà client hiện đang sử dụng, gồm tên field, null, định dạng ngày và status. Sau đó tạo response DTO và mapper, chạy lại contract tests. Nếu một field bị bỏ, đổi tên hoặc thay định dạng, cần xác định đó là lỗi serialization cũ hay thay đổi API cần version/deprecation.

Không nên snapshot mọi field nội bộ chỉ vì entity hiện serialize tất cả. Chọn những trường thuộc hợp đồng client và đánh giá riêng các field vô tình bị lộ.

### 10.3. Tách logic từ một class lớn

Nếu `OrderManager` vừa kiểm tra tồn kho, tính giá, lưu đơn và gửi email, characterization tests nên bao phủ public use cases và tác dụng phụ của chúng. Sau khi tách thành các service nhỏ, test ở mức use case xác nhận caller vẫn quan sát được hành vi cần giữ; unit tests riêng kiểm tra quy tắc của domain service mới.

Không cần giữ nguyên cấu trúc gọi nội bộ cũ. Mục tiêu là bảo vệ behavior và hợp đồng, đồng thời cho phép trách nhiệm được tổ chức lại.

## 11. Những lỗi thường gặp khi viết characterization tests

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Viết test sau khi đã refactor lớn | Không còn baseline đáng tin cậy | Ghi nhận hành vi trước khi thay cấu trúc |
| Chỉ test happy path | Bỏ sót nhánh và giá trị biên | Chọn case theo điều kiện rẽ nhánh và rủi ro |
| Xem mọi hành vi hiện tại là đúng | Đóng băng bug và quy tắc lỗi thời | Phân loại hành vi và xác nhận với owner |
| Test private method | Gắn test với cấu trúc nội bộ | Gọi public entry point hoặc tạo seam có chủ đích |
| Mock mọi dependency | Không kiểm tra semantics thật của database/provider | Kết hợp fake, contract và integration test |
| Snapshot toàn bộ output không review | Đóng băng dữ liệu ngẫu nhiên hoặc nhạy cảm | Normalize có chọn lọc và review fixture |
| Test phụ thuộc clock/network/database thật | Kết quả không ổn định | Dùng fixed clock, fixture và môi trường test |
| Cập nhật expected value để test pass | Che giấu thay đổi hành vi | Phân tích diff và ghi quyết định trước khi cập nhật |
| Một test kiểm tra quá nhiều hành vi | Khó xác định nguyên nhân khi fail | Chia theo hành vi/cam kết có ý nghĩa |
| Test lặp lại cùng một assertion ở nhiều tầng | Chậm và khó bảo trì | Chọn tầng phù hợp cho từng hợp đồng |

## 12. Checklist trước khi bắt đầu thay cấu trúc

Trước một refactor có phạm vi đáng kể, hãy xác nhận:

- [ ] Đã xác định public entry point và consumer chính.
- [ ] Đã chọn hành vi có rủi ro cao cần ghi nhận.
- [ ] Có test cho happy path, lỗi và các giá trị biên quan trọng.
- [ ] Các dependency ngoài được kiểm soát hoặc có môi trường test tái lập.
- [ ] Clock, timezone, locale, random và dữ liệu được cố định khi cần.
- [ ] Các tác dụng phụ có ý nghĩa đã được ghi nhận.
- [ ] Golden master/fixture đã được review và không chứa dữ liệu nhạy cảm.
- [ ] Hành vi bất thường đã được phân loại: cần giữ, chưa rõ hoặc bug.
- [ ] Baseline test chạy ổn định trước khi sửa cấu trúc.
- [ ] Nhóm có cách phân tích khác biệt và quyết định khi test fail.

Không phải mọi refactor nhỏ đều cần một bộ characterization test lớn. Với thay đổi cục bộ, rủi ro thấp và hành vi đã được test đầy đủ, có thể dùng test hiện có. Checklist này giúp chọn mức bảo vệ phù hợp với phạm vi và rủi ro.

## 13. Quy trình chuyển baseline thành bộ test có thể duy trì lâu dài

Sau khi refactor ổn định, hãy rà soát characterization tests:

1. **Giữ các cam kết đã được xác nhận.** Đổi tên test để diễn đạt quy tắc nghiệp vụ hoặc hành vi caller dựa vào.
2. **Chuyển bug thành test đặc tả.** Khi sửa bug, viết test mô tả hành vi mong muốn và giữ lịch sử quyết định.
3. **Loại bỏ baseline tạm thời đã hết giá trị.** Chỉ xóa khi đã xác nhận không còn consumer cần hành vi cũ.
4. **Giảm trùng lặp.** Nếu nhiều test kiểm tra cùng một hợp đồng ở cùng tầng, giữ các case có giá trị riêng.
5. **Giữ test ở đúng ranh giới.** Unit test domain, use case test qua port, adapter contract test và API integration test có trách nhiệm riêng.
6. **Duy trì dữ liệu kiểm thử.** Fixture cần có owner, cách tạo và quy tắc cập nhật rõ.
7. **Theo dõi flakiness.** Test không ổn định cần được sửa nguyên nhân, không tắt hoặc retry vô hạn để che giấu.

Khi hoàn tất, characterization tests không còn chỉ là ảnh chụp tạm thời của code cũ. Những test phản ánh cam kết thực sự trở thành regression suite bảo vệ hợp đồng sau refactor.

## 14. Kết luận

Trước khi đổi cấu trúc một hệ thống hiện hữu, hãy ghi nhận hành vi quan sát được qua public entry point. Characterization tests giúp tạo baseline cho kết quả, lỗi và tác dụng phụ; từ đó nhóm có thể tách trách nhiệm, đưa dependency qua port, ẩn kiểu nội bộ và thay adapter từng bước mà vẫn phát hiện khác biệt.

Hành vi hiện tại không mặc nhiên là hành vi đúng. Hãy phân loại điều cần giữ, điều chưa rõ và bug đã được quyết định sửa. Dùng fixture và dependency có kiểm soát, kiểm tra các nhánh quan trọng, review snapshot và phân tích mọi test failure trước khi cập nhật baseline. Một baseline được hiểu rõ giúp refactor an toàn hơn, còn test đặc tả sau cùng bảo vệ những hợp đồng mà caller thực sự cần.
