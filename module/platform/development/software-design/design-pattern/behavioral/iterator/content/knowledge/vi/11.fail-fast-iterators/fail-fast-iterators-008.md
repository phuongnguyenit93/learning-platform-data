# Xử lý mở rộng mảng, clear() và thay đổi qua các đường cập nhật khác

Iterator fail-fast thường ghi nhận một phiên bản của collection khi được tạo. Khi collection thay đổi theo cách có thể làm lượt duyệt mất tính nhất quán, iterator so sánh phiên bản hiện tại với phiên bản đã ghi nhận và có thể ném `ConcurrentModificationException`.

Với collection dựa trên mảng, việc quản lý phiên bản cần phân biệt thay đổi cấu trúc logic với thay đổi bộ nhớ bên trong. Thêm hoặc xóa phần tử, gọi `clear()`, cập nhật qua view hay thực hiện thao tác hàng loạt đều có thể ảnh hưởng đến iterator. Mở rộng capacity cũng thay thế mảng nền, nhưng không nhất thiết làm thay đổi dãy phần tử. Bài học này trình bày cách xác định và quản lý những đường cập nhật đó.

## 1. Iterator fail-fast dựa vào phiên bản collection

Một collection tự cài đặt thường có bộ đếm thay đổi cấu trúc, ví dụ `modCount`. Khi tạo iterator, iterator lưu giá trị hiện tại vào `expectedModCount`.

~~~text
Collection:
  elements = [A, B, C]
  size = 3
  modCount = 5

Tạo iterator:
  expectedModCount = 5
  cursor = 0

Một đường cập nhật làm thay đổi collection:
  modCount = 6

Iterator thao tác tiếp:
  expectedModCount (5) != modCount (6)
  -> ConcurrentModificationException
~~~

`modCount` là chi tiết triển khai, không phải trường được client truy cập trong Java Collections Framework. Nó giúp collection phát hiện một số trường hợp iterator đang duyệt trên trạng thái cũ.

Cần xác định rõ thao tác nào làm tăng bộ đếm. Nếu bỏ sót một đường cập nhật, iterator có thể tiếp tục duyệt trên cấu trúc đã thay đổi mà không phát hiện. Nếu tăng bộ đếm cho mọi thao tác dù không ảnh hưởng lượt duyệt, iterator có thể bị vô hiệu hóa không cần thiết.

## 2. Phân biệt kích thước logic và capacity của mảng

Collection dựa trên mảng thường quản lý:

- `elements`: mảng nền chứa dữ liệu.
- `size`: số phần tử logic đang có.
- `capacity`: số ô có thể chứa, bằng `elements.length`.
- `modCount`: phiên bản dùng để theo dõi các thay đổi ảnh hưởng đến lượt duyệt.

Ví dụ, mảng có capacity bằng 8 nhưng chỉ chứa 3 phần tử:

~~~text
index:       0    1    2    3    4    5    6    7
elements:   [A]  [B]  [C]  [ ]  [ ]  [ ]  [ ]  [ ]
size = 3
capacity = 8
~~~

Iterator chỉ được duyệt các phần tử từ index 0 đến `size - 1`. Các ô còn lại là vùng trống dự phòng. Vì vậy, thay đổi capacity và thay đổi nội dung logic là hai việc khác nhau.

### Mở rộng mảng khi thêm phần tử

Khi không còn chỗ trống, collection cấp phát mảng lớn hơn và sao chép phần tử:

~~~java
private void ensureCapacity(int minCapacity) {
    if (minCapacity <= elements.length) {
        return;
    }

    int newCapacity = Math.max(elements.length * 2, minCapacity);
    elements = Arrays.copyOf(elements, newCapacity);
}
~~~

Việc cấp phát mảng mới thay đổi tham chiếu `elements` và capacity. Nếu dãy phần tử và thứ tự không thay đổi, iterator đọc lại trường `elements` của collection ở mỗi lần thao tác vẫn có thể tiếp tục đúng về mặt logic. Nếu iterator giữ một tham chiếu cố định đến mảng cũ, nó có thể tiếp tục đọc vùng nhớ cũ và không nhìn thấy dữ liệu mới.

Với collection tự thiết kế, cần chọn và ghi rõ một trong hai chính sách:

- **Capacity-only không vô hiệu hóa iterator:** iterator luôn truy cập mảng hiện tại qua collection; việc cấp phát mảng mới không đổi `size` hay thứ tự phần tử nên không tăng `modCount`.
- **Thay backing array làm vô hiệu hóa iterator:** nếu iterator giữ tham chiếu trực tiếp đến mảng hoặc muốn áp dụng chính sách bảo thủ, việc thay mảng tăng phiên bản và làm iterator cũ fail-fast.

Dù chọn chính sách nào, thao tác thêm phần tử vẫn là thay đổi cấu trúc và phải làm iterator cũ không còn hợp lệ. Nếu `ensureCapacity()` chỉ là bước nội bộ của `add()`, hãy tránh tăng `modCount` hai lần cho cùng một lần thêm. Có thể để `ensureCapacity()` chỉ cấp phát, còn phương thức công khai thay đổi nội dung chịu trách nhiệm cập nhật phiên bản.

## 3. clear() phải cập nhật cả dữ liệu và phiên bản

`clear()` xóa toàn bộ phần tử logic. Với mảng chứa đối tượng, collection nên xóa các tham chiếu cũ để bộ thu gom rác có thể thu hồi đối tượng nếu không còn nơi nào khác tham chiếu đến chúng.

~~~java
public void clear() {
    for (int i = 0; i < size; i++) {
        elements[i] = null;
    }

    size = 0;
    modCount++;
}
~~~

Sau khi gọi `clear()`:

- `size` bằng 0.
- Các ô từng chứa phần tử được đặt lại thành `null`.
- Capacity thường được giữ nguyên để collection có thể tái sử dụng vùng nhớ.
- Iterator được tạo trước đó có phiên bản cũ và sẽ fail-fast ở thao tác có kiểm tra phiên bản tiếp theo.

Một số triển khai tăng `modCount` mỗi lần gọi `clear()`, kể cả khi collection vốn đã rỗng; `ArrayList` của OpenJDK thực hiện theo cách này. Một collection tự thiết kế có thể chỉ tăng bộ đếm khi trạng thái logic thực sự thay đổi, nhưng cần giữ chính sách nhất quán và được kiểm thử. Tăng phiên bản ngay cả khi collection rỗng là lựa chọn bảo thủ: một lời gọi clear vẫn kết thúc lượt duyệt trước đó theo hợp đồng của collection.

Ví dụ về iterator bị vô hiệu hóa sau clear:

~~~java
ArraySequence<String> values = new ArraySequence<>();
values.add("An");
values.add("Bình");

Iterator<String> iterator = values.iterator();

values.clear();

// Iterator được tạo trước clear không còn hợp lệ.
iterator.next(); // ConcurrentModificationException
~~~

Không nên đặt `cursor` về 0 hoặc âm thầm làm mới `expectedModCount` của các iterator đang tồn tại. Collection không quản lý tập hợp các iterator bên ngoài; mỗi iterator phải tự phát hiện phiên bản đã thay đổi.

## 4. Các đường cập nhật khác cũng phải được tính đến

Không chỉ `add()` và `remove()` mới có thể ảnh hưởng đến iterator. Hãy lập danh sách tất cả phương thức có thể thay đổi collection:

| Đường cập nhật | Ảnh hưởng thường gặp | Chính sách phiên bản gợi ý |
|---|---|---|
| `add(E)` | Tăng size, có thể mở rộng mảng | Tăng một lần sau khi thêm thành công |
| `addAll(...)` | Thêm nhiều phần tử | Tăng một lần nếu thực sự thêm ít nhất một phần tử |
| `remove(index)` / `remove(Object)` | Giảm size, dịch phần tử | Tăng một lần nếu xóa thành công |
| `clear()` | Xóa toàn bộ nội dung | Tăng phiên bản theo chính sách clear đã công bố |
| `removeAll(...)` / `retainAll(...)` | Có thể xóa nhiều phần tử | Tăng nếu nội dung thay đổi |
| `removeIf(predicate)` | Lọc và loại bỏ phần tử | Tăng nếu có ít nhất một phần tử bị xóa |
| `set(index, value)` | Thay giá trị tại một vị trí, không đổi size | Thường không tăng nếu iterator có thể quan sát giá trị mới một cách an toàn |
| `replaceAll(...)` | Thay nhiều giá trị | Có thể tăng vì nội dung mà iterator sẽ quan sát đã thay đổi |
| `sort(comparator)` | Thay đổi thứ tự phần tử | Tăng vì thứ tự duyệt đang diễn ra bị thay đổi |
| Cập nhật qua `subList` hoặc view | Thay đổi collection nền | Phải phối hợp phiên bản giữa view và collection gốc |

Định nghĩa “structural modification” trong hợp đồng của collection tập trung vào thay đổi kích thước hoặc thay đổi khác làm lượt duyệt không còn đáng tin cậy. Thay giá trị bằng `set()` thường không được xem là thay đổi cấu trúc. Tuy nhiên, các thao tác như sắp xếp hoặc thay thế hàng loạt có thể làm thay đổi nội dung mà iterator sẽ quan sát; một implementation có thể theo dõi chúng bằng bộ đếm để vô hiệu hóa iterator cũ.

Không nên chỉ tăng `modCount` ở một phương thức rồi quên các đường cập nhật khác. Một phương thức bulk hoặc một view có thể sửa cùng mảng nền mà không đi qua `add()` hay `remove()` mà iterator thường dùng.

## 5. Cập nhật hàng loạt: addAll(), removeIf(), removeAll()

Các phương thức cập nhật nhiều phần tử nên có quy tắc tăng phiên bản rõ ràng. Thông thường, một thao tác hàng loạt làm thay đổi collection sẽ tăng `modCount` một lần sau khi thay đổi hoàn tất, thay vì tăng một lần cho từng phần tử.

Ví dụ, `addAll()`:

~~~java
public boolean addAll(Collection<? extends E> source) {
    Object[] incoming = source.toArray();

    if (incoming.length == 0) {
        return false;
    }

    ensureCapacity(size + incoming.length);
    System.arraycopy(incoming, 0, elements, size, incoming.length);
    size += incoming.length;
    modCount++;

    return true;
}
~~~

Đoạn mã lấy dữ liệu đầu vào thành mảng trước khi sửa collection. Điều này cũng tránh một số vấn đề khi nguồn chính là collection đích. Một triển khai đầy đủ cần xác định hành vi khi cấp phát hoặc sao chép thất bại, nhưng chỉ tăng phiên bản sau khi thao tác cập nhật thành công.

Với `removeIf()`, có thể đọc và ghi lại các phần tử còn giữ:

~~~java
import java.util.BitSet;
import java.util.function.Predicate;

public boolean removeIf(Predicate<? super E> predicate) {
    int oldSize = size;
    BitSet removed = new BitSet(oldSize);
    int removeCount = 0;

    for (int read = 0; read < oldSize; read++) {
        if (predicate.test(elementAt(read))) {
            removed.set(read);
            removeCount++;
        }
    }

    if (removeCount == 0) {
        return false;
    }

    int write = 0;
    for (int read = 0; read < oldSize; read++) {
        if (!removed.get(read)) {
            elements[write++] = elements[read];
        }
    }

    for (int i = write; i < oldSize; i++) {
        elements[i] = null;
    }

    size = write;
    modCount++;
    return true;
}
~~~

Phương thức đánh dấu các vị trí cần xóa trước, sau đó mới thu gọn mảng. Vì vậy, nếu predicate ném ngoại lệ trong giai đoạn kiểm tra, collection chưa bị ghi đè một phần. Nếu không phần tử nào bị loại bỏ, phương thức trả về `false` và không thay đổi phiên bản. Nếu có phần tử bị xóa, nó thu gọn vùng dữ liệu, xóa các tham chiếu thừa và tăng phiên bản một lần. Predicate không nên tự sửa cấu trúc collection đang được lọc.

Đối với các phương thức `removeAll()` và `retainAll()`, áp dụng cùng nguyên tắc: xác định nội dung mới, chỉ cập nhật `size` và `modCount` nếu tập phần tử thực sự thay đổi. Cần chú ý trường hợp collection đầu vào chính là collection đích, collection rỗng và phần tử trùng lặp theo `equals()`.

## 6. Thay giá trị bằng set() khác với thay đổi cấu trúc

Một thao tác `set(index, value)` thay thế giá trị ở vị trí đã có mà không đổi kích thước hay vị trí các phần tử:

~~~java
public E set(int index, E value) {
    checkElementIndex(index);

    E oldValue = elementAt(index);
    elements[index] = value;
    return oldValue;
}
~~~

Với iterator dựa trên chỉ số và luôn đọc dữ liệu mới từ collection, `set()` có thể không làm sai vị trí cursor. Iterator sẽ nhìn thấy giá trị mới nếu chưa đọc vị trí đó; nếu đã đọc rồi thì không quay lại để trả giá trị mới lần nữa.

Điều này khác với `sort()`: sắp xếp có thể di chuyển nhiều phần tử qua các vị trí khác, làm thay đổi thứ tự duyệt. Một iterator đang ở giữa lượt duyệt có thể bỏ qua hoặc trả lại phần tử ngoài dự kiến nếu tiếp tục mà không phát hiện thay đổi.

Vì vậy, hãy quyết định theo tác động lên hợp đồng duyệt:

- Thay một giá trị tại vị trí cố định: có thể không tăng phiên bản cấu trúc.
- Thay đổi số phần tử: tăng phiên bản.
- Đổi thứ tự phần tử: nên làm iterator cũ fail-fast.
- Thay toàn bộ dãy giá trị: nên xác định rõ iterator cũ có được tiếp tục hay không; nếu không thể bảo đảm, tăng phiên bản.

## 7. View và subList cũng là đường cập nhật

Một view như `subList(from, to)` không nhất thiết có bản sao dữ liệu. Nó có thể tham chiếu đến collection gốc và chuyển các thao tác cập nhật về collection đó.

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi", "Dũng")
);

List<String> middle = names.subList(1, 3);
Iterator<String> iterator = names.iterator();

middle.clear(); // Xóa phần tử trên danh sách nền
iterator.next(); // Iterator cũ có thể fail-fast
~~~

`middle.clear()` thay đổi danh sách gốc dù client không gọi trực tiếp `names.remove()`. Vì vậy, các thao tác thông qua view phải cập nhật cùng cơ chế phiên bản mà iterator của danh sách gốc sử dụng.

Tương tự, nếu collection cung cấp một view lọc, view chỉ đọc hoặc một adapter có thể sửa đổi, hãy xác định thao tác nào chuyển tiếp về collection nền. Không để một đường cập nhật âm thầm bỏ qua `modCount`.

Với các view lồng nhau, cần giữ quan hệ phiên bản giữa view cha và view con. Nếu một cập nhật từ collection gốc làm view mất hiệu lực, thao tác tiếp theo trên view cần phát hiện trạng thái đó theo hợp đồng của implementation.

## 8. Iterator fail-fast trong collection dựa trên mảng

Một iterator đơn giản có thể kiểm tra phiên bản trước khi đọc và xóa:

~~~java
private final class ArrayIterator implements Iterator<E> {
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
        return cursor < size;
    }

    @Override
    public E next() {
        checkForComodification();

        if (cursor >= size) {
            throw new NoSuchElementException();
        }

        lastReturned = cursor;
        return elementAt(cursor++);
    }

    @Override
    public void remove() {
        checkForComodification();

        if (lastReturned < 0) {
            throw new IllegalStateException();
        }

        ArraySequence.this.removeAt(lastReturned);
        cursor = lastReturned;
        lastReturned = -1;
        expectedModCount = modCount;
    }
}
~~~

Khi iterator tự xóa bằng `remove()`, collection tăng `modCount`. Iterator cập nhật `expectedModCount` của chính nó sau thao tác đó để có thể tiếp tục. Các iterator khác trên cùng collection vẫn giữ phiên bản cũ và có thể fail-fast ở thao tác tiếp theo.

Trong ví dụ này, `hasNext()` cũng kiểm tra phiên bản. Một số iterator của JDK chỉ kiểm tra ở `next()` hoặc các thao tác cụ thể khác; chi tiết thời điểm kiểm tra là đặc điểm triển khai. Không nên dựa vào một thao tác duy nhất luôn ném ngoại lệ ngay khi phát sinh sửa đổi.

## 9. Kiểm thử từng đường cập nhật

Kiểm thử cần bao phủ không chỉ `add()` và `remove()` mà cả `clear()`, thao tác hàng loạt, view và thay đổi giá trị.

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Iterator được tạo rồi gọi `add()` | Iterator cũ phát hiện thay đổi theo chính sách fail-fast |
| Iterator được tạo rồi gọi `clear()` | Iterator cũ bị vô hiệu hóa theo hợp đồng đã chọn |
| `clear()` trên collection rỗng | Phiên bản xử lý nhất quán với chính sách được công bố |
| `ensureCapacity()` chỉ tăng capacity | Hành vi iterator khớp chính sách capacity-only |
| `addAll()` thêm nhiều phần tử | Iterator cũ bị vô hiệu hóa; phiên bản không tăng sai số lần |
| `removeIf()` không xóa phần tử nào | Không báo thay đổi nếu chính sách dựa trên thay đổi thực tế |
| `removeIf()` xóa một hoặc nhiều phần tử | Iterator cũ bị vô hiệu hóa |
| `set()` thay giá trị | Hành vi quan sát giá trị mới đúng chính sách |
| `sort()` đổi thứ tự | Iterator cũ không tiếp tục trên thứ tự lỗi thời |
| Cập nhật qua `subList` | Iterator trên danh sách gốc phát hiện thay đổi |
| Iterator tự gọi `remove()` | Chính iterator đó tiếp tục được duyệt |

Ví dụ JUnit 5 cho một số trường hợp quan trọng:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class ArraySequenceMutationTest {
    @Test
    void clearInvalidatesAnExistingIterator() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2, 3)
        );
        Iterator<Integer> iterator = values.iterator();

        values.clear();

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void addAllInvalidatesAnExistingIterator() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        values.addAll(Arrays.asList(3, 4));

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void setDoesNotChangeListSizeOrOrder() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        Iterator<String> iterator = values.iterator();

        values.set(1, "B2");

        assertEquals("A", iterator.next());
        assertEquals("B2", iterator.next());
        assertEquals(3, values.size());
    }

    @Test
    void subListClearChangesTheBackingList() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C", "D")
        );
        Iterator<String> iterator = values.iterator();

        values.subList(1, 3).clear();

        assertEquals(Arrays.asList("A", "D"), values);
        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

Các kiểm thử fail-fast ở đây minh họa hành vi của những collection JDK cụ thể như `ArrayList`. Với collection tự cài đặt, hãy viết kiểm thử theo chính sách phiên bản đã công bố. Ví dụ, nếu `ensureCapacity()` chỉ thay backing array và không làm thay đổi dãy logic, hãy kiểm tra iterator có thể tiếp tục khi nó không giữ tham chiếu đến mảng cũ.

## 10. Fail-fast không phải cơ chế đồng bộ hóa

`modCount` thường là bộ đếm nội bộ thông thường. Việc kiểm tra phiên bản không tự tạo ra quan hệ happens-before, không bảo đảm khả năng nhìn thấy thay đổi giữa các thread và không bảo vệ mảng khỏi truy cập đồng thời.

Fail-fast chỉ là cơ chế phát hiện lỗi best-effort. Trong môi trường nhiều thread:

- Dùng cùng một khóa để bảo vệ cả thao tác duyệt và cập nhật nếu cần lượt duyệt nhất quán.
- Dùng snapshot nếu lượt duyệt cần nhìn thấy dữ liệu tại một thời điểm cố định.
- Chọn collection đồng thời nếu ứng dụng chấp nhận hợp đồng weakly consistent hoặc snapshot của nó.
- Không bắt `ConcurrentModificationException` rồi tiếp tục như thể dữ liệu vẫn nhất quán.

Không nên dựa vào việc iterator có ném ngoại lệ hay không để quyết định luồng nào được quyền cập nhật. Quyền truy cập và tính nhất quán phải được thiết kế bằng đồng bộ hóa hoặc cấu trúc dữ liệu phù hợp.

## 11. Checklist quản lý version counter

Trước khi hoàn thiện collection dựa trên mảng, hãy kiểm tra:

1. `size` và capacity được phân biệt rõ.
2. `ensureCapacity()` có chính sách cụ thể đối với iterator đang hoạt động.
3. `add()` và `addAll()` tăng phiên bản sau khi thêm thành công.
4. `remove()`, `removeAll()`, `retainAll()` và `removeIf()` cập nhật phiên bản khi nội dung thay đổi.
5. `clear()` xóa tham chiếu cũ và làm iterator cũ mất hiệu lực theo hợp đồng.
6. `set()`, `replaceAll()` và `sort()` được phân loại theo tác động lên nội dung và thứ tự duyệt.
7. Các view như `subList` không bỏ qua cơ chế cập nhật phiên bản của collection nền.
8. Iterator tự sửa collection cập nhật `expectedModCount` của chính nó.
9. Kiểm thử bao phủ các đường cập nhật công khai và trường hợp không thực sự thay đổi dữ liệu.

Fail-fast chỉ đáng tin cậy trong phạm vi những đường cập nhật mà collection quản lý nhất quán. Khi mở rộng mảng, xóa toàn bộ dữ liệu hoặc cập nhật qua view và các phương thức hàng loạt, hãy xem xét tác động lên dãy phần tử mà iterator đang duyệt. Một chính sách phiên bản rõ ràng giúp iterator phát hiện trạng thái lỗi mà không vô hiệu hóa lượt duyệt một cách tùy tiện.

