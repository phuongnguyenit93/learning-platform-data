# Đánh đổi hiệu năng đọc và ghi khi dùng CopyOnWriteArrayList

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cách `CopyOnWriteArrayList` lưu dữ liệu và tạo bản snapshot cho iterator.
- Phân tích vì sao thao tác đọc và duyệt thường rẻ trong khi thao tác ghi tốn chi phí sao chép.
- Dự đoán iterator nhìn thấy những thay đổi nào khi list bị cập nhật trong lúc duyệt.
- Nhận biết giới hạn của an toàn luồng, đặc biệt với thao tác kết hợp và phần tử mutable.
- Chọn `CopyOnWriteArrayList` cho workload đọc nhiều, ghi ít và nhận ra khi nên dùng cấu trúc khác.
- Đánh giá trade-off bằng số liệu về độ trễ, cấp phát bộ nhớ và tần suất cập nhật.

## Bài toán: nhiều luồng đọc, ít luồng cập nhật

Hãy xét một ứng dụng có danh sách listener nhận sự kiện. Mỗi khi sự kiện xuất hiện, ứng dụng duyệt danh sách để gọi từng listener. Listener có thể được đăng ký hoặc hủy đăng ký trong lúc ứng dụng đang chạy, nhưng những thao tác này hiếm hơn rất nhiều so với việc phát sự kiện.

Nếu dùng `ArrayList`, việc duyệt rất hiệu quả khi không có cập nhật đồng thời. Tuy nhiên, nếu một luồng sửa cấu trúc danh sách trong lúc luồng khác đang dùng iterator, iterator fail-fast có thể ném `ConcurrentModificationException`. Ta có thể khóa danh sách trong suốt lượt duyệt, nhưng khi giữ khóa, luồng đăng ký hoặc hủy đăng ký phải chờ.

`CopyOnWriteArrayList<E>` giải quyết tình huống đọc nhiều, ghi ít bằng cách tạo một mảng mới khi có thao tác thay đổi. Các luồng đọc tiếp tục dùng mảng hiện tại; iterator đã tạo giữ tham chiếu đến mảng tại thời điểm tạo iterator. Vì vậy, lượt duyệt không cần khóa để bảo vệ cấu trúc mảng và không bị ảnh hưởng bởi các lần ghi sau đó.

Đổi lại, mỗi thao tác ghi thực sự làm thay đổi danh sách phải sao chép mảng. Đây là lựa chọn có chủ đích: chuyển chi phí từ các lượt đọc rất thường xuyên sang những lần cập nhật ít hơn.

## Cơ chế copy-on-write

`CopyOnWriteArrayList` lưu các phần tử trong một mảng nội bộ. Khi cần thêm, xóa hoặc thay thế phần tử, implementation tạo mảng mới chứa kết quả cập nhật rồi công bố mảng mới. Các luồng đọc đang sử dụng mảng cũ có thể tiếp tục đọc nó; chúng không thấy trạng thái mới cho đến khi bắt đầu một thao tác đọc hoặc một lượt duyệt mới.

```mermaid
flowchart TD
    A[Mảng hiện tại: A B C] --> B[Iterator I được tạo]
    B --> C[I giữ snapshot A B C]
    A --> D[Luồng ghi thêm D]
    D --> E[Tạo mảng mới: A B C D]
    E --> F[Công bố mảng mới]
    C --> G[I tiếp tục đọc A B C]
    F --> H[Iterator mới nhìn thấy A B C D]
```

Iterator cũ giữ snapshot `A, B, C`; iterator mới được tạo sau khi cập nhật nhìn thấy `A, B, C, D`. Mảng cũ được thu hồi khi không còn tham chiếu nào giữ nó, chẳng hạn iterator cũ và các biến khác đã không còn sử dụng.

Điểm quan trọng là copy-on-write sao chép **mảng chứa tham chiếu**, không sao chép sâu các đối tượng. Nếu một phần tử là đối tượng mutable, snapshot vẫn tham chiếu đến chính đối tượng đó. Thay đổi trạng thái bên trong đối tượng không được cô lập chỉ vì list dùng copy-on-write.

## Snapshot iterator và ý nghĩa khi duyệt

Iterator do `CopyOnWriteArrayList` cung cấp là snapshot iterator. Nó ghi nhận mảng tại thời điểm iterator được tạo và tiếp tục duyệt mảng đó ngay cả khi list được cập nhật sau đó.

Các hệ quả:

- Iterator không ném `ConcurrentModificationException` chỉ vì luồng khác thêm hoặc xóa phần tử khỏi list.
- Phần tử được thêm sau khi iterator được tạo không xuất hiện trong lượt duyệt hiện tại.
- Phần tử bị xóa sau khi iterator được tạo vẫn có thể xuất hiện trong lượt duyệt hiện tại vì snapshot cũ vẫn chứa tham chiếu đó.
- Một iterator mới sẽ dùng trạng thái mảng mới nhất tại thời điểm iterator được tạo.
- Các thao tác sửa đổi thông qua iterator như `remove()`, `set()` và `add()` không được hỗ trợ và ném `UnsupportedOperationException`.

Ví dụ:

```java
CopyOnWriteArrayList<String> names = new CopyOnWriteArrayList<>(
        Arrays.asList("An", "Bình", "Chi")
);

Iterator<String> oldIterator = names.iterator();
names.add("Dung");
names.remove("Bình");

while (oldIterator.hasNext()) {
    System.out.println(oldIterator.next());
}
// An, Bình, Chi

for (String name : names) {
    System.out.println(name);
}
// An, Chi, Dung
```

Vòng lặp đầu tiên vẫn thấy `Bình` và chưa thấy `Dung` vì iterator được tạo trước hai thao tác ghi. Vòng lặp thứ hai tạo iterator mới nên thấy trạng thái hiện tại.

### Snapshot là ổn định về cấu trúc, không phải bản sao sâu

Ví dụ trên dùng `String`, một kiểu bất biến. Với đối tượng mutable, iterator vẫn giữ tham chiếu đến đối tượng, nên có thể thấy thay đổi trạng thái bên trong đối tượng:

```java
final class UserState {
    private volatile String status;

    UserState(String status) {
        this.status = status;
    }

    String status() {
        return status;
    }

    void setStatus(String status) {
        this.status = status;
    }
}

CopyOnWriteArrayList<UserState> users = new CopyOnWriteArrayList<>();
UserState user = new UserState("ACTIVE");
users.add(user);

Iterator<UserState> snapshot = users.iterator();
user.setStatus("DISABLED");

System.out.println(snapshot.next().status()); // DISABLED
```

Snapshot bảo vệ cấu trúc danh sách và các tham chiếu trong mảng; nó không đóng băng trạng thái của từng đối tượng. Trường `volatile` trong ví dụ làm rõ cách công bố trạng thái mutable giữa các luồng. Trong ứng dụng thực tế, hãy dùng đối tượng bất biến hoặc cơ chế đồng bộ phù hợp cho trạng thái bên trong phần tử.

## Chi phí đọc và ghi

Trade-off chính của `CopyOnWriteArrayList` thể hiện qua độ phức tạp và lượng bộ nhớ cấp phát.

| Thao tác | Chi phí điển hình | Giải thích |
|---|---:|---|
| `get(index)` | O(1) | Đọc một ô từ mảng hiện tại. |
| `size()` | O(1) | Đọc số phần tử hiện tại. |
| Tạo iterator | O(1) | Lấy tham chiếu đến mảng hiện tại làm snapshot; không sao chép toàn bộ mảng. |
| Duyệt n phần tử | O(n) | Đọc tuần tự mảng snapshot, không cần khóa trong suốt lượt duyệt. |
| `contains(value)` / tìm kiếm | O(n) | So sánh tuần tự các phần tử. |
| `add(value)` | O(n) | Tạo mảng mới lớn hơn và sao chép các phần tử hiện tại. |
| `remove(value)` | O(n) | Tìm phần tử và, nếu xóa được, tạo mảng mới chứa các phần tử còn lại. |
| `set(index, value)` | O(n) | Tạo mảng mới để thay tham chiếu tại một vị trí. |
| `addIfAbsent(value)` | O(n) | Kiểm tra phần tử hiện có và sao chép mảng nếu cần thêm. |

Các chi phí trên mô tả bậc tăng trưởng điển hình, không phải cam kết thời gian tuyệt đối. Ví dụ, `remove(value)` không cần tạo mảng mới nếu không tìm thấy phần tử; kích thước mảng, chi phí `equals`, tranh chấp giữa các luồng ghi và bộ cấp phát đều ảnh hưởng đến thời gian thực tế.

### Ví dụ về lượng dữ liệu phải sao chép

Giả sử danh sách có 10.000 phần tử và ứng dụng thêm một listener mới. Một lần thêm cần tạo mảng mới và sao chép xấp xỉ 10.000 tham chiếu, rồi ghi tham chiếu mới vào vị trí cuối. Nếu ứng dụng thêm 1.000 phần tử riêng lẻ, tổng lượng tham chiếu phải sao chép có thể ở bậc hàng triệu.

Ngược lại, nếu ứng dụng duyệt danh sách 100.000 lần mà chỉ cập nhật một vài lần, chi phí tạo iterator và đọc mảng snapshot thấp hơn nhiều so với việc khóa và sao chép danh sách cho từng lượt đọc. Đây là lý do cấu trúc này phù hợp với danh sách nhỏ hoặc vừa có tần suất đọc vượt xa tần suất ghi.

### Bộ nhớ tạm thời và garbage collection

Mỗi lần ghi tạo một mảng mới. Trong thời gian cập nhật, mảng cũ và mảng mới cùng tồn tại. Nếu nhiều iterator cũ còn được giữ, chúng tiếp tục giữ tham chiếu đến các mảng snapshot cũ; garbage collector chỉ thu hồi các mảng đó khi không còn tham chiếu.

Vì vậy, chi phí của copy-on-write không chỉ là số phép sao chép CPU. Nó còn bao gồm:

- Lượng bộ nhớ cấp phát cho mảng mới sau mỗi lần cập nhật.
- Áp lực garbage collection khi cập nhật thường xuyên.
- Bộ nhớ giữ lại bởi iterator hoặc snapshot tồn tại lâu.
- Đỉnh bộ nhớ trong lúc nhiều thế hệ mảng cùng còn được tham chiếu.

Nếu danh sách lớn, nhiều iterator sống lâu và cập nhật liên tục, áp lực bộ nhớ có thể trở thành vấn đề dù các thao tác đọc vẫn nhanh.

## Khi nào CopyOnWriteArrayList phù hợp?

Nên cân nhắc `CopyOnWriteArrayList` khi các đặc điểm sau cùng xuất hiện:

- Đọc hoặc duyệt xảy ra thường xuyên hơn cập nhật rất nhiều.
- Danh sách có kích thước nhỏ hoặc vừa, đủ để sao chép mảng khi ghi.
- Người đọc cần tiếp tục duyệt một snapshot ổn định mà không giữ khóa.
- Việc không nhìn thấy phần tử mới thêm trong lượt duyệt đang chạy là chấp nhận được.
- Việc phần tử đã xóa vẫn xuất hiện trong snapshot cũ là chấp nhận được.
- Các thao tác sửa đổi qua iterator không phải yêu cầu của API.

Các ví dụ thực tế:

1. Danh sách listener hoặc subscriber: sự kiện được phát thường xuyên, còn đăng ký/hủy đăng ký hiếm.
2. Danh sách bộ xử lý hoặc plugin đã khởi tạo: truy vấn danh sách nhiều, thay đổi cấu hình ít.
3. Danh sách callback trong ứng dụng desktop: nhiều sự kiện đọc danh sách handler, ít khi thay đổi handler.
4. Danh sách rule hoặc route được cập nhật theo đợt: nhiều luồng đọc phiên bản hiện tại trong khi một luồng công bố phiên bản mới.

Không nên chọn cấu trúc này chỉ vì ứng dụng có nhiều luồng. Nếu ghi thường xuyên, list lớn hoặc cần cập nhật tại chỗ trong iterator, chi phí sao chép có thể vượt lợi ích đọc.

## Ví dụ: danh sách listener trong hệ thống sự kiện

Một event dispatcher thường duyệt toàn bộ listener mỗi lần phát sự kiện. Đăng ký và hủy đăng ký ít hơn nhiều so với số lần phát. Đây là workload phù hợp để minh họa `CopyOnWriteArrayList`.

```java
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Consumer;

public final class EventBus<E> {
    private final CopyOnWriteArrayList<Consumer<E>> listeners =
            new CopyOnWriteArrayList<>();

    public void subscribe(Consumer<E> listener) {
        listeners.addIfAbsent(listener);
    }

    public void unsubscribe(Consumer<E> listener) {
        listeners.remove(listener);
    }

    public void publish(E event) {
        for (Consumer<E> listener : listeners) {
            listener.accept(event);
        }
    }

    public int listenerCount() {
        return listeners.size();
    }
}
```

`publish()` lấy iterator snapshot khi vòng `for-each` bắt đầu. Nếu một listener tự hủy đăng ký trong lúc nhận sự kiện, nó vẫn có thể tiếp tục nằm trong snapshot hiện tại, nhưng sẽ không có mặt trong snapshot của lần phát sự kiện tiếp theo. Listener được đăng ký giữa lượt phát cũng chỉ xuất hiện trong lượt duyệt mới.

`addIfAbsent()` tránh thêm một listener đã có theo quy tắc `equals()` của đối tượng. Đây là một thao tác đơn lẻ được thiết kế cho mục đích kiểm tra-và-thêm. Không nên thay bằng chuỗi `contains()` rồi `add()` vì hai thao tác tách rời có thể bị xen kẽ bởi luồng khác:

```java
// Không nguyên tử: hai luồng có thể cùng thấy listener chưa tồn tại.
if (!listeners.contains(listener)) {
    listeners.add(listener);
}

// Dùng thao tác được thiết kế cho check-and-add.
listeners.addIfAbsent(listener);
```

Nếu cần đảm bảo một listener chỉ đăng ký một lần theo định danh đối tượng, hãy định nghĩa `equals()`/`hashCode()` phù hợp hoặc dùng một wrapper có định danh rõ ràng. `addIfAbsent` sử dụng equality, không mặc nhiên so sánh bằng `==`.

## An toàn luồng không đồng nghĩa mọi chuỗi thao tác đều nguyên tử

`CopyOnWriteArrayList` hỗ trợ nhiều luồng đọc và cập nhật mà không làm hỏng cấu trúc nội bộ. Tuy nhiên, an toàn của từng phương thức không tự động biến một chuỗi nhiều phương thức thành một giao dịch nguyên tử.

Ví dụ, đoạn sau có race condition:

```java
if (!listeners.contains(listener)) {
    listeners.add(listener);
}
```

Hai luồng có thể cùng kiểm tra trước khi luồng nào thêm phần tử, rồi cả hai cùng thêm. Dùng `addIfAbsent` nếu ý định là thêm khi chưa có.

Một ví dụ khác là đọc `size()` rồi gọi `get(index)`:

```java
int last = listeners.size() - 1;
if (last >= 0) {
    Consumer<Event> listener = listeners.get(last);
}
```

Nếu luồng khác xóa phần tử giữa hai lời gọi, `get(last)` có thể không còn hợp lệ. Nếu cần một trạng thái nhất quán qua nhiều bước, hãy tạo iterator snapshot hoặc lấy `toArray()` để làm việc trên một bản chụp rõ ràng.

Các thao tác đơn lẻ như `add`, `remove`, `set`, `addIfAbsent` được đồng bộ hóa bên trong implementation. Điều đó không bảo đảm một nhóm thao tác tùy ý trên list và các đối tượng khác được thực hiện như một đơn vị không thể xen kẽ.

### Công bố an toàn phần tử và trạng thái bên trong phần tử

Các collection đồng thời của Java xác định hiệu ứng bộ nhớ cho việc đưa một đối tượng vào collection: hành động xảy ra trước khi đặt đối tượng vào `CopyOnWriteArrayList` có quan hệ happens-before với hành động truy cập hoặc xóa phần tử đó ở luồng khác sau khi phần tử được nhìn thấy.

Điều này giúp công bố an toàn các trường được khởi tạo trước khi thêm phần tử. Nhưng nếu đối tượng tiếp tục thay đổi sau khi được thêm, list không tự đồng bộ mọi trường bên trong đối tượng. Dùng đối tượng bất biến, trường `volatile`, khóa hoặc cơ chế đồng thời phù hợp cho trạng thái mutable.

## Các thao tác iterator không hỗ trợ sửa đổi

Iterator và `ListIterator` của `CopyOnWriteArrayList` đọc từ snapshot. Vì snapshot không phải vùng dữ liệu để chỉnh sửa trực tiếp, các thao tác `remove`, `set` và `add` của iterator ném `UnsupportedOperationException`.

```java
CopyOnWriteArrayList<String> values = new CopyOnWriteArrayList<>();
values.add("A");
values.add("B");

Iterator<String> iterator = values.iterator();
iterator.next();
iterator.remove(); // UnsupportedOperationException
```

Nếu cần xóa phần tử, gọi thao tác trên list:

```java
values.remove("A");
```

Lưu ý iterator đã được tạo trước khi xóa vẫn duyệt snapshot cũ. Một iterator mới sẽ thấy list sau khi xóa. Nếu logic cần loại bỏ nhiều phần tử, có thể dùng `removeIf` trên list; thao tác này tạo trạng thái mảng mới phù hợp với kết quả lọc.

```java
values.removeIf(value -> value.startsWith("temp-"));
```

Không dùng iterator của `CopyOnWriteArrayList` với kỳ vọng `iterator.remove()` sẽ thay đổi collection. Hợp đồng snapshot iterator cố ý không cung cấp khả năng sửa đổi qua lượt duyệt.

## So sánh với các lựa chọn khác

| Lựa chọn | Cách duyệt khi có cập nhật | Chi phí cập nhật | Phù hợp khi |
|---|---|---|---|
| `ArrayList` không đồng bộ | Sửa cấu trúc ngoài iterator có thể làm fail-fast; không an toàn cho truy cập đồng thời. | Thêm cuối O(1) khấu hao; chèn/xóa có thể O(n). | Một luồng hoặc có đồng bộ bên ngoài rõ ràng. |
| `Collections.synchronizedList(new ArrayList<>())` | Cần giữ khóa trên list trong suốt lượt duyệt. | Cập nhật tại chỗ, thường không sao chép toàn mảng cho mỗi thao tác. | Đọc/ghi cần cùng một khóa và có thể chấp nhận tranh chấp khóa. |
| `CopyOnWriteArrayList` | Iterator snapshot, không thấy cập nhật mới trong lượt duyệt đã tạo. | Mỗi lần ghi làm thay đổi list thường O(n) do sao chép mảng. | Đọc nhiều, ghi ít, snapshot traversal hữu ích. |
| `ConcurrentLinkedQueue` | Iterator weakly consistent, không phải snapshot cố định. | Thêm/xóa theo cấu trúc queue, không sao chép toàn bộ mảng. | Cần hàng đợi đồng thời, không cần truy cập theo chỉ số. |
| `ConcurrentHashMap` | Iterator weakly consistent trên các view. | Cập nhật theo khóa, không sao chép toàn bộ danh sách. | Dữ liệu dạng key-value hoặc tập hợp khóa duy nhất. |

Với `Collections.synchronizedList`, cần đồng bộ trên chính list trong toàn bộ vòng lặp:

```java
List<String> synchronizedNames =
        Collections.synchronizedList(new ArrayList<>());

synchronized (synchronizedNames) {
    for (String name : synchronizedNames) {
        System.out.println(name);
    }
}
```

Khóa bảo vệ lượt duyệt nhưng có thể làm luồng ghi phải chờ. Với `CopyOnWriteArrayList`, người ghi có thể công bố mảng mới trong khi iterator cũ tiếp tục duyệt snapshot. Lựa chọn phụ thuộc vào việc ứng dụng ưu tiên snapshot không khóa hay cần thao tác ghi tại chỗ với khóa.

## Đo workload trước khi chọn

Không nên quyết định chỉ dựa vào nhãn “read-heavy”. Hãy đo kích thước list, tần suất ghi, thời gian sống của iterator và tỷ lệ luồng tranh chấp.

Các biến cần quan sát:

- Số phần tử trung bình và lớn nhất trong list.
- Số lần `get`, `contains`, duyệt và tạo iterator mỗi giây.
- Số lần `add`, `remove`, `set`, `addIfAbsent` mỗi giây.
- Độ trễ p50/p95/p99 của thao tác đọc và ghi.
- Lượng allocation mỗi giây, thời gian GC và đỉnh heap.
- Số iterator sống lâu và khoảng thời gian chúng giữ snapshot cũ.
- Số luồng ghi cùng cập nhật list và thời gian chờ khi ghi.

Khi benchmark, dùng công cụ như JMH để tránh sai lệch do warm-up, JIT compilation, dead-code elimination và cách đo thời gian thủ công. So sánh cùng workload, cùng kích thước dữ liệu và cùng số luồng. Đo cả throughput lẫn tail latency; một cấu trúc có throughput đọc cao vẫn có thể tạo độ trễ ghi lớn khi list dài.

## Kiểm thử semantics snapshot và giới hạn sửa đổi

Các kiểm thử nên xác nhận chính sách snapshot, khả năng đọc đồng thời và việc iterator không hỗ trợ chỉnh sửa.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Tạo iterator rồi thêm phần tử | Iterator cũ không thấy phần tử mới. |
| Tạo iterator rồi xóa phần tử | Iterator cũ vẫn có thể trả phần tử đã bị xóa khỏi list hiện tại. |
| Tạo iterator mới sau cập nhật | Iterator mới thấy trạng thái list tại thời điểm tạo. |
| Ghi trong lúc iterator đang duyệt | Iterator snapshot tiếp tục mà không ném `ConcurrentModificationException` chỉ vì thay đổi đó. |
| Gọi `iterator.remove()` | Ném `UnsupportedOperationException`. |
| Gọi `ListIterator.set()` hoặc `add()` | Ném `UnsupportedOperationException`. |
| Thêm cùng phần tử bằng `addIfAbsent` | Chỉ thêm nếu chưa có phần tử bằng nhau theo `equals()`. |
| Phần tử mutable thay đổi trạng thái | Snapshot vẫn tham chiếu đối tượng đó; trạng thái bên trong cần đồng bộ riêng. |

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import java.util.Iterator;
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class CopyOnWriteArrayListTest {
    @Test
    void iteratorKeepsSnapshotAfterAddAndRemove() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> oldIterator = values.iterator();

        values.add("D");
        values.remove("B");

        assertEquals(Arrays.asList("A", "B", "C"), drain(oldIterator));
        assertEquals(Arrays.asList("A", "C", "D"), values);
    }

    @Test
    void iteratorMutationIsUnsupported() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();
        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void listIteratorMutationIsUnsupported() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(UnsupportedOperationException.class, () -> iterator.add("C"));
        assertEquals("A", iterator.next());
        assertThrows(UnsupportedOperationException.class, () -> iterator.set("A2"));
    }

    @Test
    void addIfAbsentUsesEquality() {
        CopyOnWriteArrayList<String> values = new CopyOnWriteArrayList<>();

        assertEquals(true, values.addIfAbsent(new String("listener")));
        assertEquals(false, values.addIfAbsent(new String("listener")));
        assertEquals(1, values.size());
    }

    private static <T> java.util.List<T> drain(Iterator<T> iterator) {
        java.util.List<T> result = new java.util.ArrayList<>();
        while (iterator.hasNext()) {
            result.add(iterator.next());
        }
        return result;
    }
}
```

Các kiểm thử trên chạy trong một luồng để xác nhận hợp đồng snapshot. Kiểm thử đa luồng cần dùng đồng bộ hóa rõ ràng như latch/barrier để điều khiển thứ tự sự kiện; tránh dùng `Thread.sleep()` để giả định một luồng đã chạy đến một điểm cụ thể.

## Quy tắc quyết định

Có thể dùng các câu hỏi sau trước khi chọn `CopyOnWriteArrayList`:

1. Đọc và duyệt có thường xuyên hơn ghi nhiều lần không?
2. Kích thước danh sách có đủ nhỏ để sao chép toàn bộ mảng khi ghi không?
3. Ứng dụng có chấp nhận iterator tiếp tục thấy snapshot cũ không?
4. Có chấp nhận việc iterator không hỗ trợ `remove`, `set` và `add` không?
5. Các phần tử có bất biến hoặc có cơ chế đồng bộ riêng không?
6. Số liệu benchmark có xác nhận chi phí ghi và allocation nằm trong ngân sách không?

Nếu câu trả lời cho các câu hỏi trên phù hợp, `CopyOnWriteArrayList` có thể đơn giản hóa việc duyệt đồng thời. Nếu cập nhật thường xuyên, list lớn, cần iterator nhìn thấy dữ liệu mới hoặc cần sửa đổi qua iterator, hãy cân nhắc `ArrayList` có khóa, synchronized list hoặc cấu trúc đồng thời khác đúng với ngữ nghĩa dữ liệu.

## Kết luận

`CopyOnWriteArrayList` chuyển chi phí từ đọc sang ghi. Đọc theo chỉ số và tạo snapshot iterator thường rẻ; mỗi lần thay đổi danh sách phải tạo mảng mới, sao chép tham chiếu và tạo áp lực cấp phát/GC. Iterator giữ snapshot tại thời điểm tạo, không ném `ConcurrentModificationException` chỉ vì list thay đổi, nhưng không nhìn thấy cập nhật mới và không hỗ trợ chỉnh sửa qua iterator. Cấu trúc này phù hợp với danh sách nhỏ hoặc vừa, đọc và duyệt rất thường xuyên, cập nhật hiếm; quyết định cuối cùng nên dựa trên semantics snapshot và số liệu benchmark của workload thực tế.
