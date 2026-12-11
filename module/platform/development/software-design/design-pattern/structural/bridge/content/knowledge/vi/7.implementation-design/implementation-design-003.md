# Bảo đảm các implementation tuân thủ cùng ngữ nghĩa hợp đồng

## Vì sao cùng interface vẫn chưa đủ?

Trong Bridge, Abstraction phụ thuộc vào Implementor thông qua một hợp đồng chung. Nhiều Concrete Implementor có thể cùng triển khai interface đó, nhưng việc chúng có cùng tên phương thức và kiểu tham số chưa bảo đảm rằng chúng có thể thay thế cho nhau.

Giả sử `BackupStorage` có hai implementation: lưu trong bộ nhớ và lưu trên đĩa. Cả hai đều có phương thức `save`, `load` và `delete`. Nhưng nếu một implementation ghi đè dữ liệu khi trùng khóa, còn implementation kia từ chối; một implementation trả `Optional.empty()` khi không tìm thấy, còn implementation kia trả `null`; hoặc một implementation trả `true` khi xóa thành công trong khi implementation kia trả `true` cả khi khóa không tồn tại, thì Abstraction phải biết đang dùng lớp nào để xử lý đúng.

Khi đó, Bridge chỉ tách được phụ thuộc ở mức kiểu. Sự phụ thuộc về hành vi vẫn còn tồn tại.

**Ngữ nghĩa hợp đồng** mô tả điều mà client có quyền kỳ vọng từ mọi implementation: ý nghĩa của kết quả, điều kiện đầu vào, trạng thái sau thao tác thành công, cách báo lỗi, giới hạn dữ liệu và các bảo đảm về thời gian hoặc đồng thời. Các Concrete Implementor có thể thực hiện khác nhau, nhưng phải giữ cùng những cam kết mà interface công bố.

## Xác định hợp đồng trước khi viết implementation

Trước khi tạo `MemoryBackupStorage` hoặc `DirectoryBackupStorage`, hãy viết rõ hành vi chung mà `BackupService` cần. Ví dụ:

| Thao tác | Ngữ nghĩa bắt buộc |
|---|---|
| `save(key, data)` | Lưu toàn bộ nội dung dưới khóa; nếu khóa đã tồn tại thì thay thế nội dung cũ. Khi phương thức trả về thành công, lần đọc tiếp theo qua cùng instance phải nhận nội dung mới. |
| `load(key)` | Trả `Optional.of(data)` nếu khóa tồn tại; trả `Optional.empty()` nếu không tồn tại. Không trả `null`. |
| `delete(key)` | Trả `true` nếu một mục đã tồn tại và bị xóa; trả `false` nếu khóa không tồn tại. Gọi lặp lại sau khi xóa vẫn phải trả `false`. |
| Khóa không hợp lệ | Ném `IllegalArgumentException` theo cùng quy tắc kiểm tra ở mọi implementation. |
| Dữ liệu `null` | Từ chối bằng `NullPointerException`; mảng rỗng vẫn là dữ liệu hợp lệ. |
| Lỗi lưu trữ | Báo bằng kiểu lỗi chung `StorageException`, giữ nguyên nguyên nhân kỹ thuật làm cause. |
| Quyền sở hữu mảng byte | Không giữ tham chiếu mutable do caller truyền vào; dữ liệu trả về cũng không được làm thay đổi bản lưu khi caller sửa mảng. |

Hợp đồng cũng cần nói rõ phạm vi bảo đảm. Ví dụ trong bài này, các thao tác được đồng bộ trên cùng một instance để hai lời gọi qua instance đó không xen lẫn. Hợp đồng không hứa đồng bộ giữa nhiều instance cùng trỏ đến một thư mục hoặc giữa nhiều tiến trình. Nếu ứng dụng cần bảo đảm rộng hơn, phải bổ sung khóa liên tiến trình hoặc cơ chế đồng bộ tại nơi lưu trữ.

Định nghĩa cụ thể như vậy giúp phân biệt một khác biệt triển khai được phép với một khác biệt làm vi phạm hợp đồng. Bộ nhớ và hệ thống tệp có thể dùng cấu trúc dữ liệu, API và cách xử lý lỗi nội bộ khác nhau; chúng vẫn phải tuân thủ các kết quả mà `BackupService` dựa vào.

## Vị trí của hợp đồng trong Bridge

```mermaid
classDiagram
    class BackupService {
        -BackupStorage storage
        +saveSnapshot(id, data)
        +restoreSnapshot(id) Optional
        +removeSnapshot(id) boolean
    }
    class BackupStorage {
        <<interface>>
        +save(key, data)
        +load(key) Optional
        +delete(key) boolean
    }
    class MemoryBackupStorage
    class DirectoryBackupStorage

    BackupService --> BackupStorage : phụ thuộc hợp đồng
    BackupStorage <|.. MemoryBackupStorage
    BackupStorage <|.. DirectoryBackupStorage
```

`BackupService` là Abstraction. Nó chỉ sử dụng các thao tác đã định nghĩa trong `BackupStorage`. `MemoryBackupStorage` và `DirectoryBackupStorage` là Concrete Implementor. Mỗi lớp có thể dùng cách lưu trữ khác nhau, nhưng kết quả nhìn từ Abstraction phải tương đương theo hợp đồng.

## Ví dụ Java: hai implementation cùng ngữ nghĩa

Ví dụ sau gom các kiểu vào một lớp ngoài để có thể lưu thành `BridgeContractSemanticsDemo.java`. Mã dùng Java 8 trở lên.

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class BridgeContractSemanticsDemo {
    // Lỗi nghiệp vụ/hạ tầng chung mà Abstraction có thể xử lý.
    static final class StorageException extends RuntimeException {
        StorageException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    // Quy tắc kiểm tra khóa dùng chung cho mọi Concrete Implementor.
    static final class StorageKeys {
        private StorageKeys() {}

        static String requireValid(String key) {
            Objects.requireNonNull(key, "key");
            if (!key.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,79}")) {
                throw new IllegalArgumentException("Key khong hop le: " + key);
            }
            return key;
        }
    }

    // Implementor: hợp đồng công khai cho Abstraction.
    interface BackupStorage {
        void save(String key, byte[] data);
        Optional<byte[]> load(String key);
        boolean delete(String key);
    }

    // Concrete Implementor thứ nhất: lưu trong bộ nhớ.
    static final class MemoryBackupStorage implements BackupStorage {
        private final Map<String, byte[]> entries = new HashMap<>();

        @Override
        public synchronized void save(String key, byte[] data) {
            StorageKeys.requireValid(key);
            Objects.requireNonNull(data, "data");
            entries.put(key, Arrays.copyOf(data, data.length));
        }

        @Override
        public synchronized Optional<byte[]> load(String key) {
            StorageKeys.requireValid(key);
            byte[] data = entries.get(key);
            return data == null
                    ? Optional.empty()
                    : Optional.of(Arrays.copyOf(data, data.length));
        }

        @Override
        public synchronized boolean delete(String key) {
            StorageKeys.requireValid(key);
            return entries.remove(key) != null;
        }
    }

    // Concrete Implementor thứ hai: lưu thành tệp trong một thư mục.
    static final class DirectoryBackupStorage implements BackupStorage {
        private final Path root;

        DirectoryBackupStorage(Path root) {
            this.root = Objects.requireNonNull(root, "root")
                    .toAbsolutePath().normalize();
            try {
                Files.createDirectories(this.root);
            } catch (IOException error) {
                throw new StorageException("Cannot initialize backup directory", error);
            }
        }

        private Path fileFor(String key) {
            return root.resolve(StorageKeys.requireValid(key) + ".bak");
        }

        @Override
        public synchronized void save(String key, byte[] data) {
            Path target = fileFor(key);
            Objects.requireNonNull(data, "data");
            Path temporary = null;

            try {
                temporary = Files.createTempFile(root, ".backup-", ".tmp");
                Files.write(temporary, Arrays.copyOf(data, data.length));
                try {
                    Files.move(temporary, target,
                            StandardCopyOption.ATOMIC_MOVE,
                            StandardCopyOption.REPLACE_EXISTING);
                } catch (AtomicMoveNotSupportedException unsupported) {
                    Files.move(temporary, target,
                            StandardCopyOption.REPLACE_EXISTING);
                }
                temporary = null;
            } catch (IOException error) {
                if (temporary != null) {
                    try {
                        Files.deleteIfExists(temporary);
                    } catch (IOException cleanupError) {
                        error.addSuppressed(cleanupError);
                    }
                }
                throw new StorageException("Cannot save backup " + key, error);
            }
        }

        @Override
        public synchronized Optional<byte[]> load(String key) {
            Path target = fileFor(key);
            try {
                byte[] data = Files.readAllBytes(target);
                return Optional.of(Arrays.copyOf(data, data.length));
            } catch (NoSuchFileException missing) {
                return Optional.empty();
            } catch (IOException error) {
                throw new StorageException("Cannot load backup " + key, error);
            }
        }

        @Override
        public synchronized boolean delete(String key) {
            Path target = fileFor(key);
            try {
                return Files.deleteIfExists(target);
            } catch (IOException error) {
                throw new StorageException("Cannot delete backup " + key, error);
            }
        }
    }

    // Abstraction: chỉ dựa vào ngữ nghĩa của BackupStorage.
    static final class BackupService {
        private final BackupStorage storage;

        BackupService(BackupStorage storage) {
            this.storage = Objects.requireNonNull(storage, "storage");
        }

        public void saveSnapshot(String id, byte[] snapshot) {
            storage.save(id, snapshot);
        }

        public Optional<byte[]> restoreSnapshot(String id) {
            return storage.load(id);
        }

        public boolean removeSnapshot(String id) {
            return storage.delete(id);
        }
    }

    public static void main(String[] args) {
        BackupService memory = new BackupService(new MemoryBackupStorage());
        BackupService directory = new BackupService(
                new DirectoryBackupStorage(Paths.get("backups")));

        byte[] snapshot = new byte[] {10, 20, 30};
        memory.saveSnapshot("daily-01", snapshot);
        directory.saveSnapshot("daily-01", snapshot);

        System.out.println(Arrays.toString(
                memory.restoreSnapshot("daily-01").orElseThrow(
                        () -> new IllegalStateException("Missing memory backup"))));
        System.out.println(Arrays.toString(
                directory.restoreSnapshot("daily-01").orElseThrow(
                        () -> new IllegalStateException("Missing directory backup"))));
    }
}
```

`MemoryBackupStorage` dùng `Map`; `DirectoryBackupStorage` dùng `Path` và các thao tác tệp. Cả hai cùng kiểm tra khóa, từ chối dữ liệu `null`, thay thế nội dung khi lưu lại cùng khóa, trả `Optional.empty()` khi không có mục, trả boolean theo cùng ý nghĩa khi xóa và sao chép mảng byte ở ranh giới API.

Phần lưu trên đĩa ghi vào tệp tạm trong cùng thư mục rồi chuyển tệp vào vị trí đích. Nó ưu tiên `ATOMIC_MOVE` khi hệ thống tệp hỗ trợ và dùng phương án thay thế khi không hỗ trợ. Đây là chi tiết nội bộ của Concrete Implementor; Abstraction không cần biết thuật toán ghi tệp đó.

## Hợp đồng gồm tiền điều kiện, hậu điều kiện và bất biến

Một cách viết hợp đồng dễ kiểm tra là chia cam kết thành ba nhóm:

| Nhóm | Câu hỏi | Ví dụ của `BackupStorage` |
|---|---|---|
| Tiền điều kiện | Caller phải cung cấp gì? | Khóa theo mẫu đã quy định; dữ liệu không `null`. |
| Hậu điều kiện | Điều gì đúng sau khi thao tác thành công? | Sau `save`, `load` trả nội dung mới; sau `delete` trả `true`, `load` trả rỗng. |
| Bất biến | Điều gì luôn phải đúng? | Không implementation nào trả `null` thay cho `Optional`; dữ liệu lưu không bị thay đổi do caller sửa mảng gốc. |

Hợp đồng tốt không chỉ ghi chữ ký phương thức. Nó còn mô tả ý nghĩa của các giá trị trả về, tác dụng phụ được phép, giới hạn dữ liệu và lỗi mà caller có thể xử lý. Các điều kiện cần được định nghĩa đủ cụ thể để viết kiểm thử tự động.

## Kiểm thử hợp đồng dùng chung cho mọi implementation

Thay vì viết các bài kiểm thử hoàn toàn khác nhau cho từng Concrete Implementor, có thể tạo một bộ kiểm thử hợp đồng chạy lại với mọi implementation. Ví dụ, một hàm kiểm thử nhận `BackupStorage` và xác minh cùng các quy tắc:

```java
static void verifyBackupStorageContract(BackupStorage storage) {
    String key = "contract-check";
    byte[] original = new byte[] {1, 2, 3};

    // Khóa mới chưa tồn tại.
    if (storage.load(key).isPresent()) {
        throw new AssertionError("New key must be absent");
    }

    // Save phải lưu một bản độc lập với mảng caller.
    storage.save(key, original);
    original[0] = 99;
    byte[] firstRead = storage.load(key).orElseThrow(
            () -> new IllegalStateException("Expected saved key"));
    if (firstRead[0] != 1) {
        throw new AssertionError("Stored data changed with caller array");
    }

    // Mảng trả về cũng không được sửa bản lưu.
    firstRead[1] = 99;
    if (storage.load(key).orElseThrow(
            () -> new IllegalStateException("Expected saved key"))[1] != 2) {
        throw new AssertionError("Returned array exposed stored data");
    }

    // Save cùng khóa phải thay thế nội dung cũ.
    storage.save(key, new byte[] {7, 8});
    if (!java.util.Arrays.equals(
            storage.load(key).orElseThrow(
                    () -> new IllegalStateException("Expected saved key")),
            new byte[] {7, 8})) {
        throw new AssertionError("Save must replace existing content");
    }

    // Delete chỉ báo true khi thực sự xóa được mục.
    if (!storage.delete(key) || storage.delete(key)) {
        throw new AssertionError("Delete result has inconsistent meaning");
    }
    if (storage.load(key).isPresent()) {
        throw new AssertionError("Deleted key must be absent");
    }
}
```

Có thể chạy cùng hàm với hai implementation:

```java
verifyBackupStorageContract(new MemoryBackupStorage());
verifyBackupStorageContract(
        new DirectoryBackupStorage(Paths.get("contract-test-data")));
```

Nếu một implementation không vượt qua cùng bộ kiểm thử, nó chưa đáp ứng hợp đồng và chưa thể thay thế an toàn trong `BackupService`. Sau khi kiểm thử hợp đồng chung đạt, mỗi Concrete Implementor vẫn cần kiểm thử riêng các chi tiết kỹ thuật như quyền truy cập thư mục, dung lượng đĩa, lỗi mạng hoặc cách phục hồi sau sự cố.

## Những khác biệt được phép và những khác biệt vi phạm hợp đồng

Không cần ép các implementation dùng cùng thuật toán hoặc có hiệu năng giống hệt nhau. Khác biệt nội bộ là điều Bridge cho phép. Cần phân biệt chúng với khác biệt quan sát được ở API.

| Khác biệt | Có chấp nhận không? | Giải thích |
|---|---|---|
| Một implementation dùng `Map`, implementation khác dùng tệp | Có | Cấu trúc lưu trữ nội bộ không thuộc hợp đồng. |
| Một implementation nhanh hơn implementation kia | Có, nếu không vi phạm SLA được công bố | Hiệu năng có thể khác; giới hạn thời gian đã cam kết phải được giữ. |
| Một implementation trả `null`, implementation kia trả `Optional.empty()` | Không | Caller phải xử lý hai cách biểu diễn vắng mặt. |
| Một implementation ghi đè, implementation kia từ chối khóa trùng | Không | Ngữ nghĩa `save` khác nhau. |
| Một implementation xóa mục không tồn tại trả `true`, implementation kia trả `false` | Không | Kết quả boolean không còn cùng ý nghĩa. |
| Một implementation cho phép mảng rỗng, implementation kia từ chối | Không, nếu hợp đồng không loại trừ mảng rỗng | Điều kiện đầu vào phải nhất quán. |
| Lỗi hạ tầng khác nhau nhưng được bọc trong cùng `StorageException` | Có | Nguyên nhân cụ thể vẫn có thể được giữ trong cause hoặc mã lỗi chuẩn hóa. |

Hợp đồng không yêu cầu mọi lỗi hạ tầng phải giống nhau ở cấp thấp. Nó cần cung cấp một cách báo lỗi đủ ổn định để Abstraction có thể phản ứng nhất quán, trong khi vẫn giữ thông tin nguyên nhân để chẩn đoán.

## Thay thế implementation tại nơi cấu hình

Khi mọi Concrete Implementor tuân thủ cùng hợp đồng, nơi khởi tạo có thể chọn implementation theo môi trường:

```java
BackupStorage storage;
if (useLocalStorage) {
    storage = new DirectoryBackupStorage(Paths.get("backups"));
} else {
    storage = new MemoryBackupStorage();
}

BackupService service = new BackupService(storage);
```

Đoạn cấu hình quyết định Concrete Implementor. `BackupService` vẫn dùng `saveSnapshot`, `restoreSnapshot` và `removeSnapshot` mà không phải kiểm tra lớp cụ thể. Khi thay implementation, hành vi quan sát được theo hợp đồng không đổi.

Nếu một implementation có giới hạn riêng, chẳng hạn dung lượng tối đa, hãy biểu diễn giới hạn đó theo một trong hai cách: đặt nó thành giới hạn chung của hợp đồng hoặc cung cấp capability/metadata rõ ràng để Abstraction có thể kiểm tra trước. Không nên âm thầm để một implementation từ chối dữ liệu mà implementation khác chấp nhận nếu caller không có cách biết hoặc xử lý.

## Lỗi thiết kế thường gặp

- **Chỉ kiểm tra chữ ký phương thức:** hai lớp biên dịch được nhưng trả kết quả khác nghĩa hoặc có tác dụng phụ khác nhau.
- **Để mỗi implementation tự quyết định quy tắc đầu vào:** cùng một request hợp lệ ở nơi này nhưng lỗi ở nơi khác mà không có giới hạn công bố.
- **Không định nghĩa trường hợp vắng mặt:** `null`, exception và `Optional.empty()` bị dùng lẫn lộn.
- **Không định nghĩa hành vi khi lặp lại:** thao tác `delete` hoặc `save` có thể cho kết quả khó dự đoán khi retry.
- **Đưa chi tiết triển khai vào Abstraction:** `BackupService` kiểm tra `instanceof DirectoryBackupStorage` để xử lý riêng, làm giảm khả năng thay thế.
- **Chỉ kiểm thử một Concrete Implementor:** implementation thứ hai có thể vi phạm hợp đồng mà không được phát hiện.
- **Hứa bảo đảm đồng thời vượt quá khả năng:** đồng bộ trong một instance không tự động bảo đảm an toàn giữa nhiều instance hoặc nhiều tiến trình.

## Ghi nhớ

Bridge chỉ cho phép thay thế implementation an toàn khi các Concrete Implementor giữ cùng ngữ nghĩa hợp đồng, không chỉ cùng chữ ký interface. Hãy định nghĩa rõ tiền điều kiện, hậu điều kiện, bất biến, kết quả khi thiếu dữ liệu và cách báo lỗi. Dùng một bộ kiểm thử hợp đồng chung cho mọi implementation, rồi bổ sung kiểm thử riêng cho chi tiết kỹ thuật của từng lớp. Nhờ vậy, Abstraction có thể thay đổi cách triển khai mà không phải thay đổi logic hoặc đoán xem đối tượng hiện tại đang hành xử theo quy tắc nào.
