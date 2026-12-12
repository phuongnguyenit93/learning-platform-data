# Hiện thực Iterable<T> cho tập hợp tùy chỉnh

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `Iterable<T>` và phương thức `iterator()` trong Java.
- Cài đặt `Iterable<T>` cho một tập hợp tùy chỉnh mà không để lộ cấu trúc lưu trữ.
- Sử dụng vòng lặp `for-each`, `Iterator` và `Iterable.forEach()` đúng cách.
- Thiết kế mỗi lần gọi `iterator()` tạo một lượt duyệt độc lập để tập hợp có thể được duyệt lại.
- Chọn và mô tả chính sách khi tập hợp bị thay đổi trong lúc duyệt.
- Kiểm thử tập hợp rỗng, nhiều lượt duyệt, iterator độc lập và các trường hợp biên.

## Từ Iterator đến Iterable

`Iterator<T>` đại diện cho một lượt duyệt cụ thể. Nó giữ trạng thái hiện tại và cung cấp các thao tác như `hasNext()` và `next()`. `Iterable<T>` đại diện cho một đối tượng có thể cung cấp lượt duyệt đó.

Trong Java, giao diện `Iterable<T>` có phương thức cốt lõi:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
}
```

Đây là dạng rút gọn để làm rõ hợp đồng; giao diện chuẩn còn có các phương thức mặc định như `forEach` và `spliterator`. Một lớp triển khai `Iterable<T>` cam kết rằng client có thể yêu cầu một `Iterator<T>` để duyệt các phần tử thuộc kiểu `T`.

Hai vai trò không nên bị trộn lẫn:

- **Tập hợp (`Iterable<T>`)** quản lý dữ liệu và tạo iterator.
- **Iterator (`Iterator<T>`)** quản lý trạng thái của một lượt duyệt và trả về từng phần tử.

Tập hợp không cần công khai mảng, nút liên kết, cây hay cấu trúc nội bộ. Client chỉ cần biết tập hợp có thể cung cấp iterator.

```mermaid
classDiagram
    class Iterable~T~ {
        +iterator() Iterator~T~
    }
    class CustomCollection~T~ {
        -elements
        +add(T)
        +size() int
        +iterator() Iterator~T~
    }
    class Iterator~T~ {
        +hasNext() boolean
        +next() T
        +remove() void
    }
    class Client
    Iterable <|.. CustomCollection
    CustomCollection --> Iterator : tạo
    Client --> Iterable : yêu cầu duyệt
    Client --> Iterator : nhận phần tử
```

Trong sơ đồ, `CustomCollection<T>` là lớp tập hợp tùy chỉnh. Phương thức `iterator()` tạo iterator cụ thể. Client phụ thuộc vào giao diện `Iterable<T>` hoặc `Iterator<T>`, không phụ thuộc vào cách `elements` được lưu trữ.

## Vì sao tập hợp nên triển khai Iterable<T>?

Nếu một lớp có dữ liệu theo dạng nhiều phần tử nhưng chỉ cung cấp các phương thức `get(index)` và `size()`, client phải tự viết vòng lặp dựa trên chỉ số:

```java
for (int i = 0; i < catalog.size(); i++) {
    Book book = catalog.get(i);
    display(book);
}
```

Đoạn mã này giả định tập hợp hỗ trợ truy cập theo chỉ số. Nó cũng buộc client biết cách điều khiển chỉ số và điều kiện dừng. Nếu cấu trúc lưu trữ chuyển sang danh sách liên kết hoặc cây, cách duyệt có thể cần thay đổi.

Khi lớp triển khai `Iterable<Book>`, client có thể viết:

```java
for (Book book : catalog) {
    display(book);
}
```

Lợi ích chính:

- **Ẩn cấu trúc lưu trữ:** client chỉ dùng giao thức duyệt.
- **Tái sử dụng cú pháp Java:** hỗ trợ `for-each`, `Iterable.forEach()` và các API nhận `Iterable`.
- **Tách trạng thái duyệt:** mỗi iterator có cursor riêng.
- **Dễ thay đổi triển khai:** tập hợp có thể đổi từ mảng sang danh sách hoặc cấu trúc khác mà client không cần viết lại vòng lặp.
- **Tăng khả năng kết hợp:** có thể truyền đối tượng cho phương thức nhận `Iterable<T>` để xử lý tuần tự.

Chỉ cần khả năng duyệt thì triển khai `Iterable<T>` là đủ. Nếu lớp cần cung cấp đầy đủ hợp đồng collection như `add`, `remove`, `contains`, `size` và các phép toán khác, có thể triển khai `Collection<T>` hoặc kế thừa `AbstractCollection<T>`. `AbstractCollection` đã triển khai nhiều thao tác dựa trên `iterator()` và `size()`, giúp giảm lượng mã cần viết.

## Vòng lặp for-each hoạt động như thế nào?

Với một đối tượng triển khai `Iterable<T>`, vòng lặp nâng cao `for-each` sử dụng iterator mà đối tượng cung cấp. Ví dụ:

```java
for (String title : catalog) {
    System.out.println(title);
}
```

Về ý nghĩa, trình biên dịch chuyển vòng lặp trên thành dạng tương đương:

```java
for (Iterator<String> iterator = catalog.iterator(); iterator.hasNext();) {
    String title = iterator.next();
    System.out.println(title);
}
```

Đây là cách diễn đạt tương đương để hiểu luồng điều khiển, không phải bản dịch mã nguồn bắt buộc theo từng ký tự. Điểm quan trọng là `iterator()` được gọi để bắt đầu lượt duyệt, `hasNext()` kiểm tra còn phần tử và `next()` lấy phần tử kế tiếp.

Vòng `for-each` trên mảng Java được xử lý riêng bằng chỉ số; nó không yêu cầu mảng triển khai `Iterable`. Với đối tượng thông thường, biểu thức sau dấu `:` phải là `Iterable` phù hợp.

Các câu lệnh `break` và `continue` vẫn hoạt động như trong vòng lặp thông thường:

```java
for (Book book : catalog) {
    if (book.isArchived()) {
        continue;
    }
    if (book.title().equals("Kết thúc")) {
        break;
    }
    display(book);
}
```

Khi vòng lặp kết thúc sớm, iterator hiện tại không tự động được dùng lại từ đầu. Muốn duyệt lại, client bắt đầu vòng lặp mới và tập hợp cần cung cấp iterator mới.

## Cài đặt Iterable<T> cho tập hợp tùy chỉnh

Ví dụ sau xây dựng `Catalog<T>` để lưu các mục theo thứ tự thêm vào. Lớp sử dụng `ArrayList<T>` làm cấu trúc lưu trữ nội bộ, nhưng client chỉ thấy `Iterable<T>` và các thao tác công khai của catalog.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Catalog<T> implements Iterable<T> {
    private final List<T> elements = new ArrayList<>();
    private int modCount;

    public void add(T element) {
        elements.add(element);
        modCount++;
    }

    public int size() {
        return elements.size();
    }

    public T get(int index) {
        return elements.get(index);
    }

    @Override
    public Iterator<T> iterator() {
        return new Iterator<T>() {
            private int cursor;
            private final int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < elements.size();
            }

            @Override
            public T next() {
                checkForComodification();
                if (cursor >= elements.size()) {
                    throw new NoSuchElementException();
                }
                return elements.get(cursor++);
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException("Catalog iterator is read-only");
            }
        };
    }
}
```

Các điểm cần chú ý:

1. `Catalog<T>` triển khai `Iterable<T>`, vì vậy phương thức `iterator()` phải trả về `Iterator<T>`.
2. `elements` là chi tiết nội bộ. Client không nhận trực tiếp danh sách này và không thể sửa nó qua tham chiếu nội bộ.
3. `cursor` thuộc về iterator được tạo ra, không thuộc về `Catalog`. Mỗi iterator mới bắt đầu ở vị trí đầu tiên.
4. `expectedModCount` ghi nhận số lần thay đổi cấu trúc tại thời điểm tạo iterator. Nếu `add` được gọi trong lúc iterator đang hoạt động, các thao tác tiếp theo phát hiện thay đổi và ném `ConcurrentModificationException`.
5. Iterator này chỉ đọc. `remove()` ném `UnsupportedOperationException`, phù hợp với hợp đồng vì lớp chưa cung cấp cơ chế xóa qua iterator.

`modCount` và fail-fast trong ví dụ nhằm minh họa chính sách phát hiện thay đổi cấu trúc. Cơ chế fail-fast chỉ best-effort, không phải đồng bộ luồng và không làm `Catalog` an toàn khi nhiều luồng cùng đọc/ghi. Trong ứng dụng thực tế, có thể ủy quyền trực tiếp cho `elements.iterator()` nếu chính sách của `ArrayList` đã đáp ứng yêu cầu; tự viết iterator khi cần kiểm soát rõ hành vi hoặc thuật toán duyệt riêng.

## Sử dụng tập hợp với for-each

Vì `Catalog<T>` triển khai `Iterable<T>`, client có thể duyệt trực tiếp mà không cần biết lớp dùng `ArrayList`:

```java
Catalog<String> topics = new Catalog<>();
topics.add("Iterator");
topics.add("Iterable");
topics.add("ListIterator");

for (String topic : topics) {
    System.out.println(topic);
}
```

Kết quả được in theo thứ tự thêm vào: `Iterator`, `Iterable`, `ListIterator`. Thứ tự này là chính sách của `Catalog` vì nó lưu phần tử trong `ArrayList` và iterator đi theo chỉ số tăng dần. Nếu đổi cấu trúc lưu trữ, lớp cần giữ hợp đồng thứ tự đó hoặc cập nhật tài liệu nếu chính sách thay đổi.

Một phương thức nghiệp vụ có thể nhận `Iterable<T>` thay vì nhận riêng `Catalog<T>`:

```java
static <T> void printAll(Iterable<T> source) {
    for (T item : source) {
        System.out.println(item);
    }
}

printAll(topics);
```

Thiết kế này giúp phương thức dùng được với `List`, `Set`, `Catalog` hoặc bất kỳ kiểu nào triển khai `Iterable<T>`. Nó chỉ phụ thuộc vào khả năng duyệt, không phụ thuộc API riêng của một lớp cụ thể.

## Tái sử dụng tập hợp và tạo nhiều iterator độc lập

Một tập hợp thường cần được duyệt nhiều lần. Mỗi lần gọi `iterator()` nên tạo một đối tượng iterator mới với trạng thái riêng. Điều này cho phép:

- Duyệt lại từ đầu sau khi lượt trước đã kết thúc.
- Tạo hai iterator trên cùng tập hợp và tiến từng iterator độc lập.
- Duyệt lồng nhau mà không làm cursor của lượt ngoài bị thay đổi.

Ví dụ:

```java
Catalog<String> colors = new Catalog<>();
colors.add("Đỏ");
colors.add("Xanh");
colors.add("Vàng");

// Lượt duyệt thứ nhất.
for (String color : colors) {
    System.out.println("Lần 1: " + color);
}

// Lượt duyệt thứ hai bắt đầu lại từ phần tử đầu.
for (String color : colors) {
    System.out.println("Lần 2: " + color);
}

// Hai iterator tiến độc lập.
Iterator<String> first = colors.iterator();
Iterator<String> second = colors.iterator();

System.out.println(first.next());  // Đỏ
System.out.println(first.next());  // Xanh
System.out.println(second.next()); // Đỏ
```

Một lỗi thường gặp là đặt cursor trên chính tập hợp rồi trả lại cùng một iterator cho mọi lần gọi:

```java
// Thiết kế sai: trạng thái duyệt bị chia sẻ giữa mọi client.
private int cursor;
private final Iterator<T> sharedIterator = ...;

@Override
public Iterator<T> iterator() {
    return sharedIterator;
}
```

Khi đó, lượt duyệt thứ hai có thể tiếp tục từ giữa hoặc đã ở trạng thái hết. Hai vòng lặp lồng nhau có thể làm thay đổi cursor của nhau. Hãy đặt trạng thái trong iterator và trả iterator mới cho mỗi lời gọi `iterator()`.

### Duyệt lồng nhau

Khi iterator độc lập, có thể duyệt lồng nhau trên cùng một tập hợp:

```java
for (String outer : colors) {
    for (String inner : colors) {
        System.out.println(outer + " - " + inner);
    }
}
```

Vòng lặp ngoài và vòng lặp trong gọi `iterator()` riêng. Với n phần tử, ví dụ tạo n² cặp và có chi phí O(n²); mục đích ở đây là minh họa hai trạng thái duyệt không can thiệp lẫn nhau.

## Iterable và các phương thức mặc định

Từ Java 8, `Iterable<T>` cung cấp thêm các phương thức mặc định hữu ích.

### forEach(Consumer<? super T>)

`forEach` nhận một hành động áp dụng cho từng phần tử:

```java
topics.forEach(System.out::println);

topics.forEach(topic -> {
    if (topic.startsWith("L")) {
        System.out.println("Chủ đề bắt đầu bằng L: " + topic);
    }
});
```

Triển khai mặc định đi qua iterator và gọi hành động cho từng phần tử theo thứ tự iterator cung cấp. Nếu client cần dừng sớm bằng `break`, hoặc cần điều khiển `Iterator.remove()`, vòng `for-each` hoặc vòng lặp iterator tường minh phù hợp hơn lambda `forEach`.

Không nên sửa cấu trúc collection trực tiếp bên trong hành động của `forEach` nếu iterator không cho phép điều đó. Với collection fail-fast, sửa đổi cấu trúc có thể làm phát sinh `ConcurrentModificationException`. Nếu cần xóa theo điều kiện, dùng API được thiết kế cho việc đó như `removeIf` trên `Collection`, hoặc dùng `Iterator.remove()` trong vòng lặp tường minh nếu iterator hỗ trợ.

### spliterator()

`Iterable<T>` cũng cung cấp `spliterator()`, cho phép mô tả cách duyệt và hỗ trợ các API như Stream. Triển khai mặc định tạo spliterator dựa trên iterator với kích thước không xác định và không công bố các đặc tính bổ sung. Nếu tập hợp biết kích thước chính xác, có thứ tự hoặc có thể chia tách hiệu quả, có thể override `spliterator()` để khai báo các đặc tính phù hợp như `SIZED`, `ORDERED` hoặc khả năng chia tách.

Với một `Iterable<T>` không phải `Collection<T>`, có thể tạo stream bằng `StreamSupport`:

```java
import java.util.stream.StreamSupport;

StreamSupport.stream(topics.spliterator(), false)
        .filter(topic -> topic.length() > 5)
        .forEach(System.out::println);
```

Tham số `false` yêu cầu stream tuần tự. Không khai báo `ORDERED` nếu collection không cam kết thứ tự. Không khai báo `SIZED` nếu kích thước không chính xác hoặc có thể thay đổi theo cách không phù hợp với đặc tính đó.

## Chính sách khi collection thay đổi trong lúc duyệt

Một `Iterable<T>` cần mô tả điều gì xảy ra nếu collection bị thêm hoặc xóa phần tử khi iterator đang hoạt động. Một số chính sách thường gặp:

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Fail-fast | Iterator phát hiện một số thay đổi cấu trúc ngoài iterator và có thể ném `ConcurrentModificationException`. | Phát hiện lỗi lập trình trong collection không hỗ trợ cập nhật giữa lượt duyệt. |
| Snapshot | Iterator duyệt dữ liệu đã chụp tại thời điểm tạo; không nhìn thấy thay đổi sau đó. | Muốn lượt duyệt ổn định, chấp nhận chi phí sao chép. |
| Weakly consistent | Iterator có thể quan sát một phần cập nhật trong lúc duyệt, không đại diện snapshot nhất quán. | Collection được thiết kế cho cập nhật đồng thời. |

Ví dụ `Catalog<T>` ở trên chọn fail-fast cho thay đổi cấu trúc. Thay đổi bằng `add` tăng `modCount`; iterator so sánh với `expectedModCount` trước mỗi bước. Đây là cơ chế best-effort, không phải bảo đảm đồng bộ và không nên dùng thay cho khóa hoặc collection an toàn luồng.

Nếu một tập hợp cần được cập nhật trong lúc duyệt, hãy cân nhắc cung cấp snapshot hoặc chọn cấu trúc dữ liệu đồng thời. Không nên tự ý sửa danh sách nội bộ từ bên ngoài vì nó phá vỡ quyền kiểm soát trạng thái và hợp đồng iterator.

## Những nguồn chỉ duyệt một lần

Không phải mọi đối tượng có thể phát ra phần tử đều có thể duyệt lại. Một iterator đọc từ socket, file đang mở hoặc kết quả truy vấn tiến về phía trước có thể là nguồn một lần. Nếu mỗi lần gọi `iterator()` không thể tạo một lượt duyệt mới, API phải công bố rõ giới hạn này.

Không nên nhầm `Iterable<T>` với `Stream<T>`. Stream là pipeline tiêu thụ một lần; sau khi đã có thao tác terminal, không thể tái sử dụng cùng stream. Một collection thông thường có thể tạo iterator mới nhiều lần. Với nguồn dữ liệu bên ngoài, thiết kế có thể dùng `Supplier<Iterator<T>>` hoặc một phương thức mở lượt đọc mới để làm rõ ai chịu trách nhiệm tạo và đóng tài nguyên.

Nếu iterator giữ tài nguyên cần đóng, giao diện `Iterator<T>` chuẩn không có `close()`. Có thể thiết kế abstraction riêng kết hợp `Iterator<T>` với `AutoCloseable`, hoặc dùng `Stream` có vòng đời rõ ràng và đóng bằng `try-with-resources`. Vòng `for-each` không tự gọi `close()` khi kết thúc hoặc khi `break`.

## Các lỗi thường gặp khi triển khai Iterable<T>

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Quên triển khai `iterator()` | Lớp không thỏa hợp đồng `Iterable<T>`. | Override đúng phương thức và trả `Iterator<T>`. |
| Dùng raw type `Iterable` hoặc `Iterator` | Mất kiểm tra kiểu ở compile time, dễ phát sinh ép kiểu sai. | Dùng generic `Iterable<T>` và `Iterator<T>`. |
| Trả cùng một iterator cho mọi lời gọi | Không thể duyệt lại độc lập; vòng lặp lồng nhau can thiệp cursor. | Tạo iterator mới và giữ cursor bên trong iterator. |
| `hasNext()` tăng cursor | Gọi kiểm tra nhiều lần có thể bỏ qua phần tử. | `hasNext()` chỉ kiểm tra trạng thái hoặc lưu phần tử đọc trước vào bộ đệm. |
| `next()` trả về `null` khi hết | Không phân biệt được phần tử null hợp lệ với trạng thái kết thúc. | Ném `NoSuchElementException` khi hết. |
| Không công bố thứ tự duyệt | Client dựa vào thứ tự tình cờ của cấu trúc lưu trữ. | Ghi rõ thứ tự chèn, sắp xếp hoặc không bảo đảm. |
| Sửa collection trực tiếp trong vòng lặp | Có thể gây bỏ sót phần tử hoặc `ConcurrentModificationException`. | Dùng chính sách sửa đổi được công bố và API xóa phù hợp. |
| Cho rằng Iterable luôn duyệt lại được | Nguồn một lần có thể đã bị tiêu thụ hoặc đóng. | Công bố semantics một lần hoặc tạo nguồn mới cho mỗi iterator. |

## Kiểm thử hợp đồng Iterable<T>

Khi kiểm thử custom collection, hãy xác nhận cả nội dung lẫn cách tạo lượt duyệt:

| Trường hợp | Kỳ vọng |
|---|---|
| Collection rỗng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException`. |
| Collection có nhiều phần tử | `for-each` trả đủ phần tử theo thứ tự đã công bố. |
| Duyệt cùng collection hai lần | Mỗi lượt bắt đầu từ phần tử đầu nếu collection hỗ trợ duyệt lại. |
| Hai iterator cùng tồn tại | Cursor của chúng độc lập. |
| Duyệt lồng nhau | Vòng lặp trong không làm thay đổi vị trí của vòng lặp ngoài. |
| Thay đổi cấu trúc ngoài iterator | Hành vi tuân theo chính sách đã công bố. |
| Gọi `remove()` trên iterator chỉ đọc | Ném `UnsupportedOperationException`. |
| Phần tử null | Được duyệt như dữ liệu bình thường nếu collection cho phép null. |
| Gọi `next()` sau khi hết | Ném `NoSuchElementException`. |

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class CatalogTest {
    @Test
    void enhancedForUsesInsertionOrder() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");
        catalog.add("C");

        List<String> actual = new ArrayList<>();
        for (String item : catalog) {
            actual.add(item);
        }

        assertEquals(java.util.Arrays.asList("A", "B", "C"), actual);
    }

    @Test
    void iterableForEachUsesIteratorOrder() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");

        List<String> actual = new ArrayList<>();
        catalog.forEach(actual::add);

        assertEquals(java.util.Arrays.asList("A", "B"), actual);
    }

    @Test
    void eachIteratorStartsAtTheBeginning() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");

        assertEquals("A", catalog.iterator().next());
        assertEquals("A", catalog.iterator().next());
    }

    @Test
    void iteratorsHaveIndependentCursors() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");
        Iterator<String> first = catalog.iterator();
        Iterator<String> second = catalog.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void emptyIteratorReportsNoElements() {
        Catalog<String> catalog = new Catalog<>();
        Iterator<String> iterator = catalog.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void structuralChangeIsDetected() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        Iterator<String> iterator = catalog.iterator();
        catalog.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void readOnlyIteratorDoesNotSupportRemove() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        Iterator<String> iterator = catalog.iterator();
        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
```

Trong ví dụ trên, `Catalog` cho phép phần tử `null` vì `ArrayList` hỗ trợ null và phương thức `add` không từ chối giá trị đó. Nếu miền nghiệp vụ không cho phép null, hãy kiểm tra và từ chối ngay tại `add`, đồng thời bổ sung kiểm thử cho hợp đồng đó. Không dùng `null` để báo hết iterator.

## Kết luận

Triển khai `Iterable<T>` giúp tập hợp tùy chỉnh tham gia vào cơ chế duyệt chuẩn của Java. Tập hợp quản lý dữ liệu và tạo iterator; iterator giữ cursor và cung cấp từng phần tử; `for-each` dùng iterator để duyệt mà không để lộ cấu trúc lưu trữ. Với một collection có thể duyệt lại, mỗi lần gọi `iterator()` nên tạo trạng thái độc lập. Hãy công bố thứ tự, chính sách thay đổi dữ liệu và khả năng tái sử dụng; sau đó kiểm thử các lượt duyệt lặp lại, iterator đồng thời, tập hợp rỗng và các trạng thái biên.
