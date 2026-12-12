# Giới hạn quyền truy cập vào mảng, nút liên kết và trạng thái nội bộ

## Mục tiêu

Sau bài học này, bạn có thể:

- Giải thích vì sao mảng lưu trữ, nút liên kết và trạng thái duyệt cần được giữ bên trong collection.
- Thiết kế API công khai cho collection tùy chỉnh bằng các thao tác có ý nghĩa như thêm phần tử, lấy phần tử, xem kích thước và tạo iterator.
- Triển khai Iterable<E> để mã khách duyệt phần tử mà không nhận được tham chiếu tới cấu trúc lưu trữ.
- Phân biệt bản sao dữ liệu, view không cho sửa và iterator đọc trực tiếp từ collection.
- Kiểm tra việc đóng gói bằng các trường hợp thay đổi mảng trả về, tạo nhiều iterator và sửa collection trong lúc duyệt.

## Vì sao collection cần bảo vệ cấu trúc bên trong?

Một collection tùy chỉnh thường lưu dữ liệu bằng mảng, danh sách liên kết, cây hoặc một cấu trúc chuyên biệt. Cấu trúc đó có các quy tắc nội bộ để bảo đảm dữ liệu luôn hợp lệ.

Ví dụ, một collection dùng mảng có thể duy trì các điều kiện:

- Mảng lưu trữ không được truy cập trực tiếp từ bên ngoài.
- Kích thước hợp lệ luôn nằm trong khoảng từ 0 đến sức chứa của mảng.
- Các phần tử hợp lệ nằm liên tục từ chỉ số 0 đến size - 1.
- Các vị trí từ size trở đi không thuộc phần dữ liệu đang được lưu.

Một danh sách liên kết cũng có các điều kiện riêng: nút đầu tiên phải được tham chiếu bởi head, số nút phải khớp với size, nút cuối phải có next bằng null, và không được tạo liên kết vòng ngoài ý muốn.

Nếu mã khách nhận được mảng hoặc nút nội bộ, nó có thể sửa trực tiếp các trường dữ liệu và phá vỡ những điều kiện này. Khi đó, collection không còn kiểm soát được cách dữ liệu được thêm, xóa hoặc duyệt. Một lỗi ở một nơi có thể làm hỏng hành vi của nhiều phương thức khác.

Mẫu Iterator giúp giải quyết phần duyệt: collection cung cấp một đối tượng thực hiện giao thức Iterator<E>, còn mã khách chỉ nhìn thấy các phần tử E theo thứ tự đã định nghĩa. Mã khách không cần biết iterator đang dùng chỉ số mảng, tham chiếu nút liên kết hay bộ đệm.

## Nguyên tắc thiết kế ranh giới truy cập

Một collection có thể được tổ chức thành ba lớp trách nhiệm:

| Thành phần | Trách nhiệm | Quyền truy cập |
|---|---|---|
| API công khai của collection | Cung cấp các thao tác nghiệp vụ như add, get, size và iterator. | Mã khách được gọi các phương thức đã công bố. |
| Cấu trúc lưu trữ | Quản lý mảng, nút, liên kết, kích thước và các bất biến. | Chỉ collection và các lớp nội bộ cần thiết được truy cập. |
| Iterator cụ thể | Giữ trạng thái của một lượt duyệt và trả từng phần tử. | Mã khách nhận Iterator<E>, không nhận lớp triển khai hoặc cấu trúc lưu trữ. |

Trong Java, các công cụ ngôn ngữ hỗ trợ ranh giới này gồm:

- **private**: giới hạn trường và phương thức trong lớp khai báo.
- **private nested class**: giữ lớp iterator hoặc lớp Node làm chi tiết triển khai.
- **interface**: công bố hợp đồng Iterator<E> hoặc Iterable<E> thay vì lớp cụ thể.
- **defensive copy**: trả bản sao khi cần cung cấp dữ liệu dạng mảng hoặc danh sách mà người gọi có thể sửa.
- **immutable value**: dùng đối tượng bất biến hoặc bản sao khi không muốn người gọi sửa cả phần tử bên trong.

Đóng gói không chỉ là đặt trường thành private. API cũng cần tránh trả ra tham chiếu có thể dẫn người gọi đi vòng qua các phương thức kiểm soát của collection.

## Không trả trực tiếp mảng lưu trữ

Giả sử collection dùng một mảng Object[] để lưu phần tử. Cách viết sau làm lộ cấu trúc nội bộ:

~~~java
public Object[] getElements() {
    return elements;
}
~~~

Mã khách có thể sửa mảng mà không gọi bất kỳ phương thức nào của collection:

~~~java
Object[] values = catalog.getElements();
values[0] = "Dữ liệu bị thay thế";
values[1] = null;
~~~

Nếu collection phụ thuộc vào loại phần tử, thứ tự, số lượng hoặc các điều kiện khác, việc sửa trực tiếp có thể phá vỡ bất biến. Mã khách cũng có thể giữ tham chiếu đến mảng trong thời gian dài, khiến collection không thể tự do thay đổi cách lưu trữ.

Nếu thật sự cần cung cấp dữ liệu dạng mảng, hãy trả về bản sao:

~~~java
public Object[] toArray() {
    return Arrays.copyOf(elements, size);
}
~~~

Mảng được trả về có thể bị người gọi sửa mà không thay đổi các ô lưu trữ của collection. Đây là bản sao nông: các tham chiếu tới đối tượng phần tử vẫn được sao chép, không phải bản thân các đối tượng.

Ví dụ, nếu phần tử là một đối tượng mutable như Customer, thay đổi thuộc tính của Customer nhận được từ mảng sao chép vẫn có thể ảnh hưởng đến cùng đối tượng mà collection đang giữ. Nếu cần cách ly cả trạng thái phần tử, hãy dùng kiểu bất biến, tạo bản sao phần tử hoặc trả một đối tượng đọc chuyên biệt theo yêu cầu nghiệp vụ.

## Ví dụ collection dùng mảng riêng tư

Ví dụ dưới đây tạo Catalog<E>. Collection quản lý mảng riêng, kích thước và số lần thay đổi cấu trúc. API công khai không trả mảng nội bộ; iterator chỉ trả về từng phần tử.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class Catalog<E> implements Iterable<E> {
    private Object[] elements = new Object[4];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void add(E element) {
        ensureCapacity();
        elements[size] = element;
        size++;
        modCount++;
    }

    public E get(int index) {
        checkIndex(index);
        return elementAt(index);
    }

    public Object[] toArray() {
        return Arrays.copyOf(elements, size);
    }

    private void ensureCapacity() {
        if (size == elements.length) {
            int newCapacity = Math.max(1, elements.length * 2);
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    private void checkIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException(
                "index=" + index + ", size=" + size
            );
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    @Override
    public Iterator<E> iterator() {
        return new CatalogIterator();
    }

    private final class CatalogIterator implements Iterator<E> {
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
        public E next() {
            checkForComodification();

            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            E result = elementAt(cursor);
            cursor++;
            return result;
        }

        @Override
        public void remove() {
            throw new UnsupportedOperationException(
                "Catalog iterator không hỗ trợ remove"
            );
        }
    }
}
~~~

### Đọc các ranh giới trong ví dụ

- **elements** là mảng riêng tư. Mã khách không thể truy cập trường này.
- **size** và **modCount** cũng là trạng thái riêng tư. Người gọi chỉ có thể xem kích thước thông qua size().
- **ensureCapacity()**, **checkIndex()** và **elementAt()** là các thao tác nội bộ. Chúng giữ quy tắc cấp phát, kiểm tra chỉ số và ép kiểu ở một nơi.
- **toArray()** trả bản sao chỉ gồm các phần tử đang có, không trả mảng lưu trữ.
- **CatalogIterator** là lớp private. Mã khách nhận kiểu Iterator<E> thông qua phương thức iterator().
- **cursor** và **expectedModCount** thuộc từng đối tượng iterator. Collection không dùng một con trỏ chung cho mọi lượt duyệt.

Collection có thể thay mảng bằng một cấu trúc khác trong tương lai. Miễn là các phương thức công khai và thứ tự duyệt vẫn tuân thủ hợp đồng, mã khách tiếp tục sử dụng Catalog<E> mà không cần biết thay đổi nội bộ.

### Sử dụng từ mã khách

~~~java
Catalog<String> catalog = new Catalog<>();
catalog.add("Iterator");
catalog.add("Iterable");
catalog.add("ListIterator");

for (String name : catalog) {
    System.out.println(name);
}

Object[] exported = catalog.toArray();
exported[0] = "Giá trị sửa trong bản sao";

System.out.println(catalog.get(0)); // Iterator
~~~

Vòng lặp enhanced for hoạt động vì Catalog<E> triển khai Iterable<E>. Trình biên dịch lấy iterator và dùng giao thức duyệt. Mã khách không cần nhận mảng hay biết CatalogIterator là lớp nào.

Lệnh sửa exported chỉ thay đổi mảng bản sao. Phần tử đầu tiên trong Catalog vẫn là "Iterator".

## Không để lộ nút của danh sách liên kết

Một danh sách liên kết thường dùng một lớp Node<E> để giữ giá trị và tham chiếu đến nút tiếp theo. Nút là chi tiết triển khai; người dùng collection chỉ cần nhận giá trị E.

Không nên công bố một API như:

~~~java
public Node<E> getHead() {
    return head;
}
~~~

Nếu Node là kiểu công khai và các trường next hoặc value có thể bị sửa, mã khách có thể cắt chuỗi, nối sai nút hoặc tạo vòng lặp. Ngay cả khi các trường Node không cho sửa, việc công bố kiểu nút vẫn ràng buộc API với cách lưu trữ hiện tại.

Hãy giữ Node ở phạm vi private:

~~~java
public final class LinkedCatalog<E> implements Iterable<E> {
    private static final class Node<E> {
        private final E value;
        private Node<E> next;

        private Node(E value) {
            this.value = value;
        }
    }

    private Node<E> head;
    private Node<E> tail;
    private int size;
    private int modCount;

    @Override
    public Iterator<E> iterator() {
        return new LinkedIterator();
    }

    // Các phương thức thêm, lấy và kiểm tra dữ liệu được đặt ở đây.
}
~~~

Iterator có thể truy cập các nút ở bên trong collection, nhưng chỉ trả giá trị:

~~~java
private final class LinkedIterator implements Iterator<E> {
    private Node<E> nextNode = head;
    private final int expectedModCount = modCount;

    private void checkForComodification() {
        if (expectedModCount != modCount) {
            throw new ConcurrentModificationException();
        }
    }

    @Override
    public boolean hasNext() {
        checkForComodification();
        return nextNode != null;
    }

    @Override
    public E next() {
        checkForComodification();

        if (nextNode == null) {
            throw new NoSuchElementException();
        }

        E result = nextNode.value;
        nextNode = nextNode.next;
        return result;
    }
}
~~~

Ở đây, nextNode là tham chiếu nội bộ của iterator. Mã khách chỉ nhận E từ next(). Nó không nhận Node<E>, không thể đi theo liên kết next và không thể sửa cấu trúc chuỗi.

Một iterator vẫn có thể giữ tham chiếu tới cấu trúc riêng tư mà không làm lộ cấu trúc đó ra API. Điều cần kiểm soát là kiểu và tham chiếu được trả ra bên ngoài.

## Giữ trạng thái duyệt bên trong từng iterator

Một lỗi thiết kế khác là lưu con trỏ duyệt duy nhất trong collection:

~~~java
public final class BadCatalog<E> implements Iterable<E> {
    private int currentIndex;
    // ...
}
~~~

Nếu hai người dùng tạo hai lượt duyệt trên cùng collection, cả hai sẽ thay đổi cùng currentIndex. Một lượt duyệt có thể làm lượt kia bỏ qua phần tử hoặc kết thúc sớm.

Mỗi lời gọi iterator() nên tạo một đối tượng iterator có trạng thái riêng:

~~~java
Iterator<String> first = catalog.iterator();
Iterator<String> second = catalog.iterator();

System.out.println(first.next());  // Iterator
System.out.println(first.next());  // Iterable
System.out.println(second.next()); // Iterator
~~~

Trong ví dụ, first đã tiến hai phần tử nhưng second vẫn bắt đầu từ phần tử đầu tiên. Mỗi iterator có cursor riêng, còn collection tiếp tục sở hữu dữ liệu chung.

Trạng thái nội bộ cần được phân chia rõ:

| Trạng thái | Nơi lưu phù hợp | Lý do |
|---|---|---|
| Mảng, head, tail | Collection | Đây là cấu trúc lưu trữ của tập hợp. |
| size | Collection | Kích thước phải phản ánh dữ liệu thực tế. |
| modCount | Collection | Theo dõi thay đổi cấu trúc để iterator áp dụng chính sách nhất quán. |
| cursor hoặc nextNode | Mỗi iterator | Mỗi lượt duyệt cần tiến độc lập. |
| lastReturned | Mỗi iterator nếu hỗ trợ remove() | Chỉ iterator đó biết phần tử nào vừa được trả về. |
| expectedModCount | Mỗi iterator | Ghi nhận phiên bản cấu trúc tại thời điểm tạo lượt duyệt. |

Không nên cung cấp các phương thức công khai như setCursor(), setHead(), setSize() hoặc getModCount(). Những phương thức đó cho phép mã khách thay đổi trạng thái mà không tuân thủ quy tắc của collection.

## Iterator trực tiếp, snapshot và view không cho sửa

Đóng gói cấu trúc lưu trữ không có nghĩa mọi iterator phải có cùng chính sách khi collection thay đổi. Cần xác định rõ iterator đang duyệt dữ liệu trực tiếp hay một ảnh chụp.

| Cách cung cấp dữ liệu | Hành vi | Chi phí và giới hạn |
|---|---|---|
| Iterator trực tiếp | Đọc từ collection đang quản lý dữ liệu. Thay đổi cấu trúc ngoài iterator có thể bị phát hiện bằng fail-fast hoặc theo hợp đồng khác. | Thường không cần sao chép toàn bộ dữ liệu. Iterator phụ thuộc vòng đời và chính sách thay đổi của collection. |
| Snapshot iterator | Duyệt một bản sao được tạo tại thời điểm bắt đầu. | Tốn thêm bộ nhớ và thời gian sao chép; lượt duyệt ổn định trước các thay đổi cấu trúc sau đó. |
| Unmodifiable view | Ngăn người dùng sửa qua view, nhưng dữ liệu có thể vẫn thay đổi nếu collection gốc bị sửa qua một tham chiếu khác. | Không nhất thiết tạo bản sao; không phải snapshot. |

Ví dụ, Collections.unmodifiableList(source) tạo một view không cho sửa qua wrapper. Nếu mã khác vẫn giữ source và thêm phần tử, view có thể nhìn thấy thay đổi đó.

Ngược lại, tạo một bản sao rồi bọc bản sao bằng Collections.unmodifiableList sẽ tách cấu trúc danh sách khỏi source. Đây vẫn là bản sao nông: các đối tượng phần tử mutable có thể được chia sẻ. List.copyOf() cũng tạo danh sách không sửa được, nhưng không chấp nhận phần tử null.

Vì vậy, khi thiết kế API, hãy nói rõ người dùng nhận được iterator trực tiếp, snapshot hay view. Đừng dùng cụm từ "read-only" nếu hợp đồng thực tế vẫn cho phép dữ liệu nền thay đổi qua một alias khác.

## Thay đổi collection và chính sách fail-fast

Trong ví dụ Catalog<E>, iterator lưu expectedModCount khi được tạo. Khi add() làm thay đổi cấu trúc, modCount tăng. Lần gọi hasNext() hoặc next() tiếp theo sẽ so sánh hai giá trị và ném ConcurrentModificationException nếu chúng khác nhau.

~~~java
Catalog<String> catalog = new Catalog<>();
catalog.add("A");

Iterator<String> iterator = catalog.iterator();
catalog.add("B");

iterator.next(); // ConcurrentModificationException
~~~

Cơ chế fail-fast giúp phát hiện một số lỗi sử dụng collection, nhưng chỉ là best-effort. Nó không bảo đảm phát hiện mọi sửa đổi đồng thời và không làm collection an toàn cho đa luồng. modCount trong ví dụ không được đồng bộ hóa.

Nếu collection cần hỗ trợ nhiều luồng, hãy chọn và mô tả một chính sách rõ ràng: khóa truy cập, snapshot, iterator weakly consistent hoặc một cấu trúc đồng thời chuyên dụng. Việc giấu mảng hay nút bằng private không tự giải quyết vấn đề đồng bộ.

## Kiểm tra việc đóng gói bằng kiểm thử

Các kiểm thử nên xác nhận mã khách chỉ có thể tương tác với collection qua API đã công bố.

Ví dụ JUnit 5 cho Catalog<E>:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;

import org.junit.jupiter.api.Test;

class CatalogTest {

    @Test
    void changingExportedArrayDoesNotChangeCatalog() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");

        Object[] copy = catalog.toArray();
        copy[0] = "Changed";

        assertEquals("A", catalog.get(0));
        assertEquals("B", catalog.get(1));
    }

    @Test
    void iteratorsKeepIndependentPositions() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");

        Iterator<String> first = catalog.iterator();
        Iterator<String> second = catalog.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());
        assertEquals("A", second.next());
    }

    @Test
    void iteratorReturnsValuesAndNotStorageArray() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");

        Iterator<String> iterator = catalog.iterator();

        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void iteratorDetectsExternalStructuralChange() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");

        Iterator<String> iterator = catalog.iterator();
        catalog.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void iteratorDoesNotExposeMutationThroughRemove() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");

        Iterator<String> iterator = catalog.iterator();
        iterator.next();

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

Các kiểm thử này tập trung vào ranh giới:

1. Sửa mảng trả về không làm thay đổi collection.
2. Hai iterator trên cùng collection có trạng thái độc lập.
3. Mã khách nhận giá trị phần tử thông qua Iterator<E>.
4. Chính sách fail-fast phát hiện thay đổi cấu trúc bên ngoài trong ví dụ.
5. Iterator chỉ đọc không cho phép xóa phần tử qua remove().

Với một collection dùng danh sách liên kết, hãy bổ sung kiểm thử cho thứ tự duyệt, trạng thái rỗng, phần tử đầu và cuối, cũng như bảo đảm iterator không trả về Node<E>. Không cần công bố lớp Node để kiểm tra hành vi; hãy kiểm tra giá trị mà API trả về.

## Danh sách rà soát khi thiết kế custom collection

Trước khi công bố một collection tùy chỉnh, hãy kiểm tra:

- Mảng lưu trữ hoặc tham chiếu head/tail có được khai báo private không?
- Kiểu Node có nằm trong phạm vi private không?
- Có phương thức công khai nào trả về mảng gốc, Node hoặc tham chiếu nội bộ có thể sửa không?
- Các bất biến về size, capacity, liên kết và thứ tự có được bảo vệ bởi phương thức của collection không?
- Collection có triển khai Iterable<E> và trả Iterator<E> thay vì lớp iterator cụ thể không?
- Mỗi iterator có giữ cursor hoặc nextNode riêng không?
- Chính sách thay đổi collection trong khi duyệt có được xác định rõ không?
- Bản sao trả ra là bản sao nông hay sâu? Các phần tử có mutable không?
- View không cho sửa có phản ánh thay đổi từ collection gốc không?
- Iterator có hỗ trợ remove() hay chủ động từ chối thao tác đó?

Một collection được đóng gói tốt kiểm soát được cấu trúc và trạng thái của chính nó. Iterator mở ra khả năng duyệt phần tử theo một hợp đồng nhỏ, ổn định, nhờ vậy mã sử dụng không phụ thuộc vào mảng, nút liên kết hay cách collection quản lý vị trí nội bộ.

