# Hoàn thiện iterator cho danh sách liên kết với kiểm thử bất biến

Trong mẫu thiết kế **Iterator**, mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Để hiểu đầy đủ hợp đồng này, ta sẽ tự cài đặt một danh sách liên kết đơn có `Iterable<E>` và iterator riêng. Iterator hỗ trợ `hasNext()`, `next()` và `remove()`, đồng thời phát hiện thay đổi cấu trúc từ bên ngoài bằng cơ chế fail-fast.

Bài thực hành tập trung vào hai trách nhiệm: giữ đúng trạng thái con trỏ khi xóa phần tử trong lúc duyệt và giữ các bất biến của danh sách sau mọi thao tác. Các kiểm thử sẽ kiểm tra cả kết quả duyệt lẫn cấu trúc head, tail, số phần tử và liên kết giữa các nút.

Sau bài học, bạn có thể:

- Thiết kế danh sách liên kết đơn với `head`, `tail`, `size` và liên kết `next`.
- Cài đặt `Iterable<E>` để danh sách dùng được trong vòng lặp for-each.
- Cài đặt iterator có thể xóa phần tử vừa trả về mà không làm bỏ sót phần tử kế tiếp.
- Dùng `modCount` để phát hiện thay đổi cấu trúc không đi qua iterator.
- Viết kiểm thử cho bất biến danh sách, xóa đầu/giữa/cuối, xóa liên tiếp và các trường hợp biên.

## 1. Xác định bất biến của danh sách

Ta dùng danh sách liên kết đơn. Mỗi nút chứa một giá trị và tham chiếu đến nút kế tiếp. Danh sách quản lý ba trường:

- `head`: nút đầu tiên, hoặc `null` nếu danh sách rỗng.
- `tail`: nút cuối cùng, hoặc `null` nếu danh sách rỗng.
- `size`: số nút đang thuộc danh sách.

Mọi thao tác thêm hoặc xóa phải duy trì các bất biến sau:

1. `size` không âm.
2. Danh sách rỗng khi và chỉ khi `head == null` và `tail == null`.
3. Nếu danh sách không rỗng thì cả `head` và `tail` đều khác `null`.
4. `tail.next == null`.
5. Đi từ `head` theo các liên kết `next` phải đến đúng `size` nút và nút cuối cùng phải chính là `tail`.

Ví dụ, danh sách có ba phần tử phải có dạng:

```text
head                         tail
  |                            |
  v                            v
[A | next] -> [B | next] -> [C | null]
size = 3
```

Khi xóa nút đầu, `head` phải chuyển sang nút kế tiếp. Khi xóa nút cuối, `tail` phải chuyển về nút đứng trước. Nếu xóa phần tử duy nhất, cả `head` và `tail` phải trở thành `null` và `size` phải bằng `0`.

## 2. Vì sao iterator cần giữ nút đứng trước?

Với danh sách liên kết đơn, để tháo một nút khỏi chuỗi, ta phải cập nhật liên kết `next` của nút đứng trước nó. Iterator vì vậy cần giữ một ít trạng thái:

| Trường iterator | Ý nghĩa |
|---|---|
| `nextNode` | Nút mà lần gọi `next()` tiếp theo sẽ trả về |
| `nextPrev` | Nút đứng ngay trước `nextNode` |
| `lastReturned` | Nút được trả về gần nhất bởi `next()` |
| `lastReturnedPrev` | Nút đứng trước `lastReturned` |
| `expectedModCount` | Phiên bản cấu trúc mà iterator đang mong đợi |

Khi `next()` trả về một nút, iterator ghi nhớ nút đó và nút đứng trước nó, sau đó tiến `nextNode` sang nút kế tiếp. Khi `remove()` được gọi, iterator nối nút trước với nút kế tiếp, điều chỉnh `head` hoặc `tail` nếu cần, rồi cập nhật trạng thái con trỏ.

Sau khi xóa nút vừa được trả về, `nextNode` vẫn là nút kế tiếp cần duyệt. Nếu `nextPrev` đang trỏ vào nút vừa xóa, phải đưa `nextPrev` lùi về nút đứng trước nó. Đây là chi tiết quan trọng giúp xóa hai phần tử liên tiếp mà iterator không bỏ qua phần tử nào.

## 3. Cài đặt danh sách và iterator

Đoạn mã sau là một implementation tối giản để thực hành. Danh sách cung cấp `addLast`, `size` và `isEmpty`; iterator cung cấp `hasNext`, `next` và `remove`. Ta không triển khai các thao tác chỉ số vì chúng không cần thiết cho mục tiêu duyệt tuần tự.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SinglyLinkedList<E> implements Iterable<E> {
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

    public void addLast(E item) {
        Node<E> added = new Node<>(item);
        if (tail == null) {
            head = added;
        } else {
            tail.next = added;
        }
        tail = added;
        size++;
        modCount++;
    }

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    @Override
    public Iterator<E> iterator() {
        return new Itr();
    }

    private final class Itr implements Iterator<E> {
        private Node<E> nextNode = head;
        private Node<E> nextPrev;
        private Node<E> lastReturned;
        private Node<E> lastReturnedPrev;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (modCount != expectedModCount) {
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

            lastReturnedPrev = nextPrev;
            lastReturned = nextNode;
            nextPrev = nextNode;
            nextNode = nextNode.next;
            return lastReturned.item;
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned == null) {
                throw new IllegalStateException(
                    "next() must be called once before remove()"
                );
            }

            Node<E> successor = lastReturned.next;
            if (lastReturnedPrev == null) {
                head = successor;
            } else {
                lastReturnedPrev.next = successor;
            }

            if (tail == lastReturned) {
                tail = lastReturnedPrev;
            }

            size--;
            modCount++;
            expectedModCount++;

            if (nextPrev == lastReturned) {
                nextPrev = lastReturnedPrev;
            }

            lastReturned.next = null;
            lastReturned = null;
            lastReturnedPrev = null;
        }
    }

    // Trợ giúp kiểm thử: không duyệt quá size nút để phát hiện chu trình.
    boolean invariantsHold() {
        if (size < 0) {
            return false;
        }
        if (size == 0) {
            return head == null && tail == null;
        }
        if (head == null || tail == null || tail.next != null) {
            return false;
        }

        int count = 0;
        Node<E> last = null;
        for (Node<E> current = head; current != null; current = current.next) {
            count++;
            if (count > size) {
                return false;
            }
            last = current;
        }
        return count == size && last == tail;
    }
}
```

`remove()` chỉ được gọi sau một lần `next()` chưa bị tiêu thụ bởi một lần `remove()` khác. Sau khi xóa, iterator tăng cả `modCount` và `expectedModCount`: danh sách đã thay đổi, nhưng thay đổi đó do chính iterator thực hiện nên iterator vẫn hợp lệ. Nếu `addLast()` được gọi từ bên ngoài trong lúc iterator đang hoạt động, hai bộ đếm không còn khớp và lần gọi `hasNext()`, `next()` hoặc `remove()` tiếp theo sẽ ném `ConcurrentModificationException`.

Phương thức `invariantsHold()` là trợ giúp kiểm thử có chi phí `O(n)`. Trong một thư viện thực tế, có thể đặt nó ở package-private như ví dụ, hoặc chuyển logic kiểm tra vào test fixture để không đưa API chẩn đoán vào lớp sản phẩm.

## 4. Kiểm tra cách iterator xóa phần tử

Xét danh sách `[1, 2, 3, 4]`:

1. `next()` trả về `1`; `remove()` xóa nút đầu, vì vậy `head` chuyển sang `2`.
2. Hai lần `next()` tiếp theo trả về `2` rồi `3`; `remove()` xóa `3`, nối `2` trực tiếp với `4`.
3. `next()` trả về `4`; `remove()` xóa nút cuối, vì vậy `tail` phải trở về nút `2`.
4. Thêm `5` sau đó phải nối `5` sau `2`, chứng minh `tail` được cập nhật đúng.

Ví dụ sử dụng:

```java
SinglyLinkedList<Integer> numbers = new SinglyLinkedList<>();
numbers.addLast(1);
numbers.addLast(2);
numbers.addLast(3);
numbers.addLast(4);

Iterator<Integer> it = numbers.iterator();
while (it.hasNext()) {
    int value = it.next();
    if (value % 2 == 0) {
        it.remove();
    }
}
// Danh sách còn [1, 3].
```

Vòng lặp xóa số chẵn minh họa việc iterator có thể tiếp tục duyệt sau khi xóa. Sau mỗi lần xóa, `nextNode` vẫn trỏ đến phần tử kế tiếp chưa xử lý.

## 5. Kiểm thử bất biến bằng JUnit 5

Một kiểm thử tốt nên xác nhận đồng thời:

- Các phần tử được duyệt đúng thứ tự.
- Danh sách có `size` và trạng thái rỗng đúng.
- `head` và `tail` được cập nhật đúng sau khi xóa.
- Các liên kết không tạo chu trình và số nút đi được từ `head` bằng `size`.
- Iterator tuân thủ hợp đồng khi gọi `remove()` sai thời điểm.
- Thay đổi cấu trúc từ bên ngoài được phát hiện.

Ví dụ test đặt cùng package với `SinglyLinkedList` để truy cập `invariantsHold()`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SinglyLinkedListTest {
    private static <E> java.util.List<E> valuesOf(Iterable<E> source) {
        java.util.List<E> result = new ArrayList<>();
        for (E value : source) {
            result.add(value);
        }
        return result;
    }

    @Test
    void emptyAndSingleElementListsKeepTheirInvariants() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        Iterator<Integer> emptyIterator = list.iterator();

        assertTrue(list.isEmpty());
        assertEquals(0, list.size());
        assertFalse(emptyIterator.hasNext());
        assertThrows(NoSuchElementException.class, emptyIterator::next);
        assertTrue(list.invariantsHold());

        list.addLast(7);
        assertEquals(Arrays.asList(7), valuesOf(list));
        assertEquals(1, list.size());
        assertTrue(list.invariantsHold());
    }

    @Test
    void iteratorRemoveMaintainsHeadMiddleTailAndSize() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        for (int value = 1; value <= 4; value++) {
            list.addLast(value);
        }
        Iterator<Integer> it = list.iterator();

        assertEquals(1, it.next());
        it.remove(); // Xóa head.
        assertEquals(Arrays.asList(2, 3, 4), valuesOf(list));
        assertEquals(3, list.size());
        assertTrue(list.invariantsHold());

        assertEquals(2, it.next());
        assertEquals(3, it.next());
        it.remove(); // Xóa nút ở giữa.
        assertEquals(Arrays.asList(2, 4), valuesOf(list));
        assertEquals(2, list.size());
        assertTrue(list.invariantsHold());

        assertEquals(4, it.next());
        it.remove(); // Xóa tail.
        assertEquals(Arrays.asList(2), valuesOf(list));
        assertEquals(1, list.size());
        assertFalse(it.hasNext());
        assertTrue(list.invariantsHold());

        list.addLast(5); // Xác nhận tail mới được nối đúng.
        assertEquals(Arrays.asList(2, 5), valuesOf(list));
        assertTrue(list.invariantsHold());
    }

    @Test
    void consecutiveRemovalsDoNotSkipTheNextNode() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        for (int value : Arrays.asList(1, 2, 4, 5, 6)) {
            list.addLast(value);
        }

        Iterator<Integer> it = list.iterator();
        while (it.hasNext()) {
            if (it.next() % 2 == 0) {
                it.remove();
            }
            assertTrue(list.invariantsHold());
        }

        assertEquals(Arrays.asList(1, 5), valuesOf(list));
        assertEquals(2, list.size());
        assertTrue(list.invariantsHold());
    }

    @Test
    void removeRequiresOneUnremovedNextCall() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        list.addLast(10);
        Iterator<Integer> it = list.iterator();

        assertThrows(IllegalStateException.class, it::remove);
        assertEquals(10, it.next());
        it.remove();
        assertThrows(IllegalStateException.class, it::remove);
        assertTrue(list.isEmpty());
        assertTrue(list.invariantsHold());
    }

    @Test
    void externalStructuralChangeMakesIteratorFailFast() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        list.addLast(1);
        list.addLast(2);
        Iterator<Integer> it = list.iterator();

        assertEquals(1, it.next());
        list.addLast(3);
        assertThrows(ConcurrentModificationException.class, it::next);
        assertEquals(Arrays.asList(1, 2, 3), valuesOf(list));
        assertTrue(list.invariantsHold());
    }

    @Test
    void nullIsAValidElementAndIsNotConfusedWithEndOfIteration() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        list.addLast(null);
        list.addLast(2);
        Iterator<Integer> it = list.iterator();

        assertTrue(it.hasNext());
        assertNull(it.next());
        assertTrue(it.hasNext());
        assertEquals(2, it.next());
        assertFalse(it.hasNext());
        assertTrue(list.invariantsHold());
    }
}
```

Các kiểm thử trên bao phủ danh sách rỗng, danh sách một phần tử, xóa đầu/giữa/cuối, xóa liên tiếp, gọi `remove()` không hợp lệ, thay đổi từ bên ngoài và phần tử `null`. Với một implementation lớn hơn, hãy bổ sung kiểm thử cho `clear`, xóa đầu/cuối trực tiếp, thêm nhiều phần tử sau khi danh sách rỗng và các chuỗi thao tác ngẫu nhiên có đối chiếu với một `ArrayList` tham chiếu.

## 6. Vì sao cần kiểm thử bất biến sau từng thao tác?

Chỉ so sánh danh sách cuối cùng là chưa đủ. Ví dụ, nếu `size` giảm đúng nhưng `tail` vẫn trỏ đến nút đã bị xóa, việc duyệt hiện tại có thể vẫn cho kết quả đúng. Lỗi chỉ xuất hiện khi thêm phần tử tiếp theo. Kiểm thử bất biến ngay sau khi xóa tail sẽ phát hiện lỗi trước khi nó lan sang thao tác khác.

Tương tự, nếu khi xóa một nút ở giữa ta quên cập nhật `nextPrev`, lần xóa kế tiếp có thể nối sai liên kết hoặc làm mất một nút. Trường hợp xóa nhiều phần tử liên tiếp là phép thử quan trọng cho trạng thái iterator vì nó kiểm tra quan hệ giữa `nextNode`, `nextPrev` và nút vừa bị xóa.

Một chiến lược kiểm thử thực tế là kiểm tra bất biến sau mỗi thao tác thay đổi cấu trúc, sau đó kiểm tra thứ tự phần tử bằng một lượt duyệt độc lập. Với test dựa trên dữ liệu ngẫu nhiên, có thể thực hiện cùng chuỗi `addLast` và xóa qua iterator trên cả danh sách tự cài đặt lẫn một collection tham chiếu, rồi so sánh nội dung sau mỗi bước.

## 7. Độ phức tạp và giới hạn của fail-fast

Với implementation này:

| Thao tác | Độ phức tạp |
|---|---:|
| `size()` và `isEmpty()` | `O(1)` |
| `addLast()` | `O(1)` nhờ giữ `tail` |
| Tạo iterator | `O(1)` |
| `hasNext()` và `next()` | `O(1)` mỗi lần gọi |
| `remove()` sau `next()` | `O(1)` nhờ iterator giữ nút đứng trước |
| Duyệt hết danh sách | `O(n)` |
| `invariantsHold()` | `O(n)` |

Iterator chỉ dùng một số tham chiếu cố định nên bộ nhớ phụ là `O(1)`. Đổi lại, iterator chỉ hỗ trợ duyệt một chiều. Nếu cần duyệt ngược hoặc xem chỉ số, hãy cân nhắc danh sách liên kết đôi và `ListIterator`.

`modCount` và `expectedModCount` giúp phát hiện một số thay đổi cấu trúc ngoài iterator. Cơ chế fail-fast chỉ mang tính best-effort: nó không khóa danh sách, không đảm bảo phát hiện mọi sửa đổi đồng thời và không làm cấu trúc trở nên thread-safe. Khi nhiều luồng cùng truy cập, cần có chính sách đồng bộ hóa hoặc dùng cấu trúc dữ liệu phù hợp.

## 8. Hoàn thiện bài thực hành

Trước khi xem một iterator tự cài đặt là hoàn thành, hãy tự trả lời:

1. Khi danh sách rỗng, `head`, `tail` và `size` có nhất quán không?
2. Khi xóa nút đầu, giữa hoặc cuối, liên kết và `tail` có được cập nhật đúng không?
3. Sau `next()` rồi `remove()`, iterator có tiếp tục từ đúng nút kế tiếp không?
4. Sau khi iterator tự xóa, `expectedModCount` có được cập nhật để iterator tiếp tục hợp lệ không?
5. Khi collection bị thay đổi từ bên ngoài, iterator có phát hiện sai khác phiên bản không?
6. Kiểm thử có xác nhận bất biến ngay sau từng thao tác thay đổi cấu trúc không?

Việc cài đặt `Iterable` và `Iterator` cho danh sách liên kết cho thấy iterator là một hợp đồng có trạng thái cụ thể. Một implementation đúng phải duy trì cả trạng thái duyệt lẫn cấu trúc dữ liệu. Khi kết hợp kiểm thử kết quả với kiểm thử bất biến, ta có thể phát hiện sớm lỗi cập nhật liên kết, sai `size`, sai `tail` và lỗi bỏ qua phần tử sau khi xóa.
