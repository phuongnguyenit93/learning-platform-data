# Đơn giản hóa theo trường hợp sử dụng đã được xác nhận

> **Chương:** Tổng quát hóa sớm (Premature Generalization)  
> **Trọng tâm:** Nhận diện những tầng trừu tượng, cấu hình và điểm mở rộng được xây dựng cho biến thể chưa có bằng chứng cần thiết. Phân tích trường hợp sử dụng, bên gọi, ranh giới thay đổi và test trước khi rút gọn thiết kế; giữ lại sự linh hoạt khi nó thực sự phục vụ một hợp đồng hoặc yêu cầu đã được xác nhận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Premature Generalization** và mối liên hệ với **Speculative Generality**, **Lazy Class**, **Middle Man**, **Large Class** và **Shotgun Surgery**.
2. Phân biệt **khả năng có thể cần trong tương lai** với **trường hợp sử dụng hoặc điểm mở rộng đang được xác nhận** bằng yêu cầu, caller, lịch sử thay đổi, test và hợp đồng tích hợp.
3. Tìm các dấu hiệu tổng quát hóa sớm: interface một cách dùng chưa rõ giá trị, factory/registry không có quyết định cần chọn, cờ cấu hình chưa có nơi dùng, generic type làm API khó hiểu, hoặc lớp chuyển tiếp không mang trách nhiệm.
4. Đề xuất thiết kế **vừa đủ** cho các tình huống đang có, dùng hàm, module, kiểu dữ liệu, parameter object hoặc lớp miền tùy trách nhiệm thay vì dùng cùng một mẫu thiết kế cho mọi bài toán.
5. Refactor theo bước nhỏ và test bảo toàn hành vi, đồng thời nhận biết thời điểm **cần thêm trừu tượng** khi phát sinh biến thể thật.

## 1. Tổng quát hóa sớm là gì?

**Tổng quát hóa (generalization)** là tìm một mô hình chung cho nhiều trường hợp, nhằm diễn đạt quy tắc nhất quán và cho phép thêm biến thể mà không sửa quá nhiều nơi. Nó không sai tự thân: một abstraction tốt có thể làm hệ thống dễ thay đổi.

**Premature Generalization** xuất hiện khi nhóm thiết kế xây dựng tính tổng quát **trước khi có đủ bằng chứng về các biến thể và nhu cầu sử dụng**, làm tăng số lượng khái niệm, phụ thuộc, lớp, tham số hoặc đường đi phải hiểu mà không mang lại lợi ích tương xứng.

Ví dụ một ứng dụng hiện chỉ cần kiểm tra khóa học có đủ điều kiện cấp chứng chỉ, nhưng mã được xây dựng thành:

~~~text
CertificateController
    → EligibilityEngineFactory
    → RuleRegistry
    → RuleResolver
    → DefaultCertificatePolicy
    → RuleStrategy[]
    → RuleEvaluator
~~~

Nếu tất cả chỉ để thực thi **ba điều kiện cố định của một chương trình** và không có nơi nào thực sự chọn rule hoặc thay strategy, những tầng này có thể làm người đọc khó trả lời câu hỏi: **“Học viên được cấp chứng chỉ khi nào?”**

Tuy vậy, sơ đồ nhiều tầng **không đủ để kết luận sai**. Nếu ứng dụng có nhiều chương trình với chính sách khác nhau, plugin do đối tác cung cấp hoặc yêu cầu cấu hình policy được phê duyệt theo thời điểm, registry/factory có thể đang bảo vệ một nhu cầu thật.

**Chẩn đoán đúng là tìm khoảng cách giữa thiết kế hiện tại và những trường hợp sử dụng đã được xác nhận**, không phải đếm interface hay số lớp rồi xóa.

### 1.1. Nhìn vào chi phí của tính linh hoạt chưa được sử dụng

| Biểu hiện | Chi phí có thể phát sinh | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Interface với một implementation | Người đọc phải đi qua nhiều tên và hợp đồng. | Nó có tách I/O, tạo test seam hoặc là API cho consumer độc lập không? |
| Factory gọi constructor cố định | Thêm đường điều hướng và nơi cấu hình. | Có biến thể, vòng đời hoặc logic chọn implementation thực tế không? |
| Registry chỉ đăng ký một bộ rule lúc khởi động | Khó lần theo thứ tự và nguồn quyết định. | Có plugin, cấu hình thay đổi hoặc đối tác đăng ký rule không? |
| Generic type có nhiều tham số kiểu | Chữ ký khó đọc, lỗi kiểu dài và khó debug. | Có nhiều cấu trúc dữ liệu thật cần cùng abstraction không? |
| Flag **futureMode**, **enableNextProvider** | Nhiều nhánh không có test nghiệp vụ hoặc nơi gọi. | Flag đã có trường hợp bật thật, người chịu trách nhiệm và kế hoạch triển khai không? |
| Nhiều wrapper chỉ forward | Tăng số file, DI binding, mock và điểm cần sửa. | Wrapper có ranh giới hợp đồng, instrumentation hay quyền sở hữu rõ không? |
| Config cho quy tắc không thay đổi | Tạo chi phí vận hành, validation, versioning. | Ai sẽ đổi cấu hình, đổi khi nào và trong phạm vi nào? |

Một abstraction có thể **ít code nhưng nhiều chi phí nhận thức**. Ngược lại, một hàm tương đối dài nhưng gắn kết với một nghiệp vụ có thể đơn giản hơn cả hệ thống rule engine.

## 2. “Đã được xác nhận” nghĩa là gì?

Không phải lời nói “có lẽ sau này cần” đều là yêu cầu. Để đơn giản hóa có trách nhiệm, hãy phân loại bằng chứng theo độ cụ thể và phạm vi.

### 2.1. Các mức độ bằng chứng

| Mức | Tín hiệu | Quyết định thiết kế nên cân nhắc |
| --- | --- | --- |
| **Đang chạy** | Tồn tại hai provider thực, hai chính sách được dùng ở production hoặc hai caller có contract khác nhau. | Thiết kế phải phục vụ cả hai; chọn trừu tượng đủ rõ để không sao chép quyết định. |
| **Đã cam kết** | Yêu cầu đã chấp thuận, có acceptance criteria, phiên bản, chủ sở hữu và lịch triển khai. | Có thể tạo seam/tổ chức code phù hợp ngay nếu việc trì hoãn làm tăng rủi ro; chưa chắc cần toàn bộ framework. |
| **Có bằng chứng gần** | Lịch sử thay đổi cho thấy chính sách thường biến thiên; có spike hoặc integration contract cụ thể. | Giữ ranh giới rõ, tạo khả năng thay thế vừa đủ; không giả định biến thể tùy ý. |
| **Khả năng giả định** | “Biết đâu một ngày có thêm 20 loại chương trình.” | Ưu tiên giải pháp đơn giản, test tốt và dễ refactor khi có yêu cầu thật. |
| **Không có người dùng** | Interface/factory/flag tồn tại nhưng không thấy caller, cấu hình, plugin hay test mục đích. | Điều tra bên dùng ẩn và hợp đồng; nếu không có giá trị, cân nhắc đơn giản hóa. |

**Xác nhận** không chỉ là có một ticket. Một đề xuất chưa được thông qua, comment TODO không có chủ sở hữu hoặc bản mock-up của tính năng tương lai có thể hữu ích cho trao đổi, nhưng chưa tự tạo một **hợp đồng phải triển khai**.

### 2.2. Xác nhận bằng câu hỏi cụ thể

Trước khi chọn thiết kế tổng quát, hỏi:

1. **Ai dùng?** Người dùng, nhóm nội bộ, service, đối tác hoặc test nào thật sự cần khả năng này?
2. **Làm gì?** Tình huống đầu vào, hành vi quan sát được và kết quả mong đợi là gì?
3. **Khác nhau ở đâu?** Hai biến thể có thay đổi cùng một quyết định hay chỉ khác giao diện, dữ liệu hoặc thứ tự điều phối?
4. **Khi nào có hiệu lực?** Nhu cầu đã tồn tại, được chốt cho phiên bản tới hay còn là suy đoán?
5. **Ai được phép mở rộng?** Chỉ đội đang sửa code hay plugin/khách hàng phải thực hiện theo API công khai?
6. **Hành vi phải giữ là gì?** Thứ tự kiểm tra, lý do lỗi, transaction, snapshot dữ liệu và thời điểm cấu hình?
7. **Chi phí nếu hoãn abstraction?** Có thật sự phải sửa nhiều nơi, migration khó hoặc đứt hợp đồng khi thêm biến thể thứ hai không?

Nếu chưa trả lời được, thiết kế một **lõi gắn kết, có test và ranh giới trách nhiệm rõ** thường an toàn hơn tạo một framework dùng cho mọi khả năng tưởng tượng.

### 2.3. Đừng đánh đồng “chưa thấy caller” với “chưa có nhu cầu”

Một class hoặc interface có thể được gọi gián tiếp qua:

- Dependency injection container và composition root.
- Plugin registry, manifest hoặc tên type trong cấu hình.
- Framework tự quét annotation/decorator.
- Consumer ở repository, package hoặc tổ chức khác.
- Test fake hoặc adapter thay thế cho một dependency không thuần.
- Scheduler, event bus, queue worker hoặc mã sinh.

Vì vậy, trước khi bỏ một điểm mở rộng, phải kiểm tra **phạm vi bên dùng thực tế**. Không tìm thấy import tĩnh trong repository không đủ chứng minh một public API hoặc runtime hook không còn được dùng.

## 3. Phân biệt abstraction tốt với Premature Generalization

Một abstraction tốt thường đặt tên cho **một biến thể, bất biến hoặc ranh giới thay đổi đang tồn tại**. Một abstraction suy đoán thường cần thêm nhiều khái niệm để giải quyết tình huống chưa biết.

| Câu hỏi | Dấu hiệu abstraction có ích | Dấu hiệu tổng quát hóa quá sớm |
| --- | --- | --- |
| **Có nhiều trường hợp thực?** | Có các trường hợp đã được xác nhận và có khác biệt rõ. | Chỉ một trường hợp, nhưng API hỗ trợ vô hạn loại chưa định nghĩa. |
| **Ranh giới thay đổi có ổn định?** | Các biến thể dùng cùng hợp đồng, còn logic khác nhau bên trong. | Hợp đồng được đoán từ một mẫu, phải sửa liên tục khi biến thể đầu tiên xuất hiện. |
| **Có người dùng độc lập?** | Một module/đối tác cần contract ổn định, không phụ thuộc implementation. | Không có consumer nào ngoài factory tự gọi chính nó. |
| **Có giá trị kiểm thử?** | Có thể fake clock, gateway, repository để kiểm soát thời gian, lỗi/I/O. | Mock nhiều lớp chỉ chuyển tiếp, khiến test khó theo dõi hơn. |
| **Có bất biến miền?** | Value object/entity giữ dữ liệu và hành vi hợp lệ. | Nhiều class chỉ có getter/setter, logic miền vẫn nằm rải rác. |
| **Thay đổi thật dễ hơn?** | Thêm trường hợp đúng hợp đồng cần sửa cục bộ, test rõ. | Việc đổi một điều kiện đơn giản buộc sửa registry, factory, interface và nhiều config. |
| **Người đọc hiểu được?** | Từ API thấy nhiệm vụ, nguồn quyết định và đường thực thi. | Cần theo chuỗi strategy/provider/resolver mới thấy phép so sánh đơn giản. |

### 3.1. Không có “quy tắc hai implementation”

Nghe có vẻ hợp lý khi đặt luật “chỉ tạo interface sau khi có hai implementation”. Nhưng đó chỉ là một heuristic, không phải luật:

- Interface **PaymentGateway** có thể cần ngay với **một** cổng thanh toán thực, vì use case cần giả lập lỗi và cô lập SDK bên ngoài.
- Một plugin API công khai có thể cần trước khi đối tác gửi implementation đầu tiên, vì đó là **hợp đồng đã cam kết**.
- Hai class tính phí hiện tại chưa chắc phải có Strategy nếu một biểu thức điều kiện ngắn, rõ và ổn định đã đủ.
- Hai đoạn code giống nhau về cú pháp nhưng khác chính sách không nên gộp chỉ vì đã có “hai lần lặp”.

**Số implementation là tín hiệu để hỏi, không phải tiêu chuẩn quyết định.**

### 3.2. YAGNI, KISS và DRY cần được áp dụng cùng nhau

- **YAGNI (You Aren't Gonna Need It):** không xây tính năng hoặc cơ chế mở rộng cho nhu cầu chưa được chứng minh.
- **KISS (Keep It Simple):** chọn cấu trúc ít gánh nặng nhận thức nhất mà vẫn diễn đạt đúng nghiệp vụ và bảo vệ hành vi.
- **DRY (Don't Repeat Yourself):** tránh định nghĩa **cùng một quyết định hoặc tri thức** ở nhiều nơi dễ lệch nhau.

Áp dụng lệch có thể tạo vấn đề:

| Cách hiểu lệch | Hậu quả | Cách nhìn tốt hơn |
| --- | --- | --- |
| “YAGNI nên bỏ mọi interface.” | Business logic phụ thuộc trực tiếp cổng thanh toán, database hoặc đồng hồ thật. | Giữ ranh giới I/O cần cho test, hợp đồng và thay provider đã xác nhận. |
| “KISS nghĩa là ít dòng nhất.” | Một hàm khổng lồ trộn tính toán, quyền truy cập và I/O. | Đơn giản về **trách nhiệm và đường hiểu**, không chỉ LOC. |
| “DRY nghĩa là gom mọi đoạn giống nhau.” | Các chính sách trùng giá trị bị khóa cùng nhau dù thay đổi độc lập. | Chỉ hợp nhất khi chúng thật sự là **một nguồn tri thức**. |
| “Mọi khả năng mở rộng đều tốt.” | Factory, registry, flag và config không được dùng làm hệ thống khó sửa. | Mở rộng theo biến thể có bằng chứng, không theo tên gọi đẹp của pattern. |

## 4. Ví dụ xuyên suốt: hệ thống cấp chứng chỉ với một bộ quy tắc

Giả sử nền tảng học tập **đã xác nhận một trường hợp sử dụng duy nhất**: kiểm tra một học viên có đủ điều kiện cấp chứng chỉ khóa học không. Hợp đồng minh họa như sau:

1. Tài khoản học viên phải ở trạng thái **ACTIVE**; tài khoản bị **SUSPENDED** không đủ điều kiện.
2. Tất cả bài học bắt buộc của khóa phải được đánh dấu hoàn thành.
3. Điểm bài kiểm tra cuối kỳ phải **từ 70/100 trở lên**, gồm trường hợp đúng bằng 70.
4. Nếu nhiều điều kiện sai, ưu tiên lý do theo thứ tự: **NOT_ACTIVE**, **MISSING_REQUIRED_LESSON**, **LOW_SCORE**.
5. Kết quả chỉ gồm **eligible** và, khi không đủ điều kiện, **reason**. Phép kiểm tra này không cấp chứng chỉ, không ghi database hay gửi email.

Đây là **quy tắc giả định của bài học**, không phải chính sách chứng chỉ của một nền tảng thật. Ví dụ giả định dữ liệu được xác thực ở ranh giới nhập: danh sách bài bắt buộc không rỗng, ID hợp lệ, điểm là số hữu hạn trong khoảng 0–100. Thay đổi quy tắc validation phải được xử lý riêng, không âm thầm nhập vào bước đơn giản hóa.

### 4.1. Chữ ký dữ liệu và kết quả

~~~typescript
type LearnerStatus = "ACTIVE" | "SUSPENDED";

type EnrollmentSnapshot = Readonly<{
  learnerStatus: LearnerStatus;
  requiredLessonIds: readonly string[];
  completedLessonIds: readonly string[];
  finalScore: number;
}>;

type IneligibilityReason =
  | "NOT_ACTIVE"
  | "MISSING_REQUIRED_LESSON"
  | "LOW_SCORE";

type EligibilityResult =
  | { eligible: true }
  | { eligible: false; reason: IneligibilityReason };
~~~

Hai lưu ý:

- Kết quả **reason** là một phần hành vi có thể quan sát. Refactor không được đổi thứ tự điều kiện chỉ vì các rule nhìn độc lập.
- **Readonly** giúp TypeScript phát hiện phép gán thuộc tính qua biến có kiểu này; nó không tự kiểm tra JSON hoặc đóng băng tất cả dữ liệu tại runtime.

### 4.2. Trước: rule engine, registry và factory dù chỉ có một policy

Code ban đầu sau là một thiết kế có thể vận hành, nhưng chứa nhiều tầng để chọn bộ quy tắc vốn đang cố định.

~~~typescript
interface EligibilityRule {
  check(input: EnrollmentSnapshot): IneligibilityReason | null;
}

class ActiveLearnerRule implements EligibilityRule {
  check(input: EnrollmentSnapshot): IneligibilityReason | null {
    return input.learnerStatus === "ACTIVE" ? null : "NOT_ACTIVE";
  }
}

class AllRequiredLessonsRule implements EligibilityRule {
  check(input: EnrollmentSnapshot): IneligibilityReason | null {
    const completed = new Set(input.completedLessonIds);
    const missing = input.requiredLessonIds.some(
      lessonId => !completed.has(lessonId)
    );
    return missing ? "MISSING_REQUIRED_LESSON" : null;
  }
}

class MinimumScoreRule implements EligibilityRule {
  constructor(private readonly minScore: number) {}

  check(input: EnrollmentSnapshot): IneligibilityReason | null {
    return input.finalScore >= this.minScore ? null : "LOW_SCORE";
  }
}

class EligibilityEngine {
  constructor(private readonly rules: readonly EligibilityRule[]) {}

  evaluate(input: EnrollmentSnapshot): EligibilityResult {
    for (const rule of this.rules) {
      const reason = rule.check(input);
      if (reason !== null) {
        return { eligible: false, reason };
      }
    }
    return { eligible: true };
  }
}

class EligibilityRuleRegistry {
  private readonly factories = new Map<
    string, () => EligibilityRule
  >();

  register(key: string, factory: () => EligibilityRule): void {
    this.factories.set(key, factory);
  }

  create(key: string): EligibilityRule {
    const factory = this.factories.get(key);
    if (!factory) throw new Error("Unknown eligibility rule");
    return factory();
  }
}

class CertificatePolicyFactory {
  constructor(private readonly registry: EligibilityRuleRegistry) {}

  create(policyName: string): EligibilityEngine {
    if (policyName !== "default") {
      throw new Error("Unknown certificate policy");
    }
    return new EligibilityEngine([
      this.registry.create("active-learner"),
      this.registry.create("required-lessons"),
      this.registry.create("minimum-score")
    ]);
  }
}

function buildDefaultEligibilityEngine(): EligibilityEngine {
  const registry = new EligibilityRuleRegistry();
  registry.register("active-learner", () => new ActiveLearnerRule());
  registry.register("required-lessons", () => new AllRequiredLessonsRule());
  registry.register("minimum-score", () => new MinimumScoreRule(70));
  return new CertificatePolicyFactory(registry).create("default");
}
~~~

**Phân tích theo bằng chứng đã giả định:**

| Tầng | Giá trị hiện tại | Vấn đề cần kiểm tra |
| --- | --- | --- |
| **ActiveLearnerRule** | Diễn đạt một điều kiện. | Có biến thể hoặc caller cần chạy rule này riêng không? |
| **AllRequiredLessonsRule** | Diễn đạt điều kiện đủ bài. | Có nhiều chương trình dùng rule này với contract khác không? |
| **MinimumScoreRule** | Nhận ngưỡng điểm từ constructor. | Ngưỡng này có cấu hình thực hay luôn là 70? |
| **EligibilityEngine** | Kiểm tra rule theo thứ tự, trả lý do đầu tiên. | Có thực sự nhiều chuỗi rule cần lắp ghép không? |
| **EligibilityRuleRegistry** | Ánh xạ string → factory rule. | Có plugin/đăng ký động nào đang dùng registry không? |
| **CertificatePolicyFactory** | Hiện chỉ nhận tên **default**. | Có nơi nào chọn policy khác hoặc cần cơ chế version không? |

Nếu toàn bộ sản phẩm chỉ gọi **buildDefaultEligibilityEngine().evaluate(input)**, không có plugin, không có cấu hình rule hoặc hợp đồng công khai, phần registry/factory là ứng viên **Speculative Generality**. Nhưng **thứ tự ba điều kiện** là yêu cầu có thật: khi đơn giản hóa, phải giữ nguyên thứ tự này.

### 4.3. Bản đồ đường đi trước khi thay đổi

~~~mermaid
flowchart TD
    A["Input EnrollmentSnapshot"] --> B["CertificatePolicyFactory: default"]
    B --> C["EligibilityRuleRegistry"]
    C --> D["EligibilityEngine"]
    D --> E{"Learner ACTIVE?"}
    E -- "Không" --> F["NOT_ACTIVE"]
    E -- "Có" --> G{"Đủ tất cả bài bắt buộc?"}
    G -- "Không" --> H["MISSING_REQUIRED_LESSON"]
    G -- "Có" --> I{"Điểm >= 70?"}
    I -- "Không" --> J["LOW_SCORE"]
    I -- "Có" --> K["eligible = true"]
~~~

Sơ đồ cho thấy **những quyết định thật** chỉ gồm ba điều kiện theo thứ tự. Registry và factory không bổ sung nhánh nghiệp vụ trong trường hợp sử dụng đã xác nhận; chúng chỉ chọn cùng một đường đi cố định.

### 4.4. Sau: một hàm chính sách thuần, rõ và có tên miền

~~~typescript
const MIN_CERTIFICATE_SCORE = 70;

function evaluateCertificateEligibility(
  input: EnrollmentSnapshot
): EligibilityResult {
  if (input.learnerStatus !== "ACTIVE") {
    return { eligible: false, reason: "NOT_ACTIVE" };
  }

  const completedLessonIds = new Set(input.completedLessonIds);
  const missingRequiredLesson = input.requiredLessonIds.some(
    lessonId => !completedLessonIds.has(lessonId)
  );

  if (missingRequiredLesson) {
    return { eligible: false, reason: "MISSING_REQUIRED_LESSON" };
  }

  if (!(input.finalScore >= MIN_CERTIFICATE_SCORE)) {
    return { eligible: false, reason: "LOW_SCORE" };
  }

  return { eligible: true };
}
~~~

Những điều được giữ:

- Đúng **ba điều kiện** và **thứ tự ưu tiên lỗi**.
- Ngưỡng **70** có tên theo chính sách, không dùng một hằng **DEFAULT_NUMBER** thiếu nghĩa.
- Vẫn dùng **Set** để học viên hoàn thành một bài lặp nhiều lần không làm sai kiểm tra bao phủ.
- Không bổ sung I/O hoặc thay đổi yêu cầu kiểm tra đầu vào.
- Chỉ cần xem một hàm là biết **vì sao có hoặc không đủ điều kiện** theo policy hiện tại.

Cách viết **!(input.finalScore >= MIN_CERTIFICATE_SCORE)** chủ ý giữ điều kiện phủ định của phiên bản cũ trên mọi giá trị **number**, kể cả **NaN**: với NaN, cả hai phiên bản đều trả **LOW_SCORE**. Tuy nhiên, dữ liệu **NaN/Infinity** vẫn phải bị từ chối ở ranh giới nhập theo hợp đồng giả định. Nếu thay bằng **input.finalScore < 70**, trên input **NaN** hai phiên bản có thể khác hành vi; đây là ví dụ cho thấy đơn giản hóa cú pháp cũng cần hiểu điều kiện biên.

### 4.5. So sánh chi phí thực tế

| Tiêu chí | Trước | Sau |
| --- | --- | --- |
| **Đường truy vết** | Factory → registry → engine → rule. | Một hàm chính sách với các điều kiện đặt tên. |
| **Trường hợp sử dụng** | Một policy tên **default**. | Vẫn một policy đã xác nhận. |
| **Trình tự lý do từ chối** | Theo thứ tự mảng rule. | Theo thứ tự guard clause, không đổi. |
| **Khả năng test** | Cần dựng engine/registry hoặc rule riêng. | Gọi trực tiếp hàm thuần, vẫn test được toàn bộ policy. |
| **Khả năng thay thế trong tương lai** | Có sẵn nhiều extension, chưa có consumer. | Chưa tạo extension; có thể trích xuất khi xuất hiện biến thể thật. |
| **Chi phí đọc và cấu hình** | Nhiều tên/tầng và key string. | Ít khái niệm, không có key cấu hình chưa dùng. |

Đây là so sánh **có điều kiện**: nếu dữ liệu khảo sát cho thấy plugin ngoài hệ thống đăng ký rule, phương án sau **không tương đương về hợp đồng mở rộng**. Khi đó không thể kết luận registry là thừa chỉ từ ví dụ gọi trực tiếp.

## 5. Test trước và sau: giữ hành vi đã được xác nhận

Đơn giản hóa không phải viết lại chính sách. Cần khóa những kết quả quan trọng, kể cả trường hợp nhiều điều kiện cùng không đạt.

### 5.1. Bảng kiểm thử

| Tình huống | Dữ liệu thay đổi từ ca hợp lệ | Kết quả mong đợi |
| --- | --- | --- |
| **Đủ điều kiện đúng ngưỡng** | ACTIVE, đủ bài, finalScore = 70. | **eligible: true**. |
| **Trên ngưỡng** | finalScore = 95. | **eligible: true**. |
| **Dưới ngưỡng** | finalScore = 69. | **LOW_SCORE**. |
| **Thiếu bài bắt buộc** | Chỉ hoàn thành bài A trong hai bài A/B. | **MISSING_REQUIRED_LESSON**. |
| **Tài khoản bị tạm dừng** | SUSPENDED, các dữ liệu khác hợp lệ. | **NOT_ACTIVE**. |
| **Nhiều điều kiện cùng sai** | SUSPENDED, thiếu bài, score = 20. | **NOT_ACTIVE** do thứ tự ưu tiên. |
| **Bài hoàn thành bị lặp** | completed = [A, A, B]. | **eligible: true** nếu các điều kiện khác đạt. |
| **Thiếu bài và điểm thấp** | ACTIVE, thiếu B, score = 20. | **MISSING_REQUIRED_LESSON** trước LOW_SCORE. |

### 5.2. Ví dụ Jest/Vitest

Đoạn test sau giả định các kiểu và hàm ở mục 4 có trong cùng module hoặc đã được import:

~~~typescript
describe("certificate eligibility simplification", () => {
  const valid: EnrollmentSnapshot = {
    learnerStatus: "ACTIVE",
    requiredLessonIds: ["lesson-a", "lesson-b"],
    completedLessonIds: ["lesson-a", "lesson-b"],
    finalScore: 70
  };

  const cases: Array<{
    label: string;
    input: EnrollmentSnapshot;
    expected: EligibilityResult;
  }> = [
    { label: "at threshold", input: valid, expected: { eligible: true } },
    {
      label: "above threshold",
      input: { ...valid, finalScore: 95 },
      expected: { eligible: true }
    },
    {
      label: "below threshold",
      input: { ...valid, finalScore: 69 },
      expected: { eligible: false, reason: "LOW_SCORE" }
    },
    {
      label: "missing lesson",
      input: { ...valid, completedLessonIds: ["lesson-a"] },
      expected: {
        eligible: false, reason: "MISSING_REQUIRED_LESSON"
      }
    },
    {
      label: "suspended",
      input: { ...valid, learnerStatus: "SUSPENDED" },
      expected: { eligible: false, reason: "NOT_ACTIVE" }
    },
    {
      label: "failure priority: status first",
      input: {
        ...valid,
        learnerStatus: "SUSPENDED",
        completedLessonIds: [],
        finalScore: 20
      },
      expected: { eligible: false, reason: "NOT_ACTIVE" }
    },
    {
      label: "failure priority: lessons before score",
      input: {
        ...valid,
        completedLessonIds: ["lesson-a"],
        finalScore: 20
      },
      expected: {
        eligible: false, reason: "MISSING_REQUIRED_LESSON"
      }
    },
    {
      label: "duplicate completion records",
      input: {
        ...valid,
        completedLessonIds: ["lesson-a", "lesson-a", "lesson-b"]
      },
      expected: { eligible: true }
    }
  ];

  it.each(cases)("$label", ({ input, expected }) => {
    expect(buildDefaultEligibilityEngine().evaluate(input))
      .toEqual(expected);
    expect(evaluateCertificateEligibility(input))
      .toEqual(expected);
  });
});
~~~

Test đối chiếu cả **kết quả trước/sau** lẫn **kết quả kỳ vọng theo chính sách**. Chỉ dùng phép **expect(after).toEqual(before)** có thể chứng minh hai cách cùng sai nếu hành vi ban đầu không đúng yêu cầu.

### 5.3. Test không chứng minh mọi điều về kiến trúc

- Bộ test trên không chứng minh không có plugin đang đăng ký rule ở runtime.
- Không chứng minh API/public contract của **CertificatePolicyFactory** chưa được consumer ngoài repo sử dụng.
- Không kiểm tra việc persist/reissue chứng chỉ, concurrency hoặc thời điểm chốt điều kiện; chúng không thuộc phép tính minh họa.
- Không đảm bảo validation của dữ liệu ngoài hệ thống: một object bị ép kiểu có thể chứa điểm âm, số vô hạn hoặc danh sách bài bắt buộc rỗng.
- Không chứng minh rằng “sau này sẽ không bao giờ cần thêm policy”. Nó chỉ bảo vệ **trường hợp hiện có**.

Với một hệ thống thật, phải bổ sung kiểm thử và xác nhận hợp đồng ở các ranh giới có liên quan. **YAGNI không phải lý do để bỏ validation, kiểm thử hay giao dịch đang cần.**

## 6. Trước khi xóa tầng tổng quát: kiểm chứng bên gọi và ranh giới

Một lớp **RuleRegistry** có thể nhìn thừa trong bài minh họa, nhưng vẫn phải điều tra trước khi xóa ở codebase thật.

### 6.1. Danh sách bên dùng không chỉ có lời gọi trực tiếp

| Nơi có thể dùng | Ví dụ cần tìm | Rủi ro nếu xóa mà không kiểm tra |
| --- | --- | --- |
| **Caller trong module** | Hàm dựng engine, controller, service. | Lỗi compile hoặc thay đổi lý do trả về. |
| **Dependency injection** | Binding interface, provider scope, factory của framework. | Không khởi tạo được runtime hoặc mất vòng đời phù hợp. |
| **Plugin/registry** | Đối tác đăng ký rule mới, manifest, module loader. | Mất điểm mở rộng đã cam kết. |
| **Cấu hình** | Tên policy trong config, feature flag chọn policy. | Đường xử lý không còn tồn tại sau triển khai. |
| **Kế thừa/override** | Subclass custom rule/engine ngoài codebase. | Breaking change trong extension API. |
| **Test** | Fake rule, kiểm thử lỗi từng rule, contract test. | Mất khả năng cô lập dependency hoặc giảm vùng kiểm thử có ích. |
| **Mã sinh/build** | Generated code, registration, public export. | Build sau sinh code lại hỏng, hoặc artifact cũ không tương thích. |
| **Consumer ngoài repo** | SDK, partner integration, hệ thống khác gọi factory. | Hỏng API dù tìm kiếm nội bộ không thấy người dùng. |

**Kết luận phải ghi đúng phạm vi:** “Không tìm thấy consumer trong hai package đã rà soát” khác với “không có ai dùng trên toàn hệ thống”.

### 6.2. Một điểm mở rộng đáng giữ ngay cả khi chỉ một implementation

Ví dụ:

~~~typescript
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}
~~~

Interface **Clock** có thể chỉ có một implementation production nhưng các test cần fake để kiểm tra thời hạn chứng chỉ. Đó là **điểm thay thế cho nguồn thời gian không thuần**, không phải tổng quát hóa sớm chỉ vì số implementation bằng một.

Tương tự, repository hoặc payment gateway interface có thể cô lập database/SDK, khiến application logic không biết chi tiết I/O. Việc rút gọn những ranh giới có giá trị này có thể tạo thêm **Feature Envy**, phụ thuộc vendor hoặc **Shotgun Surgery**.

### 6.3. Không đồng nhất hai việc “bỏ framework” và “bỏ trách nhiệm”

Trong ví dụ, có thể bỏ **registry/factory/engine** vì không có khả năng chọn policy thực tế. Nhưng **ba điều kiện nghiệp vụ, kết quả, thứ tự kiểm tra và test** phải còn nguyên. Nếu xóa hết các lớp rồi đưa quy tắc vào controller, email và batch job ở ba nơi khác nhau, ta đã chuyển từ Speculative Generality sang **Duplicate Code/Shotgun Surgery**.

Một hàm chính sách thuần ở module có trách nhiệm là cách đơn giản hóa; **sao chép quy tắc vào các caller** không phải cách đơn giản hóa bền vững.

## 7. Không xây tương lai quá sớm, nhưng chừa đường thay đổi hợp lý

**YAGNI** không yêu cầu code phải không thể mở rộng. Một thiết kế đơn giản vẫn có thể giữ điểm nối rõ:

~~~text
Controller / Application Service
           |
           v
evaluateCertificateEligibility(snapshot)
           |
           v
      EligibilityResult
~~~

Caller phụ thuộc vào **input và output có tên rõ**, không phụ thuộc vào chi tiết ba điều kiện. Khi xuất hiện biến thể thật, ta có thể:

1. Giữ hàm cũ làm **default policy** nếu nó có consumer hoặc dữ liệu lịch sử.
2. Thêm một policy mới cho chương trình có quy tắc khác; test từng policy và cách chọn.
3. Chỉ tạo Strategy/registry khi có **nhiều policy thật cần chọn hoặc nạp động**.
4. Xác định ai chọn policy: enrollment, course version, thị trường, tenant hay cấu hình tại thời điểm cấp?
5. Bảo vệ lịch sử chứng chỉ đã cấp nếu yêu cầu cần snapshot/phiên bản chính sách.

### 7.1. Điểm chuyển đổi khi biến thể thứ hai thật sự xuất hiện

Giả sử yêu cầu mới **đã được xác nhận**: chương trình A cần đủ bài và điểm từ 70; chương trình B cần đủ bài và điểm từ 85. Cả hai đang vận hành.

Giải pháp nhỏ đầu tiên có thể là truyền **ngưỡng thuộc chính sách được lựa chọn rõ**:

~~~typescript
type CertificateProgram = "A" | "B";

const MIN_SCORE_BY_PROGRAM: Record<CertificateProgram, number> = {
  A: 70,
  B: 85
};

function minimumCertificateScore(
  program: CertificateProgram
): number {
  return MIN_SCORE_BY_PROGRAM[program];
}
~~~

Đây mới là **một khác biệt về dữ liệu**, chưa chắc cần toàn bộ Strategy/Rule Engine. Có thể mở rộng hàm chính sách để nhận **program** hoặc **minScore** từ một policy context đã được xác thực; cần test việc chọn chương trình và ngưỡng.

Nếu chương trình B thêm điều kiện thực hành, chương trình C dùng bộ quy tắc do đối tác đăng ký, lúc đó trừu tượng hóa policy **có thể** mang giá trị hơn. Nhưng trước khi chọn, phải phân tích các điểm chung ổn định và những khác biệt thật; không tạo **20 flag boolean** trong một hàm chỉ để tránh mọi class.

### 7.2. Khi biến thể nhiều hơn nhưng chưa cần rule engine

~~~typescript
type CertificatePolicy = Readonly<{
  minimumScore: number;
  requireAllLessons: boolean;
}>;
~~~

Record cấu hình nhỏ có thể đủ **nếu** mọi chương trình chỉ khác hai giá trị này và cách sử dụng đã được xác nhận. Nhưng nếu các flag cho phép tổ hợp không hợp lệ hoặc chương trình có quyết định khác bản chất, dùng Strategy/policy object có thể rõ hơn.

**Ngưỡng trừu tượng hóa không phải “đã có N yêu cầu”**; nó phụ thuộc vào **hình dạng sự thay đổi**, bất biến và chi phí điều phối những biến thể đó.

### 7.3. Phiên bản quy tắc và dữ liệu lịch sử

Một chứng chỉ đã cấp dựa trên policy phiên bản cũ không nhất thiết được phép tính lại theo cấu hình hiện tại. Nếu sản phẩm yêu cầu truy vết, có thể cần lưu **policyVersion**, kết quả đã chốt hoặc bằng chứng đánh giá tại thời điểm cấp.

Đây là **yêu cầu dữ liệu và tính nhất quán đã được xác nhận**, không phải lý do tạo registry ngay khi chỉ có một policy. Ngược lại, khi đã có ràng buộc lịch sử thật, bỏ versioning với lý do KISS là sai.

## 8. Những thay đổi nhỏ thường đủ để giảm tổng quát hóa sớm

| Triệu chứng | Thay đổi có thể phù hợp | Điều kiện và rủi ro |
| --- | --- | --- |
| Một factory chỉ trả về một constructor cố định. | **Inline Factory** hoặc khởi tạo ở composition root. | Đã kiểm tra config/plugin/lifecycle và consumer của factory. |
| Registry luôn đăng ký một danh sách rule cố định. | Gọi hàm chính sách trực tiếp hoặc dùng danh sách cố định rõ ràng. | Không có đăng ký động, extension contract hay biến thể runtime. |
| Một wrapper chỉ chuyển tiếp lời gọi. | **Remove Middle Man**. | Wrapper không mang API, transaction, instrumentation, validation hoặc tương thích. |
| Một class có vài method thuần, không sở hữu trạng thái/bất biến. | Chuyển thành **module functions** có tên. | Không làm lộ chi tiết miền hoặc phá bên dùng công khai. |
| Generic utility khó hiểu, chỉ một kiểu dữ liệu dùng. | Dùng kiểu cụ thể có ý nghĩa miền. | Không có các trường hợp dùng chung thực tế cần generic. |
| Parameter object có hàng chục field “để sau dùng”. | Thu hẹp theo input thực của use case. | Không phá serialization/hợp đồng công khai. |
| Feature flag chưa từng bật, không có chủ sở hữu. | Xác nhận rồi xóa nhánh dead code. | Không ảnh hưởng rollout, tenant, migration hoặc cấu hình ngoài repo. |
| Một abstraction có giá trị nhưng tên mơ hồ. | **Rename**, làm rõ interface và nơi sở hữu. | Không nhất thiết phải xóa abstraction. |
| Một class lớn chứa nhiều trách nhiệm thật. | **Extract Method/Class** theo ranh giới đã kiểm chứng. | Không gộp bừa mọi thứ vì phản đối “quá nhiều class”. |

**Sự đơn giản không đồng nghĩa với bỏ tất cả lớp.** Một value object nhỏ **Money** có thể giữ đơn vị và ngăn cộng sai tiền, một adapter mỏng có thể che vendor SDK. Loại bỏ chúng chỉ để giảm số file có thể làm thiết kế khó bảo trì hơn.

## 9. Đơn giản hóa phải bảo toàn hợp đồng và hành vi

Khi nhìn vào mã tổng quát hóa quá mức, nhiều quyết định cần được **tách khỏi việc đơn giản hóa**:

### 9.1. Đừng đổi quy tắc nghiệp vụ trong cùng bước

Ví dụ policy cũ ưu tiên **NOT_ACTIVE** trước **LOW_SCORE**. Nếu khi gộp rule sang một hàm, developer kiểm tra điểm trước, người dùng bị tạm dừng nhưng điểm thấp sẽ nhận lý do khác. Dù cả hai đều không đủ điều kiện, hành vi quan sát đã thay đổi.

Hãy viết characterization tests theo từng đường đi, rồi refactor cấu trúc; đổi thứ tự ưu tiên lỗi phải là quyết định nghiệp vụ riêng.

### 9.2. Đừng biến input bị lỗi thành hợp lệ hoặc ngược lại

Trong JavaScript, điều kiện **score >= 70** trả false với **NaN**. Nếu đổi thành **score < 70** rồi trả lỗi theo nhánh đó, NaN sẽ vượt qua và có thể được coi là đạt. Ngược lại, thêm validation chặt trong lúc xóa registry có thể làm dữ liệu cũ bị từ chối.

Giải pháp là xác nhận hợp đồng input và viết test ranh giới phù hợp. Nếu validation cũ thiếu, có thể sửa như một thay đổi **hành vi có chủ đích**, không ngầm gọi đó là “refactor không đổi chức năng”.

### 9.3. Đừng bỏ transaction, retry và ranh giới I/O

Giả sử một application service chỉ có 20 dòng điều phối **saveCertificate → publishEvent**, nhưng framework gắn transaction hoặc outbox tại lớp đó. Nó có thể nhìn giống Middle Man, song xóa sẽ ảnh hưởng thứ tự, tính nhất quán và khả năng retry.

**Gộp lớp không tự bảo đảm tính nguyên tử**. Những ràng buộc lỗi một phần, concurrency, idempotency và chính sách retry đang cần phải được giữ ở ranh giới thích hợp.

### 9.4. Đừng phá hợp đồng công khai mà không migration

Nếu interface **EligibilityEngine** đã được export cho partner hoặc có plugin triển khai **EligibilityRule**, việc xóa là **breaking change** với họ dù test nội bộ xanh. Có thể giữ compatibility shim, deprecate và phát hành theo chính sách version; nội bộ vẫn dùng đường đơn giản mới.

### 9.5. Đừng thay thế abstraction bằng sao chép

Một rule engine nhiều tầng có thể thừa, nhưng cùng một hàm **evaluateCertificateEligibility** nên là **nguồn quyết định**. Nếu controller, email và job đều tự viết ba điều kiện, việc đổi ngưỡng sẽ lan ra nhiều nơi và tạo lỗi không thống nhất.

**Đơn giản hóa tốt thường rút bớt đường đi đến quyết định, không phân tán chính quyết định ấy.**

## 10. Phương pháp chẩn đoán với bằng chứng và chỉ số

### 10.1. Bản đồ trách nhiệm và nơi thay đổi

Với mỗi lớp hoặc interface bị nghi tổng quát hóa quá sớm, ghi:

| Thành phần | Có quyết định riêng? | Bên dùng được xác nhận? | Lý do thay đổi thực? | Có thể rút gọn? |
| --- | --- | --- | --- | --- |
| **ActiveLearnerRule** | Một kiểm tra trạng thái. | Chỉ engine mặc định trong ví dụ. | Đổi chính sách tài khoản. | Có thể đưa vào hàm chính sách. |
| **AllRequiredLessonsRule** | Một kiểm tra bao phủ bài học. | Chỉ engine mặc định. | Đổi điều kiện bài bắt buộc. | Có thể đưa vào hàm chính sách. |
| **MinimumScoreRule** | So điểm với ngưỡng. | Chỉ engine mặc định. | Đổi điều kiện điểm. | Có thể đưa vào hàm chính sách. |
| **EligibilityRuleRegistry** | Chỉ tìm factory theo key. | Chỉ hàm dựng engine. | Chưa có plugin/đăng ký động được xác nhận. | Ứng viên loại bỏ. |
| **CertificatePolicyFactory** | Chỉ chấp nhận **default**. | Chỉ điểm khởi tạo policy. | Chưa có policy khác. | Ứng viên loại bỏ. |
| **evaluateCertificateEligibility** | Quyết định đủ điều kiện và thứ tự lý do. | Use case kiểm tra chứng chỉ. | Đổi quy tắc chứng chỉ đã xác nhận. | Nên giữ làm nguồn quyết định. |

Đây là bảng cho **bài toán giả định**, không phải bằng chứng về codebase của bạn. Trong dự án thật, mỗi ô **“chỉ một bên dùng”** phải được chứng minh bằng phạm vi tìm kiếm và hợp đồng cụ thể.

### 10.2. Những chỉ số có thể hỗ trợ

| Chỉ số/bằng chứng | Có thể giúp thấy | Không thể tự kết luận |
| --- | --- | --- |
| **Số lớp và tầng ủy quyền** | Đường đọc phải đi qua nhiều nơi mà không thêm quyết định. | Mỗi tầng đều thừa; có thể tồn tại boundary cần thiết. |
| **LOC, số method, số implementation** | Abstraction rất nhỏ hoặc chưa được triển khai đa dạng. | Một class ít dòng hoặc một implementation là sai. |
| **Fan-in/fan-out** | Ảnh hưởng tới caller và dependency khi bỏ tầng trung gian. | Bao phủ hết consumer qua DI, reflection hoặc public API. |
| **Số DI binding, registry key, config flag** | Bề mặt cấu hình và khởi tạo cần hiểu. | Tất cả flag đều không dùng hoặc có thể xóa. |
| **Churn/co-change từ PR** | Các tầng phải đổi cùng nhau chỉ để truyền một tham số mới. | Co-change luôn là dấu hiệu thiết kế kém; phát hành lớn cũng gây co-change. |
| **Coverage và contract tests** | Những đường thực thi và hợp đồng đã được kiểm tra. | Test xanh chứng minh không có consumer ngoài repo. |
| **Thời gian sửa một yêu cầu** | So sánh chi phí tìm nơi sửa và chạy test trước/sau. | Một lần đo chịu ảnh hưởng kỹ năng người thực hiện và tính chất yêu cầu. |
| **Lỗi do config/extension** | Hành vi khó truy vết, key sai, rule thiếu hoặc thứ tự biến đổi không đúng. | Mọi lỗi đều do tổng quát hóa, thay vì validation hoặc quản trị cấu hình. |

### 10.3. So sánh bằng cùng một yêu cầu, không bằng hình dạng sơ đồ

Hãy dùng kịch bản **“thay ngưỡng điểm từ 70 lên 75 cho policy hiện tại”**:

- Trước: người sửa cần biết ngưỡng được tạo trong registry ở đâu, rule nào được đăng ký, policyName nào được chọn và engine gọi rule theo thứ tự nào.
- Sau: người sửa xác định **MIN_CERTIFICATE_SCORE** tại hàm chính sách, kiểm tra test ngưỡng **74/75**, và xác nhận quy tắc hiệu lực.
- Trong cả hai: nếu chứng chỉ lịch sử đã cấp phải dùng policy cũ, cần xử lý version/snapshot theo yêu cầu, không được chỉ sửa constant rồi tính lại tất cả.

Khi một yêu cầu thay đổi có thật trở nên cục bộ và dễ kiểm chứng hơn **mà không đánh mất hợp đồng**, đó là bằng chứng thiết kế tiến bộ. Giảm từ sáu class xuống một hàm chỉ là một hệ quả, không phải mục tiêu tự thân.

## 11. Quy trình refactoring từng bước

### Bước 1 — Nêu rõ trường hợp sử dụng hiện tại

Ghi lại **input, output, điều kiện, lý do lỗi, bên dùng và tác dụng phụ**. Với cấp chứng chỉ, xác nhận chỉ có một policy mặc định và ba điều kiện theo thứ tự. Nếu còn nghi ngờ nhiều policy hoặc tenant, ghi là **chưa xác minh**, không tự kết luận.

### Bước 2 — Vẽ đường đi của một quyết định

Lần theo từ caller đến dòng thực thi quy tắc. Đánh dấu tầng nào **quyết định**, tầng nào chỉ **chọn**, tầng nào chỉ **chuyển tiếp**. Xem các điểm chọn có thực sự được dùng với hơn một phương án không.

### Bước 3 — Tìm consumer và điểm mở rộng ẩn

Rà import, DI, config, plugin, reflection, public API, test fake, artifact và consumer ngoài repo khi có. Đánh dấu **đã kiểm, không áp dụng, chưa biết**. Không xóa điểm mở rộng công khai khi chưa giải quyết mức tương thích.

### Bước 4 — Đặt test bảo vệ hành vi

Test kết quả kỳ vọng, thứ tự lỗi, ranh giới ngưỡng và dữ liệu bất thường thuộc contract. Với I/O, test transaction, retry, error mapping và lifecycle. Chỉ thay một yếu tố kiến trúc sau khi đã có đường kiểm tra tương ứng.

### Bước 5 — Trích xuất lõi đơn giản, có tên

Tạo hàm hoặc thành phần gắn kết cho quyết định thực. Giữ input/output rõ, không kéo I/O vào lõi thuần. Trong ví dụ, tạo **evaluateCertificateEligibility** với các guard clause và hằng ngưỡng theo tên miền.

### Bước 6 — Di chuyển caller theo từng nhóm

Đầu tiên đổi caller nội bộ; chạy test và build của phạm vi được phép. Có thể giữ factory cũ gọi sang hàm mới tạm thời khi đang migration, miễn ranh giới hành vi không đổi. Không để hai bộ quy tắc sống song song mà cập nhật độc lập.

### Bước 7 — Xóa abstraction không còn giá trị

Sau khi mọi caller, DI/config và consumer được hỗ trợ đã xử lý, bỏ registry/factory/wrapper không còn trách nhiệm. Nếu là API công khai, dùng deprecation và chính sách phiên bản thay vì xóa tức thì.

### Bước 8 — Đo lại và nêu điều kiện tạo abstraction sau này

Đánh giá một yêu cầu thật trước/sau. Ghi tín hiệu kích hoạt mở rộng: ví dụ **có hai policy đang chạy với khác biệt logic**, **có contract plugin**, hoặc **phải đổi nhà cung cấp I/O độc lập**. Không viết ngay framework cho cả ba tình huống nếu chúng chưa hiện diện.

## 12. Tình huống đối chiếu: khi nào đơn giản, khi nào giữ cấu trúc

### Tình huống A — Registry cho một định dạng xuất báo cáo

Ứng dụng chỉ xuất CSV, nhưng có **ExporterFactory**, **ExporterRegistry**, **ExporterStrategy** và ba cờ cho PDF/XLSX chưa được chốt.

**Đánh giá:** nếu không có plugin, hợp đồng ngoài hoặc định dạng đang dùng khác, một hàm/module **exportReportCsv** có input/output rõ có thể đơn giản hơn. Tuy nhiên, vẫn cần giữ **quy tắc escape CSV, xử lý dữ liệu nhập và test encoding**; bỏ tầng tổng quát không cho phép bỏ an toàn dữ liệu.

**Kích hoạt mở rộng:** khi xuất XLSX thật sự được chấp thuận, xem hai định dạng có dùng chung mô hình báo cáo hay không; có thể thêm một hàm riêng trước khi cần registry.

### Tình huống B — PaymentGateway interface chỉ một implementation

Use case thanh toán chỉ kết nối một SDK hiện tại và interface **PaymentGateway** rất nhỏ. Test cần fake để mô phỏng timeout, thất bại và yêu cầu bị xử lý lặp.

**Đánh giá:** ranh giới gateway **có giá trị ngay lúc này** vì cô lập I/O và giúp kiểm tra hành vi. Không gọi nó là tổng quát hóa sớm chỉ vì chưa có nhà cung cấp thứ hai. Có thể giản lược factory/registry bao quanh nó nếu không có nhu cầu chọn provider.

### Tình huống C — Mười flag trong một hàm “đa năng”

Một hàm **process(..., enableA, enableB, preferNewRule, allowLegacy, retryMode, ...)** hình thành để thay cho nhiều lớp, mặc dù chỉ hai tổ hợp flag được dùng.

**Đánh giá:** tổng quát hóa không nhất thiết nằm ở số class; **hàm tổng quát quá mức** cũng có thể tạo trạng thái không hợp lệ và khó test. Thay bằng hai use case có tên rõ, parameter object hợp lý hoặc policy lựa chọn cụ thể; chỉ giữ các lựa chọn có contract.

### Tình huống D — Hai kiểu xuất CSV trùng một phần nhưng khác trách nhiệm

Báo cáo điểm và báo cáo giao dịch đều ghi CSV. Một người muốn tạo **UniversalReportEngine** cho cả hai vì có vòng lặp tạo dòng giống nhau.

**Đánh giá:** có thể chia sẻ **bộ escape CSV** nếu cùng quy tắc kỹ thuật; không tự động gộp **mô hình báo cáo** và chính sách dữ liệu của hai miền. DRY áp dụng cho tri thức chung thật, không phải mọi cú pháp giống nhau.

### Tình huống E — Chính sách chứng chỉ đổi theo ngày hiệu lực

Từ một ngày được công bố, học viên đăng ký trước đó vẫn chịu ngưỡng 70, người đăng ký mới dùng ngưỡng 80. Kết quả chứng chỉ lịch sử phải tái hiện.

**Đánh giá:** đây là nhu cầu **version và thời điểm** có thật. Cần xác nhận sự kiện nào quyết định version (ngày đăng ký, ngày học hay ngày đánh giá), lưu dữ liệu đủ truy vết và test ca ranh giới. Một constant duy nhất có thể không đủ; policy version object hoặc bảng hiệu lực có thể phù hợp. Không bắt buộc dùng plugin registry nếu chỉ có hai policy theo thời điểm.

### Tình huống F — Callback cho plugin đối tác

Sản phẩm đã ký hợp đồng cho phép đối tác đăng ký một validator cho chứng chỉ. Internal repo hiện có một validator mặc định; plugin đối tác được phát triển ở repo khác.

**Đánh giá:** extension point là **hợp đồng có consumer độc lập**, không phải suy đoán. Không xóa interface/registry vì chỉ thấy một implementation nội bộ; cần contract test, version và khả năng tải plugin. Có thể xem lại naming/API nhưng phải giữ cam kết tương thích.

### Tình huống G — Lớp nhỏ nhưng bảo vệ bất biến

**Money** có constructor/factory kiểm tra đồng tiền và giới hạn số nguyên, phương thức cộng chỉ chấp nhận cùng currency. Nó chỉ vài chục dòng.

**Đánh giá:** lớp mang giá trị miền rõ. Thay bằng number chỉ để giảm class có thể tạo Primitive Obsession và lỗi cộng sai đơn vị. YAGNI không phủ nhận bất biến đang cần.

### Tình huống H — Factory ủy quyền nhưng mang hành vi vận hành

**ClientFactory** tạo HTTP client có timeout, proxy, certificate, retry và telemetry được cấu hình theo môi trường.

**Đánh giá:** việc tạo client đang có **trách nhiệm cấu hình và vòng đời**. Không xóa chỉ vì factory trả một implementation hiện tại. Nếu muốn đơn giản, phải chứng minh cấu hình vẫn được áp dụng ở nơi khác, test khởi tạo và xử lý lỗi phù hợp.

### Tình huống I — “Tổng quát hóa” để né một Long Method

Một phương thức 120 dòng được cắt thành **15 Strategy**, mỗi strategy chỉ có một phép gán và được registry gọi theo thứ tự cố định. Logic thật vẫn là một quy trình đơn nhất.

**Đánh giá:** có thể đã chuyển gánh nặng đọc từ Long Method sang Speculative Generality và Middle Man. Xem lại các giai đoạn có tên miền thật, biến tạm, tác dụng phụ và bất biến; một số helper thuần có thể đủ mà không cần registry.

## 13. Bài tập tự kiểm tra

### Bài 1 — Một interface, một implementation

**ReportExporter** có interface và **CsvExporter**. Chỉ có một định dạng được xác nhận, không plugin, không mock I/O, không public API và không cần chọn provider.

**Câu hỏi:** Có nên giữ cả factory và registry?

**Gợi ý:** Chưa thấy giá trị từ việc chọn implementation; có thể dùng một module/hàm CSV với API rõ. Vẫn cần test format, encoding và nội dung. Kiểm tra caller/config trước khi xóa từng tầng.

### Bài 2 — Không phải cứ một implementation là thừa

Một **Clock** interface chỉ có **SystemClock** trong production, nhưng unit test cần **FakeClock** để kiểm tra thời hạn 24 giờ.

**Câu hỏi:** Có nên inline **new Date()** vào các use case?

**Gợi ý:** Không nếu làm test khó, phụ thuộc thời gian thực và khó mô phỏng biên. Có thể giữ interface hoặc một hàm thời gian được inject; bảo vệ điểm thay thế đang có ích.

### Bài 3 — Sửa thứ tự rule khi gộp

Engine cũ kiểm tra **NOT_ACTIVE → MISSING_REQUIRED_LESSON → LOW_SCORE**. Hàm mới kiểm tra **LOW_SCORE** trước để viết ngắn hơn.

**Câu hỏi:** Đây có phải refactoring bảo toàn hành vi không?

**Gợi ý:** Không với input sai nhiều điều kiện. Lý do trả về khác là hành vi quan sát được. Test trường hợp học viên suspended, thiếu bài và điểm thấp; giữ thứ tự ưu tiên nếu chưa có yêu cầu đổi.

### Bài 4 — Biến thể thứ hai đã được chấp thuận

Hai chương trình chứng chỉ khác nhau chỉ ở ngưỡng điểm 70 và 85, đều đang sử dụng. Nhóm đề xuất một rule engine nạp động 30 loại rule.

**Câu hỏi:** Mức trừu tượng đầu tiên hợp lý là gì?

**Gợi ý:** Một policy context hoặc bảng ngưỡng theo chương trình có thể đủ nếu chỉ khác dữ liệu. Test lựa chọn chương trình, ranh giới điểm và hiệu lực. Cần registry/Strategy khi có khác biệt hành vi hoặc extension được chứng minh, không chỉ vì hai con số khác nhau.

### Bài 5 — Mười flag để hỗ trợ tương lai

Một hàm có nhiều cờ **useNewProvider**, **allowThirdParty**, **enableCertificateV3**. Không có cấu hình nào bật chúng; ticket chưa được duyệt.

**Câu hỏi:** Có thể xóa ngay không?

**Gợi ý:** Chúng là ứng viên tổng quát hóa sớm, nhưng cần rà deploy config, feature rollout, các tenant, test, caller và consumer ngoài repo. Sau khi xác nhận không có đường đang dùng và không có cam kết, bỏ flag/dead branch cùng regression tests.

### Bài 6 — Registry cần giữ vì hợp đồng

Repo nội bộ chỉ có một **EligibilityRule**, nhưng tài liệu plugin đã được cung cấp cho đối tác và họ có thể đăng ký rule riêng.

**Câu hỏi:** “Find Usages” nội bộ chỉ thấy một rule có chứng minh registry thừa không?

**Gợi ý:** Không. Có consumer ngoài phạm vi repo và hợp đồng mở rộng đã xác nhận. Cần kiểm tra plugin manifest, contract test, version và nhóm đối tác trước khi đổi hoặc xóa API.

### Bài 7 — Cùng cú pháp không cùng chính sách

Giảm giá VIP và phí dịch vụ đều 10%. Nhóm tạo **UniversalPercentageRuleEngine** để dùng chung.

**Câu hỏi:** Có phải DRY không?

**Gợi ý:** Hai quy tắc có thể thay đổi độc lập và thuộc hai người chủ khác nhau. Chỉ nên chia sẻ phép toán kỹ thuật thật sự chung, không dùng chung giá trị/chính sách chỉ vì cùng số 0,1.

### Bài 8 — Đơn giản hóa phá snapshot lịch sử

Nhóm bỏ **CertificatePolicyVersion** vì hiện chỉ có ngưỡng 70 và thay bằng hằng hiện hành. Một năm sau, xuất lại chứng chỉ cũ phải biết tiêu chuẩn đã dùng khi cấp.

**Câu hỏi:** Khi nào version là yêu cầu thật?

**Gợi ý:** Nếu hợp đồng đã yêu cầu audit/reissue giữ chính sách tại thời điểm cấp, version/snapshot là một phần của dữ liệu cần bảo vệ ngay. Nếu chưa có yêu cầu và chỉ đang dự đoán, cần xem chi phí trì hoãn, không dựng engine đầy đủ theo cảm giác.

### Bài 9 — Xóa lớp khiến logic bị sao chép

Một **DiscountPolicy** gồm hai method được thay bằng điều kiện viết ngay trong controller, email và batch job.

**Câu hỏi:** Đã đơn giản hóa chưa?

**Gợi ý:** Có thể ngắn ở từng caller nhưng làm mất nguồn quyết định chung, tăng nguy cơ Duplicate Code và Shotgun Surgery. Giữ một hàm/policy thuần có tên, để các nơi tiêu thụ kết quả thay vì tự lập lại điều kiện.

### Bài 10 — Đánh giá một bản refactor

Trước refactor có 12 class, sau còn 3 class; unit test xanh nhưng DI binding ở môi trường staging không resolve và metric latency biến mất.

**Câu hỏi:** Có thể tuyên bố thành công chỉ nhờ giảm class và test xanh không?

**Gợi ý:** Không. Phải kiểm chứng runtime wiring, instrumentation, contract và tác dụng phụ. Giảm tầng không tự bảo toàn hành vi vận hành, đặc biệt khi các trách nhiệm nằm trong decorator/proxy.

## 14. Mẫu ghi chú quyết định đơn giản hóa trong code review

| Mục | Cần ghi bằng chứng |
| --- | --- |
| **Trường hợp sử dụng đã xác nhận** | Ai dùng, input/output, acceptance criteria, trường hợp biên, trạng thái hiện tại. |
| **Giả thuyết về tổng quát hóa sớm** | Tầng nào chỉ dự phòng, key/flag nào không có trường hợp sử dụng? |
| **Bản đồ quyết định** | Nơi nào thực sự định nghĩa chính sách, nơi nào chỉ forward hoặc lựa chọn? |
| **Bên gọi và extension** | Direct calls, DI, config, plugin, framework, public API, test fake, consumer ngoài repo được kiểm thế nào? |
| **Ranh giới quan trọng** | Bất biến, I/O, transaction, retry, test seam, schema/version hoặc compatibility. |
| **Phương án đơn giản nhất** | Hàm, module, policy object, factory nhỏ, giữ interface hay loại Middle Man? |
| **Phản chứng** | Có biến thể thật, hợp đồng công khai hoặc lịch sử thay đổi độc lập nào khiến abstraction nên giữ? |
| **Bảo vệ hành vi** | Kết quả, thứ tự lỗi, ranh giới ngưỡng, input sai, dữ liệu lịch sử và tác dụng phụ nào cần test? |
| **Phạm vi migration** | Những caller nào đã chuyển, cấu hình nào đổi, shim/deprecation nào đang tồn tại? |
| **Tiêu chí thành công** | Ít chỗ phải suy luận hơn, quyết định có một nguồn, không lan coupling và contract vẫn đúng. |
| **Tín hiệu tạo extension sau này** | Biến thể nào được chấp thuận hoặc chi phí thay đổi nào đủ để cân nhắc thêm abstraction? |

## Ghi nhớ

- **Premature Generalization** không phải mọi abstraction: nó là tính tổng quát được xây dựng **trước khi có đủ nhu cầu đã xác nhận**, làm tăng chi phí hiểu và thay đổi.
- **Bắt đầu từ use case thực**, kiểm chứng input/output, quy tắc, caller, điểm mở rộng và người sở hữu thay đổi. Không thiết kế framework cho “mọi tình huống có thể xảy ra”.
- **Interface hoặc lớp một method vẫn có thể có giá trị** nếu bảo vệ test seam, bất biến, hợp đồng tích hợp hoặc API công khai.
- **Đơn giản hóa phải giữ chính sách và hành vi**: thứ tự lý do lỗi, điều kiện biên, dữ liệu lịch sử và tác dụng phụ quan trọng.
- **YAGNI, KISS và DRY bổ trợ nhau**: không dự đoán quá xa; giữ cấu trúc dễ hiểu; không sao chép cùng một quyết định ở nhiều nơi.
- **Tạo abstraction khi có bằng chứng mới**, không theo số lượng class. Biến thể thật, plugin contract, yêu cầu version hoặc lịch sử thay đổi có thể làm một ranh giới mới trở nên cần thiết.
- **Đo thành công bằng chi phí của một thay đổi thực tế**, không chỉ số class, LOC, interface hay tầng gián tiếp đã bị xóa.

Khi gặp một thiết kế nhiều lớp, hãy thử hỏi: **“Những trường hợp sử dụng nào đang buộc các tầng này phải tồn tại?”, “Nếu giữ chỉ phần đang cần, ta có bảo toàn toàn bộ hành vi và hợp đồng không?”, “Điều kiện cụ thể nào trong tương lai sẽ khiến ta cần thêm lại một điểm mở rộng?”**. Đó là cách đơn giản hóa có kiểm chứng, thay vì xóa pattern một cách máy móc hoặc giữ lại sự phức tạp chỉ vì sợ thay đổi sau này.
