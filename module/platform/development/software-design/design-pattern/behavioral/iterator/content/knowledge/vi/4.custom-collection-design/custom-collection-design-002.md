# Tách thao tác quản lý tập hợp khỏi thao tác di chuyển con trỏ

Khi thiết kế một tập hợp tùy chỉnh, cần phân chia rõ hai trách nhiệm: **tập hợp quản lý dữ liệu và các thao tác trên dữ liệu**, còn **iterator quản lý vị trí của một lượt duyệt**. Tập hợp biết cách thêm, lấy, xóa và lưu trữ phần tử. Iterator biết phần tử kế tiếp nằm ở đâu trong lượt duyệt hiện tại và khi nào lượt duyệt kết thúc.

Sự phân chia này giúp mã sử dụng duyệt dữ liệu mà không phụ thuộc vào mảng, danh sách liên kết hay cấu trúc nội bộ khác. Nó cũng cho phép nhiều iterator hoạt động độc lập trên cùng một tập hợp, kể cả khi các vòng lặp lồng nhau.

Sau bài học này, bạn có thể:

- Xác định trách nhiệm của một lớp tập hợp tùy chỉnh và một iterator.
- Thiết kế tập hợp triển khai `Iterable<E>` và tạo iterator mới cho mỗi lượt duyệt.
- Đặt con trỏ duyệt trong iterator thay vì lưu một con trỏ dùng chung trong tập hợp.
- Cài đặt iterator cho tập hợp tự quản lý mảng và xử lý xóa qua `Iterator.remove()`.
- Chọn chính sách phù hợp khi tập hợp bị thay đổi trong lúc duyệt và kiểm thử các trường hợp biên.

## 1. Hai trách nhiệm khác nhau

Một tập hợp thường có các thao tác quản lý dữ liệu như thêm phần tử, truy cập theo vị trí, xóa phần tử, kiểm tra kích thước và duy trì các bất biến của cấu trúc lưu trữ. Iterator cung cấp cách đi qua các phần tử theo một thứ tự cụ thể.

| Thành phần | Trách nhiệm chính | Trạng thái thường sở hữu |
| --- | --- | --- |
| Tập hợp tùy chỉnh | Quản lý phần tử, cấp phát bộ nhớ, bảo đảm bất biến và cung cấp các thao tác nghiệp vụ | Mảng hoặc nút liên kết, số phần tử, thông tin thay đổi cấu trúc |
| Iterator | Di chuyển qua các phần tử và trả về phần tử kế tiếp theo thứ tự duyệt | Con trỏ hoặc chỉ số hiện tại, phần tử vừa trả về, phiên bản cấu trúc được ghi nhận |
| Mã khách hàng | Yêu cầu tập hợp tạo lượt duyệt và xử lý từng phần tử | Không cần biết cấu trúc lưu trữ bên trong |

Ví dụ, một `DanhSachTuTao<E>` có thể lưu phần tử trong mảng. Tập hợp chịu trách nhiệm mở rộng mảng khi cần, kiểm tra chỉ số và dịch chuyển phần tử khi xóa. Iterator chỉ cần giữ chỉ số phần tử kế tiếp. Nếu sau này thay mảng bằng danh sách liên kết, mã khách hàng vẫn có thể dùng `for-each` hoặc `Iterator<E>` như trước.

Đây là ý nghĩa thực tế của việc tách quản lý tập hợp khỏi di chuyển con trỏ: mỗi thành phần có thể thay đổi cách triển khai bên trong mà không bắt buộc kéo theo thay đổi ở thành phần còn lại.

## 2. Dùng `Iterable<E>` để tập hợp cung cấp lượt duyệt

Trong Java, `Iterable<E>` là giao diện cho một đối tượng có thể cung cấp iterator:

```java
public interface Iterable<E> {
    Iterator<E> iterator();
}
```

Tập hợp tùy chỉnh triển khai `Iterable<E>` và tạo một iterator khi được yêu cầu. `Iterator<E>` đại diện cho một lượt duyệt cụ thể, với các thao tác cơ bản:

- `hasNext()` kiểm tra còn phần tử để đọc hay không.
- `next()` trả phần tử tiếp theo và tiến trạng thái lượt duyệt.
- `remove()` có thể xóa phần tử vừa được trả về nếu iterator hỗ trợ thao tác này.

Điểm quan trọng là mỗi lần gọi `iterator()` nên tạo một đối tượng iterator mới với trạng thái duyệt riêng. Không đặt `cursor` duy nhất trên đối tượng tập hợp để mọi vòng lặp cùng sử dụng.

Ví dụ về vấn đề nếu tập hợp sở hữu một con trỏ dùng chung:

```java
// Thiết kế dễ gây lỗi: con trỏ thuộc về tập hợp.
class TapHopSai<E> {
    private int cursor;

    E next() {
        // Mọi nơi duyệt đều làm thay đổi cùng một cursor.
        return layPhanTu(cursor++);
    }

    // layPhanTu(...) và các thao tác khác được lược bỏ.
}
```

Nếu hai vòng lặp cùng dùng `TapHopSai`, vòng lặp bên trong có thể làm thay đổi vị trí mà vòng lặp bên ngoài đang sử dụng. Hai lượt duyệt không còn độc lập. Với iterator riêng, mỗi lượt có một con trỏ:

```text
Tập hợp: [ An ] [ Bình ] [ Chi ]
             ^
Iterator A: cursor = 0
Iterator B: cursor = 0

Iterator A.next() -> An       A.cursor = 1, B.cursor = 0
Iterator B.next() -> An       A.cursor = 1, B.cursor = 1
Iterator A.next() -> Bình     A.cursor = 2, B.cursor = 1
```

Hai iterator có thể duyệt cùng tập hợp theo tốc độ riêng. Mã khách hàng cũng có thể lồng vòng `for-each` mà không phải lưu hoặc khôi phục một con trỏ toàn cục.

## 3. Ví dụ: tập hợp tùy chỉnh lưu phần tử trong mảng

Ví dụ sau xây dựng một danh sách đơn giản có thể thêm, truy cập và xóa phần tử theo chỉ số. Tập hợp giữ mảng và số phần tử; iterator bên trong giữ con trỏ, phần tử được trả về gần nhất và phiên bản cấu trúc mà nó quan sát.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class DanhSachTuTao<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    public DanhSachTuTao() {
        this(8);
    }

    public DanhSachTuTao(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity không được âm");
        }
        elements = new Object[initialCapacity];
    }

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    @SuppressWarnings("unchecked")
    public E get(int index) {
        checkIndex(index);
        return (E) elements[index];
    }

    public E removeAt(int index) {
        checkIndex(index);
        E removed = get(index);

        int elementsToMove = size - index - 1;
        if (elementsToMove > 0) {
            System.arraycopy(
                elements, index + 1, elements, index, elementsToMove
            );
        }

        elements[--size] = null;
        modCount++;
        return removed;
    }

    @Override
    public Iterator<E> iterator() {
        return new Itr();
    }

    private void ensureCapacity(int requiredCapacity) {
        if (requiredCapacity <= elements.length) {
            return;
        }

        int doubledCapacity = elements.length == 0 ? 1 : elements.length * 2;
        int newCapacity = Math.max(requiredCapacity, doubledCapacity);
        elements = Arrays.copyOf(elements, newCapacity);
    }

    private void checkIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("Index: " + index);
        }
    }

    private final class Itr implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;
        private int expectedModCount = modCount;

        @Override
        public boolean hasNext() {
            return cursor < size;
        }

        @Override
        public E next() {
            checkForComodification();
            int index = cursor;
            if (index >= size) {
                throw new NoSuchElementException();
            }

            cursor = index + 1;
            lastReturned = index;
            return get(index);
        }

        @Override
        public void remove() {
            if (lastReturned < 0) {
                throw new IllegalStateException();
            }
            checkForComodification();

            DanhSachTuTao.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;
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

Trong ví dụ này, `elements`, `size`, `add()`, `get()` và `removeAt()` thuộc về tập hợp. Iterator không biết cách mở rộng mảng hoặc dịch chuyển các phần tử khi xóa; nó gọi lại thao tác `removeAt()` của tập hợp khi cần xóa phần tử vừa trả về.

Ngược lại, `cursor` và `lastReturned` thuộc về iterator. Chúng mô tả một lượt duyệt, không phải trạng thái chung của danh sách. Mỗi đối tượng `Itr` mới bắt đầu với `cursor = 0`, nên hai iterator trên cùng danh sách không làm thay đổi vị trí của nhau.

## 4. Vì sao iterator cần giữ phiên bản cấu trúc?

Một lượt duyệt dựa vào cấu trúc tập hợp tại thời điểm nó bắt đầu. Nếu mã bên ngoài thêm hoặc xóa phần tử trong khi iterator đang hoạt động, chỉ số `cursor` có thể không còn trỏ đến vị trí mong muốn. Một cách phát hiện tình huống này là dùng bộ đếm thay đổi cấu trúc:

- Tập hợp tăng `modCount` sau mỗi thao tác làm thay đổi cấu trúc, như `add()` hoặc `removeAt()`.
- Iterator ghi lại giá trị đó vào `expectedModCount` khi được tạo.
- Trước khi trả phần tử hoặc xóa phần tử, iterator so sánh hai giá trị.
- Nếu hai giá trị khác nhau, iterator ném `ConcurrentModificationException` để báo lượt duyệt đã bị ảnh hưởng bởi thay đổi bên ngoài.

Đây là cơ chế fail-fast. Nó giúp phát hiện một số lỗi sử dụng, nhưng không phải khóa đồng bộ và không làm cho tập hợp an toàn khi nhiều luồng cùng truy cập. Theo hợp đồng Java, fail-fast chỉ mang tính best-effort; chương trình không được dựa vào việc ngoại lệ chắc chắn xuất hiện trong mọi trường hợp sửa đổi.

Trong ví dụ, `hasNext()` chỉ so sánh `cursor` với `size`; `next()` và `remove()` mới kiểm tra `modCount`. Đây là lựa chọn triển khai tương tự iterator của một số collection chuẩn. Một iterator tùy chỉnh có thể kiểm tra ở `hasNext()` nữa nếu muốn phát hiện thay đổi sớm hơn, nhưng cần mô tả hành vi đó rõ ràng.

Nếu iterator tự xóa phần tử bằng `remove()`, nó cập nhật `expectedModCount` sau khi tập hợp hoàn thành thao tác. Nhờ vậy, iterator biết thay đổi vừa xảy ra là thay đổi do chính nó yêu cầu. Nó cũng đưa `cursor` lùi về chỉ số đã xóa vì các phần tử phía sau đã dịch sang trái. Nếu bỏ bước điều chỉnh này, iterator có thể bỏ qua phần tử vừa được chuyển vào vị trí đó.

## 5. Sử dụng tập hợp và các iterator độc lập

Tập hợp có thể được sử dụng thông qua API quản lý dữ liệu hoặc qua giao thức duyệt:

```java
DanhSachTuTao<String> ten = new DanhSachTuTao<>();
ten.add("An");
ten.add("Bình");
ten.add("Chi");

// Truy cập theo vị trí thông qua API của tập hợp.
System.out.println(ten.get(1)); // Bình

// Duyệt qua Iterable bằng for-each.
for (String giaTri : ten) {
    System.out.println(giaTri);
}

// Hai iterator giữ hai vị trí riêng.
Iterator<String> iteratorA = ten.iterator();
Iterator<String> iteratorB = ten.iterator();

System.out.println(iteratorA.next()); // An
System.out.println(iteratorA.next()); // Bình
System.out.println(iteratorB.next()); // An
```

Mỗi lần gọi `ten.iterator()` tạo một lượt duyệt mới từ đầu. `iteratorA` đã đi qua hai phần tử nhưng `iteratorB` vẫn bắt đầu ở phần tử đầu tiên. Điều này cho phép hai đoạn mã cùng duyệt một tập hợp mà không cần phối hợp con trỏ.

Iterator cũng có thể được dùng để xóa phần tử đang duyệt:

```java
Iterator<String> iterator = ten.iterator();

while (iterator.hasNext()) {
    String giaTri = iterator.next();
    if (giaTri.startsWith("B")) {
        iterator.remove();
    }
}
```

`remove()` chỉ xóa phần tử mà lần gọi `next()` gần nhất trả về. Gọi `remove()` trước lần `next()` đầu tiên hoặc gọi hai lần liên tiếp mà không có `next()` ở giữa sẽ ném `IllegalStateException`. Nếu tập hợp không muốn hỗ trợ xóa qua iterator, có thể để `remove()` ném `UnsupportedOperationException`; đây là thao tác tùy chọn của `Iterator`.

## 6. Những quyết định thiết kế cần thống nhất

Khi tạo một tập hợp tùy chỉnh, hãy quyết định và ghi lại các điểm sau:

| Câu hỏi thiết kế | Hướng xử lý |
| --- | --- |
| Ai sở hữu cấu trúc lưu trữ? | Tập hợp; không trả trực tiếp mảng hoặc nút nội bộ cho mã khách hàng |
| Ai sở hữu vị trí duyệt? | Mỗi iterator; không dùng một con trỏ chung trên tập hợp |
| Mỗi lần gọi `iterator()` có tạo lượt duyệt mới không? | Thông thường có; trạng thái của iterator mới bắt đầu độc lập |
| Thứ tự duyệt là gì? | Nêu rõ thứ tự theo chỉ số, thứ tự liên kết, thứ tự sắp xếp hoặc một quy tắc khác |
| Iterator có hỗ trợ `remove()` không? | Chỉ hỗ trợ khi có thể xác định chính xác phần tử vừa trả về và cập nhật trạng thái con trỏ |
| Tập hợp thay đổi khi đang duyệt thì sao? | Chọn chính sách fail-fast, snapshot hoặc chính sách khác và mô tả giới hạn |
| Có truy cập đồng thời không? | Dùng đồng bộ hóa hoặc cấu trúc đồng thời phù hợp; fail-fast không thay thế bảo vệ luồng |

Không nên để iterator phụ thuộc vào chi tiết lưu trữ bằng cách trả trực tiếp mảng nội bộ hoặc yêu cầu mã khách hàng tự tăng chỉ số. Làm như vậy sẽ đưa trách nhiệm duyệt trở lại mã sử dụng và khiến việc thay đổi cấu trúc tập hợp trở nên khó khăn.

Nếu tập hợp có ngữ nghĩa danh sách và cần duyệt hai chiều, có thể cân nhắc triển khai `List<E>` hoặc cung cấp `ListIterator<E>`. Nếu chỉ cần duyệt tuần tự một chiều, `Iterable<E>` cùng `Iterator<E>` thường là giao diện đơn giản hơn. Không nên triển khai thêm các thao tác không có ý nghĩa với cấu trúc dữ liệu chỉ để làm API có vẻ đầy đủ.

## 7. Kiểm thử sự tách biệt giữa tập hợp và iterator

Kiểm thử cần chứng minh cả hai phần: tập hợp quản lý đúng dữ liệu và mỗi iterator giữ đúng trạng thái riêng. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DanhSachTuTaoTest {
    @Test
    void haiIteratorCoViTriDocLap() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        danhSach.add("An");
        danhSach.add("Binh");

        Iterator<String> a = danhSach.iterator();
        Iterator<String> b = danhSach.iterator();

        assertEquals("An", a.next());
        assertEquals("An", b.next());
        assertEquals("Binh", a.next());
        assertFalse(a.hasNext());
        assertTrue(b.hasNext());
    }

    @Test
    void iteratorRemoveKhongBoQuaPhanTuKeTiep() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        danhSach.add("An");
        danhSach.add("Binh");
        danhSach.add("Chi");

        Iterator<String> iterator = danhSach.iterator();
        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        iterator.remove();

        assertEquals("Chi", iterator.next());
        assertEquals(2, danhSach.size());
        assertEquals("An", danhSach.get(0));
        assertEquals("Chi", danhSach.get(1));
    }

    @Test
    void nextSauKhiCanNemNgoaiLe() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        Iterator<String> iterator = danhSach.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void thayDoiCauTrucTuBenNgoaiDuocPhatHienKhiNext() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        danhSach.add("An");
        Iterator<String> iterator = danhSach.iterator();

        danhSach.add("Binh");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void removeChiHopLeSauNextVaChiMotLan() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        danhSach.add("An");
        Iterator<String> iterator = danhSach.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
        assertTrue(danhSach.isEmpty());
    }
}
```

Ngoài các trường hợp trên, nên kiểm tra tập hợp rỗng, tập hợp có một phần tử, giá trị `null` nếu được hỗ trợ, chỉ số âm hoặc vượt kích thước, xóa phần tử đầu/giữa/cuối và iterator mới được tạo sau khi tập hợp đã thay đổi. Nếu thứ tự duyệt được cam kết, kiểm tra đúng thứ tự đó. Nếu thứ tự không được cam kết, không viết kiểm thử phụ thuộc vào một thứ tự tình cờ.

## 8. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đặt con trỏ duyệt trên tập hợp | Các vòng lặp ảnh hưởng lẫn nhau | Tạo một iterator riêng cho mỗi lượt duyệt |
| Trả trực tiếp mảng nội bộ | Mã khách hàng có thể phá vỡ bất biến lưu trữ | Chỉ cung cấp thao tác công khai và iterator |
| Để iterator tự sửa mảng | Logic lưu trữ bị lặp lại ở nhiều nơi | Ủy quyền thao tác xóa cho tập hợp |
| Không điều chỉnh cursor sau `remove()` | Có thể bỏ qua phần tử vừa dịch vị trí | Đưa cursor về chỉ số phần tử đã xóa |
| Không phát hiện thay đổi ngoài iterator | Iterator có thể đọc sai vị trí sau khi cấu trúc đổi | Chọn chính sách nhất quán và dùng cơ chế phát hiện phù hợp |
| Xem fail-fast là thread-safe | Vẫn có race condition khi nhiều luồng truy cập | Đồng bộ hóa hoặc dùng cấu trúc dữ liệu đồng thời |

Một thiết kế tốt giữ các bất biến lưu trữ tại một nơi và giữ trạng thái duyệt tại một nơi. Khi hai trách nhiệm này được tách rõ, tập hợp có thể thay đổi cách quản lý dữ liệu, còn mã khách hàng vẫn sử dụng cùng một giao thức `Iterable`/`Iterator`.
