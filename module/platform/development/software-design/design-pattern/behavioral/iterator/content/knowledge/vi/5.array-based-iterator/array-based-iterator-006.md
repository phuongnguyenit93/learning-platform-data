# Cài đặt remove() với dịch phần tử và điều chỉnh cursor

Khi một collection lưu phần tử trong mảng liên tục, xóa một phần tử ở giữa thường yêu cầu dịch các phần tử phía sau sang trái để lấp khoảng trống. Nếu collection cung cấp iterator có hỗ trợ `remove()`, iterator còn phải điều chỉnh trạng thái duyệt để phần tử tiếp theo không bị bỏ qua.

Hai phần việc này cần phối hợp chặt chẽ: collection chịu trách nhiệm thay đổi mảng và kích thước; iterator xác định phần tử được phép xóa, gọi thao tác xóa của collection rồi cập nhật cursor. Bài học này xây dựng một collection dựa trên mảng trong Java, hiện thực `Iterator.remove()` và phân tích các trường hợp biên thường gặp.

## 1. Cấu trúc của collection dựa trên mảng

Một collection tuyến tính dùng mảng thường quản lý ba thành phần:

- `elements`: mảng chứa dữ liệu.
- `size`: số phần tử thực tế đang được lưu.
- `capacity`: độ dài mảng, tức số ô có thể chứa trước khi cần mở rộng.

Trong Java, `capacity` chính là `elements.length`. Chỉ các vị trí từ `0` đến `size - 1` chứa phần tử hợp lệ. Các ô từ `size` trở đi là vùng trống dự phòng.

Ví dụ, mảng có capacity bằng 8 nhưng chỉ có 5 phần tử:

~~~text
index:       0    1    2    3    4    5    6    7
elements:   [A]  [B]  [C]  [D]  [E]  [ ]  [ ]  [ ]
size = 5
capacity = 8
~~~

Khi xóa phần tử tại index 2, phần tử C bị loại bỏ. D và E phải dịch trái một vị trí:

~~~text
Trước khi xóa:
index:       0    1    2    3    4    5    6    7
elements:   [A]  [B]  [C]  [D]  [E]  [ ]  [ ]  [ ]

Sau khi dịch trái:
index:       0    1    2    3    4    5    6    7
elements:   [A]  [B]  [D]  [E]  [ ]  [ ]  [ ]  [ ]
size = 4
capacity = 8
~~~

Mảng có độ dài không đổi trong thao tác này. Chỉ `size` giảm đi một; capacity vẫn bằng 8. Việc giữ lại vùng trống cho phép collection thêm phần tử về sau mà chưa cần cấp phát mảng mới.

## 2. Dịch phần tử khi xóa

Với phần tử cần xóa ở vị trí `index`, số phần tử cần dịch là:

`moved = size - index - 1`

Nếu `index` là phần tử cuối cùng, `moved` bằng 0 và không cần sao chép. Nếu phần tử nằm ở đầu mảng, gần như toàn bộ phần tử còn lại phải dịch sang trái.

Trong Java, `System.arraycopy` thực hiện sao chép một vùng mảng hiệu quả:

~~~java
int moved = size - index - 1;

if (moved > 0) {
    System.arraycopy(
        elements,
        index + 1,
        elements,
        index,
        moved
    );
}
~~~

Các tham số lần lượt là mảng nguồn, vị trí bắt đầu đọc, mảng đích, vị trí bắt đầu ghi và số phần tử cần sao chép. Nguồn và đích có thể là cùng một mảng; `System.arraycopy` xử lý trường hợp vùng nhớ chồng lấp.

Sau khi dịch, ô cuối cùng từng chứa phần tử hợp lệ vẫn còn tham chiếu cũ. Với mảng đối tượng, nên gán ô đó thành `null` để giải phóng tham chiếu và tránh giữ đối tượng không còn thuộc collection:

~~~java
elements[--size] = null;
~~~

Thứ tự thao tác rất quan trọng:

1. Dịch phần tử phía sau sang trái nếu có.
2. Giảm `size`.
3. Gán `null` vào ô vừa trở thành ô trống.
4. Cập nhật bộ đếm thay đổi cấu trúc nếu collection dùng chính sách fail-fast.

Ví dụ phương thức xóa nội bộ:

~~~java
private void removeAt(int index) {
    if (index < 0 || index >= size) {
        throw new IndexOutOfBoundsException("index: " + index);
    }

    int moved = size - index - 1;

    if (moved > 0) {
        System.arraycopy(elements, index + 1, elements, index, moved);
    }

    elements[--size] = null;
    modCount++;
}
~~~

Phương thức này không cần giảm capacity. Nó chỉ thay đổi vùng dữ liệu đang sử dụng. Độ phức tạp thời gian của thao tác xóa là `O(n - index)` vì cần dịch các phần tử nằm sau vị trí bị xóa; xóa phần tử cuối có chi phí dịch bằng `O(1)`.

## 3. Trạng thái iterator cho mảng

Iterator duyệt mảng cần biết vị trí tiếp theo và vị trí phần tử vừa trả về. Hai biến thường dùng là:

| Biến | Ý nghĩa |
|---|---|
| `cursor` | Index sẽ được trả về trong lần gọi `next()` tiếp theo. |
| `lastReturned` | Index được trả về gần nhất bởi `next()`; dùng để xác định phần tử `remove()` được phép xóa. |
| `expectedModCount` | Phiên bản cấu trúc mà iterator ghi nhận khi được tạo hoặc sau khi tự xóa phần tử. |

Giả sử collection chứa `[A, B, C, D]`. Khi iterator vừa được tạo:

~~~text
elements: [A] [B] [C] [D]
cursor = 0
lastReturned = -1
~~~

Sau `next()` đầu tiên, iterator trả về A và tăng cursor:

~~~text
elements: [A] [B] [C] [D]
             ^
cursor = 1
lastReturned = 0
~~~

`cursor` trỏ đến phần tử sẽ được trả về tiếp theo; `lastReturned` trỏ về A. Vì vậy, `remove()` có thể xóa A mà không cần tìm kiếm theo giá trị.

Khi `next()` chưa từng được gọi, `lastReturned` mang giá trị âm. Sau khi xóa thành công, đặt `lastReturned` trở lại -1 để ngăn việc xóa hai lần cho cùng một lần duyệt.

## 4. Vì sao cursor phải lùi về vị trí vừa xóa?

Đây là phần dễ gây lỗi nhất khi hiện thực iterator cho mảng.

Giả sử collection chứa `[A, B, C, D]`. Iterator đã gọi `next()` hai lần:

- Lần đầu trả về A, cursor chuyển từ 0 sang 1.
- Lần thứ hai trả về B, cursor chuyển từ 1 sang 2.
- `lastReturned` bằng 1.

Nếu gọi `remove()` để xóa B, collection dịch C và D sang trái:

~~~text
Trước khi xóa:
index:       0    1    2    3
elements:   [A]  [B]  [C]  [D]
cursor = 2
lastReturned = 1

Sau khi xóa B và dịch:
index:       0    1    2    3
elements:   [A]  [C]  [D]  [ ]
size = 3
~~~

Nếu giữ nguyên cursor bằng 2, lần `next()` tiếp theo sẽ trả về D. Phần tử C đã dịch vào index 1 nhưng bị bỏ qua.

Vì vậy, sau khi xóa phần tử ở `lastReturned`, phải đặt:

~~~java
cursor = lastReturned;
lastReturned = -1;
~~~

Lần `next()` tiếp theo đọc tại index 1 và trả về C. Cursor lại tăng lên 2 như bình thường.

Quy tắc này áp dụng cho mọi vị trí:

- Xóa phần tử đầu: cursor trở về 0.
- Xóa phần tử giữa: cursor trở về vị trí giữa vừa bị xóa.
- Xóa phần tử cuối: cursor trở về index cuối mới; khi đó cursor bằng size và `hasNext()` trả về false.

## 5. Hiện thực ArraySequence với iterator có remove()

Ví dụ dưới đây xây dựng collection tổng quát `ArraySequence<E>`. Dữ liệu được lưu trong `Object[]` để có thể chứa mọi kiểu tham chiếu. Phương thức `get()` chuyển kiểu tại một vị trí; `add()` mở rộng mảng khi cần; iterator hỗ trợ xóa bằng cách gọi phương thức xóa nội bộ.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class ArraySequence<E> implements Iterable<E> {
    private Object[] elements = new Object[8];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public E get(int index) {
        checkElementIndex(index);
        return elementAt(index);
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    private void ensureCapacity(int minCapacity) {
        if (minCapacity <= elements.length) {
            return;
        }

        int newCapacity = Math.max(elements.length * 2, minCapacity);
        Object[] expanded = new Object[newCapacity];
        System.arraycopy(elements, 0, expanded, 0, size);
        elements = expanded;
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    private void removeAt(int index) {
        checkElementIndex(index);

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

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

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
            return elementAt(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Cần gọi next() thành công trước khi remove()."
                );
            }

            ArraySequence.this.removeAt(lastReturned);

            // Phần tử phía sau đã dịch trái; đọc lại tại vị trí vừa xóa.
            cursor = lastReturned;

            // Mỗi lần next() thành công chỉ cho phép một lần remove().
            lastReturned = -1;

            // Chấp nhận thay đổi cấu trúc do chính iterator thực hiện.
            expectedModCount = modCount;
        }
    }
}
~~~

Một số điểm cần chú ý:

- `iterator()` tạo iterator mới, nên hai lượt duyệt có cursor độc lập.
- `next()` kiểm tra hết phần tử trước khi đọc và ném `NoSuchElementException` nếu không còn dữ liệu.
- `remove()` ném `IllegalStateException` nếu chưa có phần tử hợp lệ để xóa.
- Phương thức xóa nội bộ chịu trách nhiệm dịch mảng, giảm size, xóa tham chiếu cũ và tăng `modCount`.
- Iterator cập nhật `expectedModCount` sau khi tự xóa để lần duyệt tiếp theo tiếp tục hợp lệ.
- Nếu collection được thêm phần tử từ bên ngoài, phiên bản cấu trúc không khớp và iterator fail-fast.

`modCount` ở đây tăng khi thêm hoặc xóa phần tử. Đây là thay đổi cấu trúc. Nếu collection bổ sung phương thức thay thế giá trị tại một vị trí mà không làm thay đổi số lượng hoặc thứ tự phần tử, thông thường không cần tăng bộ đếm cấu trúc.

## 6. Theo dõi một lượt duyệt có xóa

Cho mảng ban đầu `[10, 20, 30, 40]` và điều kiện xóa các số chẵn lớn hơn 10. Iterator đi qua từng phần tử:

| Bước | Thao tác | Mảng sau thao tác | cursor | lastReturned |
|---:|---|---|---:|---:|
| 1 | `next()` trả 10 | [10, 20, 30, 40] | 1 | 0 |
| 2 | `next()` trả 20 | [10, 20, 30, 40] | 2 | 1 |
| 3 | `remove()` xóa 20 | [10, 30, 40] | 1 | -1 |
| 4 | `next()` trả 30 | [10, 30, 40] | 2 | 1 |
| 5 | `remove()` xóa 30 | [10, 40] | 1 | -1 |
| 6 | `next()` trả 40 | [10, 40] | 2 | 1 |
| 7 | `remove()` xóa 40 | [10] | 1 | -1 |
| 8 | `hasNext()` | [10] | 1 | -1 |

Mã client:

~~~java
ArraySequence<Integer> values = new ArraySequence<>();
values.add(10);
values.add(20);
values.add(30);
values.add(40);

Iterator<Integer> iterator = values.iterator();

while (iterator.hasNext()) {
    int value = iterator.next();

    if (value % 2 == 0 && value != 10) {
        iterator.remove();
    }
}

for (int i = 0; i < values.size(); i++) {
    System.out.println(values.get(i));
}
// 10
~~~

Việc xóa nhiều phần tử liên tiếp là một bài kiểm tra quan trọng. Sau mỗi lần dịch mảng, cursor phải quay lại vị trí vừa xóa để kiểm tra phần tử mới dịch vào. Nếu không, thuật toán có thể bỏ sót những phần tử thỏa điều kiện nằm cạnh nhau.

## 7. Các trường hợp biên cần xử lý

| Trường hợp | Hành vi mong đợi |
|---|---|
| Mảng rỗng | `hasNext()` trả false; `next()` ném `NoSuchElementException`. |
| Chưa gọi `next()` | `remove()` ném `IllegalStateException`. |
| Gọi `remove()` hai lần liên tiếp | Lần thứ hai ném `IllegalStateException`. |
| Xóa phần tử đầu | Cursor trở về 0 để đọc phần tử kế tiếp đã dịch trái. |
| Xóa phần tử giữa | Cursor trở về index vừa xóa để không bỏ qua phần tử. |
| Xóa phần tử cuối | Size giảm; cursor bằng size mới và lượt duyệt có thể kết thúc. |
| Xóa nhiều phần tử liên tiếp | Mỗi phần tử mới dịch vào vị trí xóa vẫn được kiểm tra. |
| Collection thêm phần tử từ bên ngoài | Iterator fail-fast khi phát hiện modCount không khớp. |
| Hai iterator cùng duyệt | Mỗi iterator có cursor riêng; iterator còn lại có thể fail-fast sau khi một iterator xóa. |

Một lỗi thường gặp là chỉ kiểm tra trường hợp xóa ở giữa mà quên phần tử đầu hoặc cuối. Hãy xác nhận rằng công thức `moved = size - index - 1` cho ra 0 khi xóa phần tử cuối, và thao tác gán `elements[--size] = null` luôn xóa đúng ô cuối sau khi dịch.

Một lỗi khác là quên đặt `lastReturned` về trạng thái không hợp lệ sau khi xóa. Khi đó, client có thể gọi `remove()` liên tiếp và vô tình xóa phần tử kế tiếp dù chưa gọi `next()` để nhận nó.

## 8. Kiểm thử bằng JUnit 5

Các kiểm thử nên tập trung vào kết quả dữ liệu và trạng thái giao thức iterator. Ví dụ dưới đây giả định lớp `ArraySequence<E>` ở trên nằm trong cùng package với test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class ArraySequenceTest {
    @Test
    void emptySequenceHasNoNextElement() {
        ArraySequence<Integer> values = new ArraySequence<>();
        Iterator<Integer> iterator = values.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeMiddleAndContinueAtShiftedElement() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("A");
        values.add("B");
        values.add("C");
        values.add("D");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(3, values.size());
        assertEquals("A", values.get(0));
        assertEquals("C", values.get(1));
        assertEquals("D", values.get(2));
        assertEquals("C", iterator.next());
    }

    @Test
    void removeAdjacentMatchesWithoutSkipping() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(2);
        values.add(4);
        values.add(6);
        values.add(7);

        Iterator<Integer> iterator = values.iterator();

        while (iterator.hasNext()) {
            if (iterator.next() % 2 == 0) {
                iterator.remove();
            }
        }

        assertEquals(1, values.size());
        assertEquals(7, values.get(0));
    }

    @Test
    void removeBeforeNextIsIllegal() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(1);

        Iterator<Integer> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void cannotRemoveTwiceAfterOneNext() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(1);

        Iterator<Integer> iterator = values.iterator();
        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void externalStructuralChangeIsDetected() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(1);
        values.add(2);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(1, iterator.next());

        values.add(3);

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void removeLastElementEndsIteration() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(10);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(10, iterator.next());
        iterator.remove();

        assertEquals(0, values.size());
        assertFalse(iterator.hasNext());
    }
}
~~~

Các ca kiểm thử này xác nhận:

- Collection rỗng tuân thủ hợp đồng `hasNext()` và `next()`.
- Xóa ở giữa dịch đúng phần tử và cursor tiếp tục tại phần tử vừa dịch.
- Xóa các phần tử kề nhau không bỏ sót dữ liệu.
- Iterator ngăn gọi `remove()` sai trạng thái.
- Thay đổi cấu trúc từ bên ngoài được phát hiện.
- Xóa phần tử cuối làm lượt duyệt kết thúc đúng.

Khi mở rộng collection, hãy bổ sung kiểm thử cho mở rộng capacity, phần tử null nếu API cho phép, xóa đầu mảng, và nhiều iterator cùng tồn tại. Không nên dựa vào `ConcurrentModificationException` để đồng bộ nhiều thread; `modCount` chỉ là cơ chế phát hiện lỗi best-effort.

## 9. Độ phức tạp và lựa chọn cấu trúc dữ liệu

Với mảng liên tục, thao tác xóa phải dịch các phần tử phía sau. Nếu xóa ở index `i` trong collection có `n` phần tử, số phần tử cần dịch là `n - i - 1`.

| Vị trí xóa | Số phần tử phải dịch | Chi phí |
|---|---:|---|
| Phần tử cuối | 0 | `O(1)` |
| Phần tử giữa | Phụ thuộc số phần tử phía sau | `O(n)` trong trường hợp tổng quát |
| Phần tử đầu | `n - 1` | `O(n)` |

Ưu điểm của mảng là truy cập theo chỉ số nhanh và dữ liệu liên tục trong bộ nhớ. Nhược điểm là xóa ở đầu hoặc giữa cần dịch phần tử. Nếu ứng dụng thường xuyên xóa ở đầu danh sách, cấu trúc như danh sách liên kết hoặc deque có thể phù hợp hơn, tùy yêu cầu truy cập và chi phí bộ nhớ.

Dù cấu trúc dữ liệu bên trong khác nhau, hợp đồng Iterator vẫn có thể giữ nguyên. Client gọi `next()` để nhận phần tử và `remove()` để yêu cầu xóa phần tử vừa nhận; collection và iterator phối hợp thực hiện chi tiết cập nhật cấu trúc.

## 10. Checklist hoàn thiện array-based iterator

Trước khi hoàn tất iterator cho collection dùng mảng, hãy xác nhận:

1. `size` luôn biểu diễn số phần tử hợp lệ, không phải capacity của mảng.
2. Thao tác xóa dịch đúng vùng từ `index + 1` đến phần tử cuối đang dùng.
3. Ô cuối sau khi giảm size được gán `null` để giải phóng tham chiếu.
4. `cursor` quay về `lastReturned` sau khi xóa để không bỏ qua phần tử vừa dịch.
5. `lastReturned` được vô hiệu hóa sau khi xóa và chỉ được đặt lại bởi `next()` thành công.
6. `expectedModCount` được cập nhật sau thay đổi do chính iterator thực hiện.
7. Các trường hợp xóa đầu, giữa, cuối, xóa liên tiếp và thay đổi từ bên ngoài đã được kiểm thử.

Khi xóa trong mảng, việc dịch phần tử chỉ là một nửa của bài toán. Iterator còn phải giữ đúng vị trí duyệt sau khi dữ liệu thay đổi. Phối hợp đúng giữa `removeAt()`, `cursor` và `lastReturned` giúp collection duy trì thứ tự phần tử, không bỏ sót dữ liệu và tuân thủ hợp đồng `Iterator.remove()`.

