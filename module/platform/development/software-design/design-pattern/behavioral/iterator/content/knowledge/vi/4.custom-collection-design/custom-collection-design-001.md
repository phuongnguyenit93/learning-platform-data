# Xác định hành vi duyệt từ yêu cầu của tập hợp miền nghiệp vụ

Khi thiết kế một tập hợp tùy chỉnh, câu hỏi đầu tiên không phải là nên dùng `ArrayList`, `LinkedList` hay cây. Trước hết cần xác định **người sử dụng mong đợi nhìn thấy phần tử nào, theo thứ tự nào và trong khoảng thời gian nào**. Những yêu cầu miền nghiệp vụ đó quyết định hợp đồng của iterator. Sau khi hợp đồng rõ ràng, ta mới chọn cấu trúc lưu trữ và cách triển khai `Iterator<E>` phù hợp.

Trong mẫu Iterator, aggregate che giấu dữ liệu nội bộ và cung cấp điểm bắt đầu lượt duyệt. Với Java, một tập hợp miền nghiệp vụ thường triển khai `Iterable<E>` để cung cấp `Iterator<E>`. Mục tiêu là để client duyệt dữ liệu qua một hợp đồng ổn định, trong khi tập hợp vẫn giữ quyền kiểm soát thứ tự, phạm vi phần tử và chính sách thay đổi dữ liệu.

## Mục tiêu

Sau bài học, bạn có thể:

- Chuyển yêu cầu nghiệp vụ thành quy tắc duyệt có thể kiểm tra được.
- Xác định phạm vi phần tử, thứ tự, thời điểm chụp dữ liệu và quyền sửa đổi của iterator.
- Chọn giữa iterator ủy quyền, iterator tùy chỉnh, snapshot iterator và các kiểu duyệt chuyên biệt.
- Thiết kế một collection miền nghiệp vụ bằng `Iterable<E>` mà không để lộ cấu trúc lưu trữ.
- Viết kiểm thử cho thứ tự, phần tử biên, iterator độc lập và thay đổi collection trong lúc duyệt.

## Bắt đầu từ câu hỏi nghiệp vụ

Một yêu cầu như “cho phép duyệt hàng đợi phê duyệt” chưa đủ để triển khai. Cần làm rõ ý nghĩa của từ *duyệt*. Người dùng muốn xem các yêu cầu đang chờ theo thứ tự tiếp nhận? Có muốn lượt xem đang mở tự động xuất hiện yêu cầu mới? Việc xem có làm mất yêu cầu khỏi hàng đợi không? Client có được xóa phần tử thông qua iterator không?

Hãy chuyển yêu cầu thành các quyết định cụ thể:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ quyết định |
|---|---|---|
| Phạm vi phần tử | Phần tử nào thuộc lượt duyệt? | Chỉ các yêu cầu hiện đang chờ xử lý |
| Thứ tự | Phần tử xuất hiện theo thứ tự nào? | FIFO: yêu cầu vào trước được duyệt trước |
| Thời điểm dữ liệu | Lượt duyệt nhìn thấy dữ liệu tại thời điểm nào? | Chụp danh sách khi gọi `iterator()` |
| Thay đổi trong lúc duyệt | Thêm hoặc lấy phần tử khỏi tập hợp có ảnh hưởng lượt duyệt đang chạy không? | Lượt duyệt hiện tại giữ nguyên snapshot |
| Quyền sửa đổi | Client có thể xóa hoặc thêm qua iterator không? | Iterator chỉ đọc; thay đổi qua phương thức miền nghiệp vụ |
| Nhiều lượt duyệt | Hai client có chia sẻ vị trí hiện tại không? | Mỗi lần gọi `iterator()` tạo trạng thái độc lập |
| Kết thúc | Khi hết phần tử, thao tác tiếp theo có hành vi gì? | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |

Các quyết định này là một phần của API. Nếu không ghi rõ, hai client có thể hiểu khác nhau về cùng một tập hợp: một client coi việc duyệt là xem danh sách, client khác lại vô tình làm thay đổi dữ liệu nghiệp vụ.

## Phân biệt duyệt với thao tác nghiệp vụ

Không phải mọi collection đều nên cho phép client sửa dữ liệu qua iterator. Với một hàng đợi phê duyệt, việc lấy yêu cầu kế tiếp là hành động nghiệp vụ có ý nghĩa: yêu cầu rời khỏi hàng đợi và chuyển sang bước xử lý. Hành động đó nên được biểu diễn bằng `dequeue()` hoặc `claimNext()`, thay vì ẩn trong `Iterator.remove()`.

Tương tự, việc duyệt để hiển thị danh sách hoặc tạo báo cáo thường không được làm thay đổi tập hợp. Tách thao tác đọc khỏi thao tác chuyển trạng thái giúp API diễn đạt đúng ý nghĩa miền nghiệp vụ và giúp kiểm thử dễ xác định hơn.

Một số ví dụ về cách diễn đạt:

- “Xem tất cả yêu cầu đang chờ theo thứ tự tiếp nhận” → iterator đọc theo FIFO.
- “Nhận yêu cầu tiếp theo để xử lý” → phương thức nghiệp vụ lấy và loại phần tử đầu hàng đợi.
- “Xem lịch sử theo thời gian phát sinh” → iterator theo thứ tự thời gian, có quy tắc phụ để xử lý các sự kiện cùng thời điểm.
- “Duyệt các nút con theo chiều sâu” → iterator chuyên biệt theo thứ tự preorder hoặc postorder.
- “Duyệt các mục đang hoạt động” → một view hoặc phương thức duyệt có tên nêu rõ bộ lọc, tránh âm thầm bỏ phần tử trong iterator mặc định.

## Chọn thứ tự và phạm vi phần tử

Thứ tự duyệt phải xuất phát từ quy tắc miền nghiệp vụ, không nên phụ thuộc tình cờ vào cấu trúc lưu trữ. `HashSet` không cam kết thứ tự lặp ổn định. Nếu yêu cầu là thứ tự thêm vào, có thể dùng `LinkedHashSet` hoặc một cấu trúc tương đương. Nếu yêu cầu là thứ tự theo thời điểm, cần xác định cách xử lý hai phần tử có cùng thời điểm, chẳng hạn dùng thêm số thứ tự hoặc mã định danh làm khóa phụ.

| Yêu cầu miền | Hành vi duyệt phù hợp | Lựa chọn triển khai có thể cân nhắc |
|---|---|---|
| Theo thứ tự tiếp nhận | FIFO, giữ thứ tự chèn | `ArrayDeque`, `LinkedHashMap`, hoặc danh sách có kiểm soát |
| Theo độ ưu tiên | Ưu tiên cao trước; quy tắc phụ rõ ràng khi bằng nhau | Heap hoặc bản sao được sắp xếp theo comparator |
| Theo thời gian | Tăng dần hoặc giảm dần theo timestamp | Danh sách đã sắp xếp hoặc snapshot được sắp xếp |
| Không quan tâm thứ tự | Mỗi phần tử đúng một lần, thứ tự không được hứa hẹn | `HashSet` hoặc cấu trúc phù hợp khác |
| Duyệt cây theo quy tắc cụ thể | Preorder, inorder, postorder hoặc breadth-first | Iterator giữ stack hoặc queue các nút cần thăm |
| Chỉ một nhóm phần tử | Phạm vi được lọc và có tên rõ nghĩa | Phương thức trả `Iterable<E>`/`Iterator<E>` riêng hoặc view |

Nếu thứ tự là một phần của hợp đồng, hãy viết nó thành câu có thể kiểm tra, ví dụ: “các yêu cầu được trả theo thứ tự thời điểm tiếp nhận tăng dần; nếu trùng thời điểm thì mã yêu cầu tăng dần”. Một câu như vậy tránh kết quả thay đổi giữa các lần chạy do thứ tự của cấu trúc lưu trữ không được bảo đảm.

## Chọn snapshot, live hay fail-fast

Một quyết định quan trọng khác là thời điểm xác định tập phần tử của iterator.

| Chính sách | Lượt duyệt quan sát điều gì? | Phù hợp khi | Chi phí hoặc giới hạn |
|---|---|---|---|
| Snapshot | Tập phần tử được sao chép tại thời điểm gọi `iterator()` | Báo cáo, màn hình xem danh sách hoặc lượt duyệt cần ổn định | Tốn thời gian và bộ nhớ O(n) để tạo bản sao |
| Live | Đọc trực tiếp trạng thái collection khi đi tiếp | Nguồn dữ liệu lớn hoặc API có quy tắc cập nhật trực tiếp rõ ràng | Phải định nghĩa chính xác tác động của thay đổi trong lúc duyệt |
| Fail-fast | Iterator phát hiện một số thay đổi cấu trúc ngoài iterator và có thể ném `ConcurrentModificationException` | Muốn phát hiện lỗi lập trình khi client sửa collection sai cách | Cơ chế best-effort; không phải khóa đồng bộ hay bảo đảm an toàn luồng |
| Weakly consistent / concurrent | Iterator có thể quan sát trạng thái đồng thời theo hợp đồng của collection chuyên dụng | Hệ thống cần đọc khi nhiều luồng cập nhật | Kết quả phụ thuộc hợp đồng cụ thể; không nên giả định snapshot tuyệt đối |

Không có một chính sách tốt cho mọi miền nghiệp vụ. Ví dụ, một lượt duyệt lịch sử kiểm toán thường cần thứ tự và tập sự kiện ổn định. Một luồng dữ liệu rất lớn có thể cần đọc lười để tránh sao chép toàn bộ. Một collection chỉ dùng trong một luồng có thể chấp nhận iterator fail-fast của collection chuẩn.

Snapshot của một danh sách tham chiếu thường là **bản sao nông**: việc thêm hoặc xóa phần tử khỏi collection gốc không làm thay đổi danh sách snapshot, nhưng các đối tượng phần tử vẫn là cùng tham chiếu. Nếu client sửa trạng thái của một đối tượng, iterator snapshot vẫn có thể nhìn thấy thay đổi đó. Nếu nghiệp vụ yêu cầu ảnh chụp bất biến cả nội dung đối tượng, cần dùng đối tượng giá trị bất biến hoặc tạo bản sao sâu theo quy tắc miền.

## Ví dụ: hàng đợi yêu cầu phê duyệt

Giả sử ứng dụng có một hàng đợi yêu cầu phê duyệt. Trao đổi với nghiệp vụ cho thấy các quy tắc sau:

1. Chỉ yêu cầu đang chờ được lưu trong hàng đợi.
2. Mỗi yêu cầu có một `id` duy nhất; không chấp nhận `null` hoặc hai yêu cầu trùng mã.
3. Thứ tự là FIFO theo thời điểm thêm vào.
4. Duyệt chỉ để đọc. Việc lấy yêu cầu ra xử lý phải gọi `dequeue()`.
5. Iterator chụp danh sách tại thời điểm được tạo. Yêu cầu được thêm hoặc lấy ra sau đó không làm thay đổi lượt duyệt đang chạy.
6. Mỗi lời gọi `iterator()` tạo một cursor độc lập.

Các quy tắc này gợi ý một `LinkedHashMap` để giữ thứ tự chèn và bảo đảm mã định danh duy nhất. `iterator()` tạo snapshot các giá trị rồi duyệt bản sao đó. Phần triển khai dưới đây dùng Java 17:

```java
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;

record ApprovalRequest(String id, String title) {
    ApprovalRequest {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id không được để trống");
        }
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title không được để trống");
        }
    }
}

final class ApprovalQueue implements Iterable<ApprovalRequest> {
    private final Map<String, ApprovalRequest> pending = new LinkedHashMap<>();

    public void enqueue(ApprovalRequest request) {
        Objects.requireNonNull(request, "request");
        if (pending.containsKey(request.id())) {
            throw new IllegalArgumentException("id đã có trong hàng đợi: " + request.id());
        }
        pending.put(request.id(), request);
    }

    public Optional<ApprovalRequest> dequeue() {
        Iterator<Map.Entry<String, ApprovalRequest>> entries =
                pending.entrySet().iterator();
        if (!entries.hasNext()) {
            return Optional.empty();
        }

        ApprovalRequest first = entries.next().getValue();
        entries.remove();
        return Optional.of(first);
    }

    public int size() {
        return pending.size();
    }

    @Override
    public Iterator<ApprovalRequest> iterator() {
        List<ApprovalRequest> snapshot = List.copyOf(pending.values());
        return new Iterator<>() {
            private int cursor;

            @Override
            public boolean hasNext() {
                return cursor < snapshot.size();
            }

            @Override
            public ApprovalRequest next() {
                if (!hasNext()) {
                    throw new NoSuchElementException("Hết yêu cầu trong lượt duyệt");
                }
                return snapshot.get(cursor++);
            }
        };
    }
}
```

Điểm đáng chú ý trong thiết kế:

- `LinkedHashMap` giữ thứ tự chèn, còn khóa `id` giúp kiểm tra tính duy nhất. Thứ tự FIFO là quyết định nghiệp vụ được thực thi bởi lựa chọn cấu trúc này.
- `enqueue()` và `dequeue()` là thao tác nghiệp vụ riêng. Client không cần biết collection đang dùng map.
- `iterator()` tạo `List.copyOf(...)` ở thời điểm gọi. Danh sách snapshot không thể bị sửa thông qua iterator; `remove()` mặc định của `Iterator` ném `UnsupportedOperationException`.
- Mỗi iterator có biến `cursor` riêng. Hai lượt duyệt không làm dịch chuyển vị trí của nhau.
- `next()` ném `NoSuchElementException` khi hết phần tử, đúng hợp đồng của `Iterator`.

Snapshot trong ví dụ cố định tập tham chiếu yêu cầu tại thời điểm gọi `iterator()`. `ApprovalRequest` là record bất biến nên bản sao nông đủ cho ví dụ này. Nếu phần tử chứa đối tượng mutable, cần đánh giá xem snapshot nông có đáp ứng yêu cầu báo cáo hay không.

Ví dụ sử dụng:

```java
ApprovalQueue queue = new ApprovalQueue();
queue.enqueue(new ApprovalRequest("REQ-101", "Duyệt ngân sách"));
queue.enqueue(new ApprovalRequest("REQ-102", "Duyệt hợp đồng"));

// Tạo snapshot trước khi hàng đợi thay đổi.
Iterator<ApprovalRequest> review = queue.iterator();

queue.enqueue(new ApprovalRequest("REQ-103", "Duyệt kế hoạch"));
ApprovalRequest claimed = queue.dequeue().orElseThrow();
System.out.println("Đã nhận xử lý: " + claimed.id()); // REQ-101

// Snapshot cũ vẫn chứa REQ-101 và REQ-102.
while (review.hasNext()) {
    System.out.println(review.next().id());
}

// Iterator mới phản ánh hàng đợi hiện tại: REQ-102, REQ-103.
for (ApprovalRequest request : queue) {
    System.out.println(request.id());
}
```

Ví dụ này làm rõ sự khác biệt giữa “xem danh sách tại một thời điểm” và “lấy phần tử kế tiếp để xử lý”. Lượt xem đầu tiên không tiêu thụ dữ liệu; `dequeue()` mới thay đổi hàng đợi.

## Khi nào cần iterator tùy chỉnh hoặc view riêng?

Không phải yêu cầu nào cũng phù hợp với `iterator()` mặc định. Nếu tập hợp có nhiều cách duyệt mang ý nghĩa nghiệp vụ khác nhau, hãy đặt tên cho từng cách để client lựa chọn có chủ đích.

Ví dụ, một `ProjectTasks` có thể cung cấp:

```java
import java.time.Instant;
import java.util.Iterator;

interface ProjectTasks extends Iterable<Task> {
    Iterator<Task> priorityOrderIterator();
    Iterator<Task> overdueIterator(Instant at);
}
```

Đây là phác thảo chữ ký để minh họa API; mỗi phương thức cần trả về iterator có hợp đồng được tài liệu hóa và kiểm thử riêng. Một cách khác là trả `Iterable<Task>` để hỗ trợ nhiều lần duyệt, hoặc cung cấp stream nếu nhu cầu là xử lý pipeline. Không nên thay đổi âm thầm ý nghĩa của `iterator()` theo trạng thái bên ngoài như đồng hồ hệ thống hoặc bộ lọc ẩn.

Chọn `ListIterator<E>` khi yêu cầu thực sự cần đi tới, đi lui hoặc thay thế/chèn phần tử tại vị trí hiện tại của một danh sách. Với hàng đợi FIFO, iterator một chiều chỉ đọc thường diễn đạt đúng hơn. Cung cấp API phong phú hơn mức cần thiết sẽ làm tăng số trạng thái mà client phải hiểu và kiểm thử.

## Xử lý thay đổi collection và nhiều luồng

Hãy xác định rõ ai có thể thay đổi collection trong lúc duyệt:

- Nếu chỉ một luồng sở hữu collection và client không được sửa qua iterator, có thể dùng snapshot hoặc iterator fail-fast tùy yêu cầu.
- Nếu cho phép cập nhật qua iterator, cần xác định `remove`, `set` hoặc `add` có ý nghĩa nghiệp vụ gì và trạng thái cursor thay đổi ra sao.
- Nếu nhiều luồng cùng đọc và ghi, iterator fail-fast không phải cơ chế đồng bộ hóa. Cần khóa phù hợp, cấu trúc dữ liệu concurrent hoặc snapshot được tạo dưới cơ chế đồng bộ.
- Nếu cần iterator weakly consistent, hãy dùng collection concurrent có hợp đồng rõ ràng và mô tả phần tử mới/xóa có thể xuất hiện trong lượt duyệt như thế nào.

Ví dụ `ApprovalQueue` ở trên không được đồng bộ hóa và chỉ minh họa cách thiết kế trong ngữ cảnh truy cập tuần tự. Không được suy luận rằng việc sao chép snapshot tự động làm cho thao tác tạo snapshot an toàn khi một luồng khác đang thay đổi `pending`. Nếu cần dùng từ nhiều luồng, phải bảo vệ cả `enqueue`, `dequeue`, `size` và bước tạo snapshot bằng cùng một chính sách đồng bộ hoặc chuyển sang thiết kế concurrent phù hợp.

## Kiểm thử hợp đồng duyệt

Kiểm thử nên bám sát các quyết định nghiệp vụ, không chỉ xác nhận rằng vòng lặp chạy được. Với `ApprovalQueue`, các ca quan trọng gồm:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Hàng đợi rỗng | Iterator có `hasNext() == false`; `next()` ném `NoSuchElementException` |
| Thêm nhiều yêu cầu | Duyệt theo đúng thứ tự FIFO |
| Hai yêu cầu trùng `id` | `enqueue()` từ chối bằng `IllegalArgumentException` |
| Thêm `null` | `enqueue()` từ chối bằng `NullPointerException` |
| Tạo iterator rồi thêm yêu cầu | Iterator cũ không thấy yêu cầu mới; iterator mới có thấy |
| Tạo iterator rồi `dequeue()` | Snapshot cũ vẫn chứa yêu cầu đã lấy; hàng đợi hiện tại không còn yêu cầu đó |
| Tạo hai iterator | Cả hai bắt đầu từ phần tử đầu và có cursor độc lập |
| Gọi `remove()` trên iterator | Ném `UnsupportedOperationException`; hàng đợi không bị sửa qua iterator |
| Duyệt đến cuối | Không lặp phần tử; `next()` sau phần tử cuối ném `NoSuchElementException` |

Một bài kiểm thử JUnit 5 có thể diễn đạt các quy tắc snapshot và FIFO như sau:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ApprovalQueueTest {
    @Test
    void iteratorKeepsFifoSnapshotWhenQueueChanges() {
        ApprovalQueue queue = new ApprovalQueue();
        queue.enqueue(new ApprovalRequest("A", "Yêu cầu A"));
        queue.enqueue(new ApprovalRequest("B", "Yêu cầu B"));

        Iterator<ApprovalRequest> oldView = queue.iterator();
        queue.enqueue(new ApprovalRequest("C", "Yêu cầu C"));
        assertEquals("A", queue.dequeue().orElseThrow().id());

        assertEquals("A", oldView.next().id());
        assertEquals("B", oldView.next().id());
        assertFalse(oldView.hasNext());

        List<String> currentIds = new java.util.ArrayList<>();
        for (ApprovalRequest request : queue) {
            currentIds.add(request.id());
        }
        assertEquals(List.of("B", "C"), currentIds);
    }

    @Test
    void iteratorDoesNotAllowRemoval() {
        ApprovalQueue queue = new ApprovalQueue();
        queue.enqueue(new ApprovalRequest("A", "Yêu cầu A"));

        Iterator<ApprovalRequest> iterator = queue.iterator();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(1, queue.size());
    }
}
```

Kiểm thử đầu xác nhận snapshot cũ vẫn chứa `A` và `B`, trong khi iterator mới nhìn thấy `B` và `C`. Kiểm thử thứ hai xác nhận việc duyệt không thể thay đổi hàng đợi. Nên bổ sung kiểm thử cho hàng đợi rỗng, mã trùng, `null`, hai iterator độc lập và gọi `next()` sau khi hết phần tử.

## Quy trình thiết kế có thể áp dụng

Khi nhận yêu cầu tạo một collection miền nghiệp vụ, hãy thực hiện theo trình tự sau:

1. **Ghi lại các quy tắc miền:** phần tử nào được lưu, điều kiện duy nhất, trạng thái nào được phép xuất hiện.
2. **Định nghĩa hợp đồng duyệt:** thứ tự, phạm vi, snapshot hay live, khả năng sửa đổi, hành vi khi hết phần tử.
3. **Chọn API:** `Iterable<E>` cho lượt duyệt mặc định; iterator có tên hoặc view riêng cho cách duyệt chuyên biệt; phương thức nghiệp vụ cho thao tác làm thay đổi trạng thái.
4. **Chọn cấu trúc lưu trữ:** chỉ sau khi các quy tắc trên rõ ràng, chọn cấu trúc đáp ứng thứ tự, chi phí và thao tác cập nhật.
5. **Cài đặt và kiểm thử:** bảo đảm mỗi iterator giữ trạng thái riêng, không làm lộ dữ liệu nội bộ và xử lý đúng trường hợp biên.
6. **Tài liệu hóa thay đổi đồng thời:** nêu rõ giới hạn thread-safety và cách client được phép cập nhật collection.

## Ghi nhớ

Hành vi duyệt của một tập hợp tùy chỉnh là quyết định thiết kế xuất phát từ nghiệp vụ. Hãy xác định rõ phần tử nào được duyệt, thứ tự, thời điểm nhìn thấy dữ liệu và quyền sửa đổi trước khi chọn cấu trúc lưu trữ. `Iterable<E>` cung cấp điểm vào chuẩn cho lượt duyệt; iterator tùy chỉnh hoặc view có tên giúp biểu đạt các quy tắc đặc biệt. Tách việc xem dữ liệu khỏi thao tác nghiệp vụ làm thay đổi dữ liệu giúp API dễ hiểu, dễ kiểm thử và giữ được tính đóng gói của collection.
