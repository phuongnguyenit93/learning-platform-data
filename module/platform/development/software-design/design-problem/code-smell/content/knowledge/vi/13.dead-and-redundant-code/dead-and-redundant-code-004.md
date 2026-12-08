# Kiểm tra cơ chế phản chiếu, cấu hình và nạp động trước khi xóa mã

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **mã không có tham chiếu tĩnh** với **mã thực sự không còn được sử dụng** trong hệ thống.
- Nhận biết các đường đi không hiển thị trực tiếp trong cây lời gọi: **reflection, cấu hình dạng chuỗi, dependency injection, ServiceLoader/SPI, plugin, serialization, job và cơ chế nạp động**.
- Lập kế hoạch kiểm chứng bằng **mã nguồn, cấu hình, test, artefact triển khai, lịch sử thay đổi và quan sát runtime** trước khi xóa.
- Biết giới hạn của IDE “Find Usages”, static analysis, coverage và log: **không tìm thấy bằng chứng sử dụng chưa chắc chứng minh không có người dùng**.
- Chọn cách gỡ bỏ phù hợp: xóa mã sau khi đủ bằng chứng, rút đăng ký tính năng theo lộ trình, giữ hợp đồng tương thích hoặc dừng điều tra khi còn rủi ro chưa được làm rõ.

## 1. Vấn đề: “Không tìm thấy nơi gọi” chưa đồng nghĩa “mã chết”

**Dead Code** thường chỉ phần mã không còn được thực thi hoặc không đóng góp vào hành vi cần thiết. **Redundant Code** là mã dư thừa khi cùng một hành vi hoặc thông tin đã được cung cấp ở nơi khác, và phần mã thêm vào không mang lại giá trị riêng tương xứng. Cả hai là nhóm code smell đáng kiểm tra vì làm tăng chi phí đọc hiểu, test, thay đổi và bảo trì.

Tuy nhiên, trong ứng dụng hiện đại, một phương thức hoặc lớp có thể được **gọi mà không xuất hiện dưới dạng lời gọi trực tiếp** như:

```java
new CsvExporter();
```

Ví dụ khác: hệ thống lưu tên lớp trong file cấu hình, rồi nạp theo tên khi khởi động:

```java
String className = settings.getProperty("exporter.class");
Class<?> type = Class.forName(className);
Object instance = type.getDeclaredConstructor().newInstance();
```

IDE có thể không tìm được lời gọi `new CsvExporter()`; bộ phân tích tĩnh không phải lúc nào cũng xác định được giá trị thật của `className`. Nhưng ở runtime, `CsvExporter` vẫn có thể là một thành phần bắt buộc để xuất báo cáo.

**Bài học trọng tâm:** trước khi xóa mã vì “không được gọi”, cần kiểm tra **cách mã được kết nối và kích hoạt trong môi trường chạy**, chứ không chỉ xem quan hệ import hoặc call graph.

### Phân biệt ba nhận định

| Nhận định | Điều thực sự biết | Có thể xóa ngay? |
| --- | --- | --- |
| “Không có lời gọi trực tiếp trong source đang mở” | Chưa tìm thấy quan hệ gọi bằng cú pháp thông thường | **Không**; còn đường nạp động và consumer bên ngoài |
| “Không có lời gọi trong bản build đã khảo sát” | Phạm vi kiểm tra rộng hơn nhưng vẫn có giới hạn | **Chưa chắc**; cấu hình, test và môi trường khác có thể dùng |
| “Đã xác minh không còn hợp đồng, đường kích hoạt và consumer cần giữ trong phạm vi được xác nhận” | Có bằng chứng kỹ thuật và nghiệp vụ cho việc gỡ bỏ | **Có thể xem xét xóa**, sau khi chuẩn bị test và cách khôi phục |

Việc kết luận một thành phần không còn cần thiết phải nêu rõ **phạm vi xác minh**: module nào, phiên bản nào, môi trường nào và consumer nào đã được khảo sát.

## 2. Vì sao call graph tĩnh có thể bỏ sót mã vẫn đang chạy?

Cây lời gọi tĩnh thường được xây từ các tham chiếu rõ ràng trong source code hoặc bytecode:

```mermaid
flowchart TD
    A["Controller gọi ExportService"] --> B["ExportService gọi Exporter"]
    B --> C["Lời gọi trực tiếp dễ phát hiện"]
    A --> D["Đọc cấu hình / registry / metadata"]
    D --> E["Reflection / ServiceLoader / DI / plugin loader"]
    E --> F["Class được chọn tại runtime"]
    F --> G["Hành vi thật đang được thực thi"]
```

Đường bên trái dễ được công cụ tìm usage nhận diện. Đường bên phải có thể phụ thuộc vào:

- **Giá trị trong cấu hình** thay đổi theo môi trường hoặc tenant.
- **Chuỗi tên class/bean/method** được tra cứu lúc chạy.
- **Annotation, service registry, metadata hoặc resource file** do framework đọc.
- **Phần mở rộng (plugin)** được đặt vào thư mục hoặc tải ở thời điểm triển khai.
- **Thông điệp, sự kiện, lệnh CLI hoặc job** đóng vai trò điểm vào thay vì lời gọi Java trực tiếp.
- **Consumer ngoài repository** sử dụng thư viện hoặc API công khai.

Vì vậy, câu “IDE báo 0 usages” chỉ nên được xem là **điểm bắt đầu điều tra**, không phải giấy phép xóa mã.

## 3. Cơ chế 1: Reflection nạp lớp theo tên

Reflection cho phép chương trình tìm hoặc gọi class, constructor, method và field bằng thông tin có ở runtime.

### 3.1. Ví dụ cấu hình một implementation qua tên đầy đủ

Giả sử ứng dụng có hợp đồng xuất dữ liệu:

```java
package example.export;

public interface Exporter {
    String format(String raw);
}
```

Một implementation cụ thể có thể nằm trong file `CsvExporter.java`:

```java
package example.export;

public final class CsvExporter implements Exporter {
    public CsvExporter() {}

    @Override
    public String format(String raw) {
        return "csv:" + raw;
    }
}
```

File cấu hình `application.properties` của **ví dụ minh họa**:

```properties
exporter.class=example.export.CsvExporter
```

Factory có thể khởi tạo implementation từ tên trong cấu hình:

```java
package example.export;

import java.util.Objects;
import java.util.Properties;

public final class ExporterFactory {
    public static Exporter fromConfig(Properties settings)
            throws ReflectiveOperationException {
        String className = Objects.requireNonNull(
            settings.getProperty("exporter.class"),
            "Missing exporter.class"
        );

        Class<? extends Exporter> type =
            Class.forName(className).asSubclass(Exporter.class);

        return type.getDeclaredConstructor().newInstance();
    }
}
```

Trong `ExporterFactory` không có dòng `new CsvExporter()` và thậm chí không nhắc trực tiếp tên class đó. Nhưng nếu `application.properties` chứa tên của nó thì **xóa class sẽ làm chức năng nạp exporter thất bại khi được thực thi**.

Với cấu hình trên, factory mong đợi:

1. Class có thể tìm thấy trên **classpath/module path** thích hợp.
2. Tên class và package vẫn đúng.
3. Class thực thi `Exporter`.
4. Constructor không tham số có thể truy cập trong ngữ cảnh chạy.
5. Môi trường runtime cho phép truy cập bằng reflection theo các giới hạn module và bảo mật hiện hành.

Nếu thiếu một điều kiện, hệ thống có thể gặp `ClassNotFoundException`, `NoSuchMethodException`, `IllegalAccessException` hoặc lỗi liên quan, tùy nguyên nhân.

### 3.2. Những thay đổi tưởng nhỏ nhưng có thể phá hợp đồng

- **Xóa `CsvExporter`:** cấu hình vẫn trỏ đến một tên không còn tồn tại.
- **Đổi tên hoặc chuyển package:** tên class trong cấu hình không tự cập nhật nếu không nằm trong cơ chế refactor được công cụ hiểu.
- **Xóa constructor không tham số:** factory không còn khởi tạo theo cách cũ.
- **Đổi phạm vi truy cập:** reflection có thể không còn được phép tạo instance.
- **Đổi interface hoặc kiểu trả về:** kiểm tra `asSubclass(Exporter.class)` sẽ thất bại.
- **Rút class khỏi artifact triển khai:** source vẫn có, nhưng classpath của môi trường chạy không chứa implementation.

Do đó cần kiểm tra **tên trong cấu hình, cách đóng gói, cơ chế tạo instance và hợp đồng kiểu**, không chỉ một câu lệnh Java.

### 3.3. Reflection không chỉ xảy ra ở class

Các framework có thể dùng tên phương thức, trường hoặc annotation để truy cập một thành phần:

```java
Method handler = target.getClass()
    .getMethod(configuredMethodName, Event.class);

handler.invoke(target, event);
```

Phương thức được chọn từ `configuredMethodName` có thể **không xuất hiện trong một lời gọi tĩnh thông thường**. Tương tự, serializer hoặc dependency injection framework có thể khám phá field, constructor hoặc annotation tại runtime.

**Giới hạn quan trọng:** không phải mọi mã dùng reflection đều an toàn hoặc chính xác. Việc nạp tên lớp lấy trực tiếp từ input không tin cậy có rủi ro bảo mật; trong thực tế nên giới hạn implementation được phép và kiểm soát cấu hình. Ví dụ chỉ để giải thích cơ chế phát hiện usage ẩn.

## 4. Cơ chế 2: Cấu hình kích hoạt hành vi mà mã không gọi trực tiếp

Một ứng dụng có thể cấu hình bằng nhiều định dạng và kênh:

- `.properties`, YAML, JSON, XML, TOML hoặc database cấu hình.
- Environment variables, command-line arguments, deployment manifest.
- Feature flag, route mapping, job scheduler, tên listener hoặc handler.
- Cấu hình theo tenant, theo vùng, theo phiên bản hoặc theo gói dịch vụ.
- File nằm ngoài repository nguồn, được cung cấp khi triển khai.

Ví dụ giả định:

```yaml
invoice:
  exporter:
    className: example.export.CsvExporter
  retry:
    enabled: true
```

Khi có một nhánh mã gọi `Class.forName(config.invoice.exporter.className)`, tên class là **phụ thuộc cấu hình**.

### Cần tìm cả khóa cấu hình lẫn giá trị

Nếu muốn xác định `CsvExporter` còn được dùng không, cần khảo sát hai phía:

1. **Nơi đọc khóa:** code nào truy cập `invoice.exporter.className` hoặc `exporter.class`?
2. **Nơi cấp giá trị:** file, môi trường, pipeline hoặc config service nào đang cung cấp `example.export.CsvExporter`?

Chỉ tìm chuỗi `CsvExporter` trong source là chưa đủ. Giá trị có thể được ghép chuỗi, đọc từ biến môi trường, hoặc lấy từ dịch vụ cấu hình bên ngoài.

### Phân biệt “được cấu hình” và “đang được sử dụng”

Một class có tên trong file cấu hình chưa chắc được chạy ở mọi môi trường:

- Tính năng có thể **bị tắt**.
- Cấu hình có thể thuộc một môi trường cũ.
- Tenant hoặc job dùng class ấy có thể chỉ chạy định kỳ.
- Nhánh nạp class chỉ xuất hiện khi người dùng chọn loại báo cáo cụ thể.

Tuy nhiên, “không chạy trong môi trường phát triển” **không chứng minh có thể xóa khỏi môi trường production**. Cần xác định ai sở hữu cấu hình, phạm vi còn hiệu lực và các lịch chạy hiếm gặp.

## 5. Cơ chế 3: Dependency injection và component scanning

Nhiều framework tạo đối tượng dựa trên **metadata, annotation hoặc cấu hình**, thay vì caller trực tiếp gọi constructor.

Ví dụ với cú pháp thường gặp trong hệ sinh thái Spring:

```java
import org.springframework.stereotype.Component;

@Component("legacyInvoiceExporter")
public final class LegacyInvoiceExporter {
    public String export(String invoiceId) {
        return "invoice:" + invoiceId;
    }
}
```

Một ứng dụng có thể lấy bean theo tên:

```java
Object exporter = applicationContext.getBean("legacyInvoiceExporter");
```

Hoặc framework có thể tự nối dependency thông qua type, qualifier, cấu hình hoặc bean factory. Vì thế class được dùng qua DI có thể **không hề có lời gọi `new LegacyInvoiceExporter()` trong mã nghiệp vụ**.

Nhưng **chỉ có annotation cũng chưa chứng minh class đang được sử dụng**:

- Package chứa class có thuộc phạm vi component scanning không?
- Bean có được tạo có điều kiện theo profile hoặc property không?
- Có bean khác thay thế qua override, qualifier hoặc cấu hình đặc biệt không?
- Bean được tạo lúc khởi động hay chỉ khi có yêu cầu?
- Framework hoặc extension có gọi phương thức theo tên/annotation ở runtime không?

Một class chuyển tiếp rất ít dòng có thể là **Lazy Class** nếu thật sự không có giá trị riêng; nhưng nếu nó là điểm vào DI có kiểm tra quyền, transaction, interceptor hoặc cấu hình vòng đời, xóa nó có thể phá hệ thống.

**Nguyên tắc:** xem **hợp đồng framework và cấu hình chạy thật**, không quyết định từ thân class hoặc số lượng tham chiếu tĩnh.

## 6. Cơ chế 4: ServiceLoader, SPI và nạp plugin

Trong Java, `ServiceLoader` cho phép tìm implementation thông qua **Service Provider Interface (SPI)**. Implementation không nhất thiết được nhắc đến trong code ứng dụng.

Ví dụ:

```java
package example.export;

public interface ExportPlugin {
    String format(String raw);
}
```

Một provider:

```java
package example.export;

public final class CsvExportPlugin implements ExportPlugin {
    public CsvExportPlugin() {}

    @Override
    public String format(String raw) {
        return "csv:" + raw;
    }
}
```

Ứng dụng duyệt các provider:

```java
import java.util.ServiceLoader;

for (ExportPlugin plugin : ServiceLoader.load(ExportPlugin.class)) {
    String result = plugin.format("sample");
    // Sử dụng result theo hợp đồng của ứng dụng.
}
```

Trong cách đóng gói provider bằng classpath/JAR truyền thống, file resource:

```text
META-INF/services/example.export.ExportPlugin
```

có thể chứa đúng một dòng:

```text
example.export.CsvExportPlugin
```

Đây là **đường tham chiếu quan trọng**. Nếu IDE chỉ tìm code Java, `CsvExportPlugin` có thể trông như không có người dùng nhưng lại được `ServiceLoader` khám phá thông qua resource.

Ở ứng dụng dùng **Java Platform Module System (JPMS)**, nhà cung cấp còn có thể được khai báo bằng `provides ... with ...` trong module descriptor. Các nền tảng plugin khác có thể dùng manifest, registry, entry point metadata hoặc thư mục extension.

### Trước khi xóa plugin, kiểm tra ít nhất

- Interface/contract nào định nghĩa provider?
- Resource hay module descriptor nào đăng ký implementation?
- Artifact phân phối có còn chứa file đăng ký và class tương ứng không?
- Class có constructor/provider method đáp ứng quy tắc tải của cơ chế đang dùng không?
- Có môi trường, job hoặc tenant nào thực sự chọn provider này?
- Có extension bên ngoài dựa vào tên hoặc khả năng tương thích của provider không?

**Không kết luận “không có new nên xóa”.** Cần kiểm tra **đăng ký**, **khả năng nạp** và **nhu cầu nghiệp vụ**.

## 7. Cơ chế 5: serialization, routing, job và entry point từ bên ngoài

Các đường sử dụng ẩn không giới hạn ở reflection rõ ràng trong code.

| Cơ chế | Vì sao dễ bị bỏ sót | Bằng chứng nên kiểm tra |
| --- | --- | --- |
| **JSON/XML serialization** | Framework đọc trường, constructor, getter hoặc annotation theo quy tắc runtime | DTO/schema, JSON mapper, hợp đồng API, test serialize/deserialize |
| **Dependency injection** | Container tạo class theo annotation hoặc registry | Component scan, bean configuration, profile, qualifier, runtime wiring |
| **HTTP route / RPC endpoint** | Framework gọi handler khi nhận request từ bên ngoài | Route mapping, gateway, API schema, kiểm thử endpoint, consumer |
| **Job scheduler** | Method chỉ được gọi theo lịch hoặc tên job trong cấu hình | Scheduler config, job registry, tần suất, log thực thi các chu kỳ hiếm |
| **Message/event listener** | Broker hoặc framework gọi handler theo topic, queue, event type | Subscription, schema, tên handler, test event delivery |
| **CLI / script / batch** | Một lệnh được gọi ngoài mã ứng dụng | Entry point, shell script, deployment job, tài liệu vận hành |
| **Plugin / SPI** | Class được khám phá theo resource/manifest hoặc classloader | Metadata đăng ký, đóng gói, test nạp provider |
| **Consumer của thư viện** | Repository hiện tại không chứa các caller ngoài | Semantic versioning, API công khai, downstream consumers, deprecation |

Một DTO ít phương thức hoặc một handler không có call site rõ ràng **có thể là entry point quan trọng**, không phải Dead Code.

### Đừng nhầm tên gọi với bằng chứng sử dụng

Ngược lại, một annotation như `@Deprecated` hay `@Component` **không tự chứng minh** class vẫn cần thiết. Nó cho biết một cơ chế hoặc ý định thiết kế có thể tồn tại, rồi cần kiểm tra cấu hình runtime và hợp đồng thật.

## 8. Ví dụ chẩn đoán hoàn chỉnh: nghi vấn `CsvExporter` là mã chết

Giả sử nhóm chuẩn bị xóa `CsvExporter` vì báo cáo IDE hiển thị **0 usages**.

### Bước 1 — Phát biểu giả thuyết có thể bị bác bỏ

> “`CsvExporter` không còn được dùng vì không thấy lời gọi trực tiếp. Nếu đúng, không có cấu hình, registry, SPI, plugin hay consumer ngoài nào cần class này trong các phiên bản được hỗ trợ. Tôi sẽ kiểm tra các đường nạp động và test khởi tạo trước khi xóa.”

Cách viết này tốt hơn “class không được dùng, xóa luôn” vì nêu rõ **điều kiện để kết luận**.

### Bước 2 — Liệt kê các đường kích hoạt tiềm năng

```mermaid
flowchart TD
    A["Nghi vấn: CsvExporter không có static usages"] --> B["Tìm tên class và khóa cấu hình"]
    A --> C["Kiểm tra reflection và factory"]
    A --> D["Kiểm tra SPI / plugin metadata"]
    A --> E["Kiểm tra DI / route / job / serialization"]
    B --> F["Xác định môi trường và consumer"]
    C --> F
    D --> F
    E --> F
    F --> G{"Có contract hoặc đường nạp còn cần thiết?"}
    G -->|"Có"| H["Giữ, hoặc thay thế có kế hoạch tương thích"]
    G -->|"Chưa đủ chứng cứ"| I["Bổ sung test, đối chiếu owner và runtime"]
    G -->|"Không, đã xác minh"| J["Lập kế hoạch loại bỏ có kiểm thử"]
```

### Bước 3 — Tìm ở các loại nguồn phù hợp

Trong **một repository ví dụ**, có thể điều tra bằng IDE, tìm kiếm text và kiểm tra cấu hình. Các lệnh dưới đây **chỉ minh họa**, không phải bằng chứng đã chạy trên repository đang học:

```bash
# Tìm tên class đầy đủ hoặc tên ngắn trong mã và cấu hình.
rg -n 'CsvExporter|example\.export\.CsvExporter' .

# Tìm những cơ chế nạp bằng tên hoặc registry.
rg -n 'Class\.forName|loadClass|getDeclaredConstructor|ServiceLoader' .

# Tìm khóa cấu hình và cách chọn implementation.
rg -n 'exporter\.class|className|plugin|provider' .

# Tìm thông tin ServiceLoader và metadata đăng ký.
rg --files | rg 'META-INF/services|module-info\.java|MANIFEST\.MF'
```

Để tránh kết quả nhiễu hoặc bỏ sót, hãy giới hạn đúng phạm vi module, file cấu hình và artifact liên quan. Tìm kiếm theo chuỗi sẽ **không phát hiện hết** tên class được ghép động, cấu hình nằm ngoài source hoặc consumer không nằm trong repository.

Cũng cần đọc lịch sử theo **đúng đường dẫn đã xác nhận**, chẳng hạn:

```bash
git log --oneline -- path/to/CsvExporter.java
git log -S 'exporter.class' --oneline
```

Lịch sử có thể giúp tìm lý do class được thêm hoặc một lần migration trước đây, nhưng **không tự chứng minh cấu hình production hiện tại** vẫn còn hoặc đã mất.

### Bước 4 — Kiểm tra artifact và môi trường

Giả sử code cho phép hai cấu hình:

| Môi trường (giả định) | Khóa `exporter.class` | Điều có thể xảy ra |
| --- | --- | --- |
| Development | `example.export.JsonExporter` | `CsvExporter` không được nạp trong luồng kiểm tra |
| Staging | `example.export.CsvExporter` | Cần class tồn tại trong artifact |
| Production tenant A | `example.export.JsonExporter` | Có thể không dùng CSV trong tenant này |
| Production tenant B | `example.export.CsvExporter` | CSV vẫn là hành vi cần hỗ trợ |

Đây là **bảng giả định minh họa**, không phải quan sát thực tế. Chỉ chạy test trong môi trường development có thể không phát hiện lỗi khi staging hoặc tenant B khởi động.

Điểm quan trọng là phải xác định **phạm vi môi trường, tenant, feature flag, lịch job và phiên bản artifact** mà nhóm cam kết hỗ trợ.

### Bước 5 — Kết luận theo bằng chứng, không theo mong muốn

- Nếu cấu hình còn trỏ tới `CsvExporter` và chức năng CSV vẫn thuộc yêu cầu: **không xóa**.
- Nếu CSV đã bị thay thế, nhưng có consumer hoặc cấu hình lịch sử còn tồn tại: **lập kế hoạch migration và tương thích**, không xóa trực tiếp.
- Nếu cấu hình cũ đã được loại bỏ ở mọi phạm vi có thẩm quyền, test chứng minh đường thay thế hoạt động và không còn hợp đồng ngoài: **có thể loại bỏ** với kiểm chứng thích hợp.
- Nếu vẫn chưa biết một nhóm tenant hoặc consumer bên ngoài có dùng không: **kết luận chưa đủ bằng chứng**, điều tra thêm hoặc xin quyết định từ owner.

Một quyết định không xóa ở thời điểm hiện tại có thể là lựa chọn chính xác, tránh nhầm rủi ro production thành cơ hội “dọn code”.

## 9. Kiểm thử nạp động: điều gì cần được bảo vệ?

### 9.1. Unit test để xác nhận class được nạp từ cấu hình

Tiếp tục ví dụ `Exporter` và `ExporterFactory` ở mục 3. Một test JUnit 5 có thể mô tả hợp đồng:

```java
package example.export;

import static org.junit.jupiter.api.Assertions.*;
import java.util.Properties;
import org.junit.jupiter.api.Test;

class ExporterFactoryTest {
    @Test
    void loadsConfiguredCsvExporter() throws Exception {
        Properties settings = new Properties();
        settings.setProperty(
            "exporter.class",
            "example.export.CsvExporter"
        );

        Exporter exporter = ExporterFactory.fromConfig(settings);

        assertEquals("csv:sample", exporter.format("sample"));
    }

    @Test
    void failsClearlyForUnknownClass() {
        Properties settings = new Properties();
        settings.setProperty(
            "exporter.class",
            "example.export.DoesNotExist"
        );

        assertThrows(
            ClassNotFoundException.class,
            () -> ExporterFactory.fromConfig(settings)
        );
    }
}
```

Test này **có thể chứng minh** đường nạp reflection hoạt động với một tên class cụ thể **trong môi trường test**. Nó không chứng minh mọi bản triển khai có file cấu hình đúng hoặc mọi plugin trong production đều hoạt động.

### 9.2. Test ServiceLoader/SPI

Với provider `CsvExportPlugin` ở mục 6, một integration test trên **artifact có đủ resource đăng ký** có thể kiểm tra:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ServiceLoader;
import org.junit.jupiter.api.Test;

class ExportPluginDiscoveryTest {
    @Test
    void discoversCsvProvider() {
        boolean found = ServiceLoader.load(ExportPlugin.class)
            .stream()
            .anyMatch(p -> p.type().equals(CsvExportPlugin.class));

        assertTrue(found, "CSV provider must be registered");
    }
}
```

Một test như trên phải chạy với **đúng classpath/module path và resource**. Test trực tiếp `new CsvExportPlugin()` chỉ chứng minh bản thân class hoạt động, **không chứng minh cơ chế tìm provider** đang đăng ký đúng.

### 9.3. Chọn test theo đường kích hoạt

| Đường dùng mã | Test/kiểm chứng cần cân nhắc |
| --- | --- |
| Reflection theo tên class | Khởi tạo bằng **đúng khóa và giá trị cấu hình**; lỗi khi tên sai |
| DI/container | Khởi động application context với profile/feature flag liên quan; xác nhận bean được chọn |
| ServiceLoader / SPI | Test khám phá provider từ artifact thực tế, không chỉ khởi tạo trực tiếp |
| Serialization | Round-trip dữ liệu, schema tương thích, giá trị cũ và mới |
| HTTP/RPC handler | Test request tới endpoint/route; kiểm tra authorization và contract |
| Job/scheduled task | Test scheduler registration và thực thi job trong tình huống thích hợp |
| Message listener | Test gửi event vào channel tương ứng và kết quả handler |
| Plugin nạp riêng | Test cài đặt, khám phá, kích hoạt, cập nhật và gỡ plugin |
| Consumer thư viện | Contract/API compatibility và xác minh caller/downstream khi có thể |

**Chỉ chạy unit test cho business logic là chưa đủ** nếu rủi ro nằm ở cơ chế tìm và kích hoạt thành phần.

### 9.4. Cẩn thận với test chỉ chứng minh hiện tại

Một test cấu hình được viết lại theo implementation mới có thể xanh dù **đường cấu hình cũ đã bị mất**. Để bảo vệ việc xóa mã, hãy xác nhận trước:

- Hợp đồng nào cần giữ và hợp đồng nào được phép ngừng hỗ trợ?
- Môi trường nào vẫn còn giá trị cấu hình cũ?
- Consumer nào có quyền yêu cầu tương thích?
- Có cần phép thử với artifact đã đóng gói và triển khai không?

Nếu thay đổi contract có chủ đích, test mới phải diễn đạt **yêu cầu được phê duyệt**, không tự động gắn nhãn “refactoring giữ nguyên hành vi”.

## 10. Các bằng chứng có giới hạn: usage, coverage và telemetry

Khi điều tra dead code, dễ hiểu nhầm các phép đo.

### 10.1. “Find Usages = 0”

Điều này cho thấy **công cụ chưa tìm thấy tham chiếu theo cơ chế mà nó hỗ trợ**. Công cụ có thể bỏ sót:

- Chuỗi cấu hình hoặc resource metadata.
- Reflection được gọi với tên ghép động.
- DI, plugin, classloader, generated code.
- Consumer ở repository/artefact khác.
- Runtime hook chỉ đăng ký qua tên hoặc annotation.

**Kết luận hợp lệ:** cần kiểm tra thêm. **Kết luận không hợp lệ:** class chắc chắn không bao giờ chạy.

### 10.2. Coverage = 0%

Coverage đo **mức thực thi trong những lần chạy test đã đo**. Nếu không có test nào bật tính năng xuất CSV, provider có thể có coverage 0 dù production vẫn dùng theo lịch hàng tháng.

Coverage thấp là một **điểm cần khảo sát test và đường thực thi**, không phải chứng cứ đủ để xóa mã.

### 10.3. Không có log hoặc metric gần đây

Không thấy log có thể vì:

- Tính năng ít dùng hoặc chạy theo mùa.
- Môi trường được quan sát không bao gồm tenant liên quan.
- Log sampling, retention hoặc filter đã loại dữ liệu.
- Đường chạy không được instrument.
- Lỗi xảy ra trước thời điểm ghi log.

Telemtry/quan sát runtime có giá trị khi **phạm vi đo và thời gian quan sát phù hợp** với vòng đời tính năng, nhưng không thay thế xác nhận hợp đồng với owner.

### 10.4. Ít commit hoặc class lâu không đổi

Một component hiếm thay đổi có thể chính là **ranh giới ổn định** với một đối tác hoặc dữ liệu lịch sử. Không nên coi “lâu không sửa” là bằng chứng vô ích.

Ngược lại, một class được thường xuyên sửa có thể đang bị giữ vì nợ kỹ thuật; cần xem **lý do sửa và rủi ro thực**, không chỉ tần suất.

## 11. Ma trận bằng chứng trước khi quyết định xóa

Có thể ghi lại kết quả khảo sát cho từng ứng viên:

| Nhóm kiểm chứng | Câu hỏi cần trả lời | Ví dụ bằng chứng có thể lưu |
| --- | --- | --- |
| **Static usages** | Còn caller/import/reference trực tiếp nào? | Kết quả IDE/search cùng phạm vi và phiên bản |
| **Reflection** | Có tên class/method/constructor được nạp động? | Factory, test nạp, cấu hình class name |
| **Registry / SPI** | Class có còn được đăng ký qua resource hoặc manifest? | Entry `META-INF/services`, module descriptor, plugin manifest |
| **DI / framework** | Có bean/endpoint/listener/job được kích hoạt ở runtime? | Wiring config, context test, route/event registration |
| **Config / flags** | Môi trường hoặc tenant nào chọn implementation này? | Danh mục cấu hình có chủ sở hữu, phạm vi, ngày hiệu lực |
| **Public compatibility** | Có downstream consumer hoặc API được cam kết? | Contract, version policy, xác nhận của owner |
| **Runtime / observability** | Có bằng chứng thực thi hoặc lỗi liên quan không? | Trace/metric có phạm vi và giới hạn rõ |
| **Behavior tests** | Gỡ bỏ có làm thay đổi hợp đồng cần giữ không? | Unit/integration/packaged artifact tests |
| **Rollback** | Có cách phục hồi nếu giả thuyết sai? | Kế hoạch release/khôi phục artifact và cấu hình |

### Kết luận theo mức độ tin cậy

- **Đủ bằng chứng để giữ:** có đường sử dụng hoặc hợp đồng đang còn hiệu lực.
- **Đủ bằng chứng để đề xuất loại bỏ:** các đường kích hoạt có liên quan đã được khảo sát, owner xác nhận không còn nhu cầu, thay thế và kiểm thử phù hợp.
- **Chưa đủ bằng chứng:** có khoảng trống về cấu hình, consumer, môi trường hoặc runtime. **Không tự gắn nhãn mã chết chắc chắn**.

Trong báo cáo, nên ghi **những gì chưa kiểm tra** thay vì biến sự thiếu thông tin thành câu “không có người dùng”.

## 12. Lựa chọn cách gỡ bỏ an toàn

Không phải mọi ứng viên Dead Code đều nên bị xóa ngay một lần. Một số hướng phù hợp:

### 12.1. Xóa trực tiếp khi phạm vi nhỏ và có đủ bằng chứng

Ví dụ một phương thức private chỉ được gọi bởi một nhánh đã bị xóa, không bị phản chiếu hay đăng ký động, không có contract ngoài; test của phần liên quan đã đủ. Khi ấy xóa phương thức có thể đơn giản và ít rủi ro.

Dù vậy, vẫn nên đọc caller và test để kiểm chứng không còn biến thể đường đi ngoài dự kiến.

### 12.2. Gỡ đăng ký trước, gỡ implementation sau

Với plugin hoặc handler được kích hoạt qua registry, có thể cần một lộ trình:

1. Xác nhận loại bỏ tính năng được chấp thuận và các consumer được thông báo.
2. Dừng **đăng ký/kích hoạt** provider ở phạm vi được chọn.
3. Quan sát lỗi và hành vi sử dụng trong thời gian phù hợp với chu kỳ hoạt động.
4. Sau khi kiểm chứng không còn phụ thuộc, xóa implementation và cấu hình cũ.
5. Cập nhật tài liệu/hợp đồng phân phối theo chính sách phiên bản.

Đây là một **chiến lược chuyển đổi**, không phải chỉ thị phải tách thành hai lần release trong mọi trường hợp. Gỡ đăng ký cũng có thể phá hệ thống nếu consumer vẫn kỳ vọng provider; cần test và kế hoạch rollback.

### 12.3. Deprecation hoặc compatibility shim

Với API thư viện có consumer ngoài, có thể cần giữ một lớp/phương thức chuyển tiếp tạm thời, đánh dấu ngừng khuyến nghị sử dụng và có kế hoạch loại bỏ theo chính sách tương thích.

Một wrapper như vậy **không nên vội coi là Lazy Class**, vì vai trò tương thích của nó là một trách nhiệm thực.

### 12.4. Giữ code trong khi thu thập thêm bằng chứng

Nếu không thể xác định các plugin do khách hàng tự cài hoặc một tenant còn dùng cấu hình cũ, quyết định hợp lý có thể là:

- Giữ class.
- Thêm phép kiểm chứng đường nạp.
- Xác định owner và phạm vi hỗ trợ.
- Đặt điều kiện cụ thể cho lần xem xét tiếp theo.

**Không nên xóa chỉ để đạt chỉ số “ít code hơn”.** Chi phí duy trì một lớp nhỏ đôi khi thấp hơn rủi ro xóa nhầm một điểm vào hiếm dùng nhưng quan trọng.

## 13. Quan hệ với các code smell khác

Khi đánh giá mã chết hoặc mã dư, cần tránh những “cải thiện” làm phát sinh vấn đề thiết kế mới.

| Code smell | Quan hệ với quyết định xóa mã |
| --- | --- |
| **Long Method** | Một nhánh không còn dùng có thể làm hàm dài; nhưng đừng xóa nhánh được chọn động qua mode hoặc config khi chưa xác minh |
| **Large Class** | Nhiều handler cũ làm lớp phình to; cần xác định mỗi handler còn được route/registry dùng không |
| **Duplicate Code** | Hai implementation trông giống nhau có thể phục vụ hai contract khác nhau; chỉ xóa bản sao khi biết chúng thuộc cùng quy tắc và phạm vi dùng |
| **Feature Envy** | Chuyển hoặc xóa hành vi phải tôn trọng nơi sở hữu dữ liệu/quy tắc, không làm rò rỉ phụ thuộc sang tầng khác |
| **Shotgun Surgery** | Một cấu hình tên class có thể liên kết nhiều môi trường; đổi tên/xóa class mà bỏ sót config gây lỗi diện rộng |
| **Lazy Class / Lazy Element** | Một wrapper mỏng có thể thừa, nhưng cũng có thể là entry point reflection, DI hoặc compatibility layer |
| **Comments masking problems** | Comment “đã không dùng nữa” cần xác minh bằng thực tế cấu hình và runtime, không được tin như bằng chứng độc lập |

**Giảm mã là phương tiện, không phải mục tiêu.** Một refactor đúng phải làm **trách nhiệm rõ và khả năng thay đổi an toàn hơn**.

## 14. Quy trình thực hành để kiểm chứng trước khi xóa

Khi gặp một class không có lời gọi trực tiếp, có thể dùng trình tự sau.

### Bước 1 — Ghi danh tính và phạm vi

Ghi tên đầy đủ của class, package, module, artifact, tính năng liên quan và phiên bản đang khảo sát. Kiểm tra class có công khai hay là một entry point được framework quản lý.

### Bước 2 — Tìm tham chiếu tĩnh và nguồn tham chiếu ẩn

Không chỉ dùng “Find Usages”; tìm **tên đầy đủ, tên đơn, khóa cấu hình, resource, manifest, module descriptor, DI definition, route, listener, job** và cách ghép tên động.

### Bước 3 — Xác định ai có quyền kích hoạt

Liệt kê môi trường, tenant, feature flag, lịch chạy, consumer hoặc plugin loader. Hỏi owner về phạm vi còn hỗ trợ; **không suy đoán từ config dev**.

### Bước 4 — Viết test/kiểm tra đường nạp

Kiểm tra bằng đúng cơ chế kích hoạt: reflection, DI context, SPI, endpoint, job hoặc event. Kiểm chứng cả trường hợp thiếu class và lỗi cấu hình thích hợp.

### Bước 5 — Đối chiếu lịch sử và yêu cầu nghiệp vụ

Vì sao class từng tồn tại? Một thay đổi trước đây đã thay thế nó thật chưa? Có bug, hợp đồng hoặc dữ liệu lịch sử nào khiến nó vẫn cần thiết không?

### Bước 6 — Chọn hành động nhỏ nhất có căn cứ

Giữ, thêm test/telemetry, rút đăng ký có kiểm soát, dùng compatibility layer hoặc xóa khi đủ bằng chứng. Tách **thay đổi hợp đồng** khỏi **refactoring giữ hành vi**.

### Bước 7 — Kiểm chứng bản đóng gói và khả năng khôi phục

Chạy bộ test phù hợp, xác minh class/resource/config trong artifact và luồng kích hoạt ở môi trường đại diện. Chuẩn bị cách rollback cho thành phần có rủi ro triển khai.

### Bước 8 — Ghi quyết định và điểm dừng

Ghi rõ phạm vi đã kiểm tra, hạn chế còn tồn tại, owner phê duyệt, test đã thực sự chạy và kết luận. Không cần kéo dài điều tra nếu bằng chứng đã đủ và rủi ro được kiểm soát.

## 15. Mẫu hồ sơ chẩn đoán

Một hồ sơ ngắn có thể giúp người review hiểu **vì sao xóa hoặc giữ** mà không phải suy đoán.

```text
Ứng viên:
  example.export.CsvExporter

Nghi vấn:
  IDE báo không có static usages; có thể là Dead Code.

Cơ chế nạp tiềm năng:
  Class.forName theo exporter.class.
  ServiceLoader/SPI nếu có provider registration.
  DI/plugin hoặc consumer thư viện ngoài nếu có.

Bằng chứng từ mã:
  Tên lớp xuất hiện trong cấu hình nào?
  Có factory, registry, resource hoặc annotation nào liên quan?

Phạm vi:
  Module/artifact/version, môi trường và tenant được khảo sát.

Bằng chứng từ test:
  Test nạp qua cấu hình: <điền kết quả thực>
  Test SPI/DI/endpoint nếu có: <điền kết quả thực>

Bằng chứng từ lịch sử:
  Commit/PR thay thế exporter hoặc xác nhận còn giữ chức năng.

Bằng chứng runtime:
  Log/trace/metric cùng khoảng thời gian và giới hạn quan sát.

Hợp đồng bên ngoài:
  Consumer nào được hỗ trợ? Owner nào xác nhận ngừng dùng?

Giới hạn/điểm chưa biết:
  Ví dụ tenant chưa kiểm tra hoặc cấu hình cấp ngoài repo.

Kết luận:
  GIỮ / CHỜ KIỂM CHỨNG / ĐỀ XUẤT XÓA

Phương án thực hiện:
  Xóa trực tiếp, migration, deprecation hoặc gỡ đăng ký từng bước.

Kiểm chứng và rollback:
  Test artifact/triển khai phù hợp; cách phục hồi nếu sai giả thuyết.
```

Đây là **mẫu thông tin**, không phải báo cáo đã chạy test. Khi viết pull request thật, không điền “PASS” hoặc “không có consumer” nếu chưa có bằng chứng tương ứng.

## 16. Những sai lầm cần tránh

1. **“Không có Find Usages thì chắc chắn mã chết.”** Công cụ có thể bỏ sót reflection, config, plugin, DI, serialization và consumer ngoài.
2. **“Không thấy class được gọi trong test nên production không dùng.”** Test có thể thiếu feature flag, tenant hoặc job chạy định kỳ.
3. **“Coverage 0% nghĩa là có thể xóa.”** Coverage chỉ phản ánh các lần test đã chạy và phạm vi đo.
4. **“Class chỉ có một phương thức là Lazy Class vô ích.”** Nó có thể là port, adapter, điểm vào framework hoặc shim tương thích.
5. **“Tên class trong config cũ chứng minh vẫn cần giữ mã vĩnh viễn.”** Config có thể hết hiệu lực; phải xác định phạm vi và owner.
6. **“Chỉ cần rename class bằng IDE, mọi nơi sẽ tự đổi.”** Chuỗi FQCN trong file ngoài source hoặc bên ngoài repository có thể không được cập nhật.
7. **“Test trực tiếp constructor đủ kiểm chứng plugin.”** Cần test chính cơ chế đăng ký và khám phá provider.
8. **“Có log trong một tháng là đủ kết luận tính năng không còn ai dùng.”** Có thể có job quý/năm hoặc tenant hiếm khi kích hoạt.
9. **“Gỡ registration không thay đổi hành vi vì class vẫn còn.”** Ngừng đăng ký có thể khiến plugin hoặc route biến mất khỏi runtime.
10. **“Xóa dead code và thay chính sách cùng một lượt cũng được.”** Cần tách thay đổi cấu trúc, thay đổi hợp đồng và thay đổi nghiệp vụ để dễ kiểm chứng.
11. **“Chỉ có một implementation thì bỏ interface và SPI.”** Ranh giới kiến trúc hoặc hợp đồng plugin có thể quan trọng hơn số lượng implementation.
12. **“Không biết consumer nào dùng thì cứ xóa rồi sửa sau.”** Với hệ thống có dữ liệu, giao dịch hoặc plugin của khách hàng, rủi ro có thể lớn; cần quyết định dựa trên phạm vi hỗ trợ và cách khôi phục.

## 17. Bài tập vận dụng

### Tình huống A — Exporter không có lời gọi trực tiếp

Một lớp `LegacyCsvExporter` không được IDE tìm thấy bất kỳ nơi gọi nào. Tuy nhiên, repository có `ExporterFactory` dùng `Class.forName(configuredName)`. Cấu hình development dùng JSON exporter; cấu hình của một tenant production chưa được khảo sát.

**Câu hỏi:**

1. Có đủ bằng chứng để xóa `LegacyCsvExporter` không?
2. Bạn sẽ tìm tên class ở những loại nguồn nào?
3. Test nào kiểm tra được **đúng cơ chế nạp theo cấu hình**?
4. Nếu owner xác nhận tenant production không còn dùng CSV, còn phải kiểm tra điều gì về hợp đồng xuất dữ liệu hoặc dữ liệu lịch sử?

**Gợi ý:** cần phân biệt kết quả tìm static usage với mức độ chắc chắn về cấu hình runtime và consumer được hỗ trợ.

### Tình huống B — Provider của ServiceLoader

Một implementation `PdfReportPlugin` chỉ xuất hiện trong file `META-INF/services/example.report.ReportPlugin`, không có lời gọi Java tới constructor. Khi phát hành, nhóm đóng gói provider vào JAR plugin.

**Câu hỏi:**

1. Tại sao IDE có thể báo class không có usages?
2. Xóa resource đăng ký hoặc class sẽ ảnh hưởng việc khám phá plugin thế nào?
3. Test nào nên chạy với JAR đã đóng gói, thay vì chỉ unit test trực tiếp lớp?
4. Nếu plugin đã được thay thế, cần chứng minh gì trước khi bỏ phiên bản cũ?

### Tình huống C — Bean theo profile

Một class `LegacyInvoiceHandler` có annotation của DI framework nhưng không có caller trực tiếp. Profile `legacy-billing` có thể kích hoạt nó ở một hệ thống triển khai riêng.

**Câu hỏi:**

1. Annotation có đủ để kết luận class đang được dùng không?
2. Những profile, bean registration và cấu hình môi trường nào cần xác nhận?
3. Nếu một test application context không bật profile ấy vẫn xanh, có đủ bằng chứng để xóa không?
4. Làm sao phân biệt compatibility layer có giá trị với một forwarding class thực sự thừa?

### Tình huống D — DTO bị cho là không dùng

Một DTO `ArchivePaymentRecord` không được code nghiệp vụ gọi trực tiếp. Nhưng file dữ liệu lưu lâu năm dùng tên kiểu và trường của DTO trong quá trình deserialize.

**Câu hỏi:**

1. Những hợp đồng serialization nào cần xem?
2. Nếu xóa DTO, luồng đọc dữ liệu lịch sử có thể lỗi ở đâu?
3. Cần test với **dữ liệu cũ đại diện** hay chỉ dữ liệu mới?
4. Nếu muốn migration, bạn sẽ tách giai đoạn chuyển dữ liệu và loại bỏ class thế nào?

### Bài tập tổng hợp: lập quyết định có bằng chứng

Giả sử có bốn ứng viên: một private helper không có caller, một plugin qua ServiceLoader, một bean chỉ bật bằng profile đặc biệt và một compatibility facade cho thư viện đã phát hành. Hãy lập bảng:

| Ứng viên | Đường kích hoạt tiềm năng | Bằng chứng cần kiểm tra | Kết luận tạm |
| --- | --- | --- | --- |
| Private helper | Có thể chỉ có lời gọi tĩnh | Caller, reflection theo tên, test liên quan | Chưa đủ/đề xuất xóa sau xác minh |
| ServiceLoader provider | SPI resource/module descriptor | Artifact và test khám phá | Giữ hoặc migration |
| Bean theo profile | DI config/annotation/profile | Profile, context test, owner triển khai | Chưa đủ |
| Public compatibility facade | Downstream API consumer | Version policy, khách hàng dùng API | Giữ hoặc deprecate có kế hoạch |

Viết một hồ sơ theo mẫu mục 15, nêu rõ **bằng chứng ủng hộ, bằng chứng phản bác và giới hạn chưa biết**. Đề xuất hành động nhỏ nhất an toàn; không cần chọn “xóa” cho tất cả.

## Ghi nhớ

**Không có lời gọi trực tiếp chưa đủ chứng minh một lớp là Dead Code.** Trước khi xóa, hãy kiểm tra **reflection, cấu hình, DI, ServiceLoader/SPI, plugin, serialization, route, job và consumer bên ngoài**; đối chiếu test, lịch sử thay đổi và phạm vi runtime đang được hỗ trợ. Chỉ số và IDE giúp tìm ứng viên, nhưng quyết định cần dựa trên **hợp đồng và đường kích hoạt thực tế**. Mục tiêu của refactoring là giảm mã dư thừa một cách an toàn, không làm mất hành vi hoặc ranh giới kiến trúc quan trọng.
