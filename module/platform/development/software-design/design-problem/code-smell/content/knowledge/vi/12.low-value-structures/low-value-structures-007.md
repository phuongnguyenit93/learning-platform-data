# Phân biệt Lazy Element với Middle Man và Speculative Generality

Trong một codebase, một lớp chỉ có một phương thức, một facade chuyển tiếp gần như mọi lời gọi, và một hệ thống interface–factory chưa có trường hợp mở rộng thực tế đều có thể trông “thừa”. Tuy nhiên, chúng không mắc cùng một vấn đề. **Lazy Element** hỏi liệu thành phần nhỏ có tạo ra giá trị đủ để tồn tại; **Middle Man** hỏi liệu tầng trung gian có làm gì ngoài chuyển tiếp; còn **Speculative Generality** hỏi liệu thiết kế có đang trả chi phí cho một khả năng mở rộng mới chỉ được *đoán rằng* sẽ cần.

Bài học thuộc chương **Cấu trúc ít giá trị** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trong module này, người học nhận diện những code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring thích hợp thay vì sửa máy móc. Ba smell ở bài này đặc biệt dễ bị xử lý quá tay: xóa một lớp mỏng có thể làm lộ chi tiết lưu trữ; bỏ một facade có thể phá hợp đồng công khai; loại interface có thể khiến test hoặc khả năng thay thế adapter trở nên khó hơn.

Sau bài học, bạn có thể:

1. Nêu **đặc trưng và nguyên nhân** của ba smell: Lazy Element, Middle Man, Speculative Generality.
2. Phân loại một cấu trúc đáng nghi bằng **hành vi thực tế, lý do tồn tại và nhu cầu thay đổi**, không dựa đơn thuần vào số dòng, số lớp hay số phương thức.
3. Phân biệt **ủy quyền thừa** với facade/adapter/application service đang giữ một ranh giới cần thiết.
4. Xác định khi nào **Inline Function/Method, Inline Class, Remove Middle Man, Collapse Hierarchy hoặc Remove Dead Code** là phù hợp.
5. Bảo toàn hợp đồng API, side effect, dependency direction và khả năng kiểm thử khi đơn giản hóa thiết kế.

## 1. Ba smell trong một bảng so sánh

| Smell | Câu hỏi chẩn đoán chính | Dấu hiệu điển hình | Rủi ro chính |
| --- | --- | --- | --- |
| **Lazy Element** | Thành phần này có **một ý nghĩa hoặc trách nhiệm đủ giá trị** để tồn tại riêng không? | Class/function quá mỏng, chỉ dùng một lần, không đóng gói invariant hoặc tên hữu ích | Tăng số nơi phải mở và bảo trì để hiểu một việc rất nhỏ |
| **Middle Man** | Phần lớn công việc của đối tượng có chỉ là **ủy quyền cho đối tượng khác** không? | Nhiều phương thức `a() { return delegate.a(); }`, không thêm chính sách hay hợp đồng | Chuỗi chuyển tiếp dài, coupling và điều hướng không cần thiết |
| **Speculative Generality** | Abstraction này có phục vụ **nhu cầu hiện hữu đã chứng minh** hay chỉ dự đoán tương lai? | Interface, hierarchy, hook, registry, factory, flag/config cho biến thể chưa tồn tại | Chi phí cấu hình, nhận thức và migration mà không tạo giá trị hiện tại |

Ba smell có thể cùng xuất hiện trong một vùng code. Ví dụ một `DiscountFacade` chỉ chuyển tiếp tới `DiscountEngine`, còn engine được dựng quanh registry cho “hàng chục chính sách tương lai” nhưng hiện có một công thức. `DiscountFacade` có thể là **Middle Man**, một wrapper nhỏ là **Lazy Element**, và registry/hierarchy có thể là **Speculative Generality**. Nhưng **mỗi kết luận phải được xác minh riêng**.

### 1.1. Không có ngưỡng số dòng tuyệt đối

Một `CustomerId` chỉ mười dòng nhưng từ chối ID không hợp lệ và ngăn truyền nhầm `InvoiceId` có thể rất giá trị. Một `PaymentGateway` chỉ khai báo hai method nhưng tách miền khỏi nhà cung cấp thanh toán cũng có thể cần thiết. Ngược lại, một lớp dài trăm dòng chỉ lặp việc chuyển tiếp lời gọi vẫn có thể là Middle Man.

**Smell là tín hiệu chẩn đoán, không phải verdict:** đánh giá theo trách nhiệm, ngữ nghĩa, người sở hữu, hợp đồng và chi phí thay đổi. Việc code “mỏng” hoặc “nhiều lớp” không tự chứng minh thiết kế xấu.

## 2. Lazy Element: quá ít giá trị để trả chi phí một tầng riêng

**Lazy Element** mô tả một class, function hoặc thành phần nhỏ mà sự tồn tại riêng **không thêm đủ ý nghĩa**, chẳng hạn nó không giữ invariant, không gói một chính sách, không che chi tiết, không được tái sử dụng có ý nghĩa và không đại diện cho một điểm mở rộng thật.

### 2.1. Ví dụ: wrapper chỉ lặp lại phép định dạng

Giả sử formatter đã có một hàm thuần được dùng trong cùng module:

~~~typescript
function formatAmountVnd(amountVnd: number): string {
  return amountVnd.toLocaleString("vi-VN") + " VND";
}

class AmountLabel {
  constructor(private readonly amountVnd: number) {}

  text(): string {
    return formatAmountVnd(this.amountVnd);
  }
}

const label = new AmountLabel(250_000).text();
~~~

Nếu `AmountLabel` chỉ được tạo ở một nơi để gọi `text()`, không bảo vệ bất biến và không là public API hoặc component framework yêu cầu, sự tồn tại của nó có thể khiến người đọc phải điều hướng qua thêm một lớp mà không nhận được nhiều giá trị. Một phương án:

~~~typescript
function formatAmountVnd(amountVnd: number): string {
  return amountVnd.toLocaleString("vi-VN") + " VND";
}

const label = formatAmountVnd(250_000);
~~~

Đây là ví dụ **Inline Class / thay wrapper bằng hành vi gốc**. Bảo toàn chính sách định dạng, đầu ra và ý nghĩa tại nơi gọi. Trong hệ thống thực, `toLocaleString` phụ thuộc locale và môi trường quốc tế hóa; nếu yêu cầu đòi định dạng ổn định theo hợp đồng, hãy cấu hình và test phần formatter. Refactor wrapper **không phải lý do thay đổi chính sách biểu diễn tiền**.

### 2.2. Khi một hàm nhỏ vẫn đáng tồn tại

~~~typescript
function isEligibleForGoldDiscount(customer: Customer): boolean {
  return (
    customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500
  );
}
~~~

Hàm chỉ vài dòng nhưng có thể là **một khái niệm nghiệp vụ** với người sở hữu, test và khả năng thay đổi riêng. Tên `isEligibleForGoldDiscount` truyền tải ý định mà câu điều kiện thô không làm được. Inline nó vào năm nơi có thể khiến **Duplicate Code** và nguy cơ **Shotgun Surgery** xuất hiện.

Tương tự, những lớp nhỏ vẫn có giá trị khi chúng:

- Bảo vệ một **bất biến**, ví dụ `MoneyVnd` chỉ cho phép số nguyên VND hợp lệ.
- Định danh một **khái niệm miền** và ngăn nhầm với kiểu tương tự.
- Cung cấp một **hợp đồng công khai ổn định** hoặc cấu trúc framework bắt buộc.
- Giữ một **điểm kiểm thử hoặc thay thế dependency** có nhu cầu hiện tại.
- Che một chi tiết sẽ làm client phụ thuộc không phù hợp nếu inlined.

Đừng coi mọi wrapper là Lazy Element. Một wrapper có logging, kiểm soát quyền, cache, đo lường hay policy quan trọng cần được xem xét theo **hành vi thực tế**, kể cả khi source code của nó rất ngắn.

### 2.3. Tiêu chí đề xuất Inline Function/Class

Hỏi xem sau khi bỏ thành phần, **người gọi có dễ hiểu hơn không** và **quy tắc nào có bị nhân bản không**. Nếu class chỉ có một công việc mỏng nhưng hàng trăm caller, việc xóa nó có thể làm tăng số nơi cần sửa khi định dạng thay đổi. Hãy cân nhắc **fan-in**, phạm vi API và quyền sở hữu trước khi inline.

Một ví dụ hàm có thể inline:

~~~typescript
function double(x: number): number {
  return x * 2;
}

const itemCount = double(selectedCount);
~~~

Không nên xóa hàm chỉ vì đơn giản. Nếu `double` đại diện cho một phép biến đổi bắt buộc theo giao thức, giữ tên cụ thể có thể hữu ích; nếu chỉ được dùng một lần để tăng số lượng chọn và tên `double` không tăng thông tin, `selectedCount * 2` có thể dễ đọc hơn. Kết luận phụ thuộc vào **ý nghĩa tại nơi gọi**.

## 3. Middle Man: tầng trung gian chủ yếu chuyển tiếp

**Middle Man** là một class hoặc đối tượng có nhiều hành vi chỉ **chuyển lời gọi đến collaborator** mà gần như không bổ sung chính sách, chuyển đổi, orchestration hoặc hợp đồng độc lập. Vấn đề không chỉ là nó mỏng, mà là nó làm người đọc phải đi qua **một tầng ủy quyền ít giá trị** để đến nơi có hành vi thật.

### 3.1. Ví dụ: nhiều phương thức chuyển tiếp giống hệt nhau

~~~typescript
type OrderSummary = {
  orderId: string;
  totalVnd: number;
};

interface OrderQuery {
  findSummary(orderId: string): Promise<OrderSummary | null>;
  listByCustomer(customerId: string): Promise<OrderSummary[]>;
}

class OrderLookupManager {
  constructor(private readonly query: OrderQuery) {}

  findSummary(orderId: string): Promise<OrderSummary | null> {
    return this.query.findSummary(orderId);
  }

  listByCustomer(customerId: string): Promise<OrderSummary[]> {
    return this.query.listByCustomer(customerId);
  }
}

async function showOrder(
  manager: OrderLookupManager,
  orderId: string
) {
  return manager.findSummary(orderId);
}
~~~

Ở ví dụ này, `OrderLookupManager` chỉ sao chép chữ ký và chuyển tiếp trực tiếp. Nếu nó không đóng vai trò **public API, authorization boundary, caching, tracing, audit, compatibility adapter hoặc dependency boundary**, việc giữ lớp có thể chỉ làm call path dài:

~~~text
showOrder -> OrderLookupManager -> OrderQuery -> dữ liệu
~~~

Nếu các ranh giới được xác minh là không cần thiết, có thể cho nơi gọi phụ thuộc vào `OrderQuery` trực tiếp:

~~~typescript
async function showOrder(
  orderQuery: OrderQuery,
  orderId: string
): Promise<OrderSummary | null> {
  return orderQuery.findSummary(orderId);
}
~~~

Luồng trở thành `showOrder → OrderQuery`. Đó là hướng **Remove Middle Man**. Không cần xoá `OrderQuery`: interface này có thể vẫn đang tách consumer khỏi một repository/transport cụ thể và có test doubles đang sử dụng.

### 3.2. Middle Man khác Lazy Element như thế nào?

Một thành phần **Lazy Element** có thể tự làm chút công việc nhưng công việc đó không đủ để biện minh cho một abstraction riêng. **Middle Man** có dấu hiệu riêng: **phần lớn phương thức đều ủy quyền** sang nơi khác. Chẳng hạn:

| Quan sát | Lazy Element? | Middle Man? | Ghi chú |
| --- | --- | --- | --- |
| `class WelcomeText { render() { return "Hello"; } }` chỉ dùng một lần | Có thể | Không nhất thiết | Nó tự tạo chuỗi, không chuyển tiếp |
| `class CustomerAccess { get(id) { return repo.get(id); } }` | Có thể | Có thể | Ủy quyền; phải hỏi có che ranh giới cần thiết không |
| `class CheckoutService` gọi pricing, inventory, orders và receipts theo thứ tự | Không kết luận | Không kết luận | Đây có thể là **orchestrator** của một use case |
| `class ApiAdapter` đổi key JSON, lỗi và version sang domain | Không kết luận | Thường không | Có **chuyển đổi hợp đồng thực**, dù ít dòng |

Đừng gộp các nhãn thành “nhiều tầng là xấu”. Một adapter có thể trông giống ủy quyền nhưng đang **biến đổi ngữ nghĩa dữ liệu hoặc bảo vệ khả năng thay thế**. Cần đọc hành vi và hợp đồng của từng tầng.

### 3.3. Khi chuyển tiếp là chủ đích hợp lý

~~~typescript
class AuthorizedOrderQuery {
  constructor(
    private readonly query: OrderQuery,
    private readonly permissions: PermissionPolicy
  ) {}

  async findSummary(
    actorId: string,
    orderId: string
  ): Promise<OrderSummary | null> {
    await this.permissions.requireCanReadOrder(actorId, orderId);
    return this.query.findSummary(orderId);
  }
}
~~~

Đây là đoạn minh họa; `PermissionPolicy` đại diện một dependency đã được hệ thống định nghĩa. Lớp chuyển tiếp tới `OrderQuery` **sau khi kiểm tra quyền**. Bỏ lớp mà không giữ kiểm tra quyền có thể là **lỗi bảo mật**, không phải refactoring an toàn.

Một tầng trung gian cũng có thể có giá trị nếu làm đúng một việc quan trọng như **giao dịch, idempotency, chuyển đổi schema, retry có chính sách, logging/audit theo yêu cầu, chống phụ thuộc vòng**. Giá trị phải được chứng minh từ hợp đồng, không thể suy ra chỉ từ tên `Facade` hay `Manager`.

## 4. Speculative Generality: dựng trước khả năng mở rộng chưa có nhu cầu

**Speculative Generality** xuất hiện khi code thêm tầng trừu tượng, hook, hierarchy hoặc tùy chọn để hỗ trợ *những trường hợp tương lai tưởng tượng*, trong khi các biến thể đó **chưa có bằng chứng hoặc kế hoạch đủ cụ thể**. Nó thường biểu hiện bằng interface chỉ có một implementation, base class rỗng, factory tạo đúng một loại, registry chưa có plugin hoặc tham số chưa bao giờ được dùng.

Điểm cốt lõi không phải “có interface là smell”, mà là **chi phí duy trì một điểm mở rộng không phục vụ yêu cầu có thật**.

### 4.1. Ví dụ: một quy tắc giảm giá bị bọc qua nhiều tầng

Giả sử ứng dụng hiện chỉ có chính sách GOLD cố định ở một use case. Code được thiết kế như thể sắp hỗ trợ hàng chục loại engine:

~~~typescript
type Customer = {
  tier: "STANDARD" | "GOLD";
};

interface DiscountRule {
  apply(subtotalVnd: number, customer: Customer): number;
}

class GoldDiscountRule implements DiscountRule {
  apply(subtotalVnd: number, customer: Customer): number {
    return customer.tier === "GOLD"
      ? Math.round(subtotalVnd * 0.9)
      : subtotalVnd;
  }
}

interface DiscountRuleFactory {
  create(): DiscountRule;
}

class DefaultDiscountRuleFactory implements DiscountRuleFactory {
  create(): DiscountRule {
    return new GoldDiscountRule();
  }
}

class DiscountEngine {
  constructor(private readonly factory: DiscountRuleFactory) {}

  calculate(subtotalVnd: number, customer: Customer): number {
    return this.factory.create().apply(subtotalVnd, customer);
  }
}
~~~

Nếu không có plugin, nhiều chính sách, cấu hình runtime, test doubles hoặc dependency boundary thật, cấu trúc `rule → factory → engine` khiến người đọc phải mở bốn thành phần để hiểu **một phép giảm 10%**. Nó có thể là **Speculative Generality**.

### 4.2. Một phương án phù hợp với nhu cầu hiện tại

~~~typescript
type Customer = {
  tier: "STANDARD" | "GOLD";
};

function calculateDiscountedSubtotalVnd(
  subtotalVnd: number,
  customer: Customer
): number {
  return customer.tier === "GOLD"
    ? Math.round(subtotalVnd * 0.9)
    : subtotalVnd;
}
~~~

Lúc này người đọc thấy ngay quy tắc. Nếu sau đó có **hai chính sách thật sự khác nhau** theo kênh, thời điểm hoặc loại khách, có thể tái đánh giá interface hoặc policy abstraction với **test và contract dựa trên nhu cầu đã xuất hiện**.

Không nên “đơn giản hóa” bằng cách đưa hàm tính giá vào một service khổng lồ nếu điều đó làm tăng **Large Class**. Có thể giữ nó ở module pricing riêng, cho dù module chỉ có một hàm thuần.

### 4.3. Ví dụ “hook phòng xa” chưa từng được dùng

~~~typescript
abstract class AbstractReportGenerator {
  protected beforeGenerate(): void {
    // Dự phòng cho plugin tương lai.
  }

  abstract generate(data: ReportData): ReportDocument;

  protected afterGenerate(): void {
    // Dự phòng cho plugin tương lai.
  }
}
~~~

Nếu dự án chỉ có một report generator, các hook không được override, không có hợp đồng mở rộng được yêu cầu, hierarchy này có thể không giúp ích. Cân nhắc **Collapse Hierarchy** hoặc đưa logic về class/hàm trực tiếp. Nhưng nếu đây là **extension API của một framework** với plugin bên ngoài đã được công bố, việc hook chưa có override trong repository **không chứng minh nó không dùng**.

### 4.4. YAGNI không phải cấm chuẩn bị cho tương lai

**YAGNI (You Aren't Gonna Need It)** khuyên tránh chi trả sớm cho các khả năng chưa có nhu cầu. Nó không cấm xây dựng **điểm thay thế đã có nguyên nhân hiện tại**: nhiều cổng thanh toán, DB adapter cần fake trong test, plugin contract đã xuất bản, framework tích hợp hoặc yêu cầu tuân thủ security.

Một khả năng chưa được dùng hôm nay nhưng đã có **hợp đồng công khai, lịch triển khai, consumer và quyết định kiến trúc** vẫn có thể biện minh. Câu hỏi nên là: **bằng chứng, chi phí trì hoãn và chi phí duy trì** của abstraction này ra sao?

## 5. Ba smell trong cùng một sơ đồ: đừng chẩn đoán bằng hình dạng

~~~mermaid
flowchart TD
  CLIENT["Client: gọi tính ưu đãi"] --> FACADE["DiscountFacade"]
  FACADE --> ENGINE["DiscountEngine"]
  ENGINE --> FACTORY["DiscountRuleFactory"]
  FACTORY --> RULE["GoldDiscountRule"]
  RULE --> VALUE["Tính 10% khi GOLD"]
~~~

Sơ đồ này có thể chứa nhiều dấu hiệu:

- `DiscountFacade` **có thể** là Middle Man nếu các method chỉ chuyển tiếp, không giữ API ổn định hoặc quy tắc riêng.
- `DefaultDiscountRuleFactory` **có thể** là Lazy Element nếu chỉ trả `new GoldDiscountRule()`, không bảo vệ điểm biến thiên có thật.
- `DiscountRuleFactory` và `DiscountEngine` **có thể** phản ánh Speculative Generality nếu được tạo cho plugin chưa có.

Nhưng sơ đồ **không thể tự chứng minh smell**: nếu facade là API đối tác, factory cần để tạo rule theo tenant thực tế, và engine quản lý version/transaction thì những thành phần này có thể đang giữ trách nhiệm hữu ích.

### 5.1. Phép thử ba câu hỏi

1. **Lazy Element:** “Nếu xóa/inline thành phần này, ta mất giá trị nào ngoài tên và một file?”
2. **Middle Man:** “Nó có chủ yếu chuyển lời gọi cho một đối tượng khác không; nếu cho caller dùng collaborator trực tiếp thì ranh giới nào bị lộ?”
3. **Speculative Generality:** “Những biến thể, extension point hoặc abstraction này đang phục vụ yêu cầu **nào có thật**, được kiểm chứng ở đâu?”

Một thành phần có thể thỏa hai câu hỏi. Khi đó hãy báo cáo **nhiều dấu hiệu với bằng chứng riêng**, không cố ép chỉ một nhãn.

## 6. Phân biệt với facade, adapter, domain value object và orchestrator

Các cấu trúc hợp pháp dưới đây có thể trông rất mỏng nhưng mang giá trị vượt số dòng:

| Cấu trúc | Giá trị có thể có | Khi nào vẫn đáng điều tra? |
| --- | --- | --- |
| **Facade** | Giấu subsystem phức tạp, cung cấp API ổn định và giảm số dependency cho client | Chỉ lặp API của một collaborator mà không có contract riêng |
| **Adapter** | Chuyển giao thức, schema, ngoại lệ, đơn vị hoặc interface | Không chuyển đổi gì, chỉ nhân đôi chữ ký trong cùng tầng |
| **Application service / orchestrator** | Điều phối use case và thứ tự side effect | Tự ôm quá nhiều chính sách hoặc chỉ forward một lời gọi không thêm giá trị |
| **Repository port/interface** | Tách domain/use case khỏi DB/transport, cho phép test substitution | Đặt interface cho mọi class dù không có boundary hoặc lý do thay thế |
| **Value object** | Bảo vệ invariant, ý nghĩa và tránh nhầm primitive | Chỉ bọc một primitive không khác ngữ nghĩa và tăng chi phí không cần thiết |
| **Compatibility wrapper** | Giữ hợp đồng cho client cũ khi đang migration | Không có consumer, không có kế hoạch deprecation và tồn tại vô thời hạn |
| **Decorator** | Thêm cache, logging, tracing, authorization, retry/idempotency | Chỉ truyền tiếp, hoặc thêm side effect mà client không biết |
| **Composition root** | Lắp ghép nhiều dependency cho ứng dụng | Gánh cả quy tắc nghiệp vụ thay vì chỉ wiring |

**Một lớp có nhiều delegate method cũng không mặc nhiên là Middle Man.** Nếu nó cung cấp facade ổn định cho nhiều hệ thống, việc client không cần biết cấu trúc dưới tầng là giá trị thiết kế. Phải xem việc bỏ facade có khiến các client **phụ thuộc chi tiết bên dưới** và bị ảnh hưởng khi subsystem thay đổi không.

## 7. Khi nào xóa một tầng làm thiết kế tệ hơn?

### 7.1. Lộ dependency kỹ thuật vào miền

Giả sử `OrderRepository` là port do tầng ứng dụng sở hữu, còn `PostgresOrderRepository` là adapter kỹ thuật. Nếu bỏ port chỉ vì nó có hai method và một implementation, service có thể phụ thuộc thẳng vào client SQL. Khi đổi database, thay công nghệ test hay chạy offline, phạm vi thay đổi có thể tăng.

~~~typescript
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}
}
~~~

Ví dụ là phác thảo hợp đồng; các kiểu `Order` và implementation repository thuộc hệ thống thực. Interface ngắn có thể là một **ranh giới dependency đã có nhu cầu**, không phải Speculative Generality chỉ vì số implementation hiện tại bằng một.

### 7.2. Bỏ qua xác thực và kiểm tra quyền

Một wrapper che `repository.save()` nhưng trước đó gọi `authorizeWrite()`, kiểm tra state transition hoặc ghi audit có thể đại diện cho một **policy boundary**. Thay mọi call site bằng `repository.save()` trực tiếp có thể bỏ qua quyền hoặc bất biến.

### 7.3. Thay đổi API công khai

Khi `LegacyPricingFacade.quote()` được một package hoặc client khác import, xóa facade là một thay đổi hợp đồng. Cách an toàn hơn có thể là giữ adapter chuyển tiếp trong giai đoạn migration, kèm deprecation và consumer test. Lúc đó có thể biết facade **hiện vẫn có giá trị tương thích** dù các method của nó chỉ forward.

### 7.4. Làm mất ranh giới transaction và side effect

~~~typescript
class CheckoutCoordinator {
  constructor(
    private readonly inventory: Inventory,
    private readonly orders: OrderStore
  ) {}

  async checkout(lines: OrderLine[]): Promise<string> {
    await this.inventory.reserve(lines);
    return this.orders.save(lines);
  }
}
~~~

Class chỉ vài dòng, nhưng đang **điều phối thứ tự thao tác** có ý nghĩa. Việc loại bỏ nó đòi hỏi xác minh ai tiếp quản use case, lỗi reserve/save sẽ xử lý ra sao, có transaction/compensation nào liên quan không. Đây chưa đủ bằng chứng gọi Lazy Element hay Middle Man.

Trong code thật, phải thiết kế cho failure, idempotency và nhất quán dữ liệu; ví dụ chỉ minh họa **rủi ro mất ranh giới điều phối**, không hàm ý sequence hai bước tự nó giải quyết transaction phân tán.

## 8. Một quy trình chẩn đoán dựa trên bằng chứng

Thay vì đánh dấu mọi interface có một implementation hoặc class 5 dòng là smell, hãy làm theo các bước:

### Bước 1 — Xác định vai trò và người sử dụng

Ghi tên thành phần, public methods, nơi tạo, nơi gọi, các đối tượng nó phụ thuộc và vị trí trong kiến trúc. Đọc **mã gọi thật**, không chỉ file định nghĩa.

### Bước 2 — Kiểm tra giá trị mà thành phần thêm vào

Nó có giữ invariant, chuyển đổi dữ liệu, kiểm tra quyền, chọn policy, điều phối side effect, quản lý lỗi, ổn định API, hoặc cung cấp điểm thay thế hợp lệ không? Hãy nêu **hành vi cụ thể**, tránh câu chung “để tách lớp”.

### Bước 3 — Phân loại nghi vấn

- Chủ yếu là thành phần rất mỏng và không đóng góp một khái niệm/hợp đồng? **Lazy Element**.
- Phần lớn hành vi chỉ chuyển tiếp một collaborator? **Middle Man**.
- Có abstraction, factory, hook, hierarchy cho biến thể chưa hề xuất hiện? **Speculative Generality**.

Nếu có nhiều tín hiệu, ghi cả hai hoặc ba; nếu không đủ bằng chứng về client ngoài repository hay lý do kiến trúc, ghi **chưa kết luận**.

### Bước 4 — Xem lịch sử và yêu cầu thay đổi

Đọc các PR liên quan: thành phần được thêm vì requirement nào, từng dùng để thay thế adapter hoặc hỗ trợ migration chưa, có đang được client ngoài repository sử dụng không? Sự vắng mặt của nhiều implementation trong một repo **không chứng minh** không có consumer bên ngoài.

### Bước 5 — Thử mô phỏng thay đổi trong tương lai gần

Hỏi: nếu đổi cách lưu đơn, format JSON, chính sách giá hoặc cơ chế auth, có phải sửa ít hay nhiều nơi hơn khi giữ/loại tầng này? Một abstraction tốt cô lập biến động **có căn cứ**. Một abstraction thừa làm nhiều file phải sửa cho một biến thể chưa tồn tại.

### Bước 6 — Chọn refactoring nhỏ, bảo vệ hành vi

Viết test phù hợp, thay từng ranh giới, chạy typecheck/build và test liên quan. Không đổi public contract, sequence IO, lỗi hoặc transaction chỉ vì muốn ít class hơn.

### Bước 7 — Đánh giá kết quả

Người đọc có phải mở ít file hơn để hiểu một use case? Có giảm lớp trung gian, chi phí wiring hoặc setup test mà không tăng coupling không? Ranh giới domain với infrastructure và hợp đồng bên ngoài còn được bảo vệ không?

## 9. Dùng chỉ số nhưng không biến thành ngưỡng máy móc

| Dấu hiệu định lượng | Hỗ trợ đánh giá | Giới hạn cần nhớ |
| --- | --- | --- |
| Số dòng / số method của một class | Gợi ý tìm Lazy Element | Một value object nhỏ vẫn có giá trị lớn |
| Tỷ lệ method chỉ delegate | Gợi ý tìm Middle Man | Facade, decorator và compatibility layer cũng có delegation |
| Độ sâu chuỗi gọi | Phát hiện đường đi phải qua nhiều wrapper | Độ sâu có thể phản ánh các ranh giới hữu ích |
| Số implementation của interface | Gợi ý xem nhu cầu biến thể của Speculative Generality | Một port có một adapter vẫn có thể là abstraction đúng |
| Số hook không được override / tham số không dùng | Gợi ý cấu trúc dự phòng | Có thể là plugin contract đã publish |
| Fan-in / call sites | Ước lượng chi phí migration nếu xóa tầng | Ít caller không đồng nghĩa vô giá trị |
| Code churn / lịch sử thay đổi | Tìm abstraction hay bị sửa mà không mang lợi ích | Component ổn định ít đổi cũng có thể đang làm việc tốt |
| Số mock và cấu hình cho một test | Tìm wiring quá mức | Integration test cố ý cần nhiều dependency |

Không áp dụng quy tắc “một implementation ⇒ xóa interface” hoặc “hơn 70% delegate ⇒ Middle Man chắc chắn”. Đó có thể là **bộ lọc tìm ứng viên**, còn kết luận cần dựa trên ngữ cảnh.

## 10. Chọn kỹ thuật refactoring theo nguyên nhân

| Kết luận sau điều tra | Kỹ thuật cân nhắc | Cẩn trọng |
| --- | --- | --- |
| Function chỉ bọc một biểu thức, tên không thêm thông tin | **Inline Function/Method** | Đừng nhân bản quy tắc nghiệp vụ hoặc làm caller khó đọc |
| Class rất mỏng, không invariant/hợp đồng riêng | **Inline Class** hoặc chuyển hành vi vào nơi sử dụng hợp lý | Tránh biến class nhận logic thành Large Class |
| Lớp có các method chủ yếu pass-through không có ranh giới cần giữ | **Remove Middle Man** | Không bỏ auth, validation, caching, audit hoặc public API |
| Abstract class/hierarchy chỉ tồn tại cho một biến thể không cần mở rộng | **Collapse Hierarchy** | Kiểm tra inheritance, override, protected API và plugin ngoài |
| Factory/registry/hook cho tình huống chưa có | **Remove Dead Code**, inline wiring hoặc dùng cấu trúc đơn giản | Xác minh dynamic reflection/config và consumer ngoài |
| Wrapper đang phục vụ migration/public API | **Giữ adapter tạm thời**, deprecate hoặc thay từng consumer | Lộ trình rollout, semver, consumer contract |
| Interface thể hiện ranh giới giữa miền và infrastructure | **Có thể giữ nguyên** | Giá trị là dependency boundary, không phải số implementation |

**Không có “refactoring bắt buộc” chỉ từ tên smell.** Có thể quyết định giữ code và bổ sung tài liệu về vai trò của tầng trung gian, nhất là khi có lý do ít hiển nhiên nhưng hợp lệ.

### 10.1. Mẫu cải tiến từng bước cho Middle Man

Giả sử `OrderLookupManager` chỉ dùng nội bộ. Không xóa đột ngột nếu có nhiều nơi gọi:

1. Thêm hoặc xác nhận test về kết quả, lỗi và side effect của query.
2. Chuyển một caller từ `OrderLookupManager` sang `OrderQuery`.
3. Kiểm tra layer dependency, dependency injection và loại đối tượng cần dựng.
4. Chuyển các caller còn lại nếu ranh giới không cần nữa.
5. Sau khi chắc chắn không còn consumer/dynamic access, bỏ lớp pass-through.

Nếu thay đổi đường import là public breaking change, cần adapter tương thích hoặc versioning. Tránh loại bỏ một interface rồi bắt mọi caller biết `SqlOrderRepository` cụ thể: như vậy có thể chỉ thay số lớp bằng coupling kém hơn.

### 10.2. Mẫu đơn giản hóa Speculative Generality

Với `DiscountEngine` chỉ có một rule:

1. Xác nhận có thật **một** policy và không có plugin/config/runtime selection.
2. Khóa expected behavior bằng test GOLD và STANDARD, các giá trị sát mốc làm tròn.
3. Cho caller dùng `calculateDiscountedSubtotalVnd` có hợp đồng rõ.
4. Bỏ factory/registry/hierarchy chỉ khi mọi tham chiếu nội bộ và bên ngoài được xem xét.
5. Đánh giá rủi ro mở rộng sau này bằng requirement thật, không giữ “đề phòng” vô thời hạn.

Nếu có một extension API đã cam kết, bước 4 có thể **không hợp lệ** ngay cả khi repository chỉ chứa một implementation.

## 11. Kiểm thử trước và sau: bảo toàn hành vi, không chỉ số dòng

### 11.1. Test khi inline một wrapper đơn giản

Ví dụ Vitest với hàm `formatAmountVnd` ở mục 2:

~~~typescript
import { describe, expect, it } from "vitest";

describe("formatAmountVnd", () => {
  it("định dạng số tiền theo quy ước đang sử dụng", () => {
    expect(formatAmountVnd(250_000))
      .toBe(new AmountLabel(250_000).text());
  });
});
~~~

Đây là **test so sánh hành vi cũ–mới** trong giai đoạn migration, không phải đặc tả đầy đủ của formatter. Nên bổ sung expected format từ hợp đồng (ví dụ fixture định dạng VND chuẩn của ứng dụng) và các đầu vào biên; nếu chỉ so sánh hai implementation, test vẫn xanh khi **cả hai sai giống nhau**. Khi đã xóa `AmountLabel`, test không nên giữ tham chiếu tới class đã bỏ; chuyển sang fixture contract độc lập.

### 11.2. Test cho Middle Man trước khi bỏ

~~~typescript
import { expect, it, vi } from "vitest";

it("tra cứu đúng order và giữ kết quả null", async () => {
  const findSummary = vi.fn(async (_id: string) => null);
  const query: OrderQuery = {
    findSummary,
    listByCustomer: async () => []
  };

  const manager = new OrderLookupManager(query);
  const before = await manager.findSummary("order-missing");
  const after = await showOrder(query, "order-missing");

  expect(before).toBeNull();
  expect(after).toBeNull();
  expect(findSummary).toHaveBeenCalledTimes(2);
  expect(findSummary).toHaveBeenNthCalledWith(1, "order-missing");
  expect(findSummary).toHaveBeenNthCalledWith(2, "order-missing");
});
~~~

Đây là **test chuyển đổi tạm thời**, giả định các type và hàm ví dụ được import/định nghĩa trong module test. Khi quyết định bỏ manager, nên có test riêng cho caller mới dựa trên `OrderQuery`, cùng hợp đồng lỗi/null và mọi side effect liên quan. Không giữ phụ thuộc test vào lớp đã xóa trong trạng thái cuối cùng.

### 11.3. Test cho Speculative Generality sau khi đơn giản hóa

~~~typescript
import { expect, it } from "vitest";

it("GOLD nhận chiết khấu như quy tắc hiện hành", () => {
  expect(calculateDiscountedSubtotalVnd(
    200_000, { tier: "GOLD" }
  )).toBe(180_000);
});

it("STANDARD không bị giảm giá", () => {
  expect(calculateDiscountedSubtotalVnd(
    200_000, { tier: "STANDARD" }
  )).toBe(200_000);
});
~~~

Khi xóa factory/engine, không được vô tình thay đổi **điều kiện đủ tư cách, cách làm tròn, dữ liệu đầu vào hoặc lựa chọn rule theo tenant/version**. Nếu hệ thống hiện có cơ chế chọn rule theo runtime, bài toán không còn là chỉ một chính sách thuần đơn giản.

### 11.4. Các hợp đồng cần bảo vệ ngoài giá trị trả về

| Loại hợp đồng | Vì sao cần kiểm tra? |
| --- | --- |
| **Ngoại lệ/lỗi** | Wrapper có thể đổi lỗi `NotFound` sang `null` hoặc mã HTTP khác |
| **Thứ tự side effect** | Orchestrator có thể giữ `reserve → save → notify` |
| **Quyền truy cập** | Adapter/facade có thể kiểm tra authorization |
| **Transaction/idempotency** | Bỏ tầng có thể làm thay đổi scope hoặc retry |
| **Caching và đo lường** | Tầng mỏng có thể thêm cache, tracing hoặc audit có chủ đích |
| **Public API/import** | Caller cũ có thể import đúng tên class hoặc package path |
| **Concurrency/lifecycle** | Dependency singleton, request-scoped hoặc tenant-scoped không thể hoán đổi tùy tiện |
| **Độ chính xác và thời điểm** | Trích/inlined chính sách tiền tệ có thể vô ý đổi rounding và snapshot |

Không cần viết mọi loại test cho mọi refactor. Chọn test phù hợp với **hợp đồng thực tế của cấu trúc bị thay đổi**.

## 12. Các bẫy khi “dọn” cấu trúc ít giá trị

### Bẫy A — Đếm class và xóa mọi class mỏng

Một value object ngắn có thể bảo vệ dữ liệu rất quan trọng. Hãy xem **invariant, ý nghĩa và lỗi có thể ngăn** thay vì số dòng.

### Bẫy B — Coi mọi delegation là Middle Man

Ứng dụng có thể cố ý dùng facade để bảo vệ client khỏi thay đổi subsystem. Một lớp ủy quyền có thể còn **hợp đồng public, authorization hoặc caching**. Không được loại bỏ trước khi đọc hợp đồng.

### Bẫy C — Xóa interface chỉ vì có một implementation

Port/interface có thể ngăn domain phụ thuộc implementation kỹ thuật, giúp mock/test và cho phép thay DB. Một implementation trong codebase hiện tại không chứng minh **không có giá trị kiến trúc**.

### Bẫy D — Tạo framework cho mọi “khả năng tương lai”

Một factory, registry, abstract class và sáu hook cho một chính sách cố định làm code khó hiểu và cấu hình nặng. Chỉ trả chi phí này nếu đã có **nhu cầu cụ thể**, consumer hoặc ràng buộc khả năng mở rộng.

### Bẫy E — Inline làm nhân bản quy tắc

Inline hàm `isEligibleForGoldDiscount` vào năm nơi có thể giúp bớt một file nhưng tạo **Duplicate Code** và nguy cơ **Shotgun Surgery** khi ngưỡng điểm đổi. Hãy giữ một nguồn sự thật nếu đó là **cùng một chính sách nghiệp vụ**.

### Bẫy F — Chuyển phức tạp vào class lớn hơn

Xóa `ReportFormatter` rồi nhét toàn bộ rendering vào `OrderService` có thể khiến class nhận trở thành **Large Class**. Loại một abstraction chỉ tốt nếu **tổng chi phí và coupling** thực sự giảm.

### Bẫy G — Không kiểm tra consumer bên ngoài

Một lớp `LegacyOrderFacade` có thể không được gọi trong repository nhưng vẫn được package/plugin/client ngoài import. Phải xác minh hợp đồng, telemetry hoặc tài liệu consumer trước khi xóa. Không có call site cục bộ **không bằng** dead code.

## 13. Luyện chẩn đoán ba smell qua tình huống

Hãy thử trả lời: **(1)** nghi vấn gì, **(2)** cần thêm bằng chứng gì, **(3)** nên đơn giản hóa theo hướng nào hoặc giữ lại vì sao.

### Tình huống A — Class nhỏ để format một chuỗi

`CustomerFullNameFormatter` có một method ghép `firstName + " " + lastName`, được gọi duy nhất trong một component, không xử lý locale hoặc bất biến nào.

**Gợi ý:** Ứng viên **Lazy Element**; cân nhắc inline tại nơi dùng hoặc dùng hàm có tên khi giúp rõ ý định. Nhưng nếu quy tắc tên thay theo locale hoặc nhiều client dùng chung, formatter có thể đáng tồn tại.

### Tình huống B — Lớp chuyển tiếp hai mươi method

`ProductAccessManager` chỉ gọi từng method tương ứng trên `ProductRepository`, không kiểm tra quyền, không chuyển lỗi, không có hợp đồng public độc lập.

**Gợi ý:** Ứng viên **Middle Man** mạnh. Xác minh ranh giới dependency trước khi chuyển call site dùng repository/port trực tiếp. Nếu manager là API public hoặc facade ổn định, cần đánh giá khác.

### Tình huống C — Interface chỉ một implementation ở cổng thanh toán

`PaymentGateway` có một adapter `ProviderAPaymentGateway`; service use case chỉ phụ thuộc interface. Nhà cung cấp thanh toán là hệ thống ngoài và test dùng fake.

**Gợi ý:** Không đủ bằng chứng **Speculative Generality**. Interface đang bảo vệ một **đường biên hạ tầng hiện hữu** và khả năng test, dù mới một adapter thật. Giữ nếu dependency inversion là chủ đích.

### Tình huống D — Factory cho sáu plugin chưa tồn tại

Một service báo cáo chỉ xuất CSV, nhưng có `AbstractReportFactory`, `ReportPluginRegistry`, bốn hook rỗng, hàng chục config flag chưa bao giờ được dùng. Không có plugin API đã publish.

**Gợi ý:** Ứng viên **Speculative Generality**. Xác nhận requirement thật, nơi dùng và khả năng tương thích; sau đó có thể Collapse Hierarchy, bỏ hook/registry không cần, giữ luồng xuất CSV đơn giản với test.

### Tình huống E — Lớp wrapper năm dòng kiểm tra quyền

`SecureDocumentReader` chỉ kiểm tra quyền rồi chuyển tiếp sang `DocumentRepository`.

**Gợi ý:** Không gọi Middle Man chỉ vì nó ủy quyền; hành vi **authorization** là khác biệt quan trọng. Có thể tranh luận ranh giới nên nằm ở đâu, nhưng không xóa mà bỏ qua quyền.

### Tình huống F — Giá trị tiền bọc class mỏng

`MoneyVnd` chỉ có `parse`, getter `value` và validation số nguyên không âm; các API biên vẫn gửi JSON `amount_vnd: number`.

**Gợi ý:** Lớp ít dòng nhưng giữ **invariant và đơn vị tiền**, có thể là value object đáng giữ. Nếu muốn bỏ, phải đánh giá liệu cùng kiểm tra có bị rải ở nhiều nơi và có còn ngăn nhầm đơn vị không.

### Tình huống G — Facade chỉ chuyển tiếp nhưng bảo vệ API V1

`LegacyBillingFacade` chỉ forward tới `BillingService`, nhưng đang được hai ứng dụng bên ngoài gọi và sẽ được bỏ sau khi V2 hoàn tất.

**Gợi ý:** Hiện tại có **giá trị tương thích**. Có thể là Middle Man về cấu trúc, nhưng **không nên xóa ngay**; xác nhận migration, deprecation, contract test và thời điểm không còn consumer.

### Tình huống H — Một class có cả registry chưa dùng và method ủy quyền

`QuoteManager` nhận `QuoteEngineFactory`, gọi `create().quote()`, không có behavior khác; factory luôn trả `CurrentQuoteEngine`. Chỉ một quote policy, không có plugin hay provider thay thế.

**Gợi ý:** Có thể cùng lúc là **Middle Man** (`QuoteManager`), **Lazy Element** (factory mỏng) và **Speculative Generality** (abstract engine/factory dự phòng). Hãy xét từng ranh giới, khóa test tính giá, chuyển caller từng bước và chỉ loại lớp khi chắc chắn không có contract ngoài.

## 14. Mẫu báo cáo ngắn cho một nghi vấn

~~~text
Vị trí:
- OrderLookupManager
- OrderQuery

Quan sát:
- 2 public methods của manager chỉ forward nguyên tham số/kết quả
- Không thấy validation, mapping hoặc orchestration trong manager

Giả thuyết:
- Middle Man có giá trị thấp

Cần xác minh:
- Manager có public API/consumer bên ngoài không?
- Có DI scope, transaction, authorization hay logging ở tầng khác không?
- Cho caller dùng OrderQuery có phá dependency direction không?

Refactoring ứng viên:
- Chuyển từng caller sử dụng OrderQuery trực tiếp
- Bỏ manager khi không còn ranh giới/hợp đồng cần giữ

Kiểm chứng:
- Test kết quả và lỗi của query
- Typecheck/import, consumer contract và dependency boundaries
- So sánh mức coupling và độ dài đường điều hướng
~~~

Đối với Lazy Element, báo cáo cần làm rõ **giá trị của đơn vị nhỏ**; đối với Speculative Generality, cần mô tả **extension point nào chưa có nhu cầu** và bằng chứng vì sao không cần giữ. Cùng một kết luận “lớp thừa” không đủ cho cả ba.

## 15. Checklist trước khi quyết định bỏ một cấu trúc

- [ ] Tôi có xác định được thành phần này **đóng góp hành vi, invariant hay hợp đồng** nào không?
- [ ] Nếu nghi Lazy Element, việc inline có làm **rõ ý định** hơn hay làm trùng quy tắc?
- [ ] Nếu nghi Middle Man, phần lớn method có thực sự **chỉ ủy quyền** mà không giữ ranh giới hữu ích?
- [ ] Nếu nghi Speculative Generality, có **nhu cầu, consumer hoặc requirement thực tế** cho hierarchy/factory/hook không?
- [ ] Có phân biệt facade, adapter, orchestrator, repository port và value object chính đáng với cấu trúc thừa?
- [ ] Đã xem call site, dependency direction, API công khai, plugin và code truy cập động chưa?
- [ ] Có nguy cơ bỏ authorization, validation, caching, tracing, audit, transaction hoặc retry policy không?
- [ ] Có thể tách thay đổi thành bước nhỏ và test trước/sau không?
- [ ] Đã kiểm tra lỗi, output, side effect, thứ tự xử lý và tương thích public API chưa?
- [ ] Kết quả có giảm **chi phí hiểu và sửa đổi toàn hệ thống**, không chỉ giảm số class/dòng không?

**Điều cần nhớ:** **Lazy Element** là một phần tử riêng lẻ không tạo đủ giá trị; **Middle Man** là tầng có chức năng chủ yếu chuyển tiếp; **Speculative Generality** là thiết kế dự phòng cho khả năng chưa có căn cứ. Cả ba đều nhắc ta tránh cấu trúc không cần thiết, nhưng giải pháp không phải xóa mọi wrapper, interface hay facade. Hãy xác minh vai trò và nhu cầu thực tế, bảo vệ các ranh giới cần thiết bằng test, rồi đơn giản hóa **đúng nguyên nhân** thay vì chạy theo số lượng class nhỏ nhất.
