# Cài đặt remove() khi phần tử nằm ở đầu, giữa hoặc cuối danh sách

## Mục tiêu bài học

Khi tự cài đặt iterator cho danh sách liên kết, phương thức **remove()** phải xóa đúng phần tử mà lần gọi **next()** gần nhất đã trả về. Việc xóa một nút ở đầu, giữa hoặc cuối danh sách đòi hỏi cập nhật các liên kết và trạng thái của danh sách một cách nhất quán.

Mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Với danh sách liên kết đơn, iterator có thể giữ nút kế tiếp, nút đứng trước nút kế tiếp và nút vừa được trả về. Những tham chiếu này giúp iterator xóa nút đúng vị trí mà không cần duyệt lại từ đầu.

Sau bài này, bạn có thể:

- Giải thích hợp đồng của **Iterator.remove()**.
- Cập nhật liên kết khi xóa nút đầu, nút giữa và nút cuối.
- Duy trì đúng **head**, **tail**, **size** và bộ đếm sửa đổi cấu trúc.
- Ngăn gọi **remove()** trước **next()** hoặc gọi lặp lại cho cùng phần tử.
- Giữ iterator tiếp tục duyệt đúng sau khi xóa phần tử.
- Kiểm thử collection rỗng, danh sách một nút, các vị trí biên và thay đổi từ bên ngoài iterator.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. Hợp đồng của Iterator.remove()

Theo hợp đồng **Iterator<E>**, **remove()** xóa khỏi nguồn dữ liệu phần tử cuối cùng mà iterator đã trả về bằng **next()**. Phương thức này là thao tác tùy chọn; một iterator không hỗ trợ xóa có thể ném **UnsupportedOperationException**.

Nếu iterator hỗ trợ xóa, phải tuân thủ các điều kiện sau:

1. Phải gọi **next()** trước khi gọi **remove()**.
2. Chỉ được gọi **remove()** một lần cho mỗi lần gọi **next()**.
3. Sau khi xóa, iterator vẫn phải tiếp tục từ phần tử kế tiếp trong thứ tự duyệt.
4. Nếu collection bị sửa đổi cấu trúc từ bên ngoài iterator theo cách không được hỗ trợ, iterator có thể phát hiện và ném **ConcurrentModificationException**.
5. Nếu điều kiện gọi **remove()** không hợp lệ, phương thức ném **IllegalStateException**.

Ví dụ hợp lệ:

~~~java
Iterator<String> iterator = names.iterator();

String first = iterator.next();
iterator.remove();

String second = iterator.next();
~~~

Sau khi xóa phần tử đầu tiên, iterator vẫn có thể trả về phần tử tiếp theo. Người gọi không cần tự điều chỉnh chỉ số hay tìm lại vị trí.

Hai tình huống sau phải bị từ chối:

~~~java
Iterator<String> iterator = names.iterator();

// Chưa gọi next():
iterator.remove();
~~~

~~~java
Iterator<String> iterator = names.iterator();

iterator.next();
iterator.remove();

// Chưa gọi next() lần nữa:
iterator.remove();
~~~

Cả hai đều vi phạm trạng thái hợp lệ của thao tác xóa và phải ném **IllegalStateException** nếu iterator hỗ trợ **remove()**.

## 2. Mô hình danh sách liên kết đơn

Một danh sách liên kết đơn gồm các nút. Mỗi nút giữ dữ liệu và tham chiếu tới nút kế tiếp:

~~~java
private static final class Node<E> {
    E item;
    Node<E> next;

    Node(E item) {
        this.item = item;
    }
}
~~~

Danh sách thường quản lý ba trường:

- **head**: nút đầu tiên.
- **tail**: nút cuối cùng, có **next == null**.
- **size**: số nút đang có trong danh sách.

Ví dụ danh sách có ba phần tử:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> null
                 ^
                 |
                tail
~~~

Muốn xóa một nút trong danh sách liên kết đơn, ta cần biết nút đứng trước nó. Nếu nút cần xóa là **current**, thao tác nối lại là:

~~~java
previous.next = current.next;
~~~

Nếu **current** là nút đầu, không có nút trước nó; thay vào đó cần cập nhật **head**. Nếu **current** là nút cuối, cần cập nhật **tail** về nút trước nó.

Khi dùng iterator, ta có thể lưu nút trước và nút hiện tại trong quá trình duyệt để không phải tìm lại nút trước bằng một lượt duyệt mới.

## 3. Trạng thái cần giữ trong iterator

Với danh sách liên kết đơn, một iterator hỗ trợ xóa có thể giữ bốn tham chiếu:

| Trường | Ý nghĩa |
|---|---|
| **nextNode** | Nút mà lần gọi **next()** tiếp theo sẽ trả về |
| **nextNodePrev** | Nút đứng trước **nextNode**, hoặc **null** nếu nextNode là head |
| **lastReturned** | Nút được trả về bởi lần gọi **next()** gần nhất |
| **lastReturnedPrev** | Nút đứng trước **lastReturned**, hoặc **null** nếu lastReturned là head |

Ngoài ra, iterator lưu **expectedModCount** để phát hiện sửa đổi cấu trúc từ bên ngoài.

Trạng thái ban đầu:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> null
 ^
 |
nextNode

nextNodePrev = null
lastReturned = null
lastReturnedPrev = null
~~~

Khi gọi **next()** lần đầu:

- **lastReturnedPrev** nhận giá trị **nextNodePrev**.
- **lastReturned** nhận nút A.
- **nextNodePrev** chuyển thành nút A.
- **nextNode** chuyển thành nút B.
- Giá trị A được trả về.

Trạng thái sau khi gọi **next()**:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> null
        ^
        |
      nextNode

lastReturned = A
lastReturnedPrev = null
nextNodePrev = A
~~~

Nếu người gọi gọi **remove()** ngay lúc này, iterator biết A là nút đầu vì **lastReturnedPrev == null**. Sau khi xóa A, **head** chuyển sang B và **nextNodePrev** trở về **null**. Iterator tiếp tục ở B.

Việc giữ cả nút trước và nút kế tiếp là điểm mấu chốt để xóa nút vừa trả về mà không làm mất vị trí duyệt.

## 4. Cài đặt danh sách và iterator hỗ trợ remove()

Ví dụ dưới đây xây dựng danh sách liên kết đơn tối giản. Phương thức **addLast()** thêm nút ở cuối; iterator hỗ trợ **remove()** và phát hiện thay đổi cấu trúc từ bên ngoài.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SinglyLinkedList<E> implements Iterable<E> {

    private static final class Node<E> {
        E item;
        Node<E> next;

        Node(E item) {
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

    public void addLast(E item) {
        Node<E> node = new Node<>(item);

        if (tail == null) {
            head = node;
            tail = node;
        } else {
            tail.next = node;
            tail = node;
        }

        size++;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new ListItr();
    }

    private final class ListItr implements Iterator<E> {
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

            nextNodePrev = nextNode;
            nextNode = nextNode.next;

            return lastReturned.item;
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned == null) {
                throw new IllegalStateException(
                        "Phải gọi next() trước khi remove()"
                );
            }

            if (lastReturnedPrev == null) {
                head = nextNode;
            } else {
                lastReturnedPrev.next = nextNode;
            }

            if (lastReturned == tail) {
                tail = lastReturnedPrev;
            }

            size--;
            modCount++;
            expectedModCount++;

            nextNodePrev = lastReturnedPrev;
            lastReturned = null;
        }
    }
}
~~~

Lớp **ListItr** là inner class không tĩnh, vì nó cần truy cập trực tiếp **head**, **tail**, **size** và **modCount** của danh sách. Người dùng chỉ nhận giao diện **Iterator<E>** từ phương thức **iterator()**; lớp triển khai vẫn được giữ ở mức **private**.

### Phân tích next()

Phương thức **next()** thực hiện kiểm tra sửa đổi cấu trúc trước, sau đó kiểm tra **nextNode**:

~~~java
if (nextNode == null) {
    throw new NoSuchElementException();
}
~~~

Nếu không còn nút, phương thức ném **NoSuchElementException**. Nếu còn, nó lưu nút vừa trả về cùng nút đứng trước, rồi tiến **nextNode** tới nút kế tiếp.

Phương thức không thay đổi liên kết của danh sách. Nó chỉ cập nhật trạng thái duyệt của iterator.

### Phân tích remove()

Đầu tiên, iterator kiểm tra thay đổi cấu trúc và xác nhận đã có một lần **next()** hợp lệ:

~~~java
if (lastReturned == null) {
    throw new IllegalStateException();
}
~~~

Nếu **lastReturnedPrev** bằng **null**, nút vừa trả về chính là nút đầu. Ta cập nhật **head** thành **nextNode**. Nếu không, nối nút trước với nút sau nút bị xóa:

~~~java
if (lastReturnedPrev == null) {
    head = nextNode;
} else {
    lastReturnedPrev.next = nextNode;
}
~~~

Nếu nút bị xóa là **tail**, cần cập nhật **tail** về nút trước nó:

~~~java
if (lastReturned == tail) {
    tail = lastReturnedPrev;
}
~~~

Cuối cùng, giảm kích thước, tăng bộ đếm sửa đổi, đồng bộ bộ đếm kỳ vọng của iterator và điều chỉnh trạng thái duyệt:

~~~java
size--;
modCount++;
expectedModCount++;

nextNodePrev = lastReturnedPrev;
lastReturned = null;
~~~

Hai thao tác cuối rất quan trọng:

- **nextNodePrev** phải lùi về nút đứng trước nút vừa xóa. Nếu không, lần gọi **next()** tiếp theo sẽ ghi nhận một nút đã bị gỡ làm nút trước.
- **lastReturned = null** đánh dấu quyền xóa của lần gọi **next()** trước đã được sử dụng. Một lần gọi **remove()** tiếp theo sẽ bị từ chối cho tới khi có lần **next()** mới.

## 5. Xóa nút đầu, giữa và cuối

Xét danh sách:

~~~text
[A] -> [B] -> [C] -> null
 ^
head
                 ^
                tail
~~~

### Trường hợp 1: Xóa nút đầu

Gọi **next()** trả về A rồi gọi **remove()**.

Trước khi xóa:

- **lastReturned** là A.
- **lastReturnedPrev** là **null**.
- **nextNode** là B.

Vì nút cần xóa là head, cập nhật:

~~~java
head = nextNode;
~~~

Kết quả:

~~~text
head
 |
 v
[B] -> [C] -> null
        ^
       tail
~~~

**nextNodePrev** được đặt lại thành **null**. Lần gọi **next()** tiếp theo trả về B và ghi nhận đúng rằng B hiện là nút đầu.

### Trường hợp 2: Xóa nút giữa

Gọi **next()** hai lần để nhận A rồi B, sau đó gọi **remove()**.

Trước khi xóa:

- **lastReturned** là B.
- **lastReturnedPrev** là A.
- **nextNode** là C.

Nối A trực tiếp với C:

~~~java
lastReturnedPrev.next = nextNode;
~~~

Kết quả:

~~~text
head
 |
 v
[A] --------> [C] -> null
                 ^
                tail
~~~

**nextNodePrev** vẫn là A. Vì vậy, nếu lần tiếp theo trả về C và người dùng gọi **remove()**, iterator vẫn biết nút đứng trước C là A.

### Trường hợp 3: Xóa nút cuối

Gọi **next()** cho tới khi nhận C rồi gọi **remove()**.

Trước khi xóa:

- **lastReturned** là C.
- **lastReturnedPrev** là B.
- **nextNode** là **null**.
- **tail** là C.

Cập nhật liên kết và đuôi:

~~~java
lastReturnedPrev.next = nextNode;
tail = lastReturnedPrev;
~~~

Kết quả:

~~~text
head
 |
 v
[A] -> [B] -> null
         ^
        tail
~~~

Sau khi xóa, **nextNode** vẫn là **null**, nên **hasNext()** trả về **false**. Nếu sau đó thêm một phần tử mới vào danh sách, **addLast()** sẽ nối phần tử đó từ tail mới là B.

### Trường hợp danh sách chỉ có một nút

Nếu danh sách chỉ có A, thì khi gọi **next()**:

- **lastReturned** là A.
- **lastReturnedPrev** là **null**.
- **nextNode** là **null**.
- **head** và **tail** đều là A.

Khi gọi **remove()**, cả hai điều kiện đều được áp dụng:

- **head = nextNode**, nên head trở thành **null**.
- **lastReturned == tail**, nên tail trở thành **lastReturnedPrev**, cũng là **null**.

Kích thước giảm về 0. Danh sách trở về trạng thái rỗng hợp lệ.

## 6. Vì sao phải điều chỉnh nextNodePrev sau khi xóa?

Đây là lỗi dễ mắc khi tự cài đặt iterator cho danh sách liên kết đơn.

Giả sử iterator đã trả về A trong danh sách A → B → C. Trạng thái trước khi xóa là:

- **lastReturned = A**
- **lastReturnedPrev = null**
- **nextNodePrev = A**
- **nextNode = B**

Nếu chỉ cập nhật **head = B** mà quên cập nhật **nextNodePrev**, trường **nextNodePrev** vẫn trỏ tới A, dù A đã bị loại khỏi danh sách.

Khi gọi **next()** để nhận B, iterator sẽ gán:

~~~java
lastReturnedPrev = nextNodePrev;
~~~

Kết quả là **lastReturnedPrev** trỏ tới nút A đã bị xóa. Nếu sau đó xóa B, mã có thể nối lại qua nút không còn thuộc danh sách, làm hỏng cấu trúc.

Vì vậy, sau khi xóa nút vừa trả về, phải đặt:

~~~java
nextNodePrev = lastReturnedPrev;
~~~

Quy tắc này áp dụng cho cả ba vị trí:

- Xóa đầu: nút trước trở thành **null**.
- Xóa giữa: nút trước vẫn là nút đứng trước nút bị xóa.
- Xóa cuối: nút trước vẫn là nút mới trở thành tail.

## 7. Trạng thái iterator và các ngoại lệ

| Tình huống | Kết quả |
|---|---|
| Gọi remove() trước next() | IllegalStateException |
| Gọi next(), rồi remove() | Xóa phần tử vừa trả về |
| Gọi next(), remove(), rồi remove() lần nữa | IllegalStateException |
| Gọi next() lần nữa sau remove() | Trả về phần tử kế tiếp chưa bị xóa |
| Gọi hasNext() nhiều lần trước remove() | Không làm mất quyền remove() |
| Collection bị sửa đổi cấu trúc từ bên ngoài | Có thể ném ConcurrentModificationException |
| Iterator không hỗ trợ xóa | UnsupportedOperationException |

Trong cài đặt trên, **hasNext()** cũng kiểm tra **modCount**. Đây là lựa chọn của ví dụ để phát hiện sửa đổi ngoài iterator ngay khi kiểm tra còn phần tử. Một số iterator trong thư viện Java chỉ kiểm tra fail-fast trong **next()** hoặc **remove()**. Hành vi cụ thể phải theo hợp đồng của iterator được sử dụng.

Khi iterator tự gọi **remove()**, nó tự tăng **expectedModCount** cùng với **modCount**. Vì vậy, thay đổi do chính iterator thực hiện không bị xem là sửa đổi bên ngoài.

Fail-fast là cơ chế phát hiện best-effort, không phải đồng bộ hóa. Không dùng **ConcurrentModificationException** như một cách bảo vệ truy cập nhiều luồng.

## 8. Độ phức tạp và so sánh với danh sách liên kết kép

Trong danh sách liên kết đơn, nếu iterator đã giữ nút trước phần tử cần xóa thì thao tác nối lại chỉ cần cập nhật một tham chiếu:

~~~java
previous.next = nextNode;
~~~

Do đó, thao tác xóa nút đã xác định có độ phức tạp **O(1)**. Việc duyệt để tìm tới nút đó vẫn cần **O(n)** trong trường hợp tổng quát.

Nếu iterator không giữ nút trước, khi cần xóa một nút giữa, nó phải duyệt lại từ head để tìm nút tiền nhiệm. Cách này có thể làm mỗi lần xóa tốn thêm O(n), đặc biệt bất lợi khi xóa nhiều phần tử.

Với danh sách liên kết kép, mỗi nút có cả tham chiếu **prev** và **next**. Iterator có thể cập nhật nút trước và nút sau trực tiếp từ nút cần xóa. Việc quản lý liên kết đơn giản hơn ở một số trường hợp, nhưng mỗi nút tốn thêm bộ nhớ cho tham chiếu **prev**.

Không có cấu trúc nào luôn tốt hơn. Danh sách liên kết đơn tiết kiệm một tham chiếu trên mỗi nút nhưng cần lưu nút tiền nhiệm trong iterator để xóa hiệu quả. Danh sách liên kết kép dùng thêm bộ nhớ để hỗ trợ đi lùi và cập nhật hai chiều thuận tiện.

## 9. Kiểm thử bằng JUnit 5

Các kiểm thử nên xác nhận không chỉ phần tử bị xóa mà còn cấu trúc danh sách sau xóa, thứ tự duyệt tiếp theo và các điều kiện trạng thái của iterator.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class SinglyLinkedListIteratorTest {

    private static <E> List<E> valuesOf(Iterable<E> source) {
        List<E> values = new ArrayList<>();

        for (E value : source) {
            values.add(value);
        }

        return values;
    }

    @Test
    void removesHeadAndContinuesFromNewHead() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");
        values.addLast("B");
        values.addLast("C");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(List.of("B", "C"), valuesOf(values));
        assertEquals("B", iterator.next());
    }

    @Test
    void removesMiddleAndKeepsNextNodeReachable() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");
        values.addLast("B");
        values.addLast("C");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(List.of("A", "C"), valuesOf(values));
        assertEquals("C", iterator.next());
    }

    @Test
    void removesTailAndUpdatesTailForLaterAppend() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");
        values.addLast("B");
        values.addLast("C");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        iterator.remove();

        assertFalse(iterator.hasNext());
        assertEquals(List.of("A", "B"), valuesOf(values));

        values.addLast("D");
        assertEquals(List.of("A", "B", "D"), valuesOf(values));
    }

    @Test
    void removesOnlyNodeAndAllowsAddingAgain() {
        SinglyLinkedList<Integer> values = new SinglyLinkedList<>();
        values.addLast(7);

        Iterator<Integer> iterator = values.iterator();

        assertEquals(7, iterator.next());
        iterator.remove();

        assertEquals(0, values.size());
        assertFalse(values.iterator().hasNext());

        values.addLast(9);
        assertEquals(List.of(9), valuesOf(values));
    }

    @Test
    void removeRequiresOneUnremovedNextCall() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");

        Iterator<String> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);

        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void hasNextDoesNotInvalidateRemovePermission() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");
        values.addLast("B");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        iterator.remove();

        assertEquals(List.of("B"), valuesOf(values));
    }

    @Test
    void externalStructuralModificationTriggersFailFast() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");

        Iterator<String> iterator = values.iterator();
        values.addLast("B");

        assertThrows(ConcurrentModificationException.class,
                iterator::next);
    }
}
~~~

Các trường hợp trên bao phủ:

- Xóa nút đầu, nút giữa, nút cuối.
- Xóa nút duy nhất và thêm lại phần tử.
- Không cho phép xóa trước next() hoặc xóa hai lần.
- Gọi hasNext() nhiều lần vẫn giữ quyền remove().
- Thay đổi cấu trúc từ bên ngoài iterator được phát hiện theo chính sách fail-fast.

Nên bổ sung thêm kiểm thử với phần tử **null** nếu danh sách cho phép null. Việc xóa không được dựa vào giá trị phần tử; iterator xác định nút cần xóa bằng tham chiếu **lastReturned**. Do đó, hai nút có dữ liệu bằng nhau hoặc có dữ liệu null vẫn là hai vị trí riêng biệt trong danh sách.

## 10. Checklist trước khi hoàn tất remove()

1. **remove()** có chỉ xóa phần tử được trả về bởi lần next() gần nhất không?
2. Đã từ chối remove() khi chưa gọi next() chưa?
3. Đã từ chối lần remove() thứ hai nếu chưa gọi next() mới chưa?
4. Khi xóa head, **head** có trỏ tới nút kế tiếp không?
5. Khi xóa nút giữa, nút trước có được nối với nút sau không?
6. Khi xóa tail, **tail** có được cập nhật về nút tiền nhiệm không?
7. Khi xóa nút duy nhất, cả **head** và **tail** có trở thành null không?
8. **size** có giảm đúng một lần không?
9. **nextNodePrev** có được điều chỉnh để không trỏ tới nút đã xóa không?
10. **expectedModCount** có được cập nhật sau thao tác xóa của chính iterator không?
11. Iterator có tiếp tục trả về phần tử kế tiếp đúng thứ tự không?
12. Chính sách fail-fast và các ngoại lệ có được kiểm thử không?

## Tự đánh giá

1. Theo hợp đồng Iterator, remove() xóa phần tử nào?
2. Vì sao danh sách liên kết đơn cần giữ nút đứng trước phần tử vừa trả về?
3. Khi xóa nút đầu, trường nào phải được cập nhật?
4. Khi xóa nút cuối, vì sao phải cập nhật tail?
5. Vì sao nextNodePrev phải được đặt lại sau khi remove() thành công?
6. Điều gì xảy ra nếu gọi remove() hai lần liên tiếp mà không gọi next() ở giữa?
7. Vì sao thao tác xóa nút đã xác định có thể là O(1) khi iterator giữ nút tiền nhiệm?
8. Khi iterator tự xóa một nút, vì sao phải cập nhật expectedModCount?

**Gợi ý trả lời:** remove() xóa phần tử do lần next() gần nhất trả về và chỉ được gọi một lần cho lần next() đó. Danh sách liên kết đơn cần nút tiền nhiệm để nối nó với nút kế tiếp. Xóa head thì cập nhật head; xóa tail thì cập nhật tail về nút trước. Sau khi xóa, nextNodePrev phải trỏ tới nút tiền nhiệm còn thuộc danh sách, không phải nút đã xóa. Gọi remove() hai lần liên tiếp sẽ ném IllegalStateException. Khi đã biết nút trước và nút cần xóa, chỉ cần thay một liên kết nên thao tác xóa là O(1). Iterator tăng expectedModCount cùng modCount để không tự coi thay đổi do chính nó thực hiện là sửa đổi bên ngoài.
