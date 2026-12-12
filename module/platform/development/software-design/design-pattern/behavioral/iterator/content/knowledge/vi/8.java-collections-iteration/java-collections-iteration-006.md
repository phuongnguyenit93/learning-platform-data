# Duyệt Queue và Deque theo hợp đồng của triển khai cụ thể

## Mục tiêu

Sau bài học này, bạn có thể:

- Giải thích vì sao không thể suy ra thứ tự duyệt chỉ từ kiểu `Queue<E>`.
- Duyệt một hàng đợi FIFO và phân biệt việc đọc bằng iterator với việc lấy phần tử ra khỏi hàng đợi.
- Dùng `Deque<E>` để duyệt từ đầu đến cuối hoặc từ cuối về đầu.
- Giải thích vì sao iterator của `PriorityQueue` không trả phần tử theo thứ tự ưu tiên.
- Chọn cách xử lý khi collection thay đổi trong lúc duyệt, bao gồm fail-fast và weakly consistent.
- Viết kiểm thử dựa trên hợp đồng của từng triển khai cụ thể.

## Queue mô tả hàng đợi, còn thứ tự phụ thuộc chính sách của triển khai

`Queue<E>` mở rộng `Collection<E>` và mô tả một collection được thiết kế để giữ các phần tử trước khi xử lý. Queue có các thao tác quen thuộc:

| Thao tác | Trả về hoặc hành động | Khi queue rỗng hoặc không thể thêm |
|---|---|---|
| `add(e)` | Thêm phần tử. | Có thể ném `IllegalStateException` nếu giới hạn dung lượng không cho phép thêm. |
| `offer(e)` | Thêm phần tử và trả `true` nếu thành công. | Trả `false` nếu không thể thêm. |
| `remove()` | Lấy và xóa phần tử ở đầu queue. | Ném `NoSuchElementException`. |
| `poll()` | Lấy và xóa phần tử ở đầu queue. | Trả `null`. |
| `element()` | Xem phần tử ở đầu queue mà không xóa. | Ném `NoSuchElementException`. |
| `peek()` | Xem phần tử ở đầu queue mà không xóa. | Trả `null`. |

Điểm quan trọng là `Queue<E>` không bắt buộc mọi triển khai phải dùng FIFO. Queue thường dùng FIFO, nhưng cũng có thể sắp xếp theo độ ưu tiên hoặc áp dụng một chính sách khác. Vì vậy, khi duyệt queue, hãy xem tài liệu của triển khai cụ thể để biết thứ tự iterator.

Với một queue FIFO, phần tử đầu (head) là phần tử sẽ được lấy ra bởi `remove()` hoặc `poll()`. Các phần tử mới thường được thêm vào cuối (tail). Những triển khai như `ArrayDeque` và `LinkedList` duyệt từ đầu đến cuối queue.

### Duyệt queue FIFO bằng enhanced for

~~~java
import java.util.ArrayDeque;
import java.util.Queue;

Queue<String> jobs = new ArrayDeque<>();
jobs.offer("Build");
jobs.offer("Test");
jobs.offer("Deploy");

for (String job : jobs) {
    System.out.println(job);
}
~~~

Với `ArrayDeque`, kết quả duyệt theo thứ tự từ head đến tail:

~~~text
Build
Test
Deploy
~~~

Vòng lặp chỉ đọc các phần tử. Sau khi vòng lặp kết thúc, queue vẫn còn cả ba công việc:

~~~java
System.out.println(jobs.size()); // 3
System.out.println(jobs.peek()); // Build
~~~

Đây là điểm cần phân biệt: iterator của queue không tự động lấy phần tử ra khỏi queue. `next()` trả phần tử tiếp theo trong lượt duyệt; nó không tương đương với `poll()`.

Nếu muốn tiêu thụ queue theo FIFO, hãy gọi thao tác lấy phần tử:

~~~java
while (!jobs.isEmpty()) {
    String job = jobs.remove();
    process(job);
}
~~~

Với queue không được chia sẻ đồng thời, mẫu trên minh họa việc lấy từng phần tử cho đến khi rỗng. Trong môi trường có nhiều producer hoặc consumer, kiểm tra `isEmpty()` rồi mới `remove()` không phải thao tác nguyên tử; một luồng khác có thể thay đổi queue giữa hai lệnh. Khi đó, dùng `poll()`, `take()` hoặc cơ chế đồng bộ phù hợp với loại queue và chính sách chờ của ứng dụng.

## Thứ tự iterator của Queue phụ thuộc triển khai

Không nên viết mã giả định mọi queue đều duyệt từ phần tử được thêm đầu tiên đến phần tử được thêm cuối cùng. Hãy phân biệt chính sách lấy phần tử và thứ tự mà iterator cung cấp.

| Triển khai | Chính sách lấy phần tử | Hành vi iterator |
|---|---|---|
| `ArrayDeque` dùng như Queue | FIFO theo head và tail. | Duyệt từ head đến tail. |
| `LinkedList` dùng như Queue | FIFO theo head và tail. | Duyệt từ head đến tail. |
| `PriorityQueue` | Lấy phần tử nhỏ nhất theo thứ tự tự nhiên hoặc comparator. | Không bảo đảm duyệt theo thứ tự ưu tiên. |
| `ConcurrentLinkedQueue` | FIFO không chặn với cập nhật đồng thời. | Weakly consistent; không phải snapshot cố định. |
| `PriorityBlockingQueue` | Lấy phần tử ưu tiên cao nhất theo comparator hoặc thứ tự tự nhiên. | Weakly consistent và không bảo đảm thứ tự iterator theo độ ưu tiên. |

### PriorityQueue: poll có thứ tự, iterator thì không

`PriorityQueue<E>` sắp xếp việc lấy phần tử theo thứ tự tự nhiên hoặc `Comparator` được cung cấp. Mỗi lần gọi `peek()` hoặc `poll()` sẽ làm việc với phần tử ở đầu heap theo thứ tự ưu tiên.

Tuy nhiên, iterator của `PriorityQueue` không bảo đảm trả các phần tử theo thứ tự ưu tiên. Cấu trúc heap chỉ bảo đảm quan hệ giữa phần tử ở gốc và các nút con; nó không phải một mảng đã được sắp xếp hoàn toàn.

~~~java
import java.util.PriorityQueue;
import java.util.Queue;

PriorityQueue<Integer> priorities = new PriorityQueue<>();
priorities.offer(30);
priorities.offer(10);
priorities.offer(20);

// Iterator không có cam kết trả 10, 20, 30 theo thứ tự.
for (Integer priority : priorities) {
    System.out.println(priority);
}

~~~

Đoạn duyệt bằng for-each có thể cho một thứ tự khác với thứ tự `10, 20, 30`. Thứ tự cụ thể của iterator không phải một hợp đồng mà mã khách được phép dựa vào.

Nếu cần quan sát phần tử theo thứ tự ưu tiên mà vẫn giữ nguyên queue gốc, hãy sao chép queue rồi lấy từng phần tử khỏi bản sao:

~~~java
PriorityQueue<Integer> copy = new PriorityQueue<>(priorities);

while (!copy.isEmpty()) {
    System.out.println(copy.poll());
}

System.out.println(priorities.size()); // 3: queue gốc vẫn còn nguyên
~~~

Constructor sao chép từ một `PriorityQueue` giữ comparator của queue nguồn. Việc gọi `poll()` trên bản sao tạo ra thứ tự lấy phần tử theo chính sách ưu tiên và không làm cạn queue gốc.

Nếu chỉ cần một danh sách được sắp xếp, có thể lấy mảng từ queue rồi sắp xếp bản sao bằng comparator phù hợp. Đừng dùng kết quả iterator của `PriorityQueue` như một danh sách đã sắp xếp.

## Deque hỗ trợ duyệt từ hai đầu

`Deque<E>` (double-ended queue) mở rộng `Queue<E>` và cho phép thêm, xem hoặc xóa phần tử ở cả đầu và cuối.

Một số phương thức tương ứng:

| Ở đầu (head) | Ở cuối (tail) | Ý nghĩa |
|---|---|---|
| `addFirst(e)` | `addLast(e)` | Thêm phần tử. |
| `offerFirst(e)` | `offerLast(e)` | Thêm phần tử và nhận kết quả thành công/thất bại. |
| `removeFirst()` | `removeLast()` | Lấy và xóa; ném ngoại lệ nếu rỗng. |
| `pollFirst()` | `pollLast()` | Lấy và xóa; trả `null` nếu rỗng. |
| `getFirst()` | `getLast()` | Xem mà không xóa; ném ngoại lệ nếu rỗng. |
| `peekFirst()` | `peekLast()` | Xem mà không xóa; trả `null` nếu rỗng. |

Deque định nghĩa hai hướng duyệt:

- `iterator()` duyệt theo thứ tự từ đầu (first/head) đến cuối (last/tail).
- `descendingIterator()` duyệt theo thứ tự ngược, từ cuối đến đầu.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;

Deque<String> route = new ArrayDeque<>();
route.addLast("North");
route.addLast("Center");
route.addLast("South");

for (String stop : route) {
    System.out.println(stop);
}

// Duyệt ngược từ tail về head.
Iterator<String> reverse = route.descendingIterator();

while (reverse.hasNext()) {
    System.out.println(reverse.next());
}
~~~

Kết quả của lượt duyệt xuôi:

~~~text
North
Center
South
~~~

Kết quả của lượt duyệt ngược:

~~~text
South
Center
North
~~~

Cả hai iterator đều chỉ đọc trong ví dụ này. Sau hai lượt duyệt, `route` vẫn chứa đủ ba điểm dừng và `peekFirst()` vẫn trả `"North"`.

### Dùng Deque như queue FIFO hoặc stack LIFO

Deque có thể cung cấp nhiều chính sách truy cập mà không cần thay đổi cấu trúc lưu trữ.

Dùng Deque như queue FIFO:

~~~java
Deque<String> queue = new ArrayDeque<>();

queue.offerLast("A");
queue.offerLast("B");
queue.offerLast("C");

String first = queue.pollFirst(); // A
~~~

Dùng Deque như stack LIFO:

~~~java
Deque<String> stack = new ArrayDeque<>();

stack.push("A"); // Thêm ở đầu
stack.push("B");
stack.push("C");

String top = stack.pop(); // C
~~~

Khi dùng Deque như stack, `push(e)` tương đương thêm ở đầu và `pop()` tương đương lấy ở đầu. Vì iterator xuôi đi từ head đến tail, nó sẽ duyệt từ đỉnh stack xuống các phần tử phía dưới. `descendingIterator()` duyệt theo hướng ngược lại.

Hãy chọn đúng hướng duyệt theo mục đích của mã khách. Không nên giả định iterator xuôi luôn tương ứng với thứ tự phần tử được lấy ra trong mọi cách sử dụng Deque.

## Duyệt và lấy phần tử là hai thao tác khác nhau

Một iterator giữ trạng thái của một lượt duyệt. Khi gọi `next()`, iterator trả về phần tử kế tiếp trong lượt đó. Nó không nhất thiết xóa phần tử khỏi collection.

Ngược lại, `poll()`, `remove()`, `pollFirst()` hoặc `pollLast()` là các thao tác thay đổi queue/deque bằng cách lấy và xóa một phần tử ở đầu hoặc cuối.

Ví dụ:

~~~java
Deque<String> deque = new ArrayDeque<>();
deque.addLast("A");
deque.addLast("B");

Iterator<String> iterator = deque.iterator();

System.out.println(iterator.next()); // A
System.out.println(deque.size());    // 2

System.out.println(deque.pollFirst()); // A
System.out.println(deque.size());     // 1
~~~

Sau `iterator.next()`, deque vẫn có hai phần tử. Chỉ khi gọi `pollFirst()` thì A mới bị xóa.

Không nên kết hợp một iterator đang hoạt động với các thao tác lấy phần tử trực tiếp trên cùng collection nếu iterator không hỗ trợ chính sách thay đổi đó. Với các collection fail-fast, việc thay đổi cấu trúc bên ngoài iterator có thể làm lần gọi tiếp theo ném `ConcurrentModificationException`.

### Xóa phần tử bằng iterator

`Iterator.remove()` xóa phần tử cuối cùng được trả về bởi `next()` nếu iterator hỗ trợ thao tác này. Đây không nhất thiết là phần tử ở đầu queue.

~~~java
Deque<String> deque = new ArrayDeque<>();
deque.addLast("A");
deque.addLast("B");
deque.addLast("C");

Iterator<String> iterator = deque.iterator();

System.out.println(iterator.next()); // A
System.out.println(iterator.next()); // B
iterator.remove();                   // Xóa B qua iterator
~~~

Sau thao tác này, deque còn A và C. Nếu iterator không hỗ trợ xóa, lời gọi `remove()` có thể ném `UnsupportedOperationException`. Không gọi `remove()` trước `next()` thành công hoặc gọi lặp lại mà chưa có lần `next()` mới; các trường hợp đó dẫn đến `IllegalStateException` khi iterator hỗ trợ remove theo hợp đồng chuẩn.

## Thay đổi collection trong lúc duyệt

Các triển khai Queue và Deque có chính sách khác nhau khi collection bị thay đổi trong lúc iterator đang hoạt động.

### Fail-fast

Iterator của `ArrayDeque`, `LinkedList` và `PriorityQueue` có cơ chế fail-fast. Nếu cấu trúc bị thay đổi ngoài các thao tác được iterator hỗ trợ, iterator có thể ném `ConcurrentModificationException`.

~~~java
Deque<String> deque = new ArrayDeque<>();
deque.addLast("A");
deque.addLast("B");

Iterator<String> iterator = deque.iterator();
deque.addLast("C"); // Thay đổi cấu trúc bên ngoài iterator

iterator.next(); // Có thể ném ConcurrentModificationException
~~~

Fail-fast là best-effort. Không được dựa vào ngoại lệ này để đồng bộ các luồng hoặc bảo đảm rằng mọi sửa đổi đồng thời đều được phát hiện.

### Weakly consistent

Một số queue đồng thời, như `ConcurrentLinkedQueue`, `ConcurrentLinkedDeque` và `PriorityBlockingQueue`, cung cấp iterator weakly consistent.

Điều đó có nghĩa:

- Iterator không ném `ConcurrentModificationException` chỉ vì collection thay đổi đồng thời.
- Iterator có thể phản ánh một số cập nhật xảy ra sau khi iterator được tạo.
- Iterator không bảo đảm là snapshot tại một thời điểm duy nhất.
- Không nên giả định mọi phần tử được thêm đồng thời đều chắc chắn xuất hiện trong lượt duyệt đang chạy.

Weakly consistent phù hợp với việc quan sát một collection đang được cập nhật đồng thời khi ứng dụng không yêu cầu snapshot nhất quán. Nếu cần xử lý từng phần tử và bảo đảm lấy phần tử khỏi queue, hãy dùng thao tác lấy như `poll()` hoặc `take()` thay vì dựa vào iterator.

Với `BlockingQueue`, iterator không có nghĩa là thao tác chờ dữ liệu. `take()` mới là phương thức chặn cho đến khi có phần tử; `poll(timeout, unit)` có thể chờ trong thời hạn đã chỉ định. Enhanced for và `iterator()` không tự chờ phần tử mới xuất hiện.

## Null và tín hiệu queue rỗng

Nhiều triển khai Queue không cho phép phần tử `null`, vì `poll()` và `peek()` dùng `null` để biểu thị queue rỗng. `ArrayDeque`, `PriorityQueue` và các queue đồng thời phổ biến từ chối `null`.

`LinkedList` cho phép lưu `null`, dù nó cũng triển khai `Queue` và `Deque`. Điều này dễ gây nhập nhằng:

~~~java
Queue<String> queue = new java.util.LinkedList<>();
queue.offer(null);

String value = queue.poll(); // null: phần tử null vừa lấy ra
String empty = queue.poll(); // null: queue đang rỗng
~~~

Hai kết quả `null` có ý nghĩa khác nhau nhưng cùng giá trị trả về. Vì vậy, dù một triển khai cho phép null, không nên thêm null vào queue khi cần dựa vào `poll()` hoặc `peek()` để nhận biết trạng thái rỗng.

Nếu cần kiểm tra queue có phần tử hay không, dùng `isEmpty()` hoặc một quy ước dữ liệu không cho phép null. Trong môi trường đồng thời, tránh dựa vào chuỗi thao tác `isEmpty()` rồi `remove()` vì trạng thái có thể thay đổi giữa hai lời gọi.

## Kiểm thử theo hợp đồng của từng triển khai

Kiểm thử nên xác nhận những gì triển khai bảo đảm. Với FIFO queue, có thể kiểm tra thứ tự iterator và thứ tự poll. Với PriorityQueue, kiểm tra thứ tự poll chứ không kiểm tra thứ tự iterator. Với Deque, kiểm tra cả iterator xuôi và iterator ngược.

Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;
import java.util.PriorityQueue;
import java.util.Queue;

import org.junit.jupiter.api.Test;

class QueueDequeIterationTest {

    @Test
    void arrayDequeQueueIteratorTraversesHeadToTail() {
        Queue<String> queue = new ArrayDeque<>();
        queue.offer("A");
        queue.offer("B");
        queue.offer("C");

        List<String> visited = new java.util.ArrayList<>();
        for (String item : queue) {
            visited.add(item);
        }

        assertEquals(Arrays.asList("A", "B", "C"), visited);
        assertEquals(3, queue.size());
        assertEquals("A", queue.peek());
    }

    @Test
    void dequeSupportsForwardAndReverseIteration() {
        Deque<String> deque = new ArrayDeque<>();
        deque.addLast("A");
        deque.addLast("B");
        deque.addLast("C");

        List<String> forward = new java.util.ArrayList<>();
        for (String item : deque) {
            forward.add(item);
        }

        List<String> reverse = new java.util.ArrayList<>();
        Iterator<String> iterator = deque.descendingIterator();
        while (iterator.hasNext()) {
            reverse.add(iterator.next());
        }

        assertEquals(Arrays.asList("A", "B", "C"), forward);
        assertEquals(Arrays.asList("C", "B", "A"), reverse);
        assertEquals(3, deque.size());
    }

    @Test
    void priorityQueuePollReturnsPriorityOrder() {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.offer(30);
        queue.offer(10);
        queue.offer(20);

        PriorityQueue<Integer> copy = new PriorityQueue<>(queue);
        List<Integer> removed = new java.util.ArrayList<>();

        while (!copy.isEmpty()) {
            removed.add(copy.poll());
        }

        assertEquals(Arrays.asList(10, 20, 30), removed);
        assertEquals(3, queue.size());
    }

    @Test
    void iteratorRemoveDeletesTheLastReturnedElement() {
        Deque<String> deque = new ArrayDeque<>();
        deque.addLast("A");
        deque.addLast("B");
        deque.addLast("C");

        Iterator<String> iterator = deque.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("A", "C"),
            new java.util.ArrayList<>(deque));
    }

    @Test
    void linkedListDequeIteratorIsFailFastOnExternalStructuralChange() {
        Deque<String> deque = new LinkedList<>();
        deque.addLast("A");
        deque.addLast("B");

        Iterator<String> iterator = deque.iterator();
        deque.addLast("C");

        assertThrows(
            java.util.ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

Các kiểm thử này xác minh:

1. Iterator của `ArrayDeque` dùng như FIFO queue duyệt từ head đến tail và không tiêu thụ phần tử.
2. `Deque.iterator()` duyệt xuôi, còn `descendingIterator()` duyệt ngược.
3. `PriorityQueue.poll()` trả phần tử theo thứ tự ưu tiên; kiểm thử không giả định iterator đã sắp xếp.
4. `Iterator.remove()` xóa phần tử vừa trả về, không nhất thiết là phần tử đầu queue.
5. Iterator fail-fast của `LinkedList` phát hiện thay đổi cấu trúc bên ngoài trong tình huống kiểm thử.

Không nên viết kiểm thử đòi hỏi iterator của `PriorityQueue` trả phần tử theo thứ tự ưu tiên hoặc iterator weakly consistent phải phản ánh mọi cập nhật đồng thời. Đó không phải các bảo đảm của những hợp đồng này.

## Quy trình chọn cách duyệt Queue và Deque

Trước khi duyệt một Queue hoặc Deque, hãy xác định:

1. Triển khai cụ thể là gì: `ArrayDeque`, `LinkedList`, `PriorityQueue` hay một queue đồng thời?
2. Thứ tự lấy phần tử là FIFO, ưu tiên hay một chính sách khác?
3. Thứ tự iterator được tài liệu triển khai bảo đảm ra sao?
4. Mục đích là quan sát phần tử hay lấy phần tử ra để xử lý?
5. Với Deque, cần duyệt từ head đến tail hay từ tail đến head?
6. Iterator fail-fast, snapshot hay weakly consistent?
7. Có thay đổi cấu trúc collection trong lúc duyệt không?
8. Triển khai có cho phép null không, và null có làm nhập nhằng với tín hiệu rỗng không?

Queue và Deque cung cấp các thao tác ở đầu và cuối, nhưng iterator tuân theo hợp đồng của từng triển khai. Khi mã khách chọn đúng kiểu duyệt, nó có thể quan sát phần tử mà không vô tình tiêu thụ queue, xử lý đúng thứ tự ưu tiên, hoặc chọn thao tác lấy phần tử phù hợp với yêu cầu đồng thời.

