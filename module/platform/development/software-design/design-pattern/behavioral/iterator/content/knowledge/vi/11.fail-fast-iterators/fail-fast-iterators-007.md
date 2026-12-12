# Cập nhật expectedModCount sau remove() hợp lệ của chính iterator

Iterator fail-fast thường ghi nhận phiên bản cấu trúc của collection khi được tạo. Khi collection thay đổi cấu trúc, bộ đếm của collection tăng lên. Iterator so sánh bộ đếm hiện tại với giá trị mà nó đã ghi nhận để phát hiện lượt duyệt có thể đã lỗi thời.

Tuy nhiên, iterator cũng có thể tự xóa phần tử thông qua iterator.remove(). Thao tác này làm thay đổi cấu trúc collection và tăng bộ đếm của collection. Vì thay đổi đó là hợp lệ theo chính hợp đồng của iterator, iterator phải cập nhật expectedModCount sau khi xóa thành công. Nếu quên bước này, lần gọi next() hoặc thao tác tiếp theo có kiểm tra fail-fast có thể ném ConcurrentModificationException dù chính iterator vừa thực hiện thay đổi được phép.

Đây là điểm cần phân biệt: sửa đổi cấu trúc bên ngoài iterator làm iterator cũ trở nên lỗi thời; sửa đổi do chính iterator thực hiện phải được phản ánh vào trạng thái kỳ vọng của nó.

## Hai bộ đếm có vai trò khác nhau

Một collection tự cài đặt có thể dùng hai biến:

- **modCount** thuộc về collection, tăng khi cấu trúc thay đổi, chẳng hạn thêm hoặc xóa phần tử.
- **expectedModCount** thuộc về từng iterator, lưu giá trị modCount mà iterator chấp nhận tại thời điểm bắt đầu hoặc sau lần thay đổi hợp lệ do chính nó thực hiện.

Khi tạo iterator, gán expectedModCount = modCount. Trước những thao tác cần kiểm tra fail-fast, iterator so sánh hai giá trị. Nếu chúng khác nhau, một thay đổi cấu trúc đã xảy ra ngoài lượt điều khiển của iterator và nó ném ConcurrentModificationException.

Ví dụ với một danh sách:

| Sự kiện | modCount của list | expectedModCount của iterator | Kết quả |
|---|---:|---:|---|
| List vừa tạo | 0 | — | Chưa có iterator |
| Tạo iterator | 0 | 0 | Hai bộ đếm khớp |
| Gọi next() | 0 | 0 | Duyệt bình thường |
| Iterator gọi remove() | 1 | 0 trong khoảnh khắc sau xóa | Iterator cần đồng bộ lại |
| Gán expectedModCount = modCount | 1 | 1 | Iterator tiếp tục hợp lệ |
| List bị sửa trực tiếp bên ngoài | 2 | 1 | Lần kiểm tra tiếp theo phát hiện sai khác |

modCount chỉ nên tăng với thay đổi cấu trúc theo định nghĩa của collection. Ví dụ, thêm hoặc xóa phần tử khỏi ArrayList là structural modification; thay giá trị tại một vị trí bằng set(index, value) không làm thay đổi kích thước hay cấu trúc nên không tăng modCount.

## Vì sao iterator phải cập nhật expectedModCount sau remove()?

Hãy xét một iterator trên danh sách [A, B, C]:

1. Iterator được tạo với expectedModCount bằng modCount hiện tại.
2. next() trả về A và lưu chỉ số A vào lastReturned.
3. iterator.remove() xóa A khỏi collection. Phương thức xóa nội bộ tăng modCount.
4. Iterator điều chỉnh cursor về vị trí của A vì B đã dịch sang trái, rồi đặt lastReturned = -1.
5. Iterator gán expectedModCount = modCount để chấp nhận thay đổi vừa thực hiện.
6. next() tiếp theo trả về B mà không báo lỗi fail-fast giả.

Nếu bỏ qua bước 5, modCount đã tăng nhưng expectedModCount vẫn giữ giá trị cũ. Khi iterator gọi phương thức có kiểm tra fail-fast, hai giá trị không khớp và nó ném ConcurrentModificationException. Đây là lỗi trong cách cài đặt iterator: iterator tự làm thay đổi collection nhưng lại không cập nhật phiên bản mà nó kỳ vọng.

Việc cập nhật phải diễn ra **sau khi thao tác xóa thành công**. Không cập nhật trước khi xóa, vì nếu xóa thất bại thì iterator sẽ chấp nhận một phiên bản mà nó chưa thực sự đồng bộ với collection.

## Ba bước cần làm trong remove()

Với iterator của một danh sách mảng, thao tác xóa thường cần ba nhóm cập nhật trạng thái:

1. **Kiểm tra quyền xóa:** chỉ cho phép xóa sau một lần next() thành công và chưa có remove() hoặc add() làm mất quyền xóa đó.
2. **Cập nhật dữ liệu và con trỏ:** xóa phần tử lastReturned, dịch các phần tử còn lại, giảm cursor về vị trí bị xóa và đặt lastReturned = -1.
3. **Đồng bộ phiên bản:** sau khi collection xóa thành công và tăng modCount, gán expectedModCount = modCount.

Ví dụ trạng thái:

~~~text
Trước remove():
elements         = [A, B, C]
cursor           = 1
lastReturned     = 0
modCount         = 3
expectedModCount = 3

Sau khi xóa A:
elements         = [B, C]
cursor           = 0
lastReturned     = -1
modCount         = 4
expectedModCount = 4
~~~

cursor giảm vì phần tử ở vị trí 0 đã bị xóa và B dịch từ vị trí 1 sang vị trí 0. lastReturned được đặt lại để không thể xóa cùng một phần tử hai lần khi chưa gọi next() mới. expectedModCount được đồng bộ để iterator nhận biết thay đổi cấu trúc vừa được chính nó thực hiện.

## Ví dụ cài đặt collection dùng mảng

Lớp dưới đây minh họa một collection nhỏ có modCount và iterator fail-fast. Phần quan trọng là remove() gọi phương thức xóa nội bộ, sau đó cập nhật cursor, lastReturned và expectedModCount.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SimpleArrayList<E> implements Iterable<E> {
    private Object[] elements = new Object[0];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    public E get(int index) {
        checkIndex(index);

        @SuppressWarnings("unchecked")
        E value = (E) elements[index];
        return value;
    }

    private void checkIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }
    }

    private void ensureCapacity(int required) {
        if (required > elements.length) {
            int newCapacity = Math.max(required, elements.length * 2);
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    private void removeAt(int index) {
        checkIndex(index);
        int moved = size - index - 1;

        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }

        elements[--size] = null;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new ArrayIterator();
    }

    private final class ArrayIterator implements Iterator<E> {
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
            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            lastReturned = cursor;

            @SuppressWarnings("unchecked")
            E value = (E) elements[cursor++];
            return value;
        }

        @Override
        public void remove() {
            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "next() must be called before remove()"
                );
            }

            checkForComodification();
            SimpleArrayList.this.removeAt(lastReturned);

            // Các phần tử phía sau đã dịch sang trái một vị trí.
            cursor = lastReturned;
            lastReturned = -1;

            // Chấp nhận thay đổi cấu trúc do chính iterator thực hiện.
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

Phương thức removeAt() chỉ biết cách xóa phần tử khỏi mảng và tăng modCount. Nó không biết iterator nào đã yêu cầu xóa. Iterator gọi phương thức đó rồi tự điều chỉnh trạng thái riêng của mình.

Nếu removeAt() hoàn tất, modCount đã tăng đúng một lần. Ngay sau đó, iterator gán expectedModCount = modCount. Các iterator khác trên cùng collection không được cập nhật theo; chúng vẫn giữ giá trị cũ và có thể phát hiện sửa đổi cấu trúc ở lần kiểm tra tiếp theo.

Trong ví dụ, hasNext() chỉ so sánh cursor với size và không gọi checkForComodification(). Vì vậy, sau một thay đổi ngoài iterator, hasNext() chưa chắc là nơi phát hiện sai khác; next() và remove() mới thực hiện kiểm tra trong lớp này. Đây cũng là cách triển khai của ArrayList: fail-fast được kiểm tra tại những thao tác có kiểm tra phiên bản, không phải mọi phương thức đều bắt buộc ném ngoại lệ ngay khi có thay đổi.

Ví dụ sử dụng:

~~~java
SimpleArrayList<String> names = new SimpleArrayList<>();
names.add("An");
names.add("Binh");
names.add("Chi");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Binh")) {
        iterator.remove();
    }
}

// Collection còn An và Chi.
~~~

Iterator xóa Binh qua chính remove(). Bộ đếm kỳ vọng được đồng bộ sau lần xóa đó nên vòng lặp có thể tiếp tục và lấy Chi.

## Phân biệt thay đổi do iterator và thay đổi từ bên ngoài

Không phải mọi thay đổi cấu trúc đều được iterator chấp nhận. Điểm quyết định là thay đổi có đi qua thao tác được iterator hỗ trợ và có cập nhật trạng thái nội bộ tương ứng hay không.

| Thao tác | modCount | expectedModCount của iterator đang xét | Kết quả thường gặp |
|---|---:|---:|---|
| Tạo iterator | Không đổi | Nhận giá trị hiện tại | Bắt đầu lượt duyệt |
| Iterator gọi next() | Không đổi | Không đổi | Duyệt tiếp |
| Iterator gọi remove() thành công | Tăng | Cập nhật theo modCount mới | Iterator đó tiếp tục hợp lệ |
| Collection gọi add() trực tiếp | Tăng | Không đổi | Iterator cũ có thể ném ConcurrentModificationException |
| Collection gọi remove(index) trực tiếp | Tăng | Không đổi | Iterator cũ có thể ném ConcurrentModificationException |
| Collection thay giá trị bằng set(index, value) | Không tăng nếu không đổi cấu trúc | Không đổi | Không bị xem là structural modification |

Giả sử có hai iterator I1 và I2 cùng duyệt một list. I1 gọi remove() hợp lệ và cập nhật expectedModCount của chính nó. I2 không biết thay đổi này và vẫn giữ giá trị cũ. Khi I2 thực hiện thao tác có kiểm tra fail-fast, nó có thể ném ConcurrentModificationException. Việc I1 được tiếp tục không có nghĩa mọi iterator trên collection đều được tiếp tục.

Nếu iterator hỗ trợ thêm phần tử qua một phương thức như ListIterator.add(), phương thức đó cũng làm thay đổi cấu trúc. Sau khi thêm thành công, iterator phải cập nhật expectedModCount tương tự để tiếp tục lượt duyệt hợp lệ.

## Những lỗi thường gặp

**Quên cập nhật expectedModCount sau remove()**

Collection tăng modCount nhưng iterator vẫn giữ giá trị cũ. Lần gọi tiếp theo có thể ném ConcurrentModificationException dù thay đổi vừa rồi do iterator tự thực hiện.

**Cập nhật expectedModCount trước khi xóa**

Nếu thao tác xóa thất bại, iterator có thể ghi nhận sai phiên bản. Chỉ cập nhật sau khi phương thức xóa hoàn tất thành công.

**Không điều chỉnh cursor sau khi xóa**

Trong mảng, các phần tử phía sau vị trí xóa dịch trái. Nếu cursor không giảm, iterator có thể bỏ qua phần tử vừa dịch vào vị trí bị xóa.

**Không đặt lại lastReturned**

Nếu giữ chỉ số cũ sau remove(), lần remove() thứ hai có thể xóa nhầm phần tử khác mà không có lần next() mới. Đặt lastReturned về -1 sau khi xóa thành công.

**Cập nhật expectedModCount cho mọi iterator**

Không làm điều này. Mỗi iterator có trạng thái kỳ vọng riêng. Iterator thực hiện thay đổi hợp lệ tự đồng bộ; các iterator khác vẫn có thể phát hiện thay đổi cấu trúc mà chúng không thực hiện.

## Kiểm thử bằng JUnit 5

Kiểm thử quan trọng nhất là chứng minh iterator vẫn tiếp tục được sau lần remove() hợp lệ của chính nó. Các kiểm thử khác xác nhận iterator khác hoặc iterator bị sửa đổi từ bên ngoài vẫn phát hiện thay đổi, và remove() tuân thủ trạng thái hợp lệ.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SimpleArrayListTest {
    @Test
    void iteratorTiepTucSauRemoveHopLeCuaChinhNo() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("A");
        list.add("B");
        list.add("C");

        Iterator<String> iterator = list.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(2, list.size());
        assertEquals("A", list.get(0));
        assertEquals("C", list.get(1));
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void iteratorCuPhatHienThemPhanTuTuBenNgoai() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("A");

        Iterator<String> iterator = list.iterator();
        list.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void iteratorKhacPhatHienRemoveDoIteratorThuNhatThucHien() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("A");
        list.add("B");

        Iterator<String> first = list.iterator();
        Iterator<String> second = list.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());

        first.remove();

        assertEquals("B", first.next());
        assertThrows(
            ConcurrentModificationException.class,
            second::next
        );
    }

    @Test
    void removeTruocNextVaRemoveLapLaiNemIllegalStateException() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("A");

        Iterator<String> iterator = list.iterator();
        assertThrows(IllegalStateException.class, iterator::remove);

        assertEquals("A", iterator.next());
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(0, list.size());
    }

    @Test
    void nextSauKhiHetPhanTuNemNoSuchElementException() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("only");

        Iterator<String> iterator = list.iterator();
        assertEquals("only", iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
~~~

Kiểm thử đầu tiên bắt lỗi quên đồng bộ expectedModCount: nếu bỏ dòng cập nhật trong remove(), lời gọi iterator.next() để lấy C sẽ ném ConcurrentModificationException. Kiểm thử thứ hai và thứ ba xác nhận thay đổi ngoài iterator vẫn bị phát hiện. Kiểm thử trạng thái xác nhận remove() không được gọi trước next() hoặc lặp lại hai lần cho cùng một phần tử.

## Giới hạn của fail-fast

Fail-fast là cơ chế phát hiện lỗi sử dụng theo kiểu best-effort. Nó hữu ích để tìm sớm những trường hợp một iterator bị thay đổi cấu trúc ngoài dự kiến, nhưng không phải khóa, không cung cấp đồng bộ bộ nhớ và không đảm bảo phát hiện mọi thay đổi đồng thời.

Không nên dựa vào ConcurrentModificationException để điều phối nhiều luồng hoặc làm cho một collection trở nên thread-safe. Nếu nhiều luồng cùng đọc và ghi, hãy dùng đồng bộ phù hợp hoặc collection được thiết kế cho truy cập đồng thời. Iterator của collection đồng thời có thể có hợp đồng khác, chẳng hạn weakly consistent hoặc snapshot, và không nhất thiết dùng fail-fast.

## Nguyên tắc áp dụng

- modCount thuộc collection và tăng khi cấu trúc thay đổi.
- expectedModCount thuộc từng iterator và lưu phiên bản mà iterator chấp nhận.
- Sau remove() thành công do iterator thực hiện, cập nhật expectedModCount = modCount.
- Chỉ đồng bộ sau khi thao tác xóa hoàn tất; không cập nhật trước.
- Điều chỉnh cursor và đặt lại lastReturned cùng với việc xóa phần tử.
- Không cập nhật expectedModCount của những iterator khác.
- Thay đổi cấu trúc trực tiếp bên ngoài iterator vẫn có thể làm iterator cũ ném ConcurrentModificationException.
- Fail-fast chỉ hỗ trợ phát hiện lỗi; nó không thay thế đồng bộ luồng.

Việc đồng bộ expectedModCount sau remove() hợp lệ giữ cho iterator có thể tiếp tục từ vị trí đúng sau khi tự xóa phần tử. Đồng thời, các iterator khác vẫn nhận biết thay đổi cấu trúc mà chúng không thực hiện. Hai hành vi này tạo nên ranh giới rõ ràng giữa thay đổi được iterator quản lý và thay đổi ngoài lượt duyệt.
