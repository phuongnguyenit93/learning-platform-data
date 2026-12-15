# Rà soát ca trùng, ca không còn giá trị và nguyên nhân kiểm thử dễ vỡ

Trong chương **Đánh giá bộ kiểm thử** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, một test suite tốt cần cung cấp tín hiệu đáng tin cậy về hành vi của phần mềm. Khi bộ kiểm thử lớn dần, có thể xuất hiện các ca cùng xác nhận một hợp đồng, ca chỉ kiểm tra chi tiết triển khai, ca không còn phù hợp với sản phẩm hoặc ca thỉnh thoảng thất bại dù mã không thay đổi.

Rà soát test suite không đơn giản là xóa các test có vẻ giống nhau. Một số ca có dữ liệu tương tự nhưng bảo vệ các trường hợp biên khác nhau; một số ca ở nhiều tầng kiểm thử xác nhận những rủi ro khác nhau. Ngược lại, nhiều test xanh không nhất thiết có nghĩa là hệ thống được bảo vệ tốt nếu chúng cùng bỏ sót một lỗi.

Mục tiêu của việc đánh giá là giữ những kiểm thử có bằng chứng hữu ích, loại bỏ phần trùng lặp đã được xác nhận, thay thế ca lỗi thời bằng kiểm thử phù hợp và sửa các nguồn khiến kết quả không ổn định. Việc này giúp vòng Red–Green–Refactor phản hồi nhanh hơn mà vẫn bảo vệ hành vi quan trọng.

## Đánh giá test suite theo giá trị của bằng chứng

Một test có giá trị khi nó trả lời được câu hỏi cụ thể về hành vi của phần mềm. Trước khi quyết định giữ, gộp hay xóa, hãy xem xét:

- **Hợp đồng được bảo vệ:** test xác nhận quy tắc nghiệp vụ, API, trạng thái hay tương tác nào?
- **Khả năng phát hiện lỗi:** test có thất bại khi hành vi đó bị thay đổi sai không?
- **Tính độc lập:** test có thể chạy riêng và không phụ thuộc thứ tự hoặc dữ liệu của ca khác không?
- **Khả năng chẩn đoán:** khi thất bại, tên test và assertion có giúp hiểu điều gì sai không?
- **Chi phí:** thời gian chạy, setup, cleanup và bảo trì có tương xứng với giá trị không?
- **Tính hiện hành:** hành vi còn được sản phẩm hỗ trợ và có caller hoặc người dùng phụ thuộc không?

Có thể xem một test là một bằng chứng cho một hợp đồng cụ thể. Nếu hai test xác nhận cùng một hợp đồng bằng cùng một đường chạy và cùng loại assertion, một trong hai có thể dư thừa. Nếu chúng xác nhận các ranh giới khác nhau, việc cùng có dữ liệu hoặc tên gần giống chưa đủ để kết luận trùng lặp.

## Phân biệt test trùng với test bổ sung cho nhau

Các trường hợp sau dễ bị nhầm:

| Dạng | Dấu hiệu | Cách đánh giá |
|---|---|---|
| Trùng hoàn toàn | Cùng đầu vào, hành động, kết quả và cùng đường chạy | Có thể gộp hoặc loại một ca sau khi xác nhận |
| Cùng hợp đồng, khác dữ liệu tương đương | Nhiều test lặp lại cùng quy tắc mà không kiểm tra thêm phân vùng mới | Cân nhắc parameterized test |
| Cùng dòng mã, khác hành vi | Cùng method nhưng kiểm tra ngưỡng, lỗi hoặc trạng thái khác nhau | Giữ các ca đại diện cho từng hành vi |
| Cùng quy tắc ở nhiều tầng | Unit test kiểm tra logic; integration test kiểm tra adapter hoặc database thật | Thường không trùng vì bằng chứng khác nhau |
| Test kiểm tra chi tiết nội bộ | Xác minh lời gọi private helper hoặc thứ tự nội bộ không thuộc hợp đồng | Cân nhắc thay bằng assertion trên kết quả có ý nghĩa |
| Test không còn hợp đồng | Tính năng đã bị loại bỏ, API không còn hỗ trợ và không có caller cần tương thích | Có thể loại bỏ sau khi xác minh phạm vi |

Ví dụ, ba test tính chiết khấu 10% với các subtotal khác nhau có thể được viết thành một parameterized test. Các đầu vào vẫn được kiểm tra riêng, nhưng phần setup và assertion chung được diễn đạt một lần:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "100000, 10000",
        "150000, 15000",
        "200000, 20000"
    })
    void appliesTenPercentDiscount(
        long subtotal,
        long expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
~~~

Các ví dụ trên xác nhận cùng một quy tắc tính toán. Tuy nhiên, test dưới ngưỡng, test đúng ngưỡng, test giá trị âm và test làm tròn có thể bảo vệ các hành vi khác nhau. Không nên xóa chúng chỉ vì cùng gọi phương thức discountFor.

## Cách nhận diện ứng viên trùng lặp

Có thể tìm ứng viên bằng nhiều dấu hiệu kết hợp:

- Tên test gần như giống nhau hoặc mô tả cùng một hành vi.
- Setup, dữ liệu đầu vào và expected giống nhau.
- Các assertion lặp lại cùng một kết quả trên cùng một đường chạy.
- Test nằm ở nhiều lớp nhưng không xác nhận thêm ranh giới tích hợp nào.
- Một test mới được thêm mà không có lý do rõ so với test đã tồn tại.
- Thời gian chạy tăng nhưng không có thêm hợp đồng hoặc nhánh quan trọng được bảo vệ.

Coverage report có thể giúp tìm những test cùng chạy qua một vùng mã, nhưng không chứng minh chúng trùng nhau. Hai test cùng đi qua một dòng có thể kiểm tra các kết quả khác nhau. Ngược lại, hai test có coverage khác nhau vẫn có thể cùng bỏ sót một quy tắc nghiệp vụ.

Khi đánh giá, hãy lập bảng nhỏ ghi test, hợp đồng, tầng kiểm thử, dữ liệu phân biệt và lý do giữ. Nếu không thể mô tả giá trị riêng của một test, đó là ứng viên cần xem xét thêm, chưa phải bằng chứng đủ để xóa ngay.

## Khi nào nên gộp, giữ hoặc xóa?

**Gộp** khi nhiều test diễn đạt cùng một quy tắc với cấu trúc giống nhau. Parameterized test phù hợp với một nhóm đầu vào cùng hợp đồng. Giữ tên tham số và dữ liệu rõ để khi một trường hợp thất bại, báo cáo cho biết đầu vào nào gây lỗi.

**Giữ riêng** khi mỗi test có mục đích chẩn đoán khác nhau, xác nhận nhánh nghiệp vụ khác nhau hoặc thiết lập một trạng thái khác. Một test từ chối thanh toán và một test giải phóng tồn kho sau khi từ chối có thể cùng liên quan đến lỗi thanh toán nhưng kiểm tra các hợp đồng khác nhau.

**Xóa** khi đã xác nhận test không còn bảo vệ hành vi được hỗ trợ, trùng hoàn toàn với test khác hoặc chỉ khóa một chi tiết triển khai không còn ý nghĩa. Trước khi xóa, cần xác minh:

1. Tính năng hoặc hợp đồng có thực sự bị loại bỏ không?
2. Có caller, khách hàng hoặc hệ thống tích hợp còn dựa vào hành vi đó không?
3. Một test khác có bảo vệ cùng hợp đồng ở đúng tầng không?
4. Test có bao phủ trường hợp tương thích, bảo mật hoặc hồi quy đặc biệt không?
5. Xóa test có làm giảm khả năng phát hiện lỗi mà chưa có kiểm thử thay thế không?

Không nên xóa một test chỉ vì nó thất bại. Test thất bại có thể đang phát hiện lỗi sản phẩm, dữ liệu không ổn định hoặc lỗi trong chính test. Hãy phân loại nguyên nhân trước khi quyết định.

## Nhận diện ca kiểm thử không còn giá trị

Một số test vẫn xanh nhưng đóng góp rất ít:

- Chỉ xác nhận getter trả lại đúng giá trị vừa gán cho một đối tượng đơn giản.
- Chỉ xác nhận mock được gọi đúng như chính test đã cấu hình, trong khi không kiểm tra hành vi của hệ thống.
- Kiểm tra một lớp hoặc API đã bị loại bỏ mà không có yêu cầu tương thích.
- Chỉ kiểm tra một chi tiết private hoặc thứ tự gọi nội bộ không thuộc hợp đồng.
- Có assertion quá yếu, ví dụ chỉ kiểm tra kết quả không null trong khi cần xác nhận trạng thái hoặc dữ liệu cụ thể.
- Bị vô hiệu hóa hoặc bỏ qua lâu dài mà không có người chịu trách nhiệm.
- Không thể thất bại trước một lỗi thực tế có thể xảy ra.
- Dùng fixture quá lớn và nhiều setup nhưng chỉ kiểm tra một kết quả nhỏ.

Một test chỉ kiểm tra đối tượng không null có thể không phát hiện lỗi giá trị:

~~~java
@Test
void calculatesOrderTotal() {
    long total = pricing.total(order);

    assertNotNull(total);
}
~~~

Nếu hợp đồng yêu cầu tổng tiền là 180.000 đồng, assertion cụ thể sẽ có giá trị hơn:

~~~java
@Test
void calculatesOrderTotalAfterDiscount() {
    long total = pricing.total(order);

    assertEquals(180_000, total);
}
~~~

Không phải mọi assertion đều phải kiểm tra toàn bộ cấu trúc. Chọn assertion vừa đủ để phân biệt kết quả đúng và sai theo hợp đồng. Tránh cả hai thái cực: assertion quá yếu không phát hiện lỗi và assertion quá chi tiết khóa chặt cách triển khai.

## Coverage không thay thế việc đánh giá hành vi

Line coverage và branch coverage cho biết phần mã nào đã được thực thi. Chúng không tự chứng minh test đã xác nhận kết quả đúng. Một test có thể chạy qua toàn bộ nhánh nhưng không có assertion hữu ích.

Mutation testing có thể bổ sung góc nhìn: công cụ tạo thay đổi nhỏ có chủ đích trong mã, chẳng hạn đổi toán tử so sánh hoặc bỏ một điều kiện. Nếu test vẫn xanh, có thể bộ test chưa phân biệt được hành vi gốc với hành vi bị thay đổi.

Mutation score cũng không phải mục tiêu duy nhất. Một mutation có thể không ảnh hưởng đến hợp đồng hoặc khó kích hoạt trong môi trường. Dùng kết quả để tìm vùng cần cải thiện, rồi xác định assertion hoặc ví dụ nghiệp vụ còn thiếu. Không tăng số lượng test chỉ để cải thiện một chỉ số mà không tăng bằng chứng.

## Test dễ vỡ là gì?

Test dễ vỡ (fragile test) thường thất bại khi có thay đổi không làm thay đổi hành vi mà nó cần bảo vệ. Một test chập chờn (flaky test) có thể xanh hoặc đỏ giữa các lần chạy với cùng mã và cùng đầu vào danh nghĩa.

Hai khái niệm có liên quan nhưng không đồng nhất:

- Test dễ vỡ thường bị ràng buộc quá chặt với cấu trúc, môi trường hoặc dữ liệu.
- Test chập chờn thường có kết quả không xác định do thời gian, đồng thời, mạng, trạng thái dùng chung hoặc nguồn ngẫu nhiên.

Một test có thể vừa dễ vỡ vừa chập chờn. Cần tìm nguồn phụ thuộc gây ra lỗi thay vì thêm retry vô điều kiện.

## Nguyên nhân phổ biến khiến test dễ vỡ

| Nguyên nhân | Biểu hiện | Hướng xử lý |
|---|---|---|
| Phụ thuộc thứ tự | Test chỉ xanh khi chạy sau một test khác | Tạo trạng thái mới và cleanup riêng cho từng ca |
| Trạng thái dùng chung | Static field, singleton hoặc cache giữ dữ liệu từ lần chạy trước | Reset hoặc cô lập instance, key và namespace |
| Thời gian thực | Kết quả phụ thuộc ngày, giờ hoặc thời điểm hết hạn | Tiêm Clock và dùng thời gian cố định |
| Ngẫu nhiên | ID, dữ liệu hoặc thứ tự thay đổi mỗi lần | Tiêm nguồn random có seed hoặc ID generator |
| Bất đồng bộ | Assertion chạy trước khi worker hoàn tất | Chờ tín hiệu hoặc điều kiện với timeout |
| Mạng và dịch vụ ngoài | Timeout, rate limit hoặc dịch vụ không sẵn sàng | Fake, stub, sandbox hoặc contract test ở ranh giới |
| Dữ liệu dùng chung | ID cố định hoặc database không được dọn | ID duy nhất, transaction hoặc schema riêng |
| Múi giờ và locale | Máy chạy test có cấu hình khác | Thiết lập zone và locale rõ ràng |
| Assertion vào nội bộ | Refactor không đổi hành vi nhưng test thất bại | Kiểm tra kết quả và hợp đồng công khai |
| Tài nguyên không giải phóng | File, socket, executor hoặc container tồn tại qua test | Dùng try-with-resources, teardown và timeout |

## Tránh phụ thuộc thời gian thực

Một test gọi trực tiếp thời gian hệ thống có thể thay đổi kết quả khi chạy ở thời điểm khác:

~~~java
@Test
void trialIsActive() {
    TrialPolicy policy = new TrialPolicy();

    assertTrue(policy.isActive());
}
~~~

Nếu trial có thời hạn, kết quả của test phụ thuộc vào ngày chạy. Tiêm Clock để cố định thời điểm:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class TrialPolicyTest {
    @Test
    void trialIsActiveBeforeExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-03-01T00:00:00Z"),
            ZoneOffset.UTC
        );
        TrialPolicy policy = new TrialPolicy(clock);
        Instant expiresAt = Instant.parse("2026-04-01T00:00:00Z");

        assertTrue(policy.isActive(expiresAt));
    }
}
~~~

Có thể viết thêm ca đúng hạn và sau hạn để kiểm tra ranh giới. Không dùng Thread.sleep để chờ thời hạn đi qua. Nếu bài toán là đo thời lượng thực thi, hãy dùng ticker đơn điệu có thể điều khiển; nếu là lịch nghiệp vụ, hãy dùng Clock và zone đã xác định.

## Kiểm soát ngẫu nhiên và định danh

Dữ liệu ngẫu nhiên hữu ích trong sản phẩm nhưng có thể khiến lỗi khó tái hiện. Nếu test sinh ID ngẫu nhiên, hãy ghi ID đó vào thông báo lỗi hoặc tiêm một ID generator để kiểm soát đầu vào.

~~~java
import java.util.function.Supplier;

final class OrderCreator {
    private final Supplier<String> idGenerator;

    OrderCreator(Supplier<String> idGenerator) {
        this.idGenerator = idGenerator;
    }

    Order create() {
        return new Order(idGenerator.get());
    }
}
~~~

Trong test, truyền ID xác định:

~~~java
@Test
void createsOrderWithGeneratedId() {
    OrderCreator creator = new OrderCreator(() -> "ORDER-TEST-1");

    Order order = creator.create();

    assertEquals("ORDER-TEST-1", order.id());
}
~~~

Nếu đang kiểm tra thuật toán ngẫu nhiên, dùng seed cố định để có thể tái hiện chuỗi kết quả. Không nên dùng cùng một seed để giả định mọi thư viện hoặc mọi phiên bản luôn sinh cùng chuỗi nếu hợp đồng của thư viện không bảo đảm điều đó.

## Kiểm thử bất đồng bộ mà không đoán thời gian

Một nguyên nhân thường gặp của flaky test là gọi Thread.sleep rồi giả định tác vụ đã hoàn tất. Sleep chỉ trì hoãn thread test; nó không xác nhận worker đã xử lý xong.

Có thể chờ một điều kiện hoàn tất bằng CountDownLatch và giới hạn thời gian:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class NotificationWorkerTest {
    @Test
    void completesNotification() throws InterruptedException {
        CountDownLatch completed = new CountDownLatch(1);
        RecordingSender sender = new RecordingSender();

        NotificationWorker worker = new NotificationWorker(sender);
        worker.sendAsync("USER-10", completed::countDown);

        assertTrue(
            completed.await(2, TimeUnit.SECONDS),
            "notification did not complete before timeout"
        );
        assertEquals("USER-10", sender.lastRecipient());
    }
}
~~~

Ví dụ minh họa một worker cung cấp callback hoàn tất. Trong ứng dụng dùng CompletableFuture, có thể chờ future với timeout hữu hạn và kiểm tra kết quả. Trong ứng dụng dùng scheduler hoặc reactive stream, ưu tiên test scheduler hoặc virtual time của framework để điều khiển thời gian logic.

Timeout không làm tác vụ chạy đúng hạn; nó chỉ ngăn test treo vô hạn và cung cấp giới hạn cho môi trường CI. Nếu timeout xảy ra, cần điều tra worker, deadlock, cấu hình hoặc tải môi trường thay vì chỉ tăng timeout liên tục.

## Tránh test phụ thuộc mạng và dịch vụ bên ngoài

Một unit test không nên gọi trực tiếp payment gateway, email server hoặc API bên thứ ba. Phản hồi mạng thay đổi theo thời điểm, giới hạn tần suất và cấu hình tài khoản.

Đặt dependency ở adapter boundary:

- Dùng fake hoặc stub cho logic nghiệp vụ và xử lý phản hồi.
- Dùng sandbox cho một số kiểm thử tích hợp cần giao thức thật.
- Dùng contract test để xác nhận request/response theo hợp đồng đã thống nhất.
- Chỉ dùng E2E với dịch vụ thật khi đó là mục tiêu cần kiểm chứng và môi trường cho phép.

Nếu test gọi dịch vụ ngoài, ghi lại request ID, endpoint, thời gian chờ và phản hồi để chẩn đoán. Không dùng retry để che lỗi kết nối hoặc rate limit. Một lần retry có thể giúp phân biệt lỗi tạm thời, nhưng test vẫn cần báo cáo rằng lần đầu đã thất bại.

## Giảm phụ thuộc vào chi tiết triển khai

Một test kiểm tra mọi lời gọi nội bộ thường thất bại khi cấu trúc được refactor, dù kết quả nghiệp vụ không đổi.

Ví dụ, nếu mục tiêu là xác nhận đơn hàng được lưu với trạng thái PAID, hãy ưu tiên đọc trạng thái qua repository hoặc API kiểm thử. Chỉ xác minh rằng một method nội bộ được gọi khi chính tương tác đó là hợp đồng quan trọng, chẳng hạn phát lệnh thu tiền tới payment gateway.

Các dấu hiệu test quá gắn với implementation:

- Kiểm tra số lần gọi helper private hoặc method trung gian.
- Xác minh thứ tự của các lời gọi không có ý nghĩa đối với caller.
- Mock mọi collaborator, kể cả calculator và value object đơn giản.
- Assertion trên tên lớp, cấu trúc object hoặc chuỗi nội bộ không thuộc API.
- Một refactor tách method khiến nhiều test hỏng dù output không đổi.

Hãy giữ assertion ở mức quan sát có ý nghĩa: giá trị trả về, trạng thái được lưu, sự kiện được phát hoặc tương tác với hệ thống ngoài theo hợp đồng.

## Dữ liệu test và trạng thái dùng chung

Một test suite dễ vỡ nếu các ca dùng chung dữ liệu mutable. Ví dụ, một test cập nhật trạng thái đơn hàng và test khác giả định đơn hàng vẫn ở trạng thái PENDING. Khi chạy song song hoặc đổi thứ tự, kết quả có thể thay đổi.

Các nguyên tắc cô lập:

- Tạo đối tượng và fixture mới cho từng ca nếu chi phí hợp lý.
- Dùng ID duy nhất hoặc namespace riêng cho bản ghi database.
- Chỉ xóa dữ liệu do test hiện tại tạo ra.
- Tránh static mutable collection và singleton lưu trạng thái test.
- Thiết lập và phục hồi system properties, environment giả lập hoặc cấu hình toàn cục.
- Dùng thư mục tạm riêng cho file.
- Đóng connection, server giả lập, executor và container sau khi sử dụng.

Nếu dùng dữ liệu seed chung, hãy giữ dữ liệu đó bất biến. Khi một test cần thay đổi, tạo bản sao hoặc namespace riêng thay vì sửa fixture mà test khác cũng dùng.

## Quy trình điều tra một test chập chờn

Khi một test lúc xanh lúc đỏ, không nên sửa expected ngay. Hãy điều tra theo trình tự:

1. **Thu thập bằng chứng:** lưu log, stack trace, thời điểm chạy, ID dữ liệu, seed, request ID và môi trường.
2. **Chạy lặp lại:** xác định tần suất lỗi và xem lỗi có xuất hiện khi chạy riêng hay chỉ trong toàn suite.
3. **Thử đổi thứ tự và chạy song song:** tìm trạng thái dùng chung, phụ thuộc thứ tự hoặc xung đột tài nguyên.
4. **Cô lập phụ thuộc ngoài:** thay dịch vụ không trọng tâm bằng fake/stub để xem lỗi có biến mất không.
5. **Kiểm tra thời gian và đồng bộ:** tìm sleep, timeout, race condition, clock hệ thống và callback chưa hoàn tất.
6. **Kiểm tra fixture và cleanup:** bảo đảm test bắt đầu từ trạng thái đã biết và không để lại dữ liệu.
7. **Sửa nguồn gốc:** loại bỏ nondeterminism hoặc làm rõ hợp đồng, rồi chạy lại cả test riêng và nhóm liên quan.
8. **Theo dõi sau sửa:** xác nhận test ổn định trong CI và không chỉ xanh trên máy phát triển.

Nếu cần tạm thời quarantine một test để giữ pipeline chạy, phải ghi rõ owner, lý do, ticket và ngày xem xét lại. Quarantine không phải sửa lỗi; test bị tắt không còn cung cấp bảo vệ. Tránh để danh sách test bị bỏ qua trở thành nơi chứa lỗi không có người xử lý.

## Một quy trình rà soát test suite có thể lặp lại

Có thể đánh giá từng nhóm test theo các bước:

1. **Lập danh sách:** nhóm theo tính năng, tầng kiểm thử, thời gian chạy và trạng thái pass/fail/skip.
2. **Mô tả hợp đồng:** ghi rõ mỗi test đang bảo vệ hành vi nào và vì sao hành vi đó còn quan trọng.
3. **Tìm trùng lặp:** so sánh đầu vào, hành động, expected, assertion và phạm vi phụ thuộc.
4. **Đánh giá độ mạnh:** kiểm tra assertion có phân biệt kết quả đúng/sai hay chỉ xác nhận mock hoặc giá trị không null.
5. **Xác minh tính hiện hành:** đối chiếu với tính năng, API và caller còn được hỗ trợ.
6. **Phân loại quyết định:** giữ, gộp, viết lại, chuyển tầng hoặc xóa sau khi có bằng chứng.
7. **Điều tra test dễ vỡ:** chạy riêng, chạy lặp, chạy song song và kiểm tra các nguồn không xác định.
8. **Thay đổi từng nhóm nhỏ:** tránh xóa hoặc viết lại hàng loạt khiến khó biết điều gì làm giảm bảo vệ.
9. **Chạy lại suite phù hợp:** xác nhận kết quả và thời gian phản hồi sau thay đổi.
10. **Ghi nhận quyết định:** nêu lý do giữ/xóa, hợp đồng được thay thế và rủi ro còn lại.

Rà soát nên diễn ra định kỳ hoặc khi test suite tăng chi phí rõ rệt. Không cần chờ đến khi build chậm nghiêm trọng mới xử lý.

## Những lỗi thường gặp khi dọn test suite

- **Xóa test vì tên giống nhau:** bỏ sót các trường hợp biên khác nhau.
- **Dựa duy nhất vào line coverage:** nhầm việc thực thi mã với việc xác nhận hành vi.
- **Gộp mọi test vào một parameterized test:** làm mất tên mô tả hoặc khiến dữ liệu khó hiểu.
- **Giữ test chỉ vì nó đang xanh:** bỏ qua test lỗi thời hoặc assertion yếu.
- **Xóa test đang thất bại:** có thể che giấu lỗi sản phẩm.
- **Retry vô điều kiện:** che giấu flaky test và làm mất tín hiệu CI.
- **Tăng timeout mà không điều tra:** che lấp race condition hoặc deadlock.
- **Dùng sleep cố định:** làm test chậm nhưng không bảo đảm đồng bộ.
- **Mock quá mức:** kiểm tra cấu hình mock thay vì hành vi thực.
- **Dùng fixture mutable chung:** tạo phụ thuộc thứ tự và lỗi khi chạy song song.
- **Quarantine không có thời hạn:** làm mất dần phạm vi bảo vệ của suite.

## Danh sách rà soát trước khi hoàn tất

- Mỗi test có mục tiêu và hợp đồng có thể diễn đạt rõ ràng.
- Các test giống nhau đã được so sánh theo hành vi, không chỉ theo tên hoặc coverage.
- Các trường hợp biên và nhánh lỗi quan trọng vẫn được bảo vệ.
- Test ở nhiều tầng có giá trị khác nhau được giữ đúng mục đích.
- Test không còn hợp đồng được xác minh trước khi xóa.
- Assertion kiểm tra kết quả nghiệp vụ hoặc tương tác thuộc hợp đồng.
- Thời gian, locale, zone và random có thể kiểm soát.
- Test bất đồng bộ chờ điều kiện với timeout thay vì sleep đoán.
- Dữ liệu và tài nguyên được cô lập, cleanup đúng quyền sở hữu.
- Dịch vụ ngoài được kiểm soát ở adapter boundary hoặc sandbox.
- Test có thể chạy riêng, lặp lại, đổi thứ tự và chạy song song theo yêu cầu.
- Test bị quarantine có owner và thời hạn xử lý.
- Sau khi gộp hoặc xóa, suite vẫn phát hiện được các lỗi đại diện.
- Thời gian chạy và khả năng chẩn đoán được cải thiện hoặc ít nhất không suy giảm vô lý.

Một test suite có chất lượng không được đo bằng số lượng test hay phần trăm coverage riêng lẻ. Nó cần giữ những ví dụ phân biệt được hành vi đúng và sai, chạy lặp lại với kết quả ổn định và chỉ tốn chi phí tương xứng với bằng chứng thu được. Khi rà soát dựa trên hợp đồng, xác minh trước khi xóa, cô lập nguồn không xác định và xử lý flaky test từ nguyên nhân gốc, nhóm có thể duy trì phản hồi nhanh và tin cậy trong suốt quá trình Red–Green–Refactor.
