# Theo dõi nút vừa trả về và nút trước trong danh sách liên kết đơn

## Mục tiêu

Sau bài học này, bạn có thể:

- Giải thích vì sao iterator của danh sách liên kết đơn cần theo dõi nút kế tiếp và nút đứng trước nó.
- Phân biệt nút sắp được trả về, nút vừa trả về và nút đứng trước nút vừa trả về.
- Cài đặt `Iterator<E>` cho danh sách liên kết đơn mà không để lộ lớp `Node<E>`.
- Cài đặt `remove()` đúng hợp đồng bằng cách nối lại liên kết và cập nhật `head`, `tail`, `size`.
- Phân tích các trường hợp xóa đầu, giữa, cuối danh sách và kiểm thử trạng thái iterator sau mỗi thao tác.

## Vì sao danh sách liên kết đơn cần theo dõi nút trước?

Trong mảng hoặc `ArrayList`, iterator thường biểu diễn vị trí duyệt bằng một chỉ số. Khi cần xóa phần tử vừa trả về, cấu trúc mảng có thể dịch các phần tử phía sau để lấp chỗ trống.

Danh sách liên kết đơn không có chỉ số và mỗi nút chỉ biết nút tiếp theo. Một nút có dạng:

~~~text
+---------+---------+
|  value  |  next   | ----> nút tiếp theo
+---------+---------+
~~~

Để xóa một nút khỏi chuỗi, ta phải thay liên kết của nút đứng trước nó. Nếu danh sách đang là:

~~~text
head
 |
 v
[A] ---> [B] ---> [C] ---> null
          ^
      cần xóa
~~~

Ta phải thay `A.next` để trỏ đến `C`:

~~~text
head
 |
 v
[A] ----------------> [C] ---> null

          [B] (đã tách khỏi chuỗi)
~~~

Nếu iterator chỉ giữ nút `B` vừa trả về mà không biết nút đứng trước, nó không thể cập nhật liên kết từ `A` trong thời gian hằng số. Nó phải quay lại từ `head` để tìm nút trước `B`, làm thao tác xóa tốn O(n).

Vì vậy, khi tự cài đặt iterator cho danh sách liên kết đơn và muốn hỗ trợ `remove()` hiệu quả, ta cần lưu thêm tham chiếu đến nút trước. Trạng thái này thuộc về từng iterator, không phải một con trỏ duyệt dùng chung của collection.

## Phân biệt các tham chiếu trong iterator

Một thiết kế dễ hiểu cần phân biệt bốn tham chiếu:

| Tên trạng thái | Ý nghĩa |
|---|---|
| `nextNode` | Nút mà lần gọi `next()` tiếp theo sẽ trả về. |
| `nextPrev` | Nút đứng ngay trước `nextNode`; bằng `null` nếu `nextNode` đang là nút đầu. |
| `lastReturned` | Nút được trả về bởi lần gọi `next()` thành công gần nhất. |
| `lastReturnedPrev` | Nút đứng ngay trước `lastReturned` tại thời điểm nút đó được trả về. |

Hai cặp tham chiếu này có nhiệm vụ khác nhau:

- `nextNode` và `nextPrev` mô tả vị trí sắp duyệt.
- `lastReturned` và `lastReturnedPrev` mô tả phần tử mà `remove()` được phép xóa.

Sau một lần `next()` thành công, `lastReturned` chính là nút vừa được trả về. `nextNode` chuyển sang nút kế tiếp, còn `nextPrev` trở thành nút vừa trả về. Trước khi thay đổi các tham chiếu đó, iterator phải lưu `nextPrev` cũ vào `lastReturnedPrev`.

## Theo dõi trạng thái qua một lượt duyệt

Giả sử danh sách ban đầu có ba nút A, B và C:

~~~text
head
 |
 v
[A] ---> [B] ---> [C] ---> null
~~~

Khi iterator vừa được tạo:

| Trạng thái | Giá trị |
|---|---|
| nextNode | A |
| nextPrev | null |
| lastReturned | null |
| lastReturnedPrev | null |

Chưa có phần tử nào được trả về nên chưa có nút hợp lệ để xóa.

### Sau next() lần thứ nhất

Iterator trả về A. Trước khi tiến sang B, nó ghi nhận nút đứng trước A là `null`.

~~~text
head
 |
 v
[A] ---> [B] ---> [C] ---> null
 ^       ^
 |       |
last     nextNode
Returned
~~~

| Trạng thái | Giá trị |
|---|---|
| nextNode | B |
| nextPrev | A |
| lastReturned | A |
| lastReturnedPrev | null |

Nếu gọi `remove()` ngay bây giờ, A là nút đầu. Iterator cập nhật `head = A.next` để B trở thành nút đầu mới.

### Sau next() lần thứ hai

Iterator trả về B. Nút đứng trước B là A, vì vậy nó lưu A trong `lastReturnedPrev`.

~~~text
head
 |
 v
[A] ---> [B] ---> [C] ---> null
          ^       ^
          |       |
      lastReturned nextNode
~~~

| Trạng thái | Giá trị |
|---|---|
| nextNode | C |
| nextPrev | B |
| lastReturned | B |
| lastReturnedPrev | A |

Nếu gọi `remove()`, iterator dùng A để bỏ qua B: `A.next = C`. Sau khi xóa, `nextPrev` phải quay lại A vì A giờ là nút đứng trước C.

~~~text
head
 |
 v
[A] ----------------> [C] ---> null
          [B] (đã xóa)
~~~

### Sau next() lần thứ ba

Iterator trả về C. Khi đó `lastReturnedPrev` là A nếu B đã bị xóa, hoặc B nếu chưa xóa. Nếu xóa C, iterator phải cập nhật `tail` về nút đứng trước C.

Trường hợp này cho thấy `lastReturnedPrev` không thể được suy ra từ `lastReturned.next`. Nó phải là tham chiếu được ghi nhận đúng thời điểm nút được trả về.

## Cài đặt danh sách liên kết đơn và iterator

Ví dụ sau xây dựng `LinkedSequence<E>` với các thao tác thêm cuối danh sách và duyệt. Lớp `Node<E>` và iterator cụ thể đều là chi tiết private. Mã khách chỉ nhận `Iterator<E>` và các giá trị kiểu E.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class LinkedSequence<E> implements Iterable<E> {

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
        private Node<E> nextPrev;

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

            Node<E> returned = nextNode;

            lastReturnedPrev = nextPrev;
            lastReturned = returned;

            nextNode = returned.next;
            nextPrev = returned;

            return returned.value;
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned == null) {
                throw new IllegalStateException(
                    "Cần gọi next() thành công trước khi remove()"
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

            // Nút kế tiếp giờ đứng sau lastReturnedPrev.
            nextPrev = lastReturnedPrev;

            // Tách nút đã xóa khỏi chuỗi.
            lastReturned.next = null;

            // Vô hiệu hóa remove() cho đến lần next() kế tiếp.
            lastReturned = null;
            lastReturnedPrev = null;

            expectedModCount = modCount;
        }
    }
}
~~~

### Vì sao cần từng bước trong next()?

Phần cốt lõi của `next()` là:

~~~java
Node<E> returned = nextNode;

lastReturnedPrev = nextPrev;
lastReturned = returned;

nextNode = returned.next;
nextPrev = returned;

return returned.value;
~~~

Thứ tự này bảo đảm:

1. `returned` giữ nút sắp trả về trước khi thay đổi con trỏ.
2. `lastReturnedPrev` ghi lại nút trước nút được trả về.
3. `lastReturned` ghi lại chính nút vừa được trả về.
4. `nextNode` tiến đến nút tiếp theo.
5. `nextPrev` trở thành nút vừa trả về, vì nó hiện đứng trước `nextNode`.

Nếu gán `nextPrev = returned` trước khi lưu `lastReturnedPrev`, iterator sẽ mất tham chiếu tới nút đứng trước phần tử vừa trả về. Khi đó, `remove()` có thể nối sai nút hoặc phải duyệt lại từ đầu.

### Vì sao remove() phải điều chỉnh nextPrev?

Giả sử iterator vừa trả về B trong chuỗi A → B → C:

- `lastReturnedPrev = A`
- `lastReturned = B`
- `nextNode = C`
- `nextPrev = B`

Khi xóa B, iterator đặt `A.next = C`. Nút đứng trước C bây giờ là A, không còn là B. Vì thế phải cập nhật:

~~~java
nextPrev = lastReturnedPrev;
~~~

Nếu quên bước này, lần gọi `next()` tiếp theo có thể ghi `lastReturnedPrev = B` dù B đã bị tách khỏi danh sách. Lần `remove()` tiếp theo sẽ thao tác trên một nút không còn thuộc collection và có thể làm hỏng liên kết.

## Xóa đầu, giữa và cuối danh sách

Cùng một thuật toán có thể xử lý cả ba vị trí, nhưng điều kiện cập nhật `head` và `tail` khác nhau.

| Vị trí nút vừa trả về | Điều kiện | Thay đổi liên kết |
|---|---|---|
| Đầu danh sách | `lastReturnedPrev == null` | `head = lastReturned.next` |
| Ở giữa | Có nút trước và `lastReturned != tail` | `lastReturnedPrev.next = lastReturned.next` |
| Cuối danh sách | `lastReturned == tail` | `tail = lastReturnedPrev` |
| Nút duy nhất | Nút vừa trả về đồng thời là head và tail | Cả `head` và `tail` trở thành `null` |

Sau mỗi lần xóa hợp lệ:

- `size` giảm đúng một.
- `modCount` tăng để các iterator khác nhận biết collection đã thay đổi.
- `nextNode` vẫn chỉ tới phần tử tiếp theo chưa được trả về.
- `nextPrev` trở thành nút đứng trước `nextNode` sau khi liên kết đã được nối lại.
- `lastReturned` và `lastReturnedPrev` được đặt lại để không thể xóa lặp.

Ví dụ xóa nút đầu:

~~~text
Trước:
head
 |
 v
[A] ---> [B] ---> [C] ---> null

Iterator đã trả về A:
lastReturned = A
lastReturnedPrev = null
nextNode = B

Sau remove():
head
 |
 v
[B] ---> [C] ---> null
~~~

Ví dụ xóa nút cuối:

~~~text
Trước:
head
 |
 v
[A] ---> [B] ---> [C] ---> null

Iterator đã trả về C:
lastReturned = C
lastReturnedPrev = B
nextNode = null

Sau remove():
head
 |
 v
[A] ---> [B] ---> null
        ^
       tail
~~~

Nếu danh sách chỉ có một nút, `lastReturnedPrev` là `null` và `lastReturned` cũng là `tail`. Hai điều kiện cập nhật làm cho cả `head` và `tail` trở thành `null`, còn `size` về 0.

## Hợp đồng remove() và trạng thái hợp lệ

Theo hợp đồng của `Iterator<E>`, `remove()` xóa phần tử cuối cùng được trả về bởi lần gọi `next()` thành công gần nhất, nếu iterator hỗ trợ xóa.

Các quy tắc cần tuân thủ:

- Gọi `remove()` trước lần `next()` thành công đầu tiên phải ném `IllegalStateException`.
- Sau một lần `next()` thành công, có thể gọi `remove()` một lần.
- Gọi `remove()` lần thứ hai mà chưa có lần `next()` mới phải ném `IllegalStateException`.
- Nếu iterator không hỗ trợ xóa, nó có thể ném `UnsupportedOperationException`.
- Sau khi xóa bằng iterator, trạng thái iterator phải tiếp tục hợp lệ và lượt duyệt không được bỏ qua nút kế tiếp.

Ví dụ:

~~~java
Iterator<String> iterator = sequence.iterator();

iterator.remove(); // IllegalStateException

String first = iterator.next();
iterator.remove(); // Hợp lệ nếu iterator hỗ trợ remove()

iterator.remove(); // IllegalStateException
~~~

Trong ví dụ LinkedSequence, iterator hỗ trợ xóa nên nó cập nhật cả liên kết lẫn trạng thái duyệt. Một collection chỉ đọc có thể chủ động ném `UnsupportedOperationException`; điều quan trọng là hành vi đó phải nhất quán với hợp đồng API.

## Thay đổi collection ngoài iterator

Iterator của ví dụ ghi nhận `expectedModCount` khi được tạo. Mỗi thao tác thêm hoặc xóa cấu trúc qua collection làm `modCount` tăng. Nếu một mã khác sửa danh sách trong khi iterator đang hoạt động, lần gọi `hasNext()`, `next()` hoặc `remove()` tiếp theo có thể phát hiện sai khác và ném `ConcurrentModificationException`.

~~~java
LinkedSequence<String> sequence = new LinkedSequence<>();
sequence.addLast("A");
sequence.addLast("B");

Iterator<String> iterator = sequence.iterator();

sequence.addLast("C");

iterator.next(); // ConcurrentModificationException
~~~

Cơ chế fail-fast là best-effort. Nó giúp phát hiện một số lỗi lập trình nhưng không bảo đảm phát hiện mọi thay đổi đồng thời, không phải cơ chế đồng bộ và không làm collection an toàn cho đa luồng.

Nếu cần nhiều luồng truy cập cùng danh sách, hãy chọn chính sách phù hợp với yêu cầu nhất quán: đồng bộ hóa truy cập, snapshot, hoặc một collection đồng thời có iterator được thiết kế cho cập nhật đồng thời. Không được dựa vào `modCount` không đồng bộ để điều phối các luồng.

## Vì sao không thể chỉ lưu lastReturned?

Nếu iterator chỉ có:

~~~java
private Node<E> lastReturned;
~~~

thì nó biết nút cần xóa nhưng không biết nút nào cần nối lại. Trong danh sách liên kết đơn, mỗi nút chỉ có tham chiếu next, không có tham chiếu prev.

Có hai cách tiếp cận:

1. **Duyệt lại từ head:** tìm nút có next bằng lastReturned rồi nối bỏ qua nút đó. Cách này không cần lưu nút trước nhưng mỗi lần remove() có thể tốn O(n).
2. **Lưu nút trước trong iterator:** ghi lại lastReturnedPrev khi next() trả phần tử. Khi remove(), nối lại ngay bằng tham chiếu đã lưu, nên thao tác xóa là O(1).

Cách thứ hai cần thêm một số tham chiếu cố định cho mỗi iterator, tức O(1) bộ nhớ phụ. Đây là lựa chọn phù hợp khi collection muốn hỗ trợ xóa qua iterator với chi phí ổn định.

Nếu cấu trúc là danh sách liên kết đôi, mỗi nút có thêm prev. Khi đó iterator có thể dùng liên kết ngược để tìm nút trước. Tuy nhiên, danh sách liên kết đơn thường tiết kiệm bộ nhớ cho mỗi nút; việc giữ predecessor trong iterator là một cách cân bằng giữa chi phí lưu trữ và chi phí duyệt.

## Kiểm thử các chuyển trạng thái quan trọng

Chỉ kiểm tra thứ tự phần tử đầu ra là chưa đủ. Iterator của danh sách liên kết đơn cần được kiểm tra cả trạng thái nút trước, liên kết sau khi xóa, head, tail và size.

Ví dụ JUnit 5 sau kiểm tra hành vi qua API công khai:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class LinkedSequenceTest {

    private List<String> values(LinkedSequence<String> sequence) {
        List<String> result = new ArrayList<>();
        for (String value : sequence) {
            result.add(value);
        }
        return result;
    }

    @Test
    void iteratorReturnsElementsInOrder() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");
        sequence.addLast("C");

        Iterator<String> iterator = sequence.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeHeadKeepsTheFollowingNode() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");
        sequence.addLast("C");

        Iterator<String> iterator = sequence.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(List.of("B", "C"), values(sequence));
        assertEquals(2, sequence.size());
    }

    @Test
    void removeMiddleReconnectsPreviousToNext() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");
        sequence.addLast("C");

        Iterator<String> iterator = sequence.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(List.of("A", "C"), values(sequence));
    }

    @Test
    void removeTailUpdatesTailForLaterAppend() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");

        Iterator<String> iterator = sequence.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        sequence.addLast("C");

        assertEquals(List.of("A", "C"), values(sequence));
    }

    @Test
    void removeOnlyNodeMakesSequenceEmpty() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");

        Iterator<String> iterator = sequence.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertTrue(sequence.isEmpty());
        assertEquals(0, sequence.size());
        assertFalse(sequence.iterator().hasNext());
    }

    @Test
    void removeRequiresANewSuccessfulNext() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");

        Iterator<String> iterator = sequence.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void iteratorDetectsExternalStructuralChange() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");

        Iterator<String> iterator = sequence.iterator();
        sequence.addLast("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void twoIteratorsHaveIndependentPositions() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");

        Iterator<String> first = sequence.iterator();
        Iterator<String> second = sequence.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());
        assertEquals("A", second.next());
    }
}
~~~

Các trường hợp trên xác minh:

1. Duyệt theo đúng thứ tự liên kết.
2. Xóa nút đầu mà không làm mất phần còn lại.
3. Xóa nút giữa và nối predecessor tới successor.
4. Xóa nút cuối, cập nhật tail để lần thêm sau vẫn đúng.
5. Xóa nút duy nhất làm collection trở về trạng thái rỗng.
6. Không thể xóa khi chưa có lần next() thành công mới.
7. Phát hiện thay đổi cấu trúc ngoài iterator theo chính sách fail-fast của ví dụ.
8. Hai iterator không chia sẻ trạng thái vị trí.

Khi kiểm thử thêm, hãy chú ý gọi hasNext() nhiều lần trước next(), duyệt danh sách rỗng, danh sách có một phần tử null, và xóa liên tiếp nhiều nút bằng cùng iterator. Với phần tử null, iterator phải trả null như một giá trị hợp lệ; chỉ khi nextNode bằng null mới có nghĩa là đã hết nút.

## Quy trình rà soát khi tự cài đặt

Trước khi hoàn thành iterator cho danh sách liên kết đơn, hãy lần lượt xác nhận:

1. `nextNode` luôn trỏ tới nút sẽ được trả về tiếp theo.
2. `nextPrev` luôn là predecessor của `nextNode`, hoặc null nếu nextNode là head.
3. `lastReturned` chỉ được gán sau một lần next() thành công.
4. `lastReturnedPrev` được chụp từ nextPrev trước khi nextPrev tiến lên.
5. remove() nối lại liên kết qua lastReturnedPrev, không làm lộ Node ra ngoài.
6. Khi xóa head hoặc tail, các tham chiếu head và tail được cập nhật chính xác.
7. Sau khi xóa, nextPrev được đặt lại thành lastReturnedPrev.
8. lastReturned và lastReturnedPrev bị vô hiệu hóa để ngăn xóa lặp.
9. size, modCount và expectedModCount được cập nhật đúng theo chính sách đã chọn.
10. Mỗi iterator mới có trạng thái độc lập.

Một iterator tốt cho danh sách liên kết đơn cần biết cả nút sắp trả về và nút đứng trước nút đó. Khi hai tham chiếu được cập nhật theo đúng thứ tự, iterator có thể duyệt tuần tự và xóa phần tử vừa trả về mà không để lộ cấu trúc Node hoặc phải tìm lại predecessor từ đầu.

