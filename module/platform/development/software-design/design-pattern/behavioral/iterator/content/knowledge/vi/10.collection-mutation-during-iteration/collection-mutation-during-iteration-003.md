# Rủi ro gọi collection.remove() khi iterator vẫn đang hoạt động

Khi duyệt một collection bằng iterator, việc gọi trực tiếp `collection.remove(...)` có thể làm thay đổi cấu trúc dữ liệu trong khi iterator vẫn giữ trạng thái của lượt duyệt cũ. Với các iterator fail-fast như iterator của `ArrayList`, `HashSet` hoặc nhiều collection chuẩn khác, lần thao tác tiếp theo có thể ném `ConcurrentModificationException`.

Rủi ro này xuất hiện cả trong vòng for-each, vì Java dùng iterator ở bên trong vòng lặp đó. Khi cần xóa phần tử đang duyệt, hãy để iterator thực hiện việc xóa qua `Iterator.remove()`, hoặc dùng một thao tác cấp collection như `removeIf()` nếu phù hợp. Khi có nhiều luồng hoặc cần một ảnh chụp ổn định, phải chọn chính sách đồng bộ hóa hoặc snapshot rõ ràng.

## 1. Vì sao collection.remove() gây rủi ro?

Một iterator thường giữ trạng thái như vị trí phần tử tiếp theo, nút kế tiếp hoặc phiên bản cấu trúc collection tại thời điểm bắt đầu duyệt. Khi client gọi `next()`, iterator tiến trạng thái để chuẩn bị cho lần đọc tiếp theo.

Nếu collection bị thêm hoặc xóa phần tử trực tiếp trong lúc iterator hoạt động, cấu trúc dữ liệu có thể thay đổi trong khi trạng thái iterator chưa được cập nhật. Iterator có thể tiếp tục từ vị trí không còn đúng, bỏ sót phần tử hoặc phát hiện thay đổi và báo lỗi.

Ví dụ với `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class DirectRemovalExample {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            Arrays.asList("An", "Bình", "Chi", "Dũng")
        );

        for (String name : names) {
            if (name.startsWith("B")) {
                names.remove(name);
            }
        }
    }
}
~~~

Vòng for-each sử dụng iterator ẩn. Khi thân vòng lặp gọi `names.remove(name)`, danh sách thay đổi cấu trúc nhưng iterator ẩn không được thông báo để điều chỉnh trạng thái. Với `ArrayList`, lần gọi `next()` tiếp theo thường phát hiện bộ đếm thay đổi không khớp và ném `ConcurrentModificationException`.

Ngoại lệ có thể chỉ xuất hiện ở lần thao tác iterator kế tiếp. Nếu việc sửa xảy ra ở cuối lượt duyệt và không còn thao tác nào tiếp theo, lỗi có thể không được phát hiện trong lần chạy đó. Vì vậy, không nên dựa vào việc một đoạn mã “chạy được” một lần để kết luận cách sửa collection là hợp lệ.

## 2. Vòng for-each cũng dùng iterator

Với một đối tượng `Iterable<E>`, vòng for-each:

~~~java
for (String name : names) {
    System.out.println(name);
}
~~~

được trình biên dịch chuyển thành cách duyệt có iterator về bản chất tương đương:

~~~java
for (Iterator<String> iterator = names.iterator();
     iterator.hasNext();) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Vì vậy, việc gọi `names.remove(name)` bên trong vòng for-each có cùng rủi ro như gọi trực tiếp collection trong một vòng lặp iterator tường minh.

Cần phân biệt hai thao tác:

- `iterator.remove()` yêu cầu chính iterator xóa phần tử vừa trả về và cập nhật trạng thái duyệt của nó.
- `names.remove(name)` yêu cầu collection tự tìm và xóa phần tử, không cập nhật trạng thái của iterator đang tồn tại.

Khi iterator hỗ trợ xóa, thao tác đầu tiên là cách phù hợp để xóa phần tử hiện tại trong lượt duyệt.

## 3. Fail-fast và ConcurrentModificationException

Nhiều collection trong Java Collections Framework dùng cơ chế fail-fast. Một collection có thể lưu bộ đếm thay đổi cấu trúc, thường được gọi là `modCount`. Iterator ghi nhận giá trị đó khi được tạo. Trước một số thao tác, iterator so sánh phiên bản hiện tại với giá trị mong đợi.

~~~text
Tạo iterator
    |
    v
expectedModCount = modCount
    |
    v
next() đọc phần tử
    |
    v
Collection bị sửa trực tiếp
    |
    v
modCount thay đổi
    |
    v
Iterator tiếp tục thao tác
    |
    v
Phiên bản không khớp
    |
    v
ConcurrentModificationException
~~~

Ví dụ, một iterator được tạo khi `modCount = 4`. Client gọi `list.remove(1)`, làm collection tăng bộ đếm thành 5. Iterator vẫn giữ `expectedModCount = 4`. Ở lần kiểm tra kế tiếp, nó nhận thấy hai giá trị khác nhau.

`ConcurrentModificationException` không có nghĩa bắt buộc phải có nhiều thread. Ngoại lệ có thể xảy ra khi một thread tự sửa collection trong lúc chính nó duyệt collection bằng iterator. Từ “concurrent” ở đây nói đến các thao tác sửa đổi chồng lấn với lượt duyệt theo hợp đồng fail-fast.

Cũng cần nhớ:

- Fail-fast chỉ là cơ chế phát hiện lỗi best-effort.
- Không phải mọi collection đều fail-fast.
- Ngoại lệ có thể xuất hiện ở một thao tác iterator sau khi collection bị sửa, không nhất thiết ngay tại lệnh `remove()`.
- Không được dùng `ConcurrentModificationException` để điều phối luồng hoặc bảo đảm tính đúng đắn của chương trình nhiều luồng.

Do đó, mục tiêu của fail-fast là giúp phát hiện sớm một số cách sử dụng iterator sai, chứ không cung cấp cơ chế đồng bộ hóa.

## 4. Cách đúng: dùng Iterator.remove()

`Iterator.remove()` xóa phần tử được trả về gần nhất bởi lần gọi `next()` thành công. Sau khi xóa, iterator tự cập nhật trạng thái để có thể tiếp tục duyệt.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

public class IteratorRemovalExample {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            Arrays.asList("An", "Bình", "Chi", "Dũng")
        );

        Iterator<String> iterator = names.iterator();

        while (iterator.hasNext()) {
            String name = iterator.next();

            if (name.startsWith("B")) {
                iterator.remove();
            }
        }

        System.out.println(names);
        // [An, Chi, Dũng]
    }
}
~~~

Ở đây, iterator chịu trách nhiệm xóa phần tử hiện tại và điều chỉnh cursor. Client không phải tự tính lại vị trí sau khi phần tử bị loại bỏ.

Hợp đồng của `remove()` có các điều kiện:

1. Phải có lần gọi `next()` thành công trước đó.
2. Mỗi lần `next()` thành công chỉ cho phép một lần `remove()`.
3. Gọi `remove()` trước `next()` hoặc gọi hai lần liên tiếp mà không có lần `next()` mới sẽ ném `IllegalStateException`.
4. Nếu iterator không hỗ trợ xóa, phương thức ném `UnsupportedOperationException`.

Ví dụ trạng thái không hợp lệ:

~~~java
Iterator<String> iterator = names.iterator();

iterator.remove(); // IllegalStateException: chưa gọi next()
~~~

Ví dụ xóa hai lần liên tiếp:

~~~java
Iterator<String> iterator = names.iterator();

String first = iterator.next();
iterator.remove();

iterator.remove(); // IllegalStateException: chưa có next() mới
~~~

Nếu collection là không thể sửa đổi, iterator có thể không hỗ trợ `remove()`. Khi đó, cần chọn API chỉ đọc hoặc tạo collection có thể sửa đổi theo yêu cầu của ứng dụng; không nên giả định mọi iterator đều xóa được.

## 5. Dùng removeIf() khi điều kiện xóa là một predicate

Nếu mục tiêu chỉ là loại bỏ mọi phần tử thỏa một điều kiện, `Collection.removeIf()` thường thể hiện ý định rõ ràng hơn một vòng lặp thủ công. Phương thức này có từ Java 8:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class RemoveIfExample {
    public static void main(String[] args) {
        List<Integer> numbers = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4, 5, 6)
        );

        numbers.removeIf(number -> number % 2 == 0);

        System.out.println(numbers); // [1, 3, 5]
    }
}
~~~

`removeIf()` nhận một `Predicate` và xóa các phần tử mà predicate trả về `true`. Collection chịu trách nhiệm triển khai việc duyệt và cập nhật cấu trúc theo cách phù hợp với nó.

Lựa chọn này hữu ích khi:

- Điều kiện xóa độc lập với vị trí duyệt.
- Không cần thực hiện thêm nhiều thao tác cho từng phần tử.
- API collection hỗ trợ sửa đổi bằng `removeIf()`.

Collection không thể sửa đổi có thể ném `UnsupportedOperationException`. Nếu predicate tự sửa cùng collection trong khi `removeIf()` đang thực thi, vẫn có thể tạo ra hành vi không hợp lệ hoặc lỗi; predicate nên chỉ kiểm tra phần tử và trả về kết quả.

## 6. Các cách khác khi làm việc với List

Với danh sách, có thể chọn cách duyệt phù hợp với thao tác cần làm.

### Dùng ListIterator

`ListIterator<E>` hỗ trợ duyệt hai chiều và có thể xóa phần tử vừa nhận:

~~~java
List<String> tasks = new ArrayList<>(
    Arrays.asList("Mới", "Đã xong", "Đang làm", "Đã xong")
);

ListIterator<String> iterator = tasks.listIterator();

while (iterator.hasNext()) {
    String task = iterator.next();

    if (task.equals("Đã xong")) {
        iterator.remove();
    }
}
~~~

Dùng `ListIterator` khi thuật toán cần `next()`, `previous()`, `add()`, `set()` hoặc `remove()` theo vị trí cursor. Các thao tác sửa cần tuân thủ hợp đồng trạng thái của `ListIterator`.

### Duyệt chỉ số từ cuối về đầu

Nếu cần xóa bằng phương thức của chính List, có thể duyệt theo chỉ số giảm dần. Việc xóa phần tử ở cuối không làm thay đổi chỉ số của những phần tử chưa xử lý ở phía trước:

~~~java
List<Integer> values = new ArrayList<>(
    Arrays.asList(10, 11, 12, 13, 14, 15)
);

for (int index = values.size() - 1; index >= 0; index--) {
    if (values.get(index) % 2 == 0) {
        values.remove(index);
    }
}

System.out.println(values); // [11, 13, 15]
~~~

Cách này chỉ áp dụng cho danh sách có truy cập theo chỉ số. Với `LinkedList`, gọi `get(index)` và `remove(index)` lặp lại có thể tốn nhiều thời gian vì phải đi qua các nút. Trong trường hợp đó, iterator thường phù hợp hơn.

### Tạo bản sao rồi xóa trên bản gốc

Nếu cần duyệt một danh sách các phần tử đã chọn trước khi xóa khỏi collection gốc, có thể tạo bản sao:

~~~java
List<String> original = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

List<String> toRemove = new ArrayList<>();

for (String name : original) {
    if (name.startsWith("B")) {
        toRemove.add(name);
    }
}

original.removeAll(toRemove);
~~~

Cách này tách giai đoạn xác định phần tử và giai đoạn cập nhật collection. Đổi lại, cần bộ nhớ bổ sung cho danh sách tạm. Nếu các phần tử có thể trùng lặp hoặc bằng nhau theo `equals()`, hãy xác định rõ việc xóa theo giá trị có phù hợp hay cần định danh phần tử theo cách khác.

## 7. Collection không thể sửa đổi và iterator chỉ đọc

Một iterator có thể duyệt dữ liệu nhưng không nhất thiết hỗ trợ xóa. Ví dụ:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> fixedView = Collections.unmodifiableList(
    Arrays.asList("An", "Bình", "Chi")
);

Iterator<String> iterator = fixedView.iterator();

System.out.println(iterator.next()); // An
iterator.remove(); // UnsupportedOperationException
~~~

`Collections.unmodifiableList()` tạo view chặn thao tác sửa qua view. Việc gọi `remove()` trên iterator của view cũng bị từ chối. Điều này khác với `IllegalStateException`: ngoại lệ thứ nhất thể hiện iterator không hỗ trợ thao tác, còn ngoại lệ thứ hai thể hiện gọi sai thời điểm.

Nếu API chỉ yêu cầu đọc, hãy công bố rõ iterator là chỉ đọc. Nếu cần xóa, hãy cung cấp collection có thể sửa đổi hoặc một phương thức nghiệp vụ chuyên biệt để thực hiện việc cập nhật.

## 8. Nhiều thread, snapshot và collection đồng thời

Fail-fast không thay thế đồng bộ hóa. Khi nhiều thread cùng truy cập collection, cần xác định rõ dữ liệu mà mỗi lượt duyệt được phép nhìn thấy và cách phối hợp giữa đọc với ghi.

Một số lựa chọn:

| Chiến lược | Hành vi khi collection thay đổi | Lưu ý |
|---|---|---|
| Đồng bộ hóa cùng một khóa | Duyệt và sửa được tuần tự hóa nếu mọi bên cùng dùng khóa | Phải giữ khóa trong toàn bộ lượt duyệt và thao tác liên quan. |
| Snapshot | Iterator đọc bản sao tại một thời điểm | Tốn thêm bộ nhớ và thời gian sao chép. |
| Collection đồng thời | Hành vi iterator theo hợp đồng riêng của collection | Có thể là weakly consistent hoặc snapshot; không nên giả định fail-fast. |
| Copy-on-write | Iterator đọc mảng snapshot được chụp khi tạo | Phù hợp khi đọc nhiều, ghi ít; iterator thường không hỗ trợ remove. |

Ví dụ với `Collections.synchronizedList()`, cần đồng bộ hóa trên chính wrapper trong suốt quá trình duyệt:

~~~java
List<String> names = Collections.synchronizedList(
    new ArrayList<>(Arrays.asList("An", "Bình", "Chi"))
);

synchronized (names) {
    Iterator<String> iterator = names.iterator();

    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
~~~

Mọi đoạn mã khác muốn sửa danh sách cũng phải sử dụng cùng khóa `names`. Nếu một thread sửa mà không đồng bộ hóa trên cùng đối tượng, việc duyệt vẫn có thể gặp vấn đề.

Với `CopyOnWriteArrayList`, iterator duyệt snapshot của mảng tại thời điểm iterator được tạo. Thay đổi về sau không xuất hiện trong lượt duyệt đang chạy; iterator không hỗ trợ `remove()`. Đây là lựa chọn hữu ích khi đọc rất thường xuyên và cập nhật hiếm, nhưng chi phí sao chép mảng khi ghi có thể cao.

Không nên chọn collection đồng thời chỉ để né `ConcurrentModificationException`. Hãy đọc hợp đồng iterator của loại collection cụ thể: weakly consistent, snapshot hay một chính sách khác.

## 9. Thay đổi giá trị và thay đổi cấu trúc

Không phải mọi cập nhật đều là structural modification. Thêm hoặc xóa phần tử thường làm thay đổi cấu trúc collection. Thay thế giá trị tại một vị trí mà không thay đổi số lượng phần tử hoặc liên kết có thể không được xem là thay đổi cấu trúc.

Ví dụ với List:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("Bình")) {
        iterator.set("Bảo");
    }
}
~~~

`ListIterator.set()` thay thế phần tử vừa được trả về theo hợp đồng của iterator. Dùng nó khi muốn cập nhật phần tử hiện tại trong lúc duyệt.

Cần tránh sửa trực tiếp các trường tham gia `equals()`, `hashCode()` hoặc thứ tự so sánh của phần tử đang nằm trong Set hoặc Map. Việc thay đổi các trường đó có thể làm phần tử không còn nằm đúng bucket hoặc vị trí sắp xếp, khiến tìm kiếm và xóa trở nên không đáng tin cậy.

## 10. Kiểm thử rủi ro sửa collection trong lúc duyệt

Kiểm thử nên xác nhận cách xóa đúng và những hợp đồng liên quan. Không nên dựa vào việc một iterator fail-fast luôn ném ngoại lệ ở một thời điểm cụ thể, vì cơ chế này chỉ best-effort. Thay vào đó, kiểm thử hành vi được hỗ trợ như xóa qua iterator hoặc `removeIf()`.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

import org.junit.jupiter.api.Test;

class CollectionMutationTest {
    @Test
    void iteratorRemoveDeletesCurrentElementAndContinues() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4)
        );
        Iterator<Integer> iterator = values.iterator();

        while (iterator.hasNext()) {
            if (iterator.next() % 2 == 0) {
                iterator.remove();
            }
        }

        assertEquals(Arrays.asList(1, 3), values);
    }

    @Test
    void removeIfDeletesEveryMatchingElement() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4, 5, 6)
        );

        values.removeIf(value -> value > 3);

        assertEquals(Arrays.asList(1, 2, 3), values);
    }

    @Test
    void listIteratorCanRemoveAfterPrevious() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }

    @Test
    void iteratorRemoveRequiresSuccessfulNext() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void unmodifiableCollectionRejectsIteratorRemove() {
        List<Integer> values = java.util.Collections.unmodifiableList(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        iterator.next();

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

Các kiểm thử này xác nhận:

- Xóa phần tử hiện tại qua iterator không làm bỏ sót phần tử kế tiếp.
- `removeIf()` loại bỏ đúng mọi phần tử thỏa predicate.
- `ListIterator.remove()` hoạt động sau khi duyệt ngược.
- Gọi `remove()` trước `next()` ném `IllegalStateException`.
- Iterator của collection không thể sửa đổi từ chối thao tác xóa bằng `UnsupportedOperationException`.

Nếu kiểm thử fail-fast của một implementation cụ thể, hãy kiểm tra theo hợp đồng của implementation đó và tránh dùng ngoại lệ làm cơ chế điều phối. Với mã ứng dụng, ưu tiên kiểm thử kết quả dữ liệu và cách sửa được hỗ trợ.

## 11. Quy tắc lựa chọn nhanh

Trước khi sửa collection trong lúc duyệt, hãy tự hỏi:

1. Vòng lặp hiện tại có đang dùng iterator, kể cả iterator ẩn trong for-each không?
2. Có thể dùng `Iterator.remove()` để xóa phần tử vừa nhận không?
3. Nếu điều kiện chỉ là predicate, `removeIf()` có thể thể hiện ý định rõ hơn không?
4. Nếu cần duyệt ngược hoặc sửa theo vị trí, có nên dùng `ListIterator` không?
5. Collection có thể sửa đổi không, hay iterator chỉ cung cấp quyền đọc?
6. Nếu nhiều thread cùng truy cập, snapshot hoặc đồng bộ hóa có phù hợp với yêu cầu nhất quán không?
7. Kiểm thử có xác nhận trạng thái sau khi xóa và các ngoại lệ hợp đồng không?

Gọi trực tiếp `collection.remove()` trong khi iterator vẫn hoạt động làm hai thành phần cùng thay đổi một cấu trúc nhưng chỉ một bên biết trạng thái mới. Dùng thao tác sửa qua iterator hoặc API được thiết kế cho việc lọc giúp lượt duyệt giữ đúng hợp đồng. Khi cần truy cập đồng thời, hãy chọn chính sách đồng bộ hóa hoặc snapshot phù hợp thay vì dựa vào fail-fast.

