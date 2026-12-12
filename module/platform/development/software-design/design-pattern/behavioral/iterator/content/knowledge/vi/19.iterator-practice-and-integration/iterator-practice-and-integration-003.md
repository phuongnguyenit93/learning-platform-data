# Hoàn thiện iterator cho mảng động có remove() và phát hiện sửa đổi

Một iterator thực tế phải phối hợp được ba phần: cấu trúc lưu trữ, trạng thái duyệt và các quy tắc khi cấu trúc thay đổi. Với mảng động, phần tử được lưu trong một mảng nội bộ có thể phải tăng dung lượng khi thêm phần tử. Iterator cần tiếp tục đọc đúng thứ tự, xóa được phần tử vừa trả về mà không bỏ qua phần tử kế tiếp, và phát hiện khi mã bên ngoài thay đổi cấu trúc collection trong lúc duyệt.

Bài thực hành này xây dựng một `IntArrayList` nhỏ dựa trên `int[]`, triển khai `Iterable<Integer>` và cung cấp `Iterator<Integer>`. Iterator hỗ trợ `remove()` và dùng bộ đếm phiên bản `modCount` để phát hiện thay đổi cấu trúc. Qua đó, ta thấy rõ cách mẫu Iterator che giấu mảng và chỉ số nội bộ, đồng thời duy trì hợp đồng giữa collection với mã sử dụng.

## Hợp đồng cần giữ

Collection có các thao tác cơ bản:

- `add(value)` thêm phần tử vào cuối; nếu mảng đầy thì tăng dung lượng.
- `get(index)` đọc phần tử theo chỉ số hợp lệ.
- `set(index, value)` thay giá trị tại vị trí có sẵn mà không đổi kích thước.
- `removeAt(index)` xóa phần tử tại chỉ số, dịch các phần tử phía sau sang trái và giảm kích thước.
- `iterator()` trả về một iterator độc lập với các iterator khác, bắt đầu từ phần tử đầu tiên.

Iterator tuân theo các quy tắc sau:

1. `hasNext()` cho biết còn phần tử để đọc hay không.
2. `next()` trả về phần tử kế tiếp và ném `NoSuchElementException` nếu đã hết.
3. `remove()` xóa phần tử được trả về gần nhất bởi `next()`. Phải có một lần `next()` mới trước mỗi lần `remove()`; gọi `remove()` trước `next()` hoặc gọi hai lần liên tiếp sẽ ném `IllegalStateException`.
4. Thay đổi cấu trúc collection bên ngoài iterator làm iterator cũ mất hiệu lực. Implementation này phát hiện sai khác phiên bản và ném `ConcurrentModificationException`.
5. Khi chính iterator gọi `remove()`, nó cập nhật phiên bản kỳ vọng của mình để tiếp tục duyệt bình thường.

Thay đổi cấu trúc gồm thêm hoặc xóa phần tử vì các thao tác đó thay đổi kích thước và vị trí phần tử. Thay giá trị tại một chỉ số đã có bằng `set()` không làm thay đổi cấu trúc, nên không tăng `modCount`.

## Cài đặt mảng động

Lớp dưới đây giữ dữ liệu trong `int[]`. `size` cho biết số phần tử đang sử dụng; độ dài mảng có thể lớn hơn `size`. `modCount` tăng sau mỗi thao tác thêm hoặc xóa thành công.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntArrayList implements Iterable<Integer> {
    private int[] elements;
    private int size;
    private int modCount;

    public IntArrayList() {
        this(4);
    }

    public IntArrayList(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("negative capacity");
        }
        elements = new int[initialCapacity];
    }

    public int size() {
        return size;
    }

    public int get(int index) {
        checkElementIndex(index);
        return elements[index];
    }

    public void set(int index, int value) {
        checkElementIndex(index);
        elements[index] = value;
    }

    public void add(int value) {
        ensureCapacity(size + 1);
        elements[size++] = value;
        modCount++;
    }

    public int removeAt(int index) {
        checkElementIndex(index);

        int removed = elements[index];
        int elementsToMove = size - index - 1;
        if (elementsToMove > 0) {
            System.arraycopy(
                    elements, index + 1,
                    elements, index,
                    elementsToMove);
        }

        elements[--size] = 0;
        modCount++;
        return removed;
    }

    private void ensureCapacity(int minCapacity) {
        if (minCapacity <= elements.length) {
            return;
        }

        int newCapacity = elements.length == 0 ? 1 : elements.length * 2;
        if (newCapacity < minCapacity) {
            newCapacity = minCapacity;
        }
        elements = Arrays.copyOf(elements, newCapacity);
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Itr();
    }

    private final class Itr implements Iterator<Integer> {
        private int cursor;
        private int lastRet = -1;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (modCount != expectedModCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < size;
        }

        @Override
        public Integer next() {
            checkForComodification();
            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            lastRet = cursor;
            return elements[cursor++];
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastRet < 0) {
                throw new IllegalStateException();
            }

            IntArrayList.this.removeAt(lastRet);
            cursor = lastRet;
            lastRet = -1;
            expectedModCount = modCount;
        }
    }
}
```

`ensureCapacity()` chỉ thay mảng nền và không tăng `modCount` riêng. Trong thao tác `add()`, việc thay đổi logic collection chỉ được ghi nhận một lần sau khi phần tử đã được thêm. Điều này giúp một lần thêm tương ứng với một lần thay đổi cấu trúc, dù thao tác đó có phải cấp phát mảng mới hay không.

`removeAt()` dịch phần tử phía sau sang trái bằng `System.arraycopy`. Ví dụ `[10, 20, 30, 40]` xóa chỉ số `1` sẽ trở thành `[10, 30, 40]`. Phần tử cuối của vùng đang dùng được gán về `0` để không giữ lại giá trị cũ ngoài `size`; với mảng primitive, việc này không liên quan đến giải phóng tham chiếu nhưng giúp trạng thái vùng đang dùng rõ ràng.

## Vì sao iterator cần hai vị trí?

Iterator lưu hai biến trạng thái quan trọng:

- `cursor` là chỉ số sẽ được đọc bởi lần gọi `next()` tiếp theo.
- `lastRet` là chỉ số của phần tử được trả về gần nhất bởi `next()`, hoặc `-1` nếu hiện tại không được phép xóa.

Giả sử collection có `[10, 20, 30, 40]`. Sau hai lần gọi `next()`, iterator đã trả về `10` rồi `20`; lúc này `cursor` là `2` và `lastRet` là `1`. Khi gọi `remove()`, phần tử ở chỉ số `1` bị xóa. `30` dịch từ chỉ số `2` về chỉ số `1`, vì vậy iterator phải đặt `cursor = lastRet`. Nếu giữ `cursor = 2`, lần `next()` sau sẽ trả về `40` và bỏ qua `30`.

Sau khi xóa, `lastRet` được đặt lại `-1`. Điều này ngăn mã gọi xóa cùng một phần tử hai lần mà không đọc phần tử mới. `expectedModCount` được cập nhật bằng `modCount` mới vì thay đổi vừa rồi do chính iterator thực hiện và đã được nó xử lý đúng.

## Cơ chế phát hiện thay đổi cấu trúc

Khi iterator được tạo, nó chụp phiên bản hiện tại:

```java
private int expectedModCount = modCount;
```

Mỗi lần `add()` hoặc `removeAt()` thành công, collection tăng `modCount`. Trước khi `hasNext()`, `next()` hoặc `remove()` thực hiện công việc, iterator so sánh hai bộ đếm. Nếu chúng khác nhau, có thao tác cấu trúc đã xảy ra ngoài iterator và iterator ném `ConcurrentModificationException`.

Ví dụ, iterator được tạo khi danh sách là `[1, 2]`. Nếu mã gọi `list.add(3)` rồi tiếp tục dùng iterator cũ, `expectedModCount` vẫn giữ phiên bản trước trong khi `modCount` đã tăng. Lần gọi tiếp theo vào iterator sẽ phát hiện sự khác biệt. Mã gọi nên tạo iterator mới nếu muốn duyệt collection sau thay đổi.

`set()` không tăng `modCount` vì kích thước và vị trí phần tử không đổi. Iterator còn hợp lệ và sẽ đọc giá trị hiện tại tại vị trí đó khi gọi `next()`. Đây là chính sách được chọn trong bài thực hành; nếu một collection có hợp đồng khác, cần ghi rõ và kiểm thử chính sách ấy.

Fail-fast là cơ chế phát hiện lỗi sử dụng, không phải cơ chế đồng bộ. Bộ đếm `modCount` ở đây không được bảo vệ bằng khóa và không làm cho `IntArrayList` an toàn khi nhiều luồng cùng sửa. Trong chương trình đa luồng, cần đồng bộ truy cập hoặc chọn cấu trúc dữ liệu có hợp đồng concurrency phù hợp. Ngay cả ở các collection chuẩn, fail-fast cũng chỉ là best-effort; không nên dùng `ConcurrentModificationException` làm luồng điều khiển bình thường.

## Sử dụng iterator và xóa trong khi duyệt

Ví dụ sau loại bỏ các số chẵn. Mã sử dụng chỉ gọi các phương thức của iterator và không cần biết collection lưu phần tử trong `int[]`:

```java
IntArrayList numbers = new IntArrayList();
numbers.add(10);
numbers.add(15);
numbers.add(20);
numbers.add(25);
numbers.add(30);

Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    int value = iterator.next();
    if (value % 2 == 0) {
        iterator.remove();
    }
}

// numbers còn [15, 25]
```

Khi iterator xóa `10`, phần tử `15` dịch về vị trí đầu và `cursor` được lùi về vị trí đó. Lần `next()` tiếp theo trả về `15`. Tương tự, sau khi xóa `20`, iterator vẫn đọc được `25`, rồi xóa `30` ở cuối. Không cần tự giảm chỉ số trong vòng lặp.

Vì API triển khai `Iterable<Integer>` và `Iterator<Integer>`, `next()` trả về `Integer`. Khi gán vào biến `int`, Java unbox giá trị; khi trả về từ mảng `int[]` qua kiểu `Integer`, Java thực hiện boxing. Điều này thuận tiện cho khả năng tương thích với API generic. Nếu đường xử lý số học cần tránh boxing, có thể thiết kế API chuyên biệt trả về `PrimitiveIterator.OfInt` và dùng `nextInt()`. Cần chọn kiểu iterator theo hợp đồng mà bên gọi cần.

## Kiểm thử hành vi duyệt và remove()

Các kiểm thử dưới đây dùng JUnit 5. Chúng kiểm tra cả lịch sử phần tử đã đọc lẫn trạng thái cuối của collection, nhờ đó phát hiện được lỗi bỏ sót phần tử sau khi xóa.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class IntArrayListTest {
    @Test
    void iteratesInInsertionOrder() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);
        values.add(30);

        Iterator<Integer> iterator = values.iterator();

        assertEquals(Integer.valueOf(10), iterator.next());
        assertEquals(Integer.valueOf(20), iterator.next());
        assertEquals(Integer.valueOf(30), iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeMiddleElementDoesNotSkipFollowingElement() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);
        values.add(30);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(Integer.valueOf(10), iterator.next());
        assertEquals(Integer.valueOf(20), iterator.next());

        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Integer.valueOf(30), iterator.next());
        assertEquals(2, values.size());
        assertEquals(10, values.get(0));
        assertEquals(30, values.get(1));
    }

    @Test
    void removeFirstElementKeepsNewFirstElementVisible() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(Integer.valueOf(10), iterator.next());
        iterator.remove();

        assertEquals(Integer.valueOf(20), iterator.next());
        assertEquals(1, values.size());
        assertEquals(20, values.get(0));
    }

    @Test
    void removeLastElementLeavesIteratorExhausted() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(Integer.valueOf(10), iterator.next());
        assertEquals(Integer.valueOf(20), iterator.next());
        iterator.remove();

        assertFalse(iterator.hasNext());
        assertEquals(1, values.size());
        assertEquals(10, values.get(0));
    }

    @Test
    void removeBeforeNextIsIllegal() {
        IntArrayList values = new IntArrayList();
        values.add(10);

        Iterator<Integer> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void externalAddInvalidatesExistingIterator() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        Iterator<Integer> iterator = values.iterator();

        values.add(20);

        assertThrows(ConcurrentModificationException.class,
                () -> iterator.hasNext());
    }

    @Test
    void externalRemoveInvalidatesExistingIterator() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);
        Iterator<Integer> iterator = values.iterator();

        values.removeAt(0);

        assertThrows(ConcurrentModificationException.class,
                () -> iterator.next());
    }

    @Test
    void replacingValueDoesNotInvalidateIterator() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);
        Iterator<Integer> iterator = values.iterator();

        values.set(0, 99);

        assertEquals(Integer.valueOf(99), iterator.next());
    }
}
```

Các test xóa đầu, giữa và cuối xác nhận iterator điều chỉnh `cursor` đúng sau khi dịch mảng. Test xóa giữa đặc biệt quan trọng: nếu quên đặt `cursor = lastRet`, giá trị kế tiếp sẽ bị bỏ qua. Test xóa hai lần liên tiếp xác nhận `lastRet` đã được đặt lại. Hai test sửa đổi bên ngoài xác nhận `modCount` được tăng ở cả `add()` và `removeAt()`. Test `set()` xác nhận thay đổi giá trị không bị coi là thay đổi cấu trúc trong thiết kế này.

## Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách kiểm tra hoặc sửa |
|---|---|---|
| Không cập nhật `cursor` sau `remove()` | Bỏ qua phần tử vừa dịch về vị trí bị xóa | Đặt `cursor = lastRet` sau khi xóa |
| Không đặt lại `lastRet` | Có thể gọi `remove()` hai lần cho cùng một phần tử | Đặt `lastRet = -1` sau khi xóa |
| Không cập nhật `expectedModCount` sau iterator.remove() | Iterator tự coi thao tác xóa hợp lệ của mình là sửa đổi bên ngoài | Đồng bộ phiên bản kỳ vọng sau xóa |
| Quên tăng `modCount` trong một thao tác cấu trúc | Iterator cũ không phát hiện được thay đổi đó | Tăng bộ đếm trong mọi thao tác thêm/xóa thành công |
| Tăng `modCount` trong `set()` | Iterator bị vô hiệu dù kích thước và vị trí không đổi | Chỉ tăng bộ đếm theo chính sách cho thay đổi cấu trúc |
| Kiểm tra phiên bản sau khi đã đọc dữ liệu | Có thể trả về phần tử từ trạng thái không còn hợp lệ | Kiểm tra trước thao tác của iterator |
| Dùng `modCount` như khóa đồng bộ | Tạo cảm giác an toàn đa luồng sai lệch | Đồng bộ truy cập hoặc dùng collection concurrent phù hợp |

## Mở rộng bài thực hành

Sau khi các kiểm thử cơ bản chạy đúng, có thể mở rộng collection theo các hướng sau:

1. **Thêm `clear()`:** nếu collection đang có phần tử, xóa toàn bộ và tăng `modCount`; nếu đã rỗng, xác định rõ liệu thao tác có được xem là thay đổi cấu trúc hay không và viết test theo hợp đồng đó.
2. **Thêm `ListIterator` riêng:** hỗ trợ duyệt hai chiều cần thêm trạng thái và quy tắc cập nhật cursor sau `previous()`; không thể chỉ đổi tên `Iterator` hiện tại.
3. **Thêm iterator primitive:** trả về `PrimitiveIterator.OfInt` với `nextInt()` để tránh boxing ở ranh giới phần tử; cần thiết kế một hợp đồng nguồn primitive riêng nếu muốn API không dùng `Iterable<Integer>`.
4. **Kiểm tra tăng dung lượng:** khởi tạo với capacity nhỏ, thêm nhiều phần tử qua nhiều lần resize và xác minh iterator mới đọc đủ dữ liệu theo thứ tự.
5. **Kiểm tra nhiều iterator:** tạo hai iterator trên cùng collection; nếu một iterator xóa phần tử, iterator còn lại phải phát hiện phiên bản thay đổi ở lần thao tác tiếp theo.

Khi hoàn thành, implementation cần đảm bảo iterator che giấu `int[]` và `cursor`, xóa đúng phần tử cuối cùng đã trả về, tiếp tục đọc phần tử kế tiếp sau khi dịch mảng, và phát hiện thay đổi cấu trúc bên ngoài theo chính sách fail-fast đã công bố. Những điều kiện này biến ví dụ mảng động thành một bài thực hành đầy đủ về hợp đồng Iterator, trạng thái duyệt và kiểm thử trường hợp biên.
