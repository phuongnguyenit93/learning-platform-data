# Cài đặt next() với kiểm tra biên và ngoại lệ đúng hợp đồng

## Mục tiêu bài học

Khi tự cài đặt iterator cho một tập hợp lưu bằng mảng, phương thức **next()** phải trả về đúng phần tử kế tiếp và xử lý chính xác trường hợp lượt duyệt đã kết thúc. Nếu kiểm tra biên sai hoặc truy cập mảng trước khi kiểm tra, chương trình có thể ném ngoại lệ chỉ số ngoài phạm vi thay vì ngoại lệ mà hợp đồng Iterator quy định.

Mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Với tập hợp dùng mảng, iterator thường giữ một chỉ số riêng gọi là con trỏ duyệt (cursor). Phương thức **next()** sử dụng con trỏ đó để lấy phần tử, tăng con trỏ và báo lỗi khi không còn phần tử.

Sau bài này, bạn có thể:

- Giải thích điều kiện biên cần kiểm tra trước khi đọc mảng.
- Cài đặt **next()** trả về phần tử và cập nhật cursor đúng một lần.
- Ném **NoSuchElementException** khi iterator đã hết phần tử.
- Phân biệt kích thước logic của tập hợp với sức chứa của mảng.
- Xử lý phần tử **null**, collection rỗng và thay đổi cấu trúc trong lúc duyệt.
- Kiểm thử các trường hợp biên để bảo đảm iterator tuân thủ hợp đồng Java.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. Hợp đồng của next()

Giao diện **Iterator<E>** quy định hai thao tác phối hợp với nhau:

- **hasNext()** cho biết còn phần tử tiếp theo hay không.
- **next()** trả về phần tử tiếp theo và tiến trạng thái duyệt. Nếu không còn phần tử, phương thức phải ném **NoSuchElementException**.

Điều đó có nghĩa là **next()** phải tự bảo vệ việc truy cập phần tử. Mã gọi thường kiểm tra **hasNext()** trước, nhưng hợp đồng không yêu cầu người gọi phải gọi **hasNext()** trước mỗi lần gọi **next()**. Người gọi có thể gọi trực tiếp **next()**; nếu đã hết phần tử, iterator vẫn phải ném đúng ngoại lệ.

Ví dụ về trình tự hợp lệ:

~~~java
Iterator<String> iterator = List.of("An", "Bình").iterator();

String first = iterator.next();
String second = iterator.next();

// Lần gọi tiếp theo ném NoSuchElementException.
String third = iterator.next();
~~~

Trong ví dụ trên, hai lần gọi đầu trả về phần tử. Lần gọi thứ ba không được truy cập vào vị trí ngoài phạm vi rồi để mảng tự ném **ArrayIndexOutOfBoundsException**. Iterator phải chủ động kiểm tra trạng thái và ném **NoSuchElementException**.

| Trạng thái iterator | Kết quả của next() |
|---|---|
| Còn ít nhất một phần tử | Trả về phần tử kế tiếp, cursor tăng một |
| Đang ở phần tử cuối cùng | Trả về phần tử cuối; cursor chuyển sang vị trí sau phần tử cuối |
| Đã hết phần tử | Ném NoSuchElementException |
| Phần tử kế tiếp là null và nguồn cho phép | Trả về null như một giá trị phần tử bình thường |

**NoSuchElementException** biểu thị rằng iterator không còn phần tử để trả về. Đây là tín hiệu kết thúc theo hợp đồng, không phụ thuộc vào kiểu hay giá trị của phần tử.

## 2. Phân biệt kích thước logic và sức chứa của mảng

Một tập hợp dùng mảng thường có hai đại lượng:

- **capacity** là số ô mà mảng hiện tại có thể lưu trữ.
- **size** là số phần tử thực sự đang thuộc tập hợp.

Ví dụ, một tập hợp có thể cấp phát mảng gồm tám ô nhưng mới chỉ thêm ba phần tử. Khi đó:

- capacity bằng 8;
- size bằng 3;
- các vị trí hợp lệ của phần tử trong tập hợp là từ 0 đến 2.

Iterator phải dựa vào **size**, không dựa vào độ dài mảng. Nếu dùng **elements.length** làm điều kiện còn phần tử, iterator có thể trả về những ô chưa được sử dụng. Những ô này thường chứa **null** và không phải phần tử thực tế của tập hợp.

Minh họa:

~~~java
Object[] elements = new Object[8];
elements[0] = "An";
elements[1] = "Bình";
elements[2] = "Chi";

int size = 3;
~~~

Mảng có tám ô, nhưng chỉ ba phần tử đầu thuộc tập hợp. Điều kiện đúng để biết iterator còn phần tử là:

~~~java
cursor < size
~~~

Điều kiện này cũng xác định chính xác thời điểm kết thúc: khi cursor bằng size, mọi phần tử hợp lệ đã được duyệt.

## 3. Trình tự cài đặt next() an toàn

Một phương thức **next()** cho iterator dùng mảng nên thực hiện các bước theo thứ tự:

1. Kiểm tra trạng thái iterator nếu tập hợp có chính sách phát hiện thay đổi cấu trúc.
2. Kiểm tra cursor đã chạm tới size hay chưa.
3. Nếu đã hết, ném **NoSuchElementException** ngay.
4. Đọc phần tử tại vị trí cursor.
5. Tăng cursor đúng một lần.
6. Trả về phần tử vừa đọc.

Mã cốt lõi:

~~~java
@Override
public E next() {
    if (cursor >= size) {
        throw new NoSuchElementException();
    }

    E element = elements[cursor];
    cursor++;
    return element;
}
~~~

Trong ví dụ tổng quát, **elements** có thể là mảng kiểu **Object[]**, nên khi trả về kiểu E cần thực hiện ép kiểu có kiểm soát. Phần cài đặt đầy đủ sẽ minh họa việc này.

### Vì sao phải kiểm tra trước khi truy cập?

Đoạn mã sau không an toàn:

~~~java
@Override
public E next() {
    E element = elements[cursor++];
    if (cursor > size) {
        throw new NoSuchElementException();
    }
    return element;
}
~~~

Nó truy cập mảng và tăng cursor trước khi kiểm tra biên. Nếu cursor đã bằng size, thao tác đọc đã xảy ra tại vị trí không thuộc tập hợp. Với mảng có capacity lớn hơn size, lỗi còn khó nhận ra hơn: chương trình có thể trả về một ô chưa sử dụng thay vì ném ngoại lệ.

Một cách viết khác cũng sai:

~~~java
@Override
public E next() {
    if (cursor > size) {
        throw new NoSuchElementException();
    }
    return elements[cursor++];
}
~~~

Điều kiện **cursor > size** bỏ sót trường hợp cursor bằng size, trong khi đó chính là trạng thái đã hết. Điều kiện đúng là **cursor >= size**.

Không nên trông chờ vào ngoại lệ do truy cập mảng tự phát sinh. Iterator có trách nhiệm thể hiện đúng hợp đồng của chính nó, do đó cần kiểm tra biên dựa trên kích thước logic trước khi đọc dữ liệu.

## 4. Ví dụ đầy đủ: tập hợp dùng mảng và iterator lồng nhau

Ví dụ dưới đây xây dựng một tập hợp đơn giản. Tập hợp lưu phần tử trong mảng **Object[]**, tự tăng sức chứa khi cần và trả về một iterator mới mỗi khi gọi **iterator()**.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class ArrayBackedCollection<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    public ArrayBackedCollection() {
        this(8);
    }

    public ArrayBackedCollection(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity không được âm");
        }
        elements = new Object[initialCapacity];
    }

    public int size() {
        return size;
    }

    public void add(E element) {
        ensureCapacity();
        elements[size] = element;
        size++;
        modCount++;
    }

    private void ensureCapacity() {
        if (size == elements.length) {
            int newCapacity = elements.length == 0
                    ? 1
                    : elements.length + (elements.length >> 1) + 1;

            if (newCapacity <= elements.length) {
                throw new OutOfMemoryError("Không thể tăng sức chứa");
            }

            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    @Override
    public Iterator<E> iterator() {
        return new ArrayIterator();
    }

    private final class ArrayIterator implements Iterator<E> {
        private int cursor;
        private final int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < size;
        }

        @Override
        @SuppressWarnings("unchecked")
        public E next() {
            checkForComodification();

            if (cursor >= size) {
                throw new NoSuchElementException(
                        "Iterator đã duyệt hết phần tử"
                );
            }

            E element = (E) elements[cursor];
            cursor++;
            return element;
        }
    }
}
~~~

### Phân tích phần cài đặt

**Con trỏ cursor**

Mỗi đối tượng **ArrayIterator** có một trường cursor riêng, khởi đầu bằng 0. Nó chỉ vị trí phần tử kế tiếp cần trả về. Cursor thuộc iterator, không thuộc tập hợp, nhờ đó hai lượt duyệt có thể tiến độc lập.

**Kiểm tra biên**

Điều kiện **cursor >= size** phải được kiểm tra trước khi đọc **elements[cursor]**. Khi cursor bằng size, iterator đã trả về đủ mọi phần tử. Trường hợp cursor lớn hơn size cũng được bảo vệ, dù cài đặt đúng không nên tạo ra trạng thái đó.

**Tăng cursor sau khi đọc**

Đoạn mã đọc phần tử vào biến cục bộ rồi mới tăng cursor. Cách viết này giúp thứ tự thao tác rõ ràng: nếu kiểm tra thất bại, cursor không thay đổi; nếu thành công, đúng một phần tử được tiêu thụ.

Có thể viết gọn thành **elements[cursor++]** sau khi kiểm tra biên. Tuy nhiên, tách hai thao tác thành hai câu lệnh giúp người học dễ quan sát thời điểm đọc và thời điểm cập nhật trạng thái.

**Ép kiểu từ Object[]**

Mảng **Object[]** giúp tập hợp lưu các phần tử thuộc kiểu E mà không cần tạo mảng generic trực tiếp. Phép ép kiểu trong **next()** được đặt tại điểm lấy phần tử và được đánh dấu **@SuppressWarnings("unchecked")**. An toàn kiểu được bảo đảm bởi việc API chỉ cho phép thêm đối tượng kiểu E vào mảng nội bộ và không để mảng này thoát ra ngoài.

**Phát hiện thay đổi cấu trúc**

Ví dụ dùng **modCount** để minh họa cơ chế fail-fast. Iterator lưu **expectedModCount** lúc được tạo. Nếu phương thức **add()** làm thay đổi cấu trúc sau đó, lần gọi **hasNext()** hoặc **next()** tiếp theo sẽ ném **ConcurrentModificationException**.

Fail-fast chỉ là cơ chế phát hiện lỗi sử dụng best-effort. Nó không khóa collection, không bảo đảm phát hiện mọi thay đổi và không làm tập hợp an toàn khi nhiều luồng cùng truy cập.

## 5. Phần tử null không phải dấu hiệu kết thúc

Nếu tập hợp cho phép thêm **null**, iterator phải trả về nó như một phần tử bình thường. Không dùng kiểm tra **element == null** để kết luận đã hết.

~~~java
ArrayBackedCollection<String> names = new ArrayBackedCollection<>();
names.add("An");
names.add(null);
names.add("Chi");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name == null) {
        System.out.println("Phần tử null");
    } else {
        System.out.println(name);
    }
}
~~~

Trong ví dụ này, sau khi trả về **null**, cursor vẫn tăng và phần tử "Chi" vẫn được duyệt ở lượt tiếp theo. Chỉ **cursor >= size** mới biểu thị kết thúc.

Đây là một lý do nữa để không dùng giá trị phần tử làm tín hiệu dừng. **next()** trả về dữ liệu; **hasNext()** và trạng thái cursor xác định còn dữ liệu hay không.

## 6. Những lỗi biên thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng cursor > size | Bỏ sót trường hợp đã hết tại cursor == size | Dùng cursor >= size |
| Đọc mảng trước khi kiểm tra | Có thể ném ArrayIndexOutOfBoundsException hoặc đọc ô chưa sử dụng | Kiểm tra trước khi truy cập |
| Dùng elements.length thay size | Duyệt cả vùng capacity chưa có phần tử | Dựa trên kích thước logic |
| Tăng cursor trước khi kiểm tra | Trạng thái có thể bị thay đổi dù thao tác không hợp lệ | Kiểm tra trước, chỉ tăng khi lấy được phần tử |
| Dùng null để kết thúc | Bỏ sót phần tử null hợp lệ | Dùng trạng thái cursor |
| Chỉ dựa vào người gọi gọi hasNext() | Gọi next() trực tiếp sau khi hết không được bảo vệ | Tự kiểm tra trong next() |
| Ném IndexOutOfBoundsException khi hết | Vi phạm ngoại lệ kết thúc mà Iterator quy định | Ném NoSuchElementException |
| Quên kiểm tra sửa đổi cấu trúc khi đã chọn fail-fast | Iterator có thể đọc dữ liệu theo trạng thái không còn hợp lệ | So sánh modCount với expectedModCount |

Cần nhớ rằng **NoSuchElementException** và **ConcurrentModificationException** thể hiện hai tình huống khác nhau. Ngoại lệ thứ nhất báo iterator đã hết phần tử. Ngoại lệ thứ hai báo iterator phát hiện cấu trúc nguồn đã bị thay đổi ngoài cơ chế mà nó cho phép.

## 7. Kiểm thử next() với JUnit 5

Một bộ kiểm thử tốt cần xác nhận cả kết quả trả về lẫn ngoại lệ. Đặc biệt, không chỉ kiểm tra vòng lặp for-each chạy hết; cần gọi trực tiếp **next()** ở trạng thái biên.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ArrayBackedCollectionTest {

    @Test
    void nextOnEmptyCollectionThrowsNoSuchElementException() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>(0);
        Iterator<String> iterator = values.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextReturnsEachElementAndThenThrows() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextWorksWithoutCallingHasNextFirst() {
        ArrayBackedCollection<Integer> values =
                new ArrayBackedCollection<>();
        values.add(42);

        Iterator<Integer> iterator = values.iterator();

        assertEquals(42, iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextReturnsNullAsAValidElement() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>();
        values.add("A");
        values.add(null);
        values.add("C");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void repeatedHasNextDoesNotAdvanceCursor() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>();
        values.add("A");

        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
    }

    @Test
    void structuralModificationTriggersFailFastCheck() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>();
        values.add("A");

        Iterator<String> iterator = values.iterator();
        values.add("B");

        assertThrows(ConcurrentModificationException.class,
                iterator::next);
    }
}
~~~

Các kiểm thử trên xác nhận:

- Collection rỗng không trả về phần tử và **next()** ném đúng ngoại lệ.
- Phần tử cuối cùng vẫn được trả về bình thường; ngoại lệ chỉ xuất hiện ở lần gọi sau đó.
- Người gọi không bắt buộc phải gọi **hasNext()** trước **next()**.
- Phần tử **null** không làm kết thúc lượt duyệt.
- Gọi **hasNext()** nhiều lần không làm cursor tiến lên.
- Khi tập hợp bị sửa đổi cấu trúc, ví dụ fail-fast phát hiện thay đổi.

Trong dự án thực tế, hãy bổ sung kiểm thử tăng sức chứa, nhiều lần duyệt trên cùng tập hợp và các thao tác sửa đổi được API hỗ trợ. Nếu iterator hỗ trợ **remove()**, cần kiểm thử việc xóa phần tử cuối cùng vừa được trả về, gọi remove trước next và gọi remove hai lần liên tiếp.

## 8. Checklist khi viết next()

Trước khi hoàn tất iterator dùng mảng, hãy tự kiểm tra:

1. Cursor có bắt đầu ở vị trí đầu tiên của vùng dữ liệu hợp lệ không?
2. Điều kiện kết thúc có dựa trên size thay vì capacity không?
3. **next()** có kiểm tra biên trước khi truy cập mảng không?
4. Trường hợp cursor bằng size có ném **NoSuchElementException** không?
5. Khi hết phần tử, cursor có được giữ nguyên không?
6. Khi lấy thành công, cursor có tăng đúng một lần không?
7. Phần tử **null** có được trả về bình thường nếu nguồn cho phép không?
8. **next()** có tự bảo vệ khi người gọi không gọi **hasNext()** trước không?
9. Chính sách thay đổi collection có được xác định và kiểm thử không?
10. Ngoại lệ kết thúc có được phân biệt với ngoại lệ do nguồn bị sửa đổi không?

## Tự đánh giá

1. Vì sao **next()** phải kiểm tra cursor trước khi đọc mảng?
2. Khi capacity bằng 8 nhưng size bằng 3, điều kiện nào xác định iterator còn phần tử?
3. Nếu cursor bằng size, **next()** phải ném ngoại lệ nào?
4. Vì sao không nên dựa vào **ArrayIndexOutOfBoundsException** để báo hết phần tử?
5. Người gọi có bắt buộc phải gọi **hasNext()** trước mỗi lần gọi **next()** không?
6. Nếu phần tử kế tiếp là **null**, iterator phải xử lý thế nào?
7. Vì sao phải tăng cursor sau khi đã kiểm tra biên?
8. **ConcurrentModificationException** khác **NoSuchElementException** ở ý nghĩa nào?

**Gợi ý trả lời:** Kiểm tra trước khi đọc để không truy cập vị trí ngoài vùng dữ liệu hợp lệ và để iterator ném đúng **NoSuchElementException**. Điều kiện còn phần tử là **cursor < size**, không phải so với capacity. Khi cursor bằng size, lượt duyệt đã hết. Iterator phải tự bảo vệ trong **next()**, vì hợp đồng không yêu cầu người gọi luôn gọi **hasNext()** trước. Giá trị **null** vẫn có thể là một phần tử hợp lệ. Chỉ tăng cursor sau khi xác nhận còn phần tử và lấy được giá trị. **ConcurrentModificationException** báo nguồn bị sửa đổi theo cách iterator phát hiện được; **NoSuchElementException** báo không còn phần tử để trả về.
