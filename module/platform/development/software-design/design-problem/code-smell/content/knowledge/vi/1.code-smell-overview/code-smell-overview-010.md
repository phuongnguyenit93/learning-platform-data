# Đọc một ví dụ trước và sau thay đổi theo trách nhiệm, phụ thuộc và hành vi

Một đoạn mã có *code smell* chưa chắc chạy sai. Vấn đề thường nằm ở chỗ một thay đổi nhỏ trong yêu cầu có thể buộc lập trình viên sửa nhiều phần không liên quan, khó kiểm thử riêng và dễ vô tình làm đổi hành vi hiện có. Vì thế, khi đọc một bản refactoring, không nên chỉ nhìn xem phương thức có ngắn hơn hay số lớp có nhiều hơn. Cần hỏi ba câu: **trách nhiệm nào đã được tách ra, phụ thuộc nào đã thay đổi và hành vi quan sát được có được giữ nguyên không?**

Bài học thuộc chương **Tổng quan Code Smell**, sử dụng một ví dụ checkout đơn giản để luyện cách đọc mã trước/sau. Cách đọc này áp dụng khi phân tích các dấu hiệu như Long Method, Large Class, Duplicate Code, Feature Envy hoặc Shotgun Surgery: dấu hiệu chỉ là lời mời điều tra; ngữ cảnh, test và chi phí thay đổi mới giúp quyết định có nên refactor.

## 1. Bối cảnh và hợp đồng hành vi

Một dịch vụ nhận giỏ hàng, tính số tiền phải trả, thu tiền, lưu đơn hàng rồi gửi thông báo. Để tập trung vào cấu trúc mã, ví dụ giả định giá đã được hệ thống tin cậy cung cấp và các cổng thanh toán, lưu trữ, gửi thông báo hoạt động qua những interface tối giản. Trong hệ thống thật, xác thực giá từ nguồn đáng tin cậy sẽ là một trách nhiệm riêng.

Quy tắc hiện tại:

1. Giỏ hàng rỗng gây lỗi `EMPTY_CART`. Số lượng phải là số nguyên dương; đơn giá phải là số nguyên không âm, nằm trong miền số nguyên an toàn của JavaScript. Dòng hàng sai gây lỗi `INVALID_ITEM`.
2. `subtotal` bằng tổng `unitPrice × quantity`. Mã `SAVE10` giảm 10% trên `subtotal`, làm tròn xuống đơn vị tiền nguyên; mã khác không được giảm.
3. Phí giao hàng bằng `0` nếu **subtotal trước giảm giá** từ `500_000` trở lên; ngược lại là `30_000`. Tổng tiền bằng `subtotal - discount + shipping`.
4. Theo đúng thứ tự, hệ thống **thu tiền → lưu đơn → gửi thông báo**, sau đó trả về `orderId` và `total`. Nếu một bước I/O ném lỗi, lời gọi checkout cũng ném lỗi. Chưa có cơ chế bù trừ hay thử lại trong ví dụ.

Các kiểu dữ liệu dùng chung cho hai phiên bản (TypeScript):

```ts
type CartLine = {
  sku: string;
  unitPrice: number; // VND, số nguyên
  quantity: number;
};

type CheckoutInput = {
  customerId: string;
  lines: CartLine[];
  coupon?: string;
};

type PriceBreakdown = {
  subtotal: number;
  discount: number;
  shipping: number;
  total: number;
};

type SavedOrder = PriceBreakdown & {
  customerId: string;
  lines: CartLine[];
  paymentId: string;
};

type CheckoutResult = { orderId: string; total: number };

type CheckoutDeps = {
  payments: {
    charge(customerId: string, amount: number): Promise<string>;
  };
  orders: {
    insert(order: SavedOrder): Promise<string>;
  };
  notifications: {
    send(customerId: string, orderId: string, total: number): Promise<void>;
  };
};
```

`CheckoutDeps` đại diện cho các cổng I/O để ví dụ dễ đọc và dễ thay thế bằng fake khi test. Các cổng này là hợp đồng của ví dụ, không ngụ ý rằng mọi dự án đều cần tạo riêng ba tầng abstraction.

## 2. Trước refactoring: một phương thức gánh nhiều lý do thay đổi

```ts
class CheckoutServiceBefore {
  constructor(private readonly deps: CheckoutDeps) {}

  async checkout(input: CheckoutInput): Promise<CheckoutResult> {
    if (input.lines.length === 0) {
      throw new Error("EMPTY_CART");
    }

    let subtotal = 0;
    for (const line of input.lines) {
      if (
        !Number.isSafeInteger(line.unitPrice) ||
        line.unitPrice < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("INVALID_ITEM");
      }
      subtotal += line.unitPrice * line.quantity;
    }

    const discount =
      input.coupon === "SAVE10" ? Math.floor(subtotal * 0.1) : 0;
    const shipping = subtotal >= 500_000 ? 0 : 30_000;
    const total = subtotal - discount + shipping;

    const paymentId = await this.deps.payments.charge(
      input.customerId,
      total
    );
    const orderId = await this.deps.orders.insert({
      customerId: input.customerId,
      lines: input.lines,
      subtotal,
      discount,
      shipping,
      total,
      paymentId,
    });
    await this.deps.notifications.send(input.customerId, orderId, total);

    return { orderId, total };
  }
}
```

Hãy đọc mã theo **lý do phải sửa**, thay vì đếm dòng:

| Nhóm công việc trong `checkout` | Khi nào phải thay đổi? | Phụ thuộc liên quan |
| --- | --- | --- |
| Kiểm tra giỏ hàng, tính tiền hàng, khuyến mãi và phí giao | Đổi quy tắc sản phẩm, voucher, vận chuyển | Dữ liệu và quy tắc giá |
| Thu tiền | Đổi cách thanh toán, mã lỗi hoặc tích hợp cổng thanh toán | `payments`, I/O bất đồng bộ |
| Lưu đơn | Đổi cấu trúc dữ liệu đơn hoặc cách ghi nhận thanh toán | `orders`, I/O bất đồng bộ |
| Gửi xác nhận | Đổi kênh hoặc nội dung thông báo | `notifications`, I/O bất đồng bộ |

Phương thức này chưa nhất thiết là “Long Method” chỉ vì có nhiều dòng. Dấu hiệu có ý nghĩa hơn là **quy tắc tính giá và điều phối tác vụ I/O bị đan vào cùng một nơi**. Nếu quy tắc giá đổi thường xuyên, người sửa giá phải làm việc trong phương thức vừa thanh toán, vừa ghi dữ liệu, vừa gửi thông báo. Test riêng thuật toán giá cũng phải dựng ít nhất bối cảnh của dịch vụ checkout. Đó là bằng chứng về trách nhiệm bị trộn; nếu nhóm thay đổi giá rất hiếm và mã đang ổn định thì lợi ích tách lớp có thể nhỏ.

Trước khi sửa, cần ghi nhận chính xác những gì người dùng hoặc hệ thống bên ngoài quan sát được. Với giỏ hàng có một dòng SKU A, đơn giá `200_000` và số lượng `2`, sử dụng mã `SAVE10`:

| Giá trị | Kết quả hiện tại |
| --- | ---: |
| `subtotal` | 400.000 VND |
| `discount` | 40.000 VND |
| `shipping` | 30.000 VND |
| `total` | **390.000 VND** |

Không thể tùy ý dời ngưỡng miễn phí giao hàng sang *tổng sau giảm giá*: đó là một thay đổi nghiệp vụ, không còn là refactoring giữ hành vi.

## 3. Sau refactoring: tách phần tính giá thuần khỏi điều phối

Ta áp dụng **Extract Class / Extract Function** ở mức vừa đủ: chuyển kiểm tra đầu vào và tính giá vào một thành phần không biết đến thanh toán, cơ sở dữ liệu hay thông báo. `CheckoutServiceAfter` giữ vai trò điều phối các bước I/O. Tên lớp thể hiện trách nhiệm, còn các công thức và thứ tự gọi vẫn giữ nguyên.

```ts
class PriceCalculator {
  calculate(
    lines: ReadonlyArray<CartLine>,
    coupon?: string
  ): PriceBreakdown {
    if (lines.length === 0) {
      throw new Error("EMPTY_CART");
    }

    let subtotal = 0;
    for (const line of lines) {
      if (
        !Number.isSafeInteger(line.unitPrice) ||
        line.unitPrice < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("INVALID_ITEM");
      }
      subtotal += line.unitPrice * line.quantity;
    }

    const discount =
      coupon === "SAVE10" ? Math.floor(subtotal * 0.1) : 0;
    const shipping = subtotal >= 500_000 ? 0 : 30_000;
    const total = subtotal - discount + shipping;

    return { subtotal, discount, shipping, total };
  }
}

class CheckoutServiceAfter {
  constructor(
    private readonly deps: CheckoutDeps,
    private readonly prices: PriceCalculator = new PriceCalculator()
  ) {}

  async checkout(input: CheckoutInput): Promise<CheckoutResult> {
    const quote = this.prices.calculate(input.lines, input.coupon);

    const paymentId = await this.deps.payments.charge(
      input.customerId,
      quote.total
    );
    const orderId = await this.deps.orders.insert({
      customerId: input.customerId,
      lines: input.lines,
      ...quote,
      paymentId,
    });
    await this.deps.notifications.send(
      input.customerId,
      orderId,
      quote.total
    );

    return { orderId, total: quote.total };
  }
}
```

Điểm đáng chú ý là `PriceCalculator.calculate` chỉ nhận dữ liệu cần để tính giá, trả về giá trị và không gọi I/O. Có thể thử hàng chục tình huống giảm giá hoặc ranh giới miễn phí giao hàng bằng test đồng bộ. `CheckoutServiceAfter` vẫn biết thứ tự nghiệp vụ và vẫn phụ thuộc ba cổng I/O; không có tuyên bố rằng mọi phụ thuộc đã biến mất.

### Đọc sự thay đổi trên ba trục

| Trục đánh giá | Trước | Sau | Ý nghĩa |
| --- | --- | --- | --- |
| **Trách nhiệm** | `checkout` vừa tính giá vừa điều phối | `PriceCalculator` tính giá; `CheckoutServiceAfter` điều phối | Một thay đổi về khuyến mãi chủ yếu nằm trong bộ tính giá |
| **Phụ thuộc** | Quy tắc giá nằm trong phương thức phụ thuộc I/O | Bộ tính giá chỉ phụ thuộc dữ liệu; dịch vụ checkout phụ thuộc bộ tính giá và các cổng I/O | Kiểm thử quy tắc giá không cần dựng payment/database/notification |
| **Hành vi trả về** | `{ orderId, total }` | Không đổi | Người gọi vẫn nhận hợp đồng cũ |
| **Hành vi bên ngoài** | Thu tiền → lưu đơn → gửi thông báo | Không đổi | Có thể đối chiếu thứ tự và payload qua fake |
| **Lỗi** | Dữ liệu sai gây lỗi trước I/O; lỗi I/O được ném tiếp | Không đổi | Không vô tình che giấu lỗi hoặc phát sinh side effect mới |

Sơ đồ phụ thuộc ở mức ý tưởng:

```text
Trước:
  CheckoutServiceBefore
    ├─ kiểm tra và quy tắc giá
    ├─ payments (I/O)
    ├─ orders (I/O)
    └─ notifications (I/O)

Sau:
  CheckoutServiceAfter
    ├─ PriceCalculator ──> dữ liệu giỏ hàng (không I/O)
    ├─ payments (I/O)
    ├─ orders (I/O)
    └─ notifications (I/O)
```

Điểm cải thiện không phải ở số mũi tên ít hơn, mà ở **ranh giới phụ thuộc**: phần có nhiều điều kiện tính toán đã tách khỏi phần gây hiệu ứng bên ngoài. Nếu tích hợp với SDK thật, adapter có thể triển khai các cổng I/O đã có; không cần tạo thêm adapter chỉ để “đẹp kiến trúc” khi chưa có nhu cầu.

## 4. Kiểm chứng giữ nguyên hành vi bằng characterization test

*Characterization test* ghi lại những gì phiên bản đang chạy thực sự làm, kể cả quy tắc hơi bất ngờ. Chúng đặc biệt hữu ích khi code smell xuất hiện trong mã cũ và chưa có tài liệu nghiệp vụ đầy đủ. Dưới đây là test minh họa bằng Vitest, dùng **cùng bộ ca kiểm tra** cho cả trước và sau.

```ts
import { describe, expect, it } from "vitest";

function fakeDeps(events: string[]) {
  const saved: SavedOrder[] = [];
  const deps: CheckoutDeps = {
    payments: {
      async charge(_customerId, amount) {
        events.push("charge:" + amount);
        return "pay-1";
      },
    },
    orders: {
      async insert(order) {
        saved.push(order);
        events.push("save:" + order.total);
        return "ord-1";
      },
    },
    notifications: {
      async send(_customerId, _orderId, _total) {
        events.push("notify");
      },
    },
  };
  return { deps, saved };
}

for (const Service of [CheckoutServiceBefore, CheckoutServiceAfter]) {
  describe(Service.name, () => {
    it("giữ nguyên số tiền, bản ghi và thứ tự tác vụ", async () => {
      const events: string[] = [];
      const { deps, saved } = fakeDeps(events);
      const result = await new Service(deps).checkout({
        customerId: "c-1",
        lines: [{ sku: "A", unitPrice: 200_000, quantity: 2 }],
        coupon: "SAVE10",
      });

      expect(result).toEqual({ orderId: "ord-1", total: 390_000 });
      expect(saved[0]).toMatchObject({
        subtotal: 400_000,
        discount: 40_000,
        shipping: 30_000,
        total: 390_000,
        paymentId: "pay-1",
      });
      expect(events).toEqual([
        "charge:390000",
        "save:390000",
        "notify",
      ]);
    });

    it("miễn phí giao theo subtotal trước giảm giá", async () => {
      const events: string[] = [];
      const { deps, saved } = fakeDeps(events);
      await new Service(deps).checkout({
        customerId: "c-1",
        lines: [{ sku: "B", unitPrice: 250_000, quantity: 2 }],
        coupon: "SAVE10",
      });

      expect(saved[0]).toMatchObject({
        subtotal: 500_000,
        discount: 50_000,
        shipping: 0,
        total: 450_000,
      });
    });

    it("từ chối giỏ rỗng trước mọi I/O", async () => {
      const events: string[] = [];
      const { deps } = fakeDeps(events);
      await expect(
        new Service(deps).checkout({ customerId: "c-1", lines: [] })
      ).rejects.toThrow("EMPTY_CART");
      expect(events).toEqual([]);
    });

    it("giữ nguyên lỗi khi gửi thông báo thất bại", async () => {
      const events: string[] = [];
      const { deps } = fakeDeps(events);
      deps.notifications.send = async () => {
        events.push("notify");
        throw new Error("MAIL_FAILED");
      };
      await expect(
        new Service(deps).checkout({
          customerId: "c-1",
          lines: [{ sku: "A", unitPrice: 200_000, quantity: 2 }],
        })
      ).rejects.toThrow("MAIL_FAILED");
      expect(events).toEqual([
        "charge:430000",
        "save:430000",
        "notify",
      ]);
    });
  });
}
```

Trong test cuối, không có voucher nên `total = 400_000 + 30_000 = 430_000`. Thông báo thất bại **sau khi** đã thu tiền và lưu đơn; cả hai phiên bản đều ném `MAIL_FAILED`. Đây là một rủi ro thiết kế đáng giải quyết bằng chiến lược idempotency, transactional outbox hoặc xử lý bất đồng bộ phù hợp, nhưng thay đổi cách phục hồi lỗi phải là một công việc riêng, có yêu cầu và test riêng. Tự ý thêm rollback/refund trong lần refactor này sẽ làm đổi hành vi.

Các ca kiểm thử tiếp theo nên bổ sung mã giảm giá không hợp lệ, số lượng bằng 0/âm, đơn giá không hợp lệ, giỏ nhiều dòng, lỗi ở bước thu tiền và lưu đơn. Với mã thật, so sánh thêm schema đơn, event phát ra, nội dung thông báo, log/audit quan trọng và thời điểm ghi dữ liệu. Các test minh họa trên bảo vệ các hành vi được chọn; chúng **không chứng minh** hai phiên bản tương đương với mọi đầu vào và mọi lỗi hạ tầng.

## 5. Cách đọc một bản refactoring trong review

Một trình tự kiểm tra hữu ích:

1. **Khoanh vùng hành vi cũ.** Xác định input, output, lỗi, công thức, thứ tự I/O và ranh giới giao dịch. Trước tiên viết các test đại diện cho vùng sắp sửa.
2. **Ghi tên lý do thay đổi.** Chỉ ra đoạn nào đổi khi chính sách giá đổi, đoạn nào đổi khi thay cổng thanh toán hoặc mẫu thông báo đổi. Nếu một thành phần có nhiều lý do độc lập, đó là tín hiệu cần xem xét trách nhiệm.
3. **Vẽ phụ thuộc trước/sau.** Thành phần mới có nhận ít dữ liệu hơn, phụ thuộc ít cơ chế hạ tầng hơn và có thể test độc lập không? Hay chỉ chuyển cùng mã sang một lớp “Helper” vẫn cần toàn bộ dịch vụ?
4. **Đối chiếu hành vi.** So sánh công thức, giá trị làm tròn, điều kiện biên, thứ tự side effect và cách lỗi lan truyền. Test cả luồng thành công lẫn thất bại quan trọng.
5. **Đánh giá chi phí.** Tách mã có khiến thay đổi giá dễ hơn và giảm rủi ro thật sự không? Cân nhắc số lớp mới, API công khai, mức ổn định nghiệp vụ, độ phức tạp vận hành và chi phí di chuyển caller.

Trong ví dụ, những việc *không* nên lén làm khi chỉ được yêu cầu refactor là: đổi `subtotal >= 500_000` thành `total >= 500_000`; biến mã coupon không biết thành lỗi; đổi thứ tự lưu đơn và thu tiền; hoặc nuốt lỗi từ dịch vụ gửi thông báo. Chúng có thể là những đề xuất cải tiến hợp lý, nhưng đều cần thảo luận hành vi và kiểm thử riêng.

Đừng suy luận rằng phép đo như số dòng, độ phức tạp vòng lặp, số dependency hoặc mức coverage tự nó chứng minh một code smell. Chúng hỗ trợ tìm điểm nóng. Bằng chứng mạnh hơn là lịch sử thay đổi, lỗi thực tế, thời gian bổ sung test và mức lan truyền sửa đổi giữa các thành phần. Trong một chương trình nhỏ không phát triển thêm quy tắc giá, phiên bản ban đầu vẫn có thể là lựa chọn thực dụng.

## 6. Tự kiểm tra

Trước khi xem đáp án, hãy tự trả lời:

- Nếu chỉ thay ngưỡng miễn phí giao hàng, cần sửa ở đâu trong từng phiên bản? Trong phiên bản sau, có cần fake database hay payment để test công thức này không?
- Nếu email gửi lỗi sau khi đơn đã lưu, bản refactor trên có thay đổi kết quả giao dịch hay cách báo lỗi không?
- Nếu nhóm đề xuất tạo thêm mười interface, năm factory và một service locator, bằng chứng nào cho thấy mức trừu tượng đó xứng đáng?

**Gợi ý đối chiếu:** Trong phiên bản trước, sửa và kiểm thử logic giá ngay trong `CheckoutServiceBefore`; trong phiên bản sau, sửa `PriceCalculator` và có thể test thuần. Lỗi email vẫn lan ra sau khi thu tiền và lưu đơn. Một lớp hoặc interface mới chỉ có giá trị khi tạo ranh giới trách nhiệm, điểm kiểm thử, hoặc khả năng thay thế có nhu cầu cụ thể.

**Điều cần ghi nhớ:** Đọc “trước/sau” không dừng ở việc mã trông gọn hơn. Hãy giải thích được trách nhiệm nào thay đổi, phụ thuộc nào được cô lập, và bằng chứng nào cho thấy **hành vi quan sát được vẫn được bảo toàn**. Đó là nền tảng để nhận diện code smell và chọn kỹ thuật refactoring theo ngữ cảnh, thay vì sửa mã một cách máy móc.
