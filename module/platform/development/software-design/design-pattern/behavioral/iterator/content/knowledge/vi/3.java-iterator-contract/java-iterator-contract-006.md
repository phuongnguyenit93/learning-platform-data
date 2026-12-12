# remove(): thao tác tùy chọn trên phần tử vừa được trả về

Trong Java, `Iterator<E>` cho phép duyệt collection qua `hasNext()` và `next()`. Phương thức `remove()` bổ sung khả năng xóa phần tử đang được duyệt khỏi collection nền. Đây là **thao tác tùy chọn**: một iterator có thể hỗ trợ xóa, nhưng cũng có thể từ chối thao tác này bằng `UnsupportedOperationException`.

Điểm cốt lõi của hợp đồng là `remove()` chỉ tác động đến phần tử được trả về gần nhất bởi `next()`, và mỗi lần gọi `next()` thành công chỉ cho phép một lần xóa. Hiểu đúng điều kiện này giúp tránh lỗi trạng thái, lỗi sửa collection trong lúc duyệt và những giả định sai về mọi loại iterator.

## 1. Ý nghĩa của thao tác tùy chọn

`Iterator<E>` định nghĩa `remove()` để xóa khỏi collection nền phần tử được trả về gần nhất bởi iterator. Phương thức không nhận tham số vì iterator đã biết chính xác phần tử nào vừa được duyệt.

Ví dụ, khi duyệt danh sách `[ "An", "Bình", "Chi" ]` và gọi `next()` nhận được `"Bình"`, gọi `remove()` sẽ xóa chính phần tử ở vị trí vừa duyệt đó. Nếu danh sách có hai phần tử bằng nhau, iterator vẫn xóa lần xuất hiện mà nó vừa trả về, không phải tùy ý tìm rồi xóa một giá trị bằng nhau ở vị trí khác.

Từ “tùy chọn” có nghĩa là hợp đồng `Iterator` không bắt buộc mọi triển khai phải hỗ trợ xóa. Một số tình huống thường gặp:

- `ArrayList` và `LinkedList` hỗ trợ xóa phần tử thông qua iterator.
- Iterator lấy từ collection không thể sửa đổi, chẳng hạn `Collections.unmodifiableList(...)` hoặc danh sách bất biến tạo bằng `List.of(...)`, không hỗ trợ xóa.
- Một iterator tùy chỉnh có thể chỉ cung cấp quyền đọc và chủ động từ chối thao tác xóa.

Trong API Java hiện đại, `Iterator.remove()` có phương thức mặc định ném `UnsupportedOperationException`. Lớp iterator có thể ghi đè phương thức này nếu muốn hỗ trợ xóa. Vì vậy, chỉ nhìn thấy phương thức `remove()` trên kiểu `Iterator` không có nghĩa là đối tượng iterator cụ thể chắc chắn xóa được phần tử.

## 2. Hợp đồng gọi remove()

Hợp đồng quy định ba điều quan trọng:

1. Phải gọi `next()` thành công trước khi gọi `remove()`.
2. Sau một lần gọi `remove()` thành công, không được gọi `remove()` lần nữa cho đến khi có một lần gọi `next()` thành công tiếp theo.
3. `remove()` xóa phần tử được trả về gần nhất bởi `next()`.

Gọi `hasNext()` không làm thay đổi phần tử mà `remove()` đang tham chiếu. Vì vậy, có thể gọi `hasNext()` một hoặc nhiều lần giữa `next()` và `remove()` mà vẫn xóa đúng phần tử vừa nhận.

### Trạng thái hợp lệ và không hợp lệ

| Trạng thái trước lời gọi | Thao tác | Kết quả theo hợp đồng |
|---|---|---|
| Iterator vừa được tạo, chưa gọi `next()` | `remove()` | Ném `IllegalStateException` |
| `next()` vừa trả về phần tử A | `remove()` | Xóa A nếu iterator hỗ trợ |
| Sau khi xóa A thành công | Gọi `remove()` lần nữa | Ném `IllegalStateException` |
| Sau khi xóa A, gọi `next()` và nhận B | `remove()` | Xóa B nếu iterator hỗ trợ |
| Sau `next()` | Gọi `hasNext()` nhiều lần rồi `remove()` | Vẫn xóa phần tử vừa được `next()` trả về |

Có thể hình dung trạng thái cho phép xóa như sau:

~~~text
Iterator mới
    |
    | next() thành công
    v
Có một phần tử hợp lệ để xóa
    |
    | remove() thành công
    v
Không còn phần tử hợp lệ để xóa
    |
    | next() thành công
    v
Có một phần tử hợp lệ để xóa
~~~

Mỗi lần `next()` thành công cập nhật mục tiêu xóa thành phần tử mới nhất. `hasNext()` chỉ kiểm tra còn phần tử hay không, không tiêu thụ phần tử và không thay đổi quyền gọi `remove()`.

### Phân biệt các ngoại lệ

| Ngoại lệ | Nguyên nhân điển hình |
|---|---|
| `IllegalStateException` | Gọi `remove()` trước khi có lần `next()` thành công, hoặc gọi lại sau khi đã xóa mà chưa có lần `next()` thành công mới. |
| `UnsupportedOperationException` | Iterator không hỗ trợ thao tác xóa. |
| `ConcurrentModificationException` | Một iterator fail-fast phát hiện collection bị thay đổi cấu trúc từ bên ngoài trong lúc duyệt. |
| `NoSuchElementException` | Gọi `next()` khi iterator đã hết phần tử. |

`IllegalStateException` mô tả sai thứ tự thao tác trên iterator. `UnsupportedOperationException` mô tả khả năng mà triển khai không cung cấp. Hai lỗi này có ý nghĩa khác nhau: một iterator có hỗ trợ xóa vẫn có thể ném `IllegalStateException` nếu gọi sai thời điểm.

## 3. Dùng Iterator.remove() để xóa an toàn khi duyệt

Ví dụ sau xóa các tên bắt đầu bằng chữ N khỏi một `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

public class RemoveWhileIterating {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            Arrays.asList("An", "Nam", "Minh", "Ngọc")
        );

        Iterator<String> iterator = names.iterator();

        while (iterator.hasNext()) {
            String name = iterator.next();

            if (name.startsWith("N")) {
                iterator.remove();
            }
        }

        System.out.println(names); // [An, Minh]
    }
}
~~~

Vòng lặp thực hiện theo thứ tự:

1. `hasNext()` xác nhận còn phần tử.
2. `next()` trả về phần tử hiện tại và ghi nhận phần tử đó là mục tiêu có thể xóa.
3. Nếu phần tử thỏa điều kiện, `remove()` yêu cầu iterator xóa đúng phần tử vừa trả về.
4. Iterator cập nhật trạng thái bên trong để lần duyệt tiếp theo tiếp tục đúng vị trí.

Với danh sách dựa trên mảng, xóa một phần tử làm các phần tử phía sau dịch trái. Iterator của collection chịu trách nhiệm điều chỉnh cursor để không bỏ qua phần tử tiếp theo. Client không cần tự giảm chỉ số hoặc tính lại vị trí.

### Vì sao không gọi remove trực tiếp trên collection?

Đoạn mã sau có thể gây lỗi khi duyệt `ArrayList`:

~~~java
for (String name : names) {
    if (name.startsWith("N")) {
        names.remove(name);
    }
}
~~~

Vòng for-each sử dụng iterator ở bên trong. Lệnh `names.remove(name)` sửa cấu trúc collection trực tiếp, trong khi iterator ẩn vẫn đang giữ trạng thái duyệt cũ. Với iterator fail-fast như của `ArrayList`, thao tác tiếp theo thường phát hiện thay đổi và ném `ConcurrentModificationException`.

Hãy dùng iterator tường minh khi cần xóa có điều kiện trong lúc duyệt:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("N")) {
        iterator.remove();
    }
}
~~~

Nếu chỉ cần xóa tất cả phần tử thỏa một điều kiện đơn giản, `removeIf()` của Collection cũng là một lựa chọn rõ ràng:

~~~java
names.removeIf(name -> name.startsWith("N"));
~~~

`removeIf()` có từ Java 8. Phương thức này cũng có thể không được hỗ trợ bởi collection không thể sửa đổi. Hãy chọn cách thể hiện phù hợp: dùng `Iterator.remove()` khi logic cần thao tác theo từng bước duyệt hoặc khi đang làm việc trực tiếp với iterator; dùng `removeIf()` khi điều kiện xóa có thể biểu diễn gọn bằng predicate.

## 4. Hiện thực remove() trong một iterator tùy chỉnh

Khi tự xây dựng iterator cho danh sách tuyến tính, cần lưu vị trí phần tử vừa trả về. Một cách phổ biến là dùng hai biến:

- `cursor`: vị trí sẽ được đọc ở lần gọi `next()` tiếp theo.
- `lastReturned`: vị trí đã được trả về gần nhất; giá trị âm biểu thị chưa có phần tử hợp lệ để xóa.

Ví dụ sau minh họa cách triển khai trên một `List<E>` có hỗ trợ xóa:

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class RemovableListIterator<E> implements Iterator<E> {
    private final List<E> items;
    private int cursor;
    private int lastReturned = -1;

    RemovableListIterator(List<E> items) {
        this.items = items;
    }

    @Override
    public boolean hasNext() {
        return cursor < items.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        lastReturned = cursor;
        return items.get(cursor++);
    }

    @Override
    public void remove() {
        if (lastReturned < 0) {
            throw new IllegalStateException(
                "Cần gọi next() và chưa được remove() phần tử đó."
            );
        }

        items.remove(lastReturned);

        // Phần tử phía sau dịch trái một vị trí.
        cursor = lastReturned;

        // Vô hiệu hóa quyền xóa cho đến lần next() thành công tiếp theo.
        lastReturned = -1;
    }
}
~~~

Giả sử danh sách ban đầu là `[10, 20, 30]`:

| Thao tác | cursor trước | lastReturned trước | Kết quả | Trạng thái sau |
|---|---:|---:|---|---|
| Tạo iterator | 0 | -1 | Chưa duyệt | cursor = 0, lastReturned = -1 |
| `next()` | 0 | -1 | Trả về 10 | cursor = 1, lastReturned = 0 |
| `remove()` | 1 | 0 | Xóa 10 | Danh sách còn [20, 30], cursor = 0, lastReturned = -1 |
| `next()` | 0 | -1 | Trả về 20 | cursor = 1, lastReturned = 0 |
| `next()` | 1 | 0 | Trả về 30 | cursor = 2, lastReturned = 1 |
| `remove()` | 2 | 1 | Xóa 30 | Danh sách còn [20], cursor = 1, lastReturned = -1 |

Dòng cập nhật `cursor = lastReturned` rất quan trọng. Khi xóa phần tử tại vị trí vừa trả về, các phần tử phía sau dịch trái. Nếu giữ nguyên cursor cũ, lần `next()` kế tiếp có thể bỏ qua phần tử vừa dịch vào vị trí đó.

Việc đặt `lastReturned = -1` sau khi xóa đảm bảo không thể xóa cùng một phần tử hai lần. Một lần `next()` thành công mới đặt lại `lastReturned`.

Đây là ví dụ rút gọn để giải thích hợp đồng và điều chỉnh cursor. Nó giả định danh sách nền hỗ trợ `remove(index)` và không bị thay đổi cấu trúc từ bên ngoài trong khi iterator đang hoạt động. Một triển khai dùng thực tế cần xác định chính sách thay đổi collection; nếu chọn fail-fast, hãy lưu và kiểm tra phiên bản cấu trúc như các iterator của collection chuẩn.

## 5. Iterator không hỗ trợ xóa

Client nên dự đoán rằng `remove()` có thể không được hỗ trợ. Không nên gọi thử rồi xem có lỗi hay không như một cách kiểm tra năng lực trong luồng xử lý chính; hãy hiểu hợp đồng của collection hoặc iterator mà chương trình đang dùng.

Ví dụ, iterator của danh sách chỉ đọc không cho phép xóa:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

public class UnsupportedRemoveExample {
    public static void main(String[] args) {
        List<Integer> readOnly = Collections.unmodifiableList(
            Arrays.asList(1, 2, 3)
        );

        Iterator<Integer> iterator = readOnly.iterator();

        System.out.println(iterator.next()); // 1
        iterator.remove(); // UnsupportedOperationException
    }
}
~~~

Lời gọi `next()` vẫn có thể đọc dữ liệu. Chỉ thao tác sửa bị từ chối. Điều này thể hiện sự tách biệt giữa khả năng duyệt và khả năng thay đổi collection.

Nếu một API nhận vào `Iterable<E>` hoặc `Iterator<E>` bất kỳ, không nên âm thầm giả định rằng nó có thể xóa. Nếu chức năng bắt buộc phải xóa, hãy thể hiện yêu cầu đó trong hợp đồng API, hoặc yêu cầu một collection có thể sửa đổi và xác nhận chính sách này ở nơi tạo iterator.

## 6. Quan hệ với ListIterator

`ListIterator<E>` mở rộng `Iterator<E>` cho danh sách và hỗ trợ duyệt hai chiều. Ngoài `next()`, nó còn có `previous()`; ngoài `remove()`, nó cung cấp `add()` và `set()`.

Với `ListIterator`, `remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Nó vẫn chỉ được gọi một lần sau mỗi lần gọi `next()` hoặc `previous()` thành công. Sau khi gọi `remove()` hoặc `add()`, không thể gọi `set()` cho đến khi có lần duyệt hợp lệ tiếp theo theo hợp đồng của `ListIterator`.

Ví dụ:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

public class ListIteratorRemoveExample {
    public static void main(String[] args) {
        List<String> tasks = new ArrayList<>(
            Arrays.asList("Đọc", "Tạm hoãn", "Viết", "Tạm hoãn")
        );

        ListIterator<String> iterator = tasks.listIterator();

        while (iterator.hasNext()) {
            String task = iterator.next();

            if (task.equals("Tạm hoãn")) {
                iterator.remove();
            }
        }

        System.out.println(tasks); // [Đọc, Viết]
    }
}
~~~

Khi chỉ cần duyệt xuôi, `Iterator` là đủ. Dùng `ListIterator` khi cần duyệt ngược hoặc cần thêm, thay thế phần tử theo hợp đồng của danh sách. Dù có thêm thao tác, nguyên tắc xóa phần tử vừa duyệt vẫn cần được tuân thủ.

## 7. Thay đổi collection từ bên ngoài và duyệt đồng thời

`Iterator.remove()` là cách yêu cầu iterator thực hiện việc xóa trong lượt duyệt hiện tại. Nó không biến collection thành cấu trúc an toàn cho nhiều luồng và cũng không cho phép một thread khác tùy ý thay đổi collection trong lúc iterator hoạt động.

Hợp đồng `Iterator` quy định hành vi không xác định nếu collection nền bị sửa đổi trong lúc duyệt theo cách khác ngoài các thao tác được thực hiện qua iterator, trừ khi triển khai cụ thể quy định chính sách khác. Một số iterator fail-fast phát hiện thay đổi cấu trúc và ném `ConcurrentModificationException`. Đây là cơ chế phát hiện lỗi best-effort, không phải bảo đảm đồng bộ hóa và cũng không phải kết quả bắt buộc cho mọi iterator.

Với nhiều thread, cần chọn collection đồng thời phù hợp, dùng snapshot hoặc đồng bộ hóa cả quá trình duyệt và cập nhật theo hợp đồng của collection. Không nên dùng `ConcurrentModificationException` như cơ chế điều phối luồng.

## 8. Kiểm thử hợp đồng remove()

Kiểm thử cần bao phủ cả khả năng xóa và các trạng thái không hợp lệ. Với JUnit 5, có thể kiểm tra các trường hợp chính sau:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class IteratorRemoveTest {
    @Test
    void removesTheMostRecentlyReturnedElement() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(10, 20, 30)
        );
        Iterator<Integer> iterator = values.iterator();

        assertEquals(10, iterator.next());
        assertEquals(20, iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList(10, 30), values);
    }

    @Test
    void removeBeforeNextIsIllegal() {
        Iterator<Integer> iterator = new ArrayList<>(
            Arrays.asList(1, 2)
        ).iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void cannotRemoveTwiceAfterOneNext() {
        Iterator<Integer> iterator = new ArrayList<>(
            Arrays.asList(1, 2)
        ).iterator();

        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void hasNextDoesNotInvalidateTheLastReturnedElement() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        assertEquals(1, iterator.next());
        assertTrue(iterator.hasNext());
        iterator.remove();

        assertEquals(Arrays.asList(2), values);
    }

    @Test
    void unmodifiableCollectionRejectsRemove() {
        List<Integer> values = Collections.unmodifiableList(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        iterator.next();

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

Các kiểm thử trên xác nhận rằng:

- Phần tử bị xóa là phần tử trả về gần nhất, kể cả khi đã gọi `next()` nhiều lần.
- Không thể xóa trước lần `next()` thành công đầu tiên.
- Không thể xóa hai lần cho cùng một lần duyệt.
- `hasNext()` không làm mất quyền xóa phần tử vừa trả về.
- Collection không thể sửa đổi từ chối thao tác xóa bằng `UnsupportedOperationException`.

Khi kiểm thử một iterator tùy chỉnh, hãy bổ sung ca kiểm tra cursor sau khi xóa phần tử đầu, giữa và cuối danh sách; xóa liên tiếp các phần tử thỏa điều kiện; và hành vi khi collection nền không hỗ trợ xóa. Nếu triển khai fail-fast, kiểm tra riêng việc sửa cấu trúc từ bên ngoài theo chính sách mà iterator công bố.

## 9. Checklist sử dụng remove()

Trước khi gọi hoặc hiện thực `Iterator.remove()`, hãy xác nhận:

1. Iterator cụ thể có hỗ trợ xóa hay có thể ném `UnsupportedOperationException`?
2. Đã có lần `next()` thành công và chưa xóa phần tử đó chưa?
3. Phần tử cần xóa có đúng là phần tử được trả về gần nhất không?
4. Nếu đang duyệt collection tuyến tính, cursor có được điều chỉnh sau khi phần tử bị xóa không?
5. Collection có bị sửa đổi từ bên ngoài trong lúc iterator hoạt động không?
6. Nếu có nhiều thread, chính sách đồng bộ hóa hoặc snapshot có phù hợp với collection không?
7. Kiểm thử đã bao gồm `IllegalStateException`, `UnsupportedOperationException` và các trường hợp biên chưa?

`remove()` cho phép iterator phối hợp việc duyệt và xóa thông qua một hợp đồng nhất quán. Khi client tôn trọng điều kiện “một lần xóa sau một lần next() thành công”, và triển khai quản lý đúng phần tử vừa trả về, việc xóa trong lúc duyệt sẽ giữ được thứ tự và trạng thái của lượt duyệt.

