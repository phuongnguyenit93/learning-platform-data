# Thao tác tùy chọn và hỗ trợ ListIterator của từng loại List

**ListIterator<E>** luôn cung cấp khả năng duyệt danh sách theo hai hướng bằng **next()** và **previous()**, nhưng không phải danh sách nào cũng cho phép chỉnh sửa thông qua iterator. Theo hợp đồng Java Collections Framework, **remove()**, **set()** và **add()** là các thao tác tùy chọn. Một implementation có thể hỗ trợ một số thao tác và từ chối những thao tác còn lại bằng **UnsupportedOperationException**.

Vì vậy, nhận được một **ListIterator** không có nghĩa là có quyền thay đổi danh sách. Khả năng chỉnh sửa phụ thuộc vào loại **List**, wrapper được dùng và chính sách của implementation. Bài học này so sánh các loại danh sách phổ biến, giải thích hợp đồng của từng thao tác và chỉ ra cách viết code cùng kiểm thử mà không giả định mọi iterator đều có thể sửa dữ liệu.

## 1. Duyệt hai chiều và chỉnh sửa là hai khả năng riêng

Một **ListIterator** cung cấp các thao tác duyệt:

- **hasNext()** và **next()** để đi về phía cuối danh sách.
- **hasPrevious()** và **previous()** để đi về phía đầu danh sách.
- **nextIndex()** và **previousIndex()** để quan sát chỉ số ở hai phía con trỏ.

Các thao tác chỉnh sửa là khả năng tùy chọn:

- **remove()** xóa phần tử được trả về gần nhất bởi **next()** hoặc **previous()**.
- **set(E element)** thay thế phần tử được trả về gần nhất.
- **add(E element)** chèn phần tử tại vị trí con trỏ.

Một danh sách chỉ đọc vẫn có thể cung cấp **ListIterator** đầy đủ để duyệt xuôi và ngược. Khi gọi thao tác chỉnh sửa không được hỗ trợ, iterator ném **UnsupportedOperationException**. Đây là một phần của hợp đồng, không phải dấu hiệu rằng iterator bị hỏng.

## 2. Quy tắc trạng thái của các thao tác tùy chọn

Trước khi so sánh từng loại **List**, cần hiểu các điều kiện gọi hợp lệ.

### 2.1. remove() chỉ xóa phần tử vừa được trả về

Sau một lần **next()** hoặc **previous()** thành công, iterator có thể cho phép xóa phần tử vừa trả về. Mỗi lần di chuyển thành công chỉ cho phép một lần **remove()** tương ứng. Gọi **remove()** trước lần di chuyển đầu tiên hoặc gọi lặp lại mà chưa di chuyển tiếp sẽ ném **IllegalStateException** nếu thao tác được hỗ trợ.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

iterator.next();   // An
iterator.next();   // Binh
iterator.remove(); // Xóa Binh

System.out.println(names); // [An, Chi]
~~~

Nếu implementation không hỗ trợ xóa, lời gọi **remove()** ném **UnsupportedOperationException**. Hãy phân biệt lỗi do trạng thái gọi không hợp lệ với lỗi do danh sách không hỗ trợ thao tác.

### 2.2. set() thay thế phần tử vừa được lấy

**set(element)** thay thế phần tử được trả về gần nhất bởi **next()** hoặc **previous()**. Nó không làm thay đổi kích thước danh sách và không di chuyển con trỏ.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // An
iterator.set("Anh");   // Thay An bằng Anh
iterator.set("Annie"); // Có thể set lại phần tử vừa lấy
~~~

Không được gọi **set()** nếu chưa có lần **next()** hoặc **previous()** thành công, hoặc nếu **add()** hay **remove()** đã được gọi sau lần di chuyển đó. Trong các trường hợp này, implementation hỗ trợ **set()** sẽ ném **IllegalStateException**. Gọi **set()** nhiều lần liên tiếp vẫn hợp lệ khi không có thao tác **add()** hoặc **remove()** xen giữa.

### 2.3. add() chèn tại vị trí con trỏ

**add(element)** chèn phần tử mới trước phần tử mà **next()** sẽ trả về tiếp theo và sau phần tử mà **previous()** sẽ trả về tiếp theo. Sau khi chèn, con trỏ nằm sau phần tử mới.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("Lan");

System.out.println(names);                // [An, Lan, Binh]
System.out.println(iterator.nextIndex()); // 2
System.out.println(iterator.next());      // Binh
~~~

Sau **add()**, không có phần tử nào được xem là phần tử vừa trả về để **set()** hoặc **remove()**. Cần gọi **next()** hoặc **previous()** thành công trước khi dùng hai thao tác đó.

## 3. Ma trận hỗ trợ của các loại List phổ biến

Bảng dưới đây mô tả hành vi điển hình của các implementation trong Java Collections Framework. Với wrapper hoặc kiểu tùy biến, hãy đọc hợp đồng của đúng kiểu đang dùng.

| Loại List | Duyệt hai chiều | add() qua ListIterator | set() qua ListIterator | remove() qua ListIterator |
|---|---|---|---|---|
| **ArrayList** | Có | Có | Có | Có |
| **LinkedList** | Có | Có | Có | Có |
| **Arrays.asList(...)** | Có | Không | Có | Không |
| **Collections.unmodifiableList(...)** | Có | Không | Không | Không |
| **List.of(...)** (Java 9+) | Có | Không | Không | Không |
| **CopyOnWriteArrayList** | Có | Không | Không | Không |
| **Collections.synchronizedList(...)** | Có | Theo danh sách nền | Theo danh sách nền | Theo danh sách nền |

“Không” nghĩa là thao tác chỉnh sửa tương ứng bị từ chối bằng **UnsupportedOperationException**. “Theo danh sách nền” nghĩa là wrapper đồng bộ hóa không tự biến một danh sách chỉ đọc thành danh sách có thể sửa; khả năng thao tác vẫn do danh sách được bọc quyết định.

### 3.1. ArrayList và LinkedList

**ArrayList** và **LinkedList** là các danh sách có thể thay đổi. Iterator của chúng hỗ trợ **add()**, **set()** và **remove()**.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // An
iterator.set("Anh");   // [Anh, Binh]
iterator.add("Chi");   // [Anh, Chi, Binh]
iterator.next();       // Binh
iterator.remove();     // [Anh, Chi]
~~~

Khả năng hỗ trợ giống nhau không có nghĩa chi phí giống nhau. Với **ArrayList**, đọc phần tử kế tiếp hoặc trước đó thường là O(1), nhưng chèn/xóa tại vị trí giữa có thể phải dịch chuyển nhiều phần tử, nên chi phí là O(n). Với **LinkedList**, di chuyển qua iterator và chèn/xóa tại vị trí con trỏ thường là O(1), vì iterator giữ tham chiếu đến nút hiện tại. Việc tìm vị trí ban đầu trong danh sách liên kết vẫn có thể tốn O(n).

### 3.2. Arrays.asList(): thay thế được nhưng không đổi kích thước

**Arrays.asList(array)** trả về một danh sách có kích thước cố định, được hỗ trợ bởi mảng ban đầu. Danh sách cho phép thay thế phần tử, vì vậy **ListIterator.set()** được hỗ trợ. Thêm hoặc xóa phần tử sẽ làm thay đổi kích thước, nên **add()** và **remove()** không được hỗ trợ.

~~~java
String[] backing = {"An", "Binh"};
List<String> names = Arrays.asList(backing);
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.set("Anh");

System.out.println(names);       // [Anh, Binh]
System.out.println(backing[0]);  // Anh

ListIterator<String> atEnd = names.listIterator(names.size());
atEnd.add("Chi"); // UnsupportedOperationException
~~~

Đây là một ví dụ quan trọng: một danh sách có thể cho phép **set()** nhưng từ chối **add()** và **remove()**. Không nên gom tất cả thao tác chỉnh sửa thành một khái niệm “có thể sửa” duy nhất.

### 3.3. Collections.unmodifiableList(): view không cho ghi

**Collections.unmodifiableList(list)** tạo một view không cho phép thay đổi danh sách thông qua view đó. **ListIterator** vẫn có thể duyệt hai chiều, nhưng các thao tác **add()**, **set()** và **remove()** qua iterator đều bị từ chối.

~~~java
List<String> backing = new ArrayList<>(Arrays.asList("An", "Binh"));
List<String> readOnly = Collections.unmodifiableList(backing);
ListIterator<String> iterator = readOnly.listIterator();

System.out.println(iterator.next()); // An
iterator.set("Anh");                 // UnsupportedOperationException
~~~

Đây là view không cho ghi, không phải snapshot bất biến độc lập. Nếu code khác vẫn giữ tham chiếu đến **backing** và sửa danh sách nền, thay đổi đó có thể được nhìn thấy qua **readOnly**. Muốn tạo bản sao độc lập, cần sao chép dữ liệu trước khi bọc; bản thân wrapper không sao chép danh sách.

### 3.4. List.of(): danh sách không thể sửa từ Java 9

**List.of(...)** được giới thiệu từ Java 9 và tạo danh sách không thể sửa. Các thao tác **add()**, **set()** và **remove()** qua **ListIterator** đều không được hỗ trợ.

~~~java
// Java 9+
List<String> names = List.of("An", "Binh");
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.set("Anh");                 // UnsupportedOperationException
~~~

Khác với **Arrays.asList()**, **List.of()** không cho phép phần tử null. Danh sách này thích hợp khi muốn công bố dữ liệu cố định mà không cho caller sửa qua API của danh sách.

### 3.5. CopyOnWriteArrayList: iterator đọc snapshot

**CopyOnWriteArrayList** được thiết kế cho tình huống đọc nhiều và ghi ít. Mỗi lần ghi tạo một bản sao mảng nền mới. Iterator và **ListIterator** đọc snapshot tại thời điểm iterator được tạo, nên không phản ánh những thay đổi xảy ra sau thời điểm đó.

Các iterator của **CopyOnWriteArrayList** không hỗ trợ **add()**, **set()** hoặc **remove()**. Chúng cũng không ném **ConcurrentModificationException** khi danh sách bị thay đổi sau khi iterator được tạo.

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

names.add("Chi"); // Thay đổi danh sách hiện tại

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Iterator cũ chỉ thấy An và Binh.
~~~

Nếu tạo một iterator mới sau khi thêm **Chi**, iterator mới sẽ thấy cả ba phần tử. Snapshot giúp lượt đọc ổn định, nhưng có chi phí sao chép khi ghi và không phù hợp với mọi workload.

### 3.6. Collections.synchronizedList(): hỗ trợ sửa theo danh sách nền

**Collections.synchronizedList(list)** cung cấp wrapper đồng bộ hóa các thao tác trên danh sách. Wrapper này giữ chính sách chỉnh sửa của danh sách nền: nếu danh sách nền hỗ trợ **add()**, **set()** và **remove()**, iterator tương ứng có thể thực hiện các thao tác đó; nếu danh sách nền không hỗ trợ, wrapper cũng không thêm khả năng này.

Tuy nhiên, việc gọi **listIterator()** không tự làm toàn bộ lượt duyệt trở thành một giao dịch đồng bộ. Tài liệu Java yêu cầu caller tự đồng bộ hóa trên chính danh sách được bọc trong suốt quá trình duyệt để tránh truy cập xen kẽ không được kiểm soát:

~~~java
List<String> synchronizedNames =
        Collections.synchronizedList(new ArrayList<>(Arrays.asList("An", "Binh")));

synchronized (synchronizedNames) {
    ListIterator<String> iterator = synchronizedNames.listIterator();
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
~~~

Nếu cần chỉnh sửa trong khối đồng bộ, hãy thực hiện các thao tác trên iterator trong cùng khối đó. Mọi thread truy cập danh sách cũng phải tuân theo cùng quy tắc khóa.

## 4. Không có phương thức chung để hỏi iterator có hỗ trợ chỉnh sửa hay không

Giao diện **ListIterator** không cung cấp các cờ như **supportsAdd()**, **supportsSet()** hay **supportsRemove()**. Vì vậy, caller không thể hỏi trước một cách tổng quát rằng thao tác nào sẽ thành công.

Không nên gọi thử thao tác chỉnh sửa rồi bắt **UnsupportedOperationException** để dò khả năng như một quy trình thông thường. Cách đó có thể làm thay đổi dữ liệu thật nếu thao tác được hỗ trợ, và khiến luồng xử lý khó hiểu. Thay vào đó:

1. Chọn kiểu danh sách có hợp đồng phù hợp với nhu cầu.
2. Đọc tài liệu của implementation hoặc wrapper cụ thể.
3. Nếu API của mình yêu cầu khả năng chỉnh sửa, mô tả rõ điều kiện đó trong hợp đồng đầu vào.
4. Nếu chỉ cần duyệt, nhận **Iterable<E>** hoặc **List<E>** ở mức trừu tượng phù hợp và không giả định iterator có thể sửa.

Ví dụ, nếu một thuật toán bắt buộc phải thay thế phần tử, hãy khai báo rõ yêu cầu đầu vào và xử lý trường hợp danh sách không hỗ trợ **set()** ở ranh giới API. Nếu thuật toán chỉ cần đọc tuần tự, không cần yêu cầu quyền sửa.

## 5. Xử lý thao tác tùy chọn trong API của ứng dụng

Giả sử một phương thức cần chuẩn hóa tên trong danh sách bằng cách thay thế từng phần tử:

~~~java
static void normalizeNames(List<String> names) {
    ListIterator<String> iterator = names.listIterator();
    while (iterator.hasNext()) {
        String name = iterator.next();
        iterator.set(name.trim());
    }
}
~~~

Phương thức này yêu cầu danh sách hỗ trợ **set()**. Nó hoạt động với **ArrayList**, **LinkedList** và danh sách từ **Arrays.asList()**, nhưng sẽ thất bại với **Collections.unmodifiableList()**, **List.of()** hoặc **CopyOnWriteArrayList**.

Nếu mục tiêu là trả về dữ liệu đã chuẩn hóa mà không sửa đầu vào, hãy tạo danh sách kết quả mới:

~~~java
static List<String> normalizedCopy(Iterable<String> source) {
    List<String> result = new ArrayList<>();
    for (String name : source) {
        result.add(name.trim());
    }
    return result;
}
~~~

Cách thứ hai chỉ cần khả năng duyệt của nguồn. Nó làm rõ quyền sở hữu dữ liệu: đầu vào được đọc, kết quả được tạo riêng. Nếu dữ liệu có thể chứa null, cần quy định chính sách xử lý null trước khi gọi **trim()**.

## 6. Kiểm thử khả năng của từng loại List

Kiểm thử nên xác minh cả thao tác được hỗ trợ và thao tác bị từ chối. Đừng chỉ kiểm tra một implementation rồi suy ra rằng tất cả **ListIterator** đều có cùng khả năng.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ListIteratorOptionalOperationsTest {
    @Test
    void arrayListSupportsAllOptionalMutations() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("An", iterator.next());
        iterator.set("Anh");
        iterator.add("Chi");
        assertEquals("Binh", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("Anh", "Chi"), values);
    }

    @Test
    void arraysAsListSupportsSetButNotAddOrRemove() {
        String[] backing = {"An", "Binh"};
        List<String> values = Arrays.asList(backing);

        ListIterator<String> setIterator = values.listIterator();
        setIterator.next();
        setIterator.set("Anh");
        assertEquals("Anh", backing[0]);

        ListIterator<String> addIterator = values.listIterator();
        assertThrows(UnsupportedOperationException.class,
                () -> addIterator.add("Chi"));

        ListIterator<String> removeIterator = values.listIterator();
        removeIterator.next();
        assertThrows(UnsupportedOperationException.class, removeIterator::remove);
    }

    @Test
    void unmodifiableListAllowsTraversalButRejectsMutations() {
        List<String> backing = new ArrayList<>(Arrays.asList("An", "Binh"));
        List<String> view = Collections.unmodifiableList(backing);
        ListIterator<String> iterator = view.listIterator();

        assertEquals("An", iterator.next());
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.set("Anh"));
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.add("Chi"));
        assertThrows(UnsupportedOperationException.class, iterator::remove);

        backing.add("Chi");
        assertEquals(3, view.size()); // View phản ánh thay đổi ở danh sách nền.
    }

    @Test
    void copyOnWriteIteratorReadsItsOriginalSnapshot() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        values.add("Chi");

        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
        assertEquals(3, values.size());
    }

    @Test
    void copyOnWriteListIteratorRejectsMutations() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

        ListIterator<String> setIterator = values.listIterator();
        setIterator.next();
        assertThrows(UnsupportedOperationException.class,
                () -> setIterator.set("Anh"));

        ListIterator<String> addIterator = values.listIterator();
        assertThrows(UnsupportedOperationException.class,
                () -> addIterator.add("Chi"));

        ListIterator<String> removeIterator = values.listIterator();
        removeIterator.next();
        assertThrows(UnsupportedOperationException.class, removeIterator::remove);
    }

    @Test
    void invalidRemoveStateIsDifferentFromUnsupportedMutation() {
        List<String> mutable = new ArrayList<>(Arrays.asList("An"));
        ListIterator<String> iterator = mutable.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }
}
~~~

Các test này dùng JUnit 5. Test cuối kiểm tra trạng thái gọi không hợp lệ trên một iterator có hỗ trợ **remove()**; nó khác với **UnsupportedOperationException** của iterator không hỗ trợ thao tác.

## 7. Cách chọn ListIterator theo yêu cầu

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Duyệt hai chiều và cần thêm, thay thế, xóa | **ArrayList** hoặc **LinkedList** có thể thay đổi |
| Duyệt hai chiều, chỉ cần thay thế phần tử, giữ kích thước cố định | Danh sách từ **Arrays.asList()** |
| Chỉ cho phép đọc qua một view | **Collections.unmodifiableList()** |
| Dữ liệu cố định, không cho null hoặc chỉnh sửa (Java 9+) | **List.of()** |
| Đọc snapshot ổn định trong tình huống nhiều lần đọc, ít lần ghi | **CopyOnWriteArrayList** |
| Cần wrapper đồng bộ hóa thao tác danh sách | **Collections.synchronizedList()**, kèm khóa ngoài khi duyệt |

Trước khi gọi một thao tác tùy chọn, hãy xác định chính sách của danh sách. Khả năng duyệt hai chiều không đồng nghĩa với khả năng sửa; mỗi thao tác **add()**, **set()** và **remove()** có thể được hỗ trợ riêng. Khi API mô tả đúng yêu cầu và kiểm thử đúng implementation, chương trình sẽ tránh phụ thuộc vào những khả năng mà kiểu danh sách thực tế không cung cấp.
