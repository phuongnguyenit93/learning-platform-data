# ListIterator mở rộng Iterator dành cho danh sách

`Iterator<E>` cung cấp giao thức duyệt tuần tự một chiều: gọi `hasNext()` để kiểm tra còn phần tử, sau đó gọi `next()` để lấy phần tử kế tiếp. Với `List<E>`, Java cung cấp `ListIterator<E>` mở rộng giao thức này bằng khả năng duyệt lùi, truy vấn chỉ số ở hai phía vị trí duyệt và cập nhật danh sách ngay trong lúc duyệt.

`ListIterator` hữu ích khi thuật toán cần đi qua danh sách theo cả hai hướng, chèn phần tử tại vị trí hiện tại, thay thế phần tử vừa đọc hoặc xóa phần tử vừa trả về. Muốn sử dụng đúng, cần hiểu vị trí của iterator là một khoảng trống giữa hai phần tử và mỗi thao tác cập nhật có quy tắc trạng thái riêng.

Sau bài học này, bạn có thể:

- Giải thích quan hệ giữa `ListIterator<E>` và `Iterator<E>`.
- Duyệt tiến và lùi bằng `next()` và `previous()`.
- Diễn giải `nextIndex()` và `previousIndex()` theo vị trí con trỏ.
- Dùng `add()`, `set()` và `remove()` đúng hợp đồng.
- Chọn `Iterator` hoặc `ListIterator` phù hợp và kiểm thử các trường hợp biên.

## 1. Quan hệ giữa `Iterator` và `ListIterator`

`ListIterator<E>` là giao diện chuyên biệt cho danh sách và mở rộng `Iterator<E>`. Vì kế thừa `Iterator<E>`, nó có các thao tác duyệt tiến `hasNext()` và `next()`. Nó bổ sung các phương thức sau:

| Phương thức | Vai trò |
| --- | --- |
| `hasPrevious()` | Kiểm tra còn phần tử ở phía trước theo chiều lùi hay không |
| `previous()` | Trả về phần tử trước vị trí hiện tại và di chuyển con trỏ lùi một bước |
| `nextIndex()` | Trả về chỉ số mà lần gọi `next()` tiếp theo sẽ lấy |
| `previousIndex()` | Trả về chỉ số mà lần gọi `previous()` tiếp theo sẽ lấy |
| `add(E element)` | Chèn phần tử tại vị trí con trỏ |
| `set(E element)` | Thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()` |
| `remove()` | Xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()` |

Một `Iterator` thông thường phù hợp với vòng lặp một chiều trên nhiều kiểu collection, kể cả `Set` hoặc `Queue`. `ListIterator` chỉ có ý nghĩa với `List`, vì danh sách có thứ tự và vị trí theo chỉ số. Các lớp như `ArrayList` và `LinkedList` đều cung cấp `ListIterator`.

## 2. Vị trí iterator là khoảng trống giữa hai phần tử

Iterator không được hiểu là con trỏ trỏ trực tiếp vào phần tử cuối cùng đã đọc. Nó biểu diễn ranh giới giữa phần đã duyệt và phần chưa duyệt. Với danh sách `[A, B, C]`, có bốn vị trí con trỏ:

```text
Danh sách:       [ A ]   [ B ]   [ C ]
Vị trí con trỏ:    ^       ^       ^       ^
nextIndex():       0       1       2       3
previousIndex():  -1       0       1       2
```

Nếu con trỏ ở vị trí `k`:

- `next()` trả về phần tử có chỉ số `k`, rồi chuyển con trỏ sang `k + 1`.
- `previous()` chuyển con trỏ sang `k - 1`, rồi trả về phần tử tại chỉ số đó.
- `nextIndex()` trả về `k`.
- `previousIndex()` trả về `k - 1`.

Do đó, vị trí con trỏ hợp lệ nằm trong khoảng từ `0` đến `size()` tính cả hai đầu. `nextIndex()` có thể bằng `size()` khi con trỏ ở cuối danh sách; `previousIndex()` có thể bằng `-1` khi con trỏ ở đầu. Những giá trị này mô tả vị trí duyệt, không phải chỉ số phần tử hiện có.

`hasNext()` và `hasPrevious()` chỉ kiểm tra khả năng di chuyển. Chúng không làm con trỏ thay đổi. Gọi `next()` rồi `previous()` ngay sau đó sẽ trả về cùng một phần tử nếu danh sách không bị thay đổi xen giữa; hai thao tác đưa con trỏ đi rồi trở lại vị trí ban đầu.

## 3. Tạo iterator và duyệt theo hai chiều

`List` cung cấp hai cách tạo `ListIterator`:

```java
ListIterator<E> listIterator();
ListIterator<E> listIterator(int index);
```

Không truyền chỉ số thì con trỏ bắt đầu ở vị trí `0`, trước phần tử đầu tiên. Truyền `index` thì con trỏ bắt đầu ngay trước phần tử tại chỉ số đó. Chỉ số hợp lệ nằm trong `[0, size()]`; truyền giá trị âm hoặc lớn hơn `size()` sẽ gây `IndexOutOfBoundsException`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));

// Duyệt tiến từ đầu danh sách.
ListIterator<String> forward = names.listIterator();
while (forward.hasNext()) {
    System.out.println(forward.next());
}

// Con trỏ đang ở cuối sau vòng lặp trên; có thể dùng nó để duyệt lùi.
while (forward.hasPrevious()) {
    System.out.println(forward.previous());
}
```

Vòng lặp đầu in `An`, `Binh`, `Chi`; vòng lặp sau in `Chi`, `Binh`, `An`. Không cần tạo iterator mới để quay lại vì sau khi duyệt tiến hết danh sách, con trỏ đã ở cuối.

Muốn duyệt ngược ngay từ đầu, tạo iterator tại `names.size()`:

```java
ListIterator<String> reverse = names.listIterator(names.size());
while (reverse.hasPrevious()) {
    System.out.println(reverse.previous());
}
```

Muốn duyệt lùi từ một vị trí ở giữa, truyền vị trí con trỏ đó. Ví dụ `names.listIterator(2)` đặt con trỏ trước `Chi`; lần gọi `previous()` đầu tiên trả về `Binh`, phần tử ở chỉ số `1`.

## 4. Hiểu chính xác các chỉ số

`nextIndex()` và `previousIndex()` mô tả hai phần tử nằm hai phía con trỏ. Chúng không lưu chỉ số của phần tử vừa đọc.

| Vị trí con trỏ trong `[A, B, C]` | `nextIndex()` | `previousIndex()` | Hành động có thể thực hiện |
| --- | ---: | ---: | --- |
| Trước `A` | 0 | -1 | `next()` trả `A` |
| Giữa `A` và `B` | 1 | 0 | `next()` trả `B`, `previous()` trả `A` |
| Giữa `B` và `C` | 2 | 1 | `next()` trả `C`, `previous()` trả `B` |
| Sau `C` | 3 | 2 | `previous()` trả `C` |

Ví dụ:

```java
List<String> values = Arrays.asList("A", "B", "C");
ListIterator<String> iterator = values.listIterator(1);

System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
System.out.println(iterator.next());          // B
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previous());      // B
System.out.println(iterator.nextIndex());     // 1
```

`list.get(index)` truy cập một phần tử của danh sách nhưng không làm thay đổi con trỏ của iterator. Ngược lại, `next()` và `previous()` lấy phần tử theo vị trí con trỏ rồi dịch chuyển vị trí đó. Không dùng một biến chỉ số bên ngoài để giả định hoặc điều khiển trạng thái nội bộ của iterator.

## 5. Chèn phần tử bằng `add()`

`add(element)` chèn phần tử tại vị trí con trỏ. Phần tử mới nằm trước phần tử mà `next()` sẽ trả về và sau phần tử mà `previous()` sẽ trả về. Sau khi chèn, con trỏ nằm ngay sau phần tử mới; vì thế, lần `next()` tiếp theo trả về phần tử vốn nằm sau vị trí chèn.

```java
List<String> steps = new ArrayList<>(Arrays.asList("Draft", "Review", "Publish"));
ListIterator<String> iterator = steps.listIterator(1);

iterator.add("Peer review");

System.out.println(steps);            // [Draft, Peer review, Review, Publish]
System.out.println(iterator.next()); // Review
```

Con trỏ ban đầu nằm trước `Review`. Sau khi chèn `Peer review`, nó nằm giữa `Peer review` và `Review`. `add()` không trả về phần tử vừa chèn và làm mất trạng thái phần tử được trả về gần nhất. Vì vậy, không thể gọi `set()` hoặc `remove()` dựa trên phần tử trước lần `add()` đó; cần gọi `next()` hoặc `previous()` trước.

## 6. Thay thế phần tử bằng `set()`

`set(element)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Thao tác này không di chuyển con trỏ và không thay đổi số lượng phần tử.

```java
List<String> names = new ArrayList<>(Arrays.asList("an", "binh"));
ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String current = iterator.next();
    iterator.set(current.toUpperCase());
}

System.out.println(names); // [AN, BINH]
```

`set()` chỉ hợp lệ sau khi `next()` hoặc `previous()` đã trả về một phần tử và chưa có `add()` hoặc `remove()` làm mất trạng thái đó. Có thể gọi `set()` nhiều lần liên tiếp cho cùng phần tử nếu chưa có thao tác `add()` hoặc `remove()` xen giữa.

## 7. Xóa phần tử bằng `remove()`

`remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Nó chỉ được gọi một lần cho mỗi lần di chuyển trả về phần tử. Sau khi xóa, phải gọi `next()` hoặc `previous()` trước khi xóa tiếp.

```java
List<String> steps = new ArrayList<>(Arrays.asList(
    "Draft", "Temporary note", "Review", "Publish"
));
ListIterator<String> iterator = steps.listIterator();

while (iterator.hasNext()) {
    String step = iterator.next();
    if (step.startsWith("Temporary")) {
        iterator.remove();
    }
}

System.out.println(steps); // [Draft, Review, Publish]
```

Hướng di chuyển trước khi xóa quyết định cách chỉ số con trỏ thay đổi:

- Nếu phần tử được trả về bởi `next()`, nó nằm bên trái con trỏ. Xóa phần tử đó làm con trỏ lùi một vị trí số học.
- Nếu phần tử được trả về bởi `previous()`, nó nằm bên phải con trỏ. Xóa phần tử đó giữ nguyên vị trí số học của con trỏ; phần tử tiếp theo sẽ dịch vào vị trí vừa xóa.

Hai trường hợp đều giữ cho lượt duyệt tiếp tục đúng thứ tự và không bỏ qua phần tử chưa được trả về.

## 8. Hợp đồng trạng thái của `add()`, `set()` và `remove()`

Các thao tác chỉnh sửa không thể gọi tùy ý. `set()` và `remove()` cần một phần tử được trả về gần nhất; `add()` chèn tại con trỏ và xóa trạng thái phần tử vừa trả về.

| Trạng thái trước thao tác | `add()` | `set()` | `remove()` |
| --- | --- | --- | --- |
| Chưa gọi `next()` hoặc `previous()` | Hợp lệ | `IllegalStateException` | `IllegalStateException` |
| Vừa gọi `next()` hoặc `previous()` | Hợp lệ | Hợp lệ | Hợp lệ |
| Vừa gọi `set()` | Hợp lệ | Hợp lệ | Hợp lệ |
| Vừa gọi `add()` | Hợp lệ | `IllegalStateException` | `IllegalStateException` |
| Vừa gọi `remove()` | Hợp lệ | `IllegalStateException` | `IllegalStateException` |

Nếu danh sách không hỗ trợ cập nhật, thao tác tương ứng có thể ném `UnsupportedOperationException`. `List.of(...)` tạo danh sách không sửa đổi. `Arrays.asList(...)` cho phép thay thế phần tử bằng `set()` nhưng không cho thêm hoặc xóa. Nếu cần thay đổi kích thước, dùng một danh sách có thể sửa đổi như `ArrayList` hoặc `LinkedList`.

## 9. Chọn `Iterator` hay `ListIterator`

| Nhu cầu | Giao thức phù hợp | Lý do |
| --- | --- | --- |
| Chỉ duyệt một chiều trên `Collection` bất kỳ | `Iterator<E>` hoặc `for-each` | API đơn giản và dùng được cho nhiều kiểu collection |
| Xóa phần tử vừa đọc | `Iterator<E>` hoặc `ListIterator<E>` | Cả hai hỗ trợ `remove()` theo phần tử vừa trả về |
| Duyệt lùi | `ListIterator<E>` | Có `hasPrevious()` và `previous()` |
| Bắt đầu tại một vị trí trong danh sách | `ListIterator<E>` | Có `listIterator(index)` |
| Chèn tại vị trí đang duyệt | `ListIterator<E>` | Có `add(element)` và cập nhật con trỏ |
| Thay phần tử vừa đọc | `ListIterator<E>` | Có `set(element)` |
| Quan sát chỉ số ở hai phía con trỏ | `ListIterator<E>` | Có `nextIndex()` và `previousIndex()` |

`ArrayList` và `LinkedList` đều cung cấp `ListIterator`, nhưng cách lưu trữ làm cho chi phí thao tác khác nhau. Với `ArrayList`, di chuyển từng bước là O(1); chèn hoặc xóa ở giữa có thể phải dịch chuyển các phần tử. Với `LinkedList`, di chuyển từng bước theo liên kết là O(1), nhưng khởi tạo iterator tại một chỉ số bất kỳ cần tìm nút tương ứng. Duyệt tuần tự bằng iterator thường hiệu quả hơn gọi `get(i)` lặp lại trên `LinkedList`, vì cách sau có thể tạo tổng chi phí O(n²).

## 10. Thay đổi danh sách bên ngoài iterator và duyệt đồng thời

Với các implementation như `ArrayList` và `LinkedList`, thay đổi cấu trúc danh sách trực tiếp bên ngoài iterator khi lượt duyệt đang hoạt động có thể khiến iterator fail-fast và ném `ConcurrentModificationException` ở thao tác tiếp theo.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
names.add("Dung");                   // Thay đổi cấu trúc ngoài iterator

System.out.println(iterator.next()); // ArrayList có thể ném ConcurrentModificationException
```

Nếu cần chèn hoặc xóa trong lúc duyệt, dùng `ListIterator.add()` hoặc `ListIterator.remove()`. `set()` thay giá trị hiện tại mà không thay đổi kích thước danh sách. Fail-fast là cơ chế phát hiện lỗi best-effort, không phải khóa và không làm collection an toàn khi nhiều luồng cùng truy cập. Nếu có đọc và ghi đồng thời, cần đồng bộ hóa hoặc chọn cấu trúc dữ liệu có chính sách đồng thời phù hợp.

## 11. Kiểm thử hợp đồng `ListIterator`

Kiểm thử nên xác nhận phần tử được trả về, vị trí con trỏ và nội dung danh sách sau khi cập nhật. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.ConcurrentModificationException;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ListIteratorContractTest {
    @Test
    void movesForwardAndBackwardAcrossTheSameElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(1);

        assertEquals(1, iterator.nextIndex());
        assertEquals(0, iterator.previousIndex());
        assertEquals("B", iterator.next());
        assertEquals("B", iterator.previous());
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void startsAtEndAndTraversesInReverse() {
        List<String> values = Arrays.asList("A", "B", "C");
        ListIterator<String> iterator = values.listIterator(values.size());

        assertFalse(iterator.hasNext());
        assertEquals(3, iterator.nextIndex());
        assertEquals(2, iterator.previousIndex());
        assertEquals("C", iterator.previous());
        assertEquals("B", iterator.previous());
        assertEquals("A", iterator.previous());
        assertFalse(iterator.hasPrevious());
    }

    @Test
    void addInsertsAtCursorAndMovesCursorAfterNewElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "C"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("B");

        assertEquals(Arrays.asList("A", "B", "C"), values);
        assertEquals(2, iterator.nextIndex());
        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("X"));
        assertEquals("C", iterator.next());
    }

    @Test
    void setReplacesLastReturnedElementWithoutMovingCursor() {
        List<String> values = new ArrayList<>(Arrays.asList("a", "b"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("a", iterator.next());
        int cursorBeforeSet = iterator.nextIndex();
        iterator.set("A");

        assertEquals(Arrays.asList("A", "b"), values);
        assertEquals(cursorBeforeSet, iterator.nextIndex());
    }

    @Test
    void removeAfterNextKeepsTheNextUnvisitedElementAvailable() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterPreviousKeepsCursorAtTheRemovedPosition() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals("B", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "C"), values);
        assertEquals(1, iterator.nextIndex());
        assertEquals("C", iterator.next());
    }

    @Test
    void rejectsUpdateBeforeAnyElementWasReturned() {
        List<String> values = new ArrayList<>(Arrays.asList("A"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("X"));
    }

    @Test
    void emptyListHasNoPreviousOrNextElement() {
        List<String> values = new ArrayList<>();
        ListIterator<String> iterator = values.listIterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertEquals(0, iterator.nextIndex());
        assertEquals(-1, iterator.previousIndex());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void externalStructuralChangeCanTriggerFailFast() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();
        values.add("C");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void unmodifiableListRejectsIteratorMutation() {
        List<String> values = Collections.unmodifiableList(
            new ArrayList<>(Arrays.asList("A", "B"))
        );
        ListIterator<String> iterator = values.listIterator();

        assertThrows(UnsupportedOperationException.class, () -> iterator.add("C"));
    }
}
```

Ngoài các kiểm thử trên, hãy kiểm tra `listIterator(-1)` và `listIterator(size() + 1)` ném `IndexOutOfBoundsException`, danh sách chỉ có một phần tử, gọi `set()` nhiều lần sau cùng một lần di chuyển, và gọi `add()` rồi thử `set()` hoặc `remove()` ngay sau đó. Khi kiểm thử fail-fast, chỉ xác nhận hành vi của implementation cụ thể; không dựa vào ngoại lệ này để đồng bộ nhiều luồng.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi `nextIndex()` là chỉ số phần tử vừa đọc | Chọn sai phần tử để xử lý | Đây là chỉ số mà lần `next()` tiếp theo sẽ trả về |
| Bắt đầu tại `size() - 1` khi muốn duyệt ngược toàn danh sách | Bỏ qua phần tử cuối | Tạo iterator tại `list.size()` rồi gọi `previous()` |
| Nghĩ cursor trỏ vào phần tử hiện tại | Nhầm vị trí trước và sau thao tác | Mô hình hóa cursor là khoảng trống giữa hai phần tử |
| Gọi `remove()` hoặc `set()` trước `next()`/`previous()` | Nhận `IllegalStateException` | Chỉ cập nhật phần tử đã được iterator trả về |
| Gọi `set()` hoặc `remove()` ngay sau `add()` | Nhận `IllegalStateException` | Di chuyển iterator để nhận một phần tử mới trước |
| Sửa trực tiếp danh sách trong khi iterator hoạt động | Có thể nhận `ConcurrentModificationException` | Dùng thao tác cập nhật của iterator |
| Giả định mọi `List` đều cho phép thêm và xóa | Có thể nhận `UnsupportedOperationException` | Chọn implementation có thể sửa đổi nếu cần cập nhật |

`ListIterator<E>` mở rộng `Iterator<E>` cho danh sách bằng cách thêm duyệt hai chiều, chỉ số ở hai phía con trỏ và các thao tác chỉnh sửa tại vị trí duyệt. Hãy hình dung con trỏ là khoảng trống giữa hai phần tử: `next()` lấy phần tử phía sau khoảng trống, `previous()` lấy phần tử phía trước. Khi nắm rõ hợp đồng của `add()`, `set()` và `remove()`, bạn có thể duyệt và cập nhật danh sách theo cả hai hướng mà không phải tự quản lý chỉ số hoặc tự điều chỉnh con trỏ.
