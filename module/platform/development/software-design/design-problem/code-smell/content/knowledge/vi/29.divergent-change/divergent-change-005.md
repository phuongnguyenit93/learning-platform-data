# Tách lớp hoặc mô-đun theo ranh giới thay đổi

> **Chương:** Nhiều lý do thay đổi (Divergent Change)  
> **Trọng tâm:** Một lớp thường xuyên bị sửa vì những lý do nghiệp vụ hoặc kỹ thuật **không liên quan nhau** có thể đang gom nhiều trách nhiệm. Bài học hướng dẫn truy ra **ai hoặc điều gì làm code thay đổi**, phân biệt **Divergent Change** với **Shotgun Surgery**, xác định các nhóm dữ liệu và hành vi có cùng lý do thay đổi, rồi tách class/module theo ranh giới có ý nghĩa. Thực hành qua một ReportService vừa tính chỉ số học tập, truy vấn database, định dạng CSV/JSON và gửi email; refactor từng bước để mỗi phần có owner, contract và test phù hợp, không chia class máy móc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Divergent Change**: một module phải thay đổi vì nhiều loại yêu cầu không liên quan, khiến nó có nhiều hơn một lý do để đổi.
2. Phân biệt Divergent Change với **Shotgun Surgery**, **Large Class**, **Feature Envy**, **Duplicate Code** và **Speculative Generality** bằng hướng tác động của thay đổi, không chỉ bằng số dòng hoặc số method.
3. Dùng lịch sử PR, người yêu cầu, co-change, call graph, dữ liệu và test để nhận diện các **trục thay đổi** trong một class/module.
4. Gom **dữ liệu và hành vi cùng thay đổi** vào một owner phù hợp; tách các trách nhiệm độc lập như domain calculation, persistence, serialization, notification và transport.
5. Chọn kỹ thuật **Extract Class**, **Move Method**, **Extract Module**, **Introduce Parameter Object**, **Dependency Injection**, **Adapter**, **Strategy** hoặc **Encapsulate Collection** dựa trên coupling/cohesion và nhu cầu thực tế.
6. Bảo vệ hành vi bằng test theo hợp đồng, ranh giới dữ liệu, lỗi, transaction, versioning và compatibility; đánh giá refactor bằng chi phí thay đổi thực tế.

## 1. Divergent Change là gì?

Một class được tạo ra để làm việc với **báo cáo tiến độ học tập**. Qua thời gian, nó có các method:

- Tính tỷ lệ hoàn thành bài học và số học viên cần hỗ trợ.
- Đọc dữ liệu từ database và áp dụng bộ lọc theo khóa học.
- Chuyển kết quả thành CSV hoặc JSON.
- Gửi email báo cáo cho quản lý.
- Ghi log, retry và gửi metric.

Khi nhóm dữ liệu đổi schema, developer sửa class. Khi product đổi cách tính tỷ lệ, cũng sửa class. Khi team notification đổi provider email, lại sửa class. Khi định dạng CSV đổi, lại sửa class.

**Divergent Change** xuất hiện khi **một module/class thường xuyên thay đổi vì nhiều lý do khác nhau**. Nói cách khác, nhiều loại yêu cầu độc lập cùng “hướng vào” một nơi.

Đây là vấn đề về **cohesion và responsibility**: các phần nằm chung một class nhưng không cùng một lý do thay đổi. Class trở thành điểm tập trung của các quyết định khác nhau, khiến sửa một phần dễ ảnh hưởng phần khác và reviewer phải hiểu quá nhiều bối cảnh.

### 1.1. Dấu hiệu điển hình

| Dấu hiệu | Câu hỏi chẩn đoán | Ví dụ |
| --- | --- | --- |
| Một class bị nhiều nhóm/owner yêu cầu sửa. | Ai yêu cầu thay đổi và mục tiêu có độc lập không? | Data team đổi query; product đổi KPI; comms đổi email. |
| Các PR không liên quan cùng sửa một file. | Các thay đổi có cùng một quy tắc hay chỉ chung vị trí? | Sửa SQL và email HTML trong ReportService. |
| Method dùng các nhóm field/dependency khác nhau. | Những method nào chỉ cần DB, method nào chỉ cần formatter? | queryRows dùng repository; renderCsv dùng serializer. |
| Một thay đổi làm tăng test không liên quan. | Vì sao đổi provider email lại cần chạy test tính KPI? | Class gắn các trách nhiệm qua state hoặc constructor. |
| Class có nhiều vùng comment/section độc lập. | Mỗi vùng có thể mô tả bằng một lý do thay đổi riêng không? | “Database”, “Analytics”, “Email”, “Export”. |
| Constructor có nhiều dependency thuộc các hệ thống khác nhau. | Class cần tất cả chúng cho cùng một quyết định không? | Repository, mail gateway, CSV encoder, clock, logger. |

### 1.2. Không phải cứ nhiều method là Divergent Change

Một aggregate có nhiều method vẫn có thể cohesive nếu tất cả cùng bảo vệ **một nhóm bất biến**. Ví dụ Enrollment có enroll, withdraw, changeCourse, complete đều liên quan vòng đời đăng ký học. Chúng có thể là một trách nhiệm miền dù số method lớn.

Ngược lại, một class chỉ có bốn method nhưng mỗi method phục vụ một nhóm thay đổi độc lập vẫn có thể mắc smell.

**Đơn vị đánh giá là lý do thay đổi và mối quan hệ giữa các hành vi**, không phải số lượng method.

## 2. Phân biệt Divergent Change với Shotgun Surgery

Hai smell dễ bị gọi lẫn nhau vì đều quan sát qua PR và phạm vi file thay đổi. Hãy nhìn **điểm xuất phát của yêu cầu** và **hướng lan truyền**.

| Khía cạnh | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Câu hỏi chính | Một class có nhiều lý do thay đổi không? | Một lý do thay đổi có buộc sửa nhiều nơi không? |
| Hướng vấn đề | Nhiều lý do → một module. | Một lý do → nhiều module. |
| Ví dụ | ReportService sửa khi đổi SQL, KPI, CSV và email. | Đổi một công thức KPI phải sửa controller, export, email và job. |
| Dấu hiệu | Class có nhiều nhóm trách nhiệm/owner. | Cùng quy tắc bị phân tán qua nhiều consumer. |
| Refactor thường gặp | Extract Class/Module theo responsibility. | Gom dữ liệu và hành vi cùng quy tắc về một owner. |

Một codebase có thể mắc **cả hai**:

- ReportService chứa SQL, KPI, CSV, email → Divergent Change.
- Công thức KPI còn copy ở dashboard, CSV exporter và scheduled job → Shotgun Surgery.

Không dùng một kỹ thuật duy nhất để chữa cả hai. Có thể cần **tách trách nhiệm** của ReportService và **gom quyết định KPI** về một module miền.

## 3. Xác định lý do thay đổi bằng bằng chứng

Không nên tách class chỉ vì thấy constructor có năm dependency. Cần chứng minh các phần **thay đổi độc lập** và có ranh giới trách nhiệm rõ.

### 3.1. Bốn câu hỏi về change axis

1. **Ai hoặc hệ thống nào yêu cầu thay đổi?** Product owner, data platform, finance, notification team, security, consumer API?
2. **Điều gì làm phần code phải đổi?** Một chính sách, schema DB, provider SDK, format file hay cách hiển thị?
3. **Những phần nào cần thay cùng nhau?** Method, dữ liệu, test và config nào thực sự phục vụ cùng quyết định?
4. **Những phần nào có thể đổi độc lập?** Đổi mail provider có cần sửa thuật toán KPI không? Đổi schema CSV có cần sửa query DB không?

### 3.2. Bản đồ trách nhiệm và lý do

| Nhóm code | Lý do thay đổi chính | Owner/cộng tác viên phù hợp |
| --- | --- | --- |
| Công thức completion rate | Định nghĩa chỉ số học tập. | Product/domain analytics owner. |
| Query và mapping dữ liệu | Schema, index, data access, performance. | Persistence/data access owner. |
| CSV/JSON serialization | Format, escaping, encoding, consumer file. | Export adapter/serializer owner. |
| Email subject/body/template | Ngôn ngữ, thương hiệu, localization. | Notification/presentation owner. |
| Gửi và retry email | Provider, delivery, rate limit, idempotency. | Notification integration owner. |
| HTTP endpoint | API contract, auth, response code. | API/application boundary owner. |
| Điều phối báo cáo | Use case và thứ tự phối hợp. | Application service. |

Bảng này không khẳng định mỗi dòng phải là một class. Nó giúp nhìn ra **những lý do thay đổi độc lập** trước khi quyết định ranh giới code.

### 3.3. Tách “ai dùng” khỏi “ai sở hữu quy tắc”

Một báo cáo được dùng bởi web dashboard, email và CSV. Ba consumer không nhất thiết sở hữu ba công thức. Nếu completion rate là một định nghĩa miền, hãy để một module quyết định nó và các consumer nhận kết quả.

Ngược lại, cùng một service có thể gọi DB và gửi email nhưng không nhất thiết phải chứa code provider email. Application service có thể **điều phối** hai port; điều phối là một trách nhiệm riêng nếu đó là use case.

## 4. Ví dụ xuyên suốt: ReportService có quá nhiều lý do thay đổi

Giả sử nền tảng học tập cần báo cáo tiến độ theo khóa học. Hợp đồng minh họa:

1. Mỗi học viên có learnerId, completedLessons, requiredLessons.
2. Chỉ nhận dữ liệu đã xác thực; số bài là số nguyên không âm.
3. Completion rate tổng hợp bằng **tổng completed / tổng required × 100**. Nếu tổng required bằng 0, kết quả là 0.
4. Tỷ lệ được làm tròn đến **một chữ số thập phân** theo quy tắc Math.round(value * 10) / 10 của ví dụ.
5. CSV dùng header cố định và escaping field đúng cú pháp CSV; JSON giữ danh sách có tên field.
6. Báo cáo email dùng nội dung text đơn giản, chỉ gửi khi application yêu cầu; bài không mô hình hóa HTML/template đầy đủ.
7. Ví dụ dùng TypeScript, in-memory data và fake email gateway; không mô hình hóa transaction/queue/provider thật.

Đây là một hợp đồng học thuật cụ thể, không phải định nghĩa KPI mặc định cho mọi sản phẩm. Một hệ thống có thể tính trung bình tỷ lệ từng học viên, loại học viên chưa bắt đầu, trọng số theo bài hoặc chuẩn hóa theo thời gian; phải xác nhận yêu cầu thực tế.

### 4.1. Kiểu dữ liệu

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

type ReportFormat = "CSV" | "JSON";

type ExportArtifact = Readonly<{
  fileName: string;
  contentType: string;
  body: string;
}>;

type ReportRecipient = Readonly<{
  email: string;
}>;
~~~

Readonly<T> giúp diễn đạt dữ liệu chỉ đọc qua type; với object lồng nhau, nó không tự deep freeze. Bài dùng record phẳng để ví dụ dễ kiểm chứng.

### 4.2. Trước refactoring: một class điều khiển mọi thứ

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

class ReportServiceBefore {
  constructor(
    private readonly repository: ProgressRepository,
    private readonly mailer: MailGateway
  ) {}

  async buildReport(courseId: string): Promise<CourseProgressReport> {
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
    const report = await this.buildReport(courseId);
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
    const report = await this.buildReport(courseId);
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
    const report = await this.buildReport(courseId);
    await this.mailer.send({
      to: recipient.email,
      subject: "Course progress: " + report.courseId,
      text:
        "Completion: "
        + report.completionRatePercent
        + "%"
    });
  }
}
~~~

Code này chưa chắc sai chức năng. Nó có thể chạy đúng trong một module nhỏ. Smell lộ ra khi **các lý do thay đổi độc lập bắt đầu tập trung**:

- Product thay công thức completion rate.
- Data team thay query và pagination.
- Consumer yêu cầu CSV có cột mới/escaping khác.
- Notification team đổi email provider hoặc retry.

Mỗi thay đổi đều buộc sửa cùng class, làm tăng khả năng conflict và test không liên quan.

### 4.3. Change matrix

| Thay đổi | buildReport | Repository/query | CSV/JSON | Mail gateway/template |
| --- | --- | --- | --- | --- |
| Đổi công thức completion rate | Có | Không nhất thiết | Không nên tự đổi logic | Không nên tự đổi logic |
| Đổi index hoặc schema DB | Không nên | Có | Không | Không |
| Đổi CSV delimiter/escaping | Không | Không | Có | Không |
| Đổi email provider | Không | Không | Không | Có |
| Đổi subject/body email | Không | Không | Không | Có |

Nếu một file phải mở cho mọi dòng, các trách nhiệm chưa được cô lập. Nếu thay đổi thật chỉ cần chạm các owner tương ứng, cohesion tốt hơn.

### 4.4. Sơ đồ trước refactoring

~~~mermaid
flowchart TD
  A["ReportServiceBefore"] --> B["ProgressRepository"]
  A --> C["Completion calculation"]
  A --> D["CSV/JSON serialization"]
  A --> E["MailGateway"]
  F["Product KPI change"] --> A
  G["Database schema change"] --> A
  H["File format change"] --> A
  I["Email provider/template change"] --> A
~~~

Một class có nhiều mũi tên **lý do thay đổi**. Đây là hình ảnh dễ nhận ra của Divergent Change.

## 5. Xác định nơi gom và nơi tách

Không nên tạo bốn class mới chỉ vì bảng change matrix có bốn dòng. Hãy xác định **hành vi có thể thay đổi độc lập** và những phần cần ở cùng nhau.

### 5.1. Calculation là một trách nhiệm riêng

Completion rate là một quy tắc miền/analytics được dùng bởi nhiều consumer. Nó không cần biết dữ liệu lấy từ SQL hay gửi email qua provider nào.

~~~typescript
type ProgressCalculationInput = Readonly<{
  courseId: string;
  rows: readonly LearnerProgressRow[];
}>;

class CompletionRateCalculator {
  calculate(
    input: ProgressCalculationInput
  ): CourseProgressReport {
    const completed = input.rows.reduce(
      (sum, row) => sum + row.completedLessons, 0
    );
    const required = input.rows.reduce(
      (sum, row) => sum + row.requiredLessons, 0
    );
    const rate = required === 0
      ? 0
      : Math.round(completed / required * 1000) / 10;

    return {
      courseId: input.courseId,
      learnerCount: input.rows.length,
      completedLessons: completed,
      requiredLessons: required,
      completionRatePercent: rate
    };
  }
}
~~~

Đây là **một nguồn calculation**. Input chỉ chứa dữ liệu quy tắc cần; không truyền database, mailer, logger, httpRequest hoặc currentUser nếu calculator không cần chúng.

### 5.2. Persistence có port riêng

~~~typescript
interface ProgressRepository {
  loadRows(
    courseId: string
  ): Promise<readonly LearnerProgressRow[]>;
}
~~~

Implementation SQL/ORM nằm ngoài domain calculator. Khi schema/index đổi, adapter repository có thể đổi mà không phải chỉnh công thức KPI.

### 5.3. Serializer chỉ chuyển report thành artifact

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

CSV serializer có contract tương tự nhưng xử lý delimiter, quote, newline và encoding riêng. Nó không tự load DB hay quyết định completion rate.

### 5.4. Notification chỉ gửi nội dung đã được tạo

~~~typescript
interface MailGateway {
  send(input: Readonly<{
    to: string;
    subject: string;
    text: string;
  }>): Promise<void>;
}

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
~~~

ProgressEmailComposer quyết định nội dung email; MailGateway thực hiện delivery. Nếu template có localization/HTML, có thể tách composer/template theo nhu cầu thật. Không để email tự tính completion rate.

## 6. Application service điều phối các trách nhiệm

Sau khi tách, một use case vẫn cần phối hợp load dữ liệu, tính report và serialize hoặc gửi email. Một application service nhỏ có thể làm điều đó:

~~~typescript
class ProgressReportUseCase {
  constructor(
    private readonly repository: ProgressRepository,
    private readonly calculator: CompletionRateCalculator,
    private readonly jsonSerializer: ReportSerializer,
    private readonly emailComposer: ProgressEmailComposer,
    private readonly mailer: MailGateway
  ) {}

  async build(courseId: string): Promise<CourseProgressReport> {
    const rows = await this.repository.loadRows(courseId);
    return this.calculator.calculate({ courseId, rows });
  }

  async exportJson(courseId: string): Promise<ExportArtifact> {
    const report = await this.build(courseId);
    return this.jsonSerializer.serialize(report);
  }

  async email(
    courseId: string,
    recipient: ReportRecipient
  ): Promise<void> {
    const report = await this.build(courseId);
    const message = this.emailComposer.compose(report);
    await this.mailer.send({
      to: recipient.email,
      subject: message.subject,
      text: message.text
    });
  }
}
~~~

Application service vẫn có nhiều dependency, nhưng chúng **cùng phục vụ một use case điều phối báo cáo**. Nếu use case này tiếp tục đổi vì nhiều lý do độc lập, hoặc mỗi method cần dependency khác hẳn nhau, có thể tách thành query/export/email use cases riêng. Không áp quy tắc “một class chỉ có một method”.

### 6.1. Sơ đồ sau refactoring

~~~mermaid
flowchart TD
  U["ProgressReportUseCase"] --> R["ProgressRepository"]
  U --> C["CompletionRateCalculator"]
  U --> J["JsonReportSerializer"]
  U --> E["ProgressEmailComposer"]
  U --> M["MailGateway"]
  R --> U
  C --> U
  J --> F["ExportArtifact"]
  E --> M
~~~

**Mỗi module có một lý do chính để thay đổi**, trong khi application service vẫn kết nối luồng. Chỉ thêm abstraction khi có ranh giới test/ownership thực tế.

## 7. Kiểm thử theo trách nhiệm

Refactor theo ranh giới thay đổi phải giữ behavior đã được xác nhận. Test cũng nên được chia theo **lý do thay đổi**: KPI, repository mapping, serialization, notification và orchestration.

### 7.1. Test calculator thuần

~~~typescript
describe("CompletionRateCalculator", () => {
  const calculator = new CompletionRateCalculator();

  it("calculates the weighted course completion rate", () => {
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
      courseId: "empty-course",
      rows: [{
        learnerId: "L-1",
        completedLessons: 0,
        requiredLessons: 0
      }]
    }).completionRatePercent).toBe(0);
  });

  it("does not mutate supplied rows", () => {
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

Các test trên kiểm tra **một định nghĩa KPI** độc lập với database và email. Nếu business thay cách tính từ tỷ lệ tổng hợp sang trung bình tỷ lệ từng học viên, owner KPI và expected tests cần được review theo yêu cầu; serializer không cần biết công thức.

### 7.2. Test serializer theo hợp đồng đầu ra

~~~typescript
describe("JsonReportSerializer", () => {
  it("serializes the report without recalculating it", () => {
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

CSV cần test riêng về delimiter, quote, newline, Unicode, encoding và các quy tắc bảo vệ consumer bảng tính nếu có dữ liệu không tin cậy. Không để một test snapshot duy nhất thay thế kiểm tra contract.

### 7.3. Test application orchestration bằng fake

~~~typescript
describe("ProgressReportUseCase", () => {
  it("loads, calculates, composes and sends the report", async () => {
    const rows: readonly LearnerProgressRow[] = [{
      learnerId: "L-1",
      completedLessons: 1,
      requiredLessons: 2
    }];
    const repository: ProgressRepository = {
      loadRows: async () => rows
    };
    const mailCalls: Array<{
      to: string;
      subject: string;
      text: string;
    }> = [];
    const mailer: MailGateway = {
      send: async input => { mailCalls.push(input); }
    };
    const useCase = new ProgressReportUseCase(
      repository,
      new CompletionRateCalculator(),
      new JsonReportSerializer(),
      new ProgressEmailComposer(),
      mailer
    );

    await useCase.email("course-1", { email: "lead@example.test" });

    expect(mailCalls).toEqual([{
      to: "lead@example.test",
      subject: "Course progress: course-1",
      text: "Completion: 50%"
    }]);
  });
});
~~~

Đây là test minh họa với fake, không gửi email thật. Integration test riêng cần kiểm tra adapter provider, template, delivery state, retry và lỗi thực tế.

### 7.4. Đừng test mọi trách nhiệm thông qua ReportService

Nếu test một phép tính phải khởi tạo database thật và fake email, test boundary có thể quá rộng. Sau refactor:

- Calculator test không cần network/DB.
- Repository test tập trung query, mapping, transaction và persistence.
- Serializer test tập trung artifact.
- Composer test tập trung nội dung/localization.
- Application test kiểm tra thứ tự phối hợp và lỗi giữa các port.

Integration tests vẫn cần ở boundary; không xóa chúng chỉ vì đã có unit test.

## 8. Tách theo lý do thay đổi, không theo từng dòng code

**Extract Class** phù hợp khi có nhóm dữ liệu và hành vi cohesive. Những method cùng dùng courseId, rows và quy tắc tổng hợp có thể thuộc CompletionRateCalculator; method truy vấn schema không nên đi cùng chỉ vì cũng nhận courseId.

**Move Method** phù hợp khi method chủ yếu dùng dữ liệu riêng của entity để giữ invariant. Nếu nó kết hợp nhiều input từ một use case nhưng không thuộc một entity cụ thể, domain policy hoặc hàm thuần có thể hợp lý hơn.

**Extract Module** hữu ích khi nó làm rõ dependency, ownership hoặc build/deploy boundary. Chuyển file vào folder mới mà import chéo vẫn dày không tạo cohesion tự động.

**Introduce Parameter Object** hữu ích khi input có ý nghĩa chung. ProgressCalculationInput nhóm courseId và rows vì chúng cùng xác định phép tính. Không tạo EverythingContext chứa user, logger, mailer, database, HTTP request và mọi config.

**Adapter** cô lập API bên ngoài. Provider email có thể đổi SDK/error format; adapter giữ domain/application phụ thuộc MailGateway, không để calculator import thư viện email.

**Strategy** phù hợp khi có nhiều thuật toán thực sự được chọn, chẳng hạn các loại khóa học có công thức khác nhau theo chính sách đã xác nhận. Không tạo strategy interface chỉ vì một công thức có thể sẽ đổi trong tương lai.

## 9. Tránh chia nhỏ quá mức

| Dấu hiệu chia quá nhỏ | Hệ quả | Cách xem xét |
| --- | --- | --- |
| Class chỉ forward một method, không có contract hay boundary riêng. | Middle Man, điều hướng khó. | Giữ function hoặc gộp với owner. |
| Mỗi field thành một DTO riêng dù không có invariant. | Indirection và mapping tăng. | Dùng kiểu đơn giản có nghĩa. |
| Tạo interface cho implementation duy nhất, không cần fake/replace. | Abstraction không có consumer. | Chỉ tạo port khi ranh giới phụ thuộc có giá trị. |
| Module analytics import persistence và email trực tiếp. | Coupling vẫn còn sau khi chia file. | Dùng input/output hoặc port. |
| Một service mới lại chứa mọi logic cũ. | Chỉ đổi tên, smell vẫn còn. | Kiểm tra lý do thay đổi từng method. |
| Tách logic cùng invariant thành nhiều class. | Caller phải phối hợp state thủ công. | Giữ aggregate cohesive. |

Application service có thể có nhiều dependency nếu chúng cùng phục vụ một use case điều phối. Nếu thay đổi mail provider chỉ đổi adapter, còn application flow không đổi, ranh giới có ích. Nếu application service chứa trực tiếp KPI, SQL, serialization và email HTML, nó đã hấp thụ các lý do thay đổi riêng.

Đừng chia module chỉ theo team chart. Ranh giới tổ chức là dữ liệu đầu vào, không phải chân lý kiến trúc. Hãy chọn theo **quy tắc, dữ liệu, contract và vòng đời thay đổi**, rồi mới xem team ownership.

## 10. Bằng chứng từ lịch sử thay đổi và chỉ số

### 10.1. Change matrix theo PR

| PR/loại yêu cầu | Vùng code thay đổi | Người/nhóm yêu cầu | Có liên quan cùng một quy tắc? |
| --- | --- | --- | --- |
| KPI completion thay đổi | calculator | Product analytics | Có với calculation. |
| Index/query tối ưu | repository/SQL | Data platform | Không, lý do persistence. |
| CSV thêm cột | serializer/schema | Consumer export | Không, lý do file contract. |
| Email đổi provider | mail adapter | Notification | Không, lý do integration. |
| Email đổi ngôn ngữ | composer/template | Content/localization | Có thể khác lý do provider. |

Nếu cùng một class xuất hiện ở tất cả PR nhưng mỗi lần sửa vùng code khác nhau, đó là bằng chứng về nhiều trục thay đổi. Hãy xác minh các vùng có thể tách mà không làm mất invariant hoặc use case.

### 10.2. Co-change và churn

Các chỉ số hữu ích:

- **Change frequency:** class thay đổi bao nhiêu lần trong một khoảng thời gian.
- **Distinct change reasons:** số nhóm lý do/loại yêu cầu khác nhau làm class đổi.
- **Co-change:** những file nào thường thay cùng nhau.
- **Review ownership:** bao nhiêu nhóm chuyên môn phải review cùng một class.
- **Dependency breadth:** class phụ thuộc bao nhiêu package/hệ thống độc lập.
- **Test coupling:** thay mail adapter có phải sửa test calculator không?
- **Blast radius:** một thay đổi nhỏ có thể ảnh hưởng bao nhiêu consumer.

Không có ngưỡng chung như “10 commit mỗi tháng là smell”. Churn cao có thể là module quan trọng được chăm sóc thường xuyên. Cần đọc nội dung commit và phân loại **lý do**, không chỉ đếm.

### 10.3. Call graph và dependency graph

Tìm các method được gọi bởi nhiều consumer, các module import chéo và các dependency chỉ dùng ở một nhóm method. Constructor có Repository, Mailer, CsvEncoder, Clock, Logger là gợi ý, nhưng phải xem chúng có cùng phục vụ use case không.

### 10.4. So sánh trước và sau

| Câu hỏi | Trước | Sau mong muốn |
| --- | --- | --- |
| Đổi KPI sửa đâu? | ReportService và các bản copy. | Calculator/policy và expected tests. |
| Đổi schema DB sửa đâu? | ReportService cùng query. | Repository adapter và mapping tests. |
| Đổi CSV format sửa đâu? | ReportService, có thể ảnh hưởng KPI. | CSV serializer và export contract tests. |
| Đổi provider email sửa đâu? | ReportService và test report. | Mail adapter, integration tests. |
| Consumer biết bao nhiêu chi tiết? | Có thể biết DB/format/provider. | Chỉ nhận report/artifact/notification contract. |

## 11. Những lỗi thiết kế khi chọn ranh giới

1. **Tách theo kỹ thuật nhưng giữ cùng lý do thay đổi:** tạo ba calculator cùng tính một KPI và phải đổi cùng lúc. Chia file không làm giảm số nguồn quyết định.
2. **Tách theo dữ liệu nhưng bỏ invariant:** tách status khỏi aggregate khiến caller phải phối hợp trạng thái thủ công.
3. **Đặt mọi thứ vào SharedUtils:** tạo một điểm tập trung mới với SQL, KPI, email và export; module vẫn có nhiều lý do thay đổi.
4. **Dùng inheritance để chia trách nhiệm:** ReportService extends CsvReportService thường biểu diễn sai quan hệ nếu các phần chỉ cần cộng tác.
5. **Để application service thành orchestration God Object:** đưa policy, retry, transaction, formatting, authorization và analytics vào một class mới chỉ chuyển smell sang tầng application.
6. **Tách class nhưng public contract vẫn lộ schema DB:** frontend vẫn phụ thuộc SqlReportRow; cần DTO ổn định ở boundary.
7. **Tách package nhưng dependency vẫn vòng:** analytics import persistence và persistence import analytics; package boundary không làm giảm coupling.

## 12. Khi một lý do thay đổi cần nhiều module

Không phải mọi lần nhiều module cùng đổi đều là smell. Đổi public API response có thể cần cập nhật server DTO, client model, docs, migration và compatibility tests. Đây là những trách nhiệm khác nhau thích nghi với **một contract mới**, không phải tự quyết định lại cùng một luật.

Nếu đổi field completionRatePercent thành completionRatio, consumer phải thích nghi theo API version. Nếu đổi công thức KPI mà mỗi consumer phải tự sửa công thức, đó mới là dấu hiệu quyết định bị phân tán.

Với service deploy độc lập, shared library không nhất thiết cập nhật cùng lúc. Có thể phù hợp hơn khi domain owner công bố API/event versioned và consumer dùng kết quả, thay vì copy code vào mọi service.

## 13. Quy trình refactoring an toàn

1. **Phát biểu triệu chứng:** ReportService thay đổi khi sửa KPI, schema DB, CSV format và email provider.
2. **Thu thập bằng chứng:** đọc PR/bug, call sites, constructor dependencies, method fields và test; phân biệt dữ kiện với giả thuyết.
3. **Lập change matrix:** đối chiếu mỗi lý do thay đổi với vùng code bị sửa; xác định nhóm method/dữ liệu cần cùng nhau.
4. **Xác nhận invariant và ownership:** không tách field khỏi aggregate nếu chúng cần bảo vệ invariant chung.
5. **Viết characterization tests:** KPI, input rỗng, rounding, CSV/JSON contract, lỗi repository, email payload.
6. **Tách một trách nhiệm tại một thời điểm:** bắt đầu bằng calculator thuần hoặc serializer; di chuyển method và dữ liệu cùng nhau.
7. **Giữ hợp đồng qua adapter:** nếu caller/public API chưa thể đổi, adapter/facade có thể ủy quyền vào implementation mới; tránh hai nguồn logic song song.
8. **Chuyển consumer theo nhóm:** API, export, email hoặc job; xác minh mỗi nhóm dùng output contract đúng.
9. **Đo lại coupling:** giả lập một thay đổi KPI, DB và email; xem số owner/module cần sửa, test liên quan và dependency graph.
10. **Dừng đúng lúc:** khi mỗi trách nhiệm có owner rõ, các phần cùng thay đổi ở cùng nơi, consumer chỉ phụ thuộc contract cần thiết và không xuất hiện abstraction không có nhu cầu.

## 14. Tình huống đối chiếu

### A — Một class sửa vì SQL và email

ReportService đổi khi tối ưu query và khi đổi template email. Đây là ứng viên Divergent Change; xem hai trách nhiệm có dependency/lý do độc lập, rồi tách repository và email composition/integration.

### B — Một KPI bị copy ở nhiều module

Dashboard, CSV và job đều tự tính completion rate. Đây là Shotgun Surgery/duplicate decision; tạo một owner cho KPI, consumer nhận report hoặc projection.

### C — Aggregate nhiều method

Enrollment có nhiều method nhưng đều bảo vệ vòng đời đăng ký. Không tự là Divergent Change; giữ aggregate cohesive nếu các hành vi thay đổi cùng lý do.

### D — Một PR sửa 15 file

Public API version đổi nên cập nhật SDK, docs, generated types và tests. Không đủ bằng chứng smell; đây có thể là migration hợp lệ của một contract.

### E — SharedUtils phình to

Team gom SQL, KPI, email và CSV vào SharedUtils. Smell chỉ chuyển vị trí; tách theo owner và lý do thay đổi.

### F — Constructor có nhiều dependency

Use case cần repository, calculator và mailer để tạo rồi gửi báo cáo. Không tự là smell nếu chúng phối hợp cùng một use case; kiểm tra method nào cần dependency nào.

### G — CSV format đổi kéo theo KPI test

Test đổi delimiter phải sửa expected completion rate. Có thể coupling không cần thiết giữa serialization và calculation; tách test/serializer theo contract.

### H — Query thay đổi làm report field thay đổi

Database schema đổi và DTO report cần thêm field. Có thể là thay đổi hợp lý qua mapping/contract; xem field thuộc domain report hay rò schema DB.

### I — Nhiều team sửa cùng một file

Product, Data và Notification đều có PR sửa ReportService. Đây là bằng chứng owner/lý do thay đổi phân tán; xác minh nội dung PR trước khi chia module.

### J — Email service tự tính KPI

Notification service lấy rows và tính tỷ lệ để ghi email. Có thể Feature Envy và logic bị nhân bản; nên nhận report/DTO từ owner KPI, giữ template và delivery ở notification.

### K — Hai quy tắc cùng số 24

Hạn gửi reminder và ngưỡng khóa tài khoản đều là 24 giờ. Không gom chỉ vì cùng literal; hai policy có owner và lý do thay đổi riêng.

### L — Một service gọi nhiều hệ thống

Application use case gọi repository, calculator, serializer và mail gateway. Có thể là orchestration cohesive; nếu method tự chứa logic riêng của từng hệ thống, cần tách.

### M — Tách class làm tăng mapping

Sau Extract Class, mỗi bước phải chuyển qua ba DTO tương đương và nhiều wrapper. Có thể chia quá nhỏ/Middle Man; đánh giá lại ownership và contract.

### N — Analytics có nhiều chỉ số

Completion, attendance và engagement đều thuộc analytics nhưng thay đổi theo định nghĩa sản phẩm khác nhau. Có thể cần calculator riêng trong cùng module; không bắt buộc một class tổng hợp tất cả.

### O — Lưu report snapshot

Báo cáo lịch sử cần giữ kết quả KPI tại ngày tạo. Lưu snapshot/version là trách nhiệm persistence/history; không tính lại với công thức hiện tại khi xem báo cáo cũ.

### P — Test chỉ mock calculator

Application test xanh nhưng calculator dùng sai rounding. Test orchestration không thay unit test calculator; mỗi ranh giới cần test contract phù hợp.

### Q — Class ít method nhưng nhiều owner

Class có bốn method: query, tính KPI, gửi mail, export; mỗi method có nhóm yêu cầu khác. Vẫn có thể mắc Divergent Change dù class nhỏ.

### R — Class nhiều method nhưng cohesive

Aggregate có 30 operation nhưng mọi operation giữ một vòng đời nghiệp vụ và test chung. Không tự tách; đánh giá invariant và lý do thay đổi, không chỉ method count.

## 15. Bài tập tự kiểm tra

### Bài 1 — Nhiều lý do thay đổi

ReportService bị sửa khi đổi query, KPI, CSV và email. **Hỏi:** Smell nào cần điều tra?

**Gợi ý:** Divergent Change vì một class có nhiều lý do thay đổi độc lập. Cần xác nhận bằng PR và owner, không chỉ nhìn số dependency.

### Bài 2 — Một lý do, nhiều nơi

Đổi cutoff miễn phí hủy phải sửa controller, UI, email và worker, mỗi nơi tự tính. **Hỏi:** Khác gì Bài 1?

**Gợi ý:** Shotgun Surgery: một quy tắc phân tán ra nhiều nơi. Có thể cùng tồn tại với Divergent Change.

### Bài 3 — Aggregate nhiều method

Enrollment có nhiều method liên quan cùng vòng đời. **Hỏi:** Có nên Extract Class chỉ vì class dài?

**Gợi ý:** Chưa. Xem các method có bảo vệ invariant và thay đổi cùng lý do không.

### Bài 4 — Cùng literal

Hai module dùng số 24 nhưng một là reminder, một là cancellation. **Hỏi:** Có nên tạo ONE_DAY constant chung?

**Gợi ý:** Không nếu hai quyết định có owner/lý do độc lập. Trùng giá trị không phải cùng tri thức.

### Bài 5 — Calculator phụ thuộc DB

CompletionRateCalculator tự mở database connection. **Hỏi:** Có phù hợp calculator thuần không?

**Gợi ý:** Không. Tách query ở repository, calculator nhận rows đã lấy.

### Bài 6 — Email tự tính KPI

EmailComposer tự lấy rows và tính completion rate. **Hỏi:** Nên nhận dữ liệu nào?

**Gợi ý:** Nhận report/DTO từ owner KPI; giữ nhiệm vụ nội dung và localization.

### Bài 7 — Nhiều dependency có nghĩa smell?

Use case có repository, calculator và mailer. **Hỏi:** Kết luận?

**Gợi ý:** Chưa đủ. Chúng có thể phục vụ một luồng điều phối; kiểm tra method và lý do thay đổi.

### Bài 8 — Test phụ thuộc mọi hệ thống

Test calculator phải khởi động database và mail provider. **Hỏi:** Điều đó gợi ý gì?

**Gợi ý:** Ranh giới test có thể quá rộng; calculator nên thuần và test độc lập. Vẫn giữ integration tests tại boundary.

### Bài 9 — SharedUtils

Team gom SQL, KPI, email và CSV vào SharedUtils. **Hỏi:** Đã giải quyết smell chưa?

**Gợi ý:** Không, chỉ đổi nơi tập trung. Tách theo lý do thay đổi và owner.

### Bài 10 — Một PR sửa nhiều file

Public API đổi version nên cập nhật SDK, docs, generated types và tests. **Hỏi:** Có phải Shotgun Surgery?

**Gợi ý:** Không đủ bằng chứng; đây có thể là contract migration có chủ đích.

### Bài 11 — Một class ít method

Class có bốn method, mỗi method phục vụ một team/loại thay đổi độc lập. **Hỏi:** Có thể mắc Divergent Change?

**Gợi ý:** Có. Lý do thay đổi quan trọng hơn số method.

### Bài 12 — Một module nhiều calculator

Analytics module có completion, attendance và engagement calculator. **Hỏi:** Có nhất thiết tách thành ba package?

**Gợi ý:** Không. Có thể cùng module nếu cùng boundary/owner; tách class theo trách nhiệm khi có lý do thay đổi khác nhau.

### Bài 13 — Thay mail provider

Đổi SDK email làm calculator test phải đổi. **Hỏi:** Có thể giảm coupling thế nào?

**Gợi ý:** MailGateway port và adapter; calculator không phụ thuộc mail integration.

### Bài 14 — Tính KPI ở client

Mobile app tự tính completion rate để hiển thị. **Hỏi:** Khi công thức đổi, rủi ro là gì?

**Gợi ý:** Client cũ và server có thể lệch. Server/domain owner trả report/decision; client hiển thị. Offline estimate cần version và xác nhận server.

### Bài 15 — Co-change nhiều

Hai file thường đổi cùng nhau. **Hỏi:** Có đủ chứng minh chúng nên cùng class?

**Gợi ý:** Không. Cần đọc lý do co-change; một contract chung có thể khiến hai module cập nhật có chủ đích.

### Bài 16 — Refactor tạo nhiều wrapper

Sau tách, mỗi method chỉ forward sang class khác và phải mapping nhiều DTO. **Hỏi:** Nên làm gì?

**Gợi ý:** Đánh giá chia quá nhỏ/Middle Man; gộp phần không có boundary riêng, giữ adapter khi thực sự cô lập API khác.

### Bài 17 — Snapshot lịch sử

Báo cáo tháng trước phải giữ kết quả theo công thức tại thời điểm tạo. **Hỏi:** Có nên tính lại với calculator hiện tại?

**Gợi ý:** Không nếu yêu cầu lịch sử là snapshot. Lưu kết quả và version/metadata theo contract.

### Bài 18 — Một class lớn nhưng cohesive

Aggregate có nhiều method cùng bảo vệ một invariant. **Hỏi:** Có nên tách chỉ để giảm LOC?

**Gợi ý:** Không. Tách khi có nhóm trách nhiệm/lý do thay đổi độc lập và ranh giới có ý nghĩa.

## 16. Mẫu ghi chú chẩn đoán trong code review

| Mục | Nội dung cần ghi |
| --- | --- |
| **Module/class** | Tên và phạm vi trách nhiệm hiện tại. |
| **Các lý do thay đổi** | Những yêu cầu/owner độc lập làm module đổi. |
| **Bằng chứng** | PR, issue, commit, call site, dependency, test và bug. |
| **Nhóm dữ liệu/hành vi** | Method, field, config và test nào cùng thay đổi. |
| **Nhóm không liên quan** | Phần nào chỉ tình cờ ở cùng class. |
| **Invariant** | Những hành vi phải giữ cùng nhau trong aggregate/domain object. |
| **Owner đề xuất** | Entity, policy, calculator, repository, serializer, adapter, presenter hay application service. |
| **Contract** | Input/output, lỗi, side effect, consistency và compatibility. |
| **Kỹ thuật** | Extract Class/Module, Move Method, Parameter Object, Adapter, DI hay giữ nguyên. |
| **Rủi ro** | Transaction, version, API, data migration, concurrency, retry, security. |
| **Test** | Unit, contract, integration, characterization và regression. |
| **Tiêu chí thành công** | Lý do thay đổi có owner rõ; consumer phụ thuộc contract; không tạo abstraction vô ích. |

### 16.1. Checklist trước khi duyệt PR

- [ ] Đã xác định **nhiều lý do thay đổi độc lập** bằng bằng chứng, không chỉ đếm method?
- [ ] Đã phân biệt Divergent Change với Shotgun Surgery?
- [ ] Các dữ liệu và hành vi cùng bảo vệ một invariant vẫn ở cùng owner?
- [ ] Calculator/domain policy không phụ thuộc SQL, email SDK hoặc HTTP?
- [ ] Repository/serializer/notification có contract rõ?
- [ ] Application service điều phối use case thay vì chứa toàn bộ logic tích hợp?
- [ ] Không tạo SharedUtils/God Object hoặc nhiều wrapper không cần thiết?
- [ ] Test theo từng trách nhiệm có thể chạy độc lập ở boundary phù hợp?
- [ ] Integration tests vẫn bảo vệ đường phối hợp thật?
- [ ] Public API, DTO, event và schema migration có compatibility plan?
- [ ] Đã đánh giá thay đổi giả định để xem blast radius giảm thật chưa?

## 17. Ghi nhớ

- **Divergent Change** xảy ra khi **một module có nhiều lý do thay đổi độc lập**; đây là vấn đề cohesion và responsibility, không phải quy tắc đếm method.
- **Phân biệt với Shotgun Surgery:** Divergent Change là nhiều lý do hướng vào một nơi; Shotgun Surgery là một lý do buộc sửa nhiều nơi. Hai smell có thể đồng thời tồn tại.
- **Tìm ranh giới từ lịch sử và ngữ nghĩa:** PR, owner, co-change, call graph, dữ liệu, invariant và test giúp xác định phần nào thực sự thay đổi cùng nhau.
- **Tách theo lý do thay đổi:** calculation, persistence, serialization, notification và transport có thể có owner riêng; application service vẫn điều phối use case.
- **Gom dữ liệu và hành vi cohesive:** đừng tách invariant khỏi entity chỉ để giảm LOC, cũng đừng gom các chính sách độc lập vì trùng literal.
- **Chọn kỹ thuật theo bằng chứng:** Extract Class/Module, Move Method, Parameter Object, Adapter, Strategy hoặc giữ nguyên khi chưa có nhu cầu.
- **Không chữa một class lớn bằng God Object hoặc SharedUtils.** Giảm coupling và làm rõ contract quan trọng hơn tăng số class.
- **Test theo trách nhiệm và contract:** KPI, repository, serializer, composer và orchestration có test phù hợp; integration tests vẫn cần.
- **Đo hiệu quả bằng chi phí thay đổi thực:** một thay đổi KPI không còn buộc sửa code email/SQL; một thay đổi provider không ảnh hưởng phép tính; consumer chỉ biết dữ liệu cần dùng.

Khi một class liên tục bị sửa bởi nhiều nhóm, hãy hỏi: **“Những yêu cầu này có cùng lý do nghiệp vụ không?”, “Dữ liệu và hành vi nào cần thay đổi cùng nhau để giữ invariant?”, “Phần nào chỉ đang dùng kết quả của phần khác?”**. Dựa trên bằng chứng và contract để tách module sẽ tạo ranh giới dễ hiểu, giảm tác động chéo và giữ thiết kế đủ đơn giản cho những thay đổi tiếp theo.
