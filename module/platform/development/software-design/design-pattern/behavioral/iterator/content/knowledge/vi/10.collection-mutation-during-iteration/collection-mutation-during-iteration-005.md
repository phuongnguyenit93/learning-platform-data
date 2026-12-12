# Sử dụng ListIterator cho chèn, xóa và thay thế khi duyệt List

Khi cần thay đổi một `List<E>` ngay trong lúc duyệt, `ListIterator<E>` cung cấp các thao tác cập nhật gắn với chính lượt duyệt đó. `remove()` xóa phần tử vừa được trả về, `set(element)` thay phần tử vừa được trả về, còn `add(element)` chèn phần tử tại vị trí cursor. Nhờ iterator quản lý cursor và trạng thái cập nhật, client có thể sửa danh sách mà không tự dịch chỉ số hoặc làm iterator mất đồng bộ.

Để dùng đúng các thao tác này, cần hiểu cursor nằm giữa hai phần tử, phân biệt phần tử được trả về gần nhất với phần tử kế tiếp, và tuân thủ điều kiện gọi `add`, `set`, `remove`. Không phải mọi `List` đều hỗ trợ mọi thao tác sửa; một số implementation có kích thước cố định hoặc chỉ đọc sẽ ném `UnsupportedOperationException`.

## 1. Vì sao nên cập nhật qua ListIterator?

Vòng lặp `for-each` trên một `List` sử dụng `Iterator` ở bên dưới. Nếu gọi trực tiếp `list.remove(...)` hoặc `list.add(...)` trong thân vòng lặp, iterator đang hoạt động có thể phát hiện thay đổi cấu trúc ngoài iterator và ném `ConcurrentModificationException`.

Ví dụ không an toàn với `ArrayList`:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh", "Chi"));

for (String name : names) {
    if (name.isEmpty()) {
        names.remove(name); // Có thể gây ConcurrentModificationException
    }
}
```

Nếu chỉ cần xóa phần tử hiện tại, `Iterator.remove()` là lựa chọn phù hợp. Nếu cần vừa duyệt vừa chèn, xóa hoặc thay thế trong một danh sách, `ListIterator` cung cấp đủ ba thao tác.

```java
ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}
```

Iterator biết phần tử vừa trả về và vị trí cursor hiện tại, nên implementation có thể điều chỉnh trạng thái sau khi xóa. Client không cần tự giảm chỉ số hoặc tìm lại phần tử kế tiếp.

## 2. Cursor và phần tử được trả về gần nhất

`ListIterator` không đứng trên một phần tử. Cursor nằm giữa hai phần tử, và hướng di chuyển xác định phần tử nào được trả về:

- `next()` trả phần tử bên phải cursor, rồi di chuyển cursor sang phải.
- `previous()` trả phần tử bên trái cursor, rồi di chuyển cursor sang trái.
- `nextIndex()` là chỉ số mà `next()` sẽ trả về.
- `previousIndex()` là chỉ số mà `previous()` sẽ trả về.

Ví dụ danh sách có các phần tử `A`, `B`, `C`. Khi cursor ở giữa `A` và `B`, `next()` trả `B`; sau đó cursor ở giữa `B` và `C`. Nếu gọi `previous()` ngay sau đó, iterator trả lại `B` và đưa cursor về vị trí ban đầu.

Mô hình này quan trọng khi cập nhật. `set()` và `remove()` tác động tới phần tử được trả về gần nhất bởi `next()` hoặc `previous()`, chứ không tác động tới phần tử nằm bên phải cursor một cách mặc định.

## 3. Chèn phần tử tại cursor bằng add()

`ListIterator.add(element)` chèn phần tử ngay tại vị trí cursor. Sau khi chèn, cursor nằm ngay sau phần tử mới. Vì thế:

- `previous()` tiếp theo sẽ trả về phần tử vừa chèn.
- `next()` tiếp theo sẽ trả về phần tử vốn nằm bên phải cursor trước khi chèn.
- `add()` không cần một lần `next()` hoặc `previous()` trước đó.
- Có thể gọi `add()` nhiều lần liên tiếp; mỗi phần tử mới được chèn tại cursor hiện tại.

Ví dụ chèn `"X"` giữa `"An"` và `"Binh"`:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("X");

System.out.println(names);               // [An, X, Binh]
System.out.println(iterator.previous()); // X
System.out.println(iterator.next());     // X
System.out.println(iterator.next());     // Binh
```

Khi `listIterator(1)` được tạo, cursor ở trước `"Binh"`. `add("X")` chèn `"X"` vào vị trí đó và đưa cursor ra sau `"X"`. `previous()` quay lại lấy `"X"`; `next()` lại lấy `"X"`; lần `next()` kế tiếp mới lấy `"Binh"`.

Sau khi thêm, chỉ số kế tiếp tăng một đơn vị:

```java
ListIterator<String> iterator = names.listIterator(1);
iterator.add("X");

System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.nextIndex());     // 2
```

`add()` làm mất trạng thái “phần tử vừa được trả về” của iterator. Vì vậy, không thể gọi `set()` hoặc `remove()` ngay sau `add()` nếu chưa có lần `next()` hoặc `previous()` mới.

## 4. Xóa phần tử vừa duyệt bằng remove()

`ListIterator.remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Phương thức chỉ xóa một lần cho mỗi lần di chuyển trả về phần tử. Sau khi xóa, cần gọi `next()` hoặc `previous()` để xác lập phần tử có thể cập nhật tiếp theo.

Ví dụ xóa các chuỗi rỗng:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "", "Chi")
);

ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh, Chi]
```

Sau `next()`, cursor nằm sau phần tử vừa trả về. Khi `remove()` xóa phần tử đó, các phần tử phía sau dịch sang trái và cursor được điều chỉnh để lần `next()` tiếp theo không bỏ qua phần tử vừa dịch chuyển vào vị trí bị xóa.

### Xóa sau khi duyệt ngược

`remove()` cũng xóa đúng phần tử vừa được trả về bởi `previous()`:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator(names.size());

System.out.println(iterator.previous()); // Chi
iterator.remove();

System.out.println(names);               // [An, Binh]
System.out.println(iterator.previous()); // Binh
```

Sau khi `previous()` trả về `"Chi"`, cursor đã nằm trước `"Chi"`. Xóa phần tử này không cần dịch cursor thêm một vị trí; phần tử đứng trước vẫn là `"Binh"` và có thể được lấy bằng `previous()` tiếp theo.

## 5. Thay thế phần tử vừa duyệt bằng set()

`ListIterator.set(element)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Nó không di chuyển cursor và không thay đổi kích thước danh sách.

```java
import java.util.Locale;

List<String> names = new ArrayList<>(Arrays.asList("an", "Binh", "chi"));
ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    iterator.set(name.toUpperCase(Locale.ROOT));
}

System.out.println(names); // [AN, BINH, CHI]
```

`set()` thay phần tử vừa được `next()` trả về. Vì đây là thay giá trị tại vị trí hiện có, cursor vẫn tiếp tục từ vị trí kế tiếp. Có thể gọi `set()` nhiều lần sau cùng một lần `next()` hoặc `previous()`, miễn là chưa gọi `add()` hoặc `remove()` kể từ lần di chuyển đó.

Ví dụ thay thế sau khi duyệt ngược:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator(names.size());

String last = iterator.previous(); // Chi
iterator.set("Chi Nguyen");

System.out.println(names); // [An, Binh, Chi Nguyen]
```

Phần tử được thay là `"Chi"`, vì đó là phần tử mà `previous()` vừa trả về. Nếu muốn thay phần tử kế tiếp ở bên phải cursor, hãy gọi `next()` trước rồi mới gọi `set()`.

## 6. Quy tắc trạng thái cho add, set và remove

Các thao tác cập nhật phụ thuộc vào lịch sử gọi `next()` và `previous()`. Bảng sau giả định implementation hỗ trợ các thao tác sửa tương ứng; nếu list không hỗ trợ thao tác, `UnsupportedOperationException` có thể được ném ra bất kể trạng thái cursor:

| Trạng thái trước thao tác | `add(e)` | `set(e)` | `remove()` |
| --- | --- | --- | --- |
| Chưa gọi `next()` hoặc `previous()` | Hợp lệ nếu list hỗ trợ thêm | `IllegalStateException` | `IllegalStateException` |
| Vừa gọi `next()` hoặc `previous()` | Hợp lệ; làm mất quyền set/remove phần tử vừa trả về | Hợp lệ nếu được hỗ trợ | Hợp lệ nếu được hỗ trợ |
| Đã gọi `set()` sau lần di chuyển gần nhất | Hợp lệ; làm mất quyền set/remove phần tử đó | Có thể gọi lại `set()` | Hợp lệ nếu được hỗ trợ |
| Vừa gọi `add()` | Hợp lệ | `IllegalStateException` | `IllegalStateException` |
| Vừa gọi `remove()` | Hợp lệ | `IllegalStateException` | `IllegalStateException` |

Một số quy tắc cần nhớ:

1. `remove()` chỉ được gọi một lần cho phần tử được trả về gần nhất.
2. `set()` cần một phần tử được trả về bởi `next()` hoặc `previous()` và chưa có `add()` hoặc `remove()` sau lần di chuyển đó.
3. Gọi `set()` nhiều lần liên tiếp vẫn hợp lệ vì `set()` không làm mất trạng thái phần tử được trả về.
4. `add()` và `remove()` làm mất trạng thái cho phép `set()`/`remove()` phần tử cũ; cần di chuyển tới phần tử khác trước khi cập nhật tiếp.
5. Những thao tác cập nhật là optional operations; list không hỗ trợ chúng có thể ném `UnsupportedOperationException`.

Nếu gọi một thao tác được hỗ trợ nhưng sai trạng thái, iterator ném `IllegalStateException`. Nếu implementation không hỗ trợ thao tác, nó ném `UnsupportedOperationException`. Hai ngoại lệ này mô tả hai vấn đề khác nhau.

## 7. Kết hợp chèn, xóa và thay thế trong một lượt duyệt

Một quy trình xử lý danh sách có thể cần cả ba thao tác. Ví dụ sau:

- Xóa chuỗi rỗng.
- Chuẩn hóa tên bắt đầu bằng chữ thường `a`.
- Chèn nhãn sau tên `"Binh"`.

```java
List<String> names = new ArrayList<>(
    Arrays.asList("an", "", "Binh", "chi")
);

ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.isEmpty()) {
        iterator.remove();
        continue;
    }

    if (name.startsWith("a") || name.startsWith("c")) {
        name = name.toUpperCase(Locale.ROOT);
        iterator.set(name);
    }

    if (name.equals("Binh")) {
        iterator.add("-- đã kiểm tra --");
    }
}

System.out.println(names);
// [AN, Binh, -- đã kiểm tra --, CHI]
```

Sau `remove()`, `continue` chuyển về điều kiện `hasNext()` và lấy phần tử tiếp theo; cursor đã được điều chỉnh để không bỏ qua phần tử bị dịch chuyển. Sau `set()`, cursor không đổi. Sau `add()`, cursor nằm sau nhãn vừa chèn nên lần `next()` tiếp theo lấy phần tử vốn nằm sau nhãn đó.

Khi chèn trong vòng lặp, cần bảo đảm điều kiện chèn không tiếp tục đúng với chính phần tử vừa thêm. Nếu vòng lặp có thể đọc lại phần tử mới qua `previous()` hoặc quay lui cursor, cần thiết kế điều kiện để tránh chèn lặp vô hạn.

## 8. Vị trí cursor sau từng thao tác cập nhật

Giả sử danh sách ban đầu là `[A, B, C]` và iterator được tạo tại `listIterator(1)`, tức trước `B`:

| Thao tác | Danh sách sau thao tác | Vị trí cursor | Phần tử có thể lấy tiếp |
| --- | --- | --- | --- |
| Bắt đầu tại index 1 | `[A, B, C]` | Trước `B` | `next()` là `B`; `previous()` là `A` |
| `add(X)` | `[A, X, B, C]` | Sau `X`, trước `B` | `next()` là `B`; `previous()` là `X` |
| `next()` | `[A, X, B, C]` | Sau `B`, trước `C` | `next()` là `C`; `previous()` là `B` |
| `set(Y)` | `[A, X, Y, C]` | Không đổi | `next()` là `C`; `previous()` là `Y` |
| `remove()` | `[A, X, C]` | Trước `C` | `next()` là `C`; `previous()` là `X` |

`set()` chỉ đổi giá trị, không làm dịch chuyển cursor. `add()` chèn trước phần tử mà `next()` sẽ trả về và đặt cursor sau phần tử mới. `remove()` xóa phần tử vừa trả về và điều chỉnh cursor để tiếp tục duyệt đúng.

## 9. Khả năng cập nhật tùy thuộc implementation của List

Không phải mọi `List` đều hỗ trợ `add`, `set` và `remove` giống nhau.

| Cách tạo list | `ListIterator.set()` | `ListIterator.add()` | `ListIterator.remove()` |
| --- | --- | --- | --- |
| `new ArrayList<>(...)` | Có | Có | Có |
| `new LinkedList<>(...)` | Có | Có | Có |
| `Arrays.asList(...)` | Có | Không | Không |
| `Collections.unmodifiableList(list)` | Không | Không | Không |
| `List.of(...)` | Không | Không | Không |

`Arrays.asList(...)` tạo danh sách có kích thước cố định: có thể thay thế phần tử hiện có, nhưng không thể thêm hoặc xóa. Vì vậy `set()` có thể hoạt động trong khi `add()` và `remove()` ném `UnsupportedOperationException`.

`Collections.unmodifiableList(...)` là view không sửa được qua wrapper. `List.of(...)` cũng không cho phép cập nhật. Nếu cần chèn/xóa/thay thế, hãy tạo một `ArrayList` hoặc `LinkedList` có thể sửa:

```java
List<String> fixed = Arrays.asList("An", "Binh");
List<String> editable = new ArrayList<>(fixed);

ListIterator<String> iterator = editable.listIterator();
iterator.next();
iterator.remove(); // Hợp lệ
```

Không nên bắt `UnsupportedOperationException` rồi bỏ qua khi cập nhật là yêu cầu bắt buộc. Hãy xác định loại list mà API nhận vào và công bố rõ yêu cầu về khả năng sửa.

## 10. Thay đổi list bên ngoài iterator

Các thao tác `add`, `remove` và `set` qua chính `ListIterator` được iterator điều phối. Nếu một đoạn mã khác sửa cấu trúc list trực tiếp trong lúc iterator hoạt động, iterator fail-fast của `ArrayList` hoặc `LinkedList` có thể ném `ConcurrentModificationException` ở lần thao tác kế tiếp.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
names.add("Dung");                  // Sửa trực tiếp ngoài iterator
iterator.next();                     // Có thể ném ConcurrentModificationException
```

Fail-fast chỉ là cơ chế phát hiện lỗi best-effort, không phải khóa đồng bộ và không bảo đảm phát hiện mọi thay đổi đồng thời. Nếu nhiều luồng cùng đọc/ghi list, cần dùng khóa chung trong suốt lượt duyệt, snapshot phù hợp hoặc cấu trúc dữ liệu đồng thời có hợp đồng rõ ràng.

Thay thế giá trị tại vị trí hiện có bằng `set()` của list thường không được xem là thay đổi cấu trúc. Tuy vậy, nếu đang dùng iterator thì vẫn nên thực hiện thay thế qua `ListIterator.set()` để giữ thao tác cập nhật gắn với phần tử vừa duyệt và tuân thủ hợp đồng của iterator.

## 11. Khi nào dùng ListIterator, removeIf hoặc Stream?

`ListIterator` phù hợp khi cần kiểm soát chính xác vị trí chèn, xóa phần tử vừa đọc, thay thế phần tử vừa đọc hoặc duyệt hai chiều. Nếu chỉ cần xóa mọi phần tử thỏa điều kiện, `removeIf()` thường ngắn gọn hơn. Nếu cần tạo kết quả mới bằng lọc và biến đổi, Stream có thể diễn tả pipeline rõ ràng.

| Nhu cầu | Cách phù hợp |
| --- | --- |
| Xóa phần tử hiện tại trong khi duyệt | `Iterator.remove()` hoặc `ListIterator.remove()` |
| Chèn tại vị trí cursor | `ListIterator.add()` |
| Thay phần tử vừa đọc | `ListIterator.set()` |
| Xóa mọi phần tử theo predicate | `List.removeIf(predicate)` |
| Tạo danh sách mới đã lọc/biến đổi | `stream().filter(...).map(...).toList()` hoặc collector phù hợp phiên bản Java |
| Duyệt cả hai hướng | `ListIterator` |

Stream không sửa trực tiếp nguồn trong pipeline thông thường. Tránh thay đổi collection nguồn từ callback đang chạy trên chính collection đó; hãy tạo kết quả mới hoặc dùng API cập nhật chuyên biệt.

## 12. Kiểm thử các quy tắc cập nhật

JUnit 5 giúp xác nhận danh sách và cursor sau từng thao tác, cũng như ngoại lệ khi gọi sai trạng thái:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorMutationTest {
    @Test
    void addInsertsAtCursor() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");

        assertEquals(Arrays.asList("A", "X", "B"), values);
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterNextDeletesTheReturnedElementAndKeepsTraversalAligned() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterPreviousDeletesTheReturnedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }

    @Test
    void setReplacesTheLastReturnedElementWithoutMovingCursor() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.set("X");

        assertEquals(Arrays.asList("X", "B"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void addClearsTheStateRequiredBySetAndRemove() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();
        iterator.next();
        iterator.add("X");

        assertThrows(IllegalStateException.class, () -> iterator.set("Y"));
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void unmodifiableListRejectsIteratorMutation() {
        List<String> values = Collections.unmodifiableList(
            new ArrayList<>(Arrays.asList("A", "B"))
        );
        ListIterator<String> iterator = values.listIterator();
        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertThrows(UnsupportedOperationException.class, () -> iterator.add("X"));
        assertThrows(UnsupportedOperationException.class, () -> iterator.set("X"));
    }
}
```

Các kiểm thử xác nhận `add()` chèn đúng vị trí, `remove()` giữ cursor đồng bộ khi xóa sau cả `next()` và `previous()`, `set()` thay đúng phần tử và không di chuyển cursor, và các thao tác cập nhật bị từ chối khi trạng thái không hợp lệ hoặc list không hỗ trợ sửa.

## 13. Lỗi thường gặp

- Gọi `list.remove()` hoặc `list.add()` trực tiếp trong vòng lặp đang dùng iterator của list.
- Nghĩ rằng `set()` thay phần tử bên phải cursor mà không gọi `next()` hoặc `previous()`.
- Gọi `remove()` hai lần cho cùng một phần tử.
- Gọi `set()` hoặc `remove()` ngay sau `add()`.
- Quên rằng cursor nằm sau phần tử vừa được `add()` chèn.
- Cho rằng `Arrays.asList()` hỗ trợ thêm và xóa vì nó có kiểu `List`.
- Giả định mọi list đều hỗ trợ cập nhật qua `ListIterator`.
- Dựa vào `ConcurrentModificationException` để đồng bộ nhiều luồng.

## Kết luận

`ListIterator` cho phép chèn, xóa và thay thế phần tử trong lúc duyệt `List` bằng các thao tác gắn với cursor. `add()` chèn tại cursor và đặt cursor sau phần tử mới; `remove()` xóa phần tử được trả về gần nhất; `set()` thay phần tử được trả về gần nhất mà không di chuyển cursor. Mỗi thao tác có điều kiện trạng thái riêng và khả năng hỗ trợ phụ thuộc implementation của list. Khi dùng đúng hợp đồng, iterator duy trì vị trí duyệt nhất quán và giúp tránh lỗi do tự sửa cấu trúc collection bên ngoài vòng lặp.
