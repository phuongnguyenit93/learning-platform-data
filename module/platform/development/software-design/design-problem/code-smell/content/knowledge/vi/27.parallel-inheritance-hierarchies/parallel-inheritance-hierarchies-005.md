# Sử dụng kết hợp đối tượng khi hai chiều hành vi cần thay đổi độc lập

Một hệ thống báo cáo ban đầu có **SalesTextReport** và **InventoryTextReport**. Khi hỗ trợ JSON, nhóm phát triển thêm **SalesJsonReport** và **InventoryJsonReport**. Về sau có báo cáo hoàn trả (**Returns**) và định dạng CSV: mỗi yêu cầu mở rộng lại đòi thêm nhiều class kết hợp, nhiều nhánh chọn class, nhiều test gần giống. Trong một biến thể khác, hệ thống duy trì hai phân cấp **SalesReport/InventoryReport** và **SalesExporter/InventoryExporter** song song: thêm một subclass báo cáo lại phải thêm một subclass exporter tương ứng. Đây là những biểu hiện cần điều tra của **Parallel Inheritance Hierarchies** (*phân cấp kế thừa song song*).

Gốc vấn đề có thể là **hai chiều thay đổi độc lập bị buộc vào cùng một cấu trúc kế thừa**. Loại báo cáo quyết định *số liệu nào cần tính*, còn định dạng đầu ra quyết định *số liệu đó được biểu diễn thành text, JSON hay CSV*. Khi mỗi cặp lựa chọn thành một lớp con, hệ thống đang trộn hai lý do thay đổi. **Kết hợp đối tượng (object composition)** có thể cho phép chọn riêng **chiến lược dựng nội dung** và **chiến lược định dạng**, rồi ghép chúng tại một ranh giới rõ ràng.

Tuy nhiên, không phải cứ thấy hai phân cấp giống nhau là phải áp dụng **Bridge** hay **Strategy**. Có trường hợp cặp lớp bắt buộc đi cùng nhau vì hợp đồng thực sự khác; có trường hợp một nhánh ngắn dễ đọc hơn hàng loạt interface. Bài thuộc chương **Phân cấp song song** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ nhận diện vấn đề về trách nhiệm và khả năng bảo trì bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring tương xứng thay vì đổi cấu trúc máy móc. Tư duy này liên hệ với các code smell **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**.

## 1. Parallel Inheritance Hierarchies là gì?

Một dấu hiệu điển hình là **mỗi khi thêm một subclass ở phân cấp A, phải thêm subclass tương ứng ở phân cấp B** để hệ thống tiếp tục hoạt động:

~~~text
Phân cấp báo cáo             Phân cấp xuất báo cáo

Report                       ReportExporter
  |                               |
  +-- SalesReport                 +-- SalesReportExporter
  |
  +-- InventoryReport             +-- InventoryReportExporter
  |
  +-- ReturnsReport    ------->   +-- ReturnsReportExporter
          (thêm mới)                    (phải thêm cùng)
~~~

Nếu **SalesReportExporter** cần cast sang **SalesReport** để gọi phương thức riêng, còn exporter khác cũng cast sang loại tương ứng, hai phân cấp không được phân tách thật sự. Hệ thống có **một thay đổi kéo theo nhiều class** dù nghiệp vụ ban đầu tưởng chỉ thay báo cáo.

Một dạng khác là **bùng nổ tổ hợp lớp con** khi hai trục biến thiên được gộp vào tên class:

~~~text
                    FORMAT
               TEXT     JSON     CSV
KIND  SALES    SalesText SalesJson SalesCsv
      INVENTORY InvText  InvJson   InvCsv
      RETURNS   RetText  RetJson   RetCsv
~~~

Nếu có **m loại nội dung** và **n định dạng** được hỗ trợ, thiết kế subclass theo từng cặp có thể cần tới **m × n** lớp triển khai. Đây chỉ là phép đếm **trong thiết kế mà mọi cặp có lớp riêng**, không phải khẳng định mọi hệ thống thực tế đều hỗ trợ tất cả cặp hoặc có chi phí đúng bằng số class.

### 1.1. Nhận biết các dạng tương tự nhưng không giống hệt

| Dạng | Dấu hiệu | Vì sao cần xem xét? |
| --- | --- | --- |
| **Hai phân cấp đi đôi** | Thêm **GoldAccount** phải thêm **GoldAccountSerializer** | Có thể đang gắn việc xử lý với đúng subtype thay vì một hợp đồng chung |
| **Một phân cấp tổ hợp** | **SalesText**, **SalesJson**, **InventoryText**, **InventoryJson** | Hai lý do thay đổi độc lập được nhân theo tích |
| **Nhiều switch tương ứng** | Mỗi nơi lại phân nhánh theo kind và format | Dễ thành **Repeated Conditionals**, không nhất thiết có kế thừa |
| **Inheritance chỉ để dùng lại vài helper** | Subclass không thật sự là một loại của base | Có thể là **Inappropriate Inheritance** |
| **Hai phân cấp hợp lệ** | Parser và serializer có những lifecycle/contract khác nhau đã được công bố | Không được tự ghép nếu không thể thay thế hoặc phối hợp theo hợp đồng |

Điều đáng điều tra không phải **từ khóa extends** tự nó, mà là **quan hệ thay đổi**: khi một chiều thay đổi, vì sao chiều còn lại cũng phải biết và bị sửa?

## 2. Phân biệt hai chiều hành vi thực sự độc lập

Trong ví dụ xuyên suốt, ta đặt hai câu hỏi khác nhau:

- **Chiều A — Nội dung báo cáo (Report Kind):** lấy dữ liệu đầu vào rồi tính *doanh thu* hay *tổng số đơn vị hàng*?
- **Chiều B — Hình thức trình bày (Output Format):** biến một kết quả có nghĩa thành *TEXT* hay *JSON*?

Giả sử hai chiều độc lập theo nghĩa:

1. Thêm **RETURNS** chỉ cần xác định cách tính và nhãn của một chỉ số; formatter TEXT/JSON hiện tại **không cần biết RETURNS là gì**.
2. Thêm **CSV** chỉ cần định nghĩa cách biểu diễn một model kết quả; các phép tính SALES/INVENTORY **không cần biết CSV là gì**.
3. Mỗi tổ hợp được hỗ trợ cho kết quả nhất quán theo một **mô hình dữ liệu trung gian** được thỏa thuận rõ.
4. Một quy tắc bổ sung cho SALES không khiến JSON tự thay đổi cấu trúc chỉ vì đó là SALES, trừ khi hợp đồng đã chỉ định khác biệt này.

Khi đó có thể tổ chức:

~~~text
                  renderReport(request)
                           |
              +------------+------------+
              |                         |
              v                         v
      Chọn bộ dựng metric         Chọn formatter
              |                         |
      +-------+--------+       +--------+-------+
      |                |       |                |
   SALES           INVENTORY   TEXT            JSON
      |                |       |                |
      +-------+--------+       +--------+-------+
              |                         ^
              v                         |
             ReportView ----------------+
             (model chung)
~~~

**Độc lập về thay đổi không có nghĩa không hợp tác.** Hai thành phần vẫn phải thống nhất giao diện **ReportView**, cách xử lý lỗi và thứ tự thực thi. Mục tiêu là **giảm coupling giữa các biến thể**, không xóa mọi quan hệ phụ thuộc.

### 2.1. Hỏi “nếu thêm X, tôi phải sửa những đâu?”

| Thay đổi | Nếu hai chiều tách hợp lý | Dấu hiệu chưa độc lập |
| --- | --- | --- |
| Thêm **RETURNS** | Thêm bộ dựng metric, khai báo kind được hỗ trợ, test policy | Phải sửa text formatter, JSON formatter và từng lớp định dạng chỉ để chúng biết RETURNS |
| Thêm **CSV** | Thêm CSV formatter, khai báo format, test wire contract | Phải thêm **SalesCsv**, **InventoryCsv** cùng logic tính toán lặp |
| Đổi cách tính SALES | Chỉ policy SALES và test nghiệp vụ liên quan | Phải chỉnh mọi lớp SalesText/SalesJson/SalesCsv |
| Đổi format JSON | Chỉ JSON formatter và contract test JSON | Phải chỉnh mỗi lớp của từng report kind |

Nếu mọi cặp **kind × format** thực sự có hành vi riêng, bảng trên **không áp dụng**. Khi đó một model chung quá hẹp có thể che mất quy tắc quan trọng; cần xem lại ranh giới trách nhiệm.

## 3. Kế thừa để “có sẵn mọi tổ hợp” có chi phí gì?

Giả sử lớp cha định nghĩa **render()**, còn các lớp con cụ thể kết hợp hai trục:

~~~text
                   ReportVariant
                      / | | \
                     /  | |  \
            SalesText   ...   InventoryJson
~~~

Mỗi class phải biết **cả nội dung cần tính lẫn cách trình bày**. Nếu các phép tính cùng nghiệp vụ bị chép trong các format, đó là **Duplicate Code**. Nếu khi thêm format mới phải sửa nhiều class, đó là **Shotgun Surgery**. Nếu base chứa nhiều method và cờ cho mọi tổ hợp, nó có thể thành **Large Class**. Nếu một subclass chỉ dùng vài phần của base, quan hệ **is-a** có thể yếu.

Tuy vậy, cần xác minh **điều gì là trùng lặp thật**. Hai lớp cùng trả về một chuỗi không có nghĩa chúng cùng hợp đồng. Một báo cáo pháp lý JSON có trường ký số khác một báo cáo văn bản có chữ ký tay có thể phải có policy riêng; ép về một formatter chung có thể làm mất trách nhiệm.

### 3.1. Vì sao số lượng class không phải KPI duy nhất?

Số class lớn có thể hợp lý nếu mỗi class là **một chính sách có lý do thay đổi riêng**, được test và sử dụng độc lập. Một lớp “GenericEverythingRenderer” nhỏ hơn về số dòng nhưng đầy if/else và type cast không hẳn tốt hơn. Hãy đo **số điểm phải sửa khi thêm biến thể**, **chi phí hiểu contract**, **rủi ro thay đổi lan rộng** và **độ tin cậy của test**.

## 4. Tiền đề quan trọng: tìm một mô hình trung gian vừa đủ

Để hai chiều độc lập, chúng cần gặp nhau tại một hợp đồng chung:

~~~ts
type ReportMetric = Readonly<{
  label: string;
  value: number;
}>;

type ReportView = Readonly<{
  title: string;
  metric: ReportMetric;
}>;
~~~

Policy báo cáo quyết định **label** và **value**. Formatter nhận **title + metric** và quyết định cách xuất. Như vậy TEXT không cần biết label đến từ SALES hay INVENTORY; JSON không cần biết công thức tính doanh thu.

**Đừng chọn mô hình chung chỉ vì tiện tách class.** Nếu có báo cáo gồm bảng 100 cột, biểu đồ, nhiều metric và phần phân quyền, một model **{label, value}** không đủ. Cần một mô hình biểu diễn đúng nội dung và giới hạn hỗ trợ, hoặc chia nhóm báo cáo theo cấu trúc thật. Một abstraction quá tổng quát để bao mọi thứ có thể là **Speculative Generality/Premature Generalization**.

### 4.1. Các bước kiểm chứng mô hình chung

- Tập loại báo cáo hiện tại có thật sự cho ra cùng dạng nội dung không?
- Thông tin nào phải giữ nguyên về **đơn vị, nhãn, độ chính xác, thứ tự trường và null**?
- Formatter có cần biết loại báo cáo để xuất đúng không? Nếu cần, đó là **yêu cầu nghiệp vụ** hay chỉ do thiết kế cũ?
- Có side effect hoặc I/O nào thuộc policy báo cáo, hay chỉ là phép tính thuần?
- Caller công khai có dựa vào class cụ thể, kiểu dữ liệu hay extension point của hierarchy cũ không?

## 5. Ví dụ TypeScript: bài toán và hợp đồng public

Ví dụ minh họa một API tạo báo cáo đồng bộ. Để phân tích bảo toàn hành vi, ta ghi rõ **hợp đồng trước khi thay cấu trúc**:

1. API public **renderReport(request): string** nhận một **ReportRequest** có **title**, **kind**, **format**, **entries**.
2. **ReportKind** hiện hỗ trợ **"SALES"**, **"INVENTORY"**. **ReportFormat** hiện hỗ trợ **"TEXT"**, **"JSON"**.
3. **title** phải là chuỗi không rỗng. Nếu **title.length === 0**, ném **RangeError("EMPTY_TITLE")**, không tự trim khoảng trắng.
4. Nếu kind không được hỗ trợ tại runtime, ném **Error("UNSUPPORTED_KIND")**. Nếu kind hợp lệ nhưng format không được hỗ trợ, ném **Error("UNSUPPORTED_FORMAT")**. **Thứ tự kiểm tra** là title → kind → format, trước khi tính metric.
5. Mỗi **Entry** gồm **sku: string**, **quantity: number**, **unitPriceVnd: number**. Chúng được coi là dữ liệu đã chuẩn hóa: quantity là số nguyên an toàn không âm, unitPriceVnd là số nguyên an toàn không âm, sku là chuỗi; các tổng/ tích thuộc miền **Number.isSafeInteger**. Đây là **tiền điều kiện** của ví dụ, không phải một API xác thực dữ liệu bên ngoài.
6. SALES tính **tổng quantity × unitPriceVnd** trên các entries; metric label là **"Doanh thu (VND)"**. INVENTORY tính **tổng quantity**; label là **"Số lượng hàng"**.
7. TEXT trả đúng hai dòng: **title**, sau đó **label + ": " + value**, nối bằng **\n**, không có xuống dòng ở cuối. Không tự định dạng số theo locale.
8. JSON trả **JSON.stringify** của object **{ title, metric: { label, value } }** với thứ tự key như minh họa; không thêm thông tin về kind/format. Định dạng chuỗi được xác minh trong test.
9. Không sửa **request** hoặc **entries**, không ghi I/O, log, event hoặc cache. Lời gọi không có state giữa các lần chạy.
10. Chỉ **renderReport** và các kiểu **ReportRequest/ReportKind/ReportFormat/Entry** là bề mặt public được hỗ trợ. Những class biến thể bên trong ở bản cũ **không phải extension API**; không có subclass hoặc plugin ngoài repository phụ thuộc vào chúng.

Điều kiện số 10 là tiền đề quan trọng: nếu class cụ thể từng được export, dùng qua DI/reflection hoặc SDK, việc xóa chúng có thể là breaking change dù hàm **renderReport** vẫn cho cùng chuỗi. Mọi số tiền, nhãn và định dạng ở đây đều là **quy tắc minh họa**, không phải dữ liệu một hệ thống sản xuất thật.

### 5.1. Các kiểu dữ liệu dùng chung

~~~ts
export type ReportKind = "SALES" | "INVENTORY";
export type ReportFormat = "TEXT" | "JSON";

export type Entry = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

export type ReportRequest = Readonly<{
  title: string;
  kind: ReportKind;
  format: ReportFormat;
  entries: readonly Entry[];
}>;
~~~

Đầu vào được mô tả **readonly** ở mức TypeScript, nhưng điều đó không tự freeze object runtime hoặc ngăn caller JavaScript đưa dữ liệu sai miền. Ví dụ tập trung vào **tách hai chiều hành vi**, không âm thầm thêm validation mới hay đổi chính sách xử lý dữ liệu lỗi.

## 6. Trước refactoring: một lớp cho mỗi tổ hợp

Ở phiên bản trước, bốn class nội bộ kế thừa **ReportVariant**; mỗi class tự tính metric theo kind và xuất kết quả theo format. Ví dụ dưới là **module hoàn chỉnh**, thay thế độc lập với phiên bản sau:

~~~ts
export type ReportKind = "SALES" | "INVENTORY";
export type ReportFormat = "TEXT" | "JSON";
export type Entry = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;
export type ReportRequest = Readonly<{
  title: string;
  kind: ReportKind;
  format: ReportFormat;
  entries: readonly Entry[];
}>;

abstract class ReportVariant {
  abstract render(request: ReportRequest): string;
}

class SalesTextReport extends ReportVariant {
  render(request: ReportRequest): string {
    const revenue = request.entries.reduce(
      (sum, entry) => sum + entry.quantity * entry.unitPriceVnd,
      0
    );
    return request.title + "\nDoanh thu (VND): " + revenue;
  }
}

class SalesJsonReport extends ReportVariant {
  render(request: ReportRequest): string {
    const revenue = request.entries.reduce(
      (sum, entry) => sum + entry.quantity * entry.unitPriceVnd,
      0
    );
    return JSON.stringify({
      title: request.title,
      metric: { label: "Doanh thu (VND)", value: revenue },
    });
  }
}

class InventoryTextReport extends ReportVariant {
  render(request: ReportRequest): string {
    const totalUnits = request.entries.reduce(
      (sum, entry) => sum + entry.quantity,
      0
    );
    return request.title + "\nSố lượng hàng: " + totalUnits;
  }
}

class InventoryJsonReport extends ReportVariant {
  render(request: ReportRequest): string {
    const totalUnits = request.entries.reduce(
      (sum, entry) => sum + entry.quantity,
      0
    );
    return JSON.stringify({
      title: request.title,
      metric: { label: "Số lượng hàng", value: totalUnits },
    });
  }
}

export function renderReport(request: ReportRequest): string {
  if (request.title.length === 0) {
    throw new RangeError("EMPTY_TITLE");
  }

  switch (request.kind) {
    case "SALES":
      switch (request.format) {
        case "TEXT":
          return new SalesTextReport().render(request);
        case "JSON":
          return new SalesJsonReport().render(request);
        default:
          throw new Error("UNSUPPORTED_FORMAT");
      }

    case "INVENTORY":
      switch (request.format) {
        case "TEXT":
          return new InventoryTextReport().render(request);
        case "JSON":
          return new InventoryJsonReport().render(request);
        default:
          throw new Error("UNSUPPORTED_FORMAT");
      }

    default:
      throw new Error("UNSUPPORTED_KIND");
  }
}
~~~

**Vấn đề bảo trì đã thấy:**

- Công thức doanh thu xuất hiện trong **SalesTextReport** và **SalesJsonReport**. Công thức tổng hàng xuất hiện trong hai class INVENTORY.
- Thông tin về nhãn/định dạng xuất hiện lặp trong từng tổ hợp. Nếu đổi schema JSON, phải kiểm tra nhiều class.
- Khi thêm format CSV, có xu hướng thêm **SalesCsvReport** và **InventoryCsvReport**. Khi thêm kind RETURNS, lại phải thêm **ReturnsTextReport**, **ReturnsJsonReport** và các format khác.
- Bộ phân phối **renderReport** chọn cả hai chiều bằng switch lồng nhau. Mỗi biến thể mới làm tăng số nhánh cần rà soát.
- Để hiểu một output, người đọc phải tìm đúng class theo cặp thay vì nhìn rõ các trách nhiệm độc lập.

**Chưa thể kết luận thiết kế cũ sai hành vi.** Với hai kind và hai format, nó có thể chạy đúng và ổn định. Code smell nhắc rằng **chi phí thay đổi theo hai chiều có thể đang bị nhân lên**. Quyết định refactor nên dựa trên tần suất mở rộng thật, lỗi sửa thiếu, độ khó test và mức độc lập của hai policy.

## 7. Sau refactoring: kết hợp bộ dựng nội dung với formatter

Ta tách hai trách nhiệm:

- **MetricBuilder** nhận entries và dựng **ReportMetric** theo kind.
- **ReportFormatter** nhận **ReportView** và biểu diễn thành chuỗi theo format.

Coordinator **renderReport** thực hiện validation, chọn đúng hai thành phần và kết hợp kết quả. Các API public cũ ở mục 5.1 được giữ.

### 7.1. Một module hoàn chỉnh thay thế bản trước

~~~ts
export type ReportKind = "SALES" | "INVENTORY";
export type ReportFormat = "TEXT" | "JSON";
export type Entry = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;
export type ReportRequest = Readonly<{
  title: string;
  kind: ReportKind;
  format: ReportFormat;
  entries: readonly Entry[];
}>;

type ReportMetric = Readonly<{
  label: string;
  value: number;
}>;

type ReportView = Readonly<{
  title: string;
  metric: ReportMetric;
}>;

type MetricBuilder = (entries: readonly Entry[]) => ReportMetric;
type ReportFormatter = (view: ReportView) => string;

const metricBuilders = new Map<ReportKind, MetricBuilder>([
  ["SALES", entries => ({
    label: "Doanh thu (VND)",
    value: entries.reduce(
      (sum, entry) => sum + entry.quantity * entry.unitPriceVnd,
      0
    ),
  })],
  ["INVENTORY", entries => ({
    label: "Số lượng hàng",
    value: entries.reduce(
      (sum, entry) => sum + entry.quantity,
      0
    ),
  })],
]);

const formatters = new Map<ReportFormat, ReportFormatter>([
  ["TEXT", view =>
    view.title + "\n"
      + view.metric.label + ": " + view.metric.value
  ],
  ["JSON", view => JSON.stringify({
    title: view.title,
    metric: {
      label: view.metric.label,
      value: view.metric.value,
    },
  })],
]);

export function renderReport(request: ReportRequest): string {
  if (request.title.length === 0) {
    throw new RangeError("EMPTY_TITLE");
  }

  const buildMetric = metricBuilders.get(request.kind);
  if (buildMetric === undefined) {
    throw new Error("UNSUPPORTED_KIND");
  }

  const format = formatters.get(request.format);
  if (format === undefined) {
    throw new Error("UNSUPPORTED_FORMAT");
  }

  const metric = buildMetric(request.entries);
  return format({ title: request.title, metric });
}
~~~

**Điều được cải thiện:**

1. SALES và INVENTORY chỉ quyết định **công thức + nhãn chỉ số**. Chúng không biết format.
2. TEXT và JSON chỉ quyết định **cách biểu diễn ReportView**. Chúng không biết kind.
3. Với một kind mới nhưng cùng hợp đồng metric, có thể thêm builder mà không sửa formatter.
4. Với format mới biểu diễn được ReportView, có thể thêm formatter mà không sửa builder.
5. **renderReport** là nơi phối hợp rõ ràng và giữ thứ tự **title → kind → format → tính metric → định dạng** như hợp đồng.
6. Không còn các subclass theo từng cặp kind–format. Module sử dụng **composition ở mức hàm**, không bắt buộc tạo class cho mỗi policy.

**Điều giữ nguyên:** chữ ký, giá trị, nhãn, JSON key, newline, lỗi và thứ tự validation của API public. **Map** chỉ được dùng như bảng đăng ký nội bộ, không export để caller sửa; **Map.get** trả undefined khi key không tồn tại nên ranh giới runtime vẫn ném đúng lỗi trước khi xử lý entries.

### 7.2. Vì sao dùng hàm thay vì hai phân cấp class mới?

Composition không bắt buộc “cái gì cũng là object class”. Hàm là một giá trị có thể truyền, chọn và kết hợp. Ở đây hai policy thuần, không có state hoặc dependency của từng instance, nên:

~~~text
metricBuilders: kind -> function(entries) -> metric
formatters:      format -> function(view) -> string
~~~

đủ diễn đạt ý nghĩa. Nếu mỗi policy có cấu hình, dependency, cache riêng hoặc vòng đời, **object có interface rõ** có thể phù hợp hơn. Chỉ thêm constructor, factory, DI container khi có nhu cầu được xác minh.

### 7.3. Composition không tự động loại trừ mọi lỗi

Một formatter có thể vô ý bỏ metric hoặc thêm default sai. Một builder có thể dùng sai đơn vị. Coordinator có thể chọn policy sai key. Vì vậy lợi ích chính ở đây là **tách trách nhiệm và giảm điểm sửa**, chứ không phải tự bảo đảm tính đúng. Test hợp đồng vẫn cần thiết.

## 8. Kiểm thử hợp đồng trước và sau

Bộ test Vitest này được viết từ đặc tả mục 5, sử dụng **chỉ API public** và có thể chạy với từng phiên bản ở mục 6 hoặc mục 7. Nó không phụ thuộc tên class nội bộ.

~~~ts
import { describe, expect, it } from "vitest";
import {
  renderReport,
  type Entry,
  type ReportRequest,
  type ReportKind,
  type ReportFormat,
} from "./report";

const entries: readonly Entry[] = Object.freeze([
  Object.freeze({
    sku: "A",
    quantity: 2,
    unitPriceVnd: 50_000,
  }),
  Object.freeze({
    sku: "B",
    quantity: 3,
    unitPriceVnd: 10_000,
  }),
]);

function input(
  kind: ReportKind,
  format: ReportFormat,
  title: string
): ReportRequest {
  return { kind, format, title, entries };
}

describe("renderReport public contract", () => {
  it("giữ kết quả SALES TEXT và thứ tự hai dòng", () => {
    expect(renderReport(input("SALES", "TEXT", "Tháng 12")))
      .toBe("Tháng 12\nDoanh thu (VND): 130000");
  });

  it("giữ SALES JSON với key và value đúng", () => {
    expect(renderReport(input("SALES", "JSON", "Tháng 12")))
      .toBe('{"title":"Tháng 12","metric":{"label":"Doanh thu (VND)","value":130000}}');
  });

  it("giữ INVENTORY ở cả TEXT và JSON", () => {
    expect(renderReport(input("INVENTORY", "TEXT", "Kho")))
      .toBe("Kho\nSố lượng hàng: 5");
    expect(renderReport(input("INVENTORY", "JSON", "Kho")))
      .toBe('{"title":"Kho","metric":{"label":"Số lượng hàng","value":5}}');
  });

  it("giữ giá trị 0 khi không có entries", () => {
    const request: ReportRequest = {
      title: "Rỗng",
      kind: "SALES",
      format: "TEXT",
      entries: [],
    };
    expect(renderReport(request))
      .toBe("Rỗng\nDoanh thu (VND): 0");
  });

  it("kiểm tra title trước cả kind và format", () => {
    const request = {
      title: "",
      kind: "OTHER" as ReportKind,
      format: "XML" as ReportFormat,
      entries,
    };
    expect(() => renderReport(request))
      .toThrow(new RangeError("EMPTY_TITLE"));
  });

  it("kiểm tra kind trước format khi cả hai sai", () => {
    const request = {
      title: "Hợp lệ",
      kind: "OTHER" as ReportKind,
      format: "XML" as ReportFormat,
      entries,
    };
    expect(() => renderReport(request))
      .toThrow(new Error("UNSUPPORTED_KIND"));
  });

  it("ném đúng lỗi khi format không được hỗ trợ", () => {
    const request = input(
      "SALES",
      "XML" as ReportFormat,
      "Tháng 12"
    );
    expect(() => renderReport(request))
      .toThrow(new Error("UNSUPPORTED_FORMAT"));
  });

  it("không sửa dữ liệu đầu vào hoặc giữ state giữa các lượt", () => {
    const request = Object.freeze(
      input("INVENTORY", "TEXT", "Kho")
    );
    const first = renderReport(request);
    const second = renderReport(
      input("SALES", "TEXT", "Tháng 12")
    );

    expect(first).toBe("Kho\nSố lượng hàng: 5");
    expect(second).toBe("Tháng 12\nDoanh thu (VND): 130000");
    expect(renderReport(request)).toBe(first);
    expect(entries[0]).toEqual({
      sku: "A",
      quantity: 2,
      unitPriceVnd: 50_000,
    });
  });
});
~~~

**Những điều test bảo vệ:** bốn cặp kind–format hiện hữu, giá trị chính xác, hợp đồng JSON, kết quả khi đầu vào trống, phân biệt ba lỗi và thứ tự ưu tiên của chúng, việc không sửa input hoặc giữ state giữa lời gọi. Việc cố ý ép kiểu cho **"OTHER"/"XML"** chỉ nhằm thử giá trị runtime không thuộc union, không phải cách nên xử lý dữ liệu không tin cậy trong production.

**Giới hạn:** test này không chứng minh mọi formatter tương lai đúng; nếu thêm CSV cần test contract CSV mới. Những khối code chỉ phục vụ bài học, **không khẳng định chúng đã được chạy trong repository**. STEP 4 chỉ viết nội dung; kiểm tra học thuật/chạy ví dụ được thực hiện ở bước chất lượng riêng.

## 9. Thêm chiều mới mà không sửa chiều còn lại

Hai tình huống sau minh họa **lợi ích thiết kế**, không phải các thay đổi bắt buộc triển khai ngay. Chúng mở rộng hợp đồng, vì thế phải được xem như **tính năng mới với test riêng**, không gộp vào việc chứng minh refactoring ở mục 7.

### 9.1. Thêm một loại báo cáo

Giả sử business xác nhận một loại **RETURNS** có công thức tổng số đơn vị hàng trả lại và cũng dùng **ReportView**:

~~~ts
// Minh họa bổ sung cho kiểu ReportKind và registry:
// type ReportKind = "SALES" | "INVENTORY" | "RETURNS";
const returnsBuilder: MetricBuilder = entries => ({
  label: "Số lượng hoàn trả",
  value: entries.reduce(
    (sum, entry) => sum + entry.quantity,
    0
  ),
});

// Đăng ký trong module tại vị trí khởi tạo registry:
// metricBuilders.set("RETURNS", returnsBuilder);
~~~

Trong ví dụ này, TEXT và JSON formatter **không cần sửa** vì vẫn chỉ đọc **ReportView**. Nếu RETURNS có dữ liệu âm, nhiều chỉ số, thông tin lý do hoàn trả hoặc sơ đồ riêng, cần thiết kế metric/model cho đúng thay vì ép tất cả thành một số.

### 9.2. Thêm định dạng mới

Giả sử người dùng muốn CSV gồm header và một dòng dữ liệu:

~~~ts
function csvCell(value: string): string {
  // Escape dấu nháy kép và bao giá trị bằng cặp nháy kép.
  return '"' + value.replace(/"/g, '""') + '"';
}

const csvFormatter: ReportFormatter = view =>
  "title,label,value\n"
    + csvCell(view.title) + ","
    + csvCell(view.metric.label) + ","
    + view.metric.value;

// Khi thêm "CSV" vào ReportFormat trong phiên bản tính năng mới:
// formatters.set("CSV", csvFormatter);
~~~

**Đoạn này chỉ minh họa chỗ cắm**, không phải implementation CSV sẵn sàng cho production. Helper **csvCell** xử lý cách trích dẫn field cơ bản (dấu phẩy, dấu nháy kép và xuống dòng), nhưng vẫn cần đặc tả về encoding, dấu kết thúc dòng, nhiều bản ghi, test CSV parser thực tế và phòng ngừa formula injection khi mở bằng spreadsheet. Chỉ khi các yêu cầu ấy đã rõ mới nên đưa format mới vào production.

Sau khi thêm CSV, các builder SALES/INVENTORY không cần biết CSV **nếu contract ReportView vẫn đủ dữ liệu**. Một thay đổi format có thể chỉ chạm formatter và test mới; đó chính là cách xác minh hai trục đang tách nhau.

## 10. Composition, Strategy và Bridge: liên hệ nhưng không đồng nhất

Ba khái niệm thường xuất hiện khi sửa phân cấp song song:

- **Composition:** một đối tượng hoặc một hàm điều phối **giữ/tham chiếu các collaborator** thay vì phụ thuộc vào một nhánh kế thừa biểu diễn mọi tổ hợp.
- **Strategy:** đóng gói **một hành vi có thể thay thế**, thường với một interface/hàm chung; ví dụ MetricBuilder SALES/INVENTORY.
- **Bridge:** tách **abstraction** và **implementation** thành hai chiều có thể phát triển độc lập, liên kết qua một tham chiếu thay vì một cây subclass chứa mọi tổ hợp.

Trong ví dụ báo cáo, **renderReport** kết hợp một MetricBuilder và một ReportFormatter; đây là **composition dùng các hàm chiến lược**. Nó thể hiện mục tiêu gần với **Bridge** là tách hai trục, nhưng không cần tạo chính xác các class “Abstraction/Implementor” để được lợi ích ấy.

### 10.1. Khi cần object thật sự thay vì hàm

Một hệ thống có exporter kết nối tới nơi lưu trữ hoặc có formatter được cấu hình theo locale có thể dùng interface:

~~~ts
type ReportView = Readonly<{
  title: string;
  metric: Readonly<{ label: string; value: number }>;
}>;

interface ReportFormatter {
  format(view: ReportView): string;
}

class TextFormatter implements ReportFormatter {
  format(view: ReportView): string {
    return view.title + "\n"
      + view.metric.label + ": " + view.metric.value;
  }
}

class ReportPresenter {
  constructor(private readonly formatter: ReportFormatter) {}

  present(view: ReportView): string {
    return this.formatter.format(view);
  }
}
~~~

**Đây là sơ đồ kiến trúc độc lập, không phải phần nối tiếp để biên dịch chung với module mục 7**: kiểu **ReportView/ReportFormatter** đã được khai báo lại để snippet tự chứa. Với một lớp kết hợp instance có state, cần làm rõ **scope**, quyền ghi, lifecycle và thread safety. DI container không tự làm shared mutable state an toàn.

### 10.2. Có cần tạo m × n object không?

Không. Với **m builders** và **n formatters** có thể tái sử dụng, thiết kế này thường chỉ phải triển khai **m+n policy**, cộng một phần điều phối chung. Nhưng **m+n** là phép đếm của *những policy độc lập trong mô hình giả định*; nếu các cặp có logic riêng hoặc API cần wrapper cho từng kết hợp, số thành phần thực có thể tăng. Điều cần đo là **đường thay đổi** và **mức độc lập**, không chỉ phép đếm class.

## 11. Hai phân cấp một-một: khi nào chuyển sang delegation?

Trở lại ví dụ hai phân cấp:

~~~ts
abstract class Report {}
class SalesReport extends Report {}
class InventoryReport extends Report {}

abstract class Exporter {}
class SalesExporter extends Exporter {}
class InventoryExporter extends Exporter {}
~~~

Nếu **SalesExporter** chỉ biết đọc đúng **SalesReport** và **InventoryExporter** chỉ biết đọc đúng **InventoryReport**, thêm **ReturnsReport** thường kéo theo **ReturnsExporter**. Có thể cân nhắc đặt khả năng dựng **ReportView** phía báo cáo, còn exporter nhận một **ReportView** chung:

~~~ts
type ReportView = Readonly<{
  title: string;
  metric: Readonly<{ label: string; value: number }>;
}>;

interface ReportSource {
  buildView(): ReportView;
}

interface ReportOutput {
  render(view: ReportView): string;
}

class ReportPipeline {
  constructor(
    private readonly source: ReportSource,
    private readonly output: ReportOutput
  ) {}

  render(): string {
    return this.output.render(this.source.buildView());
  }
}
~~~

Với thiết kế này, thêm một loại **ReportSource** không bắt buộc có **Exporter** cùng tên; thêm một loại **ReportOutput** cũng không buộc thay **ReportSource**. **ReportPipeline** chỉ phối hợp hai hợp đồng nhỏ.

Đây là **ví dụ riêng về delegation**, không phải thay thế drop-in cho API mục 5. Nếu kiểu **Report** và **Exporter** cũ là public hoặc có subclass ngoài repository, cần một facade/adapter tương thích hoặc migration theo version. Không xóa hai hệ phân cấp đã công bố chỉ vì code nội bộ vừa chuyển thành composition.

## 12. Bảo toàn hợp đồng khi chuyển từ inheritance sang composition

Thay cấu trúc class có thể tác động nhiều hơn kết quả cuối cùng:

| Điều có thể quan sát | Rủi ro khi refactor | Cách kiểm chứng |
| --- | --- | --- |
| **Tên class, constructor, method** | Caller không còn tạo được subclass cũ | Inventory public API, compile consumer, adapter/version |
| **Subtype identity** | **instanceof SalesTextReport** không còn đúng | Nếu thuộc hợp đồng, cần giữ lớp wrapper hoặc migration |
| **Dispatch/override** | Hook protected không còn được gọi đúng lúc | Test extension point và subclass bên ngoài |
| **Giá trị trả về** | Nhãn, phép tính, làm tròn, đơn vị khác | Test contract từ đặc tả |
| **JSON/wire shape** | Thứ tự key, tên property, null khác | Test serialization thực ở boundary |
| **Lỗi** | Phép chọn format chạy trước kind hoặc lỗi bị nuốt | Test cả hai đầu vào sai, loại/message lỗi |
| **Thứ tự side effect** | Formatter tạo I/O, gọi thêm/ít lần | Test event, audit, transaction/call order |
| **State/lifetime** | Strategy singleton giữ dữ liệu request trước đây nằm ở instance riêng | Scope/callback/concurrency tests khi cần |
| **Object identity** | Từ object cache sang tạo snapshot mới | Test reference nếu caller dựa vào identity |
| **Hiệu năng** | Tạo nhiều object/serialize nhiều lần | Benchmark workload đại diện khi nhạy cảm |
| **Dữ liệu ngoài miền** | Bảng chọn trả undefined hoặc chọn default khác | Runtime validation, error contract |

Trong bài, ta **giữ public function** nên không cần adapter cho bốn class nội bộ giả định. Nếu library thật có những class được export, một thay đổi như xóa class hoặc đổi chữ ký protected **không còn là refactoring hoàn toàn tương thích**. Phải phân loại là thay đổi API và xử lý riêng.

### 12.1. Thứ tự validation cũng là hành vi

Trong ví dụ, khi **title rỗng**, **kind sai** và **format sai**, cả hai bản đều ném **EMPTY_TITLE**. Khi title đúng nhưng kind và format sai, lỗi **UNSUPPORTED_KIND** xuất hiện trước. Nếu builder hoặc formatter tạo I/O/side effect lúc khởi tạo, di chuyển điểm chọn cũng có thể thay thứ tự và số lần hoạt động đó. Với phiên bản thuần trong bài, các registry chỉ giữ hàm và không làm I/O.

### 12.2. Không “sửa luôn” lỗi miền đầu vào trong PR tái cấu trúc

Ở ví dụ ta giả định entries đã được chuẩn hóa và tổng không tràn kiểu số an toàn. Nếu production nhận trực tiếp JSON, cần kiểm tra quantity, giá tiền, danh sách và giới hạn tổng. Tuy nhiên, **bổ sung validation mới có thể thay đổi loại hoặc thời điểm lỗi**, nên cần yêu cầu, test và review riêng thay vì giấu trong PR “Replace Inheritance with Delegation”.

## 13. Dấu hiệu hai chiều không thật sự độc lập

Đôi khi mô hình tách trục nghe có vẻ đẹp nhưng không đúng nghiệp vụ:

1. **Một số loại nội dung chỉ cho phép một format** vì quy định pháp lý hoặc bảo mật.
2. **Một format cần dữ liệu đặc thù** (ví dụ HTML với liên kết tương tác, PDF với chữ ký), trong khi model chung không có dữ liệu ấy.
3. **Thứ tự và tác dụng phụ phụ thuộc từng cặp**: báo cáo tài chính dạng PDF phải ký số, còn text chỉ dùng kiểm tra nội bộ.
4. **Khác quyền truy cập**: JSON nội bộ có thông tin chi tiết còn text công khai phải ẩn dữ liệu.
5. **Có chiến lược theo cả hai trục**: ví dụ cách làm tròn cho SALES trong một định dạng cụ thể do contract bên ngoài yêu cầu.
6. **Hai trục thực ra luôn biến đổi cùng nhau** theo một gói sản phẩm hay một protocol đã được công bố.

Khi đó có thể:

- Giữ một số **special-case được đặt tên** ở ranh giới phối hợp thay vì giấu trong formatter chung.
- Tách thành **mô hình kết quả phong phú hơn** khi các loại nội dung thực sự có cấu trúc chung mở rộng được.
- Dùng **policy cho tổ hợp cụ thể** khi đó là điều kiện thật của miền, nhưng không buộc mọi cặp đều có policy.
- Giữ hai API khác nhau nếu mục tiêu bảo mật, thời gian hoặc lifecycle khác.
- Duy trì kế thừa có contract rõ khi đó là cách biểu đạt ít phức tạp hơn.

**Không đánh đồng “trục có thể độc lập” với “mọi tổ hợp được phép”.** Ví dụ một dịch vụ có thể hỗ trợ nhiều loại dữ liệu và nhiều loại định dạng, nhưng chỉ một tập con cặp **kind × format** hợp lệ. Nếu cần, một **ma trận khả năng hỗ trợ** có chủ sở hữu và test sẽ rõ hơn việc cho phép mọi cặp vô điều kiện.

## 14. State, dependency và xử lý đồng thời khi ghép object

Trong code thuần mục 7, hai registry chứa **hàm không giữ trạng thái** nên mỗi lời gọi độc lập. Với hệ thống thật, mỗi policy có thể chứa state:

~~~ts
class UnsafeFormatter {
  private currentTitle = "";

  async format(
    view: ReportView,
    pause: () => Promise<void>
  ): Promise<string> {
    this.currentTitle = view.title;
    await pause();
    return this.currentTitle;
  }
}
~~~

Nếu cùng **UnsafeFormatter** được chia sẻ cho nhiều request, lời gọi A đặt title A rồi chờ, lời gọi B đặt title B; A có thể trả B. **Composition không tự giải quyết shared mutable state**. Cần xác định **đầu vào thuộc mỗi lần gọi** hay **thuộc instance**, chọn lifecycle phù hợp và test interleaving khi có await/callback.

Một phương án đúng cho title theo lần gọi:

~~~ts
class StatelessFormatter {
  async format(
    view: ReportView,
    pause: () => Promise<void>
  ): Promise<string> {
    await pause();
    return view.title;
  }
}
~~~

**Ví dụ này giả định ReportView là dữ liệu ổn định trong lúc gọi**; type **Readonly** chỉ bảo vệ ở compile time, không chặn một tham chiếu khác sửa object runtime. Với đối tượng phức tạp, có thể cần snapshot hoặc quyền sở hữu rõ. Khi một formatter thực hiện I/O, còn có rủi ro lỗi/retry/cancellation và transaction phải xem xét riêng.

### 14.1. Dependency Injection không phải điều kiện bắt buộc

Một ứng dụng có thể chọn hai strategy tại composition root và truyền cho coordinator qua constructor. Điều đó giúp test thay thế collaborator dễ hơn nếu có I/O hoặc policy có nhiều implementation thực. Nhưng tạo một DI container toàn hệ thống chỉ để thay bốn class báo cáo bằng hai tập hàm thuần có thể là **quá mức**.

## 15. Chẩn đoán phân cấp song song trong codebase

### 15.1. Đi từ thay đổi thực tế, không chỉ tên class

Tìm những commit khi thêm **một loại** phải thêm lớp tương ứng ở phân cấp khác. Kiểm tra liệu code chứa mapping cứng **typeA → typeB**, cast theo subtype, switch đôi hoặc class tên ghép theo hai chiều.

Ví dụ lệnh **ripgrep minh họa**, không phải kết quả đã quét repository:

~~~bash
rg -n "extends |implements |abstract class " src
rg -n "SalesText|SalesJson|InventoryText|InventoryJson" src
rg -n "instanceof |switch\s*\(|case " src
rg -n "ReportExporter|ReportFormatter|ReportVariant" src
~~~

Kết quả tìm kiếm chỉ tạo ứng viên. Các lớp được tạo động qua DI, registry, reflection hoặc plugin có thể không xuất hiện đầy đủ. Tên giống nhau không đủ chứng minh coupling; phải đọc contract, call graph và lịch sử thay đổi.

### 15.2. Lập ma trận trách nhiệm

| Thành phần | Trục nội dung | Trục định dạng | Khả năng đổi khi thêm một report kind |
| --- | --- | --- | --- |
| **SalesTextReport** cũ | Có | Có | Có thể phải tạo thêm class kết hợp |
| **SalesJsonReport** cũ | Có | Có | Có thể phải tạo thêm class kết hợp |
| **SalesMetricBuilder** mới | Có | Không | Thêm/sửa builder phù hợp |
| **InventoryMetricBuilder** mới | Có | Không | Không cần sửa khi SALES thay công thức |
| **TextFormatter** mới | Không | Có | Không cần sửa nếu ReportView giữ contract |
| **JsonFormatter** mới | Không | Có | Không cần sửa nếu ReportView giữ contract |
| **renderReport** | Chọn và phối hợp | Chọn và phối hợp | Có thể thêm registration/enum, không nhúng thuật toán |

Các từ **có thể** và **nếu** quan trọng: một contract công khai đặc thù có thể làm việc bổ sung một kind hoặc format kéo theo nhiều thay đổi hợp lệ. Không nên xem mọi thay đổi nhiều file là smell.

### 15.3. Hỏi các reviewer và người sở hữu nghiệp vụ

Khi thêm kind, có cần business chấp thuận từng format riêng không? Các policy có cùng lifecycle không? Ai giữ contract JSON/CSV? Có plugin bên ngoài dùng subclass không? Đây là các câu hỏi mà công cụ phân tích mã tĩnh không thể tự trả lời.

## 16. Chỉ số và bằng chứng hỗ trợ quyết định

| Chỉ số/bằng chứng | Giúp đánh giá điều gì? | Giới hạn |
| --- | --- | --- |
| Số subclass theo tổ hợp **m × n** | Mức nhân bản cấu trúc do hai trục | Không phản ánh độ khó hay chất lượng của từng policy |
| Số lần thêm class ở phân cấp B khi thêm A | Mức “đi đôi” giữa các hierarchy | Có thể là contract bắt buộc theo protocol |
| Số nhánh chọn cặp type | Rủi ro sửa thiếu khi thêm biến thể | Một tập cặp hợp lệ hạn chế có thể cần mapping |
| Số chỗ lặp cùng công thức | **Duplicate Code** và chi phí đổi chính sách | Hai công thức giống cú pháp có thể có owner khác |
| Số file sửa khi thêm một kind/format | Khả năng phát triển độc lập | Một tính năng xuyên tầng hợp lệ vẫn sửa nhiều file |
| Lỗi thiếu một cặp khi deploy | Bằng chứng trực tiếp về maintenance risk | Không có bug được báo không chứng minh an toàn |
| Số test phải lặp cho từng tổ hợp | Có thể kiểm thử chung theo hợp đồng | Từng cặp có yêu cầu riêng vẫn cần test riêng |
| Tần suất thay policy content/format | Tính độc lập của lý do thay đổi | Lịch sử ngắn chưa phản ánh thay đổi tương lai |
| Thời gian review một thay đổi tương đương | Độ dễ bảo trì thực tế | Phụ thuộc độ khó, người thực hiện và quy mô |
| Allocation/latency sau composition | Chi phí runtime mới | Cần benchmark phù hợp nếu nhạy hiệu năng |

**Không tối ưu một chỉ số duy nhất** như “giảm số subclass” hoặc “giảm số dòng”. Một interface chung buộc mọi formatter kiểm tra kind rồi xử lý hàng chục ngoại lệ có thể khiến hệ thống **khó bảo trì hơn** dù số class ít hơn.

## 17. Quy trình refactoring an toàn từng bước

1. **Mô tả smell bằng một thay đổi cụ thể.** Ví dụ “thêm RETURNS đòi thêm ReturnsText và ReturnsJson, sửa switch đôi và sao chép công thức”.
2. **Vẽ hai trục biến thiên.** Trục nào là nội dung nghiệp vụ, trục nào là định dạng, vận chuyển, nguồn dữ liệu hay chiến lược tính toán?
3. **Kiểm tra tính độc lập.** Tự hỏi thêm một biến thể của trục A có thể giữ nguyên B không; tìm phản chứng về quy định/cặp không tương thích.
4. **Xác định contract chung.** Chọn model hoặc interface trung gian thể hiện đúng giá trị, null, đơn vị và quyền truy cập.
5. **Ghi public/extension surface.** Class constructor, subtype, hook protected, JSON schema, config, plugin và service locator có được consumer dùng không?
6. **Thiết lập characterization/contract tests.** Test các tổ hợp hiện hữu, lỗi, thứ tự validation, side effect và identity quan trọng.
7. **Trích một chiều trước.** Có thể đưa công thức SALES/INVENTORY về builder riêng rồi giữ lớp cũ gọi builder để giảm duplication mà chưa đổi API.
8. **Tách chiều thứ hai.** Đưa TEXT/JSON về formatter chung nhận model; giới hạn điều kiện lựa chọn ở composition root/coordinator.
9. **Giữ adapter khi cần.** Nếu các class cũ public, cho chúng ủy quyền sang composition với hành vi tương thích; không xóa ngay.
10. **Thử thêm một biến thể có kiểm soát.** Trong review, mô phỏng bổ sung một kind hoặc format; kiểm tra thay đổi còn bị nhân lên không.
11. **Chạy test và kiểm tra tích hợp ở dự án thật.** Với I/O, kiểm tra lỗi, transaction, retry, concurrency; nếu API public, test consumer/version.
12. **Đo lợi ích và chi phí.** Một loại mới có ít điểm sửa hơn, test rõ hơn không? Có tạo registry/factory và model quá trừu tượng không?

Sơ đồ quyết định:

~~~text
          Thêm subclass A phải thêm subclass B?
                          |
                          v
             Tìm hai lý do thay đổi
                          |
                +---------+---------+
                |                   |
         Thay đổi độc lập       Có ràng buộc cặp
                |                   |
                v                   v
          Thiết kế contract     Ghi ma trận cặp hợp lệ,
          dữ liệu/hành vi chung  giữ phần chuyên biệt
                |
                v
           Composition / Strategy
                |
                v
          Facade nếu API cũ public
                |
                v
           Contract tests + review
~~~

## 18. Liên hệ với các code smell khác

| Code smell | Cách phân cấp song song có thể góp phần tạo ra | Hướng kiểm chứng và xử lý |
| --- | --- | --- |
| **Long Method** | Coordinator có switch lồng kind/format và nhiều logic nội dung/format | Tách các phép biến đổi có contract riêng; không chuyển cả Long Method vào lambda lớn |
| **Large Class** | Lớp cha chứa hầu hết chính sách cho mọi report/format | Xem lý do thay đổi, tách collaborator theo trách nhiệm thật |
| **Duplicate Code** | Công thức SALES và logic JSON bị sao chép qua nhiều subclass tổ hợp | Chỉ trích phần thực sự cùng hợp đồng, không gom chính sách độc lập |
| **Feature Envy** | Formatter đọc nhiều chi tiết của subclass report để biết cách xuất | Chọn ReportView/DTO có nghĩa tại boundary hoặc di chuyển hành vi theo owner |
| **Shotgun Surgery** | Thêm một kind bắt sửa lớp renderer, exporter, factory và test ở nhiều phân cấp | Giảm mapping chéo bằng composition và registration tập trung |

Phân cấp song song còn liên quan đến **Inappropriate Inheritance** nếu subtype tồn tại chỉ để tái dùng code hoặc override bỏ chức năng của base, và **Inappropriate Intimacy** nếu các lớp ở hai hierarchy dùng cast/field protected để hiểu nhau. Không nhất thiết một lời giải composition xử lý hết các smell đó; phải xác minh nguyên nhân ở từng ranh giới.

## 19. Sai lầm phổ biến khi thay kế thừa bằng composition

**Tách thành hai interface nhưng vẫn switch hai chiều bên trong.** Nếu **TextFormatter** tự kiểm tra SALES/INVENTORY và **JsonFormatter** cũng làm vậy, thêm kind vẫn phải sửa mọi formatter; coupling chỉ đổi chỗ.

**Nhét mọi thứ vào một ReportView quá chung.** Một object có hàng chục field tùy chọn và cờ loại báo cáo có thể tạo nhiều trạng thái vô nghĩa. Nếu dữ liệu khác cấu trúc thật, hãy thiết kế các nhóm model hợp lý.

**Tạo class riêng cho từng hàm thuần.** Khi một phép tính chỉ cần entries và không có state/dependency, hàm thuần có thể đơn giản và dễ test hơn một hệ phân cấp Strategy mới.

**Xóa các class công khai vì renderReport vẫn tồn tại.** Consumer có thể dùng constructor, **instanceof**, subclass, reflection hoặc plugin. Phải tìm phạm vi hỗ trợ và giữ wrapper/version khi cần.

**Cho rằng mọi cặp đều tương thích.** Có trường hợp một format bị cấm với một kind hoặc cần quyền truy cập khác; không dùng cartesian product như một giả định pháp lý.

**Đổi format JSON vô tình.** Thứ tự và tên key, cách biểu diễn null/undefined, cấu trúc lồng nhau hoặc giá trị định dạng có thể là contract.

**Đổi thứ tự lỗi khi chọn strategy.** Khi title, kind và format đều sai, API có thể cam kết lỗi đầu tiên cụ thể. Lookup và validation mới phải giữ hành vi hoặc thay có chủ đích.

**Biến policy thành singleton mutable.** Nếu builder giữ **currentReportId** hoặc formatter giữ **currentLocale** thuộc request, lời gọi khác có thể ghi đè. Composition cần đúng ownership và lifecycle.

**Dùng DI container cho bài toán nhỏ không có dependency thật.** Tăng số tầng cấu hình, khó debug và rủi ro registry không cần thiết.

**Tự thêm validation/làm tròn trong cùng refactor.** Việc kiểm tra chặt dữ liệu có thể đúng nhưng thay lỗi và kết quả; cần tách khỏi thay đổi cấu trúc.

**Đo thành công bằng số class giảm.** Kết quả cần là ít hiểu biết chéo hơn, khả năng thêm biến thể đúng hợp đồng tốt hơn và test dễ hơn, không đơn thuần ít dòng.

## 20. Bài tập tình huống

### Tình huống A — Thêm loại báo cáo

Một hệ thống có **SalesText**, **SalesJson**, **InventoryText**, **InventoryJson**. Yêu cầu mới thêm **Returns** với cùng cấu trúc metric **label/value** và phải xuất cả TEXT lẫn JSON.

**Câu hỏi:** Hai chiều biến thiên là gì? Composition sẽ thay đổi bao nhiêu nơi về mặt trách nhiệm?

**Gợi ý:** Nội dung báo cáo và định dạng. Thêm một builder RETURNS và khai báo kind, test policy và tích hợp; các formatter có thể giữ nguyên nếu ReportView chung đúng hợp đồng. Không cần ReturnsText và ReturnsJson chỉ để lặp logic.

### Tình huống B — Format có quy tắc riêng theo kind

Hệ thống tài chính chỉ cho phép một loại báo cáo được xuất PDF có chữ ký; báo cáo khác được phép CSV không ký. Nhóm muốn mọi cặp kind × format tự động khả dụng.

**Câu hỏi:** Giả định độc lập nào chưa đúng?

**Gợi ý:** Tập cặp được phép và side effect ký số thuộc hợp đồng. Cần ma trận khả năng hỗ trợ, policy bảo mật và test; không dùng composition để bỏ điều kiện nghiệp vụ.

### Tình huống C — Hai hierarchy một-một

Mỗi lần tạo **PremiumInvoice extends Invoice**, nhóm cũng phải thêm **PremiumInvoiceSerializer extends InvoiceSerializer**. Serializer cast về đúng subclass để đọc dữ liệu.

**Câu hỏi:** Có dấu hiệu nào cho thấy phụ thuộc song song? Hướng thử nghiệm là gì?

**Gợi ý:** Cặp subtype được thêm cùng nhau và cast sang type cụ thể. Thử một DTO/contract serialization chung đủ thông tin hoặc delegation qua interface hẹp. Kiểm tra schema, identity và consumer subclass cũ trước khi chuyển.

### Tình huống D — Public subclass đã được plugin sử dụng

Một SDK export **SalesJsonReport** cho plugin override **render()**. Nhóm nội bộ muốn xóa class sau khi tạo **renderReport** mới.

**Câu hỏi:** Đây có còn là refactoring tương thích không?

**Gợi ý:** Không chắc; plugin dùng class/hook public. Cần contract test extension point, wrapper giữ hành vi hoặc migration/versioning. API function mới không tự thay thế subtype identity.

### Tình huống E — Formatter giữ state toàn cục

**JsonFormatter** là singleton và có field **currentTenantId**, được gán trước mỗi lần render async. Hai request dùng cùng instance.

**Câu hỏi:** Composition đã loại trừ rủi ro chưa?

**Gợi ý:** Chưa. Tenant ID thuộc từng request, nên có thể bị xen kẽ qua await. Truyền context theo lời gọi hoặc chọn đúng scope, kiểm thử interleaving và ranh giới dữ liệu.

### Tình huống F — Một số kiểu dữ liệu không cùng cấu trúc

SalesReport có một metric, InventoryReport có bảng 100 dòng, ForecastReport có biểu đồ và nhiều khoảng tin cậy. Nhóm muốn ép tất cả thành **{label, value}**.

**Câu hỏi:** Rủi ro của abstraction chung là gì?

**Gợi ý:** Mất dữ liệu, nhiều field optional và các nhánh đặc biệt trong formatter. Có thể cần các loại ReportView theo khả năng hoặc nhóm hợp đồng riêng. Tách trục phải dựa trên mô hình dữ liệu thật.

### Tình huống G — Không có lịch sử mở rộng

Một module nội bộ đã có duy nhất **SingleReport** và **TextFormatter**, không có yêu cầu format khác. Reviewer đề xuất tạo Bridge, 12 interface và plugin registry.

**Câu hỏi:** Có bằng chứng cho sự phức tạp ấy chưa?

**Gợi ý:** Chưa. Có thể giữ code hiện tại và đặt ranh giới rõ nếu rủi ro thực có mặt; không xây framework cho các biến thể chỉ được suy đoán.

### Tình huống H — Lỗi sau khi đổi thứ tự validation

API cũ ném **EMPTY_TITLE** trước **UNSUPPORTED_KIND**. Bản mới chọn strategy theo kind trước rồi mới validate title.

**Câu hỏi:** Vì sao test happy path không đủ và cần sửa gì?

**Gợi ý:** Caller nhận exception khác khi nhiều điều kiện sai. Viết test cho title rỗng và kind sai cùng lúc, bảo vệ thứ tự theo hợp đồng; không gộp đổi policy error vào refactoring thuần.

## 21. Checklist trước khi áp dụng object composition

1. **Triệu chứng:** Có việc thêm một subtype bắt buộc thêm subtype tương ứng ở phân cấp khác không?
2. **Hai trục:** Có chỉ rõ hai lý do thay đổi độc lập, hay chỉ đặt hai tên cho một khái niệm?
3. **Thay đổi thật:** Lịch sử commit, bug sửa thiếu và roadmap có ủng hộ tách trục không?
4. **Tập tổ hợp:** Mọi cặp có hợp lệ không? Cặp nào bị hạn chế bởi bảo mật, pháp lý hoặc policy?
5. **Model chung:** Có một ReportView/contract biểu diễn đủ thông tin mà không cần rất nhiều cờ tùy chọn không?
6. **Owner:** Thành phần nào sở hữu công thức, thành phần nào sở hữu định dạng, ai chịu trách nhiệm phối hợp?
7. **Giải pháp nhỏ nhất:** Hàm thuần, object Strategy, Bridge, delegation hay giữ nguyên là vừa đủ?
8. **API công khai:** Có constructor, subclass, method protected, identity, JSON schema hoặc plugin được hỗ trợ không?
9. **Kết quả:** Giá trị, làm tròn, đơn vị, nhãn, thứ tự, format và null có được giữ?
10. **Lỗi:** Thứ tự validation, exception type/message và side effect khi thất bại có tương thích?
11. **Vòng đời:** Builder/formatter có state theo request, cache, I/O hoặc điều kiện async không?
12. **Test:** Có contract test cho mọi cặp hiện hữu, lỗi, empty input và compatibility ngoài repository khi cần?
13. **Chi phí:** Có vô tình tạo GodContext, factory/registry phức tạp hoặc interface quá rộng không?
14. **Độc lập:** Có thể thêm một kind mà không sửa formatter, hoặc thêm một format mà không sửa builder trong phạm vi contract không?
15. **Migration:** Nếu xóa hierarchy cũ, đã có facade/adapter, versioning và điều kiện ngừng hỗ trợ consumer không?

## Ghi nhớ

- **Parallel Inheritance Hierarchies đáng nghi ngờ khi hai phân cấp hoặc các lớp tổ hợp buộc phải mở rộng cùng nhau**, dù chúng đại diện cho hai lý do thay đổi có thể tách biệt.
- **Composition kết hợp hai collaborator qua một hợp đồng trung gian có nghĩa**, giúp nội dung và định dạng phát triển độc lập khi nghiệp vụ thực sự cho phép.
- **Strategy/Bridge là phương tiện, không phải mục tiêu.** Hàm thuần và một coordinator nhỏ có thể đủ; đừng tạo nhiều lớp để thay một cây lớp khác nếu không có lợi ích.
- **Bảo toàn hành vi và tương thích API quan trọng hơn số class:** cần kiểm tra lỗi, JSON, kết quả, state, subtype và extension point được hỗ trợ.
- **Chọn refactoring bằng ngữ cảnh, test và bằng chứng thay đổi**. Nếu các cặp có ràng buộc đặc thù, hãy biểu diễn ràng buộc thay vì ép mọi tổ hợp cùng một khuôn.
