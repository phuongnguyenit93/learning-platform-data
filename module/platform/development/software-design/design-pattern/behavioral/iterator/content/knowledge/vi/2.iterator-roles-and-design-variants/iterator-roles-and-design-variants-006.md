# Iterator bên ngoài và duyệt do tập hợp điều khiển

Iterator có thể được thiết kế theo hai cách tổ chức quyền điều khiển: **iterator bên ngoài (external iterator)** để client chủ động lấy từng phần tử, và **duyệt bên trong (internal iterator)** để tập hợp hoặc bộ duyệt gọi một hành động do client cung cấp. Cả hai cách đều tách thuật toán xử lý phần tử khỏi cấu trúc lưu trữ, nhưng chúng khác nhau ở bên quyết định nhịp duyệt, khả năng dừng, cách giữ trạng thái và mức độ linh hoạt của client.

Trong Java, `Iterator<T>` là giao thức tiêu biểu cho kiểu duyệt bên ngoài. Các API nhận callback như `Iterable.forEach`, `Collection.forEach`, `Stream.forEach` hoặc một phương thức `traverse` do lớp tự thiết kế thể hiện kiểu duyệt do bên cung cấp nguồn dữ liệu điều khiển. Hiểu rõ sự khác nhau này giúp chọn abstraction phù hợp thay vì mặc định mọi vòng lặp đều cần một iterator công khai.

## 1. Hai cách tổ chức quyền điều khiển

### Iterator bên ngoài: client kéo từng phần tử

Với external iterator, aggregate cung cấp một đối tượng iterator. Client gọi `hasNext()` để hỏi còn phần tử hay không, rồi gọi `next()` để lấy phần tử và tiến trạng thái. Client điều khiển thời điểm lấy phần tử và quyết định làm gì giữa hai lần gọi.

```java
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String bookTitle = iterator.next();
    System.out.println(bookTitle);
}
```

Client đang kéo (pull) từng phần tử từ nguồn. Nó có thể tạm dừng giữa hai lần gọi, xử lý một phần tử bằng nhiều bước, hoặc dừng vòng lặp khi gặp điều kiện:

```java
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    if (title.equals("Lập trình Java")) {
        break;
    }
    process(title);
}
```

Iterator giữ trạng thái duyệt, chẳng hạn vị trí hiện tại hoặc nút tiếp theo. Client không cần biết trạng thái đó được biểu diễn bằng chỉ số, liên kết hay một cursor khác.

### Duyệt bên trong: nguồn đẩy phần tử tới hành động

Với internal iterator, client truyền một hành động (callback) cho nguồn dữ liệu. Nguồn dữ liệu gọi hành động đó cho từng phần tử và tự điều khiển vòng lặp. Client mô tả việc cần làm với một phần tử; phương thức duyệt quyết định khi nào lấy phần tử tiếp theo.

```java
shelf.forEachBook(title -> System.out.println(title));
```

Ở đây, `forEachBook` điều khiển quá trình duyệt và đẩy (push) từng tiêu đề tới callback. Client không trực tiếp gọi `hasNext()` hoặc `next()`. Cách viết này thường ngắn gọn khi cần áp dụng cùng một hành động cho toàn bộ phần tử.

Một phương thức duyệt có thể nhận `Predicate<T>` thay vì `Consumer<T>` nếu cần cho callback quyền yêu cầu dừng. Ví dụ sau trả về `true` khi duyệt hết và `false` khi callback yêu cầu dừng:

```java
public boolean traverseWhile(Predicate<? super String> action) {
    Objects.requireNonNull(action, "action");
    for (String title : books) {
        if (!action.test(title)) {
            return false;
        }
    }
    return true;
}
```

Client có thể sử dụng như sau:

```java
boolean completed = shelf.traverseWhile(title -> {
    if (title.equals("Lập trình Java")) {
        return false; // Dừng khi gặp tiêu đề này
    }
    process(title);
    return true;      // Tiếp tục với phần tử kế tiếp
});
```

Callback được gọi cho phần tử hiện tại trước khi kết quả `false` làm dừng lượt duyệt. Trong ví dụ, phần tử có tiêu đề cần dừng không được chuyển tới `process` vì callback trả về ngay tại nhánh đó.

## 2. So sánh external iterator và internal iterator

| Tiêu chí | External iterator | Internal iterator |
| --- | --- | --- |
| Ai điều khiển lượt duyệt? | Client gọi từng bước | Nguồn dữ liệu hoặc bộ duyệt gọi callback |
| Cách nhận phần tử | Client kéo bằng `next()` | Nguồn đẩy phần tử vào hành động |
| Trạng thái duyệt | Được giữ trong iterator mà client đang sử dụng | Thường nằm trong lời gọi duyệt hoặc bộ thực thi pipeline |
| Dừng sớm | Tự nhiên bằng `break`, `return` hoặc thoát vòng lặp | Cần API hỗ trợ short-circuit, callback trả về tín hiệu dừng hoặc cơ chế tương đương |
| Tạm dừng và tiếp tục | Có thể giữ iterator rồi tiếp tục sau | Thường không có nếu API chỉ nhận `Consumer` và hoàn tất trong một lời gọi |
| Nhiều lượt duyệt xen kẽ | Có thể giữ nhiều iterator với cursor riêng | Thường cần nhiều lời gọi hoặc API riêng cho từng lượt |
| Cách viết | Tường minh, nhiều bước hơn | Gọn khi chỉ áp dụng hành động cho từng phần tử |

Hai cách không loại trừ nhau. Một collection có thể cung cấp `iterator()` cho client cần quyền điều khiển chi tiết, đồng thời cung cấp `forEach` hoặc các thao tác truy vấn để những client khác không phải quản lý cursor.

## 3. Các vai trò và sự cộng tác

Trong thiết kế Iterator bên ngoài, các vai trò cổ điển cộng tác theo chuỗi sau:

| Vai trò | Trách nhiệm | Ví dụ trong Java |
| --- | --- | --- |
| Aggregate | Khai báo khả năng tạo iterator | `Iterable<T>` |
| Concrete Aggregate | Lưu trữ phần tử và tạo iterator phù hợp | `ArrayList<T>`, `HashSet<T>`, `BookShelf` |
| Iterator | Khai báo giao thức duyệt | `Iterator<T>` |
| Concrete Iterator | Giữ cursor và cài đặt cách lấy phần tử tiếp theo | Iterator do `ArrayList` hoặc `BookShelf` tạo |
| Client | Tạo iterator và sử dụng phần tử theo giao thức | Vòng lặp `while (iterator.hasNext())` |

Luồng cộng tác cơ bản:

```mermaid
sequenceDiagram
    participant Client
    participant Shelf as Aggregate
    participant Cursor as Iterator
    Client->>Shelf: iterator()
    Shelf-->>Client: Iterator
    loop Khi còn phần tử
        Client->>Cursor: hasNext()
        Cursor-->>Client: true
        Client->>Cursor: next()
        Cursor-->>Client: phần tử kế tiếp
        Client->>Client: xử lý phần tử
    end
```

Trong internal iterator, lời gọi duyệt thay đổi hướng điều khiển. Client đưa hành động vào aggregate; aggregate lần lượt gọi hành động với các phần tử. Callback là điểm mở rộng để client đưa logic nghiệp vụ vào quá trình duyệt.

```mermaid
sequenceDiagram
    participant Client
    participant Shelf as Aggregate
    participant Action as Callback
    Client->>Shelf: forEachBook(action)
    loop Với mỗi phần tử
        Shelf->>Action: accept(element)
        Action-->>Shelf: hoàn tất xử lý
    end
    Shelf-->>Client: kết thúc lượt duyệt
```

Điểm khác nhau nằm ở hướng gọi phương thức. External iterator trả quyền điều khiển từng bước cho client; internal iterator giữ vòng lặp bên trong và gọi ngược callback. Callback giúp tái sử dụng thuật toán xử lý, nhưng cũng khiến luồng thực thi đi qua nhiều lớp gọi hơn.

## 4. Ví dụ Java: một tập hợp cung cấp cả hai kiểu duyệt

Lớp `BookShelf` dưới đây lưu tiêu đề trong một danh sách. Nó triển khai `Iterable<String>` để hỗ trợ external iterator và cung cấp thêm hai phương thức duyệt bên trong: `forEachBook` nhận `Consumer`, còn `traverseWhile` nhận `Predicate` để cho phép dừng sớm.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Predicate;

public final class BookShelf implements Iterable<String> {
    private final List<String> books;

    public BookShelf(List<String> titles) {
        Objects.requireNonNull(titles, "titles");
        this.books = new ArrayList<>(titles);
    }

    @Override
    public Iterator<String> iterator() {
        return books.iterator();
    }

    public void forEachBook(Consumer<? super String> action) {
        Objects.requireNonNull(action, "action");
        books.forEach(action);
    }

    public boolean traverseWhile(Predicate<? super String> action) {
        Objects.requireNonNull(action, "action");
        for (String title : books) {
            if (!action.test(title)) {
                return false;
            }
        }
        return true;
    }
}
```

Khởi tạo tập hợp và duyệt theo ba cách:

```java
BookShelf shelf = new BookShelf(List.of(
    "Clean Code",
    "Lập trình Java",
    "Thiết kế hướng đối tượng"
));

// 1. External iterator: client điều khiển từng bước.
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    System.out.println(title);
}

// 2. Internal iterator: shelf gọi hành động cho mọi phần tử.
shelf.forEachBook(System.out::println);

// 3. Internal iterator có tín hiệu dừng sớm.
boolean completed = shelf.traverseWhile(title -> {
    System.out.println(title);
    return !title.equals("Lập trình Java");
});
System.out.println("Đã duyệt hết: " + completed);
```

`List.of` yêu cầu Java 9 trở lên. Nếu dự án dùng Java 8, có thể thay phần khởi tạo bằng `Arrays.asList(...)` và import `java.util.Arrays`.

Lớp trên sao chép danh sách đầu vào để tránh việc thay đổi danh sách do caller giữ tham chiếu làm thay đổi trực tiếp cấu trúc nội bộ. Tuy nhiên, iterator vẫn đọc chính danh sách nội bộ của `BookShelf`; nếu lớp bổ sung phương thức sửa dữ liệu, nó cần quy định cách những iterator đang tồn tại phản ứng với thay đổi đó. Việc chỉ cung cấp callback không tự giải quyết vấn đề đồng thời hay thay đổi cấu trúc.

## 5. Các biến thể thiết kế thường gặp

### Iterator vị trí và iterator theo giao thức

Một số API cũ hoặc cấu trúc dữ liệu đặc thù biểu diễn trạng thái duyệt bằng một vị trí (cursor) mà client có thể đọc hoặc thay đổi. `ListIterator<T>` là biến thể giàu thao tác hơn: nó hỗ trợ duyệt hai chiều, truy vấn chỉ số kế tiếp và cập nhật phần tử thông qua iterator. Với `Iterator<T>` thông thường, trạng thái cursor được đóng gói trong đối tượng và client chỉ tương tác qua `hasNext()`/`next()`.

Nên ưu tiên đóng gói cursor sau giao thức khi muốn client ít phụ thuộc vào cách biểu diễn trạng thái. Chỉ công khai vị trí nếu vị trí đó thực sự là một khái niệm hữu ích của API, chẳng hạn trình soạn thảo cần di chuyển con trỏ trong danh sách.

### Iterator một chiều và hai chiều

`Iterator<T>` tiêu chuẩn duyệt theo một hướng. `ListIterator<T>` bổ sung `hasPrevious()` và `previous()` để đi ngược, đồng thời cho phép `add`, `set` và `remove` theo quy tắc trạng thái của nó. Không nên yêu cầu mọi aggregate hỗ trợ duyệt ngược: cấu trúc như luồng đọc từ mạng hoặc bộ sinh dữ liệu có thể chỉ tạo ra phần tử tiếp theo và không thể quay lại.

### Iterator lọc hoặc biến đổi

Một iterator có thể bọc iterator khác để bổ sung chính sách mà không sửa collection nguồn. Ví dụ, `FilteringIterator<T>` chỉ trả những phần tử thỏa một `Predicate<T>`, còn iterator ánh xạ có thể chuyển mỗi phần tử nguồn thành một giá trị khác. Đây là cách kết hợp các hành vi duyệt: iterator ngoài cùng gọi iterator bên trong để lấy dữ liệu rồi áp dụng bộ lọc hoặc phép biến đổi.

Khi cài đặt iterator lọc, cần lưu trước phần tử kế tiếp phù hợp để `hasNext()` có thể trả lời mà không làm mất phần tử. `hasNext()` có thể phải đọc trước từ iterator nguồn, nhưng không được làm cho client bỏ qua phần tử đã tìm thấy. Cần xử lý riêng trường hợp nguồn rỗng, không có phần tử nào thỏa điều kiện và nhiều lần gọi `hasNext()` liên tiếp.

### Iterator snapshot và iterator quan sát dữ liệu đang thay đổi

Iterator snapshot duyệt một ảnh chụp dữ liệu tại một thời điểm. Thay đổi sau đó đối với collection gốc không làm thay đổi tập phần tử mà iterator đang nhìn thấy. `CopyOnWriteArrayList` là ví dụ trong thư viện Java: iterator sử dụng snapshot và không hỗ trợ cập nhật collection qua `remove()`.

Một số collection đồng thời có iterator weakly consistent: iterator có thể quan sát một phần các cập nhật xảy ra sau khi nó được tạo mà không phản ánh tất cả cập nhật theo một ảnh chụp duy nhất. Ví dụ, iterator của `ConcurrentHashMap` có đặc tính này. Hợp đồng cụ thể phụ thuộc collection; không nên suy luận rằng mọi iterator đều snapshot hoặc đều fail-fast.

## 6. Duyệt qua callback và Java Stream

Java cung cấp nhiều API theo hướng internal traversal. `Iterable.forEach(Consumer)` nhận hành động cho từng phần tử. `Collection.forEach` kế thừa cách dùng này. `Stream` mở rộng ý tưởng bằng pipeline gồm các bước trung gian như `filter`, `map`, `sorted` và thao tác kết thúc như `forEach`, `count`, `findFirst` hoặc `collect`.

```java
long longTitles = shelf.stream()
    .filter(title -> title.length() > 12)
    .count();

Optional<String> firstJavaTitle = shelf.stream()
    .filter(title -> title.contains("Java"))
    .findFirst();
```

Trong pipeline, client mô tả các phép biến đổi và điều kiện; implementation của stream điều phối việc lấy phần tử qua pipeline. `count()` tiêu thụ toàn bộ luồng cần thiết để tính kết quả, trong khi `findFirst()` có thể kết thúc sớm khi tìm được kết quả theo thứ tự gặp đầu tiên. Một số thao tác trung gian là lazy: chúng chỉ được thực thi khi có thao tác kết thúc.

Không nên xem `Stream` là một `Iterator` khác tên. `Iterator` cho client quyền lấy từng phần tử và giữ cursor; `Stream` mô tả một phép tính trên nguồn dữ liệu, có thể tối ưu pipeline và có thể chạy song song khi được cấu hình phù hợp. Stream cũng có ràng buộc riêng: một stream thường chỉ được tiêu thụ một lần, và hành vi của các thao tác phụ thuộc thứ tự khác nhau giữa `forEach` và `forEachOrdered` trong stream song song.

## 7. Chọn kiểu duyệt theo yêu cầu

Chọn external iterator khi client cần:

- Quyết định chính xác thời điểm lấy phần tử tiếp theo.
- Tạm dừng, giữ cursor và tiếp tục duyệt sau đó.
- Xen kẽ hai hoặc nhiều lượt duyệt độc lập.
- Dùng `break`, `return` hoặc xử lý từng phần tử qua nhiều bước trước khi lấy phần tử kế tiếp.
- Sửa collection qua `Iterator.remove()` hoặc `ListIterator` khi hợp đồng cho phép.

Chọn internal iterator hoặc callback khi:

- Muốn áp dụng một hành động cho toàn bộ phần tử bằng lời gọi ngắn gọn.
- Muốn aggregate giữ quyền kiểm soát vòng lặp và che giấu cơ chế duyệt.
- Có thể biểu diễn điều kiện dừng bằng API như `Predicate`, hoặc dùng pipeline có thao tác short-circuit.
- Muốn cung cấp thao tác duyệt chuyên biệt mà client không cần tự xây dựng vòng lặp.

Nếu API chỉ nhận `Consumer<T>`, hãy xác định rõ callback không có tín hiệu dừng thông thường; client không thể dùng `break` để thoát khỏi vòng lặp nằm trong phương thức đó. Nếu dừng sớm là yêu cầu quan trọng, thiết kế API trả về tín hiệu tiếp tục/dừng, trả về kết quả tìm kiếm, hoặc cung cấp một pipeline có thao tác short-circuit.

## 8. Những điểm cần quy định trong hợp đồng

Cho dù dùng external hay internal iterator, API cần xác định những hành vi mà client có thể dựa vào:

1. **Thứ tự duyệt:** có bảo đảm thứ tự chèn, thứ tự sắp xếp, thứ tự cây hay không xác định?
2. **Phạm vi phần tử:** iterator nhìn thấy dữ liệu tại thời điểm tạo, dữ liệu hiện tại hay một chính sách weakly consistent?
3. **Thay đổi cấu trúc:** cập nhật trực tiếp trong lúc duyệt có được phép không; iterator có fail-fast hoặc snapshot không?
4. **Cập nhật qua iterator:** `remove`, `set` và `add` có hỗ trợ không, và điều kiện gọi là gì?
5. **Dừng sớm:** client có thể dừng bằng cách nào; callback có thể trả tín hiệu dừng không?
6. **Ngoại lệ callback:** ngoại lệ do hành động ném ra được truyền tới caller, được chuyển đổi hay được xử lý tại nguồn?
7. **Tính an toàn luồng:** nhiều client hoặc nhiều luồng có thể duyệt và cập nhật đồng thời theo chính sách nào?
8. **Tài nguyên:** iterator có giữ file, socket, cursor cơ sở dữ liệu hoặc tài nguyên cần đóng không; ai chịu trách nhiệm giải phóng?

Đặc biệt, với iterator đọc từ file hoặc mạng, việc kết thúc vòng lặp không nhất thiết tự đóng tài nguyên. API nên thể hiện quyền sở hữu tài nguyên rõ ràng, ví dụ dùng `try-with-resources` nếu đối tượng duyệt triển khai `AutoCloseable`.

## 9. Kiểm thử hành vi của từng biến thể

Không chỉ kiểm tra phần tử trả về. Cần kiểm tra quyền điều khiển và hợp đồng của cách duyệt đã chọn:

| Trường hợp | External iterator | Internal iterator |
| --- | --- | --- |
| Nguồn rỗng | `hasNext()` là `false`; `next()` ném `NoSuchElementException` | Callback không được gọi lần nào |
| Một phần tử | Phần tử xuất hiện đúng một lần | Hành động được gọi đúng một lần |
| Dừng sớm | `break` không lấy thêm phần tử | API short-circuit trả đúng trạng thái dừng |
| Callback ném ngoại lệ | Không áp dụng nếu client xử lý trực tiếp; ngoại lệ xử lý được truyền theo luồng gọi | Xác minh ngoại lệ có truyền về caller theo hợp đồng |
| Hai lượt duyệt | Hai iterator có trạng thái riêng nếu aggregate bảo đảm | Hai lời gọi duyệt phải có trạng thái riêng theo hợp đồng |
| Nguồn thay đổi | Kiểm tra fail-fast, snapshot hoặc weak consistency theo collection | Kiểm tra cùng chính sách mà phương thức duyệt công bố |

Ví dụ kiểm thử JUnit 5 cho `BookShelf` xác nhận hành động không được gọi trên nguồn rỗng, callback được gọi theo thứ tự và `traverseWhile` dừng đúng vị trí:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class BookShelfTraversalTest {
    @Test
    void internalTraversalVisitsEveryTitleInOrder() {
        BookShelf shelf = new BookShelf(List.of("A", "B", "C"));
        List<String> visited = new ArrayList<>();

        shelf.forEachBook(visited::add);

        assertEquals(List.of("A", "B", "C"), visited);
    }

    @Test
    void emptyShelfDoesNotInvokeCallback() {
        BookShelf shelf = new BookShelf(List.of());
        List<String> visited = new ArrayList<>();

        shelf.forEachBook(visited::add);

        assertTrue(visited.isEmpty());
    }

    @Test
    void predicateCanStopInternalTraversal() {
        BookShelf shelf = new BookShelf(List.of("A", "B", "C"));
        List<String> visited = new ArrayList<>();

        boolean completed = shelf.traverseWhile(title -> {
            visited.add(title);
            return !title.equals("B");
        });

        assertFalse(completed);
        assertEquals(List.of("A", "B"), visited);
    }
}
```

Với external iterator, bổ sung kiểm thử cho `hasNext()` lặp lại, `next()` sau phần tử cuối, hai iterator cùng tồn tại và thay đổi collection trong lúc duyệt. Với internal iterator, tập trung vào số lần callback được gọi, thứ tự gọi, tín hiệu dừng, ngoại lệ từ callback và việc lời gọi mới có khởi tạo lượt duyệt độc lập hay không.

## Kết luận

External iterator trao cho client quyền điều khiển từng bước lấy phần tử; internal iterator giữ vòng lặp bên trong nguồn dữ liệu và gọi hành động do client cung cấp. Java hỗ trợ cả hai hướng qua `Iterator`/`ListIterator`, các phương thức `forEach` và Stream API. Lựa chọn nên dựa trên nhu cầu điều khiển cursor, tạm dừng, dừng sớm, xử lý callback và hợp đồng thay đổi dữ liệu. Khi các hành vi này được công bố rõ ràng, client có thể tập trung vào nghiệp vụ mà không phụ thuộc vào cấu trúc lưu trữ.
