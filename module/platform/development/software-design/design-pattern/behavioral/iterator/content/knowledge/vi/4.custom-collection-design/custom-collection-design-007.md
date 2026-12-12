# Chọn hỗ trợ remove() hoặc công bố iterator chỉ đọc

Khi thiết kế một tập hợp tùy chỉnh có hỗ trợ Iterator, cần quyết định iterator có cho phép xóa phần tử đang duyệt hay chỉ cung cấp quyền đọc. Cả hai lựa chọn đều hợp lệ theo hợp đồng Java. `Iterator<E>` định nghĩa `remove()` là thao tác tùy chọn, vì vậy việc một kiểu có thể duyệt không đồng nghĩa iterator của nó có thể sửa collection nền.

Quyết định này ảnh hưởng đến cách client sử dụng collection, trạng thái mà iterator phải lưu, cách collection xử lý thay đổi cấu trúc và các trường hợp cần kiểm thử. Hãy công bố rõ chính sách ngay trong API và tài liệu của lớp.

## 1. Phân biệt quyền sửa collection và quyền sửa qua iterator

Có hai câu hỏi riêng:

- Collection có cung cấp thao tác thay đổi dữ liệu như `add()` hoặc `remove()` hay không?
- Iterator trả về có cho phép xóa phần tử vừa duyệt bằng `Iterator.remove()` hay không?

Hai quyền này không bắt buộc phải giống nhau. Một collection có thể cho phép thêm phần tử qua phương thức `add()` nhưng trả về iterator chỉ đọc. Ngược lại, một collection có thể cho phép xóa qua iterator dù không cung cấp phương thức xóa theo giá trị trên chính collection.

`Iterable<E>` chỉ yêu cầu cung cấp `iterator()`. Giao diện này không hứa rằng collection có thể sửa đổi, và cũng không hứa `remove()` được hỗ trợ. `Iterator<E>` có khai báo `remove()`, nhưng đặc tả đánh dấu thao tác này là tùy chọn. Nếu triển khai không hỗ trợ, nó có thể ném `UnsupportedOperationException`.

| Thiết kế | Có thể duyệt? | Có thể gọi iterator.remove()? | Ý nghĩa |
|---|---|---|---|
| Collection và iterator có thể sửa | Có | Có | Client được xóa phần tử vừa nhận qua iterator. |
| Collection có API sửa, iterator chỉ đọc | Có | Không | Chỉ các phương thức được công bố của collection mới được dùng để cập nhật. |
| Collection chỉ đọc hoặc bất biến | Có | Không | Không có đường cập nhật cấu trúc qua API công khai. |
| Iterator duyệt snapshot | Có | Thường không | Lượt duyệt phản ánh bản chụp dữ liệu tại một thời điểm xác định. |

Điểm quan trọng là phải mô tả đúng hợp đồng thực tế. Đừng để client suy luận khả năng sửa đổi chỉ từ tên lớp, kiểu trả về `Iterable<E>` hoặc việc phương thức `remove()` xuất hiện trên giao diện `Iterator<E>`.

## 2. Khi nào nên hỗ trợ remove()?

Hỗ trợ `Iterator.remove()` phù hợp khi việc xóa phần tử trong lúc duyệt là một thao tác tự nhiên của collection. Ví dụ:

- Collection quản lý danh sách công việc và client cần xóa các công việc đã hoàn thành ngay trong lượt duyệt.
- Cấu trúc dữ liệu có thể cập nhật an toàn sau khi xóa một nút hoặc phần tử.
- API muốn hỗ trợ mẫu duyệt rồi lọc, trong đó iterator điều khiển cả việc đọc và xóa phần tử hiện tại.

Khi hỗ trợ, iterator phải quản lý được phần tử vừa trả về và điều chỉnh trạng thái sau khi xóa. Với một danh sách tuyến tính, thường cần các trạng thái:

- `cursor`: vị trí sẽ được trả về ở lần gọi `next()` tiếp theo.
- `lastReturned`: vị trí được trả về gần nhất; dùng để xác định phần tử mà `remove()` được phép xóa.
- `expectedModCount`: phiên bản cấu trúc được ghi nhận khi tạo iterator; dùng để phát hiện thay đổi từ bên ngoài nếu collection áp dụng chính sách fail-fast.

Hợp đồng `remove()` yêu cầu đã có một lần `next()` thành công, và mỗi lần `next()` thành công chỉ cho phép một lần xóa. Gọi `remove()` trước `next()` hoặc gọi hai lần liên tiếp mà không có lần `next()` mới phải dẫn đến `IllegalStateException`. Nếu iterator không hỗ trợ xóa, nó ném `UnsupportedOperationException`.

## 3. Hiện thực collection có iterator hỗ trợ xóa

Ví dụ sau xây dựng `TaskSequence<E>` bằng `ArrayList<E>` bên trong. Collection cung cấp `add()` và `size()`; iterator có thể xóa phần tử vừa trả về. Ví dụ dùng `modCount` để phát hiện thay đổi cấu trúc từ bên ngoài.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class TaskSequence<E> implements Iterable<E> {
    private final List<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public int size() {
        return elements.size();
    }

    private void removeAt(int index) {
        elements.remove(index);
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new SequenceIterator();
    }

    private final class SequenceIterator implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < elements.size();
        }

        @Override
        public E next() {
            checkForComodification();

            if (cursor >= elements.size()) {
                throw new NoSuchElementException();
            }

            lastReturned = cursor;
            return elements.get(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Cần gọi next() thành công trước khi remove()."
                );
            }

            TaskSequence.this.removeAt(lastReturned);

            // Các phần tử phía sau dịch trái sau khi xóa.
            cursor = lastReturned;

            // Chỉ một lần remove cho mỗi lần next() thành công.
            lastReturned = -1;

            // Đồng bộ phiên bản sau thay đổi do chính iterator thực hiện.
            expectedModCount = modCount;
        }
    }
}
~~~

Cách triển khai này thể hiện các nguyên tắc sau:

1. Mỗi lời gọi `iterator()` tạo một iterator mới, vì vậy mỗi lượt duyệt có `cursor` và `lastReturned` độc lập.
2. `hasNext()` chỉ kiểm tra còn phần tử hay không; nó không dịch chuyển cursor.
3. `next()` kiểm tra trạng thái, ném `NoSuchElementException` khi hết phần tử và ghi nhận vị trí vừa trả về.
4. `remove()` chỉ xóa phần tử được trả về gần nhất. Sau khi xóa, cursor trở về vị trí vừa xóa vì phần tử tiếp theo đã dịch vào vị trí đó.
5. Iterator cập nhật `expectedModCount` sau khi tự xóa phần tử để tiếp tục duyệt hợp lệ.
6. Nếu collection được thêm phần tử từ bên ngoài trong lúc iterator hoạt động, phiên bản không khớp và iterator ném `ConcurrentModificationException` ở lần kiểm tra tiếp theo.

Ví dụ sử dụng:

~~~java
TaskSequence<String> tasks = new TaskSequence<>();
tasks.add("Đã hoàn thành");
tasks.add("Đang thực hiện");
tasks.add("Đã hoàn thành");

Iterator<String> iterator = tasks.iterator();

while (iterator.hasNext()) {
    String task = iterator.next();

    if (task.equals("Đã hoàn thành")) {
        iterator.remove();
    }
}

System.out.println(tasks.size()); // 1
~~~

Client không phải tự điều chỉnh chỉ số sau khi xóa. Iterator chịu trách nhiệm giữ cho lượt duyệt tiếp tục ở phần tử kế tiếp.

Đây là ví dụ cho collection tuyến tính. Nếu cấu trúc bên trong là cây, danh sách liên kết hoặc bảng băm, thuật toán xóa và trạng thái iterator sẽ khác. Hãy để collection thực hiện thao tác xóa nội bộ phù hợp với cấu trúc dữ liệu; client chỉ nhìn thấy hợp đồng Iterator.

## 4. Khi nào nên công bố iterator chỉ đọc?

Iterator chỉ đọc phù hợp khi collection muốn kiểm soát toàn bộ đường cập nhật, hoặc khi việc xóa trong lúc duyệt không có ý nghĩa rõ ràng. Một số trường hợp:

- Dữ liệu đến từ kết quả truy vấn, cấu hình hoặc một nguồn bên ngoài chỉ cho phép đọc.
- Collection là một view được tạo ra để hiển thị dữ liệu cho thành phần khác.
- Việc xóa cần đi qua một nghiệp vụ riêng, ví dụ phải kiểm tra quyền, ghi nhật ký hoặc cập nhật nhiều cấu trúc cùng lúc.
- Collection muốn bảo vệ bất biến nội bộ và chỉ cho phép thay đổi qua các phương thức có kiểm soát.

Có thể giữ collection bên trong và trả về iterator từ một wrapper không cho sửa đổi:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

public final class ReadOnlyIterationSequence<E> implements Iterable<E> {
    private final List<E> elements = new ArrayList<>();

    public void add(E element) {
        elements.add(element);
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return Collections.unmodifiableList(elements).iterator();
    }
}
~~~

Trong ví dụ này, collection vẫn cho phép thêm phần tử bằng phương thức `add()`, nhưng iterator được trả về không cho phép xóa. `Collections.unmodifiableList(...)` tạo một view không sửa được; iterator của view ném `UnsupportedOperationException` khi client gọi `remove()`.

Đây là một lựa chọn hợp lệ: quyền sửa collection qua API của lớp và quyền sửa qua iterator được công bố độc lập. Nếu muốn collection hoàn toàn bất biến, không cung cấp cả phương thức `add()` và không giữ tham chiếu có thể sửa đổi bị lộ ra bên ngoài.

### Chọn view hay snapshot?

Một view không sửa đổi và một snapshot có hành vi khác nhau:

| Cách trả về | Thay đổi ở collection gốc | Bộ nhớ bổ sung | Ý nghĩa |
|---|---|---|---|
| Unmodifiable view | Có thể được nhìn thấy qua view | Thường chỉ cần wrapper | View đọc dữ liệu hiện tại nhưng chặn thao tác sửa qua view. |
| Snapshot | Không ảnh hưởng đến dữ liệu đã chụp | Cần bản sao dữ liệu | Iterator duyệt trạng thái được sao chép tại thời điểm tạo snapshot. |

`Collections.unmodifiableList(elements)` trong ví dụ là view, không phải snapshot. Nếu collection bên trong thay đổi sau khi iterator được tạo, hành vi duyệt còn phụ thuộc iterator của danh sách nền. Với `ArrayList`, thay đổi cấu trúc từ bên ngoài thường được phát hiện bằng cơ chế fail-fast.

Nếu cần snapshot, có thể sao chép dữ liệu trước khi tạo view:

~~~java
List<E> snapshot = Collections.unmodifiableList(
    new ArrayList<>(elements)
);
return snapshot.iterator();
~~~

Snapshot tốn thời gian và bộ nhớ để sao chép, nhưng lượt duyệt không bị ảnh hưởng bởi các cập nhật cấu trúc sau thời điểm chụp. Cần cân nhắc chi phí này khi collection lớn hoặc snapshot được tạo thường xuyên.

## 5. Công bố hợp đồng rõ ràng cho client

Khả năng xóa không thể được xác định đáng tin cậy chỉ từ kiểu trả về `Iterator<E>`. Giao diện này không có phương thức như `supportsRemove()`. Vì vậy, tài liệu API cần nói rõ chính sách.

Nếu hỗ trợ xóa, mô tả:

- `remove()` xóa phần tử nào và có điều kiện gọi nào.
- Sau khi xóa, iterator có tiếp tục duyệt được không.
- Collection có phát hiện thay đổi cấu trúc từ bên ngoài không.
- Có giới hạn nào khi nhiều iterator cùng tồn tại không.

Nếu chỉ đọc, ghi rõ `remove()` ném `UnsupportedOperationException`. Cũng cần giải thích các phương thức khác của collection có thể sửa dữ liệu hay không, để client không nhầm iterator chỉ đọc với collection bất biến.

Ví dụ mô tả API:

~~~java
/**
 * Duyệt các tác vụ theo thứ tự được lưu.
 *
 * Iterator hỗ trợ remove(): thao tác này xóa phần tử được trả về
 * gần nhất bởi next(). Mỗi lần next() thành công chỉ cho phép
 * một lần remove().
 *
 * Thay đổi cấu trúc collection qua phương thức khác trong lúc
 * iterator hoạt động có thể làm iterator ném
 * ConcurrentModificationException.
 */
public Iterator<E> iterator() {
    return new SequenceIterator();
}
~~~

Đối với iterator chỉ đọc:

~~~java
/**
 * Trả về iterator chỉ đọc theo thứ tự lưu trữ.
 *
 * Iterator không hỗ trợ remove() và sẽ ném
 * UnsupportedOperationException nếu thao tác này được gọi.
 */
public Iterator<E> iterator() {
    return Collections.unmodifiableList(elements).iterator();
}
~~~

Không nên để client gọi `remove()` rồi bắt `UnsupportedOperationException` để dò xem iterator có hỗ trợ hay không. Cách đó biến một giới hạn API thành lỗi điều khiển luồng và khiến ý định của mã khó hiểu. Hãy công bố khả năng ngay trong tài liệu và lựa chọn đúng kiểu collection/view từ đầu.

## 6. Ảnh hưởng của nhiều iterator và thay đổi collection

Mỗi lời gọi `iterator()` thường tạo trạng thái duyệt riêng, nhưng các iterator vẫn có thể dùng chung dữ liệu nền. Nếu một iterator hỗ trợ xóa và xóa phần tử, iterator khác có thể trở nên không còn hợp lệ.

Với chính sách fail-fast, collection lưu một bộ đếm thay đổi cấu trúc. Iterator ghi nhận bộ đếm khi được tạo và kiểm tra nó trong các thao tác duyệt. Khi iterator tự xóa, nó cập nhật phiên bản mong đợi; khi một thao tác khác thay đổi cấu trúc, phiên bản không còn khớp.

Fail-fast là cơ chế phát hiện lỗi best-effort, không phải cơ chế đồng bộ hóa. Nó không làm collection an toàn cho nhiều thread. Nếu nhiều thread cần duyệt và cập nhật, hãy chọn collection đồng thời có hợp đồng phù hợp, dùng snapshot hoặc bảo vệ thao tác bằng cùng một cơ chế đồng bộ.

Với iterator chỉ đọc, cũng cần phân biệt hai chính sách:

- Iterator chỉ chặn việc xóa qua chính iterator; collection vẫn có thể được cập nhật thông qua API khác.
- Iterator duyệt snapshot; dữ liệu được nhìn thấy trong lượt duyệt không thay đổi theo collection gốc.

Tài liệu nên cho biết trường hợp nào được áp dụng. Nếu không, client có thể nhầm rằng “chỉ đọc” đồng nghĩa với “dữ liệu không thay đổi trong lúc duyệt”.

## 7. Kiểm thử cả hai lựa chọn

Bộ kiểm thử cần xác nhận hợp đồng được công bố, chứ không chỉ xác nhận rằng collection trả về đúng các phần tử.

Với iterator hỗ trợ xóa, hãy kiểm tra:

- Xóa đúng phần tử được trả về gần nhất bởi `next()`.
- Gọi `remove()` trước `next()` ném `IllegalStateException`.
- Gọi `remove()` hai lần liên tiếp mà không có `next()` mới ném `IllegalStateException`.
- Sau khi xóa phần tử ở đầu hoặc giữa, phần tử kế tiếp không bị bỏ qua.
- Thay đổi cấu trúc từ bên ngoài được phát hiện theo chính sách fail-fast đã công bố.
- Hai iterator mới có trạng thái cursor độc lập.

Với iterator chỉ đọc, hãy kiểm tra:

- Có thể duyệt hết phần tử theo đúng thứ tự.
- `remove()` ném `UnsupportedOperationException`.
- Nếu dùng unmodifiable view, thao tác cập nhật collection gốc có hành vi đúng như tài liệu.
- Nếu dùng snapshot, cập nhật collection gốc sau khi chụp không làm thay đổi dữ liệu mà snapshot đang duyệt.

Ví dụ JUnit 5 cho hai hợp đồng:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class CustomSequenceTest {
    @Test
    void mutableIteratorRemovesLastReturnedElement() {
        TaskSequence<Integer> sequence = new TaskSequence<>();
        sequence.add(10);
        sequence.add(20);
        sequence.add(30);

        Iterator<Integer> iterator = sequence.iterator();

        assertEquals(10, iterator.next());
        assertEquals(20, iterator.next());
        iterator.remove();

        assertEquals(2, sequence.size());
        assertEquals(30, iterator.next());
    }

    @Test
    void mutableIteratorRejectsRemoveBeforeNext() {
        TaskSequence<Integer> sequence = new TaskSequence<>();
        sequence.add(1);

        Iterator<Integer> iterator = sequence.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void mutableIteratorRejectsSecondRemove() {
        TaskSequence<Integer> sequence = new TaskSequence<>();
        sequence.add(1);

        Iterator<Integer> iterator = sequence.iterator();
        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void externalStructuralChangeIsDetected() {
        TaskSequence<Integer> sequence = new TaskSequence<>();
        sequence.add(1);
        sequence.add(2);

        Iterator<Integer> iterator = sequence.iterator();
        assertEquals(1, iterator.next());

        sequence.add(3);

        assertThrows(
            java.util.ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void readOnlyIteratorRejectsRemove() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2, 3)
        );
        Iterator<Integer> iterator =
            Collections.unmodifiableList(values).iterator();

        assertEquals(1, iterator.next());

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

Các kiểm thử trên thể hiện rằng hai chính sách khác nhau nhưng đều có thể được triển khai đúng. Trong dự án thực tế, nên bổ sung kiểm thử cho iterator rỗng, collection chỉ có một phần tử, xóa liên tiếp các phần tử thỏa điều kiện và các tình huống cập nhật mà API công bố.

## 8. Quy trình ra quyết định

Trước khi hoàn thiện custom collection, hãy trả lời các câu hỏi sau:

1. Client có cần xóa phần tử ngay trong lúc duyệt không?
2. Xóa một phần tử có thể được thực hiện an toàn bởi chính iterator không?
3. Nếu xóa được, iterator có thể xác định chính xác phần tử vừa trả về và điều chỉnh cursor không?
4. Nếu không xóa được, API có công bố rõ `UnsupportedOperationException` không?
5. Collection có cung cấp phương thức sửa riêng và có yêu cầu kiểm tra quyền hoặc nghiệp vụ trước khi sửa không?
6. Iterator là view của dữ liệu đang sống hay snapshot tại một thời điểm?
7. Nhiều iterator cùng tồn tại và thay đổi collection có được xử lý theo một chính sách rõ ràng không?
8. Bộ kiểm thử đã xác nhận cả khả năng được hỗ trợ và ngoại lệ của thao tác không được hỗ trợ chưa?

Hãy hỗ trợ `remove()` khi xóa qua iterator là một phần có ích và có thể bảo đảm đúng trạng thái duyệt. Hãy công bố iterator chỉ đọc khi collection cần kiểm soát cập nhật hoặc lượt duyệt chỉ nên cung cấp dữ liệu. Dù chọn cách nào, hợp đồng rõ ràng giúp client sử dụng collection đúng cách và giúp triển khai được kiểm thử theo hành vi đã cam kết.

