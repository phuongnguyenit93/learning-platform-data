# Phát hiện phụ thuộc vòng giữa lớp, gói và mô-đun

## Mục tiêu bài học

Trong chương **Ranh giới mô-đun (Module Boundaries)**, một dấu hiệu thiết kế cần chú ý là **phụ thuộc vòng**: thành phần A cần B, trong khi B lại cần A, trực tiếp hoặc thông qua một chuỗi thành phần khác. Ví dụ, `EnrollmentService` gọi `PaymentService` để thu phí, còn `PaymentService` lại gọi ngược `EnrollmentService` để đọc hoặc đổi trạng thái ghi danh. Khi hai gói cùng import lẫn nhau, việc thay đổi, kiểm thử, khởi tạo và triển khai chúng có thể trở nên khó dự đoán.

Phụ thuộc vòng có thể xuất hiện ở nhiều mức:

- **Lớp:** hai class tham chiếu hoặc gọi nhau theo hướng phụ thuộc.
- **Gói:** các package import API hoặc kiểu dữ liệu của nhau.
- **Mô-đun:** hai feature/module cùng cần nội bộ của nhau, làm ranh giới kiến trúc không còn độc lập.

Không phải mọi quan hệ hai chiều trong dữ liệu đều là phụ thuộc kiến trúc xấu. Hai entity có thể tham chiếu nhau trong một mô hình domain; một module có thể phát event mà module khác phản hồi. Điều cần điều tra là **hướng phụ thuộc, quyền sở hữu, vòng đời và lý do thay đổi**. Một đồ thị import có chu trình, một call stack đệ quy và một luồng event phản hồi là ba hiện tượng liên quan nhưng không đồng nhất.

Bài học này thuộc module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để đánh giá trách nhiệm và khả năng bảo trì bằng ngữ cảnh, test và chỉ số. Với phụ thuộc vòng, ta sẽ học cách lập đồ thị, tìm thành phần liên thông mạnh, xác định chu trình gây rủi ro và chọn kỹ thuật refactoring phù hợp.

Sau bài học, bạn có thể:

- Phân biệt phụ thuộc vòng ở cấp class, package, module với quan hệ dữ liệu hai chiều và đệ quy có chủ đích.
- Chuyển các import, lời gọi API và phụ thuộc runtime thành **đồ thị có hướng** để tìm chu trình.
- Đọc kết quả SCC (Strongly Connected Components) và xác định nhóm thành phần không thể tách thành thứ tự phụ thuộc dạng DAG.
- Phân biệt type-only dependency với runtime dependency, đồng thời nhận ra giới hạn của công cụ phân tích tĩnh.
- Kiểm chứng tác động qua build, module initialization, test setup, thay đổi lan truyền, deploy và quyền sở hữu nghiệp vụ.
- Chọn giữa **Move Method, Extract Interface/Port, Dependency Inversion, Mediator/Application Service, Domain Event, Composition** hoặc giữ quan hệ hai chiều khi nó có ý nghĩa.
- Thiết kế architecture test để ngăn chu trình mới và contract/integration test để bảo vệ hành vi sau refactoring.
- Trình bày quyết định dựa trên bằng chứng, không chỉ dựa vào số lượng import hoặc một cảnh báo từ công cụ.

## 1. Phụ thuộc vòng là gì?

Một phụ thuộc được biểu diễn bằng mũi tên có hướng: A phụ thuộc B nếu A cần B để biên dịch, khởi tạo hoặc thực hiện trách nhiệm của mình.

Ví dụ:

```text
EnrollmentService ───────► PaymentService
PaymentService    ───────► EnrollmentService
```

Ta có chu trình:

\[
EnrollmentService \rightarrow PaymentService \rightarrow EnrollmentService
\]

Nếu một thành phần khác nằm giữa:

```text
CourseModule → EnrollmentModule → BillingModule → CourseModule
```

thì đây vẫn là phụ thuộc vòng, dù không có cặp file nào import trực tiếp nhau theo hai hướng.

### Một chu trình không nhất thiết là vòng lặp thực thi

Cần phân biệt:

| Hiện tượng | Điều xảy ra | Rủi ro chính |
| --- | --- | --- |
| **Dependency cycle** | A cần B, B cần A qua import, type, API hoặc runtime reference | Coupling, build order, initialization, thay đổi lan truyền |
| **Call cycle / recursion** | A gọi B, B gọi lại A trong lúc chạy | Đệ quy không dừng, stack overflow, luồng điều khiển khó hiểu |
| **Object reference cycle** | Object A giữ tham chiếu B, B giữ tham chiếu A | Lifecycle, serialization, ownership; không tự động gây memory leak |
| **Event feedback cycle** | Event từ A khiến B phát event khác rồi kích hoạt lại A | Xử lý lặp, side effect trùng, retry không an toàn |
| **Data relationship cycle** | Hai entity có quan hệ hai chiều trong domain | Đồng bộ state, persistence mapping, aggregate boundary |

Một package có thể import vòng nhưng không tạo call recursion. Ngược lại, hai service không import nhau trực tiếp vẫn có thể tạo feedback loop qua message broker. **Phải gọi đúng tên vấn đề trước khi chọn cách sửa.**

## 2. Ba mức phụ thuộc cần kiểm tra

### 2.1. Cấp lớp (class-level)

Hai class có thể phụ thuộc nhau qua:

- Constructor nhận class kia.
- Field giữ reference tới class kia.
- Method gọi method của class kia.
- Callback, listener hoặc function được truyền ngược lại.
- Static method hoặc singleton được gọi từ cả hai phía.
- Subclass và base class tham chiếu ngược qua protected API hoặc helper.

Ví dụ:

```ts
class Enrollment {
  constructor(
    readonly id: string,
    private readonly payment: Payment
  ) {}

  confirm(): void {
    this.payment.capture(this);
  }

  markPaid(): void {
    // Ví dụ rút gọn: cập nhật trạng thái thanh toán của ghi danh.
  }
}

class Payment {
  capture(enrollment: Enrollment): void {
    // Payment biết trực tiếp class Enrollment.
    enrollment.markPaid();
  }
}
```

`Enrollment` giữ `Payment`, đồng thời `Payment` nhận `Enrollment` và gọi ngược lại. Hai lớp đang chia sẻ trách nhiệm về việc xác nhận và ghi nhận thanh toán.

### 2.2. Cấp gói (package-level)

Một package có thể gồm nhiều file, và chu trình chỉ xuất hiện khi tổng hợp tất cả import:

```text
packages/enrollment/
  EnrollmentService.ts ─────► packages/payment/

packages/payment/
  PaymentService.ts ────────► packages/enrollment/
```

Nếu chỉ đọc từng file, có thể thấy các import nhỏ và hợp lý. Nhưng khi nhìn ở cấp package, hai package không còn có thể được thay đổi độc lập.

### 2.3. Cấp mô-đun (module-level)

Ở cấp kiến trúc, các feature/module có thể tạo chu trình:

```mermaid
flowchart LR
    C["CourseModule"] --> E["EnrollmentModule"]
    E --> B["BillingModule"]
    B --> C
```

Một module có thể chứa nhiều package và class. Chu trình module thường nghiêm trọng hơn vì ảnh hưởng đến:

- Quyền sở hữu nghiệp vụ.
- Biên build và release.
- Tổ chức team.
- Dependency injection và cấu hình runtime.
- Khả năng thay một module bằng adapter hoặc triển khai độc lập.

**Không nên kết luận mức độ nghiêm trọng chỉ từ số lượng node.** Chu trình hai class có thể chỉ là một quan hệ hợp lệ trong aggregate; chu trình hai module có thể phá vỡ ranh giới deploy hoặc quyền sở hữu dữ liệu.

## 3. Mô hình hóa dependency bằng đồ thị có hướng

Để phát hiện chu trình, chuyển các thành phần thành **node** và các quan hệ phụ thuộc thành **edge**.

- Node có thể là class, file, package, module hoặc service.
- Edge `A → B` có nghĩa A cần B.
- Một chu trình tồn tại nếu có đường đi từ A quay trở lại A.
- Self-loop là một node phụ thuộc chính nó qua một quan hệ được công cụ ghi nhận.

Ví dụ:

```mermaid
flowchart LR
    A["Enrollment"] --> B["Payment"]
    B --> C["BillingPolicy"]
    C --> A
```

Ở đây không có cặp A/B import trực tiếp hai chiều, nhưng ba node tạo thành một chu trình.

### Đồ thị phụ thuộc không phải sơ đồ gọi hàm

Một cạnh có thể xuất hiện vì:

- Import type hoặc value.
- Khai báo interface kế thừa một interface khác.
- Constructor injection.
- Dùng một public API.
- Đọc cấu hình hoặc service locator.
- Đăng ký handler qua tên chuỗi.
- Publish/subscribe event.
- Gọi qua HTTP, RPC hoặc message broker.

Các công cụ phân tích import thường chỉ thấy một phần của những quan hệ này. Khi lập đồ thị, cần ghi rõ **loại edge** để không gộp mọi dependency thành một loại duy nhất.

### Ví dụ bảng edge

| Nguồn | Đích | Loại phụ thuộc | Bằng chứng |
| --- | --- | --- | --- |
| EnrollmentApplication | PaymentPort | Compile-time interface | Import type/interface |
| PaymentAdapter | PaymentProviderSDK | Runtime implementation | Import value |
| CompositionRoot | EnrollmentApplication | Construction | Khởi tạo object |
| PaymentAdapter | EnrollmentApplication | Không nên có trong thiết kế mục tiêu | Import ngược cần điều tra |
| EnrollmentHandler | EnrollmentConfirmed event | Event contract | Publish event |

Bảng này giúp phân biệt **phụ thuộc cần có** với **phụ thuộc sai hướng**.

## 4. Tìm chu trình và thành phần liên thông mạnh

Một nhóm node là **strongly connected component (SCC)** nếu từ mỗi node trong nhóm đều có đường đi tới mọi node còn lại. Một SCC có từ hai node trở lên thể hiện một nhóm phụ thuộc vòng; một node đơn lẻ cũng có chu trình nếu có self-loop.

Ví dụ:

```mermaid
flowchart LR
    subgraph SCC["Một SCC: không thể sắp thứ tự thành DAG bên trong"]
      A["Enrollment"] --> B["Payment"]
      B --> C["Billing"]
      C --> A
    end
    D["Reporting"] --> A
```

`Reporting` phụ thuộc vào SCC nhưng không có đường quay lại `Reporting`, nên nó không thuộc SCC đó.

### Vì sao SCC hữu ích?

Một báo cáo “có cycle” thường liệt kê một đường đi. SCC cho biết **nhóm thành phần liên kết vòng thực sự**, giúp xác định phạm vi cần xem xét. Một SCC có thể chứa nhiều chu trình khác nhau; sửa một edge có thể phá nhiều chu trình cùng lúc.

### Thuật toán

Các thuật toán Tarjan hoặc Kosaraju có thể tìm SCC trong thời gian:

\[
O(V + E)
\]

trong đó:

- `V`: số node.
- `E`: số edge.

Độ phức tạp này phù hợp với đồ thị dependency lớn. Tuy vậy, **kết quả thuật toán chỉ chính xác theo đồ thị đầu vào**. Nếu đồ thị thiếu dynamic import, runtime registry hoặc event dependency, SCC không thể phát hiện các chu trình đó.

## 5. Ví dụ xuyên suốt: ghi danh và thanh toán

Một nền tảng học trực tuyến có use case xác nhận ghi danh sau khi thu phí. Quy tắc minh họa:

1. Chỉ ghi danh ở trạng thái `PENDING` mới được xác nhận.
2. Hệ thống cần kiểm tra số tiền và loại tiền theo hợp đồng.
3. Giao dịch thanh toán phải có idempotency key để retry không thu tiền hai lần.
4. Chỉ sau khi xác nhận kết quả thanh toán hợp lệ, ghi danh mới chuyển sang `CONFIRMED`.
5. Lỗi thanh toán không được giả thành thành công.
6. Trạng thái thanh toán và ghi danh phải được đồng bộ theo cơ chế consistency đã chọn.
7. Các thao tác ghi dữ liệu có thể thất bại từng phần; phải xác định transaction hoặc quy trình bù trừ.

Đây là ví dụ kiến trúc để học, không phải chính sách thanh toán thực tế.

### 5.1. Thiết kế có phụ thuộc vòng

```ts
// enrollment/enrollment-service.ts
import { PaymentService } from "../payment/payment-service";

export class EnrollmentService {
  constructor(
    private readonly paymentService: PaymentService
  ) {}

  async confirm(enrollmentId: string): Promise<void> {
    const enrollment = await this.load(enrollmentId);

    await this.paymentService.capture(enrollment);

    await this.markConfirmed(enrollmentId);
  }

  async markPaid(enrollmentId: string): Promise<void> {
    await this.markConfirmed(enrollmentId);
  }

  private async load(id: string) {
    // Đọc dữ liệu ghi danh.
    return { id, amountVnd: 250_000 };
  }

  private async markConfirmed(id: string): Promise<void> {
    // Cập nhật trạng thái ghi danh.
  }
}
```

```ts
// payment/payment-service.ts
import { EnrollmentService } from "../enrollment/enrollment-service";

export class PaymentService {
  constructor(
    private readonly enrollmentService: EnrollmentService
  ) {}

  async capture(
    enrollment: { id: string; amountVnd: number }
  ): Promise<void> {
    // Gọi cổng thanh toán, lược bớt.
    await this.enrollmentService.markPaid(enrollment.id);
  }
}
```

`EnrollmentService` import `PaymentService`; `PaymentService` lại import `EnrollmentService`. Hơn nữa, cả hai đang có khả năng thay đổi trạng thái ghi danh:

- `EnrollmentService.confirm()` gọi capture rồi tự đánh dấu confirmed.
- `PaymentService.capture()` lại gọi `markPaid()` để đổi trạng thái.

Có nguy cơ **hai nơi cùng sở hữu một chuyển trạng thái**, đồng thời trình tự thực thi không rõ: `markPaid()` có thể chạy trước khi `confirm()` tiếp tục `markConfirmed()` lần nữa.

Đoạn code chỉ minh họa chu trình và trách nhiệm chồng lấn. Nó không phải cách xử lý thanh toán an toàn.

### 5.2. Điều gì làm chu trình đáng lo?

- Đổi trạng thái Enrollment có thể buộc sửa PaymentService.
- Đổi quy tắc thanh toán có thể buộc sửa EnrollmentService.
- Unit test của mỗi service cần mock hoặc khởi tạo service còn lại.
- Dependency injection container có thể gặp vòng khởi tạo.
- Khó xác định nơi chịu trách nhiệm cho retry, idempotency và lỗi một phần.
- Một thay đổi nhỏ có thể làm cả hai module phải release cùng lúc.

**Số import không phải nguyên nhân duy nhất.** Cốt lõi là Payment cần hiểu và điều khiển nội bộ Enrollment, trong khi Enrollment cũng phụ thuộc implementation cụ thể của Payment.

## 6. Xác định quyền sở hữu trước khi phá vòng

Trước khi refactor, hãy trả lời:

- Ai sở hữu **vòng đời ghi danh**?
- Ai sở hữu **giao dịch thanh toán**?
- Ai quyết định một giao dịch thanh toán đã đủ điều kiện để ghi danh được xác nhận?
- Ai sở hữu idempotency key và trạng thái retry?
- Nếu thanh toán thành công nhưng cập nhật ghi danh thất bại, ai xử lý?
- Nếu ghi danh bị hủy trong lúc thanh toán đang xử lý, hợp đồng cần gì?
- Hai thao tác có thể nằm trong cùng một database transaction không?

Một bảng trách nhiệm minh họa:

| Năng lực | Chủ sở hữu phù hợp | Không nên bị chia đôi |
| --- | --- | --- |
| Trạng thái PENDING/CONFIRMED/CANCELLED | Enrollment domain | Payment không tự sửa field nội bộ |
| Capture/refund và trạng thái giao dịch | Payment domain | Enrollment không biết SDK/giao thức vendor |
| Quyết định use case xác nhận ghi danh | Application workflow | Không để hai service cùng hoàn tất transition |
| Lưu dữ liệu và transaction | Persistence/unit of work | Không giả định hai DB cùng atomic |
| Retry/idempotency của capture | Payment boundary | Không retry bằng cách tạo giao dịch mới vô điều kiện |

Một chu trình có thể được phá bằng cách **đặt workflow ở tầng điều phối**, để mỗi domain chỉ công bố hành vi có nghĩa của mình.

## 7. Refactoring bằng Application Service làm điểm điều phối

Một phương án là để application service điều phối cả hai module. Hai module không gọi ngược nhau; chúng chỉ cung cấp capability cần thiết.

### 7.1. Port được định nghĩa theo nhu cầu của caller

```ts
// application/ports/payment-gateway.ts
export type CapturePayment = Readonly<{
  enrollmentId: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

export type PaymentResult =
  | Readonly<{
      status: "CAPTURED";
      paymentId: string;
    }>
  | Readonly<{
      status: "DECLINED";
      reason: string;
    }>;

export interface PaymentGateway {
  capture(command: CapturePayment): Promise<PaymentResult>;
}
```

Port mô tả điều use case cần: gửi một yêu cầu capture với thông tin rõ ràng và nhận kết quả có kiểu. Nó không phơi bày SDK của nhà cung cấp.

### 7.2. Enrollment domain giữ quyền đổi trạng thái của chính nó

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

class Enrollment {
  constructor(
    readonly id: string,
    readonly amountVnd: number,
    private status: EnrollmentStatus
  ) {}

  getStatus(): EnrollmentStatus {
    return this.status;
  }

  confirmAfterPayment(): void {
    if (this.status !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "CONFIRMED";
  }
}
```

Method `confirmAfterPayment()` bảo vệ transition nội bộ. Caller không được tự sửa `status` bằng setter công khai.

### 7.3. Application workflow điều phối

```ts
interface EnrollmentRepository {
  findById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

class ConfirmEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly payments: PaymentGateway
  ) {}

  async execute(
    enrollmentId: string,
    idempotencyKey: string
  ): Promise<void> {
    const enrollment = await this.enrollments.findById(
      enrollmentId
    );

    if (enrollment === null) {
      throw new Error("ENROLLMENT_NOT_FOUND");
    }

    if (enrollment.getStatus() !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    const payment = await this.payments.capture({
      enrollmentId: enrollment.id,
      amountVnd: enrollment.amountVnd,
      idempotencyKey
    });

    if (payment.status !== "CAPTURED") {
      throw new Error("PAYMENT_DECLINED");
    }

    enrollment.confirmAfterPayment();
    await this.enrollments.save(enrollment);
  }
}
```

Ở đây:

- Application workflow biết cả hai capability vì nó sở hữu **use case phối hợp**.
- Enrollment không import PaymentService.
- Payment adapter không import EnrollmentService.
- Payment nhận một command có dữ liệu cần thiết, không nhận toàn bộ object Enrollment.
- Chỉ một nơi điều phối thứ tự các bước.

**Giới hạn quan trọng:** đoạn code này vẫn chưa giải quyết trường hợp capture thành công nhưng `save(enrollment)` thất bại. Idempotency key giúp retry capture an toàn theo contract của gateway, nhưng không tự làm hai hệ thống atomic. Production cần transaction phù hợp, trạng thái trung gian, outbox/saga hoặc quy trình đối soát/bù trừ tùy kiến trúc.

## 8. Composition Root: nơi lắp ráp implementation

Dependency direction sau refactor:

```mermaid
flowchart TD
    APP["ConfirmEnrollment<br/>Application use case"] --> REPO["EnrollmentRepository<br/>Port"]
    APP --> PORT["PaymentGateway<br/>Port"]
    SQL["SqlEnrollmentRepository<br/>Adapter"] -.implements.-> REPO
    VENDOR["VendorPaymentAdapter<br/>Adapter"] -.implements.-> PORT
    ROOT["Composition Root"] --> APP
    ROOT --> SQL
    ROOT --> VENDOR
```

Composition Root có thể import implementation cụ thể và lắp dependency. Đây là **điểm hội tụ có chủ đích**; không nên để các module nghiệp vụ import ngược Composition Root.

Ví dụ:

```ts
const enrollmentRepository = new SqlEnrollmentRepository(db);
const paymentGateway = new VendorPaymentAdapter(paymentSdk);

const confirmEnrollment = new ConfirmEnrollment(
  enrollmentRepository,
  paymentGateway
);
```

Nếu dùng dependency injection container, container vẫn cần được kiểm tra để tránh cấu hình vòng. Việc chuyển import cycle thành service locator cycle không giải quyết vấn đề ownership.

## 9. Dependency Inversion: phụ thuộc vào abstraction đúng chỗ

**Dependency Inversion Principle (DIP)** giúp đảo hướng phụ thuộc khi module nghiệp vụ cấp cao cần capability từ hạ tầng hoặc module khác.

Trước:

```text
EnrollmentModule ─────► PaymentImplementation
PaymentModule    ─────► EnrollmentImplementation
```

Sau:

```text
EnrollmentApplication ─────► PaymentPort
PaymentAdapter         ─────► PaymentPort
CompositionRoot        ─────► EnrollmentApplication
CompositionRoot        ─────► PaymentAdapter
```

Hai phía phụ thuộc vào hợp đồng ổn định do use case cần. Implementation chi tiết có thể thay mà không buộc Enrollment biết vendor.

### Đặt interface ở đâu?

Không phải lúc nào cũng cần một package `common` chứa tất cả interface. Port nên nằm gần **consumer sở hữu nhu cầu** hoặc trong một contract module ổn định được quản lý rõ.

Nếu đặt `PaymentPort` trong PaymentModule nhưng Enrollment phải import PaymentModule để dùng nó, dependency graph có thể vẫn phản ánh hướng không mong muốn. Nếu cả hai import một `shared` package chứa mọi kiểu, package đó có thể trở thành **God Module**.

Hãy hỏi:

- Ai cần capability này?
- Ai định nghĩa ý nghĩa của request/result?
- Ai chịu trách nhiệm version và compatibility?
- Port có chứa domain type không thuộc quyền sở hữu của consumer không?
- Có tạo dependency ngược qua type hoặc helper không?

## 10. Tách interface không đủ nếu runtime vẫn gọi ngược

Một chu trình có thể biến mất khỏi import graph nhưng vẫn còn trong runtime:

```ts
interface EnrollmentLookup {
  findStatus(id: string): Promise<string>;
}

class PaymentService {
  constructor(private readonly lookup: EnrollmentLookup) {}

  async capture(id: string): Promise<void> {
    const status = await this.lookup.findStatus(id);
    // ...
  }
}
```

Nếu `EnrollmentLookup` được triển khai bằng một adapter gọi lại `EnrollmentService`, thì **runtime dependency vẫn có thể quay về Enrollment**. Điều này không nhất thiết sai nếu contract và ownership rõ, nhưng nó không còn là một hệ thống hoàn toàn tách rời.

Phải phân biệt:

- **Compile-time cycle:** import/interface phụ thuộc vòng.
- **Runtime object graph cycle:** object được inject tạo thành vòng.
- **Call-flow cycle:** trong một use case, lời gọi quay lại thành phần ban đầu.
- **Business workflow cycle:** trạng thái/event quay lại kích hoạt bước trước.

Một port có thể loại bỏ compile-time cycle mà vẫn có runtime call path cần review. **Đừng tuyên bố đã phá mọi dependency chỉ vì import không còn vòng.**

## 11. Domain Event: tách module bằng thông điệp có ý nghĩa

Một lựa chọn khác là phát sự kiện khi thanh toán hoàn tất:

```ts
type PaymentCaptured = Readonly<{
  eventId: string;
  paymentId: string;
  enrollmentId: string;
  occurredAtUtcMs: number;
}>;

interface EventPublisher {
  publish(event: PaymentCaptured): Promise<void>;
}
```

Payment module phát `PaymentCaptured`; Enrollment module đăng ký handler để cập nhật trạng thái. Payment không cần import Enrollment.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant P as Payment Module
    participant B as Event Bus
    participant E as Enrollment Module
    P->>B: PaymentCaptured
    B->>E: Deliver event
    E->>E: Validate transition and update enrollment
```

### Điều kiện để event không trở thành một chu trình mới

- Event có tên thể hiện **sự kiện đã xảy ra**, không phải lệnh mơ hồ.
- Consumer xử lý idempotent theo `eventId` hoặc khóa nghiệp vụ phù hợp.
- Có chiến lược retry và dead-letter.
- Có correlation ID để theo dõi workflow.
- Không để handler phát lại cùng event khiến chính nó xử lý mãi.
- Có cơ chế lưu event và thay đổi trạng thái nhất quán, ví dụ transactional outbox khi phù hợp.
- Xác định rõ eventual consistency có chấp nhận được không.

Domain event giảm coupling trực tiếp nhưng **tăng độ trễ và độ phức tạp quan sát**. Nếu use case cần kết quả đồng bộ ngay, application service gọi port có thể phù hợp hơn.

## 12. Không nhầm event cycle với dependency cycle

Ví dụ:

```text
EnrollmentConfirmed
   ↓
NotificationRequested
   ↓
DeliveryFailed
   ↓
NotificationRetryRequested
   ↓
NotificationRequested
```

Đây có thể là một retry workflow hợp lệ nếu có giới hạn, idempotency và trạng thái rõ. Nhưng nếu `DeliveryFailed` liên tục tạo `NotificationRequested` mà không có điều kiện dừng, nó thành **feedback loop**.

Cần kiểm:

- Event nào là fact, event nào là command?
- Có consumer tạo event mới trùng nghĩa với event trước không?
- Có correlation/causation ID?
- Có giới hạn retry và backoff?
- Một event có thể được giao nhiều lần không?
- Handler có side effect lặp không?
- Có thể phát hiện loop qua metric và trace không?

Đồ thị import có thể không chứa chu trình, nhưng hệ thống vẫn có thể lặp công việc ở runtime. **Công cụ graph tĩnh không thay thế kiểm thử workflow.**

## 13. Cấp package: tìm chu trình bị che bởi barrel export

Trong TypeScript, barrel file `index.ts` thường re-export nhiều thành phần. Điều này tiện cho caller, nhưng có thể che dependency vòng.

Ví dụ:

```ts
// enrollment/index.ts
export { EnrollmentService } from "./enrollment-service";
export type { Enrollment } from "./enrollment";
export { PaymentSummary } from "../payment";
```

```ts
// payment/index.ts
export { PaymentService } from "./payment-service";
export type { PaymentReceipt } from "./payment";
export { EnrollmentStatus } from "../enrollment";
```

Caller import từ barrel tưởng rằng đang dùng API công khai. Nhưng nếu barrel của Enrollment re-export Payment và barrel của Payment re-export Enrollment, package graph có thể tạo chu trình khó thấy.

### Cách điều tra

- Tìm import trực tiếp và import qua `index.ts`.
- Xem `export *` có kéo dependency ngược không.
- Tách type contract ra file/package có ownership rõ.
- Tránh package A import barrel package B khi chỉ cần một type nhỏ.
- Kiểm tra module initialization nếu barrel re-export runtime value.
- Không thay mọi barrel bằng deep import tùy tiện nếu điều đó phá public API.

**Barrel export không tự gây cycle**; vấn đề là dependency graph thật được tạo bởi các re-export và import phía sau.

## 14. Type-only import và runtime import trong TypeScript

TypeScript cho phép:

```ts
import type { EnrollmentSummary } from "./enrollment-types";
```

`import type` được xóa khỏi JavaScript output, nên thường tránh một runtime import edge. Nhưng nó vẫn tạo **quan hệ phụ thuộc ở mức type/build/tooling** và có thể phản ánh hai module biết cấu trúc nội bộ của nhau.

So sánh:

```ts
import type { Enrollment } from "../enrollment/enrollment";
import { PaymentStatus } from "../payment/payment-status";
```

- Import type chỉ phục vụ kiểm tra kiểu.
- Import value có thể tạo runtime dependency.
- Re-export, decorator metadata, reflection và cấu hình compiler có thể làm runtime dependency phức tạp hơn.
- Một type-only cycle có thể ít nguy cơ initialization hơn, nhưng vẫn gây coupling, khó tổ chức package hoặc khó build theo boundary.

Không nên chuyển tất cả import thành `import type` để “xóa cycle” mà chưa kiểm kiến trúc. Nếu Payment cần biết toàn bộ `Enrollment` chỉ để đọc hai field, có thể contract đang quá rộng; một command DTO nhỏ có thể phù hợp hơn.

## 15. Cấp mô-đun: kiểm tra hướng phụ thuộc theo layer

Một kiến trúc phân lớp thường đặt quy tắc phụ thuộc, ví dụ:

```mermaid
flowchart TD
    UI["Presentation"] --> APP["Application"]
    APP --> DOMAIN["Domain"]
    INFRA["Infrastructure"] --> APPPORT["Application Ports"]
    INFRA --> DOMAIN
```

Sơ đồ chỉ minh họa một cách tổ chức. Điểm quan trọng là **hướng phụ thuộc được quy định rõ**. Ví dụ, domain không nên import controller hoặc SDK database chỉ để dùng một helper.

Nếu dependency graph có:

```text
Domain → Infrastructure → Application → Domain
```

thì đã có chu trình ở mức module/layer. Ngay cả khi từng import đều hợp lệ với compiler, kiến trúc có thể đã đảo lộn.

### Câu hỏi khi review layer

- Domain có import UI, framework hoặc infrastructure không?
- Application có phụ thuộc adapter cụ thể thay vì port không?
- Infrastructure có chứa rule nghiệp vụ vì domain gọi ngược nó không?
- Một module có gọi trực tiếp private helper của module khác không?
- Có package `shared` mà cả domain và infrastructure cùng phụ thuộc quá rộng không?
- Composition root có nằm ở outermost layer và chỉ lắp ráp dependency không?

Một dependency graph dạng DAG cho phép sắp thứ tự build và hiểu hướng phụ thuộc. **Không phải mọi kiến trúc đều bắt buộc một DAG toàn cục**; cần xác định boundary nào phải acyclic theo quy ước của hệ thống.

## 16. Cách phát hiện bằng đọc code và tìm kiếm

Bắt đầu từ các dấu hiệu cụ thể:

- `import` từ package/module đang import ngược.
- Constructor nhận service thuộc module gọi ngược lại.
- Interface đặt ở package implementation thay vì phía consumer.
- `index.ts` re-export chéo.
- Service locator hoặc DI token tham chiếu hai module.
- Handler/event listener gọi lại module phát event.
- Callback được truyền qua nhiều lớp để truy cập nội bộ.
- `instanceof`/type guard ở nhiều caller để xử lý mapping vòng.

Một số lệnh tìm kiếm minh họa trong repository TypeScript:

```bash
rg -n "from ['\"]\.\./(enrollment|payment)" src
rg -n "import\(['\"]" src
rg -n "export \* from" src
rg -n "new (EnrollmentService|PaymentService)" src
```

Các lệnh chỉ là ví dụ, cần điều chỉnh đường dẫn và cú pháp theo repository thực tế. **Tìm kiếm chuỗi không tự dựng được dependency graph**: alias, path mapping, package exports, generated code và dynamic resolution có thể không hiện đầy đủ.

## 17. Dùng công cụ phân tích dependency

Có thể dùng công cụ phù hợp với ngôn ngữ và build system để:

- Liệt kê dependency giữa file/package.
- Tìm cycle và SCC.
- Kiểm tra dependency rule theo layer.
- Xuất graph để review.
- Đặt CI rule ngăn chu trình mới.
- Phân biệt runtime import và type-only import nếu công cụ hỗ trợ.

Ví dụ hệ sinh thái JavaScript/TypeScript có thể cân nhắc công cụ như dependency-cruiser hoặc Madge; monorepo có thể dùng rule/module boundary của build system. Chọn theo độ chính xác, cấu hình alias và khả năng tích hợp của repository.

### Đọc báo cáo công cụ cẩn thận

Một cảnh báo có thể đến từ:

- Import type-only.
- Barrel re-export.
- Test helper chỉ tồn tại trong môi trường test.
- Generated file.
- Dynamic import.
- Package entry point.
- Code chỉ chạy ở build script.

Cần phân loại cạnh trước khi sửa. Không xóa import chỉ để làm báo cáo xanh nếu đó là một hợp đồng cần thiết và được quản lý rõ.

## 18. Một quy trình thủ công để xác minh chu trình

1. Chọn node cần điều tra, ví dụ `EnrollmentModule`.
2. Liệt kê các module mà nó import hoặc gọi.
3. Với mỗi module đích, tìm dependency quay lại node ban đầu.
4. Ghi lại đường đi ngắn nhất và các cạnh liên quan.
5. Xác định mỗi cạnh là type, runtime, construction, call hay event.
6. Tìm consumer/caller thực tế của những API tạo cạnh.
7. Ghi owner, lý do thay đổi và dữ liệu được chia sẻ.
8. Xác minh chu trình có gây lỗi build, initialization, test hoặc thay đổi lan truyền không.
9. Chọn một cạnh có thể đảo hướng hoặc loại bỏ mà vẫn giữ contract.
10. Chạy lại phân tích và test sau refactor.

### Mẫu ghi nhận

```text
Node bắt đầu:
  EnrollmentModule

Chu trình:
  EnrollmentModule -> PaymentModule
  PaymentModule -> BillingModule
  BillingModule -> EnrollmentModule

Loại cạnh:
  [compile-time / runtime / constructor / event]

API tạo cạnh:
  [...]

Owner của hành vi:
  [...]

Tác động đã xác minh:
  [build, test, initialization, co-change, deploy, runtime]

Cạnh dự kiến thay đổi:
  [...]

Hợp đồng cần giữ:
  [...]

Test:
  [...]

Điều chưa xác minh:
  [...]
```

Mẫu này giúp tránh kết luận chung chung như “hai module import nhau nên phải tách ngay”.

## 19. Các dấu hiệu tác động của dependency cycle

| Dấu hiệu | Có thể xảy ra | Cần xác minh |
| --- | --- | --- |
| Build order khó xác định | Package phải biên dịch lẫn nhau | Build graph và compiler config |
| Module initialization lỗi | Value import đọc binding chưa khởi tạo hoặc export chưa sẵn sàng | Runtime/module system thực tế |
| Unit test khó cô lập | Khởi tạo service kéo theo cả nhóm module | Test setup và constructor graph |
| Thay đổi lan truyền | Đổi type/helper ở A làm B và C sửa | Lịch sử commit có ý nghĩa |
| API công khai bị rò | Caller phải import nội bộ module khác | Public exports và consumer |
| Release/deploy bị khóa chung | Module không thể version độc lập | Quy trình build/deploy thật |
| DI container không khởi tạo | Service graph có vòng | Container diagnostics |
| Đệ quy khi chạy | Call flow quay lại mà không có điều kiện dừng | Stack trace/tracing |
| Event feedback loop | Handler kích hoạt lại luồng cũ | Event trace, retry, correlation |
| Khó thay implementation | Consumer biết concrete class của nhau | Port, adapter và dependency direction |

**Một chu trình không tự chứng minh tất cả hậu quả này đang xảy ra.** Hãy chỉ báo những tác động đã quan sát hoặc có đường dẫn kỹ thuật rõ ràng.

## 20. Phân biệt chu trình cần phá với quan hệ hai chiều hợp lệ

### 20.1. Entity hai chiều trong cùng aggregate

Một `Order` có các `OrderLine`, mỗi line có thể tham chiếu về `Order` để đọc mã đơn. Quan hệ object hai chiều có thể hợp lệ nếu lifecycle và persistence được quản lý đúng. Nhưng cần kiểm:

- Ai sở hữu vòng đời?
- Có thể tạo trạng thái một nửa không?
- Serialization có lặp vô hạn không?
- ORM có yêu cầu cập nhật hai phía nhất quán không?
- Aggregate boundary có rõ không?

Trong nhiều mô hình, chỉ giữ ID hoặc một hướng navigation là đủ. Nhưng không nên mặc định mọi object reference cycle đều phải xóa.

### 20.2. Interface và implementation

Infrastructure adapter triển khai port ở Application. Adapter import port, còn Application chỉ biết port. Đó là dependency inversion, không phải chu trình, dù cả hai cùng tham gia một capability.

### 20.3. Event publisher và subscriber

Publisher không cần import subscriber nếu chỉ phát contract event. Subscriber phụ thuộc event schema. Nếu publisher import trực tiếp subscriber để gọi method, ranh giới đã khác.

### 20.4. Mutual collaboration có chủ đích

Hai class có thể phối hợp hai chiều trong một aggregate hoặc state machine. Cần kiểm xem chúng có **cùng owner và lifecycle** không, hay là hai module độc lập bị buộc vào nhau.

## 21. Phá chu trình bằng Move Method hoặc Extract Class

Nếu một method nằm sai nơi và tạo cạnh ngược, có thể chuyển nó tới nơi sở hữu dữ liệu/behavior.

Ví dụ `PaymentService` gọi `EnrollmentService.markPaid()` vì Payment tự cập nhật trạng thái ghi danh. Có thể chuyển quyết định đó về application workflow, nơi đã điều phối cả hai.

Nếu một class đang chứa cả logic thanh toán và logic ghi danh, có thể **Extract Class/Service** để phân tách trách nhiệm. Nhưng chỉ tách khi có ranh giới nghiệp vụ và ownership rõ; nếu hai class mới lại import lẫn nhau, ta chỉ chuyển vị trí chu trình.

### Kiểm tra sau khi Move Method

- Method có còn cần private field của class cũ không?
- Có phải thêm nhiều getter chỉ để chuyển method?
- Caller có phải biết concrete class mới không?
- Có tạo `Manager` hoặc `Coordinator` biết mọi thứ không?
- Test có giữ nguyên kết quả, lỗi và side effect không?

**Di chuyển method theo dữ liệu nó dùng nhiều nhất** có thể hữu ích, nhưng phải xét trách nhiệm nghiệp vụ chứ không chỉ đếm field được đọc.

## 22. Phá chu trình bằng Port/Adapter và Dependency Inversion

Dùng khi một module cần một capability từ module khác nhưng không nên phụ thuộc implementation của nó.

Quy trình:

1. Xác định consumer thật sự cần operation nào.
2. Định nghĩa port nhỏ theo ngôn ngữ của consumer.
3. Đưa request/result vào contract ổn định.
4. Implementation adapter phụ thuộc port.
5. Composition root lắp adapter vào consumer.
6. Bỏ import ngược giữa hai implementation.
7. Test contract và integration với adapter thật.

Không tạo interface chỉ để đổi tên một class. Port có giá trị khi nó **bảo vệ một ranh giới thay đổi** và giới hạn điều caller được biết.

## 23. Phá chu trình bằng Mediator hoặc Application Service

Nếu hai module cần phối hợp một workflow nhưng không nên điều khiển nhau, một application service/mediator có thể làm điểm điều phối.

```mermaid
flowchart TD
    CLIENT["Controller / Job"] --> USECASE["ConfirmEnrollment"]
    USECASE --> ENR["Enrollment Port"]
    USECASE --> PAY["Payment Port"]
    ENR -.implements.-> ENRADAPTER["Enrollment Adapter"]
    PAY -.implements.-> PAYADAPTER["Payment Adapter"]
```

Mediator phù hợp khi:

- Có một use case phối hợp nhiều domain capability.
- Thứ tự và lỗi một phần cần được quản lý ở một nơi.
- Các module không nên import implementation của nhau.
- Caller không nên tự điều phối quy trình nhiều bước.

Rủi ro:

- Mediator phình thành **God Object**.
- Mọi logic nghiệp vụ bị dồn vào application layer.
- Module mất khả năng bảo vệ bất biến của chính nó.
- Các dependency vẫn vòng nếu mediator bị import ngược từ module.

Mediator nên **điều phối**, không thay thế ownership domain.

## 24. Phá chu trình bằng Domain Event hoặc Message

Event phù hợp khi consumer có thể xử lý bất đồng bộ hoặc eventual consistency được chấp nhận.

Ví dụ:

- Payment module phát `PaymentCaptured`.
- Enrollment module nhận và xác nhận ghi danh.
- Notification module nhận sự kiện và gửi thông báo.

Ưu điểm:

- Producer không cần import consumer.
- Consumer có thể thêm mà không sửa producer nếu contract event ổn định.
- Có thể tách deploy boundary.

Đánh đổi:

- Xử lý lặp và idempotency.
- Thứ tự event.
- Event schema/version.
- Retry, dead-letter và poison message.
- Eventual consistency.
- Khó debug nếu thiếu trace/correlation.
- Cần outbox/inbox hoặc cơ chế lưu event đáng tin khi phù hợp.

Không dùng event chỉ để thay một lời gọi đồng bộ đơn giản. Event-driven architecture không miễn phí và cũng có thể tạo **feedback cycle** mới.

## 25. Tách contract module dùng chung: khi nào có ích?

Đôi khi hai module cùng cần một schema hoặc type thực sự chung. Có thể tách package contract nhỏ:

```text
enrollment-contract/
  EnrollmentId
  EnrollmentStatusSnapshot
  EnrollmentConfirmedEvent

enrollment/
  Domain
  Application
  Infrastructure

payment/
  Domain
  Application
  Infrastructure
```

Cả Enrollment và Payment có thể phụ thuộc vào contract nếu contract thuộc một ranh giới ổn định và có owner. Nhưng nếu `shared-kernel` dần chứa repository, service, domain entity, helper và mọi enum, nó có thể trở thành **God Package**.

Trước khi tạo contract module, hãy hỏi:

- Type có thật sự được chia sẻ bởi hai consumer?
- Ai sở hữu schema và quyết định version?
- Contract có chứa behavior hoặc persistence detail không?
- Có thể dùng một request DTO hẹp hơn thay vì import domain entity đầy đủ không?
- Thay đổi contract có buộc tất cả consumer cùng release không?
- Có đang tạo package chỉ để làm dependency graph trông hết cycle?

**Một package thứ ba chỉ hữu ích nếu nó tạo ra ranh giới thật.**

## 26. Architecture test để ngăn chu trình quay lại

Sau khi phá cycle, cần có test tự động kiểm kiến trúc.

Một test có thể kiểm quy tắc:

- Domain không import Infrastructure.
- Application không import Controller.
- Enrollment không import Payment implementation.
- Payment adapter chỉ phụ thuộc Payment port và vendor SDK.
- Composition root được phép import các implementation để lắp ráp.
- Package contract không import ngược feature module.

Có thể dùng công cụ dependency analysis trong CI hoặc viết rule theo build system. Quan trọng là rule phải **mô tả boundary mong muốn**, không chỉ cấm mọi import giữa hai folder.

### Ví dụ rule dưới dạng bảng

| Nguồn | Được phụ thuộc | Không được phụ thuộc |
| --- | --- | --- |
| Domain | Domain contract/value | Controller, DB adapter, vendor SDK |
| Application | Domain, application port | UI framework, concrete infrastructure |
| Infrastructure | Port, domain contract, SDK | Application implementation cụ thể |
| Composition root | Application, infrastructure | Không nên chứa domain rule |
| Payment module | Payment domain/port | Enrollment implementation |
| Enrollment module | Enrollment domain/port | Payment implementation |

Một test architecture tốt nên báo **đường dẫn dependency gây vi phạm**, không chỉ in “cycle detected”.

## 27. Test sau khi refactor: hành vi và ranh giới

### 27.1. Unit test cho use case

```ts
test("xác nhận ghi danh sau khi payment capture thành công", async () => {
  const enrollment = new Enrollment(
    "E-1",
    250_000,
    "PENDING"
  );

  const repository = {
    findById: async () => enrollment,
    save: async () => {}
  };

  const paymentGateway = {
    capture: async () => ({
      status: "CAPTURED" as const,
      paymentId: "PAY-1"
    })
  };

  const useCase = new ConfirmEnrollment(
    repository,
    paymentGateway
  );

  await useCase.execute("E-1", "IDEMPOTENCY-1");

  expect(enrollment.getStatus()).toBe("CONFIRMED");
});
```

Đây là pseudocode theo phong cách Jest/Vitest. Test thực cần fake có type đúng với interface và kiểm tra lời gọi lưu, idempotency key cùng các lỗi.

### 27.2. Test khi payment bị từ chối

```ts
test("không xác nhận enrollment khi payment bị từ chối", async () => {
  const enrollment = new Enrollment(
    "E-2",
    250_000,
    "PENDING"
  );

  const repository = {
    findById: async () => enrollment,
    save: async () => {}
  };

  const paymentGateway = {
    capture: async () => ({
      status: "DECLINED" as const,
      reason: "INSUFFICIENT_FUNDS"
    })
  };

  const useCase = new ConfirmEnrollment(
    repository,
    paymentGateway
  );

  await expect(
    useCase.execute("E-2", "IDEMPOTENCY-2")
  ).rejects.toThrow("PAYMENT_DECLINED");

  expect(enrollment.getStatus()).toBe("PENDING");
});
```

### 27.3. Architecture test

Ngoài test behavior, kiểm graph:

- Không còn import cycle giữa Enrollment và Payment.
- Adapter không import ngược Application implementation.
- Composition root là nơi lắp implementation.
- Không có `index.ts` re-export chéo tái tạo cycle.
- Type-only cycle còn lại có được chấp nhận và ghi rõ hay không.

### 27.4. Integration test cho lỗi một phần

Unit test không chứng minh hai hệ thống lưu trữ atomic. Integration test cần xem:

- Capture thành công, lưu enrollment thất bại.
- Request retry sau timeout.
- Hai request cùng confirm một enrollment.
- Event được giao hai lần.
- Consumer xử lý lỗi và retry.
- Outbox ghi cùng transaction với trạng thái nghiệp vụ nếu kiến trúc dùng outbox.

**Không tuyên bố refactor đã bảo đảm transaction chỉ từ việc import cycle biến mất.**

## 28. Những code smell khác có thể xuất hiện cùng dependency cycle

| Code smell | Mối liên hệ | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Large Class** | Một service giữ trách nhiệm của hai module để tránh import cycle | Quá nhiều lý do thay đổi, field và collaborator |
| **Feature Envy** | Class ở A đọc sâu dữ liệu của B rồi tự quyết định | Method nên chuyển tới owner hay cần policy riêng? |
| **Shotgun Surgery** | Thay đổi một domain phải sửa nhiều package trong SCC | Co-change có ý nghĩa, không tính format/migration |
| **Duplicate Code** | Hai phía sao chép validation để tránh gọi nhau | Cùng quy tắc hay chỉ giống cú pháp? |
| **Long Method** | Workflow nhiều bước bị dồn vào một method để né dependency | Tách orchestration và domain behavior |
| **Inappropriate Intimacy** | Hai module biết field và invariant của nhau | Có dùng API có nghĩa hay truy cập nội bộ? |
| **Middle Man** | Tạo nhiều wrapper chỉ để phá import | Wrapper có bảo vệ contract thật không? |
| **Premature Generalization** | Tạo `common` hoặc interface tổng quát quá sớm | Có consumer và capability thực sự không? |

Một cycle có thể là **triệu chứng** của trách nhiệm không rõ. Xóa cạnh mà không xử lý ownership có thể chỉ tạo thêm một lớp trung gian hoặc sao chép logic.

## 29. Chỉ số và bằng chứng để đánh giá

| Chỉ số | Có thể giúp phát hiện | Giới hạn |
| --- | --- | --- |
| Số SCC có từ hai node trở lên | Nhóm dependency vòng | Phụ thuộc phạm vi và loại edge của graph |
| Kích thước SCC lớn nhất | Phạm vi nhóm bị ghép chặt | Một SCC lớn có thể chứa cạnh ít quan trọng |
| Số chu trình qua một module | Module nằm trên nhiều đường vòng | Số cycle có thể tăng theo cấp số nhân |
| In-degree / out-degree | Mức phụ thuộc và số consumer | Không tự chứng minh trách nhiệm sai |
| Số package import chéo | Ranh giới package không rõ | Barrel/type-only import có thể gây nhiễu |
| Số concrete dependency | Coupling với implementation | Một concrete type có thể là lựa chọn có chủ đích |
| Số caller phải mock cả hai phía | Khó cô lập test | Integration test hợp lý vẫn cần nhiều module |
| Số file co-change | Thay đổi lan truyền | Commit format/migration cần loại trừ |
| Thời gian build/test | Tác động tới feedback loop | Cần so cùng môi trường |
| Lỗi initialization/DI | Rủi ro runtime cycle | Không phải mọi cycle đều gây lỗi này |
| Số fallback/`instanceof` | Caller biết quá nhiều biến thể | Có thể là exhaustive dispatch hợp lệ |
| Số lỗi event lặp | Feedback cycle | Cần correlation và trace để tìm nguyên nhân |

Không có ngưỡng phổ quát như “SCC trên 5 node là lỗi” hoặc “hai import chéo phải refactor ngay”. Cần đánh giá **loại edge, trách nhiệm, tác động và chi phí thay đổi**.

## 30. Quy trình refactoring có kiểm chứng

1. **Chọn phạm vi:** class, package hay module; không trộn graph import với graph event.
2. **Lập graph:** node, edge và loại dependency.
3. **Tìm SCC/chu trình:** ghi đường đi cụ thể, self-loop và các node trung gian.
4. **Xác định owner:** dữ liệu, invariant, behavior và lifecycle thuộc module nào?
5. **Tìm caller và consumer:** API public, framework, plugin, dynamic import, event handler.
6. **Ghi tác động:** build, initialization, test, co-change, deploy, runtime hoặc security.
7. **Chọn cạnh để phá:** chuyển method, thu hẹp contract, thêm port, đưa workflow lên application service, event hoặc composition.
8. **Giữ hợp đồng:** lỗi, kết quả, thứ tự, side effect, transaction, retry và idempotency.
9. **Refactor từng bước:** tránh đồng thời đổi API, persistence và event schema nếu không cần thiết.
10. **Chạy test:** unit, contract, integration, architecture và migration test.
11. **Phân tích graph lại:** xác nhận cycle mục tiêu đã biến mất, không chỉ chuyển sang barrel hoặc runtime.
12. **Đánh giá trade-off:** số wrapper, shared package, abstraction và độ phức tạp mới có đáng không?
13. **Ghi điều chưa biết:** dynamic dependency, consumer ngoài repository hoặc consistency chưa được xác minh.

### Mẫu quyết định trong pull request

```text
Phạm vi:
  [class / package / module]

Chu trình:
  A -> B -> C -> A

Loại cạnh:
  [import value / type / constructor / call / event]

Bằng chứng:
  [file, API, caller, test, trace, co-change]

Vấn đề ownership:
  A sở hữu [...]
  B sở hữu [...]
  Workflow phối hợp [...]

Cạnh sẽ thay đổi:
  [...]

Thiết kế sau refactor:
  [port / application service / event / composition /
   move method / giữ quan hệ có chủ đích]

Hợp đồng được bảo vệ:
  [result, errors, order, side effects, consistency]

Test:
  [unit / contract / integration / architecture]

Rủi ro và giới hạn:
  [...]
```

## 31. Bài tập thực hành: Course và Notification

Một nền tảng học trực tuyến có hai package:

```ts
// course/course-service.ts
import { NotificationService } from "../notification/notification-service";

export class CourseService {
  constructor(
    private readonly notifications: NotificationService
  ) {}

  async publish(courseId: string): Promise<void> {
    const course = await this.load(courseId);
    await this.savePublished(courseId);
    await this.notifications.coursePublished(course);
  }

  async getCourseTitle(courseId: string): Promise<string> {
    // Lấy tiêu đề, lược bớt.
    return "Software Design";
  }

  private async load(courseId: string) {
    return { id: courseId, title: "Software Design" };
  }

  private async savePublished(courseId: string): Promise<void> {
    // Lưu trạng thái.
  }
}
```

```ts
// notification/notification-service.ts
import { CourseService } from "../course/course-service";

export class NotificationService {
  constructor(private readonly courses: CourseService) {}

  async coursePublished(
    course: { id: string; title: string }
  ): Promise<void> {
    const title = await this.courses.getCourseTitle(course.id);
    // Gửi notification, lược bớt.
    void title;
  }
}
```

### Câu hỏi

1. Vẽ dependency graph của hai package và chỉ ra chu trình.
2. Phân biệt import cycle với call cycle trong luồng `publish`.
3. Vì sao `NotificationService` cần `CourseService.getCourseTitle()` khi event/command đã có `title`?
4. `CourseService.publish()` có nên trực tiếp gọi notification service không, hay nên phát event/để application workflow điều phối?
5. Nếu Notification chỉ cần `CoursePublished` với `courseId`, `title` và thời điểm, contract nên đặt ở đâu?
6. Nếu dùng event, làm sao tránh gửi notification hai lần khi event được giao lại?
7. Nếu giữ gọi đồng bộ, có thể tạo `NotificationPort` theo nhu cầu của Course/Application không?
8. Khi Course lưu thành công nhưng Notification gửi thất bại, trạng thái nghiệp vụ cần được xử lý thế nào?
9. Viết architecture test cấm `notification` import `course` implementation.
10. Nêu một lý do hợp lệ để Notification cần query Course sau khi nhận event, và cách đặt boundary để không tạo dependency ngược.
11. Nếu package `shared` chứa toàn bộ CourseService và NotificationService interface, vì sao đó có thể chỉ chuyển cycle sang một module khác?
12. Viết kế hoạch refactor từng bước, nêu test và rủi ro còn lại.

### Gợi ý đối chiếu

- Graph ban đầu là `CourseService → NotificationService → CourseService`.
- Trong luồng `publish`, Course gọi Notification; Notification gọi ngược Course để lấy title. Có nguy cơ query lặp và dependency không cần thiết vì payload đã chứa title.
- Nếu event payload đã đủ dữ liệu, Notification không cần import Course để query lại. Event contract nên chỉ chứa dữ liệu consumer cần, không phơi toàn bộ domain entity.
- Nếu cần dữ liệu hiện tại hơn hoặc quyền truy cập thay đổi sau event, Notification có thể dùng một query port được định nghĩa theo nhu cầu của nó; phải kiểm quyền và freshness.
- Có thể đặt orchestration trong `PublishCourse` application use case hoặc dùng event/outbox tùy yêu cầu consistency.
- Consumer nên idempotent theo event ID hoặc khóa nghiệp vụ; cần retry/dead-letter và quan sát được.
- Nếu Course đã publish nhưng email thất bại, không nên tự động rollback publish chỉ vì email; cần chính sách retry/notification status phù hợp.
- Architecture test cần kiểm dependency ở package/module level, không chỉ kiểm một file.
- Không tạo `shared` chỉ để gom mọi interface; contract cần owner, version và phạm vi rõ.

## 32. Ghi nhớ

**Phụ thuộc vòng là một quan hệ có hướng tạo thành đường quay lại chính thành phần ban đầu.** Nó có thể xuất hiện giữa class, package hoặc module; cũng có thể tồn tại ở runtime qua call, DI hoặc event dù import graph không thể hiện đầy đủ.

Trước khi refactor, hãy hỏi:

1. **Chu trình nằm ở mức nào và các cạnh thuộc loại dependency nào?**
2. **Hai phía đang chia sẻ contract hợp lệ hay biết quá nhiều về implementation của nhau?**
3. **Ai sở hữu state, invariant và workflow?**
4. **Có thể đảo hướng bằng port, đưa orchestration lên application service, dùng event hoặc composition không?**
5. **Refactoring có giữ lỗi, side effect, transaction, retry và consistency không?**
6. **Architecture test và integration test có ngăn chu trình quay lại không?**

Đích đến không phải loại bỏ mọi quan hệ hai chiều hoặc tạo một package `common` cho tất cả. Đích đến là **hướng phụ thuộc rõ, quyền sở hữu đúng, chu trình rủi ro được loại bỏ có kiểm chứng và những quan hệ phối hợp cần thiết được thể hiện bằng contract có ý nghĩa**.
