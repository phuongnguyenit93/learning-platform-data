# Phân biệt fail-fast, ảnh chụp và nhất quán yếu theo hợp đồng thư viện

## Mục tiêu

Sau bài học này, bạn có thể:

- Phân biệt ba chính sách iterator: fail-fast, snapshot và weakly consistent.
- Giải thích cách mỗi chính sách phản ứng khi collection thay đổi trong lúc duyệt.
- Nhận diện các triển khai Java tiêu biểu và đọc đúng hợp đồng iterator của chúng.
- Chọn collection phù hợp khi cần phát hiện lỗi sửa đổi, duyệt một ảnh chụp ổn định hoặc quan sát dữ liệu đang được cập nhật đồng thời.
- Viết kiểm thử dựa trên bảo đảm công khai của từng triển khai.

## Một lượt duyệt có thể nhìn thấy dữ liệu thay đổi ra sao?

Giả sử ứng dụng quản lý danh sách công việc. Một luồng đang duyệt các công việc để hiển thị; trong lúc đó, luồng khác thêm một công việc mới hoặc xóa một công việc cũ. Iterator có thể phản ứng theo ba cách:

1. **Fail-fast:** phát hiện một số thay đổi cấu trúc ngoài iterator và có thể ném `ConcurrentModificationException`.
2. **Snapshot:** tiếp tục duyệt trạng thái collection đã chụp khi iterator được tạo; thay đổi sau đó không xuất hiện trong lượt duyệt hiện tại.
3. **Weakly consistent:** tiếp tục duyệt collection đang được cập nhật; iterator không fail-fast chỉ vì cập nhật đồng thời và có thể phản ánh một số thay đổi theo hợp đồng cụ thể.

Không thể xác định chính sách chỉ từ kiểu `Iterable<E>` hoặc `Iterator<E>`. Phải xem tài liệu của collection và iterator cụ thể.

## So sánh ba chính sách

| Chính sách | Hành vi khi collection thay đổi | Dữ liệu iterator quan sát | Ví dụ tiêu biểu |
|---|---|---|---|
| Fail-fast | Có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc ngoài iterator. | Collection đang quản lý dữ liệu; lượt duyệt có thể bị dừng khi phát hiện sai khác. | `ArrayList`, `HashMap`, `HashSet`. |
| Snapshot | Không bị ảnh hưởng bởi thay đổi cấu trúc sau khi iterator được tạo. | Ảnh chụp tại thời điểm tạo iterator. | `CopyOnWriteArrayList`, `CopyOnWriteArraySet`. |
| Weakly consistent | Cho phép duyệt trong lúc collection tiếp tục cập nhật; không ném `ConcurrentModificationException` chỉ vì cập nhật đồng thời. | Có thể phản ánh một số thay đổi; không phải ảnh chụp cố định. | `ConcurrentHashMap`, `ConcurrentLinkedQueue`, `ConcurrentSkipListMap`. |

Ba chính sách phục vụ các nhu cầu khác nhau. Fail-fast hỗ trợ phát hiện lỗi lập trình; snapshot ưu tiên lượt đọc ổn định; weakly consistent cho phép quan sát collection đồng thời với cập nhật.

## Fail-fast: phát hiện thay đổi cấu trúc ngoài iterator

Nhiều collection thông thường của Java, chẳng hạn `ArrayList`, `HashMap` và `HashSet`, cung cấp iterator fail-fast. Nếu collection bị thay đổi cấu trúc ngoài iterator trong lúc duyệt, iterator có thể phát hiện sai khác và ném `ConcurrentModificationException`.

Một cách triển khai phổ biến dùng hai bộ đếm:

- `modCount` thuộc collection, tăng khi collection thực hiện thay đổi cấu trúc theo quy tắc của triển khai.
- `expectedModCount` thuộc iterator, ghi nhận giá trị `modCount` khi iterator được tạo hoặc sau khi iterator tự thực hiện một thao tác sửa đổi được hỗ trợ.

Khi iterator cần kiểm tra phiên bản, nó so sánh hai giá trị. Nếu chúng khác nhau, iterator có thể báo lỗi.

~~~text
Tạo iterator:
    collection.modCount = 4
    iterator.expectedModCount = 4

Mã bên ngoài thêm phần tử:
    collection.modCount = 5
    iterator.expectedModCount = 4

Iterator kiểm tra:
    4 != 5
    -> ConcurrentModificationException
~~~

Đây là mô hình giải thích thường gặp, không phải API công khai. Không phải mọi collection đều có trường tên `modCount` hoặc dùng cùng một thuật toán.

### Ví dụ với ArrayList

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

System.out.println(iterator.next()); // An

names.add("Dung"); // Thay đổi cấu trúc ngoài iterator

System.out.println(iterator.next()); // Có thể ném ConcurrentModificationException
~~~

Iterator được tạo trước khi phần tử Dung được thêm. Với triển khai fail-fast như `ArrayList`, lần thao tác tiếp theo có thể phát hiện thay đổi và ném ngoại lệ.

Không nên dựa vào một dòng lệnh cố định sẽ ném ngoại lệ trong mọi collection. Vị trí kiểm tra phụ thuộc triển khai và phương thức được gọi. Một iterator có thể kiểm tra phiên bản trong `next()` nhưng không kiểm tra trong `hasNext()`.

### Sửa collection bằng chính iterator

Fail-fast không có nghĩa iterator không bao giờ được phép sửa collection. Nếu iterator hỗ trợ `remove()`, nó có thể xóa phần tử vừa trả về và tự cập nhật trạng thái của mình.

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "Binh", "Chi", "Dung")
);

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("Binh")) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Chi, Dung]
~~~

Iterator biết chính xác thay đổi do nó thực hiện, nên triển khai có thể cập nhật phiên bản kỳ vọng và vị trí duyệt. Các iterator khác trên cùng collection không tự động được đồng bộ; chúng có thể phát hiện phiên bản đã thay đổi.

Nếu gọi trực tiếp `names.remove(name)` trong vòng lặp đang dùng iterator, đó là thay đổi bên ngoài iterator và có thể kích hoạt fail-fast.

### Fail-fast không phải cơ chế đồng bộ

Fail-fast giúp phát hiện một số lỗi sử dụng collection. Nó không làm collection an toàn cho đa luồng, không khóa dữ liệu và không bảo đảm mọi thay đổi đồng thời đều được phát hiện.

Java mô tả fail-fast là best-effort (nỗ lực tốt nhất). Vì vậy:

- Một luồng duy nhất cũng có thể gây `ConcurrentModificationException` nếu sửa collection trực tiếp khi iterator đang hoạt động.
- Nhiều luồng có thể sửa collection mà không phải mọi sửa đổi đều được phát hiện.
- Không dùng `ConcurrentModificationException` để điều phối luồng hoặc làm cơ chế khôi phục.
- Không dựa vào việc ngoại lệ chắc chắn xảy ra sau một thay đổi cụ thể trong mọi triển khai.

Nếu cần đồng bộ hóa, hãy dùng khóa hoặc collection đồng thời có hợp đồng phù hợp.

## Snapshot: duyệt ảnh chụp tại thời điểm tạo iterator

Iterator snapshot duyệt một phiên bản dữ liệu được chụp khi iterator được tạo. Thay đổi cấu trúc collection sau thời điểm đó không làm thay đổi lượt duyệt hiện tại.

`CopyOnWriteArrayList` là ví dụ điển hình. Khi có thao tác ghi, triển khai tạo một mảng mới chứa trạng thái cập nhật. Iterator đã được tạo tiếp tục tham chiếu tới mảng cũ.

~~~text
Khi tạo iterator:
    Mảng A: [An, Binh]
    iteratorOld -> Mảng A

Thêm Chi:
    Mảng B: [An, Binh, Chi]
    collection -> Mảng B
    iteratorOld -> vẫn tham chiếu Mảng A

Tạo iterator mới:
    iteratorNew -> Mảng B
~~~

### Ví dụ với CopyOnWriteArrayList

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>(List.of("An", "Binh"));

Iterator<String> oldIterator = names.iterator();

names.add("Chi");

List<String> oldView = new ArrayList<>();
oldIterator.forEachRemaining(oldView::add);

Iterator<String> newIterator = names.iterator();

List<String> newView = new ArrayList<>();
newIterator.forEachRemaining(newView::add);

System.out.println(oldView); // [An, Binh]
System.out.println(newView); // [An, Binh, Chi]
~~~

Iterator cũ tiếp tục đọc ảnh chụp ban đầu. Iterator mới được tạo sau thao tác thêm nên nhìn thấy danh sách mới.

Snapshot có các đặc điểm:

- Lượt duyệt không bị ảnh hưởng bởi thay đổi cấu trúc sau khi iterator được tạo.
- Iterator không ném `ConcurrentModificationException` chỉ vì collection được cập nhật sau đó.
- Iterator của `CopyOnWriteArrayList` không hỗ trợ `remove()`, `set()` hoặc `add()`.
- Tạo bản sao khi ghi làm thao tác cập nhật tốn chi phí bộ nhớ và thời gian.

### Snapshot là bản sao nông

Ảnh chụp của `CopyOnWriteArrayList` là ảnh chụp mảng chứa các tham chiếu phần tử, không phải bản sao sâu của toàn bộ đối tượng.

~~~java
final class Task {
    private String state;

    Task(String state) {
        this.state = state;
    }

    String state() {
        return state;
    }

    void setState(String state) {
        this.state = state;
    }
}

Task task = new Task("OPEN");
CopyOnWriteArrayList<Task> tasks =
    new CopyOnWriteArrayList<>(List.of(task));

Iterator<Task> iterator = tasks.iterator();

task.setState("DONE");

System.out.println(iterator.next().state()); // DONE
~~~

Iterator snapshot vẫn giữ tham chiếu tới chính đối tượng Task. Vì đối tượng đó bị thay đổi, iterator có thể đọc trạng thái mới của Task dù cấu trúc danh sách đã được chụp trước đó.

Do đó, snapshot của collection không đồng nghĩa snapshot sâu của toàn bộ trạng thái ứng dụng. Nếu cần dữ liệu bất biến tại một thời điểm, hãy dùng phần tử bất biến hoặc tạo bản sao giá trị phù hợp.

### Khi nào nên chọn snapshot?

Snapshot phù hợp khi:

- Có rất nhiều lượt đọc và ít thao tác ghi.
- Người đọc cần duyệt ổn định mà không giữ khóa trong toàn bộ lượt duyệt.
- Chi phí sao chép khi cập nhật có thể chấp nhận được.
- Lượt duyệt không cần xóa hoặc thay thế phần tử qua iterator.

Ví dụ là danh sách cấu hình được đọc thường xuyên nhưng ít thay đổi, danh sách listener, hoặc danh sách người nhận thông báo.

Không nên chọn copy-on-write cho collection lớn bị cập nhật liên tục, vì mỗi lần ghi có thể phải sao chép toàn bộ mảng.

## Weakly consistent: duyệt trong khi collection tiếp tục thay đổi

Iterator weakly consistent cho phép duyệt một collection đồng thời với cập nhật. Nó không ném `ConcurrentModificationException` chỉ vì collection thay đổi. Tuy nhiên, lượt duyệt không đại diện cho một snapshot cố định.

Tùy hợp đồng của triển khai, iterator có thể phản ánh một số cập nhật xảy ra sau khi nó được tạo. Mã khách không được giả định mọi phần tử mới chắc chắn xuất hiện trong lượt duyệt hiện tại, hoặc mọi phần tử bị xóa sẽ biến mất ngay lập tức.

Các collection đồng thời tiêu biểu có iterator weakly consistent gồm:

- `ConcurrentHashMap` và các view `keySet()`, `values()`, `entrySet()`.
- `ConcurrentLinkedQueue` và `ConcurrentLinkedDeque`.
- `ConcurrentSkipListMap` và `ConcurrentSkipListSet`.
- `LinkedBlockingQueue` và một số triển khai `BlockingQueue` khác.

### Ví dụ với ConcurrentHashMap

~~~java
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> scores =
    new ConcurrentHashMap<>();

scores.put("An", 8);
scores.put("Binh", 9);

Iterator<Map.Entry<String, Integer>> iterator =
    scores.entrySet().iterator();

scores.put("Chi", 10);

while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

Iterator của `ConcurrentHashMap` được thiết kế để hoạt động trong khi map có thể được cập nhật. Nó không ném `ConcurrentModificationException` chỉ vì map thay đổi.

Lượt duyệt có thể phản ánh một số cập nhật, nhưng không phải ảnh chụp nguyên tử của toàn bộ map. Nếu ứng dụng cần tổng hợp chính xác toàn bộ map tại một thời điểm, weakly consistent iterator không đáp ứng yêu cầu đó.

### Ví dụ với ConcurrentLinkedQueue

~~~java
import java.util.Iterator;
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentLinkedQueue<String> events =
    new ConcurrentLinkedQueue<>();

events.offer("Created");
events.offer("Validated");

Iterator<String> iterator = events.iterator();

events.offer("Published");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Iterator được phép tiếp tục trong khi queue nhận thêm phần tử. Theo hợp đồng của triển khai, lượt duyệt có thể hoặc không phản ánh phần tử mới thêm. Mã khách không được dựa vào việc Published nhất thiết xuất hiện trong lượt duyệt đã bắt đầu.

Nếu mục tiêu là tiêu thụ sự kiện để xử lý, hãy cân nhắc dùng `poll()` hoặc thao tác lấy phù hợp. Iterator dùng để quan sát một lượt duyệt, không thay thế giao thức tiêu thụ phần tử của queue.

### Weakly consistent không phải eventual snapshot

Không nên diễn giải weakly consistent là "iterator sẽ tự động thấy mọi thay đổi trước khi kết thúc". Nó cũng không hứa lượt duyệt cuối cùng tương đương ảnh chụp chính xác tại thời điểm bắt đầu hoặc kết thúc.

Hợp đồng cụ thể quyết định:

- Những phần tử nào được bảo đảm xuất hiện.
- Phần tử thêm sau thời điểm tạo iterator có thể xuất hiện hay không.
- Phần tử bị xóa trong lúc duyệt có thể vẫn được trả về hay không.
- Thứ tự duyệt có được bảo đảm hay không.
- Iterator có hỗ trợ thao tác xóa hoặc sửa phần tử hay không.

Hãy đọc tài liệu của collection cụ thể thay vì suy luận tất cả thuộc tính này chỉ từ cụm từ weakly consistent.

## Chọn chính sách theo nhu cầu ứng dụng

| Nhu cầu | Chính sách thường phù hợp | Lý do |
|---|---|---|
| Phát hiện sớm lỗi sửa collection trong lúc duyệt | Fail-fast | Có thể cảnh báo khi phát hiện thay đổi cấu trúc ngoài iterator. |
| Đọc danh sách ổn định trong khi writer tiếp tục cập nhật | Snapshot | Iterator giữ phiên bản đã chụp tại thời điểm tạo. |
| Duyệt map hoặc queue đang được nhiều luồng cập nhật | Weakly consistent | Cho phép quan sát trong khi cập nhật mà không fail-fast chỉ vì thay đổi. |
| Xử lý chính xác một tập dữ liệu tại một thời điểm | Snapshot hoặc bản sao được tạo dưới khóa | Cần một trạng thái nhất quán rõ ràng. |
| Lấy và xử lý từng công việc từ hàng đợi đồng thời | `poll()` hoặc `take()` | Iterator không có nghĩa vụ lấy phần tử khỏi queue. |
| Nhiều lượt đọc, rất ít lần ghi | Snapshot copy-on-write | Chi phí ghi có thể chấp nhận để lượt đọc ổn định. |

Không có chính sách nào luôn tốt nhất. Chọn sai có thể làm ứng dụng đọc dữ liệu thiếu nhất quán, tốn nhiều bộ nhớ hoặc đưa ra giả định sai về phần tử sẽ xuất hiện.

## Đồng bộ hóa toàn bộ lượt duyệt khi cần một trạng thái ổn định

Một collection fail-fast như `ArrayList` không tự trở thành thread-safe chỉ vì iterator có kiểm tra phiên bản. Nếu nhiều luồng cùng truy cập danh sách, có thể dùng khóa chung để bảo vệ cả thao tác sửa đổi và lượt duyệt.

Với wrapper `Collections.synchronizedList`, mã khách phải đồng bộ trên chính danh sách wrapper trong khi duyệt:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> names = Collections.synchronizedList(
    new ArrayList<>(List.of("An", "Binh", "Chi"))
);

synchronized (names) {
    Iterator<String> iterator = names.iterator();

    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
~~~

Khối synchronized giữ khóa trong toàn bộ lượt duyệt. Mọi mã sửa danh sách cũng phải dùng cùng khóa wrapper. Nếu một tham chiếu khác sửa trực tiếp danh sách nền mà không dùng khóa này, cơ chế bảo vệ bị phá vỡ.

Cách này tạo loại trừ tương hỗ: luồng khác cần cùng khóa sẽ chờ đến khi lượt duyệt hoàn tất. Nó phù hợp khi cần quan sát trạng thái ổn định, nhưng lượt duyệt dài làm tăng thời gian chờ của writer.

Nếu không muốn giữ khóa lâu, hãy tạo bản sao trong vùng đồng bộ rồi duyệt bản sao bên ngoài khóa:

~~~java
List<String> snapshot;

synchronized (names) {
    snapshot = new ArrayList<>(names);
}

for (String name : snapshot) {
    System.out.println(name);
}
~~~

Việc tạo bản sao được bảo vệ bởi cùng khóa. Sau khi bản sao được tạo, writer có thể tiếp tục sửa danh sách gốc trong khi mã khách duyệt bản sao. Đây là snapshot do ứng dụng chủ động tạo.

## Collection an toàn không làm phần tử mutable tự an toàn

Một collection đồng thời có thể bảo vệ thao tác trên cấu trúc của nó, nhưng điều đó không tự động làm mọi đối tượng được lưu bên trong trở nên thread-safe.

Ví dụ, `ConcurrentHashMap<String, Task>` hỗ trợ thao tác map đồng thời. Tuy nhiên, nếu nhiều luồng cùng lấy một đối tượng Task và sửa trường mutable của nó, ứng dụng vẫn cần đồng bộ hoặc dùng đối tượng bất biến phù hợp.

Hãy tách hai câu hỏi:

1. Collection có bảo vệ việc thêm, xóa, tìm hoặc duyệt các phần tử không?
2. Các đối tượng mà collection tham chiếu có thể được nhiều luồng sửa an toàn không?

Iterator weakly consistent mô tả cách duyệt collection. Nó không phải hợp đồng đồng bộ cho mọi trường dữ liệu của phần tử.

## Kiểm thử theo từng chính sách

Kiểm thử cần xác nhận những gì hợp đồng công khai bảo đảm. Không viết một bài kiểm thử chung yêu cầu mọi collection đều ném ngoại lệ hoặc đều nhìn thấy cập nhật mới.

### Fail-fast với ArrayList

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class FailFastIteratorTest {

    @Test
    void arrayListIteratorDetectsExternalStructuralChange() {
        List<String> names = new ArrayList<>(List.of("An", "Binh"));
        Iterator<String> iterator = names.iterator();

        names.add("Chi");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void iteratorRemoveAllowsTheSameIteratorToContinue() {
        List<String> names =
            new ArrayList<>(List.of("An", "Binh", "Chi"));
        Iterator<String> iterator = names.iterator();

        assertEquals("An", iterator.next());
        iterator.remove();

        assertEquals("Binh", iterator.next());
        assertEquals(List.of("Binh", "Chi"), names);
    }
}
~~~

Kiểm thử đầu xác nhận hành vi fail-fast của triển khai `ArrayList` đang dùng. Đây là kiểm thử theo triển khai cụ thể; không dùng nó để kết luận mọi iterator đều phải ném ngoại lệ ở cùng thao tác.

### Snapshot với CopyOnWriteArrayList

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;

class SnapshotIteratorTest {

    @Test
    void existingIteratorKeepsItsSnapshot() {
        CopyOnWriteArrayList<String> names =
            new CopyOnWriteArrayList<>(List.of("An", "Binh"));

        Iterator<String> oldIterator = names.iterator();

        names.add("Chi");

        List<String> oldView = new ArrayList<>();
        oldIterator.forEachRemaining(oldView::add);

        assertEquals(List.of("An", "Binh"), oldView);
        assertEquals(List.of("An", "Binh", "Chi"), names);
    }

    @Test
    void newIteratorSeesTheUpdatedArray() {
        CopyOnWriteArrayList<String> names =
            new CopyOnWriteArrayList<>(List.of("An", "Binh"));

        Iterator<String> oldIterator = names.iterator();
        names.add("Chi");

        List<String> newView = new ArrayList<>();
        names.iterator().forEachRemaining(newView::add);

        assertEquals(List.of("An", "Binh", "Chi"), newView);
        assertTrue(oldIterator.hasNext());
    }
}
~~~

Kiểm thử xác nhận iterator cũ giữ snapshot ban đầu và iterator mới thấy mảng mới. Không mong iterator cũ nhận phần tử thêm sau khi nó được tạo.

### Weakly consistent với ConcurrentLinkedQueue

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.junit.jupiter.api.Test;

class WeaklyConsistentIteratorTest {

    @Test
    void iteratorCanContinueAfterQueueUpdate() {
        ConcurrentLinkedQueue<String> events =
            new ConcurrentLinkedQueue<>();

        events.offer("Created");
        events.offer("Validated");

        Iterator<String> iterator = events.iterator();

        events.offer("Published");

        List<String> seen = new ArrayList<>();
        assertDoesNotThrow(() -> iterator.forEachRemaining(seen::add));

        assertTrue(seen.contains("Created"));
        assertTrue(seen.contains("Validated"));

        // Không khẳng định Published phải xuất hiện trong iterator cũ.
        assertTrue(events.contains("Published"));
    }
}
~~~

Kiểm thử không yêu cầu iterator cũ phải thấy `Published`, vì việc phản ánh cập nhật sau khi tạo iterator không phải snapshot guarantee. Mục tiêu là xác nhận iterator tiếp tục được khi queue được cập nhật và không fail-fast chỉ vì thao tác thêm đó.

Trong kiểm thử đa luồng thực tế, dùng `CountDownLatch`, `CyclicBarrier` hoặc công cụ đồng bộ tương tự để điều khiển thời điểm giữa reader và writer. Tránh dùng `Thread.sleep()` để đoán thời điểm luồng khác đã sửa dữ liệu. Chỉ khẳng định các thuộc tính mà hợp đồng collection bảo đảm; không ép một kết quả duyệt duy nhất khi chính sách cho phép nhiều kết quả.

## Quy trình chọn và sử dụng iterator khi có cập nhật

Trước khi dùng iterator trong luồng xử lý có thể có cập nhật đồng thời, hãy trả lời:

1. Collection cụ thể là gì? Đừng chỉ dừng ở kiểu khai báo `List`, `Set` hoặc `Map`.
2. Iterator fail-fast, snapshot hay weakly consistent theo tài liệu của triển khai?
3. Ứng dụng cần phát hiện lỗi, cần ảnh chụp ổn định hay cần tiếp tục quan sát trong lúc cập nhật?
4. Thay đổi xảy ra trước khi iterator được tạo hay sau khi lượt duyệt bắt đầu?
5. Có thể dùng thao tác sửa qua iterator, hoặc cần thao tác tiêu thụ như `poll()` hay `take()`?
6. Nếu cần snapshot, snapshot có phải được tạo dưới cùng khóa với writer không?
7. Các phần tử bên trong có mutable và được chia sẻ giữa nhiều luồng không?
8. Kiểm thử đang xác nhận hợp đồng công khai hay phụ thuộc vào chi tiết triển khai?

Fail-fast phù hợp để phát hiện một số thay đổi cấu trúc ngoài iterator trong collection thông thường. Snapshot phù hợp khi lượt đọc cần ổn định trước các cập nhật cấu trúc sau thời điểm tạo iterator. Weakly consistent phù hợp khi collection đồng thời cần cho phép duyệt trong lúc cập nhật mà không hứa một ảnh chụp cố định.

Khi lựa chọn dựa trên hợp đồng thư viện cụ thể, mã khách sẽ biết chính xác điều gì có thể kỳ vọng từ một lượt duyệt và tránh nhầm lẫn giữa phát hiện lỗi, ảnh chụp dữ liệu và quan sát nhất quán yếu.

