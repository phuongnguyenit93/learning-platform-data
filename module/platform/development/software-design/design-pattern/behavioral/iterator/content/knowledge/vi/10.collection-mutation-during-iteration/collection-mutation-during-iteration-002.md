# Xóa bằng Iterator.remove() theo đúng trạng thái của iterator

Khi cần xóa phần tử trong lúc duyệt collection, hãy dùng `Iterator.remove()` nếu iterator hỗ trợ thao tác này. Phương thức `remove()` xóa **phần tử mà lần gọi `next()` gần nhất đã trả về**. Mỗi lần gọi `next()` chỉ cho phép một lần `remove()` tương ứng; gọi `remove()` trước `next()` hoặc gọi hai lần liên tiếp mà chưa có `next()` mới sẽ ném `IllegalStateException`.

Quy tắc trạng thái này giúp iterator giữ được vị trí duyệt sau khi phần tử bị xóa. Với danh sách dựa trên mảng, nếu phần tử vừa trả về nằm trước cursor, cursor phải lùi một vị trí vì các phần tử phía sau đã dịch trái. Iterator tự cài đặt cần theo dõi phần tử được trả về gần nhất và cập nhật cursor cùng trạng thái kiểm tra thay đổi cấu trúc.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích chính xác phần tử mà `Iterator.remove()` xóa.
- Nhận biết các trạng thái hợp lệ và không hợp lệ của lời gọi `remove()`.
- Xóa phần tử an toàn trong vòng lặp `while` dùng iterator.
- Giải thích vì sao xóa trực tiếp collection trong enhanced `for` thường gây `ConcurrentModificationException`.
- Cài đặt `remove()` cho iterator tùy chỉnh bằng `cursor`, `lastReturned` và `expectedModCount`.
- Kiểm thử xóa phần tử đầu, giữa, cuối, các phần tử liên tiếp và các trường hợp trạng thái sai.

## Hợp đồng của Iterator.remove()

`Iterator<E>` định nghĩa `remove()` như một thao tác tùy chọn. Khi được hỗ trợ, nó xóa phần tử cuối cùng được trả về bởi iterator. Phương thức không nhận đối số vì iterator đã biết phần tử nào vừa được duyệt.

| Trạng thái iterator | Gọi `remove()` | Kết quả |
|---|---|---|
| Vừa tạo, chưa gọi `next()` | Không hợp lệ | `IllegalStateException` |
| Đã gọi `next()` một lần | Hợp lệ nếu implementation hỗ trợ | Xóa phần tử vừa được `next()` trả về |
| Đã gọi `remove()` sau `next()` | Không hợp lệ nếu chưa có `next()` mới | `IllegalStateException` |
| Gọi `hasNext()` sau `next()` nhưng chưa remove | Vẫn hợp lệ | `hasNext()` không tiêu thụ phần tử; `remove()` vẫn xóa phần tử vừa trả về |
| Gọi `next()` thêm lần nữa | Hợp lệ | Phần tử mới trở thành phần tử có thể xóa |
| Iterator không hỗ trợ xóa | Không được hỗ trợ | `UnsupportedOperationException` |

Một chuỗi thao tác hợp lệ:

```text
iterator() -> next() -> remove() -> next() -> remove()
```

Một số chuỗi không hợp lệ:

```text
iterator() -> remove()                 // IllegalStateException
iterator() -> next() -> remove() -> remove() // IllegalStateException
```

Lưu ý rằng `remove()` xóa đúng phần tử mà iterator vừa trả về, không phải phần tử mà `next()` sẽ trả về tiếp theo. Nếu collection chứa các giá trị trùng nhau, iterator vẫn xóa đúng phần tử tại vị trí đã duyệt, không tìm một phần tử khác chỉ vì nó có giá trị bằng nhau.

## Xóa phần tử trong khi duyệt bằng iterator

Ví dụ sau xóa các số chẵn khỏi một `ArrayList`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<Integer> values = new ArrayList<>(List.of(1, 2, 4, 5, 6, 7));
Iterator<Integer> iterator = values.iterator();

while (iterator.hasNext()) {
    Integer value = iterator.next();
    if (value % 2 == 0) {
        iterator.remove();
    }
}

System.out.println(values); // [1, 5, 7]
```

Iterator vừa điều khiển việc lấy phần tử, vừa thông báo cho collection nền rằng phần tử vừa trả về cần bị xóa. Implementation có thể điều chỉnh cursor và bộ đếm thay đổi cấu trúc để lượt duyệt tiếp tục hợp lệ.

Không nên xóa trực tiếp qua collection trong vòng lặp enhanced `for`:

```java
for (Integer value : values) {
    if (value % 2 == 0) {
        values.remove(value); // Có thể làm iterator ẩn bị fail-fast.
    }
}
```

Vòng lặp enhanced `for` trên `Iterable` sử dụng một iterator do trình biên dịch tạo ra, nhưng mã bên trong không có tham chiếu đến iterator đó. Khi gọi `values.remove(value)`, collection bị thay đổi từ bên ngoài iterator đang duyệt. Với iterator fail-fast của `ArrayList`, thao tác duyệt tiếp theo thường ném `ConcurrentModificationException`. Không nên dựa vào việc ngoại lệ xuất hiện ở một dòng cụ thể vì fail-fast chỉ là cơ chế phát hiện theo nỗ lực tốt nhất.

Nếu chỉ cần xóa theo một điều kiện đơn giản và collection hỗ trợ, `removeIf` là lựa chọn rõ ràng:

```java
values.removeIf(value -> value % 2 == 0);
```

Hãy dùng vòng lặp iterator khi cần thực hiện thêm logic theo từng phần tử, cần kiểm soát thời điểm xóa hoặc đang xây dựng một thuật toán duyệt cụ thể. `removeIf` phù hợp khi điều kiện xóa có thể diễn đạt trực tiếp bằng `Predicate`.

## Vì sao iterator phải nhớ phần tử vừa trả về?

Để thực hiện `remove()`, iterator cần biết phần tử nào đã được trả về gần nhất. Một implementation phổ biến duy trì hai trạng thái:

- `cursor`: vị trí mà lần gọi `next()` tiếp theo sẽ đọc.
- `lastReturned`: chỉ số hoặc nút mà lần gọi `next()` gần nhất đã trả về; giá trị đặc biệt như `-1` hoặc `null` biểu thị hiện chưa có phần tử hợp lệ để xóa.

Với danh sách dựa trên mảng, giả sử dữ liệu là `[A, B, C, D]` và cursor ban đầu ở `0`:

```text
Ban đầu:       [A] [B] [C] [D]
cursor = 0, lastReturned = -1

Sau next():    [A] [B] [C] [D]
                 ^
cursor = 1, lastReturned = 0

Sau remove():  [B] [C] [D]
                 ^
cursor = 0, lastReturned = -1
```

Khi xóa A, các phần tử phía sau dịch trái. Cursor phải lùi từ `1` về `0`, để lần `next()` tiếp theo trả B thay vì bỏ qua B. `lastReturned` được đặt về trạng thái không hợp lệ để ngăn xóa hai lần cùng một phần tử.

Nếu phần tử vừa trả về ở vị trí cuối trước cursor, quy tắc điều chỉnh vẫn giống nhau: sau khi xóa phần tử đó, cursor giảm một đơn vị. Đây là lý do implementation phải cập nhật cursor sau thao tác xóa.

## Cài đặt một custom collection có Iterator.remove()

Ví dụ dưới đây tạo `MutableSequence<E>` dựa trên `ArrayList<E>`. Collection cung cấp `iterator()` mới cho mỗi lượt duyệt. Iterator tùy chỉnh theo dõi `cursor`, `lastReturned` và `expectedModCount`; khi chính iterator xóa phần tử, nó cập nhật cursor và đồng bộ lại bộ đếm kỳ vọng.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class MutableSequence<E> implements Iterable<E> {
    private final ArrayList<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<>() {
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
                return cursor < elements.size();
            }

            @Override
            public E next() {
                checkForComodification();
                if (cursor >= elements.size()) {
                    throw new NoSuchElementException();
                }
                lastReturned = cursor;
                return elements.get(cursor++);
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned < 0) {
                    throw new IllegalStateException();
                }

                elements.remove(lastReturned);
                if (lastReturned < cursor) {
                    cursor--;
                }
                lastReturned = -1;
                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

Trong ví dụ:

1. Khi iterator được tạo, `cursor` là `0`, `lastReturned` là `-1`, và `expectedModCount` nhận giá trị hiện tại của collection.
2. `next()` kiểm tra còn phần tử, ghi lại chỉ số đang đọc vào `lastReturned`, sau đó tăng cursor.
3. `remove()` chỉ chạy khi `lastReturned >= 0`; nếu không, nó ném `IllegalStateException`.
4. Sau khi xóa, cursor lùi lại một vị trí vì phần tử phía sau đã dịch trái.
5. `lastReturned` được đặt lại `-1`, nên không thể gọi `remove()` lần nữa cho cùng một lần `next()`.
6. Collection tăng `modCount`, còn iterator cập nhật `expectedModCount` để tiếp tục lượt duyệt hợp lệ.

Iterator này không hỗ trợ xóa bằng cách gọi trực tiếp `elements.remove(...)` từ client vì `elements` là trường private. Client chỉ có thể xóa phần tử vừa duyệt qua `Iterator.remove()`. Nếu client gọi `MutableSequence.add()` khi iterator đang hoạt động, bộ đếm thay đổi và iterator ném `ConcurrentModificationException` ở lần thao tác tiếp theo.

## Kiểm thử trạng thái remove() bằng JUnit 5

Kiểm thử cần tập trung vào quy tắc “một lần remove cho mỗi next” và việc cursor tiếp tục ở đúng phần tử sau khi xóa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class MutableSequenceTest {
    private MutableSequence<String> sequence(String... values) {
        MutableSequence<String> result = new MutableSequence<>();
        for (String value : values) {
            result.add(value);
        }
        return result;
    }

    private List<String> contents(MutableSequence<String> sequence) {
        List<String> result = new ArrayList<>();
        for (String value : sequence) {
            result.add(value);
        }
        return result;
    }

    @Test
    void removeBeforeNextIsIllegal() {
        Iterator<String> iterator = sequence("A").iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void removeCanBeCalledOnlyOnceAfterNext() {
        Iterator<String> iterator = sequence("A", "B").iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void removeDeletesLastReturnedElementAndContinuesAtNext() {
        MutableSequence<String> values = sequence("A", "B", "C");
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(List.of("A", "C"), contents(values));
    }

    @Test
    void adjacentMatchesCanBeRemovedWithoutSkipping() {
        MutableSequence<Integer> values = new MutableSequence<>();
        for (int value : List.of(2, 4, 5, 6, 7, 8)) {
            values.add(value);
        }

        Iterator<Integer> iterator = values.iterator();
        while (iterator.hasNext()) {
            if (iterator.next() % 2 == 0) {
                iterator.remove();
            }
        }

        List<Integer> remaining = new ArrayList<>();
        values.forEach(remaining::add);
        assertEquals(List.of(5, 7), remaining);
    }

    @Test
    void hasNextDoesNotInvalidateRemoveEligibility() {
        Iterator<String> iterator = sequence("A", "B").iterator();
        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        iterator.remove();

        assertEquals("B", iterator.next());
    }

    @Test
    void externalStructuralChangeTriggersFailFastCheck() {
        MutableSequence<String> values = sequence("A", "B");
        Iterator<String> iterator = values.iterator();
        values.add("C");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void exhaustedIteratorRejectsNext() {
        Iterator<String> iterator = sequence("A").iterator();
        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());

        assertThrows(java.util.NoSuchElementException.class, iterator::next);
    }
}
```

Các kiểm thử xác nhận rằng `remove()` không thể chạy trước `next()`, không thể xóa lặp lại cùng một phần tử, không bỏ qua phần tử sau khi xóa, và vẫn hợp lệ nếu client gọi `hasNext()` giữa `next()` và `remove()`. Kiểm thử thay đổi cấu trúc từ bên ngoài xác nhận chính sách fail-fast của custom collection.

## Các trường hợp cần lưu ý

- **Iterator không hỗ trợ xóa:** `remove()` ném `UnsupportedOperationException`. Đừng giả định mọi iterator đều có thể thay đổi collection.
- **Xóa sau `next()` cuối cùng:** vẫn hợp lệ nếu iterator hỗ trợ xóa; việc `hasNext()` trả `false` không tự hủy quyền xóa phần tử vừa trả về.
- **Giá trị trùng nhau:** `remove()` xóa phần tử ở vị trí vừa duyệt, không tìm phần tử bằng nhau đầu tiên trong collection.
- **Phần tử `null`:** iterator vẫn có thể xóa một nút hoặc vị trí chứa `null`; trạng thái hợp lệ được xác định bởi `lastReturned`, không phải giá trị phần tử.
- **Sửa collection từ bên ngoài:** có thể làm iterator fail-fast. Không được trộn thao tác xóa trực tiếp trên collection với iterator đang hoạt động.
- **Nhiều luồng:** fail-fast không phải cơ chế khóa. Đồng bộ hóa hoặc cấu trúc concurrent phải được thiết kế riêng.
- **Xóa nhiều phần tử liên tiếp:** sau mỗi lần `remove()`, cursor phải được điều chỉnh để phần tử bị dịch chuyển vào vị trí hiện tại vẫn được xét ở lần `next()` tiếp theo.

## Ghi nhớ

`Iterator.remove()` xóa phần tử mà lần `next()` gần nhất đã trả về và chỉ được gọi một lần cho mỗi lần `next()`. Iterator tùy chỉnh cần theo dõi phần tử vừa trả về, kiểm tra trạng thái trước khi xóa, điều chỉnh cursor sau khi collection co lại và cập nhật bộ đếm thay đổi của chính nó. Dùng `Iterator.remove()` trong vòng lặp `while` giúp xóa an toàn theo hợp đồng của iterator; xóa trực tiếp collection trong enhanced `for` có thể làm iterator ẩn bị fail-fast.
