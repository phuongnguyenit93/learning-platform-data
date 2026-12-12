# Con trỏ nằm giữa các phần tử và ý nghĩa của vị trí size()

**ListIterator<E>** cho phép duyệt danh sách theo cả hai hướng. Để hiểu đúng các thao tác **next()**, **previous()**, **nextIndex()** và **previousIndex()**, hãy hình dung con trỏ của iterator nằm ở một khoảng trống giữa hai phần tử, thay vì nằm trực tiếp trên một phần tử.

Với danh sách có **size()** phần tử, có **size() + 1** vị trí con trỏ hợp lệ: trước phần tử đầu tiên, giữa các cặp phần tử liên tiếp và sau phần tử cuối cùng. Vì vậy, vị trí **size()** là vị trí hợp lệ ở cuối danh sách. Tại đó, **hasNext()** trả về **false**, nhưng **hasPrevious()** vẫn trả về **true** nếu danh sách không rỗng. Đây là cơ sở để duyệt ngược danh sách bằng cách khởi tạo **ListIterator** tại **list.size()**.

## 1. Con trỏ là một khoảng trống giữa các phần tử

Giả sử danh sách có ba phần tử:

~~~text
Chỉ số phần tử:    0       1       2
                 +-----+-------+-------+
Danh sách:       | An  | Binh  | Chi   |
                 +-----+-------+-------+
Vị trí con trỏ:   ^       ^       ^       ^
Chỉ số con trỏ:   0       1       2       3
~~~

Con trỏ không trỏ vào **An**, **Binh** hay **Chi**. Nó chỉ khoảng trống nơi phần tử tiếp theo sẽ được lấy bởi **next()**. Phần tử ngay bên trái con trỏ là phần tử mà **previous()** sẽ lấy.

Với danh sách có **n** phần tử:

- **nextIndex()** trả về chỉ số của phần tử mà **next()** sẽ trả về tiếp theo; giá trị nằm trong khoảng từ **0** đến **n**.
- **previousIndex()** trả về chỉ số của phần tử mà **previous()** sẽ trả về tiếp theo; giá trị nằm trong khoảng từ **-1** đến **n - 1**.
- **hasNext()** tương đương với việc **nextIndex() < size()**.
- **hasPrevious()** tương đương với **previousIndex() >= 0**.

Hai chỉ số này mô tả hai phía của cùng một khoảng trống. Ở vị trí **k**, **nextIndex()** bằng **k** và **previousIndex()** bằng **k - 1**.

## 2. Ý nghĩa đặc biệt của vị trí size()

Với danh sách **["An", "Binh", "Chi"]**, **size()** bằng **3**. Vị trí con trỏ **3** nằm sau phần tử cuối cùng:

~~~text
                 +-----+-------+-------+
Danh sách:       | An  | Binh  | Chi   |
                 +-----+-------+-------+
Vị trí con trỏ:   0       1       2       3^
                                               cuối danh sách
~~~

Tại vị trí cuối:

| Biểu thức | Kết quả | Ý nghĩa |
|---|---:|---|
| **nextIndex()** | **3** | Nếu gọi **next()**, phần tử cần lấy có chỉ số 3, nhưng chỉ số này nằm ngoài danh sách. |
| **previousIndex()** | **2** | **previous()** sẽ lấy phần tử cuối cùng, ở chỉ số 2. |
| **hasNext()** | **false** | Không còn phần tử ở bên phải con trỏ. |
| **hasPrevious()** | **true** | Có phần tử ở bên trái con trỏ. |

Do đó, **list.listIterator(list.size())** là cách hợp lệ để bắt đầu duyệt ngược từ cuối danh sách:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");
ListIterator<String> iterator = names.listIterator(names.size());

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// Chi
// Binh
// An
~~~

**size()** là số lượng phần tử, đồng thời là chỉ số của vị trí con trỏ sau phần tử cuối cùng. Nó không phải chỉ số của phần tử cuối cùng. Chỉ số phần tử cuối cùng là **size() - 1**, nếu danh sách không rỗng.

## 3. Miền vị trí hợp lệ của ListIterator

Phương thức **listIterator()** không tham số bắt đầu tại vị trí **0**. Phương thức **listIterator(int index)** cho phép chọn vị trí bắt đầu, với điều kiện:

\[
0 \le index \le list.size()
\]

Hai đầu mút đều hợp lệ:

- **listIterator(0)**: con trỏ nằm trước phần tử đầu tiên. Có thể gọi **next()** nếu danh sách không rỗng, nhưng chưa thể gọi **previous()**.
- **listIterator(list.size())**: con trỏ nằm sau phần tử cuối cùng. Có thể gọi **previous()** nếu danh sách không rỗng, nhưng chưa thể gọi **next()**.

Giá trị nhỏ hơn **0** hoặc lớn hơn **size()** làm **listIterator(index)** ném **IndexOutOfBoundsException**.

Một số vị trí biên thường gặp:

| Kích thước danh sách | Vị trí con trỏ | nextIndex() | previousIndex() | hasNext() | hasPrevious() |
|---:|---:|---:|---:|---|---|
| 0 | 0 | 0 | -1 | false | false |
| 1 | 0 | 0 | -1 | true | false |
| 1 | 1 | 1 | 0 | false | true |
| 3 | 3 | 3 | 2 | false | true |

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");

ListIterator<String> fromStart = names.listIterator(0);
ListIterator<String> fromMiddle = names.listIterator(1);
ListIterator<String> fromEnd = names.listIterator(names.size());

System.out.println(fromStart.nextIndex());  // 0
System.out.println(fromMiddle.nextIndex()); // 1
System.out.println(fromEnd.nextIndex());    // 3
~~~

Vị trí **1** nằm giữa **An** và **Binh**. Gọi **next()** tại đó trả về **Binh**; gọi **previous()** tại đó trả về **An**.

## 4. next() và previous() di chuyển con trỏ như thế nào?

Hai thao tác di chuyển theo hướng ngược nhau và đều trả về phần tử ở một phía của con trỏ:

- **next()** lấy phần tử ngay bên phải con trỏ, sau đó đưa con trỏ qua bên phải phần tử đó.
- **previous()** lấy phần tử ngay bên trái con trỏ, sau đó đưa con trỏ về bên trái phần tử đó.

~~~mermaid
flowchart LR
    A["Trước An"] -->|"next() trả An"| B["Giữa An và Binh"]
    B -->|"next() trả Binh"| C["Giữa Binh và Chi"]
    C -->|"next() trả Chi"| D["Sau Chi"]
    D -->|"previous() trả Chi"| C
    C -->|"previous() trả Binh"| B
    B -->|"previous() trả An"| A
~~~

Ví dụ với danh sách ba phần tử:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");
ListIterator<String> iterator = names.listIterator(1);

System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
System.out.println(iterator.next());          // Binh
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previous());      // Binh
System.out.println(iterator.nextIndex());     // 1
~~~

Sau khi **next()** trả về **Binh**, con trỏ nằm sau **Binh**. Gọi **previous()** ngay sau đó trả lại chính **Binh** và đưa con trỏ về vị trí trước **Binh**. Tương tự, gọi **next()** ngay sau một lần **previous()** thành công sẽ trả lại phần tử vừa được lấy bởi **previous()**.

Nếu gọi **next()** khi không còn phần tử tiếp theo, hoặc **previous()** khi không còn phần tử phía trước, phương thức tương ứng ném **NoSuchElementException**. Hãy kiểm tra **hasNext()** hoặc **hasPrevious()** trước khi di chuyển nếu chưa chắc vị trí hiện tại.

## 5. add(), set() và remove() đều phụ thuộc vào vị trí con trỏ

**ListIterator** còn cho phép chỉnh sửa danh sách tại vị trí đang duyệt. Các thao tác này có quy tắc riêng vì iterator phải giữ cho con trỏ nhất quán sau khi danh sách thay đổi.

### 5.1. add() chèn tại khoảng trống hiện tại

**add(element)** chèn phần tử mới ngay trước phần tử mà **next()** sẽ trả về tiếp theo, đồng thời nằm sau phần tử mà **previous()** sẽ trả về tiếp theo. Sau khi chèn, con trỏ di chuyển đến ngay sau phần tử vừa thêm.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("Lan");

System.out.println(names);                    // [An, Lan, Binh, Chi]
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.next());          // Binh
~~~

Trước khi chèn, con trỏ ở vị trí **1**, giữa **An** và **Binh**. Sau khi chèn **Lan**, con trỏ nằm sau **Lan** và trước **Binh**, nên **nextIndex()** bằng **2**.

Sau **add()**, không có phần tử nào được xem là phần tử vừa trả về bởi **next()** hoặc **previous()**. Vì vậy, không thể gọi **set()** hoặc **remove()** ngay sau **add()**; cần gọi **next()** hoặc **previous()** thành công trước.

### 5.2. set() thay thế phần tử vừa được lấy

**set(element)** thay thế phần tử được trả về gần nhất bởi **next()** hoặc **previous()**. Thao tác này không di chuyển con trỏ:

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.set("Anh");

System.out.println(names);                 // [Anh, Binh, Chi]
System.out.println(iterator.nextIndex()); // 1
~~~

Không thể gọi **set()** trước khi iterator trả về một phần tử bằng **next()** hoặc **previous()**. Sau **add()** hoặc **remove()**, trạng thái cho phép gọi **set()** cũng bị xóa cho đến khi có một lần di chuyển hợp lệ tiếp theo.

### 5.3. remove() xóa phần tử vừa được lấy

**remove()** xóa phần tử được trả về gần nhất bởi **next()** hoặc **previous()**. Iterator điều chỉnh con trỏ để tiếp tục duyệt mà không bỏ qua phần tử kế tiếp.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // An
iterator.next();       // Binh
iterator.remove();     // Xóa Binh

System.out.println(names);                // [An, Chi]
System.out.println(iterator.nextIndex()); // 1
System.out.println(iterator.next());      // Chi
~~~

Sau khi **remove()**, không thể gọi **remove()** lần nữa nếu chưa có một lần **next()** hoặc **previous()** mới. Gọi **remove()** trước lần di chuyển đầu tiên hoặc gọi lặp lại sẽ ném **IllegalStateException**. **set()** cũng không còn hợp lệ cho phần tử đã xóa.

### 5.4. Bảng tóm tắt trạng thái chỉnh sửa

| Thao tác vừa thực hiện | Phần tử hợp lệ cho set/remove? | Vị trí con trỏ |
|---|---|---|
| Vừa tạo iterator | Không | Theo index khởi tạo |
| **next()** thành công | Có, phần tử vừa trả về | Sau phần tử vừa lấy |
| **previous()** thành công | Có, phần tử vừa trả về | Trước phần tử vừa lấy |
| **add()** thành công | Không | Sau phần tử vừa chèn |
| **remove()** thành công | Không | Được điều chỉnh theo phần tử đã xóa |
| **set()** thành công | Vẫn là phần tử vừa được trả về | Không đổi |

Không phải mọi implementation của **ListIterator** đều hỗ trợ chỉnh sửa. Các thao tác **add()**, **set()** hoặc **remove()** có thể ném **UnsupportedOperationException** nếu danh sách không cho phép thao tác tương ứng. Ví dụ, iterator từ một danh sách chỉ đọc có thể không hỗ trợ chỉnh sửa.

### 5.5. Thay đổi danh sách từ bên ngoài iterator và duyệt đồng thời

Khi một **ListIterator** đang hoạt động, hãy dùng chính iterator đó để thêm, thay thế hoặc xóa phần tử nếu danh sách hỗ trợ các thao tác tương ứng. Thay đổi cấu trúc danh sách trực tiếp qua **list.add()** hoặc **list.remove()** trong lúc một iterator fail-fast đang duyệt có thể làm lần gọi tiếp theo ném **ConcurrentModificationException**. Cơ chế fail-fast là best-effort, không phải bảo đảm đồng bộ hóa.

**ListIterator** không tự thread-safe. Chia sẻ cùng một iterator có trạng thái cho nhiều thread mà không đồng bộ hóa có thể làm hỏng thứ tự thao tác và vị trí con trỏ. Mỗi thread có iterator riêng cũng không giải quyết việc các thread cùng sửa một danh sách không hỗ trợ truy cập đồng thời. Hãy dùng khóa ngoài, snapshot hoặc một collection concurrent theo đúng ngữ nghĩa mà ứng dụng cần.

Ví dụ, **CopyOnWriteArrayList** cung cấp iterator hai chiều đọc snapshot tại thời điểm tạo. Lượt duyệt không phản ánh các thay đổi sau thời điểm đó; các thao tác chỉnh sửa qua iterator như **add()**, **set()** và **remove()** không được hỗ trợ. Đây là chính sách của collection cụ thể, không phải đặc tính chung của mọi **ListIterator**.

## 6. Ví dụ duyệt ngược và chỉnh sửa ở cuối danh sách

Vị trí **size()** đặc biệt hữu ích khi cần đọc từ cuối lên đầu hoặc xử lý phần tử cuối cùng trước:

~~~java
List<String> tasks = new ArrayList<>(
        Arrays.asList("Phân tích", "Thiết kế", "Triển khai"));

ListIterator<String> iterator = tasks.listIterator(tasks.size());

while (iterator.hasPrevious()) {
    String task = iterator.previous();
    System.out.println(task);
}
~~~

Kết quả:

~~~text
Triển khai
Thiết kế
Phân tích
~~~

Nếu cần chèn một phần tử mới ở cuối danh sách, có thể dùng **listIterator(size())** rồi gọi **add()**:

~~~java
List<String> tasks = new ArrayList<>(Arrays.asList("Phân tích", "Thiết kế"));
ListIterator<String> end = tasks.listIterator(tasks.size());

end.add("Triển khai");

System.out.println(tasks);                  // [Phân tích, Thiết kế, Triển khai]
System.out.println(end.nextIndex());        // 3
System.out.println(end.hasNext());          // false
System.out.println(end.hasPrevious());      // true
~~~

Sau khi chèn, con trỏ nằm sau phần tử mới, tức vẫn ở vị trí cuối mới. **hasNext()** là **false** vì không có phần tử bên phải, còn **hasPrevious()** là **true** vì phần tử mới nằm ngay bên trái.

## 7. Các trường hợp biên cần kiểm tra

Khi triển khai hoặc sử dụng **ListIterator**, hãy kiểm tra các trường hợp sau:

- Danh sách rỗng: vị trí duy nhất là **0**, bằng **size()**. Cả **hasNext()** và **hasPrevious()** đều trả về **false**.
- Con trỏ ở đầu (**0**): **previousIndex()** là **-1**; gọi **previous()** ném **NoSuchElementException**.
- Con trỏ ở cuối (**size()**): **nextIndex()** bằng **size()**; gọi **next()** ném **NoSuchElementException**.
- Danh sách có một phần tử: từ đầu gọi **next()** một lần sẽ đến cuối; từ cuối gọi **previous()** một lần sẽ về đầu.
- Chỉ số khởi tạo âm hoặc lớn hơn **size()**: **listIterator(index)** ném **IndexOutOfBoundsException**.
- Gọi **remove()** hoặc **set()** khi chưa có lần **next()**/**previous()** hợp lệ: ném **IllegalStateException**.
- Danh sách không hỗ trợ chỉnh sửa: thao tác sửa có thể ném **UnsupportedOperationException**.

Ví dụ kiểm thử bằng JUnit 5:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ListIteratorPositionTest {
    @Test
    void positionAtSizeIsAfterTheLastElement() {
        List<String> values = Arrays.asList("An", "Binh", "Chi");
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals(3, iterator.nextIndex());
        assertEquals(2, iterator.previousIndex());
        assertFalse(iterator.hasNext());
        assertTrue(iterator.hasPrevious());
        assertEquals("Chi", iterator.previous());
    }

    @Test
    void emptyListHasOneCursorPosition() {
        ListIterator<String> iterator =
                Collections.<String>emptyList().listIterator(0);

        assertEquals(0, iterator.nextIndex());
        assertEquals(-1, iterator.previousIndex());
        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void addInsertsAtCursorAndMovesCursorAfterInsertedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("Lan");

        assertEquals(Arrays.asList("An", "Lan", "Binh"), values);
        assertEquals(2, iterator.nextIndex());
        assertEquals("Binh", iterator.next());
    }

    @Test
    void setReplacesLastReturnedElementWithoutMovingCursor() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("An", iterator.next());
        iterator.set("Anh");

        assertEquals(Arrays.asList("Anh", "Binh"), values);
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void removeAfterNextKeepsTheNextElementAvailable() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        iterator.next();
        iterator.remove();

        assertEquals(Arrays.asList("An", "Chi"), values);
        assertEquals(1, iterator.nextIndex());
        assertEquals("Chi", iterator.next());
    }

    @Test
    void invalidStartIndexIsRejected() {
        List<String> values = Arrays.asList("An", "Binh");

        assertThrows(IndexOutOfBoundsException.class,
                () -> values.listIterator(-1));
        assertThrows(IndexOutOfBoundsException.class,
                () -> values.listIterator(values.size() + 1));
    }

    @Test
    void setAndRemoveRequireARecentTraversalStep() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("Anh"));

        iterator.add("Lan");

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("Anh"));
    }

    @Test
    void unmodifiableListIteratorRejectsMutations() {
        List<String> values =
                Collections.unmodifiableList(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.set("Anh"));
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.add("Chi"));
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
~~~

## 8. Quy tắc ghi nhớ

1. **ListIterator** đặt con trỏ giữa các phần tử; nó không đặt con trỏ trực tiếp lên một phần tử.
2. Nếu con trỏ ở vị trí **k**, **nextIndex()** bằng **k** và **previousIndex()** bằng **k - 1**.
3. Vị trí cuối danh sách là **size()**, không phải **size() - 1**.
4. **listIterator(size())** bắt đầu ở cuối: không có phần tử tiếp theo, nhưng có thể có phần tử trước đó.
5. **next()** lấy phần tử bên phải con trỏ; **previous()** lấy phần tử bên trái con trỏ.
6. **add()** chèn tại khoảng trống và đưa con trỏ ra sau phần tử mới; **set()** và **remove()** tác động lên phần tử vừa được trả về bởi thao tác di chuyển gần nhất.

Hiểu con trỏ như một khoảng trống giúp giải thích thống nhất việc duyệt xuôi, duyệt ngược và chỉnh sửa danh sách. Khi **size()** được xem là vị trí hợp lệ sau phần tử cuối, các chỉ số và hành vi của **ListIterator** trở nên nhất quán ở cả hai đầu danh sách.
