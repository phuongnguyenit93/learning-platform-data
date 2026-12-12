# CopyOnWriteArrayList: iterator duyệt ảnh chụp tại lúc tạo

*Chương: Duyệt đồng thời và lựa chọn chính sách nhất quán*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator giúp mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Khi nhiều luồng cùng đọc và cập nhật một collection, thiết kế iterator cần xác định rõ lượt duyệt nhìn thấy trạng thái dữ liệu nào. `CopyOnWriteArrayList<E>` chọn chính sách **snapshot iterator**: mỗi iterator duyệt mảng phần tử tại thời điểm iterator được tạo, bất kể danh sách thay đổi sau đó.

Chính sách này phù hợp với danh sách được đọc thường xuyên nhưng ít cập nhật, chẳng hạn danh sách listener, observer hoặc cấu hình cần được đọc ổn định. Đổi lại, thao tác ghi tạo bản sao mảng, có chi phí thời gian và bộ nhớ. Hiểu chính xác ảnh chụp bao gồm những gì, khi nào nó được tạo và vòng đời của nó ra sao giúp chọn collection phù hợp.

Các đoạn mã Java dưới đây minh họa từng tình huống độc lập; phần khai báo `import` được lược bỏ khi không ảnh hưởng đến nội dung. `List.of(...)` yêu cầu Java 9 trở lên.

## 1. Copy-on-write là gì?

`CopyOnWriteArrayList` là một triển khai `List` an toàn cho truy cập đồng thời. Ý tưởng copy-on-write (sao chép khi ghi) là giữ một mảng chứa các tham chiếu phần tử. Khi có thao tác thay đổi danh sách, implementation tạo mảng mới chứa trạng thái đã cập nhật rồi công bố mảng đó. Các lượt đọc đang sử dụng mảng cũ vẫn có thể tiếp tục đọc mà không bị thay đổi cấu trúc dưới chân.

Ở mức khái niệm:

1. Danh sách hiện tại tham chiếu đến mảng `A`.
2. Một luồng tạo iterator; iterator giữ tham chiếu đến `A`.
3. Luồng khác thêm, xóa hoặc thay thế phần tử. Danh sách tạo mảng mới `B` và chuyển trạng thái hiện tại sang `B`.
4. Iterator cũ tiếp tục đọc `A`; iterator được tạo sau khi cập nhật sẽ đọc `B`.

```mermaid
flowchart TD
    List["CopyOnWriteArrayList"] -->|"tại thời điểm t0"| A["Mảng A: [A, B]"]
    Old["Iterator cũ"] -->|"giữ snapshot A"| A
    Write["Luồng ghi: add(C)"] --> Copy["Tạo mảng mới B"]
    Copy --> B["Mảng B: [A, B, C]"]
    List -->|"sau cập nhật"| B
    New["Iterator mới"] -->|"giữ snapshot B"| B
```

Điểm cốt lõi là iterator không liên tục hỏi danh sách hiện tại để lấy từng phần tử. Nó giữ ảnh chụp được chọn khi gọi `iterator()`.

## 2. Iterator chụp trạng thái ngay khi được tạo

Ví dụ sau cho thấy iterator vẫn đọc các phần tử cũ dù danh sách bị thay đổi trước khi iterator bắt đầu gọi `next()`:

```java
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>(List.of("An", "Bình"));

Iterator<String> oldSnapshot = names.iterator(); // snapshot: [An, Bình]

names.add("Chi");
names.remove("An");

while (oldSnapshot.hasNext()) {
    System.out.println(oldSnapshot.next());
}
// An
// Bình

System.out.println(names); // [Bình, Chi]
```

Thời điểm tạo iterator là ranh giới của snapshot. Những cập nhật sau thời điểm đó không làm thay đổi tập phần tử mà iterator cũ sẽ duyệt. Nếu tạo iterator mới sau các cập nhật, iterator mới sẽ thấy trạng thái hiện tại `[Bình, Chi]`.

Điều này cũng đúng khi danh sách bị xóa toàn bộ sau khi iterator đã được tạo:

```java
CopyOnWriteArrayList<Integer> values =
    new CopyOnWriteArrayList<>(List.of(10, 20, 30));

Iterator<Integer> cursor = values.iterator();
values.clear();

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}
// 10, 20, 30

System.out.println(values.size()); // 0
```

Iterator tiếp tục đọc ảnh chụp cũ, trong khi danh sách hiện tại đã rỗng. Đây là hành vi có chủ đích, không phải dữ liệu cũ bị khôi phục vào collection.

## 3. Nhiều iterator có thể giữ các snapshot khác nhau

Mỗi lần gọi `iterator()` tạo một lượt duyệt gắn với trạng thái mảng tại thời điểm gọi. Vì vậy, hai iterator của cùng một danh sách có thể nhìn thấy hai phiên bản khác nhau:

```java
CopyOnWriteArrayList<String> states =
    new CopyOnWriteArrayList<>(List.of("draft", "review"));

Iterator<String> first = states.iterator(); // [draft, review]

states.add("approved");
Iterator<String> second = states.iterator(); // [draft, review, approved]

states.remove("draft");

System.out.println(toList(first));  // [draft, review]
System.out.println(toList(second)); // [draft, review, approved]
System.out.println(states);         // [review, approved]
```

Trong ví dụ, `toList` chỉ là hàm trợ giúp chuyển iterator thành danh sách:

```java
static <E> List<E> toList(Iterator<E> iterator) {
    List<E> result = new ArrayList<>();
    iterator.forEachRemaining(result::add);
    return result;
}
```

`first` giữ snapshot đầu tiên; `second` giữ snapshot sau lần thêm `approved`. Lần xóa `draft` tiếp theo tạo trạng thái mảng mới cho danh sách, nhưng không thay đổi hai snapshot đã tồn tại.

## 4. Snapshot iterator không ném ConcurrentModificationException do cập nhật danh sách

Iterator của các collection thông thường như `ArrayList` thường fail-fast khi phát hiện thay đổi cấu trúc ngoài iterator. `CopyOnWriteArrayList` sử dụng chính sách snapshot nên iterator của nó không cần phát hiện những thay đổi đó để tiếp tục duyệt.

```java
CopyOnWriteArrayList<String> tasks =
    new CopyOnWriteArrayList<>(List.of("one", "two", "three"));

for (String task : tasks) {
    if (task.equals("one")) {
        tasks.add("four");
        tasks.remove("two");
    }
    System.out.println(task);
}
// one
// two
// three

System.out.println(tasks); // [one, three, four]
```

Vòng `for-each` sử dụng iterator được tạo lúc bắt đầu vòng lặp. Iterator vẫn duyệt `[one, two, three]`; phần tử `four` được thêm sau đó chỉ xuất hiện trong những lượt duyệt mới. Phần tử `two` đã bị xóa khỏi danh sách hiện tại nhưng vẫn có trong snapshot đang được duyệt.

Không nên diễn giải điều này thành “mọi thao tác trên `CopyOnWriteArrayList` không thể ném ngoại lệ”. Snapshot iterator tránh `ConcurrentModificationException` do các cập nhật cấu trúc của danh sách; mã bên trong vòng lặp vẫn có thể ném ngoại lệ riêng, và các thao tác không hợp lệ vẫn có thể bị từ chối.

## 5. Iterator của CopyOnWriteArrayList không hỗ trợ sửa đổi

Iterator và `ListIterator` của `CopyOnWriteArrayList` là iterator chỉ đọc đối với cấu trúc danh sách. Các phương thức sửa đổi như `remove()`, `set()` và `add()` ném `UnsupportedOperationException`.

```java
CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>(List.of("Lan", "Minh"));

Iterator<String> cursor = names.iterator();
System.out.println(cursor.next()); // Lan

cursor.remove(); // UnsupportedOperationException
```

Nếu cần thay đổi danh sách, hãy gọi phương thức trên chính collection:

```java
names.add("Hoa");
names.remove("Minh");
names.set(0, "Lan Anh");
```

Những lời gọi này tạo trạng thái mảng mới cho danh sách. Iterator đã được tạo trước đó vẫn giữ snapshot cũ. Iterator mới sẽ đọc trạng thái sau cập nhật.

Không cố dùng `Iterator.remove()` để loại bỏ phần tử trong lượt snapshot. Nếu yêu cầu nghiệp vụ là “duyệt ảnh chụp rồi xóa các phần tử thỏa điều kiện khỏi danh sách hiện tại”, hãy ghi nhận các phần tử cần xóa trong lượt duyệt, sau đó gọi thao tác xóa trên collection hoặc dùng phương thức phù hợp. Cần xác định cách xử lý nếu danh sách đã thay đổi thêm trong thời gian đó.

## 6. Snapshot là bản sao cấu trúc nông

Snapshot của `CopyOnWriteArrayList` giữ mảng tham chiếu phần tử tại thời điểm tạo iterator. Nó không tự sao chép sâu từng đối tượng nằm trong danh sách.

```java
final class Setting {
    private volatile String value;

    Setting(String value) {
        this.value = value;
    }

    String getValue() {
        return value;
    }

    void setValue(String value) {
        this.value = value;
    }
}

CopyOnWriteArrayList<Setting> settings = new CopyOnWriteArrayList<>();
Setting mode = new Setting("safe");
settings.add(mode);

Iterator<Setting> cursor = settings.iterator(); // giữ tham chiếu đến mode
mode.setValue("fast");

System.out.println(cursor.next().getValue()); // fast
```

Iterator vẫn trả về cùng đối tượng `Setting`. Thay đổi trường `value` của đối tượng được chia sẻ có thể được quan sát qua tham chiếu đó. Trường `volatile` trong ví dụ giúp minh họa việc công bố và đọc giá trị mới của chính đối tượng; nó không phải tính năng tự động của `CopyOnWriteArrayList`.

Nếu thay thế đối tượng ở vị trí đó bằng một đối tượng mới sau khi iterator được tạo, iterator cũ vẫn giữ tham chiếu đến đối tượng cũ:

```java
Setting replacement = new Setting("strict");
settings.set(0, replacement);

// cursor cũ vẫn trả về mode; iterator mới trả về replacement.
```

Vì vậy cần phân biệt:

- **Snapshot cấu trúc:** iterator giữ tập tham chiếu phần tử tại thời điểm tạo.
- **Trạng thái đối tượng:** các đối tượng mutable được tham chiếu vẫn có thể thay đổi theo cơ chế đồng bộ riêng.
- **Thay thế tham chiếu trong danh sách:** iterator cũ tiếp tục giữ tham chiếu cũ, iterator mới thấy tham chiếu mới.

Nếu ứng dụng cần một ảnh chụp bất biến cả về cấu trúc lẫn giá trị, hãy lưu các phần tử bất biến hoặc tạo bản sao giá trị riêng trước khi duyệt. `CopyOnWriteArrayList` tự nó chỉ bảo vệ cấu trúc mảng tham chiếu.

## 7. An toàn luồng và bảo đảm công bố phần tử

`CopyOnWriteArrayList` hỗ trợ nhiều luồng cùng truy cập danh sách mà không cần client tự khóa mỗi thao tác đọc hoặc ghi riêng lẻ. Các thao tác ghi được phối hợp để tạo và công bố mảng mới; các lượt đọc lấy trạng thái mảng đã công bố.

API cũng quy định một hiệu ứng nhất quán bộ nhớ quan trọng: hành động trong một luồng xảy ra trước khi đặt một đối tượng vào `CopyOnWriteArrayList` sẽ *happens-before* các hành động sau đó trong luồng khác khi luồng đó truy cập hoặc gỡ chính phần tử ấy khỏi danh sách.

Ví dụ, một luồng có thể khởi tạo các trường của đối tượng trước khi thêm nó vào danh sách; luồng khác đọc phần tử từ danh sách sẽ có bảo đảm công bố các thao tác xảy ra trước khi thêm. Tuy nhiên, nếu đối tượng tiếp tục bị sửa đổi sau khi đã thêm, những cập nhật sau đó cần cơ chế đồng bộ riêng như `volatile`, `Atomic*`, khóa hoặc kiểu bất biến.

Thread-safe collection không tự biến các đối tượng phần tử thành thread-safe. Nó cũng không làm một chuỗi nhiều thao tác nghiệp vụ trở thành giao dịch nguyên tử. Nếu cần kiểm tra rồi cập nhật dựa trên trạng thái hiện tại, hãy dùng thao tác nguyên tử phù hợp hoặc khóa ở mức nghiệp vụ.

## 8. Chi phí đọc và ghi

Lợi ích snapshot đi kèm chi phí copy-on-write. Khi danh sách có `n` phần tử, một thao tác thay đổi thường phải tạo mảng mới và sao chép khoảng `n` tham chiếu.

| Hoạt động | Đặc điểm chi phí thường gặp |
|---|---|
| Tạo iterator | O(1) để lấy và giữ tham chiếu snapshot |
| Duyệt `n` phần tử | O(n) |
| Đọc theo chỉ số | O(1) |
| Thêm một phần tử | O(n) do tạo mảng mới |
| Xóa hoặc thay thế phần tử | O(n) do tạo mảng mới |
| Nhiều thao tác ghi riêng lẻ | Có thể tạo nhiều bản sao mảng |

Đây là đặc điểm hiệu năng điển hình của cấu trúc copy-on-write; chi phí thực tế còn phụ thuộc kích thước danh sách, bộ cấp phát bộ nhớ và cách sử dụng API. Nếu cần thêm nhiều phần tử cùng lúc, `addAll` thường hiệu quả hơn việc gọi `add` lặp lại vì có thể thực hiện cập nhật theo lô.

Ngoài chi phí sao chép khi ghi, snapshot cũ có thể giữ mảng cũ còn sống trong bộ nhớ. Nếu iterator tồn tại lâu trong khi danh sách liên tục thay đổi, các mảng cũ mà iterator giữ tham chiếu chưa thể được thu hồi. Tránh giữ iterator snapshot lâu hơn thời gian cần thiết.

## 9. Khi nào nên dùng CopyOnWriteArrayList?

Collection này phù hợp khi:

- Số lượt đọc và duyệt lớn hơn nhiều so với số lần cập nhật.
- Danh sách thường nhỏ hoặc vừa, và chi phí sao chép mảng khi ghi chấp nhận được.
- Người đọc cần duyệt ổn định trong khi luồng khác thêm hoặc xóa phần tử.
- Việc phần tử mới chỉ xuất hiện ở lượt duyệt tiếp theo là hành vi phù hợp với nghiệp vụ.
- Muốn tránh khóa phía client trong lúc duyệt và tránh iterator fail-fast khi danh sách được cập nhật.

Một ví dụ điển hình là danh sách listener của một event dispatcher:

```java
final class EventBus {
    private final CopyOnWriteArrayList<Consumer<String>> listeners =
        new CopyOnWriteArrayList<>();

    public void subscribe(Consumer<String> listener) {
        listeners.addIfAbsent(listener);
    }

    public void unsubscribe(Consumer<String> listener) {
        listeners.remove(listener);
    }

    public void publish(String event) {
        for (Consumer<String> listener : listeners) {
            listener.accept(event);
        }
    }
}
```

Khi `publish` bắt đầu, vòng lặp tạo iterator snapshot. Listener được đăng ký sau thời điểm đó sẽ nhận sự kiện ở lần publish tiếp theo. Listener bị gỡ sau thời điểm snapshot có thể vẫn được gọi trong lượt publish hiện tại. Hợp đồng này thường dễ dự đoán hơn việc thay đổi danh sách listener ngay trong lúc đang thông báo.

## 10. Khi nào không nên dùng?

Tránh `CopyOnWriteArrayList` khi:

- Danh sách lớn và được cập nhật thường xuyên.
- Có nhiều thao tác thêm/xóa riêng lẻ với tần suất cao.
- Ứng dụng cần iterator nhìn thấy các cập nhật mới ngay trong lượt duyệt hiện tại.
- Cần xóa hoặc thay thế phần tử thông qua iterator.
- Bộ nhớ có giới hạn và nhiều iterator snapshot có thể tồn tại lâu.
- Cần một giao dịch nguyên tử trên nhiều phần tử hoặc cần đồng bộ trạng thái mutable bên trong từng phần tử.

Trong những trường hợp đó, cân nhắc `Collections.synchronizedList`, cấu trúc đồng thời khác như `ConcurrentLinkedQueue`, hoặc thiết kế dữ liệu bất biến/snapshot ở cấp ứng dụng. Mỗi lựa chọn có hợp đồng thứ tự, nhất quán và chi phí riêng; không có một collection thay thế phù hợp cho mọi trường hợp.

## 11. So sánh các chính sách iterator

| Loại iterator | Khi collection thay đổi ngoài iterator | Có thấy cập nhật sau lúc tạo? | Đặc điểm |
|---|---|---|---|
| Fail-fast, ví dụ `ArrayList` | Có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc | Không có snapshot; việc tiếp tục có thể bị từ chối | Hỗ trợ phát hiện lỗi theo best-effort |
| Weakly consistent, ví dụ iterator của `ConcurrentHashMap` | Tiếp tục duyệt theo hợp đồng của collection đồng thời | Có thể thấy một phần cập nhật | Không đại diện ảnh chụp nguyên tử |
| Snapshot, ví dụ `CopyOnWriteArrayList` | Tiếp tục duyệt mảng đã chụp | Không | Lượt duyệt ổn định; ghi tốn chi phí sao chép |

Chọn chính sách dựa trên câu hỏi nghiệp vụ: lượt duyệt cần nhìn dữ liệu tại thời điểm nào, cập nhật có thường xuyên không, và người đọc có chấp nhận bỏ qua thay đổi mới cho đến lượt sau hay không.

## 12. Kiểm thử hành vi snapshot

Kiểm thử quan trọng nhất là tạo iterator, thay đổi danh sách, rồi xác minh iterator cũ vẫn trả trạng thái ban đầu trong khi iterator mới thấy trạng thái mới.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;

class CopyOnWriteArrayListSnapshotTest {
    @Test
    void iteratorKeepsSnapshotCapturedAtCreation() {
        CopyOnWriteArrayList<String> source =
            new CopyOnWriteArrayList<>(List.of("A", "B"));

        Iterator<String> oldIterator = source.iterator();
        source.add("C");
        source.remove("A");

        List<String> oldValues = new ArrayList<>();
        oldIterator.forEachRemaining(oldValues::add);

        assertEquals(List.of("A", "B"), oldValues);
        assertEquals(List.of("B", "C"), source);
    }

    @Test
    void iteratorCreatedAfterUpdateSeesNewState() {
        CopyOnWriteArrayList<Integer> source =
            new CopyOnWriteArrayList<>(List.of(1, 2));

        Iterator<Integer> before = source.iterator();
        source.add(3);
        Iterator<Integer> after = source.iterator();

        List<Integer> beforeValues = new ArrayList<>();
        List<Integer> afterValues = new ArrayList<>();
        before.forEachRemaining(beforeValues::add);
        after.forEachRemaining(afterValues::add);

        assertEquals(List.of(1, 2), beforeValues);
        assertEquals(List.of(1, 2, 3), afterValues);
    }

    @Test
    void snapshotIteratorDoesNotSupportRemove() {
        CopyOnWriteArrayList<String> source =
            new CopyOnWriteArrayList<>(List.of("A"));
        Iterator<String> cursor = source.iterator();

        assertEquals("A", cursor.next());
        assertThrows(UnsupportedOperationException.class, cursor::remove);
        assertEquals(List.of("A"), source);
    }
}
```

Các test này không cần tạo nhiều luồng thật để xác minh quy tắc snapshot. Chúng kiểm tra trực tiếp mốc thời gian tạo iterator và tác động của các cập nhật sau đó. Kiểm thử đồng thời nhiều luồng nên bổ sung riêng nếu ứng dụng có yêu cầu về thứ tự, độ trễ hoặc tính nguyên tử của thao tác nghiệp vụ.

## 13. Các trường hợp biên cần kiểm tra

| Trường hợp | Hành vi cần xác minh |
|---|---|
| Danh sách rỗng khi tạo iterator | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |
| Thêm phần tử sau khi tạo iterator | Iterator cũ không thấy phần tử mới; iterator mới thấy |
| Xóa phần tử sau khi tạo iterator | Iterator cũ vẫn có thể trả phần tử trong snapshot; danh sách hiện tại không còn phần tử đó |
| Gọi `set()` sau khi tạo iterator | Iterator cũ giữ tham chiếu phần tử cũ tại vị trí đó; iterator mới thấy tham chiếu thay thế |
| Xóa toàn bộ danh sách | Iterator cũ vẫn duyệt snapshot; iterator mới thấy danh sách rỗng |
| Tạo hai iterator ở hai thời điểm | Mỗi iterator giữ snapshot tương ứng với thời điểm tạo |
| Gọi `remove()`, `set()` hoặc `add()` qua iterator | Ném `UnsupportedOperationException` |
| Phần tử là đối tượng mutable | Snapshot không sao chép sâu trạng thái đối tượng |
| Iterator tồn tại lâu | Mảng snapshot cũ có thể còn được giữ trong bộ nhớ |
| Nhiều luồng cập nhật danh sách | Các thao tác collection được hỗ trợ an toàn luồng; logic nghiệp vụ và trạng thái phần tử vẫn cần xem xét riêng |

## Kết luận

Iterator của `CopyOnWriteArrayList` giữ ảnh chụp mảng tại đúng thời điểm gọi `iterator()`. Thêm, xóa hoặc thay thế phần tử sau đó tạo trạng thái mới cho danh sách nhưng không làm thay đổi lượt duyệt đã bắt đầu; iterator cũ không hỗ trợ `remove`, `set` hoặc `add`. Cơ chế này phù hợp với collection đọc nhiều, ghi ít và cần lượt duyệt ổn định, nhưng mỗi lần ghi phải sao chép mảng và snapshot chỉ nông đối với các đối tượng phần tử. Hãy chọn `CopyOnWriteArrayList` khi chi phí ghi và độ trễ cập nhật được chấp nhận để đổi lấy cách duyệt snapshot đơn giản, an toàn cho truy cập đồng thời.
