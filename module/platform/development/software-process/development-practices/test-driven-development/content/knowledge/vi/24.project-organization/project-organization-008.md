# Quản lý thay đổi yêu cầu cùng thay đổi mã và ví dụ kiểm thử

Trong chương **Tổ chức dự án** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, yêu cầu phần mềm có thể thay đổi khi người dùng phản hồi, quy định cập nhật, dữ liệu thực tế khác dự đoán hoặc nhóm phát hiện rủi ro mới. Khi yêu cầu thay đổi, mã nguồn và ví dụ kiểm thử liên quan cũng cần được xem xét đồng bộ. Nếu chỉ sửa implementation, tài liệu và test có thể tiếp tục mô tả hành vi cũ. Nếu chỉ sửa expected để làm suite xanh, nhóm có thể vô tình hợp thức hóa một hành vi chưa được xác nhận.

TDD giúp biến thay đổi đã được làm rõ thành một chuỗi bước có thể kiểm tra: cập nhật ví dụ chấp nhận, chạy test để thấy Red, thay đổi mã vừa đủ để đạt Green, rồi refactor và chạy lại các kiểm thử liên quan. Để làm được điều đó trong một dự án có nhiều người và nhiều thành phần, nhóm cần quản lý nguồn yêu cầu, phạm vi ảnh hưởng, mối liên hệ giữa yêu cầu với test và cách phát hành thay đổi.

Bài này trình bày cách điều phối bốn phần cùng nhau: **yêu cầu**, **ví dụ chấp nhận**, **mã nguồn** và **bộ kiểm thử**. Mục tiêu là mỗi thay đổi có lý do, có phạm vi rõ, có bằng chứng kiểm tra và có thể truy lại quyết định đã dẫn đến hành vi hiện tại.

## Vì sao thay đổi yêu cầu cần đi cùng mã và test?

Một yêu cầu thường được diễn đạt bằng ngôn ngữ tự nhiên, còn test và mã phải diễn đạt nó thành điều kiện cụ thể. Trong quá trình phát triển, các phần này có thể lệch nhau:

- Tài liệu yêu cầu nói một ngưỡng mới nhưng test vẫn dùng ngưỡng cũ.
- Test đã đổi expected nhưng implementation chưa thay đổi.
- Mã đã hỗ trợ quy tắc mới nhưng API contract hoặc tài liệu người dùng chưa cập nhật.
- Một test cũ bị xóa mà không có test mới bảo vệ hành vi thay thế.
- Một thay đổi ở module dùng chung làm ảnh hưởng caller hoặc hệ thống tích hợp khác.
- Quy tắc có hiệu lực từ một ngày nhất định nhưng dữ liệu và phiên bản đang chạy chưa được phân biệt.

Một thay đổi hoàn chỉnh cần trả lời được:

1. Điều gì thay đổi và vì sao?
2. Hành vi nào được giữ nguyên, hành vi nào được thay thế?
3. Những thành phần, test và tài liệu nào bị ảnh hưởng?
4. Ví dụ nào chứng minh hành vi mới?
5. Làm thế nào để phát hành, theo dõi và khôi phục nếu có vấn đề?

Nếu không trả lời được các câu hỏi này, nhóm chưa có đủ thông tin để chuyển yêu cầu thành một thay đổi an toàn.

## Phân loại thay đổi trước khi sửa

Không phải mọi yêu cầu mới đều có cùng tác động. Hãy phân loại thay đổi để biết cần cập nhật những gì:

| Loại thay đổi | Ý nghĩa | Ví dụ | Việc cần xem xét |
|---|---|---|---|
| Làm rõ | Diễn đạt rõ hơn điều đã được thống nhất | Xác định ngưỡng tính trên giá trước hay sau thuế | Cập nhật mô tả và bổ sung ví dụ phân biệt |
| Mở rộng | Thêm trường hợp mới nhưng giữ hợp đồng cũ | Thêm phương thức thanh toán mới | Thêm acceptance example, test và implementation |
| Điều chỉnh | Thay đổi kết quả hoặc quy tắc hiện tại | Đổi ngưỡng miễn phí vận chuyển | Xác định test cũ bị thay thế và test mới |
| Loại bỏ | Ngừng hỗ trợ hành vi hoặc API | Bỏ một kiểu mã giảm giá | Kiểm tra caller, tương thích và lộ trình deprecation |
| Thay đổi phi chức năng | Thay mục tiêu hiệu năng, bảo mật, khả dụng hoặc vận hành | Yêu cầu p95 thấp hơn | Bổ sung cách đo, ngưỡng và kiểm thử phù hợp |

Đặc biệt, phân biệt làm rõ với điều chỉnh. Nếu câu chữ chỉ rõ hơn một hành vi vốn đã được thống nhất, test có thể chỉ cần bổ sung để loại bỏ cách hiểu mơ hồ. Nếu kết quả nghiệp vụ thực sự thay đổi, nhóm cần ghi nhận quyết định mới và xem xét tác động đến dữ liệu, API, khách hàng và caller.

## Xác định nguồn sự thật và lưu quyết định

Một dự án nên có nơi được công nhận để lưu yêu cầu đã duyệt. Nơi đó có thể là issue tracker, backlog, tài liệu đặc tả hoặc hệ thống quản lý yêu cầu. Mã nguồn và test thể hiện cách triển khai hợp đồng, nhưng không nên buộc người đọc suy ra toàn bộ ý định sản phẩm chỉ từ tên test.

Với mỗi thay đổi đáng kể, ghi lại:

- Mã định danh yêu cầu hoặc ticket.
- Mô tả hành vi trước và sau thay đổi.
- Lý do và bằng chứng dẫn đến thay đổi.
- Người có thẩm quyền xác nhận nghiệp vụ.
- Ngày hoặc phiên bản bắt đầu có hiệu lực.
- Các trường hợp được giữ nguyên và các ngoại lệ.
- Thành phần, API, dữ liệu và test chịu ảnh hưởng.
- Rủi ro còn lại và kế hoạch phát hành.

Một decision log ngắn giúp người bảo trì hiểu vì sao một ngưỡng, trạng thái hoặc quy tắc được chọn. Không cần sao chép toàn bộ nội dung ticket vào nhiều nơi; hãy giữ một nguồn chuẩn và liên kết từ commit, pull request hoặc test report đến mã yêu cầu đó.

## Phân tích ảnh hưởng trước khi chỉnh sửa

Trước khi viết code, tìm các điểm có thể phụ thuộc vào hành vi đang đổi. Một thay đổi nghiệp vụ có thể ảnh hưởng rộng hơn phương thức trực tiếp:

- User story, acceptance criteria và tài liệu hướng dẫn.
- Unit test, parameterized test, property test và regression test.
- Service, policy, domain model và cấu hình.
- API request/response, schema và contract test.
- Repository, truy vấn, migration và dữ liệu đã lưu.
- Message/event, consumer và hệ thống downstream.
- Giao diện, thông báo, báo cáo và analytics.
- Log, metric, alert và dashboard.
- Feature flag, cấu hình triển khai và quy trình rollback.

Có thể dùng một bảng ảnh hưởng ngắn:

| Thành phần | Câu hỏi rà soát | Bằng chứng cần cập nhật |
|---|---|---|
| Yêu cầu | Quy tắc mới có rõ điều kiện và ngoại lệ không? | Ticket/spec đã duyệt |
| Acceptance examples | Có ví dụ ngay dưới, đúng tại và ngay trên ngưỡng không? | Bảng ví dụ hoặc scenario |
| Unit tests | Policy có kiểm tra đúng logic mới không? | Test Red/Green |
| Integration tests | Repository và transaction có bị ảnh hưởng không? | Test với thành phần thật |
| API/consumer | Caller có thấy thay đổi hợp đồng không? | Contract test và versioning |
| Data | Dữ liệu cũ có cần chuyển đổi không? | Migration và kiểm tra dữ liệu |
| Operations | Có thể nhận biết lỗi sau triển khai không? | Metric, log, alert và rollback plan |

Không phải thay đổi nào cũng chạm đến mọi hàng. Mục đích của bảng là buộc nhóm xem xét các ranh giới liên quan và ghi rõ vì sao một thành phần không cần sửa.

## Ví dụ xuyên suốt: đổi ngưỡng miễn phí vận chuyển

Giả sử quy tắc hiện tại của cửa hàng là đơn hàng có giá trị đủ điều kiện từ 500.000 đồng được miễn phí vận chuyển. Sau khi phân tích chi phí, sản phẩm quyết định nâng ngưỡng lên 600.000 đồng.

Trước khi viết test, cần làm rõ:

- Ngưỡng được tính bằng VND.
- Giá trị đủ điều kiện là tổng tiền hàng sau giảm giá.
- Thuế và phí vận chuyển không được cộng vào giá trị xét ngưỡng.
- Đơn hàng có giá trị đúng bằng ngưỡng được miễn phí.
- Dưới ngưỡng, phí vận chuyển tiêu chuẩn là 30.000 đồng.
- Quy tắc mới có hiệu lực từ phiên bản phát hành đã thống nhất.

Nếu các điều kiện này chưa được xác nhận, ví dụ test có thể khóa nhầm cách tính. Chẳng hạn, dùng tổng tiền đã gồm thuế có thể làm một đơn hàng đạt ngưỡng dù giá trị hàng hóa sau giảm giá chưa đạt.

### Cập nhật acceptance examples

| Giá trị đủ điều kiện sau giảm giá | Kết quả theo quy tắc cũ (500.000) | Kết quả theo quy tắc mới (600.000) |
|---:|---:|---:|
| 499.999 | Phí 30.000 | Phí 30.000 |
| 500.000 | Miễn phí | Phí 30.000 |
| 599.999 | Miễn phí | Phí 30.000 |
| 600.000 | Miễn phí | Miễn phí |
| 600.001 | Miễn phí | Miễn phí |

Bảng cho thấy hai ví dụ cũ cần được xem xét đặc biệt: 500.000 và 599.999. Theo hợp đồng mới, cả hai không còn được miễn phí. Những ví dụ dưới 500.000 và từ 600.000 trở lên vẫn giữ kết quả cũ.

Ghi rõ ngày hiệu lực và phiên bản áp dụng nếu hệ thống phải xử lý đơn hàng được tạo theo chính sách cũ. Đừng âm thầm áp dụng quy tắc mới cho dữ liệu lịch sử nếu sản phẩm yêu cầu giữ nguyên quyết định tại thời điểm đặt hàng.

### Viết test mới trước khi sửa implementation

Giả sử implementation hiện tại dùng ngưỡng 500.000 đồng. Test cho hợp đồng mới có thể dùng JUnit 5 parameterized test:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 30000",
        "500000, 30000",
        "599999, 30000",
        "600000, 0",
        "600001, 0"
    })
    void calculatesFeeUsingUpdatedThreshold(
        long eligibleSubtotal,
        long expectedFee
    ) {
        assertEquals(
            expectedFee,
            policy.feeFor(eligibleSubtotal)
        );
    }
}
~~~

Khi chạy trên implementation cũ, các dòng 500.000 và 599.999 sẽ thất bại vì mã vẫn miễn phí vận chuyển. Đây là Red có ý nghĩa: test mới thể hiện đúng thay đổi đã được xác nhận và thất bại vì logic cũ chưa đáp ứng hợp đồng mới.

Implementation tối thiểu:

~~~java
final class ShippingPolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 600_000;
    private static final long STANDARD_FEE = 30_000;

    long feeFor(long eligibleSubtotal) {
        if (eligibleSubtotal < 0) {
            throw new IllegalArgumentException(
                "eligible subtotal must be non-negative"
            );
        }

        return eligibleSubtotal >= FREE_SHIPPING_THRESHOLD
            ? 0
            : STANDARD_FEE;
    }
}
~~~

Sau khi cập nhật, chạy lại parameterized test để đạt Green. Tiếp đó refactor nếu cần, chẳng hạn đưa ngưỡng và phí vào một policy cấu hình theo thị trường hoặc phiên bản. Nếu ngưỡng là quy tắc cố định của miền, không cần tạo abstraction phức tạp chỉ để thay một hằng số.

Bổ sung test cho dữ liệu âm nếu đầu vào có thể đến từ ranh giới không tin cậy:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingPolicyBoundaryTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @Test
    void rejectsNegativeEligibleSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeFor(-1)
        );
    }
}
~~~

### Cập nhật test cũ có chủ đích

Nếu trước đây có test tên **grantsFreeShippingAtOldThreshold** với expected bằng 0 tại 500.000 đồng, test đó không còn mô tả hợp đồng mới. Có ba lựa chọn tùy mục đích:

- Thay bằng test xác nhận 500.000 đồng phải trả phí theo chính sách mới.
- Giữ test cũ dưới dạng test phiên bản/chính sách lịch sử nếu hệ thống còn phải xử lý đơn hàng theo chính sách cũ.
- Xóa test nếu hành vi cũ không còn được hỗ trợ và không có caller hay dữ liệu nào phụ thuộc.

Không nên chỉ đổi mọi expected từ 0 thành 30.000 bằng thao tác hàng loạt. Hãy đọc từng test để biết nó kiểm tra ngưỡng, loại khách hàng, mã giảm giá, vùng giao hàng hay chính sách lịch sử. Một test có tên cũ nhưng đang kiểm tra ngoại lệ VIP có thể vẫn có giá trị.

## Dùng bảng quyết định để không bỏ sót tổ hợp

Khi một quy tắc phụ thuộc nhiều điều kiện, acceptance examples nên phản ánh các phân vùng quan trọng. Ví dụ, miễn phí vận chuyển có thể phụ thuộc ngưỡng và loại khu vực:

| Giá trị đủ điều kiện | Khu vực tiêu chuẩn | Khu vực xa |
|---:|---|---|
| Dưới 600.000 | Phí tiêu chuẩn | Phí khu vực xa |
| Từ 600.000 trở lên | Miễn phí | Phí khu vực xa |

Nếu quy tắc mới chỉ thay ngưỡng khu vực tiêu chuẩn, không được vô tình thay chính sách khu vực xa. Viết test riêng cho các nhánh khác nhau giúp giữ nguyên ngoại lệ đã có.

Với nhiều điều kiện, có thể dùng decision table hoặc parameterized test. Mỗi hàng cần có ý nghĩa nghiệp vụ và expected rõ ràng. Không tạo mọi tổ hợp máy móc nếu nhiều tổ hợp không hợp lệ; thay vào đó, nêu tiền điều kiện và lý do loại trừ.

## Quản lý thay đổi bằng Red–Green–Refactor

Một chu trình thay đổi yêu cầu có thể tổ chức như sau:

1. **Làm rõ yêu cầu:** xác nhận điều kiện, ngoại lệ, ngày hiệu lực và kết quả mong đợi.
2. **Ghi quyết định:** cập nhật nguồn yêu cầu chuẩn và liên kết với ticket hoặc change request.
3. **Phân tích ảnh hưởng:** tìm code, tests, API, dữ liệu, tài liệu và caller liên quan.
4. **Cập nhật ví dụ:** thêm hoặc sửa acceptance examples để thể hiện hành vi mới và hành vi cần giữ.
5. **Chạy Red:** viết test trước và xác nhận test thất bại vì đúng thay đổi cần triển khai.
6. **Triển khai Green:** sửa mã tối thiểu để đạt test mới mà vẫn giữ các hợp đồng không đổi.
7. **Refactor:** cải thiện thiết kế, tên và ranh giới mà không thay đổi kết quả đã xác nhận.
8. **Regression:** chạy lại test liên quan ở các tầng unit, integration, contract và E2E phù hợp.
9. **Cập nhật tài liệu và vận hành:** sửa API docs, hướng dẫn, metric, alert và ghi chú phát hành.
10. **Phát hành và theo dõi:** triển khai theo kế hoạch, quan sát hành vi thực tế và có phương án rollback.

Nếu test mới thất bại vì setup, dữ liệu hoặc dependency không sẵn sàng, đó chưa phải bằng chứng Red cho yêu cầu. Trước khi triển khai, xác nhận test chạy đúng và assertion phân biệt hành vi cũ với hành vi mới.

## Truy vết yêu cầu đến ví dụ, test và mã

Traceability giúp nhóm biết test nào bảo vệ yêu cầu và thành phần nào cần rà soát khi yêu cầu thay đổi.

Một bảng liên kết tối thiểu:

| Requirement ID | Acceptance example | Test | Thành phần chính |
|---|---|---|---|
| SHIP-17 | Dưới ngưỡng phải trả phí | chargesFeeBelowThreshold | ShippingPolicy |
| SHIP-17 | Đúng ngưỡng được miễn phí | grantsFreeShippingAtThreshold | ShippingPolicy |
| SHIP-17 | Sau giảm giá mới xét ngưỡng | usesDiscountedSubtotal | CheckoutService |
| SHIP-17 | Đơn cũ giữ chính sách tại thời điểm đặt | usesPolicyVersionAtOrderCreation | Order và policy history |

Có thể liên kết bằng ID trong tên test, annotation, ticket hoặc báo cáo test. Không cần tạo một hệ thống truy vết nặng cho dự án nhỏ; một quy ước thống nhất và dễ tìm thường hữu ích hơn nhiều metadata không được duy trì.

Khi thay đổi SHIP-17, nhóm có thể tìm tất cả ví dụ và test liên quan. Ngược lại, khi một test thất bại, ID giúp truy về yêu cầu và người xác nhận expected.

## Giữ tương thích với caller và hệ thống tích hợp

Thay đổi yêu cầu có thể làm thay đổi API hoặc event contract. Nếu caller khác đang dùng hành vi cũ, cần xác định cách chuyển đổi:

- **Thay đổi tương thích:** thêm field optional hoặc khả năng mới mà caller cũ vẫn hoạt động.
- **Thay đổi không tương thích:** bỏ field, đổi kiểu dữ liệu hoặc thay semantics của response.
- **Chuyển đổi theo phiên bản:** cung cấp API version mới hoặc thời gian deprecation.
- **Chuyển đổi theo cấu hình:** dùng feature flag hoặc policy version trong giai đoạn triển khai.

Ví dụ, nếu một API trả về shippingFee, caller có thể đang giả định giá trị 0 khi subtotal từ 500.000 đồng. Khi đổi ngưỡng, response schema không đổi nhưng semantics thay đổi. Đây vẫn là thay đổi hợp đồng cần thông báo và kiểm tra caller, dù không có field nào bị xóa.

Với message/event, hãy xem consumer cũ có thể xử lý trạng thái mới hay không. Contract test và integration test giúp xác nhận cấu trúc cũng như semantics giữa producer và consumer. Nếu cần chạy song song hai phiên bản, ghi rõ thời điểm chuyển đổi và cách dừng hỗ trợ phiên bản cũ.

## Quản lý dữ liệu lịch sử và migration

Một số yêu cầu thay đổi ảnh hưởng đến dữ liệu đã lưu. Cần phân biệt:

- Dữ liệu mới được tạo theo quy tắc mới.
- Dữ liệu cũ tiếp tục giữ kết quả đã tính tại thời điểm tạo.
- Dữ liệu cũ cần được tính lại theo chính sách mới.
- Dữ liệu cần thêm trường hoặc phiên bản để diễn giải chính xác.

Ví dụ, đơn hàng đã đặt trước ngày hiệu lực có thể cần giữ phí vận chuyển cũ để đối soát. Nếu chỉ tính phí bằng policy hiện tại khi đọc đơn, lịch sử có thể thay đổi theo thời gian. Một thiết kế phù hợp có thể lưu phí đã chốt hoặc phiên bản chính sách được áp dụng tại thời điểm đặt hàng.

Nếu cần migration:

1. Viết test cho cách đọc dữ liệu cũ và mới.
2. Xác định migration có thể chạy lặp an toàn hay không.
3. Kiểm tra dữ liệu trước và sau chuyển đổi.
4. Có backup hoặc phương án phục hồi phù hợp.
5. Triển khai theo giai đoạn nếu cần tương thích với nhiều phiên bản ứng dụng.
6. Theo dõi số bản ghi chưa chuyển đổi và lỗi migration.

Không thay đổi dữ liệu lịch sử chỉ vì test mới dùng expected mới. Quy tắc hiệu lực và yêu cầu lưu trữ cần được xác nhận riêng.

## Thay đổi phi chức năng cũng cần ví dụ và tiêu chí đo

Yêu cầu không chỉ là quy tắc nghiệp vụ. Khi mục tiêu hiệu năng, bảo mật hoặc độ tin cậy thay đổi, cần chuyển nó thành điều kiện có thể kiểm chứng.

Ví dụ:

- Performance: p95 của endpoint dưới một ngưỡng tại mức tải và bộ dữ liệu đã xác định.
- Security: người dùng ở tenant khác không thể đọc hoặc sửa tài nguyên.
- Reliability: thao tác retry không tạo giao dịch trùng.
- Availability: hệ thống đáp ứng tỷ lệ thành công trong một cửa sổ quan sát xác định.
- Accessibility: thao tác chính có thể thực hiện bằng bàn phím và trạng thái được thông báo cho công nghệ hỗ trợ.

Không dùng unit test để đo trực tiếp một SLO hiệu năng. Hãy liên kết yêu cầu với loại bằng chứng phù hợp: benchmark, load test, security test, contract test hoặc exploratory session. TDD vẫn có thể kiểm tra các quy tắc xác định liên quan, chẳng hạn idempotency key hoặc kiểm tra quyền.

## Làm việc nhóm khi yêu cầu thay đổi

Một thay đổi tốt cần sự thống nhất giữa người hiểu nghiệp vụ, người triển khai và người xác nhận chất lượng. Có thể dùng buổi trao đổi ngắn kiểu Three Amigos:

- **Product/Business:** giải thích giá trị, phạm vi và ngoại lệ.
- **Development:** chỉ ra cấu trúc, phụ thuộc và rủi ro kỹ thuật.
- **Testing/QA:** hỏi về dữ liệu, trạng thái, trường hợp biên và cách quan sát kết quả.

Cùng nhau xem acceptance examples trước khi sửa mã. Nếu hai người hiểu khác nhau về “giá trị đơn hàng”, “đúng hạn” hoặc “đã thanh toán”, hãy giải quyết sự mơ hồ trước khi viết expected.

Khi yêu cầu thay đổi trong lúc đang triển khai:

- Ghi nhận thay đổi trong ticket hoặc change request.
- Xác định test nào đang phản ánh quyết định cũ.
- Đánh dấu rõ ví dụ cũ bị thay thế hay vẫn cần hỗ trợ.
- Cập nhật phạm vi và estimate nếu tác động tăng.
- Thông báo cho caller, tester và nhóm vận hành bị ảnh hưởng.
- Tránh chỉnh test hoặc code âm thầm mà không có liên kết đến quyết định.

## Tổ chức pull request để dễ rà soát

Một pull request cho thay đổi yêu cầu nên giúp reviewer hiểu mối liên hệ giữa yêu cầu và code. Nội dung có thể gồm:

- Requirement/ticket ID và lý do thay đổi.
- Hành vi trước và sau, kèm acceptance examples.
- Test mới, test được thay thế và test vẫn cần giữ.
- Thành phần và caller bị ảnh hưởng.
- Kết quả kiểm thử và các tầng đã chạy.
- Thay đổi schema, API, event hoặc cấu hình.
- Rủi ro phát hành, feature flag và rollback nếu có.

Giữ thay đổi theo lát nhỏ khi có thể. Một pull request vừa đổi semantics, refactor toàn bộ service, đổi schema và đổi API sẽ khó điều tra nếu regression xuất hiện. Nếu không thể tách, mô tả thứ tự thay đổi và bằng chứng cho từng ranh giới.

## Những lỗi thường gặp khi quản lý thay đổi

- **Sửa code trước khi làm rõ yêu cầu:** implementation phải thay lại khi xuất hiện ngoại lệ.
- **Chỉ sửa expected cho test cũ:** có thể che giấu hành vi chưa được duyệt.
- **Đổi hàng loạt expected:** mất cơ hội phát hiện test đang bảo vệ hợp đồng khác.
- **Xóa test cũ ngay:** bỏ mất bảo vệ cho dữ liệu hoặc caller còn dùng chính sách cũ.
- **Không phân tích caller:** thay đổi nội bộ làm hỏng API hoặc consumer khác.
- **Không lưu ngày hiệu lực:** dữ liệu lịch sử bị diễn giải theo quy tắc mới.
- **Chỉ kiểm tra unit test:** bỏ sót migration, transaction, contract hoặc tích hợp.
- **Không cập nhật tài liệu và vận hành:** code đúng nhưng người dùng và đội hỗ trợ hiểu sai.
- **Không ghi quyết định:** người bảo trì không biết vì sao quy tắc thay đổi.
- **Không theo dõi sau phát hành:** lỗi thực tế chỉ được phát hiện qua phản hồi muộn.

## Danh sách rà soát trước khi hoàn tất thay đổi yêu cầu

- Có mã định danh, lý do và người xác nhận thay đổi.
- Điều kiện, ngoại lệ, giá trị biên và ngày hiệu lực được làm rõ.
- Hành vi trước và sau được mô tả bằng ví dụ.
- Phạm vi ảnh hưởng đến code, test, API, dữ liệu và caller đã được rà soát.
- Test mới được viết trước implementation và Red vì đúng lý do.
- Test cũ được giữ, thay thế hoặc loại bỏ với lý do rõ ràng.
- Implementation đạt Green mà không phá hợp đồng không đổi.
- Refactor giữ nguyên hành vi đã xác nhận.
- Regression, integration và contract test phù hợp đã chạy.
- Migration và dữ liệu lịch sử có chiến lược rõ ràng.
- Tài liệu, metric, alert và ghi chú phát hành được cập nhật.
- Pull request liên kết với yêu cầu và mô tả bằng chứng.
- Có kế hoạch rollout, theo dõi và rollback khi rủi ro yêu cầu.

Quản lý thay đổi yêu cầu hiệu quả nghĩa là giữ cho quyết định nghiệp vụ, ví dụ chấp nhận, mã nguồn và kiểm thử cùng phản ánh một hợp đồng đã được xác nhận. Hãy làm rõ thay đổi, phân tích ảnh hưởng, cập nhật ví dụ trước, quan sát Red, triển khai Green rồi refactor và chạy regression ở các ranh giới liên quan. Khi mỗi thay đổi có thể truy vết và có bằng chứng phù hợp, nhóm vừa thích ứng được với yêu cầu mới vừa duy trì độ tin cậy của phần mềm.
