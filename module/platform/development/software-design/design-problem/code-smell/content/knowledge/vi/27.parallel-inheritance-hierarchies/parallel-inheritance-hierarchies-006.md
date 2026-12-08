# Đánh giá lớp ánh xạ và cơ chế tạo đối tượng trước khi tái cấu trúc

Một codebase có thể bắt đầu bằng phân cấp `DeliveryOption` với các lớp `StandardDeliveryOption`, `ExpressDeliveryOption` và `PickupDeliveryOption`. Sau đó nhóm tạo tương ứng `StandardDeliveryMapper`, `ExpressDeliveryMapper`, `PickupDeliveryMapper`; thêm một bộ `StandardDeliveryExecutor`, `ExpressDeliveryExecutor`, `PickupDeliveryExecutor`; cuối cùng một `DeliveryFactory` phải biết cách khởi tạo tất cả. Mỗi lần thêm một hình thức giao mới, người phát triển phải thêm class cùng tên ở nhiều phân cấp, sửa registry và cập nhật những nơi chọn loại.

Đây có thể là biểu hiện của **Parallel Inheritance Hierarchies** (phân cấp kế thừa song song): hai hoặc nhiều hệ phân cấp phát triển theo cặp, khiến một thay đổi ở phân cấp này thường đòi thay đổi tương ứng ở phân cấp khác. Nhưng **không thể kết luận mapper và factory là thừa chỉ vì chúng có tên tương ứng**. Mapper có thể cô lập API bên ngoài, chuyển dữ liệu lịch sử hoặc thực hiện validation quan trọng; factory có thể là composition root quản lý dependency, scope và lifecycle. Xóa chúng mà không điều tra có thể khiến coupling và lỗi runtime tăng.

Bài **“Đánh giá lớp ánh xạ và cơ chế tạo đối tượng trước khi tái cấu trúc”** thuộc chương **Phân cấp song song** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Theo định hướng học nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, mục tiêu là dùng yêu cầu thay đổi, test và bằng chứng để xác định trách nhiệm, rồi refactoring có kiểm soát thay vì thay mọi kế thừa bằng composition một cách máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **Parallel Inheritance Hierarchies** và phân biệt chúng với những lớp có tên giống nhau vì lý do chính đáng.
- Xác định một thay đổi loại `DeliveryOption` đang kéo theo những lớp mapper, factory, strategy, DTO và test nào.
- Đọc **lớp ánh xạ (mapper/adapter)** để biết nó có chuyển đổi schema, ngữ nghĩa, version, đơn vị, validation hay chỉ chuyển tiếp dữ liệu.
- Đọc **factory/composition root/registry** để biết nó chịu trách nhiệm chọn loại, inject dependency, tạo tài nguyên, quản lý scope và dọn dẹp hay không.
- Phân biệt **cùng một thay đổi bị nhân bản không cần thiết** với **nhiều hợp đồng độc lập thực sự cần bổ sung khi thêm tính năng**.
- Cân nhắc **Move Method**, **Extract Function**, **Collapse Hierarchy**, **Replace Subclass with Fields**, **Strategy**, **composition**, **Adapter** và **discriminated union** theo hoàn cảnh.
- Giữ các contract bên ngoài, bản ghi lịch sử, serialization, plugin, transaction và idempotency khi refactoring.
- Viết characterization/unit/contract/integration tests bảo vệ mapping, lựa chọn implementation, side effect và đường lỗi.

## 2. Phân cấp song song là gì?

Giả sử ứng dụng có ba loại giao hàng. Các phân cấp phát triển theo cặp:

~~~text
DeliveryOption                   DeliveryOptionMapper
├── StandardDeliveryOption      ├── StandardDeliveryMapper
├── ExpressDeliveryOption       ├── ExpressDeliveryMapper
└── PickupDeliveryOption        └── PickupDeliveryMapper

DeliveryExecutor                 DeliveryFactory / Registry
├── StandardDeliveryExecutor    ├── "STANDARD" → Standard*
├── ExpressDeliveryExecutor     ├── "EXPRESS"  → Express*
└── PickupDeliveryExecutor      └── "PICKUP"   → Pickup*
~~~

Nếu thêm `SAME_DAY` thường phải thêm:

1. `SameDayDeliveryOption`.
2. `SameDayDeliveryMapper`.
3. `SameDayDeliveryExecutor`.
4. Trường hợp `SAME_DAY` trong `DeliveryFactory`.
5. Các case phân biệt loại ở presenter hoặc repository nếu chúng biết class cụ thể.

Đây là tín hiệu **chi phí mở rộng theo nhiều trục bị đồng bộ hóa**. Tuy nhiên, không phải cứ có năm file thay đổi khi thêm tính năng là lỗi: DTO công khai, quy tắc vận chuyển và tài liệu API **có thể thực sự cần cùng thay**.

### 2.1. Phân biệt kế thừa song song với nhiều interface độc lập

Một hệ thống có `PaymentProviderAdapter`, `ShippingProviderAdapter` và `EmailProviderAdapter` không tự là phân cấp song song. Chúng cùng có hậu tố `Adapter`, nhưng chức năng, input, output và lý do thay đổi khác nhau.

Ngược lại, nếu mỗi subclass của `DeliveryOption` luôn buộc tạo đúng một subclass của `DeliveryMapper` chỉ để gọi constructor tương ứng, hãy điều tra liệu **hai phân cấp thực chất đang mô hình hóa cùng một discriminator** hay không.

### 2.2. Câu hỏi trọng tâm

> “Khi thêm một biến thể, những thay đổi nào là yêu cầu nghiệp vụ thật; những thay đổi nào chỉ để duy trì cặp lớp/registry mà không thêm giá trị độc lập?”

Không dùng **số class** hoặc **số lần xuất hiện từ `extends`** làm phán quyết. Xét **trách nhiệm, coupling và khả năng thay đổi**.

## 3. Tình huống xuyên suốt: ba hình thức giao hàng

Giả sử một nền tảng bán hàng phục vụ:

| Hình thức | Ý nghĩa | Năng lực cần thực thi |
| --- | --- | --- |
| `STANDARD` | Giao tiêu chuẩn tới một địa chỉ | Tạo shipment với priority `NORMAL` |
| `EXPRESS` | Giao nhanh tới một địa chỉ | Tạo shipment với priority `FAST` |
| `PICKUP` | Khách nhận tại cửa hàng | Tạo yêu cầu pickup theo cửa hàng |

Các trạng thái và lời gọi là **mô hình giả định để học**, không phải API hãng giao hàng thật. Hệ thống thực tế còn cần vùng phục vụ, phí, cutoff, hủy, quyền truy cập, version và cơ chế chống lặp.

### 3.1. Model cũ: subclass theo mỗi hình thức

~~~typescript
type DeliveryKind = "STANDARD" | "EXPRESS" | "PICKUP";

abstract class DeliveryOption {
  constructor(public readonly orderId: string) {}

  abstract readonly kind: DeliveryKind;
}

class StandardDeliveryOption extends DeliveryOption {
  readonly kind = "STANDARD" as const;

  constructor(
    orderId: string,
    public readonly addressId: string
  ) {
    super(orderId);
  }
}

class ExpressDeliveryOption extends DeliveryOption {
  readonly kind = "EXPRESS" as const;

  constructor(
    orderId: string,
    public readonly addressId: string
  ) {
    super(orderId);
  }
}

class PickupDeliveryOption extends DeliveryOption {
  readonly kind = "PICKUP" as const;

  constructor(
    orderId: string,
    public readonly storeId: string
  ) {
    super(orderId);
  }
}
~~~

Ba subclass chủ yếu mang dữ liệu. Có thể đây là dấu hiệu **lạm dụng kế thừa**, nhưng chưa đủ để kết luận: có thể subclass khác nhau sẽ bảo vệ bất biến phức tạp, có consumer dựa vào identity của lớp, hoặc một ORM/serialization framework yêu cầu chúng.

### 3.2. Phân cấp mapper đi kèm

~~~typescript
interface LegacyDeliveryRow {
  order_id: string;
  delivery_type: string;
  destination_id: string;
}

abstract class DeliveryOptionMapper {
  abstract fromRow(row: LegacyDeliveryRow): DeliveryOption;
}

class StandardDeliveryMapper extends DeliveryOptionMapper {
  fromRow(row: LegacyDeliveryRow): StandardDeliveryOption {
    return new StandardDeliveryOption(
      row.order_id,
      row.destination_id
    );
  }
}

class ExpressDeliveryMapper extends DeliveryOptionMapper {
  fromRow(row: LegacyDeliveryRow): ExpressDeliveryOption {
    return new ExpressDeliveryOption(
      row.order_id,
      row.destination_id
    );
  }
}

class PickupDeliveryMapper extends DeliveryOptionMapper {
  fromRow(row: LegacyDeliveryRow): PickupDeliveryOption {
    return new PickupDeliveryOption(
      row.order_id,
      row.destination_id
    );
  }
}
~~~

Đoạn cũ cố ý đơn giản: mapper chưa validate `delivery_type`, `order_id`, `destination_id` và chưa xử lý schema cũ. Nếu ba mapper chỉ tạo object dựa vào cùng một field, chúng có thể là lớp chuyển tiếp tốn chi phí.

Nhưng nếu `ExpressDeliveryMapper` thực sự đổi đơn vị dữ liệu từ nhà cung cấp, map version hoặc xác minh một contract độc lập, **lý do giữ lớp đó có thể mạnh hơn**.

### 3.3. Phân cấp executor đi kèm

~~~typescript
interface ShipmentPort {
  createShipment(
    orderId: string,
    addressId: string,
    priority: "NORMAL" | "FAST"
  ): Promise<void>;
}

interface PickupPort {
  schedulePickup(orderId: string, storeId: string):
    Promise<void>;
}

abstract class DeliveryExecutor {
  abstract execute(option: DeliveryOption): Promise<void>;
}

class StandardDeliveryExecutor extends DeliveryExecutor {
  constructor(private readonly shipments: ShipmentPort) {
    super();
  }

  async execute(option: DeliveryOption): Promise<void> {
    if (!(option instanceof StandardDeliveryOption)) {
      throw new Error("Wrong delivery option");
    }
    await this.shipments.createShipment(
      option.orderId,
      option.addressId,
      "NORMAL"
    );
  }
}

class ExpressDeliveryExecutor extends DeliveryExecutor {
  constructor(private readonly shipments: ShipmentPort) {
    super();
  }

  async execute(option: DeliveryOption): Promise<void> {
    if (!(option instanceof ExpressDeliveryOption)) {
      throw new Error("Wrong delivery option");
    }
    await this.shipments.createShipment(
      option.orderId,
      option.addressId,
      "FAST"
    );
  }
}

class PickupDeliveryExecutor extends DeliveryExecutor {
  constructor(private readonly pickups: PickupPort) {
    super();
  }

  async execute(option: DeliveryOption): Promise<void> {
    if (!(option instanceof PickupDeliveryOption)) {
      throw new Error("Wrong delivery option");
    }
    await this.pickups.schedulePickup(
      option.orderId,
      option.storeId
    );
  }
}
~~~

Hai executor shipment gần như giống nhau, chỉ khác `priority`. Đây là bằng chứng đáng điều tra **Duplicate Code và parallel subclasses**. Nhưng không nên gom nếu EXPRESS có quy tắc SLA/transaction hoàn toàn khác mà các executor phải giữ hợp đồng riêng.

### 3.4. Factory biết tất cả các phân cấp

~~~typescript
class DeliveryFactoryBefore {
  constructor(
    private readonly shipments: ShipmentPort,
    private readonly pickups: PickupPort
  ) {}

  create(row: LegacyDeliveryRow): {
    option: DeliveryOption;
    executor: DeliveryExecutor;
  } {
    switch (row.delivery_type) {
      case "STANDARD":
        return {
          option: new StandardDeliveryMapper().fromRow(row),
          executor: new StandardDeliveryExecutor(this.shipments)
        };

      case "EXPRESS":
        return {
          option: new ExpressDeliveryMapper().fromRow(row),
          executor: new ExpressDeliveryExecutor(this.shipments)
        };

      case "PICKUP":
        return {
          option: new PickupDeliveryMapper().fromRow(row),
          executor: new PickupDeliveryExecutor(this.pickups)
        };

      default:
        throw new Error("Unsupported delivery type");
    }
  }
}
~~~

Lúc này, factory ghép **model, mapper và executor** theo một chuỗi `switch`. Nó có ích trong việc tập trung chọn implementation nhưng đang giữ trách nhiệm **chuyển đổi dữ liệu, lựa chọn loại và khởi tạo executor** trong cùng một class.

Một lỗi thay đổi một tên class có thể dẫn tới mismatch runtime ở `instanceof`. Khi thêm `SAME_DAY`, phải giữ các phân cấp, factory và test tương ứng cùng đồng bộ.

## 4. Sơ đồ phụ thuộc trước khi tái cấu trúc

~~~mermaid
flowchart TB
    R["LegacyDeliveryRow<br/>delivery_type"] --> F["DeliveryFactoryBefore"]
    F --> M["Mapper hierarchy"]
    F --> O["DeliveryOption hierarchy"]
    F --> E["Executor hierarchy"]
    M --> O
    E --> S["ShipmentPort / PickupPort"]
    O --> E
    N["Thêm SAME_DAY"] --> M
    N --> O
    N --> E
    N --> F
~~~

Sơ đồ làm rõ **các nơi phải đồng bộ khi thêm một biến thể**. Nó chưa chứng minh nơi nào cần xóa. Để quyết định, trước hết cần kiểm tra mapper và factory **đang thực hiện trách nhiệm gì ngoài việc tạo class**.

## 5. Đánh giá mapper trước: mapper chỉ chuyển tiếp hay bảo vệ một boundary?

Một mapper có thể thuộc ít nhất năm nhóm:

| Loại mapper | Công việc thực tế | Có lý do riêng để tồn tại? |
| --- | --- | --- |
| **Constructor wrapper** | Copy ba field từ row vào constructor cùng tên | Có thể gộp nếu không có contract khác |
| **Schema adapter** | Chuyển API/DB v1, v2 sang model domain | Thường có giá trị ranh giới |
| **Semantic mapper** | Quy đổi trạng thái provider thành khái niệm domain | Có thể bảo vệ ngữ nghĩa rất quan trọng |
| **Validation/normalization** | Kiểm tra field, đơn vị, timezone, nullable, enum | Cần giữ năng lực, không nhất thiết giữ phân cấp |
| **Projection mapper** | Tạo read model phục vụ UI/báo cáo | Có contract consumer độc lập |
| **Bidirectional persistence mapper** | Đọc/ghi model với snapshot/version | Cần kiểm soát đối xứng, tương thích |

Nếu `StandardDeliveryMapper` và `ExpressDeliveryMapper` chỉ gọi hai constructor gần giống nhau, chúng có thể là ứng viên gom thành **một mapper có switch dữ liệu nhỏ**. Nhưng nếu một mapper chứa logic migration từ schema cũ mà người khác không biết, xóa lớp đó có thể làm mất hỗ trợ dữ liệu lịch sử.

### 5.1. Những câu hỏi cần đọc ngay trong code mapper

- Mapper nhận **row/DTO công khai, JSON, event payload hay domain object**?
- Nó có chuyển đơn vị từ gram sang kilogram, tiền tệ, timezone hoặc trạng thái không?
- Nó có phân biệt **missing field** với **null có chủ đích** không?
- Có hỗ trợ **schema version**, event replay hoặc dữ liệu cũ đã lưu không?
- Có tự ghi DB, gọi HTTP hoặc tạo side effect không?
- Caller có gọi mapper trực tiếp tại nhiều nơi hay nó chỉ nằm sau repository?
- Việc đổi API provider có làm thay domain test không?
- Một mapper có thể được tái sử dụng riêng cho nhiều executor không?
- Quan hệ có thật luôn **1:1 theo subtype** hay một mapper có thể phục vụ nhiều biến thể?

Trả lời được các câu hỏi này quan trọng hơn việc so sánh số dòng code.

### 5.2. Điều kiện bất biến của mapper

Một mapper đúng phải làm rõ:

1. **Input được xác thực:** không tin một `string` bất kỳ là delivery kind.
2. **Output hợp lệ:** dữ liệu cần thiết cho mỗi kind luôn hiện diện.
3. **Không bịa thông tin:** địa chỉ thiếu không tự biến thành store ID.
4. **Không mất ngữ nghĩa:** cách giao EXPRESS không bị đổi thành STANDARD khi không biết giá trị.
5. **Không phát side effect khi đọc:** mapping row không âm thầm tạo shipment.
6. **Version rõ:** row cũ đọc được hoặc bị từ chối có lý do, không đoán trạng thái.

Nếu xóa một mapper subclass, **các bảo đảm này phải được chuyển sang vị trí mới** và được bảo vệ bằng test.

## 6. Khác biệt giữa lớp ánh xạ và domain model

Một lỗi refactoring thường gặp là đưa toàn bộ logic mapping vào constructor của entity:

~~~typescript
class ShippingOrder {
  constructor(rawDbRow: Record<string, unknown>) {
    // Trực tiếp phân tích column, version, provider JSON...
  }
}
~~~

Khi đó domain class phải biết tên cột, kiểu lưu trữ, schema phiên bản và các trường của nhà cung cấp. Điều này có thể tạo **Inappropriate Intimacy** hoặc **Large Class** mới.

Cần phân biệt:

- **Domain entity/value:** bảo vệ khái niệm và bất biến nghiệp vụ.
- **Mapper/adapter:** chuyển dữ liệu từ contract ngoài vào domain.
- **Factory/composition root:** tạo instance và lắp dependency; có thể chọn implementation.
- **Orchestrator/use case:** điều phối thao tác và side effect theo nghiệp vụ.

**Gộp phân cấp mapper** không có nghĩa **xóa ranh giới mapping**. Một hàm mapper duy nhất có kiểm chứng runtime có thể tốt hơn ba subclass trống, trong khi domain vẫn không biết schema DB.

### 6.1. DTO không cần kế thừa domain model

Một DTO với `delivery_type` và `destination_id` là cấu trúc dữ liệu. Không cần tạo `StandardDeliveryDto extends StandardDeliveryOption` để tránh copy field; DTO và domain có thể có contract/vòng đời khác nhau.

### 6.2. Không ép mapping thành một phương thức trên mọi subclass

Một interface như `DeliveryOption.fromDbRow(row)` trên từng subclass có thể khiến domain biết persistence. Nếu domain không sở hữu schema, nên giữ mapping ở boundary thay vì làm các subclass “thống nhất” sai trách nhiệm.

## 7. Đánh giá factory: có thật cần một hệ phân cấp tạo đối tượng?

Factory có thể làm nhiều việc:

| Trách nhiệm trong factory | Dấu hiệu hiện diện | Cân nhắc |
| --- | --- | --- |
| **Chọn biến thể** | `switch(kind)` | Có thể hợp lý tại một điểm tập trung |
| **Gọi constructor model** | `new StandardOption(...)` | Có thể đơn giản hóa nếu chỉ chứa dữ liệu |
| **Inject dependency** | Tạo executor với `ShipmentPort`, `Clock` | Có thể thuộc composition root |
| **Quản lý scope** | Request, transaction, singleton | Không bỏ qua khi đổi sang registry |
| **Khởi tạo tài nguyên** | Tạo DB pool, network client, file handle | Cần xác định lifecycle/dọn dẹp |
| **Đăng ký plugin** | Dynamic registry, discovery, version | Có thể là hợp đồng mở rộng công khai |
| **Kiểm tra capability** | Provider có hỗ trợ FAST không? | Cần contract riêng, không dùng fallback sai |
| **Caching/pooling instance** | Executor stateless dùng chung | Phải hiểu thread safety, state per request |
| **Feature flags** | Chọn adapter v1/v2 theo rollout | Tránh để domain đọc mọi flag |
| **Logging/telemetry** | Gắn correlation khi tạo | Không lấy tracing làm lý do cho mutable global |

Nếu factory chỉ thực hiện ba `new` cố định trong một method ngắn và không quản lý lifecycle, nó có thể là **abstraction thừa**. Nhưng nếu factory là composition root có dependency và scope đúng, xóa nó có thể làm consumer tự khởi tạo client ở nhiều nơi hoặc tạo tài nguyên đắt đỏ cho mỗi request.

### 7.1. Factory, Factory Method và Abstract Factory khác nhau

- **Factory function:** một hàm tạo object theo input.
- **Factory Method:** một method cho subclass quyết định object được tạo.
- **Abstract Factory:** một contract tạo **một họ object tương thích** mà consumer cần cùng lúc.
- **Composition root/DI container:** điểm lắp ráp dependency và lifecycle của ứng dụng.
- **Service locator:** consumer tự tìm dependency từ registry toàn cục trong lúc chạy.

Không phải mọi class tên `Factory` đều là Abstract Factory. Trước khi refactor, hãy đọc **nó đang lắp một họ object có bất biến tương thích thật hay chỉ khởi tạo class theo enum**.

### 7.2. Họ object tương thích có thể là trách nhiệm hợp lệ

Ví dụ một module thanh toán cho từng thị trường phải tạo cùng bộ:

- `TaxPolicy` phù hợp thị trường.
- `PaymentFormatter` cùng currency.
- `ComplianceValidator` phù hợp pháp lý.

Nếu các object đó **phải dùng chung phiên bản/ràng buộc** để không tạo kết quả sai, một Abstract Factory cho một **product family thực sự** có thể đáng giữ. Đây khác với việc tạo `StandardDeliveryMapper` chỉ vì có `StandardDeliveryOption`.

### 7.3. Tránh gọi constructor theo tên runtime không đáng tin

Một registry kiểu:

~~~typescript
// Đoạn minh họa rủi ro: không dùng đầu vào tự do để tìm class.
const className = raw.delivery_type + "DeliveryExecutor";
const constructor = (globalThis as any)[className];
const executor = new constructor();
~~~

có thể thiếu kiểm tra hỗ trợ, quyền, dependency và version. Không dùng dynamic evaluation/constructor lookup theo string từ input không đáng tin để “xóa switch”. Dùng **whitelist và registry tường minh**, với validation/capability check theo contract.

## 8. Phân tích quan hệ 1:1, 1:N và N:1 giữa mapper và executor

Quan hệ giữa model, mapper và executor có thể không thực sự 1:1.

| Quan hệ | Ví dụ | Hướng thiết kế có thể phù hợp |
| --- | --- | --- |
| **1:1 nhưng không có khác biệt thật** | Standard/Express mapper chỉ copy `addressId` | Gộp mapper hoặc dùng plan union |
| **N:1** | STANDARD và EXPRESS cùng gọi shipment port với priority khác | Một executor cho shipment với plan có priority |
| **1:N** | Một plan EXPRESS có thể chọn nhiều carrier adapter | Strategy/capability registry ở tầng fulfillment |
| **N:M** | Nhiều DTO schema version map về vài domain plan | Adapter/versioned mapper riêng khỏi domain inheritance |
| **1:1 có contract riêng** | Pickup dùng store booking, Express có SLA/expiry | Có thể giữ component riêng có trách nhiệm |

Nếu quan hệ không phải 1:1, ép tên lớp theo cặp `XOption/XMapper/XExecutor` có thể dẫn tới code giả đa hình, `instanceof` và các method ném lỗi “wrong type”.

### 8.1. Không đo cấu trúc chỉ theo tên lớp

Một cặp `ExpressDeliveryMapper` và `ExpressDeliveryExecutor` có thể hoàn toàn khác lifecycle và owner. Cần xem **liệu mapper và executor có thể được sửa hoặc dùng độc lập** hay không.

### 8.2. Tìm trường hợp thay một bản đồ nhưng không đổi hành vi

Khi thay tên cột `destination_id` thành `location_ref`, chỉ mapper nên cần sửa. Nếu `DeliveryExecutor` phải thay chỉ vì tên cột, có leak giữa persistence và business logic.

## 9. Phân tích coupling theo lịch sử thay đổi

Một bảng PR/ticket giả định:

| Thay đổi | Model | Mapper | Factory | Executor | Có hợp lý? |
| --- | --- | --- | --- | --- | --- |
| Thêm `SAME_DAY` với policy thực sự mới | Có thể | Có thể | Có thể | Có thể | Nhiều hợp đồng mới là chính đáng |
| Đổi cột `destination_id` trong DB | Thường không | **Có** | Không | Không | Nếu model/executor đổi theo, coupling có thể rò |
| Đổi priority EXPRESS từ FAST thành PRIORITY | Có thể không | Không | Không | **Có** | Nếu chỉ executor thay, ranh giới ổn |
| Thay cách tạo network client | Không | Không | Composition root **có** | Có thể DI | Không chứng minh smell |
| Đổi rule hiển thị pickup ở UI | Không | Không | Không | Không | Nên ở presenter/read model |
| Thêm trường tracking vào DTO ngoài | Không mặc định | Có thể | Không | Không | Tùy hợp đồng/owner |
| Chuyển mapping từ subclass sang hàm dùng chung | Có thể không | **Có** | **Có** | Không | Refactor cấu trúc có kiểm soát |
| Nâng version API provider | Thường không | Adapter **có** | Có thể wiring | Không nếu port ổn | Boundary hoạt động tốt |

**Một tính năng mới** có thể chính đáng yêu cầu nhiều lớp. Dấu hiệu đáng ngại hơn là **một thay đổi nội bộ nhỏ phải được sao chép sang nhiều phân cấp không có lý do nghiệp vụ tương ứng**.

## 10. Kiểm tra thứ tự tạo object và dữ liệu trước khi refactoring

Một factory đôi khi bảo vệ thứ tự có nghĩa:

~~~text
validate external input
  → map DTO/schema version
  → kiểm tra quyền/capability
  → tạo domain plan
  → chọn dependency đã cấu hình
  → thực thi command có transaction
~~~

Nếu refactoring đổi thứ tự thành:

~~~text
tạo executor có side effect
  → gọi provider
  → mới validate dữ liệu
~~~

thì input không hợp lệ có thể kích hoạt I/O hoặc ghi ngoài ý muốn. Phải kiểm tra **constructor có side effect không**, và khi nào factory thực sự gọi `execute`.

### 10.1. Constructor không nên âm thầm tạo shipment

~~~typescript
class BadExpressExecutor {
  constructor(
    private readonly shipment: ShipmentPort,
    orderId: string,
    addressId: string
  ) {
    // Không nên tạo shipment từ constructor không thể await.
    void shipment.createShipment(orderId, addressId, "FAST");
  }
}
~~~

Một constructor thường không thể thể hiện lỗi bất đồng bộ rõ qua kết quả tạo object. Khi chuyển từ factory sang registry, hãy tách **tạo dependency** khỏi **thực thi command**.

### 10.2. Đừng đánh mất lifecycle hợp lệ

Database pool có thể được dùng chung process; transaction thường thuộc một thao tác; correlation ID thuộc request. Nếu factory đang inject scope đúng, chuyển nó thành singleton mutable giữ `currentOrderId` có thể tạo **Global Data** và lẫn request.

## 11. Bước tái cấu trúc nhỏ: biểu diễn plan bằng discriminated union

Trong ví dụ đơn giản, ba subclass chủ yếu giữ dữ liệu. Một **discriminated union** có thể biểu diễn những biến thể hợp lệ mà không cần phân cấp kế thừa:

~~~typescript
type DeliveryPlan =
  | Readonly<{
      kind: "STANDARD";
      orderId: string;
      addressId: string;
    }>
  | Readonly<{
      kind: "EXPRESS";
      orderId: string;
      addressId: string;
    }>
  | Readonly<{
      kind: "PICKUP";
      orderId: string;
      storeId: string;
    }>;

type DeliveryKind = DeliveryPlan["kind"];

function assertNever(value: never): never {
  throw new Error("Unhandled delivery plan: " + String(value));
}
~~~

Mỗi nhánh nêu rõ **field bắt buộc**, giảm trường hợp `addressId?` và `storeId?` cùng là optional trong một object chung.

### 11.1. Giá trị của union

- Không cần tạo subclass chỉ để giữ `kind` và một ID.
- TypeScript có thể thu hẹp kiểu theo `kind`.
- Có thể kiểm tra đầy đủ các case khi build bằng `never`.
- JSON/DTO có thể được chuyển sang plan thuần.
- Không cần kiểm tra `instanceof` với class có thể bị deserialize hoặc khác realm.

### 11.2. Giới hạn của union

- Nếu subclass thực sự có hành vi và bất biến phức tạp, union + switch lớn có thể khiến logic quay trở lại một nơi.
- Nếu plugin bên ngoài tạo subclass runtime có contract mở, union khép kín có thể làm hệ thống kém mở rộng.
- TypeScript union không tự validate dữ liệu JSON runtime.
- Khi thay public API, việc đổi instance class sang object literal có thể ảnh hưởng serialization và consumer đang dùng method/prototype.

Do đó, union là **một lựa chọn sau khi đánh giá**, không phải đích bắt buộc của mọi phân cấp.

## 12. Mapper mới: giữ boundary, bỏ subclass chỉ chuyển tiếp

Thay vì ba mapper chỉ gọi constructor, ta có thể dùng một hàm có contract rõ:

~~~typescript
type LegacyDeliveryRow = Readonly<{
  order_id: unknown;
  delivery_type: unknown;
  destination_id: unknown;
}>;

function requireNonEmptyString(
  value: unknown,
  field: string
): string {
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error("Invalid " + field);
  }
  return value;
}

function mapDeliveryRow(row: LegacyDeliveryRow): DeliveryPlan {
  const orderId = requireNonEmptyString(
    row.order_id,
    "order_id"
  );
  const destinationId = requireNonEmptyString(
    row.destination_id,
    "destination_id"
  );

  switch (row.delivery_type) {
    case "STANDARD":
      return {
        kind: "STANDARD",
        orderId,
        addressId: destinationId
      };

    case "EXPRESS":
      return {
        kind: "EXPRESS",
        orderId,
        addressId: destinationId
      };

    case "PICKUP":
      return {
        kind: "PICKUP",
        orderId,
        storeId: destinationId
      };

    default:
      throw new Error("Unsupported delivery type");
  }
}
~~~

Bản mới **vẫn có switch** nhưng chỉ chịu một trách nhiệm: chuyển row cũ thành một plan hợp lệ. Nó không tạo executor, không gọi shipment và không trộn DI với parser.

**Lưu ý về TypeScript:** `LegacyDeliveryRow` ở đoạn mới dùng `unknown` để nhấn mạnh dữ liệu ngoài phải validate; `DeliveryPlan` và `DeliveryKind` theo định nghĩa từ phần trước. Các ví dụ “trước/sau” là **hai phiên bản thiết kế**, không biên dịch chung trong một file nếu khai báo trùng tên.

### 12.1. Vì sao giữ một switch có thể tốt hơn ba subclass?

Với ví dụ, ba phép map có cùng cơ chế đọc row và không có quy tắc độc lập. Một mapper duy nhất:

- Làm rõ tập discriminator được hỗ trợ.
- Có một nơi validate `order_id` và `destination_id`.
- Không cần `new XMapper()` theo từng case.
- Không phụ thuộc vào `instanceof` hay tên class.
- Tách schema DB khỏi execution.

Nhưng nếu mapping EXPRESS sử dụng một phiên bản JSON phức tạp hoặc xử lý ngoại lệ lịch sử, có thể vẫn giữ **function/module riêng cho từng version** và dùng dispatcher nhỏ. Mục tiêu không phải “chỉ còn một file”, mà là **không tạo nhiều lớp theo cặp khi không có trách nhiệm khác nhau**.

### 12.2. Không gộp mọi mapping khác miền vào MegaMapper

Một class `ApplicationMapper` xử lý user, order, payment, fulfillment, tax và notification có thể là **Large Class** mới. Chỉ gộp phần thật sự thuộc **cùng contract chuyển đổi**.

## 13. Phân biệt validation schema với validation nghiệp vụ

Trong ví dụ, `mapDeliveryRow` kiểm tra các field cơ bản. Nhưng nó **không nên tự quyết định**:

- Địa chỉ có nằm trong vùng giao EXPRESS được phục vụ không?
- Cửa hàng pickup có đang hoạt động không?
- Actor có quyền tạo shipment cho order này không?
- Đơn còn đủ hàng và chưa bị hủy không?
- Policy của tenant có cho phép service level này không?

Các quyết định đó có thể cần domain service, dữ liệu runtime hoặc quyền truy cập. Mapper chịu trách nhiệm **hiểu dữ liệu đầu vào và chuyển nghĩa**, còn use case/validator thích hợp chịu trách nhiệm **điều kiện nghiệp vụ tại thời điểm thực hiện**.

### 13.1. Thứ tự validation có thể ảnh hưởng lỗi hiển thị

Nếu bản cũ kiểm tra `delivery_type` trước `destination_id`, bản mới kiểm tra destination trước, với dữ liệu sai cả hai trường, error code có thể khác. Nếu client dựa vào mã lỗi hoặc thứ tự xác minh, đây là **thay đổi hành vi** cần ghi rõ và test.

### 13.2. Không bắt buộc phải “bảo toàn bug”

Một mapper cũ có thể đã cho phép `destination_id=""` và downstream lỗi ở gateway. Từ chối sớm hơn có thể là cải tiến đúng, nhưng đây là **sửa lỗi dữ liệu** ngoài refactoring thuần túy. Cần tách yêu cầu và regression tests tương ứng.

## 14. Cơ chế tạo đối tượng sau refactoring: chỉ tạo dependency khi cần

Nếu cả STANDARD và EXPRESS dùng cùng một port shipment và chỉ khác priority, có thể bỏ hai executor subclass và dùng **một ứng dụng thực thi plan**:

~~~typescript
class DeliveryExecutionService {
  constructor(
    private readonly shipments: ShipmentPort,
    private readonly pickups: PickupPort
  ) {}

  async execute(plan: DeliveryPlan): Promise<void> {
    switch (plan.kind) {
      case "STANDARD":
        return this.shipments.createShipment(
          plan.orderId,
          plan.addressId,
          "NORMAL"
        );

      case "EXPRESS":
        return this.shipments.createShipment(
          plan.orderId,
          plan.addressId,
          "FAST"
        );

      case "PICKUP":
        return this.pickups.schedulePickup(
          plan.orderId,
          plan.storeId
        );

      default:
        return assertNever(plan);
    }
  }
}
~~~

Đây là một **orchestrator nhỏ**, không phải lời khuyên đưa mọi business logic vào một class. Nếu executor tương ứng có nhiều thuật toán phức tạp, có thể tách `ShippingExecutionPolicy`, `PickupExecutionPolicy` hoặc Strategy theo trách nhiệm.

### 14.1. Những gì đã đơn giản hóa

- Không còn ba subclass chỉ để chọn priority/port.
- Không cần factory trả về một cặp `option/executor` và đảm bảo đúng runtime type.
- Mapper là hàm thuần, execution là lệnh có side effect.
- Một plan mang đủ dữ liệu cho nhánh cụ thể.
- Khi thêm một loại giao, TypeScript có thể buộc xử lý case mới ở executor.

### 14.2. Những gì vẫn chưa được giải quyết

- Tạo shipment có thể ghi ở hệ thống bên ngoài và thất bại sau timeout.
- Hai worker có thể cùng thực thi một plan.
- Chưa có transaction/outbox/idempotency.
- Quyền truy cập phải được kiểm tra tại boundary command.
- Tên `execute` không đảm bảo giao hàng đã hoàn tất.

Refactoring cấu trúc không tự sửa tính nhất quán xuyên hệ thống. Nếu thay cả workflow, phải có thiết kế và test riêng.

### 14.3. Khi một switch điều phối là hợp lệ

Một switch khép kín theo `kind` không tự là **Repeated Conditionals** xấu. Nó có thể là nơi duy nhất thực hiện phân phối có trách nhiệm. Số lượng case ít và rõ ràng có thể dễ đọc hơn một hệ thống registry/subclass không cần thiết.

## 15. Nếu cần Strategy, hãy tổ chức theo cùng một năng lực

Giả sử EXPRESS có logic riêng để đặt slot, gọi nhà vận chuyển, kiểm tra SLA; PICKUP cần giữ chỗ cửa hàng. Khi đó một Strategy có hợp đồng **fulfillment execution** có thể phù hợp:

~~~typescript
type ExecutionContext = Readonly<{
  requestId: string;
  idempotencyKey: string;
}>;

interface FulfillmentHandler {
  supports(kind: DeliveryKind): boolean;
  execute(
    plan: DeliveryPlan,
    context: ExecutionContext
  ): Promise<void>;
}
~~~

Tuy nhiên, contract trên rộng: implementation có thể nhận plan không hỗ trợ rồi ném lỗi. Để không **giả đa hình**, cần dispatcher kiểm tra capability, hoặc dùng interface/registry được type hóa theo từng plan.

### 15.1. Tránh method `execute` nhận loại không hỗ trợ

~~~typescript
class ExpressOnlyHandler implements FulfillmentHandler {
  supports(kind: DeliveryKind): boolean {
    return kind === "EXPRESS";
  }

  async execute(
    plan: DeliveryPlan,
    context: ExecutionContext
  ): Promise<void> {
    if (plan.kind !== "EXPRESS") {
      throw new Error("Unsupported plan for Express handler");
    }

    // Thực thi với dependency đã inject.
    void context;
  }
}
~~~

Đây là một cách hỗ trợ năng lực có điều kiện nhưng không phải luôn lý tưởng. Nếu registry biết chính xác type nào ứng với handler nào, có thể thiết kế interface generic hoặc bảng hàm có kiểu để tránh phải kiểm tra tại nhiều nơi.

### 15.2. Typed registry cho ba kind khép kín

~~~typescript
type PlanFor<K extends DeliveryKind> =
  Extract<DeliveryPlan, { kind: K }>;

type ExecutionHandlers = {
  [K in DeliveryKind]:
    (plan: PlanFor<K>) => Promise<void>;
};

function buildExecutionHandlers(
  shipments: ShipmentPort,
  pickups: PickupPort
): ExecutionHandlers {
  return {
    STANDARD: plan => shipments.createShipment(
      plan.orderId,
      plan.addressId,
      "NORMAL"
    ),
    EXPRESS: plan => shipments.createShipment(
      plan.orderId,
      plan.addressId,
      "FAST"
    ),
    PICKUP: plan => pickups.schedulePickup(
      plan.orderId,
      plan.storeId
    )
  };
}
~~~

Registry này dùng cùng một type map với `DeliveryPlan`. Nếu thêm một kind vào union, compiler có thể báo thiếu key. Khi gọi handler từ plan union, có thể cần một dispatcher `switch` để giữ TypeScript thu hẹp đúng cặp plan/handler.

### 15.3. Dispatcher giữ tương quan type

~~~typescript
async function runByRegistry(
  plan: DeliveryPlan,
  handlers: ExecutionHandlers
): Promise<void> {
  switch (plan.kind) {
    case "STANDARD":
      return handlers.STANDARD(plan);
    case "EXPRESS":
      return handlers.EXPRESS(plan);
    case "PICKUP":
      return handlers.PICKUP(plan);
    default:
      return assertNever(plan);
  }
}
~~~

Đây là **một switch ranh giới** chứ không phải ba phân cấp cùng tên. Đừng dùng ép kiểu `as any` để làm registry “trông chung hơn” nếu sẽ mất mối tương quan giữa payload và handler.

### 15.4. Có nên tạo class handler riêng?

Có, khi mỗi handler có **dependency và quy tắc riêng phức tạp**, được kiểm thử độc lập, version hoặc lifecycle khác. Không, khi mọi handler chỉ gọi đúng một phương thức với hằng số priority.

## 16. Factory không nhất thiết bị xóa: giữ composition root

Sau refactoring, ta vẫn có thể tạo executor ở một nơi:

~~~typescript
function createDeliveryExecutionService(
  shipments: ShipmentPort,
  pickups: PickupPort
): DeliveryExecutionService {
  return new DeliveryExecutionService(
    shipments,
    pickups
  );
}
~~~

Đây là factory function đơn giản để lắp dependency. Nó không cần biết tên constructor model hay tạo mapper subclass. Trong ứng dụng lớn, composition root có thể tạo client, pool, retry policy và các adapter với vòng đời đúng.

### 16.1. Singleton và request scope

Một `DeliveryExecutionService` không giữ `currentOrderId` có thể được dùng chung nếu ports đáp ứng contract an toàn đồng thời. Nhưng nếu factory tạo:

~~~typescript
class UnsafeDeliveryExecutor {
  currentOrderId: string | null = null;
}
~~~

và dùng một instance toàn process, request A có thể bị request B ghi đè trạng thái. Không được nhầm **dùng chung dependency stateless** với **dùng chung mutable request state**.

### 16.2. DI container không nên đi vào domain

Một domain object không nên tự gọi:

~~~typescript
// Anti-pattern minh họa:
const service = GlobalContainer.get("deliveryExecutor");
~~~

nếu việc đó làm nó phụ thuộc vào runtime registry bên ngoài. Đặt resolution ở composition root; truyền dependency qua constructor/input tương ứng.

### 16.3. Khi factory phải biết version

Nếu API v1 và v2 có serializer hoặc adapter khác nhau, factory có thể chọn implementation theo version. Điều này có thể **đúng trách nhiệm của boundary**. Chỉ cần bảo đảm version selection được test và không lan vào mọi domain class.

## 17. Bảng quyết định: giữ, gộp hay tách phân cấp?

| Tình huống được kiểm chứng | Ứng viên hợp lý | Điều phải bảo vệ |
| --- | --- | --- |
| Subclass chỉ giữ một vài field | **Replace Subclass with Fields** / discriminated union | Bất biến, serialization, consumer |
| Mapper subclass chỉ copy field | Một mapper/factory function | Runtime validation, lỗi, schema |
| Mapper có logic provider/version riêng | Giữ adapter hoặc versioned mapper | Compatibility, units, error mapping |
| Hai executor khác nhau chỉ ở hằng số | Một service nhận plan + policy | Thứ tự side effect, test |
| Executor có thuật toán/dependency riêng | Strategy/handler theo năng lực | LSP, capability, DI |
| Abstract Factory lắp một product family thực | Có thể **giữ factory** | Cặp version/contract phải tương thích |
| Factory chỉ lặp switch theo class name | Gom dispatch hoặc registry typed | Unknown kind, missing registration |
| Plugin thêm subclass ở runtime | Extension registry có validation | Plugin identity, compatibility, security |
| ORM cần class discriminator | Giữ persistence inheritance trong boundary | Migration và rehydration |
| DTO công khai phân cấp theo subtype | Có thể giữ API schema, map sang domain đơn giản hơn | Consumer versioning |
| One-off refactoring chỉ để bớt class | Có thể **không sửa** | Lợi ích phải lớn hơn rủi ro |

Không bắt buộc chuyển tất cả thành union hoặc tất cả thành Strategy. Một kết quả cân bằng có thể là: **domain dùng union, adapter theo version được giữ, composition root vẫn tạo handler riêng phức tạp**.

## 18. Contract test trước và sau: bảo vệ mapping

Trước khi xóa mapper subclass, hãy viết test cho những đặc tính mà consumer đang dựa vào.

### 18.1. Test ánh xạ cơ bản

~~~typescript
describe("mapDeliveryRow", () => {
  it.each([
    ["STANDARD", "address-1", {
      kind: "STANDARD",
      orderId: "order-1",
      addressId: "address-1"
    }],
    ["EXPRESS", "address-2", {
      kind: "EXPRESS",
      orderId: "order-1",
      addressId: "address-2"
    }],
    ["PICKUP", "store-1", {
      kind: "PICKUP",
      orderId: "order-1",
      storeId: "store-1"
    }]
  ] as const)(
    "maps %s to the intended plan",
    (deliveryType, destinationId, expected) => {
      expect(mapDeliveryRow({
        order_id: "order-1",
        delivery_type: deliveryType,
        destination_id: destinationId
      })).toEqual(expected);
    }
  );
});
~~~

Test xác minh **ý nghĩa destination theo kind**. Nó không chứng minh source database hợp lệ, nhưng giúp nhận ra khi refactor vô tình map pickup store thành shipping address.

### 18.2. Test discriminator không hỗ trợ

~~~typescript
it("rejects unknown delivery type", () => {
  expect(() => mapDeliveryRow({
    order_id: "order-2",
    delivery_type: "TELEPORT",
    destination_id: "somewhere"
  })).toThrow("Unsupported delivery type");
});
~~~

Đừng dùng `default: STANDARD` để “chống lỗi”, vì dữ liệu không hợp lệ có thể tạo shipment sai phương án. Với JSON chưa được validate, enum compile-time **không bảo vệ runtime**.

### 18.3. Test dữ liệu thiếu

~~~typescript
it("rejects missing destination", () => {
  expect(() => mapDeliveryRow({
    order_id: "order-3",
    delivery_type: "PICKUP",
    destination_id: ""
  })).toThrow("Invalid destination_id");
});

it("rejects missing order identity", () => {
  expect(() => mapDeliveryRow({
    order_id: null,
    delivery_type: "STANDARD",
    destination_id: "address-1"
  })).toThrow("Invalid order_id");
});
~~~

Nếu legacy data cho phép `destination_id` rỗng trong một trường hợp lịch sử, cần **versioned mapper** có contract riêng thay vì âm thầm gộp tất cả rồi làm dữ liệu cũ không đọc được.

## 19. Test cơ chế tạo và thực thi sau khi tách

### 19.1. Đúng port và tham số theo kind

~~~typescript
describe("DeliveryExecutionService", () => {
  const createShipment = jest.fn()
    .mockResolvedValue(undefined);
  const schedulePickup = jest.fn()
    .mockResolvedValue(undefined);

  beforeEach(() => {
    createShipment.mockClear();
    schedulePickup.mockClear();
  });

  const service = new DeliveryExecutionService(
    { createShipment },
    { schedulePickup }
  );

  it("sends STANDARD through shipment NORMAL", async () => {
    await service.execute({
      kind: "STANDARD",
      orderId: "order-1",
      addressId: "address-1"
    });

    expect(createShipment).toHaveBeenCalledWith(
      "order-1",
      "address-1",
      "NORMAL"
    );
    expect(schedulePickup).not.toHaveBeenCalled();
  });

  it("sends EXPRESS through shipment FAST", async () => {
    await service.execute({
      kind: "EXPRESS",
      orderId: "order-2",
      addressId: "address-2"
    });

    expect(createShipment).toHaveBeenCalledWith(
      "order-2",
      "address-2",
      "FAST"
    );
    expect(schedulePickup).not.toHaveBeenCalled();
  });

  it("schedules PICKUP without creating shipment", async () => {
    await service.execute({
      kind: "PICKUP",
      orderId: "order-3",
      storeId: "store-1"
    });

    expect(schedulePickup).toHaveBeenCalledWith(
      "order-3",
      "store-1"
    );
    expect(createShipment).not.toHaveBeenCalled();
  });
});
~~~

Những test này bảo vệ **route gọi port**, không chứng minh một lệnh ghi thực sự chống trùng. Trong production, adapter cần contract và integration tests với storage/provider.

### 19.2. Test không side effect khi mapping lỗi

~~~typescript
it("does not execute anything for an invalid row", async () => {
  const shipments = {
    createShipment: jest.fn().mockResolvedValue(undefined)
  };
  const pickups = {
    schedulePickup: jest.fn().mockResolvedValue(undefined)
  };

  expect(() => mapDeliveryRow({
    order_id: "order-4",
    delivery_type: "UNKNOWN",
    destination_id: "address-4"
  })).toThrow("Unsupported delivery type");

  expect(shipments.createShipment).not.toHaveBeenCalled();
  expect(pickups.schedulePickup).not.toHaveBeenCalled();
});
~~~

Test chỉ cho thấy đoạn mã này không gọi port trong test; quy trình ứng dụng thật phải **map và validate xong trước khi thực thi**. Nếu bất kỳ constructor/mapper nào gọi network, phải có test side effect riêng.

## 20. Test factory và registry: thiếu một biến thể phải phát hiện sớm

Khi chuyển từ `switch` sang registry, một rủi ro mới là **quên đăng ký implementation**.

### 20.1. Bảng typed có thể kiểm tra compile-time

~~~typescript
type DeliveryHandlerKeys = {
  [K in DeliveryKind]: string;
};

const handlerNames: DeliveryHandlerKeys = {
  STANDARD: "standard-shipment",
  EXPRESS: "express-shipment",
  PICKUP: "store-pickup"
};
~~~

Khi thêm `SAME_DAY` vào `DeliveryPlan`, TypeScript có thể báo thiếu key nếu file được typecheck. Tuy nhiên, kết nối runtime của DI container/dynamic plugin vẫn cần **startup validation**.

### 20.2. Startup validation với plugin registry

~~~typescript
type HandlerRegistry = ReadonlyMap<
  DeliveryKind,
  (plan: DeliveryPlan) => Promise<void>
>;

function assertRegistryCoverage(
  registry: HandlerRegistry,
  supported: readonly DeliveryKind[]
): void {
  for (const kind of supported) {
    if (!registry.has(kind)) {
      throw new Error("Missing handler: " + kind);
    }
  }
}
~~~

Registry runtime type rộng ở ví dụ này; khi caller lấy handler bằng `kind`, implementation cần bảo đảm handler nhận đúng plan. Một dispatcher có `switch` typed hoặc factory adapter giữ invariant đó có thể đáng dùng hơn ép kiểu.

### 20.3. Không trộn config lỗi với trạng thái không có nghiệp vụ

“Chưa đăng ký handler EXPRESS” là **lỗi cấu hình**, khác với “khách không chọn EXPRESS”. Đừng tự fallback về STANDARD khi thiếu registration nếu có thể tạo đơn giao sai SLA.

## 21. Test mapping nhiều phiên bản dữ liệu

Một lý do mạnh để **giữ mapper lớp hoặc module riêng** là hỗ trợ bản ghi cũ.

Giả sử dữ liệu mới có:

~~~json
{
  "schema_version": 2,
  "order_id": "order-5",
  "delivery_kind": "PICKUP",
  "pickup_store_id": "store-9"
}
~~~

Trong khi schema v1 có `delivery_type` và `destination_id`. Nếu xóa mapper v1, replay dữ liệu cũ có thể lỗi hoặc bị hiểu sai.

### 21.1. Decoder phân biệt version

~~~typescript
type VersionedRow = Readonly<{
  schema_version: unknown;
  order_id?: unknown;
  delivery_type?: unknown;
  destination_id?: unknown;
  delivery_kind?: unknown;
  pickup_store_id?: unknown;
}>;

function decodeDeliveryRow(row: VersionedRow): DeliveryPlan {
  switch (row.schema_version) {
    case 1:
      return mapDeliveryRow({
        order_id: row.order_id,
        delivery_type: row.delivery_type,
        destination_id: row.destination_id
      });

    case 2:
      if (row.delivery_kind !== "PICKUP") {
        throw new Error("Unsupported v2 example kind");
      }
      return {
        kind: "PICKUP",
        orderId: requireNonEmptyString(
          row.order_id, "order_id"
        ),
        storeId: requireNonEmptyString(
          row.pickup_store_id, "pickup_store_id"
        )
      };

    default:
      throw new Error("Unsupported schema version");
  }
}
~~~

Đoạn này minh họa **v2 chỉ hỗ trợ PICKUP trong ví dụ**, không phải decoder đầy đủ cho sản phẩm. Trong code thật phải map tất cả kind được cam kết theo từng version và test contract; không thể coi `STANDARD/EXPRESS` v2 là không hỗ trợ nếu API thực tế cam kết chúng.

### 21.2. Không dùng phiên bản schema để suy chính sách hiện tại

Một đơn đã chốt có thể cần giữ phí, SLA hoặc carrier theo snapshot tại lúc tạo. `schema_version` giải thích **cách đọc record**, không tự nói **rule nghiệp vụ nào có hiệu lực**. Có thể cần `policy_version`, timestamps và dữ liệu lịch sử.

### 21.3. Cần migration trước khi xóa parser cũ

Đừng xóa mapper v1 chỉ vì database production hiện đang ghi v2. Queue, archive, backup, event replay và client offline có thể vẫn gửi v1. Hãy xác minh **đường đọc lịch sử và thời hạn hỗ trợ** trước khi loại bỏ.

## 22. Hỗ trợ plugin và loại mở rộng runtime

Một ứng dụng plugin có thể cho phép bên ngoài thêm `DeliveryOption` mới lúc runtime. Nếu đó là yêu cầu thật, một union khép kín cần cập nhật code khi thêm kind có thể không phù hợp.

### 22.1. Các câu hỏi trước khi collapse hierarchy

- Subclass được cung cấp bởi ai? Chỉ code nội bộ hay plugin của đối tác?
- Có reflective constructor lookup hoặc decorator metadata không?
- Class/prototype có được serialize không, hoặc chỉ lưu JSON?
- Có API cho plugin đăng ký mapper và handler theo version không?
- Một plugin có phải đăng ký cả hai để hợp lệ không?
- Có cơ chế chống trùng kind, giới hạn quyền và kiểm soát mã plugin không?
- Có dependency theo request hoặc container scope riêng không?
- Khi plugin bị gỡ, dữ liệu lịch sử của kind đó được xử lý ra sao?

Nếu có plugin thực sự, registry/factory có thể **là một contract mở rộng có chủ đích**, không phải lớp thừa. Nhưng nên thiết kế registration theo **capability và contract**, tránh bắt plugin tạo ba subclass có tên ghép chuỗi chỉ để hệ thống nhận diện.

### 22.2. Factory có thể xác minh registration thay vì class-name convention

Một plugin có thể khai báo:

~~~typescript
type DeliveryPluginDescriptor = Readonly<{
  kind: string;
  schemaVersions: readonly number[];
  supportsExecution: boolean;
}>;
~~~

Descriptor là ví dụ sơ lược. Một hệ thống thật cần kiểm tra chữ ký/plugin identity, version, dependency, quyền và conflict. **Không cấp quyền thực thi tùy ý chỉ vì plugin tự khai `supportsExecution: true`**.

## 23. Đừng đánh mất domain invariant vì bỏ inheritance

Một subclass có thể bảo vệ bất biến trong constructor:

~~~typescript
class TimeSlotDelivery {
  constructor(
    public readonly orderId: string,
    public readonly slotStartEpochMs: number,
    public readonly slotEndEpochMs: number
  ) {
    if (
      !Number.isFinite(slotStartEpochMs) ||
      !Number.isFinite(slotEndEpochMs) ||
      slotStartEpochMs >= slotEndEpochMs
    ) {
      throw new Error("Invalid delivery slot");
    }
  }
}
~~~

Nếu collapse thành một object literal `{kind:"SAME_DAY",start,end}`, bất kỳ caller nào cũng có thể tạo dữ liệu sai bằng runtime input nếu không đi qua validator.

Một hướng đúng là giữ **constructor/factory function có validation**:

~~~typescript
type TimeSlotPlan = Readonly<{
  kind: "SAME_DAY";
  orderId: string;
  slotStartEpochMs: number;
  slotEndEpochMs: number;
}>;

function createTimeSlotPlan(
  orderId: string,
  start: number,
  end: number
): TimeSlotPlan {
  if (
    !Number.isFinite(start) ||
    !Number.isFinite(end) ||
    start >= end
  ) {
    throw new Error("Invalid delivery slot");
  }
  return {
    kind: "SAME_DAY",
    orderId,
    slotStartEpochMs: start,
    slotEndEpochMs: end
  };
}
~~~

**Không phải mọi object nên là mutable DTO.** Khi thay kế thừa bằng union/composition, quy tắc tạo object hợp lệ phải tiếp tục được bảo vệ tại các boundary thích hợp.

## 24. Constructor, ORM và framework metadata: rủi ro khi thay class

Một số framework dựa vào:

- `instanceof` và prototype.
- Decorator/annotation metadata trên subclass.
- Class transformer hoặc serialization discriminator.
- ORM single-table/joined inheritance.
- Dependency injection token là class constructor.
- Reflection/dynamic import theo tên.
- Mapping event type ↔ class name.
- Plugin API cung cấp constructor.

Nếu đổi một subclass thành object literal, những phần này **có thể ngừng hoạt động dù unit test domain vẫn xanh**.

### 24.1. Phân biệt domain refactoring với persistence migration

Có thể giữ class inheritance **chỉ trong persistence adapter** để tương thích ORM, đồng thời chuyển sang domain plan union khi đọc. Đây là một kết quả hợp lý nếu domain không cần biết ORM.

### 24.2. Kiểm tra nơi tạo object

Không chỉ tìm `new StandardDeliveryOption`. Cần xem factory, deserialize, ORM hydration, DI configuration, job serializer và những nơi dùng `instanceof`. Một class không có lời gọi `new` trực tiếp trong repo vẫn có thể do framework tạo.

### 24.3. Không sửa schema công khai ngoài phạm vi

Một API v1 có thể trả `delivery_type` và `destination_id`. Domain có thể chuyển sang `kind` và `addressId/storeId` mà **không bắt client v1 đổi ngay**: adapter/DTO giữ contract tương thích khi cần.

## 25. Thứ tự thay đổi và side effect: tách mapper không phải thay workflow

Factory cũ có thể vừa tạo executor vừa gọi một command. Khi refactor, hãy phân biệt:

1. **Lập plan/khởi tạo object** (không ghi nghiệp vụ).
2. **Kiểm tra quyền và hợp lệ** theo trạng thái mới nhất.
3. **Ghi đơn hoặc intent** trong transaction.
4. **Gọi provider/worker** theo workflow.
5. **Xử lý retry, timeout và idempotency**.

Đổi từ factory cũ sang `DeliveryExecutionService` có thể không đổi mục tiêu, nhưng nếu đồng thời chuyển từ xử lý tuần tự sang `Promise.all` hoặc từ đồng bộ sang async worker thì **thứ tự và failure behavior đã đổi**.

### 25.1. Timeout sau commit không phải “chưa thực hiện”

Nếu `createShipment` timeout, provider có thể đã tạo vận đơn. Không tự thử lại với một `orderId` khác hoặc tạo lệnh mới không idempotent. Thiết kế command cần request/operation ID ổn định và cơ chế đối soát.

### 25.2. Test unit không bảo đảm transaction phân tán

Một mock `createShipment` xanh chỉ chứng minh dispatcher chọn đúng port. Tính đúng khi worker trùng, crash, network timeout và DB conflict cần integration/reliability tests ở boundary thật.

## 26. Khi nào nên giữ phân cấp hiện tại?

Có những trường hợp một phân cấp đi kèm mapper/factory có thể là **thiết kế hợp lý**:

1. **Biến thể có hành vi phức tạp thực sự** và được bảo vệ bằng interface chung ổn định.
2. **Mapper thuộc contract ngoài độc lập**, ví dụ provider hoặc schema version phức tạp.
3. **Abstract Factory tạo product family tương thích**, có bất biến version/thị trường.
4. **Plugin runtime** cần đăng ký implementation mà không biên dịch lại lõi.
5. **ORM/serializer** đang cam kết subtype, và migration cost chưa được biện minh.
6. **Different ownership:** đội domain và đội integration có thể đổi độc lập qua port.
7. **Không có thay đổi lan rộng không cần thiết**, code dễ đọc và test ổn định.

Không phải mọi hệ kế thừa tồn tại lâu đều sai. Nếu loại mới ít xuất hiện và mỗi lớp có ranh giới đúng, công sức collapse có thể không đáng so với rủi ro migration.

### 26.1. Khi nào đáng ưu tiên refactor?

- Mỗi subclass mới luôn kéo theo một mapper subclass rỗng, executor subclass copy gần hết code và nhiều switch.
- Cùng một thay đổi schema buộc sửa cả domain và executor.
- Có nhiều `instanceof` hoặc ép kiểu để ghép class theo tên.
- Tồn tại class chỉ forward tới class khác, không bảo vệ contract hay bất biến.
- Factory mang logic business, I/O, config và serialization trong một **Long Method/Large Class**.
- Các lỗi runtime “wrong mapper/wrong executor” lặp lại khi thêm biến thể.
- Test phải dựng ba phân cấp chỉ để kiểm tra một phép tính đơn giản.

Trong các trường hợp này, **bằng chứng thay đổi lan rộng** mạnh hơn việc chỉ thấy nhiều subclass.

## 27. Liên hệ với các code smell khác

| Code smell | Có thể xuất hiện cùng phân cấp song song | Cách kiểm chứng |
| --- | --- | --- |
| **Long Method** | Factory vừa parse, validate, tạo mapper, tạo executor, ghi DB | Có bao nhiêu trách nhiệm và side effect trong factory? |
| **Large Class** | `DeliveryManagerFactory` biết mọi provider, policy, serializer và worker | Có lý do thay đổi độc lập và dependency dư? |
| **Duplicate Code** | Standard/Express mapper hoặc executor sao chép gần hết | Tri thức thật sự chung hay chỉ giống cú pháp? |
| **Feature Envy** | Factory đọc sâu field của domain/DTO để quyết định thay chủ sở hữu | Điều kiện thuộc mapper, domain policy hay use case? |
| **Shotgun Surgery** | Thêm một loại giao hoặc đổi field kéo theo nhiều class không cần | Những nơi nào đổi vì contract thật vs cặp class hình thức? |
| **Parallel Inheritance Hierarchies** | Mỗi biến thể kéo theo nhiều subclass tương ứng | Có buộc đồng bộ 1:1 không? |
| **Inappropriate Inheritance** | Subclass chỉ giữ data hoặc override method trống | Có quan hệ is-a và LSP đúng không? |
| **Repeated Conditionals** | Nhiều factory/mapper/executor lặp cùng `switch(kind)` | Có thể gom nơi dispatch mà không gom mọi trách nhiệm? |
| **Middle Man** | Mapper subclass chỉ gọi constructor hoặc factory chuyển tiếp | Tầng trung gian có bảo vệ contract không? |
| **Global Data** | Registry singleton giữ mutable `currentOrder` | Scope có phù hợp không? |

### 27.1. “Ít class hơn” không tự giảm Shotgun Surgery

Nếu xóa mọi subclass và đặt toàn bộ logic vào một file `DeliveryEverything.ts` dài hàng nghìn dòng, mỗi ticket vẫn phải sửa nó. Số class giảm nhưng **trách nhiệm trộn** và rủi ro regression có thể tăng.

### 27.2. Một bảng registry không tự sửa Duplicate Code

Nếu các function handler vẫn copy quy tắc cùng một mức phí ở ba nơi, đổi factory sang Map không làm giảm duplicate knowledge. Xem chính sách và version để chia sẻ phần thật sự chung.

### 27.3. Inheritance có thể bị thay bằng composition có kiểm soát

Nếu Standard và Express khác một `priority`, có thể dùng cùng `ShipmentPort` với một plan mang priority. Nếu khác cả workflow và contract, Strategy riêng có thể vẫn chính đáng. Không có quy tắc “composition luôn thắng inheritance”.

## 28. Thước đo và bằng chứng trước khi quyết định

| Tín hiệu | Câu hỏi có ích | Giới hạn |
| --- | --- | --- |
| Số cặp subclass tương ứng | Có quan hệ 1:1 bắt buộc không? | Cặp class có thể do contract ngoài |
| Thay một kind phải thêm bao nhiêu lớp | Có chi phí mở rộng lặp không? | Tính năng mới có thể cần nhiều module |
| % code giống nhau giữa mapper | Mapper có chỉ forward không? | Logic copy có thể khác version/owner |
| `instanceof`/cast tại factory | Type pairing có dễ sai runtime không? | Một số framework yêu cầu runtime type |
| Nơi dùng `switch(kind)` | Discriminator có bị phân tán không? | Các policy khác trách nhiệm vẫn có thể cùng kind |
| Số registration runtime phải sửa | Có điểm quên đăng ký không? | Plugin registry có thể là contract |
| Test cần mock bao nhiêu lớp | Abstraction có làm test cồng kềnh không? | Integration test cần graph thật |
| Bug sai factory/mapper | Có rủi ro mismatch thật không? | Không mọi bug do inheritance |
| Change coupling domain↔adapter | Boundary có giữ được thay đổi cục bộ không? | Thay public contract có thể cần sửa nhiều |
| Churn của factory | Factory có nhiều lý do thay đổi không? | Composition root đổi thường xuyên chưa chắc xấu |
| Latency/resource allocations | Tạo object có chi phí runtime đáng kể không? | Tối ưu allocation không tự tăng maintainability |
| Tỷ lệ regression sau thêm kind | Test/contract thiếu ở đâu? | Cần phân tích nguyên nhân, không chỉ số lỗi |

Một phiếu chẩn đoán nên ghi **ticket và hậu quả quan sát được**:

| Trường | Ví dụ |
| --- | --- |
| Ticket | Thêm `SAME_DAY` |
| Phân cấp đang tồn tại | DeliveryOption, Mapper, Executor |
| Điều phải đổi vì nghiệp vụ | Plan mới, điều kiện vùng/SLA, port fulfillment |
| Điều có thể thừa | Mapper chỉ copy field, executor chỉ đổi priority |
| Factory hiện quản lý gì? | Chỉ switch/create, không quản lý scope phức tạp |
| Rủi ro khi bỏ | Serializer dùng instanceof? ORM discriminator? |
| Refactoring ứng viên | Plan union + mapper hẹp + execution service |
| Điều cần giữ | Error codes, payload, thứ tự side effect, public DTO |
| Test cần | Map old/new, unknown kind, đúng port, retry/transaction |
| Kết luận tạm | Đơn giản hóa cặp class hình thức; giữ adapter/versioned reader |

## 29. Quy trình refactoring an toàn từng bước

### Bước 1 — Chọn một thay đổi thật và lập bản đồ

Chọn ticket như “thêm SAME_DAY” hoặc “đổi schema destination”. Tìm các cặp subclass, factory, registry, mapper, serializer và consumer liên quan. Không bắt đầu bằng mục tiêu “xóa mọi extends”.

### Bước 2 — Ghi rõ contract hiện có

Cần giữ input/output, message/error code, serializer, version, thứ tự side effect, capability và quyền. Nếu code cũ có bug, tách phần sửa bug với phần đổi cấu trúc để review được.

### Bước 3 — Đánh giá mapper theo từng nhóm trách nhiệm

Phân loại mapper chỉ chuyển tiếp, adapter version, semantic mapper, projection và mapper có I/O. Chỉ gộp nơi **thực sự chung một contract**; giữ boundary schema/validation.

### Bước 4 — Đánh giá factory theo lifecycle và cấu hình

Xác định nơi tạo client/pool/transaction, request scope, plugin, DI token, factory caching và registration. Không xóa một composition root có giá trị chỉ vì tên `Factory` xuất hiện ở nhiều nơi.

### Bước 5 — Thêm characterization tests

Kiểm tra mọi kind, unknown kind, missing field, đúng đối tác/priority, behavior của failure, input không bị mutate và lỗi mapping. Xem test serializer, ORM, plugin, event replay nếu có.

### Bước 6 — Chuyển một phần ít rủi ro trước

Có thể bắt đầu từ **mapper thuần** của Standard/Express, trả `DeliveryPlan` mà chưa đổi workflow. Giữ adapter tương thích cho consumer cũ nếu cần.

### Bước 7 — Tách side effect khỏi creation

Sau khi plan ổn, đưa execution qua port/application use case có contract rõ. Không đổi thứ tự transaction, retry hay thời điểm ghi khi chưa có yêu cầu riêng.

### Bước 8 — Chuyển factory sang wiring đơn giản khi phù hợp

Thay factory tạo cặp class theo subtype bằng composition root tạo service/handler và mapper. Nếu dùng registry, kiểm tra đầy đủ kind khi startup và tránh lookup theo tên từ input tự do.

### Bước 9 — Chuyển caller và bảo vệ compatibility

UI, controller, batch, worker, serialization và API contract có thể đang dùng class cũ. Chuyển từng nơi; nếu public SDK hoặc plugin, cần version/deprecation plan.

### Bước 10 — Xóa lớp không còn trách nhiệm

Chỉ xóa các subclass/mapper/factory cũ khi không còn consumer và dữ liệu lịch sử cần chúng; không tự coi tìm kiếm `new` không ra kết quả là bằng chứng đầy đủ.

### Bước 11 — Đọc diff, đo lại tác động

Kiểm tra một thay đổi column chỉ chạm mapper; một thay đổi priority chỉ chạm fulfillment; thêm kind không quên registry. Đánh giá lợi ích bằng **rõ trách nhiệm và ít sửa đồng bộ không cần**, không chỉ số class còn lại.

## 30. Các sai lầm thường gặp

### Sai lầm 1 — Gắn nhãn smell chỉ vì tên lớp thành cặp

`XOption` và `XMapper` có thể cùng tồn tại vì persistence contract. Phải đọc trách nhiệm và lý do thay đổi thực tế.

### Sai lầm 2 — Xóa mapper và cho domain parse thẳng DB JSON

Có thể làm schema ngoài lan tới entity, mất validation/versioning. Gộp class chỉ chuyển tiếp nhưng **giữ mapping boundary**.

### Sai lầm 3 — Bỏ factory mà không kiểm tra dependency lifecycle

Factory có thể tạo singleton stateless, request scope, transaction, client pool hoặc plugin wiring. Không thay bằng `new` rải rác ở mọi caller nếu điều đó gây sai vòng đời.

### Sai lầm 4 — Thay toàn bộ kế thừa bằng một God Switch

Một `DeliveryEverythingService` dài chứa mapping, pricing, warehouse, shipping, notification không tốt hơn ba class nhỏ có ranh giới rõ.

### Sai lầm 5 — Registry dùng tên class dựng từ string tự do

Dễ quên validation, type pairing và quyền thực thi. Dùng whitelist/capability và startup checks có hợp đồng.

### Sai lầm 6 — Dùng `any` để “gom” type khác nhau

`const handlers: Record<string, any>` có thể che mismatch giữa plan và executor. Dùng discriminated union hoặc interface typed với validation runtime.

### Sai lầm 7 — Bỏ qua `instanceof`, serializer và ORM

Object literal không giữ prototype. Refactor domain có thể làm hydration, dynamic import hoặc plugin không hoạt động. Cần inventory consumer và contract test.

### Sai lầm 8 — Gộp mapper v1/v2 rồi làm mất dữ liệu lịch sử

Một schema version khác có thể cần logic riêng. Đừng bỏ parser cũ khi event replay/backup còn dùng.

### Sai lầm 9 — Đổi thứ tự side effect trong lúc rút gọn factory

Một bước tạo shipment trước khi save có failure behavior khác với ghi intent rồi worker xử lý. Đây là thay đổi kiến trúc, không phải dọn phân cấp thuần.

### Sai lầm 10 — Thêm kind mới nhưng fallback sang STANDARD

Nếu thiếu registration, tạo shipment sai SLA. Hãy báo unsupported/configuration error theo contract; không ngầm đổi loại giao.

### Sai lầm 11 — Tạo Strategy cho mỗi hằng số

Nếu hai executor chỉ khác `"NORMAL"`/`"FAST"`, một port nhận priority có thể rõ hơn ba class + registry. Chọn Strategy khi thuật toán/dependency thực sự khác.

### Sai lầm 12 — Cho mapper tạo resource hoặc gọi API

Mapping từ row sang plan lý tưởng là bước xác định dữ liệu và validation. Nếu mapper có I/O, phải nêu rõ contract và test; không để việc đọc record vô tình đặt vận đơn.

### Sai lầm 13 — Đưa mutable current request vào singleton mới

Registry/service dùng chung có thể hợp lệ nhưng không được giữ `currentTenant`/`currentOrder` mutable process-wide. Truyền dữ liệu theo từng request/command.

### Sai lầm 14 — Dùng số file đổi làm bằng chứng duy nhất

Thêm loại giao mới có thể thật sự cần sửa fulfillment, API, tài liệu và policy. Phân biệt **thay đổi hợp đồng thật** với **thay đổi duy trì lớp hình thức**.

### Sai lầm 15 — Bỏ test mapper vì “chỉ copy field”

Một bản copy sai `destination_id` có thể tạo shipment tới địa chỉ sai. Test case chính, dữ liệu rỗng, unknown kind và version vẫn cần có.

### Sai lầm 16 — Xóa API/constructor cũ ngay khi đổi design

Consumer ngoài repo, job, plugin và dữ liệu lịch sử có thể vẫn sử dụng. Cần deprecation, adapter tương thích và xác minh trước khi gỡ.

## 31. Bài tập thực hành

### Bài A — Ba phân cấp đi theo cặp

Mỗi lần thêm `DeliveryOption` phải thêm `DeliveryMapper`, `DeliveryExecutor` và sửa một factory. Tất cả mapper chỉ copy 2–3 field.

**Gợi ý:** Đáng điều tra Parallel Inheritance Hierarchies. Có thể dùng plan union + mapper thuần + port thực thi; nhưng cần kiểm tra framework/serialization và bất biến trước khi bỏ class.

### Bài B — Mapper ánh xạ version lịch sử

`ExpressMapperV1` xử lý `destination_id`, `ExpressMapperV2` chuyển `address.ref` và có rule làm tròn cân nặng khác nhau.

**Gợi ý:** Mapper có trách nhiệm version/semantic thật. Có thể giữ các hàm/module theo version và một dispatcher, không xóa để đạt mục tiêu “ít lớp”.

### Bài C — Factory tạo DB pool

`DeliveryFactory` còn tạo connection pool và inject policy/clock vào executor, có cơ chế đóng tài nguyên.

**Gợi ý:** Không xóa factory như một lớp thừa chỉ vì có switch. Cần bảo vệ resource lifecycle, composition root và scope.

### Bài D — Hai executor chỉ khác priority

`StandardExecutor` và `ExpressExecutor` đều gọi `ShipmentPort.createShipment`, chỉ khác `NORMAL`/`FAST`.

**Gợi ý:** Một executor dùng plan có priority, hoặc một execution service với hai case rõ, có thể đơn giản hơn kế thừa song song.

### Bài E — Plugin thêm runtime type

Đối tác đăng ký subclass `ColdChainDeliveryOption` và mapper/handler qua SDK được publish.

**Gợi ý:** Một union khép kín có thể không đáp ứng yêu cầu extension runtime. Kiểm tra contract, plugin version, security và registration, rồi quyết định giữ registry/factory phù hợp.

### Bài F — Bỏ mapper rồi domain biết schema

`Order` mới tự đọc `row.delivery_type` và `row.destination_id` từ database.

**Gợi ý:** Có thể giảm số class nhưng tạo Inappropriate Intimacy giữa domain và persistence. Giữ adapter/mapping boundary.

### Bài G — Dữ liệu đầu vào có kind lạ

Factory cũ throw `Unsupported delivery type`; registry mới mặc định handler STANDARD nếu không tìm thấy.

**Gợi ý:** Đây là thay đổi hành vi nguy hiểm. Cần reject rõ và test unknown kind; không tự chọn loại giao khác.

### Bài H — Tạo object có side effect

Constructor `ExpressExecutor` tự gọi API để tạo shipment. Refactor chuyển sang eager singleton ở startup.

**Gợi ý:** Có thể tạo shipment lúc khởi động, không có order/request phù hợp. Tách construction khỏi command và bảo vệ async failure.

### Bài I — ORM dùng discriminator

`StandardDeliveryOption` và `ExpressDeliveryOption` được ORM hydrate theo subclass; nhóm muốn thay toàn bộ bằng plain object.

**Gợi ý:** Kiểm tra ORM mapping, schema migration, query, serialization và consumer `instanceof`. Có thể giữ inheritance ở persistence adapter.

### Bài J — Thêm trạng thái mới vào plan union

Nhóm thêm `"SAME_DAY"` nhưng quên cập nhật execution handler.

**Gợi ý:** Dùng exhaustive switch/typed registry và test startup coverage; không fallback tự động sang EXPRESS nếu SLA khác.

### Bài K — Constructor bảo vệ bất biến

`TimeSlotDelivery` từ chối `start >= end`; bản refactor tạo object literal mà không validation.

**Gợi ý:** Đã mất invariant. Chuyển validation sang factory function hoặc domain boundary và test dữ liệu sai.

### Bài L — Hai lớp trùng tên nhưng khác trách nhiệm

`PaymentDtoMapper` và `PaymentPolicyMapper` đều có `map`, nhưng một lớp chuyển JSON API còn lớp kia ánh xạ phân loại rủi ro.

**Gợi ý:** Không phải một phân cấp song song chỉ vì cùng tên method. Phân biệt input/output và lý do thay đổi.

### Bài M — Bốn nơi có switch

Mapper, executor, presenter, API serializer đều `switch(kind)`. Nhóm muốn gộp tất cả vào `DeliveryManager`.

**Gợi ý:** Có thể có các trách nhiệm độc lập chính đáng; tập trung các quyết định chung và giữ ranh giới trình bày/persistence/fulfillment. Một God Object chỉ đổi hình thức coupling.

### Bài N — Migrate từ API v1 sang v2

API v1 dùng `destination_id`, v2 dùng `pickup_store_id` cho pickup. Queue có event v1 chưa xử lý.

**Gợi ý:** Không xóa parser v1 nếu backlog/replay còn; dùng versioned mapping và test cả hai contract.

### Bài O — Không có lỗi cụ thể, hệ thống ổn định

Hai phân cấp có ba class mỗi bên, ít thay đổi và mọi mapper có nghĩa vụ validation riêng.

**Gợi ý:** Không bắt buộc refactor. Đo lợi ích theo thay đổi dự kiến, rủi ro và chi phí; không theo một chỉ số “bao nhiêu subclass”.

### Bài P — Thay shared mutable factory

Factory mới giữ `currentOrderId` trên singleton để executor không cần nhận tham số.

**Gợi ý:** Đây là Global Data ngụy trang, có nguy cơ lẫn request. Truyền orderId theo plan/command, giữ service stateless khi dùng chung.

## 32. Checklist trước khi hoàn tất

- [ ] Tôi xác định **tất cả phân cấp chạy theo cặp** và nơi chúng được tạo/đăng ký.
- [ ] Tôi biết lý do thay đổi nghiệp vụ thật của mỗi mapper, factory và executor.
- [ ] Tôi phân biệt lớp chuyển tiếp hình thức với adapter có trách nhiệm schema/version.
- [ ] Tôi kiểm tra mapper có validation, quy đổi đơn vị, fallback, đọc dữ liệu lịch sử hoặc side effect không.
- [ ] Tôi biết factory đang quản lý DI, scope, caching, resource lifecycle hay chỉ gọi constructor.
- [ ] Tôi không xóa composition root rồi tạo dependency rải rác ở caller.
- [ ] Tôi không để domain parse thẳng JSON/DB chỉ để bỏ mapper class.
- [ ] Tôi kiểm tra quan hệ mapper/plan/executor có thật **1:1** hay là N:1/1:N.
- [ ] Tôi có characterization tests trước khi đổi cấu trúc.
- [ ] Tôi bảo vệ input không hợp lệ, unknown kind, missing registration và error code.
- [ ] Tôi xem `instanceof`, decorator, ORM, DI token và serialization khi bỏ subclass.
- [ ] Tôi không gộp v1/v2 nếu vẫn cần đọc dữ liệu lịch sử.
- [ ] Tôi giữ những domain invariants từng được constructor bảo vệ.
- [ ] Tôi phân biệt mapping/plan thuần với command có side effect.
- [ ] Tôi không đổi thứ tự transaction, retry hoặc idempotency khi chỉ refactor phân cấp.
- [ ] Tôi không tạo singleton mutable giữ dữ liệu của request.
- [ ] Tôi dùng union/typed registry/exhaustiveness khi loại biến thể được đóng và có lợi.
- [ ] Tôi giữ Strategy/handler riêng khi có khác biệt hành vi và dependency thật.
- [ ] Tôi không tạo MegaMapper, God Factory hay God Executor chỉ để giảm số class.
- [ ] Tôi kiểm tra plugin/runtime extension trước khi làm tập kind khép kín.
- [ ] Tôi kiểm tra API/consumer ngoài, event và tương thích trước khi xóa interface cũ.
- [ ] Tôi đánh giá thành công qua **giảm thay đổi đồng bộ không cần thiết**, không chỉ LOC/class count.

## 33. Tổng kết

**Parallel Inheritance Hierarchies đáng điều tra khi mỗi biến thể mới buộc nhiều phân cấp class/mapper/executor thay đổi theo cặp dù không thêm trách nhiệm độc lập.** Nhưng mapper có thể là ranh giới schema có giá trị và factory có thể là nơi duy nhất quản lý dependency, scope hoặc product family tương thích. Vì vậy, quyết định đúng phải bắt đầu từ **đánh giá mapper và cơ chế tạo object**, rồi mới chọn cách đơn giản hóa.

Trong ví dụ giao hàng, khi các subclass chỉ mang dữ liệu và mapping chỉ copy field, một **DeliveryPlan discriminated union**, mapper hẹp có validation và execution service/handler theo năng lực có thể giảm lớp hình thức. Khi mapper có version lịch sử, factory phục vụ plugin hoặc executor có thuật toán riêng, **giữ các ranh giới đó có thể đúng hơn**. Hãy dùng lịch sử thay đổi, contract test, consumer inventory và kiểm chứng side effect để đảm bảo refactoring giảm coupling mà không làm mất bất biến hoặc tương thích.
