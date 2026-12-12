# Thiết kế nguồn có thể đóng khi duyệt tệp hoặc kết nối ngoài

Khi duyệt một mảng hoặc danh sách trong bộ nhớ, iterator thường chỉ cần giữ vị trí hiện tại. Nhưng khi dữ liệu đến từ tệp, cơ sở dữ liệu hoặc kết nối mạng, iterator có thể đang giữ một tài nguyên của hệ điều hành hay máy chủ. Nếu người dùng dừng vòng lặp sớm mà tài nguyên không được đóng, chương trình có thể giữ file handle, cursor hoặc kết nối lâu hơn cần thiết.

Bài học này áp dụng mẫu Iterator cho nguồn dữ liệu đọc lười và có vòng đời rõ ràng. Ta sẽ thiết kế một iterator có thể đóng, dùng nó với tệp, xem cách áp dụng cùng nguyên tắc cho kết nối ngoài và xác định các trường hợp biên cần kiểm thử.

## 1. Vì sao iterator cần hỗ trợ đóng?

Hợp đồng cơ bản của Java, **Iterator**, có hai thao tác chính:

- **hasNext()** cho biết còn phần tử để đọc hay không.
- **next()** trả về phần tử tiếp theo.

Hợp đồng này không có phương thức đóng tài nguyên. Điều đó ổn với collection trong bộ nhớ, nhưng chưa đủ cho một nguồn có trạng thái như:

- **Tệp:** một BufferedReader hoặc InputStream đang mở.
- **Cơ sở dữ liệu:** Connection, PreparedStatement và ResultSet.
- **HTTP hoặc hệ thống lưu trữ từ xa:** response body, stream dữ liệu hoặc cursor phân trang.

Một iterator đọc lười thường lấy dữ liệu khi bên gọi gọi hasNext() hoặc next(), thay vì tải toàn bộ dữ liệu ngay từ đầu. Cách này giảm bộ nhớ và có thể bắt đầu xử lý sớm, nhưng nó kéo dài thời gian sống của tài nguyên nguồn.

Hãy xét vòng lặp dừng ngay khi tìm thấy bản ghi cần thiết:

~~~java
while (iterator.hasNext()) {
    Record record = iterator.next();
    if (record.matchesTarget()) {
        break;
    }
}
~~~

Nếu iterator chỉ đóng tài nguyên khi gặp cuối nguồn, nhánh break sẽ bỏ qua bước đóng. Vì vậy, thiết kế cần hỗ trợ cả hai thời điểm: tự đóng khi đọc hết và cho phép bên gọi đóng khi kết thúc sớm.

## 2. Mở rộng hợp đồng thành CloseableIterator

Ta có thể kết hợp Iterator với AutoCloseable:

~~~java
import java.io.IOException;
import java.util.Iterator;

public interface CloseableIterator<T>
        extends Iterator<T>, AutoCloseable {

    @Override
    void close() throws IOException;
}
~~~

CloseableIterator vẫn được sử dụng như một Iterator thông thường, đồng thời có thể đặt trong khối try-with-resources. Phương thức close() dùng IOException để biểu diễn lỗi đóng tài nguyên tệp. Một adapter cho loại tài nguyên khác có thể chuyển lỗi chuyên biệt của nó sang ngoại lệ runtime phù hợp hoặc thiết kế một hợp đồng đóng riêng.

Có một khác biệt quan trọng trong API Iterator: hasNext() và next() không khai báo ngoại lệ checked. Vì vậy, nếu thao tác đọc bên trong gặp IOException, implementation thường phải đóng nguồn rồi chuyển lỗi thành UncheckedIOException. Hãy ghi rõ quy ước này trong tài liệu API để bên gọi biết lỗi đọc được truyền ra như thế nào.

Iterator có tài nguyên nên có một chủ sở hữu rõ ràng. Thông thường, mỗi CloseableIterator sở hữu tài nguyên mà nó mở và chịu trách nhiệm đóng tài nguyên đó. Không nên để nhiều iterator cùng đóng một reader hoặc ResultSet nếu chưa có quy tắc chia sẻ vòng đời cụ thể.

## 3. Cài đặt lớp nền quản lý trạng thái

Lớp nền sau quản lý phần tử kế tiếp, trạng thái đã đóng và việc giải phóng tài nguyên. Lớp con chỉ cần triển khai cách lấy một phần tử và cách giải phóng nguồn.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.NoSuchElementException;

public abstract class AbstractCloseableIterator<T>
        implements CloseableIterator<T> {

    private T nextValue;
    private boolean ready;
    private boolean closed;

    // Đặt phần tử kế tiếp và trả về true khi còn dữ liệu.
    protected abstract boolean computeNext() throws IOException;

    // Giải phóng tài nguyên do lớp con sở hữu.
    protected abstract void release() throws IOException;

    protected final void emit(T value) {
        nextValue = value;
    }

    @Override
    public final boolean hasNext() {
        if (ready) {
            return true;
        }
        if (closed) {
            return false;
        }

        try {
            if (!computeNext()) {
                close();
                return false;
            }
            ready = true;
            return true;
        } catch (IOException failure) {
            closeAfterFailure(failure);
            throw new UncheckedIOException(failure);
        } catch (RuntimeException | Error failure) {
            closeAfterFailure(failure);
            throw failure;
        }
    }

    private void closeAfterFailure(Throwable failure) {
        try {
            close();
        } catch (IOException | RuntimeException | Error closeFailure) {
            failure.addSuppressed(closeFailure);
        }
    }

    @Override
    public final T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        ready = false;
        T value = nextValue;
        nextValue = null;
        return value;
    }

    @Override
    public final void close() throws IOException {
        if (closed) {
            return;
        }

        // Đánh dấu trước khi release để lần close tiếp theo không giải phóng
        // cùng một tài nguyên lần thứ hai, kể cả khi release ném ngoại lệ.
        closed = true;
        ready = false;
        nextValue = null;
        release();
    }
}
~~~

Lớp nền có một số quyết định đáng chú ý:

1. **Đọc trước đúng một phần tử.** computeNext() chỉ được gọi khi chưa có phần tử chờ. Gọi hasNext() nhiều lần liên tiếp không làm iterator bỏ qua dữ liệu.
2. **Tách trạng thái khỏi giá trị.** Biến ready cho biết có phần tử chờ hay không, vì vậy nguồn vẫn có thể trả về null nếu hợp đồng dữ liệu cho phép.
3. **Đóng tại cuối nguồn.** Khi computeNext() báo hết dữ liệu, lớp nền gọi close().
4. **Đóng khi đọc lỗi.** Nếu thao tác đọc ném lỗi, lớp nền cố gắng giải phóng tài nguyên. Lỗi phát sinh trong lúc đóng được giữ lại dưới dạng suppressed exception để không che mất lỗi ban đầu.
5. **Đóng lặp lại an toàn.** close() chỉ gọi release() một lần. Trạng thái closed được cập nhật trước khi giải phóng để lần gọi sau không đóng lặp tài nguyên.

Lớp nền này không đồng bộ hóa trạng thái. Hãy xem iterator là đối tượng dùng tuần tự bởi một luồng, trừ khi implementation bổ sung cơ chế đồng bộ và có hợp đồng rõ ràng về việc nhiều luồng cùng đọc.

## 4. Áp dụng cho nguồn tệp

Ví dụ sau đọc từng dòng UTF-8 từ tệp. Tệp được mở khi tạo iterator; nội dung được đọc từng dòng khi bên gọi yêu cầu. Đây là đọc dữ liệu lười, dù việc mở tài nguyên đã diễn ra ngay tại thời điểm tạo iterator.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileLineIterator
        extends AbstractCloseableIterator<String> {

    private final BufferedReader reader;

    public FileLineIterator(Path path) throws IOException {
        this.reader = Files.newBufferedReader(
                path, StandardCharsets.UTF_8);
    }

    @Override
    protected boolean computeNext() throws IOException {
        String line = reader.readLine();
        if (line == null) {
            return false;
        }

        emit(line);
        return true;
    }

    @Override
    protected void release() throws IOException {
        reader.close();
    }
}
~~~

Bên gọi nên dùng try-with-resources:

~~~java
Path path = Path.of("data", "records.txt");

try (CloseableIterator<String> lines =
             new FileLineIterator(path)) {
    while (lines.hasNext()) {
        String line = lines.next();

        if (line.startsWith("STOP,")) {
            break;
        }

        process(line);
    }
}
~~~

Khi đọc đến cuối tệp, hasNext() tự đóng reader. Nếu vòng lặp break, return hoặc ném ngoại lệ, try-with-resources vẫn gọi close(). Việc đóng hai lần an toàn nhờ close() có tính idempotent. Nếu iterator được tạo nhưng chưa bắt đầu đọc, khối try vẫn đóng reader khi kết thúc.

Không nên chỉ dựa vào việc iterator tự đóng tại EOF: bên gọi có thể dừng sớm hoặc không duyệt hết nguồn. Cũng không nên dựa vào garbage collector để đóng file handle; thời điểm thu gom không được đảm bảo.

## 5. Áp dụng cho kết nối cơ sở dữ liệu và nguồn ngoài

Với JDBC, một lần duyệt có thể sở hữu cả chuỗi tài nguyên:

~~~text
DataSource
   |
   +-- Connection
          |
          +-- PreparedStatement
                 |
                 +-- ResultSet
~~~

Nếu xây dựng QueryIterator để bọc ResultSet, implementation thường thực hiện các việc sau:

- Khi khởi tạo, mở Connection, tạo PreparedStatement và chạy truy vấn.
- Trong computeNext(), gọi ResultSet.next() để lấy tối đa một hàng, ánh xạ hàng đó thành đối tượng miền rồi emit đối tượng.
- Khi hết hàng, khi đọc lỗi hoặc khi bên gọi đóng sớm, giải phóng ResultSet, PreparedStatement và Connection.
- Đóng theo thứ tự ngược với thứ tự tạo: ResultSet trước, PreparedStatement tiếp theo, Connection cuối cùng.

API phía sử dụng có thể giữ cách duyệt đơn giản:

~~~java
try (CloseableIterator<Customer> customers =
             customerQuery.openActiveCustomers()) {
    while (customers.hasNext()) {
        Customer customer = customers.next();
        process(customer);
    }
}
~~~

Iterator phải sở hữu rõ ràng các tài nguyên JDBC mà nó mở. Nếu nhiều tài nguyên cần đóng, implementation phải cố gắng đóng tất cả ngay cả khi một thao tác close() thất bại; có thể giữ lỗi đầu tiên và thêm các lỗi đóng tiếp theo bằng addSuppressed(). Tránh bỏ qua lỗi đóng một cách im lặng vì điều đó làm khó phát hiện rò rỉ kết nối.

Nếu không cần bọc JDBC thành Iterator, vòng lặp try-with-resources trực tiếp thường dễ hiểu và ít trạng thái hơn:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select id, name from customer");
     ResultSet rows = statement.executeQuery()) {

    while (rows.next()) {
        Customer customer = new Customer(
                rows.getLong("id"),
                rows.getString("name"));
        process(customer);
    }
}
~~~

Với HTTP hoặc object storage, nguyên tắc tương tự áp dụng cho response body và stream: iterator sở hữu stream, đọc một phần dữ liệu theo yêu cầu, đóng khi hết dữ liệu, khi lỗi và khi bên gọi dừng sớm. Cần kiểm tra tài liệu thư viện để biết ai sở hữu response và ai có trách nhiệm đóng nó; không đóng một tài nguyên do thành phần khác quản lý nếu hợp đồng không giao quyền sở hữu cho iterator.

## 6. Khi nào dùng Stream thay cho CloseableIterator?

Java cung cấp một lựa chọn sẵn có cho nhiều trường hợp đọc lười. Files.lines() trả về Stream<String> và stream này có thể đóng:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.stream.Stream;

try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> line.contains("ACTIVE"))
         .limit(100)
         .forEach(this::process);
}
~~~

Stream hỗ trợ xử lý khai báo và các thao tác như filter(), map() hoặc limit(). Tuy nhiên, thao tác kết thúc sớm như limit() không tự thay thế trách nhiệm đóng stream. Đặt stream có tài nguyên trong try-with-resources để chắc chắn giải phóng nó.

Chọn CloseableIterator khi API cần tương thích trực tiếp với Iterator, cần kiểm soát rõ từng bước hasNext()/next(), hoặc cần một adapter cho API duyệt hiện có. Chọn Stream khi pipeline xử lý dữ liệu là cách biểu đạt tự nhiên hơn. Trong cả hai trường hợp, vòng đời tài nguyên phải được thể hiện rõ ở nơi sử dụng.

## 7. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ đóng khi gặp EOF | Dừng sớm làm rò rỉ tài nguyên | Cho phép gọi close() và dùng try-with-resources |
| Mỗi lần hasNext() đều đọc tiếp | Gọi hasNext() hai lần có thể bỏ qua phần tử | Cache một phần tử bằng trạng thái ready |
| Dùng null để biểu thị hết dữ liệu | Không thể phân biệt EOF với phần tử null hợp lệ | Dùng boolean hoặc sentinel trạng thái riêng |
| close() giải phóng nhiều lần | Có thể gây lỗi hoặc tác dụng phụ khi đóng tài nguyên | Làm close() idempotent |
| Lỗi đóng che mất lỗi đọc | Mất nguyên nhân ban đầu | Giữ lỗi đóng bằng suppressed exception |
| Chia sẻ một iterator cho nhiều luồng | Trạng thái và vị trí đọc có thể bị tranh chấp | Ghi rõ iterator không thread-safe hoặc thiết kế đồng bộ |
| Mở nguồn nhưng không xác định chủ sở hữu | Không rõ thành phần nào phải đóng | Quy định rõ iterator sở hữu hay chỉ mượn tài nguyên |

Một điểm cần phân biệt là **đọc lười** và **mở tài nguyên lười**. FileLineIterator ở trên mở tệp ngay trong constructor nhưng chỉ đọc dòng khi cần. Nếu yêu cầu là không mở tệp hoặc kết nối cho đến lần hasNext() đầu tiên, hãy lưu một factory mở nguồn và thực hiện việc mở ở lần đọc đầu tiên. Khi đó, lỗi mở nguồn cũng xuất hiện trong hasNext() và cần được chuyển đổi, đóng dọn dẹp theo cùng quy tắc.

## 8. Kiểm thử vòng đời và các trường hợp biên

Kiểm thử iterator có tài nguyên cần quan sát cả dữ liệu trả về lẫn số lần giải phóng. Có thể dùng một reader giả hoặc một lớp con kiểm thử có bộ đếm số lần release() được gọi.

| Trường hợp | Điều cần xác minh |
|---|---|
| Nguồn rỗng | hasNext() trả false và tài nguyên được đóng |
| Nguồn có một phần tử | hasNext() lặp lại vẫn trả true; next() trả đúng phần tử |
| Đọc hết nguồn | Iterator tự đóng đúng một lần |
| Dừng giữa chừng | try-with-resources đóng iterator dù chưa đến EOF |
| Đóng trước lần đọc đầu tiên | Tài nguyên vẫn được giải phóng và iterator không trả thêm phần tử |
| Gọi close() nhiều lần | release() chỉ được gọi một lần |
| Gọi next() sau khi hết hoặc đã đóng | Ném NoSuchElementException |
| Nguồn ném IOException khi đọc | Iterator đóng nguồn và truyền UncheckedIOException |
| Đóng nguồn cũng phát sinh lỗi | Lỗi đóng được gắn vào lỗi ban đầu bằng suppressed exception |
| Phần tử có giá trị null | Trạng thái ready vẫn phân biệt được phần tử với trạng thái hết dữ liệu |

Với adapter JDBC hoặc HTTP, bổ sung kiểm thử xác nhận mọi tài nguyên trong chuỗi đều được đóng khi đọc hết, khi dừng sớm và khi một bước đọc thất bại. Kiểm tra cả thứ tự đóng nếu tài nguyên phụ thuộc vào nhau.

Khi rà soát một implementation, hãy tự hỏi:

1. Tài nguyên được mở ở thời điểm nào: lúc tạo iterator hay lúc đọc phần tử đầu tiên?
2. Thành phần nào sở hữu và chịu trách nhiệm đóng tài nguyên?
3. Điều gì xảy ra khi đọc hết, dừng sớm, đóng nhiều lần hoặc gặp lỗi?
4. hasNext() có đọc trước đúng một phần tử và giữ nguyên kết quả qua các lần gọi lặp không?
5. Bên gọi có thể sử dụng try-with-resources mà không cần biết cấu trúc nội bộ của nguồn không?

Một nguồn Iterator tốt che giấu cách dữ liệu được lưu trữ hoặc truyền đến, nhưng không che giấu trách nhiệm quản lý tài nguyên. Khi hợp đồng đóng được thiết kế rõ ràng, người sử dụng vẫn duyệt tuần tự qua Iterator trong khi file handle, cursor và kết nối ngoài được giải phóng đúng lúc.
