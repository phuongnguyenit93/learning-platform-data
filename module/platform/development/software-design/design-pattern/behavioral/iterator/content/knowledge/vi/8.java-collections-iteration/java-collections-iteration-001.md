# Duyệt List và phân biệt chỉ số danh sách với trạng thái iterator

Trong Java, `List<E>` cho phép truy cập phần tử bằng chỉ số, còn `ListIterator<E>` duyệt danh sách bằng một con trỏ nằm **giữa hai phần tử**. Chỉ số của danh sách xác định vị trí của một phần tử; con trỏ iterator xác định vị trí mà lượt duyệt sẽ tiếp tục. Hai khái niệm liên quan với nhau nhưng không phải là một.

Nếu nhầm con trỏ iterator với chỉ số phần tử, mã có thể đọc sai phần tử, bỏ qua phần tử sau khi xóa hoặc chèn, hoặc lặp lại một phần tử khi chuyển giữa `next()` và `previous()`. Hiểu vị trí con trỏ là điều kiện để dùng đúng `ListIterator`, đặc biệt khi cần duyệt hai chiều hoặc thay đổi danh sách trong lúc duyệt.

Sau bài học này, bạn có thể:

- Phân biệt chỉ số phần tử trong `List` với vị trí con trỏ của `ListIterator`.
- Dự đoán kết quả của `next()`, `previous()`, `nextIndex()` và `previousIndex()`.
- Tạo iterator bắt đầu tại một chỉ số bất kỳ, kể cả vị trí sau phần tử cuối.
- Dùng `add()`, `remove()` và `set()` mà không làm sai vị trí duyệt.
- Chọn cách duyệt phù hợp với `ArrayList` hoặc `LinkedList` và kiểm thử các trường hợp biên.

## 1. Chỉ số trỏ đến phần tử, con trỏ nằm giữa phần tử

Một danh sách có `size()` phần tử sử dụng các chỉ số từ `0` đến `size() - 1`. Ví dụ, danh sách `[A, B, C, D]` có bốn phần tử với các chỉ số `0`, `1`, `2` và `3`.

`ListIterator` có năm vị trí con trỏ cho danh sách đó: trước `A`, giữa `A` và `B`, giữa `B` và `C`, giữa `C` và `D`, và sau `D`. Có thể biểu diễn như sau:

```text
Danh sách:       [ A ]   [ B ]   [ C ]   [ D ]
Con trỏ:        ^       ^       ^       ^       ^
nextIndex():    0       1       2       3       4
previousIndex(): -1      0       1       2       3
```

Con trỏ ở vị trí `k` có nghĩa là:

- `next()` sẽ trả về phần tử tại chỉ số `k`, nếu `k < size()`.
- `previous()` sẽ trả về phần tử tại chỉ số `k - 1`, nếu `k > 0`.
- `nextIndex()` trả về chỉ số của phần tử sẽ được trả về bởi `next()`.
- `previousIndex()` trả về chỉ số của phần tử sẽ được trả về bởi `previous()`.

Do đó, chỉ số phần tử hợp lệ nằm trong `[0, size - 1]`, còn vị trí con trỏ hợp lệ nằm trong `[0, size]`. Giá trị `nextIndex()` có thể bằng `size()` và `previousIndex()` có thể bằng `-1`; đó là những kết quả hợp lệ ở hai đầu danh sách.

| Vị trí con trỏ | `nextIndex()` | `previousIndex()` | Có thể gọi `next()`? | Có thể gọi `previous()`? |
| --- | ---: | ---: | --- | --- |
| Trước phần tử đầu tiên | 0 | -1 | Có nếu danh sách không rỗng | Không |
| Giữa phần tử thứ nhất và thứ hai | 1 | 0 | Có nếu còn phần tử phía trước | Có |
| Sau phần tử cuối cùng | `size()` | `size() - 1` | Không | Có nếu danh sách không rỗng |

## 2. `next()` và `previous()` di chuyển con trỏ như thế nào?

Giả sử con trỏ đang ở vị trí `1`, tức là nằm giữa `A` và `B`:

```text
Trước khi gọi next():
[ A ]   ^   [ B ]   [ C ]
        cursor = 1

next() trả về B:
[ A ]   [ B ]   ^   [ C ]
                cursor = 2

previous() trả về B:
[ A ]   ^   [ B ]   [ C ]
        cursor = 1
```

`next()` trả về phần tử ngay sau con trỏ rồi di chuyển con trỏ sang phải một vị trí. `previous()` di chuyển con trỏ sang trái một vị trí rồi trả về phần tử ngay sau vị trí mới đó. Vì vậy, nếu gọi `next()` rồi gọi `previous()` ngay sau đó mà danh sách không thay đổi, hai lời gọi sẽ trả về cùng một phần tử.

Ví dụ:

```java
List<String> names = Arrays.asList("A", "B", "C");
ListIterator<String> iterator = names.listIterator(1);

System.out.println(iterator.next()); // B
System.out.println(iterator.previous()); // B
System.out.println(iterator.nextIndex()); // 1
```

Sau lời gọi `previous()`, con trỏ trở lại vị trí ban đầu. Nếu chỉ nhìn vào giá trị phần tử được trả về mà quên con trỏ di chuyển, ta dễ cho rằng `previous()` đã chọn phần tử khác. Hãy theo dõi vị trí con trỏ trước và sau mỗi thao tác để dự đoán chính xác lượt duyệt.

## 3. Bắt đầu duyệt tại một chỉ số bất kỳ

`List` cung cấp `listIterator()` để bắt đầu ở đầu danh sách và `listIterator(int index)` để bắt đầu tại vị trí con trỏ được chỉ định.

```java
List<String> names = Arrays.asList("An", "Binh", "Chi", "Dung");

ListIterator<String> fromStart = names.listIterator();
ListIterator<String> fromMiddle = names.listIterator(2);
ListIterator<String> fromEnd = names.listIterator(names.size());
```

Với danh sách trên:

- `fromStart` đặt con trỏ trước `An`; `nextIndex()` là `0`.
- `fromMiddle` đặt con trỏ trước `Chi`; `nextIndex()` là `2`.
- `fromEnd` đặt con trỏ sau `Dung`; `nextIndex()` là `4`, `previousIndex()` là `3`.

Chỉ số truyền vào `listIterator(index)` là vị trí con trỏ, nên miền giá trị hợp lệ là từ `0` đến `size()` (bao gồm `size()`). Giá trị `size()` có nghĩa là bắt đầu sau phần tử cuối cùng. Giá trị âm hoặc lớn hơn `size()` làm phương thức ném `IndexOutOfBoundsException`.

Ví dụ xử lý phần tử từ vị trí thứ ba trở đi:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi", "Dung");
ListIterator<String> iterator = names.listIterator(2);

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Chi
// Dung
```

Nếu muốn duyệt ngược từ cuối danh sách, tạo iterator tại `size()` rồi gọi `previous()`:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi");
ListIterator<String> iterator = names.listIterator(names.size());

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// Chi
// Binh
// An
```

## 4. Chỉ số của List không phải trạng thái của iterator

`list.get(index)` truy cập một phần tử theo chỉ số của danh sách. Nó không đọc hoặc di chuyển con trỏ của một iterator đang tồn tại. Ngược lại, `iterator.next()` lấy phần tử tại vị trí con trỏ rồi di chuyển con trỏ; nó không yêu cầu mã khách hàng quản lý chỉ số.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(names.get(1));      // Binh
System.out.println(iterator.next());   // An
System.out.println(iterator.nextIndex()); // 2
```

Sau `names.get(1)`, iterator vẫn ở đầu danh sách. Hai cơ chế truy cập hoạt động độc lập. Không nên dùng một biến chỉ số bên ngoài để giả định hoặc sửa trạng thái nội bộ của iterator.

Sự khác biệt này cũng ảnh hưởng đến hiệu năng:

| Cách duyệt | `ArrayList` | `LinkedList` |
| --- | --- | --- |
| `get(i)` cho từng chỉ số trong vòng lặp | O(n) tổng thể | Có thể O(n²) tổng thể vì mỗi lần truy cập phải đi qua các nút |
| Duyệt bằng `Iterator` hoặc `for-each` | O(n) tổng thể | O(n) tổng thể |
| Duyệt hai chiều bằng `ListIterator` | O(n) tổng thể | O(n) tổng thể |
| Truy cập trực tiếp một chỉ số bất kỳ | O(1) | O(n) |

Với `LinkedList`, `ListIterator` có thể giữ vị trí nút và đi tiếp hoặc đi lùi qua liên kết. Nếu thuật toán cần duyệt tuần tự, hãy dùng iterator thay vì lặp `get(i)`.

## 5. Thay đổi danh sách trong khi duyệt

`ListIterator` có các thao tác cập nhật danh sách tại vị trí con trỏ. Chúng được thiết kế để phối hợp với trạng thái lượt duyệt:

- `add(E e)` chèn phần tử tại vị trí con trỏ. Phần tử mới nằm trước phần tử mà `next()` sẽ trả về và sau phần tử mà `previous()` sẽ trả về. Con trỏ di chuyển đến sau phần tử vừa chèn.
- `remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Mỗi lần di chuyển chỉ cho phép một lần xóa tương ứng.
- `set(E e)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()` mà không di chuyển con trỏ.

Ví dụ chuẩn hóa tên và xóa phần tử rỗng trong lúc duyệt:

```java
List<String> names = new ArrayList<>(
    Arrays.asList(" An ", "Binh", "", "Chi ")
);
ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    String normalized = name.trim();

    if (normalized.isEmpty()) {
        iterator.remove();
    } else {
        iterator.set(normalized);
    }
}

System.out.println(names); // [An, Binh, Chi]
```

Ở đây, `next()` trả về phần tử rồi đặt con trỏ sau phần tử đó. `set()` thay giá trị tại vị trí vừa đọc; `remove()` xóa phần tử vừa đọc và điều chỉnh con trỏ để phần tử tiếp theo không bị bỏ qua.

Hướng di chuyển ngay trước khi xóa quyết định cách chỉ số con trỏ được điều chỉnh. Nếu phần tử vừa trả về đến từ `next()`, phần tử đó nằm bên trái con trỏ; xóa nó làm con trỏ lùi một vị trí số học. Nếu phần tử vừa trả về đến từ `previous()`, phần tử đó nằm bên phải con trỏ; xóa nó giữ nguyên chỉ số con trỏ, còn phần tử kế tiếp dịch vào vị trí đó.

### Con trỏ sau khi thêm, xóa và thay thế

Với danh sách `[A, B, C]` và con trỏ ban đầu trước `B` (vị trí `1`):

| Thao tác | Danh sách sau thao tác | Vị trí con trỏ sau thao tác |
| --- | --- | --- |
| `add("X")` | `[A, X, B, C]` | Sau `X`, trước `B` (vị trí `2`) |
| `next()` trả `B`, rồi `remove()` | `[A, C]` | Trước `C` (vị trí `1`) |
| `next()` trả `B`, rồi `set("BB")` | `[A, BB, C]` | Sau `BB`, trước `C` (vị trí `2`) |

Hãy chú ý rằng `remove()` không xóa phần tử tại `nextIndex()` một cách tùy ý. Nó xóa phần tử được trả về gần nhất. Đây là điểm khác biệt quan trọng giữa thao tác theo chỉ số như `list.remove(index)` và thao tác theo trạng thái iterator như `iterator.remove()`.

## 6. Quy tắc trạng thái của `ListIterator`

`remove()` và `set()` phụ thuộc vào phần tử được trả về gần nhất. Chúng không thể dùng chỉ vì con trỏ đang nằm tại một vị trí nào đó.

- Trước lần gọi `next()` hoặc `previous()` đầu tiên, chưa có phần tử nào được trả về; `remove()` và `set()` không hợp lệ.
- Sau một lần `next()` hoặc `previous()`, có thể gọi `set()` để thay phần tử vừa trả về.
- Sau lần di chuyển đó, có thể gọi `remove()` để xóa phần tử vừa trả về.
- Sau khi gọi `remove()` hoặc `add()`, không thể gọi `remove()` hoặc `set()` dựa trên phần tử trước đó; cần có một lần `next()` hoặc `previous()` mới.
- Có thể gọi `set()` nhiều lần sau cùng một lần `next()` hoặc `previous()`, miễn là chưa có `add()` hoặc `remove()` xen giữa.

Gọi thao tác không hợp lệ sẽ ném `IllegalStateException`. Ngoài ra, một số danh sách không hỗ trợ cập nhật; khi đó `add()`, `remove()` hoặc `set()` có thể ném `UnsupportedOperationException`.

Không phải mọi `List` đều có thể sửa đổi. `List.of(...)` tạo danh sách không sửa đổi; `Arrays.asList(...)` cho phép thay thế phần tử bằng `set()` nhưng không cho thêm hoặc xóa phần tử. Nếu cần thêm và xóa, có thể tạo `ArrayList` mới như trong ví dụ.

## 7. Thay đổi ngoài iterator và duyệt đồng thời

Với các danh sách thông thường như `ArrayList` và `LinkedList`, thay đổi cấu trúc danh sách trực tiếp trong khi iterator đang hoạt động có thể làm iterator fail-fast và ném `ConcurrentModificationException` ở một thao tác tiếp theo.

Ví dụ dễ gây lỗi:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("An")) {
        names.remove(name); // Thay đổi cấu trúc ngoài iterator
    }
}
```

Nếu cần xóa phần tử đang duyệt, dùng `iterator.remove()` hoặc `ListIterator.remove()`. Nếu cần chèn tại vị trí hiện tại, dùng `ListIterator.add()`. Cách này cho phép iterator điều chỉnh trạng thái của chính nó theo thao tác.

Fail-fast chỉ là cơ chế phát hiện lỗi theo hướng best-effort; nó không phải khóa và không bảo đảm an toàn khi nhiều luồng cùng truy cập. Nếu một luồng sửa danh sách trong khi luồng khác duyệt, hãy đồng bộ hóa thao tác hoặc chọn cấu trúc dữ liệu đồng thời có chính sách duyệt phù hợp. `hasNext()` trả về `true` không khóa danh sách để bảo đảm `next()` chắc chắn thành công sau đó.

## 8. Kiểm thử chỉ số và trạng thái con trỏ

Kiểm thử tốt nên xác nhận cả phần tử được trả về và vị trí con trỏ sau từng thao tác. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorPositionTest {
    @Test
    void nextVaPreviousDiChuyenConTro() {
        List<String> list = Arrays.asList("A", "B", "C");
        ListIterator<String> iterator = list.listIterator(1);

        assertEquals(1, iterator.nextIndex());
        assertEquals(0, iterator.previousIndex());
        assertEquals("B", iterator.next());
        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("B", iterator.previous());
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void coTheBatDauTaiCuoiDanhSach() {
        List<String> list = Arrays.asList("A", "B");
        ListIterator<String> iterator = list.listIterator(list.size());

        assertFalse(iterator.hasNext());
        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("B", iterator.previous());
        assertEquals("A", iterator.previous());
        assertFalse(iterator.hasPrevious());
    }

    @Test
    void addVaRemoveCapNhatConTroDungCach() {
        List<String> list = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = list.listIterator(1);

        iterator.add("X");
        assertEquals(Arrays.asList("A", "X", "B", "C"), list);
        assertEquals(2, iterator.nextIndex());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("A", "X", "C"), list);
        assertEquals("C", iterator.next());
    }

    @Test
    void setThayPhanTuGanNhatMaKhongDiChuyenConTro() {
        List<String> list = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = list.listIterator();

        assertEquals("A", iterator.next());
        int cursorBeforeSet = iterator.nextIndex();
        iterator.set("AA");

        assertEquals(Arrays.asList("AA", "B"), list);
        assertEquals(cursorBeforeSet, iterator.nextIndex());
    }

    @Test
    void thaoTacSaiTrangThaiBiTuChoi() {
        List<String> list = new ArrayList<>(Arrays.asList("A"));
        ListIterator<String> iterator = list.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("X"));

        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("Y"));
    }

    @Test
    void danhSachRongKhongCoPhanTuDeDuyet() {
        List<String> list = new ArrayList<>();
        ListIterator<String> iterator = list.listIterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertEquals(0, iterator.nextIndex());
        assertEquals(-1, iterator.previousIndex());
    }
}
```

Ngoài các kiểm thử trên, hãy kiểm tra `listIterator(-1)` và `listIterator(size() + 1)` ném `IndexOutOfBoundsException`, duyệt danh sách chỉ có một phần tử, và việc thay đổi danh sách ngoài iterator theo đúng chính sách của collection. Khi kiểm thử `ListIterator`, đừng chỉ so sánh nội dung cuối cùng của danh sách; hãy kiểm tra `nextIndex()` và `previousIndex()` để phát hiện lỗi dịch chuyển con trỏ.

## 9. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi `nextIndex()` là chỉ số phần tử cuối cùng đã đọc | Dễ đọc hoặc xóa nhầm phần tử | Nhớ rằng đây là chỉ số phần tử mà `next()` sẽ trả về |
| Cho rằng con trỏ chỉ có vị trí từ `0` đến `size() - 1` | Bỏ sót vị trí hợp lệ sau phần tử cuối | Cho phép con trỏ ở vị trí `size()` |
| Gọi `previous()` rồi nghĩ con trỏ không đổi | Có thể lặp lại hoặc bỏ qua phần tử trong lượt duyệt hai chiều | Cập nhật mô hình con trỏ sau từng lần di chuyển |
| Dùng `list.remove(index)` trong lúc iterator đang chạy | Có thể làm iterator fail-fast | Dùng `iterator.remove()` hoặc `ListIterator.remove()` |
| Dùng `get(i)` lặp lại trên `LinkedList` | Có thể tạo tổng chi phí O(n²) | Duyệt bằng iterator |
| Gọi `remove()` hoặc `set()` khi chưa có phần tử được trả về | Nhận `IllegalStateException` | Gọi `next()` hoặc `previous()` trước |
| Giả định mọi `List` đều sửa đổi được | Có thể nhận `UnsupportedOperationException` | Kiểm tra khả năng sửa đổi của danh sách và chọn triển khai phù hợp |

Khi làm việc với `List`, hãy xem chỉ số là địa chỉ của một phần tử và xem con trỏ `ListIterator` là ranh giới giữa phần đã duyệt và phần chưa duyệt. `next()` và `previous()` di chuyển ranh giới đó; `nextIndex()` và `previousIndex()` mô tả hai phần tử ở hai phía; còn `add()`, `remove()` và `set()` cập nhật danh sách theo trạng thái lượt duyệt. Nắm được mối quan hệ này giúp duyệt hai chiều và sửa danh sách một cách chính xác.
