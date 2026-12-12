# Iterator và Enumeration trong các API Java cũ

Trong Java, Iterator<E> là giao thức duyệt phổ biến cho các collection hiện đại. Tuy nhiên, nhiều API lâu đời vẫn trả về Enumeration<E>, một giao diện có từ những phiên bản Java đầu tiên. Có thể gặp Enumeration khi làm việc với Vector, Hashtable hoặc StringTokenizer.

Hai giao diện có mục đích gần nhau: cho phép lấy lần lượt các phần tử mà không cần biết cấu trúc lưu trữ. Khác biệt nằm ở tên phương thức và khả năng thao tác. Enumeration chỉ cung cấp cách kiểm tra và lấy phần tử; Iterator có thêm thao tác remove() tùy chọn và được tích hợp với Iterable, vì vậy dùng được trong vòng lặp for-each.

Khi tích hợp mã cũ, cần hiểu đúng hợp đồng Enumeration, biết cách chuyển đổi với Iterator và không giả định Enumeration có các bảo đảm fail-fast hoặc snapshot giống một số iterator hiện đại.

## Enumeration là gì?

java.util.Enumeration<E> là giao diện duyệt tuần tự có từ Java 1.0. Nó định nghĩa hai phương thức:

| Phương thức | Ý nghĩa |
|---|---|
| hasMoreElements() | Trả true nếu còn phần tử để lấy |
| nextElement() | Trả phần tử kế tiếp; ném NoSuchElementException nếu đã hết |

Ví dụ cơ bản:

~~~java
Enumeration<String> names = legacySource();

while (names.hasMoreElements()) {
    String name = names.nextElement();
    process(name);
}
~~~

Enumeration không có phương thức remove(). Vì thế, mã tiêu thụ chỉ có thể đọc các phần tử qua giao diện này. Nếu cần xóa hoặc cập nhật collection, phải dùng API sửa đổi riêng của collection hoặc một Iterator hỗ trợ thao tác đó.

Tên Enumeration ở đây chỉ một giao diện duyệt. Nó không phải từ khóa enum dùng để khai báo kiểu liệt kê trong Java.

## Các API Java cũ thường trả Enumeration

### Vector.elements()

Vector<E> là một collection dạng danh sách có thứ tự và có các phương thức đồng bộ hóa ở cấp thao tác. Phương thức elements() trả về Enumeration để duyệt các phần tử theo thứ tự chỉ số:

~~~java
import java.util.Enumeration;
import java.util.Vector;

Vector<String> names = new Vector<>();
names.add("An");
names.add("Binh");
names.add("Chi");

Enumeration<String> enumeration = names.elements();
while (enumeration.hasMoreElements()) {
    System.out.println(enumeration.nextElement());
}
~~~

Mã trên phù hợp khi đang tích hợp với API cũ đã công bố kiểu Enumeration. Trong mã mới, có thể dùng Vector như một Iterable và duyệt bằng for-each hoặc gọi iterator():

~~~java
for (String name : names) {
    System.out.println(name);
}
~~~

Không nên chọn Vector chỉ vì nó có Enumeration. Nếu cần một danh sách thông thường, ArrayList thường là lựa chọn phù hợp hơn; nếu cần cấu trúc đồng thời, hãy chọn collection theo hợp đồng đồng thời mà ứng dụng yêu cầu.

### Hashtable.keys() và Hashtable.elements()

Hashtable<K, V> là một map lâu đời. Nó không triển khai Iterable, nhưng cung cấp Enumeration cho khóa và giá trị:

~~~java
import java.util.Enumeration;
import java.util.Hashtable;

Hashtable<String, Integer> stock = new Hashtable<>();
stock.put("BOOK-01", 12);
stock.put("BOOK-02", 5);

Enumeration<String> keys = stock.keys();
while (keys.hasMoreElements()) {
    String key = keys.nextElement();
    Integer quantity = stock.get(key);
    System.out.println(key + ": " + quantity);
}

Enumeration<Integer> quantities = stock.elements();
while (quantities.hasMoreElements()) {
    System.out.println(quantities.nextElement());
}
~~~

keys() trả các khóa; elements() trả các giá trị. Nếu cần cả khóa và giá trị trong cùng một lượt, API Map hiện đại cung cấp entrySet():

~~~java
for (var entry : stock.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

Trong mã mới, nên khai thác Map<K, V> và các view keySet(), values() hoặc entrySet() thay vì thiết kế API mới quanh Hashtable và Enumeration.

### StringTokenizer

StringTokenizer là một API cũ để tách chuỗi thành token và triển khai Enumeration. Ví dụ:

~~~java
import java.util.Enumeration;
import java.util.StringTokenizer;

StringTokenizer tokenizer =
    new StringTokenizer("red,green,blue", ",");

while (tokenizer.hasMoreElements()) {
    String token = tokenizer.nextElement().toString();
    System.out.println(token);
}
~~~

StringTokenizer vẫn có thể xuất hiện trong mã cũ, nhưng với xử lý chuỗi mới, String.split(), regex hoặc các API parsing chuyên biệt thường diễn đạt rõ mục đích hơn. Cần chọn công cụ theo quy tắc escape, dấu phân cách và định dạng dữ liệu thực tế; không phải mọi định dạng đều có thể tách đúng chỉ bằng split.

## So sánh Enumeration và Iterator

Iterator được giới thiệu sau Enumeration và trở thành giao thức chuẩn cho collection. Các phương thức tương ứng có tên khác nhau:

| Enumeration | Iterator | Vai trò |
|---|---|---|
| hasMoreElements() | hasNext() | Kiểm tra còn phần tử |
| nextElement() | next() | Lấy phần tử kế tiếp |
| Không có | remove() | Xóa phần tử vừa được next() trả về nếu implementation hỗ trợ |

Những điểm khác biệt quan trọng:

- **Khả năng sửa đổi:** Enumeration chỉ đọc. Iterator có remove() nhưng thao tác này là tùy chọn; implementation không hỗ trợ có thể ném UnsupportedOperationException.
- **Tích hợp với collection:** Iterable<E> trả về Iterator<E>. Enumeration không phải Iterator và không thể truyền trực tiếp vào vòng lặp for-each.
- **Hợp đồng hết phần tử:** cả nextElement() và next() đều ném NoSuchElementException khi không còn phần tử.
- **Trạng thái duyệt:** mỗi đối tượng Enumeration hoặc Iterator thường có trạng thái riêng. Không nên chia sẻ một instance cho nhiều consumer nếu không muốn họ cùng tiêu thụ một lượt duyệt.
- **Phát hiện sửa đổi:** Iterator của các collection fail-fast như ArrayList có thể ném ConcurrentModificationException khi phát hiện sửa đổi cấu trúc ngoài iterator. Enumeration không cung cấp cam kết fail-fast chung tương đương.

Ví dụ Iterator hỗ trợ xóa:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        iterator.remove();
    }
}
~~~

Không có cách gọi tương đương trên Enumeration. Nếu cần xóa trong khi duyệt, hãy chuyển sang Iterator của collection hoặc thu thập phần tử cần xóa rồi cập nhật collection sau khi Enumeration kết thúc.

## Vì sao Enumeration không thay thế được Iterable?

Vòng lặp for-each yêu cầu một mảng hoặc một đối tượng triển khai Iterable<T>. Enumeration chỉ có hasMoreElements() và nextElement(), nên không thể viết:

~~~java
// Không hợp lệ: Enumeration không triển khai Iterable.
for (String name : names.elements()) {
    System.out.println(name);
}
~~~

Có thể dùng while-loop trực tiếp hoặc chuyển Enumeration sang Iterator/Collection. Nếu API do mình thiết kế, hãy trả Iterable<T> hoặc Iterator<T> để tương thích với hệ sinh thái collection Java.

Một điểm cần phân biệt:

- Iterable<T> đại diện cho một nguồn có thể tạo iterator; mỗi lần gọi iterator() thường bắt đầu một lượt duyệt mới.
- Iterator<T> là một lượt duyệt cụ thể với trạng thái hiện tại.
- Enumeration<T> cũng là một lượt duyệt có trạng thái, nhưng không thuộc giao thức Iterable.

Không nên trả một Iterator duy nhất từ một phương thức có tên gợi ý nguồn dữ liệu có thể duyệt nhiều lần. Nếu cần nhiều lượt, trả Iterable tạo iterator mới cho mỗi lần gọi.

## Chuyển Enumeration thành Iterator

Khi một thư viện cũ chỉ trả Enumeration nhưng consumer mới cần Iterator, có thể dùng adapter. Adapter giữ Enumeration bên trong và ánh xạ hai phương thức:

- hasNext() gọi hasMoreElements().
- next() gọi nextElement().
- remove() không được hỗ trợ vì Enumeration không có thao tác xóa.

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class EnumerationIterator<E> implements Iterator<E> {
    private final Enumeration<? extends E> enumeration;

    public EnumerationIterator(Enumeration<? extends E> enumeration) {
        this.enumeration = Objects.requireNonNull(
            enumeration, "enumeration"
        );
    }

    @Override
    public boolean hasNext() {
        return enumeration.hasMoreElements();
    }

    @Override
    public E next() {
        if (!enumeration.hasMoreElements()) {
            throw new NoSuchElementException();
        }
        return enumeration.nextElement();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "Enumeration does not support removal"
        );
    }
}
~~~

Adapter này cho phép dùng Enumeration với API nhận Iterator:

~~~java
Enumeration<String> legacyNames = names.elements();
Iterator<String> iterator = new EnumerationIterator<>(legacyNames);

while (iterator.hasNext()) {
    consume(iterator.next());
}
~~~

Adapter không tạo snapshot và không thay đổi chính sách đồng thời của Enumeration nguồn. Nó chỉ đổi tên phương thức và làm rõ rằng remove() không được hỗ trợ.

Trong next(), kiểm tra hasMoreElements() trước khi gọi nextElement() giúp ngoại lệ hết phần tử có cùng hành vi dễ hiểu như Iterator. Tuy nhiên, nếu một nguồn Enumeration bị thay đổi đồng thời, hai lời gọi này không nhất thiết tạo thành một thao tác nguyên tử; adapter không tự bổ sung đồng bộ.

## Chuyển Iterator thành Enumeration

Chiều ngược lại hữu ích khi một API cũ yêu cầu Enumeration nhưng nguồn dữ liệu hiện đại chỉ cung cấp Iterator:

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class IteratorEnumeration<E> implements Enumeration<E> {
    private final Iterator<? extends E> iterator;

    public IteratorEnumeration(Iterator<? extends E> iterator) {
        this.iterator = Objects.requireNonNull(iterator, "iterator");
    }

    @Override
    public boolean hasMoreElements() {
        return iterator.hasNext();
    }

    @Override
    public E nextElement() {
        if (!iterator.hasNext()) {
            throw new NoSuchElementException();
        }
        return iterator.next();
    }
}
~~~

Ví dụ:

~~~java
List<String> names = List.of("An", "Binh", "Chi");
Enumeration<String> legacyApiInput =
    new IteratorEnumeration<>(names.iterator());

legacyConsumer(legacyApiInput);
~~~

Adapter này cũng không tạo một lượt duyệt mới. Iterator được truyền vào đã có trạng thái; Enumeration bọc nó sẽ tiếp tục từ vị trí hiện tại. Nếu legacyConsumer tiêu thụ một phần tử, mã gọi không thể bắt đầu lại từ đầu bằng cùng adapter.

## Dùng tiện ích Collections có sẵn

Java cung cấp hai phương thức tiện ích trong Collections để chuyển đổi:

### Collections.list(Enumeration)

Phương thức này tiêu thụ Enumeration và tạo một ArrayList chứa các phần tử đã đọc:

~~~java
Enumeration<String> enumeration = names.elements();
List<String> copy = Collections.list(enumeration);

for (String name : copy) {
    System.out.println(name);
}
~~~

Đây là cách đơn giản nếu consumer cần một Collection hoặc cần dùng for-each. Việc chuyển đổi tiêu thụ hết Enumeration ban đầu; không thể dùng lại Enumeration đó để bắt đầu một lượt mới.

Chi phí thời gian và bộ nhớ là O(n) cho n phần tử được sao chép. Bản sao có cấu trúc độc lập với nguồn, nhưng các tham chiếu phần tử vẫn được giữ nguyên; đây là bản sao nông.

### Collections.enumeration(Collection)

Phương thức này tạo Enumeration từ một Collection:

~~~java
Collection<String> names = List.of("An", "Binh", "Chi");
Enumeration<String> enumeration = Collections.enumeration(names);

while (enumeration.hasMoreElements()) {
    System.out.println(enumeration.nextElement());
}
~~~

Enumeration được tạo để duyệt collection đã cho. Nó không đồng nghĩa với việc sao chép collection. Nếu collection nền có thể thay đổi, cần tuân thủ hợp đồng đồng bộ hoặc chính sách duyệt của collection đó.

### Chọn adapter hay Collections

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Cần Iterator từ một Enumeration | EnumerationIterator adapter |
| Cần danh sách độc lập để duyệt nhiều lần | Collections.list(enumeration) |
| Cần Enumeration cho API cũ từ Collection | Collections.enumeration(collection) |
| Cần bọc Iterator hiện có thành Enumeration | IteratorEnumeration adapter |
| Cần xóa phần tử trong lúc duyệt | Dùng Iterator hỗ trợ remove() hoặc API cập nhật riêng |

Ưu tiên tiện ích chuẩn nếu chúng đáp ứng yêu cầu. Tự viết adapter khi cần đóng gói chuyển đổi trong một API hoặc cần kiểm soát hành vi cụ thể.

## Enumeration và thay đổi collection

Không nên suy luận rằng Enumeration luôn là snapshot hoặc luôn phát hiện sửa đổi. Hợp đồng Enumeration không quy định fail-fast chung như một số Iterator. Cách Enumeration phản ứng khi collection nguồn thay đổi phụ thuộc implementation cụ thể.

Ví dụ, Vector và Hashtable đồng bộ hóa nhiều phương thức đơn lẻ, nhưng điều đó không biến một chuỗi thao tác kiểm tra-rồi-lấy phần tử thành transaction. Một luồng có thể cập nhật collection giữa hasMoreElements() và nextElement(). Enumeration cũng không tự cung cấp một bản sao bất biến của toàn bộ dữ liệu.

Nếu cần duyệt ổn định trên Vector, có thể đồng bộ trên chính Vector trong toàn bộ thao tác tạo Enumeration và lượt duyệt:

~~~java
synchronized (vector) {
    Enumeration<String> enumeration = vector.elements();
    while (enumeration.hasMoreElements()) {
        process(enumeration.nextElement());
    }
}
~~~

Khối đồng bộ này ngăn các thao tác Vector khác cần cùng monitor thay đổi collection trong lúc duyệt. Đổi lại, writer phải chờ đến khi vòng lặp hoàn tất. Nếu xử lý từng phần tử mất nhiều thời gian, cân nhắc tạo bản sao dưới cùng khóa rồi duyệt bản sao sau khi nhả khóa:

~~~java
List<String> snapshot;
synchronized (vector) {
    snapshot = new ArrayList<>(vector);
}

for (String value : snapshot) {
    process(value);
}
~~~

Snapshot ở đây chỉ sao chép cấu trúc danh sách. Nếu phần tử là đối tượng mutable, thay đổi trạng thái bên trong đối tượng vẫn có thể được nhìn thấy qua snapshot. Cần snapshot sâu hoặc phần tử bất biến nếu nghiệp vụ yêu cầu cố định cả trạng thái phần tử.

## Kiểm thử hợp đồng chuyển đổi

Adapter Enumeration → Iterator phải giữ thứ tự, trạng thái hết phần tử và giới hạn không hỗ trợ remove(). Adapter Iterator → Enumeration phải chuyển đúng hai phương thức tương ứng.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Vector;
import org.junit.jupiter.api.Test;

class EnumerationAdapterTest {
    @Test
    void enumerationIteratorGiuThuTuPhanTu() {
        Vector<String> values = new Vector<>(
            Arrays.asList("A", "B", "C")
        );
        Iterator<String> iterator =
            new EnumerationIterator<>(values.elements());

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void enumerationIteratorNemNoSuchElementKhiHet() {
        Enumeration<String> empty =
            Collections.enumeration(List.of());
        Iterator<String> iterator = new EnumerationIterator<>(empty);

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void enumerationIteratorKhongHoTroRemove() {
        Enumeration<String> source =
            Collections.enumeration(List.of("A"));
        Iterator<String> iterator = new EnumerationIterator<>(source);

        assertEquals("A", iterator.next());
        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }

    @Test
    void iteratorEnumerationChuyenHasNextVaNext() {
        Iterator<String> source = List.of("A", "B").iterator();
        Enumeration<String> enumeration =
            new IteratorEnumeration<>(source);

        assertTrue(enumeration.hasMoreElements());
        assertEquals("A", enumeration.nextElement());
        assertEquals("B", enumeration.nextElement());
        assertFalse(enumeration.hasMoreElements());
        assertThrows(
            NoSuchElementException.class,
            enumeration::nextElement
        );
    }

    @Test
    void collectionsListTieuThuEnumerationVaTaoDanhSach() {
        Enumeration<String> source =
            Collections.enumeration(List.of("A", "B"));

        List<String> copy = Collections.list(source);

        assertEquals(List.of("A", "B"), copy);
        assertFalse(source.hasMoreElements());
    }
}
~~~

Các kiểm thử này bảo vệ hành vi quan sát được thay vì chi tiết adapter. Có thể bổ sung kiểm thử với Enumeration nguồn rỗng, phần tử null nếu nguồn cho phép và nguồn bị thay đổi theo chính sách riêng của implementation.

## Nguyên tắc thiết kế API mới

- Dùng Iterable<T> cho một nguồn có thể tạo nhiều lượt duyệt.
- Dùng Iterator<T> cho một lượt duyệt cụ thể.
- Chỉ giữ Enumeration khi cần tương thích với API cũ đã công bố kiểu đó.
- Không giả định Enumeration có remove(), fail-fast hoặc snapshot.
- Dùng adapter để nối API cũ và mới mà không làm rò rỉ kiểu nội bộ.
- Dùng Collections.list() khi cần materialize Enumeration thành danh sách; nhớ rằng nó tiêu thụ nguồn và sao chép O(n).
- Dùng Collections.enumeration() khi API cũ yêu cầu Enumeration từ một Collection.
- Khi cần đồng bộ, bảo vệ cả quá trình duyệt hoặc tạo snapshot dưới cùng khóa với writer.

Enumeration giúp duy trì tương thích với các API Java lâu đời, còn Iterator và Iterable cung cấp giao thức linh hoạt hơn cho collection hiện đại. Hiểu rõ khác biệt cho phép tích hợp mã cũ có kiểm soát, chuyển đổi từng bước và giữ API mới tập trung vào hợp đồng duyệt rõ ràng.
