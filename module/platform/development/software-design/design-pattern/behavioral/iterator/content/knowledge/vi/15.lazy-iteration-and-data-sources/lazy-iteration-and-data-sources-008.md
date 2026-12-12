# Dừng sớm và trách nhiệm giải phóng tài nguyên của mã sử dụng

Iterator cho phép mã sử dụng lấy từng phần tử khi cần. Với duyệt lười, phần tử tiếp theo có thể được đọc từ tệp, cơ sở dữ liệu, mạng hoặc một nguồn dữ liệu phân trang chỉ khi `hasNext()` và `next()` được gọi. Cách làm này tiết kiệm bộ nhớ và tránh đọc dữ liệu không cần thiết, nhưng nó cũng có nghĩa là một lượt duyệt có thể đang giữ tài nguyên bên ngoài trong khi mã sử dụng xử lý từng phần tử.

Một vòng lặp có thể kết thúc trước khi nguồn cạn: người dùng tìm thấy kết quả đầu tiên, gặp điều kiện dừng, trả về khỏi phương thức hoặc phát sinh ngoại lệ. Khi đó, tài nguyên vẫn cần được đóng. Mã sử dụng phải biết ai sở hữu tài nguyên, API nào cung cấp thao tác đóng và phạm vi nào bảo đảm thao tác đó luôn được gọi.

Trong mẫu Iterator của Java, `Iterator` và `Iterable` không mở rộng `AutoCloseable`. Vì vậy, `break` khỏi vòng lặp hoặc kết thúc vòng `for-each` không tự động đóng một iterator có giữ tài nguyên. Bài học này trình bày cách xử lý dừng sớm, cách dùng `try-with-resources`, và cách thiết kế hợp đồng vòng đời rõ ràng cho nguồn dữ liệu lười.

## 1. Dừng duyệt không đồng nghĩa với đóng nguồn

Xét một iterator đọc bản ghi từ tệp hoặc cơ sở dữ liệu. Mỗi lần gọi `next()` có thể lấy thêm một bản ghi, còn iterator nguồn giữ một `Reader`, `ResultSet`, cursor hoặc kết nối đang mở. Mã sử dụng chỉ cần tìm bản ghi đầu tiên thỏa điều kiện:

```java
while (iterator.hasNext()) {
    Record record = iterator.next();
    if (record.matches(criteria)) {
        process(record);
        break;
    }
}
```

`break` chỉ kết thúc vòng lặp. Nó không gọi một phương thức `close()` trên `iterator`, vì kiểu `Iterator` không định nghĩa phương thức đó. Các cách kết thúc khác cũng có cùng vấn đề nếu không có cơ chế quản lý tài nguyên riêng:

- `return` rời khỏi phương thức khi vẫn còn phần tử chưa đọc.
- Một ngoại lệ xảy ra trong `hasNext()`, `next()` hoặc phần xử lý phần tử.
- Người dùng chỉ tiêu thụ một số phần tử đầu tiên rồi bỏ lượt duyệt.
- Một nhánh điều kiện bỏ qua iterator trước khi nguồn cạn.

Nếu chờ đến khi nguồn hết mới đóng, một lượt duyệt dừng sớm có thể giữ file descriptor, cursor, kết nối hoặc bộ đệm lâu hơn cần thiết. Nếu mã sử dụng quên giải phóng tài nguyên, những lượt duyệt sau có thể không mở được thêm tài nguyên hoặc hệ thống có thể giữ kết nối không cần thiết.

Hãy phân biệt ba sự kiện:

1. **Dừng tiêu thụ:** mã sử dụng không yêu cầu thêm phần tử.
2. **Cạn nguồn:** iterator đã xác định không còn phần tử để trả về.
3. **Đóng tài nguyên:** tài nguyên bên ngoài được giải phóng theo hợp đồng của API.

Ba sự kiện có thể xảy ra cùng lúc khi duyệt hết một nguồn tự đóng, nhưng không được mặc định chúng luôn đồng thời. Đặc biệt, dừng tiêu thụ sớm không chứng minh rằng nguồn đã cạn hoặc tài nguyên đã được đóng.

## 2. Xác định rõ quyền sở hữu tài nguyên

Trước khi viết vòng lặp, hãy xác định bên nào chịu trách nhiệm đóng tài nguyên. Một quy tắc dễ áp dụng là: bên mở hoặc nhận quyền sở hữu tài nguyên phải bảo đảm tài nguyên được đóng; nếu một phương thức chuyển quyền sở hữu cho bên gọi, hợp đồng phải nói rõ điều đó.

| Cách API cung cấp dữ liệu | Trách nhiệm thường thuộc về |
|---|---|
| Phương thức mở và tự tiêu thụ nguồn hoàn toàn bên trong | Phương thức đó |
| Phương thức trả về một `Stream` hoặc iterator có thể đóng | Bên gọi nhận quyền sở hữu và phải đóng |
| Phương thức nhận một `Stream` do bên gọi tạo | Thông thường bên gọi vẫn sở hữu stream; hợp đồng cần nói rõ nếu phương thức nhận quyền sở hữu |
| Iterator duyệt một collection trong bộ nhớ, không giữ tài nguyên bên ngoài | Thường không cần thao tác đóng |

Không nên buộc người dùng suy đoán quyền sở hữu từ tên phương thức hoặc từ việc dữ liệu được đọc lười. Tài liệu API cần trả lời các câu hỏi: tài nguyên nào được mở, ai phải đóng, đóng bằng phương thức nào, có tự đóng khi cạn nguồn không, và gọi đóng nhiều lần có an toàn không.

Nếu API trả về một iterator thông thường nhưng iterator đó âm thầm giữ file hoặc kết nối, người dùng không có cách chuẩn để giải phóng tài nguyên. Khi thiết kế nguồn dữ liệu như vậy, nên biểu diễn khả năng đóng ngay trong kiểu trả về hoặc trả về một đối tượng quản lý phạm vi sử dụng.

## 3. Dùng `AutoCloseable` cho iterator có tài nguyên

Java cung cấp `AutoCloseable` để biểu diễn đối tượng có thể được đóng. Có thể định nghĩa một hợp đồng riêng cho iterator cần giải phóng tài nguyên:

```java
import java.io.IOException;
import java.util.Iterator;

public interface CloseableIterator<T>
        extends Iterator<T>, AutoCloseable {
    @Override
    void close() throws IOException;
}
```

`CloseableIterator` vẫn giữ cách duyệt tuần tự quen thuộc của `Iterator`, đồng thời công bố rõ rằng người dùng có trách nhiệm gọi `close()`. Kiểu trả về cho phép dùng `try-with-resources`:

```java
try (CloseableIterator<Record> records = repository.openRecords()) {
    while (records.hasNext()) {
        Record record = records.next();
        if (record.matches(criteria)) {
            process(record);
            break;
        }
    }
}
```

Khi luồng điều khiển rời khỏi khối `try`, Java gọi `close()` kể cả khi vòng lặp kết thúc bằng `break`, phương thức `return` hoặc một ngoại lệ. Đây là điểm quan trọng: phạm vi `try` bao quanh toàn bộ thời gian mã sử dụng có thể đọc iterator.

Ví dụ triển khai sau minh họa cách đóng tài nguyên nền đúng một lần. `source` đại diện cho iterator đọc lười từ nguồn; chi tiết ánh xạ dữ liệu tùy thuộc loại nguồn:

```java
import java.io.IOException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ResourceIterator<T> implements CloseableIterator<T> {
    private final Iterator<T> source;
    private final AutoCloseable resource;
    private boolean closed;

    public ResourceIterator(Iterator<T> source, AutoCloseable resource) {
        this.source = Objects.requireNonNull(source, "source");
        this.resource = Objects.requireNonNull(resource, "resource");
    }

    @Override
    public boolean hasNext() {
        return !closed && source.hasNext();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return source.next();
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        closed = true;
        try {
            resource.close();
        } catch (IOException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new IOException("Could not close the iterator resource", exception);
        }
    }
}
```

Ví dụ này tập trung vào trạng thái đóng và việc chuyển tiếp iterator; trong một triển khai thực tế, lớp sở hữu nguồn phải bảo đảm `source` không tiếp tục truy cập tài nguyên sau khi đóng. Nếu `hasNext()` hoặc `next()` có thể phát sinh lỗi đọc, cần quy định cách truyền lỗi, thường là dùng `UncheckedIOException` khi không thể thêm checked exception vào chữ ký của `Iterator`.

`close()` được thiết kế idempotent: gọi một lần hay nhiều lần cũng chỉ đóng tài nguyên nền một lần. Tính chất này hữu ích khi nhiều nhánh điều khiển có thể cùng muốn dọn dẹp. Tuy vậy, hợp đồng vẫn cần xác định rõ trạng thái của `hasNext()` và `next()` sau khi đóng; ví dụ trên xem iterator đã đóng như iterator không còn phần tử.

Không nên thêm `close()` vào một iterator chỉ bọc collection trong bộ nhớ nếu không có tài nguyên nào cần giải phóng. Kiểu đóng được hữu ích khi nó thể hiện trách nhiệm thực sự và giúp người dùng thấy rõ vòng đời.

## 4. Dùng `Stream` lười mà vẫn đóng đúng lúc

Java Stream là một ví dụ quan trọng của nguồn dữ liệu lười có vòng đời tài nguyên. `Stream<T>` mở rộng `AutoCloseable`. Các thao tác trung gian như `filter()` và các thao tác kết thúc có dừng sớm như `findFirst()` có thể chỉ xử lý một phần nguồn. Tuy nhiên, kết thúc thao tác duyệt không tự động gọi `close()` trên stream.

Với `Files.lines()`, stream đọc nội dung tệp lười và cần được đóng để giải phóng tài nguyên tệp. Hãy giữ stream trong `try-with-resources`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

Path path = Path.of("server.log");

try (Stream<String> lines = Files.lines(path)) {
    Optional<String> firstError = lines
            .filter(line -> line.contains("ERROR"))
            .findFirst();

    firstError.ifPresent(System.out::println);
}
```

`findFirst()` dừng khi tìm thấy kết quả đầu tiên. Sau đó, khi khối `try` kết thúc, `Stream.close()` được gọi và tài nguyên đọc tệp được giải phóng. Nếu không tìm thấy dòng phù hợp, stream cũng được đóng khi khối kết thúc.

Có thể lấy iterator từ stream, nhưng phải giữ stream sở hữu nó trong phạm vi `try`:

```java
try (Stream<String> lines = Files.lines(path)) {
    Iterator<String> iterator = lines.iterator();

    while (iterator.hasNext()) {
        String line = iterator.next();
        if (line.contains("FATAL")) {
            report(line);
            break;
        }
    }
}
```

`iterator` ở đây không tự đóng stream. Stream vẫn được đóng bởi `try-with-resources`. Tránh lấy iterator rồi bỏ mất tham chiếu đến stream gốc, vì người dùng iterator không còn giữ được đối tượng cung cấp thao tác đóng.

Các handler đăng ký qua `Stream.onClose()` cũng chỉ chạy khi stream được đóng. Một thao tác kết thúc như `count()`, `findFirst()` hoặc `forEach()` không thay thế cho việc đóng stream. Vì vậy, với stream sở hữu tài nguyên, hãy đặt toàn bộ pipeline và thao tác tiêu thụ trong phạm vi quản lý tài nguyên.

## 5. Những điều `for-each` và `break` không làm

Cú pháp `for-each` tiện lợi vì nó sử dụng `Iterable` để lấy iterator và gọi `hasNext()`/`next()`:

```java
for (Record record : records) {
    if (record.matches(criteria)) {
        process(record);
        break;
    }
}
```

Nhưng `Iterable` không mở rộng `AutoCloseable`, và cú pháp `for-each` không có quy tắc tự động gọi `close()` trên iterator. Ngay cả khi đối tượng iterator thực tế có phương thức `close()`, vòng lặp vẫn không tự gọi phương thức đó. Nếu `records` mở tài nguyên khi tạo iterator, người dùng cần một API quản lý vòng đời rõ ràng hoặc dùng iterator có thể đóng trong `try-with-resources`.

Tương tự, các thao tác dừng sớm trong Stream chỉ kiểm soát số phần tử được tiêu thụ. Chúng không thay thế trách nhiệm đóng stream. Hãy ghi nhớ hai câu hỏi riêng biệt khi đọc mã: “Khi nào dừng lấy phần tử?” và “Ở đâu tài nguyên được đóng?”.

## 6. Xử lý ngoại lệ trong quá trình đóng

`try-with-resources` còn giúp xử lý trường hợp cả phần thân và thao tác đóng đều phát sinh ngoại lệ. Nếu phần thân `try` ném ngoại lệ rồi `close()` cũng thất bại, ngoại lệ từ phần thân được giữ làm ngoại lệ chính; lỗi khi đóng được gắn vào dưới dạng suppressed exception. Nếu phần thân kết thúc bình thường nhưng `close()` thất bại, lỗi đóng được truyền ra cho người gọi.

Ví dụ:

```java
try (CloseableIterator<Record> records = repository.openRecords()) {
    while (records.hasNext()) {
        Record record = records.next();
        process(record); // Có thể ném ngoại lệ.
        if (shouldStop(record)) {
            break;
        }
    }
} catch (IOException exception) {
    logReadOrCloseFailure(exception);
    throw exception;
}
```

Không nên nuốt ngoại lệ đóng một cách âm thầm. Lỗi này có thể cho biết file descriptor, cursor hoặc kết nối chưa được giải phóng như mong đợi. Nếu cần xử lý riêng suppressed exception để chẩn đoán, có thể đọc `getSuppressed()` trên ngoại lệ chính.

Khi không thể dùng `AutoCloseable`, có thể dùng `try/finally` để bảo đảm dọn dẹp. Tuy nhiên, cần cẩn thận để lỗi trong `finally` không che mất lỗi ban đầu. Với API hỗ trợ `AutoCloseable`, `try-with-resources` thường là lựa chọn rõ ràng và an toàn hơn.

## 7. Thiết kế API và hợp đồng vòng đời

Một API cung cấp dữ liệu lười nên làm rõ các điểm sau trong tài liệu:

| Nội dung hợp đồng | Câu hỏi cần trả lời |
|---|---|
| Quyền sở hữu | Bên gọi có nhận quyền sở hữu tài nguyên hay chỉ mượn dữ liệu? |
| Thời điểm mở | Tài nguyên được mở khi gọi phương thức, khi lấy iterator hay ở lần đọc đầu tiên? |
| Thời điểm đóng | Có tự đóng khi cạn nguồn không? Người dùng có phải đóng khi dừng sớm không? |
| Cách đóng | Gọi `close()` trên iterator, stream hay một đối tượng quản lý khác? |
| Gọi đóng lặp lại | `close()` có idempotent không? |
| Trạng thái sau đóng | `hasNext()` trả `false`, hay các thao tác tiếp theo ném ngoại lệ? |
| Lỗi | Lỗi đọc và lỗi đóng được truyền ra dưới dạng checked hay unchecked exception? |
| Nhiều lượt duyệt | Mỗi iterator có tài nguyên riêng hay chia sẻ tài nguyên? |

Một số nguyên tắc giúp API dễ sử dụng:

- Dùng kiểu trả về thể hiện khả năng đóng nếu iterator giữ tài nguyên bên ngoài.
- Tạo ranh giới sở hữu dễ nhận biết, chẳng hạn `openIterator()` trả về `CloseableIterator` hoặc `openStream()` trả về `Stream`.
- Để bên gọi đóng tài nguyên trong cùng phạm vi mà họ tiêu thụ dữ liệu.
- Làm cho `close()` an toàn khi gọi lặp lại và giải phóng tất cả tài nguyên mà đối tượng sở hữu.
- Không phụ thuộc vào garbage collector để đóng file, socket hoặc kết nối. Thời điểm thu gom không xác định và không phải hợp đồng vòng đời.
- Tránh trả về iterator đã tách khỏi đối tượng sở hữu tài nguyên nếu người gọi không có cách truy cập đối tượng đó để đóng.
- Nếu một phương thức tự tiêu thụ nguồn hoàn toàn, phương thức nên tự quản lý việc đóng thay vì đẩy trách nhiệm khó thấy sang bên gọi.

Với nguồn lồng nhau, dùng nhiều tài nguyên trong cùng câu lệnh `try-with-resources`. Java đóng chúng theo thứ tự ngược với thứ tự khai báo. Ví dụ, nếu một câu lệnh mở kết nối, câu lệnh rồi tập kết quả, tài nguyên tập kết quả được đóng trước, tiếp theo là câu lệnh và cuối cùng là kết nối. Điều này giúp giữ đúng thứ tự phụ thuộc giữa các tài nguyên.

## 8. Kiểm thử dừng sớm và giải phóng tài nguyên

Kiểm thử một iterator tài nguyên cần xác minh cả kết quả duyệt lẫn vòng đời. Có thể dùng một tài nguyên giả có bộ đếm `closeCount` để kiểm tra số lần đóng mà không cần mở tệp hoặc kết nối thật.

| Kịch bản | Điều cần xác minh |
|---|---|
| Duyệt hết nguồn | Tài nguyên được đóng theo hợp đồng đã công bố |
| Dừng bằng `break` | `close()` vẫn được gọi khi ra khỏi `try-with-resources` |
| `return` khỏi phương thức | Tài nguyên được đóng trước khi phương thức trả về |
| Xử lý phần tử ném ngoại lệ | Tài nguyên vẫn được đóng và ngoại lệ gốc được giữ lại |
| `hasNext()` hoặc `next()` ném lỗi | Khối quản lý tài nguyên vẫn đóng đối tượng |
| Gọi `close()` nhiều lần | Tài nguyên nền không bị đóng lặp ngoài ý muốn |
| Đóng tài nguyên phát sinh lỗi | Lỗi đóng được truyền ra hoặc ghi nhận theo hợp đồng |
| Nguồn rỗng | Không rò rỉ tài nguyên dù không có phần tử nào được trả về |
| Lấy iterator từ stream rồi dừng sớm | Stream sở hữu iterator vẫn được đóng |
| Duyệt nhiều iterator | Mỗi iterator đóng đúng tài nguyên mà nó sở hữu |

Một kiểm thử quan trọng là dừng ngay ở phần tử đầu tiên rồi xác nhận tài nguyên đã đóng sau khi khối `try` kết thúc. Kiểm thử này phát hiện lỗi mà bài kiểm thử chỉ duyệt hết nguồn thường bỏ qua. Cũng nên kiểm tra trường hợp ngoại lệ trong phần xử lý để chắc chắn thao tác dọn dẹp không phụ thuộc vào việc vòng lặp hoàn tất bình thường.

## 9. Quy trình sử dụng an toàn

Khi làm việc với một nguồn dữ liệu lười, hãy thực hiện theo trình tự sau:

1. Kiểm tra kiểu trả về và tài liệu để biết nguồn có giữ tài nguyên bên ngoài hay không.
2. Xác định rõ bên gọi có sở hữu tài nguyên và phải đóng nó hay không.
3. Nếu đối tượng hỗ trợ `AutoCloseable`, khai báo nó trong `try-with-resources` trước khi bắt đầu duyệt.
4. Duyệt và dừng sớm theo điều kiện nghiệp vụ; để phạm vi `try` chịu trách nhiệm đóng dù kết thúc bằng `break`, `return` hay ngoại lệ.
5. Xử lý lỗi đọc và lỗi đóng theo hợp đồng, giữ lại thông tin về suppressed exception khi cần.
6. Kiểm thử đường đi dừng sớm, đường đi lỗi và đường đi duyệt hết bằng một tài nguyên có thể quan sát số lần đóng.

Iterator giúp mã sử dụng không phụ thuộc vào cấu trúc lưu trữ và cho phép đọc dữ liệu theo nhu cầu. Khi nguồn dữ liệu giữ tài nguyên bên ngoài, tính lười cũng kéo dài vòng đời của tài nguyên qua nhiều lần gọi. Mã sử dụng cần kết hợp điều kiện dừng với một phạm vi quản lý tài nguyên rõ ràng để mọi lượt duyệt đều kết thúc sạch sẽ, kể cả khi chỉ lấy một phần tử hoặc gặp lỗi giữa chừng.
