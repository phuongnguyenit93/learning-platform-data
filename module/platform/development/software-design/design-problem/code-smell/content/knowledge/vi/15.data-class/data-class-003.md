# Đưa quy tắc và hành vi về nơi sở hữu dữ liệu khi phù hợp

> **Chương:** Lớp chỉ chứa dữ liệu  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để kiểm chứng rủi ro về trách nhiệm, khả năng bảo trì; lựa chọn refactoring dựa trên ngữ cảnh, test và chỉ số, không sửa máy móc.

Một class có vài thuộc tính cùng getter/setter chưa chắc là lỗi thiết kế. Ở ranh giới API, database hoặc message queue, kiểu dữ liệu thụ động (*DTO*, record, schema) thường là lựa chọn đúng. Nhưng nếu một đối tượng giữ dữ liệu nghiệp vụ **có quy tắc và bất biến**, trong khi những lớp khác liên tục đọc, tính toán và chỉnh sửa các trường của nó, mã có thể xuất hiện smell **Data Class**: dữ liệu ở một nơi, hiểu biết và hành vi liên quan lại tản mạn ở nhiều nơi.

Ví dụ, một đối tượng lưu `onHand` và `reserved`, còn ba service khác nhau đều tính `onHand - reserved` và tự tăng/giảm `reserved`. Khi quy tắc giữ tồn kho đổi, nhóm phải sửa nhiều service; bất kỳ caller nào cũng có thể cập nhật số lượng sai. Một lựa chọn là đưa các thao tác `reserve`, `release` và phép tính `availableQuantity` về nơi sở hữu cặp dữ liệu đó. Nhưng **không nên** chuyển cả thao tác truy vấn database, gửi event, chính sách toàn hệ thống và transaction vào class mới chỉ vì chúng cùng sử dụng dữ liệu ấy.

Bài học tập trung vào việc xác định **trách nhiệm đặt gần dữ liệu khi phù hợp**, chọn **Move Method, Encapsulate Field, Extract Class hoặc Value Object** đúng mức, và bảo toàn hành vi qua test.

Sau bài này, bạn có thể:

- Nhận diện Data Class bằng **hành vi của caller**, mức độ lộ trạng thái và những bất biến đang được bảo vệ ở nơi khác.
- Phân biệt **domain object thiếu hành vi** với **DTO/ORM record/serialization model** cố ý chỉ chứa dữ liệu.
- Xác định quy tắc thuộc bản thân dữ liệu, thuộc **aggregate**, thuộc **policy xuyên đối tượng** hay thuộc service điều phối.
- Chuyển phương thức cùng với dữ liệu liên quan mà không tạo vòng phụ thuộc hoặc lộ mutable state.
- Giữ nguyên thứ tự `load → validate → mutate → save` và cách xử lý lỗi trong một refactoring bảo toàn hành vi.
- Kiểm chứng bằng characterization test, test bất biến, integration test và tín hiệu về coupling/Shotgun Surgery.

## 1. Data Class: dấu hiệu cần điều tra, không phải kết luận

Một **Data Class** trong ngữ cảnh code smell thường là lớp gần như chỉ có dữ liệu, getter/setter hoặc các phương thức rất đơn giản, trong khi các logic **thực sự quyết định cách dùng/chỉnh sửa dữ liệu** nằm ở những lớp khác.

Ví dụ:

```ts
class DiscountState {
  constructor(
    public subtotalCents: number,
    public discountCents: number
  ) {}
}

// Quy tắc không nằm ở nơi sở hữu dữ liệu.
function calculateAmountDue(state: DiscountState): number {
  return state.subtotalCents - state.discountCents;
}
```

Đây chỉ là **ứng viên** Data Class. Nếu `DiscountState` là DTO truyền qua API, chuyện nó không có method là bình thường. Nếu nó là domain object mutable chịu trách nhiệm giữ bất biến “giảm giá không lớn hơn subtotal”, thiết kế trên có nguy cơ vì code ở ngoài có thể tự gán `discountCents` lớn hơn `subtotalCents`.

### Dấu hiệu thường đi kèm

| Quan sát | Giả thuyết | Cần kiểm chứng |
| --- | --- | --- |
| Thuộc tính nghiệp vụ public, nhiều caller ghi trực tiếp | Không có nơi bảo vệ bất biến | Có thể tạo trạng thái không hợp lệ không? |
| Lớp có hàng chục getter/setter không ràng buộc | Dữ liệu bị điều khiển từ xa | Caller có thực hiện một quy tắc miền qua chuỗi getter/setter không? |
| Service dùng nhiều trường của cùng một object để tính toán | **Feature Envy** | Hành vi thực sự thuộc object đó hay một domain policy khác? |
| Nhiều lớp cùng có `if (reserved > onHand)` | **Duplicate Code** | Đây có phải cùng một bất biến với cùng trường hợp biên? |
| Sửa quy tắc số lượng phải sửa nhiều service | **Shotgun Surgery** | Vì quy tắc bị phân tán, hay vì nhiều consumer có hợp đồng khác nhau? |
| Class `OrderData` chứa giá, tồn kho, email, vận chuyển | Có thể liên hệ **Large Class** | Nhiều nhóm dữ liệu có lý do thay đổi độc lập không? |
| Method ở service dài vì tính toán và tự thao tác field | Có thể liên hệ **Long Method** | Có khối nghiệp vụ có thể đặt tên, chuyển đúng nơi sở hữu không? |

**Không đánh giá theo số method.** Một Value Object có duy nhất một phép kiểm tra trọng yếu vẫn có thể là mô hình tốt; một DTO chỉ có dữ liệu là thiết kế đúng nếu nó không được giao trách nhiệm giữ quy tắc miền.

## 2. “Nơi sở hữu dữ liệu” nghĩa là gì?

Nơi sở hữu dữ liệu **không đơn giản là file đang khai báo một interface**. Ta cần phân biệt:

- **Chủ sở hữu trạng thái:** phần nào được quyền tạo, cập nhật và bảo vệ dữ liệu trong vòng đời nghiệp vụ?
- **Chủ sở hữu bất biến:** điều kiện nào phải luôn đúng khi trạng thái có hiệu lực?
- **Chủ sở hữu chính sách:** ai quyết định quy tắc, và quy tắc ấy đổi theo đối tượng, sản phẩm hay tổ chức?
- **Ranh giới giao tiếp:** đâu là API/DTO/event chỉ chuyển dữ liệu từ hệ thống này sang hệ thống khác?
- **Chủ sở hữu transaction:** ai bảo đảm một chuỗi thay đổi nhiều đối tượng/thiết bị có kết quả nhất quán?

**Đưa hành vi về gần dữ liệu** thường hợp lý với những hành vi **cần biết các trường nội bộ, bảo vệ bất biến và thay đổi cùng vòng đời của đối tượng**. Ngược lại, xử lý thanh toán qua gateway, quyết định giá theo thị trường hoặc điều phối nhiều aggregate có thể thuộc application service/domain service/policy.

### Phân loại theo trách nhiệm

| Hành vi | Thường nên đặt ở đâu? | Lý do |
| --- | --- | --- |
| `availableQuantity()` tính từ `onHand` và `reserved` | Đối tượng sở hữu trạng thái tồn kho | Công thức gắn trực tiếp với dữ liệu |
| `reserve(quantity)` giảm khả dụng, tăng số giữ | Đối tượng/aggregate sở hữu tồn kho | Bảo vệ bất biến số lượng |
| `release(quantity)` giảm số giữ khi có lý do hợp lệ | Đối tượng/aggregate sở hữu tồn kho | Bảo vệ giới hạn không âm |
| `loadStock(sku)`, `saveStock(record)` | Repository/adapter | Là thao tác I/O và lưu trữ |
| Chọn kho nào để đáp ứng một đơn hàng | Domain/application service hoặc policy phù hợp | Cần dữ liệu nhiều kho, chính sách phân phối |
| Điều phối lưu, khóa giao dịch, phát sự kiện | Application service/aggregate + transaction/outbox phù hợp | Liên quan thứ tự và nhất quán nhiều thành phần |
| Serialize sang JSON hoặc ORM row | Mapper/adapter | Là hợp đồng biên kỹ thuật, không phải quy tắc cập nhật miền |

Bảng này là hướng suy luận, không phải một quy tắc bắt buộc cho mọi framework. **Phạm vi aggregate và invariant thực tế** quyết định thiết kế cuối cùng.

## 3. Ca nghiên cứu: trạng thái tồn kho chỉ là dữ liệu

Giả định hệ thống quản lý số lượng của một SKU trong một kho. Trong **ví dụ đơn giản**, dữ liệu `onHand` và `reserved` là số nguyên an toàn không âm, `reserved ≤ onHand`. Số lượng khả dụng là `onHand - reserved`. Mỗi yêu cầu reserve/release phải có số lượng nguyên dương.

**Giả định quan trọng:** repository trả về record hợp lệ; ví dụ không giải quyết cùng lúc nhiều kho, race condition, tồn kho âm có chủ đích, lệnh vận chuyển thực tế, idempotency hay phân tán transaction. Những vấn đề đó cần hợp đồng và thiết kế riêng.

### 3.1. Trước refactoring: DTO mutable và service điều khiển mọi field

```ts
type StockRecord = {
  sku: string;
  onHand: number;
  reserved: number;
};

interface StockRepository {
  load(sku: string): Promise<StockRecord>;
  save(record: StockRecord): Promise<void>;
}

class InventoryService {
  constructor(private readonly repo: StockRepository) {}

  async reserve(sku: string, quantity: number): Promise<void> {
    const record = await this.repo.load(sku);

    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Invalid quantity");
    }
    if (record.onHand - record.reserved < quantity) {
      throw new Error("Insufficient stock");
    }

    record.reserved += quantity;
    await this.repo.save(record);
  }

  async release(sku: string, quantity: number): Promise<void> {
    const record = await this.repo.load(sku);

    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Invalid quantity");
    }
    if (record.reserved < quantity) {
      throw new Error("Insufficient reservation");
    }

    record.reserved -= quantity;
    await this.repo.save(record);
  }
}
```

Ở đây `StockRecord` có thể là **DTO hợp lệ cho repository**. Mùi thiết kế nằm ở việc **`InventoryService` phải tự hiểu và cập nhật trường nghiệp vụ**, và rất có thể những service khác cũng làm như vậy.

Ví dụ một màn hình khác tự tính:

```ts
function showAvailableQuantity(record: StockRecord): number {
  return record.onHand - record.reserved;
}
```

Nếu một controller khác tự gán `record.reserved = ...` hoặc thêm yêu cầu “không cho release nhiều hơn số đã giữ”, quy tắc lại nằm ở những nơi khác nhau. **Data Class không được chữa bằng cách thêm getter/setter một cách hình thức**; ta cần xem *ai được phép sửa và ai sở hữu phép tính*.

### 3.2. Hợp đồng hành vi trước khi di chuyển

| Tình huống | Theo code ví dụ trước tách |
| --- | --- |
| Reserve hợp lệ | `load`, kiểm tra số lượng và khả dụng, tăng `reserved`, `save` |
| Release hợp lệ | `load`, kiểm tra số lượng và số đã giữ, giảm `reserved`, `save` |
| Số lượng ≤ 0, phân số hoặc không an toàn | Sau `load`, lỗi `Invalid quantity`; không `save` |
| Reserve vượt khả dụng | Lỗi `Insufficient stock`; không `save` |
| Release vượt reserved | Lỗi `Insufficient reservation`; không `save` |
| Repository `load` lỗi | Promise reject từ repository; không sửa hay lưu |
| Repository `save` lỗi | Promise reject từ repository; cần xem semantics persistence thật |
| Dữ liệu trả về hợp lệ | Giả định `0 ≤ reserved ≤ onHand` và số nguyên an toàn |

**Thứ tự cũng là một phần của hợp đồng hiện hữu**: code đang gọi `repo.load()` trước khi validate `quantity`. Chuyển validate lên trước có thể hợp lý về thiết kế nhưng **đổi số lần I/O hoặc lỗi quan sát được** khi `load` cũng gặp lỗi. Nếu mục tiêu đang là Move Method bảo toàn hành vi, chưa nên tiện tay đổi thứ tự ấy.

### 3.3. Điều gì thực sự nên chuyển?

Các dữ liệu thuộc một cụm trạng thái:

- `onHand`: số lượng hiện có theo ngữ nghĩa ví dụ.
- `reserved`: số lượng đã được giữ.
- `sku`: định danh vị trí tồn kho.

Hành vi nội tại tương ứng:

- `availableQuantity()`.
- `reserve(quantity)` và điều kiện không vượt khả dụng.
- `release(quantity)` và điều kiện không được release quá số đã giữ.
- Kiểm tra số lượng thay đổi là số nguyên dương.

Những thao tác **không chuyển** vào đối tượng trạng thái:

- `repo.load()` và `repo.save()`.
- Khóa database/optimistic concurrency, retry, phát sự kiện, xử lý message.
- Chọn kho, ưu tiên đơn hàng, chính sách giao nhận xuyên nhiều aggregate.
- Quyết định một release có được phép vì lý do nghiệp vụ hay không khi phải xem đơn/phiếu giữ ở hệ thống khác.

Điểm mấu chốt là **dịch chuyển quy tắc về nơi sở hữu dữ liệu, không dịch chuyển toàn bộ thế giới vào class đó**.

## 4. Sau refactoring: một đối tượng có trạng thái và hành vi liên quan

Trong phiên bản sau, `StockRecord` vẫn là DTO đi qua repository. Ta bổ sung `StockPosition` làm đối tượng miền chịu trách nhiệm về trạng thái và bất biến nội tại. Đây là **implementation thay thế** phần xử lý nghiệp vụ ở ví dụ trước.

```ts
class StockPosition {
  private constructor(
    readonly sku: string,
    private readonly onHand: number,
    private reserved: number
  ) {}

  // Giả định repository đã cung cấp record hợp lệ theo hợp đồng.
  static restore(record: Readonly<StockRecord>): StockPosition {
    return new StockPosition(
      record.sku,
      record.onHand,
      record.reserved
    );
  }

  availableQuantity(): number {
    return this.onHand - this.reserved;
  }

  reserve(quantity: number): void {
    this.ensurePositiveQuantity(quantity);
    if (this.availableQuantity() < quantity) {
      throw new Error("Insufficient stock");
    }
    this.reserved += quantity;
  }

  release(quantity: number): void {
    this.ensurePositiveQuantity(quantity);
    if (this.reserved < quantity) {
      throw new Error("Insufficient reservation");
    }
    this.reserved -= quantity;
  }

  snapshot(): StockRecord {
    return {
      sku: this.sku,
      onHand: this.onHand,
      reserved: this.reserved
    };
  }

  private ensurePositiveQuantity(quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Invalid quantity");
    }
  }
}
```

Sau đó `InventoryService` chỉ **điều phối I/O** và yêu cầu hành vi miền:

```ts
// Phiên bản InventoryService thay thế bản trước.
class InventoryService {
  constructor(private readonly repo: StockRepository) {}

  async reserve(sku: string, quantity: number): Promise<void> {
    const position = StockPosition.restore(await this.repo.load(sku));
    position.reserve(quantity);
    await this.repo.save(position.snapshot());
  }

  async release(sku: string, quantity: number): Promise<void> {
    const position = StockPosition.restore(await this.repo.load(sku));
    position.release(quantity);
    await this.repo.save(position.snapshot());
  }
}
```

Màn hình cần số khả dụng có thể dùng cùng quy tắc khi chuyển từ DTO:

```ts
function showAvailableQuantity(record: StockRecord): number {
  return StockPosition.restore(record).availableQuantity();
}
```

**Không đồng nghĩa mọi view phải khởi tạo domain object.** Với truy vấn chỉ đọc quy mô lớn (CQRS/read model), phép chiếu dữ liệu có thể dùng một phép tính đã được kiểm chứng và hợp đồng rõ. Quyết định nằm ở tính nhất quán của quy tắc và chi phí hệ thống, không phải “mọi lần đọc field phải gọi method”.

### Các điểm khác biệt có chủ đích

1. `StockPosition` sở hữu `onHand` và `reserved` trong phiên bản đối tượng miền, nhưng không trả về tham chiếu mutable để caller sửa trực tiếp.
2. `reserve` và `release` tự bảo vệ các ranh giới thay đổi trạng thái; code gọi không phải nhớ công thức hoặc điều kiện.
3. `snapshot()` trả về **object mới**, nên caller sửa DTO không tự động sửa `StockPosition` trong ví dụ toàn trường primitive.
4. `InventoryService` vẫn có cùng chữ ký API và trình tự `load → kiểm tra/cập nhật → save`.
5. Các lỗi và điều kiện biên của lời gọi trên **record hợp lệ** được giữ như trước.
6. Quy tắc “số lượng đã giữ không lớn hơn số có” có **một nơi sở hữu**, giúp ngăn Duplicate Code và Shotgun Surgery.

### Chú ý về ranh giới runtime

Trong TypeScript, `private` và `readonly` chủ yếu là ràng buộc **ở thời điểm biên dịch**; không thể coi chúng là cơ chế bảo mật hoặc validation đối với dữ liệu JavaScript không tin cậy. Nếu ứng dụng cần private ở runtime, cân nhắc `#private` fields và factory/validation thích hợp.

Hàm `restore()` ở ví dụ giả định repository trả record hợp lệ. **Không tự coi nó là validator của dữ liệu ngoài**. Nếu database cũ có record sai, việc thêm validation ở `restore()` là quyết định thiết kế hợp lý nhưng **có thể đổi hành vi**: cần ghi rõ hợp đồng, test và chính sách xử lý dữ liệu lỗi. Ngoài ra, các số nguyên an toàn đầu vào không tự bảo đảm mọi phép cộng/subtraction vẫn an toàn với những khối lượng rất lớn; hệ thống thật cần ràng buộc giới hạn và loại số phù hợp.

### Sơ đồ trách nhiệm trước/sau

```mermaid
flowchart LR
    subgraph OLD["Trước: dữ liệu và quy tắc tách rời"]
      D["StockRecord: onHand, reserved"]
      S["InventoryService: kiểm tra, tính, cập nhật"]
      V["View: tự tính available"]
      S --> D
      V --> D
    end
    subgraph NEW["Sau: quy tắc gần chủ sở hữu"]
      R["StockRecord: DTO lưu trữ"]
      I["InventoryService: load/save"]
      P["StockPosition: reserve, release, available"]
      I --> P
      I --> R
      P --> R
    end
```

Sơ đồ chỉ phản ánh trách nhiệm minh họa; phần transaction, concurrency và hệ thống lưu trữ thật cần được thiết kế theo phạm vi nghiệp vụ.

## 5. Hành vi nào không nên chuyển vào Data Class?

### 5.1. DTO ở ranh giới không cần “trở thành domain entity”

Một đối tượng chỉ dùng để truyền dữ liệu tới HTTP API, message queue, cache hoặc database thường **nên đơn giản**:

```ts
type CreateOrderRequest = {
  customerId: string;
  lineItems: Array<{ sku: string; quantity: number }>;
  promoCode?: string;
};
```

Nó có thể được validate ở **boundary/application service**, rồi chuyển thành domain value/entity thích hợp. Buộc DTO có method `chargePayment()` hoặc `saveToDatabase()` sẽ làm trộn hợp đồng truyền dữ liệu với trách nhiệm nghiệp vụ/hạ tầng.

### 5.2. Chính sách phụ thuộc vào dữ liệu bên ngoài

Giả sử chỉ kho có hàng mới được reserve, nhưng còn chính sách “khách VIP được ưu tiên kho A; hàng nguy hiểm không được gửi qua vùng B”. Những quyết định cần thêm **khách hàng, vùng, luật vận chuyển, cấu hình**; không nên nhét vào `StockPosition` chỉ vì chúng cuối cùng ảnh hưởng `reserved`.

Phù hợp hơn: application/domain service hoặc policy **chọn hành động**, sau đó gọi `position.reserve(quantity)` để giữ bất biến số lượng cục bộ.

### 5.3. Bất biến thuộc aggregate khác hoặc liên aggregate

Nếu mỗi reservation phải gắn với một `reservationId` có vòng đời riêng, một phép `release(quantity)` đơn giản có thể chưa đủ: có thể cần kiểm tra **đúng reservation**, quyền hoàn trả hoặc trạng thái đơn hàng. Đừng chuyển toàn bộ chính sách về stock chỉ vì stock chứa trường số lượng. Có thể phải điều chỉnh mô hình thành `Reservation` + `InventoryAggregate` hoặc transaction thích hợp, dựa trên ngữ cảnh thật.

### 5.4. Cách thiết kế dùng hàm thuần hoặc dữ liệu bất biến

Trong thiết kế hướng hàm (*functional programming*), hoàn toàn có thể dùng record bất biến và hàm thuần:

```ts
type StockState = Readonly<{
  sku: string;
  onHand: number;
  reserved: number;
}>;

function reserveStock(
  state: StockState,
  quantity: number
): StockState {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("Invalid quantity");
  }
  if (state.onHand - state.reserved < quantity) {
    throw new Error("Insufficient stock");
  }
  return { ...state, reserved: state.reserved + quantity };
}
```

Đây **không nhất thiết** là Data Class smell: state là dữ liệu thụ động **có chủ đích**, trong khi bất biến nằm ở một hàm thuần tập trung và mọi caller dùng cùng API bất biến. Vấn đề cần đánh giá là **trách nhiệm có rõ, quy tắc có một nguồn sự thật và caller có thể vô tình phá hợp đồng không**, chứ không phải object có method hay không.

### 5.5. ORM, serializer, code generation

Framework có thể yêu cầu đối tượng chỉ có field, decorator, constructor rỗng hoặc proxy. Có khi domain behavior nằm trong domain model riêng, ORM entity chỉ là mapping kỹ thuật. Nếu đưa logic nghiệp vụ thẳng vào class ORM, test có thể phụ thuộc lazy-loading hoặc transaction không rõ. Tách model miền và persistence model, sử dụng mapper rõ ràng, là lựa chọn hợp lệ khi lợi ích vượt chi phí.

## 6. Chuyển phương thức hay tạo đối tượng mới?

**Move Method** có ích khi một hàm đang dùng dữ liệu của đối tượng khác nhiều hơn dữ liệu của lớp nó, và việc chuyển làm đúng trách nhiệm hơn. **Extract Class** có ích khi nhóm dữ liệu/hành vi là một trách nhiệm có tên riêng. **Encapsulate Field** hữu ích khi cần kiểm soát quyền đọc/ghi trước.

| Tình huống | Kỹ thuật ứng viên | Điều kiện nên có |
| --- | --- | --- |
| Service tự tính `available = onHand - reserved` khắp nơi | Move Method / Extract Function chung | Một công thức thực sự chung, không đổi ngữ nghĩa |
| Nhiều service tăng/giảm `reserved` | Encapsulate Field + Move Method | Nơi mới kiểm soát invariant, caller không bypass |
| Một lớp lớn trộn giỏ hàng, thanh toán và thông báo | Extract Class | Cụm dữ liệu/hành vi thay đổi vì lý do độc lập |
| Hai trường `amountMinorUnits` và `currency` đi cùng một quy tắc | Value Object `Money` | Đồng nhất đơn vị, tính toán và ranh giới |
| Một hàm dùng data của 3 aggregate và chính sách ngoài | Domain/Application Service phù hợp | Không có một object duy nhất sở hữu toàn bộ quyết định |
| DTO của API chỉ mang giá trị | Giữ DTO + mapper/validator | Nó không phải nơi sở hữu vòng đời miền |
| Hàm thuần trả record bất biến, có cùng nguồn quy tắc | Có thể giữ theo hướng functional | Bảo vệ invariant ở API tạo/biến đổi dữ liệu |

**Đừng áp pattern theo số getter.** Một hàm chỉ có vài dòng đọc nhiều trường thuộc đối tượng chưa chắc phải Move Method, đặc biệt nếu đó là **reporting/read model** hay một chính sách cấp cao.

## 7. Test bảo vệ hành vi khi chuyển dữ liệu và phương thức

Trước khi sửa, ghi lại hợp đồng trên **record hợp lệ** và đường đi của lỗi. Sau refactor, test cả **phần domain** và **ranh giới service**. Ví dụ sử dụng **Vitest**; các lớp ở phần trước được xem như được import đúng trong project thực tế.

### 7.1. Test bất biến bên trong `StockPosition`

```ts
import { describe, expect, it } from "vitest";

describe("StockPosition domain behavior", () => {
  it("tính khả dụng, reserve và release chính xác", () => {
    const stock = StockPosition.restore({
      sku: "SKU-1",
      onHand: 10,
      reserved: 3
    });

    expect(stock.availableQuantity()).toBe(7);
    stock.reserve(4);
    expect(stock.availableQuantity()).toBe(3);
    expect(stock.snapshot().reserved).toBe(7);

    stock.release(2);
    expect(stock.snapshot().reserved).toBe(5);
    expect(stock.availableQuantity()).toBe(5);
  });

  it("không sửa trạng thái khi số lượng sai", () => {
    const stock = StockPosition.restore({
      sku: "SKU-1", onHand: 10, reserved: 3
    });

    expect(() => stock.reserve(0)).toThrow("Invalid quantity");
    expect(() => stock.release(1.5)).toThrow("Invalid quantity");
    expect(stock.snapshot().reserved).toBe(3);
  });

  it("không reserve hoặc release quá giới hạn", () => {
    const stock = StockPosition.restore({
      sku: "SKU-1", onHand: 10, reserved: 3
    });

    expect(() => stock.reserve(8)).toThrow("Insufficient stock");
    expect(() => stock.release(4)).toThrow("Insufficient reservation");
    expect(stock.snapshot().reserved).toBe(3);
  });

  it("không chia sẻ tham chiếu record mutable", () => {
    const source: StockRecord = {
      sku: "SKU-1", onHand: 10, reserved: 3
    };
    const stock = StockPosition.restore(source);
    source.reserved = 8;
    expect(stock.availableQuantity()).toBe(7);

    const exported = stock.snapshot();
    exported.reserved = 9;
    expect(stock.snapshot().reserved).toBe(3);
  });
});
```

Test cuối chỉ chứng minh **với các trường primitive đang dùng**, `restore()` sao chép giá trị và `snapshot()` tạo object mới. Nếu record chứa mảng hoặc object con mutable, cần xác định copy sâu/khả năng bất biến hoặc API đọc thích hợp; shallow copy không tự đủ.

### 7.2. Test service: giữ `load → cập nhật → save`

Một fake repository trả **bản sao record**, giúp theo dõi thứ tự và không có I/O thật:

```ts
function createFakeRepository(initial: StockRecord) {
  let persisted = { ...initial };
  const events: string[] = [];

  const repo: StockRepository = {
    async load(sku) {
      events.push("load");
      if (sku !== persisted.sku) throw new Error("Stock not found");
      return { ...persisted };
    },
    async save(record) {
      events.push("save");
      persisted = { ...record };
    }
  };

  return {
    repo,
    events,
    current: () => ({ ...persisted })
  };
}
```

Test hành vi có thể chạy trên phiên bản `InventoryService` trước hoặc sau việc chuyển phương thức:

```ts
describe("InventoryService contract", () => {
  it("reserve rồi release vẫn lưu đúng dữ liệu", async () => {
    const fake = createFakeRepository({
      sku: "SKU-1", onHand: 10, reserved: 3
    });
    const service = new InventoryService(fake.repo);

    await service.reserve("SKU-1", 4);
    expect(fake.current().reserved).toBe(7);
    expect(fake.events).toEqual(["load", "save"]);

    await service.release("SKU-1", 2);
    expect(fake.current().reserved).toBe(5);
    expect(fake.events).toEqual(["load", "save", "load", "save"]);
  });

  it("không save khi quantity sai hoặc vượt khả dụng", async () => {
    const fake = createFakeRepository({
      sku: "SKU-1", onHand: 10, reserved: 3
    });
    const service = new InventoryService(fake.repo);

    await expect(service.reserve("SKU-1", 0))
      .rejects.toThrow("Invalid quantity");
    await expect(service.reserve("SKU-1", 8))
      .rejects.toThrow("Insufficient stock");

    expect(fake.events).toEqual(["load", "load"]);
    expect(fake.current().reserved).toBe(3);
  });

  it("giữ lỗi khi release quá số đã giữ", async () => {
    const fake = createFakeRepository({
      sku: "SKU-1", onHand: 10, reserved: 3
    });
    const service = new InventoryService(fake.repo);

    await expect(service.release("SKU-1", 4))
      .rejects.toThrow("Insufficient reservation");
    expect(fake.events).toEqual(["load"]);
  });
});
```

Nếu người refactor chuyển `ensurePositiveQuantity` chạy **trước** `load`, test trace sẽ phát hiện thay đổi thứ tự. Nếu thay logic rồi chỉ sửa test cho “xanh”, ta đã che mất thay đổi hành vi ngoài mục tiêu refactoring.

### 7.3. Test gì ngoài unit test?

| Ranh giới | Điều cần kiểm chứng |
| --- | --- |
| Repository/ORM | Snapshot được đọc/ghi đủ trường; schema và lazy loading không bị phá |
| API/DTO | JSON field, kiểu dữ liệu, nullable/default và mã lỗi không đổi ngoài ý muốn |
| Transaction | Cập nhật số lượng có cùng commit/rollback semantics |
| Concurrency | Hai reserve song song không bán quá số khả dụng |
| Message/event | Khi nào phát sự kiện, retry/idempotency và thứ tự quan sát |
| Lịch sử dữ liệu | Record cũ được tái tạo đúng; migration/validation có phương án |
| Caller | Không còn chỗ sửa trực tiếp reserved ngoài API sở hữu |

**Unit test tuần tự không chứng minh tính đúng khi nhiều request đồng thời.** Với hệ thống tồn kho thật, `load → reserve → save` có thể chịu *lost update*; cần transaction/lock/version check hoặc cơ chế atomic tại nơi lưu trữ. **Move Method không tự giải quyết concurrency** và cũng không nên lén thay transaction trong cùng bước nếu đang cố bảo toàn hành vi.

## 8. Quy trình refactor từng bước không làm lệch trách nhiệm

```mermaid
flowchart TD
    A["Quan sát Data Class và caller"] --> B["Đọc field, truy cập, bất biến"]
    B --> C["Xác định domain owner và boundary DTO"]
    C --> D{"Có hành vi thực sự thuộc dữ liệu?"}
    D -- "Không / chỉ DTO" --> E["Giữ DTO; test hoặc cải thiện mapper"]
    D -- "Chưa rõ" --> F["Đọc lịch sử, use case và test"]
    F --> C
    D -- "Có" --> G["Chốt hành vi và test baseline"]
    G --> H["Encapsulate field / tạo owner"]
    H --> I["Move Method và chuyển caller từng bước"]
    I --> J["Kiểm tra lỗi, mutation, persistence, transaction"]
    J --> K{"Hành vi giữ nguyên và cohesion tốt hơn?"}
    K -- "Chưa" --> L["Điều chỉnh ranh giới/hoàn tác thay đổi nhỏ"]
    L --> H
    K -- "Có" --> M["Loại đường ghi trực tiếp, ghi lại ownership"]
```

### Bước 1 — Tìm các thao tác trực tiếp lên dữ liệu

Tìm `record.reserved +=`, `record.reserved =`, getter/setter, các hàm tính `onHand - reserved`, nhánh validate lặp, những nơi serialize và test. Dùng IDE “Find References” để tìm caller; tìm kiếm từ khóa chỉ giúp tạo danh sách ứng viên. Chú ý cả consumer bên ngoài repo và mã JavaScript không type-check nếu API là public.

### Bước 2 — Phân loại hành vi, chủ sở hữu và bất biến

Lập bảng **hành vi → trường đọc/ghi → lý do thay đổi → phạm vi cần biết**. Nếu hành vi chỉ dùng trạng thái tồn kho và bảo vệ điều kiện số lượng, Move Method là ứng viên mạnh. Nếu nó cần chính sách phân bổ kho, lịch giao, thông tin khách hàng, đó có thể là hành vi cấp use case hoặc policy.

### Bước 3 — Viết test làm chuẩn trước

Khóa thứ tự I/O, lỗi, kết quả, trường hợp biên và hiệu ứng lên trạng thái. Không đổi phương thức cùng lúc với sửa bug concurrency hoặc thay shape lưu trữ nếu có thể tách; phân biệt từng thay đổi để biết nguyên nhân một test bắt đầu thất bại.

### Bước 4 — Tạo ranh giới sở hữu

Đưa dữ liệu liên quan vào đối tượng có API chỉnh sửa **có nghĩa nghiệp vụ**. Phương thức `reserve(quantity)` tốt hơn cặp `getReserved()`/`setReserved()` nếu mục tiêu là bảo vệ điều kiện số lượng. Nếu cần hỗ trợ caller cũ, giữ adapter có thời hạn và ngăn thêm caller mới sửa field trực tiếp.

### Bước 5 — Chuyển từng caller và đối chiếu hành vi

Một PR nhỏ có thể chuyển riêng service reserve, PR tiếp theo chuyển release và view; tùy phạm vi dự án có thể chuyển cùng một commit nhưng nên giữ diff dễ review. Kiểm tra mọi caller đã ngừng tự tính cùng quy tắc hoặc tự cập nhật state. Nếu chuyển nửa vời, hai nguồn quy tắc còn tồn tại có thể tăng rủi ro tạm thời.

### Bước 6 — Xác minh ranh giới ngoài object

Repository, transaction, event, JSON và dữ liệu lịch sử vẫn phải tương thích. Đặc biệt cẩn thận khi ORM cần constructor hoặc proxy; thay class có thể làm bộ mapper không ghi được dữ liệu dù unit test miền vẫn xanh.

### Bước 7 — Đánh giá lợi ích thực

Thử một thay đổi giả định: “Từ nay không được reserve khi khả dụng thấp hơn ngưỡng an toàn do chính sách kho quy định”. Quy tắc có thể cần chính sách ngoài, nhưng nơi thực thi bất biến số lượng phải rõ. Hỏi có phải sửa nhiều chỗ, có phát sinh getter/setter tràn lan hay vòng phụ thuộc không. **Ít file hơn không phải thước đo duy nhất.**

## 9. Các lỗi thường gặp sau khi “thêm hành vi” vào Data Class

### 9.1. Chỉ thêm getter/setter, không chuyển bất biến

```ts
class StockBox {
  constructor(private reserved = 0) {}

  getReserved() { return this.reserved; }
  setReserved(value: number) { this.reserved = value; }
}
```

Caller vẫn tự tính và gán giá trị, kể cả số âm. Đây là **đổi cú pháp truy cập**, chưa phải đưa quy tắc về nơi sở hữu. Nếu có nhu cầu thiết lập giá trị từ rehydration, phải phân biệt đường nạp dữ liệu có kiểm soát với API thay đổi nghiệp vụ.

### 9.2. Chuyển phương thức nhưng giữ trạng thái mutable public

Nếu `InventoryService` gọi `position.reserve()` nhưng các caller khác vẫn có thể gán `position.reserved = -10`, bất biến vẫn không được bảo vệ. Cần giảm đường ghi trực tiếp và kiểm kê chỗ import API cũ; việc chạy test hàm `reserve` không đủ.

### 9.3. Cặp class tham chiếu qua lại

`StockPosition` giữ `InventoryService` để truy vấn DB, trong khi `InventoryService` giữ `StockPosition` sẽ làm lớp mới khó test, tạo coupling hai chiều, lẫn lộn nơi kiểm soát transaction. Ưu tiên object sở hữu logic trạng thái, application service quản lý I/O; trao đổi bằng tham số hoặc interface hẹp khi cần.

### 9.4. Gom cả chính sách ngoài và hạ tầng

Một `Order` vốn chỉ chứa dữ liệu được “nâng cấp” thành class biết payment gateway, email, ORM, pricing và audit không phải cải thiện tất yếu. Có thể chỉ biến Data Class thành **Large Class** mới. Tách đúng phần thuộc trách nhiệm của object và giữ phối hợp liên hệ thống ở lớp phù hợp.

### 9.5. Thay validation trên dữ liệu cũ trong lúc refactor

Nếu trước đó code chấp nhận một số record lịch sử chưa đầy đủ, chuyển sang constructor chặn tất cả có thể làm một API không đọc được dữ liệu cũ. Đây là thay đổi hành vi/persistence; cần migration và test rõ ràng, không mặc định `restore` = `createNew`.

### 9.6. Di chuyển side effect sang method tưởng là thuần

Hàm tên `availableQuantity()` nên là phép đọc/tính đơn giản trong ví dụ. Nếu nó gọi DB hoặc ghi audit không hiển nhiên, caller có thể gọi nhiều lần và thay đổi tải/hành vi. Phân biệt method miền với tác dụng phụ ngoài và đặt tên/hợp đồng đúng.

### 9.7. Đồng bộ mutable state bằng hai nguồn

Nếu cả `StockRecord.reserved` và `StockPosition.reserved` cùng tồn tại lâu dài như **hai nguồn có thể cập nhật độc lập**, chúng sẽ lệch. Trong thiết kế ví dụ, DTO chỉ là **snapshot** qua repository; nguồn có quyền cập nhật trong một thao tác là `StockPosition`. Mọi chiến lược cache/trạng thái lâu dài cần quyết định đồng bộ riêng.

### 9.8. Di chuyển sang sai bounded context

`customerId`, `payerId` và `recipientId` có thể cùng là UUID nhưng khác vai trò. Tương tự, `availableStock` cho fulfillment và `saleableStock` theo chính sách thương mại có thể khác. Đừng gom vì hai phép tính hiện cùng kết quả; hãy xác định ngữ nghĩa và người sở hữu từng quy tắc.

## 10. Đánh giá bằng bằng chứng và chỉ số

| Tín hiệu | Có thể dùng để | Giới hạn |
| --- | --- | --- |
| Số thao tác ghi trực tiếp field miền | Tìm đường bypass bất biến | DTO/ORM mapping có lý do cần ghi field |
| Số service lặp cùng validation | Phát hiện quy tắc có nhiều nguồn | Điều kiện giống cú pháp có thể khác nghiệp vụ |
| Feature Envy — mức đọc dữ liệu của object khác | Khoanh vùng method nên xem xét Move Method | Một policy bên ngoài có thể hợp lệ |
| LCOM/cohesion và lịch sử PR | Tìm nhóm field/method có lý do thay đổi khác nhau | Chỉ số không chứng minh ranh giới đúng |
| Số điểm phải sửa cho một policy | Đo rủi ro Shotgun Surgery | Một yêu cầu lớn có thể hợp lệ ảnh hưởng nhiều nơi |
| Test fixture cần dựng cho phép tính thuần | Xem testability có được cải thiện | Mọi mock không phải coupling xấu |
| Regression do cập nhật sai trạng thái | Ưu tiên refactor theo tác động thật | Lỗi có thể còn do transaction/concurrency |
| Số dependency mới hoặc vòng phụ thuộc | Xem mức coupling sau tách | Số dependency đơn thuần không chỉ ra nguyên nhân |

Một refactor có giá trị khi **mỗi bất biến có nơi chịu trách nhiệm rõ, caller dùng API đúng nghĩa, tác động thay đổi được thu hẹp và hành vi được bảo vệ**. Không lấy số lượng class ít hay nhiều làm thành tích.

## 11. Bài tập vận dụng

### Bài tập A — DTO hay Data Class smell?

Một `CreatePaymentRequest` chỉ chứa `amountMinorUnits`, `currency`, `payerId`. API adapter parse request rồi chuyển sang một domain service có validation và test đầy đủ. Có cần thêm `charge()` vào DTO không?

*Gợi ý:* Chưa có bằng chứng. DTO là hợp đồng nhận dữ liệu; thanh toán qua gateway và chính sách có thể thuộc use case/domain service. Hãy xác định nơi sở hữu bất biến tiền và phương thức xử lý, không ép DTO thành domain entity.

### Bài tập B — Feature Envy quanh `StockRecord`

Ba service cùng đọc `onHand - reserved`, hai service tự tăng `reserved` rồi save. Hãy lập danh sách phương thức và dữ liệu nên chuyển vào đối tượng, và liệt kê thứ gì vẫn nên ở service.

*Gợi ý:* Cân nhắc `availableQuantity`, `reserve`, `release` với bất biến số lượng; giữ load/save, transaction, retry và chính sách chọn kho ở ranh giới thích hợp.

### Bài tập C — Thay đổi thứ tự I/O

Một refactor chuyển `validateQuantity(quantity)` lên trước `repo.load(sku)`. Các test happy path đều xanh. Có thể khẳng định không đổi hành vi không?

*Gợi ý:* Chưa. Khi quantity sai và repo.load cũng lỗi, mã trước có thể trả lỗi repository; mã mới trả lỗi quantity. Số lần load và quan sát vận hành cũng thay đổi. Nếu muốn đổi, hãy tách thành quyết định cải tiến có test phù hợp.

### Bài tập D — Getter làm thủng bất biến

`OrderPricing` quản lý `discountCents`, nhưng `getDiscountState()` trả về một object mutable chứa discount cho caller. Một nơi sửa trực tiếp discount vượt subtotal. Bạn sẽ khắc phục ra sao?

*Gợi ý:* Không trả đường mutate trực tiếp; cung cấp API `applyDiscount` kiểm tra bất biến hoặc snapshot đọc bất biến. Kiểm tra caller và serialization sau khi sửa.

### Bài tập E — Hai thao tác đồng thời

Hai request cùng đọc tồn kho 10, reserved 3; mỗi request reserve 5 và lưu reserved thành 8. Cả hai request thành công dù lẽ ra chỉ một có thể. Có phải Move Method xử lý được vấn đề?

*Gợi ý:* Không. Cần thiết kế cơ chế atomic/optimistic concurrency/lock ở repository hoặc tầng lưu trữ, rồi integration test concurrency và chính sách retry/idempotency. Domain object bảo vệ bất biến **trong một instance**, không tự bảo đảm nhất quán giữa nhiều instance.

### Bài tập F — Chính sách có nên ở entity?

Ứng dụng quyết định khách VIP được ưu tiên kho gần nhất dựa trên phân hạng khách, vị trí, phí giao hàng và quy định vùng. Có nên đưa tất cả logic vào `StockPosition` vì kết quả cuối là gọi `reserve`?

*Gợi ý:* Không nên mặc định. Đây là chính sách cần nhiều nguồn dữ liệu/bounded context; application/domain policy nên quyết định nơi reserve. `StockPosition` bảo vệ điều kiện số lượng tại kho đã chọn.

### Mẫu ghi chú quyết định

```text
Ứng viên:           StockRecord / InventoryService
Dấu hiệu:           Service đọc/ghi onHand, reserved trực tiếp
Trách nhiệm chung:  Duy trì số lượng khả dụng và số lượng đã giữ
Dữ liệu liên quan:  sku, onHand, reserved
Bất biến cục bộ:    0 <= reserved <= onHand với record hợp lệ
Hành vi chuyển:     availableQuantity, reserve, release
Hành vi không chuyển: load/save, transaction, chọn kho, publish
Đối tượng mới:      StockPosition
DTO vẫn giữ:        StockRecord ở ranh giới repository
Hợp đồng giữ:       Thứ tự load -> kiểm tra -> save; lỗi và kết quả
Test:               Reserve/release, bất biến, mapping, persistence
Rủi ro còn lại:     Concurrency, dữ liệu lịch sử, timeout, rollback
Tiêu chí thành công: Không ghi field trực tiếp; một nguồn quy tắc
```

## Ghi nhớ

**Đưa quy tắc và hành vi về nơi sở hữu dữ liệu khi chúng thật sự cùng một trách nhiệm.** Data Class là dấu hiệu để kiểm chứng, không phải lý do buộc mọi DTO phải có method. Với dữ liệu miền có bất biến, hãy giảm truy cập mutable trực tiếp, đặt hành vi `reserve`/`release`/`availableQuantity` ở nơi sở hữu trạng thái và giữ I/O, policy xuyên hệ thống, transaction ở ranh giới phù hợp. Dùng **call site, lịch sử thay đổi, test và chỉ số** để tìm Feature Envy, Duplicate Code, Shotgun Surgery và đánh giá refactoring. Thiết kế tốt không phải “dời càng nhiều method về class dữ liệu càng tốt”, mà là **mỗi quy tắc có người sở hữu rõ, caller hiểu cách dùng và hành vi quan sát được không đổi ngoài ý muốn**.
