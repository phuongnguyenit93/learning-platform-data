# Giới hạn số phần tử và khả năng kết thúc nguồn duyệt không hữu hạn

Một iterator không nhất thiết phải có điểm kết thúc tự nhiên. Nguồn có thể sinh số tiếp theo theo yêu cầu, đọc sự kiện liên tục hoặc tạo dữ liệu từ một công thức vô hạn. Với những nguồn này, `hasNext()` có thể luôn trả về `true`; vòng lặp `while (iterator.hasNext())` hoặc `for-each` sẽ tiếp tục mãi nếu client không đặt điều kiện dừng riêng.

Khi thiết kế chiến lược duyệt tùy chỉnh, cần xác định rõ ai chịu trách nhiệm kết thúc lượt duyệt. Có thể giới hạn theo số phần tử, dừng khi predicate không còn đúng, dừng theo deadline hoặc hủy theo tín hiệu bên ngoài. Giới hạn số phần tử là cách đơn giản và có thể kiểm thử tốt, nhưng không tự giới hạn thời gian nếu thao tác lấy phần tử bị chặn.

## 1. Nguồn hữu hạn, không biết trước kích thước và không hữu hạn

Ba loại nguồn thường gặp có hành vi khác nhau:

| Loại nguồn | Đặc điểm | Ví dụ | Điều kiện kết thúc |
| --- | --- | --- | --- |
| Hữu hạn | Biết hoặc xác định được số phần tử tối đa | `ArrayList`, mảng, danh sách kết quả truy vấn đã tải xong | Iterator hết phần tử và `hasNext()` trả `false` |
| Không biết trước kích thước | Có thể kết thúc, nhưng không biết còn bao nhiêu phần tử | Đọc file theo dòng, đọc bản ghi từ cursor, nhận trang dữ liệu từ API | Nguồn báo hết dữ liệu |
| Không hữu hạn | Có thể tiếp tục sinh hoặc nhận phần tử mãi mãi | Dãy số tự nhiên, đồng hồ sự kiện, luồng telemetry liên tục | Client phải áp dụng giới hạn, predicate, timeout hoặc cancellation |

Không biết trước kích thước không có nghĩa là vô hạn. Một file lớn vẫn có điểm kết thúc, chỉ là chương trình không biết số dòng trước khi đọc. Ngược lại, một iterator sinh số tự nhiên có thể không bao giờ hết phần tử.

Ví dụ nguồn vô hạn đơn giản:

```java
import java.math.BigInteger;
import java.util.Iterator;

Iterable<BigInteger> naturalNumbers = () -> new Iterator<BigInteger>() {
    private BigInteger current = BigInteger.ZERO;

    @Override
    public boolean hasNext() {
        return true;
    }

    @Override
    public BigInteger next() {
        BigInteger result = current;
        current = current.add(BigInteger.ONE);
        return result;
    }
};
```

`hasNext()` luôn trả `true`, nên iterator không báo hết dữ liệu. Dùng `BigInteger` tránh việc bộ đếm số nguyên có dấu tràn tại `Long.MAX_VALUE`. Nếu dùng `long`, phải định nghĩa rõ cách xử lý khi đạt giới hạn số biểu diễn.

## 2. Vì sao cần giới hạn lượt duyệt?

Với nguồn không hữu hạn, vòng lặp sau không có điều kiện kết thúc:

```java
for (BigInteger number : naturalNumbers) {
    process(number);
}
```

Thân vòng lặp tiếp tục được gọi miễn là nguồn còn sinh dữ liệu. Điều này có thể đúng với một dịch vụ lắng nghe sự kiện chạy lâu dài, nhưng không phù hợp với tác vụ chỉ cần một số mẫu, một trang kết quả hoặc một khoảng dữ liệu để báo cáo.

Một giới hạn rõ ràng giúp:

- Bảo đảm một lượt duyệt chỉ tiêu thụ tối đa một số phần tử nhất định.
- Tránh vòng lặp vô hạn trong tác vụ vốn phải hoàn thành.
- Kiểm soát lượng dữ liệu được đưa vào bộ nhớ hoặc xử lý.
- Viết kiểm thử xác định cho nguồn vô hạn.
- Tách trách nhiệm sinh dữ liệu khỏi chính sách tiêu thụ dữ liệu.

Giới hạn số phần tử không đồng nghĩa giới hạn tài nguyên tuyệt đối. Một phần tử có thể rất lớn; xử lý một phần tử có thể tốn nhiều thời gian; nguồn có thể chặn vô hạn khi gọi `hasNext()` hoặc `next()`. Các giới hạn này cần được thiết kế riêng.

## 3. Bọc Iterable bằng một giới hạn số phần tử

Có thể tạo một `Iterable<T>` mới để cung cấp tối đa `maxElements` phần tử từ nguồn. Mỗi lần gọi `iterator()` trên wrapper sẽ yêu cầu nguồn tạo một iterator mới, vì vậy khả năng duyệt lại của wrapper phụ thuộc vào khả năng duyệt lại của nguồn.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class Iterables {
    private Iterables() { }

    public static <T> Iterable<T> limit(
            Iterable<? extends T> source,
            long maxElements) {
        Objects.requireNonNull(source, "source");
        if (maxElements < 0) {
            throw new IllegalArgumentException("maxElements must be >= 0");
        }

        return () -> new Iterator<T>() {
            private final Iterator<? extends T> delegate = source.iterator();
            private long remaining = maxElements;

            @Override
            public boolean hasNext() {
                return remaining > 0 && delegate.hasNext();
            }

            @Override
            public T next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                T value = delegate.next();
                remaining--;
                return value;
            }
        };
    }
}
```

Wrapper giữ hai trạng thái:

- `delegate` là iterator thực hiện việc đọc dữ liệu từ nguồn gốc.
- `remaining` là số phần tử wrapper còn được phép trả về.

`hasNext()` chỉ trả `true` khi còn quota và nguồn vẫn còn phần tử. `next()` kiểm tra điều kiện đó, lấy một phần tử thành công rồi mới giảm `remaining`. Nếu nguồn đã hết hoặc quota bằng không, `next()` ném `NoSuchElementException` theo hợp đồng `Iterator`.

Wrapper không ghi đè `remove()`, nên dùng hành vi mặc định không hỗ trợ xóa của `Iterator`. Đây là lựa chọn có chủ đích: wrapper chỉ quản lý giới hạn đọc, không tự công bố quyền sửa nguồn. Nếu muốn hỗ trợ xóa, cần thiết kế và kiểm thử rõ trạng thái phần tử được trả về gần nhất và cách ủy quyền `remove()` cho delegate.

### Sử dụng với nguồn vô hạn

```java
Iterable<BigInteger> firstTen = Iterables.limit(naturalNumbers, 10);

for (BigInteger number : firstTen) {
    System.out.println(number);
}
// 0 đến 9, sau đó vòng lặp kết thúc.
```

Nguồn gốc vẫn có thể sinh dữ liệu vô hạn. Wrapper chỉ cho phép lượt duyệt hiện tại nhận tối đa mười phần tử. Nó không cần biết cách nguồn tạo ra phần tử tiếp theo.

### Trường hợp biên của giới hạn

| `maxElements` | Hành vi |
| ---: | --- |
| `0` | `hasNext()` trả `false`; không gọi `delegate.next()` |
| `1` | Tối đa một lần `next()` thành công |
| `n` lớn hơn số phần tử nguồn | Duyệt hết nguồn rồi kết thúc tự nhiên |
| `n` bằng số phần tử nguồn | Duyệt đủ nguồn và kết thúc |
| Số âm | Ném `IllegalArgumentException` khi tạo wrapper |

Giới hạn là số phần tử tối đa, không phải số phần tử bắt buộc. Nếu nguồn chỉ có ba phần tử và quota là mười, wrapper chỉ trả về ba phần tử.

## 4. Phân biệt giới hạn nguồn và giới hạn kết quả

Thứ tự kết hợp lọc và giới hạn làm thay đổi ý nghĩa kết quả. Giả sử nguồn sinh các số tự nhiên và chỉ muốn lấy năm số chẵn đầu tiên.

Giới hạn sau khi lọc:

```java
Stream.iterate(0, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .limit(5)
    .forEach(System.out::println);
// 0, 2, 4, 6, 8
```

Lọc trước rồi mới giới hạn: stream tiếp tục đọc nguồn cho tới khi tìm đủ năm phần tử thỏa predicate.

Giới hạn trước khi lọc:

```java
Stream.iterate(0, n -> n + 1)
    .limit(5)
    .filter(n -> n % 2 == 0)
    .forEach(System.out::println);
// 0, 2, 4
```

Ở đây chỉ năm phần tử đầu của nguồn được xem xét; sau đó mới lọc. Vì vậy kết quả chỉ có ba số chẵn. Hãy xác định yêu cầu là “lấy tối đa năm phần tử từ nguồn” hay “tìm năm phần tử phù hợp đầu tiên”.

Nếu predicate không bao giờ đúng, thao tác `filter(...).limit(5)` trên nguồn vô hạn vẫn có thể chạy mãi vì không bao giờ tìm đủ năm phần tử. Một giới hạn đặt sau filter không giới hạn số phần tử nguồn đã phải đọc. Nếu cần giới hạn cả lượng đọc, hãy áp dụng quota cho nguồn trước, hoặc kết hợp quota nguồn và quota kết quả theo yêu cầu.

## 5. Dùng Stream.limit() cho nguồn không hữu hạn

Stream API có `limit(long maxSize)`, một thao tác trung gian có tính short-circuit. Với stream vô hạn, `limit(n)` cho phép pipeline kết thúc sau tối đa `n` phần tử được phát ra bởi stream ở vị trí đó.

```java
import java.math.BigInteger;
import java.util.stream.Stream;

Stream.iterate(BigInteger.ZERO, n -> n.add(BigInteger.ONE))
    .limit(10)
    .forEach(System.out::println);
```

`limit()` có từ Java 8. Giá trị `maxSize` phải không âm; giá trị âm gây `IllegalArgumentException`. Khi `maxSize` bằng `0`, stream không cần phát ra phần tử nào.

`limit()` là thao tác trung gian; pipeline chỉ chạy khi có terminal operation như `forEach`, `toList`, `count` hoặc `collect`. Nếu chỉ gọi `stream.limit(10)` rồi bỏ kết quả, dữ liệu chưa được tiêu thụ.

Không phải mọi terminal operation đều kết thúc với nguồn vô hạn. `forEach()` xử lý tất cả phần tử được stream phát ra và không tự đặt giới hạn. `collect()` cũng thường phải tiêu thụ hết nguồn. Kết hợp với `limit()` hoặc một terminal operation short-circuit như `findFirst()` hay `anyMatch()` có thể tạo điều kiện kết thúc.

## 6. Dừng theo điều kiện bằng takeWhile()

Khi nguồn có thể tiếp tục sinh dữ liệu nhưng chỉ cần phần đầu thỏa một điều kiện, có thể dùng `takeWhile(predicate)`. Phương thức này có từ Java 9 và lấy các phần tử liên tiếp từ đầu khi predicate còn đúng; ngay khi gặp phần tử đầu tiên không thỏa, phần còn lại không được đưa ra downstream.

```java
Stream.iterate(1, n -> n + 1)
    .takeWhile(n -> n <= 5)
    .forEach(System.out::println);
// 1, 2, 3, 4, 5
```

`takeWhile()` khác `filter()`:

- `filter()` bỏ qua phần tử không thỏa rồi tiếp tục tìm các phần tử phù hợp phía sau.
- `takeWhile()` kết thúc phần đầu của stream ngay tại phần tử đầu tiên không thỏa predicate.

Ví dụ:

```java
Stream.of(2, 4, 7, 8, 10)
    .takeWhile(n -> n % 2 == 0)
    .forEach(System.out::println);
// 2, 4

Stream.of(2, 4, 7, 8, 10)
    .filter(n -> n % 2 == 0)
    .forEach(System.out::println);
// 2, 4, 8, 10
```

`takeWhile()` phù hợp với nguồn có thứ tự khi điều kiện dừng mang ý nghĩa “đến khi gặp ranh giới đầu tiên”. Với stream không có thứ tự, không nên giả định một prefix ổn định giống danh sách tuần tự.

Nếu predicate luôn đúng trên nguồn vô hạn, `takeWhile()` cũng không kết thúc. Nếu predicate luôn sai, kết quả rỗng sau khi kiểm tra phần tử đầu tiên. Vì vậy, điều kiện dừng phải được xem xét cùng đặc tính dữ liệu nguồn.

## 7. Short-circuit terminal operations

Một số terminal operation có thể dừng sớm khi đã đủ thông tin:

| Terminal operation | Điều kiện có thể kết thúc sớm | Trường hợp có thể không kết thúc trên nguồn vô hạn |
| --- | --- | --- |
| `findFirst()` | Tìm được phần tử đầu tiên | Nguồn không phát ra phần tử nào hoặc không kết thúc khi tìm phần tử |
| `findAny()` | Tìm được một phần tử bất kỳ | Nguồn không phát ra phần tử |
| `anyMatch(p)` | Tìm được phần tử làm `p` trả `true` | Không có phần tử nào thỏa `p` |
| `allMatch(p)` | Tìm được phần tử làm `p` trả `false` | Mọi phần tử đều thỏa `p` |
| `noneMatch(p)` | Tìm được phần tử làm `p` trả `true` | Không có phần tử nào thỏa `p` |

Short-circuit không phải bảo đảm rằng mọi nguồn vô hạn đều kết thúc. Ví dụ `Stream.iterate(1, n -> n + 1).anyMatch(n -> n == 5)` có thể dừng khi gặp `5`; nhưng nếu tìm một giá trị không bao giờ xuất hiện thì không có kết quả để kích hoạt dừng sớm.

## 8. Giới hạn số phần tử không phải timeout

Một wrapper có quota mười phần tử chỉ giới hạn số lần trả về thành công. Nó không bảo đảm hoàn thành trong một khoảng thời gian cố định. Ví dụ, iterator đọc từ socket có thể chặn vô hạn trong `hasNext()` hoặc `next()` để đợi dữ liệu. Quota vẫn còn nhưng thao tác đọc không trả về.

Nếu yêu cầu là giới hạn thời gian, cần thêm chính sách khác:

- Deadline dựa trên `System.nanoTime()` và kiểm tra thời gian giữa các lần đọc.
- Timeout ở chính nguồn dữ liệu, chẳng hạn socket timeout hoặc thời gian chờ truy vấn.
- Cancellation token hoặc cờ hủy được kiểm tra giữa các phần tử.
- Ngắt luồng khi nguồn và API đọc có hỗ trợ interruption.

Kiểm tra deadline trước `next()` không thể tự ngắt một `next()` đang bị chặn. Muốn timeout thực sự, nguồn phải hỗ trợ timeout hoặc thao tác đọc phải chạy trong một cơ chế có thể hủy và giải phóng tài nguyên an toàn.

Ví dụ giới hạn số phần tử và deadline cùng lúc:

```java
long startedAt = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(2);
long maxElements = 100;
long processed = 0;

Iterator<Event> iterator = eventSource.iterator();
while (processed < maxElements
        && System.nanoTime() - startedAt < timeoutNanos
        && iterator.hasNext()) {
    process(iterator.next());
    processed++;
}
```

Đoạn mã này chỉ kiểm tra deadline giữa các lần gọi. Nếu `hasNext()`, `next()` hoặc `process()` bị chặn lâu hơn hai giây, vòng lặp vẫn phải chờ thao tác đó. Timeout ở nguồn và ở bước xử lý cần được cấu hình riêng.

## 9. Hủy lượt duyệt và giải phóng tài nguyên

Nguồn duyệt có thể giữ tài nguyên như file, socket, cursor cơ sở dữ liệu hoặc subscription sự kiện. `Iterator` không có phương thức `close()` chuẩn, nên không thể giả định thoát khỏi vòng lặp là tài nguyên tự được giải phóng.

Nếu nguồn có vòng đời, hãy biểu diễn nó bằng API quản lý tài nguyên rõ ràng, chẳng hạn `AutoCloseable`, hoặc dùng một abstraction có cơ chế hủy. Với `Stream` được tạo từ file, cần đóng stream:

```java
try (Stream<String> lines = Files.lines(path)) {
    lines.limit(100).forEach(System.out::println);
}
```

`try-with-resources` đóng stream và nguồn file ngay cả khi terminal operation kết thúc sớm hoặc ném ngoại lệ. Với subscription liên tục, cần hủy subscription khi quota đạt, deadline hết hoặc client yêu cầu dừng.

Một giới hạn phần tử giúp xác định lúc nào client không cần đọc thêm. Nó không thay thế trách nhiệm đóng nguồn. Nếu wrapper nhận một nguồn tài nguyên, cần quy định rõ ai sở hữu và ai đóng nguồn đó để tránh đóng quá sớm hoặc rò rỉ tài nguyên.

## 10. Spliterator và nguồn có kích thước chưa biết

`Spliterator` cung cấp `tryAdvance(action)` để tiêu thụ một phần tử và trả về `true` nếu có phần tử được xử lý; trả `false` khi nguồn đã hết. Với nguồn vô hạn, `tryAdvance()` có thể tiếp tục trả `true` mãi.

`estimateSize()` trả ước lượng số phần tử còn lại. Nếu kích thước chính xác đã biết, spliterator có thể khai báo đặc tính `SIZED`; nếu không, ước lượng có thể là `Long.MAX_VALUE`. Giá trị này không tự chứng minh nguồn là vô hạn; nó chỉ cho biết kích thước không được cung cấp chính xác.

```java
import java.math.BigInteger;
import java.util.Spliterator;

Spliterator<BigInteger> spliterator = naturalNumbers.spliterator();
long maxElements = 5;

for (long count = 0; count < maxElements; count++) {
    boolean advanced = spliterator.tryAdvance(System.out::println);
    if (!advanced) {
        break;
    }
}
```

Vòng lặp đặt quota rõ ràng nên kết thúc sau tối đa năm lần tiến, kể cả khi nguồn không hữu hạn. Nếu nguồn hữu hạn và hết trước quota, `tryAdvance()` trả `false` và vòng lặp dừng sớm.

## 11. Kiểm thử wrapper giới hạn

Kiểm thử cần xác nhận quota bằng không, quota nhỏ hơn nguồn, quota lớn hơn nguồn, nguồn rỗng và nguồn không hữu hạn. Ví dụ với `Iterables.limit` ở trên:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IterablesLimitTest {
    private static Iterable<BigInteger> naturals() {
        return () -> new Iterator<BigInteger>() {
            private BigInteger current = BigInteger.ZERO;

            @Override
            public boolean hasNext() {
                return true;
            }

            @Override
            public BigInteger next() {
                BigInteger result = current;
                current = current.add(BigInteger.ONE);
                return result;
            }
        };
    }

    @Test
    void zeroLimitReturnsNoElements() {
        Iterable<Integer> limited = Iterables.limit(Arrays.asList(1, 2, 3), 0);
        Iterator<Integer> iterator = limited.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void limitStopsBeforeTheSourceEnds() {
        Iterable<Integer> limited = Iterables.limit(Arrays.asList(1, 2, 3, 4), 2);

        assertEquals(Arrays.asList(1, 2), toList(limited));
    }

    @Test
    void shorterSourceEndsBeforeLimit() {
        Iterable<Integer> limited = Iterables.limit(Arrays.asList(1, 2), 5);

        assertEquals(Arrays.asList(1, 2), toList(limited));
    }

    @Test
    void infiniteSourceCanBeConsumedWithFiniteLimit() {
        Iterable<BigInteger> limited = Iterables.limit(naturals(), 4);

        assertEquals(Arrays.asList(
            BigInteger.ZERO,
            BigInteger.ONE,
            BigInteger.valueOf(2),
            BigInteger.valueOf(3)
        ), toList(limited));
    }

    @Test
    void negativeLimitIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> Iterables.limit(Arrays.asList(1, 2), -1));
    }

    private static <T> List<T> toList(Iterable<T> source) {
        List<T> result = new ArrayList<>();
        for (T item : source) {
            result.add(item);
        }
        return result;
    }
}
```

Các kiểm thử không gọi `toList()` trên nguồn vô hạn chưa được bọc giới hạn, vì thao tác đó sẽ không kết thúc và có thể làm cạn bộ nhớ. Chỉ tiêu thụ nguồn vô hạn thông qua wrapper hoặc pipeline có điều kiện dừng.

## 12. Những lỗi thường gặp

- Dùng `while (iterator.hasNext())` trên nguồn mà `hasNext()` luôn trả `true` mà không có quota hoặc điều kiện dừng khác.
- Nhầm nguồn không biết trước kích thước với nguồn vô hạn.
- Đặt `limit()` trước hay sau `filter()` mà không xác định yêu cầu là giới hạn số phần tử nguồn hay số kết quả phù hợp.
- Nghĩ `filter(...).limit(n)` luôn kết thúc trên nguồn vô hạn; nếu predicate không bao giờ đúng, nó có thể chạy mãi.
- Dùng `takeWhile()` khi cần lọc mọi phần tử phù hợp ở bất kỳ vị trí nào.
- Nghĩ quota phần tử cũng là timeout; một lần `next()` bị chặn vẫn có thể không trả về.
- Thu thập toàn bộ nguồn vô hạn vào list hoặc gọi `forEach()` mà không đặt giới hạn.
- Quên đóng `Stream` hoặc nguồn có tài nguyên sau khi dừng sớm.
- Cho rằng `Spliterator.estimateSize() == Long.MAX_VALUE` chứng minh nguồn vô hạn.
- Giả định wrapper giới hạn làm nguồn thread-safe hoặc tự xử lý cập nhật đồng thời.

## Kết luận

Nguồn duyệt không hữu hạn cần một chính sách kết thúc do client hoặc wrapper cung cấp. Giới hạn số phần tử tạo ra quota dễ hiểu và dễ kiểm thử; `Stream.limit()` giới hạn số phần tử đi qua một điểm trong pipeline; `takeWhile()` dừng tại phần tử đầu tiên không thỏa điều kiện; short-circuit terminal operations chỉ kết thúc khi tìm được kết quả đủ để quyết định. Giới hạn số phần tử không phải timeout, và dừng duyệt không tự giải phóng tài nguyên. Khi thiết kế iterator tùy chỉnh, hãy công bố rõ quota, điều kiện kết thúc, khả năng duyệt lại, cách hủy và trách nhiệm đóng nguồn.
