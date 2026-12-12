# Chính sách lỗi, hủy lượt duyệt và tránh lặp lại tác dụng phụ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích thời điểm lỗi xuất hiện trong một iterator đánh giá lười.
- Thiết kế `hasNext()` có thể gọi lặp lại mà không bỏ qua hoặc đọc trùng phần tử.
- Chọn chính sách dừng, bỏ qua, ghi nhận hoặc thử lại khi nguồn dữ liệu gặp lỗi.
- Quản lý tài nguyên và hủy lượt duyệt sớm bằng một iterator có thể đóng.
- Phân biệt việc đọc một phần tử với việc xử lý và xác nhận tác dụng phụ của phần tử đó.
- Tránh gửi, ghi hoặc thực thi lặp lại khi client thử lại một bước xử lý.
- Kiểm thử lỗi đọc, kết thúc nguồn, hủy sớm và các lần gọi iterator lặp lại.

## Đặc điểm của lazy iteration

Iterator đánh giá lười (lazy iterator) chỉ lấy hoặc tính phần tử khi client yêu cầu. Việc tạo iterator thường chưa đọc toàn bộ nguồn. Công việc có thể xảy ra trong `hasNext()`, trong `next()` hoặc trong một tầng biến đổi như lọc và ánh xạ.

Ví dụ, một iterator đọc từng dòng từ file có thể chỉ mở file khi được tạo, sau đó đọc từng dòng khi client gọi `hasNext()` hoặc `next()`. Một pipeline lọc có thể phải đọc nhiều phần tử nguồn trước khi tìm thấy phần tử đầu tiên thỏa điều kiện.

Đánh giá lười có các lợi ích:

- Không cần giữ toàn bộ dữ liệu trong bộ nhớ.
- Có thể dừng sớm khi đã tìm thấy kết quả cần thiết.
- Có thể xử lý nguồn lớn hoặc nguồn không có kích thước xác định trước.
- Có thể kết hợp các bước lọc, ánh xạ và giới hạn số phần tử.

Đổi lại, lỗi và tác dụng phụ có thể xuất hiện muộn hơn. Lời gọi tạo iterator thành công không có nghĩa nguồn dữ liệu chắc chắn đọc được. Lỗi mạng, file, parse hoặc truy vấn có thể chỉ xuất hiện ở lần duyệt đầu tiên hoặc ở một phần tử giữa nguồn.

## Lỗi xuất hiện ở đâu trong vòng đời iterator?

Một nguồn dữ liệu lười thường có các giai đoạn:

1. **Tạo nguồn hoặc iterator:** kiểm tra tham số, mở file, tạo cursor hoặc thiết lập kết nối.
2. **Kiểm tra phần tử tiếp theo:** có thể đọc trước dữ liệu để biết còn phần tử hay không.
3. **Lấy phần tử:** trả dữ liệu đã đọc trước hoặc thực hiện một lần đọc mới.
4. **Biến đổi phần tử:** parse, lọc, ánh xạ hoặc kiểm tra quy tắc nghiệp vụ.
5. **Kết thúc hoặc hủy:** giải phóng file, cursor, socket hoặc tài nguyên liên quan.

Lỗi có thể xuất hiện ở bất kỳ giai đoạn nào. Ví dụ:

| Giai đoạn | Ví dụ lỗi | Nơi client có thể nhận lỗi |
|---|---|---|
| Tạo nguồn | Đường dẫn không tồn tại, không có quyền đọc | Factory hoặc constructor |
| Đọc trước trong `hasNext()` | File hỏng, socket đóng, timeout | `hasNext()` |
| Đọc trong `next()` | Nguồn phát sinh lỗi khi lấy bản ghi | `next()` |
| Biến đổi | Dữ liệu sai định dạng, predicate hoặc mapper ném ngoại lệ | `hasNext()` hoặc `next()`, tùy pipeline |
| Xử lý ở client | Ghi database hoặc gọi dịch vụ thất bại | Mã xử lý sau `next()` |
| Đóng nguồn | Đóng file hoặc cursor thất bại | `close()` hoặc khối `finally` |

Vì vậy, client cần đặt xử lý lỗi quanh toàn bộ vòng lặp. Chỉ bắt lỗi ở nơi tạo iterator là chưa đủ.

## Hợp đồng quan trọng của hasNext() và next()

Một iterator cần duy trì các quy tắc sau:

- `hasNext()` trả `true` khi có thể lấy thêm một phần tử và không làm mất phần tử đó.
- Gọi `hasNext()` nhiều lần liên tiếp không được bỏ qua phần tử hoặc làm thay đổi kết quả logic của lượt duyệt.
- `next()` trả phần tử kế tiếp đúng một lần.
- Khi đã hết dữ liệu, `next()` ném `NoSuchElementException`.
- Lỗi nguồn phải được biểu diễn như lỗi, không dùng `null` để giả làm trạng thái kết thúc.

Với nguồn lười, `hasNext()` thường cần đọc trước một phần tử để biết nguồn còn dữ liệu hay không. Iterator phải lưu phần tử đó trong bộ đệm. Khi bộ đệm đã có dữ liệu, các lần gọi `hasNext()` tiếp theo chỉ kiểm tra trạng thái bộ đệm, không đọc nguồn lần nữa.

```mermaid
stateDiagram-v2
    [*] --> EMPTY
    EMPTY --> BUFFERED: hasNext đọc được phần tử
    BUFFERED --> BUFFERED: hasNext gọi lại
    BUFFERED --> EMPTY: next lấy phần tử
    EMPTY --> EXHAUSTED: hasNext gặp EOF
    EMPTY --> FAILED: thao tác đọc lỗi
    BUFFERED --> CLOSED: close
    EMPTY --> CLOSED: close
    EXHAUSTED --> [*]
    CLOSED --> [*]
    FAILED --> [*]
```

Sơ đồ thể hiện các trạng thái thường gặp. Implementation thực tế có thể có thêm trạng thái như `CLOSING`, nhưng cần xác định rõ khi nào iterator còn đọc được và khi nào tài nguyên đã được giải phóng.

## Phân biệt hết dữ liệu, lỗi và hủy

Ba tình huống này có ý nghĩa khác nhau:

| Tình huống | Ý nghĩa | Cách biểu diễn phù hợp |
|---|---|---|
| Hết dữ liệu (EOF) | Nguồn hoàn tất bình thường | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |
| Lỗi đọc hoặc biến đổi | Không thể tiếp tục theo hợp đồng nguồn | Ném ngoại lệ, thường là ngoại lệ unchecked được bọc từ lỗi I/O |
| Hủy hoặc đóng | Client không còn muốn tiếp tục | Gọi `close()` hoặc API hủy riêng; iterator chuyển sang trạng thái đã đóng |

Không nên biến lỗi đọc thành `hasNext() == false`. Làm vậy khiến client tưởng nguồn kết thúc bình thường và có thể bỏ mất dữ liệu. Cũng không nên trả `null` để biểu diễn EOF nếu `null` có thể là một phần tử hợp lệ.

Một API cần công bố trạng thái sau lỗi. Một lựa chọn an toàn là ghi nhớ lỗi đầu tiên và ném lại lỗi đó ở các lần gọi tiếp theo. Điều này tránh việc client vô tình tiếp tục trên một nguồn đã ở trạng thái không xác định.

## Chính sách xử lý lỗi

Không có một chính sách lỗi phù hợp cho mọi nguồn. Hãy chọn dựa trên ý nghĩa dữ liệu và khả năng phục hồi.

| Chính sách | Hành vi | Phù hợp khi | Rủi ro |
|---|---|---|---|
| Fail-fast | Dừng lượt duyệt và truyền lỗi cho client | Dữ liệu sai làm kết quả không đáng tin cậy | Một bản ghi lỗi làm dừng toàn bộ batch |
| Skip có ghi nhận | Bỏ qua bản ghi lỗi, ghi log hoặc đưa vào danh sách lỗi | Bản ghi độc lập, có thể xử lý các bản ghi còn lại | Có thể âm thầm mất dữ liệu nếu không theo dõi lỗi |
| Collect errors | Tiếp tục xử lý và trả kết quả kèm lỗi từng bản ghi | Import hoặc kiểm tra dữ liệu cần báo cáo nhiều lỗi | Cần thêm bộ nhớ và API kết quả phức tạp hơn |
| Retry có giới hạn | Thử lại lỗi tạm thời theo số lần và thời gian chờ xác định | Timeout hoặc lỗi dịch vụ có thể phục hồi | Có thể lặp tác dụng phụ nếu thao tác không idempotent |
| Dead-letter | Đưa bản ghi không xử lý được sang luồng cách ly | Hệ thống xử lý thông điệp hoặc batch lớn | Cần quy trình theo dõi và xử lý lại riêng |

### Lỗi có thể thử lại và lỗi không nên thử lại

Lỗi tạm thời như timeout, mất kết nối ngắn hạn hoặc giới hạn tốc độ có thể thử lại nếu nguồn hỗ trợ. Lỗi dữ liệu như thiếu trường bắt buộc, sai định dạng hoặc vi phạm quy tắc nghiệp vụ thường không tự hết khi thử lại.

Trước khi retry, hãy trả lời:

1. Lỗi có khả năng tạm thời hay cố định?
2. Thao tác trước lỗi có thể đã được phía nguồn thực hiện hay chưa?
3. Có thể nhận diện yêu cầu lặp bằng một idempotency key không?
4. Số lần thử và tổng thời gian chờ tối đa là bao nhiêu?
5. Khi hết số lần thử, bản ghi sẽ dừng, bị bỏ qua có ghi nhận hay chuyển sang dead-letter?

Không retry vô hạn trong `hasNext()` hoặc `next()`. Điều đó có thể làm một lời gọi iterator treo rất lâu, che giấu lỗi và khiến client không thể hủy lượt duyệt đúng lúc.

### Ngoại lệ checked trong Iterator

`Iterator<E>.hasNext()` và `next()` không khai báo checked exception. Nếu nguồn có thể phát sinh `IOException`, một lựa chọn thường dùng là bọc lỗi bằng `UncheckedIOException`:

```java
try {
    while (iterator.hasNext()) {
        String value = iterator.next();
        process(value);
    }
} catch (UncheckedIOException ex) {
    reportReadFailure(ex.getCause());
}
```

Nếu API cần buộc client xử lý checked exception, có thể định nghĩa một abstraction riêng, ví dụ `CheckedIterator<E, X extends Exception>` với `hasNext()` và `next()` khai báo `throws X`. Cách này rõ ràng hơn việc giấu lỗi trong một field rồi chỉ cung cấp phương thức đọc lỗi phụ.

## Không lặp tác dụng phụ trong hasNext()

`hasNext()` có thể được gọi nhiều lần trước một lần `next()`. Vì vậy, không đặt tác dụng phụ nghiệp vụ như ghi database, gửi email, tăng số dư hoặc phát thông điệp trong `hasNext()`.

Một iterator lọc có thể cần gọi predicate trong `hasNext()` để tìm phần tử kế tiếp thỏa điều kiện. Predicate đó nên thuần (pure) hoặc ít nhất không có tác dụng phụ quan sát được. Nếu predicate ghi log, gửi thông điệp hoặc tăng bộ đếm nghiệp vụ, số lần gọi lặp lại `hasNext()` có thể tạo hành vi khó dự đoán.

Mẫu look-ahead đúng là tính trước một lần và lưu kết quả:

```java
final class FilteringIterator<E> implements Iterator<E> {
    private final Iterator<E> source;
    private final Predicate<? super E> predicate;
    private boolean ready;
    private boolean finished;
    private E nextValue;
    private RuntimeException failure;

    FilteringIterator(Iterator<E> source, Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source);
        this.predicate = Objects.requireNonNull(predicate);
    }

    @Override
    public boolean hasNext() {
        if (failure != null) {
            throw failure;
        }
        if (ready) {
            return true;
        }
        if (finished) {
            return false;
        }

        try {
            while (source.hasNext()) {
                E candidate = source.next();
                if (predicate.test(candidate)) {
                    nextValue = candidate;
                    ready = true;
                    return true;
                }
            }
            finished = true;
            return false;
        } catch (RuntimeException ex) {
            failure = ex;
            throw ex;
        }
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        E result = nextValue;
        nextValue = null;
        ready = false;
        return result;
    }
}
```

Trong ví dụ, `hasNext()` chỉ gọi predicate cho từng ứng viên một lần. Khi tìm thấy phần tử phù hợp, nó lưu vào `nextValue` và đặt `ready = true`. Những lần gọi `hasNext()` tiếp theo trả `true` mà không đọc nguồn hoặc gọi predicate lại. Nếu predicate ném `RuntimeException`, iterator lưu lỗi và ném lại lỗi đó ở các lần gọi sau.

Ví dụ dùng `Predicate` và `Objects` cần các import:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;
```

Iterator lọc này không đóng nguồn. Nếu nguồn có tài nguyên, lớp bọc phải truyền quyền đóng qua một abstraction có thể đóng, hoặc client cần quản lý nguồn bên ngoài.

## Tách lấy dữ liệu khỏi xử lý tác dụng phụ

Iterator nên chịu trách nhiệm cung cấp phần tử theo đúng thứ tự và hợp đồng. Tác dụng phụ nghiệp vụ nên nằm ở client xử lý phần tử:

```java
while (iterator.hasNext()) {
    Record record = iterator.next();
    validate(record);
    repository.save(record);
}
```

Nếu `repository.save(record)` thất bại sau khi `next()` đã trả record, iterator thường đã tiến sang phần tử kế tiếp. Gọi `next()` lần nữa sẽ không tự động trả lại record cũ. Đây là hành vi hợp lý của iterator: nó không thể biết client đã commit tác dụng phụ thành công hay chưa.

Nếu cần retry xử lý record, client phải giữ record hiện tại và thử lại chính record đó, hoặc dùng một nguồn có checkpoint/acknowledgement. Không nên giả định iterator cung cấp cơ chế exactly-once.

### Vì sao Iterator không đảm bảo exactly-once?

Iterator chỉ định nghĩa việc lấy phần tử tuần tự. Nó không quản lý transaction của database, trạng thái gửi thông điệp hoặc checkpoint của nguồn. Có thể xảy ra các tình huống:

- Đọc record thành công, nhưng ứng dụng dừng trước khi ghi kết quả: record có thể được đọc lại ở lần chạy sau.
- Ghi kết quả thành công, nhưng ứng dụng dừng trước khi lưu checkpoint: record có thể được xử lý lại.
- Lưu checkpoint trước khi ghi kết quả: lỗi ghi có thể khiến record bị bỏ qua ở lần chạy sau.

Để giảm tác dụng phụ lặp, thường cần một hoặc nhiều cơ chế:

- **Idempotency key:** mỗi thao tác có một định danh ổn định; xử lý lặp với cùng key không tạo thêm kết quả.
- **Unique constraint:** database từ chối bản ghi nghiệp vụ trùng khóa.
- **Transaction:** cập nhật kết quả và checkpoint trong cùng một transaction khi cùng hệ thống hỗ trợ.
- **Transactional outbox/inbox:** lưu ý định gửi và trạng thái xử lý cùng với dữ liệu nghiệp vụ, sau đó phát hoặc xác nhận có kiểm soát.
- **Explicit acknowledgement:** chỉ xác nhận message sau khi xử lý thành công.

Iterator có thể hỗ trợ đọc tuần tự, nhưng semantics giao nhận và xác nhận phải do tầng nguồn hoặc tầng xử lý định nghĩa.

## Retry mà không lặp tác dụng phụ

Giả sử mỗi bản ghi có `recordId` ổn định. Client có thể dùng ID đó làm idempotency key:

```java
while (iterator.hasNext()) {
    Record record = iterator.next();
    String key = record.id();

    retryWithLimit(() ->
            repository.saveIfAbsent(key, record)
    );
}
```

`saveIfAbsent` là API giả định có bảo đảm nguyên tử ở tầng lưu trữ: nếu cùng key đã được lưu, lần gọi sau không tạo bản ghi trùng. Chỉ bọc `save` thông thường trong vòng retry không tự làm thao tác idempotent.

Retry nên có giới hạn và backoff:

```java
static <T> T retryWithLimit(
        Callable<T> operation,
        int maxAttempts,
        Duration initialDelay,
        Duration maxDelay) throws Exception {
    if (maxAttempts < 1) {
        throw new IllegalArgumentException("maxAttempts must be positive");
    }
    Objects.requireNonNull(operation, "operation");
    Objects.requireNonNull(initialDelay, "initialDelay");
    Objects.requireNonNull(maxDelay, "maxDelay");
    if (initialDelay.isNegative() || initialDelay.isZero()
            || maxDelay.isNegative() || maxDelay.isZero()) {
        throw new IllegalArgumentException("Both delays must be positive");
    }
    if (initialDelay.compareTo(maxDelay) > 0) {
        throw new IllegalArgumentException("initialDelay must not exceed maxDelay");
    }

    Duration delay = initialDelay;
    for (int attempt = 1; ; attempt++) {
        try {
            return operation.call();
        } catch (TransientServiceException ex) {
            if (attempt >= maxAttempts) {
                throw ex;
            }
            try {
                TimeUnit.NANOSECONDS.sleep(delay.toNanos());
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            }
            try {
                delay = delay.multipliedBy(2);
            } catch (ArithmeticException overflow) {
                delay = maxDelay;
            }
            if (delay.compareTo(maxDelay) > 0) {
                delay = maxDelay;
            }
        }
    }
}
```

Ví dụ dùng `Callable`, `Duration` và `Objects` cần các import sau; `TransientServiceException` là ngoại lệ miền nghiệp vụ do ứng dụng định nghĩa:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;
```

Ví dụ minh họa retry lỗi tạm thời. Ứng dụng thực tế cần giới hạn delay tối đa, thêm jitter để tránh nhiều client retry cùng lúc và chọn rõ các loại lỗi được phép thử lại. Không retry lỗi validation hoặc lỗi cấu hình cố định.

Lưu ý: khi `Thread.sleep` bị interrupt, phải khôi phục cờ interrupt bằng `Thread.currentThread().interrupt()` trước khi truyền lỗi lên. Không nuốt interrupt vì đó có thể là tín hiệu hủy từ client hoặc executor.

## Hủy lượt duyệt và quản lý tài nguyên

`Iterator<E>` không có phương thức `close()`. Cú pháp `for-each` cũng không tự đóng iterator khi vòng lặp kết thúc sớm bằng `break` hoặc khi xử lý ném ngoại lệ.

Nếu iterator giữ file, socket, database cursor hoặc HTTP response body, cần một API vòng đời rõ ràng. Một lựa chọn là mở rộng `Iterator<E>` bằng `AutoCloseable`:

```java
import java.io.IOException;
import java.util.Iterator;

public interface CloseableIterator<E> extends Iterator<E>, AutoCloseable {
    @Override
    void close() throws IOException;
}
```

Client có thể dùng `try-with-resources`:

```java
try (CloseableIterator<String> lines = LineIterator.open(path)) {
    while (lines.hasNext()) {
        String line = lines.next();
        if (line.equals("STOP")) {
            break;
        }
        process(line);
    }
}
```

Khi `break` xảy ra, `close()` vẫn được gọi. Nếu xử lý phần tử ném ngoại lệ, Java vẫn đóng tài nguyên; ngoại lệ từ `close()` được xử lý theo quy tắc suppressed exception của try-with-resources.

Không nên viết:

```java
for (String line : lineIterator) {
    if (shouldStop(line)) {
        break;
    }
}
```

với giả định rằng vòng `for-each` sẽ tự gọi `lineIterator.close()`. Nó không có bảo đảm đó.

### Hủy khác với hết dữ liệu

Khi client gọi `close()`, iterator không còn được yêu cầu cung cấp phần tử. API cần định nghĩa hành vi sau đóng. Một lựa chọn dễ dùng là:

- `close()` có thể gọi nhiều lần (idempotent).
- Sau khi đóng, `hasNext()` trả `false`.
- `next()` sau khi đóng ném `NoSuchElementException`.
- Tài nguyên được đóng tối đa một lần.

Một API khác có thể ném `IllegalStateException` khi gọi sau đóng. Dù chọn cách nào, cần ghi rõ trong tài liệu và kiểm thử nhất quán.

## Ví dụ: LineIterator đọc file lười và có thể đóng

Ví dụ sau đọc từng dòng UTF-8 từ file. `hasNext()` đọc trước một dòng nếu bộ đệm trống. Dòng đã đọc được lưu lại, nên gọi `hasNext()` nhiều lần không đọc thêm dữ liệu. Khi gặp EOF, reader tự đóng. Nếu client dừng sớm, `try-with-resources` gọi `close()`.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.NoSuchElementException;

public final class LineIterator implements CloseableIterator<String> {
    private enum State {
        OPEN,
        EXHAUSTED,
        CLOSED,
        FAILED
    }

    private final BufferedReader reader;
    private State state = State.OPEN;
    private boolean buffered;
    private boolean readerClosed;
    private String nextLine;
    private UncheckedIOException failure;

    LineIterator(BufferedReader reader) {
        this.reader = reader;
    }

    public static LineIterator open(Path path) throws IOException {
        return new LineIterator(Files.newBufferedReader(path, StandardCharsets.UTF_8));
    }

    @Override
    public boolean hasNext() {
        if (state == State.FAILED) {
            throw failure;
        }
        if (state == State.CLOSED || state == State.EXHAUSTED) {
            return false;
        }
        if (buffered) {
            return true;
        }

        try {
            nextLine = reader.readLine();
        } catch (IOException ex) {
            state = State.FAILED;
            failure = new UncheckedIOException("Cannot read next line", ex);
            try {
                closeReader();
            } catch (IOException closeError) {
                ex.addSuppressed(closeError);
            }
            throw failure;
        }

        if (nextLine == null) {
            state = State.EXHAUSTED;
            try {
                closeReader();
            } catch (IOException closeError) {
                state = State.FAILED;
                failure = new UncheckedIOException("Cannot close reader at end of input", closeError);
                throw failure;
            }
            return false;
        }

        buffered = true;
        return true;
    }

    @Override
    public String next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more lines");
        }
        String result = nextLine;
        nextLine = null;
        buffered = false;
        return result;
    }

    @Override
    public void close() throws IOException {
        if (state == State.CLOSED) {
            return;
        }
        state = State.CLOSED;
        nextLine = null;
        buffered = false;
        closeReader();
    }

    private void closeReader() throws IOException {
        if (!readerClosed) {
            readerClosed = true;
            reader.close();
        }
    }
}
```

Đặt `CloseableIterator` và `LineIterator` trong các file Java riêng hoặc cùng package theo quy tắc của Java. Interface `CloseableIterator` cần import `java.io.IOException` và `java.util.Iterator`.

### Phân tích các trạng thái

- **OPEN:** iterator có thể đọc thêm. Nếu chưa có dòng đệm, `hasNext()` thực hiện đúng một lần đọc trước.
- **EXHAUSTED:** đã gặp EOF; reader được đóng và `hasNext()` trả `false`.
- **CLOSED:** client chủ động hủy; bộ đệm bị xóa và reader được đóng.
- **FAILED:** thao tác đọc hoặc đóng tại EOF thất bại; lỗi được lưu và ném lại ở các lần gọi sau.

`readerClosed` ngăn đóng reader nhiều lần. Nó được đặt trước khi gọi `reader.close()` để không thử đóng lại nếu lần đóng đầu tiên ném ngoại lệ. Nếu đọc lỗi, iterator lưu `UncheckedIOException`, đồng thời cố đóng reader; lỗi đóng được gắn vào lỗi đọc dưới dạng suppressed exception.

Ví dụ này chọn chính sách fail-fast cho lỗi I/O. Nó không bỏ qua dòng lỗi hoặc retry đọc tự động vì `BufferedReader` không cung cấp checkpoint đáng tin cậy để thử lại một lần đọc bị lỗi.

## Hủy khi nguồn đang chặn

Đối với file cục bộ, một lần đọc thường kết thúc nhanh. Với socket, HTTP stream hoặc database cursor, thao tác đọc có thể chặn. `close()` chỉ hữu ích nếu nguồn hỗ trợ đóng để giải phóng thao tác đang chờ.

Một số nguyên tắc:

- Cung cấp cancellation token hoặc cơ chế đóng từ phía điều phối nếu client cần hủy từ luồng khác.
- Không giữ khóa chung trong lúc chờ I/O nếu điều đó ngăn luồng hủy gọi `close()`.
- Nếu API hỗ trợ interruption, giữ nguyên cờ interrupt và truyền tín hiệu hủy lên tầng gọi.
- Đặt timeout cho thao tác mạng hoặc truy vấn có thể chờ vô hạn.
- Đóng tài nguyên trong `finally` hoặc `try-with-resources`, kể cả khi client dừng sớm.

Không nên giả định mọi nguồn đều hủy tức thời. Tài liệu của nguồn cần mô tả liệu `close()` có đánh thức thao tác đọc đang chặn hay chỉ ngăn các lần đọc tiếp theo.

## Lazy Stream cũng cần đóng tài nguyên

Java Stream hỗ trợ đánh giá lười ở các thao tác trung gian như `filter` và `map`. Pipeline chỉ chạy khi có terminal operation như `forEach`, `count` hoặc `findFirst`.

Nếu stream gắn với tài nguyên, ví dụ `Files.lines(path)`, hãy dùng try-with-resources:

```java
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> !line.trim().isEmpty())
         .limit(100)
         .forEach(this::process);
}
```

Terminal operation kết thúc pipeline, nhưng việc kết thúc stream không tự động thay thế trách nhiệm đóng tài nguyên. `Stream` triển khai `AutoCloseable`; `try-with-resources` bảo đảm đóng cả khi pipeline dừng sớm hoặc ném ngoại lệ.

Các thao tác trung gian cũng nên tránh tác dụng phụ. Một pipeline có thể được thực thi ở thời điểm khác với lúc khai báo. Không gọi terminal operation hai lần trên cùng một stream; stream đã được tiêu thụ không thể tái sử dụng.

## Thiết kế pipeline để tránh thực thi lặp

Một pipeline lười nên tách các bước theo vai trò:

1. **Nguồn:** đọc dữ liệu và quản lý vị trí đọc.
2. **Biến đổi thuần:** parse hoặc ánh xạ dữ liệu mà không ghi ra hệ thống bên ngoài.
3. **Lọc:** chọn phần tử phù hợp bằng predicate có kết quả ổn định.
4. **Xử lý tác dụng phụ:** ghi database, gửi message hoặc cập nhật trạng thái ở một tầng rõ ràng.
5. **Checkpoint/ack:** xác nhận tiến độ sau khi tác dụng phụ đã được commit.

Ví dụ pipeline:

```java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    List<Record> records = lines
            .filter(line -> !line.trim().isEmpty())
            .map(this::parseRecord)
            .filter(Record::isValid)
            .collect(Collectors.toList());

    for (Record record : records) {
        repository.saveIfAbsent(record.id(), record);
    }
}
```

Ví dụ trên thu thập kết quả vào list trước khi ghi, nên dùng bộ nhớ O(n) cho số record hợp lệ. Nếu nguồn lớn, có thể xử lý từng record để tiết kiệm bộ nhớ, nhưng cần giữ record hiện tại trong biến khi retry và xác nhận checkpoint sau khi ghi thành công.

Không đặt `repository.save(...)` trong một mapper hoặc predicate nếu pipeline có khả năng được tạo lại, chạy lại hoặc đánh giá bởi nhiều terminal operation. Các bước biến đổi nên càng thuần càng tốt để dễ dự đoán và kiểm thử.

## Kiểm thử lỗi, hủy và tác dụng phụ

Kiểm thử iterator lười cần xác nhận không chỉ giá trị trả về mà cả số lần nguồn được gọi và vòng đời tài nguyên.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Gọi `hasNext()` nhiều lần khi đã có phần tử đệm | Trả `true` nhiều lần nhưng nguồn chỉ đọc một lần cho phần tử đó. |
| Gọi `next()` sau khi nguồn hết | Ném `NoSuchElementException`. |
| Lỗi I/O trong `hasNext()` | Truyền lỗi unchecked, không giả làm EOF. |
| Gọi `hasNext()` sau lỗi | Ném lại lỗi đã lưu theo chính sách của iterator. |
| `close()` trước EOF | Giải phóng reader và ngăn đọc tiếp. |
| Gọi `close()` nhiều lần | Không đóng tài nguyên lặp ngoài ý muốn. |
| Dừng vòng lặp bằng `break` trong try-with-resources | Tài nguyên vẫn được đóng. |
| Xử lý record thất bại sau `next()` | Client giữ record hiện tại để retry; iterator không tự trả lại record. |
| Predicate lọc được kiểm tra nhiều lần | Không lặp tác dụng phụ; predicate nên thuần và candidate được cache. |
| Retry cùng idempotency key | Tầng lưu trữ không tạo tác dụng phụ trùng theo hợp đồng. |

Ví dụ JUnit 5 cho `LineIterator`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;
import java.io.UncheckedIOException;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LineIteratorTest {
    @Test
    void repeatedHasNextDoesNotReadPastBufferedLine() {
        AtomicInteger reads = new AtomicInteger();
        BufferedReader reader = new BufferedReader(new StringReader("A\nB")) {
            @Override
            public String readLine() throws IOException {
                reads.incrementAndGet();
                return super.readLine();
            }
        };
        LineIterator iterator = new LineIterator(reader);

        assertEquals(true, iterator.hasNext());
        assertEquals(true, iterator.hasNext());
        assertEquals(1, reads.get());
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void nextAfterEndThrowsNoSuchElementException() {
        LineIterator iterator = new LineIterator(new BufferedReader(new StringReader("")));

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void readFailureIsNotReportedAsEndOfData() {
        BufferedReader brokenReader = new BufferedReader(new StringReader("")) {
            @Override
            public String readLine() throws IOException {
                throw new IOException("simulated read failure");
            }
        };
        LineIterator iterator = new LineIterator(brokenReader);

        assertThrows(UncheckedIOException.class, iterator::hasNext);
        assertThrows(UncheckedIOException.class, iterator::hasNext);
    }

    @Test
    void closeCancelsFurtherTraversal() throws IOException {
        LineIterator iterator = new LineIterator(
                new BufferedReader(new StringReader("A\nB"))
        );

        iterator.close();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        iterator.close();
    }
}
```

Kiểm thử `repeatedHasNextDoesNotReadPastBufferedLine` dùng bộ đếm để xác nhận một lần đọc trước được cache. Kiểm thử lỗi dùng reader giả lập để bảo đảm lỗi đọc không bị chuyển thành EOF. Các kiểm thử đóng xác nhận hành vi sau hủy theo hợp đồng của ví dụ.

## Checklist trước khi công bố một lazy iterator

Trước khi đưa iterator vào sử dụng, hãy xác định:

1. Công việc nào diễn ra khi tạo iterator, khi gọi `hasNext()` và khi gọi `next()`?
2. `hasNext()` có thể được gọi nhiều lần mà không đọc trùng hoặc bỏ qua dữ liệu không?
3. Lỗi nguồn được ném ra ở đâu và dùng kiểu ngoại lệ nào?
4. Lỗi có được phân biệt với EOF và cancellation không?
5. Iterator có giữ tài nguyên không; ai có trách nhiệm đóng?
6. Điều gì xảy ra khi client `break`, ném ngoại lệ hoặc hủy từ luồng khác?
7. Retry có giới hạn và chỉ áp dụng cho lỗi tạm thời không?
8. Tác dụng phụ có nằm ngoài `hasNext()` và các bước biến đổi không thuần không?
9. Có idempotency key, transaction hoặc checkpoint nếu xử lý có thể chạy lại không?
10. Các trạng thái EOF, FAILED, CLOSED và các trường hợp biên đã được kiểm thử chưa?

## Kết luận

Lazy iterator trì hoãn việc đọc và biến đổi đến khi client yêu cầu, vì vậy lỗi có thể xuất hiện trong `hasNext()` hoặc `next()` thay vì lúc tạo iterator. Hãy cache phần tử đọc trước để `hasNext()` gọi lặp không làm mất dữ liệu; phân biệt EOF, lỗi và hủy; chọn chính sách fail-fast, skip, collect hoặc retry có giới hạn. Nếu iterator giữ tài nguyên, cung cấp cơ chế đóng rõ ràng và dùng try-with-resources khi có thể dừng sớm. Đặt tác dụng phụ ở tầng xử lý, giữ record hiện tại khi retry và dùng idempotency/checkpoint khi cần tránh xử lý trùng. Iterator bảo đảm thứ tự lấy phần tử; nó không tự cung cấp exactly-once cho tác dụng phụ bên ngoài.
