# Phát hiện cùng một mã kiểu được phân nhánh ở nhiều nơi

> **Chương:** Điều kiện lặp lại  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để đánh giá rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring.

Một chương trình thường biểu diễn các biến thể nghiệp vụ bằng một **mã kiểu (type code)** như `"STANDARD"`, `"EXPRESS"`, `"PICKUP"`. Một `switch` theo mã kiểu không có gì sai nếu nó là nơi **chuyển từ dữ liệu bên ngoài thành một quyết định rõ ràng**. Vấn đề bắt đầu khi **cùng một mã** được đọc để phân nhánh trong nhiều nơi độc lập: module tính phí, module ước lượng thời gian, màn hình mô tả dịch vụ, logic kiểm tra điều kiện, logic lập đơn và test. Thêm một biến thể mới buộc người phát triển lần theo nhiều `switch`/`if`; quên một vị trí có thể khiến hệ thống cho ra kết quả không nhất quán.

Đó là một biểu hiện quan trọng của code smell **Repeated Conditionals / Repeated Switches**: **cùng một quyết định phân loại liên tục được lặp lại** ở nhiều trách nhiệm. Nó có quan hệ với **Duplicate Code** và **Shotgun Surgery**, nhưng không thể kết luận chỉ bằng số lần xuất hiện của từ `switch`. Muốn chọn refactoring phù hợp, phải hiểu **mã kiểu biểu diễn khái niệm gì**, những nhánh nào thực sự cùng một policy, nơi nào có ranh giới kỹ thuật riêng và hành vi nào cần giữ.

Bài này tập trung vào kỹ năng **phát hiện và xác minh sự lặp lại của một mã kiểu**, không cổ vũ việc thay mọi `switch` bằng class. Ta sẽ quan sát một trường hợp minh họa với ba loại giao hàng, lập bản đồ các điểm phân nhánh, phân biệt lặp có hại với dispatch hợp lệ, đưa ra các phương án tái cấu trúc và kiểm thử tương thích.

Sau bài học, bạn có thể:

- Nhận ra type code xuất hiện trong `switch`, chuỗi `if/else`, toán tử ba ngôi, cấu hình bảng tra cứu và các nhánh dùng `instanceof`.
- Lập **ma trận mã kiểu × vị trí phân nhánh** để biết một biến thể mới sẽ chạm đến những đâu.
- Phân biệt **lặp một quyết định nghiệp vụ** với các điều kiện chỉ tình cờ kiểm tra cùng một giá trị.
- Tìm rủi ro **bỏ sót nhánh, default ngầm, các quy tắc không đồng nhất và phụ thuộc vào giá trị lạ tại runtime**.
- Cân nhắc **policy lookup table, Strategy/polymorphism, factory, Extract Function** hoặc **giữ `switch` có chủ đích**.
- Bảo vệ hành vi bằng **characterization test, test biên, test caller, kiểm tra tính đầy đủ của biến thể và hợp đồng runtime**.
- Đánh giá hiệu quả bằng số vị trí thay đổi, mức dễ đọc và quyền sở hữu policy, không chỉ đếm `switch` còn lại.

## 1. Mã kiểu là gì?

Trong bài này, **type code** là một giá trị dữ liệu dùng để **phân loại biến thể của cùng một khái niệm**, không đồng nghĩa với từ khóa `type` hay kiểu dữ liệu tĩnh của TypeScript.

Ví dụ:

```ts
type DeliveryKind = "STANDARD" | "EXPRESS" | "PICKUP";

type DeliveryChoice = {
  kind: DeliveryKind; // Mã kiểu của lựa chọn giao hàng.
  weightGrams: number;
};
```

`kind` có thể được lưu ở database, truyền qua JSON, xuất hiện trong event hoặc là một union type tại biên TypeScript. Bản thân nó không phải code smell: khi dữ liệu phải đi qua API hoặc storage, **một discriminator tường minh là điều bình thường và hữu ích**.

Mùi thiết kế hình thành khi **mỗi nơi muốn làm gì với lựa chọn giao hàng cũng phải tự xem `kind` là gì** rồi sao chép một bảng quyết định hoặc một phần chính sách.

### Type code có thể ẩn trong nhiều dạng

| Dạng | Ví dụ | Cách nhận diện |
| --- | --- | --- |
| `switch` | `switch (order.deliveryKind)` | Nhiều `case` cùng bộ giá trị |
| Chuỗi `if/else` | `if (kind === "EXPRESS") ...` | Nhiều nơi so sánh một discriminator |
| Toán tử ba ngôi | `kind === "PICKUP" ? 0 : ...` | Quyết định phân loại bị phân tán trong biểu thức |
| Cờ boolean | `isExpress`, `isPickup` | Có thể là type code bị tách thành nhiều cờ; kiểm tra tổ hợp không hợp lệ |
| Mã số / hằng số | `kind === 1`, `kind === 2` | Giá trị ít nói ý nghĩa; map sang khái niệm miền |
| `instanceof`/kiểm tra class | `if (payment instanceof CardPayment)` | Caller đang quyết định hành vi dựa vào loại object |
| Bảng tra cứu ở nhiều nơi | `priceByKind[kind]`, `labelByKind[kind]` | Không có `switch` nhưng cùng decision table vẫn lặp ở nhiều module |
| Feature flags / trạng thái | `if (status === "PAID")` | Có thể là phân nhánh hợp lệ; cần kiểm tra **cùng lý do thay đổi** |

**Đừng bỏ sót trường hợp không có `switch`.** Ba bản đồ `feeByKind`, `daysByKind` và `labelByKind` ở ba file khác nhau vẫn có nguy cơ thiếu `"SAME_DAY"` khi thêm một loại giao hàng mới.

## 2. Khi nào điều kiện lặp lại là vấn đề?

Đặt hai giả thuyết cạnh nhau:

1. **Một quyết định bị phân tán:** cùng khái niệm `DeliveryKind` quyết định nhiều thuộc tính của *một gói chính sách giao hàng*, nhưng mỗi thuộc tính bị triển khai riêng. Thêm biến thể mới có thể tạo **Shotgun Surgery**.
2. **Những hợp đồng độc lập cùng đọc một mã:** tính phí, hiển thị, phân quyền hoặc một quy trình có thứ tự I/O khác nhau có thể có **người sở hữu và chu kỳ thay đổi khác nhau**. Thấy cùng `kind` chưa đủ để ép chúng vào một class duy nhất.

### Phép thử nhanh

| Câu hỏi | Tín hiệu đáng tập trung | Phản chứng cần tìm |
| --- | --- | --- |
| Có cùng một tập biến thể? | `STANDARD/EXPRESS/PICKUP` xuất hiện lại nhiều nơi | Hai nơi dùng danh sách khác nhau có chủ ý |
| Thêm một biến thể gây bao nhiêu sửa đổi? | Phải chạm nhiều lớp, file và test | Các thay đổi đó thật sự thuộc nhiều hợp đồng ngoài |
| Ai sở hữu bảng quyết định? | Không ai chịu trách nhiệm; mỗi caller tự quyết định | Có nhiều policy độc lập cần owner khác nhau |
| Nhánh có cùng điều kiện biên không? | Nhiều nơi lặp cùng một validation/default | Chính sách vùng, thời điểm, tenant khác nhau |
| Có default “an toàn giả”? | Giá trị lạ rơi về Standard ở một nơi nhưng lỗi ở nơi khác | Fallback là yêu cầu tương thích được tài liệu hóa |
| Caller có hiểu ý định không? | Mọi nơi tự dựng tên, giá, thời hạn cho cùng lựa chọn | Caller chỉ làm presentation/routing ở ranh giới riêng |
| Một quyết định đổi có làm nơi khác lệch không? | Lỗi lịch sử do quên cập nhật một `case` | Hai nơi được phép đổi độc lập |

**Heuristic “một lý do thay đổi”**: nếu Product thêm `"SAME_DAY"`, đội cần kiểm tra những nơi nào để bảo đảm mỗi lựa chọn giao hàng có phí, thời gian và mô tả nhất quán? Nếu chúng nằm ở các module rời rạc không có một chỗ kiểm soát danh mục biến thể, đó là lý do để xem lại ranh giới.

## 3. Ca nghiên cứu: ba `switch` theo cùng `DeliveryKind`

Giả sử ứng dụng có ba hình thức:

- **STANDARD:** phí cơ bản 2.000 cents, thêm 300 cents cho mỗi kg bắt đầu; thời gian dự kiến 4 ngày; nhãn `"Giao tiêu chuẩn"`.
- **EXPRESS:** phí cơ bản 5.000 cents, thêm 700 cents cho mỗi kg bắt đầu; thời gian dự kiến 1 ngày; nhãn `"Giao nhanh"`.
- **PICKUP:** nhận tại cửa hàng, phí vận chuyển 0, thời gian dự kiến trong mô hình là 0 ngày; nhãn `"Nhận tại cửa hàng"`.

Các con số là **quy tắc minh họa**, không phải bảng phí hay cam kết thời gian giao hàng ngoài đời. Phí dùng cents theo một loại tiền đã xác định, khối lượng dùng gram nguyên dương, số kg tính cước được làm tròn **lên**. “0 ngày” trong ví dụ chỉ là giá trị của mô hình tối giản, không thay thế chính sách thời gian chuẩn bị hàng thực tế.

### 3.1. Trước refactoring: từng nơi tự đọc mã kiểu

```ts
type DeliveryKind = "STANDARD" | "EXPRESS" | "PICKUP";

function assertNever(value: never): never {
  throw new Error("Unsupported delivery kind: " + String(value));
}

function quoteDeliveryFeeCents(
  kind: DeliveryKind,
  weightGrams: number
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const startedKg = Math.ceil(weightGrams / 1_000);
  switch (kind) {
    case "STANDARD": return 2_000 + 300 * startedKg;
    case "EXPRESS": return 5_000 + 700 * startedKg;
    case "PICKUP": return 0;
    default: return assertNever(kind);
  }
}

function deliveryEtaDays(kind: DeliveryKind): number {
  switch (kind) {
    case "STANDARD": return 4;
    case "EXPRESS": return 1;
    case "PICKUP": return 0;
    default: return assertNever(kind);
  }
}

function deliveryLabel(kind: DeliveryKind): string {
  switch (kind) {
    case "STANDARD": return "Giao tiêu chuẩn";
    case "EXPRESS": return "Giao nhanh";
    case "PICKUP": return "Nhận tại cửa hàng";
    default: return assertNever(kind);
  }
}
```

Ba `switch` riêng lẻ **đều dễ hiểu**. Vấn đề là **cùng một danh mục biến thể** phải được duy trì tại ba nơi; khi thêm `"SAME_DAY"`, ai sẽ nhớ cập nhật cả ba?

`assertNever()` giúp TypeScript bắt thiếu `case` **ở compile time** nếu union `DeliveryKind` mở rộng và nhánh không xử lý hết. Nhưng không thể chỉ dựa vào nó trong hệ thống thật:

- TypeScript type bị xóa ở runtime; JavaScript client hoặc dữ liệu JSON có thể mang mã chưa biết.
- Nếu người viết thay `default: return assertNever(kind)` bằng một fallback tùy ý, compiler không còn buộc thêm nhánh.
- Mỗi `switch` có thể vẫn được sửa khác nhau: một nơi thêm phí mới, nơi khác để nhãn cũ.
- Có thể có những bảng tra cứu, string literal hoặc policy ở package khác không được type-check cùng lúc.

### 3.2. Lập ma trận vị trí phân nhánh

| Điểm phân nhánh | STANDARD | EXPRESS | PICKUP | Khi thêm biến thể mới |
| --- | --- | --- | --- | --- |
| `quoteDeliveryFeeCents` | `2000 + 300×kg` | `5000 + 700×kg` | `0` | Cần bảng phí và test |
| `deliveryEtaDays` | `4` | `1` | `0` | Cần quy ước ETA |
| `deliveryLabel` | `Giao tiêu chuẩn` | `Giao nhanh` | `Nhận tại cửa hàng` | Cần nhãn hiển thị |
| UI chọn loại giao hàng | Hiển thị lựa chọn | Hiển thị lựa chọn | Hiển thị lựa chọn | Phải xác nhận UI có hỗ trợ |
| API/JSON boundary | Chấp nhận mã | Chấp nhận mã | Chấp nhận mã | Cân nhắc phiên bản client và validation |
| Persistence/event consumer | Lưu/đọc mã | Lưu/đọc mã | Lưu/đọc mã | Kiểm tra consumer cũ khi gặp mã mới |

**Ma trận là công cụ phát hiện**: nó chỉ ra nơi đang phụ thuộc vào cùng type code và trách nhiệm của từng nơi, không yêu cầu gom luôn UI, API và lưu trữ vào một class. Có nơi thật sự cần phân nhánh ở **ranh giới**, có nơi đang sao chép policy miền.

### 3.3. Khi một caller kết hợp ba quyết định

```ts
type DeliveryPreview = Readonly<{
  label: string;
  feeCents: number;
  etaDays: number;
}>;

function previewDeliveryChoice(
  kind: DeliveryKind,
  weightGrams: number
): DeliveryPreview {
  return {
    label: deliveryLabel(kind),
    feeCents: quoteDeliveryFeeCents(kind, weightGrams),
    etaDays: deliveryEtaDays(kind)
  };
}
```

Caller phải gọi ba API nhưng **không trực tiếp phân nhánh**; nó chỉ phối hợp một kết quả preview. Đây là điểm có thể giữ ý định rõ ràng. Khi refactor, không nhất thiết thay chữ ký `previewDeliveryChoice` hoặc di chuyển toàn bộ logic UI vào đối tượng policy.

### 3.4. Bảng hợp đồng trước khi thay đổi

| Input | Phí | ETA | Nhãn |
| --- | ---: | ---: | --- |
| STANDARD, 1.000 g | 2.300 cents | 4 ngày | Giao tiêu chuẩn |
| STANDARD, 1.001 g | 2.600 cents | 4 ngày | Giao tiêu chuẩn |
| EXPRESS, 1.001 g | 6.400 cents | 1 ngày | Giao nhanh |
| PICKUP, 1.000 g | 0 cents | 0 ngày | Nhận tại cửa hàng |
| PICKUP, 0 g | Lỗi `Invalid shipping weight` | Nếu gọi riêng ETA thì 0 | Nếu gọi riêng label thì Nhận tại cửa hàng |
| Mã không biết ở runtime | Lỗi `Unsupported delivery kind` sau khi kiểm tra weight | Lỗi `Unsupported delivery kind` | Lỗi `Unsupported delivery kind` |

**Chi tiết rất dễ bị thay đổi ngoài ý muốn:** `quoteDeliveryFeeCents("PICKUP", 0)` vẫn **lỗi** vì validation khối lượng diễn ra trước `switch`, dù phí của PICKUP bằng 0. Đây là hành vi cụ thể cần được ghi trước khi refactor; nếu nghiệp vụ muốn cho PICKUP không cần khối lượng thì đó là **thay đổi quy tắc**, cần tách khỏi việc gom các nhánh.

## 4. Tìm những điều kiện lặp lại trong mã thực tế

Không chỉ tìm chuỗi `switch (`. Một cuộc điều tra có thứ tự thường hiệu quả hơn:

1. **Xác định discriminator:** `deliveryKind`, `paymentType`, `channel`, `orderStatus`, `documentFormat` hoặc cờ tương đương.
2. **Tìm nơi đọc nó:** mọi `switch`, `if`, lookup table, helper sinh nhãn, serializer, validation, workflow, test.
3. **Gom theo ý định:** định giá, chính sách nghiệp vụ, hiển thị, tích hợp, trạng thái, ủy quyền; đừng tính hai `switch` trong cùng một hàm như hai owner khác nhau.
4. **Lập ma trận:** mỗi hàng là nơi quyết định, mỗi cột là biến thể; ghi cả default, throw và hành vi khi thiếu/không biết mã.
5. **Kiểm tra lý do thay đổi:** thêm một giá trị sẽ đụng những hàng nào? Có bản sao chính sách hay chỉ là hợp đồng độc lập?
6. **Đối chiếu bug/PR/test:** đã từng có lần thêm một loại mà quên sửa UI, ETA hay validation không?
7. **Chọn hướng xử lý:** chỉ sau khi xác định được nơi sở hữu chính sách và ranh giới buộc phải giữ dispatch.

### Tìm kiếm mã nguồn là bước sàng lọc, không phải kết luận

Ví dụ những truy vấn có thể **tham khảo** trong repo dùng ripgrep:

```bash
rg 'deliveryKind|DeliveryKind' src test
rg 'switch\s*\(|case "STANDARD"|case "EXPRESS"|case "PICKUP"' src
rg 'kind\s*===|isExpress|isPickup|feeByKind|etaByKind' src test
```

Tên folder, pattern và cấu trúc project thực tế có thể khác; dùng **Find References/call hierarchy** của IDE để xác minh caller. Kết quả tìm kiếm có thể chứa code mẫu, comment, test, mã sinh tự động hoặc nơi dùng cùng chuỗi nhưng **khác nghĩa**. Không được xem mọi kết quả là code smell.

### Phát hiện từ hành vi thay vì chỉ từ văn bản

Có khi các module dùng tên không giống nhau: `"NEXT_DAY"` ở API cũ được map sang `"EXPRESS"` ở domain; hoặc mã số `2` trong DB tương ứng `"PICKUP"`. Nếu chỉ đếm literal sẽ bỏ sót quyết định lặp. Cần lần theo **mapping** và hợp đồng chuyển đổi, nhất là khi thêm mã kiểu mới hoặc deprecate mã cũ.

Ngược lại, `status === "PAID"` trong một hệ thống thanh toán và `status === "PAID"` trong dữ liệu đối soát có thể cùng chữ nhưng khác vòng đời và quy tắc. Đừng gom khi chưa xác nhận cùng khái niệm.

## 5. Lựa chọn refactoring: gom bảng quyết định, không giấu ý định

Trong ví dụ, ba nhóm giá trị (`fee`, `eta`, `label`) đều là **thuộc tính của cùng một lựa chọn giao hàng** theo hợp đồng minh họa. Ta có thể tập trung chúng trong một **policy lookup** được quản lý theo từng `DeliveryKind`, giữ các hàm API cũ làm mặt ngoài.

### 5.1. Sau refactoring: một bảng policy cho cùng danh mục

Đây là **phiên bản thay thế** cho các hàm `quoteDeliveryFeeCents`, `deliveryEtaDays` và `deliveryLabel` ở phần 3.1; không khai báo hai phiên bản cùng tên trong một scope.

```ts
type DeliveryKind = "STANDARD" | "EXPRESS" | "PICKUP";

type DeliveryPolicy = Readonly<{
  feeForStartedKgCents: (startedKg: number) => number;
  etaDays: number;
  label: string;
}>;

const DELIVERY_POLICIES: Record<DeliveryKind, DeliveryPolicy> = {
  STANDARD: {
    feeForStartedKgCents: kg => 2_000 + 300 * kg,
    etaDays: 4,
    label: "Giao tiêu chuẩn"
  },
  EXPRESS: {
    feeForStartedKgCents: kg => 5_000 + 700 * kg,
    etaDays: 1,
    label: "Giao nhanh"
  },
  PICKUP: {
    feeForStartedKgCents: _kg => 0,
    etaDays: 0,
    label: "Nhận tại cửa hàng"
  }
};

function policyForDeliveryKind(kind: DeliveryKind): DeliveryPolicy {
  // Runtime có thể nhận mã không thuộc union TypeScript.
  if (!Object.prototype.hasOwnProperty.call(
    DELIVERY_POLICIES, kind
  )) {
    throw new Error("Unsupported delivery kind: " + String(kind));
  }
  return DELIVERY_POLICIES[kind];
}

function quoteDeliveryFeeCents(
  kind: DeliveryKind,
  weightGrams: number
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const startedKg = Math.ceil(weightGrams / 1_000);
  return policyForDeliveryKind(kind)
    .feeForStartedKgCents(startedKg);
}

function deliveryEtaDays(kind: DeliveryKind): number {
  return policyForDeliveryKind(kind).etaDays;
}

function deliveryLabel(kind: DeliveryKind): string {
  return policyForDeliveryKind(kind).label;
}
```

Thiết kế trên giữ những đặc tính quan trọng:

- **Danh mục biến thể tập trung** trong `DELIVERY_POLICIES`, nơi có thể review khi thêm một loại mới.
- TypeScript `Record<DeliveryKind, DeliveryPolicy>` yêu cầu có entry cho mỗi giá trị hợp lệ của union tại compile time trong cùng project.
- `policyForDeliveryKind` vẫn kiểm tra **mã lạ ở runtime**. Dữ liệu JSON và JavaScript không được bảo vệ chỉ bằng union type.
- Các hàm `quoteDeliveryFeeCents`, `deliveryEtaDays`, `deliveryLabel` vẫn có **tên và chữ ký rõ nghĩa** cho caller.
- Validation khối lượng chạy **trước** khi chọn policy như bản cũ; kể cả PICKUP vẫn từ chối 0 gram.
- `previewDeliveryChoice` ở phần 3.3 có thể giữ nguyên, vì nó phối hợp ba quyết định mà không tự phân nhánh.

Nếu thêm `"SAME_DAY"` vào union, TypeScript sẽ báo thiếu entry trong `DELIVERY_POLICIES` (với các công cụ type-check phù hợp). Tuy nhiên, đó **không có nghĩa** các client HTTP, UI, warehouse hoặc queue consumer đã tự hỗ trợ biến thể mới: các ranh giới ấy vẫn phải được kiểm kê và kiểm thử.

### 5.2. Sơ đồ trước/sau

```mermaid
flowchart LR
    subgraph BEFORE["Trước: cùng type code bị quyết định nhiều nơi"]
      T1["DeliveryKind"] --> P1["switch: fee"]
      T1 --> P2["switch: ETA"]
      T1 --> P3["switch: label"]
    end
    subgraph AFTER["Sau: policy danh mục tại một nơi"]
      T2["DeliveryKind"] --> M["DELIVERY_POLICIES"]
      M --> P4["quoteDeliveryFeeCents"]
      M --> P5["deliveryEtaDays"]
      M --> P6["deliveryLabel"]
    end
```

**Trọng tâm không phải giảm từ ba `switch` xuống 0 bằng mọi giá**. Trọng tâm là **đưa danh sách biến thể và thông tin cần đồng bộ vào nơi có chủ sở hữu**, để khi thay đổi có thể thấy tất cả hệ quả liên quan và vẫn phân tách trách nhiệm tại ranh giới hợp lý.

### 5.3. Khi nào bảng policy là lựa chọn phù hợp?

Một bảng dữ liệu hoặc lookup phù hợp khi mỗi biến thể có **bộ thuộc tính hoặc phép tính ngắn, ổn định**, như phí, nhãn, ETA. Nếu các biến thể có workflow riêng gồm I/O, transaction, khả năng retry và nhiều trạng thái khác nhau, một object chứa callback để thực hiện mọi thứ có thể biến thành cấu hình phức tạp. Khi ấy nên xem **Strategy, State hoặc use case riêng**, không chỉ chuyển `switch` thành bản đồ hàm.

Ngược lại, nếu chỉ có một `switch` duy nhất ở một boundary và biến thể hiếm khi thay, giữ nó có thể **đơn giản hơn** một lớp/interface cho mỗi `case`.

## 6. Polymorphism/Strategy: phù hợp khi biến thể có hành vi riêng

Nếu mỗi loại giao hàng có cách **lập lịch, đặt giữ, tính giới hạn và báo phí** thực sự khác nhau, ta có thể chọn một interface:

```ts
interface DeliveryStrategy {
  quoteFeeCents(weightGrams: number): number;
  estimateDays(): number;
  displayLabel(): string;
}

// Minh họa hình dạng; implementation và factory phải phù hợp
// chính sách thật của từng loại giao hàng.
function resolveDeliveryStrategy(
  kind: DeliveryKind
): DeliveryStrategy {
  throw new Error("Implement concrete strategy registry");
}
```

Đoạn này là **phác thảo API**, không phải code production hoàn chỉnh: hàm `resolveDeliveryStrategy` cố ý chưa có implementation, chỉ minh họa điểm chọn. Trong hệ thống thật, cần triển khai strategy và mapping factory, test từng loại và đường không có loại tương ứng.

### Lợi ích

- Hành vi của **cùng một biến thể** có thể nằm gần nhau nếu chúng thay đổi cùng một lý do.
- Caller thao tác qua interface thay vì nhiều `if` chi tiết.
- Khi một biến thể có thuật toán khác, không cần đặt mọi logic vào một `switch` khổng lồ.

### Đánh đổi

- Có thể tạo nhiều class quá sớm cho vài hằng số, khó đọc hơn bảng lookup.
- Một class `ExpressStrategy` vừa biết chính sách giá, nhãn UI, authentication và lưu DB có thể trở thành **Large Class**; không phải mọi trách nhiệm đều cùng vòng đời.
- Có thể cần một dispatch tại **boundary/factory** để chọn strategy — điều đó **không phải lỗi**, vì đây là một điểm chuyển đổi có chủ đích.
- Nếu nhiều biến thể được quản lý bởi plugin, thay đổi runtime registry cần validation, thứ tự đăng ký, lỗi cấu hình và test.

**Không đánh đồng mọi nhánh với nhu cầu kế thừa.** Hãy chọn cấu trúc nhỏ nhất diễn đạt đúng trách nhiệm, bảo vệ hành vi và chịu được thay đổi thực tế.

## 7. Khi nào không nên gom các nhánh theo cùng mã kiểu?

### 7.1. Cùng type code nhưng các quyết định có chủ sở hữu khác nhau

Giả sử `DeliveryKind` được dùng trong:

- **Định giá:** quy tắc của nhóm Pricing.
- **Dự báo ETA:** dữ liệu từ nhà vận chuyển và điều kiện thực tế.
- **Nhãn UI:** bản dịch theo locale và trải nghiệm người dùng.
- **Ủy quyền:** nhóm khách nào được phép chọn giao hàng khẩn.
- **Fulfillment:** quy trình vận hành kho và giao nhận.

Trong ví dụ giản lược, đặt giá, ETA và nhãn vào một bảng có thể hợp lý. Nhưng khi ETA trở thành dự đoán từ service ngoài, UI có localization, policy giá thay theo tenant, việc ép tất cả vào `DeliveryPolicy` sẽ trộn **nhiều lý do thay đổi**.

Phương án phù hợp có thể là **một danh mục loại giao hàng thống nhất**, nhưng các policy riêng được sở hữu theo ngữ cảnh:

```text
DeliveryKind (danh mục mã)
├── PricingPolicy: giá theo loại + tenant/policy version
├── EtaEstimator: dự kiến theo loại + vùng/nhà vận chuyển
├── DeliveryCatalog: khả dụng + cấu hình sản phẩm
└── Presentation: nhãn dịch theo locale
```

Các module có thể vẫn cần một số dispatch, nhưng **quy tắc chung không bị sao chép** và những ranh giới độc lập vẫn rõ. “Một mã kiểu” không có nghĩa “một class phải làm mọi việc”.

### 7.2. Nhánh theo trạng thái là **chuyển trạng thái**, không chỉ tra cứu

Ví dụ `OrderStatus` có `DRAFT`, `PAID`, `SHIPPED`, `CANCELLED`. Hàm `canCancel` và `applyPayment` có thể cùng xét status, nhưng chúng cần bảo vệ **hợp đồng chuyển trạng thái**. Chỉ thay bằng một bảng `allowedByStatus` mà không mô hình hóa hiệu ứng và lỗi có thể bỏ sót quy tắc chuyển tiếp.

Khi trạng thái có vòng đời phức tạp, xem xét **State Pattern, state machine hoặc transition table** được kiểm thử, và xác định nơi lưu trạng thái/transaction. Đừng gom logic chỉ vì cùng `status`.

### 7.3. Một `switch` ở boundary là rõ ràng và cần thiết

Khi đọc payload từ API:

```ts
function parseDeliveryKind(raw: string): DeliveryKind {
  switch (raw) {
    case "STANDARD":
    case "EXPRESS":
    case "PICKUP":
      return raw;
    default:
      throw new Error("Unsupported delivery kind: " + raw);
  }
}
```

Đây là **một dispatch/validation tại ranh giới dữ liệu không tin cậy**. Giữ `switch` này có thể rõ hơn một registry trừu tượng. Điều đáng điều tra là có bao nhiêu **quyết định nghiệp vụ** rải rác phía sau boundary, không phải sự tồn tại của `switch` ở boundary.

### 7.4. Hai `if` giống nhau nhưng không cùng ngữ nghĩa

`if (payment.type === "CARD")` trong bước xác thực thanh toán và `if (refund.type === "CARD")` trong đối soát có thể giống cú pháp. Nhưng xác thực giao dịch và đối soát hoàn tiền có thể dùng hai hợp đồng khác nhau. Hãy kiểm chứng **người sở hữu, điều kiện biên, lỗi, side effect và thời điểm áp dụng** trước khi chia sẻ policy.

## 8. Kiểm chứng bằng characterization test và test tính đầy đủ

Mục tiêu đầu tiên là **bảo toàn hành vi đã biết** khi chuyển từ ba `switch` sang registry. Đừng chỉ kiểm tra bảng policy sau refactor có tự khớp với wrapper mới; cả hai có thể cùng sai.

### 8.1. Test bảng hành vi độc lập từ policy

Ví dụ sử dụng **Vitest**, chạy trên **một trong hai phiên bản trước/sau thay thế nhau**:

```ts
import { describe, expect, it } from "vitest";

const cases: ReadonlyArray<{
  kind: DeliveryKind;
  weightGrams: number;
  feeCents: number;
  etaDays: number;
  label: string;
}> = [
  {
    kind: "STANDARD",
    weightGrams: 1000,
    feeCents: 2300,
    etaDays: 4,
    label: "Giao tiêu chuẩn"
  },
  {
    kind: "STANDARD",
    weightGrams: 1001,
    feeCents: 2600,
    etaDays: 4,
    label: "Giao tiêu chuẩn"
  },
  {
    kind: "EXPRESS",
    weightGrams: 1001,
    feeCents: 6400,
    etaDays: 1,
    label: "Giao nhanh"
  },
  {
    kind: "PICKUP",
    weightGrams: 1000,
    feeCents: 0,
    etaDays: 0,
    label: "Nhận tại cửa hàng"
  }
];

describe("delivery kind behavior contract", () => {
  it.each(cases)(
    "$kind với $weightGrams gram giữ cùng hợp đồng",
    ({ kind, weightGrams, feeCents, etaDays, label }) => {
      expect(quoteDeliveryFeeCents(kind, weightGrams)).toBe(feeCents);
      expect(deliveryEtaDays(kind)).toBe(etaDays);
      expect(deliveryLabel(kind)).toBe(label);
    }
  );
});
```

Dữ liệu test đưa ra **kết quả mong đợi độc lập**, không lấy `expectedFee` từ chính registry đang được kiểm thử. Nó bắt được lỗi đảo giá Standard/Express, lỗi làm tròn ở 1.001 gram và thiếu nhãn của Pickup.

### 8.2. Kiểm tra lỗi và điều kiện biên

```ts
describe("delivery kind exceptional behavior", () => {
  it.each([0, -1, 1.5, Number.NaN])(
    "từ chối weight không hợp lệ: %s",
    weightGrams => {
      expect(() => quoteDeliveryFeeCents("STANDARD", weightGrams))
        .toThrow("Invalid shipping weight");
    }
  );

  it("PICKUP vẫn bị validate weight theo hợp đồng cũ", () => {
    expect(() => quoteDeliveryFeeCents("PICKUP", 0))
      .toThrow("Invalid shipping weight");
  });

  it("mã không biết tại runtime phải lỗi rõ ràng", () => {
    const unsupported = "OVERNIGHT" as DeliveryKind;

    expect(() => deliveryEtaDays(unsupported))
      .toThrow("Unsupported delivery kind");
    expect(() => deliveryLabel(unsupported))
      .toThrow("Unsupported delivery kind");
    expect(() => quoteDeliveryFeeCents(unsupported, 1000))
      .toThrow("Unsupported delivery kind");
  });
});
```

`as DeliveryKind` trong test cố ý giả lập dữ liệu **không được type-check từ ranh giới ngoài**, không phải lời khuyên cast dữ liệu tùy ý trong production. Trong code thật, nên parse/validate input không tin cậy trước khi vào domain.

### 8.3. Test tại caller để bắt lựa chọn sai

```ts
describe("delivery preview", () => {
  it("hiển thị đúng cấu hình của Express", () => {
    expect(previewDeliveryChoice("EXPRESS", 1001)).toEqual({
      label: "Giao nhanh",
      feeCents: 6400,
      etaDays: 1
    });
  });
});
```

Test của từng policy không tự chứng minh **use case chọn đúng loại giao hàng**. Cần test cả mapping từ lựa chọn người dùng, command, API hoặc đơn hàng tới `DeliveryKind`, đặc biệt khi có alias và phiên bản client.

### 8.4. Compile-time exhaustiveness khác runtime validation

Với bản `switch`, `assertNever(kind)` giúp compiler báo lỗi khi thêm giá trị union mà thiếu `case`. Với bản registry, `Record<DeliveryKind, DeliveryPolicy>` buộc định nghĩa đủ entry ở nơi khai báo. Nhưng:

- Chỉ phát hiện nơi **tham gia cùng một project type-check**; package consumer riêng có thể chưa cập nhật.
- Không bảo đảm các giá trị trong registry **đúng nghiệp vụ**; test vẫn cần thiết.
- Không bảo đảm JSON, database hay message queue không đưa mã lạ vào runtime.
- Không đảm bảo mọi **policy ở module khác** đã bổ sung biến thể.
- Nếu dùng `Partial<Record<...>>`, cast kiểu hoặc default trả Standard, compiler có thể không phát hiện thiếu nhánh như kỳ vọng.

Với hệ thống đa client, nên kiểm tra **contract tests** và kế hoạch tương thích theo phiên bản, không chỉ `tsc --noEmit`.

### 8.5. Khi các nhánh có side effect

Nếu mã kiểu quyết định **gọi gateway nào, có gửi email hay không, transaction, retry**, test thêm:

| Khía cạnh | Lỗi có thể xảy ra khi gom nhánh | Cách bảo vệ |
| --- | --- | --- |
| **Thứ tự `await`** | Gửi event trước khi lưu hoặc bỏ `await` | Fake ghi trace và Promise có thể điều khiển |
| **Số lần gọi** | Factory tạo lại dependency/gateway nhiều lần | Spy kiểm tra call count |
| **Ngoại lệ** | Lỗi của một nhánh bị catch nuốt hoặc map thành loại khác | Test từng failure path |
| **Transaction** | Chuyển logic ra ngoài vùng commit/rollback | Integration test với transaction thật |
| **Dữ liệu tenant** | Dùng registry global có state người dùng | Policy stateless hoặc đúng scope; test song song |
| **Tính idempotent** | Retry ngoài ý muốn tạo hai side effect | Test idempotency và hợp đồng retry |
| **Giá trị mặc định** | Mã không biết từ throw chuyển sang Standard | Test runtime unknown và consumer cũ |

Một refactoring loại bỏ `switch` không tự chứng minh đã bảo toàn side effects. **Policy registry chứa hàm thuần** như ca báo phí thường an toàn và dễ kiểm thử hơn việc nhồi toàn bộ workflow vào callback.

## 9. Dấu hiệu nhận diện qua lịch sử thay đổi và chỉ số

Một số chỉ số giúp ưu tiên điều tra, nhưng **không có ngưỡng tuyệt đối** để kết luận Repeated Conditionals.

| Tín hiệu | Gợi ý gì? | Hạn chế |
| --- | --- | --- |
| Số nơi kiểm tra `DeliveryKind` | Phạm vi phân nhánh của một mã kiểu | Có thể gồm ranh giới kỹ thuật hợp lệ |
| Số tập `case` lặp lại | Các biến thể phải được duy trì nhiều nơi | Hai nhánh có thể thuộc policy độc lập |
| Số file sửa khi thêm một biến thể | Nguy cơ Shotgun Surgery | API/UI/DB có lý do chính đáng phải sửa |
| Bug “thêm loại mới quên sửa một nơi” | Bằng chứng trực tiếp việc phân tán | Không nói chắc giải pháp là polymorphism |
| Lint/compile lỗi thiếu `case` | Bằng chứng type exhaustiveness giúp ích | Không xác thực nghiệp vụ hay runtime |
| Nhiều default không thống nhất | Nguy cơ fallback gây sai kết quả | Có nơi cần default có chủ đích |
| Thời gian review khi đổi mã kiểu | Độ khó kiểm kê ảnh hưởng | Còn phụ thuộc chất lượng test/tài liệu |
| Số policy/class sau tách | Chi phí abstraction mới | Nhiều class không tự nghĩa là thiết kế tốt/xấu |

Thử hai thay đổi giả định:

1. **Thêm `SAME_DAY`**: cần biết nơi nào định nghĩa phí, ETA, nhãn, khả dụng, serializer và hợp đồng client? Có thể chỉ cần thêm một entry chính sách và cập nhật các ranh giới cần thiết hay vẫn phải lần tìm nhiều nhánh không rõ owner?
2. **Đổi riêng giá Express**: chỉ Pricing policy và test giá bị ảnh hưởng hay cả module nhãn/ETA phải đổi? Nếu một policy chung ép nhiều trách nhiệm độc lập phải thay nhau sửa, có thể đã gom quá mức.

Kết quả tốt là **danh mục biến thể có thể kiểm kê, chính sách có người sở hữu, trách nhiệm độc lập thay đổi độc lập**, không phải “không còn bất kỳ `switch` nào”.

## 10. Quy trình thực hành: phát hiện trước, quyết định sau

```mermaid
flowchart TD
    A["Quan sát một mã kiểu/discriminator"] --> B["Tìm mọi điều kiện và lookup theo mã"]
    B --> C["Lập ma trận vị trí × biến thể"]
    C --> D["Đọc hợp đồng, caller, lỗi, default"]
    D --> E{"Nhiều nơi cùng sở hữu một quyết định?"}
    E -- "Không" --> F["Giữ các dispatch cần thiết; tài liệu hóa ranh giới"]
    E -- "Chưa rõ" --> G["Xem lịch sử PR/bug, test và người sở hữu"]
    G --> D
    E -- "Có" --> H["Viết characterization test và test caller"]
    H --> I["Chọn bảng policy, strategy hoặc factory"]
    I --> J["Chuyển từng caller và kiểm tra runtime"]
    J --> K{"Hành vi đúng và dễ thay đổi hơn?"}
    K -- "Chưa" --> L["Xem lại ranh giới / chọn cách đơn giản hơn"]
    L --> I
    K -- "Có" --> M["Gỡ nhánh trùng, cập nhật tài liệu và test"]
```

### Bước 1 — Tìm mã kiểu gây thay đổi lan rộng

Ưu tiên loại mà nhóm thường thêm biến thể hoặc đã xảy ra lỗi thiếu `case`. Chưa nên tự thay khi chỉ có một `switch` ngắn với yêu cầu rõ.

### Bước 2 — Vẽ ma trận quyết định

Ghi các vị trí có nhánh, danh sách biến thể, kết quả, error/default và owner. Ghi rõ nhánh nào chạy ở **boundary**, nhánh nào là **quy tắc miền**. Không coi việc ba loại tên giống nhau là bằng chứng đầy đủ.

### Bước 3 — Xác nhận ngữ nghĩa bằng test và quy tắc

Kiểm tra kiểu input, đơn vị, dữ liệu lịch sử, trạng thái lỗi và trường hợp biên. Viết test với kết quả độc lập, nhất là khi các nhánh xử lý giá/tiền hoặc phân quyền.

### Bước 4 — Chọn abstraction nhỏ nhất

- **Lookup table** cho bảng thuộc tính/giá trị thuần.
- **Strategy/polymorphism** khi biến thể có thuật toán khác nhau và cùng một interface hữu ích.
- **Factory** ở ranh giới chuyển type code sang object/policy.
- **State machine** nếu mã kiểu đại diện trạng thái có luật chuyển.
- **Giữ switch có chủ đích** khi đó là một dispatch rõ, dễ test và không bị lặp trách nhiệm.

### Bước 5 — Giữ API và đường sử dụng dễ đọc

Trong ca ví dụ, giữ `quoteDeliveryFeeCents`, `deliveryEtaDays`, `deliveryLabel` và `previewDeliveryChoice`, chỉ thay cách những hàm này lấy policy. Không bắt mọi caller import cả `DELIVERY_POLICIES` rồi tự xây giá, vì như vậy quyết định lại bị phân tán qua các caller.

### Bước 6 — Kiểm chứng tất cả biến thể và các đường phụ thuộc

Chạy test tĩnh/runtime, test caller, kiểm tra dữ liệu lạ, migration và consumer ngoài repo khi có. Với workflow có I/O, kiểm tra trace tác dụng phụ và failure paths.

### Bước 7 — Đo lại tác động thay đổi

Sau refactor, thử thêm biến thể hoặc đổi giá một biến thể trên nhánh thử nghiệm/thiết kế review: nhóm có tìm được tất cả chỗ cần sửa không? Có phát sinh policy class quá lớn, dependency vòng hay callback khó hiểu không? Nếu có, cần cải thiện mô hình thay vì bảo vệ một abstraction mới chỉ vì đã viết xong.

## 11. Các lỗi refactoring dễ mắc

### 11.1. Thay ba `switch` bằng ba bảng riêng

```ts
const feeByKind = { STANDARD: 2300, EXPRESS: 5700, PICKUP: 0 };
const etaByKind = { STANDARD: 4, EXPRESS: 1, PICKUP: 0 };
const labelByKind = {
  STANDARD: "Giao tiêu chuẩn",
  EXPRESS: "Giao nhanh",
  PICKUP: "Nhận tại cửa hàng"
};
```

Code ngắn hơn, nhưng **cùng danh mục biến thể vẫn nằm trong ba object độc lập**. Điều đó có thể hoàn toàn hợp lý khi mỗi bảng thuộc owner riêng; còn nếu mục tiêu là tập trung một gói chính sách chung thì ta chưa giải quyết nguy cơ cập nhật thiếu. Ngoài ra, bảng `feeByKind` này chỉ cho **một khối lượng giả định**, nên không thay thế trực tiếp công thức phí theo cân nặng của ví dụ.

### 11.2. Default trả về Standard cho mọi mã lạ

```ts
function unsafeKindFallback(raw: string): DeliveryKind {
  return raw === "EXPRESS" ? "EXPRESS" : "STANDARD";
}
```

Khi `"PICKUP"`, `"SAME_DAY"` hoặc mã lạ xuất hiện, chương trình âm thầm thay bằng Standard. Nếu fallback không phải hợp đồng rõ và có test, đây là nguồn bug. Ở ranh giới dữ liệu không tin cậy, thường nên parse và báo lỗi rõ hoặc thực thi quy tắc tương thích đã được phê duyệt.

### 11.3. Một Strategy biết quá nhiều trách nhiệm

Một `ExpressEverythingStrategy` vừa tính giá, truy vấn tồn kho, gửi email, quyết định auth, serialize event, gọi gateway sẽ dễ thành **Large Class**. Đưa các hành vi có **chung lý do thay đổi** lại với nhau; giữ cross-cutting infrastructure và quy tắc độc lập ở nơi phù hợp.

### 11.4. Policy stateless bị chuyển thành singleton mutable theo request

```ts
// Phản ví dụ: state của tenant hiện tại không nên nằm trong
// một policy dùng chung toàn process.
const expressPolicyState = { currentTenantId: "" };
```

Nếu singleton policy dùng đồng thời cho nhiều request, dữ liệu tenant/user sẽ rò nhau. Bảng static `Record<DeliveryKind, DeliveryPolicy>` trong ví dụ chỉ chứa các hàm thuần và dữ liệu cố định; nếu giá thực tế phụ thuộc tenant hoặc phiên bản policy, truyền input/context tường minh hoặc dùng dependency với scope đúng. Không chữa Repeated Conditionals bằng **Global Data** mới.

### 11.5. Coi nhãn giao diện là quy tắc miền vĩnh viễn

`label: "Giao nhanh"` được gom vào bảng minh họa, nhưng khi sản phẩm hỗ trợ nhiều locale hoặc A/B copywriting, nhãn có thể thuộc presentation policy. Phân loại lại theo lý do thay đổi; không dùng một ví dụ nhỏ để kết luận mọi hệ thống phải đặt translation trong domain object.

### 11.6. Bỏ qua những nơi không cùng source code

Thêm `"SAME_DAY"` vào TypeScript union không làm mobile app cũ, worker độc lập, API Java, data warehouse hoặc dashboard khác tự hiểu mã mới. Cần kiểm tra versioning, compatibility, contract/schema và cách xử lý dữ liệu lạ trong các consumer. Không đo số `switch` chỉ trong một repo rồi tuyên bố đã loại bỏ mọi rủi ro.

### 11.7. Refactor đồng thời với thay quy tắc nghiệp vụ

Nếu đang gom bảng giá mà tiện tay cho PICKUP được phép `weight=0`, đổi EXPRESS ETA từ 1 sang 2, hoặc thêm phí vùng xa, các test trước/sau không còn cùng hợp đồng. Nên phân biệt refactoring **giữ hành vi** và thay đổi policy **có chủ đích**, để dễ review và quy nguyên nhân bug.

## 12. Bài tập vận dụng

### Bài tập A — Tìm tất cả nhánh cho cùng type code

Trong hệ thống có `PaymentKind = "CARD" | "BANK" | "WALLET"`. Bạn thấy:

- `calculateFee()` phân nhánh theo `PaymentKind`.
- `displayPaymentLabel()` phân nhánh theo `PaymentKind`.
- `validatePaymentData()` phân nhánh theo `PaymentKind`.
- `processPayment()` cũng phân nhánh theo `PaymentKind` để gọi gateway.

Hãy lập ma trận bốn hàng và trả lời: những quyết định nào có thể cùng một nơi sở hữu, nơi nào có lý do giữ riêng?

*Gợi ý:* Mã kiểu trùng nhau chưa đủ để gom. Phí, validation, nhãn và gateway có thể do nhiều policy khác nhau quản lý. Hãy tìm bất biến chung, quyền sở hữu, dữ liệu nhạy cảm và hợp đồng lỗi; việc giữ một factory ở boundary có thể hợp lý.

### Bài tập B — Thêm biến thể nhưng default che lỗi

Một enum được thêm `"SAME_DAY"`. Hàm tính phí được cập nhật, nhưng `deliveryEtaDays` có `default: return 4`, khiến same-day hiển thị bốn ngày. Vì sao TypeScript không bắt thiếu nhánh? Bạn sẽ sửa/test thế nào?

*Gợi ý:* Default chung làm compiler không phát hiện thiếu `case`. Dùng exhaustiveness check hoặc registry typed phù hợp, loại bỏ fallback không có hợp đồng và test kỳ vọng của `SAME_DAY` ở cả caller.

### Bài tập C — Ba `switch` có nên luôn gom?

`quoteDeliveryFeeCents`, `deliveryLabel` và `authorizeDeliveryKind` cùng switch. Pricing phụ thuộc tenant và phiên bản bảng giá; label phụ thuộc locale; authorize phụ thuộc quyền tài khoản. Có nên tạo một `DeliveryAllPurposeStrategy`?

*Gợi ý:* Không nên mặc định. Có thể cần catalog/type code thống nhất nhưng ba policy có owner, dependency và vòng đời khác nhau. Cân nhắc giảm trùng **danh mục biến thể** mà vẫn giữ trách nhiệm độc lập.

### Bài tập D — Tính đúng trên biên cân nặng

Một PR thay ba switch bằng `DeliveryPolicy`. Test chỉ kiểm tra `weight=1000`. Người phát triển dùng `Math.round(weight/1000)` thay vì `Math.ceil`, nhưng test vẫn xanh. Bạn sẽ thêm test gì?

*Gợi ý:* Thêm 1.001 g để phân biệt làm tròn; kiểm tra kết quả phí cụ thể, lỗi weight=0, âm/phân số và PICKUP vốn được validate theo hợp đồng cũ.

### Bài tập E — Khi một `switch` là hợp lệ

Một API parser có đúng một `switch` chuyển mã JSON sang `DeliveryKind`; phía domain đã dùng policy registry, không còn chỗ phân nhánh trùng. Có nên thay parser bằng hierarchy ba class chỉ để không còn `switch`?

*Gợi ý:* Không cần. Dispatch/validation rõ ở boundary là thiết kế hợp lệ. Chỉ tạo abstraction phức tạp nếu có lợi ích cụ thể về hợp đồng, test và khả năng thay đổi.

### Bài tập F — Cùng điều kiện nhưng khác ngữ nghĩa

Ở Billing, `if (status === "PAID")` quyết định có được hoàn tiền. Ở Reporting, `if (status === "PAID")` quyết định ghi nhận doanh thu theo một cut-off khác. Có nên gom vào `isPaid()` rồi dùng cho cả hai?

*Gợi ý:* Chưa có bằng chứng. Kiểm tra thời điểm chốt, rollback, hoàn tiền, quy tắc kế toán và người sở hữu. Có thể hai nơi cùng đọc status nhưng có **điều kiện miền khác**. Một helper quá chung có thể che sai lệch hợp đồng.

### Bài tập G — Test registry chưa đủ

`Record<DeliveryKind, DeliveryPolicy>` có đủ ba entry và type-check xanh. Nhưng UI khi chọn EXPRESS vẫn gửi `"STANDARD"` vào API. Vì sao compiler không bắt được? Cần test ở đâu?

*Gợi ý:* Compiler chỉ kiểm tra cấu trúc, không chứng minh mapping giữa UI selection và mã miền đúng. Thêm test caller, adapter và contract integration; dùng các kỳ vọng độc lập từ quy tắc, không chỉ so hai giá trị do cùng registry tạo.

### Mẫu phiếu điều tra Repeated Conditionals

```text
Mã kiểu:                DeliveryKind
Giá trị:                STANDARD / EXPRESS / PICKUP
Nguồn và hợp đồng:       API, domain union, persistence
Nơi phân nhánh:          quoteDeliveryFeeCents, deliveryEtaDays, deliveryLabel
Nơi chọn biến thể:       Checkout UI / API adapter
Hành vi lặp:             Cùng bảng quyết định loại giao hàng
Giá trị biên:            1000/1001 g, PICKUP weight=0
Hành vi runtime lạ:      Unsupported delivery kind
Rủi ro thay đổi:         Thêm một loại nhưng quên phí/ETA/nhãn
Chủ sở hữu:             Chính sách giao hàng của use case
Phản chứng:              Giá/ETA/nhãn có owner khác nhau về lâu dài?
Refactoring ứng viên:    Typed policy lookup, giữ API có tên
Test:                   Matrix từng kind, lỗi, caller, runtime unknown
Không gom:               Auth, transaction, UI localization nếu độc lập
Tiêu chí thành công:     Một danh mục được kiểm soát, caller rõ ý định
```

## Ghi nhớ

**Repeated Conditionals đáng xem xét khi cùng một mã kiểu liên tục buộc nhiều nơi tự quyết định cùng một khái niệm.** Hãy nhận diện cả `switch`, `if/else`, ternary, bảng tra cứu và kiểm tra class; sau đó lập ma trận **biến thể × vị trí**, so sánh lý do thay đổi, default, lỗi và người sở hữu. Nếu thật sự có một policy bị phân tán, tập trung danh mục và hành vi liên quan bằng **lookup table, Strategy, factory hoặc mô hình phù hợp**, giữ API/caller rõ ràng và test mọi biến thể. Nếu các nơi cùng đọc một mã nhưng **có trách nhiệm độc lập hoặc là boundary hợp lệ**, đừng gom máy móc. Mục tiêu là giảm cập nhật thiếu và Shotgun Surgery **mà không làm mờ quy tắc nghiệp vụ hoặc thay đổi hành vi ngoài ý muốn**.
