# Iterator lọc phần tử mà không tạo collection trung gian

Một iterator lọc chỉ trả về những phần tử thỏa điều kiện, đồng thời giữ nguyên thứ tự xuất hiện trong nguồn. Client có thể duyệt kết quả như một collection thông thường, nhưng các phần tử không được gom vào một danh sách mới trước khi bắt đầu duyệt.

Trong Java, có thể hiện thực chiến lược này bằng một lớp bọc quanh iterator nguồn. Iterator lọc tìm phần tử phù hợp tiếp theo khi client gọi `hasNext()` hoặc `next()`, lưu tạm phần tử đó và chỉ trả về khi được yêu cầu. Cách làm này thường được gọi là duyệt lười (lazy iteration): chỉ xử lý đủ dữ liệu để đáp ứng bước duyệt hiện tại.

Bài học trình bày cách thiết kế `FilteringIterator<E>`, quản lý bộ đệm nhìn trước, giữ đúng hợp đồng Iterator, xử lý trường hợp biên và kiểm thử mà không tạo collection trung gian.

## 1. Bài toán lọc khi duyệt

Giả sử nguồn có các số:

~~~text
[3, 8, 5, 12, 7, 20, 9]
~~~

Client chỉ muốn nhận các số chẵn. Cách làm trực tiếp thường tạo danh sách kết quả:

~~~java
List<Integer> evenNumbers = new ArrayList<>();

for (Integer value : source) {
    if (value % 2 == 0) {
        evenNumbers.add(value);
    }
}

for (Integer value : evenNumbers) {
    process(value);
}
~~~

Cách này dễ hiểu, nhưng phải duyệt nguồn một lần để tạo danh sách rồi duyệt danh sách lần nữa. Bộ nhớ bổ sung tăng theo số phần tử được giữ lại. Nếu nguồn lớn hoặc kết quả chỉ cần tiêu thụ một lần, việc lưu toàn bộ kết quả có thể không cần thiết.

Iterator lọc cho phép viết:

~~~java
Iterator<Integer> even = new FilteringIterator<>(
    source.iterator(),
    value -> value % 2 == 0
);

while (even.hasNext()) {
    process(even.next());
}
~~~

Kết quả quan sát được vẫn là `[8, 12, 20]`, theo đúng thứ tự trong nguồn. Tuy nhiên, iterator chỉ giữ một phần tử phù hợp đang chờ trả về, thay vì lưu toàn bộ kết quả.

## 2. Nguyên tắc thiết kế FilteringIterator

Một iterator lọc cần phối hợp ba thành phần:

- **Iterator nguồn:** cung cấp tuần tự các phần tử ban đầu.
- **Predicate:** quyết định phần tử nào được giữ lại.
- **Bộ đệm nhìn trước:** lưu phần tử phù hợp kế tiếp để `hasNext()` có thể trả lời mà không làm mất phần tử.

Trạng thái tối thiểu thường gồm:

| Trường | Vai trò |
|---|---|
| `source` | Iterator gốc cần được bọc. |
| `predicate` | Điều kiện chọn phần tử. |
| `nextElement` | Phần tử phù hợp đã tìm thấy nhưng chưa trả về. |
| `nextReady` | Cho biết bộ đệm đang chứa một phần tử hợp lệ. |
| `exhausted` | Cho biết nguồn đã hết và không thể tìm thêm phần tử phù hợp. |

Không dùng `null` làm dấu hiệu “chưa có phần tử”, vì nguồn có thể chứa `null` và predicate có thể chấp nhận giá trị này. Cờ `nextReady` tách trạng thái bộ đệm khỏi giá trị dữ liệu nên xử lý được cả phần tử null.

Iterator lọc không cần biết nguồn là mảng, danh sách liên kết hay một iterator tùy chỉnh. Nó chỉ phụ thuộc vào hợp đồng `Iterator<E>`.

## 3. Vì sao cần bộ đệm nhìn trước?

`hasNext()` phải trả lời liệu có phần tử phù hợp tiếp theo hay không. Để trả lời, iterator lọc có thể phải đọc và bỏ qua một số phần tử nguồn không thỏa predicate.

Ví dụ:

~~~text
Nguồn:       3   8   5   12   7   20   9
Predicate:   x   ✓   x    ✓   x    ✓   x

Khi client gọi hasNext():
- đọc 3, loại bỏ
- đọc 8, giữ trong bộ đệm
- trả về true

Bộ đệm: 8
Nguồn tiếp tục từ phần tử 5
~~~

Nếu `hasNext()` chỉ đọc phần tử 8 rồi bỏ nó, lần `next()` sau sẽ không thể trả về 8 nữa. Vì vậy, iterator cần lưu phần tử đã tìm thấy cho đến khi client thực sự gọi `next()`.

Bộ đệm cũng giúp `hasNext()` có tính lặp lại: gọi nhiều lần liên tiếp vẫn trả về `true` và vẫn giữ nguyên phần tử đang chờ. Chỉ `next()` mới tiêu thụ phần tử đã được đệm.

## 4. Hiện thực FilteringIterator

Ví dụ sau hiện thực iterator lọc tổng quát. Phương thức `prepareNext()` tìm phần tử phù hợp tiếp theo nếu bộ đệm chưa có dữ liệu. Nó dừng ngay khi tìm thấy một phần tử hoặc khi nguồn đã hết.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<E> implements Iterator<E> {
    private final Iterator<E> source;
    private final Predicate<? super E> predicate;

    private E nextElement;
    private boolean nextReady;
    private boolean exhausted;

    public FilteringIterator(
            Iterator<E> source,
            Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepareNext() {
        if (nextReady || exhausted) {
            return;
        }

        while (source.hasNext()) {
            E candidate = source.next();

            if (predicate.test(candidate)) {
                nextElement = candidate;
                nextReady = true;
                return;
            }
        }

        exhausted = true;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return nextReady;
    }

    @Override
    public E next() {
        prepareNext();

        if (!nextReady) {
            throw new NoSuchElementException();
        }

        E result = nextElement;
        nextElement = null;
        nextReady = false;

        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "FilteringIterator không hỗ trợ remove()."
        );
    }
}
~~~

Hãy chú ý các điểm sau:

1. Constructor kiểm tra `source` và `predicate` không null để lỗi đầu vào được phát hiện ngay khi tạo iterator.
2. `prepareNext()` không làm gì nếu bộ đệm đã có phần tử hoặc nguồn đã cạn.
3. Vòng lặp đọc lần lượt phần tử nguồn. Phần tử không đạt điều kiện bị bỏ qua; phần tử đạt điều kiện được lưu trong bộ đệm.
4. `hasNext()` chỉ chuẩn bị và kiểm tra bộ đệm, không trả phần tử cho client.
5. `next()` cũng gọi `prepareNext()`, vì client được phép gọi `next()` trực tiếp mà không gọi `hasNext()` trước.
6. Khi không còn phần tử phù hợp, `next()` ném `NoSuchElementException`.
7. `remove()` được công bố là không hỗ trợ và ném `UnsupportedOperationException`.

Cờ `exhausted` giúp tránh hỏi iterator nguồn lặp đi lặp lại sau khi đã xác nhận hết dữ liệu. Cờ `nextReady` đảm bảo phần tử đã tìm thấy không bị mất khi client gọi `hasNext()` nhiều lần.

## 5. Trạng thái qua từng lời gọi

Cho nguồn `[3, 8, 5, 12]` và predicate kiểm tra số chẵn. Trạng thái thay đổi như sau:

| Lời gọi | Phần tử nguồn được kiểm tra | Bộ đệm sau lời gọi | Kết quả |
|---|---|---|---|
| `hasNext()` | 3 bị loại, 8 được giữ | 8 | `true` |
| `hasNext()` | Không đọc thêm | 8 | `true` |
| `next()` | Không đọc thêm | Rỗng | 8 |
| `hasNext()` | 5 bị loại, 12 được giữ | 12 | `true` |
| `next()` | Không đọc thêm | Rỗng | 12 |
| `hasNext()` | Nguồn hết | Rỗng | `false` |
| `next()` | Không còn dữ liệu | Rỗng | Ném `NoSuchElementException` |

Bảng này cho thấy `hasNext()` có thể làm iterator nguồn tiến lên, nhưng không làm mất phần tử phù hợp đã tìm được. Phần tử chỉ được tiêu thụ khỏi bộ đệm khi `next()` trả nó về client.

Đây là lý do không nên viết `hasNext()` theo cách gọi `source.next()` rồi chỉ trả về một boolean. Phần tử tìm thấy cần được giữ lại để lần `next()` sau trả về chính phần tử đó.

## 6. Cung cấp FilteringIterable để dùng trong for-each

Nếu muốn client có thể dùng vòng for-each, hãy tạo một wrapper hiện thực `Iterable<E>`. Mỗi lần gọi `iterator()`, wrapper tạo iterator lọc mới trên iterator nguồn.

~~~java
import java.util.Iterator;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterable<E> implements Iterable<E> {
    private final Iterable<E> source;
    private final Predicate<? super E> predicate;

    public FilteringIterable(
            Iterable<E> source,
            Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    @Override
    public Iterator<E> iterator() {
        return new FilteringIterator<>(source.iterator(), predicate);
    }
}
~~~

Sử dụng:

~~~java
List<Integer> numbers = Arrays.asList(3, 8, 5, 12, 7, 20, 9);

Iterable<Integer> evenNumbers = new FilteringIterable<>(
    numbers,
    value -> value % 2 == 0
);

for (Integer value : evenNumbers) {
    System.out.println(value);
}
// 8
// 12
// 20
~~~

Wrapper không sao chép danh sách nguồn và không tạo danh sách kết quả. Nó chỉ giữ tham chiếu đến nguồn và predicate. Mỗi iterator có bộ đệm riêng, vì vậy hai lượt duyệt độc lập không dùng chung trạng thái cursor hoặc phần tử đang chờ.

Điều này giả định nguồn là một `Iterable` có thể cung cấp iterator mới cho mỗi lượt duyệt. Nếu nguồn thực chất chỉ hỗ trợ một lần đọc, wrapper không thể tự biến nó thành nguồn có thể lặp lại nhiều lần.

## 7. Tính lười và thời điểm thực thi predicate

Iterator lọc thực hiện công việc khi client yêu cầu dữ liệu. Khi tạo đối tượng `FilteringIterator`, nó chưa cần đọc phần tử nguồn nào. Công việc tìm kiếm bắt đầu khi client gọi `hasNext()` hoặc `next()`.

Ví dụ:

~~~java
Iterator<Integer> filtered = new FilteringIterator<>(
    numbers.iterator(),
    value -> {
        System.out.println("Kiểm tra: " + value);
        return value > 10;
    }
);

System.out.println("Đã tạo iterator");
// Chưa phần tử nào được kiểm tra.

if (filtered.hasNext()) {
    System.out.println(filtered.next());
}
~~~

Khi gọi `hasNext()`, predicate được áp dụng lần lượt cho các phần tử cho đến khi tìm thấy một phần tử phù hợp hoặc hết nguồn. Khi `next()` lấy phần tử đã đệm, predicate không chạy lại cho phần tử đó.

Do đó, một phần tử nguồn được kiểm tra tối đa một lần trong một lượt duyệt của iterator này. Nếu client không duyệt đến cuối, các phần tử phía sau sẽ không bị đọc hoặc kiểm tra.

Predicate nên là hàm kiểm tra thuần, không có tác dụng phụ và không tự sửa collection nguồn. Vì việc đánh giá predicate diễn ra trong `hasNext()` hoặc `next()`, client không nên giả định hai phương thức này chỉ quan sát trạng thái mà không thực hiện công việc.

Nếu predicate ném ngoại lệ sau khi iterator nguồn đã trả về một phần tử, phần tử đó đã bị tiêu thụ khỏi nguồn. Iterator lọc trong ví dụ không lưu trạng thái để thử lại predicate. Hãy thiết kế predicate sao cho không ném lỗi trong luồng bình thường, hoặc xác định rõ chính sách lỗi nếu miền nghiệp vụ có thể phát sinh ngoại lệ.

## 8. Kết hợp nhiều điều kiện lọc

Có thể kết hợp nhiều predicate bằng các phương thức mặc định của `Predicate` như `and()`, `or()` và `negate()`.

~~~java
Predicate<Integer> positive = value -> value > 0;
Predicate<Integer> even = value -> value % 2 == 0;
Predicate<Integer> lessThanHundred = value -> value < 100;

Predicate<Integer> accepted =
    positive.and(even).and(lessThanHundred);

Iterator<Integer> filtered = new FilteringIterator<>(
    numbers.iterator(),
    accepted
);
~~~

Cách kết hợp này giữ cho iterator lọc chỉ cần một predicate. Các điều kiện nghiệp vụ được xây dựng bên ngoài và truyền vào constructor.

Với nhiều bước lọc, có thể bọc iterator lọc nhiều lần:

~~~java
Iterator<Integer> positive = new FilteringIterator<>(
    numbers.iterator(),
    value -> value > 0
);

Iterator<Integer> even = new FilteringIterator<>(
    positive,
    value -> value % 2 == 0
);
~~~

Mỗi lớp bọc chỉ cần biết hợp đồng `Iterator`. Cách kết hợp này có thể dễ đọc khi từng bước lọc có ý nghĩa riêng. Nếu chuỗi lọc dài, một predicate kết hợp có thể đơn giản hơn và tránh nhiều lớp bọc.

## 9. Vì sao ví dụ không hỗ trợ remove()?

`Iterator.remove()` là thao tác tùy chọn. Iterator lọc ở trên chủ động ném `UnsupportedOperationException` vì việc tìm trước phần tử tiếp theo có thể làm iterator nguồn tiến xa hơn phần tử vừa trả về.

Ví dụ:

1. Client gọi `next()` và nhận phần tử 8.
2. Client gọi `hasNext()`.
3. Iterator lọc đọc tiếp nguồn, bỏ 5 và lấy trước 12 vào bộ đệm.
4. Nếu `remove()` đơn giản chuyển tiếp đến `source.remove()`, iterator nguồn có thể xóa 12, trong khi client muốn xóa 8.

Do đó, chuyển tiếp trực tiếp `remove()` không giữ đúng hợp đồng phần tử vừa trả về khi đã có thao tác nhìn trước.

Có thể thiết kế một iterator lọc hỗ trợ xóa bằng cách lưu thêm trạng thái và kiểm soát chặt thời điểm iterator nguồn được phép tiến lên. Tuy nhiên, cần bảo đảm:

- Chỉ xóa phần tử được trả về gần nhất bởi `next()` của iterator lọc.
- Không xóa phần tử đã được lấy trước và đang nằm trong bộ đệm.
- Mỗi lần `next()` thành công chỉ cho phép một lần xóa.
- Sau khi xóa, iterator vẫn giữ đúng trạng thái tìm phần tử tiếp theo.
- Nếu iterator nguồn không hỗ trợ xóa, wrapper cũng phải xử lý `UnsupportedOperationException` theo hợp đồng.

Với bài toán chỉ cần lọc và đọc, công bố rõ iterator chỉ đọc là lựa chọn đơn giản và an toàn hơn. Nếu nghiệp vụ cần xóa, hãy thiết kế và kiểm thử riêng trạng thái xóa thay vì chuyển tiếp máy móc.

## 10. Iterator nguồn thay đổi và fail-fast

Iterator lọc không loại bỏ chính sách thay đổi dữ liệu của nguồn. Nếu iterator nguồn là fail-fast, iterator lọc sẽ nhận ngoại lệ từ nguồn khi tiếp tục đọc sau một thay đổi cấu trúc không được phép.

~~~java
List<Integer> source = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);

Iterator<Integer> filtered = new FilteringIterator<>(
    source.iterator(),
    value -> value % 2 == 0
);

source.add(6); // Thay đổi cấu trúc sau khi tạo iterator nguồn.

filtered.hasNext(); // Có thể nhận ConcurrentModificationException
~~~

Iterator lọc không nên bắt `ConcurrentModificationException` rồi tiếp tục như thể nguồn còn nhất quán. Hãy để chính sách của nguồn được truyền tới client.

Nếu nguồn là snapshot iterator, iterator lọc chỉ lọc trên snapshot đó. Nếu nguồn là weakly consistent iterator, kết quả lọc tuân theo những gì iterator nguồn quan sát được. Wrapper không tự nâng cấp bảo đảm nhất quán của nguồn.

## 11. Độ phức tạp và bộ nhớ

Giả sử nguồn có `n` phần tử và có `k` phần tử thỏa predicate:

- Tổng số lần đánh giá predicate tối đa là `n` trong một lượt duyệt đầy đủ.
- Thời gian duyệt toàn bộ là `O(n)` nếu chi phí predicate là hằng số.
- Bộ nhớ bổ sung của iterator lọc là `O(1)`, không tính bộ nhớ của nguồn và predicate.
- Một lời gọi `hasNext()` có thể mất `O(n)` trong trường hợp phải bỏ qua nhiều phần tử không phù hợp.
- Nếu phần tử phù hợp kế tiếp nằm ngay đầu nguồn, `hasNext()` có thể hoàn tất trong `O(1)`.

So sánh với cách tạo collection trung gian:

| Tiêu chí | Collection trung gian | FilteringIterator |
|---|---|---|
| Khi thực hiện lọc | Thường lọc toàn bộ trước khi dùng kết quả | Lọc theo nhu cầu khi duyệt |
| Bộ nhớ bổ sung | `O(k)` | `O(1)` cho trạng thái lọc |
| Duyệt nguồn | Một lần để tạo kết quả, sau đó duyệt kết quả | Một lần theo thứ tự iterator |
| Có thể dừng sớm | Vẫn thường đã lọc hết trước đó | Có; phần chưa cần sẽ không được đọc |
| Có thể duyệt kết quả nhiều lần | Có, nếu giữ collection kết quả | Phụ thuộc khả năng tạo iterator mới của nguồn |
| Truy cập ngẫu nhiên vào kết quả | Có thể nếu dùng List | Không; chỉ duyệt tuần tự |

Iterator lọc phù hợp khi client cần xử lý tuần tự và không cần giữ toàn bộ kết quả. Collection trung gian phù hợp khi kết quả cần được dùng nhiều lần, truy cập theo chỉ số, sắp xếp hoặc chia sẻ độc lập với nguồn.

## 12. Kiểm thử các trường hợp biên

Kiểm thử cần xác nhận cả kết quả lọc lẫn hợp đồng của iterator.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Nguồn rỗng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |
| Không phần tử nào đạt predicate | Duyệt đến hết nguồn rồi trả `false` |
| Tất cả phần tử đều đạt | Trả đủ phần tử theo thứ tự nguồn |
| Nhiều phần tử không đạt liên tiếp | Bỏ qua chúng và tìm phần tử phù hợp tiếp theo |
| Gọi `hasNext()` nhiều lần | Không bỏ mất phần tử đã đệm |
| Gọi `next()` mà không gọi `hasNext()` | Vẫn trả đúng phần tử phù hợp tiếp theo |
| Predicate chấp nhận null | Có thể trả về phần tử null nhờ cờ `nextReady` |
| Gọi `next()` sau khi hết | Ném `NoSuchElementException` |
| Gọi `remove()` | Ném `UnsupportedOperationException` theo thiết kế này |
| Nguồn fail-fast bị sửa bên ngoài | Ngoại lệ từ iterator nguồn được truyền ra |

Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.function.Predicate;

import org.junit.jupiter.api.Test;

class FilteringIteratorTest {
    @Test
    void returnsOnlyMatchingElementsInSourceOrder() {
        List<Integer> source = Arrays.asList(3, 8, 5, 12, 7, 20);
        Iterator<Integer> iterator = new FilteringIterator<>(
            source.iterator(),
            value -> value % 2 == 0
        );

        List<Integer> actual = new ArrayList<>();
        while (iterator.hasNext()) {
            actual.add(iterator.next());
        }

        assertEquals(Arrays.asList(8, 12, 20), actual);
    }

    @Test
    void repeatedHasNextDoesNotConsumeBufferedElement() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            Arrays.asList(1, 2, 3).iterator(),
            value -> value % 2 == 0
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(Integer.valueOf(2), iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void nextWorksWithoutCallingHasNextFirst() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            Arrays.asList(1, 2, 4).iterator(),
            value -> value > 1
        );

        assertEquals(Integer.valueOf(2), iterator.next());
        assertEquals(Integer.valueOf(4), iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void emptySourceHasNoNextElement() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            new ArrayList<Integer>().iterator(),
            value -> true
        );

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void noMatchingElementExhaustsSource() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            Arrays.asList(1, 3, 5).iterator(),
            value -> value % 2 == 0
        );

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullCanBeAValidBufferedElement() {
        List<String> source = Arrays.asList(null, "An", null);
        Predicate<String> isNull = value -> value == null;

        Iterator<String> iterator = new FilteringIterator<>(
            source.iterator(),
            isNull
        );

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            Arrays.asList(2, 4).iterator(),
            value -> true
        );

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
~~~

Bộ kiểm thử quan trọng nhất là gọi `hasNext()` lặp lại trước `next()`, vì đây là nơi dễ làm mất phần tử do bộ đệm không được quản lý đúng.

## 13. Checklist hoàn thiện iterator lọc

Trước khi dùng iterator lọc trong ứng dụng, hãy xác nhận:

1. Iterator nguồn và predicate được kiểm tra null ngay khi tạo.
2. Bộ đệm dùng cờ riêng để phân biệt “chưa có phần tử” với một phần tử null hợp lệ.
3. `prepareNext()` không đọc thêm khi đã có phần tử trong bộ đệm.
4. Mỗi phần tử nguồn được kiểm tra tối đa một lần trong một lượt duyệt.
5. `hasNext()` lặp lại không làm mất phần tử phù hợp đã tìm thấy.
6. `next()` tự chuẩn bị dữ liệu và ném `NoSuchElementException` khi hết kết quả.
7. Chính sách `remove()` được công bố rõ ràng; không chuyển tiếp sai phần tử khi đã prefetch.
8. Predicate không tự sửa collection nguồn hoặc tạo tác dụng phụ phụ thuộc số lần gọi.
9. Chính sách fail-fast, snapshot hoặc weakly consistent của nguồn được giữ nguyên.
10. Kiểm thử có nguồn rỗng, không có kết quả, toàn bộ phù hợp, null, nhiều lần hasNext và next sau khi hết.

Iterator lọc cho phép tách điều kiện chọn phần tử khỏi cấu trúc lưu trữ của collection. Nhờ bộ đệm nhìn trước và trạng thái rõ ràng, client chỉ nhận phần tử phù hợp theo nhu cầu, giữ nguyên thứ tự nguồn và không cần cấp phát một collection trung gian chứa toàn bộ kết quả.

