# Thống nhất quy ước vừa đủ về tên, dữ liệu và tổ chức kiểm thử

Khi nhiều người cùng viết kiểm thử, sự khác biệt nhỏ trong cách đặt tên, chuẩn bị dữ liệu và sắp xếp file có thể khiến bộ test khó đọc và khó bảo trì. Một người gọi test theo tên phương thức, người khác mô tả trạng thái đầu vào; người này dùng fixture chung cho cả lớp, người kia tạo dữ liệu riêng trong từng ca. Nếu không có quy ước tối thiểu, reviewer phải liên tục học lại cách đọc của từng tác giả. Ngược lại, quy định quá nhiều chi tiết sẽ làm nhóm mất thời gian tranh luận về hình thức và khiến kiểm thử khó thích ứng khi thiết kế thay đổi.

Mục tiêu của cộng tác nhóm là thống nhất một số mặc định dễ hiểu: tên test nói lên hành vi, dữ liệu có ý nghĩa nghiệp vụ, cấu trúc file giúp tìm đúng test và fixture được chia sẻ khi thực sự có lợi. Quy ước nên hỗ trợ đọc, viết và sửa test trong chu trình Red–Green–Refactor. Chúng không thay thế phán đoán của người viết và không nên biến mọi kiểm thử thành một khuôn mẫu cứng nhắc.

Bài học thuộc chương **Cộng tác nhóm** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Các ví dụ dùng Java và JUnit 5; nhóm có thể điều chỉnh cú pháp theo ngôn ngữ và framework của dự án, nhưng vẫn giữ nguyên mục tiêu: diễn đạt hành vi rõ, dữ liệu dễ hiểu và tổ chức nhất quán.

## Vì sao cần quy ước chung?

Một bộ kiểm thử thường được đọc nhiều lần hơn số lần tác giả ban đầu viết nó. Người khác cần hiểu test đang bảo vệ quy tắc nào, dữ liệu đại diện cho tình huống gì và nên đặt kiểm thử mới ở đâu. Quy ước tối thiểu giúp:

- **Đọc nhanh hơn:** tên và cấu trúc quen thuộc giảm thời gian tìm hiểu từng file.
- **Review tập trung vào hành vi:** người review có thể nhận ra đầu vào, hành động và kết quả mong đợi.
- **Giảm trùng lặp:** nhóm biết khi nào dùng fixture chung và khi nào giữ dữ liệu cục bộ.
- **Hạn chế lỗi do trạng thái dùng chung:** mọi người hiểu cách tạo dữ liệu mới và dọn tài nguyên.
- **Hỗ trợ TDD:** test mới được đặt đúng chỗ, có tên diễn đạt yêu cầu và có thể chạy độc lập.
- **Dễ chuyển giao:** thành viên mới có thể đọc một vài test mẫu rồi áp dụng cùng cách làm.

Quy ước tốt giải quyết một vấn đề lặp lại mà nhóm đã gặp hoặc có khả năng gặp. Nếu một quy định không giúp test rõ hơn, ổn định hơn hoặc dễ tìm hơn, hãy cân nhắc bỏ nó.

## Chọn một kiểu đặt tên test làm mặc định

Tên test nên mô tả hành vi có thể quan sát và điều kiện quan trọng. Người đọc cần hiểu test đang xác nhận điều gì mà không phải mở phần thân để đoán.

Một mẫu tên dễ áp dụng trong Java là:

`<hành_vi_mong_đợi>When<điều_kiện>`

Ví dụ:

- `appliesFreeShippingWhenEligibleSubtotalMeetsThreshold`
- `rejectsOrderWhenCustomerIdIsMissing`
- `returnsEmptyWhenOrderDoesNotExist`
- `doesNotRetryWhenMaximumAttemptsHaveBeenReached`

Có thể dùng mẫu khác nếu nhóm đã quen, chẳng hạn `should...when...` hoặc `given...when...then...`. Điều quan trọng là nhóm chọn một kiểu mặc định, dùng nhất quán trong cùng codebase và tránh đặt tên chung chung như `test1`, `testSuccess`, `testError` hoặc `worksCorrectly`.

Tên test nên:

- Dùng động từ thể hiện kết quả: `returns`, `rejects`, `creates`, `updates`, `doesNotSend`, `retries`.
- Nêu điều kiện làm thay đổi hành vi nếu điều kiện đó quan trọng.
- Tránh nhắc tên phương thức nội bộ hoặc thuật toán không thuộc hợp đồng.
- Không nhồi nhiều hành vi độc lập vào một tên.
- Giữ đủ ngắn để đọc được trong báo cáo CI, nhưng không hy sinh ý nghĩa.

Ví dụ, `returnsStandardFeeWhenSubtotalIsBelowFreeShippingThreshold` mô tả quy tắc nghiệp vụ. Tên `callsCalculateFeeMethod` mô tả chi tiết triển khai và có thể trở nên sai khi refactor dù hành vi không đổi.

### Tên lớp test và tên file

Với unit test, một quy ước phổ biến là đặt lớp test theo lớp hoặc thành phần đang kiểm tra và thêm hậu tố `Test`:

| Mã sản phẩm | Lớp kiểm thử |
|---|---|
| `ShippingFeePolicy` | `ShippingFeePolicyTest` |
| `OrderConfirmationHandler` | `OrderConfirmationHandlerTest` |
| `RetryPolicy` | `RetryPolicyTest` |
| `JdbcOrderRepository` | `JdbcOrderRepositoryTest` hoặc tên integration theo quy ước dự án |

Nếu build của dự án phân biệt integration test bằng hậu tố `IT`, hãy dùng đúng hậu tố đã cấu hình, ví dụ `JdbcOrderRepositoryIT`. Không nên tự ý đổi hậu tố nếu task Gradle/Maven hoặc pipeline đang dựa vào quy ước hiện tại.

Một lớp test thường tập trung vào một đơn vị hoặc một ranh giới có liên quan. Không cần tạo một lớp riêng cho từng phương thức nhỏ; cũng không nên gom mọi test của một module vào một lớp khổng lồ. Hãy chọn phạm vi giúp người đọc tìm được các hành vi liên quan mà không phải lướt qua nhiều phần không liên quan.

## Thống nhất cách trình bày một ca kiểm thử

Hai cách diễn đạt thường gặp là Arrange–Act–Assert (AAA) và Given–When–Then (GWT). Chúng có mục tiêu gần nhau:

| AAA | GWT | Ý nghĩa |
|---|---|---|
| Arrange | Given | Chuẩn bị dữ liệu và điều kiện ban đầu |
| Act | When | Thực hiện hành động cần kiểm tra |
| Assert | Then | Xác nhận kết quả quan sát được |

Nhóm có thể chọn một kiểu làm mặc định. Với unit test hướng lập trình, AAA thường ngắn gọn. Với kiểm thử mô tả tình huống nghiệp vụ, GWT có thể dễ đọc hơn. Không cần lặp cả hai bộ nhãn trong cùng một test.

Ví dụ AAA:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeWhenEligibleSubtotalIsBelowThreshold() {
        // Arrange
        long eligibleSubtotalVnd = 499_999L;

        // Act
        long actualFeeVnd = policy.feeFor(eligibleSubtotalVnd);

        // Assert
        assertEquals(30_000L, actualFeeVnd);
    }
}
```

Các comment `Arrange`, `Act`, `Assert` hữu ích khi test dài hoặc nhiều bước. Với test rất ngắn, có thể bỏ comment để tránh nhiễu. Cấu trúc vẫn nên thể hiện được chuẩn bị, hành động và xác nhận.

Ví dụ GWT có thể dùng `@DisplayName` hoặc tên phương thức để diễn đạt tình huống. Nếu dùng `@Nested`, nhóm theo điều kiện hoặc trạng thái có ý nghĩa:

```java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Nested
    class WhenSubtotalIsBelowThreshold {
        @Test
        void returnsStandardShippingFee() {
            long fee = policy.feeFor(499_999L);

            assertEquals(30_000L, fee);
        }
    }

    @Nested
    class WhenSubtotalMeetsThreshold {
        @Test
        void returnsFreeShipping() {
            long fee = policy.feeFor(500_000L);

            assertEquals(0L, fee);
        }
    }
}
```

`@Nested` giúp nhóm các tình huống có chung ngữ cảnh. Không nên lồng quá nhiều cấp hoặc tạo một nhóm chỉ chứa một test không có giá trị tổ chức. Một cấu trúc phẳng với tên test rõ ràng thường đã đủ.

## Dùng assertion để nói rõ điều cần bảo vệ

Quy ước đặt tên chỉ có ích khi assertion cũng thể hiện được kỳ vọng. Nhóm nên thống nhất một số nguyên tắc:

- So sánh kết quả cụ thể khi hợp đồng quy định giá trị cụ thể.
- Kiểm tra trạng thái công khai sau hành động khi trạng thái là điều người gọi quan tâm.
- Kiểm tra loại ngoại lệ hoặc mã lỗi khi từ chối đầu vào là một phần hợp đồng.
- Xác minh tương tác chỉ khi tương tác đó có ý nghĩa bên ngoài, chẳng hạn không thu tiền hai lần.
- Dùng `assertAll` khi nhiều thuộc tính cùng mô tả một kết quả; tách test khi chúng là hành vi độc lập.
- Tránh assertion luôn đúng, chỉ kiểm tra `not null` khi chưa đủ để chứng minh hành vi, hoặc so sánh hai giá trị được tính bằng cùng logic.

Ví dụ, test tên `appliesFreeShippingWhenSubtotalMeetsThreshold` cần kiểm tra phí bằng 0, không chỉ xác nhận kết quả khác null. Tên, dữ liệu và assertion phải kể cùng một câu chuyện.

## Quy ước chọn và đặt tên dữ liệu kiểm thử

Dữ liệu cần giúp người đọc hiểu tình huống. Ưu tiên giá trị có ý nghĩa nghiệp vụ, tên biến thể hiện vai trò và đơn vị đo rõ ràng khi cần.

Không nên:

```java
long a = 499_999L;
long b = 30_000L;
assertEquals(b, policy.feeFor(a));
```

Nên:

```java
long eligibleSubtotalBelowThresholdVnd = 499_999L;
long expectedStandardShippingFeeVnd = 30_000L;

assertEquals(
    expectedStandardShippingFeeVnd,
    policy.feeFor(eligibleSubtotalBelowThresholdVnd)
);
```

Tên dữ liệu nên cho biết:

- Vai trò: `expectedFee`, `actualFee`, `eligibleSubtotal`, `customerId`.
- Đơn vị: `amountVnd`, `timeoutMillis`, `durationSeconds` khi kiểu dữ liệu không thể hiện rõ.
- Tình huống: `subtotalAtThreshold`, `expiredCoupon`, `verifiedCustomer`.
- Tính hợp lệ: `validOrder`, `orderWithBlankId` khi test chủ ý dùng dữ liệu lỗi.

Tránh đặt tên dài lặp lại toàn bộ tên test hoặc nhắc những thông tin đã rõ từ kiểu dữ liệu. Mục tiêu là làm rõ vai trò, không phải biến mỗi biến thành một câu văn.

### Chọn giá trị có thể giải thích

Nếu đang kiểm tra ngưỡng 500.000 đồng, dùng 499.999, 500.000 và 500.001 có lý do rõ ràng. Nếu chỉ dùng 123.456 và 789.012 mà không giải thích quan hệ với quy tắc, reviewer khó biết test đang bảo vệ ranh giới nào.

Với dữ liệu phức tạp, giữ quan hệ giữa các trường nhất quán. Ví dụ, tổng đơn hàng phải khớp số lượng nhân đơn giá; thời điểm hết hạn phải có quan hệ rõ với thời điểm hiện tại; trạng thái `PAID` cần phù hợp với dữ liệu thanh toán. Nếu test cố ý tạo dữ liệu không hợp lệ, tên test và tên biến nên thể hiện rõ đó là trường hợp lỗi.

### Không dùng dữ liệu cá nhân hoặc bí mật thật

Dữ liệu kiểm thử nên là dữ liệu tổng hợp. Không đưa email, số điện thoại, địa chỉ, mã định danh, token, mật khẩu hoặc dữ liệu khách hàng thật vào fixture và repository. Dùng miền email dành cho kiểm thử, mã giả và giá trị được tạo riêng. Nếu dự án có bộ dữ liệu được xử lý từ hệ thống khác, hãy tuân thủ quy trình phê duyệt và ẩn danh đã được tổ chức quy định.

## Thống nhất cách tạo fixture và dữ liệu dùng chung

Fixture là dữ liệu và trạng thái chuẩn bị cho test. Nhóm nên thống nhất một nguyên tắc đơn giản: **bắt đầu bằng dữ liệu cục bộ; chỉ trích xuất fixture khi sự lặp lại thực sự làm test khó bảo trì**.

### Dữ liệu cục bộ trước

Với một test nhỏ, khai báo dữ liệu ngay trong phương thức giúp người đọc nhìn thấy toàn bộ tình huống:

```java
@Test
void rejectsOrderWhenCustomerIdIsMissing() {
    OrderRequest request = new OrderRequest("order-42", " ");

    assertThrows(
        IllegalArgumentException.class,
        () -> orderService.create(request)
    );
}
```

Không cần tạo factory dùng chung chỉ để thay một chuỗi rỗng. Khi dữ liệu được đặt gần hành động và assertion, test thường dễ hiểu hơn.

### Factory và builder khi đối tượng phức tạp

Khi nhiều test cần cùng cấu trúc đối tượng, có thể dùng factory hoặc builder có tên theo miền:

```java
Order order = anOrder()
    .withId("order-42")
    .forCustomer("customer-17")
    .withLine("COFFEE-250G", 2, 180_000L)
    .build();
```

Đây là API minh họa; dự án có thể dùng builder tự viết, fixture factory hoặc thư viện hiện có. Tên factory nên mô tả tình huống, ví dụ `aPaidOrder()`, `anExpiredCoupon()` hoặc `aVerifiedCustomer()`. Tránh factory chung tên `createTestData()` trả về một đối tượng có hàng chục trường khó hiểu.

Builder có giá trị khi nó giảm chi tiết không liên quan và làm nổi bật thuộc tính đang thay đổi. Nếu builder tự điền nhiều giá trị mặc định quan trọng, test có thể che giấu điều kiện. Hãy làm rõ những thuộc tính ảnh hưởng đến hành vi đang kiểm tra ngay tại nơi sử dụng.

### Phân biệt fixture chung với Object Mother

Một factory có thể cung cấp đối tượng chuẩn theo một vai trò nghiệp vụ, thường được gọi là Object Mother. Ví dụ `aVerifiedCustomer()` tạo khách hàng đã xác minh với các thuộc tính hợp lệ. Nó hữu ích khi nhiều test cần cùng một trạng thái mặc định.

Tuy nhiên, nếu mỗi test phải sửa nhiều trường sau khi nhận đối tượng từ Object Mother, dữ liệu có thể trở nên khó theo dõi. Khi đó, builder hoặc factory tham số hóa thường rõ hơn. Hãy chọn cách tạo dữ liệu mà người đọc có thể nhận ra ngay thuộc tính nào quan trọng.

### Tránh lớp TestData khổng lồ

Một lớp tiện ích chứa mọi dữ liệu của toàn dự án thường phát triển thành nơi tập trung các hằng số, factory và helper không liên quan. Khi thay đổi một mặc định, nhiều test không liên quan có thể bị ảnh hưởng.

Ưu tiên:

- Fixture đặt gần package hoặc feature sử dụng.
- Factory nhỏ theo khái niệm miền.
- Hằng số có tên trong lớp test khi chỉ một lớp cần dùng.
- Dữ liệu bất biến nếu nhiều test cùng đọc.
- Fixture riêng khi mỗi test cần trạng thái mutable.

Chỉ tạo tiện ích dùng chung khi ít nhất vài nơi có cùng nhu cầu và việc chia sẻ giúp giảm trùng lặp mà vẫn giữ ý nghĩa rõ ràng.

## Quy ước cho dữ liệu tham số hóa

Khi nhiều ví dụ cùng bảo vệ một quy tắc, JUnit 5 cung cấp `@ParameterizedTest` cùng `@CsvSource`, `@MethodSource` và các nguồn dữ liệu khác. Nhóm nên dùng tham số hóa khi nó làm rõ bảng ví dụ, không phải chỉ để giảm số dòng.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyBoundaryTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest(name = "eligible subtotal {0} VND gives fee {1} VND")
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void appliesFreeShippingThreshold(long eligibleSubtotalVnd,
                                      long expectedFeeVnd) {
        assertEquals(expectedFeeVnd, policy.feeFor(eligibleSubtotalVnd));
    }
}
```

Tên tham số phải thể hiện vai trò và đơn vị. Nếu một dòng CSV có nhiều cột khó hiểu hoặc cần nhiều đối tượng, dùng `@MethodSource` trả về `Arguments` có thể rõ hơn. Với các trường hợp có hành động hoặc kết quả khác hẳn nhau, test riêng thường dễ đọc hơn một bảng tham số quá rộng.

Không gom các tình huống chỉ giống nhau về kiểu dữ liệu nhưng khác mục tiêu nghiệp vụ. Một test tham số hóa tốt vẫn có một ý định chung.

## Tổ chức thư mục và package kiểm thử

Với dự án Java tiêu chuẩn, đặt unit test trong `src/test/java` và giữ cấu trúc package tương ứng với `src/main/java`. Ví dụ:

```text
src/
  main/java/com/example/orders/
    OrderService.java
    ShippingFeePolicy.java
  test/java/com/example/orders/
    OrderServiceTest.java
    ShippingFeePolicyTest.java
```

Khi dự án có nhiều loại test, dùng source set, package hoặc hậu tố tên lớp theo cấu hình build hiện có:

```text
src/test/java/                 # unit test nhanh
src/integrationTest/java/      # integration test nếu build đã khai báo source set
```

Không tự tạo cấu trúc mới chỉ vì một nhóm thích cách đặt tên khác. Trước tiên hãy theo convention mà build tool, IDE và CI đã sử dụng. Một test đặt đúng folder nhưng không được task nào chạy còn tệ hơn một tên chưa hoàn hảo.

### Tổ chức theo thành phần hay theo feature?

Với dự án nhỏ, mirror package sản phẩm thường đủ. Với feature lớn có nhiều handler, policy và adapter, nhóm có thể gom test theo feature để đọc một luồng nghiệp vụ từ đầu đến cuối. Hãy chọn cấu trúc giúp tìm test nhanh và tránh đặt cùng một hành vi ở nhiều nơi không rõ chủ sở hữu.

Không nên lồng thư mục quá sâu theo từng lớp hoặc từng phương thức. Cũng không nên gom tất cả test của nhiều feature vào một package `tests` chung nếu điều đó làm mất mối liên hệ với mã sản phẩm.

### Tách test đơn vị và kiểm thử tích hợp

Unit test nên nhanh, cô lập và thường không cần khởi động dịch vụ ngoài. Integration test kiểm tra ranh giới thật như database, message broker hoặc HTTP client. Nhóm nên thống nhất cách đánh dấu để developer có thể chạy nhanh unit suite và CI vẫn chạy integration suite ở giai đoạn phù hợp.

Nếu dùng hậu tố `IT`, tag JUnit hoặc source set riêng, ghi rõ cách chạy trong tài liệu dự án. Tên file và cấu hình build phải nhất quán; đừng để một số integration test bị chạy nhầm trong task unit test hoặc không được chạy ở CI.

## Quy ước đặt tên test double

Tên test double nên thể hiện vai trò của nó trong kiểm thử:

| Vai trò | Mẫu tên dễ hiểu | Ý nghĩa |
|---|---|---|
| Stub | `StubExchangeRateProvider` | Trả dữ liệu định trước |
| Fake | `InMemoryOrderRepository` | Triển khai đơn giản có thể hoạt động |
| Spy/recording | `RecordingEmailGateway` | Ghi nhận tương tác để kiểm tra |
| Mock | Tên theo dependency hoặc vai trò | Xác minh tương tác được kỳ vọng |
| Dummy | `UnusedAuditContext` | Giá trị giữ chỗ không được sử dụng |

Không phải thư viện nào cũng dùng các thuật ngữ này giống nhau. Tên nên mô tả cách đối tượng được dùng trong test và tuân theo API của framework. Tránh tên mơ hồ như `Mock1`, `FakeObject` hoặc `TestService` khi có thể đặt tên theo trách nhiệm.

Chỉ thay phụ thuộc ở ranh giới cần kiểm soát. Đối tượng miền thuần và phép tính đơn giản thường nên dùng trực tiếp thay vì mock. Khi test cần xác minh kết quả công khai, đừng mock mọi lời gọi nội bộ chỉ để làm test dễ viết.

## Giữ test độc lập, xác định và có thể chạy song song

Quy ước nhóm cần bảo vệ tính độc lập của test. Một test không nên dựa vào test khác đã chạy trước hoặc để lại trạng thái cho test sau.

Các mặc định hữu ích:

- Tạo đối tượng mutable mới cho mỗi test.
- Dùng dữ liệu cố định, không dựa vào số ngẫu nhiên hoặc thời gian thật nếu chưa kiểm soát nguồn.
- Dùng `Clock.fixed` khi kiểm tra quy tắc thời gian.
- Dùng database/schema hoặc mã định danh riêng cho integration test.
- Dọn executor, scheduler, file tạm và container đúng vòng đời.
- Không chia sẻ biến static mutable giữa các test.
- Không giả định thứ tự thực thi hoặc thứ tự hoàn tất của tác vụ bất đồng bộ.
- Không dùng `Thread.sleep()` để chờ trạng thái; dùng latch, future có timeout hoặc scheduler điều khiển được.

Một test chạy riêng và xanh nhưng thất bại khi chạy toàn suite thường báo hiệu trạng thái dùng chung, thứ tự hoặc tài nguyên không được dọn đúng. Khi gặp vấn đề, hãy sửa nguyên nhân thay vì thêm thời gian chờ tùy ý.

## Dùng JUnit 5 nhất quán nhưng không lạm dụng annotation

JUnit 5 cung cấp nhiều khả năng như `@Test`, `@Nested`, `@ParameterizedTest`, `@MethodSource`, `@BeforeEach` và `@AfterEach`. Nhóm nên thống nhất một số quy tắc:

- Dùng `@BeforeEach` cho phần chuẩn bị thực sự chung của các test trong lớp.
- Dữ liệu riêng của một tình huống nên nằm gần test đó.
- Dùng `@AfterEach` hoặc `AutoCloseable` để dọn tài nguyên được tạo trong test.
- Dùng `@Nested` khi nhóm theo trạng thái giúp đọc tốt hơn.
- Dùng parameterized test khi các ví dụ cùng một quy tắc.
- Dùng `@DisplayName` khi tên hiển thị giúp báo cáo dễ đọc hơn, nhưng vẫn giữ tên phương thức có ý nghĩa.
- Tránh nhiều tầng setup ẩn khiến người đọc phải mở nhiều helper mới hiểu đầu vào.

Không cần dùng annotation chỉ vì framework có hỗ trợ. Một test đơn giản với dữ liệu cục bộ thường rõ hơn một fixture phức tạp có nhiều lifecycle hook.

## Cân bằng tính nhất quán và quyền quyết định của người viết

Quy ước là mặc định chung để giảm chi phí phối hợp, không phải luật cấm mọi ngoại lệ. Một trường hợp có dữ liệu đặc biệt, một integration test cần fixture riêng hoặc một test property-based có cấu trúc khác vẫn có thể hợp lý.

Khi muốn đi khác mặc định, người viết nên làm rõ lý do trong code hoặc phần mô tả review nếu lý do không hiển nhiên. Reviewer nên đánh giá dựa trên độ rõ, độ ổn định và khả năng bảo trì, không chỉ dựa trên việc test có giống mẫu nhất hay không.

Nếu nhóm bất đồng về một quy ước:

1. Xác định vấn đề thực tế mà quy ước hiện tại gây ra.
2. So sánh hai hoặc ba ví dụ trong codebase thay vì tranh luận trừu tượng.
3. Chọn phương án giúp người đọc hiểu hành vi và giảm chi phí bảo trì.
4. Ghi lại quyết định ngắn gọn ở nơi nhóm thường tra cứu.
5. Thử áp dụng trong một phạm vi nhỏ rồi điều chỉnh nếu phát sinh vấn đề.

Không cần một quy trình phê duyệt nặng cho mọi cách đặt tên. Với quyết định nhỏ, thống nhất trong review và cập nhật một ví dụ mẫu thường đã đủ.

## Đưa quy ước vào code review

Reviewer có thể dùng một số câu hỏi nhất quán:

- Tên test có nói rõ hành vi và điều kiện không?
- Dữ liệu có ý nghĩa và các trường liên quan có nhất quán không?
- Đầu vào, hành động và assertion có dễ nhận ra không?
- Test có xác nhận kết quả thuộc hợp đồng thay vì chi tiết nội bộ không?
- Fixture có đang che giấu giá trị quan trọng hoặc tạo trạng thái dùng chung không?
- Test có chạy độc lập và ổn định không?
- Test được đặt đúng package/source set và có được CI chạy không?
- Test double có tên phản ánh vai trò và chỉ thay phụ thuộc cần thiết không?
- Có thể đơn giản hóa setup hoặc tách hành vi độc lập không?

Review nên ưu tiên vấn đề làm sai kết quả, gây flaky hoặc làm người đọc hiểu nhầm. Không nên chặn một thay đổi có hành vi đúng chỉ vì người viết dùng một biến thể tên test hợp lý khác với ví dụ trong tài liệu, trừ khi nhóm đã thống nhất rõ một convention bắt buộc vì lý do kỹ thuật.

## Quy trình xây dựng và duy trì quy ước nhóm

Một cách làm nhẹ nhàng:

1. **Quan sát code hiện tại:** tìm những điểm gây khó đọc, khó tìm hoặc hay tạo test flaky.
2. **Chọn mặc định nhỏ:** thống nhất tên lớp/test, cấu trúc AAA hoặc GWT, cách đặt tên dữ liệu và vị trí fixture.
3. **Viết ví dụ mẫu:** một lớp unit test, một parameterized test và một fixture phức tạp vừa đủ.
4. **Áp dụng trong TDD:** dùng quy ước khi thêm test Red mới, triển khai Green và refactor.
5. **Đưa vào review:** nhắc quy ước khi nó giúp giải quyết vấn đề thực tế.
6. **Điều chỉnh theo phản hồi:** nếu quy ước tạo nhiều boilerplate hoặc che giấu dữ liệu, sửa nó.
7. **Giữ tài liệu ngắn:** ghi nguyên tắc, ví dụ và ngoại lệ phổ biến ở nơi thành viên dễ tìm.

Không cần đổi toàn bộ test cũ ngay lập tức. Khi chạm vào một lớp để thêm hành vi, có thể cải thiện tên hoặc fixture trong phạm vi hợp lý mà không biến thay đổi tính năng thành một đợt định dạng toàn repository.

## Những sai lầm thường gặp

- **Quy ước quá chi tiết:** buộc mọi test phải có cùng số dòng, comment hoặc cấu trúc dù mục tiêu khác nhau. Giữ mặc định ngắn và cho phép ngoại lệ có lý do.
- **Tên test chỉ nhắc phương thức:** `testCalculate()` không cho biết kết quả cần bảo vệ. Đặt tên theo hành vi và điều kiện.
- **Tên test quá dài và lặp dữ liệu:** tên trở thành câu văn khó đọc. Chỉ giữ thông tin phân biệt tình huống.
- **Dữ liệu viết tắt hoặc vô nghĩa:** `a`, `b`, `x1` che giấu ngữ cảnh. Dùng tên vai trò và đơn vị khi cần.
- **Fixture chung quá sớm:** một factory được tạo cho một test đơn giản làm tăng tầng trừu tượng. Bắt đầu bằng dữ liệu cục bộ.
- **Fixture chung quá lớn:** thay một mặc định ảnh hưởng nhiều test không liên quan. Chia nhỏ theo khái niệm và feature.
- **Builder có quá nhiều mặc định ẩn:** người đọc không biết dữ liệu thực tế của test. Làm rõ thuộc tính quan trọng ngay tại nơi sử dụng.
- **Setup quá nhiều tầng:** phải lần theo nhiều helper mới hiểu test. Giữ dữ liệu và hành động gần nhau.
- **Tổ chức thư mục không khớp build:** test không được chạy hoặc chạy sai task. Theo source set và convention hiện có.
- **Chia sẻ trạng thái mutable:** test phụ thuộc thứ tự và không chạy song song an toàn. Tạo dữ liệu riêng hoặc fixture bất biến.
- **Mock mọi đối tượng:** test kiểm tra cách triển khai thay vì hành vi. Dùng đối tượng miền thật và chỉ thay phụ thuộc ở ranh giới cần kiểm soát.
- **Review hình thức thay vì rủi ro:** tập trung vào dấu gạch dưới hoặc vị trí comment mà bỏ qua assertion sai. Ưu tiên tính đúng và khả năng hiểu.

## Checklist quy ước nhóm

- [ ] Nhóm có một mặc định dễ hiểu cho tên lớp test và tên phương thức test.
- [ ] Tên test mô tả hành vi và điều kiện quan trọng.
- [ ] Nhóm chọn AAA hoặc GWT làm cách trình bày mặc định, không bắt buộc lặp cả hai.
- [ ] Assertion kiểm tra kết quả hoặc tương tác thuộc hợp đồng.
- [ ] Dữ liệu có ý nghĩa nghiệp vụ, tên rõ và đơn vị phù hợp.
- [ ] Dữ liệu nhạy cảm được thay bằng dữ liệu tổng hợp.
- [ ] Dữ liệu cục bộ được ưu tiên; fixture chỉ chia sẻ khi có lợi rõ ràng.
- [ ] Factory/builder có tên theo miền và không che giấu thuộc tính quan trọng.
- [ ] Cấu trúc package/source set phù hợp với build và CI hiện tại.
- [ ] Test độc lập, xác định và dọn tài nguyên đúng vòng đời.
- [ ] Test double có tên thể hiện vai trò và không thay thế không cần thiết.
- [ ] Quy ước cho phép ngoại lệ hợp lý và được điều chỉnh khi không còn hữu ích.

## Kết luận

Quy ước nhóm tốt giúp mọi người đọc và bổ sung kiểm thử theo một cách quen thuộc mà không làm tăng thủ tục. Hãy thống nhất tên test diễn đạt hành vi, dữ liệu có ý nghĩa, cấu trúc package phù hợp với build và cách dùng fixture vừa đủ. Bắt đầu bằng dữ liệu cục bộ, trích xuất factory khi có lặp lại thực sự, giữ test độc lập và dùng assertion bảo vệ hợp đồng. Trong Red–Green–Refactor, các mặc định này giúp test mới dễ review, lỗi dễ chẩn đoán và refactor an toàn hơn. Khi quy ước không còn giúp nhóm làm việc tốt hơn, hãy điều chỉnh nó bằng ví dụ cụ thể thay vì duy trì chỉ vì thói quen.
