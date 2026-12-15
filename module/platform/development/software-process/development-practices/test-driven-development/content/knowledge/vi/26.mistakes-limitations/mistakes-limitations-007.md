# Chạy quá nhiều kiểm thử chậm trong từng vòng phản hồi nhỏ

Test-Driven Development (TDD) dựa vào những vòng Red–Green–Refactor ngắn: viết một test thể hiện hành vi, chạy để thấy test thất bại, triển khai vừa đủ để test xanh, rồi cải thiện thiết kế. Nếu mỗi thay đổi nhỏ đều phải chạy toàn bộ bộ kiểm thử gồm database, message broker, dịch vụ HTTP, container và end-to-end test, thời gian chờ có thể dài hơn thời gian suy nghĩ và sửa mã. Vòng phản hồi kéo dài làm gián đoạn tập trung, khiến lập trình viên ít chạy test hơn và giảm lợi ích của TDD.

Vấn đề không nằm ở việc integration test hoặc end-to-end test không cần thiết. Chúng cung cấp bằng chứng mà unit test không thể thay thế. Sai lầm là dùng cùng một phạm vi test cho mọi bước, bất kể thay đổi đang tác động đến đâu và test nào có thể trả lời câu hỏi hiện tại. Cần chọn tập test nhỏ nhất nhưng đủ liên quan trong vòng lặp cục bộ, sau đó mở rộng phạm vi ở các mốc phù hợp như trước commit, pull request và phát hành.

## 1. Vì sao chạy quá nhiều test chậm làm giảm hiệu quả TDD?

Giả sử một thay đổi chỉ sửa quy tắc làm tròn trong một lớp Java thuần, nhưng lệnh kiểm thử mặc định lại khởi động Spring context, PostgreSQL, Redis, Kafka và chạy hàng trăm end-to-end test. Mỗi lần Red, Green hoặc Refactor đều phải chờ toàn bộ hệ thống. Chi phí này không giúp xác nhận quy tắc làm tròn tốt hơn.

Chạy phạm vi quá rộng trong mọi vòng nhỏ có thể gây ra:

- **Mất nhịp phản hồi:** lập trình viên phải chờ nhiều phút cho một thay đổi chỉ ảnh hưởng một phương thức.
- **Giảm số lần kiểm tra:** vì test lâu, người viết mã có thể trì hoãn chạy test cho đến khi đã thay đổi nhiều dòng.
- **Khó tìm nguyên nhân:** một lỗi trong hạ tầng hoặc test không liên quan có thể che kết quả của test đang phát triển.
- **Tăng chi phí CI và máy phát triển:** container, database và dịch vụ được khởi động lặp lại dù không cần thiết.
- **Khó duy trì tập trung:** thời gian chờ khiến người viết mã chuyển sang việc khác, rồi phải khôi phục ngữ cảnh.
- **Tạo áp lực bỏ qua test:** nếu toàn bộ suite luôn chậm hoặc chập chờn, nhóm có thể quen với việc bỏ qua cảnh báo.

Một vòng phản hồi nhanh không đồng nghĩa với việc chỉ chạy một test duy nhất. Sau khi test mới chuyển xanh, nên chạy thêm các test gần với thay đổi để phát hiện regression. Điều cần tránh là chạy những nhóm test không bổ sung bằng chứng cho bước đang thực hiện.

## 2. Chọn phạm vi test theo câu hỏi cần trả lời

Trước khi chạy test, hãy xác định câu hỏi hiện tại:

- Test mới có diễn đạt đúng hành vi và thất bại vì lý do mong đợi không?
- Phần logic vừa sửa có làm hỏng hành vi lân cận không?
- Adapter database, HTTP hoặc broker có còn tuân thủ hợp đồng không?
- Các thành phần đã kết nối có phối hợp đúng trong môi trường tích hợp không?
- Toàn bộ luồng người dùng có hoạt động trước khi phát hành không?

Mỗi câu hỏi cần một phạm vi test khác nhau.

| Phạm vi | Ví dụ | Khi nên chạy |
|---|---|---|
| Test đang phát triển | Một test JUnit cho quy tắc mới | Mỗi lần kiểm tra Red hoặc Green |
| Nhóm test gần thay đổi | Các test cùng lớp, policy hoặc module | Sau khi Green và trong refactor |
| Fast suite | Unit và component test không cần hạ tầng ngoài | Thường xuyên trong quá trình phát triển và trước commit |
| Integration suite liên quan | Repository, transaction, HTTP adapter hoặc broker bị tác động | Khi thay đổi chạm ranh giới tương ứng |
| Full regression suite | Các nhóm test của toàn hệ thống | Pull request, trước merge hoặc theo chính sách CI |
| End-to-end/smoke | Luồng xuyên nhiều dịch vụ | Staging và trước phát hành theo mức rủi ro |

Không cần chạy toàn bộ suite để kiểm tra một thay đổi thuần trong policy. Nhưng nếu thay đổi sửa transaction hoặc schema database, chỉ chạy unit test cũng chưa đủ. Phạm vi được chọn phải tương ứng với rủi ro và hợp đồng đang thay đổi.

## 3. Tổ chức các tầng phản hồi

Một chiến lược thực tế thường có nhiều tầng. Tầng gần mã nhất chạy nhanh và thường xuyên; tầng xa hơn kiểm tra tích hợp rộng hơn và chạy ở những mốc thích hợp.

~~~text
Vòng TDD
  |
  +--> Test đang phát triển
  |
  +--> Test cùng lớp / module
  |
  +--> Fast suite
          |
          v
Trước commit / push
          |
          v
Pull request
  +--> Fast suite
  +--> Integration suite liên quan hoặc bắt buộc
  +--> Contract tests
          |
          v
Staging / trước phát hành
  +--> Full regression theo chính sách
  +--> Smoke và end-to-end quan trọng
~~~

Đây không phải lịch cứng cho mọi dự án. Một thư viện không có database có thể chỉ cần unit và component test. Một hệ thống tài chính có thể yêu cầu integration test giao dịch ở mỗi pull request vì rủi ro dữ liệu cao. Hãy thiết kế các tầng dựa trên kiến trúc và mức độ ảnh hưởng của lỗi.

### Tầng 1: test đang phát triển

Khi vừa viết một test Red, chạy đúng test đó trước để xác nhận:

- Test biên dịch và được runner phát hiện.
- Test thất bại vì hành vi chưa được triển khai hoặc đang sai.
- Assertion phản ánh expected độc lập, không thất bại vì fixture hoặc môi trường.

Sau khi triển khai, chạy lại test đó để đạt Green. Đây là phạm vi nhỏ nhất giúp trả lời câu hỏi trực tiếp của vòng hiện tại.

### Tầng 2: test gần thay đổi

Sau khi test mới xanh, chạy các test cùng lớp hoặc cùng thành phần có thể bị ảnh hưởng. Ví dụ sửa chính sách chiết khấu thì chạy toàn bộ test của pricing policy, không chỉ test vừa thêm. Điều này giúp phát hiện lỗi do thay đổi điều kiện hoặc dùng chung helper.

### Tầng 3: fast suite

Fast suite thường gồm unit test và component test được cô lập khỏi hạ tầng ngoài. Chạy nhóm này trước commit hoặc sau một bước refactor đáng kể để phát hiện regression nhanh.

### Tầng 4: integration và hệ thống rộng

Chạy integration test khi thay đổi chạm SQL, mapping ORM, transaction, serialization, message broker, filesystem hoặc cấu hình framework. Full regression và end-to-end test chạy tại các mốc tích hợp, staging hoặc phát hành đã được quy định.

## 4. Đừng chọn test chỉ dựa trên thời gian chạy

Thời gian là một yếu tố, nhưng mức liên quan và hậu quả của lỗi quan trọng hơn. Một integration test kéo dài vài phút có thể cần chạy ngay nếu thay đổi ảnh hưởng đến transaction chuyển tiền. Ngược lại, một test chậm nhưng không liên quan đến module đang sửa có thể để ở tầng rộng hơn.

Hãy xem xét ba yếu tố:

1. **Mức liên quan:** test có bao phủ lớp, module hoặc ranh giới vừa thay đổi không?
2. **Mức rủi ro:** nếu lỗi không được phát hiện ngay, hậu quả có nghiêm trọng không?
3. **Chi phí phản hồi:** thời gian chạy và độ ổn định của test có phù hợp với bước hiện tại không?

| Thay đổi | Test nên chạy ngay | Test có thể chạy ở tầng rộng hơn |
|---|---|---|
| Sửa một phép tính thuần | Test mới và test policy liên quan | Integration test không liên quan |
| Đổi validation request | Test validation và controller/component test liên quan | End-to-end toàn hệ thống |
| Đổi câu SQL hoặc mapping entity | Unit test gần thay đổi và integration test repository | E2E của các luồng không bị tác động |
| Đổi transaction boundary | Unit test use case và integration test commit/rollback | Test UI hoặc luồng không liên quan |
| Đổi HTTP client hoặc schema API | Test adapter với server giả và contract test | E2E toàn hệ thống nếu chưa tới mốc |
| Đổi cấu hình triển khai | Test cấu hình và integration/smoke phù hợp | Test thuần logic không cần chạy lại nếu không bị ảnh hưởng |

Nếu không chắc một test có liên quan hay không, hãy kiểm tra dependency và caller thay vì loại nó khỏi danh sách chỉ vì chạy lâu.

## 5. Ví dụ: phát triển một quy tắc nhỏ bằng phạm vi test phù hợp

Giả sử yêu cầu là miễn phí giao hàng cho đơn từ 500.000 VND. Policy được viết bằng Java thuần:

~~~java
final class ShippingFeePolicy {
    int feeFor(int subtotal) {
        return subtotal >= 500_000 ? 0 : 20_000;
    }
}
~~~

Test JUnit:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(20_000, policy.feeFor(499_999));
    }

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(0, policy.feeFor(500_000));
    }
}
~~~

Trong vòng TDD cho policy này, không cần khởi động database hoặc message broker. Sau khi hai test xanh, chạy toàn bộ test của policy và nhóm pricing liên quan. Nếu policy được gọi bởi use case đặt hàng, một component test có thể xác nhận tổng tiền được cập nhật đúng.

Nếu thay đổi chỉ nằm trong policy, việc chạy end-to-end toàn hệ thống ở mỗi lần chỉnh điều kiện không cung cấp thêm bằng chứng tương xứng với thời gian. Tuy nhiên, trước khi merge, pipeline vẫn có thể chạy integration suite đặt hàng theo chính sách dự án.

## 6. Dùng test tags để chọn nhóm chạy

JUnit 5 hỗ trợ @Tag để đánh dấu test theo đặc tính. Ví dụ:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderRepositoryIT {
    @Test
    @Tag("integration")
    @Tag("database")
    void persistsAndLoadsOrder() {
        Order order = new Order("ORDER-IT-1", 125_000);

        repository.save(order);

        Order stored = repository.findById("ORDER-IT-1").orElseThrow();
        assertEquals(order.id(), stored.id());
        assertEquals(order.total(), stored.total());
    }
}
~~~

Ví dụ giả định test fixture đã cung cấp trường repository được cấu hình với database riêng cho kiểm thử và có import cho assertion JUnit. Các lớp Order và OrderRepository thuộc ứng dụng.

Test thuần có thể không cần tag:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(0, policy.feeFor(500_000));
    }
}
~~~

Có thể dùng các tag như:

| Tag | Mục đích |
|---|---|
| fast | Test có phản hồi nhanh theo tiêu chí nhóm |
| integration | Test cần adapter hoặc hạ tầng thật |
| database | Test cần database |
| messaging | Test cần broker hoặc transport message |
| external | Test gọi sandbox hoặc dịch vụ ngoài |
| e2e | Test xuyên nhiều thành phần hoặc dịch vụ |

Không bắt buộc phải gắn tag fast cho mọi unit test nếu build tool đã chọn chúng mặc định. Điều quan trọng là nhóm test chậm có thể được chọn rõ ràng và không vô tình chạy trong task nhanh.

## 7. Ví dụ cấu hình Gradle cho fast và integration suite

Với Gradle và JUnit Platform, có thể cấu hình task test loại nhóm integration và tạo task riêng cho integration test:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Runs tests that require infrastructure'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }

    shouldRunAfter tasks.named('test')
}

tasks.register('fullTest', Test) {
    description = 'Runs all JUnit tests, including integration tests'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter tasks.named('integrationTest')
}
~~~

Đây là cấu hình minh họa. Nếu cả test và integrationTest dùng chung output, cần tránh để cùng một test chạy hai lần ngoài ý muốn; có thể thay fullTest bằng task tổng hợp phụ thuộc vào test và integrationTest. Dự án có source set riêng cần cấu hình classpath và testClassesDirs tương ứng.

Lệnh thường dùng:

~~~bash
./gradlew test
./gradlew integrationTest
./gradlew check
~~~

Hãy xem task graph hiện tại trước khi thêm task mới. Đừng tạo một lệnh full suite nhưng vô tình bỏ sót nhóm integration do include/exclude sai.

## 8. Ví dụ cấu hình Maven

Với Maven, Surefire thường chạy unit test trong pha test, còn Failsafe chạy integration test ở các pha integration-test và verify. Ví dụ cấu hình:

~~~xml
<plugin>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <excludedGroups>integration</excludedGroups>
  </configuration>
</plugin>

<plugin>
  <artifactId>maven-failsafe-plugin</artifactId>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <groups>integration</groups>
  </configuration>
</plugin>
~~~

Các lệnh:

~~~bash
mvn test
mvn verify
~~~

Trong ví dụ, mvn test chạy nhóm nhanh; mvn verify chạy cả các pha trước đó và integration test do Failsafe chọn. Cần kiểm tra includes/excludes, tên lớp và phiên bản plugin hiện có để bảo đảm test được phát hiện đúng. Không nên giả định mọi dự án Maven đã cấu hình Failsafe chỉ vì có lớp mang hậu tố IT.

## 9. Không hy sinh integration test để đổi lấy tốc độ

Một cách xử lý sai là loại bỏ test chậm khỏi pipeline mà không tạo tầng chạy thay thế. Khi đó lỗi mapping database, transaction hoặc giao tiếp dịch vụ có thể chỉ xuất hiện sau khi triển khai.

Hãy giữ bằng chứng theo đúng ranh giới:

- Unit test kiểm tra quy tắc và logic thuần.
- Fake repository giúp kiểm tra điều phối use case, nhưng không xác nhận SQL hoặc transaction thật.
- Integration test kiểm tra adapter với database, broker hoặc server thử nghiệm.
- Contract test kiểm tra tính tương thích request/response.
- End-to-end test xác nhận luồng xuyên hệ thống ở mức cần thiết.

Nếu integration test quá chậm, tối ưu cách khởi động và quản lý tài nguyên. Ví dụ, dùng Testcontainers để tạo database ephemeral, tái sử dụng container an toàn trong phạm vi test suite, chạy migration một lần cho lớp test hoặc chia nhóm theo adapter. Không thay test database bằng mock rồi xem như rủi ro đã được bao phủ.

## 10. Tối ưu test chậm trước khi chuyển chúng sang tầng rộng hơn

Một test chậm nhưng quan trọng vẫn có thể được cải thiện:

- Khởi động ít dịch vụ hơn và chỉ dùng thành phần mà test cần.
- Dùng database hoặc broker ephemeral thay cho môi trường dùng chung quá tải.
- Chạy migration một lần theo phạm vi phù hợp, không lặp cho từng test nếu không cần.
- Dùng fixture nhỏ, không tải dữ liệu lớn cho test chức năng cơ bản.
- Chờ readiness bằng điều kiện có timeout, tránh sleep cố định.
- Chạy song song khi dữ liệu và tài nguyên đã được cô lập.
- Tránh gọi dịch vụ ngoài thật nếu WireMock hoặc contract test trả lời được câu hỏi.
- Đo thời gian theo từng test để tìm phần tốn chi phí nhất.

Không nên tối ưu bằng cách bỏ assertion, bỏ cleanup hoặc giảm số trường hợp biên quan trọng. Tốc độ không có giá trị nếu test trở nên yếu hoặc không còn kiểm tra đúng rủi ro.

## 11. Quản lý test phụ thuộc môi trường và test chập chờn

Test chậm và test flaky là hai vấn đề khác nhau. Một test có thể chậm nhưng luôn ổn định; một test rất nhanh vẫn có thể phụ thuộc thứ tự hoặc trạng thái chia sẻ.

Khi test chậm do môi trường:

- Đo thời gian khởi động, thời gian fixture, thời gian thực thi và cleanup riêng.
- Kiểm tra runner có thiếu CPU, memory hoặc kết nối không.
- Dùng tài nguyên dành riêng cho mỗi job.

Khi test flaky:

- Lưu seed, commit, runner, log và điều kiện chạy.
- Kiểm tra thời gian thực, random, race condition và dữ liệu dùng chung.
- Không retry vô hạn để che lần thất bại đầu.
- Nếu phải quarantine tạm thời, vẫn chạy trong lane riêng, có owner và hạn xử lý.

Đừng chuyển một test sang nightly chỉ vì nó hay thất bại. Nếu test bảo vệ một bất biến quan trọng, cần sửa nguyên nhân hoặc có biện pháp kiểm soát thay thế trước khi giảm mức chặn.

## 12. Quyết định chạy test theo phạm vi thay đổi

Một quy trình lựa chọn đơn giản:

1. Xác định file, lớp, module và hợp đồng bị tác động.
2. Chọn test mới hoặc test gần nhất để xác nhận hành vi.
3. Chạy test cùng lớp hoặc module để phát hiện regression cục bộ.
4. Nếu thay đổi chạm adapter hoặc hạ tầng, chạy integration test tương ứng.
5. Nếu thay đổi ảnh hưởng nhiều module hoặc hợp đồng xuyên hệ thống, chạy contract/E2E phù hợp.
6. Trước merge, chạy các tầng bắt buộc của CI dù vòng lặp cục bộ đã chọn phạm vi nhỏ.
7. Trước phát hành, kiểm tra full regression và smoke test theo chính sách.

Có thể dùng dependency graph hoặc test impact analysis để chọn nhóm liên quan, nhưng không nên tin tuyệt đối vào công cụ chọn test. Phân tích dựa trên import hoặc coverage trước đó có thể bỏ sót cấu hình runtime, reflection, dependency injection, migration hoặc event-driven flow. Với thay đổi có rủi ro cao, hãy chạy thêm nhóm rộng hơn.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chạy full suite sau mọi thay đổi nhỏ | Vòng TDD kéo dài và mất tập trung | Chạy test mục tiêu, nhóm gần thay đổi và fast suite |
| Chỉ chạy test mới rồi dừng | Bỏ sót regression trong cùng module | Chạy thêm test lân cận sau Green |
| Loại toàn bộ integration test khỏi CI | Lỗi adapter và hạ tầng lọt qua | Chạy integration suite ở PR hoặc mốc bắt buộc |
| Dựa vào thời gian thay cho mức rủi ro | Có thể bỏ qua test chậm nhưng quan trọng | Kết hợp thời gian, liên quan và hậu quả lỗi |
| Dùng mock thay integration test | Không kiểm tra SQL, transaction hoặc serialization thật | Giữ test tại ranh giới hạ tầng |
| Task nhanh vô tình chạy test chậm | Người phát triển không tin vào lệnh fast | Kiểm tra tag, include/exclude và task graph |
| Task full suite bỏ sót test do cấu hình | Báo cáo xanh nhưng thiếu bằng chứng | Kiểm tra test discovery và báo cáo từng nhóm |
| Tăng timeout hoặc retry để làm pipeline xanh | Che flaky test và lỗi hạ tầng | Tìm nguyên nhân, đặt timeout hữu hạn |
| Chỉ chạy test rộng vào ban đêm | Lỗi quan trọng được phát hiện quá muộn | Đưa test rủi ro cao vào pull request |

## 14. Checklist cho vòng phản hồi TDD

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Test hiện tại trả lời câu hỏi nào? | Hành vi cần xác nhận được mô tả rõ |
| Có thể chạy phạm vi nhỏ hơn không? | Test mục tiêu và test gần thay đổi được chọn |
| Đã chạy regression cục bộ chưa? | Test cùng lớp hoặc module vẫn xanh |
| Thay đổi có chạm hạ tầng không? | Integration test tương ứng được chạy |
| Có bỏ sót rủi ro xuyên hệ thống không? | Contract/E2E được cân nhắc theo tác động |
| Fast suite có thực sự nhanh và ổn định không? | Không cần dịch vụ ngoài và có thể chạy lặp |
| Full suite có được chạy ở mốc bắt buộc không? | CI có bước verify đầy đủ |
| Test chậm có được tối ưu không? | Có số liệu thời gian và nguyên nhân rõ |
| Test flaky có bị che bằng retry không? | Lần fail đầu được ghi nhận và theo dõi |
| Phạm vi test có phù hợp mức rủi ro không? | Không loại test quan trọng chỉ vì chạy lâu |

## 15. Kết luận thực hành

Chạy quá nhiều kiểm thử chậm trong từng vòng phản hồi nhỏ làm TDD mất đi lợi thế quan trọng nhất: biết sớm liệu thay đổi có đáp ứng hành vi mong muốn hay không. Hãy chạy test mới và nhóm test gần thay đổi trong vòng Red–Green–Refactor, dùng fast suite để kiểm tra regression thường xuyên, rồi chạy integration, contract và end-to-end test tại những mốc phù hợp với rủi ro.

Giữ các test chậm quan trọng trong pipeline có trách nhiệm, tối ưu thời gian khởi động và fixture, đồng thời bảo đảm full suite vẫn chạy trước các quyết định tích hợp hoặc phát hành. Mục tiêu là phản hồi nhanh ở nơi cần tốc độ và bằng chứng đầy đủ ở nơi cần độ tin cậy.
