# Chọn thứ tự duyệt mặc định và mô tả rõ thứ tự được bảo đảm

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn thứ tự duyệt mặc định phù hợp với ý nghĩa của một custom collection.
- Phân biệt thứ tự chèn, thứ tự sắp xếp, thứ tự ưu tiên và thứ tự không được bảo đảm.
- Thiết kế hợp đồng `iterator()` sao cho người dùng biết chính xác điều gì được cam kết.
- Cung cấp các cách duyệt thay thế mà không làm cho thứ tự mặc định trở nên mơ hồ.
- Xử lý phần tử có khóa bằng nhau, thay đổi dữ liệu và chi phí của việc tạo thứ tự duyệt.

## Vì sao thứ tự duyệt là một phần của thiết kế collection?

Một custom collection không chỉ quyết định lưu phần tử ở đâu. Nó còn định nghĩa cách người dùng quan sát các phần tử. Khi client viết:

```java
for (Task task : taskBoard) {
    process(task);
}
```

thứ tự các lời gọi `process` có thể ảnh hưởng đến kết quả. Ví dụ, một hàng đợi công việc có thể cần xử lý theo thứ tự đến trước; danh sách bước hướng dẫn cần giữ đúng trình tự biên tập; danh mục sản phẩm có thể cần thứ tự theo mã; một tập hợp người dùng duy nhất có thể không có thứ tự nghiệp vụ nào cả.

Trong Java, `Iterable<E>` chỉ cung cấp điểm truy cập iterator. Nó không áp đặt một thứ tự duyệt chung cho mọi lớp triển khai. Thứ tự cụ thể là một phần hợp đồng của collection hoặc kiểu dữ liệu cụ thể. Vì vậy, người thiết kế cần quyết định và ghi rõ:

- Phần tử nào được duyệt trước và quy tắc nào xác định vị trí của từng phần tử.
- Thứ tự có được bảo đảm qua nhiều lần gọi `iterator()` hay không.
- Các phần tử có cùng khóa sắp xếp sẽ được xử lý theo quy tắc nào.
- Thứ tự có thay đổi khi thêm, xóa hoặc truy cập phần tử hay không.
- Iterator phản ánh dữ liệu hiện tại, một snapshot hay một chính sách cập nhật khác.

Nếu tài liệu không nói rõ, client có thể dựa vào thứ tự tình cờ quan sát được trong một lần chạy. Sau đó, thay đổi cấu trúc lưu trữ hoặc phiên bản triển khai có thể làm thứ tự đổi và phá vỡ hành vi phía sử dụng.

## Các kiểu thứ tự thường gặp

| Kiểu thứ tự | Quy tắc | Collection/API thường gặp | Khi nên chọn |
|---|---|---|---|
| Thứ tự chèn (insertion order) | Phần tử được duyệt theo thứ tự được thêm vào. | `ArrayList`, `LinkedHashSet`, `LinkedHashMap` ở chế độ insertion-order. | Trình tự thêm có ý nghĩa hoặc người dùng mong dữ liệu xuất hiện theo thứ tự nhập. |
| Thứ tự sắp xếp (sorted order) | Phần tử được duyệt theo natural ordering hoặc `Comparator`. | `TreeSet`, `TreeMap`. | Miền nghiệp vụ có khóa sắp xếp tự nhiên như ngày, tên hoặc mã. |
| Thứ tự ưu tiên (priority order) | Phần tử có độ ưu tiên cao hơn được lấy trước theo comparator. | `PriorityQueue` qua thao tác lấy phần tử ở đầu hàng đợi. | Cần chọn phần tử tiếp theo theo độ ưu tiên thay vì thời điểm thêm. |
| Thứ tự không được bảo đảm | Collection không cam kết vị trí tương đối của các phần tử. | `HashSet`, `HashMap`. | Thứ tự không mang ý nghĩa nghiệp vụ và client không được phụ thuộc vào nó. |
| Thứ tự truy cập (access order) | Việc truy cập có thể làm thay đổi vị trí phần tử trong thứ tự duyệt. | `LinkedHashMap` cấu hình access-order. | Các cấu trúc như cache LRU cần theo dõi lần truy cập gần nhất. |

Đừng chọn thứ tự chỉ vì cấu trúc lưu trữ hiện tại tình cờ tạo ra nó. Hãy bắt đầu từ câu hỏi: người sử dụng collection cần hiểu và dựa vào trình tự nào?

## Chọn thứ tự mặc định theo ý nghĩa dữ liệu

### Khi thứ tự thêm vào chính là thứ tự nghiệp vụ

Nếu collection biểu diễn một danh sách việc cần làm, chuỗi bước trong quy trình hoặc lịch sử thao tác, thứ tự chèn thường là lựa chọn dễ hiểu. Khi đó, `iterator()` nên trả phần tử theo đúng thứ tự thêm vào. Nếu có thao tác chèn tại vị trí cụ thể, hợp đồng cũng cần nói rõ vị trí đó ảnh hưởng đến thứ tự thế nào.

`ArrayList` và `LinkedHashSet` đều có thứ tự duyệt theo thứ tự chèn. `LinkedHashMap` mặc định cũng giữ thứ tự chèn của các entry. Những đặc tính này là bảo đảm của các kiểu cụ thể, không phải thuộc tính tự động của mọi `Collection`, `Set` hay `Map`.

### Khi dữ liệu có thứ tự tự nhiên

Nếu người dùng luôn kỳ vọng dữ liệu được duyệt theo ngày tăng dần, mã định danh hoặc một khóa miền nghiệp vụ, collection có thể chọn thứ tự sắp xếp làm mặc định. `TreeSet` và `TreeMap` duyệt theo natural ordering hoặc comparator được cung cấp khi tạo cấu trúc.

Thứ tự sắp xếp phải định nghĩa được chiều tăng/giảm, cách so sánh và cách xử lý hai phần tử có cùng khóa. Với `TreeSet`, comparator còn quyết định hai phần tử có được xem là trùng nhau trong cấu trúc hay không: nếu `compare(a, b) == 0`, cây coi chúng là cùng một vị trí theo thứ tự của nó. Nếu cần giữ cả hai phần tử khác nhau nhưng cùng khóa sắp xếp, phải bổ sung tiêu chí phân biệt hoặc chọn collection khác.

### Khi thứ tự không phải một phần của ý nghĩa dữ liệu

Một tập hợp thành viên duy nhất có thể chỉ cần bảo đảm không có phần tử trùng, không cần thứ tự. Khi đó, dùng `HashSet` có thể phù hợp. Hợp đồng phải nói rõ iterator không bảo đảm thứ tự; client cần sắp xếp một bản sao nếu muốn hiển thị theo tên hoặc mã.

Không nên mô tả `HashSet` là “thường theo thứ tự thêm” chỉ vì một số lần chạy cho thấy điều đó. Hashing, kích thước bảng, cách phân bố hash và thay đổi triển khai có thể làm thứ tự quan sát được khác đi.

### Khi cần chọn phần tử tiếp theo theo độ ưu tiên

Một hàng đợi ưu tiên có quy tắc lấy phần tử tiếp theo theo comparator. Tuy nhiên, `PriorityQueue` của Java không bảo đảm iterator của nó duyệt theo thứ tự ưu tiên. Iterator chỉ cho phép đi qua các phần tử hiện có; thứ tự duyệt không được xác định là thứ tự mà `poll()` sẽ lấy.

Nếu cần xử lý phần tử theo ưu tiên, hãy dùng `poll()` trên hàng đợi khi việc lấy phần tử là thao tác nghiệp vụ dự kiến. Nếu chỉ cần xem toàn bộ phần tử theo thứ tự mà không làm thay đổi hàng đợi gốc, hãy sao chép rồi sắp xếp bản sao hoặc sao chép sang một `PriorityQueue` khác và lần lượt lấy phần tử từ bản sao.

## Quy trình quyết định thứ tự mặc định

Có thể dùng chuỗi câu hỏi sau khi thiết kế custom collection:

```mermaid
flowchart TD
    A[Collection cần cung cấp iterator] --> B{Thứ tự có ý nghĩa nghiệp vụ?}
    B -->|Có| C{Quy tắc nào phản ánh nghiệp vụ?}
    C --> D[Chọn thứ tự chèn, sắp xếp hoặc ưu tiên]
    B -->|Không| E{Client có cần thứ tự ổn định, dễ dự đoán?}
    E -->|Có| F[Chọn thứ tự chèn hoặc một khóa mặc định]
    E -->|Không| G[Công bố rõ thứ tự không được bảo đảm]
    D --> H[Định nghĩa tie-break và hành vi khi dữ liệu đổi]
    F --> H
    G --> I[Client tự tạo thứ tự riêng khi cần]
    H --> J[Kiểm thử hợp đồng iterator]
    I --> J
```

Một thứ tự mặc định tốt thường có ba đặc điểm: phù hợp với ngữ nghĩa của collection, dễ dự đoán với client và không tạo chi phí bất ngờ ở mỗi lượt duyệt. Nếu không có thứ tự tự nhiên, thứ tự chèn là lựa chọn thực dụng cho nhiều collection hướng danh sách. Với kiểu dữ liệu có ngữ nghĩa tập hợp, thứ tự không bảo đảm cũng hợp lệ nếu được công bố rõ và người dùng không được dựa vào nó.

## Viết hợp đồng thứ tự duyệt rõ ràng

Mô tả “iterator duyệt qua tất cả phần tử” là chưa đủ. Tài liệu API nên ghi những điểm có thể ảnh hưởng đến client:

| Nội dung hợp đồng | Ví dụ cách mô tả |
|---|---|
| Thứ tự mặc định | “Duyệt theo thứ tự phần tử được thêm vào collection.” |
| Thứ tự sắp xếp | “Duyệt theo `createdAt` tăng dần; nếu bằng nhau, theo `id` tăng dần.” |
| Tính ổn định | “Các phần tử có cùng khóa chính giữ thứ tự chèn ban đầu.” |
| Thứ tự không bảo đảm | “Iterator không cam kết thứ tự; thứ tự có thể thay đổi giữa các lần thay đổi collection hoặc triển khai.” |
| Thời điểm chụp dữ liệu | “Iterator duyệt snapshot được tạo tại thời điểm gọi `iterator()`.” |
| Thay đổi trong lúc duyệt | “Sửa đổi cấu trúc ngoài iterator có thể kích hoạt fail-fast; không dùng cơ chế này để đồng bộ luồng.” |
| Chi phí | “Tạo iterator có chi phí O(1); duyệt toàn bộ n phần tử có chi phí O(n).” |

Với thứ tự sắp xếp, hãy nói rõ comparator có phân biệt chữ hoa/chữ thường không, có xử lý locale không, giá trị `null` được cho phép không và hai khóa bằng nhau được sắp theo tiêu chí nào. Nếu thứ tự phụ thuộc vào cấu hình hoặc locale, hãy nêu cấu hình đó trong API thay vì ngầm lấy thiết lập môi trường.

### Tie-break khi nhiều phần tử có cùng khóa

Giả sử danh sách công việc được sắp theo mức ưu tiên. Nếu hai công việc cùng mức, có ít nhất ba lựa chọn:

1. Giữ thứ tự chèn giữa các phần tử cùng mức ưu tiên.
2. Sắp tiếp theo mã định danh để có kết quả xác định.
3. Cho phép thứ tự giữa các phần tử cùng mức không được bảo đảm.

Lựa chọn nào cũng có thể hợp lệ, nhưng cần được công bố. Nếu dùng stable sort trên danh sách vốn đang theo thứ tự chèn, các phần tử so sánh bằng nhau giữ tương quan thứ tự ban đầu. Nếu muốn kết quả độc lập với thứ tự đầu vào, hãy thêm tiêu chí tie-break có tính xác định, chẳng hạn mã duy nhất.

## Ví dụ: custom collection có thứ tự mặc định và thứ tự thay thế

Giả sử `TaskBoard` quản lý các công việc. Thứ tự thêm vào là thứ tự mặc định vì người dùng thường muốn xem lại công việc theo trình tự đã nhập. Khi cần ưu tiên xử lý, client có thể yêu cầu một view khác theo mức ưu tiên tăng dần; số nhỏ hơn biểu thị ưu tiên cao hơn. Nếu hai công việc cùng mức, mã công việc tăng dần quyết định thứ tự.

Ví dụ dưới đây dùng `record` nên yêu cầu Java 16 trở lên; `List.copyOf` yêu cầu Java 10 trở lên.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class TaskBoard implements Iterable<TaskBoard.Task> {
    public record Task(String id, String title, int priority) {
        public Task {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(title, "title");
        }
    }

    private final List<Task> tasks = new ArrayList<>();
    private final Set<String> ids = new HashSet<>();

    public void add(Task task) {
        Objects.requireNonNull(task, "task");
        if (!ids.add(task.id())) {
            throw new IllegalArgumentException("Duplicate task id: " + task.id());
        }
        tasks.add(task);
    }

    // Thứ tự mặc định: thứ tự thêm vào.
    @Override
    public Iterator<Task> iterator() {
        return tasks.iterator();
    }

    // Thứ tự thay thế: ưu tiên tăng dần, sau đó mã công việc tăng dần.
    public Iterable<Task> byPriority() {
        List<Task> ordered = new ArrayList<>(tasks);
        ordered.sort(
            Comparator.comparingInt(Task::priority)
                      .thenComparing(Task::id)
        );
        return List.copyOf(ordered);
    }
}
```

Client có thể chọn thứ tự phù hợp với mục đích:

```java
TaskBoard board = new TaskBoard();
board.add(new TaskBoard.Task("T-30", "Viết tài liệu", 2));
board.add(new TaskBoard.Task("T-10", "Sửa lỗi đăng nhập", 1));
board.add(new TaskBoard.Task("T-20", "Cập nhật giao diện", 2));

// iterator() luôn duyệt theo thứ tự thêm vào.
for (TaskBoard.Task task : board) {
    System.out.println(task.id());
}
// T-30, T-10, T-20

// byPriority() duyệt ưu tiên tăng dần, rồi theo id.
for (TaskBoard.Task task : board.byPriority()) {
    System.out.println(task.id());
}
// T-10, T-20, T-30
```

`iterator()` trả iterator của danh sách nội bộ, do đó thứ tự mặc định là thứ tự thêm vào. `ArrayList` iterator có hành vi fail-fast best-effort nếu cấu trúc danh sách bị sửa ngoài iterator; điều đó không phải cơ chế đồng bộ luồng. `byPriority()` tạo bản sao, sắp xếp bản sao và trả danh sách snapshot không sửa đổi. Việc thêm công việc sau khi gọi `byPriority()` không làm thay đổi view đã trả về; gọi lại phương thức sẽ tạo view mới.

Ví dụ này giữ `Task` bất biến để các trường dùng trong comparator không đổi trong lúc collection đang được duyệt. Nếu phần tử có khóa sắp xếp thay đổi được, cần xác định thời điểm thay đổi có làm thay đổi thứ tự hay không và tránh để comparator quan sát trạng thái thay đổi giữa chừng.

## Cung cấp nhiều thứ tự mà không làm mơ hồ iterator mặc định

Một collection có thể hỗ trợ nhiều cách duyệt. Cách dễ hiểu là giữ `iterator()` cho một thứ tự mặc định duy nhất và đặt tên rõ ràng cho các view hoặc phương thức tạo iterator khác:

```java
for (Task task : board) {                 // thứ tự thêm vào
    process(task);
}

for (Task task : board.byPriority()) {    // ưu tiên, rồi id
    process(task);
}

for (Task task : board.byDueDate()) {     // ngày đến hạn
    process(task);
}
```

Một số lựa chọn API:

- `byPriority()` trả về `Iterable<Task>` hoặc một collection snapshot đã sắp xếp.
- `sorted(Comparator<? super Task>)` cho phép client truyền quy tắc so sánh.
- `iterator(Order order)` có thể phù hợp khi số lượng thứ tự nhỏ, được định nghĩa bởi enum và có ý nghĩa nghiệp vụ ổn định.
- `stream()` hữu ích khi client cần lọc, ánh xạ hoặc tổng hợp; nhưng stream không thay thế tài liệu về thứ tự nguồn và đặc tính encounter order.

Không nên thêm nhiều overload khó phân biệt hoặc để `iterator()` thay đổi thứ tự theo cấu hình toàn cục không hiển thị. Nếu thứ tự là tham số, hãy truyền nó rõ ràng trong lời gọi để người đọc mã biết tại sao phần tử xuất hiện theo trình tự đó.

### Thứ tự của Stream và các thao tác xử lý

Stream từ một nguồn có encounter order có thể giữ thứ tự đó qua các thao tác trung gian có tính chất bảo toàn thứ tự. Ví dụ, stream từ `List` có encounter order theo vị trí trong danh sách. `sorted(comparator)` tạo thứ tự sắp xếp rõ ràng. Ngược lại, stream từ nguồn không có encounter order như `HashSet` không tự tạo ra thứ tự nghiệp vụ. `forEach` trên parallel stream cũng không bảo đảm hành động được gọi theo encounter order; khi cần thực thi theo thứ tự, cân nhắc `forEachOrdered` và hiểu chi phí tuần tự hóa tương ứng.

```java
board.stream()
     .sorted(Comparator.comparingInt(TaskBoard.Task::priority)
                       .thenComparing(TaskBoard.Task::id))
     .forEachOrdered(task -> process(task));
```

`forEachOrdered` bảo đảm thứ tự tiêu thụ theo encounter order của pipeline, nhưng không biến một nguồn vốn không có encounter order thành một thứ tự có ý nghĩa nghiệp vụ. Muốn thứ tự xác định, phải xác định nó từ nguồn hoặc bằng `sorted` với comparator phù hợp.

## Những collection chuẩn cần hiểu đúng

| Kiểu | Bảo đảm thứ tự iterator | Lưu ý thiết kế |
|---|---|---|
| `ArrayList` | Theo chỉ số từ đầu đến cuối. | Thích hợp cho thứ tự vị trí hoặc thứ tự chèn. |
| `LinkedHashSet` | Theo thứ tự chèn. | Không thêm phần tử trùng; xóa rồi thêm lại có thể đặt phần tử ở vị trí cuối. |
| `TreeSet` | Theo comparator hoặc natural ordering. | Comparator xác định cả thứ tự lẫn tính tương đương phần tử trong set. |
| `HashSet` | Không bảo đảm thứ tự. | Không dùng thứ tự quan sát được làm hợp đồng. |
| `LinkedHashMap` | Theo thứ tự chèn mặc định hoặc thứ tự truy cập nếu cấu hình access-order. | Đọc một entry có thể làm thay đổi thứ tự trong chế độ access-order. |
| `TreeMap` | Theo thứ tự khóa. | Thứ tự của các view `keySet()`, `values()` và `entrySet()` theo thứ tự khóa tương ứng. |
| `HashMap` | Không bảo đảm thứ tự. | Không giả định thứ tự key hay entry ổn định giữa các lần chạy. |
| `PriorityQueue` | Iterator không bảo đảm thứ tự ưu tiên. | Dùng `peek()`/`poll()` để thao tác với phần tử đầu; sao chép nếu cần duyệt có thứ tự mà giữ nguyên hàng đợi gốc. |

Ví dụ lấy các phần tử của `PriorityQueue` theo thứ tự ưu tiên mà không làm rỗng hàng đợi gốc:

```java
Comparator<Job> order = Comparator.comparingInt(Job::priority)
                                  .thenComparing(Job::id);
PriorityQueue<Job> jobs = new PriorityQueue<>(order);

// Thêm công việc vào jobs...

PriorityQueue<Job> copy = new PriorityQueue<>(jobs);
while (!copy.isEmpty()) {
    Job next = copy.remove();
    process(next);
}
```

Comparator có tiêu chí phụ theo `id` giúp thứ tự xác định khi hai công việc có cùng mức ưu tiên, với giả định `id` duy nhất. Nếu comparator chỉ so sánh priority, các phần tử bằng nhau theo comparator không có thứ tự tương đối được bảo đảm bởi `PriorityQueue`.

## Chi phí và tác động của việc duy trì thứ tự

Thứ tự mặc định có thể ảnh hưởng đến cấu trúc dữ liệu, thời gian thêm/xóa và chi phí tạo iterator. Không có lựa chọn nào tối ưu cho mọi trường hợp.

| Cách tổ chức | Chi phí điển hình | Tác động |
|---|---|---|
| Lưu theo thứ tự chèn bằng `ArrayList` | Thêm cuối thường O(1) khấu hao; duyệt O(n). | Duyệt nhanh và đơn giản; chèn/xóa giữa danh sách tốn dịch chuyển phần tử. |
| Sắp xếp bản sao khi cần | Sao chép O(n), sắp xếp O(n log n). | Không làm thay đổi thứ tự mặc định; mỗi yêu cầu view có chi phí. |
| Duy trì cấu trúc có thứ tự như `TreeSet`/`TreeMap` | Thêm, xóa và tìm kiếm thường O(log n). | Thứ tự có sẵn khi duyệt; cần trả chi phí cập nhật và quy tắc comparator. |
| Duy trì cả danh sách chèn và chỉ mục sắp xếp | Tăng bộ nhớ và chi phí cập nhật nhiều cấu trúc. | Có thể phục vụ nhiều kiểu truy vấn nhanh; phải giữ các cấu trúc đồng bộ về mặt logic. |

Nếu phần lớn thao tác chỉ duyệt theo thứ tự chèn, đừng sắp xếp toàn bộ collection trong mỗi lần gọi `iterator()`. Nếu truy vấn theo thứ tự sắp xếp diễn ra thường xuyên và dữ liệu lớn, cân nhắc duy trì chỉ mục có thứ tự. Quyết định nên dựa trên tần suất đọc/ghi, kích thước dữ liệu và yêu cầu độ trễ.

## Thay đổi collection và tính ổn định của thứ tự

“Thứ tự ổn định” có thể mang nhiều nghĩa khác nhau; tài liệu nên nói chính xác nghĩa đang được bảo đảm:

- **Ổn định trong một lượt duyệt:** iterator đã tạo có thứ tự không đổi khi nguồn không bị sửa theo cách được phép.
- **Ổn định giữa các lượt duyệt:** hai iterator tạo trên cùng trạng thái dữ liệu trả phần tử theo cùng quy tắc.
- **Ổn định khi có phần tử bằng khóa:** các phần tử có cùng khóa sắp xếp giữ thứ tự tương đối ban đầu hoặc dùng tie-break được công bố.
- **Ổn định qua lần chạy:** cùng dữ liệu đầu vào tạo cùng thứ tự, không phụ thuộc hash seed, phiên bản runtime hoặc chi tiết nội bộ.

Thứ tự chèn của `ArrayList` hoặc `LinkedHashSet` có thể ổn định giữa các lượt duyệt khi nội dung không đổi. Thứ tự của `HashSet` không được bảo đảm. Một sorted view có comparator xác định và tie-break đầy đủ có thể tạo thứ tự xác định cho cùng tập dữ liệu. Tuy nhiên, nếu comparator dựa vào trường mutable hoặc locale/cấu hình môi trường, thứ tự có thể thay đổi theo trạng thái đó.

Nếu collection cho phép sửa đổi trong lúc iterator hoạt động, cần mô tả cả chính sách sửa đổi và thứ tự. Iterator fail-fast có thể phát hiện một số thay đổi cấu trúc ngoài iterator nhưng đây là best-effort, không phải bảo đảm đồng bộ. Snapshot giữ nội dung và thứ tự tại thời điểm tạo snapshot. Iterator weakly consistent có thể quan sát một phần cập nhật; không nên mô tả nó như một snapshot nhất quán.

## Kiểm thử hợp đồng thứ tự

Kiểm thử nên xác nhận những gì API cam kết, không khóa chặt những chi tiết mà API tuyên bố không bảo đảm.

| Trường hợp | Kỳ vọng cần kiểm tra |
|---|---|
| Collection rỗng | Iterator không có phần tử; không có giá trị giả hoặc thứ tự rác. |
| Một phần tử | Phần tử duy nhất xuất hiện đúng một lần. |
| Nhiều phần tử thêm theo thứ tự xác định | Iterator mặc định trả đúng thứ tự được công bố. |
| Hai phần tử cùng khóa sắp xếp | Kết quả theo tie-break hoặc quy tắc ổn định đã tài liệu hóa. |
| Tạo hai iterator trên cùng dữ liệu | Cả hai tuân thủ cùng hợp đồng; trạng thái cursor độc lập. |
| Thêm phần tử sau khi tạo snapshot | Snapshot giữ đúng dữ liệu tại thời điểm tạo; lượt duyệt mới phản ánh phần tử mới. |
| Sửa cấu trúc khi iterator live đang chạy | Hành vi tuân theo hợp đồng của collection; không kiểm thử fail-fast như một bảo đảm đồng bộ. |
| Collection không cam kết thứ tự | Không viết assertion đòi một thứ tự cụ thể cho `HashSet`/`HashMap`. |
| Priority queue | Xác minh `poll()` theo comparator; không giả định iterator có cùng thứ tự. |

Ví dụ JUnit 5 cho `TaskBoard`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class TaskBoardTest {
    @Test
    void defaultIteratorUsesInsertionOrder() {
        TaskBoard board = new TaskBoard();
        board.add(new TaskBoard.Task("T-30", "Viết tài liệu", 2));
        board.add(new TaskBoard.Task("T-10", "Sửa lỗi", 1));
        board.add(new TaskBoard.Task("T-20", "Cập nhật giao diện", 2));

        List<String> ids = new ArrayList<>();
        for (TaskBoard.Task task : board) {
            ids.add(task.id());
        }

        assertEquals(List.of("T-30", "T-10", "T-20"), ids);
    }

    @Test
    void priorityViewUsesDocumentedTieBreak() {
        TaskBoard board = new TaskBoard();
        board.add(new TaskBoard.Task("T-30", "Viết tài liệu", 2));
        board.add(new TaskBoard.Task("T-10", "Sửa lỗi", 1));
        board.add(new TaskBoard.Task("T-20", "Cập nhật giao diện", 2));

        List<String> ids = new ArrayList<>();
        for (TaskBoard.Task task : board.byPriority()) {
            ids.add(task.id());
        }

        assertEquals(List.of("T-10", "T-20", "T-30"), ids);
    }

    @Test
    void priorityViewIsSnapshotOfTheCall() {
        TaskBoard board = new TaskBoard();
        board.add(new TaskBoard.Task("T-10", "Sửa lỗi", 1));

        Iterable<TaskBoard.Task> view = board.byPriority();
        board.add(new TaskBoard.Task("T-20", "Viết tài liệu", 2));

        List<String> ids = new ArrayList<>();
        for (TaskBoard.Task task : view) {
            ids.add(task.id());
        }

        assertEquals(List.of("T-10"), ids);
    }
}
```

Các kiểm thử trên xác nhận thứ tự chèn, tie-break theo mã và snapshot semantics của view sắp xếp. Không nên viết kiểm thử yêu cầu `HashSet` luôn trả về một thứ tự cụ thể, vì đó không phải hợp đồng của lớp này.

## Kết luận

Thứ tự duyệt mặc định là một phần của hợp đồng custom collection. Hãy chọn nó theo ngữ nghĩa dữ liệu và kỳ vọng của client: thứ tự chèn, thứ tự sắp xếp, thứ tự ưu tiên hoặc không cam kết thứ tự. Ghi rõ comparator, tie-break, tính ổn định, thời điểm snapshot, hành vi khi collection thay đổi và chi phí. Khi cần thêm cách duyệt, giữ `iterator()` cho một quy tắc mặc định rõ ràng và cung cấp API có tên hoặc tham số minh bạch cho các thứ tự thay thế.
