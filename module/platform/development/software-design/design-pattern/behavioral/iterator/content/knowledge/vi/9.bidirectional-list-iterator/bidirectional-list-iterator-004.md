# `IndexOutOfBoundsException` và `NoSuchElementException` theo từng thao tác `ListIterator`

Trong chương **Duyệt hai chiều và chỉnh sửa bằng `ListIterator<E>`** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta cần xác định chính xác thao tác nào báo `IndexOutOfBoundsException` và thao tác nào báo `NoSuchElementException`. Hai ngoại lệ này thường xuất hiện khi làm việc với chỉ số và ranh giới duyệt, nhưng chúng biểu thị hai lỗi khác nhau: chỉ số khởi tạo nằm ngoài phạm vi hợp lệ, hoặc iterator được yêu cầu di chuyển khi không còn phần tử theo hướng đó.

`ListIterator<E>` mở rộng `Iterator<E>` cho danh sách. Nó có thể duyệt tiến, duyệt lùi và hỗ trợ một số thao tác cập nhật tại vị trí con trỏ. Để xử lý đúng ngoại lệ, trước hết hãy hiểu con trỏ của `ListIterator` nằm giữa các phần tử và xác định các chỉ số mà nó báo.

## 1. Con trỏ của `ListIterator` nằm giữa các phần tử

Với danh sách có ba phần tử `A`, `B`, `C`, có bốn vị trí con trỏ hợp lệ:

```text
Vị trí 0       Vị trí 1       Vị trí 2       Vị trí 3
   ^              ^              ^              ^
   |              |              |              |
   A       B      C
```

Mỗi vị trí là một khe giữa các phần tử, kể cả trước phần tử đầu tiên và sau phần tử cuối cùng. Nếu con trỏ đang ở vị trí `i`:

- `nextIndex()` trả về `i`, tức chỉ số của phần tử mà `next()` sẽ trả về nếu còn phần tử.
- `previousIndex()` trả về `i - 1`, tức chỉ số của phần tử mà `previous()` sẽ trả về nếu còn phần tử.
- `next()` lấy phần tử bên phải con trỏ rồi dịch con trỏ sang phải.
- `previous()` lấy phần tử bên trái con trỏ rồi dịch con trỏ sang trái.

Với danh sách có kích thước `n`, vị trí con trỏ hợp lệ chạy từ `0` đến `n`, bao gồm cả hai đầu. Ở vị trí `0`, không có phần tử phía trước; ở vị trí `n`, không có phần tử phía sau.

## 2. `IndexOutOfBoundsException` khi tạo `ListIterator` tại chỉ số không hợp lệ

Phương thức `List.listIterator(int index)` tạo iterator với vị trí bắt đầu tại `index`. Chỉ số này là vị trí con trỏ, không phải chỉ số của một phần tử cần lấy. Vì vậy, phạm vi hợp lệ là:

\[
0 \leq index \leq list.size()
\]

Ví dụ, danh sách có ba phần tử thì các chỉ số bắt đầu hợp lệ là `0`, `1`, `2`, `3`. Chỉ số `3` hợp lệ vì nó đặt con trỏ sau phần tử cuối cùng; iterator ở đó không có phần tử tiếp theo nhưng vẫn có thể duyệt lùi.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

ListIterator<String> atStart = names.listIterator(0); // Hợp lệ
ListIterator<String> atMiddle = names.listIterator(1); // Hợp lệ
ListIterator<String> atEnd = names.listIterator(3); // Hợp lệ

names.listIterator(-1); // IndexOutOfBoundsException
names.listIterator(4);  // IndexOutOfBoundsException
```

Quy tắc tổng quát: `index < 0` hoặc `index > list.size()` làm `listIterator(index)` ném `IndexOutOfBoundsException`. Giá trị bằng `size()` được chấp nhận.

Điểm dễ nhầm là `listIterator(3)` với danh sách có ba phần tử hoàn toàn hợp lệ, trong khi `list.get(3)` không hợp lệ. `get(index)` yêu cầu chỉ số của một phần tử hiện có, nên phạm vi là `0` đến `size() - 1`. `listIterator(index)` yêu cầu một vị trí con trỏ, nên còn có thêm vị trí `size()` ở cuối danh sách.

## 3. `NoSuchElementException` khi di chuyển vượt ranh giới

Sau khi tạo iterator hợp lệ, các thao tác di chuyển sẽ báo `NoSuchElementException` nếu không có phần tử theo hướng được yêu cầu:

- `next()` ném `NoSuchElementException` khi `hasNext()` là `false`.
- `previous()` ném `NoSuchElementException` khi `hasPrevious()` là `false`.

Ví dụ:

```java
List<String> names = List.of("An", "Bình", "Chi");

ListIterator<String> atStart = names.listIterator();
atStart.previous(); // NoSuchElementException: không có phần tử phía trước

ListIterator<String> atEnd = names.listIterator(names.size());
atEnd.next(); // NoSuchElementException: không có phần tử phía sau
```

Hai lời gọi trên khác với việc tạo iterator tại chỉ số không hợp lệ. Iterator đã được tạo thành công; lỗi xảy ra khi yêu cầu lấy một phần tử không tồn tại theo hướng di chuyển.

## 4. Bảng ngoại lệ theo từng thao tác

| Thao tác | Điều kiện | Kết quả hoặc ngoại lệ |
|---|---|---|
| `list.listIterator(index)` | `0 <= index <= size` | Tạo iterator tại vị trí `index`. |
| `list.listIterator(index)` | `index < 0` hoặc `index > size` | `IndexOutOfBoundsException`. |
| `hasNext()` | Có phần tử bên phải con trỏ | Trả về `true`. |
| `hasNext()` | Không có phần tử bên phải con trỏ | Trả về `false`. |
| `next()` | Có phần tử bên phải con trỏ | Trả về phần tử và tiến con trỏ. |
| `next()` | Không có phần tử bên phải con trỏ | `NoSuchElementException`. |
| `hasPrevious()` | Có phần tử bên trái con trỏ | Trả về `true`. |
| `hasPrevious()` | Không có phần tử bên trái con trỏ | Trả về `false`. |
| `previous()` | Có phần tử bên trái con trỏ | Trả về phần tử và lùi con trỏ. |
| `previous()` | Không có phần tử bên trái con trỏ | `NoSuchElementException`. |
| `nextIndex()` | Ở bất kỳ vị trí hợp lệ nào | Trả về chỉ số phần tử kế tiếp; có thể bằng `size`. |
| `previousIndex()` | Ở bất kỳ vị trí hợp lệ nào | Trả về chỉ số phần tử trước đó; có thể bằng `-1`. |

`hasNext()` và `hasPrevious()` là cách kiểm tra trước khi di chuyển. Chúng không lấy phần tử và không làm thay đổi vị trí con trỏ. `nextIndex()` và `previousIndex()` cũng không di chuyển con trỏ, đồng thời không ném `NoSuchElementException` chỉ vì kết quả là `size()` hoặc `-1`.

## 5. Ví dụ theo dõi chỉ số khi duyệt tiến và lùi

```java
import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0

System.out.println(iterator.previous());      // An
System.out.println(iterator.nextIndex());     // 0
System.out.println(iterator.previousIndex()); // -1

System.out.println(iterator.next());          // An
System.out.println(iterator.next());          // Bình
System.out.println(iterator.next());          // Chi
System.out.println(iterator.hasNext());       // false
System.out.println(iterator.nextIndex());     // 3
System.out.println(iterator.previousIndex()); // 2
```

Khi tạo iterator ở vị trí `1`, con trỏ nằm giữa `An` và `Bình`. Gọi `previous()` trả về `An` rồi dịch con trỏ về vị trí `0`. Khi đó `previousIndex()` là `-1`, nhưng đây chỉ là thông tin cho biết không có phần tử trước con trỏ; bản thân phương thức không ném ngoại lệ. Nếu gọi `previous()` tại vị trí đó, mới phát sinh `NoSuchElementException`.

## 6. Phân biệt ngoại lệ di chuyển với ngoại lệ cập nhật

`ListIterator` còn có `add`, `set` và `remove`. Các thao tác này có quy tắc trạng thái riêng, vì thế không nên gom mọi lỗi của `ListIterator` vào hai ngoại lệ chỉ số và hết phần tử.

| Thao tác | Quy tắc chính | Ngoại lệ thường gặp |
|---|---|---|
| `add(value)` | Chèn tại vị trí con trỏ; con trỏ nằm sau phần tử mới | `UnsupportedOperationException` nếu không hỗ trợ sửa. |
| `set(value)` | Thay phần tử được trả về gần nhất bởi `next()` hoặc `previous()` | `IllegalStateException` nếu chưa có lần di chuyển hợp lệ hoặc thao tác cập nhật trạng thái không cho phép; `UnsupportedOperationException` nếu không hỗ trợ sửa. |
| `remove()` | Xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()` | `IllegalStateException` nếu chưa có lần di chuyển hợp lệ hoặc đã gọi `add`/`remove` sau lần di chuyển đó; `UnsupportedOperationException` nếu không hỗ trợ sửa. |

Ví dụ, gọi `remove()` ngay sau khi tạo iterator không phải lỗi chỉ số và cũng không phải lỗi hết phần tử. Đó là vi phạm trình tự gọi phương thức, nên iterator ném `IllegalStateException` nếu thao tác được hỗ trợ. Nếu danh sách không cho sửa, thao tác thay đổi có thể ném `UnsupportedOperationException` theo hợp đồng của danh sách.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.remove(); // IllegalStateException: chưa gọi next() hoặc previous()
```

## 7. Cập nhật phần tử và vị trí con trỏ

`set(value)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Nó không tự di chuyển con trỏ:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator();

String first = iterator.next(); // An
iterator.set(first.toUpperCase());

System.out.println(names); // [AN, Bình, Chi]
```

Sau `next()`, phần tử vừa trả về là `An`, nên `set()` có thể thay nó. Nếu gọi `set()` ngay sau khi tạo iterator, hoặc sau `add()` hay `remove()` mà chưa có lần `next()`/`previous()` mới, iterator sẽ ném `IllegalStateException`.

`add(value)` chèn phần tử tại vị trí con trỏ. Sau khi chèn, con trỏ nằm sau phần tử mới; vì vậy `previous()` có thể trả về phần tử vừa chèn, còn `next()` tiếp tục với phần tử vốn đứng sau vị trí chèn:

```java
List<String> names = new ArrayList<>(List.of("An", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("Bình");

System.out.println(names);          // [An, Bình, Chi]
System.out.println(iterator.previous()); // Bình
```

Việc hiểu vị trí con trỏ giúp tránh nhầm rằng `add()` chèn trước hay sau phần tử đã đọc. Nó luôn chèn tại khe hiện tại.

## 8. Kiểm tra ranh giới trước khi gọi `next()` và `previous()`

Khi không chắc iterator đang ở đâu, hãy dùng `hasNext()` hoặc `hasPrevious()` để kiểm tra:

```java
while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}

while (iterator.hasPrevious()) {
    String value = iterator.previous();
    System.out.println(value);
}
```

Nếu cần bắt đầu từ một chỉ số, hãy xác thực chỉ số theo `0..size` trước khi gọi `listIterator(index)`. Ví dụ:

```java
static <E> ListIterator<E> iteratorAt(List<E> list, int index) {
    if (index < 0 || index > list.size()) {
        throw new IllegalArgumentException("index phải nằm trong [0, size]");
    }
    return list.listIterator(index);
}
```

Trong ví dụ này, API của ứng dụng chủ động chuyển chỉ số sai thành `IllegalArgumentException`. Nếu gọi trực tiếp `list.listIterator(index)`, Java sẽ ném `IndexOutOfBoundsException` theo hợp đồng của `List`.

Không nên bắt `NoSuchElementException` để điều khiển một vòng duyệt thông thường. Hãy dùng `hasNext()` hoặc `hasPrevious()` để xác định khi nào nên dừng. Ngoại lệ này hữu ích để báo rằng client đã gọi `next()` hoặc `previous()` vượt ranh giới, thường do thiếu bước kiểm tra hoặc do trạng thái iterator thay đổi ngoài dự kiến.

## 9. Kiểm thử JUnit 5 cho các ngoại lệ

Các kiểm thử sau xác nhận phạm vi chỉ số khởi tạo, ranh giới hai chiều và các giá trị chỉ số ở đầu/cuối danh sách:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ListIteratorBoundaryTest {
    private List<String> names() {
        return new ArrayList<>(List.of("An", "Bình", "Chi"));
    }

    @Test
    void listIteratorAcceptsIndexAtBothEnds() {
        List<String> names = names();

        assertFalse(names.listIterator(0).hasPrevious());
        assertFalse(names.listIterator(names.size()).hasNext());
    }

    @Test
    void listIteratorRejectsIndexOutsideZeroThroughSize() {
        List<String> names = names();

        assertThrows(IndexOutOfBoundsException.class,
            () -> names.listIterator(-1));
        assertThrows(IndexOutOfBoundsException.class,
            () -> names.listIterator(names.size() + 1));
    }

    @Test
    void nextAndPreviousThrowWhenNoElementExistsInThatDirection() {
        List<String> names = names();
        ListIterator<String> atStart = names.listIterator(0);
        ListIterator<String> atEnd = names.listIterator(names.size());

        assertThrows(NoSuchElementException.class, atStart::previous);
        assertThrows(NoSuchElementException.class, atEnd::next);
    }

    @Test
    void indexMethodsReportBoundaryPositionsWithoutThrowing() {
        List<String> names = names();
        ListIterator<String> atStart = names.listIterator(0);
        ListIterator<String> atEnd = names.listIterator(names.size());

        assertEquals(0, atStart.nextIndex());
        assertEquals(-1, atStart.previousIndex());
        assertEquals(names.size(), atEnd.nextIndex());
        assertEquals(names.size() - 1, atEnd.previousIndex());
    }

    @Test
    void hasPreviousAndHasNextPreventBoundaryCalls() {
        List<String> names = names();
        ListIterator<String> iterator = names.listIterator();

        assertTrue(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertEquals("An", iterator.next());
        assertTrue(iterator.hasPrevious());
    }
}
```

Kiểm thử đầu xác nhận chỉ số `0` và `size` là hợp lệ. Kiểm thử thứ hai xác nhận chỉ số âm và chỉ số lớn hơn `size` gây `IndexOutOfBoundsException`. Kiểm thử thứ ba xác nhận `next()` và `previous()` báo `NoSuchElementException` khi không có phần tử theo hướng tương ứng. Cuối cùng, `nextIndex()` và `previousIndex()` vẫn trả về `size` hoặc `-1` ở biên, không phải ngoại lệ.

## 10. Bảng ghi nhớ khi xử lý lỗi

| Khi gặp tình huống | Hãy kiểm tra | Kết quả đúng |
|---|---|---|
| `listIterator(index)` ném `IndexOutOfBoundsException` | `index` có nằm trong `[0, size]` không? | Chọn vị trí từ đầu đến sau phần tử cuối. |
| `next()` ném `NoSuchElementException` | `hasNext()` có `true` không? | Chỉ gọi `next()` khi còn phần tử phía trước con trỏ. |
| `previous()` ném `NoSuchElementException` | `hasPrevious()` có `true` không? | Chỉ gọi `previous()` khi còn phần tử phía sau con trỏ theo chiều lùi. |
| `nextIndex()` trả `size` | Con trỏ có đang ở cuối không? | Đây là giá trị hợp lệ, không phải lỗi. |
| `previousIndex()` trả `-1` | Con trỏ có đang ở đầu không? | Đây là giá trị hợp lệ, không phải lỗi. |
| `set()` hoặc `remove()` ném `IllegalStateException` | Đã có lần `next()`/`previous()` hợp lệ chưa; có `add`/`remove` chen giữa không? | Tuân thủ trạng thái cho phép cập nhật. |
| `add`, `set` hoặc `remove` ném `UnsupportedOperationException` | Danh sách có hỗ trợ sửa không? | Dùng collection có thể sửa hoặc tạo kết quả mới. |

## Ghi nhớ

`IndexOutOfBoundsException` gắn với chỉ số bắt đầu không hợp lệ khi gọi `listIterator(index)`: chỉ số phải nằm trong khoảng từ `0` đến `size`, kể cả `size`. `NoSuchElementException` xuất hiện khi gọi `next()` ở cuối hoặc `previous()` ở đầu. `nextIndex()` có thể trả `size` và `previousIndex()` có thể trả `-1`; cả hai đều là giá trị biên hợp lệ. Dùng `hasNext()` và `hasPrevious()` để kiểm tra trước khi di chuyển, đồng thời phân biệt lỗi ranh giới với `IllegalStateException` của các thao tác cập nhật.
