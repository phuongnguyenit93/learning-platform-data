# Tránh gom tham số thành cấu trúc thiếu ý nghĩa chỉ để rút ngắn chữ ký

Một lời gọi như **calculateShippingFee(weight, length, width, height, declaredValue, zone, level)** khiến người đọc phải nhớ thứ tự và ý nghĩa của nhiều đối số. Đây có thể là dấu hiệu **Long Parameter List**: chữ ký khó hiểu, dễ truyền nhầm và thay đổi tại nhiều caller. Cách xử lý phổ biến là **Introduce Parameter Object** — gom một nhóm tham số vào đối tượng. Nhưng nếu chỉ chuyển toàn bộ tham số thành một object tên **params**, ta có thể rút ngắn chữ ký mà không giải quyết được vấn đề trách nhiệm, thậm chí làm tăng coupling và che giấu những phụ thuộc không cần thiết.

Bài học thuộc chương **Danh sách tham số dài**, trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là chẩn đoán nguyên nhân trước khi refactoring: xem các tham số có cùng khái niệm nghiệp vụ, cùng bất biến, cùng vòng đời hay không; đối chiếu ngữ cảnh, test và chỉ số; sau đó chọn kỹ thuật phù hợp. Tư duy này cũng hỗ trợ phát hiện **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, thay vì sửa mã theo độ dài bề ngoài.

## 1. Long Parameter List là gì và gây khó ở đâu?

**Long Parameter List** là dấu hiệu một hàm hoặc phương thức nhận quá nhiều tham số so với mức người đọc có thể hiểu và sử dụng an toàn trong ngữ cảnh. Không có một ngưỡng số lượng áp dụng cho mọi ngôn ngữ, API và loại công việc. Vấn đề đáng quan tâm là **mức độ dễ hiểu, nguy cơ dùng sai và số nơi phải thay đổi**, không đơn thuần là “trên năm tham số”.

Ví dụ:

~~~ts
createReport(
  customerId,
  startDate,
  endDate,
  includeCanceled,
  groupByRegion,
  locale,
  currency,
  outputFormat
);
~~~

Để hiểu lời gọi, người đọc phải biết thứ tự, miền giá trị, tham số nào liên hệ với nhau và tại sao một thao tác cần tất cả chúng. Những rủi ro thường gặp là:

- **Truyền nhầm tham số cùng kiểu:** **startDate** và **endDate** đều là ngày; các số tiền, số lượng hoặc độ dài đều là **number**, nên compiler không luôn phân biệt lỗi đảo vị trí.
- **Thay đổi lan rộng:** thêm một quy tắc có thể buộc sửa nhiều caller chỉ để truyền thêm đối số.
- **Trách nhiệm không rõ:** nhiều tham số đôi khi cho thấy một hàm đang làm quá nhiều việc hoặc lấy dữ liệu từ nơi không phù hợp.
- **Điều kiện ràng buộc bị rải rác:** nếu **startDate ≤ endDate** là bất biến nghiệp vụ, caller nào cũng phải nhớ kiểm tra.
- **Test thiếu trường hợp biên:** nhiều tổ hợp đối số tạo nhiều tình huống đáng xem xét, đặc biệt khi có cờ boolean chi phối nhiều nhánh.

Tuy vậy, một hàm tính toán có sáu tọa độ độc lập và gọi rất ít nơi chưa chắc cần thêm object. Một API tiêu chuẩn hoặc thư viện hiện hành có thể cố ý dùng nhiều tham số để tránh cấp phát, thuận tiện kết nối liên ngôn ngữ hoặc phù hợp một dạng toán học. **Dấu hiệu cần được điều tra trước khi kết luận thiết kế sai.**

## 2. Bẫy: thay một danh sách dài bằng “túi tham số”

Giả sử ban đầu có hàm:

~~~ts
function createOrder(
  customerId: string,
  productId: string,
  quantity: number,
  coupon: string | null,
  locale: string,
  auditEnabled: boolean,
  retryCount: number
) {
  // ...
}
~~~

Một cách “sửa nhanh” là:

~~~ts
type Params = {
  customerId: string;
  productId: string;
  quantity: number;
  coupon: string | null;
  locale: string;
  auditEnabled: boolean;
  retryCount: number;
};

function createOrder(params: Params) {
  // Vẫn phải hiểu và xử lý đủ bảy ý nghĩa khác nhau.
}
~~~

Chữ ký có một tham số, nhưng **Params** không làm rõ khái niệm nào gắn kết bảy trường. Nó có thể đang trộn dữ liệu đơn hàng, trình bày, audit và cơ chế retry. Mỗi khi thêm một lựa chọn, object dễ phình ra thành cấu hình tổng quát mà nhiều thành phần phụ thuộc. Nếu hàm tiếp tục đọc tất cả trường để xử lý nhiều trách nhiệm, nguy cơ Long Method hoặc Large Class vẫn còn.

**Điều gì đã được cải thiện?** Ở ngôn ngữ cho phép object literal với tên trường, caller nhìn rõ từng đối số và khó đảo hai số cùng kiểu hơn. Đây là một lợi ích thực sự và đôi lúc đã đủ. **Điều gì chưa cải thiện?** Object chưa mô hình hóa một khái niệm chung, chưa giảm số trách nhiệm, chưa làm rõ bất biến và có thể khiến các lớp mới nhận một “context” quá rộng.

Không nên coi mọi object chứa tùy chọn là xấu. **Options object** có thể là một API hợp lý khi nhiều lựa chọn là tùy chọn, có mặc định rõ ràng và cùng cấu hình **một thao tác**. Phải phân biệt nó với một object truyền cả dữ liệu miền, cấu hình hạ tầng, logger, repository và cờ điều khiển chỉ để làm chữ ký trông ngắn hơn.

## 3. Thế nào là một nhóm tham số có ý nghĩa?

Trước khi tạo một kiểu mới, hãy hỏi **các giá trị này có thuộc cùng một khái niệm và được sử dụng cùng nhau hay không**. Bốn dấu hiệu hữu ích:

1. **Có tên trong miền nghiệp vụ:** **DateRange**, **Money**, **Dimensions**, **Address**, **Parcel** hoặc **Pagination** có thể là khái niệm mà người làm nghiệp vụ cũng nhận ra.
2. **Có quy tắc chung hoặc bất biến:** ngày bắt đầu không sau ngày kết thúc; số tiền gắn với loại tiền; kích thước gồm chiều dài, rộng và cao theo cùng đơn vị.
3. **Có vòng đời hoặc nguồn dữ liệu tương đồng:** các trường cùng được tạo, kiểm tra, chuyển đổi và sử dụng; thay đổi một trường thường cần xem các trường còn lại.
4. **Được dùng như một đơn vị tại nhiều điểm hợp lý:** những hàm có trách nhiệm liên quan cần cùng nhóm dữ liệu, chứ không phải một helper chỉ đọc một trường nhưng luôn phải nhận cả object khổng lồ.

Ví dụ, **startDate** và **endDate** có thể thành **DateRange** nếu chúng luôn xác định khoảng thời gian và cần kiểm tra quan hệ. Nhưng **startDate**, **locale**, **logger** và **connectionPool** không trở thành một khái niệm miền chỉ vì cùng xuất hiện trong một chữ ký.

| Cách gom | Khi hợp lý | Dấu hiệu cần xem lại |
| --- | --- | --- |
| **Value Object** như **DateRange**, **Money**, **Dimensions** | Có ý nghĩa và bất biến rõ; các trường tạo thành một giá trị | Object chỉ đổi tên **a**, **b**, **c** mà không giải thích quan hệ |
| **Parameter Object** như **Parcel** | Nhóm dữ liệu được nhiều phép tính liên quan sử dụng như một đơn vị | Mỗi method chỉ dùng vài trường, caller truyền theo thói quen cả object |
| **Options Object** như **RenderOptions** | Các tùy chọn của một thao tác, thường có giá trị mặc định | Trộn trạng thái nghiệp vụ, dependency và cấu hình nhiều chức năng |
| **Context Object** như **RequestContext** | Có phạm vi rõ: danh tính yêu cầu, trace hoặc thông tin xuyên một request | Trở thành service locator chứa mọi phụ thuộc và thông số |
| **Giữ tham số độc lập** | Mỗi tham số có ý nghĩa riêng, số lượng dễ hiểu, ít caller và ít thay đổi | Hai giá trị đi chung có bất biến nhưng caller lặp lại logic kiểm tra |

**Một object tốt phải có lý do tồn tại ngay cả khi không xét việc giảm số đối số.** Nếu không thể giải thích kiểu mới dùng để biểu diễn điều gì, hãy cân nhắc giữ chữ ký hiện tại hoặc giải quyết vấn đề trách nhiệm trước.

## 4. Ví dụ xuyên suốt: tính phí giao hàng

Xét một hàm tính phí vận chuyển với bảy tham số: trọng lượng, ba kích thước, giá trị khai báo của kiện hàng, khu vực giao và cấp dịch vụ. Đây là ví dụ rút gọn để so sánh cách truyền tham số; các mức phí không đại diện cho bảng giá thực tế.

### 4.1. Hợp đồng trước khi thay đổi

Giả sử bên gọi và hàm đã thống nhất:

- **weightGrams** là trọng lượng nguyên dương; **lengthCm**, **widthCm**, **heightCm** là các kích thước nguyên dương tính bằng centimet.
- **declaredValueVnd** là số tiền khai báo nguyên không âm. Tất cả phép nhân, cộng và mức phí trong ví dụ nằm trong miền số nguyên an toàn của JavaScript.
- **zone** là **CITY** hoặc **REMOTE**; **level** là **STANDARD** hoặc **EXPRESS**.
- Phí cơ bản: trọng lượng **≤ 1.000 g** là 30.000đ, lớn hơn là 50.000đ.
- Kiện có thể tích **> 30.000 cm³** cộng 20.000đ; khu vực **REMOTE** cộng 25.000đ; cấp **EXPRESS** cộng 40.000đ.
- Giá trị khai báo **> 1.000.000đ** cộng **Math.ceil(declaredValueVnd × 0,01)**; ở đúng ngưỡng thì không cộng.
- Hàm trả về phí VND dạng **number**, không sửa dữ liệu của caller và không có I/O hay tác dụng phụ khác.

Miền đầu vào trên là **tiền điều kiện minh họa**. Bản cũ chưa kiểm tra số âm, NaN hoặc các giá trị ngoài miền; một bước refactoring không được âm thầm thêm hoặc thay cơ chế xử lý những trường hợp đó như thể đó là thay đổi cấu trúc thuần túy.

### 4.2. Trước: chữ ký dài, các số dễ đảo vị trí

~~~ts
export type DeliveryZone = "CITY" | "REMOTE";
export type ServiceLevel = "STANDARD" | "EXPRESS";

export function shippingFee(
  weightGrams: number,
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  declaredValueVnd: number,
  zone: DeliveryZone,
  level: ServiceLevel
): number {
  const base = weightGrams <= 1_000 ? 30_000 : 50_000;
  const volume = lengthCm * widthCm * heightCm;
  const bulkyFee = volume > 30_000 ? 20_000 : 0;
  const remoteFee = zone === "REMOTE" ? 25_000 : 0;
  const expressFee = level === "EXPRESS" ? 40_000 : 0;
  const insuranceFee =
    declaredValueVnd > 1_000_000
      ? Math.ceil(declaredValueVnd * 0.01)
      : 0;

  return base + bulkyFee + remoteFee + expressFee + insuranceFee;
}
~~~

Caller phải ghi nhớ thứ tự năm đối số đầu đều là **number**:

~~~ts
const fee = shippingFee(
  1_000,     // weightGrams
  20,        // lengthCm
  10,        // widthCm
  10,        // heightCm
  1_000_000, // declaredValueVnd
  "CITY",
  "STANDARD"
);
~~~

Truyền nhầm **widthCm** và **heightCm** không bị TypeScript cảnh báo vì chúng cùng kiểu. Ở ví dụ hiện tại phép nhân có tính giao hoán, nên đảo riêng hai giá trị này không làm thay đổi phí; nhưng trong một thuật toán áp dụng giới hạn riêng theo từng chiều hoặc trong bước xử lý khác, sai vị trí có thể gây hậu quả. Đặc biệt, nếu đổi nhầm **weightGrams** với **declaredValueVnd**, quy tắc phí sẽ cho kết quả khác.

### 4.3. Cách không đủ tốt: tạo object vô danh chứa toàn bộ bảy trường

~~~ts
type ShippingArgs = {
  weightGrams: number;
  lengthCm: number;
  widthCm: number;
  heightCm: number;
  declaredValueVnd: number;
  zone: DeliveryZone;
  level: ServiceLevel;
};

function shippingFeeWithArgs(args: ShippingArgs): number {
  return shippingFee(
    args.weightGrams,
    args.lengthCm,
    args.widthCm,
    args.heightCm,
    args.declaredValueVnd,
    args.zone,
    args.level
  );
}
~~~

**ShippingArgs** giúp caller sử dụng tên trường và khó đảo vị trí số, nên có thể hữu ích nếu chỉ cần API dạng named arguments. Tuy vậy, object này vẫn trộn đặc tính **kiện hàng** với **điểm đến** và **cấp dịch vụ**. Khi không có tên miền hoặc bất biến chung, việc gom chỉ để còn một tham số chưa thực sự làm thiết kế rõ hơn.

Đoạn **shippingFeeWithArgs** thật sự chuyển tiếp sang phép tính cũ, nên lợi ích chủ yếu là giúp gọi bằng tên trường. Nó chưa làm rõ trách nhiệm của các nhóm tham số. Ví dụ tiếp theo thể hiện một phương án có ngữ nghĩa.

### 4.4. Sau: nhóm đặc tính của kiện hàng, giữ các lựa chọn độc lập

**DimensionsCm** biểu diễn bộ ba kích thước của một vật thể, cùng đơn vị. **Parcel** chứa những dữ liệu mô tả một kiện hàng được đem đi định giá. Khu vực giao và cấp dịch vụ được giữ là tham số độc lập vì chúng là **lựa chọn của thao tác giao hàng**, không phải thuộc tính vật lý của kiện.

~~~ts
export type DeliveryZone = "CITY" | "REMOTE";
export type ServiceLevel = "STANDARD" | "EXPRESS";

export type DimensionsCm = Readonly<{
  length: number;
  width: number;
  height: number;
}>;

export type Parcel = Readonly<{
  weightGrams: number;
  dimensionsCm: DimensionsCm;
  declaredValueVnd: number;
}>;

export function calculateShippingFee(
  parcel: Parcel,
  zone: DeliveryZone,
  level: ServiceLevel
): number {
  const base = parcel.weightGrams <= 1_000 ? 30_000 : 50_000;
  const dimensions = parcel.dimensionsCm;
  const volume =
    dimensions.length * dimensions.width * dimensions.height;
  const bulkyFee = volume > 30_000 ? 20_000 : 0;
  const remoteFee = zone === "REMOTE" ? 25_000 : 0;
  const expressFee = level === "EXPRESS" ? 40_000 : 0;
  const insuranceFee =
    parcel.declaredValueVnd > 1_000_000
      ? Math.ceil(parcel.declaredValueVnd * 0.01)
      : 0;

  return base + bulkyFee + remoteFee + expressFee + insuranceFee;
}

// Adapter giữ chữ ký public cũ cho các caller đang sử dụng.
export function shippingFee(
  weightGrams: number,
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  declaredValueVnd: number,
  zone: DeliveryZone,
  level: ServiceLevel
): number {
  return calculateShippingFee(
    {
      weightGrams,
      dimensionsCm: {
        length: lengthCm,
        width: widthCm,
        height: heightCm,
      },
      declaredValueVnd,
    },
    zone,
    level
  );
}
~~~

Đây là một phương án **Introduce Parameter Object** có khái niệm rõ: nhóm các số đo thuộc một kiện hàng, giữ zone và level ngoài object. **shippingFee** cũ vẫn tồn tại để bảo toàn caller. Những caller mới hoặc đã được chuyển đổi có thể dùng:

~~~ts
const parcel: Parcel = {
  weightGrams: 1_000,
  dimensionsCm: { length: 20, width: 10, height: 10 },
  declaredValueVnd: 1_000_000,
};

const fee = calculateShippingFee(parcel, "CITY", "STANDARD");
~~~

Giá trị **fee** là **30.000đ** trong cả hai cách gọi. Quy tắc tính phí, ngưỡng, thứ tự các hạng mục cộng và **Math.ceil** giữ nguyên. Kiểu **Readonly** giúp ngăn sửa thuộc tính tại thời điểm type-check trong TypeScript; bản thân nó **không đóng băng object lúc chạy**. Bất biến về số nguyên dương, đơn vị và giới hạn số an toàn vẫn phải được bảo vệ tại biên phù hợp theo hợp đồng đã thống nhất.

**Vì sao không tạo một ShippingContext duy nhất chứa cả parcel, zone, level, logger và repository?** Vì chức năng ở ví dụ là phép tính thuần. Đưa thêm phụ thuộc và dữ liệu không được sử dụng vào object có thể làm các module gắn chặt với một kiểu lớn, không mang lợi ích về trách nhiệm.

### 4.5. Test để phát hiện đổi hành vi ngoài ý muốn

Có thể chạy cùng bộ test hợp đồng cho chữ ký cũ và mới. Ví dụ dùng Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import { calculateShippingFee, shippingFee } from "./shipping";

describe("shipping fee contract", () => {
  it("giữ mức phí ở ranh giới trọng lượng và giá khai báo", () => {
    const legacy = shippingFee(
      1_000, 20, 10, 10, 1_000_000, "CITY", "STANDARD"
    );
    const grouped = calculateShippingFee(
      {
        weightGrams: 1_000,
        dimensionsCm: { length: 20, width: 10, height: 10 },
        declaredValueVnd: 1_000_000,
      },
      "CITY",
      "STANDARD"
    );

    expect(legacy).toBe(30_000);
    expect(grouped).toBe(legacy);
  });

  it("giữ phụ phí kiện cồng kềnh, vùng xa, nhanh và bảo hiểm", () => {
    const legacy = shippingFee(
      1_001, 40, 30, 30, 1_000_001, "REMOTE", "EXPRESS"
    );
    const grouped = calculateShippingFee(
      {
        weightGrams: 1_001,
        dimensionsCm: { length: 40, width: 30, height: 30 },
        declaredValueVnd: 1_000_001,
      },
      "REMOTE",
      "EXPRESS"
    );

    expect(legacy).toBe(145_001);
    expect(grouped).toBe(legacy);
  });

  it("không sửa dữ liệu kiện hàng do caller cung cấp", () => {
    const dimensionsCm = Object.freeze({
      length: 50, width: 30, height: 20,
    });
    const parcel = Object.freeze({
      weightGrams: 1_000,
      dimensionsCm,
      declaredValueVnd: 0,
    });

    expect(calculateShippingFee(parcel, "CITY", "STANDARD"))
      .toBe(30_000);
    expect(parcel.dimensionsCm).toEqual(dimensionsCm);
  });

  it("phân biệt chính xác ngưỡng thể tích 30.000 cm³", () => {
    expect(shippingFee(
      1_000, 50, 30, 20, 0, "CITY", "STANDARD"
    )).toBe(30_000);
    expect(shippingFee(
      1_000, 50, 30, 21, 0, "CITY", "STANDARD"
    )).toBe(50_000);
  });
});
~~~

Test đối chiếu với giá trị cố định giúp tránh một nguy cơ: nếu cả chữ ký cũ và chữ ký mới cùng gọi một triển khai mới bị sai, phép so sánh **legacy === grouped** vẫn xanh. Bởi vậy cần có **expected behavior** độc lập từ hợp đồng cũ, dữ liệu chuẩn hoặc characterization test đã được ghi trước khi sửa.

Với hệ thống thật, mở rộng các trường hợp dựa trên rủi ro: đầu vào tại và sát ngưỡng, mọi biến thể zone/level, độ chính xác số, serialization nếu object đi qua API, cũng như nơi caller sử dụng kiểu public. Các đầu vào ngoài miền hỗ trợ nên được xử lý theo đặc tả riêng, tránh trộn thay đổi validation vào lần refactor này.

## 5. Một object nhiều trường chưa chắc giảm coupling

Hãy xét đoạn mã sau:

~~~ts
type OrderContext = {
  customerId: string;
  cartLines: readonly { sku: string; quantity: number }[];
  currency: string;
  locale: string;
  logger: { info(message: string): void };
  orderRepository: { save(id: string): void };
  paymentGateway: { charge(amountVnd: number): Promise<void> };
  retryCount: number;
};

function formatInvoiceTitle(context: OrderContext): string {
  return "Invoice for " + context.customerId;
}
~~~

Ở đây **formatInvoiceTitle** chỉ cần **customerId**, nhưng chữ ký yêu cầu đối tượng lớn chứa cả logger, repository, gateway và retry policy. Hàm đã **phụ thuộc vào một kiểu không phù hợp với nhu cầu của mình**, khiến caller phải dựng hoặc chuyển tiếp dữ liệu dư thừa. Định nghĩa kiểu cũng có thể tạo import vòng hoặc làm test phải chuẩn bị nhiều mock.

Nếu hàm chỉ cần mã khách hàng, chữ ký đơn giản thường rõ hơn:

~~~ts
function formatInvoiceTitle(customerId: string): string {
  return "Invoice for " + customerId;
}
~~~

Lớp điều phối mới là nơi nên giữ các dependency cần thiết cho quy trình, nhưng vẫn cần tránh biến nó thành một “bao tải” cho mọi thứ. **Dependency injection** nên phản ánh phụ thuộc thực sự. Việc mang cả object lớn xuống sâu chỉ để sau đó lấy một trường có thể là dạng coupling mà Long Parameter List đang cố cảnh báo.

### 5.1. Preserve Whole Object cũng cần cân nhắc

Nếu caller đã có một **DateRange**, việc truyền thẳng **DateRange** cho hàm cần cả **start** và **end** có thể rõ hơn việc tách rồi tái dựng hai giá trị. Nhưng nếu hàm chỉ cần **start**, truyền cả object sẽ làm phạm vi phụ thuộc rộng hơn cần thiết.

Quy tắc thực dụng: **truyền khái niệm mà hàm thực sự cần**. Hãy tránh cả hai cực đoan: tách mọi thuộc tính thành tham số rời dù có bất biến chung, hoặc truyền cả đối tượng phức tạp cho một helper chỉ dùng một giá trị.

### 5.2. Có nên chuyển logic sang đối tượng sở hữu dữ liệu?

Nếu nhiều hàm nhận bộ tham số thuộc cùng một đối tượng và chỉ thao tác trên dữ liệu của đối tượng đó, hãy cân nhắc **Move Method** hoặc **Replace Parameter with Query**. Ví dụ phương thức tính thể tích có thể thuộc về **DimensionsCm**/một value object tương ứng khi nó được dùng rộng rãi:

~~~ts
type DimensionsCm = Readonly<{
  length: number;
  width: number;
  height: number;
}>;

function calculateVolumeCm3(dimensions: DimensionsCm): number {
  return dimensions.length
    * dimensions.width
    * dimensions.height;
}
~~~

Hàm **calculateVolumeCm3** có một trách nhiệm rõ ràng, độc lập với lựa chọn giao hàng. Ngược lại, không nên đưa logic liên hệ giữa billing, database, giao hàng và thông báo vào **Dimensions** chỉ vì nó đọc nhiều thuộc tính kích thước.

## 6. Bảo toàn hợp đồng khi thay đổi chữ ký

**Đổi chữ ký public là một thay đổi hợp đồng tiềm tàng.** Trong TypeScript, Java, C# hay các ngôn ngữ có gọi theo vị trí, consumer ngoài repository có thể vẫn cần chữ ký cũ. Ngay cả khi IDE cập nhật mọi tham chiếu trong dự án, thư viện đã phát hành hoặc client phiên bản cũ vẫn có thể gọi cách cũ.

Các đặc tính cần giữ hoặc quản lý riêng:

| Khía cạnh | Câu hỏi cần xác minh |
| --- | --- |
| **Đầu vào** | Miền hợp lệ, đơn vị, tham số bắt buộc, default, null/undefined có thay đổi không? |
| **Kết quả** | Giá trị, kiểu, thứ tự, độ chính xác, cách làm tròn và định dạng có giữ nguyên không? |
| **Lỗi** | Loại exception, mã lỗi, thời điểm kiểm tra và trường hợp lỗi có giống trước không? |
| **Tác dụng phụ** | Nếu hàm ghi DB, gọi API hoặc phát event, thứ tự và số lần gọi có thay đổi không? |
| **API** | Tên, chữ ký, overload, vị trí tham số, binary/source compatibility, reflection có bị ảnh hưởng không? |
| **Danh tính/vòng đời** | Có chuyển object từ shared sang tạo mới mỗi lần gọi, hoặc bắt caller tạo đối tượng mutable mà trước đó không có không? |
| **Serialization** | Object mới có được dùng làm DTO công khai, config JSON hoặc event payload không? |

Trong ví dụ phí vận chuyển, **shippingFee** cũ ủy quyền cho **calculateShippingFee** mới. Đây là một cách giữ khả năng gọi hiện tại trong khi thiết kế và chuyển dần caller mới. Việc bỏ adapter về sau phải dựa trên bằng chứng không còn caller bắt buộc dùng API cũ, hoặc có kế hoạch deprecation/versioning rõ ràng.

### 6.1. Không âm thầm đổi validation

Một value object lý tưởng có thể bảo vệ bất biến ngay khi tạo:

~~~ts
// Minh họa một cải tiến API riêng, chưa áp dụng vào refactoring ở mục 4.
function createDimensions(
  length: number,
  width: number,
  height: number
): DimensionsCm {
  for (const value of [length, width, height]) {
    if (!Number.isSafeInteger(value) || value <= 0) {
      throw new Error("INVALID_DIMENSIONS");
    }
  }
  return { length, width, height };
}
~~~

Nếu đoạn code cũ nhận đầu vào ngoài miền và xử lý theo một cách mà consumer thực tế đang dựa vào, việc thêm validation làm thay đổi hành vi. Cần xác định chính sách mong đợi, test và triển khai như **sửa lỗi/thay đổi API có chủ đích**. Trong refactoring thuần túy, có thể chỉ mô hình hóa kiểu trước, sau đó bổ sung factory kiểm tra ở bước riêng khi đã thống nhất hợp đồng.

### 6.2. Tránh default và optional quá rộng

Việc gom nhiều tham số thành object thường khuyến khích:

~~~ts
type BadOptions = {
  parcel?: Parcel;
  zone?: DeliveryZone;
  level?: ServiceLevel;
};
~~~

Nhưng nếu cả ba trường đều bắt buộc theo hợp đồng cũ, biến chúng thành optional có thể đẩy việc phát hiện lỗi từ type-check sang runtime hoặc khiến code lặng lẽ dùng mặc định sai. Chỉ đánh dấu tùy chọn khi thực sự tồn tại **quy tắc mặc định có chủ đích** và đã được test.

### 6.3. Cẩn thận thứ tự thực thi khi gom object

Khi một caller tính đối số bằng các hàm có tác dụng phụ, thứ tự đánh giá có thể quan trọng:

~~~ts
shippingFee(
  readWeight(),
  readLength(),
  readWidth(),
  readHeight(),
  readDeclaredValue(),
  readZone(),
  readLevel()
);
~~~

Trong JavaScript, đối số được đánh giá theo thứ tự từ trái sang phải. Nếu xây một object theo thứ tự khác hoặc hoãn gọi những hàm này vào trong helper, các tác dụng phụ của **readWeight()** và các hàm còn lại có thể đổi thứ tự. Mô hình đối tượng có thể giúp caller hiểu tham số, nhưng không mặc nhiên bảo toàn mọi hành vi của quá trình tạo giá trị. Với code có tác dụng phụ, hãy kiểm tra caller và test thứ tự quan sát được trước khi đổi.

## 7. Long Parameter List liên hệ với những code smell khác ra sao?

| Dấu hiệu liên quan | Giả thuyết cần kiểm chứng | Hướng xử lý có thể phù hợp |
| --- | --- | --- |
| **Long Method** | Hàm cần nhiều tham số vì chứa nhiều bước có trách nhiệm độc lập | Extract Function với đầu vào tối thiểu cho từng bước; không kéo cả params object xuống mọi helper |
| **Large Class** | Một lớp tích lũy nhiều dependency và biến chúng thành context dùng chung | Xác định nhóm trách nhiệm và bất biến, cân nhắc Extract Class/Dependency Injection có phạm vi |
| **Duplicate Code** | Các hàm lặp cùng nhóm kiểm tra tham số vì cùng một quy tắc miền | Mô hình hóa value object hoặc rule dùng chung nếu xác nhận cùng ngữ nghĩa |
| **Feature Envy** | Hàm nhận nhiều trường của một đối tượng rồi liên tục thao tác trên chúng | Truyền đúng object hoặc cân nhắc Move Method đến nơi sở hữu quy tắc, tránh lộ chi tiết |
| **Shotgun Surgery** | Thêm một trường nghiệp vụ buộc sửa danh sách đối số ở hàng chục caller | Xác định một khái niệm nghiệp vụ ổn định và API chuyển tiếp; đo lại chi phí thay đổi |

Mối liên hệ không phải một-một. Một hàm có ít đối số nhưng nhận một **GodContext** chứa toàn bộ hệ thống vẫn có thể mang rủi ro tương đương hoặc tệ hơn Long Parameter List. Đếm số tham số sau refactoring mà bỏ qua coupling và phạm vi trách nhiệm sẽ dẫn tới quyết định sai.

## 8. Quy trình chẩn đoán và chọn kỹ thuật

### Bước 1 — Mô tả rủi ro cụ thể

Đừng bắt đầu bằng “hàm có tám đối số”. Hãy ghi nhận một vấn đề như “các caller thường đảo **weightGrams** với **declaredValueVnd**” hoặc “thêm trường ngày kết thúc phải cập nhật nhiều điểm truyền hai ngày tách rời”.

### Bước 2 — Quan sát cách tham số được tạo và sử dụng

Kiểm tra caller, test, lịch sử thay đổi và nhóm trường có liên hệ. Hỏi liệu **weight**, **dimensions** và **declared value** xuất phát từ cùng một kiện hàng, hay bị ghép chỉ để phục vụ một hàm. Xem các helper nhận cùng bộ tham số có thật sự cùng trách nhiệm không.

### Bước 3 — Đặt giả thuyết cạnh tranh

Ví dụ:

- **H1:** nhóm năm số của kiện hàng là dữ liệu một khái niệm miền; **Parcel** giúp giảm lỗi truyền nhầm và tập trung kiểm tra dữ liệu.
- **H2:** mỗi số thuộc một nguồn độc lập và dùng cho những bước khác nhau; việc tạo **Parcel** tăng coupling và không giải quyết nhiệm vụ quá rộng của hàm.

Tìm bằng chứng có thể **bác bỏ H1**, chứ không chỉ tìm điều ủng hộ. Một nhóm tên giống nhau chưa chắc được quản lý hay thay đổi cùng nhau.

### Bước 4 — Chọn thay đổi nhỏ nhất có ý nghĩa

| Kết quả điều tra | Cân nhắc thực hiện | Không nên làm máy móc |
| --- | --- | --- |
| Có khái niệm miền và bất biến chung | Introduce Parameter Object/Value Object | Tạo object vô danh rồi nhồi thêm mọi tùy chọn khác |
| Caller đã có một object cùng nghĩa | Preserve Whole Object nếu hàm thật sự cần toàn bộ khái niệm | Truyền cả object rộng cho hàm chỉ dùng một trường |
| Hàm làm nhiều nhiệm vụ | Extract Function, phân quyền trách nhiệm, Move Method | Tạo context khổng lồ rồi chuyển nguyên hàm dài xuống dưới |
| Có nhiều tùy chọn độc lập của một hành động | Options Object được đặt tên rõ, default có hợp đồng | Biến mọi trường thành optional hoặc cho default ngầm |
| Mỗi tham số độc lập và API rõ ràng | Giữ chữ ký hiện tại, cải thiện tên hoặc tài liệu | Thêm lớp chỉ vì số lượng tham số |
| Có nhiều consumer công khai | Adapter, overload/deprecation hoặc phiên bản API | Buộc consumer đổi ngay mà thiếu kế hoạch chuyển tiếp |

### Bước 5 — Bảo vệ hợp đồng, refactor theo bước nhỏ

Ghi baseline từ test và tài liệu; tách nhóm có tên ý nghĩa; duy trì API cũ khi cần; chạy test ở biên công khai sau mỗi bước. Chú ý các tham số cùng kiểu, null/optional, mặc định, đơn vị, quy tắc kiểm tra lỗi và các tác dụng phụ khi tạo object.

### Bước 6 — Đánh giá lợi ích bằng bằng chứng

Các phép đo có thể gồm: số lỗi đảo tham số, mức độ phải sửa caller khi thêm yêu cầu, số test riêng biệt cần dựng context thừa, thời gian hiểu một lời gọi và số dependency không cần thiết của từng hàm. **Giảm bảy tham số xuống một không phải chỉ số thành công đủ mạnh** nếu object mới phình ra và các lớp trở nên phụ thuộc lẫn nhau.

## 9. Các sai lầm thường gặp

**Dùng tên chung chung.** **Args**, **Data**, **Request**, **Context** có thể phù hợp tại một số biên, nhưng nếu không giải thích được nội dung và phạm vi của chúng thì tên mới không làm rõ ý định.

**Mang cả dependency và dữ liệu nghiệp vụ vào một object.** Gộp logger, repository, connection, user và bộ quy tắc thành **params** khiến helper không thể hiện thứ mình thật sự cần. Hãy xác định ai sở hữu mỗi trách nhiệm.

**Quá phụ thuộc vào cấu trúc hiện tại của caller.** Chỉ vì một controller đã có **HttpRequest** không có nghĩa domain service nên nhận nguyên request, cookie, header và response stream.

**Xây value object không có bất biến hoặc thêm bất biến không được thống nhất.** Cả hai có thể gây hại: object không có ý nghĩa là vỏ bọc dư thừa, còn validation mới có thể đổi hành vi.

**Loại bỏ chữ ký cũ ngay lập tức.** Caller từ thư viện hoặc dịch vụ khác có thể còn sử dụng API cũ; phải đánh giá phạm vi tương thích và kế hoạch migration.

**Biến mọi lựa chọn thành boolean.** Một hàm có **true, false, true** khó đọc; gộp chúng vào object có tên trường giúp rõ hơn, nhưng nhiều cờ chi phối những luồng khác nhau vẫn có thể cho thấy cần tách hành vi hoặc dùng kiểu enum/strategy.

**Tin rằng test xanh chứng minh thiết kế tốt.** Test giúp bảo vệ hành vi, còn lợi ích thiết kế cần được xác minh bằng trách nhiệm rõ, coupling hợp lý và khả năng sửa đổi thực tế.

## 10. Tình huống luyện tập

### Tình huống A — Báo cáo theo khoảng ngày

Một hàm nhận **startDate**, **endDate**, **timezone**, **locale**, **includeArchived**, **logger**. Nhóm định tạo **ReportContext** chứa cả sáu trường.

**Câu hỏi:** Nhóm nào có thể tạo thành khái niệm có ý nghĩa? Trường nào nên cân nhắc giữ độc lập?

**Gợi ý:** **startDate/endDate** có thể là **DateRange** nếu cùng biểu diễn khoảng thời gian và có bất biến. **timezone** có thể là một phần của khái niệm khoảng ngày theo lịch nếu ngữ nghĩa thực tế yêu cầu; **locale** và **includeArchived** là các lựa chọn trình bày/lọc cần xét riêng. **logger** là dependency, thường không thuộc một value object nghiệp vụ. Quyết định dựa trên hành vi và người sở hữu dữ liệu, không dựa vào số lượng trường.

### Tình huống B — Hàm cập nhật trạng thái đơn hàng

Hàm **updateOrder(orderId, status, reason, performedBy, timestamp, notifyCustomer, sendEmail, retryCount)** thường phải sửa nhiều nơi khi có yêu cầu mới.

**Câu hỏi:** Có nên tạo một **OrderOptions** bao tất cả tham số?

**Gợi ý:** Trước tiên xác minh những tham số liên quan đến **sự kiện chuyển trạng thái** (status, reason, actor, timestamp), những tham số điều khiển thông báo và retry thuộc trách nhiệm điều phối. Cân nhắc mô hình hóa **OrderTransition** nếu đó là khái niệm miền có bất biến, đồng thời tách xử lý thông báo/retry nếu có lý do thay đổi riêng. Tránh gộp để che một Long Method.

### Tình huống C — API public đã có nhiều consumer

Thư viện đang xuất **search(query, page, pageSize, sortField, sortDirection)**. Nhóm muốn đổi thành **search(options)** và xóa chữ ký cũ trong một bản cập nhật nhỏ.

**Câu hỏi:** Có thể coi đây chỉ là đổi cấu trúc nội bộ không?

**Gợi ý:** Không, vì consumer có thể dựa vào chữ ký cũ. Cần xét tương thích API, overload/adapter, version và test cho giá trị mặc định, pagination, thứ tự sắp xếp. **Pagination** có thể là nhóm page/pageSize có ý nghĩa; sortField/sortDirection có thể là **SortSpec**. Không phải mọi trường đều cần nằm trong một object chung.

### Tình huống D — Cùng kiểu nhưng khác đơn vị

Phương thức **scheduleRetry(timeoutMs, maxAttempts, backoffSeconds)** đều nhận **number** và từng có lỗi truyền nhầm.

**Câu hỏi:** Giải pháp nào giảm sai sót mà không tạo object vô nghĩa?

**Gợi ý:** Đặt tên thể hiện đơn vị, cân nhắc các kiểu bao (*branded types*) hoặc value object cho thời lượng khi hệ thống cần phân biệt đơn vị, và model riêng cho **RetryPolicy** nếu ba trường tạo thành chính sách có quy tắc chung. Bổ sung test ranh giới và kiểm tra đơn vị ở biên; tránh chỉ gói thành **{ a, b, c }**.

## 11. Checklist trước khi chuyển sang Parameter Object

1. **Dấu hiệu:** Rủi ro thật của danh sách tham số dài là gì: khó đọc, đảo đối số, thay đổi lan rộng hay nhiều trách nhiệm?
2. **Ý nghĩa:** Nhóm tham số mới có tên miền rõ ràng không? Có bất biến hoặc vòng đời chung không?
3. **Phạm vi:** Hàm thực sự cần mọi trường của object hay chỉ cần một tập nhỏ?
4. **Trách nhiệm:** Object mới có che giấu Long Method/Large Class hoặc làm dependency lan sang nhiều lớp không?
5. **Hợp đồng:** Đầu vào, ngưỡng, cách làm tròn, lỗi, side effect và thứ tự thực thi có được bảo toàn?
6. **Tương thích:** Caller công khai nào còn dùng chữ ký cũ? Có cần adapter, overload hoặc deprecation?
7. **Kiểm chứng:** Test tại biên, trường hợp biên và phép so sánh trước/sau đã được chuẩn bị chưa?
8. **Lợi ích:** Sự rõ ràng, khả năng sửa và coupling có thật sự cải thiện hay chỉ giảm số đối số trên một dòng?

## Ghi nhớ

- **Long Parameter List là một dấu hiệu cần chẩn đoán**, không phải lỗi chỉ dựa trên số lượng tham số.
- **Parameter Object có giá trị khi biểu diễn một khái niệm có ý nghĩa**, có trách nhiệm, quan hệ hoặc bất biến rõ; object tên **params** chưa tự giải quyết vấn đề thiết kế.
- **Truyền đúng dữ liệu hàm cần.** Tránh cả việc tách một khái niệm thành hàng loạt giá trị rời lẫn việc truyền một context khổng lồ cho helper chỉ dùng một trường.
- **Refactoring phải bảo toàn hợp đồng hiện có.** Khi đổi chữ ký public, cần kiểm tra caller và cân nhắc adapter hoặc kế hoạch chuyển đổi; thay đổi validation và default là quyết định nghiệp vụ riêng.
- **Dựa trên ngữ cảnh, test và chỉ số** để chọn Introduce Parameter Object, Preserve Whole Object, Extract Function, Move Method hoặc giữ thiết kế hiện tại; không tối ưu máy móc theo số tham số.
