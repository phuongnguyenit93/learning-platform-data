# Dùng fake để mô phỏng chức năng có triển khai đơn giản

Trong Test-Driven Development (TDD), một thành phần thường cần cộng tác với repository, dịch vụ bên ngoài hoặc một nguồn dữ liệu. Nếu kiểm thử luôn phải khởi tạo cơ sở dữ liệu thật, gọi mạng hoặc chuẩn bị một môi trường phức tạp, vòng phản hồi sẽ chậm và khó kiểm soát. **Fake** là một đối tượng thay thế có triển khai hoạt động được nhưng đơn giản hơn, giúp kiểm thử hành vi của thành phần mà không cần phụ thuộc hạ tầng thật.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, fake là một kỹ thuật cô lập phụ thuộc để kiểm thử chạy nhanh, xác định và dễ đọc. Fake đặc biệt hữu ích khi cần mô phỏng trạng thái hoặc hành vi của một cộng tác viên, ví dụ repository lưu dữ liệu trong bộ nhớ. Tuy nhiên, fake chỉ đáng tin khi nó giữ đúng hợp đồng mà mã sản phẩm dựa vào.

## Fake là gì?

Fake là một test double có cài đặt thực sự cho một phần chức năng, nhưng dùng cách triển khai đơn giản phù hợp với kiểm thử. Ví dụ, repository sản phẩm trong ứng dụng có thể lưu dữ liệu vào PostgreSQL, trong khi fake repository lưu đối tượng trong `HashMap` hoặc `Map` trong bộ nhớ.

Fake cho phép mã đang kiểm thử thực hiện thao tác thật trên một mô hình nhỏ: lưu, tìm, cập nhật hoặc xóa dữ liệu. Nó không chỉ trả về một kết quả được định trước cho một lời gọi cụ thể. Fake có thể duy trì trạng thái trong suốt một test, nhờ vậy kiểm thử được cả chuỗi hành động như tạo bản ghi rồi truy vấn lại.

Phân biệt các loại test double thường gặp:

| Loại | Cách hoạt động | Khi phù hợp |
| --- | --- | --- |
| Dummy | Được truyền vào để lấp một tham số nhưng không được sử dụng | Một đối tượng bắt buộc trong chữ ký nhưng không liên quan đến hành vi đang kiểm thử |
| Stub | Trả về dữ liệu định trước cho lời gọi | Cần điều khiển phản hồi của một phụ thuộc để kiểm tra nhánh xử lý |
| Spy | Ghi nhận lời gọi hoặc trạng thái tương tác để quan sát sau đó | Cần biết một tương tác có xảy ra và với dữ liệu nào |
| Mock | Xác minh các tương tác được kỳ vọng, thường qua cấu hình kỳ vọng | Tương tác là một phần hợp đồng cần kiểm tra |
| Fake | Cung cấp triển khai đơn giản nhưng có hoạt động | Cần mô phỏng trạng thái hoặc hành vi mà không khởi tạo hạ tầng thật |

Ví dụ, stub repository có thể luôn trả về một sản phẩm đã định trước khi gọi `findById`. Fake repository thực hiện `save` và `findById` trên một map nên có thể kiểm tra rằng dữ liệu vừa lưu được tìm thấy. Mock repository có thể xác minh `save` được gọi đúng một lần. Mỗi loại trả lời một câu hỏi khác nhau; không nên chọn mock chỉ vì thư viện mocking đang có sẵn.

## Khi nào nên dùng fake?

Fake phù hợp khi phụ thuộc có hành vi tương đối rõ, cần lưu hoặc truy xuất trạng thái trong phạm vi test, và có thể mô phỏng bằng cấu trúc đơn giản. Các ví dụ thường gặp:

- Repository lưu dữ liệu trong bộ nhớ để kiểm thử logic ứng dụng.
- Hàng đợi sự kiện trong bộ nhớ để kiểm tra việc phát và nhận sự kiện.
- Đồng hồ giả trả về thời điểm có thể kiểm soát.
- Kho lưu tệp đơn giản trong bộ nhớ để kiểm thử xử lý tài liệu.
- Cổng thanh toán mô phỏng các kết quả đã định nghĩa trong môi trường kiểm thử, nếu fake thể hiện được hợp đồng cần thiết.

Fake đặc biệt hữu ích khi nhiều test cần cùng một hành vi cơ bản của phụ thuộc. Thay vì lặp nhiều cấu hình mock, nhóm có thể dùng một triển khai đơn giản có API gần với hợp đồng thật. Kiểm thử cũng trở nên dễ hiểu hơn vì người đọc thấy hành động lưu và truy vấn dữ liệu như khi sử dụng một repository.

Không nên tạo fake cho mọi phụ thuộc. Nếu đối tượng thật là một hàm thuần, nhẹ và xác định, dùng trực tiếp đối tượng thật thường đơn giản hơn. Nếu chỉ cần một phản hồi cố định, stub có thể ngắn gọn hơn. Nếu cần xác minh một tương tác ở ranh giới như gửi thanh toán, mock hoặc spy có thể diễn đạt ý định tốt hơn. Nếu mục tiêu là kiểm tra SQL, mapping, transaction hoặc giao thức thực, fake trong bộ nhớ không thay thế được integration test.

## Ví dụ: repository thật và fake repository

Giả sử ứng dụng quản lý công việc có hợp đồng repository sau:

```java
import java.util.Optional;

interface TaskRepository {
    void save(Task task);
    Optional<Task> findById(String id);
}
```

Đối tượng miền dữ liệu:

```java
record Task(String id, String title, boolean completed) {
    Task {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title is required");
        }
    }
}
```

Trong môi trường thật, `TaskRepository` có thể được triển khai bằng cơ sở dữ liệu. Trong unit test, fake có thể dùng `Map`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryTaskRepository implements TaskRepository {
    private final Map<String, Task> tasks = new HashMap<>();

    @Override
    public void save(Task task) {
        tasks.put(task.id(), task);
    }

    @Override
    public Optional<Task> findById(String id) {
        return Optional.ofNullable(tasks.get(id));
    }
}
```

Fake này lưu một task theo mã và trả về `Optional.empty()` nếu không tìm thấy. Gọi `save` lần nữa với cùng mã sẽ thay thế task cũ, giống ngữ nghĩa cập nhật hoặc upsert. Đây là một quyết định của ví dụ; nếu hợp đồng repository thật yêu cầu từ chối mã trùng, fake cần triển khai đúng hành vi đó thay vì âm thầm thay thế.

Thành phần ứng dụng sử dụng hợp đồng repository qua constructor injection:

```java
final class CompleteTaskService {
    private final TaskRepository tasks;

    CompleteTaskService(TaskRepository tasks) {
        this.tasks = tasks;
    }

    Task complete(String taskId) {
        Task current = tasks.findById(taskId)
                .orElseThrow(() -> new IllegalArgumentException("task not found"));

        Task completed = new Task(current.id(), current.title(), true);
        tasks.save(completed);
        return completed;
    }
}
```

`CompleteTaskService` không cần biết dữ liệu được lưu ở map hay cơ sở dữ liệu. Nó chỉ cần hợp đồng `TaskRepository`. Nhờ constructor injection, kiểm thử có thể truyền fake vào mà không thay đổi mã nghiệp vụ.

## Kiểm thử hành vi với JUnit 5 và fake

Một unit test có thể tạo fake mới cho mỗi tình huống, chuẩn bị dữ liệu, gọi service và xác nhận trạng thái sau hành động:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CompleteTaskServiceTest {
    @Test
    void marksExistingTaskAsCompleted() {
        var repository = new InMemoryTaskRepository();
        repository.save(new Task("T-17", "Write tests", false));
        var service = new CompleteTaskService(repository);

        Task result = service.complete("T-17");

        assertTrue(result.completed());
        Task stored = repository.findById("T-17").orElseThrow();
        assertEquals("Write tests", stored.title());
        assertTrue(stored.completed());
    }
}
```

Kiểm thử trên xác nhận cả kết quả trả về và trạng thái đã lưu. Không cần mock phương thức `findById` hoặc `save`, vì fake cung cấp hành vi thực tế trong phạm vi bộ nhớ. Khi test thất bại, có thể đọc dữ liệu đầu vào và trạng thái repository để hiểu nguyên nhân.

Kiểm thử trường hợp không tìm thấy task:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CompleteTaskServiceMissingTaskTest {
    @Test
    void rejectsUnknownTaskId() {
        var repository = new InMemoryTaskRepository();
        var service = new CompleteTaskService(repository);

        var error = assertThrows(IllegalArgumentException.class,
                () -> service.complete("T-404"));

        assertEquals("task not found", error.getMessage());
    }
}
```

Fake giúp kiểm thử nhánh có dữ liệu và nhánh không tìm thấy bằng cùng một triển khai đơn giản. Nếu nhiều test cần dùng chung cách khởi tạo, có thể tạo factory hoặc fixture, nhưng mỗi test nên nhận một fake mới để tránh trạng thái rò rỉ giữa các tình huống.

## Tạo fake từ hợp đồng thay vì từ chi tiết cài đặt

Fake cần tuân theo cùng hợp đồng mà mã sản phẩm sử dụng. Hãy xác định các đặc tính quan trọng trước khi viết:

- Quy tắc lưu: thêm mới, cập nhật, từ chối mã trùng hay thay thế?
- Quy tắc truy vấn: không tìm thấy trả về `Optional.empty()`, `null` hay lỗi?
- Quy tắc xóa: xóa bản ghi không tồn tại là thao tác thành công hay lỗi?
- Quy tắc so sánh: mã định danh có phân biệt chữ hoa/chữ thường không?
- Quy tắc nhất quán: sau khi lưu thành công, truy vấn tiếp theo phải thấy dữ liệu khi nào?
- Quy tắc sắp xếp hoặc phân trang: thứ tự kết quả có phải một phần hợp đồng không?

Không nhất thiết mô phỏng mọi chi tiết của cơ sở dữ liệu. Fake có thể bỏ qua chỉ mục, khóa, transaction hoặc tối ưu truy vấn nếu các chi tiết đó không thuộc câu hỏi của unit test. Nhưng nó không được mâu thuẫn với những hành vi mà service dựa vào. Nếu repository thật từ chối mã trùng còn fake thay thế bản ghi, test dùng fake có thể xanh trong khi ứng dụng thật gặp lỗi.

Một cách hữu ích là viết **contract tests** cho giao diện repository. Cùng một tập kiểm thử mô tả hợp đồng có thể được chạy với fake và adapter thật (trong môi trường tích hợp). Ví dụ, kiểm tra rằng sau `save(task)`, `findById(task.id())` trả về task tương đương; hoặc việc truy vấn mã không tồn tại trả về rỗng. Contract test làm lộ khác biệt hành vi giữa các triển khai.

Ví dụ một hàm kiểm thử hợp đồng có thể được gọi với từng implementation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class TaskRepositoryContractTest {
    private void verifiesSaveAndFind(TaskRepository repository) {
        var task = new Task("T-18", "Review change", false);

        repository.save(task);

        assertEquals(task, repository.findById("T-18").orElseThrow());
        assertTrue(repository.findById("missing").isEmpty());
    }

    @Test
    void inMemoryRepositoryHonorsContract() {
        verifiesSaveAndFind(new InMemoryTaskRepository());
    }
}
```

Trong dự án thực, adapter cơ sở dữ liệu có thể dùng cùng hàm kiểm thử sau khi tạo và dọn dẹp schema riêng. Cần bảo đảm mỗi lần chạy có trạng thái sạch và test không phụ thuộc vào thứ tự.

## Giữ fake đơn giản và có tính xác định

Fake nên có ít logic hơn thành phần thật. Nếu fake trở thành một bản sao của cơ sở dữ liệu hoặc mô phỏng quá nhiều chi tiết của dịch vụ bên ngoài, nó sẽ tốn công bảo trì và có thể chứa cùng lỗi với mã sản phẩm.

Một số nguyên tắc:

- Chỉ triển khai hành vi cần cho hợp đồng mà các test sử dụng.
- Ưu tiên cấu trúc dữ liệu đơn giản như `Map`, `List` hoặc một đối tượng giữ trạng thái.
- Không gọi mạng, đọc tệp tùy ý hoặc phụ thuộc thời gian hệ thống nếu có thể tránh.
- Dùng dữ liệu xác định và tạo fake mới cho mỗi test.
- Nếu fake cần thiết lập trạng thái đặc biệt, cung cấp phương thức rõ ràng như `save`, `enqueue` hoặc `setCurrentTime`.
- Không thêm nhiều cờ cấu hình để mô phỏng mọi lỗi có thể xảy ra; dùng stub hoặc mock riêng khi chỉ cần điều khiển một phản hồi cụ thể.
- Giữ tên phản ánh vai trò và phạm vi, chẳng hạn `InMemoryTaskRepository` thay vì `Fake1`.

Đừng làm fake “thông minh” hơn đối tượng thật. Ví dụ, nếu fake tự động loại bỏ mọi bản ghi trùng trong khi repository thật trả lỗi, fake đang tạo ra một hợp đồng khác. Nếu fake tự sắp xếp kết quả trong khi repository thật không đảm bảo thứ tự, test có thể dựa vào một thuộc tính không được cam kết.

## Fake có giới hạn gì?

Fake không xác nhận những đặc tính chỉ tồn tại trong hạ tầng thật. Một in-memory repository không kiểm tra được:

- Câu lệnh SQL, mapping kiểu dữ liệu hoặc cấu hình ORM.
- Ràng buộc khóa ngoại, unique index và transaction của cơ sở dữ liệu.
- Cạnh tranh đồng thời, khóa hoặc mức cô lập giao dịch.
- Hành vi timeout, retry, lỗi mạng hoặc xác thực của dịch vụ thật.
- Tính bền vững sau khi tiến trình khởi động lại.

Vì vậy, hãy kết hợp các mức kiểm thử. Unit test với fake xác nhận logic ứng dụng và các quyết định nghiệp vụ. Integration test với cơ sở dữ liệu hoặc adapter thật xác nhận ranh giới tích hợp. End-to-end test xác nhận một số luồng quan trọng xuyên suốt hệ thống. Fake giảm chi phí kiểm thử hằng ngày nhưng không thể thay thế bằng chứng ở những ranh giới mà nó không mô phỏng.

Một fake cũng có thể trở nên sai lệch theo thời gian nếu hợp đồng thật thay đổi mà fake không được cập nhật. Dùng contract test, review thay đổi giao diện và giữ fake gần với hợp đồng để giảm rủi ro này.

## Khi nào stub hoặc mock phù hợp hơn?

Giả sử một service gọi `PaymentGateway.charge(amount)`. Nếu mục tiêu là kiểm tra service xử lý kết quả `DECLINED`, stub có thể trả về kết quả bị từ chối. Nếu mục tiêu là xác nhận cổng thanh toán được gọi với số tiền chính xác, mock hoặc spy có thể xác minh tương tác. Nếu mục tiêu là kiểm tra luồng lưu và truy vấn nhiều lần, fake có trạng thái sẽ tự nhiên hơn.

| Câu hỏi cần trả lời | Lựa chọn thường phù hợp |
| --- | --- |
| Thành phần xử lý thế nào khi phụ thuộc trả về một giá trị cụ thể? | Stub |
| Thành phần có gửi đúng yêu cầu qua ranh giới không? | Mock hoặc spy |
| Dữ liệu được lưu rồi truy vấn có giữ đúng trạng thái không? | Fake |
| Adapter có hoạt động với cơ sở dữ liệu hoặc dịch vụ thật không? | Integration test |

Có thể kết hợp các test double khi cần, nhưng mỗi đối tượng nên có một vai trò rõ ràng. Nếu test cần quá nhiều mock và fake, hãy xem lại thiết kế hoặc chọn kiểm thử ở mức cao hơn để xác nhận hành vi quan trọng.

## Quản lý trạng thái và vòng đời fake

Fake có trạng thái cần được tạo và làm sạch có chủ đích. Với JUnit 5, cách đơn giản là tạo fake trong từng test hoặc trong `@BeforeEach`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CompleteTaskServiceFixtureTest {
    private InMemoryTaskRepository repository;
    private CompleteTaskService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryTaskRepository();
        service = new CompleteTaskService(repository);
    }

    @Test
    void canCompleteTaskAfterItIsSaved() {
        repository.save(new Task("T-20", "Prepare release", false));

        var result = service.complete("T-20");

        org.junit.jupiter.api.Assertions.assertTrue(result.completed());
    }
}
```

JUnit thường tạo một instance lớp test mới cho mỗi phương thức test theo lifecycle mặc định, nhưng vẫn nên tạo fixture rõ ràng để người đọc thấy trạng thái bắt đầu. Tránh lưu fake mutable trong biến `static` hoặc chia sẻ giữa các test song song. Nếu fake quản lý tài nguyên như tệp hoặc server cục bộ, cần đóng và dọn dẹp bằng `@AfterEach` hoặc `AutoCloseable`.

Nếu test chạy song song, mỗi test phải có fake riêng hoặc cơ chế đồng bộ được thiết kế rõ. Một `HashMap` trong fake đơn giản không tự an toàn cho truy cập đồng thời; đừng dùng nó để kết luận về tính an toàn luồng của repository thật.

## Lộ trình thực hành

| Giai đoạn | Hoạt động | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Nhận biết test double | Phân biệt dummy, stub, spy, mock và fake bằng ví dụ | Chọn được loại thay thế theo câu hỏi kiểm thử |
| 2. Viết fake đơn giản | Tạo repository trong bộ nhớ với `save` và `findById` | Fake duy trì trạng thái và có hành vi xác định |
| 3. Dùng fake trong TDD | Viết test cho service trước, xác nhận Red, triển khai tối thiểu rồi refactor | Test kiểm tra kết quả nghiệp vụ qua hợp đồng repository |
| 4. Kiểm tra tính tương thích | Viết contract test dùng chung cho fake và adapter thật | Các triển khai đáp ứng cùng hành vi quan trọng |
| 5. Xác định giới hạn | Bổ sung integration test cho transaction, mapping hoặc ràng buộc duy nhất | Không dùng fake để khẳng định hành vi hạ tầng chưa được kiểm tra |
| 6. Bảo trì fixture | Tạo fake mới theo test, giữ dữ liệu xác định và dọn tài nguyên | Test chạy độc lập và không rò rỉ trạng thái |

## Checklist khi đưa fake vào bộ kiểm thử

- Fake triển khai một hợp đồng rõ ràng mà thành phần đang kiểm thử phụ thuộc vào.
- Hành vi của fake đủ gần với hành vi thật ở những điểm liên quan đến test.
- Fake đơn giản hơn implementation thật và không chứa logic hạ tầng không cần thiết.
- Test xác nhận hành vi quan sát được, không phụ thuộc cấu trúc nội bộ của fake.
- Mỗi test có trạng thái độc lập và dữ liệu xác định.
- Có contract test hoặc integration test cho các khác biệt quan trọng giữa fake và adapter thật.
- Nhóm biết rõ những đặc tính fake không thể xác nhận, như transaction, concurrency hoặc giao thức mạng.

Fake giúp TDD duy trì vòng phản hồi nhanh bằng cách thay thế phụ thuộc nặng bằng một triển khai nhỏ có thể kiểm soát. Khi fake bám sát hợp đồng, giữ trạng thái rõ ràng và được dùng đúng phạm vi, kiểm thử có thể tập trung vào hành vi nghiệp vụ trong khi integration test tiếp tục bảo vệ những đặc tính chỉ có ở hệ thống thật.
