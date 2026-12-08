# Lựa chọn đa hình khi hành vi thay đổi theo một khái niệm có ý nghĩa

## Mục tiêu bài học

Trong chương **Điều kiện lặp lại (Repeated Conditionals)**, một dấu hiệu thường gặp là nhiều phương thức cùng kiểm tra một giá trị phân loại — như loại khóa học, loại giao dịch, phương thức giao hàng hoặc trạng thái hợp đồng — rồi rẽ nhánh để xử lý. Khi bổ sung một loại mới, lập trình viên có thể phải tìm và sửa nhiều `if/else` hoặc `switch` ở các vị trí khác nhau. Một nơi bị bỏ sót có thể trả kết quả không nhất quán.

**Đa hình (polymorphism)** là một lựa chọn để đặt các cách thực hiện khác nhau sau một hợp đồng chung, giúp bên gọi yêu cầu một hành vi mà không cần biết toàn bộ chi tiết của từng biến thể. Nhưng **không phải cứ thấy `switch` là phải tạo interface và nhiều subclass**. Nếu quy tắc chỉ là một bảng tham số nhỏ, một hàm thuần túy với discriminated union có thể rõ, dễ kiểm thử và ít lớp hơn.

Bài học này tập trung vào câu hỏi: **Khi nào hành vi thay đổi theo một khái niệm nghiệp vụ có ý nghĩa đủ để việc dùng đa hình thực sự cải thiện thiết kế?** Đây là một phần của quá trình học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kết hợp **ngữ cảnh, test, chỉ số và bằng chứng về thay đổi** để chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Sau bài học, bạn có thể:

- Nhận diện các điều kiện lặp theo **cùng một trục biến thể** trong nhiều đường xử lý.
- Phân biệt **lặp cú pháp**, **lặp quyết định nghiệp vụ** và các nhánh chỉ tình cờ cùng dùng một enum.
- Xác định trục biến thể có **ý nghĩa, hợp đồng chung và trách nhiệm thay đổi độc lập** hay không.
- So sánh **polymorphism/Strategy**, **exhaustive switch trên discriminated union**, **bảng tra cứu** và **hàm thuần túy**.
- Thiết kế đa hình mà vẫn bảo vệ **bất biến chung, hành vi trả về, lý do từ chối và tương thích phiên bản**.
- Kiểm thử từng biến thể, ranh giới thời gian, tích hợp và trường hợp một nơi sửa nhưng nơi khác bị bỏ sót.
- Tránh những rủi ro như subclass explosion, interface quá rộng, fallback âm thầm, factory phức tạp và tổng quát hóa sớm.

## 1. Repeated Conditionals thực chất báo hiệu điều gì?

Xét một hệ thống học trực tuyến hỗ trợ ba hình thức mở quyền truy cập:

- **RECORDED:** học viên xem video đã ghi, quyền truy cập có thể hết hạn.
- **LIVE:** học viên vào lớp trực tiếp trong một khoảng thời gian xác định.
- **MENTORED:** học viên được truy cập khi người hướng dẫn đã phê duyệt.

Để quyết định học viên có thể vào nội dung học hay không, nhiều phần mã cùng kiểm tra `course.kind`:

```ts
if (course.kind === "RECORDED") {
  // Kiểm tra thời điểm hết hạn.
} else if (course.kind === "LIVE") {
  // Kiểm tra cửa sổ thời gian diễn ra lớp.
} else if (course.kind === "MENTORED") {
  // Kiểm tra phê duyệt của người hướng dẫn.
}
```

Nếu cùng một phân loại được dùng ở **API cho phép mở khóa**, **trang hiển thị trạng thái**, **job thông báo** và **báo cáo**, việc thêm loại `COHORT` có thể kéo theo sửa rải rác.

Tuy nhiên, cần phân biệt:

1. **Nhiều nhánh trong một hàm:** có thể chỉ là một điểm lựa chọn rõ ràng; chưa phải vấn đề.
2. **Cùng một quy tắc bị lặp ở nhiều hàm:** nguy cơ sửa một nơi mà quên nơi khác.
3. **Nhiều chức năng khác nhau cùng kiểm tra một enum:** không tự động chứng minh chúng nên chuyển vào một hierarchy duy nhất.
4. **Những biến thể có logic và vòng đời riêng:** có thể là trường hợp đa hình phát huy giá trị.

**Mục tiêu không phải xóa tất cả điều kiện.** Mục tiêu là để **quy tắc thuộc về mỗi biến thể được sở hữu rõ ràng** và giảm nhu cầu liệt kê cùng các loại ở khắp nơi.

### Các dấu hiệu quan sát

| Dấu hiệu | Khó khăn có thể gây ra | Cần kiểm chứng |
| --- | --- | --- |
| Cùng enum được `switch` ở nhiều module | Thêm loại mới phải sửa rải rác | Các nhánh có cùng một trách nhiệm nghiệp vụ không? |
| Mỗi nhánh chứa thuật toán khác biệt rõ | Một hàm biết quá nhiều chi tiết | Có thể giao cho một đối tượng/chính sách theo biến thể không? |
| Một nơi thêm loại mới, nơi khác bỏ sót | Kết quả hoặc lỗi không nhất quán | Có contract test liên đường không? |
| Nhiều `if` chỉ chọn hằng số khác nhau | Cấu trúc code dài hơn logic thật | Có thể dùng bảng dữ liệu có tên không? |
| Nhánh có nhiều side effect và phụ thuộc | Khó bảo vệ thứ tự, retry và transaction | Có nên giữ điều phối ở application service không? |
| Các biến thể có trường bắt buộc riêng | Dùng nhiều field optional không hợp lệ | Có thể dùng discriminated union/value object không? |

Một “trục biến thể” là **chiều mà theo đó hành vi thực sự thay đổi**, ví dụ **hình thức truy cập khóa học**. Không nên nhầm nó với một cờ kỹ thuật như `useNewAlgorithm` hay `enableDebug` khi cờ không biểu diễn một khái niệm nghiệp vụ ổn định.

## 2. Điều kiện lặp chưa đủ để kết luận cần đa hình

Phân tích hai ví dụ.

### Ví dụ A: một bảng tỷ lệ đơn giản

```ts
function cancellationRate(kind: "STANDARD" | "FLEXIBLE"): number {
  if (kind === "STANDARD") return 0.10;
  return 0.05;
}
```

Nếu hai loại chỉ khác **một con số** và các bước còn lại giống nhau, tạo hai class `StandardCancellationStrategy` và `FlexibleCancellationStrategy` có thể là **Premature Generalization**. Bảng ánh xạ hoặc một hàm đơn giản thường dễ hiểu hơn.

```ts
const CANCELLATION_RATE = {
  STANDARD: 0.10,
  FLEXIBLE: 0.05
} as const;

type CancellationKind = keyof typeof CANCELLATION_RATE;

function cancellationRate(kind: CancellationKind): number {
  return CANCELLATION_RATE[kind];
}
```

Cấu trúc này thể hiện rõ rằng **sự khác biệt nằm ở dữ liệu**, không nằm ở thuật toán.

### Ví dụ B: hành vi theo loại có cấu trúc khác nhau

Một loại khóa học được mở theo **hạn sử dụng**, loại khác theo **cửa sổ giờ học**, loại thứ ba theo **phê duyệt của người hướng dẫn**. Các biến thể có:

- Dữ liệu riêng, không phải chỉ một tỷ lệ khác.
- Điều kiện cho phép truy cập khác nhau.
- Lý do từ chối và trường hợp biên khác nhau.
- Khả năng được thay đổi độc lập theo hợp đồng từng loại.

Đó là ứng viên tốt hơn cho **đa hình hoặc các policy theo biến thể**. Nhưng trước khi tạo class, vẫn cần xác minh nơi nào thật sự sử dụng logic và số lượng thay đổi trong lịch sử.

### So sánh ngắn

| Câu hỏi | Nghiêng về hàm/bảng dữ liệu | Nghiêng về đa hình |
| --- | --- | --- |
| Sự khác biệt giữa các loại? | Chủ yếu là giá trị cấu hình | Thuật toán, bất biến hoặc quyết định khác nhau |
| Có hợp đồng chung ổn định? | Một công thức chung | Một hành vi có thể gọi giống nhau trên các biến thể |
| Mức độ phát triển từng biến thể? | Hiếm thay đổi, thường đổi cùng nhau | Thay đổi độc lập, có người sở hữu rõ |
| Có nhiều nơi lặp nhánh theo cùng nhiệm vụ? | Ít hoặc một điểm | Nhiều nơi, thường gây bỏ sót |
| Chi phí class/registry? | Có thể lớn hơn lợi ích | Được bù bằng ranh giới và kiểm thử rõ |
| Có plugin/extension thật? | Không | Có, hoặc đã cam kết bằng hợp đồng |

**Bằng chứng về thay đổi và trách nhiệm quan trọng hơn số lượng `switch`.**

## 3. Ví dụ xuyên suốt: ba hình thức truy cập khóa học

Ta xây dựng một mô hình minh họa với các quy tắc sau:

1. Học viên phải có **ghi danh đã xác nhận** trước khi được truy cập bất kỳ loại khóa học nào.
2. **RECORDED:** cho phép nếu thời điểm hiện tại **nhỏ hơn** `expiresAtUtcMs`.
3. **LIVE:** cho phép khi `startsAtUtcMs <= nowUtcMs < endsAtUtcMs`.
4. **MENTORED:** cho phép khi `mentorApproved` là `true`.
5. Khi từ chối, hệ thống cần **lý do có mã rõ ràng** để API và UI diễn giải thống nhất.

Đây là **quy tắc giả định để học thiết kế**, không phải chính sách phổ quát. Dữ liệu thời gian được biểu diễn bằng **Unix timestamp tính theo mili giây**, giả định được chuẩn hóa và kiểm tra tại biên. Trong hệ thống thật còn cần kiểm quyền truy cập theo tenant/người dùng, nguồn trạng thái ghi danh, phiên bản quyền lợi và các quyết định an ninh khác.

### 3.1. Kiểu dữ liệu đầu vào

```ts
type CourseAccessSpec =
  | Readonly<{
      kind: "RECORDED";
      expiresAtUtcMs: number;
    }>
  | Readonly<{
      kind: "LIVE";
      startsAtUtcMs: number;
      endsAtUtcMs: number;
    }>
  | Readonly<{
      kind: "MENTORED";
      mentorApproved: boolean;
    }>;

type AccessContext = Readonly<{
  hasConfirmedEnrollment: boolean;
  nowUtcMs: number;
}>;
```

Discriminated union giúp diễn đạt rằng:

- `RECORDED` có **hạn truy cập**, không cần trường `mentorApproved`.
- `LIVE` có **cửa sổ thời gian**, không có trường `expiresAtUtcMs`.
- `MENTORED` có **quyết định phê duyệt**, không cần các field thời gian của loại khác.

So với một object gồm mọi field đều `?`, union làm giảm các tổ hợp vô nghĩa **tại thời điểm kiểm tra kiểu**. Tuy nhiên, khi dữ liệu đến từ JSON, cần **runtime validation** trước khi coi nó là `CourseAccessSpec`.

### 3.2. Mã ban đầu: hai đoạn cùng rẽ nhánh

```ts
function canOpenCourse(
  spec: CourseAccessSpec,
  context: AccessContext
): boolean {
  if (!context.hasConfirmedEnrollment) {
    return false;
  }

  if (spec.kind === "RECORDED") {
    return context.nowUtcMs < spec.expiresAtUtcMs;
  }

  if (spec.kind === "LIVE") {
    return context.nowUtcMs >= spec.startsAtUtcMs
      && context.nowUtcMs < spec.endsAtUtcMs;
  }

  return spec.mentorApproved;
}

type AccessDenialReason =
  | "NOT_ENROLLED"
  | "EXPIRED"
  | "BEFORE_START"
  | "AFTER_END"
  | "MENTOR_APPROVAL_REQUIRED";

function reasonForBlockedAccess(
  spec: CourseAccessSpec,
  context: AccessContext
): AccessDenialReason | null {
  if (!context.hasConfirmedEnrollment) {
    return "NOT_ENROLLED";
  }

  if (spec.kind === "RECORDED"
      && context.nowUtcMs >= spec.expiresAtUtcMs) {
    return "EXPIRED";
  }

  if (spec.kind === "LIVE") {
    if (context.nowUtcMs < spec.startsAtUtcMs) {
      return "BEFORE_START";
    }
    if (context.nowUtcMs >= spec.endsAtUtcMs) {
      return "AFTER_END";
    }
  }

  // Bỏ sót trường hợp MENTORED chưa được phê duyệt.
  return null;
}
```

Hai hàm có vẻ đơn giản. Nhưng khi học viên thuộc khóa `MENTORED` và chưa được phê duyệt:

- `canOpenCourse` trả `false`.
- `reasonForBlockedAccess` trả `null` — như thể không có lý do từ chối.

Đây là ví dụ **thay đổi/bảo trì không đồng bộ** khi cùng một quyết định bị diễn đạt ở hai nơi. Lỗi có thể khiến UI không giải thích được vì sao bị chặn hoặc API xử lý kết quả mâu thuẫn.

### 3.3. Ma trận hành vi có ý nghĩa

| Biến thể | Điều kiện cho phép (sau khi xác nhận ghi danh) | Lý do từ chối |
| --- | --- | --- |
| RECORDED | `now < expiresAt` | `EXPIRED` |
| LIVE | `startsAt <= now < endsAt` | `BEFORE_START` hoặc `AFTER_END` |
| MENTORED | `mentorApproved === true` | `MENTOR_APPROVAL_REQUIRED` |
| Mọi loại | `hasConfirmedEnrollment === true` | `NOT_ENROLLED` |

**Cột “mọi loại” là bất biến chung**, còn mỗi dòng biến thể là phần cần triển khai riêng. Khi thiết kế đa hình, nên giữ phần chung ở một ranh giới rõ ràng thay vì sao chép sang mọi subclass nếu dễ xảy ra lệch chính sách.

## 4. Nhận diện một trục đa hình có nghĩa

Trước khi viết interface, hãy đặt ra các câu hỏi:

1. **Khái niệm phân loại có thật trong nghiệp vụ không?** `RECORDED`, `LIVE` và `MENTORED` có cách vận hành độc lập, không chỉ là cờ kỹ thuật.
2. **Có một hành vi chung mà mọi loại đều có thể đáp ứng không?** Ví dụ “đánh giá quyền truy cập tại thời điểm xác định”.
3. **Đầu vào và đầu ra chung có ý nghĩa với tất cả biến thể không?** Không nên bắt một policy không có lịch học phải nhận `startsAt` giả.
4. **Các thuật toán có thay đổi độc lập không?** Nếu yêu cầu của LIVE đổi, có cần sửa logic MENTORED không?
5. **Các caller có cần biết loại cụ thể không?** Nếu application service chỉ muốn kết quả cho phép/từ chối, nên ít phụ thuộc vào `kind`.
6. **Có nhiều trách nhiệm bị trộn chung không?** Tính quyền truy cập, gửi email, ghi DB và format UI không nhất thiết thuộc cùng một interface.

Một lựa chọn đa hình tốt thường dựa trên **hành vi chung, khác biệt nội bộ có ý nghĩa và ranh giới quyền sở hữu rõ ràng**.

### Sơ đồ phụ thuộc mong muốn

```mermaid
flowchart TD
    API["API / Application service"] --> SEL["Chọn chính sách theo CourseAccessSpec"]
    SEL --> CONTRACT["CourseAccessPolicy.evaluate(context)"]
    CONTRACT --> R["RecordedAccessPolicy"]
    CONTRACT --> L["LiveAccessPolicy"]
    CONTRACT --> M["MentoredAccessPolicy"]
    CONTRACT --> RESULT["AccessDecision: allowed + reason"]
    API --> AUTH["Xác minh ghi danh/quyền hiện hành"]
```

Các chính sách chỉ **ra quyết định dựa trên input đã được xác nhận**. Tầng ứng dụng vẫn chịu trách nhiệm truy vấn, xác thực, phân quyền, transaction và những side effect cần thiết.

## 5. Đầu tiên, tập trung kết quả thành một quyết định nhất quán

Trước cả khi dùng class, ta có thể sửa vấn đề bằng một **hàm duy nhất** trả về cả kết quả và lý do:

```ts
type AccessDecision =
  | Readonly<{ allowed: true }>
  | Readonly<{
      allowed: false;
      reason: AccessDenialReason;
    }>;

function decideCourseAccess(
  spec: CourseAccessSpec,
  context: AccessContext
): AccessDecision {
  if (!context.hasConfirmedEnrollment) {
    return { allowed: false, reason: "NOT_ENROLLED" };
  }

  switch (spec.kind) {
    case "RECORDED":
      return context.nowUtcMs < spec.expiresAtUtcMs
        ? { allowed: true }
        : { allowed: false, reason: "EXPIRED" };

    case "LIVE":
      if (context.nowUtcMs < spec.startsAtUtcMs) {
        return { allowed: false, reason: "BEFORE_START" };
      }
      return context.nowUtcMs < spec.endsAtUtcMs
        ? { allowed: true }
        : { allowed: false, reason: "AFTER_END" };

    case "MENTORED":
      return spec.mentorApproved
        ? { allowed: true }
        : {
            allowed: false,
            reason: "MENTOR_APPROVAL_REQUIRED"
          };
  }
}
```

Bây giờ caller có thể dựa vào **một quyết định nhất quán**. Đây là giải pháp đơn giản và thường **đủ tốt** nếu quy tắc có ít biến thể, ít thay đổi, không cần module mở rộng riêng.

**Bài học quan trọng:** Refactoring Repeated Conditionals **không mặc định là Replace Conditional with Polymorphism**. Bước đầu tiên đôi khi chỉ là **loại bỏ việc ra cùng một quyết định ở nhiều nơi**.

### Khi nào vẫn cân nhắc đa hình?

Nếu mỗi loại phát triển nhiều thuật toán, có nhiều nhóm sở hữu, hoặc số thay đổi độc lập khiến `decideCourseAccess` ngày càng dài và các nhánh phải xử lý nhiều dữ liệu riêng, việc tách theo policy có thể mang lại lợi ích.

Dùng bản `switch` rõ ràng làm **mốc so sánh**: đa hình phải cải thiện được một khó khăn thực tế, không chỉ thay cú pháp.

## 6. Thiết kế hợp đồng chung trước khi viết subclass

Mọi biến thể cần trả cùng ý nghĩa về quyền truy cập:

```ts
interface CourseAccessPolicy {
  evaluate(context: AccessContext): AccessDecision;
}
```

Hợp đồng ở đây nhỏ và có chủ đích:

- Nhận **ngữ cảnh chung** là trạng thái ghi danh và thời điểm đánh giá.
- Trả **quyết định**; không tự gọi database hoặc API.
- Mọi implementation phải có thể trả một `AccessDecision` hợp lệ.
- Không phải ném `NOT_SUPPORTED` vì “loại này không có method evaluate”.
- Cùng tuân thủ quy tắc chung: **chưa xác nhận ghi danh thì không được vào**.

Một interface như sau đáng nghi hơn:

```ts
interface EverythingCourseStrategy {
  calculateFee(): number;
  issueCertificate(): void;
  sendReminderEmail(): Promise<void>;
  evaluateAccess(context: AccessContext): AccessDecision;
  exportAttendanceCsv(): string;
}
```

Không phải loại khóa học nào cũng có đủ các hành vi đó; một số method sẽ phải ném lỗi `UNSUPPORTED` hoặc làm việc vô nghĩa. Đây là rủi ro vi phạm **Interface Segregation Principle (ISP)** và khả năng thay thế của đa hình.

**Hợp đồng chung nên nói một năng lực có nghĩa với mọi biến thể**. Những trách nhiệm khác — pricing, notification, cấp chứng nhận, xuất báo cáo — có thể thuộc các policy riêng hoặc tầng ứng dụng.

## 7. Ví dụ đa hình với các policy theo hình thức truy cập

Dưới đây là một cách triển khai mang tính minh họa. Mỗi policy giữ phần dữ liệu thuộc biến thể của nó; không có trạng thái tạm giữa các lời gọi.

### 7.1. RECORDED — dựa trên hạn truy cập

```ts
class RecordedAccessPolicy implements CourseAccessPolicy {
  constructor(private readonly expiresAtUtcMs: number) {}

  evaluate(context: AccessContext): AccessDecision {
    if (!context.hasConfirmedEnrollment) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    return context.nowUtcMs < this.expiresAtUtcMs
      ? { allowed: true }
      : { allowed: false, reason: "EXPIRED" };
  }
}
```

### 7.2. LIVE — dựa trên một cửa sổ thời gian

```ts
class LiveAccessPolicy implements CourseAccessPolicy {
  constructor(
    private readonly startsAtUtcMs: number,
    private readonly endsAtUtcMs: number
  ) {}

  evaluate(context: AccessContext): AccessDecision {
    if (!context.hasConfirmedEnrollment) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    if (context.nowUtcMs < this.startsAtUtcMs) {
      return { allowed: false, reason: "BEFORE_START" };
    }

    return context.nowUtcMs < this.endsAtUtcMs
      ? { allowed: true }
      : { allowed: false, reason: "AFTER_END" };
  }
}
```

### 7.3. MENTORED — dựa trên phê duyệt

```ts
class MentoredAccessPolicy implements CourseAccessPolicy {
  constructor(private readonly mentorApproved: boolean) {}

  evaluate(context: AccessContext): AccessDecision {
    if (!context.hasConfirmedEnrollment) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    return this.mentorApproved
      ? { allowed: true }
      : {
          allowed: false,
          reason: "MENTOR_APPROVAL_REQUIRED"
        };
  }
}
```

Mỗi implementation chỉ quan tâm **quy tắc thuộc biến thể của mình**. Nếu nghiệp vụ thay đổi thời gian mở LIVE nhưng không đổi quyền MENTORED, phạm vi logic cần sửa có thể nhỏ hơn.

### 7.4. Một điểm lựa chọn rõ ràng

Ta vẫn cần biết **spec thuộc loại nào** để tạo policy:

```ts
function assertNever(value: never): never {
  throw new Error("UNSUPPORTED_COURSE_KIND");
}

function createCourseAccessPolicy(
  spec: CourseAccessSpec
): CourseAccessPolicy {
  switch (spec.kind) {
    case "RECORDED":
      return new RecordedAccessPolicy(spec.expiresAtUtcMs);

    case "LIVE":
      return new LiveAccessPolicy(
        spec.startsAtUtcMs,
        spec.endsAtUtcMs
      );

    case "MENTORED":
      return new MentoredAccessPolicy(spec.mentorApproved);

    default:
      return assertNever(spec);
  }
}
```

Một `switch` ở **ranh giới chọn implementation** không phải thất bại của đa hình. Quan trọng là các consumer **không phải lặp logic của từng loại** khi thực thi cùng hành vi.

`assertNever` giúp compiler nhắc về biến thể còn thiếu khi union được mở rộng; nhưng một payload JSON chứa `kind` lạ vẫn cần **runtime validation** để tránh tin vào giả định type tĩnh.

### 7.5. Bên gọi làm việc với hợp đồng chung

```ts
function evaluateCourseAccess(
  spec: CourseAccessSpec,
  context: AccessContext
): AccessDecision {
  const policy = createCourseAccessPolicy(spec);
  return policy.evaluate(context);
}

function canOpenFromDecision(
  decision: AccessDecision
): boolean {
  return decision.allowed;
}
```

API có thể dùng `decision.allowed`, còn UI hoặc application service có thể dùng `decision.reason` khi bị từ chối. **Không cần viết lại điều kiện RECORDED/LIVE/MENTORED ở từng nơi**.

Tuy nhiên, nếu các consumer cùng gọi `evaluate`, đừng để client tự gửi `hasConfirmedEnrollment: true` rồi tin ngay. Tầng có thẩm quyền phải lấy hoặc xác minh trạng thái ghi danh và quyền của chính người dùng tại thời điểm phù hợp.

## 8. Tránh sao chép bất biến chung sang mọi policy khi cần mở rộng

Trong ví dụ, ba policy đều có:

```ts
if (!context.hasConfirmedEnrollment) {
  return { allowed: false, reason: "NOT_ENROLLED" };
}
```

Sự lặp này có thể làm lệch hợp đồng khi thêm loại mới. Có hai cách thường được cân nhắc:

**Phương án A — tiền điều kiện tại tầng điều phối:** kiểm ghi danh một lần trước khi gọi policy theo loại; policy chỉ đánh giá **quy tắc truy cập riêng**.

**Phương án B — dùng một helper chung nhỏ:** mọi policy gọi cùng predicate/guard không có side effect, với test bảo vệ.

Ví dụ tách theo phương án A:

```ts
type VariantAccessDecision =
  | Readonly<{ allowed: true }>
  | Readonly<{
      allowed: false;
      reason: Exclude<AccessDenialReason, "NOT_ENROLLED">;
    }>;

interface VariantAccessPolicy {
  evaluateAt(nowUtcMs: number): VariantAccessDecision;
}

function decideWithEnrollmentGuard(
  hasConfirmedEnrollment: boolean,
  nowUtcMs: number,
  policy: VariantAccessPolicy
): AccessDecision {
  if (!hasConfirmedEnrollment) {
    return { allowed: false, reason: "NOT_ENROLLED" };
  }
  return policy.evaluateAt(nowUtcMs);
}
```

Đây là **một thiết kế thay thế**, không phải code có thể trộn nguyên xi với interface `CourseAccessPolicy` ở mục 6 mà không đổi các lớp triển khai. Nếu chọn cách này, các lớp RECORDED/LIVE/MENTORED sẽ triển khai `VariantAccessPolicy` và không tự kiểm `hasConfirmedEnrollment`.

Không có một đáp án tuyệt đối. Nếu một lớp được phép sử dụng độc lập ngoài tầng điều phối, bỏ guard khỏi lớp có thể khiến caller mới quên kiểm tra. Nếu guard bắt buộc cho mọi quyết định và tất cả caller đi qua cổng chung, tập trung guard giúp giảm lặp. **Chọn một hợp đồng nhất quán và kiểm thử đúng nơi cưỡng chế bất biến.**

## 9. Bản đồ thay đổi: lợi ích của đa hình phải đo được

Giả sử có yêu cầu mới:

> “Khóa LIVE cho phép vào phòng học trước giờ bắt đầu 10 phút; RECORDED và MENTORED giữ quy tắc hiện tại.”

Trong thiết kế lặp điều kiện, thay đổi có thể phải cập nhật:

- Hàm `canOpenCourse`.
- Hàm trả lý do bị chặn.
- Endpoint kiểm quyền truy cập.
- Logic bật/tắt nút vào lớp ở giao diện.
- Một job nhắc học viên vào lớp, nếu job đang tự quyết định quyền.

Trong thiết kế có **một quyết định chung**, phần nghiệp vụ có thể tập trung vào `LiveAccessPolicy.evaluate`, còn những nơi dùng chỉ xử lý `AccessDecision`.

### Ma trận minh họa

| Thành phần | Trước: nhiều điều kiện riêng | Sau: hợp đồng quyết định chung |
| --- | --- | --- |
| API access gate | Có thể tự `switch` | Gọi policy |
| Trạng thái nút UI | Có thể tự `switch` | Nhận decision/reason đã chuẩn hóa |
| Job thông báo | Có thể tự `switch` | Sử dụng kết quả hoặc quy tắc thông báo riêng |
| Hợp đồng LIVE | Lẫn trong nhiều hàm | Tập trung ở LIVE policy |
| Hợp đồng chung về ghi danh | Có nguy cơ bị lặp | Được cưỡng chế tại ranh giới được xác nhận |

**Cảnh báo về job thông báo:** nội dung hoặc lịch nhắc có thể có quy tắc riêng với quyền truy cập. Đừng đưa mọi `switch(course.kind)` vào cùng `AccessPolicy` nếu chúng giải quyết **những trách nhiệm khác nhau**.

Một thay đổi sẽ bớt rủi ro khi **đúng phần cần đổi** được cô lập, còn những phần không liên quan không phải sửa. Đó là điều cần đo, không phải số dòng `if` đã xóa.

## 10. Lựa chọn giữa đa hình và discriminated union

Cả hai đều hợp lệ trong TypeScript và nhiều ngôn ngữ hiện đại.

| Tiêu chí | Discriminated union + exhaustive switch | Interface/Strategy polymorphism |
| --- | --- | --- |
| Tập biến thể | Thường hữu ích khi **đóng và biết trước** | Có thể phù hợp khi biến thể mở rộng theo module/đội |
| Thêm loại mới | Compiler nhắc các switch exhaustive cần cập nhật | Thêm implementation; vẫn cần đăng ký/chọn đúng |
| Thêm một operation mới | Có thể viết hàm mới xử lý union | Phải sửa interface và mọi implementation nếu là method mới |
| Thêm biến thể mới | Phải sửa mọi nơi rẽ nhánh | Có thể giảm sửa ở consumer nếu chỉ gọi hợp đồng chung |
| Logic ngắn | Ít boilerplate, dễ đọc | Có thể tạo quá nhiều class |
| Logic dài, khác biệt sâu | Switch dễ dài hoặc trộn trách nhiệm | Dễ tập trung thuật toán mỗi loại |
| Hợp đồng dữ liệu theo loại | Union diễn đạt rất rõ | Class có thể giữ dữ liệu riêng nhưng vẫn cần validation |
| Plugin ngoài repository | Khó nếu union phải biết hết mọi loại | Registry/port có thể phù hợp nếu nhu cầu đã xác nhận |

Đây là **đánh đổi về trục mở rộng**:

- Dự kiến **thêm nhiều hành vi** cho một tập loại cố định? Union với những hàm chuyên biệt có thể rất phù hợp.
- Dự kiến **thêm nhiều loại** nhưng các hành vi chung ổn định? Đa hình có thể giúp giảm thay đổi ở các consumer.
- Không có bằng chứng cho cả hai? Ưu tiên phương án **đơn giản và dễ đọc nhất hiện tại**.

Không nên dùng “mọi điều kiện sẽ thành polymorphism” như một quy tắc kiến trúc bất biến.

## 11. Khi bảng dữ liệu tốt hơn Strategy

Một phản ví dụ quan trọng: các loại có cùng công thức nhưng khác **tham số**.

```ts
type MemberTier = "STANDARD" | "PLUS" | "PREMIUM";

const DISCOUNT_BASIS_POINTS: Readonly<Record<MemberTier, number>> = {
  STANDARD: 0,
  PLUS: 500,
  PREMIUM: 1_000
};

function discountVnd(
  subtotalVnd: number,
  tier: MemberTier
): number {
  const rate = DISCOUNT_BASIS_POINTS[tier];
  return Math.round(subtotalVnd * rate / 10_000);
}
```

Nếu quy tắc thật sự chỉ là “một mức giảm theo hạng”, một bảng có tên rất dễ xem và kiểm tra. Tạo ba class chỉ để trả ba hằng số thường làm số lượng điểm bảo trì tăng mà không bảo vệ thêm bất biến.

**Tuy nhiên**, khi từng loại có:

- Công thức khác hẳn nhau.
- Dữ liệu riêng với validation khác.
- Lịch sử phiên bản và người sở hữu độc lập.
- Hiệu ứng phụ hoặc quá trình phối hợp riêng.

thì cân nhắc các policy tương ứng. Trường hợp cuối cần thận trọng: **đa hình không có nghĩa side effect nào cũng phải chuyển vào strategy**; có thể giữ policy thuần túy và để tầng ứng dụng xử lý I/O.

## 12. Tránh hierarchy phát nổ khi có nhiều trục biến thể

Giả sử quyền truy cập còn phụ thuộc:

- Hình thức khóa học: RECORDED, LIVE, MENTORED.
- Hạng người học: STANDARD, PREMIUM.
- Khu vực: VN, GLOBAL.
- Policy version: V1, V2.

Nếu tạo subclass cho từng tổ hợp, số lớp lý thuyết có thể là:

\[
3 \times 2 \times 2 \times 2 = 24
\]

Đây là **số tổ hợp lý thuyết**, không có nghĩa có 24 hành vi sản phẩm hợp lệ. Một số trục có thể độc lập, một số kết hợp không được hỗ trợ.

Ví dụ tên class như `PremiumGlobalLiveAccessPolicyV2` là dấu hiệu phải xem lại: có đang trộn **bốn chiều trách nhiệm** trong một hierarchy không?

### Cách tách trách nhiệm theo trục

- **CourseAccessPolicy:** tính điều kiện mở theo hình thức khóa học.
- **Enrollment/Authorization:** xác minh người học và tenant có quyền đối với khóa học.
- **EntitlementPolicy:** quyết định quyền lợi theo hạng hoặc hợp đồng, nếu nghiệp vụ thật có.
- **PolicyVersionSelector:** chọn quy tắc theo ngày hiệu lực hoặc version, nếu cần tái hiện lịch sử.

Những thành phần này có thể là **hàm, record hoặc service nhỏ**, không nhất thiết mỗi thứ là một hierarchy. Mục tiêu là tránh nhân các biến thể trực giao thành một số lượng class không kiểm soát.

**Composition thường hữu ích hơn inheritance nhiều tầng** khi các chiều thay đổi thực sự độc lập. Nhưng nếu tất cả điều kiện đơn giản, một hàm duy nhất với các kiểu rõ ràng có thể vẫn là phương án tốt hơn.

## 13. Hợp đồng thay thế: mọi biến thể phải thực sự đáp ứng cùng yêu cầu

Một nguy cơ khi “dùng đa hình cho đủ” là thiết kế interface khiến một số implementation phải **ném lỗi không hỗ trợ**, trả giá trị giả hoặc thay đổi ý nghĩa kết quả.

Ví dụ đáng nghi:

```ts
interface CourseMode {
  getRecordingUrl(): string;
  getLiveRoomUrl(): string;
  getMentorApprovalId(): string;
}
```

`RECORDED` không có phòng LIVE; `LIVE` không nhất thiết có recording; `MENTORED` có thể không có cả hai. Nếu implementation trả chuỗi rỗng hoặc ném `UNSUPPORTED`, caller không thể tin vào hợp đồng interface.

Một hợp đồng **có ý nghĩa chung** như `evaluate(context): AccessDecision` dễ thay thế hơn. Tuy nhiên, phải kiểm:

- Cùng ý nghĩa của `allowed: true`.
- Cùng nguyên tắc về quyền ghi danh.
- Cùng đơn vị và cách diễn giải `nowUtcMs`.
- Không implementation nào trả `allowed: true` khi thực tế chưa được xác nhận điều kiện cần.
- Lý do từ chối có tính tương thích với API và UI.
- Lỗi dữ liệu không hợp lệ được xử lý theo hợp đồng đã chốt.

Đây là cách áp dụng tinh thần **Liskov Substitution Principle (LSP)**: một consumer dùng interface chung không phải biết trick hoặc ngoại lệ ngầm của từng lớp.

### Không lạm dụng subclass mặc định

Nếu lớp cha có `evaluate()` trả `{allowed: true}` như mặc định và subclass nào quên override sẽ tự mở quyền, đó là lỗi thiết kế nguy hiểm. Khi một hành vi **bắt buộc phải được triển khai**, dùng interface/abstract method và test để ngăn fallback thiếu căn cứ.

Đặc biệt với **ủy quyền truy cập**, “không nhận diện được loại mới thì cho qua” là lựa chọn nguy hiểm. Có thể áp dụng mặc định **từ chối an toàn** theo hợp đồng bảo mật, nhưng cũng cần trả lỗi đúng nghĩa và không che giấu cấu hình sai.

## 14. Đa hình không thay thế validation, version và bảo mật

Đoạn mã Strategy ở trên minh họa cách tổ chức thuật toán, **chưa phải hệ thống phân quyền production**. Trước khi dùng với dữ liệu thật, cần xác minh ít nhất:

| Vấn đề | Câu hỏi | Hành động cần xét |
| --- | --- | --- |
| **Dữ liệu đầu vào** | Timestamp có hữu hạn, đúng đơn vị và nhất quán không? | Runtime schema validation tại biên |
| **Cửa sổ LIVE** | `startsAtUtcMs < endsAtUtcMs` luôn đúng không? | Bảo vệ bất biến khi tạo lịch |
| **Nguồn ghi danh** | `hasConfirmedEnrollment` đến từ server đáng tin hay client tự gửi? | Xác minh từ nguồn có thẩm quyền |
| **Phê duyệt mentor** | Cờ đã được cập nhật và thuộc đúng học viên/khóa học chưa? | Kiểm tra ownership và trạng thái hiện tại |
| **Ngữ cảnh tenant** | Course/enrollment có thuộc cùng tenant và principal không? | Ủy quyền ở tầng application/domain phù hợp |
| **Thời điểm đánh giá** | Lấy từ đồng hồ nào, chụp lúc nào? | Truyền thời điểm rõ ràng, tránh đọc `Date.now()` khác nhau |
| **Version chính sách** | Đơn cũ có dùng cùng quy tắc mới không? | Chọn policy version/snapshot khi có yêu cầu |
| **Khả năng dùng lại object** | Policy giữ state per-request hay cache một snapshot đã cũ? | Xác định lifecycle và cập nhật đúng lúc |

Một policy có thể là **đối tượng bất biến chứa snapshot**. Nếu khóa MENTORED được phê duyệt sau khi policy được tạo, một instance `MentoredAccessPolicy(false)` được cache dài hạn có thể trả kết quả cũ. Không phải cứ “dùng class” là trạng thái được cập nhật tự động.

Khi có dữ liệu thay đổi theo request, nên tạo policy từ **snapshot hiện hành** hoặc thiết kế hợp đồng lấy state có kiểm soát, tránh đưa I/O ẩn vào mọi `evaluate()` không cần thiết.

## 15. Kiểm thử hành vi: bắt đầu từ hợp đồng trước khi refactoring

Trước khi chuyển `if/else` sang polymorphism, phải ghi nhận kết quả **đang được cam kết**. Nếu code cũ có bug (ví dụ MENTORED bị thiếu reason), hãy phân biệt:

1. **Characterization test:** mô tả hành vi đang xảy ra, kể cả sai khác cũ để xác định vùng ảnh hưởng.
2. **Business/contract test:** mô tả hành vi **đúng** theo yêu cầu đã xác nhận.
3. **Refactoring:** thay cấu trúc code, giữ đúng các hành vi không có chủ đích sửa.
4. **Bug fix riêng hoặc được ghi rõ:** sửa hành vi sai và cập nhật test mong muốn.

Không khẳng định “giữ nguyên hành vi” nếu mục tiêu thật sự là **bổ sung lý do từ chối còn thiếu**. Đó là thay đổi hành vi có ích nhưng phải được review và kiểm thử minh bạch.

### 15.1. Bảng trường hợp biên

Giả định `nowUtcMs` và các mốc thời gian là số mili giây hợp lệ.

| Loại | Trạng thái | Thời điểm/ngữ cảnh | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| RECORDED | Đã ghi danh | `now = expiresAt - 1` | Cho phép |
| RECORDED | Đã ghi danh | `now = expiresAt` | Từ chối: `EXPIRED` |
| LIVE | Đã ghi danh | `now = startsAt - 1` | Từ chối: `BEFORE_START` |
| LIVE | Đã ghi danh | `now = startsAt` | Cho phép |
| LIVE | Đã ghi danh | `now = endsAt - 1` | Cho phép |
| LIVE | Đã ghi danh | `now = endsAt` | Từ chối: `AFTER_END` |
| MENTORED | Đã ghi danh | `mentorApproved = false` | Từ chối: `MENTOR_APPROVAL_REQUIRED` |
| MENTORED | Đã ghi danh | `mentorApproved = true` | Cho phép |
| Mọi loại | **Chưa** ghi danh | Kể cả khi điều kiện riêng thỏa | Từ chối: `NOT_ENROLLED` |

Bộ ca này bảo vệ **biên bao gồm và không bao gồm** của điều kiện thời gian. Nó cũng làm rõ thứ tự ưu tiên giữa tiền điều kiện ghi danh và các quy tắc riêng.

### 15.2. Test chạy qua cùng interface

```ts
// Pseudocode theo phong cách Jest/Vitest; giả định các type đã khai báo.
type AccessCase = {
  spec: CourseAccessSpec;
  context: AccessContext;
  expected: AccessDecision;
};

const cases: AccessCase[] = [
  {
    spec: { kind: "RECORDED", expiresAtUtcMs: 2_000 },
    context: {
      hasConfirmedEnrollment: true,
      nowUtcMs: 1_999
    },
    expected: { allowed: true }
  },
  {
    spec: { kind: "RECORDED", expiresAtUtcMs: 2_000 },
    context: {
      hasConfirmedEnrollment: true,
      nowUtcMs: 2_000
    },
    expected: { allowed: false, reason: "EXPIRED" }
  },
  {
    spec: {
      kind: "LIVE",
      startsAtUtcMs: 1_000,
      endsAtUtcMs: 2_000
    },
    context: {
      hasConfirmedEnrollment: true,
      nowUtcMs: 1_000
    },
    expected: { allowed: true }
  },
  {
    spec: { kind: "MENTORED", mentorApproved: false },
    context: {
      hasConfirmedEnrollment: true,
      nowUtcMs: 1_500
    },
    expected: {
      allowed: false,
      reason: "MENTOR_APPROVAL_REQUIRED"
    }
  },
  {
    spec: { kind: "MENTORED", mentorApproved: true },
    context: {
      hasConfirmedEnrollment: false,
      nowUtcMs: 1_500
    },
    expected: { allowed: false, reason: "NOT_ENROLLED" }
  }
];

for (const item of cases) {
  expect(
    evaluateCourseAccess(item.spec, item.context)
  ).toEqual(item.expected);
}
```

Bộ ca trên chỉ minh họa một phần; cần bổ sung LIVE trước/sau giờ học, tất cả tiền điều kiện và lỗi input nếu đó là hợp đồng.

### 15.3. Test tính có thể thay thế

Nếu interface `CourseAccessPolicy` là contract cốt lõi, hãy chạy **cùng nhóm test chung** trên mỗi implementation:

- Chưa ghi danh luôn bị từ chối.
- Kết quả luôn có một trong hai cấu trúc hợp lệ.
- `allowed: false` luôn có reason.
- Một thời điểm cố định và state cố định cho kết quả xác định.
- Policy không thay đổi state của context được truyền vào.

Sau đó, test các **bất biến riêng** từng loại. Đừng chỉ test `new RecordedAccessPolicy` và quên các implementation khác.

### 15.4. Kiểm thử tích hợp

Trong hệ thống thật, việc đưa logic vào policy không đủ để bảo vệ:

- **API access gate** thực sự dùng kết quả `allowed` trước khi trả URL/tài nguyên.
- Client không tự quyết định quyền truy cập bằng dữ liệu tự khai báo.
- Error code và reason tương thích với UI/SDK.
- Phê duyệt mentor và trạng thái ghi danh được truy vấn đúng chủ thể.
- Khi có cache, dữ liệu mới được phản ánh theo hợp đồng.
- Thêm loại khóa học không phá serializer, routing, DB mapping hoặc job liên quan.

**Unit test giúp chứng minh thuật toán; integration/contract test giúp chứng minh nơi dùng thuật toán vẫn đúng.**

## 16. Những phản ví dụ: khi đa hình làm mọi thứ tệ hơn

### 16.1. Mỗi class chỉ trả một số

Một `FeePolicy` với 10 class, mỗi class chỉ `return 1000` hoặc `return 2000`, có thể là sự tổng quát hóa sớm nếu không có logic riêng. Dùng bảng dữ liệu có tên trước.

### 16.2. Một class phải biết tất cả loại

```ts
class UniversalAccessPolicy implements CourseAccessPolicy {
  evaluate(context: AccessContext): AccessDecision {
    // Vẫn switch qua mọi kind được giữ ở biến toàn cục.
    // ...
    return { allowed: false, reason: "NOT_ENROLLED" };
  }
}
```

Nếu “đa hình” chỉ bọc một `switch` lớn trong class mới, có thể chưa giảm trách nhiệm. Cần xác minh tại sao abstraction cải thiện quyền sở hữu và test.

### 16.3. Factory hoặc registry quá phức tạp

Dùng service loader, reflection, JSON DSL và plugin manager để chọn giữa ba lớp nội bộ có thể tăng số trạng thái lỗi. Một `switch` tập trung ở factory thường đủ trừ khi **extension ngoài process/repository là yêu cầu thật**.

### 16.4. Subclass chỉ để thay một boolean

`LiveWithReminderAccessPolicy` và `LiveWithoutReminderAccessPolicy` có thể đang trộn **nhắc lịch** với **quyền truy cập**. Nếu hai trục độc lập, hãy tách policy hoặc tham số rõ ràng theo nhu cầu, không nhân hierarchy.

### 16.5. Chuyển toàn bộ I/O vào policy

Policy gọi DB, gateway, phát event và dựng response UI có thể tăng coupling và khó kiểm soát transaction. Hãy xác định đâu là **ra quyết định nghiệp vụ**, đâu là **điều phối side effect**.

### 16.6. “Mặc định cho qua” khi gặp loại lạ

Khi thêm một loại nhưng quên đăng ký strategy, fallback `allowed: true` có thể là lỗ hổng quyền truy cập. Chọn hành vi lỗi theo hợp đồng; không âm thầm coi loại mới như loại cũ.

### 16.7. Giữ type code nhưng thêm method chỉ đổi chỗ `switch`

Nếu caller vẫn liên tục lấy `policy.kind` rồi tự quyết định nghiệp vụ bên ngoài, lớp đa hình chưa thực sự cô lập hành vi. **Phải xem lại nơi quyết định**, không chỉ số interface mới xuất hiện.

## 17. Kết hợp đa hình với những code smell khác

| Smell liên quan | Dấu hiệu đi kèm | Cách xem xét |
| --- | --- | --- |
| **Duplicate Code** | Nhiều nơi sao chép cùng logic điều kiện theo loại | Có cùng ý nghĩa và cần cùng sửa không? |
| **Shotgun Surgery** | Thêm loại mới phải sửa controller, service, job, UI | Có thể tập trung quyết định hoặc tạo strategy chung không? |
| **Long Method** | Một method chứa các nhánh dài, mỗi nhánh một thuật toán | Tách một hành vi rõ nghĩa trước khi chọn Strategy |
| **Large Class** | Một class nắm mọi loại với nhiều field chỉ dùng trong vài nhánh | Có thể tách state và behavior theo biến thể không? |
| **Feature Envy** | Logic của một loại đọc sâu field của đối tượng khác | Quy tắc thuộc về đối tượng, policy hay domain service nào? |
| **Data Clumps / Long Parameter List** | Mỗi biến thể cần nhóm tham số khác nhau | Dùng kiểu đầu vào theo biến thể, tránh hàng loạt field optional |
| **Premature Generalization** | Tạo hierarchy phức tạp khi chỉ có một bảng hằng số | Cần bằng chứng về nhu cầu mở rộng và chi phí thực |
| **Comments Masking Problems** | Comment giải thích thứ tự nhiều nhánh nhưng test thiếu | Mô tả contract/decision table và test biên |

**Đa hình là một công cụ tổ chức trách nhiệm**, không phải thuốc chữa mọi smell. Đôi khi một hàm thuần với bảng trường hợp và các test tốt đem lại khả năng bảo trì cao hơn cả hierarchy.

## 18. Quy trình quyết định trước khi refactor

```mermaid
flowchart TD
    A["Phát hiện điều kiện theo cùng loại ở nhiều nơi"] --> B["Lập bản đồ loại, nơi dùng và hành vi"]
    B --> C["Xác minh cùng trục nghiệp vụ và contract"]
    C --> D{"Các nhánh khác nhau chủ yếu ở dữ liệu?"}
    D -- "Có" --> E["Cân nhắc bảng dữ liệu / hàm thuần"]
    D -- "Không" --> F{"Hành vi riêng thay đổi độc lập, có hợp đồng chung?"}
    F -- "Có" --> G["Cân nhắc Strategy / polymorphism"]
    F -- "Chưa rõ" --> H["Giữ switch rõ; thu thập caller, lịch sử, test"]
    E --> I["Khóa hành vi và test biên"]
    G --> I
    H --> I
    I --> J["Refactor nhỏ, giữ API và side effect"]
    J --> K["Đo lại vùng thay đổi và coupling"]
```

Các bước thực hành:

1. **Chỉ ra điều kiện lặp cụ thể.** Ví dụ ba nơi kiểm `course.kind` để ra cùng quyết định về quyền truy cập.
2. **Lập danh sách nơi dùng và kết quả.** Phân biệt API chặn truy cập, UI hiển thị và job thông báo — không coi tất cả là một trách nhiệm.
3. **Ghi ma trận hành vi theo biến thể.** Bao gồm dữ liệu riêng, bất biến chung, lý do lỗi và điểm biên.
4. **Xác định trục biến thể có ý nghĩa.** Loại khóa học là nghiệp vụ; `enableNewAlgorithm` có thể chỉ là cờ triển khai.
5. **Xem lịch sử thay đổi và caller.** Có nhiều bug bỏ sót hoặc nhu cầu thêm loại không? Hay chỉ một biểu thức ngắn?
6. **Chọn đơn giản nhất đáp ứng nhu cầu.** Bảng dữ liệu, một hàm exhaustive, pure policy hoặc Strategy.
7. **Định nghĩa hợp đồng chung.** Đầu vào/đầu ra và lỗi phải có ý nghĩa với mọi biến thể; tránh method không hỗ trợ.
8. **Giữ ranh giới side effect.** Policy không tự thực hiện thanh toán, phát event hay kiểm DB trừ khi hợp đồng thực sự yêu cầu.
9. **Test từng biến thể và hợp đồng liên đường.** Đặc biệt ca biên, loại chưa nhận diện, dữ liệu ngoài và version lịch sử.
10. **Đánh giá sau thay đổi.** Thêm một loại mới có ít điểm sửa hơn không? Người đọc có thấy rõ nơi sở hữu quy tắc không? Có làm tăng số lớp/config quá mức không?

### Mẫu ghi chú trong pull request

```text
Trục biến thể: CourseAccessSpec.kind
Các biến thể được hỗ trợ: RECORDED, LIVE, MENTORED
Điều kiện lặp ở: canOpenCourse, reasonForBlockedAccess, ...
Hợp đồng chung: evaluate -> allowed / denial reason
Logic riêng: hết hạn, cửa sổ thời gian, phê duyệt mentor
Bất biến chung: học viên đã được xác nhận ghi danh
Giải pháp cân nhắc:
  - một hàm exhaustive switch
  - ba policy theo biến thể
Bằng chứng chọn: caller, lịch sử thay đổi, đội sở hữu, test
Không chuyển vào policy: DB, authorization nguồn, UI formatting
Rủi ro: API reason, input JSON, cache state, policy version
Test: ma trận biến thể, biên thời gian, tích hợp, loại lạ
Điều chưa xác minh: ...
```

## 19. Bài tập thực hành: có nên dùng Strategy cho xử lý thanh toán?

Một nền tảng học trực tuyến hỗ trợ ba phương thức thanh toán:

- `CARD`: xử lý qua cổng thẻ, nhận kết quả bất đồng bộ.
- `BANK_TRANSFER`: tạo hướng dẫn chuyển khoản và chờ đối soát.
- `WALLET`: xử lý qua ví điện tử, có API riêng.

Trong nhiều module xuất hiện:

```ts
type PaymentMethod = "CARD" | "BANK_TRANSFER" | "WALLET";

function paymentInstruction(method: PaymentMethod): string {
  switch (method) {
    case "CARD":
      return "Enter card details";
    case "BANK_TRANSFER":
      return "Use the transfer reference";
    case "WALLET":
      return "Confirm in wallet app";
  }
}

function paymentNeedsPolling(method: PaymentMethod): boolean {
  return method === "BANK_TRANSFER";
}

function paymentFeeVnd(method: PaymentMethod): number {
  if (method === "CARD") return 2_000;
  if (method === "BANK_TRANSFER") return 0;
  return 1_000;
}
```

Giả sử **ba hàm chỉ là phần mô tả đơn giản**, còn xử lý thanh toán thực tế có retry, callback và sự khác biệt theo vendor. Yêu cầu mới thêm phương thức `PAY_LATER` nhưng chưa có hợp đồng đầy đủ.

### Câu hỏi

1. Những điều kiện nào thực sự **lặp theo cùng `PaymentMethod`**? Những kết quả nào là dữ liệu đơn giản?
2. `paymentFeeVnd` nên chuyển ngay thành ba class hay dùng **bảng tra cứu**? Giải thích.
3. `paymentInstruction` chứa chuỗi tiếng Anh. Đó là **hành vi payment domain** hay presentation/localization? Có nên đưa vào `PaymentStrategy` không?
4. Cơ chế xử lý `CARD`, `BANK_TRANSFER` và `WALLET` có khác **workflow, I/O, retry và hợp đồng lỗi** đủ để cân nhắc Strategy/adapter không?
5. Nếu thiết kế `PaymentProcessor`, method chung tối thiểu là gì và làm sao tránh bắt `BANK_TRANSFER` hỗ trợ callback API không phù hợp?
6. Với `PAY_LATER` chưa có quy tắc, có nên tạo một class trả kết quả giả ngay không? Tại sao?
7. Lập bảng test cho **thanh toán thành công, thất bại, timeout, idempotency** và callback/đối soát tương ứng.
8. Chỉ ra phần logic có thể đặt ở **application service** thay vì trong mỗi payment strategy.
9. Nêu rủi ro khi một factory gặp method không biết và tự chọn `CARD` làm mặc định.
10. Viết một quyết định: giữ switch cho phần nào, dùng bảng cho phần nào và dùng đa hình ở phần nào — kèm **bằng chứng còn thiếu**.

### Gợi ý đối chiếu

- `paymentFeeVnd` hiện chỉ trả một con số cố định theo loại: **bảng dữ liệu có tên** thường đơn giản hơn hierarchy. Nếu phí phụ thuộc hợp đồng, ngày hiệu lực hoặc phiên bản, cần mô hình policy rõ ràng hơn.
- `paymentInstruction` là nội dung hiển thị, có khả năng thuộc **presentation/localization**; không nên bắt payment processor sở hữu bản dịch giao diện.
- Việc xử lý các vendor khác nhau có thể cần **port/adapter hoặc Strategy** nếu hợp đồng chung được xác nhận và tác động I/O khác nhau. Không ép mỗi biến thể thực hiện những operation vô nghĩa.
- `PAY_LATER` chỉ mới là một yêu cầu chưa đủ chi tiết; không nên “cho qua” hoặc tạo implementation giả để thoát lỗi compile.
- API chọn phương thức nên **thất bại rõ ràng khi gặp loại không hỗ trợ**, có validation runtime và không chuyển sang loại khác làm thay đổi ý định khách hàng.
- Application service có thể chịu trách nhiệm điều phối, ghi transaction, bảo vệ idempotency và phát sự kiện sau khi kết quả được xác minh.
- Test của từng adapter phải phản ánh **đường thành công và lỗi thật của vendor**, không chỉ gọi `processor.process()` rồi so một số nguyên.
- Kết luận hợp lý có thể kết hợp **switch rõ ràng, bảng dữ liệu và đa hình ở những ranh giới thật sự khác hành vi**, thay vì chọn một kỹ thuật cho toàn module.

## 20. Ghi nhớ

**Repeated Conditionals trở thành vấn đề bảo trì khi cùng một khái niệm phân loại khiến nhiều nơi phải hiểu và lặp lại những quyết định nghiệp vụ, làm tăng rủi ro thêm loại mới hoặc sửa một nơi nhưng bỏ sót nơi khác.**

Đa hình phù hợp hơn khi:

- Có **một trục biến thể có nghĩa**, không chỉ một cờ kỹ thuật.
- Mỗi biến thể có **hành vi riêng đáng kể** và có thể thay đổi độc lập.
- Có **hợp đồng chung thật sự áp dụng được** cho mọi biến thể.
- Nhiều consumer chỉ cần yêu cầu hành vi, không cần tự biết chi tiết từng loại.
- Lợi ích giảm phân tán và rủi ro bỏ sót **lớn hơn chi phí interface, factory và test**.

Ngược lại, khi chỉ khác vài giá trị hoặc tập loại nhỏ ổn định, **bảng dữ liệu, hàm thuần túy hoặc exhaustive switch** có thể là lựa chọn tốt hơn. Đừng biến một cấu trúc đơn giản thành hierarchy chỉ để đạt mục tiêu “không còn `if`”.

**Câu hỏi quyết định:** “Chúng ta đang cần thay đổi hành vi theo một khái niệm nghiệp vụ được sở hữu rõ, hay chỉ đang thay cách viết điều kiện mà không giảm được gánh nặng bảo trì?”
