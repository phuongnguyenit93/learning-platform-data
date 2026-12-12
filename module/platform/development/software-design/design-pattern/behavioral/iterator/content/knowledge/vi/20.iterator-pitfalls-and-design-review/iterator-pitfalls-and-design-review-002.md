# Dùng null báo hết lượt duyệt hoặc trả sai ngoại lệ

Một lỗi thường gặp khi tự cài đặt **Iterator<E>** là trả về **null** khi đã hết phần tử. Cách làm này có vẻ tiện vì caller có thể xem null như dấu hiệu kết thúc, nhưng nó phá vỡ hợp đồng của Java: null có thể là một phần tử hợp lệ, còn **next()** phải ném **NoSuchElementException** khi không còn phần tử.

Một lỗi liên quan khác là dùng sai loại ngoại lệ. Ví dụ, ném **IllegalStateException** khi iterator đã hết, hoặc ném **NoSuchElementException** khi caller gọi **remove()** sai thời điểm. Mỗi ngoại lệ diễn tả một điều kiện khác nhau; dùng sai loại khiến client khó xử lý lỗi và làm API không tương thích với kỳ vọng của Java Collections Framework.

Bài học này phân biệt null là dữ liệu với trạng thái hết lượt duyệt, chỉ ra cách viết iterator đúng, và hệ thống hóa những ngoại lệ cần dùng cho các thao tác phổ biến.

## 1. Vì sao null không thể là dấu hiệu hết dữ liệu?

Hợp đồng của **Iterator<E>** tách hai câu hỏi:

- **hasNext()** trả lời liệu còn phần tử để lấy hay không.
- **next()** trả về phần tử tiếp theo; nếu không còn phần tử, nó ném **NoSuchElementException**.

Giá trị trả về của **next()** có thể là null nếu nguồn dữ liệu cho phép null. Do đó, null không mang ý nghĩa “đã hết” trong hợp đồng iterator.

Xét một danh sách:

~~~java
List<String> names = Arrays.asList("An", null, "Binh");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Vòng lặp phải xử lý đủ ba phần tử, trong đó phần tử thứ hai là null. Nếu client viết vòng lặp lấy phần tử rồi dừng khi giá trị bằng null, nó sẽ dừng ngay tại phần tử null và bỏ qua "Binh". Cách duyệt đúng là kiểm tra **hasNext()**, sau đó lấy phần tử bằng **next()**.

### 1.1. Hai trạng thái khác nhau

| Trạng thái | hasNext() | next() |
|---|---|---|
| Còn phần tử không null | true | Trả về phần tử |
| Còn phần tử null hợp lệ | true | Trả về null |
| Đã hết phần tử | false | Ném **NoSuchElementException** |

Iterator không cần một giá trị đặc biệt để biểu thị hết. Nó có trạng thái nội bộ như cursor, số phần tử còn lại hoặc cờ đã cạn. **hasNext()** công bố trạng thái đó cho caller.

### 1.2. Ví dụ triển khai sai

~~~java
// Sai: null vừa là dữ liệu có thể hợp lệ, vừa bị dùng làm dấu kết thúc.
public E next() {
    if (cursor >= elements.length) {
        return null;
    }
    return elements[cursor++];
}
~~~

Implementation trên vi phạm hợp đồng khi hết dữ liệu. Caller không thể phân biệt một phần tử null hợp lệ với trạng thái đã cạn, và code không nhận được ngoại lệ mà **Iterator.next()** quy định.

## 2. Cách triển khai đúng: kiểm tra trạng thái riêng

Với nguồn dữ liệu có thể xác định số phần tử, cách đơn giản nhất là lưu cursor và so sánh cursor với kích thước nguồn.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class NullableListIterator<E> implements Iterator<E> {
    private final List<E> elements;
    private int cursor;

    NullableListIterator(List<? extends E> source) {
        Objects.requireNonNull(source, "source");
        this.elements = new ArrayList<>(source);
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more elements");
        }
        return elements.get(cursor++);
    }
}
~~~

Implementation này có thể trả về null như một phần tử bình thường. Trạng thái hết được xác định bằng việc cursor đã đến kích thước nguồn, không phụ thuộc giá trị của phần tử.

Ví dụ sử dụng:

~~~java
List<String> source = Arrays.asList("An", null, "Binh");
Iterator<String> iterator = new NullableListIterator<>(source);

while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}
~~~

Kết quả có đủ ba lượt xử lý. Khi cursor đã đến cuối, **hasNext()** trả về false; nếu caller vẫn gọi **next()**, iterator ném **NoSuchElementException**.

### 2.1. hasNext() không được tiêu thụ phần tử

Một lỗi khác là tăng cursor trong **hasNext()**:

~~~java
// Sai: mỗi lần kiểm tra lại bỏ qua một phần tử.
public boolean hasNext() {
    return cursor++ < elements.size();
}
~~~

Client có thể gọi **hasNext()** nhiều lần trước **next()**. Các lần kiểm tra phải trả lời cùng một trạng thái nếu iterator chưa bị tác động; chúng không được tự tiêu thụ phần tử.

Với iterator dựa trên cursor, **hasNext()** chỉ nên kiểm tra điều kiện. **next()** mới lấy phần tử và tiến cursor.

### 2.2. Nguồn dữ liệu lười cần bộ đệm riêng

Một iterator lười có thể phải đọc trước nguồn để biết còn phần tử hay không. Trong trường hợp đó, **hasNext()** có thể nạp một phần tử vào bộ đệm, nhưng phải có cờ riêng cho biết bộ đệm đang chứa dữ liệu. Không dùng giá trị null trong bộ đệm để xác định bộ đệm rỗng.

Ví dụ mô hình:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

interface ElementSource<E> {
    boolean hasNext();
    E readNext();
}

final class BufferedIterator<E> implements Iterator<E> {
    private final ElementSource<E> source;
    private boolean ready;
    private E buffered;

    BufferedIterator(ElementSource<E> source) {
        this.source = Objects.requireNonNull(source);
    }

    @Override
    public boolean hasNext() {
        if (!ready) {
            if (!source.hasNext()) {
                return false;
            }
            buffered = source.readNext();
            ready = true;
        }
        return true;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        E result = buffered;
        buffered = null;
        ready = false;
        return result;
    }
}
~~~

Trong ví dụ này, **ready** mới là tín hiệu bộ đệm có phần tử. Giá trị **buffered** có thể là null mà iterator vẫn biết rằng một phần tử đang chờ được trả về.

**ElementSource<E>** ở ví dụ là một abstraction có **hasNext()** và **readNext()** riêng; nó không dùng null để báo hết. Nếu nguồn bên dưới chỉ có một phương thức trả về null khi hết dữ liệu, nguồn đó không thể đồng thời biểu diễn một phần tử null hợp lệ. Cần thay đổi giao thức nguồn để trả về trạng thái hiện diện riêng, ví dụ một kết quả gồm **present** và **value**.

Không nên dùng **Optional.ofNullable(value)** nếu cần phân biệt “có phần tử null” với “không có phần tử”: **Optional.ofNullable(null)** tạo **Optional.empty()**, làm mất khác biệt đó. Optional phù hợp khi null không phải một giá trị dữ liệu hợp lệ của nguồn.

## 3. Chọn đúng ngoại lệ cho đúng điều kiện

Các ngoại lệ trong iterator không thể thay thế tùy ý cho nhau. Caller có thể dựa vào loại ngoại lệ để xác định lỗi đến từ trạng thái duyệt, trạng thái thao tác hay chính sách implementation.

| Điều kiện | Ngoại lệ hoặc kết quả đúng | Ý nghĩa |
|---|---|---|
| Không còn phần tử khi gọi **next()** | **NoSuchElementException** | Lượt duyệt đã cạn |
| Gọi **remove()** trước **next()**, hoặc gọi hai lần liên tiếp | **IllegalStateException** nếu remove được hỗ trợ | Trạng thái thao tác không hợp lệ |
| Implementation không hỗ trợ **remove()** | **UnsupportedOperationException** | Thao tác tùy chọn không được hỗ trợ |
| Truyền action null cho **forEachRemaining()** | **NullPointerException** | Đối số bắt buộc bị null |
| Iterator fail-fast phát hiện sửa đổi cấu trúc ngoài iterator | Có thể ném **ConcurrentModificationException** | Thay đổi ngoài dự kiến được phát hiện |
| Chỉ số khởi tạo **ListIterator** nằm ngoài miền hợp lệ | **IndexOutOfBoundsException** | Vị trí bắt đầu không hợp lệ |

### 3.1. NoSuchElementException khi iterator đã cạn

**NoSuchElementException** là ngoại lệ đúng khi caller yêu cầu phần tử tiếp theo nhưng iterator không còn phần tử:

~~~java
Iterator<String> iterator = Collections.<String>emptyList().iterator();

assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

Ngoại lệ này cũng phải xuất hiện khi caller gọi **next()** nhiều lần sau khi đã lấy hết phần tử. Iterator không nên trả về null, trả lại phần tử cuối cùng hoặc ném **IllegalStateException** cho tình trạng hết dữ liệu.

### 3.2. IllegalStateException khi remove sai thời điểm

Với iterator hỗ trợ xóa, **remove()** chỉ hợp lệ sau một lần **next()** thành công và chỉ được gọi một lần cho phần tử vừa trả về:

~~~java
List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
Iterator<String> iterator = values.iterator();

assertThrows(IllegalStateException.class, iterator::remove);

iterator.next();
iterator.remove();

assertThrows(IllegalStateException.class, iterator::remove);
~~~

Hai lời gọi sai này không có nghĩa là implementation không hỗ trợ xóa. Chúng vi phạm trạng thái gọi của thao tác. Với **ListIterator**, lần di chuyển hợp lệ có thể là **next()** hoặc **previous()**.

### 3.3. UnsupportedOperationException khi thao tác không được hỗ trợ

Một iterator có thể không hỗ trợ xóa. Khi đó, gọi **remove()** ném **UnsupportedOperationException**, kể cả khi caller vừa gọi **next()**:

~~~java
List<String> values = Collections.unmodifiableList(
        Arrays.asList("An", "Binh"));
Iterator<String> iterator = values.iterator();

iterator.next();
assertThrows(UnsupportedOperationException.class, iterator::remove);
~~~

Không nên chuyển lỗi này thành **IllegalStateException**. Một lỗi nói rằng thao tác bị cấm bởi implementation; lỗi còn lại nói rằng trạng thái gọi thao tác không hợp lệ.

### 3.4. ConcurrentModificationException không phải ngoại lệ báo hết

Với iterator fail-fast như iterator của **ArrayList**, thay đổi cấu trúc collection từ bên ngoài iterator có thể làm iterator ném **ConcurrentModificationException**:

~~~java
List<String> values = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = values.iterator();

iterator.next();
values.add("Lan");

assertThrows(ConcurrentModificationException.class, iterator::next);
~~~

Đây là cơ chế phát hiện best-effort. Không phải mọi iterator đều fail-fast, và chương trình không được dùng ngoại lệ này làm khóa hoặc cơ chế bảo vệ truy cập đồng thời. Nó cũng không thay thế **NoSuchElementException** khi iterator đã cạn.

## 4. Không chuyển mọi lỗi thành một ngoại lệ chung

Một cách triển khai dễ gây nhầm lẫn là bắt mọi ngoại lệ rồi ném lại một loại duy nhất:

~~~java
// Không nên: che khuất ý nghĩa của lỗi ban đầu.
try {
    return delegate.next();
} catch (RuntimeException exception) {
    throw new IllegalStateException("Iterator failed", exception);
}
~~~

Đoạn mã này biến **NoSuchElementException**, **ConcurrentModificationException** và các lỗi khác thành **IllegalStateException**. Caller mất khả năng phân biệt iterator đã hết với collection bị thay đổi hoặc một lỗi runtime khác.

Nếu wrapper cần bổ sung ngữ cảnh, hãy giữ nguyên loại ngoại lệ theo hợp đồng khi có thể. Chỉ chuyển đổi ngoại lệ khi API wrapper có một hợp đồng rõ ràng quy định việc chuyển đổi đó và giữ nguyên nguyên nhân gốc.

Một iterator cũng không nên trả về một phần tử giả sau khi bắt lỗi. Nếu nguồn không thể cung cấp phần tử tiếp theo, hãy truyền lỗi phù hợp hoặc kết thúc theo giao thức đã công bố; không dùng null làm cách che giấu lỗi.

## 5. Kiểm thử hợp đồng và ngoại lệ bằng JUnit 5

Các test dưới đây kiểm tra phần tử null hợp lệ, trạng thái hết, việc gọi lặp lại **hasNext()**, và sự khác nhau giữa **NoSuchElementException**, **IllegalStateException** và **UnsupportedOperationException**.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IteratorNullAndExceptionTest {
    @Test
    void nullIsReturnedAsAValidElement() {
        List<String> values = Arrays.asList("An", null, "Binh");
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void exhaustedIteratorThrowsNoSuchElementExceptionEveryTime() {
        Iterator<String> iterator = Collections.singletonList("only").iterator();

        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotConsumeTheNextElement() {
        Iterator<String> iterator = Arrays.asList("An", "Binh").iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
    }

    @Test
    void removeBeforeNextAndRepeatedRemoveAreIllegalStates() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        Iterator<String> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void unsupportedRemoveUsesUnsupportedOperationException() {
        List<String> values =
                Collections.unmodifiableList(Arrays.asList("An", "Binh"));
        Iterator<String> iterator = values.iterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void nullSourceCanBeRejectedAtTheApiBoundary() {
        assertThrows(NullPointerException.class,
                () -> new NullableListIterator<String>(null));
    }
}
~~~

Test cuối kiểm tra chính sách constructor của **NullableListIterator** trong ví dụ ở mục 2. Nếu tách lớp ví dụ và lớp test thành file riêng, đặt chúng trong cùng package hoặc điều chỉnh constructor thành public theo phạm vi API thực tế.

## 6. Checklist rà soát iterator tự cài đặt

Khi review một implementation, hãy kiểm tra các câu hỏi sau:

| Câu hỏi | Hành vi cần có |
|---|---|
| Nguồn có cho phép phần tử null không? | Nếu có, **next()** phải trả null như dữ liệu bình thường |
| Làm sao biết đã hết phần tử? | Dùng cursor, size, trạng thái nguồn hoặc cờ riêng; không suy ra từ giá trị phần tử |
| **hasNext()** có làm tiến cursor không? | Không; gọi lặp lại không tiêu thụ dữ liệu |
| Gọi **next()** sau khi hết thì sao? | Ném **NoSuchElementException** |
| Gọi **remove()** trước next hoặc hai lần liên tiếp thì sao? | Ném **IllegalStateException** nếu remove được hỗ trợ |
| Implementation không hỗ trợ remove thì sao? | Ném **UnsupportedOperationException** |
| Collection bị sửa ngoài iterator thì sao? | Theo hợp đồng của collection; fail-fast nếu implementation hỗ trợ, nhưng không dựa vào đó để đồng bộ hóa |
| Wrapper bắt runtime exception thì sao? | Không làm mất loại ngoại lệ đã được hợp đồng công bố nếu không có lý do API rõ ràng |

## 7. Ghi nhớ

- Null có thể là một phần tử; không dùng null để báo iterator đã hết.
- **hasNext()** trả lời còn dữ liệu hay không; **next()** lấy dữ liệu.
- Khi đã hết, **next()** ném **NoSuchElementException**.
- **IllegalStateException** mô tả trạng thái gọi thao tác không hợp lệ, chẳng hạn remove trước next.
- **UnsupportedOperationException** mô tả thao tác tùy chọn không được implementation hỗ trợ.
- **ConcurrentModificationException** có thể báo thay đổi cấu trúc ngoài iterator trong implementation fail-fast; nó không phải cơ chế khóa.
- Không gom mọi lỗi thành một ngoại lệ chung nếu việc đó làm sai hợp đồng của iterator.

Một iterator đáng tin cậy giữ riêng trạng thái duyệt và giá trị phần tử. Khi null vẫn được xem là dữ liệu bình thường, trạng thái hết được kiểm tra bằng **hasNext()**, và mỗi lỗi dùng đúng loại ngoại lệ, client có thể duyệt an toàn mà không phải đoán ý nghĩa của giá trị trả về.
