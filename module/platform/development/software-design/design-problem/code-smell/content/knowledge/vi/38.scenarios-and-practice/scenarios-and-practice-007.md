# So sánh giữ điều kiện tập trung với chuyển sang đa hình

Một module xuất báo cáo hỗ trợ CSV, JSON và XML. Khi thêm định dạng, developer phải tìm các câu lệnh switch trong nhiều nơi: chọn serializer, đặt content type, ghi tên file và ghi audit. Một đề xuất là gom mọi nhánh về một switch duy nhất. Đề xuất khác là tạo interface Exporter và một implementation cho từng định dạng. Có người còn muốn dùng kế thừa để tạo một class cơ sở cùng nhiều subclass.

Không có lựa chọn nào đúng chỉ vì nó mang tên một kỹ thuật thiết kế. **Điều kiện tập trung** có thể rất rõ ràng khi tập biến thể nhỏ và ổn định. **Đa hình** có thể phù hợp khi mỗi biến thể có hành vi riêng, được mở rộng độc lập hoặc cần dependency riêng. Nếu chuyển sang đa hình quá sớm, code có thể tăng số class, interface và indirection mà không giảm chi phí thay đổi.

Bài học thuộc chương **Tình huống và thực hành** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Khi gặp nhiều điều kiện theo loại, cần xác minh xem đó là một quyết định tập trung hợp lý hay là dấu hiệu hành vi của nhiều loại đang bị trộn trong một nơi.

Trọng tâm của bài:

> **Không phải mọi câu lệnh if hoặc switch đều là code smell. Hãy giữ điều kiện tập trung khi tập biến thể đóng, nhỏ và thay đổi cùng nhau; cân nhắc đa hình khi các biến thể có hành vi riêng, được mở rộng độc lập hoặc cần dependency khác nhau. Quyết định dựa trên cách hệ thống thay đổi, không dựa trên sở thích với pattern.**

Ta sẽ dùng ví dụ xuất tài liệu để so sánh hai cách thiết kế, xem trade-off về độ rõ ràng, mở rộng, test, dependency và vận hành, rồi thực hành một quy trình chuyển đổi an toàn.

## 1. Điều kiện tập trung và đa hình giải quyết vấn đề gì?

Khi hành vi phụ thuộc vào một loại, trạng thái hoặc biến thể, code cần một cơ chế chọn cách xử lý.

Ví dụ:

- Xuất báo cáo theo định dạng CSV, JSON hoặc XML;
- Tính phí theo phương thức vận chuyển;
- Xử lý payment theo provider;
- Xác định quyền theo loại tài khoản;
- Áp dụng chính sách theo loại khách hàng;
- Chuyển trạng thái theo state machine.

Có hai hướng phổ biến:

1. **Điều kiện tập trung:** một function/module kiểm tra discriminator rồi chọn behavior bằng if, switch hoặc map function.
2. **Đa hình:** caller gọi một contract chung; implementation phù hợp xử lý hành vi cụ thể.

### 1.1. Điều kiện tập trung là gì?

Một function nhận loại dữ liệu và dùng điều kiện để chọn behavior:

~~~ts
type ExportFormat = "csv" | "json" | "xml";

function exportDocument(
  format: ExportFormat,
  rows: readonly ExportRow[]
): string {
  switch (format) {
    case "csv":
      return exportCsv(rows);
    case "json":
      return exportJson(rows);
    case "xml":
      return exportXml(rows);
  }
}
~~~

Tất cả quyết định chọn format nằm ở một điểm. Người đọc có thể xem đầy đủ các biến thể trong cùng một function.

### 1.2. Đa hình là gì?

Caller phụ thuộc vào một contract chung. Mỗi implementation cung cấp behavior riêng:

~~~ts
interface DocumentExporter {
  export(rows: readonly ExportRow[]): string;
}
~~~

Một implementation có thể là CSV exporter, implementation khác là JSON exporter. Caller không cần biết thuật toán cụ thể:

~~~ts
function createExport(
  exporter: DocumentExporter,
  rows: readonly ExportRow[]
): string {
  return exporter.export(rows);
}
~~~

Đa hình ở đây có thể được thực hiện bằng interface và composition. Không bắt buộc phải dùng class inheritance.

### 1.3. Đừng nhầm đa hình với việc tạo nhiều class

Đa hình có nghĩa là nhiều implementation có thể được sử dụng qua một contract chung. Trong TypeScript, object literal cũng có thể đáp ứng interface:

~~~ts
const csvExporter: DocumentExporter = {
  export: exportCsv,
};
~~~

Nếu một object/function nhỏ là đủ, không cần tạo một class chỉ để có tên pattern.

## 2. Ví dụ: hệ thống xuất tài liệu

Giả sử ứng dụng có các yêu cầu:

- Xuất dữ liệu báo cáo ra CSV, JSON và XML;
- Cùng một tập dữ liệu có thể xuất qua nhiều format;
- Quy tắc chọn format là một phần của request;
- Tập format hiện tại được kiểm soát trong một codebase;
- Mọi format đều chạy trong cùng process;
- Không cần plugin do khách hàng cài ở runtime.

Kiểu dữ liệu dùng chung:

~~~ts
export type ExportRow = Readonly<{
  orderId: string;
  customerName: string;
  totalVnd: number;
}>;

export type ExportRequest = Readonly<{
  format: "csv" | "json" | "xml";
  rows: readonly ExportRow[];
}>;
~~~

Ta cần chọn cách biểu diễn ba serializer này. Câu hỏi không phải "đa hình có tốt hơn switch không?", mà là **tập biến thể có đóng hay mở, behavior có khác biệt đáng kể không, và ai chịu trách nhiệm thêm biến thể mới?**

## 3. Cách A: giữ điều kiện tập trung

Một triển khai trực tiếp:

~~~ts
// export-document.ts
import {
  type ExportRequest,
  type ExportRow,
} from "./export-types";

function escapeCsv(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}

function exportCsv(rows: readonly ExportRow[]): string {
  const header = "orderId,customerName,totalVnd";
  const lines = rows.map((row) => [
    escapeCsv(row.orderId),
    escapeCsv(row.customerName),
    String(row.totalVnd),
  ].join(","));

  return [header, ...lines].join("\n");
}

function exportJson(rows: readonly ExportRow[]): string {
  return JSON.stringify(rows);
}

function escapeXml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

function exportXml(rows: readonly ExportRow[]): string {
  const items = rows.map((row) =>
    "<order>" +
      "<id>" + escapeXml(row.orderId) + "</id>" +
      "<customer>" + escapeXml(row.customerName) + "</customer>" +
      "<totalVnd>" + row.totalVnd + "</totalVnd>" +
    "</order>"
  );

  return "<orders>" + items.join("") + "</orders>";
}

function assertNever(value: never): never {
  throw new Error("Unsupported variant: " + String(value));
}

export function exportDocument(request: ExportRequest): string {
  switch (request.format) {
    case "csv":
      return exportCsv(request.rows);
    case "json":
      return exportJson(request.rows);
    case "xml":
      return exportXml(request.rows);
  }
  return assertNever(request.format);
}
~~~

Đây là ví dụ minh họa cấu trúc, không phải serializer production đầy đủ. CSV/XML thực tế cần xử lý encoding, schema, namespace, invalid characters, null và giới hạn dữ liệu theo contract.

### 3.1. Ưu điểm của điều kiện tập trung

- **Dễ nhìn thấy tập biến thể:** người đọc xem một switch là biết các format được hỗ trợ.
- **Luồng điều khiển tường minh:** việc chọn serializer xảy ra tại một điểm.
- **Ít khái niệm:** không cần interface, factory hoặc registry nếu chỉ có vài function.
- **Compiler có thể hỗ trợ exhaustiveness:** union type và nhánh kiểm tra đầy đủ giúp phát hiện format mới chưa được xử lý.
- **Dễ debug:** breakpoint đặt tại một điểm dispatch.
- **Phù hợp với tập biến thể đóng:** ứng dụng kiểm soát toàn bộ các format.

### 3.2. Nhược điểm của điều kiện tập trung

- Thêm format mới cần sửa function dispatch;
- Nếu cùng một format được kiểm tra ở nhiều method, logic có thể phân tán;
- Một nhánh phình to có thể trở thành Long Method;
- Nhiều hành vi khác nhau có thể bị gom vào một module;
- Nếu từng nhánh cần dependency riêng, function có thể nhận quá nhiều dependency;
- Các nhóm phát triển độc lập có thể thường xuyên sửa cùng một file.

### 3.3. Switch có thể là cách thể hiện domain model tốt

Với tập variant nhỏ và đóng, switch trên discriminated union thường làm domain rule dễ đọc hơn một hierarchy. Ví dụ, một trạng thái order có ba giá trị và mỗi chuyển đổi được mô tả trong một function trung tâm có thể dễ kiểm tra hơn nhiều subclass.

Không nên chuyển sang đa hình chỉ để tránh nhìn thấy từ khóa switch.

## 4. Kiểm tra tính đầy đủ của điều kiện

Một switch trên union type có thể dùng helper để bảo vệ nhánh chưa được xử lý:

~~~ts
function assertNever(value: never): never {
  throw new Error("Unsupported variant: " + String(value));
}

export function exportDocument(request: ExportRequest): string {
  switch (request.format) {
    case "csv":
      return exportCsv(request.rows);
    case "json":
      return exportJson(request.rows);
    case "xml":
      return exportXml(request.rows);
    default:
      return assertNever(request.format);
  }
}
~~~

Nếu thêm format mới vào union mà quên xử lý switch, TypeScript có thể báo lỗi tại nhánh assertNever khi type checking được bật đúng cách.

### 4.1. Vì sao exhaustiveness quan trọng?

Không có kiểm tra đầy đủ, code có thể:

- Trả về undefined;
- Rơi xuống default không rõ nghĩa;
- Dùng serializer sai;
- Im lặng bỏ qua một loại mới;
- Chỉ phát hiện lỗi khi consumer chạy.

Với domain có tập trạng thái đóng, exhaustiveness là một bảo đảm có giá trị.

### 4.2. Unknown value từ bên ngoài

TypeScript union chỉ bảo vệ code đã được type-check. Dữ liệu HTTP, queue hoặc file là dữ liệu runtime và có thể chứa giá trị lạ.

Parse ở boundary:

~~~ts
function parseExportFormat(value: unknown): ExportFormat {
  if (value === "csv" || value === "json" || value === "xml") {
    return value;
  }
  throw new Error("Unsupported export format");
}
~~~

Không ép kiểu trực tiếp bằng type assertion. Ép kiểu chỉ làm compiler im lặng; nó không xác thực dữ liệu.

## 5. Cách B: chuyển hành vi sang đa hình

Nếu mỗi format có behavior riêng và tập format có khả năng mở rộng, có thể tạo contract:

~~~ts
// document-exporter.ts
import { type ExportRow } from "./export-types";

export interface DocumentExporter {
  readonly format: string;
  export(rows: readonly ExportRow[]): string;
}
~~~

Mỗi implementation chịu trách nhiệm serialization của mình:

~~~ts
// csv-exporter.ts
import {
  type DocumentExporter,
} from "./document-exporter";
import { type ExportRow } from "./export-types";

function escapeCsv(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}

export class CsvExporter implements DocumentExporter {
  readonly format = "csv";

  export(rows: readonly ExportRow[]): string {
    const header = "orderId,customerName,totalVnd";
    const lines = rows.map((row) => [
      escapeCsv(row.orderId),
      escapeCsv(row.customerName),
      String(row.totalVnd),
    ].join(","));

    return [header, ...lines].join("\n");
  }
}
~~~

~~~ts
// json-exporter.ts
import {
  type DocumentExporter,
} from "./document-exporter";
import { type ExportRow } from "./export-types";

export class JsonExporter implements DocumentExporter {
  readonly format = "json";

  export(rows: readonly ExportRow[]): string {
    return JSON.stringify(rows);
  }
}
~~~

~~~ts
// xml-exporter.ts
import {
  type DocumentExporter,
} from "./document-exporter";
import { type ExportRow } from "./export-types";

function escapeXml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

export class XmlExporter implements DocumentExporter {
  readonly format = "xml";

  export(rows: readonly ExportRow[]): string {
    const items = rows.map((row) =>
      "<order>" +
        "<id>" + escapeXml(row.orderId) + "</id>" +
        "<customer>" + escapeXml(row.customerName) + "</customer>" +
        "<totalVnd>" + row.totalVnd + "</totalVnd>" +
      "</order>"
    );

    return "<orders>" + items.join("") + "</orders>";
  }
}
~~~

Caller làm việc qua contract chung:

~~~ts
export function createExport(
  exporter: DocumentExporter,
  rows: readonly ExportRow[]
): string {
  return exporter.export(rows);
}
~~~

Caller không cần biết exporter là CSV, JSON hay XML. Behavior được phân phối theo implementation.

### 5.1. Dispatch vẫn cần một nơi chọn implementation

Đa hình không tự quyết định implementation nào được dùng. Cần một composition root, registry, factory hoặc dependency injection để chọn exporter.

Với tập format đóng trong TypeScript, có thể dùng registry có type đầy đủ:

~~~ts
type ExportFormat = "csv" | "json" | "xml";

const exporters: Record<ExportFormat, DocumentExporter> = {
  csv: new CsvExporter(),
  json: new JsonExporter(),
  xml: new XmlExporter(),
};

export function exportDocument(request: ExportRequest): string {
  return exporters[request.format].export(request.rows);
}
~~~

Registry làm rõ mapping giữa format và implementation. Thêm một format vẫn cần cập nhật type và registry, nhưng dispatcher không phải sửa một switch chứa thuật toán.

### 5.2. Registry động cho plugin

Nếu ứng dụng thực sự cho phép plugin đăng ký exporter lúc khởi động:

~~~ts
class ExporterRegistry {
  private readonly exporters = new Map<string, DocumentExporter>();

  register(exporter: DocumentExporter): void {
    if (this.exporters.has(exporter.format)) {
      throw new Error("Duplicate exporter: " + exporter.format);
    }
    this.exporters.set(exporter.format, exporter);
  }

  get(format: string): DocumentExporter {
    const exporter = this.exporters.get(format);
    if (!exporter) {
      throw new Error("Unsupported export format: " + format);
    }
    return exporter;
  }
}
~~~

Registry động có ích khi plugin thật sự được nạp từ module/package khác. Đổi lại, lỗi thiếu hoặc trùng đăng ký có thể chỉ xuất hiện lúc runtime. Cần validate registry lúc startup và có test cho cấu hình plugin.

### 5.3. Đa hình không bắt buộc dùng kế thừa

Có thể dùng:

- Interface + class;
- Interface + object literal;
- Function type + map function;
- Strategy được inject;
- Plugin implement contract;
- Adapter quanh thư viện bên ngoài.

Chọn hình thức ít ceremony nhất mà vẫn biểu đạt đúng contract.

## 6. So sánh hai cách bằng cùng một tiêu chí

| Tiêu chí | Điều kiện tập trung | Đa hình |
| --- | --- | --- |
| Tập variant nhỏ, đóng | Thường rất phù hợp | Có thể dư abstraction |
| Variant có thuật toán riêng | Switch có thể dài | Mỗi implementation chứa behavior riêng |
| Thêm variant | Sửa nhánh trung tâm | Thêm implementation và đăng ký |
| Tập variant mở/plugin | Cần cập nhật central switch | Có thể mở rộng qua registry |
| Khả năng thấy mọi behavior | Cao, các nhánh gần nhau | Phải lần theo implementation |
| Exhaustiveness compile-time | Tốt với discriminated union | Tốt với registry typed; runtime registry cần validate |
| Dependency riêng theo variant | Switch có thể nhận nhiều dependency | Có thể inject dependency cho từng strategy |
| Test | Table-driven test trên function | Test từng implementation + contract |
| Debug | Dễ đặt breakpoint ở dispatch | Cần lần theo runtime implementation |
| Số khái niệm | Thường ít | Interface, implementation, registry/factory |
| Cô lập thay đổi | Có thể phải sửa central function | Có thể sửa implementation riêng |
| Boilerplate | Ít với nhánh nhỏ | Tăng nếu class quá đơn giản |

Không có cột nào thắng tuyệt đối. Hãy chọn dựa trên cách tập variant thay đổi và mức độ khác biệt giữa behavior.

## 7. Khi nên giữ điều kiện tập trung

Giữ switch/if khi phần lớn các điều sau đúng:

- Tập variant nhỏ và được kiểm soát trong cùng module;
- Các variant thay đổi cùng nhau;
- Hành vi mỗi nhánh ngắn và dễ đọc;
- Không có dependency riêng đáng kể;
- Người đọc cần thấy toàn bộ quyết định ở một nơi;
- Test table-driven đơn giản;
- Không có nhu cầu nạp implementation từ bên ngoài;
- Thêm variant không xảy ra thường xuyên;
- Việc tập trung giúp bảo vệ invariant toàn cục.

### 7.1. Ví dụ trạng thái đóng

~~~ts
type OrderStatus =
  | "draft"
  | "submitted"
  | "confirmed"
  | "cancelled";

function canCancel(status: OrderStatus): boolean {
  switch (status) {
    case "draft":
    case "submitted":
      return true;
    case "confirmed":
    case "cancelled":
      return false;
  }
}
~~~

Nếu state transition là một tập nhỏ, được quản lý bởi cùng domain owner, switch có thể là cách trực tiếp nhất để xem invariant.

### 7.2. Một điểm quyết định trung tâm có thể giảm duplication

Nếu 4 module đều có switch giống nhau để phân loại trạng thái, điều cần xem xét có thể là đưa decision function về một module domain chung, không nhất thiết tạo subclass cho từng trạng thái.

### 7.3. Điều kiện tập trung giúp audit quyết định

Trong một số domain như quyền truy cập hoặc trạng thái thanh toán, việc tập trung decision logic có thể giúp reviewer thấy rõ toàn bộ trường hợp. Chuyển sang nhiều implementation phân tán có thể khiến audit khó hơn nếu không có contract và registry minh bạch.

## 8. Khi nên chuyển sang đa hình

Cân nhắc đa hình khi có bằng chứng:

- Mỗi variant có thuật toán hoặc workflow đáng kể khác nhau;
- Mỗi variant có dependency riêng;
- Các variant được phát triển/release độc lập;
- Thêm variant thường xuyên và central switch trở thành điểm xung đột;
- Có plugin/extension point thực sự;
- Một nhóm hành vi theo loại bị lặp trong nhiều method;
- Một class phải chứa nhiều nhánh cho cùng discriminator;
- Các variant có test và lifecycle riêng;
- Caller chỉ cần contract chung, không cần biết chi tiết implementation.

### 8.1. Nhiều switch theo cùng discriminator

Ví dụ:

~~~ts
function contentType(format: ExportFormat): string {
  switch (format) {
    case "csv": return "text/csv";
    case "json": return "application/json";
    case "xml": return "application/xml";
  }
}

function fileExtension(format: ExportFormat): string {
  switch (format) {
    case "csv": return ".csv";
    case "json": return ".json";
    case "xml": return ".xml";
  }
}

function exportRows(format: ExportFormat, rows: readonly ExportRow[]): string {
  switch (format) {
    case "csv": return exportCsv(rows);
    case "json": return exportJson(rows);
    case "xml": return exportXml(rows);
  }
}
~~~

Khi thêm format, phải tìm và sửa nhiều switch. Đây có thể là dấu hiệu **Shotgun Surgery**: một thay đổi nghiệp vụ kéo theo nhiều vị trí. Có thể nhóm behavior liên quan vào một exporter contract:

~~~ts
interface DocumentExporter {
  readonly format: ExportFormat;
  readonly contentType: string;
  readonly fileExtension: string;
  export(rows: readonly ExportRow[]): string;
}
~~~

Mỗi implementation giữ metadata và serialization cùng nhau. Tuy nhiên, chỉ chuyển ba switch thành một class lớn có nhiều method không tự động tốt hơn; cần xác định metadata có thực sự thuộc cùng exporter contract không.

### 8.2. Dependency riêng theo variant

Ví dụ PDF exporter cần font registry và template renderer; CSV exporter chỉ cần dữ liệu. Nếu một function dispatch phải nhận cả font registry, template engine, CSV config, XML schema và JSON options, dependency có thể bị trộn.

Đa hình cho phép mỗi implementation nhận dependency cần thiết:

~~~ts
class PdfExporter implements DocumentExporter {
  readonly format = "pdf";

  constructor(
    private readonly fonts: FontRegistry,
    private readonly renderer: PdfRenderer
  ) {}

  export(rows: readonly ExportRow[]): string {
    return this.renderer.render(
      buildPdfDocument(rows, this.fonts)
    );
  }
}
~~~

Ví dụ này minh họa dependency ownership; type contract thực tế có thể cần trả về bytes/stream thay vì string. Nếu PDF tạo binary output còn CSV tạo text, interface nên biểu diễn output chung phù hợp hoặc tách capability rõ ràng.

## 9. Dấu hiệu switch đang trở thành code smell

Một điều kiện tập trung đáng điều tra khi:

- Switch rất dài và có nhiều logic lồng nhau;
- Cùng discriminator xuất hiện ở nhiều class/module;
- Mỗi nhánh chứa nhiều dependency và side effect riêng;
- Thêm variant buộc sửa nhiều nơi;
- Nhiều nhánh có lifecycle và owner khác nhau;
- Các method khác nhau lặp lại cùng phân loại;
- Một branch hiếm khi được test vì setup phức tạp;
- Một loại mới phải chạm vào nhiều file mà không có contract rõ.

### 9.1. Switch statement smell không phải luật cứng

Một switch chỉ có 3 nhánh, mỗi nhánh một dòng, có thể là thiết kế tốt. Một polymorphic hierarchy có 15 subclass rỗng và một factory khổng lồ có thể khó duy trì hơn.

### 9.2. Switch lặp lại trên cùng type là tín hiệu mạnh hơn

Nếu thêm một variant phải cập nhật:

- Serializer;
- Content type;
- File extension;
- Permission;
- Audit label;
- Retry policy;

hãy xem các behavior này có cùng ownership và có thể đặt sau một contract không. Nếu một số behavior không liên quan, đừng gom tất cả chỉ vì cùng dùng discriminator.

### 9.3. Nhiều điều kiện trên nhiều thuộc tính có thể cần decision model

Ví dụ:

~~~ts
if (customerTier === "gold" &&
    region === "local" &&
    paymentMethod === "bank" &&
    orderType === "subscription") {
  // ...
}
~~~

Khi tổ hợp tăng, vấn đề có thể là rule engine, decision table, state model hoặc policy composition. Tạo một subclass cho mỗi tổ hợp sẽ dẫn đến class explosion.

## 10. Đa hình không tự động làm code đơn giản

Đa hình có chi phí:

- Nhiều file/class/interface;
- Dispatch và registration;
- Dependency injection;
- Khó thấy toàn bộ behavior tại một chỗ;
- Runtime configuration có thể sai;
- Contract phải đủ ổn định;
- Test cần xác minh từng implementation;
- Có thể cần lifecycle, versioning và plugin security.

### 10.1. Class explosion

Nếu có 4 format, 3 locale và 2 output destination, tạo class cho mọi tổ hợp có thể tạo 24 class:

~~~text
CsvVietnamLocalExporter
CsvVietnamCloudExporter
CsvEnglishLocalExporter
CsvEnglishCloudExporter
...
~~~

Thay vì subclass cho từng tổ hợp, cân nhắc composition:

- Serializer chịu trách nhiệm format;
- Translator chịu trách nhiệm locale;
- Destination chịu trách nhiệm lưu/gửi;
- Orchestrator phối hợp chúng.

Không tạo mọi tổ hợp type nếu behavior có thể ghép từ capability độc lập.

### 10.2. Inheritance có thể tạo coupling

Một base class chứa nhiều hook method có thể buộc subclass phụ thuộc vào thứ tự gọi hoặc protected state. Khi thêm hook, nhiều subclass có thể phải thay đổi.

Composition thường dễ thay thế hơn:

~~~ts
class ExportWorkflow {
  constructor(
    private readonly exporter: DocumentExporter,
    private readonly destination: ExportDestination
  ) {}

  async execute(rows: readonly ExportRow[]): Promise<void> {
    const content = this.exporter.export(rows);
    await this.destination.write(content);
  }
}
~~~

Exporter và destination có thể thay độc lập mà không tạo hierarchy cho từng tổ hợp.

### 10.3. Đừng tạo interface một implementation chỉ vì SOLID

Interface có giá trị khi tạo boundary cần thiết, có khả năng thay thế hoặc bảo vệ consumer khỏi chi tiết implementation. Nếu interface chỉ lặp lại một method duy nhất và không có nhu cầu abstraction, dùng function/module trực tiếp có thể rõ hơn.

### 10.4. Polymorphism và Liskov Substitution

Nếu dùng subtype, mọi implementation phải tôn trọng contract chung:

- Cùng precondition ở mức caller có thể đáp ứng;
- Postcondition phù hợp;
- Invariant không bị phá;
- Error semantics nhất quán;
- Side effect không gây bất ngờ;
- Resource/lifecycle được quản lý rõ.

Nếu CSV exporter trả string nhưng PDF exporter ghi file trực tiếp, chúng có thể không cùng một abstraction tốt. Hãy sửa contract để biểu diễn output capability phù hợp, hoặc tách workflow.

## 11. Phương án trung gian: map function hoặc discriminated union

Giữa một switch và hierarchy class có các lựa chọn nhẹ hơn.

### 11.1. Record ánh xạ function

~~~ts
type ExportFormat = "csv" | "json" | "xml";

type ExporterFunction = (
  rows: readonly ExportRow[]
) => string;

const exportFunctions: Record<ExportFormat, ExporterFunction> = {
  csv: exportCsv,
  json: exportJson,
  xml: exportXml,
};

export function exportDocument(
  format: ExportFormat,
  rows: readonly ExportRow[]
): string {
  return exportFunctions[format](rows);
}
~~~

Đây là dispatch qua function table. Nó giảm switch nhưng vẫn giữ tập variant đóng và type exhaustiveness. Có thể là lựa chọn đơn giản hơn class Strategy nếu mỗi behavior chỉ là function thuần.

### 11.2. Discriminated union với behavior theo dữ liệu

Nếu mỗi variant có dữ liệu khác nhau:

~~~ts
type ExportRequest =
  | { format: "csv"; rows: readonly ExportRow[]; delimiter: "," | ";" }
  | { format: "json"; rows: readonly ExportRow[]; pretty: boolean }
  | { format: "xml"; rows: readonly ExportRow[]; rootName: string };
~~~

Switch có thể làm rõ mỗi variant cần input nào và compiler hỗ trợ narrowing. Đây thường là lựa chọn tốt khi biến thể là data shape đóng và behavior ngắn.

### 11.3. Strategy object khi behavior cần state/dependency

Nếu serializer cần config, cache, template hoặc client riêng, object strategy có thể phù hợp hơn function table. Đừng chọn class trước khi biết behavior cần state hoặc lifecycle không.

## 12. Kiểm thử cho cả hai thiết kế

Không nên đánh giá switch và polymorphism chỉ qua cấu trúc. Cần kiểm tra cùng behavior và contract.

### 12.1. Test điều kiện tập trung bằng table-driven tests

~~~ts
import { describe, expect, it } from "vitest";
import { exportDocument } from "./export-document";
import { type ExportRequest } from "./export-types";

const rows = [
  {
    orderId: "ord-1",
    customerName: "An",
    totalVnd: 120_000,
  },
];

describe("exportDocument", () => {
  it.each([
    ["csv", "orderId,customerName,totalVnd"],
    ["json", '[{"orderId":"ord-1","customerName":"An","totalVnd":120000}]'],
    ["xml", "<orders>"],
  ] as const)(
    "xuất format %s",
    (format, expectedPart) => {
      const request = {
        format,
        rows,
      } as ExportRequest;

      expect(exportDocument(request)).toContain(expectedPart);
    }
  );
});
~~~

Đoạn test là minh họa; khi áp dụng nên tránh ép kiểu nếu có thể dùng fixture có type chính xác cho từng variant. Với CSV/XML, cần kiểm tra escaping, encoding và schema; chỉ kiểm tra prefix chưa đủ cho contract đầy đủ.

### 12.2. Contract test cho mọi implementation đa hình

Khi có nhiều exporter, cùng một contract suite có thể chạy trên từng implementation:

~~~ts
import { describe, expect, it } from "vitest";
import { type DocumentExporter } from "./document-exporter";

function documentExporterContract(
  name: string,
  create: () => DocumentExporter
): void {
  describe(name, () => {
    it("xử lý danh sách rỗng", () => {
      const exporter = create();
      expect(typeof exporter.export([])).toBe("string");
    });

    it("không thay đổi input", () => {
      const exporter = create();
      const rows = Object.freeze([
        Object.freeze({
          orderId: "ord-1",
          customerName: "An",
          totalVnd: 120_000,
        }),
      ]);
      const before = JSON.stringify(rows);

      exporter.export(rows);

      expect(JSON.stringify(rows)).toBe(before);
    });
  });
}

documentExporterContract("CSV", () => new CsvExporter());
documentExporterContract("JSON", () => new JsonExporter());
documentExporterContract("XML", () => new XmlExporter());
~~~

Contract chung chỉ nên chứa invariant thật sự chung. Không bắt mọi exporter phải trả cùng một format hoặc cùng content type nếu đó chính là điểm khác biệt của chúng.

### 12.3. Test registry

~~~ts
it("đăng ký đủ exporter cho các format được hỗ trợ", () => {
  expect(Object.keys(exporters).sort()).toEqual([
    "csv",
    "json",
    "xml",
  ]);
});
~~~

Với registry typed dùng Record<ExportFormat, ...>, compiler cũng giúp kiểm tra key. Test runtime vẫn hữu ích nếu registry được tạo động từ plugin/config.

### 12.4. Không test implementation detail không cần thiết

Không nên test rằng switch đi vào một dòng cụ thể hoặc factory tạo đúng class nếu consumer chỉ quan tâm output contract. Hãy test behavior công khai và interaction chỉ khi nó là contract.

### 12.5. Chưa chạy test

Các đoạn Vitest trong bài là ví dụ hướng dẫn, chưa được thực thi trên repository này. Chúng minh họa cách cấu trúc test và cần được điều chỉnh theo module, phiên bản Vitest, type config và implementation thực tế.

## 13. Chuyển từ switch sang đa hình an toàn

Không cần viết lại toàn bộ module trong một bước. Có thể chuyển dần, giữ behavior quan sát được.

### Bước 1 — Liệt kê discriminator và tất cả nơi sử dụng

Tìm mọi nơi kiểm tra cùng một loại:

- Serialization;
- Content type;
- File extension;
- Validation;
- Logging/audit;
- Permission;
- Retry/timeout.

Phân biệt behavior nào thực sự thuộc format exporter và behavior nào thuộc workflow chung.

### Bước 2 — Viết characterization tests

Ghi nhận output và side effect hiện tại cho từng variant, gồm:

- Input bình thường;
- Input rỗng;
- Ký tự đặc biệt;
- Giá trị biên;
- Invalid input;
- Error behavior.

### Bước 3 — Định nghĩa contract nhỏ

Ví dụ DocumentExporter chỉ chứa khả năng xuất dữ liệu. Không đưa database, HTTP response hoặc notification vào interface nếu exporter không sở hữu chúng.

### Bước 4 — Extract từng nhánh thành implementation

Chuyển CSV trước, chạy test, rồi JSON và XML. Giữ nguyên semantics và error behavior trong giai đoạn đầu.

### Bước 5 — Tạo registry/composition root

Đăng ký implementation một lần. Nếu dùng plugin động, validate duplicate/missing registration lúc startup.

### Bước 6 — Chuyển caller

Chuyển từng caller sang contract chung. Trong giai đoạn chuyển tiếp có thể giữ adapter để caller cũ không phải đổi cùng lúc.

### Bước 7 — Xóa switch cũ sau khi không còn caller

Code search và type checking giúp xác nhận không còn đường dispatch cũ. Không giữ hai nguồn quyết định lâu dài.

### Bước 8 — Đo lại chi phí

So sánh số nơi phải sửa khi thêm variant, độ phức tạp, dependency, test và thời gian review. Không chỉ so số dòng.

## 14. Chuyển ngược từ đa hình về điều kiện tập trung

Refactoring không phải đường một chiều. Nếu nhiều strategy trở nên gần như giống nhau, chỉ khác một giá trị nhỏ, hierarchy có thể đã quá phức tạp.

Dấu hiệu:

- Nhiều class chỉ override một hằng số;
- Base class chứa gần như toàn bộ behavior;
- Factory có nhiều nhánh chỉ để tạo class;
- Không có plugin/independent variation;
- Các strategy luôn được release cùng nhau;
- Người đọc phải mở nhiều file để hiểu một quy tắc ngắn.

Có thể chuyển về:

- Discriminated union;
- Một function với switch exhaustive;
- Function table;
- Data configuration có type.

Ví dụ:

~~~ts
type ShippingZone = "local" | "remote";

function baseShippingFee(zone: ShippingZone): number {
  switch (zone) {
    case "local": return 15_000;
    case "remote": return 45_000;
  }
}
~~~

Nếu hai strategy chỉ trả về hai hằng số và không có behavior riêng, function có thể biểu đạt ý định tốt hơn hai class.

## 15. Các bẫy thiết kế khi dùng điều kiện

### 15.1. Switch bị lặp ở nhiều nơi

Mỗi nơi tự diễn giải format, status hoặc type có thể tạo drift. Tập trung quyết định hoặc gom behavior liên quan vào contract phù hợp.

### 15.2. Default branch nuốt variant mới

~~~ts
switch (format) {
  case "csv": return exportCsv(rows);
  case "json": return exportJson(rows);
  default: return "";
}
~~~

Nếu thêm XML, code vẫn compile và âm thầm trả chuỗi rỗng. Dùng exhaustiveness hoặc error rõ ràng.

### 15.3. Điều kiện lồng nhau theo nhiều chiều

Nếu logic phụ thuộc format, role, region và tenant, số tổ hợp có thể tăng nhanh. Đừng tạo một switch lồng switch sâu. Xác định decision table, policy composition hoặc tách các trục biến thiên độc lập.

### 15.4. Dùng type string không kiểm soát

Nhận một string tùy ý và switch trên giá trị mà không parse ở boundary sẽ khiến unknown value lọt vào logic. Validate trước khi dispatch.

## 16. Các bẫy khi chuyển sang đa hình

### 16.1. Một class cho mỗi nhánh nhỏ

Nếu mỗi class chỉ chứa một return statement, abstraction có thể không đáng chi phí. Function table có thể đủ.

### 16.2. Factory vẫn là một switch lớn

~~~ts
function createExporter(format: string): DocumentExporter {
  switch (format) {
    case "csv": return new CsvExporter();
    case "json": return new JsonExporter();
    case "xml": return new XmlExporter();
    default: throw new Error("Unsupported");
  }
}
~~~

Factory có switch không tự động sai. Nó có thể là một điểm composition rõ ràng. Nếu mọi lần thêm variant chỉ cần sửa registry/factory và không còn phải sửa behavior ở nhiều nơi, mục tiêu có thể đã đạt. Không cần loại bỏ mọi switch bằng mọi giá.

### 16.3. Interface quá rộng

Một interface có nhiều method mà mỗi implementation phải cung cấp method không liên quan sẽ dẫn đến method rỗng hoặc throw. Chia capability theo contract có cohesion hoặc giữ điều kiện nếu các behavior không thực sự thay thế nhau.

### 16.4. Lộ kiểu concrete ra caller

Nếu caller thường xuyên kiểm tra instanceof CsvExporter, đa hình chưa được sử dụng đúng. Caller đang phụ thuộc lại vào implementation cụ thể. Chuyển behavior cần thiết vào contract hoặc giữ một decision point trung tâm nếu consumer thật sự cần phân biệt.

### 16.5. Base class chứa state và hook khó hiểu

Subclass phụ thuộc thứ tự gọi hook hoặc protected field có thể bị coupling chặt. Composition với strategy thường dễ hiểu hơn inheritance sâu.

### 16.6. Registry động thiếu validation

Plugin có thể đăng ký trùng key, thiếu format hoặc nạp implementation không đáng tin. Validate khi startup, giới hạn plugin được phép và báo lỗi cấu hình sớm.

### 16.7. Đa hình làm mất exhaustiveness

Một registry động cho phép plugin thêm variant nhưng compiler không biết tập đầy đủ. Đổi lại, hệ thống phải kiểm tra runtime registration, contract version và plugin compatibility.

## 17. Đánh giá bằng chỉ số và bằng chứng

Không có metric đơn lẻ quyết định switch hay đa hình tốt hơn. Hãy theo dõi các bằng chứng liên quan tới chi phí thay đổi:

| Bằng chứng | Điều cần xem | Giới hạn |
| --- | --- | --- |
| Số nơi kiểm tra cùng discriminator | Một variant mới phải sửa bao nhiêu nơi? | Một factory switch tập trung có thể hợp lý |
| Số file thay đổi khi thêm variant | Có Shotgun Surgery không? | Một feature có thể cố ý sửa nhiều layer |
| Complexity của dispatch | Điều kiện có lồng nhau hoặc trùng lặp? | Switch nhỏ có complexity thấp |
| Số implementation | Có class explosion không? | Nhiều implementation có thể phản ánh domain thực |
| Dependency theo variant | Có dependency riêng và khác nhau không? | Có thể inject vào function/module |
| Test setup | Test một variant có phải dựng nhiều collaborator không? | Integration test có thể cần nhiều dependency |
| Exhaustiveness | Compiler/runtime có phát hiện variant thiếu không? | Dynamic plugin cần runtime validation |
| Change coupling/co-change | Các variant thay đổi độc lập hay cùng nhau? | Tương quan không chứng minh ownership |
| Review/debug time | Người đọc tìm được behavior ở đâu? | Phụ thuộc kinh nghiệm và tooling |
| Runtime/operational cost | Có thêm registry, plugin, service hoặc I/O? | Không nên đoán; cần benchmark/operational evidence |

### 17.1. Một heuristic thực dụng

Hãy nghiêng về điều kiện tập trung nếu:

- Ít variant;
- Variant đóng;
- Behavior ngắn;
- Thay đổi cùng nhau;
- Không có dependency riêng;
- Exhaustiveness là lợi ích quan trọng.

Hãy nghiêng về đa hình nếu:

- Nhiều variant có behavior độc lập;
- Variant được thêm thường xuyên;
- Có dependency/lifecycle riêng;
- Nhiều method lặp cùng dispatch;
- Plugin hoặc extension là yêu cầu thật.

Nếu chỉ có một số function khác nhau và không cần state, hãy cân nhắc function table trước hierarchy class.

## 18. Tình huống thực hành

### Tình huống A — Ba format cố định, mỗi nhánh năm dòng

Ứng dụng nội bộ xuất CSV, JSON, XML; format do product owner kiểm soát và hiếm khi thay đổi.

**Gợi ý:** giữ switch exhaustive hoặc function table. Interface/class có thể thêm ceremony mà chưa có lợi ích rõ.

### Tình huống B — Mười exporter do plugin bên thứ ba cung cấp

Mỗi plugin có thư viện, config, credential và lịch phát hành riêng.

**Gợi ý:** contract đa hình và registry/plugin loader có thể phù hợp. Cần validate registration, version, security, isolation và failure handling.

### Tình huống C — Năm switch trên cùng loại payment provider

Thêm provider mới phải sửa authorize, refund, error mapping, webhook parser và retry policy ở nhiều file.

**Gợi ý:** kiểm tra Shotgun Surgery. Có thể nhóm behavior provider vào adapter/strategy contract, nhưng giữ orchestration payment chung ở application layer.

### Tình huống D — Một switch kiểm tra trạng thái order

Các trạng thái draft, submitted, confirmed, cancelled có một số transition ngắn và được domain owner quản lý cùng nhau.

**Gợi ý:** switch exhaustive có thể biểu diễn state transition rõ hơn nhiều subclass. Chỉ dùng State Pattern khi state có behavior/lifecycle đáng kể và điều kiện trở nên khó quản lý.

### Tình huống E — Mỗi strategy chỉ trả về một con số

Có hai class LocalFeeStrategy và RemoteFeeStrategy, mỗi class một method trả về constant.

**Gợi ý:** một function hoặc lookup table có thể đơn giản hơn. Không cần hierarchy nếu không có behavior độc lập.

### Tình huống F — PDF exporter cần font registry

CSV và JSON không cần font, nhưng PDF cần font registry và renderer.

**Gợi ý:** đa hình giúp mỗi implementation sở hữu dependency riêng. Contract cần biểu diễn output binary/stream phù hợp thay vì ép tất cả trả string.

### Tình huống G — Một switch dài nhưng tất cả nhánh dùng cùng dependency

Một function có 12 format, mỗi nhánh chỉ gọi một pure serializer và không có metadata/dependency riêng.

**Gợi ý:** function table có thể đủ. Không nhất thiết tạo 12 class.

### Tình huống H — Một switch ngắn nhưng lặp trong bảy method

Mỗi method tự chọn cách format, extension và content type.

**Gợi ý:** tập trung metadata/behavior theo format hoặc tạo exporter contract. Vấn đề là dispatch lặp và Shotgun Surgery, không phải độ dài một switch.

### Tình huống I — Thêm enum mới làm compiler báo lỗi

Một discriminated union được mở rộng và các switch exhaustive đều báo compile error.

**Gợi ý:** đây có thể là bảo vệ hữu ích. Không chuyển sang registry động chỉ để tránh sửa các call site cần hiểu variant mới.

### Tình huống J — Plugin đăng ký sai key

Registry động khởi động thành công nhưng request format không có exporter.

**Gợi ý:** validate registry lúc startup, kiểm tra duplicate/missing keys và cung cấp health check; không chờ request production đầu tiên mới phát hiện.

### Tình huống K — Nhiều subclass cùng kế thừa base class lớn

Base exporter chứa state, cache, template và nhiều hook. Subclass override một số method nhưng phụ thuộc thứ tự hook.

**Gợi ý:** xem xét tách capability và dùng composition. Giữ contract nhỏ; tránh inheritance sâu và protected state.

### Tình huống L — Hai loại giống nhau hôm nay nhưng roadmap tách owner

Hai exporter hiện cùng serialization nhưng sắp có schema và release cadence riêng.

**Gợi ý:** có thể giữ hai implementation riêng nếu roadmap và ownership là bằng chứng thật. Đừng hợp nhất chỉ vì code similarity hiện tại.

### Tình huống M — Switch kết hợp format và permission

Một switch vừa chọn serializer vừa kiểm tra user role.

**Gợi ý:** permission và serialization là hai trách nhiệm khác nhau. Tách authorization policy khỏi exporter; không gom mọi điều kiện thành một hierarchy.

### Tình huống N — Quy tắc thay đổi theo tenant

Mỗi tenant có policy xuất dữ liệu khác nhau và cần cấu hình runtime.

**Gợi ý:** có thể cần strategy/policy registry theo tenant hoặc cấu hình có version. Xác định fallback, isolation và audit trước khi triển khai.

## 19. Quy trình quyết định trong code review

~~~mermaid
flowchart TD
    A["Phát hiện nhiều if/switch theo một loại"] --> B["Liệt kê variant và nơi dispatch"]
    B --> C["Xác định tập variant đóng hay mở"]
    C --> D["So sánh behavior và dependency từng nhánh"]
    D --> E["Xem thay đổi có cùng owner/cùng thời điểm?"]
    E --> F{"Ít variant, đóng, behavior ngắn?"}
    F -- "Có" --> G["Giữ switch/union hoặc function table"]
    F -- "Không" --> H{"Variant có behavior/dependency độc lập?"}
    H -- "Có" --> I["Cân nhắc Strategy/đa hình"]
    H -- "Không" --> J["Tìm decision table hoặc tách trục điều kiện"]
    G --> K["Viết test exhaustiveness/behavior"]
    I --> L["Định nghĩa contract và registry"]
    J --> K
    L --> M["Contract tests cho mọi implementation"]
    K --> N["Đo change surface và review cost"]
    M --> N
~~~

### Bước 1 — Xác định discriminator

Tìm field/enum/state đang quyết định nhánh. Xác định nguồn dữ liệu và nơi validate giá trị.

### Bước 2 — Liệt kê mọi nơi dispatch

Code search các switch/if liên quan. Nhóm theo behavior thực tế: serialization, permission, retry, audit, lifecycle.

### Bước 3 — Đánh giá tập biến thể

Tập variant có đóng không? Ai có quyền thêm? Có plugin hay consumer ngoài không? Compiler có thể biết tập đầy đủ không?

### Bước 4 — So sánh behavior và dependency

Nhánh có thuật toán riêng hay chỉ khác một giá trị? Có dependency/lifecycle khác nhau không? Có nhiều method lặp cùng phân loại không?

### Bước 5 — So sánh chi phí

Ước lượng số khái niệm, file, registration, test, runtime dependency, vận hành và migration.

### Bước 6 — Chọn mức abstraction nhỏ nhất đáp ứng nhu cầu

Switch, function table, Strategy composition hoặc plugin contract. Không tạo hierarchy chỉ vì có thể.

### Bước 7 — Bảo vệ behavior và đo lại

Viết tests cho mọi variant, kiểm tra exhaustive/registry, chuyển từng bước và xem số nơi cần sửa khi thêm variant.

## 20. Checklist chọn điều kiện tập trung hay đa hình

- [ ] Đã xác định discriminator và validate dữ liệu ở boundary.
- [ ] Đã liệt kê tất cả nhánh và nơi cùng discriminator được kiểm tra.
- [ ] Đã phân biệt tập variant đóng với tập mở/plugin.
- [ ] Đã xem behavior mỗi nhánh ngắn hay có thuật toán/workflow riêng.
- [ ] Đã kiểm tra dependency và lifecycle theo từng variant.
- [ ] Đã xác định các variant có cùng owner và thay đổi cùng nhau không.
- [ ] Đã kiểm tra switch có exhaustiveness hoặc xử lý unknown value rõ ràng.
- [ ] Đã xem nhiều switch lặp có tạo Shotgun Surgery không.
- [ ] Đã cân nhắc function table trước khi tạo hierarchy class.
- [ ] Đã đánh giá chi phí interface, class, registry, factory và dependency injection.
- [ ] Đã xem đa hình có tạo class explosion hoặc inheritance coupling không.
- [ ] Đã định nghĩa contract đủ nhỏ và có semantics nhất quán.
- [ ] Đã viết test behavior cho mọi variant và contract chung khi phù hợp.
- [ ] Đã kiểm tra runtime registry/plugin registration nếu dùng dynamic extension.
- [ ] Đã chọn theo cách hệ thống thay đổi, không theo sở thích pattern.
- [ ] Đã có kế hoạch chuyển đổi nhỏ và giữ behavior trong quá trình refactor.
- [ ] Đã ghi lý do giữ switch hoặc chuyển sang đa hình.
- [ ] Đã đo lại change surface, testability và chi phí review sau thay đổi.

### Ghi nhớ

**Điều kiện tập trung và đa hình đều là công cụ hợp lệ.** Switch exhaustive thường đơn giản khi tập variant đóng, nhỏ, thay đổi cùng nhau và cần thấy toàn bộ quyết định tại một điểm. Đa hình phù hợp khi mỗi variant có behavior, dependency hoặc lifecycle riêng, được mở rộng độc lập, hoặc cùng một discriminator đang buộc nhiều nơi thay đổi. Giữa hai cách còn có function table và discriminated union; chúng thường đủ cho các behavior thuần, nhỏ. Đa hình cũng có chi phí: interface, implementation, registry, indirection và kiểm tra runtime. Hãy xác minh bằng caller, ownership, test, dependency và lịch sử thay đổi. **Chọn cấu trúc làm cho lần thay đổi tiếp theo dễ hiểu và an toàn nhất, không chọn pattern để xóa mọi câu lệnh điều kiện.**
