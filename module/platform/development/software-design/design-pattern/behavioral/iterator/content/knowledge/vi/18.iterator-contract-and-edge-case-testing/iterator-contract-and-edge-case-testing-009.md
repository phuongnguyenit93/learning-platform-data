# Kiểm thử nhiều iterator và vòng lặp lồng nhau

Mẫu Iterator cho phép mã sử dụng duyệt một tập phần tử mà không cần biết cấu trúc lưu trữ. Trong một thao tác đơn giản, ta thường chỉ tạo một iterator rồi gọi `hasNext()` và `next()` cho đến khi hết dữ liệu. Nhưng nhiều thuật toán cần duyệt cùng một nguồn nhiều lần: so sánh từng cặp phần tử, tạo tích Descartes, tìm các cặp trùng nhau hoặc chạy vòng lặp bên trong cho mỗi phần tử của vòng lặp bên ngoài.

Những trường hợp đó cần nhiều cursor độc lập. Mỗi iterator có vị trí duyệt riêng, còn collection có thể là dữ liệu được các iterator cùng quan sát. Kiểm thử cần xác nhận hai điều này: các cursor không vô tình tiêu thụ trạng thái của nhau, và vòng lặp lồng nhau thực hiện đủ số lượt theo hợp đồng đã chọn.

## 1. Phân biệt Iterable và Iterator

`Iterable<T>` đại diện cho một nguồn mà mã có thể yêu cầu iterator. `Iterator<T>` là một cursor cụ thể, có trạng thái tiến triển qua nguồn đó.

- Gọi `iterator()` trên một collection thông thường như `List` thường tạo một cursor mới bắt đầu từ đầu.
- Gọi `next()` trên một iterator làm chính cursor đó tiến lên. Những iterator khác không tự động tiến theo.
- Gọi `hasNext()` chỉ kiểm tra còn phần tử hay không; gọi nhiều lần không được làm cursor bỏ qua phần tử.
- Khi iterator đã hết phần tử, `next()` phải ném `NoSuchElementException`.

Ví dụ hai iterator trên cùng một list:

```java
List<String> names = List.of("An", "Bình", "Chi");
Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // An
```

`first` đã đi đến phần tử thứ hai, trong khi `second` vẫn bắt đầu từ phần tử đầu tiên. Hai iterator chia sẻ nguồn dữ liệu nhưng giữ vị trí độc lập. Đây là thuộc tính cần có khi API hứa hỗ trợ nhiều lượt duyệt độc lập.

Không nên nhầm việc tạo nhiều iterator với việc tạo nhiều bản sao dữ liệu. Với `ArrayList`, các iterator độc lập vẫn cùng duyệt một list nền. Nếu list bị thay đổi cấu trúc trong lúc duyệt, iterator có thể phát hiện thay đổi và ném `ConcurrentModificationException`. Cơ chế fail-fast không phải snapshot và cũng không phải bảo đảm đồng bộ hóa.

## 2. Mỗi lời gọi iterator() phải tạo cursor theo hợp đồng của API

Khi tự triển khai `Iterable<T>`, hãy đặt trạng thái duyệt bên trong đối tượng iterator được tạo ra, thay vì lưu một con trỏ dùng chung trên chính đối tượng nguồn. Nếu API được thiết kế để cho phép duyệt lặp lại hoặc lồng nhau, mỗi lần gọi `iterator()` phải trả về cursor mới.

Ví dụ một nguồn số nguyên trong khoảng nửa mở `[start, end)`:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntRange implements Iterable<Integer> {
    private final int start;
    private final int end;

    public IntRange(int start, int end) {
        if (end < start) {
            throw new IllegalArgumentException("end must be >= start");
        }
        this.start = start;
        this.end = end;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = start;

            @Override
            public boolean hasNext() {
                return current < end;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current++;
            }
        };
    }
}
```

Biến `current` thuộc về từng đối tượng iterator ẩn danh. Mỗi lần gọi `iterator()` tạo một biến `current` mới, nên các lượt duyệt không dùng chung cursor. Nếu đặt `current` thành field của `IntRange`, lượt duyệt đầu tiên có thể làm lượt thứ hai bắt đầu ở giữa hoặc ở cuối nguồn.

Một số nguồn dữ liệu được thiết kế có chủ đích theo kiểu chỉ đọc một lần, chẳng hạn stream dữ liệu từ socket hoặc một iterator bọc quanh kết quả tiêu thụ. Với API như vậy, cần công bố rõ tính chất một lần dùng và không hứa hỗ trợ duyệt lặp lại. Khi một API được mô tả là `Iterable` có thể duyệt nhiều lần, hãy kiểm thử hợp đồng đó trực tiếp.

## 3. Kiểm thử hai iterator tiến triển độc lập

Với JUnit 5, có thể kiểm tra cả việc mỗi iterator bắt đầu ở đầu nguồn và việc tiến triển của một iterator không ảnh hưởng đến iterator còn lại:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntRangeTest {
    @Test
    void eachIteratorHasAnIndependentCursor() {
        IntRange range = new IntRange(1, 4);
        Iterator<Integer> first = range.iterator();
        Iterator<Integer> second = range.iterator();

        assertEquals(Integer.valueOf(1), first.next());
        assertEquals(Integer.valueOf(1), second.next());
        assertEquals(Integer.valueOf(2), first.next());
        assertEquals(Integer.valueOf(2), second.next());
        assertEquals(Integer.valueOf(3), first.next());
        assertEquals(Integer.valueOf(3), second.next());

        assertFalse(first.hasNext());
        assertFalse(second.hasNext());
    }
}
```

Nếu triển khai vô tình dùng chung một cursor, assertion thứ hai thường nhận `2` thay vì `1`. Kiểm thử xen kẽ lời gọi trên hai iterator giúp phát hiện lỗi trạng thái dùng chung rõ hơn so với việc duyệt hết iterator thứ nhất rồi mới duyệt iterator thứ hai.

Có thể kiểm tra hợp đồng lặp lại bằng cách gọi `iterator()` sau khi iterator đầu đã cạn:

Đoạn dưới là phương thức kiểm thử và helper bổ sung vào bên trong lớp `IntRangeTest` ở trên (đặt trước dấu `}` cuối lớp):

```java
@Test
void aNewIteratorStartsAtTheBeginningAfterPreviousTraversal() {
    IntRange range = new IntRange(5, 7);

    assertEquals(List.of(5, 6), collect(range.iterator()));
    assertEquals(List.of(5, 6), collect(range.iterator()));
}

private static <T> List<T> collect(Iterator<T> iterator) {
    List<T> result = new ArrayList<>();
    while (iterator.hasNext()) {
        result.add(iterator.next());
    }
    return result;
}
```

Việc kiểm tra hai lượt duyệt liên tiếp xác nhận nguồn có thể được duyệt lại; bài kiểm tra xen kẽ ở trên xác nhận các cursor cùng tồn tại mà không tiêu thụ lẫn nhau.

## 4. Vòng lặp for-each lồng nhau trên cùng Iterable

Vòng lặp `for-each` trên một đối tượng `Iterable` gọi `iterator()` để lấy cursor cho vòng lặp đó. Vì vậy, khi cả hai vòng lặp đều nhận một `Iterable` có khả năng tạo iterator độc lập, vòng lặp trong có thể bắt đầu một lượt duyệt mới cho mỗi phần tử của vòng lặp ngoài.

```java
List<Integer> values = List.of(1, 2, 3);
List<String> pairs = new ArrayList<>();

for (int left : values) {
    for (int right : values) {
        pairs.add(left + ":" + right);
    }
}

System.out.println(pairs);
// [1:1, 1:2, 1:3, 2:1, 2:2, 2:3, 3:1, 3:2, 3:3]
```

Với `n` phần tử, hai vòng lặp trên tạo `n × n` cặp. Với hai nguồn lần lượt có `m` và `n` phần tử, số cặp là `m × n`. Đây là tích Descartes có thứ tự theo thứ tự duyệt của hai nguồn. Nếu nguồn là collection không cam kết thứ tự như `HashSet`, không nên khẳng định thứ tự đầu ra cụ thể trong kiểm thử.

Có thể kiểm tra kết quả bằng JUnit:

```java
@Test
void nestedForEachVisitsEveryOrderedPair() {
    List<Integer> values = List.of(1, 2, 3);
    List<String> actual = new ArrayList<>();

    for (int left : values) {
        for (int right : values) {
            actual.add(left + ":" + right);
        }
    }

    assertEquals(
        List.of("1:1", "1:2", "1:3",
                "2:1", "2:2", "2:3",
                "3:1", "3:2", "3:3"),
        actual
    );
}
```

Kiểm thử này xác nhận cả số lượng, nội dung và thứ tự cặp. Nếu chỉ kiểm tra `actual.size() == 9`, lỗi tạo sai cặp nhưng vẫn đủ chín phần tử có thể bị bỏ sót.

## 5. Vòng lặp lồng nhau khi tự điều khiển Iterator

Khi dùng `Iterator` trực tiếp, hãy tạo iterator bên trong tại mỗi lượt của vòng ngoài. Ví dụ sau tạo lại cursor `inner` cho từng giá trị `outer`:

```java
List<Integer> values = List.of(1, 2, 3);
List<String> pairs = new ArrayList<>();

Iterator<Integer> outer = values.iterator();
while (outer.hasNext()) {
    int left = outer.next();
    Iterator<Integer> inner = values.iterator();

    while (inner.hasNext()) {
        int right = inner.next();
        pairs.add(left + ":" + right);
    }
}
```

Một lỗi thường gặp là tạo `inner` một lần trước vòng ngoài rồi dùng lại:

```java
Iterator<Integer> outer = values.iterator();
Iterator<Integer> inner = values.iterator(); // Sai vị trí khởi tạo

while (outer.hasNext()) {
    int left = outer.next();
    while (inner.hasNext()) {
        int right = inner.next();
        // Xử lý cặp left và right
    }
}
```

Sau vòng lặp ngoài đầu tiên, `inner` đã cạn. Những lượt sau không có phần tử bên trong để ghép cặp, nên kết quả thiếu dữ liệu. Cách sửa là tạo iterator trong ngay bên trong vòng ngoài, hoặc dùng `for-each` trên `Iterable` nếu không cần kiểm soát cursor thủ công.

Một lỗi nghiêm trọng hơn là dùng cùng một iterator cho cả hai vòng lặp:

```java
Iterator<Integer> shared = values.iterator();
while (shared.hasNext()) {
    int left = shared.next();
    while (shared.hasNext()) {
        int right = shared.next();
        // Hai vòng lặp đang tiêu thụ cùng một cursor
    }
}
```

Vòng trong tiêu thụ hết phần còn lại của cursor mà vòng ngoài cần dùng. Kết quả không còn là tích Descartes. Hãy xem một iterator như một luồng tiến một chiều; muốn bắt đầu một lượt duyệt mới, cần yêu cầu cursor mới từ nguồn có khả năng lặp lại.

## 6. Kiểm thử các trường hợp biên của vòng lặp lồng nhau

Các trường hợp biên thường làm lộ lỗi khởi tạo cursor sai vị trí, điều kiện dừng sai hoặc giả định sai về dữ liệu:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Nguồn ngoài rỗng | Vòng trong không được chạy; kết quả rỗng. |
| Nguồn trong rỗng | Mỗi lượt ngoài chạy nhưng không tạo cặp nào. |
| Cả hai nguồn có một phần tử | Có đúng một cặp. |
| Phần tử trùng nhau | Số cặp vẫn theo số vị trí phần tử, trừ khi nghiệp vụ yêu cầu loại trùng. |
| Hai nguồn có kích thước khác nhau | Số cặp bằng tích kích thước của chúng. |
| Iterator đã cạn | Không gọi `next()` thêm; nếu gọi, phải nhận `NoSuchElementException`. |
| Gọi `hasNext()` nhiều lần | Không làm mất phần tử tiếp theo. |

Ví dụ kiểm tra nguồn rỗng và nguồn một phần tử:

```java
@Test
void emptyOuterSourceProducesNoPairs() {
    List<Integer> outer = List.of();
    List<Integer> inner = List.of(10, 20);
    List<String> pairs = cartesianProduct(outer, inner);

    assertTrue(pairs.isEmpty());
}

@Test
void emptyInnerSourceProducesNoPairs() {
    List<Integer> outer = List.of(1, 2);
    List<Integer> inner = List.of();

    assertTrue(cartesianProduct(outer, inner).isEmpty());
}

@Test
void singletonSourcesProduceOnePair() {
    assertEquals(
        List.of("7:9"),
        cartesianProduct(List.of(7), List.of(9))
    );
}

private static List<String> cartesianProduct(
        Iterable<Integer> leftValues,
        Iterable<Integer> rightValues) {
    List<String> result = new ArrayList<>();
    for (int left : leftValues) {
        for (int right : rightValues) {
            result.add(left + ":" + right);
        }
    }
    return result;
}
```

Hai nguồn có kích thước khác nhau cũng cần được kiểm tra để tránh vô tình giả định chúng có cùng số phần tử:

```java
@Test
void sourcesWithDifferentSizesProduceProductOfTheirSizes() {
    List<Integer> left = List.of(10, 20);
    List<Integer> right = List.of(1, 2, 3, 4);

    assertEquals(8, cartesianProduct(left, right).size());
}
```

Trong ví dụ cuối, hai nguồn có lần lượt hai và bốn phần tử nên kết quả có tám cặp. Cách kiểm tra này xác nhận vòng lặp trong duyệt hết nguồn thứ hai ở mỗi lượt của vòng ngoài.

Nếu dữ liệu có phần tử trùng, hãy quyết định rõ bài toán làm việc theo vị trí hay theo giá trị. Với list `[A, A]`, tích Descartes có bốn cặp vị trí: `(A,A)` xuất hiện bốn lần. Nếu yêu cầu nghiệp vụ là tập cặp giá trị duy nhất, cần thêm bước loại trùng và viết assertion riêng cho quy tắc đó.

## 7. Kiểm tra trạng thái sau khi iterator cạn

Trong vòng lặp lồng nhau, cursor bên trong thường được tạo nhiều lần và có thể kết thúc ở các thời điểm khác nhau. Hãy kiểm tra trạng thái kết thúc thay vì giả định mọi cursor đều còn phần tử:

```java
@Test
void exhaustedIteratorReportsNoNextElement() {
    Iterator<Integer> iterator = List.of(42).iterator();

    assertTrue(iterator.hasNext());
    assertTrue(iterator.hasNext());
    assertEquals(Integer.valueOf(42), iterator.next());
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

Kiểm thử lặp lại `hasNext()` giúp phát hiện iterator tự tăng vị trí ngay trong phương thức kiểm tra. Theo hợp đồng, việc xác nhận còn phần tử không được tiêu thụ phần tử đó; `next()` mới trả về và tiến cursor.

Không nên gọi `next()` chỉ vì vòng ngoài còn phần tử. Điều kiện của mỗi vòng phải kiểm tra đúng iterator tương ứng:

```java
while (outer.hasNext()) {
    Integer left = outer.next();
    Iterator<Integer> inner = values.iterator();

    while (inner.hasNext()) {
        Integer right = inner.next();
        process(left, right);
    }
}
```

Việc dùng nhầm `outer.hasNext()` trong điều kiện vòng trong có thể dẫn đến gọi `inner.next()` khi `inner` đã hết, hoặc bỏ sót phần tử nếu hai nguồn có kích thước khác nhau.

## 8. Không nhầm nhiều iterator với nhiều luồng

Nhiều iterator độc lập thường được dùng tuần tự trong cùng một luồng, ví dụ vòng lặp lồng nhau. Điều này khác với việc nhiều thread cùng truy cập collection hoặc cùng gọi phương thức trên một iterator.

- Hai iterator riêng trên một list không làm list trở nên an toàn luồng.
- Một iterator có trạng thái cursor riêng; không chia sẻ cùng iterator giữa các thread nếu không có thiết kế đồng bộ rõ ràng.
- Nếu thread khác sửa cấu trúc list trong khi đang duyệt, iterator fail-fast có thể ném `ConcurrentModificationException`; không dựa vào ngoại lệ này như cơ chế đồng bộ.
- Nếu API dùng snapshot hoặc concurrent collection, hãy kiểm thử theo chính sách nhất quán mà triển khai công bố.

Khi kiểm thử vòng lặp lồng nhau, không cần tạo thread chỉ để chứng minh hai cursor độc lập. Hãy điều khiển thứ tự gọi `next()` xen kẽ một cách xác định như ví dụ ở phần 3. Kiểm thử đa luồng là một nhóm kiểm thử riêng, cần đồng bộ hóa và tiêu chí quan sát phù hợp.

## 9. Danh sách kiểm tra khi viết test

Trước khi hoàn tất một lớp kiểm thử cho `Iterable` hoặc iterator tự cài đặt, hãy rà soát:

1. Gọi `iterator()` hai lần có tạo hai cursor theo đúng hợp đồng của API không?
2. Tiến một cursor có làm cursor còn lại tiến theo không?
3. Sau khi một lượt duyệt kết thúc, lượt mới có bắt đầu đúng vị trí được công bố không?
4. Vòng lặp trong có được khởi tạo lại cho từng phần tử vòng ngoài không?
5. Số kết quả có đúng bằng tích kích thước hai nguồn khi bài toán yêu cầu tích Descartes không?
6. Assertion có xác nhận nội dung và thứ tự khi thứ tự được bảo đảm không?
7. Các trường hợp nguồn rỗng, singleton, trùng lặp và kích thước khác nhau đã được kiểm tra chưa?
8. `hasNext()` lặp lại có giữ nguyên phần tử tiếp theo, và `next()` sau khi cạn có ném đúng ngoại lệ không?
9. Kiểm thử có phân biệt cursor độc lập với snapshot và an toàn luồng không?

Kiểm thử nhiều iterator và vòng lặp lồng nhau giúp phát hiện những lỗi khó thấy trong một lượt duyệt đơn: trạng thái cursor bị chia sẻ, iterator bên trong không được tạo lại, điều kiện dừng tham chiếu nhầm cursor hoặc số cặp đầu ra không đúng. Khi mỗi iterator giữ trạng thái riêng và hợp đồng lặp lại được kiểm chứng, mã sử dụng có thể kết hợp các lượt duyệt mà không cần biết collection tổ chức dữ liệu bên trong như thế nào.
