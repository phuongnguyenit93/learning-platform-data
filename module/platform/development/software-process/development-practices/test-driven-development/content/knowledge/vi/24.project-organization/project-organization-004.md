# Thiết kế các bước kiểm tra để nhận phản hồi sớm

Trong Test-Driven Development (TDD), lập trình viên cần biết nhanh khi một thay đổi làm sai hành vi đã mô tả bằng test. Nếu phải chờ toàn bộ bộ kiểm thử, dựng nhiều dịch vụ hoặc đợi pipeline dài mới nhận được kết quả, vòng Red–Green–Refactor sẽ chậm và nhóm dễ trì hoãn việc chạy test. Ngược lại, nếu chỉ chạy một vài unit test mà bỏ qua kiểm tra tích hợp, lỗi ở ranh giới có thể đi xa đến giai đoạn phát hành mới được phát hiện.

Một quy trình kiểm tra tốt tổ chức các bước theo thời gian phản hồi, phạm vi và rủi ro. Những kiểm tra nhanh, có tính xác định chạy sớm và thường xuyên; các kiểm tra cần hạ tầng hoặc nhiều thời gian chạy ở giai đoạn phù hợp sau đó. Mỗi bước cần có mục tiêu rõ ràng, kết quả dễ hiểu và quy tắc quyết định có thể hành động. Mục tiêu là phát hiện lỗi gần thời điểm tạo ra lỗi, để người sửa vẫn còn ngữ cảnh về thay đổi vừa thực hiện.

## 1. Phản hồi sớm có ý nghĩa gì?

Phản hồi sớm là kết quả kiểm tra đến đủ nhanh để người phát triển hiểu thay đổi nào gây ra vấn đề và sửa khi ngữ cảnh còn rõ. “Sớm” không chỉ là chạy test nhanh; còn là chọn đúng test, đưa thông tin lỗi đến đúng người và không bắt người phát triển chờ các kiểm tra không liên quan.

Một bước kiểm tra hữu ích cần trả lời được:

- **Mục tiêu:** kiểm tra quy tắc, thành phần hoặc ranh giới nào?
- **Thời điểm:** chạy khi lưu mã, trước commit, trên pull request, sau merge hay trước phát hành?
- **Phạm vi:** chạy test của thay đổi, một module hay toàn hệ thống?
- **Phụ thuộc:** cần database, broker, container, sandbox hoặc dữ liệu đặc biệt nào?
- **Kết quả:** điều kiện nào làm bước kiểm tra pass hoặc fail?
- **Chủ sở hữu:** ai xử lý khi kiểm tra thất bại hoặc môi trường không sẵn sàng?

Một pipeline chỉ có nhiều bước không tự động tạo phản hồi tốt. Nếu mọi bước chạy tuần tự dù không phụ thuộc nhau, kết quả có thể đến chậm. Nếu các bước chạy song song nhưng báo lỗi khó hiểu hoặc thiếu log, người phát triển vẫn mất nhiều thời gian điều tra.

## 2. Phân biệt loại kiểm tra và giai đoạn chạy

Loại kiểm tra mô tả điều đang được xác minh; giai đoạn chạy mô tả khi nào và ở đâu kiểm tra đó được thực hiện. Hai khái niệm này liên quan nhưng không giống nhau.

| Loại kiểm tra | Mục tiêu | Đặc điểm phản hồi |
|---|---|---|
| Formatting và static analysis | Phát hiện lỗi định dạng, quy tắc mã, một số lỗi kiểu và cấu trúc | Rất nhanh, thường không cần chạy ứng dụng |
| Compile/build | Xác nhận mã biên dịch và phụ thuộc được phân giải | Nhanh hoặc trung bình, phát hiện lỗi cú pháp và cấu hình build |
| Unit test | Xác minh hàm, lớp hoặc quy tắc nhỏ | Nhanh, cô lập bằng đối tượng thật trong bộ nhớ và test double khi cần |
| Component test | Xác minh một thành phần cùng các cộng tác viên gần nó | Phạm vi rộng hơn unit test nhưng vẫn có thể chạy cục bộ |
| Contract test | Xác minh consumer và provider tuân thủ hợp đồng giao tiếp | Tập trung vào một ranh giới, thường nhẹ hơn kiểm thử toàn hệ thống |
| Integration test | Xác minh các thành phần hoặc adapter kết nối thật | Cần database, broker, filesystem hoặc dịch vụ kiểm thử |
| API/acceptance test | Xác minh hành vi theo use case và tiêu chí chấp nhận | Có thể đi qua nhiều lớp, gần góc nhìn consumer hơn |
| End-to-end test | Xác minh luồng người dùng qua hệ thống gần hoàn chỉnh | Có phạm vi lớn, thường chậm và nhạy với môi trường |
| Performance/load test | Đo độ trễ, thông lượng và hành vi dưới tải | Cần dữ liệu, môi trường và cách đo được kiểm soát |
| Security/dependency scan | Tìm lỗ hổng, cấu hình yếu hoặc phụ thuộc có rủi ro | Có thể chạy nhanh ở mỗi PR hoặc sâu hơn theo lịch/phát hành |

Không phải dự án nào cũng cần tất cả loại kiểm tra ở mọi lần commit. Hãy chọn theo rủi ro và đặt chúng vào giai đoạn đem lại bằng chứng hữu ích với thời gian chờ hợp lý.

## 3. Thiết kế các vòng phản hồi theo từng giai đoạn

Một cách tổ chức thực tế là chia quy trình thành các vòng tăng dần về phạm vi:

```mermaid
flowchart TD
    A[Chỉnh sửa mã và test] --> B[Inner loop: format, compile, unit test]
    B -->|Pass| C[Trước commit: test liên quan và kiểm tra nhanh]
    B -->|Fail| A
    C -->|Pass| D[Pull request: build sạch, component, contract, integration]
    C -->|Fail| A
    D -->|Pass| E[Merge: bộ test chính và kiểm tra tích hợp]
    D -->|Fail| A
    E --> F[Theo lịch hoặc trước phát hành: E2E, tải, bảo mật, migration]
    F -->|Đạt tiêu chí| G[Phát hành]
    F -->|Không đạt| H[Điều tra và sửa lỗi]
    H --> A
```

Các giai đoạn thường có trách nhiệm như sau:

| Giai đoạn | Kiểm tra nên ưu tiên | Mục đích |
|---|---|---|
| Trong lúc phát triển (inner loop) | Test vừa viết, unit test liên quan, format và compile | Giữ vòng TDD ngắn và phát hiện lỗi ngay tại chỗ |
| Trước commit | Unit test của module bị ảnh hưởng, static analysis nhanh, kiểm tra diff | Ngăn lỗi rõ ràng đi vào lịch sử commit |
| Pull request | Build sạch, unit/component suite, contract và integration test cần thiết, review | Đánh giá thay đổi trong môi trường CI nhất quán |
| Sau merge | Bộ kiểm thử chính, integration test rộng hơn, xác minh artifact | Phát hiện vấn đề do tích hợp nhiều thay đổi |
| Theo lịch hoặc trước phát hành | E2E, performance, security, migration/backup-restore và smoke test | Kiểm tra rủi ro cần môi trường hoặc thời gian lớn |

Đây là khung tham khảo. Nếu một thay đổi chạm đến luồng thanh toán hoặc quyền truy cập, một số integration hoặc security test có thể cần chạy ngay trên pull request. Nếu thay đổi chỉ sửa một hàm thuần túy, không cần dựng cả hệ thống để có phản hồi đầu tiên.

## 4. Tối ưu vòng lặp TDD tại máy lập trình viên

Vòng phản hồi nhanh nhất là vòng mà lập trình viên chạy liên tục trong khi viết test và mã. Với một thay đổi nhỏ, thứ tự hợp lý thường là:

1. Viết một test mô tả hành vi chưa có.
2. Chạy riêng test đó và xác nhận thất bại vì đúng lý do (Red).
3. Viết mã tối thiểu để test thành công (Green).
4. Chạy lại test vừa viết và các test unit gần nó.
5. Refactor mã và test, sau đó chạy lại nhóm unit liên quan.
6. Trước khi commit, chạy nhóm kiểm tra nhanh rộng hơn để phát hiện tác động lân cận.

JUnit 5 hỗ trợ phân loại test bằng `@Tag`, giúp chọn nhóm phù hợp trong IDE hoặc build tool:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    @Tag("unit")
    void grantsFreeShippingAtMemberThreshold() {
        // Arrange: tạo policy và đầu vào biên.
        // Act: tính điều kiện miễn phí vận chuyển.
        // Assert: xác nhận kết quả theo quy tắc.
    }
}

class SqlOrderRepositoryIT {
    @Test
    @Tag("integration")
    @Tag("database")
    void persistsOrderAndReadsItBack() {
        // Kiểm tra adapter với database kiểm thử.
    }
}
```

Tag chỉ là nhãn phân loại; build tool cần được cấu hình để chọn hoặc loại test theo tag. Đừng giả định gắn `@Tag("unit")` tự động khiến một test được chạy trong mọi lệnh build.

Khi đang ở inner loop, ưu tiên chạy test vừa viết hoặc test của component bị ảnh hưởng. Sau đó chạy toàn bộ unit suite trước commit hoặc trong CI. Nếu suite nhỏ, chạy toàn bộ unit test mỗi lần thay đổi thường đơn giản và đáng tin cậy hơn duy trì một cơ chế chọn test quá phức tạp.

## 5. Chọn phạm vi kiểm tra dựa trên thay đổi

Chọn test liên quan giúp phản hồi nhanh, nhưng chọn thiếu có thể bỏ qua tác động dây chuyền. Có thể dùng bản đồ phụ thuộc giữa module, package và test để xác định phạm vi ban đầu:

- Thay đổi một lớp thuần túy: chạy test lớp đó và test của package liên quan.
- Thay đổi quy tắc miền được nhiều use case sử dụng: chạy test của quy tắc, các use case tiêu thụ và test biên.
- Thay đổi interface hoặc event schema: chạy test consumer/provider, contract test và test tương thích dữ liệu.
- Thay đổi repository, SQL hoặc migration: chạy unit test của service, repository contract test và integration test với DBMS tương ứng.
- Thay đổi cấu hình, dependency injection hoặc wiring: chạy test khởi động/component và smoke test thích hợp.
- Thay đổi bảo mật, xác thực hoặc phân quyền: chạy các test quyền truy cập liên quan và kiểm tra security chuyên biệt.

Test selection theo tác động là cách rút ngắn phản hồi, không phải lý do bỏ bộ test chính. CI vẫn nên có một bước chạy suite đủ rộng trước khi merge hoặc phát hành theo chính sách của dự án. Khi không chắc phạm vi ảnh hưởng, chọn nhóm rộng hơn.

## 6. Xây dựng cổng kiểm tra (quality gates) rõ ràng

Quality gate là điều kiện để một thay đổi được chuyển sang giai đoạn tiếp theo. Một gate tốt phải có tiêu chí đo được và hành động rõ khi không đạt.

Ví dụ:

| Gate | Điều kiện đạt | Khi không đạt |
|---|---|---|
| Local/commit | Mã format đúng, compile thành công, test nhanh pass | Sửa tại máy trước khi commit |
| Pull request | Build sạch, test bắt buộc pass, không có lỗi phân tích mức chặn | Giữ PR chưa merge, hiển thị log và test thất bại |
| Merge | Bộ test chính pass và artifact được tạo đúng | Dừng tích hợp hoặc tạo cảnh báo cần xử lý ngay |
| Release candidate | E2E/smoke, migration, security và hiệu năng theo tiêu chí đã định | Không phát hành cho đến khi rủi ro được xử lý hoặc có quyết định ngoại lệ được ghi nhận |

Không nên đặt gate theo cảm tính như “test trông có vẻ ổn”. Hãy nêu rõ test suite nào là bắt buộc, phiên bản artifact nào được kiểm tra và kết quả nào được xem là pass. Nếu một kiểm tra không thể chạy vì môi trường lỗi, trạng thái nên là blocked/infrastructure failure, không được đánh đồng với pass.

## 7. Chạy song song và fail-fast đúng chỗ

Các kiểm tra độc lập có thể chạy song song để giảm thời gian tổng. Ví dụ, static analysis, unit test của các module độc lập và kiểm tra license có thể chạy đồng thời sau khi build đầu vào sẵn sàng.

Tuy nhiên, song song không phải lúc nào cũng nhanh hơn:

- Các test dùng chung database hoặc tài nguyên có thể tranh chấp và gây flaky.
- Khởi tạo nhiều container đồng thời có thể làm CI thiếu CPU/RAM và kéo dài toàn bộ job.
- Nếu bước sau phụ thuộc artifact của bước trước, phải giữ thứ tự phụ thuộc rõ ràng.
- Quá nhiều job nhỏ làm tăng thời gian khởi động, tải log và độ phức tạp điều phối.

Hãy chạy sớm các kiểm tra rẻ và có khả năng phát hiện lỗi cao. Nếu compile thất bại, không cần tiếp tục test tích hợp phụ thuộc vào artifact chưa được tạo. Nếu các unit test độc lập, có thể chia theo module và chạy song song. Khi một bước thất bại, giữ log và báo cáo của các bước khác đủ để chẩn đoán, nhưng không tiếp tục các bước tốn kém mà chắc chắn không còn ý nghĩa.

## 8. Đặt mục tiêu thời gian phản hồi

Mỗi nhóm kiểm tra nên có mục tiêu thời gian phù hợp với cách sử dụng. Ví dụ tham khảo cho một dự án Java có quy mô vừa:

| Nhóm | Mục tiêu tham khảo | Cách sử dụng |
|---|---:|---|
| Một test hoặc nhóm test nhỏ | Vài giây | Chạy liên tục trong Red–Green–Refactor |
| Unit suite | Vài giây đến khoảng một phút | Chạy trước commit và trên mọi PR |
| Component/contract test | Vài giây đến vài phút | Chạy theo module hoặc trên PR tùy phụ thuộc |
| Integration test | Vài phút | Chạy trên PR cho ranh giới quan trọng hoặc sau merge |
| E2E/performance/security chuyên sâu | Vài phút đến lâu hơn | Chạy theo phạm vi rủi ro, lịch hoặc trước phát hành |

Các con số chỉ là điểm bắt đầu, không phải chuẩn áp dụng cho mọi dự án. Hãy đo thời gian thực tế, đặc biệt là p50 và p95, vì một test suite có thời gian trung bình thấp nhưng thỉnh thoảng mất rất lâu vẫn làm trải nghiệm phát triển kém.

Theo dõi thêm:

- Thời gian từ lúc lưu thay đổi đến kết quả test đầu tiên.
- Thời gian CI trả kết quả bắt buộc cho pull request.
- Tỷ lệ test flaky và số lần chạy lại.
- Thời gian trung bình để xác định nguyên nhân một lần fail.
- Tỷ lệ lỗi được phát hiện ở local/PR so với sau merge hoặc sau phát hành.
- Thời gian dựng và dọn môi trường tích hợp.

Không tối ưu chỉ số thời gian bằng cách bỏ test quan trọng. Mục tiêu là giảm thời gian chờ không cần thiết và giữ bằng chứng phù hợp với rủi ro.

## 9. Quản lý test chập chờn và lỗi hạ tầng

Test flaky là test có thể pass hoặc fail khi mã và điều kiện đầu vào không đổi. Nó làm giảm niềm tin vào pipeline; nhóm dần quen với việc chạy lại test hoặc bỏ qua cảnh báo.

Khi test flaky:

1. Ghi nhận test, môi trường, seed dữ liệu và log liên quan.
2. Phân biệt lỗi sản phẩm, lỗi đồng bộ, phụ thuộc dữ liệu dùng chung và lỗi hạ tầng.
3. Tái hiện bằng test cô lập hoặc công cụ lặp có kiểm soát.
4. Sửa nguyên nhân gốc như race condition, sleep cố định, thứ tự test, đồng hồ thực hoặc phụ thuộc dịch vụ ngoài.
5. Chỉ quarantine tạm thời khi có người phụ trách, issue theo dõi và thời hạn xử lý; không âm thầm loại test khỏi gate.

Nếu database container không khởi động được, đó là lỗi môi trường kiểm thử chứ không chứng minh logic nghiệp vụ sai. Pipeline cần phân biệt `failed` với `blocked` hoặc `infrastructure error`, đồng thời giữ lại log để người phụ trách xử lý.

## 10. Ví dụ: thay đổi quy tắc miễn phí vận chuyển

Giả sử yêu cầu mới là thành viên được miễn phí vận chuyển nội địa từ 300.000 đồng, còn khách vãng lai giữ ngưỡng 500.000 đồng. Quy trình phản hồi có thể được thiết kế như sau:

| Giai đoạn | Kiểm tra cụ thể | Lý do chạy ở đây |
|---|---|---|
| Inner loop | Test JUnit cho thành viên tại 300.000, dưới ngưỡng và khách vãng lai tại 500.000 | Xác nhận nhanh quy tắc mới và hồi quy gần nhất |
| Trước commit | Toàn bộ unit test của package pricing/shipping, format và static analysis | Tìm ảnh hưởng đến quy tắc giá liên quan |
| Pull request | Unit suite, component test của checkout, contract test nếu policy được cung cấp qua API | Xác nhận use case và hợp đồng consumer |
| Integration | Test cấu hình nạp ngưỡng, persistence nếu chính sách được lưu trong DB | Xác nhận chuyển đổi và wiring thật |
| Trước phát hành | Smoke/acceptance test cho giỏ hàng và checkout | Xác nhận luồng khách hàng cuối cùng |

Nếu ngưỡng được truyền trực tiếp vào một policy thuần túy, không cần dựng database ở inner loop. Nếu thay đổi có migration hoặc cấu hình mới, integration test cần chạy trước khi phát hành. Phạm vi kiểm tra theo rủi ro thực tế của thay đổi, không theo một danh sách cứng áp dụng cho mọi commit.

## 11. Tổ chức báo cáo để người phát triển hành động được

Một kết quả test tốt nên hiển thị:

- Bước kiểm tra và nhóm test đã chạy.
- Test hoặc rule thất bại cùng dữ liệu đầu vào quan trọng.
- Expected và actual result.
- Log, stack trace và artifact báo cáo có liên quan.
- Phiên bản commit, JDK, cấu hình và môi trường.
- Phân loại lỗi: mã sản phẩm, test, môi trường hay phụ thuộc ngoài.
- Hướng dẫn chạy lại đúng test hoặc nhóm test ở local.

Tránh chỉ trả về một dòng “Build failed”. Với test tham số hóa, tên test nên chứa tình huống hoặc dữ liệu phân biệt. Với integration test, log cần chỉ ra database/broker nào không sẵn sàng mà không làm lộ secret. Với lỗi môi trường, hướng dẫn cần nêu bước khôi phục hoặc nơi xem log.

## 12. Tránh các anti-pattern trong pipeline

| Anti-pattern | Hệ quả | Cách điều chỉnh |
|---|---|---|
| Chỉ chạy toàn bộ test vào cuối pipeline | Lỗi nhỏ được phát hiện muộn | Đưa format, compile và unit test lên đầu |
| Mọi test đều chạy ở mỗi lần lưu mã | Inner loop chậm và người phát triển ngừng chạy test | Chọn nhóm nhanh tại local, mở rộng ở commit/PR |
| Chỉ chạy test liên quan và không có suite rộng | Bỏ sót tác động gián tiếp | Giữ một gate rộng trên PR hoặc trước merge |
| Chạy mọi bước tuần tự | Lãng phí thời gian chờ | Song song hóa bước độc lập, giữ thứ tự phụ thuộc |
| Retry mọi test fail tự động | Che lỗi flaky và kéo dài pipeline | Phân loại lỗi; retry chỉ hỗ trợ chẩn đoán có giới hạn |
| Quarantine test không có chủ sở hữu | Test quan trọng bị quên | Gắn owner, issue và hạn xử lý |
| Gate chỉ dựa vào phần trăm coverage | Khuyến khích test chạy mã nhưng thiếu assertion | Review hành vi, nhánh, yêu cầu và rủi ro |
| Log thiếu dữ liệu hoặc làm lộ secret | Khó chẩn đoán hoặc tạo rủi ro bảo mật | Chuẩn hóa báo cáo và che thông tin nhạy cảm |

## 13. Quy trình thiết kế pipeline kiểm tra cho dự án

1. **Liệt kê rủi ro và loại lỗi cần phát hiện.** Bao gồm lỗi logic, lỗi kiểu, lỗi giao tiếp, migration, hiệu năng và bảo mật.
2. **Kiểm kê test hiện có.** Phân loại unit, component, contract, integration, acceptance và test chuyên biệt.
3. **Đo thời gian chạy và độ ổn định.** Ghi nhận p50/p95, flaky rate, thời gian setup và chi phí tài nguyên.
4. **Xây inner loop trước.** Đảm bảo test vừa viết, unit test liên quan và compile có thể chạy nhanh, độc lập.
5. **Đặt gate theo giai đoạn.** Quy định rõ điều gì bắt buộc trước commit, merge và release.
6. **Chọn phạm vi theo tác động.** Chạy test liên quan nhanh, nhưng vẫn có suite rộng ở điểm kiểm soát thích hợp.
7. **Song song hóa có chọn lọc.** Tách bước độc lập và giới hạn tài nguyên để tránh tranh chấp.
8. **Chuẩn hóa báo cáo.** Mỗi lỗi phải chỉ ra test, đầu vào, expected/actual, log và cách tái hiện.
9. **Thiết lập xử lý flaky.** Giao owner, theo dõi nguyên nhân và đặt hạn xử lý.
10. **Đánh giá định kỳ.** Loại test trùng lặp, sửa test chậm, điều chỉnh gate khi rủi ro hoặc kiến trúc thay đổi.

## 14. Checklist review các bước kiểm tra

- Vòng lặp TDD có thể chạy test vừa viết trong vài giây không?
- Format, compile và unit test có chạy trước các bước tốn kém không?
- Mỗi giai đoạn có mục tiêu, phạm vi và điều kiện pass/fail rõ ràng không?
- Test tích hợp có chạy với hạ tầng phù hợp và dữ liệu xác định không?
- Thay đổi interface, schema hoặc event có kích hoạt contract/integration test liên quan không?
- CI có một gate đủ rộng trước merge hoặc phát hành không?
- Các bước độc lập có thể chạy song song mà không tranh chấp tài nguyên không?
- Timeout, retry và trạng thái blocked có được định nghĩa rõ không?
- Test flaky có owner và kế hoạch xử lý không?
- Báo cáo có giúp người phát triển chạy lại đúng test và hiểu nguyên nhân không?
- Thời gian phản hồi và độ ổn định có được đo định kỳ không?

Thiết kế các bước kiểm tra để nhận phản hồi sớm là việc phân bổ đúng bằng chứng vào đúng thời điểm. Vòng inner loop giữ TDD nhanh; pull request xác nhận thay đổi trong môi trường nhất quán; integration và kiểm tra trước phát hành bảo vệ các ranh giới và rủi ro lớn. Khi mục tiêu, gate, thời gian và cách báo lỗi đều rõ ràng, test suite trở thành công cụ hỗ trợ phát triển hàng ngày thay vì một hàng đợi dài chỉ được chú ý khi sắp phát hành.
