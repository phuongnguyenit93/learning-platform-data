# Thiết kế con trỏ cho danh sách liên kết đôi

Khi cài đặt Iterator cho danh sách liên kết đôi, con trỏ duyệt cần di chuyển qua các node bằng liên kết next và prev. Khác với mảng, danh sách liên kết không cần dùng chỉ số để tìm phần tử kế tiếp. Một iterator có thể giữ tham chiếu đến node mà next() sẽ trả về, đồng thời dùng liên kết ngược để hỗ trợ previous().

Với ListIterator, cách dễ hiểu nhất là xem cursor như một **khe nằm giữa hai node**. Con trỏ next trỏ đến node nằm bên phải khe đó; node nằm bên trái được tìm bằng next.prev. Khi gọi next(), khe dịch qua phải một node. Khi gọi previous(), khe dịch qua trái một node.

Mô hình này làm rõ trạng thái của iterator khi duyệt hai chiều, thêm phần tử tại vị trí con trỏ hoặc xóa phần tử vừa trả về. Nó cũng tránh phải cập nhật đồng thời hai con trỏ độc lập cho cả hai phía: một tham chiếu next cùng các liên kết prev/next của node đã đủ để xác định khe hiện tại.

## Node và hai liên kết

Mỗi node của danh sách liên kết đôi chứa ba thành phần:

- **item**: giá trị được lưu.
- **next**: tham chiếu đến node kế tiếp.
- **prev**: tham chiếu đến node đứng trước.

Nếu danh sách có các phần tử A, B, C, liên kết có dạng:

~~~text
header <-> A <-> B <-> C <-> trailer
~~~

Trong ví dụ này, header và trailer là hai node canh gác (sentinel). Chúng không chứa phần tử nghiệp vụ. header.next trỏ đến node đầu tiên, trailer.prev trỏ đến node cuối cùng. Với danh sách rỗng:

~~~text
header <-> trailer
~~~

Sentinel giúp giảm các nhánh xử lý đặc biệt ở đầu và cuối danh sách. Khi chèn trước node đầu, node đứng trước luôn là header. Khi chèn sau node cuối, node đứng sau luôn là trailer. Mã liên kết node có thể dùng cùng một thuật toán cho cả đầu, giữa và cuối danh sách.

Một bất biến quan trọng là mọi liên kết hai chiều phải nhất quán:

- Nếu x.next là y thì y.prev phải là x.
- Nếu x.prev là y thì y.next phải là x.
- header.prev và trailer.next không được dùng để duyệt qua phần tử; header.next và trailer.prev xác định hai đầu danh sách.
- Với danh sách rỗng, header.next == trailer và trailer.prev == header.

Nếu một thao tác chỉ cập nhật next mà quên cập nhật prev, duyệt xuôi có thể vẫn chạy nhưng duyệt ngược sẽ hỏng. Vì vậy, mọi thao tác chèn và xóa cần cập nhật cả hai phía của liên kết.

## Cursor là khe giữa hai node

Giả sử danh sách chứa A, B, C. Khi tạo ListIterator ở vị trí 1, cursor nằm giữa A và B:

~~~text
A <-> B <-> C
     ^
     cursor
~~~

Trong mô hình này, node mà next() sẽ trả về là B. Node mà previous() sẽ trả về là A. Ta có thể mô tả cursor bằng một tham chiếu duy nhất:

- **next** là node ngay sau cursor.
- **next.prev** là node ngay trước cursor.

Khi gọi next(), iterator trả về node next rồi chuyển next sang next.next. Khi gọi previous(), iterator lấy node next.prev, trả node đó và chuyển next về node vừa trả. Như vậy, next luôn chỉ phần tử mà lần gọi next() tiếp theo sẽ trả về.

Ví dụ với A, B, C:

| Thao tác | Node được trả về | Node next sau thao tác | Vị trí cursor |
|---|---|---|---|
| Tạo iterator ở vị trí 0 | Chưa có | A | Trước A |
| next() | A | B | Giữa A và B |
| next() | B | C | Giữa B và C |
| previous() | B | B | Giữa A và B |
| next() | B | C | Giữa B và C |

Điểm dễ nhầm là sau previous(), node vừa trả về cũng trở thành node next. Điều này đúng vì cursor đã dịch sang trái qua node đó: nếu gọi next() ngay, iterator phải trả lại chính node vừa được previous() trả về.

## Cần lastReturned để thực hiện remove()

Tham chiếu next biểu diễn vị trí tiếp theo, nhưng không nhất thiết là node mà iterator vừa trả về. Do đó, để hỗ trợ remove(), iterator cần thêm **lastReturned**:

- next: node sẽ được next() trả về tiếp theo.
- lastReturned: node được trả về thành công gần nhất bởi next() hoặc previous().

Khi iterator vừa được tạo, lastReturned bằng null vì chưa có phần tử nào đủ điều kiện để xóa hoặc thay thế. Sau một lần next() hay previous() thành công, lastReturned trỏ đến node vừa trả về. Nếu gọi remove() hoặc add(), lastReturned được đặt lại null để ngăn thao tác set/remove không hợp lệ trước lần di chuyển tiếp theo.

Đối với ListIterator, remove() phải xóa phần tử được trả về gần nhất bất kể nó được lấy bằng next() hay previous(). Cách điều chỉnh con trỏ phụ thuộc vào hướng di chuyển cuối cùng:

- **Lần di chuyển gần nhất là next():** sau next(), con trỏ next đã chuyển sang node kế tiếp. Xóa lastReturned không làm thay đổi tham chiếu next, nhưng chỉ số cursor giảm một nếu iterator có theo dõi chỉ số.
- **Lần di chuyển gần nhất là previous():** sau previous(), next đang trỏ chính lastReturned. Trước khi xóa node đó, phải chuyển next sang lastReturned.next để khe vẫn nằm đúng chỗ sau khi node bị gỡ.

Trong danh sách liên kết, không cần dịch chuyển các node còn lại như với mảng. Chỉ cần nối node trước với node sau, rồi tách node bị xóa khỏi danh sách. Tuy vậy, phải điều chỉnh next đúng theo hướng di chuyển để lần next()/previous() tiếp theo không bỏ sót hoặc lặp phần tử.

## Cập nhật liên kết khi chèn và xóa

Giả sử cần chèn node X vào giữa A và B. Trước thao tác:

~~~text
A <-> B
~~~

Sau thao tác:

~~~text
A <-> X <-> B
~~~

Ta cần cập nhật bốn tham chiếu: X.prev = A, X.next = B, A.next = X và B.prev = X. Nếu chỉ cập nhật hai tham chiếu của X mà không nối lại A và B, danh sách sẽ bị đứt.

Khi xóa X, thực hiện ngược lại: A.next = B và B.prev = A. Sau đó có thể đặt X.prev và X.next về null để node đã bị gỡ không còn giữ tham chiếu đến các node trong danh sách. Nếu node bị xóa là lastReturned, iterator phải đặt lastReturned về null.

Với sentinel, thuật toán chèn tổng quát là **chèn trước một node successor**:

1. predecessor = successor.prev.
2. Tạo node mới với prev = predecessor và next = successor.
3. predecessor.next trỏ đến node mới.
4. successor.prev trỏ đến node mới.

Thuật toán xóa một node không phải sentinel:

1. predecessor = node.prev và successor = node.next.
2. predecessor.next trỏ đến successor.
3. successor.prev trỏ đến predecessor.
4. Giảm size, tăng modCount và giải phóng các tham chiếu trong node đã gỡ.

Các thao tác này có chi phí O(1) khi đã có tham chiếu đến node cần chèn hoặc xóa. Tìm node theo chỉ số vẫn cần đi qua các liên kết, với chi phí O(min(i, n - i)) nếu bắt đầu từ đầu hoặc cuối gần hơn.

## Ví dụ: danh sách liên kết đôi với ListIterator

Lớp dưới đây triển khai một danh sách liên kết đôi tối giản. Hai sentinel header và trailer luôn tồn tại; ListIterator giữ node next, node lastReturned và chỉ số cursor để hỗ trợ nextIndex()/previousIndex().

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.ListIterator;
import java.util.NoSuchElementException;

public final class DoublyLinkedList<E> implements Iterable<E> {
    private static final class Node<E> {
        E item;
        Node<E> prev;
        Node<E> next;

        Node(E item) {
            this.item = item;
        }
    }

    private final Node<E> header = new Node<>(null);
    private final Node<E> trailer = new Node<>(null);
    private int size;
    private int modCount;

    public DoublyLinkedList() {
        header.next = trailer;
        trailer.prev = header;
    }

    public int size() {
        return size;
    }

    public void add(E element) {
        linkBefore(element, trailer);
    }

    private void linkBefore(E element, Node<E> successor) {
        Node<E> predecessor = successor.prev;
        Node<E> node = new Node<>(element);

        node.prev = predecessor;
        node.next = successor;
        predecessor.next = node;
        successor.prev = node;

        size++;
        modCount++;
    }

    private E unlink(Node<E> node) {
        Node<E> predecessor = node.prev;
        Node<E> successor = node.next;

        predecessor.next = successor;
        successor.prev = predecessor;

        E element = node.item;
        node.item = null;
        node.prev = null;
        node.next = null;

        size--;
        modCount++;
        return element;
    }

    private Node<E> nodeAt(int index) {
        if (index < (size >> 1)) {
            Node<E> node = header.next;
            for (int i = 0; i < index; i++) {
                node = node.next;
            }
            return node;
        }

        Node<E> node = trailer;
        for (int i = size; i > index; i--) {
            node = node.prev;
        }
        return node;
    }

    private void checkPositionIndex(int index) {
        if (index < 0 || index > size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }
    }

    public ListIterator<E> listIterator(int index) {
        checkPositionIndex(index);
        Node<E> next = index == size ? trailer : nodeAt(index);
        return new ListItr(next, index);
    }

    public ListIterator<E> listIterator() {
        return listIterator(0);
    }

    @Override
    public Iterator<E> iterator() {
        return listIterator(0);
    }

    private final class ListItr implements ListIterator<E> {
        private Node<E> next;
        private Node<E> lastReturned;
        private int nextIndex;
        private int expectedModCount = modCount;
        private boolean lastMoveWasNext;

        ListItr(Node<E> next, int index) {
            this.next = next;
            this.nextIndex = index;
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return next != trailer;
        }

        @Override
        public E next() {
            checkForComodification();
            if (next == trailer) {
                throw new NoSuchElementException();
            }

            lastReturned = next;
            next = next.next;
            nextIndex++;
            lastMoveWasNext = true;
            return lastReturned.item;
        }

        @Override
        public boolean hasPrevious() {
            checkForComodification();
            return next.prev != header;
        }

        @Override
        public E previous() {
            checkForComodification();
            Node<E> previous = next.prev;
            if (previous == header) {
                throw new NoSuchElementException();
            }

            next = previous;
            lastReturned = previous;
            nextIndex--;
            lastMoveWasNext = false;
            return previous.item;
        }

        @Override
        public int nextIndex() {
            checkForComodification();
            return nextIndex;
        }

        @Override
        public int previousIndex() {
            checkForComodification();
            return nextIndex - 1;
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned == null) {
                throw new IllegalStateException();
            }

            if (lastMoveWasNext) {
                nextIndex--;
            } else {
                next = next.next;
            }

            DoublyLinkedList.this.unlink(lastReturned);
            lastReturned = null;
            expectedModCount = modCount;
        }

        @Override
        public void set(E element) {
            checkForComodification();
            if (lastReturned == null) {
                throw new IllegalStateException();
            }

            lastReturned.item = element;
        }

        @Override
        public void add(E element) {
            checkForComodification();
            linkBefore(element, next);
            nextIndex++;
            lastReturned = null;
            expectedModCount = modCount;
        }

        private void checkForComodification() {
            if (modCount != expectedModCount) {
                throw new ConcurrentModificationException();
            }
        }
    }
}
~~~

Trong ListItr, **next** là node nằm ngay bên phải cursor. Khi next() trả node đó, tham chiếu next tiến sang node kế tiếp. Khi previous() trả node bên trái cursor, next được chuyển về node vừa trả. Nhờ vậy, cursor luôn được biểu diễn bằng một khe giữa hai node, kể cả khi đang ở đầu hoặc cuối danh sách.

lastReturned giữ node vừa được trả về để set() và remove() biết thao tác lên phần tử nào. Biến lastMoveWasNext ghi nhận hướng di chuyển cuối cùng, vì remove() cần biết có phải điều chỉnh next hay nextIndex sau khi xóa.

Khi remove() sau next(), next đã là successor nên chỉ cần giảm nextIndex trước khi unlink node cũ. Khi remove() sau previous(), next chính là node bị xóa; cần chuyển next sang next.next trước khi unlink. Trong cả hai trường hợp, lastReturned được xóa trạng thái để không thể xóa hoặc set lặp lại nếu chưa có lần next()/previous() mới.

add() chèn phần tử ngay trước node next hiện tại, tức tại vị trí cursor. Sau khi chèn, cursor dịch qua phải một vị trí nên nextIndex tăng. lastReturned bị đặt null theo hợp đồng ListIterator: không được gọi set() hoặc remove() dựa trên phần tử trả về trước thao tác add().

set() thay giá trị của node lastReturned mà không thay đổi cấu trúc liên kết, vì vậy không tăng modCount. Các thao tác add/remove làm thay đổi cấu trúc nên tăng modCount và iterator cập nhật expectedModCount sau thao tác hợp lệ do chính nó thực hiện.

## Theo dõi cursor qua các thao tác hai chiều

Giả sử danh sách ban đầu là A, B, C và iterator được tạo ở vị trí 1, tức giữa A và B:

| Thao tác | Giá trị trả về | next sau thao tác | nextIndex |
|---|---|---|---:|
| Khởi tạo ở vị trí 1 | — | B | 1 |
| next() | B | C | 2 |
| previous() | B | B | 1 |
| next() | B | C | 2 |
| remove() sau next() | — | C | 1 |
| previous() | A | A | 0 |

Sau khi next() trả B, cursor nằm giữa B và C. previous() trả B và đưa cursor về giữa A và B. next() tiếp theo trả lại B. Nếu xóa B sau lần next() này, cursor vẫn nằm trước C và nextIndex giảm về 1. Duyệt tiếp không bỏ qua C.

Với thao tác previous() rồi remove(), quy tắc khác ở vị trí con trỏ. Nếu cursor ban đầu nằm giữa B và C, previous() trả B và chuyển cursor về giữa A và B. Xóa B cần chuyển next sang C, nhưng nextIndex vẫn là 1 vì cursor vẫn nằm giữa A và C.

## Kiểm thử ranh giới và chuyển trạng thái

Kiểm thử cần xác nhận các thao tác xuôi/ngược, chèn/xóa tại cursor và các trạng thái không hợp lệ. Ví dụ với JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DoublyLinkedListTest {
    @Test
    void iteratorRongCoHaiBienDuyetDung() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        ListIterator<String> iterator = list.listIterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void nextVaPreviousDiQuaCungMotCursor() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");
        list.add("B");
        list.add("C");

        ListIterator<String> iterator = list.listIterator(1);

        assertEquals("B", iterator.next());
        assertEquals(2, iterator.nextIndex());
        assertEquals("B", iterator.previous());
        assertEquals(1, iterator.nextIndex());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeSauNextKhongBoQuaNodeKeTiep() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");
        list.add("B");
        list.add("C");

        ListIterator<String> iterator = list.listIterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(2, list.size());
    }

    @Test
    void removeSauPreviousDuyTriDungCursor() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");
        list.add("B");
        list.add("C");

        ListIterator<String> iterator = list.listIterator(2);
        assertEquals("B", iterator.previous());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(2, list.size());
    }

    @Test
    void addChenTaiCursorVaDichCursorSangPhai() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");
        list.add("C");

        ListIterator<String> iterator = list.listIterator(1);
        iterator.add("B");

        assertEquals(2, iterator.nextIndex());
        assertEquals("B", iterator.previous());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeKhongHopLeVaSetKhongHopLeNemIllegalStateException() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");

        ListIterator<String> iterator = list.listIterator();
        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(
            IllegalStateException.class,
            () -> iterator.set("X")
        );

        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void phatHienThayDoiCauTrucTuBenNgoai() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");

        ListIterator<String> iterator = list.listIterator();
        list.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

Các kiểm thử quan trọng nhất là hai trường hợp remove() sau next() và sau previous(). Chúng xác nhận hướng di chuyển cuối cùng quyết định cách điều chỉnh cursor. Kiểm thử add() cũng xác nhận phần tử mới được chèn ngay tại khe và cursor dịch qua phải theo hợp đồng ListIterator.

Ngoài ra, cần kiểm tra danh sách rỗng, biên đầu/cuối, remove() hoặc set() trước khi có phần tử được trả về, xóa hai lần liên tiếp và sửa đổi cấu trúc ngoài iterator. Các kiểm thử này giúp phát hiện lỗi cập nhật một phía của liên kết hoặc lỗi khiến cursor trỏ vào sentinel sai.

## Chi phí và giới hạn

Khi đã có tham chiếu node, next(), previous(), add() và remove() đều có chi phí O(1). Việc tạo iterator tại một vị trí bất kỳ cần tìm node ban đầu; ví dụ trên đi từ đầu hoặc cuối gần vị trí đó nên chi phí O(min(i, n - i)). nextIndex và previousIndex là O(1) vì iterator giữ chỉ số cursor bên cạnh tham chiếu node.

modCount và expectedModCount giúp phát hiện một số thay đổi cấu trúc ngoài iterator. Cơ chế fail-fast chỉ mang tính best-effort, không phải cơ chế đồng bộ luồng và không bảo đảm an toàn khi nhiều luồng cùng truy cập. Nếu cần sử dụng đồng thời, phải thiết kế khóa hoặc chọn collection có chính sách đồng thời phù hợp.

Danh sách liên kết đôi phù hợp khi cần di chuyển hai chiều và thường xuyên chèn/xóa tại node đã biết. Nếu ứng dụng chủ yếu truy cập theo chỉ số, mảng động có thể có lợi thế về truy cập trực tiếp và tính cục bộ bộ nhớ. Việc chọn cấu trúc nên dựa trên thao tác chiếm ưu thế trong nghiệp vụ.

## Nguyên tắc cần nhớ

- Biểu diễn cursor như một khe giữa hai node; next trỏ node bên phải khe.
- Dùng sentinel để thống nhất thao tác ở đầu, giữa, cuối và danh sách rỗng.
- Giữ lastReturned riêng để biết node nào vừa được trả về.
- Sau next(), next tiến sang node kế tiếp; sau previous(), next quay về node vừa trả.
- remove() sau next() giữ nguyên next và giảm nextIndex; remove() sau previous() phải chuyển next sang successor.
- Chèn và xóa luôn cập nhật cả next lẫn prev của hai node lân cận.
- Cập nhật expectedModCount sau thay đổi cấu trúc hợp lệ do iterator thực hiện.

Một iterator cho danh sách liên kết đôi dễ kiểm soát khi cursor biểu diễn rõ vị trí giữa hai node và lastReturned giữ riêng node vừa trả về. Hai trạng thái này giúp các thao tác xuôi, ngược, chèn và xóa tuân theo cùng một hợp đồng mà không làm đứt liên kết của danh sách.
