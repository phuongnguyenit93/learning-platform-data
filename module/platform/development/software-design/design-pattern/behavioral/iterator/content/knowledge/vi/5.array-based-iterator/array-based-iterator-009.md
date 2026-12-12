# Chạy thử tập hợp rỗng, một phần tử, null và các phần tử trùng

Khi tự cài đặt Iterator cho một tập hợp dùng mảng, các trường hợp nhỏ thường bộc lộ lỗi cursor rõ nhất. Tập hợp rỗng kiểm tra ranh giới đầu và cuối; tập hợp có một phần tử kiểm tra việc chuyển từ còn dữ liệu sang hết dữ liệu; phần tử `null` xác nhận iterator không dùng `null` làm dấu hiệu kết thúc; các phần tử trùng xác nhận iterator duyệt theo vị trí chứ không loại bỏ giá trị lặp.

Bài này xây dựng một `ArraySequence<E>` có mảng động và iterator một chiều. Collection giữ các phần tử theo thứ tự thêm vào, cho phép `null` và giá trị trùng. Iterator có cursor riêng, kiểm tra hết phần tử bằng kích thước collection và hỗ trợ xóa phần tử vừa trả về. Sau khi cài đặt, ta chạy kiểm thử JUnit 5 cho các trường hợp biên và các quy tắc trạng thái quan trọng.

## 1. Xác định hợp đồng trước khi viết code

Trước khi cài đặt, cần quyết định collection sẽ có hành vi gì. Với `ArraySequence<E>` trong bài này, hợp đồng là:

| Đặc điểm | Hành vi được chọn |
| --- | --- |
| Thứ tự | Giữ nguyên thứ tự thêm phần tử |
| Giá trị `null` | Cho phép lưu và trả về `null` |
| Phần tử trùng | Cho phép; mỗi lần thêm tạo một vị trí riêng |
| Collection rỗng | `hasNext()` trả về `false`; `next()` ném `NoSuchElementException` |
| Iterator mới | Bắt đầu từ đầu và có cursor độc lập |
| Xóa qua iterator | Hỗ trợ `remove()` cho phần tử vừa được `next()` trả về |
| Thay đổi cấu trúc bên ngoài | Iterator đang hoạt động phát hiện và ném `ConcurrentModificationException` ở thao tác kiểm tra tiếp theo |
| Thay thế phần tử tại chỗ | Không làm thay đổi cấu trúc; iterator vẫn có thể tiếp tục |

Một điểm quan trọng là `null` không đồng nghĩa với “không còn phần tử”. Iterator dùng `cursor < size` để xác định còn dữ liệu hay không. Vì thế, `next()` có thể trả về `null` một cách hợp lệ khi vị trí hiện tại chứa `null`.

Tương tự, iterator không dùng giá trị phần tử để xác định tính duy nhất. Nếu collection chứa `"An"`, `"Binh"`, `"An"`, iterator phải trả về cả ba vị trí theo đúng thứ tự.

## 2. Cài đặt collection dùng mảng động

Java không cho tạo trực tiếp mảng có kiểu tham số tổng quát như `new E[capacity]`. Cách thông dụng là dùng `Object[]` để lưu dữ liệu và ép kiểu tại điểm đọc. Collection phải quản lý riêng `size`, tức số phần tử đang có, vì độ dài mảng là sức chứa (capacity), có thể lớn hơn số phần tử thực tế.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class ArraySequence<E> implements Iterable<E> {
    private Object[] elements = new Object[4];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    @SuppressWarnings("unchecked")
    public E get(int index) {
        checkElementIndex(index);
        return (E) elements[index];
    }

    public E set(int index, E element) {
        checkElementIndex(index);
        @SuppressWarnings("unchecked")
        E previous = (E) elements[index];
        elements[index] = element;
        return previous;
    }

    @SuppressWarnings("unchecked")
    public E removeAt(int index) {
        checkElementIndex(index);
        E removed = (E) elements[index];
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }
        elements[--size] = null;
        modCount++;
        return removed;
    }

    private void ensureCapacity(int minimumCapacity) {
        if (minimumCapacity <= elements.length) {
            return;
        }
        int newCapacity = Math.max(minimumCapacity, elements.length * 2);
        elements = java.util.Arrays.copyOf(elements, newCapacity);
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index + ", size: " + size);
        }
    }

    @Override
    public Iterator<E> iterator() {
        return new ArraySequenceIterator();
    }

    private final class ArraySequenceIterator implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < size;
        }

        @Override
        public E next() {
            checkForComodification();
            if (cursor >= size) {
                throw new NoSuchElementException();
            }
            lastReturned = cursor;
            return ArraySequence.this.get(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned < 0) {
                throw new IllegalStateException("Chưa có phần tử hợp lệ để xóa");
            }
            ArraySequence.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;
            expectedModCount = modCount;
        }
    }
}
```

Các trường và phương thức có vai trò riêng:

- `elements` là mảng chứa tham chiếu tới các phần tử. Phần chưa sử dụng có thể chứa `null`, vì vậy không thể dùng giá trị mảng để suy ra số phần tử.
- `size` là số phần tử hợp lệ ở các vị trí từ `0` đến `size - 1`.
- `modCount` tăng khi cấu trúc thay đổi, ở đây là khi thêm hoặc xóa phần tử.
- `cursor` trong iterator là vị trí sẽ được trả về bởi lần gọi `next()` kế tiếp.
- `lastReturned` ghi vị trí được trả về gần nhất để `remove()` xóa đúng phần tử.
- `expectedModCount` là phiên bản cấu trúc mà iterator mong đợi.

`set()` chỉ thay giá trị tại vị trí có sẵn nên không tăng `modCount`. `add()` và `removeAt()` làm thay đổi kích thước nên tăng `modCount`. Khi iterator tự xóa qua `remove()`, nó cập nhật `expectedModCount` sau khi collection thay đổi để tiếp tục duyệt hợp lệ.

## 3. Kiểm tra collection rỗng

Với collection rỗng, `size == 0`, do đó `cursor < size` là `false`. `hasNext()` phải trả về `false` ngay từ đầu. Nếu client gọi `next()` khi không còn phần tử, iterator phải ném `NoSuchElementException`.

```java
ArraySequence<String> empty = new ArraySequence<>();
Iterator<String> iterator = empty.iterator();

System.out.println(iterator.hasNext()); // false
iterator.next(); // NoSuchElementException
```

Không nên trả về `null` khi đã hết phần tử. Collection cho phép `null`, nên cách đó sẽ khiến client không phân biệt được hai tình huống: phần tử hiện tại thực sự là `null`, hoặc iterator đã hết dữ liệu.

## 4. Kiểm tra collection có một phần tử

Với một phần tử, iterator bắt đầu ở `cursor = 0`, `size = 1`:

1. Trước khi đọc, `hasNext()` trả về `true` vì `0 < 1`.
2. `next()` trả phần tử tại vị trí `0` rồi tăng cursor thành `1`.
3. Sau khi đọc, `hasNext()` trả về `false` vì `1 < 1` là sai.
4. Một lần gọi `next()` tiếp theo ném `NoSuchElementException`.

```java
ArraySequence<String> one = new ArraySequence<>();
one.add("An");

Iterator<String> iterator = one.iterator();
System.out.println(iterator.hasNext()); // true
System.out.println(iterator.next());    // An
System.out.println(iterator.hasNext()); // false
```

Trường hợp này kiểm tra ranh giới cuối của iterator. Một lỗi thường gặp là dùng `cursor <= size`, khiến iterator truy cập vượt khỏi phần tử cuối cùng. Điều kiện đúng là `cursor < size`.

## 5. Kiểm tra phần tử `null`

Collection trong bài cho phép `null`. Iterator phải trả về `null` như một phần tử bình thường và vẫn tăng cursor sau khi đọc:

```java
ArraySequence<String> values = new ArraySequence<>();
values.add(null);

Iterator<String> iterator = values.iterator();
System.out.println(iterator.hasNext()); // true
System.out.println(iterator.next());    // null
System.out.println(iterator.hasNext()); // false
```

Điều kiện kết thúc phải dựa trên vị trí và `size`, không dựa trên giá trị phần tử. Cách triển khai sau là sai nếu collection cho phép `null`:

```java
// Sai: null có thể là một phần tử hợp lệ.
E next = elements[cursor++];
if (next == null) {
    return null; // Không thể phân biệt null hợp lệ với hết dữ liệu.
}
```

Một cách đúng là kiểm tra ranh giới trước khi đọc:

```java
if (cursor >= size) {
    throw new NoSuchElementException();
}
return (E) elements[cursor++];
```

Nếu một collection không cho phép `null`, nên kiểm tra và từ chối ngay ở phương thức `add()` bằng `Objects.requireNonNull`. Khi đó, iterator vẫn phải dùng cursor và size để kiểm tra hết phần tử; không nên biến giá trị phần tử thành giao thức kết thúc ngầm định.

## 6. Kiểm tra các phần tử trùng nhau

Iterator duyệt từng vị trí trong collection. Nó không phải là một cấu trúc loại bỏ trùng lặp. Nếu cùng một giá trị được thêm hai lần, hai vị trí đều phải xuất hiện trong lượt duyệt.

```java
ArraySequence<String> values = new ArraySequence<>();
values.add("An");
values.add("Binh");
values.add("An");

for (String value : values) {
    System.out.println(value);
}
// An
// Binh
// An
```

Không nên dùng `Set` trung gian để tạo iterator cho một sequence nếu hợp đồng yêu cầu giữ phần tử trùng và thứ tự. Làm như vậy sẽ thay đổi ngữ nghĩa collection. Nếu cần một collection không trùng, đó là một abstraction khác với quy tắc thêm phần tử riêng.

## 7. Trạng thái cursor và các trường hợp dễ sai

Iterator cần duy trì bất biến: `cursor` luôn nằm trong khoảng từ `0` đến `size` trong một lượt duyệt hợp lệ. `lastReturned` bằng `-1` khi chưa có phần tử nào được trả về hoặc phần tử vừa trả về đã bị xóa; nếu không, nó là chỉ số của phần tử gần nhất mà `next()` trả về.

| Thao tác | Điều kiện | Thay đổi trạng thái |
| --- | --- | --- |
| `hasNext()` | Collection không bị thay đổi ngoài iterator | Không đổi cursor; trả `cursor < size` |
| `next()` | Còn phần tử | Ghi `lastReturned = cursor`, sau đó tăng cursor |
| `next()` khi hết | `cursor >= size` | Ném `NoSuchElementException` |
| `remove()` trước `next()` | `lastReturned == -1` | Ném `IllegalStateException` |
| `remove()` hợp lệ | Có `lastReturned` hợp lệ | Xóa vị trí đó, lùi cursor về vị trí bị xóa, cập nhật phiên bản |
| `remove()` hai lần liên tiếp | Phần tử gần nhất đã bị xóa | Ném `IllegalStateException` |
| Thêm/xóa qua collection | `modCount` tăng | Iterator cũ ném `ConcurrentModificationException` khi kiểm tra tiếp theo |

`hasNext()` không được tăng cursor. Client có thể gọi `hasNext()` nhiều lần mà không làm mất phần tử tiếp theo. Đây là điều kiện quan trọng để vòng lặp `while (iterator.hasNext())` hoạt động ổn định.

## 8. Kiểm thử JUnit 5 cho bốn trường hợp được yêu cầu

Các kiểm thử sau tập trung vào collection rỗng, một phần tử, `null` và giá trị trùng. Chúng cũng kiểm tra ranh giới cuối và bảo đảm nhiều lần gọi `hasNext()` không làm thay đổi trạng thái.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ArraySequenceBasicTest {
    @Test
    void emptyCollectionHasNoNextElement() {
        ArraySequence<String> values = new ArraySequence<>();
        Iterator<String> iterator = values.iterator();

        assertTrue(values.isEmpty());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void oneElementIsReturnedExactlyOnce() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullIsReturnedAsAValidElement() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add(null);
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void duplicateValuesAreReturnedAtTheirOwnPositions() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        values.add("Binh");
        values.add("An");
        Iterator<String> iterator = values.iterator();

        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void repeatedHasNextDoesNotConsumeTheNextElement() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
    }
}
```

Bốn kiểm thử đầu tương ứng trực tiếp với các trường hợp trong đề bài. Kiểm thử thứ năm xác nhận `hasNext()` chỉ quan sát trạng thái, không tiêu thụ phần tử. Khi chạy JUnit, tất cả kiểm thử phải hoàn tất mà không có assertion thất bại.

## 9. Kiểm thử iterator độc lập, xóa và thay đổi collection

Ngoài các trường hợp cơ bản, cần xác nhận mỗi lần gọi `iterator()` tạo một cursor riêng, `remove()` điều chỉnh cursor đúng và thay đổi cấu trúc bên ngoài làm iterator cũ mất hiệu lực.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class ArraySequenceStateTest {
    @Test
    void iteratorsHaveIndependentCursors() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        values.add("Binh");
        Iterator<String> first = values.iterator();
        Iterator<String> second = values.iterator();

        assertEquals("An", first.next());
        assertEquals("Binh", first.next());
        assertEquals("An", second.next());
    }

    @Test
    void iteratorRemoveDoesNotSkipFollowingElement() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        values.add("Binh");
        values.add("Chi");
        Iterator<String> iterator = values.iterator();

        assertEquals("An", iterator.next());
        iterator.remove();

        assertEquals("Binh", iterator.next());
        assertEquals("Chi", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void externalStructuralChangeInvalidatesIterator() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        Iterator<String> iterator = values.iterator();
        values.add("Binh");

        assertThrows(ConcurrentModificationException.class,
            iterator::hasNext);
    }
}
```

Các kiểm thử này xác nhận trạng thái cursor độc lập giữa hai iterator, việc xóa phần tử hiện tại không làm bỏ qua phần tử kế tiếp và cơ chế fail-fast phát hiện thay đổi cấu trúc ngoài iterator.

## 10. Độ phức tạp và các lỗi thường gặp

Với mảng động, các thao tác chính có chi phí:

| Thao tác | Độ phức tạp thường gặp | Giải thích |
| --- | --- | --- |
| `hasNext()` | `O(1)` | So sánh cursor với size |
| `next()` | `O(1)` | Đọc một vị trí và tăng cursor |
| `add()` | Amortized `O(1)` | Thường ghi vào cuối; đôi lúc phải cấp phát và sao chép mảng |
| `get(index)` | `O(1)` | Truy cập trực tiếp theo chỉ số |
| `removeAt(index)` | `O(n)` | Có thể phải dịch chuyển các phần tử phía sau |
| `Iterator.remove()` | `O(n)` | Dùng thao tác xóa theo chỉ số và cập nhật cursor |

Các lỗi thường gặp khi cài đặt:

- Dùng `cursor <= size` thay vì `cursor < size`, gây truy cập vượt giới hạn.
- Dùng `null` để đánh dấu hết dữ liệu trong collection cho phép lưu `null`.
- Dùng một cursor chung trong collection, khiến hai iterator ảnh hưởng trạng thái của nhau.
- Quên tăng `modCount` khi thêm hoặc xóa phần tử.
- Tăng `modCount` khi chỉ thay thế giá trị tại vị trí có sẵn dù hợp đồng không xem đó là thay đổi cấu trúc.
- Xóa phần tử nhưng không lùi cursor, khiến phần tử dịch chuyển vào vị trí vừa xóa bị bỏ qua.
- Cho `hasNext()` tăng cursor, khiến việc kiểm tra nhiều lần làm mất phần tử.
- Không đặt lại `lastReturned` sau khi xóa, cho phép xóa lặp một phần tử.

## Kết luận

Iterator cho tập hợp dùng mảng cần quản lý rõ `size`, `cursor`, vị trí trả về gần nhất và phiên bản cấu trúc. Dựa vào `cursor < size`, iterator xử lý đúng collection rỗng và phần tử `null`; duyệt theo vị trí giúp giữ các giá trị trùng; `next()` ném `NoSuchElementException` khi hết phần tử; `remove()` cập nhật cursor và phiên bản theo hợp đồng. Chạy kiểm thử với tập hợp rỗng, một phần tử, `null`, giá trị trùng và các thay đổi trong lúc duyệt giúp phát hiện sớm lỗi biên trước khi dùng iterator trong collection thực tế.
