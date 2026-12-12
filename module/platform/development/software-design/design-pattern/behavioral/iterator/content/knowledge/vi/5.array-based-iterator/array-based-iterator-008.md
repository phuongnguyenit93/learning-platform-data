# Bảo đảm mỗi lần tạo iterator sinh trạng thái duyệt độc lập

Khi tự cài đặt một tập hợp dựa trên mảng trong Java, cần tách hai loại trạng thái: dữ liệu được tập hợp lưu trữ và vị trí mà một lượt duyệt đã đi đến. Mảng cùng kích thước hiện tại thuộc về tập hợp; chỉ số phần tử kế tiếp thuộc về từng iterator.

Nếu đặt chỉ số duyệt trong đối tượng tập hợp rồi để mọi iterator dùng chung chỉ số đó, hai vòng lặp có thể làm thay đổi vị trí của nhau. Lỗi này thường xuất hiện khi duyệt lồng nhau, khi hai client cùng đọc một nguồn, hoặc khi một client giữ iterator để dùng tiếp sau đó. Cách thiết kế đúng là mỗi lần gọi **iterator()** tạo một đối tượng iterator mới với cursor riêng.

Bài học này xây dựng một tập hợp dùng mảng, cài đặt iterator độc lập, phân tích phần dữ liệu được chia sẻ, và kiểm thử nhiều lượt duyệt xen kẽ cũng như các trường hợp biên.

## 1. Phân biệt nguồn dữ liệu và trạng thái duyệt

Một tập hợp dạng mảng có thể giữ:

- Mảng chứa các phần tử.
- Số lượng phần tử đang có hiệu lực.
- Thông tin quản lý thay đổi cấu trúc, nếu muốn hỗ trợ phát hiện sửa đổi khi đang duyệt.

Một iterator tiến một chiều cần giữ trạng thái riêng:

- **cursor**: chỉ số phần tử tiếp theo sẽ trả về.
- **expectedModCount**: phiên bản cấu trúc mà iterator ghi nhận lúc được tạo, nếu dùng cơ chế fail-fast.

Mỗi iterator tham chiếu đến cùng một tập hợp, nhưng cursor của chúng độc lập.

~~~mermaid
flowchart TD
    A["ArraySequence<br/>elements[] và size"] --> B["Iterator thứ nhất<br/>cursor = 0"]
    A --> C["Iterator thứ hai<br/>cursor = 0"]
    A --> D["Iterator thứ ba<br/>cursor = 0"]
    B --> E["Cùng đọc mảng nguồn"]
    C --> E
    D --> E
~~~

Khi iterator thứ nhất gọi **next()**, chỉ cursor của iterator thứ nhất tăng. Cursor của iterator thứ hai và thứ ba vẫn giữ nguyên. Đây là điều kiện cần để các lượt duyệt có thể xen kẽ hoặc lồng nhau.

## 2. Lỗi khi dùng chung cursor trong tập hợp

Một cách cài đặt sai là lưu cursor trong đối tượng tập hợp:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class BrokenArraySequence<E> implements Iterable<E> {
    private final Object[] elements;
    private final int size;
    private int cursor; // Sai: trạng thái duyệt bị chia sẻ

    BrokenArraySequence(E[] source) {
        this.elements = source;
        this.size = source.length;
    }

    @Override
    public Iterator<E> iterator() {
        cursor = 0;
        return new Iterator<E>() {
            @Override
            public boolean hasNext() {
                return cursor < size;
            }

            @SuppressWarnings("unchecked")
            @Override
            public E next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return (E) elements[cursor++];
            }
        };
    }
}
~~~

Vấn đề không nằm ở việc dùng mảng. Vấn đề là mỗi lần gọi **iterator()** lại đặt lại một cursor dùng chung. Nếu iterator thứ nhất đã đọc một phần tử rồi iterator thứ hai được tạo, cursor chung quay về đầu và thay đổi trạng thái của iterator thứ nhất. Nếu cả hai cùng gọi **next()**, chúng tiếp tục làm tiến một chỉ số chung.

Một iterator không thể đại diện cho lượt duyệt độc lập nếu vị trí hiện tại của nó được lưu trong một đối tượng khác cũng được các iterator còn lại sử dụng.

## 3. Cài đặt ArraySequence với cursor riêng cho từng iterator

Ví dụ dưới đây tạo một tập hợp đơn giản có thể thêm phần tử vào mảng. Mỗi lời gọi **iterator()** trả về một đối tượng ẩn danh mới. Biến **cursor** nằm bên trong đối tượng đó, nên mỗi iterator sở hữu vị trí duyệt riêng.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class ArraySequence<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    public ArraySequence(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity must not be negative");
        }
        this.elements = new Object[initialCapacity];
    }

    public int size() {
        return size;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    private void ensureCapacity(int minCapacity) {
        if (minCapacity > elements.length) {
            int newCapacity = elements.length == 0 ? 1 : elements.length * 2;
            if (newCapacity < minCapacity) {
                newCapacity = minCapacity;
            }
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    @Override
    public Iterator<E> iterator() {
        final int expectedModCount = modCount;

        return new Iterator<E>() {
            private int cursor = 0;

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
            public E next() {
                checkForComodification();
                if (cursor >= size) {
                    throw new NoSuchElementException();
                }
                return elementAt(cursor++);
            }
        };
    }
}
~~~

### 3.1. Vì sao cursor phải nằm trong iterator?

Mỗi lần gọi **iterator()** thực hiện hai việc quan trọng:

1. Chụp **expectedModCount** hiện tại để iterator biết phiên bản cấu trúc mà nó bắt đầu đọc.
2. Tạo một đối tượng iterator mới, trong đó **cursor** bắt đầu từ 0.

Biến **cursor** là field của đối tượng iterator ẩn danh. Do mỗi lần gọi phương thức tạo một đối tượng mới, các cursor không trùng nhau và không ghi đè lẫn nhau.

Tập hợp vẫn chia sẻ mảng và kích thước cho các iterator. Việc chia sẻ nguồn dữ liệu không làm các vị trí duyệt bị chia sẻ.

### 3.2. Vai trò của expectedModCount

Ví dụ dùng **modCount** để minh họa cơ chế fail-fast:

- **modCount** tăng khi cấu trúc tập hợp thay đổi, chẳng hạn khi thêm phần tử.
- Iterator lưu phiên bản hiện tại vào **expectedModCount** lúc được tạo.
- **hasNext()** và **next()** kiểm tra hai giá trị có còn bằng nhau không.
- Nếu phiên bản khác nhau, iterator ném **ConcurrentModificationException**.

Đây là chính sách được cài đặt trong ví dụ. Một implementation khác có thể không dùng fail-fast, hoặc có thể kiểm tra tại các điểm khác. Fail-fast chỉ là phát hiện best-effort; nó không biến tập hợp thành cấu trúc thread-safe và không bảo đảm phát hiện mọi thay đổi đồng thời.

## 4. Quan sát hai iterator hoạt động độc lập

Tạo hai iterator từ cùng một tập hợp rồi xen kẽ thao tác:

~~~java
ArraySequence<Integer> numbers = new ArraySequence<>(2);
numbers.add(10);
numbers.add(20);
numbers.add(30);

Iterator<Integer> first = numbers.iterator();
Iterator<Integer> second = numbers.iterator();

System.out.println(first.next());  // 10
System.out.println(first.next());  // 20
System.out.println(second.next()); // 10
System.out.println(first.next());  // 30
System.out.println(second.next()); // 20
~~~

Kết quả cho thấy iterator thứ nhất đã đi đến phần tử thứ ba, trong khi iterator thứ hai mới đi đến phần tử thứ hai. Hai đối tượng đọc cùng một mảng nhưng duy trì tiến độ riêng.

Gọi **iterator()** thêm lần nữa cũng tạo một lượt duyệt mới từ đầu:

~~~java
Iterator<Integer> third = numbers.iterator();
System.out.println(third.next()); // 10
~~~

Không cần đặt lại cursor của iterator cũ. Cursor mới thuộc về đối tượng mới được tạo.

### 4.1. Duyệt lồng nhau

Một phép thử quan trọng là dùng cùng một tập hợp trong vòng lặp ngoài và vòng lặp trong:

~~~java
ArraySequence<Integer> values = new ArraySequence<>(2);
values.add(1);
values.add(2);

for (Integer outer : values) {
    for (Integer inner : values) {
        System.out.println(outer + ":" + inner);
    }
}
~~~

Kết quả:

~~~text
1:1
1:2
2:1
2:2
~~~

Vòng **for-each** tạo iterator cho mỗi lần bắt đầu duyệt. Vì **ArraySequence.iterator()** luôn tạo cursor mới, vòng lặp trong không làm thay đổi tiến độ của vòng lặp ngoài.

Lưu ý rằng **Iterable** nói chung không tự bảo đảm mọi implementation đều cung cấp các lượt duyệt độc lập hoặc có thể lặp lại vô hạn. Đó là hành vi mà một collection có thể duyệt lại như **ArraySequence** cần chủ động thiết kế và ghi rõ trong hợp đồng của nó.

## 5. Trạng thái duyệt độc lập không có nghĩa là dữ liệu được sao chép

Hai iterator độc lập về cursor, nhưng trong ví dụ trên chúng vẫn đọc cùng mảng **elements**. Cần phân biệt:

| Thành phần | Có riêng cho mỗi iterator? | Ý nghĩa |
|---|---|---|
| Mảng **elements** | Không | Nguồn dữ liệu dùng chung của tập hợp. |
| **size** | Không | Số phần tử hiện tại của tập hợp. |
| **cursor** | Có | Vị trí tiếp theo của từng lượt duyệt. |
| **expectedModCount** | Có | Phiên bản cấu trúc mà từng iterator ghi nhận. |

Vì dữ liệu dùng chung, hai iterator không phải hai snapshot độc lập. Trong ví dụ, nếu tập hợp bị thêm phần tử sau khi iterator được tạo, các iterator cũ sẽ phát hiện phiên bản khác và ném **ConcurrentModificationException** khi kiểm tra tiếp. Một iterator được tạo sau lần thêm đó sẽ bắt đầu từ đầu với phiên bản mới.

Nếu phần tử trong mảng là một đối tượng mutable, cả hai iterator cũng trả về cùng tham chiếu đến đối tượng đó. Thay đổi trạng thái bên trong đối tượng có thể được nhìn thấy qua cả hai lượt duyệt. Cursor riêng không đồng nghĩa với sao chép sâu phần tử.

Nếu yêu cầu nghiệp vụ là mỗi iterator phải nhìn thấy một snapshot cố định của dữ liệu, cần sao chép mảng khi tạo iterator hoặc dùng một cấu trúc snapshot riêng. Cách đó tăng chi phí thời gian và bộ nhớ, thường là O(n) cho mỗi snapshot. Chỉ tạo snapshot khi hợp đồng nhất quán của ứng dụng yêu cầu điều đó.

## 6. Độ phức tạp và chi phí

Với iterator mảng dùng chỉ số:

| Thao tác | Chi phí thường gặp | Lý do |
|---|---:|---|
| Gọi **iterator()** | O(1) | Tạo một đối tượng iterator và khởi tạo cursor. |
| **hasNext()** | O(1) | So sánh cursor với size sau khi kiểm tra phiên bản. |
| **next()** | O(1) | Đọc phần tử tại chỉ số cursor rồi tăng cursor. |
| Duyệt n phần tử | O(n) | Mỗi phần tử được lấy một lần. |
| Tạo snapshot mảng | O(n) | Sao chép các tham chiếu phần tử. |

Iterator thông thường chỉ cần một lượng bộ nhớ phụ trợ O(1) cho cursor và thông tin phiên bản. Mỗi lượt duyệt có một đối tượng iterator riêng; các phần tử không bị sao chép chỉ vì tạo iterator.

Nếu tạo rất nhiều iterator trong một đường chạy nóng, việc cấp phát đối tượng có thể xuất hiện trong profiler. Hãy đo trước khi tối ưu. Không tái sử dụng cursor dùng chung để tránh cấp phát, vì cách đó phá vỡ khả năng duyệt lồng nhau và khả năng sử dụng đồng thời của nhiều client.

## 7. Kiểm thử trạng thái độc lập và trường hợp biên

Các kiểm thử cần chứng minh rằng mỗi iterator có tiến độ riêng và rằng hợp đồng vẫn đúng ở các ranh giới của mảng.

### 7.1. Hai iterator có cursor độc lập

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ArraySequenceTest {
    @Test
    void eachIteratorHasItsOwnCursor() {
        ArraySequence<Integer> values = new ArraySequence<>(2);
        values.add(10);
        values.add(20);

        Iterator<Integer> first = values.iterator();
        Iterator<Integer> second = values.iterator();

        assertEquals(Integer.valueOf(10), first.next());
        assertEquals(Integer.valueOf(10), second.next());
        assertEquals(Integer.valueOf(20), first.next());
        assertEquals(Integer.valueOf(20), second.next());
        assertFalse(first.hasNext());
        assertFalse(second.hasNext());
    }
}
~~~

### 7.2. Duyệt lặp lại bắt đầu từ đầu

~~~java
@Test
void eachNewForEachStartsAtTheFirstElement() {
    ArraySequence<Integer> values = new ArraySequence<>(2);
    values.add(1);
    values.add(2);

    List<Integer> firstPass = new ArrayList<>();
    List<Integer> secondPass = new ArrayList<>();

    for (Integer value : values) {
        firstPass.add(value);
    }
    for (Integer value : values) {
        secondPass.add(value);
    }

    assertEquals(Arrays.asList(1, 2), firstPass);
    assertEquals(firstPass, secondPass);
}
~~~

Các đoạn 7.2–7.7 là những phương thức bổ sung đặt bên trong cùng lớp **ArraySequenceTest**; chèn chúng trước dấu ngoặc nhọn đóng lớp ở mục 7.1. Các import cần thiết đã được khai báo tại đó.

### 7.3. Vòng lặp lồng nhau không làm lệch cursor

~~~java
@Test
void nestedLoopsUseIndependentIterators() {
    ArraySequence<Integer> values = new ArraySequence<>(2);
    values.add(1);
    values.add(2);
    List<String> pairs = new ArrayList<>();

    for (Integer outer : values) {
        for (Integer inner : values) {
            pairs.add(outer + ":" + inner);
        }
    }

    assertEquals(Arrays.asList("1:1", "1:2", "2:1", "2:2"), pairs);
}
~~~

### 7.4. Collection rỗng và iterator đã cạn

~~~java
@Test
void emptyIteratorHasNoNextAndNextThrows() {
    ArraySequence<Integer> values = new ArraySequence<>(0);
    Iterator<Integer> iterator = values.iterator();

    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
~~~

### 7.5. Tập hợp một phần tử phải kết thúc đúng sau một lần next()

~~~java
@Test
void singleElementIteratorReturnsExactlyOneElement() {
    ArraySequence<Integer> values = new ArraySequence<>(1);
    values.add(42);
    Iterator<Integer> iterator = values.iterator();

    assertTrue(iterator.hasNext());
    assertEquals(Integer.valueOf(42), iterator.next());
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
~~~

### 7.6. Phần tử null không được nhầm với trạng thái hết dữ liệu

Iterator phải dựa vào **cursor** và **size** để biết còn phần tử hay không. Không được dùng giá trị null làm dấu kết thúc, vì collection có thể cho phép lưu null:

~~~java
@Test
void nullIsStillAnElement() {
    ArraySequence<String> values = new ArraySequence<>(1);
    values.add(null);
    Iterator<String> iterator = values.iterator();

    assertTrue(iterator.hasNext());
    assertNull(iterator.next());
    assertFalse(iterator.hasNext());
}
~~~

### 7.7. Phát hiện thay đổi cấu trúc theo chính sách của ví dụ

~~~java
@Test
void structuralChangeInvalidatesAnExistingIterator() {
    ArraySequence<Integer> values = new ArraySequence<>(2);
    values.add(1);
    values.add(2);

    Iterator<Integer> oldIterator = values.iterator();
    values.add(3);

    assertThrows(ConcurrentModificationException.class,
            oldIterator::hasNext);

    Iterator<Integer> newIterator = values.iterator();
    assertEquals(Integer.valueOf(1), newIterator.next());
}
~~~

Kiểm thử này xác nhận chính sách fail-fast của **ArraySequence** trong ví dụ. Không suy rộng nó thành yêu cầu rằng mọi iterator trong Java đều phải ném **ConcurrentModificationException** khi collection thay đổi.

## 8. Những quyết định cần ghi rõ trong API

Khi công bố một kiểu dữ liệu dạng mảng triển khai **Iterable<E>**, hãy xác định rõ:

1. Mỗi lần gọi **iterator()** có tạo iterator mới và cursor mới hay không?
2. Các lượt duyệt có đọc chung dữ liệu hiện tại hay đọc snapshot?
3. Thay đổi cấu trúc trong khi iterator đang hoạt động sẽ bị từ chối, được phản ánh hay không được hỗ trợ?
4. Iterator có hỗ trợ **remove()** không?
5. Collection có cho phép phần tử null không?
6. Thứ tự duyệt có ổn định theo chỉ số mảng không?

Một collection có thể duyệt lại nên tạo trạng thái duyệt độc lập cho mỗi lần gọi **iterator()**. Trạng thái đó thường nhỏ và nằm trong chính iterator, còn mảng dữ liệu có thể được chia sẻ. Khi phân biệt rõ cursor riêng với dữ liệu dùng chung, ta có thể hỗ trợ nhiều vòng lặp xen kẽ, vòng lặp lồng nhau và kiểm thử hành vi ở các trường hợp biên mà không làm lộ cấu trúc lưu trữ cho client.
