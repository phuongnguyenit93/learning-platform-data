# Kiểm thử ListIterator đổi hướng, chỉ số con trỏ và chuỗi add/set/remove

Trong mẫu thiết kế **Iterator**, mã sử dụng duyệt phần tử thông qua một giao diện mà không cần biết collection lưu dữ liệu ra sao. Java cung cấp `Iterator` cho việc duyệt một chiều và `ListIterator` dành riêng cho `List` khi cần đi tới, đi lui, xem chỉ số con trỏ hoặc thay đổi danh sách ngay tại vị trí đang duyệt. Để dùng `ListIterator` chính xác, cần hiểu con trỏ nằm giữa hai phần tử và mỗi thao tác `add`, `set`, `remove` thay đổi trạng thái hợp lệ của các thao tác tiếp theo.

Sau bài học, bạn có thể:

- Mô tả vị trí con trỏ của `ListIterator` trước và sau `next()` hoặc `previous()`.
- Tính đúng `nextIndex()` và `previousIndex()` tại đầu, giữa và cuối danh sách.
- Dự đoán vị trí chèn và sự điều chỉnh con trỏ sau `add()` hoặc `remove()`.
- Xác định chuỗi lời gọi `add()`, `set()`, `remove()` hợp lệ hay gây `IllegalStateException`.
- Viết kiểm thử cho việc đổi hướng, chỉ số, trường hợp biên và các thao tác không được hỗ trợ.

## 1. Con trỏ nằm giữa các phần tử

`ListIterator<E>` mở rộng khả năng của `Iterator<E>` cho danh sách. Ngoài `hasNext()` và `next()`, nó có `hasPrevious()` và `previous()` để duyệt ngược; `nextIndex()` và `previousIndex()` để xem chỉ số; cùng `add()`, `set()` và `remove()` để thay đổi danh sách tại vị trí iterator.

Điểm quan trọng nhất là **con trỏ không trỏ trực tiếp vào một phần tử**. Nó nằm giữa hai phần tử. Với danh sách:

```text
Chỉ số:       0       1       2
Danh sách:   [A]     [B]     [C]
             ^       ^       ^       ^
Vị trí:      0       1       2       3
```

Có `n` phần tử thì có `n + 1` vị trí con trỏ: trước phần tử đầu, giữa từng cặp phần tử và sau phần tử cuối. Nếu con trỏ đang ở vị trí `c`:

- `nextIndex()` trả về `c`, là chỉ số của phần tử mà `next()` sẽ trả về. Nếu con trỏ ở cuối danh sách, giá trị này bằng `size()`.
- `previousIndex()` trả về `c - 1`, là chỉ số của phần tử mà `previous()` sẽ trả về. Nếu con trỏ ở đầu danh sách, giá trị này là `-1`.
- `hasNext()` và `hasPrevious()` chỉ kiểm tra khả năng di chuyển, không di chuyển con trỏ.
- `nextIndex()` và `previousIndex()` cũng chỉ đọc trạng thái, không làm thay đổi con trỏ.

Có thể tạo iterator tại một vị trí cụ thể bằng `list.listIterator(index)`. Chỉ số hợp lệ nằm trong đoạn từ `0` đến `list.size()` tính cả hai đầu. Con trỏ được đặt ngay trước phần tử có chỉ số `index`; nếu `index == size()`, con trỏ nằm sau phần tử cuối. Chỉ số ngoài đoạn này gây `IndexOutOfBoundsException`.

## 2. Đổi hướng không bỏ qua phần tử

`next()` trả về phần tử ngay sau con trỏ rồi dịch con trỏ sang phải một vị trí. `previous()` trả về phần tử ngay trước con trỏ rồi dịch con trỏ sang trái một vị trí. Vì vậy, đổi hướng ngay sau một lần di chuyển sẽ trả lại chính phần tử vừa được trả về:

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
ListIterator<String> it = names.listIterator();

System.out.println(it.next());       // An; con trỏ ở vị trí 1
System.out.println(it.previous());   // An; con trỏ trở về vị trí 0
System.out.println(it.next());       // An; con trỏ lại ở vị trí 1
```

Bảng dưới đây theo dõi trạng thái của cùng danh sách. `c` là vị trí con trỏ, còn hai chỉ số là giá trị API trả về sau mỗi bước.

| Thao tác | Phần tử trả về | `c` sau thao tác | `previousIndex()` | `nextIndex()` |
|---|---|---:|---:|---:|
| Tạo iterator ở đầu | — | 0 | -1 | 0 |
| `next()` | A | 1 | 0 | 1 |
| `next()` | B | 2 | 1 | 2 |
| `previous()` | B | 1 | 0 | 1 |
| `previous()` | A | 0 | -1 | 0 |

Ở đầu danh sách, gọi `previous()` sẽ ném `NoSuchElementException`. Ở cuối danh sách, gọi `next()` cũng ném ngoại lệ này. Hãy kiểm tra bằng `hasPrevious()` hoặc `hasNext()` trước khi di chuyển nếu vị trí hiện tại chưa được đảm bảo.

## 3. Quy tắc của add(), set() và remove()

Ba thao tác thay đổi danh sách có quy tắc khác nhau. `ListIterator` ghi nhớ phần tử được trả về gần nhất bởi `next()` hoặc `previous()`; có thể gọi đó là *phần tử cuối được trả về*. `set()` và `remove()` tác động lên phần tử này, còn `add()` chèn tại con trỏ.

### add(element): chèn trước phần tử kế tiếp

`add(element)` chèn phần tử mới ngay trước phần tử mà `next()` sẽ trả về, tức tại vị trí con trỏ hiện tại. Sau khi chèn, con trỏ dịch sang phải để nằm sau phần tử mới. Lệnh `add()` cũng làm mất quyền thao tác trên phần tử được trả về trước đó: phải gọi `next()` hoặc `previous()` trước khi `set()` hay `remove()` tiếp theo.

Ví dụ, danh sách là `[A, B, C]` và con trỏ ở vị trí `1` (ngay trước `B`):

```java
it.add("X");
// Danh sách: [A, X, B, C]
// Con trỏ:   [A] [X] | [B] [C]
// nextIndex() == 2, previousIndex() == 1
```

Ngay sau `add()`, nếu gọi `remove()` hoặc `set()` thì sẽ ném `IllegalStateException` vì chưa có phần tử hợp lệ được trả về kể từ lần chèn. Tuy nhiên, `previous()` lúc này trả về `X`; sau lần di chuyển đó, `set()` hoặc `remove()` có thể tác động lên `X`.

### set(element): thay thế phần tử vừa được trả về

`set(element)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Thao tác này không di chuyển con trỏ. Nó hợp lệ khi kể từ lần gọi `next()` hoặc `previous()` gần nhất chưa có `add()` hay `remove()`.

Có thể gọi `set()` nhiều lần liên tiếp để thay thế cùng phần tử. Sau `set()`, phần tử được trả về gần nhất vẫn là phần tử đó, nên `remove()` vẫn có thể xóa nó. Một lần `next()` hoặc `previous()` mới sẽ chuyển quyền thao tác sang phần tử vừa được trả về mới.

### remove(): xóa phần tử vừa được trả về

`remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Mỗi lần di chuyển chỉ cho phép tối đa một lần `remove()` đối với phần tử vừa trả về. Sau khi xóa, quyền gọi `set()` hoặc `remove()` bị xóa cho đến khi iterator di chuyển tiếp.

Vị trí con trỏ sau khi xóa phụ thuộc vào hướng di chuyển cuối cùng:

- Nếu phần tử được trả về bởi `next()`, con trỏ đã nằm ngay sau phần tử đó. Xóa phần tử làm con trỏ giảm một vị trí để vẫn đứng tại khoảng trước phần tử kế tiếp.
- Nếu phần tử được trả về bởi `previous()`, con trỏ đã nằm ngay trước phần tử đó. Xóa phần tử không làm thay đổi chỉ số con trỏ.

Ví dụ với `[A, B, C]`:

```java
ListIterator<String> it = names.listIterator();
it.next();       // Trả về A; con trỏ = 1
it.remove();     // Xóa A; con trỏ = 0, danh sách [B, C]

it = names.listIterator(names.size());
it.previous();   // Trả về C; con trỏ = 1
it.remove();     // Xóa C; con trỏ vẫn = 1, danh sách [B]
```

## 4. Bảng trạng thái các chuỗi thao tác

Bảng này tóm tắt điều kiện quan trọng của mỗi phương thức. `next()` hoặc `previous()` đặt lại phần tử cuối được trả về thành phần tử mới; `add()` và `remove()` xóa trạng thái đó. `set()` không xóa trạng thái này.

| Chuỗi lời gọi | Hợp lệ? | Giải thích |
|---|---|---|
| `next(); set(x);` | Có | `next()` đã trả về phần tử cần thay thế. |
| `previous(); remove();` | Có | `previous()` đã trả về phần tử cần xóa. |
| `next(); set(x); set(y);` | Có | Có thể thay thế lặp lại phần tử vừa trả về. |
| `next(); set(x); remove();` | Có | `set()` không làm mất quyền xóa phần tử vừa trả về. |
| `next(); remove(); remove();` | Không | Lần `remove()` đầu đã xóa phần tử và tiêu thụ quyền xóa. |
| `next(); remove(); set(x);` | Không | Sau `remove()` không còn phần tử hợp lệ để `set()`. |
| `next(); add(x); remove();` | Không | `add()` chưa trả về phần tử nào để xóa. |
| `next(); add(x); set(y);` | Không | Cần `next()` hoặc `previous()` sau `add()` trước khi `set()`. |
| `add(x); previous(); remove();` | Có | `previous()` trả về phần tử vừa chèn, sau đó có thể xóa nó. |
| `add(x); previous(); set(y);` | Có | `previous()` trả về phần tử vừa chèn, sau đó có thể thay thế nó. |

Các lời gọi không hợp lệ do trạng thái phần tử cuối được trả về thường ném `IllegalStateException`. Ngoài ra, một collection có thể không hỗ trợ một hoặc nhiều thao tác thay đổi; khi đó lời gọi tương ứng ném `UnsupportedOperationException`, kể cả khi trạng thái iterator cho phép gọi.

## 5. Ví dụ theo dõi một chuỗi add/set/remove

Ví dụ sau cho thấy con trỏ và danh sách sau từng thao tác. Danh sách ban đầu là `[A, B, C]`, iterator được đặt trước `B`:

```java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> it = values.listIterator(1);

it.add("X");
// [A, X, B, C], con trỏ sau X (vị trí 2)

String inserted = it.previous();
// inserted == "X", con trỏ trước X (vị trí 1)

it.set("Y");
// [A, Y, B, C], con trỏ không đổi

it.remove();
// [A, B, C], xóa Y; con trỏ vẫn ở vị trí 1

String next = it.next();
// next == "B", con trỏ ở vị trí 2

it.set("b");
// [A, b, C]
```

Ở đây `remove()` sau `set()` là hợp lệ vì `set()` không tiêu thụ quyền xóa. Sau `remove()`, iterator phải di chuyển để có phần tử mới hợp lệ cho `set()` hoặc `remove()`.

## 6. Viết kiểm thử cho hợp đồng ListIterator

Nên kiểm thử kết quả danh sách, phần tử trả về và cả hai chỉ số con trỏ. Chỉ kiểm tra danh sách cuối cùng có thể bỏ sót lỗi lệch con trỏ; chỉ kiểm tra giá trị trả về có thể bỏ sót lỗi cập nhật cấu trúc.

Ví dụ dùng JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ListIteratorContractTest {
    @Test
    void directionChangesAndIndicesStayConsistent() {
        List<String> values = new ArrayList<>(List.of("A", "B", "C"));
        ListIterator<String> it = values.listIterator();

        assertEquals(-1, it.previousIndex());
        assertEquals(0, it.nextIndex());
        assertEquals("A", it.next());
        assertEquals(0, it.previousIndex());
        assertEquals(1, it.nextIndex());
        assertEquals("A", it.previous());
        assertEquals(-1, it.previousIndex());
        assertEquals(0, it.nextIndex());
        assertEquals("A", it.next());
    }

    @Test
    void addSetAndRemoveUpdateTheCursorAndList() {
        List<String> values = new ArrayList<>(List.of("A", "B", "C"));
        ListIterator<String> it = values.listIterator(1);

        it.add("X");
        assertEquals(List.of("A", "X", "B", "C"), values);
        assertEquals(1, it.previousIndex());
        assertEquals(2, it.nextIndex());

        assertEquals("X", it.previous());
        it.set("Y");
        it.remove();
        assertEquals(List.of("A", "B", "C"), values);
        assertEquals(1, it.nextIndex());

        assertEquals("B", it.next());
        it.set("b");
        assertEquals(List.of("A", "b", "C"), values);
    }

    @Test
    void invalidMutationSequencesAndBoundaryMovesThrow() {
        List<String> values = new ArrayList<>(List.of("A"));
        ListIterator<String> it = values.listIterator();

        assertThrows(IllegalStateException.class, it::remove);
        assertThrows(IllegalStateException.class, () -> it.set("X"));
        assertEquals("A", it.next());
        it.remove();
        assertThrows(IllegalStateException.class, it::remove);
        assertThrows(IllegalStateException.class, () -> it.set("X"));
        assertThrows(NoSuchElementException.class, it::next);
        assertThrows(NoSuchElementException.class, it::previous);
    }
}
```

Các kiểm thử nên bổ sung những trường hợp sau tùy collection và thuật toán thực tế:

- Danh sách rỗng: `nextIndex()` bằng `0`, `previousIndex()` bằng `-1`, cả `hasNext()` và `hasPrevious()` đều `false`.
- Iterator ở chỉ số `0`, ở giữa danh sách và ở chỉ số `size()`.
- Chỉ có một phần tử; xóa phần tử đó sau `next()` và sau `previous()`.
- Thêm ở đầu, giữa và cuối; xác nhận `nextIndex()` tăng sau `add()`.
- Gọi `set()` nhiều lần; gọi `set()` sau `add()` hoặc `remove()` mà chưa di chuyển.
- Gọi `remove()` hai lần sau một lần di chuyển; gọi `remove()` trước `next()` hoặc `previous()`.
- Gọi `next()` ở cuối, `previous()` ở đầu và tạo iterator với chỉ số ngoài phạm vi.
- Dùng collection không hỗ trợ `add`, `set` hoặc `remove` để xác nhận `UnsupportedOperationException` đúng với thao tác đó.

## 7. Thay đổi từ bên ngoài và giới hạn của iterator

Khi iterator đang duyệt, nên thực hiện thay đổi cấu trúc thông qua chính iterator. Nếu mã khác gọi `list.add()` hoặc `list.remove()` làm thay đổi cấu trúc danh sách trong lúc iterator hoạt động, những implementation fail-fast như `ArrayList` có thể ném `ConcurrentModificationException` ở một thao tác iterator tiếp theo.

Fail-fast chỉ là cơ chế phát hiện lỗi theo kiểu best-effort. Không được dựa vào việc chắc chắn nhận ngoại lệ để điều phối nhiều luồng; `ListIterator` của các collection thông thường không tự cung cấp đồng bộ hóa. Nếu cần chia sẻ dữ liệu giữa nhiều luồng, phải chọn cơ chế đồng bộ hoặc cấu trúc dữ liệu phù hợp với mô hình truy cập.

Các thao tác thay đổi cũng là tùy chọn theo hợp đồng collection. `ArrayList` hỗ trợ `add`, `set`, `remove`; `List.of(...)` trả về danh sách không sửa được; `Arrays.asList(...)` có kích thước cố định, cho phép `set()` nhưng không cho phép thay đổi kích thước bằng `add()` hoặc `remove()`. Vì vậy, trước khi viết kiểm thử mutation, hãy xác định implementation đang dùng và thao tác nào nó hỗ trợ.

## 8. Checklist khi đọc hoặc tự cài đặt ListIterator

Khi phân tích một chuỗi lời gọi, hãy lần lượt hỏi:

1. Con trỏ đang ở vị trí nào trong đoạn `0..size()`?
2. Phần tử tiếp theo mà `next()` hoặc `previous()` trả về là phần tử nào?
3. Lần di chuyển gần nhất là `next()` hay `previous()`?
4. Từ lần di chuyển đó đã có `add()` hoặc `remove()` chưa? Nếu có, `set()` và `remove()` hiện không hợp lệ cho đến lần di chuyển tiếp theo.
5. Nếu `add()` hoặc `remove()` vừa xảy ra, con trỏ và các chỉ số đã được cập nhật ra sao?
6. Collection có hỗ trợ thao tác thay đổi đang gọi không?

`ListIterator` cho phép duyệt hai chiều và thay đổi danh sách ngay tại vị trí con trỏ, nhưng các thao tác phải tuân thủ một hợp đồng trạng thái rõ ràng. Hãy mô hình hóa con trỏ như một khoảng giữa hai phần tử, kiểm tra chỉ số sau mỗi bước và kiểm thử cả chuỗi hợp lệ lẫn không hợp lệ. Cách tiếp cận này giúp tránh lỗi bỏ sót phần tử, xóa nhầm vị trí và gọi `set()` hoặc `remove()` khi iterator chưa có phần tử hợp lệ để thao tác.
