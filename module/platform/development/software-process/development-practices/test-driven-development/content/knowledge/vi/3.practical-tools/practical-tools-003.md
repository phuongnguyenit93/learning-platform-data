# Chạy kiểm thử bằng IDE, dòng lệnh và bộ chạy tự động

Trong chương **Công cụ thực hành** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, Test-Driven Development (TDD) dựa vào phản hồi nhanh và lặp lại được. Người phát triển cần biết cách chạy một kiểm thử riêng, chạy toàn bộ bộ kiểm thử và để hệ thống tự động xác nhận thay đổi. Với JUnit, ta có thể thực hiện những việc này từ IDE, công cụ dòng lệnh như Gradle hoặc Maven, và quy trình tích hợp liên tục (CI).

Ba cách chạy có vai trò bổ sung cho nhau. IDE thuận tiện khi viết, đọc lỗi và gỡ lỗi. Dòng lệnh giúp chạy đúng tác vụ mà nhóm sử dụng trong môi trường xây dựng. Bộ chạy tự động thực hiện các kiểm tra theo quy tắc thống nhất mỗi khi mã được đẩy lên kho hoặc có yêu cầu hợp nhất. Dù dùng cách nào, kết quả cần trả lời được câu hỏi: kiểm thử nào đã chạy, kiểm thử nào thất bại và vì sao?

## Chuẩn bị dự án và bộ kiểm thử

Một dự án Java dùng JUnit thường có mã sản phẩm và mã kiểm thử ở hai vùng riêng:

~~~text
project/
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/checkout/
│   │           └── ShippingFeeCalculator.java
│   └── test/
│       └── java/
│           └── com/example/checkout/
│               └── ShippingFeeCalculatorTest.java
├── build.gradle
└── gradlew
~~~

Với Maven, thư mục mã nguồn cũng thường là **src/main/java** và **src/test/java**, còn cấu hình dự án nằm trong **pom.xml**. Mã kiểm thử phải được đặt trong test source set để công cụ xây dựng biên dịch và chạy đúng dependency dành cho kiểm thử.

Ví dụ, một lớp kiểm thử JUnit 5 có thể chứa:

~~~java
package com.example.checkout;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    @Test
    void waivesStandardFeeAtThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(0, calculator.calculate(500_000, false));
    }
}
~~~

Trước khi chạy, hãy xác nhận dự án đã khai báo JUnit Jupiter và bộ chạy tương ứng đã được cấu hình. Với Gradle, tác vụ **test** cần sử dụng JUnit Platform, thường qua **useJUnitPlatform()**. Với Maven, cấu hình Surefire phải hỗ trợ JUnit Platform. Nhiều dự án đã thiết lập sẵn các phần này; hãy theo cấu hình hiện có của dự án.

## Chạy kiểm thử từ IDE

Các IDE Java phổ biến như IntelliJ IDEA, Eclipse và Visual Studio Code có thể nhận diện kiểm thử JUnit, hiển thị trạng thái và cho phép chạy lại trực tiếp trong trình soạn thảo. Tên nút hoặc vị trí thao tác có thể khác theo phiên bản và tiện ích mở rộng, nhưng quy trình cơ bản tương tự.

1. Mở dự án bằng cách chọn thư mục gốc hoặc tệp cấu hình Gradle/Maven để IDE nhận diện đúng module và dependency.
2. Chờ IDE đồng bộ cấu hình và hoàn tất lập chỉ mục. Nếu JUnit chưa được nhận diện, kiểm tra dependency và tải lại dự án từ Gradle hoặc Maven.
3. Mở lớp kiểm thử. IDE thường hiển thị biểu tượng chạy bên cạnh lớp hoặc phương thức có annotation **@Test**.
4. Chạy phương thức đang viết để nhận phản hồi nhanh. Khi cần kiểm tra tương tác giữa nhiều hành vi, chạy cả lớp hoặc package kiểm thử.
5. Đọc bảng kết quả. Chọn một kiểm thử thất bại để xem thông báo assertion, giá trị mong đợi, giá trị thực tế và stack trace.
6. Đặt breakpoint và chọn Debug khi cần theo dõi luồng thực thi. Sau khi sửa mã, chạy lại kiểm thử thất bại rồi chạy tập kiểm thử rộng hơn.

Trong IntelliJ IDEA, thao tác thường bắt đầu từ biểu tượng Run cạnh phương thức hoặc lớp kiểm thử; kết quả xuất hiện trong cửa sổ Run. Trong Eclipse, có thể chọn lớp hoặc phương thức rồi dùng **Run As → JUnit Test**; kết quả hiển thị trong JUnit view. Trong Visual Studio Code, cần cài tiện ích Java hỗ trợ kiểm thử, mở Test Explorer hoặc dùng các biểu tượng chạy bên cạnh phương thức. Nếu IDE không hiện các biểu tượng này, kiểm tra tiện ích, JDK được chọn, source folder và việc IDE đã tải lại cấu hình build hay chưa.

IDE đặc biệt hữu ích khi đang ở bước Red hoặc Green của TDD: chạy một phương thức giúp vòng lặp ngắn. Tuy nhiên, trước khi kết thúc công việc, vẫn nên chạy bộ kiểm thử bằng tác vụ chuẩn của dự án để xác nhận môi trường IDE không che giấu lỗi cấu hình.

## Chạy kiểm thử từ dòng lệnh

Dòng lệnh cung cấp cách chạy nhất quán giữa máy phát triển và máy CI. Ưu tiên dùng Gradle Wrapper (**gradlew** hoặc **gradlew.bat**) hay Maven Wrapper (**mvnw** hoặc **mvnw.cmd**) nếu dự án đã cung cấp. Wrapper chọn phiên bản công cụ được dự án khai báo, giảm khác biệt do mỗi máy cài một phiên bản riêng.

### Với Gradle

Từ thư mục gốc của dự án, chạy toàn bộ kiểm thử:

~~~bash
./gradlew test
~~~

Trên Windows PowerShell:

~~~powershell
.\gradlew.bat test
~~~

Chạy riêng một lớp kiểm thử để nhận phản hồi nhanh:

~~~bash
./gradlew test --tests "com.example.checkout.ShippingFeeCalculatorTest"
~~~

Có thể lọc đến một phương thức kiểm thử:

~~~bash
./gradlew test --tests "com.example.checkout.ShippingFeeCalculatorTest.waivesStandardFeeAtThreshold"
~~~

Nếu dự án nhiều module, chỉ định tác vụ của module cần kiểm tra, ví dụ:

~~~bash
./gradlew :checkout:test
~~~

Gradle thường ghi báo cáo HTML tại **build/reports/tests/test/index.html** và kết quả XML trong **build/test-results/test/**. Báo cáo HTML giúp xem tổng quan số kiểm thử thành công, thất bại hoặc bị bỏ qua; XML thường được hệ thống CI đọc để tổng hợp kết quả.

### Với Maven

Chạy toàn bộ kiểm thử trong dự án:

~~~bash
mvn test
~~~

Chạy một lớp:

~~~bash
mvn -Dtest=ShippingFeeCalculatorTest test
~~~

Chạy một phương thức trong lớp:

~~~bash
mvn -Dtest=ShippingFeeCalculatorTest#waivesStandardFeeAtThreshold test
~~~

Với dự án nhiều module, có thể chạy module mục tiêu cùng các module phụ thuộc bằng tùy chọn **-pl** và **-am**, chẳng hạn:

~~~bash
mvn -pl checkout -am test
~~~

Maven Surefire thường lưu báo cáo tại **target/surefire-reports/**. Hãy mở báo cáo tương ứng để xem tên kiểm thử, thông báo lỗi và stack trace.

Tên package, module và phương thức trong các lệnh trên chỉ là ví dụ; thay chúng bằng tên thực tế của dự án. Nếu dự án dùng wrapper, thay **mvn** bằng lệnh wrapper tương ứng. Khi cần biết tác vụ đang làm gì, có thể bật mức log chi tiết của công cụ, nhưng hãy ưu tiên đọc thông báo lỗi đầu tiên có ý nghĩa thay vì chỉ nhìn phần cuối của log.

## Đưa kiểm thử vào bộ chạy tự động

Bộ chạy tự động trong CI thực hiện các bước xây dựng và kiểm thử trên một máy do hệ thống quản lý. Nó thường được kích hoạt khi có commit mới hoặc khi mở/cập nhật pull request. Nhờ vậy, mỗi thay đổi được kiểm tra bằng một quy trình có thể lặp lại và nhóm nhận được kết quả trước khi hợp nhất mã.

Một workflow GitHub Actions đơn giản cho dự án Gradle có thể như sau. Lưu nội dung vào **.github/workflows/tests.yml**:

~~~yaml
name: tests

on:
  push:
  pull_request:

jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - name: Get source code
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Run unit tests
        run: ./gradlew test

      - name: Save test report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-test-report
          path: build/reports/tests/test/
~~~

Phiên bản Java trong ví dụ phải khớp với phiên bản dự án yêu cầu. Nếu dự án dùng Maven, bước chạy kiểm thử có thể dùng **mvn -B test** hoặc Maven Wrapper; cần bảo đảm môi trường CI có Maven và cấu hình JUnit tương ứng. Với dự án nhiều module, chọn tác vụ hoặc module phù hợp thay vì mặc định chạy nhầm một phần mã.

Một workflow kiểm thử thường có các phần sau:

- **Lấy mã nguồn:** checkout đúng commit đang được kiểm tra.
- **Chuẩn bị môi trường:** cài JDK và cấu hình phiên bản Gradle/Maven phù hợp.
- **Xây dựng và chạy kiểm thử:** biên dịch mã sản phẩm, biên dịch mã kiểm thử và thực thi các test task.
- **Lưu kết quả:** giữ báo cáo để người phát triển có thể xem nguyên nhân khi job thất bại.
- **Trả trạng thái:** báo thành công hoặc thất bại về commit hay pull request.

Trong cài đặt kho mã, nhóm có thể yêu cầu job kiểm thử phải thành công trước khi cho phép hợp nhất pull request. Điều này biến bộ kiểm thử thành một cổng chất lượng có thể kiểm tra được. Khi job thất bại, hãy xem log và báo cáo của đúng commit; không nên hợp nhất chỉ vì một lần chạy lại tình cờ thành công mà chưa hiểu nguyên nhân.

## Kết hợp IDE, dòng lệnh và CI trong chu trình TDD

Ba cách chạy nên được dùng theo nhịp công việc:

| Thời điểm | Cách chạy phù hợp | Mục đích |
|---|---|---|
| Viết một kiểm thử mới | Chạy phương thức trong IDE hoặc lọc một test từ dòng lệnh | Xác nhận kiểm thử thất bại vì hành vi chưa được cài đặt |
| Viết mã để đạt Green | Chạy lại kiểm thử vừa thêm | Kiểm tra thay đổi nhỏ nhất đã đáp ứng ví dụ |
| Trước và sau Refactor | Chạy toàn bộ bộ kiểm thử liên quan | Bảo đảm các hành vi đã có vẫn đúng |
| Trước khi tạo commit hoặc pull request | Chạy tác vụ chuẩn từ dòng lệnh | Kiểm tra bằng cấu hình build của dự án |
| Khi đẩy mã hoặc mở pull request | Để CI chạy tự động | Xác nhận thay đổi trong môi trường thống nhất của nhóm |

Ví dụ, khi thêm quy tắc miễn phí giao hàng tại ngưỡng, người phát triển có thể viết **waivesStandardFeeAtThreshold()** và chạy riêng phương thức từ IDE. Nếu assertion thất bại vì phí thực tế vẫn là 30.000 đồng trong khi mong đợi là 0, ta có trạng thái Red có ý nghĩa. Sau khi sửa điều kiện, chạy lại phương thức để đạt Green. Tiếp theo, chạy cả lớp và toàn bộ tác vụ kiểm thử để phát hiện ảnh hưởng đến hành vi cũ. Khi tạo pull request, CI thực hiện lại tác vụ chuẩn và lưu báo cáo để người đánh giá xem được kết quả.

Cách làm này giữ phản hồi ở mức nhanh trong lúc phát triển, đồng thời vẫn có một lần xác nhận rộng và lặp lại được trước khi thay đổi được hợp nhất.

## Đọc kết quả và xử lý lỗi thường gặp

Một bộ chạy thường phân loại kiểm thử thành các trạng thái như thành công, thất bại, lỗi thực thi hoặc bị bỏ qua. Cách gọi cụ thể thay đổi theo công cụ, nhưng cần phân biệt nguyên nhân để chọn bước xử lý.

| Dấu hiệu | Ý nghĩa thường gặp | Cách kiểm tra |
|---|---|---|
| Assertion failed | Kiểm thử đã chạy nhưng kết quả không khớp mong đợi | Đọc expected/actual, kiểm tra quy tắc nghiệp vụ và dữ liệu đầu vào |
| Compilation error | Mã sản phẩm hoặc mã kiểm thử không biên dịch được | Sửa cú pháp, kiểu dữ liệu, import hoặc dependency; đây chưa phải một lần Red hợp lệ |
| No tests found | Bộ chạy không phát hiện kiểm thử | Kiểm tra annotation **@Test**, tên lớp, source set, test engine và bộ lọc lệnh |
| IDE chạy được nhưng CLI thất bại | Cấu hình hoặc môi trường giữa hai cách chạy khác nhau | Đồng bộ JDK, cấu hình build, dependency và thư mục làm việc |
| Chỉ CI thất bại | Máy CI có thể khác máy phát triển về JDK, hệ điều hành, locale, múi giờ hoặc biến môi trường | Đọc log CI, tái tạo môi trường tương ứng và loại bỏ phụ thuộc không ổn định |
| Kiểm thử lúc đạt lúc thất bại | Kiểm thử có thể phụ thuộc thời gian, mạng, thứ tự chạy hoặc trạng thái dùng chung | Cô lập dữ liệu, kiểm soát thời gian/ngẫu nhiên và thay phụ thuộc bên ngoài bằng test double khi phù hợp |

Khi một kiểm thử thất bại, hãy mở phần stack trace đầu tiên trỏ đến mã dự án và xem assertion liên quan. Nếu lỗi phát sinh trong bước khởi tạo hoặc truy cập dịch vụ bên ngoài, xác định đó là lỗi môi trường hay hành vi cần kiểm tra. Một lần chạy thất bại vì không kết nối được cơ sở dữ liệu không chứng minh rằng assertion nghiệp vụ đã phát hiện lỗi.

Nếu một kiểm thử chỉ thất bại khi chạy cùng cả bộ, hãy kiểm tra trạng thái dùng chung, dữ liệu tĩnh, thứ tự thực thi và tài nguyên không được giải phóng. Kiểm thử đơn vị nên độc lập để có thể chạy riêng hoặc theo thứ tự khác nhau mà vẫn cho kết quả giống nhau.

Không nên bỏ qua kiểm thử thất bại, tắt test task hoặc đổi assertion chỉ để làm CI xanh. Nếu quy tắc nghiệp vụ đã thay đổi, cập nhật ví dụ và kết quả mong đợi có chủ đích, đồng thời ghi nhận lý do. Nếu lỗi là do môi trường, sửa cấu hình hoặc cô lập phụ thuộc để lần chạy sau có thể tái hiện.

## Thực hành để nhận phản hồi nhanh và tin cậy

- Chạy phương thức hoặc lớp nhỏ trong IDE khi đang phát triển một hành vi.
- Chạy toàn bộ kiểm thử liên quan sau mỗi thay đổi có ảnh hưởng đến nhiều hành vi.
- Dùng Gradle/Maven Wrapper và cùng phiên bản JDK với cấu hình của nhóm.
- Trước khi gửi thay đổi, chạy tác vụ kiểm thử chuẩn từ dòng lệnh.
- Để CI tự chạy trên commit và pull request; lưu báo cáo khi có lỗi.
- Khi kết quả giữa IDE, máy cá nhân và CI khác nhau, so sánh môi trường và lệnh thực tế trước khi sửa mã.
- Giữ kiểm thử nhanh, độc lập và xác định; dùng test double để kiểm soát phụ thuộc khi kiểm thử đơn vị cần phản hồi tức thời.

Có thể dùng độ bao phủ mã để nhận biết những phần chưa được thực thi, nhưng tỷ lệ bao phủ cao không tự chứng minh rằng các kết quả mong đợi đã được kiểm tra đúng. Hãy đánh giá chất lượng qua các hành vi có ý nghĩa, trường hợp biên và khả năng phát hiện thay đổi sai.

Trong TDD, công cụ chạy kiểm thử là một phần của vòng phản hồi. IDE giúp thử nhanh từng ví dụ, dòng lệnh xác nhận tác vụ xây dựng chuẩn, còn CI lặp lại việc xác nhận trên mỗi thay đổi được chia sẻ. Khi ba cách chạy cho kết quả nhất quán và báo cáo đủ rõ để truy nguyên lỗi, nhóm có thể phát triển từng bước nhỏ và tự tin cải thiện thiết kế.
