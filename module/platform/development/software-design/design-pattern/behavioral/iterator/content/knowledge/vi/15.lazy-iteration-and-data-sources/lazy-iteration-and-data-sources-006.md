# Quản lý vòng đời tài nguyên vì Iterator không có hợp đồng đóng tài nguyên

`Iterator<E>` chỉ định nghĩa cách duyệt phần tử qua `hasNext()`, `next()` và thao tác xóa tùy chọn `remove()`. Giao diện này không kế thừa `AutoCloseable` và không có phương thức `close()`. Vì vậy, khi iterator đọc dữ liệu từ một nguồn cần giải phóng tài nguyên như file, socket, cursor cơ sở dữ liệu hoặc stream I/O, việc duyệt hết hay dừng giữa chừng không tự động đóng nguồn.

Đây là điểm quan trọng khi kết hợp Iterator với duyệt lười và nguồn dữ liệu thực tế. Iterator có thể chỉ đọc từng phần tử khi client yêu cầu, trong khi tài nguyên nền vẫn cần được đóng đúng lúc. Bài học này trình bày cách xác định quyền sở hữu tài nguyên, dùng try-with-resources, thiết kế `CloseableIterator` khi API cần biểu diễn vòng đời, và xử lý dừng sớm hoặc ngoại lệ.

## 1. Iterator không đồng nghĩa với tài nguyên có thể đóng

Hợp đồng chuẩn của `Iterator<E>` tập trung vào việc lấy phần tử tiếp theo:

- `hasNext()` kiểm tra còn phần tử hay không.
- `next()` trả về phần tử kế tiếp hoặc ném `NoSuchElementException` khi đã hết.
- `remove()` là thao tác tùy chọn trên phần tử vừa được trả về.

Không có phương thức nào trong giao diện này thông báo rằng client đã dùng xong nguồn dữ liệu. Một iterator trên `ArrayList` thường không sở hữu tài nguyên bên ngoài nên không cần đóng. Ngược lại, iterator bọc một `BufferedReader` hoặc `ResultSet` có thể phụ thuộc vào tài nguyên cần được giải phóng.

Ví dụ nguy hiểm:

~~~java
Iterator<String> lines =
    Files.lines(path, StandardCharsets.UTF_8).iterator();

while (lines.hasNext()) {
    System.out.println(lines.next());
}
~~~

`Files.lines()` trả về một `Stream<String>` lazy và stream này giữ tài nguyên file mở. Đoạn mã chỉ giữ iterator; tham chiếu đến stream sở hữu tài nguyên đã bị bỏ đi. Khi vòng lặp kết thúc, `Iterator` không có cách gọi `close()` trên stream. File handle có thể tiếp tục mở cho đến khi tài nguyên được đóng bằng cách khác.

Cần giữ lại đối tượng sở hữu tài nguyên và đóng nó một cách xác định. Đừng giả định rằng iterator tự đóng khi `hasNext()` trả `false` hoặc khi client không còn tham chiếu đến nó.

## 2. Xác định ai sở hữu tài nguyên

Trước khi thiết kế iterator, hãy xác định rõ ai mở và ai có trách nhiệm đóng tài nguyên. Có hai mô hình thường gặp:

| Mô hình | Trách nhiệm | Ví dụ |
|---|---|---|
| Caller sở hữu tài nguyên | Caller mở, tạo iterator để đọc và đóng tài nguyên trong cùng phạm vi | Caller mở `Stream`, lấy iterator của stream rồi dùng try-with-resources cho stream |
| Iterator sở hữu tài nguyên | Factory mở tài nguyên và chuyển quyền sở hữu cho một đối tượng iterator có thể đóng | `openLines(path)` trả về `CloseableIterator<String>` |

Quy tắc quan trọng: mỗi tài nguyên cần có một chủ sở hữu rõ ràng chịu trách nhiệm đóng. Nếu iterator chỉ mượn tài nguyên do caller quản lý, iterator không nên tự ý đóng tài nguyên đó. Nếu factory trả về iterator sở hữu tài nguyên, caller phải biết và thực hiện `close()`.

Một API chỉ trả về `Iterator<E>` nhưng âm thầm mở file hoặc socket tạo ra hợp đồng không đầy đủ. Client không biết cần đóng gì, khi nào đóng và ai chịu trách nhiệm giải phóng.

## 3. Dùng try-with-resources khi caller sở hữu Stream

`Stream<T>` của Java kế thừa `AutoCloseable`. Khi dùng stream làm nguồn cho iterator, caller có thể giữ stream trong try-with-resources và chỉ lấy iterator bên trong phạm vi đó:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.stream.Stream;

public class ReadLines {
    public static void printLines(Path path) throws IOException {
        try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {

            Iterator<String> iterator = lines.iterator();

            while (iterator.hasNext()) {
                String line = iterator.next();
                System.out.println(line);
            }
        }
    }
}
~~~

Khi thoát khỏi khối `try`, stream được đóng dù vòng lặp kết thúc bình thường hay có ngoại lệ. Iterator chỉ được sử dụng trong phạm vi mà stream còn mở.

Cách này cũng xử lý trường hợp dừng sớm:

~~~java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {

    Iterator<String> iterator = lines.iterator();

    while (iterator.hasNext()) {
        String line = iterator.next();

        if (line.startsWith("ERROR")) {
            break;
        }

        process(line);
    }
}
~~~

Lệnh `break` chỉ thoát khỏi vòng lặp, không đóng stream. Nhưng vì vòng lặp nằm trong try-with-resources, stream vẫn được đóng khi khối try kết thúc. Tương tự, `return` bên trong khối try cũng kích hoạt quá trình đóng.

Không nên viết `Files.lines(path).iterator()` rồi truyền iterator đi nơi khác mà bỏ mất stream. Nếu cần chuyển quyền sở hữu sang một API khác, API đó phải giữ và đóng stream hoặc trả về một handle có thể đóng.

## 4. Tạo CloseableIterator khi iterator sở hữu nguồn

Nếu API cần trả về một iterator đồng thời quản lý tài nguyên, có thể định nghĩa giao diện riêng mở rộng cả `Iterator<E>` và `AutoCloseable`:

~~~java
import java.io.IOException;
import java.util.Iterator;

public interface CloseableIterator<E>
        extends Iterator<E>, AutoCloseable {

    @Override
    void close() throws IOException;
}
~~~

Đây là giao diện do ứng dụng định nghĩa, không phải giao diện chuẩn của Java Collections Framework. Nó bổ sung cam kết rằng caller có thể đóng iterator và tài nguyên mà iterator sở hữu.

Một adapter bọc stream có thể được triển khai như sau:

~~~java
import java.io.IOException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.stream.Stream;

public final class StreamBackedIterator<E>
        implements CloseableIterator<E> {

    private final Stream<E> stream;
    private final Iterator<E> delegate;
    private boolean closed;

    public StreamBackedIterator(Stream<E> stream) {
        this.stream = Objects.requireNonNull(stream, "stream");
        this.delegate = stream.iterator();
    }

    @Override
    public boolean hasNext() {
        return !closed && delegate.hasNext();
    }

    @Override
    public E next() {
        if (closed) {
            throw new NoSuchElementException(
                "Iterator đã được đóng."
            );
        }

        return delegate.next();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "StreamBackedIterator chỉ hỗ trợ đọc."
        );
    }

    @Override
    public void close() throws IOException {
        if (!closed) {
            closed = true;
            stream.close();
        }
    }
}
~~~

Một số điểm cần chú ý:

1. Adapter giữ cả stream và iterator do stream cung cấp. Stream là tài nguyên được sở hữu; iterator chỉ là giao diện duyệt.
2. Constructor nhận quyền sở hữu stream. Sau khi chuyển stream vào adapter, caller không nên tiếp tục sử dụng stream độc lập.
3. `close()` có thể gọi nhiều lần mà không đóng lặp. Cờ `closed` làm thao tác đóng có tính idempotent.
4. `hasNext()` sau khi đóng trả về `false`; `next()` sau khi đóng ném `NoSuchElementException`.
5. `remove()` được công bố là không hỗ trợ.
6. Adapter không tự đóng khi nguồn hết. Caller vẫn phải gọi `close()`, thường bằng try-with-resources.

Phương thức `Stream.close()` không khai báo checked exception, nhưng giao diện `CloseableIterator` cho phép các implementation khác đóng tài nguyên có thể ném `IOException`. Adapter này có thể khai báo hẹp hơn hoặc giữ nguyên chữ ký giao diện.

## 5. Factory mở nguồn và chuyển quyền sở hữu

Factory giúp client không cần biết chi tiết cách tạo stream:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public final class LineIterators {
    private LineIterators() {
    }

    public static CloseableIterator<String> openLines(Path path)
            throws IOException {

        Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8);

        return new StreamBackedIterator<>(lines);
    }
}
~~~

Client sử dụng:

~~~java
Path path = Path.of("application.log");

try (CloseableIterator<String> lines =
         LineIterators.openLines(path)) {

    while (lines.hasNext()) {
        String line = lines.next();

        if (line.contains("FATAL")) {
            System.out.println(line);
            break;
        }
    }
}
~~~

Ở đây, factory mở file và trao quyền sở hữu stream cho `StreamBackedIterator`. Caller nhận một đối tượng vừa duyệt được vừa đóng được. Dù client dừng ở dòng đầu tiên chứa `FATAL`, khối try vẫn đóng iterator và stream.

Ví dụ dùng `Path.of()` yêu cầu Java 11. Với Java 8, có thể thay bằng `Paths.get("application.log")`.

Một factory tốt phải làm rõ liệu tài nguyên đã được mở khi factory trả về hay chỉ mở ở lần gọi đầu tiên. Với ví dụ trên, `Files.lines()` mở nguồn và trả về stream lazy; việc đọc nội dung diễn ra khi iterator được tiêu thụ. Tài nguyên đã cần được quản lý ngay từ lúc stream được tạo.

## 6. Đóng tài nguyên khi iterator hết dữ liệu hay chỉ khi caller đóng?

Có hai chính sách thường gặp:

- **Caller đóng tường minh:** iterator giữ tài nguyên cho đến khi caller gọi `close()`, kể cả khi đã hết dữ liệu.
- **Tự đóng khi cạn nguồn:** iterator đóng tài nguyên ngay khi xác nhận không còn phần tử, nhưng caller vẫn cần đóng trong khối finally hoặc try-with-resources để xử lý trường hợp dừng sớm.

Không có chính sách nào phù hợp cho mọi nguồn. Tự đóng khi cạn có thể tiết kiệm tài nguyên, nhưng `hasNext()` không được khai báo checked exception. Nếu thao tác đóng có thể ném `IOException`, implementation phải quyết định cách chuyển đổi hoặc lưu lỗi đó. Caller đóng tường minh thường đơn giản hơn vì việc giải phóng xảy ra ở một điểm dễ kiểm soát.

Với `StreamBackedIterator` ở trên, chính sách là caller đóng tường minh. Vì vậy:

~~~java
try (CloseableIterator<String> iterator =
         LineIterators.openLines(path)) {

    while (iterator.hasNext()) {
        consume(iterator.next());
    }
}
~~~

Ngay cả khi vòng lặp đọc hết nguồn, try-with-resources vẫn gọi `close()`. Không cần dựa vào `hasNext()` để đóng tài nguyên.

Nếu muốn tự đóng khi hết nguồn, hãy đặc tả rõ hành vi của `hasNext()`, `next()` và `close()`; kiểm thử cả trường hợp hết bình thường, dừng sớm và lỗi đọc. Không để caller phải đoán liệu iterator đã tự đóng hay chưa.

## 7. Dừng sớm, return và ngoại lệ

Một iterator lazy có thể giữ file descriptor, socket hoặc cursor trong thời gian client xử lý dữ liệu. Những luồng điều khiển sau đều phải được tính đến:

| Tình huống | Nguy cơ nếu không có quản lý vòng đời | Cách bảo đảm đóng |
|---|---|---|
| Duyệt hết nguồn | Tài nguyên vẫn mở nếu iterator không tự đóng | try-with-resources |
| `break` khỏi vòng lặp | Không gọi thêm `hasNext()`, nguồn có thể chưa cạn | try-with-resources bên ngoài vòng lặp |
| `return` sớm | Phần code sau vòng lặp không chạy | return bên trong khối try |
| Predicate hoặc xử lý phần tử ném lỗi | Luồng duyệt dừng đột ngột | try-with-resources tự đóng |
| Đọc nguồn gặp lỗi I/O | Tài nguyên có thể còn mở | Đóng trong try-with-resources |
| Caller quên gọi close | Rò rỉ file handle hoặc connection | Dùng API trả về AutoCloseable và đặt ngay trong try-with-resources |

Ví dụ bảo đảm đóng khi xử lý ném ngoại lệ:

~~~java
try (CloseableIterator<String> iterator =
         LineIterators.openLines(path)) {

    while (iterator.hasNext()) {
        String line = iterator.next();
        process(line); // Có thể ném RuntimeException.
    }
}
~~~

Nếu `process()` ném ngoại lệ, Java vẫn gọi `close()` trước khi truyền ngoại lệ ra ngoài. Nếu quá trình đóng cũng ném ngoại lệ, try-with-resources giữ ngoại lệ chính và đưa lỗi đóng vào danh sách suppressed exceptions. Điều này tốt hơn việc tự viết nhiều nhánh try/catch/finally dễ làm mất lỗi ban đầu.

## 8. Nguồn dữ liệu JDBC và quyền sở hữu lồng nhau

Một truy vấn JDBC thường liên quan đến nhiều tài nguyên có vòng đời phụ thuộc nhau:

- `Connection` đại diện kết nối tới cơ sở dữ liệu.
- `PreparedStatement` thực thi câu truy vấn trên connection.
- `ResultSet` giữ cursor kết quả để đọc từng hàng.

Nếu một iterator bọc `ResultSet`, cần xác định iterator sở hữu toàn bộ chuỗi tài nguyên hay chỉ mượn `ResultSet`. Không để hai đối tượng cùng nhận quyền sở hữu mơ hồ.

Một lựa chọn đơn giản là caller sở hữu cả ba tài nguyên trong cùng khối try-with-resources, còn iterator chỉ mượn `ResultSet`:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT id, name FROM customers ORDER BY id");
     ResultSet resultSet = statement.executeQuery()) {

    Iterator<Customer> customers =
        new ResultSetCustomerIterator(resultSet);

    while (customers.hasNext()) {
        Customer customer = customers.next();
        process(customer);
    }
}
~~~

Trong thiết kế này, `ResultSetCustomerIterator` không đóng result set. Caller sở hữu connection, statement và result set; try-with-resources đóng chúng theo thứ tự ngược với thứ tự khai báo. Khi vòng lặp dừng sớm hoặc ném ngoại lệ, các tài nguyên vẫn được giải phóng.

Nếu API trả iterator ra ngoài phạm vi của khối try, result set sẽ bị đóng trước khi client dùng xong. Vì vậy, iterator không được thoát khỏi phạm vi sống của tài nguyên mà nó đang mượn.

Nếu muốn trả về một cursor JDBC có thể đóng, hãy tạo một kiểu handle sở hữu rõ ràng các tài nguyên cần thiết, ví dụ `CustomerCursor implements Iterator<Customer>, AutoCloseable`. Khi đó, `close()` cần đóng result set và statement theo thứ tự phù hợp; connection chỉ được đóng nếu cursor thực sự sở hữu connection đó.

## 9. Không để wrapper làm mất quyền đóng

Các iterator wrapper thường được xếp thành chuỗi: lọc, ánh xạ, giới hạn số phần tử hoặc ghi log. Nếu wrapper bọc một nguồn có thể đóng nhưng chỉ công bố `Iterator<E>`, quyền đóng có thể bị mất trên đường truyền.

Ví dụ về chuỗi wrapper:

~~~text
File Stream
    |
    v
Source Iterator
    |
    v
Filtering Iterator
    |
    v
Mapping Iterator
    |
    v
Client
~~~

Nếu iterator lọc hoặc ánh xạ sở hữu wrapper bên ngoài nhưng không giữ đường dẫn đến tài nguyên gốc, client không thể đóng file stream. Có hai hướng thiết kế:

1. Giữ tài nguyên ở scope bên ngoài: caller quản lý stream và các iterator wrapper chỉ mượn iterator nguồn.
2. Truyền quyền sở hữu qua toàn bộ chuỗi: mỗi wrapper có thể đóng và khi đóng phải chuyển tiếp đến nguồn mà nó sở hữu.

Không nên tự động đóng iterator nguồn nếu wrapper chỉ mượn nó. Một nguồn có thể được dùng ở nơi khác hoặc do caller quản lý. Quyền sở hữu cần được ghi rõ trong constructor, factory và tài liệu API.

Nếu thiết kế một họ wrapper đóng được, hãy thống nhất hành vi: đóng wrapper có đóng nguồn không, đóng nhiều lần có an toàn không, thao tác sau đóng trả kết quả gì và lỗi đóng được truyền ra sao.

## 10. Phân biệt Iterator, Stream và Spliterator về vòng đời

| API | Có thể duyệt lazy? | Có hợp đồng đóng? | Ghi chú |
|---|---|---|---|
| `Iterator<E>` | Có thể | Không | Chỉ mô tả duyệt phần tử |
| `Iterable<E>` | Có thể | Không | Cung cấp iterator; không sở hữu vòng đời tài nguyên theo hợp đồng |
| `Stream<T>` | Có | Có, qua `AutoCloseable` | Phải đóng khi nguồn gắn với tài nguyên cần giải phóng |
| `Spliterator<T>` | Có thể | Không | Hỗ trợ chia tách và duyệt; không định nghĩa close |
| `CloseableIterator<E>` tự định nghĩa | Có thể | Có | Hợp đồng mở rộng do ứng dụng quy định |

Stream có các thao tác terminal như `forEach()`, `count()` hoặc `toList()`, nhưng thao tác terminal không tự động đóng stream. Nếu stream giữ tài nguyên, caller vẫn phải dùng try-with-resources hoặc gọi `close()`.

Tương tự, gọi `stream.iterator()` không chuyển trách nhiệm đóng từ stream sang iterator. Iterator chỉ là một cách tiêu thụ phần tử của stream; stream vẫn là đối tượng sở hữu tài nguyên.

## 11. Kiểm thử vòng đời tài nguyên

Kiểm thử không chỉ xác nhận phần tử trả về đúng mà còn phải xác nhận tài nguyên được đóng trong các đường thoát khác nhau. Có thể dùng `Stream.onClose()` để quan sát việc đóng mà không cần tạo file thật.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;

class StreamBackedIteratorTest {
    @Test
    void closeReleasesUnderlyingStream() {
        AtomicBoolean closed = new AtomicBoolean(false);

        Stream<Integer> source = Stream.of(1, 2, 3)
            .onClose(() -> closed.set(true));

        try (CloseableIterator<Integer> iterator =
                 new StreamBackedIterator<>(source)) {

            assertEquals(1, iterator.next());
            assertFalse(closed.get());
        }

        assertTrue(closed.get());
    }

    @Test
    void earlyExitStillClosesResource() {
        AtomicBoolean closed = new AtomicBoolean(false);

        Stream<Integer> source = Stream.of(1, 2, 3, 4)
            .onClose(() -> closed.set(true));

        try (CloseableIterator<Integer> iterator =
                 new StreamBackedIterator<>(source)) {

            assertEquals(1, iterator.next());
            // Mô phỏng break: không duyệt đến hết nguồn.
        }

        assertTrue(closed.get());
    }

    @Test
    void closeIsIdempotent() {
        AtomicBoolean closeActionRan = new AtomicBoolean(false);

        Stream<Integer> source = Stream.of(1)
            .onClose(() -> closeActionRan.set(true));

        StreamBackedIterator<Integer> iterator =
            new StreamBackedIterator<>(source);

        iterator.close();
        iterator.close();

        assertTrue(closeActionRan.get());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void tryWithResourcesClosesWhenClientThrows() {
        AtomicBoolean closed = new AtomicBoolean(false);

        Stream<Integer> source = Stream.of(1, 2)
            .onClose(() -> closed.set(true));

        assertThrows(IllegalStateException.class, () -> {
            try (CloseableIterator<Integer> iterator =
                     new StreamBackedIterator<>(source)) {

                iterator.next();
                throw new IllegalStateException("Lỗi xử lý phần tử");
            }
        });

        assertTrue(closed.get());
    }
}
~~~

Các kiểm thử này xác nhận:

- Đóng iterator sẽ đóng stream nền.
- Dừng sớm vẫn giải phóng tài nguyên.
- Đóng lặp lại không gây tác dụng phụ ngoài ý muốn.
- Ngoại lệ từ client không ngăn try-with-resources đóng nguồn.
- Sau khi đóng, iterator không tiếp tục cung cấp dữ liệu.

Với nguồn file hoặc JDBC thật, có thể bổ sung kiểm thử tích hợp để xác nhận file handle, result set và connection được giải phóng. Tuy nhiên, kiểm thử đơn vị với `onClose()` đã xác nhận được luồng sở hữu và đóng wrapper.

## 12. Checklist thiết kế iterator có tài nguyên

Trước khi phát hành API iterator cho nguồn dữ liệu thực tế, hãy xác nhận:

1. Iterator chỉ đọc có cần tài nguyên ngoài hay không.
2. Đối tượng nào mở và sở hữu tài nguyên.
3. API có công bố rõ cách đóng, ví dụ try-with-resources hoặc `CloseableIterator`.
4. Iterator wrapper mượn nguồn hay sở hữu nguồn; không để quyền sở hữu mơ hồ.
5. Dừng sớm bằng `break`, `return` hoặc ngoại lệ vẫn đóng tài nguyên.
6. Hành vi khi hết nguồn có được đặc tả rõ: tự đóng hay caller đóng.
7. `close()` có an toàn khi gọi nhiều lần không.
8. Lỗi đọc và lỗi đóng được truyền hoặc kết hợp theo cách không làm mất ngoại lệ chính.
9. Iterator không bị sử dụng sau khi tài nguyên nền đã đóng.
10. Kiểm thử có duyệt hết, dừng sớm, đóng lặp lại và ngoại lệ trong client.

Iterator giúp tách cách lấy phần tử khỏi cách lưu trữ dữ liệu, nhưng bản thân giao diện không quản lý vòng đời tài nguyên. Khi nguồn là file, stream hoặc cursor cơ sở dữ liệu, hãy giữ rõ đối tượng sở hữu tài nguyên và đóng nó trong một phạm vi xác định. Một API lazy chỉ thực sự an toàn khi cả việc duyệt dữ liệu lẫn việc giải phóng tài nguyên đều có hợp đồng rõ ràng.

