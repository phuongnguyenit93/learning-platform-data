# Iterator lười: chỉ tính hoặc tải phần tử khi cần thiết

## Mục tiêu bài học

Một iterator thông thường có thể duyệt một tập hợp đã được tạo sẵn. Nhưng trong nhiều ứng dụng, việc tạo toàn bộ dữ liệu ngay từ đầu rất tốn thời gian hoặc bộ nhớ: kết quả có thể đến từ phép tính phức tạp, tệp lớn, truy vấn cơ sở dữ liệu, API phân trang hoặc một chuỗi không có điểm kết thúc.

**Duyệt lười (lazy iteration)** trì hoãn việc tính toán hoặc tải phần tử cho tới khi người gọi thực sự cần phần tử đó. Thay vì tạo toàn bộ kết quả, iterator tạo hoặc lấy từng phần tử theo nhu cầu. Mã sử dụng vẫn gọi **hasNext()** và **next()** theo hợp đồng Iterator, không cần biết dữ liệu được tính hay tải từ đâu.

Trong module Iterator, mẫu Iterator giúp mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Duyệt lười mở rộng cách áp dụng mẫu này cho các nguồn dữ liệu có chi phí tạo hoặc truy xuất cao.

Sau bài này, bạn có thể:

- Phân biệt duyệt lười với việc tạo trước toàn bộ danh sách kết quả.
- Thiết kế iterator chỉ tính phần tử khi **next()** được gọi.
- Dùng bộ đệm một phần tử khi **hasNext()** cần tải trước để xác định còn dữ liệu.
- Xây dựng iterator tải dữ liệu theo từng trang.
- Quản lý lỗi, tài nguyên và việc dừng duyệt sớm.
- Kiểm thử rằng dữ liệu không bị tải hoặc tính sớm hơn nhu cầu.
- Nhận biết các giới hạn về side effect, tính nhất quán và khả năng duyệt lại.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. Tạo trước toàn bộ dữ liệu và duyệt lười

Giả sử ứng dụng cần đọc một triệu bản ghi và chuyển mỗi bản ghi thành một đối tượng hiển thị. Cách tạo trước có thể trông như sau:

~~~java
List<View> views = records.stream()
        .map(this::expensiveConversion)
        .collect(Collectors.toList());

for (View view : views) {
    render(view);
}
~~~

Cách này thực hiện mọi phép chuyển đổi trước khi vòng lặp bắt đầu. Nếu người dùng chỉ xem mười bản ghi đầu, phần lớn công việc đã làm là không cần thiết.

Với cách duyệt lười, phép chuyển đổi diễn ra khi người gọi lấy từng phần tử:

~~~java
Iterator<View> views = new MappingIterator<>(
        records.iterator(),
        this::expensiveConversion
);

while (views.hasNext()) {
    render(views.next());
}
~~~

Nếu vòng lặp dừng sau mười phần tử, chỉ mười phần tử đã được yêu cầu mới cần chuyển đổi. Iterator không cần giữ một danh sách kết quả đầy đủ.

| Tiêu chí | Tạo trước toàn bộ | Duyệt lười |
|---|---|---|
| Thời điểm tính toán | Trước khi bắt đầu duyệt | Khi phần tử được yêu cầu |
| Bộ nhớ kết quả | Có thể cần O(n) | Thường chỉ cần O(1) hoặc bộ đệm giới hạn |
| Dừng sớm | Công việc đã làm trước đó có thể bị lãng phí | Tránh tính phần tử chưa được yêu cầu |
| Lỗi tính toán | Có thể xuất hiện trong giai đoạn tạo danh sách | Có thể xuất hiện khi lấy phần tử tương ứng |
| Nguồn vô hạn | Không thể tạo toàn bộ danh sách | Có thể duyệt một đoạn hữu hạn |
| Lặp lại lượt duyệt | Có thể lặp trên danh sách đã tạo | Phụ thuộc khả năng tạo iterator mới từ nguồn |

Duyệt lười không tự động nhanh hơn trong mọi trường hợp. Nếu ứng dụng chắc chắn cần mọi phần tử nhiều lần, tạo trước có thể tránh tính toán lặp. Lựa chọn phụ thuộc vào số phần tử thực sự được dùng, chi phí tạo phần tử và yêu cầu về bộ nhớ.

## 2. Ranh giới nhu cầu: next() hay hasNext()?

Có hai kiểu iterator lười phổ biến.

**Tính phần tử trong next():** nếu iterator nguồn đã biết còn phần tử, iterator có thể chỉ kiểm tra trạng thái nguồn trong **hasNext()**. Phép biến đổi chỉ chạy khi **next()** được gọi.

**Tải trước trong hasNext():** nếu muốn biết còn phần tử phù hợp hoặc còn bản ghi trên nguồn từ xa hay không, iterator có thể phải lấy trước một phần tử. Khi đó, iterator giữ phần tử đó trong bộ đệm và những lần gọi **hasNext()** sau không tải lại.

~~~text
Người gọi              Iterator lười             Nguồn
    |                       |                       |
    | hasNext()             |                       |
    |---------------------->| kiểm tra trạng thái   |
    |<----------------------|                       |
    |                       |                       |
    | next()                | lấy phần tử kế tiếp   |
    |---------------------->|---------------------->|
    |                       |<----------------------|
    |<----------------------| biến đổi và trả về    |
~~~

Nếu nguồn có thể trả lời còn phần tử mà không đọc dữ liệu, **hasNext()** không cần tính phần tử. Nếu nguồn cần truy vấn hoặc đọc trước để xác định có kết quả, **hasNext()** có thể thực hiện I/O. Điều quan trọng là không tải lặp lại cùng một phần tử khi người gọi gọi **hasNext()** nhiều lần.

## 3. Iterator biến đổi lười

Một iterator biến đổi (mapping iterator) nhận iterator nguồn và một hàm chuyển đổi. Nó chỉ áp dụng hàm khi **next()** được gọi.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Function;

public final class MappingIterator<S, T> implements Iterator<T> {
    private final Iterator<? extends S> source;
    private final Function<? super S, ? extends T> mapper;

    public MappingIterator(
            Iterator<? extends S> source,
            Function<? super S, ? extends T> mapper) {
        this.source = Objects.requireNonNull(source, "source");
        this.mapper = Objects.requireNonNull(mapper, "mapper");
    }

    @Override
    public boolean hasNext() {
        return source.hasNext();
    }

    @Override
    public T next() {
        if (!source.hasNext()) {
            throw new NoSuchElementException();
        }

        S value = source.next();
        return mapper.apply(value);
    }
}
~~~

Phương thức **hasNext()** chỉ ủy quyền cho nguồn. Nó không gọi mapper và không lấy phần tử. Phương thức **next()** lấy đúng một phần tử từ nguồn rồi chuyển đổi phần tử đó.

Ví dụ:

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

List<String> names = List.of("An", "Bình", "Chi");
AtomicInteger conversions = new AtomicInteger();

Iterator<String> labels = new MappingIterator<>(
        names.iterator(),
        name -> {
            conversions.incrementAndGet();
            return "Người dùng: " + name;
        }
);

System.out.println(conversions.get()); // 0
System.out.println(labels.hasNext());  // true
System.out.println(labels.hasNext());  // true
System.out.println(conversions.get()); // 0

System.out.println(labels.next());     // Người dùng: An
System.out.println(conversions.get()); // 1
~~~

Hai lần **hasNext()** không chạy mapper. Chỉ lần **next()** đầu tiên mới chuyển đổi An.

Thiết kế này hữu ích khi phép chuyển đổi tốn chi phí và có thể người gọi sẽ dừng sớm. Nó cũng tránh giữ danh sách các đối tượng đích đã chuyển đổi.

Nếu mapper ném ngoại lệ, phần tử nguồn đã được lấy bằng **source.next()**. Iterator này không tự động đưa phần tử trở lại nguồn. Người gọi cần xử lý ngoại lệ theo chính sách của ứng dụng.

## 4. Tạo dãy giá trị theo yêu cầu

Iterator lười cũng có thể tạo phần tử từ một quy tắc mà không cần nguồn danh sách có sẵn. Ví dụ, tạo dãy số bắt đầu từ một giá trị và tăng theo bước:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntRangeIterator implements Iterator<Integer> {
    private final long endExclusive;
    private final long step;
    private long current;

    public IntRangeIterator(int start, int endExclusive, int step) {
        if (step <= 0) {
            throw new IllegalArgumentException("step phải dương");
        }
        if (start > endExclusive) {
            throw new IllegalArgumentException("khoảng không hợp lệ");
        }

        this.current = start;
        this.endExclusive = endExclusive;
        this.step = step;
    }

    @Override
    public boolean hasNext() {
        return current < endExclusive;
    }

    @Override
    public Integer next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        int result = Math.toIntExact(current);
        current += step;
        return result;
    }
}
~~~

Cách dùng:

~~~java
Iterator<Integer> range = new IntRangeIterator(2, 11, 3);

while (range.hasNext()) {
    System.out.println(range.next());
}
~~~

Kết quả là 2, 5, 8. Các số được tạo lần lượt khi **next()** được gọi. Iterator không tạo trước một danh sách kết quả.

Một nguồn vô hạn có thể được tạo theo cùng ý tưởng. Khi đó, **hasNext()** có thể luôn trả true; người gọi phải tự giới hạn số phần tử cần lấy. Không dùng thao tác thu thập toàn bộ nguồn vô hạn vào một collection.

## 5. Tải dữ liệu theo từng trang

Một nguồn từ xa thường không trả toàn bộ dữ liệu trong một lần. API có thể trả một trang gồm các bản ghi và một cursor để yêu cầu trang tiếp theo.

Iterator phân trang có thể giữ:

- Iterator của trang hiện tại.
- Cursor dùng để tải trang tiếp theo.
- Cờ cho biết đã tải trang cuối hay chưa.
- Loader chịu trách nhiệm gọi API hoặc dịch vụ dữ liệu.

Iterator chỉ tải trang mới khi trang hiện tại đã hết và người gọi yêu cầu thêm phần tử.

Ví dụ dùng lớp Page và PageLoader:

~~~java
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class Page<T> {
    final List<T> items;
    final String nextCursor;

    Page(List<T> items, String nextCursor) {
        this.items = List.copyOf(items);
        this.nextCursor = nextCursor;
    }
}

@FunctionalInterface
interface PageLoader<T> {
    Page<T> load(String cursor);
}

final class PagedIterator<T> implements Iterator<T> {
    private final PageLoader<T> loader;

    private Iterator<T> current = Collections.emptyIterator();
    private String cursor;
    private boolean done;

    PagedIterator(PageLoader<T> loader) {
        this.loader = Objects.requireNonNull(loader);
    }

    private void loadUntilItemAvailable() {
        while (!current.hasNext() && !done) {
            Page<T> page = Objects.requireNonNull(loader.load(cursor));

            current = page.items.iterator();
            cursor = page.nextCursor;
            done = cursor == null;
        }
    }

    @Override
    public boolean hasNext() {
        loadUntilItemAvailable();
        return current.hasNext();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return current.next();
    }
}
~~~

Ví dụ sử dụng:

~~~java
PageLoader<String> loader = cursor -> {
    if (cursor == null) {
        return new Page<>(List.of("A", "B"), "page-2");
    }
    if (cursor.equals("page-2")) {
        return new Page<>(List.of("C"), null);
    }
    throw new IllegalArgumentException("Cursor không hợp lệ");
};

Iterator<String> items = new PagedIterator<>(loader);

System.out.println(items.next()); // A
System.out.println(items.next()); // B
System.out.println(items.next()); // C
System.out.println(items.hasNext()); // false
~~~

Trang đầu chỉ được tải khi người gọi yêu cầu phần tử đầu tiên. Trang thứ hai chỉ được tải sau khi A và B đã được tiêu thụ và iterator cần thêm phần tử. Nếu người gọi dừng sau B, trang thứ hai không cần tải.

Vòng lặp trong **loadUntilItemAvailable()** xử lý trang rỗng nếu cursor vẫn còn: nó tiếp tục tải trang kế tiếp cho tới khi có phần tử hoặc hết dữ liệu. Nếu API có thể trả cursor không tiến triển, nên phát hiện cursor lặp hoặc đặt giới hạn số trang rỗng liên tiếp để tránh vòng lặp vô hạn.

Ví dụ dùng **List.copyOf()**, vì vậy trang không được chứa phần tử null. Nếu API cho phép null, cần chọn cách sao chép danh sách phù hợp với hợp đồng nguồn.

Trong triển khai thực tế, cần bổ sung chính sách cho API lỗi, timeout, retry, kích thước trang và dữ liệu thay đổi giữa hai lần tải. Không để một iterator tải trang lặp vô hạn nếu server liên tục trả cursor không đổi.

## 6. Bộ đệm một phần tử khi nguồn cần đọc trước

Có những nguồn chỉ biết còn dữ liệu sau khi đọc thử. Ví dụ, iterator đọc từng dòng từ tệp cần gọi **readLine()** để xác định dòng tiếp theo. Nếu đọc dòng ngay trong **hasNext()**, phải giữ dòng đó lại để **next()** trả về.

Mẫu trạng thái:

~~~java
final class BufferedIterator<E> implements Iterator<E> {
    private final Iterator<E> source;

    private E nextElement;
    private boolean ready;
    private boolean done;

    BufferedIterator(Iterator<E> source) {
        this.source = source;
    }

    private void prepare() {
        if (ready || done) {
            return;
        }

        if (source.hasNext()) {
            nextElement = source.next();
            ready = true;
        } else {
            done = true;
        }
    }

    @Override
    public boolean hasNext() {
        prepare();
        return ready;
    }

    @Override
    public E next() {
        prepare();

        if (!ready) {
            throw new NoSuchElementException();
        }

        E result = nextElement;
        nextElement = null;
        ready = false;
        return result;
    }
}
~~~

Trong mẫu này, **hasNext()** có thể đọc trước một phần tử từ nguồn. Tuy nhiên, sau khi đã có phần tử trong bộ đệm, những lần **hasNext()** tiếp theo không đọc thêm. Phần tử chỉ được trả cho người gọi khi **next()** chạy.

Cờ **ready** tách biệt với giá trị **nextElement**, vì nguồn có thể chứa null. Cờ **done** tránh kiểm tra lại nguồn sau khi đã xác định hết dữ liệu.

Đây là kỹ thuật phù hợp cho iterator đọc tệp, đọc socket hoặc chuyển đổi định dạng nếu nguồn chỉ xác định được sự tồn tại của phần tử sau một thao tác đọc. Với nguồn có chi phí I/O, cần cân nhắc rằng lời gọi **hasNext()** có thể chặn trong lúc chờ dữ liệu.

## 7. Duyệt lười trên tệp và quản lý tài nguyên

Đọc tệp lớn theo từng dòng giúp tránh nạp toàn bộ nội dung vào bộ nhớ. Tuy nhiên, một iterator đọc tệp phải quản lý **BufferedReader** và đóng nó khi hoàn tất hoặc khi người gọi dừng sớm.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class LineIterator implements Iterator<String>, AutoCloseable {
    private final BufferedReader reader;

    private String nextLine;
    private boolean ready;
    private boolean done;
    private boolean closed;

    public LineIterator(Path path) throws IOException {
        this.reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
    }

    private void prepare() {
        if (ready || done || closed) {
            return;
        }

        try {
            nextLine = reader.readLine();

            if (nextLine == null) {
                done = true;
                close();
            } else {
                ready = true;
            }
        } catch (IOException ex) {
            done = true;
            try {
                close();
            } catch (IOException closeError) {
                ex.addSuppressed(closeError);
            }
            throw new UncheckedIOException(ex);
        }
    }

    @Override
    public boolean hasNext() {
        prepare();
        return ready;
    }

    @Override
    public String next() {
        prepare();

        if (!ready) {
            throw new NoSuchElementException();
        }

        String result = nextLine;
        nextLine = null;
        ready = false;
        return result;
    }

    @Override
    public void close() throws IOException {
        if (!closed) {
            closed = true;
            done = true;
            ready = false;
            nextLine = null;
            reader.close();
        }
    }
}
~~~

Sử dụng với try-with-resources:

~~~java
Path path = Path.of("data.txt");

try (LineIterator lines = new LineIterator(path)) {
    int count = 0;

    while (lines.hasNext() && count < 10) {
        System.out.println(lines.next());
        count++;
    }
}
~~~

Nếu tệp có hàng triệu dòng nhưng ứng dụng chỉ cần mười dòng đầu, iterator chỉ đọc tới dòng thứ mười. Khi khối try kết thúc, **close()** đóng reader ngay cả khi tệp chưa được đọc hết.

Nếu iterator tự đọc hết tệp, nó cũng đóng reader khi **readLine()** trả null. Nếu đọc gặp IOException, lỗi được bọc thành **UncheckedIOException** vì các phương thức của Iterator không khai báo checked exception; lỗi đóng tài nguyên được gắn làm suppressed exception nếu có.

Duyệt lười có thể giữ tài nguyên mở trong thời gian dài. Khi người gọi dừng sớm, phải có cách đóng tài nguyên rõ ràng. Không dựa vào garbage collector để đóng tệp, socket hoặc cursor cơ sở dữ liệu.

## 8. Lazy evaluation và side effect

Một phép tính lười được thực hiện muộn hơn so với lúc tạo iterator. Vì vậy, thời điểm chạy side effect cũng muộn hơn.

~~~java
Iterator<String> iterator = new MappingIterator<>(
        names.iterator(),
        name -> {
            auditLog(name);
            return normalize(name);
        }
);
~~~

Việc tạo iterator không ghi log. Log chỉ được ghi khi người gọi gọi **next()** và mapper xử lý phần tử.

Điều này có một số hệ quả:

- Nếu iterator không được tiêu thụ, mapper có thể không chạy lần nào.
- Nếu người gọi chỉ lấy một phần dữ liệu, side effect chỉ xảy ra cho phần đã lấy.
- Nếu người gọi tạo iterator mới và duyệt lại, mapper có thể chạy lại và lặp side effect.
- Nếu mapper đọc trạng thái bên ngoài, kết quả có thể khác giữa các lần duyệt.

Vì thế, ưu tiên mapper và predicate thuần: cùng một đầu vào cho cùng một kết quả, không ghi dữ liệu, không gửi thông báo và không phụ thuộc trạng thái thay đổi bên ngoài.

Nếu phải thực hiện side effect, hãy xác định rõ thao tác được kích hoạt khi **next()** trả phần tử hay khi dữ liệu nguồn được tải. Không giả định tạo iterator đã thực hiện công việc.

## 9. Lỗi xuất hiện tại thời điểm sử dụng

Với xử lý lười, lỗi có thể không xuất hiện khi tạo iterator. Nó xuất hiện khi người gọi yêu cầu phần tử làm phát sinh lỗi.

~~~java
Iterator<Integer> values = new MappingIterator<>(
        List.of("10", "20", "bad", "40").iterator(),
        Integer::parseInt
);

System.out.println("Iterator đã tạo");

System.out.println(values.next()); // 10
System.out.println(values.next()); // 20
System.out.println(values.next()); // NumberFormatException
~~~

Việc tạo iterator không chuyển đổi chuỗi. Hai lần next đầu chuyển đổi thành công. Lần tiếp theo gặp "bad" và ném **NumberFormatException**.

Đối với iterator tải dữ liệu từ API, lỗi mạng hoặc lỗi xác thực cũng có thể xuất hiện khi gọi **hasNext()** hoặc **next()**, tùy thiết kế có tải trước hay không.

Không nên bắt mọi ngoại lệ rồi trả về false từ **hasNext()**. False có nghĩa iterator đã xác định không còn phần tử; lỗi tải dữ liệu có nghĩa chưa thể xác định kết quả. Nếu biến lỗi thành false, ứng dụng có thể hiểu nhầm dữ liệu bị thiếu là nguồn đã kết thúc bình thường.

Hãy chọn chính sách rõ ràng:

- Truyền ngoại lệ để người gọi xử lý.
- Bọc checked exception trong một unchecked exception có nguyên nhân gốc.
- Dùng kiểu kết quả thể hiện lỗi nếu API nghiệp vụ cần tiếp tục xử lý theo từng bản ghi.
- Chỉ retry lỗi có thể thử lại và có chính sách giới hạn thời gian, số lần thử.

## 10. Nguồn một lần và khả năng duyệt lại

Một **Iterable** thường cung cấp iterator mới qua mỗi lần gọi **iterator()**. Tuy nhiên, điều đó không có nghĩa mọi nguồn dữ liệu đều có thể phát lại cùng dữ liệu.

Một danh sách trong bộ nhớ có thể tạo nhiều iterator độc lập:

~~~java
List<String> names = List.of("An", "Bình");

Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();
~~~

Hai iterator bắt đầu từ đầu danh sách.

Ngược lại, một nguồn đọc socket hoặc cursor kết quả cơ sở dữ liệu có thể chỉ tiêu thụ được một lần. Nếu đóng gói nguồn đó trong một Iterable và trả lại cùng một iterator, lần duyệt thứ hai có thể nhận iterator đã ở cuối hoặc đã đóng.

Thiết kế API cần làm rõ:

- Mỗi lần gọi **iterator()** có mở một kết nối hoặc truy vấn mới không?
- Nguồn có thể được đọc lại hay chỉ dùng một lần?
- Ai sở hữu và đóng tài nguyên?
- Nếu iterator chưa được tiêu thụ hết, tài nguyên được giải phóng thế nào?
- Có cho phép hai iterator cùng đọc một nguồn hay không?

Không nên triển khai **Iterable** nếu không thể đáp ứng kỳ vọng sử dụng của API mà không mô tả rõ giới hạn. Với nguồn một lần, có thể trả trực tiếp một **Iterator** hoặc một abstraction có **close()** và hợp đồng vòng đời rõ ràng.

## 11. Kiểm thử tính lười bằng JUnit 5

Kiểm thử nên đo thời điểm phép tính hoặc tải dữ liệu xảy ra. Một cách đơn giản là dùng **AtomicInteger** để đếm số lần mapper chạy.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LazyIterationTest {

    @Test
    void mappingRunsOnlyWhenNextIsCalled() {
        AtomicInteger calls = new AtomicInteger();

        Iterator<Integer> iterator = new MappingIterator<>(
                List.of(1, 2, 3).iterator(),
                value -> {
                    calls.incrementAndGet();
                    return value * 10;
                }
        );

        assertEquals(0, calls.get());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(0, calls.get());

        assertEquals(10, iterator.next());
        assertEquals(1, calls.get());

        assertEquals(20, iterator.next());
        assertEquals(2, calls.get());
    }

    @Test
    void stoppingEarlyDoesNotMapRemainingElements() {
        AtomicInteger calls = new AtomicInteger();

        Iterator<Integer> iterator = new MappingIterator<>(
                List.of(1, 2, 3, 4, 5).iterator(),
                value -> {
                    calls.incrementAndGet();
                    return value * 2;
                }
        );

        assertEquals(2, iterator.next());
        assertEquals(1, calls.get());

        assertEquals(4, iterator.next());
        assertEquals(2, calls.get());
    }

    @Test
    void mappingPreservesSourceOrderAndCount() {
        Iterator<String> iterator = new MappingIterator<>(
                List.of(1, 2, 3).iterator(),
                value -> "item-" + value
        );

        List<String> actual = new ArrayList<>();
        while (iterator.hasNext()) {
            actual.add(iterator.next());
        }

        assertEquals(
                List.of("item-1", "item-2", "item-3"),
                actual
        );
    }

    @Test
    void nextAfterSourceExhaustionThrows() {
        Iterator<Integer> iterator = new MappingIterator<>(
                List.<Integer>of().iterator(),
                value -> value * 2
        );

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void mapperFailureAppearsWhenElementIsRequested() {
        Iterator<Integer> iterator = new MappingIterator<>(
                List.of("1", "bad", "3").iterator(),
                Integer::parseInt
        );

        assertEquals(1, iterator.next());

        assertThrows(
                NumberFormatException.class,
                iterator::next
        );
    }

    @Test
    void pagedIteratorLoadsNextPageOnlyWhenNeeded() {
        AtomicInteger pageLoads = new AtomicInteger();

        PageLoader<String> loader = cursor -> {
            pageLoads.incrementAndGet();

            if (cursor == null) {
                return new Page<>(List.of("A", "B"), "next");
            }
            return new Page<>(List.of("C"), null);
        };

        Iterator<String> iterator = new PagedIterator<>(loader);

        assertEquals(0, pageLoads.get());

        assertEquals("A", iterator.next());
        assertEquals(1, pageLoads.get());

        assertEquals("B", iterator.next());
        assertEquals(1, pageLoads.get());

        assertEquals("C", iterator.next());
        assertEquals(2, pageLoads.get());

        assertFalse(iterator.hasNext());
        assertEquals(2, pageLoads.get());
    }
}
~~~

Các kiểm thử xác nhận:

- Tạo iterator không chạy mapper.
- Gọi **hasNext()** không chạy mapper trong MappingIterator.
- Mỗi lần **next()** thành công chỉ chạy mapper một lần.
- Dừng sớm không chuyển đổi phần tử còn lại.
- Thứ tự và số lượng kết quả được giữ nguyên.
- Lỗi mapper xuất hiện tại thời điểm yêu cầu phần tử tương ứng.
- Trang tiếp theo chỉ được tải khi trang hiện tại đã hết và cần thêm dữ liệu.

Kiểm thử phân trang ở trên dùng loader đồng bộ và nguồn ổn định. Với API thực tế, nên bổ sung kiểm thử timeout, lỗi mạng, trang rỗng, cursor lặp, retry và việc đóng tài nguyên.

## 12. Độ phức tạp và các đánh đổi

Iterator biến đổi lười có thể dùng bộ nhớ phụ **O(1)** vì chỉ giữ iterator nguồn và mapper. Iterator tải trang giữ một trang hiện tại, nên bộ nhớ phụ là **O(p)** với p là kích thước trang. Iterator đọc tệp giữ một dòng đệm và bộ đọc, ngoài bộ đệm nội bộ của reader.

Chi phí thời gian phụ thuộc vào ranh giới tải:

- MappingIterator có chi phí O(1) ngoài chi phí của mapper cho mỗi next.
- Iterator dãy số có chi phí O(1) để tạo mỗi phần tử.
- PagedIterator có thể có chi phí mạng cao ở lần gọi hasNext/next kích hoạt tải trang.
- Iterator đọc tệp có thể chặn trong lúc đọc dữ liệu.

Duyệt lười giảm công việc không cần thiết khi người gọi dừng sớm. Đổi lại, chi phí và lỗi được chuyển tới thời điểm tiêu thụ. Nếu cùng một phần tử cần dùng nhiều lần, cần quyết định có cache kết quả hay tính lại. Cache giúp tránh tính lặp nhưng tăng bộ nhớ và đặt ra câu hỏi về hiệu lực dữ liệu.

Không có một chính sách duyệt lười phù hợp mọi nguồn. Hãy chọn kích thước bộ đệm, cách retry, thời điểm đóng tài nguyên và khả năng duyệt lại theo yêu cầu của nguồn dữ liệu.

## 13. Checklist khi thiết kế iterator lười

1. Phần tử được tính hoặc tải ở **hasNext()** hay **next()**?
2. Việc tạo iterator có thực hiện I/O hoặc phép tính tốn kém không?
3. Nếu hasNext() phải đọc trước, phần tử đã đọc có được lưu để next() trả lại không?
4. Gọi hasNext() nhiều lần có tải lại cùng phần tử hoặc cùng trang không?
5. Nếu người gọi dừng sớm, các phần tử chưa yêu cầu có được tránh tính không?
6. Nguồn có thể dùng lại hay chỉ tiêu thụ một lần?
7. Ai sở hữu và đóng tài nguyên như tệp, socket hoặc cursor cơ sở dữ liệu?
8. Lỗi xuất hiện tại thời điểm nào và có được phân biệt với trạng thái hết dữ liệu không?
9. Mapper hoặc predicate có side effect khiến việc duyệt lại gây tác dụng phụ lặp không?
10. Bộ đệm có giới hạn và có xử lý được null nếu nguồn cho phép không?
11. API phân trang có thể trả trang rỗng hoặc cursor không tiến triển không?
12. Kiểm thử đã xác minh rằng phép tính và tải dữ liệu chỉ diễn ra khi cần chưa?

## Tự đánh giá

1. Duyệt lười khác tạo trước toàn bộ danh sách kết quả ở điểm nào?
2. Vì sao MappingIterator có thể để **hasNext()** chỉ ủy quyền cho nguồn?
3. Trong MappingIterator, khi nào mapper được gọi?
4. Khi nguồn chỉ xác định còn dữ liệu sau khi đọc, vì sao iterator cần bộ đệm?
5. Vì sao iterator phân trang chỉ tải trang tiếp theo khi trang hiện tại đã hết?
6. Khi người gọi dừng sớm, duyệt lười tiết kiệm những loại chi phí nào?
7. Vì sao iterator đọc tệp cần cơ chế đóng tài nguyên?
8. Lỗi trong phép tính lười thường xuất hiện ở thời điểm nào?
9. Vì sao không nên biến lỗi tải dữ liệu thành kết quả **hasNext() == false**?
10. Tại sao một nguồn dữ liệu lười có thể không hỗ trợ duyệt lại?
11. Bộ nhớ phụ của iterator biến đổi và iterator phân trang phụ thuộc vào yếu tố nào?
12. Cần kiểm thử điều gì để chứng minh dữ liệu chỉ được tính hoặc tải khi người gọi yêu cầu?

**Gợi ý trả lời:** Duyệt lười trì hoãn việc tạo phần tử tới khi người gọi yêu cầu; nó tránh tạo trước dữ liệu chưa dùng. MappingIterator có thể kiểm tra nguồn bằng hasNext() và chỉ chạy mapper trong next(). Nếu nguồn cần đọc trước để xác định còn phần tử, iterator phải lưu kết quả vào bộ đệm để không làm mất phần tử. Iterator phân trang tải trang mới khi trang hiện tại hết và có yêu cầu thêm. Dừng sớm giúp tránh phép tính, I/O và cấp phát cho phần tử chưa dùng. Iterator đọc tệp phải đóng reader khi hết hoặc khi người gọi dừng. Lỗi thường xuất hiện lúc hasNext() hoặc next() kích hoạt tính/tải; không được nhầm lỗi với hết dữ liệu. Nguồn socket hoặc cursor có thể chỉ dùng một lần. Kiểm thử nên đếm số lần mapper hoặc loader chạy và xác minh các lời gọi kiểm tra không kích hoạt công việc thừa.
