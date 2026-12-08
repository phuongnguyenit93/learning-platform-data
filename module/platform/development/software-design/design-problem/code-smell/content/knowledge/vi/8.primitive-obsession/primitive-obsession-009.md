# Giữ tương thích tại biên API, lưu trữ và chuyển đổi dữ liệu

Đội phát triển phát hiện một hàm nhận `amount: number` và `customerId: string` ở nhiều nơi. Con số không mang đơn vị tiền, chuỗi không nói thuộc loại định danh nào; lập trình viên có thể vô tình cộng USD với VND hoặc truyền ID hóa đơn vào chỗ cần ID khách hàng. Đây có thể là **Primitive Obsession**: dùng kiểu nguyên thủy để biểu diễn khái niệm miền có ý nghĩa, quy tắc hoặc bất biến riêng.

Giải pháp thường được nghĩ đến là thay `number` bằng `Money`, `string` bằng `CustomerId`. Nhưng ứng dụng còn giao tiếp với **JSON API, database, message queue và dữ liệu lịch sử**. Nếu đổi kiểu nội bộ rồi vô tình đổi luôn JSON từ `amount_vnd: 250000` thành `amount: { value: 250000 }`, client cũ có thể hỏng. Nếu tự động đổi cột lưu trữ, bản ghi cũ và ứng dụng đang chạy phiên bản trước có thể không đọc được.

Bài thuộc chương **Ám ảnh kiểu nguyên thủy** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** và các tín hiệu liên quan, kiểm chứng bằng **ngữ cảnh, test, chỉ số** rồi chọn refactoring phù hợp. Bài này tập trung vào cách **tăng an toàn kiểu dữ liệu bên trong mà vẫn giữ hợp đồng ở các biên tích hợp**, đặc biệt là API, lưu trữ và chuyển đổi dữ liệu.

Sau bài học, bạn có thể:

1. Phân biệt **kiểu miền**, **DTO của API** và **bản ghi lưu trữ**.
2. Thiết kế adapter ánh xạ từ dữ liệu nguyên thủy sang **value object** và ngược lại.
3. Xác định những thay đổi có thể giữ tương thích và những thay đổi đòi hỏi **versioning/migration**.
4. Xử lý cẩn thận các vấn đề **đơn vị tiền, precision, null/missing, thời gian, enum và dữ liệu cũ**.
5. Viết **contract test**, kiểm thử vòng chuyển đổi và lập kế hoạch thay đổi schema theo từng pha.

## 1. Primitive Obsession ở biên hệ thống khác gì trong miền nghiệp vụ?

Kiểu nguyên thủy như `string`, `number`, `boolean` rất phù hợp để truyền dữ liệu giữa những hệ thống không chia sẻ cùng ngôn ngữ lập trình. JSON chỉ có một số dạng dữ liệu cơ bản; SQL và hệ thống hàng đợi cũng có quy ước serialization riêng. Vấn đề phát sinh khi **logic nghiệp vụ bên trong** phải liên tục tự nhớ ý nghĩa của các giá trị đó.

Ví dụ, cả ba biến đều có kiểu `string`, nhưng ý nghĩa khác nhau:

~~~typescript
type RawInvoice = {
  invoice_id: string;
  customer_id: string;
  due_at: string;
};
~~~

Nếu truyền nhầm `invoice_id` cho hàm tra cứu khách, TypeScript chỉ nhìn thấy hai chuỗi và có thể không báo lỗi. Một `InvoiceId` và một `CustomerId` được định nghĩa theo ngữ nghĩa miền giúp giảm khả năng nhầm lẫn. Tương tự, một `MoneyVnd` có thể kiểm tra số tiền là **số nguyên an toàn** và dùng đơn vị VND.

Tuy nhiên, HTTP client vẫn có thể cần gửi:

~~~json
{
  "customer_id": "cus-42",
  "amount_vnd": 250000
}
~~~

Kiểu miền không bắt buộc phải được lộ ra thành:

~~~json
{
  "customerId": { "value": "cus-42" },
  "amount": { "value": 250000 }
}
~~~

Hai payload trên **khác hợp đồng** về tên trường lẫn hình dạng dữ liệu. Đổi model nội bộ mà không đổi version API thì cách ánh xạ cần giữ nguyên dạng payload đã cam kết.

### 1.1. Ba lớp biểu diễn cho cùng một khái niệm

| Lớp biểu diễn | Ví dụ số tiền | Trách nhiệm |
| --- | --- | --- |
| **API DTO** | `amount_vnd: 250000` trong JSON V1 | Tôn trọng tên field, kiểu dữ liệu, quy ước lỗi và version của client |
| **Domain model** | `MoneyVnd` chứa số nguyên VND hợp lệ | Giữ ý nghĩa và bất biến của tiền trong xử lý nghiệp vụ |
| **Persistence row** | Cột `amount_vnd` của bảng hóa đơn | Tôn trọng schema, kiểu cột, dữ liệu đã lưu và các phiên bản ứng dụng đang đọc |

Mỗi lớp có **lý do thay đổi khác nhau**. Tăng mức biểu đạt trong domain model thường không đòi hỏi đổi HTTP payload hoặc tên cột. Ngược lại, nâng cấp API hay database cần kế hoạch tương thích với các consumer và dữ liệu đang tồn tại.

### 1.2. Ranh giới chuyển đổi cần rõ

~~~mermaid
flowchart LR
  C["Client V1: JSON nguyên thủy"] --> A["API adapter: parse + validate"]
  A --> D["Domain: CustomerId / MoneyVnd / Invoice"]
  D --> S["Persistence mapper"]
  S --> DB["Database: row/schema hiện hữu"]
  DB --> S
  D --> O["API serializer V1"]
  O --> C
~~~

Mũi tên cho thấy nơi dữ liệu đổi cách biểu diễn. Ở các ranh giới này, cần kiểm tra **giá trị đầu vào, đơn vị, độ chính xác, version, lỗi và quy ước thiếu dữ liệu**. Không để domain model phụ thuộc trực tiếp vào tên JSON như `customer_id` hay chi tiết SQL chỉ vì muốn bỏ một bước mapping.

## 2. Ví dụ xuyên suốt: hóa đơn có API V1 và database đang hoạt động

Giả sử hệ thống hiện đã triển khai một API V1 tạo hóa đơn. Yêu cầu hợp đồng minh họa:

- `POST /v1/invoices` nhận `customer_id` là chuỗi không rỗng và `amount_vnd` là **số nguyên VND không âm** trong phạm vi số nguyên an toàn của JavaScript.
- API trả ID hóa đơn, ID khách, số tiền VND và trạng thái `draft` hoặc `issued`, với tên trường `snake_case`.
- Database đang lưu các cột `invoice_id`, `customer_id`, `amount_vnd`, `status`.
- Hệ thống hiện tại đã cam kết các quy tắc kiểm tra tương ứng. Nếu sản phẩm thật chưa áp dụng quy tắc nào, **thêm validation cũng có thể là thay đổi hành vi**, cần kế hoạch riêng.

Ví dụ request và response đang được các client sử dụng:

~~~http
POST /v1/invoices
Content-Type: application/json

{"customer_id":"cus-42","amount_vnd":250000}
~~~

~~~json
{
  "invoice_id": "inv-17",
  "customer_id": "cus-42",
  "amount_vnd": 250000,
  "status": "issued"
}
~~~

Một bản ghi lưu trữ tương ứng:

| invoice_id | customer_id | amount_vnd | status |
| --- | --- | ---: | --- |
| `inv-17` | `cus-42` | 250000 | `issued` |

Mục tiêu: tạo **`MoneyVnd`** và **`CustomerId`** trong domain, đồng thời **giữ nguyên request/response V1 và cột lưu trữ**. Đây là bước refactoring có phạm vi nhỏ, dễ kiểm tra hơn việc đồng thời đổi REST contract, bảng SQL và model.

## 3. Định nghĩa value object có bất biến rõ ràng

Một value object nên biểu diễn **ý nghĩa**, có quy tắc hợp lệ, và không bị tùy tiện sửa giá trị sau khi tạo. Tên `MoneyVnd` thể hiện đơn vị, khác một đối tượng `NumberWrapper` chỉ gói số mà không mang thêm quy tắc.

~~~typescript
class CustomerId {
  private constructor(readonly value: string) {}

  static parse(raw: unknown): CustomerId {
    if (typeof raw !== "string" || raw.length === 0) {
      throw new Error("Invalid customer id");
    }
    return new CustomerId(raw);
  }
}

class InvoiceId {
  private constructor(readonly value: string) {}

  static parse(raw: unknown): InvoiceId {
    if (typeof raw !== "string" || raw.length === 0) {
      throw new Error("Invalid invoice id");
    }
    return new InvoiceId(raw);
  }
}

class MoneyVnd {
  private constructor(readonly value: number) {}

  static parse(raw: unknown): MoneyVnd {
    if (
      typeof raw !== "number" ||
      !Number.isSafeInteger(raw) ||
      raw < 0
    ) {
      throw new Error("Invalid amount in VND");
    }
    return new MoneyVnd(raw);
  }
}

type InvoiceStatus = "draft" | "issued";

type Invoice = Readonly<{
  id: InvoiceId;
  customerId: CustomerId;
  amount: MoneyVnd;
  status: InvoiceStatus;
}>;

function parseInvoiceStatus(raw: unknown): InvoiceStatus {
  if (raw === "draft" || raw === "issued") {
    return raw;
  }
  throw new Error("Unknown invoice status");
}
~~~

**Giải thích ranh giới:** `parse()` nhận `unknown` để yêu cầu gọi kiểm tra dữ liệu **tại runtime**, thay vì tin một cast TypeScript. `private constructor` giảm đường tạo object không hợp lệ trong TypeScript thông thường. Nếu giá trị đi qua JSON, database hoặc một ngôn ngữ khác, vẫn phải gọi parser khi đi vào miền; type annotation không tự kiểm tra dữ liệu thực tế.

Một số giả định cần được xác nhận trước khi áp dụng vào sản phẩm:

- Ở ví dụ này, **tiền hóa đơn không âm**, nhưng hoàn tiền hoặc điều chỉnh công nợ có thể cần kiểu dữ liệu và quy tắc khác. Không áp bất biến ví dụ lên mọi luồng tiền.
- VND ở hợp đồng minh họa dùng **số nguyên VND**. Không nhân với 100 chỉ vì một số đồng tiền khác thường dùng hai chữ số thập phân.
- Với số lớn hơn `Number.MAX_SAFE_INTEGER`, JavaScript `number` không đảm bảo tính nguyên chính xác. Có thể dùng decimal string, `bigint` trong xử lý nội bộ và schema truyền tải thích hợp; **JSON không có kiểu bigint**.
- ID có thể có định dạng phức tạp hơn chuỗi không rỗng. Chỉ thắt chặt định dạng ID sau khi đối chiếu **dữ liệu lịch sử và hợp đồng của các client**, nếu không parser mới có thể từ chối ID từng được chấp nhận.

### 3.1. Tại sao không chỉ dùng type alias?

~~~typescript
type CustomerIdText = string;
type InvoiceIdText = string;

function findCustomer(id: CustomerIdText): void {
  // ...
}

const invoiceId: InvoiceIdText = "inv-17";
findCustomer(invoiceId); // TypeScript vẫn chấp nhận.
~~~

Một alias bằng `string` chỉ đổi cách đọc tên type; nó không tạo ranh giới kiểm tra hoặc sự khác biệt danh nghĩa. Một value object, kiểu branded/opaque được xây dựng có kiểm soát hoặc một cấu trúc domain phù hợp có thể ngăn nhầm khái niệm. Chọn kỹ thuật nào dựa trên **bất biến, khả năng khởi tạo an toàn và chi phí đổi API nội bộ**, không phải cứ thay mọi `string` bằng class.

## 4. Ánh xạ API V1 sang domain mà không đổi hợp đồng

DTO của API phải phản ánh chính xác **giao thức đang được client dùng**, gồm `snake_case` và primitive JSON. Domain không cần biết những tên field đó.

~~~typescript
type CreateInvoiceRequestV1 = {
  customer_id: string;
  amount_vnd: number;
};

type InvoiceResponseV1 = {
  invoice_id: string;
  customer_id: string;
  amount_vnd: number;
  status: "draft" | "issued";
};

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

type CreateInvoiceCommand = {
  customerId: CustomerId;
  amount: MoneyVnd;
};

function parseCreateInvoiceV1(
  body: unknown
): CreateInvoiceCommand {
  if (!isRecord(body)) {
    throw new Error("Invalid request body");
  }

  return {
    customerId: CustomerId.parse(body.customer_id),
    amount: MoneyVnd.parse(body.amount_vnd)
  };
}

function toInvoiceResponseV1(invoice: Invoice): InvoiceResponseV1 {
  return {
    invoice_id: invoice.id.value,
    customer_id: invoice.customerId.value,
    amount_vnd: invoice.amount.value,
    status: invoice.status
  };
}
~~~

Hàm `parseCreateInvoiceV1` là **adapter ở biên API**. Nó chuyển giá trị không đáng tin cậy thành các kiểu miền đã được kiểm tra. Hàm `toInvoiceResponseV1` làm chiều ngược lại, trả **đúng shape V1**, không trả trực tiếp object `Invoice`.

Chú ý rằng `CreateInvoiceRequestV1` mô tả hợp đồng TypeScript cho tài liệu và code sử dụng; **dữ liệu HTTP thực tế vẫn là `unknown`** trước validation. Chỉ viết `const body = req.body as CreateInvoiceRequestV1` không tạo ra runtime validation.

### 4.1. Nơi xử lý HTTP giữ vai trò rõ ràng

Phác thảo luồng tích hợp:

~~~typescript
// Đoạn minh họa kiến trúc; req, res và service do framework cung cấp.
const command = parseCreateInvoiceV1(req.body);
const invoice: Invoice = await service.createInvoice(command);
res.status(201).json(toInvoiceResponseV1(invoice));
~~~

Ở code thật, lỗi parse đầu vào phải được chuyển thành **mã HTTP, response body và error code theo hợp đồng V1**; không mặc định mọi `Error` trong domain đều thành HTTP 400. Lỗi dữ liệu lưu trữ, dependency và lập trình có thể cần phản hồi khác. Việc đổi parser không phải lý do làm thay đổi format lỗi của client nếu chưa có chủ đích versioning.

### 4.2. Tương thích nghĩa là gì?

| Khía cạnh API | Cần giữ nếu V1 đã cam kết | Ví dụ dễ làm client hỏng |
| --- | --- | --- |
| **Đường dẫn / phương thức** | `POST /v1/invoices` | Đổi sang route khác mà không giữ endpoint cũ |
| **Tên field** | `customer_id`, `amount_vnd` | Đổi thành `customerId`, `amount` |
| **Kiểu JSON** | `amount_vnd` là number an toàn theo V1 | Đổi number thành string/object |
| **Đơn vị** | `amount_vnd` là nguyên VND | Âm thầm hiểu số là xu hoặc nhân 100 |
| **Trường optional/default** | Giữ cách hiểu thiếu trường, `null` và giá trị mặc định đã thỏa thuận | Parser mới biến thiếu field thành chuỗi rỗng |
| **Status / mã lỗi** | Giá trị enum, HTTP status và schema lỗi đã cam kết | Đổi `issued` thành `sent`, hoặc đổi lỗi 422 thành 500 |
| **Bộ lọc / phân trang** | Thứ tự, khóa phân trang và kiểu query parameter nếu có | Đổi cách sắp xếp mặc định khiến client bỏ sót bản ghi |

Việc client “vẫn parse được JSON” **chưa đủ**: họ còn có thể phụ thuộc ngữ nghĩa của tiền, thời gian, enum, thứ tự và trạng thái lỗi. Một refactor domain nên có **contract test cho phần giao tiếp quan sát được**.

## 5. Ánh xạ bản ghi lưu trữ mà không đổi schema ngay lập tức

Persistence row là một hợp đồng khác với API DTO. Bảng database có thể tồn tại nhiều năm, được migration, job cũ, báo cáo và nhiều phiên bản ứng dụng cùng truy cập. Domain value object không đòi hỏi lưu cả đối tượng dưới dạng JSON.

~~~typescript
type InvoiceRow = {
  invoice_id: string;
  customer_id: string;
  amount_vnd: number;
  status: string;
};

function fromInvoiceRow(row: InvoiceRow): Invoice {
  return {
    id: InvoiceId.parse(row.invoice_id),
    customerId: CustomerId.parse(row.customer_id),
    amount: MoneyVnd.parse(row.amount_vnd),
    status: parseInvoiceStatus(row.status)
  };
}

function toInvoiceRow(invoice: Invoice): InvoiceRow {
  return {
    invoice_id: invoice.id.value,
    customer_id: invoice.customerId.value,
    amount_vnd: invoice.amount.value,
    status: invoice.status
  };
}
~~~

`fromInvoiceRow` bảo vệ domain khỏi những bản ghi không hợp lệ; `toInvoiceRow` giữ cách lưu hiện hữu. Hai hàm này nên nằm ở **tầng persistence adapter/repository mapper**, không nằm trong domain entity nếu không muốn entity biết tên cột SQL.

Ví dụ một bảng SQL đang hoạt động:

~~~sql
CREATE TABLE invoices (
  invoice_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  amount_vnd BIGINT NOT NULL,
  status TEXT NOT NULL
);
~~~

Đây là schema minh họa, **không phải lệnh cần chạy** cho dự án thực. Tùy driver, cột `BIGINT` có thể trả về `string` hoặc `bigint` thay vì `number`; `InvoiceRow` ở trên là shape **sau khi adapter của driver đã chuyển đổi có kiểm tra**. Không dùng `Number(raw)` tùy tiện với giá trị lớn vì có thể mất precision. Nếu database chứa số vượt phạm vi `Number.MAX_SAFE_INTEGER`, cần thay representation và contract có chủ đích.

### 5.1. Quy tắc chuyển đổi khi đọc dữ liệu cũ

Hãy coi dữ liệu đã lưu là **nguồn cần xác minh**, không mặc nhiên sạch chỉ vì nó nằm trong database. Có thể tồn tại bản ghi do phiên bản cũ, script thủ công hoặc import bên ngoài tạo ra.

Khi `fromInvoiceRow` gặp trạng thái khác `draft/issued` hoặc số tiền âm, đừng âm thầm sửa thành `0` hay `draft`. Các lựa chọn đúng phụ thuộc hợp đồng:

1. **Xác định nguồn và tần suất:** bao nhiêu bản ghi, do luồng nào tạo, có phải dữ liệu hợp lệ theo chính sách cũ không?
2. **Phân loại bản ghi:** giá trị cũ hợp lệ, dữ liệu hỏng, hay lỗi chuyển đổi của driver?
3. **Có chiến lược rõ:** migration dữ liệu hợp lệ, mapper tương thích dành riêng cho legacy, cách ly bản ghi lỗi, hoặc trả lỗi có thể quan sát.
4. **Thêm test fixture** cho bản ghi lịch sử có ý nghĩa trước khi siết điều kiện parser.

Một value object mới chặt hơn có thể **làm lộ lỗi dữ liệu cũ**; đó là thông tin quan trọng, nhưng rollout không nên gây lỗi diện rộng ngoài dự kiến. Không nên nới lỏng invariant domain bằng cách cho mọi dữ liệu bẩn đi qua chỉ để “hết lỗi”.

## 6. Chuyển đổi dữ liệu: những khác biệt âm thầm gây lỗi

Khi tách primitive thành value object, sai sót thường phát sinh từ **chuyển đổi representation**, không phải tên class.

### 6.1. Tiền tệ và độ chính xác

~~~typescript
// Hai giá trị có cùng kiểu number nhưng KHÁC ý nghĩa:
const priceVnd = 250_000;     // 250.000 VND
const priceUsd = 12.5;        // 12,5 USD (minh họa)
~~~

Không thể cộng chúng trực tiếp hoặc coi `priceUsd * 100` là quy tắc chung cho mọi đồng tiền. Với các hệ thống dùng **minor units**, số chữ số thập phân phụ thuộc loại tiền và hợp đồng; nhiều đồng tiền không có hai chữ số lẻ. Với VND của ví dụ, `250000` đã là **250.000 VND nguyên**.

**Các điểm phải kiểm chứng:** loại tiền, đơn vị nhỏ nhất, quy tắc làm tròn, giới hạn, có cho số âm không, cách xử lý thuế và chiết khấu, dữ liệu legacy được mã hóa theo đơn vị nào. Khi serializing số nguyên lớn, có thể cần **decimal string** trong API mới để tránh mất precision ở client JavaScript; đây là thay đổi hợp đồng cần versioning và consumer test.

### 6.2. Thời gian, múi giờ và định dạng chuỗi

`due_at: "2027-02-28T10:00:00.000Z"` mô tả một **thời điểm UTC**. `due_date: "2027-02-28"` lại có thể mô tả một **ngày lịch**, không phải mốc thời gian. Nếu đưa cả hai về `Date` rồi tự động xuất `toISOString()`, ta có thể làm sai kỳ vọng về múi giờ hoặc ngày đáo hạn.

~~~typescript
type ApiPaymentDue = {
  // Hợp đồng minh họa: timestamp UTC dạng chuỗi.
  due_at: string;
};

// Chỉ chuyển đổi khi đã xác nhận schema và quy tắc timezone.
function parseUtcTimestamp(raw: unknown): Date {
  if (typeof raw !== "string") {
    throw new Error("Expected UTC timestamp");
  }
  const timestamp = new Date(raw);
  if (!Number.isFinite(timestamp.getTime())) {
    throw new Error("Invalid timestamp");
  }
  return timestamp;
}
~~~

Hàm trên chỉ minh họa **kiểm tra có parse được**; nó **chưa đảm bảo** chuỗi đầu vào đúng mẫu UTC mà contract yêu cầu. Để enforce dạng ISO cụ thể, còn phải kiểm tra cú pháp, offset, các giá trị biên và quy tắc canonicalization theo hợp đồng. Khi cần giữ nguyên biểu diễn chuỗi của V1, serializer phải tuân thủ format đã cam kết, không tự đổi `Z` thành một offset khác chỉ vì cùng thời điểm.

### 6.3. `null`, thiếu field và giá trị mặc định

Trong JSON, các payload sau có thể mang **nghĩa khác nhau**:

~~~json
{}
~~~

~~~json
{ "discount_code": null }
~~~

~~~json
{ "discount_code": "" }
~~~

Contract có thể hiểu “thiếu trường” là dùng mặc định, `null` là chủ ý xóa, còn chuỗi rỗng là một mã không hợp lệ. Không gộp tất cả bằng `value || defaultValue` vì câu lệnh đó còn gộp `0`, `false` và `""`. Phân biệt:

~~~typescript
function hasOwnField(
  obj: Record<string, unknown>,
  key: string
): boolean {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

const body: Record<string, unknown> = { discount_code: null };
const supplied = hasOwnField(body, "discount_code"); // true
const explicitlyCleared = supplied && body.discount_code === null;
~~~

Trong API PATCH, sự khác biệt thiếu/giá trị `null` đặc biệt quan trọng. Không nên thay `null` thành `undefined` trong mapper chỉ vì type domain mới có kiểu optional; cần định nghĩa rõ hành vi update.

### 6.4. Enum và trạng thái không nhận diện

Nếu phiên bản cũ lưu `"paid"` nhưng domain mới chỉ có `"draft" | "issued"`, parser không thể tự chọn `"issued"` mà không xác nhận nghiệp vụ. Một giá trị trạng thái không biết có thể do version mới hơn, dữ liệu hỏng hoặc chính sách legacy. Chọn một trong những chiến lược **có hợp đồng**: hỗ trợ legacy mapping đã được thẩm định, dùng trạng thái `UNKNOWN` nếu domain cho phép, hoặc trả lỗi và theo dõi. Mỗi lựa chọn có hệ quả khác nhau với quy tắc nghiệp vụ.

### 6.5. Encoding, casing và làm sạch định danh

Một hệ thống có thể coi `cus-42` khác `CUS-42`; một hệ thống khác thì không. Đừng tự ý `trim()`, `toLowerCase()` hoặc đổi Unicode normalization tại mapper ID khi chưa hiểu hợp đồng so khớp. Một bước “làm sạch” có thể biến hai định danh khác nhau thành một, ảnh hưởng truy xuất và phân quyền.

## 7. Khi nào cần đổi schema lưu trữ? Quy trình expand–migrate–contract

Thêm value object nội bộ **không bắt buộc** đổi database. Nhưng đôi khi hệ thống muốn mở rộng từ `amount_vnd` sang `currency` + `amount_minor` để hỗ trợ nhiều loại tiền. Lúc này, đó là **thay đổi dữ liệu và hợp đồng lưu trữ**, cần triển khai theo từng pha.

~~~mermaid
flowchart TD
  A["Hiện tại: amount_vnd"] --> B["Expand: thêm cột mới nullable"]
  B --> C["Bản ứng dụng tương thích: đọc cũ/mới có quy tắc rõ"]
  C --> D["Backfill dữ liệu lịch sử + đối soát"]
  D --> E["Chuyển writer/reader sau khi consumer sẵn sàng"]
  E --> F["Contract: bỏ cột cũ khi không còn phụ thuộc"]
~~~

### 7.1. Expand — thêm khả năng lưu, chưa xóa dữ liệu cũ

Ví dụ lệnh SQL mang tính **minh họa**:

~~~sql
ALTER TABLE invoices
  ADD COLUMN currency VARCHAR(3) NULL;

ALTER TABLE invoices
  ADD COLUMN amount_minor BIGINT NULL;
~~~

Trong giai đoạn tương thích, vẫn giữ `amount_vnd` để ứng dụng cũ có thể đọc. Cần kiểm tra chính sách default, ràng buộc, trigger và cách rolling deployment diễn ra trong công nghệ thực tế. Không tự thêm `NOT NULL` cho cột mới khi dữ liệu lịch sử chưa được backfill.

### 7.2. Migrate — chuyển dữ liệu bằng quy tắc được kiểm chứng

Với bản ghi cũ có tiền VND nguyên:

| Cột cũ | Cột mới | Ý nghĩa |
| --- | --- | --- |
| `amount_vnd = 250000` | `currency = "VND"` | Gắn loại tiền cụ thể |
| `amount_vnd = 250000` | `amount_minor = 250000` | Trong ví dụ VND, giá trị nguyên giữ nguyên theo quy ước minor unit của hợp đồng mới |

Không áp phép nhân 100 mà thiếu định nghĩa về minor unit. Nếu trước đây `amount_vnd` có thể chứa dữ liệu không phải VND, phải xác định nguồn và phân loại trước khi backfill; không giả định mọi bản ghi đều cùng đơn vị.

Backfill nên có khả năng **chạy lại an toàn**, chia lô theo tải thực tế, ghi nhận tiến độ, đối chiếu số bản ghi và phát hiện chênh lệch. Đối với những hàng bị lỗi hoặc không xác định đơn vị, cần quy trình xử lý rõ thay vì điền giá trị đoán.

### 7.3. Chuyển reader/writer mà không làm các phiên bản lệch nhau

Khi chạy song song bản ứng dụng cũ và mới, cần một ma trận tương thích:

| Thành phần | Đọc được cột cũ? | Đọc được cột mới? | Ghi kiểu nào? |
| --- | --- | --- | --- |
| Ứng dụng V1 (chưa nâng cấp) | Có | Thường chưa | Cột cũ |
| Ứng dụng trung gian | Có | Có, với fallback được quy định | Có thể cần ghi cả hai trong giai đoạn chuyển tiếp |
| Ứng dụng mới sau migration | Khi cần | Có | Cột mới khi tất cả consumer đã sẵn sàng |

**Dual write** chỉ an toàn nếu bảo đảm hai biểu diễn nhất quán, tốt nhất trong **cùng một transaction** khi lưu chung một database; nếu đi qua hai hệ thống, phải thiết kế retry, idempotency và đối soát. Với **dual read**, cần quy tắc ưu tiên và báo động khi hai cột khác nhau. Không mặc định chọn giá trị mới khi nó bằng `0`: đó có thể là số tiền hợp lệ, khác với cột chưa có dữ liệu.

Nếu còn ứng dụng V1 chỉ ghi `amount_vnd`, bản mới phải tránh đọc một `amount_minor` cũ không được đồng bộ. Có thể dùng cơ chế chuyển đổi/đồng bộ trong database, nâng cấp toàn bộ writer trước, hoặc chiến lược chuyển tiếp khác phù hợp. Không có một lệnh SQL duy nhất giải quyết mọi topology triển khai.

### 7.4. Contract — chỉ dọn cột cũ sau khi hết phụ thuộc

Chỉ xóa `amount_vnd` khi đã xác nhận:

- Không còn service, batch job, báo cáo, export hoặc phiên bản triển khai nào đọc/ghi cột cũ.
- Backfill, đối soát và kiểm thử dữ liệu đã đạt tiêu chí chấp nhận.
- Kế hoạch rollback không còn cần reader cũ hoặc đã có cách rollback phù hợp.
- Monitoring không còn ghi nhận lỗi do bản ghi thiếu `currency`/`amount_minor`.

Đây là nguyên tắc **expand–migrate–contract**: thiết lập đường chuyển tiếp để phần mới và phần cũ cùng hoạt động trong khoảng thời gian cần thiết. Không nhất thiết dùng đúng ba release, nhưng phải xác minh điều kiện an toàn giữa các pha.

## 8. Nếu cần API V2, hãy version hóa hợp đồng thay vì đổi ngầm V1

Nếu muốn client nhận thông tin đa tiền tệ như:

~~~json
{
  "invoice_id": "inv-17",
  "amount": {
    "currency": "VND",
    "minor_units": 250000
  }
}
~~~

Đây là **hình dạng khác** so với `amount_vnd: number`; không thể coi đó là refactor hoàn toàn nội bộ. Có thể triển khai endpoint V2 hoặc chiến lược versioning được hệ thống thống nhất, trong khi V1 tiếp tục được serialize theo hợp đồng cũ.

| Phương án | Khi phù hợp | Rủi ro cần quản lý |
| --- | --- | --- |
| **Giữ V1 + mapper mới** | Chỉ cải thiện domain bằng value object | Dễ thiếu test serialization, thay nhầm key JSON |
| **Thêm V2 song song** | Cần đổi shape/đơn vị/semantics công khai | Duy trì nhiều mapper, chính sách deprecation và consumer migration |
| **Thêm field tùy chọn vào V1** | Hợp đồng V1 cho phép client bỏ qua field mới, đã kiểm chứng | Một số client strict parsing vẫn có thể lỗi; cần consumer test |
| **Đổi ngầm V1** | Thường không phù hợp với client hiện có | Break contract, giá trị tiền hoặc validation có thể đổi âm thầm |

Thêm field thường dễ tương thích hơn đổi kiểu field hiện có, nhưng **không mặc nhiên an toàn**: client dùng schema strict hoặc chữ ký số trên payload có thể chịu ảnh hưởng. Chỉ định nghĩa API V2 khi có mục tiêu thay đổi hợp đồng cụ thể; không tạo version mới chỉ vì đổi class `MoneyVnd` trong backend.

Lưu ý: nếu hệ thống phát event/message cho bên ngoài, payload sự kiện cũng là **hợp đồng phiên bản**. Không thể thay `amount_vnd` trong event đang được consumer cũ dùng mà không có lộ trình tương thích.

## 9. Contract test và kiểm thử vòng chuyển đổi

Một bộ unit test riêng cho `MoneyVnd` là cần thiết nhưng chưa đủ. Lỗi tương thích thường lộ ở **bộ chuyển đổi và các consumer**. Ít nhất cần kiểm tra:

1. Dữ liệu API V1 hợp lệ được parse thành đúng domain.
2. Dữ liệu domain serialize ra **đúng tên, kiểu, đơn vị và status** của V1.
3. Bản ghi database cũ được đọc và ghi lại mà không đổi thông tin.
4. Giá trị biên/không hợp lệ bị xử lý theo hợp đồng, không mất precision hoặc tự mặc định im lặng.
5. Nếu có migration, cả phiên bản reader/writer trong thời gian chuyển tiếp đều hoạt động với dữ liệu cũ và mới.

### 9.1. Kiểm tra biên API bằng fixture ổn định

Ví dụ với Vitest, giả định các lớp và mapper ở mục 3–5 được import từ mã ứng dụng:

~~~typescript
import { describe, expect, it } from "vitest";

describe("Invoice API V1 mapping", () => {
  it("đọc request nguyên thủy thành value object", () => {
    const command = parseCreateInvoiceV1({
      customer_id: "cus-42",
      amount_vnd: 250_000
    });

    expect(command.customerId.value).toBe("cus-42");
    expect(command.amount.value).toBe(250_000);
  });

  it("giữ nguyên shape response V1", () => {
    const invoice: Invoice = {
      id: InvoiceId.parse("inv-17"),
      customerId: CustomerId.parse("cus-42"),
      amount: MoneyVnd.parse(250_000),
      status: "issued"
    };

    expect(toInvoiceResponseV1(invoice)).toEqual({
      invoice_id: "inv-17",
      customer_id: "cus-42",
      amount_vnd: 250_000,
      status: "issued"
    });
  });

  it("không chấp nhận số tiền thiếu hoặc sai kiểu", () => {
    expect(() => parseCreateInvoiceV1({
      customer_id: "cus-42"
    })).toThrow();
    expect(() => parseCreateInvoiceV1({
      customer_id: "cus-42",
      amount_vnd: "250000"
    })).toThrow();
  });
});
~~~

Test cố ý dùng **fixture của hợp đồng cũ**, không derive expected JSON từ chính hàm mapper đang test. Nếu vừa đổi mapper vừa tự tạo fixture theo mapper, test có thể cùng sai và không phát hiện breaking change.

### 9.2. Kiểm tra persistence round-trip

~~~typescript
import { expect, it } from "vitest";

it("giữ nguyên dữ liệu row khi map qua domain", () => {
  const original: InvoiceRow = {
    invoice_id: "inv-17",
    customer_id: "cus-42",
    amount_vnd: 250_000,
    status: "issued"
  };

  const mapped = fromInvoiceRow(original);
  expect(toInvoiceRow(mapped)).toEqual(original);
});

it("từ chối row chứa giá trị tiền không phù hợp", () => {
  expect(() => fromInvoiceRow({
    invoice_id: "inv-18",
    customer_id: "cus-42",
    amount_vnd: -1,
    status: "draft"
  })).toThrow();
});
~~~

Round-trip test giúp phát hiện việc đổi đơn vị hoặc tên field, nhưng **không thay thế integration test với driver/database thật**, nơi kiểu `BIGINT`, `DECIMAL`, timestamp hoặc encoding có thể khác giả định của DTO.

### 9.3. Kiểm chứng hợp đồng với consumer và dữ liệu lịch sử

| Mức kiểm thử | Nội dung | Mục đích |
| --- | --- | --- |
| **Value object unit test** | Giá trị hợp lệ, âm, NaN, Infinity, số không an toàn, ID rỗng | Giữ bất biến miền |
| **Mapper unit test** | API V1 fixture, row fixture, enum, `null`/missing, format UTC | Giữ hình dạng và semantics chuyển đổi |
| **HTTP contract test** | Route, status code, error response, field names, kiểu dữ liệu | Bảo vệ giao thức client thật sự thấy |
| **Persistence integration test** | Driver, migration, transaction, kiểu cột, dữ liệu legacy | Tìm sai khác giữa giả định TypeScript và database |
| **Consumer test** | Client cũ đọc response mới; job cũ đọc bảng trong giai đoạn rollout | Kiểm chứng tương thích qua phiên bản |
| **Migration verification** | Đối soát số bản ghi, tổng tiền, chênh lệch giữa cột cũ/mới | Ngăn mất hoặc sai đơn vị dữ liệu |

Không cần xây dựng mọi lớp test cho một thay đổi nhỏ. Chọn những kiểm chứng **thực sự tương ứng với ranh giới bị chạm**, và ưu tiên các hợp đồng đã có consumer đang sử dụng.

## 10. Những bẫy thường gặp khi khắc phục Primitive Obsession

### Bẫy A — Lộ trực tiếp value object trong JSON

~~~typescript
const response = {
  amount: MoneyVnd.parse(250_000)
};

// JSON.stringify(response) sẽ phản ánh hình dạng object runtime,
// không tự đảm bảo contract amount_vnd: number của V1.
~~~

Đừng trông chờ `JSON.stringify(domainObject)` tạo đúng API cũ. Dùng **serializer chủ đích** như `toInvoiceResponseV1`.

### Bẫy B — Để các primitive từ API đi sâu vào domain

Nếu service xử lý thanh toán vẫn nhận `string` và `number` tùy ý ở mọi tầng, việc tạo `MoneyVnd` chỉ tại một controller chưa ngăn lỗi ở phần logic còn lại. Nên chuyển dữ liệu sang kiểu miền **ngay ở ranh giới thích hợp**, rồi giữ nhất quán khi đi sâu vào xử lý. Tuy nhiên, không yêu cầu các layer transport/DB phải biết constructor và quy tắc nội bộ của mọi value object.

### Bẫy C — Tự đổi đơn vị hoặc ép kiểu để “dễ parse”

`Number("250000")` có thể khiến một client gửi sai kiểu vẫn được chấp nhận, và `Number(veryLargeBigInt)` có thể mất precision. Chỉ coerce kiểu khi **hợp đồng công khai cho phép**, với test dữ liệu biên và overflow cụ thể.

### Bẫy D — Siết invariant mà không kiểm tra dữ liệu cũ

Một `CustomerId` mới chỉ nhận chuỗi bắt đầu bằng `cus-` có thể làm hàng triệu ID legacy không có prefix không đọc được. Nếu định dạng mới là yêu cầu nghiệp vụ, cần migration hoặc mapper hỗ trợ chuyển tiếp có kiểm chứng, không chỉ deploy parser mới.

### Bẫy E — Thay schema cùng lúc với API và domain

Thay ba ranh giới đồng thời khiến lỗi khó định vị. Khi có thể, **tạo model và mapper bên trong trước**, giữ contract ngoài; rồi triển khai API V2 hoặc migration database theo kế hoạch độc lập và có test.

### Bẫy F — Dùng “một DTO chung” cho mọi biên

Nếu `InvoiceDTO` vừa là input HTTP, output HTTP, row SQL và domain model, mỗi thay đổi API sẽ tác động database và ngược lại. Việc có vài hàm mapper có thể là chi phí chấp nhận được để **các hợp đồng tiến hóa độc lập**. Không cần tách vô hạn object; chỉ tạo ranh giới khi có khác biệt ý nghĩa hoặc vòng đời.

### Bẫy G — Đánh giá tương thích bằng test xanh nội bộ

Typecheck thành công và test của module mới xanh không chứng minh **client cũ** đọc được JSON, **job cũ** đọc được bảng, hoặc event consumer dùng được message. Dùng contract fixture, consumer test, dữ liệu snapshot và quan sát rollout ở ranh giới thực.

## 11. Liên hệ với các code smell khác

Primitive Obsession có thể là nguyên nhân hoặc triệu chứng đi kèm các smell trọng tâm của module:

| Code smell | Mối liên hệ có thể gặp | Hướng kiểm chứng |
| --- | --- | --- |
| **Long Method** | Mỗi nơi dùng `number` phải lặp validation tiền và quy tắc làm tròn | Xem việc chuyển thành `MoneyVnd` có làm hành vi rõ hơn không; tách các bước nếu cần |
| **Large Class** | Lớp `PaymentManager` tự parse JSON, kiểm tra tiền, viết SQL và gửi response | Xác định trách nhiệm miền/transport/persistence, cân nhắc adapter theo ranh giới |
| **Duplicate Code** | Nhiều endpoint đều kiểm tra `amount_vnd >= 0` và parse ID | Xác minh cùng hợp đồng; dùng parser/kiểu chung khi thật sự cùng quy tắc |
| **Feature Envy** | Một service thao tác trực tiếp nhiều field của `Money` để xác định hành vi tiền tệ | Cân nhắc đưa bất biến/operation về value object hoặc policy phù hợp |
| **Shotgun Surgery** | Mỗi đổi đơn vị tiền lại sửa nhiều controller, repository và worker | Đánh giá mapping tập trung theo ranh giới, lịch sử thay đổi và owner của quy tắc |

Một lớp mapper duy nhất không phải “thần dược” nếu nó trở thành **God Class** chứa tất cả schema và mọi version. Cân nhắc chia mapper theo **hợp đồng/version và ranh giới nghiệp vụ** để mỗi thay đổi có phạm vi kiểm thử rõ. Không tách thành nhiều module chỉ để đạt chỉ số số dòng nhỏ hơn.

## 12. Bài luyện kiểm tra hiểu biết

### Tình huống A — Đổi domain model, API vẫn V1

API V1 trả `{ "amount_vnd": 125000 }`. Bạn tạo `MoneyVnd` trong domain. Một lập trình viên đề xuất sửa response thành `{ "amount": { "value": 125000 } }` cho “đồng bộ với code mới”.

**Gợi ý:** Đây là thay đổi hợp đồng công khai, không phải phần bắt buộc của refactoring. Hãy giữ `toInvoiceResponseV1` trả `amount_vnd: number` và kiểm chứng bằng fixture V1. Nếu cần cấu trúc mới, thiết kế V2 hoặc chiến lược versioning thích hợp.

### Tình huống B — Dữ liệu số nguyên vượt giới hạn

Database có cột `BIGINT` và một bản ghi lớn hơn `Number.MAX_SAFE_INTEGER`. Driver trả chuỗi decimal, nhưng mapper gọi `Number(row.amount_vnd)`.

**Gợi ý:** Việc ép kiểu có thể mất precision. Cần representation nội bộ và schema API được chọn có chủ đích, ví dụ `bigint`/decimal library trong domain và decimal string ở biên phù hợp; không ép về `number` chỉ vì kiểu cũ quen thuộc. Xem đó là thay đổi dữ liệu/hợp đồng, bổ sung kiểm thử giá trị lớn.

### Tình huống C — Trường thiếu và null trong PATCH

API cho phép PATCH `discount_code`: thiếu trường nghĩa là “giữ nguyên”, `null` nghĩa là “xóa”. Mapper mới đặt `discountCode = body.discount_code ?? undefined`.

**Gợi ý:** Biểu thức đã gộp `null` và `undefined`, làm mất ý nghĩa “xóa”. Phải kiểm tra **field có hiện diện không**, rồi xử lý `null` và chuỗi hợp lệ theo từng nhánh. Thêm contract test cho cả ba trường hợp thiếu/null/chuỗi.

### Tình huống D — Rename cột khi rolling deployment

Đội đổi `amount_vnd` thành `amount_minor` và xóa cột cũ trong một migration, dù một số instance phiên bản cũ vẫn đọc cột cũ.

**Gợi ý:** Các instance cũ sẽ lỗi. Cần tiến trình expand–migrate–contract, ma trận reader/writer, backfill và kiểm tra không còn consumer cũ trước khi drop. Nếu hai cột cùng tồn tại, phải quản lý tính nhất quán khi ghi và đối soát chênh lệch.

### Tình huống E — Siết validation ID

`CustomerId.parse` mới chỉ chấp nhận `cus-[0-9]+`, nhưng dữ liệu lịch sử chứa cả `legacy_AB12` hợp lệ theo hợp đồng cũ.

**Gợi ý:** Siết ngay parser sẽ làm hỏng đường đọc dữ liệu. Cần tìm quy tắc định danh thực tế, chọn cách xử lý legacy có thẩm định, migration hoặc versioned mapper. Không mặc nhiên biến ID legacy thành ID mới bằng phép trim/replace có nguy cơ trùng lặp.

### Tình huống F — Đã dùng value object, cần đổi database không?

Service hiện làm việc với `MoneyVnd`, API giữ nguyên `amount_vnd`, repository có `toInvoiceRow/fromInvoiceRow` và các test hợp đồng đều đạt.

**Gợi ý:** Không cần đổi schema chỉ vì domain đã dùng value object. Chỉ thay lưu trữ khi có yêu cầu mới thực sự (đa tiền tệ, precision, hiệu năng, ràng buộc…), với kế hoạch tương thích riêng.

## 13. Checklist trước khi kết thúc một refactoring ở biên dữ liệu

- [ ] Đã xác định **hợp đồng công khai** của API, database, event và các consumer hiện hữu?
- [ ] Primitive nào thật sự đại diện cho **khái niệm miền có bất biến** đáng mô hình hóa?
- [ ] DTO của API, domain model và persistence row có **ranh giới mapping rõ ràng**?
- [ ] Parser nhận **dữ liệu runtime chưa đáng tin cậy** và kiểm tra đúng hợp đồng hiện có?
- [ ] Serializer vẫn xuất đúng **field, kiểu dữ liệu, đơn vị, trạng thái, format và mã lỗi** của version hiện tại?
- [ ] Đã xử lý **NaN, Infinity, overflow, precision**, đơn vị tiền và cách làm tròn?
- [ ] Đã phân biệt **thiếu field, `null`, giá trị rỗng, false và 0** theo ngữ nghĩa hợp đồng?
- [ ] Đã xác minh timezone, ngày lịch và timestamp trước khi chuyển sang kiểu thời gian?
- [ ] Dữ liệu legacy có thể đọc được, hoặc có đường migration/xử lý lỗi đã được kiểm chứng?
- [ ] Nếu đổi schema, đã có ma trận **reader/writer**, backfill, đối soát, rollback và điều kiện drop cột cũ?
- [ ] Nếu đổi API, đã có **versioning và consumer migration**, thay vì đổi ngầm response V1?
- [ ] Contract fixture, mapping round-trip và các integration/consumer test phù hợp đã được chuẩn bị hoặc chạy?

**Điều cần ghi nhớ:** Primitive Obsession là tín hiệu rằng các giá trị nguyên thủy đang che khuất ý nghĩa và bất biến nghiệp vụ. Refactoring có thể đưa ý nghĩa đó vào **value object hoặc kiểu miền phù hợp**, nhưng **API, lưu trữ và dữ liệu đã phát hành là những hợp đồng độc lập**. Hãy kiểm chứng chuyển đổi ở từng ranh giới, giữ phiên bản hiện hành ổn định khi có thể, và chỉ triển khai migration/versioning khi thực sự cần thay đổi hợp đồng. Chất lượng thiết kế được cải thiện khi lỗi nhầm kiểu khó xảy ra hơn **và** các consumer cũ tiếp tục hoạt động theo cam kết.
