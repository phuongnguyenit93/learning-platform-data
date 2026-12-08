# Giữ hợp đồng hiện có trong quá trình phân chia trách nhiệm

Một lớp có thể lớn dần vì liên tục nhận thêm nhiệm vụ: tính giá, xử lý đơn hàng, cập nhật tồn kho, gửi thông báo và xuất báo cáo. Khi một thay đổi nhỏ buộc người phát triển đọc hàng trăm dòng không liên quan, đây có thể là dấu hiệu **Large Class** (lớp quá lớn). Một hướng cải thiện thường gặp là **Extract Class** hoặc **Move Method** để đặt từng trách nhiệm đúng nơi. Nhưng nếu tách lớp làm caller nhận giá trị khác, lỗi khác hoặc tác dụng phụ xảy ra theo thứ tự khác, việc tái cấu trúc đã vô tình thay đổi hành vi.

Bài học thuộc chương **Lớp quá lớn**, trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là nhận diện rủi ro về trách nhiệm và khả năng bảo trì, phân tích hợp đồng hiện có trước khi chia lớp, dùng ngữ cảnh, test và chỉ số để kiểm chứng rồi lựa chọn kỹ thuật refactoring có căn cứ. Các code smell như **Long Method, Duplicate Code, Feature Envy** và **Shotgun Surgery** cũng có thể xuất hiện cùng Large Class, nhưng không phải dấu hiệu nào cũng yêu cầu tách lớp.

## 1. Large Class là dấu hiệu, không phải phán quyết

**Large Class** là tên gọi cho tình huống một lớp trở nên khó hiểu hoặc khó duy trì vì ôm nhiều dữ liệu, hành vi và lý do thay đổi. Số dòng, số phương thức, số thuộc tính hoặc số nhánh là các **tín hiệu ban đầu**; chúng không đủ để chứng minh một lớp có thiết kế sai.

Hãy phân biệt hai trường hợp:

| Tình huống | Điều cần xem xét |
| --- | --- |
| Một lớp lớn chứa một mô hình miền có nhiều bất biến liên quan chặt chẽ, chẳng hạn aggregate phải duy trì nhất quán trong một giao dịch | Tách lớp có thể phá ranh giới bảo vệ bất biến và tăng chi phí phối hợp |
| Một lớp vừa định giá, vừa lưu đơn, vừa phát thông báo; mỗi phần thay đổi vì yêu cầu của nhóm khác nhau | Có thể tồn tại nhiều trách nhiệm độc lập, đáng xem xét Extract Class hoặc di chuyển logic |

Một lớp ít dòng vẫn có thể có nhiều trách nhiệm, trong khi một lớp dài nhưng rất ổn định và có mô hình nhất quán chưa chắc cần can thiệp. Trước khi sửa, hãy đặt giả thuyết có thể bác bỏ:

> Lớp này tập trung các trách nhiệm thay đổi độc lập, khiến thay đổi quy tắc giá dễ ảnh hưởng luồng ghi đơn. Nếu giả thuyết đúng, ta sẽ thấy các nhóm phương thức ít dùng chung bất biến, lịch sử sửa đổi theo các nguyên nhân khác nhau và test khó cô lập từng phần. Nếu phần lớn phương thức cùng bảo vệ một bất biến nghiệp vụ, cần xem lại đề xuất tách.

Những bằng chứng hữu ích gồm **lịch sử thay đổi**, lý do phát sinh lỗi, nơi dữ liệu được sở hữu, dependency của các phương thức, test, tác dụng phụ và chi phí sửa một yêu cầu điển hình. Không sử dụng một ngưỡng như “trên 300 dòng phải tách” làm luật cứng.

## 2. Hợp đồng cần giữ khi chia lớp gồm những gì?

**Hợp đồng** là điều mà bên gọi (*caller/consumer*) có quyền dựa vào. Khi một lớp đã được dùng bởi controller, service khác, plugin, job nền hoặc ứng dụng bên ngoài, việc chuyển trách nhiệm sang các lớp mới phải bảo toàn những cam kết còn hiệu lực.

| Loại hợp đồng | Câu hỏi cần trả lời | Ví dụ lỗi do tách lớp |
| --- | --- | --- |
| **Giao diện công khai** | Tên lớp, constructor, phương thức, tham số, kiểu trả về, visibility, overload và hành vi bất đồng bộ có giữ nguyên? | Đổi **CheckoutService.submit** thành **OrderPosting.submit** khiến caller hiện tại không còn phương thức cũ |
| **Tiền điều kiện** | Đầu vào nào hợp lệ? Điều kiện nào làm thao tác thất bại? | Lớp mới từ chối giỏ hàng có một mặt hàng dù lớp cũ chấp nhận |
| **Hậu điều kiện** | Giá trị trả về và trạng thái sau thao tác phải ra sao? | Thay quy tắc giảm giá hoặc cách làm tròn trong lúc Extract Class |
| **Lỗi và ngoại lệ** | Loại lỗi, mã lỗi, thời điểm lỗi và hành vi retry được cam kết là gì? | Trước đây ném **EMPTY_CART**, nay trả về kết quả rỗng |
| **Tác dụng phụ** | Ghi dữ liệu, gọi dịch vụ ngoài, phát sự kiện và thứ tự của chúng có ý nghĩa gì? | Phát **order.created** trước khi lưu đơn |
| **Bất biến trạng thái** | Những thuộc tính nào phải luôn nhất quán với nhau? | Hai lớp cùng cập nhật tồn kho mà không bảo vệ tính nguyên tử |
| **Danh tính/vòng đời** | Caller có phụ thuộc đối tượng dùng chung, cache, observer, lock hay callback không? | Tạo helper mới trên mỗi lần gọi làm mất cache hoặc tách đôi trạng thái |
| **Khả năng mở rộng** | Lớp con có ghi đè phương thức hay plugin có tra cứu tên bằng reflection không? | Phương thức mới gọi thẳng helper, bỏ qua override mà caller trước đó dựa vào |
| **Hợp đồng tích hợp** | JSON, cơ sở dữ liệu, event, API và metadata có còn như trước? | Đổi tên thuộc tính nội bộ làm đổi khóa JSON công khai |

Đối với phương thức, có thể diễn đạt hợp đồng bằng:

- **Tiền điều kiện (preconditions):** những gì caller phải thỏa mãn trước khi gọi.
- **Hậu điều kiện (postconditions):** kết quả và tác dụng được cam kết khi thực thi trong phạm vi hợp lệ, kể cả các chế độ lỗi được quy định.
- **Bất biến (invariants):** những điều phải duy trì đúng với trạng thái của đối tượng hoặc toàn bộ giao dịch.

**Bảo toàn hành vi** không có nghĩa giữ nguyên biến private, cấu trúc thư mục hay số phương thức. Tuy nhiên, không nên tự coi tất cả thứ nằm trong lớp cũ là chi tiết nội bộ: phương thức public, callback, thuộc tính được tuần tự hóa, phương thức được reflection tìm kiếm hay hành vi khi đồng thời có thể quan sát được ở biên ngoài.

## 3. Xác định ranh giới trách nhiệm trước khi Extract Class

Giả sử một lớp lớn **CheckoutService** có các nhóm hành vi:

~~~text
CheckoutService (trước)
├── validate cart
├── calculate subtotal
├── calculate promotion
├── calculate final total
├── submit order
├── save order
└── publish order.created
~~~

Câu hỏi chẩn đoán không phải “chia thành bao nhiêu lớp?” mà là:

1. **Nhóm phương thức nào thay đổi cùng một lý do?** Công thức giảm giá có thể thay đổi độc lập với cách ghi đơn.
2. **Ai sở hữu dữ liệu và bất biến?** Một phép tính thuần có thể tách khỏi hành vi lưu trữ; một giao dịch nguyên tử có thể cần giữ dưới cùng đầu mối điều phối.
3. **Lớp nào đang phục vụ caller?** Nếu nhiều nơi đang gọi **CheckoutService**, loại bỏ lớp này ngay có thể tạo Shotgun Surgery trong các caller.
4. **Các dependency nào là cần thiết?** Lớp chỉ tính giá có cần kết nối database hoặc event bus không? Nếu không, tách nó có thể giúp test độc lập.
5. **Có phụ thuộc ngầm không?** Một phương thức có thể gọi phương thức public khác được subclass override, truy cập trạng thái mutable, dựa vào thời điểm ném lỗi hoặc đăng ký callback.

Một phương án chia trách nhiệm có thể là:

~~~text
             Caller hiện có
                    |
                    v
          CheckoutService (facade)
            /             \
           v               v
   PricingPolicy       OrderPosting
   - quote             - save
                       - publish event
~~~

**Facade** hoặc lớp điều phối mỏng giữ cổng gọi hiện hành, còn các lớp được trích xuất sở hữu logic phù hợp với trách nhiệm của mình. Không phải mọi trường hợp đều cần facade: nếu lớp chỉ có một caller nội bộ dễ kiểm soát, di chuyển trực tiếp có thể hợp lý. Nhưng khi đã có hợp đồng công khai, lớp chuyển tiếp là một cách giảm rủi ro tương thích.

## 4. Ví dụ trước/sau: chia lớp nhưng vẫn giữ API và thứ tự xử lý

Trong ví dụ rút gọn, **CheckoutService** đang tính báo giá và ghi đơn. Ở hệ thống thật, lớp có thể còn chứa nhiều phép tính, tích hợp và callback; ở đây chỉ giữ những phần cần thiết để thấy rủi ro bảo toàn hợp đồng.

### 4.1. Hợp đồng đã có

Giả định API và các quy tắc được thống nhất như sau:

1. **new CheckoutService(store, bus)** là constructor mà caller hiện tại sử dụng.
2. **quote(lines, coupon)** trả đối tượng mới gồm đúng **subtotalVnd**, **discountVnd**, **totalVnd**; giỏ rỗng ném lỗi **EMPTY_CART**.
3. Giỏ hợp lệ có ít nhất một dòng; mỗi dòng có giá nguyên không âm, số lượng nguyên dương, và các phép cộng/nhân nằm trong miền số nguyên an toàn. Coupon là **NONE** hoặc **SAVE10**.
4. Với **SAVE10**, giảm 10% khi subtotal đạt ít nhất 500.000 VND; tổng cuối được làm tròn một lần theo **Math.round**.
5. **submit(orderId, lines, coupon)** gọi quy tắc báo giá, lưu đơn, rồi mới phát sự kiện **order.created**, sau đó trả chính đối tượng báo giá vừa tạo.
6. Nếu báo giá ném lỗi, không được ghi đơn hoặc phát sự kiện. Nếu lưu đơn thất bại, không phát sự kiện. Nếu phát sự kiện thất bại, lỗi đó tiếp tục được truyền cho caller; ví dụ không tự động hoàn tác thao tác lưu.

Các điểm trên là **hợp đồng minh họa**, không phải quy tắc mặc định của mọi hệ thống checkout. Một hệ thống production thường cần thiết kế transaction, outbox, idempotency và cơ chế xử lý lỗi chặt chẽ hơn; việc bổ sung chúng là thay đổi riêng cần đặc tả, không nên trộn lẫn trong bước Extract Class.

### 4.2. Kiểu và interface dùng chung cho hai phiên bản

~~~ts
export type Coupon = "NONE" | "SAVE10";

export type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

export type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

export interface OrderStore {
  save(order: { id: string; totalVnd: number }): void;
}

export interface EventBus {
  publish(event: {
    type: "order.created";
    orderId: string;
    totalVnd: number;
  }): void;
}
~~~

### 4.3. Trước: một lớp giữ cả định giá lẫn luồng ghi đơn

Đoạn sau sử dụng các kiểu ở mục 4.2:

~~~ts
export class CheckoutService {
  constructor(
    private readonly store: OrderStore,
    private readonly bus: EventBus
  ) {}

  quote(lines: readonly CartLine[], coupon: Coupon): Quote {
    if (lines.length === 0) {
      throw new Error("EMPTY_CART");
    }

    let subtotalVnd = 0;
    for (const line of lines) {
      subtotalVnd += line.unitPriceVnd * line.quantity;
    }

    const discountVnd =
      coupon === "SAVE10" && subtotalVnd >= 500_000
        ? subtotalVnd * 0.1
        : 0;

    return {
      subtotalVnd,
      discountVnd,
      totalVnd: Math.round(subtotalVnd - discountVnd),
    };
  }

  submit(
    orderId: string,
    lines: readonly CartLine[],
    coupon: Coupon
  ): Quote {
    const quote = this.quote(lines, coupon);
    this.store.save({ id: orderId, totalVnd: quote.totalVnd });
    this.bus.publish({
      type: "order.created",
      orderId,
      totalVnd: quote.totalVnd,
    });
    return quote;
  }
}
~~~

Điểm cần chú ý: **submit** gọi **this.quote**, không gọi một hàm tĩnh hay một bản sao của phép tính. Trong TypeScript, phương thức public có thể bị subclass ghi đè. Nếu consumer đang có subclass override **quote**, việc đổi sang gọi helper trực tiếp trong **submit** có thể làm thay đổi hành vi ngay cả khi phép tính mặc định giống nhau.

### 4.4. Sau: tách tính giá và ghi đơn, giữ lớp công khai

Các kiểu **Coupon, CartLine, Quote, OrderStore, EventBus** ở trên giữ nguyên. Hai lớp trích xuất chỉ là chi tiết nội bộ:

~~~ts
class PricingPolicy {
  quote(lines: readonly CartLine[], coupon: Coupon): Quote {
    if (lines.length === 0) {
      throw new Error("EMPTY_CART");
    }

    let subtotalVnd = 0;
    for (const line of lines) {
      subtotalVnd += line.unitPriceVnd * line.quantity;
    }

    const discountVnd =
      coupon === "SAVE10" && subtotalVnd >= 500_000
        ? subtotalVnd * 0.1
        : 0;

    return {
      subtotalVnd,
      discountVnd,
      totalVnd: Math.round(subtotalVnd - discountVnd),
    };
  }
}

class OrderPosting {
  constructor(
    private readonly store: OrderStore,
    private readonly bus: EventBus
  ) {}

  complete(orderId: string, quote: Quote): Quote {
    this.store.save({ id: orderId, totalVnd: quote.totalVnd });
    this.bus.publish({
      type: "order.created",
      orderId,
      totalVnd: quote.totalVnd,
    });
    return quote;
  }
}

export class CheckoutService {
  private readonly pricing = new PricingPolicy();
  private readonly posting: OrderPosting;

  constructor(
    private readonly store: OrderStore,
    private readonly bus: EventBus
  ) {
    this.posting = new OrderPosting(store, bus);
  }

  quote(lines: readonly CartLine[], coupon: Coupon): Quote {
    return this.pricing.quote(lines, coupon);
  }

  submit(
    orderId: string,
    lines: readonly CartLine[],
    coupon: Coupon
  ): Quote {
    const quote = this.quote(lines, coupon);
    return this.posting.complete(orderId, quote);
  }
}
~~~

Sau thay đổi:

- Constructor, tên lớp và hai phương thức công khai vẫn giữ nguyên.
- Điều kiện giỏ rỗng, công thức, ngưỡng giảm giá và cách làm tròn không đổi.
- Thứ tự thực hiện vẫn là **quote → store.save → bus.publish → return quote**.
- **submit** vẫn đi qua **this.quote**, bảo toàn khả năng override mà bên gọi có thể sử dụng.
- Một **PricingPolicy** tồn tại theo vòng đời của **CheckoutService**, tránh tự tiện tạo và bỏ đối tượng có trạng thái trong mỗi lần gọi. Trong ví dụ này policy không có trạng thái; với lớp thực tế, cần kiểm tra kỹ vòng đời trước khi di chuyển.
- **OrderPosting** nhận các dependency vốn có; caller chưa phải tự tạo thêm đối tượng hoặc thay đổi cách khởi tạo.

Kết quả thiết kế: **PricingPolicy** chịu trách nhiệm quy tắc tính toán, **OrderPosting** chịu trách nhiệm chuỗi tác dụng phụ, còn **CheckoutService** là cổng tương thích và điều phối. Việc tách có ý nghĩa khi các trách nhiệm đó thực sự cần tiến hóa và kiểm thử độc lập; ví dụ nhỏ không có nghĩa mọi lớp gồm hai phương thức đều cần ba lớp mới.

### 4.5. Kiểm tra từ góc nhìn caller

Đặt test ở **biên công khai**, dùng cùng bộ test trước và sau khi chuyển mã. Ví dụ với Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  CheckoutService,
  type EventBus,
  type OrderStore,
} from "./checkout";

describe("CheckoutService contract", () => {
  it("giữ báo giá và thứ tự save trước publish", () => {
    const calls: string[] = [];
    const store: OrderStore = {
      save: (order) => {
        calls.push("save:" + order.id + ":" + order.totalVnd);
      },
    };
    const bus: EventBus = {
      publish: (event) => {
        calls.push("publish:" + event.orderId + ":" + event.totalVnd);
      },
    };
    const service = new CheckoutService(store, bus);

    const quote = service.submit(
      "ORD-1",
      [{ sku: "SKU-1", unitPriceVnd: 500_000, quantity: 1 }],
      "SAVE10"
    );

    expect(quote).toStrictEqual({
      subtotalVnd: 500_000,
      discountVnd: 50_000,
      totalVnd: 450_000,
    });
    expect(calls).toEqual([
      "save:ORD-1:450000",
      "publish:ORD-1:450000",
    ]);
  });

  it("không ghi đơn hoặc phát sự kiện khi giỏ rỗng", () => {
    const calls: string[] = [];
    const service = new CheckoutService(
      { save: () => { calls.push("save"); } },
      { publish: () => { calls.push("publish"); } }
    );

    expect(() => service.submit("ORD-2", [], "NONE"))
      .toThrow("EMPTY_CART");
    expect(calls).toEqual([]);
  });

  it("không publish nếu lưu đơn thất bại", () => {
    const calls: string[] = [];
    const service = new CheckoutService(
      { save: () => { calls.push("save"); throw new Error("DB_DOWN"); } },
      { publish: () => { calls.push("publish"); } }
    );

    expect(() => service.submit(
      "ORD-3",
      [{ sku: "SKU-1", unitPriceVnd: 10_000, quantity: 1 }],
      "NONE"
    )).toThrow("DB_DOWN");
    expect(calls).toEqual(["save"]);
  });

  it("giữ điểm mở rộng qua phương thức quote", () => {
    class CustomCheckout extends CheckoutService {
      override quote() {
        return {
          subtotalVnd: 100,
          discountVnd: 0,
          totalVnd: 100,
        };
      }
    }
    const saved: number[] = [];
    const service = new CustomCheckout(
      { save: (order) => { saved.push(order.totalVnd); } },
      { publish: () => {} }
    );

    expect(service.submit("ORD-4", [], "NONE").totalVnd).toBe(100);
    expect(saved).toEqual([100]);
  });
});
~~~

Test cuối cố ý dùng subclass để phát hiện một thay đổi tinh vi: nếu phiên bản sau gọi thẳng **pricing.quote** trong **submit**, test có thể thất bại hoặc giỏ rỗng sẽ ném lỗi thay vì đi qua override. Nếu lớp thực tế không được thiết kế cho kế thừa và không có caller tương ứng, có thể không cần giữ đặc tính này; nhưng phải xác minh, không mặc định.

Ngoài ví dụ, cần thêm test theo hợp đồng thật: giỏ sát ngưỡng giảm giá, nhiều dòng hàng, khả năng làm tròn, trường hợp **publish** thất bại, dữ liệu JSON sau serialization, kết nối database và consumer sự kiện. Test ở class đơn lẻ không thể đảm bảo mọi tích hợp còn tương thích.

## 5. Những thay đổi trông vô hại nhưng phá hợp đồng

| Thao tác trong lúc tách lớp | Vì sao có thể nguy hiểm? | Cách kiểm chứng |
| --- | --- | --- |
| Đổi **this.quote** thành **new PricingPolicy().quote** bên trong **submit** | Bỏ qua override/callback của caller hoặc khác vòng đời trạng thái | Kiểm tra subtype, hook và test thực thi |
| Đảo **publish** lên trước **save** | Consumer nhận sự kiện trước khi dữ liệu sẵn sàng; lỗi xảy ra theo thứ tự khác | Test thứ tự tác dụng phụ, integration với event consumer |
| Tạo lớp helper mới mỗi lần gọi | Cache, counter hoặc state dùng chung có thể bị mất | Kiểm tra trạng thái và số lần tạo object |
| Chuyển trường trạng thái từ lớp cũ sang hai lớp độc lập | Các bất biến liên quan có thể không còn được bảo vệ cùng lúc | Test các cập nhật liên tiếp, transaction và concurrent access |
| Đổi từ ném lỗi sang trả **null** | Caller có thể bỏ qua lỗi hoặc chạy tiếp với kết quả sai | Contract test cho trường hợp lỗi |
| Đổi tên lớp/phương thức công khai | Source/binary/API compatibility có thể bị phá | Tìm caller ngoài repository, build consumer, kiểm thử tích hợp |
| Gom các phép tính tương tự vào một lớp utility | Hai chính sách riêng biệt có thể bị buộc thay đổi cùng nhau | Đối chiếu chủ sở hữu quy tắc, test biên và lịch sử thay đổi |
| Đưa thao tác database ra ngoài transaction | Lưu dữ liệu dở dang hoặc phát sự kiện không nhất quán | Test failure path, transaction boundary, cơ chế rollback/outbox |

Lưu ý rằng yêu cầu bảo toàn hành vi được xác định theo **miền đầu vào và hợp đồng đã thống nhất**. Không phải mọi thay đổi micro-performance hoặc tên private đều là lỗi. Ngược lại, giảm độ trễ nhưng làm mất tính nguyên tử đã cam kết là thay đổi hành vi đáng kể.

## 6. Trạng thái dùng chung và bất biến: điểm khó nhất của Large Class

Trong nhiều lớp lớn, dữ liệu không thực sự độc lập. Ví dụ một đối tượng tồn kho theo dõi:

~~~text
onHand = số lượng thực tế trong kho
reserved = số lượng đã giữ chỗ
available = onHand - reserved
~~~

Bất biến có thể yêu cầu **0 ≤ reserved ≤ onHand** ở mọi trạng thái quan sát được. Nếu tách một lớp **InventoryReservation** và một lớp **InventoryAdjustment** nhưng cả hai được phép cập nhật số lượng không có cùng cơ chế bảo vệ, hệ thống có thể rơi vào trạng thái reserved lớn hơn onHand khi hai luồng chạy đồng thời.

Cần phân biệt hai loại phân tách:

- **Phân chia hành vi nhưng vẫn giữ một chủ sở hữu trạng thái:** các helper đề xuất phép tính hoặc quy tắc, còn aggregate/controller sở hữu thay đổi trạng thái và transaction.
- **Phân chia cả trạng thái:** chỉ phù hợp khi xác định được ranh giới bất biến mới và cơ chế phối hợp an toàn giữa các thành phần.

Một hướng bảo thủ khi chưa đủ bằng chứng là tách trước các phép tính **thuần** (không ghi trạng thái hoặc gây tác dụng phụ), giữ thao tác điều phối và commit trong lớp đang chịu trách nhiệm. Sau khi có test và hiểu rõ bất biến, mới cân nhắc thay đổi ranh giới sở hữu trạng thái.

Với các hệ thống có truy cập đồng thời, còn phải kiểm tra mutex/lock, transaction isolation, vòng đời DI (*singleton* hay *per-request*), cache, đăng ký observer và khả năng chạy nhiều instance. Đổi nơi lưu một biến có thể vô tình đổi phạm vi chia sẻ của nó, dù tên và kiểu của biến không đổi.

## 7. Phân chia trách nhiệm theo từng bước để giảm rủi ro

Một quy trình thực hành phù hợp với code legacy:

1. **Khoanh vùng Large Class và đo vấn đề.** Ghi số nhóm trách nhiệm, lý do thay đổi, tần suất sửa, lỗi hồi quy, test khó viết và coupling. Tìm bằng chứng phản chứng trước khi quyết định tách.
2. **Lập bản đồ API và caller.** Liệt kê constructor, phương thức public/protected, kiểu xuất, tham số mặc định, ngoại lệ, extension hook, serialization và hệ thống ngoài repository đang sử dụng.
3. **Ghi nhận đường cơ sở hành vi.** Viết hoặc hoàn thiện *characterization tests* và contract tests cho đầu vào/đầu ra, tác dụng phụ, thất bại, bất biến và các tình huống biên quan trọng.
4. **Nhóm phương thức theo trách nhiệm và bất biến.** Chỉ chuyển những phương thức/dữ liệu thực sự cùng lý do thay đổi; đánh dấu những nơi chia sẻ trạng thái hoặc transaction.
5. **Extract Class một phần nhỏ.** Chuyển một phép tính thuần hoặc một nhóm phương thức có ít phụ thuộc trước. Giữ wrapper/delegation tại lớp cũ nếu cần bảo toàn caller.
6. **Kiểm tra và review sau mỗi bước.** Chạy test thích hợp, so sánh thứ tự gọi, kết quả, lỗi, public API, dependency và luồng dữ liệu. Nếu xuất hiện khác biệt ngoài phạm vi hợp đồng cho phép, sửa hoặc hoàn tác bước đó.
7. **Đánh giá lợi ích rồi quyết định bước tiếp theo.** Lớp cũ có ít lý do thay đổi hơn không? Mỗi phần mới có trách nhiệm mạch lạc không? Caller có bị buộc biết quá nhiều lớp mới không?

Mô hình quyết định:

~~~text
Nhận diện dấu hiệu Large Class
             |
             v
Đặt giả thuyết về trách nhiệm/rủi ro
             |
             v
Xác minh bằng caller + lịch sử + test
             |
         +---+---+
         |       |
    Chưa đủ     Đủ bằng chứng
    bằng chứng       |
         |           v
  Bổ sung quan sát  Ghi hợp đồng và bất biến
                     |
                     v
              Extract một phần nhỏ
                     |
                     v
               Test + review
                     |
              +------+------+
              |             |
            PASS           FAIL
              |             |
          Đánh giá      Sửa/hoàn tác
          lợi ích       bước vừa thực hiện
~~~

Đừng đổi hàng loạt tên lớp, phương thức, schema và luồng giao dịch trong cùng một bước nếu mục tiêu chỉ là phân chia trách nhiệm. Khi yêu cầu mới thật sự đòi hỏi thay đổi hành vi, hãy tách đó thành *bug fix* hoặc tính năng với test riêng.

## 8. Chọn kỹ thuật nào và khi nào?

| Kỹ thuật | Phù hợp khi | Cách giữ hợp đồng | Điểm cần tránh |
| --- | --- | --- | --- |
| **Extract Class** | Một nhóm dữ liệu và phương thức có trách nhiệm riêng, có thể tách với ranh giới rõ | Giữ lớp cũ làm facade/ủy quyền, bảo vệ invariant và constructor | Chia theo số dòng hoặc tạo quá nhiều lớp chỉ chuyển tiếp |
| **Move Method** | Hành vi thuộc về dữ liệu/bất biến của đối tượng khác | Giữ method forwarding nếu caller còn dùng; kiểm tra quyền truy cập và override | Di chuyển phương thức điều phối nhiều dependency vào một entity |
| **Extract Function** | Một phần logic có ý định rõ và ít phụ thuộc trạng thái | Giữ kết quả, thứ tự tính, ngoại lệ và side effects | Tách đoạn mã đang phụ thuộc nhiều biến mutable không rõ vòng đời |
| **Introduce Facade / Delegation** | Nhiều caller cần API cũ trong thời gian nội bộ thay đổi | Giữ phương thức và chữ ký tại cổng cũ; ủy quyền cho lớp mới | Giữ hai nguồn thực thi logic cạnh tranh hoặc vòng gọi qua lại |
| **Move Field / Encapsulate Field** | Cần chuyển trạng thái về nơi sở hữu trách nhiệm hợp lý | Bảo vệ getter/setter, identity, transaction và invariants | Sao chép trạng thái sang hai nơi không đồng bộ |
| **Tách interface** | Caller chỉ cần một phần hành vi và interface hiện có quá rộng | Có chiến lược tương thích kiểu/API hiện hành | Buộc toàn bộ consumer đổi ngay nếu chưa có kế hoạch migration |

Kỹ thuật nên được chọn theo **vấn đề đã xác minh**. Chẳng hạn, một lớp lớn vì có nhiều phương thức CRUD với ranh giới giao dịch rõ có thể chưa cần Extract Class; việc chia nó làm nhiều lớp tự phát đôi khi lại tăng số dependency và chi phí hiểu luồng.

## 9. Đo lợi ích thiết kế mà không tối ưu máy móc

Sau khi phân chia trách nhiệm, có thể theo dõi:

| Chỉ số/bằng chứng | Có thể cho biết điều gì? | Giới hạn |
| --- | --- | --- |
| Số lý do thay đổi trên mỗi lớp | Trách nhiệm có tập trung hơn? | Khó tự động đo; cần đọc issue và miền nghiệp vụ |
| Các cụm phương thức và trường dữ liệu sử dụng chung | Cohesion trong mỗi lớp có rõ hơn? | Mức dùng chung thấp chưa chắc là sai trong mọi pattern |
| Coupling và hướng phụ thuộc | Lớp mới có giảm phụ thuộc không cần thiết? | Tạo nhiều wrapper cũng có thể làm tăng chiều sâu gọi |
| Số tệp/lớp bị tác động bởi một thay đổi nghiệp vụ | Rủi ro Shotgun Surgery có giảm? | Một yêu cầu xuyên lớp hợp lệ vẫn có thể sửa nhiều tệp |
| Thời gian hiểu và sửa cùng loại quy tắc | Khả năng bảo trì thực tế có tăng? | Bị ảnh hưởng bởi độ khó yêu cầu và kinh nghiệm nhóm |
| Lỗi hồi quy và test độc lập | Các tác dụng phụ giữa trách nhiệm có bớt lan truyền? | Coverage cao không chứng minh contract được bảo toàn |

Chỉ số **LOC** giảm ở lớp cũ nhưng tổng dependency tăng, cần đi qua nhiều lớp để hiểu một quy tắc, hoặc test tích hợp khó hơn thì chưa chắc refactoring đã thành công. Mặt khác, một facade còn nhiều phương thức chuyển tiếp có thể là chi phí hợp lý để giữ tương thích, dù nó làm số dòng toàn hệ thống tăng.

## 10. Tình huống luyện tập

### Tình huống A — Tách lớp xuất hóa đơn

**BillingService** hiện vừa tính thuế, vừa tạo PDF hóa đơn, vừa lưu bản ghi. Nhóm muốn tách **TaxCalculator**, **PdfRenderer**, **InvoiceRepository** và xóa ngay **BillingService**.

**Câu hỏi:** Điều gì phải kiểm tra trước khi xóa lớp cũ?

**Gợi ý:** Các caller đang dùng constructor, phương thức công khai và hình dạng kết quả nào? Điều kiện lỗi, thứ tự tính thuế/lưu/xuất, thời điểm gửi tệp và quyền truy cập đã được cam kết ra sao? Nếu nhiều caller còn phụ thuộc, giữ **BillingService** làm facade và chuyển từng trách nhiệm có test thích hợp có thể an toàn hơn việc bắt mọi caller đổi cùng lúc.

### Tình huống B — Bất biến của tồn kho

Một lớp **Inventory** quản lý **onHand** và **reserved**. Khi tách thành **StockLedger** và **ReservationManager**, hai lớp được lưu ở hai dịch vụ riêng. Trong các đợt truy cập đồng thời, giá trị **reserved** đôi khi lớn hơn **onHand**.

**Câu hỏi:** Đây là lỗi tên gọi, lỗi phân chia trách nhiệm hay lỗi bảo toàn hợp đồng?

**Gợi ý:** Cần kiểm tra hợp đồng và bất biến tồn kho, transaction boundary, cơ chế phối hợp cập nhật, isolation và dữ liệu được đọc ở đâu. Nếu bất biến trước đây do một aggregate bảo vệ, phân chia cả trạng thái mà không thiết kế lại tính nhất quán là thay đổi hành vi. Không thể sửa chỉ bằng đổi tên lớp hoặc thêm test unit cho hai service riêng lẻ.

### Tình huống C — Subclass đang mở rộng hành vi

Một hệ thống có lớp con **InternationalCheckoutService** ghi đè **quote** để tính quy tắc phí khác. Sau Extract Class, **CheckoutService.submit** gọi trực tiếp **PricingPolicy.quote**, còn phương thức public **quote** trên lớp cũ chỉ chuyển tiếp cho những caller gọi trực tiếp.

**Câu hỏi:** Tại sao test của PricingPolicy đều xanh nhưng hệ thống vẫn có thể sai?

**Gợi ý:** Trước đây **submit** gọi **this.quote**, nên subclass được tham gia vào kết quả. Sau refactoring, lời gọi trực tiếp bypass điểm mở rộng; hành vi của caller dùng subclass thay đổi. Hãy kiểm tra method dispatch, override và test ở biên **submit** của subtype đang được hỗ trợ.

### Tình huống D — Nhiều tệp thay đổi

Khi chuyển logic tính khuyến mãi từ một lớp lớn sang **PromotionPolicy**, có thêm ba file mới và phải chỉnh năm file test. Một reviewer kết luận đây là Shotgun Surgery và yêu cầu hoàn tác.

**Câu hỏi:** Con số tệp được sửa có đủ chứng minh chất lượng giảm không?

**Gợi ý:** Chưa. Cần phân biệt chi phí chuyển đổi một lần với chi phí cho các thay đổi tương lai, xác định trách nhiệm có tập trung hơn không, số caller có đổi contract không và các lần sửa khuyến mãi sau có cần chạm ít phần không liên quan hơn không. Test mới có thể là bằng chứng tích cực nếu làm rõ hợp đồng, dù số file tăng.

## 11. Checklist trước khi hoàn thành Extract Class

Hãy trả lời trước khi đánh dấu một thay đổi là refactoring an toàn:

1. **Vấn đề thật:** Large Class đang gây khó hiểu, coupling hoặc rủi ro thay đổi nào? Đã có bằng chứng hay chỉ nhìn vào số dòng?
2. **Ranh giới:** Những nhóm trách nhiệm nào độc lập? Dữ liệu và bất biến nào buộc phải ở cùng một chủ sở hữu?
3. **Caller:** Public API, constructor, kiểu trả về, extension point, reflection và consumer bên ngoài có còn dùng được không?
4. **Đầu ra:** Giá trị, định dạng, ngưỡng, thứ tự và null/exception có giữ nguyên theo hợp đồng không?
5. **Tác dụng phụ:** Thứ tự ghi dữ liệu, phát sự kiện, transaction, rollback, retry và idempotency có còn đúng không?
6. **Trạng thái:** Có tạo thêm bản sao mutable, đổi vòng đời helper, cache, observer hoặc thay phạm vi chia sẻ dependency không?
7. **Test:** Test unit, contract, integration và test lỗi/biên phù hợp đã cho bằng chứng đủ mạnh chưa?
8. **Kết quả thiết kế:** Mỗi lớp mới có trách nhiệm dễ giải thích và thay đổi riêng không? Có xuất hiện lớp chỉ chuyển tiếp không cần thiết hoặc phụ thuộc vòng không?
9. **Phân loại thay đổi:** Nếu phát hiện yêu cầu phải đổi hành vi, đã tách thành bug fix, thay đổi nghiệp vụ hoặc kế hoạch tương thích riêng chưa?

## Ghi nhớ

- **Large Class là dấu hiệu cần chẩn đoán**, không phải một lệnh tách lớp theo số dòng.
- **Giữ hợp đồng hiện có** gồm API, đầu vào, đầu ra, ngoại lệ, tác dụng phụ, thứ tự, bất biến, vòng đời và những điểm mở rộng mà caller còn dựa vào.
- **Extract Class kết hợp facade/delegation** thường cho phép cải thiện trách nhiệm bên trong mà vẫn giữ cổng gọi cũ; chỉ dùng khi phù hợp với ngữ cảnh.
- **Test ở ranh giới caller và đường đi lỗi** đặc biệt quan trọng. Một test của helper mới không đủ kiểm tra behavior toàn luồng, transaction hoặc subtype.
- **Dựa vào bằng chứng** từ code, lịch sử thay đổi, test, chỉ số và nghiệp vụ để chọn kỹ thuật refactoring; nếu một thay đổi cần sửa hợp đồng, hãy quản lý nó rõ ràng như thay đổi hành vi riêng.
