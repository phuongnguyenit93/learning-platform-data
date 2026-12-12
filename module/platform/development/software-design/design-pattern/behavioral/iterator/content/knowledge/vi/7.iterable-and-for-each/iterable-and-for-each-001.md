# Vai trò của `Iterable<T>` và phương thức `iterator()`

Trong Java, `Iterable<T>` là hợp đồng dành cho một đối tượng có thể cung cấp lượt duyệt qua các phần tử kiểu `T`. Phương thức `iterator()` tạo và trả về một `Iterator<T>`, đối tượng chịu trách nhiệm giữ vị trí hiện tại trong lượt duyệt. Nhờ tách hai vai trò này, một collection có thể cung cấp cách duyệt chuẩn mà client không cần truy cập cấu trúc lưu trữ bên trong.

`Iterable<T>` thường được triển khai bởi collection có thể duyệt nhiều lần, còn `Iterator<T>` đại diện cho một lượt duyệt cụ thể. Với collection có thể tái sử dụng, mỗi lần gọi `iterator()` nên trả về một iterator mới có trạng thái độc lập. Quy ước này cho phép nhiều client duyệt cùng một collection mà không làm dịch chuyển cursor của nhau.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của `Iterable<T>` và phương thức `iterator()`.
- Phân biệt trách nhiệm của `Iterable<T>` với `Iterator<T>`.
- Mô tả cách vòng lặp `for-each` hoạt động với một đối tượng `Iterable<T>`.
- Thiết kế custom collection cung cấp iterator mới cho mỗi lượt duyệt.
- Giải thích trạng thái độc lập giữa các iterator và chính sách khi collection thay đổi.
- Viết kiểm thử cho khả năng duyệt lặp lại, thứ tự và các trường hợp biên.

## Iterable<T> là gì?

`Iterable<T>` thuộc `java.lang` và định nghĩa hợp đồng tối thiểu để một đối tượng có thể được duyệt bằng vòng lặp enhanced `for`:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
}
```

Đoạn khai báo trên thể hiện quan hệ kiểu: nếu một đối tượng triển khai `Iterable<String>`, phương thức `iterator()` của nó phải cung cấp `Iterator<String>`. Client nhận được phần tử đúng kiểu `String` mà không cần ép kiểu thủ công.

Các collection trong Java như `List<T>`, `Set<T>` và `Queue<T>` triển khai `Iterable<T>` thông qua hệ phân cấp `Collection<T>`. Vì thế, client có thể duyệt chúng bằng cùng một cú pháp:

```java
List<String> names = List.of("An", "Bình", "Chi");

for (String name : names) {
    System.out.println(name);
}
```

Client chỉ cần biết đối tượng có thể cung cấp iterator. Nó không cần biết collection dùng mảng, danh sách liên kết, bảng băm hay cấu trúc nào khác.

## Phân biệt Iterable<T> và Iterator<T>

Hai giao diện liên quan nhưng đảm nhiệm hai trách nhiệm khác nhau:

| Thành phần | Vai trò | Trạng thái được giữ |
|---|---|---|
| `Iterable<T>` | Đại diện cho nguồn phần tử có thể cung cấp iterator | Thông thường không giữ cursor của một lượt duyệt |
| `iterator()` | Điểm tạo hoặc lấy iterator cho lượt duyệt | Quyết định cách khởi tạo lượt duyệt |
| `Iterator<T>` | Thực hiện một lượt duyệt tuần tự | Giữ vị trí hiện tại và trạng thái liên quan |
| Client | Yêu cầu phần tử tiếp theo và xử lý chúng | Có thể giữ một hoặc nhiều iterator riêng |

`Iterator<T>` có các thao tác cốt lõi:

- `boolean hasNext()`: trả về `true` nếu còn phần tử để lấy.
- `T next()`: trả về phần tử tiếp theo; nếu đã hết phần tử thì ném `NoSuchElementException`.
- `void remove()`: thao tác tùy chọn để xóa phần tử vừa được trả về. Implementation không hỗ trợ xóa có thể ném `UnsupportedOperationException`.
- `forEachRemaining(Consumer<? super T> action)`: xử lý các phần tử còn lại theo thứ tự duyệt.

Có thể hình dung mối quan hệ như sau:

```mermaid
flowchart LR
    A[Client] -->|yêu cầu iterator| B[Iterable<T>]
    B -->|iterator()| C[Iterator<T>]
    A -->|hasNext() / next()| C
    C -->|trả về T| A
```

Một collection có thể tồn tại lâu hơn nhiều lượt duyệt. Mỗi iterator biểu diễn một tiến trình duyệt riêng, thường bắt đầu từ phần tử đầu tiên theo quy tắc của collection.

## Hợp đồng của phương thức iterator()

Phương thức `iterator()` là điểm kết nối giữa collection và client. Khi thiết kế custom collection, cần xác định rõ:

1. Iterator bắt đầu ở đâu: đầu danh sách, phần tử có độ ưu tiên cao nhất hay vị trí được chọn.
2. Thứ tự phần tử: theo thứ tự thêm vào, theo khóa, theo thời gian hay theo quy tắc miền nghiệp vụ.
3. Chính sách thay đổi: lượt duyệt có fail-fast, snapshot hay quan sát thay đổi theo hợp đồng live.
4. Quyền sửa đổi: iterator có hỗ trợ `remove()` hay chỉ cho phép đọc.
5. Tính tái sử dụng: mỗi lần gọi `iterator()` có tạo lượt duyệt mới hay nguồn chỉ dùng một lần.

Đối với collection thông thường có thể duyệt lặp lại, thiết kế nên tạo iterator mới mỗi lần gọi:

```java
Iterator<T> first = collection.iterator();
Iterator<T> second = collection.iterator();
```

Hai iterator này nên có cursor độc lập. Nếu client A đã đọc phần tử đầu tiên, client B vẫn có thể bắt đầu từ phần tử đầu tiên của lượt duyệt riêng.

Cần phân biệt quy ước thiết kế với điều mà kiểu giao diện bắt buộc. Hợp đồng `Iterable<T>` yêu cầu phương thức `iterator()` trả về một iterator, nhưng bản thân giao diện không diễn đạt một bảo đảm phổ quát rằng mọi implementation đều phải tạo iterator mới, độc lập hoặc có thể duyệt nhiều lần. Một số nguồn dữ liệu dạng stream có thể chỉ dùng được một lần. Vì vậy, custom collection có thể tái sử dụng nên công bố và kiểm thử rõ chính sách trả iterator mới.

## Vòng lặp for-each hoạt động như thế nào?

Với một đối tượng triển khai `Iterable<T>`, vòng lặp enhanced `for` sử dụng `iterator()`, sau đó gọi `hasNext()` và `next()` cho đến khi hết phần tử.

Ví dụ:

```java
for (String name : names) {
    System.out.println(name);
}
```

Có thể hiểu vòng lặp trên thông qua dạng tương đương về mặt ý nghĩa:

```java
for (Iterator<String> iterator = names.iterator();
     iterator.hasNext(); ) {
    String name = iterator.next();
    System.out.println(name);
}
```

Trình biên dịch chuyển vòng lặp enhanced `for` trên `Iterable` thành thao tác dùng iterator. Biểu thức nguồn được đánh giá để lấy iterator cho vòng lặp; mỗi vòng lặp có iterator riêng. Cú pháp này giúp client tập trung vào xử lý phần tử thay vì tự quản lý cursor.

Mảng cũng dùng được với enhanced `for`, nhưng cơ chế dịch của mảng dựa trên chỉ số và độ dài mảng, không gọi `Iterable.iterator()`. Nội dung bài này tập trung vào trường hợp nguồn duyệt triển khai `Iterable<T>`.

### Iterable.forEach()

Từ Java 8, `Iterable<T>` còn có phương thức mặc định `forEach(Consumer<? super T> action)`. Phương thức này áp dụng hành động cho từng phần tử theo thứ tự iterator cung cấp:

```java
names.forEach(name -> System.out.println(name.toUpperCase()));
```

Mỗi lần gọi `forEach` thực hiện một lượt duyệt. Với custom collection có thể tái sử dụng, lời gọi lặp lại phải tuân theo chính sách iterator đã công bố. Nếu nguồn chỉ dùng một lần, client cần biết điều đó trước khi gọi lại.

Ở phía iterator, `forEachRemaining(action)` xử lý các phần tử còn lại từ vị trí cursor hiện tại. Khi phương thức này hoàn tất, iterator đã tiêu thụ hết phần còn lại của lượt duyệt.

## Thiết kế custom collection có thể duyệt nhiều lần

Ví dụ sau định nghĩa `Playlist<T>`, một collection đơn giản lưu các mục theo thứ tự thêm vào. Lớp triển khai `Iterable<T>`, cung cấp phương thức thêm phần tử và chỉ trả iterator đọc. Mỗi lần gọi `iterator()` tạo một iterator mới.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class Playlist<T> implements Iterable<T> {
    private final List<T> items = new ArrayList<>();

    public void add(T item) {
        items.add(Objects.requireNonNull(item, "item"));
    }

    public int size() {
        return items.size();
    }

    @Override
    public Iterator<T> iterator() {
        return Collections.unmodifiableList(items).iterator();
    }
}
```

Một số quyết định trong ví dụ:

- `Playlist<T>` triển khai `Iterable<T>`, nên có thể dùng trong vòng lặp `for-each`.
- Danh sách nội bộ là `private`; client không thể truy cập trực tiếp để phá vỡ cấu trúc.
- `iterator()` tạo iterator mới trên wrapper không cho phép sửa đổi. Cursor của iterator được tạo độc lập ở đầu danh sách.
- `remove()` trên iterator ném `UnsupportedOperationException`, vì thay đổi playlist phải đi qua API của collection.
- Wrapper không tạo snapshot dữ liệu. Iterator đọc trên danh sách nền và có hành vi fail-fast của iterator `ArrayList` khi phát hiện thay đổi cấu trúc ngoài iterator.

Việc trả iterator mới giúp hai lượt duyệt giữ trạng thái riêng. Tuy nhiên, trạng thái cursor độc lập không có nghĩa là dữ liệu nền được sao chép hoặc an toàn khi nhiều luồng cùng sửa. Nếu playlist bị thay đổi cấu trúc trong khi một iterator đang hoạt động, iterator đó có thể ném `ConcurrentModificationException`. Cơ chế fail-fast là phát hiện lỗi theo nỗ lực tốt nhất, không phải đồng bộ hóa.

## Tái sử dụng lượt duyệt và trạng thái độc lập

Xét playlist có ba mục A, B và C. Hai iterator được tạo từ cùng playlist:

```java
Playlist<String> playlist = new Playlist<>();
playlist.add("A");
playlist.add("B");
playlist.add("C");

Iterator<String> first = playlist.iterator();
Iterator<String> second = playlist.iterator();

System.out.println(first.next());  // A
System.out.println(first.next());  // B
System.out.println(second.next()); // A
```

Sau hai lần gọi `next()` trên `first`, cursor của `first` đang ở C. Cursor của `second` vẫn ở A vì hai iterator không dùng chung trạng thái duyệt.

Tương tự, một collection có thể được duyệt lại bằng vòng lặp thứ hai:

```java
for (String item : playlist) {
    System.out.println(item);
}

for (String item : playlist) {
    System.out.println(item);
}
```

Mỗi vòng lặp gọi `playlist.iterator()` để lấy iterator cho lượt đó. Đây là hành vi mong muốn của một collection thông thường có thể tái sử dụng.

Không nên lưu một iterator dùng chung trong field rồi trả lại chính đối tượng đó mỗi lần:

```java
// Thiết kế dễ gây lỗi: mọi client dùng chung cursor.
private Iterator<T> sharedIterator;

@Override
public Iterator<T> iterator() {
    return sharedIterator;
}
```

Khi đó, một client đọc phần tử sẽ làm thay đổi vị trí mà client khác nhìn thấy. Sau khi một lượt duyệt kết thúc, lượt sau có thể nhận iterator đã cạn. Hãy lưu dữ liệu trong collection và tạo trạng thái iterator riêng cho từng lượt duyệt.

## Thay đổi collection trong khi duyệt

Việc iterator mới có cursor độc lập không quyết định cách nó phản ứng với thay đổi dữ liệu. Chính sách này phụ thuộc implementation:

| Chính sách | Hành vi thường gặp | Điều cần công bố |
|---|---|---|
| Fail-fast | Một số thay đổi cấu trúc ngoài iterator có thể khiến thao tác tiếp theo ném `ConcurrentModificationException` | Những thao tác nào làm iterator mất hiệu lực |
| Snapshot | Iterator duyệt bản sao các phần tử tại thời điểm tạo | Bản sao nông hay sâu; dữ liệu mới không xuất hiện trong lượt hiện tại |
| Live | Iterator đọc dữ liệu nền theo trạng thái hiện tại | Thay đổi thêm/xóa ảnh hưởng đến lượt đang chạy ra sao |
| Weakly consistent | Iterator của một số collection concurrent quan sát dữ liệu đồng thời theo hợp đồng riêng | Có thể thấy phần tử mới, bỏ qua phần tử nào và có bảo đảm thứ tự gì |

Ví dụ `Playlist<T>` ở trên dùng iterator của `ArrayList` thông qua wrapper không sửa đổi. Thêm một mục vào playlist sau khi iterator được tạo có thể khiến thao tác `next()` tiếp theo ném `ConcurrentModificationException`. Không nên dựa vào ngoại lệ này để điều phối nhiều luồng; nếu cần truy cập đồng thời, hãy thiết kế đồng bộ hóa hoặc chọn cấu trúc dữ liệu concurrent có hợp đồng phù hợp.

Nếu muốn mỗi lượt duyệt có dữ liệu ổn định, có thể thay cách tạo iterator bằng snapshot:

```java
@Override
public Iterator<T> iterator() {
    return List.copyOf(items).iterator();
}
```

Cách này cần import `java.util.List`, tạo bản sao không sửa đổi tại thời điểm gọi `iterator()`, và không phản ánh thêm/xóa sau đó. `List.copyOf` từ chối phần tử `null`; nếu collection cần cho phép `null`, phải chọn cách tạo snapshot khác. Snapshot của danh sách đối tượng cũng thường là bản sao nông.

## Kiểm thử custom Iterable bằng JUnit 5

Kiểm thử nên xác nhận hành vi mà collection công bố, đặc biệt là thứ tự duyệt, khả năng duyệt lại và tính độc lập giữa các iterator.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class PlaylistTest {
    @Test
    void enhancedForVisitsItemsInInsertionOrder() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        playlist.add("B");
        playlist.add("C");

        List<String> actual = new ArrayList<>();
        for (String item : playlist) {
            actual.add(item);
        }

        assertEquals(List.of("A", "B", "C"), actual);
    }

    @Test
    void eachIteratorHasAnIndependentCursor() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        playlist.add("B");

        Iterator<String> first = playlist.iterator();
        Iterator<String> second = playlist.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void collectionCanBeTraversedMoreThanOnce() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        playlist.add("B");

        List<String> firstPass = new ArrayList<>();
        List<String> secondPass = new ArrayList<>();
        playlist.forEach(firstPass::add);
        playlist.forEach(secondPass::add);

        assertEquals(List.of("A", "B"), firstPass);
        assertEquals(firstPass, secondPass);
    }

    @Test
    void emptyIteratorHasNoNextElement() {
        Playlist<String> playlist = new Playlist<>();
        Iterator<String> iterator = playlist.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorDoesNotAllowRemoval() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        Iterator<String> iterator = playlist.iterator();
        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(1, playlist.size());
    }

    @Test
    void structuralChangeIsDetectedByAnExistingIterator() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        Iterator<String> iterator = playlist.iterator();

        playlist.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void hasNextCanBeCalledRepeatedlyWithoutAdvancing() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        Iterator<String> iterator = playlist.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
```

Các kiểm thử trên bao phủ những hợp đồng quan trọng:

| Kiểm thử | Điều được xác nhận |
|---|---|
| `enhancedForVisitsItemsInInsertionOrder` | `for-each` nhận đúng phần tử và đúng thứ tự |
| `eachIteratorHasAnIndependentCursor` | Hai iterator không chia sẻ cursor |
| `collectionCanBeTraversedMoreThanOnce` | Collection tạo được lượt duyệt mới khi gọi lại `forEach` |
| `emptyIteratorHasNoNextElement` | Iterator rỗng trả `false` và `next()` ném ngoại lệ đúng |
| `iteratorDoesNotAllowRemoval` | API iterator chỉ đọc không cho xóa phần tử |
| `structuralChangeIsDetectedByAnExistingIterator` | Thay đổi cấu trúc được iterator nền phát hiện theo chính sách fail-fast |
| `hasNextCanBeCalledRepeatedlyWithoutAdvancing` | `hasNext()` không làm thay đổi cursor |

## Lỗi thiết kế thường gặp

- **Nhầm Iterable với Iterator:** collection là nguồn cung cấp lượt duyệt; iterator mới giữ cursor của một lượt cụ thể.
- **Trả về cùng iterator dùng chung:** các client can thiệp vị trí của nhau và lượt duyệt tiếp theo có thể đã cạn.
- **Để lộ collection nội bộ:** client có thể thay đổi dữ liệu ngoài các quy tắc mà custom collection muốn bảo vệ.
- **Không công bố khả năng duyệt lại:** nguồn dữ liệu một lần có thể không hoạt động như collection có thể duyệt lặp lại.
- **Giả định mọi iterator đều cho phép remove:** đây là thao tác tùy chọn; implementation có thể ném `UnsupportedOperationException`.
- **Coi fail-fast là thread-safe:** `ConcurrentModificationException` không thay thế khóa hoặc cấu trúc dữ liệu đồng thời.
- **Không kiểm thử vòng lặp thứ hai:** một collection dùng chung iterator có thể vượt qua lượt đầu nhưng thất bại khi client duyệt lại.

## Ghi nhớ

`Iterable<T>` xác định một đối tượng có thể cung cấp iterator thông qua `iterator()`; `Iterator<T>` giữ trạng thái của một lượt duyệt và cung cấp các thao tác lấy phần tử. Vòng lặp `for-each` trên Iterable sử dụng iterator ở phía sau, vì vậy custom collection chỉ cần triển khai hợp đồng này để hỗ trợ cú pháp duyệt chuẩn. Với collection có thể tái sử dụng, hãy tạo iterator mới có cursor độc lập cho mỗi lần gọi, giữ kín dữ liệu nội bộ và công bố rõ chính sách khi collection thay đổi.