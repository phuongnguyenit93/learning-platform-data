# Kiểm chứng một yêu cầu thay đổi mới để đánh giá thiết kế sau sửa

Một nhóm đã refactor luồng tính giá thuê bao vì trước đây cùng một công thức VAT được chép trong báo giá, checkout, gia hạn và phát hành hóa đơn. Sau refactor, các luồng mới cùng gọi một chính sách thuế. Unit test đều xanh. Nhóm kết luận đã loại bỏ **Shotgun Surgery**.

Một tuần sau, product owner đưa yêu cầu mới: **“Từ ngày hiệu lực được phê duyệt, thuê bao dịch vụ số áp dụng mức VAT mới; các hóa đơn đã phát hành phải giữ nguyên số tiền và chính sách đã dùng.”** Nếu thiết kế mới thực sự đặt trách nhiệm đúng chỗ, nhóm có thể lần theo yêu cầu này và xác định được **nơi cần thay đổi, nơi chỉ cần kiểm thử và nơi tuyệt đối không được tính lại**. Nếu phải sửa lại hàng loạt công thức, presenter, controller và job theo cùng một cách, refactor trước đó có thể mới chuyển chỗ code chứ chưa sửa được nguyên nhân.

Đây là cách dùng **một yêu cầu thay đổi mới như phép thử thiết kế**: dự đoán đường đi của thay đổi trước khi code, đối chiếu dự đoán với những gì thực tế phải sửa, rồi đánh giá liệu các ranh giới sau refactor có bảo vệ được trách nhiệm và hợp đồng hay không.

Bài thuộc chương **Thay đổi phân tán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, phát hiện rủi ro về trách nhiệm và khả năng bảo trì, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì sửa máy móc. Bài này tập trung vào **cách kiểm chứng một yêu cầu thay đổi mới để đánh giá thiết kế sau sửa**, thay vì chỉ nhìn diff hoặc số lượng file đã giảm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một thay đổi mới có thể là **bài kiểm tra thực tế** cho refactoring trước đó.
2. Phân biệt **Shotgun Surgery** với một thay đổi hợp lệ cần đi qua nhiều boundary hoặc consumer.
3. Lập **change-impact prediction** trước khi code: rule owner, dữ liệu, caller, API, persistence và test.
4. Theo dõi một yêu cầu từ đặc tả đến policy, application service, adapter, snapshot và consumer.
5. Đánh giá thiết kế sau sửa bằng **số điểm phải thay đổi, lý do thay đổi, co-change, độ tập trung của rule và các hợp đồng được bảo vệ**.
6. Phát hiện refactor giả: công thức được chuyển vào một helper nhưng caller vẫn phải sửa ở nhiều nơi, hoặc một service mới trở thành Large Class.
7. Dùng test, review và một **thay đổi thử nghiệm** để xác minh thiết kế có giảm rủi ro bảo trì mà vẫn giữ đúng hành vi.

## 1. Shotgun Surgery và câu hỏi “thay đổi mới đi đâu?”

**Shotgun Surgery** là code smell khi một thay đổi đơn lẻ buộc người phát triển sửa **nhiều vị trí rải rác**, thường vì một quy tắc hoặc quyết định bị phân tán qua nhiều lớp/module. Các điểm sửa có thể rất nhỏ, nhưng người thực hiện phải biết nhiều nơi và dễ bỏ sót một nơi.

Ví dụ, đổi cách tính VAT từ 10% sang 8% mà phải sửa:

- `QuoteService` để cập nhật báo giá.
- `CheckoutService` để cập nhật số tiền thanh toán.
- `RenewalJob` để cập nhật kỳ gia hạn.
- `InvoiceService` để cập nhật hóa đơn.
- `InvoicePresenter` để sửa một công thức phụ đang tự tính VAT.
- `ReportService` để sửa tổng thuế trong báo cáo.

Không phải cứ sáu file thay đổi là Shotgun Surgery. Một yêu cầu hợp lệ có thể cần sửa **một policy, schema API, migration, test và tài liệu vận hành** vì mỗi nơi có một trách nhiệm riêng. Cần phân biệt:

| Loại thay đổi | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Một quy tắc bị lặp** | Sáu nơi cùng chứa `subtotal * 10%` | Tín hiệu mạnh của Shotgun Surgery và Duplicate Code |
| **Một quy tắc có một owner, nhiều consumer** | Nhiều luồng gọi cùng `TaxPolicy` | Có thể là thiết kế đúng; consumer vẫn cần test |
| **Một thay đổi hợp đồng xuyên boundary** | Thêm field vào API request và schema lưu trữ | Có thể cần sửa nhiều file hợp lệ |
| **Một quy trình có nhiều side effect** | Đổi trạng thái đơn và tạo outbox event trong transaction | Nhiều thành phần phối hợp có chủ đích |
| **Một thay đổi làm lộ thiếu mô hình** | Thêm miễn thuế khiến mọi caller thêm `if (exempt)` | Dấu hiệu thiết kế sau refactor vẫn chưa đúng |

Điều cần đánh giá là **mỗi điểm sửa có lý do riêng và thuộc đúng owner không**, không phải chỉ đếm số file.

### 1.1. Refactor chưa được chứng minh chỉ bằng test cũ xanh

Unit test cũ có thể xác nhận rằng:

- Mức VAT hiện tại được tính đúng.
- Báo giá và checkout trả cùng một tổng.
- Hóa đơn hiển thị số tiền đã lưu.

Nhưng chúng chưa chắc chứng minh rằng **một yêu cầu thay đổi mới sẽ đi qua đúng ranh giới**. Nếu cả ba luồng vẫn tự dựng cùng công thức, test hiện tại có thể xanh trong khi thay đổi tiếp theo vẫn buộc sửa ba nơi.

Một phép thử có ích phải tạo **một tình huống thay đổi chưa được dùng để thiết kế hoặc refactor trước đó**, rồi xem kiến trúc phản ứng ra sao.

## 2. Bắt đầu bằng một yêu cầu mới có phạm vi rõ

Ta dùng tình huống giả định sau:

> **Yêu cầu thay đổi CR-27 — Điều chỉnh VAT cho thuê bao dịch vụ số**
>
> Từ ngày `2027-01-01`, thuê bao thuộc nhóm dịch vụ số tại Việt Nam áp dụng mức VAT **8%** thay cho mức **10%** đang có. Các loại dịch vụ khác vẫn áp dụng mức hiện hành đã phê duyệt. Hóa đơn đã phát hành phải giữ nguyên số tiền, thuế suất và phiên bản chính sách tại thời điểm phát hành.
>
> *Đây là dữ liệu nghiệp vụ giả định phục vụ bài học, không phải hướng dẫn thuế hoặc khẳng định quy định pháp luật hiện hành. Trong dự án thật, mức thuế, phạm vi dịch vụ và ngày tính thuế phải được owner nghiệp vụ/pháp chế xác nhận.*

Yêu cầu có bốn điều kiện quan trọng:

1. Có **phân loại dịch vụ**: `DIGITAL` và một loại khác, ví dụ `CONSULTING`.
2. Có **ngày hiệu lực** để chọn đúng rule.
3. Có **một nguồn chính sách** xác định rate và version.
4. Hóa đơn đã phát hành là **snapshot lịch sử**, không tự tính lại theo bảng hiện hành.

Nếu yêu cầu chỉ nói “đổi 10% thành 8%”, ta chưa đủ thông tin để đánh giá thiết kế. Chưa biết phạm vi áp dụng, thời điểm hiệu lực, loại giao dịch, quy tắc báo giá và cách giữ lịch sử. **Đặc tả mơ hồ khiến dự đoán change impact không đáng tin cậy.**

### 2.1. Làm rõ câu hỏi trước khi mở editor

| Câu hỏi | Giả định của ví dụ | Vì sao cần xác nhận trong dự án thật? |
| --- | --- | --- |
| Dịch vụ nào áp dụng rate mới? | `DIGITAL` tại `VN` | Không để nhánh khác đổi ngoài ý muốn |
| Ngày nào chọn rate? | `taxPointDate` do nghiệp vụ xác định | Ngày đặt hàng, bắt đầu kỳ dịch vụ và ngày phát hành hóa đơn có thể khác |
| Báo giá có bị thay đổi không? | Báo giá mới dùng ngày tính thuế đã xác định | Báo giá đã chốt có thể có thời hạn hoặc cam kết giá |
| Checkout dùng ngày nào? | Dùng `taxPointDate` của giao dịch | Không lấy đồng hồ UI tùy tiện |
| Hóa đơn cũ có được tính lại không? | Không | Lịch sử phải giữ số tiền và policy version |
| Làm tròn thế nào? | Làm tròn half-up đến VND nguyên | Phải theo hợp đồng tiền tệ thực tế |
| Nguồn rule là gì? | Catalogue policy có version | Có thể là config, DB hoặc service có kiểm soát |

Nếu các câu hỏi chưa có câu trả lời, ghi chúng thành **assumption/blocker**. Không tự chọn ngày tính thuế hoặc cách làm tròn chỉ để hoàn tất một refactor.

## 3. Mô hình cũ: cùng một quyết định nằm ở nhiều nơi

Giả sử trước refactor, hệ thống có các luồng:

~~~mermaid
flowchart TD
  Q["QuoteService"] --> QVAT["Tự tính VAT 10%"]
  C["CheckoutService"] --> CVAT["Tự tính VAT 10%"]
  R["RenewalJob"] --> RVAT["Tự tính VAT 10%"]
  I["InvoiceService"] --> IVAT["Tự tính VAT 10%"]
  P["InvoicePresenter"] --> PVAT["Tự tính VAT để hiển thị"]
  QVAT --> OUT["Số tiền khách nhìn thấy"]
  CVAT --> OUT
  RVAT --> OUT
  IVAT --> OUT
  PVAT --> OUT
~~~

Mỗi luồng có thể có test riêng và đều xanh. Nhưng khi CR-27 đến, người thực hiện phải biết **mọi nơi đang quyết định VAT**, sửa công thức và xác minh không bỏ sót.

### 3.1. Ví dụ code cũ: công thức bị copy

~~~typescript
type SubscriptionLine = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

function subtotalVnd(lines: readonly SubscriptionLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

class QuoteService {
  quote(lines: readonly SubscriptionLine[]) {
    const subtotal = subtotalVnd(lines);
    const vat = Math.round(subtotal * 0.10);
    return { subtotalVnd: subtotal, vatVnd: vat,
      totalVnd: subtotal + vat };
  }
}

class CheckoutService {
  total(lines: readonly SubscriptionLine[]) {
    const subtotal = subtotalVnd(lines);
    const vat = Math.round(subtotal * 0.10);
    return subtotal + vat;
  }
}

class RenewalJob {
  amountForNextPeriod(lines: readonly SubscriptionLine[]) {
    const subtotal = subtotalVnd(lines);
    const vat = Math.round(subtotal * 0.10);
    return subtotal + vat;
  }
}

class InvoiceService {
  issue(lines: readonly SubscriptionLine[]) {
    const subtotal = subtotalVnd(lines);
    const vat = Math.round(subtotal * 0.10);
    return { subtotalVnd: subtotal, vatVnd: vat,
      totalVnd: subtotal + vat };
  }
}
~~~

Các class trên là **ví dụ rút gọn**. Chúng giả định cùng một mức VAT, cùng rounding và cùng cách tính subtotal. Code production có thể khác về discount, credit, tax point, transaction, idempotency hoặc snapshot; phải xác minh các chiều ấy trước khi gom logic.

### 3.2. Yêu cầu mới sẽ lan như thế nào?

| Vị trí | Thay đổi dễ bị yêu cầu | Rủi ro |
| --- | --- | --- |
| Quote | Chọn 8% cho DIGITAL sau ngày hiệu lực | Báo giá khác checkout |
| Checkout | Thêm điều kiện category/date | Thu tiền sai nếu thiếu nhánh |
| Renewal | Thêm điều kiện cho kỳ tiếp theo | Dùng nhầm ngày hoặc policy hiện hành |
| Invoice | Chọn rate mới | Có thể làm thay đổi hóa đơn lịch sử |
| Presenter | Sửa công thức hiển thị | Màn hình khác số tiền backend |
| Report | Sửa công thức tổng thuế | Báo cáo không khớp dữ liệu đã chốt |

Điểm nguy hiểm nhất là **cùng một quy tắc có nhiều nguồn quyết định**. Một nơi có thể dùng ngày phát hành hóa đơn, nơi khác dùng ngày thanh toán, nơi khác dùng ngày chạy job. Dù cả sáu file được sửa, hệ thống vẫn có thể không nhất quán.

## 4. Refactor đúng nguyên nhân: một owner cho chính sách, nhiều consumer có hợp đồng rõ

Một thiết kế sau sửa có thể có các thành phần:

- **TaxPolicy**: chọn mức thuế theo category, jurisdiction và tax point date; trả rate và policy version.
- **PricingCalculator**: tính subtotal, gọi TaxPolicy và tạo một kết quả giá nhất quán.
- **QuoteService / CheckoutService / RenewalJob**: điều phối use case và dùng cùng calculator khi cần tạo giá mới.
- **PriceSnapshot / IssuedInvoice**: lưu kết quả đã chốt, bao gồm tax, total và policy version.
- **InvoicePresenter / ReportReader**: trình bày hoặc tổng hợp snapshot; không tự áp dụng rate hiện hành lên dữ liệu lịch sử.

~~~mermaid
flowchart TD
  RULES["Tax policy catalogue + version"] --> POLICY["TaxPolicy"]
  POLICY --> CALC["PricingCalculator"]
  Q["QuoteService"] --> CALC
  C["CheckoutService"] --> CALC
  R["RenewalJob"] --> CALC
  CALC --> SNAP["PriceSnapshot"]
  SNAP --> STORE["Persist quote / issued invoice"]
  STORE --> P["InvoicePresenter"]
  STORE --> REP["ReportReader"]
~~~

Sơ đồ thể hiện **một nguồn quyết định thuế cho giá mới**. Nó không có nghĩa invoice presenter hoặc report phải gọi TaxPolicy. Hóa đơn đã phát hành đọc **snapshot lịch sử**. Đây là một ranh giới quan trọng để tránh “đồng bộ hóa” bằng cách tính lại mọi thứ theo policy mới.

### 4.1. Một rule owner không có nghĩa mọi thứ nằm trong một class

`TaxPolicy` không nên trở thành một `BillingManager` chứa SQL, transaction, parse HTTP request, render HTML/PDF, gửi email, retry thanh toán và quản lý user session. Policy chịu trách nhiệm **quyết định thuế theo input có nghĩa**. Application service điều phối; adapter xử lý IO; snapshot giữ kết quả đã chốt. Nếu một thay đổi phải chạm nhiều file vì mỗi file có một trách nhiệm thật, đó không nhất thiết là Shotgun Surgery.

## 5. Dự đoán change impact trước khi code

Đây là bước cốt lõi của phép thử. Trước khi sửa code, hãy viết một **bản dự đoán**:

| Khu vực | Cần thay đổi? | Lý do |
| --- | --- | --- |
| Tax rule catalogue | Có | Thêm version 8% cho DIGITAL/VN từ ngày hiệu lực |
| TaxPolicy | Có thể không | Nếu rule engine đã hỗ trợ category và effective date |
| PricingCalculator | Không nếu contract đã đủ input | Đã nhận TaxContext và tạo snapshot |
| QuoteService | Không nếu chỉ điều phối | Gọi calculator với context đã có |
| CheckoutService | Không nếu dùng cùng pricing contract | Không có công thức VAT riêng |
| RenewalJob | Không nếu dùng tax point date rõ | Tạo giá mới qua calculator |
| Issued invoice storage | Không đổi schema nếu đã lưu snapshot/version | Hóa đơn lịch sử giữ kết quả cũ |
| InvoicePresenter | Không | Chỉ hiển thị snapshot |
| ReportReader | Không đổi công thức nếu tổng hợp snapshot | Không tự tính VAT hiện hành |
| TaxPolicy tests | Có | Test boundary ngày hiệu lực và category |
| Pricing/consumer contract tests | Có thể chạy lại hoặc bổ sung | Chứng minh mọi luồng dùng chung contract |
| API/DB migration | Tùy | Chỉ cần nếu thiếu category, tax point hoặc policy version |

**Dự đoán không phải cam kết rằng chỉ một file được sửa.** Nếu khảo sát cho thấy `TaxContext` chưa có `serviceCategory`, thêm trường vào API/DB là thay đổi hợp lệ. Mục tiêu là giải thích được **vì sao từng nơi cần đổi**, và tránh sửa nhiều nơi chỉ vì cùng chứa một công thức.

### 5.1. Tách ba nhóm điểm chạm

1. **Rule owner**: nơi ra quyết định nghiệp vụ. Thường phải thay đổi khi chính sách thay đổi.
2. **Consumer/boundary**: nơi truyền input, lưu kết quả hoặc trình bày. Có thể cần thay nếu contract mới đòi dữ liệu chưa có.
3. **Regression evidence**: test, fixture, metric và tài liệu vận hành. Chúng phải được cập nhật/kiểm tra dù code runtime không cần đổi.

Đừng đánh đồng việc **test một module** với việc **sửa logic của module đó**. Một consumer có thể không cần đổi code nhưng vẫn cần test để chứng minh nó tiếp tục dùng policy đúng.

## 6. Bước đi xuyên thiết kế sau sửa

Để kiểm chứng, ta lần theo CR-27 từ input đến dữ liệu đã chốt.

### 6.1. Input có ngữ nghĩa rõ

~~~typescript
type ServiceCategory = "DIGITAL" | "CONSULTING";
type Jurisdiction = "VN";

type TaxContext = Readonly<{
  category: ServiceCategory;
  jurisdiction: Jurisdiction;
  // Ngày tính thuế theo đặc tả đã được nghiệp vụ phê duyệt.
  taxPointDate: string; // YYYY-MM-DD
}>;

type TaxRule = Readonly<{
  category: ServiceCategory;
  jurisdiction: Jurisdiction;
  validFrom: string; // YYYY-MM-DD
  rateBps: number; // 1000 = 10%, 800 = 8%
  version: string;
}>;

type TaxDecision = Readonly<{
  rateBps: number;
  taxVnd: number;
  policyVersion: string;
}>;
~~~

Ở đây `taxPointDate` là ngày do **quy tắc nghiệp vụ** quyết định. Không được tự lấy `new Date()` ở presenter hoặc browser. Nếu ngày tính thuế phụ thuộc thời điểm cung cấp dịch vụ, thanh toán hoặc phát hành hóa đơn, owner phải xác định semantics đó trước khi implementation.

### 6.2. Chọn rule theo version và ngày hiệu lực

~~~typescript
const TAX_RULES: readonly TaxRule[] = [
  {
    category: "DIGITAL",
    jurisdiction: "VN",
    validFrom: "2026-01-01",
    rateBps: 1000,
    version: "digital-vat-10"
  },
  {
    category: "DIGITAL",
    jurisdiction: "VN",
    validFrom: "2027-01-01",
    rateBps: 800,
    version: "digital-vat-8"
  },
  {
    category: "CONSULTING",
    jurisdiction: "VN",
    validFrom: "2026-01-01",
    rateBps: 1000,
    version: "consulting-vat-10"
  }
];

function isIsoDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(value + "T00:00:00.000Z");
  return (
    !Number.isNaN(date.getTime()) &&
    date.toISOString().slice(0, 10) === value
  );
}

function resolveTaxRuleFrom(
  rules: readonly TaxRule[],
  context: TaxContext
): TaxRule {
  if (!isIsoDate(context.taxPointDate)) {
    throw new Error("Invalid tax point date");
  }
  const rule = rules
    .filter(item =>
      item.category === context.category &&
      item.jurisdiction === context.jurisdiction &&
      item.validFrom <= context.taxPointDate
    )
    .sort((a, b) => b.validFrom.localeCompare(a.validFrom))[0];
  if (rule === undefined) throw new Error("No tax policy for context");
  return rule;
}
~~~

ISO date dạng `YYYY-MM-DD` được kiểm tra rồi so sánh từ điển theo cùng format. Trong hệ thống có nhiều jurisdiction, timezone hoặc rule có khoảng `validTo`, cần mô hình đầy đủ hơn và xác định **ngày/giờ hiệu lực** theo hợp đồng. Bảng hằng ở ví dụ là catalogue bất biến phục vụ học; production có thể lấy từ DB/config service có version, quyền phê duyệt và audit.

### 6.3. Một phép tính thuế duy nhất

~~~typescript
function calculateTaxVnd(
  subtotalVnd: number,
  rateBps: number
): number {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("Invalid subtotal");
  }
  if (
    !Number.isSafeInteger(rateBps) ||
    rateBps < 0 ||
    rateBps > 10_000
  ) {
    throw new Error("Invalid tax rate");
  }

  // Làm tròn half-up đến VND nguyên, với giá trị không âm.
  const numerator = BigInt(subtotalVnd) * BigInt(rateBps);
  const rounded = (numerator + 5_000n) / 10_000n;
  if (rounded > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("Tax exceeds safe integer range");
  }
  return Number(rounded);
}

class TaxPolicy {
  constructor(private readonly rules: readonly TaxRule[]) {}

  decide(
    subtotalVnd: number,
    context: TaxContext
  ): TaxDecision {
    const rule = resolveTaxRuleFrom(this.rules, context);
    return {
      rateBps: rule.rateBps,
      taxVnd: calculateTaxVnd(subtotalVnd, rule.rateBps),
      policyVersion: rule.version
    };
  }
}
~~~

`TaxPolicy` nhận **một nguồn rule được inject**, không đọc global state hay tự gọi HTTP/DB. Ví dụ dùng `BigInt` để tránh tràn ở phép nhân trung gian; nếu target runtime không hỗ trợ BigInt hoặc hệ thống dùng decimal library, hãy dùng implementation phù hợp và giữ cùng rounding contract. **Không đổi rounding chỉ vì chuyển code vào policy.**

### 6.4. Snapshot giá lưu quyết định tại thời điểm chốt

~~~typescript
type PriceSnapshot = Readonly<{
  currency: "VND";
  subtotalVnd: number;
  taxRateBps: number;
  taxVnd: number;
  totalVnd: number;
  taxPolicyVersion: string;
  taxPointDate: string;
}>;

function createPriceSnapshot(
  subtotal: number,
  context: TaxContext,
  policy: TaxPolicy
): PriceSnapshot {
  const decision = policy.decide(subtotal, context);
  const total = subtotal + decision.taxVnd;
  if (!Number.isSafeInteger(total)) {
    throw new Error("Total exceeds safe integer range");
  }
  return {
    currency: "VND",
    subtotalVnd: subtotal,
    taxRateBps: decision.rateBps,
    taxVnd: decision.taxVnd,
    totalVnd: total,
    taxPolicyVersion: decision.policyVersion,
    taxPointDate: context.taxPointDate
  };
}
~~~

Snapshot chứa **kết quả đã quyết định**, không chỉ ID gói. Một hóa đơn đã phát hành đọc `PriceSnapshot` đã lưu; nó không chạy `TaxPolicy` lần nữa. Nếu cần điều chỉnh hóa đơn, đó là **quy trình nghiệp vụ mới** (ví dụ credit note hoặc điều chỉnh có audit), không phải cập nhật âm thầm số tiền lịch sử.

### 6.5. Các luồng dùng chung calculator, không tự tính lại

~~~typescript
interface SubscriptionPricing {
  price(
    lines: readonly SubscriptionLine[],
    context: TaxContext
  ): PriceSnapshot;
}

class DefaultSubscriptionPricing implements SubscriptionPricing {
  constructor(private readonly taxPolicy: TaxPolicy) {}

  price(
    lines: readonly SubscriptionLine[],
    context: TaxContext
  ): PriceSnapshot {
    const subtotal = subtotalVnd(lines);
    return createPriceSnapshot(subtotal, context, this.taxPolicy);
  }
}

class QuoteService {
  constructor(private readonly pricing: SubscriptionPricing) {}

  createQuote(
    lines: readonly SubscriptionLine[],
    context: TaxContext
  ): PriceSnapshot {
    return this.pricing.price(lines, context);
  }
}

class CheckoutService {
  constructor(private readonly pricing: SubscriptionPricing) {}

  calculateNewCharge(
    lines: readonly SubscriptionLine[],
    context: TaxContext
  ): PriceSnapshot {
    return this.pricing.price(lines, context);
  }
}
~~~

`QuoteService` và `CheckoutService` có thể cùng dùng `SubscriptionPricing`, nhưng chúng vẫn sở hữu **workflow riêng**. Nếu checkout xác nhận một báo giá đã khóa, nó nên dùng **snapshot/quote ID đã được xác thực** thay vì tính lại không điều kiện. Nếu quote hết hạn hoặc giá không được bảo đảm, use case có thể tạo snapshot mới theo contract.

## 7. Chạy CR-27 qua thiết kế mới

Giả sử catalogue đã có category, jurisdiction và tax point date từ trước. Để áp dụng yêu cầu:

1. Thêm rule `DIGITAL/VN` với `validFrom = 2027-01-01`, `rateBps = 800`, `version = digital-vat-8`.
2. Giữ rule cũ `DIGITAL/VN` 10% từ ngày cũ để giao dịch trước ngày hiệu lực vẫn có thể được tính đúng.
3. Không đổi rule `CONSULTING/VN`.
4. Bổ sung test ngày trước, đúng ngày và sau ngày hiệu lực.
5. Kiểm tra invoice snapshot cũ vẫn giữ rate, tax và policy version đã lưu.
6. Xác minh quote, checkout và renewal đều truyền **cùng loại TaxContext có nghĩa**, không tự chọn ngày khác nhau.

### 7.1. Bảng expected behavior

Giả sử subtotal là **1.000.000 VND**:

| Category | Tax point date | Rate | Tax | Total |
| --- | --- | ---: | ---: | ---: |
| DIGITAL | 2026-12-31 | 10% | 100.000 | 1.100.000 |
| DIGITAL | 2027-01-01 | 8% | 80.000 | 1.080.000 |
| DIGITAL | 2027-01-02 | 8% | 80.000 | 1.080.000 |
| CONSULTING | 2027-01-01 | 10% | 100.000 | 1.100.000 |

Các số trên được tính từ **đặc tả giả định của bài**, không phải xác nhận mức VAT thực tế. Giá trị này cho thấy policy phải phân biệt **category và effective date**, không chỉ đổi một hằng số.

### 7.2. Những nơi không cần sửa logic

Nếu contract đã đầy đủ:

- `QuoteService` không cần thêm `if (DIGITAL)`.
- `CheckoutService` không cần thêm một công thức VAT thứ hai.
- `RenewalJob` không cần tự tìm rate.
- `InvoicePresenter` không cần chọn rate theo ngày hiện tại.
- `ReportReader` không cần tính lại thuế của invoice.

Chúng vẫn cần **test phù hợp**. “Không phải sửa code” không có nghĩa “không cần xác minh”.

### 7.3. Những nơi có thể cần sửa hợp lệ

Nếu catalogue hiện tại **chưa phân biệt DIGITAL/CONSULTING**, thay đổi có thể cần:

- Bổ sung `ServiceCategory` vào domain contract.
- Map category từ API/DB/customer subscription.
- Validate category ở runtime boundary.
- Migration dữ liệu cũ để xác định category đáng tin cậy.
- Thêm permission/audit cho người được quyền phê duyệt policy.

Đây là những điểm chạm có **lý do độc lập**: hệ thống trước đó chưa biết loại dịch vụ. Không được gọi chúng là Shotgun Surgery chỉ vì nhiều file thay đổi.

## 8. Dùng yêu cầu mới như một phép thử có thể lặp lại

Quy trình thực tế có thể chia thành bốn vòng:

### Vòng A — Dự đoán

Trước khi code, viết:

- Thay đổi nghiệp vụ nằm ở đâu?
- Ai sở hữu rule?
- Những consumer nào sử dụng rule?
- Contract input/output đã đủ dữ liệu chưa?
- Lịch sử và dữ liệu đã chốt được bảo vệ thế nào?
- File/module nào dự kiến phải sửa và **tại sao**?

### Vòng B — Thực hiện

Làm theo phạm vi dự đoán, ghi lại các file thực sự thay đổi, mỗi file gắn với lý do nào. Nếu phát hiện thiếu field, thiếu owner hoặc một consumer có semantics khác, **cập nhật giả thuyết** thay vì ép thay đổi vào kiến trúc cũ.

### Vòng C — Đối chiếu

So sánh dự đoán với thực tế:

| Dự đoán | Thực tế | Câu hỏi |
| --- | --- | --- |
| Chỉ đổi catalogue và test | Đúng | Rule đã đủ input và version chưa? |
| Phải thêm category vào API/DB | Đúng | Đây là thiếu capability cũ hay mapping bị phân tán? |
| Presenter phải sửa công thức | Bất ngờ | Presenter có đang tính lại rule? |
| Mọi job phải sửa `if` theo date | Bất ngờ | Effective date đang bị quyết định ở nhiều nơi? |
| Invoice cũ phải migration | Bất ngờ | Hệ thống có lưu snapshot đủ chưa? |

### Vòng D — Đánh giá

Kết luận theo bằng chứng:

- **Đạt**: thay đổi đi qua owner đúng; các consumer nhận contract ổn định; lịch sử được giữ; không có bản sao rule.
- **Đạt có điều kiện**: một số boundary cần cập nhật vì dữ liệu/hợp đồng trước đây thiếu; nguyên nhân đã được xác định và test.
- **Chưa đạt**: cùng một rule lại phải cập nhật nhiều nơi, caller tự chọn policy, hoặc presenter/job tự tính lại.
- **Chưa đủ bằng chứng**: chưa xác minh consumer ngoài, dữ liệu lịch sử hoặc semantics ngày hiệu lực.

Đừng dùng “số file giảm” làm tiêu chí duy nhất. Một thay đổi có thể chạm nhiều module hơn nhưng **ít phân tán quyết định hơn**.

## 9. Kiểm thử yêu cầu mới: policy, consumer và snapshot

Một yêu cầu mới cần test từ **rule đến hành vi quan sát được**. Các test bên dưới là ví dụ Vitest; giả định các kiểu/hàm ở các phần trước được đặt trong module và import phù hợp.

### 9.1. Test ranh giới ngày hiệu lực

~~~typescript
import { describe, expect, it } from "vitest";

describe("TaxPolicy CR-27", () => {
  const policy = new TaxPolicy(TAX_RULES);

  it("DIGITAL dùng 10% trước ngày hiệu lực", () => {
    const result = policy.decide(1_000_000, {
      category: "DIGITAL",
      jurisdiction: "VN",
      taxPointDate: "2026-12-31"
    });
    expect(result).toEqual({
      rateBps: 1000,
      taxVnd: 100_000,
      policyVersion: "digital-vat-10"
    });
  });

  it("DIGITAL dùng 8% đúng ngày hiệu lực", () => {
    const result = policy.decide(1_000_000, {
      category: "DIGITAL",
      jurisdiction: "VN",
      taxPointDate: "2027-01-01"
    });
    expect(result).toEqual({
      rateBps: 800,
      taxVnd: 80_000,
      policyVersion: "digital-vat-8"
    });
  });

  it("không đổi CONSULTING", () => {
    const result = policy.decide(1_000_000, {
      category: "CONSULTING",
      jurisdiction: "VN",
      taxPointDate: "2027-01-01"
    });
    expect(result.rateBps).toBe(1000);
    expect(result.taxVnd).toBe(100_000);
    expect(result.policyVersion).toBe("consulting-vat-10");
  });
});
~~~

Test đúng ngày hiệu lực rất quan trọng. Chỉ test một ngày ở giữa tháng có thể không phát hiện lỗi dùng `<` thay vì `<=`, hoặc timezone làm lệch ngày.

### 9.2. Test snapshot lịch sử không đổi

~~~typescript
it("invoice snapshot cũ không tính lại theo policy mới", () => {
  const issuedInvoice: PriceSnapshot = {
    currency: "VND",
    subtotalVnd: 1_000_000,
    taxRateBps: 1000,
    taxVnd: 100_000,
    totalVnd: 1_100_000,
    taxPolicyVersion: "digital-vat-10",
    taxPointDate: "2026-12-31"
  };

  // Presenter chỉ đọc snapshot đã phát hành.
  const rendered = {
    subtotalVnd: issuedInvoice.subtotalVnd,
    taxVnd: issuedInvoice.taxVnd,
    totalVnd: issuedInvoice.totalVnd,
    policyVersion: issuedInvoice.taxPolicyVersion
  };

  expect(rendered).toEqual({
    subtotalVnd: 1_000_000,
    taxVnd: 100_000,
    totalVnd: 1_100_000,
    policyVersion: "digital-vat-10"
  });
});
~~~

Đây là test snapshot ở mức đơn vị. Trong production cần test **đọc invoice đã lưu qua persistence adapter** sau khi catalogue policy thay đổi, để chứng minh presenter/report không truy cập bảng hiện hành nhằm tái tính lịch sử.

### 9.3. Test rounding và dữ liệu biên

~~~typescript
describe("calculateTaxVnd", () => {
  it("giữ rounding half-up đã cam kết", () => {
    expect(calculateTaxVnd(1_000_000, 800)).toBe(80_000);
    expect(calculateTaxVnd(1_000_000, 1000)).toBe(100_000);
    expect(calculateTaxVnd(1, 5000)).toBe(1);
  });

  it("từ chối subtotal/rate không hợp lệ", () => {
    expect(() => calculateTaxVnd(-1, 800)).toThrow();
    expect(() => calculateTaxVnd(100, -1)).toThrow();
    expect(() => calculateTaxVnd(100, 10_001)).toThrow();
    expect(() => calculateTaxVnd(1.5, 800)).toThrow();
  });
});
~~~

Rounding `1 × 50%` thành 1 VND là kết quả **half-up**. Nếu hệ thống thực dùng half-even, làm tròn theo từng dòng hoặc theo tổng, test phải theo đặc tả thực tế. Refactor phải **giữ rounding cũ** trừ khi yêu cầu mới chủ đích thay đổi nó.

### 9.4. Contract test cho các consumer

Ngoài unit test của policy, xác minh:

| Consumer | Kỳ vọng | Test phù hợp |
| --- | --- | --- |
| Quote | Giá mới theo category/tax point | Application/service contract |
| Checkout | Dùng snapshot đã xác thực hoặc tính lại theo quote contract | Integration/contract test |
| Renewal | Tính kỳ mới theo tax point của kỳ mới | Job/use case test |
| Invoice | Đọc số tiền đã phát hành | Persistence + rendering test |
| Report | Tổng hợp tax snapshot, không áp rate hiện hành | Query/report integration test |
| API | Trả đúng rate/version nếu contract yêu cầu | API schema/consumer test |

Không cần mọi test kiểm tra implementation chi tiết `TaxPolicy`. Consumer test nên kiểm **hành vi mà caller quan sát**, không khóa chặt số lần gọi method nội bộ nếu đó không phải hợp đồng.

## 10. Kiểm tra change surface: sửa ít nơi hơn có luôn tốt hơn?

Một thay đổi mới có thể tạo diff ở nhiều file vì lý do chính đáng. Hãy phân biệt ba chỉ số:

1. **Changed files**: số file thay đổi.
2. **Decision points**: số nơi tự đưa ra cùng một quyết định nghiệp vụ.
3. **Ownership boundaries**: số owner/hợp đồng thực sự bị ảnh hưởng.

Ví dụ:

| Thiết kế | Changed files | Decision points về VAT | Đánh giá |
| --- | ---: | ---: | --- |
| Công thức copy trong 5 service | 5 | 5 | Rủi ro cao |
| Một TaxPolicy, thêm rule và 5 consumer tests | 6 | 1 | Có thể là thiết kế tốt |
| Một TaxPolicy khổng lồ chứa HTTP, SQL, PDF, email | 1–2 | Nhiều trách nhiệm trong một class | Không tốt chỉ vì ít file |
| TaxPolicy đúng owner nhưng API thiếu category | 4 | 1 | Nhiều điểm chạm hợp lệ, cần migration |

**Số file là dữ liệu thô, không phải kết luận thiết kế.** Một test file mới không phải một bản sao quy tắc. Một migration thêm field không phải một quyết định thuế thứ hai. Ngược lại, chỉ một file lớn có nhiều `if` theo consumer vẫn có thể chứa nhiều nguồn quyết định khó bảo trì.

### 10.1. Change surface theo owner

| Owner | Có quyền quyết định gì? | CR-27 có thể tác động |
| --- | --- | --- |
| Product/tax policy owner | Phạm vi, rate, ngày hiệu lực | Phê duyệt rule mới |
| Pricing domain | Cách áp policy và rounding | Thường không đổi nếu contract đủ |
| API boundary | Parse category/date | Đổi nếu thiếu input |
| Persistence | Lưu snapshot/version | Migration nếu thiếu trường |
| Invoice/report | Giữ và đọc lịch sử | Test; đổi code nếu đang tái tính |
| Operations | Nạp policy, rollback, audit | Runbook/config process nếu có |

Một thiết kế tốt giúp **mỗi owner thay đổi phần họ sở hữu**. Nó không nhất thiết làm một yêu cầu chỉ chạm một owner; một yêu cầu chính sách mới vẫn cần phê duyệt, lưu trữ và thông báo đúng nơi.

## 11. Các dấu hiệu refactor trước đó chưa giải quyết gốc rễ

### 11.1. Công thức vẫn xuất hiện ở nhiều consumer

Nếu code mới có:

~~~typescript
// Trong QuoteService
const tax = Math.round(subtotal * 0.10);

// Trong RenewalJob
const tax = Math.round(subtotal * 0.10);

// Trong InvoicePresenter
const tax = Math.round(subtotal * 0.10);
~~~

thì rule chưa có một owner. Thay `10%` thành `8%` trong config mà mỗi nơi vẫn tự nhân và làm tròn có thể **giảm duplication của rate nhưng không loại duplication của thuật toán**.

### 11.2. Caller tự quyết định policy

`if (category === "DIGITAL" && date >= ...)` xuất hiện trong Quote, Checkout và Renewal là dấu hiệu **effective-date rule bị phân tán**. Caller nên cung cấp context đã xác định, policy chịu trách nhiệm chọn rule.

### 11.3. Presenter tính lại thay vì trình bày snapshot

Nếu `InvoicePresenter` đọc policy hiện hành để tính VAT, một invoice cũ có thể đổi khi catalogue cập nhật. Đây là **lỗi ranh giới dữ liệu lịch sử**, không chỉ là duplication.

### 11.4. TaxPolicy trở thành một God Object

Nếu `TaxPolicy` tự tải khách hàng, truy vấn DB, gọi billing gateway, ghi invoice và render PDF, nó đã gom quá nhiều trách nhiệm. Một policy có thể có nhiều collaborator nhưng **quyết định nghiệp vụ và IO** cần được phân định.

### 11.5. Mỗi consumer có một adapter riêng cho cùng dữ liệu

Nếu mỗi service tự map `DIGITAL`, jurisdiction và tax date từ DTO khác nhau, rủi ro mapping lệch vẫn còn. Có thể cần một boundary mapping dùng chung hoặc contract/schema rõ, nhưng không nên tạo adapter tổng quát nếu các API có semantics khác.

### 11.6. Không biết ai chịu trách nhiệm khi policy thiếu

Nếu không tìm được rule mà hệ thống mặc định 0%, mặc định 10% hoặc bỏ qua thuế, policy thiếu đã bị che bằng fallback. Hãy có **lỗi rõ, metric và quy trình xử lý**, không tạo kết quả có vẻ hợp lệ.

## 12. Khi một thay đổi vẫn phải chạm nhiều nơi: đó có phải Shotgun Surgery?

### Tình huống A — Thêm category DIGITAL vào hệ thống cũ

Trước đây không có trường category. Để áp policy chính xác, cần thêm category vào model/DB, migrate dữ liệu cũ, parse category từ API/command, truyền category đến TaxPolicy, validate ở runtime và test dữ liệu chưa phân loại.

Đây có thể là **thay đổi mô hình dữ liệu hợp lệ**. Nhiều file thay đổi nhưng mỗi nơi có một trách nhiệm; chưa đủ bằng chứng để gọi là Shotgun Surgery.

### Tình huống B — Thêm rate mới nhưng sửa mọi công thức

TaxPolicy tồn tại, nhưng Quote/Checkout/Invoice/Report đều có công thức và chọn rate riêng. Đây là **nhiều nguồn quyết định** và rất có khả năng là Shotgun Surgery.

### Tình huống C — Phát hành hóa đơn cần migration dữ liệu lịch sử

Schema cũ không lưu `taxPolicyVersion`; yêu cầu kiểm toán mới cần bổ sung provenance. Có thể cần migration, backfill có kiểm soát và quy trình xử lý bản ghi thiếu thông tin. Việc chạm nhiều lớp lưu trữ/đọc dữ liệu **có thể hợp lý**, vì hợp đồng lịch sử đang được nâng cấp.

**Kết luận:** Đánh giá theo **lý do thay đổi và sự sở hữu**, không theo một con số file cố định.

## 13. Đo lường thiết kế bằng yêu cầu mới

| Chỉ số | Cách thu thập | Cách diễn giải |
| --- | --- | --- |
| Số nơi chứa công thức VAT | Tìm source và review logic | Mong muốn một nguồn quyết định |
| Số nhánh chọn rate theo ngày | Tìm `if/switch` liên quan | Mong muốn tập trung trong policy |
| Số consumer phải sửa logic | Đối chiếu diff và ownership | Giảm sửa logic lặp, không bắt buộc giảm mọi file |
| Số contract tests phải cập nhật | Test report | Có thể tăng hợp lý khi contract được mở rộng |
| Số lỗi lệch quote/checkout/invoice | Defect/incident history | Đánh giá tính nhất quán thực tế |
| Số lần thiếu một consumer trong release | Review/incident | Tín hiệu change propagation |
| Số phụ thuộc ngược vào adapter | Dependency analysis | Kiểm tra domain có biết vendor/API không |
| Số điểm tự chọn policy version | Code search/review | Mong muốn một rule owner rõ |
| Thời gian xác định nơi sửa | Review/maintenance exercise | Đo chi phí nhận thức |

Không có ngưỡng phổ quát kiểu “phải còn đúng một file thay đổi” hoặc “mọi consumer test phải xanh mà không sửa”. Hãy đo **điểm ra quyết định** và **số nơi phải thay logic cùng nghĩa**, rồi so sánh qua nhiều thay đổi.

### 13.1. Thử một thay đổi thứ hai để tránh overfit

Một refactor có thể tình cờ phù hợp CR-27 nhưng không giải quyết mọi dạng thay đổi. Sau đó, thử một yêu cầu độc lập như thêm currency, thêm nhóm dịch vụ, thay rounding, thêm miễn thuế theo trạng thái được xác minh hoặc thay định dạng API response nhưng không đổi tax policy.

Không cần triển khai tất cả. Chỉ cần **walkthrough dựa trên đặc tả** để xem thiết kế có đặt đúng owner và boundary. Nếu mỗi trường hợp đều đòi thêm một nhánh `if` ở mọi consumer, abstraction có thể chưa đủ.

### 13.2. Tránh thiết kế chỉ để qua bài kiểm tra

Đừng tạo `UniversalPolicyEngine`, plugin registry, rule DSL hay một framework nhiều tầng chỉ để CR-27 chỉ sửa một dòng. Một thiết kế vừa đủ có TaxPolicy, input tường minh, version/effective date, snapshot lịch sử và consumer tests. Chỉ mở rộng thành engine phức tạp khi có nhu cầu, nhiều rule, owner và vận hành thật; nếu không, có thể tạo **Speculative Generality** và Middle Man mới.

## 14. Các kỹ thuật refactoring liên quan

| Kỹ thuật | Dùng khi | Vai trò trong bài |
| --- | --- | --- |
| **Extract Function** | Một phép tính thuần bị lặp | Tập trung công thức rounding/tính thuế |
| **Move Method** | Quyết định đang nằm sai owner | Đưa việc chọn rate về TaxPolicy |
| **Extract Class** | Một nhóm dữ liệu và hành vi có trách nhiệm riêng | Tạo TaxPolicy/PricingCalculator |
| **Replace Conditional with Polymorphism** | Có nhiều chiến lược thật sự khác nhau | Chỉ dùng khi các policy có contract chung trung thực |
| **Introduce Parameter Object** | Nhiều tham số luôn đi cùng và có nghĩa | Tạo TaxContext |
| **Encapsulate Record** | Caller tự đọc/sửa nhiều field | Bảo vệ PriceSnapshot hoặc policy definition |
| **Replace Magic Number with Symbolic Constant/Policy Data** | Rate bị hardcode | Đưa rate vào policy version có owner |
| **Separate Query from Modifier** | Đọc snapshot bị lẫn với cập nhật trạng thái | Tách invoice read model khỏi command |
| **Introduce Gateway/Adapter** | API ngoài có dialect riêng | Cô lập config/policy storage hoặc payment provider |
| **Replace Data Value with Object** | Rate, money hoặc date bị dùng lẫn đơn vị | Bảo vệ semantics và validation |

Không áp dụng kỹ thuật chỉ vì tên xuất hiện trong danh sách. Mỗi kỹ thuật cần có **một dấu hiệu, một mục tiêu và test bảo vệ**.

## 15. Bẫy khi dùng change request để đánh giá thiết kế

### Bẫy A — Chọn yêu cầu quá nhỏ

Nếu yêu cầu chỉ đổi một label, nó có thể không thử được ranh giới pricing, persistence hoặc policy. Chọn một thay đổi đủ đại diện cho **trục trách nhiệm đang được refactor**.

### Bẫy B — Chọn yêu cầu đã được dùng để thiết kế

Nếu ta vừa refactor để gom VAT 10%, rồi kiểm tra bằng việc thay 10% thành 8%, kết quả có ích nhưng dễ **overfit**. Hãy thêm một chiều mới như category hoặc ngày hiệu lực để xem contract có thực sự tổng quát theo nghiệp vụ.

### Bẫy C — Đếm file và kết luận

Thêm migration, test và API field là hợp lệ. Một file `BillingManager` duy nhất có 40 nhánh theo consumer vẫn có thể là thiết kế tệ.

### Bẫy D — Không làm rõ ngày tính thuế

Nếu Quote dùng ngày tạo, Checkout dùng ngày thanh toán, Invoice dùng ngày phát hành mà đặc tả chưa xác định, thay đổi phân tán có thể phản ánh **mơ hồ nghiệp vụ** chứ không chỉ lỗi kiến trúc. Làm rõ tax point trước khi code.

### Bẫy E — Recalculate invoice lịch sử

Presenter hoặc report gọi policy hiện hành làm hóa đơn cũ thay đổi. Hãy giữ **snapshot, policy version và provenance** theo contract.

### Bẫy F — Chỉ kiểm tra happy path

Test một ngày sau hiệu lực không phát hiện lỗi ngày biên. Cần ngày trước, đúng ngày, sau ngày, category khác, rate thiếu và input sai.

### Bẫy G — Gom mọi thứ vào một TaxService

Tập trung công thức nhưng đưa cả persistence, HTTP, rendering và email vào một class tạo Large Class mới. Giữ ranh giới application/domain/infrastructure.

### Bẫy H — Dùng config mutable không có version

Một request có thể tính subtotal theo policy cũ và phần sau theo policy mới nếu config thay giữa luồng. Cần **policy snapshot/version nhất quán** cho một lần định giá.

### Bẫy I — Không xem xét quote đã phát hành

Quote có thể đã cam kết giá trong một khoảng thời gian. Không tự áp rate mới khi checkout nếu hợp đồng quote chưa hết hạn. Cần phân biệt **quote tạm tính, quote binding và invoice đã phát hành**.

### Bẫy J — Dùng cùng policy nhưng mỗi consumer tạo TaxContext khác nhau

Một nơi truyền `DIGITAL`, nơi khác truyền `CONSULTING`; một nơi lấy ngày từ service period, nơi khác từ local clock. Một owner duy nhất không giúp nếu **input context không đáng tin hoặc không thống nhất**.

### Bẫy K — Bỏ qua consumer bên ngoài

SDK, report export, scheduled job hoặc plugin có thể dùng interface cũ. Refactor cần kiểm tra compatibility, không chỉ search các call site nội bộ.

### Bẫy L — Thay business rule trong cùng PR refactor

Nếu đổi rate, rounding và cách tính subtotal cùng lúc, khó biết regression do chuyển code hay do nghiệp vụ. Giữ hành vi cũ khi refactor, sau đó thay policy theo CR-27 có test độc lập.

### Bẫy M — Test nội bộ quá chặt

Test yêu cầu `QuoteService` phải gọi đúng một method cụ thể hoặc đúng thứ tự helper dù đó không phải contract sẽ khiến refactor khó. Test **kết quả, lỗi, side effect và snapshot** mà consumer quan sát.

### Bẫy N — Giả định mọi thay đổi đều phải được gom

Nếu thuế có policy riêng theo quốc gia và một số dịch vụ có nghĩa khác, một policy object có thể cần delegate đến policy chuyên biệt. Giữ các boundary có owner riêng; đừng ép đồng nhất giả tạo.

## 16. Liên hệ với các code smell khác trong module

| Code smell | Biểu hiện khi kiểm chứng yêu cầu mới | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Duplicate Code** | Công thức VAT còn xuất hiện trong nhiều consumer | Có cùng thuật toán và policy version không? |
| **Feature Envy** | Presenter hoặc job đọc nhiều field của TaxContext rồi tự tính | Quyết định có thuộc TaxPolicy không? |
| **Long Method** | Một hàm xử lý ngày hiệu lực, category, rounding, persistence và render | Có nhiều trách nhiệm đang bị trộn không? |
| **Large Class** | TaxService ôm rule, DB, API, email, report | Có nhiều owner/lý do thay đổi không? |
| **Shotgun Surgery** | Thêm rule mới phải sửa nhiều nguồn quyết định | Những điểm sửa nào là logic lặp, điểm nào là boundary hợp lệ? |
| **Middle Man** | Tạo wrapper chỉ forward đến TaxPolicy | Nó có bảo vệ contract hoặc boundary thật không? |
| **Inconsistent Interfaces** | Consumer nhận kết quả giá không cùng semantics | READY, pending, quote và invoice có bị đánh đồng không? |
| **Parallel Inheritance Hierarchies** | Mỗi tax category tạo calculator/presenter/validator tương ứng | Các trục có thực sự độc lập không? |
| **Global Data** | Singleton giữ current tax rate hoặc tenant mutable | Policy snapshot có bị trộn giữa request không? |
| **Speculative Generality** | Tạo rule engine cho một thay đổi đơn giản | Có nhu cầu vận hành và nhiều rule thật không? |

Một yêu cầu mới có thể phát hiện **nhiều smell đồng thời**. Đừng mặc định mọi diff nhiều file là Shotgun Surgery; hãy xác định từng vấn đề và chọn giải pháp có tác động nhỏ nhất.

## 17. Bài tập: dùng change request để kiểm chứng thiết kế

Với từng tình huống, hãy lập bảng **dự đoán điểm thay đổi**, phân loại điểm sửa hợp lệ và điểm có nguy cơ phân tán quyết định, rồi đề xuất test.

### Tình huống A — Đổi VAT cho DIGITAL từ ngày hiệu lực

TaxPolicy đã nhận category, jurisdiction, tax point date và trả policy version. Invoice lưu snapshot.

**Gợi ý:** Thêm rule và test boundary. Quote/checkout/renewal tiếp tục dùng cùng contract; invoice cũ đọc snapshot. Nếu presenter phải đổi công thức, điều tra logic tính thuế bị đặt sai.

### Tình huống B — Thêm category mới nhưng API chưa có field

Yêu cầu thêm dịch vụ `EDUCATION`; dữ liệu hiện tại chỉ có `DIGITAL/CONSULTING`.

**Gợi ý:** API/schema/parser/migration có thể cần đổi vì hệ thống chưa biết category. Đây là điểm chạm hợp lệ. Sau đó policy quyết định rate ở một nơi; đừng thêm nhánh chọn rate vào từng consumer.

### Tình huống C — Hóa đơn cũ thay đổi khi policy cập nhật

InvoicePresenter đang tính `tax = subtotal × currentRate` từ catalogue hiện hành.

**Gợi ý:** Presenter không nên tái tính lịch sử. Lưu snapshot/rate/version khi phát hành, đọc lại snapshot; test sau khi policy hiện hành thay đổi.

### Tình huống D — Báo giá được giữ trong 7 ngày

Quote tạo ngày trước hiệu lực, khách checkout sau ngày hiệu lực. Product owner chưa nói quote có giữ giá hay không.

**Gợi ý:** Đây là blocker về semantics, không thể tự chọn. Làm rõ quote binding/expiry/tax point, sau đó test cả trường hợp còn hạn và hết hạn.

### Tình huống E — Thêm miễn thuế theo giấy chứng nhận

Một số tổ chức có thể được miễn thuế sau khi hồ sơ được xác minh.

**Gợi ý:** Yêu cầu có thêm capability và dữ liệu chứng nhận; không chỉ thêm `if (isExempt)` ở mọi consumer. Xác định owner xác minh, hiệu lực, thu hồi, audit và cách policy tạo quyết định; test giấy hết hạn, chưa xác minh và bị thu hồi.

### Tình huống F — Report cần phân tích doanh thu theo rate

Finance muốn báo cáo tổng thuế theo policy version.

**Gợi ý:** Report có thể cần đọc `taxRateBps` và `taxPolicyVersion` từ snapshot. Có thể cần index/query/schema nếu thiếu; không nên gọi TaxPolicy hiện hành để tái tạo lịch sử.

### Tình huống G — Thay rounding half-up thành half-even

Đội muốn thay quy tắc làm tròn trên mọi giao dịch mới.

**Gợi ý:** Đây là thay đổi thuật toán có semantics, không chỉ thay rate. Tập trung rounding policy và version, test các giá trị đúng nửa đơn vị, bảo vệ invoice cũ.

### Tình huống H — Một country có tax policy khác hẳn

Jurisdiction mới tính theo nhiều thành phần và cần tỷ giá.

**Gợi ý:** Không nhồi thêm nhiều Boolean vào TaxPolicy hiện tại. Đánh giá capability/policy theo jurisdiction, dependency tỷ giá và thời điểm; chỉ dùng Strategy khi có thuật toán khác thật và cùng contract phù hợp.

### Tình huống I — TaxPolicy bị gọi trực tiếp từ mọi controller

Mỗi controller tự tạo TaxContext và gọi policy.

**Gợi ý:** Quyết định có thể tập trung nhưng orchestration/context construction bị lặp. Xem application pricing use case có thể chịu trách nhiệm xác định input và snapshot không; tránh để controller hiểu domain policy.

### Tình huống J — Thêm rule buộc sửa mọi consumer test

Không sửa code consumer nhưng tất cả contract tests đều phải chạy lại và một số expected output mới cần cập nhật.

**Gợi ý:** Điều đó không tự là Shotgun Surgery. Test là bằng chứng regression; phân biệt cập nhật expected behavior theo yêu cầu với sửa implementation lặp.

## 18. Mẫu ghi nhận kết quả kiểm chứng

~~~text
Change request:
- CR-27: DIGITAL/VN VAT 8% từ ngày hiệu lực
- Invoice đã phát hành giữ nguyên snapshot

Đặc tả đã xác nhận:
- Tax point date:
- Category/jurisdiction:
- Effective date:
- Rounding:
- Quote validity:
- Historical invoice behavior:

Thiết kế sau refactor:
- Rule owner:
- Pricing contract:
- Snapshot fields:
- Consumers:

Dự đoán trước code:
- File/module cần thay:
- Lý do từng điểm:
- Test cần thêm/chạy:
- Boundary không được tái tính:

Thực tế sau triển khai:
- File/module đã thay:
- Điểm sửa phát sinh ngoài dự đoán:
- Lý do và owner:
- Logic nào bị lặp hoặc caller tự quyết định:

Kết quả:
- PASS / CONDITIONAL / FAIL / INSUFFICIENT EVIDENCE
- Bằng chứng:
- Rủi ro còn lại:
- Bước refactor tiếp theo:
~~~

Mẫu này có ích trong review vì người khác có thể kiểm tra **lập luận và bằng chứng**, không phải chỉ tin một câu “đã refactor xong”.

## 19. Quy trình áp dụng trong dự án thật

1. **Chọn một thay đổi đại diện** cho trục trách nhiệm vừa refactor; ưu tiên yêu cầu chưa dùng làm ví dụ thiết kế.
2. **Làm rõ đặc tả**: phạm vi, ngày hiệu lực, owner, dữ liệu, hậu điều kiện, lỗi và lịch sử.
3. **Dự đoán change surface** trước khi sửa: logic owner, boundary, persistence, API, consumer và test.
4. **Lần theo dependency** từ input đến quyết định, kết quả, snapshot và consumer.
5. **Thực hiện thay đổi nhỏ** theo owner; tránh sửa công thức ở từng caller.
6. **Ghi lại mọi điểm sửa phát sinh** và lý do; cập nhật giả thuyết nếu tìm ra boundary bị thiếu.
7. **Chạy test phù hợp**: policy unit tests, consumer contracts, integration, persistence, concurrency và API compatibility khi có ảnh hưởng.
8. **So sánh dự đoán với thực tế**: điểm sửa nào là logic trùng, điểm nào là thay đổi hợp đồng hợp lệ?
9. **Đánh giá snapshot và version**: dữ liệu lịch sử có còn đúng, request mới có dùng đúng policy?
10. **Ghi kết luận có mức chắc chắn**: đạt, đạt có điều kiện, chưa đạt hoặc chưa đủ bằng chứng.
11. **Chọn bước refactor tiếp theo** dựa trên nguyên nhân; không tiếp tục gom class nếu ranh giới hiện tại đã đúng.

Không cần cố tạo một yêu cầu giả để “chứng minh” kiến trúc. Dùng **một yêu cầu nghiệp vụ thực đã được xác nhận**, hoặc walkthrough có người sở hữu nghiệp vụ duyệt nếu chưa có yêu cầu mới trong backlog. Không tự triển khai thay đổi thuế giả định trên dữ liệu production chỉ để đo kiến trúc.

## 20. Checklist cuối bài

- [ ] Yêu cầu mới có **phạm vi, owner, thời điểm hiệu lực và hậu điều kiện rõ** chưa?
- [ ] Tôi đã dự đoán điểm thay đổi **trước khi sửa code** chưa?
- [ ] Các file cần đổi có lý do riêng hay đang cùng chứa một quyết định nghiệp vụ?
- [ ] Có một **nguồn rule** rõ ràng và các consumer chỉ dùng contract không?
- [ ] API, controller, job và presenter có đang tự chọn policy hoặc tính lại cùng công thức không?
- [ ] Tax/pricing context có đủ category, jurisdiction, date và version cần thiết không?
- [ ] Ngày tính thuế được xác định theo đặc tả, không lấy đồng hồ tùy tiện ở từng nơi?
- [ ] Hóa đơn đã phát hành có snapshot đủ để không đổi theo policy hiện hành không?
- [ ] Quote binding/expiry và checkout behavior đã được xác định chưa?
- [ ] Test bao gồm ngày trước, đúng ngày, sau ngày hiệu lực và category không đổi không?
- [ ] Test kiểm tra rounding, input sai, policy thiếu và version không?
- [ ] Consumer tests bảo vệ quote, checkout, renewal, invoice và report ở mức hợp đồng không?
- [ ] Các điểm chạm như migration/API field có lý do hợp lệ và owner rõ không?
- [ ] Có metric/incident/review evidence về số nơi chứa rule hoặc lỗi bỏ sót không?
- [ ] Refactor có chuyển duplication thành một **God Object**, một switch khổng lồ hoặc global mutable state không?
- [ ] Các điểm sửa mới có giữ public API, dữ liệu lịch sử, transaction và concurrency không?
- [ ] Kết luận dựa trên **change request thực, dự đoán và đối chiếu**, không chỉ số file/dòng code không?

**Điều cần nhớ:** Muốn biết refactoring có thật sự giảm **Shotgun Surgery**, hãy dùng một yêu cầu thay đổi mới để thử thiết kế. **Dự đoán trước nơi cần sửa**, xác định owner và contract, rồi đối chiếu với diff, test và dữ liệu lịch sử. Một thiết kế tốt không buộc mọi yêu cầu chỉ chạm một file; nó làm cho **mỗi điểm chạm có lý do riêng**, còn một quy tắc nghiệp vụ không bị quyết định lại ở nhiều nơi. Nếu thay đổi mới vẫn phải sửa cùng một công thức ở nhiều consumer, refactor chưa xử lý gốc rễ. Nếu cần thêm API field, migration hoặc test vì hợp đồng thực sự mở rộng, đó có thể là thay đổi đúng. Hãy đánh giá bằng **trách nhiệm, hành vi và bằng chứng**, không bằng mục tiêu giảm số file.
