# Tạo bản sao dưới cơ chế đồng bộ phù hợp trước khi duyệt

Khi nhiều luồng cùng đọc và cập nhật một collection, việc tạo iterator rồi duyệt trực tiếp có thể dẫn đến kết quả khó dự đoán. Một số collection fail-fast có thể ném ConcurrentModificationException khi cấu trúc bị thay đổi; một số collection đồng thời cung cấp iterator weakly consistent; một số collection như CopyOnWriteArrayList tạo iterator trên trạng thái tại thời điểm iterator được tạo.

Nếu nghiệp vụ cần một lượt duyệt ổn định trên dữ liệu đã quan sát tại một thời điểm, có thể tạo một bản sao (snapshot) của collection dưới cùng cơ chế đồng bộ mà mọi thao tác ghi sử dụng. Sau khi sao chép xong, nhả khóa và duyệt bản sao. Cách làm này rút ngắn thời gian giữ khóa, tránh việc vòng lặp dài chặn các luồng ghi và làm rõ dữ liệu mà lượt duyệt đang xử lý.

Điều kiện quan trọng nhất là thao tác sao chép phải được bảo vệ bởi **chính khóa mà tất cả luồng sửa collection tuân thủ**. Chỉ gọi new ArrayList<>(sharedCollection) mà không có đồng bộ phù hợp không tự tạo ra snapshot an toàn.

## Snapshot giải quyết vấn đề gì?

Giả sử một ứng dụng lưu các sự kiện trong danh sách dùng chung. Một luồng thêm sự kiện mới trong khi luồng khác tạo báo cáo:

~~~text
Luồng ghi                         Luồng đọc
---------                         ---------
thêm sự kiện A
                                  tạo iterator
thêm sự kiện B
                                  duyệt danh sách
                                  báo cáo A, B hoặc gặp lỗi
~~~

Nếu collection không hỗ trợ truy cập đồng thời, hai luồng có thể truy cập cấu trúc nội bộ cùng lúc. Với collection fail-fast, iterator có thể phát hiện sửa đổi cấu trúc và ném ConcurrentModificationException. Fail-fast giúp phát hiện một số lỗi sử dụng; nó không khóa collection và không bảo đảm an toàn luồng.

Một snapshot tạo ra một dãy phần tử riêng để đọc:

~~~text
Luồng ghi                         Luồng đọc
---------                         ---------
thêm A
                                  khóa collection
                                  sao chép [A]
                                  nhả khóa
thêm B
                                  duyệt snapshot [A]
~~~

Lượt duyệt chỉ thấy những phần tử đã có trong snapshot. Sự kiện B được thêm sau khi sao chép không xuất hiện trong lượt duyệt hiện tại, nhưng sẽ có trong snapshot tiếp theo. Đây là tính nhất quán theo thời điểm chụp, miễn là việc sao chép và mọi thao tác ghi được bảo vệ bởi cùng một khóa.

Snapshot phù hợp khi:

- Báo cáo hoặc xử lý nền cần duyệt ổn định trong khi collection tiếp tục nhận cập nhật.
- Không muốn giữ khóa trong suốt vòng lặp có thể kéo dài.
- Muốn xác định rõ dữ liệu nào thuộc về một lượt xử lý.
- Có thể chấp nhận rằng các thay đổi sau thời điểm sao chép chỉ xuất hiện trong lượt duyệt kế tiếp.

Snapshot không tự giải quyết mọi bài toán đồng thời. Cần xác định liệu bản sao nông có đủ hay không, và các thao tác ghi có thực sự dùng cùng khóa hay không.

## Quy tắc cốt lõi: sao chép dưới cùng khóa với writer

Một collection không đồng bộ như ArrayList không an toàn khi một luồng duyệt trong lúc luồng khác thay đổi cấu trúc. Có thể bảo vệ collection bằng một monitor riêng:

1. Mọi thao tác thêm, xóa hoặc thay đổi cấu trúc đều đồng bộ trên cùng monitor.
2. Thao tác tạo snapshot cũng đồng bộ trên monitor đó.
3. Khi đang giữ khóa, sao chép toàn bộ phần tử sang một collection mới.
4. Nhả khóa ngay sau khi sao chép hoàn tất.
5. Duyệt snapshot bên ngoài vùng đồng bộ.

~~~text
                    cùng một lock
               ┌────────────────────┐
Luồng ghi  ───>│ add / remove       │
               │                    │
Luồng snapshot │ copy collection   │
               └─────────┬──────────┘
                         │
                    nhả khóa
                         │
                         v
                 duyệt bản snapshot
                 không giữ lock
~~~

Nếu writer dùng lock A nhưng thao tác copy dùng lock B, hai thao tác vẫn có thể chạy đồng thời. Khi đó, bản sao không được bảo vệ trước việc collection thay đổi giữa lúc sao chép.

Không nên dùng synchronized(collection) một cách tùy tiện nếu collection hoặc wrapper đã có quy tắc khóa khác. Hãy chọn rõ đối tượng khóa, đóng gói nó và bảo đảm mọi nơi truy cập cấu trúc đều tuân thủ cùng quy tắc.

## Ví dụ: EventStore tạo snapshot an toàn

Ví dụ dưới đây dùng một danh sách ArrayList nội bộ. EventStore giữ một monitor riêng; cả add() và snapshot() đều dùng monitor này. Event là đối tượng bất biến, nên snapshot nông là đủ cho ví dụ. Hai kiểu được đặt trong hai file Java riêng.

Event.java:

~~~java
import java.util.Objects;

public final class Event {
    private final String id;
    private final String message;

    public Event(String id, String message) {
        this.id = Objects.requireNonNull(id, "id");
        this.message = Objects.requireNonNull(message, "message");
    }

    public String id() {
        return id;
    }

    public String message() {
        return message;
    }
}
~~~

EventStore.java:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class EventStore {
    private final Object lock = new Object();
    private final List<Event> events = new ArrayList<>();

    public void add(Event event) {
        Objects.requireNonNull(event, "event");
        synchronized (lock) {
            events.add(event);
        }
    }

    public List<Event> snapshot() {
        synchronized (lock) {
            return Collections.unmodifiableList(new ArrayList<>(events));
        }
    }
}
~~~

Phương thức snapshot() sao chép danh sách khi đang giữ lock, sau đó bọc bản sao bằng Collections.unmodifiableList(). Bản sao có cấu trúc độc lập và người gọi không thể thêm hoặc xóa phần tử qua danh sách trả về. EventStore từ chối phần tử null ở add(). Sau khi phương thức trả về, luồng gọi có thể duyệt danh sách snapshot mà không cần giữ lock:

~~~java
EventStore store = new EventStore();
store.add(new Event("E-1", "Application started"));
store.add(new Event("E-2", "User signed in"));

List<Event> reportSnapshot = store.snapshot();

for (Event event : reportSnapshot) {
    System.out.println(event.id() + ": " + event.message());
}
~~~

Nếu một luồng khác thêm E-3 sau khi snapshot được tạo, reportSnapshot vẫn chỉ chứa E-1 và E-2. Lượt snapshot tiếp theo mới thấy E-3.

### Vì sao khóa phải được dùng ở cả add() và snapshot()?

Nếu chỉ snapshot() đồng bộ mà add() sửa events không dùng cùng lock, writer vẫn có thể thay đổi ArrayList giữa lúc copy. Ngược lại, nếu add() dùng lock nhưng snapshot() không dùng, luồng đọc không có bảo đảm rằng việc sao chép diễn ra ngoài lúc writer thay đổi cấu trúc.

Đồng bộ chỉ có tác dụng khi các bên cùng tuân thủ một giao thức khóa. Vì events là private và không bị trả ra ngoài, EventStore có thể bảo đảm mọi thao tác truy cập cấu trúc đều đi qua các phương thức đồng bộ.

## Ví dụ với Collections.synchronizedList()

Nếu đã dùng Collections.synchronizedList(), wrapper đồng bộ các thao tác đơn lẻ bằng monitor của chính wrapper. Tuy nhiên, tài liệu Java yêu cầu người gọi phải đồng bộ thủ công trên wrapper khi duyệt qua iterator, spliterator hoặc stream.

Để tạo snapshot, sao chép bên trong khối synchronized trên chính đối tượng wrapper:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> shared =
    Collections.synchronizedList(new ArrayList<>());

shared.add("A");
shared.add("B");

List<String> snapshot;
synchronized (shared) {
    snapshot = new ArrayList<>(shared);
}

// Duyệt bản sao sau khi đã nhả khóa.
for (String value : snapshot) {
    System.out.println(value);
}
~~~

Các thao tác ghi qua shared.add(), shared.remove() cũng dùng monitor của wrapper. Vì thao tác copy giữ cùng monitor, không có thao tác ghi thông qua wrapper nào chen vào giữa quá trình sao chép.

Một số lưu ý:

- Đồng bộ trên shared, tức wrapper được trả về bởi Collections.synchronizedList(), không phải trên một biến tham chiếu khác hoặc danh sách nền đã bị lộ ra ngoài.
- Không giữ tham chiếu tới danh sách nền để sửa trực tiếp; thao tác đó bỏ qua monitor của wrapper.
- Nếu cần duyệt trực tiếp shared thay vì sao chép, phải giữ synchronized(shared) trong toàn bộ lượt duyệt.
- Snapshot giúp rút ngắn thời gian khóa, nhưng cần bộ nhớ để giữ bản sao.

## Snapshot nông và snapshot sâu

Sao chép collection thường chỉ sao chép các tham chiếu phần tử, không tự sao chép toàn bộ đối tượng bên trong. Đây gọi là **snapshot nông** (shallow snapshot).

~~~text
Collection gốc                 Snapshot nông
---------------                --------------
List ──> Event A ───────────────┐
     └─> Event B ────────────┐  │
                             │  │
Snapshot ──> Event A <───────┘  │
         └─> Event B <──────────┘
~~~

Hai danh sách có cấu trúc riêng, nhưng các phần tử tương ứng vẫn có thể là cùng một đối tượng. Nếu Event là immutable như lớp ở ví dụ trước, điều đó thường an toàn. Nếu phần tử mutable, luồng khác có thể sửa trường của đối tượng sau khi snapshot được tạo; người duyệt vẫn nhìn thấy thay đổi đó.

Ví dụ:

~~~java
final class MutableTask {
    private String status;

    MutableTask(String status) {
        this.status = status;
    }

    String status() {
        return status;
    }

    void setStatus(String status) {
        this.status = status;
    }
}

List<MutableTask> original = new ArrayList<>();
MutableTask task = new MutableTask("PENDING");
original.add(task);

List<MutableTask> snapshot = new ArrayList<>(original);
task.setStatus("DONE");

System.out.println(snapshot.get(0).status()); // DONE
~~~

Danh sách snapshot không đổi số phần tử hay thứ tự, nhưng đối tượng bên trong đã thay đổi. Vì vậy, snapshot nông chỉ ổn định cấu trúc collection, không đảm bảo trạng thái sâu của toàn bộ đồ thị đối tượng.

Nếu cần snapshot sâu, phải sao chép từng phần tử hoặc chuyển chúng thành DTO/record bất biến:

~~~java
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

final class TaskView {
    private final String status;

    TaskView(String status) {
        this.status = status;
    }

    String status() {
        return status;
    }
}

// Giả sử tasks là collection dùng chung và lock là monitor
// mà mọi thao tác sửa các task đều tuân thủ.
List<TaskView> snapshot;
synchronized (lock) {
    List<TaskView> copy = tasks.stream()
        .map(task -> new TaskView(task.status()))
        .collect(Collectors.toList());
    snapshot = Collections.unmodifiableList(copy);
}
~~~

Việc tạo TaskView cũng phải đọc các trường mutable dưới cùng cơ chế đồng bộ hoặc từ đối tượng có cơ chế thread-safe. Nếu chỉ khóa collection nhưng trường của phần tử được sửa ngoài lock, bản sao sâu vẫn có thể kết hợp các giá trị ở những thời điểm khác nhau.

## Phân biệt snapshot với các chính sách iterator khác

Không phải mọi iterator có thể duyệt khi collection thay đổi đều là snapshot. Cần phân biệt rõ ba cách tiếp cận:

| Chính sách | Hành vi khi collection thay đổi | Ví dụ |
|---|---|---|
| Fail-fast | Có thể ném ConcurrentModificationException khi phát hiện structural modification ngoài iterator | ArrayList, HashMap |
| Snapshot iterator | Duyệt trạng thái được chụp tại thời điểm tạo iterator; không phản ánh thay đổi sau đó | CopyOnWriteArrayList |
| Weakly consistent | Có thể phản ánh một số thay đổi trong lúc duyệt; không ném ConcurrentModificationException chỉ vì cập nhật đồng thời | ConcurrentHashMap |

Snapshot tự tạo bằng synchronized copy có thời điểm chụp rõ ràng nếu tất cả writer dùng cùng khóa. Snapshot iterator của CopyOnWriteArrayList cũng duyệt mảng trạng thái tại thời điểm iterator được tạo, nhưng mỗi lần ghi thường phải sao chép mảng nội bộ và có chi phí ghi cao hơn.

Iterator của ConcurrentHashMap là weakly consistent, không phải snapshot. Nó không đảm bảo người duyệt thấy toàn bộ map tại một thời điểm duy nhất. Nếu nghiệp vụ cần báo cáo chính xác một trạng thái nhất quán, hãy dùng cơ chế snapshot phù hợp hoặc khóa ở cấp nghiệp vụ.

## Chọn phạm vi khóa phù hợp

Mục tiêu là giữ khóa đủ lâu để tạo bản sao nhất quán, nhưng không giữ khóa trong lúc xử lý toàn bộ bản sao. Một lượt duyệt có thể thực hiện tính toán, gọi dịch vụ hoặc ghi báo cáo; nếu giữ lock trong toàn bộ thời gian đó, writer sẽ bị chặn lâu hơn cần thiết.

~~~java
List<Event> snapshot;
synchronized (lock) {
    snapshot = Collections.unmodifiableList(new ArrayList<>(events));
}

// Không giữ lock ở đây.
for (Event event : snapshot) {
    generateReportLine(event);
}
~~~

Tránh mẫu sau nếu vòng lặp có thể dài:

~~~java
synchronized (lock) {
    for (Event event : events) {
        generateReportLine(event);
    }
}
~~~

Mẫu thứ hai giữ lock trong toàn bộ thời gian xử lý. Nó có thể phù hợp nếu yêu cầu nghiệp vụ cần đọc trực tiếp dữ liệu dưới khóa và công việc rất ngắn, nhưng thường làm giảm khả năng ghi đồng thời và dễ tạo deadlock nếu generateReportLine() gọi thêm thành phần dùng khóa khác.

Nếu snapshot cần nhất quán với nhiều collection cùng lúc, một khóa riêng cho từng collection có thể chưa đủ. Cần một khóa chung hoặc transaction bao trùm toàn bộ trạng thái liên quan. Ví dụ, nếu báo cáo kết hợp đơn hàng và thanh toán, chụp hai danh sách ở hai thời điểm khác nhau có thể tạo ra cặp dữ liệu không nhất quán dù từng snapshot riêng lẻ đều an toàn.

## Kiểm thử snapshot và đồng bộ

Kiểm thử cần xác nhận snapshot không thay đổi khi collection gốc được cập nhật sau đó, snapshot không thể sửa đổi nếu API cam kết chỉ đọc và các writer cùng dùng khóa.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class EventStoreTest {
    @Test
    void snapshotKhongPhanAnhPhanTuThemSauKhiChup() {
        EventStore store = new EventStore();
        store.add(new Event("E-1", "Started"));

        List<Event> snapshot = store.snapshot();
        store.add(new Event("E-2", "Updated"));

        assertEquals(1, snapshot.size());
        assertEquals("E-1", snapshot.get(0).id());
        assertEquals(2, store.snapshot().size());
    }

    @Test
    void snapshotKhongChoPhepSuaDoiCauTruc() {
        EventStore store = new EventStore();
        store.add(new Event("E-1", "Started"));

        List<Event> snapshot = store.snapshot();

        assertThrows(
            UnsupportedOperationException.class,
            () -> snapshot.add(new Event("E-2", "Invalid"))
        );
        assertEquals(1, store.snapshot().size());
    }

    @Test
    void snapshotRongLaDanhSachHopLe() {
        EventStore store = new EventStore();

        List<Event> snapshot = store.snapshot();

        assertTrue(snapshot.isEmpty());
        assertFalse(snapshot.iterator().hasNext());
    }
}
~~~

Có thể bổ sung kiểm thử nhiều writer bằng ExecutorService: mỗi task thêm một nhóm sự kiện, đợi tất cả task hoàn tất rồi kiểm tra snapshot có tổng số phần tử mong đợi. Vì add() dùng cùng lock, các thao tác thêm được tuần tự hóa và không làm mất cập nhật. Không nên kiểm thử thứ tự hoàn thành giữa các luồng nếu API không cam kết thứ tự đó.

Kiểm thử trên xác nhận hành vi snapshot quan sát được. Để bảo đảm các thành phần khác cũng tuân thủ cùng lock, cần giữ collection và lock private, không trả cấu trúc mutable nội bộ ra ngoài, và chỉ cung cấp API đã đồng bộ.

## Chi phí và giới hạn

Tạo snapshot cần O(n) thời gian và O(n) bộ nhớ cho n phần tử. Trong lúc sao chép, writer phải chờ khóa. Sau khi sao chép, người đọc duyệt snapshot mà không chặn writer. Nếu snapshot được tạo liên tục với collection lớn, chi phí cấp phát và sao chép có thể đáng kể.

Snapshot nông chỉ cố định cấu trúc và tham chiếu phần tử. Muốn trạng thái sâu bất biến, hãy dùng phần tử immutable, DTO bất biến hoặc bản sao sâu được tạo dưới cùng cơ chế đồng bộ phù hợp.

Đồng bộ bằng một lock chỉ bảo đảm nhất quán nếu tất cả bên đọc/ghi cấu trúc liên quan đều tuân thủ lock đó. Không dùng snapshot để che giấu việc có một đường ghi bỏ qua khóa. Nếu yêu cầu nhất quán xuyên nhiều nguồn dữ liệu, cần thiết kế transaction hoặc cơ chế snapshot chung.

## Nguyên tắc áp dụng

- Tạo snapshot dưới cùng khóa mà mọi writer dùng để sửa collection.
- Sao chép xong thì nhả khóa; duyệt bản sao ngoài vùng đồng bộ.
- Không giả định new ArrayList<>(shared) tự an toàn khi collection đang bị sửa.
- Với Collections.synchronizedList(), đồng bộ trên chính wrapper khi copy hoặc duyệt trực tiếp.
- Phân biệt snapshot nông và snapshot sâu; phần tử mutable vẫn có thể thay đổi.
- Không nhầm snapshot với weakly consistent iterator hoặc fail-fast iterator.
- Nếu cần nhất quán nhiều collection, đồng bộ toàn bộ trạng thái liên quan bằng cùng cơ chế.
- Cân nhắc chi phí O(n) bộ nhớ và thời gian sao chép so với thời gian giữ khóa.

Tạo bản sao dưới cơ chế đồng bộ phù hợp giúp một lượt duyệt làm việc trên dữ liệu ổn định mà không giữ khóa trong suốt quá trình xử lý. Điều kiện để cách làm này đúng là mọi thao tác thay đổi cấu trúc phải tuân thủ cùng giao thức khóa và mức độ snapshot cần thiết phải được xác định rõ.
