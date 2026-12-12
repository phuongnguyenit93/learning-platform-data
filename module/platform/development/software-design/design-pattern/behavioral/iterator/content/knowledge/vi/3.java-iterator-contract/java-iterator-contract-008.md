# UnsupportedOperationException đối với thao tác không được hỗ trợ

Trong Java Collections Framework, một interface có thể mô tả nhiều thao tác nhưng không bắt buộc mọi implementation phải hỗ trợ tất cả thao tác đó. Những thao tác như thêm, xóa hoặc thay thế phần tử được gọi là **optional operations** (thao tác tùy chọn). Nếu một implementation không hỗ trợ một thao tác được gọi, nó có thể ném `UnsupportedOperationException` để thông báo rằng khả năng đó không thuộc hợp đồng của đối tượng.

Với mẫu Iterator, điểm này thể hiện rõ ở `Iterator.remove()`. Một iterator có thể chỉ cho phép đọc phần tử; iterator khác có thể cho phép xóa phần tử vừa trả về. Client phải dựa vào hợp đồng của iterator cụ thể thay vì giả định mọi iterator đều có thể sửa collection. Cùng nguyên tắc đó áp dụng cho `ListIterator.add()`, `ListIterator.set()` và các phương thức thay đổi dữ liệu của `Collection`.

## 1. Vì sao thao tác trong interface có thể không được hỗ trợ?

Một interface chung cần biểu diễn nhiều kiểu collection và nhiều nguồn dữ liệu. Nhưng các cấu trúc cụ thể có giới hạn khác nhau:

- Một `ArrayList` có thể thêm, xóa và thay thế phần tử.
- Một danh sách có kích thước cố định như `Arrays.asList(...)` cho phép thay thế phần tử bằng `set`, nhưng không hỗ trợ thay đổi kích thước bằng `add` hoặc `remove`.
- Một danh sách không cho sửa như `Collections.unmodifiableList(...)` cho phép đọc, nhưng chặn các thao tác sửa thông qua wrapper.
- Một iterator đọc dữ liệu từ nguồn chỉ đọc có thể không hỗ trợ xóa phần tử đã đọc.

Nếu buộc mọi implementation phải hỗ trợ mọi thao tác, một số implementation sẽ phải cung cấp hành vi giả, sao chép dữ liệu không cần thiết hoặc phá vỡ giới hạn của nguồn dữ liệu. Các thao tác tùy chọn cho phép abstraction chung phục vụ nhiều cấu trúc, trong khi từng implementation công bố khả năng thực tế của mình.

`UnsupportedOperationException` là ngoại lệ unchecked, kế thừa `RuntimeException`. Phương thức không cần khai báo `throws UnsupportedOperationException`, nhưng tài liệu API cần nói rõ thao tác có thể không được hỗ trợ và implementation phải tuân theo hợp đồng đó.

## 2. Hợp đồng của `Iterator.remove()`

`Iterator<E>` định nghĩa giao thức duyệt cơ bản gồm `hasNext()` và `next()`. Phương thức `remove()` là thao tác tùy chọn:

```java
public interface Iterator<E> {
    boolean hasNext();
    E next();
    default void remove() {
        throw new UnsupportedOperationException("remove");
    }
}
```

Đoạn mã trên minh họa phần hợp đồng liên quan đến `remove()`; interface thực tế còn có các phương thức khác như `forEachRemaining`. Default implementation của `remove()` ném `UnsupportedOperationException`, vì vậy một iterator chỉ cần đọc không phải tự viết thao tác xóa.

Khi iterator hỗ trợ `remove()`, thao tác này xóa phần tử cuối cùng được trả về bởi lần gọi `next()` gần nhất. Mỗi phần tử chỉ có thể bị xóa một lần qua iterator. Sau khi gọi `remove()`, client cần gọi `next()` để lấy phần tử khác trước khi gọi `remove()` lần nữa.

Ví dụ với `ArrayList`, iterator hỗ trợ xóa phần tử vừa đọc:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "")
);

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh]
```

Việc xóa được thực hiện thông qua chính iterator, nên implementation có thể cập nhật cursor và trạng thái nội bộ một cách nhất quán. Nếu thay bằng `names.remove(name)` trong lúc duyệt, iterator có thể phát hiện thay đổi cấu trúc bên ngoài và ném `ConcurrentModificationException`.

Một iterator chỉ đọc có thể từ chối thao tác đó:

```java
List<String> readOnlyNames = Collections.unmodifiableList(
    new ArrayList<>(Arrays.asList("An", "Binh"))
);

Iterator<String> iterator = readOnlyNames.iterator();
System.out.println(iterator.next());
iterator.remove(); // UnsupportedOperationException
```

Client có thể đọc phần tử bình thường. Ngoại lệ xuất hiện khi gọi thao tác xóa mà iterator không hỗ trợ.

## 3. Phân biệt thao tác không hỗ trợ và trạng thái gọi không hợp lệ

`UnsupportedOperationException` và `IllegalStateException` có ý nghĩa khác nhau:

- **`UnsupportedOperationException`:** implementation không cung cấp khả năng được yêu cầu. Ví dụ iterator chỉ đọc không hỗ trợ `remove()`.
- **`IllegalStateException`:** khả năng có tồn tại, nhưng trạng thái hiện tại không cho phép thực hiện thao tác. Ví dụ iterator của `ArrayList` hỗ trợ xóa, nhưng client gọi `remove()` trước khi gọi `next()`.

Với iterator hỗ trợ `remove()`, các quy tắc trạng thái quan trọng là:

1. Không thể gọi `remove()` trước lần `next()` đầu tiên.
2. Sau một lần `next()`, có thể gọi `remove()` để xóa phần tử vừa nhận.
3. Không thể gọi `remove()` hai lần liên tiếp nếu chưa gọi `next()` để lấy phần tử mới.
4. `hasNext()` không tự làm mất quyền xóa phần tử vừa được `next()` trả về.

```java
List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
Iterator<String> iterator = values.iterator();

iterator.remove(); // IllegalStateException: chưa gọi next()

String first = iterator.next();
iterator.remove(); // Hợp lệ: xóa phần tử "A"
iterator.remove(); // IllegalStateException: đã xóa phần tử đó
```

Ví dụ này minh họa trạng thái của một iterator có hỗ trợ xóa. Nếu iterator không hỗ trợ `remove()` thì thao tác bị từ chối theo hợp đồng khả năng, thường bằng `UnsupportedOperationException`. Client không nên dựa vào việc thử gọi phương thức để dò khả năng trong luồng nghiệp vụ thông thường; cần đọc tài liệu của implementation hoặc thiết kế API nêu rõ khả năng đó.

Các ngoại lệ thường gặp khác cũng biểu thị những tình huống riêng:

| Ngoại lệ | Ý nghĩa trong ngữ cảnh duyệt |
| --- | --- |
| `UnsupportedOperationException` | Thao tác không được implementation hỗ trợ |
| `IllegalStateException` | Thao tác được hỗ trợ nhưng trạng thái iterator hiện tại không hợp lệ |
| `NoSuchElementException` | Gọi `next()` khi không còn phần tử |
| `ConcurrentModificationException` | Iterator fail-fast phát hiện thay đổi cấu trúc ngoài cơ chế cập nhật được phép |
| `NullPointerException` | Đối số hoặc tham chiếu null bị cấm bởi hợp đồng của phương thức |

Việc phân biệt đúng ngoại lệ giúp tìm đúng nguyên nhân: thiếu khả năng, sai thứ tự gọi, đã hết dữ liệu hay có thay đổi cấu trúc ngoài dự kiến.

## 4. `ListIterator` cũng có các thao tác tùy chọn

`ListIterator<E>` mở rộng `Iterator<E>` cho danh sách. Ngoài duyệt tiến và lùi, interface này định nghĩa `add`, `set` và `remove`. Các thao tác cập nhật này cũng là optional operations; không phải mọi list iterator đều hỗ trợ chúng.

- `remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`.
- `set(element)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`.
- `add(element)` chèn phần tử tại vị trí con trỏ. Phần tử được thêm sẽ nằm trước phần tử mà `next()` trả về và sau phần tử mà `previous()` trả về.

Ví dụ với một `ArrayList`, cả ba thao tác đều được hỗ trợ:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

String first = iterator.next();
iterator.set(first.toUpperCase(Locale.ROOT)); // [AN, Binh]
iterator.add("Chi");                         // [AN, Chi, Binh]

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

`set()` chỉ hợp lệ sau khi `next()` hoặc `previous()` trả về phần tử và trước khi có thao tác `add()` hoặc `remove()` làm mất quyền cập nhật phần tử đó. Tương tự, `remove()` cần một phần tử hợp lệ vừa được trả về và chưa bị xóa hoặc vô hiệu hóa bởi thao tác khác.

Một danh sách không sửa được sẽ từ chối các thao tác này:

```java
List<String> fixed = Collections.unmodifiableList(
    new ArrayList<>(Arrays.asList("An", "Binh"))
);
ListIterator<String> iterator = fixed.listIterator();

String first = iterator.next();
iterator.set(first.toUpperCase(Locale.ROOT)); // UnsupportedOperationException
```

Client vẫn có thể gọi `hasNext`, `next`, `hasPrevious` và `previous` để đọc. Khả năng duyệt hai chiều không đồng nghĩa với khả năng sửa danh sách.

## 5. Những kiểu collection thường gặp và khả năng sửa

| Cách tạo collection | Thay thế phần tử | Thêm/xóa phần tử | Ý nghĩa |
| --- | --- | --- | --- |
| `new ArrayList<>(...)` | Có | Có | Danh sách có thể thay đổi kích thước và nội dung |
| `Arrays.asList(...)` | Có, qua `set` | Không | Danh sách có kích thước cố định, liên kết với mảng đầu vào |
| `Collections.unmodifiableList(list)` | Không qua wrapper | Không qua wrapper | View chỉ đọc của danh sách nền |
| `List.of(...)` | Không | Không | Danh sách không sửa được, có từ Java 9 |
| `List.copyOf(collection)` | Không | Không | Bản sao không sửa được, có từ Java 10 |

Hai trường hợp dễ nhầm:

**Danh sách kích thước cố định:** `Arrays.asList` cho phép thay thế giá trị tại vị trí hiện có, nhưng không thể tăng hoặc giảm số phần tử. Vì vậy `set()` hoạt động, còn `add()` và `remove()` ném `UnsupportedOperationException`.

**View không sửa được:** `Collections.unmodifiableList` chặn thao tác thay đổi thông qua view và iterator của view. Đây là wrapper trên danh sách nền, không phải bản sao độc lập. Nếu một đoạn mã khác còn giữ tham chiếu tới danh sách nền và sửa nó, view sẽ phản ánh các thay đổi đó khi đọc.

```java
List<String> backing = new ArrayList<>(Arrays.asList("An", "Binh"));
List<String> view = Collections.unmodifiableList(backing);

backing.add("Chi");
System.out.println(view); // [An, Binh, Chi]

view.remove("An"); // UnsupportedOperationException
```

Nếu cần một bản sao không sửa được và không phản ánh thay đổi về sau của collection nguồn, có thể dùng `List.copyOf` trên Java 10 trở lên. Lựa chọn loại collection phải xuất phát từ yêu cầu về khả năng cập nhật, quyền sở hữu dữ liệu và tính nhất quán.

## 6. Tự thiết kế iterator chỉ đọc

Khi một aggregate chỉ cho phép đọc, hãy thể hiện giới hạn đó trong iterator. Ví dụ sau sao chép dữ liệu đầu vào và trả về iterator không hỗ trợ xóa:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class ReadOnlyShelf<E> implements Iterable<E> {
    private final List<E> items;

    public ReadOnlyShelf(Collection<? extends E> source) {
        Objects.requireNonNull(source, "source");
        this.items = new ArrayList<>(source);
    }

    @Override
    public Iterator<E> iterator() {
        Iterator<E> delegate = items.iterator();
        return new Iterator<E>() {
            @Override
            public boolean hasNext() {
                return delegate.hasNext();
            }

            @Override
            public E next() {
                return delegate.next();
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException(
                    "ReadOnlyShelf không hỗ trợ xóa phần tử"
                );
            }
        };
    }
}
```

Lớp bọc iterator bên trong và chỉ chuyển tiếp hai thao tác đọc. `remove()` được ghi đè để công bố rõ giới hạn của API. Cách làm này cũng hữu ích khi muốn bổ sung logging, kiểm tra quyền hoặc đo lường mà không để lộ iterator có khả năng sửa dữ liệu.

Client có thể duyệt bình thường:

```java
ReadOnlyShelf<String> shelf = new ReadOnlyShelf<>(
    Arrays.asList("An", "Binh", "Chi")
);

for (String name : shelf) {
    System.out.println(name);
}
```

Nếu client cần xóa dữ liệu, nó phải gọi một API riêng được aggregate công bố, với các quy tắc nghiệp vụ và quyền truy cập tương ứng. Không nên cho phép sửa thông qua iterator chỉ vì interface có sẵn phương thức `remove()`.

## 7. Cách xử lý khi gặp `UnsupportedOperationException`

Khi ngoại lệ xuất hiện, hãy xác định thao tác và implementation cụ thể:

1. Tìm chính xác lời gọi gây ngoại lệ: `Iterator.remove`, `ListIterator.set`, `Collection.add`, `removeIf` hay một thao tác khác.
2. Xác định đối tượng thực tế đang được duyệt hoặc sửa. Kiểu khai báo có thể là `List`, nhưng đối tượng thực tế có thể là `Arrays$ArrayList`, wrapper không sửa được hoặc collection tùy chỉnh.
3. Đọc hợp đồng của implementation để biết thao tác đó có được hỗ trợ hay không.
4. Chọn cách xử lý đúng với yêu cầu: chỉ đọc, tạo collection có thể sửa, thay đổi qua API được hỗ trợ, hoặc xây dựng collection mới rồi thay thế dữ liệu cũ.
5. Bổ sung kiểm thử để hành vi không phụ thuộc vào giả định về kiểu collection.

Không nên bắt `UnsupportedOperationException` rồi bỏ qua nếu thao tác sửa là bắt buộc. Cách đó có thể làm chương trình tiếp tục với dữ liệu chưa được cập nhật và tạo ra kết quả sai khó phát hiện. Chỉ bắt ngoại lệ khi ứng dụng có một phương án dự phòng được xác định rõ và việc bỏ qua thao tác là hợp lệ theo nghiệp vụ.

Ví dụ, nếu cần xóa các phần tử rỗng nhưng nguồn có thể không sửa được, tạo danh sách kết quả mới là một lựa chọn:

```java
List<String> filtered = new ArrayList<>();
for (String name : source) {
    if (!name.isEmpty()) {
        filtered.add(name);
    }
}
```

Nếu nghiệp vụ yêu cầu cập nhật chính collection ban đầu, cần nhận một collection có thể sửa hoặc gọi phương thức cập nhật được chủ sở hữu dữ liệu cung cấp. Sao chép sang danh sách mới chỉ thay đổi bản sao, không tự cập nhật nguồn ban đầu.

## 8. Kiểm thử hợp đồng thao tác tùy chọn

Kiểm thử nên xác nhận cả thao tác được hỗ trợ và thao tác bị từ chối. JUnit 5 cung cấp `assertThrows` để kiểm tra ngoại lệ:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class OptionalIteratorOperationTest {
    @Test
    void arrayListIteratorCanRemoveLastReturnedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B"), values);
    }

    @Test
    void readOnlyIteratorRejectsRemove() {
        ReadOnlyShelf<String> shelf = new ReadOnlyShelf<>(
            Arrays.asList("A", "B")
        );
        Iterator<String> iterator = shelf.iterator();

        assertEquals("A", iterator.next());
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void supportedRemoveRejectsInvalidState() {
        Iterator<String> iterator = new ArrayList<>(
            Arrays.asList("A", "B")
        ).iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals("A", iterator.next());
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void fixedSizeListAllowsSetButRejectsAdd() {
        List<String> values = Arrays.asList("A", "B");
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.set("X");
        assertEquals("X", values.get(0));
        assertThrows(UnsupportedOperationException.class,
            () -> values.add("C"));
    }

    @Test
    void unmodifiableListRejectsIteratorRemove() {
        List<String> values = Collections.unmodifiableList(
            new ArrayList<>(Arrays.asList("A", "B"))
        );
        Iterator<String> iterator = values.iterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
```

Các kiểm thử này phân biệt ba kết quả quan trọng: thao tác xóa thành công với iterator có hỗ trợ; `UnsupportedOperationException` khi khả năng không được cung cấp; và `IllegalStateException` khi iterator hỗ trợ xóa nhưng client gọi sai trạng thái. Kiểm thử trên danh sách kích thước cố định cũng cho thấy một implementation có thể hỗ trợ một số thao tác cập nhật nhưng từ chối những thao tác khác.

## 9. Danh sách kiểm tra khi thiết kế API

Trước khi công bố một iterator hoặc collection, hãy trả lời các câu hỏi sau:

- `remove()` có được hỗ trợ không? Nếu có, phần tử nào được xóa và trạng thái gọi hợp lệ là gì?
- Với `ListIterator`, `add()` và `set()` có được hỗ trợ không?
- Collection là có thể thay đổi, có kích thước cố định hay không sửa được?
- Nếu trả về một view, thay đổi trên collection nền có được phản ánh không?
- Thao tác không được hỗ trợ sẽ ném `UnsupportedOperationException` ở thời điểm nào?
- Tài liệu API và kiểm thử có thể hiện rõ khả năng của implementation không?
- Client có một cách khác để thực hiện nghiệp vụ khi thao tác không được hỗ trợ không?

Hãy công bố khả năng một cách nhất quán. Nếu một lớp chỉ đọc, iterator của nó không nên bất ngờ cho phép xóa. Nếu một lớp cho phép cập nhật qua iterator, các quy tắc trạng thái phải được thực hiện đúng và có kiểm thử. Điều này giúp client sử dụng abstraction theo hợp đồng thay vì phụ thuộc vào chi tiết cài đặt.

## Kết luận

`UnsupportedOperationException` biểu thị một thao tác không thuộc khả năng mà implementation cung cấp. Trong hợp đồng Iterator, `remove()` là thao tác tùy chọn; `ListIterator` cũng có thể không hỗ trợ `add()` hoặc `set()`. Phân biệt ngoại lệ này với `IllegalStateException`, `NoSuchElementException` và `ConcurrentModificationException` giúp xác định đúng nguyên nhân. Khi thiết kế và sử dụng iterator, cần công bố rõ thao tác nào được hỗ trợ, kiểm thử cả trường hợp thành công lẫn bị từ chối, và chọn phương án cập nhật dữ liệu phù hợp với hợp đồng của collection.
