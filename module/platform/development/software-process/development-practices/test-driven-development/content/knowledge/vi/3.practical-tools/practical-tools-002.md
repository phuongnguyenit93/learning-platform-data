# Tổ chức mã sản phẩm và mã kiểm thử trong Maven hoặc Gradle

Trong Test-Driven Development (TDD), test cần được chạy thường xuyên để cung cấp phản hồi nhanh sau mỗi thay đổi. Cấu trúc dự án và cấu hình build quyết định công cụ tìm thấy mã sản phẩm, mã kiểm thử, tài nguyên và thư viện nào. Nếu đặt test sai thư mục hoặc khai báo phụ thuộc sai phạm vi, test có thể không được biên dịch, không được chạy hoặc vô tình đưa thư viện kiểm thử vào ứng dụng khi phát hành.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, nơi người học thực hành chu trình Red–Green–Refactor, sử dụng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh và thay đổi mã an toàn. Chương **Công cụ thực hành** tập trung vào cách tổ chức mã sản phẩm và mã kiểm thử bằng hai công cụ build Java phổ biến là Maven và Gradle.

## 1. Vì sao cần tách mã sản phẩm và mã kiểm thử?

Mã sản phẩm (production code) tạo nên chức năng được đóng gói và triển khai. Mã kiểm thử (test code) xác nhận hành vi của mã sản phẩm trong những điều kiện đã xác định. Hai loại mã có mục đích và phụ thuộc khác nhau:

- Mã sản phẩm chứa lớp, giao diện, dịch vụ và tài nguyên cần có khi ứng dụng chạy.
- Mã kiểm thử chứa test JUnit, test fixture, dữ liệu mẫu và các test double chỉ phục vụ việc kiểm tra.
- Thư viện kiểm thử như JUnit thường chỉ cần khi biên dịch hoặc chạy test, không cần trong ứng dụng được triển khai.

Tách hai phần giúp bản phát hành không mang theo lớp test và thư viện chỉ dùng cho test; người phát triển cũng dễ tìm mã, xác định phạm vi test và chạy bộ kiểm thử phù hợp. Cấu trúc rõ ràng còn giúp TDD diễn ra tự nhiên: tạo test trong vùng test, chạy nó, bổ sung mã trong vùng sản phẩm, rồi chạy lại để kiểm tra hành vi.

## 2. Cấu trúc thư mục Java mặc định

Maven và Gradle Java Plugin cùng sử dụng quy ước thư mục phổ biến dưới đây. Với một dự án đơn mô-đun, cấu trúc cơ bản có thể là:

```text
shipping-service/
├── pom.xml                  # Maven; hoặc build.gradle / build.gradle.kts
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/shipping/
│   │   │       ├── ShippingFeeCalculator.java
│   │   │       └── ShippingService.java
│   │   └── resources/
│   │       └── application.properties
│   └── test/
│       ├── java/
│       │   └── com/example/shipping/
│       │       ├── ShippingFeeCalculatorTest.java
│       │       └── ShippingServiceTest.java
│       └── resources/
│           └── shipping-rules-test.json
└── target/ hoặc build/      # Kết quả sinh ra khi build
```

Ý nghĩa của từng vùng:

| Đường dẫn | Nội dung | Khi nào được dùng |
|---|---|---|
| `src/main/java` | Mã Java sản phẩm | Được biên dịch để tạo ứng dụng hoặc thư viện |
| `src/main/resources` | Tài nguyên sản phẩm như cấu hình, mẫu hoặc tệp dữ liệu | Được đưa vào classpath của ứng dụng |
| `src/test/java` | Mã test, test fixture và test double | Được biên dịch và chạy trong tác vụ kiểm thử |
| `src/test/resources` | Dữ liệu chỉ dành cho test | Được đưa vào classpath khi chạy test |
| `target/` (Maven), `build/` (Gradle) | Lớp đã biên dịch, báo cáo và gói đầu ra | Do công cụ build tạo ra; không phải nơi viết mã nguồn |

Thư mục package trong `src/test/java` thường phản chiếu package trong `src/main/java`. Ví dụ, `ShippingFeeCalculatorTest` nằm cùng package `com.example.shipping` với `ShippingFeeCalculator`. Cách đặt này giúp người đọc tìm test tương ứng nhanh và cho phép test truy cập thành viên có phạm vi package khi đó là chủ đích thiết kế. Không cần sao chép nguyên cấu trúc nếu một test bao phủ nhiều lớp; hãy chọn package phản ánh hành vi đang kiểm tra.

Không đặt test JUnit trong `src/main/java`: làm vậy khiến mã kiểm thử bị xem như mã sản phẩm và có thể làm thư viện JUnit trở thành phụ thuộc biên dịch của ứng dụng. Cũng không đặt mã sản phẩm trong `src/test/java`, vì nó sẽ không được đóng gói như mã chính.

## 3. Tổ chức lớp test và tài nguyên test

Một quy ước dễ duy trì là đặt tên lớp test theo lớp hoặc hành vi sản phẩm mà nó kiểm tra, ví dụ:

| Mã sản phẩm | Lớp test gợi ý | Trọng tâm |
|---|---|---|
| `ShippingFeeCalculator` | `ShippingFeeCalculatorTest` | Quy tắc tính phí, ngưỡng khối lượng và dữ liệu không hợp lệ |
| `ShippingService` | `ShippingServiceTest` | Luồng nghiệp vụ và tương tác với các phụ thuộc |
| `AddressParser` | `AddressParserTest` | Định dạng đầu vào, giá trị thiếu và trường hợp biên |

Nên nhóm test theo hành vi có ý nghĩa. Một test có tên như `calculatesExpressFeeAtWeightBoundary` cho người đọc biết điều kiện và kết quả đang được xác nhận. Tránh đặt tên chung chung như `test1`, `checkData` hoặc gom mọi hành vi của cả ứng dụng vào một lớp test duy nhất.

Đặt dữ liệu kiểm thử trong `src/test/resources` khi dữ liệu đủ lớn, cần giữ nguyên định dạng hoặc được nhiều test dùng chung. Ví dụ: JSON mô phỏng phản hồi API, CSV chứa dữ liệu mẫu, hoặc tệp cấu hình dành riêng cho test. Tên tệp nên cho biết mục đích. Với dữ liệu nhỏ, đơn giản và chỉ dùng một lần, khai báo trực tiếp trong test thường dễ đọc hơn.

Test fixture là trạng thái và dữ liệu được chuẩn bị để thực hiện test. Có thể tạo fixture bằng hàm trợ giúp, builder hoặc factory trong vùng test. Nếu nhiều test cần cùng một quy trình chuẩn bị, hãy trích xuất phần dùng chung nhưng giữ dữ liệu quan trọng của từng test dễ nhận biết. Tránh một fixture quá tổng quát với nhiều cờ tùy chọn khiến người đọc khó biết trạng thái thực tế.

## 4. Cấu hình Maven

Maven dùng `pom.xml` để khai báo thông tin dự án, phụ thuộc và plugin. Theo quy ước mặc định, Maven biên dịch mã trong `src/main/java`, biên dịch test trong `src/test/java`, rồi chạy test ở pha `test` của lifecycle.

Ví dụ dưới đây khai báo JUnit Jupiter trong phạm vi `test` và cấu hình Maven Surefire để chạy JUnit 5:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>shipping-service</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Trong ví dụ:

- `maven.compiler.release` chọn phiên bản Java mục tiêu; hãy đồng bộ với JDK và yêu cầu triển khai của dự án.
- `junit-jupiter` cung cấp API và engine JUnit Jupiter cần thiết cho test JUnit 5.
- `<scope>test</scope>` giới hạn phụ thuộc JUnit ở quá trình biên dịch và chạy test. Nó không được đưa vào classpath runtime của mã sản phẩm khi đóng gói thông thường.
- Maven Surefire chạy unit test trong pha `test`. Phiên bản plugin đủ mới có hỗ trợ nền tảng JUnit 5.

Các phiên bản trong ví dụ là phiên bản minh họa có thể dùng cùng nhau; dự án thực tế nên quản lý phiên bản tập trung và tuân theo phiên bản JDK, thư viện đã được nhóm lựa chọn. Khi dự án đã có `pom.xml`, hãy bổ sung phần cấu hình cần thiết vào cấu trúc hiện tại thay vì tạo một cấu hình cạnh tranh.

### Chạy test bằng Maven

```bash
# Biên dịch mã chính, biên dịch test và chạy unit test
mvn test

# Chạy một lớp test cụ thể
mvn -Dtest=ShippingFeeCalculatorTest test

# Chạy các bước xác minh và đóng gói tiếp theo trong lifecycle
mvn verify
```

Maven thực hiện các pha trước `test` như kiểm tra dự án, xử lý tài nguyên và biên dịch. Nếu test thất bại, lệnh trả mã lỗi khác không và báo cáo được lưu dưới `target/surefire-reports`. `mvn package` cũng đi qua pha `test`, vì vậy test thông thường sẽ chạy trước khi tạo gói.

Theo quy ước Surefire mặc định, các tên như `ShippingFeeCalculatorTest` được nhận diện là test. Nếu dùng quy ước tên khác, cần cấu hình includes/excludes tương ứng; đừng giả định một lớp có hậu tố tùy ý sẽ tự động được chạy.

## 5. Cấu hình Gradle

Gradle Java Plugin cũng nhận diện `src/main/java`, `src/main/resources`, `src/test/java` và `src/test/resources` theo mặc định. Cấu hình dự án thường nằm trong `build.gradle` (Groovy DSL) hoặc `build.gradle.kts` (Kotlin DSL). Ví dụ sau dùng Kotlin DSL:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

Ý nghĩa của cấu hình:

- Plugin `java` tạo các source set và tác vụ biên dịch, kiểm thử, đóng gói theo quy ước Java.
- `testImplementation` thêm JUnit vào classpath biên dịch của test. Cấu hình này kế thừa các phụ thuộc cần thiết từ mã chính và chỉ phục vụ source set test.
- `testRuntimeOnly` cung cấp JUnit Platform Launcher khi Gradle khởi chạy test; phiên bản launcher cần tương thích với phiên bản JUnit Platform của JUnit Jupiter.
- `useJUnitPlatform()` yêu cầu tác vụ `test` dùng JUnit Platform để khám phá và chạy test JUnit Jupiter.
- `mavenCentral()` là nơi Gradle tìm các phụ thuộc được khai báo. Dự án có thể dùng repository nội bộ theo chính sách của tổ chức.

Nếu dự án dùng Groovy DSL, cấu hình tương đương có dạng:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

test {
    useJUnitPlatform()
}
```

Gradle phân biệt nhiều cấu hình phụ thuộc. `implementation` dành cho thư viện mã chính cần; `testImplementation` dành cho thư viện mà mã test sử dụng; `testRuntimeOnly` dành cho thành phần chỉ cần khi chạy test nhưng không cần để biên dịch test. Chọn cấu hình hẹp nhất phù hợp với cách dùng để classpath rõ ràng.

### Chạy test bằng Gradle

```bash
# Chạy toàn bộ test thuộc source set test mặc định
./gradlew test

# Chạy các bước kiểm tra được nhóm vào lifecycle check
./gradlew check

# Chạy một lớp test cụ thể
./gradlew test --tests "com.example.shipping.ShippingFeeCalculatorTest"
```

Trên Windows, có thể dùng `gradlew.bat` thay cho `./gradlew`. Gradle lưu báo cáo test HTML và XML dưới `build/reports/tests/test` và `build/test-results/test`. Tác vụ `check` phụ thuộc vào tác vụ `test` trong cấu hình Java mặc định, nên thường được dùng trong kiểm tra CI.

## 6. Tổ chức phụ thuộc và tài nguyên đúng phạm vi

Khi thêm thư viện, hãy xác định nó phục vụ mã sản phẩm hay chỉ phục vụ kiểm thử. Bảng sau tóm tắt các lựa chọn thường gặp:

| Mục đích | Maven | Gradle |
|---|---|---|
| Thư viện được mã chính sử dụng | `compile` (mặc định; thường không cần ghi rõ) | `implementation` |
| Thư viện dùng để biên dịch và chạy test | `test` | `testImplementation` |
| Thành phần chỉ cần lúc chạy test | Nằm trong classpath test của scope `test` | `testRuntimeOnly` |

Ví dụ, JUnit được gọi trực tiếp trong lớp test nên dùng `test` trong Maven hoặc `testImplementation` trong Gradle. Maven dùng một scope `test` cho cả biên dịch và chạy test; Gradle tách riêng `testImplementation` và `testRuntimeOnly`. `compile` và `implementation` cùng mô tả phụ thuộc của mã chính nhưng không hoàn toàn tương đương về cách công khai phụ thuộc cho dự án tiêu thụ. Một JDBC driver mà ứng dụng cần khi chạy thuộc cấu hình runtime của ứng dụng, không nên khai báo là test dependency chỉ vì một số test cũng dùng nó.

Tương tự, đặt tệp cấu hình mặc định của ứng dụng trong `src/main/resources`; đặt dữ liệu mô phỏng, tệp JSON mẫu hoặc cấu hình chỉ dành cho test trong `src/test/resources`. Nếu đặt nhầm dữ liệu test trong vùng main, dữ liệu đó có thể đi vào gói phát hành. Nếu đặt nhầm cấu hình sản phẩm trong vùng test, ứng dụng đóng gói có thể thiếu tài nguyên cần thiết.

Không lưu mật khẩu, token hoặc thông tin xác thực thật trong tài nguyên test. Dùng giá trị giả, biến môi trường hoặc cơ chế bí mật phù hợp với môi trường chạy. Test cần có thể chạy trên máy phát triển và CI mà không phụ thuộc vào thông tin cá nhân của một người.

## 7. Tách unit test và integration test khi cần

Unit test thường kiểm tra một lớp hoặc một đơn vị hành vi với các phụ thuộc được kiểm soát. Chúng nên chạy nhanh và không cần khởi động hạ tầng bên ngoài. Integration test kiểm tra sự phối hợp giữa các thành phần thật, chẳng hạn repository với cơ sở dữ liệu hoặc ứng dụng với dịch vụ được dựng trong môi trường kiểm thử.

Ban đầu, có thể đặt cả hai loại trong `src/test/java` và phân biệt bằng tên, package hoặc tag JUnit nếu bộ test còn nhỏ. Khi cần lịch chạy, classpath hoặc môi trường khác nhau, hãy tách source set hay cấu hình plugin rõ ràng.

Với Maven, Maven Surefire thường chạy unit test trong pha `test`. Maven Failsafe được thiết kế để chạy integration test qua các pha `integration-test` và `verify`. Ví dụ cấu hình tối thiểu:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.2.5</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Đặt tên lớp integration test theo quy ước của Failsafe, ví dụ `ShippingRepositoryIT`, và chạy `mvn verify`. Lệnh chỉ chạy `mvn test` không đi qua các pha integration-test và verify, nên không thực hiện phần kiểm thử được gắn với Failsafe.

Với Gradle, tác vụ `test` chỉ sử dụng source set `test` mặc định. Có thể tạo source set `integrationTest` cùng một tác vụ `Test` riêng khi thực sự cần tách biệt. Khi làm vậy, cần cấu hình classpath, phụ thuộc và thứ tự chạy cho tác vụ mới; chỉ tạo thư mục `src/integrationTest/java` thôi thì Gradle không tự động coi đó là một source set chuẩn của dự án.

Không nên tách nhiều source set quá sớm. Hãy bắt đầu bằng cấu trúc mặc định, đo thời gian chạy và xác định nhu cầu thực tế trước khi thêm cấu hình. Cấu hình build càng đơn giản thì thành viên mới càng dễ hiểu và bảo trì.

## 8. Liên hệ cấu trúc dự án với Red–Green–Refactor

Một vòng TDD có thể được tổ chức trực tiếp trên cấu trúc thư mục chuẩn:

1. **Red:** tạo `ShippingFeeCalculatorTest` trong `src/test/java`, mô tả một hành vi hoặc trường hợp biên bằng JUnit rồi chạy `mvn test` hoặc `./gradlew test`. Test cần thất bại vì hành vi chưa được cài đặt hoặc kết quả chưa đúng.
2. **Green:** thêm hoặc sửa `ShippingFeeCalculator` trong `src/main/java` với phần mã tối thiểu để test đạt. Chạy lại test để nhận phản hồi.
3. **Refactor:** cải thiện tên, cấu trúc và cách xử lý phụ thuộc trong mã sản phẩm hoặc mã test. Chạy lại bộ test liên quan và các kiểm tra cần thiết để xác nhận hành vi vẫn đúng.

Build tool giúp vòng lặp này lặp lại được trên máy của từng thành viên và trên CI. Khi mọi người dùng cùng cấu trúc và lệnh build, test được khám phá theo cùng quy ước, giảm trường hợp “máy tôi chạy được” do cấu hình riêng.

## 9. Các lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra hoặc khắc phục |
|---|---|---|
| Test không được phát hiện | Lớp test nằm sai source directory hoặc tên không khớp quy tắc khám phá | Kiểm tra `src/test/java`, tên lớp và báo cáo Surefire/Gradle |
| Không biên dịch được annotation JUnit | Thiếu JUnit trong test classpath hoặc dùng sai phiên bản | Kiểm tra dependency `test` / `testImplementation` và import |
| JUnit 5 test không chạy trên Gradle | Chưa cấu hình `useJUnitPlatform()` hoặc thiếu engine phù hợp | Kiểm tra cấu hình tác vụ `test` và phụ thuộc JUnit Jupiter |
| Ứng dụng đóng gói có thư viện test | Khai báo JUnit trong phạm vi compile/implementation của mã chính | Chuyển phụ thuộc sang `test` hoặc `testImplementation` |
| Test đọc không thấy tệp mẫu | Tệp nằm sai thư mục hoặc đường dẫn đọc không theo classpath | Đặt trong `src/test/resources` và tải bằng class loader |
| Test chạy trên máy cá nhân nhưng thất bại trên CI | Phụ thuộc vào tệp cục bộ, cổng, dịch vụ hoặc cấu hình riêng | Cô lập phụ thuộc, dùng dữ liệu giả và cấu hình môi trường rõ ràng |
| Test chạy lâu ngoài dự kiến | Unit test khởi động hạ tầng thật hoặc nhiều test dùng chung trạng thái | Phân biệt unit/integration test và kiểm soát fixture, phụ thuộc |

Khi test không chạy, đọc báo cáo và log của build trước khi thay đổi mã. Xác định lỗi thuộc bước biên dịch mã chính, biên dịch test, khám phá test hay thực thi test. Mỗi giai đoạn có nguyên nhân khác nhau; sửa đúng giai đoạn sẽ tránh thay đổi không cần thiết trong mã sản phẩm.

## 10. Checklist cho một dự án TDD dễ bảo trì

- [ ] Mã sản phẩm nằm trong `src/main/java`; tài nguyên sản phẩm nằm trong `src/main/resources`.
- [ ] Mã test nằm trong `src/test/java`; dữ liệu chỉ dành cho test nằm trong `src/test/resources`.
- [ ] Package và tên lớp test giúp tìm được hành vi hoặc lớp sản phẩm tương ứng.
- [ ] JUnit được khai báo ở phạm vi dành cho test (`test` hoặc `testImplementation`).
- [ ] Maven Surefire hoặc Gradle Test được cấu hình để khám phá và chạy JUnit 5.
- [ ] Có thể chạy test bằng lệnh build chuẩn mà không cần cấu hình cá nhân.
- [ ] Test không phụ thuộc vào dịch vụ bên ngoài hoặc dữ liệu cục bộ không được khai báo.
- [ ] Thư mục đầu ra như `target/` và `build/` được xem là sản phẩm sinh tự động, không phải nơi chỉnh sửa mã nguồn.
- [ ] Integration test được tách riêng khi thời gian chạy hoặc môi trường của chúng cần quản lý độc lập.

Khi mã sản phẩm, mã kiểm thử, tài nguyên và phụ thuộc được đặt đúng vùng, Maven hoặc Gradle có thể biên dịch và chạy test theo quy ước nhất quán. Nhờ vậy, mỗi bước Red–Green–Refactor nhận được phản hồi đáng tin cậy, JUnit chỉ xuất hiện trong phạm vi cần thiết và nhóm có thể duy trì bộ kiểm thử khi dự án phát triển.
