# Phát hiện đối tượng có nhiều trạng thái trung gian khó hiểu

**Temporary Field** (trường tạm thời) là một code smell xuất hiện khi thuộc tính của đối tượng **chỉ có ý nghĩa trong một giai đoạn ngắn hoặc một luồng xử lý nhất định**, nhưng lại được giữ như trạng thái của cả đối tượng. Những lúc khác, trường phải mang `null`, giá trị mặc định hoặc một dấu hiệu “chưa tính”. Khi nhiều trường tạm cùng tồn tại, người đọc không dễ biết tổ hợp nào hợp lệ, phương thức nào phải chạy trước và liệu kết quả còn tương ứng với đầu vào hiện tại hay không.

Một trường `null` hay một biến được dùng theo giai đoạn **không tự động là code smell**. Nhiều đối tượng có trạng thái theo vòng đời hợp lệ: đơn hàng đang chờ thanh toán, kết nối chưa mở, giao dịch đang được ghi nhận. Điều đáng điều tra là khi **dữ liệu thuộc riêng một lần thực hiện công việc** bị giữ ở phạm vi đối tượng lâu hơn cần thiết, làm xuất hiện *temporal coupling* (phụ thuộc vào thứ tự gọi), giá trị cũ và đường cập nhật khó kiểm chứng.

Trong chương **Trường tạm thời** của học phần Code Smell, chúng ta kết hợp kiểm tra trách nhiệm, phụ thuộc, test và lịch sử thay đổi để quyết định có nên dùng biến cục bộ, tách đối tượng xử lý một lần, gom thành parameter object, hoặc giữ mô hình trạng thái tường minh. Tinh thần giống khi học Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery: nhận diện rủi ro về bảo trì **trước khi refactor**, không xóa trường máy móc vì thấy nó thỉnh thoảng rỗng.

Sau bài này, bạn sẽ có thể:

- Nhận diện những trường chỉ được khởi tạo trong một pha xử lý và các tổ hợp trạng thái trung gian khó giải thích.
- Phân biệt trạng thái **thuộc vòng đời đối tượng** với dữ liệu **chỉ thuộc một lần gọi hoặc một phiên xử lý**.
- Xác định lỗi do gọi sai thứ tự, dữ liệu đầu vào bị thay đổi, cache cũ hoặc hai yêu cầu dùng chung một instance.
- Chọn cách giảm trạng thái tạm mà vẫn giữ hợp đồng với caller và kiểm tra bằng characterization test.

## 1. Dấu hiệu cốt lõi: field chỉ có nghĩa “sau khi đã gọi ...”

Xét một công cụ tạo báo cáo doanh số:

```ts
class ReportDraft {
  title: string | null = null;
  rows: ReadonlyArray<SaleLine> | null = null;
  lineTotalsVnd: ReadonlyArray<number> | null = null;
  grandTotalVnd: number | null = null;
  renderedText: string | null = null;
}
```

Hãy hỏi ý nghĩa của từng field:

- `title` và `rows` chỉ có sau khi gọi `prepare(input)`.
- `lineTotalsVnd` và `grandTotalVnd` chỉ có sau khi gọi `calculate()`.
- `renderedText` chỉ có sau khi gọi `render()`.
- Sau `prepare()` cho báo cáo khác, các giá trị tính ở lượt trước phải bị xóa; nếu bỏ sót một trường, có thể trộn dữ liệu cũ với dữ liệu mới.

Để hiểu một phương thức, ta không chỉ đọc tham số của nó mà còn phải suy ra **những phương thức nào đã chạy trước**. Nếu `render()` chỉ hoạt động sau `prepare()` và `calculate()`, trạng thái của instance trở thành một tiền điều kiện **ẩn**.

Với năm trường “có/không có giá trị”, về mặt hình thức có thể hình dung tới `2^5 = 32` tổ hợp hiện diện. Tuy nhiên quy trình hợp lệ của ví dụ chỉ có bốn trạng thái có ý nghĩa: *chưa chuẩn bị*, *đã chuẩn bị*, *đã tính*, *đã dựng báo cáo*. Con số 32 chỉ là minh họa cho gánh nặng suy luận, **không phải số trạng thái thực sự có thể đi tới qua mọi đường public API**.

| Pha mong đợi | `title`, `rows` | `lineTotalsVnd`, `grandTotalVnd` | `renderedText` |
| --- | --- | --- | --- |
| Chưa chuẩn bị | `null` | `null` | `null` |
| Đã chuẩn bị | Có | `null` | `null` |
| Đã tính | Có | Có | `null` |
| Đã render | Có | Có | Có |

Các tổ hợp như “đã có `renderedText` nhưng `lineTotalsVnd` chưa có”, hoặc “`rows` đã đổi nhưng tổng vẫn của `rows` cũ” không mang ý nghĩa hợp lệ. Càng nhiều đường ghi riêng lẻ, việc tránh các tổ hợp ấy càng khó.

### Những tín hiệu đáng tìm khi review

| Tín hiệu | Câu hỏi kiểm chứng | Nguy cơ |
| --- | --- | --- |
| Nhiều field `nullable` chỉ dùng trong một nhóm phương thức | Vì sao chúng nằm ở instance thay vì phạm vi một lần xử lý? | Pha ẩn, nhiều nhánh kiểm tra `null` |
| Caller phải gọi `initialize → compute → finish` đúng thứ tự | Thứ tự là hợp đồng nghiệp vụ hay hệ quả của cách cài đặt? | Temporal coupling, lỗi khi bỏ bước |
| Một method xóa nhiều field về `null` | Có đang mô phỏng trạng thái xử lý tạm bằng dữ liệu lâu sống? | Quên reset, giữ cache cũ |
| Field tham chiếu tới input có thể bị sửa bên ngoài | Object có thật sự sở hữu snapshot đầu vào không? | Tính từ dữ liệu A, hiển thị dữ liệu B |
| Instance được dùng lại cho nhiều request hoặc tác vụ async | Có thể có hai lần xử lý xen kẽ không? | Trộn ngữ cảnh giữa request |
| Một vài trường chỉ phục vụ định dạng báo cáo | Có thể là biến cục bộ hoặc đối tượng kết quả? | Object nghiệp vụ phình to vì dữ liệu tạm |

Đừng nhầm Temporary Field với *Data Class*: Data Class thiên về **dữ liệu và hành vi nằm sai trách nhiệm**; Temporary Field thiên về **field không có ý nghĩa liên tục trong vòng đời của instance**. Hai mùi mã có thể cùng xuất hiện, nhưng cần giải quyết vấn đề thực tế tại ranh giới đúng.

## 2. Hợp đồng của ví dụ: một lần tạo báo cáo là một đơn vị công việc

Giả sử hệ thống xuất một báo cáo doanh số đơn giản, chỉ trình bày text, với các quy tắc **của ví dụ**:

1. Tiêu đề `title` được cắt khoảng trắng hai đầu, không được rỗng hoặc chứa ký tự xuống dòng.
2. Báo cáo có ít nhất một dòng. Mỗi `sku` sau `trim()` chỉ gồm chữ in hoa A–Z, số 0–9, dấu gạch ngang hoặc gạch dưới.
3. `quantity` là số nguyên dương an toàn; `unitPriceVnd` là số nguyên không âm an toàn, tính bằng đồng VND.
4. `lineTotalVnd = quantity × unitPriceVnd`; tổng các dòng và các tích phải nằm trong miền số nguyên an toàn JavaScript.
5. Dòng được in theo đúng thứ tự đầu vào, với định dạng cố định. Một báo cáo sinh thành công không được tự đổi nếu caller sửa mảng đầu vào **sau khi** việc sinh hoàn tất.
6. Cùng một bộ đầu vào hợp lệ phải cho cùng kết quả, không phụ thuộc đã tạo báo cáo khác trước đó hay chưa.

Đây không phải bộ quy tắc kế toán hay xuất CSV thực tế: không có thuế, giảm giá, tỷ giá, làm tròn thập phân, escape CSV hoặc quyền truy cập. Ta chọn ranh giới đơn giản để tập trung vào **phạm vi sống của dữ liệu trung gian**.

Khai báo kiểu và các helper dùng cho cả ví dụ trước/sau:

```ts
type SaleLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type SalesReportInput = Readonly<{
  title: string;
  lines: ReadonlyArray<SaleLine>;
}>;

function normalizeTitle(rawTitle: string): string {
  const title = rawTitle.trim();
  if (title.length === 0 || /[\r\n]/.test(title)) {
    throw new Error("INVALID_TITLE");
  }
  return title;
}

function normalizeSku(rawSku: string): string {
  const sku = rawSku.trim();
  if (!/^[A-Z0-9_-]+$/.test(sku)) {
    throw new Error("INVALID_SKU");
  }
  return sku;
}

function calculateLineTotalVnd(line: SaleLine): number {
  normalizeSku(line.sku);
  if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
    throw new Error("INVALID_QUANTITY");
  }
  if (!Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0) {
    throw new Error("INVALID_PRICE");
  }
  const total = line.quantity * line.unitPriceVnd;
  if (!Number.isSafeInteger(total)) {
    throw new Error("LINE_TOTAL_OVERFLOW");
  }
  return total;
}

function sumLineTotalsVnd(totals: ReadonlyArray<number>): number {
  let sum = 0;
  for (const total of totals) {
    const next = sum + total;
    if (!Number.isSafeInteger(next)) {
      throw new Error("REPORT_TOTAL_OVERFLOW");
    }
    sum = next;
  }
  return sum;
}

function describeSaleLine(line: SaleLine, lineTotalVnd: number): string {
  return normalizeSku(line.sku) + " | " +
    line.quantity + " x " + line.unitPriceVnd +
    " = " + lineTotalVnd + " VND";
}

function formatReportText(
  title: string,
  descriptions: ReadonlyArray<string>,
  totalVnd: number
): string {
  return "SALES REPORT: " + title + "\n" +
    descriptions.join("\n") + "\nTOTAL: " + totalVnd + " VND";
}
```

Những helper thuần giúp tập trung vào **cách tổ chức vòng đời**, không phải hai thuật toán tính khác nhau. Nếu mã cũ thực tế lặp điều kiện validation ở nhiều phương thức, đó còn là dấu hiệu Duplicate Code; chuyển chúng về một nơi phải dựa trên ngữ nghĩa thực sự giống nhau và test.

## 3. Trước refactoring: object mang dữ liệu tạm qua ba bước

Lớp sau có vẻ được bảo vệ bằng `private` và các lỗi gọi sai thứ tự. Nhưng chính mỗi pha lại để một tập field chỉ có nghĩa **tạm thời**:

```ts
class SalesReportBuilderBefore {
  private reportTitle: string | null = null;
  private rows: ReadonlyArray<SaleLine> | null = null;
  private lineTotalsVnd: ReadonlyArray<number> | null = null;
  private grandTotalVnd: number | null = null;
  private renderedText: string | null = null;

  prepare(input: SalesReportInput): void {
    const title = normalizeTitle(input.title);
    if (input.lines.length === 0) {
      throw new Error("EMPTY_REPORT");
    }
    this.reportTitle = title;
    this.rows = input.lines; // Giữ tham chiếu đến mảng của caller.
    this.lineTotalsVnd = null;
    this.grandTotalVnd = null;
    this.renderedText = null;
  }

  calculate(): void {
    if (this.rows === null) {
      throw new Error("NOT_PREPARED");
    }
    const totals = this.rows.map(calculateLineTotalVnd);
    const total = sumLineTotalsVnd(totals);
    this.lineTotalsVnd = totals;
    this.grandTotalVnd = total;
    this.renderedText = null;
  }

  render(): string {
    if (this.reportTitle === null || this.rows === null ||
        this.lineTotalsVnd === null || this.grandTotalVnd === null) {
      throw new Error("NOT_CALCULATED");
    }
    const descriptions = this.rows.map(
      (line, index) => describeSaleLine(line, this.lineTotalsVnd![index])
    );
    this.renderedText = formatReportText(
      this.reportTitle, descriptions, this.grandTotalVnd
    );
    return this.renderedText;
  }

  getCachedText(): string {
    if (this.renderedText === null) {
      throw new Error("NOT_RENDERED");
    }
    return this.renderedText;
  }
}
```

Ví dụ đường gọi hợp lệ:

```ts
const builder = new SalesReportBuilderBefore();
builder.prepare({
  title: "Tuần 1",
  lines: [
    { sku: "SKU-1", quantity: 2, unitPriceVnd: 100_000 },
    { sku: "SKU-2", quantity: 1, unitPriceVnd: 50_000 },
  ],
});
builder.calculate();
const report = builder.render();

// SALES REPORT: Tuần 1
// SKU-1 | 2 x 100000 = 200000 VND
// SKU-2 | 1 x 50000 = 50000 VND
// TOTAL: 250000 VND
```

Các method có thể được gọi đúng, nhưng nhiều field của cùng một instance phải được giữ đồng bộ trong nhiều giai đoạn. Mỗi lần thêm một phép tính trung gian (ví dụ thuế hoặc phí vận chuyển), lập trình viên phải xem cần reset field mới ở đâu, tính ở bước nào, và giai đoạn nào được phép đọc.

## 4. Chỉ ra lỗi cụ thể thay vì kết luận từ số lượng field

### 4.1. Phụ thuộc thứ tự gọi

```ts
const b = new SalesReportBuilderBefore();

// b.calculate();   // NOT_PREPARED
// b.render();      // NOT_CALCULATED
// b.getCachedText(); // NOT_RENDERED

b.prepare({
  title: "Tuần 2",
  lines: [{ sku: "A-01", quantity: 1, unitPriceVnd: 30_000 }],
});
// b.render();      // NOT_CALCULATED: thiếu calculate().
b.calculate();
b.render();        // Bây giờ mới hợp lệ.
```

Những lỗi này chứng minh lớp có **giao thức gọi theo pha**. Điều đó có thể là yêu cầu thật của một công cụ xử lý dài hạn, nhưng nếu toàn bộ mục đích chỉ là “nhận dữ liệu và tạo một chuỗi”, việc bắt caller nhớ ba method là chi phí không cần thiết. Thứ tự `prepare → calculate → render` nên là **chi tiết triển khai**, không nhất thiết là API công khai.

### 4.2. Dữ liệu đã tính và dữ liệu lúc hiển thị không còn khớp

```ts
const mutableRows = [
  { sku: "A-01", quantity: 2, unitPriceVnd: 100_000 },
];

const old = new SalesReportBuilderBefore();
old.prepare({ title: "Đợt A", lines: mutableRows });
old.calculate(); // Tính lineTotalVnd = 200000.

// Bên ngoài sửa cùng object trước khi render.
mutableRows[0].quantity = 3;
const inconsistent = old.render();

// Kết quả chứa: A-01 | 3 x 100000 = 200000 VND
// Số lượng mới không phù hợp với số tiền đã tính cho số lượng cũ.
```

`ReadonlyArray` và `Readonly<...>` của TypeScript giúp hạn chế ghi **qua kiểu** tại thời điểm biên dịch; chúng không đóng băng một mảng mutable do caller còn giữ. Vì builder lưu trực tiếp `input.lines`, tính toán và hiển thị có thể đọc **hai phiên bản logic khác nhau** của cùng dữ liệu. Đây là bằng chứng mạnh hơn “field nhiều nên xấu”: đầu ra có thể sai ngữ nghĩa dù tất cả giá trị riêng lẻ hợp lệ.

### 4.3. Hai lần xử lý có thể ghi đè ngữ cảnh của nhau

Một instance được tái sử dụng trong ứng dụng server hoặc được giữ trong singleton có thể bị nhiều tác vụ chia sẻ. Xem trình tự minh họa:

```text
Task A                         Shared SalesReportBuilderBefore     Task B
prepare(report A)            -> fields chứa A
await tải dữ liệu phụ
                                                        prepare(report B)
                             <- fields chứa B
                                                        calculate()
                                                        render() -> B
calculate()
render() -> B (thay vì A)
```

Nếu mỗi request đều có một builder riêng và không cho sửa input giữa các bước, tình huống này không xảy ra. Nhưng khi API dựa vào trạng thái tạm của instance, **vòng đời instance trở thành một quyết định kiến trúc quan trọng**. Đừng mặc định singleton an toàn chỉ vì class không chứa tên khách hàng trong field công khai.

### 4.4. Reset đúng hiện tại vẫn có thể bị phá về sau

`prepare()` của ví dụ đang xóa đầy đủ `lineTotalsVnd`, `grandTotalVnd` và `renderedText`, nên **không cố ý chứa lỗi reset** ở đường gọi hiện tại. Tuy vậy, nếu sau này thêm field `taxTotalVnd` mà quên reset hoặc quên tính lại, object có thể giữ kết quả từ lượt trước.

Đây là một **rủi ro cấu trúc**: tính đúng phụ thuộc việc mọi method hiểu và cập nhật đúng tập field theo từng pha. Không nên tuyên bố mã đã có bug cụ thể khi chưa chứng minh nó bằng ca chạy, nhưng cũng không nên bỏ qua chi phí duy trì tổ hợp trạng thái.

## 5. Sau refactoring: một lần gọi, dữ liệu tạm ở phạm vi cục bộ

Vì báo cáo trong ví dụ được sinh trọn vẹn trong một lần, ta có thể dùng **Extract Function / Replace Temporary Field with Local Variable**: hàm nhận đầu vào, chụp các giá trị cần dùng, tính toán, định dạng và trả một kết quả. Không có builder cần giữ các pha.

```ts
type SalesReport = Readonly<{
  title: string;
  totalVnd: number;
  text: string;
}>;

function generateSalesReport(input: SalesReportInput): SalesReport {
  const title = normalizeTitle(input.title);
  if (input.lines.length === 0) {
    throw new Error("EMPTY_REPORT");
  }

  // Chụp giá trị primitive của từng dòng trong cùng một lời gọi.
  const capturedLines: SaleLine[] = input.lines.map((line) => ({
    sku: line.sku,
    quantity: line.quantity,
    unitPriceVnd: line.unitPriceVnd,
  }));

  const lineTotalsVnd = capturedLines.map(calculateLineTotalVnd);
  const totalVnd = sumLineTotalsVnd(lineTotalsVnd);

  const descriptions = capturedLines.map((line, index) =>
    describeSaleLine(line, lineTotalsVnd[index])
  );
  const text = formatReportText(title, descriptions, totalVnd);
  return Object.freeze({ title, totalVnd, text });
}

const result = generateSalesReport({
  title: "Tuần 1",
  lines: [
    { sku: "SKU-1", quantity: 2, unitPriceVnd: 100_000 },
    { sku: "SKU-2", quantity: 1, unitPriceVnd: 50_000 },
  ],
});

console.log(result.totalVnd); // 250000
console.log(result.text);
// SALES REPORT: Tuần 1
// SKU-1 | 2 x 100000 = 200000 VND
// SKU-2 | 1 x 50000 = 50000 VND
// TOTAL: 250000 VND
```

**Điều gì được cải thiện?**

- `capturedLines`, `lineTotalsVnd`, `totalVnd` và `descriptions` **chỉ sống trong lần gọi**. Không phải reset chúng trước lượt tiếp theo.
- Không có trạng thái `NOT_PREPARED` hay `NOT_CALCULATED` đối với API mới: caller gọi một hàm có hợp đồng rõ.
- Dòng đầu vào được sao chép thành object mới gồm các primitive trước khi tính. Sau khi hàm trả về, sửa mảng ban đầu **không thể làm đổi chuỗi `text` đã sinh**.
- Hàm không ghi I/O, không giữ cache toàn cục và không làm thay đổi input; các lần gọi độc lập dễ test.
- Kết quả trả về chỉ có string/number, được `Object.freeze` tại runtime; không chứa tham chiếu đến dữ liệu nội bộ mutable. `Readonly` vẫn chỉ là cam kết kiểu ở TypeScript.

Ở đây sao chép giá trị đủ vì các field đều là string/number. Nếu bản ghi chứa mảng, object lồng nhau hoặc `Date` mutable, một lần copy nông không bảo đảm mọi tham chiếu bên trong đã tách khỏi caller. Cần quyết định snapshot phù hợp với dữ liệu và chi phí thực tế.

### Đối chiếu các đường xử lý

```mermaid
flowchart LR
  subgraph Before["Trước: trạng thái tạm trên instance"]
    P["prepare(input)"] --> T["fields: title, rows"]
    T --> C["calculate()"]
    C --> S["fields: lineTotals, grandTotal"]
    S --> R["render()"]
    R --> X["field: renderedText"]
  end
  subgraph After["Sau: trạng thái chỉ trong một lần gọi"]
    I["generateSalesReport(input)"] --> L["capturedLines + totals cục bộ"]
    L --> O["SalesReport { totalVnd, text }"]
  end
```

| Tiêu chí | Builder trước | Hàm sau |
| --- | --- | --- |
| Thứ tự yêu cầu ở caller | Phải nhớ ba bước | Một lời gọi |
| Dữ liệu trung gian | Nhiều field có ý nghĩa theo pha | Biến cục bộ |
| Sử dụng lại instance | Cần reset đúng mọi field | Không có instance giữ trạng thái |
| Tham chiếu mutable từ caller | Giữ `rows` của caller | Chụp từng dòng trước khi tính |
| Hành vi được bảo toàn | Kết quả đường gọi hợp lệ, với input không đổi | Giữ cùng công thức/format ở đường đó |
| Tác động API | Có `prepare/calculate/render` | Chuyển sang `generateSalesReport`, cần kiểm tra caller |

**Lưu ý về tương thích:** API đã thay đổi từ ba method sang một hàm. Với caller dùng builder như một **giao thức công khai**, đây không phải phép thay thế tương đương về chữ ký hay thời điểm lỗi. Cần đổi caller có kiểm soát hoặc giữ một adapter tương thích tạm thời; đừng tự xóa API đang phục vụ hệ thống khác.

### Có cần class mới để “gói cả ba bước” không?

Nếu quá trình sinh báo cáo có nhiều helper phức tạp dùng chung dữ liệu một lượt, một **method object** sống riêng cho đúng lần xử lý cũng có thể hợp lý:

```ts
class ReportGenerationRun {
  constructor(private readonly input: SalesReportInput) {}

  execute(): SalesReport {
    return generateSalesReport(this.input);
  }
}
```

Lớp minh họa này **chưa tạo thêm giá trị so với hàm thuần**, vì nó chỉ chuyển tiếp một lời gọi. Không nên giữ nó trong giải pháp đơn giản của ví dụ. Method object chỉ đáng cân nhắc khi nhóm helper lớn có trách nhiệm chung, dữ liệu mỗi lần chạy đủ phức tạp để đóng gói, và instance **không bị dùng lại qua nhiều request**. Đừng chữa Temporary Field bằng cách sinh một *Lazy Class* mới.

## 6. Kiểm chứng trước/sau bằng test, không chỉ bằng cảm giác “gọn hơn”

Một lần đổi cấu trúc cần chứng minh **đường sử dụng hợp lệ** vẫn tính đúng số tiền, thứ tự dòng, format và cách báo lỗi. Với lớp cũ, ta định nghĩa một hàm adapter chỉ dùng cho test để gọi đúng trình tự đã được quy định:

```ts
import { describe, expect, it } from "vitest";

function generateTextBefore(input: SalesReportInput): string {
  const builder = new SalesReportBuilderBefore();
  builder.prepare(input);
  builder.calculate();
  return builder.render();
}

function generateTextAfter(input: SalesReportInput): string {
  return generateSalesReport(input).text;
}

const variants = [
  { name: "builder trước", generate: generateTextBefore },
  { name: "hàm sau", generate: generateTextAfter },
];

const validInput: SalesReportInput = {
  title: " Tuần 1 ",
  lines: [
    { sku: "SKU-1", quantity: 2, unitPriceVnd: 100_000 },
    { sku: "SKU-2", quantity: 1, unitPriceVnd: 50_000 },
  ],
};

const expectedText =
  "SALES REPORT: Tuần 1\n" +
  "SKU-1 | 2 x 100000 = 200000 VND\n" +
  "SKU-2 | 1 x 50000 = 50000 VND\n" +
  "TOTAL: 250000 VND";

for (const variant of variants) {
  describe(variant.name, () => {
    it("giữ format, thứ tự và tổng VND", () => {
      expect(variant.generate(validInput)).toBe(expectedText);
    });

    it("không chấp nhận báo cáo rỗng", () => {
      expect(() => variant.generate({ title: "A", lines: [] }))
        .toThrow("EMPTY_REPORT");
    });

    it("không chấp nhận tiêu đề sai", () => {
      expect(() => variant.generate({
        title: "  ", lines: validInput.lines,
      })).toThrow("INVALID_TITLE");
    });

    it("không chấp nhận SKU sai", () => {
      expect(() => variant.generate({
        title: "A",
        lines: [{ sku: "BAD,SKU", quantity: 1, unitPriceVnd: 10 }],
      })).toThrow("INVALID_SKU");
    });

    it("từ chối số lượng không nguyên hoặc không dương", () => {
      for (const quantity of [0, -1, 1.5, Number.NaN]) {
        expect(() => variant.generate({
          title: "A",
          lines: [{ sku: "A-01", quantity, unitPriceVnd: 10 }],
        })).toThrow("INVALID_QUANTITY");
      }
    });

    it("từ chối giá đơn vị không hợp lệ", () => {
      expect(() => variant.generate({
        title: "A",
        lines: [{ sku: "A-01", quantity: 1, unitPriceVnd: -1 }],
      })).toThrow("INVALID_PRICE");
    });

    it("phát hiện tích vượt miền số nguyên an toàn", () => {
      expect(() => variant.generate({
        title: "A",
        lines: [
          {
            sku: "A-01",
            quantity: 2,
            unitPriceVnd: Number.MAX_SAFE_INTEGER,
          },
        ],
      })).toThrow("LINE_TOTAL_OVERFLOW");
    });

    it("phát hiện tổng các dòng bị tràn", () => {
      expect(() => variant.generate({
        title: "A",
        lines: [
          { sku: "A-01", quantity: 1, unitPriceVnd: Number.MAX_SAFE_INTEGER },
          { sku: "B-01", quantity: 1, unitPriceVnd: 1 },
        ],
      })).toThrow("REPORT_TOTAL_OVERFLOW");
    });
  });
}
```

Các ca test này nêu **kết quả kỳ vọng cụ thể**, không chỉ so sánh hai phiên bản với nhau. Nếu cả hai cùng tính sai một quy tắc, việc hai đầu ra giống nhau không chứng minh đúng nghiệp vụ. Kiểm tra giá trị biên như `Number.MAX_SAFE_INTEGER` giúp phát hiện lỗi tính toán mà refactoring có thể vô tình che giấu.

### Kiểm tra riêng các pha của API cũ

```ts
it("builder yêu cầu đúng thứ tự gọi", () => {
  const builder = new SalesReportBuilderBefore();
  expect(() => builder.calculate()).toThrow("NOT_PREPARED");
  expect(() => builder.render()).toThrow("NOT_CALCULATED");
  expect(() => builder.getCachedText()).toThrow("NOT_RENDERED");

  builder.prepare(validInput);
  expect(() => builder.render()).toThrow("NOT_CALCULATED");
  builder.calculate();
  expect(builder.render()).toBe(expectedText);
  expect(builder.getCachedText()).toBe(expectedText);
});

it("builder có thể tái sử dụng khi reset đủ state", () => {
  const builder = new SalesReportBuilderBefore();
  builder.prepare(validInput);
  builder.calculate();
  builder.render();

  builder.prepare({
    title: "Tuần 2",
    lines: [{ sku: "A-02", quantity: 1, unitPriceVnd: 2_000 }],
  });
  expect(() => builder.getCachedText()).toThrow("NOT_RENDERED");
  builder.calculate();
  expect(builder.render()).toBe(
    "SALES REPORT: Tuần 2\nA-02 | 1 x 2000 = 2000 VND\nTOTAL: 2000 VND"
  );
});
```

Đây là những test cần giữ **chừng nào giao thức builder cũ vẫn là hợp đồng được hỗ trợ**. Nếu API mới đã thay thế toàn bộ caller, không nhất thiết tiếp tục bắt hệ thống có lỗi `NOT_PREPARED`—đó là một chi tiết của giao thức cũ đã được chủ động loại bỏ.

### Kiểm chứng lỗi do tham chiếu mutable

```ts
it("builder cũ có thể trộn số lượng mới và tổng cũ", () => {
  const source = [{ sku: "A-01", quantity: 2, unitPriceVnd: 100_000 }];
  const builder = new SalesReportBuilderBefore();
  builder.prepare({ title: "Đợt A", lines: source });
  builder.calculate();

  source[0].quantity = 3;
  expect(builder.render()).toContain(
    "A-01 | 3 x 100000 = 200000 VND"
  );
});

it("kết quả sau đã tạo không thay đổi theo mảng nguồn", () => {
  const source = [{ sku: "A-01", quantity: 2, unitPriceVnd: 100_000 }];
  const result = generateSalesReport({ title: "Đợt A", lines: source });

  source[0].quantity = 3;
  expect(result.text).toContain("A-01 | 2 x 100000 = 200000 VND");
  expect(result.totalVnd).toBe(200_000);
});
```

Test đầu tiên **minh họa hành vi lỗi trong thiết kế trước** chứ không phải mong muốn nghiệp vụ cần bảo vệ. Test thứ hai chứng minh một kết quả đã sinh không còn phụ thuộc mảng nguồn. Đây là một dạng thay đổi chất lượng/độ an toàn có chủ đích; nếu có caller dựa vào việc sửa dữ liệu sau `calculate()` rồi yêu cầu `render()` lấy giá trị mới, API mới đòi hỏi caller gửi lại dữ liệu để tạo báo cáo khác.

### Cân nhắc concurrency/reentrancy trong test tích hợp

Vì hàm mới không giữ state của lần gọi trước, hai lần gọi tuần A và B không thể ghi đè **biến cục bộ của nhau** trong cùng một instance. Điều đó không tự bảo đảm một ứng dụng hoàn toàn không có race condition: nếu data source, cache, file đầu ra hoặc transaction dùng chung bị thay đổi, cần test thêm tại tầng thích hợp. Với builder cũ, có thể dùng bài test hai tác vụ xen kẽ để chứng minh việc chia sẻ instance không an toàn.

## 7. Khi nào trạng thái nhiều pha là thiết kế hợp lệ?

Đừng dùng `generateSalesReport` để bác bỏ mọi workflow có `queued`, `running`, `completed` hoặc `failed`. Một job xuất báo cáo chạy lâu, cần tiếp tục qua nhiều request hay khôi phục sau sự cố có **vòng đời thật**. Khi đó các pha là khái niệm nghiệp vụ/kiến trúc, không đơn thuần là biến tạm của một thuật toán ngắn.

Điều quan trọng là **làm mô hình trạng thái tường minh**, thay vì dùng nhiều field nullable và hy vọng mọi caller hiểu đúng. Ví dụ:

```ts
type ReportJobState =
  | Readonly<{
      phase: "queued";
      jobId: string;
    }>
  | Readonly<{
      phase: "running";
      jobId: string;
      startedAtMs: number;
    }>
  | Readonly<{
      phase: "completed";
      jobId: string;
      finishedAtMs: number;
      result: SalesReport;
    }>
  | Readonly<{
      phase: "failed";
      jobId: string;
      finishedAtMs: number;
      reason: string;
    }>;

function describeJob(job: ReportJobState): string {
  switch (job.phase) {
    case "queued":
      return "Chưa chạy: " + job.jobId;
    case "running":
      return "Đang chạy từ " + job.startedAtMs;
    case "completed":
      return "Đã xong, tổng " + job.result.totalVnd + " VND";
    case "failed":
      return "Thất bại: " + job.reason;
  }
}
```

Với union có `phase`, một state `queued` không thể đồng thời đòi hỏi `finishedAtMs` theo đúng khai báo kiểu. Đây là **mô hình các trạng thái hợp lệ rõ hơn** so với một object có mọi field đều optional. Tuy nhiên, nếu nhận state từ JSON/database không tin cậy, TypeScript không tự xác minh runtime; cần parser và các chuyển trạng thái có kiểm chứng. Ngoài ra, ràng buộc thời gian như `finishedAtMs >= startedAtMs` cần được bảo vệ bởi domain logic nếu hệ thống cần giữ cả hai mốc.

| Nếu trạng thái phục vụ... | Lựa chọn đáng cân nhắc | Điều phải kiểm chứng |
| --- | --- | --- |
| Một phép tính đồng bộ, không có ý nghĩa ngoài lời gọi | Biến cục bộ, hàm thuần | Đầu vào/đầu ra và lỗi còn như yêu cầu |
| Một nhóm helper phức tạp cho đúng một lần sinh báo cáo | Method object ngắn sống hoặc parameter object | Không chia sẻ state giữa request; owner rõ |
| Một job dài, có identity, retry, restart | State machine tường minh, job entity, persistence | Chuyển pha, idempotency, concurrency |
| Một bước wizard UI có bản nháp chưa hoàn chỉnh | Draft state riêng và validation khi submit | Phân biệt dữ liệu nhập dở với domain state đã commit |
| Một kết quả tính rất đắt, được tái dùng nhiều lần | Cache có key và invalidation policy | Không trả kết quả cũ khi input/policy đổi |

**Phân biệt ranh giới:** một “bản nháp” thực sự đang được người dùng chỉnh qua nhiều màn hình là trạng thái hợp lệ của workflow. Nhưng các biến `lineTotalsVnd` hay `descriptions` chỉ dùng để hoàn thành **một phép tạo báo cáo** thường không cần tồn tại giữa các request hoặc giữa các pha API.

### Nếu phải giữ giao thức `prepare → calculate → render` thì sao?

Có những thư viện, framework hoặc caller bên ngoài đã công khai hợp đồng này. Khi ấy có thể dùng một **adapter tương thích** hoặc một đối tượng xử lý riêng cho mỗi phiên làm việc, giữ những lỗi pha được yêu cầu. Cũng có thể dùng các kiểu giai đoạn khác nhau, ví dụ `UnpreparedReport`, `PreparedReport` và `CalculatedReport`, để chỉ lộ phương thức hợp lệ trên từng kết quả. Đổi chữ ký như thế là một thay đổi API phải có kế hoạch migration, không chỉ đổi tên method.

Một giải pháp có thể giảm Temporary Field ở lõi thuật toán **trước khi** bỏ tầng adapter; adapter còn tồn tại có chủ đích vì hợp đồng tương thích. Đừng nói “đã xóa hết mùi mã” nếu caller vẫn phải đối mặt với trạng thái không rõ, nhưng cũng đừng phá public API đang được sử dụng chỉ để giảm số field.

## 8. Ranh giới trách nhiệm: input, lần chạy, kết quả và dữ liệu lưu

Ta có thể chia dữ liệu của ví dụ thành bốn nhóm với vòng đời khác nhau:

| Loại dữ liệu | Ai sở hữu? | Thời gian sống | Ví dụ |
| --- | --- | --- | --- |
| Input do caller cấp | Caller / parser | Đến khi kết thúc use case; có thể bị caller sửa | `SalesReportInput` |
| Dữ liệu trung gian | Một lần sinh báo cáo | Trong `generateSalesReport` | `capturedLines`, `lineTotalsVnd` |
| Kết quả đã công bố | Bên nhận kết quả | Sau khi tính xong | `SalesReport.text`, `totalVnd` |
| Trạng thái job/persistence nếu có | Job service/repository | Qua nhiều request, có version/lifecycle | `ReportJobState` |

Khi dữ liệu chỉ dùng một lần nhưng lại nằm trong instance được chia sẻ, vòng đời của nó đã bị **kéo dài không cần thiết**. Khi dữ liệu thực sự phải sống lâu vì job đang chạy, việc ép nó thành biến local của một HTTP request lại là thiết kế sai. Vì vậy lựa chọn kỹ thuật phụ thuộc **vòng đời thật**, không phụ thuộc chỉ số dòng mã.

Ngoài ra, một hàm tạo báo cáo có thể đọc từ database, gọi các API hoặc ghi file. Không nên gộp mọi I/O vào một hàm quá dài chỉ để tránh Temporary Field. Một application service có thể **nạp snapshot hợp lệ** từ repository rồi gọi hàm tính thuần; hệ lưu trữ có thể quản lý một job dài qua transaction/retry. Nếu code trở thành Long Method, cân nhắc Extract Function với tham số rõ ràng; không trở lại việc đưa mọi biến trung gian thành field để “dễ chia helper”.

## 9. Những cách sửa Temporary Field thường phản tác dụng

### 9.1. Chỉ đổi `null` thành giá trị mặc định

`grandTotalVnd = 0` ngay từ constructor có thể làm người đọc tưởng rằng báo cáo đã tính và tổng thực sự bằng 0. Giá trị `0` là một kết quả hợp lệ, nên nó **không nói được** việc tính toán đã chạy chưa. Thay sentinel mà không thay hợp đồng chỉ giấu trạng thái chưa sẵn sàng.

Nếu một trạng thái “chưa tính” là khái niệm thật, hãy biểu diễn nó rõ bằng pha có tên hoặc kiểu kết quả. Nếu không phải, bỏ field trung gian khỏi vòng đời đối tượng sẽ đơn giản hơn.

### 9.2. Thêm cờ cho từng field tạm

`isPrepared`, `hasCalculated`, `wasRendered` có thể làm số tổ hợp logic tăng lên chứ không giảm. Một trường `renderedText` khác `null` nhưng `wasRendered=false` tạo hai nguồn sự thật. Khi cần quy trình nhiều pha, dùng **một trạng thái tổng thể có quy tắc chuyển pha**, không phải nhiều boolean có thể mâu thuẫn.

### 9.3. Reset trong quá nhiều method

Nếu `prepare()`, `calculate()`, `render()` và `reset()` mỗi nơi đều gán lại danh sách field tạm khác nhau, người bảo trì dễ bỏ sót khi thêm trường mới. Mối quan hệ “tính A thì phải xóa B” là một dạng phụ thuộc thời gian không thể thấy từ kiểu của từng field. Tập trung state trong một đơn vị xử lý ngắn sống hoặc dùng kết quả bất biến thường giảm số nơi phải đồng bộ.

### 9.4. Truyền builder qua nhiều tác vụ bất đồng bộ

Một instance dùng chung để lưu `currentRows` và `currentTotals` giữa các `await` rất dễ bị tác vụ khác ghi đè. Ngay cả khi JavaScript chạy một luồng, **đoạn trước và sau `await` có thể xen kẽ với tác vụ khác**. Có thể cho mỗi request sở hữu một builder riêng, dùng dữ liệu bất biến theo lượt, hoặc quản lý transaction/job theo khóa và version nếu thật sự có tài nguyên dùng chung.

### 9.5. Đóng gói field vào một `Context` dùng chung quá lâu

Chuyển năm field sang `ProcessingContext` rồi cất một instance context làm singleton **không thay đổi bản chất vấn đề**. Context có giá trị khi thời gian sống và quyền sở hữu được xác định: tạo cho một lượt, truyền cho các helper thuộc lượt đó, rồi bỏ đi. Context không phải nơi chứa mọi thứ chưa biết đặt ở đâu.

### 9.6. Biến tất cả thành property lazy

`getTotalVnd()` tính và cache khi gọi lần đầu có thể làm API trông gọn, nhưng nếu `rows` còn có thể đổi, kết quả cache dễ stale. Lazy computation là một lựa chọn hiệu năng; phải có **khóa cache, điều kiện bất biến của input và chính sách invalidation**, không chỉ thay tên của field tạm.

### 9.7. Gộp nhiều pha thành một hàm khổng lồ

Lời giải `generateSalesReport` được phép gọi các helper thuần như `calculateLineTotalVnd` và `formatReportText`. Nếu đưa mọi validation, truy vấn DB, chuẩn hóa, gửi mail, xuất PDF và ghi log vào một phương thức 500 dòng, ta có thể biến Temporary Field thành **Long Method/Large Class**. Tách theo trách nhiệm rõ ràng; dữ liệu trung gian vẫn có thể được truyền dưới dạng tham số hoặc kết quả có tên.

### 9.8. Xóa field tạm nhưng thay đổi luồng lỗi

Builder cũ có thể ném `NOT_PREPARED` nếu gọi `calculate()` quá sớm, hoặc chỉ phát hiện SKU sai ở giai đoạn `calculate()`. API một lời gọi không còn những pha tương tự. **Kết quả của đường gọi hợp lệ** có thể được giữ, nhưng hợp đồng public về thứ tự gọi, thời điểm lỗi và khả năng chỉnh input giữa các bước là thay đổi cần rà soát. Nếu đây là SDK được dùng bên ngoài, việc chuyển đổi phải có lộ trình.

## 10. Quy trình phát hiện và refactoring có kiểm chứng

Một quy trình có thể dùng trong code review:

1. **Liệt kê các field nghi vấn.** Ghi kiểu, nơi khởi tạo, nơi gán `null`/giá trị mặc định, phương thức đọc và ghi, và khi nào field thực sự mang nghĩa. Đọc tất cả đường sử dụng của **lớp được giao**, không chỉ method vừa gây bug.
2. **Xác định vòng đời thật.** Dữ liệu thuộc toàn bộ entity, một job kéo dài hay đúng một lời gọi? Nếu field là trạng thái nghiệp vụ như `paymentStatus`, không nên loại bỏ chỉ vì nó thay đổi theo pha.
3. **Vẽ bảng pha.** Cột là field, hàng là pha hợp lệ. Chỉ ra tổ hợp bất hợp lệ và những method đang yêu cầu thứ tự gọi. Hỏi ai bảo đảm các tiền điều kiện ấy.
4. **Tìm bằng chứng lỗi/cost.** Lỗi gọi sai thứ tự, output stale, request trộn state, mảng mutable bị chia sẻ, số nơi reset, độ phức tạp unit test và lịch sử đổi logic. Không đặt ngưỡng “có ba field nullable là phải refactor”.
5. **Viết characterization test.** Ghi kết quả thành công, format, lỗi, dữ liệu biên, gọi lại instance và hành vi khi đầu vào thay đổi. Tách hành vi cần giữ với lỗi cũ cần chủ động ngăn.
6. **Chọn ranh giới nhỏ nhất đủ dùng.** Biến cục bộ và helper thuần cho dữ liệu trong một lần gọi; method object có scope hẹp cho logic phức tạp; state machine/job entity khi thật sự cần lưu tiến độ qua nhiều request.
7. **Đổi caller có kiểm soát.** Nếu thay ba lệnh bằng một lời gọi, cập nhật điểm sử dụng, public contract, DI, async orchestration, test và tài liệu. Giữ adapter khi tương thích là một yêu cầu có thật.
8. **Loại bỏ trạng thái tạm dư thừa.** Xóa field, reset, guard và cache không còn nhiệm vụ sau khi mọi caller đã chuyển. Không giữ hai cách tính cạnh nhau vô thời hạn nếu có một chủ thể quy tắc chung.
9. **Kiểm tra ranh giới tích hợp.** Nếu dữ liệu đến từ DB/HTTP, cần parser/validation runtime. Nếu có xử lý async hoặc job chia sẻ, bảo vệ concurrency/idempotency riêng. Hàm thuần không tự khắc phục lỗi của hệ lưu trữ.
10. **Đánh giá kết quả bằng bằng chứng.** Người đọc có còn phải biết “gọi method B sau A” để có một báo cáo không? Số field chỉ sống theo pha và những chỗ reset có giảm không? Test có dễ thiết lập hơn không? Có mất một nhu cầu trạng thái thật nào không?

### Mô hình quyết định ngắn

```mermaid
flowchart TD
  A["Phát hiện field chỉ dùng trong một số pha"] --> B{"Pha có ý nghĩa nghiệp vụ và tồn tại qua nhiều lần gọi?"}
  B -- "Có" --> C["Mô hình state machine/job có chuyển pha rõ"]
  B -- "Không" --> D{"Dữ liệu chỉ cần trong một lần xử lý?"}
  D -- "Có" --> E["Biến cục bộ + helper/parameter object"]
  D -- "Không rõ" --> F["Điều tra caller, lifecycle, I/O và test"]
  E --> G{"Logic phức tạp, nhiều helper chung context?"}
  G -- "Có" --> H["Cân nhắc method object sống riêng từng lượt"]
  G -- "Không" --> I["Hàm thuần / kết quả bất biến"]
```

Sơ đồ là công cụ đặt câu hỏi, không phải thuật toán bắt buộc. Một workflow có thể kết hợp job state thực sự với hàm thuần cho **mỗi bước tính toán**. Giữ ranh giới phù hợp sẽ tránh cả hai cực đoan: state tạm lan khắp object hoặc một pipeline quá phức tạp bị ép vào một hàm không thể bảo trì.

### Đọc chỉ số đúng cách

| Tín hiệu | Gợi ý hữu ích | Điều không thể suy ra một mình |
| --- | --- | --- |
| Nhiều field nhận `null` ở constructor | Có thể có dữ liệu chỉ sẵn sàng theo pha | Mọi `null` đều là Temporary Field |
| Nhiều phép gán reset trong `prepare()` | Có coupling giữa các giai đoạn | Reset luôn sai trong mọi workflow |
| Test phải gọi 3–4 method để kiểm tra một kết quả | API có thể lộ thứ tự cài đặt | Một workflow bắt buộc nhiều bước là không hợp lệ |
| Lỗi stale total hoặc report thuộc nhầm request | Bằng chứng mạnh về state tạm dùng sai | Nguyên nhân chắc chắn chỉ do builder |
| Tăng số class sau refactor | Có thể xuất hiện method object / state model | Thiết kế trở nên tốt hơn chỉ vì nhiều lớp |
| Số lời gọi I/O bị lặp trong một job | Có thể có retry hoặc reentrancy nguy hiểm | Dữ liệu tạm là nguyên nhân duy nhất |

Các chỉ số như độ dài class, số field nullable, số method, LCOM hoặc độ phủ test chỉ **định hướng khảo sát**. Hãy xem chúng cùng lịch sử thay đổi, mức ảnh hưởng bug và quy tắc nghiệp vụ trước khi quyết định kỹ thuật.

## 11. Bài tập đọc mã và tranh luận thiết kế

**Tình huống A — ba pha chỉ để cộng số.**

```ts
class CartSummaryBuilder {
  private items: number[] | null = null;
  private total: number | null = null;

  load(items: number[]): void {
    this.items = items;
    this.total = null;
  }

  sum(): void {
    if (this.items === null) throw new Error("NOT_LOADED");
    this.total = this.items.reduce((a, b) => a + b, 0);
  }

  getTotal(): number {
    if (this.total === null) throw new Error("NOT_SUMMED");
    return this.total;
  }
}
```

**Hỏi:** Dấu hiệu Temporary Field là gì? Có thể thay bằng hàm nào?

Gợi ý: `items` và `total` chỉ sống để phục vụ một phép tính, còn caller phải nhớ `load → sum → getTotal`. Nếu không có lý do lưu trạng thái lâu hơn một lời gọi, một hàm `sumCartItems(items)` có kiểm tra đầu vào và trả tổng sẽ rõ ràng hơn. Nếu dữ liệu là tiền hoặc có giới hạn, phải giữ quy tắc số an toàn, không copy máy móc một phép `reduce` không kiểm chứng.

**Tình huống B — input đổi giữa hai pha.**

```ts
const rows = [{ sku: "A-01", quantity: 2, unitPriceVnd: 100_000 }];
const b = new SalesReportBuilderBefore();
b.prepare({ title: "A", lines: rows });
b.calculate();
rows[0].quantity = 4;
const text = b.render();
```

**Hỏi:** Vì sao output có thể sai dù `calculate()` đã hoàn tất?

Gợi ý: tổng được tính từ quantity = 2, nhưng `render()` đọc reference đang mang quantity = 4. Cần một snapshot nhất quán cho lần tính hoặc một hàm xử lý trọn lượt và trả kết quả bất biến. Việc thêm `readonly` vào tham số TypeScript không ngăn caller sửa mảng gốc.

**Tình huống C — có thật sự là field tạm?**

Một `Payment` có `status: "created" | "authorized" | "captured"` và `capturedAtMs: number | null`. `capturedAtMs` chỉ khác `null` sau khi thanh toán được capture.

**Hỏi:** Có nên xóa `capturedAtMs` chỉ vì trường này không luôn có giá trị?

Gợi ý: không mặc định. Nó có thể là **mốc nghiệp vụ của vòng đời thanh toán**, không phải kết quả tạm của một phương thức. Nên bảo vệ chuyển trạng thái và quan hệ `status === "captured"` với timestamp, đồng thời xác định đúng ý nghĩa của timestamp và khả năng rollback/refund. Nếu model có nhiều tổ hợp `null` không hợp lệ, xem xét kiểu trạng thái tường minh.

**Tình huống D — builder dùng qua `await`.**

```ts
async function buildA(shared: SalesReportBuilderBefore, input: SalesReportInput) {
  shared.prepare(input);
  await Promise.resolve(); // Cho tác vụ khác có cơ hội chạy.
  shared.calculate();
  return shared.render();
}
```

**Hỏi:** Điều gì xảy ra nếu tác vụ B gọi `shared.prepare(inputB)` trong khi A đang tạm dừng?

Gợi ý: A có thể tiếp tục tính từ input B vì trạng thái của instance đã bị thay. Dùng instance riêng cho mỗi job hoặc xử lý theo tham số cục bộ. Với state buộc chia sẻ, cần thiết kế ownership, serializing và concurrency phù hợp, không chỉ dùng `private`.

**Tình huống E — cache theo giá trị nguồn.**

Một công cụ dựng hình giữ `cachedSvg` vì việc render rất tốn CPU. Dữ liệu nguồn chỉ thay khi gọi `updateGeometry`, hàm này luôn xóa cache. `render` tính lại khi cache rỗng.

**Hỏi:** Đó có chắc là Temporary Field cần xóa không?

Gợi ý: chưa đủ bằng chứng. Cache có thể mang lại lợi ích hiệu năng được đo và có chính sách invalidation rõ. Cần kiểm tra mọi đường cập nhật geometry, tính đúng của key/cache và mức độ sử dụng lại, không chỉ thấy field `null`. Nếu caching không đem lại lợi ích hoặc stale bug lặp lại, mới cân nhắc bỏ hoặc thiết kế lại.

**Tình huống F — một job sinh file dài hàng giờ.**

Job có `phase`, `progressPercent`, `startedAtMs` và `completedAtMs`, được lưu để có thể khôi phục sau restart.

**Hỏi:** Có nên chuyển toàn bộ thành biến cục bộ của một request HTTP?

Gợi ý: không. Job có identity và vòng đời bền vững; trạng thái cần tồn tại qua request. Nên mô hình hóa các pha, điều kiện tiến độ, version và chuyển trạng thái thật sự. Đừng gọi mọi field theo giai đoạn là “temporary” chỉ vì nó có lúc chưa có giá trị.

**Tình huống G — giải pháp trông như đã hết field tạm.**

Một nhóm thay `SalesReportBuilderBefore` bằng `ReportContextSingleton` chứa `currentRows`, `currentTotals`, `currentTitle` và `currentOutput`, rồi cho mọi helper dùng singleton đó.

**Hỏi:** Đây có phải refactoring thành công?

Gợi ý: không. Các field vẫn sống qua nhiều lần xử lý và vẫn cần reset đúng, thậm chí bị chia sẻ rộng hơn. Đặt chúng trong context **sống riêng theo lượt**, truyền explicit hoặc dùng helper thuần mới có thể giải quyết vấn đề về vòng đời.

**Tình huống H — ngừng hỗ trợ giao thức builder.**

Một SDK đã công khai `prepare`, `calculate` và `render` cho nhiều phiên bản client. Team muốn thay bằng `generateSalesReport` rồi xóa ba method cũ trong cùng một bản vá.

**Hỏi:** Điều gì phải được làm ngoài việc test tổng tiền?

Gợi ý: rà soát contract và caller; xác định lộ trình migration, thời điểm cảnh báo deprecation, các lỗi công khai và cách xử lý tương thích. Có thể giữ adapter tạm, nhưng không tự tuyên bố tương đương toàn bộ khi chữ ký và thứ tự gọi thay đổi.

## 12. Checklist nhận diện đối tượng có trạng thái trung gian khó hiểu

### Nhận diện vòng đời

- Field này **đúng nghĩa trong cả vòng đời đối tượng**, hay chỉ có sau một lời gọi như `prepare`, `calculate` hoặc `render`?
- Có bao nhiêu pha thực sự có ý nghĩa? Những tổ hợp `null`/giá trị nào là không hợp lệ?
- Caller có phải nhớ thứ tự gọi để lấy được một kết quả đơn giản không?
- Có những trường phải reset hoặc tính lại đồng thời khi bắt đầu công việc mới không?
- Instance được tạo riêng cho một lượt hay có thể sống trong singleton, cache, DI container hoặc job chạy lâu?

### Kiểm chứng dữ liệu và lỗi

- Có giữ reference tới input mutable mà caller còn có thể sửa không?
- Các giá trị tính ra và các trường hiển thị có cùng thuộc **một snapshot dữ liệu** không?
- Nếu bước tính bị lỗi, instance còn ở pha nào? Có giữ kết quả cũ có thể bị đọc nhầm không?
- Test có bảo vệ thứ tự, giá trị biên, error paths, gọi lại instance và những trường hợp xen kẽ async quan trọng không?

### Chọn kỹ thuật phù hợp

- Biến cục bộ hoặc helper thuần có giải quyết được mà không cần thêm class không?
- Nếu dùng parameter object/method object, nó có **vòng đời theo một lần xử lý** và trách nhiệm rõ không?
- Nếu pha là nghiệp vụ thật, đã có state machine hoặc contract chuyển pha thay vì cờ rời rạc chưa?
- Nếu field là cache, có key, đo lợi ích, chính sách invalidation và test stale data không?
- Nếu đổi API công khai, đã xem xét caller, DI, lỗi và lộ trình tương thích chưa?
- Cấu trúc mới có giảm temporal coupling và gánh nặng reset mà **không** biến thành Long Method hay Lazy Class mới không?

**Điểm cần nhớ:** Temporary Field trở thành vấn đề khi **trạng thái của một bước xử lý ngắn sống bị kéo dài thành trạng thái của cả đối tượng**, khiến mọi người phải nhớ “đã gọi gì trước” và “field nào còn đúng”. Hãy kiểm chứng bằng bảng pha, call sites, test và lỗi thực tế; đưa dữ liệu trung gian về đúng vòng đời của nó, hoặc mô hình hóa pha tường minh nếu chúng là nghiệp vụ có thật. Đích đến là trách nhiệm rõ ràng, ít tổ hợp trạng thái vô nghĩa và hành vi được bảo vệ, chứ không phải xóa mọi field có lúc bằng `null`.
