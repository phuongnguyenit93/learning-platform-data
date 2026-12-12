# Phân biệt thứ tự duyệt của HashSet, LinkedHashSet và TreeSet

Java Collections Framework cung cấp nhiều cách cài đặt tập hợp `Set<E>`. Cả `HashSet`, `LinkedHashSet` và `TreeSet` đều loại bỏ phần tử trùng lặp theo hợp đồng của từng cấu trúc và đều có thể được duyệt bằng `Iterator<E>`. Tuy nhiên, thứ tự phần tử được trả về khác nhau:

- `HashSet` không bảo đảm thứ tự duyệt.
- `LinkedHashSet` duyệt theo thứ tự phần tử được thêm vào.
- `TreeSet` duyệt theo thứ tự sắp xếp do thứ tự tự nhiên hoặc `Comparator` xác định.

Chọn đúng loại Set giúp chương trình có kết quả ổn định theo yêu cầu, tránh phụ thuộc vào thứ tự tình cờ của một lần chạy và giúp kiểm thử tập trung vào hợp đồng thực sự của collection.

## 1. Iterator và thứ tự duyệt

`Set<E>` mở rộng `Collection<E>`, vì vậy có thể lấy iterator bằng `iterator()` và duyệt tuần tự:

~~~java
Set<String> values = ...;
Iterator<String> iterator = values.iterator();

while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}
~~~

Iterator cung cấp cách truy cập phần tử mà không để client phụ thuộc vào cấu trúc lưu trữ. Nhưng Iterator không tự tạo ra một thứ tự duyệt chung cho mọi collection. Thứ tự được xác định bởi hợp đồng của loại collection cụ thể.

Một vòng for-each cũng sử dụng iterator ở bên trong:

~~~java
for (String value : values) {
    System.out.println(value);
}
~~~

Vì vậy, quy tắc thứ tự của `HashSet`, `LinkedHashSet` và `TreeSet` áp dụng như nhau cho vòng for-each và vòng lặp dùng `Iterator` tường minh.

## 2. HashSet: thứ tự duyệt không được bảo đảm

`HashSet<E>` lưu phần tử dựa trên mã băm và cấu trúc bảng băm. Khi thêm phần tử, collection sử dụng `hashCode()` để xác định vùng lưu trữ và `equals()` để nhận diện phần tử trùng lặp.

Đặc điểm quan trọng là `HashSet` **không bảo đảm thứ tự duyệt**. Thứ tự quan sát được có thể phụ thuộc vào mã băm, kích thước bảng, cách phân bố bucket, việc mở rộng bảng và chi tiết triển khai. Chương trình không được dựa vào thứ tự đó, kể cả khi một lần chạy có vẻ luôn trả về cùng thứ tự.

~~~java
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;

public class HashSetIteration {
    public static void main(String[] args) {
        Set<String> languages = new HashSet<>();

        languages.add("Java");
        languages.add("Python");
        languages.add("Kotlin");
        languages.add("Go");

        Iterator<String> iterator = languages.iterator();

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }
}
~~~

Đoạn mã trên duyệt đủ các phần tử, nhưng không có một thứ tự đầu ra cụ thể nào được cam kết. Nếu ứng dụng cần sắp xếp để hiển thị, hãy sắp xếp riêng kết quả hoặc sử dụng `TreeSet`. Nếu cần giữ thứ tự thêm vào, hãy dùng `LinkedHashSet`.

Không nên viết kiểm thử kiểu sau:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;

assertEquals(
    Arrays.asList("Java", "Python", "Kotlin", "Go"),
    new ArrayList<>(new HashSet<>(Arrays.asList("Java", "Python", "Kotlin", "Go")))
);
~~~

Kiểm thử này phụ thuộc vào thứ tự mà `HashSet` không cam kết. Thay vào đó, hãy so sánh nội dung như một tập hợp hoặc kiểm tra kích thước và khả năng chứa:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

Set<String> expected = new HashSet<>(Arrays.asList("Java", "Python", "Kotlin", "Go"));
Set<String> actual = new HashSet<>(Arrays.asList("Java", "Python", "Kotlin", "Go"));

assertEquals(expected, actual);
assertTrue(actual.contains("Java"));
~~~

Cách kiểm tra này xác nhận dữ liệu và tính duy nhất mà không áp đặt thứ tự.

## 3. LinkedHashSet: giữ thứ tự chèn

`LinkedHashSet<E>` kết hợp bảng băm với các liên kết duy trì thứ tự phần tử. Iterator duyệt theo thứ tự phần tử được thêm vào Set lần đầu tiên.

~~~java
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.Set;

public class LinkedHashSetIteration {
    public static void main(String[] args) {
        Set<String> steps = new LinkedHashSet<>();

        steps.add("Phân tích");
        steps.add("Thiết kế");
        steps.add("Lập trình");
        steps.add("Kiểm thử");
        steps.add("Thiết kế"); // Phần tử đã tồn tại

        Iterator<String> iterator = steps.iterator();

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }
}
~~~

Kết quả theo thứ tự:

~~~text
Phân tích
Thiết kế
Lập trình
Kiểm thử
~~~

Lệnh thêm `"Thiết kế"` lần thứ hai không tạo phần tử mới và cũng không chuyển phần tử đó đến cuối. Set vẫn giữ vị trí chèn ban đầu.

Nếu xóa một phần tử rồi thêm lại, lần thêm mới được xem là một lần chèn mới và phần tử xuất hiện ở cuối thứ tự:

~~~java
import java.util.Arrays;

Set<String> steps = new LinkedHashSet<>(
    Arrays.asList("Phân tích", "Thiết kế", "Lập trình")
);

steps.remove("Thiết kế");
steps.add("Thiết kế");

System.out.println(steps);
// [Phân tích, Lập trình, Thiết kế]
~~~

Dùng `LinkedHashSet` khi thứ tự thêm vào có ý nghĩa, chẳng hạn loại bỏ tên trùng lặp trong khi vẫn giữ thứ tự xuất hiện đầu tiên trong dữ liệu đầu vào.

## 4. TreeSet: duyệt theo thứ tự sắp xếp

`TreeSet<E>` triển khai `NavigableSet<E>` và lưu phần tử theo cấu trúc cây tìm kiếm cân bằng. Iterator mặc định duyệt theo thứ tự tăng dần của thứ tự tự nhiên hoặc comparator được cung cấp.

Với kiểu có thứ tự tự nhiên, phần tử cần triển khai `Comparable`. Ví dụ với chuỗi, thứ tự tự nhiên là thứ tự từ điển theo quy tắc so sánh của `String`:

~~~java
import java.util.Iterator;
import java.util.Set;
import java.util.TreeSet;

public class TreeSetIteration {
    public static void main(String[] args) {
        Set<String> names = new TreeSet<>();

        names.add("Minh");
        names.add("An");
        names.add("Dũng");
        names.add("Bình");

        Iterator<String> iterator = names.iterator();

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }
}
~~~

Kết quả:

~~~text
An
Bình
Dũng
Minh
~~~

Nếu muốn thứ tự khác, truyền một `Comparator` vào constructor:

~~~java
Set<String> names = new TreeSet<>(
    java.util.Comparator.reverseOrder()
);

names.add("Minh");
names.add("An");
names.add("Dũng");
names.add("Bình");

System.out.println(names);
// [Minh, Dũng, Bình, An]
~~~

Với `TreeSet`, thứ tự comparator cũng quyết định hai phần tử có được xem là cùng một phần tử hay không. Nếu comparator trả về 0 cho hai giá trị, Set xem chúng là tương đương trong thứ tự và chỉ giữ một giá trị, dù `equals()` có thể trả về false. Vì vậy, comparator nên nhất quán với `equals()` nếu muốn tuân thủ đầy đủ kỳ vọng chung của giao diện `Set`.

Ví dụ so sánh không phân biệt chữ hoa chữ thường:

~~~java
Set<String> tags = new TreeSet<>(
    String.CASE_INSENSITIVE_ORDER
);

tags.add("Java");
tags.add("JAVA");

System.out.println(tags.size()); // 1
System.out.println(tags);        // Chỉ giữ một trong hai cách viết
~~~

`TreeSet` còn cung cấp `descendingIterator()` để duyệt theo thứ tự ngược:

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> scores = new TreeSet<>(
    Arrays.asList(70, 90, 80, 100)
);

Iterator<Integer> descending = scores.descendingIterator();

while (descending.hasNext()) {
    System.out.println(descending.next());
}
// 100, 90, 80, 70
~~~

Dùng `TreeSet` khi ứng dụng cần phần tử được sắp xếp liên tục, cần truy vấn theo khoảng hoặc cần các thao tác như `first()`, `last()`, `higher()` và `lower()`.

## 5. So sánh ba loại Set

| Đặc điểm | HashSet | LinkedHashSet | TreeSet |
|---|---|---|---|
| Cấu trúc điển hình | Bảng băm | Bảng băm và liên kết thứ tự | Cây tìm kiếm cân bằng |
| Thứ tự duyệt | Không bảo đảm | Thứ tự chèn | Thứ tự tự nhiên hoặc Comparator |
| Phần tử trùng lặp | Không giữ phần tử trùng theo equals/hashCode | Không giữ phần tử trùng theo equals/hashCode | Không giữ hai phần tử so sánh bằng 0 |
| Truy cập phần tử theo giá trị | Trung bình O(1) | Trung bình O(1) | O(log n) |
| Thêm/xóa | Trung bình O(1) | Trung bình O(1) | O(log n) |
| Duyệt toàn bộ | O(size + capacity) theo cấu trúc bảng băm | O(n) | O(n) |
| Có thứ tự ổn định theo hợp đồng? | Không | Có, theo thứ tự chèn | Có, theo thứ tự sắp xếp |

Các độ phức tạp là mức điển hình, không phải cam kết thời gian tuyệt đối cho mọi đầu vào. Với `HashSet`, chi phí duyệt phụ thuộc cả số phần tử và capacity của bảng. Với `LinkedHashSet`, các liên kết thứ tự cho phép duyệt theo số phần tử đang có. Với `TreeSet`, thao tác tìm kiếm, thêm và xóa duy trì thứ tự bằng cây cân bằng.

## 6. Phần tử null và điều kiện so sánh

Các loại Set cũng khác nhau về cách xử lý `null`:

- `HashSet` cho phép một phần tử `null`.
- `LinkedHashSet` cũng cho phép một phần tử `null`; nó xuất hiện theo vị trí được thêm vào.
- `TreeSet` dùng thứ tự tự nhiên thường không chấp nhận `null`, vì không thể gọi phép so sánh tự nhiên trên giá trị này. Một comparator được thiết kế để xử lý `null` có thể cho phép nó.

Ví dụ, comparator có thể đặt `null` ở cuối:

~~~java
Set<String> values = new TreeSet<>(
    java.util.Comparator.nullsLast(
        java.util.Comparator.naturalOrder()
    )
);

values.add("An");
values.add(null);
values.add("Bình");

System.out.println(values); // [An, Bình, null]
~~~

Khi dùng `TreeSet`, mọi phần tử cần có khả năng so sánh theo cùng một quy tắc. Nếu phần tử không triển khai `Comparable` và không cung cấp comparator phù hợp, thao tác thêm có thể ném `ClassCastException`. Comparator cũng phải nhất quán, có tính bắc cầu và không thay đổi kết quả so sánh trong khi phần tử đang nằm trong Set.

## 7. Xóa phần tử trong khi duyệt

Cả ba loại Set chuẩn đều cung cấp iterator hỗ trợ `remove()`. Để xóa có điều kiện trong lúc duyệt, dùng iterator thay vì gọi `remove()` trực tiếp trên Set:

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.Set;

Set<Integer> numbers = new LinkedHashSet<>(
    Arrays.asList(1, 2, 3, 4, 5, 6)
);

Iterator<Integer> iterator = numbers.iterator();

while (iterator.hasNext()) {
    int number = iterator.next();

    if (number % 2 == 0) {
        iterator.remove();
    }
}

System.out.println(numbers); // [1, 3, 5]
~~~

Gọi `numbers.remove(number)` trực tiếp trong vòng for-each có thể làm iterator đang duyệt phát hiện thay đổi cấu trúc và ném `ConcurrentModificationException` ở lần thao tác tiếp theo.

Sau khi gọi `iterator.remove()`, iterator được phép tiếp tục duyệt. Hợp đồng chung yêu cầu chỉ xóa được phần tử vừa được trả về bởi lần `next()` gần nhất; không thể gọi `remove()` hai lần liên tiếp mà không có lần `next()` thành công mới.

## 8. Fail-fast và thay đổi collection

Iterator của `HashSet`, `LinkedHashSet` và `TreeSet` trong Java Collections Framework là fail-fast trong các tình huống thay đổi cấu trúc không được phép. Nếu Set bị thêm hoặc xóa phần tử trực tiếp trong lúc một iterator đang duyệt, thao tác duyệt tiếp theo có thể ném `ConcurrentModificationException`.

Ví dụ:

~~~java
Set<String> values = new HashSet<>(
    Arrays.asList("A", "B", "C")
);

for (String value : values) {
    if (value.equals("B")) {
        values.add("D"); // Sửa Set trực tiếp khi đang duyệt
    }
}
~~~

Hành vi fail-fast chỉ là cơ chế phát hiện lỗi best-effort. Không được dựa vào ngoại lệ này để điều phối luồng hoặc bảo đảm an toàn khi nhiều thread cùng sửa collection. Nếu cần truy cập đồng thời, hãy chọn cấu trúc đồng thời phù hợp, dùng snapshot hoặc đồng bộ hóa thao tác theo một chính sách nhất quán.

Thay đổi giá trị của một đối tượng đang nằm trong Set cũng cần cẩn trọng. Với `HashSet`, nếu trường tham gia `hashCode()` hoặc `equals()` bị thay đổi sau khi thêm phần tử, việc tìm hoặc xóa phần tử đó có thể không còn hoạt động như mong đợi. Với `TreeSet`, thay đổi trường tham gia `compareTo()` hoặc comparator có thể phá vỡ thứ tự cây. Hãy tránh thay đổi các thuộc tính quyết định định danh hoặc thứ tự của phần tử khi nó đang nằm trong Set.

## 9. Kiểm thử thứ tự duyệt đúng theo hợp đồng

Kiểm thử nên xác nhận đúng loại thứ tự mà collection cam kết:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.TreeSet;

import org.junit.jupiter.api.Test;

class SetIterationOrderTest {
    @Test
    void hashSetContainsAllElementsWithoutAssumingOrder() {
        Set<String> values = new HashSet<>(
            Arrays.asList("Java", "Python", "Kotlin")
        );

        assertEquals(3, values.size());
        assertTrue(values.containsAll(
            Arrays.asList("Java", "Python", "Kotlin")
        ));
    }

    @Test
    void linkedHashSetPreservesInsertionOrder() {
        Set<String> values = new LinkedHashSet<>();
        values.add("Java");
        values.add("Python");
        values.add("Kotlin");
        values.add("Python");

        assertEquals(
            Arrays.asList("Java", "Python", "Kotlin"),
            new ArrayList<>(values)
        );
    }

    @Test
    void treeSetUsesNaturalOrder() {
        Set<Integer> values = new TreeSet<>(
            Arrays.asList(40, 10, 30, 20)
        );

        assertEquals(
            Arrays.asList(10, 20, 30, 40),
            new ArrayList<>(values)
        );
    }

    @Test
    void treeSetUsesProvidedComparator() {
        Set<Integer> values = new TreeSet<>(
            java.util.Comparator.reverseOrder()
        );
        values.addAll(Arrays.asList(10, 40, 20, 30));

        assertEquals(
            Arrays.asList(40, 30, 20, 10),
            new ArrayList<>(values)
        );
    }

    @Test
    void iteratorTraversesAndCanRemove() {
        Set<Integer> values = new LinkedHashSet<>(
            Arrays.asList(1, 2, 3, 4)
        );
        Iterator<Integer> iterator = values.iterator();

        while (iterator.hasNext()) {
            if (iterator.next() % 2 == 0) {
                iterator.remove();
            }
        }

        assertEquals(Arrays.asList(1, 3), new ArrayList<>(values));
    }
}
~~~

Không kiểm tra thứ tự cụ thể của `HashSet`, bởi thứ tự đó không thuộc hợp đồng. Với `LinkedHashSet`, kiểm tra đúng thứ tự chèn. Với `TreeSet`, kiểm tra thứ tự sắp xếp theo comparator hoặc thứ tự tự nhiên đang sử dụng.

Cũng nên kiểm tra phần tử trùng lặp, `null` theo loại Set, comparator có kết quả bằng 0 và thao tác xóa trong khi duyệt. Những trường hợp này giúp phát hiện việc nhầm lẫn giữa thứ tự, tính duy nhất và khả năng sửa đổi.

## 10. Chọn Set theo yêu cầu của ứng dụng

Hãy bắt đầu từ ý nghĩa của thứ tự:

- Chọn `HashSet` khi chỉ cần kiểm tra thành viên và loại bỏ trùng lặp, không quan tâm thứ tự duyệt.
- Chọn `LinkedHashSet` khi cần loại bỏ trùng lặp nhưng vẫn giữ thứ tự xuất hiện đầu tiên.
- Chọn `TreeSet` khi cần dữ liệu luôn được sắp xếp hoặc cần truy vấn theo khoảng và các phép tìm phần tử lân cận.

Nếu client cần duyệt dữ liệu mà không thay đổi nó, có thể dùng `Iterable<E>` hoặc `Iterator<E>`. Nếu cần xóa phần tử trong lượt duyệt, hãy xác nhận iterator cụ thể hỗ trợ `remove()`. Đừng suy ra khả năng xóa từ việc các collection cùng triển khai `Set<E>`.

Cùng một giao thức Iterator giúp client sử dụng nhiều cấu trúc Set mà không phụ thuộc vào cách lưu trữ. Tuy nhiên, thứ tự duyệt là một phần quan trọng trong hợp đồng của từng loại collection: HashSet không cam kết thứ tự, LinkedHashSet giữ thứ tự chèn, còn TreeSet duyệt theo thứ tự sắp xếp. Chọn đúng collection và kiểm thử đúng hợp đồng giúp chương trình có hành vi rõ ràng, ổn định và dễ bảo trì.

