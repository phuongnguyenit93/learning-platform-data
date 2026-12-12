# Trả iterator mới cho mỗi lần gọi iterator()

## Mục tiêu

Sau bài học này, bạn có thể:

- Phân biệt trách nhiệm của `Iterable<E>` và `Iterator<E>` trong Java.
- Giải thích vì sao một collection có thể duyệt lại nên tạo iterator mới cho mỗi lần gọi `iterator()`.
- Cài đặt trạng thái con trỏ riêng trong từng iterator thay vì lưu một con trỏ duyệt dùng chung trong collection.
- Dự đoán hành vi của nhiều vòng lặp enhanced for, kể cả khi chúng lồng nhau hoặc chạy xen kẽ.
- Chọn chính sách phù hợp khi dữ liệu thay đổi: iterator trực tiếp có fail-fast hoặc iterator snapshot.
- Kiểm thử việc tạo iterator mới, duyệt lại, trạng thái hết phần tử và thay đổi collection.

## Iterable và Iterator có hai trách nhiệm khác nhau

Trong Java, `Iterable<E>` đại diện cho một đối tượng có thể cung cấp một lượt duyệt. Giao diện này có phương thức:

~~~java
Iterator<E> iterator();
~~~

`Iterator<E>` đại diện cho một lượt duyệt cụ thể. Nó giữ trạng thái hiện tại và cung cấp các thao tác như `hasNext()` và `next()`.

Có thể phân biệt:

| Kiểu | Vai trò | Trạng thái thường giữ |
|---|---|---|
| `Iterable<E>` | Cung cấp khả năng bắt đầu một lượt duyệt. | Dữ liệu và cấu trúc lưu trữ của collection. |
| `Iterator<E>` | Thực hiện một lượt duyệt cụ thể. | Vị trí hiện tại, phần tử vừa trả về và trạng thái cần thiết khác. |

Một collection có thể được duyệt nhiều lần thường tạo một iterator mới mỗi khi mã khách gọi `iterator()`. Mỗi iterator bắt đầu từ vị trí đầu theo hợp đồng duyệt của collection và tiến độc lập với những iterator khác.

Ví dụ, một danh sách có ba phần tử A, B, C:

~~~text
Danh sách dùng chung:
[A] -> [B] -> [C]

Lượt duyệt thứ nhất:
iterator1: ^ A -> B -> C

Lượt duyệt thứ hai:
iterator2: ^ A -> B -> C
~~~

Hai iterator cùng đọc một collection nhưng giữ hai trạng thái riêng. Khi iterator1 lấy A và B, iterator2 vẫn có thể bắt đầu ở A.

## Vì sao mỗi lần iterator() cần một trạng thái mới?

Hãy hình dung một ứng dụng quản lý danh sách công việc. Một màn hình cần hiển thị toàn bộ công việc; một phép tính khác cần đếm công việc chưa hoàn thành; một thao tác khác cần tìm công việc ưu tiên cao.

Nếu tất cả thao tác dùng chung một con trỏ duyệt, việc một thao tác đọc dữ liệu sẽ làm thay đổi vị trí mà thao tác khác nhìn thấy. Một vòng lặp có thể khiến vòng lặp tiếp theo bỏ qua phần tử hoặc kết thúc ngay lập tức.

Ví dụ thiết kế sai:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class BadTaskList<E>
        implements Iterable<E>, Iterator<E> {

    private final List<E> items = new ArrayList<>();
    private int cursor;

    public void add(E item) {
        items.add(item);
    }

    @Override
    public Iterator<E> iterator() {
        return this;
    }

    @Override
    public boolean hasNext() {
        return cursor < items.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return items.get(cursor++);
    }
}
~~~

Ở đây, collection đồng thời là iterator. Phương thức `iterator()` trả lại chính đối tượng đang giữ `cursor`. Vì vậy, hai lời gọi `iterator()` không tạo hai lượt duyệt độc lập.

Giả sử danh sách có A, B, C:

~~~java
BadTaskList<String> tasks = new BadTaskList<>();
tasks.add("A");
tasks.add("B");
tasks.add("C");

for (String task : tasks) {
    System.out.println(task);
}

for (String task : tasks) {
    System.out.println(task);
}
~~~

Vòng lặp đầu tiêu thụ hết trạng thái dùng chung. Vòng lặp thứ hai nhận lại cùng iterator đã ở cuối nên không in ra phần tử nào. Nếu vòng lặp đầu chỉ đọc một phần, vòng lặp sau bắt đầu từ vị trí còn lại chứ không bắt đầu lại từ đầu.

Cách sửa là để collection chỉ quản lý dữ liệu, còn mỗi lần `iterator()` tạo một đối tượng iterator mới có con trỏ riêng.

## Cài đặt collection có iterator mới cho mỗi lần gọi

Ví dụ dưới đây tạo `TaskList<E>`. Danh sách giữ dữ liệu trong `ArrayList`; iterator là đối tượng riêng, giữ `cursor` và phiên bản cấu trúc mà nó quan sát.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class TaskList<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();
    private int modCount;

    public void add(E item) {
        items.add(item);
        modCount++;
    }

    public int size() {
        return items.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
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
                return cursor < items.size();
            }

            @Override
            public E next() {
                checkForComodification();

                if (cursor >= items.size()) {
                    throw new NoSuchElementException();
                }

                return items.get(cursor++);
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException(
                    "TaskList chỉ hỗ trợ duyệt"
                );
            }
        };
    }
}
~~~

Mỗi lần gọi `iterator()`, biểu thức `new Iterator<E>() { ... }` tạo một đối tượng mới. Các trường `cursor` và `expectedModCount` là trường của đối tượng iterator đó, nên không được chia sẻ với iterator được tạo ở lần gọi khác.

Collection vẫn sở hữu `items`. Iterator chỉ giữ vị trí đọc và dùng các phương thức cần thiết để lấy phần tử. Mã khách nhận kiểu `Iterator<E>`, không cần biết lớp iterator cụ thể.

### Dùng hai iterator xen kẽ

~~~java
TaskList<String> tasks = new TaskList<>();
tasks.add("A");
tasks.add("B");
tasks.add("C");

Iterator<String> first = tasks.iterator();
Iterator<String> second = tasks.iterator();

System.out.println(first.next());  // A
System.out.println(first.next());  // B
System.out.println(second.next()); // A
System.out.println(first.next());  // C
System.out.println(second.next()); // B
~~~

Kết quả cho thấy first và second tiến độc lập:

| Thao tác | first sắp trả về | second sắp trả về |
|---|---|---|
| Tạo cả hai iterator | A | A |
| first.next() trả A | B | A |
| first.next() trả B | C | A |
| second.next() trả A | C | B |
| first.next() trả C | Hết | B |
| second.next() trả B | Hết | C |

Nếu collection lưu `cursor` trực tiếp trong `TaskList`, bảng này không thể xảy ra: mọi lượt duyệt sẽ cùng thay đổi một vị trí.

## Enhanced for tạo iterator như thế nào?

Với một đối tượng triển khai `Iterable<E>`, vòng lặp enhanced for là cú pháp ngắn để duyệt các phần tử:

~~~java
for (String task : tasks) {
    System.out.println(task);
}
~~~

Về ý tưởng, trình biên dịch chuyển vòng lặp này thành thao tác lấy iterator, kiểm tra `hasNext()` và gọi `next()`:

~~~java
for (Iterator<String> iterator = tasks.iterator();
     iterator.hasNext(); ) {

    String task = iterator.next();
    System.out.println(task);
}
~~~

Đối với mỗi lần thực thi vòng lặp enhanced for, biểu thức nguồn được đánh giá và iterator được lấy một lần. Vì vậy, hai vòng lặp riêng biệt trên cùng một đối tượng Iterable sẽ gọi `iterator()` riêng biệt.

~~~java
for (String task : tasks) {
    display(task);
}

// Một lần gọi iterator() mới, bắt đầu một lượt duyệt mới.
for (String task : tasks) {
    audit(task);
}
~~~

Điều này cho phép mã khách viết lại vòng lặp mà không cần tự đặt lại con trỏ. Collection chịu trách nhiệm tạo iterator theo hợp đồng của nó.

### Vòng lặp lồng nhau

Một lợi ích rõ ràng của iterator độc lập là có thể lồng hai vòng lặp trên cùng một Iterable:

~~~java
TaskList<String> tasks = new TaskList<>();
tasks.add("A");
tasks.add("B");

for (String outer : tasks) {
    for (String inner : tasks) {
        System.out.println(outer + "-" + inner);
    }
}
~~~

Với iterator mới cho mỗi lần gọi `iterator()`, vòng lặp trong có lượt duyệt riêng và không làm thay đổi vị trí của vòng lặp ngoài. Kết quả gồm:

~~~text
A-A
A-B
B-A
B-B
~~~

Nếu cả hai vòng lặp dùng chung một iterator, vòng lặp trong sẽ tiêu thụ phần tử mà vòng lặp ngoài đang cần. Kết quả sẽ thiếu phần tử hoặc kết thúc sớm.

Không phải mọi đối tượng có kiểu Iterable đều bảo đảm có thể lồng vòng lặp theo cách này. Hợp đồng của một nguồn dữ liệu một lần (one-shot) có thể chỉ cho phép tiêu thụ một lượt. Với collection có thể duyệt lại, việc trả iterator mới với trạng thái độc lập là hành vi mong đợi và cần được kiểm thử.

## Tạo đối tượng iterator mới chưa đủ nếu trạng thái vẫn dùng chung

Một lỗi tinh vi là tạo một wrapper iterator mới nhưng tất cả wrapper cùng đọc một con trỏ được lưu trong collection hoặc cùng tiêu thụ một nguồn dữ liệu chỉ đọc được một lần.

Ví dụ sai về mặt thiết kế:

~~~java
public final class SharedCursorIterable<E> implements Iterable<E> {
    private final List<E> items;
    private int sharedCursor;

    public SharedCursorIterable(List<E> items) {
        this.items = items;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            @Override
            public boolean hasNext() {
                return sharedCursor < items.size();
            }

            @Override
            public E next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return items.get(sharedCursor++);
            }
        };
    }
}
~~~

Mỗi lời gọi `iterator()` tạo ra một object mới, nhưng tất cả object vẫn thay đổi `sharedCursor` của cùng collection. Do đó, chúng không có trạng thái độc lập.

Quy tắc cần nhớ: **đối tượng iterator mới phải sở hữu trạng thái duyệt riêng**. Không chỉ địa chỉ object khác nhau; vị trí và dữ liệu đệm dùng cho lượt duyệt cũng phải độc lập theo hợp đồng mà Iterable công bố.

Với một nguồn dữ liệu có thể đọc lại, iterator có thể giữ chỉ số riêng hoặc tham chiếu nút riêng. Với nguồn một lần như socket, stream đầu vào hoặc bộ sinh sự kiện, nhiều iterator có thể không thể đọc lại cùng dữ liệu. Trong trường hợp đó, cần công bố rõ tính chất một lần và tránh mô tả nguồn đó như một collection có thể lặp lại tùy ý.

## Chính sách dữ liệu thay đổi giữa các lượt duyệt

Hai iterator có trạng thái riêng không có nghĩa chúng luôn nhìn thấy cùng một phiên bản dữ liệu. Điều đó phụ thuộc chính sách của collection.

### Iterator trực tiếp có fail-fast

Ví dụ `TaskList` lưu `expectedModCount` khi iterator được tạo. Nếu collection thêm phần tử trong lúc iterator đang tồn tại, iterator có thể phát hiện khác biệt và ném `ConcurrentModificationException`.

~~~java
TaskList<String> tasks = new TaskList<>();
tasks.add("A");

Iterator<String> iterator = tasks.iterator();
tasks.add("B");

iterator.next(); // ConcurrentModificationException
~~~

Một iterator mới tạo sau khi thêm B sẽ bắt đầu từ đầu trên trạng thái mới của collection:

~~~java
Iterator<String> fresh = tasks.iterator();

System.out.println(fresh.next()); // A
System.out.println(fresh.next()); // B
~~~

Iterator cũ và mới có vị trí riêng, nhưng iterator cũ vẫn tuân theo chính sách fail-fast. Việc tạo iterator mới không làm sống lại iterator cũ hoặc tự đặt lại trạng thái của nó.

Fail-fast là cơ chế best-effort để phát hiện một số lỗi sửa đổi ngoài iterator. Nó không bảo đảm phát hiện mọi thay đổi đồng thời và không làm collection an toàn cho đa luồng.

### Snapshot iterator

Nếu muốn mỗi lượt duyệt nhìn thấy một ảnh chụp dữ liệu tại thời điểm iterator được tạo, collection có thể sao chép danh sách rồi trả iterator của bản sao:

~~~java
@Override
public Iterator<E> iterator() {
    List<E> snapshot = new ArrayList<>(items);
    return snapshot.iterator();
}
~~~

Mỗi lần gọi `iterator()` tạo một bản sao và một iterator riêng. Nếu collection thay đổi sau đó, iterator snapshot vẫn duyệt dữ liệu đã chụp.

Snapshot tốn thêm bộ nhớ và thời gian sao chép. Đây cũng là bản sao nông: nếu phần tử là đối tượng mutable, trạng thái bên trong đối tượng vẫn có thể được chia sẻ.

### So sánh các chính sách

| Chính sách | Dữ liệu mà iterator nhìn thấy | Hệ quả |
|---|---|---|
| Trực tiếp, fail-fast | Collection tại thời điểm duyệt, có kiểm tra thay đổi cấu trúc theo best-effort. | Không sao chép toàn bộ dữ liệu; có thể ném ConcurrentModificationException. |
| Snapshot | Bản sao tại thời điểm tạo iterator. | Lượt duyệt ổn định trước thay đổi cấu trúc sau đó, nhưng tốn chi phí sao chép. |
| Weakly consistent | Có thể quan sát một phần cập nhật đồng thời theo hợp đồng collection. | Không phải snapshot cố định; hành vi phụ thuộc loại collection. |

Hãy chọn chính sách dựa trên yêu cầu của ứng dụng và mô tả nó trong tài liệu API. Không nên giả định mọi iterator mới đều tự động là snapshot.

## Khi nào Iterable không thể duyệt lại?

`Iterable<E>` chỉ định nghĩa một cách để lấy iterator. Một đối tượng Iterable không nhất thiết phải là collection lưu trữ dữ liệu để có thể lặp lại vô hạn lần.

Ví dụ, một nguồn dữ liệu có thể tiêu thụ một lần:

- Bộ đọc từ socket hoặc luồng byte.
- Kết quả được phát sinh theo yêu cầu từ một dịch vụ bên ngoài.
- Bộ sinh sự kiện chỉ tiến về phía trước.
- Một adapter bao quanh iterator có sẵn và tiêu thụ chính iterator đó.

Trong các trường hợp này, tạo wrapper iterator mới không tạo ra dữ liệu mới. Nếu nguồn chỉ đọc được một lần, iterator tiếp theo có thể tiếp tục từ vị trí hiện tại hoặc báo lỗi tùy hợp đồng được thiết kế.

Vì vậy, khi thiết kế Iterable tùy chỉnh, hãy quyết định rõ:

1. **Có thể lặp lại (reusable):** mỗi lần iterator() bắt đầu một lượt độc lập theo thứ tự đã định nghĩa.
2. **Một lần (one-shot):** chỉ một lượt duyệt có ý nghĩa; các lần gọi tiếp theo bị giới hạn hoặc tiếp tục tiêu thụ cùng nguồn.
3. **Snapshot mỗi lần:** mỗi lần iterator() tạo ảnh chụp mới và duyệt độc lập trên ảnh chụp đó.

Đừng để mã khách phải đoán loại hành vi này. Hãy ghi rõ trong JavaDoc hoặc tài liệu API.

## Kiểm thử iterator mới và trạng thái độc lập

Kiểm thử nên xác nhận hành vi thay vì chỉ kiểm tra số lượng object được tạo. Một kiểm thử `assertNotSame` có thể cho biết hai iterator là hai object khác nhau, nhưng chưa chứng minh chúng có trạng thái duyệt độc lập. Cần xen kẽ các lần gọi `next()` và xác nhận từng iterator nhận đúng phần tử.

Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class TaskListTest {

    @Test
    void eachIteratorCallReturnsANewIterator() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");
        tasks.add("B");

        Iterator<String> first = tasks.iterator();
        Iterator<String> second = tasks.iterator();

        assertNotSame(first, second);
    }

    @Test
    void iteratorsAdvanceIndependently() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");
        tasks.add("B");
        tasks.add("C");

        Iterator<String> first = tasks.iterator();
        Iterator<String> second = tasks.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());
        assertEquals("A", second.next());
        assertEquals("C", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void enhancedForCanTraverseTheListAgain() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");
        tasks.add("B");

        StringBuilder firstPass = new StringBuilder();
        for (String item : tasks) {
            firstPass.append(item);
        }

        StringBuilder secondPass = new StringBuilder();
        for (String item : tasks) {
            secondPass.append(item);
        }

        assertEquals("AB", firstPass.toString());
        assertEquals("AB", secondPass.toString());
    }

    @Test
    void nestedEnhancedForUsesIndependentIterators() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");
        tasks.add("B");

        StringBuilder pairs = new StringBuilder();

        for (String outer : tasks) {
            for (String inner : tasks) {
                pairs.append(outer).append("-").append(inner).append(";");
            }
        }

        assertEquals("A-A;A-B;B-A;B-B;", pairs.toString());
    }

    @Test
    void emptyAndExhaustedIteratorsBehaveCorrectly() {
        TaskList<String> tasks = new TaskList<>();
        Iterator<String> iterator = tasks.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void externalStructuralChangeIsDetected() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");

        Iterator<String> iterator = tasks.iterator();
        tasks.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

Các kiểm thử này xác minh:

1. Mỗi lần gọi `iterator()` tạo object iterator mới.
2. Hai iterator tiến độc lập dù xen kẽ các lần `next()`.
3. Hai vòng lặp enhanced for riêng biệt đều bắt đầu một lượt mới.
4. Vòng lặp lồng nhau không tiêu thụ trạng thái của vòng ngoài.
5. Iterator rỗng và iterator đã hết tuân thủ hợp đồng.
6. Iterator fail-fast của ví dụ phát hiện thay đổi cấu trúc bên ngoài theo cơ chế best-effort.

Có thể bổ sung kiểm thử cho phần tử `null` nếu collection cho phép lưu null. Iterator phải trả null như một giá trị hợp lệ; trạng thái kết thúc được xác định bằng `hasNext()` và không được biểu diễn bằng giá trị null.

## Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| `iterator()` trả về `this` khi collection cũng là iterator | Mọi lượt duyệt chia sẻ cùng cursor. | Tách collection và iterator thành hai đối tượng. |
| Lưu cursor trong collection | Hai iterator ảnh hưởng vị trí của nhau. | Đưa cursor vào từng iterator. |
| Tạo iterator mới nhưng wrapper dùng sharedCursor | Object khác nhau nhưng trạng thái vẫn dùng chung. | Giữ trạng thái duyệt riêng cho mỗi lượt. |
| Reset cursor chung mỗi lần iterator() | Tạo iterator mới làm gián đoạn lượt duyệt đang chạy. | Không đặt lại trạng thái dùng chung; tạo cursor mới. |
| Giả định mọi Iterable đều lặp lại được | Nguồn một lần có thể bị tiêu thụ hoặc không thể đọc lại. | Công bố rõ reusable hay one-shot. |
| Cho rằng iterator mới luôn là snapshot | Thay đổi collection vẫn có thể ảnh hưởng hoặc làm iterator fail-fast. | Ghi rõ chính sách dữ liệu trực tiếp, snapshot hay weakly consistent. |

## Quy trình thiết kế iterator() cho collection

Khi triển khai `Iterable<E>`, hãy rà soát theo trình tự:

1. Xác định collection có thể duyệt lại hay là nguồn một lần.
2. Chọn thứ tự duyệt và chính sách khi dữ liệu thay đổi.
3. Tạo một đối tượng iterator mới trong mỗi lần `iterator()` nếu hợp đồng yêu cầu các lượt duyệt độc lập.
4. Đặt `cursor`, `nextNode`, bộ đệm và trạng thái liên quan trong iterator đó.
5. Giữ mảng, nút và kích thước trong collection; không đưa cấu trúc lưu trữ ra API.
6. Xác định iterator đọc trực tiếp, snapshot hay weakly consistent.
7. Kiểm thử hai iterator xen kẽ, hai vòng lặp liên tiếp và vòng lặp lồng nhau.
8. Kiểm thử collection rỗng, trạng thái hết phần tử và thay đổi cấu trúc.

Một Iterable có thể duyệt lại cung cấp một điểm bắt đầu mới cho mỗi lượt duyệt. Khi iterator giữ trạng thái riêng, enhanced for có thể được dùng nhiều lần hoặc lồng nhau mà các lượt duyệt không làm ảnh hưởng lẫn nhau. Đây là nền tảng để collection hỗ trợ mã khách đơn giản mà vẫn kiểm soát cấu trúc lưu trữ bên trong.

