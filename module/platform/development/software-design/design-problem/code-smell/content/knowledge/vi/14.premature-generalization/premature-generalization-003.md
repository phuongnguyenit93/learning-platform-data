# Nhận diện tầng trừu tượng, tham số và cơ chế cấu hình quá mức

## Mục tiêu bài học

**Tổng quát hóa sớm (Premature Generalization / Speculative Generality)** xảy ra khi hệ thống tạo ra quá nhiều khả năng mở rộng, biến thể, tầng trung gian hoặc điểm cấu hình **trước khi có nhu cầu thực tế đủ rõ để biện minh cho chi phí ấy**. Kết quả có thể là một thay đổi nhỏ phải đi qua nhiều interface, factory, registry, option và file cấu hình, trong khi phần mềm hiện chỉ có một hoặc hai trường hợp sử dụng đơn giản.

Trong chương **Tổng quát hóa sớm**, bài học tập trung vào cách **nhận diện tầng trừu tượng, tham số và cơ chế cấu hình quá mức**. Đây là một code smell có thể đi cùng Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery. Việc nhìn thấy abstraction hay cấu hình không tự động đồng nghĩa thiết kế kém; ta cần kiểm tra **nhu cầu thay đổi thật, hợp đồng, test, phạm vi ảnh hưởng và chi phí bảo trì**, rồi mới cân nhắc refactoring.

Sau bài học, bạn có thể:

- Phát hiện các dấu hiệu của **tầng trừu tượng dư**, **tham số chưa có trường hợp sử dụng** và **cấu hình có quá nhiều trạng thái**.
- Phân biệt thiết kế **có điểm mở rộng cần thiết** với **điểm mở rộng do suy đoán**.
- Theo dấu một yêu cầu nghiệp vụ xuyên qua interface, adapter, factory, registry và các cấu hình để đánh giá giá trị của từng tầng.
- Đánh giá rủi ro của boolean flags, optional parameters, generic rule engine, plugin system và policy được cấu hình động.
- Đề xuất cách **thu hẹp hợp đồng**, **gỡ tầng chuyển tiếp**, **thay cơ chế tổng quát bằng logic rõ nghĩa** hoặc giữ nguyên abstraction khi có căn cứ.
- Bảo vệ hành vi hiện có bằng test, hợp đồng API và dữ liệu lịch sử khi đơn giản hóa mã.

## 1. Vì sao “thiết kế để mở rộng” đôi khi thành code smell?

Khả năng mở rộng là một mục tiêu hợp lệ. Ví dụ, một ứng dụng thực sự hỗ trợ nhiều nhà cung cấp thanh toán nên có ranh giới ổn định để không lan truyền kiểu dữ liệu của từng vendor vào nghiệp vụ. Nhưng một ứng dụng chỉ có **một cách tính học phí cố định**, chưa có kế hoạch hỗ trợ thuật toán khác, có thể không cần một `PricingRuleRegistry`, một `RuleFactory`, ba interface, một ngôn ngữ biểu thức cấu hình và hàng chục cờ để đi đến một phép tính.

Vấn đề không nằm ở số lượng file tuyệt đối mà ở **chênh lệch giữa độ phức tạp của nhu cầu và độ phức tạp của cơ chế**.

Một số dấu hiệu thường gặp:

- Để thay một tỷ lệ phần trăm, lập trình viên phải xem qua **nhiều tầng ủy quyền** không thực hiện quyết định mới.
- Một interface chỉ có một implementation, nhưng nhóm đã lập sẵn 5 extension point không có yêu cầu cụ thể.
- Hàm nhận nhiều cờ `enableX`, `useY`, `overrideZ` mà hầu hết lời gọi luôn truyền cùng một giá trị.
- Một cấu hình có nhiều tổ hợp hợp lệ về mặt cú pháp nhưng **không có ý nghĩa nghiệp vụ**.
- Tên kiểu và method quá tổng quát: `Rule`, `Processor`, `Context`, `Manager`, `execute`, `handle`, khiến người đọc phải lần theo đến tầng sâu mới biết hệ thống làm gì.
- Test phải dựng factory, registry, loader, adapter và mock cho một phép tính vốn thuần túy.
- Một thay đổi đơn giản gây **Shotgun Surgery** vì có quá nhiều lớp chuyển tiếp, cấu hình và mapping.

**Đây là tín hiệu điều tra, không phải phán quyết.** Interface có một implementation vẫn có thể cần thiết để cách ly I/O, bảo đảm hướng phụ thuộc, hoặc hình thành hợp đồng giữa hai đội. Cờ tính năng có thể cần cho rollout và rollback. Câu hỏi là **mỗi điểm phức tạp đang phục vụ yêu cầu hoặc rủi ro thực tế nào**.

## 2. Ba chiều cần nhận diện riêng

| Chiều | Biểu hiện | Nỗi đau điển hình | Câu hỏi đầu tiên |
| --- | --- | --- | --- |
| **Tầng trừu tượng** | Interface → factory → adapter → facade → handler; nhiều lớp chỉ chuyển tiếp | Khó truy vết, thêm file cho mỗi tính năng, hợp đồng không rõ | Tầng này bảo vệ ranh giới hay chỉ chuyển một lời gọi? |
| **Tham số và biến thể** | Nhiều option tùy chọn, flag boolean, generic context chứa dữ liệu dư | Call site khó hiểu, tổ hợp trạng thái không hợp lệ | Có caller thật nào cần từng biến thể? |
| **Cơ chế cấu hình** | Rule engine, registry, plugin loader, DSL, cấu hình JSON cho logic nhỏ | Thêm kiểm tra cấu hình, thứ tự ưu tiên, version, debug runtime | Ai thay đổi cấu hình, thường xuyên và vì lý do gì? |

Ba chiều thường kéo theo nhau: một interface tổng quát cần factory; factory cần registry; registry cần cấu hình loại rule; cấu hình lại sinh ra nhiều tham số để mọi implementation “tương thích”. Để tìm đúng nguyên nhân, phải xem **điểm nào bắt đầu từ nhu cầu có thật** và điểm nào là giả định cho tương lai.

### Khái niệm liên quan

- **YAGNI (You Aren't Gonna Need It):** đừng triển khai tính năng hoặc khả năng biến thể khi chưa có nhu cầu đủ rõ.
- **KISS (Keep It Simple):** ưu tiên cơ chế dễ hiểu, nhưng không đồng nghĩa bỏ qua an toàn, hợp đồng hoặc kiến trúc cần thiết.
- **OCP (Open/Closed Principle):** điểm mở rộng hữu ích khi có **trục biến thể đã biết và hợp đồng ổn định**, không yêu cầu tạo interface cho mọi hàm.
- **DIP (Dependency Inversion Principle):** sự phụ thuộc của nghiệp vụ vào hợp đồng có thể rất cần thiết khi cách ly chi tiết hạ tầng; không nên xóa port chỉ vì thấy một adapter.

Các nguyên tắc này hỗ trợ đặt câu hỏi, không cung cấp công thức “bao nhiêu interface là quá nhiều”.

## 3. Ví dụ: một phép tính học phí bị tổng quát hóa

Giả sử hệ thống quản lý ghi danh khóa học có chính sách **đã xác nhận** sau:

1. Khóa học loại `COMMUNITY` có học phí phải trả bằng **0 VND**.
2. Với khóa học `REGULAR`, học viên `PREMIUM` được giảm **10%** học phí gốc.
3. Với khóa học `REGULAR` và học viên `STANDARD`, trả học phí gốc.
4. Tiền là số nguyên VND, không âm và nằm trong miền giá trị an toàn theo hợp đồng.
5. Quy tắc `COMMUNITY` được ưu tiên trước giảm giá theo hạng học viên.

Ứng dụng hiện **chỉ có các trường hợp này**. Một nhóm phát triển muốn “chuẩn bị cho mọi chương trình khuyến mãi tương lai” nên thiết kế:

```ts
type PricingOptions = {
  enableMembershipRules?: boolean;
  allowCommunityFree?: boolean;
  useAlternativeRounding?: boolean;
  customDiscountPercent?: number;
  fallbackPolicyId?: string;
  allowMultipleRules?: boolean;
  overrideFinalFeeVnd?: number;
};

interface RuleContext {
  [key: string]: unknown;
}

interface PricingRule {
  name(): string;
  supports(context: RuleContext): boolean;
  calculate(context: RuleContext, options: PricingOptions): number;
}

interface RuleProvider {
  load(ruleId: string): Promise<PricingRule>;
}

class ConfigurablePricingEngine {
  constructor(private readonly provider: RuleProvider) {}

  async calculate(
    ruleId: string,
    context: RuleContext,
    options: PricingOptions
  ): Promise<number> {
    const rule = await this.provider.load(ruleId);
    if (!rule.supports(context)) {
      throw new Error("RULE_NOT_SUPPORTED");
    }
    return rule.calculate(context, options);
  }
}
```

Đây là **mô hình minh họa rủi ro**, không phải một implementation đầy đủ. Chưa có validation, quy tắc kết hợp nhiều rule hoặc xử lý lỗi nạp cấu hình; chính những điểm chưa rõ này làm tăng chi phí của cơ chế.

### 3.1. Những điều đáng hỏi

- Hiện có **bao nhiêu `PricingRule` được dùng trong sản phẩm**, ở những môi trường và phiên bản nào?
- Có yêu cầu thật cho `allowMultipleRules` không? Nếu hai ưu đãi cùng áp dụng, thứ tự và cách làm tròn là gì?
- `fallbackPolicyId` có nghĩa gì khi rule đang tính **số tiền có thể thu của người dùng**? Fallback lỗi có làm tính sai tiền không?
- `overrideFinalFeeVnd` có được phép vượt qua quy tắc COMMUNITY miễn phí? Ai được quyền cấu hình?
- `useAlternativeRounding` là quy tắc nào? Có hợp đồng nghiệp vụ và test hai cách làm tròn chưa?
- `RuleContext` cho phép mọi khóa `string` và mọi giá trị `unknown`: ai kiểm tra dữ liệu bắt buộc và đơn vị tiền?
- `RuleProvider.load` có thực sự cần I/O bất đồng bộ? Nếu chỉ nạp hằng số nội bộ, cơ chế này có đang thêm lỗi và độ trễ không?

Một abstraction đáng nghi khi **tên và hợp đồng không diễn đạt được các bất biến của nghiệp vụ**, nhưng lại tạo rất nhiều khả năng mà dự án chưa biết cách kiểm thử hoặc quản trị.

## 4. So sánh với phương án giải quyết đúng nhu cầu hiện tại

Nếu đã xác minh chính sách chỉ gồm những trường hợp trên, một hàm thuần túy có thể đủ:

```ts
type MembershipTier = "STANDARD" | "PREMIUM";
type CourseType = "REGULAR" | "COMMUNITY";

type EnrollmentPricingInput = Readonly<{
  baseFeeVnd: number;
  membershipTier: MembershipTier;
  courseType: CourseType;
}>;

function calculateEnrollmentFeeVnd(
  input: EnrollmentPricingInput
): number {
  if (
    !Number.isSafeInteger(input.baseFeeVnd)
    || input.baseFeeVnd < 0
    || input.baseFeeVnd > 1_000_000_000
  ) {
    throw new Error("INVALID_BASE_FEE");
  }

  if (input.courseType === "COMMUNITY") {
    return 0;
  }

  if (input.membershipTier === "PREMIUM") {
    return Math.round(input.baseFeeVnd * 0.9);
  }

  return input.baseFeeVnd;
}
```

Các kiểu union của TypeScript diễn đạt miền giá trị có chủ đích. Nếu đầu vào đến từ JSON hoặc hệ thống ngoài, cần kiểm tra **runtime** cho `membershipTier` và `courseType` tại biên; kiểu TypeScript không tự bảo vệ dữ liệu nhận từ bên ngoài.

**Đây là một thiết kế thay thế có điều kiện, không mặc định là refactoring bảo toàn hành vi của `ConfigurablePricingEngine`.** Nếu engine hiện tại đã có caller dựa vào option override, rounding khác hoặc fallback, bỏ những tính năng ấy là thay đổi hợp đồng. Cần xác định cái nào là yêu cầu được hỗ trợ, cái nào chưa có caller và cái nào chỉ là ý tưởng trước khi đơn giản hóa.

### Lợi ích có thể kiểm chứng

- Người đọc thấy ngay **ba đường nghiệp vụ**, không cần mở file cấu hình và registry.
- Đầu vào có tên và loại cụ thể; không phụ thuộc `Record<string, unknown>`.
- Không có trạng thái cấu hình vô nghĩa như “cho phép kết hợp nhiều rule” khi chưa có hợp đồng kết hợp.
- Test có thể bao phủ các trường hợp hợp lệ và biên bằng vài ca rõ nghĩa.
- Thay đổi một quy tắc đã xác nhận diễn ra ở nơi có quyền sở hữu rõ, với tác động được truy vết.

**Một hàm đơn giản không có nghĩa hệ thống không bao giờ được mở rộng.** Khi xuất hiện biến thể có bằng chứng, ta có thể trích một policy hoặc thêm một điểm mở rộng từ cấu trúc đã hiểu.

## 5. Nhận diện tầng trừu tượng quá mức

Một cách rà soát là theo dấu **một thay đổi cụ thể** từ API đến nơi quyết định nghiệp vụ.

Ví dụ yêu cầu: “Khóa COMMUNITY tiếp tục miễn phí, nhưng hạng PREMIUM của khóa REGULAR được giảm 15% thay vì 10%”.

Ở thiết kế tổng quát, đường thay đổi có thể là:

```mermaid
flowchart LR
    A["Checkout API"] --> B["PricingFacade"]
    B --> C["PricingEngine"]
    C --> D["RuleFactory"]
    D --> E["RuleRegistry"]
    E --> F["RuleProvider"]
    F --> G["PremiumRule"]
    G --> H["Formula + rounding"]
```

Sơ đồ chỉ là ví dụ giả định. Hãy kiểm tra từng nút:

1. Nó có **ra quyết định nghiệp vụ, bảo vệ bất biến, chuyển đổi giao thức hoặc cách ly phụ thuộc** không?
2. Nó có nhiều implementation/caller có **nhu cầu khác nhau thực sự** không?
3. Nếu bỏ đi, những phần nào phải biết thêm chi tiết hoặc bị phụ thuộc sai chiều?
4. Tầng đó có hợp đồng độc lập được test và version hóa hay chỉ là một dòng gọi sang tầng kế tiếp?
5. Việc thay đổi `10% → 15%` phải sửa ở đâu? Có bị phát tán qua metadata, config, factory và UI không?

### Phân biệt tầng có lý do và tầng chỉ chuyển tiếp

| Tầng | Có thể có giá trị khi | Có thể đang dư khi |
| --- | --- | --- |
| **Application service** | Điều phối use case, kiểm soát transaction/side effect | Chỉ ủy quyền một lời gọi không tạo ranh giới |
| **Domain policy** | Sở hữu quy tắc thay đổi độc lập và test được | Chỉ bọc một phép tính cố định vì “mai sau có nhiều chiến lược” |
| **Port / adapter** | Ngăn nghiệp vụ phụ thuộc SDK, DB hoặc hệ thống ngoài | Interface trùng hoàn toàn một lớp nội bộ, không giúp giảm phụ thuộc |
| **Factory** | Khởi tạo phức tạp, lựa chọn implementation có cơ sở | Chỉ `return new ConcreteRule()` ở một điểm dùng |
| **Registry / plugin loader** | Cho phép nạp extension bên ngoài hoặc nhiều module độc lập | Danh sách hai class cố định mà `switch` sẽ rõ hơn |
| **Facade** | Cung cấp API ổn định, che tích hợp nhiều nguồn | Chỉ chuyển nguyên tham số tới một method tương ứng |
| **Generic rule engine** | Nhiều quy tắc dữ liệu hóa và vận hành không cần deploy | Một tỷ lệ phần trăm cùng hai nhánh cố định |

Một tầng có thể hợp lý dù chỉ có **một implementation hiện tại**, nếu nó là hợp đồng mà một bên khác thực sự sử dụng hoặc bảo vệ sự phụ thuộc. Không dùng **“một interface, một class”** làm tiêu chí xóa tự động.

## 6. Nhận diện tham số quá mức và trạng thái không hợp lệ

Một hàm nhiều tham số không nhất thiết tổng quát hóa sớm, nhưng **tham số được thêm để chuẩn bị cho những biến thể chưa có** thường là dấu hiệu quan trọng.

Ví dụ:

```ts
calculateFee(
  baseFeeVnd,
  membershipTier,
  courseType,
  useNewRule,
  enablePremium,
  allowCommunityFree,
  combinePromotions,
  useBankersRounding,
  overrideRate,
  forceFallback
);
```

Các cờ làm call site khó hiểu và tạo nhiều tổ hợp.

Nếu có **5 boolean độc lập**, về mặt tổ hợp đã có đến **2⁵ = 32 trạng thái** trước khi xét các giá trị khác. Nhưng con số ấy **không có nghĩa có 32 hành vi được hỗ trợ hoặc 32 test luôn cần thiết**; nhiều tổ hợp có thể bất hợp lệ, không thể xảy ra hoặc không thuộc phạm vi sản phẩm. Vấn đề thực sự là **những trạng thái hợp lệ và quy tắc ưu tiên chưa được định nghĩa rõ**.

### Ví dụ ma trận trạng thái

| `allowCommunityFree` | `overrideRate` | `forceFallback` | Câu hỏi |
| --- | --- | --- | --- |
| true | không có | false | Đường nghiệp vụ đang hỗ trợ? |
| false | không có | false | Có yêu cầu thu tiền cho COMMUNITY không? |
| true | 0.2 | false | Override có vượt qua “COMMUNITY miễn phí” không? |
| true | không có | true | Fallback tính theo policy nào? |
| false | 0.2 | true | Thứ tự override, fallback và miễn phí là gì? |

Nếu không có **owner, hợp đồng và test** cho những tổ hợp này, các tham số đã tạo ra diện tích lỗi lớn hơn nhu cầu được biết.

### Cần phân biệt ba loại tham số

- **Đầu vào nghiệp vụ bắt buộc:** `baseFeeVnd`, `courseType`, `membershipTier` — các giá trị thật sự cần để tính phí.
- **Biến thể nghiệp vụ đã xác nhận:** ví dụ `pricingPolicyVersion` nếu phải tính giá theo thời điểm áp dụng.
- **Tùy chọn suy đoán:** `supportAnyFutureRule`, `forceFallback`, `allowMultipleRules` khi không có caller và hợp đồng.

Không nên xóa tham số chỉ vì chúng luôn nhận cùng giá trị trong unit test. Cần kiểm tra **caller thật, cấu hình deployment và public contract**.

### Đặt tên để thấy rủi ro

Những tên như `options`, `settings`, `context` không tự xấu. Nhưng nếu một object chứa **vừa dữ liệu nghiệp vụ, vừa hạ tầng, vừa các cờ triển khai**, hãy xem có thiếu ranh giới.

```ts
type PricingContext = {
  course: Course;
  student: Student;
  db: Database;
  logger: Logger;
  featureFlags: Record<string, boolean>;
  extra?: Record<string, unknown>;
};
```

Một bộ tính phí thuần túy thường **không cần** repository, logger hoặc cả aggregate. Truyền “God Context” có thể giúp số lượng tham số giảm nhưng làm **phạm vi dữ liệu và phụ thuộc tăng**, liên hệ với Long Parameter List, Data Clumps và Feature Envy.

## 7. Nhận diện cơ chế cấu hình quá mức

Cấu hình là một ranh giới hữu ích khi những người vận hành hoặc chủ sản phẩm cần thay đổi hành vi **theo đúng quyền và quy trình** mà không sửa code. Nhưng “đưa hết vào config” có thể biến một phép tính nhỏ thành một hệ thống ngôn ngữ thứ hai với lỗi runtime, ưu tiên rule và khó truy vết.

Ví dụ:

```json
{
  "engine": "generic",
  "rules": [
    {
      "id": "premium",
      "when": "student.tier == 'PREMIUM' && course.type != 'COMMUNITY'",
      "action": "multiply",
      "value": 0.9,
      "priority": 100
    },
    {
      "id": "community",
      "when": "course.type == 'COMMUNITY'",
      "action": "override",
      "value": 0,
      "priority": 200
    }
  ],
  "onEvaluationError": "fallback_to_base",
  "allowRuleComposition": true
}
```

Đây là ví dụ về **cấu hình có biểu thức**, không phải cấu hình nên chạy trực tiếp. Một engine thực thi chuỗi `when` cần parser, kiểm tra kiểu, giới hạn phép toán, bảo mật, kiểm soát lỗi và quy trình quản lý phiên bản. Nếu cho phép đánh giá biểu thức từ nguồn không tin cậy, còn xuất hiện vấn đề nghiêm trọng về **thực thi mã ngoài ý muốn**. Không dùng `eval` hay tương đương để “triển khai nhanh” engine tổng quát.

### Hỏi sáu câu trước khi thêm cấu hình

1. **Ai sẽ sửa?** Developer qua code review hay người vận hành qua giao diện riêng?
2. **Tần suất và tốc độ?** Cần cập nhật hàng ngày mà không deploy, hay một năm chỉ thay một quy tắc?
3. **Độ biến thiên?** Thay một con số, thay bảng dữ liệu, hay thay cả logic/phép toán?
4. **Tính hợp lệ?** Cấu hình sai có thể làm thu sai tiền, mất dữ liệu hoặc lộ thông tin không?
5. **Khả năng truy vết?** Có biết phiên bản nào được dùng cho một giao dịch lịch sử không?
6. **Khả năng kiểm thử?** Có thể validate trước khi bật, kiểm tra xung đột, rollback và quan sát đúng phiên bản không?

Nếu điều cần thay đổi chỉ là **tỷ lệ 10%**, có thể một hằng số có tên và kiểm thử sẽ đủ. Nếu người vận hành cần quản lý hàng trăm chiến dịch có ngày hiệu lực, nhóm khách hàng và quy tắc được kiểm soát, **cấu hình có schema, validation và version** có thể là kiến trúc phù hợp.

### Dấu hiệu config đang trở thành ngôn ngữ lập trình

| Dấu hiệu | Hệ quả |
| --- | --- |
| Chuỗi `when` và `expression` chứa cú pháp điều kiện lồng nhau | Phải xây parser, type checking và báo lỗi |
| Rule có thứ tự ưu tiên và cơ chế combine tùy ý | Dễ tạo xung đột hoặc kết quả phụ thuộc thứ tự |
| Có nhiều chế độ fallback không được định nghĩa nghiệp vụ | Lỗi cấu hình có thể âm thầm tạo kết quả sai |
| Runtime cho phép đổi rule không ghi version | Khó tái hiện giao dịch và debug lỗi |
| Test chỉ kiểm JSON hợp lệ về cú pháp | Không xác nhận hành vi kinh doanh của các tổ hợp |
| Config dùng generic `Record<string, unknown>` | Hợp đồng dữ liệu mờ, lỗi dời từ compile time sang runtime |

Cơ chế cấu hình có giá trị khi nó **giải quyết nhu cầu vận hành đã được xác nhận và được kiểm soát tốt**, không phải vì mã “trông linh hoạt”.

## 8. Đọc bằng chứng: abstraction nào thật sự được dùng?

Để tránh suy diễn “đoạn này có vẻ không cần”, hãy lập **bản đồ yêu cầu – cơ chế**.

| Cơ chế | Caller/nhu cầu thực đã biết | Bằng chứng cần tìm | Kết luận hiện tại |
| --- | --- | --- | --- |
| `PricingRule` interface | Một implementation PREMIUM | Tìm các implementation và consumer; contract module | **Cần xác minh** |
| `RuleProvider` bất đồng bộ | Nạp policy từ repository? | Cấu hình deployment, I/O thực, test tải lỗi | **Cần xác minh** |
| `allowMultipleRules` | Không thấy caller bật | Call sites, config tenant, lịch sử quyết định | **Nghi dư**, chưa xóa |
| `useAlternativeRounding` | Chưa có quy tắc rounding thứ hai | Hợp đồng tiền, các giao dịch đã chốt | **Nghi dư**, rủi ro nếu sai |
| `fallbackPolicyId` | Rollback đang được hỗ trợ? | Runbook/owner, lỗi xảy ra khi fallback | **Không đoán** |
| `overrideFinalFeeVnd` | Người vận hành cần sửa giá bằng tay? | Phân quyền, audit, use case và test | **Cần xác minh** |
| `RuleContext` generic | Chứa dữ liệu lớp và học viên | Các field thực sự đọc; giới hạn dữ liệu | **Ứng viên thu hẹp** |

Trong dự án thật, trạng thái “nghi dư” phải được ghi lại cùng **phạm vi đã kiểm tra**. Một flag không bật trong repository có thể vẫn được truyền từ feature flag service hoặc tenant ngoài repo; một port không có implementation thứ hai vẫn có thể cần cho test hoặc hợp đồng phân tầng.

### Cách thu thập bằng chứng

- **Find References / call graph:** tìm đối tượng thực sự gọi, tầng chỉ chuyển tiếp, những nhánh chưa có caller tĩnh.
- **Lịch sử commit và ticket:** cơ chế từng giải quyết vấn đề thật, hay được thêm chỉ vì “sau này có thể cần”?
- **Tài liệu nghiệp vụ/ADR:** điểm mở rộng có phục vụ biến thể đã cam kết không?
- **Test và fixtures:** có test cho các biến thể, lỗi cấu hình, version và quyền truy cập không?
- **Runtime/config:** có tenant, môi trường, job, plugin hoặc rollout đang dùng những option ít thấy không?
- **Mẫu thay đổi gần đây:** thêm một chính sách mới đòi hỏi sửa ở bao nhiêu nơi, qua bao nhiêu tầng?
- **Chỉ số vận hành:** thời gian điều tra lỗi, số lần rollback, lỗi cấu hình hoặc tần suất dùng fallback.

**Không thấy nhu cầu trong một nguồn không chứng minh không có nhu cầu.** Mục tiêu là xác định bằng chứng đủ cho một quyết định cụ thể, không phải chứng minh một tiêu chuẩn “mọi abstraction phải có hai implementation”.

## 9. Đánh giá chi phí tổng quát hóa bằng một thay đổi cụ thể

Giả sử sản phẩm yêu cầu đổi mức giảm PREMIUM **10% → 15%**. Hãy ghi ra tác động thực tế của cả hai phương án.

| Câu hỏi | Thiết kế có hàm nghiệp vụ rõ | Thiết kế engine nhiều tầng |
| --- | --- | --- |
| Nơi thay đổi | Nhánh PREMIUM hoặc hằng số có tên | Config/rule, registry, có thể thêm metadata |
| Cách xác minh kết quả | Unit test input → output | Test rule, engine, precedence, config và contract |
| Lỗi mới có thể xuất hiện | Sai công thức, nhầm ngưỡng, rounding | Thêm lỗi load, parse, fallback, ordering và version |
| Người đọc cần mở | Hàm tính phí và test | Nhiều file/tầng tùy implementation |
| Khả năng thêm biến thể sau này | Cần refactor khi nhu cầu rõ | Có thể thêm qua cơ chế có sẵn **nếu contract phù hợp** |
| Chi phí sửa theo thời gian | Có thể tăng khi biến thể phát triển | Có chi phí duy trì cơ chế ngay từ đầu |

Bảng **không** khẳng định phương án hàm luôn tốt hơn. Nếu nhóm vận hành thay policy mỗi ngày, cùng nhiều chương trình được duyệt độc lập và có yêu cầu rollback theo version, chi phí engine có thể được bù đắp. Phải kiểm bằng **mẫu thay đổi thật**, không chỉ cảm giác “linh hoạt hơn”.

### Các chỉ số hỗ trợ chẩn đoán

- **Change amplification:** một yêu cầu nhỏ phải sửa bao nhiêu file, module, cấu hình hoặc schema?
- **Indirection depth:** phải đi qua bao nhiêu tầng mới tới quyết định nghiệp vụ?
- **Abstraction usage:** bao nhiêu implementation/caller/biến thể thực sự được sử dụng và hỗ trợ?
- **Option fan-out:** một flag hoặc field phải được truyền qua bao nhiêu lớp dù phần lớn không dùng?
- **Valid configuration space:** bao nhiêu tổ hợp có ý nghĩa, bao nhiêu tổ hợp bị cấm, có thể kiểm tra tự động không?
- **Test setup cost:** cần khởi tạo bao nhiêu thành phần để kiểm một phép tính thuần túy?
- **Maintenance history:** quy tắc có thường đổi? Những thay đổi trước gây lỗi do thiếu abstraction hay do cơ chế tổng quát?

Không có ngưỡng phổ quát kiểu “hơn 3 tầng là sai” hoặc “interface có 1 implementation phải xóa”. Mỗi chỉ số chỉ **gợi ý nơi đọc kỹ hơn**.

## 10. Giữ abstraction có ích: khi nào tổng quát hóa là chính đáng?

Một số bối cảnh có thể cần chủ động thiết kế điểm mở rộng **trước** khi có đủ mọi implementation trong mã hiện tại.

### Ranh giới với hạ tầng

`PaymentPort` có thể chỉ có một adapter đang chạy, nhưng giúp domain service không phụ thuộc trực tiếp kiểu request/error của vendor. Test có thể sử dụng fake cùng hợp đồng; việc thay vendor được chuẩn bị trên một **rủi ro tích hợp có thật**.

### Public contract của nền tảng

Một hệ thống cung cấp SDK, plugin API hoặc extension point cho nhiều nhóm có thể phải thiết kế interface ổn định trước khi các plugin được viết. Lý do ở đây là **hợp đồng và quyền sở hữu giữa các bên**, không phải suy đoán tùy ý.

### Nhiều biến thể đã được cam kết

Nếu roadmap đã chốt triển khai ba chính sách giá khác nhau trong cùng đợt phát hành, một abstraction theo `PricingPolicy` có thể hợp lý ngay khi mới triển khai biến thể thứ nhất. Hãy ghi rõ **những biến thể cụ thể** và **hợp đồng chung** cần bảo vệ.

### Vận hành đa thị trường, nhiều tenant hoặc version

Một cơ chế chọn policy theo thị trường, ngày hiệu lực hoặc hợp đồng đã ký có thể là bắt buộc. Tuy nhiên, phải test **tính thay thế, mốc hiệu lực, dữ liệu lịch sử và fallback** thay vì cho rằng engine tổng quát tự giải quyết.

### An toàn và pháp lý

Trong các hệ thống yêu cầu audit, phân quyền và tái hiện kết quả, cấu hình có version cùng schema và kiểm soát phê duyệt có thể đáng giá dù chỉ có vài policy. Đây là **yêu cầu chất lượng có thể xác minh**, không phải quyền miễn trừ cho cấu hình không giới hạn.

**Mục tiêu không phải loại bỏ trừu tượng, mà giữ những trừu tượng có lý do rõ, hợp đồng chặt và chi phí tương xứng.**

## 11. Chọn kỹ thuật đơn giản hóa theo nguyên nhân

| Dấu hiệu đã xác nhận | Cách xử lý có thể phù hợp | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Interface chỉ chuyển tiếp và không có ranh giới độc lập | **Inline Class/Method**, xóa wrapper khi cần | Caller, public API, DI metadata, test |
| Factory chỉ tạo một lớp cố định, không có lựa chọn runtime | **Inline Factory** hoặc khởi tạo trực tiếp | Lifecycle, scope, cấu hình và inject dependency |
| Generic parameter không có caller hợp lệ | **Remove Parameter** / thu hẹp type | Caller động, serializer, compatibility |
| Nhiều boolean có tổ hợp vô nghĩa | **Replace Flag Argument**, tách operation hoặc dùng discriminated union | Giữ rõ những trường hợp đang hỗ trợ |
| “God Context” chảy qua nhiều tầng | **Introduce Purpose-Specific Input / Parameter Object** | Quyền sở hữu, mutation, dữ liệu bị lộ |
| Rule engine chỉ biểu diễn vài chính sách ổn định | **Replace Framework with Explicit Logic** | Version, precedence, fallback, dữ liệu lịch sử |
| Feature flag đã hết vòng đời | **Remove Flag and Dead Branch** | Tenant, rollout, rollback, config ngoài repo |
| Hai policy cùng contract, biến thể tăng thật | **Giữ Strategy/Policy Abstraction** | Contract test, tương thích và nghĩa vụ từng policy |
| Cấu hình cần thay ngoài deploy | **Giữ cấu hình có schema/version** | Validation, quyền, audit, rollback và quan sát |

Những kỹ thuật như `Collapse Hierarchy`, `Inline Function`, `Remove Middle Man` hoặc `Replace Inheritance with Delegation` có thể hữu ích tùy cấu trúc. Tên kỹ thuật không quan trọng bằng việc chứng minh **bớt gánh nặng mà không mất cam kết hành vi**.

## 12. Rủi ro khi gỡ abstraction hoặc cấu hình

Một lỗi thường gặp là phát hiện thiết kế “quá linh hoạt”, rồi xóa hàng loạt lớp và option mà chưa xác minh ai đang phụ thuộc.

### Các rủi ro cần lập danh sách

| Rủi ro | Ví dụ | Phép kiểm chứng |
| --- | --- | --- |
| **Thay đổi hợp đồng** | Xóa overload hoặc tham số default mà client ngoài repo còn dùng | Contract/API test, xác minh consumer và deprecation |
| **Thay đổi quy tắc nghiệp vụ** | Bỏ override vốn hỗ trợ một nhóm khách hàng đặc biệt | Đối chiếu use case, dữ liệu sản xuất được phép và owner |
| **Làm sai dữ liệu lịch sử** | Tính lại đơn cũ bằng chính sách mới | Test version và snapshot đã chốt |
| **Thay đổi thứ tự side effect** | Inline wrapper làm di chuyển transaction hoặc logging | Integration/failure-path test |
| **Mất ranh giới phụ thuộc** | Bỏ port khiến domain import SDK cụ thể | Review dependency direction và test adapter |
| **Mất khả năng rollback** | Xóa flag trước khi rollout toàn bộ | Xác nhận trạng thái rollout, tenant và runbook |
| **Biến cấu hình thành hardcode khó kiểm soát** | Chính sách cần người vận hành cập nhật mà giờ phải deploy | Xác minh quyền vận hành, quy trình thay đổi và SLA |
| **Thay đổi cách báo lỗi** | Gỡ factory hoặc loader làm lỗi không còn được chuẩn hóa | Contract test cho lỗi và fallback |

**Đơn giản hóa cấu trúc có thể là thay đổi hành vi.** Chỉ xóa một abstraction khi đã xác minh các trách nhiệm của nó — kể cả những trách nhiệm không hiển thị trên đường thành công.

### Cấu hình không còn dùng cũng phải xác minh

Một option mặc định `false` không tự trở thành dead code nếu một tenant vẫn bật ở môi trường khác. Cần phân biệt:

- **Không được cấu hình ở môi trường đang kiểm tra.**
- **Không được sử dụng trong tất cả cấu hình đang được hỗ trợ.**
- **Không còn yêu cầu sản phẩm, vận hành hoặc rollback nào dựa vào option.**

Chỉ sau khi có bằng chứng phù hợp mới đánh dấu đủ điều kiện gỡ.

## 13. Test để quyết định có giữ hay gỡ cơ chế tổng quát

Test vừa giúp bảo vệ refactoring vừa giúp **làm lộ những trường hợp sử dụng thật**.

### 13.1. Bảng ca cho chính sách đơn giản

Với `calculateEnrollmentFeeVnd` trong ví dụ:

| `courseType` | `membershipTier` | `baseFeeVnd` | Kết quả |
| --- | --- | ---: | ---: |
| REGULAR | STANDARD | 100.000 | 100.000 |
| REGULAR | PREMIUM | 100.000 | 90.000 |
| COMMUNITY | STANDARD | 100.000 | 0 |
| COMMUNITY | PREMIUM | 100.000 | 0 |
| REGULAR | PREMIUM | 0 | 0 |
| REGULAR | STANDARD | -1 | Lỗi `INVALID_BASE_FEE` nếu validation thuộc hợp đồng |

Các trường hợp COMMUNITY giúp bảo vệ **thứ tự ưu tiên** của quy tắc miễn phí và giảm giá. Cần chú ý việc thêm validation trong mã mới có thể là **thay đổi hành vi so với engine cũ**; nếu đang refactor giữ nguyên hành vi, phải khóa hành vi hiện tại và tách riêng quyết định sửa validation.

### 13.2. Unit test đơn giản

```ts
// Mã minh họa theo phong cách Jest/Vitest.
expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  membershipTier: "STANDARD",
  courseType: "REGULAR"
})).toBe(100_000);

expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  membershipTier: "PREMIUM",
  courseType: "REGULAR"
})).toBe(90_000);

expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  membershipTier: "PREMIUM",
  courseType: "COMMUNITY"
})).toBe(0);
```

### 13.3. Characterization trước khi loại engine

Nếu engine hiện tại được gọi trong production, trước khi thay nó bằng hàm thuần túy cần kiểm tra một tập input **đại diện các trường hợp đang được hỗ trợ**, rồi so kết quả theo hợp đồng. Không lấy việc “cả hai code đều compile” làm bằng chứng tương đương.

```ts
// Pseudocode: chỉ chạy với cấu hình đã xác minh là đang hỗ trợ.
// legacyEngine cần fake/môi trường test, không gọi hệ thống thu tiền thật.
for (const input of supportedPricingCases) {
  const oldFee = await legacyEngine.calculateForTest(input);
  const newFee = calculateEnrollmentFeeVnd(input);

  expect(newFee).toEqual(oldFee);
}
```

Nếu phát hiện kết quả khác nhau, phân loại: đó là **bug hiện tại**, **trường hợp cũ còn hợp đồng**, hay **mong muốn thay đổi nghiệp vụ mới**? Không tự “chấp nhận” khác biệt chỉ để xóa engine.

### 13.4. Khi cơ chế tổng quát là yêu cầu có thật

Nếu vẫn phải giữ policy engine, test cần bao gồm:

- Schema config hợp lệ, field bắt buộc, kiểu dữ liệu và giá trị biên.
- Precedence khi hai rule có thể cùng khớp.
- Đường lỗi khi không tìm thấy policy, nạp config lỗi hoặc thiếu quyền.
- Tính tương đương theo contract giữa các implementation hợp lệ.
- Policy version được ghi nhận và áp dụng đúng thời điểm cho dữ liệu lịch sử.
- Quyền thao tác cấu hình, audit và rollback theo quy trình thực tế.

Không nên ép một rule engine phức tạp vào một ứng dụng chỉ vì muốn “cho đủ test”; **tập test cần phản ánh chính các nhu cầu đã được xác nhận**.

## 14. Dùng bằng chứng thay vì phán quyết bằng số dòng

Một số câu nhận xét nghe hợp lý nhưng chưa đủ:

> “Nhiều file quá nên chắc chắn overengineering.”

> “Interface này chỉ có một implementation, xóa được.”

> “Feature flag đang false nên nhánh cũ chết rồi.”

> “Mọi thứ nằm trong JSON thì sẽ dễ mở rộng hơn.”

Để biến chúng thành nhận xét có thể kiểm chứng, hãy ghi:

```text
Quan sát: một policy giảm giá hiện đi qua PricingFacade -> RuleFactory
          -> RuleRegistry -> RuleProvider -> ConcreteRule.
Yêu cầu đang được hỗ trợ: phí COMMUNITY = 0; PREMIUM giảm 10%.
Bằng chứng: call sites, implementation, config, lịch sử thay đổi, contract.
Giả thuyết: Registry và fallback không phục vụ biến thể thực tế hiện tại.
Điều chưa biết: tenant/config ngoài repo, quy trình rollback, dữ liệu lịch sử.
Rủi ro khi xóa: đổi lỗi, thay rule, phá client, mất khả năng rollback.
Phương án: thu hẹp input / bỏ một tầng hoặc giữ nếu có căn cứ.
Kiểm chứng: test kết quả, contract, integration, trạng thái config.
```

**Một bản ghi tốt nói rõ phạm vi đã xác minh.** Nếu có consumer hoặc môi trường chưa thể kiểm tra, ghi “chưa đủ bằng chứng để gỡ” thay vì kết luận chắc chắn.

## 15. Quy trình chẩn đoán khi review Premature Generalization

```mermaid
flowchart TD
    A["Quan sát interface, parameter, config và tầng trung gian"] --> B["Nêu thay đổi hoặc nỗi đau cụ thể"]
    B --> C["Truy vết caller, contract, variant, version, runtime"]
    C --> D{"Có nhu cầu thực cho từng điểm mở rộng?"}
    D -- "Chưa rõ" --> E["Ghi điều chưa biết, xác minh với owner/test/config"]
    E --> C
    D -- "Có" --> F["Giữ abstraction; làm rõ hợp đồng và test"]
    D -- "Không, có căn cứ" --> G["Chọn điểm đơn giản hóa nhỏ nhất"]
    G --> H["Khóa hành vi và contract bằng test"]
    H --> I["Inline/remove/thu hẹp theo từng bước"]
    I --> J["Đánh giá thay đổi, phụ thuộc và chi phí bảo trì"]
```

Một checklist thực hành:

1. **Đặt bài toán thực tế:** thay một mức giảm học phí, thêm loại khóa học, đổi vendor hay sửa lỗi nạp cấu hình?
2. **Vẽ đường đi từ entry point đến quyết định.** Đánh dấu tầng nào chỉ chuyển tiếp, tầng nào chứa quy tắc, tầng nào bảo vệ I/O hoặc contract.
3. **Đếm biến thể thật, không đếm biến thể có thể tưởng tượng.** Kiểm tra cả tenant, môi trường, plugin và consumer ngoài repo khi liên quan.
4. **Liệt kê option và tổ hợp hợp lệ.** Từng flag có owner, nguồn dữ liệu, quy tắc ưu tiên và test không?
5. **Kiểm tra lịch sử thay đổi.** Những lần thêm rule trước cần abstraction hay chính abstraction đã tạo độ phức tạp?
6. **Đánh giá nỗi đau bảo trì:** số file sửa, thời gian hiểu luồng, test setup, lỗi cấu hình và khả năng tái hiện.
7. **Chọn bước nhỏ nhất:** thu hẹp input, bỏ wrapper không có giá trị, đơn giản hóa branch hoặc giữ ranh giới khi cần.
8. **Khóa hợp đồng:** test kết quả, mã lỗi, side effect, phiên bản dữ liệu và API liên quan.
9. **Thay đổi và đối chiếu:** chạy test phù hợp, review diff, xác nhận không mất khả năng rollback hoặc tích hợp.
10. **Ghi quyết định:** cơ chế nào giữ vì có nhu cầu, cơ chế nào bỏ vì không còn lý do, điều gì chưa được xác minh.

### Mẫu đánh giá từng abstraction

| Trường thông tin | Câu hỏi |
| --- | --- |
| Tên | `PricingRuleRegistry`, `fallbackPolicyId`, ... |
| Mục đích | Hợp đồng, cách ly I/O, biến thể hay chỉ chuyển tiếp? |
| Nguồn yêu cầu | Ticket, use case, ADR, hợp đồng, vận hành? |
| Người dùng thực | Caller, implementation, tenant, plugin, config? |
| Biến thể được hỗ trợ | Có bao nhiêu, khác nhau về hành vi gì? |
| Chi phí | Số tầng, lỗi runtime, test, config, version? |
| Rủi ro khi bỏ | API, side effect, rollback, dữ liệu lịch sử? |
| Hướng xử lý | Giữ, thu hẹp, chuyển đổi từng bước, trì hoãn? |

## 16. Bài tập tình huống: bộ máy ưu đãi khóa học

Một dự án có yêu cầu sản phẩm **đã xác nhận**:

- Chỉ có hai loại khóa học: `REGULAR` và `COMMUNITY`.
- `COMMUNITY` miễn phí.
- `REGULAR` giảm **10%** cho học viên `PREMIUM`.
- Chưa có chương trình giảm giá chồng nhau.
- Dữ liệu hóa đơn đã phát hành không được tự tính lại.

Đội phát triển tạo API như sau:

```ts
type DiscountConfig = Readonly<{
  courseType: "REGULAR" | "COMMUNITY";
  membershipTier: "STANDARD" | "PREMIUM";
  baseFeeVnd: number;
  allowStacking?: boolean;
  preferredPolicyId?: string;
  secondaryPolicyId?: string;
  enableExpressionEngine?: boolean;
  customRate?: number;
  useAlternateRounding?: boolean;
}>;

interface DiscountPlugin {
  key: string;
  apply(context: DiscountConfig): number;
}

interface DiscountPluginFactory {
  create(name: string): DiscountPlugin;
}

function priceCourse(
  config: DiscountConfig,
  factory: DiscountPluginFactory
): number {
  const plugin = factory.create(config.preferredPolicyId ?? "default");
  return plugin.apply(config);
}
```

Hãy giải quyết các câu hỏi sau:

1. **Tìm dấu hiệu:** option nào chưa có trường hợp sử dụng đã xác nhận? Tầng interface/factory nào cần xác minh chứ chưa thể kết luận dư?
2. **Đếm trạng thái:** với `allowStacking`, `enableExpressionEngine`, `useAlternateRounding`, có bao nhiêu tổ hợp boolean lý thuyết nếu cả ba đều có hai giá trị? Vì sao không mặc định mọi tổ hợp đều hợp lệ?
3. **Xác định hợp đồng nhỏ nhất:** những giá trị nào thực sự cần cho quy tắc hiện tại?
4. **Viết một phương án thuần túy:** trả đúng số tiền cho ba trường hợp cơ bản; giữ COMMUNITY miễn phí ưu tiên.
5. **Giải thích tình huống nên giữ plugin:** ví dụ nhiều đội độc lập triển khai chính sách, plugin được nạp từ ngoài và có contract ổn định.
6. **Nêu ba rủi ro khi gỡ factory:** có thể phá API, cấu hình runtime, version hay rollback nào?
7. **Thiết kế test:** bao gồm COMMUNITY + PREMIUM, STANDARD + REGULAR, PREMIUM + REGULAR, đầu vào biên và hóa đơn lịch sử.
8. **Lập bản ghi kết luận:** chọn một thành phần để giữ, một thành phần có thể bỏ sau xác minh và một điều chưa biết cần điều tra.

### Gợi ý đối chiếu

- Các field `allowStacking`, `secondaryPolicyId`, `enableExpressionEngine`, `customRate` và `useAlternateRounding` là **ứng viên tổng quát hóa sớm**, nếu không có caller và hợp đồng cho chúng. Cần kiểm tra nguồn cấu hình bên ngoài trước khi bỏ.
- Ba boolean có **2³ = 8 tổ hợp lý thuyết**. Sản phẩm chỉ xác nhận một tập hành vi nhỏ; không được coi 8 tổ hợp là 8 yêu cầu hợp lệ.
- Bộ tính đơn giản cần `baseFeeVnd`, `courseType` và `membershipTier`; không cần một `DiscountConfig` nhiều tùy chọn.
- Nếu class hoặc interface `DiscountPlugin` là **public extension contract** cho bên ngoài, giữ nó có thể đúng dù đang có một implementation nội bộ.
- Nếu việc gỡ làm hóa đơn lịch sử được **tính lại theo mức hiện tại**, đó là lỗi hợp đồng quan trọng, dù unit test phần giá mới vẫn xanh.
- Một phương án có thể là dùng hàm `calculateEnrollmentFeeVnd` ở phần trước, chỉ sau khi đã xác minh các biến thể option hiện tại không còn được sử dụng hoặc không thuộc phạm vi hỗ trợ.
- Test nên bảo vệ logic COMMUNITY miễn phí, rounding, biên số tiền và version/snapshot của các giao dịch cũ.
- **Không chấm điểm kiến trúc bằng số interface bị xóa**; hãy giải thích tại sao những tầng còn lại phục vụ đúng trách nhiệm.

## 17. Ghi nhớ

**Premature Generalization là khoảng cách giữa khả năng mà thiết kế chuẩn bị và khả năng mà sản phẩm thật sự cần.** Khoảng cách ấy thường bộc lộ qua tầng trừu tượng trung gian khó truy vết, tham số tạo tổ hợp không có nghĩa, hoặc engine cấu hình mạnh hơn yêu cầu nghiệp vụ.

Khi đánh giá một abstraction, hãy đặt ba câu hỏi:

1. **Nhu cầu, biến thể hoặc rủi ro thực tế nào biện minh cho nó?**
2. **Chi phí thay đổi, kiểm thử và vận hành nào xuất hiện vì cơ chế đó?**
3. **Giữ, thu hẹp hay gỡ nó có bảo toàn hợp đồng và làm thay đổi kế tiếp dễ hiểu hơn không?**

Một thiết kế dễ bảo trì không phải là thiết kế **không có abstraction**, cũng không phải thiết kế có thể tùy biến mọi thứ. Nó là thiết kế **đủ trừu tượng để giải quyết nhu cầu đã được hiểu, đủ rõ để kiểm chứng và đủ linh hoạt để thay đổi khi có bằng chứng mới**.
