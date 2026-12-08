# Đánh giá phương thức đa nhiệm bị điều khiển bởi cờ hoặc chế độ

Một API có phương thức `processInvoice(invoice, mode, notify, dryRun)`. Khi `mode` là `PREVIEW`, phương thức chỉ tính và trả bản xem trước. Khi `mode` là `ISSUE`, nó ghi hóa đơn vào database. Khi `notify` là `true`, nó gửi email; khi `dryRun` là `true`, nó bỏ qua một số thao tác ghi. Mỗi lần thêm một chế độ, người phát triển lại thêm nhánh điều kiện, sửa kiểu trả về, cập nhật test và phải hiểu những tổ hợp cờ nào được phép.

Đây là một dấu hiệu của **phương thức đa nhiệm bị điều khiển bởi cờ hoặc chế độ** (*flag arguments / mode parameters*). Một method đang nhận nhiều trách nhiệm hoặc nhiều workflow khác nhau, rồi dùng tham số để quyết định nhánh nào được chạy. Người gọi phải biết **ý nghĩa nội bộ của các cờ**, tránh tổ hợp không hợp lệ và dự đoán các side effect ẩn.

Không phải mọi tham số dạng cờ đều là code smell. Một tham số như `sortDirection`, `includeArchived` hoặc `locale` có thể mô tả dữ liệu/tuỳ chọn hợp lệ của cùng một thao tác. Cần điều tra khi tham số **đổi bản chất công việc, hợp đồng kết quả, quyền, trạng thái hoặc side effect**. Mục tiêu không phải xóa tất cả Boolean; mục tiêu là để API thể hiện đúng ý định và giữ các workflow riêng ở đúng nơi.

Bài thuộc chương **API và luồng xử lý** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, phát hiện rủi ro về trách nhiệm và khả năng bảo trì, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì sửa máy móc. Bài này tập trung vào **đánh giá phương thức đa nhiệm bị điều khiển bởi cờ hoặc chế độ**: cách nhận diện, phân biệt tuỳ chọn hợp lệ với workflow khác nhau, kiểm chứng bằng test và chọn kỹ thuật refactoring phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích flag argument, mode parameter và hiện tượng **Boolean blindness**.
2. Phân biệt tham số cấu hình dữ liệu với tham số chọn một workflow khác.
3. Nhận diện các dấu hiệu: nhánh lớn, tổ hợp cờ không hợp lệ, return type thay đổi và side effect phụ thuộc chế độ.
4. Đánh giá method bằng caller, contract, quyền, transaction, lỗi và lịch sử thay đổi.
5. Chọn giữa **Rename/Extract Method, Replace Parameter with Explicit Methods, Introduce Parameter Object, Strategy, State, Command** hoặc giữ cờ khi nó thực sự là một tuỳ chọn hợp lệ.
6. Viết test cho từng hành vi và side effect, không chỉ test giá trị trả về.
7. Chuyển API cũ an toàn, giữ compatibility và đo xem trách nhiệm đã được phân tách đúng chưa.

## 1. Flag argument và mode parameter là gì?

**Flag argument** là tham số dùng để bật/tắt một nhánh hành vi, thường là Boolean:

~~~typescript
function renderInvoice(invoice: Invoice, includeTax: boolean): string {
  // ...
}
~~~

**Mode parameter** là tham số chọn một trong nhiều chế độ thực thi, thường là enum/string union:

~~~typescript
type InvoiceMode = "PREVIEW" | "ISSUE" | "REISSUE";

function processInvoice(invoice: Invoice, mode: InvoiceMode): InvoiceResult {
  // ...
}
~~~

Cả hai đều có thể hợp lệ. Một Boolean có thể biểu đạt một thuộc tính dữ liệu thật, ví dụ `includeArchived` trong một truy vấn. Một mode cũng có thể là lựa chọn miền hợp lệ, ví dụ chế độ nén `FAST`/`BALANCED`/`SMALL`. Mùi xuất hiện khi tham số **điều khiển các trách nhiệm khác nhau** hoặc buộc caller biết chi tiết triển khai.

### 1.1. Vì sao Boolean dễ che ý nghĩa?

Xét lời gọi:

~~~typescript
processInvoice(invoice, true, false);
~~~

Người đọc phải tra định nghĩa để biết Boolean thứ nhất là gì, Boolean thứ hai là gì. Đây là **Boolean blindness**: kiểu dữ liệu chỉ nói `true/false`, không nói ý định. Tên biến tốt hơn có thể giúp:

~~~typescript
processInvoice(invoice, {
  isPreview: true,
  sendEmail: false
});
~~~

Nhưng đổi từ positional Boolean sang object **chỉ cải thiện cách đọc**, không tự giải quyết vấn đề nếu method vẫn làm nhiều workflow không liên quan.

### 1.2. Cờ không đồng nghĩa với smell

| Tham số | Vai trò thường gặp | Câu hỏi kiểm chứng |
| --- | --- | --- |
| `includeArchived: boolean` | Lọc thêm dữ liệu trong cùng một truy vấn | Kết quả có cùng contract và side effect không? |
| `sortDirection: "ASC" \| "DESC"` | Chọn thứ tự sắp xếp | Chỉ đổi thứ tự hay đổi workflow? |
| `locale: Locale` | Chọn cách định dạng | Có cùng trách nhiệm trình bày không? |
| `dryRun: boolean` | Có thể thay đổi việc ghi dữ liệu và side effect | Caller có cần hai workflow khác nhau không? |
| `isAdmin: boolean` | Có thể che quyết định authorization | Ai xác minh quyền và quyền có cần context khác không? |
| `mode: "PREVIEW" \| "ISSUE"` | Có thể chọn tính toán thuần hoặc phát hành có side effect | Hai chế độ có cùng hậu điều kiện không? |
| `retry: boolean` | Có thể bật một chiến lược lỗi/side effect khác | Retry thuộc caller, policy hay transport? |

Không quyết định bằng kiểu tham số. **Ý nghĩa của hành vi** mới là tiêu chí.

## 2. Khi nào một method đang làm nhiều workflow?

Một method có nhiều mode đáng điều tra khi các nhánh khác nhau về một hoặc nhiều điểm:

1. **Mục đích**: xem trước, phát hành, hủy, hoàn tiền là các use case khác nhau.
2. **Side effect**: một nhánh chỉ đọc, nhánh khác ghi DB, gửi email hoặc phát event.
3. **Hậu điều kiện**: một nhánh tạo bản nháp, nhánh khác tạo tài liệu pháp lý đã phát hành.
4. **Quyền**: một nhánh cần quyền xem, nhánh khác cần quyền phê duyệt.
5. **Lỗi**: một nhánh trả validation errors, nhánh khác có thể conflict hoặc provider timeout.
6. **Kiểu trả về**: một nhánh trả preview, nhánh khác trả ID đã lưu.
7. **Vòng đời**: một nhánh chạy đồng bộ, nhánh khác khởi tạo workflow bất đồng bộ.
8. **Lý do thay đổi**: một mode đổi theo quy tắc preview, mode khác đổi theo quy trình phát hành.

Một dấu hiệu mạnh là người gọi thường phải truyền **một giá trị cố định** cho cờ và mỗi caller chỉ dùng một nhánh. Ví dụ mọi nơi gọi `processInvoice(..., "PREVIEW")` hoặc `processInvoice(..., "ISSUE")`. Điều đó cho thấy API đang buộc caller chọn mode của một method có thể tách thành hai use case.

### 2.1. Các dấu hiệu trong source

- Một tham số Boolean được dùng trực tiếp trong nhiều `if`.
- Một enum/string mode điều khiển nhiều block lớn.
- Có nhánh chỉ chạy trong một mode, còn các mode khác bỏ qua.
- Return object có nhiều field optional vì mỗi mode trả một dạng kết quả.
- Method có tên chung như `process`, `handle`, `execute` nhưng làm nhiều việc.
- Có tổ hợp cờ không hợp lệ, ví dụ `preview && sendEmail`.
- Test phải tạo nhiều bộ setup khác nhau cho cùng một method.
- Một mode thêm mới buộc sửa hàng loạt caller và test.

Không cần tất cả dấu hiệu cùng xuất hiện. Hãy xem **mức khác biệt về contract và trách nhiệm**.

## 3. Ví dụ trước refactor: một phương thức tạo hoặc phát hành hóa đơn

Giả sử ứng dụng có yêu cầu:

- Người dùng có thể **xem trước** hóa đơn trước khi xác nhận.
- Khi xác nhận, hệ thống **phát hành** hóa đơn và lưu bản ghi.
- Hóa đơn đã phát hành có thể được gửi thông báo cho khách hàng theo lựa chọn của use case.

Code cũ gom cả hai mode và thông báo vào một method:

~~~typescript
type InvoiceLine = Readonly<{
  description: string;
  amountVnd: number;
}>;

type InvoiceInput = Readonly<{
  customerId: string;
  lines: readonly InvoiceLine[];
}>;

type InvoicePreview = Readonly<{
  customerId: string;
  lines: readonly InvoiceLine[];
  subtotalVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;

type IssuedInvoice = InvoicePreview & Readonly<{
  invoiceId: string;
  issuedAt: string;
}>;

type InvoiceResult =
  | Readonly<{ kind: "PREVIEW"; preview: InvoicePreview }>
  | Readonly<{ kind: "ISSUED"; invoice: IssuedInvoice }>;

type InvoiceMode = "PREVIEW" | "ISSUE";

interface InvoiceRepository {
  save(invoice: IssuedInvoice): Promise<void>;
}

interface InvoiceMailer {
  sendIssuedInvoice(invoice: IssuedInvoice): Promise<void>;
}

function calculatePreview(input: InvoiceInput): InvoicePreview {
  const subtotalVnd = input.lines.reduce(
    (sum, line) => sum + line.amountVnd,
    0
  );
  const taxVnd = Math.round(subtotalVnd * 0.1);
  return {
    customerId: input.customerId,
    lines: input.lines.map(line => ({ ...line })),
    subtotalVnd,
    taxVnd,
    totalVnd: subtotalVnd + taxVnd
  };
}

async function processInvoice(
  input: InvoiceInput,
  mode: InvoiceMode,
  sendEmail: boolean,
  dependencies: {
    repository: InvoiceRepository;
    mailer: InvoiceMailer;
    now: () => string;
    createId: () => string;
  }
): Promise<InvoiceResult> {
  const preview = calculatePreview(input);

  if (mode === "PREVIEW") {
    if (sendEmail) {
      throw new Error("Cannot email an invoice preview");
    }
    return { kind: "PREVIEW", preview };
  }

  const invoice: IssuedInvoice = {
    ...preview,
    invoiceId: dependencies.createId(),
    issuedAt: dependencies.now()
  };

  await dependencies.repository.save(invoice);

  if (sendEmail) {
    await dependencies.mailer.sendIssuedInvoice(invoice);
  }

  return { kind: "ISSUED", invoice };
}
~~~

Đoạn code có một phần dùng chung hợp lý: `calculatePreview` là phép tính thuần có thể dùng cho preview và issue. Nhưng `processInvoice` đồng thời điều phối **hai use case** và thêm một tuỳ chọn gửi email. Nó phải xử lý:

- Mode preview không được ghi dữ liệu.
- Mode issue phải tạo ID và thời điểm phát hành.
- Preview không được gửi email.
- Issue có thể gửi email hoặc không.
- Lỗi save khác lỗi gửi email.
- Return type thay đổi theo mode.

### 3.1. Vấn đề không chỉ là có hai nhánh

Một hàm có hai nhánh nhỏ không tự động là smell. Vấn đề là **mỗi nhánh đại diện một contract khác nhau**:

| Thuộc tính | PREVIEW | ISSUE |
| --- | --- | --- |
| Mục đích | Tính kết quả để xem trước | Phát hành hóa đơn |
| Ghi database | Không | Có |
| Tạo invoice ID | Không | Có |
| Có issued timestamp | Không | Có |
| Có thể gửi email | Không | Theo lựa chọn |
| Lỗi quan trọng | Input invalid | Input invalid, conflict, persistence |
| Kết quả | InvoicePreview | IssuedInvoice |

Caller muốn preview phải biết `mode`. Caller muốn issue cũng phải biết `mode`. Một API có tên chung khiến caller phải hiểu các mode để gọi đúng.

### 3.2. Tổ hợp tham số có hợp lệ không?

Với hai mode và một Boolean, có bốn tổ hợp:

| mode | sendEmail | Ý nghĩa | Hợp lệ? |
| --- | --- | --- | --- |
| PREVIEW | false | Xem trước | Có |
| PREVIEW | true | Gửi email cho bản chưa phát hành | Không |
| ISSUE | false | Phát hành, không gửi email | Có |
| ISSUE | true | Phát hành và gửi email | Có |

Một phần API contract phải được dành để **từ chối tổ hợp vô nghĩa**. Khi thêm một Boolean khác như `dryRun`, số tổ hợp tăng lên 8; với ba Boolean là 8, bốn Boolean là 16. Không phải tất cả tổ hợp đều hợp lệ hoặc cần được hỗ trợ.

### 3.3. Đồ thị nhánh

~~~mermaid
flowchart TD
  START["processInvoice(input, mode, sendEmail)"] --> CALC["Tính preview"]
  CALC --> MODE{"mode?"}
  MODE -->|PREVIEW| VALID{"sendEmail?"}
  VALID -->|Có| ERROR["Throw: không gửi preview"]
  VALID -->|Không| PREVIEW["Trả PREVIEW"]
  MODE -->|ISSUE| CREATE["Tạo ID và issuedAt"]
  CREATE --> SAVE["Lưu hóa đơn"]
  SAVE --> NOTIFY{"sendEmail?"}
  NOTIFY -->|Có| EMAIL["Gửi email"]
  NOTIFY -->|Không| RETURN["Trả ISSUED"]
  EMAIL --> RETURN
~~~

Sơ đồ cho thấy method có hai luồng chính và một quyết định phụ. Nếu các mode tiếp tục tăng, luồng điều khiển và setup test sẽ phình ra.

## 4. Phân biệt tuỳ chọn hợp lệ với workflow khác

Một câu hỏi hữu ích:

> Nếu bỏ tham số này, method còn biểu đạt được một hành động nghiệp vụ nhất quán không?

Và:

> Hai giá trị của tham số có cùng tiền điều kiện, hậu điều kiện, lỗi và loại side effect không?

### 4.1. Ví dụ tuỳ chọn dữ liệu hợp lệ

~~~typescript
type InvoiceQuery = Readonly<{
  customerId: string;
  includeArchived: boolean;
  sort: "NEWEST" | "OLDEST";
}>;

interface InvoiceReader {
  list(query: InvoiceQuery): Promise<readonly InvoiceSummary[]>;
}
~~~

`includeArchived` và `sort` điều chỉnh **tập dữ liệu/thứ tự** của cùng một thao tác đọc. Chúng không biến truy vấn thành phát hành hóa đơn, không tạo side effect và không đổi loại kết quả. Có thể giữ các tham số này nếu semantics rõ.

### 4.2. Ví dụ mode biểu đạt thuật toán hợp lệ

~~~typescript
type CompressionLevel = "FAST" | "BALANCED" | "SMALL";

function compress(
  input: Uint8Array,
  level: CompressionLevel
): Uint8Array {
  // Chọn trade-off thuật toán nén trong cùng một contract.
  return compressionEngine.compress(input, level);
}
~~~

Các chế độ khác nhau về tốc độ và kích thước, nhưng **cùng mục tiêu, cùng loại đầu ra và cùng contract**. Có thể giữ mode nếu caller cần chọn trade-off này.

### 4.3. Ví dụ workflow khác nên tách

~~~typescript
async function handleSubscription(
  subscription: Subscription,
  mode: "PREVIEW_RENEWAL" | "CHARGE_RENEWAL" | "CANCEL"
): Promise<unknown> {
  // Mỗi mode có quyền, side effect, kết quả và lỗi khác nhau.
}
~~~

Preview renewal, charge renewal và cancel là ba use case có hậu điều kiện khác. Một mode duy nhất có thể khiến method thành một **dispatcher cho nhiều command**. Tách use case thường làm ý định rõ hơn.

### 4.4. Bảng quyết định

| Câu hỏi | Giữ tham số có thể phù hợp | Nên xem xét tách |
| --- | --- | --- |
| Có cùng mục đích nghiệp vụ? | Có | Không |
| Có cùng hậu điều kiện? | Có | Không |
| Có cùng loại side effect? | Có | Không |
| Chỉ thay đổi filter/format/trade-off? | Có | Không nhất thiết |
| Có nhánh ghi dữ liệu và nhánh chỉ đọc? | Hiếm khi | Thường nên tách |
| Có mode cần quyền khác nhau? | Có thể nếu policy được khai báo rõ | Thường nên tách use case |
| Có return type khác nhau? | Có thể với union có ý nghĩa | Nếu phản ánh workflow riêng |
| Caller thường chỉ dùng một mode cố định? | Có thể là API thừa | Tín hiệu mạnh để tách |
| Tổ hợp tham số không hợp lệ nhiều? | Không | Tách hoặc dùng kiểu loại trừ |

## 5. Đọc call site trước khi đổi API

Không refactor chỉ bằng cách xem thân method. Hãy tìm **ai gọi nó và caller muốn làm gì**.

Ví dụ:

~~~typescript
// Quote controller
await processInvoice(input, "PREVIEW", false, deps);

// Issue command handler
await processInvoice(input, "ISSUE", true, deps);

// Internal batch issue
await processInvoice(input, "ISSUE", false, deps);
~~~

Ba caller thể hiện hai use case:

- Quote controller chỉ muốn **preview**.
- Issue command muốn **phát hành**.
- Batch job cũng muốn **phát hành**, nhưng không gửi email trực tiếp.

Việc caller phải truyền chuỗi `"PREVIEW"`/`"ISSUE"` và Boolean cho biết **ý định có thể đặt ngay trong tên use case**. Nhưng cần xem còn caller nào sử dụng một mode linh hoạt thực sự không, ví dụ một admin tool có thể chọn mode theo cấu hình.

### 5.1. Lập ma trận caller

| Caller | Mode truyền | Cờ khác | Hành vi caller cần |
| --- | --- | --- | --- |
| QuoteController | PREVIEW | false | Nhận preview để hiển thị |
| IssueInvoiceHandler | ISSUE | true | Phát hành và yêu cầu thông báo |
| RenewalBatchJob | ISSUE | false | Phát hành hàng loạt, notification qua batch channel |
| AdminPreviewTool | PREVIEW | false | Kiểm tra giá trước khi duyệt |

Nếu **mỗi caller luôn truyền một tổ hợp cố định**, method có thể đang cung cấp một API tổng quát không cần thiết. Nếu một caller thật sự cần chọn mode động, hãy xem đó là một use case điều phối có chủ đích hay dấu hiệu abstraction đang đặt sai tầng.

### 5.2. Những thứ cần đọc ở caller

- Ai quyết định mode? Controller, domain, feature flag, config hay người dùng?
- Cờ được chọn theo input nghiệp vụ hay theo chi tiết kỹ thuật?
- Caller có phải kiểm tra mode trước khi xử lý kết quả không?
- Có caller nào dựa vào một side effect chỉ xảy ra trong một nhánh?
- Có caller nào bắt exception do tổ hợp cờ không hợp lệ?
- Có test nào mock method và xác minh đúng thứ tự side effect?
- Thay đổi một mode có buộc sửa caller dùng mode khác không?

**Caller thường cho thấy abstraction thực sự cần gì** rõ hơn tên method.

## 6. Chọn kỹ thuật refactoring theo nguyên nhân

Không phải cứ thấy Boolean là tách thành class. Có nhiều cách phù hợp:

| Kỹ thuật | Khi dùng | Kết quả mong muốn |
| --- | --- | --- |
| **Rename Parameter / Use Named Options** | Chỉ cần làm ý định rõ hơn | Giảm Boolean blindness |
| **Replace Parameter with Explicit Methods** | Mỗi mode là một hành động riêng | Caller gọi method theo ý định |
| **Extract Method** | Một nhánh có logic thuần, độc lập | Tách thuật toán nhưng chưa chắc tách use case |
| **Introduce Parameter Object** | Nhiều input đi cùng nhau và cùng một ý nghĩa | Contract đầu vào có tên và validation |
| **Strategy** | Cùng một hành động nhưng có nhiều thuật toán thay thế | Tách thuật toán khỏi caller |
| **State** | Hành vi phụ thuộc trạng thái vòng đời của object | Mỗi state quản lý chuyển trạng thái hợp lệ |
| **Command / Use Case Object** | Mỗi yêu cầu có input, quyền và side effect riêng | Mỗi command có một contract |
| **Separate Query from Modifier** | Một mode đọc, mode khác ghi | Tách query khỏi command |
| **Move Method** | Logic thuộc sai object/module | Đưa hành vi về đúng owner |
| **Replace Conditional with Polymorphism** | Có biến thể hành vi thực và ổn định | Giảm điều kiện phân tán, giữ contract |

Hãy chọn kỹ thuật dựa trên **điểm khác biệt về trách nhiệm**, không dựa vào số lượng tham số.

## 7. Refactor ví dụ: tách Preview và Issue thành hai use case

Ta giữ phép tính chung thuần, nhưng tách hai workflow:

~~~typescript
interface InvoicePricing {
  calculate(input: InvoiceInput): InvoicePreview;
}

class DefaultInvoicePricing implements InvoicePricing {
  calculate(input: InvoiceInput): InvoicePreview {
    const subtotalVnd = input.lines.reduce(
      (sum, line) => sum + line.amountVnd,
      0
    );
    const taxVnd = Math.round(subtotalVnd * 0.1);
    return {
      customerId: input.customerId,
      lines: input.lines.map(line => ({ ...line })),
      subtotalVnd,
      taxVnd,
      totalVnd: subtotalVnd + taxVnd
    };
  }
}

class PreviewInvoice {
  constructor(private readonly pricing: InvoicePricing) {}

  execute(input: InvoiceInput): InvoicePreview {
    return this.pricing.calculate(input);
  }
}

interface InvoiceIssuer {
  issue(preview: InvoicePreview): Promise<IssuedInvoice>;
}

class IssueInvoice {
  constructor(
    private readonly pricing: InvoicePricing,
    private readonly issuer: InvoiceIssuer
  ) {}

  execute(input: InvoiceInput): Promise<IssuedInvoice> {
    const preview = this.pricing.calculate(input);
    return this.issuer.issue(preview);
  }
}
~~~

Hai use case có tên và return type rõ:

- `PreviewInvoice.execute()` chỉ trả `InvoicePreview`.
- `IssueInvoice.execute()` trả `IssuedInvoice` và delegate việc phát hành cho issuer.

`InvoicePricing` được dùng chung vì phép tính là cùng một hành vi thuần. **Tách use case không có nghĩa phải copy công thức**.

### 7.1. Orchestration và notification

Việc phát hành hóa đơn có thể phát một event `InvoiceIssued`. Notification consumer xử lý event và gửi email theo policy riêng:

~~~typescript
type InvoiceIssued = Readonly<{
  eventId: string;
  invoiceId: string;
  customerId: string;
}>;

interface InvoiceTransaction {
  saveInvoiceAndOutbox(
    invoice: IssuedInvoice,
    event: InvoiceIssued
  ): Promise<void>;
}

class DefaultInvoiceIssuer implements InvoiceIssuer {
  constructor(
    private readonly transaction: InvoiceTransaction,
    private readonly createId: () => string,
    private readonly now: () => string
  ) {}

  async issue(preview: InvoicePreview): Promise<IssuedInvoice> {
    const invoice: IssuedInvoice = {
      ...preview,
      invoiceId: this.createId(),
      issuedAt: this.now()
    };
    const event: InvoiceIssued = {
      eventId: this.createId(),
      invoiceId: invoice.invoiceId,
      customerId: invoice.customerId
    };
    await this.transaction.saveInvoiceAndOutbox(invoice, event);
    return invoice;
  }
}
~~~

Đoạn này minh họa **atomic persistence** của invoice và outbox record trong cùng transaction. Nó chưa triển khai worker đọc outbox, retry, idempotency hoặc email provider. Một hệ thống thật cần bảo đảm:

- Invoice và outbox record commit cùng nhau.
- Worker gửi event có idempotency key và xử lý duplicate.
- Email failure không làm invoice đã phát hành biến mất.
- Retry không phát hành invoice trùng.
- Quyết định có gửi email hay không nằm ở notification policy/caller có thẩm quyền.

Nếu use case nghiệp vụ thật yêu cầu **phát hành nhưng không thông báo**, có thể lưu preference hoặc command riêng. Không nhất thiết biến notification thành một Boolean trong mọi method; hãy giữ ý định ở nơi có owner.

### 7.2. Không bắt buộc tạo class cho mọi method

Nếu hệ thống nhỏ, hai hàm tường minh có thể đủ:

~~~typescript
function previewInvoice(
  input: InvoiceInput,
  pricing: InvoicePricing
): InvoicePreview {
  return pricing.calculate(input);
}

async function issueInvoice(
  input: InvoiceInput,
  pricing: InvoicePricing,
  issuer: InvoiceIssuer
): Promise<IssuedInvoice> {
  const preview = pricing.calculate(input);
  return issuer.issue(input, preview);
}
~~~

Class use case hữu ích khi cần dependency, lifecycle, transaction hoặc testing boundary. Không tạo hierarchy/command bus chỉ để thay một Boolean nếu một hàm thuần tên rõ đã giải quyết vấn đề.

## 8. Khi Strategy phù hợp hơn Explicit Methods

Hai chế độ có thể là **hai thuật toán thay thế nhau của cùng một hành động**, chứ không phải hai workflow. Ví dụ một bộ chọn phí giao hàng có hai chiến lược:

~~~typescript
type DeliveryInput = Readonly<{
  zone: "LOCAL" | "REMOTE";
  weightGrams: number;
}>;

interface DeliveryPricingStrategy {
  calculate(input: DeliveryInput): number;
}

class FlatDeliveryPricing implements DeliveryPricingStrategy {
  calculate(input: DeliveryInput): number {
    return input.zone === "LOCAL" ? 20_000 : 40_000;
  }
}

class WeightBasedDeliveryPricing implements DeliveryPricingStrategy {
  calculate(input: DeliveryInput): number {
    const base = input.zone === "LOCAL" ? 15_000 : 30_000;
    const extraKg = Math.max(
      0,
      Math.ceil(input.weightGrams / 1000) - 1
    );
    return base + extraKg * 5_000;
  }
}

class DeliveryQuoteService {
  constructor(private readonly strategy: DeliveryPricingStrategy) {}

  quote(input: DeliveryInput): number {
    return this.strategy.calculate(input);
  }
}
~~~

Ở đây cả hai strategy đều **trả một phí giao hàng theo cùng contract**. Caller không cần chọn một workflow khác; composition root hoặc policy quyết định strategy nào được inject.

### 8.1. Không tạo Strategy cho mỗi Boolean

Nếu một method có 5 Boolean, không nên mặc định tạo 32 Strategy tương ứng. Trước hết phân loại:

- Cờ nào là input dữ liệu?
- Cờ nào chọn thuật toán?
- Cờ nào bật side effect?
- Cờ nào chỉ tồn tại do API cũ?
- Có tổ hợp nào không hợp lệ?

Strategy chỉ nên mô hình hóa **một chiều biến thể thuật toán có ý nghĩa**. Nếu các cờ thay đổi workflow, hãy tách use case hoặc command.

## 9. Khi State phù hợp hơn mode parameter

Mode parameter đôi khi đang mô phỏng trạng thái của một đối tượng:

~~~typescript
function approveInvoice(
  invoice: Invoice,
  mode: "DRAFT" | "ISSUED" | "CANCELLED"
): Invoice {
  // ...
}
~~~

Nếu một invoice có vòng đời:

~~~text
DRAFT -> ISSUED -> PAID
   \       |
    \      -> CANCELLED (theo policy)
     -> VOIDED (nếu chưa phát hành)
~~~

thì trạng thái nên được biểu diễn trong **domain model và state transition**, không phải caller truyền một chuỗi mode tùy ý mỗi lần gọi.

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED" | "PAID" | "CANCELLED";

type Invoice = Readonly<{
  id: string;
  status: InvoiceStatus;
  totalVnd: number;
}>;

function markInvoicePaid(invoice: Invoice): Invoice {
  if (invoice.status !== "ISSUED") {
    throw new Error("Only an issued invoice can be paid");
  }
  return { ...invoice, status: "PAID" };
}
~~~

State pattern với class riêng cho từng trạng thái chỉ cần khi behavior theo state đủ phức tạp. Một union type và các hàm transition rõ ràng có thể đơn giản hơn.

## 10. Command và parameter object: làm rõ ý định đầu vào

Nếu một use case có nhiều input, command object có thể giúp contract tự mô tả:

~~~typescript
type IssueInvoiceCommand = Readonly<{
  customerId: string;
  lines: readonly InvoiceLine[];
  idempotencyKey: string;
  requestedBy: string;
}>;

interface IssueInvoiceHandler {
  execute(command: IssueInvoiceCommand): Promise<IssuedInvoice>;
}
~~~

Command này biểu đạt **một hành động phát hành**. Nó không cần `mode` vì bản thân tên và contract đã xác định workflow. Nếu cần preview, đó là một query/use case khác với input riêng:

~~~typescript
type PreviewInvoiceQuery = Readonly<{
  customerId: string;
  lines: readonly InvoiceLine[];
}>;

interface PreviewInvoiceHandler {
  execute(query: PreviewInvoiceQuery): Promise<InvoicePreview>;
}
~~~

Không phải mọi input đều cần class riêng. Type alias hoặc object literal có thể đủ. Điều quan trọng là **command không mang các cờ cho phép biến nó thành một command khác**.

## 11. Test sau refactor: kiểm tra hành vi và side effect

Test cho method cũ có thể tập trung vào bảng tổ hợp mode/flag. Sau khi tách, test nên phản ánh contract của từng use case.

### 11.1. Test Preview không ghi dữ liệu

~~~typescript
import { describe, expect, it, vi } from "vitest";

describe("PreviewInvoice", () => {
  it("chỉ tính và trả preview", () => {
    const pricing: InvoicePricing = {
      calculate: vi.fn(() => ({
        customerId: "customer-1",
        lines: [{ description: "Service", amountVnd: 100_000 }],
        subtotalVnd: 100_000,
        taxVnd: 10_000,
        totalVnd: 110_000
      }))
    };

    const useCase = new PreviewInvoice(pricing);
    const result = useCase.execute({
      customerId: "customer-1",
      lines: [{ description: "Service", amountVnd: 100_000 }]
    });

    expect(result).toEqual({
      customerId: "customer-1",
      lines: [{ description: "Service", amountVnd: 100_000 }],
      subtotalVnd: 100_000,
      taxVnd: 10_000,
      totalVnd: 110_000
    });
    expect(pricing.calculate).toHaveBeenCalledOnce();
  });
});
~~~

Ở đây PreviewInvoice không nhận repository hay mailer, nên **không thể vô tình ghi invoice hoặc gửi email qua các dependency đó**. Đây là lợi ích của contract hẹp, dù vẫn cần kiểm tra các dependency khác mà pricing có thể sử dụng.

### 11.2. Test Issue lưu hóa đơn và outbox

~~~typescript
describe("DefaultInvoiceIssuer", () => {
  it("lưu invoice và event trong cùng transaction port", async () => {
    const saveInvoiceAndOutbox = vi.fn(async (
      _invoice: IssuedInvoice,
      _event: InvoiceIssued
    ) => {});
    const issuer = new DefaultInvoiceIssuer(
      { saveInvoiceAndOutbox },
      (() => {
        let nextId = 0;
        return () => "id-" + String(++nextId);
      })(),
      () => "2026-12-08T10:00:00.000Z"
    );
    const preview: InvoicePreview = {
      customerId: "customer-1",
      lines: [{ description: "Service", amountVnd: 100_000 }],
      subtotalVnd: 100_000,
      taxVnd: 10_000,
      totalVnd: 110_000
    };

    const result = await issuer.issue(preview);

    expect(result.invoiceId).toBe("id-1");
    expect(result.issuedAt).toBe("2026-12-08T10:00:00.000Z");
    expect(saveInvoiceAndOutbox).toHaveBeenCalledOnce();
    expect(saveInvoiceAndOutbox).toHaveBeenCalledWith(
      expect.objectContaining({ invoiceId: "id-1" }),
      expect.objectContaining({
        eventId: "id-2",
        invoiceId: "id-1",
        customerId: "customer-1"
      })
    );
  });
});
~~~

Mock test chứng minh issuer gọi đúng port. **Nó chưa chứng minh database thực có transaction atomic**; cần integration test với adapter DB hoặc kiểm tra transaction behavior riêng.

### 11.3. Test Strategy theo cùng contract

~~~typescript
describe("DeliveryQuoteService", () => {
  it("có thể dùng flat pricing", () => {
    const service = new DeliveryQuoteService(
      new FlatDeliveryPricing()
    );
    expect(service.quote({
      zone: "LOCAL",
      weightGrams: 1500
    })).toBe(20_000);
  });

  it("có thể dùng weight-based pricing", () => {
    const service = new DeliveryQuoteService(
      new WeightBasedDeliveryPricing()
    );
    expect(service.quote({
      zone: "LOCAL",
      weightGrams: 1500
    })).toBe(20_000);
  });
});
~~~

Hai test có cùng input/output contract. Nếu một strategy thực tế cần async hoặc trả estimated fee thay vì committed fee, không ép nó vào interface chỉ để giữ polymorphism.

### 11.4. Test ma trận cờ cho API cũ

Trước khi xóa API cũ, có thể giữ characterization tests:

| Mode | sendEmail | Expected |
| --- | --- | --- |
| PREVIEW | false | Preview, không save, không email |
| PREVIEW | true | Reject |
| ISSUE | false | Save, không email |
| ISSUE | true | Save và yêu cầu notification |

Test này giúp xác nhận behavior cũ trong migration. Sau khi callers chuyển sang use case tách, có thể bỏ API cũ theo kế hoạch.

## 12. Kiểm tra số nhánh và tổ hợp trạng thái

Số lượng cờ là một tín hiệu, nhưng **không phải thước đo độc lập**.

### 12.1. Tổ hợp Boolean

Với `n` cờ Boolean độc lập, số tổ hợp lý thuyết là:

\[
2^n
\]

| Số cờ | Tổ hợp lý thuyết |
| ---: | ---: |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |

Không phải mọi tổ hợp đều cần test nếu contract loại trừ một số tổ hợp. Nhưng nếu method có nhiều cờ và **không có quy tắc loại trừ được mô tả**, người gọi dễ tạo trạng thái không hợp lệ.

### 12.2. Đo điều gì?

| Tín hiệu | Cách kiểm tra | Giới hạn |
| --- | --- | --- |
| Số cờ điều khiển workflow | Đếm tham số Boolean/mode dùng trong nhánh | Một cờ dữ liệu có thể hoàn toàn hợp lệ |
| Số nhánh theo mode | Đọc control-flow hoặc coverage report | Nhiều nhánh không tự động là smell |
| Số tổ hợp bị cấm | Đặc tả và test | Có thể được xử lý bằng type/validation |
| Số caller truyền cùng mode cố định | Search call sites | Caller có thể là adapter hợp lệ |
| Số return shape | Xem union/optional fields | Union có thể là contract đúng nếu kết quả thực sự biến thể |
| Số side effect theo mode | Theo dõi DB, event, email, external calls | Một command có thể có nhiều side effect liên quan |
| Co-change theo mode | Lịch sử PR và issue | PR có thể gom việc không liên quan |
| Test setup khác nhau | So sánh dependency fixtures | Khác setup có thể do môi trường |

### 12.3. Không tối ưu chỉ số bằng cách tạo thêm class

Tách một method 100 dòng thành 12 class có thể giảm cyclomatic complexity ở method cũ nhưng tăng coupling, navigation cost và boilerplate. Hãy đánh giá:

- Tên use case có rõ hơn không?
- Caller có cần hiểu ít chi tiết hơn không?
- Các dependency có được thu hẹp theo trách nhiệm không?
- Có giảm tổ hợp trạng thái không hợp lệ không?
- Có giữ behavior và side effect không?

## 13. Khi giữ flag là quyết định tốt

Một tham số nên được giữ nếu nó mô tả **một lựa chọn cùng contract** và caller cần chọn nó một cách tự nhiên.

Ví dụ:

~~~typescript
type SearchOptions = Readonly<{
  includeArchived: boolean;
  sort: "NEWEST" | "OLDEST";
  pageSize: number;
}>;

interface SearchInvoices {
  execute(options: SearchOptions): Promise<readonly InvoiceSummary[]>;
}
~~~

Tất cả lựa chọn đều thay đổi **cách truy vấn cùng loại dữ liệu**. Không có side effect phát hành, không có loại kết quả khác, không có quyền khác.

### 13.1. Cờ là dữ liệu nghiệp vụ có thể hợp lệ

Một cờ như `isTaxExempt` có thể là thuộc tính đã được xác minh của đối tượng hoặc kết quả policy. Nhưng caller không nên tự truyền Boolean không nguồn gốc để bỏ thuế:

~~~typescript
// Dễ bị lạm dụng: caller tự quyết định miễn thuế.
calculateTotal(subtotalVnd, true);
~~~

Thay vào đó, đầu vào nên là **kết quả có provenance**:

~~~typescript
type TaxTreatment =
  | Readonly<{ kind: "TAXABLE"; rateBps: number }>
  | Readonly<{ kind: "EXEMPT"; certificateId: string }>;
~~~

Policy/authorization xác minh certificate và tạo `TaxTreatment`. Cờ Boolean thuần không biểu đạt được nguồn, hiệu lực hoặc lý do miễn thuế.

### 13.2. Cờ chọn format có thể hợp lý

`format: "PDF" | "CSV"` có thể là một tham số hợp lệ nếu thao tác là **export cùng một báo cáo**, contract là một artifact có format được chọn. Nhưng nếu PDF cần chữ ký, lưu trữ pháp lý và phát hành, còn CSV chỉ tải tạm, hai nhánh có thể là workflow khác. Hãy xem hậu điều kiện chứ không dựa vào tên enum.

## 14. Khi mode parameter cần được thay bằng Explicit Methods

Một quy tắc thực tế: **nếu người gọi đã biết mình muốn làm gì, hãy để method name thể hiện ý định đó**.

Trước:

~~~typescript
invoiceService.process(invoice, "PREVIEW");
invoiceService.process(invoice, "ISSUE");
invoiceService.process(invoice, "CANCEL");
~~~

Sau:

~~~typescript
invoiceService.preview(invoice);
invoiceService.issue(invoice);
invoiceService.cancel(invoice);
~~~

Ba method có thể dùng helper chung cho validation, mapping hoặc pure calculation. Nhưng mỗi method có contract riêng:

| Method | Contract |
| --- | --- |
| `preview` | Không ghi, trả preview |
| `issue` | Phát hành một lần theo idempotency/transaction policy |
| `cancel` | Chỉ hủy nếu trạng thái cho phép, có lý do và audit |

Không nhất thiết ba method phải nằm trong một class. Nếu chúng có owner, permission và lifecycle khác nhau, tách thành use case/handler riêng có thể rõ hơn.

### 14.1. Dùng union type khi một command thực sự có outcome nhiều dạng

Đôi khi caller không chọn mode mà hệ thống trả về trạng thái kết quả:

~~~typescript
type PaymentOutcome =
  | Readonly<{ kind: "CAPTURED"; paymentId: string }>
  | Readonly<{ kind: "PENDING"; reference: string }>
  | Readonly<{ kind: "DECLINED"; reason: string }>;
~~~

Đây không phải flag argument. Union type **mô tả outcome** mà caller phải xử lý. Đừng biến outcome thành Boolean như `success` và giấu lý do/pending state nếu caller cần biết.

## 15. Các bẫy khi refactor method có cờ

### Bẫy A — Xóa mọi Boolean

`includeArchived` hoặc `isDescending` có thể là option hợp lệ. Không tách method cho mỗi giá trị nếu contract vẫn là cùng một truy vấn.

### Bẫy B — Đổi Boolean thành enum nhưng vẫn giữ mọi workflow trong một method

`mode: "PREVIEW" | "ISSUE"` dễ đọc hơn Boolean nhưng không làm các nhánh trở thành một trách nhiệm. Cần xem contract và side effect.

### Bẫy C — Đổi positional flags thành object rồi kết luận xong

`{ preview: true, sendEmail: false }` dễ đọc hơn `true, false` nhưng vẫn có tổ hợp sai và workflow trộn lẫn.

### Bẫy D — Tách method nhưng copy thuật toán

Tạo `previewInvoice` và `issueInvoice` rồi chép hai công thức tính giá sẽ tạo **Duplicate Code**. Giữ phép tính thuần chung qua Pricing component/policy.

### Bẫy E — Tạo một class cho từng cờ

`PreviewModeHandler`, `EmailModeHandler`, `DryRunModeHandler` có thể tạo quá nhiều abstraction nếu chỉ là một điều kiện nhỏ. Chọn class/use case khi có contract, dependency hoặc lifecycle riêng.

### Bẫy F — Strategy cho những hành động không cùng contract

Preview và Issue không nhất thiết là hai Strategy của một hành vi. Một bên đọc, một bên ghi và có hậu điều kiện khác. Explicit use cases thường phù hợp hơn.

### Bẫy G — Tạo một method tên mới nhưng giữ flag ẩn

`issueInvoice(input, options)` vẫn có thể chứa `dryRun`, `skipSave`, `sendEmail` và `force`. Tên rõ không thay thế việc thiết kế contract.

### Bẫy H — Không xét quyền

Preview có thể cho user quyền xem, Issue yêu cầu quyền phát hành, Cancel cần quyền quản trị. Không truyền `isAdmin` từ client để quyết định quyền; authorization phải được kiểm tra từ identity/context tin cậy.

### Bẫy I — Không xét idempotency

Issue có thể được gọi lại do retry. Tách method nhưng không có idempotency key có thể tạo hóa đơn trùng. Test duplicate command và retry.

### Bẫy J — Gửi email trong transaction

Nếu DB commit nhưng email lỗi, retry toàn bộ method có thể phát hành trùng invoice. Outbox/event và worker có idempotency thường phù hợp hơn.

### Bẫy K — Thay đổi return type âm thầm

Caller cũ có thể giả định method luôn trả Invoice. Nếu preview trả object không có ID, cần union hoặc API tách; không trả ID giả/chuỗi rỗng để thỏa type.

### Bẫy L — Giữ mode để tương thích mà không deprecate

Một wrapper API cũ có thể cần tồn tại, nhưng phải có migration plan, usage metric và tiêu chí xóa. Nếu không, mode parameter vẫn tiếp tục được dùng.

### Bẫy M — Tách code nhưng không tách ownership

Hai method mới vẫn gọi một manager khổng lồ biết cả preview, issue, email, tax, persistence. Hãy xem dependency và lý do thay đổi, không chỉ method count.

### Bẫy N — Tách workflow nhưng bỏ qua side effect

Một test chỉ kiểm tra kết quả trả về có thể bỏ sót event, audit hoặc notification bị gửi sai. Test observable effects.

### Bẫy O — Dùng mode từ input không tin cậy

Client gửi `mode` có thể chọn nhánh nội bộ nhạy cảm. Parse và authorize ở boundary; không cho input bên ngoài quyết định chế độ quản trị.

## 16. Liên hệ với các code smell khác trong module

| Code smell | Quan hệ với flag/mode method | Điều cần kiểm tra |
| --- | --- | --- |
| **Long Method** | Mỗi mode thêm một block lớn | Có nhiều use case trong cùng thân hàm không? |
| **Large Class** | Một service chứa mọi mode và dependency | Có nhiều lý do thay đổi không? |
| **Duplicate Code** | Các nhánh copy validation/calculation | Phần chung có cùng semantics không? |
| **Feature Envy** | Nhánh mode đọc sâu dữ liệu của module khác | Hành vi có thuộc owner khác không? |
| **Shotgun Surgery** | Thêm mode phải sửa nhiều caller/switch | Mode có bị phân tán qua API và consumers không? |
| **Inconsistent Interfaces** | Cùng method trả kết quả khác nghĩa theo mode | Caller có thể hiểu contract mà không biết loại cụ thể không? |
| **Parallel Inheritance Hierarchies** | Mỗi mode kéo theo nhiều handler/calculator/presenter | Có trục biến thiên nào bị nhân bản không? |
| **Middle Man** | Wrapper chỉ chuyển tiếp mode sang một handler | Wrapper có bảo vệ boundary/compatibility không? |
| **Speculative Generality** | Một API hỗ trợ hàng loạt mode chưa có nhu cầu | Có consumer và use case thật không? |
| **Repeated Conditionals** | Nhiều nơi tự kiểm tra cùng mode | Quyết định mode có thuộc composition/use case owner không? |

Một mode parameter có thể là **triệu chứng** của vấn đề sâu hơn: module đang nhận quá nhiều trách nhiệm hoặc API không phản ánh workflow. Đừng chỉ xóa cờ mà bỏ qua nguyên nhân.

## 17. Bài tập đánh giá phương thức đa nhiệm

Với mỗi tình huống, hãy trả lời: **(1)** tham số là dữ liệu hay chọn workflow, **(2)** hai nhánh có cùng contract không, **(3)** caller nào dùng mỗi giá trị, **(4)** kỹ thuật nào phù hợp, **(5)** test nào bảo vệ behavior?

### Tình huống A — Preview và Issue

`createInvoice(input, mode)` có một nhánh chỉ tính, một nhánh lưu invoice và phát event.

**Gợi ý:** Hai workflow có side effect/hậu điều kiện khác nhau. Tách PreviewInvoice và IssueInvoice, giữ Pricing calculation chung. Test preview không ghi, issue lưu invoice/outbox.

### Tình huống B — Include archived

`listInvoices(customerId, includeArchived)` trả cùng kiểu danh sách và chỉ thay điều kiện truy vấn.

**Gợi ý:** Có thể giữ flag/options. Đảm bảo semantics archive và authorization rõ; test cả hai tập dữ liệu.

### Tình huống C — Export PDF hoặc CSV

`exportReport(format)` trả file cùng một report nhưng serialization khác.

**Gợi ý:** Có thể giữ enum nếu cùng workflow và contract artifact; dùng formatter/Strategy nếu thuật toán định dạng thay thế nhau. Nếu một format có side effect pháp lý riêng, đánh giá tách use case.

### Tình huống D — Charge hoặc Refund

`processPayment(mode)` có nhánh charge và refund, khác quyền, idempotency, ledger entry và error handling.

**Gợi ý:** Tách command ChargePayment và RefundPayment. Không dùng một method với mode nếu hậu điều kiện khác; test ledger, duplicate request và authorization.

### Tình huống E — Fast hoặc Accurate search

`search(query, mode)` chọn hai thuật toán tìm kiếm, cùng trả SearchResult và cùng semantics về quyền/freshness.

**Gợi ý:** Strategy có thể phù hợp. Xác minh ranking/freshness contract trước khi thay implementation.

### Tình huống F — Dry run

`deploy(config, dryRun)` khi dry-run thì chỉ in thay đổi dự kiến, còn bình thường ghi vào hệ thống.

**Gợi ý:** Dry-run thay đổi side effect và có thể cần outcome riêng. Có thể tách PlanDeployment và ExecuteDeployment hoặc dùng command/result rõ. Test đảm bảo dry-run không ghi.

### Tình huống G — Validate-only và save

`saveUser(user, validateOnly)` trả validation errors nếu sai; nếu đúng thì lưu trừ khi validateOnly.

**Gợi ý:** Có thể tách ValidateUser query và SaveUser command, hoặc dùng validator thuần chung. Không để tên save che một nhánh không save.

### Tình huống H — Notify email có phải flag không?

`issueInvoice(input, sendEmail)` có caller muốn phát hành không email vì batch sẽ gửi thông báo sau.

**Gợi ý:** Notification có thể là một concern độc lập. Phát hành nên tạo event/outbox; notification policy quyết định gửi theo workflow, hoặc caller điều phối rõ. Giữ option nếu nó là contract thực sự và không làm mờ semantics.

### Tình huống I — Locale

`formatInvoice(invoice, locale)` định dạng cùng dữ liệu theo tiếng Việt hoặc tiếng Anh.

**Gợi ý:** Locale thường là tham số hợp lệ của cùng trách nhiệm trình bày. Dùng locale type có validation; không tạo method cho từng ngôn ngữ nếu không có workflow riêng.

### Tình huống J — Admin override

`approveOrder(order, force)` bỏ qua một số rule nếu force=true.

**Gợi ý:** Cờ có thể che bypass authorization/invariant. Xác định policy, quyền, audit và lý do override; có thể dùng command AdminOverride với actor/reason được xác minh.

### Tình huống K — Retry flag

`callProvider(request, retry)` nếu true thì tự retry, nếu false thì trả lỗi ngay.

**Gợi ý:** Retry policy có thể là transport concern hoặc application policy. Dùng cấu hình retry rõ ràng và idempotency; không để caller tùy ý bật retry cho operation không idempotent.

### Tình huống L — Ba Boolean tạo nhiều trạng thái

`processOrder(order, dryRun, notify, force)` có một số tổ hợp không hợp lệ nhưng không được mô tả.

**Gợi ý:** Liệt kê truth table, tìm các workflow và capability khác nhau, tách command hoặc dùng discriminated union. Test mọi trạng thái hợp lệ và đảm bảo trạng thái sai bị loại ở compile/runtime boundary.

## 18. Mẫu review và quy trình refactoring

### 18.1. Mẫu ghi nhận

~~~text
Method nghi vấn:
- processInvoice(input, mode, sendEmail)

Callers:
- QuoteController: PREVIEW / false
- IssueInvoiceHandler: ISSUE / true
- RenewalBatchJob: ISSUE / false

Khác biệt hành vi:
- PREVIEW: không persist, trả InvoicePreview
- ISSUE: persist, tạo ID/time, trả IssuedInvoice
- sendEmail: side effect riêng sau issue

Tổ hợp:
- PREVIEW + sendEmail=true: không hợp lệ

Giả thuyết:
- PREVIEW và ISSUE là hai use case
- Calculation là behavior thuần có thể dùng chung
- Notification nên có owner/contract riêng

Refactor đề xuất:
- PreviewInvoice
- IssueInvoice
- InvoicePricing dùng chung
- InvoiceIssued event/outbox cho notification

Kiểm chứng:
- Preview không ghi/không gửi
- Issue lưu invoice và outbox atomically
- Retry không tạo invoice trùng
- Notification lỗi không rollback invoice đã phát hành
- API cũ được deprecate sau khi chuyển caller
~~~

### 18.2. Quy trình

1. **Tìm method và call sites**; không bắt đầu bằng việc đổi chữ ký.
2. **Liệt kê mọi cờ/mode** và tất cả giá trị có thể.
3. **Vẽ truth table** để tìm tổ hợp hợp lệ, không hợp lệ và caller thực dùng.
4. **So sánh contract giữa các nhánh**: mục đích, quyền, return type, lỗi, side effect và transaction.
5. **Xác định phần chung thực sự** như validation hoặc phép tính thuần.
6. **Chọn kỹ thuật**: explicit methods/use cases cho workflow; Strategy cho thuật toán; giữ option cho cùng contract.
7. **Viết characterization tests** trước khi thay API.
8. **Tách từng bước nhỏ**, không thay đồng thời business rule nếu không cần.
9. **Chuyển caller theo ý định**, giảm việc truyền chuỗi mode/Boolean cố định.
10. **Kiểm tra side effect, idempotency và authorization**.
11. **Giữ compatibility** nếu method là public API hoặc có plugin consumer.
12. **Đo lại** số tổ hợp không hợp lệ, branch theo mode, caller check và lý do thay đổi.

## 19. Đánh giá kết quả sau sửa

Sau refactor, không chỉ hỏi “đã hết Boolean chưa?”. Hãy hỏi:

| Tiêu chí | Trước | Sau tốt |
| --- | --- | --- |
| Ý định caller | Truyền mode/flag | Gọi method/use case có tên rõ |
| Contract | Return type phụ thuộc mode | Mỗi use case có kết quả rõ |
| Side effect | Nhánh ẩn trong một method | Dependency chỉ có nơi cần |
| Tổ hợp không hợp lệ | Runtime check trong thân method | Ít tổ hợp hơn hoặc type loại trừ |
| Test | Ma trận cờ lớn, setup phức tạp | Test theo use case và contract |
| Shared logic | Có nguy cơ copy khi tách | Pure calculation/policy chung có owner |
| Ownership | Một method có nhiều lý do thay đổi | Mỗi use case/policy có trách nhiệm rõ |
| Compatibility | Caller phụ thuộc mode | Migration/deprecation có kế hoạch |

### 19.1. Dấu hiệu đã cải thiện

- Caller nói rõ **preview**, **issue**, **cancel** hoặc **refund**.
- Một use case không nhận dependency mà nó không cần.
- Preview không thể ghi dữ liệu thông qua dependency được inject.
- Issue có idempotency/transaction contract rõ.
- Notification được xử lý theo một policy/event có owner.
- Các phép tính chung vẫn được tái sử dụng mà không copy.
- Không còn một switch lớn theo mode rải rác ở caller.

### 19.2. Dấu hiệu refactor chưa đạt

- Đã xóa Boolean nhưng thay bằng một enum mode có nhiều nhánh lớn.
- Đã tách method nhưng copy công thức và validation.
- Mọi use case gọi một manager khổng lồ chứa tất cả dependency.
- Caller vẫn phải kiểm tra mode để biết return type.
- Tổ hợp không hợp lệ vẫn có thể truyền vào qua options object.
- Side effect vẫn được bật/tắt tùy tiện mà không có policy/authorization.
- API cũ vẫn được dùng rộng rãi mà không có kế hoạch migration.

## 20. Checklist cuối bài

- [ ] Tôi đã đọc **mọi call site** và biết ai quyết định từng flag/mode chưa?
- [ ] Tham số là **dữ liệu/tuỳ chọn cùng contract** hay đang chọn workflow khác?
- [ ] Các mode có cùng mục đích, tiền điều kiện, hậu điều kiện và side effect không?
- [ ] Return type, lỗi, quyền hoặc transaction có thay đổi theo mode không?
- [ ] Có caller nào luôn truyền một mode cố định không?
- [ ] Có tổ hợp cờ vô nghĩa hoặc chưa được mô tả không?
- [ ] Số nhánh/tổ hợp có làm test và review khó hiểu không?
- [ ] Có thể dùng **Replace Parameter with Explicit Methods** hoặc use case riêng không?
- [ ] Nếu là nhiều thuật toán cùng contract, Strategy có phù hợp không?
- [ ] Nếu là trạng thái vòng đời, có cần model/state transition thay vì mode parameter không?
- [ ] Phần tính toán/validation chung đã được giữ đúng một nơi mà không tạo God Object chưa?
- [ ] Side effect như save, email, event và payment có contract/idempotency rõ không?
- [ ] Authorization được kiểm tra từ context tin cậy, không dựa vào Boolean do client gửi không?
- [ ] Test kiểm tra cả return value, lỗi, persistence và notification không?
- [ ] Public API/plugin consumers có compatibility/deprecation plan không?
- [ ] Refactor có tránh tạo Duplicate Code, Large Class, Long Method hoặc Middle Man mới không?
- [ ] Một yêu cầu thay đổi mới có thể được triển khai mà caller không cần hiểu nhánh nội bộ không?

**Điều cần nhớ:** Một phương thức đa nhiệm bị điều khiển bởi cờ hoặc chế độ đáng refactor khi các giá trị của tham số đại diện cho **những workflow có mục đích, hậu điều kiện, quyền hoặc side effect khác nhau**. Đừng xóa mọi Boolean: filter, sort, locale hay trade-off thuật toán có thể là lựa chọn hợp lệ của cùng một contract. Hãy đọc caller, lập truth table, so sánh hành vi giữa các nhánh và xác định phần chung thực sự. Dùng **explicit methods/use cases** cho hành động khác nhau, **Strategy** cho thuật toán thay thế nhau, **State** cho vòng đời và giữ option khi semantics vẫn thống nhất. Refactoring tốt làm cho ý định của caller rõ hơn, giảm tổ hợp sai và đặt mỗi trách nhiệm ở đúng nơi mà vẫn giữ nguyên hành vi đã cam kết.
