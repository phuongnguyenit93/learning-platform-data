# `set()`: thay thế phần tử vừa được trả về và điều kiện trạng thái

Trong chương **Duyệt hai chiều và chỉnh sửa bằng `ListIterator<E>`** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta tìm hiểu cách thay thế phần tử ngay tại vị trí đang duyệt bằng `ListIterator.set()`. Phương thức này cho phép cập nhật phần tử gần nhất mà iterator trả về qua `next()` hoặc `previous()`, nhưng chỉ hợp lệ khi trạng thái iterator cho phép. Nắm rõ quy tắc đó giúp tránh `IllegalStateException` và không nhầm `set()` với thao tác chèn hoặc xóa.

## 1. `ListIterator.set()` làm gì?

`ListIterator<E>` mở rộng `Iterator<E>` để duyệt danh sách theo hai chiều và hỗ trợ các thao tác cập nhật tùy chọn. Phương thức:

```java
void set(E e);
```

thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()` bằng giá trị `e`.

`set()` không chèn thêm phần tử và không xóa phần tử. Vì vậy, với một danh sách có thể sửa và hỗ trợ thao tác này:

- Kích thước danh sách không thay đổi.
- Phần tử tại vị trí được chọn nhận giá trị mới.
- Vị trí con trỏ của iterator không thay đổi.
- Phần tử vừa được trả về gần nhất vẫn là mục tiêu có thể được cập nhật lại bằng `set()` cho đến khi một thao tác `add()` hoặc `remove()` làm mất điều kiện đó.

Ví dụ đơn giản:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator();

String current = iterator.next(); // Trả về "An"
iterator.set(current.toUpperCase());

System.out.println(names); // [AN, Bình, Chi]
System.out.println(iterator.next()); // Bình
```

Sau `next()`, iterator đã tiến tới khe giữa `An` và `Bình`. `set()` thay `An` bằng `AN` tại vị trí vừa đọc; con trỏ vẫn nằm trước `Bình`, nên lần `next()` tiếp theo trả về `Bình`.

## 2. Điều kiện trạng thái để gọi `set()`

Theo hợp đồng `ListIterator`, chỉ có thể gọi `set(e)` khi đã có một lần `next()` hoặc `previous()` thành công và kể từ lần di chuyển đó chưa gọi `add()` hoặc `remove()`.

Có thể hiểu quy tắc này bằng một trạng thái “phần tử vừa trả về có thể cập nhật”:

| Thao tác vừa thực hiện | Có thể gọi `set()`? | Lý do |
|---|---|---|
| Vừa tạo iterator | Không | Chưa có phần tử nào được trả về. |
| `next()` thành công | Có | Phần tử vừa trả về là mục tiêu cập nhật. |
| `previous()` thành công | Có | Phần tử vừa trả về là mục tiêu cập nhật. |
| `hasNext()`, `hasPrevious()` hoặc đọc chỉ số | Giữ trạng thái trước đó | Các thao tác này không trả về phần tử và không vô hiệu hóa mục tiêu cập nhật. |
| `set()` thành công | Có thể tiếp tục `set()` | `set()` không làm mất quyền cập nhật phần tử vừa trả về. |
| `add()` thành công | Không | Thao tác chèn vô hiệu hóa mục tiêu cập nhật trước đó. |
| `remove()` thành công | Không | Phần tử vừa trả về đã bị xóa, nên không còn mục tiêu để thay thế. |

Một quy tắc dễ nhớ là: **`next()` hoặc `previous()` mở quyền `set()`; `add()` hoặc `remove()` đóng quyền đó; `set()` tự nó không đóng quyền đó.**

## 3. `IllegalStateException` khi chưa có phần tử hợp lệ để thay thế

Nếu gọi `set()` trước lần `next()` hoặc `previous()` thành công, iterator không biết phần tử nào cần được thay thế. Trong trường hợp này, `set()` ném `IllegalStateException`.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.set("Chi"); // IllegalStateException
```

Ngoại lệ tương tự xảy ra nếu đã gọi `add()` hoặc `remove()` sau lần di chuyển gần nhất:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // "An": có thể set
iterator.add("Chi");  // Chèn tại con trỏ; mục tiêu set cũ bị vô hiệu hóa
iterator.set("Dũng"); // IllegalStateException
```

Sau `add()`, cần gọi `next()` hoặc `previous()` thành công để xác lập một phần tử mới có thể thay thế. `set()` không áp dụng cho phần tử vừa chèn chỉ vì phần tử đó nằm sát con trỏ. Vì sau `add()` con trỏ nằm ngay sau phần tử mới, có thể gọi `previous()` để lấy chính phần tử vừa chèn làm phần tử vừa trả về, rồi mới gọi `set()`.

Tương tự, sau khi xóa phần tử bằng `remove()`, phải di chuyển thành công tới một phần tử khác trước khi gọi `set()`:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // "An"
iterator.remove();     // Xóa "An", không còn mục tiêu set
iterator.set("Dũng"); // IllegalStateException

String next = iterator.next(); // "Bình": thiết lập mục tiêu mới
iterator.set("BÌNH");
```

Trong ví dụ trên, lời gọi `set()` ngay sau `remove()` là sai trạng thái. Lần `next()` tiếp theo trả về `Bình` và mở lại quyền cập nhật.

## 4. Có thể gọi `set()` nhiều lần sau một lần di chuyển

`set()` không làm thay đổi trạng thái “phần tử vừa trả về”. Vì vậy, nhiều lần gọi `set()` liên tiếp có thể thay thế cùng phần tử:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.set("AN");
iterator.set("AN NGUYỄN");

System.out.println(names); // [AN NGUYỄN, Bình]
```

Lần `next()` tiếp theo hoặc `previous()` tiếp theo sẽ cập nhật mục tiêu vừa trả về thành phần tử mới nhất. Các thao tác kiểm tra như `hasNext()` không làm thay đổi quyền `set()`:

```java
ListIterator<String> iterator = names.listIterator();
String current = iterator.next();

if (iterator.hasNext()) {
    iterator.set(current.toUpperCase()); // Vẫn hợp lệ
}
```

## 5. `set()` sau `next()` và sau `previous()`

Hai hướng di chuyển đều có thể thiết lập phần tử mục tiêu cho `set()`. Khác biệt là con trỏ nằm ở hai phía khác nhau của phần tử vừa trả về.

**Sau `next()`**

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

String current = iterator.next(); // "Bình", con trỏ sang vị trí 2
iterator.set("BÌNH");

System.out.println(names);              // [An, BÌNH, Chi]
System.out.println(iterator.nextIndex()); // 2
```

**Sau `previous()`**

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator(2);

String current = iterator.previous(); // "Bình", con trỏ lùi về vị trí 1
iterator.set("BÌNH");

System.out.println(names);               // [An, BÌNH, Chi]
System.out.println(iterator.nextIndex()); // 1
```

Ở cả hai ví dụ, `set()` thay thế đúng phần tử vừa được trả về. Nó không tự dịch con trỏ thêm lần nữa.

## 6. Phân biệt `set()`, `add()` và `remove()`

Ba thao tác cập nhật của `ListIterator` có mục đích và ảnh hưởng trạng thái khác nhau:

| Phương thức | Tác dụng trên danh sách | Ảnh hưởng kích thước | Ảnh hưởng quyền `set()` |
|---|---|---:|---|
| `set(e)` | Thay phần tử vừa được trả về gần nhất | Không đổi | Vẫn có thể `set()` lại cùng phần tử. |
| `add(e)` | Chèn phần tử tại vị trí con trỏ | Tăng 1 | Vô hiệu hóa mục tiêu cũ. |
| `remove()` | Xóa phần tử vừa được trả về gần nhất | Giảm 1 | Vô hiệu hóa mục tiêu cũ. |

Ví dụ kết hợp:

```java
List<String> names = new ArrayList<>(List.of("An", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("Bình");      // [An, Bình, Chi]
iterator.previous();        // Trả về "Bình", mở quyền set
iterator.set("BÌNH");      // [An, BÌNH, Chi]
iterator.remove();          // [An, Chi], đóng quyền set
```

Sau `add()`, lời gọi `previous()` lấy phần tử vừa chèn làm phần tử vừa trả về. Khi đó `set()` hợp lệ. Sau `remove()`, phần tử này bị xóa và quyền `set()` bị đóng cho đến lần di chuyển thành công tiếp theo.

## 7. Khi danh sách không hỗ trợ thay thế

`set()` là thao tác tùy chọn. Không phải mọi `ListIterator` đều cho phép thay phần tử. Nếu danh sách không hỗ trợ cập nhật, `set()` ném `UnsupportedOperationException` ngay cả khi trạng thái iterator hợp lệ.

Ví dụ, `List.of()` tạo danh sách không sửa đổi được:

```java
List<String> names = List.of("An", "Bình");
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.set("AN"); // UnsupportedOperationException
```

Trong khi đó, `ArrayList` hỗ trợ `set()`:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.set("AN"); // Hợp lệ
```

Danh sách được tạo bằng `Arrays.asList(array)` có kích thước cố định nhưng cho phép `set()`. Điều này cho thấy “không thể thêm hoặc xóa” không đồng nghĩa “không thể thay thế phần tử”. Hãy kiểm tra hợp đồng của loại danh sách cụ thể.

## 8. Các ngoại lệ liên quan đến `set()`

| Ngoại lệ | Khi nào có thể xảy ra | Cách xử lý |
|---|---|---|
| `IllegalStateException` | Chưa có `next()`/`previous()` thành công, hoặc đã gọi `add()`/`remove()` sau lần di chuyển gần nhất | Di chuyển tới phần tử bằng `next()` hoặc `previous()` trước khi gọi `set()`. |
| `UnsupportedOperationException` | Iterator hoặc danh sách không hỗ trợ thay thế phần tử | Dùng danh sách có thể sửa hoặc tạo danh sách kết quả mới. |
| `ClassCastException` | Kiểu runtime của phần tử không tương thích với danh sách, nếu implementation kiểm tra điều này | Bảo đảm giá trị thay thế phù hợp với kiểu phần tử mà danh sách chấp nhận. |
| `IllegalArgumentException` | Một thuộc tính của giá trị khiến implementation từ chối thay thế | Kiểm tra các ràng buộc riêng của collection. |

Hai ngoại lệ trọng tâm về trạng thái và khả năng sửa là `IllegalStateException` và `UnsupportedOperationException`. `ClassCastException` và `IllegalArgumentException` có thể xuất hiện khi implementation có ràng buộc riêng đối với giá trị thay thế.

## 9. Kiểm thử trạng thái `set()` bằng JUnit 5

Các kiểm thử sau xác nhận `set()` hoạt động sau `next()` và `previous()`, có thể được gọi liên tiếp, đồng thời bị từ chối khi trạng thái không hợp lệ hoặc danh sách không hỗ trợ sửa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorSetTest {
    @Test
    void setReplacesElementReturnedByNext() {
        List<String> names = new ArrayList<>(List.of("An", "Bình"));
        ListIterator<String> iterator = names.listIterator();

        assertEquals("An", iterator.next());
        iterator.set("AN");

        assertEquals(List.of("AN", "Bình"), names);
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void setReplacesElementReturnedByPrevious() {
        List<String> names = new ArrayList<>(List.of("An", "Bình"));
        ListIterator<String> iterator = names.listIterator(names.size());

        assertEquals("Bình", iterator.previous());
        iterator.set("BÌNH");

        assertEquals(List.of("An", "BÌNH"), names);
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void setCanBeCalledMoreThanOnceForTheLastReturnedElement() {
        List<String> names = new ArrayList<>(List.of("An"));
        ListIterator<String> iterator = names.listIterator();

        iterator.next();
        iterator.set("AN");
        iterator.set("An Nguyễn");

        assertEquals(List.of("An Nguyễn"), names);
    }

    @Test
    void setRequiresSuccessfulNextOrPreviousAndNoInterveningAddOrRemove() {
        List<String> names = new ArrayList<>(List.of("An", "Bình"));
        ListIterator<String> iterator = names.listIterator();

        assertThrows(IllegalStateException.class, () -> iterator.set("X"));

        iterator.next();
        iterator.add("Chi");
        assertThrows(IllegalStateException.class, () -> iterator.set("X"));

        List<String> otherNames = new ArrayList<>(List.of("An", "Bình"));
        ListIterator<String> otherIterator = otherNames.listIterator();
        otherIterator.next();
        otherIterator.remove();
        assertThrows(IllegalStateException.class, () -> otherIterator.set("X"));
    }

    @Test
    void setIsUnsupportedForAnUnmodifiableList() {
        List<String> names = List.of("An", "Bình");
        ListIterator<String> iterator = names.listIterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class,
            () -> iterator.set("AN"));
    }
}
```

Kiểm thử đầu và thứ hai xác nhận phần tử được trả về từ cả hai hướng đều có thể thay thế. Kiểm thử thứ ba xác nhận nhiều lần `set()` liên tiếp vẫn tác động lên phần tử vừa trả về gần nhất. Kiểm thử thứ tư xác nhận trạng thái ban đầu và trạng thái sau `add()` không cho gọi `set()`. Kiểm thử cuối phân biệt lỗi trạng thái với lỗi collection không hỗ trợ thao tác cập nhật.

## 10. Checklist trước khi gọi `ListIterator.set()`

- Đã gọi `next()` hoặc `previous()` thành công chưa?
- Kể từ lần di chuyển đó có gọi `add()` hoặc `remove()` không?
- Iterator có đang đại diện cho danh sách hỗ trợ thay thế phần tử không?
- Giá trị mới có phù hợp với kiểu và các ràng buộc của danh sách không?
- Có cần giữ nguyên vị trí con trỏ sau khi thay thế không? `set()` không tự di chuyển con trỏ.

## Ghi nhớ

`ListIterator.set(e)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Chỉ gọi được khi lần di chuyển đó thành công và chưa có `add()` hoặc `remove()` chen vào. `set()` không thay đổi kích thước hay vị trí con trỏ, và có thể được gọi nhiều lần liên tiếp cho cùng phần tử. Nếu iterator không hỗ trợ cập nhật, thao tác ném `UnsupportedOperationException`; nếu trạng thái không hợp lệ, thao tác ném `IllegalStateException`.
