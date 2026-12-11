# Giới hạn cam kết mở rộng độc lập khi hai chiều vẫn có ràng buộc nghiệp vụ

Bridge tách **Abstraction** khỏi **Implementor** để hai chiều biến thể có thể phát triển độc lập qua một hợp đồng ổn định. Tuy nhiên, điều đó không có nghĩa mọi Abstraction đều có thể ghép với mọi ConcreteImplementor. Trong hệ thống thực tế, một cặp có thể không hợp lệ vì thiếu năng lực kỹ thuật, vi phạm quy tắc nghiệp vụ, sai vùng dữ liệu hoặc không đáp ứng yêu cầu về vòng đời tài nguyên.

Vì vậy, cần hiểu đúng cam kết của Bridge: mẫu thiết kế giảm phụ thuộc giữa hai chiều và cho phép mở rộng từng phía; nó không tự tạo ra tính tương thích cho mọi tổ hợp. Thiết kế phải mô tả rõ những cặp được hỗ trợ, kiểm tra điều kiện ghép ở nơi phù hợp và từ chối sớm các cấu hình không hợp lệ.

## 1. Hai chiều độc lập không đồng nghĩa với mọi tổ hợp đều hợp lệ

Giả sử một hệ thống xuất tài liệu có hai chiều biến thể:

- **Loại xuất tài liệu:** bản công khai và bản mật.
- **Backend lưu trữ:** lưu cục bộ và kho lưu trữ bảo mật.

Bridge giúp mỗi loại xuất tài liệu làm việc qua interface `ExportBackend`, trong khi mỗi backend tự chịu trách nhiệm lưu nội dung. Tuy nhiên, bản mật phải được mã hóa khi lưu và phải tuân thủ chính sách lưu giữ. Backend cục bộ đơn giản có thể không đáp ứng các yêu cầu đó.

Ma trận tương thích có thể như sau:

| Loại xuất | Local backend | Secure archive backend |
|---|---|---|
| Tài liệu công khai | Được phép | Được phép |
| Tài liệu mật | Không hợp lệ: thiếu mã hóa và kiểm soát lưu giữ | Được phép nếu đáp ứng chính sách |

Đây là tập hợp các cặp hợp lệ, không phải tích Descartes đầy đủ giữa hai hệ phân cấp. Khi thêm backend mới, ta chỉ cần xác định nó đáp ứng những yêu cầu nào. Khi thêm loại xuất mới, ta khai báo yêu cầu tương ứng và xác định backend nào có thể thực hiện.

Nếu ép mọi backend phải giả lập mọi chức năng, hợp đồng Implementor sẽ phình to và có thể chứa các phương thức không có ý nghĩa với một số implementation. Nếu bỏ qua ràng buộc và cho phép ghép tùy ý, lỗi có thể xuất hiện quá muộn, chẳng hạn sau khi dữ liệu mật đã được chuyển đến một nơi lưu trữ không phù hợp.

## 2. Phân loại các ràng buộc giữa hai chiều

Ràng buộc không chỉ đến từ việc một class có triển khai interface hay không. Trước khi quyết định cách ghép, hãy phân biệt các nhóm điều kiện sau:

| Loại ràng buộc | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Hợp đồng kỹ thuật | Backend có thực hiện các thao tác bắt buộc không? | Có thể ghi và đọc nội dung hay không? |
| Năng lực | Backend có tính năng mà loại abstraction yêu cầu không? | Mã hóa khi lưu, kiểm soát thời hạn lưu, hỗ trợ giao dịch |
| Nghiệp vụ và tuân thủ | Cặp này có được phép theo chính sách không? | Tài liệu mật chỉ được lưu ở vùng đã phê duyệt |
| Dữ liệu và định dạng | Dữ liệu có tương thích với giới hạn backend không? | Kích thước tối đa, encoding, định dạng tệp |
| Vòng đời và tài nguyên | Backend có phù hợp với thời gian và phạm vi sử dụng không? | Một renderer gắn với canvas, một session gắn với request |
| Vận hành | Backend có đáp ứng yêu cầu triển khai không? | Timeout, throughput, tính sẵn sàng hoặc vị trí địa lý |

Một cặp có thể triển khai đúng interface nhưng vẫn không đáp ứng quy tắc nghiệp vụ. Ngược lại, backend có đủ năng lực kỹ thuật nhưng không được phép dùng trong một tenant hoặc khu vực cụ thể. Do đó, kiểm tra kiểu Java chỉ là một phần của kiểm tra tương thích.

## 3. Giữ hợp đồng Implementor nhỏ và có ý nghĩa

Hợp đồng chung nên chứa những thao tác cốt lõi mà mọi ConcreteImplementor hợp lệ đều có thể thực hiện. Không thêm hàng loạt phương thức tùy chọn chỉ để bao phủ mọi tính năng riêng của từng backend.

Ví dụ, `ExportBackend` có thể cung cấp thao tác lưu một artifact và mô tả những năng lực backend hỗ trợ:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

enum ExportCapability {
    WRITE,
    ENCRYPTION_AT_REST,
    RETENTION_CONTROL
}

enum DataClassification {
    PUBLIC,
    CONFIDENTIAL
}

final class ExportArtifact {
    private final String title;
    private final String content;
    private final DataClassification classification;

    ExportArtifact(String title, String content,
                   DataClassification classification) {
        this.title = Objects.requireNonNull(title, "title");
        this.content = Objects.requireNonNull(content, "content");
        this.classification = Objects.requireNonNull(
                classification, "classification");
    }

    String title() {
        return title;
    }

    String content() {
        return content;
    }

    DataClassification classification() {
        return classification;
    }
}

interface ExportBackend {
    Set<ExportCapability> capabilities();

    void store(ExportArtifact artifact);
}
```

`ExportBackend` không biết `PublicExport` hay `ConfidentialExport`. Nó chỉ công bố năng lực và cung cấp thao tác lưu. Kiểu `ExportArtifact` là dữ liệu trung lập của ứng dụng, không phải request hoặc response riêng của một nhà cung cấp lưu trữ.

Danh sách năng lực phải phản ánh đúng hành vi thực tế. Một backend khai báo `ENCRYPTION_AT_REST` phải thực sự mã hóa dữ liệu trong trạng thái lưu; chỉ thêm tên năng lực vào tập hợp không tạo ra bảo đảm an toàn. Contract test và kiểm thử cấu hình cần xác nhận implementation thực hiện đúng điều đã công bố.

### Khi nào nên dùng capability interface?

Tập `capabilities()` phù hợp khi cần kiểm tra cấu hình hoặc hiển thị năng lực của backend. Nếu client cần gọi trực tiếp một thao tác riêng, chẳng hạn mở transaction hoặc áp dụng retention lock, nên cân nhắc một interface năng lực riêng như `TransactionalBackend` hoặc `RetentionControlledBackend`.

Không nên biến capability thành một danh sách vô hạn các cờ không có ngữ nghĩa rõ ràng. Một capability nên đại diện cho cam kết có thể kiểm thử. Nếu hai backend cùng khai báo một capability nhưng thực hiện với mức bảo đảm khác nhau, cần làm rõ hợp đồng hoặc tách thành các mức năng lực riêng.

## 4. Kiểm tra tương thích khi tạo Abstraction

Có thể kiểm tra các năng lực bắt buộc tại constructor của abstraction cơ sở. Khi một cặp không hợp lệ, việc tạo đối tượng thất bại ngay tại điểm lắp ghép, trước khi thao tác xuất dữ liệu được gọi.

```java
abstract class DocumentExport {
    private final ExportBackend backend;

    protected DocumentExport(
            ExportBackend backend,
            Set<ExportCapability> requiredCapabilities) {
        this.backend = Objects.requireNonNull(backend, "backend");

        Set<ExportCapability> missing =
                EnumSet.noneOf(ExportCapability.class);
        missing.addAll(requiredCapabilities);
        missing.removeAll(backend.capabilities());

        if (!missing.isEmpty()) {
            throw new IllegalArgumentException(
                    "Backend is missing required capabilities: " + missing);
        }
    }

    protected abstract ExportArtifact createArtifact(
            String title, String content);

    public final void export(String title, String content) {
        backend.store(createArtifact(title, content));
    }
}

final class PublicExport extends DocumentExport {
    PublicExport(ExportBackend backend) {
        super(backend, EnumSet.of(ExportCapability.WRITE));
    }

    @Override
    protected ExportArtifact createArtifact(String title, String content) {
        return new ExportArtifact(
                title, content, DataClassification.PUBLIC);
    }
}

final class ConfidentialExport extends DocumentExport {
    ConfidentialExport(ExportBackend backend) {
        super(backend, EnumSet.of(
                ExportCapability.WRITE,
                ExportCapability.ENCRYPTION_AT_REST,
                ExportCapability.RETENTION_CONTROL));
    }

    @Override
    protected ExportArtifact createArtifact(String title, String content) {
        return new ExportArtifact(
                title, content, DataClassification.CONFIDENTIAL);
    }
}
```

`PublicExport` chỉ yêu cầu khả năng ghi. `ConfidentialExport` yêu cầu thêm mã hóa khi lưu và kiểm soát thời hạn lưu. Abstraction chỉ kiểm tra qua interface `ExportBackend`; nó không cần biết tên hoặc kiểu class cụ thể nào.

Kiểm tra ở constructor có ưu điểm là không thể vô tình tạo một đối tượng mật với backend thiếu năng lực thông qua các constructor công khai này. Tuy nhiên, nếu quy tắc phụ thuộc tenant, khu vực, loại hợp đồng hoặc nội dung cụ thể, một tập capability tĩnh có thể chưa đủ. Khi đó, hãy bổ sung policy có ngữ cảnh tại tầng điều phối.

## 5. Hai ConcreteImplementor và cách ghép hợp lệ

Ví dụ có một backend lưu cục bộ chỉ hỗ trợ ghi cơ bản và một backend lưu trữ bảo mật hỗ trợ cả ba năng lực:

```java
final class LocalFileBackend implements ExportBackend {
    @Override
    public Set<ExportCapability> capabilities() {
        return Collections.unmodifiableSet(
                EnumSet.of(ExportCapability.WRITE));
    }

    @Override
    public void store(ExportArtifact artifact) {
        System.out.println("Lưu cục bộ: " + artifact.title());
    }
}

final class SecureArchiveBackend implements ExportBackend {
    @Override
    public Set<ExportCapability> capabilities() {
        return Collections.unmodifiableSet(EnumSet.of(
                ExportCapability.WRITE,
                ExportCapability.ENCRYPTION_AT_REST,
                ExportCapability.RETENTION_CONTROL));
    }

    @Override
    public void store(ExportArtifact artifact) {
        System.out.println("Lưu kho bảo mật: " + artifact.title());
        // Implementation thực tế phải mã hóa và áp dụng retention policy.
    }
}
```

Lắp ghép các cặp được hỗ trợ:

```java
ExportBackend local = new LocalFileBackend();
ExportBackend secureArchive = new SecureArchiveBackend();

DocumentExport publicLocal = new PublicExport(local);
DocumentExport publicArchive = new PublicExport(secureArchive);
DocumentExport confidentialArchive =
        new ConfidentialExport(secureArchive);

publicLocal.export("Thông báo", "Nội dung công khai");
publicArchive.export("Thông báo", "Bản lưu công khai");
confidentialArchive.export("Hồ sơ", "Nội dung mật");
```

Nếu tạo `new ConfidentialExport(local)`, constructor ném `IllegalArgumentException` vì backend không công bố hai năng lực bắt buộc. Cặp sai bị chặn khi tạo object graph, không phải đợi đến lúc dữ liệu được lưu.

## 6. Đặt quy tắc nghiệp vụ phức tạp ở policy hoặc factory

Capability mô tả năng lực tương đối ổn định của backend. Các điều kiện như vùng dữ liệu được phép, quyền của tenant, hạn mức dung lượng hoặc trạng thái giấy phép thường phụ thuộc ngữ cảnh và có thể thay đổi theo request. Không nên nhồi tất cả vào `ExportBackend.capabilities()` hoặc thêm các nhánh `instanceof` vào Abstraction.

Có thể tách một policy tương thích ở tầng điều phối:

```java
interface ExportCompatibilityPolicy {
    void validate(
            DataClassification classification,
            ExportBackend backend,
            String tenantRegion);
}

final class ExportComposition {
    private final ExportCompatibilityPolicy compatibilityPolicy;

    ExportComposition(ExportCompatibilityPolicy compatibilityPolicy) {
        this.compatibilityPolicy = Objects.requireNonNull(
                compatibilityPolicy, "compatibilityPolicy");
    }

    DocumentExport createConfidentialExport(
            ExportBackend backend, String tenantRegion) {
        compatibilityPolicy.validate(
                DataClassification.CONFIDENTIAL, backend, tenantRegion);
        return new ConfidentialExport(backend);
    }
}
```

Policy có thể kiểm tra backend có đủ capability, tenant có được phép dùng vùng lưu trữ đó hay không và cấu hình hiện tại có tuân thủ hợp đồng hay không. `ExportComposition` gọi policy trước khi tạo abstraction. Trong hệ thống thật, policy có thể nhận một object context có kiểu rõ ràng thay cho chuỗi `tenantRegion`.

Hãy đặt mỗi quy tắc ở nơi có đủ thông tin để quyết định:

- Năng lực kỹ thuật ổn định thuộc hợp đồng hoặc metadata của Implementor.
- Quy tắc nghiệp vụ phụ thuộc ngữ cảnh thuộc policy của ứng dụng hoặc domain service.
- Chọn implementation và tạo object graph thuộc factory hoặc composition root.
- Thực thi thao tác lưu thuộc ConcreteImplementor.

Nếu quy tắc tương thích được lặp ở nhiều caller, hãy tập trung nó vào một policy/factory. Nếu chỉ có một quy tắc đơn giản và cố định, constructor validation có thể đủ; không cần tạo thêm tầng trừu tượng chỉ để chuyển vài dòng kiểm tra.

## 7. Mở rộng một chiều mà vẫn giữ ma trận tương thích rõ ràng

Khi thêm backend mới, trước hết xác định các năng lực mà nó thực sự cung cấp. Ví dụ, `EncryptedCloudBackend` có thể hỗ trợ `WRITE` và `ENCRYPTION_AT_REST`, nhưng chưa hỗ trợ `RETENTION_CONTROL`. Backend đó dùng được với `PublicExport`, nhưng chưa đủ điều kiện cho `ConfidentialExport` theo hợp đồng hiện tại.

Khi thêm loại xuất mới, xác định các yêu cầu của nó trước khi chọn backend. Ví dụ, `LegalHoldExport` có thể cần `WRITE`, `ENCRYPTION_AT_REST` và `RETENTION_CONTROL`, đồng thời cần một policy xác nhận thời hạn giữ hồ sơ không ngắn hơn thời hạn pháp lý. Không cần tạo một class `EncryptedCloudLegalHoldExport`; chỉ cần thêm abstraction mới và kiểm tra các điều kiện ghép.

| Thay đổi | Việc cần làm | Điều không nên giả định |
|---|---|---|
| Thêm ConcreteImplementor | Triển khai hợp đồng chung, khai báo capability và kiểm thử cam kết | Backend mới mặc nhiên tương thích với mọi abstraction |
| Thêm RefinedAbstraction | Khai báo yêu cầu năng lực và quy tắc nghiệp vụ của nó | Mọi implementation hiện có đều đáp ứng |
| Bổ sung capability | Xác định ngữ nghĩa, cập nhật implementation và contract test | Chỉ thêm enum là đã có hành vi |
| Thay đổi quy tắc tương thích | Cập nhật policy và kiểm thử ma trận được phép | Cấu hình cũ vẫn luôn hợp lệ |

Độc lập ở đây nghĩa là mỗi chiều có thể được phát triển mà không phải nhân bản class của chiều kia. Khi thêm biến thể, hệ thống vẫn phải kiểm tra xem biến thể đó có thể tham gia những cặp nào.

## 8. Tránh các cách kiểm tra tương thích mong manh

| Cách làm | Vấn đề | Cách xử lý |
|---|---|---|
| `if (backend instanceof SecureArchiveBackend)` | Policy phụ thuộc tên class và khó mở rộng | Kiểm tra capability hoặc policy qua hợp đồng |
| Cho mọi backend implement phương thức không hỗ trợ rồi ném `UnsupportedOperationException` | Hợp đồng hứa quá nhiều và không thay thế được thật sự | Thu gọn interface hoặc tách capability interface |
| Chỉ kiểm tra interface đã được triển khai | Bỏ qua giới hạn nghiệp vụ và cấu hình | Kiểm tra capability cùng policy có ngữ cảnh |
| Rải ma trận `if/else` ở nhiều caller | Các nơi gọi có thể đưa ra quyết định khác nhau | Tập trung kiểm tra ở factory hoặc compatibility policy |
| Bỏ qua lỗi cấu hình và chỉ kiểm tra khi thao tác chạy | Lỗi xuất hiện muộn, có thể sau khi dữ liệu đã được xử lý | Fail fast khi khởi tạo hoặc trước thao tác có tác dụng phụ |
| Coi capability khai báo là bằng chứng bảo mật | Metadata có thể sai hoặc implementation có lỗi | Kiểm thử và thực thi biện pháp bảo vệ ngay trong backend |

Không nên biến bảng tương thích thành một danh sách class cụ thể cần cập nhật mỗi khi có backend mới. Hãy mô tả điều kiện theo năng lực và quy tắc có ý nghĩa. Nếu một quan hệ thật sự đặc thù, đặt nó trong policy chuyên biệt với tên rõ ràng và kiểm thử được.

## 9. Kiểm thử ma trận tương thích

Kiểm thử cần bao phủ cả cặp hợp lệ lẫn cặp bị từ chối. Chỉ kiểm tra rằng từng backend có thể lưu dữ liệu là chưa đủ; phải xác nhận loại abstraction không thể ghép với backend thiếu năng lực.

Một bộ kiểm thử nên xác nhận:

1. `PublicExport` có thể dùng với `LocalFileBackend`.
2. `PublicExport` có thể dùng với `SecureArchiveBackend`.
3. `ConfidentialExport` có thể dùng với `SecureArchiveBackend`.
4. `ConfidentialExport` từ chối `LocalFileBackend` ngay khi khởi tạo.
5. Mỗi backend thực hiện đúng những capability mà nó công bố.
6. Policy từ chối khu vực hoặc tenant không được phép, kể cả khi backend có đủ capability kỹ thuật.

Ví dụ kiểm tra cặp không hợp lệ bằng JUnit:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ExportCompatibilityTest {
    @Test
    void confidentialExportRejectsLocalBackend() {
        ExportBackend local = new LocalFileBackend();

        assertThrows(IllegalArgumentException.class,
                () -> new ConfidentialExport(local));
    }
}
```

Trong contract test của `SecureArchiveBackend`, cần xác minh nội dung mật thực sự được mã hóa và retention policy được áp dụng. Một test chỉ kiểm tra `capabilities()` trả về enum tương ứng không chứng minh hành vi bảo mật đã hoạt động.

Khi ma trận lớn, hãy biểu diễn các cặp được hỗ trợ trong dữ liệu test có cấu trúc hoặc kiểm thử policy theo bảng. Mỗi lần thêm loại abstraction hoặc backend, cập nhật danh sách cặp hợp lệ và các trường hợp phải bị từ chối.

## 10. Quy trình thiết kế ma trận tương thích

1. **Liệt kê hai chiều biến thể.** Xác định đâu là biến thể của hành vi cấp cao và đâu là cách thực thi nền tảng.
2. **Ghi các cặp hợp lệ.** Không giả định mọi tổ hợp đều được hỗ trợ; ghi rõ lý do cho các cặp bị cấm.
3. **Tách năng lực khỏi quy tắc nghiệp vụ.** Capability mô tả điều backend làm được; policy mô tả điều ứng dụng được phép làm trong một ngữ cảnh.
4. **Giữ hợp đồng chung vừa đủ.** Chỉ đưa thao tác mà mọi implementation cần cung cấp vào Implementor.
5. **Chọn nơi kiểm tra.** Dùng constructor cho bất biến đơn giản của object; dùng factory hoặc policy cho quy tắc cần nhiều ngữ cảnh.
6. **Từ chối sớm.** Kiểm tra trước khi thực hiện thao tác có tác dụng phụ hoặc chuyển dữ liệu sang backend.
7. **Kiểm thử cả hai phía của ma trận.** Xác nhận cặp hợp lệ hoạt động và cặp không hợp lệ bị chặn với lỗi có ý nghĩa.
8. **Rà soát khi mở rộng.** Mỗi backend mới khai báo capability; mỗi abstraction mới khai báo yêu cầu; policy quyết định các tổ hợp được phép.

## 11. Checklist rà soát

- [ ] Thiết kế không giả định mọi Abstraction có thể ghép với mọi ConcreteImplementor.
- [ ] Các cặp được hỗ trợ và bị từ chối được mô tả rõ.
- [ ] Implementor giữ hợp đồng cốt lõi nhỏ và ổn định.
- [ ] Capability đại diện cho cam kết cụ thể, có thể kiểm thử.
- [ ] Quy tắc nghiệp vụ phụ thuộc tenant, vùng hoặc ngữ cảnh được kiểm tra bởi policy phù hợp.
- [ ] Không dùng `instanceof` hoặc tên class concrete để phân tán logic tương thích.
- [ ] Cặp không hợp lệ bị từ chối trước khi thực hiện tác dụng phụ.
- [ ] Contract test xác nhận backend thực hiện đúng capability đã công bố.
- [ ] Khi thêm một chiều biến thể, ma trận tương thích và kiểm thử được cập nhật.

Bridge cho phép hai chiều biến thể tiến hóa độc lập ở mức cấu trúc và hợp đồng. Các ràng buộc nghiệp vụ vẫn quyết định cặp nào được phép kết hợp. Khi mô hình hóa capability, policy và điểm lắp ghép một cách rõ ràng, hệ thống có thể mở rộng mà không nhân bản lớp cho từng tổ hợp và cũng không chấp nhận những kết hợp sai quy tắc.
