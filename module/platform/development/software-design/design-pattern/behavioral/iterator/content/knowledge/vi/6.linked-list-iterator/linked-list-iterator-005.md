# Xử lý danh sách chỉ có một nút và chuyển về trạng thái rỗng

Trong chương **Tự cài đặt iterator cho danh sách liên kết** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta xem xét một trường hợp biên dễ làm hỏng cấu trúc dữ liệu: danh sách liên kết chỉ có một nút. Khi nút duy nhất bị xóa, danh sách phải chuyển từ trạng thái có một phần tử sang trạng thái rỗng. Iterator cũng phải cập nhật đúng con trỏ để không trả về nút đã xóa hoặc truy cập một liên kết không còn hợp lệ.

## 1. Ba trạng thái cơ bản của danh sách liên kết đơn

Một danh sách liên kết đơn thường giữ tham chiếu `head` tới nút đầu, `tail` tới nút cuối và một biến `size` đếm số nút. Mỗi nút chứa giá trị và tham chiếu `next` tới nút tiếp theo.

Ba trạng thái quan trọng:

| Trạng thái | `head` | `tail` | `size` | Liên kết |
|---|---|---|---:|---|
| Rỗng | `null` | `null` | 0 | Không có nút. |
| Có đúng một nút | Cùng trỏ tới nút duy nhất | Cùng trỏ tới nút duy nhất | 1 | `head.next == null`. |
| Có từ hai nút | Trỏ tới nút đầu | Trỏ tới nút cuối | Lớn hơn 1 | `tail.next == null`. |

Khi danh sách có một nút, `head` và `tail` không phải hai nút khác nhau. Cả hai cùng tham chiếu tới một đối tượng:

```text
head, tail
   |
   v
+--------+---------+
| value  | next    | ----> null
+--------+---------+

size = 1
```

Sau khi xóa nút duy nhất, trạng thái phải trở thành:

```text
head ----> null
tail ----> null

size = 0
```

Đây là bất biến quan trọng: danh sách rỗng phải có cả `head` và `tail` bằng `null`, đồng thời `size` bằng 0. Chỉ đặt `head = null` mà quên cập nhật `tail` sẽ để lại tham chiếu cũ. Lần thêm phần tử tiếp theo có thể nối vào nút cũ hoặc làm cho `head` và `tail` không còn mô tả cùng một danh sách.

## 2. Vì sao trường hợp một nút cần được xử lý riêng?

Trong danh sách có nhiều nút, xóa nút đầu thường chỉ cần chuyển `head` sang nút kế tiếp. Nhưng nếu chỉ có một nút, `head.next` là `null`; sau phép gán `head = head.next`, danh sách rỗng. Khi đó `tail` cũng phải được đặt về `null`.

Tương tự, khi xóa nút cuối, ta thường chuyển `tail` về nút đứng trước. Nếu nút bị xóa cũng chính là nút đầu, nút đứng trước không tồn tại; kết quả lại phải là danh sách rỗng.

Các lỗi thường gặp:

- Xóa nút duy nhất nhưng chỉ cập nhật `head`, để `tail` vẫn trỏ tới nút đã xóa.
- Giảm `size` nhưng quên xử lý hai đầu mút.
- Đặt `tail = tail.next` khi `tail.next` là `null`, nhưng không nhận ra `head` cũng phải được cập nhật.
- Trong iterator, xóa nút vừa trả về nhưng vẫn giữ con trỏ tiền nhiệm trỏ tới nút đã bị gỡ khỏi danh sách.
- Cho phép gọi `remove()` hai lần cho cùng một phần tử hoặc gọi trước `next()`.

## 3. Xóa nút đầu và duy trì bất biến

Với danh sách liên kết đơn, thao tác xóa đầu danh sách có thể viết như sau:

```java
public E removeFirst() {
    if (head == null) {
        throw new NoSuchElementException("Danh sách đang rỗng");
    }

    Node<E> removed = head;
    head = head.next;
    size--;

    if (head == null) {
        // Nút bị xóa là nút duy nhất.
        tail = null;
    }

    removed.next = null;
    return removed.value;
}
```

Điều kiện `head == null` sau khi chuyển đầu danh sách cho biết nút vừa xóa là nút cuối cùng. Khi đó cần đặt `tail = null`. Việc tách `removed.next` khỏi danh sách giúp nút đã xóa không còn giữ liên kết tới phần còn lại.

Nếu danh sách ban đầu có nhiều nút, sau khi xóa đầu, `head` trỏ tới nút thứ hai và `tail` vẫn trỏ tới nút cuối cũ. Nếu ban đầu chỉ có một nút, cả hai đầu mút trở thành `null`.

## 4. Iterator của danh sách liên kết đơn

Iterator của danh sách liên kết không cần chỉ số mảng. Nó giữ tham chiếu tới nút sẽ được trả về tiếp theo. Với một lượt duyệt tiến:

- `nextNode` là nút mà lần gọi `next()` kế tiếp sẽ trả về.
- `next()` lấy giá trị từ `nextNode`, sau đó chuyển `nextNode` sang `nextNode.next`.
- `hasNext()` trả về `true` khi `nextNode` khác `null`.
- Khi đã đi qua nút cuối, `nextNode` bằng `null` và `hasNext()` trả về `false`.

Với danh sách chỉ có một nút, iterator bắt đầu với `nextNode == head`. Sau một lần `next()`, `nextNode` trở thành `null`. Vì vậy, `hasNext()` trả về `false` ngay cả trước khi nút được xóa khỏi danh sách. Điều đó là đúng: iterator đã đọc hết phần tử hiện có.

Nếu iterator hỗ trợ `remove()`, nó cần gỡ nút được trả về gần nhất khỏi danh sách và cập nhật các tham chiếu liên quan. Đây là phần phức tạp hơn trong danh sách liên kết đơn vì muốn gỡ một nút, ta cần biết nút đứng trước nó.

## 5. Cài đặt đầy đủ với `remove()` trên iterator

Ví dụ sau minh họa một danh sách liên kết đơn có `head`, `tail`, `size` và iterator hỗ trợ xóa phần tử vừa được trả về. Iterator lưu thêm nút đứng trước `nextNode` và nút đứng trước phần tử vừa được trả về để có thể nối lại danh sách khi xóa.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SinglyLinkedList<E> implements Iterable<E> {
    private static final class Node<E> {
        private final E value;
        private Node<E> next;

        private Node(E value) {
            this.value = value;
        }
    }

    private Node<E> head;
    private Node<E> tail;
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void addLast(E value) {
        Node<E> node = new Node<>(value);

        if (tail == null) {
            // Danh sách đang rỗng: nút mới vừa là đầu vừa là cuối.
            head = node;
            tail = node;
        } else {
            tail.next = node;
            tail = node;
        }

        size++;
        modCount++;
    }

    public E removeFirst() {
        if (head == null) {
            throw new NoSuchElementException("Danh sách đang rỗng");
        }

        Node<E> removed = head;
        head = head.next;
        size--;

        if (head == null) {
            tail = null;
        }

        removed.next = null;
        modCount++;
        return removed.value;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private Node<E> nextNode = head;
            private Node<E> previousNode;
            private Node<E> lastReturned;
            private Node<E> lastReturnedPrevious;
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

                lastReturnedPrevious = previousNode;
                lastReturned = nextNode;
                nextNode = nextNode.next;
                previousNode = lastReturned;
                return lastReturned.value;
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned == null) {
                    throw new IllegalStateException(
                        "Cần gọi next() trước khi remove()"
                    );
                }

                if (lastReturnedPrevious == null) {
                    // Nút vừa trả về là head.
                    head = nextNode;
                } else {
                    lastReturnedPrevious.next = nextNode;
                }

                if (tail == lastReturned) {
                    tail = lastReturnedPrevious;
                }

                size--;
                lastReturned.next = null;
                previousNode = lastReturnedPrevious;

                if (size == 0) {
                    // Bảo đảm cả hai đầu mút cùng biểu diễn danh sách rỗng.
                    head = null;
                    tail = null;
                }

                lastReturned = null;
                lastReturnedPrevious = null;
                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

`modCount` và `expectedModCount` trong ví dụ giúp phát hiện best-effort khi danh sách bị thay đổi cấu trúc bên ngoài iterator. Khi iterator tự gọi `remove()`, nó tăng `modCount` và đồng bộ lại `expectedModCount` để tiếp tục lượt duyệt. Cơ chế này không phải khóa đồng bộ và không làm lớp trở nên an toàn khi nhiều luồng cùng sửa danh sách.

### Vì sao iterator cần lưu nút tiền nhiệm?

Với danh sách liên kết đơn, mỗi nút chỉ biết nút tiếp theo. Muốn gỡ nút `lastReturned`, ta phải thay liên kết từ nút đứng trước nó sang `nextNode`:

```text
Trước khi xóa B:
head -> A -> B -> C -> null
             ^       ^
       lastReturned  nextNode
       lastReturnedPrevious = A

Sau khi xóa B:
head -> A ------> C -> null
```

Nếu `lastReturnedPrevious == null`, nút bị xóa chính là `head`, nên `head` được chuyển thẳng sang `nextNode`. Nếu nút bị xóa là `tail`, `tail` phải lùi về `lastReturnedPrevious`. Khi nút bị xóa là nút duy nhất, cả hai điều kiện cùng xảy ra: `head` và `tail` đều được đặt thành `null`.

Sau khi xóa, `previousNode` cũng phải lùi về nút tiền nhiệm. Nếu giữ `previousNode` trỏ tới nút vừa bị gỡ, lần `remove()` hoặc lần `next()` tiếp theo có thể sử dụng một tiền nhiệm không còn thuộc danh sách.

## 6. Theo dõi chuyển trạng thái của nút duy nhất

Giả sử danh sách chứa duy nhất giá trị `A`:

```text
head = tail = A
A.next = null
size = 1
```

Iterator mới có `nextNode = A`. Khi gọi `next()`:

1. `lastReturned` nhận `A`.
2. `nextNode` nhận `A.next`, tức `null`.
3. `hasNext()` trả về `false` vì không còn nút tiếp theo.
4. `remove()` gỡ `A`; vì `A` vừa là `head` vừa là `tail`, cả hai được cập nhật về `null`.
5. `size` giảm từ 1 xuống 0; `previousNode` cũng trở thành `null`.

Trạng thái sau khi xóa:

```text
head = null
tail = null
size = 0
nextNode = null
previousNode = null
lastReturned = null
```

Lúc này `hasNext()` trả về `false`. Nếu gọi `next()` tiếp, iterator ném `NoSuchElementException`. Nếu gọi `remove()` thêm lần nữa mà chưa gọi `next()` thành công, iterator ném `IllegalStateException`.

## 7. Có thể thêm phần tử sau khi danh sách đã rỗng

Một phép kiểm tra quan trọng khác là xác nhận danh sách có thể được sử dụng lại sau khi nút cuối cùng bị xóa. Khi `head` và `tail` đều là `null`, `addLast()` phải nhận ra danh sách rỗng và gán cả hai đầu mút cho nút mới:

```java
SinglyLinkedList<String> names = new SinglyLinkedList<>();
names.addLast("An");

Iterator<String> iterator = names.iterator();
System.out.println(iterator.next()); // An
iterator.remove();

System.out.println(names.isEmpty()); // true
names.addLast("Bình");
System.out.println(names.size());   // 1

for (String name : names) {
    System.out.println(name);       // Bình
}
```

Sau khi thêm lại, `head` và `tail` cùng trỏ tới nút chứa `Bình`, `size` bằng 1 và `next` của nút đó bằng `null`. Nếu `tail` cũ chưa được đặt về `null`, nhánh thêm nút đầu tiên có thể không được thực hiện đúng.

## 8. Hợp đồng của `Iterator.remove()`

Theo hợp đồng Java `Iterator`, `remove()` xóa phần tử được trả về gần nhất bởi `next()`. Đây là thao tác tùy chọn; ví dụ trên chủ động hỗ trợ nó. Các quy tắc cần nhớ:

- Không được gọi `remove()` trước khi có một lần `next()` thành công.
- Sau khi xóa một phần tử, không được gọi `remove()` lần nữa cho cùng phần tử; cần gọi `next()` thành công trước.
- Nếu iterator không hỗ trợ xóa, nó có thể ném `UnsupportedOperationException`.
- `next()` sau khi hết phần tử phải ném `NoSuchElementException`.

Trong ví dụ này, `lastReturned == null` biểu thị chưa có phần tử hợp lệ để xóa hoặc phần tử gần nhất đã bị xóa. Vì thế, kiểm tra này bảo vệ cả trường hợp gọi `remove()` quá sớm lẫn gọi lặp lại.

## 9. Kiểm thử các trường hợp một nút và rỗng

Các kiểm thử JUnit 5 sau tập trung vào chuyển trạng thái từ một nút sang rỗng, khả năng thêm lại và các quy tắc gọi `remove()`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SinglyLinkedListTest {
    @Test
    void removingOnlyNodeThroughIteratorMakesListEmpty() {
        SinglyLinkedList<String> names = new SinglyLinkedList<>();
        names.addLast("An");

        Iterator<String> iterator = names.iterator();
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());

        iterator.remove();

        assertTrue(names.isEmpty());
        assertEquals(0, names.size());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void listCanAcceptANewNodeAfterItsOnlyNodeWasRemoved() {
        SinglyLinkedList<String> names = new SinglyLinkedList<>();
        names.addLast("An");

        Iterator<String> iterator = names.iterator();
        assertEquals("An", iterator.next());
        iterator.remove();

        names.addLast("Bình");
        assertEquals(1, names.size());

        Iterator<String> nextIterator = names.iterator();
        assertEquals("Bình", nextIterator.next());
        assertFalse(nextIterator.hasNext());
    }

    @Test
    void removeFirstResetsBothEndsWhenThereIsOneNode() {
        SinglyLinkedList<Integer> numbers = new SinglyLinkedList<>();
        numbers.addLast(42);

        assertEquals(Integer.valueOf(42), numbers.removeFirst());
        assertTrue(numbers.isEmpty());
        assertEquals(0, numbers.size());

        numbers.addLast(99);
        assertEquals(Integer.valueOf(99), numbers.iterator().next());
    }

    @Test
    void removeRequiresANextCallAndCannotRepeatForSameElement() {
        SinglyLinkedList<String> names = new SinglyLinkedList<>();
        names.addLast("An");
        Iterator<String> iterator = names.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals("An", iterator.next());
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }
}
```

Các kiểm thử trên xác nhận những điểm sau:

- Iterator đọc được nút duy nhất và nhận ra đã hết phần tử.
- Xóa nút vừa đọc làm danh sách rỗng, `size` trở về 0 và iterator không còn phần tử tiếp theo.
- Danh sách có thể nhận nút mới sau khi đã rỗng, chứng tỏ `head` và `tail` đã được đặt lại đúng.
- `remove()` tuân theo trình tự gọi phương thức của `Iterator`.

Nên bổ sung kiểm thử cho danh sách có hai nút trở lên để xác nhận xóa nút đầu, nút giữa và nút cuối không làm đứt liên kết. Đặc biệt, khi xóa nút cuối, `tail` phải trỏ tới nút tiền nhiệm và `tail.next` phải là `null`.

## 10. Những điều cần kiểm tra khi gỡ lỗi

Khi iterator hoặc danh sách gặp lỗi ở trường hợp biên, hãy kiểm tra lần lượt:

1. Danh sách có rỗng trước thao tác không (`head == null`, `tail == null`, `size == 0`)?
2. Nếu có đúng một nút, `head == tail` và `head.next == null` có đúng không?
3. Sau khi xóa nút đầu, nếu `head` trở thành `null`, `tail` đã được đặt thành `null` chưa?
4. Sau khi xóa nút cuối, `tail` đã lùi về nút tiền nhiệm chưa?
5. `size` có giảm đúng một lần cho mỗi nút bị xóa không?
6. Iterator có chuyển `nextNode` trước khi gỡ nút vừa trả về không?
7. Sau `remove()`, `previousNode` có trỏ tới tiền nhiệm mới của `nextNode` không?
8. `lastReturned` đã được đặt lại để ngăn xóa lặp chưa?
9. `next()` có ném `NoSuchElementException` khi `nextNode == null` không?

## Ghi nhớ

Với danh sách liên kết đơn chỉ có một nút, `head` và `tail` cùng trỏ tới nút đó. Khi xóa nút duy nhất, phải đặt cả `head` và `tail` về `null`, đồng thời giảm `size` về 0. Iterator cần cập nhật `nextNode`, nút tiền nhiệm và trạng thái `lastReturned` sau khi xóa. Khi các bất biến được giữ đúng, danh sách có thể chuyển về rỗng, iterator kết thúc đúng và tập hợp vẫn có thể nhận phần tử mới sau đó.
