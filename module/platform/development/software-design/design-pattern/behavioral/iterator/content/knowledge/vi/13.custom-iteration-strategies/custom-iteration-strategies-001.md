# Duyệt thuận và duyệt ngược với cùng kiểu phần tử

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Thiết kế một collection cung cấp cả lượt duyệt thuận và lượt duyệt ngược mà không đổi kiểu phần tử.
- Giải thích vì sao `iterator()` nên có một thứ tự mặc định rõ ràng và vì sao thứ tự thay thế cần API có tên.
- Cài đặt iterator với cursor riêng cho từng hướng duyệt.
- Cung cấp một `Iterable<E>` view để dùng `for-each` theo chiều ngược.
- Chọn cách triển khai phù hợp với mảng, danh sách liên kết và cấu trúc dữ liệu khác.
- Kiểm thử thứ tự, iterator độc lập, collection rỗng và thay đổi cấu trúc trong lúc duyệt.

## Một tập hợp, hai hướng duyệt

Một collection thường có một thứ tự duyệt mặc định. Với danh sách công việc, thứ tự đó có thể là thứ tự thêm vào. Nhưng có những tình huống client cần duyệt cùng các phần tử theo chiều ngược lại: hiển thị lịch sử mới nhất trước, xử lý các bước từ cuối về đầu hoặc hoàn tác một chuỗi thao tác.

Hai hướng duyệt không cần hai kiểu phần tử hay hai collection khác nhau. Cùng một `Sequence<E>` có thể cung cấp:

- `iterator()` để duyệt từ đầu đến cuối theo thứ tự mặc định.
- `reverseIterator()` để duyệt từ cuối về đầu.
- `reversed()` trả về một `Iterable<E>` view, giúp client dùng cú pháp `for-each` theo chiều ngược.

Mỗi iterator có cursor riêng. Tạo iterator thuận không làm thay đổi cursor của iterator ngược; tạo hai iterator ngược cũng tạo hai lượt duyệt độc lập.

```mermaid
flowchart TD
    A[Sequence<E>] --> B[iterator()]
    A --> C[reverseIterator()]
    A --> D[reversed(): Iterable<E>]
    B --> E[Cursor 0 đến n-1]
    C --> F[Cursor n-1 đến 0]
    D --> G[for-each gọi reverseIterator()]
    E --> H[Cùng kiểu phần tử E]
    F --> H
    G --> H
```

Điểm cốt lõi là thay đổi **chiến lược và thứ tự duyệt**, không thay đổi kiểu dữ liệu mà client nhận được.

## Vì sao iterator() chỉ nên đại diện một thứ tự mặc định?

`Iterable<E>` định nghĩa một phương thức `iterator()` để bắt đầu một lượt duyệt. Vòng lặp `for-each` gọi phương thức này. Vì vậy, nếu một collection triển khai `Iterable<E>`, client có thể dự đoán được thứ tự mặc định khi viết:

```java
for (Task task : tasks) {
    process(task);
}
```

Nếu `iterator()` thay đổi hướng dựa trên một cờ toàn cục hoặc trạng thái ẩn, cùng một đoạn mã có thể duyệt theo hướng khác nhau mà lời gọi không thể hiện điều đó. Điều này làm API khó đọc và dễ gây lỗi khi có nhiều client cùng duyệt.

Hãy giữ `iterator()` cho một thứ tự mặc định ổn định theo hợp đồng, rồi đặt tên rõ ràng cho các chiến lược khác:

```java
for (Task task : tasks) {                 // thuận: cũ đến mới
    process(task);
}

for (Task task : tasks.reversed()) {      // ngược: mới đến cũ
    process(task);
}
```

Hai vòng lặp đều nhận `Task`. Client không cần đổi kiểu biến, viết một lớp collection khác hoặc tự thao tác chỉ số.

## Hợp đồng của iterator thuận và iterator ngược

Trước khi cài đặt, cần định nghĩa rõ các điểm sau:

| Nội dung | Duyệt thuận | Duyệt ngược |
|---|---|---|
| Phần tử đầu tiên | Phần tử ở vị trí logic 0. | Phần tử ở vị trí logic `size - 1`. |
| Bước tiếp theo | Tăng vị trí theo thứ tự collection. | Giảm vị trí theo thứ tự collection. |
| Phần tử cuối cùng | Phần tử ở vị trí logic `size - 1`. | Phần tử ở vị trí logic 0. |
| Collection rỗng | Không có phần tử. | Không có phần tử. |
| Kiểu phần tử | `E`. | `E`. |
| Iterator mới | Bắt đầu lại ở đầu. | Bắt đầu lại ở cuối. |

Nếu collection cho phép phần tử trùng lặp, cả hai iterator vẫn trả về đủ số lần xuất hiện. Duyệt ngược đảo thứ tự xuất hiện, không loại bỏ phần tử trùng.

Nếu thứ tự mặc định của collection không được bảo đảm, không thể hứa rằng iterator ngược là phép đảo chính xác của iterator thuận. Muốn có quan hệ đảo ngược, collection phải có một thứ tự nền xác định cho cả hai chiến lược.

## Cursor cho hai hướng duyệt

Với một cấu trúc truy cập theo chỉ số, cursor có thể là số nguyên:

- Iterator thuận khởi tạo `cursor = 0`, trả `elements[cursor]` rồi tăng cursor.
- Iterator ngược khởi tạo `cursor = size - 1`, trả `elements[cursor]` rồi giảm cursor.

Điều kiện còn phần tử cũng khác nhau:

```java
// Thuận
boolean hasNext() {
    return cursor < size;
}

// Ngược
boolean hasNext() {
    return cursor >= 0;
}
```

Ở cả hai hướng, `next()` vẫn có cùng ý nghĩa theo hợp đồng `Iterator<E>`: trả về phần tử kế tiếp trong thứ tự của iterator hiện tại. Với iterator ngược, “kế tiếp” là phần tử đứng trước trong thứ tự gốc.

Không nên để cursor trong collection. Nếu collection chỉ có một cursor dùng chung, hai client duyệt đồng thời sẽ làm thay đổi vị trí của nhau. Cursor phải thuộc về từng iterator.

## Cài đặt Sequence<E> với hai chiến lược

Ví dụ dưới đây dùng `ArrayList<E>` để lưu phần tử theo thứ tự thêm vào. `iterator()` tạo iterator thuận; `reverseIterator()` tạo iterator ngược; `reversed()` trả về một `Iterable<E>` view để dùng với `for-each`.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Sequence<E> implements Iterable<E> {
    private enum Direction {
        FORWARD,
        REVERSE
    }

    private final List<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public E removeAt(int index) {
        E removed = elements.remove(index);
        modCount++;
        return removed;
    }

    public E set(int index, E element) {
        return elements.set(index, element);
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new DirectionalIterator(Direction.FORWARD);
    }

    public Iterator<E> reverseIterator() {
        return new DirectionalIterator(Direction.REVERSE);
    }

    public Iterable<E> reversed() {
        return this::reverseIterator;
    }

    private final class DirectionalIterator implements Iterator<E> {
        private final Direction direction;
        private final int expectedModCount = modCount;
        private int cursor;

        private DirectionalIterator(Direction direction) {
            this.direction = direction;
            this.cursor = direction == Direction.FORWARD
                    ? 0
                    : elements.size() - 1;
        }

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return direction == Direction.FORWARD
                    ? cursor < elements.size()
                    : cursor >= 0;
        }

        @Override
        public E next() {
            checkForComodification();
            if (!hasNext()) {
                throw new NoSuchElementException();
            }

            E value = elements.get(cursor);
            cursor += direction == Direction.FORWARD ? 1 : -1;
            return value;
        }
    }
}
```

### Phân tích thiết kế

1. `Sequence<E>` triển khai `Iterable<E>`, nên vòng `for-each` mặc định gọi `iterator()` và duyệt thuận.
2. `reverseIterator()` tạo một `DirectionalIterator` mới với hướng `REVERSE`.
3. `reversed()` trả về một `Iterable<E>` view. Mỗi lần client gọi `iterator()` trên view, method reference gọi `reverseIterator()` và tạo cursor ngược mới.
4. Cả hai iterator trả về cùng kiểu `E`; không cần ép kiểu hoặc chuyển đổi phần tử.
5. `expectedModCount` được chụp khi tạo iterator. `add` và `removeAt` tăng `modCount`, nên thay đổi cấu trúc bên ngoài lượt duyệt làm iterator fail-fast.
6. `set` chỉ thay giá trị tại vị trí hiện có nên không tăng `modCount` theo hợp đồng của ví dụ.

Iterator không override `remove()`, vì vậy phương thức mặc định của `Iterator` ném `UnsupportedOperationException`. Nếu muốn hỗ trợ xóa qua iterator ở cả hai hướng, cần định nghĩa rõ cách cập nhật cursor sau khi xóa và cập nhật `expectedModCount` như một thao tác do chính iterator sở hữu.

`modCount` ở đây chỉ minh họa fail-fast trong một collection không đồng bộ hóa. Nó không làm `Sequence` an toàn luồng và không bảo đảm phát hiện mọi sửa đổi đồng thời.

## Sử dụng cả hai hướng với for-each

Client có thể duyệt thuận bằng chính collection và duyệt ngược qua view:

```java
Sequence<String> history = new Sequence<>();
history.add("Đăng nhập");
history.add("Mở tài liệu");
history.add("Lưu thay đổi");

System.out.println("Theo thời gian:");
for (String action : history) {
    System.out.println(action);
}

System.out.println("Mới nhất trước:");
for (String action : history.reversed()) {
    System.out.println(action);
}
```

Kết quả:

```text
Theo thời gian:
Đăng nhập
Mở tài liệu
Lưu thay đổi

Mới nhất trước:
Lưu thay đổi
Mở tài liệu
Đăng nhập
```

`reversed()` là view tạo iterator mới mỗi lần duyệt, không tạo bản sao danh sách. Vì vậy, nếu collection thay đổi trước khi một vòng lặp mới bắt đầu, iterator ngược mới sẽ phản ánh trạng thái hiện tại. Nếu collection thay đổi cấu trúc trong lúc iterator đang chạy, iterator của ví dụ sẽ phát hiện thay đổi theo cơ chế fail-fast best-effort.

## Dùng Iterator tường minh khi cần điều khiển vòng lặp

`for-each` phù hợp khi muốn xử lý tất cả phần tử. Nếu cần dừng sớm, kết hợp nhiều điều kiện hoặc truyền iterator cho một thuật toán khác, có thể gọi iterator tường minh:

```java
Iterator<String> newestFirst = history.reverseIterator();
while (newestFirst.hasNext()) {
    String action = newestFirst.next();
    if (action.equals("Mở tài liệu")) {
        break;
    }
    audit(action);
}
```

Iterator ngược vẫn tuân theo giao diện `Iterator<E>`, nên client có thể dùng cùng mẫu điều khiển với iterator thuận. Điểm khác biệt duy nhất là thứ tự phần tử được trả về.

Nếu client chỉ cần duyệt một lần ngược, `reverseIterator()` là đủ. Nếu muốn truyền một nguồn có thể duyệt ngược cho phương thức nhận `Iterable<E>`, dùng `reversed()`:

```java
static <T> void printAll(Iterable<T> source) {
    for (T value : source) {
        System.out.println(value);
    }
}

printAll(history);           // thuận
printAll(history.reversed()); // ngược
```

Hai lời gọi có cùng chữ ký và cùng kiểu phần tử. Chiến lược duyệt được biểu đạt ở đối số truyền vào.

## Nhiều iterator và duyệt lồng nhau

Mỗi iterator phải sở hữu cursor riêng. Điều này cho phép hai lượt duyệt cùng tồn tại:

```java
Iterator<String> forward = history.iterator();
Iterator<String> backward = history.reverseIterator();

System.out.println(forward.next());  // Đăng nhập
System.out.println(backward.next()); // Lưu thay đổi
System.out.println(forward.next());  // Mở tài liệu
System.out.println(backward.next()); // Mở tài liệu
```

Cursor của `forward` tăng từ 0; cursor của `backward` giảm từ vị trí cuối. Tiến iterator này không làm iterator kia thay đổi.

View `reversed()` cũng có thể được duyệt lồng với collection gốc:

```java
for (String first : history) {
    for (String last : history.reversed()) {
        compare(first, last);
    }
}
```

Mỗi vòng lặp gọi `iterator()` trên nguồn tương ứng. Với n phần tử, ví dụ tạo n² cặp và có chi phí O(n²); mục đích là minh họa trạng thái duyệt độc lập. Nếu collection bị sửa cấu trúc trong khi các iterator đang hoạt động, các iterator của ví dụ có thể phát hiện thay đổi qua `modCount`.

## Dùng ListIterator khi cấu trúc thực sự là List

Nếu dữ liệu đã được biểu diễn bằng `List<E>`, Java cung cấp sẵn `ListIterator<E>` để duyệt hai chiều trên cùng một cursor:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Bình", "Chi"));

ListIterator<String> cursor = names.listIterator();
while (cursor.hasNext()) {
    System.out.println(cursor.next());
}

while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
```

Sau vòng lặp đầu, cursor ở cuối danh sách. Vòng thứ hai dùng `previous()` để đi ngược. Nếu cần bắt đầu ngược ngay lập tức, tạo cursor ở cuối:

```java
ListIterator<String> reverse = names.listIterator(names.size());
while (reverse.hasPrevious()) {
    System.out.println(reverse.previous());
}
```

`ListIterator` phù hợp khi client cần điều khiển một cursor hai chiều, truy cập `nextIndex()`/`previousIndex()` hoặc chỉnh sửa bằng `add`, `set`, `remove`. Với một custom collection không muốn công bố ngữ nghĩa đầy đủ của `List`, hai API `iterator()` và `reverseIterator()` có thể rõ ràng hơn.

Không nên triển khai `ListIterator` chỉ để có một vòng lặp ngược nếu collection không có vị trí theo chỉ số hoặc không thể định nghĩa chính xác các quy tắc hai chiều. Hãy chọn interface theo hợp đồng thực sự mà collection hỗ trợ.

## Chiến lược ngược theo cấu trúc lưu trữ

Không phải cấu trúc nào cũng hỗ trợ duyệt ngược với cùng chi phí.

| Cấu trúc | Duyệt thuận | Duyệt ngược | Chi phí/bộ nhớ bổ sung |
|---|---|---|---|
| Mảng hoặc `ArrayList` | Cursor tăng chỉ số. | Cursor giảm chỉ số. | O(1) để tạo iterator; O(n) cho toàn lượt duyệt. |
| Danh sách liên kết đôi | Theo liên kết `next`. | Theo liên kết `previous` từ tail. | O(1) để tạo iterator nếu có tail; O(n) cho lượt duyệt. |
| Danh sách liên kết đơn | Theo liên kết `next`. | Có thể dùng stack các nút hoặc tạo snapshot. | Thường cần O(n) bộ nhớ bổ sung hoặc phải đi lại từ đầu cho từng phần tử. |
| Cây | Theo thứ tự duyệt đã chọn, ví dụ inorder. | Có thể đảo thứ tự bằng stack hoặc đi nhánh theo quy tắc ngược. | Thường O(h) bộ nhớ stack với h là chiều cao cây. |
| Luồng dữ liệu chỉ tiến | Đọc tuần tự từ nguồn. | Không thể tự nhiên quay ngược nếu nguồn không hỗ trợ. | Cần lưu/buffer dữ liệu hoặc mở nguồn có khả năng đọc ngược. |

### Mảng và ArrayList

Đây là trường hợp đơn giản nhất. Iterator ngược khởi tạo chỉ số ở `size - 1` và giảm một sau mỗi phần tử. Không cần sao chép danh sách hoặc đảo dữ liệu tại chỗ. Việc đảo tại chỗ sẽ làm thay đổi thứ tự collection gốc và ảnh hưởng đến mọi client.

### Danh sách liên kết đôi

Nếu mỗi nút có cả `next` và `previous`, iterator ngược có thể bắt đầu ở tail rồi đi theo `previous`. Nếu collection giữ tham chiếu tail, việc tạo iterator có thể O(1). Nếu không có tail, cần tìm nút cuối trước khi duyệt.

### Danh sách liên kết đơn

Nút chỉ trỏ đến phần tử tiếp theo nên không thể đi từ nút hiện tại về nút trước. Một iterator ngược có thể dùng stack chứa các nút theo thứ tự thuận, sau đó pop từ cuối; cách này cần O(n) bộ nhớ. Một lựa chọn khác là tạo snapshot danh sách rồi duyệt chỉ số giảm dần. Không nên giả vờ rằng reverse traversal có chi phí O(1) mỗi bước nếu cấu trúc không hỗ trợ.

### Cây và các chiến lược duyệt

Với cây tìm kiếm nhị phân, inorder traversal thường cho thứ tự khóa tăng dần. Duyệt ngược có thể dùng reverse inorder: thăm nhánh phải, nút hiện tại, rồi nhánh trái. Một stack giữ đường đi giúp mỗi nút được thăm một lần. Cả hai hướng vẫn trả về cùng kiểu phần tử; chỉ thứ tự thăm nút thay đổi.

## Snapshot view hay live view?

`reversed()` trong ví dụ là live view: nó không sao chép phần tử khi được tạo. Mỗi lần gọi `iterator()` trên view, iterator ngược mới đọc trạng thái collection hiện tại.

Một API khác có thể chọn snapshot view:

```java
public Iterable<E> reversedSnapshot() {
    List<E> copy = new ArrayList<>(elements);
    return () -> new Iterator<E>() {
        private int cursor = copy.size() - 1;

        @Override
        public boolean hasNext() {
            return cursor >= 0;
        }

        @Override
        public E next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            return copy.get(cursor--);
        }
    };
}
```

Snapshot view giữ dãy phần tử tại thời điểm gọi `reversedSnapshot()`. Những thay đổi cấu trúc sau đó không làm thay đổi snapshot. Đổi lại, việc tạo snapshot tốn O(n) thời gian và O(n) bộ nhớ.

Hai semantics này khác nhau:

| Đặc điểm | Live reversed view | Snapshot reversed view |
|---|---|---|
| Sao chép khi tạo view | Không | Có |
| Nhìn thấy thay đổi trước khi tạo iterator | Có, vì iterator đọc trạng thái hiện tại. | Không, vì dữ liệu đã được chụp lúc tạo snapshot. |
| Thay đổi cấu trúc khi iterator đang chạy | Có thể fail-fast theo hợp đồng. | Không ảnh hưởng đến cấu trúc snapshot. |
| Chi phí tạo view | O(1) | O(n) |
| Bộ nhớ bổ sung | O(1) cho view và cursor | O(n) cho bản sao |

Tên API nên thể hiện rõ nếu trả snapshot. Nếu `reversed()` là live view, tài liệu cần nói rõ iterator được tạo ở thời điểm nào và thay đổi collection ảnh hưởng ra sao.

## Thứ tự và thay đổi collection trong lúc duyệt

Với một live iterator, cần xác định chính sách thay đổi collection. Các lựa chọn phổ biến:

- **Fail-fast:** iterator phát hiện một số thay đổi cấu trúc ngoài iterator và ném `ConcurrentModificationException`.
- **Snapshot:** iterator tiếp tục duyệt bản chụp được tạo lúc bắt đầu.
- **Weakly consistent:** iterator có thể phản ánh một phần cập nhật đồng thời mà không bảo đảm snapshot nhất quán.

Ví dụ `Sequence<E>` chọn fail-fast cho `add` và `removeAt`. `set` không tăng `modCount` vì không đổi số lượng hoặc vị trí. Iterator ngược cũng phải kiểm tra phiên bản như iterator thuận; nếu chỉ kiểm tra một hướng, hành vi của hai API sẽ không nhất quán.

Fail-fast chỉ là best-effort và không làm collection thread-safe. `modCount` bình thường không thay thế khóa. Nếu nhiều luồng cùng thay đổi và duyệt, hãy dùng đồng bộ hóa hoặc một collection đồng thời có semantics phù hợp.

## Kiểm thử hai hướng duyệt

Các kiểm thử nên xác nhận cả thứ tự phần tử và sự độc lập của trạng thái iterator.

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Duyệt thuận danh sách có phần tử | Trả đủ phần tử từ đầu đến cuối. |
| Duyệt ngược danh sách có phần tử | Trả cùng phần tử theo thứ tự đảo ngược. |
| Duyệt collection rỗng ở cả hai hướng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException`. |
| Tạo hai iterator thuận | Cursor của hai iterator độc lập. |
| Tạo iterator thuận và ngược | Tiến một iterator không làm đổi cursor của iterator kia. |
| Duyệt qua `reversed()` hai lần | Mỗi lượt tạo iterator ngược mới và bắt đầu lại từ cuối. |
| Có phần tử trùng lặp | Cả hai hướng giữ nguyên số lần xuất hiện. |
| Thêm/xóa trong lúc iterator live đang chạy | Iterator fail-fast theo hợp đồng của collection. |
| Thay giá trị bằng `set` | Không vô hiệu hóa iterator theo hợp đồng của ví dụ. |
| Tạo snapshot rồi thay đổi collection | Snapshot giữ dãy phần tử tại thời điểm tạo. |

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SequenceTest {
    @Test
    void iteratesForwardAndBackwardWithSameElementType() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        sequence.add("B");
        sequence.add("C");

        List<String> forward = new ArrayList<>();
        for (String value : sequence) {
            forward.add(value);
        }

        List<String> backward = new ArrayList<>();
        for (String value : sequence.reversed()) {
            backward.add(value);
        }

        assertEquals(Arrays.asList("A", "B", "C"), forward);
        assertEquals(Arrays.asList("C", "B", "A"), backward);
    }

    @Test
    void forwardAndReverseIteratorsHaveIndependentCursors() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        sequence.add("B");
        sequence.add("C");

        Iterator<String> forward = sequence.iterator();
        Iterator<String> reverse = sequence.reverseIterator();

        assertEquals("A", forward.next());
        assertEquals("C", reverse.next());
        assertEquals("B", forward.next());
        assertEquals("B", reverse.next());
    }

    @Test
    void emptySequenceHasNoNextInEitherDirection() {
        Sequence<String> sequence = new Sequence<>();
        Iterator<String> forward = sequence.iterator();
        Iterator<String> reverse = sequence.reverseIterator();

        assertFalse(forward.hasNext());
        assertFalse(reverse.hasNext());
        assertThrows(NoSuchElementException.class, forward::next);
        assertThrows(NoSuchElementException.class, reverse::next);
    }

    @Test
    void eachReversedTraversalStartsAtTheEnd() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        sequence.add("B");
        sequence.add("C");
        Iterable<String> reversed = sequence.reversed();

        assertEquals("C", reversed.iterator().next());
        assertEquals("C", reversed.iterator().next());
    }

    @Test
    void structuralChangeInvalidatesBothDirections() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        Iterator<String> forward = sequence.iterator();
        Iterator<String> reverse = sequence.reverseIterator();

        sequence.add("B");

        assertThrows(ConcurrentModificationException.class, forward::hasNext);
        assertThrows(ConcurrentModificationException.class, reverse::hasNext);
    }

    @Test
    void replacingValueDoesNotInvalidateIterator() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        sequence.add("B");
        Iterator<String> reverse = sequence.reverseIterator();

        sequence.set(1, "B2");

        assertEquals("B2", reverse.next());
        assertEquals("A", reverse.next());
    }
}
```

Các kiểm thử trên xác nhận hợp đồng của `Sequence` trong một luồng. Không dựa vào `ConcurrentModificationException` để đồng bộ các luồng; fail-fast chỉ là công cụ phát hiện lỗi best-effort.

## Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng một cursor chung trong collection | Hai lượt duyệt làm thay đổi trạng thái của nhau. | Đặt cursor bên trong mỗi iterator. |
| Đổi hướng bằng cờ toàn cục | Client khác có thể đổi hướng lượt duyệt đang chạy. | Truyền hướng vào lúc tạo iterator. |
| Đổi kiểu phần tử khi duyệt ngược | Client phải ép kiểu hoặc chuyển đổi dữ liệu không cần thiết. | Cả hai iterator trả cùng `E`. |
| Đảo collection gốc trước khi duyệt | Thay đổi thứ tự mặc định và ảnh hưởng client khác. | Duyệt ngược bằng cursor hoặc view riêng. |
| Tạo bản sao mà không công bố | Chi phí O(n) và semantics snapshot bị ẩn. | Đặt tên rõ `reversedSnapshot()` hoặc tài liệu tương đương. |
| Giả định mọi cấu trúc hỗ trợ đi lùi O(1) | Có thể phát sinh chi phí O(n) hoặc bộ nhớ bổ sung. | Chọn thuật toán theo cấu trúc lưu trữ. |
| Chỉ iterator thuận kiểm tra thay đổi | Hai hướng có hành vi không nhất quán. | Áp dụng cùng chính sách phiên bản cho cả hai. |

## Kết luận

Một collection có thể cung cấp nhiều chiến lược duyệt mà vẫn trả về cùng kiểu phần tử `E`. Giữ `iterator()` cho thứ tự mặc định; cung cấp `reverseIterator()` hoặc `reversed()` cho lượt duyệt ngược có tên rõ ràng. Mỗi iterator giữ cursor riêng, còn collection quyết định cách cursor di chuyển theo cấu trúc lưu trữ. Cần công bố live hay snapshot view, chính sách khi collection thay đổi và chi phí của hướng ngược. Với thiết kế đó, client có thể chọn thứ tự duyệt mà không phụ thuộc vào cách collection lưu trữ phần tử.
