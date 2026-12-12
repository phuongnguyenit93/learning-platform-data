# So sánh cùng giao thức Iterator trên mảng và danh sách liên kết

Mảng và danh sách liên kết có cách lưu trữ rất khác nhau, nhưng client vẫn có thể duyệt cả hai qua cùng một giao thức `Iterator<E>`. Client gọi `hasNext()` để kiểm tra còn phần tử và `next()` để nhận phần tử kế tiếp; nếu iterator hỗ trợ xóa, client có thể gọi thêm `remove()` để xóa phần tử vừa nhận.

Sự khác biệt nằm bên trong ConcreteIterator. Iterator của mảng thường giữ một chỉ số; iterator của danh sách liên kết giữ tham chiếu đến các nút và có thể cần thêm tham chiếu đến nút đứng trước. Cách chọn trạng thái ảnh hưởng trực tiếp đến chi phí duyệt, xóa và khả năng tiếp tục đúng vị trí sau khi collection thay đổi.

## 1. Cùng giao thức, khác cấu trúc lưu trữ

Một mảng lưu các phần tử trong những ô liên tiếp. Vị trí phần tử được xác định bằng chỉ số. Danh sách liên kết lưu từng phần tử trong một nút; mỗi nút chứa dữ liệu và liên kết đến nút tiếp theo. Với danh sách liên kết đôi, mỗi nút còn có liên kết ngược về nút trước.

~~~text
Mảng:
index       0       1       2       3
         +-------+-------+-------+-------+
         |   A   |   B   |   C   |   D   |
         +-------+-------+-------+-------+

Danh sách liên kết đơn:
head
  |
  v
+---+---+    +---+---+    +---+---+    +---+------+
| A | o----->| B | o----->| C | o----->| D | null |
+---+---+    +---+---+    +---+---+    +---+------+
~~~

Hai cấu trúc có thể cung cấp cùng kiểu giao diện:

~~~java
Iterable<String> arrayValues = ...;
Iterable<String> linkedValues = ...;

for (String value : arrayValues) {
    System.out.println(value);
}

for (String value : linkedValues) {
    System.out.println(value);
}
~~~

Vòng lặp for-each làm việc với `Iterable`, lấy iterator rồi duyệt theo giao thức. Nó không cần biết dữ liệu được lưu trong mảng hay các nút liên kết.

Mẫu Iterator tách hai trách nhiệm:

- Aggregate quản lý cấu trúc dữ liệu và tạo iterator.
- ConcreteIterator biết cách di chuyển qua cấu trúc đó và lưu trạng thái của lượt duyệt.

Do vậy, khi thay đổi cách lưu trữ bên trong, client vẫn có thể giữ nguyên mã nếu hợp đồng duyệt không đổi.

## 2. Trạng thái của iterator trên mảng

Với mảng, iterator có thể dùng chỉ số để xác định phần tử kế tiếp. Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa |
|---|---|
| `cursor` | Chỉ số của phần tử sẽ được trả về ở lần `next()` tiếp theo. |
| `lastReturned` | Chỉ số được trả về gần nhất, dùng khi hỗ trợ `remove()`. |
| `expectedModCount` | Phiên bản cấu trúc được ghi nhận để phát hiện thay đổi từ bên ngoài. |

Một iterator đơn giản có thể được hiện thực như sau:

~~~java
private final class ArrayIterator implements Iterator<E> {
    private int cursor;
    private int lastReturned = -1;
    private int expectedModCount = modCount;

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
        return elementAt(cursor++);
    }

    @Override
    public void remove() {
        checkForComodification();

        if (lastReturned < 0) {
            throw new IllegalStateException();
        }

        removeAt(lastReturned);
        cursor = lastReturned;
        lastReturned = -1;
        expectedModCount = modCount;
    }
}
~~~

Trong đó, `removeAt(index)` dịch các phần tử phía sau sang trái, giảm kích thước mảng, xóa tham chiếu ở ô cuối và tăng `modCount`. Vì các phần tử đã dịch chuyển, iterator đặt `cursor` về vị trí vừa xóa. Phần tử tiếp theo đã dịch vào vị trí đó sẽ được trả về trong lần `next()` kế tiếp.

## 3. Trạng thái của iterator trên danh sách liên kết

Danh sách liên kết không có chỉ số vật lý để truy cập trực tiếp đến phần tử kế tiếp. Iterator cần giữ tham chiếu đến nút kế tiếp:

- `nextNode`: nút sẽ được trả về trong lần gọi `next()` tiếp theo.
- `lastReturned`: nút được trả về gần nhất.
- `lastReturnedPrev`: nút đứng trước `lastReturned`, cần thiết để tháo nút khỏi danh sách liên kết đơn.
- `nextNodePrev`: nút đứng trước `nextNode`, giúp cập nhật trạng thái sau khi xóa.
- `expectedModCount`: phiên bản cấu trúc được iterator ghi nhận.

Với danh sách liên kết đơn, để xóa một nút, cần cập nhật liên kết của nút đứng trước nó. Nếu nút bị xóa là đầu danh sách, cập nhật `head`; nếu là cuối danh sách, cập nhật `tail`.

~~~text
Trước khi xóa B:

head
  |
  v
+---+---+    +---+---+    +---+---+
| A | o----->| B | o----->| C | null
+---+---+    +---+---+    +---+---+
  ^            ^
  |            |
lastReturnedPrev = A
lastReturned = B

Sau khi tháo B:

head
  |
  v
+---+---+                 +---+---+
| A | o------------------>| C | null
+---+---+                 +---+---+
~~~

Trong danh sách liên kết đôi, mỗi nút có cả `prev` và `next`; iterator có thể tháo nút đã nhận bằng cách nối hai nút lân cận lại với nhau. Danh sách liên kết đơn không có liên kết ngược nên iterator phải giữ hoặc tìm nút đứng trước.

## 4. Hiện thực danh sách liên kết đơn và iterator có remove()

Ví dụ sau xây dựng `LinkedSequence<E>` với các thao tác thêm cuối danh sách và duyệt. Iterator lưu nút kế tiếp cùng nút đứng trước để có thể xóa phần tử vừa trả về trong thời gian hằng số, không cần tìm lại nút từ đầu.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class LinkedSequence<E> implements Iterable<E> {
    private static final class Node<E> {
        private final E item;
        private Node<E> next;

        private Node(E item) {
            this.item = item;
        }
    }

    private Node<E> head;
    private Node<E> tail;
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public void add(E item) {
        Node<E> node = new Node<>(item);

        if (tail == null) {
            head = node;
        } else {
            tail.next = node;
        }

        tail = node;
        size++;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new LinkedIterator();
    }

    private final class LinkedIterator implements Iterator<E> {
        private Node<E> nextNode = head;
        private Node<E> nextNodePrev;
        private Node<E> lastReturned;
        private Node<E> lastReturnedPrev;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return nextNode != null;
        }

        @Override
        public E next() {
            checkForComodification();

            if (nextNode == null) {
                throw new NoSuchElementException();
            }

            lastReturnedPrev = nextNodePrev;
            lastReturned = nextNode;

            nextNode = nextNode.next;
            nextNodePrev = lastReturned;

            return lastReturned.item;
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned == null) {
                throw new IllegalStateException(
                    "Cần gọi next() thành công trước khi remove()."
                );
            }

            if (lastReturnedPrev == null) {
                head = lastReturned.next;
            } else {
                lastReturnedPrev.next = lastReturned.next;
            }

            if (tail == lastReturned) {
                tail = lastReturnedPrev;
            }

            size--;
            modCount++;

            // nextNode vẫn là phần tử kế tiếp; cập nhật predecessor của nó.
            nextNodePrev = lastReturnedPrev;

            lastReturned = null;
            lastReturnedPrev = null;
            expectedModCount = modCount;
        }
    }
}
~~~

Cách cập nhật trạng thái trong `remove()` cần được hiểu rõ:

1. Kiểm tra iterator chưa bị thay đổi từ bên ngoài.
2. Xác nhận đã có nút được trả về bởi `next()`.
3. Nếu nút cần xóa đứng đầu, chuyển `head` sang nút kế tiếp. Nếu không, nối nút đứng trước với nút đứng sau.
4. Nếu nút bị xóa là `tail`, cập nhật `tail` thành nút đứng trước.
5. Giảm `size`, tăng `modCount`.
6. Đặt `nextNodePrev` về nút đứng trước vừa dùng. `nextNode` đã trỏ sẵn đến phần tử kế tiếp nên không cần di chuyển.
7. Xóa trạng thái `lastReturned` để không cho phép xóa hai lần.

Trường hợp xóa đầu danh sách có `lastReturnedPrev == null`. Trường hợp xóa nút giữa, liên kết của nút trước được nối qua nút vừa xóa. Trường hợp xóa cuối, `tail` phải lùi về nút đứng trước. Nếu danh sách chỉ có một nút, cả `head` và `tail` đều trở thành `null`.

Ví dụ sử dụng:

~~~java
LinkedSequence<String> names = new LinkedSequence<>();
names.add("An");
names.add("Bình");
names.add("Chi");
names.add("Dũng");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.startsWith("B") || name.startsWith("D")) {
        iterator.remove();
    }
}

System.out.println(names.size()); // 2
~~~

## 5. Cùng hợp đồng nhưng chi phí khác nhau

Giao thức Iterator giống nhau, nhưng thao tác bên trong có chi phí phụ thuộc cấu trúc dữ liệu.

| Thao tác | Mảng động | Danh sách liên kết đơn | Danh sách liên kết đôi |
|---|---|---|---|
| Lấy phần tử kế tiếp khi đã có iterator | O(1) | O(1) | O(1) |
| Duyệt toàn bộ n phần tử | O(n) | O(n) | O(n) |
| Truy cập theo chỉ số | O(1) | O(n) | O(n) |
| Xóa phần tử vừa duyệt | O(n) do dịch mảng | O(1) nếu iterator giữ predecessor; nếu phải tìm predecessor thì O(n) | O(1) khi iterator giữ nút cần xóa |
| Bộ nhớ phụ cho mỗi phần tử | Không cần liên kết node | Một tham chiếu next | Hai tham chiếu prev/next |

Các độ phức tạp trên mô tả cấu trúc điển hình. Thời gian xóa của danh sách liên kết đơn là O(1) trong ví dụ vì iterator đã giữ `lastReturnedPrev`. Nếu iterator chỉ giữ nút cần xóa mà không biết nút đứng trước, nó phải tìm từ đầu danh sách để tháo nút đó, dẫn đến O(n).

Với mảng, truy cập theo chỉ số nhanh và dữ liệu được lưu liên tục. Nhưng xóa ở đầu hoặc giữa phải dịch các phần tử phía sau. Với danh sách liên kết, việc di chuyển giữa các nút cần theo con trỏ; không thể nhảy trực tiếp đến phần tử thứ i trong thời gian hằng số. Đổi lại, khi đã có tham chiếu đến nút và các liên kết cần thiết, việc tháo nút không phải dịch toàn bộ dữ liệu.

## 6. Dùng cùng một client cho hai cấu trúc

Client có thể viết một hàm nhận `Iterable<E>` và duyệt mà không cần biết cấu trúc cụ thể:

~~~java
static <E> void printAll(Iterable<E> values) {
    for (E value : values) {
        System.out.println(value);
    }
}
~~~

Có thể truyền một collection dùng mảng hoặc danh sách liên kết vào hàm này. Nếu client cần xóa phần tử trong khi duyệt, hàm có thể nhận `Iterable<E>`, lấy `Iterator<E>` và gọi `remove()` khi hợp đồng của iterator cho phép.

~~~java
static <E> void removeMatching(
        Iterable<E> values,
        java.util.function.Predicate<E> condition) {

    Iterator<E> iterator = values.iterator();

    while (iterator.hasNext()) {
        E value = iterator.next();

        if (condition.test(value)) {
            iterator.remove();
        }
    }
}
~~~

Hàm này chỉ hoạt động với iterator hỗ trợ xóa. Nếu truyền vào iterator chỉ đọc, lời gọi `remove()` sẽ ném `UnsupportedOperationException`. Vì vậy, API dùng hàm này cần nêu rõ yêu cầu collection có iterator cho phép xóa, hoặc xử lý khả năng không hỗ trợ theo hợp đồng ứng dụng.

Một cách khác là thiết kế hàm chỉ đọc, không gọi `remove()`. Khi đó, mọi đối tượng `Iterable<E>` phù hợp đều có thể được duyệt mà không cần cam kết về khả năng thay đổi.

## 7. Thay đổi collection và nhiều iterator

Cả iterator trên mảng và iterator trên danh sách liên kết đều có thể dùng chính sách fail-fast. Collection tăng `modCount` khi có thay đổi cấu trúc; iterator lưu `expectedModCount` khi tạo và kiểm tra trước các thao tác duyệt.

Nếu một iterator tự xóa phần tử, nó cập nhật `expectedModCount` để tiếp tục hoạt động. Iterator thứ hai trên cùng collection vẫn giữ phiên bản cũ và có thể ném `ConcurrentModificationException` ở lần thao tác kế tiếp.

Fail-fast là cơ chế phát hiện lỗi best-effort, không phải cơ chế đồng bộ hóa. Nó không làm collection an toàn khi nhiều thread cùng đọc và sửa dữ liệu. Nếu cần truy cập đồng thời, hãy chọn collection có hợp đồng đồng thời phù hợp, dùng snapshot hoặc đồng bộ hóa toàn bộ thao tác theo một chính sách nhất quán.

Cũng cần phân biệt thay đổi cấu trúc và thay đổi giá trị. Thay thế giá trị ở một vị trí mà không làm thay đổi kích thước hoặc liên kết thường không phải structural modification. Collection phải định nghĩa nhất quán những thao tác nào làm tăng `modCount`.

## 8. Kiểm thử iterator cho cả hai cấu trúc

Khi kiểm thử, hãy tập trung vào hợp đồng chung và trạng thái riêng của cấu trúc.

| Trường hợp | Mảng | Danh sách liên kết |
|---|---|---|
| Collection rỗng | `hasNext()` false; `next()` ném `NoSuchElementException` | Tương tự |
| Xóa phần tử đầu | Dịch phần tử còn lại, cursor về vị trí 0 | Cập nhật head |
| Xóa phần tử giữa | Dịch phần tử phía sau, cursor lùi về index bị xóa | Nối predecessor với successor |
| Xóa phần tử cuối | Giảm size; cursor bằng size mới | Cập nhật tail |
| Xóa nút duy nhất | Mảng có size 0 | head và tail đều null |
| Xóa liên tiếp | Không bỏ qua phần tử dịch vào vị trí xóa | Không bỏ qua nextNode sau khi unlink |
| Thay đổi từ bên ngoài | Phát hiện modCount không khớp nếu fail-fast | Tương tự |

Ví dụ JUnit 5 cho danh sách liên kết đơn:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class LinkedSequenceTest {
    @Test
    void emptyListHasNoNextElement() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        Iterator<Integer> iterator = values.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removesHeadAndContinuesAtNextNode() {
        LinkedSequence<String> values = new LinkedSequence<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals("B", iterator.next());
        assertEquals(1, values.size());
    }

    @Test
    void removesMiddleAndTail() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        values.add(1);
        values.add(2);
        values.add(3);

        Iterator<Integer> iterator = values.iterator();

        assertEquals(1, iterator.next());
        assertEquals(2, iterator.next());
        iterator.remove();

        assertEquals(3, iterator.next());
        iterator.remove();

        assertFalse(iterator.hasNext());
        assertEquals(1, values.size());
    }

    @Test
    void removeOnlyNodeClearsHeadAndTail() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        values.add(7);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(7, iterator.next());
        iterator.remove();

        assertEquals(0, values.size());
        assertFalse(iterator.hasNext());

        values.add(9);
        assertEquals(9, values.iterator().next());
    }

    @Test
    void removeBeforeNextIsIllegal() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        values.add(1);

        assertThrows(
            IllegalStateException.class,
            values.iterator()::remove
        );
    }

    @Test
    void externalStructuralChangeIsDetected() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        values.add(1);
        values.add(2);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(1, iterator.next());

        values.add(3);

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

Những kiểm thử xóa đầu, giữa, cuối và nút duy nhất giúp phát hiện lỗi cập nhật `head`, `tail` và predecessor. Kiểm thử xóa liên tiếp xác nhận iterator vẫn giữ đúng `nextNode`. Nếu bổ sung thao tác xóa trực tiếp trên collection, hãy kiểm tra riêng việc iterator cũ phát hiện thay đổi cấu trúc.

## 9. Chọn cấu trúc dữ liệu theo cách sử dụng

Không có cấu trúc nào tốt nhất cho mọi ứng dụng. Hãy dựa trên thao tác phổ biến:

- Chọn mảng động khi cần truy cập theo chỉ số thường xuyên, duyệt tuần tự hiệu quả và thêm phần tử ở cuối; chấp nhận chi phí dịch khi xóa ở đầu hoặc giữa.
- Chọn danh sách liên kết khi cần thao tác thêm/xóa tại vị trí đã có tham chiếu đến nút và không cần truy cập ngẫu nhiên thường xuyên.
- Với danh sách liên kết đơn, giữ predecessor trong iterator nếu muốn xóa nút vừa duyệt trong O(1).
- Với danh sách liên kết đôi, liên kết hai chiều giúp tháo nút đã biết trong O(1), đổi lại mỗi nút cần thêm một tham chiếu và cấu trúc phải duy trì cả hai chiều liên kết.

Dù lựa chọn mảng hay danh sách liên kết, client vẫn có thể dùng cùng giao thức Iterator. Đây là giá trị của việc đóng gói chiến lược duyệt: cấu trúc dữ liệu quyết định trạng thái và chi phí bên trong, còn client phụ thuộc vào hợp đồng ổn định.

## 10. Checklist thiết kế ConcreteIterator

Trước khi hoàn thiện iterator, hãy xác nhận:

1. `next()` trả đúng phần tử tiếp theo và ném `NoSuchElementException` khi hết dữ liệu.
2. `hasNext()` không tiêu thụ phần tử hoặc làm thay đổi trạng thái xóa.
3. Iterator mảng cập nhật cursor sau khi dịch phần tử.
4. Iterator danh sách liên kết cập nhật đúng `head`, `tail`, predecessor và `nextNode`.
5. `remove()` chỉ xóa phần tử được trả về gần nhất và chỉ một lần sau mỗi lần `next()` thành công.
6. `modCount` và `expectedModCount` được dùng nhất quán nếu áp dụng fail-fast.
7. Các trường hợp rỗng, một phần tử, xóa đầu/giữa/cuối, xóa liên tiếp và thay đổi từ bên ngoài đã được kiểm thử.

Cùng một giao thức Iterator có thể che giấu sự khác biệt giữa mảng và danh sách liên kết. Một iterator tốt giữ trạng thái tối thiểu nhưng đủ để thực hiện đúng thứ tự duyệt và thao tác xóa. Khi trạng thái đó được thiết kế theo cấu trúc dữ liệu, client có thể duyệt các collection khác nhau bằng cùng một cách sử dụng.

