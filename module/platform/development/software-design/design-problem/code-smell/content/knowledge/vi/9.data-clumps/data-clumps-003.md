# Phân biệt dữ liệu đi cùng do ngẫu nhiên với một khái niệm còn thiếu

> **Chương:** Cụm dữ liệu  
> **Chuyên đề:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện code smell qua ngữ cảnh, test và chỉ số; chọn refactoring theo trách nhiệm và khả năng bảo trì.

Trong một dự án, ta có thể gặp bộ ba `startAt`, `endAt`, `timeZone` được truyền qua nhiều hàm; hoặc `latitude` và `longitude` luôn đứng cạnh nhau trong API, cơ sở dữ liệu và lớp nghiệp vụ. Những nhóm này gợi ý **Data Clumps** (cụm dữ liệu): nhiều giá trị có mối liên hệ có thể đang được biểu diễn rời rạc, trong khi hệ thống còn thiếu một khái niệm có tên, quy tắc và ranh giới trách nhiệm riêng.

Nhưng **xuất hiện cùng nhau không đủ để trở thành một đối tượng**. `customerId`, `couponCode` và `sendEmail` có thể nằm cạnh nhau trong một màn hình checkout chỉ vì người dùng nhập cả ba khi đặt hàng. Điều đó không chứng minh chúng cùng vòng đời, cùng bất biến hoặc cùng lý do thay đổi. Nếu gom tùy tiện thành `CheckoutData` rồi chuyển đi khắp nơi, ta có thể tạo ra một “túi tham số” lớn hơn, che giấu **Long Parameter List**, tăng coupling và khiến quy tắc nghiệp vụ khó tìm hơn.

Bài học này rèn một kỹ năng thiết kế trọng tâm: **phân biệt sự đồng xuất hiện ngẫu nhiên với sự gắn kết về ý nghĩa**. Kỹ năng ấy giúp phát hiện Long Parameter List, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, đồng thời quyết định khi nào nên dùng **Introduce Parameter Object**, **Extract Class**, **Value Object** hoặc giữ các giá trị tách biệt.

Sau khi học, bạn có thể:

- Nhận diện Data Clumps ở danh sách tham số, trường của nhiều lớp, DTO, event và chuỗi lời gọi.
- Đặt các câu hỏi về **định nghĩa, bất biến, vòng đời, cách sử dụng và chủ sở hữu quy tắc** để kiểm chứng một khái niệm còn thiếu.
- Phân biệt Value Object của miền nghiệp vụ với request DTO chỉ phục vụ truyền dữ liệu.
- Tách một cụm dữ liệu có ý nghĩa, chuyển cả hành vi liên quan và bảo vệ hợp đồng của caller.
- Viết test cho điều kiện biên, hành vi cũ/mới, mapping và dữ liệu không hợp lệ.
- Giải thích khi nào **không nên** gom các giá trị dù chúng thường xuyên được truyền cùng nhau.

## 1. Data Clumps là gì?

**Data Clumps** là một code smell xuất hiện khi một nhóm giá trị có liên hệ thường được lặp lại dưới dạng các trường hoặc tham số độc lập, đặc biệt nếu nhóm ấy có **ý nghĩa và các quy tắc chung** mà chưa được biểu diễn thành một khái niệm rõ ràng.

Những biểu hiện thường gặp:

| Vị trí | Biểu hiện | Giả thuyết cần kiểm chứng |
| --- | --- | --- |
| **Chữ ký hàm** | `schedule(startMs, endMs, ...)`; `cancel(startMs, endMs, ...)` | Có khái niệm “khoảng thời gian” với điều kiện hợp lệ chung? |
| **Trường dữ liệu** | Nhiều lớp cùng có `street`, `city`, `postalCode` | Có cùng một ý nghĩa Address và quy tắc xác thực không? |
| **DTO/event** | Các message đều có `amountMinorUnits` và `currency` | Hai trường biểu diễn một giá trị tiền tệ thống nhất? |
| **Logic kiểm tra lặp** | Nhiều nơi cùng kiểm tra `start < end` | Một bất biến đang bị phân tán? |
| **Chuỗi caller** | Nơi A truyền nhiều giá trị sang B, rồi B chuyển nguyên bộ sang C | Nhóm dữ liệu có cần một hợp đồng đặt tên rõ ràng? |

Không phải cứ hai giá trị đi cùng là có smell. Một hàm `move(x, y)` ngắn, rõ nghĩa, dùng cục bộ có thể hoàn toàn tốt. Ngược lại, `amount` không kèm đơn vị tiền, `currency` nằm ở một tầng khác, còn quy tắc đổi tiền được sao chép nhiều nơi là tín hiệu mạnh về một khái niệm **Money** chưa được mô hình hóa đúng.

### Hai giả thuyết cạnh tranh

Khi phát hiện một nhóm dữ liệu, hãy chủ động kiểm tra **cả hai** khả năng:

1. **Có khái niệm bị thiếu:** các giá trị cùng mô tả một thực thể/value, có điều kiện hợp lệ hoặc hành vi chung, và thường đổi cùng một lý do.
2. **Chỉ tình cờ đứng cạnh nhau:** các giá trị được gom vì một màn hình, một lời gọi, một báo cáo hoặc một bước điều phối; mỗi giá trị có nguồn gốc và quyền sở hữu riêng.

Mục tiêu không phải gắn nhãn mọi cụm là lỗi. Mục tiêu là nhận diện nhóm nào đáng có **tên, kiểu và ranh giới riêng** vì việc đó sẽ làm mã chính xác và dễ thay đổi hơn.

## 2. Phép thử ý nghĩa: cùng khái niệm hay chỉ cùng xuất hiện?

Trước khi tạo class hoặc object, hãy trả lời các câu hỏi sau:

| Câu hỏi | Dấu hiệu **có khái niệm chung** | Dấu hiệu **đi cùng do ngẫu nhiên** |
| --- | --- | --- |
| **Định nghĩa** | Có thể đặt tên cho cả nhóm bằng một danh từ miền rõ nghĩa | Chỉ đặt được tên chung chung như `data`, `info`, `options` |
| **Bất biến** | Có điều kiện ràng buộc giữa các giá trị: `start < end` | Mỗi giá trị hợp lệ độc lập, không có quy tắc chung |
| **Hành vi** | Có phép tính/kiểm tra tự nhiên cần cả nhóm: `contains`, `duration` | Hành vi chỉ là chuyển tiếp nguyên dữ liệu cho nhiều hệ thống |
| **Vòng đời** | Các giá trị được tạo/chốt/thay đổi cùng nhau | Một giá trị đổi vì nghiệp vụ A, giá trị khác đổi vì nghiệp vụ B |
| **Quyền sở hữu** | Một nhóm/chính sách quyết định ý nghĩa của cả nhóm | Các giá trị thuộc nhiều chính sách hoặc bounded context |
| **Tính thay thế** | Có thể truyền nhóm đó tới nhiều thao tác cùng ngữ nghĩa | Các chức năng chỉ nhận chung dữ liệu do thiết kế giao diện |
| **Điều kiện biên** | Mọi nơi thống nhất cách xử lý sai, rỗng, đơn vị và giới hạn | Có những quy tắc khác nhau dù trường trông giống nhau |
| **Tác động thay đổi** | Sửa một quy tắc buộc sửa nhiều nơi đang thao tác trên nhóm | Khi một giá trị đổi, các giá trị khác không liên quan |

**Ví dụ ứng viên mạnh:** `startAtMs` và `endAtMs` mô tả cùng một **khung giao hàng**, bắt buộc là số nguyên millisecond hợp lệ, `startAtMs < endAtMs`, áp dụng quy ước khoảng nửa mở `[start, end)`, và có các thao tác `durationMs()`, `contains()`. Các quy tắc đó có thể thuộc một `DeliveryWindow`.

**Ví dụ ứng viên yếu:** `customerEmail`, `discountCode` và `shouldPrintReceipt` xuất hiện cùng nhau trong form checkout. Email thuộc liên lạc, mã giảm giá thuộc khuyến mãi, in biên nhận thuộc lựa chọn đầu ra. Chúng có thể cùng nằm trong một request DTO của use case mà **không tạo thành một Value Object miền có chung bất biến**.

### Thử loại bỏ một phần tử

Một câu hỏi thực dụng: **“Nếu bỏ một giá trị khỏi nhóm, phần còn lại còn nguyên ý nghĩa không?”** Một `start` không có `end` thường không đủ mô tả một *khung giao hàng hoàn chỉnh*; một kinh độ đứng một mình chưa đủ mô tả tọa độ địa lý. Trái lại, một email liên hệ vẫn có ý nghĩa khi không có mã giảm giá.

Đây chỉ là **heuristic**, không phải phép chứng minh. Có những khái niệm hợp lệ với một phần dữ liệu tùy chọn; cũng có những cặp giá trị luôn được truyền chung vì giao thức bên ngoài yêu cầu, dù không nên đưa thành domain object.

## 3. Những cặp nhìn giống nhau nhưng không nên gom bừa

### 3.1. Hai khoảng thời gian có thể thuộc hai chính sách khác nhau

`campaignStartAt` và `campaignEndAt` mô tả **thời gian hiệu lực chiến dịch**; `deliveryStartAt` và `deliveryEndAt` mô tả **khung giao hàng hứa với khách**. Cả hai đều có bắt đầu/kết thúc, nhưng có thể khác:

- Chiến dịch dùng ngày theo múi giờ thị trường và cho phép lịch bắt đầu trong tương lai.
- Giao hàng dùng các thời điểm UTC, có thể bắt buộc thời lượng tối thiểu/tối đa và kiểm tra sức chứa.
- Người chịu trách nhiệm và vòng đời thay đổi khác nhau.

Có thể dùng chung một **kiểu khoảng thời gian tổng quát** nếu hai bên thật sự dùng cùng quy tắc nền tảng, rồi bọc trong hai khái niệm miền riêng. Nhưng không ép cả hai dùng một class `DateRange` ôm toàn bộ quy tắc marketing và vận chuyển. Chia sẻ phép toán kỹ thuật không nhất thiết là chia sẻ **ý nghĩa nghiệp vụ**.

### 3.2. Cùng kiểu dữ liệu không đồng nghĩa cùng vai trò

`buyerId`, `recipientId` và `payerId` có thể đều là chuỗi UUID; đôi khi cả ba trỏ tới một người. Chúng vẫn là ba **vai trò** khác nhau. Đặt chúng vào một `PersonIds` chung không giúp quản lý bất biến nào nếu nhóm chỉ xuất hiện cùng nhau trên hóa đơn.

### 3.3. DTO có thể gom dữ liệu hợp lệ mà không phải domain model

Ví dụ:

```ts
type CheckoutRequest = {
  customerId: string;
  couponCode?: string;
  sendEmail: boolean;
};
```

`CheckoutRequest` là một nhóm dữ liệu hợp lý **để nhận một lệnh checkout**. Nhưng nó không nhất thiết là đối tượng miền phải tự xác thực coupon, quản lý email và sở hữu khách hàng. Request/DTO thể hiện ranh giới giao tiếp; domain object hoặc value object thể hiện **trách nhiệm và quy tắc**. Cả hai đều có chỗ dùng, với mức độ đóng gói khác nhau.

## 4. Ca nghiên cứu: cặp thời điểm của một khung giao hàng

Một dịch vụ vận chuyển dùng `slotStartAtMs` và `slotEndAtMs` trong hai tác vụ:

1. **Báo phí giao hàng:** cần độ dài khung giao hàng để chọn mức phí.
2. **Đặt giữ khung:** cần cùng hai thời điểm để tạo reservation ở gateway.

Giả sử hai tác vụ dùng **cùng định nghĩa khung giao hàng hợp lệ**: thời điểm là số nguyên millisecond tính từ epoch, không âm, bắt đầu trước kết thúc; khoảng biểu diễn dạng **nửa mở** `[start, end)`. Cơ chế tính phí ví dụ: khung dưới một giờ có phí cơ bản `1500` cents, từ một giờ trở lên có phí `2500` cents; dịch vụ ưu tiên cộng `700` cents. Đây là **quy tắc minh họa**, không phải chính sách giá/vận chuyển thực tế.

### 4.1. Trước refactoring: dữ liệu và validation lặp ở hai nơi

```ts
type Priority = "NORMAL" | "PRIORITY";
type Reservation = { reservationId: string };

interface CourierGateway {
  reserve(input: {
    orderId: string;
    slotStartAtMs: number;
    slotEndAtMs: number;
  }): Promise<Reservation>;
}

function quoteDeliveryFeeCents(
  slotStartAtMs: number,
  slotEndAtMs: number,
  priority: Priority
): number {
  if (!Number.isSafeInteger(slotStartAtMs)
      || !Number.isSafeInteger(slotEndAtMs)
      || slotStartAtMs < 0 || slotEndAtMs <= slotStartAtMs) {
    throw new Error("Invalid delivery window");
  }
  const durationMs = slotEndAtMs - slotStartAtMs;
  const baseCents = durationMs < 3_600_000 ? 1500 : 2500;
  return baseCents + (priority === "PRIORITY" ? 700 : 0);
}

async function reserveDeliverySlot(
  orderId: string,
  slotStartAtMs: number,
  slotEndAtMs: number,
  gateway: CourierGateway
): Promise<Reservation> {
  if (!Number.isSafeInteger(slotStartAtMs)
      || !Number.isSafeInteger(slotEndAtMs)
      || slotStartAtMs < 0 || slotEndAtMs <= slotStartAtMs) {
    throw new Error("Invalid delivery window");
  }
  return gateway.reserve({ orderId, slotStartAtMs, slotEndAtMs });
}
```

Hai hàm đang sao chép cùng một kiểm tra cho **hai giá trị liên quan**. Nếu nhóm thay quy tắc biên cho khung giao hàng, họ phải cập nhật cả báo phí và đặt giữ; chỉ cập nhật một bên có thể tạo **Shotgun Surgery** và hành vi không nhất quán. Đây là bằng chứng mạnh hơn việc thấy hai tham số đứng cạnh nhau.

Tuy vậy, `priority` chỉ ảnh hưởng **mức phí**; `orderId` và `gateway` chỉ cần cho **đặt giữ**. Không có lý do nhét chúng vào `DeliveryWindow`. Cần đặt ranh giới theo quy tắc chung của `start/end`, giữ những trách nhiệm riêng ở lớp/hàm thích hợp.

### 4.2. Mô hình khái niệm còn thiếu: `DeliveryWindow`

Một Value Object có tên rõ có thể giữ **dữ liệu cùng bất biến và hành vi liên quan**:

```ts
class DeliveryWindow {
  private constructor(
    readonly startAtMs: number,
    readonly endAtMs: number
  ) {
    Object.freeze(this);
  }

  static create(startAtMs: number, endAtMs: number): DeliveryWindow {
    if (!Number.isSafeInteger(startAtMs)
        || !Number.isSafeInteger(endAtMs)
        || startAtMs < 0 || endAtMs <= startAtMs) {
      throw new Error("Invalid delivery window");
    }
    return new DeliveryWindow(startAtMs, endAtMs);
  }

  durationMs(): number {
    return this.endAtMs - this.startAtMs;
  }

  contains(atMs: number): boolean {
    return this.startAtMs <= atMs && atMs < this.endAtMs;
  }
}
```

Các quyết định trong ví dụ:

- `create()` là **điểm tạo có kiểm tra**, giúp code TypeScript đã dùng factory làm việc với một khung hợp lệ.
- `durationMs()` là hành vi tự nhiên của cả hai mốc; bên gọi không phải lặp công thức.
- `contains()` minh họa quy ước `[start, end)`, tức **bao gồm đầu, loại trừ cuối**.
- `Object.freeze(this)` ngăn gán lại các thuộc tính của instance ở runtime trong ví dụ chỉ có trường primitive. `readonly` và `private constructor` chủ yếu là ràng buộc tại compile time; dữ liệu không tin cậy từ JavaScript/JSON vẫn cần validation lúc đi vào hệ thống.
- `DeliveryWindow` **không** sở hữu lựa chọn ưu tiên, mã đơn hàng, chính sách phí hay thao tác giữ chỗ: những trách nhiệm đó có lý do thay đổi khác.

Trong một miền phức tạp, có thể phải thêm giới hạn thời lượng, vùng giờ, ngày nghỉ hoặc chuẩn hóa thời điểm. Những quy tắc đó **không tự nhiên được thêm** chỉ vì tạo Value Object; phải xác nhận với nghiệp vụ và test trước khi đổi.

### 4.3. Chuyển hành vi sử dụng cặp dữ liệu sang kiểu có tên

Hai hàm lõi sau có API mới. Chúng thay thế phần nghiệp vụ của mã cũ:

```ts
function quoteFeeForWindowCents(
  window: DeliveryWindow,
  priority: Priority
): number {
  const baseCents = window.durationMs() < 3_600_000 ? 1500 : 2500;
  return baseCents + (priority === "PRIORITY" ? 700 : 0);
}

function reserveWindow(
  orderId: string,
  window: DeliveryWindow,
  gateway: CourierGateway
): Promise<Reservation> {
  return gateway.reserve({
    orderId,
    slotStartAtMs: window.startAtMs,
    slotEndAtMs: window.endAtMs
  });
}
```

Nếu các caller cũ cần thời gian chuyển đổi, có thể giữ **adapter** với chữ ký vị trí ban đầu:

```ts
// Thay thế implementation cũ bằng các adapter này trong cùng module.
function quoteDeliveryFeeCents(
  slotStartAtMs: number,
  slotEndAtMs: number,
  priority: Priority
): number {
  const window = DeliveryWindow.create(slotStartAtMs, slotEndAtMs);
  return quoteFeeForWindowCents(window, priority);
}

async function reserveDeliverySlot(
  orderId: string,
  slotStartAtMs: number,
  slotEndAtMs: number,
  gateway: CourierGateway
): Promise<Reservation> {
  const window = DeliveryWindow.create(slotStartAtMs, slotEndAtMs);
  return reserveWindow(orderId, window, gateway);
}
```

**Lưu ý đọc code:** các đoạn “trước” và “sau” mô tả các phiên bản thay thế, không khai báo đồng thời hai hàm `quoteDeliveryFeeCents` hay `reserveDeliverySlot` cùng tên trong một file. Những kiểu dữ liệu, class và hàm lõi được dùng lại từ các đoạn trước.

Adapter của hàm báo phí **vẫn ném lỗi đồng bộ** khi khung không hợp lệ. Adapter của hàm đặt giữ là **`async`**, nên lỗi từ `DeliveryWindow.create()` trở thành Promise rejection như trước. Hàm gateway vẫn chỉ được gọi một lần ở trường hợp hợp lệ; trường hợp không hợp lệ vẫn không gọi gateway. Đây là các **cam kết hành vi** cần kiểm thử, không nên chỉ suy ra từ cách đặt tên.

### 4.4. Ranh giới dữ liệu đi qua các tầng

```mermaid
flowchart LR
    A["UI/API: startAtMs, endAtMs"] --> B["Adapter + validation"]
    B --> C["DeliveryWindow"]
    C --> D["Quote: durationMs"]
    C --> E["Reserve: lấy hai mốc thời gian"]
    D --> F["Pricing policy"]
    E --> G["CourierGateway: payload phẳng"]
```

API và gateway bên ngoài có thể yêu cầu hai trường riêng; **không nhất thiết đổi JSON schema** chỉ vì domain model dùng `DeliveryWindow`. Adapter tạo đối tượng miền ở ranh giới vào và trải nó ra payload ở ranh giới ra. Nếu API công khai cần thay đổi schema, đó là một thay đổi hợp đồng cần versioning và kiểm thử riêng.

## 5. Kiểm chứng bằng test: bất biến, hành vi và tương thích

Trước khi tách, ghi rõ các hành vi quan sát được và điều kiện biên. Không tự đổi logic bằng cách “nâng cấp validation” khi mục tiêu chỉ là gom dữ liệu.

| Tình huống | Kết quả của ví dụ | Điều cần giữ |
| --- | --- | --- |
| `start=0`, `end=1_800_000`, `NORMAL` | Phí `1500` cents | Cùng phép tính trước/sau |
| `start=0`, `end=3_600_000`, `PRIORITY` | Phí `3200` cents | Biên **đúng một giờ** và phụ phí ưu tiên |
| `start=end` | Lỗi `Invalid delivery window` | Không tạo khung rỗng |
| `end<start` | Lỗi `Invalid delivery window` | Không tự đảo hai thời điểm |
| `start` hoặc `end` không phải số nguyên an toàn | Lỗi `Invalid delivery window` | Không tự làm tròn |
| Reserve hợp lệ | Payload có `orderId`, `slotStartAtMs`, `slotEndAtMs` | Một lần gọi gateway, đúng tên trường |
| Reserve không hợp lệ | Promise rejection | Gateway không được gọi |
| `contains(start)` và `contains(end)` | `true` và `false` | Quy ước khoảng nửa mở |

### 5.1. Unit test cho Value Object

Các đoạn sau sử dụng **Vitest** và các định nghĩa TypeScript từ ví dụ:

```ts
import { describe, expect, it, vi } from "vitest";

describe("DeliveryWindow", () => {
  it("bảo vệ ranh giới và tính thời lượng", () => {
    const window = DeliveryWindow.create(1_000, 4_000);
    expect(window.durationMs()).toBe(3_000);
    expect(window.contains(1_000)).toBe(true);
    expect(window.contains(3_999)).toBe(true);
    expect(window.contains(4_000)).toBe(false);
  });

  it.each([
    [0, 0],
    [10, 9],
    [-1, 10],
    [0.5, 10],
    [0, Number.POSITIVE_INFINITY]
  ])("từ chối cặp thời điểm không hợp lệ: %s, %s", (start, end) => {
    expect(() => DeliveryWindow.create(start, end))
      .toThrow("Invalid delivery window");
  });
});
```

`contains()` trong ví dụ chỉ dùng với thời điểm số hữu hạn hợp lệ; nếu đây là API public nhận dữ liệu không tin cậy, cần xác nhận chính sách xử lý input không phải số nguyên rồi bổ sung kiểm tra/test tương ứng.

### 5.2. So sánh API cũ và API mới

```ts
describe("DeliveryWindow migration", () => {
  it("báo cùng mức phí qua chữ ký cũ và object mới", () => {
    const startAtMs = 0;
    const endAtMs = 3_600_000;
    const window = DeliveryWindow.create(startAtMs, endAtMs);

    expect(quoteDeliveryFeeCents(startAtMs, endAtMs, "PRIORITY"))
      .toBe(3200);
    expect(quoteFeeForWindowCents(window, "PRIORITY"))
      .toBe(3200);
  });

  it("đặt giữ gửi cùng payload từ cả hai cách gọi", async () => {
    const reserve = vi.fn(async () => ({ reservationId: "RSV-1" }));
    const gateway: CourierGateway = { reserve };
    const window = DeliveryWindow.create(1_000, 4_000);

    const oldResult = await reserveDeliverySlot(
      "O-1", 1_000, 4_000, gateway
    );
    const newResult = await reserveWindow("O-1", window, gateway);

    expect(oldResult).toEqual({ reservationId: "RSV-1" });
    expect(newResult).toEqual(oldResult);
    expect(reserve).toHaveBeenCalledTimes(2);
    expect(reserve).toHaveBeenNthCalledWith(1, {
      orderId: "O-1",
      slotStartAtMs: 1_000,
      slotEndAtMs: 4_000
    });
    expect(reserve).toHaveBeenNthCalledWith(2, {
      orderId: "O-1",
      slotStartAtMs: 1_000,
      slotEndAtMs: 4_000
    });
  });

  it("không gọi gateway khi khoảng thời gian không hợp lệ", async () => {
    const reserve = vi.fn(async () => ({ reservationId: "RSV-2" }));
    await expect(
      reserveDeliverySlot("O-1", 8_000, 8_000, { reserve })
    ).rejects.toThrow("Invalid delivery window");
    expect(reserve).not.toHaveBeenCalled();
  });
});
```

**Đừng gọi cả API cũ và mới lên gateway vận chuyển thật để “so sánh”**: hai request có thể tạo hai reservation. Ví dụ dùng **fake gateway** ghi nhận lời gọi, tránh tác dụng phụ thật. Với API ngoài, cần contract/integration test trong môi trường cô lập và điều kiện idempotency phù hợp.

### 5.3. Test kiểm tra giả thuyết chứ không chỉ kiểm tra implementation

Test sau khi gom chỉ có giá trị nếu phản ánh **quy tắc nghiệp vụ đã được xác nhận**. Câu hỏi trước khi dùng cùng `DeliveryWindow`:

- Hai luồng có cùng quy ước `[start, end)` không, hay một luồng dùng biên cuối bao gồm?
- Hai luồng có chung đơn vị millisecond hay một luồng nhận giây?
- Có luồng nào chấp nhận khung thời gian rỗng, lịch mở, hoặc giá trị chưa biết không?
- Dữ liệu giá được chốt ở cùng thời điểm hay cần snapshot khác?
- Đối tượng miền mới có làm thay đổi error type, thời điểm validation hoặc cách serialize không?

Nếu một câu trả lời khác nhau, có thể chỉ nên dùng chung một **phép toán thuần** hoặc một kiểu cơ sở, thay vì ép mọi luồng dùng cùng một object có bất biến cứng.

## 6. Quy trình quyết định có nên Introduce Parameter Object / Value Object

```mermaid
flowchart TD
    A["Quan sát nhóm dữ liệu lặp"] --> B["Liệt kê nơi xuất hiện và caller"]
    B --> C["Xác định ý nghĩa, đơn vị, vòng đời, chủ sở hữu"]
    C --> D["Tìm bất biến và hành vi chung"]
    D --> E{"Thật sự cùng một khái niệm?"}
    E -- "Không" --> F["Giữ tách biệt hoặc DTO theo use case"]
    E -- "Chưa rõ" --> G["Đọc code, PR, bug và test; hỏi nghiệp vụ"]
    G --> C
    E -- "Có" --> H["Chọn tên và ranh giới object"]
    H --> I["Bảo vệ hành vi bằng characterization test"]
    I --> J["Di chuyển caller qua adapter theo bước"]
    J --> K["Test invariant, payload, lỗi, persistence"]
    K --> L{"Thiết kế dễ thay đổi hơn?"}
    L -- "Chưa" --> M["Xem lại ranh giới hoặc giữ cách cũ"]
    L -- "Có" --> N["Ghi nhận quyết định và xóa alias hết hạn"]
```

### Bước 1 — Tìm cụm và các nơi sử dụng

Tìm nhóm trường xuất hiện trong nhiều hàm, class, event hoặc query. Có thể dùng **Find References**, call graph và tìm kiếm văn bản để lấy ứng viên. Tránh suy ra một cặp chỉ từ tên giống nhau: `startAt` trong chiến dịch khuyến mãi và `startAt` trong giao hàng chưa chắc thuộc cùng mô hình.

Ghi bảng ngắn:

| Nhóm dữ liệu | Nơi dùng | Điều kiện chung? | Lý do thay đổi |
| --- | --- | --- | --- |
| `slotStartAtMs`, `slotEndAtMs` | Báo phí, reserve, kiểm tra lịch | Cả hai là cùng một khung hợp lệ; `start < end` | Chính sách khung giao hàng |
| `customerEmail`, `couponCode`, `sendEmail` | Form checkout và DTO | Chưa tìm thấy bất biến chung | Liên lạc, khuyến mãi, tùy chọn đầu ra |
| `amountMinorUnits`, `currency` | Thanh toán, hoàn tiền | Giá trị tiền phải gắn đúng đơn vị tiền tệ | Chính sách tiền và thanh toán |

### Bước 2 — Đặt tên và phát biểu giả thuyết có thể bác bỏ

Ví dụ: “Ba nơi đều tự kiểm tra `startAtMs < endAtMs` cho khung giao hàng, có thể chúng đang thiếu `DeliveryWindow`. Nếu nơi A chấp nhận thời điểm kết thúc bằng bắt đầu nhưng nơi B không, ta không được ép chung validation.”

Tên hữu ích gắn với nghiệp vụ: `DeliveryWindow`, `Money`, `GeoCoordinate`. Tên `Params`, `Payload`, `MiscData` có thể đúng với DTO kỹ thuật, nhưng thường không làm rõ **quy tắc miền** mà ta muốn đóng gói.

### Bước 3 — Thu thập bằng chứng từ nhiều nguồn

| Bằng chứng | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Các điều kiện validate giống nhau | Có thể có một bất biến bị sao chép | Có thể giống cú pháp nhưng khác quy tắc tại biên |
| Nhiều caller truyền nguyên nhóm trường | Có thể có khái niệm chưa được đặt tên | Một use case cũng thường chuyển nhiều dữ liệu không liên quan |
| Lịch sử PR sửa các trường cùng lúc | Có thể cùng lý do thay đổi | Commit lớn dễ gộp nhiều nhiệm vụ khác nhau |
| Unit/contract test mô tả cùng hành vi | Có thể xác nhận ý nghĩa và tính tương đương | Thiếu test không chứng minh không có khái niệm chung |
| Độ dài chữ ký, số nơi lặp, LCOM/coupling | Khoanh vùng để review | Không có ngưỡng cố định tự kết luận Data Clumps |
| Thảo luận với người hiểu miền nghiệp vụ | Làm rõ chủ sở hữu và quy ước | Cần đối chiếu với hành vi thực tế và hợp đồng đã phát hành |

### Bước 4 — Chọn hình thức biểu diễn phù hợp

| Lựa chọn | Dùng khi | Đề phòng |
| --- | --- | --- |
| **Value Object** | Có định nghĩa, bất biến, phép toán và danh tính theo giá trị | Không nhồi chính sách ngoài ngữ cảnh; thiết kế bất biến rõ |
| **Parameter Object / Request DTO** | Cần làm rõ chữ ký hoặc đóng gói dữ liệu một use case | Không coi mọi trường của DTO là một khái niệm miền |
| **Extract Class / Entity** | Nhóm dữ liệu có trạng thái và hành vi thay đổi cùng vòng đời | Bảo vệ invariant và danh tính, tránh hai nguồn trạng thái |
| **Hàm thuần dùng chung** | Chỉ có một phép toán giống nhau nhưng khái niệm miền khác | Đừng tạo class/abstraction lớn khi chưa có trách nhiệm chung |
| **Giữ nguyên** | Nhóm chỉ tình cờ đi cùng; chi phí chuyển đổi vượt lợi ích | Có thể cải thiện tên tham số và test thay vì tái cấu trúc |

### Bước 5 — Refactor nhỏ và bảo vệ các caller

Nếu object mới thay chữ ký positional, có thể đặt adapter giữ API cũ rồi chuyển caller từng nhóm. Lưu ý **thứ tự đánh giá biểu thức**, default, `null`/`undefined`, kiểu lỗi đồng bộ hay Promise rejection và dữ liệu gửi tới service ngoài. Với lưu trữ, cần giữ mapping JSON/DB hợp đồng cũ khi việc đổi schema chưa được phê duyệt.

### Bước 6 — Đo kết quả và giữ ranh giới đúng

Hỏi sau khi tách: một quy tắc được sửa ở bao nhiêu nơi? Người đọc có hiểu vì sao các trường thuộc cùng nhau? Test có thể chạy độc lập hơn? API có ít lỗi truyền nhầm đơn vị? Có sinh thêm lớp chỉ chứa getter/setter, dependency vòng hoặc sao chép trạng thái không? Nếu câu trả lời không cải thiện, cân nhắc ranh giới khác.

## 7. Lỗi thường gặp khi “xử lý” Data Clumps

### 7.1. Tạo một object khổng lồ cho mọi tham số

```ts
type EverythingContext = {
  customerId: string;
  couponCode?: string;
  email: string;
  slotStartAtMs: number;
  slotEndAtMs: number;
  databaseConnection: unknown;
  sendReceipt: boolean;
};
```

Tên `EverythingContext` che giấu trách nhiệm; các nơi chỉ cần khung giao hàng nay phải biết cả kết nối DB và email. Nếu các nhóm đổi độc lập, object này có thể biến thành **Large Class/Long Parameter List ở cấp đối tượng**. Nên tách theo **hợp đồng và quyền sở hữu thật**, không theo mong muốn truyền “một tham số duy nhất”.

### 7.2. Gom hai khái niệm chỉ vì giống hình dạng

Một `DateRange` chung được dùng để mô tả lịch khuyến mãi, khung giao hàng, kỳ kế toán và phiên làm việc, rồi thêm cờ `isCampaign`, `includeEnd`, `allowEmpty`. Nếu các quy tắc thực sự khác nhau, những cờ ấy cho thấy lớp chung đang cố chứa nhiều trách nhiệm. Có thể giữ loại dữ liệu nền dùng chung và tạo **wrapper theo ngữ cảnh**, hoặc giữ riêng hoàn toàn nếu đơn giản và rõ hơn.

### 7.3. Chỉ chuyển trường dữ liệu, để validation lặp lại

```ts
type DeliveryWindowData = { startAtMs: number; endAtMs: number };

function quote(window: DeliveryWindowData) {
  if (window.startAtMs >= window.endAtMs) throw new Error("Invalid");
}

function reserve(window: DeliveryWindowData) {
  if (window.startAtMs >= window.endAtMs) throw new Error("Invalid");
}
```

Ví dụ rút gọn này vẫn có **hai nơi sở hữu validation**. Nếu mục tiêu là đóng gói bất biến, cần một điểm tạo/kiểm tra được dùng chung, hoặc một hợp đồng validation riêng phù hợp với DTO/biên hệ thống. Tuy nhiên, không được suy ra “DTO phải chứa business methods”; đôi khi chuyển dữ liệu qua wire cần dạng phẳng và validation ở domain boundary mới hợp lý.

### 7.4. Di chuyển dữ liệu nhưng làm đổi đơn vị hoặc ngữ nghĩa

Một API cũ dùng millisecond, class mới dùng second; hai trường vẫn mang tên `start`/`end` nhưng giá trị khác. Hoặc API cũ cho phép kết thúc bao gồm, class mới dùng nửa mở. Đây là **thay đổi nghiệp vụ/hợp đồng**, phải có chuyển đổi rõ ràng và test. Không coi đây là một refactoring “không đổi hành vi”.

### 7.5. Để lộ object có thể sửa từ bên ngoài

Một Value Object nên bảo vệ quy tắc tại nơi tạo và trong suốt vòng đời. Nếu getter trả về mảng mutable hoặc method cho cập nhật từng trường độc lập, caller có thể phá bất biến: đổi `end` thành nhỏ hơn `start` mà không kiểm tra. Với tập dữ liệu có tham chiếu con, `Readonly<T>` và `Object.freeze` nông chưa đủ tạo bất biến sâu; cân nhắc tạo bản sao hoặc thiết kế dữ liệu bất biến thực sự.

### 7.6. Bỏ qua biến thể thời gian, null và tình trạng chưa hoàn chỉnh

Một form có thể lưu `startAt` trước khi người dùng chọn `endAt`. Nếu object miền bắt buộc cả hai, đừng tạo `DeliveryWindow` giả bằng một mốc `0` để “qua validation”. Có thể giữ **draft DTO** riêng chứa giá trị chưa hoàn chỉnh, rồi chỉ tạo Value Object sau khi nhập đủ và hợp lệ. Cách phân biệt này giúp thể hiện rõ bước chuyển từ **dữ liệu đang nhập** sang **khái niệm đã được xác nhận**.

### 7.7. Đổi cấu trúc lưu trữ không cần thiết

Việc tạo `DeliveryWindow` trong code không bắt buộc đổi bảng `deliveries(start_ms, end_ms)` sang một cột JSON. Có thể giữ schema cũ và map vào Value Object ở repository. Nếu đổi schema/event/API thật, cần kế hoạch tương thích, migration, contract test và xác minh dữ liệu cũ.

## 8. Data Clumps liên hệ thế nào với những code smell khác?

| Code smell | Liên hệ với cụm dữ liệu | Cách kiểm chứng |
| --- | --- | --- |
| **Long Parameter List** | Cùng một bộ trường xuất hiện trong nhiều chữ ký dài | Một Parameter Object có tên có làm rõ API không? |
| **Duplicate Code** | Bất biến/công thức xử lý cùng bộ trường bị lặp | Các nơi có **cùng quy tắc**, kể cả điều kiện biên không? |
| **Large Class** | Một lớp chứa nhiều cụm trường và phương thức ít liên hệ | Các nhóm có lý do thay đổi độc lập và chủ sở hữu khác không? |
| **Feature Envy** | Hàm ở nơi khác liên tục đọc `a.start`, `a.end` để suy ra hành vi | Phép tính có nên ở Value Object/chính sách phù hợp không? |
| **Shotgun Surgery** | Một thay đổi khái niệm buộc sửa nhiều caller và validator | Có một bất biến chung cần tập trung hay nhiều hợp đồng riêng? |
| **Long Method** | Một luồng dài phải xử lý/tái tạo cùng cụm trong nhiều bước | Có thể đặt tên cho dữ liệu trung gian và tách hàm thuần không? |

Không nên khắc phục smell này bằng cách tự động áp dụng một pattern. **Data Clumps chỉ ra nơi cần đặt câu hỏi về mô hình**, chứ không chỉ ra sẵn câu trả lời là class, record, tuple, DTO hay service.

## 9. Bài tập vận dụng

### Bài tập A — Cùng xuất hiện trên UI

Màn hình đăng ký có `fullName`, `email`, `marketingConsent`. Các trường được gửi cùng trong một request. Có cần tạo `PersonalIdentity` với cả ba trường và phương thức `subscribeMarketing()`?

**Gợi ý:** Không có đủ bằng chứng. Email và tên có thể thuộc thông tin cá nhân, còn consent có vòng đời và yêu cầu kiểm toán riêng. Request DTO hợp lý cho màn hình, nhưng ranh giới domain cần dựa trên quy tắc sở hữu và thay đổi.

### Bài tập B — Hai mốc thời gian

Ba hàm `quoteSlot(start, end)`, `reserveSlot(start, end)` và `isWithinSlot(start, end, at)` đều kiểm tra `start < end` bằng millisecond, dùng quy ước `[start, end)`. Bạn sẽ tạo khái niệm nào, chuyển hành vi gì và kiểm thử thế nào?

**Gợi ý:** `DeliveryWindow` hoặc một khoảng thời gian có tên theo domain; đóng gói kiểm tra cặp thời điểm, `duration` và `contains` nếu cùng ngữ nghĩa. Test biên start/end, số không hợp lệ, payload gateway và tương thích chữ ký cũ.

### Bài tập C — Hai khoảng ngày giống hình dạng

`DiscountCampaign` có `startDate`, `endDate` tính theo ngày địa phương; `DeliveryReservation` dùng `startAtUtc`, `endAtUtc` tính theo UTC. Nhóm muốn dùng cùng `DateRange` vì cả hai đều có hai mốc. Bạn đồng ý không?

**Gợi ý:** Kiểm chứng đơn vị, múi giờ, điều kiện biên, khoảng mở/rỗng và chủ sở hữu quy tắc trước. Có thể chia sẻ phép toán kỹ thuật sau khi chuẩn hóa, nhưng cần giữ ngữ nghĩa và tên miền riêng; đừng ép giống nhau chỉ vì cấu trúc hai trường.

### Bài tập D — Thiếu sự thống nhất về validation

Sau khi tạo `Money(amountMinorUnits, currency)`, một service vẫn kiểm tra amount không âm còn service khác cho amount âm để biểu diễn refund. Bạn sẽ thống nhất chúng thế nào?

**Gợi ý:** Phân biệt **giá trị tiền** và **quy tắc use case**. Giá trị âm có thể hợp lệ với một kiểu tiền tổng quát nhưng không hợp lệ cho một yêu cầu thanh toán cụ thể. Đừng đưa quy tắc “không âm” vào `Money` nếu nó vô tình cấm những nghiệp vụ đúng; có thể dùng `PositiveAmount` hoặc validation ở ranh giới thanh toán.

### Bài tập E — Chỉ số cho quyết định refactoring

Một công cụ phát hiện 18 cặp trường lặp lại; chỉ một cặp có lỗi cập nhật thiếu khi thay quy tắc, còn những cặp khác thuộc DTO báo cáo ổn định. Bạn ưu tiên cặp nào và tại sao?

**Gợi ý:** Ưu tiên nơi có khái niệm rõ, lỗi cập nhật thiếu và test được hợp đồng. Số lần lặp là tín hiệu sàng lọc, không phải thứ hạng lợi ích chắc chắn.

### Mẫu ghi chép để phân biệt cụm dữ liệu

```text
Nhóm nghi vấn:       slotStartAtMs + slotEndAtMs
Ngữ cảnh:            Đặt giữ khung giao hàng
Vị trí xuất hiện:    Báo phí, reserve, check availability
Tên khái niệm:       DeliveryWindow
Đơn vị:              Millisecond epoch, số nguyên an toàn
Bất biến:            0 <= start < end; khoảng [start, end)
Hành vi chung:       durationMs, contains
Chủ sở hữu quy tắc:  Chính sách khung giao hàng
Phản chứng cần tìm:  Luồng chấp nhận biên khác hoặc lịch chưa hoàn chỉnh
Không thuộc nhóm:   orderId, priority, notificationEmail, gateway
Refactoring ứng viên: Value Object + adapter chữ ký cũ
Test bảo vệ:         Biên, giá trị lỗi, phí, payload, Promise rejection
Tiêu chí thành công: Một nơi quản lý invariant, caller rõ, không tăng coupling
```

## Ghi nhớ

**Data Clumps đáng xử lý khi những giá trị thường đi cùng thật sự tạo thành một khái niệm có ý nghĩa, bất biến hoặc hành vi chung.** Hãy tìm bằng chứng từ nơi sử dụng, lý do thay đổi, quy tắc kiểm tra, test và lịch sử; đồng thời chủ động tìm phản ví dụ để tránh gom những dữ liệu chỉ tình cờ xuất hiện trong cùng một use case. Chỉ khi ranh giới đã rõ mới chọn **Parameter Object, Value Object, Extract Class hoặc hàm thuần**, chuyển dữ liệu và hành vi liên quan cùng nhau và kiểm chứng hợp đồng trước/sau. Mục tiêu là giúp người đọc biết **những giá trị nào thuộc về nhau và vì sao**, đồng thời giảm sai lệch quy tắc và rủi ro bảo trì mà không tạo thêm một đối tượng gom dữ liệu vô nghĩa.
