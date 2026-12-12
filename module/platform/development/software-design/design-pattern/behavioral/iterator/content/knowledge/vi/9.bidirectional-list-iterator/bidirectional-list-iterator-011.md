# Tương tác giữa add(), remove(), set() và IllegalStateException

## Mục tiêu

Sau bài học này, bạn có thể:

- Mô tả vị trí con trỏ của `ListIterator<E>` và cách `next()`, `previous()` di chuyển con trỏ.
- Giải thích khi nào `add()`, `remove()` và `set()` được phép gọi.
- Dự đoán những lời gọi nào ném `IllegalStateException` sau mỗi chuỗi thao tác.
- Phân biệt trạng thái iterator sau khi thêm, xóa hoặc thay thế phần tử.
- Sử dụng `ListIterator<E>` để chỉnh sửa danh sách trong lúc duyệt mà không làm mất đồng bộ vị trí.
- Kiểm thử các quy tắc trạng thái và nhận biết khi triển khai không hỗ trợ thao tác sửa đổi.

## ListIterator quản lý một con trỏ nằm giữa hai phần tử

`ListIterator<E>` mở rộng `Iterator<E>` và dành cho các danh sách. Ngoài `hasNext()` và `next()`, nó còn cung cấp duyệt ngược bằng `hasPrevious()` và `previous()`, chỉ số hai phía của con trỏ, cùng các thao tác chỉnh sửa `add()` và `set()`.

Điểm quan trọng nhất để hiểu các thao tác sửa đổi là: con trỏ không trỏ vào một phần tử hiện tại. Nó nằm giữa hai phần tử, tại vị trí mà phần tử tiếp theo sẽ được trả về bởi `next()`.

Với danh sách:

~~~text
Chỉ số:       0       1       2
Danh sách:  [ A ]   [ B ]   [ C ]
                ^
             cursor = 1
~~~

Ở vị trí này:

- `next()` trả về B rồi đưa con trỏ đến sau B.
- `previous()` trả về A rồi đưa con trỏ về trước A.
- `nextIndex()` trả về 1, chỉ số của phần tử mà `next()` sẽ trả về.
- `previousIndex()` trả về 0, chỉ số của phần tử mà `previous()` sẽ trả về.

Khi con trỏ ở đầu danh sách, `previousIndex()` là -1. Khi con trỏ ở cuối danh sách, `nextIndex()` bằng kích thước danh sách.

## Hợp đồng của ba thao tác sửa đổi

Ba phương thức có tác động và quy tắc trạng thái khác nhau:

| Phương thức | Tác động lên danh sách | Điều kiện trạng thái |
|---|---|---|
| `add(E e)` | Chèn phần tử ngay trước phần tử mà `next()` sẽ trả về; nếu không có phần tử kế tiếp thì chèn ở cuối. | Có thể gọi tại vị trí con trỏ hiện tại. Sau khi gọi, `remove()` và `set()` không còn hợp lệ cho đến lần `next()` hoặc `previous()` thành công tiếp theo. |
| `remove()` | Xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. | Chỉ gọi được một lần cho mỗi lần `next()` hoặc `previous()` thành công; không được gọi trước khi có phần tử vừa trả về hoặc sau `add()`. |
| `set(E e)` | Thay giá trị của phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. | Cần có lần `next()` hoặc `previous()` thành công gần nhất và không có `add()` hoặc `remove()` kể từ lần đó. |

`set()` không di chuyển con trỏ và không thay đổi số phần tử. Nhiều lần gọi `set()` liên tiếp vẫn hợp lệ nếu chưa có `add()` hoặc `remove()` sau lần di chuyển con trỏ gần nhất.

Sau một lần `add()` hoặc `remove()`, iterator không còn một phần tử vừa trả về hợp lệ để `set()` hoặc `remove()` sử dụng. Cần gọi `next()` hoặc `previous()` thành công trước khi dùng lại hai phương thức này.

## Vì sao IllegalStateException xuất hiện?

`IllegalStateException` cho biết thao tác yêu cầu một trạng thái iterator mà hiện tại không tồn tại. Lỗi không nhất thiết có nghĩa danh sách sai; thường là mã khách gọi phương thức chỉnh sửa không đúng thứ tự.

Ví dụ, khi vừa tạo iterator:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.remove();       // IllegalStateException
iterator.set("Lan");     // IllegalStateException
~~~

Chưa có `next()` hoặc `previous()` thành công nên chưa có phần tử nào được chọn để xóa hoặc thay thế.

Ngược lại, `add()` không cần một phần tử vừa trả về. Nó chèn tại vị trí con trỏ:

~~~java
ListIterator<String> iterator = names.listIterator();
iterator.add("Chi");
~~~

Sau lệnh này, danh sách là `["Chi", "An", "Binh"]` và con trỏ nằm ngay sau phần tử vừa chèn. `remove()` hoặc `set()` ngay sau đó vẫn không hợp lệ vì `add()` đã vô hiệu hóa quyền chỉnh sửa phần tử được trả về trước đó (nếu có).

## Quy tắc add(): chèn tại con trỏ và tiến qua phần tử mới

`add(e)` chèn phần tử vào vị trí con trỏ. Phần tử mới nằm trước phần tử mà `next()` sẽ trả về sau khi chèn. Con trỏ tiến qua phần tử vừa thêm, do đó lần `previous()` tiếp theo có thể trả về phần tử mới đó.

Giả sử danh sách ban đầu là A, B, C và con trỏ đang ở giữa A và B:

~~~text
Trước add("X"):

[A] | [B] [C]
     ^
   cursor
~~~

Sau `add("X")`:

~~~text
[A] [X] | [B] [C]
          ^
        cursor
~~~

Các hệ quả:

- Danh sách tăng kích thước một phần tử.
- `nextIndex()` tăng một đơn vị vì phần tử mới nằm trước phần tử kế tiếp.
- `previousIndex()` trỏ tới vị trí của phần tử vừa chèn.
- `next()` tiếp theo trả về B.
- `previous()` tiếp theo trả về X.
- `remove()` và `set()` chưa hợp lệ cho đến lần `next()` hoặc `previous()` thành công tiếp theo.

Ví dụ:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.add("Chi");

System.out.println(names);            // [An, Chi, Binh]
System.out.println(iterator.next());  // Binh
~~~

Sau khi `next()` trả về An, con trỏ nằm giữa An và Binh. `add("Chi")` chèn Chi vào vị trí đó và đưa con trỏ tới giữa Chi và Binh. Vì thế `next()` trả về Binh, không trả lại Chi.

Nếu muốn đọc lại phần tử vừa thêm, có thể gọi `previous()` ngay sau `add()`:

~~~java
iterator.add("Dung");
System.out.println(iterator.previous()); // Dung
~~~

Lần `previous()` này tạo ra một phần tử vừa trả về mới. Vì vậy `set()` hoặc `remove()` có thể được gọi sau nó theo các quy tắc tương ứng.

Có thể gọi `add()` nhiều lần liên tiếp. Mỗi lần chèn tại con trỏ và đưa con trỏ qua phần tử mới; không cần gọi `next()` hoặc `previous()` giữa các lần thêm.

## Quy tắc remove(): xóa phần tử vừa được trả về

`remove()` xóa phần tử mà lần gọi `next()` hoặc `previous()` thành công gần nhất đã trả về. Nó không xóa phần tử mà `next()` sắp trả về và cũng không nhất thiết xóa phần tử ở đầu danh sách.

### Sau next(), remove() xóa phần tử đứng trước con trỏ

Giả sử danh sách A, B, C và con trỏ ở đầu:

~~~text
[A] [B] [C]
 ^
cursor
~~~

Gọi `next()` trả A và đưa con trỏ đến giữa A và B. Gọi `remove()` sẽ xóa A:

~~~text
Trước remove():
[A] | [B] [C]

Sau remove():
| [B] [C]
^
cursor
~~~

Con trỏ lùi một vị trí chỉ số vì phần tử ở trước nó bị xóa. Lần `next()` tiếp theo trả B.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.remove();

System.out.println(names);           // [Binh, Chi]
System.out.println(iterator.next()); // Binh
~~~

### Sau previous(), remove() xóa phần tử đứng sau con trỏ

Nếu con trỏ ở cuối danh sách A, B, C, `previous()` trả C và đưa con trỏ về giữa B và C. Gọi `remove()` sẽ xóa C:

~~~text
Trước previous():
[A] [B] [C] |
             ^
           cursor

Sau previous() trả C:
[A] [B] | [C]

Sau remove():
[A] [B] |
         ^
       cursor
~~~

Trong trường hợp này, con trỏ không cần lùi thêm vì phần tử bị xóa nằm sau nó. Lần `previous()` tiếp theo trả B.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator(names.size());

System.out.println(iterator.previous()); // Chi
iterator.remove();

System.out.println(names);                // [An, Binh]
System.out.println(iterator.previous()); // Binh
~~~

### Chỉ được remove một lần cho mỗi lần di chuyển

Sau khi `next()` hoặc `previous()` trả về một phần tử, có thể gọi `remove()` một lần. Sau khi xóa, quyền xóa đó bị tiêu thụ. Gọi `remove()` thêm lần nữa mà chưa di chuyển iterator sẽ ném `IllegalStateException`.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.remove(); // Hợp lệ
iterator.remove(); // IllegalStateException
~~~

Muốn xóa phần tử tiếp theo, cần gọi `next()` hoặc `previous()` thành công để xác định phần tử mới cần xóa.

## Quy tắc set(): thay thế phần tử vừa trả về

`set(e)` thay giá trị của phần tử được trả về bởi lần `next()` hoặc `previous()` thành công gần nhất. Nó không thêm hoặc xóa phần tử, vì vậy kích thước danh sách không đổi và vị trí con trỏ không đổi.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.set("Anh");

System.out.println(names);            // [Anh, Binh, Chi]
System.out.println(iterator.next()); // Binh
~~~

Sau `next()` trả An, con trỏ nằm giữa An và Binh. `set("Anh")` thay An bằng Anh tại đúng vị trí đó. Lần `next()` tiếp theo vẫn trả Binh.

### Có thể gọi set() nhiều lần liên tiếp

Khác với `remove()`, `set()` không tiêu thụ quyền chỉnh sửa phần tử vừa trả về. Vì thế, nhiều lần `set()` liên tiếp vẫn hợp lệ:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.next();        // An
iterator.set("Anh");
iterator.set("Anh Nguyen");

System.out.println(names); // [Anh Nguyen, Binh]
~~~

Phần tử được thay thế vẫn là phần tử mà lần `next()` gần nhất trả về. `set()` không di chuyển con trỏ và không thay đổi phần tử được ghi nhận là vừa trả về.

### set() không hợp lệ sau add() hoặc remove()

Sau `add()` hoặc `remove()`, iterator không còn phần tử vừa trả về hợp lệ để thay thế. Gọi `set()` trước lần `next()` hoặc `previous()` mới sẽ ném `IllegalStateException`.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.add("Chi");
iterator.set("Dung"); // IllegalStateException
~~~

Nếu cần thay phần tử vừa chèn, hãy di chuyển ngược để lấy nó bằng `previous()` rồi gọi `set()`:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.add("Chi");
iterator.previous();   // Chi
iterator.set("Chau");  // Hợp lệ

System.out.println(names); // [Chau, An, Binh]
~~~

## Bảng trạng thái: thao tác nào được gọi tiếp?

Bảng sau tóm tắt trạng thái hợp lệ sau các thao tác. Giả sử iterator hỗ trợ cả ba thao tác sửa đổi:

| Thao tác vừa thực hiện | Gọi add() tiếp | Gọi remove() tiếp | Gọi set() tiếp |
|---|---|---|---|
| Vừa tạo iterator | Hợp lệ | IllegalStateException | IllegalStateException |
| next() thành công | Hợp lệ | Hợp lệ một lần | Hợp lệ |
| previous() thành công | Hợp lệ | Hợp lệ một lần | Hợp lệ |
| set() thành công | Hợp lệ | Hợp lệ một lần | Hợp lệ |
| add() thành công | Hợp lệ | IllegalStateException | IllegalStateException |
| remove() thành công | Hợp lệ | IllegalStateException | IllegalStateException |

Một số điểm cần chú ý:

- `add()` có thể gọi tại mọi vị trí con trỏ, kể cả trước lần duyệt đầu tiên hoặc sau khi đã tới cuối danh sách.
- `remove()` và `set()` phụ thuộc vào phần tử vừa trả về bởi `next()` hoặc `previous()`.
- `set()` không làm mất trạng thái phần tử vừa trả về, nên có thể gọi lặp lại và sau đó vẫn có thể gọi `remove()`.
- `add()` và `remove()` làm mất trạng thái phần tử vừa trả về; phải di chuyển iterator thành công trước khi `set()` hoặc `remove()` tiếp theo.
- Nếu `next()` hoặc `previous()` ném `NoSuchElementException`, không có phần tử mới được trả về. Không xem lời gọi thất bại là một lần di chuyển thành công để mở quyền `remove()` hoặc `set()`.

## Theo dõi một chuỗi thao tác hoàn chỉnh

Bắt đầu với danh sách:

~~~text
[A] [B] [C]
 ^
cursor = 0
~~~

Ta thực hiện các thao tác sau:

| Bước | Lệnh | Danh sách sau lệnh | cursor (nextIndex) | Phần tử có thể chỉnh sửa |
|---|---|---|---:|---|
| 0 | Tạo iterator ở đầu | A, B, C | 0 | Không có |
| 1 | next() trả A | A, B, C | 1 | A |
| 2 | set(X) | X, B, C | 1 | A (nay có giá trị X) |
| 3 | add(Y) | X, Y, B, C | 2 | Không có |
| 4 | next() trả B | X, Y, B, C | 3 | B |
| 5 | remove() | X, Y, C | 2 | Không có |
| 6 | previous() trả Y | X, Y, C | 1 | Y |
| 7 | set(Z) | X, Z, C | 1 | Y (nay có giá trị Z) |

Đoạn Java tương ứng:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

iterator.next();       // A, cursor = 1
iterator.set("X");     // [X, B, C]
iterator.add("Y");     // [X, Y, B, C], cursor = 2

iterator.next();       // B, cursor = 3
iterator.remove();     // [X, Y, C], cursor = 2

iterator.previous();   // Y, cursor = 1
iterator.set("Z");     // [X, Z, C]

System.out.println(values); // [X, Z, C]
~~~

Chuỗi này minh họa ba nguyên tắc: `set()` giữ quyền chỉnh sửa phần tử vừa trả về; `add()` đặt con trỏ sau phần tử mới và vô hiệu hóa `set/remove`; `remove()` xóa đúng phần tử vừa trả về và cũng vô hiệu hóa quyền chỉnh sửa cho đến lần di chuyển tiếp theo.

## Dùng ListIterator để chỉnh sửa danh sách trong lúc duyệt

Một trường hợp phổ biến là loại bỏ phần tử không còn hợp lệ. Nếu dùng enhanced for rồi gọi trực tiếp `list.remove(value)`, iterator của danh sách có thể phát hiện thay đổi cấu trúc bên ngoài và ném `ConcurrentModificationException`. Hãy dùng `ListIterator.remove()` để iterator tự cập nhật trạng thái.

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "Binh", "An", "Chi")
);

ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("An")) {
        iterator.remove();
    }
}

System.out.println(names); // [Binh, Chi]
~~~

Để chuẩn hóa giá trị tại chỗ, dùng `set()`:

~~~java
List<String> names = new ArrayList<>(
    List.of("  An  ", " Binh", "Chi  ")
);

ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    iterator.set(name.trim());
}

System.out.println(names); // [An, Binh, Chi]
~~~

Để chèn một phần tử trước phần tử đầu tiên thỏa điều kiện:

~~~java
List<Integer> scores = new ArrayList<>(
    List.of(45, 60, 75)
);

ListIterator<Integer> iterator = scores.listIterator();

while (iterator.hasNext()) {
    int score = iterator.next();

    if (score >= 70) {
        iterator.previous(); // Đưa con trỏ về trước phần tử 75
        iterator.add(100);
        break;
    }
}

System.out.println(scores); // [45, 60, 100, 75]
~~~

Trong ví dụ này, sau khi `next()` trả 75, con trỏ nằm sau 75. Gọi `previous()` trả lại 75 và đưa con trỏ về trước phần tử đó. Vì vậy `add(100)` chèn 100 trước 75. Nếu bỏ lời gọi `previous()`, phần tử mới sẽ được chèn sau 75 vì con trỏ đang nằm phía sau nó.

## Phương thức sửa đổi là tùy chọn của triển khai

`ListIterator<E>` định nghĩa `add()`, `remove()` và `set()`, nhưng không có nghĩa mọi danh sách đều hỗ trợ mọi thao tác. Đây là các thao tác tùy chọn; nếu không hỗ trợ, triển khai ném `UnsupportedOperationException`.

Ví dụ:

- `ArrayList` và `LinkedList` hỗ trợ thêm, xóa và thay thế qua `ListIterator`.
- Danh sách tạo bằng `Arrays.asList(...)` có kích thước cố định. `set()` được hỗ trợ, nhưng `add()` và `remove()` không được hỗ trợ.
- Danh sách từ `List.of(...)` không sửa đổi được; các thao tác sửa đổi qua iterator đều không được hỗ trợ.
- `Collections.unmodifiableList(list)` cung cấp view không cho sửa; iterator của view không cho phép sửa đổi.

~~~java
List<String> fixed = Arrays.asList("A", "B");
ListIterator<String> iterator = fixed.listIterator();

iterator.next();
iterator.set("X"); // Hợp lệ

iterator.add("C"); // UnsupportedOperationException
~~~

Hãy phân biệt hai ngoại lệ:

| Ngoại lệ | Ý nghĩa |
|---|---|
| `IllegalStateException` | Thao tác không hợp lệ với trạng thái hiện tại của iterator, ví dụ chưa có phần tử vừa trả về. |
| `UnsupportedOperationException` | Triển khai không hỗ trợ loại thao tác sửa đổi đó, kể cả khi trạng thái iterator hợp lệ. |

Một lời gọi có thể thất bại vì trạng thái hoặc vì khả năng của triển khai. Ví dụ, gọi `remove()` trước `next()` trên iterator không hỗ trợ xóa có thể dẫn đến `UnsupportedOperationException` tùy triển khai; mã khách không nên phụ thuộc vào thứ tự kiểm tra nội bộ của một iterator không hỗ trợ thao tác đó.

## Thay đổi danh sách ngoài ListIterator

Với các triển khai như `ArrayList` và `LinkedList`, iterator thường có cơ chế fail-fast. Nếu mã khách sửa đổi cấu trúc danh sách trực tiếp trong khi iterator đang hoạt động, lần gọi iterator tiếp theo có thể ném `ConcurrentModificationException`.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

names.add("Chi"); // Thay đổi cấu trúc ngoài iterator

iterator.next(); // Có thể ném ConcurrentModificationException
~~~

Khi dùng `iterator.add()` hoặc `iterator.remove()`, chính iterator cập nhật trạng thái và phiên bản sửa đổi mà nó theo dõi. Những iterator khác trên cùng danh sách có thể bị fail-fast sau thay đổi đó.

`set()` thay giá trị phần tử nhưng không thay đổi kích thước hay cấu trúc danh sách. Với các triển khai thông dụng như `ArrayList`, đây không phải thay đổi cấu trúc và không làm tăng số lần sửa đổi cấu trúc.

Fail-fast chỉ là cơ chế phát hiện best-effort, không phải bảo đảm đồng bộ đa luồng. Nếu nhiều luồng cần đọc và sửa danh sách, phải dùng đồng bộ hóa hoặc cấu trúc dữ liệu phù hợp. Không dựa vào `ConcurrentModificationException` để điều phối luồng.

## Kiểm thử hợp đồng add(), remove() và set()

Kiểm thử cần xác nhận cả nội dung danh sách, vị trí con trỏ và ngoại lệ theo trạng thái. Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

import org.junit.jupiter.api.Test;

class ListIteratorMutationTest {

    @Test
    void addInsertsBeforeNextAndMovesCursorPastInsertedElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");

        assertEquals(Arrays.asList("A", "X", "B", "C"), values);
        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterNextDeletesTheReturnedElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterPreviousDeletesTheReturnedElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }

    @Test
    void setCanBeRepeatedAfterOneSuccessfulNext() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B")
        );
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        iterator.set("X");
        iterator.set("Y");

        assertEquals(Arrays.asList("Y", "B"), values);
    }

    @Test
    void addInvalidatesRemoveAndSetUntilNextMovement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B")
        );
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        iterator.add("X");

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class,
            () -> iterator.set("Y"));

        assertEquals("B", iterator.next());
        iterator.set("Y");

        assertEquals(Arrays.asList("A", "X", "Y"), values);
    }

    @Test
    void removeCanOnlyBeCalledOncePerSuccessfulMovement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B")
        );
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void setIsIllegalBeforeAnySuccessfulMovement() {
        List<String> values = new ArrayList<>(Arrays.asList("A"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class,
            () -> iterator.set("X"));
    }

    @Test
    void fixedSizeListSupportsSetButNotAddOrRemove() {
        List<String> values = Arrays.asList("A", "B");
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        iterator.set("X");
        assertEquals(Arrays.asList("X", "B"), values);

        assertThrows(UnsupportedOperationException.class,
            () -> iterator.add("C"));
    }
}
~~~

Các kiểm thử xác minh:

1. `add()` chèn trước phần tử kế tiếp và đưa con trỏ qua phần tử mới.
2. `remove()` xóa phần tử vừa trả về sau cả `next()` và `previous()`.
3. `set()` có thể gọi lặp lại sau một lần di chuyển thành công.
4. `add()` làm `remove()` và `set()` không hợp lệ cho đến lần di chuyển tiếp theo.
5. `remove()` chỉ được gọi một lần cho mỗi lần di chuyển thành công.
6. `set()` trước lần di chuyển đầu tiên ném `IllegalStateException`.
7. Danh sách kích thước cố định có thể hỗ trợ `set()` nhưng từ chối `add()`.

## Quy trình chọn thao tác đúng

Khi cần chỉnh sửa danh sách trong lúc duyệt, hãy tự hỏi:

1. Con trỏ đang đứng giữa những phần tử nào?
2. Phần tử cần sửa có phải phần tử vừa được trả về bởi `next()` hoặc `previous()` không?
3. Muốn thay giá trị, xóa phần tử vừa trả về hay chèn tại vị trí con trỏ?
4. Sau lần `add()` hoặc `remove()` gần nhất, đã có lần `next()` hoặc `previous()` thành công mới chưa?
5. Triển khai danh sách có hỗ trợ thao tác sửa đổi đang gọi không?
6. Có mã nào khác sửa cấu trúc danh sách trực tiếp trong lúc iterator hoạt động không?

Hãy dùng `set()` để thay giá trị của phần tử vừa trả về, `remove()` để xóa phần tử vừa trả về và `add()` để chèn tại con trỏ. Khi hiểu rõ trạng thái mà mỗi thao tác tiêu thụ hoặc giữ lại, bạn có thể kết hợp ba phương thức mà không gọi sai thứ tự và không làm lệch lượt duyệt.

