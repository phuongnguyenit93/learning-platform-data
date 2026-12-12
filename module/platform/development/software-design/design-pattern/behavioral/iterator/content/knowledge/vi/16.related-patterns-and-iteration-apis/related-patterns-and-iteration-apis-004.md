# Iterator và Adapter khi thống nhất giao thức của nguồn dữ liệu

Mẫu **Iterator** cung cấp một giao thức duyệt tuần tự để client lấy từng phần tử mà không cần biết collection lưu dữ liệu bằng mảng, danh sách liên kết hay cấu trúc khác. Nhưng trong hệ thống thực tế, nguồn dữ liệu không phải lúc nào cũng cung cấp đúng giao thức mà client mong đợi. Một API cũ có thể dùng **Enumeration**, một thư viện bên ngoài có thể dùng cursor riêng, hoặc một nguồn chỉ cung cấp các thao tác **hasMoreElements()** và **nextElement()**.

Mẫu **Adapter** giải quyết sự không tương thích đó bằng cách bọc đối tượng hiện có và chuyển đổi giao thức của nó sang giao thức mà client cần. Khi kết hợp hai mẫu, Adapter chuyển nguồn dữ liệu sang **Iterator<E>** hoặc **Iterable<E>**, còn Iterator vẫn chịu trách nhiệm biểu diễn trạng thái và thao tác duyệt.

Ví dụ điển hình trong Java là chuyển **Enumeration<E>** thành **Iterator<E>**. Hai API có ý nghĩa tương đương nhưng tên phương thức khác nhau: **hasMoreElements()** tương ứng với **hasNext()**, còn **nextElement()** tương ứng với **next()**. Bài học này xây dựng adapter hai chiều, phân biệt nguồn một lượt với Iterable có thể tạo iterator mới, và xác định những điều Adapter không tự thay đổi như chính sách null, đồng bộ hóa hay vòng đời tài nguyên.

## 1. Phân biệt vai trò của Iterator và Adapter

Hai mẫu có thể phối hợp nhưng giải quyết hai vấn đề khác nhau:

| Khía cạnh | Iterator | Adapter |
|---|---|---|
| Mục tiêu | Cung cấp cách duyệt các phần tử theo một giao thức thống nhất | Chuyển giao diện hiện có sang giao diện client mong đợi |
| Vấn đề chính | Làm thế nào lấy phần tử kế tiếp và biết khi nào hết | Làm thế nào sử dụng một đối tượng có giao thức không tương thích |
| Thành phần điển hình | **Iterator<E>**, **Iterable<E>**, collection | Adapter giữ tham chiếu đến đối tượng được bọc |
| Trách nhiệm | Quản lý cursor, trạng thái, thứ tự và điều kiện hết | Ánh xạ thao tác, đối số, kết quả và ngoại lệ giữa hai giao thức |
| Ví dụ | Duyệt **List<E>** bằng **hasNext()** và **next()** | Bọc **Enumeration<E>** thành **Iterator<E>** |

Iterator là một mẫu hành vi (behavioral), vì nó tập trung vào cách truy cập tuần tự các phần tử. Adapter là mẫu cấu trúc (structural), vì nó kết nối hai giao diện không tương thích bằng một đối tượng trung gian.

Không phải mọi wrapper đều là Adapter. Nếu wrapper giữ nguyên giao diện mà caller đang dùng và chỉ bổ sung trách nhiệm như logging, caching hoặc kiểm tra quyền, nó có thể gần với Decorator. Adapter được dùng khi client cần một giao thức khác.

## 2. Enumeration và Iterator: hai giao thức tương ứng

**Enumeration<E>** là API duyệt cũ trong Java. Nó có hai phương thức chính:

- **hasMoreElements()** cho biết còn phần tử hay không.
- **nextElement()** trả về phần tử tiếp theo.

**Iterator<E>** có:

- **hasNext()** cho biết còn phần tử hay không.
- **next()** trả về phần tử tiếp theo.
- **remove()** là thao tác tùy chọn, có thể không được hỗ trợ.

Ánh xạ cơ bản:

| Enumeration | Iterator | Ý nghĩa |
|---|---|---|
| **hasMoreElements()** | **hasNext()** | Kiểm tra còn phần tử |
| **nextElement()** | **next()** | Lấy phần tử tiếp theo |
| Không có thao tác tương ứng | **remove()** | Adapter không thể tự tạo khả năng xóa nếu nguồn không hỗ trợ |

Hai giao thức đều cho phép phần tử null nếu nguồn cụ thể cho phép. Null không phải tín hiệu hết dữ liệu; trạng thái hết được xác định bằng phương thức kiểm tra và lần lấy phần tử sau cùng phải tuân theo hợp đồng ngoại lệ.

## 3. Object Adapter: bọc Enumeration thành Iterator

Trong Java, cách phổ biến là dùng **object adapter**: lớp adapter chứa một tham chiếu đến Enumeration và chuyển từng lời gọi sang phương thức tương ứng.

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class EnumerationIterator<E> implements Iterator<E> {
    private final Enumeration<? extends E> source;

    public EnumerationIterator(Enumeration<? extends E> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public boolean hasNext() {
        return source.hasMoreElements();
    }

    @Override
    public E next() {
        if (!source.hasMoreElements()) {
            throw new NoSuchElementException("Enumeration is exhausted");
        }
        return source.nextElement();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "Enumeration does not support removal");
    }
}
~~~

Adapter chuyển **hasMoreElements()** sang **hasNext()** và **nextElement()** sang **next()**. Nó không sao chép các phần tử vào một collection mới, nên dữ liệu được lấy từng phần tử khi caller yêu cầu.

**Enumeration** không có thao tác xóa. Vì vậy, adapter ném **UnsupportedOperationException** khi client gọi **remove()**. Không nên âm thầm bỏ qua lời gọi này hoặc cố xóa phần tử bằng cách chuyển toàn bộ nguồn sang một danh sách khác, vì điều đó sẽ tạo ra ngữ nghĩa khác với nguồn ban đầu.

### 3.1. Kiểm tra trạng thái hết

Theo hợp đồng **Iterator**, khi không còn phần tử, **next()** ném **NoSuchElementException**. Adapter kiểm tra **hasMoreElements()** trước khi gọi **nextElement()** để thể hiện rõ hợp đồng này.

Nếu nguồn đã hết, các lời gọi tiếp theo vẫn tiếp tục ném **NoSuchElementException**. Adapter không trả null giả để báo hết, vì null có thể là một phần tử hợp lệ.

### 3.2. Giữ nguyên phần tử null

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.Iterator;
import java.util.List;

List<String> values = Arrays.asList("An", null, "Binh");
Enumeration<String> enumeration = Collections.enumeration(values);
Iterator<String> iterator = new EnumerationIterator<>(enumeration);

while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}
~~~

Lượt duyệt có đủ ba phần tử, bao gồm null ở giữa. Adapter chỉ chuyển giao thức; nó không thay đổi chính sách phần tử của nguồn.

## 4. Adapter hai chiều giữa Iterator và Enumeration

Đôi khi thư viện cũ yêu cầu **Enumeration**, trong khi mã mới đã có **Iterator**. Có thể tạo adapter theo chiều ngược lại:

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.Objects;

public final class IteratorEnumeration<E> implements Enumeration<E> {
    private final Iterator<? extends E> source;

    public IteratorEnumeration(Iterator<? extends E> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public boolean hasMoreElements() {
        return source.hasNext();
    }

    @Override
    public E nextElement() {
        return source.next();
    }
}
~~~

Ở chiều này, **nextElement()** gọi thẳng **Iterator.next()**. Khi iterator đã hết, **NoSuchElementException** được truyền ra theo hợp đồng của cả hai API.

Adapter hai chiều giúp tích hợp dần API cũ và mới. Tuy nhiên, mỗi adapter chỉ nên chuyển giao thức cần thiết. Không nên tạo một lớp tổng quát chứa nhiều nhánh điều kiện cho mọi loại nguồn, vì điều đó làm mờ trách nhiệm và khó kiểm thử.

## 5. Bọc Enumeration thành Iterable có thể duyệt nhiều lần

Một **Enumeration** là một cursor có trạng thái. Khi phần tử đã được lấy ra, cursor tiến lên và không thể quay lại đầu. Vì thế, một adapter bọc một Enumeration cụ thể thường chỉ dùng được cho một lượt duyệt.

Nếu trả về một **Iterable<E>** có thể tạo iterator mới cho mỗi lượt, cần một factory cung cấp **Enumeration mới** mỗi lần gọi **iterator()**. Có thể dùng **Supplier**:

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.Objects;
import java.util.function.Supplier;

public final class EnumerationAdapters {
    private EnumerationAdapters() {
    }

    public static <E> Iterable<E> asIterable(
            Supplier<? extends Enumeration<E>> sourceFactory) {
        Objects.requireNonNull(sourceFactory, "sourceFactory");

        return () -> {
            Enumeration<E> enumeration = Objects.requireNonNull(
                    sourceFactory.get(),
                    "sourceFactory returned null");
            return new EnumerationIterator<>(enumeration);
        };
    }
}
~~~

Ví dụ:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<String> names = Arrays.asList("An", "Binh", "Chi");

Iterable<String> iterable = EnumerationAdapters.asIterable(
        () -> Collections.enumeration(names));

for (String name : iterable) {
    System.out.println(name);
}

// Mỗi vòng for tạo một Enumeration và Iterator mới.
for (String name : iterable) {
    System.out.println(name);
}
~~~

Hai vòng lặp đều bắt đầu từ phần tử đầu tiên vì factory tạo một Enumeration mới từ cùng nguồn. Nếu thay factory bằng cách trả về cùng một Enumeration đã dùng, lượt duyệt thứ hai sẽ tiếp tục từ vị trí cũ hoặc thấy nguồn đã hết.

**Iterable** không tự bảo đảm mọi implementation có thể duyệt lặp lại. Một Iterable có thể là one-shot nếu nó luôn trả về cùng một cursor. Hợp đồng lặp lại phải được tài liệu hóa; factory cần tạo một nguồn mới, có trạng thái độc lập, nếu client được phép duyệt nhiều lần.

### 5.1. Không nhầm adapter một lượt với adapter nhiều lượt

| Nguồn được bọc | Kết quả | Số lượt |
|---|---|---|
| Một **Enumeration<E>** cụ thể | **Iterator<E>** | Một lượt trên cursor đó |
| Một factory tạo Enumeration mới | **Iterable<E>** | Có thể lặp lại, mỗi lượt tạo cursor mới |
| Một **Iterator<E>** cụ thể được bọc thành Enumeration | **Enumeration<E>** | Một lượt trên iterator đó |

Nếu nguồn chỉ đọc được một lần, ví dụ socket hoặc stream mạng, không thể tạo một factory trả về dữ liệu mới một cách tự động. Cần xác định rõ caller chỉ được tiêu thụ một lượt hoặc phải lưu trữ dữ liệu nếu nghiệp vụ thật sự cần phát lại.

### 5.2. Khi nào nên materialize thành List?

Java cũng có **Collections.list(enumeration)** để chuyển toàn bộ Enumeration thành một List:

~~~java
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;

Enumeration<String> enumeration = legacySource.elements();
List<String> snapshot = Collections.list(enumeration);

// Có thể duyệt lại snapshot nhiều lần.
for (String value : snapshot) {
    process(value);
}
~~~

Cách này khác với Adapter:

| Cách làm | Hành vi | Chi phí và giới hạn |
|---|---|---|
| **EnumerationIterator** | Đọc từng phần tử khi caller yêu cầu | Không tạo bản sao collection; phù hợp duyệt một lượt hoặc nguồn lớn |
| **Collections.list()** | Tiêu thụ toàn bộ Enumeration và lưu kết quả vào List | Cần bộ nhớ O(n), nhưng có thể duyệt lại và dùng API List |
| Factory tạo Enumeration mới | Tạo cursor mới ở mỗi lượt | Chỉ hoạt động nếu nguồn thực sự có thể tạo lại trạng thái ban đầu |

Chọn Adapter khi client chỉ cần giao thức duyệt và muốn đọc lười. Chọn materialize khi cần lưu snapshot, duyệt nhiều lần trên cùng dữ liệu, truy cập theo chỉ số hoặc xử lý bằng API của List. Không materialize một nguồn lớn chỉ để đổi tên hai phương thức.

## 6. Adapter không tự thay đổi ngữ nghĩa của nguồn

Adapter nên chuyển đổi giao thức mà không âm thầm thay đổi thứ tự, dữ liệu hoặc chính sách lỗi. Một số điểm cần xem xét:

### 6.1. Thứ tự phần tử

Nếu nguồn trả phần tử theo thứ tự xác định, adapter phải giữ nguyên thứ tự đó. Adapter không nên sắp xếp, loại trùng hay nhóm phần tử, trừ khi việc chuyển đổi đó được mô tả rõ trong hợp đồng.

### 6.2. Null và phần tử trùng

Adapter không nên dùng null làm sentinel. Nếu nguồn cho phép null, **next()** trả null như dữ liệu bình thường. Nếu nguồn cho phép phần tử trùng, adapter giữ nguyên từng lần xuất hiện.

### 6.3. Ngoại lệ

| Điều kiện | Hành vi |
|---|---|
| Nguồn đầu vào null khi tạo adapter | Ném **NullPointerException** ngay tại biên |
| Nguồn đã hết khi gọi **next()** | Ném **NoSuchElementException** |
| Gọi **remove()** trên adapter của Enumeration | Ném **UnsupportedOperationException** |
| Nguồn bên dưới ném lỗi runtime khác | Giữ nguyên lỗi nếu adapter không có quy tắc chuyển đổi được công bố |

Không nên bắt mọi ngoại lệ rồi chuyển thành một loại chung. Điều đó làm client mất khả năng phân biệt nguồn đã hết với lỗi thực sự trong quá trình đọc.

### 6.4. Đồng bộ hóa và thread safety

Adapter không tự làm nguồn trở nên thread-safe. Nếu Enumeration hoặc Iterator bên dưới không hỗ trợ truy cập đồng thời, việc nhiều thread gọi cùng adapter vẫn có thể gây race condition hoặc làm cursor tiến không theo thứ tự mong muốn.

Nếu cần chia sẻ adapter giữa nhiều thread, hãy xác định rõ ai sở hữu cursor và cách phối hợp truy cập. Thông thường, mỗi consumer nên có cursor riêng nếu nguồn cho phép tạo mới; nếu nguồn chỉ có một cursor, cần khóa chung quanh toàn bộ thao tác kiểm tra và lấy phần tử.

### 6.5. Vòng đời tài nguyên

**Iterator** và **Iterable** không có phương thức **close()**. Nếu nguồn dữ liệu giữ tài nguyên như file, socket hoặc JDBC **ResultSet**, Adapter không nên che giấu trách nhiệm đóng tài nguyên. Có thể dùng **Stream** có **close()**, một abstraction **AutoCloseable** riêng, hoặc API callback quản lý tài nguyên bằng try-with-resources.

## 7. So sánh Adapter với Decorator và Facade

Các mẫu này đều có thể dùng composition để giữ một đối tượng khác, nhưng mục đích khác nhau:

| Pattern | Quan hệ giao diện | Mục đích |
|---|---|---|
| Adapter | Cung cấp giao diện khác với đối tượng được bọc | Cho client sử dụng một API không tương thích |
| Decorator | Giữ cùng giao diện với đối tượng được bọc | Bổ sung hành vi như logging, caching hoặc đo thời gian |
| Facade | Cung cấp giao diện đơn giản hơn cho một nhóm thành phần | Giảm độ phức tạp khi sử dụng một subsystem |

Ví dụ **EnumerationIterator** là Adapter vì client mong đợi **Iterator**, còn nguồn chỉ cung cấp **Enumeration**. Một **LoggingIterator** triển khai **Iterator** và ghi log trước/sau mỗi lần **next()** thường là Decorator vì nó vẫn giữ giao diện Iterator và bổ sung hành vi.

## 8. Kiểm thử Adapter bằng JUnit 5

Các test cần kiểm tra ánh xạ giao thức, trạng thái hết, null, thao tác không hỗ trợ, chiều chuyển đổi ngược và khả năng tạo iterator mới từ factory.

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class EnumerationAdaptersTest {
    @Test
    void adaptsEnumerationToIteratorInOriginalOrder() {
        List<String> values = Arrays.asList("An", "Binh", "Chi");
        Iterator<String> iterator = new EnumerationIterator<>(
                Collections.enumeration(values));

        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        assertEquals("Chi", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void adapterPreservesNullElements() {
        List<String> values = Arrays.asList("An", null, "Chi");
        Iterator<String> iterator = new EnumerationIterator<>(
                Collections.enumeration(values));

        assertEquals("An", iterator.next());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertEquals("Chi", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeIsUnsupportedBecauseEnumerationHasNoRemove() {
        Iterator<String> iterator = new EnumerationIterator<>(
                Collections.enumeration(Collections.singletonList("An")));

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void nullEnumerationIsRejectedAtConstruction() {
        assertThrows(NullPointerException.class,
                () -> new EnumerationIterator<String>(null));
    }

    @Test
    void iterableFactoryCreatesFreshEnumerationForEachTraversal() {
        List<String> values = Arrays.asList("An", "Binh");
        Iterable<String> iterable = EnumerationAdapters.asIterable(
                () -> Collections.enumeration(values));

        assertEquals(values, drain(iterable.iterator()));
        assertEquals(values, drain(iterable.iterator()));
    }

    @Test
    void iteratorCanBeAdaptedBackToEnumeration() {
        Enumeration<String> enumeration = new IteratorEnumeration<>(
                Arrays.asList("An", "Binh").iterator());

        assertTrue(enumeration.hasMoreElements());
        assertEquals("An", enumeration.nextElement());
        assertEquals("Binh", enumeration.nextElement());
        assertFalse(enumeration.hasMoreElements());
        assertThrows(NoSuchElementException.class, enumeration::nextElement);
    }

    private static <E> List<E> drain(Iterator<E> iterator) {
        java.util.ArrayList<E> result = new java.util.ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }
}
~~~

Các test trên không yêu cầu adapter sao chép dữ liệu. Chúng xác minh rằng adapter chuyển đúng phương thức, giữ thứ tự và phần tử null, đồng thời tuân theo giới hạn thao tác của nguồn.

## 9. Checklist thiết kế Adapter cho giao thức duyệt

Trước khi viết adapter, hãy trả lời:

1. Client cần giao diện nào: **Iterator**, **Iterable**, **Enumeration** hay một cursor chuyên biệt?
2. Nguồn hiện có cung cấp những thao tác nào và trạng thái hết được biểu diễn ra sao?
3. Nguồn là cursor một lượt hay có thể tạo cursor mới cho mỗi lượt?
4. Thứ tự, null, phần tử trùng và ngoại lệ có được giữ nguyên không?
5. Những thao tác tùy chọn như **remove()** có được nguồn hỗ trợ không?
6. Ai chịu trách nhiệm đồng bộ hóa và đóng tài nguyên?
7. Adapter có đang chỉ chuyển giao thức, hay đã vô tình thay đổi dữ liệu và chính sách của nguồn?

Iterator và Adapter phối hợp tốt khi hệ thống có nhiều nguồn dữ liệu với API khác nhau nhưng client cần một cách duyệt thống nhất. Iterator định nghĩa thao tác duyệt; Adapter chuyển nguồn cũ sang giao thức đó. Một adapter đúng giữ nguyên thứ tự, dữ liệu và giới hạn của nguồn, công bố rõ nguồn một lượt hay nhiều lượt, và không tự nhận thêm khả năng mà đối tượng được bọc không cung cấp.
