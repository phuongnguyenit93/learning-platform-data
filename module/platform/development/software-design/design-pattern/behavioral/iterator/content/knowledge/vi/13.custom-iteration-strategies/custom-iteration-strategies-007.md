# Ghép nhiều iterator thành một chuỗi duyệt liên tục

Trong chương **Thiết kế các chiến lược duyệt tùy chỉnh** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta sẽ xây dựng một iterator hợp thành để nối nhiều lượt duyệt thành một chuỗi liên tục. Client chỉ nhìn thấy một `Iterator<T>` duy nhất, dù dữ liệu đến từ nhiều iterator nguồn. Cách làm này hữu ích khi cần đọc lần lượt nhiều trang kết quả, nhiều phân vùng dữ liệu, nhiều danh sách hoặc nhiều nguồn đã được chia nhỏ.

Ý tưởng cốt lõi là giữ danh sách các iterator nguồn theo thứ tự, cùng một chỉ số cho biết iterator nào đang được sử dụng. Khi iterator hiện tại hết phần tử, iterator hợp thành chuyển sang iterator kế tiếp. Những iterator rỗng được bỏ qua tự động; khi tất cả nguồn đều hết, iterator hợp thành cũng kết thúc.

## 1. Khi nào cần ghép nhiều iterator?

Giả sử ứng dụng nhận dữ liệu từ ba danh sách:

```java
List<String> morning = List.of("An", "Bình");
List<String> afternoon = List.of("Chi");
List<String> evening = List.of("Dũng", "Hà");
```

Nếu muốn xử lý tất cả phần tử theo thứ tự buổi sáng, buổi chiều rồi buổi tối, có thể viết ba vòng lặp riêng. Tuy nhiên, cách đó khiến client phải biết có bao nhiêu nguồn và lặp lại cùng một logic xử lý.

Một iterator hợp thành có thể nối các iterator nguồn thành một luồng duyệt:

```text
Iterator buổi sáng:  An -> Bình -> hết
Iterator buổi chiều: Chi -> hết
Iterator buổi tối:   Dũng -> Hà -> hết

Iterator hợp thành:  An -> Bình -> Chi -> Dũng -> Hà -> hết
```

Client chỉ cần gọi `hasNext()` và `next()` như khi làm việc với iterator thông thường. Chi tiết chuyển từ nguồn này sang nguồn khác được ẩn bên trong iterator hợp thành.

Các tình huống thực tế gồm:

- Ghép nhiều trang dữ liệu đã được tải thành từng trang.
- Duyệt các phân vùng hoặc nhóm bản ghi theo thứ tự.
- Kết hợp kết quả từ nhiều bộ lọc hoặc nguồn dữ liệu.
- Đọc lần lượt nhiều đoạn dữ liệu trong một tệp hoặc nhiều tệp.
- Xử lý các danh sách theo từng nhóm mà không cần tạo một danh sách lớn mới.

## 2. Quy tắc hoạt động của iterator hợp thành

Một `ConcatIterator<T>` cần giữ hai thành phần:

1. Danh sách iterator nguồn, theo thứ tự cần duyệt.
2. Chỉ số `currentIndex`, xác định iterator nguồn hiện tại.

Hai phương thức chính có trách nhiệm như sau:

- `hasNext()` kiểm tra iterator nguồn hiện tại. Nếu nguồn đó đã hết, tăng `currentIndex` và tiếp tục kiểm tra nguồn tiếp theo cho tới khi tìm thấy phần tử hoặc đã kiểm tra hết danh sách nguồn.
- `next()` gọi `hasNext()` để bảo đảm còn phần tử, sau đó lấy phần tử từ iterator nguồn hiện tại. Nếu không còn phần tử ở bất kỳ nguồn nào, ném `NoSuchElementException`.

Minh họa trạng thái:

```text
Nguồn:       [A, B]    []    [C]    [D, E]
Chỉ số:        0        1      2       3

Ban đầu:       ^
Sau A:          ^
Sau B:                   ^  (bỏ qua nguồn rỗng)
Sau C:                           ^
Sau D:                           ^
Sau E:                                  hết
```

`hasNext()` có thể tiến chỉ số nội bộ qua các iterator đã hết, kể cả iterator rỗng. Tuy nhiên, nó không tiêu thụ phần tử của iterator nguồn còn dữ liệu. Vì vậy, gọi `hasNext()` nhiều lần liên tiếp không làm mất phần tử kế tiếp.

## 3. Cài đặt `ConcatIterator<T>`

Ví dụ dưới đây nhận một danh sách iterator nguồn và trả về lần lượt toàn bộ phần tử. Lớp chọn không hỗ trợ `remove()` để tránh phải định nghĩa cách xóa phần tử qua nhiều nguồn khác nhau; lời gọi này luôn ném `UnsupportedOperationException`.

```java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class ConcatIterator<T> implements Iterator<T> {
    private final List<Iterator<? extends T>> iterators;
    private int currentIndex;

    ConcatIterator(List<? extends Iterator<? extends T>> iterators) {
        this.iterators = List.copyOf(iterators);
    }

    @Override
    public boolean hasNext() {
        while (currentIndex < iterators.size()) {
            if (iterators.get(currentIndex).hasNext()) {
                return true;
            }

            // Nguồn hiện tại đã hết; chuyển sang nguồn kế tiếp.
            currentIndex++;
        }

        return false;
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Đã duyệt hết các nguồn");
        }

        return iterators.get(currentIndex).next();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "ConcatIterator không hỗ trợ xóa phần tử"
        );
    }
}
```

`List.copyOf()` tạo một danh sách không sửa đổi được chứa các tham chiếu iterator đã truyền vào. Nó không sao chép trạng thái bên trong các iterator. Mỗi iterator nguồn vẫn là đối tượng có trạng thái riêng và được tiêu thụ khi `ConcatIterator` gọi `next()` trên nó.

Phương thức `hasNext()` dùng vòng `while` thay vì chỉ kiểm tra một iterator. Nhờ đó, nó có thể bỏ qua một hoặc nhiều nguồn rỗng liên tiếp. Nếu `currentIndex` đã bằng `iterators.size()`, không còn nguồn nào để kiểm tra và kết quả là `false`.

## 4. Sử dụng để nối các iterator

Client tạo iterator hợp thành bằng cách truyền các iterator nguồn theo đúng thứ tự:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> morning = List.of("An", "Bình");
List<String> afternoon = List.of("Chi");
List<String> evening = List.of("Dũng", "Hà");

Iterator<String> allNames = new ConcatIterator<>(List.of(
    morning.iterator(),
    afternoon.iterator(),
    evening.iterator()
));

List<String> result = new ArrayList<>();
while (allNames.hasNext()) {
    result.add(allNames.next());
}

System.out.println(result); // [An, Bình, Chi, Dũng, Hà]
```

Iterator hợp thành không cần biết các nguồn dùng `ArrayList`, `LinkedList` hay một cấu trúc dữ liệu khác. Nó chỉ phụ thuộc vào hợp đồng `Iterator<T>`. Đây là cách áp dụng mẫu Iterator để tách logic duyệt khỏi cách tổ chức dữ liệu nguồn.

## 5. Xử lý iterator rỗng và nhiều iterator rỗng liên tiếp

Iterator rỗng là iterator mà `hasNext()` luôn trả về `false`. Một chuỗi nguồn có thể chứa iterator rỗng ở đầu, ở giữa, ở cuối hoặc toàn bộ đều rỗng.

```java
Iterator<Integer> combined = new ConcatIterator<>(List.of(
    List.<Integer>of().iterator(),
    List.of(1, 2).iterator(),
    List.<Integer>of().iterator(),
    List.of(3).iterator(),
    List.<Integer>of().iterator()
));

while (combined.hasNext()) {
    System.out.println(combined.next());
}
```

Kết quả:

```text
1
2
3
```

Các iterator rỗng không đóng góp phần tử nào. `hasNext()` tự bỏ qua chúng cho đến khi tìm thấy nguồn có phần tử tiếp theo. Nếu danh sách nguồn rỗng hoặc tất cả iterator nguồn đều rỗng, `hasNext()` trả về `false` ngay từ đầu và `next()` ném `NoSuchElementException`.

## 6. Tạo `Iterable<T>` để có thể bắt đầu một lượt duyệt mới

`ConcatIterator<T>` ở trên nhận các iterator đã được tạo sẵn. Vì mỗi iterator chỉ tiến một lượt, sau khi tiêu thụ chúng không thể đặt con trỏ về đầu. Nếu muốn hỗ trợ nhiều lượt duyệt, ta có thể giữ các nguồn ở dạng `Iterable<? extends T>` và tạo iterator mới mỗi khi client gọi `iterator()`.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

final class ConcatIterable<T> implements Iterable<T> {
    private final List<Iterable<? extends T>> sources;

    ConcatIterable(List<? extends Iterable<? extends T>> sources) {
        this.sources = List.copyOf(sources);
    }

    @Override
    public Iterator<T> iterator() {
        List<Iterator<? extends T>> cursors =
            new ArrayList<>(sources.size());

        for (Iterable<? extends T> source : sources) {
            cursors.add(source.iterator());
        }

        return new ConcatIterator<>(cursors);
    }
}
```

Ví dụ sử dụng:

```java
List<Iterable<? extends String>> groups = List.of(
    List.of("An", "Bình"),
    List.of("Chi"),
    List.of("Dũng", "Hà")
);

Iterable<String> allNames = new ConcatIterable<>(groups);

for (String name : allNames) {
    System.out.println(name);
}

// Một vòng lặp mới gọi allNames.iterator() và bắt đầu từ nguồn đầu tiên.
for (String name : allNames) {
    System.out.println(name);
}
```

Khả năng duyệt lại phụ thuộc vào từng nguồn. Nếu một nguồn chỉ cung cấp cursor dùng một lần hoặc trả về cùng iterator đã cạn ở mọi lần gọi `iterator()`, `ConcatIterable` cũng không thể tự tạo lại dữ liệu. Với các nguồn có thể duyệt lại như `List`, mỗi lượt mới sẽ có iterator mới và bắt đầu từ đầu.

## 7. Thứ tự, phần tử trùng lặp và giá trị `null`

Iterator hợp thành giữ nguyên thứ tự các nguồn trong danh sách đầu vào và thứ tự phần tử do từng iterator nguồn cung cấp. Nó không sắp xếp, lọc hoặc loại bỏ phần tử trùng lặp.

Ví dụ, nếu nguồn thứ nhất trả về `A`, `B` và nguồn thứ hai trả về `B`, `C`, kết quả là `A`, `B`, `B`, `C`. Nếu muốn loại bỏ trùng lặp, hãy thêm một tầng lọc riêng hoặc đưa dữ liệu qua `Set` phù hợp với yêu cầu thứ tự.

Giá trị `null` được xử lý như một phần tử bình thường nếu iterator nguồn cho phép trả về `null`. `ConcatIterator` không dùng `null` để đánh dấu kết thúc; việc kết thúc được xác định bằng `hasNext()`. Đây là điểm quan trọng vì `null` có thể là dữ liệu hợp lệ trong một số collection.

Danh sách iterator nguồn và danh sách nguồn trong `ConcatIterable` được tạo bằng `List.copyOf`, vì vậy bản thân danh sách chứa nguồn không chấp nhận `null`. Mỗi iterator nguồn cũng phải là một đối tượng hợp lệ.

## 8. Giới hạn của `remove()` và thay đổi nguồn

`Iterator.remove()` là thao tác tùy chọn. Với iterator hợp thành, có hai chính sách thiết kế thường gặp:

- Không hỗ trợ xóa và ném `UnsupportedOperationException`, như ví dụ trong bài.
- Hỗ trợ xóa bằng cách ghi nhớ iterator nguồn đã trả về phần tử gần nhất rồi ủy quyền `remove()` cho iterator đó.

Chính sách thứ hai cần quản lý thêm trạng thái: chỉ được xóa sau một lần `next()` thành công; không xóa lặp lại cùng phần tử; phải xác định hành vi khi iterator nguồn không hỗ trợ xóa. Nếu các nguồn có chính sách khác nhau, client có thể nhận ngoại lệ tùy nguồn. Đối với bài toán chỉ cần nối dữ liệu để đọc, từ chối `remove()` giúp hợp đồng đơn giản và dễ dự đoán hơn.

Iterator hợp thành cũng không tạo snapshot và không đồng bộ các nguồn. Nếu một nguồn là iterator fail-fast như iterator của `ArrayList`, thay đổi cấu trúc nguồn ngoài iterator có thể khiến thao tác tiếp theo ném `ConcurrentModificationException`. Nếu nguồn có iterator weakly consistent hoặc snapshot, hành vi của nguồn đó được giữ nguyên khi đi qua iterator hợp thành.

Khi cần kết quả ổn định, hãy tạo snapshot cho từng nguồn hoặc snapshot chung trước khi tạo iterator hợp thành. Khi nhiều luồng cùng đọc, mỗi luồng nên có iterator hợp thành riêng nếu các nguồn hỗ trợ tạo cursor độc lập. Không chia sẻ một `ConcatIterator` có trạng thái giữa nhiều luồng nếu chưa có cơ chế đồng bộ phù hợp.

## 9. Độ phức tạp và đặc tính vận hành

Giả sử có `k` iterator nguồn và tổng cộng `n` phần tử:

- Việc tạo `ConcatIterator` cần sao chép danh sách tham chiếu nguồn, có chi phí `O(k)`.
- Mỗi iterator nguồn được chuyển qua tối đa một lần khi đã hết.
- Mỗi phần tử được trả về đúng một lần, theo thứ tự nguồn, nên tổng chi phí duyệt là `O(k + n)` nếu các thao tác của iterator nguồn có chi phí hằng số.
- Bộ nhớ phụ của iterator hợp thành là `O(k)` để giữ danh sách nguồn và chỉ số hiện tại; không cần lưu toàn bộ `n` phần tử.

`hasNext()` có thể kiểm tra nhiều iterator rỗng trong một lần gọi, nhưng mỗi nguồn đã hết chỉ bị bỏ qua một lần. Vì thế, chi phí kiểm tra các nguồn được phân bổ qua toàn bộ lượt duyệt.

## 10. Kiểm thử các trường hợp biên bằng JUnit 5

Các kiểm thử nên xác nhận thứ tự nối, khả năng bỏ qua nguồn rỗng, hành vi khi toàn bộ nguồn rỗng, việc gọi `hasNext()` nhiều lần và lỗi khi gọi `next()` sau khi kết thúc.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ConcatIteratorTest {
    @Test
    void concatenatesSourcesInOrderAndSkipsEmptyIterators() {
        Iterator<Integer> iterator = new ConcatIterator<>(List.of(
            List.<Integer>of().iterator(),
            List.of(1, 2).iterator(),
            List.<Integer>of().iterator(),
            List.of(3, 4).iterator()
        ));

        List<Integer> result = new ArrayList<>();
        iterator.forEachRemaining(result::add);

        assertEquals(List.of(1, 2, 3, 4), result);
    }

    @Test
    void emptySourceListHasNoElements() {
        Iterator<Integer> iterator = new ConcatIterator<>(List.of());

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void allEmptySourcesHaveNoElements() {
        Iterator<Integer> iterator = new ConcatIterator<>(List.of(
            List.<Integer>of().iterator(),
            List.<Integer>of().iterator()
        ));

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotConsumeTheNextElement() {
        Iterator<String> iterator = new ConcatIterator<>(List.of(
            List.of("An").iterator(),
            List.of("Bình").iterator()
        ));

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("Bình", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        Iterator<Integer> iterator = new ConcatIterator<>(
            List.of(List.of(1).iterator())
        );

        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void concatIterableCreatesANewCombinedIteratorForEachPass() {
        ConcatIterable<Integer> values = new ConcatIterable<>(List.of(
            List.of(1, 2),
            List.of(3)
        ));

        assertEquals(List.of(1, 2, 3), collect(values.iterator()));
        assertEquals(List.of(1, 2, 3), collect(values.iterator()));
    }

    private static <T> List<T> collect(Iterator<T> iterator) {
        List<T> result = new ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }
}
```

Các bài kiểm thử này kiểm tra cả chuỗi nguồn rỗng lẫn chuỗi có dữ liệu. Kiểm thử `repeatedHasNextDoesNotConsumeTheNextElement` đặc biệt quan trọng: `hasNext()` có thể bỏ qua nguồn đã hết nhưng không được tiêu thụ phần tử tiếp theo. Kiểm thử cuối xác nhận `ConcatIterable` tạo lượt duyệt mới khi các nguồn thành phần có thể duyệt lại.

## 11. Checklist khi thiết kế iterator hợp thành

- Giữ thứ tự iterator nguồn đúng với thứ tự mong muốn của kết quả.
- Trong `hasNext()`, lặp qua tất cả nguồn đã hết cho tới khi tìm thấy phần tử hoặc hết danh sách nguồn.
- Không gọi `next()` trên iterator nguồn nếu `hasNext()` của nguồn đó trả về `false`.
- Khi toàn bộ nguồn đã hết, `next()` của iterator hợp thành phải ném `NoSuchElementException`.
- Quy định rõ `remove()` được hỗ trợ hay bị từ chối.
- Không giả định iterator hợp thành tạo snapshot, đồng bộ nguồn hoặc thay đổi chính sách nhất quán của iterator nguồn.
- Nếu cần nhiều lượt duyệt, giữ các nguồn dưới dạng `Iterable` và tạo iterator mới trong mỗi lần gọi `iterator()`.
- Kiểm thử nguồn rỗng, nguồn rỗng xen kẽ, nguồn đơn, nhiều nguồn, gọi `hasNext()` lặp lại và gọi `next()` sau khi kết thúc.

## Ghi nhớ

Ghép nhiều iterator là cách kết hợp các lượt duyệt tuần tự thành một luồng phần tử duy nhất. Iterator hợp thành giữ danh sách nguồn và chỉ số hiện tại; `hasNext()` bỏ qua các nguồn đã hết, còn `next()` lấy phần tử từ nguồn đầu tiên còn dữ liệu. Thứ tự và chính sách thay đổi dữ liệu của từng nguồn vẫn được giữ nguyên. Nếu cần duyệt lại, hãy cung cấp một `Iterable` tạo iterator mới cho từng nguồn ở mỗi lượt; nếu chỉ có iterator đã tạo, lượt duyệt hợp thành cũng chỉ dùng được một lần.
