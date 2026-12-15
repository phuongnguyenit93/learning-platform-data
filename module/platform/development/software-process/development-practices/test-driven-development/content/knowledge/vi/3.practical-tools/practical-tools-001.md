# Chuẩn bị dự án Java với JDK và thư viện kiểm thử tương thích

Để thực hành Test-Driven Development (TDD), dự án Java cần một bộ công cụ có thể biên dịch mã, chạy kiểm thử tự động và cho kết quả nhất quán trên máy lập trình viên lẫn môi trường CI. Phần chuẩn bị gồm chọn phiên bản JDK, cấu hình công cụ xây dựng, thêm JUnit, đồng bộ cấu hình IDE và xác nhận một kiểm thử mẫu chạy được.

Bài này dùng Maven làm ví dụ chính với JDK 17 và JUnit Jupiter 5.11.4. Đây là một cấu hình tham chiếu cụ thể để cả nhóm có thể bắt đầu từ cùng một nền tảng; không phải tuyên bố rằng đây là các phiên bản mới nhất. Nếu dự án đã có quy chuẩn phiên bản, hãy ưu tiên quy chuẩn đó và kiểm tra khả năng tương thích trước khi nâng cấp.

## 1. Hiểu các thành phần trong môi trường Java

Một dự án kiểm thử Java thường có các thành phần sau:

| Thành phần | Vai trò | Cần kiểm tra |
|---|---|---|
| JDK (Java Development Kit) | Cung cấp trình biên dịch javac, máy ảo Java và công cụ phát triển | Phiên bản cài đặt, JAVA_HOME và PATH |
| Maven hoặc Gradle | Quản lý thư viện, biên dịch, chạy kiểm thử và đóng gói | Phiên bản wrapper, JDK mà công cụ thực sự sử dụng |
| JUnit Jupiter | API và engine để viết, phát hiện và chạy kiểm thử JUnit 5 | Phiên bản API và engine tương thích |
| Maven Surefire hoặc Gradle Test | Kết nối tác vụ kiểm thử của build tool với JUnit Platform | Cấu hình phát hiện và thực thi test |
| IDE | Hỗ trợ viết mã, chạy và gỡ lỗi | Project SDK, language level và cấu hình build |
| CI | Chạy lại quy trình build và test trên máy chủ | Dùng cùng JDK, wrapper và lệnh kiểm thử đã thống nhất |

JDK, JUnit và build tool có trách nhiệm khác nhau. JDK biên dịch và chạy chương trình; JUnit cung cấp cách viết và tổ chức kiểm thử; Maven hoặc Gradle tải thư viện và điều phối các bước build. Cài JUnit vào IDE mà không khai báo nó trong cấu hình dự án sẽ khiến môi trường của những thành viên khác không tái tạo được.

Với JUnit 5, JUnit Jupiter là mô hình lập trình để viết test. JUnit Platform là nền tảng tìm và chạy các test engine. Thư viện tổng hợp junit-jupiter cung cấp các thành phần cần thiết cho trường hợp thông dụng, gồm API và engine Jupiter. Khi dùng Maven Surefire phiên bản phù hợp, nhóm có thể chạy JUnit Platform qua lệnh test của Maven.

## 2. Chọn JDK và thống nhất phiên bản Java

Trước khi cài đặt, hãy xác định phiên bản Java mà dự án cần hỗ trợ. Có thể cân nhắc các yếu tố sau:

- Phiên bản Java đang chạy trong môi trường triển khai.
- Quy định của tổ chức hoặc sản phẩm về phiên bản JDK được hỗ trợ.
- Khả năng tương thích của framework và thư viện bên thứ ba.
- Khả năng cài đặt cùng phiên bản trên máy phát triển và CI.
- Thời hạn hỗ trợ và kế hoạch nâng cấp JDK.

Nếu bắt đầu một dự án mới và chưa có ràng buộc, JDK 17 hoặc JDK 21 là các mốc LTS phổ biến để cân nhắc. Ví dụ trong bài này chọn Java 17 làm mức ngôn ngữ đích. Thành viên có thể chạy build bằng JDK 17 hoặc JDK mới hơn, miễn là thư viện và công cụ của dự án hỗ trợ môi trường đó.

Cần phân biệt **JDK đang dùng để chạy build** với **phiên bản Java đích của mã nguồn**. Thuộc tính release trong cấu hình compiler xác định mức Java mà mã được biên dịch tương thích. Nếu nhóm đặt release là 17, mã nguồn không được vô tình sử dụng API chỉ có từ Java 21, kể cả khi máy lập trình viên đang chạy JDK 21.

Sau khi cài JDK, mở một terminal mới và kiểm tra:

~~~shell
java -version
javac -version
~~~

Hai lệnh phải trả về phiên bản phù hợp. Nếu java chạy được nhưng javac không được nhận diện, có thể máy chỉ có runtime hoặc PATH chưa trỏ đến thư mục bin của JDK.

Trên Windows, kiểm tra cấu hình biến môi trường bằng PowerShell:

~~~powershell
$env:JAVA_HOME
$env:Path
where.exe java
where.exe javac
~~~

JAVA_HOME nên trỏ đến thư mục gốc của JDK, ví dụ một thư mục cài đặt JDK 17; PATH cần chứa đường dẫn đến thư mục bin bên trong JDK đó. Không đặt JAVA_HOME trỏ thẳng vào thư mục bin.

Trên macOS hoặc Linux, có thể dùng các lệnh sau để kiểm tra đường dẫn đang được chọn:

~~~shell
echo "$JAVA_HOME"
which java
which javac
~~~

Nếu máy có nhiều JDK, cần kiểm tra lệnh đang chọn đúng phiên bản. Việc đổi JDK trong IDE không nhất thiết thay đổi JDK mà terminal hoặc Maven đang sử dụng.

## 3. Chọn và cố định build tool

Maven và Gradle đều phù hợp để xây dựng dự án Java có JUnit. Hãy chọn công cụ nhóm đã quen dùng hoặc công cụ mà dự án đang áp dụng. Không nên thêm cả hai vào một dự án chỉ để chạy cùng một bộ test.

Maven tổ chức cấu hình trong pom.xml. Gradle dùng build.gradle hoặc build.gradle.kts. Cả hai đều có wrapper để dự án mang theo phiên bản build tool đã thống nhất. Wrapper giúp thành viên và CI sử dụng cùng phiên bản mà không phụ thuộc vào việc máy đã cài sẵn Maven hay Gradle toàn cục.

Với Maven, tạo hoặc bổ sung Maven Wrapper theo phiên bản mà nhóm đã chọn. Sau đó dùng lệnh wrapper trong repository:

~~~shell
mvnw.cmd -version
mvnw.cmd test
~~~

Trên macOS hoặc Linux:

~~~shell
./mvnw -version
./mvnw test
~~~

Lệnh version cho biết Maven đang chạy bằng JDK nào. Hãy kiểm tra thông tin Java trong kết quả, vì Maven có thể dùng một JDK khác với kết quả của lệnh java -version do cấu hình JAVA_HOME hoặc IDE.

Commit các tệp wrapper do Maven tạo ra cùng dự án, gồm thư mục .mvn/wrapper và script wrapper tương ứng. Không commit thư mục build tạm như target.

## 4. Cấu hình Maven và JUnit Jupiter

Một cấu trúc dự án Maven thông dụng:

~~~text
tdd-java/
├── .mvn/
│   └── wrapper/
├── mvnw
├── mvnw.cmd
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/
    └── test/
        └── java/
            └── com/example/
~~~

Mã ứng dụng đặt trong src/main/java. Mã kiểm thử đặt trong src/test/java và thường giữ cùng cấu trúc package với lớp cần kiểm thử. Nhờ đó, build tool có thể biên dịch mã ứng dụng và mã kiểm thử theo hai classpath riêng.

Ví dụ pom.xml tối thiểu dưới đây dùng Java 17, JUnit Jupiter 5.11.4, Maven Compiler Plugin và Maven Surefire Plugin:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>tdd-java</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Dependency có scope test nên JUnit chỉ nằm trên classpath kiểm thử, không trở thành thư viện runtime của ứng dụng. Maven Surefire chịu trách nhiệm phát hiện và chạy test trong pha test. Việc dùng phiên bản Surefire hỗ trợ JUnit Platform giúp Maven nhận diện các test viết bằng JUnit Jupiter.

Dependency tham chiếu thuộc tính junit.version để có một điểm quản lý phiên bản JUnit. Khi dự án dùng thêm thành phần JUnit khác, hãy đồng bộ các phiên bản liên quan thay vì khai báo tùy ý nhiều phiên bản không tương thích.

Sau khi lưu pom.xml, tải dependency và chạy build:

~~~shell
mvnw.cmd test
~~~

Nếu chạy trên macOS hoặc Linux, dùng ./mvnw test. Lần chạy đầu tiên có thể mất thời gian vì Maven tải plugin và thư viện từ repository. Các lần sau thường nhanh hơn nhờ cache cục bộ.

## 5. Cấu hình Gradle nếu dự án đang dùng Gradle

Nếu dự án đã sử dụng Gradle, có thể khai báo JUnit Jupiter trong build.gradle.kts như sau:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Gradle Toolchain giúp chỉ định phiên bản JDK dùng để biên dịch và chạy tác vụ Java theo cấu hình dự án. Cấu hình useJUnitPlatform yêu cầu tác vụ test dùng JUnit Platform để tìm và chạy các test Jupiter. Wrapper của Gradle được lưu cùng repository; dùng gradlew.bat test trên Windows hoặc ./gradlew test trên macOS/Linux.

Không sao chép nguyên cấu hình Maven vào dự án Gradle. Chọn một build tool và quản lý dependency trong đúng tệp cấu hình của công cụ đó. Khi nâng phiên bản JUnit, hãy đồng bộ các thành phần JUnit Platform tương ứng và kiểm tra lại cấu hình chạy test.

## 6. Tạo một kiểm thử mẫu bằng JUnit

Sau khi cấu hình build tool, tạo một test nhỏ để xác nhận JUnit được tải, phát hiện và thực thi đúng. Ví dụ dưới đây kiểm tra phép cộng của một lớp Calculator.

Trước tiên, tạo tệp src/test/java/com/example/CalculatorTest.java:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {

    @Test
    void addsTwoNumbers() {
        Calculator calculator = new Calculator();

        assertEquals(5, calculator.add(2, 3));
    }
}
~~~

Sau khi viết test, tạo lớp Calculator với phần khung tối thiểu để mã biên dịch được nhưng hành vi chưa đúng:

~~~java
package com.example;

public class Calculator {

    public int add(int first, int second) {
        return 0;
    }
}
~~~

Chạy test. JUnit phải phát hiện và thực thi phương thức kiểm thử, sau đó báo thất bại vì kết quả thực tế là 0 thay vì 5. Đây là bước Red ở mức assertion: môi trường đã chạy được, nhưng hành vi chưa đáp ứng yêu cầu. Nếu build thất bại vì không tải được JUnit hoặc không tìm thấy JDK, đó là lỗi môi trường và cần sửa trước khi tiếp tục chu trình.

Tiếp theo, thay phần khung trong src/main/java/com/example/Calculator.java bằng phần mã tối thiểu đáp ứng test:

~~~java
package com.example;

public class Calculator {

    public int add(int first, int second) {
        return first + second;
    }
}
~~~

Chạy lại lệnh test. Khi test chuyển sang trạng thái thành công, bước Green đã đạt. Sau đó có thể cải thiện tên, cấu trúc hoặc cách tổ chức mã mà vẫn giữ test chạy đạt. Với bài toán thật, hãy bổ sung kiểm thử cho các trường hợp biên theo quy tắc đã thống nhất trước khi thay đổi thiết kế.

Ví dụ này đồng thời xác nhận ba điều: JDK biên dịch được mã nguồn, Maven/Gradle tìm thấy lớp kiểm thử trong thư mục test và JUnit Jupiter thực thi phương thức có annotation Test.

## 7. Đồng bộ cấu hình IDE với build tool

IDE có thể cung cấp cách chạy test riêng, nhưng kết quả cuối cùng phải nhất quán với lệnh build của dự án. Hãy kiểm tra các mục sau trong IDE:

- Project SDK hoặc Gradle/Maven JDK trỏ đến JDK mà dự án hỗ trợ.
- Language level phù hợp với mức Java đích, ví dụ 17.
- Thư mục src/main/java được nhận diện là mã ứng dụng.
- Thư mục src/test/java được nhận diện là mã kiểm thử.
- Maven hoặc Gradle đã tải lại cấu hình dependency sau khi sửa tệp build.
- IDE nhận diện org.junit.jupiter.api.Test và các assertion của JUnit.

Nếu IDE có thể chạy test nhưng lệnh wrapper không chạy được, kiểm tra cấu hình dependency và plugin trong tệp build. Nếu wrapper chạy đạt nhưng IDE báo lỗi import, tải lại dự án Maven/Gradle và kiểm tra JDK của IDE. Tránh thêm JAR JUnit thủ công vào cấu hình IDE vì dependency cần được quản lý tập trung trong build file.

## 8. Quản lý test double và thư viện bổ trợ

JUnit cung cấp cấu trúc kiểm thử và assertion; nó không bắt buộc dự án phải có một thư viện mock. Khi kiểm thử cần cô lập phụ thuộc, nhóm có thể tạo test double đơn giản bằng Java:

- Stub trả về dữ liệu cố định để kiểm tra nhánh xử lý.
- Fake cung cấp một triển khai đơn giản có thể hoạt động, chẳng hạn kho dữ liệu lưu trong bộ nhớ.
- Mock xác minh một tương tác cụ thể khi tương tác đó là một phần của hành vi cần kiểm tra.

Nếu cần framework hỗ trợ mock, Mockito là một lựa chọn thường gặp trong hệ sinh thái Java. Chỉ thêm nó khi có nhu cầu rõ ràng, khai báo ở scope test và chọn phiên bản tương thích với JDK, JUnit và các thư viện hiện có. Không cần thêm Mockito chỉ để bắt đầu viết JUnit test; test double viết tay thường đủ cho các phụ thuộc nhỏ và dễ hiểu.

Một kiểm thử đơn vị nên kiểm soát được phụ thuộc để kết quả lặp lại ổn định. Tránh gọi mạng thật, truy cập cơ sở dữ liệu dùng chung hoặc phụ thuộc vào đồng hồ hệ thống trong các test cần chạy nhanh ở mỗi vòng Red–Green–Refactor. Những kiểm thử tích hợp với dịch vụ thật nên được tổ chức ở tầng phù hợp và có cấu hình môi trường riêng.

## 9. Kiểm tra toàn bộ môi trường trước khi bắt đầu TDD

Có thể dùng checklist sau để xác nhận máy phát triển đã sẵn sàng:

| Kiểm tra | Cách xác nhận | Kết quả mong đợi |
|---|---|---|
| JDK | java -version và javac -version | Cả hai dùng JDK đã thống nhất |
| JAVA_HOME | Kiểm tra biến môi trường | Trỏ đến thư mục gốc JDK |
| Build tool | mvnw.cmd -version hoặc gradlew.bat --version | Wrapper chạy bằng JDK tương thích |
| Dependency | Chạy lệnh test của wrapper | JUnit được tải thành công |
| Test discovery | Chạy CalculatorTest | Test được phát hiện và thực thi |
| IDE | Chạy cùng test trong IDE | Kết quả khớp với wrapper |
| CI | Chạy lệnh wrapper trong pipeline | Build tái tạo được trên môi trường sạch |

Một số lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| java chạy được nhưng javac không tìm thấy | Chỉ cài runtime hoặc PATH sai | Cài JDK đầy đủ và cập nhật JAVA_HOME/PATH |
| Maven báo release version không được hỗ trợ | Maven đang chạy bằng JDK cũ hơn mức release | Kiểm tra JDK trong kết quả mvnw.cmd -version |
| JUnit import bị lỗi | Dependency chưa tải hoặc IDE chưa đồng bộ | Kiểm tra pom.xml/build.gradle và reload project |
| Test không được phát hiện | Tên lớp không theo quy ước, thiếu annotation hoặc cấu hình runner sai | Kiểm tra tên test, import JUnit Jupiter và Surefire/useJUnitPlatform |
| IDE chạy đạt nhưng wrapper thất bại | IDE và build tool dùng JDK hoặc dependency khác nhau | Chạy test bằng wrapper và đồng bộ cấu hình |
| Test thất bại do lỗi tải dependency | Repository mạng hoặc cấu hình proxy gặp vấn đề | Sửa kết nối hoặc cấu hình repository trước khi đánh giá kết quả test |

Để giảm khác biệt giữa các máy, hãy commit Maven/Gradle Wrapper, khai báo dependency có phiên bản rõ ràng, thống nhất JDK cho CI và dùng lệnh wrapper làm chuẩn trong tài liệu dự án. Khi nâng JDK, JUnit hoặc build tool, thay đổi từng nhóm phiên bản có kiểm soát và chạy lại toàn bộ test.

## 10. Bắt đầu vòng Red–Green–Refactor

Khi môi trường đã sẵn sàng, một vòng TDD nên diễn ra theo thứ tự:

1. Chọn một hành vi nhỏ, cụ thể và thống nhất kết quả mong đợi.
2. Viết test JUnit cho hành vi đó trước khi viết mã sản xuất.
3. Chạy test bằng wrapper và xác nhận nó thất bại vì hành vi chưa được cài đặt.
4. Viết phần mã tối thiểu để test chuyển sang thành công.
5. Tái cấu trúc mã và chạy lại test để phát hiện hồi quy.
6. Lặp lại với hành vi tiếp theo, gồm cả trường hợp biên và lỗi phụ thuộc khi phù hợp.

Môi trường tốt giúp phản hồi TDD nhanh và đáng tin cậy. Một test đỏ do thiếu hành vi có ý nghĩa; một test xanh cho biết hành vi vừa mô tả đang hoạt động; và một bộ test chạy ổn định sau tái cấu trúc giúp nhóm thay đổi mã với sự tự tin cao hơn. Vì vậy, hãy xem JDK, build wrapper, JUnit và cấu hình IDE/CI là một phần của nền tảng phát triển cần được thống nhất và quản lý cùng mã nguồn.

