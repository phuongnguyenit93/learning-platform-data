# Duyệt một khoảng chỉ số và xác định biên bao gồm hoặc loại trừ

Khi một iterator chỉ cần duyệt một phần của danh sách, điều quan trọng là xác định rõ chỉ số bắt đầu và chỉ số kết thúc có được tính vào khoảng hay không. Một lỗi lệch một đơn vị (off-by-one) có thể làm bỏ sót phần tử đầu/cuối hoặc truy cập vượt giới hạn.

Java thường biểu diễn khoảng chỉ số theo dạng **đầu bao gồm, cuối loại trừ**: `[fromInclusive, toExclusive)`. Cách biểu diễn này dùng được với `List.subList(from, to)`, `String.substring(begin, end)` và `IntStream.range(start, end)`. Khi thiết kế chiến lược duyệt tùy chỉnh, hãy thống nhất quy ước biên, kiểm tra khoảng trước khi tạo iterator và kiểm thử cả khoảng rỗng lẫn các phần tử ở hai đầu.

Sau bài học này, bạn có thể:

- Phân biệt khoảng bao gồm cả hai đầu với khoảng có đầu cuối loại trừ.
- Dùng quy ước `[fromInclusive, toExclusive)` để duyệt một đoạn danh sách an toàn.
- Chuyển khoảng kết thúc bao gồm sang khoảng kết thúc loại trừ mà không gây lỗi biên.
- Dùng `ListIterator`, `subList()` và `IntStream.range()` đúng ngữ nghĩa.
- Xử lý khoảng rỗng, khoảng một phần tử, danh sách rỗng và chỉ số ngoài giới hạn.
- Viết kiểm thử JUnit 5 cho các biên của chiến lược duyệt.

## 1. Hai quy ước biên thường gặp

Một khoảng chỉ số có thể dùng một trong hai quy ước:

- **Bao gồm cả hai đầu**: `[start, endInclusive]`. Phần tử tại `start` và `endInclusive` đều thuộc khoảng.
- **Đầu bao gồm, cuối loại trừ**: `[start, endExclusive)`. Phần tử tại `start` thuộc khoảng, còn phần tử tại `endExclusive` không thuộc khoảng.

Giả sử danh sách có các chỉ số `0` đến `4`:

```text
Chỉ số:       0       1       2       3       4
Phần tử:     [A]     [B]     [C]     [D]     [E]

[1, 3]       -> B, C, D       (cả 1 và 3 đều được lấy)
[1, 4)      -> B, C, D       (lấy 1, 2, 3; không lấy 4)
```

Hai cách viết trên mô tả cùng một tập phần tử, nhưng ý nghĩa của cận cuối khác nhau. Không nên đặt tên biến chung chung như `end` nếu người đọc không biết nó là chỉ số cuối được lấy hay vị trí dừng.

## 2. Vì sao khoảng nửa mở `[start, end)` thuận tiện?

Quy ước đầu bao gồm, cuối loại trừ có một số tính chất hữu ích:

1. Độ dài khoảng bằng phép trừ đơn giản: `endExclusive - start`.
2. Khoảng rỗng được biểu diễn tự nhiên khi `start == endExclusive`.
3. Hai khoảng liền nhau không chồng lấn: `[0, 3)` và `[3, 6)`.
4. Cận cuối có thể bằng `size()`, nên một khoảng có thể kết thúc ngay sau phần tử cuối cùng.
5. Cách viết tương thích với nhiều API chuẩn của Java.

Ví dụ, với danh sách có năm phần tử, `[1, 4)` chứa ba phần tử có chỉ số `1`, `2`, `3`. Độ dài là `4 - 1 = 3`.

```text
Danh sách:       [ A ] [ B ] [ C ] [ D ] [ E ]
Chỉ số:            0     1     2     3     4
Khoảng [1, 4):           <-----------)
Phần tử được duyệt:      B     C     D
Vị trí dừng:                           ^  (4)
```

Vị trí dừng là một ranh giới hợp lệ, không nhất thiết là chỉ số của một phần tử. Với danh sách có `size() == 5`, cận cuối `5` có nghĩa là dừng ngay sau phần tử chỉ số `4`.

## 3. Duyệt khoảng bằng vòng lặp chỉ số

Với `ArrayList`, truy cập theo chỉ số có chi phí O(1), nên một vòng lặp chỉ số là cách trực tiếp để duyệt đoạn:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi", "Dung", "Ha");
int fromInclusive = 1;
int toExclusive = 4;

for (int index = fromInclusive; index < toExclusive; index++) {
    System.out.println(names.get(index));
}
// Binh
// Chi
// Dung
```

Điều kiện phải là `index < toExclusive`. Nếu viết `index <= toExclusive`, vòng lặp sẽ truy cập thêm phần tử ở cận cuối và có thể vượt kích thước danh sách khi `toExclusive == size()`.

Trước khi duyệt, kiểm tra khoảng theo quy tắc:

\[
0 \leq fromInclusive \leq toExclusive \leq size
\]

Nếu điều kiện này đúng, mọi chỉ số được truy cập nằm trong `[0, size - 1]`. Khi `fromInclusive == toExclusive`, vòng lặp không chạy và biểu diễn một khoảng rỗng hợp lệ.

Không nên dùng vòng lặp `get(index)` cho mọi loại `List` mà không cân nhắc hiệu năng. Với `LinkedList`, mỗi `get(index)` có thể phải đi từ một đầu danh sách qua nhiều nút. Duyệt một đoạn bằng cách gọi `get()` lặp lại có thể tốn O(n²) trong trường hợp xấu nhất.

## 4. Duyệt khoảng bằng `ListIterator`

`ListIterator` cho phép bắt đầu tại một vị trí chỉ số và duyệt tiến mà không phải gọi `get(index)` cho từng phần tử. Với khoảng `[fromInclusive, toExclusive)`, tạo iterator tại `fromInclusive`, rồi lấy phần tử cho đến khi `nextIndex()` chạm `toExclusive`:

```java
import java.util.List;
import java.util.ListIterator;
import java.util.Objects;
import java.util.function.Consumer;

static <E> void forEachRange(
        List<E> list,
        int fromInclusive,
        int toExclusive,
        Consumer<? super E> action) {

    Objects.requireNonNull(list, "list");
    Objects.requireNonNull(action, "action");

    if (fromInclusive < 0
            || fromInclusive > toExclusive
            || toExclusive > list.size()) {
        throw new IndexOutOfBoundsException(
            "Invalid range: [" + fromInclusive + ", " + toExclusive + ")"
        );
    }

    ListIterator<E> iterator = list.listIterator(fromInclusive);
    while (iterator.nextIndex() < toExclusive) {
        action.accept(iterator.next());
    }
}
```

Ví dụ gọi:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi", "Dung", "Ha");
forEachRange(names, 1, 4, System.out::println);
// Binh
// Chi
// Dung
```

Ở mỗi vòng lặp, `nextIndex()` là chỉ số mà lần gọi `next()` tiếp theo sẽ trả về. Khi nó bằng `toExclusive`, iterator đã duyệt đủ khoảng. Cách này phù hợp với cả `ArrayList` và `LinkedList`; việc di chuyển iterator theo từng phần tử không yêu cầu truy cập ngẫu nhiên lặp lại.

Ví dụ trên giả định collection không bị thay đổi cấu trúc ngoài iterator trong lúc duyệt. Nếu có luồng khác hoặc callback sửa danh sách, cần chọn chính sách đồng bộ hoặc snapshot phù hợp. Không nên để callback tùy ý thêm/xóa phần tử trên chính danh sách đang được duyệt nếu hợp đồng của hàm không cho phép điều đó.

## 5. Dùng `subList(from, to)` và hiểu đây là khung nhìn

`List.subList(fromIndex, toIndex)` dùng quy ước đầu bao gồm, cuối loại trừ. Nó trả về khung nhìn của đoạn danh sách, không phải bản sao độc lập:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi", "Dung", "Ha")
);

List<String> middle = names.subList(1, 4);
System.out.println(middle); // [Binh, Chi, Dung]

middle.set(0, "Binh Nguyen");
System.out.println(names.get(1)); // Binh Nguyen
```

Thay thế phần tử qua khung nhìn được phản ánh vào danh sách gốc. Các thao tác thêm/xóa qua khung nhìn cũng tác động đến danh sách gốc và cập nhật kích thước của view.

Nếu cần một danh sách con độc lập về cấu trúc, hãy tạo bản sao:

```java
List<String> snapshot = new ArrayList<>(names.subList(1, 4));
```

Đây là bản sao nông: các tham chiếu phần tử được sao chép, không tự sao chép sâu đối tượng mutable. Ngoài ra, nếu danh sách nền bị thay đổi cấu trúc bên ngoài view theo cách không thông qua view, ngữ nghĩa của view có thể trở nên không xác định theo hợp đồng `List.subList()`. Hãy tránh giữ view rồi sửa danh sách gốc ở nơi khác trong khi view còn được sử dụng.

## 6. Chuyển khoảng kết thúc bao gồm sang kết thúc loại trừ

Đôi khi yêu cầu nghiệp vụ mô tả đoạn từ `start` đến `endInclusive`, nghĩa là lấy cả phần tử ở cận cuối. Để dùng API nửa mở, chuyển thành:

\[
endExclusive = endInclusive + 1
\]

Ví dụ, đoạn `[2, 4]` tương đương `[2, 5)`. Có thể chuyển đổi sau khi xác thực chỉ số:

```java
import java.util.List;
import java.util.Objects;

static <E> List<E> inclusiveRange(
        List<E> list,
        int startInclusive,
        int endInclusive) {

    Objects.requireNonNull(list, "list");
    if (startInclusive < 0
            || endInclusive < startInclusive
            || endInclusive >= list.size()) {
        throw new IndexOutOfBoundsException("Invalid inclusive range");
    }

    int endExclusive = Math.addExact(endInclusive, 1);
    return list.subList(startInclusive, endExclusive);
}
```

Vì `endInclusive` đã được xác nhận nhỏ hơn `list.size()`, phép cộng một không vượt quá `size()` và không thể vượt `Integer.MAX_VALUE` đối với một `List` Java hợp lệ. Dùng `Math.addExact()` vẫn giúp ý định kiểm tra tràn số được thể hiện rõ nếu logic được tái sử dụng trong ngữ cảnh khác.

Khoảng bao gồm `[start, endInclusive]` không biểu diễn khoảng rỗng. Nếu nghiệp vụ cho phép “không chọn phần tử nào”, hãy dùng quy ước nửa mở `[start, start)` hoặc biểu diễn trạng thái không có khoảng riêng, thay vì tạo một khoảng inclusive với `endInclusive < start` rồi xử lý mơ hồ.

## 7. API Java khác cũng dùng biên cuối loại trừ

Nhiều API Java dùng cùng quy ước để giảm lỗi biên:

| API | Quy ước | Ví dụ |
| --- | --- | --- |
| `List.subList(from, to)` | `from` bao gồm, `to` loại trừ | `list.subList(1, 4)` lấy chỉ số 1, 2, 3 |
| `String.substring(begin, end)` | `begin` bao gồm, `end` loại trừ | `"Iterator".substring(0, 4)` trả `"Iter"` |
| `IntStream.range(start, end)` | `start` bao gồm, `end` loại trừ | `range(2, 5)` phát 2, 3, 4 |
| `IntStream.rangeClosed(start, end)` | Cả hai đầu bao gồm | `rangeClosed(2, 4)` phát 2, 3, 4 |

Ví dụ dùng `IntStream` để xử lý một dãy chỉ số:

```java
IntStream.range(1, 4)
    .forEach(index -> System.out.println(names.get(index)));
```

`IntStream.range()` không truy cập danh sách tự động; lambda vẫn dùng chỉ số để lấy phần tử. Cách này hợp lý với `ArrayList`, nhưng với `LinkedList` có thể lặp lại chi phí truy cập theo chỉ số. Khi chỉ cần duyệt tuần tự trên một `List` bất kỳ, `ListIterator` thường là lựa chọn tổng quát hơn.

## 8. Duyệt ngược một khoảng

Với khoảng nửa mở `[fromInclusive, toExclusive)`, iterator ngược bắt đầu tại `toExclusive` rồi gọi `previous()` cho đến khi chỉ số trước đó nhỏ hơn `fromInclusive`:

```java
import java.util.List;
import java.util.ListIterator;
import java.util.Objects;
import java.util.function.Consumer;

static <E> void forEachRangeReversed(
        List<E> list,
        int fromInclusive,
        int toExclusive,
        Consumer<? super E> action) {

    Objects.requireNonNull(list, "list");
    Objects.requireNonNull(action, "action");
    if (fromInclusive < 0
            || fromInclusive > toExclusive
            || toExclusive > list.size()) {
        throw new IndexOutOfBoundsException("Invalid range");
    }

    ListIterator<E> iterator = list.listIterator(toExclusive);
    while (iterator.previousIndex() >= fromInclusive) {
        action.accept(iterator.previous());
    }
}
```

Với `[1, 4)`, thứ tự được trả về là phần tử chỉ số `3`, `2`, `1`. Nếu khoảng rỗng `[2, 2)`, điều kiện ban đầu sai và không có phần tử nào được xử lý.

## 9. Kiểm tra biên trước khi tạo iterator

Một hàm duyệt khoảng nên xác định rõ cách xử lý các đầu vào sau:

| Trường hợp | Ví dụ với `size = 5` | Kết quả theo quy ước nửa mở |
| --- | --- | --- |
| Toàn bộ danh sách | `[0, 5)` | Hợp lệ, duyệt 5 phần tử |
| Một phần tử đầu | `[0, 1)` | Hợp lệ, duyệt chỉ số 0 |
| Một phần tử cuối | `[4, 5)` | Hợp lệ, duyệt chỉ số 4 |
| Khoảng rỗng ở đầu | `[0, 0)` | Hợp lệ, không duyệt phần tử |
| Khoảng rỗng ở cuối | `[5, 5)` | Hợp lệ, không duyệt phần tử |
| Bắt đầu âm | `[-1, 2)` | Không hợp lệ |
| Kết thúc vượt kích thước | `[2, 6)` | Không hợp lệ |
| Đầu lớn hơn cuối | `[4, 2)` | Không hợp lệ |

Không nên “tự sửa” một khoảng sai bằng cách âm thầm ép cận về `0` hoặc `size()`, trừ khi đó là chính sách API được mô tả rõ. Thông thường, ném `IndexOutOfBoundsException` giúp lỗi dữ liệu đầu vào được phát hiện ngay tại nơi gọi.

## 10. Kiểm thử các khoảng và trường hợp biên

Kiểm thử cần xác nhận chính xác phần tử đầu/cuối được lấy, khoảng rỗng không lấy phần tử nào và đầu vào ngoài giới hạn bị từ chối. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.LinkedList;
import java.util.ListIterator;
import java.util.function.Consumer;
import org.junit.jupiter.api.Test;

class IndexRangeIterationTest {
    private static <E> void forEachRange(
            List<E> list,
            int fromInclusive,
            int toExclusive,
            Consumer<? super E> action) {
        if (fromInclusive < 0
                || fromInclusive > toExclusive
                || toExclusive > list.size()) {
            throw new IndexOutOfBoundsException("Invalid range");
        }

        ListIterator<E> iterator = list.listIterator(fromInclusive);
        while (iterator.nextIndex() < toExclusive) {
            action.accept(iterator.next());
        }
    }

    @Test
    void includesStartAndExcludesEnd() {
        List<String> values = Arrays.asList("A", "B", "C", "D", "E");
        List<String> visited = new ArrayList<>();

        forEachRange(values, 1, 4, visited::add);

        assertEquals(Arrays.asList("B", "C", "D"), visited);
    }

    @Test
    void emptyRangeVisitsNothing() {
        List<Integer> values = Arrays.asList(10, 20, 30);
        List<Integer> visited = new ArrayList<>();

        forEachRange(values, 2, 2, visited::add);

        assertTrue(visited.isEmpty());
    }

    @Test
    void acceptsAnEmptyRangeOnAnEmptyList() {
        List<String> values = new ArrayList<>();
        List<String> visited = new ArrayList<>();

        forEachRange(values, 0, 0, visited::add);

        assertTrue(visited.isEmpty());
    }

    @Test
    void visitsExactlyOneElementForAUnitLengthRange() {
        List<String> values = Arrays.asList("A", "B", "C");
        List<String> visited = new ArrayList<>();

        forEachRange(values, 1, 2, visited::add);

        assertEquals(Arrays.asList("B"), visited);
    }

    @Test
    void allowsRangeEndingAtListSize() {
        List<String> values = Arrays.asList("A", "B", "C");
        List<String> visited = new ArrayList<>();

        forEachRange(values, 1, values.size(), visited::add);

        assertEquals(Arrays.asList("B", "C"), visited);
    }

    @Test
    void rejectsNegativeStart() {
        List<String> values = Arrays.asList("A", "B");
        assertThrows(IndexOutOfBoundsException.class,
            () -> forEachRange(values, -1, 1, ignored -> {}));
    }

    @Test
    void rejectsEndBeyondSize() {
        List<String> values = Arrays.asList("A", "B");
        assertThrows(IndexOutOfBoundsException.class,
            () -> forEachRange(values, 0, 3, ignored -> {}));
    }

    @Test
    void rejectsStartGreaterThanEnd() {
        List<String> values = Arrays.asList("A", "B", "C");
        assertThrows(IndexOutOfBoundsException.class,
            () -> forEachRange(values, 2, 1, ignored -> {}));
    }

    @Test
    void supportsLinkedListWithoutRepeatedGetByIndex() {
        List<String> values = new LinkedList<>(Arrays.asList("A", "B", "C", "D"));
        List<String> visited = new ArrayList<>();

        forEachRange(values, 1, 3, visited::add);

        assertEquals(Arrays.asList("B", "C"), visited);
    }

    @Test
    void subListUsesExclusiveEnd() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C", "D"));

        assertEquals(Arrays.asList("B", "C"), values.subList(1, 3));
    }
}
```

Ví dụ kiểm thử đã import `java.util.LinkedList` để kiểm tra danh sách liên kết. Có thể mở rộng thêm kiểm thử với khoảng toàn bộ `[0, size())` và phần tử `null` nếu collection cho phép.

## 11. Lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `<= endExclusive` trong vòng lặp | Lấy thừa phần tử ở cận cuối hoặc vượt chỉ số | Dùng `index < endExclusive` |
| Coi cận cuối là chỉ số phần tử cuối được lấy | Nhầm giữa `[start, end]` và `[start, end)` | Đặt tên `endInclusive` hoặc `endExclusive` rõ ràng |
| Từ chối `endExclusive == size()` | Không thể biểu diễn đoạn kết thúc ở cuối danh sách | Cho phép cận cuối bằng `size()` |
| Không cho phép `start == endExclusive` | Không biểu diễn được khoảng rỗng | Xem đây là khoảng hợp lệ có độ dài 0 |
| Cộng 1 vào cận inclusive trước khi xác thực | Có nguy cơ tràn số hoặc tạo cận sai | Kiểm tra chỉ số trước rồi mới chuyển đổi |
| Dùng `get(i)` lặp lại trên `LinkedList` | Có thể tạo chi phí O(n²) | Dùng `ListIterator` để duyệt tuần tự |
| Nghĩ `subList()` là bản sao | Thay đổi qua view tác động đến danh sách gốc | Tạo `new ArrayList<>(subList)` nếu cần bản sao cấu trúc |

Khi thiết kế chiến lược duyệt một đoạn, hãy thống nhất quy ước biên ngay trong tên biến và hợp đồng hàm. Khoảng nửa mở `[fromInclusive, toExclusive)` thường thuận tiện nhất vì độ dài bằng hiệu hai cận, khoảng rỗng có biểu diễn tự nhiên và cận cuối có thể bằng `size()`. Kiểm tra điều kiện `0 <= fromInclusive <= toExclusive <= size()` trước khi tạo iterator sẽ giúp tránh phần lớn lỗi lệch một đơn vị.
