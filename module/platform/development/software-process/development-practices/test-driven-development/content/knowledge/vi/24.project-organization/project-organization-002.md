# Tách ca chạy nhanh với kiểm thử phụ thuộc hạ tầng

Trong Test-Driven Development (TDD), lập trình viên cần nhận phản hồi nhanh sau mỗi lần viết test, sửa mã hoặc refactor. Nếu mỗi vòng Red–Green–Refactor đều phải khởi động database, message broker, dịch vụ HTTP và toàn bộ ứng dụng, thời gian chờ sẽ làm gián đoạn nhịp làm việc. Tuy nhiên, chỉ chạy unit test cũng không đủ để xác nhận ứng dụng thực sự tương tác đúng với hạ tầng.

Một bộ kiểm thử được tổ chức tốt cần tách nhóm chạy nhanh khỏi nhóm phụ thuộc hạ tầng, đồng thời xác định rõ thời điểm chạy từng nhóm. Nhóm nhanh bảo vệ logic và hành vi cô lập trong từng vòng phát triển. Nhóm phụ thuộc hạ tầng kiểm tra các ranh giới như SQL, transaction, serialization, broker, filesystem hoặc kết nối dịch vụ. Cả hai nhóm đều cần thiết; cách phân nhóm giúp chọn đúng phạm vi phản hồi cho từng bước công việc.

## 1. Vì sao cần tách nhóm kiểm thử?

Mỗi loại test có chi phí và mục đích khác nhau. Một unit test kiểm tra quy tắc tính giảm giá có thể chạy trong vài mili giây và không cần mạng. Một integration test xác nhận repository ghi dữ liệu vào PostgreSQL cần khởi động database, chạy migration và dọn fixture. Một end-to-end test có thể cần nhiều dịch vụ và trạng thái người dùng.

Nếu chạy tất cả test sau mỗi thay đổi nhỏ, vòng phản hồi có thể kéo dài dù thay đổi chỉ nằm trong một hàm thuần. Nếu chỉ chạy test nhanh, lỗi do mapping ORM, cấu hình HTTP client, transaction hoặc message broker có thể không được phát hiện trước khi tích hợp.

Tách nhóm giúp:

- Giữ phản hồi nhanh khi phát triển logic nghiệp vụ.
- Chạy kiểm thử hạ tầng ở thời điểm phù hợp với phạm vi thay đổi.
- Phát hiện sớm lỗi tích hợp mà unit test không thể chứng minh.
- Cấu hình tài nguyên và quyền truy cập riêng cho test cần chúng.
- Phân tích thời gian chạy, lỗi chập chờn và chi phí CI theo từng nhóm.
- Làm rõ bằng chứng nào cần có trước khi hợp nhất hoặc phát hành.

Tách nhóm không có nghĩa là hạ thấp mức quan trọng của integration test. Nó có nghĩa là mỗi nhóm có lịch chạy và mục đích rõ ràng.

## 2. Phân loại theo phụ thuộc và mục đích

Không nên chỉ phân loại bằng tên file hoặc một con số thời gian. Hãy xem test cần loại tài nguyên nào và hợp đồng nào đang được xác nhận.

| Nhóm | Phụ thuộc điển hình | Mục tiêu | Đặc điểm |
|---|---|---|---|
| Unit test | Đối tượng trong bộ nhớ, stub/fake | Quy tắc và logic của một thành phần | Rất nhanh, không cần hạ tầng ngoài |
| Component/service test | Nhiều lớp trong cùng thành phần, có thể dùng adapter giả | Hành vi của một thành phần ở ranh giới công khai | Nhanh hoặc trung bình, phạm vi rõ |
| Integration test | Database, broker, filesystem, HTTP server, framework wiring | Xác nhận nhiều thành phần thật phối hợp | Cần thiết lập và dọn tài nguyên |
| Contract test | Provider test harness, contract broker hoặc server giả | Xác nhận request/response tương thích | Có thể nhanh; phụ thuộc cách xác minh |
| End-to-end test | Nhiều dịch vụ và giao diện tích hợp | Xác nhận luồng người dùng xuyên hệ thống | Thường chậm, cần môi trường đầy đủ |

Một test có dùng Spring context chưa chắc cần xếp vào nhóm chậm nếu context nhỏ và không khởi động hạ tầng thật. Ngược lại, một test không dùng framework nhưng gọi dịch vụ HTTP bên ngoài vẫn phụ thuộc môi trường và cần được quản lý như test tích hợp. Phân loại dựa trên phụ thuộc thực tế, không chỉ dựa vào annotation.

### Nhóm chạy nhanh

Một test phù hợp với nhóm nhanh thường:

- Không kết nối database hoặc dịch vụ bên ngoài thật.
- Không cần cài đặt hạ tầng dùng chung.
- Dùng dữ liệu nhỏ, xác định và tự chuẩn bị.
- Có thể chạy độc lập và an toàn khi chạy song song.
- Không phụ thuộc thứ tự thực thi hoặc trạng thái của máy.
- Có thể chạy lặp lại nhiều lần trong vòng TDD.

Nhóm nhanh thường gồm unit test và những component test có thể cô lập phụ thuộc. Dùng fake hoặc stub ở ranh giới bên ngoài giúp kiểm soát kết quả, nhưng vẫn cần các test tích hợp riêng để kiểm tra adapter thật.

### Nhóm phụ thuộc hạ tầng

Một test thuộc nhóm này khi cần một hoặc nhiều tài nguyên ngoài tiến trình test, ví dụ:

- Database thật hoặc database tương thích để kiểm tra SQL, migration, transaction và constraint.
- Message broker để kiểm tra publish, consume, acknowledgment và retry.
- HTTP server hoặc sandbox để xác nhận giao thức, xác thực và serialization.
- Filesystem với quyền, encoding hoặc hành vi đặc thù của hệ điều hành.
- Framework context cần cấu hình, dependency injection hoặc middleware thật.
- Container, service discovery, cache hoặc object storage.

Nhóm này thường chạy lâu hơn do phải khởi động tài nguyên, chờ readiness, tạo dữ liệu và cleanup. Mục tiêu là kiểm tra đúng ranh giới cần thiết, không khởi động nhiều dịch vụ hơn mức test yêu cầu.

## 3. Thiết kế cấu trúc thư mục và tên test

Có thể giữ test trong cùng source set và dùng tag để phân nhóm. Cách này giúp test chia sẻ package, fixture và cấu hình build. Ví dụ:

~~~text
src/
  main/
    java/
      com/example/orders/
        OrderService.java
        OrderRepository.java
  test/
    java/
      com/example/orders/
        OrderServiceTest.java
        OrderPricingTest.java
      com/example/orders/persistence/
        OrderRepositoryIT.java
      com/example/orders/messaging/
        OrderEventPublisherIT.java
    resources/
      fixtures/
        orders/
          valid-order.json
          order-without-items.json
~~~

Tên test nên thể hiện hành vi, còn hậu tố IT có thể giúp nhận diện integration test trong báo cáo. Tuy nhiên, hậu tố tên file không tự phân nhóm JUnit. Build tool cần được cấu hình theo tag hoặc quy ước include/exclude tương ứng.

Nếu dự án lớn, có thể tạo source set riêng như integrationTest. Chỉ nên làm khi cần dependency, classpath, cấu hình hoặc vòng đời biên dịch riêng. Với dự án nhỏ, dùng chung source set và tag thường đơn giản hơn.

## 4. Dùng JUnit 5 tags để đánh dấu nhóm

JUnit Jupiter cung cấp @Tag để phân loại test. Có thể dùng một tag chính cho test phụ thuộc hạ tầng và thêm tag phụ cho loại tài nguyên hoặc chi phí.

Ví dụ test đơn vị:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    @Test
    void waivesFeeAtFreeShippingThreshold() {
        ShippingFeePolicy policy = new ShippingFeePolicy();

        assertEquals(0, policy.feeFor(500_000));
    }
}
~~~

Test này không cần tag integration vì nó kiểm tra logic thuần và không kết nối hạ tầng.

Ví dụ test repository cần database:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
@Tag("database")
class OrderRepositoryIT {
    @Test
    void savesAndLoadsOrderFromDatabase() {
        // Dùng database dành riêng cho kiểm thử.
    }
}
~~~

Ví dụ test gọi sandbox bên ngoài có thể dùng @Tag("integration") và @Tag("external"). Test cần nhiều thời gian có thể thêm @Tag("slow"). Không nên gắn nhiều tag trùng nghĩa; mỗi tag cần có mục đích chọn lọc cụ thể trong build hoặc CI.

### Quy ước tag gợi ý

| Tag | Ý nghĩa | Cách sử dụng |
|---|---|---|
| integration | Kiểm tra tương tác với hạ tầng hoặc adapter thật | Loại khỏi nhóm nhanh, chạy trong integration task |
| database | Cần database | Chọn nhóm test database hoặc kiểm tra tài nguyên |
| messaging | Cần broker hoặc message transport | Chạy khi thay đổi messaging hoặc trong integration suite |
| external | Gọi sandbox hoặc dịch vụ bên ngoài | Chạy có kiểm soát, cần credential và mạng |
| slow | Thời gian chạy dài theo quy ước nhóm | Có thể tách khỏi vòng phản hồi mặc định |

Tag mô tả đặc tính test, không thay thế tên test. Tên test vẫn cần diễn đạt hành vi đang xác nhận.

## 5. Cấu hình Maven để chạy riêng unit test và integration test

Với Maven, Surefire thường chạy test trong pha test; Failsafe được dùng cho integration test và gắn vào các pha integration-test và verify. Có thể dùng JUnit 5 tags để loại test hạ tầng khỏi lệnh chạy nhanh.

Ví dụ cấu hình rút gọn:

~~~xml
<build>
  <plugins>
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
  </plugins>
</build>
~~~

Trong cấu hình này:

- mvn test chạy nhóm test nhanh do Surefire chọn và loại tag integration.
- mvn verify chạy các pha trước đó, sau đó Failsafe chạy nhóm integration và tổng hợp kết quả.
- Test cần database hoặc broker được đánh dấu @Tag("integration").

Tên lớp integration test nên tuân theo quy ước include của Failsafe, thường là *IT.java, IT*.java hoặc *ITCase.java. Hãy kiểm tra cấu hình plugin hiện có của dự án; nếu nhóm đã tùy chỉnh includes/excludes, không thêm quy tắc mới gây bỏ sót test.

Không nên chỉ chạy mvn test rồi kết luận toàn bộ kiểm thử đã hoàn tất nếu integration test được cấu hình ở pha verify. Trong CI, cần có bước mvn verify hoặc bước tương đương để chạy cả hai nhóm.

## 6. Cấu hình Gradle với task riêng

Với Gradle và JUnit Platform, có thể cấu hình task test bỏ qua tag integration và tạo task integrationTest chỉ chạy tag đó.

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

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

Với cách cấu hình này:

- ./gradlew test chạy test không gắn tag integration.
- ./gradlew integrationTest chạy các test gắn tag integration.
- ./gradlew check chạy các bước kiểm tra đã gắn với check, bao gồm integration test trong ví dụ.

Nếu nhóm muốn lệnh check nhanh cho máy lập trình viên, có thể không gắn integrationTest vào check mặc định và tạo một task kiểm tra đầy đủ riêng. Điều quan trọng là CI vẫn có bước chạy integration suite ở giai đoạn được quy định.

Đoạn cấu hình trên dùng chung source set test. Nếu dự án cần dependency riêng hoặc thư mục riêng cho integration test, hãy cấu hình source set và runtime classpath tương ứng thay vì sao chép cấu hình một cách máy móc.

## 7. Ví dụ integration test với Testcontainers

Testcontainers có thể khởi chạy database hoặc dịch vụ trong container dành riêng cho test. Cách này giúp test chạy trên phiên bản hạ tầng gần với production mà không cần dùng database chia sẻ của nhóm.

Ví dụ dưới đây minh họa integration test repository với PostgreSQL:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository repository;

    @Test
    void persistsOrder() {
        Order order = new Order("ORDER-IT-1", 125_000);

        repository.save(order);

        assertEquals(order, repository.findById("ORDER-IT-1").orElseThrow());
    }
}
~~~

Test này cần dependency Testcontainers tương ứng, PostgreSQL module, driver và cấu hình Spring Data của dự án. Migration nên được chạy trên database container để test schema và mapping thực tế. Tên image cần được pin theo phiên bản mà nhóm hỗ trợ; tránh dùng tag trôi nổi trong pipeline quan trọng.

Testcontainers giúp cô lập hạ tầng theo lần chạy, nhưng không làm test trở thành unit test. Khởi động container, migration và application context vẫn có chi phí; vì vậy test được đặt trong nhóm integration.

## 8. Quản lý fixture, cổng và vòng đời tài nguyên

Test phụ thuộc hạ tầng phải tự quản lý tài nguyên để có thể chạy riêng, chạy song song và chạy lại trong CI.

### Database

- Dùng database hoặc schema riêng cho mỗi test suite hoặc worker.
- Chạy migration thật để kiểm tra schema.
- Tạo dữ liệu với ID riêng, tránh phụ thuộc vào dữ liệu từ test trước.
- Dọn đúng dữ liệu do test tạo; không reset database dùng chung.
- Đọc lại dữ liệu sau khi transaction kết thúc nếu cần kiểm tra commit/rollback.

### Message broker

- Dùng broker/container riêng hoặc namespace/topic/queue riêng.
- Chờ broker sẵn sàng trước khi publish/consume.
- Xác nhận message đã được xử lý bằng điều kiện hoặc polling có timeout.
- Dọn queue và subscription sau test.
- Không dựa vào thứ tự message giữa các test nếu hợp đồng không bảo đảm điều đó.

### HTTP server và dịch vụ ngoài

- Dùng server giả lập như WireMock cho adapter test.
- Chỉ gọi sandbox thật khi cần xác minh authentication, TLS, rate limit hoặc hợp đồng vận hành.
- Đặt timeout và retry có giới hạn.
- Không để credential hoặc dữ liệu nhạy cảm xuất hiện trong log.

### Filesystem

- Dùng thư mục tạm riêng cho mỗi test.
- Đóng stream và handle bằng try-with-resources.
- Tránh ghi vào đường dẫn cố định trong workspace hoặc thư mục dùng chung.

## 9. Giữ integration test độc lập và có thể chạy song song

Một integration test ổn định phải có thể chạy riêng và không phụ thuộc thứ tự. Những nguyên nhân thường làm test phụ thuộc lẫn nhau gồm:

- Cùng ghi một bản ghi với ID cố định.
- Dùng chung schema rồi xóa toàn bộ dữ liệu sau test.
- Dùng cùng queue hoặc topic mà không lọc message theo test.
- Chia sẻ tệp đầu ra hoặc cổng mạng cố định.
- Giả định một test khác đã khởi tạo dữ liệu.
- Không cleanup khi assertion hoặc setup thất bại.

Hãy cấp tài nguyên theo phạm vi sở hữu: mỗi test, mỗi lớp, mỗi worker hoặc mỗi pipeline. Khi dùng ID duy nhất, cần bảo đảm dữ liệu vẫn có thể truy vấn và dọn dẹp. Khi chạy song song, tránh static mutable state dùng chung nếu nó làm thay đổi kết quả.

Không nên bật parallel execution cho toàn bộ integration suite trước khi kiểm tra tính cô lập. Có thể bắt đầu với unit test chạy song song, còn test dùng tài nguyên chia sẻ chạy tuần tự; sau đó cải thiện fixture để tăng song song có kiểm soát.

## 10. Phân biệt test nhanh với test chập chờn

Một test chậm không nhất thiết là flaky; một test nhanh cũng có thể không ổn định. Đây là hai thuộc tính khác nhau:

- **Thời gian chạy:** thời lượng cần để hoàn tất.
- **Tính ổn định:** cùng mã và điều kiện có cho kết quả nhất quán hay không.

Test chập chờn (flaky test) có thể xuất hiện do thời gian thực, mạng, race condition, thứ tự test, dữ liệu dùng chung hoặc dịch vụ chưa sẵn sàng. Đừng giải quyết bằng cách tự động retry vô hạn hoặc đánh dấu test thành công sau một lần thử lại.

Hãy:

1. Ghi nhận tỷ lệ thất bại và môi trường xảy ra.
2. Tái hiện bằng cách chạy test riêng và chạy lặp.
3. Kiểm tra readiness, timeout, dữ liệu và trạng thái chia sẻ.
4. Dùng clock cố định, tài nguyên riêng hoặc điều kiện chờ xác định.
5. Sửa nguyên nhân rồi chạy lại nhiều lần trong chế độ phù hợp.

Nếu phải tạm quarantine một test, cần có owner, lý do và thời hạn xử lý. Test bị quarantine không được biến mất khỏi báo cáo chất lượng hoặc bị hiểu nhầm là đã pass.

## 11. Tổ chức pipeline CI theo tầng phản hồi

Một pipeline có thể chia thành các tầng để vừa giữ phản hồi nhanh vừa kiểm tra tích hợp:

~~~text
Pull request
    |
    v
Biên dịch + static checks
    |
    v
Fast tests
    |  Unit + component tests
    v
Integration tests
    |  Database + broker + adapter
    v
Contract / broader system tests
    |
    v
Staging smoke / end-to-end tests
    |
    v
Build đủ điều kiện phát hành
~~~

Không phải dự án nào cũng cần tất cả tầng. Chọn nhóm phù hợp với kiến trúc và rủi ro. Ví dụ, một thư viện thuần Java có thể không cần end-to-end test; một ứng dụng xử lý thanh toán có thể cần integration test database và contract test cho cổng thanh toán.

### Chính sách chạy gợi ý

| Thời điểm | Nhóm nên chạy | Mục tiêu |
|---|---|---|
| Mỗi vòng TDD tại máy lập trình viên | Fast tests liên quan | Phản hồi trong vài giây hoặc thời gian ngắn nhất có thể |
| Trước commit hoặc push | Toàn bộ fast suite | Kiểm tra regression trong phạm vi mã |
| Mỗi pull request | Fast suite và integration suite liên quan | Phát hiện lỗi logic và lỗi hạ tầng trước merge |
| Theo lịch hoặc nightly | Integration suite rộng, test chậm và test môi trường | Tìm lỗi phụ thuộc thời gian, tải hoặc tích hợp rộng |
| Sau deploy staging | Smoke và end-to-end test quan trọng | Xác nhận cấu hình và luồng tích hợp |

Với module rủi ro cao, integration test quan trọng có thể là điều kiện bắt buộc của pull request. Không nên trì hoãn mọi integration test đến nightly nếu lỗi có thể làm hỏng dữ liệu hoặc hợp đồng triển khai.

## 12. Tối ưu thời gian chạy mà không bỏ sót bằng chứng

Nếu integration suite quá chậm, hãy tìm chi phí thực tế thay vì loại bỏ test một cách tùy tiện:

- Khởi động một container cho cả lớp test khi việc chia sẻ an toàn.
- Chỉ khởi động dịch vụ mà test cần.
- Dùng dữ liệu nhỏ và migration tối thiểu phù hợp.
- Chạy test song song khi fixture và tài nguyên đã được cô lập.
- Tách sandbox ngoài có thời gian phản hồi không ổn định khỏi test adapter dùng server giả.
- Chỉ chạy nhóm bị ảnh hưởng trong vòng lặp cục bộ, nhưng chạy suite đầy đủ ở CI theo chính sách.
- Theo dõi thời gian từng test và loại bỏ chờ cố định không cần thiết.

Không nên thay integration test database bằng fake repository rồi cho rằng cùng một rủi ro đã được kiểm tra. Fake có thể xác nhận logic service, nhưng không chứng minh SQL, constraint, mapping hay transaction thực tế.

## 13. Những lỗi tổ chức thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Mọi test đều chạy trong task mặc định | Vòng phản hồi chậm | Tách tag và task |
| Integration test không được gắn tag hoặc include đúng | Test bị bỏ qua trong CI | Kiểm tra báo cáo và quy ước phân nhóm |
| Chỉ chạy fast suite trước merge | Lỗi SQL hoặc wiring lọt qua | Chạy integration suite cần thiết trong PR |
| Dùng database chia sẻ giữa nhiều job | Dữ liệu va chạm và test không ổn định | Dùng container/schema riêng |
| Tag theo cảm tính | Nhóm chạy không phản ánh phụ thuộc thật | Định nghĩa tag và tiêu chí rõ ràng |
| Test phụ thuộc thứ tự | Chạy riêng hoặc song song bị lỗi | Tự chuẩn bị fixture và cleanup |
| Retry che flaky test | Lỗi gốc tiếp tục tồn tại | Theo dõi, tái hiện và sửa nguyên nhân |
| Mock toàn bộ hạ tầng | Không kiểm tra adapter thật | Bổ sung integration test đúng ranh giới |
| Integration test kiểm tra quá nhiều lớp | Khó xác định nguyên nhân và chạy lâu | Chia test theo ranh giới có ý nghĩa |

## 14. Quy trình TDD khi làm việc với hai nhóm test

Một vòng làm việc hiệu quả có thể như sau:

1. Xác định hành vi và chọn test nhanh phù hợp cho quy tắc đang thay đổi.
2. Viết test Red và chạy đúng test đó hoặc nhóm fast liên quan.
3. Viết mã tối thiểu để đạt Green.
4. Chạy lại fast suite để phát hiện regression nhanh.
5. Refactor và tiếp tục chạy fast suite sau mỗi thay đổi có ý nghĩa.
6. Nếu thay đổi chạm database, broker, filesystem hoặc HTTP adapter, chạy integration test tương ứng.
7. Trước khi hoàn tất nhánh hoặc pull request, chạy nhóm kiểm thử theo chính sách dự án.
8. Xem báo cáo test bị skip, fail, flaky và thời gian chạy; không chỉ nhìn trạng thái tổng thể.

Nếu integration test thất bại nhưng fast suite xanh, hãy kiểm tra ranh giới hạ tầng: migration, cấu hình, serialization, transaction, readiness hoặc phiên bản dịch vụ. Nếu fast test thất bại, bắt đầu từ logic và fixture của test đó. Phân nhóm giúp thu hẹp vùng điều tra.

## 15. Checklist thiết kế và vận hành test suite

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Tiêu chí fast và integration đã rõ chưa? | Dựa trên phụ thuộc và mục tiêu kiểm tra |
| Test có tag đúng không? | integration được dùng nhất quán cho test cần hạ tầng |
| Build tool có task riêng không? | Có lệnh chạy fast và integration rõ ràng |
| Fast suite có thể chạy thường xuyên không? | Không cần mạng hoặc hạ tầng dùng chung |
| Integration test có tài nguyên riêng không? | Database, broker, port và fixture được cô lập |
| Test có thể chạy độc lập không? | Không phụ thuộc thứ tự hoặc trạng thái test khác |
| Cleanup có đáng tin cậy không? | Tài nguyên được giải phóng cả khi test lỗi |
| CI có chạy integration suite cần thiết không? | Lỗi hạ tầng không bị trì hoãn quá lâu |
| Flaky test có owner và cách theo dõi không? | Không bị retry che giấu hoặc bỏ qua vô thời hạn |
| Báo cáo có thể phân biệt lỗi theo nhóm không? | Thấy rõ test, tag, thời gian và nguyên nhân |

## 16. Kết luận thực hành

Tách ca chạy nhanh khỏi kiểm thử phụ thuộc hạ tầng giúp TDD giữ được nhịp phản hồi ngắn mà vẫn có bằng chứng về cách ứng dụng phối hợp với database, broker và dịch vụ ngoài. Hãy dùng JUnit tags và task của build tool để chọn đúng nhóm; cô lập tài nguyên và fixture để test có thể chạy độc lập; đưa integration test quan trọng vào CI trước khi hợp nhất thay đổi.

Khi vòng Red–Green–Refactor tập trung vào logic, chạy nhóm nhanh. Khi thay đổi đi qua ranh giới hạ tầng, chạy thêm test tích hợp tương ứng. Trước khi phát hành, bảo đảm pipeline đã chạy đủ các nhóm theo rủi ro của hệ thống. Cách tổ chức này vừa giữ tốc độ phát triển vừa giảm nguy cơ chỉ có test giả lập xanh trong khi tích hợp thật đã hỏng.
