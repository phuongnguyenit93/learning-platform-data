# Thiết kế giải phóng tài nguyên gắn với vòng đời sử dụng

Tài nguyên như file, socket, kết nối cơ sở dữ liệu, lock, stream, subscription hoặc vùng nhớ ngoài heap thường cần được cấp phát trước khi sử dụng và giải phóng sau khi công việc hoàn tất. Nếu thời điểm giải phóng không gắn rõ với vòng đời sử dụng, tài nguyên có thể bị giữ quá lâu, rò rỉ, hoặc bị đóng khi một thành phần khác vẫn còn cần dùng.

Thiết kế liên kết lỏng cần làm rõ ai sở hữu tài nguyên, ai chỉ mượn tài nguyên, và sự kiện nào kết thúc quyền sử dụng. Khi acquisition và cleanup được đặt quanh đúng phạm vi công việc, consumer không phải nhớ một chuỗi lời gọi ngầm ở nhiều nơi. Vòng đời được biểu đạt bằng hợp đồng, cấu trúc ngôn ngữ và cơ chế quản lý phù hợp.

Sau bài học, người học có thể xác định chủ sở hữu tài nguyên, chọn phạm vi sống phù hợp, dùng cơ chế cleanup xác định, xử lý lỗi và hủy tác vụ an toàn, phân biệt đóng tài nguyên với trả tài nguyên về pool, và kiểm thử việc giải phóng đúng thời điểm.

## 1. Vì sao vòng đời tài nguyên cần được quản lý rõ?

Tài nguyên có thể được chia thành hai nhóm lớn:

- **Tài nguyên do runtime quản lý:** đối tượng thông thường được thu gom bộ nhớ tự động. Tuy vậy, chúng vẫn có thể giữ tham chiếu hoặc giữ tài nguyên bên ngoài.
- **Tài nguyên có vòng đời bên ngoài bộ nhớ managed:** file descriptor, socket, database connection, lock, transaction, native memory, subscription, handle hệ điều hành và tác vụ nền.

Garbage collector chỉ quản lý bộ nhớ theo cơ chế của runtime; nó không bảo đảm file, connection hoặc lock được giải phóng ngay khi không còn cần. Nếu dựa vào thời điểm object bị thu gom để đóng tài nguyên, thời điểm cleanup trở nên không xác định.

Một số hậu quả thường gặp:

- **Rò rỉ tài nguyên:** file descriptor hoặc connection bị giữ lại sau khi công việc đã kết thúc.
- **Cạn kiệt pool:** request giữ connection quá lâu, khiến request khác phải chờ dù truy vấn đã xong.
- **Deadlock hoặc starvation:** lock không được nhả khi một nhánh xử lý phát sinh exception.
- **Sử dụng tài nguyên đã đóng:** một thành phần đóng stream trong khi consumer khác vẫn đang đọc.
- **Chi phí vận hành tăng:** tài nguyên tích lũy làm giảm throughput, tăng latency hoặc khiến tiến trình bị giới hạn bởi hệ điều hành.
- **Lỗi khó tái hiện:** cleanup chỉ bị bỏ qua ở một nhánh lỗi hoặc khi cancellation xảy ra.

Vì vậy, thời điểm giải phóng phải là một phần của thiết kế, giống như thời điểm tạo và cách sử dụng tài nguyên.

## 2. Xác định chủ sở hữu và người mượn tài nguyên

Trước khi chọn cách cleanup, cần xác định rõ ownership.

- **Chủ sở hữu (owner):** thành phần chịu trách nhiệm tạo hoặc nhận quyền sở hữu tài nguyên và bảo đảm tài nguyên được giải phóng đúng lúc.
- **Người mượn (borrower):** thành phần được phép sử dụng tài nguyên trong một khoảng thời gian đã thỏa thuận nhưng không chịu trách nhiệm đóng nó.
- **Bên chuyển giao (transferor):** thành phần chuyển quyền sở hữu cho thành phần khác; sau khi chuyển giao, bên cũ không tiếp tục giải phóng tài nguyên.

Ví dụ, một repository lấy connection từ pool để chạy truy vấn. Repository hoặc transaction manager có thể sở hữu vòng đời của connection trong thao tác đó; mapper nhận connection hoặc result set để đọc dữ liệu nhưng không được tự ý đóng connection nếu hợp đồng nói nó chỉ mượn.

Hãy trả lời ba câu hỏi:

1. Ai tạo hoặc lấy tài nguyên?
2. Ai có quyền đóng, trả về pool hoặc hủy tài nguyên?
3. Sự kiện nào đánh dấu việc sử dụng đã kết thúc?

Nếu nhiều thành phần cùng nghĩ mình là owner, tài nguyên có thể bị đóng hai lần hoặc bị đóng quá sớm. Nếu không thành phần nào nhận trách nhiệm, tài nguyên có thể không bao giờ được giải phóng.

## 3. Gắn acquisition và cleanup trong cùng phạm vi

Một nguyên tắc thực tế là đặt thao tác mở và đóng gần nhau trong cùng một khối phạm vi. Cấu trúc này làm cho mọi đường thoát khỏi khối đều đi qua cleanup.

### 3.1. Cách dễ bỏ sót cleanup

```java
FileInputStream input = new FileInputStream(path);
process(input);
input.close();
```

Nếu `process(input)` ném exception, lệnh `close()` không được chạy. Lỗi tương tự xuất hiện khi có nhiều nhánh `return`, khi parse dữ liệu thất bại hoặc khi request bị hủy.

### 3.2. Dùng try-with-resources trong Java

```java
try (FileInputStream input = new FileInputStream(path)) {
    process(input);
}
```

Java tự gọi `close()` khi rời khỏi khối, kể cả khi thân khối kết thúc do exception. Có thể quản lý nhiều tài nguyên trong cùng một khai báo:

```java
try (
    FileInputStream input = new FileInputStream(sourcePath);
    FileOutputStream output = new FileOutputStream(targetPath)
) {
    copy(input, output);
}
```

Các tài nguyên được đóng theo thứ tự ngược với thứ tự khai báo. Cơ chế này phù hợp với tài nguyên triển khai `AutoCloseable` hoặc `Closeable`.

### 3.3. Dùng context manager trong Python

```python
with open(path, "rb") as source:
    process(source)
```

Context manager gọi `__exit__` khi rời khỏi khối, giúp cleanup ngay cả khi có exception. Với nhiều tài nguyên, có thể dùng nhiều context manager hoặc `contextlib.ExitStack` khi số lượng tài nguyên chỉ biết tại runtime.

### 3.4. Dùng `using` trong C#

```csharp
using (var stream = File.OpenRead(path))
{
    Process(stream);
}
```

Hoặc dùng khai báo `using var` để tài nguyên được dispose khi rời khỏi scope hiện tại. Các cơ chế này thể hiện rõ vòng đời tài nguyên trong cấu trúc chương trình.

## 4. Phân biệt đóng tài nguyên và trả tài nguyên về pool

Không phải mọi thao tác kết thúc sử dụng đều hủy tài nguyên vật lý.

Ví dụ, khi lấy một database connection từ connection pool:

1. Ứng dụng yêu cầu một connection khả dụng.
2. Pool cấp connection cho thao tác trong một khoảng thời gian.
3. Repository chạy truy vấn hoặc transaction.
4. Khi gọi `close()` trên pooled connection, wrapper thường trả connection về pool để tái sử dụng.
5. Pool quyết định khi nào connection vật lý được đóng, làm mới hoặc loại bỏ.

Do đó, `close()` trong hợp đồng của pooled connection thường có nghĩa là **kết thúc quyền mượn**, không nhất thiết là đóng socket vật lý. Consumer vẫn phải gọi `close()` để pool biết connection đã sẵn sàng cho người dùng khác.

Không nên giữ connection trong một singleton hoặc lưu vào field của service dùng chung. Connection nên được mượn trong phạm vi transaction hoặc thao tác cần nó và được trả lại ngay khi công việc kết thúc.

## 5. Quyền sở hữu khi truyền tài nguyên qua các thành phần

Khi truyền tài nguyên qua API, cần quy định liệu tham số là borrowed hay transferred.

### 5.1. API mượn tài nguyên

Nếu phương thức chỉ đọc stream do caller sở hữu, hợp đồng nên nói rõ phương thức không đóng stream:

```java
void importData(InputStream input) {
    // Đọc dữ liệu, không đóng input vì caller sở hữu nó.
    parse(input);
}
```

Caller giữ trách nhiệm cleanup:

```java
try (InputStream input = Files.newInputStream(path)) {
    importer.importData(input);
}
```

### 5.2. API nhận quyền sở hữu

Nếu API nhận quyền sở hữu tài nguyên, hợp đồng phải nói rõ từ thời điểm nào caller không còn được sử dụng hoặc đóng nó. Trong Java, có thể thiết kế một factory hoặc đối tượng wrapper có trách nhiệm quản lý `close()`.

Không nên để quyền sở hữu chỉ được suy ra từ tên tham số. Tài liệu API, tên phương thức và cấu trúc type cần giúp consumer biết ai chịu trách nhiệm cleanup.

## 6. Dùng `finally` cho tài nguyên không hỗ trợ cơ chế scope tự động

Với tài nguyên không triển khai cơ chế quản lý phạm vi của ngôn ngữ, có thể dùng `try/finally`:

```java
Lock lock = lockProvider.lockFor(key);
lock.lock();
try {
    updateState();
} finally {
    lock.unlock();
}
```

`unlock()` nằm trong `finally`, nên vẫn được gọi khi `updateState()` ném exception. Cần bảo đảm chỉ gọi `unlock()` nếu thao tác `lock()` thành công và thread hiện tại thực sự sở hữu lock. Với API lock phức tạp, có thể tạo một guard `AutoCloseable` để dùng cùng try-with-resources.

Ví dụ guard:

```java
final class LockGuard implements AutoCloseable {
    private final Lock lock;

    LockGuard(Lock lock) {
        this.lock = lock;
        this.lock.lock();
    }

    @Override
    public void close() {
        lock.unlock();
    }
}
```

Sử dụng:

```java
try (LockGuard ignored = new LockGuard(lock)) {
    updateState();
}
```

Guard làm cho acquisition và release nằm trong cùng lexical scope. Tuy nhiên, không nên tạo wrapper nếu nó làm mờ điều kiện sở hữu lock hoặc không thể bảo đảm chỉ thread đã acquire mới release.

## 7. Xử lý exception trong quá trình cleanup

Cleanup cũng có thể thất bại. Ví dụ, ghi dữ liệu có thể ném lỗi chính, còn đóng stream có thể ném thêm lỗi. Cần bảo toàn lỗi gốc để người gọi hiểu nguyên nhân chính.

Trong Java try-with-resources, exception phát sinh trong thân khối được giữ làm primary exception; exception khi `close()` thường được ghi nhận là suppressed exception. Điều này giúp không làm mất lỗi ban đầu.

Nếu tự viết `finally`, cần tránh để lỗi cleanup ghi đè lỗi xử lý mà không có chủ đích. Cần xác định:

- Cleanup thất bại có làm thao tác chính được xem là thất bại không?
- Có thể retry cleanup an toàn không?
- Có cần log/metric để phát hiện tài nguyên không được giải phóng không?
- Có cần giữ cả lỗi xử lý lẫn lỗi cleanup để chẩn đoán không?

Không nên âm thầm nuốt mọi exception trong `close()`. Một số lỗi cleanup cho thấy pool, file system hoặc runtime đang gặp vấn đề cần được quan sát.

## 8. Giải phóng tài nguyên trong xử lý bất đồng bộ

Vòng đời tài nguyên trở nên khó hơn khi công việc chạy bất đồng bộ. Tài nguyên phải sống đủ lâu để tác vụ hoàn tất, nhưng vẫn cần được giải phóng nếu tác vụ bị hủy hoặc thất bại.

Ví dụ không an toàn:

```java
InputStream input = Files.newInputStream(path);
executor.submit(() -> process(input));
input.close(); // Có thể đóng trước khi worker đọc xong.
```

Task có thể bắt đầu sau khi stream đã đóng. Cách đúng là để tác vụ sở hữu phạm vi sử dụng:

```java
Future<?> task = executor.submit(() -> {
    try (InputStream input = Files.newInputStream(path)) {
        process(input);
    } catch (IOException ex) {
        throw new UncheckedIOException(ex);
    }
});
```

Nếu caller cần hủy tác vụ, cần phối hợp cancellation với cleanup. Hủy `Future` không tự động bảo đảm mọi tài nguyên bên trong được đóng ngay; tác vụ phải kiểm tra interruption/cancellation và đi qua `finally` hoặc scope cleanup. Với socket hoặc stream đang chờ I/O, có thể cần đóng tài nguyên để giải phóng thao tác đang chặn, theo đúng hợp đồng ownership.

Một số nguyên tắc:

- Tác vụ sở hữu tài nguyên mà nó mở và đóng tài nguyên khi kết thúc.
- Nếu caller truyền tài nguyên vào task, phải xác định caller hay task sở hữu và thời điểm chuyển quyền.
- Không trả về từ phương thức bất đồng bộ khi vẫn còn cleanup đồng bộ chưa được phối hợp.
- Với resource lease hoặc transaction bất đồng bộ, dùng abstraction biểu diễn rõ thời điểm hoàn tất và đóng.
- Kiểm thử cả success, exception, timeout và cancellation.

## 9. Subscription, listener và callback cũng có vòng đời

Không chỉ file và connection mới cần cleanup. Khi đăng ký listener hoặc subscription, hệ thống thường trả về một handle để hủy đăng ký:

```java
Subscription subscription = eventBus.subscribe(OrderPlaced.class, this::handle);
```

Nếu component không còn cần nhận event nhưng không unsubscribe, publisher vẫn giữ tham chiếu đến callback. Điều này có thể giữ cả object graph trong bộ nhớ, gây memory leak hoặc gọi callback trên một component đã bị hủy.

Hãy gắn subscription với vòng đời component:

```java
final class OrderPanel implements AutoCloseable {
    private final Subscription subscription;

    OrderPanel(EventBus eventBus) {
        this.subscription = eventBus.subscribe(
            OrderPlaced.class, this::refresh
        );
    }

    private void refresh(OrderPlaced event) {
        // Cập nhật giao diện...
    }

    @Override
    public void close() {
        subscription.unsubscribe();
    }
}
```

Khi panel bị tháo khỏi màn hình, owner gọi `close()` để hủy đăng ký. Cơ chế tương tự áp dụng cho event listener, timer, scheduled task, file watcher và callback đăng ký với hệ thống bên ngoài.

## 10. Tài nguyên theo phạm vi request và transaction

Một request web có thể mở nhiều tài nguyên: transaction, database connection, stream upload hoặc lock. Các tài nguyên này nên được giới hạn trong phạm vi thao tác cần chúng.

Ví dụ, transaction cần kết thúc bằng commit hoặc rollback:

```java
void updateOrderAndInventory(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            updateOrder(connection);
            updateInventory(connection);
            connection.commit();
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw ex;
        }
    }
}
```

Ví dụ minh họa này cần bổ sung xử lý lỗi rollback/close theo hợp đồng JDBC trong triển khai thực tế. Framework transaction manager thường phù hợp hơn vì nó quản lý commit, rollback, exception và trả connection về pool một cách nhất quán.

Không nên giữ transaction mở trong lúc chờ người dùng nhập dữ liệu hoặc chờ một dịch vụ mạng chậm. Transaction dài giữ connection và lock, làm tăng contention và giảm khả năng phục vụ request khác. Hãy giới hạn transaction quanh đoạn công việc cần tính nguyên tử.

## 11. Tài nguyên dùng chung và tài nguyên có thể tái sử dụng

Một số tài nguyên được tạo một lần và dùng lại, chẳng hạn connection pool, thread pool hoặc HTTP client có connection pooling. Việc tái sử dụng không có nghĩa mọi consumer được tự đóng tài nguyên gốc.

- Container hoặc application runtime có thể sở hữu pool và đóng pool khi ứng dụng dừng.
- Request mượn connection từ pool và trả lại sau thao tác.
- Service có thể dùng chung một HTTP client thread-safe theo vòng đời ứng dụng.
- Một response body hoặc stream trả về từ HTTP client có thể vẫn cần được consumer đóng theo hợp đồng.

Hãy phân biệt rõ owner của pool với borrower của từng lease. Nếu một request đóng pool dùng chung, các request khác có thể lập tức thất bại. Ngược lại, nếu không trả lease về pool, pool có thể cạn tài nguyên.

## 12. Không dựa vào finalizer hoặc cleanup không xác định

Không nên dựa vào finalizer, destructor không xác định thời điểm hoặc garbage collection để giải phóng tài nguyên cần được trả ngay. Những cơ chế đó có thể chạy muộn, không chạy trước khi tiến trình kết thúc hoặc không chạy theo thứ tự mong muốn.

Hãy dùng cơ chế cleanup xác định của ngôn ngữ/runtime: try-with-resources, `using`, context manager, `defer`, RAII hoặc API `close`/`dispose` với ownership rõ. Nếu có finalizer/cleaner như một biện pháp phòng vệ cuối cùng, nó không thay thế trách nhiệm đóng tài nguyên trong luồng xử lý chính.

## 13. Quy trình thiết kế vòng đời tài nguyên

Khi một thành phần cần sử dụng tài nguyên, hãy thực hiện theo trình tự:

1. **Xác định loại tài nguyên.** File, connection, lock, transaction, stream, subscription, task hay native handle?
2. **Xác định owner.** Thành phần nào tạo, lấy lease hoặc nhận quyền sở hữu?
3. **Xác định phạm vi sử dụng.** Một phương thức, request, transaction, task, session hay vòng đời ứng dụng?
4. **Định nghĩa thời điểm kết thúc.** Khi hoàn tất, lỗi, timeout, cancellation, component unmount hoặc ứng dụng shutdown?
5. **Chọn cơ chế cleanup xác định.** Scope-based construct, `finally`, `close`/`dispose`, cancellation handler hoặc lifecycle hook.
6. **Làm rõ borrow/transfer.** Consumer được phép sử dụng trong bao lâu và có được đóng tài nguyên không?
7. **Xử lý cleanup failure.** Giữ lỗi gốc, ghi nhận lỗi cleanup và xác định có thể retry hay không.
8. **Kiểm thử các đường thoát.** Thành công, exception, return sớm, timeout, cancellation và cleanup lặp.
9. **Quan sát tài nguyên.** Theo dõi số connection đang mượn, file descriptor, subscription, lock wait và thời gian giữ tài nguyên.

## 14. Kiểm thử việc giải phóng tài nguyên

Không chỉ kiểm thử kết quả nghiệp vụ. Cần kiểm tra tài nguyên được giải phóng đúng lúc và đúng owner.

1. **Kiểm thử đường thành công:** xác nhận `close`/`dispose` được gọi sau khi xử lý xong.
2. **Kiểm thử exception:** gây lỗi trong thân khối và xác nhận cleanup vẫn chạy.
3. **Kiểm thử return sớm:** mọi nhánh kết thúc đều đi qua cleanup.
4. **Kiểm thử cleanup failure:** xác nhận lỗi gốc không bị mất và lỗi cleanup được quan sát.
5. **Kiểm thử ownership:** borrower không đóng tài nguyên do caller sở hữu; owner đóng đúng một lần hoặc cleanup có tính an toàn khi gọi lặp theo hợp đồng.
6. **Kiểm thử pool:** connection được trả về pool sau thao tác và không bị giữ khi request chờ việc không liên quan.
7. **Kiểm thử cancellation:** task bị hủy vẫn giải phóng stream, lock hoặc subscription theo thiết kế.
8. **Kiểm thử lifecycle:** component unsubscribe khi unmount; ứng dụng đóng pool/client khi shutdown.

Có thể dùng fake resource đếm số lần `close()` để unit test. Tuy nhiên, việc pool trả connection, lock được nhả hoặc file descriptor được giải phóng đúng ở runtime cần integration test hoặc kiểm tra tài nguyên trên môi trường phù hợp.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Mở tài nguyên nhưng chỉ đóng ở cuối happy path | Exception hoặc return sớm làm rò rỉ tài nguyên | Dùng try-with-resources, `using`, context manager hoặc `finally` |
| Không xác định ai sở hữu stream | Đóng quá sớm hoặc không đóng | Ghi rõ borrowed hay transferred trong hợp đồng |
| Giữ connection trong field singleton | Connection bị dùng chung sai cách hoặc pool cạn | Mượn connection trong phạm vi transaction/thao tác |
| Đóng pool từ consumer | Làm hỏng tài nguyên của các consumer khác | Container sở hữu pool; consumer chỉ trả lease |
| Cleanup chỉ chạy khi request thành công | Cancellation/timeout gây rò rỉ | Gắn cleanup với mọi đường kết thúc và cancellation |
| Unsubscribe không theo lifecycle component | Publisher giữ callback và object graph | Hủy đăng ký khi component kết thúc vòng đời |
| Dựa vào garbage collector để đóng file/socket | Cleanup không xác định thời điểm | Dùng cơ chế giải phóng xác định |
| Nuốt exception trong cleanup | Khó phát hiện lỗi hệ thống hoặc tài nguyên không được trả | Giữ lỗi gốc và ghi nhận lỗi cleanup phù hợp |

## 16. Checklist tự đánh giá

- Mỗi tài nguyên có owner được xác định rõ không?
- Acquisition và cleanup có nằm trong cùng phạm vi dễ quan sát không?
- Mọi nhánh success, exception, return sớm và cancellation đều cleanup không?
- Consumer biết mình đang mượn hay nhận quyền sở hữu tài nguyên không?
- Connection được trả về pool đúng lúc và pool chỉ bị owner đóng không?
- Lock, transaction và subscription có được kết thúc theo lifecycle tương ứng không?
- Tác vụ bất đồng bộ có giữ tài nguyên đủ lâu và giải phóng khi bị hủy không?
- Cleanup failure có được xử lý mà không làm mất lỗi gốc không?
- Có kiểm thử xác nhận giải phóng đúng thời điểm và không đóng tài nguyên quá sớm không?

## Kết luận

Giải phóng tài nguyên cần gắn với vòng đời sử dụng và quyền sở hữu rõ ràng. Owner chịu trách nhiệm đóng hoặc trả tài nguyên; borrower chỉ sử dụng trong phạm vi hợp đồng. Các cơ chế như try-with-resources, `using`, context manager, RAII và `finally` giúp cleanup xác định trên cả đường thành công lẫn đường lỗi. Với pool, transaction, tác vụ bất đồng bộ và subscription, cần phối hợp cleanup với lifecycle, cancellation và concurrency. Khi acquisition, sử dụng và release được đặt trong một ranh giới rõ ràng, hệ thống giảm rò rỉ, tránh đóng quá sớm và hạn chế phụ thuộc ngầm về thứ tự thời gian.
