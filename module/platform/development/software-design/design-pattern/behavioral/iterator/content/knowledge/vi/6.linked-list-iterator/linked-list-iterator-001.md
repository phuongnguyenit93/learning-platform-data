# Lưu tham chiếu nút tiếp theo thay cho chỉ số truy cập ngẫu nhiên

Danh sách liên kết lưu mỗi phần tử trong một nút (node), và mỗi nút giữ tham chiếu đến nút kế tiếp. Vì các phần tử không nằm liên tiếp trong bộ nhớ như mảng, iterator của danh sách liên kết không cần tăng một chỉ số để tìm phần tử tiếp theo. Nó chỉ cần giữ **tham chiếu đến nút sẽ được trả về ở lượt kế tiếp**.

Khi gọi `next()`, iterator lấy dữ liệu từ nút đang giữ rồi chuyển tham chiếu sang `node.next`. Thao tác này diễn ra trong thời gian hằng số, không phải đi từ đầu danh sách để tìm phần tử theo chỉ số. Đây là cách biểu diễn trạng thái duyệt tự nhiên của danh sách liên kết đơn.

Sau bài học này, bạn có thể:

- Giải thích vì sao iterator của danh sách liên kết nên giữ tham chiếu nút thay vì chỉ số.
- Cài đặt `Iterator<E>` cho danh sách liên kết đơn với `hasNext()` và `next()`.
- Duyệt tuần tự trong O(1) cho mỗi lần lấy phần tử.
- Cài đặt `remove()` bằng cách duy trì tham chiếu nút đứng trước nút vừa trả về.
- Phát hiện thay đổi cấu trúc ngoài iterator và kiểm thử các trường hợp biên.

## 1. Cấu trúc nút và đường đi của iterator

Trong danh sách liên kết đơn, mỗi nút chứa dữ liệu và tham chiếu đến nút kế tiếp. Danh sách giữ tham chiếu đến nút đầu (`head`), có thể giữ thêm nút cuối (`tail`) để thêm phần tử ở cuối trong O(1), cùng với số phần tử (`size`).

```text
head
  |
  v
+-------+    +-------+    +-------+
| A | o----->| B | o----->| C | o-----> null
+-------+    +-------+    +-------+
                                  ^
                                 tail
```

Iterator bắt đầu với `nextNode = head`. Mỗi lần gọi `next()`, nó trả dữ liệu của `nextNode`, sau đó cập nhật `nextNode = nextNode.next`.

```text
Ban đầu:        nextNode -> A -> B -> C -> null
next() trả A:              nextNode -> B -> C -> null
next() trả B:                         nextNode -> C -> null
next() trả C:                                    nextNode -> null
hasNext(): false
```

Không cần tìm nút thứ `i` từ đầu danh sách. Tham chiếu `nextNode` đã chỉ đúng nút kế tiếp. Vì vậy, `hasNext()` chỉ cần kiểm tra `nextNode != null`, còn `next()` lấy phần tử rồi chuyển tham chiếu sang nút sau.

## 2. Vì sao chỉ số không phù hợp với việc duyệt danh sách liên kết

Với mảng, phần tử tại chỉ số `i` có thể được truy cập trực tiếp. Với danh sách liên kết đơn, muốn lấy phần tử tại chỉ số `i`, chương trình phải đi từ `head` qua từng liên kết cho đến vị trí đó. Thao tác truy cập theo chỉ số vì vậy có chi phí O(n) trong trường hợp xấu nhất.

Nếu viết vòng lặp như sau và `get(i)` phải đi từ `head` mỗi lần, tổng chi phí có thể là O(n²):

```java
for (int i = 0; i < danhSach.size(); i++) {
    xuLy(danhSach.get(i));
}
```

Iterator giữ lại tham chiếu nút hiện tại nên chỉ đi qua mỗi liên kết một lần:

```java
for (String giaTri : danhSach) {
    xuLy(giaTri);
}
```

Với một lượt duyệt đầy đủ n phần tử, iterator có chi phí O(n) tổng thể và O(1) cho mỗi lần `next()`. Nó không làm cho truy cập ngẫu nhiên của danh sách liên kết trở thành O(1); nó loại bỏ nhu cầu truy cập ngẫu nhiên trong thuật toán duyệt tuần tự.

| Thao tác | Danh sách mảng | Danh sách liên kết đơn |
| --- | --- | --- |
| Lấy phần tử theo chỉ số | O(1) | O(n) |
| Đi tới phần tử kế tiếp khi đã có vị trí | O(1) bằng chỉ số tăng | O(1) bằng tham chiếu `next` |
| Duyệt toàn bộ bằng iterator | O(n) | O(n) |
| Bộ nhớ phụ của iterator đơn giản | Một chỉ số | Một tham chiếu nút |

## 3. Cài đặt danh sách liên kết đơn và iterator

Ví dụ dưới đây xây dựng `DanhSachLienKet<E>` có các thao tác thêm cuối, lấy theo chỉ số để minh họa chi phí tuyến tính, xóa toàn bộ và tạo iterator. Lớp iterator bên trong giữ tham chiếu đến nút kế tiếp. Nó cũng giữ thông tin cần thiết để hỗ trợ xóa nút vừa trả về và kiểm tra thay đổi cấu trúc ngoài iterator.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class DanhSachLienKet<E> implements Iterable<E> {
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

    public boolean isEmpty() {
        return size == 0;
    }

    public void addLast(E element) {
        Node<E> newNode = new Node<>(element);
        if (tail == null) {
            head = newNode;
        } else {
            tail.next = newNode;
        }
        tail = newNode;
        size++;
        modCount++;
    }

    public E get(int index) {
        checkElementIndex(index);
        Node<E> current = head;
        for (int i = 0; i < index; i++) {
            current = current.next;
        }
        return current.item;
    }

    public void clear() {
        head = null;
        tail = null;
        size = 0;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new Itr();
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("Index: " + index);
        }
    }

    private final class Itr implements Iterator<E> {
        private Node<E> nextNode = head;
        private Node<E> previousToNext;
        private Node<E> lastReturned;
        private Node<E> previousToLastReturned;
        private int expectedModCount = modCount;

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

            lastReturned = nextNode;
            previousToLastReturned = previousToNext;
            nextNode = nextNode.next;
            previousToNext = lastReturned;
            return lastReturned.item;
        }

        @Override
        public void remove() {
            if (lastReturned == null) {
                throw new IllegalStateException();
            }
            checkForComodification();

            if (previousToLastReturned == null) {
                head = lastReturned.next;
            } else {
                previousToLastReturned.next = lastReturned.next;
            }

            if (tail == lastReturned) {
                tail = previousToLastReturned;
            }

            lastReturned.next = null;
            size--;
            modCount++;
            previousToNext = previousToLastReturned;
            lastReturned = null;
            previousToLastReturned = null;
            expectedModCount = modCount;
        }

        private void checkForComodification() {
            if (modCount != expectedModCount) {
                throw new ConcurrentModificationException();
            }
        }
    }
}
```

Trong ví dụ, `nextNode` là tham chiếu trực tiếp đến nút sẽ được trả về ở lần gọi `next()` tiếp theo. Nó thay cho chỉ số và không phải đi tìm nút từ đầu danh sách. `hasNext()` kiểm tra xem tham chiếu này có khác `null` hay không.

Hai tham chiếu `previousToNext` và `previousToLastReturned` được dùng để hỗ trợ `remove()`. Danh sách liên kết đơn chỉ có liên kết đi tới, nên để bỏ một nút khỏi chuỗi cần cập nhật liên kết của nút đứng trước nó. Iterator ghi nhớ nút đứng trước phần tử vừa trả về để thực hiện thao tác đó trong O(1).

## 4. Theo dõi con trỏ và xóa phần tử vừa duyệt

Iterator có một số trạng thái phối hợp với nhau:

| Trường | Ý nghĩa |
| --- | --- |
| `nextNode` | Nút sẽ được trả về trong lần gọi `next()` kế tiếp |
| `previousToNext` | Nút đứng trước `nextNode`, nếu có |
| `lastReturned` | Nút được trả về trong lần gọi `next()` gần nhất |
| `previousToLastReturned` | Nút đứng trước `lastReturned`, nếu có |
| `expectedModCount` | Phiên bản cấu trúc mà iterator đang mong đợi |

Giả sử danh sách là `A -> B -> C`. Sau hai lần gọi `next()`, iterator đã trả về `A` rồi `B`; `nextNode` trỏ đến `C`, `lastReturned` trỏ đến `B` và `previousToLastReturned` trỏ đến `A`.

Khi gọi `remove()`, iterator nối `A.next` trực tiếp với `C`. Nó không cần tìm lại nút `A` vì đã giữ tham chiếu đó. Sau khi xóa, `previousToNext` phải trở lại `A`, bởi vì `A` hiện là nút đứng trước `nextNode` (`C`). Nếu không cập nhật tham chiếu này, lần xóa tiếp theo có thể làm hỏng chuỗi liên kết hoặc bỏ qua phần tử.

Quy tắc trạng thái của `remove()` giống hợp đồng `Iterator` trong Java:

- Chỉ được gọi sau một lần `next()`.
- Mỗi lần `next()` chỉ cho phép một lần `remove()` tương ứng.
- Gọi `remove()` trước `next()` hoặc gọi liên tiếp hai lần sẽ ném `IllegalStateException`.
- Sau khi xóa, `nextNode` vẫn trỏ đến phần tử kế tiếp chưa được trả về.

Trong ví dụ, xóa nút cuối còn cập nhật `tail` về nút đứng trước. Nếu xóa nút duy nhất, cả `head` và `tail` đều trở thành `null`. Những trường hợp này cần được kiểm thử vì lỗi cập nhật `head` hoặc `tail` có thể khiến lần thêm tiếp theo tạo ra danh sách không nhất quán.

## 5. Phát hiện thay đổi cấu trúc khi iterator đang hoạt động

Iterator giữ tham chiếu đến các nút của một cấu trúc liên kết. Nếu mã bên ngoài thêm nút hoặc xóa toàn bộ danh sách trong lúc iterator đang chạy, đường đi mà iterator dự kiến có thể không còn phù hợp.

Ví dụ dùng `modCount` để phát hiện thay đổi cấu trúc:

1. Danh sách tăng `modCount` sau mỗi thao tác cấu trúc như `addLast()` hoặc `clear()`.
2. Iterator ghi lại giá trị hiện tại vào `expectedModCount` khi được tạo.
3. Trước khi kiểm tra hoặc trả phần tử, iterator so sánh hai giá trị.
4. Nếu khác nhau, iterator ném `ConcurrentModificationException`.

Khi iterator tự xóa phần tử qua `remove()`, nó tăng `modCount` cùng với danh sách và cập nhật `expectedModCount`. Nhờ đó, thay đổi do chính iterator thực hiện không bị coi là thay đổi bên ngoài.

Fail-fast là cơ chế phát hiện lỗi theo hướng best-effort. Nó không phải khóa, không bảo đảm phát hiện mọi thay đổi và không làm danh sách an toàn khi nhiều luồng cùng truy cập. Nếu cần đọc và ghi đồng thời, ứng dụng phải dùng đồng bộ hóa hoặc một cấu trúc dữ liệu có chính sách đồng thời phù hợp.

Một iterator tham chiếu trực tiếp đến nút không đồng nghĩa với iterator snapshot. Trong ví dụ này, iterator fail-fast khi phát hiện thay đổi cấu trúc. Một thiết kế snapshot phải sao chép hoặc lưu một ảnh chụp dữ liệu riêng, với chi phí bộ nhớ và thời gian khác.

## 6. Sử dụng iterator và so sánh với truy cập theo chỉ số

Tạo danh sách và duyệt tuần tự:

```java
DanhSachLienKet<String> ten = new DanhSachLienKet<>();
ten.addLast("An");
ten.addLast("Binh");
ten.addLast("Chi");

for (String giaTri : ten) {
    System.out.println(giaTri);
}
```

Vòng `for-each` gọi `iterator()` để lấy một lượt duyệt, sau đó dùng giao thức `hasNext()` và `next()`. Mã khách hàng không cần biết mỗi phần tử nằm trong nút nào.

Có thể dùng `get(index)` nếu bài toán thực sự cần truy cập một vị trí. Tuy nhiên, với danh sách liên kết đơn, mỗi lần `get(index)` phải đi từ `head` đến vị trí đó. Lặp `get(i)` cho mọi chỉ số có thể tạo ra tổng chi phí bậc hai. Khi cần xử lý tất cả phần tử theo thứ tự, iterator là lựa chọn phù hợp hơn.

Mỗi lần gọi `iterator()` tạo một đối tượng `Itr` mới. Vì vậy, hai iterator có thể cùng duyệt danh sách ở các vị trí khác nhau:

```java
Iterator<String> a = ten.iterator();
Iterator<String> b = ten.iterator();

System.out.println(a.next()); // An
System.out.println(a.next()); // Binh
System.out.println(b.next()); // An
```

Con trỏ của `a` không làm thay đổi con trỏ của `b`. Đây là lý do trạng thái duyệt cần nằm trong đối tượng iterator, không đặt thành một trường `current` dùng chung trên danh sách.

## 7. Kiểm thử các trường hợp biên

Một bộ kiểm thử cần xác nhận thứ tự duyệt, trạng thái kết thúc, khả năng xóa và hành vi khi danh sách thay đổi. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DanhSachLienKetTest {
    @Test
    void duyetTheoThuTuLienKet() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");
        list.addLast("B");
        list.addLast("C");

        Iterator<String> iterator = list.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void haiIteratorCoTrangThaiDocLap() {
        DanhSachLienKet<Integer> list = new DanhSachLienKet<>();
        list.addLast(1);
        list.addLast(2);

        Iterator<Integer> a = list.iterator();
        Iterator<Integer> b = list.iterator();

        assertEquals(Integer.valueOf(1), a.next());
        assertEquals(Integer.valueOf(1), b.next());
        assertEquals(Integer.valueOf(2), a.next());
        assertEquals(Integer.valueOf(2), b.next());
    }

    @Test
    void removeNutGiuaKhongBoQuaNutKeTiep() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");
        list.addLast("B");
        list.addLast("C");

        Iterator<String> iterator = list.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);

        assertEquals("C", iterator.next());
        assertEquals(2, list.size());
        assertEquals("A", list.get(0));
        assertEquals("C", list.get(1));
    }

    @Test
    void removeNutDauVaNutCuoiCapNhatHeadTail() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");
        list.addLast("B");
        list.addLast("C");

        Iterator<String> iterator = list.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        iterator.remove();

        assertEquals(1, list.size());
        assertEquals("B", list.get(0));
        list.addLast("D");
        assertEquals("D", list.get(1));
    }

    @Test
    void removeNutDuyNhatLamRongDanhSach() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");

        Iterator<String> iterator = list.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertTrue(list.isEmpty());
        assertFalse(iterator.hasNext());
        list.addLast("B");
        assertEquals("B", list.get(0));
    }

    @Test
    void iteratorRongVaRemoveSaiTrangThai() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        Iterator<String> iterator = list.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void thayDoiDanhSachTuBenNgoaiBiPhatHien() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");
        Iterator<String> iterator = list.iterator();

        list.addLast("B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void phanTuNullVanDuocDuyet() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast(null);
        list.addLast("B");

        Iterator<String> iterator = list.iterator();
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
```

Ngoài các kiểm thử trong ví dụ, hãy kiểm tra danh sách chỉ có một nút, xóa nút duy nhất, gọi `remove()` hai lần liên tiếp, gọi `next()` sau khi đã cạn và tạo iterator mới sau `clear()`. Nếu có nhiều luồng đọc và ghi, kiểm thử phải dựa trên chính sách đồng bộ hoặc collection được chọn; không xem `ConcurrentModificationException` là cơ chế đồng bộ.

## 8. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng chỉ số rồi gọi `get(i)` trong vòng lặp | Có thể tạo tổng chi phí O(n²) | Duyệt bằng tham chiếu nút trong iterator |
| Iterator bắt đầu lại từ `head` ở mỗi lần `next()` | Lặp lại phần tử đầu hoặc duyệt rất chậm | Lưu `nextNode` và cập nhật sang `nextNode.next` |
| Dùng một con trỏ `current` chung trong danh sách | Các lượt duyệt ảnh hưởng lẫn nhau | Tạo trạng thái riêng trong mỗi iterator |
| Xóa nút mà không nối lại nút đứng trước | Chuỗi liên kết bị đứt | Ghi nhớ nút trước và cập nhật `previous.next` |
| Xóa nút cuối nhưng không cập nhật `tail` | Lần thêm cuối tiếp theo có thể nối sai | Đặt `tail` về nút đứng trước |
| Không điều chỉnh tham chiếu sau `remove()` | Lượt duyệt có thể bỏ qua nút kế tiếp | Đặt `previousToNext` về nút đứng trước nút vừa xóa |
| Coi fail-fast là thread-safe | Vẫn có thể xảy ra race condition | Dùng đồng bộ hóa hoặc cấu trúc đồng thời thích hợp |

Iterator của danh sách liên kết đơn hoạt động hiệu quả khi nó giữ tham chiếu trực tiếp đến nút kế tiếp. Tập hợp chịu trách nhiệm quản lý các nút và duy trì liên kết; iterator chịu trách nhiệm theo dõi đường đi của một lượt duyệt. Khi hai trách nhiệm này rõ ràng, việc duyệt tuần tự không cần truy cập ngẫu nhiên và mỗi lần tiến đến nút tiếp theo chỉ cần một lần theo liên kết.
