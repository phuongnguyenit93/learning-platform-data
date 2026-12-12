# Kiểm thử tập hợp rỗng, một phần tử và nhiều phần tử

*Chương: Kiểm thử hợp đồng và các trường hợp biên*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Một iterator có thể hoạt động đúng với danh sách thông thường nhưng vẫn có lỗi ở những trường hợp biên: tập hợp rỗng, chỉ có một phần tử, hoặc có nhiều phần tử liên tiếp.

Kiểm thử ba tình huống này giúp xác minh hợp đồng cơ bản của `Iterator<E>`: `hasNext()` phản ánh đúng khả năng đọc tiếp, `next()` trả về đúng phần tử và tiến trạng thái duyệt, còn khi hết phần tử thì `next()` ném `NoSuchElementException`. Bài học cũng trình bày cách kiểm thử thứ tự, nhiều lượt duyệt, thao tác xóa tùy chọn và cách tránh những assertion phụ thuộc vào chi tiết triển khai.

Các đoạn kiểm thử sử dụng JUnit 5. Một số ví dụ dùng `List.of(...)`, được hỗ trợ từ Java 9; nếu dự án dùng Java 8, có thể thay bằng `Arrays.asList(...)` hoặc `Collections.singletonList(...)` tùy trường hợp.

## 1. Xác định hợp đồng cần kiểm thử

Trước khi viết test, hãy xác định hành vi quan sát được từ phía client. Với `Iterator<E>`, các quy tắc cốt lõi gồm:

- `hasNext()` trả `true` khi còn phần tử để đọc và `false` khi đã hết.
- Gọi `hasNext()` nhiều lần không làm iterator tiêu thụ phần tử hoặc tiến con trỏ.
- `next()` trả phần tử kế tiếp và chuyển trạng thái duyệt sang phần tử tiếp theo.
- Khi không còn phần tử, gọi `next()` phải ném `NoSuchElementException`.
- Iterator trả các phần tử theo thứ tự mà nguồn dữ liệu cam kết. Giao diện `Iterator` không tự sắp xếp dữ liệu.
- `remove()` là thao tác tùy chọn; khả năng xóa và quy tắc trạng thái phải được kiểm thử theo hợp đồng của implementation.

Với một nguồn có thứ tự xác định như `ArrayList`, ta có thể so sánh toàn bộ chuỗi phần tử thực tế với chuỗi mong đợi. Với nguồn không bảo đảm thứ tự như `HashSet`, test không được yêu cầu một thứ tự cụ thể.

## 2. Kiểm thử tập hợp rỗng

Tập hợp rỗng là trường hợp biên đầu tiên. Iterator vẫn phải được tạo thành công, nhưng không có phần tử nào có thể được đọc.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class EmptyIteratorTest {
    @Test
    void emptySourceHasNoNextElement() {
        Iterator<String> cursor = Collections.<String>emptyList().iterator();

        assertNotNull(cursor);
        assertFalse(cursor.hasNext());
        assertFalse(cursor.hasNext()); // kiểm tra không làm thay đổi trạng thái
        assertThrows(NoSuchElementException.class, cursor::next);
        assertFalse(cursor.hasNext());
    }
}
```

Test xác minh bốn điều: `iterator()` trả về iterator hợp lệ, `hasNext()` luôn là `false`, gọi lặp lại `hasNext()` không tạo ra phần tử, và `next()` báo hết phần tử bằng ngoại lệ đúng loại.

Không nên kiểm tra thông điệp của `NoSuchElementException` nếu API không cam kết nội dung thông điệp. Loại ngoại lệ và hành vi hết phần tử mới là phần của hợp đồng cần xác minh.

## 3. Kiểm thử tập hợp có đúng một phần tử

Với một phần tử, iterator cần chuyển từ trạng thái còn phần tử sang trạng thái hết sau đúng một lần gọi `next()`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class SingleElementIteratorTest {
    @Test
    void returnsTheOnlyElementExactlyOnce() {
        Iterator<String> cursor = Collections.singletonList("only").iterator();

        assertTrue(cursor.hasNext());
        assertTrue(cursor.hasNext()); // gọi lại không tiêu thụ phần tử

        assertEquals("only", cursor.next());

        assertFalse(cursor.hasNext());
        assertFalse(cursor.hasNext());
        assertThrows(NoSuchElementException.class, cursor::next);
    }
}
```

Trường hợp này thường phát hiện lỗi ở iterator tự cài đặt, chẳng hạn `hasNext()` dùng điều kiện `index < size - 1` khiến phần tử cuối bị bỏ qua. Một lỗi khác là `next()` không cập nhật trạng thái, dẫn đến trả cùng phần tử nhiều lần.

Hãy kiểm tra cả trước và sau khi đọc. Chỉ kiểm tra `next()` trả đúng giá trị chưa đủ để chứng minh iterator xử lý đúng trạng thái hết phần tử.

## 4. Kiểm thử tập hợp có nhiều phần tử

Với nhiều phần tử, test cần xác minh không bỏ sót, không lặp ngoài ý muốn và giữ đúng thứ tự đã cam kết. Có thể thu thập toàn bộ kết quả vào một danh sách rồi so sánh với danh sách mong đợi.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class MultipleElementIteratorTest {
    @Test
    void visitsEveryElementInListOrder() {
        List<Integer> source = Arrays.asList(10, 20, 30, 40);
        Iterator<Integer> cursor = source.iterator();
        List<Integer> actual = new ArrayList<>();

        while (cursor.hasNext()) {
            assertTrue(cursor.hasNext());
            actual.add(cursor.next());
        }

        assertEquals(Arrays.asList(10, 20, 30, 40), actual);
        assertFalse(cursor.hasNext());
    }
}
```

Việc so sánh toàn bộ danh sách kết quả giúp phát hiện đồng thời nhiều lỗi:

- Phần tử đầu hoặc cuối không được trả về.
- Một phần tử bị trả về hai lần.
- Iterator tiến quá một vị trí sau mỗi lần `next()`.
- Thứ tự duyệt không khớp hợp đồng của `List`.

Nếu chỉ đếm số lần gọi `next()`, test có thể bỏ sót trường hợp một phần tử bị lặp trong khi một phần tử khác bị bỏ qua. So sánh chuỗi giá trị thực tế chặt chẽ hơn.

## 5. Tách thao tác đọc khỏi thao tác kiểm tra hasNext

`hasNext()` có nhiệm vụ kiểm tra khả năng đọc tiếp, không tiêu thụ phần tử. Một iterator tự cài đặt có thể mắc lỗi nếu mỗi lần gọi `hasNext()` đều tăng chỉ số hoặc lấy phần tử khỏi hàng đợi.

Ví dụ test riêng cho tính ổn định của `hasNext()`:

```java
@Test
void repeatedHasNextDoesNotSkipElements() {
    Iterator<String> cursor = Arrays.asList("A", "B").iterator();

    assertTrue(cursor.hasNext());
    assertTrue(cursor.hasNext());
    assertTrue(cursor.hasNext());
    assertEquals("A", cursor.next());

    assertTrue(cursor.hasNext());
    assertTrue(cursor.hasNext());
    assertEquals("B", cursor.next());

    assertFalse(cursor.hasNext());
}
```

Test này cố ý gọi `hasNext()` nhiều lần trước mỗi lần `next()`. Nếu iterator tiêu thụ dữ liệu trong `hasNext()`, phần tử đầu tiên hoặc phần tử tiếp theo sẽ bị bỏ qua và assertion thất bại.

## 6. Kiểm thử hành vi sau khi hết phần tử

Hợp đồng của `Iterator` yêu cầu `next()` ném `NoSuchElementException` khi không còn phần tử. Không nên kiểm tra chỉ một lần rồi kết luận trạng thái iterator luôn đúng. Có thể kiểm tra lặp lại sau khi đã đi hết:

```java
@Test
void nextKeepsReportingExhaustion() {
    Iterator<Integer> cursor = Collections.singletonList(7).iterator();

    assertEquals(Integer.valueOf(7), cursor.next());
    assertFalse(cursor.hasNext());
    assertThrows(NoSuchElementException.class, cursor::next);
    assertFalse(cursor.hasNext());
    assertThrows(NoSuchElementException.class, cursor::next);
}
```

Một iterator đã hết không tự quay lại đầu. Nếu cần lượt duyệt mới, client yêu cầu một iterator mới từ `Iterable` hoặc collection theo hợp đồng của nguồn dữ liệu.

## 7. Kiểm thử Iterable tạo lượt duyệt mới

Với một collection hoặc `Iterable` được thiết kế để hỗ trợ nhiều lượt duyệt độc lập, mỗi lần gọi `iterator()` cần tạo trạng thái duyệt mới. Có thể kiểm tra bằng hai iterator được tạo từ cùng nguồn:

```java
@Test
void separateIteratorsStartTheirOwnTraversal() {
    Iterable<String> source = () -> Arrays.asList("first", "second").iterator();

    Iterator<String> first = source.iterator();
    Iterator<String> second = source.iterator();

    assertEquals("first", first.next());
    assertEquals("first", second.next());
    assertEquals("second", first.next());
    assertEquals("second", second.next());
}
```

Ở ví dụ này, lambda trả về iterator mới mỗi lần được gọi. Tiến `first` không làm `second` tiến theo. Khi kiểm thử một `Iterable` tùy chỉnh, chỉ nên yêu cầu tính độc lập nếu hợp đồng của lớp đó cam kết hỗ trợ nhiều lượt duyệt độc lập; một số nguồn dữ liệu một lần (one-shot) có thể có chính sách khác và cần mô tả rõ.

## 8. Kiểm thử thứ tự theo hợp đồng của nguồn

Iterator trả phần tử theo thứ tự mà collection công bố. Do đó, cùng một kiểu giao diện `Iterator<E>` có thể có những bảo đảm thứ tự khác nhau:

| Nguồn | Cách kiểm thử phù hợp |
|---|---|
| `ArrayList` | So sánh chính xác danh sách phần tử theo thứ tự chỉ số |
| `LinkedHashSet` | So sánh thứ tự gặp theo hợp đồng liên kết/thêm vào |
| `TreeSet` | So sánh theo thứ tự tự nhiên hoặc `Comparator` |
| `EnumSet` | So sánh theo thứ tự khai báo enum |
| `HashSet` | Kiểm tra tập phần tử, không yêu cầu một thứ tự cụ thể |

Ví dụ, test thứ tự cho `LinkedHashSet`:

```java
@Test
void linkedHashSetPreservesEncounterOrder() {
    Set<String> source = new LinkedHashSet<>();
    source.add("red");
    source.add("blue");
    source.add("green");

    List<String> actual = new ArrayList<>();
    source.iterator().forEachRemaining(actual::add);

    assertEquals(Arrays.asList("red", "blue", "green"), actual);
}
```

Với `HashSet`, hãy so sánh theo nội dung không phụ thuộc thứ tự:

```java
@Test
void hashSetContainsExpectedElementsWithoutOrderAssumption() {
    Set<String> source = new HashSet<>(
        Arrays.asList("red", "blue", "green")
    );

    assertEquals(
        new HashSet<>(Arrays.asList("red", "blue", "green")),
        source
    );
}
```

Không chuyển kết quả `HashSet` thành `List` rồi so sánh với một thứ tự cố định. Làm vậy sẽ khiến test phụ thuộc vào thứ tự mà API không cam kết và có thể thất bại khi môi trường hoặc dữ liệu thay đổi.

## 9. Kiểm thử phần tử trùng lặp và null

Iterator không tự loại bỏ phần tử trùng lặp. Nếu nguồn là `List`, các giá trị lặp lại phải được trả về theo đúng số lần xuất hiện và thứ tự trong danh sách:

```java
@Test
void listIteratorPreservesDuplicateValues() {
    List<String> source = Arrays.asList("A", "B", "A");
    List<String> actual = new ArrayList<>();
    source.iterator().forEachRemaining(actual::add);

    assertEquals(Arrays.asList("A", "B", "A"), actual);
}
```

Khả năng chứa `null` phụ thuộc collection. `ArrayList` cho phép `null`, trong khi `List.of(...)` không cho phép. Nếu API của nguồn cho phép `null`, hãy kiểm tra iterator trả `null` như một phần tử bình thường và vẫn tiến đúng trạng thái:

```java
@Test
void iteratorCanReturnNullWhenSourceAllowsIt() {
    List<String> source = new ArrayList<>();
    source.add(null);

    Iterator<String> cursor = source.iterator();
    assertTrue(cursor.hasNext());
    assertNull(cursor.next());
    assertFalse(cursor.hasNext());
}
```

Không dùng `null` để biểu thị “hết phần tử” trong một iterator nếu nguồn có thể chứa `null`. Trạng thái hết phần tử được biểu diễn bằng `hasNext()` và ngoại lệ `NoSuchElementException` từ `next()`.

## 10. Kiểm thử remove theo trạng thái và khả năng hỗ trợ

`Iterator.remove()` là thao tác tùy chọn. Khi được hỗ trợ, nó xóa phần tử được trả về gần nhất bởi `next()`. Một số trạng thái cần kiểm tra:

- Gọi `remove()` trước lần `next()` đầu tiên phải ném `IllegalStateException`.
- Sau một lần `next()`, gọi `remove()` xóa phần tử vừa trả về.
- Gọi `remove()` hai lần liên tiếp mà không có lần `next()` mới phải ném `IllegalStateException`.
- Nếu nguồn không hỗ trợ sửa đổi, `remove()` ném `UnsupportedOperationException`.

Ví dụ với `ArrayList` có hỗ trợ xóa:

```java
@Test
void removeDeletesTheLastReturnedElement() {
    List<String> source = new ArrayList<>(Arrays.asList("remove", "keep"));
    Iterator<String> cursor = source.iterator();

    assertThrows(IllegalStateException.class, cursor::remove);
    assertEquals("remove", cursor.next());
    cursor.remove();
    assertEquals(Arrays.asList("keep"), source);
    assertThrows(IllegalStateException.class, cursor::remove);
    assertEquals("keep", cursor.next());
}
```

Ví dụ với danh sách không sửa đổi:

```java
@Test
void removeIsUnsupportedForUnmodifiableList() {
    List<String> source = Collections.unmodifiableList(
        new ArrayList<>(Collections.singletonList("fixed"))
    );
    Iterator<String> cursor = source.iterator();

    assertEquals("fixed", cursor.next());
    assertThrows(UnsupportedOperationException.class, cursor::remove);
}
```

Không nên viết một test tổng quát cho mọi `Iterator` mà mặc định `remove()` luôn hoạt động. Trước hết, xác định API có cam kết hỗ trợ xóa hay không.

## 11. Một bộ kiểm thử hợp đồng có thể tái sử dụng

Nếu có nhiều collection cần kiểm tra cùng một hành vi duyệt, có thể viết helper nhận `Iterable<T>` và chuỗi phần tử mong đợi. Helper sau kiểm tra việc duyệt hết nguồn, tính ổn định của `hasNext()` và hành vi sau khi hết:

```java
static <T> void assertIteratorSequence(
        Iterable<T> source,
        List<T> expected) {
    Iterator<T> cursor = source.iterator();
    List<T> actual = new ArrayList<>();

    while (cursor.hasNext()) {
        assertTrue(cursor.hasNext());
        actual.add(cursor.next());
    }

    assertEquals(expected, actual);
    assertFalse(cursor.hasNext());
    assertThrows(NoSuchElementException.class, cursor::next);
}
```

Sử dụng helper cho ba trường hợp:

```java
@Test
void contractForEmptySingleAndMultipleSources() {
    assertIteratorSequence(Collections.<String>emptyList(), Collections.emptyList());
    assertIteratorSequence(Collections.singletonList("one"), Collections.singletonList("one"));
    assertIteratorSequence(
        Arrays.asList("one", "two", "three"),
        Arrays.asList("one", "two", "three")
    );
}
```

Helper này phù hợp với nguồn có thứ tự xác định. Với `HashSet`, hãy dùng helper kiểm tra tập hợp hoặc truyền một chuỗi mong đợi được xác định theo đúng hợp đồng của nguồn, thay vì giả định thứ tự.

## 12. Tránh các assertion dễ gây test mong manh

Một test iterator tốt tập trung vào hành vi công khai. Tránh những kiểm tra sau nếu API không cam kết:

- Không khẳng định iterator của `HashSet` trả phần tử theo thứ tự cụ thể.
- Không kiểm tra tên lớp iterator nội bộ hoặc trường `modCount`.
- Không yêu cầu mọi iterator đều hỗ trợ `remove()`.
- Không yêu cầu `ConcurrentModificationException` xuất hiện trong mọi tình huống thay đổi collection; fail-fast chỉ là best-effort.
- Không kiểm tra thông điệp ngoại lệ nếu tài liệu API không quy định thông điệp đó.
- Không dùng một iterator đã tiêu thụ hết cho test khác; tạo iterator mới để mỗi test có trạng thái ban đầu rõ ràng.

Đối với collection đồng thời, cần kiểm thử theo chính sách riêng: weakly consistent không hứa một ảnh chụp nguyên tử, còn snapshot không phản ánh cập nhật sau thời điểm tạo iterator. Những test đó nên tách khỏi bộ kiểm thử cơ bản cho collection thông thường.

## 13. Ma trận trường hợp biên

| Tình huống | `hasNext()` | `next()` | Assertion quan trọng |
|---|---|---|---|
| Rỗng | `false` ngay từ đầu | Ném `NoSuchElementException` | Gọi `hasNext()` lặp lại vẫn `false` |
| Một phần tử, trước khi đọc | `true` | Trả đúng phần tử duy nhất | Gọi `hasNext()` nhiều lần không tiêu thụ phần tử |
| Một phần tử, sau khi đọc | `false` | Ném `NoSuchElementException` | Phần tử chỉ được trả một lần |
| Nhiều phần tử | `true` cho đến phần tử cuối | Trả từng phần tử theo thứ tự nguồn | Không bỏ sót, không lặp, đúng thứ tự đã cam kết |
| Đã duyệt hết | `false` | Ném `NoSuchElementException` | Trạng thái hết tiếp tục được giữ |
| Nguồn có giá trị trùng | Theo số phần tử còn lại | Trả từng lần xuất hiện | Không tự loại trùng ngoài hợp đồng nguồn |
| Nguồn cho phép `null` | `true` nếu `null` còn ở phía trước | Có thể trả `null` | Không nhầm `null` với trạng thái hết |
| Gọi `remove()` sai trạng thái | Không quyết định hành vi này | Tùy trạng thái trước đó | `IllegalStateException` hoặc `UnsupportedOperationException` theo hợp đồng |

## Kết luận

Kiểm thử tập hợp rỗng, một phần tử và nhiều phần tử xác minh phần cốt lõi của hợp đồng Iterator: trạng thái `hasNext()` chính xác, `next()` trả đúng từng phần tử và báo `NoSuchElementException` khi đã hết. Hãy so sánh toàn bộ chuỗi kết quả khi nguồn có thứ tự xác định, kiểm tra theo thành viên khi thứ tự không được bảo đảm, và tách riêng các hành vi tùy chọn như `remove()`. Bộ kiểm thử bám vào hợp đồng công khai sẽ phát hiện lỗi ở các trường hợp biên mà không phụ thuộc vào chi tiết triển khai của collection.
