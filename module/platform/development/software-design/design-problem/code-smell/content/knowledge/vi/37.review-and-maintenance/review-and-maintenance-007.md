# Đưa kiểm thử và kiểm tra tự động phù hợp vào quy trình phát triển

Một nhóm đang xử lý code smell trong module đặt hàng. Trước đây, logic tính giảm giá nằm trong một method dài, rule miễn phí vận chuyển bị sao chép ở ba caller, và controller tự kiểm tra trạng thái đơn. Nhóm refactor bằng cách tách DiscountPolicy, ShippingPolicy và domain behavior. Unit tests của các function mới đều xanh, nhưng một luồng checkout cũ vẫn dùng rule vận chuyển cũ; một migration khác làm integration test thất bại sau merge. Refactor nhìn có vẻ đúng ở cấp class nhưng chưa được bảo vệ trên toàn bộ luồng thực tế.

Đây là lý do kiểm thử và kiểm tra tự động cần được đặt đúng chỗ trong quy trình phát triển. **Không có một loại test hay một quality gate duy nhất bảo vệ mọi rủi ro.** Unit test có thể xác nhận policy, contract test có thể bảo vệ cách caller sử dụng policy, integration test kiểm tra repository/adapter, còn static analysis và type checking phát hiện một số lỗi cấu trúc trước khi chạy ứng dụng. CI kết hợp các kiểm tra này để tạo phản hồi lặp lại, có thể tin cậy.

Bài **“Đưa kiểm thử và kiểm tra tự động phù hợp vào quy trình phát triển”** thuộc chương **Rà soát và duy trì** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; sau đó kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp.

**Sau bài học**, người học có thể chọn loại kiểm thử theo rủi ro và boundary; đưa kiểm tra nhanh vào vòng lặp local; thiết kế CI theo các tầng phản hồi; dùng characterization, unit, integration, contract và end-to-end tests để bảo vệ refactoring; chọn static analysis, type checking, security và dependency checks phù hợp; và duy trì quality gates có kết quả rõ ràng, ổn định, có owner.

## 1. Mục tiêu của kiểm thử tự động trong quy trình phát triển

Kiểm thử tự động không chỉ để đạt một con số coverage. Nó giúp nhóm trả lời các câu hỏi:

- Thay đổi có giữ hành vi đang được sử dụng không?
- Rule mới có được áp dụng nhất quán ở mọi caller?
- Invariant có còn được bảo vệ khi state thay đổi?
- Adapter có thực hiện đúng contract với hệ thống bên ngoài?
- Một thay đổi ở module này có làm hỏng workflow khác?
- Code có vi phạm quy ước, type contract hoặc dependency policy của dự án?
- Dependency mới có mang theo lỗ hổng hoặc license không phù hợp?
- Bản build được kiểm tra có đúng là bản sẽ được phát hành không?

Một quy trình tốt tạo phản hồi **đủ sớm để sửa rẻ**, nhưng cũng **đủ sâu để kiểm tra rủi ro xuyên boundary**. Không phải mọi kiểm tra đều cần chạy sau mỗi lần lưu file; cũng không nên đợi đến production mới kiểm tra một contract quan trọng.

### Phân biệt các loại kiểm tra

| Loại | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Test | Xác nhận hành vi quan sát được. | Discount cap, order state transition. |
| Static analysis | Phát hiện vấn đề bằng cách phân tích source mà không chạy chương trình. | Complexity, unused code, unsafe patterns. |
| Formatting/lint | Giữ quy ước và phát hiện một số lỗi thường gặp. | Format, import order, suspicious expressions. |
| Type checking | Kiểm tra tính nhất quán của kiểu dữ liệu và API. | Result union, nullability, interface contract. |
| Build check | Xác nhận ứng dụng/package có thể được biên dịch hoặc đóng gói. | Compile, bundle, generated client. |
| Security/dependency check | Tìm lỗ hổng hoặc dependency rủi ro. | Vulnerability scan, secret scan, license policy. |
| Runtime/observability check | Theo dõi hành vi khi chạy. | Error rate, latency, health checks. |

Các kiểm tra này bổ trợ nhau. Lint xanh không chứng minh behavior đúng; unit test xanh không chứng minh migration an toàn; build thành công không chứng minh deployment có thể rollback.

## 2. Chọn test theo rủi ro và boundary

Hãy bắt đầu từ câu hỏi: **điều gì có thể hỏng nếu thay đổi này sai?** Sau đó chọn test ở boundary gần nhất có thể chứng minh điều đó.

| Rủi ro | Kiểm tra phù hợp |
| --- | --- |
| Công thức giảm giá hoặc phí giao hàng sai | Unit tests cho policy, boundary values và rounding. |
| Caller bỏ qua policy mới | Contract/integration tests cho các consumer quan trọng. |
| State transition không hợp lệ | Domain tests và invariant tests. |
| Repository lưu sai hoặc migration không tương thích | Database integration tests và migration tests. |
| Payment/email SDK thay đổi contract | Adapter contract tests hoặc sandbox integration tests. |
| Nhiều service phối hợp sai thứ tự | Application/use-case tests và một số end-to-end tests. |
| Dependency mới có lỗ hổng đã biết | Dependency scanning và policy gate. |
| Một API bị thay đổi không tương thích | API/schema compatibility checks. |
| Một method phức tạp có nhánh chưa được kiểm tra | Branch-focused unit tests, property tests nếu có invariant. |

Không chọn test theo thói quen như “mọi thay đổi đều phải thêm E2E”. Một test càng đi qua nhiều tầng thì càng có giá trị cho một số rủi ro, nhưng thường cũng chậm và khó chẩn đoán hơn. Hãy đặt test ở boundary phù hợp với điều cần bảo vệ.

## 3. Một mô hình nhiều tầng cho feedback

Một quy trình thực tế thường có các tầng:

1. **Trong lúc viết code:** formatter, lint nhanh, type check theo package, unit tests liên quan.
2. **Trước khi commit:** pre-commit checks nhỏ, deterministic và chạy nhanh.
3. **Khi mở pull request:** build, unit tests, static analysis, coverage diff hoặc policy checks.
4. **Trước merge:** integration/contract tests, migration checks và kiểm tra bảo mật theo rủi ro.
5. **Trước hoặc sau deploy:** smoke tests, health checks, canary/monitoring và rollback signals.

### Sơ đồ tổng quan

~~~mermaid
flowchart TD
    A["Viết code"] --> B["Local feedback: format, lint, type, unit"]
    B --> C{"Local checks đạt?"}
    C -- "Không" --> A
    C -- "Có" --> D["Commit / Pull request"]
    D --> E["CI: build, unit, static analysis"]
    E --> F{"CI nhanh đạt?"}
    F -- "Không" --> A
    F -- "Có" --> G["Integration, contract, migration checks"]
    G --> H{"Quality gates đạt?"}
    H -- "Không" --> A
    H -- "Có" --> I["Review và merge"]
    I --> J["Deploy / smoke / canary"]
    J --> K["Monitor lỗi và hành vi"]
    K --> L{"Có regression?"}
    L -- "Có" --> M["Rollback hoặc forward-fix"]
    L -- "Không" --> N["Theo dõi và bảo trì"]
~~~

Sơ đồ là mẫu tham khảo. Một dự án nhỏ có thể gộp các bước; hệ thống nhiều service hoặc dữ liệu nhạy cảm có thể cần thêm contract, migration, security và release gates.

## 4. Characterization tests: bảo vệ hành vi trước khi refactor

Khi code cũ phức tạp hoặc ít tài liệu, nhóm có thể chưa biết đầy đủ behavior hiện tại. Trước khi thay cấu trúc, hãy tạo **characterization tests** để ghi lại hành vi đang xảy ra ở các trường hợp quan trọng.

Ví dụ, một hàm giá có nhiều nhánh:

~~~ts
type CustomerTier = "standard" | "gold";
type DeliveryZone = "city" | "remote";

type OrderInput = Readonly<{
  tier: CustomerTier;
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

type ShippingInput = Readonly<{
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

function legacyShippingFee(input: OrderInput): number {
  if (input.subtotalVnd >= 600_000) return 0;
  return input.zone === "city" ? 25_000 : 45_000;
}
~~~

Test ghi nhận các kết quả hiện tại:

~~~ts
import { expect, it } from "vitest";

it("ghi nhận hành vi shipping hiện tại ở ngưỡng và dưới ngưỡng", () => {
  expect(legacyShippingFee({
    tier: "standard",
    zone: "city",
    subtotalVnd: 600_000,
  })).toBe(0);

  expect(legacyShippingFee({
    tier: "gold",
    zone: "remote",
    subtotalVnd: 599_999,
  })).toBe(45_000);
});
~~~

Characterization test không tự khẳng định behavior cũ là đúng. Nếu phát hiện behavior sai, hãy xác nhận acceptance criteria với owner và viết test cho behavior mong muốn. Đừng vô tình biến bug thành contract vĩnh viễn chỉ vì test cũ đang xanh.

## 5. Unit tests: kiểm tra policy và invariant nhỏ

Unit tests phù hợp với function/class có input-output hoặc state transition có thể cô lập.

Ví dụ policy giảm giá:

~~~ts
type DiscountInput = Readonly<{
  tier: CustomerTier;
  subtotalVnd: number;
}>;

type DiscountPolicy = Readonly<{
  minimumSubtotalVnd: number;
  goldRate: number;
  maximumDiscountVnd: number;
}>;

function calculateDiscount(
  input: DiscountInput,
  policy: DiscountPolicy
): number {
  if (input.subtotalVnd < policy.minimumSubtotalVnd) return 0;

  const rate = input.tier === "gold" ? policy.goldRate : 0;
  return Math.min(
    Math.floor(input.subtotalVnd * rate),
    policy.maximumDiscountVnd
  );
}
~~~

~~~ts
it("không áp dụng giảm giá dưới minimum", () => {
  expect(calculateDiscount(
    { tier: "gold", subtotalVnd: 99_999 },
    {
      minimumSubtotalVnd: 100_000,
      goldRate: 0.05,
      maximumDiscountVnd: 50_000,
    }
  )).toBe(0);
});

it("giới hạn discount theo cap", () => {
  expect(calculateDiscount(
    { tier: "gold", subtotalVnd: 2_000_000 },
    {
      minimumSubtotalVnd: 100_000,
      goldRate: 0.05,
      maximumDiscountVnd: 50_000,
    }
  )).toBe(50_000);
});
~~~

Unit test nên kiểm tra:
- Giá trị biên ngay dưới, đúng bằng và ngay trên ngưỡng.
- Giá trị rỗng, null hoặc không hợp lệ nếu contract cho phép chúng đi vào function.
- Rounding, overflow và đơn vị đo.
- Invariant của state transition.
- Các outcome nghiệp vụ có kiểu.

Không cần mock các helper thuần nội bộ chỉ để test từng dòng. Hãy test contract của policy ở mức đủ ý nghĩa.

## 6. Property-based tests: kiểm tra invariant trên nhiều dữ liệu

Khi có một invariant tổng quát, property-based testing có thể tạo nhiều input để tìm trường hợp biên mà ví dụ thủ công bỏ sót.

Ví dụ invariant: discount không âm, không vượt cap và không lớn hơn subtotal.

~~~ts
import fc from "fast-check";
import { expect, it } from "vitest";

it("discount luôn nằm trong khoảng hợp lệ", () => {
  fc.assert(
    fc.property(
      fc.integer({ min: 0, max: 10_000_000 }),
      fc.constantFrom<CustomerTier>("standard", "gold"),
      (subtotalVnd, tier) => {
        const discount = calculateDiscount(
          { tier, subtotalVnd },
          {
            minimumSubtotalVnd: 100_000,
            goldRate: 0.05,
            maximumDiscountVnd: 50_000,
          }
        );

        expect(discount).toBeGreaterThanOrEqual(0);
        expect(discount).toBeLessThanOrEqual(50_000);
        expect(discount).toBeLessThanOrEqual(subtotalVnd);
      }
    )
  );
});
~~~

Property tests không thay thế example tests. Chúng cần:
- Generator phù hợp domain.
- Invariant được viết rõ.
- Seed/reproduction data khi test fail.
- Giới hạn thời gian và số case hợp lý cho CI.
- Tránh property quá yếu luôn đúng nhưng không phát hiện bug.

Dùng property tests khi có quy luật tổng quát về range, ordering, idempotency, round-trip hoặc state machine. Không cần thêm thư viện mới chỉ để kiểm tra một phép tính đơn giản có vài trường hợp biên.

## 7. Integration tests: kiểm tra cách các thành phần phối hợp

Một unit test có thể xác nhận ShippingPolicy trả đúng phí, nhưng không chứng minh checkout service dùng policy đó. Integration tests kiểm tra nhiều thành phần làm việc cùng nhau qua boundary thực.

Ví dụ:
- Use case đọc order từ repository test database.
- Application gọi discount/shipping policy.
- Repository ghi breakdown.
- Transaction rollback khi một bước persistence thất bại.
- Adapter mapping lỗi database thành error contract phù hợp.

### Test database

Nên dùng database engine tương thích với production khi behavior phụ thuộc SQL dialect, isolation, constraint hoặc migration. In-memory substitute có thể không mô phỏng đúng:
- Unique constraints.
- Transaction isolation.
- Locking/concurrency.
- JSON/date/numeric semantics.
- Migration behavior.

Nếu dùng containerized database trong CI, cần quản lý startup, health check, seed data và cleanup ổn định.

### Không biến mọi unit test thành integration test

Nếu test một hàm tính discount phải khởi động DB, queue và payment sandbox, test scope có thể quá rộng. Tách policy unit tests khỏi integration tests của repository/use case.

## 8. Contract tests: bảo vệ cách consumer sử dụng API

Khi nhiều module gọi chung một policy hoặc service, contract tests xác nhận caller và provider hiểu cùng một hợp đồng.

Ví dụ contract của shipping quote:

~~~ts
type ShippingQuote = Readonly<{
  feeVnd: number;
  tariffVersion: string;
}>;

interface ShippingPolicyPort {
  quote(input: ShippingInput): ShippingQuote;
}
~~~

Contract cần nói rõ:
- Đơn vị tiền là VND.
- Threshold được tính trên subtotal trước hay sau discount.
- Vùng không được hỗ trợ xử lý thế nào.
- Tariff version được trả về để audit ra sao.
- Fee có thể bằng 0 trong trường hợp nào.

Một contract test có thể chạy trên implementation thật và các adapter/facade cần tuân thủ contract. Nếu dùng consumer-driven contracts giữa service độc lập, lưu contract và xác minh provider khi thay đổi API/schema.

Không tạo contract test cho mọi private helper. Hãy tập trung vào boundary được nhiều consumer sử dụng hoặc có rủi ro tương thích.

## 9. End-to-end tests: ít nhưng có mục tiêu

End-to-end tests kiểm tra một luồng từ đầu đến cuối qua nhiều thành phần. Chúng hữu ích cho các hành trình quan trọng:
- Checkout tạo order và payment attempt.
- Hủy đơn đã thanh toán theo workflow.
- Phát event và cập nhật projection.
- Quyền truy cập của actor ở API boundary.

E2E tests thường:
- Chạy chậm hơn.
- Phụ thuộc môi trường và dữ liệu.
- Khó chẩn đoán nguyên nhân hơn unit tests.
- Dễ flaky nếu phụ thuộc timing hoặc dịch vụ ngoài.

Vì vậy, chọn số lượng nhỏ theo business-critical flows. Không dùng E2E thay cho unit/contract tests của policy; khi E2E fail, nhóm cần biết tầng nào sai.

### Một cách chọn scope

| Câu hỏi | Nếu câu trả lời là có |
| --- | --- |
| Đây có phải hành trình người dùng quan trọng? | Cân nhắc E2E. |
| Rủi ro nằm ở contract giữa hai module? | Integration/contract test thường phù hợp hơn. |
| Đây là công thức thuần có boundary values? | Unit/property test. |
| Đây là migration hoặc persistence behavior? | Database integration/migration test. |
| Đây là tương thích API/event giữa service? | Contract/schema compatibility test. |

## 10. Static analysis, lint và type checking

Các kiểm tra source có thể phát hiện một số vấn đề trước khi chạy test.

### Formatting

Giữ format nhất quán để reviewer tập trung vào behavior và cấu trúc. Formatter nên chạy tự động ở local hoặc CI; tránh review thủ công về khoảng trắng.

### Lint

Lint có thể phát hiện:
- Unused variables/imports.
- Suspicious equality hoặc condition.
- Promise không được await trong một số rule.
- Complexity vượt ngưỡng cấu hình.
- Code path không thể tới hoặc pattern rủi ro.
- Một số cách dùng API không an toàn.

Lint rule cần có owner và rationale. Nếu bật quá nhiều rule gây noise hoặc false positive, developer sẽ bỏ qua cảnh báo.

### Type checking

Type system giúp phát hiện:
- Nullable value không được xử lý.
- API result thiếu branch.
- Sai kiểu input/output.
- Contract không tương thích sau refactor.
- Một số trạng thái không hợp lệ được biểu diễn quá dễ.

Discriminated unions có thể giúp compiler buộc caller xử lý đầy đủ outcome:

~~~ts
type OrderStatus = "pending" | "confirmed" | "cancelled" | "shipped";

type CancelResult =
  | { kind: "cancelled"; orderId: string }
  | { kind: "not_found" }
  | { kind: "not_allowed" }
  | { kind: "invalid_state"; currentStatus: OrderStatus };

function describeCancellation(result: CancelResult): string {
  switch (result.kind) {
    case "cancelled":
      return "Order " + result.orderId + " cancelled";
    case "not_found":
      return "Order not found";
    case "not_allowed":
      return "Not allowed";
    case "invalid_state":
      return "Cannot cancel from " + result.currentStatus;
  }
}
~~~

Nếu thêm một result variant mà compiler báo switch chưa đầy đủ, đây là phản hồi hữu ích. Tuy nhiên type checking không chứng minh business rule đúng; nó chỉ kiểm tra tính nhất quán theo type model đã viết.

## 11. Security và dependency checks trong pipeline

Code smell không chỉ gây khó bảo trì; một abstraction hoặc dependency mới cũng có thể tạo rủi ro bảo mật.

Tùy hệ thống, cân nhắc:
- Secret scanning để phát hiện token/key vô tình commit.
- Dependency vulnerability scanning.
- License policy check cho package mới.
- Static application security testing (SAST).
- Container/image scanning.
- Infrastructure-as-code scanning.
- Dynamic security testing ở môi trường phù hợp.

### Đặt gate theo mức rủi ro

Không phải mọi cảnh báo đều nên chặn merge. Một policy cần:
- Mức severity rõ.
- Phạm vi áp dụng.
- Quy trình exception có người phê duyệt.
- Thời hạn xử lý finding được chấp nhận tạm thời.
- Cơ chế tránh alert lặp không actionable.

Ví dụ, secret được xác nhận là thật thường cần xử lý ngay; một dependency advisory không ảnh hưởng đến version/path đang dùng có thể cần đánh giá trước khi chặn. Đừng bỏ qua cảnh báo chỉ vì pipeline có quá nhiều false positives; hãy cải thiện rule và triage.

## 12. Coverage: dùng để tìm vùng mù, không làm mục tiêu duy nhất

Coverage cho biết phần code được thực thi trong các test đã chạy, không chứng minh assertion có ý nghĩa.

Các khái niệm thường gặp:
- **Line coverage:** dòng nào được thực thi.
- **Branch coverage:** nhánh điều kiện nào được đi qua.
- **Function coverage:** function nào được gọi.
- **Condition coverage:** biểu thức điều kiện được kiểm tra ở các giá trị khác nhau, tùy công cụ.

Một test có thể gọi function nhưng không kiểm tra output; coverage tăng mà regression vẫn lọt.

### Dùng coverage có trách nhiệm

- Xem coverage diff cho phần code mới hoặc code thay đổi.
- Tìm nhánh rủi ro chưa được kiểm tra.
- Đặt ngưỡng phù hợp với codebase và không tạo động lực viết assertion yếu.
- Không yêu cầu coverage 100% cho mọi module nếu chi phí không tương xứng.
- Ưu tiên logic tiền, quyền truy cập, state transition và side effect.
- Đọc test để xem nó có thất bại khi behavior sai hay không.

### Mutation testing

Mutation testing thay đổi nhỏ implementation (ví dụ đảo điều kiện hoặc đổi toán tử) để xem test có phát hiện. Nếu mutation sống sót, test có thể thiếu assertion hoặc chưa đi qua nhánh quan trọng.

Mutation testing tốn thời gian và có thể cần cấu hình; hãy dùng cho module rủi ro cao hoặc khi cần đánh giá chất lượng test, không nhất thiết chạy full repository ở mỗi commit.

## 13. Đặt kiểm tra ở local, pre-commit và CI

Một quy trình hiệu quả cung cấp feedback gần nơi lỗi được tạo ra.

| Giai đoạn | Kiểm tra gợi ý | Mục tiêu |
| --- | --- | --- |
| Editor/on-save | Format, syntax, lint nhẹ | Phát hiện lỗi tức thì. |
| Local trước commit | Type check, unit tests liên quan | Không gửi lỗi cơ bản lên PR. |
| Pre-commit | Format/lint trên staged files, secret scan nhẹ | Giữ commit sạch, chạy nhanh. |
| Pull request | Full build, unit tests, static analysis, coverage diff | Bảo vệ thay đổi và reviewer. |
| Required CI before merge | Integration/contract, migration, security policy theo risk | Bảo vệ boundary và compatibility. |
| Post-deploy | Smoke, health, canary, error/latency monitor | Xác nhận bản chạy thật. |

Pre-commit hook có thể bị bỏ qua hoặc khác môi trường. CI vẫn là nguồn kiểm tra có tính chuẩn tắc cho merge. Không dựa duy nhất vào máy cá nhân.

### Nguyên tắc thứ tự

Đặt các kiểm tra:
1. Nhanh và deterministic trước.
2. Có khả năng phát hiện lỗi thường gặp tiếp theo.
3. Chậm, cần service/database hoặc nhiều tài nguyên sau.
4. E2E và security dynamic ở stage phù hợp.

Nếu unit test mất 30 giây còn integration test mất 12 phút, chạy unit sớm để developer nhận lỗi nhanh. Có thể chạy các job độc lập song song sau khi dependency đã sẵn sàng.

## 14. Ví dụ pipeline CI theo nhiều stage

YAML dưới đây là pseudoconfiguration minh họa, không phụ thuộc một CI vendor cụ thể:

~~~yaml
stages:
  - validate
  - unit
  - integration
  - security
  - release

validate:
  checks:
    - format_check
    - lint
    - typecheck
    - compile

unit:
  needs: [validate]
  checks:
    - unit_tests
    - changed_code_coverage

integration:
  needs: [unit]
  checks:
    - repository_integration_tests
    - adapter_contract_tests
    - migration_tests

security:
  needs: [validate]
  checks:
    - secret_scan
    - dependency_scan
    - sast

release:
  needs: [unit, integration, security]
  checks:
    - package_artifact
    - smoke_test
    - deployment_health
~~~

Điều chỉnh pipeline theo stack và rủi ro:
- Nếu unit và security scan độc lập, có thể chạy song song.
- Nếu integration cần database container, tạo service riêng và cleanup.
- Artifact được build một lần nên được dùng lại khi deploy để tránh kiểm tra một binary rồi phát hành binary khác.
- Release stage có thể cần approval thủ công tùy hệ thống.
- Không đưa secret production vào test job nếu test không cần.

## 15. Quality gates: chặn điều gì và ai chịu trách nhiệm?

Một quality gate là điều kiện cần đạt trước khi chuyển giai đoạn. Gate tốt có:
- Tên và mục đích rõ.
- Kết quả pass/fail có thể giải thích.
- Owner chịu trách nhiệm khi fail.
- Hướng dẫn khắc phục.
- Thời gian chạy phù hợp.
- Cơ chế exception minh bạch nếu cần.

Ví dụ gate:

| Gate | Điều kiện | Owner thường phù hợp |
| --- | --- | --- |
| Format/lint | Không có lỗi vi phạm rule bắt buộc. | Developer/maintainer |
| Typecheck/build | Package compile thành công. | Team sở hữu code |
| Unit tests | Các behavior contract đạt. | Author và module owner |
| Integration/contract | Boundary quan trọng tương thích. | Provider/consumer owners |
| Migration | Migration chạy và rollback/forward plan được review. | Data/platform owner |
| Security | Không có finding vượt policy severity. | Security owner cùng team |
| Release smoke | Health và critical flow đạt. | Release/on-call owner |

Không tạo gate mà không có người xử lý. Một pipeline đỏ không rõ owner sẽ làm chậm nhóm và khuyến khích bypass.

## 16. Flaky tests và độ tin cậy của pipeline

Một test flaky lúc pass lúc fail dù code không đổi sẽ làm giảm niềm tin vào CI. Khi developer thấy nhiều false alarms, họ có xu hướng rerun cho đến khi xanh hoặc bỏ qua cảnh báo.

### Nguyên nhân thường gặp

- Test phụ thuộc thời gian hoặc timezone.
- Dùng shared state giữa test.
- Thứ tự test ảnh hưởng kết quả.
- Dùng sleep cố định thay vì chờ điều kiện.
- Network/service ngoài không ổn định.
- Test data hoặc resource dùng chung.
- Concurrency và race condition.
- Cleanup không đầy đủ.

### Cách xử lý

1. Gắn flaky test với owner và issue.
2. Thu thập log, seed và môi trường để tái hiện.
3. Loại bỏ phụ thuộc thời gian bằng clock injection/fake timer khi phù hợp.
4. Dùng isolated test data và cleanup.
5. Chờ condition có timeout thay vì sleep tùy tiện.
6. Tách test cần service ngoài vào stage phù hợp.
7. Không biến retry CI thành giải pháp vĩnh viễn.

Nếu test quan trọng nhưng đang flaky, có thể tạm quarantine theo policy minh bạch, vẫn theo dõi và có deadline khôi phục. Không âm thầm xóa hoặc bỏ qua.

## 17. Test refactoring: bảo vệ hành vi và kiểm tra cấu trúc mới

Khi refactor code smell, test cần bao phủ hai lớp mục tiêu:

- **Behavioral safety:** kết quả, side effect, lỗi và contract vẫn đúng.
- **Structural intent:** các caller thực sự dùng policy mới; duplication đã được loại khỏi đường thực thi; dependency direction phù hợp.

Structural intent không nên bị kiểm tra bằng test quá gắn với tên class hoặc private method. Có thể dùng:
- Architecture tests cho dependency rule quan trọng.
- Contract tests cho các consumer.
- Static checks để ngăn import từ layer không được phép.
- Code review và dependency graph.
- Change history sau khi refactor.

### Ví dụ: kiểm tra nhiều caller dùng cùng policy

Thay vì copy công thức trong controller, mobile flow và renewal worker, các caller đều phụ thuộc cùng port/function. Integration tests xác nhận mỗi flow nhận kết quả từ policy và không tự tính lại ngưỡng.

Không cần viết test assert rằng source file không chứa một chuỗi cụ thể nếu một architecture rule hoặc review có thể kiểm tra chính xác hơn. Nếu dùng custom static rule, cần test rule để tránh false positives.

## 18. Kiểm tra API/schema và compatibility

Một refactor có thể giữ output của function nhưng thay đổi public contract:
- Rename field trong JSON.
- Thay event schema.
- Thay enum value.
- Đổi semantics của null/default.
- Thay database column hoặc index.
- Đổi thứ tự side effect mà consumer dựa vào.

Hãy dùng:
- Schema validation.
- Consumer/provider contract tests.
- Backward compatibility checks.
- Migration tests.
- Snapshot/version tests khi snapshot thực sự bảo vệ contract.

### Expand/contract migration

Khi đổi schema đang được nhiều phiên bản ứng dụng dùng:
1. Thêm field/table mới theo cách tương thích.
2. Deploy code có thể đọc cả cũ và mới hoặc ghi đồng bộ có kiểm soát.
3. Backfill và xác minh dữ liệu.
4. Chuyển consumer sang schema mới.
5. Chỉ xóa field cũ khi không còn consumer.

CI có thể kiểm tra migration trên database sạch và dữ liệu đại diện. Một test migration chạy trên DB rỗng chưa chứng minh backfill production an toàn; cần kế hoạch dữ liệu và quan sát riêng.

## 19. Chọn bộ kiểm tra theo code smell

| Code smell | Test/automated checks nên ưu tiên |
| --- | --- |
| **Long Method** | Characterization tests cho nhánh/side effect; unit tests sau khi extract policy; complexity lint như tín hiệu điều tra. |
| **Large Class** | Tests theo trách nhiệm; architecture/dependency checks; contract tests cho các consumer. |
| **Duplicate Code** | Contract tests để bảo vệ behavior dùng chung; test từng consumer; static duplication report để tìm vùng lặp. |
| **Feature Envy** | Domain behavior tests; dependency/coupling analysis; integration tests xác nhận owner mới. |
| **Shotgun Surgery** | Consumer/contract tests; change-surface tracking; architecture rules nếu boundary có thể mô tả rõ. |

Không biến metric complexity hoặc duplication thành merge gate tuyệt đối. Chúng có thể cảnh báo vùng cần review; nhóm phải xác minh ngữ cảnh trước khi refactor.

### Ví dụ risk-based test plan

Với một thay đổi chuyển logic tính giá từ controller sang PricingPolicy:
- Unit: threshold, cap, rounding và invalid input.
- Characterization: các kết quả đang được sử dụng trước refactor.
- Contract: controller và renewal worker dùng cùng semantics.
- Integration: repository lưu breakdown đúng.
- E2E: một checkout quan trọng đi qua payment sandbox/test double phù hợp.
- Static/type: không còn import policy từ layer sai, result type được xử lý đầy đủ.

Không cần chạy toàn bộ E2E suite cho mỗi thay đổi nội bộ nếu CI đã có stage phù hợp; nhưng phải có đường xác minh critical journey trước release.

## 20. Đọc kết quả CI và xử lý failure đúng cách

Khi pipeline fail, không rerun ngay mà chưa hiểu loại lỗi:

| Failure | Cách điều tra |
| --- | --- |
| Lint/format | Xem rule và phạm vi file; sửa source hoặc cấu hình nếu rule sai có bằng chứng. |
| Typecheck | Đọc lỗi contract; cập nhật implementation/caller có chủ đích. |
| Unit test | Tìm input và assertion thất bại; xác định behavior sai hay expectation cũ. |
| Integration test | Kiểm tra environment, migration, fixture, transaction và boundary. |
| Contract test | So sánh consumer expectation với provider contract/schema. |
| Security scan | Xác minh finding, dependency path và policy; không bỏ qua cảnh báo thật. |
| Flaky test | Tìm nguyên nhân nondeterminism; lưu seed/log; không coi rerun xanh là fix. |
| Build failure | Kiểm tra compile, generated files, dependency lock và artifact. |

### Phân biệt code failure và infrastructure failure

Một database container không khởi động là infrastructure failure; một migration làm mất dữ liệu là code/schema failure. Cả hai có thể làm CI đỏ, nhưng cách xử lý khác nhau. Ghi rõ loại failure để tránh tạo workaround trong source cho một vấn đề môi trường.

### Retry có giới hạn

Retry có thể phù hợp cho lỗi hạ tầng tạm thời, nhưng:
- Có giới hạn số lần.
- Ghi nhận lần retry và nguyên nhân.
- Không biến test flaky thành trạng thái bình thường.
- Không retry lỗi assertion deterministic.
- Không merge chỉ vì lần chạy thứ ba tình cờ xanh mà không có lý do.

## 21. Giữ pipeline nhanh và dễ bảo trì

Một pipeline tốt cũng là phần mềm cần được duy trì.

- Cache dependency dựa trên lockfile và key có thể tái lập.
- Chạy song song các job độc lập.
- Chỉ chạy targeted tests khi an toàn, nhưng vẫn có full required suite theo lịch hoặc trước release.
- Tách suite nhanh và suite chậm.
- Lưu test reports, coverage và artifacts khi failure.
- Giới hạn log noise; hiển thị failure đầu tiên và summary hữu ích.
- Theo dõi thời gian pipeline và flaky rate.
- Xóa job trùng lặp hoặc gate không còn giá trị.
- Giữ cấu hình CI trong version control và review như code.
- Bảo đảm local instructions tương thích với CI.

Không tối ưu tốc độ bằng cách bỏ các test quan trọng. Hãy giảm thời gian chờ, loại test trùng, cải thiện isolation và chạy đúng tầng.

## 22. Ví dụ quy trình cho một refactor Duplicate Code

Giả sử ba luồng checkout đang tự tính ngưỡng miễn phí giao hàng. Nhóm muốn đưa rule về ShippingPolicy.

### Trước khi refactor

- Liệt kê ba decision sites.
- Ghi lại input/output bằng characterization tests.
- Xác định boundary values và các vùng giao hàng.
- Chạy test hiện tại và lưu baseline CI.
- Xác định các consumer cần xác minh.

### Trong khi refactor

- Tạo function/policy mới với contract rõ.
- Viết unit tests cho ngưỡng và phí theo vùng.
- Chuyển một caller trước, chạy contract/integration tests.
- Chuyển các caller còn lại theo từng bước.
- Xóa implementation cũ khi không còn consumer.
- Chạy static/type checks để phát hiện import hoặc type mismatch.

### Trước merge

- Full unit suite.
- Integration tests cho các caller quan trọng.
- API/schema compatibility nếu contract thay đổi.
- Security/dependency checks nếu thêm package.
- Review change surface và test evidence.

### Sau merge/deploy

- Smoke test critical checkout.
- Theo dõi lỗi tính phí và support tickets.
- Ghi nhận change tiếp theo để xem số nơi phải sửa có giảm không.

Không cần thêm framework mới chỉ để chạy một function policy. Mục tiêu là test và check bảo vệ đúng behavior, boundary và rủi ro.

## 23. Checklist: đưa kiểm tra phù hợp vào quy trình

1. **Rủi ro thay đổi đã được nêu rõ chưa?** Rule, state, integration, data hay security?
2. **Có characterization tests trước refactor không?** Hành vi cũ đã được ghi lại ở các trường hợp quan trọng?
3. **Unit tests kiểm tra boundary values và invariant chưa?** Có assertion có ý nghĩa?
4. **Integration tests có đúng boundary không?** Repository, transaction và adapter có được kiểm tra?
5. **Contract tests có bảo vệ consumer/provider quan trọng không?** Có schema/API compatibility khi cần?
6. **E2E tests có giới hạn vào critical journeys không?** Không dùng E2E thay mọi unit test?
7. **Static analysis và lint có actionable không?** Rule có owner và false positive được xử lý?
8. **Type checking có chạy trong CI không?** Public result variants có được xử lý đầy đủ?
9. **Security/dependency checks có phù hợp risk không?** Có policy severity và exception owner?
10. **Local feedback có đủ nhanh không?** Developer biết lỗi sớm trước khi mở PR?
11. **CI có là nguồn kiểm tra chuẩn cho merge không?** Local hook không phải gate duy nhất?
12. **Job có chạy theo thứ tự/parallel hợp lý không?** Fast deterministic checks trước, slow checks sau?
13. **Flaky tests có owner và kế hoạch sửa không?** Retry không che lỗi?
14. **Failure có dễ chẩn đoán không?** Logs, seed, artifacts và test report có sẵn?
15. **Migration và artifact có được kiểm tra đúng cách không?** Build artifact được kiểm tra có phải artifact deploy?
16. **Quality gate có người chịu trách nhiệm không?** Có hướng dẫn xử lý khi fail?
17. **Coverage có được dùng như tín hiệu không?** Không tối ưu số phần trăm thay cho assertion?
18. **Pipeline có được duy trì không?** Thời gian, flaky rate và job trùng được xem xét?
19. **Post-deploy có smoke/health/monitoring không?** Critical behavior được xác nhận trong môi trường chạy?
20. **Test có phù hợp code smell đang xử lý không?** Long Method, Duplicate Code và Shotgun Surgery cần loại bằng chứng khác nhau.

**Kết luận:** Quy trình kiểm thử và kiểm tra tự động tốt đặt phản hồi ở đúng boundary và đúng thời điểm. Dùng characterization tests để bảo vệ behavior cũ, unit tests cho policy/invariant, integration và contract tests cho các consumer, một số E2E cho critical journeys, cùng lint/type/static/security checks có mục đích rõ. Chạy kiểm tra nhanh sớm, kiểm tra sâu trước merge và smoke/monitor sau deploy; giữ gate deterministic, có owner và dễ chẩn đoán. **Không đo chất lượng bằng số lượng test hay coverage đơn lẻ: hãy bảo vệ đúng rủi ro của thay đổi và giúp nhóm nhận ra lỗi sớm với chi phí thấp.**
