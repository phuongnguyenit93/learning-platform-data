# Phân chia lớp chứa đồng thời nghiệp vụ, lưu trữ và trình bày

Một class có thể bắt đầu rất gọn: nhận request tạo hóa đơn, tính tổng tiền, lưu database rồi trả kết quả. Sau vài lần bổ sung, cùng class đó kiểm tra quyền, áp dụng thuế, đọc ORM entity, cập nhật transaction, dựng HTML/PDF, gửi email và tạo HTTP response. Mỗi phần đều có lý do tồn tại, nhưng chúng thay đổi vì những nguyên nhân khác nhau. Khi quy tắc thuế đổi, class phải được sửa; khi schema đổi, class cũng phải sửa; khi giao diện đổi, class lại phải sửa.

Đó là dấu hiệu class đang gánh nhiều trách nhiệm. Rủi ro không chỉ là số dòng code. Một thay đổi ở presentation có thể vô tình làm lệch nghiệp vụ; một thay đổi ORM có thể buộc sửa test tính tiền; một lỗi gửi email có thể khiến transaction hóa đơn bị rollback. Người đọc khó biết quy tắc nào là nguồn có thẩm quyền và test phải dựng cả database lẫn HTTP chỉ để xác minh một phép tính.

Cách xử lý là phân chia theo **lý do thay đổi và quyền sở hữu contract**. Domain giữ quy tắc nghiệp vụ và invariant. Application điều phối một use case. Persistence adapter chịu trách nhiệm chuyển đổi dữ liệu và thực hiện truy vấn/ghi. Presentation nhận request, chuyển thành input phù hợp và định dạng output cho người tiêu dùng. Các lớp phối hợp qua contract rõ ràng, với dependency đi theo hướng giúp nghiệp vụ không phụ thuộc framework hoặc hạ tầng.

Bài học thuộc chương **Tình huống và thực hành** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp. Bài này tập trung vào tình huống **phân chia lớp chứa đồng thời nghiệp vụ, lưu trữ và trình bày**, và cách kiểm chứng rằng việc tách trách nhiệm thực sự làm hệ thống dễ thay đổi hơn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện class đang trộn business rules, persistence và presentation.
- Phân biệt domain logic, application orchestration, data access và presentation mapping.
- Xác định trách nhiệm dựa trên lý do thay đổi, invariant và contract, không chỉ số method.
- Thiết kế domain model/policy không phụ thuộc ORM, HTTP hoặc template engine.
- Tạo repository port và adapter persistence với mapping tường minh.
- Tách request/response DTO khỏi domain entity và persistence model.
- Giữ transaction boundary và thứ tự side effect đúng khi di chuyển code.
- Chọn giữa entity method, domain policy, application service và presenter.
- Lập kế hoạch refactoring từng lát với characterization tests và caller migration.
- Kiểm tra behavior bằng unit, component, contract, integration và end-to-end tests.
- Tránh tạo thêm lớp chuyển tiếp vô nghĩa, God Service hoặc abstraction không có owner.
- Đánh giá kết quả qua change coupling, test isolation, defect và thời gian thay đổi.

## 2. Tình huống: InvoiceManager làm mọi việc

Giả sử một hệ thống bán hàng có class sau:

~~~typescript
type CreateInvoiceRequest = {
  orderId: string;
  includeTax: boolean;
};

class InvoiceManager {
  constructor(
    private readonly db: any,
    private readonly http: any
  ) {}

  async create(request: CreateInvoiceRequest): Promise<any> {
    const order = await this.db.order.findUnique({
      where: { id: request.orderId },
      include: { customer: true, items: true }
    });

    if (!order) {
      return {
        statusCode: 404,
        body: { error: "ORDER_NOT_FOUND" }
      };
    }

    if (order.status !== "PAID") {
      return {
        statusCode: 409,
        body: { error: "ORDER_NOT_PAID" }
      };
    }

    let subtotal = 0;

    for (const item of order.items) {
      if (item.quantity <= 0 || item.unitPrice < 0) {
        throw new Error("Invalid invoice line");
      }

      subtotal += item.quantity * item.unitPrice;
    }

    const tax = request.includeTax
      ? Math.round(subtotal * order.taxRate)
      : 0;

    const total = subtotal + tax;

    const invoice = await this.db.$transaction(async (tx: any) => {
      const created = await tx.invoice.create({
        data: {
          orderId: order.id,
          customerName: order.customer.name,
          subtotal,
          tax,
          total,
          status: "ISSUED"
        }
      });

      await tx.order.update({
        where: { id: order.id },
        data: { invoiceId: created.id }
      });

      return created;
    });

    const html =
      "<html><body><h1>Invoice " + invoice.id + "</h1>" +
      "<p>" + order.customer.name + "</p>" +
      "<p>Total: " + total + "</p></body></html>";

    await this.http.post("/email/send", {
      to: order.customer.email,
      subject: "Your invoice",
      html
    });

    return {
      statusCode: 201,
      body: {
        invoiceId: invoice.id,
        subtotal,
        tax,
        total,
        html
      }
    };
  }
}
~~~

Ví dụ rút gọn nhưng cho thấy một method đang làm ít nhất sáu việc:

1. Đọc dữ liệu order và customer bằng ORM.
2. Quyết định order có đủ điều kiện phát hành hóa đơn.
3. Kiểm tra và tính tiền.
4. Ghi invoice và cập nhật order trong transaction.
5. Dựng HTML.
6. Gọi HTTP gửi email và tạo response.

Field includeTax trong request cũng là một quyết định đáng nghi: client không nên tự chọn bỏ nghĩa vụ thuế nếu đó là quy tắc do jurisdiction/order policy quyết định. Ví dụ cố ý giữ chi tiết này để minh họa việc transport input có thể lấn vào business rule; khi refactor, tax policy phải đến từ nguồn nghiệp vụ đáng tin cậy.

### 2.1. Các dấu hiệu cần điều tra

- **Large Class:** nếu InvoiceManager còn chứa preview, cancel, refund, export và retry, class có nhiều lý do thay đổi.
- **Long Method:** create() trộn truy vấn, validation, calculation, persistence và presentation.
- **Feature Envy:** calculation đọc nhiều field từ ORM order/item/customer nhưng không sở hữu model hoặc policy thích hợp.
- **Duplicate Code:** phép tính thuế/tổng tiền có thể bị copy trong checkout, invoice PDF và báo cáo.
- **Shotgun Surgery:** thay đổi quy tắc thuế hoặc tên field customer buộc sửa nhiều consumer.

Đừng kết luận chỉ từ đoạn code. Cần đọc caller, test, schema mapping và các luồng tạo invoice khác. Có thể có một số logic là yêu cầu riêng của workflow; không nên gom chúng chỉ vì cùng nằm trong một class.

### 2.2. Các trục thay đổi khác nhau

| Phần đang trộn | Thường thay đổi vì |
| --- | --- |
| Điều kiện order được phát hành | Quy tắc nghiệp vụ và lifecycle |
| Cách tính subtotal/tax/total | Chính sách giá, thuế, rounding |
| Query ORM và mapping row | Schema, database, persistence strategy |
| Transaction và concurrency | Tính nhất quán dữ liệu |
| HTML/PDF/email template | Thương hiệu, ngôn ngữ, layout |
| HTTP status và response JSON | API contract, client compatibility |
| Retry email/provider | Vận hành và tích hợp ngoài |

Nếu cùng một class đổi vì tất cả các lý do này, đó là bằng chứng mạnh cho việc phân chia trách nhiệm.

## 3. Phân biệt bốn vai trò

Không phải dự án nào cũng cần đúng bốn class hay đúng bốn package. Bốn vai trò dưới đây là cách suy nghĩ về ownership.

| Vai trò | Trách nhiệm chính | Không nên sở hữu |
| --- | --- | --- |
| **Domain** | Quy tắc nghiệp vụ, invariant, phép tính và transition | HTTP request, SQL syntax, ORM entity, HTML |
| **Application** | Điều phối use case, authorization orchestration, transaction flow, gọi port | Chi tiết query, template markup, quy tắc domain bị copy |
| **Persistence** | Đọc/ghi dữ liệu, mapping, transaction implementation, concurrency control | Quyết định nghiệp vụ tùy tiện |
| **Presentation** | Parse request, validate transport shape, map response, HTML/PDF/view | Nguồn sự thật của business rules |

### 3.1. Domain: điều gì phải đúng?

Domain trả lời các câu hỏi như:

- Một order ở trạng thái nào mới có thể phát hành invoice?
- Một invoice line có quantity và unit price hợp lệ không?
- Tổng tiền được tính và làm tròn theo quy tắc nào?
- Invoice đã phát hành có được sửa line không?
- Currency có phải giống nhau trên tất cả line không?

Các quy tắc này phải đúng dù dữ liệu đến từ HTTP, batch job, message consumer hay CLI.

### 3.2. Application: use case diễn ra theo thứ tự nào?

Application orchestration trả lời:

- Load order/invoice nào?
- Kiểm tra quyền ở đâu?
- Gọi domain behavior nào?
- Lưu kết quả trong transaction nào?
- Ghi event/outbox ra sao?
- Trả result nào cho controller hoặc consumer?

Application service điều phối, nhưng không nên tự viết lại phép tính thuế trong mỗi use case.

### 3.3. Persistence: dữ liệu được lưu và khôi phục thế nào?

Persistence adapter biết database driver, ORM, table, index, transaction và mapping. Nó chuyển đổi giữa domain model và database representation.

Repository port nên diễn tả nhu cầu của use case, ví dụ load order đủ dữ liệu để phát hành invoice hoặc lưu invoice cùng expected version. Port không nên phơi tên table hoặc chuỗi SQL cho domain.

### 3.4. Presentation: dữ liệu được nhận và hiển thị thế nào?

Presentation xử lý HTTP status, JSON shape, localization, HTML, PDF layout hoặc view model. Nó chuyển transport input thành command/query input và chuyển result thành response phù hợp.

Một response DTO có thể chứa subtotal, tax và total, nhưng không nên là nơi tính các con số đó.

## 4. Dependency direction và kiến trúc mục tiêu

Một cấu trúc thường hữu ích:

~~~mermaid
flowchart TD
    HTTP[HTTP Controller] --> APP[Application Use Case]
    APP --> DOMAIN[Domain Model / Policy]
    APP --> REPO[Repository Port]
    APP --> OUTBOX[Outbox Port]
    REPO --> SQL[SQL / ORM Adapter]
    OUTBOX --> DB[Outbox Persistence Adapter]
    HTTP --> RESP[Response Mapper]
    DOC[Document Worker] --> APP2[Document Use Case]
    APP2 --> DOMAIN
    APP2 --> RENDER[Document Renderer Port]
    RENDER --> PDF[PDF / HTML Adapter]
~~~

Application và domain định nghĩa hoặc sử dụng contract ở phía trong; adapter bên ngoài triển khai contract. Domain không import controller, ORM hoặc template engine.

### 4.1. Dependency inversion

Thay vì domain gọi database cụ thể, application nhận một repository port. Composition root tạo adapter thật và inject vào use case.

Điều này giúp:

- Unit test domain mà không cần database.
- Test use case với fake repository.
- Thay ORM mà không đổi domain behavior.
- Kiểm soát transaction tại boundary persistence/application.
- Tránh presentation phụ thuộc internal ORM model.

### 4.2. Không biến sơ đồ thành quy tắc package cứng

Một hệ thống nhỏ có thể dùng vài module và function thay vì nhiều class. Một ứng dụng serverless có thể tổ chức file khác. Điều quan trọng là **dependency và ownership**, không phải tên folder hay số tầng.

## 5. Thiết kế domain model cho invoice

Bắt đầu với các khái niệm nghiệp vụ cần bảo vệ. Ví dụ:

~~~typescript
type Currency = "VND" | "USD";

type Money = Readonly<{
  amountMinor: number;
  currency: Currency;
}>;

type InvoiceLine = Readonly<{
  description: string;
  quantity: number;
  unitPrice: Money;
}>;

type InvoiceTotals = Readonly<{
  subtotal: Money;
  tax: Money;
  total: Money;
}>;

type TaxPolicy = Readonly<{
  rateBasisPoints: number;
}>;
~~~

Dùng số nguyên đơn vị nhỏ nhất để tránh sai số floating point trong phép tính tiền. Với VND, đơn vị minor trong ví dụ cần được quy định rõ theo cách lưu trữ của hệ thống; không giả định mọi currency có cùng số chữ số thập phân.

### 5.1. Tách phép tính thuần

~~~typescript
function calculateInvoiceTotals(
  lines: readonly InvoiceLine[],
  taxPolicy: TaxPolicy
): InvoiceTotals {
  if (lines.length === 0) {
    throw new Error("Invoice requires at least one line");
  }

  const currency = lines[0].unitPrice.currency;

  if (
    !Number.isInteger(taxPolicy.rateBasisPoints) ||
    taxPolicy.rateBasisPoints < 0
  ) {
    throw new Error("Invalid tax rate");
  }

  let subtotalMinor = 0;

  for (const line of lines) {
    if (!Number.isInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("Quantity must be a positive integer");
    }

    if (
      line.unitPrice.currency !== currency ||
      !Number.isInteger(line.unitPrice.amountMinor) ||
      line.unitPrice.amountMinor < 0
    ) {
      throw new Error("Invalid line price or currency");
    }

    subtotalMinor += line.quantity * line.unitPrice.amountMinor;
  }

  const taxMinor = Math.round(
    subtotalMinor * taxPolicy.rateBasisPoints / 10_000
  );

  return {
    subtotal: {
      amountMinor: subtotalMinor,
      currency
    },
    tax: {
      amountMinor: taxMinor,
      currency
    },
    total: {
      amountMinor: subtotalMinor + taxMinor,
      currency
    }
  };
}
~~~

Đây là một ví dụ policy đơn giản, không phải quy tắc thuế hoàn chỉnh. Hệ thống thực tế có thể cần tax category, jurisdiction, exemption, inclusive tax, compound tax, rounding theo line hoặc tổng hóa đơn, effective date và currency precision. Những semantics đó phải được xác nhận với owner nghiệp vụ.

### 5.2. Vì sao phép tính thuộc domain?

Phép tính không cần database, HTTP hoặc HTML. Nó chỉ cần dữ liệu nghiệp vụ và policy. Cùng một function có thể được dùng bởi checkout, invoice và preview nếu semantics thật sự giống nhau.

Nếu invoice có quy tắc khác checkout, đừng ép dùng chung một function. Tạo policy riêng có tên và contract rõ.

### 5.3. Entity hay domain policy?

Đặt behavior vào entity khi nó bảo vệ invariant của chính entity. Dùng domain policy/service khi quy tắc cần phối hợp nhiều aggregate hoặc phụ thuộc một policy độc lập. Đừng tạo class chỉ để bọc một phép tính thuần không có state hay contract riêng.

## 6. Invoice aggregate bảo vệ lifecycle

Ví dụ model tối giản:

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED";

type InvoiceSnapshot = Readonly<{
  id: string;
  orderId: string;
  lines: readonly InvoiceLine[];
  status: InvoiceStatus;
  totals: InvoiceTotals | null;
  issuedAt: number | null;
  version: number;
}>;

class Invoice {
  private constructor(private current: InvoiceSnapshot) {}

  static draft(input: {
    id: string;
    orderId: string;
    lines: readonly InvoiceLine[];
    version: number;
  }): Invoice {
    if (input.lines.length === 0) {
      throw new Error("Invoice requires lines");
    }

    return new Invoice({
      id: input.id,
      orderId: input.orderId,
      lines: input.lines,
      status: "DRAFT",
      totals: null,
      issuedAt: null,
      version: input.version
    });
  }

  issue(
    taxPolicy: TaxPolicy,
    issuedAt: number
  ): void {
    if (this.current.status !== "DRAFT") {
      throw new Error("Only a draft invoice can be issued");
    }

    const totals = calculateInvoiceTotals(
      this.current.lines,
      taxPolicy
    );

    this.current = {
      ...this.current,
      status: "ISSUED",
      totals,
      issuedAt
    };
  }

  snapshot(): InvoiceSnapshot {
    return this.current;
  }
}
~~~

Entity giữ invariant lifecycle: chỉ DRAFT mới được issue; totals và issuedAt được thiết lập khi chuyển trạng thái. Nó không gọi SQL, tạo HTTP response hay render PDF.

### 6.1. Không để public setter phá invariant

Một class có setStatus("ISSUED") công khai cho phép caller bỏ qua calculation và validation. Method issue() diễn tả hành động nghiệp vụ, thực hiện kiểm tra và cập nhật state theo một contract.

### 6.2. Snapshot không nhất thiết là persistence schema

InvoiceSnapshot là cấu trúc domain để đọc/ghi state trong ví dụ. Adapter vẫn có thể map nó sang table, JSON column hoặc ORM record. Không buộc domain model phải mang annotation hoặc base class của ORM.

## 7. Application use case điều phối phát hành invoice

Định nghĩa các port cần thiết:

~~~typescript
interface OrderReader {
  findOrderForInvoice(orderId: string): Promise<{
    id: string;
    status: "PAID" | "DRAFT" | "CANCELLED";
    lines: readonly InvoiceLine[];
    taxPolicy: TaxPolicy;
  } | null>;
}

interface InvoiceRepository {
  insertIssued(invoice: InvoiceSnapshot): Promise<void>;
}

interface InvoiceIdGenerator {
  nextId(): string;
}

interface Clock {
  nowEpochMs(): number;
}

interface Outbox {
  add(event: {
    type: "InvoiceIssued";
    invoiceId: string;
    orderId: string;
  }): Promise<void>;
}

interface InvoiceAuthorization {
  canIssue(actorId: string, orderId: string): Promise<boolean>;
}

interface IssueInvoiceTransaction {
  orders: OrderReader;
  invoices: InvoiceRepository;
  outbox: Outbox;
}

interface UnitOfWork {
  run<T>(
    work: (tx: IssueInvoiceTransaction) => Promise<T>
  ): Promise<T>;
}
~~~

Use case:

~~~typescript
type IssueInvoiceCommand = Readonly<{
  orderId: string;
  actorId: string;
}>;

type IssueInvoiceResult =
  | Readonly<{
      ok: true;
      invoiceId: string;
      totals: InvoiceTotals;
    }>
  | Readonly<{
      ok: false;
      reason: "FORBIDDEN" | "ORDER_NOT_FOUND" | "ORDER_NOT_PAID";
    }>;

class IssueInvoiceUseCase {
  constructor(
    private readonly unitOfWork: UnitOfWork,
    private readonly authorization: InvoiceAuthorization,
    private readonly ids: InvoiceIdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(
    command: IssueInvoiceCommand
  ): Promise<IssueInvoiceResult> {
    const allowed = await this.authorization.canIssue(
      command.actorId,
      command.orderId
    );

    if (!allowed) {
      return { ok: false, reason: "FORBIDDEN" };
    }

    return this.unitOfWork.run(async tx => {
      const order = await tx.orders.findOrderForInvoice(
        command.orderId
      );

      if (!order) {
        return { ok: false, reason: "ORDER_NOT_FOUND" };
      }

      if (order.status !== "PAID") {
        return { ok: false, reason: "ORDER_NOT_PAID" };
      }

      const invoice = Invoice.draft({
        id: this.ids.nextId(),
        orderId: order.id,
        lines: order.lines,
        version: 0
      });

      invoice.issue(
        order.taxPolicy,
        this.clock.nowEpochMs()
      );

      const snapshot = invoice.snapshot();

      if (!snapshot.totals) {
        throw new Error("Issued invoice must have totals");
      }

      await tx.invoices.insertIssued(snapshot);
      await tx.outbox.add({
        type: "InvoiceIssued",
        invoiceId: snapshot.id,
        orderId: snapshot.orderId
      });

      return {
        ok: true,
        invoiceId: snapshot.id,
        totals: snapshot.totals
      };
    });
  }
}
~~~

UnitOfWork mở transaction, tạo các adapter gắn với transaction đó và commit khi callback hoàn tất; nếu callback ném lỗi, nó rollback. Trong ví dụ, order được đọc, invoice được lưu và outbox event được ghi trong cùng transaction. Không gọi email, HTTP hoặc renderer trong transaction này.

### 7.1. Application service không phải nơi chứa mọi quy tắc

Use case có thể kiểm tra actor được phép thực hiện thông qua authorization policy, load dữ liệu, gọi invoice.issue(), lưu và phát event. Không nên chép lại tax calculation hoặc state transition ở đây.

### 7.2. Không tin actorId từ request body

Actor identity phải đến từ authenticated principal/security context đáng tin cậy. Command có actorId chỉ minh họa application context; controller không được cho client tùy ý chọn actor.

### 7.3. Transaction boundary cần được thể hiện

UnitOfWork là contract application dùng để gom các thao tác cần atomicity. Interface đã được đưa vào ví dụ use case ở trên; implementation thuộc persistence adapter:

~~~typescript
class OrmUnitOfWork implements UnitOfWork {
  constructor(private readonly orm: OrmClient) {}

  run<T>(
    work: (tx: IssueInvoiceTransaction) => Promise<T>
  ): Promise<T> {
    return this.orm.transaction(async (session: OrmSession) => {
      const tx: IssueInvoiceTransaction = {
        orders: new OrmOrderReader(session),
        invoices: new OrmInvoiceRepository(session),
        outbox: new OrmOutbox(session)
      };

      return work(tx);
    });
  }
}
~~~

Tên method transaction/session tùy ORM. Điểm quan trọng là các adapter trong callback dùng cùng session/transaction. Không giữ transaction mở trong khi gọi network hoặc render PDF.

## 8. Persistence adapter và mapping

Repository implementation biết ORM/database:

~~~typescript
class OrmInvoiceRepository implements InvoiceRepository {
  constructor(private readonly orm: OrmClient) {}

  async insertIssued(invoice: InvoiceSnapshot): Promise<void> {
    await this.orm.invoice.create({
      data: {
        id: invoice.id,
        orderId: invoice.orderId,
        linesJson: JSON.stringify(invoice.lines),
        status: invoice.status,
        totalsJson: JSON.stringify(invoice.totals),
        issuedAt: invoice.issuedAt,
        version: invoice.version
      }
    });
  }
}
~~~

Đây là thao tác insert cho invoice mới; unique constraint phù hợp (ví dụ một invoice chính thức cho mỗi order) giúp chống tạo trùng. Nếu use case cập nhật một invoice đã tồn tại, hãy dùng một method update riêng với expected version/optimistic locking và test conflict. Không dùng một method mơ hồ cho cả insert lẫn update nếu hai hành vi có contract khác nhau.

### 8.1. Mapping tường minh

Persistence record có thể khác domain snapshot:

~~~typescript
type InvoiceRow = {
  invoice_id: string;
  order_id: string;
  status_code: string;
  subtotal_minor: number | null;
  tax_minor: number | null;
  total_minor: number | null;
  currency_code: string | null;
  issued_at_ms: number | null;
  version_no: number;
};
~~~

Adapter chịu trách nhiệm:

- Chuyển snake_case sang domain fields.
- Decode status code và schema version.
- Parse totals/currency.
- Phát hiện record không hợp lệ.
- Xử lý record cũ và migration.
- Thực hiện transaction, locking và query.

Đừng để controller biết tên cột hoặc domain entity mang trực tiếp ORM record.

### 8.2. Repository không nên trở thành God Repository

Không tạo một InvoiceRepository có hàng trăm method phục vụ mọi màn hình và báo cáo. Contract nên phục vụ use case hoặc nhóm query có ownership rõ. Reporting query có thể cần read model riêng thay vì ép vào aggregate repository.

## 9. Presentation: controller và response mapper

Controller nhận transport request, lấy identity từ security context, gọi use case và map result thành HTTP response.

~~~typescript
type HttpRequest = {
  params: { orderId: string };
  principal: { userId: string };
};

type HttpResponse = {
  status: number;
  body: unknown;
};

class IssueInvoiceController {
  constructor(
    private readonly useCase: IssueInvoiceUseCase
  ) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const result = await this.useCase.execute({
      orderId: request.params.orderId,
      actorId: request.principal.userId
    });

    if (!result.ok) {
      if (result.reason === "FORBIDDEN") {
        return {
          status: 403,
          body: { error: "FORBIDDEN" }
        };
      }

      if (result.reason === "ORDER_NOT_FOUND") {
        return {
          status: 404,
          body: { error: "ORDER_NOT_FOUND" }
        };
      }

      return {
        status: 409,
        body: { error: "ORDER_NOT_PAID" }
      };
    }

    return {
      status: 201,
      body: {
        invoiceId: result.invoiceId,
        totals: {
          subtotal: result.totals.subtotal.amountMinor,
          tax: result.totals.tax.amountMinor,
          total: result.totals.total.amountMinor,
          currency: result.totals.total.currency
        }
      }
    };
  }
}
~~~

Controller không tính lại total, không truy vấn ORM và không dựng PDF. Nó chuyển request thành command và result thành HTTP response.

### 9.1. Request validation khác domain validation

Controller/decoder kiểm tra route parameter, JSON shape và kiểu dữ liệu. Domain vẫn kiểm tra invariant như quantity dương, currency nhất quán và invoice chỉ issue từ DRAFT. Không được chỉ dựa vào frontend validation.

### 9.2. Response DTO không phải domain entity

DTO có thể đổi theo version API hoặc client needs. Không trả thẳng ORM object hoặc domain aggregate vì điều đó làm internal fields trở thành public contract và tạo coupling ngược.

## 10. Presentation cho PDF/HTML và email

Tài liệu PDF/HTML là một representation của invoice. Renderer nhận một document view model đã được chuẩn bị:

~~~typescript
type InvoiceDocumentView = Readonly<{
  invoiceNumber: string;
  customerDisplayName: string;
  lines: readonly {
    description: string;
    quantityText: string;
    lineTotalText: string;
  }[];
  subtotalText: string;
  taxText: string;
  totalText: string;
  currency: string;
}>;

interface InvoiceDocumentRenderer {
  render(
    view: InvoiceDocumentView
  ): Promise<Uint8Array>;
}
~~~

Một mapper chuyển domain result thành view model; renderer dùng template/PDF library để tạo bytes. Các chi tiết locale, định dạng tiền, font và layout thuộc presentation policy. Quy tắc tính tiền vẫn thuộc domain.

### 10.1. Không để template tính nghiệp vụ

Template có thể hiển thị total đã tính, nhưng không tự tính lại tax hoặc discount. Nếu template có logic tiền, PDF và JSON response có thể hiển thị hai kết quả khác nhau.

### 10.2. Không để domain biết HTML

Domain không nên có method generateHtml() hoặc import React/PDF library. Khi thay thương hiệu hoặc format, domain behavior không cần đổi.

### 10.3. Email là side effect, không phải presentation mapping đơn thuần

Email có thể được tạo bởi notification adapter hoặc worker. Cần xác định retry, deduplication, recipient privacy và failure semantics. Đừng gửi email trong transaction database đang giữ lock.

## 11. Xử lý side effect và transaction đúng thứ tự

Trong ví dụ ban đầu, database transaction commit xong rồi mới gửi email. Điều đó tránh giữ transaction trong khi network call chạy, nhưng nếu email thất bại thì invoice đã được issue.

Không nên giải quyết bằng cách gửi email trước khi commit; khi database rollback, email có thể thông báo một invoice chưa tồn tại.

Một pattern thường dùng là transactional outbox:

1. Trong một transaction, lưu invoice và outbox event.
2. Commit transaction.
3. Worker đọc outbox event chưa xử lý.
4. Render tài liệu hoặc gửi notification.
5. Ghi trạng thái xử lý/attempt.
6. Retry theo idempotency key khi lỗi tạm thời.

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant U as IssueInvoiceUseCase
    participant D as Domain Invoice
    participant DB as Database + Outbox
    participant W as Worker
    participant P as PDF/Email Adapter
    C->>U: IssueInvoice command
    U->>DB: Load paid order
    DB-->>U: Order data
    U->>D: issue(policy, time)
    D-->>U: Issued invoice state
    U->>DB: Save invoice + outbox in one transaction
    DB-->>U: Commit
    U-->>C: Issued result
    W->>DB: Read pending event
    DB-->>W: InvoiceIssued
    W->>P: Render/send
    P-->>W: Success or retryable failure
    W->>DB: Mark event processed
~~~

Sơ đồ minh họa một workflow có worker. Hệ thống đơn giản có thể dùng cơ chế khác, nhưng cần quyết định rõ behavior khi lưu thành công mà email/render thất bại.

### 11.1. Outbox không bảo đảm gửi đúng một lần

Worker có thể gửi thành công nhưng crash trước khi đánh dấu event processed. Event sẽ được đọc lại. Consumer cần idempotency/deduplication hoặc operation an toàn khi lặp.

### 11.2. Tách document generation khỏi issue nếu phù hợp

Nếu PDF nặng hoặc phụ thuộc renderer, worker riêng có thể tạo document sau khi invoice được issue. Nếu API cần trả PDF đồng bộ, use case có thể gọi renderer qua port sau khi commit và có trạng thái retry rõ. Chọn theo SLA và semantics người dùng.

## 12. Tránh chuyển business rules sang controller hoặc repository

Một refactor sai có thể chỉ chuyển code từ class cũ sang class khác:

- Controller tính tax vì nó nhận request includeTax.
- Repository quyết định order có được issue dựa trên status string.
- Template tính tổng tiền để hiển thị.
- ORM hook tự đổi invoice status khi lưu.
- Generic manager lại điều phối tất cả.

Đó không phải phân chia trách nhiệm tốt.

### 12.1. Controller không sở hữu invariant

Controller biết transport contract, nhưng các use case khác như batch job cũng phải tuân theo domain rule. Nếu chỉ controller kiểm tra order status, batch job có thể bỏ qua.

### 12.2. Repository không sở hữu policy nghiệp vụ

Repository có thể thực hiện query và atomic conditional update. Nó không nên tự thay đổi chính sách domain ngoài contract.

### 12.3. ORM hook có thể che side effect

Lifecycle hooks tiện lợi nhưng có thể khiến việc lưu invoice bất ngờ gửi email, tính tiền hoặc cập nhật order. Dùng hook cho mapping/technical behavior có contract rõ; tránh giấu use case nghiệp vụ trong callback tự động.

## 13. Kiểm thử sau khi phân chia lớp

Mỗi tầng cần bằng chứng phù hợp.

| Tầng | Test chính | Điều cần xác minh |
| --- | --- | --- |
| Domain | Unit tests | Money, tax, rounding, invoice lifecycle/invariants |
| Application | Component tests với fake ports | Thứ tự điều phối, result, authorization outcome, outbox intent |
| Persistence adapter | Integration/contract tests | Mapping, query, transaction, locking, migration |
| Presentation | Controller/renderer tests | Request/response mapping, HTTP status, locale/layout |
| End-to-end | Critical workflow | Tạo invoice, persistence, event và document delivery |

### 13.1. Domain unit tests

Kiểm tra:

- Invoice không có line bị từ chối.
- Quantity không dương bị từ chối.
- Currency khác nhau bị từ chối.
- Rounding theo policy đã xác nhận.
- Chỉ DRAFT mới issue.
- Issue thành công tạo totals và issuedAt.
- Lệnh issue lần hai không làm thay đổi state.

### 13.2. Application tests

Dùng fake repository, fixed clock và recording outbox để kiểm tra:

- Actor không có quyền trả FORBIDDEN.
- Order không tồn tại trả ORDER_NOT_FOUND.
- Order chưa PAID trả ORDER_NOT_PAID.
- Order hợp lệ tạo invoice.
- Invoice và outbox được yêu cầu lưu cùng transaction.
- Duplicate invoice bị unique constraint từ chối và được map thành result/error phù hợp.
- Không gọi renderer/email trực tiếp nếu workflow dùng outbox.

### 13.3. Persistence integration tests

Dùng database kiểm thử để xác minh:

- Mapping domain/persistence.
- Insert/update và unique constraints.
- Transaction rollback.
- Optimistic locking.
- Outbox cùng commit với invoice.
- Migration dữ liệu cũ.
- Timestamp/currency/decimal precision.

Fake in-memory không chứng minh được transaction isolation hoặc locking của database thật.

### 13.4. Presentation tests

Controller tests xác minh:

- Route/JSON validation.
- Identity lấy từ principal.
- Result domain/application map đúng HTTP status.
- Response không lộ ORM fields.
- Versioned DTO giữ compatibility.

Renderer tests xác minh nội dung, locale, escaping và layout. Snapshot test có thể hữu ích nhưng cần review khi template thay đổi.

## 14. Refactoring theo từng lát

Không cần tạo toàn bộ architecture mới trong một lần. Có thể chuyển dần.

### Lát 0 — Kiểm kê và characterization

- Tìm tất cả caller của InvoiceManager.
- Ghi behavior: trạng thái order, tính tiền, transaction, response và email.
- Xác nhận policy rounding/tax với owner.
- Viết characterization tests cho các output và side effect.
- Ghi nhận baseline failures.

### Lát 1 — Tách phép tính thuần

Extract calculation ra function/policy không truy cập ORM. Giữ cùng input/output. Chạy domain unit tests và caller regression.

### Lát 2 — Tạo domain type/invariant

Thay primitive fields không rõ nghĩa bằng Money, InvoiceLine và InvoiceStatus nếu chúng giúp diễn đạt contract. Không đổi schema hoặc API trong lát này nếu không cần.

### Lát 3 — Tách repository port/adapter

Tạo contract persistence và adapter ORM. Di chuyển query/mapping/transaction theo một bước có thể kiểm thử. Chạy fake tests và database integration tests.

### Lát 4 — Tách application use case

Đưa orchestration vào IssueInvoiceUseCase. Controller cũ có thể gọi use case mới qua adapter tạm thời để giữ API.

### Lát 5 — Tách presentation

Chuyển response mapping và HTML/PDF rendering ra presenter/renderer. Xác minh output và escaping. Không để template tự tính business values.

### Lát 6 — Xử lý notification/outbox

Nếu reliability yêu cầu, đưa email/event vào outbox workflow. Test failure, retry và duplicate delivery.

### Lát 7 — Chuyển consumer và xóa đường cũ

Chuyển batch job, admin endpoint hoặc report consumer từng nhóm. Khi không còn caller dùng InvoiceManager cũ, xóa implementation cũ và compatibility adapter.

### 14.1. Giữ compatibility trong giai đoạn chuyển tiếp

Nếu nhiều client đang gọi API cũ, controller có thể giữ route và response trong khi use case bên trong đã thay đổi. Không cần đổi public API chỉ vì domain model mới.

### 14.2. Tránh hai nguồn sự thật

Không để InvoiceManager cũ và IssueInvoiceUseCase mới cùng tính tax bằng hai implementation khác nhau trong thời gian dài. Dùng một policy có owner, chuyển consumer dần và theo dõi bản copy còn lại.

## 15. Chọn nơi đặt method: entity, policy, use case hay adapter?

| Câu hỏi | Nơi phù hợp thường gặp |
| --- | --- |
| Điều kiện này luôn đúng với một Invoice? | Invoice aggregate/entity |
| Tính tiền dựa trên nhiều line và tax policy? | Domain function/policy |
| Load order, gọi invoice.issue và lưu kết quả? | Application use case |
| Chuyển row SQL thành domain object? | Persistence mapper/adapter |
| Chuyển request JSON thành command? | Controller/request decoder |
| Chuyển totals thành JSON response? | Response mapper |
| Dựng PDF/HTML theo locale? | Presentation renderer |
| Gửi event sau commit? | Outbox worker/integration adapter |
| Actor có quyền phát hành invoice? | Authorization policy/application boundary |

Đây là hướng dẫn ownership, không phải luật tuyệt đối. Một domain policy có thể nằm trong aggregate nếu chỉ liên quan đến invariant của aggregate. Một presenter có thể là function thuần nếu mapping đơn giản.

## 16. Liên hệ với code smell của module

| Smell | Biểu hiện trong class trộn trách nhiệm | Refactoring cần cân nhắc |
| --- | --- | --- |
| **Large Class** | Một class đổi vì nghiệp vụ, schema, API và template | Extract Class theo trục thay đổi |
| **Long Method** | Một method thực hiện query, tính tiền, save, render, notify | Extract Function và tách orchestration |
| **Feature Envy** | Method dùng sâu ORM order/customer fields | Move Method hoặc domain policy có owner |
| **Duplicate Code** | Tax/discount logic bị copy ở checkout, invoice, report | Share policy khi semantics giống nhau |
| **Shotgun Surgery** | Một policy đổi buộc sửa nhiều service/template | Public contract và ownership rõ |
| **Divergent Change** | Class sửa vì schema, brand, tax và workflow | Tách trách nhiệm theo lý do thay đổi |
| **Data Class** | Entity chỉ chứa field; controller/repository tự sửa state | Đưa invariant vào domain behavior |
| **Primitive Obsession** | Tiền, status, tax rate là number/string tùy ý | Value object hoặc union khi có contract |
| **Middle Man** | Lớp mới chỉ forward method sang class cũ | Xem lại abstraction và loại lớp không cần |

### 16.1. Tách lớp không tự động giải quyết Feature Envy

Nếu chuyển toàn bộ calculation sang Customer chỉ vì đọc customer fields, class mới có thể phụ thuộc order, tax và currency nhiều hơn. Hãy xác định policy sở hữu quy tắc dựa trên domain concept.

### 16.2. Tách lớp không tự động giảm Shotgun Surgery

Nếu nhiều module vẫn import domain internals hoặc cùng ghi bảng trực tiếp, số class tăng nhưng coupling vẫn còn. Cần public contract và kiểm soát dependency.

## 17. Chỉ số và bằng chứng sau refactoring

So sánh trước/sau bằng các tín hiệu có ý nghĩa:

- Số lý do thay đổi độc lập khiến class cũ phải sửa.
- Số consumer truy cập trực tiếp ORM/internal model.
- Số bản copy của tax/discount policy.
- Số module phải thay đổi khi policy đổi.
- Thời gian chạy domain unit tests.
- Tỷ lệ test cần database/network để kiểm tra phép tính thuần.
- Số regression liên quan transaction, rounding và response mapping.
- Thời gian review và điều tra bug.
- Số failure do template/API mapping.
- Change coupling giữa domain, persistence và presentation.

Không dùng số class, file hoặc LOC làm mục tiêu độc lập. Một thiết kế có thêm vài file nhưng domain unit test nhanh hơn và thay schema không buộc sửa controller có thể là cải thiện thực sự.

## 18. Những sai lầm thường gặp

### Sai lầm 1 — Chuyển nguyên method sang class mới

Nếu method vẫn query database, tính tiền, render và gửi email, chỉ đổi tên class chứ trách nhiệm chưa thay đổi.

### Sai lầm 2 — Tạo một service cho mỗi method

Quá nhiều class không có contract riêng tạo Middle Man và làm luồng khó theo dõi. Nhóm theo trách nhiệm có cohesion.

### Sai lầm 3 — Để controller tính business rules

Batch job hoặc message consumer có thể bỏ qua logic. Quy tắc phải nằm ở domain/policy có owner.

### Sai lầm 4 — Để repository quyết định nghiệp vụ

Repository nên đọc/ghi và bảo vệ persistence semantics; domain/application quyết định có thể issue invoice hay không.

### Sai lầm 5 — Trả ORM entity trực tiếp ra API

Internal schema thành public contract, dễ lộ field và làm client phụ thuộc persistence.

### Sai lầm 6 — Để template tự tính tiền

PDF và JSON response có thể khác nhau. Render dữ liệu đã được domain tính.

### Sai lầm 7 — Giữ network call trong transaction

Email/PDF/provider có thể chậm hoặc fail, kéo dài lock và tạo consistency issue. Dùng outbox/worker hoặc orchestration có retry rõ.

### Sai lầm 8 — Tách transaction sai

Chuyển save invoice và update order thành hai commit độc lập có thể để lại dữ liệu dở dang. Kiểm tra atomicity và invariant.

### Sai lầm 9 — Gom policy giống cú pháp

Rounding, tax jurisdiction hoặc effective date khác nhau có thể làm semantics khác. Xác nhận bằng test và owner.

### Sai lầm 10 — Domain model phụ thuộc framework

ORM annotations, HTTP types hoặc template classes làm domain khó test và khó tái sử dụng. Giữ adapter ở ngoài nếu dependency đó không phải domain contract.

### Sai lầm 11 — Application service trở thành Large Class mới

Một InvoiceApplicationService có thể gom create, cancel, refund, export, notification và report. Chia use case theo hành động/owner khi có bằng chứng.

### Sai lầm 12 — Repository quá rộng

Một repository phục vụ mọi report/query có thể thành God Repository. Tạo query/read model riêng khi semantics khác.

### Sai lầm 13 — Bỏ qua authorization

Tách controller khỏi domain không có nghĩa xóa kiểm tra quyền. Xác định authorization boundary và test actor/tenant scope.

### Sai lầm 14 — Không kiểm tra compatibility

Đổi DTO/domain schema có thể làm API client hoặc event consumer cũ lỗi. Giữ adapter/version khi cần.

### Sai lầm 15 — Refactor tất cả trong một PR lớn

Khó truy nguyên và rollback. Chia theo behavior/contract, trừ các thay đổi bắt buộc atomic.

## 19. Bài tập thực hành

### Bài A — InvoiceManager có sáu trách nhiệm

Class nhận request, load order, tính tax, lưu invoice, dựng HTML và gửi email.

**Gợi ý:** Phân loại mỗi đoạn vào domain, application, persistence hoặc presentation. Viết một use case điều phối, nhưng không chuyển nguyên method sang một manager khác.

### Bài B — Discount bị copy

Checkout và invoice có công thức giống nhau nhưng một nơi dùng floor, nơi kia dùng round.

**Gợi ý:** Xác minh semantics và policy version trước khi gom. Nếu khác nhau, giữ policy riêng có tên rõ.

### Bài C — Controller tự kiểm tra trạng thái

HTTP controller chỉ cho phép issue invoice khi order PAID; batch job gọi repository trực tiếp và bỏ qua điều kiện.

**Gợi ý:** Đưa invariant vào domain/application policy có owner, để mọi entry point dùng cùng contract. Test cả HTTP và batch consumer.

### Bài D — Repository trả ORM entity

Controller serialize trực tiếp ORM order và vô tình trả internal field.

**Gợi ý:** Tạo persistence mapper và response DTO. Test public response shape và compatibility.

### Bài E — PDF renderer tính lại tax

PDF và JSON response có tổng tiền khác nhau do hai nơi làm tròn khác nhau.

**Gợi ý:** Domain tính một lần; renderer nhận totals đã tính và chỉ format. Thêm regression test cho cả representation.

### Bài F — Email fail sau khi lưu invoice

Database đã commit nhưng HTTP email timeout.

**Gợi ý:** Xác định behavior mong muốn; cân nhắc outbox, retry và idempotency. Không gửi email trước commit chỉ để tránh trạng thái thiếu thông báo.

### Bài G — Move Method sang Customer

Method đọc customer type nhưng cũng dùng order total, campaign và tax jurisdiction.

**Gợi ý:** Customer có thể không sở hữu toàn bộ policy. Xem xét domain policy độc lập thay vì chuyển theo số field.

### Bài H — Một InvoiceRepository có 80 method

Repository phục vụ issue, report, search, dashboard, export và admin.

**Gợi ý:** Tách command aggregate repository khỏi query/read model khi contract và nhu cầu thay đổi khác nhau. Không chia chỉ theo số method.

### Bài I — ORM hook tự gửi email

Mỗi lần invoice status thành ISSUED, hook tự gửi email.

**Gợi ý:** Hook che side effect và khó retry. Cân nhắc outbox event được ghi cùng transaction và worker xử lý riêng.

### Bài J — Domain entity import HTTP response

Invoice.issue() trả HttpResponse với status 201.

**Gợi ý:** Domain trả domain result/state. Controller map kết quả sang HTTP response.

### Bài K — Refactor làm transaction bị tách

Trước đây invoice và order update cùng transaction; sau Extract Class, mỗi repository tự commit.

**Gợi ý:** Bảo vệ invariant atomic bằng Unit of Work/transaction boundary. Integration test rollback và conflict.

### Bài L — Schema đổi làm controller lỗi

ORM field customer_name đổi thành customer_display_name và controller phải sửa.

**Gợi ý:** Persistence mapper hấp thụ schema change; presentation dùng domain/read model contract ổn định.

### Bài M — Một class lớn nhưng cohesion cao

Aggregate có nhiều method liên quan lifecycle và invariant của invoice.

**Gợi ý:** Không tách chỉ vì kích thước. Xem các method có cùng lý do thay đổi và cùng bảo vệ một invariant không.

### Bài N — Tách bốn tầng cho ứng dụng nhỏ

Một script nội bộ chỉ đọc CSV, tính tổng và ghi một file kết quả.

**Gợi ý:** Dùng function/module nhỏ có contract có thể đủ. Chỉ thêm adapter hoặc class khi cần thay nguồn dữ liệu, test boundary hoặc có nhiều consumer.

## 20. Checklist phân chia trách nhiệm

- [ ] Tôi đã đọc caller và xác định các luồng tạo/sửa/xuất invoice.
- [ ] Tôi phân loại rõ business rules, orchestration, persistence và presentation.
- [ ] Domain invariant không chỉ được bảo vệ trong một controller.
- [ ] Domain model không phụ thuộc ORM, HTTP hoặc template engine khi không cần.
- [ ] Application use case điều phối nhưng không copy business policy.
- [ ] Repository port diễn tả nhu cầu nghiệp vụ/application, không phơi SQL.
- [ ] Persistence adapter sở hữu query, mapping, transaction và concurrency implementation.
- [ ] Request/response DTO tách khỏi domain entity và persistence record.
- [ ] Renderer chỉ format dữ liệu đã được domain tính.
- [ ] Authorization và tenant scope vẫn được kiểm tra.
- [ ] Side effect không chạy trong transaction dài nếu không cần.
- [ ] Transaction và outbox giữ invariant khi lưu và phát event.
- [ ] Retry/duplicate delivery có semantics rõ.
- [ ] Characterization tests bảo vệ behavior cũ trước refactor.
- [ ] Unit/component/contract/integration/E2E tests được chọn theo boundary.
- [ ] Consumer được chuyển từng bước và compatibility path chỉ bị xóa khi an toàn.
- [ ] Không tạo God Service, God Repository hoặc lớp forward vô nghĩa.
- [ ] Tôi có bằng chứng change coupling/test isolation/defect đã cải thiện.
- [ ] Mỗi lát refactor có mục tiêu, test và điểm rollback.
- [ ] Tôi không đánh giá thành công chỉ bằng số class hoặc số dòng.

## 21. Kết luận

**Một class trộn nghiệp vụ, lưu trữ và trình bày nên được phân chia theo invariant, contract và lý do thay đổi.** Domain giữ quy tắc và state transition; application điều phối use case; persistence adapter chịu trách nhiệm truy vấn, mapping và transaction; presentation chuyển request/response và định dạng HTML/PDF. Các vai trò phối hợp qua port và DTO rõ ràng, trong khi dependency hướng vào contract ổn định.

Hãy bắt đầu bằng characterization tests, tách phép tính thuần, làm rõ domain ownership rồi chuyển persistence và presentation theo từng lát. Giữ transaction, thứ tự side effect, authorization và compatibility được kiểm chứng bằng test phù hợp. Đừng tạo lớp chỉ để tăng số tầng; hãy đánh giá xem thay đổi schema, policy hoặc giao diện có còn buộc sửa các phần không liên quan hay không. Kết quả mong muốn là **nghiệp vụ có thể được hiểu và kiểm thử độc lập, còn lưu trữ và trình bày có thể thay đổi mà không làm lệch quy tắc cốt lõi**.
