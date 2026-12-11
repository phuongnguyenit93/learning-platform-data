# Kiểm thử logic với triển khai thay thế có hành vi đại diện

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Đảo ngược phụ thuộc**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này giải thích cách kiểm thử logic ứng dụng bằng các triển khai thay thế có hành vi đủ đại diện, để kiểm tra quy tắc nghiệp vụ một cách nhanh, ổn định và độc lập với hạ tầng thật.

## 1. Vì sao cần triển khai thay thế khi kiểm thử?

Một use case thường phối hợp logic nghiệp vụ với database, API bên ngoài, hệ thống thanh toán, đồng hồ, filesystem hoặc message broker. Nếu mỗi unit test đều cần kết nối hạ tầng thật, kiểm thử sẽ chậm, dễ phụ thuộc môi trường và khó tái tạo lỗi.

Dependency Inversion tạo ra ranh giới bằng abstraction: logic ứng dụng phụ thuộc vào hợp đồng mà nó cần, còn adapter cụ thể hiện thực hợp đồng đó. Trong production, composition root cung cấp adapter kết nối hạ tầng thật. Trong test, ta có thể cung cấp một implementation thay thế phù hợp với tình huống cần kiểm tra.

```mermaid
flowchart TD
    A[Application logic] --> P[Port / interface]
    P --> R[Real adapter]
    P --> F[Fake implementation]
    R --> DB[(Production database)]
    F --> M[(In-memory test data)]
```

Logic ứng dụng được kiểm thử thông qua cùng một hợp đồng trong cả hai môi trường. Bài test có thể kiểm soát dữ liệu, thời gian và kết quả từ dependency mà không phải khởi động toàn bộ hệ thống.

Tuy nhiên, một implementation thay thế chỉ hữu ích khi nó mô phỏng đúng những hành vi mà logic đang kiểm thử dựa vào. Một fake quá đơn giản có thể khiến test xanh trong khi adapter thật có hành vi khác. Vì vậy, mục tiêu không phải chỉ tạo dependency dễ điều khiển, mà là tạo dependency có hành vi đại diện cho hợp đồng.

## 2. Tách logic khỏi chi tiết triển khai bằng port

Port là abstraction mô tả khả năng mà logic ứng dụng cần. Nó nên thể hiện ngôn ngữ của use case, thay vì sao chép toàn bộ API của thư viện hoặc nhà cung cấp hạ tầng.

Ví dụ, dịch vụ báo giá cần biết giá sản phẩm, mức giảm giá và thời gian hiện tại:

```ts
type Money = {
  amountMinor: number;
  currency: string;
};

interface ProductCatalog {
  unitPrice(sku: string): Promise<Money | undefined>;
}

interface DiscountPolicy {
  discountFor(customerId: string, subtotal: Money): Promise<Money>;
}

interface Clock {
  now(): Date;
}
```

`ProductCatalog` không tiết lộ SQL, ORM hoặc URL của dịch vụ catalog. `DiscountPolicy` diễn đạt quyết định nghiệp vụ mà báo giá cần. `Clock` cho phép logic nhận thời điểm hiện tại qua hợp đồng, thay vì gọi trực tiếp `new Date()` ở nhiều nơi.

Trong ví dụ, hợp đồng `ProductCatalog` giả định `unitPrice` trả về một snapshot `Money` hợp lệ (số tiền ở đơn vị nhỏ nhất là số nguyên không âm và có currency xác định), trả `undefined` khi SKU không tồn tại, và không để caller sửa object trả về làm thay đổi dữ liệu bên trong adapter. Các semantics này cần được ghi trong tài liệu port và bảo vệ bằng contract test.

Một adapter production có thể đọc catalog từ database, gọi dịch vụ định giá hoặc dùng cache. Trong test, fake catalog có thể trả dữ liệu từ một map trong bộ nhớ. Cả hai phải tuân theo semantics của cùng interface.

## 3. Thế nào là hành vi đại diện?

Triển khai thay thế có hành vi đại diện (behaviorally representative substitute) mô phỏng những đặc tính quan sát được mà logic phụ thuộc vào, trong phạm vi bài test. Nó không cần tái tạo toàn bộ kiến trúc hoặc hiệu năng của hệ thống production, nhưng phải giữ các quy tắc hợp đồng có liên quan.

Mức độ đại diện cần xem xét theo các chiều sau:

| Chiều hành vi | Câu hỏi cần kiểm tra | Ví dụ |
| --- | --- | --- |
| Kết quả bình thường | Với đầu vào hợp lệ, dependency trả dữ liệu gì? | SKU tồn tại trả đúng đơn giá và tiền tệ |
| Trường hợp không có dữ liệu | Không tìm thấy được biểu diễn ra sao? | Sản phẩm không tồn tại trả `undefined` hoặc kết quả NotFound đã quy định |
| Giá trị biên | Các giới hạn và quy tắc làm tròn có giống hợp đồng không? | Số lượng tối thiểu, tiền tệ, mức giảm tối đa |
| Lỗi | Lỗi tạm thời và lỗi nghiệp vụ được phân biệt thế nào? | Timeout khác với sản phẩm không tồn tại |
| Trạng thái | Thao tác có thay đổi state hoặc có thể được gọi lại không? | Lưu cùng ID cập nhật bản ghi hay tạo bản ghi mới? |
| Thời gian và bất đồng bộ | Promise hoàn tất khi nào, timeout hoặc thứ tự ra sao? | `save()` chỉ hoàn tất sau khi ghi được xác nhận |
| Tính nhất quán | Caller có thể quan sát dữ liệu cũ hay cập nhật đồng thời không? | Đọc sau ghi có thấy thay đổi theo hợp đồng không? |

Không phải test nào cũng cần mô phỏng tất cả các chiều. Chọn các hành vi mà logic được kiểm thử dựa vào, rồi kiểm chứng những đặc tính còn lại ở contract test hoặc integration test.

## 4. Phân biệt các loại test double

Test double là đối tượng thay thế một dependency thật trong kiểm thử. Các loại thường gặp có mục đích khác nhau:

| Loại | Vai trò | Khi phù hợp |
| --- | --- | --- |
| Dummy | Đối tượng được truyền vào nhưng không được dùng | Thỏa chữ ký hàm trong test không liên quan đến dependency đó |
| Stub | Trả về câu trả lời được định trước | Kiểm soát một nhánh kết quả, ví dụ cổng thanh toán trả `declined` |
| Fake | Có implementation hoạt động đơn giản nhưng có hành vi gần với hợp đồng thật | In-memory repository, fake clock, catalog trong bộ nhớ |
| Mock | Ghi nhận và kiểm tra tương tác kỳ vọng | Xác minh một lệnh quan trọng đã được gửi với khóa idempotency đúng |
| Spy | Bọc hoặc quan sát lời gọi mà không nhất thiết định nghĩa toàn bộ hành vi | Đếm số lần gửi thông báo hoặc thu thập tham số trong một test cụ thể |

Stub và mock thường tập trung vào phản hồi hoặc tương tác cụ thể của một test. Fake có thể giữ dữ liệu và thực hiện quy tắc ở mức đơn giản, do đó thường phù hợp khi logic cần làm việc với một dependency có trạng thái.

Tên gọi trong thư viện test đôi khi khác nhau. Điều quan trọng là hiểu test double đang mô phỏng điều gì, những hành vi nào nó không mô phỏng và test đang chứng minh kết luận nào.

## 5. Ví dụ: kiểm thử dịch vụ báo giá qua các port

Giả sử use case tạo báo giá cần lấy đơn giá, tính giảm giá theo khách hàng và đặt thời điểm hết hạn. Logic của `QuoteService` được viết dựa trên các interface:

```ts
type QuoteItem = {
  sku: string;
  quantity: number;
};

type QuoteInput = {
  customerId: string;
  items: QuoteItem[];
};

type Quote = {
  subtotal: Money;
  discount: Money;
  total: Money;
  expiresAt: Date;
};

class QuoteService {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly discounts: DiscountPolicy,
    private readonly clock: Clock,
  ) {}

  async quote(input: QuoteInput): Promise<Quote> {
    if (input.items.length === 0) {
      throw new Error("EMPTY_ORDER");
    }

    let currency: string | undefined;
    let subtotalMinor = 0;

    for (const item of input.items) {
      if (!Number.isInteger(item.quantity) || item.quantity <= 0) {
        throw new Error("INVALID_QUANTITY");
      }

      const price = await this.catalog.unitPrice(item.sku);
      if (!price) {
        throw new Error("PRODUCT_NOT_FOUND");
      }

      if (currency !== undefined && currency !== price.currency) {
        throw new Error("MIXED_CURRENCIES");
      }

      currency = price.currency;
      subtotalMinor += price.amountMinor * item.quantity;
    }

    const subtotal: Money = {
      amountMinor: subtotalMinor,
      currency: currency!,
    };
    const discount = await this.discounts.discountFor(input.customerId, subtotal);

    if (
      discount.currency !== subtotal.currency ||
      discount.amountMinor < 0 ||
      discount.amountMinor > subtotal.amountMinor
    ) {
      throw new Error("INVALID_DISCOUNT");
    }

    return {
      subtotal,
      discount,
      total: {
        amountMinor: subtotal.amountMinor - discount.amountMinor,
        currency: subtotal.currency,
      },
      expiresAt: new Date(this.clock.now().getTime() + 15 * 60 * 1000),
    };
  }
}
```

Trong ví dụ, `QuoteService` sở hữu logic phối hợp và kiểm tra tính hợp lệ của kết quả giảm giá. Nó không biết catalog được lưu trong PostgreSQL hay dịch vụ ngoài, cũng không tự đọc đồng hồ hệ thống. Việc dùng số tiền ở đơn vị nhỏ nhất (`amountMinor`) giúp tránh phép tính tiền tệ bằng số thực nhị phân trong ví dụ.

## 6. Tạo fake có hành vi đại diện

Fake cho `ProductCatalog` có thể dùng map trong bộ nhớ. Nó cần giữ semantics quan trọng: SKU đã biết trả đơn giá, SKU không biết trả trạng thái không tìm thấy, và dữ liệu trả về không cho caller vô tình sửa dữ liệu nền của fake.

```ts
class FakeProductCatalog implements ProductCatalog {
  private readonly prices: Map<string, Money>;

  constructor(prices: Map<string, Money>) {
    this.prices = new Map(
      [...prices.entries()].map(([sku, price]) => [sku, { ...price }]),
    );
  }

  async unitPrice(sku: string): Promise<Money | undefined> {
    const price = this.prices.get(sku);
    return price ? { ...price } : undefined;
  }
}
```

Fake cho `DiscountPolicy` cho phép test thiết lập mức giảm theo khách hàng:

```ts
class FakeDiscountPolicy implements DiscountPolicy {
  private readonly discounts: Map<string, Money>;

  constructor(discounts: Map<string, Money> = new Map()) {
    this.discounts = new Map(
      [...discounts.entries()].map(([customerId, discount]) => [customerId, { ...discount }]),
    );
  }

  async discountFor(customerId: string, subtotal: Money): Promise<Money> {
    const discount = this.discounts.get(customerId) ?? {
      amountMinor: 0,
      currency: subtotal.currency,
    };

    return { ...discount };
  }
}
```

Fake clock luôn trả về thời điểm được cố định:

```ts
class FixedClock implements Clock {
  constructor(private readonly instant: Date) {}

  now(): Date {
    return new Date(this.instant.getTime());
  }
}
```

Trả về một bản sao `Date` giúp test không thể sửa nhầm thời điểm mà fake đang giữ. Fake clock làm cho thời gian trong test có thể dự đoán và loại bỏ phụ thuộc vào thời điểm chạy thật.

Các fake trên cố ý đơn giản. Chúng mô phỏng phần hợp đồng cần cho logic báo giá, chứ không giả vờ là database, dịch vụ định giá hoặc đồng hồ phân tán đầy đủ.

## 7. Kiểm thử kết quả nghiệp vụ bằng fake

Một test cho báo giá có thể cấu hình dữ liệu đầu vào và xác nhận kết quả quan sát được:

```ts
import { strict as assert } from "node:assert";

const catalog = new FakeProductCatalog(new Map([
  ["BOOK", { amountMinor: 1000, currency: "VND" }],
  ["PEN", { amountMinor: 500, currency: "VND" }],
]));

const discounts = new FakeDiscountPolicy(new Map([
  ["customer-42", { amountMinor: 200, currency: "VND" }],
]));

const clock = new FixedClock(new Date("2026-12-11T09:00:00.000Z"));
const service = new QuoteService(catalog, discounts, clock);

const quote = await service.quote({
  customerId: "customer-42",
  items: [
    { sku: "BOOK", quantity: 2 },
    { sku: "PEN", quantity: 1 },
  ],
});

assert.deepEqual(quote.subtotal, { amountMinor: 2500, currency: "VND" });
assert.deepEqual(quote.discount, { amountMinor: 200, currency: "VND" });
assert.deepEqual(quote.total, { amountMinor: 2300, currency: "VND" });
assert.equal(quote.expiresAt.toISOString(), "2026-12-11T09:15:00.000Z");
```

Test xác nhận kết quả nghiệp vụ: tổng tiền, giảm giá và thời điểm hết hạn. Nó không cần biết `QuoteService` gọi database bằng câu SQL nào hoặc đồng hồ production lấy thời gian từ máy chủ nào.

Các trường hợp khác nên được kiểm thử riêng:

- Danh sách sản phẩm rỗng bị từ chối.
- Số lượng bằng 0, âm hoặc không phải số nguyên bị từ chối.
- SKU không tồn tại tạo lỗi `PRODUCT_NOT_FOUND`.
- Hai sản phẩm khác tiền tệ bị từ chối.
- Giảm giá âm, sai tiền tệ hoặc lớn hơn subtotal bị từ chối.
- Không có mức giảm giá thì dùng kết quả không giảm giá theo hợp đồng.

Mỗi test nên thiết lập state cần thiết ngay trong test và tạo fake mới để tránh rò trạng thái giữa các test.

## 8. Fake cần mô phỏng đúng hợp đồng, không phải mọi chi tiết production

Một fake có hành vi đại diện không phải bản sao thu nhỏ của adapter production. Nó chỉ cần mô phỏng những đặc tính mà consumer được phép dựa vào.

Ví dụ, nếu `ProductCatalog.unitPrice()` quy định SKU không tồn tại trả `undefined`, fake phải trả `undefined`, không ném một lỗi tùy ý. Nếu adapter production quy định lỗi timeout được chuyển thành `CatalogUnavailable`, fake cần có cách cấu hình tình huống đó khi logic ứng dụng xử lý lỗi này.

Một fake repository có thể dùng `Map` trong bộ nhớ, nhưng vẫn cần giữ những semantics liên quan:

- `findById` trả về trạng thái not found theo cùng cách với adapter thật.
- `save` cập nhật bản ghi có cùng ID thay vì luôn tạo bản sao mới nếu hợp đồng là upsert.
- Kết quả đọc không cho caller sửa trực tiếp state nội bộ nếu production trả snapshot hoặc entity tách biệt.
- Quy tắc uniqueness hoặc optimistic version được mô phỏng nếu logic ứng dụng dựa vào chúng.
- Promise và lỗi được biểu diễn đúng với hợp đồng bất đồng bộ.

Nếu production hỗ trợ transaction nhưng fake chỉ ghi từng thao tác riêng lẻ, test có thể không phát hiện lỗi khi một use case cần rollback nhiều cập nhật. Trong trường hợp đó, cần contract/integration test với adapter thật cho transaction semantics hoặc điều chỉnh port để transaction boundary được biểu đạt rõ.

## 9. Dùng contract test để kiểm chứng fake và adapter thật

Contract test là tập kiểm thử xác nhận một implementation tuân theo hợp đồng của port. Có thể chạy cùng bộ kiểm thử hành vi với fake và adapter production được cấu hình trên môi trường test.

Ví dụ, contract của `ProductCatalog` có thể quy định:

1. SKU đã seed trả đúng đơn giá và currency.
2. SKU không tồn tại trả `undefined`.
3. Kết quả không làm thay đổi dữ liệu lưu trữ khi caller sửa object trả về.
4. Lỗi kết nối được chuyển thành loại lỗi đã công bố.

Một bộ kiểm thử dùng factory để tạo implementation:

```ts
type CatalogFactory = () => Promise<ProductCatalog>;

async function productCatalogContract(createCatalog: CatalogFactory) {
  // Factory phải seed SKU BOOK với giá 1000 VND trước khi trả adapter.
  const catalog = await createCatalog();

  const known = await catalog.unitPrice("BOOK");
  assert.deepEqual(known, { amountMinor: 1000, currency: "VND" });

  if (known) {
    known.amountMinor = 1;
    const reread = await catalog.unitPrice("BOOK");
    assert.deepEqual(reread, { amountMinor: 1000, currency: "VND" });
  }

  const missing = await catalog.unitPrice("UNKNOWN");
  assert.equal(missing, undefined);
}
```

Test fake có thể tạo catalog từ map; test adapter production có thể seed một database test và tạo adapter thật. Hai implementation cùng chạy qua những kỳ vọng chung. Các chi tiết riêng như SQL query, connection pool hoặc serialization có thể có test riêng ở tầng adapter.

Contract test giúp phát hiện fake lệch hợp đồng theo thời gian. Khi hợp đồng thay đổi, bộ kiểm thử chung buộc cả fake và adapter thật được cập nhật có chủ đích.

## 10. Điều gì fake không thể chứng minh?

Fake trong bộ nhớ không thể chứng minh các đặc tính vốn thuộc về hạ tầng thật. Một số ví dụ:

| Đặc tính production | Vì sao fake đơn giản không đủ | Kiểm thử bổ sung |
| --- | --- | --- |
| Transaction và rollback | Map trong bộ nhớ không tái hiện transaction của database | Integration test với database test |
| Isolation và locking | Không có concurrency control giống database | Test đồng thời trên adapter thật |
| SQL, index và query plan | Fake không chạy câu SQL | Integration/performance test phù hợp |
| Serialization và protocol | Fake bỏ qua HTTP, broker hoặc driver | Contract test và adapter integration test |
| Timeout, retry và connection failure | Fake có thể trả kết quả ngay lập tức | Test adapter với lỗi giả lập hoặc môi trường kiểm thử |
| Consistency giữa nhiều instance | Một fake trong process không mô phỏng distributed state | Integration test nhiều client/instance hoặc test hạ tầng chuyên biệt |
| Giới hạn tải và độ trễ | Fake thường quá nhanh và không có tài nguyên thật | Load/performance test |

Không nên dùng kết quả unit test với fake để kết luận database transaction, concurrency hoặc độ tin cậy của nhà cung cấp đã đúng. Mỗi loại kiểm thử chỉ hỗ trợ một phạm vi kết luận.

## 11. Khi nào nên dùng stub, fake hay mock?

Hãy chọn test double theo câu hỏi mà bài test cần trả lời:

- Dùng **stub** khi cần ép một dependency trả về một kết quả cụ thể để kiểm tra một nhánh logic.
- Dùng **fake** khi cần nhiều thao tác hoặc state có hành vi nhất quán, ví dụ repository trong bộ nhớ.
- Dùng **mock** khi một tương tác là một phần quan trọng của hợp đồng và cần xác nhận lệnh được gửi đúng cách.
- Dùng **spy** khi cần quan sát một lời gọi hoặc đối số mà không muốn tự viết toàn bộ dependency.
- Dùng **dummy** khi chữ ký yêu cầu một đối tượng nhưng test không sử dụng nó.

Không nên mock mọi dependency chỉ để xác nhận từng lời gọi nội bộ. Test quá tập trung vào thứ tự phương thức có thể thất bại khi refactor dù kết quả nghiệp vụ không đổi. Ưu tiên kiểm tra kết quả và tác dụng phụ quan sát được; kiểm tra tương tác khi tương tác đó có ý nghĩa, chẳng hạn phải gửi khóa idempotency hoặc không được gửi lệnh thanh toán khi dữ liệu đầu vào sai.

## 12. Giữ test deterministic và cô lập

Test với fake nên cho cùng kết quả khi chạy riêng, chạy cả suite hoặc chạy song song. Một số nguyên tắc:

1. Tạo fake mới cho mỗi test hoặc cung cấp reset có kiểm soát.
2. Không dùng biến global mutable làm dữ liệu chung giữa test.
3. Dùng fake clock thay cho thời gian thực khi kiểm tra hạn, lịch hoặc timeout nghiệp vụ.
4. Không gọi mạng thật hoặc chờ khoảng thời gian dài trong unit test.
5. Kiểm soát Promise, callback và thứ tự hoàn tất để tránh test phụ thuộc timing ngẫu nhiên.
6. Dùng dữ liệu test có ý nghĩa và rõ ràng, tránh fixture khổng lồ không liên quan.
7. Khi fake có state, xác định cách clone dữ liệu và cách xử lý mutation.

Với logic phụ thuộc random number, ID generator hoặc environment, có thể tạo port tương ứng nếu các giá trị đó ảnh hưởng kết quả cần kiểm tra. Không cần abstraction hóa mọi hàm tiện ích; chỉ tách những phụ thuộc cần kiểm soát hoặc thay thế để kiểm thử hành vi.

## 13. Kiểm thử logic và kiểm thử adapter ở các tầng khác nhau

Một chiến lược kiểm thử cân bằng có thể chia thành:

| Tầng | Thành phần chính | Dependency thường dùng | Mục tiêu |
| --- | --- | --- | --- |
| Unit/domain test | Quy tắc và đối tượng nghiệp vụ thuần | Giá trị trực tiếp hoặc fake nhỏ | Xác minh bất biến và kết quả logic |
| Application logic test | Use case điều phối | Fake/stub cho port, fake clock | Xác minh luồng nghiệp vụ và xử lý lỗi |
| Contract test | Implementation của port | Fake và adapter production | Xác minh các implementation giữ cùng semantics |
| Adapter integration test | Repository, HTTP client, broker adapter | Hạ tầng test thật hoặc môi trường tương thích | Xác minh mapping, protocol, transaction và lỗi |
| End-to-end test | Luồng người dùng hoặc nghiệp vụ lớn | Các thành phần được tích hợp | Xác minh hệ thống phối hợp ở mức tổng thể |

Unit test với fake nhanh và tập trung. Contract test bảo vệ ranh giới. Integration test kiểm tra các đặc tính không thể mô phỏng đáng tin cậy bằng fake. End-to-end test xác nhận các thành phần ghép lại hoạt động theo luồng quan trọng.

Không cần đưa mọi tổ hợp vào end-to-end test. Hãy đặt kiểm thử ở tầng thấp nhất có thể chứng minh hành vi, và bổ sung test tầng cao hơn cho các rủi ro thuộc tích hợp.

## 14. Các anti-pattern khi tạo triển khai thay thế

**Fake quá đơn giản:** fake luôn trả dữ liệu hợp lệ, không có not found, lỗi hoặc state. Test không bao phủ các nhánh mà adapter thật có thể tạo ra.

**Fake có semantics khác production:** production trả `undefined` khi không tìm thấy nhưng fake ném lỗi; production lưu theo ID nhưng fake luôn append. Test có thể xanh hoặc đỏ vì khác biệt không liên quan.

**Tái tạo toàn bộ database trong fake:** fake trở nên phức tạp, khó tin cậy và lặp lại logic của adapter. Chỉ mô phỏng những quy tắc cần cho consumer; kiểm thử database thật bằng integration test.

**Mock quá sâu:** test xác nhận nhiều lời gọi nội bộ và thứ tự chi tiết. Refactor implementation khiến test hỏng dù hợp đồng và kết quả không đổi.

**Fake dùng chung state giữa test:** thứ tự chạy ảnh hưởng kết quả, khiến test flaky. Cô lập instance và dữ liệu.

**Không kiểm thử adapter production:** unit test với fake không phát hiện mapping SQL, HTTP status, serialization hoặc transaction bị sai. Bổ sung contract và integration test.

**Để fake trôi khỏi hợp đồng:** interface thay đổi nhưng fake không được chạy cùng bộ contract test. Duy trì một bộ test chung cho các implementation quan trọng.

**Đưa chi tiết test vào logic production:** không nên thêm nhánh `if (isTest)` trong nghiệp vụ. Hãy thay dependency tại composition root thông qua DI.

## 15. Quy trình thiết kế và sử dụng fake

Khi muốn kiểm thử logic mà không dùng hạ tầng thật, có thể làm theo quy trình:

1. Xác định hành vi nghiệp vụ cần kiểm tra và kết quả quan sát được.
2. Liệt kê dependency mà logic cần, phân biệt quy tắc thuộc use case với chi tiết hạ tầng.
3. Xác định port có tên và semantics rõ ràng; không sao chép API của SDK nếu không cần.
4. Chọn test double phù hợp: stub cho phản hồi đơn, fake cho state/hành vi, mock cho tương tác có ý nghĩa.
5. Xây fake với dữ liệu xác định, xử lý cả kết quả bình thường và trường hợp biên liên quan.
6. Viết test kiểm tra kết quả nghiệp vụ, lỗi và tác dụng phụ quan sát được.
7. Chạy contract test chung cho fake và adapter production.
8. Bổ sung integration test cho transaction, protocol, concurrency và đặc tính hạ tầng mà fake không thể chứng minh.
9. Cập nhật fake và contract tests khi hợp đồng thay đổi.

Trong code review, hãy yêu cầu người viết test nêu rõ fake đại diện cho phần nào của hợp đồng và phần nào cần kiểm thử bằng adapter thật. Điều này giúp người đọc hiểu giới hạn của bằng chứng kiểm thử.

## 16. Checklist tự đánh giá

Trước khi dựa vào test dùng triển khai thay thế, hãy kiểm tra:

- [ ] Logic cần kiểm thử phụ thuộc vào port hoặc abstraction có ý nghĩa.
- [ ] Adapter production được cung cấp qua composition root hoặc dependency injection.
- [ ] Test double được chọn theo mục đích rõ ràng: dummy, stub, fake, mock hay spy.
- [ ] Fake mô phỏng đúng các kết quả, lỗi, state và semantics mà logic sử dụng.
- [ ] Test bao gồm kết quả bình thường và các trường hợp biên quan trọng.
- [ ] Thời gian, dữ liệu và bất đồng bộ được kiểm soát để test deterministic.
- [ ] State của fake được cô lập giữa các test.
- [ ] Test xác minh hành vi và kết quả nghiệp vụ thay vì phụ thuộc quá mức vào lời gọi nội bộ.
- [ ] Fake và adapter thật cùng được kiểm tra theo hợp đồng chung khi phù hợp.
- [ ] Transaction, concurrency, protocol, serialization và performance được kiểm thử ở tầng thích hợp.
- [ ] Giới hạn của fake được ghi nhận để không suy rộng kết luận ngoài phạm vi test.

## 17. Kết luận

Triển khai thay thế giúp kiểm thử logic nhanh và độc lập khi được cung cấp qua abstraction rõ ràng. Fake có hành vi đại diện cần mô phỏng đúng những kết quả, lỗi, state và semantics mà consumer dựa vào; nó không cần sao chép toàn bộ hạ tầng production. Stub, mock, spy và dummy có mục đích riêng và nên được chọn theo câu hỏi kiểm thử.

Để duy trì độ tin cậy, hãy kiểm tra fake và adapter thật bằng contract test, đồng thời dùng integration test cho những đặc tính chỉ hạ tầng thật mới chứng minh được. Khi đó, kiểm thử với triển khai thay thế giúp bảo vệ logic nghiệp vụ mà vẫn giữ các thành phần liên kết lỏng qua hợp đồng cộng tác ổn định.
