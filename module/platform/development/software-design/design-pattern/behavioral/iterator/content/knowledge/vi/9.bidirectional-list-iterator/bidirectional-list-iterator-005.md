# hasPrevious() và previous() khi duyệt ngược

Trong Java, `ListIterator<E>` mở rộng giao thức duyệt một chiều của `Iterator<E>` bằng khả năng đi lùi. Hai phương thức `hasPrevious()` và `previous()` cho phép client kiểm tra và lấy phần tử đứng trước vị trí hiện tại của iterator. Nhờ đó, một danh sách có thể được duyệt từ cuối về đầu hoặc duyệt qua lại quanh một vị trí mà không cần tạo bản sao đảo ngược.

Để sử dụng đúng hai phương thức này, cần hiểu vị trí của `ListIterator` là một ranh giới giữa hai phần tử, thay vì chỉ là chỉ số của phần tử hiện tại. `hasPrevious()` kiểm tra có phần tử ở phía trước ranh giới hay không; `previous()` lùi ranh giới một vị trí rồi trả về phần tử vừa đi qua.

## 1. ListIterator khác Iterator như thế nào?

`Iterator<E>` cung cấp các thao tác duyệt cơ bản:

- `hasNext()` kiểm tra còn phần tử phía trước hay không.
- `next()` trả về phần tử kế tiếp.
- `remove()` có thể xóa phần tử vừa được trả về nếu iterator hỗ trợ.

`ListIterator<E>` dành cho đối tượng triển khai `List<E>` và bổ sung khả năng duyệt hai chiều:

| Phương thức | Ý nghĩa |
|---|---|
| `hasNext()` | Có phần tử ngay sau cursor không? |
| `next()` | Trả về phần tử ngay sau cursor rồi tiến cursor. |
| `hasPrevious()` | Có phần tử ngay trước cursor không? |
| `previous()` | Lùi cursor rồi trả về phần tử ngay trước cursor. |
| `nextIndex()` | Chỉ số mà lần gọi `next()` tiếp theo sẽ trả về. |
| `previousIndex()` | Chỉ số mà lần gọi `previous()` tiếp theo sẽ trả về. |
| `add(E)` | Chèn phần tử tại vị trí iterator đang đứng. |
| `set(E)` | Thay thế phần tử vừa được trả về bởi `next()` hoặc `previous()`. |
| `remove()` | Xóa phần tử vừa được trả về bởi `next()` hoặc `previous()`. |

Một khác biệt quan trọng: `Iterator` có thể duyệt nhiều loại collection, còn `ListIterator` gắn với danh sách và vị trí chỉ số. Có thể lấy nó bằng `listIterator()` hoặc `listIterator(int index)` từ một đối tượng `List<E>`.

## 2. Vị trí iterator là ranh giới giữa hai phần tử

Giả sử danh sách có các phần tử:

~~~text
index:       0       1       2       3
          +-------+-------+-------+-------+
list:     |   A   |   B   |   C   |   D   |
          +-------+-------+-------+-------+
~~~

Iterator không nhất thiết đứng trên một phần tử. Nó đứng giữa hai phần tử, hoặc ở một trong hai đầu danh sách. Với danh sách bốn phần tử, có năm vị trí hợp lệ:

~~~text
          0       1       2       3       4
          |       |       |       |       |
          v       v       v       v       v
        | A |   | B |   | C |   | D |
~~~

Trong mô hình này:

- `nextIndex()` trả về chỉ số của phần tử ngay sau ranh giới.
- `previousIndex()` trả về chỉ số của phần tử ngay trước ranh giới.
- `hasNext()` đúng khi `nextIndex()` nhỏ hơn kích thước danh sách.
- `hasPrevious()` đúng khi `previousIndex()` không âm.

Ví dụ, khi cursor ở vị trí 2, nó nằm giữa B và C:

~~~text
          0       1       2       3       4
          |       |       |       |       |
list:   | A |   | B |   ^ C |   | D |
                        cursor
~~~

Tại vị trí này:

- `nextIndex()` bằng 2.
- `previousIndex()` bằng 1.
- `next()` trả về C rồi chuyển cursor sang vị trí 3.
- `previous()` lùi cursor về vị trí 1 rồi trả về B.

Cách hiểu cursor như ranh giới giúp giải thích chính xác cả duyệt xuôi lẫn duyệt ngược và tránh nhầm lẫn khi hai phương thức được gọi xen kẽ.

## 3. hasPrevious() kiểm tra phần tử phía trước

`hasPrevious()` trả về `true` nếu iterator có thể lùi một vị trí và trả về phần tử trước cursor. Nếu cursor đang ở đầu danh sách, phương thức trả về `false`.

Phương thức này chỉ kiểm tra trạng thái, không di chuyển cursor và không tiêu thụ phần tử. Có thể gọi nó nhiều lần liên tiếp mà không làm thay đổi kết quả nếu danh sách không bị thay đổi.

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.hasPrevious()); // false
System.out.println(iterator.hasNext());     // true
System.out.println(iterator.next());        // An
System.out.println(iterator.hasPrevious()); // true
~~~

Iterator được tạo bởi `listIterator()` bắt đầu ở vị trí 0, tức trước phần tử đầu tiên. Vì không có phần tử nào nằm trước vị trí đó, `hasPrevious()` trả về `false`.

Sau khi gọi `next()` một lần, cursor nằm giữa An và Bình. Khi đó, `hasPrevious()` trả về `true` vì An nằm phía trước cursor.

## 4. previous() lùi cursor và trả về phần tử trước đó

`previous()` thực hiện hai việc theo đúng thứ tự:

1. Lùi cursor về phía đầu danh sách một vị trí.
2. Trả về phần tử nằm ngay sau vị trí cursor mới, tức phần tử vừa đi qua.

Nếu không có phần tử phía trước, `previous()` ném `NoSuchElementException`. Vì vậy, thông thường cần kiểm tra `hasPrevious()` trước khi gọi.

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi", "Dũng")
);

ListIterator<String> iterator = names.listIterator(names.size());

while (iterator.hasPrevious()) {
    String name = iterator.previous();
    System.out.println(name);
}
~~~

Kết quả:

~~~text
Dũng
Chi
Bình
An
~~~

Ở đây, `listIterator(names.size())` tạo iterator tại vị trí sau phần tử cuối cùng. Do đó, lần gọi `previous()` đầu tiên trả về phần tử cuối danh sách. Mỗi lần tiếp theo lùi thêm một vị trí cho đến đầu danh sách.

Không cần đảo ngược collection hoặc sao chép phần tử sang một danh sách mới. Iterator giữ vị trí và đi ngược trực tiếp trên danh sách gốc.

## 5. Bắt đầu duyệt ngược từ cuối hoặc từ một vị trí bất kỳ

`List` có hai cách tạo iterator thường dùng:

~~~java
ListIterator<E> listIterator()
ListIterator<E> listIterator(int index)
~~~

- `listIterator()` bắt đầu ở vị trí 0.
- `listIterator(index)` bắt đầu tại ranh giới trước phần tử có chỉ số `index`. Giá trị index hợp lệ từ 0 đến `size()`, bao gồm cả vị trí ngay sau phần tử cuối.

Để duyệt toàn bộ danh sách theo chiều ngược, truyền `list.size()`:

~~~java
List<Integer> scores = new ArrayList<>(
    Arrays.asList(70, 85, 90, 100)
);

ListIterator<Integer> iterator = scores.listIterator(scores.size());

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// 100, 90, 85, 70
~~~

Để duyệt ngược từ một vị trí giữa danh sách, truyền chỉ số mong muốn:

~~~java
List<String> tasks = new ArrayList<>(
    Arrays.asList("Phân tích", "Thiết kế", "Lập trình", "Kiểm thử")
);

// Bắt đầu trước phần tử có index 3.
ListIterator<String> iterator = tasks.listIterator(3);

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// Lập trình, Thiết kế, Phân tích
~~~

Iterator ở vị trí 3 nằm giữa phần tử index 2 và index 3. Vì vậy, phần tử đầu tiên được trả về khi đi lùi là phần tử index 2, tức Lập trình.

Nếu truyền index nhỏ hơn 0 hoặc lớn hơn `size()`, `listIterator(index)` ném `IndexOutOfBoundsException`.

## 6. Kết hợp next() và previous()

Vì iterator đứng ở ranh giới, có thể đổi hướng nhiều lần mà không mất phần tử. Nếu gọi `next()` rồi gọi `previous()` ngay sau đó, hai lần gọi sẽ trả về cùng một phần tử:

~~~java
List<String> letters = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);

ListIterator<String> iterator = letters.listIterator(1);

System.out.println(iterator.next());     // B
System.out.println(iterator.previous()); // B
System.out.println(iterator.next());     // B
~~~

Giải thích trạng thái:

| Thao tác | Cursor trước | Giá trị trả về | Cursor sau |
|---|---:|---|---:|
| Tạo iterator tại index 1 | 1 | — | 1 |
| `next()` | 1 | B | 2 |
| `previous()` | 2 | B | 1 |
| `next()` | 1 | B | 2 |

Tương tự, gọi `previous()` rồi gọi `next()` ngay sau đó cũng trả về cùng phần tử, nếu danh sách không bị thay đổi giữa hai lời gọi.

Điều này hữu ích khi thuật toán cần nhìn lùi một phần tử để kiểm tra điều kiện rồi quay lại hướng duyệt ban đầu. Tuy nhiên, hãy xác định rõ cursor sau từng thao tác để tránh xử lý cùng phần tử hai lần ngoài ý muốn.

## 7. Duyệt ngược với ListIterator và xử lý phần tử

Ví dụ thực tế là duyệt danh sách lịch sử thao tác từ mới nhất về cũ nhất:

~~~java
List<String> history = new ArrayList<>(
    Arrays.asList(
        "Tạo tài khoản",
        "Đăng nhập",
        "Cập nhật hồ sơ",
        "Đổi mật khẩu"
    )
);

ListIterator<String> iterator = history.listIterator(history.size());

while (iterator.hasPrevious()) {
    String action = iterator.previous();
    System.out.println(action);
}
~~~

Kết quả:

~~~text
Đổi mật khẩu
Cập nhật hồ sơ
Đăng nhập
Tạo tài khoản
~~~

Nếu muốn tìm thao tác gần nhất thỏa điều kiện, có thể dừng ngay khi tìm thấy:

~~~java
String latestLogin = null;
ListIterator<String> iterator = history.listIterator(history.size());

while (iterator.hasPrevious()) {
    String action = iterator.previous();

    if (action.equals("Đăng nhập")) {
        latestLogin = action;
        break;
    }
}
~~~

Duyệt ngược phù hợp khi phần tử mới nhất nằm ở cuối danh sách, chẳng hạn lịch sử, nhật ký sự kiện hoặc danh sách tác vụ theo thời gian. Với danh sách có kích thước lớn, bắt đầu bằng `listIterator(size)` tránh phải tạo bản sao đảo ngược chỉ để tìm từ cuối.

## 8. Tương tác với remove(), set() và add()

`ListIterator` cho phép chỉnh sửa danh sách ngay tại vị trí duyệt. Các thao tác này có quy tắc trạng thái riêng:

- `remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Mỗi lần duyệt thành công chỉ cho phép một lần xóa.
- `set(E)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Không được gọi nếu chưa có lần duyệt thành công, hoặc sau thao tác `add()` hay `remove()` gần nhất.
- `add(E)` chèn phần tử ngay tại cursor: trước phần tử mà `next()` sẽ trả về và sau phần tử mà `previous()` sẽ trả về. Sau khi thêm, cursor nằm sau phần tử mới.

Ví dụ thay thế phần tử vừa nhận khi đi lùi:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

ListIterator<String> iterator = names.listIterator(names.size());

String last = iterator.previous(); // Chi
iterator.set("Châu");

System.out.println(names); // [An, Bình, Châu]
~~~

Ví dụ chèn tại vị trí cursor khi duyệt ngược:

~~~java
List<String> steps = new ArrayList<>(
    Arrays.asList("Phân tích", "Lập trình")
);

ListIterator<String> iterator = steps.listIterator(steps.size());

iterator.previous(); // Lập trình, cursor nằm trước Lập trình
iterator.add("Kiểm thử");

System.out.println(steps); // [Phân tích, Kiểm thử, Lập trình]
~~~

Sau khi gọi `add()`, không thể gọi `remove()` hoặc `set()` để tác động đến phần tử vừa được duyệt trước đó. Hãy gọi `next()` hoặc `previous()` thành công để xác lập lại phần tử mục tiêu trước khi dùng `set()` hoặc `remove()`.

### Cursor thay đổi thế nào khi xóa?

Khi `remove()` xóa phần tử vừa được trả về:

- Nếu thao tác gần nhất là `next()`, cursor lùi một vị trí vì phần tử tại vị trí đó bị loại bỏ.
- Nếu thao tác gần nhất là `previous()`, cursor giữ nguyên vị trí vì phần tử vừa xóa nằm ngay trước cursor.

Quy tắc này giúp phần tử kế tiếp không bị bỏ qua dù danh sách dịch chuyển sau khi xóa.

## 9. Lưu ý về hiệu năng và thay đổi danh sách

`ListIterator` là giao diện; chi phí của thao tác phụ thuộc vào loại danh sách:

| Thao tác | ArrayList | LinkedList |
|---|---|---|
| `next()` / `previous()` khi iterator đã ở vị trí | O(1) | O(1) |
| Tạo iterator tại đầu | O(1) | O(1) |
| Tạo iterator tại index bất kỳ | O(1) để tạo trạng thái chỉ số | O(n) trong trường hợp tổng quát để tìm vị trí |
| Xóa phần tử tại cursor | Có thể dịch các phần tử phía sau, O(n) | Nối lại liên kết của nút, O(1) khi đã có vị trí |
| Duyệt toàn bộ theo một hướng | O(n) | O(n) |

Với `ArrayList`, iterator sử dụng chỉ số và truy cập phần tử trực tiếp. Với `LinkedList`, iterator giữ tham chiếu đến các nút để di chuyển qua liên kết. Việc tạo iterator ở một index giữa danh sách liên kết cần đi qua các nút để tìm vị trí đó.

Iterator của các danh sách chuẩn như `ArrayList` và `LinkedList` thường áp dụng cơ chế fail-fast. Nếu danh sách bị thay đổi cấu trúc trực tiếp bên ngoài iterator trong lúc duyệt, thao tác tiếp theo có thể ném `ConcurrentModificationException`. Sử dụng `ListIterator.remove()` hoặc `add()` khi cần thay đổi ngay trong lượt duyệt theo hợp đồng.

Fail-fast là cơ chế phát hiện lỗi best-effort, không phải cơ chế đồng bộ hóa. Nó không làm danh sách an toàn khi nhiều thread cùng sửa dữ liệu. Nếu cần truy cập đồng thời, hãy dùng collection có hợp đồng đồng thời phù hợp, snapshot hoặc đồng bộ hóa toàn bộ thao tác theo một chính sách nhất quán.

## 10. Kiểm thử hasPrevious() và previous()

Kiểm thử nên bao phủ vị trí đầu, cuối, danh sách rỗng và việc đổi hướng. Ví dụ với JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class BidirectionalIteratorTest {
    @Test
    void startsAtBeginningAndHasNoPrevious() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B")
        );
        ListIterator<String> iterator = values.listIterator();

        assertFalse(iterator.hasPrevious());
        assertTrue(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void traversesFromEndToBeginning() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(10, 20, 30)
        );
        ListIterator<Integer> iterator = values.listIterator(values.size());

        assertTrue(iterator.hasPrevious());
        assertEquals(30, iterator.previous());
        assertEquals(20, iterator.previous());
        assertEquals(10, iterator.previous());

        assertFalse(iterator.hasPrevious());
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void nextThenPreviousReturnsTheSameElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(1);

        assertEquals("B", iterator.next());
        assertEquals("B", iterator.previous());
        assertEquals("B", iterator.next());
    }

    @Test
    void previousThenNextReturnsTheSameElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals("B", iterator.previous());
        assertEquals("B", iterator.next());
    }

    @Test
    void emptyListHasNoNextOrPrevious() {
        List<String> values = new ArrayList<>();
        ListIterator<String> iterator = values.listIterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void removeAfterPreviousKeepsCursorAtCorrectBoundary() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(3);

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }
}
~~~

Các kiểm thử này xác nhận:

- Iterator mới bắt đầu ở đầu danh sách nên chưa có phần tử phía trước.
- Iterator bắt đầu ở cuối có thể duyệt ngược toàn bộ danh sách.
- Gọi `next()` rồi `previous()` trả về cùng phần tử nếu không có thay đổi ở giữa.
- Gọi `previous()` rồi `next()` cũng trả về cùng phần tử.
- Danh sách rỗng không có phần tử theo cả hai hướng.
- Xóa phần tử vừa nhận khi đi lùi giữ cursor tại ranh giới đúng.

Khi mở rộng kiểm thử, hãy bổ sung trường hợp bắt đầu từ vị trí giữa, gọi `hasPrevious()` nhiều lần, kết hợp `add()` và `set()`, và thay đổi cấu trúc danh sách từ bên ngoài iterator.

## 11. Checklist khi dùng duyệt ngược

Trước khi sử dụng `ListIterator` theo chiều ngược, hãy kiểm tra:

1. Iterator được tạo ở vị trí phù hợp; dùng `listIterator(list.size())` để bắt đầu từ cuối.
2. `hasPrevious()` chỉ kiểm tra khả năng lùi và không thay đổi cursor.
3. `previous()` được gọi khi còn phần tử phía trước; nếu không sẽ ném `NoSuchElementException`.
4. Cursor được hiểu là ranh giới giữa phần tử trước và phần tử sau.
5. Khi đổi hướng, xác định phần tử nào sẽ được trả về để tránh xử lý lặp ngoài ý muốn.
6. Nếu dùng `remove()`, `set()` hoặc `add()`, tuân thủ điều kiện gọi của từng phương thức.
7. Không thay đổi cấu trúc danh sách trực tiếp bên ngoài iterator trong khi duyệt nếu triển khai áp dụng fail-fast.

`hasPrevious()` và `previous()` biến `ListIterator` thành công cụ duyệt hai chiều thực sự. Khi bắt đầu từ vị trí phù hợp và hiểu cursor như một ranh giới, client có thể đi lùi, đổi hướng và chỉnh sửa danh sách mà không cần tự quản lý chỉ số hoặc sao chép dữ liệu.

