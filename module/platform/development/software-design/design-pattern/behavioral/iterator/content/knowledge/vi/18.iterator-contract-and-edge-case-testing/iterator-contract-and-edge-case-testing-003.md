# Kiểm thử null, phần tử trùng và phần tử ở hai đầu tập hợp

Một bài kiểm thử iterator tốt không chỉ xác nhận rằng các phần tử bình thường được trả về đúng thứ tự. Nó còn cần kiểm tra các giá trị dễ bị xử lý sai như **null**, những phần tử có giá trị bằng nhau, và các vị trí biên của nguồn dữ liệu: trước phần tử đầu tiên, sau phần tử cuối cùng, collection rỗng hoặc chỉ có một phần tử.

Các trường hợp này giúp phát hiện những lỗi phổ biến trong iterator tự cài đặt: dùng null làm dấu hiệu hết dữ liệu, bỏ qua phần tử trùng, trả về sai phần tử cuối cùng, hoặc không ném ngoại lệ khi đã duyệt hết. Tuy nhiên, kết quả mong đợi phải dựa trên hợp đồng của collection cụ thể. **List** có thể giữ nhiều phần tử trùng và nhiều giá trị null; **Set** loại bỏ phần tử trùng theo quy tắc bằng nhau của nó; một số collection như **ArrayDeque** không cho phép null.

Bài học này xây dựng bộ kiểm thử theo hợp đồng của **Iterator<E>**, phân biệt chính sách null và phần tử trùng của các collection, rồi kiểm tra hai đầu của danh sách bằng **Iterator** và **ListIterator**.

## 1. Xác định hợp đồng trước khi viết test

Một iterator tiến một chiều cung cấp hai thao tác cốt lõi:

- **hasNext()** cho biết còn phần tử để lấy hay không.
- **next()** trả về phần tử tiếp theo và tiến trạng thái duyệt.

Nếu không còn phần tử, **next()** phải ném **NoSuchElementException**. Không được dùng giá trị trả về null để biểu thị rằng iterator đã hết, bởi null có thể là một phần tử hợp lệ của collection.

Với một nguồn có thứ tự và có n phần tử, một lượt duyệt đúng phải trả về đúng n phần tử theo thứ tự được nguồn quy định. Điều này bao gồm cả phần tử null và các lần xuất hiện lặp lại. Iterator không tự loại bỏ phần tử trùng; chính sách đó thuộc về collection.

Một bộ test nên kiểm tra ít nhất:

1. Phần tử null được trả về như dữ liệu nếu nguồn cho phép null.
2. Các phần tử bằng nhau vẫn được trả về đủ số lần nếu nguồn là loại cho phép trùng.
3. Phần tử đầu tiên và cuối cùng không bị bỏ sót hoặc lặp sai.
4. Collection rỗng không có phần tử tiếp theo; gọi **next()** phải ném ngoại lệ.
5. Collection một phần tử có đúng một lần lấy thành công.
6. Sau khi duyệt hết, **hasNext()** luôn trả về false và **next()** ném **NoSuchElementException**.

## 2. Kiểm thử null: phân biệt phần tử null với hết dữ liệu

### 2.1. Null có thể là một phần tử bình thường

**ArrayList** và **LinkedList** cho phép chứa nhiều giá trị null. Với những collection này, iterator phải trả về null tại đúng vị trí của phần tử đó:

~~~java
List<String> values = Arrays.asList(null, "An", null, "Binh");
Iterator<String> iterator = values.iterator();

while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}
~~~

Kết quả có bốn lượt lấy: null, An, null, Binh. Sau lượt thứ tư, **hasNext()** trả về false. Nếu iterator dùng null làm sentinel cho trạng thái hết dữ liệu, hai phần tử null hợp lệ sẽ bị nhầm thành kết thúc sớm.

Quy tắc an toàn là dùng **hasNext()** để xác định còn phần tử hay không. Giá trị trả về của **next()** có thể là null nếu collection cho phép.

### 2.2. Chính sách null phụ thuộc loại collection

| Collection | Cho phép null? | Chính sách phần tử trùng |
|---|---|---|
| **ArrayList** | Có, nhiều phần tử null | Giữ mọi lần xuất hiện |
| **LinkedList** | Có, nhiều phần tử null | Giữ mọi lần xuất hiện |
| **LinkedHashSet** | Có tối đa một null | Loại bỏ phần tử trùng theo equals/hashCode |
| **HashSet** | Có tối đa một null | Loại bỏ phần tử trùng theo equals/hashCode |
| **ArrayDeque** | Không | Cho phép phần tử trùng |
| **List.of(...)** (Java 9+) | Không | Cho phép phần tử trùng, danh sách không thể sửa |

Không nên viết một test chung yêu cầu mọi **Iterable** phải chấp nhận null. Ví dụ, **ArrayDeque.add(null)** ném **NullPointerException**. **List.of((String) null)** cũng ném **NullPointerException**. Đây là chính sách của collection, không phải vi phạm hợp đồng của iterator.

### 2.3. Phần tử null khác với nguồn null

Cần phân biệt hai trường hợp:

- Một collection hợp lệ có chứa phần tử null: iterator có thể trả về null.
- Chính tham chiếu collection hoặc **Iterable** là null: không có iterator để lấy; lời gọi **iterator()** trên tham chiếu null gây **NullPointerException**.

Nếu một API nhận **Iterable<T>**, hãy quy định rõ nó có chấp nhận tham chiếu nguồn null hay không. Thông thường, API có thể từ chối nguồn null ngay tại biên bằng **Objects.requireNonNull(source)**, trong khi vẫn cho phép các phần tử null nếu collection hỗ trợ.

## 3. Kiểm thử phần tử trùng: List giữ, Set loại bỏ

### 3.1. Iterator của List phải giữ đủ số lần xuất hiện

Một **List** có thể chứa nhiều phần tử bằng nhau. Iterator cần trả về từng vị trí, kể cả khi giá trị của hai phần tử giống nhau:

~~~java
List<String> names = Arrays.asList("An", "Binh", "An");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// An
// Binh
// An
~~~

Nếu iterator dùng một **Set** tạm để loại bỏ trùng, nó sẽ làm thay đổi ngữ nghĩa của **List** và bỏ mất một lần xuất hiện hợp lệ. Iterator chỉ có trách nhiệm duyệt dữ liệu theo hợp đồng của nguồn.

### 3.2. Phân biệt bằng nhau với cùng một đối tượng

Hai phần tử có thể **equals()** bằng nhau nhưng là hai đối tượng khác nhau. Nếu bài toán cần xác minh iterator giữ đúng tham chiếu ở từng vị trí, kiểm tra cả giá trị lẫn identity:

~~~java
String first = new String("An");
String second = new String("An");
List<String> values = Arrays.asList(first, second);

Iterator<String> iterator = values.iterator();
String actualFirst = iterator.next();
String actualSecond = iterator.next();

assertEquals(actualFirst, actualSecond);
assertNotSame(actualFirst, actualSecond);
assertSame(first, actualFirst);
assertSame(second, actualSecond);
~~~

**assertEquals()** kiểm tra giá trị theo **equals()**; **assertSame()** kiểm tra hai tham chiếu có trỏ đến cùng đối tượng hay không. Với iterator trả về chính các phần tử được lưu trong collection, hai phần tử khác nhau nhưng bằng nhau vẫn phải được trả về đúng tham chiếu ở đúng vị trí.

### 3.3. Set có hợp đồng khác List

**Set** không giữ nhiều phần tử trùng theo định nghĩa của nó. Khi thêm một giá trị bằng với phần tử đã có, thao tác thêm không tạo một lần xuất hiện mới. Vì vậy, test iterator của **Set** cần kiểm tra số phần tử theo nội dung thực tế của tập hợp, không kỳ vọng các lần thêm trùng được lặp lại.

Khi cần test thứ tự xác định, dùng **LinkedHashSet** thay vì **HashSet**:

~~~java
Set<String> names = new LinkedHashSet<>();
names.add("An");
names.add("Binh");
names.add("An"); // Không tạo phần tử thứ ba

System.out.println(names); // [An, Binh]
~~~

**HashSet** không cam kết thứ tự lặp ổn định. Một test so sánh thứ tự cụ thể của **HashSet** có thể mong đợi điều mà hợp đồng không bảo đảm. Nếu chỉ cần xác minh tập giá trị, so sánh theo ngữ nghĩa tập hợp hoặc dùng một collection có thứ tự rõ ràng.

## 4. Kiểm thử hai đầu của collection

### 4.1. Collection rỗng

Với collection rỗng, iterator không có phần tử nào:

~~~java
Iterator<String> iterator = Collections.<String>emptyList().iterator();

assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

Test này xác minh iterator không trả về null giả để biểu thị hết dữ liệu. Nó phải báo hết bằng **hasNext()** và ném **NoSuchElementException** nếu caller vẫn gọi **next()**.

### 4.2. Collection chỉ có một phần tử

Collection một phần tử là trường hợp biên quan trọng vì đầu và cuối cùng là cùng một phần tử:

~~~java
Iterator<String> iterator = Collections.singletonList("only").iterator();

assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext()); // Gọi lại không làm tiến cursor
assertEquals("only", iterator.next());
assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

Gọi **hasNext()** nhiều lần không được tiêu thụ phần tử. Chỉ **next()** mới tiến trạng thái duyệt.

### 4.3. Phần tử đầu và cuối của List

Với **List**, thứ tự phần tử được xác định theo chỉ số. Test cần xác minh phần tử đầu tiên có chỉ số 0 và phần tử cuối cùng có chỉ số size() - 1:

~~~java
List<String> values = Arrays.asList("first", "middle", "last");

Iterator<String> forward = values.iterator();
assertEquals("first", forward.next());

ListIterator<String> fromEnd = values.listIterator(values.size());
assertEquals("last", fromEnd.previous());
~~~

Với **ListIterator**, vị trí **list.size()** là khoảng trống sau phần tử cuối cùng. Ở vị trí này, **hasNext()** là false và **hasPrevious()** là true nếu danh sách không rỗng. **previous()** lấy phần tử cuối cùng rồi đưa con trỏ về trước phần tử đó.

### 4.4. Duyệt xuôi rồi quay lại

Một test hữu ích khác kiểm tra việc đổi hướng tại cùng vị trí:

~~~java
List<String> values = Arrays.asList("first", "middle", "last");
ListIterator<String> iterator = values.listIterator(1);

assertEquals("middle", iterator.next());
assertEquals("middle", iterator.previous());
assertEquals("middle", iterator.next());
~~~

Sau khi **next()** trả về phần tử ở bên phải con trỏ, con trỏ nằm sau phần tử đó. Gọi **previous()** ngay lập tức trả lại chính phần tử vừa lấy. Sau đó, **next()** lại trả về phần tử đó. Test này bắt được lỗi cập nhật cursor sai một vị trí.

## 5. Bộ kiểm thử JUnit 5 hoàn chỉnh

Các test sau dùng **ArrayList**, **LinkedHashSet** và **ListIterator** để kiểm tra chính sách của nguồn cùng hợp đồng duyệt. Có thể áp dụng cùng cấu trúc cho iterator tự cài đặt của module.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import java.util.Set;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IteratorNullDuplicateBoundaryTest {
    private static <T> List<T> drain(Iterator<T> iterator) {
        List<T> result = new ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }

    @Test
    void listIteratorPreservesNullElements() {
        List<String> values = Arrays.asList(null, "An", null, "Binh");

        assertEquals(Arrays.asList(null, "An", null, "Binh"),
                drain(values.iterator()));
    }

    @Test
    void listIteratorPreservesEqualElementsAndTheirReferences() {
        String first = new String("An");
        String second = new String("An");
        List<String> values = Arrays.asList(first, second, first);

        List<String> actual = drain(values.iterator());

        assertEquals(Arrays.asList("An", "An", "An"), actual);
        assertSame(first, actual.get(0));
        assertSame(second, actual.get(1));
        assertSame(first, actual.get(2));
    }

    @Test
    void linkedHashSetCollapsesDuplicatesAndKeepsOneNull() {
        Set<String> values = new LinkedHashSet<>();

        assertTrue(values.add(null));
        assertFalse(values.add(null));
        assertTrue(values.add("An"));
        assertFalse(values.add(new String("An")));

        assertEquals(Arrays.asList(null, "An"), drain(values.iterator()));
    }

    @Test
    void collectionNullPoliciesAreNotTheSame() {
        Deque<String> deque = new ArrayDeque<>();
        deque.add("An");
        deque.add("An"); // Deque cho phép trùng

        assertEquals(Arrays.asList("An", "An"), drain(deque.iterator()));
        assertThrows(NullPointerException.class, () -> deque.add(null));
        assertThrows(NullPointerException.class, () -> List.of((String) null));
    }

    @Test
    void emptyIteratorReportsNoElementAndNextThrows() {
        Iterator<String> iterator = Collections.<String>emptyList().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void singletonIteratorReturnsExactlyOneElement() {
        Iterator<String> iterator = Collections.singletonList("only").iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void forwardAndReverseIterationReachBothEnds() {
        List<String> values = Arrays.asList("first", "middle", "last");

        Iterator<String> forward = values.iterator();
        assertEquals("first", forward.next());

        ListIterator<String> fromEnd = values.listIterator(values.size());
        assertFalse(fromEnd.hasNext());
        assertTrue(fromEnd.hasPrevious());
        assertEquals("last", fromEnd.previous());
        assertEquals(2, fromEnd.nextIndex());
    }

    @Test
    void listIteratorCanMoveAcrossTheSameElementInBothDirections() {
        List<String> values = Arrays.asList("first", "middle", "last");
        ListIterator<String> iterator = values.listIterator(1);

        assertEquals("middle", iterator.next());
        assertEquals("middle", iterator.previous());
        assertEquals("middle", iterator.next());
    }
}
~~~

**List.of()** được giới thiệu từ Java 9. Nếu dự án dùng Java 8, bỏ assertion dành cho **List.of()** hoặc chạy phần kiểm tra đó trong một profile tương thích Java 9 trở lên.

## 6. Các lỗi thường gặp khi viết test

| Cách kiểm thử sai | Vì sao sai | Cách kiểm thử đúng |
|---|---|---|
| Coi **next() == null** là hết dữ liệu | Null có thể là phần tử hợp lệ | Kiểm tra **hasNext()** và yêu cầu **NoSuchElementException** sau phần tử cuối |
| Mong **ArrayList** loại bỏ phần tử trùng | List giữ các lần xuất hiện theo vị trí | So sánh đủ số phần tử và đúng thứ tự |
| Mong **Set** trả về các lần thêm trùng | Set không lưu phần tử trùng theo equals/hashCode | Kiểm tra chính sách loại bỏ trùng của Set |
| Khẳng định mọi collection cho phép null | Một số collection từ chối null | Kiểm tra chính sách của implementation cụ thể |
| Kiểm tra thứ tự cụ thể của **HashSet** | HashSet không cam kết thứ tự lặp ổn định | Dùng List hoặc LinkedHashSet khi thứ tự là một phần của test |
| Chỉ test collection nhiều phần tử | Bỏ sót lỗi ở trạng thái rỗng hoặc một phần tử | Bổ sung empty, singleton, first và last |
| Gọi **hasNext()** một lần duy nhất | Không phát hiện việc hasNext() vô tình tiến cursor | Gọi nhiều lần trước next() và xác minh phần tử không đổi |

## 7. Áp dụng cho iterator tự cài đặt

Khi viết iterator riêng cho một cấu trúc dữ liệu, hãy kiểm tra các trường hợp theo từng lớp:

1. **Dữ liệu:** phần tử null, phần tử bằng nhau, phần tử cùng tham chiếu, phần tử đầu và cuối.
2. **Trạng thái:** iterator mới tạo, còn một phần tử, đã cạn, gọi **hasNext()** nhiều lần.
3. **Ngoại lệ:** gọi **next()** sau khi hết dữ liệu phải ném **NoSuchElementException**; thao tác tùy chọn không được hỗ trợ phải ném **UnsupportedOperationException**.
4. **Thứ tự:** nguồn có thứ tự phải trả về đúng thứ tự; nguồn không cam kết thứ tự không được kiểm thử bằng một thứ tự tình cờ.
5. **Chính sách collection:** không áp đặt quy tắc null hoặc duplicate của **List** lên **Set**, hoặc ngược lại.

Với nguồn có thể duyệt hai chiều, bổ sung kiểm thử **previous()** ở vị trí đầu, **next()** ở vị trí cuối, và việc đi xuôi rồi đi ngược qua cùng một phần tử. Với nguồn chỉ hỗ trợ duyệt một chiều, tập trung vào **hasNext()**, **next()** và trạng thái đã cạn.

## 8. Ghi nhớ

- Null có thể là dữ liệu; trạng thái hết iterator được xác định bằng **hasNext()**.
- **List** giữ các phần tử trùng và các lần xuất hiện null nếu implementation cho phép.
- **Set** loại bỏ phần tử trùng theo hợp đồng của nó; không giả định Set có thứ tự.
- Collection rỗng và collection một phần tử là hai trường hợp biên bắt buộc nên có test.
- Phần tử đầu có chỉ số 0; phần tử cuối của List có chỉ số **size() - 1**.
- Với **ListIterator**, vị trí **size()** nằm sau phần tử cuối; gọi **previous()** từ đó sẽ lấy phần tử cuối cùng.
- Sau khi iterator hết phần tử, **next()** phải ném **NoSuchElementException**.

Kiểm thử null, phần tử trùng và hai đầu collection giúp xác nhận iterator giữ nguyên ngữ nghĩa của nguồn dữ liệu trong cả những trường hợp dễ bị bỏ sót. Khi test bám đúng hợp đồng của **Iterable**, **Iterator**, **List** và **Set**, ta có thể phát hiện lỗi cursor và lỗi xử lý dữ liệu mà không áp đặt một chính sách chung sai cho mọi collection.
