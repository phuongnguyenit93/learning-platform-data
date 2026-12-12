# Giới hạn chi phí tiền nạp và tác dụng phụ trong hasNext()

Iterator truyền thống thường duyệt một collection đã có sẵn trong bộ nhớ, nên lời gọi **hasNext()** có chi phí nhỏ và dễ dự đoán. Với nguồn dữ liệu lười (lazy) như tệp lớn, cursor cơ sở dữ liệu, luồng mạng hoặc API phân trang, Iterator có thể chưa biết phần tử kế tiếp cho đến khi đọc dữ liệu. Khi đó, **hasNext() có thể thực hiện I/O, chờ mạng, giải mã dữ liệu hoặc nạp một phần dữ liệu vào bộ đệm**.

Thiết kế như vậy cần giới hạn rõ chi phí và tác dụng phụ. Một lời gọi hasNext() có thể chuẩn bị phần tử kế tiếp, nhưng những lần gọi lặp lại trước next() không nên đọc lại hoặc tiêu thụ thêm dữ liệu. Iterator nên đệm lượng dữ liệu có giới hạn, giữ nguyên phần tử đã nạp cho next(), xác định cách xử lý lỗi và để Client kiểm soát vòng đời tài nguyên khi dừng sớm.

## Vì sao hasNext() có thể tốn kém?

Với một ArrayList, Iterator thường chỉ so sánh cursor với size. Với nguồn dữ liệu bên ngoài, kiểm tra xem còn phần tử hay không có thể cần một thao tác thật:

| Nguồn dữ liệu | Công việc có thể phát sinh trong hasNext() | Chi phí hoặc tác dụng phụ |
| --- | --- | --- |
| Tệp văn bản | Đọc dòng tiếp theo từ BufferedReader | I/O, giải mã ký tự và cập nhật vị trí đọc của reader |
| Cơ sở dữ liệu | Gọi ResultSet.next() để tiến đến bản ghi tiếp theo | Đọc dữ liệu từ driver, có thể chờ mạng hoặc máy chủ |
| API phân trang | Gửi yêu cầu lấy trang kế tiếp | Độ trễ mạng, giới hạn tốc độ, chi phí truy vấn |
| Luồng nén | Giải nén thêm một khối để tìm phần tử | CPU, bộ nhớ đệm và có thể phát sinh lỗi dữ liệu |
| Hàng đợi từ xa | Poll hoặc nhận thông điệp | Chờ, tiêu thụ thông điệp hoặc tương tác với broker |

Vì vậy, gọi hasNext() không nhất thiết là thao tác thuần túy, không tác dụng phụ. Một Iterator tích hợp nguồn dữ liệu phải công bố rõ liệu hasNext() có thể chờ, đọc trước hoặc gọi dịch vụ bên ngoài hay không.

## Phân biệt chuẩn bị phần tử và tiêu thụ phần tử

Hợp đồng Iterator có hai thao tác khác nhau:

- **hasNext()** cho biết có phần tử kế tiếp để trả về hay không.
- **next()** trả về phần tử kế tiếp và tiến lượt duyệt.

Một nguồn lazy có thể phải đọc trước để biết câu trả lời cho hasNext(). Việc đọc vật lý từ tệp hoặc cursor nguồn có thể đã tiến lên, nhưng về mặt giao diện của Iterator, phần tử đó phải được giữ lại để next() trả về. Client không được mất phần tử chỉ vì đã gọi hasNext().

Một mẫu lookahead đơn giản:

~~~text
Chưa nạp:
  buffered = false
  finished = false

hasNext() lần đầu:
  đọc một phần tử từ nguồn
  lưu vào buffer
  buffered = true

hasNext() lần tiếp:
  buffered đã true -> trả về true, không đọc nguồn

next():
  lấy phần tử từ buffer
  xóa buffer
  buffered = false
~~~

**Bộ đệm tách trạng thái đọc trước khỏi trạng thái tiêu thụ của Client.** Khi bộ đệm đã có phần tử, hasNext() chỉ kiểm tra trạng thái và trả lời; nó không thực hiện thêm I/O.

## Máy trạng thái cho Iterator có tiền nạp

Một Iterator lazy thường cần ít nhất ba trạng thái:

| Trạng thái | Ý nghĩa | Hành vi của hasNext() |
| --- | --- | --- |
| Chưa nạp (UNLOADED) | Chưa có phần tử trong buffer và nguồn chưa kết thúc | Thực hiện một lần đọc trước có giới hạn |
| Sẵn sàng (READY) | Buffer chứa phần tử kế tiếp | Trả về true mà không đọc nguồn |
| Kết thúc (DONE) | Nguồn đã xác nhận không còn phần tử | Trả về false mà không đọc lại |

Nếu nguồn có thể phát sinh lỗi, nên có trạng thái lỗi riêng (FAILED). Khi một lần đọc trước thất bại, Iterator cần có chính sách rõ ràng: kết thúc lượt duyệt và lưu lỗi để ném lại, hoặc cho phép retry có kiểm soát. Không nên vô tình thử lại một thao tác I/O không rõ đã hoàn tất đến đâu, vì điều đó có thể tạo yêu cầu trùng lặp hoặc bỏ sót dữ liệu.

~~~mermaid
stateDiagram-v2
    [*] --> UNLOADED
    UNLOADED --> READY: đọc được một phần tử
    UNLOADED --> DONE: nguồn hết
    UNLOADED --> FAILED: đọc lỗi
    READY --> READY: hasNext lặp lại
    READY --> UNLOADED: next tiêu thụ buffer
    DONE --> DONE: hasNext trả false
    FAILED --> FAILED: ném lại lỗi đã lưu
~~~

Trạng thái READY không thay đổi khi gọi hasNext() nhiều lần. Trạng thái chỉ trở về UNLOADED sau khi next() đã trả phần tử đang đệm. Khi nguồn báo hết, trạng thái DONE là terminal; các lần hasNext() tiếp theo không được truy cập nguồn lần nữa.

## Cài đặt PrefetchingIterator với bộ đệm một phần tử

Ví dụ sau bọc một Iterator nguồn và chỉ đọc trước tối đa một phần tử. Bộ đệm dùng một cờ boolean riêng, vì vậy phần tử null vẫn có thể được lưu nếu Iterator nguồn cho phép null.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class PrefetchingIterator<E> implements Iterator<E> {
    private final Iterator<? extends E> source;

    private E bufferedElement;
    private boolean buffered;
    private boolean finished;
    private RuntimeException failure;

    public PrefetchingIterator(Iterator<? extends E> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public boolean hasNext() {
        if (failure != null) {
            throw failure;
        }
        if (buffered) {
            return true;
        }
        if (finished) {
            return false;
        }

        try {
            if (!source.hasNext()) {
                finished = true;
                return false;
            }

            bufferedElement = source.next();
            buffered = true;
            return true;
        } catch (RuntimeException exception) {
            // Không tự thử lại một lần đọc có thể đã có tác dụng phụ.
            failure = exception;
            finished = true;
            throw exception;
        }
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        E result = bufferedElement;
        bufferedElement = null;
        buffered = false;
        return result;
    }
}
~~~

Các điểm cần chú ý:

1. **Chỉ đệm một phần tử:** bộ nhớ phụ không tăng theo tổng kích thước nguồn.
2. **hasNext() có tính lặp lại khi đã READY:** gọi nhiều lần không gọi source.next() thêm.
3. **next() tiêu thụ buffer:** chỉ sau khi trả phần tử, Iterator mới có thể đọc trước phần tử tiếp theo.
4. **Không dùng null làm dấu kết thúc:** cờ buffered phân biệt “đang đệm null” với “chưa có phần tử”.
5. **Lưu lỗi terminal:** nếu source.hasNext() hoặc source.next() ném RuntimeException, Iterator lưu lỗi và ném lại ở lần truy cập sau, tránh retry ngầm.
6. **Không hỗ trợ remove():** triển khai kế thừa hành vi mặc định UnsupportedOperationException của Iterator.

Lớp này giả định Iterator nguồn có thể được đọc trước mà không thực hiện một hành động nghiệp vụ không thể đảo ngược như xác nhận (acknowledge) thông điệp. Nếu source.next() đồng thời xác nhận một thông điệp từ broker, việc gọi nó bên trong hasNext() sẽ xác nhận quá sớm so với lúc Client xử lý thành công. Với nguồn như vậy, cần API peek/reserve riêng hoặc tách bước nhận khỏi bước acknowledge.

## Vì sao không nên đọc toàn bộ nguồn trong hasNext()?

Một cách cài đặt đơn giản nhưng sai về chi phí là nạp tất cả dữ liệu vào List khi Client gọi hasNext() lần đầu:

~~~java
// Không nên: hasNext() biến lượt duyệt lazy thành eager.
if (!loaded) {
    while (source.hasNext()) {
        allItems.add(source.next());
    }
    loaded = true;
}
return cursor < allItems.size();
~~~

Với một tệp lớn hoặc API có hàng triệu bản ghi, cách này có thể:

- Dùng bộ nhớ O(n) thay vì O(1) hoặc O(pageSize).
- Tạo độ trễ lớn trước khi Client nhận được phần tử đầu tiên.
- Gửi nhiều yêu cầu mạng dù Client có thể dừng sau vài phần tử.
- Giữ kết nối hoặc tài nguyên lâu hơn cần thiết.
- Làm mất lợi ích backpressure vì nguồn bị đọc nhanh hơn tốc độ xử lý.

Iterator lazy nên chỉ thực hiện lượng công việc cần thiết để xác định và giữ phần tử kế tiếp. Với nguồn phân trang, có thể đệm một trang thay vì một phần tử nếu API chỉ trả dữ liệu theo trang, nhưng kích thước trang phải có giới hạn và được cân nhắc theo bộ nhớ, độ trễ và chi phí gọi API.

## Tích hợp với tệp: đọc một dòng trước và quản lý đóng tài nguyên

Đọc dòng tiếp theo từ BufferedReader là một ví dụ cụ thể về hasNext() có I/O. Lời gọi readLine() tiến reader, nên Iterator phải giữ dòng vừa đọc để lần next() trả về chính dòng đó:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

static Iterator<String> lines(BufferedReader reader) {
    Objects.requireNonNull(reader, "reader");

    return new Iterator<String>() {
        private String nextLine;
        private boolean loaded;
        private boolean finished;
        private UncheckedIOException failure;

        @Override
        public boolean hasNext() {
            if (failure != null) {
                throw failure;
            }
            if (loaded) {
                return true;
            }
            if (finished) {
                return false;
            }

            try {
                nextLine = reader.readLine();
                if (nextLine == null) {
                    finished = true;
                    return false;
                }
                loaded = true;
                return true;
            } catch (IOException exception) {
                failure = new UncheckedIOException(exception);
                finished = true;
                throw failure;
            }
        }

        @Override
        public String next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }

            String result = nextLine;
            nextLine = null;
            loaded = false;
            return result;
        }
    };
}
~~~

Client cần đóng reader ngay cả khi dừng trước EOF. Vì Iterator trên không sở hữu vòng đời của reader, Client dùng try-with-resources:

~~~java
Path path = Paths.get("events.log");

try (BufferedReader reader = Files.newBufferedReader(path)) {
    Iterator<String> iterator = lines(reader);

    while (iterator.hasNext()) {
        String line = iterator.next();
        if (line.startsWith("STOP")) {
            break;
        }
        process(line);
    }
}
~~~

Khi vòng lặp break, khối try kết thúc và reader được đóng. Không cần đọc đến EOF chỉ để giải phóng tài nguyên. Nếu Iterator tự mở reader bên trong, nên cho Iterator triển khai thêm AutoCloseable hoặc dùng một kiểu CloseableIterator để Client có thể đóng rõ ràng khi dừng sớm.

## Tích hợp với cursor cơ sở dữ liệu

Với JDBC ResultSet, thao tác **ResultSet.next()** vừa kiểm tra còn bản ghi vừa tiến cursor đến bản ghi đó. Vì vậy, một Iterator bọc ResultSet có thể thực hiện ResultSet.next() trong hasNext(), lưu trạng thái “đã nạp bản ghi hiện tại”, rồi next() đọc các cột của bản ghi đang đứng:

~~~java
final class ResultSetIterator implements Iterator<Row> {
    private final ResultSet resultSet;
    private boolean loaded;
    private boolean finished;
    private RuntimeException failure;

    ResultSetIterator(ResultSet resultSet) {
        this.resultSet = resultSet;
    }

    @Override
    public boolean hasNext() {
        if (failure != null) {
            throw failure;
        }
        if (loaded) {
            return true;
        }
        if (finished) {
            return false;
        }

        try {
            loaded = resultSet.next();
            if (!loaded) {
                finished = true;
            }
            return loaded;
        } catch (SQLException exception) {
            failure = new UncheckedSQLException(exception);
            finished = true;
            throw failure;
        }
    }

    @Override
    public Row next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        try {
            Row row = readCurrentRow(resultSet);
            loaded = false;
            return row;
        } catch (SQLException exception) {
            failure = new UncheckedSQLException(exception);
            finished = true;
            throw failure;
        }
    }
}
~~~

Đây là phác thảo minh họa trạng thái, trong đó Row, readCurrentRow() và UncheckedSQLException là kiểu/adapter do ứng dụng định nghĩa. Triển khai thực tế cần quyết định cách xử lý SQLException, đóng ResultSet và Statement, cũng như liệu đọc các cột trong next() có thể thất bại sau khi cursor đã tiến hay không.

Không gọi ResultSet.next() lần nữa khi loaded đang true. Nếu hasNext() được gọi nhiều lần trước next(), việc gọi lại ResultSet.next() sẽ bỏ qua bản ghi hiện tại. Cần lưu cờ loaded độc lập với dữ liệu hàng vì một cột trong bản ghi có thể chứa null.

Tài nguyên JDBC thường gồm ResultSet, Statement và Connection. Iterator không nên âm thầm đóng Connection mà Client sở hữu. Hãy xác định rõ thành phần nào sở hữu từng tài nguyên và đóng chúng trong khối try-with-resources ở tầng gọi.

## Tích hợp API phân trang và giới hạn số phần tử tiền nạp

API phân trang thường trả về một danh sách phần tử cùng token hoặc URL cho trang tiếp theo. Một Iterator có thể giữ:

- Danh sách phần tử của trang hiện tại.
- Chỉ số phần tử kế tiếp trong trang.
- Token trang tiếp theo.
- Cờ cho biết đã hết nguồn.

Khi trang hiện tại hết, hasNext() có thể gọi API lấy trang tiếp theo. Sau khi trang được nạp, các lần hasNext() lặp lại chỉ kiểm tra chỉ số trong trang, không gọi API lần nữa:

~~~text
Trang 1: [A, B]  token = t2
       next() -> A
       next() -> B

hasNext():
       trang 1 hết -> gọi API một lần với token t2
       nạp trang 2: [C, D]
       trả true

hasNext() lần nữa:
       trang 2 còn phần tử -> trả true, không gọi API
~~~

Đối với API trả trang rỗng nhưng vẫn có nextPageToken, Iterator phải tiếp tục lấy trang tiếp theo nếu hợp đồng API cho phép. Tuy nhiên, một chuỗi vô hạn trang rỗng có thể khiến một lời gọi hasNext() chạy mãi. Cần có giới hạn số lần thử, thời hạn, cancellation hoặc chuyển sang abstraction bất đồng bộ nếu nguồn có thể không sớm cung cấp phần tử.

Một giới hạn số trang trên mỗi lần hasNext() phải được thiết kế cẩn thận: Iterator chỉ có hai câu trả lời true/false, không có trạng thái “chưa biết, hãy thử sau”. Trả false khi vẫn còn token sẽ làm Client tưởng nguồn đã hết. Nếu không thể xác định phần tử kế tiếp trong một ngân sách thời gian hợp lý, API như Flow.Publisher hoặc một giao diện poll/tryNext riêng có thể phù hợp hơn Iterator đồng bộ.

## Giới hạn chi phí và tác dụng phụ

Một Iterator lazy nên đặt ngân sách tiền nạp rõ ràng:

| Tài nguyên | Giới hạn nên cân nhắc | Lý do |
| --- | --- | --- |
| Số phần tử trong buffer | Một phần tử hoặc một batch có kích thước cố định | Tránh tăng bộ nhớ theo lượng dữ liệu chưa xử lý |
| Số trang được lấy trước | Một trang tại một thời điểm | Hạn chế request không cần thiết và độ trễ |
| Thời gian chờ I/O | Timeout của nguồn dữ liệu | Tránh hasNext() chặn vô hạn |
| Số lần retry | Giới hạn và có backoff | Tránh gọi lặp vô hạn khi dịch vụ lỗi |
| Số lần giải mã/biến đổi | Chỉ xử lý phần tử cần thiết | Tránh tính toán trước dữ liệu Client không dùng |
| Tài nguyên mở | Đóng khi EOF, lỗi hoặc Client dừng sớm | Tránh rò rỉ file descriptor và kết nối |

Không nên thực hiện các tác dụng phụ nghiệp vụ không thể đảo ngược trong hasNext(), ví dụ ghi giao dịch, xác nhận thông điệp đã xử lý, xóa bản ghi hoặc tăng bộ đếm “đã hoàn thành”. hasNext() có thể được gọi nhiều lần và có thể được gọi chỉ để kiểm tra giao diện. Nếu mỗi lần kiểm tra làm thay đổi trạng thái nghiệp vụ, hành vi Client sẽ khó dự đoán.

Các tác dụng phụ phục vụ đọc trước như đọc một dòng, nạp một trang hoặc giải mã một phần dữ liệu có thể chấp nhận được nếu được đệm, giới hạn và công bố rõ. Hành động xác nhận xử lý nên diễn ra sau khi Client xử lý phần tử thành công.

## Xử lý lỗi và chính sách retry

Khi hasNext() thực hiện I/O, lỗi có thể xảy ra ngay tại thời điểm Client tưởng chỉ đang kiểm tra. Cần xác định:

1. Lỗi có được chuyển thành unchecked exception hay API Iterator được bọc bởi một abstraction có thể khai báo checked exception?
2. Sau lỗi, Iterator có ở trạng thái terminal hay được phép retry?
3. Nếu retry, nguồn có thể đã tiến cursor hoặc hoàn tất request trước khi lỗi được báo hay không?
4. Có thể lặp lại request an toàn không, ví dụ dùng page token cố định hoặc request idempotent?
5. Tài nguyên nào phải đóng khi lỗi xảy ra?

Ví dụ PrefetchingIterator ở trên chọn chính sách terminal: lưu RuntimeException, đánh dấu finished và ném lại cùng lỗi ở lần truy cập tiếp theo. Chính sách này tránh retry âm thầm khi không biết nguồn đã tiến đến đâu. Một hệ thống cần retry nên thực hiện ở tầng nguồn dữ liệu với token, checkpoint hoặc idempotency key, thay vì mặc định gọi lại source.next() từ hasNext().

Không nên nuốt lỗi rồi trả false. Trả false có nghĩa nguồn đã hết; nếu thực tế là I/O thất bại, Client sẽ hiểu sai rằng dữ liệu đã được đọc đầy đủ.

## Kiểm thử chi phí và tính lặp lại của hasNext()

Kiểm thử cần xác minh cả kết quả duyệt và số lần truy cập nguồn. Có thể tạo Iterator đếm số lần next() của nguồn:

~~~java
final class CountingIterator<E> implements Iterator<E> {
    private final Iterator<E> delegate;
    int hasNextCalls;
    int nextCalls;

    CountingIterator(Iterator<E> delegate) {
        this.delegate = delegate;
    }

    @Override
    public boolean hasNext() {
        hasNextCalls++;
        return delegate.hasNext();
    }

    @Override
    public E next() {
        nextCalls++;
        return delegate.next();
    }
}
~~~

Kiểm thử:

~~~java
@Test
void repeatedHasNextPrefetchesOnlyOnce() {
    CountingIterator<String> source =
        new CountingIterator<>(
            Arrays.asList("A", "B").iterator());
    Iterator<String> iterator =
        new PrefetchingIterator<>(source);

    assertTrue(iterator.hasNext());
    assertTrue(iterator.hasNext());
    assertTrue(iterator.hasNext());
    assertEquals(1, source.hasNextCalls);
    assertEquals(1, source.nextCalls);

    assertEquals("A", iterator.next());
    assertEquals(1, source.hasNextCalls);
    assertEquals(1, source.nextCalls);

    assertEquals("B", iterator.next());
    assertEquals(2, source.hasNextCalls);
    assertEquals(2, source.nextCalls);
}
~~~

Sau ba lần hasNext(), nguồn chỉ được đọc một phần tử. next() đầu tiên trả phần tử đã đệm mà không gọi source.next() lần nữa. Khi Client tiêu thụ phần tử đó, lần next() kế tiếp có thể kích hoạt một lần tiền nạp mới.

Các kiểm thử quan trọng khác:

| Trường hợp | Kết quả cần xác minh |
| --- | --- |
| Nguồn rỗng | hasNext() trả false và các lần gọi sau không truy cập nguồn lại |
| Một phần tử | Nhiều lần hasNext() chỉ đọc nguồn một lần |
| Nhiều phần tử | Mỗi phần tử được trả đúng một lần, đúng thứ tự |
| Phần tử null | Buffer phân biệt null hợp lệ với trạng thái chưa nạp |
| Gọi next() khi hết | Ném NoSuchElementException |
| Nguồn ném RuntimeException | Lỗi được truyền lên; chính sách terminal/retry được thực hiện nhất quán |
| Nhiều lần hasNext() sau EOF | Không đọc nguồn thêm |
| Dừng sớm | Tài nguyên được đóng ở tầng sở hữu |
| Nguồn phân trang | Mỗi trang chỉ được yêu cầu một lần và token không bị dùng lặp ngoài chính sách retry |
| Trang rỗng có token tiếp | Không báo hết nguồn chỉ vì trang hiện tại rỗng |

## Khi Iterator không còn là abstraction phù hợp

Iterator đồng bộ có giao thức đơn giản: hasNext() trả lời true/false và next() trả về phần tử. Sự đơn giản này không phù hợp với mọi nguồn dữ liệu:

- Nếu dữ liệu đến bất đồng bộ và Client không muốn chặn, dùng **Flow.Publisher** hoặc một API reactive có backpressure.
- Nếu Client cần poll không chặn và phân biệt “chưa có dữ liệu” với “đã kết thúc”, dùng một API tryNext/poll có trạng thái rõ ràng.
- Nếu nguồn cần xác nhận sau xử lý, tách thao tác nhận phần tử khỏi acknowledge/commit.
- Nếu nguồn rất lớn nhưng có thể chia tách, cân nhắc Spliterator để mô tả nguồn và khả năng chia phần.
- Nếu cần quản lý đóng tài nguyên, dùng một abstraction kết hợp Iterator với AutoCloseable và quy định rõ quyền sở hữu.

Không nên ép một nguồn bất đồng bộ hoặc có trạng thái giao dịch phức tạp vào Iterator bằng cách giấu mọi việc trong hasNext(). Khi lời gọi có thể chặn lâu, gọi mạng hoặc xác nhận nghiệp vụ, hợp đồng riêng thường giúp Client kiểm soát tốt hơn.

## Checklist thiết kế hasNext() cho nguồn lazy

- Xác định hasNext() có thể thực hiện I/O, chờ hoặc giải mã dữ liệu hay không.
- Giới hạn lượng dữ liệu tiền nạp ở một phần tử hoặc batch có kích thước rõ ràng.
- Đệm phần tử đã đọc để các lần hasNext() lặp lại không đọc nguồn thêm.
- Dùng cờ trạng thái riêng thay vì dùng null làm dấu chưa nạp hoặc hết nguồn.
- Chuyển sang trạng thái DONE khi nguồn xác nhận EOF để không truy cập nguồn lại.
- Quy định lỗi là terminal hay có retry; không retry ngầm thao tác có tác dụng phụ không rõ.
- Không acknowledge, commit hoặc đánh dấu xử lý hoàn tất trong hasNext().
- Quy định timeout, cancellation và giới hạn request với nguồn mạng/phân trang.
- Đóng tài nguyên khi EOF, lỗi hoặc Client dừng sớm theo đúng quyền sở hữu.
- Kiểm thử số lần đọc nguồn, gọi hasNext() lặp lại, EOF, lỗi và dừng sớm.

hasNext() có thể chuẩn bị phần tử kế tiếp cho một nguồn lazy, nhưng chi phí của việc chuẩn bị phải có giới hạn và trạng thái phải được giữ lại. Khi buffer, EOF, lỗi và vòng đời tài nguyên được mô hình hóa rõ ràng, Iterator vừa giữ được giao diện quen thuộc vừa tránh đọc trùng, mất phần tử hoặc thực hiện tác dụng phụ nghiệp vụ ngoài ý muốn.
