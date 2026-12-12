# Cài đặt hasNext() và next() khi nút cuối trỏ tới null

Trong danh sách liên kết đơn, mỗi nút giữ một phần tử và tham chiếu đến nút kế tiếp. Nút cuối không có nút kế tiếp nên `next` của nó bằng `null`. Iterator có thể tận dụng chính quy ước này để biết khi nào lượt duyệt kết thúc: con trỏ duyệt trỏ đến một nút thì còn phần tử, còn con trỏ bằng `null` thì đã hết.

Khi tự cài đặt `Iterator<E>`, hãy để con trỏ của iterator trỏ đến **nút sẽ được trả về tiếp theo**. `hasNext()` chỉ kiểm tra con trỏ có khác `null` hay không. `next()` phải lấy giá trị tại nút hiện tại, chuyển con trỏ sang nút kế tiếp rồi trả giá trị vừa lấy. Nếu con trỏ đã là `null`, `next()` phải ném `NoSuchElementException`; không dùng `null` làm tín hiệu kết thúc vì đó không phải hành vi của hợp đồng `Iterator`.

## Mục tiêu

Sau bài học, bạn có thể:

- Mô tả mối quan hệ giữa `head`, `tail`, `node.next` và con trỏ của iterator trong danh sách liên kết đơn.
- Cài đặt `hasNext()` bằng phép kiểm tra `cursor != null`.
- Cài đặt `next()` để trả đúng phần tử và tiến con trỏ qua `node.next`.
- Xử lý danh sách rỗng, một nút, nhiều nút và lời gọi `next()` sau khi hết phần tử.
- Giải thích chính sách khi danh sách thay đổi trong lúc iterator đang hoạt động.

## Cấu trúc danh sách và quy ước kết thúc

Một danh sách liên kết đơn thường có các thành phần sau:

- `head`: nút đầu tiên; bằng `null` khi danh sách rỗng.
- `tail`: nút cuối cùng; bằng `null` khi danh sách rỗng.
- `node.next`: tham chiếu đến nút kế tiếp; bằng `null` tại nút cuối.
- `size`: số nút đang có trong danh sách.
- `cursor` của iterator: nút sẽ được trả về ở lần gọi `next()` kế tiếp.

Ví dụ danh sách có ba phần tử:

```text
head
  |
  v
+-------+    +-------+    +-------+
|  "A"  | -> |  "B"  | -> |  "C"  | -> null
+-------+    +-------+    +-------+
                            ^
                           tail
```

Trong lượt duyệt, cursor lần lượt trỏ đến A, B, C rồi chuyển thành `null`:

```text
Lượt 1: cursor -> [A] -> [B] -> [C] -> null
Lượt 2:           [A]    cursor -> [B] -> [C] -> null
Lượt 3:           [A] -> [B]    cursor -> [C] -> null
Lượt 4:           [A] -> [B] -> [C]    cursor = null
```

Khi cursor bằng `null`, iterator không còn nút nào để trả về. Điều này không phụ thuộc vào giá trị phần tử trong nút; trạng thái kết thúc được biểu diễn bằng tham chiếu nút, không phải bằng nội dung của phần tử.

## Hợp đồng của hasNext() và next()

`Iterator<E>` có hai thao tác cốt lõi cho lượt duyệt:

| Phương thức | Trách nhiệm | Điều không nên làm |
|---|---|---|
| `hasNext()` | Cho biết còn nút kế tiếp để trả về hay không | Không di chuyển cursor hoặc tiêu thụ phần tử |
| `next()` | Trả phần tử tại cursor rồi chuyển cursor sang nút kế tiếp | Không trả `null` để báo hết; không đứng yên tại nút vừa trả |

Hai phương thức phối hợp theo quy tắc:

```mermaid
flowchart TD
    A[Client gọi hasNext] --> B{cursor == null?}
    B -->|Có| C[Trả false]
    B -->|Không| D[Trả true]
    D --> E[Client gọi next]
    E --> F{cursor == null?}
    F -->|Có| G[Ném NoSuchElementException]
    F -->|Không| H[Đọc cursor.value]
    H --> I[cursor = cursor.next]
    I --> J[Trả phần tử vừa đọc]
```

`hasNext()` có thể được gọi nhiều lần liên tiếp mà không làm thay đổi kết quả hoặc vị trí duyệt, miễn là danh sách không bị thay đổi theo cách ảnh hưởng đến iterator. Client thường dùng `while (iterator.hasNext())` trước khi gọi `next()`.

## Cài đặt iterator cho danh sách liên kết đơn

Ví dụ dưới đây dùng Java 17. Danh sách giữ `head`, `tail` và `size`; `addLast` nối nút mới vào cuối. Iterator là một lớp ẩn danh có cursor riêng cho từng lần gọi `iterator()`.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class SinglyLinkedList<E> implements Iterable<E> {
    private Node<E> head;
    private Node<E> tail;
    private int size;
    private int modCount;

    public void addLast(E value) {
        Objects.requireNonNull(value, "value");

        Node<E> newNode = new Node<>(value);
        if (head == null) {
            head = newNode;
            tail = newNode;
        } else {
            tail.next = newNode;
            tail = newNode;
        }

        size++;
        modCount++;
    }

    public int size() {
        return size;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<>() {
            private Node<E> cursor = head;
            private final int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor != null;
            }

            @Override
            public E next() {
                checkForComodification();
                if (cursor == null) {
                    throw new NoSuchElementException("Đã duyệt hết danh sách");
                }

                E value = cursor.value;
                cursor = cursor.next;
                return value;
            }
        };
    }

    private static final class Node<E> {
        private final E value;
        private Node<E> next;

        private Node(E value) {
            this.value = value;
        }
    }
}
```

Trong ví dụ, `addLast` từ chối `null` để API có quy tắc dữ liệu rõ ràng. Dù vậy, điều kiện kết thúc của iterator vẫn là `cursor == null`, tức là kiểm tra tham chiếu nút. Nếu một thiết kế khác cho phép phần tử `null`, iterator vẫn có thể duyệt đúng bằng cách kiểm tra nút hiện tại thay vì kiểm tra `cursor.value`.

### Vì sao next() phải đọc trước khi tiến?

Giả sử cursor đang trỏ đến nút A. Ta cần giữ lại giá trị A trước khi chuyển cursor sang B:

```java
E value = cursor.value;  // Lưu phần tử cần trả về.
cursor = cursor.next;    // Tiến đến nút kế tiếp.
return value;            // Trả phần tử vừa lưu.
```

Nếu chuyển cursor trước rồi mới đọc `cursor.value`, iterator sẽ bỏ qua nút đầu tiên. Nếu quên chuyển cursor, mỗi lần gọi `next()` sẽ trả lại cùng một phần tử và vòng lặp có thể không kết thúc.

### Vai trò của modCount trong ví dụ

`modCount` đếm số lần danh sách bị thay đổi cấu trúc. Iterator ghi lại giá trị này khi được tạo trong `expectedModCount`. Trước mỗi thao tác duyệt, iterator so sánh hai giá trị; nếu khác nhau, nó ném `ConcurrentModificationException`. Đây là lựa chọn fail-fast giúp phát hiện việc thêm nút vào danh sách khi iterator đang hoạt động.

`ConcurrentModificationException` không có nghĩa là danh sách đã an toàn cho nhiều luồng. `modCount` chỉ hỗ trợ phát hiện một số thay đổi sai quy tắc; nó không khóa dữ liệu, không bảo đảm visibility giữa các luồng và không thay thế đồng bộ hóa. Nếu ứng dụng cần truy cập đồng thời, phải thiết kế cơ chế bảo vệ dữ liệu riêng.

## Theo dõi cursor qua các trường hợp

### Danh sách rỗng

Khi `head == null`, iterator được tạo với `cursor == null`:

1. `hasNext()` trả về `false`.
2. `next()` ném `NoSuchElementException`.
3. Không có nút nào được truy cập.

### Danh sách có một nút

Giả sử `head` và `tail` cùng trỏ đến nút A, và `A.next == null`:

1. Ban đầu cursor trỏ A nên `hasNext()` trả `true`.
2. `next()` lưu giá trị A, rồi đặt cursor bằng `A.next`, tức `null`.
3. Lần gọi `hasNext()` tiếp theo trả `false`.
4. Gọi `next()` thêm lần nữa ném `NoSuchElementException`.

### Danh sách có nhiều nút

Với A → B → C → `null`, mỗi lần `next()` chỉ trả một nút rồi tiến đúng một liên kết. Sau khi trả C, cursor nhận `C.next`, tức `null`; lượt duyệt kết thúc tự nhiên.

| Trạng thái cursor | `hasNext()` | `next()` |
|---|---|---|
| Trỏ đến A | `true` | Trả A, chuyển sang B |
| Trỏ đến B | `true` | Trả B, chuyển sang C |
| Trỏ đến C | `true` | Trả C, chuyển sang `null` |
| Bằng `null` | `false` | Ném `NoSuchElementException` |

## Cách sử dụng từ client

Client chỉ cần biết danh sách triển khai `Iterable<E>`. Client không cần truy cập `Node`, `head` hay `tail`:

```java
SinglyLinkedList<String> names = new SinglyLinkedList<>();
names.addLast("An");
names.addLast("Bình");
names.addLast("Chi");

for (String name : names) {
    System.out.println(name);
}
```

Vòng lặp `for-each` tự gọi `iterator()`, kiểm tra `hasNext()` và lấy từng phần tử bằng `next()`. Nếu cần điều khiển trực tiếp, client có thể dùng:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String current = iterator.next();
    System.out.println(current);
}
```

Mỗi lần gọi `names.iterator()` tạo một cursor mới bắt đầu từ `head`. Vì cursor nằm trong đối tượng iterator, hai lượt duyệt không dùng chung vị trí:

```java
Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // An
```

## Thay đổi danh sách khi iterator đang hoạt động

Ví dụ đã chọn chính sách fail-fast: nếu `addLast` được gọi sau khi iterator được tạo, `modCount` thay đổi và lần gọi `hasNext()` hoặc `next()` tiếp theo sẽ ném `ConcurrentModificationException`. Cách này tránh để client vô tình dựa vào hành vi thay đổi dữ liệu không được định nghĩa trong hợp đồng.

Một cách triển khai đơn giản hơn có thể bỏ `modCount` và để cursor đi theo các liên kết hiện có. Khi đó, hành vi thêm nút phụ thuộc thời điểm thêm và vị trí cursor: nếu nút mới được nối vào cuối trước khi cursor đến nút cuối, iterator có thể đi tiếp đến nút mới; nếu cursor đã bằng `null`, iterator không tự quay lại để tìm nút vừa thêm. Hành vi này thường khó hiểu nếu không được công bố rõ.

Hãy chọn chính sách có chủ đích:

- **Fail-fast:** phát hiện thay đổi cấu trúc ngoài iterator và báo lỗi sớm; phù hợp khi cần phát hiện lỗi lập trình trong collection không đồng bộ.
- **Snapshot:** sao chép các phần tử khi tạo iterator; lượt duyệt không bị ảnh hưởng bởi thêm/xóa sau đó, đổi lại tốn O(n) thời gian và bộ nhớ để tạo snapshot.
- **Live hoặc weakly consistent:** chỉ dùng khi API mô tả chính xác cách iterator quan sát thay đổi và cấu trúc dữ liệu hỗ trợ chính sách đó.

Fail-fast không phải bảo đảm phát hiện mọi thay đổi trong mọi tình huống và không làm cho danh sách an toàn luồng. Không dùng ngoại lệ fail-fast như cơ chế điều phối giữa các luồng.

## Lỗi thường gặp khi cài đặt

- **Dùng `cursor.value == null` để kiểm tra hết phần tử:** giá trị phần tử không phải trạng thái kết thúc. Hãy kiểm tra `cursor == null`.
- **Trả `null` khi hết danh sách:** vi phạm hợp đồng `Iterator.next()`. Hãy ném `NoSuchElementException`.
- **Không tiến cursor:** `next()` trả lặp một nút và vòng lặp có thể chạy vô hạn.
- **Tiến cursor trước khi lưu giá trị:** phần tử đầu tiên bị bỏ qua.
- **Cho `hasNext()` thay đổi cursor:** gọi `hasNext()` nhiều lần sẽ làm mất phần tử hoặc thay đổi vị trí duyệt.
- **Trả cùng một iterator cho nhiều client:** các lượt duyệt chia sẻ cursor và ảnh hưởng lẫn nhau. Hãy tạo iterator mới với cursor riêng.
- **Không cập nhật `tail` khi thêm nút đầu tiên:** danh sách có thể sai trạng thái khi thêm phần tử tiếp theo.
- **Coi fail-fast là đồng bộ hóa:** `modCount` không bảo vệ cấu trúc khỏi truy cập đồng thời.

## Kiểm thử các trường hợp biên

Kiểm thử cần xác nhận cả giá trị trả về lẫn trạng thái cursor sau mỗi thao tác:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Danh sách rỗng | `hasNext()` là `false`; `next()` ném `NoSuchElementException` |
| Một phần tử | Trả đúng phần tử một lần; sau đó `hasNext()` là `false` |
| Nhiều phần tử | Trả đủ phần tử theo thứ tự liên kết từ `head` đến nút cuối |
| Gọi `hasNext()` nhiều lần | Kết quả không đổi và cursor không tiến |
| Gọi `next()` sau phần tử cuối | Ném `NoSuchElementException` |
| Hai iterator trên cùng danh sách | Mỗi iterator bắt đầu từ `head` và giữ cursor riêng |
| Thêm phần tử sau khi tạo iterator | Với chính sách fail-fast trong ví dụ, thao tác duyệt tiếp theo ném `ConcurrentModificationException` |
| Thêm `null` | `addLast` ném `NullPointerException` theo chính sách dữ liệu của ví dụ |

Ví dụ kiểm thử JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SinglyLinkedListTest {
    @Test
    void emptyListHasNoNextElement() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        Iterator<String> iterator = list.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void oneNodeIsReturnedExactlyOnce() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        list.addLast("A");
        Iterator<String> iterator = list.iterator();

        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotAdvanceCursor() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        list.addLast("A");
        list.addLast("B");
        Iterator<String> iterator = list.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void iteratorsHaveIndependentCursors() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        list.addLast("A");
        list.addLast("B");
        Iterator<String> first = list.iterator();
        Iterator<String> second = list.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
    }

    @Test
    void structuralChangeTriggersFailFastCheck() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        list.addLast("A");
        Iterator<String> iterator = list.iterator();
        list.addLast("B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

Các ca kiểm thử này bao phủ trạng thái `cursor == null`, việc tiến cursor đúng một nút mỗi lần gọi `next()`, tính không thay đổi trạng thái của `hasNext()`, tính độc lập giữa hai iterator và chính sách thay đổi cấu trúc đã chọn.

## Ghi nhớ

Với danh sách liên kết đơn có nút cuối trỏ đến `null`, con trỏ iterator trỏ đến nút kế tiếp cần trả về. `hasNext()` chỉ kiểm tra con trỏ khác `null`; `next()` kiểm tra trạng thái hết phần tử, lưu giá trị hiện tại, tiến con trỏ sang `cursor.next` rồi trả giá trị. Khi cursor đã bằng `null`, `next()` phải ném `NoSuchElementException`. Giữ các thao tác này tách biệt giúp lượt duyệt đúng thứ tự, không bỏ sót nút và kết thúc chính xác.
