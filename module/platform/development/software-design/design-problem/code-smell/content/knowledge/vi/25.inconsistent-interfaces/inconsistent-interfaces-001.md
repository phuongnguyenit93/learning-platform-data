# Nhận diện lớp làm việc tương tự nhưng giao diện khác nhau (Alternative Classes with Different Interfaces)

> **Chương:** Giao diện thiếu thống nhất (Inconsistent Interfaces)  
> **Trọng tâm:** Khi các lớp cùng phục vụ một năng lực nhưng dùng tên phương thức, kiểu tham số, kết quả hoặc cách báo lỗi không đồng nhất, caller thường phải biết từng implementation và tự viết những nhánh chuyển đổi. Bài học hướng dẫn kiểm chứng **ý nghĩa chung của hợp đồng**, nhận diện chi phí bảo trì, rồi chọn **đổi tên**, **căn chỉnh chữ ký**, **interface nhỏ**, **Adapter** hoặc giữ giao diện riêng khi khác biệt mang ý nghĩa nghiệp vụ. Không đồng nhất chất lượng thiết kế với việc mọi method phải cùng tên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích code smell **Alternative Classes with Different Interfaces** và nhận ra khi hai lớp thực sự là **những lựa chọn thay thế** nhưng buộc caller biết cách gọi của từng lớp.
2. Phân biệt sự khác nhau tình cờ về **method name, parameter order, DTO/result shape** với sự khác nhau cần thiết về **precondition, semantics, lỗi, side effect, thời gian thực thi và quyền truy cập**.
3. Xác định phạm vi cần refactor bằng call sites, lịch sử thay đổi, test, tác động khi thêm implementation mới và độ ổn định của hợp đồng công khai.
4. Chọn kỹ thuật phù hợp như **Rename Method**, **Change Function Declaration**, **Extract Interface**, **Move Method**, **Introduce Parameter Object**, **Adapter**, **composition** hoặc **Interface Segregation**, thay vì tạo inheritance/registry máy móc.
5. Kiểm chứng thay đổi bằng regression test, contract test, input bất thường, metadata định dạng, khả năng hoán đổi và kết quả theo từng implementation.

## 1. Hai lớp có cùng vai trò nhưng cách gọi khác nhau

Giả sử ứng dụng cần tạo báo cáo tiến độ học viên theo định dạng CSV hoặc JSON. Hệ thống có hai class:

~~~typescript
const csvText = csvWriter.makeCsv(progressRows);

const jsonText = jsonGenerator
  .generateDocument({ learners: progressRows })
  .text;
~~~

Hai class đều giải quyết nhu cầu **“tạo nội dung báo cáo tiến độ từ cùng danh sách đã chuẩn hóa”**, nhưng caller phải nhớ:

- CSV dùng method **makeCsv**, JSON dùng **generateDocument**.
- CSV nhận danh sách trực tiếp, JSON nhận một object chứa trường **learners**.
- CSV trả string, JSON trả object chứa trường **text**.
- Muốn tải file, caller còn phải tự thêm **MIME type** và **extension** tương ứng.

Khi các lớp thật sự là lựa chọn thay thế của **một năng lực**, những khác biệt này có thể làm xuất hiện nhiều **switch/if** chỉ để biết gọi method nào và chuyển kết quả ra sao.

Tuy nhiên, **hai format không phải hai body có thể thay thế byte-for-byte**. CSV và JSON cần có schema, content type và serialization riêng. Chỉ nên thống nhất **hợp đồng sử dụng năng lực chung**, đồng thời giữ các khác biệt định dạng có ý nghĩa.

### 1.1. Định nghĩa thực dụng

**Alternative Classes with Different Interfaces** là dấu hiệu khi:

1. Có hai hoặc nhiều lớp được dùng như **các phương án** thực hiện cùng một công việc theo góc nhìn consumer.
2. Những lớp ấy công bố **giao diện khác nhau không cần thiết** cho phần năng lực vốn chung.
3. Client phải hiểu implementation cụ thể để gọi, giải mã kết quả hoặc kiểm tra lỗi, khiến việc thay thế/thêm phương án tốn công và dễ sai.

Code smell là **lời mời điều tra** chứ không phải một lỗi cú pháp hay một lệnh cấm thiết kế.

### 1.2. Ví dụ nhỏ khác

~~~typescript
class NormalNameFormatter {
  toText(name: { first: string; last: string }): string {
    return name.first + " " + name.last;
  }
}

class UppercaseNameFormatter {
  format(name: { first: string; last: string }): string {
    return (name.first + " " + name.last).toUpperCase();
  }
}
~~~

Nếu UI chọn một trong hai formatter, khác biệt **toText** và **format** có thể là tình cờ. Một contract **format(name): string** đơn giản là đủ. Không cần mặc định thêm **AbstractFormatterFactoryRegistry** hay nhiều lớp kế thừa.

### 1.3. Những trường hợp không tự là smell

| Tình huống | Đánh giá sơ bộ | Lý do |
| --- | --- | --- |
| **CsvExporter.export** và **JsonExporter.export** trả artifact có metadata đúng định dạng. | Thường phù hợp. | Cùng năng lực, khác body/format có chủ đích. |
| **PaymentGateway.authorize** và **PaymentGateway.capture** khác chữ ký. | Không thể gộp chỉ vì cùng nói về thanh toán. | Hai bước có điều kiện, trạng thái và tác dụng phụ khác. |
| **UserRepository.findById** và **AnalyticsRepository.aggregate**. | Không phải các lựa chọn thay thế. | Đọc user và tổng hợp analytics là hai trách nhiệm khác. |
| Hai SDK vendor có API khác nhau. | Cần xem ranh giới tích hợp. | Không sửa SDK; có thể dùng Adapter nếu application cần năng lực chung. |
| Hai class cùng có **run()** nhưng một gửi email, một đối soát DB. | Tên giống nhưng vai trò khác. | Không suy ra tương đương từ tên method. |
| Hai class dùng cùng interface nhưng một âm thầm sửa input. | Đáng điều tra. | Thống nhất chữ ký không đồng nghĩa tương đương hành vi. |

## 2. Kiểm chứng **năng lực chung** trước khi thống nhất

Việc đặt tên nhất quán chỉ có ích nếu các implementation giữ được **một lời hứa rõ ràng** đối với caller.

### 2.1. Sáu lớp kiểm tra hợp đồng

| Khía cạnh | Cần hỏi | Nếu bỏ qua |
| --- | --- | --- |
| **Mục đích** | Hai lớp có giải quyết cùng use case không? | Gộp hai trách nhiệm thành một abstraction không tự nhiên. |
| **Tiền điều kiện** | Nhận cùng input hợp lệ, giới hạn kích thước, dữ liệu và quyền truy cập không? | Một implementation từ chối input mà caller tưởng được hỗ trợ. |
| **Hậu điều kiện** | Kết quả có giữ dữ liệu, thứ tự và metadata chung theo contract không? | Caller thay implementation nhưng nhận output thiếu/sai. |
| **Lỗi** | Trả null, Result, throw, Promise rejection hay retry thế nào? | Timeout bị hiểu thành không tìm thấy; lỗi bị nuốt. |
| **Side effect** | Sửa input, ghi storage, phát event, gửi email hoặc thu tiền không? | Thay thế class làm thay đổi hành vi bên ngoài. |
| **Vòng đời/thời gian** | Đồng bộ, async, stream, timeout, cancellation, idempotency ra sao? | Giao diện chung không thực sự đáp ứng runtime/transaction. |

Hai implementation chỉ đáng dùng chung contract khi **caller không phải biết sự khác nhau ngoài những khác biệt được công bố là một phần của kết quả/capability**.

### 2.2. Phân biệt cùng công việc và cùng bytes

Với một report exporter:

- **CSV** có hàng header và các dòng có quy tắc quote/escape; thuận tiện cho bộ đọc CSV.
- **JSON** có object/array và các trường được đặt tên; phù hợp máy đọc.
- Cả hai có thể giữ cùng học viên, completedLessons và requiredLessons.
- **Body chắc chắn khác**, content type và extension cũng khác.

Vì vậy hợp đồng chung nên là **“tạo artifact của báo cáo tiến độ”**, không phải **“trả một string cùng định dạng”**.

### 2.3. Một bảng đối chiếu hợp đồng

| Điều kiện | Bắt buộc chung? | Khác nhau hợp lệ? |
| --- | --- | --- |
| Input là danh sách tiến độ đã xác thực | Có, trong ví dụ. | Không nên tự thay đầu vào theo format. |
| Thứ tự học viên trong báo cáo | Có, theo hợp đồng ví dụ. | Không nên tự sort một format. |
| Số bài hoàn thành và bài yêu cầu | Có, không bỏ số 0. | Cách biểu diễn cú pháp khác. |
| Tên method ở ranh giới application | Có thể thống nhất. | Không cần giữ tên legacy khác nhau ở caller. |
| Ký tự text của file | Không. | CSV/JSON khác nhau. |
| MIME type, extension | Phải đúng. | Giá trị khác theo format. |
| Sửa mảng input | Cùng contract: không sửa. | Không nên một exporter mutate còn cái kia không. |
| Input rỗng | Mỗi bên phải đúng format. | CSV có header; JSON có array rỗng. |

### 2.4. Quy tắc thay thế không có nghĩa mọi implementation phải giống nhau

Một **ProgressExporter** có thể tạo CSV hoặc JSON; những khác biệt đã nằm trong thuộc tính **format/contentType**. Nhưng nếu class JSON chỉ xuất tối đa 1.000 bản ghi do gọi một API bên ngoài, trong khi CSV xuất 100.000 bản ghi, interface chung cần **nêu giới hạn** hoặc tách capability; không được âm thầm giả định cả hai hỗ trợ cùng miền input.

## 3. Những dấu hiệu có thể quan sát trong codebase

### 3.1. Nhiều caller cùng chuyển cách gọi

~~~typescript
if (format === "CSV") {
  body = csvWriter.makeCsv(rows);
} else if (format === "JSON") {
  body = jsonGenerator.generateDocument({ learners: rows }).text;
}
~~~

Một chỗ chọn implementation tại composition root có thể hợp lý. Nhưng nếu controller, batch job, CLI và background worker đều lặp mapping trên, thêm format mới dễ bị bỏ sót và những nơi lấy metadata khác nhau dễ lệch.

### 3.2. Cùng dữ liệu, chữ ký và thứ tự tham số khác nhau

~~~typescript
const a = localCatalog.findById(courseId);
const b = remoteCatalog.lookup({ courseCode: courseId });
~~~

Nếu cả hai trả **CourseSummary** cho cùng use case, đây là ứng viên điều tra. Nhưng cần xác minh **not found**, phân quyền, lỗi mạng, độ mới dữ liệu và sync/async. Chỉ đổi tên method chưa đủ.

### 3.3. Wrapper chuyển đổi được chép ở nhiều nơi

~~~typescript
function readRemoteCourse(id: string): CourseSummary | null {
  const result = remoteCatalog.lookup({ courseCode: id });
  return result.kind === "FOUND" ? result.course : null;
}
~~~

Một wrapper tại **một ranh giới adapter** có thể đúng, nhưng mỗi caller tự viết có nguy cơ một nơi coi **ERROR** là null, nơi khác throw. Phải hiểu contract error/result trước khi thống nhất.

### 3.4. Dấu hiệu mạnh hơn tên lớp giống nhau

- Một use case thật **chọn class A hoặc B** theo format/provider/feature flag.
- Test muốn thay implementation thật bằng fake cho cùng năng lực.
- Khi thêm một loại mới phải sửa nhiều nơi chỉ để **chuyển input/output**.
- Phần mapping giữa hai giao diện không thuộc trách nhiệm của caller.
- Tài liệu API mô tả hai class cung cấp cùng chức năng nhưng hướng dẫn gọi khác nhau không cần thiết.

Không có use case thay thế hay caller chung thì việc gom API chỉ để dự phòng có thể thành **Speculative Generality**.

## 4. Ví dụ xuyên suốt: xuất báo cáo tiến độ CSV và JSON

Giả sử một nền tảng học tập cho tải báo cáo tiến độ ở hai định dạng. Các giả định **dùng riêng cho bài học**:

1. Mỗi dòng có **learnerId**, **completedLessons**, **requiredLessons**; input đã được xác thực.
2. Hai số là số nguyên không âm trong phạm vi an toàn, không tính phần trăm hoặc xếp loại.
3. Exporter **chỉ đọc**, không sửa hay sắp xếp lại mảng đầu vào.
4. CSV dùng header cố định **learnerId,completedLessons,requiredLessons**, dấu phẩy làm delimiter, quote giá trị learnerId, escape dấu ngoặc kép bằng cách lặp đôi, kết thúc bằng LF.
5. JSON là object **{"learners":[...]}**, giữ thứ tự đầu vào.
6. Artifact có **format**, **extension**, **contentType**, **body**; body là text string, không tự ghi file hay gửi HTTP.
7. Mỗi exporter đồng bộ và không có side effect ngoài việc tạo giá trị trả về.

Đây không phải chính sách dữ liệu hay định dạng CSV bắt buộc của mọi hệ thống. Nếu cần BOM, CRLF, quoting khác, streaming hoặc quyền dữ liệu theo vai trò, phải bổ sung hợp đồng và test riêng.

### 4.1. Kiểu dữ liệu và helper CSV thuần

~~~typescript
type ReportFormat = "CSV" | "JSON";

type LearnerProgress = Readonly<{
  learnerId: string;
  completedLessons: number;
  requiredLessons: number;
}>;

type ProgressReportArtifact =
  | Readonly<{
      format: "CSV";
      extension: "csv";
      contentType: "text/csv; charset=utf-8";
      body: string;
    }>
  | Readonly<{
      format: "JSON";
      extension: "json";
      contentType: "application/json";
      body: string;
    }>;

function escapeCsvCell(value: string): string {
  return '"' + value.replace(/"/g, '""') + '"';
}

function buildCsvBody(
  rows: readonly LearnerProgress[]
): string {
  const header = "learnerId,completedLessons,requiredLessons";
  const records = rows.map(row =>
    escapeCsvCell(row.learnerId)
    + "," + row.completedLessons
    + "," + row.requiredLessons
  );
  return [header, ...records].join("\n") + "\n";
}
~~~

**Lưu ý:** Quoting/escaping ở đây xử lý cú pháp CSV, **không** tự ngăn **CSV formula injection** nếu dữ liệu người dùng được mở trong phần mềm bảng tính. Nếu ứng dụng có consumer đó, cần một chính sách an toàn theo ngữ cảnh và test riêng; xử lý có thể làm thay đổi body nên không âm thầm gộp vào refactor interface.

Nếu learnerId chứa newline nằm trong trường được quote, một bản ghi CSV có thể kéo dài qua nhiều dòng vật lý. Không đếm số record bằng cách **split("\n")** một cách giản lược.

### 4.2. Trước refactoring: hai lớp cùng vai trò nhưng khác API

~~~typescript
class CsvProgressWriterBefore {
  makeCsv(rows: readonly LearnerProgress[]): string {
    return buildCsvBody(rows);
  }
}

class JsonProgressGeneratorBefore {
  generateDocument(input: Readonly<{
    learners: readonly LearnerProgress[];
  }>): Readonly<{ text: string }> {
    return {
      text: JSON.stringify({ learners: input.learners })
    };
  }
}

function exportProgressBefore(
  format: ReportFormat,
  rows: readonly LearnerProgress[]
): ProgressReportArtifact {
  if (format === "CSV") {
    return {
      format: "CSV",
      extension: "csv",
      contentType: "text/csv; charset=utf-8",
      body: new CsvProgressWriterBefore().makeCsv(rows)
    };
  }
  if (format === "JSON") {
    const result = new JsonProgressGeneratorBefore()
      .generateDocument({ learners: rows });
    return {
      format: "JSON",
      extension: "json",
      contentType: "application/json",
      body: result.text
    };
  }
  throw new Error("Unsupported report format");
}
~~~

| Khía cạnh | CsvProgressWriterBefore | JsonProgressGeneratorBefore |
| --- | --- | --- |
| Năng lực | Xuất báo cáo tiến độ. | Xuất báo cáo tiến độ. |
| Method | **makeCsv(rows)**. | **generateDocument({learners})**. |
| Input thực chất | Danh sách LearnerProgress. | Cùng danh sách, bọc trong object. |
| Kết quả method | string. | object chứa text. |
| Metadata định dạng | Caller tự thêm. | Caller tự thêm. |
| Side effect | Không. | Không. |

Nếu chỉ có **một** caller, code hiện tại có thể đủ nhỏ. Nếu có **nhiều nơi** lựa chọn CSV/JSON và đều viết những nhánh chuyển đổi như trên, smell có bằng chứng mạnh hơn.

### 4.3. Bảng câu hỏi trước khi thống nhất

1. Hai lớp có thực sự cùng phục vụ **báo cáo tiến độ** không, hay JSON còn mang dữ liệu riêng?
2. Đầu vào có cùng validation, thứ tự và chính sách phân quyền không?
3. Có consumer nào phụ thuộc vào chữ ký **makeCsv/generateDocument** không?
4. Metadata có được tính ở cùng ranh giới không?
5. CSV/JSON có I/O, streaming, retry, giới hạn hoặc lỗi khác phiên bản minh họa không?
6. Định dạng file là contract nội bộ hay đã công bố bên ngoài?
7. Nếu có format mới, những caller nào phải sửa để biết gọi method và bóc kết quả?

### 4.4. Sơ đồ trước refactoring

~~~mermaid
flowchart TD
    U["ExportProgressUseCase"] --> F{"format?"}
    F -->|"CSV"| C["CsvProgressWriter.makeCsv(rows)"]
    F -->|"JSON"| J["JsonProgressGenerator.generateDocument({learners})"]
    C --> M1["Caller tự thêm metadata CSV"]
    J --> M2["Caller bóc .text, thêm metadata JSON"]
    M1 --> O["ProgressReportArtifact"]
    M2 --> O
~~~

Vấn đề không phải bản thân nhánh chọn format. Vấn đề là caller biết **cách gọi và chuyển kết quả của từng concrete class**, và logic đó có thể bị nhân bản.

## 5. Sau refactoring: một hợp đồng ở mức năng lực

Giả thuyết được xác nhận: hai lớp là lựa chọn thay thế để **tạo artifact báo cáo tiến độ**. Ta định nghĩa một interface nhỏ:

~~~typescript
interface ProgressExporter {
  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact;
}
~~~

Interface chỉ hứa những gì consumer cần. Nó không buộc exporter phải **upload**, **email**, **generatePdf** hoặc **preview** khi chưa có use case.

### 5.1. Hai implementation có cùng cách gọi

~~~typescript
class CsvProgressExporter implements ProgressExporter {
  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    return {
      format: "CSV",
      extension: "csv",
      contentType: "text/csv; charset=utf-8",
      body: buildCsvBody(rows)
    };
  }
}

class JsonProgressExporter implements ProgressExporter {
  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    return {
      format: "JSON",
      extension: "json",
      contentType: "application/json",
      body: JSON.stringify({ learners: rows })
    };
  }
}
~~~

**Cái được thống nhất:** cùng một lệnh **export(rows)**, cùng shape artifact. **Cái được giữ khác nhau:** body, content type, extension theo định dạng.

### 5.2. Chỉ chọn implementation tại một ranh giới

~~~typescript
const exporters: Readonly<Record<ReportFormat, ProgressExporter>> = {
  CSV: new CsvProgressExporter(),
  JSON: new JsonProgressExporter()
};

function exportProgressAfter(
  format: ReportFormat,
  rows: readonly LearnerProgress[],
  available: Readonly<Record<ReportFormat, ProgressExporter>>
): ProgressReportArtifact {
  if (!Object.prototype.hasOwnProperty.call(available, format)) {
    throw new Error("Unsupported report format");
  }
  return available[format].export(rows);
}
~~~

**Record<ReportFormat, ProgressExporter>** giúp TypeScript phát hiện thiếu CSV/JSON ở map lúc compile. Nhưng khi format nhận từ JSON hoặc qua ép kiểu, vẫn phải kiểm tra runtime. Với object JavaScript thông thường, key **toString** có thể trỏ tới property prototype; do đó không chỉ kiểm tra **available[format]** một cách tùy tiện.

### 5.3. Sơ đồ sau refactoring

~~~mermaid
flowchart TD
    U["ExportProgressUseCase"] --> F["Chọn implementation ở composition root"]
    F --> I["ProgressExporter.export(rows)"]
    I --> C["CsvProgressExporter"]
    I --> J["JsonProgressExporter"]
    C --> A["ProgressReportArtifact"]
    J --> A
    A --> D["Download adapter / HTTP response"]
~~~

Download adapter chỉ cần xử lý **contentType, extension, body**, không cần biết method name cũ. Nếu nội bộ đổi thuật toán JSON hoặc CSV, các consumer của contract mới không nhất thiết phải sửa.

### 5.4. Không cần class hierarchy nếu hàm thuần là đủ

Trong TypeScript, với những phép biến đổi nhỏ, một map từ format sang **hàm cùng chữ ký** cũng có thể hợp lý:

~~~typescript
type ExportFunction =
  (rows: readonly LearnerProgress[]) => ProgressReportArtifact;

const csvExport: ExportFunction =
  rows => new CsvProgressExporter().export(rows);
~~~

Ví dụ chỉ minh họa dạng function contract. Khi có provider I/O, cấu hình và lifecycle, class với DI có thể dễ quản lý hơn. Nhưng **interface không đồng nghĩa với bắt buộc kế thừa**.

## 6. Test bảo toàn hợp đồng chung và kết quả theo từng format

Nếu chỉ test **export trả một string**, cả CSV lẫn JSON đều có thể sai mà test vẫn xanh. Cần kiểm thử cả **điều chung** và **điều khác theo định dạng**.

### 6.1. Dữ liệu đặc biệt để thấy lỗi

~~~typescript
const rows: readonly LearnerProgress[] = [
  {
    learnerId: 'LEARNER, "A"\nB',
    completedLessons: 2,
    requiredLessons: 4
  },
  {
    learnerId: "LEARNER-2",
    completedLessons: 0,
    requiredLessons: 0
  }
];
~~~

Dấu phẩy, dấu nháy kép và newline giúp kiểm chứng CSV escaping. **0** giúp phát hiện fallback sai như **completedLessons || 1**.

### 6.2. Regression test Jest/Vitest

~~~typescript
describe("progress exporter interface alignment", () => {
  const rows: readonly LearnerProgress[] = [
    {
      learnerId: 'LEARNER, "A"\nB',
      completedLessons: 2,
      requiredLessons: 4
    },
    {
      learnerId: "LEARNER-2",
      completedLessons: 0,
      requiredLessons: 0
    }
  ];

  const expectedCsv: ProgressReportArtifact = {
    format: "CSV",
    extension: "csv",
    contentType: "text/csv; charset=utf-8",
    body:
      "learnerId,completedLessons,requiredLessons\n"
      + '"LEARNER, ""A""\nB",2,4\n'
      + '"LEARNER-2",0,0\n'
  };

  const expectedJson: ProgressReportArtifact = {
    format: "JSON",
    extension: "json",
    contentType: "application/json",
    body: JSON.stringify({ learners: rows })
  };

  it("preserves CSV content and metadata", () => {
    expect(exportProgressBefore("CSV", rows)).toEqual(expectedCsv);
    expect(exportProgressAfter("CSV", rows, exporters))
      .toEqual(expectedCsv);
  });

  it("preserves JSON content and metadata", () => {
    expect(exportProgressBefore("JSON", rows)).toEqual(expectedJson);
    expect(exportProgressAfter("JSON", rows, exporters))
      .toEqual(expectedJson);
  });

  it("keeps the empty input contract", () => {
    expect(exportProgressAfter("CSV", [], exporters).body)
      .toBe("learnerId,completedLessons,requiredLessons\n");
    expect(exportProgressAfter("JSON", [], exporters).body)
      .toBe('{"learners":[]}');
  });

  it("does not mutate source rows", () => {
    const input = rows.map(row => ({ ...row }));
    const snapshot = input.map(row => ({ ...row }));

    new CsvProgressExporter().export(input);
    new JsonProgressExporter().export(input);

    expect(input).toEqual(snapshot);
  });

  it("rejects unsupported runtime format", () => {
    expect(() => exportProgressAfter(
      "XML" as ReportFormat, rows, exporters
    )).toThrow("Unsupported report format");
    expect(() => exportProgressAfter(
      "toString" as ReportFormat, rows, exporters
    )).toThrow("Unsupported report format");
  });
});
~~~

Test có **expected output độc lập** nên không chỉ chấp nhận việc hai phiên bản cùng sai. Dữ liệu CSV quoted có newline cần được kiểm tra như nội dung CSV thật, không chỉ đếm record bằng cách split dòng.

### 6.3. Test chung không thay test đặc thù

~~~typescript
const implementations: readonly ProgressExporter[] = [
  new CsvProgressExporter(),
  new JsonProgressExporter()
];

for (const exporter of implementations) {
  it("returns an artifact without mutating input", () => {
    const input = [
      { learnerId: "L-1", completedLessons: 1, requiredLessons: 2 }
    ];
    const before = input.map(row => ({ ...row }));

    const artifact = exporter.export(input);

    expect(artifact.body.length).toBeGreaterThan(0);
    expect(input).toEqual(before);
  });
}
~~~

Test contract chung trên chỉ bảo vệ một phần lời hứa. Vẫn cần test CSV escaping, JSON schema, metadata, input rỗng và các dữ liệu đặc biệt theo format.

### 6.4. Runtime parser ở ranh giới input

~~~typescript
function parseReportFormat(raw: unknown): ReportFormat {
  if (raw === "CSV" || raw === "JSON") return raw;
  throw new Error("Unsupported report format");
}

// Sau khi handler đã xác thực người dùng và dữ liệu:
const format = parseReportFormat(requestBody.format);
const artifact = exportProgressAfter(format, progressRows, exporters);
~~~

Trong code sản phẩm, **requestBody** và **progressRows** còn phải đi qua validation, kiểm tra quyền xuất dữ liệu, giới hạn kích thước và xử lý lỗi theo hợp đồng HTTP. Type assertion **as ReportFormat** không có tác dụng xác thực runtime.

## 7. Khi không được đổi lớp cũ: Adapter có mục đích

Một lớp có thể thuộc SDK, vendor, generated code hoặc package đã phát hành. Đổi tên method có thể phá tương thích, dù nội bộ muốn cùng interface.

### 7.1. Adapter chuyển lời gọi và shape kết quả

~~~typescript
class CsvProgressAdapter implements ProgressExporter {
  constructor(
    private readonly legacy: CsvProgressWriterBefore
  ) {}

  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    return {
      format: "CSV",
      extension: "csv",
      contentType: "text/csv; charset=utf-8",
      body: this.legacy.makeCsv(rows)
    };
  }
}

class JsonProgressAdapter implements ProgressExporter {
  constructor(
    private readonly legacy: JsonProgressGeneratorBefore
  ) {}

  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    const result = this.legacy.generateDocument({
      learners: rows
    });
    return {
      format: "JSON",
      extension: "json",
      contentType: "application/json",
      body: result.text
    };
  }
}
~~~

Ứng dụng gọi **ProgressExporter.export(rows)**; adapter là nơi biết **makeCsv** hoặc **generateDocument** và chuyển response. Lớp cũ vẫn giữ API cũ cho consumer được hỗ trợ.

### 7.2. Phân biệt Adapter với Middle Man

**Adapter có ích** khi nó thực sự:

- Giữ một **port/hợp đồng miền** ổn định trước các API khác nhau.
- Chuẩn hóa input/result/error ở một boundary có chủ sở hữu.
- Bảo vệ tương thích với thư viện hoặc consumer bên ngoài.
- Cho phép thay implementation hoặc dùng fake để kiểm thử use case.

**Middle Man dễ gây hại** khi chỉ có một wrapper pass-through vô nghĩa, không giúp thống nhất contract và khiến muốn hiểu một phép gọi phải mở thêm ba file.

### 7.3. Chuẩn hóa lỗi là thay đổi cần bằng chứng

Nếu adapter A trả **null** khi course không tồn tại, còn adapter B throw **NotFound**, có thể chọn một hợp đồng chung nếu use case cho phép. Nhưng **timeout, lỗi quyền truy cập, lỗi mạng** không được bị biến thành **NOT_FOUND** chỉ để hai method giống nhau.

### 7.4. Adapter không tự bảo đảm khả năng thay thế

Một exporter chỉ hỗ trợ 1.000 dòng, exporter khác hỗ trợ 100.000 dòng; cùng chữ ký vẫn chưa đủ. Contract có thể cần công bố **giới hạn, streaming, timeout** hoặc phân tách capability. Không giả định chung một interface nghĩa là mọi implementation có cùng performance và miền input.

## 8. Khi chỉ cần đổi tên hoặc căn chỉnh chữ ký

Với hai class nội bộ, nếu khác nhau **chỉ ở tên method** và đã có use case thay thế:

~~~typescript
class PlainFormatterBefore {
  toText(value: string): string {
    return value.trim();
  }
}

class UppercaseFormatterBefore {
  format(value: string): string {
    return value.trim().toUpperCase();
  }
}
~~~

Cách sửa tối thiểu có thể là đổi **toText** thành **format**, cập nhật caller rồi test. Chưa cần tạo interface nếu không có consumer cần trừu tượng hóa.

### 8.1. Rename Method không được lẫn với thay semantics

Thay **toText(value): string** bằng **format(value): string** có thể là đổi tên. Nhưng thay một **render(options): Promise<Blob>** bằng **format(value): string** đã thay input, return type và timing; cần thiết kế migration có test, không coi là cosmetic rename.

### 8.2. Move Method nếu vấn đề thật là sai chủ sở hữu

Nếu cả hai class tự tính **lineTotal = price × quantity** từ một OrderLine nhưng bằng tên khác, cần xác định phép tính thuộc **OrderLine** hoặc policy đúng owner. **Move Method/Extract Function** có thể giải quyết trùng quy tắc tốt hơn tạo **LineTotalStrategy** chỉ để thống nhất method name.

### 8.3. Extract Superclass chỉ khi có hành vi dùng chung thực

Một base class có thể phù hợp nếu các class có phần state/algorithm ổn định và quan hệ **is-a** thật. Nhưng chỉ vì CSV và JSON đều cần **export**, không có nghĩa phải tạo **AbstractReportEngine** với nhiều protected hooks hoặc method throwing **NotSupported**. Interface nhỏ hoặc composition thường là lựa chọn ít coupling hơn trong ví dụ.

### 8.4. Một interface không nhất thiết phải public

Nếu chỉ một use case nội bộ dùng hai implementation, interface có thể đặt tại module/port của use case. Không vội export thành SDK contract cho nhiều package chỉ vì muốn “chuẩn hóa toàn hệ thống”. **Phạm vi công bố hợp đồng** cũng là quyết định thiết kế.

## 9. Trường hợp không nên ép chung interface

### 9.1. Email và SMS có những khả năng khác nhau

~~~typescript
email.sendHtml(toEmail, subject, html);
sms.sendText(phoneNumber, text);
~~~

Hai lớp đều gửi thông báo, nhưng email có subject/HTML/attachment; SMS có số điện thoại, giới hạn nội dung, quy định opt-in và trạng thái giao hàng khác. Nếu use case thực sự cần một năng lực **send notification**, có thể tạo contract chung với input đã chuẩn hóa **sau khi xác nhận semantics**. Không ép SMS phải có subject hoặc làm mờ sự khác biệt về delivery.

### 9.2. Authorize và capture không phải thao tác tương đương

~~~text
authorizePayment(amount)
capturePayment(authorizationId)
~~~

Hai bước có điều kiện và tác dụng phụ khác nhau. Một **processPayment(anything)** chỉ để thống nhất tên có thể che trạng thái và rủi ro thu tiền. Giữ tên theo use case hoặc tổ chức thành workflow rõ ràng.

### 9.3. Các repository khác miền

Một **UserRepository.findById** và **AnalyticsRepository.aggregateSessions** không cần chung CRUD interface chỉ vì đều là repository. Mỗi API phải thể hiện năng lực mà domain/query boundary thực sự cần.

### 9.4. Hai vendor khác điều kiện thành công

Provider giao hàng A trả thành công khi tạo được nhãn, provider B chỉ trả thành công khi nhận kiện tại điểm lấy hàng. Cùng method **shipPackage** không có nghĩa cùng **ShipmentReceipt** hoặc cùng giai đoạn. Một adapter tốt phải mô hình hóa các trạng thái và điều kiện được phép chứ không chỉ chuẩn hóa tên.

### 9.5. Phân tách capability khi không hỗ trợ giống nhau

~~~typescript
interface InMemoryReportGenerator {
  generate(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact;
}

interface StreamingReportGenerator {
  generateStream(
    rows: AsyncIterable<LearnerProgress>
  ): AsyncIterable<Uint8Array>;
}
~~~

Đây là hai capability khác nhau: tạo string trong RAM và tạo stream. Không bắt mọi implementation phải hỗ trợ cả hai bằng một interface với nhiều method không thực hiện được.

## 10. Lỗi, thời gian và side effect là một phần của giao diện

Một API không chỉ gồm tên và tham số. **Hành vi quan sát được khi thành công, khi thất bại và trong quá trình chạy** cũng nằm trong hợp đồng.

### 10.1. Cùng dữ liệu nhưng cách báo “không tìm thấy” khác

Giả sử:

~~~typescript
// Provider A: không tìm thấy trả null.
const fromDb: CourseSummary | null =
  await dbCatalog.findById(courseId);

// Provider B: trả một kết quả có kind.
const fromRemote = await remoteCatalog.lookup({
  courseCode: courseId
});
~~~

Nếu hai provider thật sự cung cấp cùng năng lực đọc khóa học, một contract ở cấp use case có thể là:

~~~typescript
type CourseLookup =
  | Readonly<{ kind: "FOUND"; course: CourseSummary }>
  | Readonly<{ kind: "NOT_FOUND" }>;

interface CourseCatalog {
  findById(courseId: string): Promise<CourseLookup>;
}
~~~

Nhưng adapter B chỉ được ánh xạ **NOT_FOUND thực sự** thành **kind: "NOT_FOUND"**. **Timeout**, **lỗi phân quyền**, **lỗi mạng**, **hỏng payload** hoặc **rate limit** phải có xử lý lỗi được xác nhận, không tự đổi thành NOT_FOUND cho giống A.

### 10.2. Đồng bộ và bất đồng bộ là khác biệt có thật

Một cache local trả ngay **Course | null**, trong khi remote API trả **Promise<Course | null>**. Có thể chuẩn hóa lên Promise nếu caller chấp nhận async:

~~~typescript
interface AsyncCourseCatalog {
  findById(id: string): Promise<CourseSummary | null>;
}

class LocalCatalogAdapter implements AsyncCourseCatalog {
  constructor(private readonly local: LocalCatalog) {}

  async findById(id: string): Promise<CourseSummary | null> {
    return this.local.findById(id);
  }
}
~~~

Đoạn này chỉ minh họa **hình dạng adapter**; **LocalCatalog** phải được định nghĩa theo hệ thống thực. Đổi sang Promise cũng có nghĩa caller phải **await**, lỗi có thể thành rejection và thời điểm callback/continuation có thể khác. Với tải lớn, cancellation, timeout và backpressure cần xem xét.

**Không ép API async thành sync** bằng một thao tác chặn luồng hoặc giả vờ rằng dữ liệu remote luôn sẵn.

### 10.3. Mutation input có thể phá khả năng thay thế

~~~typescript
function exportWithUnexpectedSort(rows: LearnerProgress[]): string {
  rows.sort((a, b) => a.learnerId.localeCompare(b.learnerId));
  return buildCsvBody(rows);
}
~~~

Nếu hợp đồng **không được sửa input và phải giữ thứ tự ban đầu**, exporter này không đáp ứng dù method name/return type được chuẩn hóa. **Array.sort** sửa mảng tại chỗ; một caller khác giữ tham chiếu có thể quan sát thứ tự đổi.

Một giải pháp có thể sort bản sao **nếu hợp đồng cho phép sắp xếp**, nhưng trong ví dụ này **không được tự sort** vì thứ tự là một phần đầu ra cần bảo toàn.

### 10.4. Side effect và idempotency không thể bị xóa khỏi contract

Một provider thanh toán trả Promise thành công khi **đã tiếp nhận yêu cầu**, provider khác trả thành công khi **tiền đã được capture**. Chúng không tương đương chỉ vì cả hai có:

~~~typescript
send(amountVnd: number): Promise<void>
~~~

Khi có storage/notification/payment, phải xác định **điểm cam kết**, **trạng thái tiếp theo**, **retry**, **idempotency**, **authorization** và **transaction**. Interface chung chỉ hữu ích nếu caller biết nó cam kết điều gì.

### 10.5. Return type giống nhau cũng có thể che nghĩa khác

~~~typescript
interface AmbiguousChecker {
  check(orderId: string): Promise<boolean>;
}
~~~

Một implementation trả **true nếu đã thanh toán**, implementation khác trả **true nếu còn được hoàn tiền**. Việc chuẩn hóa tên **check** và kiểu boolean đã làm mờ nghĩa. Hãy đặt contract theo quyết định thật sự như **isCaptured** hoặc **canRefund**, với input/điều kiện phù hợp.

### 10.6. Không đổi đường lỗi khi chỉ muốn đồng nhất method

Khi làm refactor, kiểm tra:

- Input sai sẽ throw trước hay sau khi chạm storage?
- Lỗi **NOT_FOUND** có khác **FORBIDDEN** hoặc **UNAVAILABLE** không?
- Một provider throw đồng bộ khi đăng ký callback, provider kia reject Promise không?
- Có rollback, cleanup, **finally**, logging hoặc metric trước/sau lỗi không?
- Khi retry, có thể tạo một output hai lần, gửi hai email hay tính tiền hai lần không?

Đừng gộp **bug fix về lỗi** vào một thay đổi mang nhãn “Rename Method” mà không có test và chủ ý nghiệp vụ.

## 11. Thiết kế một interface vừa đủ dùng

### 11.1. Đi từ use case đang tồn tại

Người dùng báo cáo trong ví dụ cần:

1. Chọn CSV hoặc JSON.
2. Truyền danh sách LearnerProgress đã chuẩn hóa.
3. Nhận artifact có body và metadata để tải.

Vậy interface **ProgressExporter.export(rows)** có mục đích rõ. Một interface kiểu sau là quá rộng nếu chưa có nhu cầu:

~~~typescript
interface EverythingReportEngine {
  export(rows: readonly LearnerProgress[]): ProgressReportArtifact;
  uploadToCloud(): Promise<void>;
  emailToLearner(): Promise<void>;
  createDashboardChart(): unknown;
  generatePdf(): Uint8Array;
}
~~~

Buộc CSV/JSON implement các method không liên quan dễ dẫn đến **NotSupported**, **null** giả hoặc logic no-op, làm contract trở nên thiếu tin cậy.

### 11.2. Tên method phải thể hiện hành vi

Các tên **run**, **handle**, **process**, **doWork** rất khó mô tả use case nếu nằm ngoài context. **ProgressExporter.export** có nghĩa vì tên interface chỉ rõ vai trò; **CourseCatalog.findById** nói rõ lookup; **PaymentCapture.capture** nói rõ thay đổi thanh toán.

Không cần cố biến mọi method thành **execute**. Tên phải phản ánh **lời hứa chung**, không chỉ khớp kiểu dữ liệu.

### 11.3. Tránh rò kiểu nội bộ của provider

~~~typescript
interface LeakyReportExporter {
  export(rows: readonly LearnerProgress[]): {
    vendorResponse?: unknown;
    csvBuffer?: Uint8Array;
    jsonDocumentId?: string;
  };
}
~~~

Caller vẫn phải biết exporter cụ thể để đọc đúng field. Interface nhìn chung một chữ ký nhưng **không che được khác biệt mà application không nên phụ thuộc**.

Một DTO artifact có ý nghĩa hoặc các capability nhỏ tách biệt sẽ rõ hơn. Nếu provider thực sự trả **documentId** thay vì body, cần xác định đây là một năng lực khác **tạo tài liệu lưu trên server**, không tự ép vào cùng interface tạo body trong RAM.

### 11.4. Đặt interface ở nơi tiêu thụ năng lực

Với một application service cần hoán đổi exporter, nó có thể phụ thuộc vào **ProgressExporter** do package ứng dụng/domain đặt tên. Các adapter của vendor hiện thực contract đó.

Không bắt buộc một SDK bên ngoài phải biết interface nội bộ của bạn; điều này giúp tránh đảo chiều phụ thuộc từ domain sang framework/vendor.

### 11.5. Một fake có thể giúp test orchestration

~~~typescript
class FakeProgressExporter implements ProgressExporter {
  calls: LearnerProgress[][] = [];

  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    this.calls.push(rows.map(row => ({ ...row })));
    return {
      format: "JSON",
      extension: "json",
      contentType: "application/json",
      body: '{"learners":[]}'
    };
  }
}
~~~

Fake có thể kiểm tra use case **đã gọi export với đúng rows**. Nó **không** nên thay test của serializer thật: body giả **{"learners":[]}** không phản ánh dữ liệu khi input có học viên.

**Không chứng minh implementation đúng chỉ bằng cách test qua fake của interface.** Cần contract tests trên implementation thật, và integration test ở nơi xuất file.

## 12. Quy trình migration theo từng bước

### Bước 1 — Liệt kê lớp và consumer thực sự

Ghi những class có thể thay thế, nơi chúng được chọn, caller nào phải viết nhánh mapping, API nào public hoặc thuộc SDK, plugin nào có thể tự nạp implementation.

**Không thấy usage trong một repository** không tự chứng minh không có consumer ngoài repo.

### Bước 2 — Viết lời hứa chung bằng hành vi

Với exporter, xác định **input, output, metadata, thứ tự, escaping, mutation, lỗi, sync/async, giới hạn kích thước**. Với provider có I/O, xác định lúc nào coi thao tác thành công và độ an toàn khi retry.

### Bước 3 — Ghi các khác biệt phải giữ

CSV khác JSON ở định dạng; local cache khác remote store ở latency/failure mode; email khác SMS ở content và delivery semantics. Không đặt tất cả vào một contract chỉ vì code của caller trông giống nhau.

### Bước 4 — Đặt test trước khi di chuyển

Viết regression/characterization tests cho hành vi hiện tại được xác nhận đúng, và expected output độc lập từ yêu cầu. Bổ sung case rỗng, ký tự đặc biệt, giá trị 0, lỗi và side effect.

### Bước 5 — Chọn thay đổi ít tầng nhất

Nếu chỉ lệch tên và sở hữu các lớp: **Rename Method**. Nếu cần hoán đổi theo một type: **Extract Interface/port**. Nếu không sở hữu API: **Adapter**. Nếu khác biệt thật nằm ở owner của một quyết định: **Move Method** trước.

### Bước 6 — Tập trung nơi chọn implementation

Một map **CSV/JSON → ProgressExporter** hoặc switch gọn ở composition root có thể đủ. Mục tiêu không nhất thiết là xóa mọi switch, mà là **consumer không phải biết chi tiết phương thức của concrete exporter**.

### Bước 7 — Di chuyển caller từng nhóm

Chuyển web controller, CLI, batch job và test sang contract mới. Nếu phải giữ facade cũ, để nó ủy quyền vào nguồn mới, tránh hai implementation của cùng quy tắc bị duy trì song song.

### Bước 8 — Bảo vệ khả năng tương thích

Với API đã phát hành, sử dụng deprecation, version và migration theo chính sách. Khi method cũ còn consumer được hỗ trợ, không xóa chỉ vì internal tests xanh.

### Bước 9 — Rà rủi ro vận hành

Kiểm tra content type, encoding, file extension, schema, timeout, giới hạn output, retry, idempotency, quyền truy cập, thông tin nhạy cảm và performance. Những khác biệt này có thể không thể nhìn thấy trong unit test của interface.

### Bước 10 — Đánh giá bằng một yêu cầu mới có thật

Ví dụ khi có yêu cầu thêm XML: liệu chỉ cần một exporter mới và wiring ở một chỗ? Hay phải sửa nhiều consumer vì chúng vẫn biết return shape từng format? Nếu XML cần streaming, contract in-memory hiện có đã đủ chưa?

**Không viết một XML exporter tưởng tượng** chỉ để chứng minh kiến trúc “có thể mở rộng”, nếu không có use case thực.

## 13. Lựa chọn refactoring theo nguyên nhân

| Dấu hiệu đã kiểm chứng | Phương án cân nhắc | Lợi ích mong đợi | Cảnh báo |
| --- | --- | --- | --- |
| Hai lớp cùng hành vi, chỉ khác tên method, đều thuộc sở hữu nội bộ. | **Rename Method / Change Function Declaration**. | Client dùng cùng tên/chữ ký, ít abstraction. | Public API/param semantics có thể bị ảnh hưởng. |
| Những lớp là lựa chọn thay thế của một use case. | **Extract Interface / Introduce Port**. | Consumer dựa vào năng lực chung. | Interface quá rộng hoặc tên chung nhưng nghĩa khác. |
| Lớp thuộc SDK/vendor không sửa được. | **Adapter**. | Translation ở boundary, giữ API gốc. | Nuốt lỗi, làm sai timing hoặc tạo wrapper vô ích. |
| Logic tương tự bị đặt ngoài owner dữ liệu. | **Move Method / Extract Function**. | Tập trung quy tắc có nghĩa. | Đưa I/O sai tầng, tăng God Object. |
| Nhiều class chia sẻ thuật toán ổn định. | **Composition** hoặc **Extract Superclass** có chọn lọc. | Tái sử dụng phần chung. | Base class với flags, hooks, method NotSupported. |
| Chọn concrete class ở nhiều caller. | **Factory nhỏ / Record / DI wiring**. | Tập trung lựa chọn implementation. | Framework plugin/registry sớm không cần thiết. |
| Chỉ một phần năng lực chung. | **Interface Segregation**. | Không buộc class làm việc nó không hỗ trợ. | “EverythingInterface” rộng giả tạo. |
| Return shape và lỗi của vendor khác nhau. | **Normalize DTO/Result ở adapter**. | Client không phải tự xử lý API thô. | Mất dữ liệu lỗi hoặc đổi semantics. |
| Hai lớp không có use case hoán đổi. | **Giữ interface khác nhau**, đặt tên rõ. | Không tạo abstraction giả. | Bị ép chung chỉ vì cú pháp tương tự. |

Không có quy tắc **“Alternative Classes → buộc dùng inheritance”**. Đó là một cách triển khai có thể có, không phải nguyên nhân hay mục tiêu của refactoring.

## 14. Liên hệ với những code smell khác

| Code smell | Điểm giao với giao diện thiếu thống nhất | Điểm khác cần phân biệt |
| --- | --- | --- |
| **Alternative Classes with Different Interfaces** | Các lựa chọn cùng năng lực có interface khác nhau ngoài ý muốn. | Trọng tâm là **lời hứa chung và khả năng dùng thay thế**, không yêu cầu implementation giống nhau. |
| **Duplicate Code** | Caller chép nhiều mapping, hoặc class cùng chứa quy tắc trùng. | Code giống nhau có thể thuộc chính sách độc lập. |
| **Shotgun Surgery** | Thêm provider/format buộc sửa các caller chỉ để đổi cách gọi. | Tích hợp mới có thể cần test và mapping riêng hợp lệ. |
| **Repeated Switches** | Nhiều nơi switch theo format để gọi method khác nhau. | Một switch ở composition root có thể hợp lý. |
| **Feature Envy** | Caller dùng nhiều internal fields của exporter/provider để tự tính. | Không phải mọi adapter đều nên chuyển method vào domain object. |
| **Inappropriate Intimacy** | Caller biết payload/response internals của từng concrete class. | Adapter đọc SDK schema là coupling có chủ đích. |
| **Middle Man** | Bọc class bằng nhiều wrapper pass-through nhưng không giảm phụ thuộc. | Adapter thay đổi contract thật sự có giá trị. |
| **Speculative Generality** | Tạo hierarchy/factory/registry cho biến thể chưa được yêu cầu. | Một port nhỏ dùng để hoán đổi implementation thật có thể phù hợp. |
| **Large Class** | Một ExportManager gom xuất file, email, auth, upload và analytics. | Một class điều phối nhỏ không tự là Large Class. |
| **Primitive Obsession** | Format/provider nhận string tùy ý, dễ gõ sai. | Union/enum và parser không tự đồng nhất lỗi/hành vi. |
| **Data Clumps** | Nhóm input hay đi cùng nhưng truyền theo thứ tự khác nhau giữa các class. | Một parameter object không có ngữ nghĩa có thể làm API khó hiểu hơn. |
| **Global Data** | Registry mutable toàn cục khiến test hoặc request thay đổi mapping lẫn nhau. | Mapping format bất biến process-scoped có thể hợp lý. |

Một refactor tốt có thể giảm **nhiều triệu chứng cùng lúc**: đưa những chuyển đổi bị lặp từ caller sang adapter giúp giảm Duplicate Code, Repeated Switches và Inappropriate Intimacy. Nhưng không cần tạo ba abstraction riêng chỉ vì có ba tên smell.

## 15. Bằng chứng và chỉ số để ưu tiên

| Bằng chứng/chỉ số | Có thể hỗ trợ điều gì? | Không tự chứng minh |
| --- | --- | --- |
| **Số nơi phân nhánh theo concrete type** | Tìm nơi caller phải biết implementation. | Mọi switch đều cần loại bỏ. |
| **Số wrapper mapping bị lặp** | Nhận ra conversion có thể được tập trung. | Mỗi wrapper đều không đáng có. |
| **Churn/co-change khi thêm format** | Phạm vi thay đổi do thiếu contract chung. | Nhiều file đổi là code smell chắc chắn. |
| **Lỗi do quên metadata/error mapping** | Hậu quả cụ thể của conversion phân tán. | Chỉ cần interface là lỗi sẽ hết. |
| **Chi phí dựng fake khi test** | Mức khó thay thế dependency hiện tại. | Có fake thì luôn cần interface mới. |
| **Khác biệt pre/post-condition** | Phát hiện những class không thể dùng chung contract rộng. | Cùng tên method bảo đảm semantics. |
| **Số method NotSupported** | Có thể báo hiệu interface quá lớn. | Mọi capability negotiation đều sai. |
| **Public API usages** | Rủi ro breaking change khi đổi tên. | Internal grep tìm được mọi consumer ngoài repo. |
| **Contract/integration test coverage** | Độ tin cậy lúc migrate. | Coverage cao tự chứng minh behavior đúng. |
| **Latency/memory/giới hạn mỗi implementation** | Khả năng hoán đổi thật trong production. | Cùng return type thì cùng tải/hiệu năng. |

Không có ngưỡng cứng như **“ba method khác tên là smell”**. Một lỗi mất giao dịch vì hai adapter báo thành công khác nhau đáng ưu tiên hơn một sự khác tên method không có caller chung.

## 16. Những tình huống đối chiếu

### Tình huống A — Hai bộ formatter chỉ khác tên

**PlainFormatter.toText** và **UppercaseFormatter.format** cùng nhận string, trả string, không có side effect và được UI lựa chọn.

**Nhận định:** có thể Rename Method, và chỉ Extract Interface nếu caller cần hoán đổi thông qua một type. Không cần base hierarchy nhiều tầng.

### Tình huống B — Hai nguồn khóa học

DB trả **Course | null**, remote API trả **Promise<Result>** và có timeout.

**Nhận định:** chỉ dùng chung port khi mục đích lookup thật sự giống nhau. Adapter chuẩn hóa NOT_FOUND, không nuốt lỗi mạng; kiểm tra sync/async và consistency.

### Tình huống C — Hai lớp chỉ cùng chữ “save”

**DraftService.saveDraft** ghi bản nháp; **PaymentService.capture** thu tiền.

**Nhận định:** không phải hai implementation của cùng năng lực. Một method tên **process** chung dễ che tác dụng phụ quan trọng.

### Tình huống D — Exporter đã thống nhất

CSV/JSON đều implement **export(rows)** trả artifact đúng metadata, và lựa chọn implementation tập trung ở một nơi.

**Nhận định:** khác thuật toán và output là đúng; không cần tiếp tục refactor chỉ để nội bộ trông giống nhau.

### Tình huống E — SDK notification không được sửa

SDK dùng **push(payload)** nhưng application cần **send(message)**.

**Nhận định:** adapter có thể hữu ích. Phải xác định “send thành công” là provider nhận hay người dùng nhận, cùng timeout/retry/error mapping.

### Tình huống F — Interface bắt mọi class hỗ trợ preview

CSV exporter không có preview, nhưng base interface yêu cầu method **preview()** nên nó trả null.

**Nhận định:** interface có thể quá rộng. Tách **Exportable/Previewable** hoặc biểu diễn capability phù hợp; không ngầm định null có cùng nghĩa với một preview rỗng.

### Tình huống G — Hai exporter trả thứ tự khác nhau

Exporter A giữ input order, exporter B tự **sort** theo learnerId.

**Nhận định:** thống nhất chữ ký chưa đủ. Nếu hợp đồng yêu cầu giữ thứ tự, B không đáp ứng; cần sửa behavior hoặc làm rõ khác biệt có chủ đích.

### Tình huống H — Metadata lặp ở nhiều caller

Web controller, CLI và job đều viết cùng mapping format → content type/extension.

**Nhận định:** đưa metadata đúng về **ProgressReportArtifact** và một điểm xử lý có thể giảm duplication và lỗi. Kiểm tra HTTP content-disposition, encoding tại boundary.

### Tình huống I — CSV chứa dữ liệu không tin cậy

LearnerId có thể được phần mềm bảng tính hiểu như công thức.

**Nhận định:** quote CSV đúng cú pháp chưa chống formula injection. Cần chính sách riêng phù hợp consumer và test an toàn; refactor interface không tự xử lý.

### Tình huống J — Local cache và remote cache

Local **get(id)** trả sync, remote **fetch(id)** trả Promise.

**Nhận định:** có thể thống nhất Promise nếu use case chấp nhận async, nhưng phải kiểm tra lỗi, latency, cache consistency và hủy tác vụ; không giả vờ remote đồng bộ.

### Tình huống K — API public đã được dùng

Package export **JsonGenerator.generateDocument** cho đối tác. Nội bộ muốn dùng **ProgressExporter.export**.

**Nhận định:** có thể giữ adapter/shim và deprecation. Search usages nội bộ bằng 0 không phải bằng chứng không có consumer.

### Tình huống L — Hai đơn vị đo khác nhau

Provider A trả durationMinutes, B trả durationSeconds, cả hai method tên **getDuration**.

**Nhận định:** interface đã giống cú pháp nhưng semantics chưa giống. Chuẩn hóa đơn vị và test biên, tránh number không có nghĩa.

### Tình huống M — Abstract base class phình ra

Team tạo AbstractReportEngine với 15 hooks và nhiều NotSupported chỉ để CSV/JSON có **export**.

**Nhận định:** rủi ro Speculative Generality và Refused Bequest. Interface nhỏ với composition phù hợp hơn khi chưa có thuật toán chung ổn định.

### Tình huống N — Lỗi rate limit

Provider A trả errorCode RATE_LIMIT, B throw TooManyRequests.

**Nhận định:** Adapter có thể chuẩn hóa lỗi, nhưng phải giữ thời gian retry và ngữ nghĩa lỗi khác. Không catch tất cả rồi trả false.

### Tình huống O — Callback API và Promise API

Provider A gọi callback(error,data), B trả Promise.

**Nhận định:** Adapter Promise cần bảo vệ khi callback bị gọi hai lần, lỗi đồng bộ khi đăng ký, timeout/cancellation nếu cần. Đổi tên method không đủ.

### Tình huống P — Hai exporter có chính sách dữ liệu riêng

Một exporter chia sẻ công khai phải ẩn danh học viên, exporter kiểm toán nội bộ giữ định danh.

**Nhận định:** không chỉ là khác format. Cần authorization, data minimization và có thể tách use case/input được cấp quyền; interface chung không thể thay một chính sách dữ liệu.

## 17. Bài tập tự kiểm tra

### Bài 1 — Chỉ khác tên method

Hai class **PlainFormatter.toText(label)** và **TitleCaseFormatter.format(label)** cùng nhận string, trả string, không có side effect.

**Hỏi:** Nếu chúng là lựa chọn thay thế, thay đổi nhỏ nhất là gì?

**Gợi ý:** Thống nhất method name như **format**, sau đó thêm interface nhỏ nếu caller cần thay implementation. Không lập hierarchy chỉ vì đổi tên.

### Bài 2 — Lời hứa chung của exporter

CSV writer trả string; JSON generator trả object chứa text. Cả hai tạo báo cáo từ cùng list.

**Hỏi:** Contract chung nên là “body giống nhau” hay “tạo report artifact”?

**Gợi ý:** Artifact chứa format, metadata và body; nội dung CSV/JSON khác nhau có chủ đích.

### Bài 3 — Hai công việc không tương đương

**authorizePayment(amount)** và **capturePayment(authorizationId)** đều thuộc payment.

**Hỏi:** Có nên gom thành **processPayment** với object optional fields?

**Gợi ý:** Không chỉ vì cùng miền. Phải giữ rõ điều kiện và side effect của từng bước; một object optional mơ hồ có thể dẫn tới lỗi thanh toán.

### Bài 4 — Không sở hữu API cũ

Một library public có **makeCsv(rows)**; use case muốn dùng **export(rows)** thống nhất.

**Hỏi:** Nên sửa API public ngay hay dùng Adapter?

**Gợi ý:** Adapter thường hữu ích để giữ compatibility; cần xem version, consumer và test contract.

### Bài 5 — Runtime format không hợp lệ

HTTP gửi **format: "XML"** nhưng handler ép kiểu thành **ReportFormat**.

**Hỏi:** TypeScript có ngăn lỗi runtime không?

**Gợi ý:** Không; cần parse/validate giá trị ngoài hệ thống và trả lỗi đúng hợp đồng.

### Bài 6 — CSV và JSON phải bảo toàn gì?

CSV có header, JSON có trường learners; dữ liệu gồm hai học viên.

**Hỏi:** Cần test bất biến chung nào?

**Gợi ý:** Tập và thứ tự học viên, số liệu, không mutate input, metadata đúng; body riêng theo định dạng.

### Bài 7 — Giá trị 0 bị thay

Adapter viết **completedLessons: source.completed || 1**.

**Hỏi:** Vì sao sai với số bài hoàn thành bằng 0?

**Gợi ý:** 0 falsy nên thành 1. Chỉ dùng default khi hợp đồng xác nhận và phân biệt null/undefined với 0.

### Bài 8 — Timeout thành null

RemoteCatalog adapter catch mọi lỗi rồi trả null như DbCatalog.

**Hỏi:** Hậu quả?

**Gợi ý:** Lỗi hạ tầng bị hiểu thành dữ liệu không tồn tại. Cần phân loại NOT_FOUND và lỗi hệ thống rõ ràng.

### Bài 9 — Interface quá rộng

Mọi exporter phải implement **export**, **preview**, **upload**, **sendEmail** nhưng CSV chỉ cần export.

**Hỏi:** Chọn giải pháp nào?

**Gợi ý:** Interface Segregation hoặc tách use case; không ép phương thức NotSupported.

### Bài 10 — Có cần plugin registry?

Ứng dụng có hai exporter, một chỗ chọn format, không có use case plugin.

**Hỏi:** Có cần dynamic discovery/DI framework phức tạp?

**Gợi ý:** Chưa có bằng chứng. Một Record hoặc switch ở composition root là đủ.

### Bài 11 — Cùng Promise<void> nhưng khác nghĩa

Hai sender cùng có **send(message): Promise<void>**; A resolve khi provider nhận, B resolve khi người nhận đọc.

**Hỏi:** Đã hoán đổi được chưa?

**Gợi ý:** Chưa chắc. Contract về thời điểm thành công và delivery status khác nhau.

### Bài 12 — Đổi sync sang Promise

Một exporter sync, exporter kia async. Team chuẩn hóa method thành Promise.

**Hỏi:** Test gì trước khi migrate?

**Gợi ý:** Await, rejection/throw timing, timeout, side effect, cancellation và trình tự gọi.

### Bài 13 — Public API có external consumer

Grep nội bộ không thấy **makeCsv**, nhưng package đã công bố nó.

**Hỏi:** Có thể xóa ngay không?

**Gợi ý:** Không. Cần xác minh consumer, deprecation, semver và migration.

### Bài 14 — Kiểu trả giống nhưng đơn vị khác

Hai method đều **getDuration(): number**, một trả phút, một trả giây.

**Hỏi:** Giao diện đã tương đương chưa?

**Gợi ý:** Chưa; chuẩn hóa đơn vị, đặt tên có nghĩa và test chuyển đổi.

### Bài 15 — Hai repository khác vai trò

UserRepository tìm người dùng; AnalyticsRepository tổng hợp phiên học.

**Hỏi:** Có phải Alternative Classes with Different Interfaces không?

**Gợi ý:** Không chỉ vì đều là repository; không có bằng chứng chúng thay thế nhau ở một use case.

### Bài 16 — Đã giảm coupling nhưng output còn sai

Trước đây thêm format phải sửa sáu caller; sau đó chỉ thêm class+wiring, nhưng một exporter làm rơi trường requiredLessons.

**Hỏi:** Refactor đã đạt chưa?

**Gợi ý:** Có thể giảm coupling, nhưng chưa đúng contract dữ liệu. Cần test expected output cho từng implementation.

### Bài 17 — CSV formula injection

CsvProgressExporter quote learnerId đúng cú pháp nhưng người dùng mở file trong spreadsheet có thể kích hoạt công thức.

**Hỏi:** Chỉ chuẩn hóa interface có giúp không?

**Gợi ý:** Không. Cần chính sách xử lý dữ liệu không tin cậy theo consumer spreadsheet và test an toàn riêng.

### Bài 18 — Hai format có quyền hiển thị dữ liệu khác

Một báo cáo public phải ẩn danh học viên, báo cáo kiểm toán nội bộ giữ learnerId.

**Hỏi:** Có nên gộp hoàn toàn trong một interface mà không nêu quyền?

**Gợi ý:** Phải có authorization/data minimization, có thể tách use case hoặc input đã được kiểm tra quyền; format không thay thế chính sách dữ liệu.

## 18. Mẫu ghi chú chẩn đoán trong code review

| Mục | Cần ghi và kiểm tra |
| --- | --- |
| **Các lớp được so sánh** | Class A/B/C thuộc module, SDK hoặc team nào? |
| **Năng lực chung** | Use case nào chọn chúng thay thế? Lời hứa chung là gì? |
| **Giao diện hiện tại** | Method name, tham số, return shape, lỗi, sync/async và side effect khác nhau ở đâu? |
| **Miền input** | Có cùng validation, dữ liệu hỗ trợ, giới hạn kích thước, quyền và tiền điều kiện không? |
| **Hậu điều kiện** | Output giữ dữ liệu, thứ tự, đơn vị, metadata, trạng thái như thế nào? |
| **Khác biệt có chủ đích** | Format, provider, capability, lifecycle, transaction, performance, quyền? |
| **Caller bị ảnh hưởng** | Bao nhiêu chỗ tự switch hoặc chuyển đổi input/result/error? |
| **Ownership/API** | Có sửa được class gốc? Public API, plugin và external consumer nào? |
| **Phản chứng** | Có phải hai trách nhiệm độc lập hoặc hai loại kết quả khác nhau không? |
| **Giải pháp tối thiểu** | Rename, Extract Interface, Adapter, Move Method, segregate hay giữ nguyên? |
| **Rủi ro migration** | Unknown input, số 0, null/error, timeout, side effect, idempotency, content type? |
| **Test** | Contract chung, expected theo implementation, integration, compatibility và dữ liệu nhạy cảm? |
| **Tiêu chí thành công** | Caller không phải biết concrete API khi không cần, kết quả đúng, không tạo base class lớn. |

## 19. Sáu câu hỏi tổng kết cho một PR

1. **Có khả năng thay thế thực không?** Hai class phục vụ cùng use case hay chỉ có vẻ giống nhau?
2. **Một contract chung thực sự hứa gì?** Ghi rõ precondition, postcondition, lỗi, side effect và lifecycle.
3. **Khác biệt nào cần giữ?** Format, vendor, bảo mật, khả năng streaming, consistency và giới hạn vận hành.
4. **Giải pháp ít tầng nhất là gì?** Rename nếu chỉ lệch tên; Adapter nếu API ngoài; interface nhỏ khi caller cần hoán đổi.
5. **Có test bảo vệ điều chung và điều riêng không?** Bảo toàn output, metadata, lỗi, input và hợp đồng công khai.
6. **Có giảm coupling chứ không chỉ đổi hình thức không?** Khi thêm class mới, những consumer không liên quan có còn phải hiểu method/response riêng không?

Nếu chưa trả lời được câu 1–2, **không nên vội chuẩn hóa API**. Hãy làm rõ ý nghĩa công việc trước khi chọn pattern.

## Ghi nhớ

- **Alternative Classes with Different Interfaces** đáng chú ý khi các lớp **thực sự làm cùng một công việc theo góc nhìn consumer**, nhưng buộc consumer hiểu nhiều cách gọi và chuyển đổi kết quả không cần thiết.
- **Tên method giống nhau không đồng nghĩa hợp đồng giống nhau.** Precondition, output, đơn vị, lỗi, side effect, async và giới hạn vận hành đều quan trọng.
- **Thống nhất điều chung, giữ điều riêng.** CSV/JSON đều tạo artifact báo cáo, nhưng body, content type và extension phải theo định dạng.
- **Chọn phương án nhỏ nhất phù hợp:** Rename Method khi lệch tên; Extract Interface/port khi cần hoán đổi; Adapter khi không sở hữu API; phân tách capability nếu các lớp không hỗ trợ như nhau.
- **Đừng gộp hai trách nhiệm khác nhau** như authorize/capture hoặc export/streaming chỉ để xóa sự khác nhau trong chữ ký.
- **Không giấu lỗi sau fallback chung.** Timeout không phải NOT_FOUND; không tự đổi 0 thành default; Promise thành công không nhất thiết nghĩa tác dụng phụ đã hoàn tất.
- **Bảo vệ bằng test kép:** contract chung cho mọi implementation và expected result riêng theo format/provider. Unit test không thay thế migration/integration checks.
- **Đo thành công bằng hành vi và chi phí bảo trì**, không chỉ số interface hoặc method được đổi tên.

Khi thấy hai lớp “làm gần giống nhau”, hãy hỏi: **“Chúng có thực sự là lựa chọn thay thế cho cùng một năng lực?”, “Phần khác biệt API nào tình cờ và phần nào mang ý nghĩa?”, “Hợp đồng nhỏ nhất nào giúp caller không cần biết implementation mà vẫn giữ đúng kết quả?”**. Trả lời dựa trên ngữ cảnh, test và quyền sở hữu API sẽ giúp sửa giao diện thiếu thống nhất mà không tạo abstraction áp đặt hoặc làm mất những bảo đảm quan trọng của từng lớp.
