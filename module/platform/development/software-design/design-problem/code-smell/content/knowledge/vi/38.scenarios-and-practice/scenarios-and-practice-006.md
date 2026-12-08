# Di chuyển hành vi đang truy cập sâu vào dữ liệu của lớp khác

Một hệ thống quản lý đơn hàng có method tính mức giảm giá nằm trong OrderService. Method này nhận Customer, đọc membership level, ngày bắt đầu thành viên, lịch sử mua hàng, tổng chi tiêu và số lần đổi trả. Sau đó nó áp dụng các quy tắc riêng của khách hàng. Khi chính sách membership thay đổi, nhóm phải sửa OrderService dù phần lớn dữ liệu và quy tắc thuộc Customer.

Đây là tình huống thường gợi ý **Feature Envy**: một method dường như quan tâm đến dữ liệu và hành vi của object khác nhiều hơn object đang chứa nó. Một hướng refactoring có thể là **Move Method** để đưa behavior đến nơi sở hữu dữ liệu và invariant liên quan.

Tuy nhiên, không phải cứ đọc nhiều field của object khác là phải di chuyển method. Application service có thể cần phối hợp nhiều aggregate; domain policy có thể cố ý nằm ở một service riêng; một DTO formatter có thể đọc nhiều field vì nhiệm vụ của nó là trình bày dữ liệu. Cần xác định ai sở hữu quy tắc, ai bảo vệ invariant và ai có lý do thay đổi cùng behavior.

Bài học thuộc chương **Tình huống và thực hành** của module Code Smell. Ta sẽ thực hành nhận diện Feature Envy, truy vết data ownership, so sánh các vị trí đặt behavior, di chuyển method từng bước và kiểm chứng bằng test. Mục tiêu là đặt behavior gần dữ liệu và quy tắc mà nó thực sự phục vụ, đồng thời giữ nguyên contract và tránh tạo coupling mới.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện dấu hiệu method truy cập nhiều dữ liệu của object khác.
2. Phân biệt Feature Envy với orchestration, mapping và domain service hợp lệ.
3. Xác định owner của dữ liệu, invariant và business rule.
4. Chọn giữa Move Method, Extract Class hoặc giữ behavior ở service hiện tại.
5. Refactor theo từng bước mà không đổi public behavior ngoài ý muốn.
6. Viết test cho output, boundary cases và side effects trước/sau khi di chuyển.
7. Đánh giá dependency, encapsulation và khả năng thay đổi sau refactor.

## 1. Tình huống ban đầu

Giả sử ứng dụng có Customer và Order:

~~~typescript
type MembershipLevel = "BASIC" | "SILVER" | "GOLD";

type Customer = {
  id: string;
  membership: MembershipLevel;
  memberSince: Date;
  lifetimeSpend: number;
  returnCount: number;
};

type Order = {
  id: string;
  customerId: string;
  subtotal: number;
};

class OrderService {
  calculateDiscount(order: Order, customer: Customer): number {
    let rate = 0;

    if (customer.membership === "SILVER") {
      rate = 0.05;
    }

    if (customer.membership === "GOLD") {
      rate = 0.1;
    }

    const memberYears =
      new Date().getFullYear() - customer.memberSince.getFullYear();

    if (memberYears >= 5) {
      rate += 0.02;
    }

    if (customer.lifetimeSpend >= 50_000) {
      rate += 0.03;
    }

    if (customer.returnCount > 10) {
      rate -= 0.02;
    }

    return Math.max(0, Math.min(rate, 0.2)) * order.subtotal;
  }
}
~~~

Method nhận Order và Customer, nhưng hầu hết quyết định dựa trên dữ liệu Customer. Order chủ yếu cung cấp subtotal để tính số tiền giảm.

Đây là tín hiệu để đặt câu hỏi về ownership, chưa đủ để kết luận.

### 1.1. Observation

Ta có thể quan sát:

- Method nằm trong OrderService.
- Nhiều điều kiện đọc field của Customer.
- Các điều kiện mô tả membership, tenure, spending và returns.
- Order chỉ được dùng để lấy subtotal.
- Chính sách membership có thể thay đổi độc lập với lifecycle của Order.

### 1.2. Hypothesis

> Quy tắc xác định tỷ lệ ưu đãi thuộc Customer hoặc một membership policy, nhưng hiện đang đặt trong OrderService. Khi membership policy thay đổi, OrderService phải thay đổi theo.

Hypothesis này có thể được kiểm tra bằng cách đọc domain rules, caller, lịch sử commit và các method khác dùng cùng dữ liệu Customer.

## 2. Feature Envy là gì?

Feature Envy là code smell khi một method có vẻ quan tâm nhiều hơn đến dữ liệu hoặc behavior của object khác so với object chứa nó.

Dấu hiệu có thể gồm:

- đọc nhiều field từ cùng một object bên ngoài;
- gọi liên tiếp nhiều getter của object đó;
- tính toán chủ yếu dựa trên dữ liệu bên ngoài;
- phải biết cấu trúc nội bộ của object khác;
- thay đổi theo cùng lý do với class được truy cập;
- một thay đổi policy buộc sửa method ở class không sở hữu policy.

Một số metric hoặc tool có thể phát hiện field access hoặc dependency, nhưng không hiểu đầy đủ ý nghĩa nghiệp vụ. Cần đọc behavior và change history.

### 2.1. Đếm getter không đủ

Một method gọi năm getter chưa chắc là Feature Envy. Ví dụ một presenter dựng response từ Customer có thể cần đọc nhiều field vì nhiệm vụ của nó là chuyển domain data thành DTO.

Ngược lại, một method chỉ gọi hai getter nhưng thực hiện một business rule cốt lõi của Customer vẫn có thể đặt sai chỗ.

Câu hỏi quan trọng là: **behavior này thuộc về ai theo domain ownership và lý do thay đổi?**

## 3. Truy vết ownership trước khi Move Method

Trước khi di chuyển code, xác định:

| Câu hỏi | Bằng chứng cần xem |
| --- | --- |
| Ai sở hữu dữ liệu? | Entity/value object và persistence mapping |
| Ai bảo vệ invariant? | Constructor, factory, domain methods |
| Quy tắc thuộc domain nào? | Business specification và người sở hữu policy |
| Ai gọi behavior? | Call graph và use cases |
| Ai thay đổi cùng behavior? | Commit/PR history |
| Có side effect không? | Repository, event, payment, clock, external API |
| Có nhiều object cùng tham gia? | Domain relationships và use case boundaries |

### 3.1. Ba khả năng đặt behavior

**Đặt trong Customer:** phù hợp nếu quy tắc là intrinsic behavior của một Customer, phụ thuộc chủ yếu vào state của Customer và không cần phối hợp nhiều aggregate.

**Đặt trong MembershipPolicy/Domain Service:** phù hợp nếu policy được quản lý độc lập, cần phối hợp nhiều dữ liệu hoặc áp dụng cho nhiều loại customer/account.

**Giữ trong OrderService/Application Service:** phù hợp nếu method chủ yếu điều phối workflow giữa Order, Customer, Pricing và các port bên ngoài, không sở hữu policy của riêng một entity.

Không chọn vị trí dựa trên số getter đơn thuần.

## 4. Phương án A: Move Method vào Customer

Nếu chính sách discount là behavior của Customer, ta có thể chuyển method:

~~~typescript
class Customer {
  constructor(
    readonly id: string,
    private readonly membership: MembershipLevel,
    private readonly memberSince: Date,
    private readonly lifetimeSpend: number,
    private readonly returnCount: number
  ) {}

  discountRate(asOf: Date): number {
    let rate = 0;

    if (this.membership === "SILVER") {
      rate = 0.05;
    }

    if (this.membership === "GOLD") {
      rate = 0.1;
    }

    const memberYears =
      asOf.getFullYear() - this.memberSince.getFullYear();

    if (memberYears >= 5) {
      rate += 0.02;
    }

    if (this.lifetimeSpend >= 50_000) {
      rate += 0.03;
    }

    if (this.returnCount > 10) {
      rate -= 0.02;
    }

    return Math.max(0, Math.min(rate, 0.2));
  }
}

class OrderService {
  calculateDiscount(
    order: Order,
    customer: Customer,
    asOf: Date
  ): number {
    return customer.discountRate(asOf) * order.subtotal;
  }
}
~~~

Behavior xác định rate nay nằm gần state mà nó sử dụng. OrderService chỉ kết hợp rate với subtotal.

### 4.1. Vì sao truyền asOf thay vì gọi clock bên trong?

Ví dụ ban đầu gọi Date trực tiếp. Điều đó khiến kết quả phụ thuộc thời điểm thực thi và làm test khó ổn định. Truyền thời điểm vào cho phép caller hoặc Clock boundary kiểm soát thời gian.

Đây là một thay đổi về cách cung cấp dependency; phải kiểm tra API và test caller. Không âm thầm thay đổi quy tắc tính năm thành viên nếu domain dùng anniversary date hoặc timezone khác.

### 4.2. Giữ public contract

Nếu caller hiện tại dùng OrderService.calculateDiscount, có thể giữ method làm wrapper trong giai đoạn chuyển:

~~~typescript
class OrderService {
  calculateDiscount(
    order: Order,
    customer: Customer,
    asOf: Date
  ): number {
    return customer.discountRate(asOf) * order.subtotal;
  }
}
~~~

Khi các caller đã chuyển và wrapper không còn cần thiết, xóa ở một bước riêng. Không để hai nơi cùng chứa logic discount.

## 5. Phương án B: Extract MembershipPolicy

Nếu policy có owner độc lập hoặc cần áp dụng cho nhiều loại customer, đưa logic vào policy object:

~~~typescript
interface MembershipPolicy {
  discountRate(customer: Customer, asOf: Date): number;
}

class DefaultMembershipPolicy implements MembershipPolicy {
  discountRate(customer: Customer, asOf: Date): number {
    let rate = 0;

    if (customer.membership === "SILVER") rate = 0.05;
    if (customer.membership === "GOLD") rate = 0.1;

    const years =
      asOf.getFullYear() - customer.memberSince.getFullYear();

    if (years >= 5) rate += 0.02;
    if (customer.lifetimeSpend >= 50_000) rate += 0.03;
    if (customer.returnCount > 10) rate -= 0.02;

    return Math.max(0, Math.min(rate, 0.2));
  }
}
~~~

Đây có thể là lựa chọn tốt nếu:

- policy được thay đổi bởi owner riêng;
- có nhiều loại customer hoặc channel;
- policy phụ thuộc vào campaign/configuration;
- cần version policy hoặc thử nghiệm các rule;
- entity Customer không nên biết chi tiết chương trình khuyến mại.

Nhưng nếu policy chỉ là behavior tự nhiên của Customer, một policy class có thể tạo indirection không cần thiết.

## 6. Phương án C: giữ orchestration trong Application Service

Giả sử quy tắc giá cần kết hợp Customer, Order, Campaign và ShippingQuote. Khi đó application service có thể điều phối:

~~~typescript
class PlaceOrder {
  constructor(
    private readonly membershipPolicy: MembershipPolicy,
    private readonly campaignPolicy: CampaignPolicy,
    private readonly shippingPolicy: ShippingPolicy
  ) {}

  calculateTotal(
    order: Order,
    customer: Customer,
    campaign: Campaign,
    shipping: ShippingQuote,
    asOf: Date
  ): number {
    const memberRate =
      this.membershipPolicy.discountRate(customer, asOf);

    const campaignDiscount =
      this.campaignPolicy.discount(order, campaign);

    const shippingFee =
      this.shippingPolicy.fee(order, shipping);

    return order.subtotal
      - order.subtotal * memberRate
      - campaignDiscount
      + shippingFee;
  }
}
~~~

Ở đây service phối hợp nhiều policy. Việc nó truy cập Customer không tự động là Feature Envy nếu trách nhiệm của nó là điều phối use case. Tuy nhiên, các policy riêng vẫn nên sở hữu quy tắc mà chúng bảo vệ.

## 7. Kiểm chứng behavior trước khi di chuyển

Trước khi refactor, xác định contract:

- BASIC không có base membership discount.
- SILVER và GOLD có rate tương ứng.
- Membership tenure được tính theo quy tắc ngày/tháng/năm đã thống nhất.
- Lifetime spend đạt ngưỡng thì cộng ưu đãi.
- Return count vượt ngưỡng thì giảm ưu đãi.
- Rate không âm và không vượt trần.
- Tổng discount áp dụng đúng trên subtotal.

Ví dụ test cho rate:

~~~typescript
describe("Customer.discountRate", () => {
  const asOf = new Date("2026-06-01T00:00:00Z");

  it("applies the gold membership rate", () => {
    const customer = new Customer(
      "C-1",
      "GOLD",
      new Date("2024-01-01T00:00:00Z"),
      10_000,
      0
    );

    expect(customer.discountRate(asOf)).toBe(0.1);
  });

  it("caps the combined rate", () => {
    const customer = new Customer(
      "C-2",
      "GOLD",
      new Date("2010-01-01T00:00:00Z"),
      100_000,
      0
    );

    expect(customer.discountRate(asOf)).toBeLessThanOrEqual(0.2);
  });
});
~~~

Các expected cần đối chiếu business policy. Nếu tenure được tính theo anniversary thay vì chênh lệch năm calendar, test phải thể hiện boundary chính xác.

### 7.1. Test trước/sau cùng contract

Giữ test ở mức public behavior để có thể chuyển logic từ OrderService sang Customer hoặc MembershipPolicy mà không cần thay đổi ý nghĩa expected.

### 7.2. Test lỗi và boundary

Thêm test cho:

- memberSince ở tương lai hoặc dữ liệu không hợp lệ;
- lifetimeSpend âm nếu domain cấm;
- returnCount âm hoặc vượt giới hạn hợp lệ;
- ngày sát anniversary;
- rounding tiền;
- policy dependency lỗi nếu dùng service.

Không thêm validation tùy tiện nếu domain chưa quy định invariant đó.

## 8. Quy trình Move Method từng bước

~~~mermaid
flowchart TD
  A["Đọc method và contract"] --> B["Xác định data owner và policy owner"]
  B --> C["Viết/kiểm tra behavior tests"]
  C --> D["Chọn Customer, Policy hoặc Application Service"]
  D --> E["Di chuyển logic, giữ wrapper nếu cần"]
  E --> F["Chạy tests và kiểm tra callers"]
  F --> G{"Behavior và dependency đúng?"}
  G -->|Có| H["Chuyển callers và xóa wrapper khi an toàn"]
  G -->|Không| I["Sửa, thu hẹp hoặc rollback"]
  H --> J["Review cohesion và coupling sau thay đổi"]
~~~

### Bước 1 — Đọc toàn bộ behavior

Đọc method, helper, caller, field access, side effect và tests. Ghi rõ output, lỗi và invariant.

### Bước 2 — Xác định owner

Xác định class nào sở hữu dữ liệu và rule. Kiểm tra domain model, team ownership và change history.

### Bước 3 — Chọn destination

- Customer nếu behavior thuộc intrinsic state/invariant.
- MembershipPolicy nếu policy độc lập hoặc phối hợp nhiều entity.
- Application Service nếu chủ yếu điều phối nhiều bước/aggregate.

### Bước 4 — Viết test bảo vệ behavior

Test output, edge cases, errors và side effects. Dùng fixed time hoặc injected clock nếu thời gian ảnh hưởng kết quả.

### Bước 5 — Di chuyển một behavior

Dùng IDE refactoring hoặc thay đổi thủ công có kiểm soát. Tránh đồng thời đổi tên API, thay schema và sửa business rule.

### Bước 6 — Chuyển caller

Cập nhật caller theo từng nhóm. Giữ wrapper tương thích nếu có consumer chưa thể chuyển cùng lúc.

### Bước 7 — Chạy test và review diff

Kiểm tra behavior, dependency direction, public API và serialization. Xác minh method cũ không còn chứa logic trùng.

### Bước 8 — Xóa wrapper/đường cũ

Chỉ xóa khi đã tìm và chuyển hết consumer được hỗ trợ. Nếu API public, dùng deprecation/versioning phù hợp.

### Bước 9 — Đánh giá lại

Xem destination có cohesion tốt hơn không, coupling có giảm không, class mới có thực sự sở hữu behavior không và test có dễ hiểu hơn không.

## 9. Khi nào không nên Move Method?

### 9.1. Application orchestration

Một use case cần đọc Customer, Order, Inventory và Payment để phối hợp workflow. Method có thể truy cập nhiều object nhưng trách nhiệm của nó là điều phối. Chuyển toàn bộ vào Customer sẽ khiến Customer biết quá nhiều collaborator.

### 9.2. DTO mapping và presentation

Presenter có thể đọc nhiều field để tạo response hoặc view model. Đây là trách nhiệm chuyển đổi/trình bày, không nhất thiết thuộc entity nguồn.

### 9.3. Cross-aggregate policy

Một rule liên quan nhiều aggregate có thể thuộc domain service/policy thay vì một entity duy nhất. Đưa rule vào một aggregate có thể tạo dependency hoặc làm sai ownership.

### 9.4. Behavior chỉ là query đơn giản

Một method đọc một vài property để hiển thị có thể không đủ quan trọng để di chuyển. Chi phí abstraction có thể lớn hơn lợi ích.

### 9.5. Destination không có dữ liệu cần thiết

Nếu di chuyển method khiến Customer phải nhận nhiều tham số từ Order, Campaign và Shipping, có thể đã chọn sai owner. Hãy xem xét policy object hoặc giữ orchestration.

## 10. Các rủi ro và trade-offs

| Rủi ro | Vì sao xảy ra | Cách kiểm soát |
| --- | --- | --- |
| Customer trở thành God Object | Chuyển mọi rule liên quan customer vào entity | Chỉ chuyển behavior thuộc invariant/ownership của entity |
| Policy phụ thuộc nhiều aggregate | Move vào một entity tạo coupling mới | Dùng domain policy/service có contract rõ |
| Public API bị phá | Xóa method cũ ngay | Wrapper/deprecation và consumer inventory |
| Behavior đổi âm thầm | Di chuyển đồng thời sửa công thức | Tách bug fix khỏi refactor, test expected |
| Time-dependent result | Gọi clock trực tiếp | Inject clock hoặc truyền instant |
| Persistence mapping thay đổi | Serialize entity trực tiếp | Giữ DTO/mapper và contract tests |
| Logic bị duplicate | Copy method sang destination nhưng không xóa cũ | Chuyển caller và loại đường cũ có kiểm soát |
| Test khóa implementation | Spy private helper | Test public behavior và side effects có ý nghĩa |

### 10.1. Cohesion tăng nhưng coupling cũng có thể tăng

Sau Move Method, Customer có thể cohesive hơn vì giữ behavior gắn với state. Nhưng nếu Customer phải gọi CampaignService, Repository và PaymentGateway, entity đã bị kéo vào infrastructure.

Đánh giá cả hai chiều: behavior có gần data owner hơn không, và destination có thêm dependency không phù hợp không?

### 10.2. Encapsulation không có nghĩa giấu mọi getter

Không phải mọi getter đều là smell. Getter có thể là public contract cần thiết. Mục tiêu là tránh để caller tự tái tạo một quy tắc phức tạp từ nhiều field, khiến invariant bị phân tán.

## 11. Đánh giá trước và sau refactoring

| Tiêu chí | Trước | Sau cần quan sát |
| --- | --- | --- |
| Data access | Method đọc nhiều Customer fields | Rule được đặt gần owner phù hợp |
| Change reasons | Membership changes sửa OrderService | Policy changes tác động đúng owner |
| Caller knowledge | Caller biết cách tính rate | Caller yêu cầu behavior qua contract |
| Tests | Test phụ thuộc OrderService internals | Test policy và use case qua behavior |
| Cohesion | Rule Customer nằm ngoài Customer | Destination có trách nhiệm rõ |
| Coupling | OrderService biết chi tiết membership | Dependency có hướng và phạm vi phù hợp |
| Compatibility | Method public cũ | Wrapper/migration nếu cần |
| Metrics | Field access/complexity ở source | Đánh giá toàn module, tránh chỉ chuyển metric |

Không cần mọi metric giảm. Thành công là ownership rõ hơn, behavior dễ kiểm chứng và thay đổi policy ít ảnh hưởng thành phần không liên quan.

## 12. Checklist review Move Method

- Method đang đọc dữ liệu của object nào nhiều nhất?
- Dữ liệu đó có thuộc cùng một invariant hoặc policy?
- Destination có thực sự sở hữu behavior không?
- Method có phải orchestration hoặc presentation mapping?
- Rule có liên quan nhiều aggregate và cần domain service?
- Destination có phải nhận quá nhiều tham số/dependency mới?
- Public contract và consumer có được giữ?
- Test có expected độc lập và bao phủ boundary?
- Clock, randomness và side effect có được kiểm soát?
- Serialization/ORM mapping có bị ảnh hưởng?
- Logic cũ có bị duplicate sau khi chuyển?
- Cohesion tăng mà coupling không tạo vấn đề mới?
- Có kế hoạch xóa wrapper và review compatibility?

## 13. Bài tập tình huống

### Bài A — Feature Envy rõ

OrderService đọc membership, memberSince, lifetimeSpend và returnCount để tính discount.

**Hướng phân tích:** Nếu đây là invariant/policy của Customer, Move Method vào Customer là hợp lý. Nếu policy có owner độc lập hoặc nhiều loại customer, chọn MembershipPolicy.

### Bài B — Presenter đọc nhiều field

CustomerPresenter đọc name, address, tier và status để tạo response.

**Hướng phân tích:** Đây có thể là presentation mapping hợp lệ. Không chuyển presenter vào Customer chỉ vì số getter nhiều.

### Bài C — Use case điều phối nhiều aggregate

PlaceOrder đọc Customer, Inventory, Order và Payment để điều phối.

**Hướng phân tích:** Giữ orchestration ở application service; di chuyển từng policy intrinsic về owner tương ứng.

### Bài D — Method cần nhiều tham số sau khi Move

Sau khi chuyển discount method vào Customer, nó cần Campaign, Coupon, Region và ShippingQuote.

**Hướng phân tích:** Có thể policy không thuộc riêng Customer. Xem xét domain service/policy hoặc tách phần intrinsic và phần cross-aggregate.

### Bài E — Chuyển behavior làm Customer phụ thuộc repository

Method mới gọi CustomerRepository để tải lịch sử giao dịch.

**Hướng phân tích:** Entity không nên tự truy cập persistence nếu kiến trúc không cho phép. Nạp dữ liệu qua use case hoặc domain service rồi truyền input cần thiết.

### Bài F — Chuyển method nhưng giữ bản cũ

Nhóm copy method vào Customer nhưng OrderService vẫn giữ công thức cũ.

**Hướng phân tích:** Đây là duplication mới. Chuyển caller, thêm wrapper nếu cần và xóa logic cũ sau khi xác nhận consumer.

### Bài G — Rounding thay đổi

Trong lúc Move Method, developer đổi thứ tự làm tròn discount.

**Hướng phân tích:** Đây là behavior change. Tách thành bug fix/feature change hoặc xác nhận rõ contract; thêm tests boundary cho rounding.

### Bài H — Customer có nhiều policy độc lập

Customer bắt đầu chứa loyalty, credit risk, communication preference và fraud score methods.

**Hướng phân tích:** Không gom mọi behavior có dữ liệu Customer vào entity. Xem owner, lifecycle và policy boundary; có thể dùng domain services riêng.

### Bài I — Getter nhiều nhưng rule đơn giản

Một method đọc Customer.name và Customer.email để tạo greeting.

**Hướng phân tích:** Số getter không đủ kết luận Feature Envy. Đây có thể là formatting/presentation responsibility; giữ ở presenter nếu đó là owner đúng.

### Bài J — Chưa có test

Discount logic không có tests và business rule chỉ nằm trong code.

**Hướng phân tích:** Xác minh rule với domain owner, viết characterization/contract tests và làm rõ boundary trước khi di chuyển.

## Kết luận

Feature Envy là dấu hiệu một method có thể đang sống xa dữ liệu và quy tắc mà nó phục vụ. Move Method hữu ích khi ownership rõ: behavior chủ yếu dùng state/invariant của object khác và thay đổi cùng lifecycle của object đó.

Đừng di chuyển chỉ vì đếm được nhiều getter. Phân biệt entity behavior với application orchestration, DTO mapping và cross-aggregate policy. Bảo vệ contract bằng tests, chuyển caller theo bước nhỏ, giữ compatibility khi cần và đánh giá cả cohesion lẫn coupling sau thay đổi.

**Di chuyển behavior đúng chỗ là làm rõ ai sở hữu quy tắc và dữ liệu, để thay đổi ở một policy ít kéo theo những thành phần không liên quan.**
