# Tránh thêm phương thức nghiệp vụ vào mọi kiểu dữ liệu một cách máy móc

## Mục tiêu bài học

Trong chương **Lớp chỉ chứa dữ liệu (Data Class)**, một dấu hiệu thường gặp là lớp chỉ có trường, constructor, getter và setter, còn quy tắc nghiệp vụ liên quan đến những trường ấy nằm rải rác ở các hàm khác. Khi cần thay đổi một bất biến, lập trình viên có thể phải sửa nhiều nơi hoặc vô tình bỏ qua kiểm tra trạng thái.

Tuy nhiên, **không phải mọi kiểu chỉ chứa dữ liệu đều là code smell**. DTO, command, event payload, bản ghi persistence, read model và nhiều value record được thiết kế để **vận chuyển hoặc biểu diễn dữ liệu**; chúng không nhất thiết cần phương thức nghiệp vụ. Bắt mọi kiểu dữ liệu phải có behavior chỉ vì muốn “hướng đối tượng hơn” có thể tạo ra **Feature Envy, Large Class, phụ thuộc sai chiều** hoặc những abstraction không cần thiết.

Bài học này tập trung vào kỹ năng **tránh thêm phương thức nghiệp vụ vào mọi kiểu dữ liệu một cách máy móc**. Trong phạm vi nhận diện code smell gồm Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery và các dấu hiệu liên quan, ta sẽ dùng **ngữ cảnh, quyền sở hữu bất biến, test, lịch sử thay đổi và chỉ số** để quyết định chỗ nào nên đặt hành vi và chỗ nào nên giữ kiểu thuần dữ liệu.

Sau bài học, bạn có thể:

- Phân biệt **Data Class có vấn đề** với **data carrier có mục đích rõ ràng**.
- Xác định ai nên **sở hữu quy tắc, trạng thái và quyền thay đổi dữ liệu**.
- Nhận ra khi logic đặt bên ngoài một đối tượng gây phân tán bất biến; đồng thời nhận ra khi chuyển logic vào đối tượng lại làm tăng coupling.
- Lựa chọn có điều kiện giữa **Move Method**, **Encapsulate Field**, **Extract Class**, **value object**, **hàm/policy thuần túy**, hoặc **giữ nguyên DTO/record**.
- Thiết kế kiểm thử bảo vệ hành vi, trạng thái, serialization và hợp đồng giữa các tầng khi refactoring.
- Trình bày một quyết định thiết kế dựa trên bằng chứng, không dựa vào khẩu hiệu “data phải luôn có method”.

## 1. Data Class là gì? Tại sao phải xem ngữ cảnh?

Một **Data Class** theo nghĩa code smell thường là một lớp công khai các trường, hoặc cung cấp getter/setter cho gần như mọi trường, nhưng **không nắm giữ hành vi và bất biến vốn gắn chặt với dữ liệu của nó**. Thành phần khác đọc nhiều trường, tự ra quyết định, rồi chỉnh trạng thái của lớp đó.

Ví dụ:

```ts
class Membership {
  constructor(
    public tier: "STANDARD" | "PREMIUM",
    public points: number
  ) {}
}

// Quy tắc thay đổi hạng được tự viết ở nhiều nơi.
function upgradeMembership(membership: Membership) {
  if (membership.points >= 1_000) {
    membership.tier = "PREMIUM";
  }
}
```

Nếu hệ thống yêu cầu “hạng PREMIUM phải được xác định theo điểm và quy tắc hiện hành”, việc để mọi caller tự thay `tier` có thể làm hỏng **bất biến giữa `tier` và `points`**. Lớp `Membership` chưa bảo vệ được trạng thái mà nó đại diện.

Nhưng với DTO:

```ts
type MembershipResponse = Readonly<{
  tier: "STANDARD" | "PREMIUM";
  points: number;
}>;
```

nhiệm vụ của nó chỉ là trả dữ liệu cho API. Việc không có `upgrade()` hay `calculateTier()` không phải lỗi. **Một response không có quyền tự thay đổi hạng khách hàng**.

### Phân biệt “có dữ liệu” với “sở hữu hành vi”

| Câu hỏi | Data Class có thể đáng điều tra | Data carrier thường hợp lý |
| --- | --- | --- |
| Dữ liệu đại diện cho gì? | Một thực thể có lifecycle và bất biến nghiệp vụ | Một snapshot, lệnh, sự kiện, bản ghi hoặc phép chiếu |
| Ai được phép thay đổi? | Nhiều caller sửa trực tiếp, quy tắc rải rác | Tầng sở hữu dữ liệu tạo ra một giá trị mới đã kiểm tra |
| Ai quyết định hợp lệ? | Mỗi caller kiểm tra theo cách riêng | Hợp đồng có thể được bảo vệ ở biên/domain service |
| Có cần hành vi miền nghiệp vụ? | Có, gắn trực tiếp với trạng thái được sở hữu | Có thể không; loại này phục vụ trao đổi/đọc dữ liệu |
| Nếu thêm method vào đây? | Có thể gom bất biến và giảm phụ thuộc | Có thể tạo sai trách nhiệm hoặc kéo I/O vào DTO |

**Một lớp chỉ có getter/setter không tự động xấu; một lớp có nhiều method cũng không tự động tốt.** Cần xác định vai trò của đối tượng trong kiến trúc và nghĩa vụ nghiệp vụ nó phải thực hiện.

## 2. Những kiểu dữ liệu nên thường xuyên giữ đơn giản

Có nhiều mục đích chính đáng để dùng kiểu chỉ chứa dữ liệu:

| Kiểu dữ liệu | Vai trò chính | Vì sao không nhất thiết thêm method nghiệp vụ |
| --- | --- | --- |
| **DTO/API response** | Biểu diễn hợp đồng trao đổi với client | Thêm behavior có thể làm lớp presentation phụ thuộc domain hoặc I/O |
| **Command/input record** | Đưa yêu cầu vào use case | Việc kiểm tra quyền và thực thi use case không nhất thiết thuộc record |
| **Domain event payload** | Lưu dữ kiện đã xảy ra | Event cần rõ và ổn định theo version; không nên tự thực hiện giao dịch |
| **Persistence row/ORM mapping** | Ánh xạ dữ liệu lưu trữ | Schema, lazy loading và vòng đời ORM không luôn tương đương domain entity |
| **Read model/query projection** | Phục vụ truy vấn và hiển thị | Thường không sở hữu logic thay đổi trạng thái |
| **Value record bất biến đơn giản** | Mang một nhóm giá trị có nghĩa | Nếu chưa có quy tắc hành vi riêng, type/record có thể đã đủ |
| **Dữ liệu cho thuật toán thuần túy** | Đầu vào/đầu ra của phép tính | Hàm thuần có thể dễ test và tái sử dụng hơn việc bắt object chứa hết logic |

Ví dụ, việc lưu `OrderPaidEvent` dưới dạng:

```ts
type OrderPaidEvent = Readonly<{
  eventId: string;
  orderId: string;
  paidAmountVnd: number;
  occurredAtUtcMs: number;
  schemaVersion: 1;
}>;
```

có thể là thiết kế rất tốt: event mô tả **sự kiện đã xảy ra**, không nên chứa `chargeAgain()` hay `sendEmail()`. Các hành động đó thuộc những thành phần xử lý event và hợp đồng riêng. Nếu muốn kiểm schema, cần validation ở nơi nhận/phát; không bắt payload tự đóng vai application service.

**Dấu hiệu code smell xuất hiện khi trách nhiệm và bất biến bị phân tán**, chứ không phải khi một kiểu dữ liệu thiếu phương thức.

## 3. Ví dụ xuyên suốt: bản ghi ghi danh khóa học

Giả sử một nền tảng học trực tuyến có các chức năng:

- Xem trước học phí phải trả.
- Ghi nhận thanh toán và chuyển trạng thái ghi danh.
- Trả dữ liệu ghi danh qua API.
- Hiển thị học phí trong báo cáo.

Chính sách ví dụ đã xác nhận:

1. Khóa `COMMUNITY` có học phí phải trả bằng **0 VND**.
2. Khóa `REGULAR` với học viên `PREMIUM` được giảm **10%** học phí gốc.
3. Khóa `REGULAR` với học viên `STANDARD` trả học phí gốc.
4. Một ghi danh `PENDING` chỉ được chuyển sang `CONFIRMED` khi **kết quả thanh toán đã được tầng điều phối xác minh**.
5. Khi ghi nhận trạng thái `CONFIRMED`, số tiền đã xác nhận và thời điểm phải được ghi nhận **nhất quán**.
6. Số tiền trong ví dụ là VND nguyên. Quy tắc làm tròn và giới hạn dữ liệu thực tế phải được xác nhận theo nghiệp vụ.

Ta bắt đầu với một record chỉ chứa trường:

```ts
type MembershipTier = "STANDARD" | "PREMIUM";
type CourseType = "REGULAR" | "COMMUNITY";
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type EnrollmentRecord = {
  id: string;
  courseType: CourseType;
  membershipTier: MembershipTier;
  baseFeeVnd: number;
  status: EnrollmentStatus;
  confirmedAtUtcMs: number | null;
  paidAmountVnd: number | null;
};
```

Bản thân `EnrollmentRecord` chưa phải smell: nó có thể là dữ liệu load từ repository, dữ liệu cho báo cáo hoặc snapshot. Vấn đề xuất hiện nếu nhiều nơi **coi record này là chủ thể nghiệp vụ nhưng sửa nó tùy ý**.

### 3.1. Hai nơi tính giá cùng quy tắc

```ts
function previewEnrollmentFee(record: EnrollmentRecord): number {
  if (record.courseType === "COMMUNITY") {
    return 0;
  }
  return record.membershipTier === "PREMIUM"
    ? Math.round(record.baseFeeVnd * 0.9)
    : record.baseFeeVnd;
}

function enrollmentFeeForReceipt(record: EnrollmentRecord): number {
  if (record.courseType === "COMMUNITY") {
    return 0;
  }
  return record.membershipTier === "PREMIUM"
    ? Math.round(record.baseFeeVnd * 0.9)
    : record.baseFeeVnd;
}
```

Đây có thể là **Duplicate Code** nếu hai đường thật sự phải áp dụng cùng phiên bản chính sách. Khi mức giảm PREMIUM đổi, việc chỉ sửa một nơi gây lệch giữa giá xem trước và phiếu thu.

Nhưng **không thể kết luận bằng việc nhìn hai công thức**. Có thể phiếu thu là snapshot lịch sử theo phiên bản chính sách cũ; nếu vậy tính lại theo tỷ lệ hiện hành sẽ sai. Cần xác minh cách tạo phiếu thu và dữ liệu lịch sử trước khi chia sẻ một policy.

### 3.2. Những nơi thay trạng thái tùy ý

```ts
function confirmInController(record: EnrollmentRecord) {
  record.status = "CONFIRMED";
  // Quên cập nhật confirmedAtUtcMs và paidAmountVnd.
}

function confirmInBackgroundJob(
  record: EnrollmentRecord,
  paidAmountVnd: number,
  nowUtcMs: number
) {
  record.paidAmountVnd = paidAmountVnd;
  record.confirmedAtUtcMs = nowUtcMs;
  record.status = "CONFIRMED";
}
```

Nếu đây là cách các thành phần quản lý **trạng thái nghiệp vụ**, các cập nhật không nhất quán là tín hiệu mạnh hơn nhiều so với “class chỉ có data”. Ta cần xác định một nơi sở hữu quy tắc chuyển trạng thái, thay vì để mọi caller nhớ ba phép gán.

### 3.3. Hai loại vấn đề, không nhất thiết một giải pháp

| Vấn đề | Bằng chứng | Ứng viên xử lý |
| --- | --- | --- |
| Công thức học phí lặp ở preview và receipt | Có cùng chính sách hoặc phiên bản cần áp dụng | Hàm/policy thuần túy hoặc versioned policy, **không buộc** đặt vào `EnrollmentRecord` |
| Cập nhật trạng thái không nhất quán | Các thành phần trực tiếp sửa nhiều trường liên quan | Đưa operation bảo vệ chuyển trạng thái vào **domain entity/aggregate phù hợp** |
| Record được dùng cho API/báo cáo | Có nhiệm vụ biểu diễn dữ liệu | Giữ DTO/read model là dữ liệu; không thêm method thay trạng thái |
| Một hàm ngoài truy cập rất nhiều field | Có thể là Feature Envy | Xác định quyền sở hữu quy tắc trước khi Move Method |

**Một object không cần sở hữu mọi hành vi có nhắc đến dữ liệu của nó.** Có những hành vi nên ở entity, có những hành vi nên ở policy, có những hành vi thuộc application service hoặc adapter.

## 4. Chẩn đoán theo quyền sở hữu bất biến

Muốn biết logic có nên nằm trong data class, hãy hỏi: **Điều gì phải luôn đúng khi trạng thái thay đổi, và ai có đủ thông tin/thẩm quyền bảo vệ điều đó?**

Trong ví dụ ghi danh:

| Quy tắc/bất biến | Dữ liệu cần | Chủ sở hữu hợp lý có thể là | Vì sao |
| --- | --- | --- | --- |
| Chỉ chuyển `PENDING` → `CONFIRMED` trong trường hợp hợp lệ | Trạng thái ghi danh hiện có | Domain entity/aggregate | Quy tắc gắn trực tiếp với lifecycle nội bộ |
| Khi `CONFIRMED`, có timestamp và số tiền đã xác nhận | Trạng thái, tiền, timestamp | Domain entity/aggregate | Các trường phải đổi nhất quán |
| Học phí PREMIUM giảm 10% | Loại khóa, hạng học viên, giá | Domain policy/hàm thuần túy | Quy tắc có thể dùng ở preview và checkout, không cần I/O |
| Cổng thanh toán thực sự xác nhận thu tiền | Kết quả gateway, idempotency, order | Application service và adapter | Entity không nên tự gọi network |
| Trả dữ liệu API | Dữ liệu cần công khai theo schema | DTO/presenter | Đầu ra trao đổi không sở hữu mutation nghiệp vụ |
| Tạo email thông báo | Sự kiện/trạng thái, template, kênh gửi | Notification component | Không bắt entity ghi danh biết email SDK |

Có thể biểu diễn luồng trách nhiệm:

```mermaid
flowchart TD
    API["API / Command"] --> APP["Enrollment application service"]
    APP --> POLICY["Pricing policy: hàm thuần túy"]
    APP --> GATEWAY["Payment port / adapter"]
    APP --> ENTITY["Enrollment entity: bất biến trạng thái"]
    ENTITY --> SNAP["Enrollment snapshot / DTO"]
    APP --> REPO["Repository / persistence mapping"]
    REPO --> ROW["Enrollment record"]
    SNAP --> VIEW["API response / read model"]
```

Sơ đồ là **cách phân tích trách nhiệm**, không phải kiến trúc bắt buộc. Trong thiết kế đơn giản, một số phần có thể là hàm thay vì class. Trong thiết kế phức tạp, transaction, version và event có thể cần các thành phần bổ sung.

### Dấu hiệu đáng nghi của Data Class

- Caller nào cũng có thể gọi `setStatus`, `setPaidAmount` mà không bị kiểm tra thứ tự hoặc điều kiện.
- Logic kiểm tra cùng trạng thái bị lặp ở controller, job, service và batch.
- Một thay đổi bất biến đòi hỏi sửa **nhiều nơi**.
- Lỗi liên tục xuất hiện vì caller đọc dữ liệu rồi tự quyết định thay vì gửi **một yêu cầu có nghĩa**.
- Getter trả về mutable collection khiến caller có thể sửa dữ liệu nội bộ mà entity không biết.
- Một domain object chỉ là túi field, còn tất cả phương thức nghiệp vụ được đặt trong một “manager” hiểu sâu mọi field.

Nhưng vẫn phải xác minh **loại đối tượng và ngữ cảnh**. Những dấu hiệu này ít liên quan hơn nếu đối tượng đang xét chỉ là một snapshot bất biến phục vụ đọc.

## 5. Khi nào nên đưa hành vi vào đối tượng sở hữu trạng thái?

Một operation đáng cân nhắc đặt trong domain entity khi nó:

1. Cần đọc/đổi **nhiều field thuộc cùng bất biến**.
2. Có tên diễn đạt **một hành động nghiệp vụ** hơn là một phép gán kỹ thuật.
3. Bảo vệ điều kiện chuyển trạng thái để mọi caller không phải nhớ lại quy tắc.
4. Không cần phụ thuộc trực tiếp vào HTTP, SQL, message broker hoặc SDK bên ngoài.
5. Có thể kiểm thử độc lập với hạ tầng.
6. Là một **lý do thay đổi phù hợp với vai trò của entity**, không nhồi cả pricing, notification, reporting vào cùng một lớp.

### Ví dụ: đưa việc chuyển trạng thái vào một entity

```ts
type EnrollmentState = "PENDING" | "CONFIRMED" | "CANCELLED";

type EnrollmentSnapshot = Readonly<{
  id: string;
  status: EnrollmentState;
  paidAmountVnd: number | null;
  confirmedAtUtcMs: number | null;
}>;

class Enrollment {
  private status: EnrollmentState = "PENDING";
  private paidAmountVnd: number | null = null;
  private confirmedAtUtcMs: number | null = null;

  constructor(readonly id: string) {}

  recordConfirmedPayment(
    amountVnd: number,
    confirmedAtUtcMs: number
  ): void {
    if (this.status !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    if (!Number.isSafeInteger(amountVnd) || amountVnd < 0) {
      throw new Error("INVALID_PAID_AMOUNT");
    }
    if (!Number.isFinite(confirmedAtUtcMs)) {
      throw new Error("INVALID_CONFIRMATION_TIME");
    }

    this.paidAmountVnd = amountVnd;
    this.confirmedAtUtcMs = confirmedAtUtcMs;
    this.status = "CONFIRMED";
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      status: this.status,
      paidAmountVnd: this.paidAmountVnd,
      confirmedAtUtcMs: this.confirmedAtUtcMs
    };
  }
}
```

Ở ví dụ, entity bảo vệ quy tắc **các trường phải thay đổi đồng thời và trạng thái phải phù hợp**. `snapshot()` trả về dữ liệu để đọc, không cho caller chỉnh trực tiếp trạng thái bên trong.

**Giới hạn quan trọng:** `recordConfirmedPayment` không tự chứng minh cổng thanh toán đã thu tiền. Tầng application service vẫn phải xác minh kết quả gateway, idempotency và trạng thái lưu trữ trước khi gọi. Bất biến xuyên nhiều hệ thống không thể được bảo vệ chỉ bằng một method đồng bộ trong entity.

Mã trên cũng **chưa mô tả cơ chế nạp lại entity từ database** và xử lý trạng thái đã có. Hệ thống thật cần factory/hydration phù hợp, bảo vệ dữ liệu cũ và optimistic locking/transaction nếu có yêu cầu đồng thời. Không nên thay trực tiếp một ORM entity bằng class này trong một PR mà chưa kiểm tra mapping và lifecycle.

### Tại sao không chỉ thêm ba setter?

```ts
enrollment.setPaidAmountVnd(amount);
enrollment.setConfirmedAtUtcMs(now);
enrollment.setStatus("CONFIRMED");
```

Ba setter công khai vẫn để caller chịu trách nhiệm **thứ tự** và **tính nhất quán**. Một method đặt tên theo nghiệp vụ, như `recordConfirmedPayment`, gom các cập nhật cần đồng bộ vào một operation có điều kiện. Tuy nhiên, tên method phải phản ánh **nghĩa thật của sự kiện**; đừng dùng tên “confirmed” để che một lệnh cập nhật chưa được xác nhận.

### Một điểm cần cân nhắc khác: immutable domain model

Một entity không bắt buộc phải mutable. Nếu kiến trúc dựa trên giá trị bất biến, có thể dùng hàm thuần túy nhận trạng thái và trả **trạng thái mới đã kiểm chứng**, rồi tầng lưu trữ ghi lại. Sự lựa chọn giữa mutable entity và immutable state transition phụ thuộc ngôn ngữ, transaction, concurrency và cách lập trình của hệ thống. **Bất biến phải được bảo vệ** mới là mục tiêu.

## 6. Khi nào không nên thêm method nghiệp vụ vào data class?

Có những trường hợp việc thêm behavior làm thiết kế tệ hơn.

### 6.1. DTO và API response chỉ biểu diễn dữ liệu

```ts
type EnrollmentResponse = Readonly<{
  id: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  paidAmountVnd: number | null;
  confirmedAtUtcMs: number | null;
}>;
```

Đây là **hợp đồng đầu ra**, không phải nơi xác nhận thanh toán. Thêm `confirmPayment()` vào DTO có thể làm API model phụ thuộc domain, dẫn đến phương thức không chạy được ở client hoặc tạo sự hiểu lầm rằng thay response sẽ cập nhật hệ thống.

### 6.2. Event là dữ kiện, không phải người thực thi lại nghiệp vụ

Một `EnrollmentConfirmedEvent` chỉ nên cung cấp dữ kiện đã được xác nhận theo schema. Nếu thêm `sendWelcomeEmail()` hoặc `refund()` vào event, event trở thành một thành phần hạ tầng có side effect. Điều này dễ gây nhầm vòng đời và cơ chế retry, đặc biệt khi event được replay.

### 6.3. Projection phục vụ báo cáo

`EnrollmentReportRow` có thể chứa `studentId`, `courseName`, `paidAmountVnd` và `confirmedAtUtcMs`. Nó có thể phục vụ một câu truy vấn read-only mà không bao giờ cần `changeStatus()`. Nếu một màn hình dùng nhiều DTO, chúng không nhất thiết phải là domain object đầy đủ.

### 6.4. Logic không thuộc riêng một đối tượng

Quy tắc học phí có thể dùng dữ liệu từ **khóa học, học viên và ngày áp dụng chính sách**. Ép nó vào `Student` hoặc `Course` chỉ vì mỗi bên có một vài field có thể tạo **Feature Envy** hoặc phụ thuộc vòng. Một hàm/policy thuần túy nhận đúng input có thể rõ hơn:

```ts
type EnrollmentPricingInput = Readonly<{
  baseFeeVnd: number;
  courseType: "REGULAR" | "COMMUNITY";
  membershipTier: "STANDARD" | "PREMIUM";
}>;

function calculateEnrollmentFeeVnd(
  input: EnrollmentPricingInput
): number {
  if (input.courseType === "COMMUNITY") {
    return 0;
  }
  return input.membershipTier === "PREMIUM"
    ? Math.round(input.baseFeeVnd * 0.9)
    : input.baseFeeVnd;
}
```

Đoạn code trên minh họa **cơ chế tính toán**, giả định dữ liệu đã được kiểm tra ở biên và công thức được nghiệp vụ xác nhận. Khi áp dụng thật, cần validation tiền, quy tắc làm tròn, thời điểm hiệu lực và version chính sách. Không biến việc bổ sung validation thành thay đổi hành vi ngầm trong một đợt refactoring thuần túy.

### 6.5. Hàm định dạng chỉ phục vụ presentation

Ví dụ, `formatCurrencyForLocale` có thể dùng `Intl.NumberFormat` và tùy thuộc locale của UI. Việc đặt vào domain entity `Enrollment` có thể khiến entity biết trình duyệt, locale hoặc nhu cầu hiển thị. Thường nên đặt ở presentation/formatter phù hợp, trừ khi chính cách biểu diễn đó là một quy tắc miền nghiệp vụ đã được xác nhận.

## 7. Phân biệt Tell, Don’t Ask với “đặt mọi logic vào object”

Nguyên tắc **Tell, Don’t Ask** khuyến khích yêu cầu một đối tượng thực hiện thao tác hợp lệ, thay vì đọc hết nội bộ rồi tự quyết định thay đổi. Nhưng quy tắc này không có nghĩa mỗi object phải sở hữu tất cả phép tính dùng dữ liệu của nó.

So sánh:

| Tình huống | Có thể hợp lý | Cần tránh |
| --- | --- | --- |
| Caller thay ba field trạng thái để xác nhận | `enrollment.recordConfirmedPayment(...)` nếu entity sở hữu bất biến | Mọi service tự gọi ba setter |
| UI cần hiển thị số tiền | `formatVnd(amount, locale)` ở presentation | `Enrollment` tự nhận locale và format UI |
| Cần tính phí theo nhiều nguồn dữ liệu | `calculateEnrollmentFeeVnd(input)` thuần túy | Đưa toàn bộ `Student`/`Course`/DB vào method của một object tùy ý |
| Gửi email sau thanh toán | Handler/application service nhận event đã xác nhận | `Enrollment.sendEmail()` gọi SDK |
| Cần lưu DB | Repository/adapter giữ trách nhiệm persistence | Entity tự quản SQL hoặc HTTP client |

Một nguyên tắc đơn giản hơn là: **đưa behavior về gần nơi có thẩm quyền bảo vệ bất biến, nhưng không kéo mọi mối quan tâm bên ngoài vào cùng chỗ**.

## 8. Tránh biến Data Class thành Large Class sau refactoring

Phản ứng máy móc với Data Class là thêm dần tất cả method mà người ta tìm thấy ở nơi khác:

```ts
class Enrollment {
  calculateTuition(): number { /* ... */ }
  sendReminderEmail(): Promise<void> { /* ... */ }
  exportCsv(): string { /* ... */ }
  updateDatabase(): Promise<void> { /* ... */ }
  calculateLoyaltyPoints(): number { /* ... */ }
  buildDashboardChart(): unknown { /* ... */ }
}
```

Kết quả có thể là **Large Class** với các lý do thay đổi độc lập: chính sách học phí, nội dung email, persistence, điểm thưởng và báo cáo. Khi đó, đối tượng tuy có nhiều method nhưng lại khó bảo trì hơn.

### Kiểm tra trách nhiệm trước khi Move Method

Hãy lập bảng:

| Method dự kiến | Dữ liệu cần | Lý do thay đổi | Vị trí nên cân nhắc |
| --- | --- | --- | --- |
| `confirmPayment` | Trạng thái, khoản tiền, thời điểm | Quy tắc vòng đời ghi danh | Enrollment entity/aggregate |
| `calculateTuition` | Loại khóa, hạng thành viên, giá, policy version | Chính sách giá | Pricing policy/hàm thuần túy hoặc entity nếu thực sự sở hữu |
| `sendReminderEmail` | Nội dung thông báo, kênh gửi, opt-in | Kênh và chiến dịch | Notification service/handler |
| `exportCsv` | Snapshot dữ liệu và schema báo cáo | Định dạng xuất dữ liệu | Exporter/presentation |
| `updateDatabase` | ORM, transaction, SQL | Hạ tầng lưu trữ | Repository |
| `calculateLoyaltyPoints` | Chính sách điểm, lịch sử hoạt động | Loyalty policy | Thành phần loyalty |

Bảng này **gợi ý nơi cần xác minh**, không phải một cách phân lớp bắt buộc cho mọi hệ thống. Một object domain có thể có nhiều method vẫn hợp lý nếu cùng bảo vệ một trách nhiệm và bất biến.

## 9. Phân tích dấu hiệu Feature Envy thay vì “chuyển method bằng số lần truy cập”

Ví dụ:

```ts
function canCancelEnrollment(
  enrollment: EnrollmentRecord,
  nowUtcMs: number
): boolean {
  return enrollment.status === "CONFIRMED"
    && enrollment.confirmedAtUtcMs !== null
    && nowUtcMs - enrollment.confirmedAtUtcMs < 86_400_000;
}
```

Hàm đọc nhiều field của `EnrollmentRecord`. Đây là **tín hiệu có thể liên quan Feature Envy**, nhưng chưa đủ để yêu cầu chuyển method vào record.

Cần hỏi:

- Quy tắc “hủy trong 24 giờ” thuộc **vòng đời ghi danh** hay một policy hoàn tiền độc lập?
- `nowUtcMs` được truyền rõ ràng hay method sẽ tự gọi đồng hồ hệ thống?
- Record này có phải chỉ là DTO từ database, không có trách nhiệm domain?
- Quy tắc có version, ngoại lệ theo khóa học hoặc lịch sử giao dịch không?
- Nếu chuyển sang `enrollment.canCancel(now)`, có bảo vệ được bất biến và giảm lặp không?
- Nếu chuyển vào entity, có phải cho entity biết thêm repository, lịch đăng ký, chính sách thị trường hoặc hệ thống thanh toán không?

Nếu câu trả lời cho thấy quy tắc gắn với state của entity và cần được thống nhất ở nhiều nơi, có thể chuyển **hành vi quyết định** vào entity. Nếu nó là một policy phụ thuộc nhiều đối tượng hoặc version, giữ dưới dạng **hàm/đối tượng chính sách** có thể đúng hơn.

### Chuyển behavior không phải là chuyển logic một cách nguyên xi

Có trường hợp hàm bên ngoài chứa cả:

1. Quy tắc quyết định có được hủy.
2. Gọi gateway hoàn tiền.
3. Ghi database.
4. Gửi sự kiện thông báo.

Chỉ **bước xác định tính hợp lệ của chuyển trạng thái** có thể thuộc entity. Những bước có I/O và cơ chế phục hồi nên ở tầng điều phối phù hợp. Nếu chuyển toàn bộ vào entity, ta có thể tạo một **Data Class đã được “sửa” nhưng biến thành God Object**.

## 10. Giá trị bất biến: đôi khi một hàm thuần túy là câu trả lời tốt nhất

Trong phong cách **data-oriented** hoặc **functional core, imperative shell**, dữ liệu bất biến và các hàm thuần túy có thể tách nhau có chủ đích. Đây không phải dấu hiệu cần “chữa” bằng cách chuyển hàm vào class.

Ví dụ:

```ts
type MoneyVnd = Readonly<{
  amount: number;
}>;

function applyPercentDiscount(
  money: MoneyVnd,
  percent: number
): MoneyVnd {
  return {
    amount: Math.round(money.amount * (100 - percent) / 100)
  };
}
```

Ở đây `MoneyVnd` là record dữ liệu nhỏ. Hàm `applyPercentDiscount` nhận đầu vào và trả kết quả mới, không sửa state bên ngoài. Nếu hệ thống chủ đích dùng mô hình này và giữ validation/đơn vị rõ ràng, không có lý do bắt buộc phải viết `money.applyDiscount(percent)`.

Dẫu vậy, khi tiền là khái niệm quan trọng, có thể cần **value object** kiểm tra số tiền hợp lệ, đơn vị và rounding. Câu hỏi là các bất biến được **bảo vệ ở đâu**, chứ không phải chúng được bảo vệ bằng cú pháp method hay function.

### Đừng nhầm “immutable” với “hợp lệ”

`Readonly<MoneyVnd>` của TypeScript không tự kiểm tra `amount` âm, NaN hoặc quá lớn, và chủ yếu là ràng buộc ở thời điểm biên dịch. Một record bất biến vẫn có thể **không hợp lệ về nghiệp vụ**. Nếu tính đúng đắn yêu cầu kiểm soát ở mọi nơi, có thể dùng hàm khởi tạo có validation hoặc class/value object phù hợp.

## 11. Khi nào Extract Class hoặc Value Object có ích?

Nếu một nhóm field có **bất biến chung** và liên tục đi cùng nhau, việc tách thành một khái niệm có tên có thể hữu ích, nhưng không nhất thiết phải chứa nhiều method.

Ví dụ, một địa chỉ giao hàng:

```ts
type DeliveryAddress = Readonly<{
  streetLine: string;
  wardCode: string;
  districtCode: string;
  provinceCode: string;
}>;
```

Nếu một loạt hàm phải kiểm tra đồng thời tính hợp lệ của các mã khu vực, có thể bổ sung factory hoặc value object để bảo vệ quy tắc. Nếu nó chỉ là **projection đọc từ API**, một record có tên vẫn có thể đủ.

| Dấu hiệu | Kỹ thuật có thể cân nhắc | Lý do |
| --- | --- | --- |
| Nhiều setter sửa cùng bất biến | **Encapsulate Field / domain method** | Không cho caller tạo trạng thái trung gian sai |
| Một cụm field có bất biến riêng | **Extract Class / Value Object** | Đặt tên và quản lý tính hợp lệ của khái niệm |
| Method bên ngoài dùng nhiều state nội bộ của entity | **Move Method**, nếu đúng ownership | Đưa quy tắc về gần dữ liệu được sở hữu |
| Logic dùng nhiều domain object | **Domain Policy / Service / pure function** | Tránh ép một đối tượng sở hữu quy tắc không thuộc về nó |
| Class chỉ làm serialization/persistence | **Giữ data class/DTO** | Hợp đồng trao đổi hoặc hạ tầng không cần business method |
| Một kiểu đang có quá nhiều behavior | **Extract Class / Split Responsibilities** | Giảm lý do thay đổi độc lập trong một lớp |
| Một số getter giúp presentation | **Giữ projection hoặc mapper** | Tránh kết hợp UI với domain |

**Trích xuất cần giảm sự phân tán trách nhiệm mà không tạo thêm các lớp chỉ chuyển tiếp không cần thiết.**

## 12. Phân biệt truy cập dữ liệu hợp lệ với rò rỉ quyền thay đổi

Không phải việc đọc nhiều field là xấu. Báo cáo, serializer, mapper và phép chiếu dữ liệu **có lý do hợp lệ để đọc nhiều trường**. Rủi ro lớn hơn thường xuất hiện khi mọi thành phần **đều được phép ghi** state nội bộ.

So sánh:

```ts
// DTO chỉ phục vụ hiển thị: dữ liệu được sao chép ra ngoài.
const response: EnrollmentResponse = {
  id: snapshot.id,
  status: snapshot.status,
  paidAmountVnd: snapshot.paidAmountVnd,
  confirmedAtUtcMs: snapshot.confirmedAtUtcMs
};
```

với:

```ts
// Không tốt nếu đây là trạng thái domain cần bảo vệ.
domainEnrollment.status = "CONFIRMED";
domainEnrollment.paidAmountVnd = 100_000;
domainEnrollment.confirmedAtUtcMs = Date.now();
```

Trong trường hợp thứ hai, caller có thể cập nhật từng phần hoặc vượt qua chính sách. Nhưng nếu một persistence mapper **đang khôi phục trạng thái đã được xác minh**, thao tác gán trực tiếp có thể được thiết kế trong một boundary riêng. Phải xem **tính hợp lệ và quyền sở hữu** chứ không tuyệt đối cấm mọi phép gán.

### Vấn đề getter của collection mutable

```ts
class EnrollmentGroup {
  constructor(private readonly members: string[]) {}

  getMembers(): string[] {
    return this.members;
  }
}

const members = group.getMembers();
members.push("UNAUTHORIZED_MEMBER");
```

Nếu `EnrollmentGroup` có quy tắc kiểm soát số lượng hoặc điều kiện tham gia, việc trả trực tiếp mảng mutable cho caller có thể phá bất biến. Cân nhắc trả snapshot/copy, readonly view phù hợp hoặc cung cấp operation có nghĩa như `addEligibleMember`.

Tuy nhiên, copy collection có chi phí; thiết kế nên cân nhắc hiệu năng và ngữ nghĩa ownership. `readonly string[]` trong TypeScript cũng không tự ngăn tất cả hình thức mutation runtime.

## 13. Cách dùng chỉ số và lịch sử thay đổi

Các chỉ số giúp xác định **nơi cần phân tích**, không phán quyết Data Class:

| Bằng chứng | Điều cho biết | Giới hạn |
| --- | --- | --- |
| Tỷ lệ field so với method | Lớp có thiên hướng dữ liệu hay hành vi | DTO cố ý chỉ có field là hợp lệ |
| Số setter công khai | Có nhiều đường ghi state từ bên ngoài không? | ORM và framework có thể cần setter |
| Số nơi cập nhật cùng nhóm field | Bất biến có bị phân tán không? | Mapper có thể gán nhiều field nhưng không sở hữu nghiệp vụ |
| Số method ngoài đọc sâu dữ liệu của lớp | Ứng viên Feature Envy | Serializer/report cũng đọc nhiều field hợp lệ |
| Change coupling | Một thay đổi quy tắc khiến nhiều nơi phải sửa? | Commit reformat và migration có thể gây nhiễu |
| Lỗi hồi quy về trạng thái | Quy tắc được kiểm tra thiếu nhất quán không? | Cần điều tra root cause, không tự quy cho Data Class |
| Test setup cost | Có phải dựng cả DB/SDK để test một bất biến đơn giản? | Test phức tạp có thể do hạ tầng chứ không phải vì data class |
| Số consumer của DTO/schema | Hợp đồng trao đổi có ổn định và công khai không? | Không thể tự đổi class thành entity và phá client |

Một dấu hiệu thực tế: khi thêm trường `confirmedAtUtcMs`, nhóm phải sửa 5 vị trí tự gán `status = CONFIRMED`, trong đó một nơi bỏ quên timestamp. Đó là bằng chứng mạnh cho việc **quy tắc chuyển trạng thái bị rải rác**, hơn là chỉ nhìn thấy lớp có 7 trường và 0 method.

## 14. Test nào cần có trước khi chuyển hành vi?

Việc đổi từ data class sang domain entity hoặc đưa logic từ hàm ngoài vào trong class có thể làm thay đổi **API, trạng thái, lỗi và thứ tự side effect**. Test phải bảo vệ đúng phạm vi:

| Mục tiêu | Ví dụ test |
| --- | --- |
| Chuyển trạng thái hợp lệ | `PENDING` được xác nhận sau khi có bằng chứng thanh toán; snapshot có tiền và thời điểm |
| Chuyển trạng thái không hợp lệ | `CONFIRMED` hoặc `CANCELLED` không được xác nhận lần nữa ngoài hợp đồng |
| Bất biến khi lỗi | Một input lỗi không để state bị cập nhật dở |
| Chính sách học phí | COMMUNITY miễn phí; REGULAR PREMIUM giảm 10%; REGULAR STANDARD giữ nguyên |
| API/DTO tương thích | Field, tên, nullability và định dạng JSON không đổi ngoài ý định |
| Persistence | ORM/mapper lưu và khôi phục entity đúng, gồm bản ghi lịch sử |
| Tích hợp thanh toán | Gateway thất bại không chốt trạng thái; retry và idempotency được kiểm ở tầng phù hợp |
| Tính đồng thời | Hai yêu cầu xác nhận song song không gây double charge hoặc trạng thái sai |
| Hành vi lịch sử | Phiếu thu/hóa đơn đã phát hành không tự tính lại với policy mới |

### Ví dụ unit test cho entity

```ts
// Pseudocode theo phong cách Jest/Vitest.
const enrollment = new Enrollment("ENR-100");

enrollment.recordConfirmedPayment(90_000, 1_800_000_000_000);

expect(enrollment.snapshot()).toEqual({
  id: "ENR-100",
  status: "CONFIRMED",
  paidAmountVnd: 90_000,
  confirmedAtUtcMs: 1_800_000_000_000
});

expect(() => {
  enrollment.recordConfirmedPayment(90_000, 1_800_000_000_001);
}).toThrow("INVALID_ENROLLMENT_STATE");
```

Đây là **test thuần túy cho state transition**, không bảo đảm transaction giữa gateway và database. Cần test tích hợp cho cơ chế thực sự xác nhận thanh toán và xử lý concurrency. Ngoài ra, timestamp trong ví dụ chỉ là một số hữu hạn, chưa xác minh đơn vị hoặc miền thời gian theo yêu cầu sản phẩm.

### Test riêng cho policy

```ts
expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  courseType: "REGULAR",
  membershipTier: "PREMIUM"
})).toBe(90_000);

expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  courseType: "COMMUNITY",
  membershipTier: "PREMIUM"
})).toBe(0);
```

Điều này cho thấy một **policy thuần túy vẫn có thể được kiểm thử độc lập** dù không phải method trên `Enrollment`. Khi tất cả trách nhiệm được phân định đúng, việc chia data và behavior ở một số tầng là chủ đích chứ không phải smell.

### Đừng trộn sửa bug và refactoring

Nếu trước đây code cho phép `paidAmountVnd` âm, thêm validation chặn số âm là **thay đổi hành vi**. Nó có thể rất cần thiết, nhưng nên có hợp đồng nghiệp vụ, test và giải thích riêng; không mô tả như một phép Move Method chỉ đổi cấu trúc.

## 15. Quy trình ra quyết định: thêm method hay giữ data-only?

Một quy trình có thể áp dụng trong code review:

```mermaid
flowchart TD
    A["Phát hiện kiểu chỉ có dữ liệu"] --> B["Xác định vai trò: DTO, event, row, read model hay domain entity?"]
    B --> C["Tìm quy tắc và nơi đọc/ghi dữ liệu"]
    C --> D{"Có bất biến bị phân tán hoặc sửa sai? "}
    D -- "Không" --> E["Giữ data-only khi đúng mục đích"]
    D -- "Có" --> F["Xác định nơi sở hữu trạng thái và quy tắc"]
    F --> G{"Quy tắc gắn trực tiếp lifecycle của entity?"}
    G -- "Có" --> H["Cân nhắc encapsulate + domain operation"]
    G -- "Không" --> I["Cân nhắc policy, pure function hoặc service"]
    H --> J["Khóa hành vi, API, persistence, tích hợp bằng test"]
    I --> J
    J --> K["Refactor nhỏ và đánh giá lại coupling"]
```

Thực hiện tuần tự:

1. **Nêu vấn đề cụ thể:** “Hai nơi chuyển trạng thái nhưng một nơi quên timestamp”, thay vì “class thiếu method”.
2. **Xác định vai trò của kiểu:** DTO, query projection, database record, command, event, entity hay value object?
3. **Liệt kê reader, writer và side effect:** ai đọc, ai viết, ai có quyền quyết định, ai chỉ biểu diễn dữ liệu?
4. **Tìm bất biến và lý do thay đổi:** các field nào bắt buộc nhất quán; quy tắc nào thường thay đổi cùng nhau?
5. **Phân biệt chính sách với vòng đời:** tính giá có thể là pure policy, còn chuyển trạng thái thuộc entity.
6. **Chọn ranh giới nhỏ nhất có ích:** không thêm method chỉ để có method; không tạo service chỉ để chuyển tiếp lời gọi.
7. **Khóa hành vi bằng test:** giá trị, lỗi, trạng thái, API và dữ liệu lưu tùy phạm vi thay đổi.
8. **Chuyển một trách nhiệm trước:** bảo vệ bất biến mà không đồng thời đổi policy hoặc transaction.
9. **Đánh giá lại:** logic có bớt phân tán không, hay đã tạo Large Class/Feature Envy mới?
10. **Ghi điều chưa xác minh:** caller ngoài repository, ORM lifecycle, concurrency hoặc policy version phải được làm rõ trước khi thay đổi sâu.

### Mẫu ghi chú quyết định trong pull request

```text
Kiểu đang xem: EnrollmentRecord
Vai trò thực tế: [DTO / database row / domain entity / read model]
Smell quan sát: [quy tắc phân tán, setter không bảo vệ bất biến, ...]
Dữ liệu được đọc/ghi tại: [...]
Bất biến cần giữ: [...]
Lý do thay đổi: [...]
Quyết định:
  - Giữ data-only cho: [...]
  - Đặt operation trong entity: [...]
  - Đặt hàm/policy ngoài entity: [...]
Không di chuyển: [persistence, email, formatting, ...]
Rủi ro: [caller, schema, state, side effect, đồng thời, version]
Test: [unit, characterization, integration, contract]
Điều chưa biết: [...]
```

## 16. Bài tập thực hành: có nên “chữa” mọi data class?

Xem bốn kiểu trong hệ thống khóa học:

```ts
type CourseSummaryResponse = Readonly<{
  id: string;
  title: string;
  listPriceVnd: number;
}>;

type CoursePriceInput = Readonly<{
  listPriceVnd: number;
  membershipTier: "STANDARD" | "PREMIUM";
  courseType: "REGULAR" | "COMMUNITY";
}>;

class EnrollmentDraft {
  constructor(
    public status: "DRAFT" | "SUBMITTED",
    public submittedAtUtcMs: number | null
  ) {}
}

type EnrollmentSubmittedEvent = Readonly<{
  enrollmentId: string;
  submittedAtUtcMs: number;
  schemaVersion: 1;
}>;
```

Và các hàm sau:

```ts
function submitFromController(
  draft: EnrollmentDraft,
  nowUtcMs: number
) {
  draft.status = "SUBMITTED";
  draft.submittedAtUtcMs = nowUtcMs;
}

function submitFromJob(
  draft: EnrollmentDraft,
  nowUtcMs: number
) {
  draft.status = "SUBMITTED";
  // Quên cập nhật submittedAtUtcMs.
}

function formatCoursePrice(
  data: CourseSummaryResponse,
  locale: string
): string {
  return new Intl.NumberFormat(locale, {
    style: "decimal",
    maximumFractionDigits: 0
  }).format(data.listPriceVnd);
}
```

### Câu hỏi

1. Kiểu nào có lý do rõ ràng để **chỉ chứa dữ liệu**, kể cả khi không có method?
2. Kiểu nào đáng điều tra về **bất biến bị phân tán**? Bằng chứng cụ thể nằm ở đâu?
3. Nếu thêm `submit(nowUtcMs)` vào `EnrollmentDraft`, method phải kiểm tra điều kiện nào để tránh trạng thái sai?
4. Có nên chuyển `formatCoursePrice` vào `CourseSummaryResponse` không? Vì sao?
5. `CoursePriceInput` nên tự gọi gateway hoặc database để tính tiền không? Vị trí phù hợp hơn cho quy tắc giá là gì?
6. Vì sao không nên đưa `sendNotification()` vào `EnrollmentSubmittedEvent`?
7. Hãy thiết kế ít nhất **ba test** để bảo vệ thay đổi trạng thái và một **contract test** cho event/response.
8. Nêu một tình huống mà `EnrollmentDraft` chỉ là **persistence DTO** và việc tạo domain method trên đó có thể sai ranh giới kiến trúc.
9. Nếu chuyển các field từ record sang entity, cần kiểm tra điều gì về ORM, serializer và dữ liệu lịch sử?

### Gợi ý đối chiếu

- `CourseSummaryResponse` là API projection; `CoursePriceInput` là đầu vào thuần dữ liệu; `EnrollmentSubmittedEvent` là sự kiện đã xảy ra. Không kiểu nào buộc phải chứa business method.
- `EnrollmentDraft` đáng điều tra nếu nó là **đối tượng sở hữu trạng thái nghiệp vụ**: hai hàm bên ngoài trực tiếp sửa state, một hàm bỏ quên timestamp.
- Một operation `submit(now)` có thể kiểm tra `status === "DRAFT"`, timestamp hợp lệ và cập nhật `status` cùng `submittedAtUtcMs`. **Nếu dữ liệu có trạng thái khác hoặc cơ chế idempotency**, cần xác minh hợp đồng bổ sung.
- `formatCoursePrice` là formatting phụ thuộc locale, thường thuộc presentation layer, không nhất thiết thuộc DTO.
- Tính giá có thể là policy/hàm thuần túy; việc thu tiền, lưu DB và gửi notification thuộc tầng điều phối/tích hợp phù hợp.
- Event payload không phải executor. Replay event không được tự động thực hiện một giao dịch mới chỉ vì payload chứa method.
- Test nên kiểm tra chuyển `DRAFT` → `SUBMITTED`, từ chối submit lặp nếu nghiệp vụ yêu cầu, và không thay state khi input lỗi; contract test bảo vệ các field của `EnrollmentSubmittedEvent`.
- Nếu `EnrollmentDraft` chỉ ánh xạ bản ghi persistence, có thể cần **tạo một domain entity riêng** thay vì trộn logic nghiệp vụ với ORM row.
- Không có một kiến trúc duy nhất đúng cho mọi hệ thống; phải xác minh **vai trò, bất biến và các ràng buộc tích hợp**.

## 17. Ghi nhớ

**Data Class chỉ trở thành vấn đề thiết kế khi dữ liệu có bất biến hoặc trách nhiệm đáng được sở hữu rõ ràng nhưng các quy tắc lại bị phân tán, thường cho phép nhiều caller sửa state trực tiếp.** Một DTO hoặc record không có method nghiệp vụ vẫn có thể rất đúng mục đích.

Khi thấy một kiểu chỉ chứa dữ liệu, hãy hỏi:

1. **Nó biểu diễn snapshot để trao đổi, hay sở hữu trạng thái cần bảo vệ?**
2. **Hành vi nào thực sự thuộc về bất biến/lifecycle của nó, và hành vi nào thuộc policy hoặc tầng bên ngoài?**
3. **Đưa logic vào đối tượng có giảm phân tán mà không kéo theo phụ thuộc và trách nhiệm không liên quan không?**

Đích đến không phải “mọi data class phải có behavior”, mà là **bất biến được bảo vệ ở đúng nơi, các phép tính có hợp đồng rõ, và những kiểu chỉ có nhiệm vụ mang dữ liệu được phép tiếp tục đơn giản**. Chỉ refactor khi điều đó cải thiện tính đúng đắn và khả năng bảo trì theo bằng chứng, không vì một quy tắc hình thức về số lượng method.
