# Lựa chọn thành phần kết hợp hoặc kế thừa khi chia sẻ hành vi

Hai lớp có những đoạn mã gần giống nhau thường khiến lập trình viên muốn “gom về một chỗ”. Nhưng **Duplicate Code** chỉ là tín hiệu bắt đầu điều tra. Trước khi dùng **composition** (kết hợp đối tượng) hay **inheritance** (kế thừa), phải xác định phần nào thực sự thể hiện **cùng một quy tắc hoặc trách nhiệm**, phần nào chỉ giống cú pháp và phần nào có thể sẽ thay đổi độc lập.

Trong chương **Mã trùng lặp** của học phần Code Smell, mục tiêu không phải giảm số dòng bằng mọi giá. Điều cần đạt được là: một quy tắc chung có nơi sở hữu rõ ràng; các biến thể vẫn có không gian phát triển riêng; hướng phụ thuộc dễ hiểu; và hành vi quan sát được được kiểm chứng bằng test. Một trừu tượng hóa sai có thể biến Duplicate Code thành Large Class, Feature Envy hoặc Shotgun Surgery.

Sau bài học, bạn có thể:

- Phân biệt trùng **câu lệnh** với trùng **tri thức nghiệp vụ**; đánh giá chúng bằng ngữ cảnh thay đổi.
- Xác định trách nhiệm chung, trách nhiệm biến thiên và hợp đồng mà caller đang phụ thuộc.
- So sánh composition và inheritance về quyền sở hữu, tính thay thế, điểm mở rộng, khả năng test và chi phí thay đổi.
- Xem xét Extract Function, Strategy, delegation, Template Method hoặc giữ hai đoạn mã độc lập tùy tình huống.
- Viết characterization test để bảo toàn kết quả, thứ tự kiểm tra và tác dụng phụ khi refactor.

## 1. Trùng mã nào đáng chia sẻ?

Hãy so sánh hai đoạn:

```ts
// Trong email notifier:
if (request.accountStatus !== "active" || !request.consent) {
  return { status: "skipped", reason: "NOT_ELIGIBLE" };
}

// Trong SMS notifier:
if (request.accountStatus !== "active" || !request.consent) {
  return { status: "skipped", reason: "NOT_ELIGIBLE" };
}
```

Nếu chính sách sản phẩm quy định **mọi thông báo marketing** chỉ gửi cho tài khoản hoạt động và đã đồng ý nhận thông báo, hai đoạn có thể chứa **một tri thức nghiệp vụ được chép lại**. Khi điều kiện chung đổi, sửa một bên mà quên bên còn lại là nguy cơ rõ ràng.

Nhưng nếu email là thư xác nhận giao dịch còn SMS là quảng cáo, hai đoạn hiện giống nhau có thể chỉ **tình cờ** dùng cùng điều kiện. Quy tắc tương lai có thể tách biệt vì pháp lý, sở thích người dùng hoặc loại tin. Ép chúng dùng một phương thức chung quá sớm có thể buộc đội ngũ thêm hàng loạt nhánh `if (channel === ...)`, làm trừu tượng hóa kém ổn định.

| Điều quan sát được | Câu hỏi trước khi chia sẻ | Bằng chứng nên tìm |
| --- | --- | --- |
| Hai khối có cùng câu lệnh | Chúng có cùng *lý do phải thay đổi* không? | Đặc tả, lịch sử yêu cầu, người sở hữu quy tắc |
| Nhiều bản sao của cùng predicate | Có chính sách chung được xác nhận không? | Test, lỗi sửa thiếu một nơi, hành vi sản phẩm |
| Các lớp có các bước giống thứ tự | Quy trình chung có ổn định; bước nào thay đổi? | Luồng nghiệp vụ, phụ thuộc I/O, cách lỗi được xử lý |
| Mỗi lớp có một vài ngoại lệ nhỏ | Ngoại lệ có phải biến thể hợp lệ, hay đang phân kỳ? | Dữ liệu vận hành và trường hợp sử dụng thực |
| Đổi một điều kiện phải sửa nhiều nơi | Có khả năng Shotgun Surgery không? | Diff của các lần đổi chính sách |

Trùng mã có thể là **cơ hội giảm chi phí thay đổi**, nhưng không chứng minh inheritance là giải pháp đúng. Nhiều trường hợp chỉ cần đặt tên cho một hàm thuần, hoặc bỏ trùng đúng một phép kiểm tra. Cũng có những đoạn mã giống nhau nên giữ riêng, nhất là khi thuộc các miền trách nhiệm phát triển độc lập.

## 2. Ví dụ: email và SMS cùng dùng một quy tắc gửi

Trong ví dụ xuyên suốt, hệ thống có hai dịch vụ gửi **thông báo marketing**: email và SMS. Hai dịch vụ sử dụng cùng một quy tắc điều kiện trước khi giao cho kênh gửi; việc thực sự gửi là I/O và có thể thất bại.

Hợp đồng hiện tại của ví dụ:

1. Nếu `accountStatus !== "active"` hoặc `consent === false`, trả `{ status: "skipped", reason: "NOT_ELIGIBLE" }`, **không gửi** và không kiểm tra nội dung.
2. Nếu đủ điều kiện, cắt khoảng trắng đầu/cuối của `message`. Nếu kết quả rỗng, ném `EMPTY_MESSAGE`, **không gửi**.
3. Nếu hợp lệ, gọi đúng **một lần** `port.deliver(customerId, text)` với nội dung đã cắt khoảng trắng, rồi trả `{ status: "sent" }`.
4. Nếu `deliver` ném lỗi, lời gọi `send` cũng ném lỗi; không biến thành kết quả `sent` hay tự retry.

Chúng ta coi `customerId` đã được xác thực định dạng ở ranh giới đầu vào và `port` là một adapter có hợp đồng giống nhau giữa hai kênh. Ví dụ **không** giả định email và SMS trong mọi sản phẩm có cùng giới hạn độ dài, thời gian gửi hay chính sách consent. Nếu quy tắc đó khác nhau, phải phân tích lại ranh giới chia sẻ.

Các kiểu dữ liệu dùng chung (TypeScript):

```ts
type AccountStatus = "active" | "suspended";

type NotificationRequest = Readonly<{
  customerId: string;
  accountStatus: AccountStatus;
  consent: boolean;
  message: string;
}>;

type DeliveryResult =
  | { status: "skipped"; reason: "NOT_ELIGIBLE" }
  | { status: "sent" };

type PreparedNotification = Readonly<{
  customerId: string;
  text: string;
}>;

interface DeliveryPort {
  deliver(customerId: string, text: string): Promise<void>;
}
```

`DeliveryPort` thể hiện khả năng **giao một nội dung đã chuẩn bị** đến adapter. Email adapter và SMS adapter có thể truy cập nhà cung cấp khác nhau, nhưng chúng đều có thể thực thi hợp đồng này. Việc lấy địa chỉ email hoặc số điện thoại từ `customerId` được giả định thuộc về adapter hoặc luồng trước đó; bài học tập trung vào phần code trùng và lựa chọn cộng tác.

## 3. Trước refactoring: hai lớp sao chép chung một quy trình

```ts
class EmailNotifierBefore {
  constructor(private readonly emailPort: DeliveryPort) {}

  async send(request: NotificationRequest): Promise<DeliveryResult> {
    if (request.accountStatus !== "active" || !request.consent) {
      return { status: "skipped", reason: "NOT_ELIGIBLE" };
    }

    const text = request.message.trim();
    if (text.length === 0) {
      throw new Error("EMPTY_MESSAGE");
    }

    await this.emailPort.deliver(request.customerId, text);
    return { status: "sent" };
  }
}

class SmsNotifierBefore {
  constructor(private readonly smsPort: DeliveryPort) {}

  async send(request: NotificationRequest): Promise<DeliveryResult> {
    if (request.accountStatus !== "active" || !request.consent) {
      return { status: "skipped", reason: "NOT_ELIGIBLE" };
    }

    const text = request.message.trim();
    if (text.length === 0) {
      throw new Error("EMPTY_MESSAGE");
    }

    await this.smsPort.deliver(request.customerId, text);
    return { status: "sent" };
  }
}
```

Hai lớp đang lặp lại điều kiện lọc, chuẩn hóa nội dung, lỗi và cách trả kết quả. Chỉ khác nhau ở `DeliveryPort` cụ thể. Điều đó gợi ý **một luồng điều phối chung và một điểm thay thế cho kênh gửi**.

Hãy lưu ý thứ tự kiểm tra trong mã trước: yêu cầu không đủ điều kiện với nội dung rỗng sẽ được `skipped`, **không ném** `EMPTY_MESSAGE`. Nếu khi trích xuất ta kiểm tra nội dung trước `consent`, việc tách mã đã thay đổi hành vi. Thứ tự gọi I/O và cách lỗi lan truyền cũng phải được bảo vệ.

| Trách nhiệm đang bị lặp | Phần cần chia sẻ hay biến thiên? | Điều cần giữ |
| --- | --- | --- |
| Xét trạng thái và consent | Chính sách chung nếu nghiệp vụ xác nhận | Từ chối trước mọi I/O và kiểm tra nội dung |
| `trim()` rồi kiểm tra rỗng | Quy tắc chuẩn bị chung trong ví dụ | Giữ `EMPTY_MESSAGE` khi đủ điều kiện nhưng rỗng |
| Gọi `deliver` | Hình thức gọi chung, cách giao từng kênh biến thiên | Một lời gọi khi hợp lệ, lỗi I/O truyền lên |
| Trả `sent` hoặc `skipped` | Hợp đồng chung | Giữ đúng kết quả công khai |

Nếu chỉ muốn loại bỏ trùng đúng một điều kiện, Extract Function có thể đủ. Nếu cả quy trình và kênh gửi cần được cấu hình độc lập, composition có thể mang lại ranh giới sáng rõ hơn.

## 4. Phương án A: composition để chia sẻ quy tắc và thay thế kênh gửi

**Composition** cho một đối tượng cộng tác với các đối tượng khác qua interface hoặc API có trách nhiệm rõ. Trong ví dụ, ta tách quy tắc chuẩn bị khỏi I/O rồi để `NotificationService` phối hợp chúng. Cách này thường được gọi là **delegation**; việc truyền một implementation của `DeliveryPort` cũng là một hình thức dùng Strategy/port theo hợp đồng.

```ts
class NotificationPolicy {
  prepare(request: NotificationRequest): PreparedNotification | null {
    if (request.accountStatus !== "active" || !request.consent) {
      return null;
    }

    const text = request.message.trim();
    if (text.length === 0) {
      throw new Error("EMPTY_MESSAGE");
    }

    return { customerId: request.customerId, text };
  }
}

class NotificationService {
  constructor(
    private readonly policy: NotificationPolicy,
    private readonly port: DeliveryPort
  ) {}

  async send(request: NotificationRequest): Promise<DeliveryResult> {
    const prepared = this.policy.prepare(request);
    if (prepared === null) {
      return { status: "skipped", reason: "NOT_ELIGIBLE" };
    }

    await this.port.deliver(prepared.customerId, prepared.text);
    return { status: "sent" };
  }
}
```

Cấu hình hai kênh dùng chung một chính sách không trạng thái:

```ts
declare const emailPort: DeliveryPort;
declare const smsPort: DeliveryPort;

const policy = new NotificationPolicy();
const emailNotifier = new NotificationService(policy, emailPort);
const smsNotifier = new NotificationService(policy, smsPort);

// Caller sử dụng cùng hợp đồng send(request) như trước.
// await emailNotifier.send(request);
// await smsNotifier.send(request);
```

Ở đây, **`NotificationPolicy` sở hữu quy tắc**, `NotificationService` sở hữu thứ tự điều phối và `DeliveryPort` sở hữu cách gửi. Email/SMS adapter không phải học lại luật consent và cách cắt khoảng trắng. Khi điều kiện chung đổi, chính sách có một vị trí để chỉnh và kiểm thử; khi chuyển nhà cung cấp SMS, chỉ cần thay adapter hợp đồng `DeliveryPort`.

```mermaid
flowchart LR
    Caller["Caller"] --> Service["NotificationService"]
    Service --> Policy["NotificationPolicy: prepare"]
    Service --> Port["DeliveryPort: deliver"]
    Port --> Email["Email adapter"]
    Port --> Sms["SMS adapter"]
```

Sơ đồ thể hiện các adapter **thay thế** cho nhau khi cấu hình; trong một instance `NotificationService`, `port` là **một** adapter cụ thể. Hai mũi tên từ `DeliveryPort` biểu thị hai implementation khả dĩ, không phải một lần gửi gọi cả hai kênh.

### Vì sao composition phù hợp ở đây?

1. Hai kênh không cần quan hệ kế thừa chỉ để chia sẻ một đoạn `if`; chúng chia sẻ **quy tắc và hợp đồng cộng tác**.
2. Chính sách có thể test thuần, không cần fake email/SMS hoặc database. Luồng điều phối test riêng bằng fake port.
3. Email và SMS có thể dùng cùng một policy instance khi policy không chứa trạng thái riêng từng khách hàng; nếu có state, phải cân nhắc vòng đời và khả năng dùng chung.
4. Cách gửi biến thiên qua `DeliveryPort`: có thể thêm push adapter mà không sửa thuật toán `NotificationService.send`, với điều kiện hợp đồng chung vẫn đúng.
5. Caller/DI vẫn có thể đăng ký dịch vụ theo tên email hoặc SMS; việc thay implementation không nhất thiết buộc đổi toàn bộ chữ ký ứng dụng.

Nếu code cũ đã có các class `EmailNotifierBefore` / `SmsNotifierBefore` là public API mà framework phụ thuộc trực tiếp, có thể giữ wrapper chuyển tiếp trong một giai đoạn chuyển đổi:

```ts
class EmailNotifierCompat {
  private readonly service: NotificationService;

  constructor(emailPort: DeliveryPort, policy: NotificationPolicy) {
    this.service = new NotificationService(policy, emailPort);
  }

  send(request: NotificationRequest): Promise<DeliveryResult> {
    return this.service.send(request);
  }
}
```

Wrapper này minh họa **giữ hình dạng API**; khi triển khai thật, có thể phải giữ chính xác tên export, dependency injection token, constructor, kiểu lỗi và entry point của mã cũ. Không tạo một lớp chuyển tiếp vĩnh viễn nếu mọi caller đã sử dụng được `NotificationService` trực tiếp.

### Điểm cần xem xét của phương án composition

Nếu mỗi lời gọi phải di chuyển qua nhiều wrapper, factory và service không có trách nhiệm, code có thể khó theo dõi hơn hai phương thức đơn giản. Đừng tách một `NotificationPolicy` chỉ vì hai lớp cùng gọi `trim()`, trừ khi đó thực sự là **cùng quy tắc có thể thay đổi cùng nhau**. Composition không thay cho việc xác nhận ranh giới nghiệp vụ.

## 5. Phương án B: inheritance và Template Method

**Inheritance** đưa một lớp con vào quan hệ **“là một loại” (is-a)** của lớp cha. Lớp cha có thể sở hữu quy trình chung; lớp con chuyên biệt hóa một số bước qua những *hook* được định nghĩa rõ. Đây là ý tưởng của mẫu **Template Method**. Nó phù hợp khi thứ tự và hợp đồng của quy trình **ổn định**, còn tập điểm thay đổi **cố ý được giới hạn**.

Để đối chiếu, ta viết một phương án khác vẫn sử dụng `NotificationPolicy` và `DeliveryPort` đã định nghĩa. Lớp cơ sở giữ `send`, lớp con quyết định bước giao:

```ts
abstract class NotifierTemplate {
  constructor(private readonly policy: NotificationPolicy) {}

  // Quy trình chung do lớp cha kiểm soát.
  async send(request: NotificationRequest): Promise<DeliveryResult> {
    const prepared = this.policy.prepare(request);
    if (prepared === null) {
      return { status: "skipped", reason: "NOT_ELIGIBLE" };
    }

    await this.deliverPrepared(prepared);
    return { status: "sent" };
  }

  protected abstract deliverPrepared(
    prepared: PreparedNotification
  ): Promise<void>;
}

class EmailNotifierViaInheritance extends NotifierTemplate {
  constructor(
    policy: NotificationPolicy,
    private readonly emailPort: DeliveryPort
  ) {
    super(policy);
  }

  protected deliverPrepared(
    prepared: PreparedNotification
  ): Promise<void> {
    return this.emailPort.deliver(prepared.customerId, prepared.text);
  }
}

class SmsNotifierViaInheritance extends NotifierTemplate {
  constructor(
    policy: NotificationPolicy,
    private readonly smsPort: DeliveryPort
  ) {
    super(policy);
  }

  protected deliverPrepared(
    prepared: PreparedNotification
  ): Promise<void> {
    return this.smsPort.deliver(prepared.customerId, prepared.text);
  }
}
```

Ở phương án này, `NotifierTemplate.send` là một template điều phối cố định; `deliverPrepared` là **hook** được phép thay đổi. Các lớp con vẫn phải tôn trọng hợp đồng: đã nhận `PreparedNotification` thì thực hiện giao một lần theo giao thức kênh, không tự bỏ qua consent, không đổi chuẩn hóa nội dung và không nuốt lỗi I/O.

Ví dụ dùng chung qua kiểu cha:

```ts
const emailViaInheritance: NotifierTemplate =
  new EmailNotifierViaInheritance(new NotificationPolicy(), emailPort);

const smsViaInheritance: NotifierTemplate =
  new SmsNotifierViaInheritance(new NotificationPolicy(), smsPort);

// Cả hai vẫn cung cấp send(request): Promise<DeliveryResult>.
```

Tuy nhiên, chính ví dụ cũng cho thấy một nhược điểm: **hai lớp con chỉ chuyển tiếp vào port**. Nếu sự khác biệt thực chất đã nằm ở `DeliveryPort`, việc thêm phân cấp kế thừa đem lại ít giá trị hơn composition thuần. Một lớp cha có hook chỉ đáng tạo khi **hợp đồng template** có giá trị thiết kế thực, chẳng hạn framework yêu cầu các bước chuẩn không được thay đổi và giao cho các subclass cung cấp một thuật toán định dạng cụ thể.

### Một tình huống Template Method hợp lý hơn

Giả sử nhóm sở hữu hai bộ xuất báo cáo cùng một quy trình bắt buộc: lấy bản ghi đã chuẩn hóa, định dạng, rồi trả chuỗi kết quả. Chỉ **cách định dạng** được tùy biến; bộ lọc dữ liệu dùng chung được yêu cầu ổn định.

```ts
type ReportRow = Readonly<{ sku: string; quantity: number }>;

abstract class ReportTemplate {
  render(rows: ReadonlyArray<ReportRow>): string {
    // Trong ví dụ, bản ghi có số lượng không dương bị loại bỏ.
    const accepted = rows.filter((row) => row.quantity > 0);
    return this.formatAccepted(accepted);
  }

  protected abstract formatAccepted(
    rows: ReadonlyArray<ReportRow>
  ): string;
}

class JsonReport extends ReportTemplate {
  protected formatAccepted(rows: ReadonlyArray<ReportRow>): string {
    return JSON.stringify(rows);
  }
}

class SimpleTextReport extends ReportTemplate {
  protected formatAccepted(rows: ReadonlyArray<ReportRow>): string {
    return rows.map((row) => row.sku + ": " + row.quantity).join("\n");
  }
}
```

Ví dụ ngắn này giả định `sku` đã được chuẩn hóa, không cần CSV escaping hoặc phân quyền truy cập. Lợi thế của template: mọi subclass nhận cùng bộ lọc và chỉ được đặc tả phần định dạng. Một subclass mới có thể được dùng qua kiểu `ReportTemplate` mà không thay đổi logic lọc. **Composition cũng có thể giải quyết bài toán này** bằng cách truyền một formatter vào service; inheritance phù hợp nếu tổ chức chủ động muốn một phân cấp đóng với hook giới hạn và hợp đồng thay thế được kiểm soát chặt.

## 6. So sánh hai lựa chọn theo trách nhiệm và khả năng thay đổi

| Tiêu chí | Composition / delegation | Inheritance / Template Method |
| --- | --- | --- |
| **Cách chia sẻ** | Đối tượng dùng một thành phần khác qua hợp đồng | Lớp con thừa hưởng hành vi và có thể cung cấp hook |
| **Quan hệ miền nghiệp vụ** | “Có một / dùng một” khả năng; không yêu cầu quan hệ is-a | “Là một loại” của lớp cha; phải thay thế được trong ngữ cảnh của lớp cha |
| **Thay biến thể** | Có thể truyền implementation khác qua constructor/configuration | Thường chọn subclass hoặc factory tạo subclass |
| **Hướng phụ thuộc** | Service phụ thuộc interface, policy, port; các phần tương đối độc lập | Subclass phụ thuộc cả API và nhiều quyết định triển khai được lớp cha bảo vệ |
| **Giới hạn mở rộng** | Interface cho phép thay implementation theo hợp đồng | Template giới hạn những hook mà subclass được quyền thay |
| **Điểm dễ hỏng** | Quá nhiều lớp chỉ chuyển tiếp, cấu hình sai, interface quá chung | Fragile base class, override phá luồng, protected state lộ rộng, phân cấp sâu |
| **Kiểm thử** | Test policy thuần, service với fake port, adapter riêng | Test hành vi của base qua mỗi subclass; kiểm tra mọi override giữ hợp đồng |
| **Thay đổi quy tắc chung** | Sửa chủ thể sở hữu policy; kiểm tra tất cả nơi dùng policy | Sửa base/template; kiểm tra tất cả subclass có thể bị ảnh hưởng |

Nếu phần khác biệt là **một chiến lược có thể truyền vào**, composition thường cho sự linh hoạt cần thiết với ít ràng buộc nhất. Nếu có một **khung thuật toán ổn định**, tập điểm mở rộng hữu hạn và mỗi subclass thực sự thỏa hợp đồng is-a, inheritance có thể phù hợp. Hai kỹ thuật cũng có thể **kết hợp**: `NotifierTemplate` ở trên sử dụng chính `NotificationPolicy` như một thành phần. Điều quan trọng là mỗi ranh giới có lý do rõ ràng, không phải chọn một “trường phái” áp dụng ở mọi nơi.

### Tính thay thế (Liskov Substitution Principle)

Giả sử một hàm nhận `NotifierTemplate` và dựa vào cam kết: mọi thông báo không đủ điều kiện đều trả `skipped` trước khi gửi; mọi thông báo đủ điều kiện, có nội dung, sẽ thử giao đúng một lần. Một subclass override `send` để **gửi trước khi kiểm tra consent** đã phá hợp đồng, dù TypeScript vẫn cho phép override về mặt cú pháp.

```ts
// Ví dụ phản diện: KHÔNG dùng như cách triển khai đúng.
class UnsafeSmsNotifier extends NotifierTemplate {
  constructor(
    policy: NotificationPolicy,
    private readonly smsPort: DeliveryPort
  ) {
    super(policy);
  }

  // Override này có thể bỏ qua kiểm tra của template.
  override async send(
    request: NotificationRequest
  ): Promise<DeliveryResult> {
    await this.smsPort.deliver(request.customerId, request.message);
    return { status: "sent" };
  }

  protected deliverPrepared(
    prepared: PreparedNotification
  ): Promise<void> {
    return this.smsPort.deliver(prepared.customerId, prepared.text);
  }
}
```

Lớp `UnsafeSmsNotifier` đáp ứng chữ ký kiểu nhưng **không** đáp ứng hành vi: bỏ qua consent và không chuẩn hóa nội dung. TypeScript không có từ khóa `final` thông thường để chặn mọi subclass override `send`. Vì thế inheritance đòi hỏi thiết kế API mở rộng, kỷ luật review và test hợp đồng cho mọi subtype. Một interface có đúng kiểu cũng **không tự bảo đảm** implementation composition tôn trọng tất cả quy tắc; lợi ích của composition là có thể tập trung luồng điều phối trong một đối tượng không cần subclass.

### Thử nghiệm tư duy: thêm kênh push

Nếu push chỉ thay cơ chế gửi và vẫn dùng **cùng chính sách**, composition cần một `PushDeliveryPort` theo `DeliveryPort` rồi cấu hình `NotificationService`. Phương án inheritance cần một subclass `PushNotifierViaInheritance`, dù nó có thể chỉ forwarding một lời gọi.

Nếu push phải có điều kiện riêng như device token hợp lệ hoặc giới hạn ký tự khác, cần xác định quy tắc đó thuộc **chính sách chung**, **chính sách riêng của kênh** hay **adapter tích hợp**. Đừng thêm `if (channel === "push")` vào policy chung nếu ngoại lệ thuộc miền khác và sẽ làm thay đổi độc lập; cũng đừng đặt kiểm tra consent bên dưới adapter để các kênh có thể vô tình bỏ qua. Khi chính sách kênh khác nhau thực sự, một interface `NotificationPolicy` với implementation khác nhau hoặc một bước kết hợp policy chung + policy kênh có thể đáng cân nhắc.

## 7. Kiểm chứng hành vi trước và sau bằng characterization test

Với Duplicate Code, việc “gom thành một chỗ” dễ vô tình thay đổi điều kiện rẽ nhánh, thứ tự tác vụ hoặc cách xử lý lỗi. *Characterization test* ghi lại **hành vi đang được cung cấp**, trước khi thay đổi cấu trúc. Ví dụ Vitest dưới đây dùng chung bộ ca cho sáu biến thể triển khai:

- `EmailNotifierBefore` và `SmsNotifierBefore`: mã trùng ban đầu.
- Hai instance `NotificationService` được cấu hình cho email/SMS: composition.
- `EmailNotifierViaInheritance` và `SmsNotifierViaInheritance`: Template Method.

Để code test thống nhất, `build` nhận một fake `DeliveryPort` và trả về một object có `send` đúng hợp đồng:

```ts
import { describe, expect, it } from "vitest";

type Notifier = {
  send(request: NotificationRequest): Promise<DeliveryResult>;
};

const variants: Array<{
  name: string;
  build: (port: DeliveryPort) => Notifier;
}> = [
  {
    name: "email trước",
    build: (port) => new EmailNotifierBefore(port),
  },
  {
    name: "sms trước",
    build: (port) => new SmsNotifierBefore(port),
  },
  {
    name: "composition email",
    build: (port) =>
      new NotificationService(new NotificationPolicy(), port),
  },
  {
    name: "composition sms",
    build: (port) =>
      new NotificationService(new NotificationPolicy(), port),
  },
  {
    name: "inheritance email",
    build: (port) =>
      new EmailNotifierViaInheritance(new NotificationPolicy(), port),
  },
  {
    name: "inheritance sms",
    build: (port) =>
      new SmsNotifierViaInheritance(new NotificationPolicy(), port),
  },
];

const activeRequest: NotificationRequest = {
  customerId: "customer-1",
  accountStatus: "active",
  consent: true,
  message: "  Xin chào  ",
};

for (const variant of variants) {
  describe(variant.name, () => {
    it("gửi đúng một lần với nội dung đã trim", async () => {
      const calls: Array<[string, string]> = [];
      const port: DeliveryPort = {
        async deliver(customerId, text) {
          calls.push([customerId, text]);
        },
      };

      const result = await variant.build(port).send(activeRequest);
      expect(result).toEqual({ status: "sent" });
      expect(calls).toEqual([["customer-1", "Xin chào"]]);
      expect(activeRequest.message).toBe("  Xin chào  ");
    });

    it("bỏ qua tài khoản bị đình chỉ, kể cả nội dung rỗng", async () => {
      const calls: string[] = [];
      const port: DeliveryPort = {
        async deliver(customerId) {
          calls.push(customerId);
        },
      };
      const result = await variant.build(port).send({
        ...activeRequest,
        accountStatus: "suspended",
        message: "   ",
      });

      expect(result).toEqual({
        status: "skipped",
        reason: "NOT_ELIGIBLE",
      });
      expect(calls).toEqual([]);
    });

    it("không gửi khi chưa có consent", async () => {
      const calls: string[] = [];
      const port: DeliveryPort = {
        async deliver(customerId) {
          calls.push(customerId);
        },
      };
      const result = await variant.build(port).send({
        ...activeRequest,
        consent: false,
      });
      expect(result).toEqual({
        status: "skipped",
        reason: "NOT_ELIGIBLE",
      });
      expect(calls).toEqual([]);
    });

    it("từ chối nội dung rỗng trước khi gửi", async () => {
      const calls: string[] = [];
      const port: DeliveryPort = {
        async deliver(customerId) {
          calls.push(customerId);
        },
      };
      await expect(
        variant.build(port).send({
          ...activeRequest,
          message: "  ",
        })
      ).rejects.toThrow("EMPTY_MESSAGE");
      expect(calls).toEqual([]);
    });

    it("giữ nguyên lỗi I/O và không báo gửi thành công", async () => {
      const calls: string[] = [];
      const port: DeliveryPort = {
        async deliver(customerId) {
          calls.push(customerId);
          throw new Error("PROVIDER_DOWN");
        },
      };
      await expect(
        variant.build(port).send(activeRequest)
      ).rejects.toThrow("PROVIDER_DOWN");
      expect(calls).toEqual(["customer-1"]);
    });
  });
}
```

Test cố tình kiểm tra yêu cầu **bị đình chỉ với message rỗng**: nếu ai đó đảo thứ tự chuẩn hóa/kiểm tra nội dung và xét eligibility, test sẽ phát hiện vì kết quả bị đổi từ `skipped` sang lỗi. Test lỗi I/O bảo vệ việc không trả nhầm `sent` khi adapter ném lỗi. Test nội dung đã cắt khoảng trắng bảo vệ payload đưa ra ngoài hệ thống.

Các ca trên thể hiện hợp đồng *được chọn*, không chứng minh tương đương với mọi input bất thường hoặc tích hợp thực tế. Cần bổ sung test API, format, log, retry, mapping người nhận, dữ liệu consent và integration với provider phù hợp khi triển khai mã thật. **Không nên đồng thời đổi chính sách consent, thêm retry hay chuyển sang gửi bất đồng bộ** nếu công việc được giao chỉ là loại bỏ Duplicate Code: đó là thay đổi hành vi và vận hành phải có yêu cầu, test riêng.

## 8. Quy trình chọn hình thức chia sẻ hành vi

Trong code review, có thể đi theo thứ tự sau trước khi quyết định thiết kế:

1. **Tìm các bản sao và điểm sử dụng.** Liệt kê những hàm, class hoặc module chứa cùng một khối logic. Quan sát chỗ gọi, phụ thuộc và dữ liệu thực; đừng chỉ dựa vào gợi ý “clone detected” của công cụ.
2. **Xác định tri thức chung.** Hỏi người phụ trách nghiệp vụ: hai đoạn có **cùng lý do thay đổi** không? Nếu một kênh phải thay chính sách nhưng kênh khác không, việc dùng chung có thể sai ranh giới.
3. **Đánh dấu phần cố định và phần biến thiên.** Trong ví dụ, điều kiện consent và cách báo kết quả là ứng viên phần chung; `deliver` là điểm thay đổi. Việc chia sẻ phải giữ rõ vị trí của hai loại trách nhiệm.
4. **Ghi hợp đồng trước khi sửa.** Kết quả trả về, điều kiện từ chối, thứ tự kiểm tra, lỗi và số lần gọi I/O phải có các test tiêu biểu. Với mã cũ, coi characterization tests là mạng lưới phát hiện thay đổi không mong muốn.
5. **Thử giải pháp nhỏ nhất.** Nếu chỉ có một predicate trùng, dùng một hàm có tên rõ có thể đủ. Nếu là nhiều bước cộng tác qua một khả năng thay thế, cân nhắc composition. Nếu là khung thuật toán không đổi và subtype hợp lệ, cân nhắc Template Method.
6. **Thiết kế hợp đồng và vòng đời.** Ai sở hữu dữ liệu? Policy có state không? Adapter được chia sẻ an toàn không? Lớp con có quyền đổi những bước nào? Quy tắc không được bỏ qua nằm ở đâu?
7. **Di chuyển từng đường gọi rồi loại bỏ bản sao cũ.** Giữ public API/DI token quan trọng khi cần; xóa code kiểm tra trùng, helper không dùng và các trạng thái hai nguồn sự thật. Không giữ các đường thay thế vô thời hạn chỉ để tránh việc cập nhật caller.
8. **Đối chiếu và đánh giá.** Kiểm thử hành vi, API và tích hợp theo phạm vi; xem nơi cần sửa khi đổi chính sách, chi phí tạo biến thể mới, số phụ thuộc và độ dễ hiểu. Nếu cấu trúc mới cần nhiều nhánh đặc biệt, xem xét lại giả định “chung”.

### Cây quyết định gợi ý

```mermaid
flowchart TD
    A["Có mã nhìn giống nhau"] --> B{"Cùng tri thức và lý do thay đổi?"}
    B -- "Chưa rõ" --> R["Khảo sát lịch sử, test và yêu cầu"]
    B -- "Không" --> K["Cân nhắc giữ riêng"]
    B -- "Có" --> C{"Chỉ là phép tính/kiểm tra nhỏ?"}
    C -- "Có" --> F["Extract Function hoặc value object"]
    C -- "Không" --> D{"Có biến thể cần thay qua hợp đồng?"}
    D -- "Có" --> P["Composition / delegation / Strategy"]
    D -- "Không" --> E{"Có phân cấp is-a và khung thuật toán ổn định?"}
    E -- "Có" --> T["Cân nhắc Template Method"]
    E -- "Không" --> S["Xem lại nhóm trách nhiệm; chọn ranh giới nhỏ hơn"]
```

Cây này chỉ là phương tiện đặt câu hỏi, không phải thuật toán thay thế đánh giá thiết kế. Trong hệ thống cụ thể, có thể kết hợp composition với Template Method, hoặc chỉ tái sử dụng một function thuần mà không thêm class.

## 9. Những thiết kế trông hết trùng nhưng làm hệ thống khó bảo trì hơn

**1. Kế thừa chỉ để lấy một helper.** `EmailNotifier` và `InvoiceGenerator` cùng cần chuẩn hóa chuỗi nên bị buộc kế thừa `CommonUtilitiesBase`. Đây không phải quan hệ “là một loại” của cùng abstraction. Một function thuần hoặc thành phần nhỏ có trách nhiệm rõ thường phù hợp hơn.

**2. Lớp cha chứa điều kiện theo loại lớp con.**

```ts
// Ví dụ không nên áp dụng như quy trình chung:
function deliverBadly(channel: "email" | "sms", text: string) {
  if (channel === "email") {
    // Nhiều bước email...
  } else {
    // Nhiều bước SMS...
  }
}
```

Khi thêm kênh mới phải sửa khối điều phối chung liên tục; biến thể chưa được cô lập. Tuy nhiên, một `switch` ngắn tại **composition root** để chọn đúng adapter là hoàn toàn hợp lý; vấn đề là logic của nhiều kênh bị dồn vào một nơi sở hữu sai trách nhiệm.

**3. Boolean flags thay cho hai nghiệp vụ khác nhau.** `send(request, isSms, ignoreConsent, retryOnError)` có thể khiến các tổ hợp tham số vô nghĩa, và người đọc khó biết lời gọi nào hợp lệ. Cân nhắc API đặt tên đúng ý định, một policy cụ thể hoặc những thành phần độc lập khi biến thể là thực.

**4. Subclass sửa điều kiện của base.** Một lớp con muốn gửi khi chưa consent nên override `send` thay vì dùng hook `deliverPrepared`. Cách này có thể phá tiền điều kiện, hậu điều kiện hoặc thứ tự xử lý; hợp đồng của `NotifierTemplate` không còn đáng tin. Nếu biến thể thật sự yêu cầu một quy trình khác, đừng cưỡng ép chúng vào một template quá hẹp.

**5. Composition có quá nhiều lớp trung gian.** Một request đi qua ba wrapper, hai manager và một service chỉ để gọi `String.trim()`. Việc giảm vài dòng lặp không bù được số phụ thuộc và chi phí dò luồng. Có thể dùng function nhỏ ở module chung thay cho cả hệ Strategy nếu biến thể không cần thay.

**6. Chia sẻ trạng thái mutable giữa các biến thể.** Hai notifier cùng trỏ vào một policy có bộ đếm hoặc cache có thể đổi, rồi quyết định của email ảnh hưởng SMS ngoài chủ ý. Nếu policy phụ thuộc trạng thái theo khách hàng hoặc kênh, cần định nghĩa vòng đời và ranh giới đồng bộ của nó thay vì mặc định singleton.

**7. Bắt mọi khác biệt đi qua một interface quá rộng.** Một interface có `sendEmail`, `sendSms`, `schedulePush`, `audit` buộc các adapter giả lập phương thức không dùng hoặc ném `NOT_IMPLEMENTED`. Điều này có thể vi phạm khả năng thay thế và tạo dependency không cần thiết. Hợp đồng nên phản ánh **năng lực chung thực sự**.

**8. Đồng nhất code giống nhau từ hai miền nghiệp vụ độc lập.** Ví dụ hai nhóm cùng có công thức giảm 10% nhưng một nhóm tuân thủ chính sách thuế, nhóm còn lại là ưu đãi marketing. Chia sẻ quá sớm làm chúng bị khóa chung một lịch thay đổi. Việc cố tình giữ hai phép tính đơn giản có thể rẻ và an toàn hơn một abstraction với hàng loạt ngoại lệ.

## 10. Đánh giá bằng bằng chứng và chỉ số

Sau một lần refactor, nên kiểm tra tác động thật thay vì chỉ báo “đã xóa 40 dòng”:

| Tín hiệu | Ý nghĩa có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Số bản sao của cùng một quy tắc giảm | Có thể đã tập trung tri thức chung | Không chứng minh abstraction đúng nghĩa |
| Lần đổi policy gần đây phải sửa ít vị trí hơn | Phạm vi thay đổi có thể được thu hẹp | Phải so sánh loại yêu cầu và nơi tác động |
| Thêm adapter mới mà không sửa thuật toán chung | Biến thể được cô lập tốt | Có thể cần sửa composition root, cấu hình và test |
| Phân cấp kế thừa sâu hoặc nhiều override `send` | Có thể có fragile base class và LSP risk | Độ sâu không tự chứng minh có bug |
| Unit test policy không cần I/O | Ranh giới quy tắc dễ kiểm chứng | Integration vẫn phải được kiểm thử riêng |
| Bug do sai consent hoặc thiếu kiểm tra chỉ xuất hiện một kênh | Gợi ý bản sao đã phân kỳ | Phải kiểm tra nguyên nhân thực tế |

Với tình huống email/SMS, lợi ích của composition được đo bằng khả năng sửa điều kiện chung tại `NotificationPolicy` và kiểm tra từng adapter độc lập. Còn nếu sau khi tách, nhóm marketing liên tục phải thêm `if (channel)` vào `NotificationPolicy`, đó là tín hiệu **chính sách chung đã bị khái quát quá mức**.

Đối với inheritance, quan sát số override thay đổi trình tự của base, số test hợp đồng thất bại khi sửa lớp cha và lịch sử lỗi do subclass không tuân thủ quy tắc. Các số đo tĩnh như số dòng, clone percentage, độ sâu kế thừa hoặc số lớp phụ thuộc chỉ giúp chọn điểm cần xem xét; chúng **không tự thay thế** kết luận từ hành vi và lý do thay đổi.

## 11. Bài tập phân tích thiết kế

**Tình huống A — nhân đôi kiểm tra nhỏ.** Ba service đều có `isValidAge(age)` chỉ kiểm tra `age >= 18`. Điều kiện này thực sự cùng một chính sách; mỗi service còn rất ít code. Có bắt buộc tạo `BaseAgeService` không?

Gợi ý: không. Nếu dùng chung chính sách, một hàm có tên rõ hoặc value object biểu diễn tuổi có thể đủ. Kế thừa để tái sử dụng đúng một phép so sánh thường thêm ràng buộc kiểu không có ý nghĩa.

**Tình huống B — kênh gửi có chính sách khác.** Email chăm sóc khách hàng được phép gửi dù người dùng không bật marketing; SMS marketing cần consent rõ. Có nên dùng nguyên `NotificationPolicy` ở ví dụ?

Gợi ý: không được suy rằng mọi thông báo có chung điều kiện. Xác định loại thông báo, hợp đồng pháp lý/nghiệp vụ rồi chọn policy theo use case. Có thể chia sẻ phần chuẩn hóa nội dung nếu cùng nghĩa, nhưng giữ riêng quyết định consent.

**Tình huống C — khung xử lý báo cáo ổn định.** Mọi định dạng báo cáo đều phải lọc số lượng dương, sau đó định dạng, không được đổi thứ tự; team chỉ cho phép thêm JSON và text formatter. Nên chọn gì?

Gợi ý: Template Method với hook định dạng là một lựa chọn hợp lý nếu subtype giữ hợp đồng và lifecycle của framework được kiểm soát. Composition qua một `Formatter` interface cũng phù hợp khi formatter cần thay ở runtime hoặc muốn tránh coupling với lớp cha.

**Tình huống D — hai lớp trùng nhưng thay đổi độc lập.** Lớp xử lý hoàn tiền và lớp xử lý hủy voucher đều có hàm `validateReason()` với cùng 5 câu lệnh. Lịch sử cho thấy mỗi nhóm đã đổi quy tắc nhiều lần khác nhau. Có nên gom về `BaseReasonValidator`?

Gợi ý: chưa nên. Hai đoạn giống cú pháp nhưng không chắc cùng tri thức; gom chúng có thể buộc thêm cờ theo loại use case. Hãy giữ mỗi phần sở hữu chính sách riêng, hoặc chỉ chia sẻ một phép kiểm tra cơ bản thật sự giống nhau.

**Tình huống E — kế thừa phá hợp đồng.** Một subclass của `NotifierTemplate` override `send` và trả `sent` ngay cả khi `port.deliver` đã ném lỗi. Điều gì sai, và test nào phát hiện?

Gợi ý: subtype không bảo đảm hậu điều kiện và cách báo lỗi của base. Test “giữ nguyên lỗi I/O” ở phần 7 sẽ phát hiện vì kỳ vọng Promise bị reject. Cần quyết định quy tắc lỗi chung và kiểm soát override thay vì sửa test để chấp nhận hành vi không có chủ đích.

**Tình huống F — hiệu năng và vòng đời.** Một policy trạng thái được tạo mới cho mỗi lời gửi và đọc dữ liệu lớn từ DB ở constructor. Gộp hai notifier khiến số lần đọc tăng. Có nên chuyển policy thành singleton?

Gợi ý: cần đo và xem dữ liệu policy có mutable, phụ thuộc người dùng hoặc request không. Có thể cache đúng ranh giới hoặc tách phần cấu hình bất biến; dùng singleton tùy tiện dễ gây rò rỉ trạng thái giữa khách hàng. Giảm Duplicate Code không tự bảo đảm hiệu năng.

## 12. Checklist review trước khi chọn composition hay inheritance

- Hai phần giống nhau có **cùng lý do thay đổi** và cùng chính sách hay chỉ trùng cú pháp?
- Những hành vi nào bắt buộc dùng chung, những hành vi nào khác theo kênh/use case?
- Có cần thay biến thể theo cấu hình/runtime, hay có một phân cấp subtype thực sự hợp lệ?
- Với inheritance, mọi subclass có thể thay thế base mà giữ tiền/hậu điều kiện, lỗi và thứ tự side effect không?
- Với composition, policy/port có một owner rõ, interface đủ nhỏ và chiều phụ thuộc không bị vòng không?
- Có giữ nguyên contract, validation order, số lần I/O và kết quả cho các caller hiện tại không?
- Test đã bao gồm luồng thành công, điều kiện skip, nội dung không hợp lệ, lỗi I/O và các ca biên quan trọng chưa?
- Sau refactor còn các bản sao rule cũ, trạng thái nhân đôi hoặc wrapper không có giá trị không?
- Lợi ích về phạm vi sửa, khả năng kiểm thử và mức dễ hiểu có đáng với số abstraction mới không?

**Điểm cần nhớ:** Khi gặp Duplicate Code, trước tiên hãy hỏi **“cái gì thật sự chung?”**. Nếu cần các đối tượng độc lập phối hợp qua năng lực có thể thay, composition thường là thiết kế linh hoạt và dễ test. Nếu các subtype thực sự tuân thủ một khung thuật toán ổn định với hook rõ ràng, inheritance hoặc Template Method có thể phù hợp. Hãy để **trách nhiệm, lý do thay đổi và test hành vi** quyết định cách chia sẻ, thay vì dùng kế thừa chỉ để làm code trông ít lặp hơn.
