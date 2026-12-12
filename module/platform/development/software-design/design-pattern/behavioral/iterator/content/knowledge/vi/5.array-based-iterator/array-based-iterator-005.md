# Tách lastReturned khỏi cursor để theo dõi phần tử vừa trả về

Khi tự cài đặt Iterator cho một collection lưu bằng mảng, hai thao tác thường gặp là lấy phần tử kế tiếp và xóa phần tử vừa lấy. Hai thao tác này cần biết hai vị trí khác nhau: vị trí của phần tử sẽ được trả về tiếp theo và vị trí của phần tử vừa được trả về gần nhất.

Nếu dùng một biến chỉ số cho cả hai mục đích, thao tác xóa dễ nhầm phần tử cần xóa với phần tử kế tiếp. Cách thiết kế rõ ràng là tách:

- **cursor**: chỉ số của phần tử mà lời gọi next() tiếp theo sẽ trả về. Nó cũng là ranh giới giữa phần đã duyệt và phần chưa duyệt.
- **lastReturned**: chỉ số của phần tử được trả về thành công gần nhất. Giá trị này cho biết iterator có đang ở trạng thái cho phép remove() hay không.

Hai biến này mô tả hai sự kiện khác nhau trong một lượt duyệt. next() cập nhật cả hai; remove() dùng lastReturned để xóa đúng phần tử vừa trả về rồi điều chỉnh cursor theo việc các phần tử phía sau dịch chuyển.

## Hai chỉ số giữ hai ý nghĩa riêng

Giả sử mảng đang chứa bốn phần tử theo thứ tự A, B, C, D. Khi iterator mới được tạo, chưa có phần tử nào được trả về:

| Thời điểm | cursor | lastReturned | Ý nghĩa |
|---|---:|---:|---|
| Vừa tạo iterator | 0 | -1 | next() sẽ trả A; chưa có phần tử hợp lệ để xóa |
| Sau next() trả A | 1 | 0 | next() sẽ trả B; A là phần tử vừa trả về |
| Sau next() trả B | 2 | 1 | next() sẽ trả C; B là phần tử vừa trả về |
| Sau next() trả C | 3 | 2 | next() sẽ trả D; C là phần tử vừa trả về |
| Sau next() trả D | 4 | 3 | Đã hết phần tử; D là phần tử vừa trả về |

Quy ước khởi tạo **lastReturned = -1** có nghĩa là chưa có lời gọi next() thành công nào kể từ khi iterator được tạo hoặc kể từ lần remove() gần nhất. Vì chỉ số mảng hợp lệ bắt đầu từ 0, giá trị -1 là dấu hiệu thuận tiện để nhận biết remove() hiện không hợp lệ.

**cursor** không phải chỉ số của phần tử vừa trả về. Sau khi next() trả B ở chỉ số 1, cursor đã tăng lên 2 để trỏ đến C. Nếu gọi remove() ngay lúc này, phần tử cần xóa là B ở chỉ số 1, tức lastReturned, chứ không phải phần tử ở cursor.

## Chuyển trạng thái khi gọi next()

Với collection dựa trên mảng, next() cần thực hiện theo thứ tự:

1. Kiểm tra collection có bị sửa đổi cấu trúc ngoài iterator hay không nếu thiết kế áp dụng fail-fast.
2. Kiểm tra cursor còn nằm trong phạm vi phần tử hiện có. Nếu cursor đã bằng size, ném NoSuchElementException.
3. Ghi cursor vào lastReturned để nhớ vị trí phần tử sắp trả về.
4. Đọc phần tử tại cursor, tăng cursor lên một và trả về giá trị.

Ví dụ, trước khi gọi next(), cursor bằng 1 và lastReturned bằng 0. Lời gọi next() trả B, sau đó cursor bằng 2 và lastReturned bằng 1. Iterator đã ghi lại chính xác B là phần tử vừa trả về, trong khi vẫn sẵn sàng lấy C ở lần gọi tiếp theo.

Không nên tăng cursor trước khi kiểm tra giới hạn. Nếu mảng rỗng hoặc đã hết phần tử, next() phải ném NoSuchElementException theo hợp đồng Iterator. Không được để thao tác truy cập mảng gây ra ArrayIndexOutOfBoundsException thay cho ngoại lệ mà giao thức yêu cầu.

## Chuyển trạng thái khi gọi remove()

Theo hợp đồng Iterator của Java, remove() xóa phần tử được trả về bởi lời gọi next() gần nhất. Nó không xóa phần tử mà next() sắp trả về. Vì thế, remove() dùng lastReturned làm chỉ số xóa.

Sau khi xóa một phần tử trong mảng, các phần tử đứng sau nó dịch sang trái một vị trí. cursor cần giảm tương ứng để không bỏ qua phần tử kế tiếp:

1. Kiểm tra iterator chưa bị sửa đổi cấu trúc từ bên ngoài.
2. Nếu lastReturned bằng -1, ném IllegalStateException vì chưa có phần tử hợp lệ để xóa hoặc phần tử đó đã bị xóa rồi.
3. Xóa phần tử ở lastReturned và dịch các phần tử phía sau sang trái.
4. Giảm cursor về lastReturned vì phần tử kế tiếp đã dịch vào vị trí vừa xóa.
5. Đặt lastReturned về -1 để ngăn xóa cùng phần tử hai lần.
6. Đồng bộ bộ đếm sửa đổi dự kiến của iterator với collection.

Ví dụ mảng đang là [A, B, C, D]. Iterator đã gọi next() hai lần nên cursor = 2 và lastReturned = 1. Gọi remove() sẽ xóa B. Mảng trở thành [A, C, D], kích thước giảm còn 3. Vì C đã dịch từ chỉ số 2 sang chỉ số 1, cursor phải trở về 1. Lần gọi next() kế tiếp trả C, không bỏ qua C và cũng không trả lại A.

| Trạng thái | Mảng | size | cursor | lastReturned |
|---|---|---:|---:|---:|
| Ban đầu | [A, B, C, D] | 4 | 0 | -1 |
| next() trả A | [A, B, C, D] | 4 | 1 | 0 |
| next() trả B | [A, B, C, D] | 4 | 2 | 1 |
| remove() xóa B | [A, C, D] | 3 | 1 | -1 |
| next() trả C | [A, C, D] | 3 | 2 | 1 |

Việc đặt lastReturned về -1 sau remove() rất quan trọng. Nếu không đặt lại, người gọi có thể gọi remove() lần thứ hai mà không có next() mới và vô tình xóa thêm phần tử khác ở cùng chỉ số. Hợp đồng yêu cầu lần remove() thứ hai đó ném IllegalStateException.

## Cài đặt collection dùng mảng

Ví dụ sau xây dựng một collection nhỏ có mảng nội bộ và triển khai Iterable<E>. Mục tiêu là làm rõ quan hệ giữa cursor, lastReturned và thao tác dịch chuyển phần tử khi iterator xóa.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class ArrayCollection<E> implements Iterable<E> {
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
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }

        @SuppressWarnings("unchecked")
        E value = (E) elements[index];
        return value;
    }

    private void ensureCapacity(int required) {
        if (required > elements.length) {
            int newCapacity = Math.max(required, elements.length * 2);
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    private void removeAt(int index) {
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

            @SuppressWarnings("unchecked")
            E value = (E) elements[cursor];
            cursor++;
            return value;
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Can only remove after a successful next()"
                );
            }

            ArrayCollection.this.removeAt(lastReturned);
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
~~~

Trong lớp này, cursor và lastReturned đều thuộc về từng iterator, không phải trạng thái dùng chung của collection. Vì vậy, hai iterator được tạo trên cùng collection có thể duyệt độc lập. Collection giữ size, mảng và modCount; mỗi iterator giữ vị trí duyệt và bộ đếm sửa đổi mà nó kỳ vọng.

Phương thức removeAt() dịch các phần tử phía sau sang trái bằng System.arraycopy(). Sau đó, nó đặt ô cuối cùng vừa trở nên dư thừa thành null để không giữ tham chiếu không cần thiết và giảm size. Mỗi thay đổi cấu trúc làm tăng modCount.

Iterator gọi removeAt(lastReturned), rồi đặt cursor về đúng vị trí bị xóa. Nó cũng cập nhật expectedModCount vì chính iterator vừa thực hiện một thay đổi hợp lệ. Nhờ đó, lần gọi hasNext() hoặc next() sau remove() không bị xem nhầm là sửa đổi ngoài iterator.

Ví dụ này cho phép phần tử null trong mảng. next() vẫn trả null nếu null là phần tử tại cursor; trạng thái hết phần tử được xác định bằng cursor và size, không dựa vào giá trị phần tử. Khi cursor đã đến size, next() ném NoSuchElementException.

## Vì sao cần kiểm tra trạng thái remove()

Iterator.remove() là thao tác tùy chọn, nhưng nếu đã triển khai thì phải tuân theo quy tắc trạng thái:

| Chuỗi thao tác | Kết quả |
|---|---|
| remove() ngay sau khi tạo iterator | IllegalStateException |
| next(); remove() | Xóa phần tử vừa trả về |
| next(); remove(); remove() | Lần remove() thứ hai ném IllegalStateException |
| next(); next(); remove() | Xóa phần tử được trả về ở lần next() thứ hai |
| next(); next(); remove(); next() | Có thể tiếp tục từ phần tử kế tiếp sau phần tử vừa xóa |
| next(); sửa collection bằng add() bên ngoài; next() | ConcurrentModificationException theo chính sách fail-fast của ví dụ |

lastReturned chỉ được cập nhật khi next() trả về thành công. Nếu next() ném NoSuchElementException, lastReturned không được chuyển sang một chỉ số giả. Nếu remove() thành công, lastReturned phải được đặt lại về -1.

Tách riêng hai biến giúp kiểm tra các điều kiện này trực tiếp. cursor thể hiện vị trí tiếp theo, còn lastReturned thể hiện quyền xóa hiện tại. Việc gộp chúng làm một sẽ khiến mã phải suy ra phần tử vừa trả về từ vị trí đã tăng, dễ sai khi có thao tác dịch chuyển mảng.

## Kiểm thử các trạng thái của iterator

Kiểm thử cần tập trung vào hành vi công khai: phần tử được trả về, phần tử bị xóa, thứ tự sau khi xóa và ngoại lệ khi gọi thao tác sai thời điểm. Với JUnit 5, có thể kiểm tra như sau:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ArrayCollectionTest {
    @Test
    void removeXoaPhanTuVuaDuocTraVeVaKhongBoQuaPhanTuSau() {
        ArrayCollection<String> values = new ArrayCollection<>();
        values.add("A");
        values.add("B");
        values.add("C");

        Iterator<String> iterator = values.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());

        iterator.remove();

        assertEquals(2, values.size());
        assertEquals("A", values.get(0));
        assertEquals("C", values.get(1));
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeTruocNextNemIllegalStateException() {
        ArrayCollection<Integer> values = new ArrayCollection<>();
        values.add(10);

        Iterator<Integer> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(10, iterator.next());
    }

    @Test
    void khongTheXoaHaiLanChoCungMotLanNext() {
        ArrayCollection<Integer> values = new ArrayCollection<>();
        values.add(10);
        values.add(20);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(10, iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(20, iterator.next());
    }

    @Test
    void nextSauPhanTuCuoiNemNoSuchElementException() {
        ArrayCollection<String> values = new ArrayCollection<>();
        values.add("only");

        Iterator<String> iterator = values.iterator();
        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorPhatHienThayDoiCauTrucTuBenNgoai() {
        ArrayCollection<String> values = new ArrayCollection<>();
        values.add("A");

        Iterator<String> iterator = values.iterator();
        values.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void removeThongQuaIteratorCapNhatBoDemDuKien() {
        ArrayCollection<String> values = new ArrayCollection<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
    }
}
~~~

Kiểm thử đầu tiên là quan trọng nhất đối với đề bài: sau khi next() đã trả A và B, remove() phải xóa B. Mảng còn A và C; cursor được điều chỉnh để next() tiếp theo trả C. Nếu cursor không giảm sau khi dịch chuyển, iterator sẽ bỏ qua C hoặc báo hết sớm.

Các kiểm thử còn lại xác nhận trạng thái remove() chỉ hợp lệ một lần cho mỗi next() thành công, next() báo hết bằng NoSuchElementException và thay đổi cấu trúc ngoài iterator bị phát hiện theo chính sách fail-fast của ví dụ. Kiểm thử remove() của iterator cũng xác nhận expectedModCount được đồng bộ sau thay đổi do chính iterator thực hiện.

## Giới hạn và chi phí của cách làm

Với mảng, lấy phần tử kế tiếp có chi phí O(1) vì iterator chỉ đọc tại cursor rồi tăng chỉ số. Xóa phần tử ở giữa có chi phí O(n) trong trường hợp xấu nhất vì các phần tử phía sau phải dịch sang trái. Xóa phần tử cuối không cần dịch phần tử nào.

Thiết kế này phù hợp khi collection cần duyệt tuần tự và cho phép xóa phần tử vừa trả về. Nếu ứng dụng xóa rất nhiều phần tử ở giữa, cấu trúc liên kết có thể phù hợp hơn, dù thao tác truy cập theo chỉ số sẽ có chi phí khác. Người gọi vẫn có thể làm việc với Iterable hoặc Iterator nếu hợp đồng duyệt không thay đổi.

modCount và expectedModCount trong ví dụ là cơ chế fail-fast để phát hiện một số sửa đổi cấu trúc ngoài iterator. Đây là biện pháp phát hiện lỗi sử dụng theo kiểu best-effort, không phải khóa và không làm collection an toàn khi nhiều luồng cùng sửa. Nếu cần truy cập đồng thời, phải thiết kế cơ chế đồng bộ hoặc chọn cấu trúc dữ liệu có chính sách đồng thời phù hợp.

## Nguyên tắc cần nhớ

- cursor chỉ phần tử mà next() sẽ trả về tiếp theo.
- lastReturned lưu chỉ số của phần tử được next() trả về thành công gần nhất.
- next() gán lastReturned trước khi tăng cursor.
- remove() xóa tại lastReturned, không xóa tại cursor.
- Sau khi dịch chuyển mảng, đặt cursor về lastReturned để không bỏ qua phần tử kế tiếp.
- Sau remove(), đặt lastReturned về -1 để không xóa hai lần cho một lần next().
- Nếu iterator tự thay đổi collection hợp lệ, cập nhật expectedModCount; thay đổi cấu trúc bên ngoài phải được xử lý theo chính sách đã công bố.

Tách cursor và lastReturned làm cho trạng thái iterator dễ đọc và dễ kiểm thử. Mỗi biến có một trách nhiệm: một biến điều khiển phần tử tiếp theo, biến còn lại ghi nhớ phần tử vừa trả về để thực hiện remove() đúng hợp đồng.
