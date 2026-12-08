# Đảo chiều phụ thuộc hoặc tách hợp đồng tại ranh giới phù hợp

> **Chương:** Ranh giới mô-đun  
> **Trọng tâm:** Khi một module phụ thuộc trực tiếp vào database, framework hoặc provider cụ thể, thay implementation có thể kéo theo sửa nhiều consumer. **Dependency Inversion** giúp đặt contract ở phía chính sách/use case và để adapter bên ngoài hiện thực contract đó. Khi các consumer cần những năng lực khác nhau, **tách contract/interface theo capability** giúp mỗi bên chỉ phụ thuộc vào điều nó thực sự dùng. Bài học hướng dẫn chọn giữa đảo chiều phụ thuộc, phân tách interface hoặc kết hợp cả hai; thiết kế contract theo ngữ nghĩa, kiểm soát dependency direction và kiểm chứng bằng contract/integration tests. Ví dụ xuyên suốt tách báo cáo học tập khỏi SQL, CSV/JSON và email provider mà không tạo abstraction thừa.

## Hai quyết định ở ranh giới: đảo chiều phụ thuộc và tách contract

Hai kỹ thuật thường đi cùng nhau nhưng giải quyết hai câu hỏi khác nhau:

- **Đảo chiều phụ thuộc (Dependency Inversion):** module chính sách/use case đang phụ thuộc vào chi tiết nào? Có thể để module chính sách định nghĩa contract mà chi tiết bên ngoài phải hiện thực không?
- **Tách contract (Interface Segregation):** contract hiện tại có hứa quá nhiều năng lực khiến consumer phải phụ thuộc hoặc implement những operation không cần/không hỗ trợ không?

| Tình huống | Hướng xử lý thường phù hợp | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Domain/application import ORM hoặc SDK cụ thể. | Dependency Inversion và Adapter. | Core có thể gọi một port theo ngữ nghĩa mà không biết vendor không? |
| Interface có read, write, delete, export và notify; consumer chỉ cần read. | Interface Segregation. | Consumer thực sự cần capability nào? |
| Core phụ thuộc interface do infrastructure sở hữu, contract lộ SQL details. | Đưa port về phía policy/use case và đổi contract theo ngữ nghĩa. | Ai là bên cần năng lực và sở hữu lời hứa? |
| Hai provider có API khác nhau nhưng cùng đáp ứng một use case. | Port chung ở application/domain và adapter riêng. | Hai provider có cùng semantics, lỗi và hậu điều kiện không? |
| Một interface quá rộng được chia thành các interface nhỏ nhưng core vẫn import SDK. | Cần cả hai kỹ thuật. | Đã tách capability và đảo chiều dependency chưa? |
| Một hàm thuần không có external dependency. | Có thể không cần interface hay DI. | Có lợi ích thay thế/testability thực tế nào không? |

**Dependency Inversion không có nghĩa mọi class phải implement interface.** Nó nhắm tới việc giữ chính sách cấp cao độc lập với chi tiết cấp thấp. **Interface Segregation không có nghĩa mỗi method cần một interface riêng.** Nó nhắm tới contract vừa đủ cho consumer và implementation.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt khi nào cần **Dependency Inversion**, khi nào cần **Interface Segregation**, và khi nào hai kỹ thuật cần phối hợp.
2. Đặt port/contract ở phía policy hoặc use case để dependency source code hướng vào abstraction có ý nghĩa.
3. Chia một interface rộng thành các capability phù hợp với consumer mà không tạo interface vụn vặt.
4. Thiết kế adapter để chuyển API/kiểu lỗi của database, file format hoặc provider sang contract nội bộ.
5. Xác định input/output/error, side effect, consistency và ownership của contract; tránh để representation hoặc SDK details rò qua boundary.
6. Kiểm chứng dependency direction bằng import graph, test doubles, contract tests và integration tests.
7. Áp dụng trong module boundary và change axis; tránh **God Module, SharedUtils, circular dependency, distributed monolith** và over-fragmentation.

## 1. Module boundary là gì?

Một module là một phần của hệ thống có **trách nhiệm, dữ liệu và hợp đồng sử dụng** đủ rõ để phần còn lại tương tác mà không cần biết chi tiết bên trong. Module có thể được triển khai dưới nhiều hình thức:

- Một package hoặc namespace trong monolith.
- Một library nội bộ có API công khai.
- Một bounded context trong mô hình domain.
- Một service có API/event contract và vòng đời triển khai riêng.
- Một module frontend hoặc worker có ownership rõ.

**Boundary** là nơi xác định:

- Ai sở hữu dữ liệu và invariant?
- Quyết định nghiệp vụ nào được thực hiện ở đây?
- Những operation nào consumer được phép gọi?
- Thông tin nào được công khai; chi tiết nào được giữ kín?
- Lỗi, transaction, consistency và version được hiểu thế nào?
- Module nào được phép phụ thuộc vào module nào?

Một folder tên analytics chưa chắc là module có boundary tốt nếu mọi file bên ngoài vẫn truy cập database model, private helper và internal state của nó. Ngược lại, một package nhỏ có public API rõ và implementation được che kín có thể đã là boundary có ích.

### 1.1. Boundary không đồng nghĩa với microservice

Một boundary có thể nằm **bên trong một process**. Không cần network, deployment pipeline hay message broker để áp dụng nguyên tắc đóng gói. Bắt đầu với package/module boundary trong monolith thường dễ refactor và kiểm chứng hơn.

Tách thành service độc lập làm tăng các chi phí: network failure, latency, retry, observability, data ownership, distributed transaction, versioning và vận hành. Chỉ nên tách deployment khi có nhu cầu thực về scale, isolation, ownership hoặc release cadence.

### 1.2. Boundary không chỉ là lớp trừu tượng

Một interface không tự tạo ra boundary nếu consumer vẫn nhận concrete object, đọc field nội bộ hoặc phụ thuộc vào implementation-specific error. Boundary cần **contract được tôn trọng** cả ở compile time lẫn runtime.

## 2. Vì sao boundary liên quan đến code smell?

Ranh giới yếu thường làm một nơi phải đổi vì nhiều lý do hoặc một quy tắc bị copy qua nhiều nơi.

| Code smell | Quan hệ với module boundary | Câu hỏi cần hỏi |
| --- | --- | --- |
| **Divergent Change** | Một module nhận nhiều lý do thay đổi độc lập. | Những phần nào nên có owner khác? |
| **Shotgun Surgery** | Một quy tắc bị phân tán qua nhiều module. | Có một owner cho quyết định này không? |
| **Feature Envy** | Module dùng nhiều dữ liệu/logic nội bộ của module khác. | Method đang ở sai owner hay contract quá thấp cấp? |
| **Inappropriate Intimacy** | Hai module biết quá nhiều cấu trúc bên trong nhau. | Có thể thay bằng API theo ý nghĩa nghiệp vụ không? |
| **Duplicate Code** | Cùng một quy tắc/tri thức bị nhân bản. | Đây là một nguồn tri thức hay hai policy độc lập? |
| **Large Class** | Một class/module gom nhiều trách nhiệm. | Các nhóm hành vi có cùng invariant và lý do thay đổi không? |
| **Middle Man** | Quá nhiều wrapper chỉ chuyển tiếp lời gọi. | Boundary có thực sự che giấu hoặc chuyển đổi điều gì không? |
| **Speculative Generality** | Tạo boundary/plugin/hierarchy cho biến thể chưa có nhu cầu. | Có consumer hoặc change axis thực tế không? |

Không phải cứ gặp một smell là phải tạo module mới. Đôi khi **Move Method** hoặc một hàm thuần là đủ; đôi khi cần thay đổi contract; đôi khi nên giữ cấu trúc hiện tại vì các phần thực sự cùng một trách nhiệm.

## 3. Tìm ranh giới bằng lý do thay đổi

Hãy bắt đầu từ những thay đổi đã xảy ra, không bắt đầu từ sơ đồ kiến trúc mong muốn.

### 3.1. Xác định các change axis

Một change axis là một nhóm lý do khiến một phần code thay đổi. Với hệ thống báo cáo học tập, có thể thấy:

| Change axis | Thay đổi điển hình | Nhóm code liên quan |
| --- | --- | --- |
| Định nghĩa KPI | Cách tổng hợp tỷ lệ hoàn thành, rounding, trường hợp không có bài. | Domain calculation/policy. |
| Data source | Schema, index, query, pagination, mapping. | Repository/persistence adapter. |
| File contract | CSV delimiter, JSON schema, encoding, filename. | Serializer/export adapter. |
| Notification | Email provider, retry, rate limit, delivery status. | Notification integration. |
| Presentation | Subject, copy, locale, layout. | Presenter/template. |
| API contract | Endpoint, auth, response DTO, compatibility. | Inbound adapter/API. |

Nếu một class bị sửa trong tất cả nhóm, có dấu hiệu **Divergent Change**. Nếu một quy tắc KPI cần chỉnh trong tất cả consumer, có dấu hiệu **Shotgun Surgery**.

### 3.2. Bằng chứng cần thu thập

- PR/commit gần đây và lý do thay đổi của từng PR.
- Người hoặc team chịu trách nhiệm cho yêu cầu.
- Method, field và dependency được dùng cùng nhau.
- Các invariant phải được giữ khi thao tác.
- Call graph và dependency graph.
- Test nào thay đổi khi đổi một trách nhiệm.
- Những bug do các bản copy của cùng một quy tắc lệch nhau.

**Co-change chỉ là tín hiệu.** Hai file thường đổi cùng nhau có thể cùng triển khai một contract; hai file ít khi đổi cùng nhau vẫn có thể cùng một domain invariant. Đọc nội dung thay đổi và hỏi vì sao chúng đổi.

### 3.3. Bản đồ ownership

Trước khi tách, ghi rõ:

| Câu hỏi | Ví dụ |
| --- | --- |
| Ai quyết định quy tắc? | Product/domain owner xác định completion rate. |
| Ai sở hữu dữ liệu? | Progress repository sở hữu cách đọc/mapping dữ liệu lưu trữ. |
| Ai sử dụng kết quả? | Dashboard, CSV export, email report. |
| Ai sở hữu side effect? | Mail gateway sở hữu delivery; storage adapter sở hữu persistence. |
| Ai giữ invariant? | Domain object hoặc policy theo trách nhiệm. |

Một module có thể có nhiều consumer nhưng vẫn có một owner của quyết định. **Consumer không tự trở thành owner chỉ vì nó cần dữ liệu.**

## 4. Cohesion và coupling

Hai khái niệm này giúp đánh giá boundary:

- **Cohesion:** các thành phần trong một module có liên quan chặt chẽ về trách nhiệm, dữ liệu và lý do thay đổi đến mức hợp lý không?
- **Coupling:** một module phụ thuộc vào bao nhiêu chi tiết hoặc quyết định của module khác, và mức độ phụ thuộc đó mạnh đến đâu?

Mục tiêu không phải coupling bằng zero. Module phải cộng tác để hệ thống làm việc. Mục tiêu là **coupling có chủ đích qua contract ổn định**, không phải phụ thuộc ngẫu nhiên vào representation.

### 4.1. Ví dụ cohesion thấp

Một class LearningPlatformTools có:

- calculateCompletionRate
- loadProgressRows
- renderCsv
- sendEmail
- validateAccessToken
- buildDashboardChart

Các method có thể đều phục vụ báo cáo, nhưng mỗi method có một lý do thay đổi riêng. Một thay đổi provider email không nên cần hiểu cách tính KPI; một thay đổi token auth không nên làm serializer đổi.

### 4.2. Ví dụ cohesion cao

Một CompletionRateCalculator có thể có các method calculate, validateInput, roundRate, buildSummary. Nếu tất cả cùng thực hiện và bảo vệ một định nghĩa completion rate, chúng có thể ở cùng module dù có nhiều method.

### 4.3. Coupling qua implementation detail

~~~typescript
// Consumer phụ thuộc vào cấu trúc nội bộ của module.
const completed = reportService.repository.rows
  .filter(row => row.courseId === courseId);
~~~

Consumer biết reportService có repository, repository giữ rows và rows có courseId. Thay schema hoặc storage có thể làm consumer hỏng.

Một contract tốt hơn:

~~~typescript
interface ProgressReader {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}
~~~

Consumer yêu cầu năng lực đọc dữ liệu theo một use case, không cần biết database hay object graph bên trong.

### 4.4. Coupling có thể đến từ kiểu dữ liệu

Nếu domain module trả về SqlProgressRow, PrismaBookingEntity hoặc VendorMailResponse, consumer bị kéo vào technology/schema của implementation. Dùng kiểu theo ý nghĩa miền hoặc application contract ở boundary phù hợp.

Không cần tạo DTO cho mọi object. Chỉ cần tách khi kiểu nội bộ thay đổi độc lập hoặc làm lộ representation không nên được consumer biết.

## 5. Ví dụ xuyên suốt: module báo cáo học tập

Giả sử một nền tảng học tập cần tạo báo cáo theo khóa học. Hợp đồng minh họa:

1. Mỗi dòng có learnerId, completedLessons, requiredLessons.
2. Completion rate được tính bằng **tổng completed / tổng required × 100**.
3. Nếu tổng required bằng 0, rate bằng 0.
4. Làm tròn một chữ số thập phân bằng Math.round(value * 10) / 10.
5. Dữ liệu đầu vào đã được xác thực, số bài là số nguyên không âm.
6. CSV/JSON là hai format xuất khác nhau; email chỉ cần một bản tóm tắt.
7. Bài dùng TypeScript và các port minh họa; không mô hình hóa database transaction hoặc provider thật.

Đây là giả định để học boundary. Một sản phẩm thực có thể dùng công thức KPI khác và phải xác nhận với owner nghiệp vụ.

### 5.1. Kiểu dữ liệu theo contract

~~~typescript
type LearnerProgressRow = Readonly<{
  learnerId: string;
  completedLessons: number;
  requiredLessons: number;
}>;

type CourseProgressReport = Readonly<{
  courseId: string;
  learnerCount: number;
  completedLessons: number;
  requiredLessons: number;
  completionRatePercent: number;
}>;

type ExportArtifact = Readonly<{
  fileName: string;
  contentType: string;
  body: string;
}>;

type ReportRecipient = Readonly<{ email: string }>;
~~~

Readonly<T> thể hiện ý định chỉ đọc ở TypeScript; nó không deep-freeze object trong runtime.

### 5.2. Trước refactoring: một module biết quá nhiều

~~~typescript
interface ProgressRepository {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}

interface MailGateway {
  send(input: {
    to: string;
    subject: string;
    text: string;
  }): Promise<void>;
}

class ReportModuleBefore {
  constructor(
    private readonly repository: ProgressRepository,
    private readonly mailer: MailGateway
  ) {}

  async build(courseId: string): Promise<CourseProgressReport> {
    const rows = await this.repository.loadRows(courseId);
    const completed = rows.reduce(
      (sum, row) => sum + row.completedLessons, 0
    );
    const required = rows.reduce(
      (sum, row) => sum + row.requiredLessons, 0
    );
    const rate = required === 0
      ? 0
      : Math.round(completed / required * 1000) / 10;

    return {
      courseId,
      learnerCount: rows.length,
      completedLessons: completed,
      requiredLessons: required,
      completionRatePercent: rate
    };
  }

  async exportCsv(courseId: string): Promise<ExportArtifact> {
    const report = await this.build(courseId);
    const body = [
      "courseId,learnerCount,completedLessons,requiredLessons,completionRatePercent",
      [
        report.courseId,
        report.learnerCount,
        report.completedLessons,
        report.requiredLessons,
        report.completionRatePercent
      ].join(",")
    ].join("\n") + "\n";

    return {
      fileName: courseId + "-progress.csv",
      contentType: "text/csv; charset=utf-8",
      body
    };
  }

  async exportJson(courseId: string): Promise<ExportArtifact> {
    const report = await this.build(courseId);
    return {
      fileName: courseId + "-progress.json",
      contentType: "application/json",
      body: JSON.stringify(report)
    };
  }

  async emailReport(
    courseId: string,
    recipient: ReportRecipient
  ): Promise<void> {
    const report = await this.build(courseId);
    await this.mailer.send({
      to: recipient.email,
      subject: "Course progress: " + courseId,
      text: "Completion: " + report.completionRatePercent + "%"
    });
  }
}
~~~

Code này có thể hoạt động đúng. Smell xuất hiện khi KPI, database, file format và email đều thay đổi độc lập nhưng buộc sửa cùng module.

### 5.3. Change matrix

| Lý do thay đổi | Vùng code cần thay đổi | Có nên tác động calculation? |
| --- | --- | --- |
| Đổi định nghĩa completion rate | KPI calculation/policy | Có. |
| Đổi database schema/index | Repository adapter/mapping | Không, nếu output contract giữ nguyên. |
| Đổi CSV delimiter/escaping | CSV serializer | Không. |
| Đổi JSON schema | JSON serializer/API contract | Không nhất thiết. |
| Đổi email provider | Mail adapter | Không. |
| Đổi email copy/locale | Composer/template | Không. |

### 5.4. Sơ đồ trước refactoring

~~~mermaid
flowchart TD
  A["ReportModuleBefore"] --> B["Repository / SQL"]
  A --> C["KPI calculation"]
  A --> D["CSV / JSON"]
  A --> E["Email gateway"]
  F["KPI policy change"] --> A
  G["Database schema change"] --> A
  H["Export contract change"] --> A
  I["Notification change"] --> A
~~~

Một module đang nhận nhiều mũi tên thay đổi độc lập.

## 5.5. Khi nào đảo chiều phụ thuộc?

Dependency Inversion Principle (DIP) khuyến khích:

1. **Policy cấp cao** không phụ thuộc trực tiếp vào chi tiết cấp thấp; cả hai phụ thuộc vào abstraction có ý nghĩa.
2. Abstraction diễn đạt **nhu cầu của policy**, còn implementation bên ngoài chuyển nhu cầu đó thành thao tác cụ thể.

Ví dụ, use case báo cáo cần đọc tiến độ theo courseId. Nó không cần biết query SQL, tên bảng hay ORM:

~~~typescript
interface ProgressReader {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}

class ProgressReportUseCase {
  constructor(
    private readonly reader: ProgressReader,
    private readonly calculator: CompletionRateCalculator
  ) {}

  async build(courseId: string): Promise<CourseProgressReport> {
    const rows = await this.reader.loadRows(courseId);
    return this.calculator.calculate({ courseId, rows });
  }
}
~~~

Implementation database phụ thuộc vào contract này:

~~~typescript
interface SqlClient {
  query<T>(sql: string, parameters: readonly unknown[]): Promise<T[]>;
}

class SqlProgressReader implements ProgressReader {
  constructor(private readonly sql: SqlClient) {}

  async loadRows(
    courseId: string
  ): Promise<readonly LearnerProgressRow[]> {
    const records = await this.sql.query<{
      learner_id: string;
      completed_lessons: number;
      required_lessons: number;
    }>(
      "SELECT learner_id, completed_lessons, required_lessons FROM progress WHERE course_id = ?",
      [courseId]
    );

    return records.map(record => ({
      learnerId: record.learner_id,
      completedLessons: record.completed_lessons,
      requiredLessons: record.required_lessons
    }));
  }
}
~~~

Mũi tên source dependency đi từ **SqlProgressReader** đến **ProgressReader**; use case chỉ biết contract. Khi thay SQL bằng cache hoặc API, core không cần import implementation mới.

### 5.6. Không phải mọi abstraction đều thuộc domain

Port nên đặt ở module cần năng lực đó hoặc nơi sở hữu use case. Nếu interface có tên và kiểu như PrismaProgressRepository, SqlTransactionOptions hoặc VendorMailResponse, abstraction vẫn bị chi tiết infrastructure chi phối.

Ngược lại, không cần đưa ProgressReader vào domain entity nếu chỉ application query dùng nó. Đặt port ở application boundary có thể đúng hơn. **Dependency direction được chọn theo policy/consumer**, không theo quy tắc mọi interface phải nằm trong domain.

## 5.7. Khi nào tách contract?

Giả sử một interface cũ:

~~~typescript
interface LearningDataService {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
  saveProgress(row: LearnerProgressRow): Promise<void>;
  deleteCourse(courseId: string): Promise<void>;
  exportCsv(courseId: string): Promise<ExportArtifact>;
  sendEmail(recipient: string, report: CourseProgressReport): Promise<void>;
}
~~~

Một dashboard chỉ cần đọc, nhưng phải mock hoặc nhận dependency có cả quyền save/delete/email. Một archive reader có thể buộc implement các method không hỗ trợ. Đây là dấu hiệu **fat interface**.

Tách theo capability mà consumer thật sự yêu cầu:

~~~typescript
interface ProgressReader {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}

interface ProgressWriter {
  saveProgress(row: LearnerProgressRow): Promise<void>;
}

interface CourseProgressRemover {
  deleteCourse(courseId: string): Promise<void>;
}

interface ReportExporter {
  exportCsv(courseId: string): Promise<ExportArtifact>;
}

interface ReportNotifier {
  sendEmail(
    recipient: string,
    report: CourseProgressReport
  ): Promise<void>;
}
~~~

Không phải mọi consumer phải nhận tất cả interface. Dashboard chỉ nhận ProgressReader; import job có thể nhận ProgressWriter; use case xóa khóa học nhận CourseProgressRemover.

**Không chia interface theo từng method một cách máy móc.** Nếu save/delete luôn là một capability được dùng cùng nhau và có chung semantics/owner, một ProgressCommands có thể hợp lý hơn.

### 5.8. Phân tách interface không tự đảo chiều dependency

Nếu domain import LearningDataService từ package ORM, rồi chia package ORM thành ProgressReader và ProgressWriter, source dependency vẫn hướng vào infrastructure. Cần kiểm tra cả hai:

- Contract có vừa đủ theo consumer không?
- Contract có được sở hữu ở phía policy/use case không?

Đây là lý do hai kỹ thuật thường phối hợp, nhưng không đồng nghĩa nhau.

## 6. Thiết kế boundary sau refactoring

Ta tách các trách nhiệm theo contract, không theo số method:

- **ProgressRepository:** đọc dữ liệu tiến độ.
- **CompletionRateCalculator:** tính một định nghĩa KPI.
- **ReportSerializer:** chuyển report thành artifact.
- **ProgressEmailComposer:** tạo nội dung thông báo.
- **MailGateway:** gửi thông báo qua provider.
- **ProgressReportUseCase:** điều phối một use case báo cáo.

### 6.1. Calculator không biết persistence

~~~typescript
class CompletionRateCalculator {
  calculate(input: {
    courseId: string;
    rows: readonly LearnerProgressRow[];
  }): CourseProgressReport {
    const completed = input.rows.reduce(
      (sum, row) => sum + row.completedLessons, 0
    );
    const required = input.rows.reduce(
      (sum, row) => sum + row.requiredLessons, 0
    );

    return {
      courseId: input.courseId,
      learnerCount: input.rows.length,
      completedLessons: completed,
      requiredLessons: required,
      completionRatePercent: required === 0
        ? 0
        : Math.round(completed / required * 1000) / 10
    };
  }
}
~~~

Đây là hàm tính thuần theo input đã xác thực. Nếu định nghĩa KPI thay đổi, module này và test của nó là owner. Nó không cần biết SQL, mail gateway hoặc HTTP.

### 6.2. Serializer có contract riêng

~~~typescript
interface ReportSerializer {
  serialize(report: CourseProgressReport): ExportArtifact;
}

class JsonReportSerializer implements ReportSerializer {
  serialize(report: CourseProgressReport): ExportArtifact {
    return {
      fileName: report.courseId + "-progress.json",
      contentType: "application/json",
      body: JSON.stringify(report)
    };
  }
}
~~~

CSV serializer có thể triển khai cùng contract nhưng phải kiểm tra quoting, delimiter, newline và encoding. Nếu CSV format đổi, calculator không cần đổi.

### 6.3. Email composer và gateway là hai trách nhiệm khác nhau

~~~typescript
class ProgressEmailComposer {
  compose(report: CourseProgressReport): {
    subject: string;
    text: string;
  } {
    return {
      subject: "Course progress: " + report.courseId,
      text: "Completion: " + report.completionRatePercent + "%"
    };
  }
}

interface MailGateway {
  send(input: {
    to: string;
    subject: string;
    text: string;
  }): Promise<void>;
}
~~~

Composer sở hữu nội dung; gateway sở hữu delivery, provider error và retry contract. Đổi ngôn ngữ email không cần sửa provider adapter; đổi provider không cần sửa công thức KPI.

### 6.4. Application service phối hợp các module

~~~typescript
class ProgressReportUseCase {
  constructor(
    private readonly repository: ProgressRepository,
    private readonly calculator: CompletionRateCalculator,
    private readonly serializer: ReportSerializer,
    private readonly composer: ProgressEmailComposer,
    private readonly mailer: MailGateway
  ) {}

  async build(courseId: string): Promise<CourseProgressReport> {
    const rows = await this.repository.loadRows(courseId);
    return this.calculator.calculate({ courseId, rows });
  }

  async exportJson(courseId: string): Promise<ExportArtifact> {
    return this.serializer.serialize(await this.build(courseId));
  }

  async email(
    courseId: string,
    recipient: ReportRecipient
  ): Promise<void> {
    const report = await this.build(courseId);
    const message = this.composer.compose(report);
    await this.mailer.send({
      to: recipient.email,
      subject: message.subject,
      text: message.text
    });
  }
}
~~~

Application service vẫn có nhiều dependency, nhưng chúng cùng phục vụ **một use case điều phối báo cáo**. Nếu sau này export và email có lifecycle, authorization hoặc transaction khác nhau, có thể tách thành use case riêng. Không áp dụng quy tắc “mỗi class chỉ có một method”.

### 6.5. Sơ đồ sau refactoring

~~~mermaid
flowchart TD
  U["ProgressReportUseCase"] --> R["ProgressRepository"]
  U --> C["CompletionRateCalculator"]
  U --> S["ReportSerializer"]
  U --> E["ProgressEmailComposer"]
  U --> M["MailGateway"]
  R --> U
  C --> U
  S --> A["ExportArtifact"]
  E --> M
~~~

### 6.6. Hướng phụ thuộc

Một quy tắc thực dụng là **policy/domain không phụ thuộc vào chi tiết framework hoặc provider**. Adapter ở ngoài có thể phụ thuộc vào contract của ứng dụng/domain; core không cần import ORM, web framework hay SDK email.

~~~mermaid
flowchart LR
  subgraph Outer["Boundary / infrastructure"]
    DB["SQL / ORM adapter"]
    HTTP["HTTP controller"]
    SMTP["Mail provider adapter"]
  end
  subgraph Core["Application / domain"]
    PORT["ProgressRepository / MailGateway"]
    USE["ProgressReportUseCase"]
    KPI["CompletionRateCalculator"]
  end
  DB --> PORT
  SMTP --> PORT
  HTTP --> USE
  USE --> PORT
  USE --> KPI
~~~

Sơ đồ thể hiện dependency hướng vào contract. Cách tổ chức folder và build tool phải thực thi được hướng phụ thuộc đó; vẽ mũi tên đúng nhưng import ngược vẫn tạo coupling.

## 7. Public contract và encapsulation

Một boundary tốt công bố **điều consumer cần biết**, không công bố mọi chi tiết của implementation.

### 7.1. Contract nên diễn đạt năng lực

~~~typescript
interface ProgressReader {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}
~~~

Consumer cần đọc tiến độ. Nó không cần biết có SQL, cache, ORM hay API ngoài.

Một contract quá thấp cấp:

~~~typescript
interface LeakyProgressRepository {
  connection: unknown;
  tableName: string;
  rows: LearnerProgressRow[];
  refreshCache(): Promise<void>;
}
~~~

Contract này để lộ representation và buộc consumer hiểu chi tiết nội bộ. unknown trong ví dụ không giải quyết được sự rò rỉ; nó chỉ làm kiểu ít cụ thể hơn.

### 7.2. Đừng trả entity nội bộ cho mọi consumer

Nếu dashboard chỉ cần courseId, learnerCount và completionRatePercent, hãy cân nhắc DTO phù hợp thay vì trả một ORM entity chứa email, access token, internal flags và quan hệ database.

Nhưng không cần DTO mới cho mọi function. Khi kiểu domain đã đúng với contract và không lộ implementation, tái sử dụng có thể hợp lý.

### 7.3. Lỗi là một phần của contract

Consumer cần biết course không tồn tại, caller không có quyền, data source tạm thời không khả dụng, input không hợp lệ và serialization không thể biểu diễn dữ liệu. Không để lỗi ORM hoặc SDK rò khắp core; adapter có thể chuyển chúng sang error/result có nghĩa. Không biến mọi lỗi thành null hoặc empty report để “đơn giản hóa interface”.

### 7.4. Side effect và consistency cũng thuộc contract

Một method send resolve có nghĩa provider đã nhận yêu cầu hay email đã đến hộp thư? Một method save resolve có nghĩa dữ liệu đã commit hay mới vào buffer? Contract phải nói rõ điều mà consumer được phép giả định.

Boundary tốt không che giấu các bảo đảm quan trọng; nó **đặt chúng thành lời hứa rõ ràng**.

## 8. Chọn boundary theo business capability và bounded context

### 8.1. Business capability

Một business capability mô tả **khả năng nghiệp vụ mà tổ chức cung cấp**, ví dụ Enrollment, Learning Progress, Reporting, Notification và Payment. Đây là cách nhìn hữu ích để khám phá boundary, nhưng không có nghĩa mỗi capability phải là microservice. Trong monolith, chúng có thể là module/package với API nội bộ.

### 8.2. Bounded context

Trong Domain-Driven Design, bounded context là ranh giới nơi một mô hình và ngôn ngữ miền có ý nghĩa nhất quán. Cùng một từ như Course, Enrollment hoặc Payment có thể có nghĩa/thuộc tính khác nhau ở các context.

Ví dụ:

- Learning context quan tâm learner đã hoàn thành bài nào.
- Billing context quan tâm khoản phải thu, giao dịch và hóa đơn.
- Notification context quan tâm người nhận, template, delivery status.

Không chia module chỉ vì cùng có class Course. Cần hiểu **ngữ nghĩa và invariant** trong từng context.

### 8.3. Không chia bounded context theo bảng database

Một bảng có thể phục vụ nhiều use case; một context có thể lưu dữ liệu ở nhiều bảng. Chia module theo schema vật lý dễ làm domain phụ thuộc vào cấu trúc lưu trữ và tạo coupling khi migration.

Hãy bắt đầu từ **ngôn ngữ, quyết định, ownership và vòng đời thay đổi**, rồi ánh xạ sang persistence.

## 9. Chọn loại boundary phù hợp

| Boundary | Dùng khi | Contract thường thấy | Chi phí cần cân nhắc |
| --- | --- | --- | --- |
| Function/module nội bộ | Một trách nhiệm thuần, ít state. | Input/output typed function. | Import dependency và visibility. |
| Package/library | Nhiều consumer cần một API ổn định. | Exported types/functions. | Versioning, compatibility, dependency direction. |
| Domain aggregate/policy | Cần giữ invariant hoặc quyết định nghiệp vụ. | Domain operation/value/result. | Transaction boundary và lifecycle. |
| Adapter/port | Cần cô lập database, SDK, file hoặc transport. | Interface và mapping/error. | Mapping overhead và contract tests. |
| Bounded context | Mô hình/ngôn ngữ miền khác nhau. | Context API, event, ACL. | Đồng bộ và ownership liên context. |
| Independently deployed service | Có nhu cầu scale/ownership/release isolation thật. | Network API/event/version. | Network failure, observability, deployment, data consistency. |

**Chọn boundary nhỏ nhất giải quyết vấn đề có thật.** Không cần microservice để chữa một method đặt sai class.

## 10. Anti-pattern ở ranh giới module

### 10.1. God Module và SharedUtils

Một module Common hoặc PlatformCore chứa mọi loại helper, config, domain logic và integration. Mọi nơi import nó, thay đổi nhỏ có blast radius lớn. SharedUtils chứa calculation, format email, query SQL và auth validation chỉ tạo một điểm tập trung mới.

**Cách xem xét:** chia theo owner/meaningful capability, giữ shared primitive thật sự dùng chung và ổn định.

### 10.2. Circular dependency

Module A import B, B lại import A. Build graph và ownership trở nên khó hiểu; thay đổi contract một bên kéo theo bên kia.

**Cách xem xét:** tìm dependency ngược, đưa contract về nơi consumer sở hữu, dùng event/port hoặc tái cấu trúc một module thứ ba chỉ khi nó biểu diễn abstraction có thật.

### 10.3. Distributed monolith

Hệ thống chia thành nhiều service nhưng một thay đổi đơn giản vẫn yêu cầu deploy đồng thời, schema chung và gọi đồng bộ qua nhiều hop. Đây là coupling mạng cao dù code đã chia process.

**Cách xem xét:** làm rõ data ownership, API compatibility, async boundary và khả năng deploy độc lập. Không dùng số service làm thước đo modularity.

### 10.4. Leaky abstraction

Module công bố interface nhưng consumer cần đọc private field, SQL table hoặc vendor response để hoàn thành công việc. Nâng contract lên ngữ nghĩa nghiệp vụ; chuyển mapping vào adapter; không công bố representation nếu consumer không cần.

### 10.5. Middle Man và wrapper vô nghĩa

Một chuỗi ReportFacade → ReportManager → ReportService → ReportHelper chỉ forward cùng tham số và kết quả không tạo boundary có ích. Giữ facade nếu nó bảo vệ API/compatibility hoặc điều phối thực sự; bỏ tầng chỉ làm tăng indirection.

### 10.6. Speculative boundary

Tạo plugin registry, generic provider framework và nhiều interface cho những biến thể chưa tồn tại. Bắt đầu với implementation đơn giản; thêm extension point khi có consumer, yêu cầu thay thế hoặc ranh giới triển khai thực.

## 11. Kiểm thử boundary và contract

Một boundary tốt giúp test một trách nhiệm mà không phải dựng mọi hệ thống liên quan. Tuy vậy, unit test riêng không thay thế contract/integration tests ở ranh giới thật.

### 11.1. Test calculator độc lập

~~~typescript
describe("CompletionRateCalculator", () => {
  const calculator = new CompletionRateCalculator();

  it("calculates the weighted completion rate", () => {
    expect(calculator.calculate({
      courseId: "course-1",
      rows: [
        { learnerId: "L-1", completedLessons: 3, requiredLessons: 4 },
        { learnerId: "L-2", completedLessons: 1, requiredLessons: 2 }
      ]
    })).toEqual({
      courseId: "course-1",
      learnerCount: 2,
      completedLessons: 4,
      requiredLessons: 6,
      completionRatePercent: 66.7
    });
  });

  it("returns zero when no lessons are required", () => {
    expect(calculator.calculate({
      courseId: "empty",
      rows: [{
        learnerId: "L-1",
        completedLessons: 0,
        requiredLessons: 0
      }]
    }).completionRatePercent).toBe(0);
  });

  it("does not mutate input rows", () => {
    const rows = [{
      learnerId: "L-1",
      completedLessons: 1,
      requiredLessons: 2
    }];
    const before = rows.map(row => ({ ...row }));

    calculator.calculate({ courseId: "course-1", rows });

    expect(rows).toEqual(before);
  });
});
~~~

Test này không cần database hoặc mail gateway. Nó xác nhận contract calculation theo giả định của bài.

### 11.2. Test serializer độc lập

~~~typescript
describe("JsonReportSerializer", () => {
  it("serializes the supplied report without recalculating it", () => {
    const serializer = new JsonReportSerializer();
    const report: CourseProgressReport = {
      courseId: "course-1",
      learnerCount: 2,
      completedLessons: 4,
      requiredLessons: 6,
      completionRatePercent: 66.7
    };

    const artifact = serializer.serialize(report);

    expect(artifact.fileName).toBe("course-1-progress.json");
    expect(artifact.contentType).toBe("application/json");
    expect(JSON.parse(artifact.body)).toEqual(report);
  });
});
~~~

CSV cần test delimiter, quote, newline, Unicode, encoding và chính sách an toàn theo consumer nếu dữ liệu có thể chứa công thức bảng tính. Không để một snapshot duy nhất thay thế test contract.

### 11.3. Test application orchestration bằng fake

~~~typescript
describe("ProgressReportUseCase", () => {
  it("loads, calculates, composes and sends a report", async () => {
    const repository: ProgressRepository = {
      loadRows: async () => [{
        learnerId: "L-1",
        completedLessons: 1,
        requiredLessons: 2
      }]
    };
    const calls: Array<{
      to: string;
      subject: string;
      text: string;
    }> = [];
    const mailer: MailGateway = {
      send: async input => { calls.push(input); }
    };
    const useCase = new ProgressReportUseCase(
      repository,
      new CompletionRateCalculator(),
      new JsonReportSerializer(),
      new ProgressEmailComposer(),
      mailer
    );

    await useCase.email("course-1", { email: "lead@example.test" });

    expect(calls).toEqual([{
      to: "lead@example.test",
      subject: "Course progress: course-1",
      text: "Completion: 50%"
    }]);
  });
});
~~~

Đây là test minh họa với fake, không gửi email thật. Integration test riêng cần kiểm tra adapter provider, template, delivery state, retry và lỗi thực tế.

### 11.4. Contract tests cho adapter

Nếu có nhiều implementation của ProgressReader, chạy cùng bộ contract tests trên từng implementation để kiểm tra:

- Kết quả có đúng kiểu và semantics.
- Không tìm thấy dữ liệu có biểu diễn nhất quán.
- Lỗi quyền và lỗi hạ tầng không bị biến thành empty result.
- Thứ tự, pagination và consistency được công bố.
- Input không bị mutate nếu contract hứa chỉ đọc.

Contract test không chứng minh toàn bộ performance hoặc security; vẫn cần integration/operational checks phù hợp.

## 12. Quy trình thiết kế và di chuyển boundary

### Bước 1 — Phát biểu vấn đề

Viết một câu cụ thể: “Module báo cáo thay đổi khi đổi KPI, database schema, CSV format và email provider; các lý do này có thể tách theo owner.”

### Bước 2 — Thu thập bằng chứng

Đọc PR/bug, call sites, dependencies, fields, tests và package imports. Phân biệt dữ kiện với giả thuyết.

### Bước 3 — Lập change matrix

Đối chiếu từng lý do thay đổi với nhóm method, data, tests và config bị tác động. Xác định phần nào cùng bảo vệ invariant, phần nào độc lập.

### Bước 4 — Chọn owner và contract

Định nghĩa ai sở hữu calculation, persistence, serialization, notification và orchestration. Ghi input/output/error, side effects và consistency.

### Bước 5 — Viết characterization tests

Ghi lại hành vi đúng hiện tại: KPI, input rỗng, rounding, CSV/JSON, repository mapping, email payload. Nếu phát hiện bug, cân nhắc tách bug fix khỏi structural refactor.

### Bước 6 — Tách một trách nhiệm nhỏ

Bắt đầu bằng calculator thuần hoặc serializer. Move method và dữ liệu cùng nhau; không tạo class chỉ forward.

### Bước 7 — Đảo chiều phụ thuộc khi cần

Đặt port ở nơi consumer cần năng lực; adapter bên ngoài implement port. Không để core import ORM, framework hoặc vendor SDK.

### Bước 8 — Di chuyển consumer theo nhóm

Chuyển API, export, email hoặc job; xác minh contract mỗi nhóm. Giữ adapter/facade tạm thời nếu cần tương thích.

### Bước 9 — Kiểm tra graph và vòng phụ thuộc

Rà import direction, public exports, package boundaries, generated code và dependency injection. Một folder mới không đủ nếu import graph vẫn vòng.

### Bước 10 — Đánh giá lại change impact

Giả lập thay đổi KPI, schema DB và provider email. Xem owner/module nào phải đổi và test nào bị tác động.

### Bước 11 — Dừng khi boundary đủ rõ

Dừng khi các phần cùng thay đổi có owner phù hợp, consumer chỉ phụ thuộc contract cần thiết, test độc lập được ở boundary đúng và không xuất hiện abstraction chưa có nhu cầu.

## 13. Đo chất lượng boundary

Không có một metric đơn lẻ chứng minh boundary tốt. Kết hợp các bằng chứng:

| Chỉ số/bằng chứng | Câu hỏi | Giới hạn |
| --- | --- | --- |
| **Change frequency theo lý do** | Module đổi vì bao nhiêu loại yêu cầu độc lập? | Churn cao có thể phản ánh module quan trọng. |
| **Co-change** | Những phần nào thường thay cùng nhau? | PR lớn hoặc release gây nhiễu. |
| **Dependency breadth** | Module phụ thuộc bao nhiêu package/provider? | Số import không đo được ý nghĩa coupling. |
| **Public API size** | Consumer phải biết bao nhiêu operation/type? | API nhỏ nhưng lộ representation vẫn kém. |
| **Fan-in/fan-out** | Có bao nhiêu consumer và dependency? | Nhiều consumer có thể là dấu hiệu module hữu ích. |
| **Circular dependencies** | Có chu trình giữa các module không? | Cần xem dependency runtime và build-time. |
| **Test setup cost** | Test một policy có phải dựng DB/mail/network không? | Một số integration tests vẫn cần toàn hệ thống. |
| **Change blast radius** | Đổi provider có làm KPI hoặc domain tests đổi không? | Một contract public đổi hợp lệ có thể ảnh hưởng nhiều consumer. |
| **Contract violations** | Consumer có đọc internal field hoặc dựa vào lỗi vendor không? | Cần code review và runtime evidence. |
| **Deployment coupling** | Có cần release đồng thời nhiều service không? | Có thể là business workflow/version constraint hợp lệ. |

### 13.1. Dấu hiệu boundary có ích

- Thay schema database chủ yếu ảnh hưởng persistence adapter và mapping tests.
- Thay định nghĩa KPI chủ yếu ảnh hưởng policy/calculator và expected tests.
- Thay email provider chủ yếu ảnh hưởng adapter và integration tests.
- Consumer không đọc private state hoặc vendor response.
- Module có thể test qua contract nhỏ.
- Thay đổi API có kế hoạch version/compatibility rõ.

### 13.2. Dấu hiệu boundary chưa tốt

- Consumer import sâu vào internal folders.
- Module phụ thuộc ngược vào consumer hoặc có vòng import.
- Một change axis phải sửa nhiều nơi tự quyết định.
- Một module phải thay đổi vì nhiều nhóm trách nhiệm không liên quan.
- Interface có nhiều method NotSupported hoặc DTO lộ ORM schema.
- Tách service nhưng vẫn cần deploy đồng thời và share database.

## 14. Tình huống đối chiếu

### A — Một folder mới nhưng coupling không đổi

Team chuyển các file vào folder analytics, nhưng controller vẫn đọc ORM entity và gọi private helpers. Đây chưa phải boundary; cần public contract và encapsulation.

### B — Một package nhỏ có API rõ

Calculator package chỉ export calculate(input) và report type. Persistence, UI và email không truy cập implementation. Đây có thể là boundary hữu ích dù package nhỏ.

### C — Một service cho mỗi class

Team tách calculator, validator, mapper, formatter thành bốn microservices. Latency và failure handling tăng, thay đổi vẫn phải deploy cùng nhau. Đây có thể là distributed monolith/over-fragmentation.

### D — Domain phụ thuộc ORM

Entity domain import Prisma model để đọc field. Schema migration làm domain đổi. Cần mapping ở persistence adapter và domain type có ý nghĩa.

### E — Adapter che provider

MailGateway chuyển provider errors thành kết quả có nghĩa; application không biết SDK. Đây là boundary có giá trị nếu contract giữ đúng semantics retry/delivery.

### F — Adapter chỉ forward

Wrapper chỉ gọi cùng method với cùng type, không bảo vệ compatibility hay chuyển đổi. Có thể là Middle Man; xem có lý do giữ hay nên bỏ.

### G — Bounded context dùng chung tên

Learning và Billing đều có Course nhưng một bên quan tâm tiến độ, bên kia quan tâm khoản phí. Không ép dùng cùng entity chỉ vì tên giống.

### H — Nhiều consumer, một owner

Dashboard, CSV và email cùng dùng completion rate. Một calculator/policy sở hữu định nghĩa; consumer nhận report. Đây là boundary có ích.

### I — Cùng số liệu, hai định nghĩa

Dashboard tính trung bình tỷ lệ từng learner, finance tính tổng completed chia tổng required. Không gom thành một KPI chung nếu semantics khác; đặt tên và owner riêng.

### J — Public API đổi version

Server, SDK, docs và generated types cùng đổi theo API version. Đây có thể là migration hợp lệ, không tự là Shotgun Surgery.

### K — Circular dependency

Reporting import Notification để gửi mail, Notification import Reporting để lấy KPI. Đặt contract ở application boundary hoặc truyền report DTO; không để hai module phụ thuộc lẫn nhau.

### L — Shared database giữa service

Hai service độc lập cùng ghi trực tiếp bảng booking. Boundary dữ liệu chưa rõ; cần ownership và API/event contract trước khi kỳ vọng deploy độc lập.

### M — Module dùng global config

Calculator đọc mutable global setting theo tenant. Request đồng thời có thể dùng nhầm policy. Chọn config theo scope, version và input rõ ràng.

### N — Test module cần network

Unit test calculator phải gọi DB và mail. Có thể logic chưa được tách khỏi I/O; chuyển input đã load vào calculator và giữ integration test riêng.

### O — Interface quá rộng

ProgressReader có load, save, delete, sendEmail và export. Consumer chỉ đọc nhưng phải mock tất cả. Tách capability theo nhu cầu thật.

### P — Interface quá nhỏ và quá nhiều

Mỗi field có một interface riêng dù không có invariant/consumer khác nhau. Có thể over-fragmentation; nhóm contract theo năng lực có ý nghĩa.

### Q — Một aggregate lớn nhưng cohesive

Enrollment có nhiều operation cùng bảo vệ vòng đời ghi danh. Không tách chỉ vì LOC; xem invariant và change axis.

### R — Một module có nhiều owner

Product, data và notification đều yêu cầu thay đổi ReportModule. Đây là tín hiệu Divergent Change; xác minh vùng code và lý do trước khi tách.

## 15. Bài tập tự kiểm tra

### Bài 1 — Folder có phải boundary?

Các file được chuyển vào folder analytics nhưng consumer vẫn đọc internal field.

**Gợi ý:** Chưa. Cần contract, encapsulation và dependency direction.

### Bài 2 — Nhiều method có phải module xấu?

Một calculator có calculate, validateInput, roundRate, buildSummary cùng bảo vệ một định nghĩa KPI.

**Gợi ý:** Không tự động. Các hành vi có cohesion và lý do thay đổi chung.

### Bài 3 — Nhiều lý do đổi

ReportModule đổi khi schema DB, KPI, CSV và mail provider đổi.

**Gợi ý:** Divergent Change; tìm change axis và tách owner phù hợp.

### Bài 4 — Một lý do, nhiều nơi

Một công thức KPI được copy ở dashboard, email và export.

**Gợi ý:** Shotgun Surgery/duplicate decision; tạo một owner cho phép tính.

### Bài 5 — Có nên tách microservice?

Một method tính rate đang đặt sai class trong monolith.

**Gợi ý:** Thường bắt đầu bằng Move Method/Extract Module; chưa có lý do để thêm network boundary.

### Bài 6 — Domain import ORM

Domain type trực tiếp dùng generated ORM entity.

**Gợi ý:** Cân nhắc mapping ở persistence adapter và contract domain/application.

### Bài 7 — DTO cho mọi function?

Một function thuần nhận hai primitive và trả number.

**Gợi ý:** Không cần DTO nếu không có semantics/invariant cần nhóm; tránh abstraction thừa.

### Bài 8 — Adapter chỉ forward

Adapter không mapping, không giữ compatibility và chỉ gọi một method giống hệt.

**Gợi ý:** Có thể là Middle Man; bỏ nếu không có boundary có ích.

### Bài 9 — Cùng tên Course

Learning và Billing có hai mô hình Course khác nhau.

**Gợi ý:** Giữ model theo bounded context nếu semantics/invariant khác; không ép share entity.

### Bài 10 — Mail provider đổi

Đổi provider làm calculator test phải sửa.

**Gợi ý:** Boundary notification chưa tách; dùng MailGateway adapter và test integration riêng.

### Bài 11 — Lỗi bị nuốt

Repository adapter catch mọi lỗi rồi trả [].

**Gợi ý:** Contract sai nghĩa; phân biệt empty result với unavailable/permission/error.

### Bài 12 — SharedUtils

SharedUtils có SQL, KPI, auth và email.

**Gợi ý:** God Module; đặt logic theo owner, chỉ giữ primitive thuần có semantics dùng chung.

### Bài 13 — Nhiều service cần deploy cùng lúc

Một thay đổi contract nhỏ buộc release đồng thời bốn service.

**Gợi ý:** Có thể distributed monolith hoặc versioning chưa tốt; xem data ownership, backward compatibility và async contract.

### Bài 14 — Config theo tenant

Tenant A/B có policy khác nhau; calculator đọc global mutable config.

**Gợi ý:** Truyền policy/config đã chọn theo tenant và version; tránh shared mutable state.

### Bài 15 — Test contract

Hai implementation của ProgressReader cần cùng behavior khi không tìm thấy dữ liệu.

**Gợi ý:** Chạy contract test chung; kiểm tra lỗi và semantics, không chỉ kiểu trả về.

### Bài 16 — Tách class làm tăng mapping

Sau refactor, mỗi method tạo ba DTO tương đương.

**Gợi ý:** Rà lại boundary và mapping; gộp phần không có lý do thay đổi độc lập.

### Bài 17 — Public API cần migration

Một package có consumer ngoài repository.

**Gợi ý:** Version/deprecation/compatibility plan; grep nội bộ không đủ chứng minh không có consumer.

### Bài 18 — Boundary và team ownership

Một team sở hữu ba module nhưng mỗi module có contract rõ; hai team cùng thay một policy.

**Gợi ý:** Ranh giới kỹ thuật dựa trên responsibility/contract, không bắt buộc trùng team chart.

## 16. Mẫu ghi chú review boundary

| Mục | Câu hỏi |
| --- | --- |
| **Trách nhiệm** | Module tồn tại để làm gì? |
| **Change axis** | Những lý do nào làm module đổi? |
| **Ownership** | Ai sở hữu dữ liệu, invariant và quyết định? |
| **Cohesion** | Những phần nào cần thay đổi cùng nhau? |
| **Coupling** | Consumer phụ thuộc vào contract hay representation? |
| **Public API** | Operation/type/error nào được công bố? |
| **Dependency direction** | Core có phụ thuộc framework/provider không? |
| **Data boundary** | Ai đọc/ghi dữ liệu; consistency và transaction ra sao? |
| **Failure contract** | Empty, not found, denied và unavailable khác nhau thế nào? |
| **Migration** | Public consumer, version và adapter nào bị ảnh hưởng? |
| **Tests** | Unit, contract, integration và compatibility test nào bảo vệ boundary? |
| **Success criteria** | Change impact giảm ở đâu; abstraction nào được loại bỏ? |

### 16.1. Checklist trước khi duyệt PR

- [ ] Boundary được chọn theo responsibility và change axis, không chỉ folder/team?
- [ ] Data và behavior bảo vệ cùng invariant vẫn cùng owner?
- [ ] Consumer chỉ biết contract cần thiết?
- [ ] Domain/core không import ORM, web framework hoặc vendor SDK?
- [ ] Error, side effect, consistency và version được mô tả?
- [ ] Không tạo circular dependency hoặc SharedUtils/God Module?
- [ ] Không tách microservice nếu chưa có nhu cầu deployment/ownership thật?
- [ ] Adapter có mapping/compatibility có ý nghĩa, không chỉ forward?
- [ ] Test từng module và contract/integration boundary phù hợp?
- [ ] Public API và consumer ngoài repo có kế hoạch migration?

## 17. Ghi nhớ

- **Module boundary** là ranh giới trách nhiệm, dữ liệu, invariant và contract; không chỉ là folder, class hoặc microservice.
- **Tìm boundary từ lý do thay đổi:** PR, owner, call graph, co-change, dữ liệu và test giúp phát hiện các nhóm cần cùng nhau.
- **Cohesion cao, coupling có chủ đích:** đặt các hành vi cùng trách nhiệm vào một owner và để consumer phụ thuộc contract ổn định.
- **Phân biệt Divergent Change và Shotgun Surgery:** nhiều lý do hướng vào một module khác với một lý do lan ra nhiều module.
- **Chọn boundary nhỏ nhất có ích:** function/package/domain policy/adapter/bounded context/service theo nhu cầu thực, không theo xu hướng.
- **Ẩn representation:** consumer không cần biết ORM, table, SDK response hoặc internal object graph.
- **Không chữa bằng God Module, SharedUtils, circular dependency hay distributed monolith.**
- **Kiểm thử hợp đồng:** unit test từng trách nhiệm, contract test implementation và integration test side effect/transaction.
- **Đánh giá bằng change impact và ownership**, không chỉ số class, method, package hoặc service.

Khi cân nhắc tách một module, hãy hỏi: **“Những phần nào thay đổi vì cùng một lý do?”, “Ai sở hữu dữ liệu và invariant?”, “Consumer cần biết điều gì để sử dụng năng lực này mà không phụ thuộc implementation?”**. Ranh giới tốt làm cho quyết định có owner, contract dễ kiểm tra và thay đổi độc lập ít kéo theo nhau; nó không đòi hỏi hệ thống phải có nhiều lớp hoặc nhiều service nhất có thể.
