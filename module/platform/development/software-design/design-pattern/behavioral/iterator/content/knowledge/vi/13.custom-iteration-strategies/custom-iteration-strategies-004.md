# Chuẩn bị phần tử kế tiếp để hasNext() không làm mất dữ liệu

Một iterator tùy chỉnh đôi khi phải đọc dữ liệu từ nguồn chỉ cung cấp thao tác lấy phần tử kế tiếp. Thao tác đọc đó có thể tiêu thụ dữ liệu ngay lập tức: đọc một token từ parser, nhận một bản ghi từ luồng, lấy một thông điệp khỏi hàng đợi hoặc nhận một sự kiện từ API. Nếu cài đặt `hasNext()` bằng cách gọi thao tác đọc nguồn mỗi lần client hỏi, iterator có thể bỏ mất phần tử khi `hasNext()` được gọi nhiều lần trước `next()`.

Cách giải quyết là dùng **lookahead buffer**: lần đầu `hasNext()` cần biết có phần tử hay không, iterator đọc trước tối đa một phần tử và giữ nó trong bộ đệm. Những lần `hasNext()` tiếp theo chỉ kiểm tra trạng thái bộ đệm. `next()` lấy phần tử đã chuẩn bị, xóa trạng thái bộ đệm để lượt đọc kế tiếp có thể tiếp tục. Nhờ vậy, `hasNext()` có thể được gọi lặp lại mà không làm mất, nhân đôi hoặc tiêu thụ nhiều phần tử hơn yêu cầu.

## Mục tiêu

Sau bài học, bạn có thể:

- Nhận biết nguồn dữ liệu dạng pull có thể bị tiêu thụ khi đọc trước.
- Giải thích vì sao `hasNext()` phải có hành vi idempotent trong một lượt iterator ổn định.
- Cài đặt lookahead buffer chỉ giữ một phần tử kế tiếp.
- Phân biệt trạng thái có phần tử, hết nguồn và lỗi đọc nguồn.
- Xử lý phần tử `null` mà không nhầm với tín hiệu kết thúc.
- Kiểm thử việc gọi lặp `hasNext()`, gọi `next()` trực tiếp, nguồn rỗng và lỗi nguồn.

## Vấn đề khi đọc trước trong hasNext()

Hợp đồng thông thường của `Iterator<E>` quy định `hasNext()` trả lời liệu còn phần tử để duyệt hay không; phương thức không được làm mất phần tử mà `next()` phải trả về. Với collection trong bộ nhớ, việc kiểm tra thường đơn giản: so sánh cursor với kích thước. Nhưng một nguồn pull có thể chỉ có thao tác `readNext()` và thao tác đó lấy phần tử ra khỏi nguồn.

Giả sử nguồn có các token `A`, `B`, `C`. Cách cài đặt sai gọi `readNext()` trong mỗi lần `hasNext()`:

```java
// Sai: mỗi lần hỏi lại tiêu thụ thêm một token.
public boolean hasNext() {
    nextItem = source.readNext();
    return nextItem != null;
}
```

Client có thể gọi:

```java
while (iterator.hasNext()) {
    if (someCondition()) {
        continue;
    }
    process(iterator.next());
}
```

Nếu `hasNext()` được gọi hai lần liên tiếp, lần đầu đọc `A` và lưu nó, lần thứ hai đọc `B` rồi ghi đè `A`. Khi `next()` chạy, `A` đã bị mất khỏi lượt duyệt. Lỗi tương tự xảy ra khi client gọi `hasNext()` để kiểm tra nhiều lần trước khi quyết định lấy phần tử.

Hành vi mong muốn là:

1. Nếu chưa có phần tử được chuẩn bị, đọc nguồn một lần.
2. Lưu phần tử đó vào bộ đệm và đánh dấu đã chuẩn bị.
3. Mọi lần `hasNext()` tiếp theo trả `true` mà không đọc nguồn thêm.
4. `next()` trả phần tử đang đệm, xóa bộ đệm và cho phép chuẩn bị phần tử tiếp theo.

```mermaid
stateDiagram-v2
    [*] --> NEEDS_FETCH
    NEEDS_FETCH --> READY: pull trả về một phần tử
    NEEDS_FETCH --> EXHAUSTED: pull báo hết nguồn
    READY --> READY: hasNext() / true
    READY --> NEEDS_FETCH: next() lấy phần tử đã đệm
    EXHAUSTED --> EXHAUSTED: hasNext() / false
    EXHAUSTED --> EXHAUSTED: next() / NoSuchElementException
```

## Hợp đồng của lookahead buffer

Một iterator dùng lookahead buffer cần biểu diễn ít nhất ba trạng thái:

| Trạng thái | Ý nghĩa | `hasNext()` | `next()` |
|---|---|---|---|
| `NEEDS_FETCH` | Chưa chuẩn bị phần tử kế tiếp | Đọc nguồn một lần để xác định trạng thái | Cũng phải chuẩn bị trước khi trả phần tử |
| `READY` | Đã có một phần tử trong bộ đệm | Trả `true`, không đọc nguồn | Trả phần tử trong bộ đệm rồi chuyển về `NEEDS_FETCH` |
| `EXHAUSTED` | Nguồn đã báo hết | Trả `false`, không đọc lại nguồn | Ném `NoSuchElementException` |

Điểm quan trọng là `READY` phải lưu được một phần tử có giá trị `null` nếu nguồn cho phép `null`. Không nên dùng `bufferedItem == null` để biểu diễn cả “chưa có phần tử” lẫn “phần tử là null”. Hãy dùng cờ riêng như `prepared`, hoặc một trạng thái enum, để tách trạng thái iterator khỏi giá trị phần tử.

Tương tự, không nên dùng `null` để biểu diễn kết thúc nguồn nếu phần tử `null` là dữ liệu hợp lệ. Nguồn cần một tín hiệu kết thúc riêng, ví dụ `PullResult.end()`, một kiểu kết quả có trường `isEnd`, hoặc một giao thức rõ ràng khác. Nếu API nguồn bảo đảm không bao giờ trả `null` cho phần tử, có thể dùng `null` làm sentinel, nhưng giới hạn đó phải được ghi rõ trong hợp đồng.

## Thiết kế kiểu kết quả cho nguồn pull

Ví dụ trong bài dùng một nguồn pull có phương thức `pull()`. Mỗi lần gọi phương thức này, nguồn tiêu thụ tối đa một phần tử và trả một trong hai kết quả: có phần tử hoặc hết nguồn. `PullResult<T>` dùng cờ `end` riêng, vì vậy giá trị phần tử có thể là `null`.

```java
public final class PullResult<T> {
    private final boolean end;
    private final T value;

    private PullResult(boolean end, T value) {
        this.end = end;
        this.value = value;
    }

    public static <T> PullResult<T> item(T value) {
        return new PullResult<>(false, value);
    }

    public static <T> PullResult<T> end() {
        return new PullResult<>(true, null);
    }

    public boolean isEnd() {
        return end;
    }

    public T value() {
        if (end) {
            throw new IllegalStateException("Kết quả kết thúc không có phần tử");
        }
        return value;
    }
}
```

Giao diện nguồn:

```java
@FunctionalInterface
public interface PullSource<T> {
    // Mỗi lần gọi tiêu thụ một phần tử hoặc trả về tín hiệu kết thúc.
    PullResult<T> pull();
}
```

Trong dự án thực tế, đặt mỗi kiểu `public` trong một file Java riêng. Hợp đồng của `PullSource<T>` cần được xác định rõ:

- Mỗi kết quả `item(value)` đại diện cho đúng một phần tử đã được lấy khỏi nguồn.
- `end()` là tín hiệu kết thúc ổn định; sau khi nhận được, iterator không gọi nguồn lại.
- `item(null)` là một phần tử hợp lệ nếu miền dữ liệu cho phép `null`.
- Nguồn không trả `null` thay cho một `PullResult`; iterator sẽ xem đó là lỗi hợp đồng.
- Nếu `pull()` ném lỗi, nguồn nên có chính sách xác định về việc đã tiêu thụ dữ liệu hay chưa. Iterator cần quyết định có cho phép thử lại hay ghi nhớ lỗi.

Một API khác có thể dùng `Optional<T>` nếu phần tử `null` bị cấm. Khi `null` là dữ liệu hợp lệ, `Optional<T>` không thể biểu diễn trực tiếp `Optional.of(null)`, vì vậy một kiểu kết quả riêng như trên an toàn hơn.

## Cài đặt LookaheadIterator<T>

Iterator dưới đây giữ tối đa một phần tử. `prepareNext()` là nơi duy nhất gọi `source.pull()`. Cả `hasNext()` và `next()` đều có thể gọi hàm này; nếu phần tử đã được chuẩn bị hoặc nguồn đã kết thúc, hàm không đọc thêm.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class LookaheadIterator<T> implements Iterator<T> {
    private final PullSource<T> source;

    private boolean prepared;
    private boolean exhausted;
    private T bufferedItem;
    private RuntimeException failure;

    public LookaheadIterator(PullSource<T> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    private void prepareNext() {
        if (failure != null) {
            throw failure;
        }
        if (prepared || exhausted) {
            return;
        }

        try {
            PullResult<T> result = Objects.requireNonNull(
                    source.pull(), "source.pull() must return a PullResult");

            if (result.isEnd()) {
                exhausted = true;
                bufferedItem = null;
            } else {
                bufferedItem = result.value();
                prepared = true;
            }
        } catch (RuntimeException ex) {
            // Không gọi pull() lại sau lỗi có thể xảy ra sau khi nguồn đã tiến.
            failure = ex;
            throw ex;
        }
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return prepared;
    }

    @Override
    public T next() {
        prepareNext();
        if (!prepared) {
            throw new NoSuchElementException("Nguồn đã hết phần tử");
        }

        T item = bufferedItem;
        bufferedItem = null;
        prepared = false;
        return item;
    }
}
```

### Vì sao hasNext() không đọc lặp?

Khi lần đầu gọi `hasNext()`, `prepared` là `false` và `exhausted` là `false`, nên `prepareNext()` gọi `source.pull()`. Nếu nhận `item(A)`, iterator lưu A và đặt `prepared = true`. Lần gọi `hasNext()` thứ hai thấy `prepared == true` nên trả về mà không gọi nguồn.

Khi `next()` chạy, nó gọi `prepareNext()` để hỗ trợ cả trường hợp client gọi `next()` mà không gọi `hasNext()` trước. Nếu bộ đệm đã sẵn sàng, không có lần đọc nguồn mới. Sau khi lấy phần tử, iterator xóa bộ đệm và đặt `prepared = false`. Lần hỏi tiếp theo mới có thể lấy phần tử tiếp theo từ nguồn.

### Vì sao cần trạng thái exhausted?

Khi nguồn trả `end()`, iterator đặt `exhausted = true`. Từ thời điểm đó, `hasNext()` luôn trả `false`, còn `next()` luôn ném `NoSuchElementException`. Nguồn không bị gọi lại sau EOF. Điều này quan trọng với nguồn có thao tác đọc đắt tiền, nguồn mạng hoặc nguồn mà việc đọc sau EOF có thể gây lỗi.

### Vì sao ghi nhớ lỗi nguồn?

Nếu `pull()` ném một runtime exception sau khi đã tiến vị trí đọc bên trong nguồn, việc gọi lại `pull()` có thể bỏ qua dữ liệu hoặc tiếp tục từ một trạng thái không xác định. Ví dụ giữ lỗi trong `failure` làm iterator chuyển sang trạng thái lỗi ổn định: các thao tác tiếp theo ném lại lỗi đã ghi nhận thay vì âm thầm thử đọc tiếp. Đây là chính sách của ví dụ; một nguồn có khả năng retry an toàn có thể chọn hợp đồng khác, nhưng phải định nghĩa rõ.

## Ví dụ nguồn token chỉ đọc tiến

Một tokenizer đơn giản có thể cung cấp dữ liệu bằng cách lấy token tiếp theo. Giả sử nguồn đã có một danh sách token và chỉ cung cấp thao tác `pull()`:

```java
import java.util.List;

final class ListTokenSource implements PullSource<String> {
    private final List<String> tokens;
    private int cursor;

    ListTokenSource(List<String> tokens) {
        this.tokens = tokens;
    }

    @Override
    public PullResult<String> pull() {
        if (cursor >= tokens.size()) {
            return PullResult.end();
        }
        return PullResult.item(tokens.get(cursor++));
    }
}
```

Sử dụng iterator:

```java
ListTokenSource source = new ListTokenSource(List.of("SELECT", "name", "FROM", "users"));
LookaheadIterator<String> tokens = new LookaheadIterator<>(source);

if (tokens.hasNext()) {
    System.out.println(tokens.hasNext()); // true, không tiêu thụ thêm token
    System.out.println(tokens.next());    // SELECT
}

while (tokens.hasNext()) {
    System.out.println(tokens.next());
}
```

Nguồn có thể tiến khi `pull()` được gọi, nhưng iterator chỉ gọi `pull()` một lần cho mỗi phần tử được chuẩn bị. Client có thể hỏi `hasNext()` nhiều lần trước khi nhận token mà không làm mất dữ liệu.

## Thứ tự gọi và số lần đọc nguồn

Với nguồn trả về A, B rồi EOF, các thao tác có kết quả như sau:

| Thao tác client | Kết quả | Số lần gọi `pull()` tích lũy |
|---|---|---:|
| `hasNext()` | `true`, A được đệm | 1 |
| `hasNext()` | `true`, vẫn là A | 1 |
| `hasNext()` | `true`, vẫn là A | 1 |
| `next()` | Trả A, xóa bộ đệm | 1 |
| `next()` | Chuẩn bị và trả B | 2 |
| `hasNext()` | Đọc EOF, trả `false` | 3 |
| `hasNext()` | `false`, không gọi nguồn lại | 3 |
| `next()` | Ném `NoSuchElementException` | 3 |

Lookahead buffer giữ tối đa một phần tử nên bộ nhớ phụ là O(1), không tính bộ nhớ do nguồn tự quản lý. Nếu cần nhìn trước nhiều phần tử, có thể dùng queue làm buffer với giới hạn kích thước; khi đó cần xác định rõ số phần tử đọc trước và hành vi khi buffer đầy.

## So sánh với iterator nguồn đã có hasNext()

Không phải adapter nào cũng cần tự tạo lookahead buffer. Nếu nguồn đã cung cấp một `Iterator<T>` tuân thủ hợp đồng chuẩn, `hasNext()` của nguồn phải cho phép gọi lặp mà không làm mất phần tử. Adapter có thể ủy quyền trực tiếp:

```java
final class DelegatingIterator<T> implements Iterator<T> {
    private final Iterator<T> source;

    DelegatingIterator(Iterator<T> source) {
        this.source = source;
    }

    @Override
    public boolean hasNext() {
        return source.hasNext();
    }

    @Override
    public T next() {
        return source.next();
    }
}
```

Lookahead buffer cần thiết khi nguồn chỉ có thao tác pull tiêu thụ phần tử, hoặc khi logic kiểm tra “còn phần tử không” bắt buộc phải đọc trước. Không nên thêm buffer nếu nguồn đã có một hợp đồng lookahead ổn định và việc ủy quyền trực tiếp là đủ.

## Kiểm thử bằng JUnit 5

Các kiểm thử nên đo cả giá trị trả về và số lần nguồn bị gọi. Dùng một nguồn giả có bộ đếm giúp phát hiện lỗi `hasNext()` đọc lặp:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LookaheadIteratorTest {
    private static <T> PullSource<T> sourceOf(List<T> values) {
        return new PullSource<>() {
            private int cursor;

            @Override
            public PullResult<T> pull() {
                if (cursor >= values.size()) {
                    return PullResult.end();
                }
                return PullResult.item(values[cursor++]);
            }
        };
    }

    @Test
    void repeatedHasNextDoesNotConsumeAnotherItem() {
        AtomicInteger calls = new AtomicInteger();
        PullSource<String> source = () -> {
            int call = calls.getAndIncrement();
            if (call == 0) return PullResult.item("A");
            if (call == 1) return PullResult.item("B");
            return PullResult.end();
        };

        LookaheadIterator<String> iterator = new LookaheadIterator<>(source);

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(1, calls.get());
        assertEquals("A", iterator.next());
        assertEquals(1, calls.get());
        assertEquals("B", iterator.next());
        assertEquals(2, calls.get());
    }

    @Test
    void nextCanBeCalledWithoutCallingHasNextFirst() {
        LookaheadIterator<String> iterator =
                new LookaheadIterator<>(sourceOf(List.of("A", "B")));

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void emptySourceIsRememberedAfterFirstCheck() {
        AtomicInteger calls = new AtomicInteger();
        PullSource<String> source = () -> {
            calls.incrementAndGet();
            return PullResult.end();
        };
        LookaheadIterator<String> iterator = new LookaheadIterator<>(source);

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertEquals(1, calls.get());
    }

    @Test
    void nullCanBeAnActualElement() {
        LookaheadIterator<String> iterator =
                new LookaheadIterator<>(sourceOf(Arrays.asList(null, "B")));

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void sourceFailureIsNotRetriedImplicitly() {
        AtomicInteger calls = new AtomicInteger();
        IllegalStateException failure = new IllegalStateException("read failed");
        PullSource<String> source = () -> {
            calls.incrementAndGet();
            throw failure;
        };
        LookaheadIterator<String> iterator = new LookaheadIterator<>(source);

        assertSame(failure, assertThrows(IllegalStateException.class, iterator::hasNext));
        assertSame(failure, assertThrows(IllegalStateException.class, iterator::next));
        assertEquals(1, calls.get());
    }

    @Test
    void eachPreparedItemIsReturnedExactlyOnce() {
        LookaheadIterator<Integer> iterator =
                new LookaheadIterator<>(sourceOf(List.of(10, 20, 30)));

        assertTrue(iterator.hasNext());
        assertEquals(10, iterator.next());
        assertEquals(20, iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals(30, iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

`sourceOf` trong ví dụ nhận `List<T>` để có thể kiểm thử cả phần tử `null` bằng `Arrays.asList(null, "B")`; `List.of(...)` không chấp nhận `null`. Mỗi lần `pull()` tăng cursor đúng một lần và trả EOF ổn định.

Các ca kiểm thử chính:

| Trường hợp | Điều cần xác minh |
|---|---|
| Gọi `hasNext()` nhiều lần | Nguồn chỉ bị gọi một lần cho phần tử đang đệm |
| Gọi `next()` trực tiếp | Iterator tự chuẩn bị phần tử trước khi trả |
| Nguồn rỗng | EOF được ghi nhớ; nguồn không bị hỏi lại |
| Phần tử `null` | `hasNext()` vẫn trả `true`; `next()` trả `null` hợp lệ |
| Nguồn ném lỗi | Lỗi được ghi nhớ theo chính sách ví dụ; nguồn không bị gọi lại ngầm |
| Duyệt hết nguồn | Mỗi phần tử trả đúng một lần; `next()` sau EOF ném `NoSuchElementException` |

## Những lỗi thường gặp

- **Đọc nguồn mỗi lần gọi `hasNext()`:** các lần kiểm tra liên tiếp tiêu thụ nhiều phần tử và ghi đè phần tử đã đọc trước.
- **Dùng `null` làm cả phần tử lẫn EOF:** iterator không phân biệt được một giá trị `null` hợp lệ với kết thúc nguồn.
- **Không xóa cờ `prepared` sau `next()`:** phần tử đã trả có thể bị trả lại lần nữa.
- **Xóa dữ liệu đệm trước khi lưu vào biến cục bộ:** client có thể nhận `null` hoặc mất phần tử.
- **Không ghi nhớ EOF:** mỗi lần `hasNext()` sau khi hết nguồn vẫn gọi nguồn, có thể gây đọc thừa hoặc lỗi.
- **Để `next()` phụ thuộc vào việc client gọi `hasNext()` trước:** vi phạm cách dùng thông thường của iterator; `next()` phải tự chuẩn bị nếu cần.
- **Thử lại nguồn sau lỗi mà không có hợp đồng retry:** nếu lần đọc lỗi đã tiêu thụ dữ liệu, thử lại có thể bỏ qua phần tử.
- **Dùng một buffer dùng chung giữa các iterator:** nhiều lượt duyệt sẽ tranh chấp phần tử đã chuẩn bị. Mỗi iterator cần trạng thái buffer riêng, trừ khi API được thiết kế rõ là một luồng đơn tiêu thụ.

## Ghi nhớ

Khi nguồn chỉ có thao tác pull tiêu thụ phần tử, iterator cần giữ một lookahead buffer để `hasNext()` không đọc mất dữ liệu. Hãy tách trạng thái “đã chuẩn bị”, “đã hết nguồn” và giá trị phần tử; `null` không nên đồng thời đại diện cho EOF nếu nó có thể là dữ liệu hợp lệ. `hasNext()` chỉ chuẩn bị một lần rồi trả kết quả ổn định; `next()` lấy phần tử đã đệm, xóa trạng thái buffer và cho phép đọc phần tử kế tiếp. Kiểm thử số lần gọi nguồn là cách trực tiếp để phát hiện lỗi đọc trước lặp lại.
