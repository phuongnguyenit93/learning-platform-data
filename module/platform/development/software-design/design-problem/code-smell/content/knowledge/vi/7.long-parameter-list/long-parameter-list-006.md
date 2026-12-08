# Truyền đối tượng phù hợp mà không làm lộ quá nhiều dữ liệu

## Mục tiêu học tập

**Long Parameter List (Danh sách tham số dài)** xuất hiện khi một hàm hoặc phương thức nhận nhiều tham số đến mức người đọc khó biết mỗi giá trị có ý nghĩa gì, giá trị nào phải đi cùng nhau, hoặc những thay đổi nào sẽ lan sang các bên gọi. Một hướng refactoring phổ biến là **truyền đối tượng thay cho nhiều giá trị rời rạc**. Tuy nhiên, truyền nguyên một đối tượng lớn có thể tạo ra vấn đề khác: hàm nhận được nhiều dữ liệu hơn mức cần thiết, phụ thuộc vào cấu trúc nội bộ của đối tượng và dễ vô tình sử dụng thông tin không liên quan.

Bài học thuộc chương **Danh sách tham số dài**, tập trung vào câu hỏi: **“Nên truyền đối tượng nào để làm rõ ý nghĩa của lời gọi mà vẫn giới hạn dữ liệu và sự phụ thuộc?”** Đây là một phần của quá trình chẩn đoán code smell trong thiết kế phần mềm: giống như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, số lượng tham số là tín hiệu cần điều tra, không phải lệnh tự động refactoring. Cần dựa vào ngữ cảnh, hợp đồng, test và bằng chứng bảo trì để chọn cách xử lý.

Sau bài này, bạn có thể:

- Phân biệt **nhóm dữ liệu có ý nghĩa** với các giá trị tình cờ được truyền chung.
- Chọn giữa `Introduce Parameter Object`, `Preserve Whole Object`, tạo **đối tượng đầu vào chuyên biệt**, hoặc giữ nguyên tham số đơn giản.
- Giảm dữ liệu bị lộ qua ranh giới hàm/lớp, nhất là thông tin nhạy cảm và trạng thái nội bộ không liên quan.
- Phân tích tác động của refactoring tới kiểu dữ liệu, caller, validation, trạng thái và tính tương thích.
- Viết test để chứng minh kết quả và hiệu ứng quan sát được không thay đổi ngoài ý định.

## 1. Nhận diện vấn đề: nhiều tham số gây khó theo cách nào?

Ví dụ:

```ts
createShippingQuote(
  orderId,
  customerId,
  recipientName,
  recipientPhone,
  districtCode,
  region,
  weightGrams,
  fragile,
  subtotalVnd,
  isGold,
  requestId
);
```

Một lời gọi như vậy gây ra những câu hỏi khó trả lời khi chỉ nhìn call site:

- `region` và `districtCode` có quan hệ gì? Phải nhất quán với nhau không?
- `subtotalVnd` là tổng tiền hàng, giá sau ưu đãi hay số tiền cần thanh toán?
- `isGold` có cần thiết cho việc lập báo giá, hay chỉ cần **quyền lợi vận chuyển** đã được xác định?
- `recipientPhone` có cần đến trong công thức phí vận chuyển không?
- Khi thêm một trường địa chỉ, liệu mọi caller đều phải đổi chữ ký?
- Có thể đổi nhầm hai tham số cùng kiểu `string` hoặc `number` mà TypeScript vẫn biên dịch không?

**Rủi ro nằm ở quan hệ giữa các tham số và trách nhiệm của hàm**, chứ không có một con số cố định mà vượt qua là chắc chắn có lỗi.

| Dấu hiệu quan sát | Tác động có thể xảy ra | Cần xác minh |
| --- | --- | --- |
| Nhiều tham số cùng kiểu nguyên thủy | Đảo thứ tự giá trị mà compiler không phát hiện | Call sites, test tình huống giá trị dễ nhầm |
| Cùng một cụm tham số lặp ở nhiều hàm | Thay cấu trúc dữ liệu phải sửa nhiều chữ ký | Cụm có cùng ngữ nghĩa và cùng quy tắc không? |
| Hàm nhận nhiều thông tin không dùng | Bên nhận biết quá nhiều dữ liệu; nguy cơ phụ thuộc ngầm | Thực sự dùng gì, kể cả thông qua helper? |
| Truyền nguyên entity lớn qua nhiều tầng | Hạ tầng hoặc policy phụ thuộc cấu trúc nội bộ domain | Có thể dùng value object, kết quả truy vấn hoặc projection nhỏ? |
| Nhiều cờ boolean | Caller khó hiểu kết hợp `true/false` và trạng thái không hợp lệ | Có thể thay bằng enum, command hoặc policy rõ nghĩa? |
| Tham số tăng sau mỗi yêu cầu mới | Hợp đồng hàm lan rộng, caller sửa hàng loạt | Hàm đang nhận nhiều trách nhiệm hay thiếu mô hình dữ liệu? |

Danh sách ngắn vẫn có thể khó hiểu, chẳng hạn `transfer(200, 300, true, false)`. Danh sách tương đối dài nhưng gồm các tham số có ý nghĩa độc lập và được khai báo rõ ở một API cấp thấp đôi khi vẫn phù hợp.

## 2. Nguyên tắc chọn đối tượng: đúng khái niệm, đúng phạm vi

Không nên biến:

```ts
sendNotice(email, locale, templateId, orderId);
```

thành:

```ts
sendNotice(customer, order, systemConfig, applicationContext);
```

chỉ vì lời gọi mới ngắn hơn. Phiên bản sau có ít tham số nhưng bên gửi thông báo phải nhìn thấy toàn bộ `customer`, `order` và `systemConfig`. Nó trở nên phụ thuộc vào những đối tượng lớn, có thể chứa mật khẩu băm, thông tin thanh toán, chi tiết đơn hàng hoặc cấu hình không liên quan.

Một đối tượng được truyền đi nên đáp ứng các tiêu chí:

1. **Có một ý nghĩa rõ ràng:** ví dụ `DeliveryAddress`, `ParcelSpec`, `ShippingBenefit`, `PaymentCommand`.
2. **Chỉ chứa dữ liệu bên nhận thực sự cần:** phù hợp với nhiệm vụ cụ thể, không phải toàn bộ state có sẵn ở caller.
3. **Diễn đạt hợp đồng:** đơn vị tiền, đơn vị khối lượng, ý nghĩa thời điểm, trường bắt buộc và trường tùy chọn.
4. **Giữ bất biến tại đúng nơi sở hữu:** nếu dữ liệu có quy tắc hợp lệ, kiểm tra tại biên hoặc value object phù hợp.
5. **Giảm sự thay đổi dây chuyền:** thay chi tiết nội bộ entity không bắt mọi hàm sử dụng projection phải sửa theo.
6. **Không tạo phụ thuộc vòng và I/O ngầm:** hàm tính toán không nên phải truy vấn database chỉ vì được truyền một aggregate có nhiều method.

### So sánh bốn cách truyền đầu vào

| Cách | Khi nên cân nhắc | Rủi ro nếu áp dụng máy móc |
| --- | --- | --- |
| **Giữ tham số riêng** | Ít tham số, độc lập, dễ hiểu; giá trị nguyên thủy là hợp đồng phù hợp | Call site khó đọc nếu nhiều giá trị cùng kiểu |
| **Introduce Parameter Object** | Một nhóm giá trị đi cùng nhau, đại diện một khái niệm ổn định | Tạo “túi dữ liệu” thiếu ý nghĩa hoặc nhồi thêm mọi field theo thời gian |
| **Preserve Whole Object** | Bên nhận thực sự xử lý **chính đối tượng đó**, hiểu và cần hành vi của nó | Bên nhận bị lộ quá nhiều state; phụ thuộc domain entity không cần thiết |
| **Projection/command chuyên biệt** | Bên nhận chỉ cần một phần dữ liệu, nhất là qua ranh giới module | Phải ánh xạ và duy trì hợp đồng projection, tránh tạo nhiều DTO trùng vô ích |

Một số kỹ thuật liên quan như `Replace Parameter with Query` có thể rút danh sách tham số khi giá trị lấy từ một đối tượng đã có. Nhưng chúng có thể làm phụ thuộc trở nên **ẩn**, gây khó test và làm tăng truy cập I/O. Chỉ sử dụng nếu nguồn dữ liệu rõ, ổn định và phép truy vấn không tạo tác dụng phụ ngoài ý muốn.

## 3. Ví dụ xuyên suốt: lập báo giá vận chuyển

Giả sử một hệ thống có hàm tạo báo giá. Bản rút gọn dưới đây dùng TypeScript và cố ý đặt nhiều tham số để dễ quan sát vấn đề:

```ts
type Region = "INNER" | "OUTER";

async function createShippingQuote(
  orderId: string,
  customerId: string,
  recipientName: string,
  recipientPhone: string,
  districtCode: string,
  region: Region,
  weightGrams: number,
  fragile: boolean,
  subtotalVnd: number,
  isGold: boolean,
  requestId: string
): Promise<number> {
  const baseVnd = region === "INNER" ? 20_000 : 35_000;
  const weightFeeVnd = Math.ceil(weightGrams / 500) * 2_000;
  const fragileFeeVnd = fragile ? 5_000 : 0;
  const regularFeeVnd = baseVnd + weightFeeVnd + fragileFeeVnd;
  const feeVnd =
    isGold && subtotalVnd >= 100_000 ? 0 : regularFeeVnd;

  await shippingQuoteRepo.save({
    orderId,
    customerId,
    recipientName,
    recipientPhone,
    districtCode,
    region,
    weightGrams,
    fragile,
    subtotalVnd,
    isGold,
    requestId,
    feeVnd
  });

  return feeVnd;
}
```

**Giả định của ví dụ:** tiền ở dạng số nguyên VND; phí cơ bản phụ thuộc khu vực; phí cân nặng tính theo mỗi 500 g, làm tròn lên; hàng dễ vỡ có phụ phí; khách GOLD được miễn phí nếu tổng tiền hàng từ 100.000 VND. Đây là công thức minh họa, không phải chính sách vận chuyển tiêu chuẩn. Đầu vào đã được validation trước khi đến đoạn mã này; không suy ra rằng code production có thể bỏ qua validation.

### 3.1. Phân loại tham số theo người dùng dữ liệu

| Nhóm | Giá trị | Dùng tại đâu? | Cần lộ cho bộ tính phí? |
| --- | --- | --- | --- |
| Nhận dạng, truy vết | `orderId`, `customerId`, `requestId` | Ghi nhận báo giá, liên kết nghiệp vụ | **Không** |
| Liên hệ người nhận | `recipientName`, `recipientPhone` | Lưu và xử lý giao nhận | **Không** |
| Điểm đến | `districtCode`, `region` | Lưu địa chỉ; `region` tính phí | Chỉ `region` |
| Kiện hàng | `weightGrams`, `fragile` | Tính phí và lưu chi tiết kiện | **Có** |
| Chính sách | `subtotalVnd`, `isGold` | Quyết định miễn phí | Có, nhưng nên là quyền lợi vận chuyển thay vì loại khách hàng nếu nghiệp vụ cho phép |

Lời giải vội vàng là tạo một `ShippingEverythingRequest` chứa cả 11 trường và truyền nguyên đối tượng ấy qua mọi tầng. Call site đúng là ngắn hơn, nhưng **bộ tính phí vẫn nhìn thấy tên, số điện thoại, định danh khách hàng và request ID**, dù chúng không tham gia công thức.

### 3.2. Xác định ranh giới dữ liệu

Nên phân biệt hai trách nhiệm:

- **Điều phối tạo báo giá:** nhận dữ liệu cần ghi nhận, xác định quyền lợi, gọi bộ tính phí, lưu kết quả.
- **Tính phí vận chuyển:** chỉ cần khu vực tính phí, đặc điểm kiện hàng, tổng tiền và quyền lợi vận chuyển.

Mô hình phụ thuộc mong muốn:

```mermaid
flowchart LR
    API["API / Application service"] --> CMD["CreateShippingQuoteCommand"]
    CMD --> COORD["Shipping quote coordinator"]
    COORD --> RATE["calculateShippingFee"]
    COORD --> STORE["Shipping quote repository"]
    RATE --> IN["ShippingRateInput"]
    IN --> PARCEL["ParcelSpec"]
    IN --> BENEFIT["ShippingBenefit"]
```

Sơ đồ là cách mô tả **ranh giới dữ liệu**; chưa bàn tới transaction, mạng hoặc lưu trữ cụ thể.

## 4. Cải tiến bước một: gom các giá trị có ý nghĩa

Thay 11 tham số rời rạc bằng command có cấu trúc:

```ts
type Region = "INNER" | "OUTER";

type Recipient = Readonly<{
  name: string;
  phone: string;
}>;

type Destination = Readonly<{
  districtCode: string;
  region: Region;
}>;

type ParcelSpec = Readonly<{
  weightGrams: number;
  fragile: boolean;
}>;

type ShippingBenefit = Readonly<{
  freeShippingEligible: boolean;
}>;

type CreateShippingQuoteCommand = Readonly<{
  orderId: string;
  customerId: string;
  requestId: string;
  recipient: Recipient;
  destination: Destination;
  parcel: ParcelSpec;
  subtotalVnd: number;
  isGoldAtQuoteTime: boolean;
}>;
```

Các cấu trúc này phản ánh **nhóm có ý nghĩa**: người nhận, điểm đến, kiện hàng, quyền lợi vận chuyển và lệnh tạo báo giá. Cách đặt tên giúp người review hiểu mối quan hệ của dữ liệu trước khi đọc thuật toán.

Ở tầng điều phối, `CreateShippingQuoteCommand` có thể cần tên và điện thoại để ghi báo giá. Nhưng **không nên truyền toàn bộ command cho bộ tính phí**. Bước một mới xử lý vấn đề khó đọc ở call site; bước tiếp theo xử lý **phạm vi dữ liệu mà từng thành phần được biết**.

Lưu ý: `Readonly<T>` của TypeScript chỉ ngăn một số phép gán trong kiểm tra kiểu tại thời điểm biên dịch, không tự bảo đảm bất biến sâu khi chạy. Với dữ liệu đến từ API, vẫn cần kiểm tra runtime, chuẩn hóa và xử lý bản sao thích hợp.

## 5. Cải tiến bước hai: tạo đầu vào tối thiểu cho phép tính

Xác định hợp đồng của hàm tính phí:

```ts
type ShippingRateInput = Readonly<{
  region: Region;
  parcel: ParcelSpec;
  subtotalVnd: number;
  benefit: ShippingBenefit;
}>;

function calculateShippingFee(input: ShippingRateInput): number {
  const baseVnd = input.region === "INNER" ? 20_000 : 35_000;
  const weightFeeVnd =
    Math.ceil(input.parcel.weightGrams / 500) * 2_000;
  const fragileFeeVnd = input.parcel.fragile ? 5_000 : 0;
  const regularFeeVnd = baseVnd + weightFeeVnd + fragileFeeVnd;

  return input.benefit.freeShippingEligible
      && input.subtotalVnd >= 100_000
    ? 0
    : regularFeeVnd;
}
```

Bộ tính phí **không nhận** `customerId`, `recipientPhone`, `requestId` hay tên người nhận. Nó cũng không cần biết khách có hạng GOLD hay không: một thành phần sở hữu quy tắc khách hàng có thể chuyển hạng thành **quyền lợi vận chuyển** trước khi gọi.

Sau đó, tầng điều phối truyền những dữ liệu cần thiết:

```ts
async function createShippingQuote(
  command: CreateShippingQuoteCommand
): Promise<number> {
  // Giữ nguyên quy tắc cũ: GOLD là điều kiện hưởng miễn phí.
  const benefit: ShippingBenefit = {
    freeShippingEligible: command.isGoldAtQuoteTime
  };
  const feeVnd = calculateShippingFee({
    region: command.destination.region,
    parcel: command.parcel,
    subtotalVnd: command.subtotalVnd,
    benefit
  });

  await shippingQuoteRepo.save({
    orderId: command.orderId,
    customerId: command.customerId,
    recipientName: command.recipient.name,
    recipientPhone: command.recipient.phone,
    districtCode: command.destination.districtCode,
    region: command.destination.region,
    weightGrams: command.parcel.weightGrams,
    fragile: command.parcel.fragile,
    subtotalVnd: command.subtotalVnd,
    isGold: command.isGoldAtQuoteTime,
    requestId: command.requestId,
    feeVnd
  });

  return feeVnd;
}
```

Đoạn mã trên **giữ nguyên quy tắc minh họa**: giá trị `isGold` tại thời điểm lập báo giá vẫn được ghi vào bản lưu trữ; tầng điều phối chỉ chuyển giá trị ấy thành `ShippingBenefit` cho bộ tính phí. Nhờ đó bộ tính phí không biết hạng khách hàng, còn dữ liệu lịch sử giữ đúng ý nghĩa ban đầu. Cần xác minh giá trị `isGoldAtQuoteTime` được lấy từ nguồn nghiệp vụ đáng tin cậy, không mặc định tin một cờ do client tự khai báo.

Nếu sau này quyền lợi miễn phí còn đến từ voucher, chiến dịch hoặc chương trình khác, `isGoldAtQuoteTime` và `freeShippingEligible` sẽ **không còn tương đương**. Khi ấy cần thay đổi chính sách tạo quyền lợi có chủ đích và tiếp tục lưu riêng hạng khách hàng nếu hợp đồng dữ liệu yêu cầu; không được âm thầm ghi `freeShippingEligible` vào cột `isGold`. Đây là ví dụ cho thấy **truyền đối tượng phù hợp phải giữ nguyên ý nghĩa dữ liệu ở mọi ranh giới**.

## 6. Nên truyền cả đối tượng gốc khi nào?

`Preserve Whole Object` có ích khi một tập giá trị vốn là **cùng một đối tượng hợp lệ**, và bên nhận cần tương tác với chính đối tượng ấy.

Ví dụ, nếu `calculateBoundingBox` cần toàn bộ cấu trúc `Rectangle` cùng các bất biến chiều rộng/chiều cao, nhận một `Rectangle` có thể rõ nghĩa hơn việc nhận `x`, `y`, `width`, `height` rời rạc. Điều kiện là đối tượng này thuộc **hợp đồng tự nhiên của phép tính**.

Nhưng nếu một hàm chỉ cần hạng khách hàng để quyết định quyền lợi vận chuyển, **đừng truyền cả `CustomerAccount`** có dữ liệu khác:

```ts
// Có nguy cơ lộ dữ liệu và làm rộng phụ thuộc:
function calculateShippingFeeForCustomer(
  customer: CustomerAccount,
  parcel: ParcelSpec,
  region: Region,
  subtotalVnd: number
) {
  // Được nhìn thấy mọi public field/method trên CustomerAccount.
}
```

Cách hẹp hơn là để nơi sở hữu khách hàng cung cấp **kết quả nghiệp vụ phù hợp**:

```ts
// Ví dụ: thành phần quản lý khách hàng diễn giải policy hiện hành.
const benefit: ShippingBenefit = {
  freeShippingEligible: customer.shippingBenefit().eligible
};

const feeVnd = calculateShippingFee({
  region,
  parcel,
  subtotalVnd,
  benefit
});
```

Trong ví dụ này, `customer.shippingBenefit()` là API giả định. Nếu quyền lợi phụ thuộc ngày áp dụng, kênh bán hoặc phiên bản chính sách, phương thức cần nhận ngữ cảnh tương ứng và được kiểm chứng bằng test.

Câu hỏi thực dụng là: **“Bên nhận có cần chính đối tượng và các bất biến của nó, hay chỉ cần một kết quả/ảnh chụp được tính từ đối tượng?”** Trả lời câu đó trước khi dùng `Preserve Whole Object`.

## 7. Không đồng nhất “type hẹp” với “ít dữ liệu thực sự được truyền”

Một lỗi tinh vi trong TypeScript là tưởng rằng dùng `Pick` hoặc interface nhỏ sẽ tự cắt bớt dữ liệu khi chạy.

```ts
type ContactSummary = Pick<CustomerAccountDto, "id" | "tier">;

// Kiểu khai báo hẹp, nhưng giá trị runtime vẫn là toàn bộ object:
const summary: ContactSummary = customerDto;
sendToOtherModule(summary);
```

TypeScript chủ yếu kiểm tra cấu trúc lúc biên dịch. Biến `summary` vẫn có thể tham chiếu tới object gốc chứa email, số điện thoại hoặc trường khác. Nếu bên nhận serialize object, log toàn bộ hoặc chuyển nó sang một hệ thống khác, dữ liệu dư thừa có thể được đưa theo.

Muốn truyền **đúng dữ liệu**, cần tạo một đối tượng mới rõ ràng:

```ts
const summary: ContactSummary = {
  id: customerDto.id,
  tier: customerDto.tier
};
sendToOtherModule(summary);
```

Đây là **data minimization** ở ranh giới hệ thống, vừa giảm phụ thuộc cấu trúc vừa giúp kiểm soát những trường có thể xuất hiện trong log, message hoặc API. Với dữ liệu nhạy cảm, còn cần chính sách bảo mật và phân quyền phù hợp; projection hẹp không thay thế toàn bộ các biện pháp đó.

### Đặc biệt lưu ý ba ranh giới

- **Qua module hoặc bounded context:** tạo hợp đồng đầu vào riêng, tránh truyền trực tiếp entity có lifecycle và internal methods không thuộc module đích.
- **Qua API, queue, log hoặc telemetry:** xây payload cụ thể với allowlist field; đừng serialize một domain object “cho tiện”.
- **Qua hàm thuần túy:** truyền những value object đã kiểm chứng, tránh cho hàm nhận repository, controller hoặc request context nếu nó chỉ cần vài giá trị.

## 8. Parameter Object phải có hợp đồng, không là “túi chứa tất cả”

Ví dụ kém:

```ts
type Options = {
  orderId?: string;
  amount?: number;
  customer?: unknown;
  locale?: string;
  retry?: boolean;
  useCache?: boolean;
  extra?: Record<string, unknown>;
};
```

Đối tượng trên có quá nhiều field tùy chọn, trộn điều khiển kỹ thuật với dữ liệu nghiệp vụ và không nói rõ tổ hợp nào hợp lệ. Nó có thể đưa Long Parameter List thành một **Large Parameter Object**.

Thiết kế tốt hơn thường có:

- **Tên nói rõ tác vụ:** `CreateShippingQuoteCommand` thay vì `Options` hoặc `Context` chung chung.
- **Nhóm lồng nhau có ý nghĩa:** `Recipient`, `Destination`, `ParcelSpec`.
- **Kiểu biểu diễn bất biến:** enum/union thay boolean khi có nhiều trạng thái; value object bảo vệ quy tắc phức tạp.
- **Field bắt buộc khi nghiệp vụ bắt buộc:** tránh thêm dấu `?` hàng loạt để “dễ gọi”.
- **Ngữ nghĩa thời điểm:** `customerTierAtQuoteTime` rõ hơn `tier` nếu snapshot lịch sử quan trọng.
- **Quy tắc đơn vị:** `weightGrams`, `subtotalVnd` rõ hơn `weight` hoặc `amount`.
- **Không kéo mọi thứ vào một object:** dữ liệu truy vết, quyền lợi và giao nhận có thể có vòng đời riêng.

Dùng đối tượng bất biến khi phù hợp giúp tránh việc một hàm sửa thầm đầu vào của caller. Tuy nhiên, `Readonly` không đủ chống mutation runtime, và việc clone sâu có thể tốn chi phí; hãy chọn mức bảo vệ theo yêu cầu thực tế.

## 9. Đặt validation và hành vi ở đúng nơi sở hữu

Không phải nhóm giá trị nào cũng cần biến thành class. Có ba mức lựa chọn:

| Mức | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| **Kiểu/record đơn giản** | `ParcelSpec = {weightGrams, fragile}` | Dữ liệu nhẹ, bất biến đã được kiểm tại biên, ít hành vi riêng |
| **Value object có bất biến** | `Weight` kiểm tra số gram dương và đơn vị đo | Cần bảo đảm giá trị hợp lệ ở nhiều nơi, có hành vi miền nghiệp vụ rõ |
| **Domain object có hành vi** | `CustomerAccount.shippingBenefit(...)` | Quy tắc xuất phát từ trạng thái do đối tượng sở hữu; caller cần hỏi kết quả thay vì đọc nội bộ |

Ví dụ value object có thể bảo vệ đơn vị khối lượng:

```ts
class Weight {
  private constructor(readonly grams: number) {}

  static fromGrams(grams: number): Weight {
    if (!Number.isSafeInteger(grams) || grams <= 0) {
      throw new Error("INVALID_WEIGHT");
    }
    return new Weight(grams);
  }
}
```

Đây là một bước **thiết kế bổ sung** nếu hệ thống chưa có validation tương ứng, không nhất thiết là refactoring giữ nguyên hành vi. Tách riêng thay đổi validation khỏi đợt thay chữ ký nếu việc chấp nhận dữ liệu hiện tại là hợp đồng đã cam kết.

Một nguyên tắc hữu ích là **Tell, Don’t Ask** ở nơi có bất biến nghiệp vụ: yêu cầu đối tượng cung cấp hành vi hoặc quyết định liên quan đến trạng thái nó sở hữu, thay vì bắt caller đọc nhiều field rồi tự diễn giải. Nhưng không cần chuyển mọi phép tính sang entity; hàm thuần túy dùng projection có thể rõ và dễ test hơn khi quy tắc thuộc một policy độc lập.

## 10. Kiểm tra tác động lên caller trước khi đổi chữ ký

Refactoring danh sách tham số có thể ảnh hưởng nhiều nơi hơn tưởng tượng:

```mermaid
flowchart TD
    A["Đổi chữ ký hàm"] --> B["Caller trực tiếp"]
    A --> C["Interface / implementation"]
    A --> D["Test và mock"]
    A --> E["Serializer, route, RPC"]
    A --> F["Bindings từ framework"]
    E --> G["Client ngoài repository"]
```

Các câu hỏi cần trả lời:

1. Hàm là **private method**, API công khai, callback, interface hay endpoint nhận payload từ hệ thống khác?
2. Các caller có đang phụ thuộc vào **thứ tự tham số, default value, kiểu lỗi hoặc overload** không?
3. Có hàm nào được truyền như callback, gọi qua reflection, dependency injection hoặc cấu hình runtime không?
4. Nếu đối tượng mới là mutable, caller có thể giữ tham chiếu và thay đổi giá trị giữa các bước bất đồng bộ không?
5. Truyền object có khiến module hạ tầng phải import trực tiếp domain entity không?
6. Giá trị đang lấy từ nguồn nào? Chuyển thành query ẩn có thay đổi thời điểm đọc hoặc hiệu ứng phụ không?

Với API công khai, nên cân nhắc **adapter/facade chuyển tiếp** khi cần duy trì tương thích: đầu vào cũ được ánh xạ vào command mới, sau đó các caller lần lượt chuyển đổi. Đừng duy trì hai đường logic khác nhau dài hạn mà không có lý do rõ ràng.

## 11. Test: chứng minh ngữ nghĩa và hành vi vẫn đúng

Với ví dụ phí vận chuyển, cần so sánh đầu vào trước và sau khi đổi cấu trúc; **không chỉ kiểm tra TypeScript compile thành công**.

| Tình huống | Kết quả kỳ vọng theo công thức minh họa | Điều cần bảo vệ |
| --- | --- | --- |
| INNER, 500 g, không dễ vỡ, không miễn phí | 22.000 VND | Khu vực, cách làm tròn khối lượng |
| OUTER, 501 g, dễ vỡ, không miễn phí | 44.000 VND | Làm tròn lên 2 mức 500 g và phụ phí |
| INNER, 500 g, đủ điều kiện miễn phí, subtotal 100.000 | 0 VND | Ngưỡng miễn phí, không phụ thuộc số điện thoại |
| INNER, 500 g, đủ điều kiện, subtotal 99.999 | 22.000 VND | Trường hợp sát ngưỡng |
| Hai lệnh có cùng các trường tính phí nhưng người nhận khác nhau | Phí giống nhau | Bộ tính phí không đọc PII không liên quan |
| Trường `isGold` trong bản ghi lịch sử | Giá trị được lưu theo hợp đồng cũ | Không đổi nghĩa hạng khách thành một quyền lợi khác |

Ví dụ test minh họa:

```ts
// Pseudo-test: thay expect bằng công cụ test của dự án.
expect(calculateShippingFee({
  region: "INNER",
  parcel: { weightGrams: 500, fragile: false },
  subtotalVnd: 99_999,
  benefit: { freeShippingEligible: true }
})).toBe(22_000);

expect(calculateShippingFee({
  region: "OUTER",
  parcel: { weightGrams: 501, fragile: true },
  subtotalVnd: 0,
  benefit: { freeShippingEligible: false }
})).toBe(44_000);
```

Kiểm thử cấu trúc và hành vi nên gồm:

- **Characterization test:** ghi nhận kết quả và lỗi hiện tại trước khi chuyển đổi; đối chiếu với yêu cầu nghiệp vụ đúng.
- **Unit test hàm tính thuần túy:** trường hợp biên của tiền, trọng lượng, phân vùng và quyền lợi.
- **Integration test:** kiểm tra chính xác dữ liệu được lưu và kết quả trả về ở tầng điều phối.
- **Contract test:** nếu chữ ký có ảnh hưởng đến API, event hoặc RPC, bảo đảm payload và tên field không thay đổi ngoài ý định.
- **Test dữ liệu lịch sử:** dùng mẫu thật được phép trong môi trường kiểm thử để xác nhận không đổi ý nghĩa hạng, quyền lợi hoặc snapshot thời điểm tạo.
- **Kiểm soát dữ liệu lộ ra:** xác minh payload gửi sang bộ tính phí/module khác chỉ có những field được cho phép, kể cả khi serializer hoặc logger tự động chạy.

**Những điều chưa được ví dụ xác minh:** transaction, đồng thời, idempotency, retry khi `save` lỗi và quy tắc tính phí thật. Nếu thay đổi chạm đến các phần đó, cần test tương ứng; không mặc định một phép tách object đã bảo vệ chúng.

## 12. Chỉ số và bằng chứng để quyết định có nên refactoring

Các con số chỉ giúp phát hiện cơ hội cải thiện:

- **Số tham số và số tham số cùng kiểu:** tìm call site dễ nhầm vị trí.
- **Số caller bị ảnh hưởng khi thêm một giá trị:** đo phạm vi thay đổi thực tế.
- **Data clumps:** các nhóm giá trị có thường xuất hiện cùng nhau trong chữ ký và trạng thái không?
- **Feature Envy:** hàm mới có phải đọc nhiều field nội bộ của một entity mà nó không sở hữu không?
- **Fan-out/phụ thuộc module:** việc truyền whole object có làm tăng số package, type hoặc lĩnh vực mà hàm biết không?
- **Change coupling:** đổi một quy tắc buộc sửa nhiều hàm hoặc DTO rời rạc?
- **Trường không dùng và dữ liệu dư trong payload:** đánh giá lượng thông tin đi qua ranh giới không phục vụ nhiệm vụ.
- **Độ phủ test ở vùng ảnh hưởng:** có xác nhận được hợp đồng dữ liệu và xử lý lỗi không?

Ví dụ, giảm từ 11 tham số xuống 1 object không mặc nhiên thành công nếu object chứa 40 trường và được truyền cho năm module khác. Ngược lại, hai đối tượng có ý nghĩa (`Destination` và `ParcelSpec`) cộng một số giá trị nghiệp vụ rõ ràng có thể dễ hiểu và ít phụ thuộc hơn một object tổng quát.

## 13. Các phản ví dụ thường gặp

### 13.1. Truyền một “God Context” qua mọi lớp

```ts
function calculateFee(appContext: ApplicationContext) {
  // appContext chứa request, user, DB, config, logger, cache...
}
```

Hàm tính phí có thể bắt đầu truy cập tùy ý mọi thứ trong context; dependency và side effect trở nên khó thấy. Hãy truyền một `ShippingRateInput` nhỏ, nếu có thể.

### 13.2. Dùng object hẹp trên giấy nhưng giữ nguyên tham chiếu lớn

Khai báo `const input: Pick<Customer, "tier"> = customer` không loại bỏ field runtime. Khi có yêu cầu giới hạn dữ liệu, cần **tạo projection mới bằng allowlist**.

### 13.3. Đổi đơn vị hoặc validation trong cùng refactoring

Biến `weightGrams` thành `Weight` có thể tốt, nhưng thêm giới hạn mới hoặc sửa cách làm tròn là thay đổi hành vi. Tách các quyết định này để test và review rõ ràng.

### 13.4. Thay đối tượng nguồn bằng các getter rải rác

`calculateFee(customer)` đọc `customer.profile.level`, `customer.orders.total` và `customer.flags` có thể gây **Feature Envy** hoặc phụ thuộc vào state bên ngoài. Hãy yêu cầu thành phần sở hữu quyết định trả về **quyền lợi cụ thể**, khi ngữ cảnh phù hợp.

### 13.5. Nhồi mọi thứ vào một object có field optional

Khi một command chứa nhiều kiểu nhiệm vụ khác nhau, dùng các field `?` khiến tổ hợp sai trở nên hợp lệ ở cấp kiểu. Cân nhắc tách command theo use case hoặc dùng discriminated union nếu thật sự có nhiều biến thể.

### 13.6. Thêm object nhưng không giảm trách nhiệm

Nếu hàm vẫn tính giá, ghi thanh toán, tạo email và cập nhật báo cáo, một `RequestObject` mới không giải quyết phần trách nhiệm bị trộn. Khi đó, cần xem thêm **Long Method**, **Large Class** hoặc **Shotgun Surgery**, cùng các bất biến liên quan.

## 14. Quy trình thực hành trong code review

1. **Mô tả khó khăn thật:** caller nhầm thứ tự, tham số trùng lặp, hoặc thay đổi quy tắc làm lan sang nhiều nơi.
2. **Liệt kê tất cả tham số và nơi sử dụng:** phân biệt trực tiếp, gián tiếp và giá trị không dùng.
3. **Nhóm theo khái niệm và lifecycle:** địa chỉ giao hàng, thông số kiện, quyền lợi, nhận dạng, dữ liệu lịch sử.
4. **Xác định bên sở hữu quy tắc:** entity cung cấp hành vi gì; hàm tính toán cần kết quả nào?
5. **Chọn mức dữ liệu cần lộ:** whole object nếu đúng hợp đồng; projection/command hẹp nếu chỉ cần một phần.
6. **Thiết kế type và validation:** tên, đơn vị, field bắt buộc, mutability, quy tắc thời điểm hiệu lực.
7. **Truy vết caller và hợp đồng tích hợp:** xác định chỗ phải cập nhật, chỗ cần adapter tương thích.
8. **Khóa hành vi trước khi sửa:** test kết quả, side effect, lỗi, payload và dữ liệu lịch sử liên quan.
9. **Refactor từng bước:** gom nhóm đầu vào, tách hàm thuần túy, giảm dữ liệu truyền, chuyển caller.
10. **Đánh giá sau thay đổi:** call site rõ hơn, module phụ thuộc ít hơn, giữ đúng hành vi và thông tin đi qua đúng ranh giới.

Mẫu ghi chú ngắn:

```text
Chữ ký hiện tại: ...
Khó khăn quan sát: ...
Nhóm dữ liệu có ý nghĩa: ...
Bên nhận thật sự cần: ...
Dữ liệu không nên lộ: ...
Đối tượng chọn: ...
Không chọn whole object vì: ...
Caller/contract bị ảnh hưởng: ...
Test bảo vệ: ...
Điều chưa rõ cần xác minh: ...
```

## 15. Bài tập tự luyện

Cho một chức năng tính ưu đãi đăng ký khóa học:

```ts
function calculateEnrollmentOffer(
  studentId: string,
  email: string,
  membershipTier: "STANDARD" | "PREMIUM",
  courseId: string,
  baseFeeVnd: number,
  courseCategory: "TECH" | "COMMUNITY",
  enrollmentDate: Date,
  referralCode: string | null,
  isFirstEnrollment: boolean,
  locale: string
): number {
  // Tính số tiền sau ưu đãi; ở đây chỉ minh họa chữ ký.
  return baseFeeVnd;
}
```

Giả sử sau khi đọc implementation và xác nhận nghiệp vụ, phép tính **chỉ cần**: `membershipTier`, `baseFeeVnd`, `courseCategory`, `enrollmentDate`, `referralCode` và `isFirstEnrollment`. `studentId`, `email`, `courseId`, `locale` không tham gia thuật toán.

Hãy thực hiện:

1. Phân loại 10 tham số thành nhóm **nhận dạng**, **liên hệ**, **khóa học**, **chính sách học viên**, **thời điểm** và **giới thiệu**.
2. Đề xuất một kiểu đầu vào nhỏ cho **bộ tính ưu đãi**; đặt tên cho từng nhóm nếu nhóm đó thực sự có ý nghĩa.
3. Giải thích vì sao truyền nguyên `StudentAccount` và `CourseEntity` có thể gây phụ thuộc không cần thiết.
4. Viết cách tạo **projection mới** từ các đối tượng gốc; chỉ rõ vì sao dùng `Pick` không đồng nghĩa xóa dữ liệu runtime.
5. Nêu hai điều kiện cần kiểm chứng trước khi thay chữ ký: ví dụ thời điểm áp dụng chính sách và cách làm tròn.
6. Đề xuất các test xác nhận phép tính, mã lỗi và hành vi của caller không đổi.

### Gợi ý đối chiếu

Có thể tạo đối tượng đầu vào như sau:

```ts
type OfferInput = Readonly<{
  studentBenefit: Readonly<{
    membershipTier: "STANDARD" | "PREMIUM";
    isFirstEnrollment: boolean;
  }>;
  course: Readonly<{
    baseFeeVnd: number;
    category: "TECH" | "COMMUNITY";
  }>;
  enrollmentDateEpochMs: number;
  referralCode: string | null;
}>;

const input: OfferInput = {
  studentBenefit: {
    membershipTier: student.membershipTier,
    isFirstEnrollment: enrollmentHistory.isFirst
  },
  course: {
    baseFeeVnd: course.baseFeeVnd,
    category: course.category
  },
  enrollmentDateEpochMs: enrollmentDate.getTime(),
  referralCode
};
```

Đây là một **projection cụ thể**; nó không giữ tham chiếu đến toàn bộ `student` hoặc `course`. Tuy nhiên, phải xác nhận có nên dùng hạng học viên tại thời điểm ghi danh hay hạng hiện tại, và việc thay `Date` bằng timestamp có giữ đúng diễn giải múi giờ/ngày hiệu lực hay không. Nếu không chắc, giữ biểu diễn ban đầu và test hợp đồng trước khi chuyển.

Tùy ngữ cảnh, có thể còn tối giản thêm bằng cách để thành phần sở hữu quyền lợi tính sẵn `eligibleDiscount` rồi truyền kết quả cho bộ tính phí. Không cần tạo nhiều class chỉ vì muốn loại các tham số nguyên thủy.

## 16. Ghi nhớ

Giải pháp cho **Long Parameter List** không đơn thuần là “thay nhiều tham số bằng một object”. Hãy chọn đối tượng phản ánh **khái niệm nghiệp vụ thật**, rồi chỉ truyền dữ liệu **cần thiết cho đúng tác vụ**.

- Dùng **Parameter Object** khi có nhóm dữ liệu có ngữ nghĩa và bất biến chung.
- Dùng **Preserve Whole Object** khi bên nhận thực sự cần chính đối tượng ấy.
- Dùng **projection hoặc command hẹp** khi chỉ cần một phần dữ liệu, đặc biệt ở ranh giới module, API và event.
- Giữ hợp đồng, validation, thời điểm, đơn vị, lỗi và side effect được kiểm chứng qua test.
- Đánh giá khả năng bảo trì và mức phụ thuộc thực tế, không chỉ đếm số tham số trước/sau.

**Câu hỏi quyết định:** “Đối tượng nào giúp hàm hiểu đúng nhiệm vụ của nó, đồng thời không phải biết những thứ ngoài nhiệm vụ ấy?”
