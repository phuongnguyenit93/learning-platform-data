# Quản lý cấu hình công cụ build mà không tạo ràng buộc runtime ngoài ý muốn

## Mục tiêu bài học

Một dự án Java thường dùng nhiều thư viện và công cụ: framework, plugin build, compiler, annotation processor, thư viện kiểm thử, công cụ sinh mã và dependency phục vụ khi ứng dụng chạy. Nếu tất cả được khai báo như dependency thông thường, classpath và artifact runtime có thể chứa những thành phần không cần thiết. Ngược lại, nếu đánh dấu một thư viện runtime thành compile-only, ứng dụng có thể biên dịch thành công nhưng lỗi khi chạy.

Quản lý build configuration là một phần của thiết kế liên kết lỏng. Cấu hình tốt tách biệt công cụ dùng để tạo sản phẩm với thành phần mà sản phẩm cần khi thực thi; đồng thời giữ cho hợp đồng giữa các module không vô tình phơi bày dependency triển khai.

Sau bài học, bạn có thể:

- Phân biệt build plugin, buildscript dependency, compile dependency, runtime dependency và test dependency.
- Chọn scope/configuration phù hợp trong Maven và Gradle.
- Tách annotation processor và công cụ sinh mã khỏi runtime classpath.
- Hiểu tác động của `api`, `implementation`, `compileOnly`, `runtimeOnly` và dependency management.
- Nhận diện dependency bị đóng gói hoặc truyền qua module ngoài ý muốn.
- Quản lý version, toolchain và cấu hình build có thể tái lập.
- Kiểm tra artifact và dependency graph để xác nhận ranh giới build/runtime.

## 1. Phân biệt các classpath và vai trò của dependency

Một dependency có thể được dùng ở nhiều thời điểm khác nhau. Cần xác định nó phục vụ công việc nào trước khi khai báo.

| Vai trò | Dùng khi nào? | Có cần trong ứng dụng production? |
|---|---|---|
| Build tool | Chạy Maven/Gradle và điều phối các task | Không, trừ khi ứng dụng chủ động nhúng chính công cụ đó |
| Build plugin | Thực hiện compile, test, package, code generation, kiểm tra chất lượng | Thường không |
| Buildscript/plugin dependency | Cung cấp lớp cho plugin hoặc logic cấu hình build | Không |
| Compile dependency | Cung cấp kiểu hoặc API cần để biên dịch source | Có thể có; phụ thuộc việc bytecode/runtime có cần nó không |
| Runtime dependency | Cung cấp lớp hoặc tài nguyên cần khi ứng dụng chạy | Có |
| Test dependency | Framework assertion, mock, test engine và fixture | Không |
| Annotation processor | Phân tích annotation và sinh source/bytecode trong quá trình compile | Thường không; nhưng mã được sinh có thể cần thư viện runtime khác |

Điểm cần nhớ: một công cụ được dùng trong build không tự động trở thành dependency của ứng dụng. Việc plugin chạy trong quá trình build và việc lớp của plugin xuất hiện trong runtime classpath là hai quan hệ khác nhau.

### 1.1. Build time và runtime là hai ranh giới khác nhau

Ví dụ, dự án dùng plugin để tạo mã từ OpenAPI schema. Plugin và generator cần có mặt khi build. Ứng dụng chỉ cần các class được sinh ra cùng thư viện runtime mà những class đó thực sự tham chiếu.

```mermaid
flowchart TD
    S[Source + Schema] --> B[Build Tool]
    P[Build Plugin / Generator] --> B
    B --> C[Compile + Generated Code]
    C --> A[Application Artifact]
    R[Runtime Libraries] --> A
    A --> X[Production Runtime]
```

Plugin/generator phục vụ quá trình tạo artifact. Runtime libraries được đóng gói hoặc cung cấp trong môi trường chạy. Đưa plugin vào runtime chỉ vì nó xuất hiện trong cấu hình build là một dạng coupling không cần thiết.

### 1.2. Compile classpath không giống runtime classpath

Compiler cần biết kiểu của các class mà source tham chiếu. Nhưng không phải mọi class chỉ cần để compile đều phải có mặt khi ứng dụng chạy.

Ví dụ, một annotation chỉ được dùng trong source và bị loại khỏi bytecode có thể không cần runtime. Ngược lại, nếu bytecode gọi method của thư viện đó, class phải có mặt lúc chạy dù compiler đã chấp nhận source.

Đừng quyết định scope chỉ dựa vào việc “compiler cần thư viện”. Hãy kiểm tra bytecode, generated code, reflection, service loading và cấu hình runtime có còn tham chiếu đến nó không.

## 2. Cấu hình dependency trong Maven

Maven tách dependency của project trong phần `<dependencies>` khỏi plugin được cấu hình trong `<build><plugins>`. Plugin có dependency riêng, độc lập với dependency mà ứng dụng công bố.

### 2.1. Dependency scope thường dùng

| Maven scope | Compile classpath | Runtime classpath | Test classpath | Ý nghĩa |
|---|---:|---:|---:|---|
| `compile` (mặc định) | Có | Có | Có | Dependency thông thường, có thể được truyền bắc cầu |
| `provided` | Có | Không | Có | Môi trường triển khai cung cấp, ví dụ Servlet API trong một số kiểu deploy |
| `runtime` | Không | Có | Có | Cần khi chạy nhưng source không tham chiếu trực tiếp |
| `test` | Không | Không | Có | Chỉ phục vụ kiểm thử |
| `system` | Có | Không | Có | Tương tự `provided`, nhưng trỏ đến JAR cục bộ theo đường dẫn; khó tái lập và nên tránh |

Scope `compile` là mặc định. Hãy chọn scope theo classpath mà dependency cần xuất hiện, đồng thời kiểm tra quy tắc truyền dependency của Maven khi module được dùng bởi project khác.

### 2.2. Ví dụ Maven: tách dependency ứng dụng và plugin build

```xml
<project>
  <dependencies>
    <!-- Ứng dụng cần khi compile và runtime. -->
    <dependency>
      <groupId>org.springframework</groupId>
      <artifactId>spring-context</artifactId>
      <version>${spring.version}</version>
    </dependency>

    <!-- Chỉ cần trong test. -->
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>${junit.version}</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <!-- Plugin thực thi trong build, không phải dependency runtime của ứng dụng. -->
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Đây là ví dụ cấu trúc; version thực tế nên được quản lý nhất quán theo chính sách của dự án. `maven-compiler-plugin` được Maven dùng để compile. Không cần thêm plugin này vào `<dependencies>` của ứng dụng.

### 2.3. `provided` không đồng nghĩa với optional

`provided` điều khiển classpath và giả định môi trường triển khai cung cấp dependency. `optional` điều khiển việc dependency có được truyền tiếp đến consumer của artifact hay không.

Ví dụ:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>legacy-integration-api</artifactId>
  <version>${integration.version}</version>
  <optional>true</optional>
</dependency>
```

`optional` không tự loại dependency khỏi runtime classpath của chính project. Nó chủ yếu ngăn dependency này tự động trở thành transitive dependency của consumer. Nếu muốn điều chỉnh compile/runtime presence, cần chọn scope phù hợp.

### 2.4. Quản lý version bằng `dependencyManagement`

`dependencyManagement` quản lý version và một số thuộc tính dependency cho các dependency được khai báo ở project hoặc module con. Bản thân việc quản lý version không tự thêm dependency vào classpath.

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework</groupId>
      <artifactId>spring-framework-bom</artifactId>
      <version>${spring.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Module vẫn phải khai báo artifact nó thực sự sử dụng trong `<dependencies>`. BOM giúp các module dùng bộ version tương thích, nhưng không phải một cách tự động đưa mọi artifact của BOM vào runtime.

## 3. Cấu hình plugin và dependency của plugin trong Maven

Plugin có thể cần thư viện hỗ trợ riêng. Dependency này nên được khai báo bên trong cấu hình plugin để nó thuộc plugin class realm, không thuộc ứng dụng.

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.example.tools</groupId>
      <artifactId>schema-generator-maven-plugin</artifactId>
      <version>2.4.0</version>
      <dependencies>
        <dependency>
          <groupId>org.example.tools</groupId>
          <artifactId>schema-parser</artifactId>
          <version>2.4.0</version>
        </dependency>
      </dependencies>
      <executions>
        <execution>
          <goals>
            <goal>generate</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

`schema-parser` ở đây phục vụ plugin. Nó không nên được thêm vào `<dependencies>` của ứng dụng trừ khi source hoặc runtime thực sự sử dụng API của nó.

### 3.1. Annotation processor trong Maven

Annotation processor chạy trong giai đoạn compile để phân tích annotation và sinh mã. Có thể khai báo processor trong cấu hình `maven-compiler-plugin` thay vì coi nó như thư viện runtime thông thường:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <version>3.13.0</version>
  <configuration>
    <annotationProcessorPaths>
      <path>
        <groupId>org.projectlombok</groupId>
        <artifactId>lombok</artifactId>
        <version>${lombok.version}</version>
      </path>
      <path>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct-processor</artifactId>
        <version>${mapstruct.version}</version>
      </path>
    </annotationProcessorPaths>
  </configuration>
</plugin>
```

Thư viện annotation được tham chiếu trong source và processor có thể là hai artifact khác nhau. Với MapStruct, ứng dụng thường cần `mapstruct` API ở compile/runtime theo cách sử dụng, trong khi `mapstruct-processor` chỉ cần lúc compile. Với Lombok, processor tạo bytecode/source hỗ trợ; thường không cần Lombok runtime trong ứng dụng đã biên dịch.

Không suy ra mọi annotation processor đều hoàn toàn build-only. Hãy kiểm tra generated source/bytecode và annotation có được dùng ở runtime qua reflection hay không.

Với Lombok, source thường trực tiếp dùng annotation như `@Getter` hoặc `@Builder`, nên Maven cần nhìn thấy artifact Lombok khi compile. Có thể khai báo nó với scope `provided`, đồng thời giữ processor path riêng:

```xml
<dependency>
  <groupId>org.projectlombok</groupId>
  <artifactId>lombok</artifactId>
  <version>${lombok.version}</version>
  <scope>provided</scope>
</dependency>
```

Với MapStruct, khai báo `org.mapstruct:mapstruct` như compile dependency cho annotation/API mà source sử dụng; `org.mapstruct:mapstruct-processor` vẫn nằm trong processor path. Chọn scope runtime phù hợp với retention, generated code và cách framework sử dụng annotation trong ứng dụng.

## 4. Cấu hình dependency trong Gradle

Gradle phân biệt plugin được dùng để cấu hình build với dependency của source set/project. Các configuration trong `dependencies {}` quyết định dependency xuất hiện trong compile classpath, runtime classpath, test hoặc annotation processing.

### 4.1. Các configuration phổ biến

| Gradle configuration | Vai trò |
|---|---|
| `implementation` | Dependency cần cho compile/runtime nội bộ của module; không công bố trên compile API của consumer như `api` |
| `api` | Dependency được công bố trên compile API của module, thường dùng với plugin `java-library` khi kiểu của dependency xuất hiện trong public API |
| `compileOnly` | Có trong compile classpath nhưng không có trong runtime classpath mặc định |
| `runtimeOnly` | Chỉ có trong runtime classpath |
| `annotationProcessor` | Processor chạy trong quá trình compile |
| `testImplementation` | Dependency cho compile và runtime của test |
| `testRuntimeOnly` | Chỉ cần khi chạy test |
| `testCompileOnly` | Chỉ cần khi compile test |

Tên configuration và hành vi cụ thể có thể phụ thuộc plugin và source set. Bảng trên mô tả các configuration Java phổ biến.

### 4.2. Ví dụ Gradle Kotlin DSL

```kotlin
plugins {
    `java-library`
}

dependencies {
    // Implementation cần trong code và runtime của module.
    implementation("org.springframework:spring-context:6.2.0")

    // API chỉ công bố khi kiểu Spring xuất hiện trong public API của thư viện.
    // api("org.springframework:spring-context:6.2.0")

    // Annotation processor chỉ chạy khi compile.
    compileOnly("org.projectlombok:lombok:1.18.36")
    annotationProcessor("org.projectlombok:lombok:1.18.36")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.3")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.3")
}
```

Không nên khai báo đồng thời `compileOnly` cho một dependency nếu source cần nó ở runtime. Với Lombok, cấu hình thường dùng cả `compileOnly` và `annotationProcessor`: source có thể dùng annotation trong compile, processor được chạy riêng, còn ứng dụng đã biên dịch không cần Lombok runtime.

### 4.3. `api` và `implementation` ảnh hưởng đến coupling giữa module

Giả sử module `order-service` trả về kiểu `Money` của thư viện `money-core` trong public method:

```java
public interface OrderPricing {
    Money totalFor(Order order);
}
```

Consumer biên dịch với `OrderPricing` cũng cần thấy kiểu `Money`. Nếu dùng Gradle `java-library`, dependency `money-core` có thể cần được khai báo bằng `api` để công bố kiểu đó trên compile API.

Nếu dependency chỉ được dùng bên trong implementation:

```java
public final class OrderPricingService implements OrderPricing {
    private final MoneyFormatter formatter;
    // Public API không để lộ kiểu của thư viện formatter.
}
```

`implementation` thường phù hợp hơn vì consumer không cần compile trực tiếp với thư viện nội bộ. Điều này giúp giảm coupling compile-time và tránh buộc mọi module downstream biết dependency triển khai.

Tuy nhiên, `implementation` không có nghĩa dependency bị loại khỏi runtime. Nếu bytecode của module cần class đó, dependency vẫn phải có mặt trên runtime classpath của ứng dụng.

### 4.4. `compileOnly` và `runtimeOnly`

`compileOnly` phù hợp khi source cần kiểu để compile nhưng môi trường runtime hoặc một module khác cung cấp class đó. Ví dụ một thư viện tích hợp với servlet container có thể compile với Servlet API được container cung cấp.

`runtimeOnly` phù hợp khi code không tham chiếu trực tiếp API ở compile nhưng runtime cần implementation hoặc driver được nạp qua cấu hình, SPI hoặc reflection. Ví dụ JDBC driver có thể được nạp khi chạy.

Đặt dependency runtime cần thiết thành `compileOnly` có thể tạo lỗi `ClassNotFoundException` hoặc `NoClassDefFoundError`. Đặt thư viện chỉ dùng cho test thành `implementation` có thể làm artifact production phình ra và tạo coupling không cần thiết.

## 5. Plugin Gradle không phải project dependency

Gradle plugin mở rộng build bằng task, extension hoặc logic cấu hình. Plugin được khai báo qua khối `plugins {}` hoặc cơ chế plugin/buildscript phù hợp.

```kotlin
plugins {
    id("org.springframework.boot") version "3.4.0"
    id("io.spring.dependency-management") version "1.1.6"
    java
}
```

Plugin Spring Boot hỗ trợ task build/package. Nó không vì thế mà trở thành thư viện được ứng dụng import. Ứng dụng vẫn khai báo các starter hoặc library mà source/runtime cần trong `dependencies {}`.

### 5.1. `pluginManagement` và `plugins` block

`pluginManagement` trong `settings.gradle.kts` có thể định nghĩa repository và version mặc định cho plugin. `plugins {}` ở build script áp dụng plugin cho project. Đây là cấu hình plugin resolution/application, không phải runtime dependency.

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

Không cần thêm JAR plugin vào `implementation` chỉ để Gradle có thể chạy plugin.

### 5.2. `buildscript` classpath kiểu cũ

Một số build cũ khai báo plugin trong `buildscript { dependencies { classpath(...) } }`. Dependency ở đây thuộc classpath của script/build logic. Nó khác với `dependencies { implementation(...) }` của source set ứng dụng.

```groovy
buildscript {
    repositories { mavenCentral() }
    dependencies {
        classpath "com.example:custom-build-plugin:1.2.0"
    }
}
```

Không chuyển dependency từ `classpath` sang `implementation` chỉ để giải quyết lỗi phân giải plugin; hãy xác định đúng nơi mà class cần được nạp.

## 6. Tách annotation processor và code generator

Annotation processor hoặc generator thường cần nhiều thư viện để phân tích schema, template hoặc AST. Những thư viện đó nên ở classpath của processor/plugin, không mặc định ở runtime của ứng dụng.

Ví dụ Gradle:

```kotlin
dependencies {
    compileOnly("org.projectlombok:lombok:1.18.36")
    annotationProcessor("org.projectlombok:lombok:1.18.36")

    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}
```

Ở đây `mapstruct-processor` chạy lúc compile. `mapstruct` API được khai báo riêng vì source có thể tham chiếu annotation/type của nó. Việc có cần `mapstruct` trong runtime artifact hay không còn tùy annotation và generated bytecode có được sử dụng ở runtime; không nên suy luận chỉ từ tên processor.

### 6.1. Generated code có thể tạo runtime dependency

Một processor có thể sinh mã tham chiếu đến thư viện runtime. Ví dụ, nếu MapStruct được cấu hình `componentModel = "spring"`, generated mapper có thể dùng annotation Spring như `@Component`. Khi đó module cần Spring API phù hợp ở compile và runtime, dù processor vẫn chỉ chạy lúc build.

Phân biệt ba thứ:

1. Processor/generator: công cụ chạy khi build.
2. Generated source/bytecode: mã được tạo và đưa vào artifact.
3. Runtime API mà generated code tham chiếu: thư viện cần khi ứng dụng chạy.

Tách processor khỏi runtime không có nghĩa loại bỏ mọi thư viện liên quan đến công nghệ sinh mã.

### 6.2. Không dùng `compileOnly` để che dependency thật

Nếu generated code gọi class của một thư viện ở runtime, khai báo thư viện đó là `compileOnly` sẽ khiến compile thành công nhưng runtime thiếu class. Hãy kiểm tra source được sinh và dependency graph của runtime configuration.

## 7. Dependency management không đồng nghĩa với dependency inclusion

Quản lý version và thêm thư viện vào classpath là hai thao tác riêng.

### 7.1. Maven BOM và dependencyManagement

BOM cung cấp version tương thích. Module vẫn khai báo artifact cụ thể mà nó dùng. Điều này giúp tránh việc mọi module tự chọn version và giảm xung đột.

### 7.2. Gradle platform/BOM

Gradle có thể import Maven BOM qua `platform()` hoặc `enforcedPlatform()`:

```kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.4.0"))
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

`platform(...)` cung cấp constraints/version alignment. Nó không tự thêm mọi module trong BOM thành dependency runtime. `enforcedPlatform` áp đặt version mạnh hơn cho các dependency liên quan và có thể ảnh hưởng consumer; chỉ dùng khi chính sách version thực sự cần áp đặt.

### 7.3. Constraints và dependency declarations

Dependency declaration nói module cần một artifact. Constraint nói version nào được ưu tiên/cho phép khi artifact được đưa vào graph. Constraint không nhất thiết tự thêm artifact vào graph.

Hiểu rõ sự khác biệt này giúp tránh nhầm lẫn khi một version xuất hiện trong dependency report nhưng artifact không được sử dụng, hoặc khi một thư viện được thêm vào graph từ dependency bắc cầu.

## 8. Dependency bắc cầu và ranh giới module

Một thư viện có thể kéo theo dependency khác. Dependency bắc cầu giúp tái sử dụng nhưng cũng có thể khiến module nhận các thư viện không mong muốn.

Ví dụ, module `order-api` chỉ cần một abstraction nhưng dependency implementation lại công bố toàn bộ SDK provider. Consumer của API bị kéo theo SDK và có thể phải xử lý version conflict.

### 8.1. Giảm dependency bị công bố ngoài ý muốn

Với Gradle `java-library`, dùng `implementation` cho dependency nội bộ và `api` khi kiểu của dependency xuất hiện trong public API. Với Maven, xem xét cấu trúc module, scope và `optional` khi dependency chỉ là integration tùy chọn; nhưng đừng dùng `optional` để che giấu một dependency mà consumer thực sự cần để compile hoặc runtime.

### 8.2. Exclusion chỉ nên dùng có chủ đích

Có thể loại một dependency bắc cầu:

```kotlin
dependencies {
    implementation("com.example:legacy-client:2.0.0") {
        exclude(group = "commons-logging", module = "commons-logging")
    }
}
```

Exclusion có thể giải quyết xung đột hoặc loại dependency không cần, nhưng nếu thư viện bị loại vẫn được code sử dụng ở runtime, ứng dụng sẽ lỗi. Hãy xác định dependency nào cung cấp class thay thế và kiểm tra runtime graph sau khi exclusion.

### 8.3. Không nhúng implementation vào public API nếu không cần

Nếu module công bố `ProviderSdkResponse` trong chữ ký public, consumer phải biết SDK provider. Một DTO/contract nội bộ có thể giữ chi tiết provider ở adapter và giảm coupling compile-time. Build configuration có thể làm lộ coupling qua `api`/transitive dependencies; thiết kế source API và dependency scope cần nhất quán.

## 9. Version catalog, lockfile và tính tái lập

Build có thể thay đổi kết quả theo thời gian nếu version không được kiểm soát. Cấu hình tái lập giúp biết chính xác bộ công cụ và thư viện tạo ra artifact.

### 9.1. Gradle version catalog

Version catalog tập trung khai báo tọa độ và version:

```toml
# gradle/libs.versions.toml
[versions]
spring = "6.2.0"
junit = "5.11.3"

[libraries]
spring-context = { module = "org.springframework:spring-context", version.ref = "spring" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
```

Sử dụng trong build script:

```kotlin
dependencies {
    implementation(libs.spring.context)
    testImplementation(libs.junit.jupiter)
}
```

Version catalog giúp thống nhất tên và version nhưng không quyết định scope thay cho người khai báo. `libs.spring.context` vẫn có thể được đặt nhầm vào `testImplementation` hoặc `runtimeOnly`; cần chọn configuration đúng vai trò.

### 9.2. Dependency locking

Gradle dependency locking ghi nhận phiên bản đã được resolve để các lần build sau dùng bộ version nhất quán trong phạm vi cấu hình được khóa. Locking hữu ích khi dependency sử dụng version range, dynamic version hoặc transitive graph có thể thay đổi.

Lockfile cần được cập nhật có chủ đích và review cùng thay đổi dependency. Không sửa lockfile bằng tay nếu công cụ build có thể tạo nó.

### 9.3. Maven và version cố định

Maven thường dùng version cụ thể hoặc BOM để quản lý bộ version. Tránh version động như `LATEST` hoặc range rộng cho build production vì cùng một commit có thể resolve ra dependency khác nhau theo thời gian.

### 9.4. Wrapper và JDK toolchain

Gradle Wrapper hoặc Maven Wrapper giúp pin phiên bản build tool mà nhóm sử dụng. JDK toolchain xác định JDK dùng để compile/test. Cần phân biệt:

- phiên bản build tool;
- JDK chạy build tool;
- JDK dùng để compile;
- phiên bản bytecode/API mục tiêu;
- JRE/JDK hoặc runtime image dùng để chạy ứng dụng.

Các giá trị này có thể khác nhau. Ví dụ, build chạy bằng JDK mới nhưng dùng `--release` để tạo bytecode/API tương thích với runtime thấp hơn. Wrapper không tự bảo đảm ứng dụng chạy trên mọi JDK.

## 10. Profiles và cấu hình môi trường

Maven profiles hoặc Gradle properties có thể thay đổi dependency, plugin hoặc tham số build theo môi trường. Cần cẩn trọng để cấu hình build không biến thành một cách chọn runtime implementation khó dự đoán.

### 10.1. Profile có thể làm dependency graph khác nhau

Một Maven profile có thể thêm driver hoặc plugin chỉ khi bật profile. Một build local có thể thành công nhưng artifact production lại thiếu dependency nếu profile không được kích hoạt trong pipeline.

Hãy ghi rõ profile nào dùng cho compile, test, package và release; kiểm tra dependency graph của đúng profile tạo artifact production.

### 10.2. Không nhúng cấu hình môi trường vào build nếu runtime cần thay đổi độc lập

Ví dụ, endpoint database hoặc payment provider thường là cấu hình runtime. Nếu build tạo artifact khác nhau cho dev, staging và production chỉ để thay URL, việc promote cùng một artifact giữa môi trường trở nên khó khăn.

Ưu tiên một artifact có thể cấu hình qua environment variables, external configuration hoặc secret manager ở runtime. Build nên xác định dependency và nội dung đóng gói; runtime configuration chọn giá trị môi trường.

Một số lựa chọn provider có thể cần khác artifact hoặc module, nhưng quyết định đó nên được thể hiện rõ ở composition root/profile deployment, không bị ẩn trong plugin build.

## 11. Đóng gói artifact và kiểm tra runtime classpath

Dependency graph ở compile chưa chắc giống nội dung artifact cuối. Plugin packaging có thể tạo JAR thường, fat JAR, shaded JAR hoặc image. Cần kiểm tra chính sản phẩm được triển khai.

### 11.1. JAR thường

JAR Java thông thường chứa class/resource của module. Dependency runtime có thể được cung cấp qua classpath bên ngoài hoặc manifest/classloader theo cách đóng gói.

### 11.2. Spring Boot executable JAR

Spring Boot executable JAR thường chứa ứng dụng và dependency runtime trong cấu trúc như `BOOT-INF/classes` và `BOOT-INF/lib`. Build plugin giúp tạo archive; các dependency runtime được đóng gói theo cấu hình plugin.

Plugin không nên bị thêm vào `implementation` chỉ vì nó tạo executable JAR. Chỉ các thư viện ứng dụng cần chạy mới nên xuất hiện trong phần dependency runtime.

### 11.3. Shading và relocation

Shading có thể gộp class dependency vào artifact hoặc relocate package để tránh xung đột. Nó không tự loại bỏ coupling về hành vi/API; chỉ thay đổi cách class được đóng gói và tên package. Nếu public API vẫn công bố kiểu của thư viện được shade, consumer có thể vẫn bị ràng buộc với kiểu đó.

### 11.4. Các lệnh chẩn đoán hữu ích

Các lệnh sau minh họa cách kiểm tra; chỉ chạy trong môi trường và project phù hợp:

```bash
# Maven: xem dependency graph
mvn dependency:tree

# Maven: xem effective POM sau khi áp dụng parent/profile
mvn help:effective-pom

# Gradle: xem runtime dependency graph
./gradlew dependencies --configuration runtimeClasspath

# Gradle: xem vì sao một dependency được chọn
./gradlew dependencyInsight --dependency spring-context --configuration runtimeClasspath

# Liệt kê nội dung JAR
jar tf build/libs/application.jar

# Phân tích dependency tĩnh của class/JAR (JDK tool)
jdeps -summary build/libs/application.jar
```

Với Spring Boot fat JAR, kiểm tra các entry trong `BOOT-INF/lib` và `BOOT-INF/classes`. `jdeps` có giới hạn với reflection, service loading, JNI hoặc framework wiring; nó không thay thế integration test.

## 12. Kiểm tra dependency bị đưa vào runtime ngoài ý muốn

Một quy trình review hữu ích:

1. Liệt kê dependency trực tiếp và bắc cầu của runtime configuration.
2. Xác định dependency nào chỉ dùng cho build, code generation, test hoặc static analysis.
3. Kiểm tra plugin/buildscript dependency có bị khai báo nhầm trong application dependencies không.
4. Kiểm tra generated code có tham chiếu runtime API nào không.
5. Kiểm tra public API của module có làm lộ kiểu từ dependency nội bộ không.
6. Kiểm tra artifact cuối có chứa plugin, processor hoặc test library không cần thiết không.
7. Kiểm tra dependency bị exclusion có thực sự không còn được dùng không.
8. Chạy test/integration test với đúng artifact và runtime classpath sẽ triển khai.

### 12.1. Dấu hiệu dependency bị phân loại sai

| Dấu hiệu | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Runtime có JUnit/Mockito | Test dependency khai báo nhầm thành implementation/compile | Kiểm tra scope và runtime graph |
| Artifact chứa annotation processor | Processor khai báo như runtime dependency | Tách processor configuration và kiểm tra generated code |
| `ClassNotFoundException` khi khởi động | Dependency runtime bị đánh dấu compile-only/provided sai | Kiểm tra runtime classpath và môi trường cung cấp |
| Consumer phải import SDK nội bộ | Dependency implementation bị công bố qua API | Xem lại public signatures và `api`/`implementation` |
| Build local thành công nhưng CI thất bại | Profile, toolchain hoặc repository khác nhau | Kiểm tra wrapper, active profiles, lock/version và repository config |
| Artifact khác nhau theo môi trường | Build nhúng endpoint hoặc dependency theo environment | Tách runtime configuration và kiểm tra pipeline promote artifact |

## 13. Liên hệ giữa build configuration và Loose Coupling

Build configuration là một phần của hợp đồng giữa module. Nếu module công bố dependency không cần thiết, consumer bị kéo vào compile-time hoặc runtime coupling mà họ không yêu cầu.

### 13.1. Giảm compile-time coupling

Với thư viện dùng Gradle `java-library`, chỉ dùng `api` cho dependency có kiểu xuất hiện trong public API hoặc cần được consumer nhìn thấy khi compile. Dùng `implementation` cho chi tiết nội bộ. Điều này cho phép thay implementation mà ít ảnh hưởng compile graph của consumer.

Trong Maven, tránh để API công khai lộ kiểu implementation hoặc kéo dependency không cần thiết qua transitive dependency. Dùng module/contract riêng khi nhiều consumer chỉ cần một tập kiểu nhỏ.

### 13.2. Giảm runtime coupling

Không đưa plugin build, test framework, annotation processor hoặc tool kiểm tra chất lượng vào runtime artifact nếu ứng dụng không cần chúng. Điều này giảm kích thước artifact, bề mặt bảo mật, xung đột version và số thành phần phải vận hành.

### 13.3. Giữ runtime dependency có chủ đích

Không loại mọi dependency “không được import trực tiếp”. Framework có thể cần thư viện qua reflection, SPI, service loader hoặc cấu hình. Driver JDBC, logging provider hoặc JSON implementation có thể không xuất hiện trong source nhưng vẫn cần ở runtime.

Hãy đánh giá theo cách dependency được sử dụng thực tế, không chỉ tìm import trong source.

## 14. Những lỗi thường gặp

- **Khai báo plugin như dependency ứng dụng:** build plugin bị đưa vào runtime graph hoặc tạo coupling không cần thiết.
- **Dùng `implementation` cho test library:** test framework có thể lọt vào runtime artifact.
- **Dùng `compileOnly` cho thư viện bytecode cần khi chạy:** compile thành công nhưng runtime thiếu class.
- **Nhầm `optional` với `provided`:** optional kiểm soát transitive propagation, không tự loại dependency khỏi runtime của project.
- **Nhầm BOM với danh sách dependency cần cài:** BOM quản lý version, không tự thêm mọi artifact vào classpath.
- **Đặt annotation processor vào runtime:** tăng artifact và bề mặt vận hành mà không có ích cho ứng dụng.
- **Bỏ qua dependency do generated code tham chiếu:** processor được tách đúng nhưng runtime API của generated code lại thiếu.
- **Dùng `api` quá rộng:** consumer bị buộc biết dependency nội bộ và thay đổi version theo module triển khai.
- **Dùng `implementation` khi public signature lộ kiểu dependency:** consumer không có compile dependency cần thiết hoặc API thiết kế sai ranh giới.
- **Exclusion tùy tiện:** loại một dependency bắc cầu mà runtime hoặc framework vẫn cần.
- **Version động và không khóa dependency:** cùng source có thể tạo artifact khác nhau theo thời điểm.
- **Nhầm JDK build với runtime target:** build bằng JDK mới không bảo đảm bytecode/API tương thích với runtime production.
- **Build artifact riêng cho từng môi trường mà không cần thiết:** khó promote cùng một artifact và khó tái lập kết quả.
- **Chỉ xem compile graph:** không kiểm tra runtime classpath và nội dung artifact cuối.

## 15. Quy trình quản lý build configuration

1. **Phân loại từng dependency:** build plugin, build logic, processor, compile, runtime hay test.
2. **Xác định cách sử dụng:** import trực tiếp, generated code, reflection, SPI, service loader hay container cung cấp.
3. **Chọn scope/configuration:** Maven scope hoặc Gradle configuration đúng với classpath cần thiết.
4. **Tách plugin khỏi application dependency:** dùng `<build><plugins>` hoặc Gradle `plugins {}`/plugin management.
5. **Tách processor:** dùng `annotationProcessor` hoặc cấu hình processor path riêng; chỉ thêm API runtime khi generated code thực sự cần.
6. **Kiểm soát public API:** chỉ công bố dependency qua `api`/transitive khi consumer thực sự cần kiểu đó.
7. **Quản lý version:** dùng BOM, dependency management, version catalog và lockfile phù hợp.
8. **Pin toolchain:** dùng wrapper và JDK toolchain; xác định rõ target bytecode/API.
9. **Giữ cấu hình môi trường ở runtime khi phù hợp:** tránh build artifact khác nhau chỉ vì endpoint hoặc secret.
10. **Kiểm tra runtime graph và artifact:** xem dependency tree, archive contents và test với đúng artifact triển khai.
11. **Review thay đổi dependency:** xem cả thay đổi transitive graph, kích thước, licensing, security và API exposure.

## 16. Checklist tự đánh giá

- [ ] Mỗi dependency đã được phân loại theo build, compile, runtime, test hoặc annotation processing chưa?
- [ ] Plugin/buildscript dependency có nằm trong cấu hình dành cho build không?
- [ ] Annotation processor có được tách khỏi runtime classpath không?
- [ ] Generated code có tham chiếu runtime API nào cần khai báo riêng không?
- [ ] Maven scope hoặc Gradle configuration có phản ánh đúng classpath cần thiết không?
- [ ] `api` chỉ được dùng khi consumer cần dependency trên compile API không?
- [ ] `implementation` có che giấu được chi tiết nội bộ mà không làm thiếu runtime dependency không?
- [ ] `compileOnly`/`provided` có dựa trên một môi trường runtime thực sự cung cấp class không?
- [ ] `runtimeOnly` có được dùng cho driver/provider được nạp động khi phù hợp không?
- [ ] Test library có bị loại khỏi production runtime không?
- [ ] BOM/constraints có được phân biệt với dependency declarations không?
- [ ] Version, wrapper và JDK toolchain có được kiểm soát để build tái lập không?
- [ ] Runtime graph và artifact cuối đã được kiểm tra chưa?
- [ ] Cấu hình môi trường có thể thay đổi ở runtime mà không cần build lại khi phù hợp không?

Build configuration quyết định công cụ nào tạo ra sản phẩm, thư viện nào giúp compile và thành phần nào phải có khi ứng dụng chạy. Hãy tách plugin, processor và test dependency khỏi runtime; dùng scope/configuration theo cách sử dụng thực tế; kiểm tra generated code, public API và dependency bắc cầu; rồi xác minh runtime graph cùng artifact cuối. Làm rõ các ranh giới này giúp ứng dụng không mang theo công cụ build ngoài ý muốn và giúp module thay đổi implementation mà ít kéo theo consumer hơn.
