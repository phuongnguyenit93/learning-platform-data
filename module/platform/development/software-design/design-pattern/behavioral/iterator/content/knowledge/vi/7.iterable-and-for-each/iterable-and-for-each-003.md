# Liên hệ giữa for-each trên Iterable và giao thức Iterator

Vòng lặp `for-each` của Java là cú pháp giúp duyệt phần tử mà không phải tự viết `hasNext()` và `next()`. Khi biểu thức sau dấu `:` là một đối tượng triển khai `Iterable<T>`, trình biên dịch chuyển vòng lặp này thành thao tác lấy `Iterator<T>` rồi gọi `hasNext()` và `next()` theo thứ tự. Vì vậy, `Iterable` là điểm vào để bắt đầu một lượt duyệt, còn `Iterator` là giao thức điều khiển từng bước của lượt duyệt đó.

Hiểu mối liên hệ này giúp ta đọc được cách `for-each` hoạt động, tự thiết kế collection có thể dùng trong cú pháp quen thuộc, và nhận biết những giới hạn của vòng lặp như việc sửa collection trong khi duyệt, trạng thái cursor, nguồn dữ liệu một lần và sự khác biệt giữa mảng với `Iterable`.

## 1. Hai abstraction đảm nhiệm hai vai trò

`Iterable<T>` biểu thị rằng một đối tượng có thể cung cấp một iterator:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
}
```

Đây là phần cốt lõi của interface; trong Java hiện đại, `Iterable` còn có các phương thức mặc định như `forEach` và `spliterator`.

`Iterator<T>` biểu thị một lượt duyệt đang diễn ra. Các phương thức cơ bản gồm:

- `hasNext()` cho biết còn phần tử để đọc hay không.
- `next()` trả về phần tử kế tiếp và tiến trạng thái duyệt.
- `remove()` là thao tác tùy chọn để xóa phần tử vừa được trả về gần nhất.

Hai interface giải quyết hai câu hỏi khác nhau:

| Abstraction | Câu hỏi | Trạng thái thường được giữ |
| --- | --- | --- |
| `Iterable<T>` | Có thể bắt đầu một lượt duyệt bằng cách nào? | Nguồn dữ liệu hoặc collection |
| `Iterator<T>` | Trong lượt duyệt này, phần tử kế tiếp là gì? | Cursor, nút hiện tại hoặc trạng thái đọc |

Một collection thường triển khai `Iterable<T>` và tạo một iterator mới mỗi khi gọi `iterator()`. Iterator đó giữ cursor riêng. Vì vậy, hai lượt duyệt trên cùng collection có thể tiến độc lập:

```java
List<String> names = List.of("An", "Binh", "Chi");

Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Binh
System.out.println(second.next()); // An
```

`first` đã đọc hai phần tử, trong khi `second` vẫn ở đầu. Trạng thái cursor nằm trong từng iterator, không nằm chung trong collection.

## 2. Trình biên dịch chuyển for-each trên Iterable như thế nào?

Với một biểu thức có kiểu `Iterable`, vòng lặp:

```java
for (String name : names) {
    System.out.println(name);
}
```

có thể hiểu tương đương về mặt ý nghĩa với đoạn mã sử dụng iterator tường minh:

```java
for (Iterator<String> iterator = names.iterator(); iterator.hasNext();) {
    String name = iterator.next();
    System.out.println(name);
}
```

Đây là cách diễn giải để học và đọc mã; mã do trình biên dịch sinh ra có thể dùng tên biến tổng hợp và chi tiết kiểu khác, nhưng hành vi cốt lõi là gọi `iterator()` một lần khi bắt đầu vòng lặp, sau đó kiểm tra `hasNext()` và lấy phần tử bằng `next()`.

Mỗi vòng lặp `for-each` trên một `Iterable` tạo lượt duyệt bằng lời gọi `iterator()` của biểu thức nguồn. Nếu gọi lại một vòng lặp khác trên cùng đối tượng, Java sẽ gọi `iterator()` lần nữa. Việc lượt duyệt mới có độc lập và bắt đầu lại từ đầu hay không phụ thuộc hợp đồng của chính `Iterable`.

### Luồng gọi của for-each

```mermaid
sequenceDiagram
    participant Client as for-each
    participant Source as Iterable
    participant Cursor as Iterator
    Client->>Source: iterator()
    Source-->>Client: Iterator
    loop Khi hasNext() là true
        Client->>Cursor: hasNext()
        Cursor-->>Client: true
        Client->>Cursor: next()
        Cursor-->>Client: phần tử kế tiếp
        Client->>Client: thực thi thân vòng lặp
    end
```

Điều này giải thích vì sao một đối tượng chỉ triển khai `Iterator<T>` không thể được đặt trực tiếp sau dấu `:` của `for-each`: cú pháp này cần một `Iterable<T>` (hoặc một mảng), tức cần cách lấy iterator hoặc cách truy cập mảng.

## 3. for-each trên mảng khác for-each trên Iterable

Java hỗ trợ `for-each` cho cả mảng và `Iterable`, nhưng cách duyệt bên dưới khác nhau.

Với mảng:

```java
String[] names = {"An", "Binh", "Chi"};
for (String name : names) {
    System.out.println(name);
}
```

Trình biên dịch sử dụng một biến chỉ số và truy cập từng vị trí của mảng. Không có lời gọi `iterator()` và mảng không cần triển khai `Iterable`.

Với `Iterable`:

```java
List<String> names = List.of("An", "Binh", "Chi");
for (String name : names) {
    System.out.println(name);
}
```

Trình biên dịch sử dụng giao thức `Iterator`. Collection có quyền quyết định cách lấy phần tử tiếp theo, ví dụ đọc từ mảng nội bộ, đi theo nút liên kết, duyệt cây hoặc lấy dữ liệu theo từng trang.

| Đặc điểm | Mảng | `Iterable<T>` |
| --- | --- | --- |
| Cơ chế duyệt | Chỉ số mảng | `iterator()`, `hasNext()`, `next()` |
| Cần triển khai interface | Không | Có |
| Có thể tùy chỉnh trạng thái duyệt | Không qua cú pháp mảng; thứ tự theo chỉ số | Có thể cung cấp iterator tùy chỉnh |
| Phần tử | Theo các ô của mảng | Theo hợp đồng của nguồn dữ liệu |
| `null` | Một ô có thể chứa `null` | Iterator cũng có thể trả về `null` nếu nguồn cho phép |

Mảng nguyên thủy cũng dùng được với `for-each`:

```java
int[] scores = {8, 9, 10};
for (int score : scores) {
    System.out.println(score);
}
```

Không thể chuyển mảng nguyên thủy như `int[]` thành `Iterable<Integer>` chỉ bằng cách ép kiểu. Nếu cần dùng API nhận `Iterable<Integer>`, phải chuyển đổi hoặc bọc nguồn dữ liệu theo cách phù hợp.

## 4. Tự cài đặt Iterable để dùng for-each

Ví dụ `Shelf<E>` dưới đây giữ các phần tử trong một `ArrayList<E>`. Lớp triển khai `Iterable<E>` và trả về iterator của danh sách nội bộ:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class Shelf<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();

    public void add(E item) {
        items.add(Objects.requireNonNull(item, "item"));
    }

    public int size() {
        return items.size();
    }

    @Override
    public Iterator<E> iterator() {
        return items.iterator();
    }
}
```

Vì `Shelf<E>` triển khai `Iterable<E>`, client có thể dùng cả `for-each` lẫn iterator tường minh:

```java
Shelf<String> shelf = new Shelf<>();
shelf.add("Clean Code");
shelf.add("Effective Java");
shelf.add("Refactoring");

// Cách ngắn gọn: for-each
for (String title : shelf) {
    System.out.println(title);
}

// Cách tường minh: lấy iterator
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    System.out.println(title);
}
```

Client chỉ phụ thuộc vào hợp đồng `Iterable<E>`. Nếu sau này `Shelf` đổi cách lưu trữ từ `ArrayList` sang một cấu trúc cây, client vẫn có thể giữ nguyên vòng lặp miễn là iterator mới tuân thủ cùng hợp đồng về thứ tự và hành vi.

Ví dụ trên không cho phép `null` vì `add()` dùng `Objects.requireNonNull`. Nếu muốn hỗ trợ `null`, bỏ kiểm tra đó và bảo đảm iterator phân biệt phần tử `null` với trạng thái hết dữ liệu bằng cursor hoặc cơ chế nội bộ khác.

## 5. for-each và vòng lặp Iterator tường minh

`for-each` phù hợp khi cần xử lý lần lượt mọi phần tử và không cần điều khiển cursor trực tiếp. Vòng lặp iterator tường minh phù hợp khi cần thao tác với iterator hoặc muốn xóa phần tử hiện tại qua `Iterator.remove()`.

Ví dụ xóa các tiêu đề rỗng bằng iterator:

```java
List<String> titles = new ArrayList<>(
    Arrays.asList("Clean Code", "", "Effective Java", "")
);

Iterator<String> iterator = titles.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    if (title.isEmpty()) {
        iterator.remove();
    }
}
```

Không thể gọi `iterator.remove()` trực tiếp từ vòng lặp `for-each`, vì biến iterator do trình biên dịch tạo ra không được đưa ra cho thân vòng lặp. Nếu cần xóa, dùng iterator tường minh hoặc API phù hợp như `removeIf`:

```java
titles.removeIf(String::isEmpty);
```

`removeIf` mô tả điều kiện xóa và để collection thực hiện thao tác. Khả năng hỗ trợ vẫn phụ thuộc collection; một collection không sửa được có thể ném `UnsupportedOperationException`.

## 6. break, continue và return trong for-each

Các câu lệnh điều khiển vòng lặp vẫn hoạt động như với vòng `for` thông thường:

- `break` kết thúc vòng lặp hiện tại.
- `continue` bỏ qua phần còn lại của thân vòng lặp hiện tại và chuyển tới lần kiểm tra phần tử tiếp theo.
- `return` kết thúc phương thức chứa vòng lặp.

```java
for (String title : shelf) {
    if (title.isBlank()) {
        continue;
    }
    if (title.equals("Effective Java")) {
        break;
    }
    process(title);
}
```

Khi vòng lặp dùng `Iterable`, `break` làm dừng việc gọi `hasNext()` và `next()` trong lượt duyệt đó. Nó không tự gọi một phương thức đóng tài nguyên trên iterator. Nếu nguồn dữ liệu giữ file, socket hoặc cursor cơ sở dữ liệu, cần một API quản lý vòng đời tài nguyên rõ ràng; cú pháp `for-each` không tự động đóng mọi iterator.

Với vòng lặp lồng nhau, `break` không nhãn chỉ thoát vòng lặp gần nhất. Có thể dùng nhãn khi cần thoát nhiều tầng, nhưng nên cân nhắc tách logic thành phương thức riêng để luồng điều khiển dễ đọc.

## 7. Tái sử dụng Iterable và trạng thái một lần

Với collection thông thường như `ArrayList`, mỗi lần gọi `iterator()` tạo một iterator mới bắt đầu ở đầu collection. Vì vậy có thể duyệt lại:

```java
List<String> names = List.of("An", "Binh");

for (String name : names) {
    System.out.println(name);
}

for (String name : names) {
    System.out.println(name);
}
```

Tuy nhiên, interface `Iterable` chỉ yêu cầu cung cấp iterator; nó không bảo đảm mọi implementation đều tạo lượt duyệt mới độc lập. Một nguồn dữ liệu một lần (one-shot source) có thể chỉ cho phép tiêu thụ một lần, chẳng hạn một wrapper quanh kết nối hoặc cursor bên ngoài. Với loại nguồn này, gọi `iterator()` lần thứ hai có thể bị từ chối hoặc tiếp tục từ trạng thái hiện tại tùy hợp đồng do lớp công bố.

Do đó, khi thiết kế `Iterable` tùy chỉnh, hãy ghi rõ:

- Mỗi lần gọi `iterator()` có tạo cursor mới không?
- Nguồn có thể duyệt lại nhiều lần không?
- Iterator có chia sẻ trạng thái với nguồn hoặc iterator khác không?
- Lượt duyệt có tiêu thụ dữ liệu hoặc tài nguyên bên ngoài không?

`Stream<T>` của Java là ví dụ hữu ích để phân biệt: stream không triển khai `Iterable`, thường chỉ được tiêu thụ một lần, và được thiết kế cho pipeline xử lý. Có thể lấy `Iterator` bằng `stream.iterator()`, nhưng sau khi stream đã được tiêu thụ thì không thể tái sử dụng stream đó như một collection.

## 8. Thay đổi collection trong lúc for-each

Vì `for-each` trên `Iterable` sử dụng iterator, các quy tắc thay đổi collection cũng chính là quy tắc của iterator mà nguồn cung cấp. Với `ArrayList`, thêm hoặc xóa trực tiếp trên danh sách trong lúc duyệt thường khiến iterator fail-fast ném `ConcurrentModificationException` ở một thao tác iterator tiếp theo.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
for (String name : names) {
    if (name.equals("Binh")) {
        names.remove(name); // Có thể gây ConcurrentModificationException
    }
}
```

Nếu cần xóa trong lúc duyệt, hãy dùng `Iterator.remove()` khi iterator hỗ trợ hoặc `removeIf()` khi phù hợp. Nếu cần thay đổi cấu trúc đồng thời từ nhiều luồng, phải tuân theo hợp đồng của collection: fail-fast không phải đồng bộ; collection đồng thời có thể cung cấp snapshot hoặc iterator weakly consistent.

Không phải mọi thay đổi đều có cùng hành vi. Thay thế giá trị tại vị trí có sẵn bằng `List.set()` không được xem là thay đổi cấu trúc của `ArrayList`, nhưng iterator có thể quan sát giá trị mới nếu vị trí đó chưa được đọc. Đừng suy rộng hành vi này sang mọi `Iterable`; hãy đọc hợp đồng của nguồn dữ liệu cụ thể.

## 9. Iterable.forEach và Stream khác gì for-each?

`Iterable` có phương thức mặc định `forEach(Consumer<? super T>)`. Cách cài đặt mặc định duyệt các phần tử và gọi callback cho từng phần tử. Một implementation có thể ghi đè phương thức này, vì vậy hành vi thực tế còn phụ thuộc lớp cụ thể.

```java
shelf.forEach(title -> System.out.println(title));
```

So sánh:

| Cách duyệt | Cơ chế | Khi nên dùng |
| --- | --- | --- |
| `for (T item : iterable)` | Trình biên dịch dùng `iterator()` và giao thức `Iterator` | Xử lý tuần tự, có `break`, `continue`, `return` |
| `iterable.forEach(action)` | Gọi callback cho từng phần tử; mặc định có thể dùng iterator | Hành động đơn giản, muốn truyền method reference hoặc lambda |
| `iterable.stream()` | Xây dựng pipeline xử lý trên nguồn dữ liệu | Lọc, biến đổi, tổng hợp hoặc xử lý song song khi phù hợp |

Stream không chỉ là một cú pháp khác của `for-each`. Các thao tác trung gian như `filter` và `map` thường lazy; thao tác kết thúc như `count`, `collect` hoặc `findFirst` mới kích hoạt pipeline. Stream cũng có quy tắc tiêu thụ một lần.

## 10. Kiểm thử mối liên hệ giữa Iterable và Iterator

Kiểm thử nên xác nhận `for-each` duyệt đúng thứ tự, gọi `iterator()` để bắt đầu lượt duyệt và phản ánh hợp đồng của iterator. Với `Shelf<E>` ở trên, có thể dùng JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IterableForEachTest {
    @Test
    void forEachVisitsItemsInIteratorOrder() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("An");
        shelf.add("Binh");
        shelf.add("Chi");
        List<String> visited = new ArrayList<>();

        for (String item : shelf) {
            visited.add(item);
        }

        assertEquals(List.of("An", "Binh", "Chi"), visited);
    }

    @Test
    void eachForEachLoopRequestsAnIterator() {
        CountingIterable source = new CountingIterable();

        for (int value : source) {
            assertTrue(value > 0);
        }
        for (int value : source) {
            assertTrue(value > 0);
        }

        assertEquals(2, source.iteratorCalls);
    }

    private static final class CountingIterable implements Iterable<Integer> {
        private int iteratorCalls;

        @Override
        public Iterator<Integer> iterator() {
            iteratorCalls++;
            return List.of(1, 2).iterator();
        }
    }
}
```

Kiểm thử thứ hai chứng minh mỗi lần bắt đầu vòng `for-each` trên biểu thức `Iterable` đều gọi `iterator()`. Những kiểm thử bổ sung nên bao gồm collection rỗng, một phần tử, phần tử `null` nếu được phép, thứ tự duyệt, iterator độc lập, `next()` sau khi hết và thay đổi collection trong lúc duyệt.

## 11. Lỗi thường gặp

- Cho rằng `for-each` hoạt động với mọi đối tượng có `hasNext()` và `next()`. Thực tế, biểu thức nguồn phải là mảng hoặc `Iterable`.
- Cho rằng `Iterable` và `Iterator` là cùng một abstraction. `Iterable` tạo iterator; iterator quản lý một lượt duyệt.
- Dùng lại một iterator đã tiêu thụ rồi mong vòng lặp bắt đầu từ đầu. Muốn bắt đầu lượt mới, phải gọi `iterator()` trên nguồn có hỗ trợ duyệt lại.
- Sửa collection trực tiếp trong thân `for-each` mà không xét hợp đồng iterator.
- Cho rằng `break` tự đóng tài nguyên mà iterator đang sử dụng.
- Giả định mọi `Iterable` đều cho nhiều lượt duyệt độc lập.
- Giả định `for-each` trên mảng cũng gọi `iterator()` như trên collection.

## Kết luận

`for-each` trên `Iterable<T>` là cú pháp dựa trên giao thức `Iterator<T>`: nó lấy iterator khi bắt đầu, kiểm tra `hasNext()` và lấy từng phần tử bằng `next()`. `Iterable` cung cấp khả năng bắt đầu lượt duyệt; iterator giữ trạng thái của lượt duyệt đó. Mảng cũng hỗ trợ `for-each` nhưng được duyệt theo chỉ số, không qua `Iterator`. Khi thiết kế hoặc sử dụng nguồn dữ liệu, cần xác định rõ thứ tự, khả năng duyệt lại, thay đổi collection, hỗ trợ `null` và vòng đời tài nguyên để cú pháp `for-each` có hành vi dễ dự đoán.
