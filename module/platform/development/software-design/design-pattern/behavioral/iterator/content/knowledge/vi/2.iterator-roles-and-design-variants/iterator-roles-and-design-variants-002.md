# ConcreteIterator: lưu trạng thái và hiện thực chiến lược duyệt

Trong mẫu thiết kế Iterator, client duyệt một tập hợp thông qua các thao tác như `hasNext()` và `next()`. Client không cần biết phần tử được lưu trong mảng, danh sách liên kết hay cấu trúc cây. **ConcreteIterator** hiện thực giao thức duyệt đó: nó giữ trạng thái của một lượt duyệt và quyết định cách tìm phần tử tiếp theo.

Bài học này tập trung vào cách thiết kế trạng thái và thuật toán bên trong ConcreteIterator, cách nó phối hợp với `Iterable`/`Iterator` trong Java, và cách xử lý thay đổi collection cùng các trường hợp biên.

## 1. ConcreteIterator nằm ở đâu trong mẫu Iterator?

Một triển khai điển hình có bốn vai trò:

| Vai trò | Trách nhiệm |
|---|---|
| `Iterator` | Khai báo giao thức duyệt, chẳng hạn `hasNext()`, `next()` và có thể có `remove()`. |
| `ConcreteIterator` | Giữ trạng thái của một lượt duyệt và hiện thực thuật toán lấy phần tử kế tiếp. |
| `Aggregate` | Cung cấp điểm tạo iterator cho client. |
| `ConcreteAggregate` | Quản lý dữ liệu thực tế và tạo iterator phù hợp với cách lưu trữ của nó. |

Luồng cộng tác thường diễn ra như sau:

1. Client gọi `iterator()` trên aggregate.
2. ConcreteAggregate tạo một ConcreteIterator mới và trả về qua kiểu giao diện Iterator.
3. Client gọi `hasNext()` để hỏi còn phần tử hay không.
4. Client gọi `next()` để nhận phần tử kế tiếp.
5. ConcreteIterator tự cập nhật trạng thái sau mỗi bước.

Aggregate có thể lưu dữ liệu trong mảng, nhưng client chỉ nhìn thấy `Iterable` hoặc `Iterator`. Chi tiết lưu trữ được giữ bên trong aggregate và iterator. Đây là điểm giúp thay đổi cấu trúc dữ liệu mà ít ảnh hưởng đến mã client.

Trong Java, `Iterable<E>` có phương thức `iterator()`; `Iterator<E>` định nghĩa giao thức duyệt. Vòng lặp for-each hoạt động với đối tượng `Iterable` bằng cách lấy iterator và gọi các thao tác duyệt tương ứng.

## 2. Chọn trạng thái cho ConcreteIterator

Trạng thái cần lưu phụ thuộc vào chiến lược duyệt. Với một collection tuyến tính duyệt từ đầu đến cuối, thường cần:

- **cursor**: vị trí của phần tử sẽ được trả về ở lần gọi `next()` tiếp theo. Sau khi trả về một phần tử, cursor tiến lên một vị trí.
- **lastReturned**: vị trí của phần tử được trả về gần nhất. Trạng thái này cần thiết nếu iterator hỗ trợ `remove()`, vì chỉ phần tử vừa được duyệt mới có thể bị xóa qua iterator.
- **expectedModCount**: phiên bản cấu trúc collection tại thời điểm tạo iterator. Iterator so sánh giá trị này với phiên bản hiện tại để phát hiện thay đổi cấu trúc từ bên ngoài.

Iterator cũng cần biết giới hạn duyệt. Ví dụ dưới đây đọc trực tiếp kích thước hiện tại của collection thông qua lớp bên ngoài; kiểm tra phiên bản trước mỗi thao tác bảo vệ lượt duyệt khỏi việc dùng một giới hạn đã lỗi thời.

Cursor nên có một ý nghĩa nhất quán. Trong ví dụ, cursor luôn trỏ đến phần tử tiếp theo sẽ được đọc, chứ không trỏ đến phần tử vừa đọc. Nhờ vậy, `hasNext()` chỉ cần kiểm tra `cursor < size`, còn `next()` đọc tại cursor rồi tăng cursor.

Với cấu trúc khác, trạng thái có thể khác hẳn: iterator duyệt cây có thể giữ một stack các nút chờ xử lý; iterator duyệt theo chiều rộng có thể giữ một queue; iterator lọc có thể giữ một phần tử đã tìm thấy nhưng chưa trả về.

## 3. Hiện thực một iterator cho collection tuyến tính

Ví dụ sau tạo một collection số nguyên nhỏ dùng mảng làm nơi lưu trữ. `IntSequence` hiện thực `Iterable<Integer>`; lớp iterator bên trong là ConcreteIterator. Để làm rõ chính sách thay đổi dữ liệu, ví dụ hỗ trợ thêm phần tử và cho phép xóa phần tử vừa trả về thông qua `Iterator.remove()`.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntSequence implements Iterable<Integer> {
    private int[] elements = new int[4];
    private int size;
    private int modCount;

    public void add(int value) {
        if (size == elements.length) {
            int[] expanded = new int[elements.length * 2];
            System.arraycopy(elements, 0, expanded, 0, size);
            elements = expanded;
        }

        elements[size++] = value;
        modCount++;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new SequenceIterator();
    }

    private void removeAt(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }

        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }

        elements[--size] = 0;
        modCount++;
    }

    private final class SequenceIterator implements Iterator<Integer> {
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
        public Integer next() {
            checkForComodification();

            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            lastReturned = cursor;
            return elements[cursor++];
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Phải gọi next() trước khi remove(), và mỗi next() chỉ cho phép remove() một lần."
                );
            }

            IntSequence.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;
            expectedModCount = modCount;
        }
    }
}
```

Một số chi tiết trong hiện thực đáng chú ý:

- `iterator()` tạo một đối tượng iterator mới. Mỗi iterator có cursor và `lastReturned` riêng, dù tất cả cùng đọc một collection.
- `hasNext()` chỉ kiểm tra còn phần tử; nó không di chuyển cursor. Gọi `hasNext()` nhiều lần liên tiếp không làm mất phần tử.
- `next()` phải ném `NoSuchElementException` khi đã hết phần tử. Không nên trả về một giá trị đặc biệt như `null` để báo hết, vì giá trị đó có thể là dữ liệu hợp lệ của collection khác.
- `remove()` chỉ xóa phần tử được trả về gần nhất. Sau khi xóa, cursor lùi về vị trí vừa xóa vì các phần tử phía sau đã dịch trái. Iterator cập nhật `expectedModCount` để tiếp tục hợp lệ sau thay đổi do chính nó thực hiện.
- Thao tác `add()` làm tăng `modCount`. Nếu collection bị thay đổi cấu trúc từ bên ngoài trong lúc duyệt, iterator phát hiện phiên bản không khớp và ném `ConcurrentModificationException`.

Có thể sử dụng collection qua for-each:

```java
IntSequence numbers = new IntSequence();
numbers.add(10);
numbers.add(20);
numbers.add(30);

for (int number : numbers) {
    System.out.println(number);
}
```

Nếu cần xóa phần tử trong lúc duyệt, hãy giữ iterator để gọi `remove()`:

```java
Iterator<Integer> iterator = numbers.iterator();

while (iterator.hasNext()) {
    int number = iterator.next();
    if (number == 20) {
        iterator.remove();
    }
}
```

Mỗi lượt gọi `numbers.iterator()` tạo trạng thái duyệt mới. Vì vậy hai iterator có thể bắt đầu độc lập:

```java
Iterator<Integer> first = numbers.iterator();
Iterator<Integer> second = numbers.iterator();

System.out.println(first.next());  // 10
System.out.println(second.next()); // 10
System.out.println(first.next());  // 20
```

Hai iterator có cursor riêng nhưng vẫn dùng chung dữ liệu. Nếu một iterator xóa phần tử bằng `remove()`, iterator còn lại sẽ phát hiện thay đổi cấu trúc ở lần thao tác tiếp theo.

## 4. Theo dõi cursor qua một lượt duyệt

Giả sử collection chứa `[10, 20, 30]` và cursor ban đầu bằng 0:

| Thao tác | Cursor trước | Kết quả | Cursor sau |
|---|---:|---|---:|
| `hasNext()` | 0 | `true` | 0 |
| `next()` | 0 | 10 | 1 |
| `hasNext()` | 1 | `true` | 1 |
| `next()` | 1 | 20 | 2 |
| `next()` | 2 | 30 | 3 |
| `hasNext()` | 3 | `false` | 3 |

Bảng này cho thấy `hasNext()` không tiêu thụ phần tử. Chỉ `next()` mới di chuyển cursor. Khi cursor đã bằng kích thước collection, `hasNext()` trả về `false`; một lần gọi `next()` tiếp theo phải ném `NoSuchElementException`.

Khi thiết kế iterator, hãy viết rõ ý nghĩa của cursor và cập nhật nó tại đúng một nơi. Nếu vừa tăng cursor trong `hasNext()` vừa tăng trong `next()`, một số phần tử sẽ bị bỏ qua.

## 5. Các chiến lược duyệt khác nhau

ConcreteIterator không bắt buộc phải dùng một biến chỉ số. Nó chọn trạng thái và cấu trúc phụ trợ phù hợp với thứ tự duyệt cần cung cấp.

| Chiến lược | Trạng thái thường dùng | Cách hoạt động |
|---|---|---|
| Duyệt xuôi | Cursor tăng dần | Đọc phần tử từ đầu đến cuối; phù hợp với ví dụ mảng ở trên. |
| Duyệt ngược | Cursor giảm dần | Bắt đầu ở phần tử cuối và lùi về đầu. |
| Duyệt hai chiều | Cursor và phần tử vừa trả về | Hỗ trợ cả `next()` và `previous()`, tương tự `ListIterator<E>`. |
| Duyệt có lọc | Cursor cùng bộ đệm/look-ahead | Bỏ qua phần tử không thỏa điều kiện và chỉ trả về phần tử phù hợp. |
| Duyệt cây theo chiều sâu | Stack các nút hoặc iterator con | Lưu đường đi và các nhánh còn chờ xử lý. |
| Duyệt cây theo chiều rộng | Queue các nút | Xử lý các nút theo từng lớp. |
| Duyệt snapshot | Bản sao dữ liệu hoặc tham chiếu | Duyệt trên trạng thái được chụp tại thời điểm tạo iterator. |

Với iterator lọc, `hasNext()` thường cần tìm trước phần tử phù hợp tiếp theo. Iterator nên lưu phần tử tìm được trong một bộ đệm và một cờ cho biết bộ đệm đã có dữ liệu. Khi đó, gọi `hasNext()` lặp lại vẫn trả cùng kết quả; chỉ `next()` mới tiêu thụ phần tử trong bộ đệm.

Với `ListIterator<E>`, cursor biểu diễn ranh giới giữa phần tử trước và phần tử sau. `next()` đọc phần tử ở phía sau cursor rồi tiến lên; `previous()` lùi cursor trước rồi đọc phần tử ở phía trước. Ngoài duyệt hai chiều, `ListIterator` còn cung cấp `nextIndex()`, `previousIndex()`, `set()` và `add()`. Vì các thao tác sửa dữ liệu làm trạng thái phức tạp hơn, cần quy định rõ phần tử nào có thể được sửa hoặc xóa sau mỗi lần duyệt.

Khi chọn chiến lược, hãy cân nhắc thứ tự duyệt có ổn định không, có cần quay lui không, có cần lọc/làm phẳng dữ liệu không, và chi phí bộ nhớ cho trạng thái phụ là bao nhiêu. Một iterator tốt chỉ giữ lượng trạng thái cần thiết để thực hiện đúng giao thức.

## 6. Thay đổi collection và duyệt đồng thời

Iterator cần có chính sách rõ ràng khi dữ liệu thay đổi trong lúc duyệt. Một số chính sách thường gặp:

- **Fail-fast**: iterator ghi nhận phiên bản cấu trúc khi được tạo. Nếu collection bị thêm hoặc xóa phần tử từ bên ngoài, iterator phát hiện phiên bản khác và ném `ConcurrentModificationException`. Ví dụ `IntSequence` ở trên sử dụng cách này.
- **Snapshot**: iterator duyệt bản sao được tạo tại thời điểm bắt đầu. Thay đổi sau đó trên collection gốc không làm thay đổi lượt duyệt hiện tại, nhưng việc tạo bản sao tốn thêm bộ nhớ và thời gian.
- **Weakly consistent**: một số collection đồng thời cho phép duyệt trong lúc có cập nhật. Iterator có thể phản ánh một phần thay đổi theo hợp đồng của collection, nhưng không nhất thiết đại diện cho một ảnh chụp nhất quán tại một thời điểm.

Fail-fast giúp phát hiện lỗi sử dụng phổ biến, nhưng không biến collection thành cấu trúc an toàn cho nhiều luồng. Việc kiểm tra `modCount` không thay thế khóa, đồng bộ hóa hay cơ chế bảo đảm khả năng hiển thị dữ liệu. Trong Java, hành vi fail-fast được xem là cơ chế phát hiện lỗi ở mức best-effort; không nên dựa vào `ConcurrentModificationException` để điều phối luồng hoặc bảo đảm tính đúng đắn khi nhiều thread cùng sửa dữ liệu.

Tên `ConcurrentModificationException` cũng dễ gây hiểu nhầm: lỗi có thể xảy ra khi một luồng duyệt rồi chính luồng đó sửa collection trực tiếp, không cần có nhiều thread. Chẳng hạn, thêm phần tử vào collection bên trong vòng for-each có thể làm iterator fail-fast ở lần thao tác tiếp theo. Nếu muốn xóa phần tử trong lượt duyệt, dùng `Iterator.remove()` khi iterator hỗ trợ. Nếu nhiều thread cần truy cập, hãy chọn collection đồng thời có hợp đồng iterator phù hợp, dùng snapshot, hoặc bảo vệ cả thao tác duyệt và cập nhật bằng cùng một cơ chế đồng bộ.

## 7. Kiểm thử trạng thái và các trường hợp biên

Không chỉ kiểm tra thứ tự phần tử trong trường hợp bình thường. Hãy kiểm tra cả hợp đồng của từng thao tác và những chuyển trạng thái ít gặp.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Collection rỗng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException`. |
| Collection có một phần tử | Trả đúng một phần tử, sau đó `hasNext()` trả `false`. |
| Duyệt collection có nhiều phần tử | Trả đủ phần tử, đúng thứ tự, không lặp hoặc bỏ sót. |
| Gọi `hasNext()` nhiều lần | Kết quả không đổi và cursor không tiến lên. |
| Gọi `next()` sau khi hết phần tử | Ném `NoSuchElementException`. |
| Gọi `remove()` trước `next()` | Ném `IllegalStateException`. |
| Gọi `remove()` hai lần sau một `next()` | Lần thứ hai ném `IllegalStateException`. |
| Xóa bằng iterator rồi tiếp tục duyệt | Phần tử kế tiếp không bị bỏ qua. |
| Collection bị sửa cấu trúc từ bên ngoài | Iterator fail-fast phát hiện phiên bản không khớp. |
| Tạo hai iterator | Mỗi iterator có cursor độc lập. |

Ví dụ kiểm thử với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class IntSequenceTest {
    @Test
    void emptySequenceHasNoNextElement() {
        IntSequence sequence = new IntSequence();
        Iterator<Integer> iterator = sequence.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotAdvanceCursor() {
        IntSequence sequence = new IntSequence();
        sequence.add(10);
        sequence.add(20);
        Iterator<Integer> iterator = sequence.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(10, iterator.next());
        assertEquals(20, iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void eachIteratorHasItsOwnCursor() {
        IntSequence sequence = new IntSequence();
        sequence.add(10);
        sequence.add(20);

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertEquals(10, first.next());
        assertEquals(10, second.next());
        assertEquals(20, first.next());
    }

    @Test
    void removeUpdatesCursorAndCanOnlyFollowNextOnce() {
        IntSequence sequence = new IntSequence();
        sequence.add(1);
        sequence.add(2);
        sequence.add(3);
        Iterator<Integer> iterator = sequence.iterator();

        assertEquals(1, iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(2, iterator.next());
        assertEquals(3, iterator.next());
    }

    @Test
    void externalStructuralChangeIsDetected() {
        IntSequence sequence = new IntSequence();
        sequence.add(1);
        sequence.add(2);
        Iterator<Integer> iterator = sequence.iterator();

        assertEquals(1, iterator.next());
        sequence.add(3);

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }
}
```

Các kiểm thử này xác nhận cursor không dịch chuyển ngoài ý muốn, trạng thái của các iterator độc lập, thao tác xóa cập nhật đúng vị trí, và thay đổi cấu trúc từ bên ngoài được phát hiện. Khi triển khai chiến lược khác như duyệt ngược, lọc hoặc duyệt cây, hãy bổ sung ca kiểm thử cho ranh giới và trạng thái phụ riêng của chiến lược đó.

## 8. Checklist khi thiết kế ConcreteIterator

Trước khi hoàn tất một ConcreteIterator, hãy tự kiểm tra:

1. Cursor đang biểu diễn phần tử kế tiếp hay phần tử vừa trả về? Ý nghĩa đó có nhất quán trong mọi phương thức không?
2. `hasNext()` có chỉ kiểm tra khả năng duyệt mà không tiêu thụ dữ liệu không?
3. `next()` xử lý đúng trường hợp hết phần tử và cập nhật trạng thái sau khi trả về không?
4. Nếu hỗ trợ `remove()`, iterator có ngăn xóa sai thời điểm và cập nhật cursor sau khi collection dịch chuyển không?
5. Chính sách thay đổi collection là fail-fast, snapshot hay weakly consistent? Hợp đồng này đã được thể hiện rõ chưa?
6. Mỗi iterator mới có trạng thái riêng và có hoạt động đúng khi nhiều iterator cùng tồn tại không?
7. Các trường hợp collection rỗng, một phần tử, hết phần tử, sửa dữ liệu và duyệt đồng thời đã được kiểm thử chưa?

ConcreteIterator là nơi biến một chiến lược duyệt thành giao thức ổn định mà client có thể sử dụng. Khi trạng thái được tối giản, ý nghĩa của cursor rõ ràng và chính sách thay đổi collection được xác định trước, iterator sẽ dễ kiểm thử, dễ mở rộng sang thứ tự duyệt khác và giữ được tính đóng gói của mẫu Iterator.

