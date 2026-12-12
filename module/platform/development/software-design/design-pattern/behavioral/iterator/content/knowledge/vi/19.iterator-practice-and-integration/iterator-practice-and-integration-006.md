# Xây dựng iterator lọc và ghép nguồn với bộ kiểm thử hợp đồng

Iterator cho phép mã sử dụng duyệt tuần tự mà không cần biết dữ liệu được lưu trong danh sách, tệp, cơ sở dữ liệu hay một nguồn khác. Khi kết hợp nhiều iterator, ta có thể tạo một luồng phần tử mới mà không cần gom tất cả dữ liệu vào một collection trung gian. Khi bọc thêm một iterator lọc, mã sử dụng chỉ nhận những phần tử thỏa điều kiện.

Bài thực hành này xây dựng hai iterator có thể kết hợp: `FilteringIterator` lọc phần tử theo predicate và `ConcatIterator` ghép nhiều nguồn theo thứ tự. Sau đó, ta tạo pipeline lười từ hai iterator và kiểm tra hợp đồng bằng JUnit. Trọng tâm là thứ tự, tính lười, trạng thái bộ đệm, hành vi khi hết dữ liệu và khả năng ghép các thành phần nhỏ thành một API dễ dự đoán.

## 1. Xác định hợp đồng trước khi cài đặt

Trước khi viết mã, hãy thống nhất hành vi quan sát được của từng iterator. Một implementation có thể dùng cấu trúc nội bộ khác nhau, nhưng phải giữ hợp đồng mà mã sử dụng dựa vào.

Với cả hai iterator, các quy tắc cơ bản là:

- `hasNext()` trả về `true` khi có thể lấy thêm một phần tử bằng `next()`.
- Gọi `hasNext()` nhiều lần trước một lần `next()` không được bỏ qua hoặc thay đổi phần tử kế tiếp.
- `next()` không yêu cầu người gọi phải gọi `hasNext()` trước.
- Khi không còn phần tử, `next()` ném `NoSuchElementException`.
- Thứ tự phần tử được trả về phải được xác định rõ.
- Trạng thái và bộ đệm thuộc về từng iterator; không chia sẻ một iterator có trạng thái giữa các lượt duyệt độc lập.

Hai implementation trong bài chọn không hỗ trợ `remove()`. Điều này giúp hợp đồng đơn giản và tránh xóa nhầm phần tử nguồn khi iterator bọc ngoài đã đọc trước hoặc bỏ qua phần tử. Nếu một API cần hỗ trợ xóa, phải định nghĩa riêng phần tử nào được xem là phần tử cuối cùng trả về và cách chuyển tiếp thao tác đến nguồn.

## 2. Cài đặt `FilteringIterator`

`FilteringIterator` nhận một iterator nguồn và một `Predicate`. Nó đọc ứng viên từ nguồn cho đến khi tìm được phần tử phù hợp. Vì `hasNext()` có thể được gọi nhiều lần trước `next()`, iterator cần giữ ứng viên đã tìm thấy trong bộ đệm một phần tử.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<T> implements Iterator<T> {
    private final Iterator<? extends T> source;
    private final Predicate<? super T> predicate;

    private boolean nextReady;
    private boolean finished;
    private T nextItem;

    public FilteringIterator(
            Iterator<? extends T> source,
            Predicate<? super T> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepareNext() {
        if (nextReady || finished) {
            return;
        }

        while (source.hasNext()) {
            T candidate = source.next();
            if (predicate.test(candidate)) {
                nextItem = candidate;
                nextReady = true;
                return;
            }
        }

        finished = true;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return nextReady;
    }

    @Override
    public T next() {
        prepareNext();
        if (!nextReady) {
            throw new NoSuchElementException();
        }

        T result = nextItem;
        nextItem = null;
        nextReady = false;
        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "Removing through a filtering iterator is not supported");
    }
}
```

Ba trạng thái có ý nghĩa khác nhau:

- `nextReady` cho biết bộ đệm đang giữ một phần tử hợp lệ.
- `nextItem` giữ chính phần tử đó. Không dùng `nextItem != null` để kiểm tra bộ đệm vì `null` có thể là phần tử hợp lệ nếu predicate chấp nhận nó.
- `finished` ghi nhận nguồn đã cạn. Sau khi cờ này được đặt, iterator không cần hỏi nguồn thêm lần nữa.

`prepareNext()` là nơi duy nhất tiến nguồn. Nếu đã có phần tử trong bộ đệm, phương thức trả về ngay. Vì vậy, một chuỗi gọi `hasNext()` liên tiếp không chạy predicate lặp lại trên cùng ứng viên. Khi `next()` lấy phần tử ra, cờ bộ đệm được đặt lại để lần gọi tiếp theo có thể tìm phần tử mới.

Giả sử nguồn là `[1, 2, 3, 4, 5]` và predicate giữ số chẵn. Lần `hasNext()` đầu tiên kiểm tra `1`, sau đó `2`, lưu `2` và trả về `true`. Gọi `hasNext()` thêm lần nữa vẫn trả `true` mà không kiểm tra `3`. `next()` trả `2`; lần chuẩn bị tiếp theo mới tiếp tục với `3`.

Predicate nên có hành vi ổn định và tránh tác dụng phụ. Việc tìm phần tử có thể xảy ra bên trong `hasNext()`, nên chỉ một lời gọi kiểm tra cũng có thể chạy predicate nhiều lần. Nếu predicate ném ngoại lệ, ứng viên đã được lấy khỏi iterator nguồn; iterator bọc không thể tự động đưa ứng viên đó trở lại. Đây là một phần của hành vi lỗi cần được tài liệu hóa nếu predicate có thể thất bại.

## 3. Cài đặt `ConcatIterator`

Ghép nguồn theo thứ tự, hay concatenation, nghĩa là tiêu thụ hết nguồn thứ nhất rồi mới chuyển sang nguồn thứ hai, tiếp tục như vậy cho đến nguồn cuối cùng. Ví dụ ghép `[1, 2]`, `[]` và `[3, 4]` tạo ra `[1, 2, 3, 4]`.

Iterator ghép không cần sao chép các phần tử. Nó chỉ giữ danh sách các iterator nguồn và chỉ số của nguồn hiện tại:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ConcatIterator<T> implements Iterator<T> {
    private final List<Iterator<? extends T>> sources;
    private int sourceIndex;

    public ConcatIterator(
            List<? extends Iterator<? extends T>> sources) {
        Objects.requireNonNull(sources, "sources");

        this.sources = new ArrayList<>(sources.size());
        for (Iterator<? extends T> source : sources) {
            this.sources.add(Objects.requireNonNull(source, "source"));
        }
    }

    @Override
    public boolean hasNext() {
        while (sourceIndex < sources.size()) {
            if (sources.get(sourceIndex).hasNext()) {
                return true;
            }
            sourceIndex++;
        }
        return false;
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return sources.get(sourceIndex).next();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "Removing through a concatenating iterator is not supported");
    }
}
```

`hasNext()` bỏ qua các nguồn đã cạn bằng cách tăng `sourceIndex`. Nếu nguồn hiện tại còn phần tử, nó trả về ngay. Nếu tất cả nguồn đều cạn, chỉ số sẽ đi đến cuối danh sách và những lần kiểm tra sau trả `false`.

Constructor sao chép danh sách tham chiếu iterator và kiểm tra từng phần tử khác `null`; nó không sao chép dữ liệu bên trong nguồn. Danh sách iterator nguồn được cố định sau khi tạo đối tượng, trong khi mỗi iterator nguồn vẫn giữ quy tắc thay đổi dữ liệu riêng. Iterator ghép không thể tự biến các nguồn không an toàn thành nguồn an toàn luồng hoặc nguồn bất biến.

Ghép theo thứ tự khác với trộn các nguồn đã sắp xếp. Với concatenation, toàn bộ phần tử nguồn A xuất hiện trước mọi phần tử nguồn B. Nếu yêu cầu là hợp nhất nhiều dãy đã sắp xếp thành một dãy vẫn tăng dần, cần thuật toán merge so sánh phần tử đầu của các nguồn đang hoạt động, thường dùng hàng đợi ưu tiên. Không nên gọi hai hành vi đó bằng cùng một hợp đồng.

## 4. Kết hợp iterator thành pipeline lười

Hai iterator có thể được lồng trực tiếp. Ví dụ sau ghép hai nguồn số nguyên rồi lọc số chẵn:

```java
import java.util.Iterator;
import java.util.List;

Iterator<Integer> joined = new ConcatIterator<>(List.of(
        List.of(1, 2, 3).iterator(),
        List.of(4, 5, 6).iterator()
));

Iterator<Integer> evenNumbers =
        new FilteringIterator<>(joined, number -> number % 2 == 0);

while (evenNumbers.hasNext()) {
    System.out.println(evenNumbers.next());
}
```

Kết quả là `2`, `4`, `6`. `ConcatIterator` chỉ đọc nguồn tiếp theo khi nguồn hiện tại đã cạn. `FilteringIterator` chỉ đọc đủ số ứng viên để tìm kết quả kế tiếp. Không có collection kết quả trung gian chứa toàn bộ dữ liệu.

Có thể biểu diễn pipeline bằng một `Iterable` để mỗi lần gọi `iterator()` tạo trạng thái duyệt mới, miễn là các nguồn thành phần cũng có thể tạo iterator mới:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<Iterable<? extends Integer>> groups = List.of(
        List.of(1, 2, 3),
        List.of(4, 5, 6)
);

Iterable<Integer> allNumbers = () -> {
    List<Iterator<? extends Integer>> iterators = new ArrayList<>();
    for (Iterable<? extends Integer> group : groups) {
        iterators.add(group.iterator());
    }
    return new ConcatIterator<>(iterators);
};

Iterable<Integer> evenNumbers = () ->
        new FilteringIterator<>(allNumbers.iterator(), n -> n % 2 == 0);
```

Giờ đây, mỗi lần `evenNumbers.iterator()` được gọi sẽ tạo iterator ghép mới và iterator lọc mới. Điều này hỗ trợ nhiều lượt duyệt nếu các `Iterable` bên trong có thể duyệt lại. Nếu một thành phần chỉ là nguồn một lần như iterator đã tiêu thụ, stream đã đóng hoặc cursor không thể mở lại, `Iterable` bọc ngoài cũng không thể tự làm nó trở thành nguồn nhiều lượt.

Lưu ý rằng hai iterator trên chỉ quản lý việc duyệt phần tử. Nếu một iterator nguồn thực tế sở hữu tệp, cursor hoặc kết nối, hợp đồng đóng tài nguyên cần được thiết kế riêng và truyền qua pipeline. Không được giả định `break` hoặc việc iterator ghép cạn tự động đóng mọi nguồn bên dưới.

## 5. Phân tích chi phí và tính lười

Gọi `N` là tổng số phần tử của tất cả nguồn, `M` là số phần tử được bộ lọc chấp nhận, với `M <= N`.

| Thành phần | Công việc | Chi phí tổng quát |
|---|---|---|
| `ConcatIterator` | Kiểm tra và tiêu thụ từng nguồn theo thứ tự | `O(N + S)` với `S` là số nguồn |
| `FilteringIterator` | Kiểm tra mỗi ứng viên bằng predicate tối đa một lần | `O(N × C_p)` nếu `C_p` là chi phí predicate |
| Pipeline ghép rồi lọc | Ghép và lọc khi người dùng yêu cầu kết quả | `O(S + N × (C_s + C_p))` với chi phí nguồn `C_s` |
| Bộ nhớ phụ | Danh sách iterator nguồn và bộ đệm một phần tử | `O(S)` cho ghép và `O(1)` cho lọc |

Các biểu thức trên giả định iterator nguồn có chi phí thao tác ổn định. Với nguồn từ xa, `C_s` có thể bao gồm I/O hoặc độ trễ mạng. Một lần gọi `hasNext()` của iterator lọc có thể quét qua nhiều phần tử không phù hợp; tổng số phần tử được kiểm tra trong cả lượt duyệt vẫn không vượt quá số phần tử nguồn nếu mỗi nguồn tuân thủ hợp đồng iterator.

Tính lười có nghĩa là không thực hiện trước công việc chưa cần thiết. Nó không có nghĩa là mỗi lần gọi `hasNext()` đều nhanh hoặc không có tác dụng phụ. Với predicate tốn thời gian hoặc nguồn chặn, lần tìm kết quả kế tiếp có thể có độ trễ lớn. Vì thế cần đo cả tổng thời gian tiêu thụ và độ trễ khi tìm từng phần tử.

## 6. Xây dựng bộ kiểm thử hợp đồng

Kiểm thử hợp đồng tập trung vào hành vi mà mọi iterator cần tuân thủ, thay vì kiểm tra cấu trúc nội bộ như tên cờ hoặc cách lưu bộ đệm. Có thể viết một hàm kiểm thử dùng chung nhận factory tạo iterator và danh sách kết quả mong đợi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.function.Supplier;

final class IteratorContractAssertions {
    private IteratorContractAssertions() {
    }

    static void assertIteratorContract(
            Supplier<Iterator<Integer>> factory,
            List<Integer> expected) {
        Iterator<Integer> iterator = factory.get();
        List<Integer> actual = new ArrayList<>();

        while (iterator.hasNext()) {
            assertTrue(iterator.hasNext(),
                    "Repeated hasNext must preserve the next element");
            actual.add(iterator.next());
        }

        assertEquals(expected, actual);
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Áp dụng hợp đồng chung cho từng implementation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class IteratorContractTest {
    @Test
    void filteringIteratorSatisfiesContract() {
        IteratorContractAssertions.assertIteratorContract(
                () -> new FilteringIterator<>(
                        List.of(1, 2, 3, 4).iterator(), n -> n % 2 == 0),
                List.of(2, 4)
        );
    }

    @Test
    void concatIteratorSatisfiesContract() {
        IteratorContractAssertions.assertIteratorContract(
                () -> new ConcatIterator<>(List.of(
                        List.of(1, 2).iterator(),
                        Collections.<Integer>emptyIterator(),
                        List.of(3, 4).iterator()
                )),
                List.of(1, 2, 3, 4)
        );
    }

    @Test
    void filteringDoesNotEvaluateBufferedElementAgain() {
        AtomicInteger predicateCalls = new AtomicInteger();
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 2, 3).iterator(),
                n -> {
                    predicateCalls.incrementAndGet();
                    return n % 2 == 0;
                }
        );

        assertTrue(iterator.hasNext());
        assertEquals(2, predicateCalls.get());

        assertTrue(iterator.hasNext());
        assertEquals(2, predicateCalls.get());

        assertEquals(2, iterator.next());
        assertEquals(2, predicateCalls.get());
    }

    @Test
    void nextWorksWithoutCallingHasNextFirst() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(8).iterator(), n -> true);

        assertEquals(8, iterator.next());
    }

    @Test
    void concatenationSkipsEmptySourcesAndPreservesSourceOrder() {
        Iterator<Integer> iterator = new ConcatIterator<>(List.of(
                Collections.<Integer>emptyIterator(),
                List.of(10, 20).iterator(),
                Collections.<Integer>emptyIterator(),
                List.of(30).iterator()
        ));

        assertEquals(List.of(10, 20, 30), drain(iterator));
    }

    @Test
    void concatDoesNotConsumeLaterSourceBeforeEarlierSourceEnds() {
        AtomicInteger firstCalls = new AtomicInteger();
        AtomicInteger secondCalls = new AtomicInteger();
        Iterator<Integer> iterator = new ConcatIterator<>(List.of(
                new CountingIterator<>(List.of(1), firstCalls),
                new CountingIterator<>(List.of(2), secondCalls)
        ));

        assertEquals(1, iterator.next());
        assertEquals(1, firstCalls.get());
        assertEquals(0, secondCalls.get());

        assertEquals(2, iterator.next());
        assertEquals(1, secondCalls.get());
    }

    @Test
    void filteringAndConcatenationComposeWithoutMaterializingResults() {
        Iterator<Integer> joined = new ConcatIterator<>(List.of(
                List.of(1, 2, 3).iterator(),
                List.of(4, 5, 6).iterator()
        ));
        Iterator<Integer> result =
                new FilteringIterator<>(joined, n -> n > 2 && n % 2 == 0);

        assertEquals(List.of(4, 6), drain(result));
    }

    private static List<Integer> drain(Iterator<Integer> iterator) {
        List<Integer> result = new java.util.ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }
}
```

Trong dự án thực tế, đặt `assertIteratorContract` và `drain` trong lớp kiểm thử hoặc lớp tiện ích package-private để các bài kiểm thử dùng chung. Ví dụ trên minh họa JUnit 5; các import static của assertion và các import Java cần được đặt ở đầu file kiểm thử.

## 7. Mở rộng kiểm thử cho các trường hợp biên

Bộ kiểm thử hợp đồng chung là nền tảng. Mỗi implementation còn cần các trường hợp đặc thù để phát hiện lỗi trạng thái và lỗi ghép nguồn.

| Trường hợp | `FilteringIterator` | `ConcatIterator` |
|---|---|---|
| Không có phần tử nguồn | Trả về rỗng; `next()` ném `NoSuchElementException` | Danh sách nguồn rỗng cho kết quả rỗng |
| Không có phần tử phù hợp | Quét nguồn một lần rồi giữ trạng thái cạn | Không áp dụng trực tiếp |
| Mọi phần tử đều phù hợp | Trả đủ phần tử đúng thứ tự | Trả đủ phần tử của từng nguồn đúng thứ tự |
| Nhiều lần `hasNext()` | Không đánh giá lại ứng viên đã lưu | Không bỏ qua phần tử ở nguồn hiện tại |
| Nguồn con rỗng | Không áp dụng trực tiếp | Bỏ qua nguồn rỗng và tiếp tục nguồn kế tiếp |
| Phần tử `null` | Được hỗ trợ nếu predicate chấp nhận | Được chuyển tiếp như phần tử bình thường |
| Predicate ném ngoại lệ | Ngoại lệ được truyền ra; ứng viên đã lấy khỏi nguồn | Không áp dụng trực tiếp |
| `remove()` | Ném `UnsupportedOperationException` theo hợp đồng đã chọn | Ném `UnsupportedOperationException` theo hợp đồng đã chọn |

Nên bổ sung kiểm thử xác nhận constructor từ chối nguồn hoặc predicate `null`, nếu đó là quy tắc API đã chọn. Với `ConcatIterator`, kiểm tra danh sách nguồn `null` và phần tử iterator `null`. Với `FilteringIterator`, kiểm tra nguồn rỗng, predicate luôn `true`, predicate luôn `false` và predicate nhận được `null` khi nguồn cho phép.

Nếu iterator nguồn bọc collection có fail-fast, kiểm thử thay đổi cấu trúc collection theo đúng hợp đồng của collection đó. Không khẳng định mọi iterator đều phải ném `ConcurrentModificationException`: fail-fast chỉ là cơ chế phát hiện lỗi best-effort của một số collection, không phải bảo đảm đồng bộ hoặc bảo vệ luồng.

## 8. Kiểm thử tính lười bằng nguồn có thể quan sát

Kiểm thử kết quả cuối cùng chưa đủ để chứng minh iterator lười. Một implementation có thể đọc hết nguồn ngay trong constructor rồi vẫn trả kết quả đúng. Hãy tạo iterator nguồn có bộ đếm để quan sát số lần `next()` được gọi:

```java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;

final class CountingIterator<T> implements Iterator<T> {
    private final Iterator<T> delegate;
    private final AtomicInteger nextCalls;

    CountingIterator(List<T> values, AtomicInteger nextCalls) {
        this.delegate = values.iterator();
        this.nextCalls = nextCalls;
    }

    @Override
    public boolean hasNext() {
        return delegate.hasNext();
    }

    @Override
    public T next() {
        if (!delegate.hasNext()) {
            throw new NoSuchElementException();
        }
        nextCalls.incrementAndGet();
        return delegate.next();
    }
}
```

Với nguồn `[1, 2, 3, 4]` và predicate giữ `2`, lần `hasNext()` đầu tiên của iterator lọc chỉ cần đọc `1` và `2`. Bộ đếm phải bằng hai; gọi `hasNext()` thêm lần nữa khi bộ đệm đã sẵn sàng vẫn giữ bộ đếm bằng hai. Sau khi gọi `next()` để nhận `2`, lần kiểm tra tiếp theo mới đọc thêm nguồn.

Với iterator ghép, có thể dùng một `CountingIterator` cho từng nguồn. Khi nguồn thứ nhất còn phần tử, iterator thứ hai chưa cần được đọc. Chỉ sau khi nguồn đầu tiên cạn, `ConcatIterator` mới hỏi nguồn kế tiếp. Đây là kiểm thử trực tiếp cho tính lười và thứ tự chuyển nguồn.

## 9. Tích hợp với collection, thay đổi dữ liệu và đa luồng

Hai implementation giữ tham chiếu đến iterator nguồn. Nếu collection nền thay đổi trong khi duyệt, hành vi phụ thuộc iterator nguồn. Với `ArrayList`, một số thay đổi cấu trúc ngoài iterator có thể khiến iterator ném `ConcurrentModificationException` ở lần thao tác tiếp theo. Với collection khác, quy tắc có thể khác. Iterator bọc ngoài không nên che giấu hoặc hứa hẹn một mức nhất quán mà nguồn không cung cấp.

`FilteringIterator` và `ConcatIterator` đều có trạng thái có thể thay đổi trong `hasNext()` và `next()`. Chúng không an toàn luồng. Không chia sẻ cùng một instance giữa nhiều luồng nếu không có đồng bộ hóa và hợp đồng phân chia phần tử rõ ràng. Thông thường, mỗi lượt duyệt nên có iterator riêng.

Đối với `Iterable`, hãy tạo iterator mới trong mỗi lời gọi `iterator()`. Nếu tạo iterator một lần rồi trả lại cùng instance cho mọi lượt duyệt, trạng thái đã tiêu thụ của lượt trước sẽ ảnh hưởng lượt sau. Ngay cả khi lớp bọc tạo iterator mới, nguồn thành phần cũng phải hỗ trợ tạo iterator mới để thực sự có thể duyệt lại.

Nếu nguồn thành phần sở hữu tài nguyên như tệp hoặc cursor, cần xác định rõ ai đóng từng nguồn khi pipeline dừng sớm. Hai lớp ví dụ trong bài không đóng nguồn và không nhận quyền sở hữu tài nguyên có thể đóng; đó là lựa chọn có chủ ý để tập trung vào hợp đồng duyệt phần tử. Một API tích hợp nguồn có tài nguyên phải mở rộng hợp đồng vòng đời, ví dụ bằng một đối tượng `AutoCloseable` bao quanh toàn pipeline.

## 10. Quy trình hoàn thành bài thực hành

Khi xây dựng một iterator mới hoặc ghép các iterator có sẵn, hãy làm theo thứ tự:

1. Viết hợp đồng quan sát được: thứ tự phần tử, điều kiện hết, hành vi `next()` khi cạn và hỗ trợ hay không hỗ trợ `remove()`.
2. Cài đặt từng iterator độc lập; giữ trạng thái tối thiểu và chỉ đọc nguồn khi cần kết quả kế tiếp.
3. Ghép nguồn theo một ngữ nghĩa rõ ràng như nối tiếp hoặc trộn có sắp xếp; không nhập nhằng hai cách này.
4. Kiểm thử hợp đồng chung bằng factory để tái sử dụng cùng assertion cho nhiều implementation.
5. Kiểm thử riêng bộ đệm, nguồn rỗng, kết quả thưa, phần tử `null`, lỗi predicate và thứ tự chuyển nguồn.
6. Dùng nguồn có bộ đếm để xác minh constructor không tiêu thụ dữ liệu trước và các lần `hasNext()` lặp lại không đọc thừa.
7. Xác định quyền sở hữu tài nguyên và khả năng duyệt lại trước khi công bố API `Iterable` hoặc pipeline tích hợp.

Khi hai iterator tuân thủ hợp đồng và giữ trạng thái riêng, chúng có thể được kết hợp thành pipeline lười mà không cần biết cấu trúc lưu trữ bên dưới. Bộ kiểm thử hợp đồng giúp bảo vệ hành vi chung, còn các kiểm thử đặc thù chứng minh tính lười và thứ tự ghép nguồn. Đây là nền tảng để mở rộng iterator sang các nguồn dữ liệu thực tế mà vẫn giữ API đơn giản và có thể dự đoán.
