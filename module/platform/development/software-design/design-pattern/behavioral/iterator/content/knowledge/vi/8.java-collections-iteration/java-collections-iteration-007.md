# PriorityQueue: phân biệt thứ tự iterator với thứ tự lấy bằng poll()

## Mục tiêu bài học

Trong Java Collections Framework, **PriorityQueue<E>** tổ chức phần tử theo độ ưu tiên. Tuy nhiên, thứ tự mà iterator duyệt qua các phần tử không phải thứ tự ưu tiên mà hàng đợi bảo đảm khi lấy phần tử. Đây là điểm dễ gây nhầm lẫn khi dùng for-each hoặc **Iterator<E>** trên một priority queue.

Mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Với **PriorityQueue**, iterator cung cấp cách đi qua các phần tử hiện có; còn **poll()** lấy và loại bỏ phần tử ở đầu hàng đợi theo thứ tự ưu tiên.

Sau bài này, bạn có thể:

- Giải thích vì sao **iterator()** của PriorityQueue không duyệt theo thứ tự ưu tiên.
- Phân biệt hành vi của **iterator()**, for-each, **peek()** và **poll()**.
- Dùng bản sao của priority queue để lấy các phần tử theo thứ tự mà vẫn giữ nguyên nguồn.
- Áp dụng comparator và hiểu cách nó quyết định phần tử ở đầu hàng đợi.
- Tránh sửa đổi cấu trúc queue từ bên ngoài trong khi iterator đang hoạt động.
- Viết kiểm thử không phụ thuộc vào thứ tự iterator không được API bảo đảm.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. PriorityQueue lưu phần tử theo heap

**PriorityQueue<E>** là một hàng đợi ưu tiên được xây dựng dựa trên cấu trúc heap. Với thứ tự tự nhiên, phần tử nhỏ nhất nằm ở đầu hàng đợi. Nếu truyền comparator, phần tử ở đầu là phần tử được comparator xếp trước.

Ví dụ:

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(5);
queue.offer(1);
queue.offer(4);
queue.offer(2);
queue.offer(3);
~~~

Sau các thao tác thêm, queue bảo đảm phần tử đầu là **1**. Cấu trúc heap tối thiểu có thể được hình dung như sau:

~~~text
        1
      /   \
     2     4
    / \
   5   3
~~~

Mảng nội bộ biểu diễn cây theo thứ tự từng tầng có thể là:

~~~text
[1, 2, 4, 5, 3]
~~~

Heap chỉ bảo đảm quan hệ giữa nút cha và các nút con. Nó không sắp xếp toàn bộ mảng theo thứ tự tăng dần. Trong ví dụ, **3** nằm sau **5** trong biểu diễn mảng dù **3** nhỏ hơn **5**.

Điểm này giải thích vì sao duyệt các ô của heap không tự động tạo ra một dãy đã sắp xếp. PriorityQueue duy trì cấu trúc cần thiết để tìm phần tử ưu tiên nhất hiệu quả, không duy trì toàn bộ phần tử ở trạng thái sắp xếp.

## 2. Iterator và for-each không bảo đảm thứ tự ưu tiên

Theo hợp đồng của **PriorityQueue**, iterator của nó không được bảo đảm duyệt phần tử theo một thứ tự cụ thể. Thứ tự quan sát được có thể phụ thuộc vào cách triển khai heap và không phải một phần của hợp đồng API mà chương trình nên dựa vào.

Ví dụ:

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.addAll(List.of(5, 1, 4, 2, 3));

for (Integer value : queue) {
    System.out.println(value);
}
~~~

Vòng for-each sử dụng **iterator()** ở bên dưới. Vì vậy, nó cũng không bảo đảm in ra **1, 2, 3, 4, 5**.

Một triển khai heap dạng mảng có thể duyệt theo thứ tự các ô trong mảng, chẳng hạn **1, 2, 4, 5, 3** với cấu trúc minh họa ở phần trước. Nhưng chương trình không được giả định kết quả đó luôn đúng trên mọi triển khai hoặc phiên bản Java.

Điều cần nhớ:

- **iterator()** cho phép truy cập lần lượt các phần tử hiện có.
- Iterator không cam kết trả phần tử theo thứ tự ưu tiên.
- For-each dùng iterator nên có cùng giới hạn về thứ tự.
- Việc gọi **toArray()** cũng không tạo ra một mảng đã sắp xếp theo ưu tiên.

Nếu yêu cầu nghiệp vụ là “xử lý phần tử có độ ưu tiên cao nhất trước”, hãy dùng thao tác lấy phần tử của hàng đợi như **poll()**.

## 3. poll() mới là thao tác lấy theo thứ tự ưu tiên

**poll()** trả về phần tử ở đầu hàng đợi và loại bỏ phần tử đó. Gọi liên tiếp **poll()** sẽ lần lượt lấy các phần tử theo thứ tự mà comparator quy định.

Với thứ tự tự nhiên của số nguyên:

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.addAll(List.of(5, 1, 4, 2, 3));

while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
~~~

Kết quả:

~~~text
1
2
3
4
5
~~~

Sau mỗi lần lấy, heap điều chỉnh cấu trúc để đưa phần tử ưu tiên kế tiếp lên đầu. Vì vậy, chuỗi các lần gọi **poll()** mới thể hiện thứ tự ưu tiên.

So sánh các thao tác:

| Thao tác | Kết quả | Có loại bỏ phần tử? | Có bảo đảm thứ tự ưu tiên? |
|---|---|---:|---:|
| **iterator()** / for-each | Duyệt các phần tử hiện có | Không | Không |
| **toArray()** | Sao chép phần tử vào mảng | Không | Không |
| **peek()** | Trả về phần tử đầu hiện tại | Không | Có, chỉ cho phần tử đầu |
| **poll()** | Trả về rồi loại bỏ phần tử đầu | Có | Có, qua các lần gọi liên tiếp |

Với heap nhị phân, **peek()** thường có độ phức tạp **O(1)** vì chỉ đọc phần tử gốc. **offer()** và **poll()** thường có độ phức tạp **O(log n)** do có thể phải điều chỉnh đường đi trong heap. Duyệt toàn bộ queue bằng iterator tốn **O(n)**, nhưng thứ tự duyệt không được bảo đảm.

## 4. Lấy theo thứ tự ưu tiên mà vẫn giữ nguyên queue

Nếu dùng **poll()** trực tiếp trên queue gốc, các phần tử sẽ bị loại bỏ. Khi cần hiển thị hoặc xử lý theo thứ tự ưu tiên mà vẫn giữ lại dữ liệu nguồn, hãy tạo một bản sao rồi poll trên bản sao.

~~~java
PriorityQueue<Integer> source = new PriorityQueue<>();
source.addAll(List.of(5, 1, 4, 2, 3));

PriorityQueue<Integer> copy = new PriorityQueue<>(source);

while (!copy.isEmpty()) {
    System.out.println(copy.poll());
}

System.out.println("Số phần tử còn trong nguồn: " + source.size());
~~~

Kết quả lấy từ bản sao là:

~~~text
1
2
3
4
5
Số phần tử còn trong nguồn: 5
~~~

Constructor nhận một **PriorityQueue** sao chép phần tử và giữ comparator của hàng đợi nguồn. Do đó, bản sao có cùng quy tắc ưu tiên.

Có thể đóng gói thao tác này thành một phương thức:

~~~java
static <E> List<E> pollInPriorityOrder(
        PriorityQueue<E> source) {

    PriorityQueue<E> copy = new PriorityQueue<>(source);
    List<E> result = new ArrayList<>(copy.size());

    while (!copy.isEmpty()) {
        result.add(copy.poll());
    }

    return result;
}
~~~

Cách dùng:

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.addAll(List.of(5, 1, 4, 2, 3));

List<Integer> ordered = pollInPriorityOrder(queue);

System.out.println(ordered); // [1, 2, 3, 4, 5]
System.out.println(queue.size()); // 5
~~~

Phương thức trên giả định nguồn là một **PriorityQueue** có thể sao chép và comparator của nó vẫn hợp lệ trong lúc tạo bản sao. Với một collection tổng quát không phải PriorityQueue, cần xác định comparator và cách xây dựng hàng đợi đích rõ ràng.

Tạo bản sao cần thêm bộ nhớ **O(n)**. Lấy toàn bộ n phần tử từ bản sao cần khoảng **O(n log n)** thời gian. Đây là lựa chọn phù hợp khi cần thứ tự ưu tiên nhưng vẫn phải giữ nguyên queue ban đầu.

## 5. Comparator quyết định thứ tự của poll()

Mặc định, PriorityQueue sử dụng thứ tự tự nhiên của phần tử. Với số nguyên, giá trị nhỏ hơn được lấy trước:

~~~java
PriorityQueue<Integer> ascending = new PriorityQueue<>();
ascending.addAll(List.of(8, 2, 6));

System.out.println(ascending.poll()); // 2
~~~

Nếu muốn giá trị lớn hơn được lấy trước, truyền comparator đảo ngược:

~~~java
PriorityQueue<Integer> descending =
        new PriorityQueue<>(Comparator.reverseOrder());

descending.addAll(List.of(8, 2, 6));

while (!descending.isEmpty()) {
    System.out.println(descending.poll());
}
~~~

Kết quả:

~~~text
8
6
2
~~~

Tên “độ ưu tiên cao” phụ thuộc vào cách thiết kế comparator. Với **Comparator.reverseOrder()**, số lớn hơn được xếp trước; với thứ tự tự nhiên, số nhỏ hơn được xếp trước. Không nên mặc định rằng giá trị lớn nhất luôn là phần tử ưu tiên nhất.

### Ví dụ với công việc có mức ưu tiên

Một ứng dụng xử lý công việc có thể quy ước số nhỏ hơn là mức ưu tiên cao hơn:

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;

public class TaskQueueExample {
    static final class Task {
        private final String name;
        private final int priority;

        Task(String name, int priority) {
            this.name = name;
            this.priority = priority;
        }

        int getPriority() {
            return priority;
        }

        @Override
        public String toString() {
            return name + " (priority " + priority + ")";
        }
    }

    public static void main(String[] args) {
        PriorityQueue<Task> tasks = new PriorityQueue<>(
                Comparator.comparingInt(Task::getPriority)
        );

        tasks.offer(new Task("Gửi báo cáo", 3));
        tasks.offer(new Task("Xử lý sự cố", 1));
        tasks.offer(new Task("Tạo bản sao lưu", 2));

        while (!tasks.isEmpty()) {
            System.out.println(tasks.poll());
        }
    }
}
~~~

Kết quả theo comparator:

~~~text
Xử lý sự cố (priority 1)
Tạo bản sao lưu (priority 2)
Gửi báo cáo (priority 3)
~~~

Nếu duyệt **tasks** bằng for-each, thứ tự công việc không được bảo đảm theo trường **priority**. Khi cần thực thi công việc theo mức ưu tiên, hãy lấy từng phần tử bằng **poll()**.

### Phần tử có cùng mức ưu tiên

PriorityQueue không bảo đảm tính ổn định (stable ordering) giữa các phần tử mà comparator xem là bằng nhau. Nếu hai công việc có cùng priority, không nên giả định công việc được thêm trước sẽ luôn được lấy trước.

Nếu nghiệp vụ cần FIFO giữa các phần tử cùng mức ưu tiên, hãy bổ sung tiêu chí phụ như số thứ tự tăng dần:

~~~java
final class ScheduledTask {
    final String name;
    final int priority;
    final long sequence;

    ScheduledTask(String name, int priority, long sequence) {
        this.name = name;
        this.priority = priority;
        this.sequence = sequence;
    }
}

Comparator<ScheduledTask> order =
        Comparator.comparingInt((ScheduledTask task) -> task.priority)
                  .thenComparingLong(task -> task.sequence);

PriorityQueue<ScheduledTask> tasks = new PriorityQueue<>(order);
~~~

Comparator so sánh mức ưu tiên trước, rồi so sánh số thứ tự để phân định các công việc cùng mức. Khi đó, FIFO là một phần của quy tắc được thiết kế rõ ràng, không phải hành vi ngầm của PriorityQueue.

## 6. Không gọi poll() trên chính queue trong lúc for-each

Một vòng for-each trên PriorityQueue đang sử dụng iterator của queue. Nếu gọi **poll()** trên chính queue trong thân vòng lặp, cấu trúc nguồn sẽ thay đổi trong khi iterator đang hoạt động.

~~~java
for (Integer value : queue) {
    queue.poll(); // Không nên sửa queue theo cách này trong lúc iterator duyệt.
}
~~~

PriorityQueue có iterator fail-fast. Việc sửa đổi cấu trúc từ bên ngoài iterator có thể khiến lần kiểm tra tiếp theo ném **ConcurrentModificationException**. Fail-fast là cơ chế phát hiện best-effort, không phải khóa đồng bộ và không bảo đảm phát hiện mọi thay đổi.

Nếu mục tiêu là lấy hết phần tử theo thứ tự ưu tiên, dùng vòng lặp tiêu thụ trực tiếp:

~~~java
while (!queue.isEmpty()) {
    Integer value = queue.poll();
    System.out.println(value);
}
~~~

Nếu cần giữ queue gốc, tạo bản sao trước rồi tiêu thụ bản sao như phần 4.

Nếu chỉ muốn đọc từng phần tử mà không cần thứ tự ưu tiên, dùng for-each hoặc iterator và không sửa đổi cấu trúc queue trong quá trình duyệt.

## 7. Phân biệt poll() và next() khi queue rỗng

Hai phương thức có hợp đồng khác nhau:

- **Iterator.next()** ném **NoSuchElementException** nếu iterator không còn phần tử.
- **PriorityQueue.poll()** trả về **null** nếu queue rỗng.
- **PriorityQueue** không cho phép lưu phần tử **null**, vì vậy giá trị null của poll() có thể được dùng để nhận biết queue rỗng.

Ví dụ:

~~~java
PriorityQueue<String> queue = new PriorityQueue<>();

String nextPriority = queue.poll();

if (nextPriority == null) {
    System.out.println("Queue đang rỗng");
}

Iterator<String> iterator = queue.iterator();

if (!iterator.hasNext()) {
    // iterator.next() tại đây sẽ ném NoSuchElementException.
}
~~~

Đừng dùng quy tắc của **poll()** để suy luận về **Iterator.next()**. Iterator tuân theo hợp đồng riêng của giao diện Iterator.

## 8. Kiểm thử đúng hợp đồng, không khóa thứ tự iterator

Khi viết kiểm thử cho PriorityQueue, cần kiểm tra thứ tự ưu tiên qua các lần gọi **poll()**. Không viết kiểm thử yêu cầu iterator phải trả về một dãy đã sắp xếp, vì API không đưa ra bảo đảm đó.

Ví dụ kiểm thử JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.PriorityQueue;
import org.junit.jupiter.api.Test;

class PriorityQueueIterationTest {

    @Test
    void iteratorVisitsElementsWithoutRemovingThem() {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.addAll(List.of(5, 1, 4, 2, 3));

        List<Integer> visited = new ArrayList<>();
        for (Integer value : queue) {
            visited.add(value);
        }

        assertEquals(5, visited.size());
        assertTrue(visited.containsAll(List.of(1, 2, 3, 4, 5)));
        assertEquals(5, queue.size());
    }

    @Test
    void repeatedPollReturnsNaturalPriorityOrder() {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.addAll(List.of(5, 1, 4, 2, 3));

        List<Integer> result = new ArrayList<>();
        while (!queue.isEmpty()) {
            result.add(queue.poll());
        }

        assertEquals(List.of(1, 2, 3, 4, 5), result);
        assertTrue(queue.isEmpty());
    }

    @Test
    void pollingCopyPreservesSourceQueue() {
        PriorityQueue<Integer> source = new PriorityQueue<>();
        source.addAll(List.of(5, 1, 4, 2, 3));

        PriorityQueue<Integer> copy = new PriorityQueue<>(source);
        List<Integer> result = new ArrayList<>();

        while (!copy.isEmpty()) {
            result.add(copy.poll());
        }

        assertEquals(List.of(1, 2, 3, 4, 5), result);
        assertEquals(5, source.size());
        assertEquals(Integer.valueOf(1), source.peek());
    }

    @Test
    void comparatorControlsPollOrder() {
        PriorityQueue<Integer> queue =
                new PriorityQueue<>(Comparator.reverseOrder());
        queue.addAll(List.of(2, 8, 6));

        assertEquals(Integer.valueOf(8), queue.poll());
        assertEquals(Integer.valueOf(6), queue.poll());
        assertEquals(Integer.valueOf(2), queue.poll());
    }

    @Test
    void emptyQueueHasDifferentPollAndIteratorContracts() {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        Iterator<Integer> iterator = queue.iterator();

        assertNull(queue.poll());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
~~~

Kiểm thử đầu tiên chỉ xác nhận iterator đã thăm đủ các giá trị và queue còn nguyên kích thước. Nó không so sánh danh sách **visited** với một thứ tự cụ thể.

Kiểm thử thứ hai xác nhận thứ tự ưu tiên qua **poll()**. Kiểm thử thứ ba xác nhận cách lấy theo thứ tự ưu tiên trên bản sao không tiêu thụ dữ liệu nguồn. Kiểm thử comparator đảo ngược chứng minh rằng quy tắc ưu tiên do comparator quyết định.

Không nên viết:

~~~java
assertEquals(List.of(1, 2, 3, 4, 5), visited);
~~~

vì phép kiểm tra này phụ thuộc vào một thứ tự iterator mà PriorityQueue không cam kết. Một kiểm thử như vậy có thể thất bại khi thay đổi phiên bản JDK dù chương trình vẫn tuân thủ hợp đồng API.

## 9. Chọn thao tác theo mục tiêu

| Mục tiêu | Cách dùng |
|---|---|
| Chỉ xem tất cả phần tử, không cần thứ tự | for-each hoặc iterator |
| Xem phần tử ưu tiên nhất hiện tại, giữ nguyên queue | peek() |
| Lấy và loại bỏ phần tử ưu tiên nhất | poll() |
| Xử lý toàn bộ phần tử theo thứ tự ưu tiên | Lặp poll() đến khi queue rỗng |
| Lấy theo thứ tự ưu tiên nhưng giữ queue gốc | Sao chép PriorityQueue rồi poll() trên bản sao |
| Cần thứ tự FIFO giữa các phần tử cùng ưu tiên | Comparator có thêm tiêu chí số thứ tự |
| Kiểm thử thứ tự ưu tiên | Kiểm tra chuỗi kết quả từ poll(), không áp đặt thứ tự iterator |

## 10. Checklist khi duyệt PriorityQueue

1. Có đang nhầm thứ tự iterator với thứ tự ưu tiên không?
2. Mục tiêu là đọc mọi phần tử hay lấy phần tử ưu tiên nhất?
3. Nếu cần thứ tự ưu tiên, đã dùng **poll()** thay vì dựa vào for-each chưa?
4. Nếu cần giữ dữ liệu nguồn, đã tạo bản sao trước khi poll chưa?
5. Comparator có diễn đạt đúng quy tắc ưu tiên của nghiệp vụ không?
6. Có giả định sai rằng phần tử cùng mức ưu tiên luôn theo FIFO không?
7. Có sửa đổi cấu trúc queue từ bên ngoài iterator trong khi đang duyệt không?
8. Kiểm thử có tránh khẳng định một thứ tự iterator không được bảo đảm không?
9. Đã phân biệt **poll()** trả null khi queue rỗng với **next()** ném NoSuchElementException chưa?

## Tự đánh giá

1. Vì sao iterator của PriorityQueue không bảo đảm trả về phần tử theo thứ tự ưu tiên?
2. For-each trên PriorityQueue sử dụng cơ chế nào?
3. Phương thức nào trả về và loại bỏ phần tử ưu tiên nhất?
4. Nếu muốn lấy theo thứ tự ưu tiên mà vẫn giữ queue gốc, cần làm gì?
5. Comparator đảo ngược ảnh hưởng thế nào tới thứ tự poll()?
6. PriorityQueue có bảo đảm FIFO cho hai phần tử mà comparator xem là bằng nhau không?
7. Vì sao không nên gọi poll() trên queue gốc bên trong vòng for-each đang duyệt queue?
8. Khi queue rỗng, poll() và Iterator.next() có hành vi gì khác nhau?

**Gợi ý trả lời:** Iterator của PriorityQueue chỉ cho phép duyệt các phần tử hiện có và không có cam kết về thứ tự. For-each sử dụng iterator nên cũng không bảo đảm thứ tự ưu tiên. **poll()** trả về rồi loại bỏ phần tử ở đầu theo comparator. Muốn giữ queue gốc, tạo bản sao bằng constructor nhận PriorityQueue rồi poll() trên bản sao. Comparator đảo ngược làm phần tử lớn hơn được lấy trước trong ví dụ số nguyên. PriorityQueue không bảo đảm FIFO khi comparator xem hai phần tử là bằng nhau; nếu cần, thêm tiêu chí thứ tự phụ. Gọi poll() trong for-each làm thay đổi cấu trúc khi iterator đang duyệt và có thể gây ConcurrentModificationException. Khi rỗng, poll() trả null còn Iterator.next() ném NoSuchElementException.
