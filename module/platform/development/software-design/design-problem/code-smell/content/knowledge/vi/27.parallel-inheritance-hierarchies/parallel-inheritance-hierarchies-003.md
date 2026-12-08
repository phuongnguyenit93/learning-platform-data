# Phân biệt tương ứng có ý nghĩa với phụ thuộc do cách chia trách nhiệm

Một ứng dụng báo cáo có các lớp **SalesReport**, **InventoryReport**, tương ứng với **SalesReportFormatter**, **InventoryReportFormatter**, rồi lại có **SalesReportValidator**, **InventoryReportValidator**. Khi thêm **FinanceReport**, nhóm phát triển phải tạo thêm **FinanceReportFormatter** và **FinanceReportValidator**, sửa hai factory chọn lớp tương ứng và cập nhật nhiều bài test. Những class này liệu thật sự cần xuất hiện cùng nhau, hay chỉ vì các trách nhiệm đang bị chia theo cùng một tên loại?

Tình huống trên là ứng viên của **Parallel Inheritance Hierarchies (phân cấp song song)**: thay đổi ở một phân cấp thường buộc tạo hoặc sửa một phân cấp khác có những nhánh tương ứng, làm tăng coupling và chi phí bảo trì. Một số nhánh có thể chỉ lặp thuật toán chung hoặc chuyển tiếp lời gọi, trong khi những cặp khác thực sự thể hiện **hợp đồng được công bố**.

Nhưng **hai cây lớp có tên giống nhau chưa đủ chứng minh code smell**. Một hệ thống plugin có thể cố ý yêu cầu mỗi loại báo cáo đăng ký một handler được kiểm thử. Một định dạng tuân thủ pháp lý có thể cần validator hoặc exporter riêng. Vấn đề cần phân biệt là **sự tương ứng do nghĩa vụ nghiệp vụ và hợp đồng** với **sự tương ứng bị áp đặt bởi cách chia class, factory và thuật toán**.

Bài học thuộc chương **Phân cấp song song** của module Code Smell. Ta sẽ điều tra bằng ma trận thay đổi, lịch sử sửa mã, dependency graph và contract tests; sau đó chọn cách tái tổ chức qua **projection, renderer chung, composition, Strategy hoặc registry** khi phù hợp. Mục tiêu không phải xóa mọi class có hậu tố giống nhau, mà là làm cho mỗi thay đổi chỉ kéo theo những trách nhiệm có lý do thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện Parallel Inheritance Hierarchies qua **cặp subtype**, nhiều factory đồng bộ và những lớp bị buộc phải tạo cùng nhau.
2. Diễn đạt **tương ứng có ý nghĩa** khi loại–handler có hợp đồng, consumer và vòng đời độc lập.
3. Phân tích **co-change do kiến trúc** khi một loại mới buộc tạo formatter/validator dù logic của chúng trùng hoàn toàn.
4. Phân biệt trục biến thiên: dữ liệu báo cáo, kiểm tra bất biến, trình bày, định dạng tệp và nơi lưu tệp.
5. Xây dựng phương án refactoring qua **kiểu dữ liệu có phân biệt, hàm kiểm tra hợp lệ, projection và renderer**, không kéo trách nhiệm sai tầng.
6. Kiểm thử đầu ra trước–sau, lỗi ghép subtype, compatibility, định dạng và tác dụng phụ để thay đổi có cơ sở.

## 1. Khi nào là phân cấp song song?

Hãy quan sát ba nhóm lớp:

~~~text
Report                    ReportFormatter          ReportValidator
├── SalesReport            ├── SalesFormatter       ├── SalesValidator
├── InventoryReport        ├── InventoryFormatter   ├── InventoryValidator
└── FinanceReport          └── FinanceFormatter     └── FinanceValidator
~~~

Nếu developer nhận một yêu cầu “thêm FinanceReport” và câu trả lời trong team luôn là “nhớ thêm ba class và sửa ba factory”, có dấu hiệu các phân cấp đang **khóa nhau theo loại**.

Điều cần kiểm tra không phải **các tên lặp lại** mà là **vì sao các trách nhiệm phải đi cùng nhau**:

- FinanceReport có dữ liệu mới nên cần một **hợp đồng dữ liệu** riêng: có thể hợp lý.
- FinanceReport phải có chính sách trình bày riêng vì chuẩn kiểm toán: có thể hợp lý.
- FinanceReport bắt buộc có FinanceCsvFormatter mặc dù mọi formatter dùng cùng quy tắc mã hóa CSV: đáng nghi.
- FinanceReport phải có FinanceValidator chỉ để gọi lại **requireNonNegative** giống các loại khác: đáng nghi.
- FinanceReport có plugin parser riêng vì schema công khai của đối tác: có thể hợp lý.
- FinanceReport kéo thêm nhiều factory chỉ vì chúng cùng dùng **instanceof** để ghép tên class: đáng nghi.

### 1.1. Hệ quả có thể phát sinh

| Dấu hiệu | Rủi ro cần kiểm chứng | Vì sao chưa phải kết luận? |
| --- | --- | --- |
| Thêm subtype A luôn phải thêm subtype B. | Hai phân cấp có thể bị ràng buộc hình thức. | B có thể là năng lực bắt buộc của A theo hợp đồng. |
| Factory tự ghép lớp bằng tên hoặc instanceof. | Ghép sai ở runtime, registry thiếu nhánh. | Registry có thể là extension point được kiểm thử. |
| Các subclass có thuật toán giống nhau. | Duplicate Code, sửa một lỗi ở nhiều nơi. | Có thể hai chính sách chỉ tình cờ giống hôm nay. |
| Lớp B chủ yếu delegate sang cùng helper. | Middle Man hoặc wrapper không có giá trị. | Một wrapper mỏng vẫn có thể giữ public contract. |
| Thêm output format tạo nhiều lớp theo loại. | Trục loại × format bị nhân lên. | Từng tổ hợp có thể thực sự khác chuẩn. |
| Test setup cần tạo đúng cặp class. | Coupling và độ khó test tăng. | Một contract ghép cặp có nghĩa cũng cần test. |
| Nhiều commit sửa đồng thời mọi nhánh. | Co-change do phân chia trách nhiệm. | Một yêu cầu nghiệp vụ có thể cần sửa nhiều tầng chính đáng. |

**Không có ngưỡng như “hai hierarchy tương ứng là smell”.** Phải xét quyền sở hữu quy tắc, hợp đồng và lịch sử thay đổi.

### 1.2. Không nhất thiết phải có từ khóa extends

Ngay cả khi không có kế thừa class, những cặp sau vẫn có thể mang tính song song:

~~~text
ReportKind         FormatterKind       ValidatorKind
SALES              SALES               SALES
INVENTORY          INVENTORY           INVENTORY
FINANCE            FINANCE             FINANCE
~~~

Một chuỗi **switch / registry / class factory** cũng có thể tạo coupling nếu cùng phải cập nhật để thêm một loại. Ngược lại, có nhiều class kế thừa đúng hợp đồng mà không tạo áp lực thay đổi song song thì không phải ví dụ tốt của smell.

### 1.3. Sự liên quan với Inappropriate Inheritance

**Inappropriate Inheritance** hỏi: một subtype có thật sự đáp ứng hợp đồng của base không, hay chỉ kế thừa để tái sử dụng code? **Parallel Inheritance Hierarchies** hỏi: tại sao một loạt subtype ở **nhiều cây** phải được sinh và thay đổi theo cặp?

Hai vấn đề có thể đi cùng nhau, nhưng không đồng nhất. Một hierarchy có subtype hợp lệ vẫn có thể bị ghép cứng với hierarchy khác theo cách làm tăng chi phí thay đổi.

## 2. Tương ứng có ý nghĩa là gì?

Một quan hệ **ReportType → Handler** có thể là mô hình tốt khi handler thực sự là một phần của **giao thức mở rộng**.

Ví dụ một nền tảng cho đối tác tự đăng ký loại report:

- Đối tác công bố **kind** và **schema version**.
- Handler xác thực dữ liệu ngoài theo schema ấy.
- Handler chuyển dữ liệu đã hợp lệ thành một projection hoặc định dạng chuẩn đã cam kết.
- Nền tảng có thể kiểm tra **không trùng kind**, không thiếu handler.
- Mỗi plugin có test hợp đồng và vòng đời phát hành riêng.

Khi đó việc thêm report type đương nhiên cần một handler biết schema mới. Đây là **tương ứng có nghĩa vụ thực**, không phải chỉ vì tên class cùng hậu tố.

### 2.1. Tương ứng bị áp đặt bởi cách chia trách nhiệm

Ngược lại, giả sử mọi report đều xuất CSV hai cột theo cùng một chuẩn. **SalesCsvFormatter** và **InventoryCsvFormatter** đều viết lại:

~~~typescript
function escapeCsvCell(value: string): string {
  return /[",\r\n]/.test(value)
    ? '"' + value.replace(/"/g, '""') + '"'
    : value;
}
~~~

Khi thêm FinanceReport, yêu cầu thực sự chỉ cần chọn **các hàng số liệu FINANCE**; không có lý do nghiệp vụ để sao chép thuật toán **CSV escaping** vào một class mới.

Cấu trúc “mỗi report một formatter subclass” đang khiến việc xuất CSV **phụ thuộc không cần thiết vào trục loại report**.

### 2.2. Bảng hỏi phân biệt

| Câu hỏi | Một–một có ý nghĩa | Coupling do chia sai |
| --- | --- | --- |
| Handler có **bất biến hoặc thuật toán riêng** không? | Có, được tài liệu hóa và test. | Chỉ sao chép/helper hoặc forward. |
| Mỗi loại có thể dùng **một renderer chung** không? | Không, vì schema thật khác. | Có, chỉ cần truyền dữ liệu/hàng khác. |
| Consumer có phụ thuộc một **plugin contract** ổn định? | Có. | Không, factory chỉ chọn class theo tên. |
| Khi sửa CSV escaping, những class nào phải đổi? | Một owner định dạng chung. | Mỗi XxxFormatter phải đổi. |
| Nếu không tạo handler tương ứng, nghiệp vụ thiếu gì? | Không có parser/semantics cho loại mới. | Chỉ lỗi ghép cặp do factory hiện tại. |
| Cặp loại–handler có test thiếu/trùng/khác schema không? | Có contract bảo vệ. | Có thể chỉ dựa instanceof hoặc convention. |

## 3. Ví dụ trước refactoring: ba phân cấp gắn cứng

Giả định ứng dụng có hai loại báo cáo:

- **SALES**: tổng doanh thu VND và số đơn hàng.
- **INVENTORY**: mã SKU và số đơn vị tồn kho.
- Mã report và SKU là chuỗi không trắng.
- Tiền, số đơn và tồn kho là **số nguyên an toàn không âm**.
- Mỗi report khi xuất tạo **một bảng hai cột** gồm tên chỉ số và giá trị.
- Phần mã hóa bảng thành CSV theo **một hợp đồng chung**, không phụ thuộc loại report.
- Việc ghi file, HTTP response và kiểm tra quyền thuộc **application/infrastructure boundary**.

Đây là ví dụ học tập. Một doanh nghiệp có hoàn tiền âm, số thập phân hoặc nhiều loại tiền tệ sẽ cần bất biến miền khác; không được áp nguyên quy tắc số không âm cho mọi hệ thống.

### 3.1. Phân cấp dữ liệu báo cáo

~~~typescript
abstract class ReportBase {
  protected constructor(
    readonly reportId: string
  ) {}
}

class SalesReport extends ReportBase {
  constructor(
    reportId: string,
    readonly totalRevenueVnd: number,
    readonly orderCount: number
  ) {
    super(reportId);
  }
}

class InventoryReport extends ReportBase {
  constructor(
    reportId: string,
    readonly sku: string,
    readonly availableUnits: number
  ) {
    super(reportId);
  }
}
~~~

Hai loại report có dữ liệu khác nhau là điều dễ hiểu. Câu hỏi là **có nhất thiết tạo một bộ loại tương ứng cho mọi thao tác trên chúng không?**

### 3.2. Phân cấp formatter lặp chính sách CSV

~~~typescript
interface ReportFormatter {
  format(report: ReportBase): string;
}

class SalesReportFormatter implements ReportFormatter {
  format(report: ReportBase): string {
    if (!(report instanceof SalesReport)) {
      throw new Error("FORMATTER_REPORT_MISMATCH");
    }

    return (
      "Chỉ số,Giá trị\r\n" +
      "Doanh thu (VND)," + report.totalRevenueVnd + "\r\n" +
      "Số đơn," + report.orderCount
    );
  }
}

class InventoryReportFormatter implements ReportFormatter {
  format(report: ReportBase): string {
    if (!(report instanceof InventoryReport)) {
      throw new Error("FORMATTER_REPORT_MISMATCH");
    }

    return (
      "Chỉ số,Giá trị\r\n" +
      "SKU," + report.sku + "\r\n" +
      "Tồn kho," + report.availableUnits
    );
  }
}
~~~

Mỗi Formatter đang trộn **hai lý do thay đổi**:

1. Dữ liệu nào được thể hiện cho từng report?
2. Mã hóa một bảng thành CSV như thế nào?

Đoạn code cũ còn có lỗi minh họa: khi SKU chứa **dấu phẩy hoặc dấu nháy**, ô CSV không được escape, khiến cấu trúc file có thể sai. Việc sửa lỗi này nên được ghi nhận là **bug fix** nếu nó thay đổi output đối với dữ liệu mà trước đây được chấp nhận.

### 3.3. Phân cấp validator cũng ghép theo loại

~~~typescript
interface ReportValidator {
  validate(report: ReportBase): void;
}

class SalesReportValidator implements ReportValidator {
  validate(report: ReportBase): void {
    if (!(report instanceof SalesReport)) {
      throw new Error("VALIDATOR_REPORT_MISMATCH");
    }

    if (
      !Number.isSafeInteger(report.totalRevenueVnd) ||
      report.totalRevenueVnd < 0
    ) {
      throw new Error("INVALID_REVENUE");
    }

    if (
      !Number.isSafeInteger(report.orderCount) ||
      report.orderCount < 0
    ) {
      throw new Error("INVALID_ORDER_COUNT");
    }
  }
}

class InventoryReportValidator implements ReportValidator {
  validate(report: ReportBase): void {
    if (!(report instanceof InventoryReport)) {
      throw new Error("VALIDATOR_REPORT_MISMATCH");
    }

    if (
      typeof report.sku !== "string" ||
      report.sku.trim() === ""
    ) {
      throw new Error("INVALID_SKU");
    }

    if (
      !Number.isSafeInteger(report.availableUnits) ||
      report.availableUnits < 0
    ) {
      throw new Error("INVALID_AVAILABLE_UNITS");
    }
  }
}
~~~

Nếu các validator này chỉ kiểm tra **bất biến cần để tạo một report hợp lệ**, chúng có thể được đưa về factory/module miền thay vì tạo cây Validator tương ứng. Nhưng nếu một validator có **schema ngoại vi, yêu cầu tuân thủ hoặc chính sách độc lập**, nó có thể có owner riêng và không nên bị xóa máy móc.

### 3.4. Factory phải ghép cặp trong nhiều nơi

~~~typescript
function formatterFor(report: ReportBase): ReportFormatter {
  if (report instanceof SalesReport) {
    return new SalesReportFormatter();
  }

  if (report instanceof InventoryReport) {
    return new InventoryReportFormatter();
  }

  throw new Error("UNKNOWN_REPORT_KIND");
}

function validatorFor(report: ReportBase): ReportValidator {
  if (report instanceof SalesReport) {
    return new SalesReportValidator();
  }

  if (report instanceof InventoryReport) {
    return new InventoryReportValidator();
  }

  throw new Error("UNKNOWN_REPORT_KIND");
}

function exportReportBefore(report: ReportBase): string {
  validatorFor(report).validate(report);
  return formatterFor(report).format(report);
}
~~~

Hệ thống có **hai nơi phân loại report**, hai nhóm kiểm tra **instanceof** riêng và hai cây class phải cùng phát triển. Nếu formatterFor trả nhầm InventoryReportFormatter cho SalesReport, runtime ném **FORMATTER_REPORT_MISMATCH** mặc dù report có dữ liệu hợp lệ.

### 3.5. Sơ đồ phụ thuộc và nơi có rủi ro

~~~mermaid
flowchart TD
  SR["SalesReport"] -. "ghép theo tên" .-> SF["SalesReportFormatter"]
  SR -. "ghép theo tên" .-> SV["SalesReportValidator"]
  IR["InventoryReport"] -. "ghép theo tên" .-> IF["InventoryReportFormatter"]
  IR -. "ghép theo tên" .-> IV["InventoryReportValidator"]
  FF["formatterFor"] --> SF
  FF --> IF
  VF["validatorFor"] --> SV
  VF --> IV
~~~

Lỗi không nằm ở hình sơ đồ đẹp hay xấu. Rủi ro được kiểm chứng qua **mismatch runtime**, **điểm phải sửa khi thêm loại mới**, **logic CSV nhân bản** và **sự thiếu ranh giới giữa invariant và format**.

## 4. Dùng ma trận thay đổi để xác định trách nhiệm thực

Một thay đổi có thể đòi sửa nhiều tầng hợp lệ. Ví dụ báo cáo thuế mới có schema, quyền truy cập và chữ ký số; đó là nhiều nghĩa vụ thật. Do vậy cần tách **các thay đổi cùng yêu cầu** khỏi **thay đổi bị buộc bởi kiến trúc**.

| Thay đổi giả định | Thành phần có lý do thay đổi | Thành phần không nên tự động thay |
| --- | --- | --- |
| Thêm report FINANCE. | Kiểu dữ liệu, validation và phép chiếu số liệu FINANCE. | Thuật toán CSV escape dùng chung. |
| Sửa CSV quoting. | Renderer CSV và test định dạng. | Bất biến doanh thu, tồn kho và entity. |
| Thêm JSON export. | Renderer JSON hoặc adapter output. | Formatter mới cho từng report nếu bảng chung đủ. |
| Đổi cách tính revenue. | Owner của quy tắc SALES. | InventoryValidator và CSV serializer. |
| Thêm locale cho tiêu đề. | Presenter/i18n policy. | Storage gateway và đối tượng miền. |
| Đổi nơi lưu export. | Application/infrastructure adapter. | Các subtype report. |
| Một schema tuân thủ có chữ ký riêng. | Handler/adapter chuyên biệt đã xác nhận. | Những format unrelated. |

Hãy thử so **ba kịch bản**: thêm loại report, thêm format, sửa một chính sách chung. Một cấu trúc tốt thường cho phép xác định **rõ owner của từng thay đổi**, không buộc mọi file chỉ vì có cùng hậu tố.

## 5. Đừng chuyển toàn bộ logic vào base class để xóa sự song song

Một cách sửa quá tay là đặt mọi thứ lên **ReportBase**: validation, report table, renderCsv, renderJson, ghi file, phân quyền và gọi API. Các class song song có thể biến mất, nhưng ReportBase trở thành **Large Class** với quá nhiều lý do thay đổi.

Các trách nhiệm trong ví dụ nên được tách:

- **Domain/factory:** bất biến và dữ liệu hợp lệ.
- **Projection/presenter:** chọn các hàng/cột có nghĩa.
- **Renderer:** mã hóa dữ liệu sang CSV/JSON.
- **Application service:** điều phối một yêu cầu xuất.
- **Infrastructure adapter:** lưu file hoặc trả HTTP.
- **Policy riêng:** quyền truy cập, công bố hoặc tuân thủ khi có hợp đồng.

Không có yêu cầu phải dùng class cho từng trách nhiệm. Một hàm thuần có tên có thể phù hợp hơn một cây inheritance chỉ để chứa các helper.
## 6. Biểu diễn dữ liệu hợp lệ mà không cần Validator hierarchy

Đầu tiên, ta diễn đạt hai loại báo cáo bằng các kiểu dữ liệu có phân biệt, cùng factory xác thực invariant.

~~~typescript
type SalesReportData = Readonly<{
  kind: "SALES";
  reportId: string;
  totalRevenueVnd: number;
  orderCount: number;
}>;

type InventoryReportData = Readonly<{
  kind: "INVENTORY";
  reportId: string;
  sku: string;
  availableUnits: number;
}>;

type ReportData = SalesReportData | InventoryReportData;
~~~

Ưu điểm:

- Không có object report với mọi trường của SALES và INVENTORY đều optional.
- **kind** thể hiện lựa chọn loại có tên.
- TypeScript có thể **thu hẹp kiểu** khi xử lý một nhánh.
- Một hàm chỉ nhận SalesReportData không cần cast sang SalesReport.
- Các điều kiện để tạo một report hợp lệ có thể được đặt cùng owner của dữ liệu.

Discriminated union là một **lựa chọn minh họa**, không phải phương án bắt buộc. Nếu có plugin bên ngoài được đăng ký động, TypeScript union cố định ở compile time có thể không phù hợp.

### 6.1. Những guard dùng chung vì có cùng ngữ nghĩa

~~~typescript
function requireNonBlank(
  value: unknown,
  code: string
): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(code);
  }

  return value;
}

function requireNonNegativeSafeInteger(
  value: unknown,
  code: string
): number {
  if (!Number.isSafeInteger(value)) {
    throw new RangeError(code);
  }

  const number = value as number;

  if (number < 0) {
    throw new RangeError(code);
  }

  return number;
}
~~~

Những guard này tập trung **quy tắc kiểm tra kỹ thuật giống nhau**; không tập trung mọi chính sách nghiệp vụ chỉ vì các policy cũng có phép so sánh số.

Nếu doanh thu cho phép âm để phản ánh hoàn tiền nhưng tồn kho không cho phép âm, chúng **không còn cùng bất biến** dù cả hai đều là number. Khi đó phải dùng validation riêng phù hợp.

### 6.2. Factory cho SALES

~~~typescript
function createSalesReport(
  reportId: string,
  totalRevenueVnd: number,
  orderCount: number
): SalesReportData {
  return Object.freeze({
    kind: "SALES" as const,
    reportId: requireNonBlank(
      reportId,
      "INVALID_REPORT_ID"
    ),
    totalRevenueVnd: requireNonNegativeSafeInteger(
      totalRevenueVnd,
      "INVALID_REVENUE"
    ),
    orderCount: requireNonNegativeSafeInteger(
      orderCount,
      "INVALID_ORDER_COUNT"
    )
  });
}
~~~

### 6.3. Factory cho INVENTORY

~~~typescript
function createInventoryReport(
  reportId: string,
  sku: string,
  availableUnits: number
): InventoryReportData {
  return Object.freeze({
    kind: "INVENTORY" as const,
    reportId: requireNonBlank(
      reportId,
      "INVALID_REPORT_ID"
    ),
    sku: requireNonBlank(sku, "INVALID_SKU"),
    availableUnits: requireNonNegativeSafeInteger(
      availableUnits,
      "INVALID_AVAILABLE_UNITS"
    )
  });
}
~~~

Các factory cho phép từ chối dữ liệu không hợp lệ **ngay tại điểm tạo snapshot hợp lệ**. Ta không phải tạo một SalesValidator subclass chỉ để được gọi sau khi report đã tồn tại.

**Lưu ý quan trọng:** nếu sản phẩm cho phép **draft report chưa hoàn chỉnh** rồi kiểm tra khi publish, chuyển toàn bộ validation về constructor có thể làm hỏng vòng đời. Khi đó có thể phân biệt **DraftReport/ReadyReport** hoặc giữ một policy publish đúng trách nhiệm. Refactoring cấu trúc không được âm thầm đổi thời điểm lỗi.

### 6.4. TypeScript và runtime không đồng nhất

- **Readonly** cấm một số thao tác gán ở thời điểm typecheck, không phải tường bảo vệ tuyệt đối ở runtime.
- **Object.freeze** ở ví dụ chỉ bảo vệ object phẳng có các giá trị nguyên thủy; không tự deep-freeze nested object hoặc array.
- Một JSON chứa **kind: "SALES"** và giá trị string cho revenue vẫn có thể bị ép **as ReportData**, không biến nó thành hợp lệ.
- Biên HTTP/DB/plugin cần một **parser của dữ liệu kiểu unknown**, kiểm tra kind và các trường bắt buộc trước khi gọi factory.
- Factory không tự xác nhận report được phép công bố hay người dùng có quyền xuất.

## 7. Tách projection của từng loại ra khỏi thuật toán CSV

Bước tiếp theo: phân biệt **chọn dữ liệu trình bày** với **mã hóa bảng dữ liệu ra tệp**.

Một loại báo cáo cần quyết định hàng nào nên có, nhưng mỗi loại không nhất thiết cần tự thực hiện dấu phẩy, dấu nháy và ngắt dòng.

### 7.1. Hợp đồng bảng chung

~~~typescript
type ReportTable = Readonly<{
  columns: ReadonlyArray<string>;
  rows: ReadonlyArray<ReadonlyArray<string>>;
}>;
~~~

**ReportTable** là một **projection ở tầng presentation/export**, không phải entity báo cáo. Nó mô tả các cột và hàng, độc lập cách lưu file.

Không có yêu cầu mọi loại báo cáo đều phải quy về ReportTable. Nếu FINANCE có một schema XML nhiều tầng, chữ ký số hoặc định dạng không biểu diễn bằng bảng, giữ **một projection riêng đúng hợp đồng** có thể hợp lý hơn.

### 7.2. Một nơi quyết định các hàng của từng loại

~~~typescript
function assertNever(value: never): never {
  throw new Error("UNKNOWN_REPORT_KIND: " + String(value));
}

function toReportTable(report: ReportData): ReportTable {
  switch (report.kind) {
    case "SALES":
      return {
        columns: ["Chỉ số", "Giá trị"],
        rows: [
          ["Doanh thu (VND)", String(report.totalRevenueVnd)],
          ["Số đơn", String(report.orderCount)]
        ]
      };

    case "INVENTORY":
      return {
        columns: ["Chỉ số", "Giá trị"],
        rows: [
          ["SKU", report.sku],
          ["Tồn kho", String(report.availableUnits)]
        ]
      };

    default:
      return assertNever(report);
  }
}
~~~

**toReportTable** vẫn có switch vì nội dung SALES khác INVENTORY. Đây là một phép phân loại **có trách nhiệm rõ**; không cần loại bỏ mọi switch để tránh code smell.

Khi thêm FINANCE vào union, nếu không cập nhật switch, TypeScript có thể báo lỗi tại **assertNever** với điều kiện typecheck được chạy đúng. Nhưng TypeScript không phát hiện những bản ghi JSON sai schema nếu chúng đã bị ép kiểu; ranh giới runtime vẫn cần kiểm tra.

### 7.3. Renderer CSV dùng chung

~~~typescript
function escapeCsvCell(value: string): string {
  if (/[",\r\n]/.test(value)) {
    return '"' + value.replace(/"/g, '""') + '"';
  }

  return value;
}

function renderCsv(table: ReportTable): string {
  const allRows: ReadonlyArray<ReadonlyArray<string>> = [
    table.columns,
    ...table.rows
  ];

  return allRows
    .map(row => row.map(escapeCsvCell).join(","))
    .join("\r\n");
}

function exportReport(report: ReportData): string {
  return renderCsv(toReportTable(report));
}
~~~

Renderer biết **cách mã hóa CSV**, không biết SALES hoặc INVENTORY. Khi chuẩn escape thay đổi, có **một owner để sửa** thay vì một thuật toán lặp ở nhiều formatter subclass.

~~~typescript
const sales = createSalesReport(
  "R-SALES-1",
  300_000,
  4
);

const inventory = createInventoryReport(
  "R-INV-1",
  'SKU,"42"',
  7
);

console.log(exportReport(sales));
console.log(exportReport(inventory));
~~~

Ví dụ nội dung xuất inventory:

~~~csv
Chỉ số,Giá trị
SKU,"SKU,""42"""
Tồn kho,7
~~~

Giá trị SKU có dấu phẩy và dấu nháy được escape đúng **theo cấu trúc CSV**. Trong chuỗi runtime của renderer, các hàng ngăn bằng **CRLF**; khối ví dụ hiển thị xuống dòng thông thường để dễ đọc.

**Cảnh báo về dữ liệu không tin cậy:** CSV escape dấu phẩy/nháy chưa ngăn công cụ bảng tính diễn giải giá trị bắt đầu bằng công thức như **=**, **+**, **-**, **@**. Nếu dữ liệu người dùng có thể đi vào spreadsheet, cần chính sách chống **formula injection** theo yêu cầu xuất file, không coi renderer ở đây là giải pháp bảo mật đầy đủ.

### 7.4. Invariant của ReportTable

Renderer ở ví dụ giả định **ReportTable đã được tạo trong ứng dụng** và có số cột/hàng hợp lệ. Nếu ReportTable có thể nhận từ nguồn ngoài, cần kiểm tra số cột mỗi hàng, kiểu giá trị, độ dài nội dung và resource limit theo hợp đồng.

Những điều kiện đó thuộc **renderer boundary**, không phải lý do bắt buộc tạo **SalesCsvFormatter** và **InventoryCsvFormatter**.

## 8. Sơ đồ kiến trúc sau khi tách trách nhiệm

~~~mermaid
flowchart TD
  SALES["SalesReportData"] --> PROJ["Report → ReportTable"]
  INV["InventoryReportData"] --> PROJ
  PROJ --> TABLE["ReportTable"]
  TABLE --> CSV["CSV Renderer"]
  TABLE --> JSON["JSON Renderer nếu cần"]
  CSV --> APP["Export Use Case"]
  JSON --> APP
  APP --> STORAGE["Storage / HTTP Adapter"]
~~~

Sơ đồ này tách những trục:

- **Loại dữ liệu và invariant:** SALES và INVENTORY.
- **Nội dung hiển thị:** chọn hàng/cột từ report.
- **Format file:** CSV hoặc JSON nếu hợp đồng chung đủ sức biểu diễn.
- **Tác dụng phụ:** ghi tệp, tải xuống, lưu storage.

**Có thay đổi vẫn cần lan đến nhiều phần chính đáng.** Thêm báo cáo mới có dữ liệu mới cần bổ sung kiểu, validation và projection. Mục tiêu là không bắt việc đó kéo theo **một phiên bản CSV renderer giống hệt** chỉ vì hệ thống được chia thành cây lớp theo hậu tố.

## 9. Khi có plugin thật: tương ứng một–một là hợp đồng

Một hệ thống có thể chấp nhận report type từ **đối tác ngoài** ở runtime. Những type ấy không có sẵn trong union khi build application, do đó cần một cơ chế đăng ký handler.

Một hợp đồng minh họa:

~~~typescript
interface ReportPlugin {
  readonly kind: string;

  // Plugin phải xác thực raw trước khi tạo projection.
  projectFromUnknown(raw: unknown): ReportTable;
}
~~~

Dù một plugin có parser riêng, nó vẫn có thể trả ReportTable để dùng lại CSV renderer. Đó là **sự kết hợp giữa correspondence có nghĩa và thuật toán dùng chung**.

### 9.1. Registry với lỗi rõ

~~~typescript
class ReportPluginRegistry {
  private readonly plugins = new Map<string, ReportPlugin>();

  register(plugin: ReportPlugin): void {
    const kind = requireNonBlank(
      plugin.kind,
      "INVALID_PLUGIN_KIND"
    );

    if (this.plugins.has(kind)) {
      throw new Error("DUPLICATE_REPORT_PLUGIN");
    }

    this.plugins.set(kind, plugin);
  }

  project(kind: string, raw: unknown): ReportTable {
    const plugin = this.plugins.get(kind);

    if (plugin === undefined) {
      throw new Error("UNKNOWN_REPORT_PLUGIN");
    }

    return plugin.projectFromUnknown(raw);
  }
}
~~~

**kind → plugin** ở đây là một hợp đồng có thể kiểm thử: không có key trùng, thiếu handler báo rõ, dữ liệu được parser trong plugin xác thực theo schema của nó.

Một hệ thống production cần kiểm tra thêm **phiên bản plugin, nguồn tin cậy, giới hạn tài nguyên, quyền truy cập, registration lifecycle** và hợp đồng output. TypeScript không thể bảo đảm plugin động luôn tuân thủ nghĩa vụ runtime.

### 9.2. Vì sao không nên xóa cơ chế này chỉ vì song song tên?

Mỗi plugin:

- Có thể được phát triển/phát hành độc lập.
- Thực hiện một parser/mapper cho **hợp đồng dữ liệu riêng**.
- Có contract tests cho schema và output.
- Có consumer hoặc nguồn dữ liệu thực.
- Được registry kiểm tra binding một–một có nghĩa.

Thêm **PartnerYReport** thực sự cần một handler biết schema PartnerY. Đây không chỉ là class được sinh ra để làm hài lòng factory theo tên.

### 9.3. Tương ứng hợp lệ có thể lại mọc ra smell mới

Giả sử mỗi plugin được buộc tạo **PartnerYFormatter, PartnerYValidator, PartnerYExporter, PartnerYLogger**, tất cả chỉ forward và không có policy riêng. Dù **Report → Handler** là hợp đồng hợp lệ, những cây bổ sung có thể là **Parallel Inheritance Hierarchies bất lợi**.

Không dùng nhãn “plugin architecture” để miễn mọi bước chẩn đoán.

### 9.4. Đừng dùng registry động cho hai loại cố định chỉ vì OCP

Registry mang thêm runtime state, thứ tự đăng ký, lỗi missing/duplicate và test cấu hình. Với danh sách loại báo cáo nhỏ, đóng kín, **union + switch exhaustive** có thể đơn giản hơn. Chọn theo nhu cầu mở rộng thực, không vì pattern nghe hiện đại.

## 10. Hai trục thay đổi: loại báo cáo và định dạng

Giả sử có ba loại **SALES, INVENTORY, FINANCE** và hai format **CSV, JSON**. Một thiết kế mọi cặp là một subclass tạo ra:

~~~text
SalesCsvExporter          SalesJsonExporter
InventoryCsvExporter      InventoryJsonExporter
FinanceCsvExporter        FinanceJsonExporter
~~~

Nếu hai trục độc lập, có tối đa:

\[
3 \times 2 = 6
\]

tổ hợp. Nếu một projection chung phù hợp cho mỗi loại, có thể có **ba phép chiếu dữ liệu** cùng **hai renderer**; điểm có giá trị là **thêm một format không bắt phải thêm exporter cho từng loại report**.

### 10.1. Khi hai trục không độc lập

Nếu FINANCE có chữ ký số, định dạng XML chính thức và retention đặc biệt, có thể không được phép xuất dưới dạng CSV thông thường. Đừng ép mọi report vào một projection chung chỉ để giảm class.

Một **capability matrix** hoặc policy có thể nêu rõ những tổ hợp được phép, thay vì để caller tùy ý chọn bất kỳ renderer nào.

### 10.2. Khi có nhiều trục hơn

Thêm hai lựa chọn storage backend vào mô hình gồm ba loại và hai format tạo tối đa:

\[
3 \times 2 \times 2 = 12
\]

tổ hợp lý thuyết. Đây không có nghĩa cần 12 class hoặc 12 integration tests giống nhau. Phân tích phần nào là **trục độc lập**, phần nào là **quy tắc tương tác**, rồi kiểm thử tương ứng.

### 10.3. Composition không phải phép đếm class

Có thể chọn ReportProjector, FileRenderer và StorageAdapter bằng composition. Nhưng nếu một hàm thuần CSV đủ dùng, không nhất thiết thêm một **CsvRendererFactory**, một **RegistryOfRenderers** và nhiều wrapper.

Một thiết kế tốt có thể nhiều class hơn một thiết kế xấu nhưng **phụ thuộc đúng trách nhiệm hơn**. Đừng đánh giá bằng số file đơn thuần.
## 11. Visitor, Strategy hay switch: chọn theo trục biến thiên

Nhiều tài liệu khuyến nghị dùng **Visitor** để xử lý các loại dữ liệu khác nhau mà tránh nhiều phép **instanceof**. Visitor có thể đúng khi **số loại dữ liệu ổn định**, nhưng **số phép toán mới thường tăng**.

Ví dụ:

~~~text
SalesReport.accept(visitor)
InventoryReport.accept(visitor)

CsvVisitor.visitSales(...)
CsvVisitor.visitInventory(...)
JsonVisitor.visitSales(...)
JsonVisitor.visitInventory(...)
~~~

Nếu thêm FinanceReport, interface Visitor và mọi visitor hiện có thường phải hỗ trợ FinanceReport. Đó là một trade-off: **dễ thêm phép toán mới**, nhưng có thể **khó thêm biến thể dữ liệu mới**.

Không nên xem Visitor là cách tự động xóa Parallel Inheritance Hierarchies. Nếu loại report mới được thêm thường xuyên, một bộ visitor lớn có thể **làm co-change nặng hơn**.

### 11.1. So sánh theo điểm mở rộng

| Lựa chọn | Khi thêm loại report | Khi thêm operation/format |
| --- | --- | --- |
| **Union + switch theo kind** | Bổ sung union và những switch có nghĩa; compiler hỗ trợ kiểm tra thiếu nhánh. | Viết hàm mới cho operation, có switch nếu cần. |
| **Visitor** | Có thể phải cập nhật visitor contract và mọi visitor. | Thêm visitor khi tập loại ổn định. |
| **Registry plugin** | Đăng ký handler mới với runtime contract. | Có thể cần mở plugin interface hoặc bổ sung capability riêng. |
| **Projection + renderer** | Thêm projection cho dữ liệu khác nếu cần. | Thêm renderer nếu hợp đồng projection chung đáp ứng được. |
| **Lớp cho mọi cặp loại–format** | Thêm một lớp cho mỗi format. | Thêm một lớp cho mỗi loại. |

Không có một phương án phù hợp cho mọi project. Hãy xem **trục nào biến động nhiều nhất**, hợp đồng đã công bố và mức độc lập giữa các thành phần.

### 11.2. Strategy có ích khi hành vi thật sự khác nhau

Một **ReportProjectionStrategy** có thể hợp lý nếu mỗi loại có thuật toán trình bày lớn, cần dependency khác hoặc được phát triển bởi team độc lập. Nhưng tạo hai class chỉ để trả một array hai dòng, trong khi dùng chung validation và renderer, có thể là **Premature Generalization**.

Đặt câu hỏi: **“Strategy đang che một biến thể hành vi thật, hay chỉ thay một switch nhỏ bằng một bộ registry khó theo dõi?”**

### 11.3. Exhaustiveness là lợi ích, không phải một hạn chế

Trong **toReportTable**, một switch ngắn có tên rõ giúp thay đổi loại được nhận diện. Nếu thêm kind mới vào union mà quên projection, **assertNever** có thể làm typecheck báo lỗi.

Trong registry plugin động, compiler không biết hết loại, nên cần **test đăng ký và lỗi runtime**. Không tuyên bố runtime plugin luôn an toàn hơn switch chỉ vì tuân theo Open/Closed Principle.

## 12. Ma trận kiểm thử của ví dụ

Kiểm thử phải xác nhận **hành vi theo đặc tả**, không chỉ rằng class mới đã được khởi tạo.

| Ca | Input | Expected | Bảo vệ |
| --- | --- | --- | --- |
| SALES hợp lệ | revenue 300.000, 4 orders | Có hàng doanh thu và số đơn đúng | Projection dữ liệu SALES |
| INVENTORY hợp lệ | SKU-1, 7 units | Có hàng SKU và tồn kho đúng | Projection INVENTORY |
| SALES với revenue âm | -1 | INVALID_REVENUE | Bất biến miền |
| SALES với orderCount phân số | 1.5 | INVALID_ORDER_COUNT | Số nguyên an toàn |
| INVENTORY với SKU trắng | " " | INVALID_SKU | ID bắt buộc |
| INVENTORY với units âm | -1 | INVALID_AVAILABLE_UNITS | Bất biến số tồn kho |
| SKU có dấu phẩy và nháy | SKU,"42" | Một ô CSV hợp lệ có escaping | CSV renderer |
| Ô có CR/LF | Chuỗi nhiều dòng | Trích dẫn đúng dấu nháy | CSV renderer |
| Plugin kind không biết | FINANCE chưa đăng ký | UNKNOWN_REPORT_PLUGIN | Missing registry entry |
| Plugin kind trùng | SALES đăng ký hai lần | DUPLICATE_REPORT_PLUGIN | Không overwrite ngầm |
| Dữ liệu ngoài sai schema | revenue là string | Parser từ chối | Runtime boundary |

**Expected phải do đặc tả xác định**; không nên xây expected bằng cách gọi lại implementation đang kiểm thử.

### 12.1. Test factory và projection

~~~typescript
describe("report data contracts", () => {
  it("projects a sales report", () => {
    const report = createSalesReport(
      "R-SALES-1",
      300_000,
      4
    );

    expect(toReportTable(report)).toEqual({
      columns: ["Chỉ số", "Giá trị"],
      rows: [
        ["Doanh thu (VND)", "300000"],
        ["Số đơn", "4"]
      ]
    });
  });

  it("projects an inventory report", () => {
    const report = createInventoryReport(
      "R-INV-1",
      "SKU-1",
      7
    );

    expect(toReportTable(report)).toEqual({
      columns: ["Chỉ số", "Giá trị"],
      rows: [
        ["SKU", "SKU-1"],
        ["Tồn kho", "7"]
      ]
    });
  });

  it("rejects an invalid revenue", () => {
    expect(() => createSalesReport(
      "R-SALES-2",
      -1,
      4
    )).toThrow("INVALID_REVENUE");
  });

  it("rejects a blank SKU", () => {
    expect(() => createInventoryReport(
      "R-INV-2",
      " ",
      7
    )).toThrow("INVALID_SKU");
  });
});
~~~

Cú pháp theo Jest/Vitest. Một bộ test thêm cần kiểm tra **NaN, Infinity, số không nguyên, giá trị vượt Number.MAX_SAFE_INTEGER**, reportId rỗng và số âm theo những hợp đồng được xác nhận.

### 12.2. Test CSV độc lập loại report

~~~typescript
describe("CSV renderer contract", () => {
  it("preserves columns and row order", () => {
    const table: ReportTable = {
      columns: ["Chỉ số", "Giá trị"],
      rows: [
        ["Doanh thu (VND)", "300000"],
        ["Số đơn", "4"]
      ]
    };

    expect(renderCsv(table)).toBe(
      "Chỉ số,Giá trị\r\n" +
      "Doanh thu (VND),300000\r\n" +
      "Số đơn,4"
    );
  });

  it("escapes delimiter, quotes and newlines", () => {
    const table: ReportTable = {
      columns: ["Field", "Value"],
      rows: [
        ["SKU", 'SKU,"42"'],
        ["Note", "Dòng 1\nDòng 2"]
      ]
    };

    expect(renderCsv(table)).toBe(
      "Field,Value\r\n" +
      'SKU,"SKU,""42"""\r\n' +
      'Note,"Dòng 1\nDòng 2"'
    );
  });
});
~~~

**Renderer không cần biết SalesReport hay InventoryReport**. Khi thêm loại mới, test CSV vẫn đúng nếu hợp đồng bảng không đổi. Đây là bằng chứng về một **trục biến thiên được tách**.

### 12.3. Test pipeline đầy đủ ở mức hàm

~~~typescript
it("exports both report kinds through one renderer", () => {
  const sales = createSalesReport("S-1", 300_000, 4);
  const inventory = createInventoryReport(
    "I-1",
    "SKU-1",
    7
  );

  expect(exportReport(sales)).toContain(
    "Doanh thu (VND),300000"
  );

  expect(exportReport(inventory)).toContain(
    "Tồn kho,7"
  );
});
~~~

Đây là **smoke test** pipeline. Nó không thay thế test exact output, escaping và các trạng thái lỗi. Tương tự, test “factory trả đúng class” chưa đủ xác minh report được trình bày đúng nghĩa vụ.

## 13. Test trước–sau và thay đổi hành vi có chủ đích

Đối với refactoring giữ hành vi, ta cần so những **trường hợp hợp lệ mà hai hệ thống cùng hỗ trợ**.

Ví dụ:

~~~typescript
it("preserves known sales output", () => {
  const legacy = new SalesReport(
    "S-1",
    300_000,
    4
  );

  const modern = createSalesReport(
    "S-1",
    300_000,
    4
  );

  expect(exportReport(modern)).toBe(
    exportReportBefore(legacy)
  );
});
~~~

Test này có ý nghĩa cho input không chứa ký tự CSV đặc biệt. Nó không chứng minh mọi input đều tương đương.

### 13.1. Không che lỗi cũ bằng “refactoring” chung chung

Trong bản cũ, một SKU chứa dấu phẩy hoặc nháy có thể tạo CSV sai. Renderer mới escape đúng. Đây có thể là **sửa bug**. Nếu so byte-for-byte toàn bộ output trước–sau, test đó sẽ thất bại trên trường hợp đặc biệt.

Cần tách:

- **Refactoring cấu trúc:** giữ output của những input thuộc hợp đồng đã đúng.
- **Bug fix CSV:** bổ sung test ký tự đặc biệt và kết quả đúng mới.
- **Thay đổi chính sách:** nếu thêm escaping chống công thức bảng tính, phải mô tả ảnh hưởng tới dữ liệu.
- **Thay đổi thời điểm validation:** nếu factory từ chối sai từ lúc tạo thay vì lúc xuất, cần đồng thuận về contract.

Việc gom tất cả vào một commit mà không ghi rõ có thể che breaking change.

### 13.2. Có nên giữ test của formatter cũ?

Trong giai đoạn migration, test characterization của các formatter cũ giúp đối chiếu. Sau khi caller đã chuyển, chỉ giữ các test còn bảo vệ **hợp đồng công khai** hoặc hành vi quan trọng; không cần duy trì hàng chục test chỉ xác nhận một wrapper gọi helper giống nhau.

## 14. Test registry khi correspondence là hợp đồng thật

Khi chọn plugin architecture, các lỗi ghép cặp runtime là trách nhiệm của registry và plugin contract.

~~~typescript
describe("ReportPluginRegistry", () => {
  const samplePlugin: ReportPlugin = {
    kind: "SALES",
    projectFromUnknown: raw => {
      if (typeof raw !== "object" || raw === null) {
        throw new Error("INVALID_PLUGIN_INPUT");
      }

      return {
        columns: ["Key", "Value"],
        rows: [["Kind", "SALES"]]
      };
    }
  };

  it("rejects duplicate kinds", () => {
    const registry = new ReportPluginRegistry();

    registry.register(samplePlugin);

    expect(() => registry.register(samplePlugin))
      .toThrow("DUPLICATE_REPORT_PLUGIN");
  });

  it("rejects an unknown kind", () => {
    const registry = new ReportPluginRegistry();

    expect(() => registry.project("UNKNOWN", {}))
      .toThrow("UNKNOWN_REPORT_PLUGIN");
  });

  it("uses the registered handler", () => {
    const registry = new ReportPluginRegistry();
    registry.register(samplePlugin);

    expect(registry.project("SALES", {})).toEqual({
      columns: ["Key", "Value"],
      rows: [["Kind", "SALES"]]
    });
  });
});
~~~

**Lưu ý về ví dụ:** samplePlugin chỉ minh họa kiểm tra loại object; nó **chưa xác thực schema báo cáo SALES đầy đủ**. Một plugin production phải kiểm tra mọi trường bắt buộc trước khi tạo projection. Không nên dùng đoạn test đơn giản này để tuyên bố dữ liệu plugin an toàn.

### 14.1. Contract tests cho mọi plugin

Một nền tảng plugin có thể cung cấp bộ test chung:

- **kind** hợp lệ và không trùng.
- Dữ liệu phù hợp schema được nhận.
- Dữ liệu sai schema bị từ chối với lỗi có ý nghĩa.
- Projection đáp ứng contract chung hoặc schema riêng đã cam kết.
- Không ghi dữ liệu nhạy cảm vào error/log.
- Không giả vờ báo thành công khi có lỗi I/O.
- Có cách version/migration nếu plugin được bên ngoài sử dụng.

Nếu tồn tại một registry có key đúng nhưng handler bỏ qua validation và trả dữ liệu sai, correspondence chỉ là **quy ước cấu hình**, chưa phải hợp đồng an toàn.

## 15. Tìm dependency do cách chia trách nhiệm ở một codebase thật

Một bài review tốt không chỉ nhìn sơ đồ UML. Có thể dùng những nguồn bằng chứng sau trong phạm vi code được phép kiểm tra.

### 15.1. Lịch sử thay đổi

Tìm các commit thêm **SalesReport** cùng **SalesFormatter**, **SalesValidator** và các case trong factory. Đọc **nội dung diff**, không chỉ đếm file thay.

Ví dụ:

- Nếu mỗi lần sửa escaping đều copy cùng diff vào bốn formatter, có dấu hiệu **một chính sách chung bị phân tán**.
- Nếu mỗi lần sửa tax reporting chỉ chạm FinancePolicy, không cần đụng Sales/Inventory, có thể phân cấp đang **cách ly khác biệt hợp lệ**.
- Nếu thêm một loại mới luôn chạm hai factory chỉ để thêm một dòng **instanceof**, đó là tác động do cấu trúc.
- Nếu thêm plugin mới cần schema parser và kiểm thử tương thích riêng, việc co-change có thể là nghĩa vụ hợp đồng.

Không đọc tất cả repository ngoài phạm vi được giao. Các câu hỏi này là phương pháp khi người học thực hiện code review trong một dự án đã được cấp quyền.

### 15.2. Điểm tạo instance và type cast

Quan sát:

- New XxxFormatter có phải luôn được tạo kèm XxxReport?
- Factory chọn class bằng name convention hay một registry được validation?
- Có đường nào tạo report và handler không khớp không?
- Có **as**, **any**, **instanceof** để chữa tình trạng kiểu bị ghép sai không?
- Một subtype có thể được xử lý bằng nhiều handler hợp lệ không?

Các câu hỏi này giúp phân biệt **cặp đúng nghĩa** với **ghép cặp không được thể hiện bằng hợp đồng**.

### 15.3. Vòng đời và owner

Nếu ReportType là entity miền nhưng Formatter được nhóm UI sở hữu, hai hệ thống có **những lý do thay đổi khác nhau**. Việc buộc thêm formatter class mỗi lần domain thêm subtype có thể là coupling qua tầng.

Nếu hai module là plugin cùng version release, một–một có thể là **giao diện phát hành**. Cần xác nhận scope, consumer và nghĩa vụ hỗ trợ.

### 15.4. Thử hai thay đổi giả định

Thử dự đoán những file phải sửa nếu:

1. Chỉ **sửa CSV quoting** nhưng dữ liệu report không đổi.
2. Chỉ **thêm loại FINANCE** nhưng format CSV không đổi.

Nếu cả hai kịch bản đều đòi sửa toàn bộ Formatter hierarchy, đó là dấu hiệu cách chia không phản ánh **trục biến thiên**.

## 16. Chỉ số giúp đánh giá, không thay thế chẩn đoán

| Chỉ số | Cách đọc | Giới hạn |
| --- | --- | --- |
| Số hierarchy theo cặp | Gợi ý cấu trúc song song. | Không chứng minh cặp vô nghĩa. |
| Số class phải tạo khi thêm một loại | Đo chi phí mở rộng. | Một tính năng mới có thể cần nhiều năng lực hợp lệ. |
| Số factory phải cập nhật | Gợi ý phân loại bị phân tán. | Một registry chung cũng cần đăng ký khi mở rộng. |
| Số lỗi mismatch report–handler | Cho thấy nguy cơ ghép sai ở runtime. | Không chỉ ra ngay nên dùng union hay plugin. |
| Số nơi có cùng logic CSV | Gợi ý Duplicate Code. | Chính sách format có thể khác theo hợp đồng. |
| Churn đồng thời của nhiều class | Có thể là Shotgun Surgery. | Một release nghiệp vụ thật cần nhiều sửa đổi. |
| Độ khó viết contract test | Class có thể thiếu trách nhiệm riêng. | Test được dùng lại là điều tốt, không luôn là smell. |
| Lượng logic trong từng handler | Handler một dòng có thể thừa. | Một wrapper một dòng vẫn có thể bảo vệ API công khai. |
| Số import chéo giữa domain/presentation | Phát hiện coupling sai tầng. | Có phụ thuộc có chủ đích vẫn chấp nhận được. |

Không nên đặt quy tắc “nếu n class trên hai cây thì refactor”. Dùng chỉ số để **đặt giả thuyết**, rồi kiểm tra bằng hợp đồng, test và nguyên nhân thay đổi.

## 17. Khi nào giữ nguyên các phân cấp song song?

Có những tình huống nên **giữ nguyên hoặc chỉ chỉnh nhẹ**:

1. Mỗi loại có **schema pháp lý riêng** không thể quy về một representation chung.
2. Các handler có **hành vi đủ khác**, được phát triển độc lập, có test và owner rõ.
3. Tương ứng loại–handler là **extension contract** của plugin đã phát hành.
4. Hợp đồng public/SDK có nhiều consumer không thể đổi ngay, trong khi lợi ích refactor chưa đủ.
5. Một loại mới được thêm hiếm, các class hiện tại dễ hiểu, không có lỗi ghép cặp và chi phí bảo trì thấp.
6. Cơ chế chung được đề xuất sẽ tạo **abstraction phức tạp hơn**, nhiều cast/runtime checks hơn thiết kế cũ.

Không phải mọi chỗ có thể giảm lớp đều nên giảm. **Chi phí thay đổi của thiết kế mới** cũng phải được cân nhắc.

### 17.1. Đừng nhầm ổn định hiện tại với an toàn tuyệt đối

Không ghi nhận lỗi ghép cặp chưa chứng minh thiết kế không có rủi ro. Nếu một loại báo cáo chỉ được tạo hiếm, lỗi có thể chưa từng đi qua đường chạy. Cần xem các test liên quan và cấu hình runtime trước khi kết luận.

### 17.2. Đừng giữ vì “tương lai sẽ có nhiều plugin” nếu chưa có bằng chứng

Ngược lại, tạo hàng chục handler abstract với registry và lifecycle chỉ vì có thể mở rộng trong tương lai có thể thành **Speculative Generality**. Chọn mức abstraction theo những nhu cầu hiện có hoặc đã được cam kết.

## 18. Ranh giới trách nhiệm quan trọng hơn hình dáng sơ đồ

Một phép thử thực tế là xác định **vì sao từng class thay đổi**:

| Thành phần | Lý do thay đổi chính đáng |
| --- | --- |
| **SalesReportData/Factory** | Thay invariant và cấu trúc dữ liệu SALES. |
| **InventoryReportData/Factory** | Thay invariant và cấu trúc dữ liệu INVENTORY. |
| **ReportTable projection** | Thay cách diễn đạt số liệu thành hàng/cột. |
| **CSV Renderer** | Thay chuẩn CSV, quoting, charset hoặc định dạng đầu ra. |
| **JSON Renderer** | Thay schema JSON đã cam kết. |
| **Storage Adapter** | Thay cách lưu file, timeout, permission và retry. |
| **Plugin Registry** | Thay cơ chế đăng ký/khớp loại handler theo contract. |
| **Publish Policy** | Thay điều kiện quyền, kỳ báo cáo hoặc nghĩa vụ công bố. |

**Rõ lý do thay đổi** giúp phân biệt hai lớp được tạo cùng nhau do chức năng mới với hai lớp bị ghép do phân chia sai.

### 18.1. Tránh đưa mọi thứ về ReportBase

Nếu ReportBase import **CSV library, HttpClient, UserSession, Repository** chỉ để các subclass dùng chung chúng, hệ thống có thể giảm hierarchy nhưng tạo **Large Class**, **Feature Envy** hoặc **Misplaced Behavior**.

### 18.2. Tránh bọc toàn bộ trong một Manager

Một **ReportManager** có phương thức **createSales, createInventory, formatCsv, formatJson, save, publish, authorize, audit** có thể làm trách nhiệm khó tìm hơn. Tách theo **boundary** không đồng nghĩa cần một class cho mọi method.

### 18.3. Tránh tách quá nhỏ

Một interface **IRowValueStringifier**, ba factory cho một phép **String(value)** và nhiều tầng forwarding có thể là **Middle Man/Premature Generalization**. Nếu một hàm thuần đủ diễn đạt hợp đồng, hãy dùng nó.
## 19. Lộ trình refactoring an toàn

### Bước 1 — Lập bản đồ các phân cấp và điểm ghép cặp

Ghi danh sách **Report**, **Formatter**, **Validator**, **Exporter**, factory và registry. Với mỗi class, xác định **consumer** và trách nhiệm có thể quan sát.

Không tự gán mọi tên trùng hậu tố là vấn đề; mỗi class cần được hỏi **nó bảo vệ hợp đồng gì**.

### Bước 2 — Tách các lý do thay đổi

Lập ma trận cho những tình huống điển hình:

- Thêm loại report nhưng vẫn cùng CSV.
- Thêm định dạng mới cho những report hiện có.
- Sửa validation do quy tắc nghiệp vụ thay đổi.
- Sửa lỗi CSV quoting.
- Thay schema đối tác hoặc phiên bản plugin.

Đánh dấu thành phần phải sửa **vì nghiệp vụ** và thành phần chỉ bị kéo theo **do cấu trúc**.

### Bước 3 — Viết test cho đầu ra và hợp đồng trước khi thay

Bảo vệ dữ liệu theo loại, cột/hàng, escaping, lỗi dữ liệu sai, lỗi ghép cặp, yêu cầu quyền và đường I/O. Có characterization test nếu hệ thống cũ thiếu tài liệu, nhưng phân biệt bug cũ với contract được chấp thuận.

### Bước 4 — Trích xuất thuật toán chung đúng owner

Ví dụ: **escapeCsvCell/renderCsv** thuộc export renderer. Không để mọi FormatterSubclass tự triển khai cùng công thức, cũng không chuyển renderer vào ReportBase nếu CSV là trách nhiệm presentation.

### Bước 5 — Di chuyển validation về chỗ phù hợp

Nếu điều kiện là invariant của **bản ghi có thể tồn tại**, dùng factory/constructor hoặc domain parser. Nếu là **publish eligibility**, đặt ở policy. Nếu là **schema JSON ngoài**, giữ ở adapter.

Không dời validation một cách máy móc làm thay đổi vòng đời draft/report.

### Bước 6 — Chọn mô hình loại và extension

- Tập loại **cố định trong codebase**: cân nhắc union và exhaustive switch.
- Nhiều loại **plugin độc lập ở runtime**: cân nhắc registry có contract.
- Các subtype cùng **hợp đồng hành vi thực** và có template chung: inheritance vẫn có thể đúng.
- Trục loại/format/storage **độc lập**: composition và renderer riêng theo trách nhiệm.
- Thuật toán theo loại **thực sự rất khác**: Strategy/handler chuyên biệt có thể có giá trị.

### Bước 7 — Chuyển caller theo các bước nhỏ

Có thể thêm projection mới rồi chuyển một loại report trước, đối chiếu output, sau đó chuyển loại còn lại. Trong giai đoạn tương thích, giữ adapter cho public API cũ nếu cần.

Không xóa các class cũ trước khi xác minh tất cả consumer, dependency injection và plugin bên ngoài.

### Bước 8 — Đánh giá dependency graph sau thay đổi

Kiểm tra domain có import thêm format/HTTP/database không, có vòng phụ thuộc mới không, có một lớp Manager ôm mọi chính sách không, và có các wrapper chỉ forwarding bị thêm vào không.

### Bước 9 — Kiểm thử integration và dữ liệu legacy

Các bản report cũ có thể được serialize với **class name, type discriminator hoặc schema version**. Cần parser/migration thích hợp. Kiểm tra xuất file, download, quyền truy cập, lỗi ghi và các vấn đề idempotency theo ranh giới thật.

### Bước 10 — Đo lại hai kịch bản thay đổi

Thử mô phỏng:

- **Thêm FINANCE:** có phải viết một CSV serializer mới không? Nếu không, đây là giảm coupling mong muốn.
- **Sửa CSV escaping:** có phải thay các factory/validator của SALES/INVENTORY không? Nếu không, trách nhiệm chung đã được gom đúng.

Đừng tự tuyên bố hoàn thành chỉ vì số class giảm. Thành công là **cơ chế phụ thuộc đúng hơn, hành vi được bảo vệ và chi phí thay đổi dễ dự đoán**.

## 20. Tương thích và rủi ro trong migration

### 20.1. Public API và plugin ngoài

Nếu một SDK công bố **abstract ReportBase**, **ReportFormatter** hoặc **ReportValidator**, xóa chúng có thể làm consumer ngoài không còn biên dịch. Một codebase nội bộ không còn references chưa chứng minh không có plugin hoặc script bên ngoài.

Có thể cần:

- Giữ interface cũ dưới dạng **compatibility adapter** có thời hạn.
- Công bố API mới hoặc version mới.
- Di chuyển plugin theo lịch được thỏa thuận.
- Chạy contract tests cho consumer còn được hỗ trợ.
- Ghi rõ thời điểm deprecation và phạm vi hỗ trợ.

### 20.2. Serialization và schema

Nếu dữ liệu lưu trữ chứa tên class hoặc kiểu discriminator, việc chuyển sang ReportData union cần **mapper** và **runtime validation**, không thể chỉ đổi type alias.

Một bản ghi từ hệ thống cũ có thể thiếu trường mới hoặc dùng đơn vị khác. Không tự thêm giá trị mặc định không có nghĩa nghiệp vụ để làm parser “chạy được”.

### 20.3. Thời điểm validation

Bản cũ có thể cho phép tạo Report object với trường chưa hợp lệ, rồi chỉ từ chối khi export. Bản mới từ chối ngay tại factory. Đây là **thay đổi thời điểm lỗi**, đôi khi là breaking change nếu người dùng cần lưu bản nháp.

Cần xác nhận: báo cáo chưa hoàn thành có được tồn tại trong domain không? Nếu có, hãy biểu diễn **DraftReport** khác **ReadyReport** thay vì coi mọi dữ liệu draft đều sai.

### 20.4. Side effect và concurrency

Refactor kiểu dữ liệu không tự xử lý:

- Hai request đồng thời tạo cùng report.
- Một export bị gửi hai lần do retry.
- Một file được ghi thành công nhưng DB ghi trạng thái thất bại.
- Một plugin lỗi trong khi đang chuyển dữ liệu.
- Một user thiếu quyền nhưng gọi trực tiếp storage adapter.

Những vấn đề đó thuộc transaction/idempotency/authorization và integration boundary. Nếu đang làm refactoring cấu trúc, hãy bảo vệ hành vi hiện tại và đánh giá những cải thiện consistency như **thay đổi riêng** khi cần.

### 20.5. Đổi định dạng CSV là thay đổi hợp đồng

Bản cũ trong ví dụ không escape SKU. Bản mới escape đúng. Dù sửa bug là điều tích cực, không nên nói mọi output trước–sau **giống từng byte**. Với dữ liệu chứa ký tự đặc biệt, output mới khác.

Báo cáo refactoring nên ghi hai việc riêng: **tổ chức lại trách nhiệm** và **sửa chuẩn CSV**, có expected tests riêng cho từng việc.

## 21. Những sai lầm thường gặp

### 21.1. Kết luận “có một–một thì sai”

Các cặp **Command/CommandHandler** hoặc **Message/MessageSerializer** có thể là extension contract thật. Chỉ có tên giống nhau không chứng minh coupling do cấu trúc.

### 21.2. Chuyển mọi thứ vào base class

Đưa validation, pricing, CSV, JSON, HTTP và persistence vào ReportBase có thể tạo **Large Class** và **Misplaced Behavior**. Tránh giải quyết một smell bằng cách gom trách nhiệm sai chỗ.

### 21.3. Thay mọi hierarchy bằng một switch khổng lồ

Switch đơn giản có thể hợp lý với hai loại cố định, nhưng khi hệ thống có plugin runtime, mỗi loại mới phải sửa core có thể phá hợp đồng mở rộng. Chọn theo nhu cầu phát triển độc lập thực.

### 21.4. Mỗi handler chỉ forward nhưng vẫn được giữ vì “đúng pattern”

Nếu mọi XxxReportHandler chỉ gọi commonRenderer với cùng tham số, không có policy hoặc public contract riêng, đó có thể là **Middle Man**. Đừng giữ một class chỉ để sơ đồ có số nhánh đồng đều.

### 21.5. Gộp code giống nhau nhưng khác ngữ nghĩa

Hai policy có cùng công thức hôm nay chưa chắc có cùng owner. Một loại report theo chuẩn kiểm toán và một loại theo marketing có thể cần thay độc lập. Hợp nhất vì trùng ký tự có thể làm tăng coupling.

### 21.6. Tạo registry không có kiểm tra

Nếu hai plugin dùng cùng kind và plugin sau âm thầm ghi đè plugin trước, correspondence trở thành phụ thuộc cấu hình khó phát hiện. Cần test trùng key, thiếu handler, dữ liệu sai schema và version.

### 21.7. Không phân biệt dữ liệu hợp lệ với được phép publish

Factory chỉ kiểm tra revenue không âm; nó không bảo đảm user có quyền xuất, report đã được duyệt hoặc dữ liệu đã đạt kỳ khóa sổ. Đặt eligibility policy ở đúng ranh giới.

### 21.8. Dùng assertion để bỏ qua lỗi loại

~~~typescript
// Không thực hiện runtime validation:
const unsafeReport = raw as SalesReportData;
~~~

Nếu raw đến từ JSON chưa được kiểm chứng, **as** không ngăn revenue thành string hay orderCount thành null. Cần parser/validator ở ranh giới.

### 21.9. Ép mọi kiểu dữ liệu qua ReportTable hai cột

Một báo cáo cần chữ ký số hoặc schema lồng có thể không thể quy về bảng hai cột mà vẫn giữ ngữ nghĩa. Một handler chuyên biệt **có nghĩa** có thể đúng hơn một abstraction chung cưỡng ép.

### 21.10. Đánh giá theo số class hoặc hiệu năng chưa đo

Giảm 20 class không chứng minh latency giảm. Chi phí chính thường là thay đổi lan rộng, ghép cặp sai và khó kiểm thử. Nếu yêu cầu tối ưu hiệu năng, cần benchmark workload thật.

## 22. Bài tập tình huống

### Bài A — Formatter và Validator cùng hậu tố

Hệ thống có **SalesReport/SalesFormatter/SalesValidator**, **InventoryReport/InventoryFormatter/InventoryValidator**. Các Validator chỉ kiểm tra số nguyên không âm; các Formatter cùng copy CSV escaping.

**Hướng phân tích:** Có bằng chứng khá mạnh về tương ứng do chia class. Cân nhắc đưa invariant về factory/domain và dùng projection theo loại + renderer CSV chung. Test kết quả riêng SALES/INVENTORY và escaping.

### Bài B — Một plugin có schema riêng

Một đối tác công bố **PartnerReport** với JSON schema riêng, và **PartnerReportHandler** parse dữ liệu rồi trả output đã được kiểm tra. Registry không cho thiếu/trùng handler.

**Hướng phân tích:** Cặp loại–handler có thể là **hợp đồng plugin có nghĩa**. Không nên xóa chỉ vì tên giống; xem code có logic riêng và extension point có consumer thật không.

### Bài C — Sửa một lỗi CSV ở tám lớp

Dữ liệu chứa dấu nháy khiến CSV lỗi. Team copy cùng patch vào tám class XxxCsvFormatter.

**Hướng phân tích:** Đây là tín hiệu một thuật toán định dạng chung bị phân tán. Renderer CSV chung với contract tests sẽ giảm việc sửa đồng bộ. Đừng gộp những projection nội dung thật sự khác.

### Bài D — Báo cáo thuế có chuẩn bắt buộc

FINANCE phải tạo XML có chữ ký số theo quy tắc kiểm toán, không được thay bằng CSV. Reviewer muốn ép qua một ReportTable hai cột.

**Hướng phân tích:** Một handler/exporter chuyên biệt có thể hoàn toàn có lý do. Kiểm chứng schema, permission, signature và test. Không xóa nghĩa vụ để đạt abstraction đồng đều.

### Bài E — Thêm một loại, quên hai factory

Developer thêm FinanceReport và FinanceFormatter nhưng quên validatorFor. Các test formatter xanh, production ném UNKNOWN_REPORT_KIND.

**Hướng phân tích:** Có rủi ro phối hợp factory. Với loại cố định, union exhaustive có thể phát hiện thiếu nhánh. Với plugin động, registration contract cần kiểm tra thiếu/trùng handler khi khởi động hoặc khi dùng.

### Bài F — Visitor và nhiều phép toán

Có ba loại Report cố định nhưng 20 operation mới được thêm hàng tháng. Nhóm muốn thay tất cả bằng switch rải ở mỗi use case.

**Hướng phân tích:** Visitor hoặc thiết kế dựa trên operation có thể có ích vì tập loại ổn định. Đừng kết luận mọi visitor hierarchy là smell chỉ vì một loại thêm phải cập nhật nhiều nơi.

### Bài G — Visitor khi loại mới thêm liên tục

Có mười visitor và hệ thống thêm loại report hàng tuần; mỗi lần đều phải sửa đủ mười visitor, kể cả visitor không cần khác biệt.

**Hướng phân tích:** Có dấu hiệu chi phí thay đổi do trục mở rộng. Xem registry/plugin, projection chung và tách operation thật sự cần hỗ trợ cho từng loại.

### Bài H — Hai trục dữ liệu và format

Có bốn loại report, ba format. Nhóm xây 12 exporter với thuật toán serialization gần như y hệt.

**Hướng phân tích:** Đánh giá trục loại/format có độc lập không. Nếu có, dùng projection + renderer để giảm cross-product. Tổ hợp bị cấm phải được thể hiện bằng policy/capability matrix.

### Bài I — Lớp một–một chỉ tồn tại để forward

Mỗi XxxHandler có một method gọi **GenericHandler.handle(report)**, không đổi dữ liệu, không có public contract hoặc policy.

**Hướng phân tích:** Có thể là Middle Man; loại wrapper sau khi xác minh caller, DI và boundary. Không vì muốn composition mà tạo một chuỗi delegate mới.

### Bài J — Thời điểm validation bị đổi

Hệ thống cho phép lưu DraftSalesReport thiếu doanh thu. Refactor buộc createSalesReport phải có revenue, làm màn hình chỉnh sửa bản nháp không hoạt động.

**Hướng phân tích:** Đã đổi vòng đời nghiệp vụ. Cần phân biệt Draft và Ready hoặc giữ validation publish phù hợp. Việc tách hierarchy không được tự thay điều kiện được lưu draft.

### Bài K — CSV xuất đúng ở code nhưng nguy hiểm khi mở spreadsheet

Một trường do người dùng nhập bắt đầu bằng dấu **=** được escape theo chuẩn CSV; phần mềm bảng tính vẫn có thể diễn giải như công thức.

**Hướng phân tích:** Escaping cấu trúc CSV khác với ngăn formula injection. Thêm policy neutralization theo consumer/threat model và test; không phát minh cách escape một dấu phẩy như giải pháp bảo mật.

### Bài L — Plugin ngoài chưa được di chuyển

Nhóm xóa ReportBase/ReportFormatter khi chuyển sang union, build nội bộ xanh nhưng plugin do đối tác phát hành không còn biên dịch.

**Hướng phân tích:** Đây là vấn đề compatibility. Cần contract version, adapter/deprecation và kế hoạch chuyển dần, không chỉ dựa vào references nội bộ.

### Bài M — Giống tên nhưng hai trách nhiệm hợp lệ

**SalesReportValidator** kiểm tra quy tắc số liệu bán hàng, còn **SalesExportSchemaValidator** kiểm tra file theo tiêu chuẩn của đối tác quốc tế.

**Hướng phân tích:** Có thể cần hai điểm kiểm tra với owner khác nhau. Không gộp chỉ vì cả hai có chữ Sales/Validator; cần test mỗi contract và ranh giới dữ liệu.

### Bài N — Gắn mọi thứ vào một ExportManager

Sau khi xóa các Formatter, đội chuyển validation, projection, CSV, JSON, storage, authorization và retry vào một ExportManager hơn một nghìn dòng.

**Hướng phân tích:** Đã đổi Parallel Hierarchies lấy Large Class. Tách theo lý do thay đổi và boundary, dùng các hàm thuần hoặc policy phù hợp thay vì một manager chung.

### Bài O — Thay đổi nhiều file nhưng chính đáng

Một report tuân thủ mới cần entity, schema riêng, quyền, chữ ký và thời hạn lưu trữ mới. Team sửa năm module với test riêng.

**Hướng phân tích:** Không tự gọi là Shotgun Surgery. Một tính năng mới có thể có **nhiều nghĩa vụ thật**. Kiểm tra mỗi sửa đổi thuộc owner đúng, tránh những nơi bị sửa chỉ để ghép cặp hình thức.

## 23. Checklist code review

Khi gặp các phân cấp có nhánh tương ứng, hãy kiểm tra:

- **Tương ứng:** những lớp/registry nào phải xuất hiện cùng nhau khi thêm một loại?
- **Nghĩa vụ:** mỗi nhánh có hành vi riêng và consumer được xác nhận không?
- **Trục thay đổi:** loại dữ liệu, validation, presentation, format, plugin và storage có độc lập không?
- **Co-change:** các lần sửa cùng lúc có chung nguyên nhân nghiệp vụ hay chỉ do factory?
- **Ghép cặp:** có runtime mismatch, registry thiếu/trùng hoặc cast không an toàn không?
- **Hợp đồng:** một plugin handler có schema/version/test riêng hay chỉ một lớp chuyển tiếp?
- **Thuật toán chung:** CSV escaping và validation nào thực sự có cùng ngữ nghĩa?
- **Boundary:** domain có đang biết locale, CSV, HTTP, repository hoặc SDK ngoài không?
- **Phương án:** union/switch, projection, composition, Strategy, Visitor hay registry hợp với trục mở rộng nào?
- **Tương thích:** public API, plugin, DI, dữ liệu đã serialize và schema có cần migration không?
- **Test:** expected độc lập, input sai, dữ liệu đặc biệt, missing handler và side effect đã được bảo vệ chưa?
- **Kết quả:** thêm một loại hoặc sửa một định dạng có còn buộc cập nhật những thành phần không liên quan không?

Một nhận xét pull request có cơ sở có thể viết:

> **Dấu hiệu:** mỗi subtype Report kéo theo một Formatter/Validator cùng hậu tố; hai factory ghép cặp qua instanceof.  
> **Bằng chứng:** các Formatter lặp cùng thuật toán CSV, Validator chủ yếu thực thi invariant của dữ liệu. Sửa CSV quoting phải chỉnh nhiều lớp.  
> **Giả thuyết:** một phần tương ứng do cách chia trách nhiệm, không phải do hợp đồng riêng của từng loại.  
> **Đề xuất:** validation/factory ở owner dữ liệu; projection dữ liệu theo loại; một renderer CSV có test; giữ handler chuyên biệt cho schema thực sự khác hoặc plugin công khai.  
> **Kiểm chứng:** so output SALES/INVENTORY hợp lệ, test input sai, dấu phẩy/nháy/newline, kiểm tra registry nếu còn; xác minh consumer API cũ.  
> **Tiêu chí:** sửa CSV chỉ ảnh hưởng renderer, thêm report mới chỉ thêm các nghĩa vụ thật sự cần, không còn mismatch do factory hình thức.

## Kết luận

**Parallel Inheritance Hierarchies** đáng nghi khi các phân cấp **buộc phát triển song song** vì cách chia class/ghép factory, khiến một thay đổi nhỏ kéo theo nhiều subclass, thuật toán lặp và nguy cơ mismatch. Tuy nhiên, **tương ứng một–một không mặc nhiên sai**: cặp report–handler của plugin đã có schema, consumer và contract riêng có thể là thiết kế đúng.

Để phân biệt, hãy xác định **trục biến thiên**, nghĩa vụ của từng cặp, nguồn gốc co-change và các ranh giới trách nhiệm. Khi nội dung report và định dạng file độc lập, **projection có tên + renderer chung** có thể giảm coupling. Khi cần extensibility runtime thật, registry hoặc Strategy có contract rõ có thể phù hợp. Với tập loại ổn định, union và exhaustive switch có thể đơn giản hơn.

**Mục tiêu refactoring không phải làm biến mất mọi cặp class cùng hậu tố, mà là giữ những mối tương ứng có ý nghĩa, loại bỏ phụ thuộc do cách chia trách nhiệm và để mỗi thay đổi được kiểm chứng ở đúng nơi sở hữu.**






