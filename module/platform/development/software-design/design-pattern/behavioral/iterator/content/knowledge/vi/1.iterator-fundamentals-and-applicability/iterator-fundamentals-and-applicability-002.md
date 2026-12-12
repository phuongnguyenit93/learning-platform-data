# Mục tiêu tách thuật toán sử dụng phần tử khỏi cơ chế duyệt

Mẫu thiết kế **Iterator** thuộc nhóm mẫu hành vi (Behavioral Design Patterns). Mục tiêu của mẫu là cung cấp một cách duyệt tuần tự các phần tử mà mã sử dụng phần tử không cần biết dữ liệu được lưu trữ như thế nào. Trong Java, hai abstraction thường gặp nhất để thực hiện mục tiêu này là `Iterable<T>` và `Iterator<T>`; với danh sách, Java còn cung cấp `ListIterator<T>` để duyệt hai chiều và cập nhật phần tử.

Ý tưởng cốt lõi là tách hai trách nhiệm:

- **Thuật toán phía client** quyết định cần làm gì với từng phần tử, chẳng hạn tính tổng, lọc, in báo cáo hoặc kiểm tra điều kiện.
- **Iterator** quyết định lấy phần tử tiếp theo bằng cách nào, chẳng hạn tăng chỉ số mảng, đi theo liên kết của danh sách, duyệt cây theo thứ tự giữa hoặc đọc dữ liệu theo từng lô.

Khi hai trách nhiệm này được tách rời, cùng một thuật toán có thể làm việc với nhiều nguồn dữ liệu; đồng thời, cấu trúc lưu trữ có thể thay đổi mà không buộc mã nghiệp vụ phải viết lại cách duyệt.

## 1. Vấn đề khi thuật toán tự điều khiển cách duyệt

Giả sử một ứng dụng cần đếm số tên có độ dài lớn hơn năm ký tự. Nếu thuật toán nhận một `List<String>` và tự truy cập theo chỉ số, nó phụ thuộc trực tiếp vào API của `List`:

```java
static int countLongNames(List<String> names) {
    int count = 0;
    for (int index = 0; index < names.size(); index++) {
        if (names.get(index).length() > 5) {
            count++;
        }
    }
    return count;
}
```

Đoạn mã này phù hợp với danh sách, nhưng không thể nhận trực tiếp một `Set`, một cấu trúc dữ liệu cây tự cài đặt hoặc một nguồn dữ liệu chỉ có thể đọc tuần tự. Nếu thay đổi kiểu dữ liệu, client phải đổi cách truy cập. Việc lặp lại các vòng lặp chuyên biệt cũng khiến logic nghiệp vụ bị trộn với chi tiết lưu trữ.

Với Iterator, thuật toán chỉ cần một nguồn có thể cung cấp các phần tử tuần tự:

```java
static int countLongNames(Iterable<String> names) {
    int count = 0;
    for (String name : names) {
        if (name.length() > 5) {
            count++;
        }
    }
    return count;
}
```

Phương thức này có thể nhận `ArrayList`, `LinkedList`, `HashSet` hoặc một lớp tự cài đặt `Iterable<String>`. Thuật toán không gọi `get(index)`, không biết nguồn dùng mảng hay nút liên kết, và không tự quản lý con trỏ duyệt. Vòng lặp `for-each` trên một đối tượng `Iterable` sử dụng giao thức `Iterator` ở bên dưới.

Điều đó không có nghĩa mọi nguồn đều có cùng thứ tự. `ArrayList` duyệt theo thứ tự phần tử trong danh sách, trong khi `HashSet` không cam kết thứ tự duyệt. Nếu kết quả nghiệp vụ phụ thuộc vào thứ tự, hợp đồng của nguồn dữ liệu phải nêu rõ thứ tự cần bảo đảm.

## 2. Các vai trò trong mẫu Iterator

Mẫu Iterator thường có các vai trò sau:

| Vai trò | Trách nhiệm | Biểu hiện thường gặp trong Java |
| --- | --- | --- |
| Aggregate | Cung cấp một iterator để bắt đầu duyệt | `Iterable<T>` |
| Concrete Aggregate | Lưu trữ dữ liệu và tạo iterator phù hợp với cấu trúc của nó | `ArrayList<T>`, `HashSet<T>` hoặc lớp tự cài đặt |
| Iterator | Định nghĩa giao thức truy cập phần tử kế tiếp | `Iterator<T>` |
| Concrete Iterator | Giữ trạng thái duyệt và biết cách lấy phần tử kế tiếp | Iterator do collection trả về |
| Client | Sử dụng iterator để xử lý phần tử mà không phụ thuộc cấu trúc lưu trữ | Vòng lặp `for-each` hoặc mã gọi `hasNext()`/`next()` |

Quan hệ giữa các vai trò có thể hình dung như sau:

```mermaid
classDiagram
    class Client
    class Iterable
    class Iterator
    class Shelf
    class ShelfIterator
    Client --> Iterable : nhận nguồn dữ liệu
    Iterable <|.. Shelf
    Iterator <|.. ShelfIterator
    Shelf --> ShelfIterator : tạo iterator
```

`Iterable<T>` không nhất thiết phải là một collection. Nó chỉ thể hiện rằng đối tượng có thể cung cấp một `Iterator<T>`. Iterator thường giữ trạng thái riêng, ví dụ vị trí hiện tại trong mảng hoặc nút hiện tại trong cây. Vì vậy, hai lời gọi `iterator()` thường tạo ra hai lượt duyệt độc lập.

## 3. Tự cài đặt `Iterable` và `Iterator`

Ví dụ sau tạo một `Shelf<T>` lưu các phần tử trong `ArrayList<T>`. Lớp chỉ công khai thao tác thêm phần tử và khả năng duyệt. `ShelfIterator` quản lý vị trí hiện tại, kiểm tra còn phần tử hay không và trả về phần tử kế tiếp.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class Shelf<T> implements Iterable<T> {
    private final List<T> items = new ArrayList<>();
    private int structuralVersion;

    public void add(T item) {
        items.add(Objects.requireNonNull(item, "item"));
        structuralVersion++;
    }

    public int size() {
        return items.size();
    }

    @Override
    public Iterator<T> iterator() {
        return new ShelfIterator();
    }

    private final class ShelfIterator implements Iterator<T> {
        private int cursor;
        private final int expectedVersion = structuralVersion;

        private void checkForComodification() {
            if (expectedVersion != structuralVersion) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < items.size();
        }

        @Override
        public T next() {
            checkForComodification();
            if (cursor >= items.size()) {
                throw new NoSuchElementException();
            }
            return items.get(cursor++);
        }

        @Override
        public void remove() {
            throw new UnsupportedOperationException(
                "Shelf không hỗ trợ xóa qua iterator"
            );
        }
    }
}
```

Một client có thể sử dụng `Shelf` mà không biết nó đang dùng `ArrayList` ở bên trong:

```java
Shelf<String> shelf = new Shelf<>();
shelf.add("An");
shelf.add("Binh Nguyen");
shelf.add("Chi");

int result = countLongNames(shelf);
System.out.println(result); // 1
```

Trong ví dụ này:

1. `Shelf<T>` đóng vai trò aggregate và triển khai `Iterable<T>`.
2. Mỗi lần gọi `iterator()`, `Shelf` tạo một `ShelfIterator` mới.
3. `ShelfIterator` giữ `cursor`, nên biết phần tử tiếp theo nằm ở đâu.
4. `hasNext()` cho biết còn phần tử; `next()` trả phần tử và tiến con trỏ.
5. `next()` ném `NoSuchElementException` nếu client gọi sau khi đã hết phần tử.
6. `remove()` được khai báo rõ là không hỗ trợ, nên ném `UnsupportedOperationException`.

`structuralVersion` là phiên bản cấu trúc. Iterator ghi lại phiên bản khi được tạo và so sánh trước mỗi thao tác. Nếu `add()` làm thay đổi cấu trúc trong lúc duyệt, iterator phát hiện sai khác và ném `ConcurrentModificationException`. Đây là cơ chế fail-fast minh họa cách phát hiện thay đổi ngoài iterator; nó không phải khóa đồng bộ và không làm cho `Shelf` an toàn khi nhiều luồng cùng sửa dữ liệu.

## 4. Sử dụng các abstraction có sẵn trong Java

### `Iterable<T>`

`Iterable<T>` khai báo phương thức `iterator()`. Một đối tượng triển khai interface này có thể được dùng trong vòng lặp `for-each`:

```java
for (String name : shelf) {
    System.out.println(name);
}
```

Client chỉ cần biết nguồn có thể cung cấp iterator. Đây là abstraction phù hợp khi một thuật toán chỉ cần duyệt tuần tự và xử lý từng phần tử.

### `Iterator<T>`

Các thao tác quan trọng của `Iterator<T>` gồm:

- `hasNext()`: kiểm tra còn phần tử để đọc hay không; thao tác này không nên tự tiêu thụ phần tử.
- `next()`: trả về phần tử kế tiếp và tiến trạng thái duyệt. Nếu đã hết phần tử, phương thức phải ném `NoSuchElementException`.
- `remove()`: tùy chọn xóa phần tử vừa được trả về; iterator không hỗ trợ xóa có thể ném `UnsupportedOperationException`.
- `forEachRemaining(action)`: áp dụng hành động cho các phần tử còn lại, có từ Java 8.

Khi cần kiểm soát rõ từng bước, client có thể dùng giao thức trực tiếp:

```java
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

Không nên gọi `next()` với giả định rằng luôn còn phần tử. Hãy kiểm tra `hasNext()` hoặc xử lý `NoSuchElementException` theo hợp đồng của API.

### `ListIterator<T>`

`ListIterator<T>` dành riêng cho `List<T>` và mở rộng khả năng của `Iterator<T>`. Nó hỗ trợ duyệt tiến, duyệt lùi và cập nhật danh sách thông qua iterator:

- `hasPrevious()` và `previous()` để duyệt ngược.
- `nextIndex()` và `previousIndex()` để xem vị trí kế tiếp theo hai hướng.
- `add(element)` để chèn tại vị trí con trỏ.
- `set(element)` để thay phần tử vừa được trả về.
- `remove()` để xóa phần tử vừa được trả về.

Ví dụ loại bỏ tên rỗng và chuẩn hóa tên bắt đầu bằng chữ thường `a`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import java.util.Locale;

List<String> names = new ArrayList<>(
    Arrays.asList("an", "", "Binh", "anh")
);

ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.trim().isEmpty()) {
        iterator.remove();
    } else if (name.startsWith("a")) {
        iterator.set(name.toUpperCase(Locale.ROOT));
    }
}

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
```

Các thao tác cập nhật của `ListIterator` được điều phối qua chính iterator, giúp tránh việc sửa cấu trúc danh sách trực tiếp trong khi iterator đang hoạt động. `remove()` và `set()` chỉ hợp lệ sau một lần gọi `next()` hoặc `previous()` trả về phần tử; không thể gọi lặp lại một trong hai thao tác đó mà chưa di chuyển iterator. `add()` chèn phần tử tại vị trí con trỏ và làm thay đổi phần tử sẽ được trả về ở lần duyệt tiếp theo.

## 5. Thay đổi collection trong lúc duyệt

Thay đổi cấu trúc collection khi một iterator đang hoạt động có thể làm trạng thái duyệt mất hiệu lực. Với các collection fail-fast như `ArrayList`, thao tác thêm hoặc xóa trực tiếp trên collection trong lúc duyệt thường dẫn đến `ConcurrentModificationException` ở một thao tác iterator tiếp theo.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
for (String name : names) {
    if (name.equals("Binh")) {
        names.remove(name); // Có thể ném ConcurrentModificationException
    }
}
```

Nếu cần xóa trong lúc duyệt, dùng `Iterator.remove()` khi iterator hỗ trợ, `ListIterator.remove()` với danh sách, hoặc dùng `removeIf()` khi điều kiện lọc phù hợp:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    if (iterator.next().isEmpty()) {
        iterator.remove();
    }
}
```

Trong ví dụ `Shelf` ở trên, `remove()` cố ý không được hỗ trợ, vì vậy client phải dùng API thay thế do collection cung cấp hoặc thiết kế lại hợp đồng nếu cần xóa qua iterator.

`ConcurrentModificationException` là tín hiệu phát hiện lỗi sử dụng, không phải cơ chế đồng bộ. Hành vi fail-fast chỉ mang tính nỗ lực tốt nhất; chương trình không được dựa vào việc ngoại lệ chắc chắn xuất hiện để bảo đảm tính đúng đắn. Ngay cả khi một collection có iterator fail-fast, điều đó cũng không có nghĩa collection an toàn cho nhiều luồng.

## 6. Duyệt đồng thời và nhiều iterator

Cần phân biệt hai tình huống:

**Nhiều lượt duyệt độc lập:** mỗi lời gọi `iterator()` thường tạo một đối tượng iterator có con trỏ riêng. Hai iterator có thể bắt đầu từ đầu và tiến với tốc độ khác nhau mà không chia sẻ trạng thái con trỏ:

```java
Iterator<String> first = shelf.iterator();
Iterator<String> second = shelf.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Binh Nguyen
System.out.println(second.next()); // An
```

Hai iterator vẫn đọc cùng nguồn dữ liệu. Nếu nguồn bị thay đổi, hợp đồng của collection quyết định iterator phản ứng ra sao.

**Nhiều luồng cùng truy cập:** Iterator không tự bảo đảm an toàn luồng. Nếu một luồng sửa collection trong khi luồng khác duyệt, có thể xảy ra lỗi, dữ liệu không nhất quán hoặc ngoại lệ tùy collection. Cần chọn chính sách theo yêu cầu:

- Nếu cần khóa nhất quán cho toàn bộ lượt duyệt, đồng bộ hóa cả thao tác duyệt và thao tác cập nhật trên cùng một khóa. Với `Collections.synchronizedList`, tài liệu Java yêu cầu đồng bộ trên chính danh sách trong suốt vòng lặp.
- Nếu chấp nhận duyệt trên ảnh chụp tại thời điểm tạo iterator, `CopyOnWriteArrayList` cung cấp iterator theo snapshot; đổi lại, thao tác ghi có chi phí sao chép.
- Nếu chấp nhận kết quả phản ánh một trạng thái thay đổi theo thời gian, một số collection đồng thời như `ConcurrentHashMap` cung cấp iterator weakly consistent theo hợp đồng riêng.

Không nên chọn collection đồng thời chỉ để tránh ngoại lệ. Hãy xác định trước client cần snapshot, cần khóa để thấy trạng thái nhất quán, hay chấp nhận quan sát dữ liệu đang thay đổi.

## 7. Khi nào nên áp dụng Iterator?

Iterator phù hợp khi:

- Nhiều thuật toán cần duyệt cùng một nguồn dữ liệu nhưng mỗi thuật toán xử lý phần tử theo cách khác nhau.
- Muốn thay đổi cấu trúc lưu trữ mà không sửa client đang dùng abstraction duyệt.
- Cần ẩn cách duyệt phức tạp như duyệt cây, đồ thị, dữ liệu phân trang hoặc nguồn dữ liệu chỉ đọc được tuần tự.
- Cần nhiều chính sách duyệt, chẳng hạn duyệt theo thứ tự, duyệt ngược hoặc duyệt theo chiều sâu, trong khi client vẫn dùng một giao thức rõ ràng.

Không cần tự tạo một iterator tùy chỉnh nếu collection chuẩn đã cung cấp đúng hành vi. Với một vòng lặp đơn giản trên `List`, `Set` hoặc collection chuẩn, hãy tận dụng `Iterable` và iterator có sẵn. Nếu thuật toán cần truy cập ngẫu nhiên theo chỉ số hoặc cần thao tác đặc thù của `Map`, abstraction `Iterable` có thể không đủ; hãy dùng API phù hợp với yêu cầu đó.

Khi thiết kế iterator riêng, cần mô tả rõ thứ tự duyệt, thời điểm iterator bắt đầu quan sát dữ liệu, cách xử lý thay đổi collection, khả năng xóa phần tử, hành vi khi hết phần tử và bảo đảm an toàn luồng. Các chi tiết này là một phần hợp đồng mà client dựa vào.

## 8. Kiểm thử các trường hợp biên

Một iterator đúng cần được kiểm tra cả luồng bình thường và các trạng thái dễ gây lỗi:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Collection rỗng | `hasNext()` trả về `false`; `next()` ném `NoSuchElementException` |
| Có một phần tử | Trả đúng phần tử một lần, sau đó `hasNext()` trả về `false` |
| Gọi `hasNext()` nhiều lần | Không làm mất hoặc tiêu thụ phần tử |
| Gọi `next()` sau phần tử cuối | Ném `NoSuchElementException` |
| Tạo hai iterator | Mỗi iterator có con trỏ độc lập |
| Collection thay đổi cấu trúc | Hành vi khớp hợp đồng; iterator fail-fast có thể ném `ConcurrentModificationException` |
| Gọi `remove()` khi không hỗ trợ | Ném `UnsupportedOperationException` |
| Phần tử `null` | Hành vi khớp chính sách null được collection công bố |

Với `Shelf<T>` ở trên, có thể viết các kiểm thử JUnit 5 như sau:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ShelfTest {
    @Test
    void emptyShelfHasNoNextElement() {
        Iterator<String> iterator = new Shelf<String>().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotSkipAnElement() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("An");
        Iterator<String> iterator = shelf.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void iteratorsKeepIndependentCursors() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("An");
        shelf.add("Binh");
        Iterator<String> first = shelf.iterator();
        Iterator<String> second = shelf.iterator();

        assertEquals("An", first.next());
        assertEquals("Binh", first.next());
        assertEquals("An", second.next());
    }

    @Test
    void structuralChangeIsDetectedByAnExistingIterator() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("An");
        Iterator<String> iterator = shelf.iterator();
        shelf.add("Binh");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

Các kiểm thử này xác nhận hợp đồng của ví dụ `Shelf`: collection rỗng, ranh giới cuối, tính ổn định của `hasNext()`, trạng thái độc lập giữa các iterator và phát hiện thay đổi cấu trúc. Có thể bổ sung kiểm thử cho chính sách `null`, `remove()` và các collection chuẩn mà thuật toán thực tế sẽ nhận.

## Kết luận

Iterator tách logic xử lý phần tử khỏi logic tìm phần tử tiếp theo. Client phụ thuộc vào một giao thức duyệt ổn định, còn collection chịu trách nhiệm tạo iterator phù hợp với cách lưu trữ và hợp đồng của nó. Khi áp dụng mẫu, hãy xác định rõ thứ tự, trạng thái iterator, cách xử lý thay đổi collection và chính sách đồng thời để abstraction này thực sự giúp giảm phụ thuộc giữa thuật toán và cấu trúc dữ liệu.
