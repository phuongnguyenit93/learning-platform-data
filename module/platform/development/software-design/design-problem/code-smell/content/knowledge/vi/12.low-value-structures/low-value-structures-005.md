# Đánh giá chi phí điều hướng qua quá nhiều tệp và đối tượng

Khi sửa một quy tắc nhỏ, đôi khi lập trình viên phải mở sáu tệp, theo dõi năm đối tượng và nhảy qua nhiều phương thức chỉ để tìm ra **một dòng thực sự quyết định kết quả**. Thiết kế ấy có thể đã tách lớp rất "đúng hình thức", nhưng người bảo trì vẫn tốn nhiều thời gian để hiểu luồng chạy. Đây là dấu hiệu cần xem xét của nhóm **cấu trúc ít giá trị** (*low-value structures*): các thành phần trung gian làm tăng chi phí đọc, sửa và kiểm thử mà chưa chứng minh được trách nhiệm riêng.

Bài học thuộc chương **Cấu trúc ít giá trị** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới việc nhận diện các code smell như **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring hợp lý. Bài này đào sâu một câu hỏi thiết kế quan trọng:

> **Mỗi tệp, lớp và đối tượng trên đường thực hiện một yêu cầu mang lại giá trị gì, và chi phí điều hướng để hiểu hoặc sửa hành vi có tương xứng với giá trị đó không?**

Không có quy tắc "hơn ba lớp là sai" hay "ít tệp hơn luôn tốt hơn". Một lớp adapter bảo vệ hợp đồng dịch vụ bên ngoài có thể đáng giá dù chỉ vài dòng. Ngược lại, bốn lớp chỉ gọi tiếp nhau mà không bổ sung ý nghĩa có thể làm công việc khó hơn.

## 1. Chi phí điều hướng là gì?

**Chi phí điều hướng** (*navigation cost*) là công sức phải bỏ ra để lần theo đường thực thi và các quyết định khi đọc, debug, review hoặc thay đổi một tính năng. Nó bao gồm việc chuyển giữa tệp, phương thức, lớp, interface, cấu hình và những vị trí đăng ký dependency.

Hãy tưởng tượng bạn nhận một yêu cầu:

> "Đổi mức giảm giá VIP hiện hành từ 10% thành 12%, không ảnh hưởng phí vận chuyển hay hóa đơn đã phát hành."

Để làm đúng, bạn phải tìm được nơi quyết định tỷ lệ, xác định những nơi dùng kết quả, hiểu hành vi hiện tại, sửa quy tắc và chạy test. Một cấu trúc hợp lý giúp bạn thực hiện việc đó mà không cần đọc toàn bộ hệ thống.

Chi phí điều hướng thường thể hiện qua:

- **Số lần nhảy ngữ cảnh:** đi từ controller qua facade, service, manager, executor, strategy rồi mới thấy phép tính.
- **Độ khó xác định nơi sở hữu:** nhiều lớp đều có tên như `OrderService`, `OrderManager`, `OrderProcessor`, nhưng không rõ lớp nào quyết định nghiệp vụ.
- **Chi phí dựng luồng điều khiển:** phải biết factory, registry, dependency injection hoặc cấu hình runtime mới biết implementation nào thực sự được gọi.
- **Chi phí lan truyền thay đổi:** đổi một hợp đồng nhỏ phải chỉnh constructor, interface, adapter, mock và nhiều file không có hành vi riêng.
- **Chi phí kiểm thử:** một phép tính thuần yêu cầu dựng nhiều đối tượng giả, container hoặc fixture không liên quan.
- **Chi phí review và debug:** reviewer phải mở nhiều tệp để hiểu một thay đổi; stack trace chứa nhiều tầng chuyển tiếp vô nghĩa.

**Không nên nhầm chi phí điều hướng với chi phí thực thi.** Mở sáu tệp không đồng nghĩa ứng dụng chạy chậm; thêm một lời gọi hàm trong nhiều runtime cũng có thể được tối ưu. Ngược lại, tách thành dịch vụ qua mạng tạo thêm chi phí vận hành thật. Hai loại chi phí cần bằng chứng riêng.

### 1.1. Số lượng tệp chỉ là tín hiệu ban đầu

| Cấu trúc | Có thể đem lại giá trị | Có thể làm tăng chi phí |
| --- | --- | --- |
| Một tệp lớn chứa nhiều nhiệm vụ | Dễ xem toàn bộ quy trình ở một nơi | Trộn nhiều lý do thay đổi; có nguy cơ **Large Class/Long Method** |
| Nhiều tệp chia theo trách nhiệm rõ | Dễ tìm nơi sửa; cô lập I/O và quy tắc nghiệp vụ | Thêm thao tác chuyển tệp khi cần xem end-to-end |
| Nhiều tệp chỉ chuyển tiếp lời gọi | Ít lợi ích nếu không thêm hợp đồng hoặc ranh giới | Khó truy vết và phát sinh cấu hình/fixture không cần thiết |
| Interface tại ranh giới I/O | Cô lập phụ thuộc ngoài, hỗ trợ test và thay implementation | Phải lần theo implementation và cấu hình injection |
| Adapter cho API cũ | Giữ tương thích, hỗ trợ di chuyển consumer | Cần tài liệu vòng đời; nếu không có consumer thì có thể trở thành **Middle Man** |

Mục tiêu không phải **tối thiểu hóa số tệp** mà là **tối ưu hóa khả năng tìm đúng nơi chịu trách nhiệm, giữ đúng hợp đồng và thay đổi an toàn**.

## 2. Những code smell thường làm đường đi dài nhưng ít giá trị

### 2.1. Middle Man — lớp chỉ đóng vai người chuyển tiếp

**Middle Man** là dấu hiệu một lớp dành phần lớn công việc để chuyển lời gọi sang đối tượng khác mà hầu như không đưa ra quyết định hoặc bảo vệ hợp đồng.

~~~ts
class CustomerNameFacade {
  constructor(private readonly service: CustomerNameService) {}

  getDisplayName(customerId: string): Promise<string> {
    return this.service.getDisplayName(customerId);
  }
}
~~~

Nếu facade này chỉ được dùng trong một module nội bộ, không chuyển đổi giao thức, kiểm soát quyền, bảo vệ phiên bản hay cung cấp ranh giới phụ thuộc, giá trị của nó cần được đặt câu hỏi.

Nhưng cùng một đoạn ủy quyền có thể **có giá trị** nếu facade là API công khai đang giữ ổn định chữ ký cho hàng chục consumer, là điểm kiểm soát phân quyền, hay là lớp chống phụ thuộc vào SDK bên ngoài. Đừng kết luận từ số dòng phương thức.

### 2.2. Lazy Class — lớp không đủ trách nhiệm để biện minh chi phí

Một lớp `DateTitleFormatter` chỉ có một phương thức gọi `date.toISOString()`, không có bất biến hay hợp đồng đặc biệt, có thể là **Lazy Class**. Nó thêm một tên và một vị trí cần tìm nhưng không giúp diễn đạt ý nghĩa mới.

Tuy nhiên, một kiểu `OrderId` có ít dòng nhưng bảo vệ định dạng và ngăn nhầm với `CustomerId` có thể rất hữu ích. Giá trị của lớp nằm ở **bất biến và ý nghĩa**, không nằm ở số phương thức.

### 2.3. Speculative Generality — tổng quát hóa cho nhu cầu chưa xuất hiện

Ví dụ một hệ thống chỉ có một cách tính tiền nhưng đã có:

- `IPriceStrategy`;
- `DefaultPriceStrategy`;
- `PriceStrategyFactory`;
- `PriceStrategyRegistry`;
- `PriceStrategyResolver`.

Nếu không có nhu cầu thực tế về plugin, nhiều chiến lược hoặc cấu hình runtime, người đọc phải hiểu nhiều cơ chế hơn bài toán đang giải quyết. Đó có thể là **Speculative Generality**: đầu tư trước vào khả năng mở rộng chưa có bằng chứng.

Một interface chỉ có một implementation **không mặc nhiên sai**. Nó có thể là ranh giới cần thiết giữa core và cơ sở dữ liệu, broker, payment gateway hoặc hệ thống ngoài. Cần kiểm tra mục đích cụ thể.

### 2.4. Message Chains — phải lần theo nhiều đối tượng để lấy một thông tin

~~~ts
const currency =
  order.customer.profile.preferences.billing.currency;
~~~

Chuỗi truy cập dài khiến caller biết chi tiết cấu trúc bên trong nhiều đối tượng. Khi `profile` hoặc `preferences` đổi hình dạng, nhiều caller có thể phải sửa. Đó là một dạng **Message Chains**, có thể kéo theo **Feature Envy** và Shotgun Surgery.

Một API có mục đích rõ như `order.billingCurrency()` đôi khi giúp che cấu trúc nội bộ. Nhưng không nên áp dụng máy móc: với DTO chỉ để đọc, hoặc khi giá trị `currency` được cố ý công khai trong hợp đồng dữ liệu, truy cập trực tiếp có thể phù hợp.

### 2.5. Lớp trung gian vừa thêm vừa che trách nhiệm

Một `OrderHelper` chuyển dữ liệu cho `OrderManager`, rồi `OrderManager` gọi `OrderExecutor`, có thể làm luồng phức tạp mà không rõ nơi bảo vệ bất biến. Nếu người sửa phải tìm qua các tên chung chung mới thấy điều kiện nghiệp vụ, vấn đề là **đường đi qua các trách nhiệm mơ hồ**, không chỉ là khoảng cách địa lý giữa tệp.

## 3. Ví dụ xuyên suốt: năm tệp để thực hiện một phép tính

Giả sử một ứng dụng chỉ hỗ trợ một quy tắc tính **số tiền hàng phải trả hiện hành**: khách VIP được giảm 10%, khách thường không giảm. Đơn giá dùng đơn vị cent và số lượng là số nguyên không âm; tổng nằm trong dải số nguyên an toàn của JavaScript. Không có I/O, quy tắc này không cần gọi database hay API.

Tính năng ban đầu được chia thành năm tệp. Những lớp ở giữa tồn tại vì một thiết kế dự đoán "sau này có thể sẽ cần thêm tầng", nhưng hiện chưa có hành vi riêng.

### 3.1. Trước: đường đi quá nhiều lớp trung gian

**Tệp 1 — `domain/pricing.ts`:** nơi duy nhất thực hiện phép tính.

~~~ts
// domain/pricing.ts
export type Quote = Readonly<{
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

export function calculatePayableCents(quote: Quote): number {
  const subtotal = quote.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  const payableBps = quote.tier === "vip" ? 9_000 : 10_000;
  return Math.round(subtotal * payableBps / 10_000);
}
~~~

**Tệp 2 — `application/quote-executor.ts`:** chỉ gọi hàm tính tiền.

~~~ts
// application/quote-executor.ts
import {
  calculatePayableCents,
  type Quote,
} from "../domain/pricing";

export class QuoteExecutor {
  execute(quote: Quote): number {
    return calculatePayableCents(quote);
  }
}
~~~

**Tệp 3 — `application/quote-service.ts`:** chỉ gọi executor.

~~~ts
// application/quote-service.ts
import type { Quote } from "../domain/pricing";
import { QuoteExecutor } from "./quote-executor";

export class QuoteService {
  constructor(private readonly executor: QuoteExecutor) {}

  getPayableCents(quote: Quote): number {
    return this.executor.execute(quote);
  }
}
~~~

**Tệp 4 — `application/quote-facade.ts`:** tiếp tục chuyển lời gọi.

~~~ts
// application/quote-facade.ts
import type { Quote } from "../domain/pricing";
import { QuoteService } from "./quote-service";

export class QuoteFacade {
  constructor(private readonly service: QuoteService) {}

  getPayableCents(quote: Quote): number {
    return this.service.getPayableCents(quote);
  }
}
~~~

**Tệp 5 — `entry/get-quote.ts`:** API công khai được ứng dụng gọi.

~~~ts
// entry/get-quote.ts
import type { Quote } from "../domain/pricing";
import { QuoteExecutor } from "../application/quote-executor";
import { QuoteService } from "../application/quote-service";
import { QuoteFacade } from "../application/quote-facade";

const facade = new QuoteFacade(
  new QuoteService(new QuoteExecutor())
);

export function getQuotePayableCents(quote: Quote): number {
  return facade.getPayableCents(quote);
}
~~~

Đường đi của một lời gọi:

~~~mermaid
flowchart LR
    A["getQuotePayableCents"] --> B["QuoteFacade"]
    B --> C["QuoteService"]
    C --> D["QuoteExecutor"]
    D --> E["calculatePayableCents"]
    E --> F["Giá trị trả về"]
~~~

Đối với một thay đổi chính sách VIP, người sửa phải lần qua cả chuỗi để tìm được `payableBps`. Ba lớp ở giữa không validate, không biến đổi dữ liệu, không thực hiện I/O, không giữ hợp đồng phiên bản riêng và không điều phối thêm bước nào.

**Chẩn đoán:** đây là ứng viên điển hình của Middle Man và Speculative Generality. Ta có bằng chứng cụ thể về **ba tầng chuyển tiếp không có trách nhiệm riêng**. Không cần khẳng định mọi thiết kế chia nhiều tệp đều sai.

### 3.2. Cách nhìn bằng ma trận giá trị của từng tầng

| Thành phần | Có quyết định nghiệp vụ? | Có che một phụ thuộc không ổn định? | Có giữ hợp đồng riêng? | Đánh giá sơ bộ |
| --- | :---: | :---: | :---: | --- |
| `domain/pricing.ts` | Có | Không cần | Có: quy tắc giá hiện hành | **Nên giữ** |
| `QuoteExecutor` | Không | Không | Không | Ứng viên loại bỏ |
| `QuoteService` | Không | Không | Không | Ứng viên loại bỏ |
| `QuoteFacade` | Không trong ví dụ | Không | Chưa có consumer riêng | Ứng viên loại bỏ |
| `entry/get-quote.ts` | Không | Có thể là ranh giới API của ứng dụng | Có: tên hàm public đang dùng | **Nên xem xét giữ** |

Đánh giá này phụ thuộc vào thông tin đã cho. Nếu `QuoteFacade` thực sự là API do nhiều hệ thống bên ngoài tiêu thụ, câu kết luận về nó phải được xem lại. **Giá trị của một tầng không chỉ nằm ở thân phương thức; còn nằm ở hợp đồng và trách nhiệm kiến trúc của nó.**

## 4. Sau refactoring: rút gọn đường đi mà giữ hành vi

Vì các lớp trung gian trong ví dụ không có trách nhiệm riêng, có thể giữ `domain/pricing.ts` và một entry function đang được caller dùng. Bản refactor:

~~~ts
// entry/get-quote.ts
import {
  calculatePayableCents,
  type Quote,
} from "../domain/pricing";

export function getQuotePayableCents(quote: Quote): number {
  return calculatePayableCents(quote);
}
~~~

Đường đi sau thay đổi:

~~~mermaid
flowchart LR
    A["getQuotePayableCents"] --> B["calculatePayableCents"]
    B --> C["Giá trị trả về"]
~~~

Vẫn giữ **hai ranh giới có mục đích**:

- **`entry/get-quote.ts`:** tên API mà caller ứng dụng đã sử dụng.
- **`domain/pricing.ts`:** nơi sở hữu quy tắc tính tiền và các bất biến của đầu vào.

Có thể bỏ ba lớp chỉ chuyển tiếp **nếu không còn consumer hoặc hợp đồng khác phụ thuộc vào chúng**. Nếu chúng là API công khai được import bởi các package khác, việc xóa chúng là **thay đổi tương thích** cần kế hoạch di chuyển, không phải refactoring nội bộ đơn thuần.

### 4.1. Điều gì phải giữ nguyên?

- Chữ ký của `getQuotePayableCents(quote)` và kiểu kết quả.
- Quy tắc khách VIP trả 90% tổng tiền, khách tiêu chuẩn trả 100%.
- Cách làm tròn `Math.round` **sau khi tính tổng**.
- Không thay đổi đối tượng `quote` đầu vào.
- Những lỗi và điều kiện đầu vào mà hợp đồng trước đây đã xác định.
- Không thêm I/O, không thay đổi cách xác định phiên bản chính sách.

Khi refactor một hệ thống thực, cần kiểm tra thêm thứ tự gọi, log, tracing, security, transaction, lỗi và dependency injection nếu các tầng cũ đang chịu trách nhiệm đó. **Không thể xóa một tầng có hành vi thật chỉ vì tên của nó có vẻ chung chung.**

### 4.2. Test bảo vệ hành vi từ góc nhìn caller

Ví dụ Vitest cho API công khai ở `entry/get-quote.ts`:

~~~ts
// entry/get-quote.test.ts
import { describe, expect, it } from "vitest";
import { getQuotePayableCents } from "./get-quote";

describe("getQuotePayableCents", () => {
  it("khách tiêu chuẩn trả toàn bộ tổng", () => {
    expect(
      getQuotePayableCents({
        tier: "standard",
        lines: [{ unitPriceCents: 5_000, quantity: 2 }],
      })
    ).toBe(10_000);
  });

  it("khách VIP được giảm 10%", () => {
    expect(
      getQuotePayableCents({
        tier: "vip",
        lines: [
          { unitPriceCents: 2_000, quantity: 2 },
          { unitPriceCents: 1_000, quantity: 1 },
        ],
      })
    ).toBe(4_500);
  });

  it("làm tròn ở phần tiền phải trả", () => {
    expect(
      getQuotePayableCents({
        tier: "vip",
        lines: [{ unitPriceCents: 105, quantity: 1 }],
      })
    ).toBe(95);
  });

  it("giỏ rỗng có tổng bằng 0", () => {
    expect(getQuotePayableCents({ tier: "vip", lines: [] }))
      .toBe(0);
  });
});
~~~

Test ở cấp public API được giữ trước và sau refactoring, giúp phát hiện nếu việc loại bỏ lớp trung gian làm sai kết quả. Trong ví dụ, test không cần mock facade, service hay executor vì chúng không có I/O và không mang hành vi độc lập.

**Giới hạn:** test unit chưa chứng minh tất cả consumer đều import đúng hoặc việc loại bỏ class không phá API công khai của package. Với thư viện được phát hành, cần thêm test tương thích và tìm những import còn phụ thuộc vào lớp cũ trước khi xóa.

### 4.3. Đánh giá trước và sau một cách đúng trọng tâm

| Tiêu chí | Trước | Sau | Ý nghĩa |
| --- | --- | --- | --- |
| Đường gọi từ entry tới phép tính | Đi qua ba đối tượng chuyển tiếp | Gọi thẳng hàm miền nghiệp vụ | Giảm indirection |
| Nơi quyết định tỷ lệ VIP | `domain/pricing.ts` | Vẫn ở `domain/pricing.ts` | Nguồn chân lý không đổi |
| Khởi tạo dependencies | Phải dựng ba đối tượng | Không cần dựng đối tượng trung gian | Giảm cấu hình và fixture |
| API `getQuotePayableCents` | Giữ nguyên | Giữ nguyên | Caller ở ranh giới được ổn định |
| Test quy tắc giá | Có thể test qua entry | Vẫn test qua entry | Giữ hành vi quan sát được |
| Nguy cơ coupling | Nhiều lớp nối tiếp phụ thuộc cùng kiểu `Quote` | Ít điểm phải duy trì | Dễ tìm đường thay đổi hơn |

Đây là **kết quả cấu trúc của ví dụ**, không phải số liệu đo từ dự án thật. Để kết luận khả năng bảo trì của hệ thống đã cải thiện, cần quan sát thời gian review, lịch sử thay đổi, lỗi hồi quy và khả năng hiểu của người dùng code sau khi sửa.

## 5. Khi nào nhiều tầng **là cần thiết**?

Một tầng trung gian có thể ngắn mà vẫn rất có giá trị nếu nó tạo ra **ranh giới trách nhiệm**, bảo vệ **bất biến** hoặc cô lập một thứ thường thay đổi.

### 5.1. Adapter bảo vệ core khỏi SDK hoặc hệ thống ngoài

Giả sử ứng dụng gửi thanh toán qua một SDK của nhà cung cấp. Domain service không nên import trực tiếp kiểu request/phản hồi phức tạp của SDK. Một adapter có thể chuyển đổi dữ liệu, chuẩn hóa lỗi và chứa các quyết định tích hợp.

~~~ts
// Hợp đồng ứng dụng cần; không lộ kiểu của SDK.
interface PaymentPort {
  charge(input: {
    orderId: string;
    amountCents: number;
  }): Promise<{ paymentId: string }>;
}

class CheckoutService {
  constructor(private readonly payments: PaymentPort) {}

  async pay(orderId: string, amountCents: number): Promise<string> {
    const result = await this.payments.charge({
      orderId,
      amountCents,
    });
    return result.paymentId;
  }
}
~~~

Trong ví dụ, `PaymentPort` là một ranh giới có ý nghĩa dù interface ngắn. Implementation phía ngoài có thể dùng SDK của nhà cung cấp, xử lý timeout và map lỗi theo hợp đồng. **Không được xem phương thức `charge` tự động bảo đảm idempotency, transaction hoặc an toàn thanh toán**; các yêu cầu ấy phải được thiết kế, triển khai và test riêng.

### 5.2. Tầng điều phối một use case thực sự

Một application service có thể điều phối tính giá, lưu giao dịch và phát sự kiện. Nó mang trách nhiệm về **thứ tự**, **chính sách xử lý lỗi** và **đường đi nghiệp vụ**. Đó không phải Middle Man chỉ vì bản thân nó ít phép tính.

Ví dụ:

~~~ts
async function completeCheckout(
  order: Order,
  pricing: PricingPort,
  receipts: ReceiptRepository,
  events: OrderEventPublisher
): Promise<Receipt> {
  const receipt = pricing.calculate(order);
  await receipts.save(receipt);
  await events.publishPaid(receipt.orderId);
  return receipt;
}
~~~

Các kiểu ở đây mang tính minh họa. Với giao dịch thực tế, "lưu rồi phát sự kiện" có thể thất bại từng phần; cần thiết kế outbox, retry và idempotency phù hợp. Điểm đáng chú ý là use case **có một trách nhiệm điều phối độc lập**, nên việc giữ tầng này có thể giúp người đọc hiểu quy trình thay vì phân tán nó.

### 5.3. Tầng tương thích, chính sách bảo mật và quyền sở hữu đội nhóm

Một facade có thể tồn tại để:

- Giữ chữ ký API cũ trong thời gian consumer di chuyển.
- Xác thực quyền truy cập tại một ranh giới đáng tin.
- Chuyển đổi định dạng dữ liệu giữa phiên bản v1 và v2.
- Cung cấp một giao diện ổn định cho thành phần thuộc nhóm khác.
- Che chi tiết thay đổi thường xuyên của một dịch vụ ngoài.
- Hỗ trợ chiến lược triển khai/rollback hoặc tách quyền sở hữu khi có lý do vận hành.

Các mục đích này phải được **kiểm chứng qua code, contract và quy trình thực tế**. Một comment "để tương lai dễ mở rộng" không đủ chứng minh cần thêm hai lớp; nhưng một contract được hàng chục client dùng lại là bằng chứng mạnh để giữ.

### 5.4. Mã sinh và cấu trúc do framework quy định

Một số framework hoặc generator tạo các tệp controller, service, binding, DTO hay proxy theo khuôn có sẵn. Có thể xuất hiện nhiều lớp chuyển tiếp nhưng nguồn chân lý nằm ở schema hoặc cấu hình. Nếu đầu ra được sinh lại, sửa/xóa trực tiếp có thể bị ghi đè; cần kiểm tra cách mở rộng được hỗ trợ.

Số lượng tệp của mã sinh không tương đương với số nơi con người phải bảo trì độc lập. Hãy tìm **nơi thay đổi bền vững** và đánh giá chi phí thao tác thật.

## 6. Chẩn đoán bằng đồ thị phụ thuộc và luồng thay đổi

Thay vì đếm số tệp trong dự án, hãy chọn **một yêu cầu cụ thể** rồi vẽ đường đi để thực hiện và sửa yêu cầu đó.

### 6.1. Vẽ đường đi từ hành vi được quan sát

Ví dụ một yêu cầu đổi ngưỡng miễn phí vận chuyển:

1. Bắt đầu từ nơi người dùng nhìn thấy hành vi (API/UI/job).
2. Tìm entry point và xác định lời gọi trực tiếp.
3. Lần theo các nhánh thực sự có thể chạy trong trường hợp này.
4. Ghi nơi nào **quyết định**, **chuyển đổi**, **kiểm tra**, **điều phối** hoặc chỉ **ủy quyền**.
5. Tìm nơi giữ nguồn chân lý của quy tắc và những test đang bảo vệ nó.
6. Kiểm tra lớp/tệp nào phải sửa khi quy tắc đổi, lớp/tệp nào chỉ cần đọc.

**Đừng coi mọi cạnh trong đồ thị là ngang giá.** Một lời gọi tới database, một interface che dependency bên ngoài và một lời gọi forwarding không có logic mang các giá trị rất khác nhau.

### 6.2. Phân loại các nút theo giá trị

| Loại nút trong đường đi | Ví dụ | Câu hỏi để quyết định giữ |
| --- | --- | --- |
| **Nơi sở hữu quy tắc** | `ShippingPolicy.calculateFee` | Có phải nguồn chân lý thực sự cho quy tắc không? |
| **Ranh giới I/O** | `PaymentAdapter`, `ReceiptRepository` | Có cô lập phụ thuộc ngoài, dữ liệu và lỗi không? |
| **Điều phối** | `CheckoutService` | Có giữ thứ tự, transaction boundary hoặc chính sách lỗi không? |
| **Hợp đồng phiên bản** | `LegacyOrderFacade` | Có consumer/điều kiện tương thích được xác nhận không? |
| **Ánh xạ dữ liệu** | `ExternalCustomerMapper` | Có chuyển giữa hai mô hình có ngữ nghĩa khác không? |
| **Chuyển tiếp đơn thuần** | `XManager.process` gọi `YService.process` | Nếu bỏ, có mất ranh giới hay hành vi nào không? |
| **Registry/factory** | `HandlerRegistry` | Có nhiều implementation hoặc cơ chế chọn runtime thật không? |

### 6.3. Một cách tính minh họa để ưu tiên xem xét

Giả sử một luồng gồm:

~~~text
HTTP handler
  -> RequestAdapter
  -> QuoteFacade
  -> QuoteService
  -> QuoteExecutor
  -> PricingPolicy
  -> kết quả
~~~

Khi đọc, nhóm ghi nhận `RequestAdapter` validate schema; `PricingPolicy` quyết định giá; ba lớp giữa chỉ gọi tiếp. Thay vì chấm "6 tầng nên là lỗi", hãy thử:

- Tính **số bước ủy quyền thuần** trên đường đi (ví dụ: 3).
- Xem **độ dài đường đi cần hiểu để đổi quy tắc** (ví dụ: entry → 4 tệp tới nơi sở hữu).
- Kiểm tra **số nơi thực sự sửa** trong một PR đổi giá (ví dụ: 1 tệp chính sách và 1 tệp test; không đồng nhất với số tệp đọc).
- Ghi **vòng đời của các lớp forwarding**: có consumer bên ngoài hoặc trách nhiệm mới không?

Đây là số liệu minh họa để đặt câu hỏi, **không phải ngưỡng chuẩn**. Một đường đi dài nhưng có các ranh giới nghiệp vụ rõ vẫn có thể dễ bảo trì hơn một hàm khổng lồ dài 300 dòng.

## 7. Dùng lịch sử, test và chỉ số để tìm chi phí thật

Các chỉ số dưới đây có thể giúp xác định nơi cần cải thiện. Không nên dùng một con số riêng lẻ để tự động quyết định xóa lớp.

| Chỉ số/bằng chứng | Có thể cho biết điều gì? | Giới hạn |
| --- | --- | --- |
| **Số bước gọi chuyển tiếp** | Đường đi có nhiều lớp không mang hành vi độc lập? | Tầng bảo vệ hợp đồng vẫn đáng giữ dù chỉ forwarding |
| **Độ dài call path / số tệp cần mở** | Người sửa phải đọc bao nhiêu vị trí để tìm quy tắc? | IDE, tài liệu và kỹ năng nhóm ảnh hưởng nhiều |
| **Số lớp/đối tượng phải khởi tạo** | Có chi phí cấu hình hoặc test fixture không cần thiết không? | DI có thể tự động xử lý; một số ranh giới I/O là cần thiết |
| **Co-change và code churn** | Một thay đổi nhỏ có thường xuyên kéo theo chỉnh nhiều wrapper/contract không? | Thay đổi giao thức diện rộng có thể hợp lệ |
| **Tần suất lỗi hồi quy** | Các tầng có làm nhầm wiring, mapping hoặc mất xử lý lỗi không? | Cần liên hệ lỗi với nguyên nhân cụ thể |
| **Thời gian review và debug** | Người bảo trì có khó lần theo hành vi, xác định chủ sở hữu không? | Bị ảnh hưởng bởi độ phức tạp yêu cầu và mức quen codebase |
| **Kiểm thử và mock** | Test phép tính thuần có phải dựng cả container/network fake không? | Test tích hợp vẫn cần thiết cho ranh giới thật |
| **Coupling và dependency direction** | Tầng miền nghiệp vụ có bị phụ thuộc vào framework/SDK ngoài không? | Số phụ thuộc ít không tự bảo đảm chiều phụ thuộc đúng |
| **Profiler/tracing** | Có chi phí chạy thật như network hop, serialization, allocation không? | Không thể dùng thời gian CPU để suy ra chi phí nhận thức |

**Ví dụ đánh giá trước/sau:** nếu PR đổi chính sách trước đây phải sửa 7 file cấu hình và mock vì một constructor ở giữa thay đổi, sau refactoring chỉ sửa policy và test, đó là một dấu hiệu giá trị. Nếu ngược lại việc bỏ adapter khiến core import SDK và phải sửa 12 tệp khi SDK nâng phiên bản, refactoring có thể làm thiết kế kém hơn dù đường gọi ngắn đi.

### 7.1. Tham chiếu test để biết tầng nào có trách nhiệm

Một lớp có test độc lập kiểm tra **chuyển đổi lỗi**, **bất biến**, **phân quyền**, **retry**, **mapping dữ liệu** hoặc **hợp đồng** thường có lý do tồn tại rõ. Một lớp chỉ có test "gọi `service.run` một lần" có thể đang tồn tại để phục vụ cấu trúc hơn là hành vi.

Điều này không có nghĩa phải xóa mọi wrapper chỉ có forwarding test. Có thể wrapper là **điểm ổn định API** và test quan trọng nằm ở cấp contract. Luôn kiểm tra consumer và chủ sở hữu.

### 7.2. Đo chi phí bảo trì theo kịch bản thay đổi

Hãy chọn một tình huống thực:

> "Thêm loại khách `partner` với chính sách giảm riêng, vẫn giữ báo giá cũ."

Đánh giá từng phương án bằng câu hỏi: nơi nào đổi quy tắc? nơi nào phải tạo mapping? nơi nào cần test? ai review? consumer nào ảnh hưởng? Nếu cấu trúc nhiều tệp giúp giới hạn thay đổi vào policy và contract test, nó có thể hợp lý. Nếu mỗi tầng chỉ thay một kiểu generic rồi phát sinh lỗi wiring, hãy xem xét gộp các tầng thừa.

## 8. Refactoring an toàn: giảm trung gian, không làm mờ ranh giới

~~~mermaid
flowchart TD
    A["Nghi ngờ quá nhiều tệp/đối tượng"] --> B["Chọn use case và vẽ đường đi thực tế"]
    B --> C["Gắn trách nhiệm cho từng tầng"]
    C --> D{"Tầng có bảo vệ hợp đồng hoặc hành vi riêng?"}
    D -- "Có" --> E["Giữ, làm rõ tên và boundary"]
    D -- "Không rõ" --> F["Kiểm tra consumer, PR, test và cấu hình runtime"]
    F --> G{"Chỉ ủy quyền không cần thiết?"}
    G -- "Không" --> E
    G -- "Có" --> H["Tạo test giữ hành vi và API"]
    H --> I["Inline Method / Remove Middle Man / Collapse Hierarchy phù hợp"]
    I --> J["Kiểm tra compile, test, contract và phụ thuộc"]
    J --> K{"Dễ hiểu hơn, không mất ranh giới?"}
    K -- "Có" --> L["Chấp nhận và ghi rõ trách nhiệm còn lại"]
    K -- "Không" --> M["Điều chỉnh hoặc hoàn tác"]
~~~

### Bước 1 — Phát biểu chi phí bằng ví dụ cụ thể

Thay vì "dự án có quá nhiều class", hãy mô tả: "Muốn sửa tỷ lệ VIP phải mở năm tệp; `QuoteFacade`, `QuoteService` và `QuoteExecutor` đều không làm gì ngoài chuyển tiếp lời gọi". Câu này tạo ra giả thuyết có thể kiểm chứng.

### Bước 2 — Đánh dấu những ranh giới **không được bỏ tùy tiện**

Xác định security checks, transaction boundary, validation, retry, mapping dữ liệu, adapter, API công khai, mã sinh và chỗ sở hữu policy. Nếu không hiểu được một ranh giới vì thiếu tài liệu, hãy kiểm tra người chịu trách nhiệm và lịch sử tạo nó, thay vì xóa vì nhìn "lười".

### Bước 3 — Tạo lưới an toàn theo hợp đồng

Trước khi gộp, bổ sung test cho **đầu ra**, **ngoại lệ**, **tác dụng phụ**, **thứ tự gọi** và **điều kiện biên** của entry point. Với API công khai, kiểm tra các consumer; với I/O, giữ integration/contract tests. Không chỉ test implementation mới rồi kết luận hành vi cũ được bảo toàn.

### Bước 4 — Chọn kỹ thuật nhỏ nhất

| Vấn đề đã xác nhận | Kỹ thuật cân nhắc | Kiểm tra rủi ro |
| --- | --- | --- |
| Phương thức chỉ gọi sang đối tượng khác | **Remove Middle Man / Inline Method** | Có consumer phụ thuộc lớp hay phương thức cũ không? |
| Lớp không có trách nhiệm độc lập | **Inline Class** hoặc thay bằng hàm/module nhỏ | Có bất biến hoặc hợp đồng ngầm chưa phát hiện không? |
| Nhiều tầng kế thừa chỉ để chuyển lời gọi | **Collapse Hierarchy** khi quan hệ kế thừa không còn giá trị | Override, dispatch động và tương thích runtime |
| Interface/factory dùng cho nhu cầu chưa xuất hiện | Đơn giản hóa sang implementation trực tiếp | Có thật sự không có plugin hoặc cấu hình runtime không? |
| Chuỗi truy cập nhiều đối tượng nội bộ | **Hide Delegate** hoặc chuyển hành vi về nơi sở hữu | Tránh tạo lớp ủy quyền vô nghĩa mới |
| Nhiều phần chịu trách nhiệm khác nhau | **Giữ ranh giới**, đổi tên/làm rõ contract | Không dồn mọi thứ vào God Class |

**Lưu ý:** thuật ngữ refactoring nói lên hướng thay đổi, không thay thế phân tích điều kiện. Ví dụ `Hide Delegate` có thể làm giảm mức phụ thuộc của caller vào chuỗi cấu trúc, nhưng cũng tạo thêm một phương thức chuyển tiếp. Chỉ nên làm khi **lợi ích che cấu trúc lớn hơn chi phí tầng ủy quyền**.

### Bước 5 — Chuyển từng nhóm caller và giữ tương thích khi cần

Nếu wrapper được export nhưng không chắc còn được dùng, không xóa trong một commit vội vàng. Có thể:

1. Giữ facade cũ và cho nó gọi implementation mới;
2. Chuyển dần các caller nội bộ;
3. Theo dõi consumer, cảnh báo deprecation và quy định phiên bản nếu áp dụng;
4. Xóa wrapper khi hợp đồng cho phép.

Với mã nội bộ có bằng chứng không còn consumer, có thể loại bỏ trực tiếp và kiểm tra compile/test. Không tự động diễn giải việc giảm số lớp là thay đổi an toàn với public API.

### Bước 6 — Đọc lại đường đi sau refactor

Người đọc có thể trả lời nhanh: "Tỷ lệ VIP được quyết định ở đâu? Logic nào đảm bảo loại tiền? Bước nào gọi dịch vụ ngoài? Nếu lỗi xảy ra, ai xử lý?" Nếu đường gọi ngắn hơn nhưng trách nhiệm giờ bị trộn trong một `CommonManager`, vấn đề **Large Class** có thể đã thay thế Middle Man. Hãy đánh giá cả hai chiều.

## 9. Những ngộ nhận cần tránh

**"Càng ít lớp càng dễ bảo trì."** Sai trong nhiều bối cảnh. Một adapter giúp domain không phụ thuộc SDK có thể làm tổng chi phí thay đổi thấp hơn dù tạo thêm tệp.

**"Một lớp ít dòng chắc chắn là Lazy Class."** Không đủ. Một kiểu bất biến, một port ở ranh giới I/O hoặc facade giữ API cũ có thể rất có giá trị với vài dòng code.

**"Mỗi lớp phải có hành vi nghiệp vụ riêng."** Không nhất thiết. Một adapter mapping lỗi hoặc một repository đóng vai trò kiến trúc rõ dù không quyết định giảm giá.

**"Dự án dùng Clean Architecture nên phải có controller, service, facade, manager, executor và strategy."** Kiến trúc phân lớp nhấn mạnh ranh giới và chiều phụ thuộc, không bắt buộc tạo mọi lớp trong mọi use case. Số tầng là hệ quả của yêu cầu thực tế, không phải mục tiêu độc lập.

**"Xóa middle man chỉ là đổi cấu trúc, không thể phá gì."** Có thể làm lộ SDK, phá API công khai, đổi xử lý lỗi, transaction, quyền truy cập hoặc runtime dispatch. Cần test và kiểm tra consumer.

**"Một stack trace dài chứng minh thiết kế sai."** Stack trace dài có thể do framework, middleware hoặc xử lý bất đồng bộ cần thiết. Hãy xem các frame có trách nhiệm gì và chi phí thay đổi thực tế.

**"Đường gọi ngắn hơn luôn nhanh hơn."** Không có bảo đảm. Hiệu năng cần profiler/benchmark; chi phí vận hành qua network khác hoàn toàn với vài lời gọi hàm nội bộ.

## 10. Bài tập tình huống

### Tình huống A — Bốn lớp chỉ chuyển tiếp

Một tính năng lấy số điểm thưởng chạy qua `PointFacade`, `PointService`, `PointManager`, `PointExecutor`, cuối cùng gọi một hàm thuần `calculatePoints`. Các lớp giữa không kiểm tra, không biến đổi, không ghi log, không giữ hợp đồng phiên bản và chỉ có một consumer nội bộ.

**Câu hỏi:** nên đo và sửa gì?

**Gợi ý:** ghi lại đường gọi và vai trò mỗi lớp; kiểm tra compile/test và tìm consumer; giữ entry function và phép tính có tên rõ; cân nhắc loại bỏ Middle Man bằng `Inline Method`/`Inline Class`. Sau đó kiểm chứng test hành vi và đánh giá liệu người mới tìm đúng nơi tính điểm nhanh hơn không.

### Tình huống B — Một adapter chỉ có bảy dòng

Lớp `PaymentGatewayAdapter` có một phương thức chuyển `charge(amountCents)` sang SDK ngoài, chuyển lỗi nhà cung cấp thành lỗi miền ứng dụng và nằm sau ranh giới `PaymentPort`. Một developer muốn bỏ vì "lớp quá nhỏ".

**Gợi ý:** giữ nếu nó thực sự cô lập SDK, chuyển lỗi và bảo vệ domain. Đây là ví dụ **ít dòng nhưng giá trị rõ**. Kiểm tra contract và test lỗi của adapter; không đồng nhất class ngắn với Lazy Class.

### Tình huống C — Chuỗi đối tượng lấy địa chỉ

Nhiều hàm báo giá truy cập `order.customer.account.profile.defaultAddress.region`. Khi thiết kế tài khoản đổi, 18 tệp phải sửa cách truy cập.

**Gợi ý:** đây là dấu hiệu Message Chains và khả năng coupling vào cấu trúc nội bộ. Xác định ai sở hữu địa chỉ dùng cho **đơn hàng hiện hành** và địa chỉ đã chốt cho **giao dịch lịch sử**. Cân nhắc một API `order.shippingRegion()` hoặc một value object tại boundary phù hợp, nhưng không tạo wrapper vô nghĩa chỉ để che mỗi dấu chấm.

### Tình huống D — Factory có một implementation nhưng vẫn cần

Ứng dụng dùng một `StoragePort` với implementation duy nhất là database quan hệ. Core không được phụ thuộc ORM; trong test dùng fake, và có kế hoạch đổi nhà cung cấp lưu trữ nhưng chưa có lịch.

**Gợi ý:** cần phân biệt `StoragePort` có ý nghĩa kiến trúc với factory/registry nhiều lớp chỉ để dựng một object. Có thể giữ port để đảo chiều phụ thuộc và test, đồng thời đơn giản hóa cơ chế khởi tạo nếu factory không làm gì đặc biệt. Không kết luận "một implementation là thừa".

### Tình huống E — Đã bỏ lớp và phát sinh Shotgun Surgery

Nhóm xóa `ExternalCustomerMapper` để giảm số tệp. Sau đó schema SDK đổi tên trường; 12 dịch vụ đang dùng SDK trực tiếp phải sửa cùng lúc.

**Gợi ý:** mapper trước đây có thể là **anti-corruption boundary** có giá trị. Việc xóa giảm đường đi nhưng tăng coupling và chi phí thay đổi. Cân nhắc khôi phục một lớp chuyển đổi chung ở ranh giới tích hợp, giữ mô hình miền nghiệp vụ ổn định và thêm contract tests.

### Tình huống F — Workflow nhiều bước nhưng muốn gộp một lớp

Một `CheckoutApplicationService` điều phối đặt hàng, trừ tồn kho, ghi biên nhận và phát sự kiện. Một số phương thức chỉ gọi các repository/port theo thứ tự đã xác định. Người review đề nghị gọi repository trực tiếp từ UI để "giảm navigation".

**Gợi ý:** phải kiểm tra workflow và tính nhất quán. Nếu service sở hữu thứ tự và lỗi, bỏ nó có thể phân tán chính sách, gây sai khi retry hoặc gửi sự kiện. Hãy làm rõ luồng và tên phương thức trước, không đẩy trách nhiệm điều phối lên UI.

## 11. Checklist review cấu trúc ít giá trị

- [ ] Đã chọn **một use case hoặc yêu cầu thay đổi cụ thể**, không chỉ đếm số tệp toàn dự án.
- [ ] Đã vẽ đường đi từ entry đến nơi thực sự quyết định hành vi.
- [ ] Đã ghi rõ **trách nhiệm của từng tầng**: policy, validation, I/O, điều phối, phiên bản, adapter hay forwarding.
- [ ] Đã kiểm tra lớp trung gian có **consumer, hợp đồng, chủ sở hữu hoặc bất biến** riêng không.
- [ ] Đã xem lịch sử PR/bug để xác định chi phí tìm kiếm, wiring, test và sửa dây chuyền.
- [ ] Đã phân biệt **số bước đọc code** với **chi phí thực thi** và đo hiệu năng riêng nếu cần.
- [ ] Đã có test bảo vệ kết quả, ngoại lệ, tác dụng phụ và contract trước khi gộp.
- [ ] Đã chọn thay đổi nhỏ nhất: Inline, Remove Middle Man, Collapse Hierarchy hoặc giữ ranh giới có giá trị.
- [ ] Đã tránh dồn trách nhiệm về một God Class, tạo Message Chains hoặc làm domain phụ thuộc SDK.
- [ ] Đã kiểm tra tác động đến public API, mã sinh, cấu hình runtime và khả năng triển khai/rollback.
- [ ] Đã đánh giá sau refactor: việc tìm nơi sửa dễ hơn, test rõ hơn và chi phí thay đổi thực sự giảm chưa.

### Ghi nhớ

**Quá nhiều tệp và đối tượng chỉ là tín hiệu; vấn đề thực sự là phải đi qua các tầng không mang giá trị để hiểu và sửa một hành vi.** Khi đánh giá cấu trúc ít giá trị, hãy xác định từng lớp đang sở hữu quy tắc, bảo vệ hợp đồng, cô lập phụ thuộc hay chỉ chuyển tiếp. Giảm tầng trung gian thừa khi đã có test và bằng chứng, nhưng giữ các ranh giới kiến trúc cần thiết. Mục tiêu của refactoring là **giảm công sức hiểu và thay đổi an toàn**, không phải lập kỷ lục ít tệp hoặc ít lớp.
