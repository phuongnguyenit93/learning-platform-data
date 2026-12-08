# Tạo đối tượng tham số khi các giá trị có cùng ý nghĩa

Một phương thức nhận sáu hoặc bảy tham số chưa chắc là thiết kế kém. Vấn đề xuất hiện khi người gọi phải nhớ thứ tự của nhiều giá trị dễ nhầm, các nhóm giá trị luôn đi cùng nhau bị lặp trong nhiều chữ ký hàm, hoặc một khái niệm nghiệp vụ có quy tắc riêng nhưng chưa được đặt tên. **Introduce Parameter Object** (tạo đối tượng tham số) giúp diễn đạt nhóm giá trị đó như một khái niệm có ý nghĩa, đồng thời tạo vị trí rõ ràng để bảo vệ các bất biến liên quan.

Bài thuộc chương **Danh sách tham số dài** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trong phạm vi nhận diện code smell và refactoring có căn cứ, ta sẽ tìm hiểu cách phân biệt nhóm tham số thực sự gắn kết với “túi tham số” gom cho đủ chỗ; đánh giá tác động lên caller, test, mức phụ thuộc và khả năng bảo trì; rồi thực hiện thay đổi từng bước mà không vô tình đổi hành vi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện dấu hiệu **Long Parameter List** qua ngữ cảnh sử dụng, không chỉ đếm tham số.
- Tìm các **data clump**: nhiều giá trị có cùng vai trò nghiệp vụ và thường được truyền cùng nhau.
- Quyết định khi nào nên tạo `Parameter Object`, khi nào nên giữ tham số riêng hoặc thiết kế lại trách nhiệm phương thức.
- Phân biệt **value object**, **request/command object**, **options object** và object tổng hợp tùy tiện.
- Dùng kiểu dữ liệu, tên thuộc tính, đơn vị đo, bất biến và tính bất biến của đối tượng để ngăn lỗi.
- Thực hiện refactoring có kiểm soát và kiểm thử kết quả trước/sau, đặc biệt khi đổi API công khai.
- Liên hệ danh sách tham số dài với các smell **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** để tránh sửa triệu chứng.

## 2. Từ danh sách tham số tới khái niệm nghiệp vụ

Xem một API ước tính phí vận chuyển trong ứng dụng bán hàng (quy tắc tính phí hoàn toàn giả định):

~~~typescript
type ServiceLevel = "STANDARD" | "EXPRESS";

function estimateShippingFeeVnd(
  weightGrams: number,
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  declaredValueVnd: number,
  serviceLevel: ServiceLevel
): number {
  const volumetricGrams = Math.ceil(
    (lengthCm * widthCm * heightCm) / 5
  );
  const billableGrams = Math.max(weightGrams, volumetricGrams);
  const transportFeeVnd =
    (serviceLevel === "EXPRESS" ? 40_000 : 20_000) +
    Math.ceil(billableGrams / 1_000) * 5_000;
  const insuranceFeeVnd =
    Math.ceil(declaredValueVnd / 1_000_000) * 1_000;

  return transportFeeVnd + insuranceFeeVnd;
}
~~~

Ở một caller, việc sử dụng có thể trông như sau:

~~~typescript
const feeVnd = estimateShippingFeeVnd(
  1_200,
  30,
  20,
  10,
  1_500_000,
  "STANDARD"
);
~~~

Người đọc phải quay lại chữ ký hàm để biết `30` là chiều dài, `20` là chiều rộng, `10` là chiều cao, và `1_500_000` là giá trị khai báo bảo hiểm. Tất cả đều mang kiểu `number` nên **đảo vị trí hai tham số vẫn có thể qua kiểm tra kiểu**.

Không phải cả sáu giá trị đều có cùng vai trò. Năm giá trị đầu mô tả **kiện hàng**; `serviceLevel` là **lựa chọn dịch vụ** của người gửi. Đây là một ranh giới hợp lý để cân nhắc:

- `weightGrams`, `lengthCm`, `widthCm`, `heightCm`, `declaredValueVnd` → thuộc khái niệm **ParcelSpecification**.
- `serviceLevel` → lựa chọn độc lập để yêu cầu một kiểu dịch vụ; có thể giữ là tham số riêng.

Nếu có nghiệp vụ khác cũng dùng thông số kiện hàng, chẳng hạn kiểm tra kích thước tối đa, tạo nhãn hay yêu cầu báo giá từ đối tác, việc đặt tên nhóm này càng có giá trị.

## 3. Khi nào một nhóm tham số thật sự có “cùng ý nghĩa”?

Đừng chỉ hỏi “các tham số có đứng cạnh nhau không?”. Hãy đặt những câu hỏi sâu hơn:

| Tiêu chí | Tín hiệu ủng hộ gom nhóm | Tín hiệu cần thận trọng |
| --- | --- | --- |
| **Một khái niệm nghiệp vụ** | Cân nặng, kích thước và giá trị khai báo của một kiện hàng | Cân nặng của kiện hàng và số dư ví của khách chỉ cùng kiểu `number` |
| **Cùng vòng đời** | Nhóm thông số được tạo, kiểm tra và truyền cùng nhau trong một luồng | Giá trị phát sinh ở các thời điểm khác nhau, thuộc chủ sở hữu khác nhau |
| **Cùng bất biến** | Cân nặng phải dương; kích thước phải hợp lệ | Các trường không có mối liên hệ nào ngoài việc một hàm đang cần chúng |
| **Lặp qua nhiều API** | Cùng bộ trường xuất hiện trong báo giá, đặt vận đơn và kiểm tra hàng | Các caller chỉ cần những tập con rất khác nhau |
| **Có tên riêng dễ hiểu** | `ParcelSpecification`, `DateRange`, `Money`, `PostalAddress` | `Arguments`, `Data`, `EverythingContext` không truyền đạt ý nghĩa |
| **Có thể kiểm thử riêng** | Hợp đồng và điều kiện hợp lệ của kiện hàng có thể được xác nhận độc lập | Object chỉ là tập hợp ngẫu nhiên và không có trách nhiệm rõ |

**Lặp lại là dấu hiệu, không phải điều kiện bắt buộc.** Ngay cả khi nhóm chỉ xuất hiện trong một phương thức, một khái niệm như `DateRange` với quy tắc `start <= end` vẫn có thể xứng đáng là đối tượng riêng. Ngược lại, cùng năm tham số lặp lại ở vài chỗ không đủ để khẳng định chúng có cùng ngữ nghĩa.

### 3.1. Câu hỏi “nếu đổi một giá trị, các giá trị khác có đi kèm không?”

Một nhóm có thể gắn kết bởi việc **cùng mô tả một thực thể hoặc một lần đo**, chứ không phải vì chúng cùng thay đổi về mặt số học.

Ví dụ, chiều dài, rộng, cao là ba trục của cùng một kiện hàng. Không cần chứng minh rằng thay đổi chiều dài *buộc* thay đổi chiều rộng; chỉ cần chúng cùng tạo nên **kích thước của một kiện** và tuân theo các bất biến chung.

Ngược lại, `userId`, `paymentGateway` và `retryCount` đều được dùng trong một thao tác thanh toán nhưng không tạo nên cùng một khái niệm. Gom chúng thành `PaymentContext` chỉ để giảm chữ ký có thể che giấu các phụ thuộc hoàn toàn khác nhau.

### 3.2. Câu hỏi “người gọi có cần biết nhiều chi tiết hơn không?”

Nếu một service trước đây chỉ cần cân nặng và chiều dài, việc bắt nó truyền cả đối tượng `Order` với hàng trăm thuộc tính có thể tăng coupling và rò rỉ cấu trúc. Đối tượng tham số tốt nên **gói đúng dữ liệu mà hợp đồng cần**, không biến thành cách chuyển cả mô hình dữ liệu nội bộ qua mọi tầng.

## 4. Refactoring từng bước: từ sáu tham số sang một khái niệm rõ

### 4.1. Bước A — Giữ nguyên hành vi cần bảo vệ

Ở ví dụ trên, thuật toán đang dùng một quy tắc thử nghiệm:

- Trọng lượng quy đổi từ thể tích: `ceil(lengthCm × widthCm × heightCm / 5)` gram.
- Trọng lượng tính cước là giá trị lớn hơn giữa trọng lượng thực và trọng lượng quy đổi.
- Phí cơ bản: 20.000đ cho `STANDARD`, 40.000đ cho `EXPRESS`.
- Phụ phí theo mỗi 1.000 gram làm tròn lên: 5.000đ.
- Phí bảo hiểm minh họa: 1.000đ cho mỗi 1.000.000đ giá trị khai báo làm tròn lên.

Đây là **công thức giả định để so sánh refactoring**, không phải bảng cước thật. Việc sửa công thức, đơn vị, chính sách bảo hiểm hoặc quy tắc làm tròn là **thay đổi hành vi riêng**, không được tự lồng vào một thao tác chỉ nhằm đổi cấu trúc tham số.

### 4.2. Bước B — Đặt tên nhóm bằng kiểu dữ liệu

Một phiên bản đơn giản có thể dùng `Readonly`:

~~~typescript
type ParcelSpecification = Readonly<{
  weightGrams: number;
  lengthCm: number;
  widthCm: number;
  heightCm: number;
  declaredValueVnd: number;
}>;
~~~

Tên `ParcelSpecification` nói rõ cả năm giá trị cùng mô tả một kiện hàng. Hậu tố `Grams`, `Cm`, `Vnd` giúp phân biệt đơn vị và giảm lỗi khi dùng những trường đều là `number`.

`Readonly` trong TypeScript ngăn việc gán lại thuộc tính trong quá trình kiểm tra kiểu; nó **không tự đóng băng đối tượng tại runtime** và **không tự kiểm tra giá trị đầu vào**. Nếu dữ liệu đến từ JSON, API hoặc code JavaScript không có kiểm tra kiểu, cần xác thực tại ranh giới đáng tin cậy.

### 4.3. Bước C — Thay chữ ký, giữ công thức

~~~typescript
function estimateShippingFeeVnd(
  parcel: ParcelSpecification,
  serviceLevel: ServiceLevel
): number {
  const {
    weightGrams,
    lengthCm,
    widthCm,
    heightCm,
    declaredValueVnd,
  } = parcel;

  const volumetricGrams = Math.ceil(
    (lengthCm * widthCm * heightCm) / 5
  );
  const billableGrams = Math.max(weightGrams, volumetricGrams);
  const transportFeeVnd =
    (serviceLevel === "EXPRESS" ? 40_000 : 20_000) +
    Math.ceil(billableGrams / 1_000) * 5_000;
  const insuranceFeeVnd =
    Math.ceil(declaredValueVnd / 1_000_000) * 1_000;

  return transportFeeVnd + insuranceFeeVnd;
}
~~~

Đây là phiên bản **thay thế** hàm ở phần trước, không phải khai báo hai lần trong cùng một file. Công thức và kết quả giữ nguyên. Caller giờ diễn đạt trực tiếp từng trường:

~~~typescript
const parcel: ParcelSpecification = {
  weightGrams: 1_200,
  lengthCm: 30,
  widthCm: 20,
  heightCm: 10,
  declaredValueVnd: 1_500_000,
};

const feeVnd = estimateShippingFeeVnd(parcel, "STANDARD");
// Kết quả của công thức minh họa: 32_000 VND.
~~~

Giá trị `feeVnd` là 32.000đ vì trọng lượng tính cước là 1.200 gram, phần vận chuyển là 30.000đ và phí bảo hiểm là 2.000đ. Sau refactoring, **cùng dữ liệu → cùng kết quả**.

Đổi từ sáu tham số vị trí sang hai tham số không tự động là thành công; thành công nằm ở việc nhóm `ParcelSpecification` có **ngữ nghĩa rõ**, giảm nguy cơ đảo vị trí và có khả năng tái sử dụng hợp lý.

### 4.4. Bước D — Xác minh caller và chỗ tạo đối tượng

Trước khi sửa nhiều caller, xem chúng đang có thông tin ở dạng nào:

~~~mermaid
flowchart LR
    A["Màn hình nhập kiện hàng"] --> B["ParcelSpecification"]
    C["API báo giá"] --> B
    D["Luồng tạo vận đơn"] --> B
    B --> E["estimateShippingFeeVnd"]
    F["ServiceLevel"] --> E
~~~

Sơ đồ là tình huống giả định, không phải kiến trúc mặc định cho mọi hệ thống. Nếu tất cả caller đã có một `ParcelSpecification`, chữ ký mới làm rõ và giảm số giá trị phải tháo ra rồi truyền lại. Nếu nhiều caller chỉ có trọng lượng, kích thước chưa được biết tại thời điểm đó, cần xem yêu cầu và vòng đời dữ liệu; đừng tạo những object chứa đầy `undefined` để né việc thiết kế hợp đồng đúng.

## 5. Bất biến: khi đối tượng tham số đáng có hành vi riêng

Đối tượng tham số có thể chỉ là một cấu trúc dữ liệu để **đổi cách truyền tham số**. Sau đó, nếu yêu cầu và test chứng minh nhóm có quy tắc chung, ta có thể biến nó thành **value object**.

Trong ví dụ kiện hàng, các ràng buộc hợp lý để *cân nhắc* là:

- Trọng lượng là số nguyên gram dương.
- Chiều dài, chiều rộng, chiều cao là số hữu hạn dương.
- Giá trị khai báo là số nguyên VND không âm.
- Thể tích và các phép tính trung gian không vượt giới hạn hệ thống có thể xử lý an toàn.

Việc thêm xác thực **có thể thay đổi hành vi** đối với dữ liệu đầu vào sai trước đây chưa bị từ chối. Vì vậy, hãy xác định hợp đồng hiện tại và yêu cầu mới, rồi thêm validation/test trong bước riêng.

Một value object minh họa:

~~~typescript
type ParcelInput = {
  weightGrams: number;
  lengthCm: number;
  widthCm: number;
  heightCm: number;
  declaredValueVnd: number;
};

class ParcelSpec {
  readonly weightGrams: number;
  readonly lengthCm: number;
  readonly widthCm: number;
  readonly heightCm: number;
  readonly declaredValueVnd: number;

  constructor(input: ParcelInput) {
    const positiveInteger = (value: number): boolean =>
      Number.isSafeInteger(value) && value > 0;
    const positiveFinite = (value: number): boolean =>
      Number.isFinite(value) && value > 0;

    if (
      !positiveInteger(input.weightGrams) ||
      !positiveFinite(input.lengthCm) ||
      !positiveFinite(input.widthCm) ||
      !positiveFinite(input.heightCm) ||
      !Number.isSafeInteger(input.declaredValueVnd) ||
      input.declaredValueVnd < 0
    ) {
      throw new Error("Invalid parcel measurements or declared value");
    }

    this.weightGrams = input.weightGrams;
    this.lengthCm = input.lengthCm;
    this.widthCm = input.widthCm;
    this.heightCm = input.heightCm;
    this.declaredValueVnd = input.declaredValueVnd;
    Object.freeze(this);
  }

  get volumetricWeightGrams(): number {
    return Math.ceil(
      (this.lengthCm * this.widthCm * this.heightCm) / 5
    );
  }
}
~~~

Với ứng dụng thực, còn cần ràng buộc về giới hạn kích thước, kết quả phép nhân và độ chính xác số, quy tắc tính cước của đối tác, cùng lớp lỗi domain rõ ràng. Ví dụ trên diễn đạt **vị trí tập trung bất biến** chứ chưa là lớp dùng được cho mọi hãng vận chuyển.

Lợi ích khi tạo value object có chủ đích:

1. **Bảo vệ tính hợp lệ:** mọi nơi tạo kiện hàng đều qua cùng một bộ điều kiện.
2. **Đặt tên khái niệm:** `ParcelSpec` là một phần của mô hình domain.
3. **Đưa hành vi gắn chặt với dữ liệu về đúng nơi:** phép tính trọng lượng quy đổi không còn lặp ở mọi caller.
4. **Đơn giản hóa test:** kiểm thử phép tính và trạng thái hợp lệ độc lập với API vận chuyển.

Tuy nhiên, không nên đưa **bảng giá của từng đối tác** vào `ParcelSpec` nếu đối tượng này chỉ sở hữu thông số kiện hàng. Các chính sách vận chuyển thay đổi vì lý do khác có thể thuộc `ShippingRatePolicy` hoặc adapter.

### 5.1. Khi nào chỉ cần kiểu dữ liệu thay vì class?

Nếu nhóm tham số không có bất biến phức tạp hoặc hành vi chung, một `type`/`interface` mô tả cấu trúc là đủ. Thêm constructor, factory, kế thừa và interface hàng loạt chỉ để chứa năm thuộc tính có thể tăng chi phí đọc hiểu.

Không đồng nhất ba hành động:

- **Introduce Parameter Object:** thay một nhóm tham số bằng một object có tên.
- **Introduce Value Object:** tạo kiểu biểu diễn một khái niệm, có thể có bất biến và hành vi liên quan.
- **Extract Class:** di chuyển trách nhiệm/hành vi ra khỏi lớp đang sở hữu chúng.

Ba kỹ thuật có thể kết hợp khi có bằng chứng, nhưng **không phải mọi Parameter Object đều phải tiến hóa thành class domain**.

## 6. Ba kiểu đối tượng dễ bị đánh đồng

| Loại | Mục đích | Ví dụ | Điều cần cảnh giác |
| --- | --- | --- | --- |
| **Value object** | Biểu diễn khái niệm có ý nghĩa và bất biến | `DateRange`, `Money`, `ParcelSpec` | Đừng nhét dữ liệu thay đổi độc lập không thuộc khái niệm |
| **Request / Command object** | Mô tả yêu cầu thực hiện một use case | `CreateShipmentCommand` | Đừng biến nó thành nơi giữ mọi service và trạng thái ứng dụng |
| **Options object** | Gom các lựa chọn cấu hình của một thao tác | `ExportCsvOptions` | Tránh hàng chục flag với tổ hợp vô nghĩa hoặc xung đột |
| **DTO (data transfer object)** | Truyền dữ liệu qua API, hàng đợi hoặc ranh giới hệ thống | `CreateShipmentRequestDto` | Schema bên ngoài không phải lúc nào cũng là mô hình domain phù hợp |

Ví dụ, một `CreateShipmentCommand` có thể chứa `parcel`, `destination`, `serviceLevel` và `requestId` vì đó là **một yêu cầu tạo vận đơn**. Điều này không đồng nghĩa `requestId` thuộc `ParcelSpec`. Các khái niệm có vòng đời khác nhau cần được phân biệt.

~~~typescript
type CreateShipmentCommand = Readonly<{
  parcel: ParcelSpecification;
  destination: Readonly<{
    postalCode: string;
    countryCode: string;
  }>;
  serviceLevel: ServiceLevel;
  requestId: string;
}>;
~~~

Ở đây, `CreateShipmentCommand` gom đầu vào của use case, còn `parcel` đại diện một khái niệm con thực sự. Nếu thông tin địa chỉ có bất biến và thường được dùng ở nhiều luồng, có thể cân nhắc `PostalAddress` riêng. Không thêm tầng object chỉ vì muốn tạo nhiều tên.

## 7. Các trường hợp không nên gom tham số

### 7.1. Các giá trị chỉ tình cờ xuất hiện cùng một chữ ký

~~~typescript
async function chargeOrder(
  orderId: string,
  paymentGateway: PaymentGateway,
  retryPolicy: RetryPolicy
): Promise<void> {
  // ...
}
~~~

Ba tham số không mô tả cùng một đối tượng. `orderId` là định danh nghiệp vụ, `paymentGateway` là dependency, `retryPolicy` là chính sách thực thi. Gom thành `ChargeContext` có thể che khuất trách nhiệm của caller và trộn dữ liệu nghiệp vụ với phụ thuộc hạ tầng.

Nếu đây là phương thức của một application service, có thể cân nhắc **inject dependency qua constructor** và chỉ truyền thông tin khác nhau ở từng yêu cầu. Nhưng đó là quyết định về kiến trúc và vòng đời dependency, **khác với** Introduce Parameter Object.

### 7.2. Một đối tượng “vạn năng” của toàn hệ thống

~~~typescript
// Cảnh báo: tên rộng, không thể hiện một trách nhiệm.
type EverythingContext = {
  user?: User;
  order?: Order;
  paymentGateway?: PaymentGateway;
  database?: DatabaseClient;
  locale?: string;
  retryCount?: number;
  parcel?: ParcelSpecification;
};
~~~

Một object chứa nhiều trường tùy chọn dễ khiến caller tạo dữ liệu không hợp lệ, và hàm phải kiểm tra sự tồn tại của từng trường rồi suy đoán mode thực thi. Dù chữ ký chỉ còn một tham số, độ phức tạp và coupling có thể **tăng lên**.

### 7.3. Tham số có các tổ hợp tùy chọn khác nhau

Giả sử báo giá giao tiêu chuẩn cần ngày dự kiến, còn báo giá giao hẹn giờ cần time slot. Nếu nhét cả hai vào một object có toàn trường `?`, nhiều tổ hợp không hợp lệ có thể xuất hiện. Một union biểu diễn đúng các trường hợp sẽ rõ hơn:

~~~typescript
type DeliveryPreference =
  | { kind: "STANDARD" }
  | { kind: "SCHEDULED"; timeSlotId: string };

function requestDelivery(
  parcel: ParcelSpecification,
  preference: DeliveryPreference
): void {
  if (preference.kind === "SCHEDULED") {
    // timeSlotId tồn tại trong nhánh này.
    console.log(preference.timeSlotId);
  }
}
~~~

Ví dụ minh họa tính an toàn của kiểu dữ liệu; việc chọn lịch giao trong sản phẩm thật có thể cần kiểm tra availability và timezone ở tầng nghiệp vụ.

### 7.4. Tham số ít nhưng mỗi tham số mang một ý nghĩa riêng

Một hàm `convertCurrency(amount: Money, targetCurrency: CurrencyCode)` có hai tham số rõ ràng. Gom chúng thành một object chỉ để có một tham số thường không đem lại giá trị, trừ khi object đó thật sự đại diện một **yêu cầu chuyển đổi** được dùng lại ở nhiều nơi.

### 7.5. Cùng kiểu dữ liệu không có nghĩa cùng ngữ nghĩa

Hai giá trị `startTime` và `endTime` có thể tạo thành `TimeRange`. Nhưng `timeoutMs` và `retryDelayMs` không nên tự gom thành `TimeRange` chỉ vì đều là số mili giây. Đặt tên theo nghiệp vụ chứ không theo kiểu máy.

## 8. Tác động đến code smell khác

**Long Parameter List** có thể liên hệ với những dấu hiệu thiết kế khác, nhưng không thể suy ra chúng chỉ từ số tham số:

| Smell | Mối liên hệ có thể gặp | Bằng chứng cần kiểm chứng |
| --- | --- | --- |
| **Long Method** | Nhiều tham số có thể nuôi một hàm chứa nhiều quyết định độc lập | Hàm có đang tính giá, lưu đơn, gửi mail cùng lúc không? |
| **Large Class** | Nhiều phương thức nhận các bộ tham số khác nhau vì lớp gánh nhiều trách nhiệm | Các phương thức có các lý do thay đổi độc lập không? |
| **Duplicate Code** | Cùng một bộ kiểm tra cân nặng/kích thước bị chép ở nhiều caller | Có thật cùng bất biến và cùng quy tắc không? |
| **Feature Envy** | Hàm liên tục đọc sâu cấu trúc `order.customer.address...` để dựng danh sách tham số | Quy tắc hoặc dữ liệu nên thuộc đối tượng nào? |
| **Shotgun Surgery** | Thêm trường kiện hàng mới buộc đổi nhiều chữ ký và caller | Đây là thay đổi trùng cùng khái niệm hay là nhiều hành vi thực sự khác nhau? |

### 8.1. Data Clumps và Long Parameter List

**Data Clumps** là một dấu hiệu thường được nói đến khi nhiều dữ liệu **lặp đi lặp lại thành cụm** ở các vị trí khác nhau. Chẳng hạn:

~~~typescript
getQuote(weightGrams, lengthCm, widthCm, heightCm);
createLabel(weightGrams, lengthCm, widthCm, heightCm);
checkLimits(weightGrams, lengthCm, widthCm, heightCm);
~~~

Các chuỗi tham số này có thể gợi ý `ParcelMeasurements`. Song phải kiểm tra các nơi có dùng **cùng đơn vị, cùng đối tượng và cùng ý nghĩa** không. Nếu một hàm nhận kích thước bao bì *sau đóng gói*, còn hàm khác nhận kích thước *sản phẩm chưa đóng gói*, gộp chúng không điều kiện có thể làm sai domain.

### 8.2. Shotgun Surgery không chỉ là số vị trí rename

Khi đổi signature, nhiều caller và test phải cập nhật một lần. Đây là chi phí của refactoring. Shotgun Surgery đáng nghi hơn khi **một thay đổi quy tắc nhỏ, lặp lại theo thời gian**, buộc sửa nhiều định nghĩa/logic rải rác vì cùng nhóm tham số không có chủ sở hữu rõ.

Một Parameter Object có thể giảm lan truyền khi thêm một **thuộc tính hợp lệ của cùng khái niệm**. Nhưng nếu mọi hàm phải đổi nghiệp vụ để dùng thuộc tính mới, các thay đổi đó vẫn cần thực hiện; object không tự loại bỏ ảnh hưởng nghiệp vụ thật.

### 8.3. Đừng đưa sai trách nhiệm vào Parameter Object

Nếu `calculateShippingFee` đang thực hiện cả tìm vận đơn, ghi database và gửi thông báo, việc gói tham số lại không giải quyết Long Method hoặc Large Class. Cần xác định **hàm có trách nhiệm gì** trước, sau đó mới chọn những nhóm tham số phản ánh trách nhiệm đó.

## 9. Kỹ thuật refactoring có kiểm soát

Có thể thực hiện theo một chuỗi nhỏ, mỗi bước có bằng chứng rõ:

~~~mermaid
flowchart TD
    A["Xác định yêu cầu và caller thực tế"]
    B["Nhóm tham số theo khái niệm và bất biến"]
    C{"Nhóm có ý nghĩa độc lập?"}
    D["Giữ tham số riêng; xem lại trách nhiệm"]
    E["Định nghĩa Parameter Object nhỏ"]
    F["Viết/giữ test hành vi hiện tại"]
    G["Đổi signature và cập nhật caller"]
    H["Chạy typecheck, test, đối chiếu kết quả"]
    I["Xem có cần value object hoặc validation riêng không"]
    A --> B --> C
    C -->|Không| D
    C -->|Có| E --> F --> G --> H --> I
~~~

### Bước 1 — Ghi hợp đồng hiện hành

Nêu rõ đơn vị, ý nghĩa, giá trị mặc định, nullability, exception, side effect và người dùng hợp đồng. Trong ví dụ phí vận chuyển, `declaredValueVnd` khác `orderTotalVnd`: một giá trị khai báo bảo hiểm chưa chắc bằng tổng thanh toán.

### Bước 2 — Tìm caller và các bộ tham số thường đi cùng nhau

Đọc đường chạy từ màn hình, API, job hoặc message consumer tới phương thức đang xét. Tìm những nơi dựng bộ giá trị từ cùng nguồn dữ liệu và những nơi thực sự chỉ cần một phần. Cần phân biệt cùng tên trường với cùng ý nghĩa.

### Bước 3 — Đặt tên object vừa đủ

Tên như `ParcelSpecification` hoặc `ShippingMeasurements` truyền đạt rõ ràng hơn `Params`. Giữ `serviceLevel` riêng nếu nó đại diện một lựa chọn khác. Nếu object bị phình to vì thêm `userToken`, `db` hoặc `locale` không liên quan, nên dừng và xem lại ranh giới.

### Bước 4 — Giữ nguyên tính toán và hành vi

Thay nhóm tham số bằng object, rồi dùng giá trị qua thuộc tính có tên. Không tự đổi làm tròn, chính sách phí, điều kiện lỗi hoặc ghi dữ liệu cùng bước nếu đó không phải mục đích của ticket.

### Bước 5 — Cập nhật caller theo symbol

Dùng khả năng refactor của IDE khi có, kiểm tra các đường gọi động, reflection và serialization mà công cụ không phát hiện. Mỗi caller phải truyền **cùng dữ liệu với cùng đơn vị** như trước.

### Bước 6 — Xác minh từ bên ngoài

Chạy typecheck, unit test chính sách, integration test ở các luồng nghiệp vụ và kiểm tra kết quả với các đầu vào có giá trị biên. Nếu chỉ sửa kiểu/chữ ký, không cần tạo test “object có năm thuộc tính” vô nghĩa; ưu tiên test bảo vệ **kết quả thật** và **cách dữ liệu được truyền qua ranh giới**.

### Bước 7 — Cân nhắc validation như một thay đổi riêng

Sau khi hành vi cũ đã được giữ nguyên, có thể bổ sung constructor/factory bảo vệ bất biến. Khi đó test rõ đầu vào bị từ chối, thông báo lỗi và phạm vi ảnh hưởng tới dữ liệu trước đây. **Không gọi bước thêm validation là refactoring thuần túy** nếu nó thay đổi kết quả với một nhóm input.

## 10. Kiểm thử trước và sau khi gom tham số

Đối với hàm minh họa, cần kiểm tra **cùng input thì cùng output**. Một bảng test giúp tập trung vào logic có khả năng nhầm khi chuyển từ tham số vị trí sang thuộc tính có tên:

| Kiện hàng | Dịch vụ | Kết quả công thức ví dụ | Điều bảo vệ |
| --- | --- | ---: | --- |
| 1.200g, 30×20×10cm, giá trị 1.500.000đ | STANDARD | 32.000đ | Mapping đủ 5 trường |
| Cùng kiện hàng | EXPRESS | 52.000đ | Mức dịch vụ vẫn là tham số riêng |
| 600g, 20×10×10cm, giá trị 0đ | STANDARD | 25.000đ | Trọng lượng thực lớn hơn quy đổi |
| 1.001g, 20×10×10cm, giá trị 0đ | STANDARD | 30.000đ | Làm tròn lên đơn vị 1.000g |
| 1.000g, 20×10×10cm, giá trị 1.000.001đ | STANDARD | 27.000đ | Phí bảo hiểm làm tròn theo ngưỡng |

Đây là **giá trị của công thức minh họa**, không phải báo giá từ hãng vận chuyển.

Ví dụ Jest cho phiên bản đã gom tham số:

~~~typescript
describe("estimateShippingFeeVnd", () => {
  it.each([
    [{
      weightGrams: 1_200,
      lengthCm: 30,
      widthCm: 20,
      heightCm: 10,
      declaredValueVnd: 1_500_000,
    }, "STANDARD", 32_000],
    [{
      weightGrams: 1_200,
      lengthCm: 30,
      widthCm: 20,
      heightCm: 10,
      declaredValueVnd: 1_500_000,
    }, "EXPRESS", 52_000],
    [{
      weightGrams: 600,
      lengthCm: 20,
      widthCm: 10,
      heightCm: 10,
      declaredValueVnd: 0,
    }, "STANDARD", 25_000],
    [{
      weightGrams: 1_001,
      lengthCm: 20,
      widthCm: 10,
      heightCm: 10,
      declaredValueVnd: 0,
    }, "STANDARD", 30_000],
    [{
      weightGrams: 1_000,
      lengthCm: 20,
      widthCm: 10,
      heightCm: 10,
      declaredValueVnd: 1_000_001,
    }, "STANDARD", 27_000],
  ] as const)("quotes parcel %#", (parcel, level, expected) => {
    expect(estimateShippingFeeVnd(parcel, level)).toBe(expected);
  });
});
~~~

Ở đây, `it.each` chứa các tuple có literal chuỗi tương thích với `ServiceLevel`. Trong dự án thật, test cần kiểm tra thêm **caller lập đúng `ParcelSpecification` từ nguồn dữ liệu**, vì một hàm tính đúng vẫn có thể nhận sai trường khi mapping API.

### Kiểm thử theo lớp trách nhiệm

| Tầng kiểm thử | Bảo vệ điều gì? |
| --- | --- |
| Unit test của hàm tính phí | Cùng dữ liệu, cùng công thức và kết quả; ranh giới làm tròn |
| Unit test của value object (nếu được thêm) | Input hợp lệ, bất biến, xử lý dữ liệu sai |
| Test mapper/controller | Phân biệt `weightGrams` với `weightKg`, `declaredValueVnd` với tổng đơn |
| Integration test của báo giá/đặt vận đơn | Kết quả được truyền đúng qua các component |
| Contract test (nếu object đi qua API) | Schema/field, version và tính tương thích với consumer |

**Chú ý:** coverage cao không chứng minh mapping đúng. Hai trường số có thể bị hoán đổi mà test chỉ kiểm tra “không lỗi” vẫn xanh. Cần assert trên những ví dụ có giá trị dễ phân biệt và các ranh giới nghiệp vụ.

## 11. Cân nhắc API đã có người dùng và việc triển khai từng giai đoạn

Đổi tham số của một hàm **nội bộ** và cập nhật hết caller trong cùng repository thường đơn giản. Nhưng với hàm đã export, SDK, thư viện được nhiều đội dùng hoặc endpoint công khai, thay đổi chữ ký có thể làm consumer cũ không biên dịch hoặc gửi dữ liệu sai.

### 11.1. Giữ wrapper tạm thời khi cần tương thích

Một cách chuyển đổi là đưa hàm mới vào và để hàm cũ ủy quyền, với điều kiện **giữ nguyên ý nghĩa của dữ liệu**:

~~~typescript
// Hàm mới theo khái niệm kiện hàng.
function estimateFeeFromParcelVnd(
  parcel: ParcelSpecification,
  serviceLevel: ServiceLevel
): number {
  const {
    weightGrams, lengthCm, widthCm, heightCm, declaredValueVnd
  } = parcel;
  const volumetricGrams =
    Math.ceil((lengthCm * widthCm * heightCm) / 5);
  const billableGrams = Math.max(weightGrams, volumetricGrams);
  const transportFeeVnd =
    (serviceLevel === "EXPRESS" ? 40_000 : 20_000) +
    Math.ceil(billableGrams / 1_000) * 5_000;
  const insuranceFeeVnd =
    Math.ceil(declaredValueVnd / 1_000_000) * 1_000;

  return transportFeeVnd + insuranceFeeVnd;
}

/** @deprecated Dùng estimateFeeFromParcelVnd. */
function estimateShippingFeeVnd(
  weightGrams: number,
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  declaredValueVnd: number,
  serviceLevel: ServiceLevel
): number {
  return estimateFeeFromParcelVnd({
    weightGrams, lengthCm, widthCm, heightCm, declaredValueVnd
  }, serviceLevel);
}
~~~

Đoạn trên là **một ví dụ chuyển đổi thay thế**, không ghép nguyên xi với các đoạn cùng tên ở phần trước. Khi các caller đã chuyển sang tên mới và chính sách tương thích cho phép, có thể xóa wrapper. Không giữ hai bản tính phí độc lập với công thức dễ lệch nhau.

### 11.2. Đừng tự biến refactoring nội bộ thành thay đổi schema

`ParcelSpecification` có thể là kiểu nội bộ nhưng API bên ngoài vẫn đang gửi:

~~~json
{
  "weightGrams": 1200,
  "lengthCm": 30,
  "widthCm": 20,
  "heightCm": 10,
  "declaredValueVnd": 1500000,
  "serviceLevel": "STANDARD"
}
~~~

Một controller có thể chuyển JSON phẳng vào object nội bộ. Việc gom tham số trong code **không bắt buộc** client phải gửi JSON lồng `parcel`. Nếu muốn đổi request schema công khai, cần quyết định tương thích, chuyển đổi phiên bản, cập nhật client, test contract và kế hoạch triển khai riêng.

### 11.3. Không tạo trùng dữ liệu làm nguồn sự thật mơ hồ

Nếu `ParcelSpecification` vừa chứa `weightGrams` vừa chứa `billableWeightGrams` tính từ kích thước, hệ thống có thể có hai nguồn không đồng nhất khi một trường đổi. Hãy cân nhắc tính giá trị dẫn xuất qua hàm/property; chỉ lưu snapshot dẫn xuất khi nghiệp vụ thực sự cần **đóng băng kết quả tại thời điểm chốt giá**.

## 12. Chỉ số và bằng chứng để đánh giá cải thiện

Trước và sau refactoring, không chỉ so sánh “từ sáu tham số xuống hai tham số”:

| Tín hiệu | Trước | Sau nên kiểm tra | Cách diễn giải |
| --- | --- | --- | --- |
| Số tham số vị trí dễ nhầm | 5 `number` liên tiếp | 1 `ParcelSpecification` có tên trường | Giảm nguy cơ đảo vị trí |
| Bộ dữ liệu lặp ở caller | Nhiều nơi dựng riêng cùng bộ trường | Dùng một khái niệm nhất quán | Có thể giảm data clump |
| Vị trí chứa validation | Rải rác hoặc không rõ | Một nơi sở hữu bất biến (nếu được thêm) | Cần test dữ liệu không hợp lệ |
| Mức phụ thuộc | Caller biết nhiều trường rời rạc | Caller biết đúng object cần dùng | Có thể giảm chi tiết ở biên; cũng có thể tăng nếu object quá rộng |
| Độ dễ đọc | Caller phải tra chữ ký hàm | Tên thuộc tính hiển thị ngay | Đánh giá qua review của người thực sự sửa code |
| Số thay đổi khi thêm thuộc tính | Nhiều signature/caller phải sửa | Có thể tập trung ở nơi tạo và dùng object | Không tránh được thay đổi có ý nghĩa nghiệp vụ |
| Kết quả đầu ra | Bộ test hiện có | Không đổi với dữ liệu tương đương | Điều kiện bắt buộc của refactoring thuần |

Một đối tượng tham số quá lớn có thể làm **fan-out** và coupling của người dùng tăng. Nếu mọi caller nhận cả dữ liệu riêng tư hoặc trường không liên quan, “ít tham số” chỉ là lợi ích bề ngoài.

Hãy đánh giá cùng những yếu tố ngữ cảnh: nhóm dữ liệu có ổn định không, thường thay đổi cùng nhau không, có giúp gọi hàm đúng hơn không, và các test có còn thể hiện rõ ý định không?

## 13. Bẫy phổ biến khi tạo Parameter Object

### Bẫy 1: Gom mọi thứ chỉ vì chữ ký dài

`User`, `Database`, `RetryPolicy`, `Logger` và `timeoutMs` không trở thành một khái niệm chỉ vì đứng cạnh nhau. Một `Context` quá rộng tạo rủi ro trách nhiệm và bảo trì mới.

### Bẫy 2: Dùng object để né thiết kế API

Chuyển `doEverything(a, b, c, d, e)` thành `doEverything(params)` không làm phương thức có một trách nhiệm. Nếu chính phương thức mắc Long Method hoặc Large Class, hãy xử lý phạm vi trách nhiệm.

### Bẫy 3: Bỏ quên đơn vị đo

`weight` có thể là gram, kilogram hoặc pound; `amount` có thể là VND, USD hoặc cent. Object chỉ an toàn khi tên và kiểu thể hiện rõ **đơn vị/ý nghĩa**; có thể dùng branded types hoặc value object khi hệ thống cần kiểm soát mạnh hơn.

### Bẫy 4: Tạo constructor nhiều tham số vị trí tương tự lỗi cũ

~~~typescript
// Vẫn dễ đảo vị trí các giá trị number.
new ParcelSpec(1_200, 30, 20, 10, 1_500_000);
~~~

Một constructor nhận object có tên trường như `new ParcelSpec({ weightGrams: ..., ... })` tránh tái tạo chính vấn đề vừa giải quyết. Trường hợp cần nhiều bước xác thực có thể dùng factory với thông báo lỗi phù hợp.

### Bẫy 5: Dùng object mutable như trạng thái toàn cục

Một caller đổi `parcel.widthCm` sau khi hàm khác đã tính phí có thể tạo kết quả không nhất quán. Cần quy định cách tạo phiên bản mới hoặc chốt snapshot khi hợp đồng yêu cầu. `Readonly` chỉ là kiểm tra kiểu; runtime vẫn cần kỷ luật dữ liệu hoặc cơ chế bảo vệ phù hợp.

### Bẫy 6: Trộn dữ liệu đến từ nhiều thời điểm

Giá trị khai báo ở bước báo giá, trọng lượng đo khi nhận hàng và phí thực thu ở bước giao có thể là **các snapshot khác nhau**. Không dùng một object “kiện hàng” duy nhất để đại diện mọi giai đoạn nếu ý nghĩa và mức tin cậy dữ liệu thay đổi. Hãy phân biệt model dự kiến với model đã xác nhận khi nghiệp vụ cần.

### Bẫy 7: Gộp các khái niệm nhìn giống nhưng có hiệu lực khác

Một `DateRange` cho lịch sử giao hàng và một `DateRange` cho kỳ kế toán có thể có khác biệt về timezone, biên khoảng và tính bao hàm ngày. Không tự chia sẻ value object chỉ vì cả hai chứa `start` và `end`; cần kiểm tra hợp đồng.

### Bẫy 8: Thêm validation trong cùng PR rồi gọi đó là “không đổi hành vi”

Nếu trước đây input bằng 0 được trả phí, sau này constructor ném lỗi, đó là thay đổi. Nó có thể đúng và cần thiết, nhưng phải có yêu cầu, test và đánh giá tác động riêng.

### Bẫy 9: Đọc số lượng tham số như thước đo chất lượng tuyệt đối

Một hàm có bốn tham số rõ ràng, ít thay đổi và dễ test có thể tốt hơn hàm nhận một object với 30 trường tùy chọn. Độ dài danh sách chỉ là tín hiệu ban đầu.

## 14. Bài tập tự kiểm tra

### Tình huống A — Nhóm nào có cùng ý nghĩa?

Một hàm có chữ ký:

~~~typescript
function createDelivery(
  recipientName: string,
  recipientPhone: string,
  street: string,
  cityCode: string,
  parcelWeightGrams: number,
  requestedLevel: ServiceLevel,
  requestId: string
): Promise<void> {
  throw new Error("Illustrative only");
}
~~~

**Yêu cầu:** Đề xuất một hoặc hai nhóm có ý nghĩa, nêu tham số nào nên giữ riêng.

**Gợi ý:** `recipientName`, `recipientPhone` và địa chỉ có thể đại diện `Recipient` hoặc nhóm `RecipientContact` + `Address` tùy domain. `parcelWeightGrams` thuộc `ParcelSpecification` nếu còn thông số kiện hàng khác; `requestedLevel` là lựa chọn dịch vụ; `requestId` là thông tin theo dõi/idempotency. Không gom tất cả thành `DeliveryContext` chỉ để còn một tham số.

### Tình huống B — Năm giá trị xuất hiện cùng nhau nhưng khác nghĩa

`generateAuditReport(startDate, endDate, customerId, logger, database)` có năm tham số. Có nên tạo `AuditParams` chứa cả năm?

**Gợi ý:** `startDate` và `endDate` có thể là `DateRange` nếu chia sẻ quy tắc biên và timezone. `logger` và `database` là dependency, có thể cấu hình qua constructor. `customerId` là filter độc lập. Không cần một object trộn các vai trò.

### Tình huống C — Một bộ dữ liệu được truyền qua ba hàm

`estimateRate(weightGrams, lengthCm, widthCm, heightCm)`, `checkParcelLimit(...)` và `createParcelLabel(...)` đều nhận đúng bốn thông số kiện hàng.

**Yêu cầu:** Nêu bằng chứng cần kiểm chứng trước khi tạo `ParcelMeasurements`.

**Gợi ý:** Các hàm có dùng cùng đơn vị và cùng thời điểm đo không? Có phải trọng lượng trước đóng gói khác sau đóng gói? Có chung bất biến không? Các caller có thực sự tạo và truyền bộ dữ liệu như một khối không? Nếu cùng ngữ nghĩa, Introduce Parameter Object là ứng viên mạnh.

### Tình huống D — Type an toàn nhưng runtime chưa an toàn

`ParcelSpecification` được khai báo `Readonly`. Một request từ HTTP gửi `weightGrams: -5`. Đối tượng có chắc hợp lệ?

**Gợi ý:** Không. TypeScript kiểm tra trong quá trình phát triển, không validate JSON tại runtime. Cần xác thực dữ liệu tại ranh giới hoặc khi tạo value object. Việc bắt đầu từ chối dữ liệu trước đây được chấp nhận phải được mô tả như thay đổi hành vi.

### Tình huống E — Public API

Một SDK đang xuất hàm `estimateFeeVnd(weight, length, width, height, value, level)` cho nhiều ứng dụng. Nhóm muốn chuyển sang `estimateFeeFromParcelVnd(parcel, level)`.

**Yêu cầu:** Nêu cách rollout có kiểm soát.

**Gợi ý:** Giữ wrapper tên và chữ ký cũ ủy quyền cho hàm mới nếu cần tương thích; thêm test kết quả tương đương; cập nhật caller theo giai đoạn; đánh dấu deprecated, truyền thông và loại bỏ ở phiên bản được phép. Không cần đổi schema JSON nếu chỉ refactor nội bộ của SDK.

### Tình huống F — “Ít tham số hơn” nhưng coupling lớn hơn

Một phương thức cũ nhận `amountVnd` và `customerTier`. Phiên bản mới nhận cả `Order`, rồi tự tìm `order.customer.account.tier` và `order.pricing.total`. Điều gì đáng nghi?

**Gợi ý:** Phương thức giờ biết cấu trúc sâu của `Order` và `Customer`; đây có thể là **Feature Envy** hoặc coupling cao hơn. Một object nhỏ thể hiện đúng dữ liệu cần thiết có thể thích hợp hơn việc truyền cả aggregate. Cần xem ai nên sở hữu quyết định để chọn ranh giới đúng.

## 15. Checklist trước khi áp dụng Introduce Parameter Object

- [ ] Tôi đã đọc **caller và use case** đang sử dụng danh sách tham số.
- [ ] Tôi phân biệt rủi ro do tham số vị trí với vấn đề **trách nhiệm của hàm**.
- [ ] Các giá trị được gom thể hiện **một khái niệm có tên**, không chỉ cùng kiểu dữ liệu.
- [ ] Nhóm có vòng đời, bất biến hoặc mối quan hệ nghiệp vụ có thể giải thích.
- [ ] Tôi không kéo dependency, trạng thái toàn cục và các dữ liệu không liên quan vào object.
- [ ] Kiểu hoặc class mới có thuộc tính/đơn vị rõ; không tạo constructor vị trí khó đọc tương tự.
- [ ] Tôi quyết định rõ object nào chỉ là **dữ liệu**, object nào thật sự cần **validation/hành vi**.
- [ ] Tôi giữ nguyên kết quả và side effect ở bước refactoring thuần túy.
- [ ] Tôi có test bảo vệ giá trị biên, điều kiện làm tròn và mapping từ nguồn dữ liệu.
- [ ] Tôi xác nhận code gọi động, export/public API, DTO và schema có bị ảnh hưởng hay không.
- [ ] Tôi đã lập cách chuyển đổi tương thích nếu có consumer chưa thể cập nhật cùng lúc.
- [ ] Sau thay đổi, caller dễ hiểu hơn và phạm vi phụ thuộc không tăng vô lý.
- [ ] Tôi sẵn sàng **giữ tham số riêng** nếu chúng không thật sự thuộc một nhóm có ý nghĩa.

## 16. Kết luận

**Tạo đối tượng tham số là cách đặt tên cho một nhóm giá trị cùng diễn đạt một khái niệm.** Giá trị cốt lõi không phải biến sáu tham số thành một object, mà là làm rõ ý nghĩa dữ liệu, giảm lỗi đảo vị trí, gom quy tắc hợp lệ và tạo ranh giới ổn định hơn khi yêu cầu thay đổi.

Chỉ nên áp dụng khi có bằng chứng về sự gắn kết của nhóm, caller và hợp đồng hiện tại. Một `ParcelSpecification` nhỏ có tên trường và đơn vị rõ là ứng viên tốt; một `EverythingContext` chứa mọi trạng thái và dependency là dấu hiệu cần xem lại. Khi refactor, hãy bảo vệ hành vi bằng test, cân nhắc tương thích với người dùng API và tách riêng các thay đổi validation hoặc chính sách mới. Đó là cách xử lý **Long Parameter List** theo ngữ cảnh, phù hợp với tư duy chẩn đoán code smell thay vì sửa mã máy móc.
