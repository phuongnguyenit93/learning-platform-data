# Đổi hướng next() và previous() mà không nhầm phần tử trả về

`ListIterator<E>` cho phép duyệt một `List<E>` theo cả hai hướng. Điểm dễ nhầm nhất là iterator không đứng trên một phần tử; nó đứng **giữa hai phần tử**. `next()` lấy phần tử bên phải cursor rồi dịch cursor sang phải, còn `previous()` lấy phần tử bên trái cursor rồi dịch cursor sang trái. Vì vậy, nếu gọi `next()` rồi gọi ngay `previous()`, hai lời gọi sẽ trả về cùng một phần tử.

Nắm được vị trí cursor và hai chỉ số `nextIndex()`/`previousIndex()` giúp chuyển hướng mà không bỏ sót hoặc đọc lặp ngoài ý muốn. Cùng mô hình này cũng giải thích cách `add()`, `set()` và `remove()` tác động tới danh sách và trạng thái iterator.

## 1. Cursor nằm giữa hai phần tử

Giả sử danh sách có bốn phần tử:

```text
Chỉ số phần tử:    0       1       2       3
Danh sách:        "A"     "B"     "C"     "D"
```

Khi tạo `ListIterator` tại chỉ số `2`, cursor nằm ngay trước phần tử ở chỉ số `2`, tức nằm giữa `"B"` và `"C"`:

```text
"A"       "B"       |       "C"       "D"
                      ^
                    cursor
```

Tại vị trí này:

- `nextIndex()` trả về `2`, là chỉ số của phần tử mà `next()` sẽ trả về.
- `previousIndex()` trả về `1`, là chỉ số của phần tử mà `previous()` sẽ trả về.
- `next()` trả về `"C"`, sau đó cursor chuyển tới giữa `"C"` và `"D"`.
- `previous()` trả về `"B"`, sau đó cursor chuyển tới giữa `"A"` và `"B"`.

`ListIterator` không cần lưu một chỉ số “phần tử hiện tại” duy nhất. Nó quản lý vị trí giữa hai phần tử, còn phần tử được trả về phụ thuộc hướng di chuyển tiếp theo.

## 2. Chuyển hướng next() và previous()

Ví dụ sau tạo cursor trước `"C"`:

```java
List<String> letters = new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
ListIterator<String> iterator = letters.listIterator(2);

System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1

System.out.println(iterator.next());     // C
System.out.println(iterator.previous()); // C
System.out.println(iterator.previous()); // B
System.out.println(iterator.next());     // B
```

Theo dõi cursor sau mỗi lần gọi:

| Thao tác | Phần tử trả về | Vị trí cursor sau thao tác | `nextIndex()` | `previousIndex()` |
| --- | --- | --- | ---: | ---: |
| Bắt đầu tại `listIterator(2)` | — | Trước `C` | 2 | 1 |
| `next()` | `C` | Sau `C`, trước `D` | 3 | 2 |
| `previous()` | `C` | Trước `C` | 2 | 1 |
| `previous()` | `B` | Trước `B` | 1 | 0 |
| `next()` | `B` | Sau `B`, trước `C` | 2 | 1 |

Quy tắc cần nhớ:

- `next()` trả về phần tử tại `nextIndex()` rồi tăng vị trí cursor một đơn vị.
- `previous()` trả về phần tử tại `previousIndex()` rồi giảm vị trí cursor một đơn vị.
- `next()` rồi `previous()` sẽ trả lại cùng phần tử nếu không có thao tác khác làm thay đổi trạng thái ở giữa.
- `previous()` rồi `next()` cũng sẽ trả lại cùng phần tử nếu không có thao tác khác ở giữa.

Việc hai lời gọi liên tiếp trả lại cùng phần tử không phải lỗi lặp dữ liệu. Cursor đã đi qua phần tử đó theo một hướng rồi quay lại qua hướng ngược lại.

## 3. Ý nghĩa của nextIndex() và previousIndex()

Hai phương thức chỉ số cho biết phần tử nào sẽ được trả về nếu di chuyển theo một hướng. Chúng không trả về chỉ số của một phần tử “đang được chọn”.

Với danh sách có `size` phần tử, các giá trị biên là:

| Vị trí cursor | `nextIndex()` | `previousIndex()` | `hasNext()` | `hasPrevious()` |
| --- | ---: | ---: | --- | --- |
| Đầu danh sách | 0 | -1 | `true` nếu danh sách không rỗng | `false` |
| Trước phần tử tại index `i` | `i` | `i - 1` | `i < size` | `i > 0` |
| Cuối danh sách | `size` | `size - 1` | `false` | `true` nếu danh sách không rỗng |

`nextIndex()` có thể bằng `size`, còn `previousIndex()` có thể bằng `-1`. Đây là giá trị chỉ số hợp lệ để mô tả vị trí cursor ở cuối hoặc đầu; chúng không phải chỉ số có thể dùng để truy cập trực tiếp vào danh sách.

## 4. Duyệt ngược toàn bộ danh sách

Để duyệt từ cuối về đầu, tạo iterator tại vị trí `list.size()`:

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

Khi tạo tại `size()`, cursor nằm sau phần tử cuối cùng. `previous()` đầu tiên trả về phần tử cuối, sau đó cursor dịch dần về đầu.

Nếu tạo iterator bằng `listIterator()` không truyền chỉ số, cursor bắt đầu ở đầu danh sách. Khi đó `hasPrevious()` trả về `false` và gọi `previous()` sẽ ném `NoSuchElementException`.

## 5. Các ranh giới và vị trí khởi tạo

`List.listIterator()` tạo iterator tại đầu danh sách. `List.listIterator(int index)` tạo iterator ngay trước phần tử tại chỉ số `index`. Chỉ số phải nằm trong khoảng từ `0` đến `size`, bao gồm cả `size`:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));

ListIterator<String> atStart = names.listIterator(0);
ListIterator<String> beforeBinh = names.listIterator(1);
ListIterator<String> atEnd = names.listIterator(names.size());
```

Với danh sách rỗng, chỉ số duy nhất hợp lệ là `0`. Ở vị trí này, cả `hasNext()` và `hasPrevious()` đều trả về `false`.

| Tình huống | Hành vi |
| --- | --- |
| Gọi `previous()` ở đầu danh sách | Ném `NoSuchElementException` |
| Gọi `next()` ở cuối danh sách | Ném `NoSuchElementException` |
| Tạo `listIterator(-1)` | Ném `IndexOutOfBoundsException` |
| Tạo `listIterator(size() + 1)` | Ném `IndexOutOfBoundsException` |
| Gọi `nextIndex()` ở cuối | Trả về `size()` |
| Gọi `previousIndex()` ở đầu | Trả về `-1` |

Hãy kiểm tra `hasNext()` trước khi gọi `next()` và `hasPrevious()` trước khi gọi `previous()` nếu chưa xử lý ngoại lệ theo cách khác.

## 6. Mô hình trạng thái của ListIterator

`ListIterator<E>` mở rộng `Iterator<E>`, bổ sung khả năng duyệt ngược, xem chỉ số và cập nhật danh sách. Các thao tác chính:

| Phương thức | Ý nghĩa |
| --- | --- |
| `hasNext()` | Còn phần tử ở bên phải cursor không? |
| `next()` | Trả phần tử bên phải cursor và dịch cursor sang phải |
| `hasPrevious()` | Có phần tử ở bên trái cursor không? |
| `previous()` | Trả phần tử bên trái cursor và dịch cursor sang trái |
| `nextIndex()` | Chỉ số của phần tử mà `next()` sẽ trả về |
| `previousIndex()` | Chỉ số của phần tử mà `previous()` sẽ trả về |
| `add(E e)` | Chèn phần tử ngay tại cursor |
| `set(E e)` | Thay phần tử được trả về gần nhất bởi `next()` hoặc `previous()` |
| `remove()` | Xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()` |

`add`, `set` và `remove` là các thao tác tùy chọn. Một list không sửa được có thể ném `UnsupportedOperationException` khi gọi những phương thức này.

## 7. Chèn phần tử bằng add()

`add(element)` chèn phần tử ngay tại vị trí cursor. Sau khi chèn, cursor nằm sau phần tử mới. Vì vậy:

- `previous()` tiếp theo trả về phần tử vừa được chèn.
- `next()` tiếp theo trả về phần tử vốn nằm bên phải cursor trước khi chèn.
- `add()` không làm mất hiệu lực iterator hiện tại; iterator tự điều chỉnh trạng thái.

Ví dụ:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator(1); // Trước Binh

iterator.add("Chi");
System.out.println(names);             // [An, Chi, Binh]
System.out.println(iterator.previous()); // Chi
System.out.println(iterator.next());     // Chi
System.out.println(iterator.next());     // Binh
```

Sau `add("Chi")`, cursor nằm giữa `"Chi"` và `"Binh"`. `previous()` đi sang trái và trả về `"Chi"`; `next()` đi sang phải và cũng trả về `"Chi"`. Một lần `next()` nữa mới trả về `"Binh"`.

## 8. Thay phần tử bằng set()

`set(element)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Nó không thay phần tử ở vị trí cursor một cách tùy ý.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

String first = iterator.next(); // An
iterator.set("Anh");
System.out.println(names); // [Anh, Binh, Chi]

String last = iterator.previous(); // Anh
iterator.set("An Nguyen");
System.out.println(names); // [An Nguyen, Binh, Chi]
```

Sau `next()` trả về `"An"`, cursor nằm sau phần tử đó; `set()` thay chính phần tử vừa trả về. Sau đó `previous()` quay lại trả về phần tử tương ứng, và `set()` tiếp tục thay phần tử vừa nhận.

`set()` chỉ hợp lệ khi đã có lời gọi `next()` hoặc `previous()` trả về phần tử và chưa có `add()` hoặc `remove()` kể từ lần di chuyển đó. Nếu chưa trả về phần tử nào, hoặc thao tác `add()`/`remove()` đã làm mất trạng thái phần tử được trả về, `set()` ném `IllegalStateException`.

## 9. Xóa phần tử bằng remove()

`remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`, bất kể hướng vừa dùng. Sau khi xóa, không thể gọi `remove()` lần nữa hoặc gọi `set()` cho tới khi iterator trả về một phần tử mới bằng `next()` hay `previous()`.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
System.out.println(iterator.next()); // Binh
System.out.println(iterator.previous()); // Binh
iterator.remove();

System.out.println(names); // [An, Chi]
System.out.println(iterator.next()); // Chi
```

Lần `previous()` trả về `"Binh"`, nên `remove()` xóa `"Binh"`. Cursor sau khi xóa vẫn ở vị trí giữa `"An"` và `"Chi"`; vì thế `next()` tiếp theo trả về `"Chi"`.

Trạng thái hợp lệ cho các thao tác cập nhật:

| Chuỗi thao tác | Kết quả |
| --- | --- |
| `remove()` trước `next()`/`previous()` | `IllegalStateException` |
| `next()` rồi `remove()` | Hợp lệ nếu implementation hỗ trợ xóa |
| `previous()` rồi `remove()` | Hợp lệ nếu implementation hỗ trợ xóa |
| `next()` rồi `remove()` rồi `remove()` | Lần `remove()` thứ hai ném `IllegalStateException` |
| `next()` rồi `add()` rồi `set()` | `IllegalStateException` vì `add()` làm mất trạng thái phần tử được trả về |
| `next()` rồi `set()` | Hợp lệ nếu implementation hỗ trợ thay thế |

## 10. Kết hợp đổi hướng với cập nhật

Khi duyệt hai chiều, hãy đọc phần tử được trả về trước khi cập nhật. Điều này giúp xác định chính xác `set()` hoặc `remove()` sẽ tác động lên phần tử nào.

Ví dụ chuẩn hóa các tên bắt đầu bằng chữ thường `a` khi duyệt tiến, sau đó duyệt ngược để hiển thị:

```java
List<String> names = new ArrayList<>(Arrays.asList("an", "Binh", "anh", "Chi"));
ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("a")) {
        iterator.set(name.toUpperCase(Locale.ROOT));
    }
}

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// Chi
// ANH
// Binh
// AN
```

Sau vòng lặp tiến, cursor ở cuối danh sách. Vòng lặp thứ hai dùng `previous()` nên duyệt từ cuối về đầu. `set()` thay nội dung tại chỗ, không thay đổi số phần tử và không làm mất hiệu lực cursor.

## 11. So sánh ListIterator trên ArrayList và LinkedList

`ListIterator` là abstraction chung của `List`, nhưng chi phí di chuyển và cập nhật phụ thuộc cấu trúc lưu trữ:

| Thao tác | `ArrayList` | `LinkedList` |
| --- | --- | --- |
| Tạo iterator tại đầu | `O(1)` | `O(1)` |
| Tạo iterator tại chỉ số `i` | `O(1)` | `O(min(i, n - i))` để tìm nút |
| `next()` / `previous()` khi đã có cursor | `O(1)` | `O(1)` |
| `set()` | `O(1)` | `O(1)` |
| `add()` hoặc `remove()` tại vị trí cursor | Có thể `O(n)` do dịch chuyển mảng | `O(1)` sau khi đã định vị nút |

Nếu cần truy cập theo chỉ số thường xuyên, `ArrayList` thường phù hợp hơn. Nếu cần chèn/xóa nhiều tại các vị trí đang duyệt và đã có cursor, `LinkedList` có thể tránh việc dịch chuyển mảng. Tuy nhiên, tìm iterator ban đầu tại chỉ số giữa của `LinkedList` vẫn cần đi qua các nút.

Không nên giả định `ListIterator` khiến mọi thao tác có cùng chi phí giữa các loại list. Abstraction giữ cách sử dụng nhất quán; implementation quyết định cấu trúc và chi phí.

## 12. Kiểm thử việc chuyển hướng

JUnit 5 có thể kiểm tra việc `next()` rồi `previous()` trả lại cùng phần tử, các chỉ số cursor, và hành vi ở hai đầu danh sách:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BidirectionalListIteratorTest {
    @Test
    void switchingDirectionReturnsTheSameElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("C", iterator.next());
        assertEquals("C", iterator.previous());
        assertEquals("B", iterator.previous());
        assertEquals("B", iterator.next());
    }

    @Test
    void boundariesAreReportedCorrectly() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> atStart = values.listIterator();

        assertFalse(atStart.hasPrevious());
        assertEquals(-1, atStart.previousIndex());
        assertThrows(NoSuchElementException.class, atStart::previous);

        ListIterator<String> atEnd = values.listIterator(values.size());
        assertFalse(atEnd.hasNext());
        assertEquals(values.size(), atEnd.nextIndex());
        assertThrows(NoSuchElementException.class, atEnd::next);
    }

    @Test
    void reverseTraversalVisitsEveryElementInReverseOrder() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(values.size());
        List<String> visited = new ArrayList<>();

        while (iterator.hasPrevious()) {
            visited.add(iterator.previous());
        }

        assertEquals(Arrays.asList("C", "B", "A"), visited);
    }

    @Test
    void addInsertsAtCursorAndLeavesCursorAfterInsertedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");

        assertEquals(Arrays.asList("A", "X", "B"), values);
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterPreviousRemovesTheReturnedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }
}
```

Các kiểm thử trên không chỉ xác nhận phần tử trả về mà còn xác nhận vị trí cursor sau mỗi hướng di chuyển. Đây là cách hiệu quả để bắt lỗi kiểu “lùi rồi tiến bị bỏ qua một phần tử” hoặc “đổi hướng làm trả về phần tử kế bên không mong muốn”.

## 13. Lỗi thường gặp khi đổi hướng

- Nghĩ rằng `previous()` trả về phần tử vừa được `next()` trả về mà không xét cursor đã di chuyển qua thao tác nào khác.
- Xem cursor là chỉ số của phần tử hiện tại thay vì vị trí giữa hai phần tử.
- Nhầm `nextIndex()` với chỉ số của phần tử vừa được trả về. Nó là chỉ số mà `next()` sẽ trả về tiếp theo.
- Gọi `previous()` ở đầu hoặc `next()` ở cuối mà không kiểm tra biên.
- Tạo iterator tại `size() - 1` khi muốn bắt đầu duyệt ngược; vị trí đúng để bắt đầu sau phần tử cuối là `size()`.
- Cho rằng `set()` thay phần tử tại cursor, trong khi nó thay phần tử được trả về gần nhất.
- Gọi `remove()` hai lần liên tiếp hoặc gọi `set()` sau `add()`/`remove()` mà chưa có lần `next()`/`previous()` mới.
- Giả định mọi implementation của `List` đều hỗ trợ cập nhật qua `ListIterator`.

## Kết luận

`ListIterator` đứng giữa hai phần tử. `next()` lấy phần tử bên phải cursor và đi sang phải; `previous()` lấy phần tử bên trái cursor và đi sang trái. Vì thế, đổi hướng ngay sau một lần di chuyển sẽ trả lại cùng phần tử. `nextIndex()` và `previousIndex()` mô tả hai phần tử có thể nhận tiếp theo, còn `add()`, `set()` và `remove()` tuân theo trạng thái của phần tử được trả về gần nhất. Theo dõi cursor qua từng bước và kiểm thử cả hai biên giúp duyệt hai chiều chính xác mà không nhầm phần tử.
