# Kiểm thử gọi hasNext() nhiều lần mà kết quả duyệt không bị thay đổi

## Mục tiêu bài học

Phương thức **hasNext()** cho biết iterator còn phần tử để trả về hay không. Việc kiểm tra này thường được gọi nhiều lần trước khi lấy phần tử: vòng lặp có thể kiểm tra ở điều kiện, mã gỡ lỗi có thể kiểm tra thêm, hoặc một thành phần gọi **hasNext()** để quyết định có tiếp tục xử lý hay không.

Một iterator được thiết kế đúng phải giữ nguyên vị trí duyệt khi chỉ gọi **hasNext()**. Nếu nguồn dữ liệu không thay đổi và không có thao tác làm tiến iterator, các lần gọi lặp lại phải cho cùng câu trả lời; phần tử mà **next()** trả về sau đó vẫn phải là phần tử kế tiếp ban đầu.

Mẫu Iterator giúp mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Vì vậy, hành vi ổn định của **hasNext()** là điều kiện quan trọng để vòng for-each, vòng while và các thành phần sử dụng iterator có thể phối hợp an toàn.

Sau bài này, bạn có thể:

- Giải thích vì sao gọi **hasNext()** nhiều lần không được làm mất hoặc bỏ qua phần tử.
- Phân biệt kiểm tra còn phần tử với thao tác lấy và tiến tới phần tử tiếp theo.
- Cài đặt **hasNext()** cho iterator dựa trên mảng, danh sách liên kết và iterator có lọc.
- Dùng bộ đệm để hỗ trợ look-ahead mà không tiêu thụ phần tử của iterator bên ngoài.
- Thiết kế kiểm thử cho chuỗi gọi **hasNext()**, **next()**, **remove()** và trường hợp hết dữ liệu.
- Nhận biết giới hạn của tính ổn định khi collection thay đổi hoặc được truy cập đồng thời.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. Vai trò của hasNext() trong hợp đồng Iterator

Giao diện **Iterator<E>** tách hai câu hỏi:

- **hasNext()**: còn phần tử tiếp theo để duyệt không?
- **next()**: phần tử tiếp theo là gì, và sau đó trạng thái duyệt chuyển đi đâu?

Một vòng lặp thông thường có dạng:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    process(name);
}
~~~

Vòng lặp có thể gọi **hasNext()** ở điều kiện mỗi lần lặp. Một đoạn mã khác cũng có thể kiểm tra trước khi quyết định gọi hàm xử lý:

~~~java
if (iterator.hasNext()) {
    log("Còn dữ liệu");
}

if (iterator.hasNext()) {
    String value = iterator.next();
    process(value);
}
~~~

Nếu nguồn dữ liệu không thay đổi, hai lần kiểm tra trên phải cùng nhận được câu trả lời. Lần gọi **next()** vẫn lấy phần tử đầu tiên chưa được duyệt; lần kiểm tra trước đó không được âm thầm tiêu thụ phần tử.

Có thể mô tả nguyên tắc như sau:

~~~text
Trạng thái ban đầu: cursor ở phần tử A

hasNext() -> true
hasNext() -> true
hasNext() -> true

next()    -> A
Trạng thái mới: cursor ở phần tử B
~~~

Các lần **hasNext()** chỉ quan sát trạng thái. Chính **next()** mới trả về phần tử và tiến trạng thái duyệt.

## 2. Tính ổn định của hasNext() không có nghĩa mọi nguồn luôn bất biến

Cần xác định điều kiện khi nói rằng nhiều lần gọi **hasNext()** cho cùng kết quả: nguồn dữ liệu không thay đổi và iterator không bị tiến bởi một thao tác khác.

Với một danh sách không bị sửa đổi, nếu iterator còn phần tử thì gọi **hasNext()** nhiều lần liên tiếp vẫn trả về **true**. Khi đã hết, các lần kiểm tra tiếp theo vẫn trả về **false**.

~~~java
List<String> values = List.of("A", "B");
Iterator<String> iterator = values.iterator();

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true

System.out.println(iterator.next());    // A
System.out.println(iterator.hasNext()); // true
~~~

Tính ổn định này không khẳng định rằng kết quả **hasNext()** luôn bất biến trong mọi hoàn cảnh. Nếu collection bị thay đổi, iterator fail-fast có thể ném **ConcurrentModificationException**; iterator của collection đồng thời có thể quan sát nguồn theo hợp đồng snapshot hoặc weakly consistent.

Vì vậy, hãy dùng quy tắc thực tế sau:

- Khi nguồn ổn định và không gọi **next()**, **remove()** hoặc thao tác cập nhật làm thay đổi trạng thái iterator, gọi **hasNext()** lặp lại không được làm tiến lượt duyệt.
- Khi nguồn thay đổi, kết quả phụ thuộc hợp đồng của iterator và collection.
- Không dùng việc gọi **hasNext()** nhiều lần như một cơ chế khóa hoặc đồng bộ dữ liệu.

## 3. Cài đặt hasNext() cho iterator dùng mảng

Với tập hợp dùng mảng, iterator thường giữ một biến **cursor** là chỉ số của phần tử tiếp theo. Nếu tập hợp có kích thước logic **size**, điều kiện còn phần tử là **cursor < size**.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class ArrayIterator<E> implements Iterator<E> {
    private final E[] elements;
    private final int size;
    private int cursor;

    ArrayIterator(E[] elements, int size) {
        this.elements = elements;
        this.size = size;

        if (size < 0 || size > elements.length) {
            throw new IllegalArgumentException("size không hợp lệ");
        }
    }

    @Override
    public boolean hasNext() {
        return cursor < size;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        return elements[cursor++];
    }
}
~~~

**hasNext()** chỉ so sánh cursor với size. Phương thức không tăng cursor, không đọc phần tử rồi bỏ đi, cũng không thay đổi dữ liệu trong mảng.

Ví dụ:

~~~java
String[] source = {"A", "B", "C"};
Iterator<String> iterator = new ArrayIterator<>(source, source.length);

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true
System.out.println(iterator.next());    // A
System.out.println(iterator.next());    // B
~~~

Dù kiểm tra hai lần, iterator vẫn trả về A trước, sau đó mới đến B.

Không nên viết **return elements[cursor++] != null** trong **hasNext()**. Cách đó vừa làm tăng cursor vừa nhầm lẫn giá trị **null** với trạng thái kết thúc. Nếu nguồn cho phép phần tử null, **hasNext()** vẫn phải trả về true khi phần tử kế tiếp là null.

## 4. Cài đặt hasNext() cho danh sách liên kết

Với danh sách liên kết đơn, iterator thường giữ tham chiếu tới nút kế tiếp. Điều kiện còn phần tử là tham chiếu đó khác **null**.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class NodeIterator<E> implements Iterator<E> {
    private Node<E> nextNode;

    NodeIterator(Node<E> head) {
        this.nextNode = head;
    }

    @Override
    public boolean hasNext() {
        return nextNode != null;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        E value = nextNode.item;
        nextNode = nextNode.next;
        return value;
    }

    private static final class Node<E> {
        private final E item;
        private Node<E> next;

        private Node(E item) {
            this.item = item;
        }
    }
}
~~~

Ở đây, **hasNext()** chỉ kiểm tra xem còn nút hay không. Nó không chuyển **nextNode** sang nút tiếp theo. Việc cập nhật tham chiếu chỉ xảy ra trong **next()**.

Đừng nhầm **nextNode == null** với **nextNode.item == null**. Một nút vẫn tồn tại có thể chứa giá trị null nếu danh sách cho phép; trong trường hợp đó iterator vẫn còn phần tử để trả về.

## 5. Lỗi thường gặp: tiến cursor trong hasNext()

Đoạn mã sau sai:

~~~java
@Override
public boolean hasNext() {
    return cursor++ < size;
}
~~~

Mỗi lần gọi **hasNext()** làm cursor tăng lên. Chỉ một lần kiểm tra cũng có thể bỏ qua phần tử đầu tiên; kiểm tra nhiều lần càng làm iterator tiến nhanh hơn dự kiến.

Ví dụ với ba phần tử và cursor ban đầu bằng 0:

| Lần gọi | cursor trước gọi | Kết quả | cursor sau gọi |
|---|---:|---|---:|
| hasNext() lần 1 | 0 | true | 1 |
| hasNext() lần 2 | 1 | true | 2 |
| next() | 2 | Trả về phần tử ở vị trí 2 | 3 |

Hai phần tử đầu đã bị bỏ qua dù **next()** chưa từng trả về chúng.

Một lỗi tương tự là gọi **next()** bên trong **hasNext()** để “thử xem còn dữ liệu không”:

~~~java
@Override
public boolean hasNext() {
    try {
        next();
        return true;
    } catch (NoSuchElementException ex) {
        return false;
    }
}
~~~

Cách viết này tiêu thụ phần tử trong lúc kiểm tra. Khi mã gọi thực sự gọi **next()**, iterator đã ở phần tử tiếp theo và có thể bỏ sót dữ liệu.

**Quy tắc:** hasNext() không được làm thay đổi tiến độ quan sát được của iterator. Nếu thuật toán cần đọc trước nguồn để xác định có phần tử phù hợp, hãy lưu phần tử đó vào bộ đệm riêng.

## 6. Look-ahead và iterator có lọc: khi nào cần bộ đệm?

Một iterator lọc chỉ trả về phần tử thỏa điều kiện. Để biết có phần tử phù hợp tiếp theo hay không, nó có thể phải đọc nhiều phần tử từ iterator nguồn.

Ví dụ nguồn có các giá trị:

~~~text
1, 2, 3, 4, 5, 6
~~~

Iterator lọc chỉ trả về số chẵn. Khi **hasNext()** lần đầu được gọi, nó có thể phải đọc 1 rồi 2 từ nguồn để tìm ứng viên phù hợp. Nếu không lưu 2 lại, lần gọi **next()** sau đó sẽ bỏ lỡ phần tử này.

Giải pháp là giữ một giá trị đệm cùng cờ cho biết bộ đệm đang chứa phần tử hay không:

- **nextValue** lưu phần tử phù hợp đã tìm thấy.
- **ready** cho biết bộ đệm có phần tử đang chờ, kể cả khi giá trị đó là null.
- **finished** cho biết nguồn đã được kiểm tra đến cuối và không còn phần tử phù hợp.

Ví dụ:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

final class FilteringIterator<E> implements Iterator<E> {
    private final Iterator<? extends E> source;
    private final Predicate<? super E> predicate;

    private E nextValue;
    private boolean ready;
    private boolean finished;

    FilteringIterator(
            Iterator<? extends E> source,
            Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source);
        this.predicate = Objects.requireNonNull(predicate);
    }

    private void prepare() {
        if (ready || finished) {
            return;
        }

        while (source.hasNext()) {
            E candidate = source.next();

            if (predicate.test(candidate)) {
                nextValue = candidate;
                ready = true;
                return;
            }
        }

        finished = true;
    }

    @Override
    public boolean hasNext() {
        prepare();
        return ready;
    }

    @Override
    public E next() {
        prepare();

        if (!ready) {
            throw new NoSuchElementException();
        }

        E result = nextValue;
        nextValue = null;
        ready = false;
        return result;
    }
}
~~~

Phương thức **prepare()** có thể tiêu thụ iterator nguồn để tìm ứng viên. Tuy nhiên, nó chỉ làm điều đó khi chưa có phần tử đệm và nguồn chưa được xác nhận là hết. Khi đã đặt **ready = true**, những lần **hasNext()** tiếp theo chỉ trả về true mà không đọc thêm nguồn.

Vì vậy, cần phân biệt hai mức trạng thái:

- Iterator lọc có thể tiến iterator nguồn nội bộ để tìm phần tử phù hợp.
- Đối với mã sử dụng iterator lọc, phần tử đệm vẫn là phần tử kế tiếp và chưa bị tiêu thụ.

Bộ đệm giúp bảo toàn hợp đồng nhìn từ bên ngoài. Việc tìm trước phần tử không đồng nghĩa với việc làm mất phần tử đó.

### Vì sao cần cờ ready riêng?

Không thể dùng **nextValue != null** để cho biết bộ đệm có phần tử. Nếu nguồn cho phép null và predicate chấp nhận null, phần tử đệm hợp lệ có thể chính là null.

Cờ **ready** biểu diễn sự tồn tại của phần tử, còn **nextValue** biểu diễn giá trị phần tử. Hai thông tin này phải được tách biệt.

Ví dụ:

~~~java
List<String> values = Arrays.asList("A", null, "B");

Iterator<String> filtered = new FilteringIterator<>(
        values.iterator(),
        value -> value == null || value.equals("B")
);

System.out.println(filtered.hasNext()); // true
System.out.println(filtered.hasNext()); // true
System.out.println(filtered.next());    // null
System.out.println(filtered.next());    // B
System.out.println(filtered.hasNext()); // false
~~~

Sau hai lần kiểm tra, iterator vẫn giữ null trong bộ đệm. Lần **next()** đầu trả về null; lần tiếp theo trả về B.

## 7. Trạng thái và chuyển trạng thái

Với iterator đơn giản, có thể xem trạng thái duyệt qua cursor:

~~~text
READY(i) --next()--> READY(i + 1)
    |                    |
 hasNext()            hasNext()
    |                    |
    v                    v
   true                 true

READY(size) --hasNext()--> false
READY(size) --next()-----> NoSuchElementException
~~~

Với iterator có bộ đệm, trạng thái có thêm cờ:

| ready | finished | Ý nghĩa | hasNext() |
|---:|---:|---|---|
| false | false | Chưa tìm phần tử phù hợp; có thể cần chuẩn bị | Gọi prepare(), sau đó trả trạng thái mới |
| true | false | Có phần tử trong bộ đệm | true |
| false | true | Đã duyệt hết nguồn, không còn kết quả | false |
| true | true | Trạng thái không được dùng trong thiết kế này | Không nên phát sinh |

Sau khi **next()** lấy phần tử đệm, đặt **ready = false** và xóa tham chiếu đệm. Lần gọi **hasNext()** tiếp theo mới tìm ứng viên tiếp theo.

Đối với iterator nguồn không lọc, trạng thái có thể đơn giản hơn nhiều. Không cần thêm bộ đệm nếu cấu trúc dữ liệu cho phép kiểm tra phần tử tiếp theo chỉ bằng cursor hoặc tham chiếu.

## 8. hasNext() và quyền gọi remove()

Với iterator hỗ trợ **remove()**, phương thức này xóa phần tử được trả về bởi lần gọi **next()** gần nhất. Gọi **hasNext()** không tự làm mất quyền xóa đó.

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
Iterator<String> iterator = values.iterator();

String value = iterator.next(); // A

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true

iterator.remove(); // Vẫn xóa A hợp lệ
System.out.println(values); // [B]
~~~

Lý do là **hasNext()** không thay đổi phần tử cuối cùng được trả về. Quyền gọi **remove()** chỉ thay đổi theo các thao tác được hợp đồng quy định, như gọi **next()** hoặc gọi **remove()** thành công.

Không được gọi **remove()** trước **next()**, hoặc gọi hai lần cho cùng một lần **next()**. Những trường hợp đó vi phạm trạng thái của Iterator và phải ném **IllegalStateException** nếu thao tác remove được hỗ trợ.

## 9. Kiểm thử hasNext() nhiều lần bằng JUnit 5

Kiểm thử nên quan sát cả kết quả boolean lẫn phần tử được trả về sau các lần kiểm tra. Chỉ xác nhận **hasNext()** trả true là chưa đủ; cần chắc chắn cursor không bị tiến.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class HasNextStabilityTest {

    @Test
    void repeatedTrueDoesNotSkipTheFirstElement() {
        List<String> values = List.of("A", "B");
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void repeatedFalseDoesNotChangeExhaustedState() {
        Iterator<String> iterator = List.<String>of().iterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());

        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void hasNextBetweenNextCallsDoesNotSkipElements() {
        Iterator<Integer> iterator = List.of(10, 20, 30).iterator();

        assertEquals(10, iterator.next());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(20, iterator.next());

        assertTrue(iterator.hasNext());
        assertEquals(30, iterator.next());

        assertFalse(iterator.hasNext());
    }

    @Test
    void hasNextDoesNotInvalidateRemovePermission() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        iterator.remove();

        assertEquals(List.of("B"), values);
    }

    @Test
    void lookAheadIteratorBuffersCandidateAcrossRepeatedChecks() {
        List<Integer> source = List.of(1, 2, 3, 4);
        Iterator<Integer> iterator = new FilteringIterator<>(
                source.iterator(),
                value -> value % 2 == 0
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        assertEquals(2, iterator.next());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(4, iterator.next());

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
    }

    @Test
    void lookAheadBufferCanHoldNull() {
        List<String> source = Arrays.asList("A", null, "B");
        Iterator<String> iterator = new FilteringIterator<>(
                source.iterator(),
                value -> value == null || value.equals("B")
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());

        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
~~~

Các kiểm thử trên xác nhận:

- Gọi **hasNext()** nhiều lần khi còn dữ liệu không bỏ qua phần tử đầu.
- Gọi nhiều lần khi iterator đã hết vẫn trả về false.
- Xen kẽ **next()** và nhiều lần **hasNext()** vẫn duyệt đúng thứ tự.
- **hasNext()** không làm mất quyền gọi **remove()**.
- Iterator lọc giữ phần tử đã tìm thấy trong bộ đệm.
- Bộ đệm có thể chứa null mà không nhầm với trạng thái chưa chuẩn bị.

## 10. Những lỗi thiết kế và kiểm thử thường gặp

- **Tăng cursor trong hasNext():** mỗi lần kiểm tra làm mất một phần tử.
- **Gọi next() trong hasNext():** kiểm tra trở thành thao tác tiêu thụ dữ liệu.
- **Dùng null để biểu diễn không còn phần tử:** không phân biệt được null hợp lệ với trạng thái hết.
- **Không lưu phần tử look-ahead:** iterator lọc có thể bỏ mất ứng viên đã tìm thấy.
- **Tìm lại ứng viên ở mỗi lần hasNext():** có thể tiêu thụ nhiều phần tử nguồn hoặc lặp lại predicate ngoài ý muốn.
- **Dùng bộ đệm nhưng thiếu cờ ready:** giá trị null khiến trạng thái bộ đệm không thể xác định.
- **Cho rằng hasNext() luôn trả cùng kết quả khi nguồn thay đổi:** điều này phụ thuộc hợp đồng của collection và iterator.
- **Coi hasNext() là thao tác đồng bộ:** kiểm tra nhiều lần không khóa nguồn dữ liệu và không bảo vệ khỏi thread khác sửa collection.

## 11. Checklist trước khi hoàn tất hasNext()

1. Với nguồn ổn định, gọi **hasNext()** nhiều lần có giữ nguyên kết quả không?
2. **hasNext()** có làm cursor hoặc tham chiếu nút tiến lên không?
3. Có thao tác **next()** nào bị gọi bên trong **hasNext()** không?
4. Khi nguồn cho phép null, phần tử null có được xem là phần tử hợp lệ không?
5. Iterator có bộ đệm look-ahead đã tách giá trị phần tử khỏi cờ trạng thái chưa?
6. Sau khi **next()** lấy phần tử đệm, trạng thái bộ đệm có được đặt lại đúng không?
7. Gọi **hasNext()** có giữ nguyên quyền gọi **remove()** không?
8. Khi hết phần tử, **hasNext()** có trả false ổn định trên nguồn không đổi không?
9. **next()** sau khi hết có ném **NoSuchElementException** không?
10. Kiểm thử có bao gồm gọi lặp lại, gọi xen kẽ, nguồn rỗng và phần tử null không?

## Tự đánh giá

1. Vì sao **hasNext()** không được tăng cursor?
2. Nếu gọi **hasNext()** ba lần trước **next()**, phần tử nào phải được trả về?
3. Vì sao không nên gọi **next()** bên trong **hasNext()**?
4. Khi iterator lọc phải đọc trước nguồn, bộ đệm giúp bảo đảm điều gì?
5. Vì sao cờ **ready** cần tách khỏi giá trị **nextValue**?
6. Gọi **hasNext()** sau **next()** có làm mất quyền gọi **remove()** không?
7. Kết quả của nhiều lần **hasNext()** có luôn giống nhau khi collection bị thay đổi không?
8. Iterator đã hết phần tử thì **next()** phải làm gì?

**Gợi ý trả lời:** hasNext() chỉ kiểm tra khả năng lấy phần tử tiếp theo, không tiến trạng thái. Ba lần kiểm tra trước next() vẫn phải để next() trả về phần tử đầu tiên chưa được duyệt. Gọi next() bên trong hasNext() sẽ tiêu thụ phần tử và làm mã gọi bỏ sót dữ liệu. Iterator lọc dùng bộ đệm để giữ ứng viên đã tìm thấy cho tới khi next() trả về nó. Cờ ready phân biệt “có phần tử đang chờ” với giá trị của phần tử, kể cả null. hasNext() không làm mất quyền remove() vì nó không thay đổi phần tử được trả về gần nhất. Khi nguồn thay đổi, hành vi phụ thuộc hợp đồng collection; không giả định kết quả luôn bất biến. Khi đã hết, next() ném NoSuchElementException.
