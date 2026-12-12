# Iterator ánh xạ kiểu phần tử và truyền ngoại lệ từ hàm chuyển đổi

## Mục tiêu

Sau bài học này, bạn có thể:

- Giải thích cách mapping iterator chuyển phần tử kiểu nguồn `S` thành giá trị kiểu đích `T` mà không tạo collection trung gian.
- Thiết kế adapter bằng `Function<? super S, ? extends T>`.
- Phân biệt kiểm tra phần tử kế tiếp với thực hiện phép chuyển đổi.
- Xác định cách ngoại lệ từ iterator nguồn và mapper được truyền tới mã gọi.
- Hiểu giới hạn checked exception của `Iterator.next()`.
- Chọn giữa truyền runtime exception, bọc checked exception hoặc dùng cursor riêng.
- Kiểm thử tính lazy, thứ tự, null, trạng thái hết phần tử và lỗi mapper.

## Bài toán: duyệt một kiểu nhưng trả về kiểu khác

Một collection có thể lưu đối tượng `Customer`, trong khi màn hình chỉ cần tên hiển thị. Ta có thể tạo danh sách tên mới trước khi hiển thị, nhưng cách đó cần cấp phát và lưu thêm toàn bộ kết quả.

Một lựa chọn khác là tạo iterator adapter. Adapter giữ iterator nguồn và một hàm chuyển đổi. Mỗi khi mã khách gọi `next()`, adapter lấy một phần tử nguồn, áp dụng hàm chuyển đổi rồi trả về kết quả.

~~~text
Iterator<Customer>
       |
       | next() -> Customer
       v
  MappingIterator
       |
       | mapper.apply(customer)
       v
     String
       |
       v
Iterator<String>
~~~

Ví dụ:

~~~java
List<Customer> customers = loadCustomers();

Iterator<String> displayNames =
    new MappingIterator<>(
        customers.iterator(),
        Customer::displayName
    );

while (displayNames.hasNext()) {
    System.out.println(displayNames.next());
}
~~~

Mã khách chỉ nhìn thấy `Iterator<String>`. Nó không cần biết iterator nguồn đang duyệt `Customer`, cũng không cần tạo một `List<String>` trung gian.

Đây là một dạng adapter iterator: adapter giữ giao diện duyệt chuẩn của Java, đồng thời thay đổi kiểu giá trị được trả về.

## Hợp đồng kiểu của mapping iterator

Một thiết kế tổng quát nhận hai đối số:

- Iterator nguồn có thể trả về `S` hoặc một kiểu con của `S`.
- Hàm chuyển đổi nhận `S` hoặc một kiểu cha của `S`, sau đó trả về `T` hoặc một kiểu con của `T`.

Chữ ký phù hợp là:

~~~java
Iterator<? extends S> source
Function<? super S, ? extends T> mapper
~~~

Các wildcard thể hiện hai chiều tương thích:

| Thành phần | Ý nghĩa | Lý do |
|---|---|---|
| `Iterator<? extends S>` | Iterator nguồn trả về `S` hoặc kiểu con của `S`. | Adapter chỉ đọc phần tử nguồn, nên có thể nhận iterator của kiểu con. |
| `Function<? super S, ? extends T>` | Hàm có thể nhận `S` hoặc kiểu cha của `S` và trả `T` hoặc kiểu con của `T`. | Hàm tổng quát hơn vẫn xử lý được phần tử nguồn; kết quả cụ thể hơn vẫn gán được cho `T`. |

Ví dụ, hàm nhận `CharSequence` có thể xử lý phần tử nguồn kiểu `String`. Hàm trả về `StringBuilder` cũng có thể cung cấp kết quả cho kiểu đích `CharSequence`.

~~~java
Iterator<String> source = List.of("An", "Binh").iterator();

Function<CharSequence, StringBuilder> toBuilder =
    value -> new StringBuilder(value);

Iterator<CharSequence> result =
    new MappingIterator<>(source, toBuilder);
~~~

Nếu bỏ wildcard và chỉ nhận `Function<S, T>`, API sẽ kém linh hoạt hơn khi hàm có kiểu tham số rộng hơn hoặc kiểu kết quả cụ thể hơn.

## Cài đặt MappingIterator

Phiên bản đầu tiên chỉ hỗ trợ đọc. Nó không lưu toàn bộ kết quả đã chuyển đổi; mỗi lần gọi `next()` mới thực hiện chuyển đổi cho một phần tử.

~~~java
import java.util.Iterator;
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
        S value = source.next();
        return mapper.apply(value);
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "MappingIterator chỉ hỗ trợ đọc"
        );
    }
}
~~~

Có bốn điểm quan trọng:

1. Adapter giữ tham chiếu đến iterator nguồn, không sao chép collection.
2. `hasNext()` chỉ hỏi nguồn còn phần tử hay không. Nó không gọi mapper.
3. `next()` lấy phần tử nguồn rồi gọi mapper đúng một lần cho phần tử đó.
4. `remove()` được chủ động từ chối để adapter không phải giải quyết việc xóa phần tử nguồn khi chuyển đổi thất bại.

Nếu nguồn đã hết, `source.next()` ném `NoSuchElementException` theo hợp đồng iterator. Adapter không dùng null làm tín hiệu kết thúc.

### Tạo factory method

Có thể cung cấp phương thức tiện ích để mã gọi không cần viết trực tiếp tên lớp:

~~~java
import java.util.Iterator;
import java.util.function.Function;

public final class Iterators {
    private Iterators() {
    }

    public static <S, T> Iterator<T> map(
            Iterator<? extends S> source,
            Function<? super S, ? extends T> mapper) {

        return new MappingIterator<>(source, mapper);
    }
}
~~~

Cách dùng:

~~~java
Iterator<String> names = Iterators.map(
    customers.iterator(),
    Customer::displayName
);
~~~

Factory method giữ kiểu trả về là `Iterator<T>`. Mã khách phụ thuộc vào hợp đồng chuẩn, không phụ thuộc lớp triển khai `MappingIterator`.

## Chuyển đổi lazy: mapper chỉ chạy khi next() được gọi

Mapping iterator là lazy vì nó không thực hiện chuyển đổi cho toàn bộ phần tử ngay khi được tạo.

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

List<Integer> numbers = List.of(2, 4, 6);
AtomicInteger calls = new AtomicInteger();

Iterator<String> labels = new MappingIterator<>(
    numbers.iterator(),
    number -> {
        calls.incrementAndGet();
        return "item-" + number;
    }
);

System.out.println(calls.get()); // 0
System.out.println(labels.hasNext()); // true
System.out.println(calls.get()); // 0

System.out.println(labels.next()); // item-2
System.out.println(calls.get()); // 1
~~~

Trình tự này có ý nghĩa:

- Tạo adapter không duyệt nguồn.
- Gọi `hasNext()` không thực hiện chuyển đổi.
- Mỗi lần `next()` thành công qua mapper tạo một kết quả.
- Nếu mã khách chỉ cần vài phần tử đầu, các phần tử còn lại không bị chuyển đổi.

Lazy mapping hữu ích khi nguồn lớn, phép chuyển đổi tốn chi phí hoặc mã khách có thể dừng duyệt sớm. Nó cũng có nghĩa kết quả được tạo theo yêu cầu; mapper không chạy trước để phát hiện mọi lỗi.

## Ngoại lệ từ mapper được truyền như thế nào?

`Function.apply()` không khai báo checked exception. Tuy vậy, hàm chuyển đổi có thể ném runtime exception như `IllegalArgumentException`, `NullPointerException` hoặc một lớp con của `RuntimeException`.

Trong cài đặt đơn giản, adapter không bắt ngoại lệ:

~~~java
@Override
public T next() {
    S value = source.next();
    return mapper.apply(value);
}
~~~

Do không có khối catch, runtime exception từ mapper được truyền nguyên trạng tới mã gọi. Adapter không đổi loại ngoại lệ, không bọc nó trong ngoại lệ khác và không âm thầm bỏ qua phần tử lỗi.

Ví dụ:

~~~java
List<String> codes = List.of("A12", "B-INVALID", "C30");

Iterator<Integer> lengths = new MappingIterator<>(
    codes.iterator(),
    code -> {
        if (code.startsWith("B-")) {
            throw new IllegalArgumentException(
                "Mã không hợp lệ: " + code
            );
        }
        return code.length();
    }
);

System.out.println(lengths.next()); // 3
System.out.println(lengths.next()); // IllegalArgumentException
~~~

Mã gọi có thể bắt ngoại lệ đúng loại tại ranh giới phù hợp:

~~~java
try {
    int length = lengths.next();
    process(length);
} catch (IllegalArgumentException exception) {
    logInvalidInput(exception.getMessage());
}
~~~

Không nên bắt mọi `RuntimeException` rồi trả về null hoặc giá trị mặc định nếu hợp đồng không quy định rõ cách phục hồi. Cách đó che giấu lỗi chuyển đổi và khiến mã gọi khó phân biệt dữ liệu hợp lệ với dữ liệu thay thế.

### Ngoại lệ từ iterator nguồn cũng được truyền tiếp

Mapper không phải nơi duy nhất có thể phát sinh ngoại lệ. `source.hasNext()` hoặc `source.next()` cũng có thể ném ngoại lệ theo hợp đồng của nguồn, ví dụ `ConcurrentModificationException` từ iterator fail-fast.

Adapter đơn giản chỉ chuyển tiếp các lời gọi, nên ngoại lệ nguồn cũng đi tới mã gọi:

~~~java
@Override
public boolean hasNext() {
    return source.hasNext();
}

@Override
public T next() {
    S value = source.next();
    return mapper.apply(value);
}
~~~

Không nên chuyển mọi ngoại lệ nguồn thành một lỗi mapper chung. Hai nguyên nhân có ý nghĩa khác nhau:

- Nguồn lỗi khi truy cập hoặc phát hiện thay đổi.
- Mapper lỗi khi chuyển đổi một giá trị đã lấy được.

Giữ nguyên ngoại lệ giúp mã gọi chọn cách xử lý đúng.

## Điều gì xảy ra khi mapper thất bại?

Một chi tiết quan trọng của chuyển đổi lazy là nguồn đã tiến lên trước khi mapper chạy:

~~~java
S value = source.next();
return mapper.apply(value);
~~~

Nếu `source.next()` trả về phần tử nhưng `mapper.apply(value)` ném ngoại lệ, phần tử nguồn đó đã được tiêu thụ khỏi vị trí iterator. Adapter không thể tự quay ngược iterator nguồn để thử lại cùng phần tử.

Ví dụ:

~~~java
Iterator<Integer> source = List.of(1, 2, 3).iterator();

Iterator<Integer> mapped = new MappingIterator<>(
    source,
    value -> {
        if (value == 1) {
            throw new IllegalStateException("Không ánh xạ được 1");
        }
        return value * 10;
    }
);

mapped.next(); // Ném IllegalStateException; nguồn đã đi qua 1
mapped.next(); // Trả 20
~~~

Hành vi này cần được ghi rõ trong tài liệu adapter: mapper chạy sau khi nguồn đã trả phần tử; lỗi mapper không hoàn tác trạng thái nguồn.

Nếu ứng dụng cần thử lại phần tử lỗi, nó phải chọn một thiết kế khác, chẳng hạn:

- Lưu giá trị nguồn vừa lấy vào bộ đệm và chỉ bỏ bộ đệm sau khi chuyển đổi thành công.
- Dùng nguồn có khả năng replay hoặc đánh dấu/khôi phục vị trí.
- Tách việc đọc và xác nhận tiêu thụ thành hai thao tác rõ ràng.

Bộ đệm retry cần định nghĩa thêm trạng thái: phần tử nào đang chờ chuyển đổi, mapper có được gọi lại hay không, và điều gì xảy ra nếu mapper có side effect. Không nên thêm retry ngầm vào iterator tổng quát vì mapper có thể không idempotent.

## hasNext() không nên thực hiện phép chuyển đổi

Một mapping iterator đơn giản để `hasNext()` chỉ chuyển tiếp tới nguồn. Điều này tránh hai vấn đề:

1. Gọi `hasNext()` nhiều lần không làm mapper chạy lặp.
2. Nếu mapper có lỗi hoặc side effect, lỗi chỉ xuất hiện tại thao tác thực sự lấy giá trị qua `next()`.

Ví dụ kiểm tra:

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger mappedCount = new AtomicInteger();

Iterator<Integer> mapped = new MappingIterator<>(
    List.of(10, 20).iterator(),
    value -> {
        mappedCount.incrementAndGet();
        return value / 10;
    }
);

mapped.hasNext();
mapped.hasNext();

System.out.println(mappedCount.get()); // 0

mapped.next();

System.out.println(mappedCount.get()); // 1
~~~

Một adapter khác có thể chủ động cache kết quả để hỗ trợ lọc, lookahead hoặc peek. Khi đó, nó cần trạng thái đệm và phải bảo đảm `hasNext()` không làm mất hoặc chuyển đổi lặp một phần tử. Đó là chiến lược riêng, không nên trộn vào mapping iterator một-một cơ bản.

## Phân biệt mapping với filtering

Mapping và filtering đều có thể tạo iterator adapter, nhưng hợp đồng khác nhau:

| Adapter | Quan hệ số lượng | Vai trò của hasNext() |
|---|---|---|
| Mapping | Mỗi phần tử nguồn tạo một kết quả nếu mapper hoàn tất thành công. | Chuyển tiếp `source.hasNext()`. |
| Filtering | Chỉ trả phần tử nguồn thỏa điều kiện. | Có thể phải đọc trước và cache phần tử phù hợp. |

Mapping không cần tìm kiếm phần tử kế tiếp phù hợp; nó biết mỗi lần `next()` tương ứng với đúng một phần tử nguồn. Filtering thường phải tiêu thụ nhiều phần tử nguồn trong `hasNext()` để tìm phần tử thỏa predicate.

Không nên dùng mapper trả null để biểu diễn "bỏ qua phần tử". Null có thể là kết quả hợp lệ. Nếu cần bỏ qua phần tử, hãy tạo filtering iterator với predicate và hợp đồng riêng.

## Checked exception và giới hạn của Iterator

Một điểm quan trọng của Java là `Iterator.next()` không khai báo checked exception tùy ý. Khi một lớp triển khai `Iterator<T>`, phương thức override không thể thêm checked exception rộng hơn vào chữ ký.

Vì vậy, `Function<S, T>` không thể khai báo `throws IOException` trong `apply()`. Có ba hướng thiết kế thường dùng.

### Hướng 1: bọc checked exception trong unchecked exception

Nếu API cần giữ giao diện `Iterator<T>`, mapper có thể bọc checked exception bằng ngoại lệ unchecked có nguyên nhân gốc.

Với I/O, Java có sẵn `UncheckedIOException`:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

Function<Path, String> readText = path -> {
    try {
        return Files.readString(path);
    } catch (IOException exception) {
        throw new UncheckedIOException(exception);
    }
};
~~~

Mã gọi vẫn có thể bắt ngoại lệ unchecked và lấy nguyên nhân:

~~~java
try {
    String content = readText.apply(path);
} catch (UncheckedIOException exception) {
    IOException cause = exception.getCause();
    reportReadFailure(cause);
}
~~~

Ưu điểm là adapter tiếp tục tương thích với `Iterator<T>`, enhanced for và các API Java nhận iterator. Nhược điểm là checked exception được chuyển thành unchecked exception; người gọi không còn được trình biên dịch buộc phải xử lý nó.

Với lỗi nghiệp vụ, có thể tạo `MappingException extends RuntimeException` và đặt checked exception gốc vào cause.

### Hướng 2: tạo giao diện cursor có checked exception

Nếu checked exception là phần quan trọng của hợp đồng, không nên ép nó vào `Iterator<T>`. Có thể định nghĩa một giao diện riêng:

~~~java
import java.util.NoSuchElementException;

@FunctionalInterface
interface CheckedFunction<S, T, E extends Exception> {
    T apply(S value) throws E;
}

interface CheckedIterator<T, E extends Exception> {
    boolean hasNext();
    T next() throws E;
}
~~~

Adapter tương ứng:

~~~java
import java.util.Iterator;
import java.util.Objects;
import java.util.NoSuchElementException;

final class CheckedMappingIterator<S, T, E extends Exception>
        implements CheckedIterator<T, E> {

    private final Iterator<? extends S> source;
    private final CheckedFunction<? super S, ? extends T, E> mapper;

    CheckedMappingIterator(
            Iterator<? extends S> source,
            CheckedFunction<? super S, ? extends T, E> mapper) {

        this.source = Objects.requireNonNull(source);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public boolean hasNext() {
        return source.hasNext();
    }

    @Override
    public T next() throws E {
        if (!source.hasNext()) {
            throw new NoSuchElementException();
        }

        S value = source.next();
        return mapper.apply(value);
    }
}
~~~

Mã gọi phải xử lý checked exception theo kiểu đã khai báo:

~~~java
CheckedIterator<String, IOException> texts =
    new CheckedMappingIterator<>(
        paths.iterator(),
        path -> Files.readString(path)
    );

while (texts.hasNext()) {
    try {
        String text = texts.next();
        process(text);
    } catch (IOException exception) {
        reportReadFailure(exception);
    }
}
~~~

Giao diện này không triển khai `Iterator<T>`, nên không dùng trực tiếp trong enhanced for. Đổi lại, chữ ký thể hiện rõ lỗi checked có thể phát sinh.

Trong ví dụ, iterator nguồn vẫn là iterator thường; chỉ mapper khai báo checked exception. Nếu thao tác lấy dữ liệu nguồn cũng có thể phát sinh checked exception, cần thiết kế một cursor nguồn có chữ ký tương ứng thay vì cố dùng `Iterator`.

### Hướng 3: biểu diễn lỗi thành một giá trị kết quả

Một số ứng dụng muốn bỏ qua bản ghi không hợp lệ hoặc chuyển nó thành kết quả lỗi có kiểu rõ ràng. Khi đó mapper có thể trả về kiểu kết quả như `Result<T>` hoặc `Either<Error, T>` thay vì ném ngoại lệ.

~~~java
Iterator<Result<CustomerView>> views =
    Iterators.map(
        customers.iterator(),
        customer -> validateAndCreateView(customer)
    );
~~~

Cách này phù hợp khi lỗi là một phần bình thường của dữ liệu đầu vào và ứng dụng cần tiếp tục duyệt. Tuy nhiên, nó thay đổi kiểu kết quả của iterator; mã khách phải kiểm tra trạng thái thành công hoặc thất bại của từng kết quả.

Không nên biến mọi ngoại lệ thành giá trị lỗi nếu lỗi đó biểu thị sự cố nghiêm trọng như hỏng trạng thái nguồn hoặc lỗi lập trình.

## Mapping iterator có thể giữ hay từ chối remove()?

Một adapter phải quyết định rõ `remove()` có tác động tới iterator nguồn hay không.

Phiên bản trong bài từ chối thao tác:

~~~java
@Override
public void remove() {
    throw new UnsupportedOperationException(
        "MappingIterator chỉ hỗ trợ đọc"
    );
}
~~~

Lựa chọn này đơn giản và tránh mơ hồ khi mapper thất bại. Nếu adapter chuyển đổi phần tử nguồn nhưng mapper ném ngoại lệ sau khi nguồn đã tiến, mã khách không có một giá trị đích thành công để xác định thao tác xóa nên áp dụng cho phần tử nào.

Có thể thiết kế mapping iterator hỗ trợ remove bằng cách ủy quyền `source.remove()` sau lần `next()` thành công gần nhất. Nhưng khi đó cần xác định đầy đủ:

- Chỉ được xóa một lần cho mỗi lần `next()` thành công.
- Gọi remove trước next hoặc gọi lặp lại phải tuân thủ `IllegalStateException`.
- Sau khi mapper thất bại, phần tử nguồn đã tiêu thụ có được xem là phần tử cuối cùng có thể xóa không?
- Adapter có cần vô hiệu hóa remove sau lỗi chuyển đổi không?
- Nếu nguồn không hỗ trợ remove, ngoại lệ nào được truyền ra?

Đừng chỉ viết `source.remove()` mà không xác định các trạng thái này. Hãy bắt đầu với adapter chỉ đọc nếu nhu cầu nghiệp vụ không yêu cầu chỉnh sửa nguồn.

## Giữ nguyên thứ tự và chính sách của iterator nguồn

Mapping iterator một-một giữ nguyên số lần lấy phần tử và thứ tự nguồn, miễn mapper hoàn tất thành công:

~~~text
Nguồn:       A  -> B  -> C
Mapper:      f     f     f
Kết quả:    f(A)->f(B)->f(C)
~~~

Adapter không tự sắp xếp, không lọc và không tạo snapshot. Vì thế:

- Nếu nguồn là iterator fail-fast, adapter vẫn có thể truyền `ConcurrentModificationException` từ nguồn.
- Nếu nguồn là snapshot iterator, adapter chuyển đổi các phần tử trong snapshot đó.
- Nếu nguồn là weakly consistent iterator, adapter kế thừa chính sách quan sát cập nhật của nguồn.
- Nếu nguồn có thứ tự không xác định, mapping không làm thứ tự đó trở thành ổn định.

Mapping cũng không làm iterator nguồn thread-safe. Nếu hai luồng cùng gọi `next()` trên một adapter mà nguồn không hỗ trợ truy cập đồng thời, adapter không tự thêm cơ chế khóa.

## Kiểm thử mapping iterator

Kiểm thử cần xác nhận cả kết quả và thời điểm mapper được gọi.

Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class MappingIteratorTest {

    @Test
    void mapsEachSourceElementInOrder() {
        Iterator<Integer> source = List.of(2, 4, 6).iterator();
        Iterator<String> mapped =
            new MappingIterator<>(source, value -> "n=" + value);

        assertEquals("n=2", mapped.next());
        assertEquals("n=4", mapped.next());
        assertEquals("n=6", mapped.next());
        assertFalse(mapped.hasNext());
        assertThrows(NoSuchElementException.class, mapped::next);
    }

    @Test
    void conversionIsLazyAndHasNextDoesNotCallMapper() {
        AtomicInteger calls = new AtomicInteger();

        Iterator<Integer> mapped = new MappingIterator<>(
            List.of(10, 20).iterator(),
            value -> {
                calls.incrementAndGet();
                return value / 10;
            }
        );

        assertEquals(0, calls.get());
        assertTrue(mapped.hasNext());
        assertTrue(mapped.hasNext());
        assertEquals(0, calls.get());

        assertEquals(1, mapped.next());
        assertEquals(1, calls.get());
    }

    @Test
    void mapperRuntimeExceptionIsPropagatedUnchanged() {
        IllegalArgumentException expected =
            new IllegalArgumentException("bad source value");

        Iterator<Integer> mapped = new MappingIterator<>(
            List.of(1).iterator(),
            value -> {
                throw expected;
            }
        );

        IllegalArgumentException actual = assertThrows(
            IllegalArgumentException.class,
            mapped::next
        );

        assertSame(expected, actual);
    }

    @Test
    void sourceAdvancesWhenMapperThrows() {
        Iterator<Integer> mapped = new MappingIterator<>(
            List.of(1, 2).iterator(),
            value -> {
                if (value == 1) {
                    throw new IllegalStateException("cannot map one");
                }
                return value * 10;
            }
        );

        assertThrows(IllegalStateException.class, mapped::next);

        // Phần tử nguồn 1 đã được lấy; lần tiếp theo nhận 2.
        assertEquals(20, mapped.next());
    }

    @Test
    void nullMappingResultIsAValidElement() {
        Iterator<String> mapped = new MappingIterator<>(
            List.of("skip", "keep").iterator(),
            value -> value.equals("skip") ? null : value
        );

        assertTrue(mapped.hasNext());
        assertNull(mapped.next());
        assertEquals("keep", mapped.next());
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        Iterator<Integer> mapped = new MappingIterator<>(
            List.of(1, 2).iterator(),
            value -> value * 10
        );

        assertEquals(10, mapped.next());
        assertThrows(
            UnsupportedOperationException.class,
            mapped::remove
        );
    }

    @Test
    void emptySourceDoesNotCallMapper() {
        AtomicInteger calls = new AtomicInteger();

        Iterator<Integer> mapped = new MappingIterator<>(
            List.<Integer>of().iterator(),
            value -> {
                calls.incrementAndGet();
                return value;
            }
        );

        assertFalse(mapped.hasNext());
        assertThrows(NoSuchElementException.class, mapped::next);
        assertEquals(0, calls.get());
    }

    @Test
    void mapperCanAcceptSupertypeAndReturnSubtype() {
        Iterator<String> source = List.of("An", "Binh").iterator();

        Function<CharSequence, StringBuilder> mapper =
            value -> new StringBuilder(value);

        Iterator<CharSequence> mapped =
            new MappingIterator<>(source, mapper);

        assertEquals("An", mapped.next().toString());
        assertEquals("Binh", mapped.next().toString());
    }
}
~~~

Các kiểm thử này xác minh:

1. Giá trị được chuyển đổi theo đúng thứ tự nguồn.
2. Mapper chỉ chạy khi `next()` được gọi, không chạy trong `hasNext()`.
3. Runtime exception được truyền nguyên đối tượng tới mã gọi.
4. Nguồn đã tiến qua phần tử khi mapper ném ngoại lệ; adapter không tự rollback.
5. Kết quả null được xem là giá trị phần tử hợp lệ, không phải tín hiệu hết iterator.
6. `remove()` bị từ chối rõ ràng.
7. Nguồn rỗng không gọi mapper và `next()` ném `NoSuchElementException`.
8. Generic variance cho phép hàm nhận kiểu cha và trả kiểu con.

Các đoạn kiểm thử có thể đặt trong cùng package với `MappingIterator` hoặc bổ sung import lớp adapter theo cấu trúc dự án.

## Checklist khi thiết kế iterator chuyển đổi

Trước khi công bố adapter mapping, hãy xác nhận:

- Kiểu nguồn và kiểu đích được thể hiện rõ trong generic.
- Chữ ký mapper dùng `Function<? super S, ? extends T>` nếu phù hợp.
- `hasNext()` chỉ kiểm tra nguồn hay còn cache/tiêu thụ phần tử?
- Mapper chạy đúng một lần cho mỗi phần tử được lấy thành công hay có thể chạy lại?
- Runtime exception có được truyền nguyên trạng không?
- Checked exception được bọc, biểu diễn bằng kiểu kết quả hay dùng giao diện cursor riêng?
- Khi mapper thất bại, nguồn đã tiến tới đâu và mã khách có thể thử lại không?
- `remove()` được hỗ trợ hay từ chối? Trạng thái sau lỗi chuyển đổi được mô tả thế nào?
- Iterator nguồn có fail-fast, snapshot hay weakly consistent không?
- Adapter có giữ đúng thứ tự và chính sách của iterator nguồn không?
- Có kiểm thử nguồn rỗng, mapper lỗi, kết quả null và kiểu generic tương thích không?

Mapping iterator giúp tách cách lấy dữ liệu khỏi cách biểu diễn dữ liệu. Bằng cách chuyển đổi từng phần tử ngay trong `next()`, adapter cung cấp kiểu iterator mới mà không cần tạo collection trung gian. Hợp đồng tốt phải nói rõ cách truyền ngoại lệ, việc nguồn đã tiến khi mapper lỗi, và adapter có cho phép xóa hay không.

