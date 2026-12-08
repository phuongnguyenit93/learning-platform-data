# Di chuyển bên gọi từng bước và kiểm thử tương thích chữ ký

> **Chương:** Danh sách tham số dài  
> **Phạm vi module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện code smell, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp.

Một hàm nhận nhiều tham số có thể khiến người gọi khó nhớ vị trí, dễ truyền nhầm hai giá trị cùng kiểu và phải sửa hàng loạt khi hợp đồng thay đổi. Đó là dấu hiệu **Long Parameter List**. Một hướng refactoring thường gặp là **Introduce Parameter Object**: gom những tham số cùng mô tả một yêu cầu thành đối tượng có tên trường rõ nghĩa. Nhưng việc thay đổi chữ ký hàm có thể làm nhiều bên gọi (caller) không còn biên dịch, làm hỏng chương trình JavaScript vẫn gọi theo cách cũ, hoặc âm thầm thay đổi giá trị mặc định và tác dụng phụ.

Vì thế, ngoài cách chọn ranh giới của parameter object, người phát triển phải biết **di chuyển từng caller và chứng minh tính tương thích của chữ ký**. Bài học này sử dụng TypeScript để minh họa chiến lược chuyển dần từ các tham số vị trí sang request object, cách đặt adapter cho lời gọi cũ, kiểm thử kiểu dữ liệu lẫn hành vi runtime, rồi gỡ bỏ đường cũ khi đủ bằng chứng. Cùng tư duy kiểm chứng này cũng hữu ích khi xử lý **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**.

Sau bài học, bạn có thể:

- Nhận diện Long Parameter List trong ngữ cảnh nghiệp vụ, tránh kết luận từ một ngưỡng số tham số cứng.
- Liệt kê **caller, chữ ký cũ, giá trị mặc định, kiểu dữ liệu, lỗi và tác dụng phụ** trước khi đổi API.
- Tạo một request object có ý nghĩa nghiệp vụ và giữ adapter tạm thời cho chữ ký cũ.
- Chuyển dần từng caller, kiểm tra không truyền nhầm trường hoặc thay đổi trình tự gọi.
- Xây dựng test kiểm tra tương thích ở mức **type-check, runtime, hợp đồng tích hợp**.
- Quyết định lúc nào có thể bỏ adapter cũ, hoặc khi nào phải giữ API cũ do cam kết tương thích.

## 1. Long Parameter List là dấu hiệu, không phải bản án

Quan sát lời gọi giả định:

```ts
await shipmentService.book(
  "O-42", "ADDR-9", "CT-1", "EXPRESS",
  "2026-12-15T09:00:00Z", 30000, "buyer@example.test"
);
```

Người đọc phải biết lần lượt chuỗi nào là ID đơn, chuỗi nào là địa chỉ, mã hãng vận chuyển và cấp dịch vụ. Nếu hai ID đều có kiểu `string`, TypeScript vẫn có thể cho phép truyền đảo vị trí. Con số `30000` cũng thiếu thông tin nếu người gọi không biết đó là số tiền bảo hiểm theo **cents**, số lượng hàng hay khối lượng.

Long Parameter List đáng xem xét khi có thêm những bằng chứng sau:

| Dấu hiệu | Rủi ro có thể xảy ra | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Nhiều tham số cùng kiểu `string` hoặc `number` | Đảo nhầm vị trí mà vẫn biên dịch | Caller hiện có, bug lịch sử, test kiểm tra payload |
| Một nhóm giá trị luôn được truyền cùng nhau | Khái niệm nghiệp vụ chưa được mô hình hóa | Nhóm tham số có cùng ý nghĩa và cùng lý do thay đổi không? |
| Phải thêm một tham số và sửa hàng chục caller | Chi phí thay đổi lan rộng, gần với Shotgun Surgery | Đường gọi nào thực sự cần giá trị mới? |
| Nhiều `true`, `false`, `null`, `undefined` ở cuối lời gọi | Ý định và quy tắc mặc định bị che giấu | Các cờ có liên quan hay biểu diễn nhiều chế độ khác nhau? |
| Cùng một hàm nhận dependency, dữ liệu miền và tùy chọn trình bày | Trách nhiệm có thể bị trộn | Có cần tách service, use case hoặc policy trước không? |

Một hàm toán học với vài tham số độc lập, dễ hiểu hoặc một hàm dùng theo chuẩn thư viện ổn định chưa chắc cần đổi. Đưa tất cả tham số vào một `Options` khổng lồ cũng có thể **che đi trách nhiệm bị trộn**, thậm chí làm caller tạo request object phức tạp hơn lời gọi ban đầu.

## 2. “Tương thích chữ ký” gồm nhiều tầng

**Chữ ký (signature)** thường nói về tên hàm, danh sách tham số, kiểu dữ liệu, tính bắt buộc/tùy chọn và kiểu kết quả. Nhưng một refactoring thực tế cần phân biệt các mức tương thích:

| Mức | Điều cần giữ | Ví dụ cách kiểm tra |
| --- | --- | --- |
| **Tương thích mã nguồn** | Caller TypeScript cũ vẫn được type-check nếu cam kết chưa bỏ | `tsc --noEmit`, kiểm tra build của các package phụ thuộc |
| **Tương thích runtime** | Caller JavaScript cũ vẫn truyền đối số và nhận kết quả/lỗi đúng | Test gọi hàm với chữ ký cũ sau khi build |
| **Tương thích hành vi** | Dữ liệu gửi đi, giá trị mặc định, số lần gọi, lỗi, thứ tự tác dụng phụ như trước | Unit/characterization test với fake gateway |
| **Tương thích hợp đồng ngoài** | API HTTP, event schema, DTO, mã được sinh tự động và bản cài client còn hoạt động | Contract/integration test, kiểm tra phiên bản consumer |
| **Tương thích vận hành** | Không đứt luồng triển khai, quan sát và rollback nếu cần | Smoke test, đo caller cũ còn sử dụng, kế hoạch phát hành |

Một chương trình biên dịch thành công **không chứng minh** đã giữ hành vi. Ngược lại, bộ test runtime thành công nhưng một package TypeScript cũ không còn type-check cũng là lỗi tương thích nếu API đã cam kết ổn định. TypeScript xóa thông tin kiểu khi biên dịch; overload và các kiểu request object không tự tạo kiểm tra hợp lệ ở runtime.

### Đặt câu hỏi về phạm vi sử dụng

- **Hàm private trong một repository:** có thể đổi tất cả caller trong một thay đổi nếu kiểm soát được phạm vi, nhưng vẫn nên refactor từng bước nhỏ để dễ xác minh.
- **Hàm public của package được nhiều ứng dụng dùng:** có thể phải giữ chữ ký cũ một thời gian, phát hành API mới song song hoặc tạo phiên bản major khi bỏ API.
- **Endpoint HTTP/event:** client có thể triển khai không cùng nhịp; thay đổi tham số nội bộ không được âm thầm đổi JSON/schema bên ngoài.
- **JavaScript, reflection, plugin và callback:** caller có thể không nằm trong phạm vi type-check; cần test hoặc kiểm kê riêng.

## 3. Ví dụ trước refactoring: đặt lịch vận chuyển với bảy tham số

Giả định một ứng dụng đặt lịch gửi hàng, sử dụng một cổng vận chuyển. Dữ liệu có kiểu đơn giản để tập trung vào vấn đề chữ ký:

```ts
type ServiceLevel = "STANDARD" | "EXPRESS";

type BookingPayload = {
  orderId: string;
  deliveryAddressId: string;
  carrierCode: string;
  serviceLevel: ServiceLevel;
  pickupDateIso: string;
  insuredValueCents: number;
  notificationEmail?: string;
};

type BookingResult = { bookingId: string };

interface ShipmentGateway {
  create(payload: BookingPayload): Promise<BookingResult>;
}

class ShipmentService {
  constructor(private readonly gateway: ShipmentGateway) {}

  async book(
    orderId: string,
    deliveryAddressId: string,
    carrierCode: string,
    serviceLevel: ServiceLevel,
    pickupDateIso: string,
    insuredValueCents: number,
    notificationEmail?: string
  ): Promise<BookingResult> {
    if (!orderId || !deliveryAddressId) {
      throw new Error("Missing target");
    }
    if (!Number.isSafeInteger(insuredValueCents)
        || insuredValueCents < 0) {
      throw new Error("Invalid insurance");
    }

    return this.gateway.create({
      orderId,
      deliveryAddressId,
      carrierCode,
      serviceLevel,
      pickupDateIso,
      insuredValueCents,
      notificationEmail
    });
  }
}
```

Caller cũ:

```ts
await shipmentService.book(
  "O-42",
  "ADDR-9",
  "CT-1",
  "EXPRESS",
  "2026-12-15T09:00:00Z",
  30000,
  "buyer@example.test"
);
```

Ví dụ quy định `insuredValueCents` là **số nguyên đơn vị tiền nhỏ nhất** trong một loại tiền đã được thống nhất; không mô tả quy tắc đa tiền tệ, tỷ giá hoặc giới hạn thực tế của hãng vận chuyển. Chuỗi ngày ISO được truyền nguyên văn; ví dụ **không** tự phân tích múi giờ hoặc đổi định dạng ngày.

### Hợp đồng hiện tại phải ghi trước khi sửa

| Tình huống | Hành vi hiện tại |
| --- | --- |
| `orderId` hoặc `deliveryAddressId` rỗng | Promise reject với thông báo `Missing target`; không gọi gateway |
| `insuredValueCents` không phải số nguyên an toàn hoặc âm | Promise reject với `Invalid insurance`; không gọi gateway |
| Dữ liệu hợp lệ | Gọi `gateway.create` **đúng một lần** với các giá trị tương ứng |
| Không truyền `notificationEmail` | Payload gửi gateway vẫn có khóa `notificationEmail` với giá trị `undefined` trong mã minh họa |
| Gateway từ chối Promise | `book` reject với lỗi gateway; không đổi thành thành công |
| Gateway trả về booking ID | `book` trả về `BookingResult` có ID đó |

Điểm thường bị bỏ sót: **khóa vắng mặt** và **khóa có giá trị `undefined`** có thể được xử lý khác nhau bởi một số thư viện, dù `JSON.stringify` thường bỏ khóa có giá trị `undefined` trong object. Với ví dụ này, ta giữ chính xác việc tạo khóa `notificationEmail` ở payload nội bộ. Nếu hợp đồng bên ngoài xem hai dạng này tương đương, có thể quyết định khác, nhưng phải có bằng chứng.

## 4. Thiết kế đích: request object có một mục đích rõ ràng

Thay vì bảy tham số vị trí, sử dụng một đối tượng đại diện cho **yêu cầu đặt lịch vận chuyển**:

```ts
type BookShipmentRequest = {
  orderId: string;
  deliveryAddressId: string;
  carrierCode: string;
  serviceLevel: ServiceLevel;
  pickupDateIso: string;
  insuredValueCents: number;
  notificationEmail?: string;
};
```

Caller mới:

```ts
await shipmentService.bookWithRequest({
  orderId: "O-42",
  deliveryAddressId: "ADDR-9",
  carrierCode: "CT-1",
  serviceLevel: "EXPRESS",
  pickupDateIso: "2026-12-15T09:00:00Z",
  insuredValueCents: 30000,
  notificationEmail: "buyer@example.test"
});
```

Tên trường giúp quan sát rõ vai trò của từng chuỗi, con số và tùy chọn. Một caller có thể chỉ truyền sáu trường bắt buộc, bỏ hẳn `notificationEmail`. Sau này, nếu thêm một lựa chọn **thật sự tùy chọn**, caller hiện có thường không cần đổi chữ ký vị trí.

Tuy nhiên, request object **không tự kiểm tra ngữ nghĩa**: `orderId` và `deliveryAddressId` vẫn đều là `string`, nên người lập trình vẫn có thể gán sai giá trị cho đúng tên trường. Cần test và khi hợp lý, có thể dùng branded types hoặc value objects:

```ts
type OrderId = string & { readonly __brand: "OrderId" };
type DeliveryAddressId = string & {
  readonly __brand: "DeliveryAddressId"
};
```

Đây là một hướng thiết kế độc lập, chỉ nên áp dụng nếu mức độ rủi ro và cách xây dựng/kiểm tra ID đã rõ. Brand type của TypeScript không ngăn đầu vào JavaScript hoặc dữ liệu mạng sai ở runtime.

### Khi nào gom, khi nào tách sâu hơn?

Một request object tốt có **đơn vị ý nghĩa**: các trường cùng mô tả một lệnh `book shipment`. Nếu hàm còn nhận cả SMTP password, database connection, formatter báo cáo và nhiều cờ thay đổi workflow, vấn đề có thể nằm ở **trách nhiệm hoặc dependency injection** chứ không chỉ chữ ký dài. Đừng gom mọi thứ vào `GlobalContext` và coi đó là giải quyết Long Parameter List.

## 5. Tạo adapter tương thích trước khi chuyển caller

Cách chuyển dần dễ kiểm soát là **giới thiệu API mới** `bookWithRequest` và giữ `book` với chữ ký cũ như một adapter. Cả hai đường đi phải dùng **cùng một điểm thực thi quy tắc** để tránh Duplicate Code.

Đây là **phiên bản thay thế** cho lớp `ShipmentService` ở phần 3 (không khai báo hai lớp trùng tên trong cùng file):

```ts
class ShipmentService {
  constructor(private readonly gateway: ShipmentGateway) {}

  /** @deprecated Dùng bookWithRequest với BookShipmentRequest. */
  async book(
    orderId: string,
    deliveryAddressId: string,
    carrierCode: string,
    serviceLevel: ServiceLevel,
    pickupDateIso: string,
    insuredValueCents: number,
    notificationEmail?: string
  ): Promise<BookingResult> {
    return this.bookWithRequest({
      orderId,
      deliveryAddressId,
      carrierCode,
      serviceLevel,
      pickupDateIso,
      insuredValueCents,
      notificationEmail
    });
  }

  async bookWithRequest(
    request: Readonly<BookShipmentRequest>
  ): Promise<BookingResult> {
    if (!request.orderId || !request.deliveryAddressId) {
      throw new Error("Missing target");
    }
    if (!Number.isSafeInteger(request.insuredValueCents)
        || request.insuredValueCents < 0) {
      throw new Error("Invalid insurance");
    }

    return this.gateway.create({
      orderId: request.orderId,
      deliveryAddressId: request.deliveryAddressId,
      carrierCode: request.carrierCode,
      serviceLevel: request.serviceLevel,
      pickupDateIso: request.pickupDateIso,
      insuredValueCents: request.insuredValueCents,
      notificationEmail: request.notificationEmail
    });
  }
}
```

Những chủ đích của phiên bản này:

1. Tên `book`, thứ tự tham số, tính tùy chọn của tham số cuối và kiểu trả về `Promise<BookingResult>` **giữ nguyên** cho các caller cũ.
2. `bookWithRequest` là nơi duy nhất thực thi **đúng thứ tự hai kiểm tra**, rồi gọi gateway một lần.
3. Adapter chuyển một-một các giá trị; không thêm default, không chuẩn hóa email, không phân tích hoặc thay đổi ngày.
4. `notificationEmail` vẫn được tạo thành khóa ở payload gửi gateway, kể cả khi caller bỏ qua tham số tùy chọn.
5. Lỗi validation và lỗi gateway vẫn dẫn tới Promise rejection; adapter không nuốt lỗi hay thực hiện retry.
6. `Readonly<BookShipmentRequest>` hạn chế gán lại thuộc tính ở mức kiểu, nhưng chỉ là **readonly nông** và không đóng băng object ở runtime.

Một request object không nên được sửa trực tiếp bên trong service nếu caller còn giữ tham chiếu. Ở ví dụ, service **đọc** các trường và tạo payload mới. Điều đó cũng giúp tránh một class of bug khi caller dùng lại request cho thao tác khác.

### Sơ đồ chuyển tiếp

```mermaid
flowchart LR
    A["Caller cũ: book(a,b,c,...)"] --> B["Adapter book"]
    B --> D["bookWithRequest(request)"]
    C["Caller mới: bookWithRequest({...})"] --> D
    D --> E["Validation chung"]
    E --> F["ShipmentGateway.create"]
```

**Chú ý:** hai đường API tồn tại cùng lúc chỉ trong giai đoạn cần tương thích, hoặc dài hạn nếu thư viện có cam kết giữ hàm cũ. Việc có adapter không bắt buộc mọi caller đổi cùng một lần triển khai.

## 6. Di chuyển từng caller theo một chuỗi có thể kiểm chứng

### Bước 1 — Kiểm kê bên gọi và mức độ phụ thuộc

Tìm nơi khai báo hàm, những lời gọi trực tiếp, import lại, wrapper, mock, callback và test. Với TypeScript/JavaScript, nên dùng **Find References** của IDE hoặc language server để có tham chiếu chính xác; tìm kiếm văn bản hỗ trợ phát hiện caller động hoặc các vị trí gọi gián tiếp.

Ví dụ truy vấn tìm ứng viên (không phải bằng chứng rằng mọi vị trí tìm được đều là caller thật):

```bash
rg "shipmentService\.book\(" src test
rg "bookWithRequest|\.book\(" src test
```

Trong dự án thật, thư mục, alias và cách đặt tên có thể khác; cần đọc call site trước khi sửa. Không quên các consumer **ngoài repository**, bản phát hành cũ, mã JavaScript không type-check hoặc mock có chữ ký giống API.

Lập bảng di chuyển:

| Caller | Phụ thuộc vào chữ ký cũ? | Mức độ rủi ro | Hình thức xác minh |
| --- | --- | --- | --- |
| `CheckoutUseCase` | Gọi đủ bảy tham số | Cao nếu tạo booking thật | Unit + integration/contract test |
| `AdminRetryHandler` | Bỏ email tùy chọn | Cao vì đường retry | Test missing/undefined và số lần gọi |
| `OrderPreview` | Chỉ tạo báo giá, nếu thật sự có gọi booking | Cần xác nhận vì có thể tác dụng phụ không cần thiết | Kiểm tra luồng nghiệp vụ, side effects |
| Package khác | Có thể gọi API public | Không biết nếu chưa kiểm kê | Type-check consumer, kiểm thử tương thích phiên bản |
| Test/mocks | Có thể stub `book` | Trung bình | Đổi stub đúng phương thức và hợp đồng |

### Bước 2 — Đóng băng hành vi đang có

Trước khi đổi caller, ghi lại:

- Input hợp lệ, trường hợp thiếu ID, số bảo hiểm âm hoặc không phải số nguyên an toàn.
- Payload gửi gateway, bao gồm `undefined` ở tham số tùy chọn, đơn vị tiền và chuỗi ngày nguyên văn.
- Số lần gateway được gọi, Promise resolve/reject và kiểu lỗi mà caller nhận.
- Nếu API thực có logging/metrics, retry, transaction hoặc callback: xác định chúng có phải hành vi cần giữ không.

Viết characterization test trước, hoặc chạy các test đã có làm baseline. Nếu hành vi hiện hữu sai nghiệp vụ, cần phân biệt bản sửa bug với refactoring chữ ký để dễ quy nguyên nhân thay đổi.

### Bước 3 — Thêm request object và adapter, chưa chuyển caller nào

Biên dịch và chạy test chữ ký cũ. Tại thời điểm này, mọi caller hiện có vẫn hoạt động. Chỉ thêm một đường gọi mới được kiểm tra có ý nghĩa tương đương.

Một quy tắc quan trọng: **không lặp lại validation ở hai API**, vì sau này đổi quy tắc rất dễ sửa một đường mà quên đường còn lại. Adapter chỉ làm chuyển đổi tham số, còn xử lý nghiệp vụ ở điểm chung.

### Bước 4 — Chuyển từng caller và giữ đúng mapping

Ví dụ chuyển caller Checkout:

```ts
// Trước:
await shipmentService.book(
  order.id,
  deliveryAddress.id,
  carrier.code,
  "EXPRESS",
  pickupDateIso,
  insuredValueCents,
  customer.email
);

// Sau:
await shipmentService.bookWithRequest({
  orderId: order.id,
  deliveryAddressId: deliveryAddress.id,
  carrierCode: carrier.code,
  serviceLevel: "EXPRESS",
  pickupDateIso,
  insuredValueCents,
  notificationEmail: customer.email
});
```

Ở bước này **không** đồng thời đổi cách chọn hãng vận chuyển, tính giá bảo hiểm, retry hoặc xử lý email. Mục tiêu của diff là “lời gọi dùng cú pháp mới với cùng giá trị”. Chạy lại test của caller đó, xác nhận payload và lỗi. Sau khi một caller được chuyển và xác minh, mới chuyển caller khác.

Với caller không gửi email:

```ts
// Trước: bỏ tham số cuối.
await shipmentService.book(
  order.id, address.id, carrier.code,
  "STANDARD", pickupDateIso, 0
);

// Sau: không cần trường notificationEmail.
await shipmentService.bookWithRequest({
  orderId: order.id,
  deliveryAddressId: address.id,
  carrierCode: carrier.code,
  serviceLevel: "STANDARD",
  pickupDateIso,
  insuredValueCents: 0
});
```

Nhờ mapping tường minh trong `bookWithRequest`, payload tới gateway vẫn có `notificationEmail: undefined`. Tuy nhiên, đây là **tính chất của cách cài đặt ví dụ**, không phải bảo đảm cho mọi implementation. Nếu dùng spread hoặc serialize trực tiếp đối tượng mới, sự khác nhau giữa khóa không tồn tại và khóa có giá trị `undefined` phải được kiểm chứng.

### Bước 5 — Kiểm tra các caller còn lại

Sau mỗi nhóm nhỏ, chạy type-check, test hành vi và kiểm tra các caller chưa chuyển. Với caller công khai ở ngoài hệ thống, có thể cần giữ adapter qua nhiều bản phát hành. Đừng xóa `book` chỉ vì tìm kiếm trong một repository trả về không có kết quả.

### Bước 6 — Gỡ đường cũ theo chính sách tương thích

Khi có bằng chứng tất cả caller thuộc phạm vi kiểm soát đã chuyển, xác định có thể xóa API cũ hay chưa. Nếu `book` là public API, việc xóa có thể là **breaking change** và cần chu kỳ thông báo/versioning. Nếu hàm nội bộ, chỉ xóa khi các test và build xác nhận không còn caller cần chữ ký cũ. Cập nhật tài liệu và test chữ ký chính thức.

## 7. Kiểm thử tương thích chữ ký với Vitest

Mỗi kiểu kiểm thử bắt một nhóm lỗi khác nhau. Dưới đây là ví dụ chạy ở môi trường sử dụng phiên bản `ShipmentService` **sau khi thêm adapter**, kèm các kiểu `BookingPayload`, `BookingResult` và `ShipmentGateway` đã định nghĩa.

### 7.1. So sánh chính xác payload của lời gọi cũ và mới

```ts
import { describe, expect, it } from "vitest";

function createFixture() {
  const calls: BookingPayload[] = [];
  const gateway: ShipmentGateway = {
    async create(payload) {
      calls.push(payload);
      return { bookingId: "B-100" };
    }
  };
  return { service: new ShipmentService(gateway), calls };
}

describe("ShipmentService signature migration", () => {
  it("hai chữ ký gửi cùng payload và nhận cùng kết quả", async () => {
    const { service, calls } = createFixture();
    const request: BookShipmentRequest = {
      orderId: "O-42",
      deliveryAddressId: "ADDR-9",
      carrierCode: "CT-1",
      serviceLevel: "EXPRESS",
      pickupDateIso: "2026-12-15T09:00:00Z",
      insuredValueCents: 30000,
      notificationEmail: "buyer@example.test"
    };

    const oldResult = await service.book(
      request.orderId,
      request.deliveryAddressId,
      request.carrierCode,
      request.serviceLevel,
      request.pickupDateIso,
      request.insuredValueCents,
      request.notificationEmail
    );
    const newResult = await service.bookWithRequest(request);

    expect(calls).toHaveLength(2); // Một gateway call cho mỗi request.
    expect(calls[0]).toStrictEqual(calls[1]);
    expect(oldResult).toStrictEqual(newResult);
    expect(oldResult).toEqual({ bookingId: "B-100" });
  });
});
```

Test này bắt lỗi đảo `orderId` với `deliveryAddressId`, bỏ quên field, biến đổi đơn vị và khác biệt dữ liệu gửi gateway. Vì dùng hai lần gọi độc lập với fake, nó **không chứng minh** có thể gọi booking thật hai lần an toàn; không chạy song song hai lời gọi trên hệ thống vận chuyển ngoài.

### 7.2. Giá trị tùy chọn: vắng mặt và `undefined`

```ts
it("bỏ email vẫn giữ payload của API cũ", async () => {
  const { service, calls } = createFixture();
  await service.book(
    "O-42", "ADDR-9", "CT-1", "STANDARD",
    "2026-12-15T09:00:00Z", 0
  );
  await service.bookWithRequest({
    orderId: "O-42",
    deliveryAddressId: "ADDR-9",
    carrierCode: "CT-1",
    serviceLevel: "STANDARD",
    pickupDateIso: "2026-12-15T09:00:00Z",
    insuredValueCents: 0
  });

  expect(calls[0]).toStrictEqual(calls[1]);
  expect(Object.prototype.hasOwnProperty.call(
    calls[0], "notificationEmail"
  )).toBe(true);
  expect(calls[0].notificationEmail).toBeUndefined();
});
```

Với API có default, phải bổ sung test cho **bỏ tham số**, **truyền `undefined`**, và **truyền `null` nếu hợp đồng cho phép**. Chúng không luôn tương đương. Ví dụ `function f(x = 5)` dùng `5` khi bỏ `x` hoặc truyền `undefined`, nhưng **không** dùng `5` nếu truyền `null` ở runtime. Một phép refactor sử dụng `x ?? 5` sẽ đổi hành vi cho `null`.

### 7.3. Giữ cùng loại lỗi và không phát sinh side effect ở dữ liệu lỗi

```ts
it("hai chữ ký cùng từ chối thiếu orderId", async () => {
  const { service, calls } = createFixture();

  await expect(service.book(
    "", "ADDR-9", "CT-1", "EXPRESS",
    "2026-12-15T09:00:00Z", 30000
  )).rejects.toThrow("Missing target");

  await expect(service.bookWithRequest({
    orderId: "",
    deliveryAddressId: "ADDR-9",
    carrierCode: "CT-1",
    serviceLevel: "EXPRESS",
    pickupDateIso: "2026-12-15T09:00:00Z",
    insuredValueCents: 30000
  })).rejects.toThrow("Missing target");

  expect(calls).toHaveLength(0);
});
```

Một bài kiểm chứng đầy đủ hơn sẽ kiểm tra `Invalid insurance`, lỗi gateway rejection và những mã lỗi/metadata mà caller phụ thuộc. Chỉ đổi từ `throw` sang trả về `null`, hoặc catch lỗi rồi trả `{ bookingId: "" }`, là thay đổi hành vi dù caller mới dễ gọi hơn.

### 7.4. Kiểm thử chữ ký tĩnh bằng trình biên dịch

Trong TypeScript, test runtime không bảo đảm caller gõ đúng kiểu. Có thể giữ một tệp **chỉ dùng để type-check**, không chạy trực tiếp:

```ts
function checkSignatures(service: ShipmentService): void {
  void service.book(
    "O-1", "A-1", "CT-1", "STANDARD",
    "2026-12-15T09:00:00Z", 0
  );
  void service.bookWithRequest({
    orderId: "O-1",
    deliveryAddressId: "A-1",
    carrierCode: "CT-1",
    serviceLevel: "STANDARD",
    pickupDateIso: "2026-12-15T09:00:00Z",
    insuredValueCents: 0
  });

  // @ts-expect-error: thiếu các trường bắt buộc.
  void service.bookWithRequest({ orderId: "O-1" });

  // @ts-expect-error: "RUSH" không thuộc ServiceLevel.
  void service.bookWithRequest({ orderId: "O-1", deliveryAddressId: "A-1", carrierCode: "CT-1", serviceLevel: "RUSH", pickupDateIso: "2026-12-15T09:00:00Z", insuredValueCents: 0 });
}
```

Với `@ts-expect-error`, vị trí thông báo lỗi của TypeScript có thể nằm ở **dòng thuộc tính sai** trong object nhiều dòng thay vì dòng gọi hàm. Đặt trường hợp sai trên **một dòng** như ví dụ, hoặc đặt chỉ thị ngay vị trí lỗi thực tế theo compiler; nếu không, build có thể báo “Unused '@ts-expect-error' directive”. Lệnh thường dùng trong project TypeScript là `tsc --noEmit` với `tsconfig` của project. Kiểm tra declaration `.d.ts` và package consumer nếu API phát hành cho bên khác; không chỉ kiểm tra mã implementation.

## 8. Những lỗi tương thích thường bị bỏ sót

### 8.1. Đổi quy tắc default ngay khi gom tham số

Giả sử chữ ký cũ có `notify = true`. Nếu object mới dùng `notify: false` làm default, hoặc một code path dùng `request.notify ?? false`, caller bỏ tham số sẽ đổi hành vi. Nên lập bảng cho từng giá trị:

| Caller truyền | Chữ ký có default `true` | Phép xử lý dùng `?? true` | Điều cần lưu ý |
| --- | --- | --- | --- |
| Bỏ qua / `undefined` | `true` | `true` | Thường tương đương |
| `false` | `false` | `false` | Phải giữ giá trị rõ ràng |
| `null` tại runtime | `null` | `true` | **Không tương đương** |

Trong ví dụ `ShipmentService`, ta chủ động **không thêm default mới**. Với hệ thống thật, hãy viết test cho từng trường hợp được hợp đồng hỗ trợ, thay vì giả định object và tham số vị trí luôn như nhau.

### 8.2. Thay đổi thứ tự đánh giá các biểu thức đối số

Trong JavaScript, các biểu thức đối số được đánh giá từ trái sang phải. Khi chuyển:

```ts
legacyBook(nextOrderId(), nextAddressId());
```

sang object:

```ts
newBook({
  deliveryAddressId: nextAddressId(),
  orderId: nextOrderId()
});
```

thứ tự gọi đã **bị đảo**. Nếu các hàm tạo ID có side effect, phụ thuộc trạng thái, throw hoặc log, đây là thay đổi hành vi. Khi chuyển caller, giữ thứ tự đánh giá hoặc tách thành các biến tạm rõ ràng trước khi dựng request. Với dữ liệu thuần, việc thay thứ tự khai báo field ít rủi ro hơn nhưng vẫn nên hạn chế đổi không cần thiết.

### 8.3. Đổi thời điểm đọc dữ liệu

Nếu caller cũ đọc `clock.now()` rồi `config.getLimit()` ngay trước lời gọi, nhưng sau refactoring tạo request sớm rồi dùng lại ở nhiều nơi, dữ liệu thời gian/cấu hình có thể cũ. Cần làm rõ **snapshot nào thuộc hợp đồng**, khi nào dựng request, khi nào gửi và có được tái sử dụng object hay không.

### 8.4. Thêm `await`, retry hoặc catch ngoài dự kiến

API mới phải giữ cách trả Promise, lỗi và số lần gọi. Một wrapper:

```ts
async function legacyBook(): Promise<BookingResult> {
  try {
    return await newBook();
  } catch {
    return { bookingId: "" };
  }
}
```

đã nuốt lỗi và thay đổi hành vi. Ví dụ rút gọn này chỉ minh họa lỗi; API thực sẽ có tham số. Không nhân tiện thêm retry hoặc chạy song song khi mục tiêu hiện tại chỉ là thay chữ ký.

### 8.5. Mất thuộc tính hoặc sai thứ tự chuyển đổi

Một đối tượng có `pickupDateIso` và `insuredValueCents` phải map đúng các trường cũ. Nếu dùng destructuring rồi tạo payload thiếu `notificationEmail`, hoặc đổi cents sang đơn vị tiền chính mà không có yêu cầu, kết quả khác nhau dù code vẫn biên dịch. Cẩn thận với `{ ...defaults, ...request }`: giá trị `undefined` rõ ràng có thể ghi đè default, còn `{ ...request, ...defaults }` có thể ghi đè lựa chọn hợp lệ của caller.

### 8.6. Quên JavaScript caller, callback hoặc function identity

Một package TypeScript có thể được gọi từ JavaScript, plugin hoặc code dùng dynamic property. Những nơi này không được type-check cùng project. Nếu có consumer dựa trên `function.length`, tên phương thức, decorator, reflection, `bind` hoặc mock theo tên method, việc đổi chữ ký cũng có thể ảnh hưởng. Không cần thiết kế cho mọi trường hợp tưởng tượng; chỉ cần **kiểm kê hợp đồng thực tế** trước khi bỏ API cũ.

### 8.7. Thay cơ chế chia sẻ object mutable

Trước đây caller truyền từng giá trị primitive; sau này có thể truyền một object có thể sửa được rồi tái sử dụng. Nếu service hoặc tầng trung gian giữ tham chiếu và cập nhật trường, một yêu cầu có thể làm thay đổi yêu cầu khác. Nếu cần giữ snapshot, sao chép và xác thực theo hợp đồng; `Readonly<T>` chỉ ngăn gán trực tiếp trong hệ thống kiểu TypeScript.

## 9. Adapter, overload hay phiên bản API mới?

Không có một lựa chọn đúng cho mọi phạm vi.

| Cách chuyển | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| **Tên mới + adapter tên cũ** | Muốn chuyển dần caller và dễ tìm nơi còn dùng API cũ | Hai entry point tồn tại tạm thời; cần kế hoạch bỏ adapter |
| **Overload cùng tên** | Cần hỗ trợ cả positional và object trên cùng tên public | Implementation phải phân nhánh runtime; dễ mơ hồ nếu kiểu đầu tiên có dạng giống nhau |
| **Đổi đồng loạt trong một repository** | Mọi caller đều do một nhóm quản lý, đủ test và khả năng triển khai cùng lúc | Diff lớn; khó phát hiện call site động và test chưa bao phủ |
| **API phiên bản mới** | Hợp đồng công khai không thể bỏ kiểu cũ ngay | Phải duy trì version/adapter và kế hoạch migration |
| **Giữ chữ ký cũ có chủ đích** | API ổn định, ít vấn đề và lợi ích chuyển thấp | Long Parameter List còn tồn tại; có thể cải thiện tài liệu/test trước |

### Overload của TypeScript không tự chuyển đối số ở runtime

Có thể khai báo các overload của cùng một phương thức cho hai hình thức gọi. Nhưng **overload signatures bị xóa khi chuyển sang JavaScript**; implementation phải tự phân biệt `string` và request object và chuyển chính xác sang một lõi chung. Nếu hình dạng dữ liệu không có cách phân biệt chắc chắn, overload dễ khiến API khó hiểu. Với phạm vi ví dụ, hai tên `book` và `bookWithRequest` cho phép theo dõi chuyển đổi rõ ràng.

### Không biến adapter thành nơi chứa nghiệp vụ mới

Adapter chỉ nên map đầu vào và gọi một xử lý chung. Nếu phải điều chỉnh validation, chuẩn hóa ngày tháng hoặc áp chính sách khác cho caller cũ, cần xác định đó là **yêu cầu nghiệp vụ** hay **sai khác tương thích**, và bảo vệ bằng test riêng. Không để hai nhánh phát triển thành hai bản sao nghiệp vụ vì khi đó refactoring có thể tạo Duplicate Code và Shotgun Surgery mới.

## 10. Theo dõi tiến độ di chuyển và điều kiện bỏ chữ ký cũ

Một checklist giúp reviewer và người thực hiện không bỏ sót hợp đồng:

| Mốc | Bằng chứng hoàn thành |
| --- | --- |
| Đã hiểu hợp đồng cũ | Có bảng tham số, giá trị mặc định, lỗi, kết quả, side effect |
| Đã kiểm kê caller | Có danh sách caller trong repo, consumer ngoài repo nếu có, mock và tài liệu |
| Đã đưa vào API mới | Request object có tên trường/đơn vị rõ; adapter cũ còn hoạt động |
| Đã viết baseline test | Test runtime cũ, mới, optional/default, lỗi, payload và số lần gọi |
| Đã chuyển từng caller | Mỗi diff chỉ đổi cách truyền tham số, có test tại caller tương ứng |
| Đã kiểm tra type-check | Package hiện tại và consumer TypeScript liên quan đều biên dịch |
| Đã kiểm tra runtime contract | JS caller, schema ngoài và integration quan trọng được xác minh |
| Đã loại bỏ đường cũ khi được phép | Không còn consumer cần API cũ, có versioning/communication nếu là public API |

Chỉ số hữu ích là **số caller chưa chuyển, số đường code phải giữ tương thích, số lỗi do mapping tham số, thời gian sửa một thay đổi chữ ký**. Không coi “ít tham số hơn” là tiêu chí thành công duy nhất. Nếu request object ngày càng chứa các trường không liên quan và làm nhóm phải sửa cùng lúc nhiều tầng, cần xem lại ranh giới trách nhiệm.

### Phương án triển khai nhiều release

```mermaid
flowchart TD
    A["Khảo sát caller và hợp đồng cũ"] --> B["Bổ sung characterization test"]
    B --> C["Giới thiệu request object + API mới"]
    C --> D["Giữ adapter chữ ký cũ"]
    D --> E["Chuyển từng caller và kiểm thử"]
    E --> F{"Còn consumer dùng chữ ký cũ?"}
    F -- "Có" --> G["Tiếp tục hỗ trợ; theo dõi phụ thuộc"]
    G --> E
    F -- "Không" --> H["Kiểm tra cam kết tương thích public API"]
    H --> I{"Được phép bỏ?"}
    I -- "Chưa" --> J["Giữ adapter theo chính sách version"]
    I -- "Có" --> K["Xóa adapter; test và phát hành"]
```

Một API public không tự trở thành an toàn để xóa chỉ vì dashboard hoặc một lần tìm kiếm báo không có caller. Cần xem tính đầy đủ của dữ liệu quan sát, các phiên bản đã phát hành, client không kết nối thường xuyên và chính sách hỗ trợ.

## 11. Bài tập vận dụng

### Bài tập A — Hai chuỗi bị đảo

Lời gọi cũ `book(orderId, addressId, ...)` được chuyển sang object nhưng người sửa viết `{ orderId: address.id, deliveryAddressId: order.id, ... }`. Tại sao TypeScript có thể không phát hiện? Bạn sẽ bổ sung kiểm thử gì?

**Gợi ý:** Hai trường đều là `string`; compiler không biết ngữ nghĩa ID. Test payload gateway với dữ liệu phân biệt rõ hai giá trị, cân nhắc value object/branded type nếu rủi ro đủ lớn. Đọc luồng nghiệp vụ để chắc tên trường tương ứng đúng nghĩa.

### Bài tập B — Default bị đổi

Hàm cũ `send(message, urgent = true)` được thay bằng `send({ message, urgent = false })`. Caller chỉ gọi với message đột nhiên không còn gửi khẩn cấp. Hãy nêu cách giữ tương thích và trường hợp test tối thiểu.

**Gợi ý:** Giữ default `true` trong lõi xử lý, test trường hợp bỏ giá trị, truyền `undefined` và `false`. Kiểm tra `null` nếu thực tế API cho phép. Cần xác nhận việc đổi default là yêu cầu nghiệp vụ riêng trước khi thay.

### Bài tập C — Một consumer JavaScript chưa chuyển

Ứng dụng TypeScript đã dùng `bookWithRequest`, nhưng một job JavaScript phát hành trước vẫn gọi `book` theo bảy tham số. Có thể xóa `book` sau khi `tsc --noEmit` xanh không?

**Gợi ý:** Không. Type-check chỉ bao phủ code được biên dịch trong phạm vi xác định; phải kiểm kê job, kiểm thử runtime chữ ký cũ và xác định kế hoạch nâng cấp/versioning.

### Bài tập D — Đổi nhiều hành vi cùng lúc

Trong PR chuyển caller, người phát triển đồng thời chuyển `pickupDateIso` sang `Date`, thêm retry gateway ba lần và mặc định `notificationEmail = ""`. Reviewer cần nhận xét gì?

**Gợi ý:** Các thay đổi này có thể đổi hợp đồng, thời điểm đánh giá, số side effect và giá trị gửi gateway. Tách riêng thay đổi chữ ký khỏi thay đổi nghiệp vụ/kiểu dữ liệu; viết test tương ứng từng thay đổi.

### Bài tập E — Khi request object làm API phức tạp hơn

Một `OrderOptions` chứa 27 trường: dữ liệu giao hàng, lựa chọn gửi mail, thông số xuất PDF, kết nối database và quy tắc chiết khấu. Có nên tiếp tục đưa thêm mọi tham số vào đó?

**Gợi ý:** Hãy phân nhóm theo trách nhiệm và lý do thay đổi. Có thể cần chia use case, inject dependency, tạo những value object hoặc policy riêng; một “túi tham số” khổng lồ chỉ che Long Parameter List và có thể tạo Large Class hoặc Feature Envy ở nơi khác.

### Mẫu phiếu review migration chữ ký

```text
Hàm cũ:            ShipmentService.book(7 tham số vị trí)
Hàm mới:           ShipmentService.bookWithRequest(BookShipmentRequest)
Phạm vi:           Caller Checkout, Admin, package khác (nếu có)
Lý do:             Giảm nhầm vị trí ID và làm rõ đơn vị/ý nghĩa
Giữ tương thích:   Adapter book(...) gọi xử lý chung
Trường bắt buộc:   orderId, deliveryAddressId, carrierCode,
                   serviceLevel, pickupDateIso, insuredValueCents
Trường tùy chọn:   notificationEmail; không thêm default mới
Hành vi giữ:       Payload gateway, đúng một lần gọi, lỗi và Promise
Test:              Type-check, payload cũ/mới, optional, error,
                   integration/consumer theo phạm vi
Caller đã chuyển:  Ghi danh sách có bằng chứng test theo từng đợt
Điều kiện xóa cũ: Không còn consumer phụ thuộc và chính sách cho phép
Rủi ro còn lại:    JS caller, reflection, bản phát hành cũ, schema ngoài
```

## Ghi nhớ

**Long Parameter List** gợi ý rằng ý định của lời gọi chưa rõ hoặc một nhóm dữ liệu chưa được mô hình hóa. Khi chọn **Introduce Parameter Object**, hãy đặt trọng tâm vào **di chuyển caller từng bước, bảo toàn ngữ nghĩa và kiểm thử tương thích chữ ký**: xác định hợp đồng cũ, tạo API mới với adapter, giữ một lõi nghiệp vụ, chuyển từng call site, kiểm tra TypeScript và runtime, rồi chỉ gỡ đường cũ khi có bằng chứng và quyền thay đổi hợp đồng. Refactoring thành công giúp code dễ đọc và giảm rủi ro sửa đổi mà **không âm thầm thay đổi dữ liệu, lỗi, giá trị mặc định hay tác dụng phụ** của hệ thống.
