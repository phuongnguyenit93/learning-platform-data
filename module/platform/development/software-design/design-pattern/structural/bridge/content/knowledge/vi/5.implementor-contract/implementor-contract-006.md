# Chuẩn hóa ngữ nghĩa lỗi giữa những implementation khác nhau

Trong Bridge, abstraction gọi implementation thông qua một interface chung. Interface đó chỉ thực sự giúp thay thế implementation an toàn khi các lớp cụ thể tuân thủ cùng một **hợp đồng hành vi**, bao gồm cả cách báo lỗi. Nếu một implementation trả về null khi không tìm thấy dữ liệu, implementation khác ném ngoại lệ riêng của nhà cung cấp, còn implementation thứ ba âm thầm bỏ qua lỗi mạng, abstraction sẽ phải biết từng trường hợp cụ thể. Khi đó hai chiều biến thể vẫn phụ thuộc vào nhau dù đã có interface.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, hợp đồng implementor cần mô tả rõ thao tác thành công, các điều kiện thất bại có thể xảy ra và ý nghĩa của từng lỗi. Mỗi concrete implementor chịu trách nhiệm chuyển lỗi kỹ thuật của thư viện hoặc hạ tầng riêng về ngữ nghĩa ổn định mà abstraction có thể hiểu.

## Vì sao ngữ nghĩa lỗi là một phần của hợp đồng?

Giả sử một hệ thống lưu trữ tài liệu có abstraction **KhoTaiLieu** và implementor **ObjectStore**. Hệ thống có thể dùng lưu trữ trên đĩa cục bộ, dịch vụ object storage trên cloud hoặc một kho giả cho kiểm thử.

Các implementation có thể gặp lỗi kỹ thuật khác nhau:

- Đĩa cục bộ hết dung lượng hoặc không có quyền ghi.
- Dịch vụ cloud hết thời gian chờ, giới hạn tốc độ hoặc từ chối xác thực.
- Kho giả phát hiện khóa trùng hoặc dữ liệu không hợp lệ.

Nếu mỗi implementation tự chọn kiểu lỗi và cách báo lỗi, abstraction không thể xử lý nhất quán. Hợp đồng nên quy định các nhóm lỗi ở mức nghiệp vụ/kỹ thuật mà mọi implementation đều có thể ánh xạ vào.

Ví dụ, client có thể cần phân biệt:

| Nhóm lỗi | Ý nghĩa đối với caller | Hướng xử lý thường gặp |
|---|---|---|
| **NOT_FOUND** | Tài liệu hoặc khóa được yêu cầu không tồn tại. | Báo không tìm thấy hoặc thực hiện luồng tạo mới. |
| **ACCESS_DENIED** | Caller không có quyền thực hiện thao tác. | Báo lỗi quyền; không tự động thử lại bằng cùng thông tin xác thực. |
| **UNAVAILABLE** | Kho tạm thời không thể phục vụ. | Có thể thử lại có giới hạn nếu thao tác an toàn để thử lại. |
| **TIMEOUT** | Không nhận được phản hồi trong thời hạn cho phép. | Xác định trạng thái thao tác trước khi thử lại, đặc biệt khi ghi dữ liệu. |
| **CONFLICT** | Trạng thái hiện tại xung đột với điều kiện của thao tác. | Đọc lại trạng thái hoặc yêu cầu caller giải quyết xung đột. |
| **INVALID_REQUEST** | Đầu vào vi phạm hợp đồng. | Sửa dữ liệu hoặc tham số; thử lại nguyên trạng không có ích. |

Tên và số lượng nhóm lỗi phụ thuộc miền bài toán. Điều quan trọng là mỗi mã lỗi có một ý nghĩa rõ ràng, ổn định và không phụ thuộc vào tên exception của SDK.

## Định nghĩa hợp đồng trước khi viết implementation

Hãy mô tả cả hành vi thành công lẫn hành vi thất bại. Với ví dụ kho tài liệu, hợp đồng có thể quy định:

1. **put(key, content)** lưu nội dung theo khóa. Nếu khóa đã tồn tại, thao tác thay thế nội dung cũ một cách nguyên tử.
2. **get(key)** trả về toàn bộ nội dung; nếu khóa không tồn tại, ném lỗi có mã **NOT_FOUND**.
3. **delete(key)** xóa tài liệu; nếu khóa không tồn tại, thao tác được xem là thành công (xóa theo kiểu idempotent).
4. Khóa rỗng hoặc nội dung null bị từ chối bằng **INVALID_REQUEST**.
5. Lỗi xác thực/quyền truy cập được chuẩn hóa thành **ACCESS_DENIED**.
6. Lỗi tạm thời của hạ tầng được chuẩn hóa thành **UNAVAILABLE** hoặc **TIMEOUT**, tùy nguyên nhân mà implementation có thể xác định.
7. Mọi lỗi chuẩn hóa giữ lại nguyên nhân gốc khi có, để log và chẩn đoán mà không buộc caller phụ thuộc vào thư viện cụ thể.

Những quy định như ghi đè hay không ghi đè, xóa khóa không tồn tại có phải lỗi hay không, và nội dung trả về có thể là null hay không cần được quyết định rõ. Nếu bỏ ngỏ các điểm này, hai implementation có thể cùng biên dịch nhưng vẫn có hành vi khác nhau.

## Thiết kế kiểu lỗi ổn định trong Java

Một cách đơn giản là dùng mã lỗi thuộc miền của ứng dụng và một exception chung có cấu trúc. Caller có thể xử lý theo mã lỗi mà không cần import exception từ nhà cung cấp:

~~~java
enum StoreErrorCode {
    NOT_FOUND,
    ACCESS_DENIED,
    UNAVAILABLE,
    TIMEOUT,
    CONFLICT,
    INVALID_REQUEST
}

final class StoreException extends Exception {
    private final StoreErrorCode code;

    StoreException(StoreErrorCode code, String message) {
        super(message);
        this.code = code;
    }

    StoreException(
            StoreErrorCode code,
            String message,
            Throwable cause) {
        super(message, cause);
        this.code = code;
    }

    public StoreErrorCode code() {
        return code;
    }

    public boolean isTransientFailure() {
        return code == StoreErrorCode.UNAVAILABLE
                || code == StoreErrorCode.TIMEOUT;
    }
}

interface ObjectStore {
    void put(String key, byte[] content) throws StoreException;
    byte[] get(String key) throws StoreException;
    void delete(String key) throws StoreException;
}
~~~

**StoreException** giữ mã lỗi ổn định và nguyên nhân gốc (**cause**). Phương thức **isTransientFailure()** cung cấp một gợi ý kỹ thuật về tính tạm thời; nó không tự quyết định caller phải thử lại. Quyết định thử lại còn phụ thuộc vào thao tác có an toàn/idempotent hay không, chính sách backoff, số lần thử và trạng thái kết quả có thể chưa rõ sau timeout.

Hợp đồng **ObjectStore** cũng cần tài liệu hóa ý nghĩa từng phương thức. Ví dụ, **put** thay thế nội dung đã tồn tại; **get** ném **StoreException** với mã **NOT_FOUND**; **delete** không báo lỗi chỉ vì khóa đã vắng mặt. Những quy tắc này là một phần của hợp đồng dù chữ ký Java không thể diễn đạt hết.

## Chuẩn hóa lỗi trong concrete implementor

Concrete implementor biết thư viện hoặc nền tảng mà nó sử dụng, vì vậy nó là nơi phù hợp để chuyển lỗi cụ thể sang **StoreException**. Ví dụ dưới đây dùng các exception giả lập để minh họa cách ánh xạ:

~~~java
class LocalDiskException extends Exception {
    LocalDiskException(String message) {
        super(message);
    }
}

final class FileMissingException extends LocalDiskException {
    FileMissingException(String message) {
        super(message);
    }
}

final class LocalDiskStore implements ObjectStore {
    @Override
    public void put(String key, byte[] content) throws StoreException {
        validate(key, content);
        try {
            writeFile(key, content);
        } catch (LocalDiskException ex) {
            throw new StoreException(
                    StoreErrorCode.UNAVAILABLE,
                    "Không thể ghi tài liệu vào kho lưu trữ.",
                    ex);
        }
    }

    @Override
    public byte[] get(String key) throws StoreException {
        validateKey(key);
        try {
            return readFile(key);
        } catch (FileMissingException ex) {
            throw new StoreException(
                    StoreErrorCode.NOT_FOUND,
                    "Không tìm thấy tài liệu.",
                    ex);
        } catch (LocalDiskException ex) {
            throw new StoreException(
                    StoreErrorCode.UNAVAILABLE,
                    "Không thể đọc tài liệu từ kho lưu trữ.",
                    ex);
        }
    }

    @Override
    public void delete(String key) throws StoreException {
        validateKey(key);
        try {
            deleteFileIfPresent(key);
        } catch (LocalDiskException ex) {
            throw new StoreException(
                    StoreErrorCode.UNAVAILABLE,
                    "Không thể xóa tài liệu khỏi kho lưu trữ.",
                    ex);
        }
    }

    private void validate(String key, byte[] content)
            throws StoreException {
        validateKey(key);
        if (content == null) {
            throw new StoreException(
                    StoreErrorCode.INVALID_REQUEST,
                    "Nội dung tài liệu không được null.");
        }
    }

    private void validateKey(String key) throws StoreException {
        if (key == null || key.isBlank()) {
            throw new StoreException(
                    StoreErrorCode.INVALID_REQUEST,
                    "Khóa tài liệu không được để trống.");
        }
    }

    private void writeFile(String key, byte[] content)
            throws LocalDiskException {
        // Gọi API ghi file của nền tảng.
    }

    private byte[] readFile(String key) throws LocalDiskException {
        // Gọi API đọc file của nền tảng.
        return new byte[0];
    }

    private void deleteFileIfPresent(String key)
            throws LocalDiskException {
        // Không làm gì nếu file đã vắng mặt.
    }
}
~~~

Các kiểu **FileMissingException** và **LocalDiskException** trong ví dụ đại diện cho lỗi từ API lưu trữ thực tế; khi triển khai, thay chúng bằng exception đúng của nền tảng. Phần quan trọng là caller bên ngoài **LocalDiskStore** chỉ nhận **StoreException**, không cần biết tên lỗi của hệ điều hành.

Implementation cloud cũng ánh xạ exception từ SDK cloud sang cùng các mã **StoreErrorCode**. Ví dụ, lỗi xác thực của SDK thành **ACCESS_DENIED**, lỗi giới hạn tốc độ thành **UNAVAILABLE** hoặc một mã **RATE_LIMITED** riêng nếu miền cần phân biệt, và lỗi timeout thành **TIMEOUT**. Không nên ánh xạ tất cả lỗi cloud thành **UNAVAILABLE**, vì caller sẽ không thể phân biệt lỗi quyền, dữ liệu và hạ tầng.

## Abstraction xử lý hợp đồng thay vì xử lý từng nhà cung cấp

Abstraction có thể áp dụng chính sách nghiệp vụ dựa trên mã lỗi ổn định. Nó không cần biết kho đang dùng đĩa cục bộ hay cloud:

~~~java
import java.util.Objects;

abstract class KhoTaiLieu {
    private final ObjectStore store;

    protected KhoTaiLieu(ObjectStore store) {
        this.store = Objects.requireNonNull(store);
    }

    public final byte[] taiTaiLieu(String key) throws StoreException {
        return store.get(key);
    }
}

final class KhoTaiLieuHopDong extends KhoTaiLieu {
    KhoTaiLieuHopDong(ObjectStore store) {
        super(store);
    }
}
~~~

Đoạn mã cho thấy abstraction sử dụng hợp đồng lỗi chung. Trong ứng dụng thực tế, abstraction có thể bổ sung ngữ cảnh nghiệp vụ, chuyển đổi một số lỗi thành kết quả nghiệp vụ hoặc phối hợp fallback theo chính sách đã định nghĩa. Nếu không cần xử lý, hãy để exception lan truyền thay vì bắt rồi ném lại cùng một exception không có giá trị bổ sung.

Một caller ở tầng trên có thể quyết định cách phản hồi:

~~~java
try {
    byte[] content = khoTaiLieu.taiTaiLieu("hop-dong-2026");
    // Tiếp tục xử lý nội dung.
} catch (StoreException ex) {
    switch (ex.code()) {
        case NOT_FOUND -> System.out.println("Không tìm thấy tài liệu.");
        case ACCESS_DENIED -> System.out.println("Bạn không có quyền truy cập.");
        case UNAVAILABLE, TIMEOUT ->
                System.out.println("Kho lưu trữ tạm thời không sẵn sàng.");
        case CONFLICT ->
                System.out.println("Dữ liệu đã thay đổi; hãy tải lại.");
        case INVALID_REQUEST ->
                System.out.println("Thông tin yêu cầu không hợp lệ.");
    }
}
~~~

Trong ứng dụng thật, nên tách phần ánh xạ lỗi sang HTTP status, thông báo UI hoặc mã phản hồi API ở tầng phù hợp.

## Phân biệt lỗi có thể thử lại và lỗi cần caller sửa

Không phải mọi lỗi đều nên thử lại. Một chính sách phổ biến là:

| Nhóm lỗi | Có nên tự động thử lại? | Lưu ý |
|---|---|---|
| **UNAVAILABLE** | Có thể, với giới hạn và backoff. | Hạ tầng có thể phục hồi; tránh tạo vòng lặp thử vô hạn. |
| **TIMEOUT** | Chỉ khi xác định được tính an toàn của thao tác. | Timeout không chứng minh server chưa thực hiện thao tác. |
| **NOT_FOUND** | Thường không. | Chỉ thử lại khi có lý do cho rằng tài nguyên sẽ xuất hiện. |
| **ACCESS_DENIED** | Không với cùng quyền truy cập. | Cần sửa thông tin xác thực hoặc quyền. |
| **CONFLICT** | Không lặp nguyên trạng. | Cần đọc lại hoặc giải quyết xung đột. |
| **INVALID_REQUEST** | Không. | Caller phải sửa đầu vào. |

Đối với thao tác ghi, timeout có thể xảy ra sau khi server đã lưu dữ liệu nhưng trước khi phản hồi đến client. Nếu thử lại mà thao tác không idempotent, có thể tạo bản ghi trùng hoặc gây tác dụng phụ lặp. Hợp đồng cần nói rõ thao tác có idempotent hay không, có hỗ trợ idempotency key hay không, và caller có thể kiểm tra trạng thái sau timeout bằng cách nào.

Không nên để implementor tự thực hiện retry một cách âm thầm nếu chính sách retry thuộc về nghiệp vụ của abstraction hoặc caller. Concrete implementor có thể xử lý retry kỹ thuật rất ngắn đối với lỗi kết nối an toàn, nhưng phải tôn trọng deadline, giới hạn thử và ngữ nghĩa idempotency đã thống nhất.

## Những cách báo lỗi làm hỏng khả năng thay thế

Một số cách triển khai khiến abstraction phụ thuộc trở lại vào concrete class:

| Cách làm không tốt | Hệ quả | Cách thiết kế tốt hơn |
|---|---|---|
| Ném trực tiếp **CloudSdkTimeoutException** từ implementor cloud | Abstraction phải import SDK cloud. | Chuyển thành **StoreException(TIMEOUT, ..., cause)**. |
| Trả null khi không tìm thấy, nhưng implementor khác ném exception | Caller phải kiểm tra hai kiểu hành vi. | Quy định **NOT_FOUND** thống nhất trong hợp đồng. |
| Bắt mọi exception rồi trả false | Mất nguyên nhân và phân biệt thất bại với kết quả hợp lệ. | Ném lỗi miền có mã phù hợp, giữ **cause**. |
| Dùng cùng mã **UNAVAILABLE** cho lỗi quyền và lỗi mạng | Caller có thể retry lỗi không thể phục hồi bằng retry. | Ánh xạ đúng nhóm lỗi và giữ thông tin chẩn đoán. |
| Đưa tên nhà cung cấp vào mã lỗi công khai | API miền rò rỉ chi tiết hạ tầng. | Dùng mã theo ngữ nghĩa mà caller cần xử lý. |
| Nuốt exception hoặc chỉ log rồi tiếp tục như thành công | Abstraction không thể biết thao tác thất bại. | Báo lỗi theo hợp đồng hoặc trả kết quả thất bại có cấu trúc. |

Giữ nguyên **cause** là hữu ích cho log và chẩn đoán. Tuy nhiên, không nên hiển thị trực tiếp thông điệp từ SDK hoặc hệ điều hành cho người dùng cuối; thông điệp có thể chứa đường dẫn nội bộ, thông tin cấu hình hoặc dữ liệu nhạy cảm.

## Kiểm thử contract cho mọi implementation

Một bộ kiểm thử contract xác minh rằng mỗi concrete implementor đều tuân thủ cùng hành vi. Thay vì chỉ kiểm tra từng lớp theo các giả định riêng, hãy chạy cùng một bộ kiểm thử trên mọi implementation.

Ví dụ, định nghĩa một factory cho từng implementor và dùng chung các kiểm tra:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;

abstract class ObjectStoreContractTest {
    protected abstract ObjectStore createStore();

    @Test
    void getKhoaKhongTonTaiPhaiBaoNotFound() {
        ObjectStore store = createStore();

        StoreException ex = assertThrows(
                StoreException.class,
                () -> store.get("missing-document"));

        assertEquals(StoreErrorCode.NOT_FOUND, ex.code());
    }

    @Test
    void putSauDoGetTraVeDungNoiDung() throws StoreException {
        ObjectStore store = createStore();
        byte[] expected = "noi dung".getBytes(StandardCharsets.UTF_8);

        store.put("document-1", expected);

        assertArrayEquals(expected, store.get("document-1"));
    }

    @Test
    void deleteKhoaKhongTonTaiVanThanhCong() throws StoreException {
        ObjectStore store = createStore();

        assertDoesNotThrow(() -> store.delete("missing-document"));
    }
}
~~~

Mỗi implementation cụ thể cung cấp một lớp con của bộ contract test, ví dụ **LocalDiskStoreContractTest** và **CloudObjectStoreContractTest**, chỉ cần cài đặt **createStore()** cùng phần chuẩn bị tài nguyên. Với kho cloud thật, có thể dùng tài khoản thử nghiệm hoặc môi trường giả lập; không nên để kiểm thử contract vô tình thao tác lên dữ liệu production.

Ngoài các kiểm tra thành công và **NOT_FOUND**, bộ contract nên bao phủ:

- Đầu vào không hợp lệ luôn được báo bằng **INVALID_REQUEST**.
- Lỗi quyền được ánh xạ thành **ACCESS_DENIED**.
- Lỗi tạm thời giữ đúng mã và nguyên nhân gốc.
- Quy tắc ghi đè, xóa idempotent và tính nguyên tử nhất quán giữa các implementor.
- Tài nguyên kiểm thử được dọn dẹp kể cả khi assertion thất bại.

Contract test không thay thế integration test cho SDK hoặc hệ thống file. Nó xác minh rằng từ góc nhìn caller, các implementation có cùng ngữ nghĩa; integration test xác minh việc ánh xạ từ lỗi thật của hạ tầng sang hợp đồng miền.

## Checklist thiết kế hợp đồng lỗi

Trước khi thêm một concrete implementor mới, hãy kiểm tra:

1. Mỗi thao tác đã mô tả rõ kết quả thành công và điều kiện lỗi chưa?
2. Các mã lỗi có ý nghĩa ổn định, không phụ thuộc nhà cung cấp không?
3. Lỗi không tìm thấy, quyền, đầu vào, xung đột và hạ tầng có được phân biệt không?
4. Exception có giữ nguyên nguyên nhân gốc để chẩn đoán không?
5. Retryability và idempotency có được quy định đủ rõ không?
6. Implementation mới có chuyển lỗi riêng của nó về cùng hợp đồng không?
7. Cùng một bộ contract test có chạy được trên tất cả implementor không?
8. Caller có thể thay implementation mà không cần thêm nhánh theo tên lớp hoặc SDK không?

Hợp đồng lỗi tốt làm cho Bridge có thể thay thế implementation một cách đáng tin cậy. Abstraction chỉ cần hiểu ngữ nghĩa chung; mỗi concrete implementor chịu trách nhiệm dịch hành vi và lỗi của nền tảng riêng sang hợp đồng đó. Nhờ vậy, thêm hoặc đổi implementation không buộc logic nghiệp vụ phải học lại cách từng nhà cung cấp biểu diễn lỗi.
