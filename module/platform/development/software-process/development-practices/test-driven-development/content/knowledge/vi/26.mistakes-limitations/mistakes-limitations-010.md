# Cân nhắc chi phí và lựa chọn cách kiểm chứng phù hợp với thay đổi

Không phải mọi thay đổi mã đều cần cùng một bộ kiểm thử. Sửa lỗi tính tiền, thay đổi một câu thông báo, nâng phiên bản thư viện, điều chỉnh câu truy vấn và thay đổi luồng thanh toán có mức rủi ro, phạm vi ảnh hưởng và chi phí kiểm chứng rất khác nhau. Nếu chạy mọi loại test cho mọi thay đổi, phản hồi có thể chậm và tốn tài nguyên. Nếu chỉ chạy một vài unit test cho thay đổi có tác động rộng, lỗi tích hợp hoặc lỗi hồi quy có thể lọt qua.

Trong module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, người học cần biết cân nhắc chi phí và chọn cách kiểm chứng phù hợp với thay đổi. TDD cung cấp một vòng phản hồi ngắn bằng test mô tả hành vi; các kỹ thuật khác như integration test, contract test, kiểm tra tĩnh, review, exploratory test và giám sát sau phát hành bổ sung bằng chứng ở những ranh giới khác nhau. Bài viết này đưa ra khung quyết định dựa trên rủi ro, phạm vi tác động, mức độ không chắc chắn và chi phí của việc phát hiện lỗi.

## Kiểm chứng là một quyết định dựa trên rủi ro

Mục tiêu của kiểm chứng phần mềm là thu thập đủ bằng chứng để quyết định thay đổi có đáp ứng yêu cầu và có thể được phát hành an toàn hay không. “Đủ” phụ thuộc vào hậu quả nếu lỗi xảy ra, khả năng lỗi xuất hiện, phạm vi ảnh hưởng và khả năng phát hiện hoặc khôi phục.

Một thay đổi có thể có rủi ro cao dù diff rất nhỏ. Ví dụ, đổi một toán tử ở điều kiện phân quyền chỉ sửa một ký tự nhưng có thể cho phép người dùng truy cập dữ liệu trái phép. Ngược lại, một thay đổi định dạng nội bộ lớn nhưng không làm thay đổi hợp đồng có thể có rủi ro nghiệp vụ thấp hơn, dù vẫn cần kiểm tra hồi quy phù hợp.

Khi đánh giá, hãy xem ít nhất bốn yếu tố:

- **Tác động (impact):** nếu thay đổi sai, dữ liệu, tiền, quyền truy cập, tính sẵn sàng hoặc trải nghiệm người dùng bị ảnh hưởng đến mức nào?
- **Khả năng xảy ra (likelihood):** logic mới có phức tạp, nhiều nhánh, nhiều trạng thái hoặc nhiều phụ thuộc dễ lỗi không?
- **Phạm vi ảnh hưởng (blast radius):** thay đổi tác động đến một hàm, một module, nhiều dịch vụ hay toàn bộ người dùng?
- **Khả năng phát hiện và khôi phục:** test, telemetry hoặc quy trình rollback có phát hiện lỗi nhanh và giảm hậu quả không?

Có thể dùng thang điểm nội bộ để hỗ trợ thảo luận, nhưng không nên coi một phép nhân điểm đơn giản là đánh giá rủi ro chính xác. Điều quan trọng là nêu rõ lý do chọn mức kiểm chứng và những rủi ro còn lại.

## Chi phí kiểm chứng và chi phí của lỗi

Mỗi loại kiểm thử có chi phí riêng. Unit test thường rẻ và nhanh; integration test cần hạ tầng; end-to-end test cần môi trường và dữ liệu phức tạp; kiểm thử thủ công cần thời gian của người thực hiện. Tuy nhiên, chi phí không chỉ là thời gian chạy test.

| Loại chi phí | Ví dụ |
| --- | --- |
| Chi phí xây dựng | Viết test, tạo fixture, fake, container hoặc môi trường kiểm thử |
| Chi phí thực thi | Thời gian chạy, tài nguyên CI, dịch vụ thử nghiệm và phí sử dụng hạ tầng |
| Chi phí bảo trì | Sửa test khi hợp đồng thay đổi, cập nhật dữ liệu hoặc khắc phục flaky test |
| Chi phí chẩn đoán | Thời gian tìm nguyên nhân khi test thất bại hoặc cho kết quả không rõ |
| Chi phí cơ hội | Thời gian chờ pipeline làm chậm vòng phát triển và review |
| Chi phí lỗi lọt | Sửa production, mất dữ liệu, gián đoạn dịch vụ, hỗ trợ khách hàng hoặc tác động pháp lý |

Chọn cách kiểm chứng tốt là cân bằng tổng chi phí vòng đời với mức rủi ro chấp nhận được. Không nên chỉ tối ưu thời gian chạy test nếu điều đó làm tăng đáng kể khả năng lỗi nghiêm trọng lọt đến người dùng.

Một cách suy nghĩ hữu ích là hỏi: “Nếu bỏ kiểm tra này, loại lỗi nào có thể lọt qua, hậu quả ra sao, và có bằng chứng rẻ hơn nào đủ phát hiện lỗi đó?”. Nếu không xác định được lỗi nào mà test đang bảo vệ, có thể test đang trùng lặp hoặc kiểm tra chi tiết không quan trọng. Nếu hậu quả rất lớn và chưa có bằng chứng phù hợp, cần bổ sung kiểm chứng dù chi phí cao hơn.

## Chọn mức kiểm chứng theo loại thay đổi

Các tầng kiểm thử có mục tiêu khác nhau. Bảng dưới đây là gợi ý để bắt đầu thảo luận, không phải quy tắc bắt buộc áp dụng cho mọi dự án.

| Loại thay đổi | Kiểm chứng thường phù hợp | Lý do |
| --- | --- | --- |
| Sửa quy tắc thuần, ít phụ thuộc | Unit test/TDD, trường hợp biên | Phản hồi nhanh và kiểm tra trực tiếp quyết định nghiệp vụ |
| Thay đổi repository hoặc SQL | Unit test cho logic gọi repository, integration test với database thật | Cần xác nhận mapping, truy vấn, constraint và transaction |
| Thay đổi HTTP client hoặc API tích hợp | Unit test với stub, contract test hoặc HTTP adapter test | Kiểm tra logic phản ứng và tính tương thích giao thức |
| Thay đổi luồng qua nhiều thành phần | Unit/integration test theo ranh giới, một số end-to-end test | Xác nhận điều phối và luồng quan trọng xuyên hệ thống |
| Thay đổi giao diện hoặc nội dung hiển thị | Component/UI test, accessibility check, exploratory test theo rủi ro | Kiểm tra cấu trúc hiển thị và trải nghiệm thực tế |
| Nâng cấp dependency hoặc framework | Test tương thích, integration/regression test ở vùng bị ảnh hưởng | Hành vi có thể đổi dù mã ứng dụng ít thay đổi |
| Thay đổi concurrency hoặc xử lý bất đồng bộ | Unit test với executor/scheduler điều khiển, test concurrency có đồng bộ, integration test nếu cần | Cần kiểm tra logic và đặc tính thực thi song song |
| Thay đổi phân quyền hoặc bảo mật | Unit test cho policy, integration test cho enforcement, security test có mục tiêu | Hậu quả sai quyền có thể nghiêm trọng |
| Sửa cấu hình hoặc pipeline | Validation cấu hình, smoke test và kiểm tra deploy ở môi trường phù hợp | Lỗi có thể chỉ xuất hiện khi chạy hoặc triển khai |

Không cần chạy toàn bộ end-to-end suite chỉ vì một thay đổi nhỏ trong một hàm thuần. Ngược lại, một thay đổi database migration không thể được xác nhận chỉ bằng unit test của service sử dụng repository.

## Một khung quyết định gồm năm câu hỏi

Trước khi chọn kiểm chứng, hãy trả lời năm câu hỏi sau:

1. **Hành vi nào thay đổi?** Nêu rõ hợp đồng trước và sau, không chỉ mô tả file hoặc lớp được sửa.
2. **Ranh giới nào bị ảnh hưởng?** Xác định domain, application, database, network, UI, queue, cache, thời gian hoặc hệ thống ngoài.
3. **Lỗi nào có hậu quả lớn nhất?** Xem xét dữ liệu sai, mất dữ liệu, quyền truy cập, giao dịch lặp, mất sự kiện hoặc gián đoạn.
4. **Bằng chứng rẻ nhất nào phát hiện được lỗi đó?** Chọn unit, component, contract, integration, end-to-end, kiểm tra tĩnh hoặc review phù hợp.
5. **Còn rủi ro nào chưa được kiểm tra?** Ghi rõ giới hạn, biện pháp giảm thiểu và người chịu trách nhiệm chấp nhận rủi ro.

Khung này giúp tránh hai thái cực: kiểm tra mọi thứ bằng một bộ end-to-end test đắt đỏ, hoặc chỉ chạy unit test dù thay đổi có ảnh hưởng tích hợp rộng.

## Ví dụ 1: thay đổi một quy tắc nghiệp vụ thuần

Giả sử chính sách giảm giá thay đổi từ 5% lên 8% cho thành viên đủ điều kiện. Quy tắc được tính trong một lớp Java không truy cập hạ tầng.

Kiểm chứng phù hợp:

- Viết hoặc cập nhật unit test trước để mô tả tỷ lệ mới.
- Kiểm tra khách đủ điều kiện và không đủ điều kiện.
- Kiểm tra ngưỡng dưới, đúng và trên ngưỡng nếu điều kiện ngưỡng không đổi.
- Chạy unit test của module và nhóm regression test nhanh liên quan.
- Review xem thay đổi có ảnh hưởng đến làm tròn, tiền tệ hoặc nơi sử dụng chính sách không.

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MemberDiscountTest {
    @Test
    void appliesEightPercentDiscountToEligibleMember() {
        var policy = new MemberDiscountPolicy();

        assertEquals(40_000, policy.discountFor(500_000, true));
    }

    @Test
    void givesNoDiscountToNonMember() {
        var policy = new MemberDiscountPolicy();

        assertEquals(0, policy.discountFor(500_000, false));
    }
}
```

Nếu phép tính tiền dùng `double`, thay đổi tỷ lệ có thể làm lộ lỗi làm tròn. Khi đó, kiểm chứng cần thêm ví dụ có phần lẻ hoặc chuyển sang kiểu tiền tệ phù hợp như số nguyên đơn vị nhỏ nhất hay `BigDecimal` với quy tắc làm tròn được xác định. Không cần database integration test nếu thay đổi thực sự chỉ nằm trong chính sách thuần và không tác động cách lưu hoặc đọc tiền.

## Ví dụ 2: thay đổi cách lưu dữ liệu

Giả sử một cột `customer_id` được đổi từ `VARCHAR(32)` thành `VARCHAR(64)` và migration được thêm để hỗ trợ mã dài hơn. Unit test có thể xác nhận domain chấp nhận mã mới, nhưng không chứng minh migration chạy được, cột đã được mở rộng hoặc adapter đọc/ghi đúng.

Kiểm chứng phù hợp:

- Unit test cho quy tắc độ dài ở domain nếu giới hạn đó thuộc hợp đồng.
- Migration test khởi tạo database từ schema cũ và chạy migration mới.
- Integration test với đúng hệ quản trị database để lưu và đọc mã dài hơn giới hạn cũ.
- Kiểm tra dữ liệu hiện có không bị cắt cụt hoặc chuyển đổi sai.
- Nếu có nhiều phiên bản ứng dụng chạy đồng thời trong quá trình deploy, xem xét tương thích tiến/lùi của schema.

Không nên kiểm tra chỉ bằng một database giả trong bộ nhớ. Migration và hành vi SQL phụ thuộc vào engine thật. Nếu dữ liệu hiện có quan trọng, test migration nâng cấp cần tạo fixture đại diện cho dữ liệu trước thay đổi và xác nhận sau migration.

## Ví dụ 3: thay đổi API bên ngoài

Một service bắt đầu gửi thêm trường `currency` đến cổng thanh toán. Thay đổi có thể ảnh hưởng serialization, API version, chữ ký request hoặc khả năng tương thích với sandbox của nhà cung cấp.

Kiểm chứng phù hợp:

- Unit test xác nhận use case chọn đúng currency theo hợp đồng.
- Adapter test với HTTP server giả lập xác nhận method, path, header và JSON body.
- Contract test hoặc kiểm tra schema để phát hiện request không tương thích.
- Integration test với sandbox nếu nhà cung cấp cung cấp môi trường an toàn và hành vi cần được xác nhận ở mức thật.
- Kiểm tra timeout, retry và idempotency nếu request có thể được gửi lại.

Không cần gọi API production trong unit test. Test dùng stub có thể kiểm tra phản ứng của ứng dụng với phản hồi chấp thuận hoặc từ chối; adapter test xác nhận định dạng request; sandbox test xác nhận khả năng tương thích ở ranh giới ngoài.

## Ví dụ 4: thay đổi concurrency hoặc scheduler

Một tác vụ xử lý hàng đợi chuyển từ một worker sang nhiều worker. Unit test với direct executor có thể kiểm tra logic xử lý từng message nhưng không thể chứng minh tính an toàn khi hai worker cập nhật cùng một trạng thái.

Kiểm chứng phù hợp:

- Unit test cho quy tắc xử lý message với executor điều khiển.
- Test xác nhận idempotency khi cùng message được giao nhiều lần.
- Concurrency test có đồng bộ rõ ràng bằng latch/barrier, timeout và dữ liệu độc lập.
- Integration test với broker hoặc database thật nếu thứ tự, ack, lock hoặc transaction phụ thuộc hạ tầng.
- Quan sát metrics như số message retry, duplicate, dead-letter và thời gian xử lý sau khi triển khai.

Không dùng `Thread.sleep()` để đoán hai worker đã chạy đồng thời. Dùng primitive đồng bộ và chờ điều kiện cụ thể. Một số race condition khó tái tạo; test không thể chứng minh tuyệt đối không có race, vì vậy cần kết hợp review thiết kế, invariant, load test và giám sát vận hành khi rủi ro đủ cao.

## Chọn giữa unit, integration, contract và end-to-end test

Các loại test không phải lựa chọn loại trừ lẫn nhau. Chúng cung cấp bằng chứng khác nhau:

| Loại kiểm thử | Phù hợp để xác nhận | Chi phí và giới hạn |
| --- | --- | --- |
| Unit test | Quy tắc nhỏ, phép tính, trạng thái và nhánh logic | Nhanh, dễ chẩn đoán; có thể bỏ lỡ lỗi tích hợp |
| Component/service test | Hành vi của một thành phần với phụ thuộc được điều khiển | Bao phủ nhiều logic hơn unit; vẫn chưa xác nhận hạ tầng thật |
| Contract test | Hai thành phần hiểu cùng một schema hoặc giao diện | Tập trung vào tương thích; không chứng minh toàn bộ vận hành thực tế |
| Integration test | Adapter và hạ tầng phối hợp đúng | Tốn thời gian hơn, cần môi trường và dữ liệu ổn định |
| End-to-end test | Luồng quan trọng hoạt động xuyên nhiều thành phần | Gần hành vi người dùng; chậm và khó khoanh vùng lỗi |
| Exploratory/manual test | Trải nghiệm, hành vi khó mô hình hóa và tình huống bất ngờ | Phụ thuộc kỹ năng và thời gian người kiểm thử; khó lặp hoàn toàn |

Hãy đặt nhiều bằng chứng ở đúng nơi. Nếu một quy tắc thuần có thể kiểm tra bằng unit test, không cần lặp lại mọi biến thể qua end-to-end test. Một số end-to-end test vẫn cần để xác nhận luồng quan trọng, nhưng số lượng nên được kiểm soát và tập trung vào rủi ro tích hợp xuyên hệ thống.

## Chọn kiểm chứng theo phạm vi ảnh hưởng

Phạm vi thay đổi có thể nhỏ ở mã nguồn nhưng rộng ở hành vi. Khi review diff, hãy theo dõi đường đi từ điểm thay đổi đến các consumer và hệ thống phụ thuộc.

| Phạm vi ảnh hưởng | Ví dụ | Cách mở rộng kiểm chứng |
| --- | --- | --- |
| Một hàm hoặc value object | Quy tắc chuẩn hóa mã | Unit test, dữ liệu biên, property test nếu phù hợp |
| Một module | Thay đổi policy dùng trong nhiều use case | Unit test policy và test các use case bị ảnh hưởng |
| Một adapter | Thay đổi SQL, HTTP hoặc message mapping | Adapter/integration/contract test |
| Nhiều module trong cùng ứng dụng | Thay đổi event hoặc interface dùng chung | Contract test, integration test giữa module, regression suite |
| Nhiều dịch vụ | Thay đổi schema API hoặc event | Consumer/provider contract, compatibility test, staging/sandbox |
| Hệ thống đang vận hành | Migration, feature flag, rollout hoặc thay đổi cấu hình | Test trước phát hành, smoke test, canary/monitoring và rollback plan |

Nếu không chắc phạm vi, tìm các caller, consumer, dependency và nơi dữ liệu được ghi/đọc. Công cụ tìm kiếm tham chiếu trong repository, sơ đồ phụ thuộc và review của người hiểu hệ thống giúp tránh bỏ sót consumer ẩn.

## Xác định mức kiểm chứng cho thay đổi có rủi ro cao

Một số thay đổi cần nhiều lớp bằng chứng hơn vì hậu quả sai lớn:

- **Tiền và giao dịch:** kiểm tra giá trị biên, làm tròn, currency, tính idempotent, transaction và đối soát.
- **Phân quyền và dữ liệu riêng tư:** kiểm tra cả cho phép và từ chối, người dùng khác vai trò, quyền ở API và quyền ở dữ liệu.
- **Xóa hoặc migration dữ liệu:** backup/restore, migration trên dữ liệu đại diện, tính tương thích phiên bản và khả năng rollback hoặc forward-fix.
- **Concurrency:** kiểm tra tranh chấp, duplicate delivery, thứ tự và tính nhất quán khi có nhiều worker.
- **Bảo mật:** static analysis, dependency scan, kiểm tra xác thực/ủy quyền và kiểm thử chuyên biệt theo threat model.
- **Tính sẵn sàng:** timeout, retry, circuit breaker, degraded mode, health check và khả năng khôi phục.

Không phải mọi rủi ro đều được giải quyết bằng test tự động. Review thiết kế, phân tích threat model, kiểm tra cấu hình, diễn tập khôi phục hoặc giám sát sau phát hành có thể cung cấp bằng chứng quan trọng hơn một test unit bổ sung.

## Chi phí và giá trị của từng tầng test

Một bộ kiểm thử cân bằng thường ưu tiên nhiều test nhanh ở gần logic, một số test tích hợp tại các ranh giới và một lượng nhỏ test end-to-end cho luồng thiết yếu. Đây là định hướng về chi phí và tốc độ, không phải một tỷ lệ số lượng cứng.

```mermaid
flowchart TD
    A[Thay đổi mã] --> B{Có thay đổi quy tắc thuần?}
    B -->|Có| C[Unit test / TDD]
    B -->|Không hoặc thêm ranh giới| D{Có thay đổi adapter hoặc hợp đồng?}
    D -->|Có| E[Contract / Integration test]
    D -->|Không| F[Review và kiểm tra tĩnh phù hợp]
    C --> G{Luồng xuyên hệ thống hoặc rủi ro cao?}
    E --> G
    F --> G
    G -->|Có| H[End-to-end / Exploratory / Security test theo rủi ro]
    G -->|Không| I[Chạy regression liên quan và review]
    H --> J[Đánh giá bằng chứng và rủi ro còn lại]
    I --> J
```

Không nên biến sơ đồ thành quy trình máy móc. Nếu thay đổi chỉ là sửa typo trong tài liệu, có thể chỉ cần kiểm tra rendering và review. Nếu thay đổi schema thanh toán, cần nhiều tầng kiểm chứng và kiểm tra tương thích.

## Tận dụng test impact analysis nhưng không bỏ sót rủi ro

Test impact analysis chọn nhóm test có khả năng bị ảnh hưởng bởi diff, dựa trên quan hệ phụ thuộc, coverage, module hoặc metadata. Nó giúp giảm thời gian phản hồi khi repository lớn.

Khi dùng lựa chọn test theo tác động:

- Chạy test trực tiếp liên quan trong vòng phát triển.
- Chạy regression suite rộng hơn ở CI hoặc trước merge theo chính sách dự án.
- Bảo đảm mapping giữa mã và test được cập nhật; test mới không được bỏ khỏi phạm vi chọn lọc.
- Với thay đổi cross-cutting, schema, cấu hình hoặc dependency, mở rộng test vì quan hệ phụ thuộc tĩnh có thể không đầy đủ.
- Có cơ chế chạy full suite định kỳ để phát hiện test bị bỏ sót do cấu hình impact analysis.
- Ghi rõ test nào bị bỏ qua và vì sao khi kết quả được dùng làm điều kiện merge.

Không nên chỉ chạy những test mà công cụ đề xuất nếu thay đổi có rủi ro cao hoặc quan hệ phụ thuộc chưa đáng tin. Test impact analysis tối ưu phản hồi, không thay thế đánh giá kỹ thuật.

## Cân nhắc chi phí bảo trì và độ tin cậy của test

Test cũng là mã cần bảo trì. Một test chậm, flaky hoặc phụ thuộc vào chi tiết triển khai có thể tạo chi phí lớn hơn giá trị mà nó đem lại.

Đánh giá mỗi test hoặc nhóm test theo các câu hỏi:

- Test có bảo vệ hành vi hoặc rủi ro cụ thể không?
- Có test khác đã cung cấp cùng bằng chứng ở mức nhanh và rõ hơn không?
- Test có thất bại ổn định khi hành vi sai và xanh ổn định khi hành vi đúng không?
- Test có dễ hiểu, dễ chẩn đoán và dễ cập nhật khi hợp đồng thay đổi không?
- Test có cần môi trường hoặc dữ liệu đắt đỏ hơn mức rủi ro yêu cầu không?
- Có thể chuyển một phần logic sang unit test nhanh trong khi giữ một integration test cho adapter không?

Không xóa test chậm chỉ vì nó chậm nếu test bảo vệ một ranh giới quan trọng mà không có bằng chứng thay thế. Trước tiên hãy xem có thể giảm fixture, cô lập dữ liệu, chạy theo nhóm hoặc cải thiện môi trường không. Nếu test trùng lặp, hãy giữ test có giá trị rõ hơn và loại bỏ phần lặp sau khi xác nhận không mất bằng chứng.

## Phân biệt chi phí chạy test với chi phí chẩn đoán

Một suite mất 10 phút nhưng khi thất bại chỉ ra đúng test và nguyên nhân có thể hữu ích hơn suite mất 5 phút nhưng thường báo lỗi chung chung. Chi phí chẩn đoán gồm thời gian tái hiện, đọc log, xác định vùng lỗi và phân biệt lỗi sản phẩm với lỗi môi trường.

Để giảm chi phí này:

- Đặt tên test theo hành vi và điều kiện.
- Dùng assertion cụ thể và thông báo lỗi có ngữ cảnh.
- Tách unit test khỏi integration test để biết lỗi nằm ở logic hay adapter.
- Giữ dữ liệu test nhỏ và xác định.
- Thu thập log có cấu trúc nhưng không ghi bí mật hoặc dữ liệu nhạy cảm.
- Ghi lại phiên bản database, browser, runtime hoặc service khi test phụ thuộc chúng.
- Tránh catch exception rộng rồi biến lỗi thành kết quả mặc định.

## Dùng TDD khi thay đổi đã có test và khi chưa có test

Nếu vùng mã đã có test tốt, hãy viết test cho hành vi mới hoặc trường hợp biên trước khi thay đổi implementation. Test đỏ phải thất bại vì đúng lý do, sau đó mã tối thiểu làm test xanh và refactor giữ toàn bộ test liên quan.

Nếu mã cũ chưa có test, có thể cần characterization test để ghi nhận hành vi hiện tại trước khi sửa. Với thay đổi ở ranh giới database hoặc API, có thể cần integration/contract test đầu tiên để hiểu hợp đồng thật. Không nên ép mọi thay đổi phải bắt đầu bằng một unit test nếu bằng chứng quan trọng nằm ở giao thức hoặc hạ tầng.

Với sửa lỗi, cách hữu ích là:

1. Tái hiện lỗi bằng test ở mức thấp nhất có thể quan sát chính xác nguyên nhân.
2. Nếu lỗi chỉ xuất hiện qua tích hợp, tạo test tích hợp tái hiện nó.
3. Viết test đặc tả cho kết quả đúng.
4. Sửa mã và chạy lại test tái hiện cùng regression suite liên quan.
5. Nếu test tích hợp tốn kém, giữ một test ở ranh giới để bảo vệ lỗi và bổ sung unit test nhanh cho logic quyết định.

## Khi nào kiểm thử thủ công vẫn cần thiết?

Tự động hóa không thay thế hoàn toàn exploratory testing hoặc đánh giá của con người. Kiểm thử thủ công có ích khi:

- Hành vi giao diện có nhiều cách sử dụng và khó mô hình hóa đầy đủ.
- Yêu cầu mới chưa rõ, cần khám phá cách người dùng hiểu chức năng.
- Có thiết bị, trình duyệt hoặc môi trường thực tế mà test tự động chưa mô phỏng được.
- Thay đổi có ảnh hưởng lớn đến trải nghiệm, khả năng tiếp cận hoặc quy trình nghiệp vụ.
- Cần kiểm tra tính dễ hiểu của thông báo, nội dung hoặc luồng thao tác.

Hãy ghi lại phạm vi đã thử, môi trường, dữ liệu và kết quả. Nếu phát hiện lỗi có thể tái hiện, cân nhắc chuyển thành automated test ở mức phù hợp để tránh lặp lại thủ công ở các lần sau.

## Những sai lầm khi chọn cách kiểm chứng

### Chạy mọi test cho mọi thay đổi

Điều này có thể kéo dài vòng phản hồi và làm nhóm ngại chạy test. Hãy chọn test nhanh liên quan cho vòng phát triển, sau đó chạy nhóm rộng hơn theo mức rủi ro và chính sách CI.

### Chỉ chạy unit test vì chúng nhanh

Unit test không chứng minh SQL, serialization, transaction hoặc cấu hình tích hợp đúng. Thêm integration/contract test ở ranh giới bị ảnh hưởng.

### Dùng end-to-end test để kiểm tra mọi chi tiết

End-to-end test thường chậm và khó chẩn đoán. Chuyển kiểm tra logic nhỏ xuống unit/component test; giữ end-to-end cho các luồng quan trọng xuyên hệ thống.

### Chọn test theo số lượng thay vì rủi ro

Một thay đổi bảo mật nhỏ có thể cần nhiều kiểm chứng hơn một refactor nội bộ lớn. Đánh giá hậu quả và phạm vi ảnh hưởng, không chỉ nhìn số dòng diff.

### Tối ưu thời gian bằng cách bỏ test flaky mà không điều tra

Tắt test có thể làm pipeline xanh nhưng cũng che mất lỗi thật. Phân loại flaky, tìm nguyên nhân, cô lập hoặc sửa; nếu tạm quarantine, cần chủ sở hữu và thời hạn xử lý.

### Tin tuyệt đối vào test impact analysis

Quan hệ phụ thuộc không đầy đủ có thể làm bỏ sót test. Với thay đổi schema, cấu hình, dependency hoặc cross-cutting, mở rộng phạm vi và chạy full suite ở mốc phù hợp.

### Đếm coverage như bằng chứng chất lượng duy nhất

Coverage chỉ cho biết mã được thực thi. Review assertion, dữ liệu biên và mutation testing có mục tiêu để đánh giá liệu test có phát hiện hành vi sai không.

### Không ghi lại rủi ro còn lại

Nếu không thể chạy sandbox hoặc end-to-end test, cần ghi rõ bằng chứng nào đã có, giới hạn nào còn tồn tại và ai chấp nhận rủi ro trước phát hành.

## Một mẫu quyết định kiểm chứng cho pull request

Có thể dùng một mẫu ngắn trong mô tả pull request hoặc checklist review:

| Câu hỏi | Nội dung cần ghi |
| --- | --- |
| Hành vi thay đổi | Quy tắc hoặc luồng trước/sau |
| Ranh giới bị ảnh hưởng | Domain, database, API, queue, UI, cấu hình hoặc concurrency |
| Rủi ro chính | Dữ liệu sai, quyền sai, mất sự kiện, downtime, trải nghiệm lỗi |
| Test đã chạy | Unit, component, contract, integration, end-to-end hoặc thủ công |
| Test chưa chạy | Lý do, thời điểm chạy bù và người phụ trách nếu cần |
| Kết quả | PASS/FAIL, môi trường và link log nếu có |
| Rủi ro còn lại | Giới hạn kiểm chứng và biện pháp giảm thiểu |

Mẫu này giúp reviewer hiểu vì sao một thay đổi chạy một tập test cụ thể. Không cần điền dài cho mọi diff; với thay đổi nhỏ, một vài câu rõ ràng là đủ. Với thay đổi có rủi ro cao, ghi chi tiết hơn về migration, rollout, rollback và giám sát.

## Lộ trình thực hành

| Giai đoạn | Hoạt động | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Phân loại thay đổi | Chọn các diff mẫu và xác định hành vi, ranh giới, rủi ro | Giải thích được vì sao thay đổi cần mức test khác nhau |
| 2. Chọn tầng kiểm chứng | Lập ma trận unit, integration, contract, end-to-end và review | Mỗi test có mục tiêu bằng chứng rõ |
| 3. Đo chi phí | Ghi thời gian chạy, chẩn đoán, flaky và bảo trì | Biết điểm nghẽn nằm ở đâu thay vì chỉ nhìn tổng thời gian |
| 4. Tối ưu test impact | Chạy test liên quan trong vòng phát triển và suite rộng ở CI | Phản hồi nhanh mà vẫn có kiểm tra hồi quy đủ phạm vi |
| 5. Xử lý thay đổi rủi ro cao | Lập kế hoạch cho migration, security, transaction hoặc concurrency | Có bằng chứng ở đúng ranh giới và rủi ro còn lại được nêu rõ |
| 6. Review định kỳ | Xem test trùng, flaky, assertion yếu và chi phí chẩn đoán | Suite đáng tin, dễ bảo trì và phù hợp với rủi ro |

## Checklist trước khi chấp nhận thay đổi

- Hành vi thay đổi và yêu cầu mong đợi được mô tả rõ.
- Phạm vi ảnh hưởng và các ranh giới bị tác động đã được xác định.
- Mức kiểm chứng được chọn dựa trên hậu quả và khả năng xảy ra lỗi.
- Unit test/TDD bảo vệ quy tắc thuần khi phù hợp.
- Adapter hoặc hợp đồng ngoài có integration/contract test khi thay đổi chạm tới chúng.
- Test dữ liệu biên, lỗi và trạng thái quan trọng đã được cân nhắc.
- Test nhanh liên quan và regression suite theo chính sách đã chạy.
- Test flaky hoặc test bị bỏ qua được giải thích và có kế hoạch xử lý.
- Chi phí chạy và chẩn đoán không vượt quá giá trị mà test cung cấp mà chưa có phương án cải thiện.
- Rủi ro còn lại, giới hạn môi trường và kế hoạch rollback/monitoring được ghi nhận khi cần.

Lựa chọn cách kiểm chứng phù hợp không có nghĩa là giảm kiểm thử để tiết kiệm thời gian; đó là đặt đúng loại bằng chứng ở đúng ranh giới. Unit test và TDD bảo vệ quy tắc nhanh, integration và contract test xác nhận các thành phần phối hợp, còn end-to-end, exploratory testing và giám sát bổ sung bằng chứng cho luồng và môi trường thực tế. Khi cân nhắc chi phí cùng hậu quả của lỗi, nhóm có thể giữ phản hồi nhanh mà vẫn bảo vệ những thay đổi có rủi ro cao bằng mức kiểm chứng tương xứng.
