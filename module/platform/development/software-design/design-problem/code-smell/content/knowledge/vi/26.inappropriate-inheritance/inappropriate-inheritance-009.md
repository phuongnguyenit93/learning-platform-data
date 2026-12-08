# Kiểm chứng bất biến và hợp đồng sau khi thay đổi hệ thống phân cấp

Một hệ thống giao hàng thường có hai quy trình: **giao tận nơi** và **nhận tại cửa hàng**. Cả hai đều đưa hàng đến tay khách, nhưng chỉ giao tận nơi có hành động **bàn giao cho hãng vận chuyển**. Nếu lớp cha `Fulfillment` yêu cầu mọi lớp con phải cài `dispatch()`, một lớp `StorePickupFulfillment` có thể phải viết method ném `UnsupportedOperation` hoặc giả lập trạng thái “đã giao cho hãng”. Khi thêm loại nhận hàng mới hoặc thay hệ thống phân cấp, phần mềm có thể tiếp tục biên dịch nhưng hành vi đã sai.

Bài **“Kiểm chứng bất biến và hợp đồng sau khi thay đổi hệ thống phân cấp”** thuộc chương **Kế thừa không phù hợp** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu không phải chỉ thay `extends` bằng interface, xóa một subclass hoặc giảm số dòng. Ta cần chứng minh sau thay đổi: **các trạng thái không hợp lệ vẫn bị ngăn chặn; những hành vi từng được cam kết còn đúng; các caller chỉ phụ thuộc vào năng lực thật sự có; dữ liệu lịch sử, API và tác dụng phụ không bị phá vỡ**.

Đây là một bài học trong chương trình nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**. Ta sẽ dùng tình huống thực tế, bảng bất biến, test theo hợp đồng, phân tích lịch sử thay đổi và tiêu chí đo để chọn refactoring phù hợp thay vì sửa kế thừa một cách máy móc.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Giải thích **bất biến (invariant)**, **tiền điều kiện (precondition)**, **hậu điều kiện (postcondition)** và **hợp đồng có thể quan sát được (observable contract)**.
- Nhận diện dấu hiệu của **Inappropriate Inheritance**: lớp con không thật sự là một phiên bản có thể thay thế của lớp cha, method phải ném “không hỗ trợ”, state của lớp cha không có nghĩa với lớp con.
- Phân biệt **kế thừa hành vi**, **đặc tả năng lực bằng interface** và **tái sử dụng implementation bằng composition/delegation**.
- Phát hiện vi phạm **Liskov Substitution Principle (LSP)** kể cả khi TypeScript hoặc Java vẫn cho phép override.
- Viết bảng chuyển trạng thái và test bảo vệ các bất biến trước/sau khi thay đổi hệ thống phân cấp.
- Sử dụng **discriminated unions**, **capability interfaces**, **Replace Subclass with Delegate**, **Collapse Hierarchy** hoặc **Replace Inheritance with Delegation** khi phù hợp.
- Kiểm tra các ràng buộc khó thấy: ordering, quyền truy cập, idempotency, transaction, constructor, serialization, event, data migration và consumer cũ.
- Đánh giá refactoring bằng **bằng chứng về hành vi được giữ và coupling được giảm**, không chỉ số lượng subclass.

## 2. Bất biến và hợp đồng khác nhau thế nào?

### 2.1. Bất biến là điều phải luôn đúng ở những thời điểm đã cam kết

Trong ví dụ giao hàng:

- Một đơn **nhận tại cửa hàng** không bao giờ có `carrierHandoverId` như điều kiện bắt buộc của quy trình nhận.
- Một đơn **giao tận nơi** không được chuyển sang `DELIVERED` nếu chưa có bước bàn giao hợp lệ cho hãng.
- Trạng thái **đã nhận tại cửa hàng** phải gắn với bước xác nhận khách nhận hàng theo quy trình.
- Một yêu cầu hoàn tất không được âm thầm làm mất danh tính đơn.
- Không được ghi một chuyển trạng thái trái phép chỉ vì lớp con thừa hưởng setter `status` công khai.

Một bất biến có thể áp dụng **ngay sau mỗi domain operation**, hoặc chỉ tại **ranh giới commit** theo thiết kế. Đừng viết “mọi lúc luôn đúng” khi hệ thống thật có trạng thái tạm trong transaction, saga hoặc eventual consistency. Hãy nêu rõ **khi nào** điều kiện phải đúng.

### 2.2. Tiền điều kiện là yêu cầu trước khi gọi

Ví dụ với lệnh bàn giao hàng cho hãng:

- Đơn thuộc loại `DELIVERY`.
- Đơn đang `PREPARING`.
- Có mã bàn giao hợp lệ.
- Actor có quyền thực hiện thao tác.
- Không có một lần bàn giao khác đã commit trái hợp đồng.

Một số điều kiện thuộc domain object; một số thuộc authorization/transaction boundary. Không nên nhồi database và IAM vào entity chỉ để nói rằng “mọi thứ được kiểm tra trong base class”.

### 2.3. Hậu điều kiện là lời hứa sau khi thành công

Ví dụ `handOverToCarrier` thành công thì:

- Trạng thái chuyển từ `PREPARING` sang `HANDED_TO_CARRIER`.
- `handoverId` được lưu/đính kèm đúng theo contract.
- Không phát sinh trạng thái `PICKED_UP` vốn thuộc quy trình nhận tại cửa hàng.
- Nếu một event được cam kết phát ra, nó phản ánh trạng thái đã commit đúng.

Cần phân biệt **hậu điều kiện của phép chuyển trạng thái trong bộ nhớ** và **hậu điều kiện của API command** thực hiện ghi bền vững, phát event hoặc gọi bên ngoài.

### 2.4. Hợp đồng còn bao gồm lỗi và tác dụng phụ

| Thành phần hợp đồng | Câu hỏi phải trả lời |
| --- | --- |
| Input | Những giá trị và trạng thái nào được chấp nhận? |
| Output | Caller nhận kết quả có ý nghĩa gì? |
| Precondition | Caller phải bảo đảm điều gì trước lời gọi? |
| Postcondition | Sau thành công, điều gì phải đúng? |
| Invariant | Điều gì không được phép bị phá giữa các trạng thái được công nhận? |
| Error | Gặp trạng thái sai, lỗi quyền hoặc timeout thì xử lý thế nào? |
| Side effect | Có ghi database, tạo vận đơn, phát event, tính phí không? |
| Temporal order | Những bước nào phải xảy ra trước/sau? |
| Concurrency | Hai request cùng cập nhật sẽ được bảo vệ thế nào? |
| Compatibility | Caller và dữ liệu cũ có hiểu hợp đồng mới không? |

**Một hệ thống phân cấp hợp lệ phải cho phép caller dựa vào hợp đồng của kiểu cha hoặc port mà không phải kiểm tra loại cụ thể để tự tránh các lời gọi không hỗ trợ.**

## 3. Nhận diện Inappropriate Inheritance

Kế thừa có thể đang bị dùng sai khi:

- Subclass ném `UnsupportedOperation` cho một method mà lớp cha hứa sẽ thực hiện.
- Subclass phải ghi đè phần lớn method chỉ để vô hiệu hóa hành vi.
- Lớp cha chứa field như `carrierId`, `trackingCode` hoặc `dispatchAt` mà nhiều subclass không bao giờ cần.
- Lớp con tăng tiền điều kiện: mọi `Fulfillment` được phép hoàn tất nhưng một subclass bắt buộc phải có thông tin hãng vận chuyển.
- Lớp con thay đổi hậu điều kiện: base hứa tạo confirmation sau `dispatch`, child chỉ gán một flag.
- Caller liên tục kiểm tra `instanceof` hoặc `kind` trước lời gọi vì không tin contract chung.
- Đổi logic của base class làm nhiều subclass hỏng theo những cách không liên quan.
- Constructor base để lộ mutable `protected status` khiến subclass tự phá state machine.
- “Is-a” chỉ đúng về từ vựng: **StorePickup là một cách hoàn tất đơn**, nhưng **không phải một loại giao hàng bằng hãng vận chuyển**.

Không phải mọi override hoặc `instanceof` đều là smell. Ví dụ một boundary đọc JSON cần phân biệt union type có chủ đích. Cần xem **loại nào thật sự có thể thay thế loại nào theo hợp đồng và lý do thay đổi**, thay vì đếm số subclass.

## 4. Ca nghiên cứu: một lớp cha cho mọi cách nhận hàng

Giả sử hệ thống có ba loại nhận hàng:

| Loại | Hành động chính | Trạng thái hợp lệ trong ví dụ |
| --- | --- | --- |
| `DELIVERY` | Bàn giao cho hãng và xác nhận phát | `PREPARING → HANDED_TO_CARRIER → DELIVERED` |
| `PICKUP` | Chuẩn bị tại cửa hàng và xác nhận khách nhận | `PREPARING → READY_FOR_PICKUP → PICKED_UP` |
| `LOCKER` | Gửi vào tủ nhận và ghi nhận khách mở tủ | `PREPARING → PLACED_IN_LOCKER → COLLECTED` |

Bài sẽ refactor `DELIVERY` và `PICKUP`; `LOCKER` xuất hiện để kiểm chứng khả năng mở rộng về sau. Đây là **quy trình giả định**. Trong hệ thống thật, hoàn trả, hủy, thất bại vận chuyển, quá hạn giữ hàng, COD, bảo hiểm và mất kết nối có thể làm state machine rộng hơn.

### 4.1. Lớp cha mang giả định không đúng cho mọi loại

~~~typescript
type LegacyStatus =
  | "PREPARING"
  | "DISPATCHED"
  | "DELIVERED";

abstract class LegacyFulfillment {
  protected status: LegacyStatus = "PREPARING";

  constructor(public readonly orderId: string) {}

  // Hợp đồng bị hiểu là mọi fulfillment có thể dispatch.
  abstract dispatch(): Promise<void>;

  abstract complete(): Promise<void>;

  currentStatus(): LegacyStatus {
    return this.status;
  }
}

class CourierDelivery extends LegacyFulfillment {
  async dispatch(): Promise<void> {
    this.status = "DISPATCHED";
  }

  async complete(): Promise<void> {
    if (this.status !== "DISPATCHED") {
      throw new Error("Not dispatched");
    }
    this.status = "DELIVERED";
  }
}

class StorePickup extends LegacyFulfillment {
  async dispatch(): Promise<void> {
    throw new Error("Dispatch not supported for pickup");
  }

  async complete(): Promise<void> {
    // Mượn trạng thái DELIVERED cho việc khách đến nhận.
    this.status = "DELIVERED";
  }
}
~~~

Những điều đáng ngờ:

1. `dispatch()` của lớp cha dường như là một năng lực phổ quát nhưng `StorePickup` không có.
2. `DELIVERED` mang nghĩa “hãng vận chuyển giao xong” đối với courier nhưng “khách đã tới cửa hàng” đối với pickup.
3. `protected status` cho subclass quyền gán trạng thái bỏ qua các guard.
4. `StorePickup.complete()` không kiểm tra đã chuẩn bị hàng hoặc xác nhận người nhận.
5. Hợp đồng lỗi bị thay đổi theo subclass.

Đây là ví dụ cố tình không đầy đủ để minh họa smell; **không dùng nó làm workflow fulfillment production**.

### 4.2. Caller hợp lệ theo kiểu cha nhưng thất bại ở runtime

~~~typescript
async function dispatchThenComplete(
  fulfillment: LegacyFulfillment
): Promise<void> {
  await fulfillment.dispatch();
  await fulfillment.complete();
}

await dispatchThenComplete(new CourierDelivery("o-1"));
// Có thể hoàn tất theo logic đơn giản bên trên.

await dispatchThenComplete(new StorePickup("o-2"));
// Ném "Dispatch not supported for pickup".
~~~

Caller dùng đúng method được công bố trên `LegacyFulfillment`. Nhưng một subclass không thể đáp ứng. Nếu base contract **hứa mọi instance có thể dispatch** trong trạng thái `PREPARING`, đây là ví dụ vi phạm LSP.

**Sắc thái quan trọng:** Nếu base contract ngay từ đầu ghi rõ `dispatch` có thể trả lỗi `UNSUPPORTED_CAPABILITY` cho một số loại, subclass ném lỗi có thể **không vi phạm hợp đồng đã viết**. Tuy vậy, abstraction vẫn có thể không hữu ích: một interface buộc caller luôn hỏi capability trước khi gọi thường đáng xem xét tách nhỏ hơn. Không được kết luận LSP chỉ dựa vào việc tồn tại exception.

### 4.3. Dùng getter/setter không đủ sửa sai

~~~typescript
storePickup.setStatus("DISPATCHED");
storePickup.getStatus();
~~~

Đổi `protected status` thành setter `setStatus` công khai vẫn cho phép trạng thái không có nghĩa với pickup. Vấn đề cần sửa là **tập trạng thái và năng lực được mô hình hóa sai**, không phải thiếu một lớp đóng gói cú pháp.

## 5. Chẩn đoán bằng ma trận năng lực và bất biến

Trước khi thay hierarchy, tạo bảng:

| Câu hỏi | Courier delivery | Store pickup | Có thuộc hợp đồng chung? |
| --- | --- | --- | --- |
| Có `orderId`? | Có | Có | Có thể |
| Có trạng thái để hiển thị? | Có | Có | Có, nhưng cần projection có nghĩa |
| Có thể bàn giao cho hãng? | Có | Không | **Không** |
| Có thể thông báo sẵn sàng nhận? | Không theo cùng cách | Có | **Không** |
| Có thể kết thúc thành công? | Có, sau bàn giao | Có, sau chuẩn bị/xác thực nhận | Chỉ chung ở mức khái niệm |
| Có `carrierHandoverId`? | Sau bàn giao | Không | **Không** |
| Có mã nhận hàng? | Không theo hợp đồng này | Có khi chuẩn bị xong | **Không** |
| Có side effect ngoài? | Gọi hãng vận chuyển | In/kiểm tra mã pickup | Có nhưng không cùng operation |
| Có chung chính sách retry? | Phụ thuộc API hãng | Phụ thuộc xác thực cửa hàng | **Không mặc định** |

Các phần **chung về mục đích hiển thị** có thể được mô tả qua interface hoặc projection hẹp. Các phần **riêng về chuyển trạng thái** nên được tách theo năng lực và hợp đồng.

## 6. Bốn loại kiểm chứng trước khi thay kế thừa

### 6.1. Kiểm chứng hành vi đang được yêu cầu

Từ ticket/acceptance criteria: đơn courier sau khi bàn giao có thể hoàn tất; pickup chỉ có thể xác nhận nhận sau khi hàng đã sẵn sàng và người nhận được xác thực. Những yêu cầu này có thể khác với **hành vi lỗi** của mã cũ.

### 6.2. Characterization tests cho hành vi hiện tại

Test mô tả mã cũ để biết refactoring đổi gì:

~~~typescript
describe("legacy hierarchy characterization", () => {
  it("dispatches courier deliveries", async () => {
    const delivery = new CourierDelivery("o-1");

    await delivery.dispatch();

    expect(delivery.currentStatus()).toBe("DISPATCHED");
  });

  it("throws on pickup dispatch in the old model", async () => {
    const pickup = new StorePickup("o-2");

    await expect(pickup.dispatch()).rejects.toThrow(
      "Dispatch not supported for pickup"
    );
  });
});
~~~

Test thứ hai **mô tả giới hạn của thiết kế cũ**; nó không bắt buộc interface mới phải tiếp tục có method `dispatch()` trên pickup. Sau khi tách năng lực, cách bảo vệ phù hợp là **không cung cấp lời gọi dispatch cho pickup**, kèm compile-time/contract tests ở nơi thích hợp.

### 6.3. Kiểm chứng bất biến mới

Ví dụ test cần bảo đảm:

- Không thể chuyển `PREPARING` thẳng sang `DELIVERED`.
- Pickup không có trạng thái `HANDED_TO_CARRIER`.
- Courier không được xác nhận `PICKED_UP` như một pickup.
- Gọi cùng một command lần thứ hai có cách xử lý idempotency được quy định.
- Một workflow lỗi không báo “completed” khi bước bên ngoài chưa commit.

### 6.4. Kiểm chứng tính tương thích

Ngay cả khi domain model tốt hơn, phải xem:

- Có client public API dùng giá trị `DISPATCHED` hay `DELIVERED` không?
- Có event v1 được queue/replay lâu dài không?
- Có dữ liệu cũ lưu trạng thái nhập nhằng không?
- Có plugin, reflection, serialization, ORM hoặc DI container khởi tạo subtype theo tên class không?
- Có consumer ngoài repository phụ thuộc `LegacyFulfillment.dispatch()` không?

**Xóa một class hoặc sửa `extends` không chứng minh các hợp đồng đó đã được bảo vệ.**

## 7. Bản đồ vấn đề trước refactoring

~~~mermaid
flowchart TD
    A["LegacyFulfillment<br/>dispatch + complete + status"] --> B["CourierDelivery"]
    A --> C["StorePickup"]
    B --> D["dispatch → DISPATCHED → DELIVERED"]
    C --> E["dispatch → throws"]
    C --> F["complete → DELIVERED (mượn nghĩa)"]
    G["Caller typed LegacyFulfillment"] --> A
    G --> H["Phải kiểm tra subtype hoặc bắt unsupported"]
~~~

Khi base class vừa sở hữu state chung vừa hứa mọi operation, từng subclass dễ phải “giả vờ” có năng lực không đúng với mình. Mục tiêu thay đổi là **tách hợp đồng chung ở mức đúng** chứ không phải nhất định bỏ hoàn toàn kế thừa.

## 8. Phân biệt “is-a” với “có thể thực hiện hành động”

“Store pickup là một loại fulfillment” có thể đúng về taxonomy. Nhưng điều đó **không** suy ra “store pickup là một dispatchable shipment”.

Một vài câu hỏi thiết kế:

- Một method chỉ thuộc hành vi của **một số loại** hay **mọi loại**?
- Base class hứa một điều mà subtype phải ném lỗi để tránh không?
- Những state nào có nghĩa trên tất cả subtype?
- Có thể định nghĩa **một invariant thống nhất** mà mọi subtype giữ không?
- Caller muốn **đọc trạng thái chung** hay **ra lệnh chuyên biệt**?
- Implementation cần chia sẻ một thuật toán thật hay chỉ trùng vài dòng boilerplate?

### 8.1. Inheritance để chia sẻ code không tự bảo đảm substitutability

Hai workflow đều cần ghi log và kiểm tra ID. Đó chưa phải lý do đặt chúng dưới một base class có `dispatch()`. Có thể dùng:

- Một helper thuần `assertOrderId`.
- Một adapter logger được inject.
- Composition của những service dùng chung.
- Một interface đọc tối thiểu nếu consumer thật sự cần.
- Hai state machine riêng nếu các quy tắc chuyển trạng thái khác nhau.

**Tái sử dụng implementation** và **định nghĩa quan hệ thay thế** là hai quyết định khác nhau.

## 9. Mô hình thay thế: trạng thái riêng cho từng loại

Một hướng TypeScript có thể dùng **discriminated union**. Đầu tiên biểu diễn những trạng thái hợp lệ theo từng loại:

~~~typescript
type DeliveryFlow =
  | Readonly<{
      kind: "DELIVERY";
      orderId: string;
      state: "PREPARING";
    }>
  | Readonly<{
      kind: "DELIVERY";
      orderId: string;
      state: "HANDED_TO_CARRIER";
      handoverId: string;
    }>
  | Readonly<{
      kind: "DELIVERY";
      orderId: string;
      state: "DELIVERED";
      handoverId: string;
      deliveredAtEpochMs: number;
    }>;

type PickupFlow =
  | Readonly<{
      kind: "PICKUP";
      orderId: string;
      state: "PREPARING";
    }>
  | Readonly<{
      kind: "PICKUP";
      orderId: string;
      state: "READY_FOR_PICKUP";
      codeHash: string;
    }>
  | Readonly<{
      kind: "PICKUP";
      orderId: string;
      state: "PICKED_UP";
      codeHash: string;
      pickedUpAtEpochMs: number;
    }>;

type FulfillmentFlow = DeliveryFlow | PickupFlow;
~~~

Trong ví dụ:

- Một `PickupFlow` không có biến thể `HANDED_TO_CARRIER`.
- Một `DeliveryFlow` không có biến thể `PICKED_UP`.
- Trạng thái sau bàn giao **bắt buộc** có `handoverId` theo TypeScript.
- Trạng thái đã nhận tại cửa hàng **bắt buộc** có thông tin từ bước sẵn sàng nhận.
- Không có `status` dùng chung để gán tùy ý.

**Lưu ý:** TypeScript chỉ bảo vệ code được typecheck. Dữ liệu JSON cũ, cast bằng `as`, `any` và đoạn JS bên ngoài vẫn có thể dựng trạng thái sai. Bất biến cần được bảo vệ ở runtime decoder/constructor/transition và persistence boundary.

### 9.1. Không đồng nhất dữ liệu với hành vi

Dùng union không có nghĩa domain phải trở thành “túi dữ liệu” để mỗi caller tự viết `if (state === ...)`. Các **operation chuyển trạng thái** vẫn cần tập trung ở domain function hoặc entity có trách nhiệm rõ.

Một union đặc biệt hữu ích khi các trạng thái riêng biệt có **field bắt buộc khác nhau**; class với private state và factory/transition được kiểm soát cũng có thể phù hợp. Kỹ thuật nào tốt hơn phụ thuộc stack, vòng đời và hợp đồng.

### 9.2. Field không bắt buộc có thể che invalid state

Một kiểu quá rộng:

~~~typescript
type BadFulfillment = {
  kind: "DELIVERY" | "PICKUP";
  state: string;
  handoverId?: string;
  codeHash?: string;
  completedAtEpochMs?: number;
};
~~~

Kiểu này cho phép `{kind:"PICKUP", state:"DELIVERED", handoverId:"x"}` — một tổ hợp trái nghĩa. Nó trông dễ tái sử dụng nhưng không biểu diễn bất biến. Dùng các variant có field riêng hoặc validator runtime phù hợp.

## 10. Chuyển trạng thái riêng, có precondition rõ

Ví dụ domain operation cho giao tận nơi:

~~~typescript
function handOverToCarrier(
  current: DeliveryFlow,
  handoverId: string
): DeliveryFlow {
  if (current.state !== "PREPARING") {
    throw new Error("Delivery is not preparing");
  }

  if (handoverId.trim().length === 0) {
    throw new Error("Missing handover ID");
  }

  return {
    kind: "DELIVERY",
    orderId: current.orderId,
    state: "HANDED_TO_CARRIER",
    handoverId
  };
}

function markDelivered(
  current: DeliveryFlow,
  deliveredAtEpochMs: number
): DeliveryFlow {
  if (current.state !== "HANDED_TO_CARRIER") {
    throw new Error("Delivery was not handed to carrier");
  }

  if (!Number.isSafeInteger(deliveredAtEpochMs) ||
      deliveredAtEpochMs < 0) {
    throw new Error("Invalid delivery timestamp");
  }

  return {
    kind: "DELIVERY",
    orderId: current.orderId,
    state: "DELIVERED",
    handoverId: current.handoverId,
    deliveredAtEpochMs
  };
}
~~~

Đây là hàm thuần tạo state tiếp theo, **chưa gọi carrier API hoặc ghi database**. Nếu hệ thống thực cần đảm bảo timestamp sau lúc bàn giao, cần lưu/kiểm chứng `handedOverAtEpochMs` và bổ sung bất biến temporal đó. Không tự nhận code minh họa đã bảo đảm mọi logic thời gian.

### 10.1. Operation của nhận tại cửa hàng không dùng carrier

~~~typescript
function preparePickup(
  current: PickupFlow,
  codeHash: string
): PickupFlow {
  if (current.state !== "PREPARING") {
    throw new Error("Pickup is not preparing");
  }

  if (codeHash.trim().length === 0) {
    throw new Error("Missing pickup proof");
  }

  return {
    kind: "PICKUP",
    orderId: current.orderId,
    state: "READY_FOR_PICKUP",
    codeHash
  };
}

function markPickedUp(
  current: PickupFlow,
  pickedUpAtEpochMs: number
): PickupFlow {
  if (current.state !== "READY_FOR_PICKUP") {
    throw new Error("Pickup not ready");
  }

  if (!Number.isSafeInteger(pickedUpAtEpochMs) ||
      pickedUpAtEpochMs < 0) {
    throw new Error("Invalid pickup timestamp");
  }

  return {
    kind: "PICKUP",
    orderId: current.orderId,
    state: "PICKED_UP",
    codeHash: current.codeHash,
    pickedUpAtEpochMs
  };
}
~~~

`markPickedUp` giả định **đã có xác thực người nhận và bằng chứng nhận hợp lệ** tại application/security boundary. Nó không tự thực hiện việc kiểm tra mã hoặc danh tính. Production phải bảo vệ quyền gọi, replay và truy cập vào dữ liệu `codeHash`; việc giữ mã hash trong domain snapshot không có nghĩa được phép trả nó ra API công khai.

### 10.2. Cùng làm việc với đơn nhưng khác hợp đồng

`handOverToCarrier` và `preparePickup` có cấu trúc code khá giống: kiểm tra trạng thái, kiểm tra một chuỗi, trả state mới. Nhưng chúng không phải cùng một quy tắc. Không nên gộp thành `advanceFulfillment(kind, text, nextStatus)` nhận flag và trạng thái tùy ý để “DRY”, vì caller khi ấy lại có khả năng chuyển sang trạng thái không hợp lệ.

## 11. Kiểm chứng bất biến bằng bảng chuyển trạng thái

| Loại | Trạng thái đầu | Operation | Trạng thái sau | Hợp lệ? |
| --- | --- | --- | --- | --- |
| DELIVERY | PREPARING | `handOverToCarrier` | HANDED_TO_CARRIER | Có |
| DELIVERY | HANDED_TO_CARRIER | `markDelivered` | DELIVERED | Có |
| DELIVERY | PREPARING | `markDelivered` | DELIVERED | **Không** |
| DELIVERY | DELIVERED | `handOverToCarrier` | HANDED_TO_CARRIER | **Không** |
| PICKUP | PREPARING | `preparePickup` | READY_FOR_PICKUP | Có |
| PICKUP | READY_FOR_PICKUP | `markPickedUp` | PICKED_UP | Có |
| PICKUP | PREPARING | `markPickedUp` | PICKED_UP | **Không** |
| PICKUP | PICKED_UP | `preparePickup` | READY_FOR_PICKUP | **Không** |
| PICKUP | Bất kỳ | `handOverToCarrier` | Bất kỳ | **Không thuộc capability** |
| DELIVERY | Bất kỳ | `markPickedUp` | Bất kỳ | **Không thuộc capability** |

Đây là **oracle** quan trọng hơn test kiểu “sau khi gọi `complete` trả true”. Nó xác định chính xác transition nào được phép và transition nào phải bị từ chối.

### 11.1. Dừng ở thiết kế bất biến hay cần mô phỏng lỗi?

Một bảng chỉ mô tả happy path chưa đủ. Hãy bổ sung:

- Thiếu `handoverId` hoặc `codeHash`.
- Timestamp không phải số nguyên an toàn.
- State đang ở giai đoạn kết thúc.
- Hai command cùng cập nhật version cũ.
- Retry cùng idempotency key.
- Dữ liệu lịch sử thiếu field vốn không bắt buộc ở schema v1.
- Event phát trùng hoặc sai thứ tự.

### 11.2. Điều gì giữ chung?

Cả hai loại đều có `orderId` và có thể trả **thông tin tiến độ để UI**. Nhưng “đã bàn giao cho hãng” và “đã sẵn sàng cho khách tới” là hai trạng thái khác nhau, không nên ép mọi consumer tin rằng chúng cùng một nghĩa.

## 12. Chỉ chia sẻ phần thật sự chung: projection để đọc

Một interface nhỏ dành cho màn hình:

~~~typescript
type FulfillmentProgress =
  | Readonly<{
      kind: "DELIVERY";
      progress: "PREPARING" | "IN_TRANSIT" | "COMPLETED";
    }>
  | Readonly<{
      kind: "PICKUP";
      progress: "PREPARING" | "AWAITING_CUSTOMER" | "COMPLETED";
    }>;

function toProgress(flow: FulfillmentFlow): FulfillmentProgress {
  if (flow.kind === "DELIVERY") {
    switch (flow.state) {
      case "PREPARING":
        return { kind: "DELIVERY", progress: "PREPARING" };
      case "HANDED_TO_CARRIER":
        return { kind: "DELIVERY", progress: "IN_TRANSIT" };
      case "DELIVERED":
        return { kind: "DELIVERY", progress: "COMPLETED" };
    }
  }

  switch (flow.state) {
    case "PREPARING":
      return { kind: "PICKUP", progress: "PREPARING" };
    case "READY_FOR_PICKUP":
      return { kind: "PICKUP", progress: "AWAITING_CUSTOMER" };
    case "PICKED_UP":
      return { kind: "PICKUP", progress: "COMPLETED" };
  }
}
~~~

Projection dùng `kind` để giữ ngữ nghĩa khi cùng hiển thị trạng thái “hoàn tất”. Nó không tiết lộ `codeHash` hoặc mã bàn giao qua UI.

### 12.1. Một switch ở boundary không phải lỗi thiết kế

`toProgress` có `if/switch` để **chuyển các biến thể domain sang read model**. Đây có thể là một trách nhiệm hợp lệ. Mục tiêu của refactoring không phải “không còn switch”, mà là các caller không còn phải biết cách điều khiển trạng thái riêng của từng loại.

### 12.2. Tránh mapping làm mất thông tin cần thiết

Nếu UI thật cần hiển thị “Đang vận chuyển”, “Hàng đã sẵn sàng” và “Đã nhận”, dùng một flag `completed: boolean` là quá ít. Projection phải đủ thông tin cho consumer, không phải ít field nhất có thể.

### 12.3. Trạng thái hiển thị không được dùng để ra lệnh chuyển state

Một command không nên suy từ `progress: "COMPLETED"` rồi gọi lại domain transition. Dữ liệu trình bày thường **làm mất chi tiết cần cho ghi**, nhất là khi có version và concurrency. Hãy dùng domain state được tải/khóa đúng tại ranh giới ghi.

## 13. Tách capability ở application boundary

Một consumer đọc tiến độ không cần quyền bàn giao hàng:

~~~typescript
interface FulfillmentStatusReader {
  statusFor(orderId: string): Promise<FulfillmentProgress>;
}
~~~

Hai command khác trách nhiệm:

~~~typescript
type CarrierHandoverCommand = Readonly<{
  orderId: string;
  handoverId: string;
  idempotencyKey: string;
}>;

type PickupCollectionCommand = Readonly<{
  orderId: string;
  pickupProof: string;
  idempotencyKey: string;
}>;

interface CarrierHandoverPort {
  handOver(command: CarrierHandoverCommand): Promise<void>;
}

interface PickupCollectionPort {
  collect(command: PickupCollectionCommand): Promise<void>;
}
~~~

Ở đây:

- UI tra cứu chỉ có `FulfillmentStatusReader`.
- Worker giao hàng cần `CarrierHandoverPort`.
- Điểm nhận tại cửa hàng cần `PickupCollectionPort`.
- Không có một interface `AllFulfillmentActions` buộc mọi adapter implement mọi method.
- Các command mang idempotency key vì là thao tác có side effect, nhưng **bản thân trường này chưa thực thi chống trùng**.

### 13.1. Interface Segregation Principle (ISP)

ISP giúp tránh việc một client phải phụ thuộc vào method nó không dùng. Nhưng tách ra port quá nhỏ chỉ để “mỗi method có interface riêng” cũng có thể gây boilerplate. Chỉ tách khi **trách nhiệm, năng lực, quyền hoặc vòng đời thực sự khác**.

### 13.2. Dependency inversion không đồng nghĩa tạo base class

Một use case có thể nhận `CarrierHandoverPort` qua constructor. Nó không cần biết `CourierDelivery extends LegacyFulfillment` hay thứ tự kế thừa nội bộ. Interface mô tả **khả năng cần dùng**, không mô tả genealogical “is-a”.

### 13.3. Không chuyển một interface rộng thành service locator

Một `AppContext.fulfillmentService.dispatch(orderId)` và `AppContext.fulfillmentService.collect(orderId)` được dùng khắp nơi vẫn cấp năng lực rộng. Thiết kế tốt yêu cầu **đúng caller có đúng port** và boundary có kiểm soát quyền, không chỉ chuyển tên method.

## 14. Sơ đồ kiến trúc sau thay đổi

~~~mermaid
flowchart TD
    U["UI / Order history"] --> R["FulfillmentStatusReader"]
    R --> P["Progress projection"]
    P --> D["DeliveryFlow"]
    P --> S["PickupFlow"]
    CW["Carrier worker"] --> HC["CarrierHandoverPort"]
    HC --> D
    PW["Store pickup terminal"] --> PC["PickupCollectionPort"]
    PC --> S
    D --> DB["Persistence + transaction boundary"]
    S --> DB
    DB --> EV["Versioned event / outbox"]
~~~

Sơ đồ thể hiện **những năng lực riêng** chứ không khẳng định flow thuần tự ghi database. Để thực thi command thật, adapter/workflow phải tải state, kiểm soát quyền và version, áp transition domain, commit rồi xử lý event/outbox theo hợp đồng.

## 15. LSP sau khi thay hierarchy: kiểm chứng điều gì?

**Liskov Substitution Principle** nói ngắn gọn: một đối tượng của subtype phải dùng được tại nơi caller chỉ biết supertype mà không phá những bảo đảm của supertype.

Khi thay `extends` bằng union/port, cần đánh giá hai khía cạnh:

1. **Hợp đồng cũ** nào cần giữ cho caller được hỗ trợ?
2. **Hợp đồng mới** có còn cho phép caller giả định năng lực không tồn tại?

### 15.1. Không tăng precondition khi thay subtype

Nếu `CarrierHandoverPort.handOver` hứa nhận command hợp lệ cho đơn giao tận nơi đang `PREPARING`, một implementation đặc biệt không được tự yêu cầu thêm thông tin bí mật mà caller không thể cung cấp theo contract chung mà không công bố capability đó.

Các giới hạn thật như vùng, hãng, cutoff time cần được mô hình hóa qua input, policy hoặc lỗi “unsupported” đúng nghĩa; không để mỗi subtype có một tập điều kiện ngầm khác nhau khiến caller phải biết class cụ thể.

### 15.2. Không làm yếu postcondition

Nếu port hứa “sau thành công, yêu cầu bàn giao đã được ghi bền vững”, một implementation chỉ cập nhật field trong RAM rồi trả `void` là không tương đương.

### 15.3. Invariant của subtype có thể mạnh hơn nhưng không phá caller

Courier có thể cần `handoverId` và thời điểm bàn giao; pickup có thể cần xác thực mã nhận. Những bất biến riêng không nên bị ép vào phần **chung** nếu làm caller phải đối phó subtype bất ngờ.

### 15.4. Khả năng không hỗ trợ và contract

Một port có thể công khai `UnsupportedCapability` là kết quả hợp lệ, nhưng nếu mọi caller thực tế chỉ cần một nhóm capability, port chuyên biệt thường giúp kiểm chứng dễ hơn. **“Không hỗ trợ” không phải lúc nào là lỗi LSP, nhưng có thể là bằng chứng abstraction quá rộng.**

## 16. Test domain transition sau refactoring

### 16.1. Giao tận nơi không được giao trước bàn giao

~~~typescript
describe("DeliveryFlow transitions", () => {
  const preparing: DeliveryFlow = {
    kind: "DELIVERY",
    orderId: "order-D1",
    state: "PREPARING"
  };

  it("cannot mark delivery completed before handover", () => {
    expect(() => markDelivered(preparing, 1_000))
      .toThrow("Delivery was not handed to carrier");
  });

  it("requires a nonempty handover ID", () => {
    expect(() => handOverToCarrier(preparing, " "))
      .toThrow("Missing handover ID");
  });

  it("preserves identity and handover proof", () => {
    const handed = handOverToCarrier(preparing, "handover-1");
    const delivered = markDelivered(handed, 2_000);

    expect(delivered).toEqual({
      kind: "DELIVERY",
      orderId: "order-D1",
      state: "DELIVERED",
      handoverId: "handover-1",
      deliveredAtEpochMs: 2_000
    });
  });

  it("does not allow a second handover transition", () => {
    const handed = handOverToCarrier(preparing, "handover-1");

    expect(() => handOverToCarrier(handed, "handover-2"))
      .toThrow("Delivery is not preparing");
  });
});
~~~

Test bảo vệ **điều kiện chuyển trạng thái** và danh tính đơn. Nó chưa chứng minh mã bàn giao đã được carrier xác thực hay bản ghi được commit duy nhất giữa nhiều worker.

### 16.2. Nhận tại cửa hàng không dùng trạng thái của hãng

~~~typescript
describe("PickupFlow transitions", () => {
  const preparing: PickupFlow = {
    kind: "PICKUP",
    orderId: "order-P1",
    state: "PREPARING"
  };

  it("cannot collect before pickup is ready", () => {
    expect(() => markPickedUp(preparing, 1_000))
      .toThrow("Pickup not ready");
  });

  it("requires proof from pickup preparation", () => {
    expect(() => preparePickup(preparing, ""))
      .toThrow("Missing pickup proof");
  });

  it("moves through pickup-only states", () => {
    const ready = preparePickup(preparing, "hash-example");
    const collected = markPickedUp(ready, 2_000);

    expect(collected).toEqual({
      kind: "PICKUP",
      orderId: "order-P1",
      state: "PICKED_UP",
      codeHash: "hash-example",
      pickedUpAtEpochMs: 2_000
    });
  });

  it("cannot prepare an already collected pickup", () => {
    const collected = markPickedUp(
      preparePickup(preparing, "hash-example"),
      2_000
    );

    expect(() => preparePickup(collected, "new-hash"))
      .toThrow("Pickup is not preparing");
  });
});
~~~

Test `codeHash` dùng chuỗi giả định. **Đừng đưa mã nhận thật hoặc hash nhạy cảm vào snapshot hiển thị**, và đừng coi kiểm tra chuỗi không rỗng là kiểm chứng danh tính khách.

## 17. Kiểm chứng không thay input, không sinh state bất hợp lệ

Ở ví dụ dùng immutable union, các transition trả object mới. Test có thể bảo vệ không mutate input:

~~~typescript
it("does not mutate the previous delivery snapshot", () => {
  const previous: DeliveryFlow = Object.freeze({
    kind: "DELIVERY",
    orderId: "order-D2",
    state: "PREPARING"
  });

  const next = handOverToCarrier(previous, "handover-2");

  expect(previous.state).toBe("PREPARING");
  expect(next.state).toBe("HANDED_TO_CARRIER");
  expect(next).not.toBe(previous);
});
~~~

Điều đó có ích nếu cùng snapshot được dùng cho log hoặc kiểm toán. Nhưng **`Readonly` của TypeScript và `Object.freeze` nông** không tự bảo vệ toàn bộ object graph; nếu state chứa array/object con mutable, phải xem defensive copying hoặc cấu trúc immutable sâu.

### 17.1. Không thể chỉ tin vào compiler

~~~typescript
const invalidFromNetwork = JSON.parse(
  '{"kind":"PICKUP","orderId":"x","state":"DELIVERED"}'
) as FulfillmentFlow;
~~~

Cast `as FulfillmentFlow` không biến JSON sai thành state hợp lệ. Trước khi xử lý dữ liệu từ API, database, queue hoặc plugin, cần decoder/validator runtime có nhánh đầy đủ.

### 17.2. Tập trạng thái không hợp lệ cần là trường hợp test

Kiểm tra không chỉ state hợp lệ; còn phải test input như:

- `PICKUP + HANDED_TO_CARRIER`.
- `DELIVERY + PICKED_UP`.
- `DELIVERY + DELIVERED` nhưng thiếu `handoverId`.
- `PICKUP + READY_FOR_PICKUP` nhưng thiếu `codeHash`.
- Timestamp là `NaN`, số âm hoặc chuỗi.
- `kind` mới chưa được hỗ trợ.
- Record có version cũ nhưng state mới.

Khi một trường hợp không thể biểu diễn bằng type, **runtime input** vẫn có thể đưa nó vào; test decoder hoặc mapper phải chứng minh bị từ chối hay được chuyển đổi chính xác theo version.

## 18. Exhaustiveness: thêm loại mới phải được nhìn thấy

Một helper:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unexpected fulfillment variant");
}
~~~

Có thể dùng với union khép kín:

~~~typescript
function kindLabel(flow: FulfillmentFlow): string {
  switch (flow.kind) {
    case "DELIVERY":
      return "Giao tận nơi";
    case "PICKUP":
      return "Nhận tại cửa hàng";
    default:
      return assertNever(flow);
  }
}
~~~

Nếu sau này thêm `LockerFlow` vào `FulfillmentFlow`, TypeScript có thể phát hiện các switch khép kín còn thiếu nhánh. Tuy vậy:

- `assertNever` chỉ có lợi trong code được typecheck.
- Dữ liệu runtime vẫn phải validate.
- Không nên dùng `default: return "DELIVERY"` khiến loại không biết bị xử lý như giao tận nơi.
- Với API có thể nhận loại mới từ bên ngoài, cần hợp đồng về **unknown/forward compatibility**, thay vì tin union tĩnh đã mô tả mọi tương lai.

### 18.1. Thêm loại mới không nhất thiết thêm method vào mọi port

Nếu xuất hiện `LOCKER`, hệ thống cần mapping tiến độ, command đặt vào tủ và nhận từ tủ. Điều này có thể tạo port mới mà **không** buộc `CarrierHandoverPort` hoặc `PickupCollectionPort` nhận thêm method vô nghĩa.

## 19. Contract tests cho nhiều implementation của cùng một capability

Không phải mọi thứ cần subclass. Nhưng nếu có **hai hãng vận chuyển** cùng thực hiện `CarrierHandoverPort`, ta vẫn cần contract test chung.

Giả sử port cam kết:

- Khi command hợp lệ và chưa được áp dụng, ghi một yêu cầu bàn giao.
- Với cùng `idempotencyKey`, retry không tạo hai yêu cầu.
- Khi actor không có quyền, không ghi.
- Khi trạng thái không phải `PREPARING`, không ghi thêm.
- Sau thành công, trạng thái bền vững phản ánh một lần bàn giao đúng.

Một test factory có thể áp cho mọi adapter:

~~~typescript
interface HandoverFixture {
  handover: CarrierHandoverPort;
  countAcceptedCommands(): Promise<number>;
  statusFor(orderId: string): Promise<string>;
  seedPreparing(orderId: string): Promise<void>;
}

function carrierHandoverContract(
  title: string,
  createFixture: () => Promise<HandoverFixture>
): void {
  describe(title, () => {
    it("accepts one handover under retry", async () => {
      const fixture = await createFixture();
      await fixture.seedPreparing("o-100");

      const command: CarrierHandoverCommand = {
        orderId: "o-100",
        handoverId: "h-100",
        idempotencyKey: "req-100"
      };

      await fixture.handover.handOver(command);
      await fixture.handover.handOver(command);

      expect(await fixture.countAcceptedCommands()).toBe(1);
      expect(await fixture.statusFor("o-100"))
        .toBe("HANDED_TO_CARRIER");
    });
  });
}
~~~

Đây là **khung contract test** phụ thuộc vào fixture của từng adapter; bài không giả định các phương thức fixture đã được triển khai. Hợp đồng cụ thể phải xác định retry cùng key nhưng payload khác sẽ bị từ chối hay có cách xử lý nào khác.

### 19.1. Contract tests phải bao gồm side effect

Một implementation có thể trả đúng `status` nhưng phát hai event hoặc gọi carrier hai lần. Cần kiểm tra **tác động bên ngoài** theo nghĩa vụ của port, không chỉ kết quả trong bộ nhớ.

### 19.2. Cùng capability, khác kết quả chi tiết được phép

Hai carrier có thể trả mã bàn giao khác nhau. Contract không đòi mã giống, mà đòi **tính hợp lệ, tính duy nhất theo quy tắc và những trạng thái caller được phép tin**.

### 19.3. Không dùng một contract test chung cho các capability khác nhau

`CarrierHandoverPort` và `PickupCollectionPort` không cùng hậu điều kiện; ép một bộ test `complete()` mơ hồ cho cả hai có thể che sai biệt. Các port chỉ nên chia sẻ test cho **bất biến thật sự chung**, ví dụ bảo toàn `orderId` hoặc không được double-commit.

## 20. Concurrency: object đúng không có nghĩa database đúng

Giả sử hai worker cùng đọc snapshot:

~~~text
T0: Worker A đọc DELIVERY PREPARING, version=7
T1: Worker B đọc DELIVERY PREPARING, version=7
T2: A handOverToCarrier(...) → HANDED_TO_CARRIER
T3: B handOverToCarrier(...) → HANDED_TO_CARRIER
T4: A lưu thành công
T5: B cũng lưu đè nếu repository không kiểm soát version
~~~

Hàm domain của A và B đều đi qua chuyển trạng thái hợp lệ **trên bản sao riêng**. Nhưng hệ thống có thể ghi hai lần bàn giao hoặc mất bản cập nhật của nhau.

### 20.1. Optimistic concurrency hoặc transactional lock

Một hướng có thể dùng version:

~~~typescript
interface VersionedFlowSnapshot {
  flow: FulfillmentFlow;
  version: number;
}

interface FulfillmentRepository {
  load(orderId: string):
    Promise<VersionedFlowSnapshot | null>;

  saveIfVersion(
    orderId: string,
    expectedVersion: number,
    next: FulfillmentFlow
  ): Promise<boolean>;
}
~~~

`saveIfVersion` chỉ thành công khi bản ghi vẫn có version mong đợi và giao dịch cập nhật nguyên tử đúng. Nếu repository chỉ đọc version rồi ghi sau không có compare-and-swap thực, interface đẹp không bảo đảm concurrency.

### 20.2. Idempotency không chỉ là một field trong command

Một `idempotencyKey` chỉ có giá trị nếu adapter/persistence lưu, kiểm tra và xử lý retry theo hợp đồng. Khi request timeout sau commit, caller có thể gọi lại; repository hoặc gateway phải biết đây là cùng intent.

Nếu hai request dùng **cùng key nhưng payload khác**, một thiết kế an toàn thường từ chối conflict. Không áp dụng một chính sách chung cho mọi hệ thống khi chưa xác định hợp đồng thật.

### 20.3. Event sau commit

Nếu transition lưu DB nhưng event `FulfillmentHandedOver` được gửi trước commit, consumer có thể thấy một sự kiện về trạng thái chưa tồn tại. Có thể cân nhắc **transactional outbox**, inbox/idempotency hoặc workflow bền vững, tùy hạ tầng.

**Thay hệ thống phân cấp không tự bảo đảm transaction, idempotency hay event ordering.** Nhưng refactoring có thể vô tình thay thứ tự side effect, nên phải đưa chúng vào bảng kiểm chứng.

## 21. Test integration theo race và lỗi

| Tình huống | Điều phải được chứng minh | Phạm vi |
| --- | --- | --- |
| Hai worker bàn giao cùng đơn | Một transition bền vững, không ghi đè sai | DB concurrency |
| Retry cùng key | Không tạo thêm side effect | Command/idempotency |
| Timeout sau carrier accept | Có cách reconciliation/retry phù hợp | Carrier integration |
| DB commit thất bại | Không phát event khẳng định đã bàn giao | DB/outbox |
| Event được giao hai lần | Consumer không áp transition hai lần | Inbox/event handler |
| Pickup được yêu cầu bởi actor không có quyền | Từ chối, không tiết lộ mã nhận | Auth/security |
| Courier chưa bàn giao mà đánh dấu DELIVERED | Từ chối ở persistence/workflow | Domain + integration |
| Nhận tại cửa hàng với mã hết hạn | Không chuyển PICKED_UP | Security/business policy |
| Data v1 thiếu chứng từ | Không bịa dữ liệu để vào state mới | Migration |
| Đổi hierarchy nhưng API v1 vẫn dùng | Consumer cũ nhận schema được hỗ trợ | Contract/version |

Không phải mọi bài tập nhỏ đều cần dựng đủ hạ tầng phân tán. Nhưng nếu sản phẩm thật có các rủi ro này, **unit test class hierarchy không thể thay integration test**.

## 22. Đổi hierarchy ảnh hưởng tới serialization và dữ liệu lịch sử

Lớp cha cũ có thể được lưu theo dạng:

~~~json
{
  "schemaVersion": 1,
  "orderId": "order-legacy",
  "type": "PICKUP",
  "status": "DELIVERED"
}
~~~

Trong model mới, `PICKUP + DELIVERED` **không còn là tổ hợp hợp lệ**. Ta không được tự động đổi mọi record cũ thành `PICKED_UP` nếu không biết rằng `DELIVERED` trước đây thật sự nghĩa là khách đã đến nhận. Trong ví dụ trước, subclass cũ dùng như vậy; nhưng dữ liệu thực có thể được tạo qua setter khác hoặc lỗi lịch sử.

### 22.1. Cần phân biệt ba thứ

- **Schema version:** dữ liệu được ghi ở định dạng nào?
- **Business state version:** tên/ý nghĩa trạng thái ở thời điểm ghi là gì?
- **Workflow/event version:** event nào đã xảy ra và consumer đã xử lý theo hợp đồng nào?

Một lớp kế thừa thay đổi có thể làm cả ba khác nhau. Đây là lý do không được chỉ chạy search/replace trong database.

### 22.2. Bảng migration có điều kiện

| Record v1 | Thông tin bổ sung cần kiểm chứng | Hướng xử lý có thể đúng |
| --- | --- | --- |
| DELIVERY + PREPARING | Order ID hợp lệ | DELIVERY + PREPARING |
| DELIVERY + DISPATCHED | Có chứng từ bàn giao? | Map sang HANDED_TO_CARRIER nếu đủ |
| DELIVERY + DELIVERED | Có handover + thời điểm hoàn tất? | Map sang DELIVERED khi có đủ bằng chứng |
| PICKUP + PREPARING | Có quy trình pickup? | PICKUP + PREPARING |
| PICKUP + DELIVERED | Có bằng chứng đã nhận tại cửa hàng? | Map sang PICKED_UP nếu xác minh |
| PICKUP + DISPATCHED | Có phải lỗi hoặc trạng thái lịch sử khác? | **Không đoán**; cách ly/điều tra |
| Thiếu type/không rõ version | Metadata và business event? | Đánh dấu chưa chuyển, xử lý riêng |

Nếu record cũ không có `handoverId`, model mới không nên tự tạo `"unknown"` rồi coi như giao hàng hợp lệ. Có thể phải dùng **legacy representation**, dữ liệu migration phụ trợ hoặc trạng thái `NEEDS_REVIEW` với chính sách rõ.

### 22.3. Decoder runtime phải xử lý input không tin cậy

~~~typescript
function decodeKind(raw: unknown): "DELIVERY" | "PICKUP" {
  if (
    typeof raw !== "object" ||
    raw === null ||
    !("kind" in raw)
  ) {
    throw new Error("Missing fulfillment kind");
  }

  if (raw.kind === "DELIVERY") return "DELIVERY";
  if (raw.kind === "PICKUP") return "PICKUP";

  throw new Error("Unknown fulfillment kind");
}
~~~

Đây là **một phần nhỏ** của decoder, chưa đủ tạo một `FulfillmentFlow` hợp lệ. Decoder đầy đủ cần validate `orderId`, state cụ thể, field bắt buộc, timestamp, version và giới hạn. Khi thêm loại `LOCKER` hoặc schema v2, không nên dùng `as FulfillmentFlow` để đi vòng xác minh.

### 22.4. TypeScript class và JSON không tự bảo toàn prototype

~~~typescript
const raw = JSON.parse(serializedText);
// raw không tự trở thành instance class CourierDelivery,
// dù JSON có trường type = "DELIVERY".
~~~

Nếu hệ thống cũ dựa vào `instanceof`, prototype method, constructor side effect hoặc decorator, việc serialize/deserialize phải có factory/mapper rõ. Không dùng cách gán prototype tùy tiện cho dữ liệu chưa validate, vì nó có thể bỏ qua constructor invariant.

## 23. Hợp đồng public API và event khi thay hệ thống phân cấp

Có thể UI cũ nhận:

~~~json
{
  "type": "PICKUP",
  "status": "DELIVERED"
}
~~~

API mới muốn trả:

~~~json
{
  "kind": "PICKUP",
  "progress": "COMPLETED"
}
~~~

Đổi tên field hay giá trị enum là **breaking change** nếu client đang dựa vào schema cũ. Cần lựa chọn:

- Giữ **DTO v1** qua mapper với ngữ nghĩa cũ khi còn hỗ trợ.
- Tạo **DTO v2** rõ nghĩa.
- Có migration/deprecation plan, kiểm kê mobile app/client bên ngoài và thời gian hỗ trợ.
- Test contract theo version, kể cả status lỗi và giá trị không biết.
- Không gửi event v2 cho consumer chỉ hiểu event v1 nếu chưa có khả năng tương thích.

### 23.1. Đừng bẻ cong domain mới chỉ để giữ API cũ

Có thể để domain dùng `PICKED_UP` chính xác và adapter API v1 map sang `DELIVERED` **theo hợp đồng v1 đã cam kết**, nếu điều này không làm mất thông tin ngoài ý muốn. Domain không cần tiếp tục dùng tên gây hiểu nhầm.

### 23.2. Consumer-driven contract test

Nếu hệ thống là dịch vụ nội bộ có nhiều consumer, consumer-driven contract tests giúp biết các trường, event và lỗi nào thực sự được dùng. Nhưng nó không chứng minh mọi app đã triển khai hoặc mọi plugin được truy cập qua reflection; cần kiểm kê/version và quan sát runtime phù hợp.

## 24. Dùng “Replace Inheritance with Delegation” khi nào?

Một hướng khác union là chuyển phần biến thể thành collaborator/delegate có contract hẹp.

Ví dụ một đơn hàng cần **đọc tiến độ fulfillment**:

~~~typescript
interface FulfillmentProgressProvider {
  progressFor(orderId: string):
    Promise<FulfillmentProgress>;
}

class OrderStatusService {
  constructor(
    private readonly fulfillment: FulfillmentProgressProvider
  ) {}

  async statusFor(orderId: string): Promise<FulfillmentProgress> {
    return this.fulfillment.progressFor(orderId);
  }
}
~~~

Bây giờ `OrderStatusService` **sở hữu một dependency** thay vì phải kế thừa từ `LegacyFulfillment` hoặc biết tất cả trạng thái chi tiết. Provider khác nhau có thể được lắp ráp ở composition root.

### 24.1. Delegation có lợi khi biến thể là một khả năng độc lập

Nếu một class đang kế thừa `BaseOrder` chỉ để dùng `sendNotification`, nhưng notification thuộc một adapter riêng, **composition** cho phép Order dùng một collaborator khi cần mà không biến thành subtype của NotificationSender.

### 24.2. Delegation cũng có thể tạo Middle Man

Nếu mọi method chỉ chuyển tiếp một cách vô nghĩa và không có contract riêng, refactoring có thể thêm một tầng khó hiểu. Giữ delegate khi nó:

- Bảo vệ ranh giới hoặc năng lực có nghĩa.
- Cho phép thay implementation độc lập.
- Giảm quyền truy cập của caller.
- Giữ interface ổn định khi implementation thay.

**Đừng thay mọi `extends` bằng một `delegate` chỉ vì composition đang được ưa chuộng.**

## 25. Khi nào nên Collapse Hierarchy?

Nếu hierarchy như sau:

~~~typescript
class GeneralReceipt {
  constructor(readonly id: string) {}
}

class OnlineReceipt extends GeneralReceipt {
  // Không thêm bất biến hoặc hành vi có nghĩa.
}
~~~

và trong hệ thống thật, subclass không có lý do tồn tại (không có consumer phân biệt, không có policy riêng, không có contract công khai), **Collapse Hierarchy** có thể giảm tầng không cần thiết.

Nhưng trong ví dụ `CourierDelivery` và `StorePickup`, chúng có **state machine và năng lực thực sự khác nhau**, nên không được collapse thành một class với hàng loạt `if (kind === ...)` tùy tiện chỉ để “ít class hơn”.

### 25.1. Khi nào Extract Superclass hợp lý?

Nếu nhiều class có cùng **hành vi và bất biến thật sự chung**, một superclass có thể hữu ích. Nhưng không nên trích một lớp cha chỉ vì hai subclass đều có `orderId` và `status`; chia sẻ vài field có thể bằng value object hoặc interface hẹp mà không tạo quan hệ substitutability sai.

### 25.2. Template Method có thể tạo phụ thuộc vào override

Một base class gọi `this.validate()`, `this.execute()` rồi `this.complete()` có thể giả định thứ tự và các hook có nghĩa với mọi subtype. Khi một subtype override `execute` để gọi external API khác hoặc thay hậu điều kiện, những invariant base không còn chắc.

Nếu dùng Template Method, cần test **toàn bộ thuật toán ở mỗi implementation**, không chỉ từng hook riêng. Cũng cần tránh gọi method overridable từ constructor khi object con chưa được khởi tạo đầy đủ.

## 26. Rủi ro khi di chuyển method và field giữa các lớp

Khi refactor hierarchy, ngoài hành vi nghiệp vụ cần xem:

| Thay đổi kỹ thuật | Rủi ro |
| --- | --- |
| Di chuyển `protected status` vào subclass | Một đường cập nhật bị bỏ sót hoặc mất validation chung |
| Chuyển method từ base vào child | Caller dùng base type không còn biên dịch |
| Đổi default parameter | Hành vi caller không truyền arg có thể đổi |
| Đổi thứ tự constructor | Một field chưa khởi tạo khi override được gọi |
| Đổi `this` binding hoặc callback | Method mất context trong event handler |
| Đổi access modifier | Adapter/serializer/ORM có thể không truy cập được |
| Thay inheritance bằng composition | DI registration hoặc lifecycle có thể đổi |
| Đổi class thành discriminated union | Runtime `instanceof`, serialization và reflection không còn phù hợp |
| Chuyển method từ instance thành static | Mock, dependency injection và override semantics đổi |
| Đổi error type/message/code | Client có thể dựa vào lỗi cũ |
| Tạo shared helper cho nhiều subtype | Có thể gộp nhầm policy khác version |
| Đổi từ sync sang async | Caller và transaction timing có thể thay |

Một refactoring bảo toàn hành vi phải có **danh sách contract và consumer cần giữ**, không chỉ một loạt thay đổi tên class.

## 27. Kiểm chứng dynamic dispatch và thứ tự gọi

Trong OO, gọi method qua base reference có thể dispatch tới override của subtype ở runtime. Khi di chuyển method, có thể mất một bước được override âm thầm.

Ví dụ minh họa:

~~~typescript
class BaseWorkflow {
  async run(): Promise<string> {
    await this.beforeCommit();
    return "committed";
  }

  protected async beforeCommit(): Promise<void> {
    // Hook mặc định.
  }
}

class AuditedWorkflow extends BaseWorkflow {
  protected override async beforeCommit(): Promise<void> {
    await Promise.resolve(); // Minh họa audit hook.
  }
}
~~~

Nếu refactor `run()` thành hàm độc lập mà quên gọi `beforeCommit()`, subtype có thể mất hành vi dù test của base vẫn xanh. Mặt khác, một hook có side effect ẩn cũng là tín hiệu thiết kế đáng xem.

### 27.1. Câu hỏi cần hỏi cho từng override

- Override có thêm validation không?
- Có ghi side effect không?
- Có gọi `super.method()` hay bỏ qua?
- Có thay thứ tự transaction không?
- Có được gọi từ constructor không?
- Có caller dùng method qua base type và kỳ vọng dynamic dispatch không?
- Có test cho **từng subtype** và đường lỗi không?

Nếu override chỉ khác nhau ở một policy thuần, Strategy/delegation có thể rõ hơn. Nếu override đang bảo vệ invariant riêng, cần bảo toàn invariant đó khi chuyển hành vi sang nơi khác.

## 28. Thiết kế test theo ba tầng

### Tầng 1 — Domain invariant/transition tests

Nhanh, cô lập, kiểm chứng state machine trong bộ nhớ:

- PREPARING → HANDED_TO_CARRIER → DELIVERED.
- PREPARING → READY_FOR_PICKUP → PICKED_UP.
- Bước sai thứ tự bị từ chối.
- Danh tính, chứng từ và timestamp được giữ.
- Input không bị mutate trái hợp đồng.

### Tầng 2 — Contract tests cho port/adapter

Chạy với từng implementation:

- Capability được hỗ trợ đúng.
- Không phát side effect trái contract.
- Error classification phù hợp.
- Idempotency/retry đúng.
- Cùng một lời hứa có thể được caller tin mà không cần `instanceof`.

### Tầng 3 — Integration/end-to-end/compatibility

Xác minh với repository, carrier, queue, API và dữ liệu thực hoặc fixture được hỗ trợ:

- Race và compare-and-swap.
- Transaction/outbox.
- Event version, retry và replay.
- Dữ liệu cũ được chuyển hoặc cách ly.
- API v1/v2 và consumer.
- Authorization/tenant scoping.
- Không mất/nhân đôi hành động nghiệp vụ sau rollout.

Một bài test `expect(instance).toBeInstanceOf(...)` **không chứng minh** hệ thống phân cấp đúng về ngữ nghĩa.

## 29. Một ma trận test trước/sau rõ ràng

| Nhóm | Trước thay đổi | Sau thay đổi cần chứng minh |
| --- | --- | --- |
| Delivery hợp lệ | Dispatch rồi complete | Handover rồi deliver với chứng từ đúng |
| Pickup hợp lệ | Complete dùng `DELIVERED` chung | Ready rồi picked up với nghĩa chính xác |
| Pickup dispatch | Ném unsupported | **Capability không được cung cấp** cho caller pickup |
| Delivery complete sớm | Base/subclass xử lý tùy ý | Chuyển trạng thái bị từ chối |
| Lỗi thiếu handover ID | Có thể bỏ qua | Không tạo state handed |
| Retry command | Có thể lặp side effect | Idempotency theo contract |
| Cạnh tranh hai worker | Có thể ghi đè | Version/lock kiểm chứng |
| UI status | Có thể dùng `DELIVERED` cho cả hai | Hiển thị projection riêng, giữ API cũ khi cần |
| Event và log | Dựa class/status cũ | Versioned mapping, không phát sự kiện sai |
| Archive v1 | Có thể thiếu chứng từ | Decode/migrate theo bằng chứng, không bịa |
| Test subclass | Test happy path đơn lẻ | Domain + contract + integration + compatibility |

**Không phải mọi hàng phải giữ output y hệt byte-for-byte**. Nếu mã cũ dùng `DELIVERED` sai nghĩa cho pickup, thay output nội bộ là thay đổi có chủ đích; nhưng API/event đã phát hành có thể cần adapter để giữ hợp đồng ngoài. Ghi rõ **hành vi nào được giữ, hành vi nào đang sửa và vì sao**.

## 30. Dùng property-based và model-based tests khi state machine lớn

Khi có nhiều trạng thái và nhiều operation, viết thủ công tất cả đường đi dễ bỏ sót. Có thể dùng **model-based testing**:

1. Định nghĩa model trạng thái và tập transition hợp lệ.
2. Sinh chuỗi operation, gồm cả operation sai thứ tự.
3. So sánh trạng thái implementation với model.
4. Kiểm tra bất biến sau mỗi bước được commit.
5. Lặp ở nhiều seed và lưu seed khi phát hiện lỗi.

Ví dụ bất biến có thể kiểm tra:

~~~typescript
function assertFlowInvariant(flow: FulfillmentFlow): void {
  if (flow.kind === "DELIVERY") {
    if (flow.state === "HANDED_TO_CARRIER" ||
        flow.state === "DELIVERED") {
      if (!flow.handoverId.trim()) {
        throw new Error("Missing handover proof");
      }
    }
    return;
  }

  if (flow.state === "READY_FOR_PICKUP" ||
      flow.state === "PICKED_UP") {
    if (!flow.codeHash.trim()) {
      throw new Error("Missing pickup proof");
    }
  }
}
~~~

Đây là **một invariant checker minh họa**. Với input runtime từ `unknown`, cần validator trước khi truy cập field; hàm này giả định flow đã được decode đúng type. Checker đầy đủ phải xét timestamp, version, dữ liệu trùng, trạng thái hủy và các bất biến chuyên ngành khác.

### 30.1. Mutation testing giúp biết test có bắt lỗi không

Giả sử ai đó xóa guard `current.state !== "PREPARING"`. Một bộ test tốt sẽ thất bại. Nếu tất cả test vẫn xanh, coverage theo dòng có thể đang cao nhưng **khả năng phát hiện vi phạm hợp đồng** còn yếu.

### 30.2. Không cần dùng framework phức tạp khi state machine nhỏ

Với hai loại và ba trạng thái mỗi loại, một ma trận test minh bạch có thể đủ. Hãy chọn property/model-based tests khi rủi ro tổ hợp, tính ngẫu nhiên hoặc số transition làm test ví dụ không bao phủ tốt.

## 31. Đo lợi ích refactoring, không chỉ đếm class

| Tín hiệu | Điều có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Số subclass có method ném unsupported | Base abstraction có capability không phổ quát | Có thể là hợp đồng lỗi được công bố hợp lệ |
| Số override vô hiệu hóa hành vi base | Base chứa trách nhiệm không chung | Cần đọc từng override và contract |
| Số field optional chỉ dùng ở một subtype | State model có nhiều tổ hợp sai | Một số optional thật sự thuộc nghiệp vụ |
| Số `instanceof` ở caller | Caller có thể không tin contract chung | Boundary adapter có thể cần phân biệt type |
| Change coupling base/subclasses | Sửa base gây nhiều lỗi ở child | Một contract chung thay thật sự có thể buộc cập nhật |
| Số test chỉ kiểm tra kiểu | Thiếu assertion hành vi | Test type vẫn hữu ích ở boundary |
| Lỗi “unsupported operation” runtime | Interface bị dùng sai năng lực | Cần kiểm tra caller và precondition |
| Lỗi chuyển trạng thái sai | Invariant chưa được bảo vệ | Có thể do persistence/race, không chỉ inheritance |
| Lỗi deserialize kiểu cũ | Model/serializer thay mà thiếu migration | Có thể cần adapter versioned |
| Phạm vi PR sửa khi thêm loại mới | Design có dễ mở rộng không? | Thêm use case mới thật có thể đòi nhiều nơi |
| Độ phủ contract tests theo subtype | Khả năng thay thế được kiểm chứng | Coverage không thay chất lượng case |

Không có ngưỡng kiểu “ba subclass là xấu”. Một hierarchy có 20 subtype nhưng **hợp đồng chung chính xác, test đầy đủ và các biến thể có lý do tồn tại** vẫn có thể hợp lý. Một hierarchy hai lớp nhưng một child phải giả lập hành vi của parent đã đáng điều tra.

## 32. Quy trình refactoring an toàn

### Bước 1 — Chọn một lỗi hoặc yêu cầu thay đổi cụ thể

Ví dụ ticket:

> “Quy trình nhận tại cửa hàng không được có bước dispatch sang hãng vận chuyển. Không được đánh dấu hoàn tất nếu chưa xác nhận khách nhận. API trạng thái đang dùng phải tiếp tục phục vụ client phiên bản cũ.”

Mục tiêu này đủ cụ thể để xác minh đúng/sai.

### Bước 2 — Kiểm kê hierarchy, override và consumer

Xem base class, subclass, factory, DI registration, type guards, serializer, ORM, jobs, event handlers, API và plugin liên quan. Lần theo nơi thực sự gọi `dispatch`, `complete`, `status` và nơi lưu/đọc giá trị cũ.

### Bước 3 — Ghi hợp đồng cũ và bất biến mới

Phân biệt:

- **Hợp đồng phải giữ:** API v1, các trạng thái courier hợp lệ, order identity, lỗi quan trọng.
- **Hành vi lỗi cần sửa:** pickup mượn `DELIVERED` hoặc bị gọi `dispatch`.
- **Khác biệt có chủ đích:** pickup state mới `READY_FOR_PICKUP` và `PICKED_UP`.

### Bước 4 — Viết characterization tests và ma trận transition

Test các hành vi cũ đang phục vụ caller, bao gồm exception, event, serializer và lỗi. Sau đó viết test acceptance cho bất biến mới; không giữ assertion lỗi cũ như mục tiêu cuối cùng.

### Bước 5 — Chọn cấu trúc theo năng lực thật

Cân nhắc union, state machine, interface hẹp hoặc composition. Đừng tạo `EverythingFulfillmentBase` mới với method `notSupported` của những loại khác. Có thể giữ một interface đọc trạng thái hẹp.

### Bước 6 — Tạo mapping/adapter trước khi chuyển mọi caller

Xây mapper từ record v1 và projection status/API tương thích. Khi dữ liệu thiếu chứng từ, xác định cách cách ly hoặc bổ sung, không tự gán mặc định “hợp lệ”.

### Bước 7 — Chuyển một use case có test

Ví dụ đổi carrier worker sang `CarrierHandoverPort`. Kiểm tra workflow pickup không còn nhận `dispatch`. Không chuyển cả hai luồng qua một “process” method chung mới.

### Bước 8 — Bảo vệ transaction và side effect

Kiểm tra version/lock, idempotency, outbox, retry và thứ tự commit. Việc di chuyển logic từ base vào child không được làm mất hook phát event hoặc thay timing không được chấp nhận.

### Bước 9 — Kiểm tra API/event/consumer và rollout

Cần có đường hỗ trợ version cũ, test consumer và kế hoạch migration theo tỉ lệ dữ liệu thực. Với deployment nhiều phiên bản, kiểm tra quá trình **old/new code cùng chạy** có còn đọc hiểu được event/schema do nhau ghi không.

### Bước 10 — Loại bỏ mã cũ sau khi xác minh

Khi không còn consumer hợp lệ, bỏ `LegacyFulfillment.dispatch()` và field trùng. Đừng để một compatibility shim làm logic sai sống vô thời hạn; cũng đừng xóa nó trước khi kế hoạch chuyển đổi hoàn tất.

## 33. Quan hệ với những code smell khác

| Code smell | Liên hệ với kế thừa không phù hợp | Hướng kiểm chứng |
| --- | --- | --- |
| **Long Method** | Base workflow dài trộn nhiều hook và nhánh theo subtype | Một thuật toán chung có thật sự áp cho mọi subtype không? |
| **Large Class** | Base class ôm carrier, pickup, payment, notification và persistence | Các thành phần có lý do đổi độc lập không? |
| **Duplicate Code** | Subclass sao chép validation vì base không hợp lý | Có chung invariant thật hay chỉ giống cú pháp? |
| **Feature Envy** | Base đọc sâu state riêng của từng subtype | Hành vi nên thuộc policy/capability nào? |
| **Shotgun Surgery** | Thêm pickup mode mới buộc sửa base và nhiều class không liên quan | Hệ thống phân cấp có hứa quá nhiều năng lực không? |
| **Refused Bequest** | Subclass không dùng/không hỗ trợ method/field thừa hưởng | Có nên tách hierarchy hoặc delegation? |
| **Alternative Classes with Different Interfaces** | Các class cùng trách nhiệm nhưng gọi bằng hợp đồng khác | Có thể chuẩn hóa capability thật sự chung không? |
| **Repeated Conditionals** | Caller liên tục kiểm tra `kind` để tránh method không hỗ trợ | Có thể cấp interface theo năng lực không? |
| **Inappropriate Inheritance** | Tập hợp method và invariant của parent không áp cho mọi child | LSP, state machine và contract tests |

### 33.1. Không chuyển lỗi inheritance thành Large Class

Một class `FulfillmentManager` với tất cả `dispatch`, `preparePickup`, `collectLocker`, `refund` và `sendEmail` có thể chỉ thay hệ thống phân cấp bằng một **God Object**. Tách trách nhiệm theo nghiệp vụ và khả năng thay đổi.

### 33.2. Không gộp quy tắc chỉ vì cùng tên `complete`

Courier “delivered” và pickup “picked up” cùng dẫn tới đơn hoàn tất nhưng điều kiện, chứng từ và actor có thể khác. Một hàm generic `complete(kind, proof)` có thể che các khác biệt quan trọng. Chỉ chia sẻ điều kiện chung nếu chúng thực sự có cùng nghĩa.

### 33.3. Không giả định mọi sửa nhiều file là Shotgun Surgery

Thêm một phương thức giao hàng mới có thể chính đáng yêu cầu cập nhật UI, price, fulfillment, notification và event. Nhưng đổi tên field `handoverId` chỉ của carrier mà khiến pickup workflow và UI trạng thái chung đều phải sửa là tín hiệu coupling không cần thiết.

## 34. Những sai lầm thường gặp

### Sai lầm 1 — Xóa `extends` rồi kết luận đã sửa smell

Nếu mọi caller vẫn gọi `process(kind, flags...)` với điều kiện theo loại, chỉ chuyển polymorphism thành flag argument. Kiểm tra trách nhiệm và hợp đồng mới.

### Sai lầm 2 — Biến mọi subtype thành một kiểu có nhiều field optional

`handoverId?`, `codeHash?` và `state: string` cho phép nhiều tổ hợp sai. Dùng state variant, constructor/decoder/transition phù hợp.

### Sai lầm 3 — Cho rằng compiler bảo đảm dữ liệu thật luôn hợp lệ

JSON, ORM, event cũ hoặc `any` có thể vượt type system. Runtime validation là phần không thể bỏ khi dữ liệu đến từ ngoài ranh giới tin cậy.

### Sai lầm 4 — Giữ unsupported method trên mọi loại chỉ để tương thích

Một compatibility adapter có thể cần trong giai đoạn chuyển, nhưng không nên dùng nó làm hợp đồng domain cuối cùng khi method không áp dụng cho subtype.

### Sai lầm 5 — Đưa mọi method vào superclass để DRY

Bất biến courier và pickup không phải một policy. Một ít code tương tự có thể đáng giữ riêng để tránh abstraction sai.

### Sai lầm 6 — Chỉ kiểm tra đường thành công

Một test `complete() returns true` không phát hiện hoàn tất sai thứ tự, double commit hoặc giao diện hỗ trợ năng lực không có. Kiểm tra state bất hợp lệ, lỗi và side effect.

### Sai lầm 7 — Đổi nghĩa của enum mà không xử lý client cũ

`DELIVERED` trước đây dùng cho pickup có thể đang được API/event consumer hiểu. Cần mapping/version và kiểm chứng semantics lịch sử.

### Sai lầm 8 — Dựng chứng từ giả để migration cho qua typecheck

Dữ liệu cũ thiếu `handoverId` không được gán `"unknown"` rồi coi là bàn giao hợp lệ. Cách ly, bổ sung bằng chứng hoặc dùng legacy representation có contract.

### Sai lầm 9 — Bỏ qua dynamic dispatch và hook

Khi di chuyển `run()` khỏi base, có thể bỏ `beforeCommit()` được override; sự kiện/audit có thể mất. Đọc thứ tự gọi và test subtype.

### Sai lầm 10 — Di chuyển method rồi đổi thứ tự transaction

Một bước chuyển state, gọi carrier và phát event đổi thứ tự có thể tạo trạng thái lỗi khác trước. Nếu muốn sửa workflow, nêu rõ hành vi mới và thêm test failure modes.

### Sai lầm 11 — Coi `readonly` hoặc `private` là bảo vệ giao dịch

Private field bảo vệ một phần truy cập trong code, không ngăn hai process ghi đè state. Cần version/lock/idempotency ở persistence.

### Sai lầm 12 — Tạo một interface cho mọi method

Nhiều interface một-method không có ranh giới trách nhiệm thật có thể làm code khó đọc. Dùng capability ports khi consumer, quyền hoặc hậu điều kiện khác nhau.

### Sai lầm 13 — Ép các workflow có cùng từ “hoàn tất” chung postcondition

Giao xong và khách nhận tại quầy có bằng chứng khác nhau. Giữ tiến độ UI chung nếu cần nhưng operation riêng.

### Sai lầm 14 — Chỉ so số dòng và số lớp trước/sau

Một hierarchy ít lớp hơn nhưng có nhiều flags, cast hoặc `instanceof` rải rác có thể tệ hơn. Đo phạm vi ảnh hưởng và lỗi theo hợp đồng.

### Sai lầm 15 — Xóa API cũ khi mới chỉ tìm không thấy import

Client mobile, plugin, consumer event, reflection hoặc dữ liệu serialize có thể không nằm trong repository. Kiểm kê và đặt kế hoạch hỗ trợ/version.

## 35. Bài tập thực hành

### Bài A — StorePickup phải cài dispatch

Superclass hứa mọi fulfillment có thể `dispatch()`. Subclass nhận tại cửa hàng ném `UnsupportedOperation`.

**Gợi ý:** Nếu base thật sự hứa dispatch mọi loại, đây là vi phạm LSP. Cân nhắc tách `CarrierHandoverPort` khỏi capability pickup; không chỉ đổi tên method.

### Bài B — Cùng trạng thái DELIVERED nhưng khác nghĩa

Courier dùng `DELIVERED` cho hãng đã giao, pickup dùng cho khách đã nhận tại cửa hàng.

**Gợi ý:** Một enum chung có thể che hai state machine. Thiết kế variant riêng và projection dùng cho UI, cân nhắc mapper API v1 nếu còn consumer.

### Bài C — Một superclass có nhiều protected setter

Lớp cha cho phép `setStatus(string)`, subclass tự gán `DELIVERED` bất cứ lúc nào.

**Gợi ý:** Đóng gói chỉ có ý nghĩa nếu bảo vệ transition; dùng operation có tiền/hậu điều kiện rõ và runtime validation ở boundary.

### Bài D — TypeScript union có thể sai ở runtime

Một record JSON `{"kind":"PICKUP","state":"HANDED_TO_CARRIER"}` được cast `as FulfillmentFlow`.

**Gợi ý:** Cast không validate. Decoder/migration phải kiểm tra kind, state, field bắt buộc, version và lỗi.

### Bài E — Base constructor gọi override

Base constructor gọi `this.initialize()`, subclass override dùng field chỉ được khởi tạo sau `super()`.

**Gợi ý:** Dynamic dispatch có thể gọi hook khi object chưa sẵn sàng. Tránh gọi overridable method từ constructor; xem order initialization và test runtime.

### Bài F — Hai worker cùng bàn giao

Hai process đọc version 4, tự tính state kế tiếp rồi đều lưu.

**Gợi ý:** Domain transition đúng trên mỗi bản sao không bảo đảm DB consistency. Dùng atomic version check/lock và idempotency phù hợp.

### Bài G — Một subclass chỉ dùng orderId của base

Hai class không có hành vi chung ngoài cùng giữ `orderId`, nhưng kế thừa một base nặng.

**Gợi ý:** Có thể dùng value object/interface hẹp hoặc bỏ inheritance. Chỉ Extract Superclass khi có bất biến/hành vi chung thật.

### Bài H — Đổi status nhưng vẫn còn event v1

Đơn pickup được phát `OrderDelivered` trong v1; hệ thống mới muốn `PickupCollected`.

**Gợi ý:** Đổi event có thể làm hỏng consumer. Xây event v2, mapper/compatibility và kiểm tra replay, không xóa event v1 ngay.

### Bài I — Migration thiếu chứng từ

Record DELIVERY v1 trạng thái `DELIVERED` nhưng không có handover ID. Model v2 bắt buộc ID.

**Gợi ý:** Không gán chứng từ giả. Điều tra nguồn lịch sử, dùng legacy representation hoặc cách ly record để xử lý.

### Bài J — Tách capability hay thêm cờ?

Nhóm muốn `complete(kind, proof, force)` để áp cho courier, pickup và locker.

**Gợi ý:** Cờ có thể bypass bất biến. Xác định operation, actor và bằng chứng riêng, dùng command/capability rõ.

### Bài K — Thêm LockerFlow

Hệ thống thêm nhận ở tủ khóa, có trạng thái `PLACED_IN_LOCKER` và `COLLECTED`.

**Gợi ý:** Đừng bắt lớp courier cài `openLocker` hoặc thêm mọi status vào enum chung. Bổ sung variant/port mới và exhaustiveness/contract tests.

### Bài L — Thay inheritance bằng delegation

Một service chuyển sang nhận `FulfillmentStatusReader` qua constructor. Mọi method chỉ forward cùng tên và không bảo vệ contract.

**Gợi ý:** Có thể là Middle Man. Xem liệu delegation có giảm quyền, coupling và ổn định hợp đồng không; không thêm tầng chỉ để bỏ `extends`.

### Bài M — Refactoring làm mất override audit

Base `run()` gọi `beforeCommit()`. Sau Move Method, người viết quên hook nên không còn audit.

**Gợi ý:** Test dynamic dispatch và thứ tự side effect trên từng subtype trước khi chuyển; không chỉ so kết quả trả về.

### Bài N — Status read model bị dùng để ghi

UI thấy `progress: "COMPLETED"` rồi gọi một command dùng giá trị đó để sửa domain state.

**Gợi ý:** Progress là projection có thể mất thông tin và lỗi thời. Command phải tải state domain và kiểm tra precondition tại ranh giới ghi.

### Bài O — Contract test chỉ kiểm tra kết quả void

Hai carrier adapter đều trả Promise<void> khi gọi `handOver`; một adapter phát hai event.

**Gợi ý:** Cùng chữ ký không bảo đảm cùng postcondition. Test idempotency, event count và trạng thái bền vững ở adapter.

### Bài P — Test toàn bộ hierarchy nhưng thiếu đường lỗi

Bộ test chỉ khởi tạo từng subclass và gọi một happy path.

**Gợi ý:** Bổ sung ma trận transition, invalid state, API errors, race, retry, serialization cũ và consumer compatibility. Không cần test mọi chi tiết implementation private.

## 36. Checklist hoàn thành

- [ ] Tôi đã xác định **hợp đồng cha hiện tại** và những caller đang dựa vào nó.
- [ ] Tôi biết subclass nào thực sự có thể thay thế superclass theo **hành vi**, không chỉ type.
- [ ] Tôi liệt kê các method bị từ chối/throw unsupported và kiểm tra lý do.
- [ ] Tôi phân biệt tái sử dụng code với quan hệ **is-a**.
- [ ] Tôi ghi rõ **invariant, precondition, postcondition, lỗi và side effect** cho từng capability.
- [ ] Tôi có ma trận trạng thái hợp lệ và **trạng thái không được phép**.
- [ ] Tôi không giữ một enum chung chứa các trạng thái vô nghĩa ở subtype.
- [ ] Tôi không dùng nhiều optional field khiến invalid state dễ hình thành.
- [ ] Tôi có test đầu vào lỗi và dữ liệu JSON ngoài type system.
- [ ] Tôi kiểm tra khả năng bảo toàn `orderId`, chứng từ và timestamp sau transition.
- [ ] Tôi kiểm chứng việc **không mutate input** khi hợp đồng yêu cầu.
- [ ] Tôi không dùng status projection đọc để thay cho domain command.
- [ ] Tôi chọn union, subclass, strategy, delegation hay port theo lý do thay đổi thực.
- [ ] Những capability riêng không bị ép lên consumer không cần.
- [ ] Tôi kiểm tra override, `super`, hook, constructor và dynamic dispatch khi di chuyển method.
- [ ] Tôi bảo vệ transaction, compare-and-swap, idempotency, event ordering ở persistence.
- [ ] Tôi có unit/domain tests, contract tests và integration/compatibility tests phù hợp.
- [ ] Tôi đã đọc/kiểm kê API, event, data schema và consumer ngoài trước khi xóa class cũ.
- [ ] Dữ liệu lịch sử thiếu chứng từ không bị tự bịa cho “đúng kiểu”.
- [ ] Tôi có kế hoạch version/deprecation/rollout khi thay đổi contract đã phát hành.
- [ ] Tôi phân biệt **refactoring giữ hành vi**, **sửa lỗi cũ** và **thay nghiệp vụ**.
- [ ] Sau khi sửa, caller ít cần `instanceof`/cast và ít phải phòng tránh method không hỗ trợ.
- [ ] Chất lượng được đánh giá theo tính đúng, phạm vi thay đổi và khả năng bảo trì, không chỉ số subclass giảm.

## 37. Tổng kết

**Thay hệ thống phân cấp là một thay đổi về lời hứa, không chỉ về cú pháp kế thừa.** Nếu lớp cha cho rằng mọi fulfillment đều có thể bàn giao cho hãng, một subclass nhận tại cửa hàng không thể đáp ứng lời hứa đó bằng cách ném `UnsupportedOperation` hay giả lập trạng thái. Mô hình tốt hơn có thể dùng state machine theo loại, interface/năng lực hẹp, union hoặc delegation để diễn tả **đúng những hành vi mỗi loại thực sự sở hữu**.

Để kết luận thay đổi an toàn, hãy kiểm chứng **bất biến ở trạng thái hợp lệ và đường lỗi, tiền/hậu điều kiện, dữ liệu runtime, concurrency, side effect và compatibility với API/event/dữ liệu cũ**. Test compiler, số lượng class hoặc một happy path không đủ. Mục tiêu là **mỗi caller có thể tin hợp đồng mình dùng, mỗi loại chỉ gánh trách nhiệm có nghĩa với nó, và thay đổi của một biến thể không phá những biến thể không liên quan**.
