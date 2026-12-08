# Đánh giá giá trị thực của lớp trung gian đối với bên sử dụng

Một ứng dụng có thể có chuỗi `ReceiptController → ReceiptFacade → OrderManager → OrderService → OrderRepository`. Khi xem mã, ta phát hiện `ReceiptFacade.getOrder(id)` chỉ gọi `OrderManager.getOrder(id)`, còn `OrderManager.getOrder(id)` chỉ gọi tiếp `OrderService.getOrder(id)`. Thêm lớp có thể giúp phân tầng, nhưng ở đây một thay đổi nhỏ đòi hỏi người đọc đi qua nhiều file mà vẫn không biết **tầng nào thực sự chịu trách nhiệm**.

Đây là một ứng viên của code smell **Middle Man** (*trung gian dư thừa*): một thành phần chủ yếu chuyển tiếp các yêu cầu cho thành phần khác mà không còn cung cấp giá trị tương xứng với chi phí của nó. Tuy nhiên, **không phải mọi wrapper mỏng đều xấu**. Một adapter chỉ vài dòng có thể bảo vệ ứng dụng khỏi SDK bên ngoài, giữ API công khai ổn định hoặc ngăn consumer biết cấu trúc dữ liệu nhạy cảm.

Bài thuộc chương **Trung gian dư thừa**, module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp người học nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp thay vì sửa máy móc. Câu hỏi trung tâm của bài:

> **Lớp trung gian có làm bên sử dụng dễ dùng, dễ kiểm thử, ít phụ thuộc và an toàn trước thay đổi hơn không, hay nó chỉ bắt bên sử dụng đi thêm một bước để đến đúng đối tượng cũ?**

Mục tiêu không phải xóa nhiều lớp nhất. Mục tiêu là đánh giá **lợi ích thực mà consumer nhận được**, phân biệt một hợp đồng có nghĩa với một tầng chuyển tiếp hình thức, rồi lựa chọn giữ, thu gọn, thay đổi hoặc bỏ lớp trung gian đúng phạm vi.

## 1. Middle Man là gì?

Middle Man thường biểu hiện bằng một class có nhiều phương thức mà phần lớn chỉ chuyển lời gọi tới một collaborator:

~~~ts
class OrderFacade {
  constructor(private readonly service: OrderService) {}

  findById(id: string) {
    return this.service.findById(id);
  }

  listRecent() {
    return this.service.listRecent();
  }

  countActive() {
    return this.service.countActive();
  }
}
~~~

Trong snippet này, `OrderService` là một service giả định đã có cùng ba phương thức. Không có bước chuyển đổi dữ liệu, validation, chính sách quyền, ranh giới tương thích hay xử lý lỗi được thể hiện. Người đọc phải hỏi: **Tại sao `OrderFacade` tồn tại?**

Đừng trả lời vội bằng số phương thức forwarding. Một wrapper có thể đang thực thi bảo đảm **ở cấu hình hệ thống** (chẳng hạn transaction, proxy runtime, tracing hoặc policy của dependency-injection container) mà thân code không thể hiện rõ. Ngược lại, một class chỉ có một phương thức vẫn có thể là Middle Man nếu nó không che được chi tiết nào và không giúp consumer.

### 1.1. Dấu hiệu cần điều tra

- Nhiều phương thức có chữ ký gần hệt collaborator và thân chỉ gồm `return delegate.method(...)`.
- Một caller cần mở ba đến năm file để tìm phép tính hoặc quyết định nghiệp vụ.
- Lớp trung gian export cả đối tượng nội bộ, nên caller tiếp tục truy cập `result.customer.profile.address`.
- Interface mới chỉ lặp lại public API của lớp gốc, không diễn tả một nhu cầu khác.
- Khi lớp bên dưới đổi chữ ký, cả wrapper và toàn bộ caller vẫn phải sửa.
- Mock trong unit test chủ yếu là các proxy mock truyền tiếp nhau.
- Lớp trung gian giữ state không cần thiết hoặc làm sai phạm vi sống của dependency.
- Không còn consumer nào cần contract tương thích mà lớp từng cung cấp.

**Dấu hiệu là giả thuyết**, không phải kết luận. Hãy xác định lý do tồn tại của lớp và cách nó được sử dụng ở runtime trước khi xóa.

### 1.2. Đối tượng cần đánh giá là một **ranh giới**, không chỉ một class

Có thể tồn tại một lớp ủy quyền do framework sinh ra, decorator hoặc adapter mỏng. Nếu nó giữ một hợp đồng quan trọng thì không nhất thiết là smell. Ngược lại, chuỗi middleware hoặc function thuần chuyển tiếp nhiều bước vẫn có thể tạo chi phí "Middle Man" dù không có class nào.

Ở đây, **bên sử dụng (consumer)** có thể là controller, một module, package khác, ứng dụng khách hoặc test. Mỗi nhóm có kỳ vọng khác nhau; một boundary có giá trị cho public API không nhất thiết tạo giá trị cho helper nội bộ một lần gọi.

## 2. Đánh giá giá trị của lớp trung gian từ góc nhìn consumer

Trước khi thay đổi, chọn một consumer cụ thể và hỏi **nó nhận được lợi ích nào**.

| Loại giá trị | Câu hỏi từ consumer | Ví dụ có giá trị thật | Dấu hiệu chưa tạo giá trị |
| --- | --- | --- | --- |
| **Hợp đồng ổn định** | Thay implementation có buộc tôi sửa không? | `PaymentPort.charge()` giữ kiểu riêng khi SDK đổi | Trả thẳng `SdkChargeResponse` |
| **Giấu biểu diễn** | Tôi có cần biết cấu trúc nội bộ không? | `ReceiptView` chỉ có dữ kiện cần hiển thị | `getOrder().customer.profile` |
| **Ý nghĩa nghiệp vụ** | API có nói rõ tác vụ của tôi không? | `order.confirm()`, `quoteShipping()` | `manager.execute(action, args)` chỉ chuyển tiếp |
| **Chính sách đúng scope** | Có ai kiểm soát quyền/transaction/version không? | Application use case thực thi authorization ở đúng boundary | Wrapper gọi service không kiểm tra gì |
| **Điều phối có ý nghĩa** | Tôi có phải biết thứ tự các bước không? | Use case điều phối load → quyết định → save | Wrapper chỉ gọi đúng một hàm cùng tên |
| **Thay thế/test** | Có thể dùng fake mà không dựng hạ tầng không? | Interface nhỏ, ổn định, nằm ở phía consumer | Interface phụ thuộc nguyên SDK hoặc entity ORM |
| **Khả năng tương thích** | Call site cũ có tiếp tục hoạt động không? | Adapter duy trì API cũ trong migration | Wrapper không còn caller nào phụ thuộc |
| **Vận hành** | Có phục vụ tracing, retry hay caching cần thiết không? | Adapter sở hữu policy timeout và retry có kiểm chứng | Một tầng chỉ log trùng lặp mà không thêm thông tin |

Để kết luận, không cần lớp phải đáp ứng tất cả tiêu chí. **Một giá trị quan trọng được chứng minh** có thể đủ để giữ lớp mỏng. Ngược lại, tên `Facade` hoặc `Service` không phải bằng chứng về giá trị.

### 2.1. Ba câu hỏi ngắn cho review

1. **Nếu bỏ lớp này, consumer mất khả năng gì?** Hợp đồng, che giấu chi tiết, phân quyền, cache, telemetry hay một bảo đảm lỗi?
2. **Nếu dependency phía dưới thay đổi, consumer có phải sửa không?** Nếu vẫn phải sửa đúng các field và kiểu cũ, lớp trung gian chưa cách ly được biến động đó.
3. **Nếu giữ lớp, ai phải đọc và bảo trì nó?** Có thêm mapping, dependency injection, test, tracing và nơi phải sửa chữ ký mà không đổi lợi ích không?

Các câu hỏi này hướng đến **giá trị trên một kịch bản thay đổi**, không chỉ công thức đếm số dòng.

## 3. Phân biệt Middle Man với các mẫu thiết kế hợp lệ

| Mẫu hoặc vai trò | Giá trị thực sự có thể tạo | Khi nào biến thành Middle Man |
| --- | --- | --- |
| **Facade** | Cung cấp giao diện đơn giản cho một subsystem phức tạp | Giao diện chỉ trả nguyên subsystem và bắt consumer tự điều phối |
| **Adapter / Anti-corruption layer** | Chuyển hợp đồng ngoài sang kiểu, lỗi và ngữ nghĩa ứng dụng | Trả nguyên SDK type, giữ nguyên mọi chi tiết ngoài |
| **Application service** | Điều phối use case, transaction, quyền và tác dụng phụ | Không còn use case nào, chỉ gọi một service khác cùng nghĩa |
| **Decorator** | Thêm caching, tracing, validation hoặc retry có chính sách | Tầng thêm không có tác dụng thực hoặc làm trùng behavior |
| **Proxy** | Kiểm soát truy cập, lazy loading, remote invocation, lifecycle | Chỉ thêm một object để gọi tiếp cùng tham chiếu mà không có bảo đảm |
| **Repository/Port** | Che persistence, cho phép test và thay DB | Export toàn bộ ORM query builder/connection cho mọi caller |
| **Compatibility layer** | Duy trì hợp đồng cũ trong migration | Migration đã kết thúc nhưng không còn lý do giữ, chỉ tạo indirection |
| **Value object / projection** | Cung cấp dữ kiện đúng use case, không lộ nguồn nội bộ | Chỉ đóng hộp một entity mutable và trả nguyên entity qua getter |

Một lớp không nhất thiết phải "có thuật toán" mới có ích. **Bảo vệ hướng phụ thuộc** là giá trị kiến trúc quan trọng: core phụ thuộc vào `PaymentPort` do ứng dụng sở hữu, còn adapter biết SDK. Cho dù adapter chỉ chuyển một request, nó có thể bảo vệ contract trước thay đổi của provider.

Ngược lại, `PaymentFacade` và `PaymentManager` cùng public method `charge`, cùng ném lỗi SDK và cùng trả SDK DTO có thể chỉ tăng số bước truy cập.

## 4. Ví dụ trước refactoring: một lớp chuyển tiếp không mang thêm ý nghĩa

Giả sử ứng dụng có chức năng **xem trước nội dung biên nhận** của đơn đã xác nhận. Dữ liệu trong ví dụ:

- Trạng thái đơn: `draft` hoặc `confirmed`.
- Mỗi dòng có đơn giá bằng cent và số lượng.
- Tổng thanh toán bằng tổng dòng hàng cộng phí giao hàng, theo **chính sách minh họa cố định**.
- Chỉ đơn đã xác nhận được hiển thị; đơn không tồn tại phát sinh lỗi.
- Dữ liệu đã được validate trước khi vào các hàm: số lượng là số nguyên dương, đơn giá/phí không âm, phép cộng/nhân nằm trong miền số nguyên an toàn.

Ví dụ không mô tả thuế, giảm giá, tỷ giá, hoàn tiền hoặc tính tiền cho hóa đơn đã thanh toán thực. Với lịch sử giao dịch, cần đọc **số đã chốt** từ nguồn có thẩm quyền, không tự tính lại bằng công thức hôm nay.

### 4.1. Hợp đồng đọc đơn và kiểu dữ liệu

~~~ts
// order-contracts.ts
export type OrderRow = Readonly<{
  orderId: string;
  status: "draft" | "confirmed";
  customer: Readonly<{
    profile: Readonly<{ displayName: string }>;
  }>;
  pricing: Readonly<{
    lines: readonly Readonly<{
      unitPriceCents: number;
      quantity: number;
    }>[];
  }>;
  shippingFeeCents: number;
}>;

export interface OrderReader {
  findById(orderId: string): Promise<OrderRow | undefined>;
}
~~~

`OrderReader` là một cổng đọc dữ liệu được ví dụ giả định đã tồn tại. Implementation có thể là repository, fixture trong test hoặc adapter khác. Nó chưa định nghĩa authorization theo tenant, nên **không được hiểu đây là API an toàn để phục vụ người dùng không được kiểm tra quyền**.

### 4.2. Lớp trung gian chỉ chuyển lời gọi

~~~ts
// order-lookup-facade.ts
import {
  type OrderReader,
  type OrderRow,
} from "./order-contracts";

export class OrderLookupFacade implements OrderReader {
  constructor(private readonly delegate: OrderReader) {}

  findById(orderId: string): Promise<OrderRow | undefined> {
    return this.delegate.findById(orderId);
  }
}
~~~

`OrderLookupFacade` không đổi input, output, ngoại lệ, phân quyền hoặc dữ liệu. Nó không che kiểu nội bộ `OrderRow`. Vì vậy, trong phạm vi ví dụ, nó **chưa đưa ra giá trị hiển nhiên nào cho consumer**.

### 4.3. Quy tắc định dạng biên nhận

~~~ts
// receipt-format.ts
import { type OrderRow } from "./order-contracts";

export function formatReceiptPreview(order: OrderRow): string {
  if (order.status !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  const itemsCents = order.pricing.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  const payableCents = itemsCents + order.shippingFeeCents;

  return (
    "Receipt " + order.orderId + " for " +
    order.customer.profile.displayName +
    ": " + payableCents + " cents"
  );
}
~~~

`formatReceiptPreview` là một hàm cụ thể dùng chung ở **cả hai phương án** để tập trung đánh giá tầng chuyển tiếp. Hàm vẫn phụ thuộc schema `OrderRow` — đó là một vấn đề khác cần xem xét nếu mục tiêu kế tiếp là **giảm Inappropriate Intimacy**, không phải lý do để kết luận giữ `OrderLookupFacade`.

### 4.4. Consumer đi qua lớp chuyển tiếp

~~~ts
// receipt-preview-before.ts
import { OrderLookupFacade } from "./order-lookup-facade";
import { formatReceiptPreview } from "./receipt-format";

export class ReceiptPreviewBefore {
  constructor(private readonly orders: OrderLookupFacade) {}

  async preview(orderId: string): Promise<string> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");
    return formatReceiptPreview(order);
  }
}
~~~

Đường đi:

~~~text
ReceiptPreviewBefore.preview(id)
  → OrderLookupFacade.findById(id)
    → OrderReader.findById(id)
  → formatReceiptPreview(order)
~~~

`OrderLookupFacade` không làm thay đổi kết quả hoặc ranh giới bảo vệ, nhưng phải được khởi tạo, đăng ký DI và mock/test nếu kiến trúc kiểm thử bắt mock các lớp giữa. Nếu một hàm ở `OrderReader` đổi chữ ký, facade nhiều khả năng cũng phải đổi.

### 4.5. Điều gì vẫn cần xác minh trước khi xóa?

Không nên xóa ngay chỉ vì thấy thân phương thức một dòng. Trong hệ thống thật, phải kiểm tra:

- Facade có phải **public API** đã xuất bản cho package khác?
- Có decorator/AOP interceptor gắn vào lớp để kiểm tra quyền, transaction hoặc đo tracing?
- Constructor có quản lý scope/lifecycle, lazy init hoặc cleanup không?
- Runtime có dùng metadata reflection/DI token chính xác của lớp không?
- Có test hoặc plugin phụ thuộc vào danh tính và thứ tự gọi qua facade không?
- Lớp này có đang là chỗ **chuyển đổi hợp đồng trong roadmap** với phiên bản tương thích cần giữ không?

Nếu không có những giá trị ấy, loại bỏ tầng forwarding là một ứng viên tốt. Nếu có, cần đánh giá tác dụng thực của chúng trước khi sửa.

## 5. Sau refactoring: consumer phụ thuộc trực tiếp vào hợp đồng đã có

Vì `OrderReader` đã là một interface rõ ràng và `OrderLookupFacade` không thêm behavior, ta có thể nhận `OrderReader` trực tiếp.

~~~ts
// receipt-preview-after.ts
import { type OrderReader } from "./order-contracts";
import { formatReceiptPreview } from "./receipt-format";

export class ReceiptPreviewAfter {
  constructor(private readonly orders: OrderReader) {}

  async preview(orderId: string): Promise<string> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");
    return formatReceiptPreview(order);
  }
}
~~~

Với phạm vi này, **hàm `preview` vẫn giữ cùng hành vi**:

- Nhận đúng một `orderId`.
- Gọi `findById` một lần.
- Trả cùng chuỗi khi có đơn confirmed.
- Ném `Order not found` với đơn không tồn tại.
- Ném `Receipt requires confirmed order` với đơn draft.
- Không thêm side effect mới.

Đường đi ngắn hơn:

~~~mermaid
flowchart LR
    subgraph Before["Trước: forwarding"]
      A["ReceiptPreviewBefore"] --> B["OrderLookupFacade"]
      B --> C["OrderReader"]
      A --> D["formatReceiptPreview"]
    end
    subgraph After["Sau: dùng cổng hiện có"]
      E["ReceiptPreviewAfter"] --> F["OrderReader"]
      E --> G["formatReceiptPreview"]
    end
~~~

**Phạm vi lợi ích:** ta bỏ được **một tầng chuyển tiếp trong luồng đọc đơn**. Ta **chưa** giải quyết việc `formatReceiptPreview` biết schema nội bộ, chưa thêm authorization hoặc chính sách lịch sử. Đây là giới hạn cần ghi rõ, tránh tuyên bố "đã giảm mọi coupling" chỉ vì số class ít hơn.

### 5.1. Cẩn trọng với việc xóa `OrderLookupFacade` thật

Các file `*-before.ts` và `*-after.ts` trong bài là hai phiên bản minh họa để so sánh; trong hệ thống thật, nên **thay implementation tại public entry hiện có** thay vì nhất thiết đổi tên class/module mà caller bên ngoài đang import.

Nếu `OrderLookupFacade` thực sự là một entry công khai, có thể tạm giữ compatibility facade rồi chuyển các consumer nội bộ sang `OrderReader`. Đừng xóa hoặc đổi public type trong cùng PR mà không xem phiên bản hợp đồng và consumer.

### 5.2. Một lưu ý khác: interface không tự giải quyết quyền truy cập

`OrderReader` chỉ mô tả đọc đơn theo ID. Nếu `ReceiptPreviewAfter` nằm trong API đa tenant, phải xác định ranh giới **xác thực/ủy quyền** để không cho người dùng tenant A đọc đơn tenant B. Việc bỏ một facade không được phép bỏ luôn kiểm tra quyền vốn tồn tại ở cấu hình hoặc interceptor; và ví dụ này không được dùng nguyên dạng làm endpoint công khai.

## 6. Test: loại lớp trung gian có giữ nguyên hành vi quan sát được?

Một refactoring an toàn cần test **tại entry consumer**, không chỉ test rằng `OrderFacade.findById` gọi `delegate.findById`.

### 6.1. Test giá trị, lỗi và số lần đọc

Giả sử các file TypeScript ở mục 4 và 5 nằm cạnh nhau. Ví dụ với Vitest:

~~~ts
// receipt-preview.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  type OrderReader,
  type OrderRow,
} from "./order-contracts";
import { OrderLookupFacade } from "./order-lookup-facade";
import { ReceiptPreviewBefore } from "./receipt-preview-before";
import { ReceiptPreviewAfter } from "./receipt-preview-after";

const confirmed: OrderRow = {
  orderId: "ord-1",
  status: "confirmed",
  customer: { profile: { displayName: "Lan" } },
  pricing: {
    lines: [
      { unitPriceCents: 1_000, quantity: 2 },
      { unitPriceCents: 500, quantity: 1 },
    ],
  },
  shippingFeeCents: 300,
};

function makeReader() {
  return {
    findById: vi.fn(async (id: string) =>
      id === "ord-1" ? confirmed : undefined
    ),
  } satisfies OrderReader;
}

describe("Remove Middle Man: receipt preview", () => {
  it("giữ cùng nội dung và chỉ đọc một lần", async () => {
    const oldReader = makeReader();
    const oldConsumer = new ReceiptPreviewBefore(
      new OrderLookupFacade(oldReader)
    );
    const newReader = makeReader();
    const newConsumer = new ReceiptPreviewAfter(newReader);

    const before = await oldConsumer.preview("ord-1");
    const after = await newConsumer.preview("ord-1");

    expect(before).toBe(
      "Receipt ord-1 for Lan: 2800 cents"
    );
    expect(after).toBe(before);
    expect(oldReader.findById).toHaveBeenCalledExactlyOnceWith(
      "ord-1"
    );
    expect(newReader.findById).toHaveBeenCalledExactlyOnceWith(
      "ord-1"
    );
  });

  it("giữ lỗi khi không tìm thấy", async () => {
    const old = new ReceiptPreviewBefore(
      new OrderLookupFacade(makeReader())
    );
    const next = new ReceiptPreviewAfter(makeReader());

    await expect(old.preview("missing"))
      .rejects.toThrow("Order not found");
    await expect(next.preview("missing"))
      .rejects.toThrow("Order not found");
  });

  it("giữ lỗi cho đơn chưa xác nhận", async () => {
    const draft: OrderRow = {
      ...confirmed,
      status: "draft",
    };
    const reader: OrderReader = {
      async findById() {
        return draft;
      },
    };

    await expect(new ReceiptPreviewBefore(
      new OrderLookupFacade(reader)
    ).preview("ord-1")).rejects.toThrow(
      "Receipt requires confirmed order"
    );

    await expect(new ReceiptPreviewAfter(reader).preview("ord-1"))
      .rejects.toThrow("Receipt requires confirmed order");
  });
});
~~~

`toHaveBeenCalledExactlyOnceWith` được Vitest cung cấp ở những phiên bản hỗ trợ matcher này. Nếu dự án dùng phiên bản Vitest chưa có matcher đó, thay bằng `toHaveBeenCalledTimes(1)` kết hợp `toHaveBeenCalledWith("ord-1")`; **không đổi ý nghĩa test chỉ vì phiên bản thư viện**.

Ở đây test dùng cùng hàm định dạng `formatReceiptPreview`, nên chứng minh được rằng **việc bỏ tầng forwarding không làm thay đổi giá trị/lỗi trong phạm vi đã thử**. Không nên suy rằng test này chứng minh authorization hay giao dịch lưu trữ của ứng dụng thật.

### 6.2. Test equivalence không phải lưới an toàn duy nhất

Nếu cả bản trước và sau đều gọi **cùng một công thức sai**, test so sánh có thể vẫn xanh. Cần có **test nghiệp vụ độc lập** với kết quả mong đợi, ví dụ 1.000 × 2 + 500 × 1 + 300 = 2.800 cent, và test status dựa trên hợp đồng đã xác nhận.

Ngoài ra cần phân biệt:

- **Characterization test:** ghi nhận behavior hiện có, kể cả điều đáng ngờ.
- **Contract test:** xác nhận entry public mà các consumer dựa vào.
- **Unit test:** kiểm tra logic và sự phối hợp của class đang sửa.
- **Integration test:** kiểm tra DI wiring, interceptor, repository, authorization và các ranh giới runtime.

Một công cụ refactoring hoặc một test fake không thể chứng minh mọi cấu hình chạy thật đều giữ nguyên behavior.

### 6.3. Đường đi runtime cũng là hợp đồng trong một số hệ thống

Nếu wrapper từng được gắn decorator hoặc instrumentation:

~~~text
ReceiptPreview
    ↓
@RequiresPermission + @Transactional
OrderLookupFacade
    ↓
Repository
~~~

xóa wrapper có thể làm mất **permission check, transaction hoặc span tracing**, dù `findById` vẫn trả cùng một object ở unit test. Phải kiểm tra cấu hình và integration test. Nếu chính sách đó có giá trị, có thể **giữ wrapper** hoặc **chuyển chính sách tới boundary đúng hơn**, nhưng không được âm thầm loại bỏ.

## 7. Khi nào một lớp mỏng là hợp đồng tốt thay vì Middle Man?

Ví dụ thứ hai tập trung vào **giá trị cho bên sử dụng**: một màn hình biên nhận muốn nhận các dữ kiện ổn định, không muốn biết cách dữ liệu đơn hàng được lưu.

Trong ví dụ trước, `ReceiptPreviewAfter` đã bỏ `OrderLookupFacade`, nhưng `formatReceiptPreview` vẫn đọc:

~~~ts
order.customer.profile.displayName
order.pricing.lines
order.shippingFeeCents
~~~

Nếu schema trong repository đổi, formatter vẫn phải sửa. Tình huống này có thể cần một **query/projection layer có trách nhiệm thật**; đây là **một mục tiêu refactoring riêng**, không phải điều kiện bắt buộc để xóa forwarding.

### 7.1. Hợp đồng consumer thực sự cần

~~~ts
// receipt-view.ts
export type ReceiptView = Readonly<{
  orderId: string;
  recipientName: string;
  payableCents: number;
}>;

export interface ReceiptViewReader {
  getReceiptView(orderId: string): Promise<ReceiptView>;
}

export function renderReceiptView(view: ReceiptView): string {
  return (
    "Receipt " + view.orderId + " for " +
    view.recipientName + ": " +
    view.payableCents + " cents"
  );
}
~~~

Một consumer dùng `ReceiptView` không cần biết `customer.profile`, `pricing.lines` hoặc `shippingFeeCents`. Điều nó biết là **hợp đồng dữ kiện hiển thị**. Cách đọc và định dạng có thể phát triển riêng.

### 7.2. Query service có công việc cụ thể

~~~ts
// receipt-query.ts
import { type OrderReader } from "./order-contracts";
import {
  type ReceiptView,
  type ReceiptViewReader,
} from "./receipt-view";

export class ReceiptQuery implements ReceiptViewReader {
  constructor(private readonly orders: OrderReader) {}

  async getReceiptView(orderId: string): Promise<ReceiptView> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");
    if (order.status !== "confirmed") {
      throw new Error("Receipt requires confirmed order");
    }

    const itemsCents = order.pricing.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );

    // Bản xem nhỏ với field primitive: không lộ OrderRow.
    return Object.freeze({
      orderId: order.orderId,
      recipientName: order.customer.profile.displayName,
      payableCents: itemsCents + order.shippingFeeCents,
    });
  }
}
~~~

`ReceiptQuery` vẫn **ủy quyền thao tác đọc** cho `OrderReader`, nhưng có thêm hành vi rõ:

1. Định nghĩa điều kiện tạo biên nhận từ đơn đã xác nhận.
2. Chuyển dữ liệu nội bộ sang `ReceiptView` được công bố.
3. Giấu cấu trúc `OrderRow` và làm rõ đơn vị tiền.
4. Tập trung công thức minh họa thay vì để nhiều renderer tự cộng.
5. Giữ lỗi được xác định cho trường hợp không tìm thấy/chưa xác nhận.

Đó là giá trị **có thể kiểm chứng từ phía consumer**: renderer/test không cần dựng cả object order và không bị tác động bởi thay đổi vị trí lưu tên người nhận.

### 7.3. Consumer mới không cần biết schema

~~~ts
// receipt-preview-view.ts
import {
  type ReceiptViewReader,
  renderReceiptView,
} from "./receipt-view";

export class ReceiptPreviewFromView {
  constructor(private readonly receipts: ReceiptViewReader) {}

  async preview(orderId: string): Promise<string> {
    const view = await this.receipts.getReceiptView(orderId);
    return renderReceiptView(view);
  }
}
~~~

Nếu mục tiêu chỉ là màn hình biên nhận, lớp `ReceiptPreviewFromView` cũng cần được đánh giá: liệu một controller/handler có thể gọi `ReceiptViewReader` và `renderReceiptView` trực tiếp mà không cần một lớp riêng? **Đừng tạo Middle Man mới ngay khi đang giới thiệu boundary hữu ích.** Giữ nó nếu còn trách nhiệm riêng như routing/use-case orchestration hoặc hợp đồng public; nếu chỉ forward, có thể inline.

### 7.4. Đường phụ thuộc có ý nghĩa

~~~mermaid
flowchart TD
    A["Receipt consumer"] --> B["ReceiptViewReader + ReceiptView"]
    C["ReceiptQuery"] -. "implements" .-> B
    C --> D["OrderReader"]
    D --> E["OrderRow nội bộ"]
    F["Renderer"] --> B
~~~

Trong cấu trúc này, **consumer không import `OrderRow`**. Nếu `OrderRow` đổi từ `customer.profile.displayName` sang `recipient.label`, chỉ thành phần mapping thích hợp cần được sửa, miễn ngữ nghĩa tên người nhận không đổi.

`ReceiptQuery` có thể chỉ dài vài chục dòng nhưng **che được biến động thật**. Đây là lý do "class có bao nhiêu dòng forwarding" không đủ quyết định có phải Middle Man hay không.

### 7.5. Test thể hiện giá trị cho consumer

~~~ts
// receipt-view.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  type ReceiptView,
  type ReceiptViewReader,
} from "./receipt-view";
import { ReceiptPreviewFromView } from "./receipt-preview-view";

describe("receipt consumer chỉ biết contract của mình", () => {
  it("dùng fake nhỏ, không tạo graph OrderRow", async () => {
    const view: ReceiptView = {
      orderId: "ord-1",
      recipientName: "Lan",
      payableCents: 2_800,
    };
    const getReceiptView = vi.fn(async (_id: string) => view);
    const reader: ReceiptViewReader = { getReceiptView };
    const preview = new ReceiptPreviewFromView(reader);

    expect(await preview.preview("ord-1")).toBe(
      "Receipt ord-1 for Lan: 2800 cents"
    );
    expect(getReceiptView).toHaveBeenCalledWith("ord-1");
  });
});
~~~

Test này chứng minh **độ nhỏ của dependency ở consumer**, không tự bảo đảm projector đúng hoặc dữ liệu được phân quyền. Cần test `ReceiptQuery` và repository adapter riêng, cùng integration test cho quyền truy cập ở ranh giới thật.

## 8. Bài thử thay đổi: một phép kiểm chứng giá trị rất thực dụng

Giả sử đội lưu trữ quyết định đổi cách biểu diễn đơn:

~~~text
OrderRow v1:
  customer.profile.displayName
  pricing.lines
  shippingFeeCents

OrderRow v2:
  recipient.label
  amounts.itemsCents
  amounts.deliveryCents
~~~

Với `OrderLookupFacade` chỉ trả nguyên `OrderRow`, formatter vẫn phải biết cấu trúc v2. Facade **không giúp consumer** tránh được thay đổi.

Với `ReceiptQuery` trả `ReceiptView`, renderer vẫn đọc `recipientName` và `payableCents`; bộ chuyển đổi ở query/adapter được sửa để hiểu v2. Lợi ích có thể quan sát qua **phạm vi file và test cần sửa**.

| Điều thay đổi | Facade chỉ forwarding | Query/projection có hợp đồng |
| --- | --- | --- |
| Storage đổi tên field `profile.displayName` | Renderer phải cập nhật | Query/adapter cập nhật; renderer có thể giữ nguyên |
| Dữ liệu chứa cấu trúc lồng khác | Caller tiếp tục biết chi tiết mới | Caller chỉ biết `ReceiptView` |
| Test renderer | Vẫn dựng `OrderRow` | Dùng một view nhỏ |
| Đổi công thức tổng đang lặp nhiều renderer | Nhiều nơi có thể phải sửa | Có một điểm chuyển đổi có thẩm quyền trong phạm vi ví dụ |
| Thêm logic trình bày theo màn hình | Dùng code của mỗi renderer | Vẫn do từng renderer quyết định |
| Giá trị boundary | Chủ yếu đường gọi dài hơn | Giảm phụ thuộc biểu diễn và fixture coupling |

Đây là **một phép thử thiết kế minh họa**, không phải số liệu thu được từ repository thật. Khi áp dụng, nên đo bằng PR hoặc một nhánh thử schema nhỏ và xác minh không có consumer ngoài phạm vi còn import kiểu nội bộ.

### 8.1. Cẩn trọng về tiền đã chốt và dữ liệu lịch sử

Nếu `OrderRow v2` có `amounts.itemsCents` đã chốt, việc đổi phép tính từ cộng từng dòng sang đọc tổng đã chốt **chỉ bảo toàn hành vi khi hai nguồn có ngữ nghĩa và thời điểm tương đương**. Nếu có giảm giá, thuế hoặc điều chỉnh, hai số có thể khác nhau. Khi đó cần test nghiệp vụ, migration hoặc policy version, không được gọi là một refactor biểu diễn đơn thuần.

### 8.2. Hợp đồng mới có thể trở thành Middle Man về sau

`ReceiptQuery` có giá trị hôm nay vì nó chuyển đổi một cấu trúc nội bộ thay đổi độc lập. Nếu sau này `OrderReader` trực tiếp trả đúng `ReceiptView` ổn định và mọi logic trạng thái đã được đặt ở nơi phù hợp, `ReceiptQuery` có thể chỉ còn `return reader.getReceiptView(id)`. Khi đó **đánh giá lại** giá trị của lớp; pattern không cấp quyền tồn tại vĩnh viễn.

## 9. Lớp mỏng vẫn có thể là ranh giới quan trọng

Không nên xóa một lớp chỉ vì phần lớn code là delegation. Hãy xem những trường hợp sau.

### 9.1. Adapter chống phụ thuộc SDK bên ngoài

~~~ts
// Hợp đồng thuộc ứng dụng.
export type ChargeResult = Readonly<{
  transactionId: string;
  state: "accepted" | "declined";
}>;

export interface PaymentPort {
  charge(
    amountCents: number,
    idempotencyKey: string
  ): Promise<ChargeResult>;
}
~~~

Một adapter có thể thực hiện:

~~~ts
// Các kiểu SDK giả định để minh họa ranh giới.
type SdkCharge = Readonly<{
  ref: string;
  outcome: "ok" | "no";
}>;

interface PaymentSdkClient {
  createCharge(input: {
    amountMinor: number;
    key: string;
  }): Promise<SdkCharge>;
}

export class SdkPaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: PaymentSdkClient) {}

  async charge(
    amountCents: number,
    idempotencyKey: string
  ): Promise<ChargeResult> {
    const sdkResult = await this.sdk.createCharge({
      amountMinor: amountCents,
      key: idempotencyKey,
    });
    return {
      transactionId: sdkResult.ref,
      state: sdkResult.outcome === "ok"
        ? "accepted"
        : "declined",
    };
  }
}
~~~

Đây là một adapter **có giá trị thật**: consumer phụ thuộc vào `ChargeResult` và `PaymentPort`, không vào `SdkCharge`. Nếu provider đổi trường `ref` sang `transactionReference`, chỉ adapter chịu trách nhiệm mapping.

Đoạn mã là **ví dụ cấu trúc**, chưa bao gồm validate đơn vị tiền/giới hạn, xử lý timeout, lỗi, retry hay đảm bảo idempotency thực tế. Những yêu cầu ấy phải được thiết kế/test theo contract provider; không tự coi adapter này là implementation thanh toán production hoàn chỉnh.

### 9.2. Wrapper kiểm soát quyền hoặc giao dịch

Nếu một API đọc biên nhận kiểm tra tenant đã xác thực và trạng thái quyền trước khi trả dữ liệu, wrapper có thể đóng vai **application boundary có thẩm quyền**, dù nó sau đó chỉ gọi repository. Xóa nó mà chuyển thẳng đến repository có thể bỏ qua authorization.

Ngược lại, chỉ đặt tên `AuthorizedOrderFacade` không chứng minh có phân quyền: cần test rằng người dùng **không được phép** không thể lấy dữ liệu và nguồn tenant không đến từ một tham số client tùy ý.

### 9.3. Compatibility adapter trong giai đoạn migration

Một wrapper có thể tạm chuyển `oldCharge(amount, customerId)` sang `PaymentPort.charge(amount, idempotencyKey)` với dữ liệu được chuẩn bị hợp lệ. Giá trị của nó là **giữ caller cũ hoạt động** trong khi package được chuyển. Nó có thể bị loại bỏ **sau khi hết consumer** và đã qua giai đoạn deprecation.

Không nên bỏ wrapper trước khi biết ứng dụng ngoài hoặc plugin nào đang dùng; cũng không nên giữ mã legacy vô hạn mà không biết chi phí bảo trì và kế hoạch loại bỏ.

### 9.4. Decorator cho caching, tracing hoặc resilience

Một `CachedCatalogReader` có thể triển khai cùng interface `CatalogReader` và gọi tiếp tới delegate khi cache miss. Lớp này có **quy tắc cache rõ**; consumer được hưởng hành vi khác mà không cần biết cache.

Nhưng phải xét stale data, invalidation, phân vùng tenant, key và tính đồng thời. Một decorator log mỗi lời gọi nhưng trùng hoàn toàn với tracing của nền tảng có thể là chi phí không cần thiết — cần đo giá trị observability, không suy đoán.

## 10. Middle Man và các code smell liên quan

| Code smell | Mối liên hệ | Cách phân biệt |
| --- | --- | --- |
| **Middle Man** | Thành phần chủ yếu chuyển tiếp mà không thêm ranh giới có giá trị | Hỏi consumer mất gì nếu bỏ nó |
| **Inappropriate Intimacy** | Caller biết quá nhiều chi tiết của thành phần khác | Thêm forwarding getter có thể **không** sửa được intimacy |
| **Message Chains** | `a.getB().getC().getD()` làm lộ đường đi nội bộ | Một query có tên hoặc projection có thể che đường đi |
| **Feature Envy** | Method ngoài dùng nhiều trạng thái của một entity | Cân nhắc Move Method nếu thuộc invariant, hoặc policy riêng nếu độc lập |
| **Data Class** | Entity chỉ chứa field/getter còn hành vi bị đẩy ra ngoài | Không sửa bằng cách thêm facade chuyển tiếp giữa các setter |
| **Large Class** | Một manager làm nhiều việc nên team tạo proxy cho mọi phương thức | Proxy không tự tách trách nhiệm của manager |
| **Long Method** | Đường đi dài qua nhiều lớp có thể che một quy trình phức tạp | Cần xem trách nhiệm, không chỉ đếm bước gọi |
| **Duplicate Code** | Nhiều wrapper lặp cùng mapping hoặc guard | Gom quy tắc chung khi đúng cùng semantics, không trộn policy khác nhau |
| **Shotgun Surgery** | Đổi một chữ ký phải sửa cả chuỗi facade/service/manager | Giảm tầng forwarding hoặc đặt contract ổn định |
| **Speculative Generality** | Tạo interface/factory/proxy chỉ để dự phòng biến thể chưa có | Hỏi có yêu cầu thay đổi và consumer thực tế không |

Đừng xem **Remove Middle Man** và **Hide Delegate** là hai mệnh lệnh mâu thuẫn. Một khi caller biết quá sâu cấu trúc nội bộ, *Hide Delegate* có thể thêm một API mang ngữ nghĩa và giảm coupling. Khi wrapper chỉ lặp lại mọi method của delegate, *Remove Middle Man* có thể giảm chi phí. Hai kỹ thuật giải quyết **những tình huống khác nhau**.

## 11. Cần đánh giá cả chi phí của lớp trung gian

### 11.1. Chi phí hiểu và điều hướng

Mỗi tầng có thể thêm một file cần mở, một nơi gắn breakpoint và một tên tương tự gây nhầm: `OrderFacade`, `OrderManager`, `OrderService`. Nếu không có hợp đồng hoặc trách nhiệm riêng, việc tra nguyên nhân lỗi trở nên dài hơn.

### 11.2. Chi phí thay đổi API

Khi `findById(id)` đổi thành `findById(id, includeArchived)`, mọi forwarding method phải được cập nhật. Nếu có sáu tầng mà đều chỉ chuyển tiếp, một thay đổi nhỏ làm tăng số file và kiểm thử cần sửa. Đó có thể là **Shotgun Surgery** do tầng trung gian tạo ra.

### 11.3. Chi phí runtime và cấp phát

Một lời gọi function bổ sung thường không phải vấn đề lớn trong ứng dụng nghiệp vụ thông thường. Không nên viện dẫn hiệu năng mà không đo. Nhưng proxy động, serialization, remote hop, nhiều promise wrapper hoặc tracing trùng có thể tạo chi phí đáng kể trong hot path.

Nếu lớp trung gian tạo network request khác thay vì chỉ gọi một function cục bộ, nó **không còn là một tầng "miễn phí"**. Cần kiểm tra latency, retry, timeout và failure boundary trước khi thay đổi.

### 11.4. Chi phí test và cấu hình

Nhiều tầng buộc test dựng chuỗi mock hoặc DI container sâu, khiến test tập trung vào cách wiring hơn là hành vi. Ngược lại, một interface đúng phía consumer có thể **giảm** fixture cost. Đếm số mock không đủ; phải xem **mock đại diện cho hợp đồng có giá trị hay chỉ chuyển lời gọi**.

### 11.5. Rủi ro an toàn khi bỏ nhầm boundary

Một lớp mỏng có thể là nơi duy nhất thực thi check quyền, giữ transaction, chuyển đổi lỗi hoặc làm idempotency. Xóa nó theo quy tắc "method chỉ một dòng" có thể khiến behavior sai nhưng unit tests thông thường vẫn xanh.

**Kết luận:** đánh giá cả **chi phí duy trì** và **giá trị bảo đảm**. Không xóa tầng chỉ để tiết kiệm vài microsecond nếu chưa có số đo và chưa kiểm tra hợp đồng.

## 12. Quy trình quyết định giữ, thu gọn hay bỏ lớp trung gian

~~~mermaid
flowchart TD
    A["Nghi ngờ Middle Man"] --> B["Liệt kê consumer và những method chỉ forwarding"]
    B --> C["Tìm contract, policy, lifecycle và interceptor"]
    C --> D{"Consumer nhận giá trị thật từ boundary?"}
    D -- "Có" --> E["Giữ hoặc làm rõ contract; test giá trị đó"]
    D -- "Không rõ" --> F["Chọn kịch bản thay đổi để kiểm chứng"]
    F --> G{"Khi delegate đổi, wrapper che được thay đổi?"}
    G -- "Có" --> E
    G -- "Không" --> H["Cân nhắc Remove Middle Man / Inline"]
    D -- "Không" --> H
    H --> I["Kiểm tra public API, DI, auth, transaction, tracing"]
    I --> J{"Bỏ tầng có làm đổi hành vi quan sát được?"}
    J -- "Có" --> K["Giữ adapter hoặc tách migration có chủ đích"]
    J -- "Không" --> L["Chuyển caller trực tiếp sang contract phù hợp"]
    L --> M["Unit, contract và integration tests"]
    E --> M
    K --> M
    M --> N["Đo phạm vi thay đổi và chi phí đọc/test"]
~~~

### Bước 1 — Liệt kê những bên gọi thực sự

Ghi rõ service nội bộ, controller, package ngoài, SDK adapter, job, plugin và test đang dùng wrapper. Đừng chỉ tìm chỗ khởi tạo trong một thư mục: DI container, reflection hoặc plugin có thể tạo instance gián tiếp.

### Bước 2 — Xác nhận trách nhiệm của wrapper

Đọc contract, các method và cấu hình runtime. Hỏi wrapper có **biến đổi dữ liệu, kiểm soát quyền, bảo vệ hợp đồng, điều phối use case, cache, retry, logging, transaction hoặc lifecycle** không. Nhiều chức năng có thể nằm ngoài thân method thông qua decorator/config.

### Bước 3 — Mô tả một thay đổi đại diện

Ví dụ `OrderReader.findById` đổi cách lưu hoặc tên trường; nếu facade trả nguyên `OrderRow`, renderer vẫn phải sửa. Hoặc thay SDK payment; nếu adapter trả kiểu miền ứng dụng, các caller không phải sửa. So sánh **phạm vi ảnh hưởng đến consumer** trong hai phương án.

### Bước 4 — Ghi lại hợp đồng hiện tại

Test giá trị trả về, lỗi, thứ tự, số lần gọi, side effect, public API, timeout và scope. Nếu wrapper cũ đang có bug, phân biệt **characterization test** với yêu cầu đúng; sửa bug cần được review như thay đổi behavior có chủ đích.

### Bước 5 — Chọn mức đơn giản hóa nhỏ nhất

- **Remove Middle Man:** consumer gọi trực tiếp một collaborator có hợp đồng rõ.
- **Inline Method:** bỏ phương thức chỉ chuyển tiếp khi không mang ý nghĩa và không phải public contract.
- **Remove unnecessary abstraction:** bỏ interface/factory/proxy không có biến thể, policy hoặc consumer cần thiết.
- **Giữ compatibility facade:** khi API cũ còn consumer cần chuyển dần.
- **Làm rõ adapter/projection:** khi vấn đề thật là phụ thuộc vào implementation, không phải số tầng.

Tránh dồn mọi phương thức vào một `God Service` chỉ để xóa nhiều class. **Ít tầng hơn không bảo đảm trách nhiệm được phân chia tốt hơn.**

### Bước 6 — Chuyển consumer có kiểm soát

Thay constructor/DI binding, import và test theo nhóm. Nếu interface cũ đã được công bố, dùng adapter tạm với thời hạn/điều kiện loại bỏ rõ. Đừng thay đồng thời nhiều hợp đồng từ sync sang async hoặc thay đơn vị tiền chỉ vì đang sửa wrapper.

### Bước 7 — Kiểm chứng, quan sát và dừng đúng lúc

Chạy unit tests cho consumer, contract tests ở public entry, integration tests cho DI/interceptor/repository khi cần. Nếu có hot path, đo latency/cấp phát. Review lại câu hỏi đầu tiên: **consumer đã dễ dùng hơn chưa, và dependency có đúng hướng hơn chưa?**

## 13. Chỉ số và bằng chứng thực dụng

| Bằng chứng hoặc chỉ số | Nó giúp trả lời gì? | Hạn chế |
| --- | --- | --- |
| **Tỷ lệ method chỉ forward** | Class có chủ yếu chuyển lời gọi không? | Một adapter 100% delegation vẫn có thể giữ contract cần thiết |
| **Số tầng điều hướng cho một use case** | Tìm logic phải đi qua bao nhiêu lớp? | Có lớp mỏng giúp phân trách nhiệm quan trọng |
| **Số consumer thực tế** | Có ai còn dùng facade/public API không? | Dynamic use hoặc plugin không luôn hiện ở search tĩnh |
| **Coupling vào kiểu internal/SDK** | Consumer có thật sự được cách ly? | Chỉ đếm import không thay thế phân tích hợp đồng |
| **Số nơi sửa khi đổi chữ ký delegate** | Wrapper tạo thêm Shotgun Surgery không? | Có nơi sửa hợp lệ để giữ backward compatibility |
| **Co-change giữa wrapper và delegate** | Hai class có luôn đổi cùng một lý do? | Co-change không chứng minh wrapper vô dụng |
| **Số test/mock tầng trung gian** | Test đang mô tả hành vi hay chỉ wiring? | Integration test vẫn cần kiểm tra wiring thực |
| **Lỗi do missing auth/transaction** | Wrapper có thực thi bảo đảm quan trọng không? | Cần xác định nguyên nhân, không chỉ đếm lỗi |
| **Kết quả thử đổi schema/SDK** | Consumer phải sửa ít hơn khi implementation đổi không? | Phải chọn kịch bản đại diện và có dữ liệu thật |
| **Latency, memory, tracing spans** | Có chi phí vận hành đáng kể không? | Không tự chứng minh ranh giới kiến trúc đúng |

Một cách đánh giá gọn là **trước/sau một kịch bản thay đổi**:

| Mục tiêu | Trước | Sau bỏ forwarding |
| --- | --- | --- |
| Tầng phải đi qua để đọc đơn | `ReceiptPreview → OrderLookupFacade → OrderReader` | `ReceiptPreview → OrderReader` |
| Điểm quyết định biên nhận | `formatReceiptPreview` | Vẫn `formatReceiptPreview` |
| Lỗi và output ở ví dụ | Theo logic cũ | Giữ nguyên trong test |
| Thay đổi chữ ký `findById` | Có thêm facade cần sửa | Không còn facade đó |
| Phụ thuộc vào schema `OrderRow` | Renderer vẫn biết | Renderer **vẫn biết** — cần bài toán khác |
| Public compatibility | Cần kiểm tra consumer facade | Cần adapter nếu đã công bố |

Đánh giá trung thực phải ghi **lợi ích đạt được và lợi ích chưa đạt**. Bỏ một forwarding layer không phải minh chứng rằng toàn hệ thống đã giảm coupling về dữ liệu.

## 14. Bài tập tình huống

### Tình huống A — Ba manager cùng chuyển tiếp

`CustomerController → CustomerFacade → CustomerManager → CustomerService`. Hai lớp giữa chỉ có `findById`, `updateName` và `delete`, tất cả gọi đúng phương thức cùng tên.

**Câu hỏi:** nên giữ tầng nào?

**Gợi ý:** kiểm tra mỗi tầng có public contract, authorization, transaction hoặc vai trò ứng dụng rõ không. Nếu đều không có, xem xét bỏ forwarding và cho caller phụ thuộc vào interface hữu ích. Nhưng không chuyển quyền kiểm tra nghiệp vụ từ service sang controller chỉ để giảm tầng.

### Tình huống B — Wrapper che SDK thanh toán

`PaymentPort.charge()` nhận số cent và idempotency key; adapter chuyển sang request SDK và trả `ChargeResult` của ứng dụng. Thân adapter chỉ khoảng 15 dòng.

**Gợi ý:** số dòng ít không làm nó dư thừa. Nó che type provider, chuẩn hóa ngữ nghĩa và bảo vệ consumer trước thay đổi của SDK. Test mapping, lỗi, đơn vị tiền và hợp đồng thay đổi của provider.

### Tình huống C — Một facade trả nguyên entity

`OrderFacade.getOrder()` trả `OrderEntity`. Mọi màn hình tiếp tục đọc `order.customer.profile.displayName` và tự tính tiền từ `order.pricing.lines`.

**Gợi ý:** facade chưa giấu biểu diễn. Có thể bỏ forwarding nếu không có giá trị khác, nhưng để giảm Inappropriate Intimacy cần contract/projection có nghĩa như `ReceiptView`, không chỉ thêm `OrderFacade.getCustomer()`.

### Tình huống D — Application service chỉ một dòng nhưng có transaction

`ConfirmOrderUseCase.execute()` gọi `orderService.confirm()`; transaction và authorization được gắn bằng interceptor trên `execute`. Developer muốn bỏ class vì method quá ngắn.

**Gợi ý:** trước khi bỏ phải kiểm chứng interceptor, quyền và transaction sẽ được giữ ở nơi mới. Thân một dòng không đủ để xác định Middle Man; integration test là bắt buộc khi thay boundary.

### Tình huống E — Legacy facade còn được một đối tác dùng

Một thư viện đã đổi API từ `findOrder(id)` sang `OrderReader.findById(id)`, nhưng một đối tác vẫn import `LegacyOrderFacade.findOrder`.

**Gợi ý:** facade là compatibility boundary có giá trị cho đến khi hợp đồng được nâng phiên bản và đối tác chuyển đổi. Có thể giữ adapter mỏng, đánh dấu deprecated, đo usage và lên kế hoạch loại bỏ; không phá public API đột ngột.

### Tình huống F — Mỗi tầng thêm cùng một log

`OrderFacade`, `OrderManager` và `OrderService` đều log `"findById called"`, tạo ba dòng giống nhau không có trace ID hay ngữ cảnh khác biệt.

**Gợi ý:** quan sát log có giúp chẩn đoán không? Nếu không, đây có thể là chi phí vận hành và độ nhiễu. Cân nhắc tracing thống nhất ở boundary có ý nghĩa. Không tự gỡ audit log bắt buộc hoặc log phục vụ tuân thủ khi chưa xác nhận chủ sở hữu.

### Tình huống G — Wrapper cho caching

`CachedCatalogReader` gọi repository khi cache miss và trả bản ghi đã lưu ở cache. Không có tính toán mới ngoài hai nhánh cache.

**Gợi ý:** nó có behavior quan trọng: giảm I/O. Không xóa vì "chỉ gọi repository". Kiểm tra key, invalidation, permission/tenant, stale data và thread/request safety. Test hit/miss và tính nhất quán sau update.

### Tình huống H — Facade tạo thêm indirection nhưng giảm coupling

Một `ReceiptQuery` nhận entity phức tạp từ repository và trả `ReceiptView` gồm ba giá trị primitive. Màn hình không còn import entity ORM.

**Gợi ý:** đây là ranh giới có giá trị dù call graph dài hơn. Thử đổi schema entity để kiểm tra renderer không cần đổi. Xem lại nếu query về sau chỉ forward cùng view đã ổn định; mọi abstraction đều có thể cần đánh giá theo thời gian.

### Tình huống I — Test nhanh hơn sau khi bỏ wrapper

Trước đây test `ReceiptPreview` cần dựng ba mock và DI container, sau thay đổi chỉ truyền một `OrderReader` fake. Các test output, lỗi và số lần đọc vẫn xanh.

**Gợi ý:** đây là bằng chứng về **giảm fixture/wiring coupling trong phạm vi unit test**. Vẫn phải kiểm tra DI và interception ở integration level nếu có. Không khẳng định toàn hệ thống an toàn chỉ dựa vào test fake.

### Tình huống J — Một lớp chỉ có getter cho domain entity

`UserInfoFacade` chỉ chuyển `getName()`, `getEmail()`, `getRoles()`. Một số consumer cần tên, số khác cần kiểm tra quyền, vài nơi cần dữ liệu export.

**Gợi ý:** đừng thay bằng một `getUser()` trả toàn entity rồi làm lộ mọi field. Phân biệt read model, permission query và dữ liệu export theo use case. Có thể bỏ Middle Man nhưng vẫn giữ đúng hợp đồng/hạn chế dữ liệu.

## 15. Những sai lầm khi xử lý Middle Man

**"Phương thức chỉ một dòng nên chắc chắn thừa."** Sai: nó có thể giữ một hợp đồng công khai hoặc thực thi chính sách bằng interceptor.

**"Xóa lớp trung gian là đã giảm coupling."** Chưa chắc: caller có thể chuyển từ phụ thuộc facade ổn định sang phụ thuộc trực tiếp ORM hoặc SDK bất ổn.

**"Thêm một interface là tự động giảm coupling."** Không, nếu interface vẫn trả kiểu SDK hoặc chỉ lặp API gốc mà không mang ý nghĩa cho consumer.

**"Adapter có ít code chuyển đổi nên không đáng giữ."** Không; chỉ một phép mapping kiểu ứng dụng có thể bảo vệ hàng chục consumer khỏi thay đổi provider.

**"Tạo một `GenericManager` thay cho nhiều lớp trung gian là tốt."** Có thể tạo **Large Class/God Object** với nhiều lý do thay đổi.

**"Unit test đúng output đủ để xóa wrapper."** Không khi wrapper giữ auth, transaction, tracing, lifecycle hoặc public versioning ở runtime.

**"Một API public chỉ có một consumer nội bộ thì có thể xóa ngay."** Không nhất thiết; có thể còn consumer ngoài package, plugin, reflection hoặc hợp đồng được duy trì.

**"Mọi facade đều là Middle Man."** Không. Facade thật sự che hệ thống phức tạp và cung cấp lối vào đơn giản, ổn định.

**"Giữ layer vì sau này *có thể* cần thêm logic."** Nếu chưa có biến thể, contract hoặc kịch bản thay đổi cụ thể, đó có thể là Speculative Generality. Tuy nhiên, một ranh giới được xác nhận bằng kế hoạch tương thích/kiến trúc cũng có giá trị dù implementation hôm nay mỏng.

## 16. Checklist đánh giá giá trị lớp trung gian

- [ ] Đã xác định **consumer thực tế** và nhu cầu của từng nhóm.
- [ ] Đã liệt kê phương thức forwarding, nhưng **không kết luận chỉ từ tỷ lệ forwarding**.
- [ ] Đã kiểm tra wrapper có chuyển **dữ liệu, lỗi, đơn vị, phiên bản hoặc contract** hay không.
- [ ] Đã xác minh authorization, transaction, tracing, caching, retry, lifecycle hoặc interceptor ở runtime.
- [ ] Đã phân biệt interface thuộc **phía consumer** với interface chỉ sao chép SDK/ORM.
- [ ] Đã hỏi nếu bỏ lớp, **consumer sẽ biết thêm chi tiết nội bộ nào**.
- [ ] Đã thử một kịch bản đổi schema hoặc SDK để đánh giá **phạm vi ảnh hưởng**.
- [ ] Đã xem lớp có đang là **public API/compatibility boundary** hoặc phục vụ plugin không.
- [ ] Đã xác định nguyên nhân Shotgun Surgery hoặc việc sửa đồng thời wrapper–delegate.
- [ ] Đã kiểm tra sau khi bỏ tầng, các **bất biến, lỗi, side effect và thứ tự** có được giữ.
- [ ] Đã chạy test consumer với kết quả nghiệp vụ độc lập và kiểm tra các ca lỗi.
- [ ] Đã bổ sung integration/contract test cho DI, interceptor, storage và package boundary khi cần.
- [ ] Đã tránh thay wrapper bằng `getInternalObject()` rồi để caller truy cập sâu hơn.
- [ ] Đã cân nhắc giá trị của adapter/projection có nghĩa, không xóa mọi tầng mỏng.
- [ ] Đã đo latency, memory hoặc log/tracing nếu lớp nằm trên hot path, thay vì đoán.
- [ ] Đã ghi rõ **lợi ích đạt được, rủi ro còn lại và kế hoạch loại bỏ compatibility layer** nếu có.

### Ghi nhớ

**Middle Man là vấn đề về giá trị của ranh giới đối với consumer, không phải vấn đề số lượng class.** Nếu một lớp chỉ chuyển lời gọi, không bảo vệ contract, không che chi tiết, không thực thi chính sách hoặc không giữ tương thích, nó có thể làm tăng độ rối và phạm vi thay đổi. Nhưng một facade, adapter hay projection mỏng vẫn đáng giữ khi nó tạo ra **sự ổn định và ngữ nghĩa mà bên dùng thực sự nhận được**. Hãy đặt giả thuyết có thể kiểm chứng, thử thay đổi dependency phía dưới, kiểm tra behavior/DI/side effect và so sánh chi phí bảo trì trước–sau; đừng chỉ xóa lớp cho sơ đồ trông gọn.
