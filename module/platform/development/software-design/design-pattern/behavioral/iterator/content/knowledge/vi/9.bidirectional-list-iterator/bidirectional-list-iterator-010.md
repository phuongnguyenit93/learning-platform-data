# add(): chèn tại con trỏ và vị trí con trỏ sau khi chèn

## Mục tiêu bài học

**ListIterator<E>** mở rộng khả năng duyệt danh sách bằng cách hỗ trợ đi tới, đi lui và cập nhật phần tử. Phương thức **add(E element)** chèn phần tử mới tại vị trí con trỏ hiện tại. Để dùng đúng phương thức này, cần hiểu con trỏ nằm giữa hai phần tử, phần tử mới được đặt trước phần tử mà **next()** sẽ trả về, và con trỏ tiến qua phần tử vừa chèn.

Mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Trong Java, **ListIterator<E>** cung cấp thêm khả năng chỉnh sửa danh sách ngay tại vị trí đang duyệt. Phương thức **add()** đặc biệt hữu ích khi xây dựng danh sách kết quả, chèn phần tử trước phần tử kế tiếp hoặc cập nhật danh sách theo một quy tắc duyệt.

Sau bài này, bạn có thể:

- Mô tả vị trí con trỏ của ListIterator trước và sau khi gọi **add()**.
- Xác định phần tử mới được chèn trước phần tử nào.
- Dự đoán kết quả của các lần gọi **next()**, **previous()**, **nextIndex()** và **previousIndex()** sau khi chèn.
- Phân biệt **add()** với **set()** và **List.add(index, element)**.
- Nhận biết giới hạn của thao tác add và các ngoại lệ có thể xảy ra.
- Viết kiểm thử cho chèn ở đầu, giữa, cuối và chèn nhiều phần tử liên tiếp.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. ListIterator đặt con trỏ giữa các phần tử

Khác với cách nghĩ con trỏ trỏ trực tiếp vào một phần tử, **ListIterator** có một vị trí nằm giữa hai phần tử. Với danh sách:

~~~text
[A] [B] [C]
~~~

Có bốn vị trí con trỏ hợp lệ:

~~~text
 0       1       2       3
 |  A  |  B  |  C  |
~~~

Danh sách có n phần tử thì có n + 1 vị trí con trỏ. Vị trí 0 nằm trước phần tử đầu tiên; vị trí n nằm sau phần tử cuối cùng.

Hai phương thức chỉ số giúp quan sát vị trí này:

- **nextIndex()** trả về chỉ số của phần tử mà lần gọi **next()** tiếp theo sẽ trả về. Nếu không còn phần tử tiếp theo, nó trả về kích thước danh sách.
- **previousIndex()** trả về chỉ số của phần tử mà lần gọi **previous()** tiếp theo sẽ trả về. Nếu không còn phần tử trước, nó trả về -1.

Ví dụ:

~~~java
List<String> names = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = names.listIterator(1);

System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
~~~

Con trỏ ở vị trí 1, giữa A và B. Vì thế, **next()** sẽ trả về B và **previous()** sẽ trả về A.

Phương thức **listIterator(index)** cho phép tạo iterator bắt đầu tại vị trí chỉ định. Chỉ số phải nằm trong khoảng từ 0 đến **size()** tính cả hai đầu; nếu không, phương thức ném **IndexOutOfBoundsException**.

## 2. add() chèn trước phần tử kế tiếp

Hợp đồng của **ListIterator.add(E element)** quy định phần tử mới được chèn ngay trước phần tử mà **next()** sẽ trả về, nếu có, và sau phần tử mà **previous()** sẽ trả về, nếu có.

Hãy hình dung con trỏ là một khe chèn. Khi gọi **add()**, phần tử được đặt vào khe đó. Sau khi chèn, con trỏ nằm ngay sau phần tử mới.

Với danh sách ban đầu:

~~~text
[A] | [B] [C]
     ^
   cursor
~~~

Gọi:

~~~java
iterator.add("X");
~~~

Kết quả:

~~~text
[A] [X] | [B] [C]
          ^
        cursor
~~~

Danh sách trở thành [A, X, B, C]. Con trỏ đã tiến qua X, nên:

- **next()** tiếp theo trả về B, tức phần tử vốn nằm sau vị trí chèn.
- **previous()** tiếp theo trả về X, tức phần tử vừa được chèn.
- **nextIndex()** là 2.
- **previousIndex()** là 1.

Đây là quy tắc cốt lõi cần nhớ: **add() chèn tại con trỏ rồi đặt con trỏ ở phía sau phần tử vừa chèn**.

## 3. Ví dụ từng bước với next(), add() và previous()

Xét danh sách [A, B, C] và iterator bắt đầu ở vị trí 0:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

System.out.println(iterator.next()); // A
iterator.add("X");

System.out.println(values);              // [A, X, B, C]
System.out.println(iterator.next());     // B
System.out.println(iterator.previous()); // B
~~~

Diễn biến:

1. Ban đầu con trỏ ở trước A.
2. **next()** trả về A và đưa con trỏ vào giữa A và B.
3. **add("X")** chèn X giữa A và B, rồi đưa con trỏ tới giữa X và B.
4. **next()** trả về B vì B là phần tử kế tiếp sau con trỏ.
5. **previous()** trả về B vì ngay trước con trỏ lúc đó là B.

Nếu muốn quan sát trực tiếp phần tử vừa chèn bằng **previous()**, hãy gọi nó ngay sau add:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator(1);

iterator.add("X");

System.out.println(iterator.previous()); // X
System.out.println(iterator.next());     // X
System.out.println(iterator.next());     // B
~~~

Ngay sau khi chèn, con trỏ nằm sau X. Lần gọi **previous()** trả về X và đưa con trỏ về trước X; gọi **next()** sau đó lại trả về X.

## 4. Chèn ở đầu, giữa và cuối danh sách

Vị trí chèn được xác định bởi con trỏ tại thời điểm gọi **add()**, không phải bởi chỉ số phần tử cuối cùng được trả về.

| Vị trí con trỏ trước add() | Danh sách ban đầu | Danh sách sau add("X") | nextIndex() sau chèn |
|---|---|---|---:|
| Đầu danh sách | [A, B] | [X, A, B] | 1 |
| Giữa A và B | [A, B] | [A, X, B] | 2 |
| Cuối danh sách | [A, B] | [A, B, X] | 3 |

### Chèn ở đầu

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator();

iterator.add("X");

System.out.println(values);                   // [X, A, B]
System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
System.out.println(iterator.previous());      // X
~~~

Iterator bắt đầu ở vị trí 0. Phần tử X được chèn trước A. Sau khi chèn, con trỏ ở vị trí 1, ngay sau X.

### Chèn ở giữa

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator(1);

iterator.add("X");

System.out.println(values);                   // [A, X, B, C]
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.previous());      // X
~~~

Con trỏ ban đầu ở giữa A và B. X được chèn tại đó. Sau khi chèn, con trỏ ở giữa X và B.

### Chèn ở cuối

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator(values.size());

iterator.add("X");

System.out.println(values);                   // [A, B, X]
System.out.println(iterator.nextIndex());     // 3
System.out.println(iterator.previousIndex()); // 2
System.out.println(iterator.hasNext());       // false
System.out.println(iterator.previous());      // X
~~~

Khi con trỏ ở cuối danh sách, **next()** không còn phần tử để trả về. Gọi **add("X")** sẽ nối X vào cuối; con trỏ nằm sau X. Vì vậy, **hasNext()** trả về false và **previous()** trả về X.

## 5. Chèn nhiều phần tử liên tiếp

Sau mỗi lần **add()**, con trỏ nằm sau phần tử vừa chèn. Vì vậy, các lần chèn liên tiếp sẽ giữ nguyên thứ tự gọi.

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator(1);

iterator.add("X");
iterator.add("Y");

System.out.println(values);                   // [A, X, Y, B]
System.out.println(iterator.nextIndex());     // 3
System.out.println(iterator.previousIndex()); // 2
System.out.println(iterator.next());          // B
System.out.println(iterator.previous());      // B
System.out.println(iterator.previous());      // Y
~~~

Sau lần chèn X, con trỏ đứng sau X và trước B. Lần chèn Y tiếp theo diễn ra tại chính con trỏ đó, nên Y được đặt sau X và trước B. Con trỏ sau đó đứng sau Y.

Kết quả là [A, X, Y, B], không phải [A, Y, X, B]. Nếu cần chèn nhiều phần tử theo thứ tự ngược, hãy đảo thứ tự đầu vào hoặc điều chỉnh chiến lược duyệt một cách có chủ đích.

## 6. Phân biệt add() với set() và List.add(index, element)

Ba thao tác đều có thể làm thay đổi nội dung danh sách, nhưng ý nghĩa khác nhau:

| Thao tác | Tác dụng | Có làm tăng size? | Ảnh hưởng tới con trỏ ListIterator |
|---|---|---:|---|
| **ListIterator.add(e)** | Chèn phần tử tại vị trí con trỏ | Có | Con trỏ tiến qua phần tử mới |
| **ListIterator.set(e)** | Thay thế phần tử được next()/previous() trả về gần nhất | Không | Không thay đổi vị trí con trỏ |
| **List.add(index, e)** | Chèn tại chỉ số được truyền vào | Có | Iterator hiện có có thể bị vô hiệu theo quy tắc sửa đổi của list |

Ví dụ thay thế phần tử:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

iterator.next();      // A
iterator.set("X");    // Thay A bằng X

System.out.println(values); // [X, B, C]
~~~

Ví dụ chèn bằng chỉ số:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));

values.add(1, "X");

System.out.println(values); // [A, X, B, C]
~~~

Cách gọi **List.add(index, e)** không điều khiển trạng thái của một iterator cụ thể. Nếu đang có iterator khác trên cùng danh sách, việc sửa đổi cấu trúc từ bên ngoài iterator đó có thể khiến iterator fail-fast phát hiện thay đổi và ném **ConcurrentModificationException**.

Khi đang duyệt và muốn chèn theo vị trí hiện tại, hãy dùng **ListIterator.add()**. Khi đã biết chỉ số cụ thể và không cần điều khiển một lượt duyệt, **List.add(index, e)** có thể diễn đạt ý định rõ hơn.

## 7. Trạng thái remove() và set() sau khi add()

**ListIterator** có quy tắc trạng thái đối với các thao tác cập nhật. Sau khi gọi **add()**, không có phần tử nào vừa được trả về bởi **next()** hoặc **previous()** để thao tác **remove()** hay **set()** áp dụng. Vì vậy, gọi ngay hai phương thức này sẽ ném **IllegalStateException**.

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator();

iterator.next();  // A
iterator.add("X");

// Hai thao tác dưới đây đều không hợp lệ ngay sau add():
// iterator.remove();
// iterator.set("Y");
~~~

Muốn tiếp tục dùng **remove()** hoặc **set()**, hãy gọi **next()** hoặc **previous()** để xác định lại phần tử vừa trả về.

Ví dụ:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator();

iterator.next();       // A
iterator.add("X");     // [A, X, B], con trỏ sau X
String inserted = iterator.previous(); // X
iterator.set("Y");     // Thay X bằng Y

System.out.println(values); // [A, Y, B]
~~~

Sau **previous()**, X trở thành phần tử vừa được trả về. Vì vậy, **set("Y")** hợp lệ và thay X bằng Y mà không làm thay đổi kích thước danh sách.

## 8. Các giới hạn và ngoại lệ của add()

**ListIterator.add()** là thao tác tùy chọn. Không phải mọi danh sách đều cho phép chèn phần tử.

Ví dụ, các danh sách tạo bằng **List.of()** là bất biến:

~~~java
List<String> values = List.of("A", "B");
ListIterator<String> iterator = values.listIterator();

iterator.add("X"); // Ném UnsupportedOperationException
~~~

Nếu cần chèn, hãy dùng một danh sách có hỗ trợ sửa đổi như **ArrayList**:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator();

iterator.add("X");

System.out.println(values); // [X, A, B]
~~~

Các ngoại lệ có thể gặp:

| Ngoại lệ | Trường hợp |
|---|---|
| **UnsupportedOperationException** | Iterator hoặc danh sách không hỗ trợ thao tác chèn |
| **ClassCastException** | Kiểu phần tử không tương thích với giới hạn kiểu của danh sách, thường có thể xuất hiện khi dùng raw type |
| **NullPointerException** | Danh sách không cho phép null và phần tử được chèn là null |
| **IllegalArgumentException** | Một thuộc tính của phần tử khiến danh sách từ chối thêm |
| **ConcurrentModificationException** | Iterator phát hiện danh sách bị sửa đổi cấu trúc từ bên ngoài theo cơ chế fail-fast |

Không phải mọi implementation đều ném mọi ngoại lệ trong bảng. Hành vi phụ thuộc vào hợp đồng và chính sách của danh sách cụ thể.

### Lưu ý về ArrayList và danh sách không sửa đổi được

**ArrayList** hỗ trợ chèn bằng **ListIterator.add()**. Ngược lại, **List.of()** không hỗ trợ thay đổi kích thước. Một danh sách được bọc bằng **Collections.unmodifiableList()** cũng từ chối thao tác chèn qua iterator.

Ngoài ra, **Arrays.asList()** trả về danh sách có kích thước cố định: có thể dùng **set()** để thay thế phần tử, nhưng không thể chèn hoặc xóa phần tử. Vì vậy, cần phân biệt “có thể cập nhật giá trị” với “có thể thay đổi kích thước”.

## 9. Chèn khi đang duyệt và thay đổi collection từ bên ngoài

Khi iterator tự chèn bằng **add()**, iterator có thể cập nhật trạng thái nội bộ của mình để tiếp tục duyệt. Đây là một phần của hợp đồng thao tác được hỗ trợ.

Ngược lại, nếu một đoạn mã khác gọi **list.add()**, **list.remove()** hoặc thao tác làm thay đổi cấu trúc danh sách trong lúc iterator đang hoạt động, iterator có thể phát hiện thay đổi và ném **ConcurrentModificationException**.

Ví dụ không nên làm:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

while (iterator.hasNext()) {
    String value = iterator.next();

    if (value.equals("B")) {
        values.add("X"); // Sửa đổi từ bên ngoài iterator
    }
}
~~~

Nếu mục tiêu là chèn X sau khi gặp B, hãy sử dụng chính iterator:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

while (iterator.hasNext()) {
    String value = iterator.next();

    if (value.equals("B")) {
        iterator.add("X");
    }
}

System.out.println(values); // [A, B, X, C]
~~~

Sau khi **next()** trả về B, con trỏ nằm giữa B và C. **add("X")** chèn X tại vị trí đó, tức sau B và trước C. Iterator tiếp tục duyệt từ C; X không được trả về bởi lần **next()** kế tiếp vì con trỏ đã nằm sau X.

Fail-fast chỉ là cơ chế phát hiện best-effort, không phải khóa đồng bộ. **ListIterator** không tự làm danh sách an toàn khi nhiều luồng cùng sửa đổi. Nếu cần truy cập đồng thời, phải tuân theo chính sách đồng bộ và hợp đồng của collection đang dùng.

## 10. Kiểm thử vị trí chèn bằng JUnit 5

Kiểm thử nên xác nhận cả nội dung danh sách và vị trí con trỏ sau thao tác chèn. Chỉ kiểm tra danh sách có phần tử mới là chưa đủ, vì hành vi của **next()** và **previous()** sau chèn cũng là một phần quan trọng của hợp đồng.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorAddTest {

    @Test
    void addAtBeginningMovesCursorAfterInsertedElement() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        iterator.add("X");

        assertEquals(List.of("X", "A", "B"), values);
        assertEquals(1, iterator.nextIndex());
        assertEquals(0, iterator.previousIndex());
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("A", iterator.next());
    }

    @Test
    void addInMiddlePlacesElementBeforeNext() {
        List<String> values = new ArrayList<>(List.of("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");

        assertEquals(List.of("A", "X", "B", "C"), values);
        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void addAtEndAppendsAndPreviousReturnsInsertedElement() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        ListIterator<String> iterator = values.listIterator(values.size());

        iterator.add("X");

        assertEquals(List.of("A", "B", "X"), values);
        assertFalse(iterator.hasNext());
        assertEquals(3, iterator.nextIndex());
        assertEquals(2, iterator.previousIndex());
        assertEquals("X", iterator.previous());
    }

    @Test
    void consecutiveAddsPreserveCallOrder() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");
        iterator.add("Y");

        assertEquals(List.of("A", "X", "Y", "B"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void addInvalidatesRemoveAndSetUntilNextOrPrevious() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.add("X");

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class,
                () -> iterator.set("Y"));

        assertEquals("X", iterator.previous());
        iterator.set("Y");

        assertEquals(List.of("A", "Y", "B"), values);
    }

    @Test
    void immutableListDoesNotSupportAdd() {
        List<String> values = List.of("A", "B");
        ListIterator<String> iterator = values.listIterator();

        assertThrows(UnsupportedOperationException.class,
                () -> iterator.add("X"));
    }
}
~~~

Các kiểm thử bao phủ:

- Chèn ở đầu, giữa và cuối danh sách.
- Con trỏ tiến qua phần tử mới.
- **previous()** trả về phần tử vừa chèn khi được gọi ngay sau add.
- Chèn nhiều phần tử liên tiếp theo đúng thứ tự gọi.
- **remove()** và **set()** không hợp lệ ngay sau add.
- Danh sách bất biến từ chối thao tác chèn.

Nếu ứng dụng dùng một implementation List khác **ArrayList**, hãy kiểm thử theo đúng hợp đồng mà implementation đó cung cấp. Không nên giả định chi phí hoặc hành vi nội bộ giống nhau giữa mọi loại danh sách.

## 11. Checklist trước khi dùng ListIterator.add()

1. Con trỏ hiện tại đang ở trước phần tử nào?
2. Phần tử mới sẽ được chèn trước phần tử mà **next()** sẽ trả về hay ở cuối danh sách?
3. Sau khi chèn, con trỏ có nằm ngay sau phần tử mới không?
4. **nextIndex()** và **previousIndex()** có phản ánh vị trí mới không?
5. Lần gọi **next()** tiếp theo có trả về phần tử vốn nằm sau vị trí chèn không?
6. **previous()** ngay sau add có trả về phần tử vừa chèn không?
7. Danh sách có hỗ trợ thay đổi kích thước không?
8. Có đang gọi **remove()** hoặc **set()** ngay sau add mà chưa gọi next/previous không?
9. Có sửa đổi cấu trúc danh sách từ bên ngoài iterator trong lúc duyệt không?
10. Đã kiểm thử chèn ở đầu, giữa, cuối và chèn liên tiếp chưa?

## Tự đánh giá

1. **ListIterator** đặt con trỏ ở đâu so với các phần tử trong danh sách?
2. Khi gọi **add(e)**, phần tử mới được chèn trước phần tử nào?
3. Sau khi add thành công, con trỏ nằm ở phía nào của phần tử vừa chèn?
4. Ngay sau add, **next()** và **previous()** lần lượt trả về phần tử nào?
5. Nếu chèn liên tiếp X rồi Y tại cùng iterator, thứ tự của hai phần tử trong danh sách là gì?
6. Vì sao **add()** khác **set()**?
7. Vì sao gọi **remove()** hoặc **set()** ngay sau add có thể ném **IllegalStateException**?
8. Vì sao **List.of(...).listIterator().add(...)** ném **UnsupportedOperationException**?
9. Vì sao dùng **ListIterator.add()** phù hợp hơn gọi trực tiếp **list.add()** khi đang duyệt?

**Gợi ý trả lời:** Con trỏ ListIterator nằm giữa các phần tử; danh sách n phần tử có n + 1 vị trí con trỏ. **add(e)** chèn ngay trước phần tử mà next() sẽ trả về và sau phần tử mà previous() sẽ trả về. Sau khi chèn, con trỏ tiến qua phần tử mới; previous() ngay sau đó trả về phần tử vừa chèn, còn next() trả về phần tử vốn đứng sau vị trí chèn. Chèn liên tiếp X rồi Y tạo thứ tự X, Y. **set()** thay thế phần tử vừa được next/previous trả về, còn add() làm tăng kích thước. Sau add, chưa có phần tử nào vừa được trả về để remove/set thao tác, nên cần gọi next/previous trước. List.of() không hỗ trợ thay đổi kích thước. Dùng ListIterator.add() giữ thao tác chèn phối hợp với trạng thái duyệt, tránh sửa đổi cấu trúc từ bên ngoài iterator.
