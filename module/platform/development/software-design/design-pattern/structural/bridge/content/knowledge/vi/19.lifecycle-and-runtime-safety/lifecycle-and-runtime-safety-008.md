# Xử lý lỗi một phần khi một hành vi cấp cao gồm nhiều thao tác triển khai

Trong mẫu **Bridge**, abstraction giữ một tham chiếu đến hợp đồng implementation và ủy quyền các thao tác nền tảng cho concrete implementor. Một hành vi cấp cao đôi khi gồm nhiều thao tác triển khai liên tiếp: chuẩn bị tài nguyên, ghi dữ liệu, xác minh, kích hoạt và dọn dẹp. Nếu một bước thất bại sau khi các bước trước đã tạo tác động, hệ thống có thể ở trạng thái **hoàn thành một phần**.

Bridge giúp tách nghiệp vụ khỏi công nghệ thực thi, nhưng bản thân mẫu này không tạo ra transaction, rollback hay tính nguyên tử. Muốn xử lý an toàn, cần xác định vòng đời của thao tác, trạng thái nào đã được ghi nhận, thao tác nào có thể lặp lại, bước nào có thể bù trừ và cách xử lý khi không biết backend đã commit hay chưa.

Bài học sử dụng quy trình phát hành một gói phần mềm làm ví dụ. Abstraction quyết định chính sách phát hành; implementation có thể lưu gói trên hệ thống tệp hoặc object storage. Cả hai backend đều phải đáp ứng hợp đồng chung, nhưng cách chúng chuẩn bị, ghi, xác minh và kích hoạt tài nguyên có thể khác nhau.

## 1. Nhận diện lỗi một phần trong một hành vi cấp cao

Giả sử một lệnh `publish()` thực hiện các bước:

1. Chuẩn bị vùng lưu trữ tạm.
2. Ghi nội dung gói phát hành.
3. Xác minh checksum và metadata.
4. Kích hoạt phiên bản mới để người dùng có thể truy cập.
5. Dọn dẹp tài nguyên tạm hoặc phiên bản cũ theo chính sách.

Nếu bước ghi dữ liệu thất bại, vùng tạm có thể đã tồn tại. Nếu bước kích hoạt gặp timeout, backend có thể đã kích hoạt thành công nhưng phản hồi không đến được ứng dụng. Nếu dọn dẹp thất bại, phiên bản mới có thể đã hoạt động trong khi tài nguyên cũ vẫn còn.

```mermaid
flowchart TD
    A[Publish request] --> B[Prepare]
    B --> C[Write]
    C --> D[Verify]
    D --> E[Activate]
    E --> F[Cleanup]
    F --> G[Completed]
    B -. lỗi .-> X[Partial failure]
    C -. lỗi .-> X
    D -. lỗi .-> X
    E -. timeout / kết quả chưa rõ .-> Y[Reconcile state]
    F -. lỗi .-> Z[Cleanup pending]
```

Không nên coi mọi lỗi là “thao tác chưa xảy ra”. Cần phân biệt:

- **Thất bại trước khi có tác động:** backend từ chối yêu cầu trước khi tạo tài nguyên.
- **Thất bại sau một số tác động:** dữ liệu tạm hoặc một phần nội dung đã được ghi.
- **Thất bại có kết quả chưa rõ:** backend có thể đã hoàn tất thao tác nhưng ứng dụng không nhận được phản hồi.
- **Thất bại khi dọn dẹp:** hành vi chính đã thành công, nhưng tài nguyên phụ vẫn còn.

## 2. Xác định hai chiều Bridge và trách nhiệm của từng phía

Trong ví dụ phát hành:

- **Chiều abstraction:** `RoutineRelease` và `CriticalRelease`. Chúng biểu diễn chính sách nghiệp vụ như yêu cầu phê duyệt, mức kiểm tra hoặc điều kiện phát hành.
- **Chiều implementation:** `FilePublicationBackend` và `ObjectStoragePublicationBackend`. Chúng thực hiện các thao tác lưu trữ và kích hoạt theo công nghệ riêng.

Abstraction điều phối quy trình cấp cao dựa trên các thao tác có ý nghĩa chung. Concrete implementor chuyển các thao tác đó thành bước cụ thể của hệ thống tệp hoặc object storage.

```mermaid
classDiagram
    class Release {
        -PublicationBackend backend
        +publish(id, package)
        #validate(package)
    }
    class RoutineRelease
    class CriticalRelease
    class PublicationBackend {
        <<interface>>
        +prepare(id, metadata)
        +write(id, content, checksum)
        +verify(id, checksum)
        +activate(id)
        +state(id)
        +abortIfNotActive(id)
    }
    class FilePublicationBackend
    class ObjectStoragePublicationBackend
    Release <|-- RoutineRelease
    Release <|-- CriticalRelease
    Release --> PublicationBackend : ủy quyền
    PublicationBackend <|.. FilePublicationBackend
    PublicationBackend <|.. ObjectStoragePublicationBackend
```

Không phải mọi backend đều phải dùng cùng một transaction nội bộ. Hợp đồng chỉ quy định ngữ nghĩa của các bước: chuẩn bị một lần phát hành, ghi nội dung, xác minh, kích hoạt, truy vấn trạng thái và hủy phần chưa kích hoạt. Backend chịu trách nhiệm thực hiện những bước đó đúng với đặc tính công nghệ của nó.

### Tránh đưa chi tiết backend vào abstraction

`Release` không nên biết đường dẫn tệp tạm, tên bucket, multipart upload ID, SQL transaction hay API riêng của nhà cung cấp. Những chi tiết đó thuộc concrete implementor. Tuy nhiên, các trạng thái và thao tác trong interface phải có ngữ nghĩa chung đủ rõ để abstraction điều phối được.

Nếu các backend không thể cung cấp cùng ngữ nghĩa cho một chuỗi thao tác, đừng ép chúng vào một interface quá chi tiết. Có thể định nghĩa một thao tác cấp cao hơn như `publishAtomically(request)` để mỗi backend tự xử lý nhiều bước bên trong. Chỉ đưa các primitive ra hợp đồng khi abstraction thực sự cần điều phối chúng và các bước có ý nghĩa tương đương ở mọi implementation.

## 3. Thiết kế trạng thái và các điểm chuyển tiếp

Trước khi viết xử lý lỗi, hãy mô tả trạng thái hợp lệ của một lần phát hành. Một mô hình tối thiểu:

| Trạng thái | Ý nghĩa | Thao tác tiếp theo có thể có |
|---|---|---|
| `NOT_FOUND` | Backend chưa ghi nhận lần phát hành này. | `prepare` |
| `PREPARED` | Vùng tạm hoặc phiên phát hành đã được tạo. | `write`, `abort` |
| `WRITTEN` | Nội dung đã được ghi. | `verify`, `abort` |
| `VERIFIED` | Nội dung khớp checksum và có thể kích hoạt. | `activate`, `abort` |
| `ACTIVE` | Phiên bản đã được công bố. | Trả receipt; không được abort như tài nguyên tạm. |
| `ABORTED` | Tài nguyên chưa kích hoạt đã được hủy. | Kết thúc hoặc tạo lần phát hành mới với ID khác. |
| `UNKNOWN` | Không thể xác định trạng thái có thẩm quyền. | Đối soát trước khi retry hoặc bù trừ. |

```mermaid
stateDiagram-v2
    [*] --> NOT_FOUND
    NOT_FOUND --> PREPARED: prepare
    PREPARED --> WRITTEN: write
    WRITTEN --> VERIFIED: verify
    VERIFIED --> ACTIVE: activate
    PREPARED --> ABORTED: abort
    WRITTEN --> ABORTED: abort
    VERIFIED --> ABORTED: abort
    ACTIVE --> [*]
    ABORTED --> [*]
    PREPARED --> UNKNOWN: mất kết nối / không đọc được trạng thái
    WRITTEN --> UNKNOWN: mất kết nối / không đọc được trạng thái
    VERIFIED --> UNKNOWN: mất kết nối / không đọc được trạng thái
    UNKNOWN --> ACTIVE: reconcile
    UNKNOWN --> ABORTED: reconcile và bù trừ
```

Các trạng thái là một phần của hợp đồng runtime. Không nên chỉ dựa vào một biến boolean `success` vì nó không phân biệt được đã chuẩn bị, đã ghi, đã kích hoạt hay đã dọn dẹp.

## 4. Hợp đồng implementation có thể truy vấn và phục hồi

Mỗi lần phát hành cần một ID ổn định. ID này đóng vai trò idempotency key để backend nhận diện các lần gọi lặp lại cùng một yêu cầu.

```java
import java.util.Objects;

record PublicationId(String value) {
    PublicationId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Publication ID không được rỗng");
        }
    }
}

record ReleasePackage(
    String name,
    byte[] content,
    String checksum,
    String approvalToken
) {
    ReleasePackage {
        Objects.requireNonNull(name);
        Objects.requireNonNull(content);
        Objects.requireNonNull(checksum);
        content = content.clone();
    }

    @Override
    public byte[] content() {
        return content.clone();
    }
}

enum PublicationState {
    NOT_FOUND,
    PREPARED,
    WRITTEN,
    VERIFIED,
    ACTIVE,
    ABORTED,
    UNKNOWN
}

enum PublicationPhase {
    PREPARE,
    WRITE,
    VERIFY,
    ACTIVATE
}

record PublicationReceipt(PublicationId id) {}

interface PublicationBackend {
    void prepare(PublicationId id, String name, String checksum);
    void write(PublicationId id, byte[] content, String checksum);
    void verify(PublicationId id, String expectedChecksum);
    void activate(PublicationId id);
    PublicationState state(PublicationId id);
    void abortIfNotActive(PublicationId id);
}
```

Hợp đồng trên cần quy định thêm các bảo đảm sau:

- Các thao tác được gọi lặp với cùng `PublicationId` và cùng nội dung phải có kết quả xác định; nếu ID được dùng với checksum khác, backend phải từ chối.
- `state(id)` trả về trạng thái có thẩm quyền hoặc `UNKNOWN` nếu backend chưa thể xác định.
- `abortIfNotActive(id)` phải an toàn khi gọi nhiều lần và tuyệt đối không xóa một lần phát hành đã `ACTIVE`.
- `activate(id)` phải có ngữ nghĩa idempotent theo ID. Nếu backend không thể bảo đảm điều đó, caller không được tự động retry khi kết quả chưa rõ.
- Các lỗi backend phải giữ nguyên nguyên nhân gốc để chẩn đoán; không trả thành công khi backend chưa xác nhận kết quả.

## 5. Điều phối hành vi cấp cao trong abstraction

`Release` điều phối các bước theo cùng một giao thức. Các refined abstraction áp dụng chính sách riêng trước khi bắt đầu, ví dụ phát hành quan trọng cần token phê duyệt.

```java
final class PartialPublicationException extends RuntimeException {
    private final PublicationId publicationId;
    private final PublicationPhase failedAt;
    private final PublicationState lastKnownState;

    PartialPublicationException(
        PublicationId id,
        PublicationPhase phase,
        PublicationState state,
        Throwable cause
    ) {
        super("Phát hành chưa hoàn tất tại bước " + phase + "; trạng thái=" + state,
              cause);
        this.publicationId = id;
        this.failedAt = phase;
        this.lastKnownState = state;
    }

    PublicationId publicationId() { return publicationId; }
    PublicationPhase failedAt() { return failedAt; }
    PublicationState lastKnownState() { return lastKnownState; }
}

abstract class Release {
    private final PublicationBackend backend;

    protected Release(PublicationBackend backend) {
        this.backend = Objects.requireNonNull(backend);
    }

    public final PublicationReceipt publish(
        PublicationId id,
        ReleasePackage releasePackage
    ) {
        Objects.requireNonNull(id);
        Objects.requireNonNull(releasePackage);
        validate(releasePackage);

        PublicationPhase phase = PublicationPhase.PREPARE;
        try {
            backend.prepare(id, releasePackage.name(), releasePackage.checksum());

            phase = PublicationPhase.WRITE;
            backend.write(id, releasePackage.content(), releasePackage.checksum());

            phase = PublicationPhase.VERIFY;
            backend.verify(id, releasePackage.checksum());

            phase = PublicationPhase.ACTIVATE;
            backend.activate(id);

            return new PublicationReceipt(id);
        } catch (RuntimeException failure) {
            PublicationState observed = readStateOrUnknown(id, failure);

            // Mất phản hồi sau commit không đồng nghĩa activation thất bại.
            if (observed == PublicationState.ACTIVE) {
                return new PublicationReceipt(id);
            }

            if (observed == PublicationState.PREPARED
                || observed == PublicationState.WRITTEN
                || observed == PublicationState.VERIFIED) {
                try {
                    backend.abortIfNotActive(id);
                    observed = backend.state(id);
                } catch (RuntimeException compensationFailure) {
                    failure.addSuppressed(compensationFailure);
                }
            }

            // Trạng thái có thể chuyển sang ACTIVE giữa lần đọc đầu và abort.
            if (observed == PublicationState.ACTIVE) {
                return new PublicationReceipt(id);
            }

            throw new PartialPublicationException(id, phase, observed, failure);
        }
    }

    private PublicationState readStateOrUnknown(
        PublicationId id,
        RuntimeException originalFailure
    ) {
        try {
            return backend.state(id);
        } catch (RuntimeException statusFailure) {
            originalFailure.addSuppressed(statusFailure);
            return PublicationState.UNKNOWN;
        }
    }

    protected abstract void validate(ReleasePackage releasePackage);
}

final class RoutineRelease extends Release {
    RoutineRelease(PublicationBackend backend) {
        super(backend);
    }

    @Override
    protected void validate(ReleasePackage releasePackage) {
        if (releasePackage.content().length == 0) {
            throw new IllegalArgumentException("Gói phát hành không được rỗng");
        }
    }
}

final class CriticalRelease extends Release {
    CriticalRelease(PublicationBackend backend) {
        super(backend);
    }

    @Override
    protected void validate(ReleasePackage releasePackage) {
        if (releasePackage.approvalToken() == null
            || releasePackage.approvalToken().isBlank()) {
            throw new SecurityException("Phát hành quan trọng cần phê duyệt");
        }
        if (releasePackage.content().length == 0) {
            throw new IllegalArgumentException("Gói phát hành không được rỗng");
        }
    }
}
```

Đoạn mã minh họa một giao thức đồng bộ, dùng exception runtime cho lỗi backend. Trong sản phẩm, cần điều chỉnh kiểu lỗi theo API thực tế và tránh giữ khóa hoặc chặn thread trong thời gian dài nếu các thao tác backend bất đồng bộ.

Có hai điểm cần chú ý:

1. `validate` chạy trước các thao tác backend. Lỗi nghiệp vụ ở đây không tạo trạng thái dở dang vì chưa có side effect.
2. Khi một thao tác backend thất bại, abstraction truy vấn trạng thái. Nếu đã `ACTIVE`, nó trả receipt thành công vì backend xác nhận commit. Nếu vẫn ở trạng thái tạm, nó yêu cầu hủy an toàn. Nếu trạng thái `UNKNOWN`, nó không đoán và không tự xóa tài nguyên.

Trong triển khai thực tế, `CriticalRelease` cần kiểm tra token phê duyệt với dịch vụ hoặc chính sách tin cậy; kiểm tra token không rỗng chỉ là minh họa vị trí của quy tắc, không phải xác thực bảo mật hoàn chỉnh.

## 6. Vì sao phải kiểm tra trạng thái trước khi bù trừ?

Giả sử `activate(id)` gửi yêu cầu đến backend. Backend kích hoạt phiên bản mới thành công, nhưng kết nối bị ngắt trước khi phản hồi đến ứng dụng. Ứng dụng nhận timeout.

Nếu ứng dụng mặc định rằng kích hoạt thất bại rồi xóa tài nguyên, nó có thể xóa phiên bản đang được người dùng truy cập. Nếu tự động gửi lại một lệnh không idempotent, có thể tạo bản phát hành trùng hoặc phát sinh side effect lặp.

Quy tắc an toàn:

- Truy vấn trạng thái bằng cùng `PublicationId`.
- Nếu `ACTIVE`, xem thao tác đã thành công và trả receipt.
- Nếu `PREPARED`, `WRITTEN` hoặc `VERIFIED`, có thể yêu cầu `abortIfNotActive` theo hợp đồng.
- Nếu `ABORTED`, ghi nhận lần phát hành đã được bù trừ.
- Nếu `UNKNOWN`, giữ lại mã thao tác và chuyển sang đối soát; không retry hoặc xóa mù quáng.

Đây là vấn đề **ambiguous commit**: caller không biết backend đã commit hay chưa. Chỉ backend hoặc một nguồn trạng thái có thẩm quyền mới có thể giải quyết sự mơ hồ đó.

## 7. Bù trừ không giống rollback của transaction

Nếu backend hỗ trợ transaction ACID bao trọn toàn bộ thao tác, có thể rollback để các thay đổi chưa commit không xuất hiện. Nhưng một hành vi Bridge có thể đi qua nhiều hệ thống: tạo tệp, upload object, cập nhật manifest, gửi sự kiện và kích hoạt phiên bản. Không có một transaction cục bộ nào tự động đảo ngược tất cả.

Khi không có transaction phân tán phù hợp, hệ thống thường dùng **compensating action** theo cách tiếp cận Saga:

| Thao tác đã thực hiện | Hành động bù trừ có thể có | Giới hạn |
|---|---|---|
| Tạo vùng tạm | Xóa vùng tạm | Có thể thất bại nếu tài nguyên đang bị sử dụng. |
| Upload nội dung chưa kích hoạt | Hủy multipart upload hoặc xóa object tạm | Có thể cần retry dọn dẹp. |
| Ghi manifest chưa công bố | Khôi phục manifest trước đó | Cần version hoặc compare-and-set để tránh ghi đè thay đổi mới hơn. |
| Kích hoạt phiên bản | Chuyển con trỏ về phiên bản trước | Không thu hồi được mọi request đã đọc phiên bản mới. |
| Gửi email thông báo | Gửi thông báo đính chính | Không thể thu hồi email đã nhận. |

Bù trừ là một hành động nghiệp vụ mới nhằm đưa hệ thống về trạng thái chấp nhận được. Nó không xóa lịch sử sự kiện và không bảo đảm thế giới bên ngoài chưa từng nhìn thấy side effect ban đầu.

Nếu thao tác đã tạo side effect không thể đảo ngược, hãy thiết kế trạng thái nghiệp vụ như `PENDING`, `ACTIVE`, `REVOKED` hoặc `COMPENSATION_REQUIRED` thay vì giả vờ rollback toàn bộ.

## 8. Ánh xạ giao thức sang các concrete implementor

Hai backend có thể thực hiện cùng hợp đồng theo cách khác nhau:

| Bước trong hợp đồng | File backend | Object storage backend |
|---|---|---|
| `prepare` | Tạo thư mục hoặc tệp tạm gắn với ID. | Tạo multipart upload hoặc vùng staging. |
| `write` | Ghi nội dung vào tệp tạm. | Upload các phần dữ liệu. |
| `verify` | Đọc lại hoặc tính checksum của tệp. | Kiểm tra checksum/metadata của object. |
| `activate` | Đổi tên hoặc cập nhật manifest trỏ tới phiên bản mới. | Hoàn tất upload và cập nhật pointer/manifest. |
| `state` | Đọc manifest và kiểm tra tài nguyên tạm. | Truy vấn object metadata, upload state và pointer. |
| `abortIfNotActive` | Xóa tài nguyên tạm nếu manifest chưa trỏ đến nó. | Hủy upload chưa hoàn tất hoặc xóa staging object chưa được tham chiếu. |

Không nên giả định mọi thao tác `rename` đều atomic. Tính nguyên tử của rename phụ thuộc hệ thống tệp, cùng filesystem hay khác filesystem và cách manifest được cập nhật. Object storage cũng có các quy tắc riêng về hoàn tất multipart upload, consistency và cập nhật pointer. Concrete implementor phải xác minh các bảo đảm của backend thật và công bố capability nếu không thể cung cấp semantics chung.

Nếu một backend chỉ có thể cung cấp `publishAtomically` chứ không thể tách `prepare/write/verify/activate` theo cách an toàn, có thể định nghĩa interface khác hoặc dùng một phương thức coarse-grained. Bridge cần một hợp đồng đúng ngữ nghĩa, không cần phơi bày mọi bước nội bộ của công nghệ.

## 9. Idempotency và chính sách retry

Retry chỉ an toàn khi có thể xác định lần gọi lặp không tạo thêm tác động ngoài ý muốn. Với quy trình nhiều bước, mỗi lần phát hành nên có ID ổn định và backend phải nhận diện cùng một yêu cầu qua ID đó.

Các quy tắc thực tế:

1. Tạo `PublicationId` một lần ở đầu workflow; giữ nguyên ID khi retry hoặc đối soát.
2. Gắn checksum hoặc fingerprint nội dung với ID. Nếu cùng ID nhưng payload khác, backend phải từ chối.
3. Thiết kế `prepare`, `write`, `verify`, `activate` và `abortIfNotActive` có thể lặp an toàn hoặc trả về trạng thái hiện tại.
4. Chỉ retry lỗi được phân loại là tạm thời, như một số lỗi kết nối hoặc throttling; không retry lỗi validation, quyền hoặc checksum sai.
5. Dùng exponential backoff có giới hạn và jitter; đặt timeout tổng cho workflow.
6. Sau timeout ở bước có side effect, truy vấn trạng thái trước khi gửi lại.
7. Không tạo ID mới cho mỗi lần retry, vì backend sẽ coi đó là một lần phát hành khác.

| Tình huống | Hành vi nên làm |
|---|---|
| `prepare` timeout, trạng thái `NOT_FOUND` | Có thể gọi lại `prepare` với cùng ID nếu hợp đồng idempotent. |
| `write` timeout, trạng thái `WRITTEN` | Không ghi một phiên bản mới; xác minh checksum rồi tiếp tục. |
| `verify` trả lỗi checksum mismatch | Không retry mù; hủy staging và điều tra dữ liệu hoặc truyền tải. |
| `activate` timeout, trạng thái `ACTIVE` | Xem là thành công, trả receipt. |
| `activate` timeout, trạng thái `VERIFIED` | Có thể retry cùng ID nếu activation idempotent. |
| Trạng thái `UNKNOWN` | Đưa vào reconciliation; không tự tạo ID mới hoặc xóa tài nguyên. |

## 10. Reconciliation khi không thể kết luận ngay

Có những trường hợp `state(id)` cũng thất bại vì backend mất kết nối. Khi đó, workflow cần lưu lại thông tin để một tiến trình đối soát thử lại sau:

- `PublicationId` và checksum mong đợi.
- Bước cuối cùng ứng dụng biết chắc đã hoàn tất.
- Thời điểm bắt đầu, lần thử cuối và lỗi gốc.
- Trạng thái cuối cùng đọc được từ backend (nếu có).
- Tình trạng bù trừ: chưa thử, đang chờ, đã thành công hoặc thất bại.

Một reconciler có thể chạy theo lịch hoặc nhận sự kiện:

1. Đọc các workflow có trạng thái `UNKNOWN` hoặc `CLEANUP_PENDING`.
2. Truy vấn backend bằng cùng `PublicationId`.
3. Nếu `ACTIVE`, đánh dấu hoàn tất và phát receipt/sự kiện cần thiết.
4. Nếu còn ở trạng thái tạm, tiếp tục xác minh hoặc yêu cầu bù trừ theo chính sách.
5. Nếu `ABORTED`, đánh dấu thất bại đã được xử lý.
6. Nếu vẫn không xác định, thử lại theo giới hạn và cảnh báo vận hành khi vượt ngưỡng.

Không nên chỉ dựa vào log để khôi phục trạng thái. Log giúp chẩn đoán; một bản ghi workflow bền vững hoặc trạng thái có thẩm quyền từ backend mới hỗ trợ đối soát đáng tin cậy sau khi tiến trình ứng dụng khởi động lại.

## 11. Kiểm soát đồng thời và thứ tự thao tác

Hai yêu cầu cùng phát hành một artifact có thể chạy song song. Nếu cả hai cùng cập nhật pointer hiện hành, một workflow có thể ghi đè kết quả của workflow kia.

Hãy xác định:

- Có cho phép hai lần phát hành cùng ID không? Nếu có, chúng phải cùng fingerprint và được xử lý idempotent.
- Hai ID khác nhau có thể cùng kích hoạt một tên phát hành không?
- Có cần optimistic locking, version number hoặc compare-and-set khi cập nhật pointer không?
- Backend có bảo đảm chỉ một lần `activate` thắng không?
- Cleanup có thể xóa tài nguyên mà workflow khác đang sử dụng không?

Một cách tiếp cận là dùng version hoặc fencing token. Khi bắt đầu workflow, backend cấp version; khi kích hoạt, yêu cầu phải khớp version hiện hành. Nếu version đã thay đổi, backend từ chối activation thay vì để một workflow cũ ghi đè kết quả mới hơn.

Không giải quyết mọi xung đột chỉ bằng `synchronized` trong một JVM. Khi nhiều instance ứng dụng cùng thao tác một backend, khóa cục bộ không điều phối được các instance khác. Cần cơ chế đồng bộ tại nơi có trạng thái dùng chung hoặc một giao thức khóa/phân xử phân tán phù hợp.

## 12. Kiểm thử lỗi một phần theo từng điểm chuyển tiếp

Một bộ kiểm thử tốt phải chủ động tạo lỗi ở từng bước, không chỉ kiểm tra đường đi thành công.

| Điểm gây lỗi | Trạng thái mong đợi | Điều cần assertion |
|---|---|---|
| `prepare` trước side effect | `NOT_FOUND` | Không có tài nguyên tạm; lỗi được báo. |
| `prepare` sau khi backend đã tạo staging nhưng phản hồi mất | `PREPARED` hoặc `UNKNOWN` | Retry cùng ID hoặc reconciliation tìm được staging; không tạo bản thứ hai. |
| `write` giữa chừng | `PREPARED` hoặc `WRITTEN` | Không kích hoạt dữ liệu chưa hoàn chỉnh; cleanup an toàn. |
| `verify` checksum sai | `WRITTEN` | Không gọi `activate`; hủy hoặc giữ staging theo chính sách. |
| `activate` đã commit nhưng phản hồi mất | `ACTIVE` | Truy vấn trạng thái và trả receipt, không abort. |
| `activate` chưa commit và trả lỗi rõ ràng | `VERIFIED` | Có thể retry idempotent hoặc abort theo chính sách. |
| `abortIfNotActive` thất bại | Trạng thái tạm hoặc `UNKNOWN` | Gắn lỗi bù trừ làm suppressed/cause và đánh dấu cleanup pending. |
| `state` không truy cập được | `UNKNOWN` | Không đoán; ghi nhận workflow để reconciliation. |

### Fault-injection backend

Trong unit test của abstraction, có thể dùng fake backend có khả năng ném lỗi ở một bước đã chọn và mô phỏng lỗi xảy ra trước hoặc sau side effect. Fake này kiểm tra logic điều phối, không thay thế integration test của concrete backend.

```java
enum FailurePoint {
    NONE,
    PREPARE_BEFORE_EFFECT,
    PREPARE_AFTER_EFFECT,
    WRITE_AFTER_EFFECT,
    VERIFY,
    ACTIVATE_AFTER_COMMIT,
    ABORT
}

// Pseudocode minh họa hành vi của fake:
// - state(id) trả về trạng thái được fake lưu.
// - ACTIVATE_AFTER_COMMIT đặt state = ACTIVE rồi mới ném timeout.
// - WRITE_AFTER_EFFECT đặt state = WRITTEN rồi mới ném lỗi.
// - ABORT có thể ném lỗi để kiểm tra compensation failure.
```

Các bài kiểm thử nên xác nhận không chỉ exception được ném mà còn trạng thái cuối, số lần gọi, việc không gọi bước sau khi bước trước thất bại và cách giữ lỗi gốc.

### Integration test với backend thật

Fake không chứng minh backend thực hiện atomic rename, multipart abort, transaction hoặc compare-and-set đúng như giả định. Với mỗi concrete implementor, cần một nhóm integration test riêng:

- Ghi dữ liệu tạm rồi xác minh checksum bằng chính backend.
- Kích hoạt và đọc lại phiên bản đang hoạt động.
- Gây lỗi hoặc ngắt kết nối tại thời điểm phù hợp để quan sát trạng thái thực.
- Xác nhận abort không xóa phiên bản đã active.
- Xác nhận lệnh lặp với cùng ID không tạo duplicate.
- Kiểm tra cleanup sau lỗi và tài nguyên còn sót.

Chạy các test trên backend cô lập hoặc sandbox, không dùng dữ liệu production. Nếu việc tạo lỗi cần proxy mạng hoặc fault-injection service, ghi rõ test đang mô phỏng tầng nào và backend nào thực sự được kiểm tra.

## 13. Quan sát vận hành và cảnh báo

Lỗi một phần đôi khi không thể giải quyết ngay trong request của người dùng. Cần thiết kế khả năng quan sát để đội vận hành tìm được workflow bị mắc kẹt.

Mỗi lần phát hành nên có:

- ID tương quan ổn định (`PublicationId`) xuất hiện trong log, metric và sự kiện.
- Trạng thái hiện tại và phase cuối cùng.
- Thời gian ở trạng thái `PREPARED`, `VERIFIED`, `UNKNOWN` hoặc `CLEANUP_PENDING`.
- Số lần retry và lần đối soát gần nhất.
- Lỗi gốc cùng lỗi bù trừ nếu có.
- Số lượng tài nguyên tạm hoặc workflow quá hạn.

Tránh ghi nội dung bí mật, token phê duyệt hoặc dữ liệu nhạy cảm vào log. Có thể ghi checksum, mã tài nguyên và metadata cần thiết để điều tra.

Đặt ngưỡng cảnh báo cho workflow ở trạng thái không xác định quá lâu, cleanup thất bại nhiều lần hoặc tỷ lệ activation lỗi tăng bất thường. Một dashboard trạng thái giúp phân biệt lỗi backend tạm thời với lỗi nghiệp vụ hoặc lỗi cấu hình.

## 14. Những lỗi thiết kế thường gặp

- **Coi Bridge là transaction:** Bridge chỉ tách abstraction và implementation; nó không tự rollback nhiều thao tác.
- **Dùng một cờ `success` cho toàn workflow:** không biết bước nào đã tạo side effect và bước nào còn dang dở.
- **Abort mù quáng sau timeout:** backend có thể đã kích hoạt thành công; cần truy vấn trạng thái trước.
- **Retry với ID mới:** backend coi mỗi lần thử là một yêu cầu mới và có thể tạo nhiều phiên bản.
- **Retry thao tác không idempotent:** gây upload trùng, gửi thông báo lặp hoặc kích hoạt nhiều lần.
- **Giả định compensation là rollback:** side effect bên ngoài có thể không thể thu hồi; cần trạng thái nghiệp vụ và hành động bù trừ.
- **Để abstraction biết chi tiết công nghệ:** đường dẫn tệp, upload token hoặc SQL làm hai chiều phụ thuộc lẫn nhau.
- **Interface quá chi tiết:** nếu mỗi backend có chuỗi thao tác hoàn toàn khác nhau, ép chúng vào cùng primitive sẽ làm hợp đồng sai ngữ nghĩa.
- **Bỏ qua cleanup failure:** tài nguyên tạm bị bỏ lại mà không có trạng thái hoặc tiến trình dọn dẹp.
- **Chỉ dùng khóa trong tiến trình:** không bảo vệ được khi nhiều instance ứng dụng thao tác cùng backend.

## 15. Quy trình thiết kế và review

Khi một hành vi cấp cao gọi nhiều thao tác implementation, hãy thực hiện các bước sau:

1. Liệt kê các bước và đánh dấu điểm nào có side effect bên ngoài.
2. Định nghĩa trạng thái trước/sau mỗi bước và các trạng thái kết thúc hợp lệ.
3. Xác định thao tác nào có thể retry, thao tác nào idempotent và khóa định danh ổn định.
4. Xác định transaction nào có thể bao trọn quy trình; nếu không có, thiết kế compensation và reconciliation.
5. Đưa các thao tác có ngữ nghĩa chung vào implementor contract; giữ chi tiết backend trong concrete implementor.
6. Quy định cách xử lý kết quả không rõ sau timeout hoặc mất kết nối.
7. Quy định vòng đời tài nguyên, cleanup, đồng thời và xung đột version.
8. Viết fault-injection tests cho từng điểm lỗi và integration tests trên backend thật.
9. Bổ sung log, metric, cảnh báo và công cụ đối soát cho workflow chưa hoàn tất.

## 16. Tự kiểm tra

**Tình huống A:** `activate()` bị timeout. Có thể kết luận phát hành thất bại và gọi `abort()` ngay không?

**Gợi ý trả lời:** Không. Backend có thể đã commit nhưng phản hồi bị mất. Truy vấn trạng thái bằng cùng ID; nếu `ACTIVE`, trả receipt. Nếu trạng thái chưa kích hoạt và xác định được, mới bù trừ theo hợp đồng.

**Tình huống B:** `write()` thất bại sau khi backend đã ghi một phần nội dung. Điều gì cần được giữ lại để xử lý?

**Gợi ý trả lời:** Publication ID, checksum mong đợi, trạng thái backend và lỗi gốc. Không kích hoạt dữ liệu chưa xác minh; yêu cầu backend tiếp tục ghi idempotent hoặc hủy vùng tạm an toàn.

**Tình huống C:** `abortIfNotActive()` cũng thất bại. Có nên bỏ qua lỗi này vì thao tác chính đã thất bại không?

**Gợi ý trả lời:** Không. Đây là lỗi bù trừ, có thể để lại tài nguyên hoặc trạng thái dở dang. Giữ lỗi gốc và gắn lỗi bù trừ, ghi nhận cleanup pending và đưa workflow vào reconciliation.

**Tình huống D:** Một concrete backend có thể thực hiện toàn bộ thao tác bằng một transaction nội bộ. Có bắt buộc expose `prepare`, `write`, `verify`, `activate` cho abstraction không?

**Gợi ý trả lời:** Không. Nếu abstraction không cần điều phối từng bước, một phương thức cấp cao có ngữ nghĩa rõ ràng như `publishAtomically` có thể phù hợp hơn. Hợp đồng Bridge cần phản ánh khả năng chung, không phơi bày chi tiết không cần thiết.

**Tình huống E:** Một workflow ở trạng thái `UNKNOWN` sau khi ứng dụng khởi động lại. Log chỉ cho biết lần cuối đã gọi `activate`. Có đủ thông tin để xóa tài nguyên tạm không?

**Gợi ý trả lời:** Chưa. Cần truy vấn backend hoặc nguồn trạng thái có thẩm quyền bằng publication ID. Nếu vẫn không xác định, giữ trạng thái để đối soát tiếp và không xóa mù quáng tài nguyên có thể đang được sử dụng.

Khi một hành vi Bridge gồm nhiều thao tác triển khai, an toàn runtime phụ thuộc vào hợp đồng trạng thái và cách phục hồi chứ không chỉ vào việc gọi đúng interface. Hãy thiết kế ID idempotent, trạng thái có thể truy vấn, compensation có điều kiện và reconciliation cho kết quả chưa rõ. Nhờ vậy abstraction vẫn giữ được logic cấp cao, mỗi concrete implementor giữ chi tiết backend, và lỗi giữa chừng không biến thành dữ liệu sai hoặc tài nguyên bị xóa nhầm.
