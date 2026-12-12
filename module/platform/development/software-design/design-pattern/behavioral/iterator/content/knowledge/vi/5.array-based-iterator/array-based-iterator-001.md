# Biểu diễn kích thước logic và sức chứa của mảng nền

Khi tự cài đặt một tập hợp dựa trên mảng, cần phân biệt **số phần tử thực sự thuộc tập hợp** với **số ô mà mảng có thể chứa**. Số phần tử thực tế được gọi là kích thước logic (`size`); số ô của mảng nền là sức chứa (`capacity`). Hai giá trị này thường khác nhau vì tập hợp có thể giữ lại các ô trống để thêm phần tử sau này mà không phải cấp phát mảng mới sau mỗi lần thêm.

Iterator phải duyệt theo kích thước logic. Mảng nền có thể còn nhiều ô trống sau phần tử cuối cùng; nếu iterator dùng độ dài mảng làm giới hạn, nó sẽ đọc cả những ô chưa thuộc tập hợp. Hiểu và duy trì ranh giới giữa `size` và `capacity` là nền tảng để cài đặt đúng tập hợp mảng động.

Sau bài học này, bạn có thể:

- Phân biệt kích thước logic với sức chứa của mảng nền.
- Duy trì bất biến `0 <= size <= capacity` trong các thao tác thêm, xóa và xóa toàn bộ.
- Mở rộng mảng khi cần mà vẫn giữ nguyên các phần tử đang có.
- Viết iterator chỉ duyệt các vị trí thuộc phạm vi logic `[0, size)`.
- Kiểm thử mảng rỗng, mảng có ô dự phòng, phần tử `null` và việc thay đổi sức chứa.

## 1. Hai con số mô tả hai điều khác nhau

Giả sử một danh sách có mảng nền gồm sáu ô nhưng mới chứa ba phần tử:

```text
Chỉ số:       0       1       2       3       4       5
Mảng nền:   [ An ] [ Bình ] [ Chi ] [ trống] [ trống] [ trống]
             <------ phần thuộc tập hợp ------>

size = 3
capacity = 6
```

`size` bằng số phần tử đang có trong tập hợp. `capacity` bằng số phần tử tối đa có thể lưu trong mảng hiện tại trước khi cần mở rộng. Trong ví dụ, chỉ các chỉ số từ `0` đến `size - 1` thuộc tập hợp. Các ô từ `size` đến `capacity - 1` là vùng dự phòng.

Với mảng nền `elements`, kích thước logic thường được lưu trong một trường riêng:

```java
private Object[] elements;
private int size;

public int size() {
    return size;
}

public int capacity() {
    return elements.length;
}
```

Mảng Java có trường `length` cố định sau khi được tạo. Vì vậy, thêm phần tử vượt sức chứa đòi hỏi tạo một mảng khác và sao chép dữ liệu. Trường `size` cho biết có bao nhiêu ô đầu tiên đang chứa phần tử hợp lệ của tập hợp, còn `elements.length` cho biết tổng số ô có thể sử dụng.

Bất biến cốt lõi là:

\[
0 \leq \text{size} \leq \text{elements.length}
\]

Khi `size == 0`, tập hợp rỗng, dù mảng nền có thể có sức chứa lớn hơn không. Khi `size == elements.length`, mảng đã đầy và lần thêm tiếp theo cần mở rộng sức chứa. Khi `0 < size < elements.length`, một phần mảng vẫn còn trống.

## 2. Vì sao iterator phải dùng `size`, không dùng `capacity`

Iterator đại diện cho các phần tử thuộc tập hợp, không đại diện cho mọi ô vật lý của mảng. Với ví dụ có ba phần tử và sức chứa sáu, lượt duyệt phải trả về đúng `An`, `Bình`, `Chi` rồi kết thúc.

Điều kiện đúng cho iterator dùng chỉ số là:

```java
public boolean hasNext() {
    return cursor < size;
}
```

Điều kiện sai là:

```java
public boolean hasNext() {
    return cursor < elements.length; // Sai: đi vào vùng dự phòng
}
```

Nếu dùng `elements.length`, iterator có thể trả về `null` từ các ô chưa được thêm vào tập hợp. Lỗi này dễ bị che khuất khi ví dụ chỉ dùng phần tử khác `null`, nhưng sẽ lộ ra ngay khi sức chứa lớn hơn kích thước logic.

Không thể dùng giá trị `null` để xác định phần tử cuối cùng. Một tập hợp tổng quát có thể cho phép `null` là phần tử hợp lệ. Ví dụ, danh sách có thể chứa `["An", null, "Chi"]`; `size` vẫn bằng ba và iterator phải trả về cả ba phần tử. Ranh giới duyệt phải dựa trên số phần tử đã được thêm, không dựa vào nội dung của từng ô.

Một lượt duyệt cơ bản dùng `cursor` bắt đầu từ 0:

```text
size = 3, capacity = 6

cursor = 0  -> hasNext() true  -> next() trả elements[0]
cursor = 1  -> hasNext() true  -> next() trả elements[1]
cursor = 2  -> hasNext() true  -> next() trả elements[2]
cursor = 3  -> hasNext() false
```

Khi `cursor == size`, iterator đã đi qua tất cả phần tử hợp lệ, dù `cursor` vẫn nhỏ hơn `capacity`.

## 3. Duy trì kích thước và sức chứa khi thêm phần tử

Một thao tác `add()` cần bảo đảm có đủ ô trước khi ghi phần tử. Nếu mảng đã đầy, tập hợp tạo mảng lớn hơn, sao chép các phần tử hiện tại, rồi thêm phần tử mới vào vị trí `size`.

```java
private void ensureCapacity(int requiredCapacity) {
    if (requiredCapacity <= elements.length) {
        return;
    }

    int oldCapacity = elements.length;
    long candidateCapacity = oldCapacity == 0
        ? 1L
        : oldCapacity + (oldCapacity >> 1) + 1L;
    long newCapacity = Math.max(requiredCapacity, candidateCapacity);
    if (newCapacity > Integer.MAX_VALUE) {
        newCapacity = requiredCapacity;
    }

    elements = Arrays.copyOf(elements, (int) newCapacity);
}

public void add(E element) {
    ensureCapacity(size + 1);
    elements[size] = element;
    size++;
}
```

Ví dụ dùng hệ số tăng khoảng một lần rưỡi để giảm số lần cấp phát lại khi thêm nhiều phần tử. Đây là chính sách triển khai, không phải yêu cầu của `Iterator` hay `Iterable`. Một tập hợp có thể chọn hệ số tăng khác tùy yêu cầu về bộ nhớ và chi phí sao chép.

Thứ tự cập nhật rất quan trọng:

1. Bảo đảm mảng có ít nhất `size + 1` ô.
2. Ghi phần tử vào `elements[size]`.
3. Tăng `size` để đưa ô vừa ghi vào phạm vi logic.

Nếu tăng `size` trước khi bảo đảm sức chứa, tập hợp có thể công bố một phần tử chưa có ô lưu trữ. Nếu iterator chạy trong lúc `size` đã tăng nhưng phần tử chưa được ghi, nó có thể nhìn thấy trạng thái chưa hoàn chỉnh. Với truy cập đa luồng, các thao tác này còn cần cơ chế đồng bộ thích hợp; thứ tự lệnh đơn lẻ không tự làm tập hợp an toàn giữa các luồng.

## 4. Xóa phần tử và xử lý vùng trống

Khi xóa một phần tử ở giữa danh sách mảng, các phần tử phía sau thường được dịch sang trái để giữ thứ tự. Sau đó giảm `size` và xóa tham chiếu ở ô cuối cùng vừa trở thành vùng dự phòng.

```java
public E removeAt(int index) {
    checkIndex(index);
    E removed = elementAt(index);

    int elementsToMove = size - index - 1;
    if (elementsToMove > 0) {
        System.arraycopy(
            elements, index + 1, elements, index, elementsToMove
        );
    }

    elements[--size] = null;
    return removed;
}
```

Ví dụ xóa phần tử ở chỉ số 1:

```text
Trước:  [ An ] [ Bình ] [ Chi ] [ trống] [ trống]
size = 3, capacity = 5

Sau:    [ An ] [ Chi  ] [ null ] [ trống] [ trống]
size = 2, capacity = 5
```

Sức chứa vẫn là năm vì mảng chưa được thu nhỏ. Chỉ kích thước logic giảm từ ba xuống hai. Gán `null` vào ô cuối cùng giúp bỏ tham chiếu cũ để đối tượng đã bị xóa không bị giữ lại trong mảng một cách không cần thiết.

Khi xóa toàn bộ, có thể xóa các tham chiếu trong phạm vi logic rồi đặt `size` về không:

```java
public void clear() {
    Arrays.fill(elements, 0, size, null);
    size = 0;
}
```

Sau `clear()`, danh sách rỗng nhưng vẫn giữ sức chứa hiện có để có thể tái sử dụng các ô đó khi thêm phần tử mới. Nếu muốn thu hồi phần bộ nhớ dự phòng, tập hợp có thể cung cấp một thao tác riêng như `trimToSize()` để tạo mảng có độ dài bằng `size`. Đây là quyết định quản lý bộ nhớ của tập hợp, không phải công việc của iterator.

## 5. Cài đặt tập hợp mảng và iterator hoàn chỉnh

Ví dụ sau ghép các ý trên thành một lớp có thể biên dịch độc lập. Tập hợp sở hữu `elements`, `size` và thao tác quản lý sức chứa. Iterator sở hữu `cursor` và kiểm tra phiên bản cấu trúc để phát hiện thay đổi bên ngoài trong khi duyệt.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class DanhSachMang<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    public DanhSachMang() {
        this(4);
    }

    public DanhSachMang(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity must not be negative");
        }
        elements = new Object[initialCapacity];
    }

    public int size() {
        return size;
    }

    public int capacity() {
        return elements.length;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size] = element;
        size++;
        modCount++;
    }

    public E get(int index) {
        checkIndex(index);
        return elementAt(index);
    }

    public E removeAt(int index) {
        checkIndex(index);
        E removed = elementAt(index);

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

    public void clear() {
        Arrays.fill(elements, 0, size, null);
        size = 0;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new Itr();
    }

    private void ensureCapacity(int requiredCapacity) {
        if (requiredCapacity <= elements.length) {
            return;
        }

        int oldCapacity = elements.length;
        long candidateCapacity = oldCapacity == 0
            ? 1L
            : oldCapacity + (oldCapacity >> 1) + 1L;
        long newCapacity = Math.max(requiredCapacity, candidateCapacity);
        if (newCapacity > Integer.MAX_VALUE) {
            newCapacity = requiredCapacity;
        }

        elements = Arrays.copyOf(elements, (int) newCapacity);
    }

    private void checkIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("Index: " + index);
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    private final class Itr implements Iterator<E> {
        private int cursor;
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
            return elementAt(cursor++);
        }

        private void checkForComodification() {
            if (modCount != expectedModCount) {
                throw new ConcurrentModificationException();
            }
        }
    }
}
```

Lớp này không cài đặt `Iterator.remove()`, nên thao tác xóa qua iterator giữ hành vi mặc định không được hỗ trợ. Mã sử dụng có thể xóa qua `removeAt()` khi không có lượt duyệt đang hoạt động. Nếu muốn hỗ trợ xóa trong khi duyệt, iterator cần ghi nhớ chỉ số phần tử vừa trả về, gọi thao tác xóa của tập hợp, điều chỉnh `cursor` sau khi các phần tử dịch chuyển và cập nhật `expectedModCount`.

## 6. Cách đọc và hiểu trạng thái của một danh sách

Giả sử danh sách có `capacity = 8` và `size = 5`:

| Chỉ số | Nội dung | Thuộc tập hợp? |
| ---: | --- | --- |
| 0 | Phần tử A | Có |
| 1 | Phần tử B | Có |
| 2 | `null` (nếu được thêm hợp lệ) | Có |
| 3 | Phần tử D | Có |
| 4 | Phần tử E | Có |
| 5 | Ô dự phòng | Không |
| 6 | Ô dự phòng | Không |
| 7 | Ô dự phòng | Không |

Một số kết luận quan trọng:

- `size()` trả về 5, không phải 8.
- `capacity()` trả về 8.
- `get(5)` phải ném `IndexOutOfBoundsException`, dù chỉ số 5 nằm trong giới hạn vật lý của mảng.
- Iterator trả đúng năm phần tử, trong đó phần tử ở chỉ số 2 có thể là `null`.
- Thêm phần tử thứ sáu có thể dùng ô dự phòng mà không cần cấp phát mảng mới.

Đây là lý do mọi API công khai truy cập theo vị trí phải kiểm tra theo `size`, không kiểm tra theo `elements.length`. Sức chứa là chi tiết triển khai để quản lý bộ nhớ; kích thước logic mới mô tả nội dung mà tập hợp cam kết cung cấp.

## 7. Kiểm thử ranh giới giữa `size` và `capacity`

Kiểm thử cần xác nhận rằng iterator dừng ở kích thước logic ngay cả khi mảng còn ô trống. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DanhSachMangTest {
    @Test
    void iteratorChiDuyetDenSizeKhongDuyetHetCapacity() {
        DanhSachMang<String> danhSach = new DanhSachMang<>(8);
        danhSach.add("An");
        danhSach.add("Binh");

        assertEquals(2, danhSach.size());
        assertEquals(8, danhSach.capacity());

        Iterator<String> iterator = danhSach.iterator();
        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void themPhanTuTuSucChuaBangKhong() {
        DanhSachMang<Integer> danhSach = new DanhSachMang<>(0);
        assertEquals(0, danhSach.capacity());

        danhSach.add(10);

        assertEquals(1, danhSach.size());
        assertTrue(danhSach.capacity() >= danhSach.size());
        assertEquals(Integer.valueOf(10), danhSach.get(0));
    }

    @Test
    void nullLaPhanTuHopLeVaKhongPhaiDauHieuKetThuc() {
        DanhSachMang<String> danhSach = new DanhSachMang<>(4);
        danhSach.add(null);
        danhSach.add("B");

        Iterator<String> iterator = danhSach.iterator();
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void xoaGiamSizeNhungKhongBatBuocGiamCapacity() {
        DanhSachMang<String> danhSach = new DanhSachMang<>(6);
        danhSach.add("An");
        danhSach.add("Binh");
        danhSach.add("Chi");

        int capacityTruocKhiXoa = danhSach.capacity();
        assertEquals("Binh", danhSach.removeAt(1));

        assertEquals(2, danhSach.size());
        assertEquals(capacityTruocKhiXoa, danhSach.capacity());
        assertEquals("Chi", danhSach.get(1));
    }

    @Test
    void thayDoiCauTrucKhiDuyetBiPhatHien() {
        DanhSachMang<String> danhSach = new DanhSachMang<>();
        danhSach.add("An");
        Iterator<String> iterator = danhSach.iterator();

        danhSach.add("Binh");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

Ngoài các kiểm thử trên, hãy kiểm tra chỉ số âm, chỉ số bằng `size`, xóa phần tử đầu và cuối, xóa toàn bộ rồi thêm lại, cũng như nhiều iterator được tạo ở các thời điểm khác nhau. Không khẳng định một sức chứa chính xác sau khi tăng nếu hệ số tăng là chi tiết nội bộ; chỉ cần xác nhận sức chứa đủ lớn để chứa `size` phần tử và iterator trả đúng chuỗi phần tử.

## 8. Lỗi thường gặp và nguyên tắc ghi nhớ

| Lỗi | Kết quả | Cách sửa |
| --- | --- | --- |
| Dùng `elements.length` làm giới hạn duyệt | Iterator đi vào các ô chưa thuộc tập hợp | Dùng `cursor < size` |
| Coi `null` là dấu kết thúc | Không thể duyệt tập hợp cho phép phần tử `null` | Dùng `size` để xác định phạm vi logic |
| Tăng `size` trước khi bảo đảm sức chứa | Có thể công bố vị trí chưa tồn tại | Mở rộng mảng trước, ghi phần tử rồi tăng `size` |
| Xóa nhưng không giảm `size` | Phần tử cũ vẫn nằm trong phạm vi logic | Dịch phần tử, giảm `size` và xóa tham chiếu cuối |
| Cho rằng xóa phần tử tự động giảm sức chứa | Nhầm lẫn quản lý nội dung với quản lý bộ nhớ | Giữ capacity hoặc thu nhỏ qua thao tác riêng |
| Không phát hiện thay đổi cấu trúc khi đang duyệt | Iterator có thể dùng vị trí không còn phù hợp | Công bố chính sách và cân nhắc fail-fast |

Khi thiết kế tập hợp mảng, hãy xem `size` là ranh giới của dữ liệu hợp lệ và `capacity` là nguồn lực lưu trữ sẵn có. Tập hợp duy trì hai giá trị đó; iterator chỉ dùng `size` để quyết định còn phần tử nào cần trả về. Sự phân biệt rõ ràng này giúp việc thêm, xóa, mở rộng mảng và duyệt tuần tự phối hợp với nhau mà không làm lộ các ô dự phòng cho mã khách hàng.
