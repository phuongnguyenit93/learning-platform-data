# Nhận diện tầng bên trong phụ thuộc trực tiếp vào chi tiết bên ngoài

> **Chương:** Ranh giới mô-đun  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Một module nghiệp vụ có thể được tổ chức thành nhiều tầng: domain, application, adapter, API và persistence. Vấn đề xuất hiện khi **tầng bên trong cần biết chi tiết triển khai của tầng bên ngoài**: entity import ORM để tự lưu, use case nhận trực tiếp HTTP request, policy nghiệp vụ gọi SDK của nhà cung cấp thanh toán, hoặc domain exception phụ thuộc framework web.

Khi đó, một thay đổi ở công nghệ bên ngoài có thể buộc code nghiệp vụ phải sửa theo. Chẳng hạn, đổi Prisma sang một ORM khác làm class Invoice phải thay đổi; đổi Express sang một framework HTTP khác khiến use case không compile; đổi SDK thanh toán khiến quy tắc quyết định có được thanh toán hay không phải import package mới. Đây là dấu hiệu **đảo ngược hướng phụ thuộc**: chi tiết bên ngoài đang quyết định hình dạng và khả năng biên dịch của phần cốt lõi.

Một hướng thiết kế phổ biến là **Dependency Inversion Principle (DIP)** kết hợp với **ports and adapters (hexagonal architecture)** hoặc quy tắc phụ thuộc của Clean Architecture: tầng bên trong định nghĩa những năng lực nó cần bằng abstraction có ý nghĩa; tầng bên ngoài triển khai abstraction đó và được lắp vào tại composition root. Hướng import của mã nguồn đi vào phía trong, trong khi dữ liệu và lời gọi runtime có thể đi qua interface theo chiều ngược lại.

Không phải cứ dùng interface là đã đảo ngược phụ thuộc. Nếu domain import một interface do package ORM bên ngoài định nghĩa, hoặc abstraction chỉ phản chiếu toàn bộ API của Prisma/Stripe, phần lõi vẫn bị chi phối bởi chi tiết bên ngoài. Cũng không cần tạo interface cho mọi hàm; abstraction phải thể hiện **nhu cầu của consumer bên trong**, không phải sao chép công nghệ của provider.

Bài học này hướng dẫn nhận diện ranh giới phụ thuộc sai, tìm bằng chứng từ import graph và lịch sử thay đổi, chuyển một use case lập hóa đơn sang ports/adapters, và kiểm chứng contract bằng test. Mục tiêu là **nghiệp vụ có thể được đọc, kiểm thử và thay đổi mà không cần kéo framework, ORM hoặc SDK vào phần lõi**.

Sau bài học, bạn có thể:

- Phân biệt **policy nghiệp vụ** với chi tiết HTTP, ORM, message broker và SDK.
- Nhận diện tầng bên trong import package ngoài, dùng kiểu framework ở chữ ký hoặc phụ thuộc vào generated model.
- Phân tích hướng phụ thuộc tĩnh và hướng gọi runtime, tránh nhầm lẫn hai khái niệm.
- Áp dụng DIP bằng port do consumer bên trong sở hữu và adapter triển khai ở tầng ngoài.
- Thiết kế ranh giới cho repository, clock, ID generator, payment gateway và event publisher.
- Tách HTTP DTO, domain model và persistence model bằng mapper rõ ràng.
- Kiểm thử use case bằng fake port và kiểm thử adapter bằng contract/integration test.
- Phát hiện import cycle, public API bị rò, shared-kernel quá rộng và abstraction phản chiếu framework.
- Đánh giá module boundary qua import graph, lý do thay đổi, khả năng test và chi phí tích hợp.

## 1. Ranh giới mô-đun bảo vệ điều gì?

Một module không chỉ là thư mục hoặc package. Nó là một vùng có **trách nhiệm, dữ liệu, hợp đồng và quyền thay đổi** tương đối rõ. Ranh giới tốt giúp người dùng module biết họ được yêu cầu điều gì, và người triển khai có thể thay chi tiết bên trong mà không làm caller hiểu toàn bộ cấu trúc nội bộ.

Trong kiến trúc phân lớp hoặc modular architecture, ta thường thấy:

| Tầng | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| **Domain** | Quy tắc và bất biến nghiệp vụ | Tính tổng, kiểm tra trạng thái, quyết định đủ điều kiện |
| **Application** | Điều phối use case | Load dữ liệu, gọi domain, lưu, phát lệnh |
| **Ports** | Năng lực mà core cần từ bên ngoài | InvoiceRepository, Clock, PaymentGateway |
| **Adapters** | Kết nối contract nội bộ với công nghệ | Prisma adapter, HTTP controller, Stripe adapter |
| **Infrastructure** | Cấu hình và chi tiết triển khai | Database client, SDK, queue, environment |
| **Presentation/API** | Nhận và trả contract bên ngoài | HTTP request/response, CLI, UI |

Tên tầng và cách đóng gói có thể khác nhau. Có dự án đặt ports trong application, có dự án đặt repository contract cạnh aggregate domain. Điều quan trọng là **phía cần một năng lực nên sở hữu contract**, và chi tiết triển khai phụ thuộc vào contract đó.

### 1.1. Hướng phụ thuộc của mã nguồn

Quy tắc đơn giản:

- Domain không import Express, Prisma, Stripe hoặc AWS SDK.
- Application không nhận `Request`/`Response` của framework làm input/output.
- Adapter ngoài có thể import domain/application contract để triển khai hoặc gọi use case.
- Composition root được phép biết cả core lẫn adapter để lắp chúng lại.

Đây là **hướng phụ thuộc tĩnh**: quan hệ import, compile-time dependency và package dependency.

### 1.2. Hướng lời gọi lúc chạy có thể khác hướng import

Ví dụ, use case gọi `repository.save(invoice)` thông qua interface do application định nghĩa. Khi chạy, object thực tế có thể là `PrismaInvoiceRepository` ở tầng ngoài. Luồng thực thi là:

```text
CreateInvoiceUseCase
    -> InvoiceRepository (port)
        -> PrismaInvoiceRepository (adapter)
            -> Prisma Client
                -> Database
```

Nhưng hướng import là:

```text
PrismaInvoiceRepository -> InvoiceRepository
CreateInvoiceUseCase -> InvoiceRepository
CompositionRoot -> cả UseCase và Adapter
```

**Không có mâu thuẫn:** use case gọi abstraction, adapter được tiêm vào ở runtime; mã nguồn core không import adapter cụ thể. Đây là điểm cốt lõi của DIP.

## 2. Dấu hiệu tầng bên trong phụ thuộc vào chi tiết bên ngoài

Một import package ngoài chưa chắc là sai. Domain có thể dùng thư viện số học thuần, parser chuẩn hoặc abstraction ổn định mà không phụ thuộc framework. Cần xem package đó **đại diện cho contract nào và ai kiểm soát thay đổi**.

| Dấu hiệu | Ví dụ | Rủi ro |
| --- | --- | --- |
| Domain import ORM client | `import { PrismaClient } from "@prisma/client"` trong entity | Nghiệp vụ gắn với storage implementation |
| Use case nhận HTTP request | `execute(req: Express.Request)` | Framework định hình application contract |
| Domain trả HTTP status | `return { status: 409 }` | Quy tắc miền gắn với giao thức |
| Entity kế thừa model generated | `class Invoice extends PrismaInvoice` | Schema storage chi phối domain model |
| Policy gọi SDK bên ngoài | `stripe.paymentIntents.create(...)` trong domain | Nghiệp vụ gắn với vendor API |
| Core đọc environment | `process.env.TAX_RATE` trong policy | Cấu hình/deployment trở thành hidden global |
| Domain publish trực tiếp broker | `kafka.send(...)` trong aggregate | Hạ tầng và transaction lọt vào domain |
| Core import package adapter | `from "../infrastructure/sql"` | Hướng phụ thuộc bị đảo |
| Interface nội bộ kế thừa SDK type | `interface PaymentPort extends StripeClient` | Abstraction chỉ đổi tên provider |
| Domain dùng ORM exception | `Prisma.PrismaClientKnownRequestError` | Lỗi storage bị lộ qua hợp đồng nghiệp vụ |

### 2.1. Dấu hiệu trong chữ ký hàm cũng quan trọng

Ngay cả khi phần thân method không gọi framework, chữ ký đã có thể tạo phụ thuộc:

```ts
import type { Request, Response } from "express";

class CreateInvoiceUseCase {
  async execute(req: Request, res: Response): Promise<void> {
    // ...
  }
}
```

Một use case cần **dữ liệu và ý định** để tạo hóa đơn, không cần biết request đến từ HTTP, CLI, message queue hay test. Chữ ký trên làm tất cả caller phải dựng object theo framework.

### 2.2. Không phải mọi thư viện ngoài đều là chi tiết hạ tầng

Có thể hợp lý khi domain/application dùng một thư viện chuẩn cho UUID value, decimal arithmetic hoặc date/time abstraction, nếu dependency được kiểm soát và không làm lộ contract vendor. Tuy nhiên, cần hỏi:

- Thư viện có đại diện cho **khái niệm ổn định** hay một nhà cung cấp cụ thể?
- Kiểu dữ liệu của nó có rò vào public API không?
- Có thể thay implementation mà không sửa quy tắc nghiệp vụ không?
- Nó có hidden I/O, global state hoặc side effect không?
- Chi phí và rủi ro thay dependency có phù hợp với lợi ích?

Không nên biến “không import package ngoài” thành luật cứng. **Đích đến là bảo vệ quyết định nghiệp vụ khỏi chi tiết thay đổi không thuộc nó.**

## 3. Ca nghiên cứu: use case tạo hóa đơn phụ thuộc trực tiếp Prisma và Express

Giả sử hệ thống bán hàng có use case tạo hóa đơn. Bản đầu tiên được viết nhanh trong một class:

- Nhận Express request.
- Đọc dữ liệu từ `req.body`.
- Tính subtotal và thuế.
- Ghi trực tiếp bằng Prisma.
- Trả Express response.
- Lấy ID và thời gian từ global runtime.

Những trách nhiệm này có thể cùng xuất hiện trong một request nhưng **không cùng lý do thay đổi**. Quy tắc thuế thay đổi theo nghiệp vụ; database schema thay đổi theo lưu trữ; HTTP response thay đổi theo API; framework đổi theo hạ tầng.

### 3.1. Contract nghiệp vụ giả định

Để ví dụ có kết quả kiểm chứng được:

- Mỗi dòng gồm SKU, đơn giá cents và số lượng nguyên dương.
- Đơn giá là số nguyên an toàn không âm.
- Subtotal là tổng đơn giá nhân số lượng; phép nhân và phép cộng phải giữ số nguyên an toàn.
- Thuế dùng basis points; `1.000 bps = 10%.
- Thuế được làm tròn bằng `Math.round(subtotalCents * rateBps / 10_000)`.
- Tổng = subtotal + tax.
- Use case tạo hóa đơn với trạng thái `DRAFT` và timestamp được truyền qua Clock.
- Database và HTTP không được tự thay đổi phép tính.
- Ví dụ không xử lý nhiều nhóm thuế, hoàn tiền, voucher, nhiều tiền tệ hoặc quy tắc thuế pháp lý cụ thể.

Đây là **quy tắc minh họa** để dạy ranh giới mô-đun, không phải hướng dẫn kế toán/thuế.

### 3.2. Các kiểu dữ liệu core không nên phụ thuộc framework

```ts
type InvoiceLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type CreateInvoiceCommand = Readonly<{
  customerId: string;
  lines: ReadonlyArray<InvoiceLine>;
  taxRateBps: number;
}>;

type InvoiceSnapshot = Readonly<{
  id: string;
  customerId: string;
  subtotalCents: number;
  taxCents: number;
  totalCents: number;
  createdAtEpochMs: number;
  status: "DRAFT";
}>;

type CreateInvoiceResult = Readonly<{
  invoiceId: string;
  totalCents: number;
}>;
```

Các kiểu trên diễn đạt dữ liệu use case cần. Chúng không có `Express.Request`, `Prisma.Invoice` hay `Stripe.PaymentIntent`. Nếu một HTTP API nhận field khác, controller mapper chuyển request thành `CreateInvoiceCommand`. Nếu Prisma dùng tên cột khác, repository adapter map từ `InvoiceSnapshot` sang record storage.

## 4. Trước refactoring: core import framework và ORM

Ví dụ sau minh họa một thiết kế có hướng phụ thuộc sai. Cấu trúc schema Prisma được rút gọn; đoạn code chỉ để chỉ ra coupling, không phải một chương trình chạy độc lập.

```ts
import { PrismaClient } from "@prisma/client";
import type { Request, Response } from "express";

const prisma = new PrismaClient();

class InvoiceDomainServiceBefore {
  async create(req: Request, res: Response): Promise<void> {
    const body = req.body as {
      customerId: string;
      lines: InvoiceLine[];
      taxRateBps: number;
    };

    const subtotalCents = body.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );

    const taxCents = Math.round(
      subtotalCents * body.taxRateBps / 10_000
    );

    const row = await prisma.invoice.create({
      data: {
        customerId: body.customerId,
        subtotalCents,
        taxCents,
        totalCents: subtotalCents + taxCents,
        createdAt: new Date(),
        status: "DRAFT"
      }
    });

    res.status(201).json({
      invoiceId: row.id,
      totalCents: row.totalCents
    });
  }
}
```

Có ít nhất bốn vấn đề:

1. **Domain/application biết Express:** use case không thể được gọi trực tiếp từ worker hoặc CLI nếu không dựng HTTP object.
2. **Core biết Prisma:** tên model, cách create record và generated type điều khiển cấu trúc logic.
3. **Global state:** `prisma` được tạo ở module scope, gây khó kiểm soát lifecycle, test và connection.
4. **Validation chưa rõ:** cast `req.body` không xác thực dữ liệu runtime; số tiền có thể overflow hoặc quantity không hợp lệ.

Một thay đổi ở schema có thể sửa class nghiệp vụ; một thay đổi ở API response cũng sửa class ấy. Đây là dấu hiệu **ranh giới mô-đun yếu**, có thể đi cùng Divergent Change và coupling chặt.

## 5. Dependency Inversion: abstraction thuộc về phía cần nó

DIP không nói “mọi class đều phải có interface”. Nó nói rằng **module cấp cao không nên phụ thuộc module cấp thấp; cả hai nên phụ thuộc abstraction**, và abstraction không nên phụ thuộc chi tiết. Chi tiết nên phụ thuộc abstraction.

Trong ca này:

- `CreateInvoiceUseCase` cần lưu một hóa đơn. Nó định nghĩa `InvoiceRepository`.
- Use case cần ID và thời điểm có thể kiểm thử. Nó định nghĩa `IdGenerator` và `Clock`.
- `PrismaInvoiceRepository` implement `InvoiceRepository`.
- `UuidGenerator` và `SystemClock` implement các port tương ứng.
- HTTP controller gọi use case với command thuần.
- Composition root tạo các adapter và tiêm vào use case.

### 5.1. Port được định nghĩa theo nhu cầu của consumer

```ts
interface InvoiceRepository {
  save(invoice: InvoiceSnapshot): Promise<void>;
}

interface IdGenerator {
  next(): string;
}

interface Clock {
  nowEpochMs(): number;
}
```

`InvoiceRepository` không phản chiếu `prisma.invoice.create`. Nó diễn đạt **use case cần lưu snapshot**. Nếu adapter cần transaction hoặc trả ID do database sinh, contract có thể được thiết kế khác; đừng ép mọi repository có cùng một API CRUD chỉ vì ORM cung cấp CRUD.

### 5.2. Port thuộc phía core, adapter phụ thuộc vào port

```text
application/
  create-invoice.ts
  ports/
    invoice-repository.ts
    clock.ts
    id-generator.ts

domain/
  invoice-calculation.ts

adapters/
  persistence/
    prisma-invoice-repository.ts
  runtime/
    system-clock.ts
    uuid-generator.ts
  http/
    create-invoice-controller.ts

composition/
  create-invoice-module.ts
```

Đây là một cách tổ chức minh họa. Có thể đặt port trong application hoặc domain tùy **ai cần năng lực và contract thuộc khái niệm nào**. Không cần tạo thư mục tên `ports` chỉ để đáp ứng một pattern; điều quan trọng là core không import adapter.

## 6. Sau refactoring: domain/application chỉ dùng kiểu và port nội bộ

### 6.1. Hàm nghiệp vụ thuần tính subtotal và thuế

```ts
function calculateSubtotalCents(
  lines: ReadonlyArray<InvoiceLine>
): number {
  if (lines.length === 0) {
    throw new Error("Invoice requires at least one line");
  }

  let subtotal = 0;

  for (const line of lines) {
    if (!line.sku.trim()
        || !Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new Error("Invalid invoice line");
    }

    const lineTotal = line.unitPriceCents * line.quantity;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("Invalid invoice amount");
    }

    subtotal += lineTotal;
    if (!Number.isSafeInteger(subtotal)) {
      throw new Error("Invalid invoice amount");
    }
  }

  return subtotal;
}

function calculateTaxCents(
  subtotalCents: number,
  taxRateBps: number
): number {
  if (!Number.isSafeInteger(subtotalCents)
      || subtotalCents < 0
      || !Number.isSafeInteger(taxRateBps)
      || taxRateBps < 0) {
    throw new Error("Invalid tax input");
  }

  const numerator = subtotalCents * taxRateBps;
  if (!Number.isSafeInteger(numerator)) {
    throw new Error("Invalid invoice amount");
  }

  return Math.round(numerator / 10_000);
}
```

Đây là hàm thuần: cùng input hợp lệ cho cùng output, không đọc database, clock, environment hoặc network. Các hàm này **không cần biết** Express hay Prisma. Trong ứng dụng thật, nếu phép tính tiền vượt quá giới hạn số nguyên an toàn, dùng representation phù hợp (integer minor units với giới hạn rõ, Decimal hoặc thư viện tiền tệ) theo contract đã xác nhận.

### 6.2. Use case chỉ điều phối qua port

```ts
class CreateInvoiceUseCase {
  constructor(
    private readonly invoices: InvoiceRepository,
    private readonly ids: IdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(
    command: CreateInvoiceCommand
  ): Promise<CreateInvoiceResult> {
    if (!command.customerId.trim()) {
      throw new Error("Customer is required");
    }

    const subtotalCents = calculateSubtotalCents(command.lines);
    const taxCents = calculateTaxCents(
      subtotalCents,
      command.taxRateBps
    );

    const totalCents = subtotalCents + taxCents;
    if (!Number.isSafeInteger(totalCents)) {
      throw new Error("Invalid invoice amount");
    }

    const invoice: InvoiceSnapshot = Object.freeze({
      id: this.ids.next(),
      customerId: command.customerId,
      subtotalCents,
      taxCents,
      totalCents,
      createdAtEpochMs: this.clock.nowEpochMs(),
      status: "DRAFT"
    });

    await this.invoices.save(invoice);

    return {
      invoiceId: invoice.id,
      totalCents: invoice.totalCents
    };
  }
}
```

Use case không nhận request/response, không biết tên bảng, không tạo database client. Nó vẫn **điều phối** một workflow có nghĩa: validate command, tính toán, tạo snapshot, lưu và trả kết quả. Thứ tự gọi ID/clock và lưu là một phần hành vi có thể kiểm thử; nếu yêu cầu cần ID sau khi lưu hoặc timestamp từ DB, port phải phản ánh hợp đồng đó.

`Object.freeze` ở đây chỉ shallow-freeze object, nhưng mọi field là primitive nên ví dụ không để lộ nested mutable state. Đây không phải thay thế validation hay authorization.

### 6.3. Adapter Prisma implement port

```ts
import { PrismaClient } from "@prisma/client";

class PrismaInvoiceRepository implements InvoiceRepository {
  constructor(private readonly prisma: PrismaClient) {}

  async save(invoice: InvoiceSnapshot): Promise<void> {
    await this.prisma.invoice.create({
      data: {
        id: invoice.id,
        customerId: invoice.customerId,
        subtotalCents: invoice.subtotalCents,
        taxCents: invoice.taxCents,
        totalCents: invoice.totalCents,
        createdAt: new Date(invoice.createdAtEpochMs),
        status: invoice.status
      }
    });
  }
}
```

Đây là **tầng ngoài**, vì vậy import Prisma ở đây là hợp lý. Adapter dịch contract của core sang schema/client cụ thể. Nếu Prisma đổi tên model hoặc field, thay đổi nằm ở adapter/migration; `CreateInvoiceUseCase` không cần biết chi tiết đó.

Trong code TypeScript thực, nếu `InvoiceRepository` nằm trong file riêng, adapter import type của nó từ module core. Ví dụ ở trên bỏ qua đường dẫn import để tập trung vào quan hệ. Không tạo ngược import từ core sang adapter.

### 6.4. Clock và ID adapter

```ts
import { randomUUID } from "node:crypto";

class UuidGenerator implements IdGenerator {
  next(): string {
    return randomUUID();
  }
}

class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}
```

Node crypto và system clock là chi tiết runtime nên nằm ở adapter. Trong test, dùng fake clock và ID cố định. Nếu hệ thống chạy trên browser/edge hoặc môi trường không hỗ trợ Node crypto, thay adapter ở composition root mà không sửa use case.

### 6.5. HTTP controller là adapter, map request sang command

```ts
type HttpRequest = Readonly<{ body: unknown }>;

interface HttpResponse {
  status(code: number): HttpResponse;
  json(value: unknown): void;
}

type ParseCreateInvoiceBody =
  (input: unknown) => CreateInvoiceCommand;

function makeCreateInvoiceController(
  useCase: CreateInvoiceUseCase,
  parseBody: ParseCreateInvoiceBody
) {
  return async (
    request: HttpRequest,
    response: HttpResponse
  ): Promise<void> => {
    try {
      const command = parseBody(request.body);
      const result = await useCase.execute(command);

      response.status(201).json({
        invoiceId: result.invoiceId,
        totalCents: result.totalCents
      });
    } catch (error) {
      if (error instanceof Error
          && (error.message === "Invalid invoice line"
            || error.message === "Invoice requires at least one line"
            || error.message === "Customer is required"
            || error.message === "Invalid tax input"
            || error.message === "Invalid invoice amount")) {
        response.status(400).json({ code: "INVALID_INVOICE" });
        return;
      }

      response.status(500).json({ code: "INTERNAL_ERROR" });
    }
  };
}
```

`parseBody` là parser/validator ở boundary; nó phải kiểm tra runtime value trước khi tạo command. Trong ứng dụng Express, adapter cụ thể có thể nhận `Request`/`Response` rồi chuyển vào hàm này, nhưng các kiểu đó không đi vào use case. Ví dụ map lỗi theo message để dễ đọc; production nên dùng **typed application errors** hoặc error codes ổn định, không so sánh message tự do.

### 6.6. Composition root lắp các chi tiết

```ts
const prisma = new PrismaClient();

const invoiceRepository = new PrismaInvoiceRepository(prisma);
const idGenerator = new UuidGenerator();
const clock = new SystemClock();

const createInvoice = new CreateInvoiceUseCase(
  invoiceRepository,
  idGenerator,
  clock
);

const createInvoiceController = makeCreateInvoiceController(
  createInvoice,
  parseCreateInvoiceBody
);
```

Composition root được phép biết cả Prisma adapter và use case. Nó là **điểm nối dây**, không phải nơi chứa quy tắc nghiệp vụ. Ứng dụng thật nên quản lý lifecycle của Prisma client (connect/disconnect, pooling, shutdown) ở runtime bootstrap; ví dụ không mô tả toàn bộ vòng đời tiến trình.

## 7. Sơ đồ hướng phụ thuộc

```mermaid
flowchart TB
  subgraph OUT["Tầng ngoài: framework và chi tiết"]
    HTTP["HTTP Controller"]
    PRISMA["Prisma Repository"]
    CLOCK["System Clock / UUID"]
    DB["Database"]
  end
  subgraph CORE["Tầng trong: application và domain"]
    UC["CreateInvoiceUseCase"]
    PORTS["InvoiceRepository / Clock / IdGenerator"]
    RULES["Subtotal và Tax Rules"]
  end
  ROOT["Composition Root"] --> HTTP
  ROOT --> UC
  ROOT --> PRISMA
  ROOT --> CLOCK
  HTTP --> UC
  UC --> PORTS
  UC --> RULES
  PRISMA -. "implements" .-> PORTS
  CLOCK -. "implements" .-> PORTS
  PRISMA --> DB
```

Sơ đồ thể hiện **dependency source**:

- HTTP adapter gọi use case.
- Use case phụ thuộc port và rule miền.
- Prisma adapter implement port.
- Composition root lắp adapter và use case.
- Core không có mũi tên import về Express/Prisma.

Runtime call có thể đi từ use case qua interface tới adapter, nhưng **mã nguồn của core chỉ biết abstraction**.

## 8. Kiểm thử: core độc lập với framework và database

Một dấu hiệu mạnh của boundary tốt là **unit test use case không cần khởi tạo framework, database hoặc network**. Ta có thể cung cấp fake port với hành vi xác định.

### 8.1. Fake repository, clock và ID

```ts
import { describe, expect, it } from "vitest";

function createInvoiceFixture() {
  const saved: InvoiceSnapshot[] = [];
  const trace: string[] = [];

  const repository: InvoiceRepository = {
    async save(invoice) {
      trace.push("save");
      saved.push(invoice);
    }
  };

  const ids: IdGenerator = {
    next() {
      trace.push("id");
      return "INV-TEST-001";
    }
  };

  const clock: Clock = {
    nowEpochMs() {
      trace.push("clock");
      return Date.UTC(2026, 0, 10, 12, 0, 0);
    }
  };

  const useCase = new CreateInvoiceUseCase(repository, ids, clock);

  return { useCase, saved, trace };
}
```

Fake chỉ ghi những gì cần kiểm tra. Nó không mô phỏng SQL, connection pool hay HTTP; đó là trách nhiệm của integration test adapter.

### 8.2. Test kết quả nghiệp vụ độc lập

```ts
describe("CreateInvoiceUseCase", () => {
  const command: CreateInvoiceCommand = {
    customerId: "CUS-001",
    lines: [
      { sku: "A", unitPriceCents: 1250, quantity: 2 },
      { sku: "B", unitPriceCents: 750, quantity: 1 }
    ],
    taxRateBps: 1000
  };

  it("tính subtotal, tax và total theo contract", async () => {
    const f = createInvoiceFixture();

    await expect(f.useCase.execute(command)).resolves.toEqual({
      invoiceId: "INV-TEST-001",
      totalCents: 3575
    });

    expect(f.saved).toHaveLength(1);
    expect(f.saved[0]).toMatchObject({
      id: "INV-TEST-001",
      customerId: "CUS-001",
      subtotalCents: 3250,
      taxCents: 325,
      totalCents: 3575,
      status: "DRAFT"
    });
  });

  it("không lưu khi dòng hàng không hợp lệ", async () => {
    const f = createInvoiceFixture();
    const invalid: CreateInvoiceCommand = {
      ...command,
      lines: [
        { sku: "A", unitPriceCents: 100, quantity: 0 }
      ]
    };

    await expect(f.useCase.execute(invalid))
      .rejects.toThrow("Invalid invoice line");

    expect(f.saved).toEqual([]);
    expect(f.trace).toEqual([]);
  });

  it("không lưu khi thuế suất sai", async () => {
    const f = createInvoiceFixture();

    await expect(f.useCase.execute({
      ...command,
      taxRateBps: -1
    })).rejects.toThrow("Invalid tax input");

    expect(f.saved).toEqual([]);
  });
});
```

Ở test lỗi dòng hàng, implementation validate subtotal trước khi gọi ID và Clock, nên trace rỗng. Đây là **hành vi có chủ ý trong ví dụ**. Nếu đổi thứ tự lấy ID/clock, test có thể phát hiện side effect hoặc chi phí không cần thiết.

### 8.3. Test thứ tự và lỗi repository

```ts
it("lấy ID và thời gian trước khi lưu, lưu đúng một lần", async () => {
  const f = createInvoiceFixture();

  await f.useCase.execute({
    customerId: "CUS-001",
    lines: [{ sku: "A", unitPriceCents: 1000, quantity: 1 }],
    taxRateBps: 0
  });

  expect(f.trace).toEqual(["id", "clock", "save"]);
});

it("truyền lỗi lưu trữ ra caller", async () => {
  const repository: InvoiceRepository = {
    async save() {
      throw new Error("Storage unavailable");
    }
  };
  const useCase = new CreateInvoiceUseCase(
    repository,
    { next: () => "INV-FAIL" },
    { nowEpochMs: () => 1 }
  );

  await expect(useCase.execute({
    customerId: "CUS-001",
    lines: [{ sku: "A", unitPriceCents: 100, quantity: 1 }],
    taxRateBps: 0
  })).rejects.toThrow("Storage unavailable");
});
```

Test này kiểm tra use case không che lỗi persistence. Application error mapping hoặc retry có thể được bổ sung ở tầng phù hợp, nhưng không nên nuốt lỗi rồi trả một snapshot như thể đã lưu thành công.

### 8.4. Adapter cần contract/integration test riêng

Unit test use case **không chứng minh** Prisma adapter map đúng schema hoặc transaction thật hoạt động. Cần test adapter với database test hoặc contract phù hợp:

- Field nội bộ `createdAtEpochMs` map sang cột datetime đúng đơn vị.
- Unique constraint và duplicate ID được chuyển thành lỗi có nghĩa.
- Decimal/integer representation giữ chính xác giá trị tiền.
- Transaction/rollback đúng nếu use case cần nhiều lần ghi.
- Version/optimistic lock không mất khi update.
- Migration và schema hiện hành tương thích.
- Client connection được đóng trong lifecycle test.

Tương tự, HTTP controller cần test parse body, status code và error mapping; không cần kéo Express vào test domain.

## 9. Khi nào abstraction là tốt, khi nào chỉ tạo thêm tầng?

DIP thường bị hiểu sai thành “tạo interface cho mọi class”. Interface không tự làm kiến trúc sạch. Nó có ích khi **giảm phụ thuộc không mong muốn và diễn đạt nhu cầu thực**.

| Tình huống | Abstraction có ích? | Lý do |
| --- | --- | --- |
| Use case cần lưu hóa đơn, có nhiều adapter DB/test | Có thể cần `InvoiceRepository` | Port diễn đạt năng lực persistence cần thiết |
| Domain cần đọc thời điểm hiện tại có thể kiểm thử | Có thể cần `Clock` | Tách system time và hỗ trợ test biên |
| Domain chỉ cộng hai số nguyên | Thường không cần interface | Hàm thuần là đủ |
| Port có 40 method sao chép nguyên Prisma Client | Không phải abstraction tốt | Consumer vẫn phụ thuộc vendor surface |
| Một class chỉ gọi delegate không thêm contract | Có thể là Middle Man | Tầng trung gian không tạo giá trị |
| Một API adapter chuyển đổi error/schema | Có ích | Bảo vệ contract ngoài |
| Một repository chỉ có một implementation hiện tại | Vẫn có thể có ích nếu ranh giới quan trọng | Không cần nhiều implementation để biện minh port |
| Mỗi method có interface riêng dù không có lý do thay đổi | Thường over-engineering | Tăng indirection và chi phí hiểu code |

### 9.1. Port thuộc consumer, không phải provider

Không nên định nghĩa:

```ts
// Abstraction phản chiếu Prisma, core vẫn bị buộc theo ORM.
interface PrismaInvoicePort {
  invoice: {
    create(args: Prisma.InvoiceCreateArgs): Promise<Prisma.Invoice>;
    findUnique(args: Prisma.InvoiceFindUniqueArgs): Promise<Prisma.Invoice | null>;
  };
}
```

Đây gần như là Prisma Client được đổi tên. Core vẫn import kiểu generated và cần hiểu query arguments. Thay vì vậy, định nghĩa contract theo nhu cầu:

```ts
interface InvoiceRepository {
  save(invoice: InvoiceSnapshot): Promise<void>;
  // Chỉ thêm findById nếu một use case thực sự cần.
}
```

Tên và chữ ký thể hiện **ngôn ngữ của module hóa đơn**, không phải cách một ORM tổ chức API.

### 9.2. Không để port quá rộng

Nếu use case chỉ cần `save`, không đưa `deleteMany`, `rawQuery`, `transactionClient` và mọi query vào port. Interface rộng làm caller phụ thuộc vào khả năng không cần thiết và khiến fake test phức tạp.

Nếu một use case cần đọc và lưu, có thể định nghĩa contract vừa đủ. Nếu nhiều use case có nhu cầu khác nhau, tách query/command ports khi có lý do thực; đừng tách chỉ vì muốn interface nhỏ nhất có thể mà không xét sự gắn kết.

### 9.3. Dependency injection không đồng nghĩa Dependency Inversion

- **Dependency Injection (DI):** cách cung cấp dependency cho object, thường qua constructor, parameter hoặc container.
- **Dependency Inversion (DIP):** cách tổ chức quan hệ phụ thuộc giữa module cấp cao và chi tiết, để cả hai dựa vào abstraction thuộc đúng phía.

Một class nhận `PrismaClient` qua constructor đã dùng DI, nhưng vẫn phụ thuộc trực tiếp ORM. **Đã inject chưa chắc đã đảo ngược phụ thuộc.**

## 10. Ranh giới giữa các module trong cùng ứng dụng

Không chỉ framework và ORM mới là “bên ngoài”. Một module nghiệp vụ có thể phụ thuộc trực tiếp vào **internal implementation của module khác**, khiến thay đổi ở module kia lan ra toàn hệ thống.

Ví dụ:

```text
orders/
  internal/
    order-table.ts
    order-repository-impl.ts
  public/
    order-query.ts

billing/
  invoice-service.ts
```

Nếu `billing` import `orders/internal/order-table` để tự đọc cột, nó đã phụ thuộc vào cách Orders lưu dữ liệu. Thay đổi schema Orders có thể làm Billing vỡ, dù contract công khai của Orders không đổi.

### 10.1. Dùng public module contract

```ts
// orders/public/order-query.ts
export interface OrderSummaryReader {
  findSummary(orderId: string): Promise<{
    orderId: string;
    customerId: string;
    totalCents: number;
    status: "OPEN" | "PAID" | "CANCELLED";
  } | null>;
}
```

Billing phụ thuộc vào **khái niệm nó cần** và hợp đồng được Orders công bố, không vào bảng hoặc ORM entity nội bộ. Trong một modular monolith, public API của module có thể là TypeScript interface/function; trong hệ thống phân tán, nó có thể là HTTP/event contract có version.

### 10.2. Tránh shared-kernel trở thành nơi chứa mọi thứ

Một package `common` hoặc `shared` có thể hữu ích cho primitive và contract thực sự dùng chung. Nhưng nếu tất cả module đều import domain entity, ORM model, helper và config từ shared, package đó trở thành **global coupling point**. Thay đổi nhỏ gây nhiều module phải nâng cấp.

Hãy hỏi:

- Các module có thực sự chia sẻ **cùng một ngữ nghĩa**?
- Ai sở hữu version và thay đổi của contract?
- Có thể giữ DTO riêng và map ở boundary không?
- Shared package có phụ thuộc ngược vào module cụ thể không?
- Có vòng phụ thuộc hoặc re-export implementation nội bộ không?

### 10.3. Public barrel không được vô tình phơi internal API

Một file `index.ts` export toàn bộ mọi thứ trong thư mục có thể làm caller phụ thuộc vào internal class. Chỉ export những contract cần thiết; giữ mapper, ORM model, cache implementation và helper nội bộ ở phạm vi private. Khi đổi implementation, public surface không cần đổi theo.

## 11. Các dạng phụ thuộc bên ngoài cần nhận diện

### 11.1. ORM và persistence model

Domain không nên kế thừa generated ORM model hoặc dùng ORM annotation để định nghĩa toàn bộ business invariant. Adapter map giữa domain/application model và storage record. Với một số framework/domain model tích hợp, annotation có thể là trade-off chấp nhận được; phải cân nhắc chi phí thay ORM, testability và độ rò của schema.

### 11.2. HTTP framework và request context

Use case nhận command/query rõ ràng. HTTP controller parse/validate body, lấy identity từ auth middleware, gọi use case rồi map kết quả/lỗi sang status/JSON. Không truyền nguyên request vào domain, cũng không để domain trả HTTP 404/409.

### 11.3. SDK thanh toán và nhà cung cấp

Domain/application định nghĩa năng lực như `authorizePayment` hoặc `capturePayment` theo ngôn ngữ nghiệp vụ. Adapter chuyển sang Stripe/Adyen/nhà cung cấp cụ thể, map status/error và xử lý credential. Đừng để domain nhận `Stripe.PaymentIntent` hoặc mã lỗi SDK làm contract nội bộ.

### 11.4. Message broker và event schema

Core có thể định nghĩa domain event hoặc application port publish một integration event. Adapter ánh xạ sang Kafka/SQS/RabbitMQ. Cần phân biệt **domain event nội bộ**, **integration event công khai** và **message envelope của broker**; chúng có lifecycle và compatibility khác nhau.

### 11.5. Environment và global configuration

Không đọc `process.env` trong policy hoặc entity. Parse cấu hình ở bootstrap, validate và inject một object cấu hình bất biến có kiểu. Với config nhạy cảm, kiểm soát log/secret access và rotation ở hạ tầng.

### 11.6. Logging, metrics và tracing

Domain thuần không nhất thiết cần biết logger vendor. Application/adapter có thể ghi log ở boundary; nếu cần instrumentation sâu, dùng port hẹp hoặc decorator có contract rõ. Tránh đưa logger singleton vào mọi entity chỉ vì thuận tiện.

### 11.7. Filesystem, email và thời gian

Các năng lực này cần port khi core/use case cần chúng: `FileStorage`, `EmailSender`, `Clock`. Nhưng nếu một hàm chỉ biến đổi string, không cần port. Không tạo interface cho mọi API của Node chỉ để tránh import.

## 12. Kiểm tra import graph và module boundary tự động

Code review bằng mắt có thể bỏ sót import sai. Có thể thêm công cụ phân tích dependency để phát hiện:

- Domain import `infrastructure`, `adapters` hoặc framework.
- Application import package database/HTTP cụ thể.
- Module A import `internal` của module B.
- Circular dependency giữa các feature modules.
- Public barrel export nhầm implementation nội bộ.

Một số công cụ phổ biến gồm dependency-cruiser, Madge, ESLint import/boundary rules hoặc module graph do build system cung cấp. Cấu hình phụ thuộc stack và repo; ví dụ dưới đây chỉ minh họa ý tưởng, không phải cấu hình có thể copy nguyên vào mọi dự án.

### 12.1. Quy tắc kiến trúc mong muốn

```text
Allowed:
  domain      -> domain
  application -> domain, application ports
  adapters    -> application ports, domain contracts
  composition -> application, adapters
  presentation-> application public API

Forbidden:
  domain      -> adapters, infrastructure, HTTP framework, ORM
  application -> concrete database client, vendor SDK, HTTP request type
  feature A   -> feature B internal implementation
  adapter     -> composition root
  lower-level module -> importing its own caller
```

### 12.2. Pseudocode rule cho import graph

```js
const forbiddenRules = [
  {
    from: "src/**/domain/**",
    to: [
      "src/**/adapters/**",
      "src/**/infrastructure/**",
      "@prisma/client",
      "express",
      "stripe"
    ]
  },
  {
    from: "src/**/application/**",
    to: [
      "src/**/adapters/**",
      "@prisma/client",
      "express",
      "stripe"
    ]
  }
];

// Chuyển các quy tắc này thành cấu hình của công cụ
// dependency-cruiser / ESLint phù hợp với repo thực tế.
```

Không dùng một glob quá rộng rồi tắt hàng loạt rule vì false positives. Bắt đầu bằng **một vài ranh giới quan trọng**, chạy trên code hiện tại, phân loại vi phạm và thêm rule theo từng bước. Generated code, test fixture hoặc composition root có thể cần ngoại lệ rõ ràng.

### 12.3. Kiểm tra chu trình phụ thuộc

Một module cycle có thể khiến khởi tạo runtime khó dự đoán, test cần import theo thứ tự và thay đổi một module ảnh hưởng module kia. Hãy phân biệt:

- **Cycle ở file/import:** A import B, B import A.
- **Cycle ở package/module:** hai module phụ thuộc lẫn nhau qua nhiều file.
- **Cycle ở runtime service:** A gọi B, B gọi lại A qua callback/event.
- **Cycle ở domain concept:** hai aggregate cùng sở hữu dữ liệu hoặc policy không rõ.

Không phải mọi callback/event đều tạo import cycle. Cần xem cả **import graph** và **runtime dependency graph**.

## 13. Những lỗi thường gặp khi áp dụng DIP

### 13.1. Interface do provider sở hữu

Tạo interface ngay cạnh Prisma adapter rồi để domain import nó có thể không đảo ngược dependency. Port nên được đặt ở phía consumer hoặc contract độc lập được quản lý có chủ đích.

### 13.2. Port phản chiếu toàn bộ SDK

`PaymentPort` có 60 method và kiểu `Stripe.PaymentIntent` vẫn làm core biết provider. Thu nhỏ contract theo use case: authorize, capture, refund; map kiểu và lỗi ở adapter.

### 13.3. Tạo interface cho mọi hàm thuần

Một phép tính không có side effect có thể là function module-level. Interface và DI không tự làm code testable hơn; chúng tăng indirection nếu không có biến thể hoặc boundary thực.

### 13.4. Đưa framework vào qua type-only import

`import type { Request } from "express"` không tạo runtime dependency, nhưng vẫn tạo **compile-time dependency** và buộc core hiểu framework type. Nếu muốn boundary độc lập, đừng để type framework trong chữ ký core.

### 13.5. Dùng DI container ở trong domain

Domain gọi `container.resolve("InvoiceRepository")` là phụ thuộc ngược vào service locator/container. Tiêm qua constructor ở composition root giúp dependency rõ ràng và test dễ hơn.

### 13.6. Dùng global state thay cho dependency

`globalPrisma`, `currentTenant` hoặc `currentClock` làm phụ thuộc ẩn, gây test không độc lập và rủi ro concurrency. Truyền dependency/context rõ theo scope phù hợp.

### 13.7. Đẩy tất cả logic sang adapter

DIP không có nghĩa adapter quyết định thuế, eligibility hoặc trạng thái miền. Adapter **dịch giao thức và công nghệ**; domain/application vẫn sở hữu quy tắc. Nếu adapter chứa business policy, thay provider có thể làm thay đổi nghiệp vụ.

### 13.8. Đưa mọi thứ vào một interface “CommonService”

Interface rộng làm các module phụ thuộc vào nhiều khả năng không cần. Chia contract theo nhu cầu thật; tránh một abstraction toàn cục chứa DB, HTTP, clock, logging, cache và event.

### 13.9. Mapper bị biến thành domain policy

Mapper chuyển field/schema; nó không nên âm thầm quyết định miễn thuế, quyền hủy hay cách tính giá. Nếu chuyển đổi có ý nghĩa nghiệp vụ, đặt policy rõ và test riêng.

### 13.10. Quên xử lý lỗi ở boundary

Prisma unique violation, HTTP 409, Stripe decline và domain conflict là các kiểu lỗi khác nhau. Adapter/application mapping cần giữ nguyên ngữ nghĩa và không để exception vendor lọt vào domain contract.

## 14. Workflow refactoring từng bước

```mermaid
flowchart TD
  A["Tìm import hoặc kiểu framework ở tầng trong"] --> B["Xác định lý do nghiệp vụ và caller"]
  B --> C["Ghi contract hiện tại: input, output, lỗi, side effects"]
  C --> D{"Dependency là chi tiết ngoài?"}
  D -- "Không" --> E["Giữ hoặc ghi nhận trade-off"]
  D -- "Có" --> F["Xác định năng lực core cần"]
  F --> G["Định nghĩa port theo ngôn ngữ consumer"]
  G --> H["Tạo adapter implement port"]
  H --> I["Lắp dependency ở composition root"]
  I --> J["Test core với fake và adapter với contract"]
  J --> K["Kiểm tra import graph và API boundary"]
  K --> L{"Core không import detail và contract giữ?"}
  L -- "Không" --> M["Xem lại port, mapper hoặc owner"]
  M --> F
  L -- "Có" --> N["Chuyển caller và loại đường phụ thuộc cũ"]
```

### Bước 1 — Tìm dấu hiệu cụ thể

Tìm imports, type references, inheritance, global access và package dependencies từ domain/application tới ORM, framework hoặc SDK. Tìm cả re-export qua barrel và type-only imports.

### Bước 2 — Xác định consumer và nhu cầu thật

Hỏi use case cần **năng lực gì**: lưu snapshot, lấy thời gian, sinh ID, authorize payment hay publish event? Không bắt đầu bằng việc tạo interface giống provider.

### Bước 3 — Ghi hợp đồng hiện tại

Ghi input/output, validation, lỗi, thứ tự side effects, transaction, retry, idempotency và dữ liệu nhạy cảm. Một method repository có thể có semantics quan trọng hơn tên `save`.

### Bước 4 — Định nghĩa port nhỏ và thuộc phía trong

Chọn kiểu theo ngôn ngữ nghiệp vụ/application. Tránh đưa Prisma model, Express Request, SDK error hoặc broker message vào chữ ký.

### Bước 5 — Tạo adapter và mapper ở tầng ngoài

Adapter chịu trách nhiệm chuyển port sang công nghệ, map field và lỗi. Mapper tách domain model khỏi storage/API DTO. Giữ việc parse dữ liệu không tin cậy tại boundary.

### Bước 6 — Lắp ở composition root

Tạo concrete client, adapter và use case ở một nơi có quyền biết cả hai phía. Quản lý lifecycle và scope của client theo runtime; không để core tự khởi tạo provider.

### Bước 7 — Chuyển caller theo lát cắt nhỏ

Tạo use case mới dùng port, chuyển một controller/job, chạy test, rồi chuyển caller tiếp theo. Giữ compatibility adapter nếu public API hoặc rollout cần hỗ trợ hai phiên bản.

### Bước 8 — Kiểm thử theo từng boundary

- Core unit tests với fake port.
- Adapter contract/integration tests với database/SDK/broker test.
- HTTP controller tests cho parse, status và mapping lỗi.
- Architecture tests cho import direction và cycle.
- End-to-end tests cho một đường nghiệp vụ quan trọng.

### Bước 9 — Xóa dependency cũ sau khi không còn caller

Tìm reference thực tế, public package consumers và generated import. Không xóa port cũ chỉ vì controller chính đã chuyển; kiểm tra worker, cron, CLI và test helper.

### Bước 10 — Đánh giá lý do thay đổi trong tương lai

Đổi ORM, framework HTTP hoặc SDK: core có phải sửa không? Đổi policy thuế: adapter có phải sửa không? Nếu ranh giới đúng, mỗi loại thay đổi chủ yếu ảnh hưởng owner tương ứng, còn contract được giữ ổn định.

## 15. Các tình huống đặc biệt cần xử lý cẩn thận

### 15.1. Transaction cần bao trùm nhiều repository calls

Nếu use case cần lưu invoice, ghi ledger và tạo outbox record trong **một transaction**, không nên để từng adapter tự mở transaction riêng rồi giả định toàn bộ atomic. Có thể định nghĩa port kiểu `InvoiceUnitOfWork` hoặc transaction runner do application sở hữu, tùy kiến trúc. Contract phải làm rõ commit/rollback và retry; không đưa `Prisma.TransactionClient` vào domain.

### 15.2. Event publishing và transactional outbox

Domain có thể phát sinh domain event thuần dữ liệu; application/adapter quyết định lưu event vào outbox và gửi broker sau commit. Nếu domain gọi Kafka SDK trực tiếp, nó bị ràng buộc vào broker và có nguy cơ event được gửi trước khi transaction DB commit. Hãy xác định **event ownership, serialization, delivery guarantee và idempotency**.

### 15.3. Multi-tenancy và tenant context

Không dùng singleton mutable `currentTenantId` trong adapter hoặc policy. Tenant nên được xác thực tại boundary và truyền thành context có kiểu tới use case/port cần nó. Repository phải giới hạn query theo tenant; test không thể đọc dữ liệu tenant khác. Không mặc định mọi method cần tenant; chỉ truyền nơi contract yêu cầu.

### 15.4. Clock và thời gian có ý nghĩa nghiệp vụ

Thời gian lấy từ system clock là chi tiết runtime, nhưng **quy tắc thời gian** thuộc nghiệp vụ. Use case có thể inject Clock để test cutoff; domain method nhận instant rõ ràng. Nếu thời gian cần timezone/business calendar, dùng abstraction và type phù hợp, không rải `Date.now()` ở mọi class.

### 15.5. External service có lỗi và timeout

Port không nên lộ exception SDK. Adapter map lỗi vendor sang lỗi tích hợp/application có ý nghĩa: timeout, unavailable, declined, conflict. Use case quyết định retry/compensation theo contract. Không bắt domain catch mọi exception và trả false.

### 15.6. Read model và query side

Không phải mọi query cần dựng aggregate đầy đủ. Một query handler có thể dùng read repository/projection tối ưu cho màn hình, miễn contract thuộc application và adapter nằm ngoài. Đừng ép mọi query qua một generic CRUD repository hoặc import ORM model vào UI.

### 15.7. Domain model có thể dùng thư viện ngoài không?

Có thể, nhưng cần phân tích mức độ ổn định, license, security, runtime và kiểu bị lộ. Một thư viện Decimal có thể là dependency kỹ thuật được chấp nhận nếu nó không kéo ORM/framework vào. Nếu type của vendor lan vào mọi public domain contract, cân nhắc wrapper/value type nội bộ có lợi ích rõ ràng.

## 16. Bằng chứng và chỉ số đánh giá module boundary

| Tín hiệu | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Import từ domain tới adapter/framework | Hướng phụ thuộc tĩnh sai | Một số dependency thuần có thể hợp lý |
| Số package vendor trong chữ ký core | Mức rò type ngoài | Không đo được chất lượng contract một mình |
| Import cycle giữa modules | Ranh giới ownership có thể mờ | Một số cycle test/generated có thể là ngoại lệ |
| Số module import internal path của module khác | Public API bị bỏ qua | Cần xem lý do migration/tooling |
| Số use case test cần database thật | Core và adapter có thể đang dính | Có test cần DB hợp lệ; không phải tất cả đều sai |
| Số adapter implement một port | Mức thay thế thực tế | Không cần nhiều adapter để chứng minh DIP |
| Số lỗi vendor lọt vào core | Contract bị rò | Cần tracing và error mapping tests |
| Thời gian thay ORM/SDK ở thử nghiệm | Mức coupling công nghệ | Phải tính cả migration và vận hành |
| Số nơi đọc environment/global | Dependency ẩn | Một số bootstrap config là hợp lệ |
| Số contract test adapter | Mức bảo vệ tích hợp | Test có thể thiếu trường hợp production |
| Số điểm tạo client kết nối | Quản lý lifecycle và pooling | Không phải mọi client cần singleton |
| Số dòng interface/port | Không phải chỉ số chất lượng | Interface nhỏ nhưng sai contract vẫn xấu |

### 16.1. Các câu hỏi đánh giá trước/sau

- Có thể import và test domain mà không cài Express/Prisma không?
- Use case có thể chạy từ HTTP, queue và CLI mà không đổi chữ ký không?
- Đổi schema Prisma có chỉ ảnh hưởng adapter/migration không?
- Đổi response JSON có chỉ ảnh hưởng API mapper/controller/client contract không?
- Lỗi SDK có được map ở boundary không?
- Có còn import vòng hoặc import internal module khác không?
- Các port có phản ánh nhu cầu thực hay sao chép API vendor?
- Adapter có thực hiện transaction/lifecycle đúng contract không?

**Không dùng số interface hoặc số adapter làm KPI.** Mục tiêu là ranh giới rõ, dependency direction đúng và thay đổi công nghệ không buộc nghiệp vụ thay đổi theo.

## 17. Bài tập vận dụng

### Bài tập A — Use case nhận Express Request

`CreatePayment.execute(req: Request)` đọc body, user session và gọi gateway. Hãy chỉ ra dependency nào thuộc boundary và command nào use case thực sự cần.

*Gợi ý:* Controller xác thực/parse HTTP và lấy principal đã xác minh; use case nhận command với dữ liệu cần thiết và context quyền có kiểu. Không truyền nguyên Request.

### Bài tập B — Domain import Prisma model

`Invoice extends Prisma.Invoice` để có getter tiện lợi. Vì sao đây là rủi ro và có thể thay bằng cấu trúc nào?

*Gợi ý:* Domain bị gắn generated schema và lifecycle ORM. Dùng domain entity/value model riêng, mapper giữa persistence record và domain snapshot, repository port.

### Bài tập C — Interface phản chiếu vendor

Một `PaymentPort` có 45 method và trả `Stripe.PaymentIntent`. Interface này có đảo ngược dependency không?

*Gợi ý:* Chưa. Core vẫn phụ thuộc kiểu/khả năng vendor. Thu hẹp theo use case authorize/capture/refund và map kết quả/lỗi trong adapter.

### Bài tập D — Test cần database

Unit test policy thuế phải khởi động PostgreSQL vì class tự gọi Prisma để lấy rate. Có thể cải thiện thế nào?

*Gợi ý:* Tách phép tính thuần; nếu tax rate cần dữ liệu ngoài, định nghĩa port lấy context hoặc truyền context vào use case. Test policy với dữ liệu xác định; integration test adapter riêng.

### Bài tập E — Prisma đổi tên cột

Sau khi đổi cột `totalCents` thành `total_minor`, test application use case thất bại do không compile. Ranh giới nào có thể đang sai?

*Gợi ý:* Có thể core đang import generated Prisma type hoặc trả model storage. Mapper/repository adapter nên hấp thụ đổi schema; application contract giữ ngôn ngữ nội bộ.

### Bài tập F — Application service gọi repository và clock

Một reviewer cho rằng use case có hai dependency nên vi phạm Single Responsibility. Điều đó có đúng không?

*Gợi ý:* Không tự động. Nó có thể điều phối một workflow tạo hóa đơn. Xem lý do thay đổi và contract; hai dependency phục vụ cùng use case không đồng nghĩa hai trách nhiệm độc lập.

### Bài tập G — Port transaction

Use case cần lưu invoice và ledger atomically. Hai repository port tự mở transaction riêng. Vấn đề gì xảy ra?

*Gợi ý:* Không có bảo đảm atomic giữa hai lần ghi. Thiết kế unit-of-work/transaction port hoặc orchestration adapter có contract commit/rollback rõ, test integration. Không lộ Prisma transaction client vào core.

### Bài tập H — Event broker

Domain entity gọi `kafka.send` ngay khi đổi status. Tại sao có thể phát event sai thời điểm?

*Gợi ý:* Có thể event được gửi trước commit DB hoặc gửi dù transaction rollback. Tách domain event/outbox và adapter broker, xác định delivery/idempotency contract.

### Bài tập I — Type-only import

Domain chỉ dùng `import type { Request } from "express"`, không gọi Express runtime. Đã độc lập framework chưa?

*Gợi ý:* Chưa hoàn toàn; type import vẫn tạo compile-time dependency và buộc caller hiểu framework type. Dùng command/port nội bộ.

### Bài tập J — Một interface cho mỗi hàm

Team tạo interface cho `add(a, b)` và inject vào mọi class. Lợi ích/rủi ro là gì?

*Gợi ý:* Nếu là phép tính thuần ổn định, function thường đủ. Interface chỉ hợp lý khi có ranh giới/biến thể/test seam thực. Đừng tăng indirection không có lý do.

### Bài tập K — Multi-tenant singleton

Repository adapter lưu `currentTenantId` trong field singleton rồi thay mỗi request. Hai request đồng thời có thể gây gì?

*Gợi ý:* Tenant context bị ghi đè và query có thể lộ dữ liệu chéo. Truyền tenant đã xác thực qua method/context theo request; test concurrency/isolation.

### Bài tập L — Kiểm tra import graph

Một module Billing import `orders/internal/order-table` vì public API chưa có query cần thiết. Nên làm gì?

*Gợi ý:* Xác định contract Billing thực sự cần; bổ sung public query port/API ở Orders hoặc adapter phù hợp. Không mở toàn bộ internal model và không tạo shared package chung tùy tiện.

### Phiếu review ranh giới phụ thuộc

```text
Module/use case:          CreateInvoiceUseCase
Dependency đáng ngờ:      PrismaClient, Express Request, SDK, process.env
Tầng sở hữu contract:     Application/domain theo năng lực cần dùng
Năng lực core cần:        Save invoice, generate ID, read clock
Port đề xuất:             InvoiceRepository, IdGenerator, Clock
Adapter ngoài:            PrismaInvoiceRepository, UUID, SystemClock
HTTP boundary:            Parse request -> command -> use case -> response
Domain rule:              Subtotal, tax rounding, total
Storage contract:         Mapping, precision, transaction, unique errors
API contract:             Request validation, status, JSON field mapping
Runtime concerns:         Client lifecycle, pooling, shutdown
Rủi ro:                   Import cycle, vendor type leakage, global state
Test core:                Fake ports, expected values, error order
Test adapter:             DB/SDK contract, mapping, rollback, retry
Architecture check:       Core không import adapters/framework cụ thể
Tiêu chí thành công:      Detail đổi mà core contract không đổi
```

## Ghi nhớ

**Nhận diện tầng bên trong phụ thuộc trực tiếp vào chi tiết bên ngoài bằng hướng import, kiểu trong chữ ký và lý do thay đổi.** Domain/application nên diễn đạt nhu cầu bằng ngôn ngữ nghiệp vụ và contract do phía cần năng lực sở hữu; ORM, HTTP framework, SDK, clock hệ thống và broker được kết nối qua **adapter** ở tầng ngoài. Dùng **Dependency Inversion** và ports/adapters để bảo vệ core, nhưng không tạo interface chỉ để bọc từng hàm hoặc sao chép toàn bộ API vendor. Giữ mapper, error mapping, transaction và lifecycle ở đúng boundary; kiểm thử core bằng fake, adapter bằng contract/integration tests và import graph bằng rule kiến trúc. Kết quả tốt là **nghiệp vụ có thể được kiểm tra và thay đổi độc lập với framework/storage/provider, trong khi hợp đồng và side effects vẫn đúng**.
