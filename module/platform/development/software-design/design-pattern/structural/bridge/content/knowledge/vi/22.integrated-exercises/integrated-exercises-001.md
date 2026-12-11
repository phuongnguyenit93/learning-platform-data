# Bài tập nhận diện hai chiều biến thể từ một bộ yêu cầu Java

Bài tập này rèn cách đọc yêu cầu trước khi chọn Bridge. Nhiệm vụ không phải là nhìn thấy nhiều lớp rồi lập tức tạo interface, mà là tìm hai chiều thay đổi có lý do độc lập, xác định các tổ hợp hợp lệ và chứng minh rằng một chiều có thể mở rộng mà không buộc chiều kia thay đổi.

Tình huống dùng một hệ thống chạy các tác vụ bảo trì. Các loại tác vụ như sao lưu dữ liệu, xây dựng lại chỉ mục và dọn kho lưu trữ có quy tắc nghiệp vụ riêng. Chúng có thể được chạy trên máy cục bộ, trong container hoặc trên cụm thực thi từ xa. Ta sẽ phân tích yêu cầu, nhận diện hai trục, xem thiết kế kế thừa ban đầu gây vấn đề gì, rồi phác thảo cấu trúc Java dùng Bridge.

## 1. Đề bài: hệ thống chạy tác vụ bảo trì

Một nhóm phát triển Java đang xây dựng dịch vụ quản lý tác vụ vận hành cho nhiều môi trường. Nhóm nhận được bộ yêu cầu sau:

**Yêu cầu nghiệp vụ**

1. Hệ thống cần chạy tác vụ sao lưu cơ sở dữ liệu. Tác vụ này kiểm tra tên cơ sở dữ liệu, phạm vi sao lưu và chính sách lưu giữ bản sao.
2. Hệ thống cần chạy tác vụ xây dựng lại chỉ mục tìm kiếm. Tác vụ này kiểm tra tên chỉ mục, nguồn dữ liệu và tùy chọn tối ưu.
3. Hệ thống cần chạy tác vụ dọn kho lưu trữ. Tác vụ này xác định tuổi dữ liệu, điều kiện hết hạn và phạm vi cần dọn.
4. Mỗi loại tác vụ có thể được lên lịch, kiểm tra trước khi chạy và ghi nhận kết quả theo quy tắc riêng.

**Yêu cầu về môi trường thực thi**

1. Khi phát triển, tác vụ có thể chạy trực tiếp trên máy cục bộ.
2. Trong CI, tác vụ có thể chạy bên trong container với image và giới hạn tài nguyên đã cấu hình.
3. Trong production, tác vụ có thể được gửi tới cụm thực thi từ xa.
4. Nhóm vận hành có thể bổ sung một môi trường thực thi mới mà không thay đổi quy tắc nghiệp vụ của từng tác vụ.

**Yêu cầu phối hợp**

1. Một loại tác vụ có thể chạy ở nhiều môi trường.
2. Một môi trường có thể chạy nhiều loại tác vụ.
3. Việc thêm loại tác vụ mới không được yêu cầu sao chép mã khởi chạy cho từng môi trường.
4. Việc thêm môi trường mới không được yêu cầu viết lại quy tắc kiểm tra và chuẩn bị của từng tác vụ.
5. Một số tổ hợp có thể bị cấu hình từ chối nếu môi trường không có năng lực cần thiết; hệ thống phải báo lý do rõ ràng.

Đọc kỹ các câu này. Chúng mô tả hai loại câu hỏi khác nhau: **tác vụ cần làm gì** và **tác vụ được thực thi ở đâu, bằng cách nào**. Đây là hai ứng viên cho hai chiều Bridge.

## 2. Mô hình kế thừa ban đầu

Giả sử phiên bản đầu tiên được viết bằng các lớp kết hợp:

- LocalBackupTask
- ContainerBackupTask
- RemoteBackupTask
- LocalIndexRebuildTask
- ContainerIndexRebuildTask
- RemoteIndexRebuildTask
- LocalArchiveCleanupTask
- ContainerArchiveCleanupTask
- RemoteArchiveCleanupTask

Với ba loại tác vụ và ba môi trường, có thể xuất hiện chín lớp. Một lớp đại diện cho một cặp loại tác vụ và môi trường.

Đoạn mã rút gọn dưới đây minh họa vấn đề:

~~~java
final class LocalBackupTask {
    void execute(BackupRequest request) {
        validateBackupRequest(request);
        BackupPlan plan = createBackupPlan(request);
        localProcessRunner.run(plan.toCommand());
    }

    // Quy tắc kiểm tra và tạo kế hoạch sao lưu.
}

final class ContainerBackupTask {
    void execute(BackupRequest request) {
        validateBackupRequest(request);
        BackupPlan plan = createBackupPlan(request);
        containerClient.run("backup-image", plan.toArguments());
    }

    // Cùng quy tắc kiểm tra và tạo kế hoạch sao lưu.
}

final class RemoteBackupTask {
    void execute(BackupRequest request) {
        validateBackupRequest(request);
        BackupPlan plan = createBackupPlan(request);
        clusterClient.submit("backup-job", plan.toPayload());
    }

    // Cùng quy tắc kiểm tra và tạo kế hoạch sao lưu.
}
~~~

Ba lớp đều kiểm tra yêu cầu sao lưu và tạo kế hoạch sao lưu. Phần khác nhau chủ yếu là cách gửi kế hoạch tới môi trường thực thi. Nếu nhóm sửa quy tắc lưu giữ bản sao, có thể phải cập nhật nhiều lớp. Nếu thêm môi trường mới, nhóm lại phải tạo một lớp mới cho từng loại tác vụ.

Vấn đề không nằm ở việc có chín lớp tự thân. Vấn đề là hai lý do thay đổi đã bị gộp vào cùng một lớp: quy tắc của tác vụ và cách khởi chạy tác vụ.

## 3. Bài tập phân tích trước khi thiết kế

Hãy trả lời các câu hỏi sau dựa trên bộ yêu cầu:

1. Những danh từ hoặc nhóm yêu cầu nào mô tả các loại nghiệp vụ?
2. Những yêu cầu nào mô tả cách thực thi hoặc hạ tầng?
3. Nếu thêm một loại tác vụ mới, phần nào cần thay đổi? Phần nào có thể giữ nguyên?
4. Nếu thêm một môi trường thực thi mới, phần nào cần thay đổi? Phần nào có thể giữ nguyên?
5. Một tác vụ có thể dùng nhiều môi trường không? Một môi trường có thể chạy nhiều tác vụ không?
6. Có tổ hợp nào bị cấm bởi nghiệp vụ, hay chỉ bị từ chối do thiếu capability ở runtime?
7. Những dữ liệu nào thuộc tác vụ, những dữ liệu nào thuộc môi trường?

Trước khi xem lời giải, hãy thử viết hai tiêu đề cho hai trục thay đổi. Một cách đặt tên tốt mô tả trách nhiệm thay đổi, không chỉ sao chép tên của các lớp đang có.

## 4. Lời giải: nhận diện hai chiều biến thể

Từ yêu cầu, ta rút ra hai trục:

| Trục | Các biến thể | Trách nhiệm |
|---|---|---|
| Abstraction — loại tác vụ | BackupTask, IndexRebuildTask, ArchiveCleanupTask | Kiểm tra dữ liệu nghiệp vụ, tạo kế hoạch và diễn giải kết quả theo loại tác vụ |
| Implementation — môi trường thực thi | LocalExecutionEngine, ContainerExecutionEngine, RemoteClusterEngine | Chuyển kế hoạch trung lập thành lệnh, container job hoặc yêu cầu gửi tới cụm |

**Kiểm tra tính độc lập theo chiều thứ nhất:** nếu thêm một tác vụ nén dữ liệu, nhóm cần định nghĩa dữ liệu đầu vào, quy tắc kiểm tra và kế hoạch của tác vụ đó. Không cần sửa LocalExecutionEngine, ContainerExecutionEngine hoặc RemoteClusterEngine nếu hợp đồng kế hoạch đã đủ biểu đạt thao tác.

**Kiểm tra tính độc lập theo chiều thứ hai:** nếu thêm một môi trường thực thi dựa trên dịch vụ batch mới, nhóm cần tạo một implementor nhận kế hoạch và chuyển nó thành yêu cầu của dịch vụ đó. Không cần sửa BackupTask hoặc IndexRebuildTask nếu chúng chỉ phụ thuộc vào hợp đồng chung.

**Kiểm tra khả năng ghép:** yêu cầu nói rõ một loại tác vụ có thể chạy ở nhiều môi trường và một môi trường có thể chạy nhiều loại tác vụ. Vì vậy, hai chiều không bị ghép thành cặp cố định.

Đây là bằng chứng đủ mạnh để xem xét Bridge. Nếu yêu cầu chỉ có một loại tác vụ và một môi trường cố định, cấu trúc đơn giản hơn có thể phù hợp hơn.

## 5. Phân biệt trạng thái và dữ liệu của hai phía

Việc phân loại dữ liệu giúp xác định đúng ranh giới:

| Dữ liệu hoặc trạng thái | Chủ sở hữu phù hợp | Giải thích |
|---|---|---|
| Database name, backup scope, retention policy | BackupTask hoặc đối tượng miền của tác vụ | Mô tả ý nghĩa và quy tắc sao lưu |
| Index name, source, optimization options | IndexRebuildTask | Mô tả công việc xây dựng lại chỉ mục |
| Expiration age, cleanup scope | ArchiveCleanupTask | Mô tả chính sách dọn dữ liệu |
| Command executable, container image, endpoint cụm | ExecutionEngine cụ thể | Phụ thuộc môi trường |
| Connection pool, client SDK, trạng thái kết nối | ExecutionEngine hoặc thành phần hạ tầng | Phục vụ vận hành backend |
| CPU/memory quota, runtime credentials | Cấu hình môi trường hoặc engine | Không phải quy tắc nghiệp vụ của tác vụ |
| Task identifier, thời điểm bắt đầu, trạng thái nghiệp vụ | Abstraction hoặc kho trạng thái tác vụ | Theo dõi một lần chạy cụ thể |
| Process handle, remote job handle, container id | Engine hoặc kết quả kỹ thuật | Phụ thuộc cách thực thi |

Một ExecutionPlan có thể mang dữ liệu nghiệp vụ cần thiết để backend chạy tác vụ. Việc engine nhận database name hoặc task identifier không có nghĩa engine sở hữu trạng thái nghiệp vụ đó. Đó là dữ liệu đầu vào của một lần thực thi.

## 6. Phác thảo cấu trúc Bridge

Ta có thể mô hình hóa các vai trò như sau:

~~~mermaid
classDiagram
    class MaintenanceTask {
        <<Abstraction>>
        -ExecutionEngine engine
        +execute()
        #createPlan() ExecutionPlan
        #validate()
    }
    class BackupTask {
        <<Refined Abstraction>>
    }
    class IndexRebuildTask {
        <<Refined Abstraction>>
    }
    class ArchiveCleanupTask {
        <<Refined Abstraction>>
    }
    class ExecutionEngine {
        <<Implementor>>
        +submit(plan) ExecutionResult
    }
    class LocalExecutionEngine {
        <<Concrete Implementor>>
    }
    class ContainerExecutionEngine {
        <<Concrete Implementor>>
    }
    class RemoteClusterEngine {
        <<Concrete Implementor>>
    }
    MaintenanceTask <|-- BackupTask
    MaintenanceTask <|-- IndexRebuildTask
    MaintenanceTask <|-- ArchiveCleanupTask
    ExecutionEngine <|.. LocalExecutionEngine
    ExecutionEngine <|.. ContainerExecutionEngine
    ExecutionEngine <|.. RemoteClusterEngine
    MaintenanceTask --> ExecutionEngine : delegates
~~~

Abstraction giữ tham chiếu ExecutionEngine. Mỗi refined abstraction tạo ExecutionPlan phù hợp với loại tác vụ. Concrete implementor chuyển kế hoạch đó thành cách thực thi cụ thể.

Hợp đồng không nên chứa phương thức riêng như runBackupOnContainer() hoặc submitIndexRebuildToCluster(). Những tên này trộn loại tác vụ với môi trường. Hợp đồng nên mô tả thao tác chung, ví dụ submit(ExecutionPlan plan), còn kế hoạch mô tả tác vụ cần chạy.

## 7. Java sketch cho hai trục

Ví dụ sau dùng các lớp dữ liệu đơn giản để làm rõ luồng. Trong hệ thống thực tế, ExecutionPlan và ExecutionResult có thể chứa kiểu dữ liệu giàu hơn, validation, mã lỗi và thông tin theo dõi.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class ExecutionPlan {
    private final String operation;
    private final Map<String, String> arguments;

    ExecutionPlan(String operation, Map<String, String> arguments) {
        this.operation = Objects.requireNonNull(operation);
        this.arguments = Map.copyOf(arguments);
    }

    String operation() {
        return operation;
    }

    Map<String, String> arguments() {
        return arguments;
    }
}

final class ExecutionResult {
    private final String executionId;
    private final boolean accepted;

    ExecutionResult(String executionId, boolean accepted) {
        this.executionId = executionId;
        this.accepted = accepted;
    }

    String executionId() {
        return executionId;
    }

    boolean accepted() {
        return accepted;
    }
}

// Implementor: hợp đồng thực thi trung lập.
interface ExecutionEngine {
    ExecutionResult submit(ExecutionPlan plan);
}

// Concrete Implementor: chạy trực tiếp trên máy hiện tại.
final class LocalExecutionEngine implements ExecutionEngine {
    @Override
    public ExecutionResult submit(ExecutionPlan plan) {
        System.out.println("Local process: " + plan.operation()
                + " " + plan.arguments());
        return new ExecutionResult("local-001", true);
    }
}

// Concrete Implementor: gửi kế hoạch vào container runtime.
final class ContainerExecutionEngine implements ExecutionEngine {
    private final String image;

    ContainerExecutionEngine(String image) {
        this.image = Objects.requireNonNull(image);
    }

    @Override
    public ExecutionResult submit(ExecutionPlan plan) {
        System.out.println("Container image " + image
                + " runs " + plan.operation() + " " + plan.arguments());
        return new ExecutionResult("container-001", true);
    }
}

// Concrete Implementor: gửi kế hoạch đến cụm từ xa.
final class RemoteClusterEngine implements ExecutionEngine {
    private final String endpoint;

    RemoteClusterEngine(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
    }

    @Override
    public ExecutionResult submit(ExecutionPlan plan) {
        System.out.println("Submit to " + endpoint
                + ": " + plan.operation() + " " + plan.arguments());
        return new ExecutionResult("cluster-001", true);
    }
}

// Abstraction: giữ engine và điều phối luồng thực thi.
abstract class MaintenanceTask {
    private final ExecutionEngine engine;

    protected MaintenanceTask(ExecutionEngine engine) {
        this.engine = Objects.requireNonNull(engine);
    }

    protected abstract void validate();

    protected abstract ExecutionPlan createPlan();

    public final ExecutionResult execute() {
        validate();
        ExecutionPlan plan = createPlan();
        return engine.submit(plan);
    }
}

// Refined Abstraction: quy tắc riêng của tác vụ sao lưu.
final class BackupTask extends MaintenanceTask {
    private final String database;
    private final String scope;
    private final int retentionDays;

    BackupTask(ExecutionEngine engine, String database,
               String scope, int retentionDays) {
        super(engine);
        this.database = Objects.requireNonNull(database);
        this.scope = Objects.requireNonNull(scope);
        this.retentionDays = retentionDays;
    }

    @Override
    protected void validate() {
        if (database.isBlank() || scope.isBlank() || retentionDays < 1) {
            throw new IllegalArgumentException("Invalid backup request");
        }
    }

    @Override
    protected ExecutionPlan createPlan() {
        return new ExecutionPlan("backup", Map.of(
                "database", database,
                "scope", scope,
                "retentionDays", Integer.toString(retentionDays)));
    }
}

// Refined Abstraction: quy tắc riêng của tác vụ xây dựng lại chỉ mục.
final class IndexRebuildTask extends MaintenanceTask {
    private final String indexName;
    private final String source;

    IndexRebuildTask(ExecutionEngine engine, String indexName, String source) {
        super(engine);
        this.indexName = Objects.requireNonNull(indexName);
        this.source = Objects.requireNonNull(source);
    }

    @Override
    protected void validate() {
        if (indexName.isBlank() || source.isBlank()) {
            throw new IllegalArgumentException("Index and source are required");
        }
    }

    @Override
    protected ExecutionPlan createPlan() {
        return new ExecutionPlan("rebuild-index", Map.of(
                "index", indexName,
                "source", source));
    }
}

public class BridgeAxesExercise {
    public static void main(String[] args) {
        ExecutionEngine local = new LocalExecutionEngine();
        ExecutionEngine container =
                new ContainerExecutionEngine("maintenance:stable");
        ExecutionEngine cluster =
                new RemoteClusterEngine("https://jobs.internal");

        MaintenanceTask localBackup =
                new BackupTask(local, "orders", "full", 30);
        MaintenanceTask containerBackup =
                new BackupTask(container, "orders", "full", 30);
        MaintenanceTask remoteIndex =
                new IndexRebuildTask(cluster, "products", "catalog-db");

        localBackup.execute();
        containerBackup.execute();
        remoteIndex.execute();
    }
}
~~~

Điểm cần quan sát:

- BackupTask và IndexRebuildTask không tạo LocalExecutionEngine, ContainerExecutionEngine hoặc RemoteClusterEngine.
- Các lớp engine không cần kiểm tra đối tượng gọi là BackupTask hay IndexRebuildTask.
- Cùng một BackupTask có thể được ghép với engine cục bộ hoặc engine container.
- Việc thêm engine mới chỉ cần hiện thực ExecutionEngine nếu hợp đồng đã đủ.
- Việc thêm loại tác vụ mới chỉ cần tạo refined abstraction và kế hoạch phù hợp.

Ví dụ rút gọn chưa triển khai timeout, retry, hủy tác vụ, xác thực quyền hoặc lưu lịch sử. Các năng lực đó cần được thiết kế theo hợp đồng thực tế, nhưng không làm thay đổi cách nhận diện hai trục.

## 8. Kiểm tra ma trận và tổ hợp hợp lệ

Với ba loại tác vụ và ba engine, ma trận minh họa có chín cặp:

| Loại tác vụ / Engine | Local | Container | Remote cluster |
|---|---|---|---|
| Backup | Backup + Local | Backup + Container | Backup + Remote |
| Index rebuild | Index + Local | Index + Container | Index + Remote |
| Archive cleanup | Cleanup + Local | Cleanup + Container | Cleanup + Remote |

Trong yêu cầu hiện tại, cả chín cặp đều được dự kiến hỗ trợ. Nếu một tổ hợp không hợp lệ, cần mô tả lý do cụ thể. Ví dụ, một engine có thể không được cấp quyền truy cập vào nguồn dữ liệu hoặc không hỗ trợ một loại workload. Khi đó, factory hoặc lớp cấu hình có thể kiểm tra capability trước khi tạo tác vụ.

Không nên đặt các nhánh kiểm tra kiểu concrete engine bên trong từng task:

~~~java
if (engine instanceof ContainerExecutionEngine) {
    // Tự tạo container-specific arguments.
}
~~~

Cách này khiến abstraction biết chi tiết implementor và làm hai trục phụ thuộc trở lại. Nếu một kế hoạch cần capability đặc biệt, hãy mô hình hóa capability trong hợp đồng hoặc chọn engine phù hợp tại nơi cấu hình.

## 9. Phân biệt hai trục với những yếu tố không phải trục

Không phải mọi danh từ trong yêu cầu đều tạo thành một hierarchy. Hãy phân biệt:

| Yếu tố | Có phải trục Bridge trong bài này? | Lý do |
|---|---|---|
| Loại tác vụ | Có | Có quy tắc và dữ liệu nghiệp vụ khác nhau |
| Môi trường thực thi | Có | Có cách khởi chạy và hạ tầng khác nhau |
| Tên cơ sở dữ liệu | Không | Là dữ liệu đầu vào của BackupTask |
| Số ngày lưu giữ | Không | Là tham số/chính sách của tác vụ sao lưu |
| Container image | Không phải trục abstraction | Là cấu hình của ContainerExecutionEngine |
| Endpoint cụm | Không phải trục abstraction | Là cấu hình của RemoteClusterEngine |
| Mức CPU và memory | Thường là cấu hình engine hoặc plan | Chỉ trở thành chiều biến thể nếu có nhiều chính sách tài nguyên độc lập với hai trục đã chọn |

Một thuộc tính chỉ nên trở thành trục biến thể khi nó tạo ra một nhóm hành vi hoặc lý do thay đổi riêng. Không tạo lớp cho mỗi database, retentionDays hoặc container image nếu tham số và cấu hình đã biểu diễn đúng khác biệt.

## 10. Kiểm chứng hai chiều bằng phép thử thay đổi

Hãy dùng hai phép thử đối xứng:

**Thử thêm một loại tác vụ.** Giả sử thêm CompactArchiveTask. Ta cần định nghĩa đầu vào, validation và ExecutionPlan. Nếu phải sửa LocalExecutionEngine, ContainerExecutionEngine và RemoteClusterEngine chỉ để chúng nhận ra tên lớp CompactArchiveTask, hợp đồng implementor đang quá cụ thể hoặc abstraction đang truyền sai dữ liệu.

**Thử thêm một môi trường.** Giả sử thêm KubernetesExecutionEngine. Ta cần tạo lớp mới để chuyển ExecutionPlan thành workload của Kubernetes. Nếu phải sửa BackupTask và IndexRebuildTask để thêm các nhánh Kubernetes, abstraction đang phụ thuộc vào concrete implementor.

Một thiết kế Bridge tốt cho phép hai phép thử này hoàn thành ở hai phía riêng. Có thể cần cập nhật factory, cấu hình hoặc ma trận capability ở composition root; điều đó không có nghĩa quy tắc nghiệp vụ và engine đã bị ghép lại.

## 11. Bài tập mở rộng

Hãy dùng cùng bộ yêu cầu để thực hiện các nhiệm vụ:

1. Thêm loại tác vụ CompactArchiveTask với các tham số mức nén và phạm vi lưu trữ. Xác định dữ liệu nào thuộc abstraction và tạo ExecutionPlan nào.
2. Thêm KubernetesExecutionEngine. Nêu những cấu hình riêng của engine và cách nó nhận kế hoạch trung lập.
3. Giả sử Kubernetes không hỗ trợ một loại tác vụ vì chính sách bảo mật. Xác định nơi nên kiểm tra tổ hợp không hợp lệ và cách thông báo lỗi.
4. Giả sử engine từ xa trả về trạng thái “đã nhận” nhưng tác vụ chưa hoàn tất. Có cần phân biệt ExecutionResult với trạng thái nghiệp vụ của MaintenanceTask không? Giải thích.
5. Đề xuất unit test cho BackupTask bằng fake engine và contract test cho các ExecutionEngine.

### Gợi ý lời giải

- CompactArchiveTask là refined abstraction mới. Nó giữ quy tắc kiểm tra và tạo kế hoạch nén; không cần sửa các engine nếu hợp đồng ExecutionPlan biểu đạt được thao tác.
- KubernetesExecutionEngine là concrete implementor mới. Nó giữ endpoint, client, namespace và cấu hình runtime; chuyển plan thành workload.
- Ràng buộc bảo mật có thể nằm trong policy hoặc capability registry ở nơi ghép đối tượng. Nếu là quy tắc nghiệp vụ của tác vụ, abstraction vẫn phải xác minh phần đó; không để engine quyết định nội dung nghiệp vụ.
- “Đã nhận” là kết quả kỹ thuật của việc gửi workload, chưa nhất thiết là trạng thái hoàn tất nghiệp vụ. Có thể dùng execution handle để theo dõi tiến trình và một trạng thái task riêng.
- Fake engine có thể ghi nhận ExecutionPlan được gửi và trả ExecutionResult giả. Contract test xác minh mọi engine xử lý plan hợp lệ, báo lỗi theo hợp đồng và không làm sai dữ liệu đầu vào.

## 12. Tiêu chí tự đánh giá

Một lời giải tốt cần đạt các điểm sau:

| Tiêu chí | Đạt khi |
|---|---|
| Nhận diện trục | Gọi đúng loại tác vụ là abstraction và môi trường thực thi là implementation |
| Chứng minh độc lập | Trình bày được tác động khi thêm tác vụ và khi thêm engine |
| Phân loại dữ liệu | Không đưa cấu hình backend vào trạng thái nghiệp vụ của task |
| Hợp đồng | ExecutionEngine nhận dữ liệu trung lập, không chứa tên từng loại task |
| Ghép đối tượng | Task nhận engine qua constructor hoặc composition root |
| Tổ hợp | Phân biệt cặp hợp lệ với cặp bị từ chối do capability |
| Kiểm thử | Có unit test abstraction, contract test implementor và integration test cho cặp quan trọng |

## 13. Kết luận thiết kế

Từ bộ yêu cầu Java, hai chiều biến thể được nhận diện là loại tác vụ bảo trì và môi trường thực thi. Loại tác vụ giữ dữ liệu, quy tắc kiểm tra và cách tạo kế hoạch; môi trường thực thi giữ cách chuyển kế hoạch thành process, container workload hoặc remote job. Một tham chiếu ExecutionEngine nối hai phía bằng composition.

Phép thử quan trọng nhất là thay đổi độc lập: thêm một loại tác vụ không buộc sửa engine hiện có; thêm một engine không buộc sửa quy tắc của từng tác vụ. Khi yêu cầu và mã hiện tại chứng minh được điều đó, Bridge là lựa chọn có cơ sở. Nếu một phía chưa có biến thể thực tế hoặc các tổ hợp không cần ghép linh hoạt, hãy bắt đầu bằng thiết kế đơn giản hơn và chỉ tách hai trục khi áp lực thay đổi xuất hiện.
