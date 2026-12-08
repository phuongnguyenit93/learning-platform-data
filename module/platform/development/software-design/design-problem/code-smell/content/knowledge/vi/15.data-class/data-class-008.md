# Kiểm chứng tác động tới ánh xạ, tuần tự hóa và lưu trữ sau thay đổi

Một hệ thống hóa đơn có lớp `InvoiceData` gồm các trường `id`, `customerId`, `amountVnd`, `status` và `issuedAt`, kèm getter/setter. Phần kiểm tra “chỉ hóa đơn nháp mới được phát hành” lại nằm ở `BillingService`, một số màn hình tự sửa `status`, còn repository biến lớp đó thành hàng SQL. Người review nhận ra dấu hiệu **Data Class** (*lớp chỉ chứa dữ liệu*): dữ liệu và các quy tắc bảo vệ nó không được đặt gần nhau.

Một phương án refactoring là cho `Invoice` sở hữu chuyển trạng thái `issue()`, không để caller sửa `status` tùy ý. Nhưng nếu thay `InvoiceData` bằng domain object rồi trả thẳng nó qua HTTP hoặc cho ORM tự serialize, API có thể đổi từ `invoice_id` thành `id`, một trường `Date` có thể đổi định dạng và một cột `issued_at` có thể không được đọc lại đúng. **Thiết kế miền có thể tốt hơn trong khi hợp đồng bên ngoài lại bị phá vỡ.**

Bài thuộc chương **Lớp chỉ chứa dữ liệu** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn cách nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng **ngữ cảnh, test và chỉ số**, rồi refactoring có căn cứ. Trọng tâm ở đây là **kiểm chứng ảnh hưởng của việc thêm hành vi, đóng gói dữ liệu hoặc thay model lên ánh xạ (mapping), tuần tự hóa (serialization) và lưu trữ (persistence)**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Data Class đáng nghi** với **DTO, database record, schema model và immutable data structure** có chức năng hợp lý.
2. Xác định các hợp đồng bị ảnh hưởng khi chuyển dữ liệu và hành vi về một domain object.
3. Viết mapper hai chiều giữa **API V1 ↔ domain ↔ persistence row** mà không làm rò rỉ chi tiết của mỗi tầng.
4. Kiểm tra sự khác nhau của `Date`, `null`, missing field, enum, đơn vị tiền và kiểu số khi chuyển đổi.
5. Sử dụng unit test, round-trip test, contract test và dữ liệu lịch sử để đánh giá refactoring.
6. Lập kế hoạch chuyển đổi theo từng bước; chỉ làm migration database hay version API khi **hợp đồng thực sự cần thay đổi**.

## 1. Data Class: dữ liệu có đang thiếu chủ sở hữu hành vi?

**Data Class** thường chỉ một class có phần lớn nội dung là field và accessor, còn hành vi gắn chặt với dữ liệu nằm rải rác ở những nơi khác. Mối nguy chính không phải “class ít method” mà là **các quy tắc và bất biến bị quản lý bên ngoài đối tượng sở hữu trạng thái**.

Ví dụ một hóa đơn có trạng thái `DRAFT` hoặc `ISSUED`. Nếu mọi service đều có thể gán `status = "ISSUED"` nhưng quên gắn ngày phát hành, hệ thống có thể lưu bản ghi không nhất quán. Một thao tác `invoice.issue(at)` đóng gói **điều kiện và các trường phải cập nhật cùng nhau** là ứng viên cải thiện.

Tuy nhiên, không phải mọi lớp/đối tượng chứa dữ liệu đều có smell:

| Cấu trúc | Vai trò đúng của nó | Khi nào cần xem thêm? |
| --- | --- | --- |
| **API DTO** | Chứa dữ liệu truyền qua JSON với tên trường và schema công khai | Nếu chứa quy tắc nghiệp vụ phức tạp thay vì ánh xạ hợp đồng |
| **Database row/ORM mapping** | Đại diện cột, quan hệ và metadata lưu trữ | Nếu toàn bộ domain phụ thuộc chặt vào setters và lifecycle của ORM |
| **Domain entity** | Sở hữu danh tính, trạng thái, chuyển đổi và bất biến của đối tượng nghiệp vụ | Nếu chỉ là bao dữ liệu, còn service ngoài sửa trạng thái tùy ý |
| **Value object** | Giữ giá trị và quy tắc hợp lệ, thường không có danh tính độc lập | Nếu chỉ bọc primitive mà không mang thêm ý nghĩa hoặc bảo vệ nào |
| **Read model/projection** | Trả dữ liệu tối ưu cho màn hình, tìm kiếm, báo cáo | Nếu bị dùng làm đối tượng ghi và bỏ qua quy tắc cập nhật |
| **Event/message schema** | Mang sự kiện đã xảy ra theo contract có phiên bản | Nếu bị sửa như entity sống hoặc thay schema không xét consumer |

Một immutable record chỉ có field có thể là **thiết kế data-oriented hợp lý**, đặc biệt trong hệ thống thuần hàm hoặc luồng dữ liệu. Không ép mọi record thành class có method. Câu hỏi là **bất biến nào phải được bảo vệ, ai đang sở hữu nó và hậu quả của việc để bên ngoài thao tác trực tiếp**.

### 1.1. Dấu hiệu cụ thể để điều tra

- Nhiều service chứa điều kiện `if (invoice.status === "DRAFT")` trước khi thay đổi cùng một trạng thái.
- Các caller được phép ghi nhiều field có **quan hệ bất biến**: `status = "ISSUED"` phải đi với `issuedAt`.
- Dữ liệu có getter/setter công khai, còn mọi quyết định đều là các hàm `InvoiceUtils`, `BillingManager` hoặc script rời.
- Một thay đổi quy tắc phải sửa cả controller, job nền, import CSV và batch processor vì mỗi nơi tự tạo/sửa object.
- Test kiểm tra domain luôn phải dựng database hoặc HTTP layer vì không có điểm xử lý hành vi miền độc lập.

Các dấu hiệu cần được đối chiếu với **yêu cầu nghiệp vụ và lịch sử thay đổi**. Một điều kiện bị lặp cũng có thể phục vụ hai chính sách khác nhau; đừng gom tất cả vào entity mà không biết chủ sở hữu quy tắc.

## 2. Ba hợp đồng cần tách bạch khi refactoring Data Class

Thay model bên trong thường đụng tới **ba dạng biểu diễn**:

| Biên | Hình dạng ví dụ | Ai phụ thuộc vào nó? |
| --- | --- | --- |
| **API V1** | `invoice_id`, `amount_vnd`, `issued_at` trong JSON | Web/mobile, ứng dụng đối tác, OpenAPI schema |
| **Domain** | `Invoice.issue(at)`, `status`, `snapshot()` | Use case và chính sách hóa đơn |
| **Persistence** | Cột `invoice_id`, `amount_vnd`, `issued_at` trong bảng | ORM, báo cáo, batch, migration, bản ứng dụng cũ |

Chúng có thể biểu diễn cùng thông tin, nhưng **khác quyền sở hữu và chu kỳ thay đổi**. Đổi một getter trong entity không nhất thiết cho phép đổi tên JSON của API V1; thêm một method domain không nhất thiết yêu cầu ALTER TABLE.

~~~mermaid
flowchart LR
  CLIENT["Client/API V1"] --> PARSE["API parser + validator"]
  PARSE --> USE["Application use case"]
  USE --> DOMAIN["Invoice: hành vi + bất biến"]
  DOMAIN --> MAPPER["Persistence mapper"]
  MAPPER --> DB["Database: schema hiện hữu"]
  DB --> MAPPER
  DOMAIN --> SERIAL["API serializer V1"]
  SERIAL --> CLIENT
~~~

Tầng mapper không bắt buộc phải là một class cho mỗi mũi tên. Với hệ thống nhỏ, vài hàm thuần là đủ. Giá trị của các ranh giới là **không để domain phụ thuộc vào snake_case của HTTP hoặc đặc tính của driver SQL**, đồng thời không bắt client bên ngoài hiểu cách cài đặt domain object.

### 2.1. Ba câu hỏi trước khi thay model

1. **Người dùng bên ngoài quan sát gì?** Tên field, kiểu JSON, đơn vị, mã lỗi, thứ tự và quy tắc optional/null.
2. **Dữ liệu đã lưu có hình dạng gì?** Tên cột, `NULL`, enum, datetime, encoding, precision và legacy rows.
3. **Bất biến mới có chấp nhận mọi trạng thái hợp lệ trước đây không?** Nếu không, có đang làm refactoring hay **thay đổi chính sách/dữ liệu**?

Chỉ khi trả lời rõ ba câu hỏi trên mới nên quyết định cách tổ chức domain và nơi chuyển đổi.

## 3. Ví dụ trước refactoring: InvoiceData bị sửa trực tiếp

Giả sử hệ thống có hợp đồng minh họa:

- Hóa đơn có ID, khách hàng, số tiền **nguyên VND không âm**, trạng thái `DRAFT` hoặc `ISSUED`.
- Nếu `DRAFT`, `issuedAt` bằng `null`; nếu `ISSUED`, `issuedAt` là thời điểm UTC.
- Chỉ hóa đơn `DRAFT` được phát hành; thao tác phát hành gắn ngày giờ do use case cung cấp.
- API V1 dùng tên field `snake_case`, còn database giữ các cột tương ứng.

Các quy tắc trên là **giả định cho bài học**, không phải tuyên bố về mọi ứng dụng hóa đơn. Refactor một hệ thống thật phải đối chiếu với quy tắc mà ứng dụng hiện đang thực thi; nếu trước đó cho phép trạng thái khác, việc siết validation là **thay đổi hành vi** cần tách riêng.

### 3.1. Đối tượng chứa dữ liệu, hành vi ở bên ngoài

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED";

class InvoiceData {
  constructor(
    public id: string,
    public customerId: string,
    public amountVnd: number,
    public status: InvoiceStatus,
    public issuedAt: Date | null
  ) {}
}

function issueInvoice(invoice: InvoiceData, at: Date): void {
  if (invoice.status !== "DRAFT") {
    throw new Error("Invoice is not draft");
  }
  invoice.status = "ISSUED";
  invoice.issuedAt = at;
}
~~~

Một lời gọi khác có thể bỏ qua hàm `issueInvoice`:

~~~typescript
// Đoạn mã đáng nghi ở một luồng import/batch:
invoice.status = "ISSUED";
// issuedAt bị bỏ quên.
~~~

`InvoiceData` không kiểm soát được trạng thái vì caller có thể gán vào field công khai. Đây là một **nghi vấn Data Class có cơ sở** khi nhiều đường ghi phải tuân cùng quy tắc. Nhưng lớp dữ liệu đó cũng có thể đang được serializer/ORM dựa vào; **không nên đổi tất cả field thành private và xóa constructor trước khi kiểm tra các biên dùng nó**.

### 3.2. Những phụ thuộc tưởng nhỏ cần tìm

~~~typescript
const body = JSON.stringify(invoice);

// Một nơi khác dùng trực tiếp dữ liệu:
const invoiceId = invoice.id;
const timestamp = invoice.issuedAt?.toISOString() ?? null;

// Một ORM có thể gán từng field của record khi hydrate:
// invoice.status = row.status
// invoice.issuedAt = parseDate(row.issued_at)
~~~

`JSON.stringify(invoice)` với object runtime phụ thuộc thuộc tính enumerable, còn property `Date` có cơ chế serialize riêng. Nếu refactor class và field private, output có thể thay đổi dù các getter vẫn trả đúng dữ liệu. ORM dùng reflection, decorator hay constructor mặc định cũng có thể không hydrate được một entity có constructor private.

**Tác động phải kiểm chứng ở code sử dụng thật**; ví dụ chỉ nêu những đường phụ thuộc thường gặp, không khẳng định mọi ORM hoặc serializer đều hoạt động giống nhau.

## 4. Chọn ranh giới: domain giữ hành vi, DTO/row giữ dữ liệu

Một phương án là chuyển những quy tắc **phải luôn đúng cùng nhau** vào `Invoice`, còn API và persistence sử dụng các kiểu dữ liệu riêng. Để tránh phụ thuộc ngược, domain không nhận nguyên `InvoiceRow` có tên cột SQL.

### 4.1. Domain snapshot là một hợp đồng nội bộ

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED";

type InvoiceSnapshot = Readonly<{
  id: string;
  customerId: string;
  amountVnd: number;
  status: InvoiceStatus;
  issuedAt: Date | null;
}>;
~~~

`InvoiceSnapshot` mô tả dữ liệu cần để **khôi phục hoặc đọc trạng thái entity** trong ứng dụng. Nó không phải JSON API và không phải row của database. `Date` có thể là lựa chọn phù hợp cho thời điểm tính theo milliseconds, nhưng nếu hệ thống cần độ chính xác nano-giây hoặc lịch nghiệp vụ không có timezone, phải chọn kiểu khác.

### 4.2. Entity kiểm soát việc phát hành

~~~typescript
class Invoice {
  private constructor(
    readonly id: string,
    readonly customerId: string,
    readonly amountVnd: number,
    private _status: InvoiceStatus,
    private _issuedAt: Date | null
  ) {}

  static restore(snapshot: InvoiceSnapshot): Invoice {
    if (!snapshot.id || !snapshot.customerId) {
      throw new Error("Invoice identity is required");
    }
    if (
      !Number.isSafeInteger(snapshot.amountVnd) ||
      snapshot.amountVnd < 0
    ) {
      throw new Error("Invalid invoice amount");
    }
    if (
      snapshot.status === "DRAFT" &&
      snapshot.issuedAt !== null
    ) {
      throw new Error("Draft cannot have issue time");
    }
    if (
      snapshot.status === "ISSUED" &&
      snapshot.issuedAt === null
    ) {
      throw new Error("Issued invoice needs issue time");
    }
    if (
      snapshot.issuedAt !== null &&
      !Number.isFinite(snapshot.issuedAt.getTime())
    ) {
      throw new Error("Invalid issue time");
    }

    return new Invoice(
      snapshot.id,
      snapshot.customerId,
      snapshot.amountVnd,
      snapshot.status,
      snapshot.issuedAt === null
        ? null
        : new Date(snapshot.issuedAt.getTime())
    );
  }

  static createDraft(
    id: string,
    customerId: string,
    amountVnd: number
  ): Invoice {
    return Invoice.restore({
      id, customerId, amountVnd,
      status: "DRAFT", issuedAt: null
    });
  }

  get status(): InvoiceStatus {
    return this._status;
  }

  get issuedAt(): Date | null {
    return this._issuedAt === null
      ? null
      : new Date(this._issuedAt.getTime());
  }

  issue(at: Date): void {
    if (this._status !== "DRAFT") {
      throw new Error("Invoice is not draft");
    }
    if (!Number.isFinite(at.getTime())) {
      throw new Error("Invalid issue time");
    }
    this._status = "ISSUED";
    this._issuedAt = new Date(at.getTime());
  }

  snapshot(): InvoiceSnapshot {
    return {
      id: this.id,
      customerId: this.customerId,
      amountVnd: this.amountVnd,
      status: this._status,
      issuedAt: this.issuedAt
    };
  }
}
~~~

Ở đây `issue()` giữ hai trường **`status` và `issuedAt`** nhất quán; nơi gọi không thể chỉnh chúng bằng API công khai của TypeScript. `snapshot()` và getter `issuedAt` tạo bản sao `Date` để bên ngoài không vô tình sửa một object thời gian mutable đang thuộc entity.

**Giới hạn cần hiểu:** `readonly` và `private` trong TypeScript chủ yếu là ràng buộc ở thời điểm typecheck; việc nhận dữ liệu qua JSON, cast không an toàn hay reflection không được compiler bảo vệ. Cần tiếp tục validation ở ranh giới runtime, kiểm soát nơi tạo đối tượng và tránh đưa domain object chưa kiểm tra vào trạng thái bất hợp lệ.

### 4.3. Vì sao không gom mọi quy tắc vào entity?

`Invoice` nên sở hữu bất biến của **chính hóa đơn**. Những chính sách độc lập như thuế theo quốc gia, chiến dịch chiết khấu, quyền người dùng hay lịch gửi email có thể thuộc **policy/application service** khác. Chuyển mọi `InvoiceUtils` vào một class có thể tạo **Large Class**; chuyển quy tắc của subsystem khác vào `Invoice` có thể làm tăng coupling.

Hãy chuyển hành vi khi có bằng chứng rằng nó cần **trạng thái và bất biến của đối tượng này**. Không trộn các bước IO vào `issue()` chỉ để có một method duy nhất; phần ghi database và phát event có thể được điều phối bên ngoài entity theo use case.

## 5. Ánh xạ từ persistence row sang domain mà không lộ SQL

Giả sử bảng `invoices` đang có bốn cột nghiệp vụ và một cột thời gian:

~~~sql
CREATE TABLE invoices (
  invoice_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  amount_vnd BIGINT NOT NULL,
  status TEXT NOT NULL,
  issued_at TEXT NULL
);
~~~

Đây là **schema minh họa** cho bài; không phải lệnh cần chạy với hệ thống thật. Quy ước trong ví dụ là `issued_at` khi khác `NULL` phải có định dạng UTC canonical dạng `2026-12-08T03:20:00.000Z`.

### 5.1. Row phản ánh cấu trúc lưu trữ

~~~typescript
type InvoiceRow = {
  invoice_id: string;
  customer_id: string;
  amount_vnd: number;
  status: string;
  issued_at: string | null;
};

function parseInvoiceStatus(raw: string): InvoiceStatus {
  if (raw === "DRAFT" || raw === "ISSUED") {
    return raw;
  }
  throw new Error("Unsupported invoice status");
}

function parseCanonicalUtc(raw: string): Date {
  const date = new Date(raw);
  if (
    !Number.isFinite(date.getTime()) ||
    date.toISOString() !== raw
  ) {
    throw new Error("Invalid canonical UTC timestamp");
  }
  return date;
}
~~~

`InvoiceRow` là shape **sau khi driver đã chuyển đổi dữ liệu sang kiểu phù hợp**. Trên một số driver, SQL `BIGINT` có thể được trả về dưới dạng `string` hoặc `bigint`; không nên ép `Number(bigValue)` mà thiếu kiểm tra precision. Việc chọn `number` trong ví dụ giả định dữ liệu đã nằm trong miền **số nguyên an toàn** và có adapter kiểm chứng điều đó.

`parseCanonicalUtc` kiểm tra cả khả năng parse lẫn dạng biểu diễn chuẩn. Nếu dữ liệu cũ từng lưu `2026-12-08T10:20:00+07:00` hoặc bỏ milliseconds, parser này **sẽ từ chối dù đó có thể là cùng một thời điểm hợp lệ**. Khi đó cần xác minh hợp đồng cũ và thiết kế mapper legacy/migration, không triển khai parser chặt hơn mà không điều tra dữ liệu.

### 5.2. Mapper hai chiều

~~~typescript
function fromInvoiceRow(row: InvoiceRow): Invoice {
  return Invoice.restore({
    id: row.invoice_id,
    customerId: row.customer_id,
    amountVnd: row.amount_vnd,
    status: parseInvoiceStatus(row.status),
    issuedAt:
      row.issued_at === null
        ? null
        : parseCanonicalUtc(row.issued_at)
  });
}

function toInvoiceRow(invoice: Invoice): InvoiceRow {
  const snapshot = invoice.snapshot();
  return {
    invoice_id: snapshot.id,
    customer_id: snapshot.customerId,
    amount_vnd: snapshot.amountVnd,
    status: snapshot.status,
    issued_at:
      snapshot.issuedAt === null
        ? null
        : snapshot.issuedAt.toISOString()
  };
}
~~~

Domain không chứa `invoice_id`, `issued_at` hoặc metadata ORM. Repository có thể dùng mapper này khi đọc/ghi. Một lần refactor `Invoice.issue()` không bắt buộc thay schema; mapper vẫn xuất **đúng tên cột và kiểu dữ liệu đã cam kết**.

**Điều phải kiểm chứng:** nếu database có trigger cập nhật `issued_at`, default timestamp, computed column hoặc transaction riêng, mapper ở trên chưa đủ để mô tả toàn bộ hành vi. Hãy kiểm tra các ranh giới đó trước khi thay đường lưu.

### 5.3. Không cho persistence “hydrate” bằng cách phá invariant

Một ORM có thể từng làm:

~~~typescript
// Minh họa cách gán field trực tiếp ở model cũ:
const data = new InvoiceData("", "", 0, "DRAFT", null);
data.id = row.invoice_id;
data.status = row.status as InvoiceStatus;
data.issuedAt = row.issued_at ? new Date(row.issued_at) : null;
~~~

Khi chuyển sang `Invoice`, cách gán này không còn là đường tạo hợp lệ. **Đừng mở public setters chỉ để ORM tiếp tục gán tùy ý** nếu mục tiêu là giữ invariant. Thay vào đó có thể map từ row sang snapshot đã validate rồi `Invoice.restore()`, hoặc dùng domain mapper/transformer của ORM phù hợp.

Tùy ORM, việc dùng constructor private, proxy, entity decorator hoặc lazy loading có các giới hạn riêng. Không khẳng định một cách mapping duy nhất chạy được với mọi thư viện; cần kiểm thử integration với **ORM, driver và database thực của dự án**.

## 6. Giữ hợp đồng tuần tự hóa của API V1

Giả sử response V1 đã được client sử dụng:

~~~json
{
  "invoice_id": "inv-17",
  "customer_id": "cus-42",
  "amount_vnd": 250000,
  "status": "ISSUED",
  "issued_at": "2026-12-08T03:20:00.000Z"
}
~~~

Đừng trả trực tiếp `Invoice` với `JSON.stringify(invoice)` chỉ vì API của class mới có getter. Kết quả phụ thuộc thuộc tính runtime có thể serialize; nó **không tự đảm bảo** tên field và quy ước của V1.

### 6.1. DTO riêng và serializer tường minh

~~~typescript
type InvoiceResponseV1 = {
  invoice_id: string;
  customer_id: string;
  amount_vnd: number;
  status: InvoiceStatus;
  issued_at: string | null;
};

function toInvoiceResponseV1(
  invoice: Invoice
): InvoiceResponseV1 {
  const snapshot = invoice.snapshot();
  return {
    invoice_id: snapshot.id,
    customer_id: snapshot.customerId,
    amount_vnd: snapshot.amountVnd,
    status: snapshot.status,
    issued_at:
      snapshot.issuedAt === null
        ? null
        : snapshot.issuedAt.toISOString()
  };
}
~~~

Hàm serializer giữ `snake_case`, `status`, đơn vị VND và định dạng UTC như hợp đồng V1. Nếu domain sau này đổi sang `Money` hoặc một cấu trúc trạng thái phong phú hơn, mapper này vẫn có thể giữ payload công khai cho client cũ.

**Không nên dựa vào tên getter:** việc một object có `get issuedAt()` không có nghĩa `JSON.stringify()` sẽ tự tạo field `issued_at`. Cũng không nên dùng decorator hoặc `toJSON()` của domain mà không đánh giá consumer: chúng có thể kéo quyết định format của transport vào domain và gây tác động cho nhiều loại serializer.

### 6.2. Request cũng cần adapter và runtime validation

~~~typescript
type CreateInvoiceCommand = {
  customerId: string;
  amountVnd: number;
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

function parseCreateInvoiceV1(body: unknown): CreateInvoiceCommand {
  if (!isRecord(body)) {
    throw new Error("Invalid request body");
  }
  if (
    typeof body.customer_id !== "string" ||
    body.customer_id.length === 0
  ) {
    throw new Error("Invalid customer id");
  }
  if (
    typeof body.amount_vnd !== "number" ||
    !Number.isSafeInteger(body.amount_vnd) ||
    body.amount_vnd < 0
  ) {
    throw new Error("Invalid amount in VND");
  }

  return {
    customerId: body.customer_id,
    amountVnd: body.amount_vnd
  };
}
~~~

Với TypeScript, `as CreateInvoiceCommand` **không** kiểm chứng JSON đến từ network. Parser phải nhận dữ liệu chưa đáng tin cậy. Tuy nhiên, nếu API V1 trước đây thực sự chấp nhận số dưới dạng string, cách kiểm tra mới sẽ **thay đổi hành vi**. Trong sản phẩm thật, validation phải theo hợp đồng hiện hành hoặc đi kèm kế hoạch versioning/compatibility.

### 6.3. Tách use case khỏi transport

~~~typescript
// Phác thảo ứng dụng, không gắn với framework HTTP cụ thể.
const command = parseCreateInvoiceV1(requestBody);
const invoice = Invoice.createDraft(
  generatedInvoiceId,
  command.customerId,
  command.amountVnd
);
await invoiceRepository.save(toInvoiceRow(invoice));
const responseBody = toInvoiceResponseV1(invoice);
~~~

Ví dụ sử dụng các biến `requestBody`, `generatedInvoiceId` và `invoiceRepository` do hệ thống thực cung cấp. Nó minh họa **đường dữ liệu**, chưa bao gồm authorization, phát sinh ID, transaction, event hay xử lý lỗi. Lớp domain chịu trách nhiệm bất biến; adapter HTTP và repository chịu trách nhiệm hợp đồng của mỗi biên.

## 7. Những khác biệt serialization dễ bị bỏ sót

### 7.1. `null`, trường vắng mặt và `undefined`

Các payload sau **không phải luôn cùng nghĩa**:

~~~json
{ "issued_at": null }
~~~

~~~json
{}
~~~

Trong API V1 minh họa, hóa đơn nháp trả `"issued_at": null`. Nếu đổi sang `issuedAt?: Date`, một serializer bỏ qua field `undefined` có thể tạo `{}`, phá client kiểm tra sự hiện diện của `issued_at`.

Với API PATCH, thiếu field có thể nghĩa là **giữ nguyên**, còn `null` nghĩa là **xóa**. Không dùng `value ?? default` khi hợp đồng cần phân biệt hai trường hợp. Khi thay class bằng value object hoặc thêm getter, phải test cả field thiếu, field `null` và giá trị hợp lệ.

### 7.2. Date và timezone

`new Date("2026-12-08T03:20:00.000Z")` là một thời điểm UTC. Nó không tương đương về ý nghĩa với `"2026-12-08"` nếu trường sau biểu thị **ngày lịch**. Việc chuyển qua `Date` có thể làm mất cách biểu diễn ban đầu, timezone hoặc precision của cột.

Nếu hợp đồng trả timestamp canonical UTC theo milliseconds, `toISOString()` có thể phù hợp. Nếu hệ thống lưu offset của nơi phát hành hoặc dùng microseconds trong database, cần mapper và kiểu miền bảo vệ thông tin tương ứng. **Không đổi timezone/precision chỉ để sử dụng kiểu `Date` tiện hơn**.

### 7.3. Kiểu số và đơn vị tiền

Trong ví dụ, `amount_vnd: 250000` là **250.000 VND nguyên**. Không tự nhân 100 vì một số đồng tiền khác có hai chữ số nhỏ hơn đơn vị chính. Với giá trị lớn hơn `Number.MAX_SAFE_INTEGER`, JavaScript `number` có thể mất precision; SQL `BIGINT` hoặc `DECIMAL` cần adapter và contract thích hợp, có thể dùng decimal string/bigint ở các nơi phù hợp.

~~~typescript
// Không nên dùng khi giá trị DB có thể vượt miền số nguyên an toàn:
const unsafeAmountVnd = Number(rawAmountFromBigIntColumn);

// Với hợp đồng hiện tại, hãy kiểm tra kiểu, miền giá trị và
// đơn vị trước khi tạo Invoice hoặc serialize ra JSON.
~~~

Đoạn trên là **cảnh báo**, không phải cách chuyển đổi được khuyến nghị. JSON không hỗ trợ `bigint` trực tiếp; nếu chuyển API number sang decimal string, đó là **thay đổi hợp đồng** cần kiểm tra consumer và version.

### 7.4. Enum và dữ liệu đã phát hành

`InvoiceStatus` mới có `DRAFT/ISSUED` nhưng dữ liệu lịch sử có thể chứa `"PAID"`, `"CANCELLED"` hoặc mã trạng thái viết thường. Không tự gán chúng thành `ISSUED` để parser không lỗi. Cần xác minh dữ liệu nào hợp lệ theo phiên bản cũ và chọn **migration, legacy mapping, hoặc mở rộng domain state** có căn cứ.

Sự xuất hiện của giá trị không nhận diện được có thể là **lỗi dữ liệu, bản ghi từ phiên bản mới hơn hoặc chính sách chưa được mô hình hóa**. Mỗi trường hợp đòi hỏi cách xử lý khác nhau.

### 7.5. Field order, encoding và các consumer đặc biệt

Phần lớn client JSON dùng tên field chứ không dựa vào thứ tự, nhưng một số hệ thống ký số payload, so sánh byte, hoặc import file có thứ tự cột cố định. Khi đó **khác biệt serialization nhỏ** có thể phá xác minh chữ ký hoặc job. API contract test nên bám đúng yêu cầu của consumer thực, không giả định mọi thay đổi hình thức đều vô hại.

## 8. Lưu trữ và ORM: refactoring có thể tác động vòng đời entity

Việc thêm method và đóng gói field là một thay đổi thiết kế domain, nhưng ORM có thể dựa vào những đặc điểm kỹ thuật:

| Khía cạnh | Điều ORM/driver có thể phụ thuộc | Nguy cơ khi thay class |
| --- | --- | --- |
| **Khởi tạo** | Constructor không tham số, reflection hoặc entity factory | Constructor private khiến hydration thất bại |
| **Field mapping** | Tên property, decorator, getter/setter | Đổi `issuedAt` thành `_issuedAt` làm mapper mất dữ liệu |
| **Change tracking** | Proxy, snapshot/dirty checking hoặc setter interception | Chuyển `status` không được nhận diện để ghi |
| **Lazy relation** | Proxy trả quan hệ khi đọc property | Gọi domain method có thể phát sinh IO ngoài dự kiến |
| **Transaction** | Session/Unit of Work, flush, save/merge | Đổi thời điểm lưu hoặc phát event khi state chưa commit |
| **Optimistic locking** | Version column hoặc compare-and-swap | Việc đổi model bỏ sót version gây lost update |
| **Serialization** | JSON transform, date parser, database converters | Sai schema, precision, null/enum hoặc timezone |
| **Migration dữ liệu** | Bản ghi cũ thiếu cột hoặc chứa giá trị legacy | `restore()` mới từ chối cả bảng cũ |

Vì vậy, với ORM cần kiểm chứng **trên môi trường test tích hợp**: tạo bản ghi, đọc lại, đổi trạng thái bằng domain method, flush/update, đọc lại bằng một session khác; xem dữ liệu và version thực sự đã ghi.

Một cách giảm phụ thuộc ORM là dùng **persistence entity/row riêng** và map sang domain object. Nhưng không nhất thiết mọi dự án phải dùng hai lớp: có hệ thống nhỏ mà ORM entity cũng là domain entity, nếu kiểm soát được invariant và hợp đồng. Quyết định phụ thuộc chi phí mapping so với rủi ro coupling.

## 9. Kiểm chứng bảo toàn hợp đồng bằng test

Test không chỉ xác nhận `Invoice.issue()` hoạt động. Nó cần chứng minh **cùng dữ liệu đi qua các biên vẫn giữ giá trị và hình dạng mong đợi**.

### 9.1. Unit test cho bất biến miền

Ví dụ Vitest; giả định các kiểu và hàm phía trên được import từ module ứng dụng:

~~~typescript
import { describe, expect, it } from "vitest";

describe("Invoice", () => {
  it("phát hành hóa đơn nháp, gắn đúng thời điểm", () => {
    const invoice = Invoice.createDraft(
      "inv-17", "cus-42", 250_000
    );
    const at = new Date("2026-12-08T03:20:00.000Z");

    invoice.issue(at);

    expect(invoice.status).toBe("ISSUED");
    expect(invoice.issuedAt?.toISOString())
      .toBe("2026-12-08T03:20:00.000Z");
  });

  it("không cho phát hành lần thứ hai", () => {
    const invoice = Invoice.createDraft(
      "inv-17", "cus-42", 250_000
    );
    invoice.issue(new Date("2026-12-08T03:20:00.000Z"));

    expect(() => invoice.issue(
      new Date("2026-12-08T04:00:00.000Z")
    )).toThrow("Invoice is not draft");
  });

  it("không lộ Date mutable của entity", () => {
    const invoice = Invoice.createDraft(
      "inv-17", "cus-42", 250_000
    );
    invoice.issue(new Date("2026-12-08T03:20:00.000Z"));

    const outside = invoice.issuedAt!;
    outside.setUTCFullYear(2030);

    expect(invoice.issuedAt?.toISOString())
      .toBe("2026-12-08T03:20:00.000Z");
  });
});
~~~

Nếu hệ thống thật có thêm trạng thái `CANCELLED` hoặc yêu cầu chuyển trạng thái khác, test cần dựa trên đặc tả tương ứng; không lấy bộ quy tắc giả định này làm chuẩn cho mọi sản phẩm.

### 9.2. Round-trip cho persistence row

~~~typescript
import { expect, it } from "vitest";

it("đọc rồi ghi row giữ nguyên thông tin", () => {
  const row: InvoiceRow = {
    invoice_id: "inv-17",
    customer_id: "cus-42",
    amount_vnd: 250_000,
    status: "ISSUED",
    issued_at: "2026-12-08T03:20:00.000Z"
  };

  const invoice = fromInvoiceRow(row);
  expect(toInvoiceRow(invoice)).toEqual(row);
});

it("giữ issued_at null ở hóa đơn nháp", () => {
  const row: InvoiceRow = {
    invoice_id: "inv-18",
    customer_id: "cus-42",
    amount_vnd: 0,
    status: "DRAFT",
    issued_at: null
  };

  expect(toInvoiceRow(fromInvoiceRow(row))).toEqual(row);
});
~~~

Với các row hợp lệ theo contract, **round-trip** giúp phát hiện việc đổi tên cột, giá trị enum, kiểu dữ liệu và định dạng thời gian. Nhưng nó **không thay thế integration test** với database/driver: type TypeScript có thể chỉ mô tả row đã được driver xử lý, còn dữ liệu thật trả về `bigint`, decimal string hoặc timezone khác.

### 9.3. Contract test cho response V1

~~~typescript
import { expect, it } from "vitest";

it("giữ nguyên payload V1 sau khi đổi domain model", () => {
  const invoice = Invoice.restore({
    id: "inv-17",
    customerId: "cus-42",
    amountVnd: 250_000,
    status: "ISSUED",
    issuedAt: new Date("2026-12-08T03:20:00.000Z")
  });

  expect(toInvoiceResponseV1(invoice)).toEqual({
    invoice_id: "inv-17",
    customer_id: "cus-42",
    amount_vnd: 250_000,
    status: "ISSUED",
    issued_at: "2026-12-08T03:20:00.000Z"
  });
});
~~~

Expected payload nên lấy từ **hợp đồng/fixture đã được thống nhất**, không lấy bằng cách serialize chính object mới. Nếu hai mapper đều có cùng lỗi, so sánh chúng với nhau sẽ không phát hiện vấn đề. Ngoài shape thành công, API contract test thật cần xác minh route, HTTP status, error body, cách xử lý unknown/missing input và mọi consumer quan trọng.

### 9.4. Kiểm thử chuyển đổi trạng thái qua database

Một integration test có giá trị:

1. Insert một row `DRAFT`, `issued_at = NULL`.
2. Load qua repository và `fromInvoiceRow()`.
3. Gọi `invoice.issue(at)`.
4. Save qua `toInvoiceRow()` trong transaction được ứng dụng quy định.
5. Đọc bằng **một session hoặc kết nối khác**.
6. Kiểm tra `status = ISSUED`, `issued_at` đúng, không mất `amount_vnd` và các column version/metadata khác.

Nếu dùng optimistic locking, nên có test hai phiên cập nhật cạnh tranh. Nếu phát event sau lưu, xác minh event chỉ được công bố ở thời điểm phù hợp với hợp đồng giao dịch. Việc chuyển method vào domain **không tự động** giải quyết concurrency hay nhất quán nhiều hệ thống.

## 10. Khi dữ liệu lịch sử không thỏa bất biến mới

Refactoring Data Class thường làm lộ những bản ghi trước đây được ghi qua setter mà không kiểm tra. Ví dụ:

| Row lịch sử | Vấn đề mới phát hiện | Có được tự sửa trong mapper? |
| --- | --- | --- |
| `DRAFT`, `issued_at` khác `NULL` | Trái invariant của ví dụ | Không tự bỏ thời điểm nếu chưa xác minh nguồn |
| `ISSUED`, `issued_at = NULL` | Thiếu dấu thời gian phát hành | Không bịa ngày phát hành |
| `amount_vnd = -1000` | Trái điều kiện không âm của ví dụ | Có thể là nghiệp vụ điều chỉnh hợp lệ cũ; cần phân loại |
| `status = "PAID"` | Domain chưa biết trạng thái cũ | Xác minh chính sách và mapping legacy |
| `issued_at` dùng offset `+07:00` | Parser canonical UTC từ chối | Có thể cần chuyển đổi chính xác theo contract |
| SQL `BIGINT` rất lớn | Adapter `number` có thể mất precision | Dùng representation phù hợp, không ép kiểu lặng lẽ |

Các lựa chọn có căn cứ:

- **Nếu dữ liệu hợp lệ theo chính sách cũ:** giữ một **legacy mapper** hoặc lập migration được phê duyệt; không tự diễn giải lại quá khứ.
- **Nếu dữ liệu hỏng:** đo số lượng, phân loại nguồn, có bước sửa được kiểm chứng, lưu dấu phục hồi/audit phù hợp.
- **Nếu domain cần hỗ trợ trạng thái bổ sung:** bổ sung model và test theo nghiệp vụ, không gộp mọi giá trị vào `UNKNOWN` nếu xử lý tiếp cần biết trạng thái thật.
- **Nếu ứng dụng đang chạy song song nhiều phiên bản:** lập ma trận tương thích reader/writer trước khi siết constraints.

**Không đưa hết dữ liệu bẩn vào domain bằng cách bỏ mọi validation.** Cách đó có thể che vấn đề dữ liệu và tái tạo nguyên nhân Data Class ban đầu. Nhưng cũng không deploy validation chặt hơn để rồi bất ngờ khiến mọi báo cáo và job cũ lỗi. Refactoring và migration/chỉnh dữ liệu cần **được quản lý thành các thay đổi có thể kiểm chứng**.

## 11. Nếu cần đổi schema, áp dụng expand–migrate–contract

Việc thêm `Invoice.issue()`, đổi tên biến hoặc tạo mapper **không bắt buộc** migration SQL. Chỉ khi thật sự cần một kiểu lưu trữ khác, ví dụ chuyển `issued_at` text sang cột timestamp UTC có độ chính xác và quy ước mới, mới nên thiết kế migration riêng.

~~~mermaid
flowchart TD
  A["Schema hiện tại: issued_at TEXT"] --> B["Expand: thêm issued_at_new nullable"]
  B --> C["Reader/writer tương thích trong giai đoạn chuyển tiếp"]
  C --> D["Backfill + đối soát dữ liệu cũ"]
  D --> E["Chuyển đọc/ghi sau khi consumer đã sẵn sàng"]
  E --> F["Contract: chỉ bỏ cột cũ khi an toàn"]
~~~

### 11.1. Expand — thêm khả năng mới, chưa phá consumer cũ

Một migration minh họa có thể thêm cột, tùy database:

~~~sql
-- Minh họa, không chạy trực tiếp nếu chưa kiểm tra dialect/schema.
ALTER TABLE invoices
  ADD COLUMN issued_at_new TIMESTAMP NULL;
~~~

Lưu ý `TIMESTAMP` giữa các hệ quản trị có thể có hoặc không có timezone, kiểu chuyển đổi có thể làm mất offset/precision. Không chọn type chỉ dựa vào tên `TIMESTAMP`; cần xác nhận cách driver và database thực tế xử lý.

### 11.2. Migrate — backfill chính xác

Backfill phải có quy tắc nguồn:

1. Dữ liệu cũ là UTC canonical hay chứa offset/chuỗi ngày địa phương?
2. Thời điểm null của `DRAFT` cần giữ nguyên null không?
3. Có dữ liệu timezone DST, precision quá cao hoặc string không parse được không?
4. Có thể chạy lại an toàn mà không ghi đè row đã được phiên bản mới cập nhật không?
5. Có thể đối chiếu **số bản ghi, timestamp tương đương, tỷ lệ lỗi và các trường bất biến** không?

Với những row không đủ dữ kiện xác định đúng thời điểm, không tự điền `NOW()`; điều đó làm giả lịch sử phát hành. Cần chính sách xử lý dữ liệu bất thường được người sở hữu xác nhận.

### 11.3. Chạy đồng thời nhiều reader/writer

| Thành phần | Đọc cột cũ | Đọc cột mới | Cách ghi trong giai đoạn chuyển đổi |
| --- | --- | --- | --- |
| Phiên bản cũ | Có | Không | Ghi cột cũ |
| Phiên bản trung gian | Có | Có, với fallback được xác định | Có thể cần ghi cả hai theo quy tắc nhất quán |
| Phiên bản mới | Có khi cần fallback | Có | Chuyển sang cột mới sau khi writer cũ hết |

Nếu dual-write, hai cột phải được cập nhật nhất quán; với cùng database có thể cần **transaction chung**. Nếu có writer cũ chỉ cập nhật cột cũ, reader mới không được mặc nhiên ưu tiên dữ liệu cột mới đã **stale**. Cần cơ chế phân phối, đồng bộ hoặc thứ tự rollout được kiểm chứng.

### 11.4. Contract — xóa cột cũ khi hết phụ thuộc

Chỉ drop cột cũ khi xác nhận:

- Không còn ứng dụng, batch, báo cáo hoặc consumer ngoài dựa vào cột đó.
- Backfill và đối soát hoàn tất, dữ liệu không hợp lệ có cách xử lý minh bạch.
- Kế hoạch rollback không cần schema cũ hoặc đã có lộ trình riêng.
- Monitoring cho thấy reader/writer mới ổn định qua các luồng quan trọng.

Nếu không có yêu cầu thay đổi biểu diễn lưu trữ, **đừng tạo migration chỉ vì entity nay có method và private field**.

## 12. Hướng refactoring theo quyền sở hữu trách nhiệm

Khi gặp Data Class, có nhiều lựa chọn hơn “chuyển hết method vào class”:

| Tình huống được xác nhận | Kỹ thuật có thể phù hợp | Kiểm chứng bắt buộc |
| --- | --- | --- |
| Nhiều nơi trực tiếp sửa cặp `status/issuedAt` | **Encapsulate Field**, đưa thao tác `issue()` vào entity | Trạng thái hợp lệ, exception, thời điểm và caller đang ghi |
| Service tính một bất biến gắn chặt với dữ liệu entity | **Move Method** hoặc Extract Function/Method thích hợp | Quy tắc thực sự do entity sở hữu, không thuộc policy ngoài |
| Một nhóm field tạo khái niệm miền | **Extract Class/Value Object** | Có invariant, đơn vị, vòng đời và giới hạn kiểu rõ |
| Dữ liệu là DTO API hoặc row SQL thuần | **Giữ dạng record + mapper**, không ép entity có hành vi | API/schema contract và dữ liệu cũ |
| Một service làm nhiều hành vi ngoài phạm vi entity | Giữ **application service/domain service** có ranh giới rõ | Không tạo Large Class hoặc dời IO vào entity không phù hợp |
| Public API cần giữ trong lúc model đổi | **Adapter/serializer versioned** | Contract test và caller migration |
| Dữ liệu lịch sử không đạt invariant mới | **Data cleanup/migration** có kiểm chứng, nếu cần | Không đoán hoặc im lặng đổi semantics |

Các kỹ thuật phải giải quyết **nguyên nhân**, không chạy theo hình thức. Một class có nhiều field nhưng dùng làm read model thuần không phải đối tượng cần “chữa” bằng cách gắn method giả tạo. Ngược lại, nếu hành vi cập nhật trạng thái gắn với invariant, để nó ở năm service khác nhau chỉ vì đang dùng DTO thuần có thể làm tăng rủi ro.

### 12.1. Liên hệ với các code smell khác

| Smell | Tác động liên quan Data Class | Cách tách biệt khi chẩn đoán |
| --- | --- | --- |
| **Feature Envy** | Service ngoài liên tục đọc field của một entity để áp cùng quy tắc | Xem rule có thực sự thuộc entity hay policy khác |
| **Duplicate Code** | Nhiều caller lặp kiểm tra trạng thái và cập nhật field | Xác minh cùng một invariant, không phải hai quy tắc trùng ngẫu nhiên |
| **Shotgun Surgery** | Thay chuyển trạng thái phải sửa controller, batch và API handler | Dùng lịch sử thay đổi để xác nhận điểm sửa phân tán |
| **Long Method** | Service có hàm vừa đọc/ghi ORM vừa tính quy tắc và serialize JSON | Tách theo ý định, giữ thứ tự side effect |
| **Large Class** | Đưa tất cả pricing, reporting và notification vào `Invoice` | Tránh tập trung các lý do thay đổi độc lập |
| **Primitive Obsession** | `amount: number`, `status: string` thiếu đơn vị và bất biến | Value object phù hợp, không phá contract API/DB khi đổi kiểu |

Một vùng code có thể chứa nhiều smell, nhưng chúng **không tự chứng minh lẫn nhau**. Phải chỉ ra rủi ro riêng: chỗ nào đang sở hữu dữ liệu, nơi nào lặp quy tắc, và thay đổi nào đang phải lan ra nhiều file.

## 13. Quy trình kiểm chứng từng bước trong dự án thật

Để tránh một refactor Data Class biến thành thay đổi API và migration ngoài ý muốn:

1. **Lập bản đồ đầu vào/đầu ra:** mọi nơi khởi tạo, sửa, serialize, deserialize và lưu object. Ghi API, event, cache, ORM, import/export file nếu có.
2. **Xác minh invariant:** với domain expert và test, xác định các chuyển trạng thái nào hợp lệ; phân biệt bug hiện tại với hành vi đang được hỗ trợ.
3. **Chụp hợp đồng hiện hữu:** fixture JSON V1, hàng database tiêu biểu, error code, kiểu/null/precision, timestamp, enum, version và các consumer đang phụ thuộc.
4. **Thu thập dữ liệu lịch sử:** xem phân bố `status`, null timestamp, giá trị tiền biên, format ngày và legacy records; không tự giả định dữ liệu sạch.
5. **Viết characterization/contract tests:** bảo vệ hành vi quan sát được trước thay đổi, đặc biệt các trường hợp ngoại lệ và từng biên.
6. **Tạo domain model với factory/restore:** chỉ đóng gói bất biến đã xác minh; copy mutable state và đặt tên hành vi theo miền.
7. **Viết mapper tường minh:** API V1 ↔ command/domain; database row ↔ domain; tránh trả entity trực tiếp.
8. **Chuyển một đường xử lý trước:** đưa thao tác ghi về method như `issue()` và xem xét đường event, batch, admin/import còn sửa field trực tiếp không.
9. **Chạy test theo mức ảnh hưởng:** unit, mapper, HTTP contract, persistence integration, migration/consumer test nếu đụng biên công khai.
10. **Đối chiếu và triển khai có quan sát:** so sánh lỗi, dữ liệu ghi, các transition và payload; chỉ đổi schema/version khi có yêu cầu và rollout rõ.
11. **Đánh giá lại thiết kế:** invariant có được bảo vệ tốt hơn không? Số nơi sửa có giảm không? Mapping có làm phát sinh coupling hoặc DTO phức tạp vô ích không?

Nếu refactor có thể ảnh hưởng khách hàng, hãy xác định **cách rollback** và những dấu hiệu cho thấy cần rollback trước khi rollout. Nếu domain mới từ chối dữ liệu lịch sử, không chờ production phát hiện mới tìm cách chuyển đổi.

## 14. Bài luyện phân tích tác động sau thay đổi

Với mỗi tình huống, hãy chỉ ra **biên bị ảnh hưởng**, **điều cần xác minh** và **test/biện pháp phù hợp**.

### Tình huống A — Getter thay field public

`InvoiceData` từng có `public status`; refactor đổi thành `private _status` và `get status()`. Frontend trước đây nhận JSON từ `JSON.stringify(invoice)`.

**Gợi ý:** Có nguy cơ **serialization contract** thay đổi vì enumerable properties không giống nhau. Không trông chờ getter được JSON.stringify theo tên field công khai. Đưa response qua `toInvoiceResponseV1()`, test shape V1 và kiểm tra nơi nào còn serialize domain object trực tiếp.

### Tình huống B — ORM không đọc được bản ghi cũ

`Invoice.restore()` yêu cầu `ISSUED` phải có timestamp, nhưng 3% bản ghi lịch sử có `issued_at = NULL`.

**Gợi ý:** Đây là rủi ro **legacy persistence và invariant**. Phải xem vì sao có dữ liệu này; không tự điền `NOW()`. Lập kế hoạch migration/cách ly hoặc hỗ trợ legacy state được phê duyệt, với test và đối soát. Việc siết bất biến có thể là yêu cầu mới, không chỉ refactor.

### Tình huống C — Đổi representation của tiền

Team chuyển `amount_vnd: number` thành `MoneyVnd` trong domain, rồi đổi luôn response V1 thành `{ amount: { value: 250000 } }`.

**Gợi ý:** Đây là **breaking API change** nếu client V1 cần `amount_vnd`. Giữ mapper V1 xuất number nguyên VND, hoặc thiết kế API V2 và migration. Test name/type/unit trên payload; đừng trả domain value object trực tiếp.

### Tình huống D — ORM không nhận thay đổi state

Domain method `issue()` cập nhật private fields nhưng ORM chỉ theo dõi các property public/decorated. Một test unit xanh, nhưng database vẫn lưu `DRAFT`.

**Gợi ý:** Cần **integration test ORM/driver** với flush, reload bằng session mới, transaction và dirty tracking. Có thể dùng persistence row riêng hoặc cấu hình mapper phù hợp; không mở public setter bỏ qua invariant chỉ để ORM chạy lại.

### Tình huống E — Hai service thay đổi trạng thái không giống nhau

`BillingService` và `ImportService` đều cập nhật hóa đơn. Một bên cấm `DRAFT → ISSUED` nếu thiếu dòng; bên kia không kiểm tra. Team muốn gộp hết vào `Invoice.issue()`.

**Gợi ý:** Trước hết phải hỏi **quy tắc phát hành thực** có yêu cầu ít nhất một dòng hay không, import có trường hợp ngoại lệ hợp lệ không, và dữ liệu cũ đã được tạo ra thế nào. Không chọn bừa một implementation rồi gọi là refactoring. Nếu cùng một invariant, thêm test và đưa đúng quy tắc về entity; nếu khác use case, cân nhắc policy/transition riêng với hợp đồng rõ.

### Tình huống F — `null` biến mất trong JSON

API V1 luôn xuất `"issued_at": null` cho hóa đơn nháp. Domain mới dùng `undefined` để đại diện trạng thái chưa phát hành và trả thẳng qua JSON.

**Gợi ý:** `undefined` có thể làm property bị bỏ đi khi stringify object; khác `null`. Serializer V1 phải xuất field theo contract, kèm test cho hóa đơn nháp và đã phát hành.

### Tình huống G — DTO đọc dữ liệu báo cáo thuần

`RevenueReportRow` gồm `day` và `totalVnd`, chỉ dùng để trả bảng thống kê, không có hành vi chỉnh sửa hoặc invariant chuyển trạng thái.

**Gợi ý:** Chưa đủ bằng chứng Data Class cần sửa. Đây có thể là **read model/DTO hợp lý**. Đừng thêm method giả tạo hoặc gộp báo cáo vào entity hóa đơn. Kiểm chứng định dạng báo cáo và vị trí tính doanh thu.

### Tình huống H — Timestamp có offset và precision lịch sử

Database lưu `2026-12-08T10:20:00+07:00` và một số bản ghi có microseconds. Mapper mới dùng `Date` rồi `toISOString()`.

**Gợi ý:** Cần đánh giá có được **chuẩn hóa sang UTC milliseconds** hay không. `Date` có thể mất precision và đổi biểu diễn offset; nếu hợp đồng chỉ cần cùng instant ở độ chính xác milliseconds, thay đổi có thể hợp lệ sau khi kiểm chứng. Nếu phải giữ raw offset/precision, cần representation khác hoặc giữ bản gốc; viết round-trip test trên dữ liệu thực.

## 15. Checklist cuối bài

- [ ] Đã xác định Data Class thực sự **thiếu nơi sở hữu bất biến**, hay chỉ là DTO/read model/row hợp lệ?
- [ ] Mọi chuyển trạng thái/validation được chuyển vào domain có **đặc tả hoặc test chứng minh**?
- [ ] Đã phân biệt **domain snapshot, API DTO và persistence row** với lý do thay đổi riêng?
- [ ] Có mapper tường minh giữ **tên field, kiểu JSON, đơn vị, enum và format timestamp** của API hiện hành?
- [ ] Đã phân biệt **`null`, thiếu field và `undefined`** theo contract?
- [ ] Đã kiểm tra **`number`/SQL BIGINT/DECIMAL**, precision, overflow và giá trị tiền không hợp lệ?
- [ ] Đã xem xét dữ liệu lịch sử: enum cũ, field thiếu, timestamp legacy, trạng thái vi phạm invariant?
- [ ] ORM/driver có tạo, đọc, flush và reload domain state đúng với **constructor, mapping và change tracking** mới?
- [ ] Unit test, persistence round-trip, HTTP contract và integration test phù hợp đã bảo vệ hành vi?
- [ ] Nếu đổi schema, đã có **expand–migrate–contract**, ma trận writer/reader và đối soát dữ liệu?
- [ ] Nếu đổi API, có **versioning, consumer migration và kế hoạch tương thích** thay vì đổi ngầm V1?
- [ ] Việc chuyển method có giảm **Feature Envy/Duplicate Code/Shotgun Surgery** mà không tạo **Large Class** mới?
- [ ] Có giữ nguyên **thứ tự IO, lỗi, transaction, quyền truy cập và side effect** khi thay đường gọi?
- [ ] Đã xác minh kết quả bằng **hợp đồng quan sát được**, không chỉ thấy class mới có nhiều method hơn?

**Điều cần nhớ:** Refactoring Data Class có giá trị khi nó đưa **hành vi và bất biến về đúng nơi sở hữu dữ liệu**, giúp ngăn trạng thái không hợp lệ và giảm logic phân tán. Nhưng DTO, row SQL và JSON API có thể cần giữ cấu trúc dữ liệu thuần vì chúng phục vụ **hợp đồng trao đổi và lưu trữ**. Hãy thay thiết kế miền một cách độc lập với các hợp đồng bên ngoài, dùng mapper và test để kiểm chứng, chỉ migration/versioning khi thật sự cần đổi dữ liệu công khai. Một refactor tốt không chỉ làm domain object giàu ý nghĩa hơn, mà còn giữ **consumer và dữ liệu lịch sử hoạt động đúng như đã cam kết**.
