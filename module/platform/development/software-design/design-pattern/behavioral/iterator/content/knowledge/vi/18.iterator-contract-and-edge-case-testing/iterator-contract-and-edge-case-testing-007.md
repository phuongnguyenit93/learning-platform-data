# Kiểm thử xóa đầu, giữa, cuối mà không bỏ sót hoặc lặp phần tử

Khi một iterator cho phép xóa phần tử trong lúc duyệt, phép xóa phải phối hợp đúng với vị trí duyệt hiện tại. Một lỗi thường gặp là xóa phần tử khỏi danh sách nhưng vẫn tăng chỉ số như trước; phần tử kế tiếp dịch sang vị trí vừa xóa và bị bỏ qua. Một lỗi khác là sửa collection trực tiếp trong vòng lặp đang dùng iterator, khiến iterator mất đồng bộ với nguồn và có thể ném `ConcurrentModificationException`.

Trong mẫu Iterator, mã sử dụng chỉ cần gọi `hasNext()`, `next()` và thao tác xóa được iterator hỗ trợ. Để kiểm thử việc xóa ở đầu, giữa và cuối, cần quan sát đồng thời hai kết quả: toàn bộ phần tử ban đầu đã được iterator trả về đúng một lần theo đúng thứ tự, và collection cuối cùng chỉ còn các phần tử dự kiến. Chỉ kiểm tra kích thước cuối cùng là chưa đủ vì một phần tử có thể bị bỏ sót trong khi một phần tử khác bị trả về lặp lại.

## Hợp đồng của Iterator.remove()

`Iterator.remove()` xóa phần tử cuối cùng mà iterator đã trả về bằng `next()`. Đây là thao tác tùy chọn: một implementation không hỗ trợ xóa có thể ném `UnsupportedOperationException`. Với iterator có hỗ trợ xóa, các quy tắc trạng thái cần được giữ:

- Phải gọi `next()` trước khi gọi `remove()`.
- Sau một lần `remove()` thành công, phải gọi `next()` lần nữa trước khi có thể gọi `remove()` tiếp.
- Một lần gọi `remove()` chỉ xóa phần tử vừa được trả về gần nhất, không xóa phần tử tiếp theo.
- Nếu không còn phần tử, `next()` ném `NoSuchElementException`.

Với `ArrayList`, `next()` trả về phần tử tại vị trí hiện tại rồi tiến con trỏ. Khi `remove()` xóa phần tử vừa trả về, implementation điều chỉnh con trỏ để phần tử kế tiếp vẫn là phần tử tiếp theo cần đọc. Mã gọi không phải tự giảm chỉ số hoặc tự dịch con trỏ.

## Mẫu duyệt và xóa an toàn

Khi điều kiện xóa được xác định từ phần tử vừa đọc, hãy dùng chính iterator để xóa:

```java
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

static <E> void removeMatching(
        List<E> values,
        Predicate<? super E> shouldRemove) {
    Objects.requireNonNull(values, "values");
    Objects.requireNonNull(shouldRemove, "shouldRemove");

    Iterator<E> iterator = values.iterator();
    while (iterator.hasNext()) {
        E value = iterator.next();
        if (shouldRemove.test(value)) {
            iterator.remove();
        }
    }
}
```

Vòng lặp chỉ tiến bằng `next()`. Nếu phần tử hiện tại cần xóa, `iterator.remove()` cập nhật trạng thái duyệt theo hợp đồng của iterator. Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

List<String> tasks = new ArrayList<>(List.of(
        "draft", "obsolete", "review", "obsolete", "publish"));

removeMatching(tasks, task -> task.equals("obsolete"));

System.out.println(tasks); // [draft, review, publish]
```

Hai phần tử cần xóa nằm cạnh những phần tử còn giữ lại. Vòng lặp vẫn đọc lần lượt `draft`, `obsolete`, `review`, `obsolete`, `publish`; sau khi duyệt, hai phần tử `obsolete` đã bị xóa và thứ tự các phần tử còn lại được giữ nguyên.

Nếu collection có thể chứa các giá trị bằng nhau, `Iterator.remove()` vẫn xóa đúng vị trí vừa được trả về. Đây là điểm khác với việc gọi `collection.remove(value)`, vốn thường xóa phần tử đầu tiên bằng giá trị đó. Khi kiểm thử các đối tượng trùng nội dung, nên gắn ID duy nhất để xác định chính xác phần tử nào đã được đọc và xóa.

## Vì sao xóa trực tiếp theo chỉ số dễ bỏ sót phần tử?

Đoạn mã sau có lỗi khi xóa một phần tử khỏi `ArrayList`:

```java
for (int index = 0; index < values.size(); index++) {
    if (shouldRemove(values.get(index))) {
        values.remove(index);
    }
}
```

Giả sử danh sách ban đầu là `[A, B, C, D]` và cần xóa `B`. Sau khi xóa tại chỉ số `1`, danh sách trở thành `[A, C, D]`; `C` dịch từ chỉ số `2` sang `1`. Vòng lặp vẫn tăng `index` lên `2`, nên `C` không được kiểm tra. Lỗi này đặc biệt dễ xuất hiện khi xóa hai phần tử liên tiếp.

Một cách sửa cho vòng lặp chỉ số là giảm chỉ số sau khi xóa hoặc duyệt ngược từ cuối về đầu. Tuy nhiên, nếu mục tiêu là kiểm thử hợp đồng Iterator, cách trực tiếp và dễ đọc hơn là dùng `Iterator.remove()`. Với danh sách, `ListIterator` cũng hỗ trợ xóa phần tử vừa trả về qua `next()` hoặc `previous()`.

Không nên thay thế thao tác trên bằng việc gọi `values.remove(value)` trong vòng lặp for-each:

```java
for (String value : values) {
    if (shouldRemove(value)) {
        values.remove(value); // sửa collection ngoài iterator
    }
}
```

Vòng lặp for-each sử dụng iterator ở bên dưới. Sửa cấu trúc `ArrayList` trực tiếp trong khi iterator đó đang hoạt động có thể làm iterator phát hiện thay đổi và ném `ConcurrentModificationException`. Dùng iterator đang duyệt để gọi `remove()` sẽ giữ thao tác xóa gắn với đúng phần tử vừa đọc.

## Kiểm thử riêng vị trí đầu, giữa và cuối

Một bài kiểm thử tốt phải xác minh cả lịch sử duyệt lẫn trạng thái cuối của collection. Ví dụ dưới đây dùng JUnit 5 và các phần tử có giá trị khác nhau để dễ phát hiện bỏ sót hoặc lặp:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class IteratorRemovalTest {
    private static final List<String> ORIGINAL =
            List.of("A", "B", "C", "D", "E");

    private static void assertRemovalAt(
            int removeIndex,
            List<String> expectedRemaining) {
        List<String> values = new ArrayList<>(ORIGINAL);
        List<String> visited = new ArrayList<>();
        Iterator<String> iterator = values.iterator();
        int index = 0;

        while (iterator.hasNext()) {
            String value = iterator.next();
            visited.add(value);

            if (index == removeIndex) {
                iterator.remove();
            }
            index++;
        }

        assertEquals(ORIGINAL, visited,
                "mỗi phần tử ban đầu phải được đọc đúng một lần");
        assertEquals(expectedRemaining, values,
                "collection phải còn đúng các phần tử không bị xóa");
    }

    @Test
    void removesFirstElementWithoutSkippingSecond() {
        assertRemovalAt(0, List.of("B", "C", "D", "E"));
    }

    @Test
    void removesMiddleElementWithoutSkippingFollowingElement() {
        assertRemovalAt(2, List.of("A", "B", "D", "E"));
    }

    @Test
    void removesLastElementAfterVisitingAllPreviousElements() {
        assertRemovalAt(4, List.of("A", "B", "C", "D"));
    }
}
```

Ba trường hợp dùng cùng một danh sách ban đầu nhưng xóa ở ba vị trí khác nhau:

| Trường hợp | Phần tử xóa | Collection còn lại | Điều cần phát hiện |
|---|---|---|---|
| Đầu | `A` | `[B, C, D, E]` | `B` không bị bỏ qua sau khi xóa phần tử đầu |
| Giữa | `C` | `[A, B, D, E]` | `D` vẫn được đọc ngay sau khi xóa phần tử giữa |
| Cuối | `E` | `[A, B, C, D]` | Duyệt hết phần tử trước đó và kết thúc đúng trạng thái |

Khẳng định `visited` bằng `ORIGINAL` kiểm tra thứ tự và số lần gọi `next()` quan sát được. Khẳng định collection còn lại kiểm tra tác động của xóa. Hai khẳng định bổ sung cho nhau: nếu chỉ so sánh collection cuối, một vòng lặp bỏ qua `D` vẫn có thể tạo ra kết quả cuối trông đúng trong một số tình huống.

## Kiểm thử xóa nhiều phần tử liên tiếp

Xóa các phần tử cạnh nhau là trường hợp dễ làm lộ lỗi tăng chỉ số sau khi xóa. Hãy thêm trường hợp điều kiện xóa khớp với một đoạn liên tiếp:

```java
@Test
void removesAdjacentElementsWithoutSkippingOrRepeating() {
    List<Integer> original = List.of(1, 2, 3, 4, 5, 6);
    List<Integer> values = new ArrayList<>(original);
    List<Integer> visited = new ArrayList<>();
    Iterator<Integer> iterator = values.iterator();

    while (iterator.hasNext()) {
        int value = iterator.next();
        visited.add(value);
        if (value >= 2 && value <= 5) {
            iterator.remove();
        }
    }

    assertEquals(original, visited);
    assertEquals(List.of(1, 6), values);
}
```

Kết quả mong đợi là iterator đã đọc đủ `1, 2, 3, 4, 5, 6`, còn collection chỉ có `1, 6`. Trường hợp này chứng minh iterator tiếp tục đúng sau nhiều lần xóa liên tiếp, kể cả khi phần tử kế tiếp liên tục dịch về vị trí vừa bị xóa.

## Kiểm thử trạng thái trước và sau remove()

Ngoài vị trí xóa, cần kiểm tra việc gọi `remove()` đúng thời điểm. Với một iterator có hỗ trợ xóa như iterator của `ArrayList`, có thể kiểm tra:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

@Test
void removeRequiresANewNextCallBetweenRemovals() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    Iterator<String> iterator = values.iterator();

    assertThrows(IllegalStateException.class, iterator::remove);

    assertEquals("A", iterator.next());
    iterator.remove();
    assertThrows(IllegalStateException.class, iterator::remove);

    assertEquals("B", iterator.next());
    iterator.remove();

    assertEquals(List.of(), values);
}
```

Lần gọi đầu tiên thất bại vì chưa có `next()`. Sau khi xóa `A`, gọi `remove()` lần nữa cũng thất bại vì chưa có lần `next()` mới. Khi `next()` trả về `B`, iterator lại cho phép xóa. Các ngoại lệ này xác nhận trạng thái iterator được quản lý đúng, không phải lỗi cần bắt rồi bỏ qua trong vòng lặp sản phẩm.

Không phải mọi iterator đều hỗ trợ xóa. Nếu đang kiểm thử một implementation tự viết, trước tiên xác định hợp đồng của nó: nếu hỗ trợ thì kiểm tra các quy tắc trạng thái như trên; nếu không hỗ trợ thì kiểm tra `UnsupportedOperationException` theo thiết kế. Không viết một kiểm thử chung buộc mọi `Iterator` phải xóa được.

## Kiểm thử nguồn rỗng, không xóa và phần tử trùng

Các trường hợp bổ sung giúp bảo vệ hành vi khi dữ liệu thay đổi:

- **Nguồn rỗng:** `hasNext()` trả về `false`; `next()` ném `NoSuchElementException`. Không có phần tử nào được ghi vào danh sách `visited`.
- **Không có phần tử thỏa điều kiện:** iterator đọc toàn bộ nguồn, collection cuối cùng bằng collection ban đầu và không có lần gọi `remove()`.
- **Mọi phần tử đều thỏa điều kiện:** iterator đọc mỗi phần tử một lần và collection trở thành rỗng.
- **Các phần tử bằng nhau:** dùng đối tượng có ID riêng để xác minh lần xuất hiện nào đã được đọc và xóa; không chỉ dựa vào chuỗi hiển thị hoặc `equals()`.
- **Một phần tử duy nhất:** xóa phần tử đó, xác minh nó đã được đọc một lần và collection trở thành rỗng; vòng lặp kết thúc bình thường.

Với nguồn có phần tử trùng nhau, ví dụ `Item(id=10, name="same")` và `Item(id=11, name="same")`, danh sách `visited` nên lưu ID. Khi iterator trả về đối tượng ID `11`, `remove()` phải xóa đúng lần xuất hiện đó, ngay cả khi một đối tượng khác có cùng `name` đứng trước nó. Điều này kiểm tra vị trí của phần tử được trả về thay vì chỉ kiểm tra sự bằng nhau về giá trị.

## ListIterator và xóa khi duyệt hai chiều

`ListIterator<E>` mở rộng khả năng duyệt của danh sách với `next()` và `previous()`. `remove()` xóa phần tử được trả về gần nhất bởi một trong hai phương thức đó. Sau khi xóa, iterator điều chỉnh vị trí để lần gọi tiếp theo tiếp tục theo đúng hướng duyệt. Nếu ứng dụng hỗ trợ cả hai hướng, hãy kiểm thử riêng xóa sau `next()` và xóa sau `previous()`.

Ví dụ xóa phần tử cuối khi đang duyệt ngược:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator(values.size());

String last = iterator.previous(); // C
iterator.remove();

// values là [A, B]; phần tử tiếp theo theo hướng ngược là B.
assertEquals("B", iterator.previous());
```

Kiểm thử cần xác minh cả collection cuối cùng và phần tử được trả về tiếp theo sau khi xóa. Đừng giả định chỉ số con trỏ giữ nguyên sau xóa; việc điều chỉnh con trỏ phụ thuộc vào hướng vừa duyệt và được quy định bởi hợp đồng `ListIterator`.

## ConcurrentModificationException và giới hạn của kiểm thử fail-fast

Với các collection fail-fast như `ArrayList`, iterator có thể ném `ConcurrentModificationException` khi cấu trúc collection bị thay đổi ngoài iterator trong lúc duyệt. Đây là cơ chế phát hiện lỗi sử dụng, không phải khóa đồng bộ. Tính fail-fast chỉ là best-effort; chương trình không được dựa vào việc ngoại lệ chắc chắn xuất hiện trong mọi tình huống hoặc mọi implementation.

Do đó, kiểm thử chính cho thao tác xóa trong khi duyệt nên dùng `iterator.remove()` và xác minh thứ tự cùng nội dung cuối. Có thể có kiểm thử riêng để ghi nhận hành vi fail-fast của một collection cụ thể khi mã ngoài iterator sửa cấu trúc, nhưng không dùng kiểm thử đó để chứng minh thuật toán xóa đúng. Nếu nhiều luồng thực sự cần thay đổi cùng một nguồn, phải chọn cơ chế đồng bộ hoặc collection có hợp đồng concurrency phù hợp.

## Danh sách kiểm tra khi viết test

Trước khi coi việc xóa trong lúc duyệt đã được kiểm thử đầy đủ, hãy xác minh:

1. Test riêng xóa phần tử đầu, giữa và cuối của lượt duyệt.
2. Ghi lại mọi phần tử do `next()` trả về và so sánh với dãy ban đầu để phát hiện bỏ sót, sai thứ tự hoặc lặp.
3. So sánh collection cuối với danh sách phần tử mong đợi.
4. Có trường hợp xóa các phần tử liên tiếp và trường hợp không xóa phần tử nào.
5. Kiểm tra nguồn rỗng, một phần tử và xóa toàn bộ phần tử.
6. Kiểm tra quy tắc gọi `remove()` trước `next()` và gọi hai lần liên tiếp nếu implementation hỗ trợ xóa.
7. Dùng ID duy nhất khi dữ liệu có phần tử trùng nhau.
8. Không sửa collection trực tiếp bên ngoài iterator trong vòng lặp đang kiểm thử thao tác `Iterator.remove()`.

Một kiểm thử có giá trị phải chỉ ra được cả phần tử đã được đọc lẫn phần tử còn lại sau xóa. Khi hai điều kiện này cùng đúng ở đầu, giữa, cuối và các phần tử liền kề, ta có bằng chứng rõ ràng rằng việc xóa không làm iterator bỏ qua hoặc trả về lặp phần tử.
