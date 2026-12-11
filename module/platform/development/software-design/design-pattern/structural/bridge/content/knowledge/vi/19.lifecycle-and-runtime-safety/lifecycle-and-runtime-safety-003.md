# Chuyển đổi ngoại lệ kỹ thuật thành lỗi có ý nghĩa đối với abstraction

Trong Bridge, Abstraction gọi Implementor qua một hợp đồng ổn định. Nếu ConcreteImplementor để ngoại lệ riêng của SDK, driver hoặc hệ điều hành đi xuyên qua hợp đồng, Abstraction sẽ phải biết chi tiết backend để xử lý lỗi. Khi đổi backend, logic xử lý lỗi cũng có thể phải đổi theo, làm suy yếu sự độc lập mà Bridge cần tạo ra.

Hãy chuyển ngoại lệ kỹ thuật thành lỗi có ý nghĩa ở ranh giới ConcreteImplementor. Ví dụ, timeout từ một SDK lưu trữ có thể trở thành `StoreTemporarilyUnavailableException`; lỗi hạn mức của nhà cung cấp có thể trở thành `StoreQuotaExceededException`. Abstraction chỉ xử lý những tình huống có ý nghĩa với chức năng của nó, không cần import kiểu exception của từng nhà cung cấp.

## 1. Vì sao không để ngoại lệ backend đi xuyên qua Bridge?

Giả sử `Report` dùng interface `ReportStore` để lưu báo cáo. Một implementation lưu trên cloud gọi SDK và có thể ném các ngoại lệ như `CloudTimeoutException`, `CloudQuotaException` hoặc `CloudAuthorizationException`. Một implementation lưu cục bộ lại có thể ném `IOException` hoặc `AccessDeniedException`.

Nếu `Report` bắt trực tiếp tất cả các loại ngoại lệ đó, nó phải biết backend đang dùng thư viện nào và phân biệt cách mỗi thư viện biểu diễn cùng một tình huống. Khi thêm backend thứ ba, Abstraction lại cần cập nhật. Đây là phụ thuộc ngược vào chi tiết triển khai.

Ví dụ về ranh giới không mong muốn:

```java
try {
    store.save(reportId, content);
} catch (CloudTimeoutException e) {
    // Chỉ hiểu lỗi của một SDK cụ thể.
} catch (IOException e) {
    // Chỉ hiểu lỗi của một backend khác.
}
```

Abstraction nên xử lý ý nghĩa ổn định hơn:

- Kho lưu trữ tạm thời không khả dụng.
- Dung lượng hoặc hạn mức lưu trữ đã hết.
- Ứng dụng không có quyền lưu tài liệu.
- Một thao tác lưu thất bại vì nguyên nhân chưa phân loại được.

Những loại lỗi này có ý nghĩa đối với hợp đồng lưu báo cáo, bất kể backend là cloud, hệ thống tệp hay cơ sở dữ liệu.

## 2. Phân biệt ngoại lệ kỹ thuật và lỗi ở cấp abstraction

Ngoại lệ kỹ thuật mô tả cách một thư viện hoặc nền tảng báo lỗi. Lỗi ở cấp abstraction mô tả điều mà caller cần biết để quyết định bước tiếp theo.

| Ngoại lệ kỹ thuật | Ý nghĩa ở cấp `ReportStore` | Hướng xử lý có thể có |
|---|---|---|
| Timeout từ dịch vụ lưu trữ | Kho tạm thời không khả dụng | Có thể thử lại nếu thao tác an toàn và kết quả lần gọi trước không mơ hồ |
| Lỗi hạn mức từ nhà cung cấp | Hết dung lượng hoặc hạn mức | Giảm dữ liệu, giải phóng dung lượng hoặc yêu cầu tăng hạn mức |
| Lỗi xác thực/ủy quyền từ SDK | Không được phép ghi | Kiểm tra credential hoặc quyền truy cập; không thử lại liên tục |
| Lỗi I/O không phân loại | Thao tác lưu thất bại | Ghi nhận lỗi và quyết định dựa trên ngữ cảnh; không tự suy ra có thể retry |
| Lỗi cấu hình endpoint | Backend chưa được cấu hình hợp lệ | Sửa cấu hình hoặc từ chối khởi động ứng dụng |

Không nên ánh xạ theo tên exception một cách máy móc. Cần hiểu ngữ nghĩa của lỗi trong thư viện và quyết định xem abstraction có cần phân biệt nó hay không. Hai exception kỹ thuật khác tên có thể cùng ánh xạ thành một lỗi abstraction; một exception kỹ thuật tổng quát có thể cần được phân loại dựa trên mã lỗi hoặc trạng thái cụ thể.

## 3. Định nghĩa hợp đồng lỗi trung lập

Hợp đồng Implementor có thể khai báo một hệ phân cấp exception riêng của ứng dụng. Các exception này không phụ thuộc vào SDK hay driver.

```java
abstract class ReportStoreException extends Exception {
    private final boolean retryable;

    protected ReportStoreException(
            String message, boolean retryable, Throwable cause) {
        super(message, cause);
        this.retryable = retryable;
    }

    public final boolean isRetryable() {
        return retryable;
    }
}

final class StoreTemporarilyUnavailableException
        extends ReportStoreException {
    StoreTemporarilyUnavailableException(
            String message, boolean retryable, Throwable cause) {
        super(message, retryable, cause);
    }
}

final class StoreQuotaExceededException extends ReportStoreException {
    StoreQuotaExceededException(String message, Throwable cause) {
        super(message, false, cause);
    }
}

final class StoreAccessDeniedException extends ReportStoreException {
    StoreAccessDeniedException(String message, Throwable cause) {
        super(message, false, cause);
    }
}

final class StoreOperationException extends ReportStoreException {
    StoreOperationException(String message, Throwable cause) {
        super(message, false, cause);
    }
}
```

`isRetryable()` là một gợi ý có ngữ nghĩa ở cấp hợp đồng, không phải lời hứa rằng caller phải retry. Ví dụ, timeout có thể được đánh dấu retryable nếu backend biết thao tác có thể thử lại an toàn. Lỗi hạn mức và quyền truy cập không trở nên thành công chỉ bằng cách gọi lại, nên không đánh dấu retryable.

Interface Implementor khai báo các lỗi trung lập này:

```java
interface ReportStore {
    void save(String reportId, byte[] content)
            throws ReportStoreException;
}
```

`Report` chỉ phụ thuộc vào `ReportStore` và `ReportStoreException`. Nếu dùng checked exception, caller phải xử lý hoặc khai báo tiếp; đây là lựa chọn phù hợp khi lỗi lưu trữ là một phần có thể dự kiến của hợp đồng. Với một API chọn unchecked exception, vẫn cần giữ các loại lỗi và ngữ nghĩa rõ ràng thay vì biến mọi lỗi thành `RuntimeException` chung chung.

## 4. Chuyển exception của SDK trong ConcreteImplementor

ConcreteImplementor là ranh giới phù hợp để dịch lỗi kỹ thuật. Ví dụ sau dùng các class `CloudSdkException`, `CloudTimeoutException`, `CloudQuotaException` và `CloudAuthorizationException` giả lập để minh họa. Trong dự án thật, thay chúng bằng các kiểu exception và mã lỗi của SDK đang dùng.

```java
// Các exception sau đại diện cho kiểu lỗi riêng của SDK minh họa.
class CloudSdkException extends Exception {
    CloudSdkException(String message) {
        super(message);
    }
}

final class CloudTimeoutException extends CloudSdkException {
    CloudTimeoutException(String message) {
        super(message);
    }
}

final class CloudQuotaException extends CloudSdkException {
    CloudQuotaException(String message) {
        super(message);
    }
}

final class CloudAuthorizationException extends CloudSdkException {
    CloudAuthorizationException(String message) {
        super(message);
    }
}

interface CloudArchiveClient {
    void put(String key, byte[] content) throws CloudSdkException;
}

final class CloudReportStore implements ReportStore {
    private final CloudArchiveClient client;

    CloudReportStore(CloudArchiveClient client) {
        this.client = java.util.Objects.requireNonNull(client, "client");
    }

    @Override
    public void save(String reportId, byte[] content)
            throws ReportStoreException {
        try {
            client.put(reportId, content);
        } catch (CloudTimeoutException e) {
            // Ví dụ này dùng reportId ổn định làm khóa PUT idempotent.
            throw new StoreTemporarilyUnavailableException(
                    "Report storage is temporarily unavailable", true, e);
        } catch (CloudQuotaException e) {
            throw new StoreQuotaExceededException(
                    "Report storage quota has been exceeded", e);
        } catch (CloudAuthorizationException e) {
            throw new StoreAccessDeniedException(
                    "The application cannot write to report storage", e);
        } catch (CloudSdkException e) {
            throw new StoreOperationException(
                    "The report could not be stored", e);
        }
    }
}
```

Các catch cụ thể phải đứng trước catch của lớp cha `CloudSdkException`. Nếu bắt lớp cha trước, các nhánh cụ thể sẽ không thể được biên dịch hoặc không bao giờ được thực thi. Exception mới giữ cause gốc để phục vụ chẩn đoán, trong khi message công khai mô tả tình huống ở cấp lưu báo cáo.

Một `LocalReportStore` cũng phải ánh xạ lỗi của hệ thống tệp theo cùng hợp đồng. Ví dụ, lỗi quyền truy cập có thể chuyển thành `StoreAccessDeniedException`; lỗi I/O chưa phân loại có thể chuyển thành `StoreOperationException`. Chỉ ánh xạ sang `StoreTemporarilyUnavailableException` khi có bằng chứng lỗi thực sự tạm thời. Không phải mọi `IOException` đều có thể retry.

## 5. Abstraction xử lý lỗi theo ý nghĩa của chức năng

Sau khi mọi ConcreteImplementor tuân thủ hợp đồng lỗi chung, Abstraction có thể xử lý lỗi mà không biết backend cụ thể. Có thể để lỗi truyền tới caller nếu caller là nơi phù hợp nhất để quyết định. Hoặc Abstraction có thể chuyển chúng thành lỗi của use case nếu muốn cung cấp một API cấp cao hơn.

Ví dụ, `ReportPublisher` công bố lỗi theo ý nghĩa của thao tác phát hành:

```java
enum PublishFailure {
    TEMPORARILY_UNAVAILABLE,
    STORAGE_LIMIT_REACHED,
    PERMISSION_DENIED,
    UNKNOWN
}

final class ReportPublishException extends Exception {
    private final PublishFailure failure;
    private final boolean retryable;

    ReportPublishException(
            PublishFailure failure,
            boolean retryable,
            String message,
            Throwable cause) {
        super(message, cause);
        this.failure = failure;
        this.retryable = retryable;
    }

    public PublishFailure failure() {
        return failure;
    }

    public boolean isRetryable() {
        return retryable;
    }
}

final class ReportPublisher {
    private final ReportStore store;

    ReportPublisher(ReportStore store) {
        this.store = java.util.Objects.requireNonNull(store, "store");
    }

    public void publish(String reportId, byte[] content)
            throws ReportPublishException {
        try {
            store.save(reportId, content);
        } catch (StoreTemporarilyUnavailableException e) {
            throw new ReportPublishException(
                    PublishFailure.TEMPORARILY_UNAVAILABLE,
                    e.isRetryable(),
                    "The report service is temporarily unavailable", e);
        } catch (StoreQuotaExceededException e) {
            throw new ReportPublishException(
                    PublishFailure.STORAGE_LIMIT_REACHED,
                    false, "The report cannot be published because storage is full", e);
        } catch (StoreAccessDeniedException e) {
            throw new ReportPublishException(
                    PublishFailure.PERMISSION_DENIED,
                    false, "The application is not allowed to publish this report", e);
        } catch (ReportStoreException e) {
            throw new ReportPublishException(
                    PublishFailure.UNKNOWN,
                    false, "The report could not be published", e);
        }
    }
}
```

Ở đây có hai ranh giới rõ ràng:

1. `CloudReportStore` chuyển lỗi SDK thành lỗi thuộc hợp đồng `ReportStore`.
2. `ReportPublisher` chuyển lỗi lưu trữ thành lỗi của use case phát hành báo cáo.

Không phải hệ thống nào cũng cần hai tầng chuyển đổi. Nếu `ReportStoreException` đã là hợp đồng lỗi phù hợp với caller, có thể để Abstraction truyền tiếp các exception đó. Chỉ thêm một lớp exception khác khi nó tạo ra ngữ nghĩa hữu ích cho API cấp cao.

## 6. Giữ cause và thông tin chẩn đoán

Khi chuyển exception, thường nên giữ ngoại lệ gốc làm `cause`:

```java
throw new StoreTemporarilyUnavailableException(
        "Report storage is temporarily unavailable", true, sdkException);
```

Điều này cho phép log hoặc công cụ quan sát lần theo nguyên nhân kỹ thuật khi cần. Tuy nhiên, cần phân biệt hai việc:

- **Hợp đồng cho caller:** loại lỗi, message ổn định, khả năng retry và dữ liệu nghiệp vụ cần thiết.
- **Thông tin chẩn đoán nội bộ:** exception SDK, mã phản hồi, endpoint, request ID, stack trace và metadata kỹ thuật.

Không đưa credential, access token, nội dung báo cáo nhạy cảm hoặc dữ liệu cá nhân vào message hay log. Nếu giữ cause chứa dữ liệu nhạy cảm, phải bảo đảm quyền truy cập log và chính sách lưu trữ phù hợp. Một số hệ thống chọn ghi exception gốc trong log nội bộ rồi không công khai cause cho caller; đó là quyết định kiến trúc có chủ đích.

Không nên thay exception gốc bằng một message chung mà không giữ bất kỳ thông tin chẩn đoán nào. Khi backend lỗi trong production, việc mất cause làm tăng đáng kể thời gian tìm nguyên nhân. Ngược lại, không nên yêu cầu Abstraction kiểm tra `getCause()` rồi ép kiểu về exception của vendor; làm vậy sẽ tái tạo phụ thuộc mà ta vừa loại bỏ.

## 7. Không gom mọi lỗi vào một exception chung hoặc nuốt lỗi

Các cách xử lý sau thường làm hợp đồng kém hữu ích:

```java
// Không nên: mất ngữ nghĩa và thông tin lỗi gốc.
try {
    client.put(key, content);
} catch (Exception e) {
    throw new RuntimeException("Failed");
}

// Không nên: caller tưởng thao tác thành công dù lưu thất bại.
try {
    client.put(key, content);
} catch (CloudSdkException e) {
    // bỏ qua
}
```

Không bắt `Exception` hoặc `Throwable` một cách tùy tiện. Không chuyển lỗi lập trình như `NullPointerException`, `IllegalArgumentException` do bug nội bộ thành lỗi backend chung nếu đó không phải tình huống thuộc hợp đồng. Chỉ bắt các exception mà implementation có thể hiểu và ánh xạ có căn cứ.

Nếu cần bắt một lớp exception rộng ở ranh giới để bảo vệ API, hãy giữ nguyên cause, phân biệt lỗi đã biết với lỗi chưa phân loại và không che giấu lỗi hệ thống nghiêm trọng. Đừng trả về giá trị mặc định như `true`, `false` hoặc chuỗi rỗng khi thao tác lưu thực tế đã thất bại.

## 8. Retry phải dựa trên ngữ nghĩa, không chỉ dựa trên loại exception

Một exception được đánh dấu retryable không có nghĩa caller luôn được phép gọi lại ngay. Trước khi retry, cần xem xét:

- Lỗi có thực sự tạm thời không?
- Backend có thể đã hoàn tất thao tác dù phản hồi bị mất không?
- Thao tác có idempotent không, hoặc có idempotency key để tránh tạo bản ghi trùng không?
- Có giới hạn số lần thử, thời gian chờ, exponential backoff và jitter không?
- Tổng thời gian retry có nằm trong deadline của request không?

Ví dụ, timeout khi lưu báo cáo có thể xảy ra sau khi backend đã ghi thành công nhưng trước khi client nhận phản hồi. Retry với một ID ổn định và thao tác upsert idempotent có thể an toàn; retry với thao tác tạo mới không có khóa idempotency có thể tạo bản sao trùng lặp.

Không retry `StoreQuotaExceededException` hoặc `StoreAccessDeniedException` liên tục. Những lỗi này cần thay đổi điều kiện đầu vào, hạn mức hoặc quyền truy cập. Cũng không nên đánh dấu mọi lỗi tổng quát là retryable chỉ để một lớp retry có thể tự quyết định.

## 9. Quản lý tài nguyên khi chuyển đổi ngoại lệ

Chuyển exception không được làm mất trách nhiệm giải phóng tài nguyên. Nếu ConcreteImplementor mở stream, response hoặc connection, hãy dùng `try-with-resources` hoặc cơ chế tương đương để đóng tài nguyên ngay cả khi thao tác phát sinh lỗi.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

interface CloudArchiveReader {
    InputStream open(String key) throws CloudSdkException;
}

final class CloudReportReader {
    private final CloudArchiveReader client;

    CloudReportReader(CloudArchiveReader client) {
        this.client = java.util.Objects.requireNonNull(client, "client");
    }

    void copyTo(String reportId, OutputStream destination)
            throws ReportStoreException {
      try (InputStream source = client.open(reportId)) {
        source.transferTo(destination);
      } catch (CloudTimeoutException e) {
        throw new StoreTemporarilyUnavailableException(
                "Report storage timed out while reading", false, e);
      } catch (CloudSdkException e) {
        throw new StoreOperationException(
                "The report could not be read", e);
      } catch (IOException e) {
        throw new StoreOperationException(
                "The report could not be copied to the destination", e);
      }
    }
}
```

Ví dụ này giả định `client.open()` và stream nguồn thuộc về ConcreteImplementor; implementation đóng stream nguồn. `destination` do caller truyền vào nên implementation không đóng nó. Trong API thực tế, cần ghi rõ ai sở hữu từng tài nguyên và exception nào có thể xuất hiện ở từng bước. Nếu `close()` cũng thất bại khi đang xử lý một lỗi khác, Java giữ lỗi đóng như suppressed exception; giữ cause giúp công cụ chẩn đoán truy cập được thông tin đó.

Timeout khi đọc ở ví dụ này được đánh dấu không retryable vì chưa có bảo đảm rằng thao tác đọc có thể được lặp an toàn trong mọi backend. Việc ghi ở ví dụ trước được đánh dấu retryable vì giả định `reportId` là khóa ổn định và thao tác `put` có tính idempotent. Trong hệ thống thực tế, hãy dựa vào hợp đồng của dịch vụ và trạng thái kết quả; không suy ra tính an toàn retry chỉ từ tên `TimeoutException`.

## 10. Kiểm thử việc ánh xạ exception

Nên kiểm thử ở hai cấp:

1. **Contract test của Implementor:** xác nhận mỗi backend chuyển lỗi kỹ thuật sang đúng loại exception trung lập.
2. **Unit test của Abstraction:** xác nhận Abstraction phản ứng đúng với các loại lỗi của hợp đồng, không cần biết SDK hoặc driver.

Ví dụ kiểm thử `CloudReportStore` bằng client giả:

```java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

final class FailingCloudClient implements CloudArchiveClient {
    private final CloudSdkException failure;

    FailingCloudClient(CloudSdkException failure) {
        this.failure = failure;
    }

    @Override
    public void put(String key, byte[] content) throws CloudSdkException {
        throw failure;
    }
}

class CloudReportStoreTest {
    @Test
    void translatesTimeoutAndPreservesCause() {
        CloudTimeoutException technicalError =
                new CloudTimeoutException("simulated timeout");
        ReportStore store = new CloudReportStore(
                new FailingCloudClient(technicalError));

        try {
            store.save("report-42", new byte[] {1, 2, 3});
        } catch (ReportStoreException error) {
            assertInstanceOf(
                    StoreTemporarilyUnavailableException.class, error);
            assertTrue(error.isRetryable());
            assertSame(technicalError, error.getCause());
            return;
        }

        throw new AssertionError("Expected a translated store exception");
    }
}
```

Test xác nhận ba điều: timeout được chuyển thành lỗi tạm thời ở cấp hợp đồng; cờ retryable có giá trị đúng; và cause vẫn là exception kỹ thuật gốc. Có thể bổ sung test tương tự cho quota, authorization và lỗi SDK không phân loại.

Trong unit test của Abstraction, dùng một fake `ReportStore` ném `StoreQuotaExceededException` hoặc `StoreAccessDeniedException`, rồi xác nhận caller nhận được kết quả hoặc lỗi phù hợp. Test đó không cần tạo `CloudArchiveClient` và không cần import bất kỳ kiểu SDK nào. Đây là bằng chứng rằng abstraction được cô lập khỏi backend.

## 11. Những lỗi thường gặp khi ánh xạ exception

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Để exception vendor đi qua interface Implementor | Abstraction phụ thuộc SDK/driver | Ánh xạ ở ConcreteImplementor |
| Ánh xạ mọi lỗi thành `StoreOperationException` | Caller không phân biệt được timeout, quota và quyền | Giữ các loại lỗi có ý nghĩa với caller |
| Đánh dấu mọi lỗi là retryable | Có thể lặp thao tác vô ích hoặc tạo dữ liệu trùng | Chỉ đánh dấu lỗi tạm thời có căn cứ |
| Bỏ cause khi tạo exception mới | Mất stack trace và chi tiết chẩn đoán | Giữ cause hoặc ghi log nội bộ an toàn |
| Bắt `Exception` rồi tiếp tục như thành công | Che giấu lỗi và tạo trạng thái không nhất quán | Ném lỗi trung lập hoặc xử lý rõ ràng |
| Abstraction kiểm tra kiểu của `getCause()` | Phụ thuộc vendor quay lại qua cửa sau | Dùng loại exception trung lập và metadata hợp đồng |
| Đóng tài nguyên ở caller dù backend mở | Vòng đời không rõ, dễ rò rỉ | Quy định ownership và đóng trong implementation |
| Retry timeout mà không xét idempotency | Có thể lưu trùng khi lần đầu đã thành công | Dùng ID ổn định hoặc idempotency key và chính sách retry |

## 12. Quy trình thiết kế và review

1. **Liệt kê lỗi kỹ thuật có thể xảy ra.** Xem API backend, driver, I/O và vòng đời tài nguyên để biết các điểm thất bại.
2. **Nhóm theo ý nghĩa của hợp đồng.** Chọn những tình huống mà Abstraction hoặc caller thực sự cần phân biệt.
3. **Định nghĩa exception trung lập.** Đặt tên theo ngữ nghĩa như tạm thời không khả dụng, hết hạn mức hoặc bị từ chối quyền.
4. **Ánh xạ tại ConcreteImplementor.** Bắt các exception kỹ thuật đã biết và chuyển thành lỗi hợp đồng; giữ cause khi phù hợp.
5. **Quyết định chính sách ở tầng đúng.** Implementor phân loại lỗi backend; Abstraction hoặc caller quyết định phản hồi nghiệp vụ, retry hay báo lỗi.
6. **Quy định tài nguyên.** Xác định ai mở, ai đóng và cách xử lý lỗi khi đọc, ghi hoặc đóng tài nguyên.
7. **Kiểm thử cả ánh xạ và phản ứng.** Contract test kiểm tra ConcreteImplementor; unit test kiểm tra Abstraction với fake.
8. **Rà soát tính độc lập.** Đảm bảo không có kiểu exception vendor trong chữ ký công khai hoặc logic của Abstraction.

## 13. Checklist rà soát

- [ ] Interface Implementor không khai báo exception riêng của SDK, driver hoặc hệ điều hành.
- [ ] Các exception công khai mô tả tình huống có ý nghĩa với abstraction hoặc caller.
- [ ] ConcreteImplementor ánh xạ lỗi kỹ thuật tại ranh giới triển khai.
- [ ] Exception mới giữ cause hoặc có quy tắc ghi nhận chẩn đoán nội bộ rõ ràng.
- [ ] Cờ retryable chỉ phản ánh lỗi tạm thời có căn cứ và thao tác có thể thử lại an toàn.
- [ ] Lỗi quota, quyền và cấu hình không bị retry vô hạn.
- [ ] Không nuốt lỗi hoặc chuyển lỗi lập trình thành lỗi backend một cách tùy tiện.
- [ ] Quyền sở hữu và vòng đời tài nguyên được giữ đúng khi có exception.
- [ ] Contract test xác minh ánh xạ; unit test xác minh Abstraction không phụ thuộc kiểu vendor.

Chuyển đổi ngoại lệ ở ranh giới ConcreteImplementor giúp Bridge giữ được hợp đồng ổn định ngay cả khi backend thay đổi thư viện hoặc nền tảng. Abstraction nhận được lỗi có ý nghĩa để quyết định hành vi, còn thông tin kỹ thuật cần cho chẩn đoán vẫn được giữ theo quy tắc an toàn. Khi phân loại lỗi, retry và vòng đời tài nguyên được thiết kế rõ, khả năng thay thế implementation không làm giảm độ tin cậy khi chạy thực tế.
