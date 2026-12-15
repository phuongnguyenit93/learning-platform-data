# Chạy kiểm thử thường xuyên trong quá trình phát triển và trên CI

TDD chỉ tạo ra phản hồi hữu ích khi nhóm chạy test đủ thường xuyên để phát hiện sai lệch ngay sau khi nó xuất hiện. Nếu viết nhiều mã rồi mới chạy test, nguyên nhân của lỗi có thể nằm trong nhiều thay đổi khác nhau và việc điều tra trở nên tốn thời gian. Ngược lại, chạy đúng nhóm test sau mỗi bước nhỏ giúp vòng Red–Green–Refactor ngắn, dễ hiểu và dễ sửa.

Việc chạy test không dừng ở máy của lập trình viên. Continuous Integration (CI) tự động xây dựng và kiểm tra thay đổi trên môi trường dùng chung khi có commit hoặc pull request. CI giúp phát hiện khác biệt môi trường, lỗi tích hợp, test phụ thuộc thứ tự và các vấn đề mà một máy cá nhân không thể đại diện. Local feedback và CI bổ trợ nhau: local test giúp phát triển nhanh; CI xác nhận thay đổi trong điều kiện nhất quán trước khi tích hợp.

Bài này trình bày cách tổ chức nhịp kiểm thử từ lúc viết một dòng mã đến khi hợp nhất thay đổi: chọn test phù hợp cho từng thời điểm, giữ phản hồi nhanh, xây pipeline theo tầng, xử lý test chập chờn và dùng kết quả CI như một cổng chất lượng có thể giải thích.

## 1. Vì sao cần chạy test thường xuyên?

Mỗi thay đổi mã có thể làm sai hành vi hiện tại, phá vỡ hợp đồng giữa hai thành phần hoặc làm lộ khác biệt giữa môi trường phát triển và môi trường triển khai. Càng để lâu mới kiểm tra, càng nhiều thay đổi có thể liên quan đến cùng một lỗi.

Chạy test thường xuyên giúp:

- Phát hiện lỗi khi ngữ cảnh thay đổi còn mới và dễ nhớ.
- Xác định chính xác test nào chuyển từ xanh sang đỏ sau một thay đổi.
- Giữ vòng Red–Green–Refactor nhỏ và có thể kiểm soát.
- Phát hiện sớm việc refactor vô tình đổi hành vi.
- Giảm thời gian chờ tích hợp và sửa lỗi trên nhánh chung.
- Tạo bằng chứng lặp lại được rằng thay đổi đáp ứng hành vi đã mô tả.
- Ngăn lỗi đã biết lan xa hơn vào các nhánh và bản phát hành.

Một test xanh không chứng minh toàn bộ hệ thống không có lỗi. Nó chỉ cung cấp bằng chứng cho những hành vi mà test đã kiểm tra trong điều kiện cụ thể. Vì vậy, tần suất chạy cần đi cùng phạm vi kiểm thử phù hợp.

## 2. Nhịp kiểm thử trong vòng Red–Green–Refactor

Một vòng TDD nhỏ thường diễn ra như sau:

1. Viết một test mô tả hành vi cụ thể và xác nhận test thất bại vì hành vi chưa được triển khai.
2. Viết lượng mã tối thiểu để test đạt.
3. Chạy lại test liên quan và xác nhận nó xanh.
4. Refactor mã và test khi cần, giữ nguyên hành vi.
5. Chạy lại các test liên quan sau refactor.
6. Tiếp tục với hành vi nhỏ kế tiếp.

Việc chạy test ở mỗi bước giúp phân biệt ba loại vấn đề:

- **Red mong đợi:** test mới thất bại vì hành vi chưa tồn tại hoặc chưa đúng.
- **Lỗi kiểm thử:** test không biên dịch, fixture sai hoặc assertion không diễn đạt điều cần kiểm tra.
- **Hồi quy:** một test trước đó đang xanh chuyển sang đỏ sau thay đổi.

Không coi lỗi biên dịch, lỗi cấu hình hoặc lỗi khởi động môi trường là bằng chứng Red hợp lệ. Trước khi triển khai, test phải chạy được và thất bại đúng tại hành vi mà nó mô tả.

Sau khi refactor, chạy lại test liên quan để bảo đảm cấu trúc thay đổi không làm hành vi đổi. Nếu một refactor nhỏ làm nhiều test không liên quan thất bại, hãy kiểm tra liệu test có đang phụ thuộc vào chi tiết triển khai hoặc trạng thái dùng chung.

## 3. Chọn phạm vi test theo thời điểm

Không phải lúc nào cũng cần chạy toàn bộ bộ test. Mục tiêu là nhận được phản hồi đủ nhanh mà vẫn kiểm tra đúng rủi ro của thay đổi.

| Thời điểm | Nhóm test nên chạy | Mục đích |
|---|---|---|
| Sau khi viết một test mới | Test mới hoặc lớp test tương ứng | Xác nhận test thực sự phát hiện hành vi thiếu. |
| Sau khi sửa logic nhỏ | Unit test liên quan | Phản hồi nhanh về quy tắc vừa thay đổi. |
| Sau refactor | Unit test của thành phần và các caller gần | Bảo đảm hành vi được giữ nguyên. |
| Trước commit | Nhóm test liên quan và kiểm tra tĩnh phù hợp | Phát hiện lỗi cục bộ trước khi chia sẻ. |
| Khi mở hoặc cập nhật pull request | Bộ kiểm tra PR của CI | Kiểm tra thay đổi trong môi trường sạch, nhất quán. |
| Trước khi tích hợp vào nhánh chính | Unit, integration, contract và acceptance test quan trọng | Xác nhận tương thích và hành vi ở các ranh giới. |
| Theo lịch hoặc ban đêm | Bộ test rộng, kiểm thử hiệu năng và các kiểm tra tốn thời gian | Tìm vấn đề ít xuất hiện hoặc cần thời gian chạy dài. |

Nếu thay đổi ảnh hưởng một quy tắc nhỏ, chạy unit test liên quan ngay. Nếu thay đổi repository, schema hoặc giao thức, cần chạy integration/contract test thích hợp trước khi kết luận. Chọn phạm vi theo phụ thuộc và rủi ro, không chỉ theo tên file vừa sửa.

## 4. Phân tầng test để cân bằng tốc độ và độ tin cậy

Một bộ test thường có nhiều tầng:

| Tầng | Phạm vi | Đặc điểm | Thời điểm chạy |
|---|---|---|---|
| Unit test | Một hàm, class hoặc quy tắc miền | Nhanh, ít phụ thuộc, dễ chẩn đoán | Liên tục trong vòng phát triển |
| Component test | Một thành phần cùng các collaborator cần thiết | Kiểm tra tương tác trong ranh giới hẹp | Sau thay đổi thành phần |
| Integration test | Kết nối giữa ứng dụng và database, broker, filesystem hoặc service | Phát hiện lỗi cấu hình và tương tác thật | Trong CI của nhánh/PR |
| Contract test | Hợp đồng giữa consumer và provider | Phát hiện thay đổi schema hoặc ngữ nghĩa giao tiếp | Khi hợp đồng hoặc adapter thay đổi |
| Acceptance test | Một tiêu chí nghiệp vụ từ góc nhìn caller | Bao phủ luồng có ý nghĩa, thường chậm hơn | Trên PR hoặc nhánh tích hợp |
| End-to-end test | Luồng xuyên nhiều hệ thống | Giá trị cao nhưng chi phí và độ chập chờn lớn | Chọn lọc trước phát hành hoặc theo lịch |

Unit test nên chiếm phần lớn các kiểm tra thường chạy trong vòng phát triển vì nó cung cấp phản hồi nhanh. Integration và acceptance test vẫn cần thiết ở những ranh giới mà unit test không thể chứng minh. Không nên ép mọi test vào một tầng chỉ để pipeline chạy nhanh hơn.

Một unit test dùng fake repository có thể kiểm tra quy tắc nghiệp vụ, nhưng không chứng minh câu SQL hoạt động với database thật. Một contract test có thể chứng minh client và provider thống nhất schema, nhưng không chứng minh cấu hình TLS trong môi trường triển khai. Hãy đặt test đúng tầng với bằng chứng cần có.

## 5. Ví dụ chạy test nhỏ trong JUnit 5

Giả sử một chính sách giảm giá áp dụng 10% khi tổng tiền đạt ngưỡng 500.000 đồng. Test nên mô tả cả ngay dưới ngưỡng, đúng ngưỡng và trên ngưỡng.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {

    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 0",
        "500000, 50000",
        "600000, 60000"
    })
    void calculatesDiscountAtAndAroundThreshold(
            String subtotalText, String expectedText) {
        BigDecimal actual = policy.discountFor(new BigDecimal(subtotalText));

        assertEquals(
            0,
            new BigDecimal(expectedText).compareTo(actual)
        );
    }
}
~~~

Khi đang phát triển chính sách này, chạy riêng lớp test hoặc phương thức test để nhận phản hồi nhanh. Sau khi thay đổi điều kiện ngưỡng, chạy lại lớp test. Trước khi commit, chạy thêm các test của use case sử dụng chính sách đó để phát hiện lỗi tích hợp ở caller.

Ví dụ dùng BigDecimal và compareTo giúp test so sánh giá trị số mà không phụ thuộc scale. Nếu scale là một phần của hợp đồng hiển thị hoặc lưu trữ, hãy kiểm tra riêng scale bằng assertion phù hợp.

## 6. Chạy test cục bộ bằng lệnh có thể lặp lại

Mỗi dự án nên có một cách chạy test chuẩn được ghi trong tài liệu đóng góp hoặc build script. Với Gradle Wrapper:

~~~bash
# Chạy toàn bộ unit test của dự án
./gradlew test

# Chạy một lớp test cụ thể
./gradlew test --tests "com.example.DiscountPolicyTest"

# Chạy một phương thức test cụ thể
./gradlew test --tests "com.example.DiscountPolicyTest.calculatesDiscountAtAndAroundThreshold"
~~~

Trên Windows PowerShell, có thể dùng:

~~~powershell
.\gradlew.bat test
.\gradlew.bat test --tests "com.example.DiscountPolicyTest"
~~~

Với Maven, các lệnh thường dùng là:

~~~bash
mvn test
mvn -Dtest=DiscountPolicyTest test
~~~

Tên task và cách chọn test phụ thuộc cấu hình build của dự án. Hãy dùng wrapper và phiên bản build tool được repository quản lý để tránh khác biệt giữa máy cá nhân và CI.

Không nên chỉ dựa vào nút Run trong IDE nếu pipeline dùng một lệnh khác. IDE có thể sử dụng classpath, biến môi trường hoặc cấu hình khác. Lệnh chuẩn của dự án giúp lập trình viên tái hiện kết quả CI dễ hơn.

## 7. Chạy test liên quan mà không bỏ sót phụ thuộc

Chạy riêng một lớp test rất nhanh, nhưng có thể bỏ sót test của caller hoặc thành phần khác dùng chung hợp đồng. Trước khi commit, cần mở rộng phạm vi theo phụ thuộc.

Ví dụ thay đổi DiscountPolicy có thể ảnh hưởng:

- DiscountPolicyTest: các quy tắc và giá trị biên.
- CheckoutServiceTest: use case có áp dụng chính sách hay không.
- InvoiceCalculationTest: tổng tiền cuối cùng.
- CheckoutAcceptanceTest: caller nhận đúng số tiền phải thanh toán.

Một quy tắc thực tế là chạy test nhỏ sau mỗi thay đổi, rồi chạy nhóm test của các thành phần phụ thuộc trước khi chia sẻ thay đổi. Nếu không rõ phụ thuộc, chạy toàn bộ unit test trước commit hoặc dựa vào công cụ chọn test có phân tích dependency đã được dự án xác minh.

Chỉ chạy các test “có vẻ liên quan” có thể bỏ sót ảnh hưởng gián tiếp. Cẩn trọng hơn với thay đổi public API, kiểu dữ liệu chung, serialization, cấu hình build hoặc schema database.

## 8. Tổ chức pipeline CI theo các bước phản hồi

Một pipeline CI có thể chia thành các giai đoạn:

1. Checkout đúng commit và thiết lập runtime.
2. Khôi phục dependency từ kho tin cậy hoặc cache có khóa phù hợp.
3. Biên dịch và kiểm tra định dạng/lint.
4. Chạy unit test.
5. Tạo báo cáo test và coverage.
6. Chạy integration/contract test cần thiết.
7. Chạy acceptance test chọn lọc.
8. Đóng gói artifact và lưu báo cáo.
9. Công bố trạng thái kiểm tra cho pull request.

Các bước độc lập có thể chạy song song để rút ngắn thời gian, nhưng phải giữ thứ tự ở những bước có phụ thuộc. Ví dụ, không chạy integration test trước khi database service sẵn sàng hoặc trước khi migration hoàn tất.

Pipeline nên ưu tiên các lỗi rẻ và dễ chẩn đoán ở đầu. Nếu code không biên dịch, không cần khởi động cả cụm dịch vụ để phát hiện điều đó. Nếu unit test đã thất bại, nhóm có thể dừng các stage tốn kém hơn trừ khi vẫn cần thu thập báo cáo bổ sung.

## 9. Ví dụ workflow CI cho Gradle và JUnit 5

Ví dụ dưới đây minh họa một workflow GitHub Actions chạy trên pull request và push vào nhánh chính. Tên nhánh, phiên bản Java và cấu hình cache cần được điều chỉnh theo repository.

~~~yaml
name: Java CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Run tests
        run: ./gradlew test

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: |
            **/build/reports/tests/**
            **/build/test-results/**
~~~

Workflow này minh họa những yếu tố cơ bản: chạy trong môi trường sạch, dùng phiên bản JDK rõ ràng, dùng Gradle Wrapper và lưu báo cáo kể cả khi test thất bại. Trong dự án thực tế, có thể tách unit và integration test thành job riêng, thêm database service, contract verification hoặc kiểm tra bảo mật.

Không nên sao chép nguyên workflow mà không xem quyền của action, chính sách pin phiên bản, runner, secret và yêu cầu bảo mật của tổ chức. CI là một phần của chuỗi cung ứng phần mềm; action bên thứ ba và credential cần được quản lý như dependency có rủi ro.

## 10. Giữ môi trường CI nhất quán với môi trường phát triển

Một test có thể xanh trên máy cá nhân nhưng đỏ trên CI do khác biệt môi trường. Những nguồn sai khác thường gặp:

- Phiên bản JDK hoặc build tool khác nhau.
- Locale, timezone hoặc encoding mặc định khác nhau.
- Hệ điều hành phân biệt chữ hoa/chữ thường khác nhau.
- Working directory khác nhau.
- Biến môi trường hoặc cấu hình thiếu.
- Database, broker hoặc service test không cùng phiên bản.
- Thứ tự chạy hoặc chạy song song làm lộ trạng thái dùng chung.
- Dependency tải về khác phiên bản do không khóa hoặc không kiểm soát.

Cách giảm sai khác:

- Dùng Gradle/Maven Wrapper và khai báo Java toolchain.
- Khóa phiên bản dependency theo quy ước dự án.
- Cố định locale/timezone khi chúng ảnh hưởng kết quả.
- Dùng UTF-8 tường minh cho dữ liệu văn bản.
- Dùng fixture xác định và dữ liệu riêng cho từng test.
- Khởi tạo service test theo phiên bản được quản lý.
- Không dựa vào file hoặc biến môi trường tồn tại tình cờ trên máy developer.

CI nên là môi trường có thể tái tạo, không phải một máy chủ đặc biệt với trạng thái khó hiểu. Nếu test chỉ chạy được khi một người đã đăng nhập hoặc có file trong thư mục cá nhân, đó là phụ thuộc cần được loại bỏ hoặc cấu hình minh bạch.

## 11. Test phải độc lập với thứ tự và có thể chạy song song

Một test độc lập tự chuẩn bị dữ liệu, không phụ thuộc test khác đã chạy trước và dọn tài nguyên thuộc quyền sở hữu của nó. Khi test chạy song song, những giả định về thứ tự thường bị phá vỡ và lỗi tiềm ẩn xuất hiện.

Các nguyên nhân phổ biến:

- Dùng chung static mutable state.
- Cùng ghi một file hoặc thư mục.
- Dùng chung port cố định.
- Cùng sửa một bản ghi database.
- Dùng thời gian hiện tại hoặc số ngẫu nhiên không điều khiển.
- Không đóng executor, stream, server hoặc connection.
- Test phụ thuộc một biến cấu hình được test khác thay đổi.

Hãy tạo dữ liệu mới cho mỗi test, dùng TempDir cho file, cấp cổng động cho server test và cố định Clock khi kiểm tra thời gian. Với database, dùng transaction rollback hoặc schema/database riêng tùy khả năng của hệ thống. Chỉ bật parallel execution sau khi test và fixture có thể chịu được việc chạy đồng thời.

Nếu một nhóm test thật sự phải tuần tự do chia sẻ tài nguyên không thể cô lập, ghi rõ lý do và giới hạn phạm vi tuần tự. Không vô hiệu hóa chạy song song cho toàn bộ suite chỉ để che một test có trạng thái dùng chung.

## 12. Xử lý test chập chờn (flaky test)

Flaky test là test có cùng mã, dữ liệu và điều kiện nhưng lúc xanh lúc đỏ. Test chập chờn làm giảm niềm tin vào CI: nhóm có thể bắt đầu bỏ qua cảnh báo hoặc chạy lại nhiều lần cho đến khi xanh.

Nguyên nhân thường gặp:

- Đồng bộ bất đồng bộ bằng Thread.sleep.
- Phụ thuộc mạng hoặc dịch vụ bên ngoài không ổn định.
- Thời gian, timezone hoặc ngày hiện tại.
- Race condition và dữ liệu dùng chung.
- Thứ tự phần tử không được bảo đảm.
- Timeout quá ngắn.
- Tài nguyên không được dọn.
- Giới hạn rate hoặc quota của provider.

Khi phát hiện flaky test:

1. Ghi lại tên test, commit, môi trường và log.
2. Xác định test có phụ thuộc thời gian, mạng, thứ tự hoặc trạng thái chung không.
3. Cố gắng tái hiện bằng cách chạy lặp lại hoặc chạy song song.
4. Tạo điều kiện đồng bộ rõ bằng latch, barrier hoặc polling có timeout.
5. Cô lập phụ thuộc ngoài bằng stub/sandbox khi phù hợp.
6. Sửa nguyên nhân gốc và chạy lại suite liên quan.
7. Theo dõi tần suất thất bại sau khi sửa.

Không thêm retry cho test như cách xử lý mặc định. Retry có thể che lỗi race hoặc lỗi sản phẩm. Nếu một test cần retry vì phụ thuộc ngoài không thể loại bỏ, phải có lý do, giới hạn, log và người chịu trách nhiệm; trạng thái flaky vẫn cần được theo dõi.

## 13. Đồng bộ hóa test bất đồng bộ bằng điều kiện, không bằng thời gian ngủ

Ví dụ không ổn định:

~~~java
executor.submit(task);
Thread.sleep(200);
assertTrue(result.isDone());
~~~

Test giả định 200 ms là đủ trên mọi máy. Khi CI tải cao, task có thể chưa chạy; khi task hoàn tất nhanh, test lại lãng phí thời gian.

Dùng CountDownLatch hoặc Future.get với timeout:

~~~java
CountDownLatch completed = new CountDownLatch(1);

executor.submit(() -> {
    try {
        process();
    } finally {
        completed.countDown();
    }
});

assertTrue(completed.await(5, TimeUnit.SECONDS));
~~~

Timeout ở đây là giới hạn an toàn để test không treo vô hạn. Latch xác nhận sự kiện hoàn tất, thay vì suy đoán từ một khoảng chờ cố định. Trong unit test, một executor điều khiển được còn có thể giúp test tự quyết định lúc nào task được chạy.

## 14. Quản lý dữ liệu test và tài nguyên trong CI

CI thường tạo một môi trường mới cho mỗi lần chạy. Vì vậy, test phải có cách chuẩn bị dữ liệu và dọn tài nguyên rõ ràng.

Với file, dùng thư mục tạm riêng cho mỗi test. Với database, có thể dùng migration để tạo schema, fixture để nạp dữ liệu và cleanup sau test. Với broker, dùng topic/queue có tên riêng theo run hoặc test suite và dọn sau khi hoàn tất. Với server HTTP giả lập, dùng cổng động và đóng server trong lifecycle hook.

Dữ liệu test cần:

- Xác định và có thể tái tạo.
- Không phụ thuộc dữ liệu production.
- Không chứa credential hoặc thông tin cá nhân thật.
- Đủ đại diện cho trường hợp hợp lệ, biên và lỗi.
- Không bị nhiều test ghi đè lẫn nhau.
- Có cleanup hoặc cơ chế cô lập vòng đời.

Nếu integration test cần service container, cấu hình version cụ thể và health check. Đừng giả định container đã sẵn sàng ngay khi process được khởi chạy. Pipeline cần đợi điều kiện sẵn sàng có timeout và báo lỗi đủ rõ.

## 15. Dùng cache để tăng tốc mà không làm sai kết quả

Cache dependency hoặc build output có thể rút ngắn CI, nhưng cache không được trở thành nguồn chân lý. Nếu cache key quá rộng, build có thể dùng output cũ sau khi cấu hình hoặc dependency thay đổi.

Các nguyên tắc:

- Dùng cache key dựa trên file khóa dependency, wrapper hoặc cấu hình liên quan.
- Có cơ chế fallback khi cache miss.
- Không cache kết quả test như thể chúng thay thế việc chạy test.
- Không chia sẻ mutable test data giữa các workflow.
- Có thể xóa cache và chạy lại mà kết quả vẫn đúng.
- Không lưu secret trong cache hoặc artifact công khai.
- Theo dõi cache hit/miss để biết cache có thực sự giúp ích.

Build phải vẫn đúng khi không có cache. Cache chỉ tối ưu việc tải hoặc tạo lại dữ liệu có thể tái tạo; nó không được làm thay đổi logic kiểm tra hoặc bỏ qua test cần thiết.

## 16. Chạy test song song có kiểm soát

Song song hóa có thể rút ngắn thời gian pipeline khi các test độc lập. Tuy nhiên, thêm worker không luôn làm build nhanh hơn. Test tranh chấp CPU, bộ nhớ, database connection hoặc rate limit có thể chạy chậm hơn và chập chờn hơn.

Trước khi tăng mức song song, kiểm tra:

- Test có dùng tài nguyên riêng không?
- Có giới hạn connection pool hoặc số container không?
- Test có gọi dịch vụ ngoài với quota không?
- Có shared static state hoặc file path cố định không?
- Log có thể truy vết test và worker khi chạy đồng thời không?
- Mức song song có phù hợp CPU và memory của runner không?

Có thể chạy các job độc lập song song, ví dụ unit test và lint, hoặc các module không phụ thuộc nhau. Nhưng không chạy đồng thời các bước migration trên cùng database dùng chung nếu chúng có thể xung đột.

Đo thời gian thực tế trước và sau khi thay đổi. Không đánh đổi độ ổn định để lấy vài giây tiết kiệm mà không có bằng chứng.

## 17. Kiểm tra coverage và chất lượng test

Coverage cho biết phần mã nào được thực thi trong test, nhưng không cho biết assertion có kiểm tra đúng hành vi hay không. Một test gọi qua mọi dòng mã nhưng không kiểm tra kết quả có thể tạo coverage cao mà vẫn bỏ sót bug.

Khi xem coverage, hãy hỏi:

- Các quy tắc nghiệp vụ quan trọng có test không?
- Có test cho giá trị biên và lỗi không?
- Assertion có phân biệt kết quả đúng với kết quả sai không?
- Có test nào chỉ thực thi mã mà không kiểm tra điều gì có ý nghĩa không?
- Thay đổi mới có test bảo vệ hành vi vừa thêm không?
- Có vùng mã rủi ro cao nhưng chưa được kiểm tra không?

Coverage có thể là một tín hiệu và quality gate, nhưng không nên dùng một tỷ lệ duy nhất làm đại diện cho chất lượng. Ngưỡng coverage cần phù hợp với dự án và không khuyến khích viết test hình thức chỉ để đạt con số.

## 18. Báo cáo test phải giúp tìm lỗi nhanh

Một pipeline chỉ báo “failed” mà không cung cấp tên test, assertion và log sẽ khiến thời gian điều tra tăng lên. CI nên lưu báo cáo ở định dạng mà developer có thể xem và tải về.

Báo cáo hữu ích thường có:

- Tên test và lớp test.
- Expected và actual của assertion.
- Stack trace cùng nguyên nhân gốc.
- Log liên quan với correlation ID.
- Phiên bản runtime và dependency.
- Thời gian bắt đầu, thời lượng và runner.
- Artifact cần thiết để tái hiện, đã loại bỏ dữ liệu nhạy cảm.
- Phân biệt lỗi compile, setup, test assertion và teardown.

Báo cáo cần được lưu cả khi pipeline thất bại. Nếu chỉ upload artifact khi mọi test xanh, nhóm sẽ mất bằng chứng quan trọng nhất đúng lúc cần điều tra.

## 19. Xác định quality gate cho pull request

Một pull request nên có các kiểm tra bắt buộc tương ứng với rủi ro của thay đổi. Quality gate có thể gồm:

- Build và compile thành công.
- Unit test bắt buộc xanh.
- Integration/contract test liên quan xanh.
- Lint hoặc static analysis theo chính sách.
- Kiểm tra dependency/security phù hợp.
- Không có test bị bỏ qua ngoài ngoại lệ đã được phê duyệt.
- Review bắt buộc và các điều kiện repository khác.

Không nên đặt một kiểm tra tốn kém hoặc không liên quan thành required check cho mọi thay đổi nếu nó không cung cấp tín hiệu hữu ích. Ngược lại, không bỏ qua integration test khi thay đổi ảnh hưởng database hoặc giao thức chỉ vì unit test đã xanh.

Quality gate cần có chủ sở hữu và cách xử lý khi thất bại. Nếu check đỏ, developer phải biết test nào hỏng, ai có thể hỗ trợ và cách tái hiện cục bộ.

## 20. Không biến CI thành nút bấm để chạy lại cho đến khi xanh

Khi một test thất bại, chạy lại có thể giúp phân biệt lỗi nhất thời của runner với lỗi tái hiện được. Nhưng nếu cứ chạy lại đến khi xanh mà không điều tra, nhóm đang che giấu tín hiệu.

Một quy trình phù hợp:

1. Đọc báo cáo của lần chạy thất bại đầu tiên.
2. Kiểm tra test có thất bại cùng assertion hay không.
3. Nếu nghi ngờ hạ tầng, ghi nhận log và trạng thái dịch vụ.
4. Chạy lại có mục đích để kiểm tra giả thuyết.
5. Nếu test vẫn thất bại, sửa lỗi sản phẩm hoặc test.
6. Nếu test chỉ thất bại ngẫu nhiên, tạo issue và người chịu trách nhiệm xử lý flaky test.
7. Chỉ chấp nhận ngoại lệ tạm thời khi có phạm vi, lý do, thời hạn và người phê duyệt rõ.

Một lần chạy lại xanh không xóa bằng chứng lần đầu thất bại. Giữ lịch sử để nhóm theo dõi chất lượng pipeline và độ ổn định của test.

## 21. Chọn test theo thay đổi mà không tạo vùng mù

Một số build tool có thể chọn test dựa trên module, dependency hoặc lịch sử. Điều này giúp rút ngắn phản hồi nhưng có nguy cơ bỏ sót test nếu phân tích phụ thuộc không đầy đủ.

Có thể áp dụng nhiều lớp:

- Chạy test của module bị ảnh hưởng trong vòng phát triển.
- Chạy test của các module phụ thuộc trực tiếp trên PR.
- Chạy full unit suite trên nhánh tích hợp.
- Chạy contract/integration test cho ranh giới liên quan.
- Chạy bộ rộng theo lịch hoặc trước phát hành.

Nếu thay đổi ảnh hưởng kiểu dùng chung, API public, serialization, schema hoặc cấu hình toàn cục, mở rộng phạm vi test. Không nên tin vào bộ chọn test nếu dự án chưa xác minh rằng nó theo dõi đầy đủ dependency động hoặc reflection.

## 22. Phân biệt lỗi test, lỗi môi trường và lỗi sản phẩm

Khi CI đỏ, hãy xác định lỗi thuộc lớp nào trước khi sửa:

| Dấu hiệu | Khả năng | Hướng xử lý |
|---|---|---|
| Không biên dịch | Lỗi mã, dependency hoặc cấu hình build | Đọc lỗi compiler và tái hiện bằng wrapper. |
| Không khởi động service test | Setup, container, port hoặc credential | Kiểm tra health check, cấu hình và log khởi động. |
| Assertion sai ổn định | Hành vi sản phẩm hoặc expected test sai | Đối chiếu yêu cầu và dữ liệu đầu vào. |
| Chỉ lỗi khi chạy song song | Trạng thái dùng chung hoặc race condition | Cô lập tài nguyên và đồng bộ đúng cách. |
| Chỉ lỗi trên CI | Khác biệt môi trường hoặc phụ thuộc ngầm | So sánh JDK, locale, timezone, filesystem và biến môi trường. |
| Timeout không ổn định | Chờ không xác định, service chậm hoặc deadlock | Dùng tín hiệu đồng bộ, timeout hợp lý và trace. |
| Test cũ lỗi sau thay đổi API | Caller hoặc hợp đồng chưa được cập nhật | Kiểm tra dependency và cập nhật có chủ đích. |

Không sửa expected chỉ để pipeline xanh. Nếu test mô tả đúng yêu cầu, hãy sửa implementation. Nếu yêu cầu đã đổi, cập nhật test cùng với bằng chứng và review phù hợp.

## 23. Bảo vệ nhánh chính và tích hợp liên tục

Continuous Integration không chỉ là chạy test sau khi merge. Mục tiêu là tích hợp thay đổi thường xuyên để xung đột và lỗi tương thích được phát hiện sớm.

Thực hành hữu ích:

- Tạo pull request nhỏ, tập trung vào một thay đổi có thể review.
- Đồng bộ nhánh với nhánh chính thường xuyên theo quy trình dự án.
- Chạy CI cho mỗi pull request và mỗi cập nhật commit.
- Dùng required checks để ngăn merge khi kiểm tra bắt buộc thất bại.
- Tránh giữ nhánh tính năng quá lâu mà không tích hợp.
- Giữ nhánh chính ở trạng thái có thể build và test.
- Khi CI đỏ trên nhánh chính, ưu tiên khôi phục trạng thái xanh và tìm nguyên nhân.
- Ghi lại quyết định khi phải tạm thời vô hiệu hóa một test.

Tích hợp thường xuyên làm giảm khoảng cách giữa thay đổi của các thành viên. Nó cũng giúp lỗi do hai thay đổi riêng lẻ đều xanh nhưng kết hợp lại không tương thích xuất hiện sớm hơn.

## 24. Chọn lịch chạy cho test tốn thời gian

Không phải mọi test đều cần chạy ở mỗi lần lưu file. Có thể chia lịch:

| Lịch | Nội dung điển hình | Lý do |
|---|---|---|
| Khi lập trình | Unit test liên quan | Phản hồi gần như tức thì. |
| Trước commit | Unit suite và kiểm tra tĩnh nhanh | Giảm lỗi đưa lên remote. |
| Mỗi pull request | Unit, integration/contract và acceptance test quan trọng | Chặn hồi quy trước merge. |
| Sau merge vào main | Bộ test tích hợp rộng hơn và đóng gói | Kiểm tra trạng thái nhánh chung. |
| Ban đêm hoặc theo lịch | Regression rộng, performance, compatibility và test dài | Phát hiện vấn đề cần nhiều thời gian hoặc tài nguyên. |
| Trước phát hành | Bộ kiểm tra phát hành, migration, smoke và các luồng trọng yếu | Xác nhận artifact và cấu hình mục tiêu. |

Lịch phải phản ánh thời gian chạy và mức độ rủi ro. Một kiểm tra bảo mật hoặc migration có thể cần chạy trên mỗi PR nếu thay đổi thường xuyên ảnh hưởng nó. Một benchmark nặng có thể chạy theo lịch và trước phát hành, nhưng không nên bỏ qua khi thay đổi có ảnh hưởng hiệu năng lớn.

## 25. Quy trình làm việc hằng ngày kết hợp local test và CI

Một quy trình thực tế có thể như sau:

1. Kéo thay đổi mới nhất của nhánh làm việc và xác nhận build hiện tại.
2. Chọn một hành vi nhỏ và viết test Red.
3. Chạy test mới để xác nhận thất bại đúng lý do.
4. Viết mã tối thiểu và chạy lại test cho đến khi Green.
5. Refactor và chạy lại test liên quan.
6. Chạy nhóm test của các caller hoặc module phụ thuộc.
7. Chạy lệnh test chuẩn trước commit.
8. Commit thay đổi nhỏ, mô tả mục đích rõ ràng.
9. Mở hoặc cập nhật pull request và chờ CI chạy.
10. Đọc báo cáo của mọi check thất bại, không chỉ nhìn trạng thái tổng.
11. Sửa nguyên nhân, chạy lại local test và cập nhật pull request.
12. Chỉ merge khi required checks và review đạt điều kiện của dự án.

~~~mermaid
flowchart TD
    A[Chọn hành vi nhỏ] --> B[Viết test RED]
    B --> C[Chạy test và xác nhận lỗi đúng]
    C --> D[Viết mã tối thiểu]
    D --> E[Chạy test GREEN]
    E --> F[REFACTOR]
    F --> G[Chạy test liên quan]
    G --> H[Chạy suite trước commit]
    H --> I[Commit và mở pull request]
    I --> J[CI chạy build và test]
    J --> K{Required checks xanh?}
    K -->|Không| L[Đọc báo cáo và sửa nguyên nhân]
    L --> G
    K -->|Có| M[Review và tích hợp]
~~~

## 26. Những lỗi thường gặp khi tổ chức kiểm thử thường xuyên

- **Chỉ chạy test cuối ngày:** lỗi khó gắn với thay đổi gây ra nó.
- **Chỉ chạy test trong IDE:** kết quả không phản ánh lệnh build chuẩn của CI.
- **Chỉ có unit test:** bỏ sót lỗi database, giao thức hoặc wiring.
- **Chỉ có end-to-end test:** phản hồi chậm và khó xác định nguyên nhân.
- **Chạy toàn bộ suite sau mọi chỉnh sửa nhỏ:** vòng phản hồi chậm, khiến developer ngại chạy test.
- **Không chạy test sau refactor:** thay đổi cấu trúc có thể vô tình đổi hành vi.
- **Retry test cho đến khi xanh:** che giấu flaky test và lỗi race.
- **Bỏ qua test chập chờn:** làm giảm niềm tin vào quality gate.
- **Dùng cache thay cho kiểm thử:** pipeline có thể dùng kết quả cũ.
- **Chọn test quá hẹp:** bỏ sót caller hoặc module phụ thuộc.
- **Không lưu báo cáo khi thất bại:** mất bằng chứng để điều tra.
- **Đặt ngưỡng coverage làm mục tiêu duy nhất:** khuyến khích test hình thức.
- **CI không bảo vệ nhánh chính:** lỗi đã biết vẫn được tích hợp.
- **Không có chủ sở hữu cho pipeline:** lỗi hạ tầng và test chập chờn tồn tại kéo dài.

## 27. Checklist review quy trình chạy test

**Trong quá trình phát triển**

- [ ] Test mới được chạy và xác nhận Red đúng lý do chưa?
- [ ] Test liên quan được chạy ngay sau khi triển khai Green chưa?
- [ ] Test đã chạy lại sau refactor chưa?
- [ ] Các caller và module phụ thuộc đã được kiểm tra trước commit chưa?
- [ ] Dữ liệu, thời gian và tài nguyên test có xác định và độc lập không?
- [ ] Lệnh chạy local có giống lệnh chuẩn của dự án không?

**Trên CI**

- [ ] CI chạy trên môi trường sạch với phiên bản runtime/build tool rõ ràng không?
- [ ] Unit test nhanh được chạy trước các stage tốn kém không?
- [ ] Integration, contract và acceptance test được chọn theo rủi ro không?
- [ ] Báo cáo test được lưu ngay cả khi pipeline thất bại không?
- [ ] Test chạy song song có cô lập tài nguyên không?
- [ ] Cache có thể bị xóa mà build vẫn đúng không?
- [ ] Flaky test có được theo dõi và có người chịu trách nhiệm không?
- [ ] Required checks bảo vệ nhánh chính và pull request không?
- [ ] Ngoại lệ bỏ qua test có lý do, phạm vi và thời hạn không?

**Cải thiện liên tục**

- [ ] Thời gian phản hồi của từng tầng có được đo không?
- [ ] Nhóm biết test nào chậm nhất và vì sao không?
- [ ] Test trùng lặp hoặc ít giá trị có được xem xét không?
- [ ] Coverage được dùng như tín hiệu cùng với chất lượng assertion không?
- [ ] Pipeline có được điều chỉnh khi kiến trúc hoặc rủi ro thay đổi không?

Chạy kiểm thử thường xuyên giúp TDD giữ được nhịp phản hồi ngắn: test Red xác nhận điều còn thiếu, Green xác nhận giải pháp tối thiểu và Refactor bảo vệ hành vi khi cải thiện cấu trúc. Local test hỗ trợ quyết định nhanh trong từng bước; CI kiểm tra thay đổi trên môi trường nhất quán và bảo vệ nhánh tích hợp. Khi test được phân tầng hợp lý, dữ liệu xác định, báo cáo dễ điều tra và flaky test được xử lý tận gốc, nhóm có thể tích hợp thường xuyên mà vẫn duy trì niềm tin vào chất lượng của phần mềm.
