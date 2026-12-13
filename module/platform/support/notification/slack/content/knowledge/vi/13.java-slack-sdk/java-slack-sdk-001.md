# Thêm slack-api-client bằng Gradle và quản lý phiên bản phụ thuộc

Ứng dụng Java/Spring có thể dùng Slack Java SDK để gọi Slack Web API, đăng message bằng `chat.postMessage`, cập nhật message bằng `chat.update` hoặc gửi các thao tác khác mà SDK hỗ trợ. Module chính thường dùng cho các lời gọi Web API là `com.slack.api:slack-api-client`.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, dependency nên được khai báo tập trung và có phiên bản được kiểm soát. Cách này giúp các môi trường build dùng cùng một bộ thư viện, tránh xung đột phiên bản transitive và hỗ trợ nâng cấp SDK có thể kiểm thử, review và rollback.

## 1. Xác định module SDK cần dùng

Slack Java SDK được chia thành các module theo chức năng. Một ứng dụng gửi thông báo qua Web API thường bắt đầu với:

```text
com.slack.api:slack-api-client
```

Module này cung cấp client để gọi Slack Web API và kéo theo các dependency cần thiết, bao gồm model request/response. Không cần khai báo thủ công từng module transitive nếu ứng dụng chỉ dùng API mà `slack-api-client` đã cung cấp.

Một số module khác có thể phù hợp với nhu cầu mở rộng:

| Module | Khi nào cân nhắc |
| --- | --- |
| `slack-api-client` | Gọi Slack Web API như `chat.postMessage`, `chat.update`, `conversations.*` |
| `slack-app-backend` | Xây dựng endpoint và thành phần backend xử lý Slack app request, event hoặc interaction theo khả năng module |
| `slack-socket-mode` | Kết nối Slack Socket Mode khi kiến trúc cần nhận event qua kết nối WebSocket |

Chỉ thêm module phục vụ tính năng thực sự được dùng. Nếu ứng dụng chỉ gửi cảnh báo qua Web API, bắt đầu với `slack-api-client` sẽ giảm số dependency và phạm vi cần bảo trì.

## 2. Khai báo repository và dependency trong Gradle

Gradle cần biết nơi tải artifact và dependency nào thuộc classpath của ứng dụng. Với dự án Spring Boot dùng Gradle, `mavenCentral()` thường là repository phù hợp cho artifact phát hành công khai của Slack Java SDK.

### Groovy DSL (`build.gradle`)

Ví dụ khai báo trực tiếp:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.slack.api:slack-api-client:1.45.3'
}
```

Trong dự án Spring Boot, giữ plugin Spring Boot đã được cấu hình ở build hiện tại; phần trên chỉ minh họa plugin Java và dependency Slack. Phiên bản Slack SDK trong ví dụ chỉ minh họa cú pháp khai báo. Hãy chọn bản SDK đang được tổ chức phê duyệt, không coi số phiên bản ví dụ là khuyến nghị cho mọi ứng dụng.

### Kotlin DSL (`build.gradle.kts`)

Nếu dự án dùng Kotlin DSL, khai báo tương đương:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.slack.api:slack-api-client:1.45.3")
}
```

Không trộn cú pháp Groovy và Kotlin DSL trong cùng file build. Kiểm tra dự án đang dùng `build.gradle` hay `build.gradle.kts` rồi áp dụng đúng ví dụ.

## 3. Chọn đúng configuration cho dependency

Gradle configuration quyết định dependency có mặt ở compile time, runtime hay chỉ trong kiểm thử.

| Configuration | Cách dùng với Slack SDK |
| --- | --- |
| `implementation` | Lựa chọn thường dùng trong ứng dụng Spring khi code nội bộ gọi Slack SDK |
| `api` | Chỉ cân nhắc trong module thư viện dùng `java-library` nếu kiểu Slack SDK xuất hiện trong API công khai mà module khác cần compile cùng |
| `testImplementation` | Dùng khi chỉ cần SDK trong mã kiểm thử, không phải mã ứng dụng runtime |
| `runtimeOnly` | Không phù hợp nếu code cần import và gọi lớp SDK khi biên dịch |

Với một ứng dụng Spring gửi thông báo, thường khai báo `implementation`. Không dùng `api` chỉ vì muốn dependency xuất hiện ở module khác; điều đó mở rộng bề mặt API phụ thuộc của module.

## 4. Quản lý phiên bản tập trung bằng Version Catalog

Khi dự án có nhiều module Gradle hoặc nhiều thư viện cần dùng cùng phiên bản, đặt version ở `gradle/libs.versions.toml`. Version Catalog giúp tránh lặp số phiên bản trong nhiều file build.

Ví dụ `gradle/libs.versions.toml`:

```toml
[versions]
slack-java-sdk = "1.45.3"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slack-java-sdk" }
```

Sau đó, trong `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.slack.api.client)
}
```

Hoặc trong `build.gradle`:

```groovy
dependencies {
    implementation libs.slack.api.client
}
```

Gradle tạo accessor từ alias trong Version Catalog. Alias `slack-api-client` tương ứng accessor `libs.slack.api.client` trong Kotlin DSL. Khi nâng cấp SDK, thay đổi một dòng version trong catalog rồi review dependency graph của tất cả module dùng alias đó.

Nếu dự án chưa dùng Version Catalog, có thể quản lý qua `gradle.properties`:

```properties
slackSdkVersion=1.45.3
```

Trong `build.gradle.kts`:

```kotlin
val slackSdkVersion = providers.gradleProperty("slackSdkVersion").get()

dependencies {
    implementation("com.slack.api:slack-api-client:$slackSdkVersion")
}
```

Chọn một cơ chế quản lý phiên bản thống nhất trong repository. Không duy trì đồng thời các số phiên bản độc lập trong nhiều file vì chúng dễ lệch nhau khi nâng cấp.

## 5. Dùng cùng phiên bản cho các module Slack SDK

Nếu ứng dụng cần thêm module Slack SDK khác, khai báo version ref dùng chung trong catalog:

```toml
[versions]
slack-java-sdk = "1.45.3"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slack-java-sdk" }
slack-app-backend = { module = "com.slack.api:slack-app-backend", version.ref = "slack-java-sdk" }
slack-socket-mode = { module = "com.slack.api:slack-socket-mode", version.ref = "slack-java-sdk" }
```

Và chỉ thêm module được sử dụng:

```kotlin
dependencies {
    implementation(libs.slack.api.client)
    // Chỉ bật khi ứng dụng thực sự xử lý Slack app request/event:
    // implementation(libs.slack.app.backend)
    // Chỉ bật khi kiến trúc dùng Socket Mode:
    // implementation(libs.slack.socket.mode)
}
```

Việc dùng chung một version ref giúp các artifact thuộc Slack Java SDK được nâng cấp cùng đợt. Tuy nhiên, Gradle vẫn giải quyết các dependency transitive khác theo metadata của từng artifact; hãy kiểm tra cây dependency thay vì giả định tất cả thư viện bên thứ ba cũng có cùng version.

Không tự tạo một BOM hoặc platform dependency cho Slack SDK nếu dự án không có BOM chính thức được xác minh. Version Catalog đã đủ để quản lý tập trung các artifact mà ứng dụng khai báo trực tiếp.

## 6. Khóa phiên bản đã được phân giải bằng Dependency Locking

Khai báo version trực tiếp vẫn có thể để Gradle chọn các phiên bản transitive theo metadata và quy tắc resolution. Dependency locking lưu lại phiên bản thực tế đã được phân giải cho các configuration được khóa, giúp các lần build sau có kết quả nhất quán hơn.

Trong `build.gradle.kts` của project:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Với Groovy DSL:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Sau khi bật locking, chạy task có resolve dependency và yêu cầu Gradle ghi lock state. Ví dụ trên Windows:

```powershell
.\gradlew.bat dependencies --write-locks
```

Hoặc trên macOS/Linux:

```bash
./gradlew dependencies --write-locks
```

Gradle sẽ tạo hoặc cập nhật lock file trong repository cho các configuration được resolve. Đưa lock file vào version control để CI và máy phát triển dùng cùng dependency graph. Khi nâng cấp SDK có chủ đích, cập nhật version catalog, resolve lại dependency và review thay đổi trong lock file.

Locking không thay thế việc khai báo version trực tiếp. Nó ghi nhận kết quả phân giải, bao gồm nhiều dependency bắc cầu, để tránh việc cùng một commit build ra bộ thư viện khác nhau vào thời điểm khác nhau.

## 7. Xác minh dependency và kiểm tra xung đột

Sau khi thêm SDK, xác minh Gradle thực sự tải đúng artifact và không có phiên bản transitive bất ngờ.

Xem toàn bộ dependency của runtime classpath:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

Tìm lý do một dependency được chọn:

```powershell
.\gradlew.bat dependencyInsight --dependency slack-api-client --configuration runtimeClasspath
```

Kiểm tra compile:

```powershell
.\gradlew.bat compileJava
```

Và chạy test phù hợp của dự án:

```powershell
.\gradlew.bat test
```

Nếu dependency xuất hiện nhiều lần qua các module khác nhau, `dependencyInsight` cho biết đường dẫn kéo dependency và lý do Gradle chọn version. Tránh thêm `force` hoặc exclusion ngay khi thấy nhiều version; trước hết xác định module nào yêu cầu version đó và kiểm tra tính tương thích.

Có thể bật chế độ phát hiện version conflict để build thất bại khi cùng một module có yêu cầu version mâu thuẫn:

```kotlin
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
```

Đây là lựa chọn ở phạm vi rộng: nó có thể làm build hiện tại thất bại do xung đột đã tồn tại ở dependency khác. Chỉ bật sau khi nhóm đã đánh giá và xử lý các xung đột của toàn project.

## 8. Xác minh checksum của dependency

Dependency Verification của Gradle có thể kiểm tra checksum hoặc chữ ký của artifact tải về. Đây là lớp bảo vệ bổ sung để phát hiện artifact thay đổi ngoài dự kiến.

Tạo metadata checksum ban đầu:

```powershell
.\gradlew.bat --write-verification-metadata sha256 help
```

Gradle tạo hoặc cập nhật `gradle/verification-metadata.xml`. Review file này và commit cùng thay đổi build. Ở các lần build sau, Gradle kiểm tra artifact theo metadata đã lưu.

Không tự động chấp nhận mọi checksum mới khi nâng cấp. Xác minh nguồn artifact và thay đổi version trước, sau đó cập nhật verification metadata như một phần của pull request dependency upgrade. Nếu tổ chức đã có quy trình ký số hoặc mirror Maven nội bộ, áp dụng chính sách đó cùng với metadata của Gradle.

## 9. Chọn JDK và Gradle Wrapper tương thích

Slack SDK chạy trong ứng dụng Java, vì vậy cần kiểm tra ba yếu tố cùng nhau:

- Phiên bản JDK mà dự án dùng để compile và chạy.
- Phiên bản Gradle Wrapper được hỗ trợ bởi plugin Gradle/Spring Boot của dự án.
- Yêu cầu Java của bản Slack Java SDK đang chọn.

Có thể khai báo Java toolchain trong `build.gradle.kts`:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

Ví dụ dùng Java 17 chỉ minh họa cấu hình toolchain; hãy chọn phiên bản phù hợp với Spring Boot, runtime deployment và bản SDK đang dùng. Không nâng JDK hoặc Gradle Wrapper chỉ vì thêm một dependency nếu dự án chưa đánh giá tương thích.

Luôn dùng Gradle Wrapper (`gradlew` hoặc `gradlew.bat`) được commit trong repository thay vì phụ thuộc vào Gradle cài toàn cục trên máy. Wrapper giúp CI và máy phát triển chạy cùng phiên bản Gradle.

## 10. Không đưa credential vào cấu hình dependency

Slack bot token, app-level token, signing secret và Incoming Webhook URL không phải dependency. Chúng không được đặt trong `build.gradle`, `libs.versions.toml`, lock file hoặc source control.

Dependency chỉ mô tả thư viện cần tải. Credential phải được lấy lúc chạy từ secret manager hoặc biến môi trường được bảo vệ. Ví dụ cấu hình runtime có thể đọc token từ environment:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Không ghi token ra log khi khởi tạo `MethodsClient`, không đưa token vào tham số Gradle và không lưu credential trong file lock/verification metadata. Nếu token bị lộ, cần thu hồi hoặc xoay vòng theo quy trình quản lý ứng dụng Slack.

## 11. Quy trình nâng cấp Slack Java SDK

Nâng cấp dependency nên là một thay đổi có kiểm soát. Quy trình gợi ý:

1. Xác định lý do nâng cấp: sửa lỗi, vá bảo mật, hỗ trợ API mới hoặc tương thích JDK/Spring mới.
2. Kiểm tra release notes và thay đổi API của phiên bản dự kiến; chú ý thay đổi breaking change và dependency transitive.
3. Sửa version tập trung trong Version Catalog hoặc property duy nhất.
4. Chạy Gradle dependency insight và xem dependency graph để nhận biết version được thay đổi.
5. Cập nhật dependency lock và verification metadata sau khi đã xác minh artifact.
6. Chạy compile, unit test và integration test của Slack client.
7. Gửi thử message tới workspace/channel thử nghiệm bằng token test được bảo vệ; xác minh `chat.postMessage`, response, Block Kit và xử lý lỗi.
8. Review diff của build file, lock file và verification metadata rồi mới merge.

Không nâng cấp Slack SDK cùng lúc với nhiều thư viện nền tảng khác nếu không cần thiết. Tách thay đổi giúp xác định nguyên nhân khi compile hoặc integration test thất bại và giúp rollback dễ hơn.

## 12. Ví dụ cấu hình hoàn chỉnh tối giản

Một cấu hình Kotlin DSL có thể trông như sau.

`gradle/libs.versions.toml`:

```toml
[versions]
slack-java-sdk = "1.45.3"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slack-java-sdk" }
```

`build.gradle.kts`:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(libs.slack.api.client)
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencyLocking {
    lockAllConfigurations()
}
```

Các version trong cấu hình hoàn chỉnh vẫn là giá trị minh họa. Trong repository thật, giữ plugin Spring Boot và test dependencies đã có của dự án, chọn phiên bản SDK đã được kiểm tra và tương thích với JDK/Spring Boot đang dùng, sau đó sinh lock state và verification metadata.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `Could not find com.slack.api:slack-api-client` | Thiếu `mavenCentral()`, sai tọa độ artifact hoặc repository bị chặn | Kiểm tra group/artifact/version, repository và proxy của Gradle |
| Build tải nhiều version của module Slack | Khai báo version ở nhiều nơi hoặc module Slack SDK không đồng bộ | Dùng một version ref chung và kiểm tra `dependencyInsight` |
| Compile không tìm thấy lớp SDK | Dependency nằm ở `testImplementation`/`runtimeOnly` hoặc chưa được thêm vào module đang compile | Dùng `implementation` ở module có source gọi SDK |
| CI dùng dependency khác máy local | Chưa commit lock file hoặc môi trường build dùng wrapper khác nhau | Commit lock state và dùng Gradle Wrapper |
| Build báo checksum không khớp | Artifact thay đổi so với verification metadata hoặc metadata không đúng | Xác minh nguồn và cập nhật metadata có review |
| Nâng SDK làm compile lỗi | API hoặc dependency transitive đã thay đổi | Đọc release notes, sửa code tương thích và chạy test |
| Token bị lộ trong build log | Credential bị truyền qua tham số hoặc ghi trực tiếp vào build script | Thu hồi/rotate token và chuyển secret sang runtime secret store |

## 14. Nguyên tắc áp dụng

- Bắt đầu với `com.slack.api:slack-api-client` cho luồng gọi Slack Web API.
- Dùng `implementation` trong ứng dụng Spring; chỉ thêm module SDK khác khi có nhu cầu rõ ràng.
- Khai báo `mavenCentral()` và dùng Gradle Wrapper của repository.
- Quản lý version tập trung bằng Version Catalog hoặc một Gradle property.
- Dùng chung version ref cho các module Slack SDK được khai báo trực tiếp.
- Bật dependency locking để cố định dependency graph đã được phân giải.
- Cân nhắc dependency verification để kiểm tra checksum artifact.
- Kiểm tra JDK, Gradle Wrapper, Spring Boot và Slack SDK tương thích trước khi nâng cấp.
- Không lưu token, signing secret hoặc webhook URL trong build file hay metadata dependency.
- Mỗi lần nâng cấp cần review release notes, dependency diff, compile, test và thử gửi tới workspace thử nghiệm.

Khi khai báo `slack-api-client` đúng module và quản lý phiên bản tập trung, ứng dụng Java/Spring có nền tảng ổn định để tích hợp Slack. Dependency locking, verification và quy trình nâng cấp có kiểm thử giúp giữ các lần build nhất quán và giảm rủi ro khi thay đổi SDK.
