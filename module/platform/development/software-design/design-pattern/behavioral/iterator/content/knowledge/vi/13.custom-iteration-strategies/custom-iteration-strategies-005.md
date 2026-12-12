# Lặp lại hasNext() và lưu đệm kết quả lọc đúng trạng thái

## Mục tiêu bài học

Một iterator lọc chỉ trả về những phần tử thỏa điều kiện. Để trả lời **hasNext()**, nó có thể phải đọc nhiều phần tử từ iterator nguồn cho tới khi tìm thấy một phần tử phù hợp. Nếu mỗi lần gọi **hasNext()** lại quét nguồn từ đầu hoặc đánh giá lại phần tử đã tìm thấy, iterator có thể tiêu thụ dữ liệu sai, lặp tác dụng phụ hoặc bỏ qua kết quả.

Cách thiết kế phù hợp là lưu đệm một phần tử phù hợp và biểu diễn trạng thái bộ đệm một cách tường minh. Khi bộ đệm đã sẵn sàng, những lần gọi **hasNext()** tiếp theo chỉ trả lời dựa trên trạng thái đó. **next()** mới tiêu thụ phần tử trong bộ đệm và chuyển iterator về trạng thái cần tìm phần tử kế tiếp.

Trong module Iterator, mẫu Iterator giúp mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Bài học này tập trung vào cách xây dựng một chiến lược duyệt tùy chỉnh có lọc, trong đó việc gọi lặp **hasNext()** không làm mất kết quả và trạng thái lưu đệm luôn đồng bộ với thao tác **next()**.

Sau bài này, bạn có thể:

- Giải thích vì sao iterator lọc cần bộ đệm look-ahead.
- Thiết kế trạng thái để phân biệt chưa chuẩn bị, có kết quả chờ và đã hết nguồn.
- Cài đặt **hasNext()** có thể gọi lặp mà không đọc lại hoặc đánh giá lại kết quả đã lưu.
- Cài đặt **next()** để tiêu thụ đúng một kết quả và xóa trạng thái bộ đệm.
- Xử lý phần tử **null** mà không nhầm null với bộ đệm rỗng.
- Kiểm thử số lần đánh giá predicate, thứ tự phần tử, nguồn rỗng và trường hợp hết dữ liệu.
- Hiểu chi phí, giới hạn và hành vi khi predicate hoặc iterator nguồn phát sinh ngoại lệ.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. Bài toán của iterator lọc

Giả sử nguồn có các số:

~~~text
1, 2, 3, 4, 5, 6
~~~

Iterator lọc chỉ trả về số chẵn. Khi người gọi hỏi **hasNext()**, iterator phải tìm phần tử phù hợp tiếp theo. Nó có thể đọc 1 rồi 2 từ nguồn để xác định rằng 2 là kết quả tiếp theo.

Nếu iterator không giữ 2 lại, lần gọi **next()** sẽ tiếp tục đọc từ 3 và bỏ mất 2. Nếu mỗi lần gọi **hasNext()** lại tìm kiếm mà không lưu kết quả, iterator có thể đọc tiếp các phần tử khác, đánh giá predicate lặp lại hoặc trả lời không nhất quán.

Mong muốn từ phía mã sử dụng:

~~~java
Iterator<Integer> even = new FilteringIterator<>(
        List.of(1, 2, 3, 4, 5, 6).iterator(),
        value -> value % 2 == 0
);

if (even.hasNext()) {
    // Có kết quả đang chờ, chưa tiêu thụ kết quả đó.
}

if (even.hasNext()) {
    // Vẫn là cùng kết quả đang chờ.
}

System.out.println(even.next()); // 2
System.out.println(even.next()); // 4
System.out.println(even.next()); // 6
~~~

Hai lần kiểm tra đầu đều nói rằng còn phần tử. Cả hai cùng đề cập đến giá trị 2. Chỉ khi **next()** được gọi thì 2 mới được trả về cho người sử dụng iterator lọc.

Đây là điểm khác biệt quan trọng giữa iterator nguồn và iterator lọc:

- Iterator nguồn có thể đã tiến qua 1 và 2 trong lúc tìm kết quả.
- Iterator lọc đã lưu 2 vào bộ đệm, nên với người gọi iterator lọc, 2 vẫn là phần tử kế tiếp chưa được tiêu thụ.

## 2. Ba trạng thái cần phân biệt

Một iterator lọc đơn giản có thể dùng ba trạng thái:

| Trạng thái | Ý nghĩa | Hành vi của hasNext() |
|---|---|---|
| **NEEDS_PREPARATION** | Chưa tìm phần tử phù hợp tiếp theo | Tìm trong nguồn và cập nhật trạng thái |
| **READY** | Đã có một phần tử phù hợp trong bộ đệm | Trả về true mà không đọc thêm nguồn |
| **DONE** | Nguồn đã hết, không còn kết quả phù hợp | Trả về false mà không đọc thêm nguồn |

Sơ đồ chuyển trạng thái:

~~~text
                 tìm thấy phần tử phù hợp
 NEEDS_PREPARATION ------------------------> READY
        |                                      |
        | quét hết nguồn                       | next()
        v                                      |
       DONE <----------------------------------+
        ^
        |
        +--------- không còn kết quả ----------

READY -- hasNext() --> READY
DONE  -- hasNext() --> DONE
~~~

Hai trạng thái **READY** và **DONE** là kết quả đã được xác định. Vì vậy, gọi **hasNext()** nhiều lần ở một trong hai trạng thái này không cần lặp lại quá trình quét nguồn.

Sau khi **next()** lấy phần tử trong bộ đệm, iterator trở về **NEEDS_PREPARATION**. Lần kiểm tra tiếp theo mới tìm phần tử phù hợp tiếp theo.

Không nên gộp ba trạng thái thành một biến **nextValue** rồi dùng **nextValue == null** để xác định bộ đệm có dữ liệu hay không. Nếu nguồn cho phép phần tử null, null có thể là một kết quả hợp lệ. Trạng thái của bộ đệm phải được biểu diễn riêng với giá trị được lưu.

## 3. Cài đặt FilteringIterator

Ví dụ sau cài đặt iterator lọc bằng một phần tử look-ahead. Lớp nhận iterator nguồn và predicate; nó không cần biết nguồn là ArrayList, LinkedList hay một cấu trúc khác.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<E> implements Iterator<E> {

    private enum State {
        NEEDS_PREPARATION,
        READY,
        DONE
    }

    private final Iterator<? extends E> source;
    private final Predicate<? super E> predicate;

    private State state = State.NEEDS_PREPARATION;
    private E nextElement;

    public FilteringIterator(
            Iterator<? extends E> source,
            Predicate<? super E> predicate) {

        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepareNext() {
        if (state != State.NEEDS_PREPARATION) {
            return;
        }

        while (source.hasNext()) {
            E candidate = source.next();

            if (predicate.test(candidate)) {
                nextElement = candidate;
                state = State.READY;
                return;
            }
        }

        nextElement = null;
        state = State.DONE;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return state == State.READY;
    }

    @Override
    public E next() {
        prepareNext();

        if (state != State.READY) {
            throw new NoSuchElementException(
                    "Không còn phần tử thỏa điều kiện"
            );
        }

        E result = nextElement;
        nextElement = null;
        state = State.NEEDS_PREPARATION;

        return result;
    }
}
~~~

Lớp chỉ lưu một phần tử phù hợp tại một thời điểm. Phần tử nguồn không phù hợp bị bỏ qua; phần tử phù hợp được lưu cho tới khi **next()** trả nó về cho người gọi.

Phương thức **remove()** không được ghi đè. Theo mặc định của Iterator trong Java, thao tác này ném **UnsupportedOperationException**. Việc hỗ trợ xóa qua iterator lọc cần một thiết kế riêng để xác định phần tử nào trong nguồn được phép xóa và phối hợp trạng thái của nguồn với bộ đệm. Không nên thêm remove một cách tùy tiện.

## 4. Phân tích prepareNext()

Phương thức **prepareNext()** chịu trách nhiệm chuyển iterator từ trạng thái chưa chuẩn bị sang một trong hai trạng thái đã biết:

~~~java
private void prepareNext() {
    if (state != State.NEEDS_PREPARATION) {
        return;
    }

    while (source.hasNext()) {
        E candidate = source.next();

        if (predicate.test(candidate)) {
            nextElement = candidate;
            state = State.READY;
            return;
        }
    }

    nextElement = null;
    state = State.DONE;
}
~~~

Dòng kiểm tra đầu tiên là điểm quyết định:

~~~java
if (state != State.NEEDS_PREPARATION) {
    return;
}
~~~

Nếu bộ đệm đã có phần tử (**READY**) hoặc nguồn đã hết (**DONE**), phương thức thoát ngay. Vì thế, gọi **hasNext()** nhiều lần không làm iterator nguồn tiến thêm sau khi đã tìm được ứng viên.

Vòng lặp chỉ đọc nguồn khi còn ở trạng thái **NEEDS_PREPARATION**. Mỗi ứng viên được đọc đúng một lần từ nguồn và được kiểm tra bằng predicate. Khi tìm thấy ứng viên phù hợp:

1. Lưu ứng viên vào **nextElement**.
2. Chuyển trạng thái sang **READY**.
3. Kết thúc quá trình chuẩn bị ngay lập tức.

Nếu nguồn hết mà không có ứng viên phù hợp, trạng thái chuyển sang **DONE**. Những lần kiểm tra sau không cần hỏi nguồn thêm lần nữa.

## 5. hasNext() chỉ báo trạng thái đã chuẩn bị

Phương thức **hasNext()** rất ngắn:

~~~java
@Override
public boolean hasNext() {
    prepareNext();
    return state == State.READY;
}
~~~

Nó yêu cầu chuẩn bị nếu cần, rồi trả lời dựa trên trạng thái. Khi đã **READY**, lời gọi tiếp theo không đánh giá predicate lần nữa cho phần tử đang chờ.

Ví dụ:

~~~java
List<Integer> source = List.of(1, 2, 3, 4, 5);
Iterator<Integer> even = new FilteringIterator<>(
        source.iterator(),
        value -> value % 2 == 0
);

System.out.println(even.hasNext()); // true
System.out.println(even.hasNext()); // true
System.out.println(even.hasNext()); // true
System.out.println(even.next());    // 2
~~~

Ba lần kiểm tra đều dựa trên cùng một kết quả 2 đang được lưu. Không có lần nào trong số đó làm mất 2.

Lưu ý rằng **hasNext()** của iterator lọc có thể thực hiện công việc đáng kể: nếu nhiều phần tử liên tiếp không phù hợp, nó phải đọc và kiểm tra chúng cho tới khi tìm được kết quả hoặc hết nguồn. Tính ổn định không đồng nghĩa mỗi lần gọi luôn có độ phức tạp O(1). Khi đã **READY** hoặc **DONE**, lời gọi **hasNext()** lặp lại mới có chi phí O(1).

## 6. next() tiêu thụ đúng một phần tử đệm

Phương thức **next()** cũng gọi **prepareNext()** để hỗ trợ trường hợp người gọi gọi next trực tiếp mà chưa gọi hasNext():

~~~java
@Override
public E next() {
    prepareNext();

    if (state != State.READY) {
        throw new NoSuchElementException();
    }

    E result = nextElement;
    nextElement = null;
    state = State.NEEDS_PREPARATION;

    return result;
}
~~~

Khi trạng thái là **READY**, phương thức thực hiện bốn việc:

1. Lấy giá trị đang được lưu.
2. Xóa tham chiếu bộ đệm.
3. Chuyển về **NEEDS_PREPARATION**.
4. Trả về giá trị vừa lấy.

Chỉ một lần gọi **next()** thành công mới tiêu thụ kết quả đang chờ. Sau đó, iterator có thể chuẩn bị phần tử kế tiếp.

Nếu trạng thái là **DONE**, **next()** ném **NoSuchElementException**. Việc gọi **hasNext()** nhiều lần sau khi hết nguồn không làm thay đổi trạng thái này.

## 7. Vì sao phải tách trạng thái khỏi giá trị bộ đệm?

Giả sử nguồn cho phép null và predicate chấp nhận null:

~~~java
List<String> values = Arrays.asList("A", null, "B");
~~~

Nếu dùng điều kiện **nextElement != null** để xác định có phần tử chờ, iterator sẽ không thể phân biệt hai trường hợp:

- Bộ đệm chưa có phần tử.
- Bộ đệm có một phần tử hợp lệ với giá trị null.

Enum trạng thái giải quyết vấn đề đó. Khi **state == READY**, bộ đệm có một phần tử, bất kể giá trị của phần tử là null hay không.

Ví dụ:

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> source = Arrays.asList("A", null, "B");

Iterator<String> selected = new FilteringIterator<>(
        source.iterator(),
        value -> value == null || value.equals("B")
);

System.out.println(selected.hasNext()); // true
System.out.println(selected.hasNext()); // true
System.out.println(selected.next());    // null
System.out.println(selected.next());    // B
System.out.println(selected.hasNext()); // false
~~~

Lần gọi **hasNext()** đầu tiên đọc A rồi null từ nguồn và lưu null trong bộ đệm. Lần gọi thứ hai thấy trạng thái **READY**, nên không đọc tiếp B. Lần **next()** trả về null và đặt lại trạng thái. Lần **next()** kế tiếp mới tìm và trả về B.

ConcurrentHashMap không cho phép key hoặc value null, nhưng iterator lọc là một chiến lược tổng quát. Vì vậy, cách biểu diễn bộ đệm vẫn cần đúng với các nguồn có thể chứa null.

## 8. Theo dõi số lần predicate được gọi

Một phép kiểm thử hữu ích là đếm số lần predicate được thực thi. Nếu một phần tử phù hợp đã được lưu, gọi **hasNext()** lặp lại không được đánh giá lại predicate cho phần tử đó.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger evaluations = new AtomicInteger();

Iterator<Integer> iterator = new FilteringIterator<>(
        List.of(1, 2, 3, 4).iterator(),
        value -> {
            evaluations.incrementAndGet();
            return value % 2 == 0;
        }
);

System.out.println(iterator.hasNext()); // true
System.out.println(evaluations.get());  // 2: đã xét 1 và 2

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true
System.out.println(evaluations.get());  // vẫn là 2

System.out.println(iterator.next());    // 2
System.out.println(evaluations.get());  // vẫn là 2
~~~

Khi gọi **hasNext()** lần đầu, iterator phải kiểm tra 1 và 2 để tìm số chẵn. Sau khi tìm được 2, nó lưu kết quả và dừng. Các lần kiểm tra tiếp theo chỉ đọc trạng thái **READY**, vì vậy bộ đếm không tăng.

Khi gọi **next()**, phần tử 2 được tiêu thụ nhưng predicate vẫn không cần chạy lại. Lần gọi **hasNext()** tiếp theo mới tiếp tục từ nguồn ở phần tử 3.

Điều này cũng giúp predicate có tác dụng phụ không bị gọi lặp cho cùng ứng viên chỉ vì người dùng hỏi nhiều lần. Tuy vậy, nên ưu tiên predicate thuần (pure predicate), không phụ thuộc tác dụng phụ, thời gian hoặc trạng thái bên ngoài thay đổi liên tục.

## 9. Xử lý predicate và iterator nguồn phát sinh ngoại lệ

Iterator lọc không thể tự động khôi phục mọi lỗi trong quá trình chuẩn bị.

Trong cài đặt ở trên, iterator nguồn đã trả về một ứng viên trước khi predicate được gọi. Nếu predicate ném ngoại lệ, ngoại lệ được truyền tới người gọi. Ứng viên đó đã bị tiêu thụ khỏi iterator nguồn và không được lưu vào bộ đệm.

Ví dụ:

~~~java
Predicate<Integer> predicate = value -> {
    if (value == 3) {
        throw new IllegalArgumentException("Giá trị không hợp lệ");
    }
    return value % 2 == 0;
};
~~~

Nếu iterator đang tìm kết quả và gặp 3, **hasNext()** có thể truyền **IllegalArgumentException** ra ngoài. Không nên giả định gọi lại **hasNext()** sẽ thử lại chính phần tử 3; nguồn đã tiến qua nó.

Tương tự, nếu iterator nguồn ném **ConcurrentModificationException** hoặc một ngoại lệ runtime đại diện cho lỗi I/O từ iterator tùy chỉnh, iterator lọc không nên âm thầm biến ngoại lệ đó thành false. False có nghĩa đã xác định không còn kết quả phù hợp; ngoại lệ có nghĩa quá trình kiểm tra không hoàn tất bình thường.

Nếu nghiệp vụ cần retry, lưu lỗi hoặc khôi phục ứng viên khi predicate thất bại, hãy thiết kế thêm trạng thái như **EVALUATION_FAILED** cùng chính sách retry rõ ràng. Không nên thêm retry mặc định vì predicate có thể có tác dụng phụ và việc chạy lại có thể thực hiện tác dụng phụ lần thứ hai.

## 10. Nhiều cách cài đặt sai

### Sai cách 1: quét lại nguồn mỗi lần hasNext()

~~~java
@Override
public boolean hasNext() {
    while (source.hasNext()) {
        E value = source.next();
        if (predicate.test(value)) {
            return true;
        }
    }
    return false;
}
~~~

Đoạn mã này tiêu thụ ứng viên phù hợp ngay trong **hasNext()** nhưng không lưu nó. Khi **next()** được gọi, phần tử đã mất.

### Sai cách 2: chỉ dùng null để biểu diễn bộ đệm

~~~java
private E nextElement;

@Override
public boolean hasNext() {
    if (nextElement == null) {
        // Tìm phần tử tiếp theo...
    }
    return nextElement != null;
}
~~~

Nếu null là phần tử hợp lệ, trạng thái bộ đệm bị mơ hồ. Dùng cờ hoặc enum trạng thái riêng.

### Sai cách 3: đánh giá lại predicate cho kết quả đã tìm thấy

~~~java
@Override
public boolean hasNext() {
    return sourceHasMatchingElement();
}
~~~

Nếu **sourceHasMatchingElement()** tiếp tục đọc nguồn hoặc chạy predicate mỗi lần gọi, các lần kiểm tra lặp có thể tiêu thụ dữ liệu và lặp tác dụng phụ. Hãy lưu ứng viên phù hợp và đánh dấu **READY**.

### Sai cách 4: không đặt lại trạng thái sau next()

Nếu **next()** trả về phần tử nhưng không chuyển từ **READY** về **NEEDS_PREPARATION**, lần gọi **hasNext()** tiếp theo sẽ báo rằng phần tử cũ vẫn còn. Người gọi có thể nhận cùng một phần tử nhiều lần.

### Sai cách 5: đặt DONE trước khi chắc chắn nguồn đã hết

Nếu iterator đánh dấu **DONE** ngay sau khi tìm thấy một ứng viên, nó sẽ không tìm thêm kết quả sau khi phần tử đệm được tiêu thụ. Chỉ đặt **DONE** khi quá trình quét đã xác định không còn ứng viên phù hợp.

## 11. Kiểm thử bằng JUnit 5

Bộ kiểm thử nên xác nhận nội dung kết quả, số lần đánh giá predicate và chuyển trạng thái. Không chỉ kiểm tra rằng **hasNext()** trả true; cần chứng minh các lần gọi lặp không làm tiêu thụ kết quả đã tìm thấy.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class FilteringIteratorTest {

    @Test
    void repeatedHasNextKeepsTheSameBufferedElement() {
        AtomicInteger evaluations = new AtomicInteger();

        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 2, 3, 4).iterator(),
                value -> {
                    evaluations.incrementAndGet();
                    return value % 2 == 0;
                }
        );

        assertTrue(iterator.hasNext());
        assertEquals(2, evaluations.get());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(2, evaluations.get());

        assertEquals(2, iterator.next());
        assertEquals(2, evaluations.get());
    }

    @Test
    void nextCanPrepareWithoutPriorHasNext() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 3, 4, 6).iterator(),
                value -> value % 2 == 0
        );

        assertEquals(4, iterator.next());
        assertEquals(6, iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void repeatedFalseDoesNotScanAnExhaustedSourceAgain() {
        AtomicInteger evaluations = new AtomicInteger();

        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 3, 5).iterator(),
                value -> {
                    evaluations.incrementAndGet();
                    return value % 2 == 0;
                }
        );

        assertFalse(iterator.hasNext());
        assertEquals(3, evaluations.get());

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertEquals(3, evaluations.get());

        assertThrows(NoSuchElementException.class, iterator::next);
        assertEquals(3, evaluations.get());
    }

    @Test
    void emptySourceHasNoPredicateEvaluation() {
        AtomicInteger evaluations = new AtomicInteger();

        Iterator<Integer> iterator = new FilteringIterator<>(
                List.<Integer>of().iterator(),
                value -> {
                    evaluations.incrementAndGet();
                    return true;
                }
        );

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertEquals(0, evaluations.get());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullCanBeStoredAsAValidBufferedElement() {
        List<String> source = Arrays.asList("A", null, "B");

        Iterator<String> iterator = new FilteringIterator<>(
                source.iterator(),
                value -> value == null || value.equals("B")
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());

        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void everyMatchingElementIsReturnedOnceAndInSourceOrder() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 2, 4, 5, 6, 7).iterator(),
                value -> value % 2 == 0
        );

        List<Integer> actual = new ArrayList<>();

        while (iterator.hasNext()) {
            assertTrue(iterator.hasNext());
            actual.add(iterator.next());
        }

        assertEquals(List.of(2, 4, 6), actual);
    }

    @Test
    void predicateExceptionIsPropagated() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(2, 3, 4).iterator(),
                value -> {
                    if (value == 3) {
                        throw new IllegalArgumentException("bad candidate");
                    }
                    return value % 2 == 0;
                }
        );

        assertEquals(2, iterator.next());
        assertThrows(
                IllegalArgumentException.class,
                iterator::hasNext
        );
    }
}
~~~

Các kiểm thử xác nhận:

- Nhiều lần **hasNext()** không làm mất ứng viên đã lưu.
- Predicate không bị đánh giá lại cho ứng viên đang nằm trong bộ đệm.
- **next()** có thể tự chuẩn bị kết quả khi chưa gọi **hasNext()**.
- Khi hết nguồn, trạng thái **DONE** ngăn việc quét lại.
- Nguồn rỗng không gọi predicate.
- Null có thể là một phần tử đệm hợp lệ.
- Các phần tử phù hợp được trả về đúng thứ tự và đúng một lần.
- Ngoại lệ từ predicate được truyền ra ngoài.

## 12. Độ phức tạp và giới hạn của bộ đệm

Iterator lọc chỉ giữ tối đa một phần tử phù hợp, nên bộ nhớ phụ là **O(1)**.

Nếu nguồn có n phần tử và predicate kiểm tra mỗi phần tử đúng một lần, toàn bộ lượt duyệt có chi phí **O(n)**, không tính chi phí riêng của predicate. Tuy nhiên, thời gian của từng lần gọi **hasNext()** không cố định:

- Nếu phần tử kế tiếp phù hợp ngay, chuẩn bị chỉ kiểm tra một phần tử.
- Nếu phải bỏ qua k phần tử không phù hợp, lần gọi đó thực hiện k + 1 lần kiểm tra.
- Nếu không còn phần tử phù hợp, lần gọi có thể quét hết phần còn lại của nguồn.
- Khi đã **READY** hoặc **DONE**, lời gọi **hasNext()** lặp lại có chi phí O(1).

Bộ đệm một phần tử phù hợp với iterator tuần tự và một consumer. Nếu cần xem trước nhiều phần tử, hãy dùng hàng đợi hoặc bộ đệm có kích thước giới hạn, đồng thời xác định rõ chính sách tiêu thụ và giới hạn bộ nhớ.

Iterator lọc ở ví dụ không thread-safe. Không chia sẻ cùng một instance cho nhiều thread cùng gọi **hasNext()** và **next()**. Nếu nhiều consumer cần duyệt, hãy tạo iterator riêng từ nguồn có thể duyệt lại hoặc thiết kế cơ chế phân phối công việc đồng bộ riêng.

## 13. Checklist trước khi hoàn tất iterator lọc

1. Trạng thái có phân biệt chưa chuẩn bị, có kết quả chờ và đã hết không?
2. Khi **READY**, **hasNext()** có trả true mà không đọc thêm nguồn không?
3. Khi **DONE**, **hasNext()** có trả false mà không quét lại nguồn không?
4. **next()** có tiêu thụ đúng một phần tử đệm và đặt lại trạng thái không?
5. **next()** khi hết có ném **NoSuchElementException** không?
6. Giá trị null có được phân biệt với bộ đệm rỗng không?
7. Predicate có bị đánh giá lặp cho ứng viên đã lưu không?
8. Nếu predicate ném ngoại lệ, hành vi tiêu thụ ứng viên có được mô tả rõ không?
9. Iterator nguồn có thể ném ngoại lệ riêng khi collection bị thay đổi không?
10. Kiểm thử có đếm số lần predicate và kiểm tra cả nguồn rỗng, toàn phần tử bị loại, null và kết quả cuối không?

## Tự đánh giá

1. Vì sao iterator lọc cần lưu đệm phần tử phù hợp?
2. Ba trạng thái **NEEDS_PREPARATION**, **READY** và **DONE** biểu diễn điều gì?
3. Khi đã ở trạng thái **READY**, **hasNext()** có được đọc thêm nguồn không?
4. Sau khi **next()** lấy phần tử đệm, iterator phải chuyển sang trạng thái nào?
5. Vì sao không nên dùng **nextElement == null** để biểu diễn bộ đệm rỗng?
6. Nếu nguồn chứa null và predicate chấp nhận null, iterator phải làm gì?
7. Vì sao cần đếm số lần predicate được gọi trong kiểm thử?
8. Nếu predicate ném ngoại lệ sau khi nguồn đã trả về một ứng viên, điều gì xảy ra trong thiết kế này?
9. Vì sao **hasNext()** của iterator lọc có thể tốn O(n) trong một lần gọi?
10. Vì sao không nên chia sẻ một iterator lọc cho nhiều thread cùng thao tác?

**Gợi ý trả lời:** Iterator lọc phải đọc trước để tìm kết quả nhưng cần giữ ứng viên đó cho lần next() tiếp theo. **NEEDS_PREPARATION** yêu cầu tìm kết quả, **READY** có một phần tử đang chờ, còn **DONE** xác nhận không còn kết quả. Khi **READY**, hasNext() chỉ đọc trạng thái. next() trả về phần tử đệm rồi đặt lại **NEEDS_PREPARATION**. Cần trạng thái riêng vì null vẫn có thể là dữ liệu hợp lệ. Bộ đếm predicate chứng minh ứng viên đang chờ không bị đánh giá lại khi gọi hasNext() nhiều lần. Nếu predicate ném ngoại lệ, ngoại lệ được truyền ra ngoài; ứng viên đã lấy khỏi nguồn chưa được lưu và không tự động được thử lại. Một lần hasNext() có thể quét nhiều phần tử không phù hợp. Iterator dùng chung giữa nhiều thread sẽ tranh chấp trạng thái bộ đệm và trạng thái nguồn.
