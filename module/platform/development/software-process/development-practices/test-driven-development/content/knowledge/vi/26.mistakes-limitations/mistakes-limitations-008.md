# Nhầm kiểm thử xanh với yêu cầu đầy đủ hoặc phần mềm không còn lỗi

Một bộ kiểm thử chạy thành công là tín hiệu tốt, nhưng tín hiệu đó chỉ có ý nghĩa trong phạm vi những gì đã được mô tả và thực thi. Nếu test bỏ sót một quy tắc nghiệp vụ, dùng expected sai, không chạy nhánh quan trọng hoặc mô phỏng quá nhiều phụ thuộc, toàn bộ suite vẫn có thể xanh trong khi phần mềm còn lỗi.

Trong Test-Driven Development (TDD), Red–Green–Refactor giúp phát triển hành vi theo từng vòng nhỏ. Test đỏ cho biết một ví dụ cụ thể chưa được đáp ứng; test xanh cho biết implementation hiện tại đáp ứng các assertion đã viết; Refactor giúp cải thiện cấu trúc trong khi giữ các hành vi được bảo vệ. Không bước nào tự chứng minh rằng yêu cầu đã đầy đủ hoặc mọi tình huống thực tế đều đúng.

Bài này phân tích giới hạn của bằng chứng kiểm thử và cách tránh kết luận quá mức từ một suite xanh. Bạn sẽ học cách kiểm tra chất lượng yêu cầu, expected, assertion, coverage và cấu hình chạy test; bổ sung kiểm thử theo rủi ro; đồng thời kết hợp exploratory testing, review, phân tích tĩnh, kiểm thử tích hợp và quan sát production để tăng độ tin cậy.

## 1. Một suite xanh thực sự chứng minh điều gì?

Khi test runner báo thành công, kết luận chính xác là: **các test được phát hiện và thực thi trong lần chạy đó đã hoàn tất mà không có failure được báo cáo**. Kết quả này phụ thuộc vào:

- Những test nào được phát hiện và thực thi.
- Dữ liệu và trạng thái đầu vào của từng test.
- Các assertion được viết.
- Expected được xác định từ đâu.
- Môi trường, cấu hình và phiên bản phụ thuộc.
- Những test bị bỏ qua, vô hiệu hóa hoặc quarantine.
- Phạm vi hệ thống được mô phỏng và phạm vi được chạy thật.

Suite xanh không tự chứng minh rằng:

- Tất cả yêu cầu đã được thu thập và hiểu đúng.
- Mọi trạng thái, giá trị biên và tổ hợp đầu vào đã được kiểm tra.
- Expected trong test phản ánh đúng chính sách nghiệp vụ.
- Database, broker, dịch vụ ngoài và cấu hình production hoạt động như môi trường test.
- Hệ thống an toàn, nhanh, dễ dùng hoặc có khả năng phục hồi.
- Không còn race condition, lỗi bảo mật hoặc lỗi hiếm gặp.
- Tất cả test dự kiến thực sự đã chạy.

Hãy xem kết quả xanh là bằng chứng có giới hạn, không phải chứng nhận tuyệt đối về chất lượng.

## 2. Phân biệt yêu cầu đầy đủ với test đầy đủ

Một test chỉ có thể kiểm tra hành vi đã được mô tả. Nếu yêu cầu thiếu một trường hợp, test suite có thể kiểm tra hoàn hảo phần yêu cầu hiện có nhưng vẫn bỏ sót hành vi người dùng cần.

Ví dụ, yêu cầu ghi: “Đơn hàng từ 500.000 đồng được miễn phí vận chuyển.” Câu này chưa trả lời:

- Mốc 500.000 được tính trước hay sau giảm giá?
- Phí vận chuyển có được tính vào ngưỡng không?
- Đơn hàng bị hủy có còn được áp dụng không?
- Có áp dụng cho mọi khu vực và phương thức giao hàng không?
- Giá trị tiền được làm tròn ở bước nào?
- Đơn hàng hoàn một phần có cần tính lại điều kiện không?

Nếu nhóm chỉ viết test cho 600.000 đồng và 400.000 đồng, suite có thể xanh dù cách xử lý đúng tại ngưỡng chưa được thống nhất.

Trước khi viết test, hãy làm rõ các ví dụ nghiệp vụ và điều kiện biên. Một bảng ví dụ giúp lộ những khoảng trống:

| Trường hợp | Giá trị hàng trước giảm | Giảm giá | Câu hỏi cần chốt |
|---|---:|---:|---|
| Dưới ngưỡng | 490.000 | 0 | Có thu phí không? |
| Đúng ngưỡng | 500.000 | 0 | Có miễn phí không? |
| Trên ngưỡng | 510.000 | 0 | Có miễn phí không? |
| Đạt ngưỡng trước giảm | 520.000 | 30.000 | Tính ngưỡng trước hay sau giảm? |
| Đơn hàng bị hủy | 600.000 | 0 | Có còn tạo yêu cầu giao hàng không? |

ATDD và BDD có thể giúp nhóm thống nhất ví dụ trước khi triển khai. Product owner, chuyên gia nghiệp vụ, kiểm thử viên và lập trình viên cần cùng làm rõ thuật ngữ và kết quả mong đợi. Gherkin hoặc công cụ không thay thế cuộc trao đổi đó.

## 3. Test không thể bảo vệ một yêu cầu mà nhóm chưa biết

Yêu cầu có thể thiếu vì:

- Người dùng mô tả luồng phổ biến mà quên trường hợp ngoại lệ.
- Quy tắc nằm trong tài liệu khác hoặc chỉ được truyền miệng.
- Nhiều bên liên quan hiểu cùng một từ theo nghĩa khác nhau.
- Hệ thống cũ có hành vi ngầm chưa được ghi lại.
- Quy định pháp lý hoặc chính sách thay đổi.
- Điều kiện vận hành chỉ xuất hiện ở quy mô production.

Tạo một ma trận truy vết đơn giản để xem yêu cầu nào có ví dụ, test và bằng chứng tương ứng:

| Yêu cầu hoặc rủi ro | Ví dụ đã thống nhất | Test phù hợp | Bằng chứng bổ sung |
|---|---|---|---|
| Tính phí vận chuyển | Dưới, đúng và trên ngưỡng | Unit/parameterized | Xác nhận nghiệp vụ |
| Email duy nhất | Hai khách hàng cùng email | DB integration | Migration/schema review |
| Thanh toán không lặp | Retry cùng idempotency key | Component/integration | Đối soát nhà cung cấp |
| Phân quyền quản trị | Người dùng thường truy cập endpoint | Security integration | Threat modeling |
| Thời gian phản hồi | p95 dưới mục tiêu | Performance test | Theo dõi production |

Ma trận không cần biến thành tài liệu nặng nề. Mục đích là làm lộ yêu cầu chưa có ví dụ, rủi ro chưa có test hoặc test không đúng tầng.

## 4. Expected trong test cũng có thể sai

Test thường được xem như oracle: nó cho biết kết quả nào đúng. Nhưng expected không tự động đúng chỉ vì được viết trong assertion.

Một test có thể xanh nhưng sai vì:

- Người viết hiểu sai yêu cầu.
- Expected được sao chép từ implementation hiện tại.
- Công thức expected dùng lại cùng thuật toán với production.
- Fixture chứa dữ liệu sai nhưng được xem là chuẩn.
- Golden file được tạo từ phiên bản có bug.
- Test chỉ xác minh một phần kết quả.
- Assertion dùng tolerance hoặc so sánh quá rộng nên che sai lệch.

Ví dụ, nếu production và test cùng dùng một hàm làm tròn sai, hai bên có thể cho cùng kết quả:

~~~java
@Test
void calculatesTax() {
    BigDecimal actual = taxCalculator.calculate(amount);
    BigDecimal expected = LegacyTaxFormula.calculate(amount);

    assertEquals(0, expected.compareTo(actual));
}
~~~

Nếu LegacyTaxFormula có cùng lỗi với TaxCalculator, test vẫn xanh. Expected cần được xác định độc lập, chẳng hạn từ ví dụ đã được chuyên gia nghiệp vụ phê duyệt, bảng tính chuẩn đã xác minh hoặc một phép tính tham chiếu đơn giản.

Với thuật toán phức tạp, có thể dùng nhiều oracle khác nhau: ví dụ cố định, property, implementation tham chiếu độc lập và kiểm tra đối chiếu dữ liệu. Không nên để test chỉ xác nhận implementation đồng ý với chính nó.

## 5. Assertion yếu khiến test xanh dù hành vi sai

Một test có thể thực thi đúng phương thức nhưng assertion không kiểm tra điều quan trọng.

Ví dụ:

~~~java
@Test
void createsOrder() {
    OrderService service = new OrderService(repository);

    service.create(request);

    assertNotNull(request);
}
~~~

Assertion chỉ xác nhận biến request không null. Nó không chứng minh đơn hàng đã được tạo hoặc lưu đúng. Một assertion có ý nghĩa hơn cần kiểm tra kết quả trả về, trạng thái lưu trữ hoặc hợp đồng mà caller quan sát được.

Ví dụ:

~~~java
@Test
void createsOrderForValidRequest() {
    Order result = service.create(validRequest());

    assertAll(
        () -> assertNotNull(result.id()),
        () -> assertEquals(OrderStatus.DRAFT, result.status()),
        () -> assertEquals("customer-42", result.customerId())
    );
}
~~~

Các dấu hiệu assertion yếu:

- Chỉ kiểm tra object đầu vào khác null.
- Chỉ kiểm tra phương thức không ném exception dù kết quả cần được xác minh.
- Dùng assertTrue(true) hoặc assertion không phụ thuộc kết quả thực tế.
- Test gọi method nhưng không xác minh state, output hay side effect thuộc hợp đồng.
- Chỉ kiểm tra một field trong khi hành vi có nhiều hậu điều kiện.
- So sánh chuỗi quá rộng hoặc dùng tolerance không phù hợp.

Hãy đọc assertion và hỏi: nếu implementation bỏ qua công việc chính, test có vẫn xanh không? Nếu có, test chưa chứng minh điều nó tuyên bố.

## 6. Coverage cao không đồng nghĩa với chất lượng cao

Line coverage cho biết dòng nào đã được thực thi. Branch coverage cho biết các nhánh điều kiện nào đã được đi qua. Chúng hữu ích để tìm vùng chưa được chạm tới, nhưng không chứng minh test đã kiểm tra kết quả đúng.

Ví dụ, một test có thể gọi hàm tính phí, đi qua cả nhánh miễn phí và nhánh có phí, nhưng không assertion số tiền trả về. Coverage tăng trong khi lỗi tính toán vẫn lọt.

| Chỉ số | Trả lời được | Không tự trả lời được |
|---|---|---|
| Line coverage | Dòng nào đã được chạy? | Kết quả có được kiểm tra đúng không? |
| Branch coverage | Nhánh nào đã được đi qua? | Assertion có phát hiện nhánh sai không? |
| Method coverage | Phương thức nào đã được gọi? | Hợp đồng phương thức có đúng không? |
| Mutation score | Một số thay đổi giả lập có bị test phát hiện không? | Mọi lỗi thực tế có được phát hiện không? |
| Requirement coverage | Yêu cầu nào có test liên quan? | Yêu cầu có đầy đủ và đúng không? |

100% line coverage không chứng minh phần mềm không còn lỗi. Một test có thể chạy mọi dòng nhưng expected sai, hoặc bỏ qua lỗi ở môi trường tích hợp.

Dùng coverage như bản đồ để đặt câu hỏi, không dùng như mục tiêu duy nhất. Khi một vùng rủi ro cao chưa có test, hãy bổ sung assertion và ví dụ có ý nghĩa thay vì chỉ tăng số dòng được chạy.

## 7. Mutation testing giúp đánh giá assertion, nhưng cũng có giới hạn

Mutation testing tạo những thay đổi nhỏ có chủ đích trong mã, ví dụ đổi toán tử lớn hơn thành lớn hơn hoặc bằng, bỏ một điều kiện hoặc thay một giá trị trả về. Nếu test vẫn xanh, có thể suite chưa phát hiện thay đổi đó.

Mutation score thường được tính:

\[
\text{Mutation score}
=
\frac{\text{Mutant bị test phát hiện}}
{\text{Mutant có thể đánh giá}}
\times 100\%
\]

Một mutant có thể tương đương về hành vi hoặc không thể đánh giá trong môi trường hiện tại, nên cần hiểu cách công cụ phân loại mẫu số.

Mutation testing có ích để tìm test thiếu assertion, nhưng không chứng minh mọi lỗi có thể xảy ra đều được phát hiện. Mutant chỉ đại diện cho một tập thay đổi do công cụ tạo. Nó cũng không xác minh yêu cầu chưa được mô tả hoặc tích hợp production.

Dùng mutation testing có chọn lọc cho logic quan trọng, thuật toán, tính tiền, phân quyền hoặc các module có lịch sử lỗi. Xem mutant sống sót như gợi ý điều tra, không tự động thêm assertion chỉ để tăng điểm.

## 8. Một suite báo xanh có thể chưa chạy đủ test

Kết quả tổng hợp có thể gây hiểu nhầm nếu test bị:

- Đánh dấu Disabled hoặc Ignored.
- Bỏ qua do assumption hoặc điều kiện môi trường.
- Loại khỏi build bằng tag, profile hoặc filter.
- Không được test discovery nhận diện.
- Đưa vào quarantine và không chạy trong pipeline chính.
- Chỉ chạy ở nightly nhưng không chạy ở pull request.
- Bị tắt khi thiếu cấu hình hoặc service.
- Không được thực thi vì build dừng ở bước trước.

Hãy kiểm tra báo cáo test, không chỉ biểu tượng xanh của pipeline. Xem số test được phát hiện, số test chạy, số pass, fail, skipped và aborted.

Ví dụ với JUnit:

~~~java
@Disabled("Tạm thời vô hiệu hóa trong khi điều tra")
@Test
void checksCriticalPaymentBehavior() {
    // Test này không được thực thi.
}
~~~

Nếu test quan trọng bị Disabled lâu dài, suite xanh không bảo vệ hành vi đó. Quarantine cần có lý do, owner, ticket và hạn xử lý. Báo cáo nên cho biết test nào không chạy và vì sao.

## 9. Mock quá nhiều có thể che lỗi tích hợp

Mock giúp cô lập một phụ thuộc để kiểm tra logic của thành phần. Nhưng mock chỉ phản ánh hành vi mà test đã cấu hình. Nó không chứng minh hệ thống thật có cùng hành vi.

Ví dụ, mock repository trả về một Customer hợp lệ không kiểm tra:

- SQL query có đúng không.
- Migration có tạo cột và constraint không.
- ORM có ánh xạ enum đúng không.
- Transaction có commit không.
- Lazy relationship có hoạt động trong transaction thật không.

Mock HTTP client cũng không chứng minh endpoint ngoài chấp nhận payload, xác thực hoặc header đúng.

Một chiến lược cân bằng:

- Unit test dùng đối tượng thật cho logic thuần.
- Stub/fake cho phụ thuộc cần kiểm soát.
- Integration test cho database, broker và adapter.
- Contract test cho giao thức giữa producer và consumer.
- End-to-end test chọn lọc cho hành trình quan trọng.

Không cần mọi test đều gọi hệ thống thật. Nhưng các ranh giới có rủi ro phải được xác minh ở tầng có thể quan sát được hành vi thực.

## 10. Test trong môi trường khác production có thể bỏ sót lỗi

Local và CI có thể khác production ở:

- Database engine, phiên bản và collation.
- Timezone, locale và định dạng ngày.
- Hệ điều hành, filesystem và quyền truy cập.
- JDK, runtime và thư viện.
- Cấu hình transaction, connection pool và cache.
- Biến môi trường, feature flag và secret.
- Broker, retry policy và network timeout.
- Số CPU, bộ nhớ và tải đồng thời.

Ví dụ, H2 có thể chấp nhận hoặc xử lý một biểu thức SQL khác PostgreSQL. Test xanh trên H2 không chứng minh migration production chạy đúng trên PostgreSQL.

Với constraint, SQL dialect hoặc locking quan trọng, hãy chạy integration test trên engine tương ứng production, thường qua Testcontainers hoặc môi trường kiểm thử được quản lý. Với cấu hình triển khai, cần kiểm tra manifest, secrets và startup health trong pipeline phù hợp.

## 11. Test chức năng không chứng minh các thuộc tính phi chức năng

Một chức năng có thể trả kết quả đúng nhưng vẫn không đáp ứng yêu cầu vận hành.

| Thuộc tính | Ví dụ rủi ro | Cách đánh giá |
|---|---|---|
| Hiệu năng | API đúng nhưng p95 quá cao | Load/stress test, profiling |
| Khả năng mở rộng | Tải tăng làm queue ùn tắc | Soak test, capacity test |
| Bảo mật | Người dùng không có quyền vẫn đọc dữ liệu | Security test, threat modeling |
| Khả năng truy cập | Luồng dùng được bằng chuột nhưng không dùng được bằng bàn phím | Accessibility audit và test |
| Khả năng phục hồi | Service chết làm mất tác vụ | Fault injection, recovery test |
| Tính sẵn sàng | Một dependency lỗi làm toàn hệ thống ngừng | Resilience test, failover |
| Khả năng quan sát | Lỗi xảy ra nhưng không có trace/log hữu ích | Telemetry review, incident exercise |
| Tính tương thích | Client cũ không hoạt động sau deploy | Contract và compatibility test |

Không nên kỳ vọng một bộ unit test chức năng trả lời tất cả câu hỏi này. Hãy biến các yêu cầu phi chức năng thành mục tiêu đo được và kiểm tra bằng công cụ phù hợp.

## 12. Kiểm thử bảo mật cần mô hình đe dọa riêng

Một suite xanh có thể bỏ sót:

- Quyền truy cập sai giữa hai tenant.
- IDOR: thay ID trong URL để đọc tài nguyên người khác.
- Injection qua query, template hoặc command.
- Lộ thông tin nhạy cảm trong log hoặc response.
- Token hết hạn nhưng vẫn được chấp nhận.
- CORS hoặc cookie cấu hình sai.
- Secret bị ghi vào artifact.
- Race trong kiểm tra quyền và cập nhật dữ liệu.

Kiểm tra một endpoint trả 200 cho người dùng hợp lệ chưa đủ. Cần test các vai trò không hợp lệ, resource thuộc người khác, token hết hạn và các đường truy cập thay thế.

Kết hợp security test tự động với threat modeling, review quyền truy cập, dependency scanning và kiểm thử chuyên sâu khi rủi ro cao. Không dùng coverage hoặc số lượng test làm đại diện cho mức an toàn.

## 13. Test tuần tự không chứng minh an toàn đồng thời

Một bộ test có thể luôn chạy tuần tự và xanh, trong khi production có nhiều request hoặc worker cùng cập nhật dữ liệu.

Ví dụ, hai giao dịch cùng đọc số lượng tồn kho là 1 rồi đều giữ một sản phẩm. Unit test tuần tự không tái hiện tình huống cả hai cùng vượt qua kiểm tra trước khi ghi.

Cần xác định invariant dưới cạnh tranh và kiểm tra bằng cơ chế phù hợp:

- Optimistic locking hoặc version column.
- Transaction isolation.
- Conditional update.
- Unique constraint hoặc idempotency key.
- Barrier/latch để tạo thứ tự xen kẽ xác định.
- Integration test với database thật.

Với xử lý bất đồng bộ, kiểm tra callback đến sai thứ tự, timeout, retry, duplicate message và cancellation. Không dùng Thread.sleep để giả lập race. Hãy điều khiển Future, scheduler hoặc synchronization primitive.

## 14. Dữ liệu test ít có thể bỏ sót tương tác hiếm

Một vài fixture cố định giúp test dễ đọc nhưng có thể không bao phủ đủ tổ hợp. Property-based testing, fuzzing và combinatorial testing có thể bổ sung dữ liệu rộng hơn.

Ví dụ:

- Property: tổng đơn hàng không âm khi mọi dòng có giá không âm.
- Property: sắp xếp lại dòng hàng không đổi tổng.
- Fuzzing: parser không crash với chuỗi byte bất kỳ trong giới hạn.
- Pairwise: mỗi cặp trạng thái thanh toán và loại khách hàng được kiểm tra ít nhất một lần.
- Boundary: kiểm tra ngay dưới, đúng tại và ngay trên giới hạn.

Các kỹ thuật này vẫn có giới hạn. Generator có thể không tạo đúng cấu trúc gây lỗi; fuzzing không chứng minh mọi input đã được thử; pairwise không bao phủ mọi tương tác ba chiều. Khi failure xuất hiện, lưu seed và counterexample, thu nhỏ đầu vào và thêm regression test tường minh.

## 15. Exploratory testing tìm những câu hỏi chưa được viết thành test

Automated test thực thi các kịch bản đã được mô tả. Exploratory testing cho phép người kiểm thử học hệ thống, đặt giả thuyết và thử những luồng chưa được dự đoán.

Nó đặc biệt hữu ích khi:

- Yêu cầu còn mơ hồ.
- UI có nhiều trạng thái và cách thao tác.
- Người dùng có thể thực hiện chuỗi hành động bất thường.
- Có tương tác giữa nhiều tính năng.
- Hành vi thực tế phụ thuộc dữ liệu hoặc ngữ cảnh.
- Cần đánh giá usability và khả năng hiểu thông báo.

Exploratory testing không thay thế regression suite. Khi phát hiện lỗi, hãy ghi lại điều kiện, xác nhận expected, tạo test tự động ở tầng phù hợp và giữ lại test đó. Nhờ vậy, phát hiện thủ công trở thành bảo vệ lâu dài.

## 16. Kết hợp các phương pháp bảo đảm chất lượng

Không có một công cụ nào thay thế mọi phương pháp khác:

| Phương pháp | Bằng chứng chính | Giới hạn |
|---|---|---|
| Unit test | Quy tắc nhỏ hoạt động với ví dụ cụ thể | Không xác minh tích hợp thật |
| Integration test | Các thành phần và hạ tầng phối hợp | Chỉ bao phủ cấu hình và trường hợp đã chạy |
| Contract test | Producer/consumer tương thích theo hợp đồng | Không chứng minh mọi luồng runtime |
| E2E test | Hành trình người dùng quan trọng | Chậm, khó chẩn đoán và vẫn chỉ là mẫu |
| Exploratory testing | Phát hiện hành vi chưa được nghĩ đến | Không tự động lặp lại nếu không ghi nhận |
| Static analysis | Một số lỗi cấu trúc, kiểu và quy tắc | Không hiểu đầy đủ ý nghĩa nghiệp vụ |
| Code review | Lý do thiết kế, tính dễ hiểu và rủi ro | Phụ thuộc năng lực và bối cảnh reviewer |
| Mutation testing | Test có phát hiện một số thay đổi sai không | Mutant chỉ đại diện một tập lỗi |
| Performance/security testing | Một số thuộc tính phi chức năng | Cần mô hình tải và mối đe dọa phù hợp |
| Production monitoring | Hành vi thật sau triển khai | Phát hiện sau khi hệ thống đã chạy, cần bảo vệ người dùng |

Mục tiêu là tạo nhiều lớp bằng chứng bổ sung cho nhau. Một lỗi có thể lọt qua unit test nhưng bị integration test phát hiện; một hành vi chưa được nghĩ đến có thể được exploratory testing phát hiện; telemetry có thể chỉ ra vấn đề chỉ xuất hiện dưới tải thật.

## 17. Ví dụ tổng hợp: suite xanh nhưng tính phí sai ở ranh giới

Giả sử ứng dụng tính phí theo trọng lượng:

- Từ 0 đến 1 kg: 20.000 đồng.
- Trên 1 kg đến 5 kg: 35.000 đồng.
- Trên 5 kg: 50.000 đồng.

Suite hiện tại chỉ kiểm tra 0,5 kg và 3 kg. Cả hai test đều xanh. Tuy nhiên, yêu cầu chưa nói rõ 1 kg thuộc bậc nào và trọng lượng được làm tròn trước hay sau khi chọn bậc.

Một nhóm có thể vô tình triển khai:

~~~java
if (weight <= 1.0) {
    return 20_000;
}
if (weight < 5.0) {
    return 35_000;
}
return 50_000;
~~~

Nếu expected tại 5 kg là bậc 35.000 nhưng implementation trả 50.000, test hiện tại không phát hiện vì chưa có ví dụ đúng tại biên.

Cách xử lý:

1. Xác nhận với nghiệp vụ cách xử lý chính xác tại 1 kg và 5 kg.
2. Làm rõ đơn vị, precision và quy tắc làm tròn.
3. Viết test cho 0, 1, ngay trên 1, ngay dưới 5, đúng 5 và ngay trên 5.
4. Bổ sung property hoặc bảng dữ liệu cho miền trọng lượng.
5. Kiểm tra API nhận đơn vị nào và chuyển đổi đơn vị ra sao.
6. Nếu tính phí ở nhiều service, thêm contract/integration test.
7. Theo dõi dữ liệu production để phát hiện phân bố hoặc đầu vào bất thường.

Test mới có thể xanh sau khi implementation đúng. Nhưng kết luận vẫn chỉ là các trường hợp đã mô tả được bảo vệ; nếu quy định vận chuyển thay đổi, yêu cầu và test cần được cập nhật.

## 18. Đọc kết quả CI một cách chính xác

Khi xem pipeline, hãy kiểm tra nhiều hơn trạng thái cuối:

- Bao nhiêu test được phát hiện?
- Bao nhiêu test thực sự chạy?
- Bao nhiêu test bị skipped, aborted hoặc disabled?
- Có test nào được retry không?
- Có job integration, contract, security hoặc performance bị bỏ qua không?
- Test có chạy trên đúng JDK, database và profile không?
- Artifact báo cáo có đầy đủ không?
- Có cảnh báo coverage hoặc mutation bị hạ thấp không?

Một báo cáo “build successful” có thể chỉ nói compile và một tập test chọn lọc đã đạt. Hãy biết pipeline đang chạy nhóm test nào và các nhóm nào được thực hiện ở lịch khác.

Không nên gọi suite là “hoàn toàn xanh” nếu test rủi ro cao đang bị bỏ qua hoặc quarantine. Ghi rõ giới hạn trong pull request và báo cáo phát hành.

## 19. Dùng TDD mà không biến test thành đặc tả toàn bộ thế giới

TDD dẫn dắt thiết kế bằng các ví dụ nhỏ. Mỗi vòng cần:

1. Chọn một hành vi có ý nghĩa.
2. Viết test với expected đã được xác minh.
3. Chạy test và quan sát Red vì hành vi chưa được đáp ứng.
4. Viết mã tối thiểu để đạt Green.
5. Refactor và chạy lại các test liên quan.

Sau nhiều vòng, suite tạo thành một tập hợp bằng chứng về các hành vi đã được xác định. Nhưng nhóm vẫn cần xem xét các câu hỏi nằm ngoài những ví dụ hiện có:

- Có yêu cầu nào chưa được làm rõ?
- Có trường hợp biên nào chưa được mô tả?
- Có ranh giới tích hợp nào chỉ được mock?
- Có thuộc tính phi chức năng nào chưa đo?
- Có test nào không còn chạy hoặc không còn đại diện cho hành vi hiện tại?
- Có rủi ro mới do kiến trúc, tải hoặc môi trường thay đổi?

TDD không phải lời hứa rằng mọi lỗi sẽ bị test phát hiện. Nó là cách phát triển có phản hồi nhanh, giúp nhóm biến hiểu biết hiện tại thành kiểm thử thực thi được và cập nhật hiểu biết đó khi phát hiện điều mới.

## 20. Các kết luận sai cần tránh

**“100% coverage nghĩa là không còn bug.”** Coverage chỉ mô tả mức thực thi theo công cụ. Hãy kiểm tra assertion, expected, mutation và rủi ro chưa được bảo vệ.

**“Tất cả test đều xanh nên yêu cầu đã đầy đủ.”** Test không thể xác minh điều chưa được mô tả. Hãy làm rõ ví dụ với người có thẩm quyền nghiệp vụ.

**“Mock test pass nên dịch vụ ngoài hoạt động.”** Mock chỉ xác minh cấu hình của test. Cần contract hoặc integration test cho adapter thật.

**“CI xanh nghĩa là mọi test đều chạy.”** Test có thể bị filter, skipped hoặc disabled. Kiểm tra số lượng và báo cáo discovery.

**“Test không flaky nên hệ thống deterministic.”** Test có thể chưa tạo đúng lịch thực thi gây race. Kiểm tra đồng thời và bất đồng bộ ở điều kiện phù hợp.

**“Không có lỗi được báo cáo nghĩa là không có lỗi.”** Có thể lỗi chưa được kích hoạt hoặc chưa được quan sát. Kết hợp monitoring, logging, tracing và quy trình incident.

**“Thêm thật nhiều test sẽ giải quyết mọi khoảng trống.”** Test trùng lặp hoặc assertion yếu có thể làm suite chậm mà không tăng bảo vệ. Ưu tiên test theo rủi ro và chất lượng bằng chứng.

**“Exploratory testing không cần thiết khi đã tự động hóa.”** Người kiểm thử có thể phát hiện câu hỏi và luồng chưa được mô hình hóa. Chuyển phát hiện có giá trị thành regression test.

## 21. Quy trình đánh giá mức độ tin cậy sau khi suite xanh

Sau một thay đổi quan trọng, có thể dùng quy trình ngắn:

1. **Xác nhận phạm vi:** biết rõ nhóm test nào đã chạy và nhóm nào chưa chạy.
2. **Kiểm tra yêu cầu:** xác nhận expected và các trường hợp biên với nguồn có thẩm quyền.
3. **Đánh giá assertion:** nếu implementation bỏ qua hành vi chính, test có thất bại không?
4. **Xem coverage:** vùng nào chưa được thực thi hoặc chưa có nhánh đại diện?
5. **Xem mutation chọn lọc:** các thay đổi sai phổ biến có bị phát hiện không?
6. **Kiểm tra ranh giới:** database, broker, API và cấu hình thật có test phù hợp không?
7. **Đánh giá phi chức năng:** hiệu năng, bảo mật, accessibility và phục hồi đã có bằng chứng chưa?
8. **Thử nghiệm khám phá:** có luồng bất thường hoặc giả thuyết mới cần kiểm tra không?
9. **Xem telemetry/rủi ro production:** có thay đổi nào khiến giả định cũ không còn đúng?
10. **Ghi giới hạn còn lại:** nêu rõ điều chưa được kiểm tra và kế hoạch giảm rủi ro.

Không phải mọi thay đổi nhỏ đều cần tất cả các bước. Chọn phạm vi theo mức ảnh hưởng, lịch sử lỗi và hậu quả nếu hành vi sai.

## 22. Checklist tránh kết luận quá mức từ suite xanh

Trước khi tuyên bố một thay đổi đã được kiểm tra đầy đủ trong phạm vi dự kiến, hãy hỏi:

- [ ] Test nào đã thực sự được phát hiện và thực thi?
- [ ] Có test bị disabled, skipped, aborted, quarantined hoặc filter không?
- [ ] Expected có nguồn độc lập và được xác nhận không?
- [ ] Assertion có thất bại nếu hành vi chính bị bỏ qua không?
- [ ] Các trường hợp biên và trạng thái lỗi quan trọng đã được mô tả chưa?
- [ ] Có yêu cầu hoặc giả định nghiệp vụ chưa được làm rõ không?
- [ ] Coverage được dùng như công cụ tìm khoảng trống, không phải bằng chứng tuyệt đối?
- [ ] Mutation testing hoặc review assertion có được dùng cho logic rủi ro cao không?
- [ ] Mock có che mất database, broker hoặc API thật không?
- [ ] Môi trường test có tương đồng với production ở các điểm quan trọng không?
- [ ] Tính đồng thời, timeout, retry và duplicate đã được kiểm tra khi có liên quan?
- [ ] Bảo mật, hiệu năng, accessibility và phục hồi có tiêu chí riêng không?
- [ ] Exploratory testing hoặc review đã tìm kiếm các câu hỏi chưa được tự động hóa chưa?
- [ ] Telemetry và kế hoạch phản ứng production có đủ để phát hiện vấn đề còn sót không?
- [ ] Các giới hạn chưa kiểm tra được ghi nhận rõ ràng?

Một suite xanh là một mốc phản hồi quan trọng trong TDD, nhưng không phải bằng chứng rằng yêu cầu đã hoàn chỉnh hoặc phần mềm không còn lỗi. Giá trị của nó phụ thuộc vào chất lượng yêu cầu, expected, assertion, phạm vi test và môi trường thực thi. Hãy kết hợp test tự động với kiểm tra tích hợp, đánh giá phi chức năng, exploratory testing, review và quan sát production. Khi phát hiện một khoảng trống, biến nó thành ví dụ hoặc invariant được kiểm thử ở tầng phù hợp. Nhờ vậy, mỗi vòng Red–Green–Refactor mở rộng bằng chứng về hành vi đúng mà không tạo ra sự tự tin vượt quá những gì suite thực sự chứng minh.

