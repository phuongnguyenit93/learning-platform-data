# Xử lý nhóm tham số lặp lại mà vẫn giữ rõ ý nghĩa đầu vào

Khi nhiều hàm liên tục nhận cùng một nhóm tham số, đó có thể là dấu hiệu **Data Clumps**: một nhóm dữ liệu thường xuất hiện cùng nhau nhưng chưa được mô hình hóa thành một khái niệm có tên và quy tắc riêng. Ví dụ, nhiều hàm cùng nhận `street`, `city`, `postalCode` và `countryCode`; một nhóm khác cùng nhận `startDate`, `endDate` và `timezone`. Người đọc phải nhớ ý nghĩa của từng vị trí, caller dễ truyền nhầm giá trị và validation có thể bị lặp.

Giải pháp thường gặp là **Extract Parameter Object**: gom các tham số có quan hệ ngữ nghĩa vào một object có tên. Khi nhóm dữ liệu có identity, quy tắc hoặc invariant riêng, có thể dùng **Value Object**. Tuy nhiên, không nên gom mọi tham số có cùng kiểu dữ liệu. Hai chuỗi cùng là `string` không có nghĩa chúng thuộc một khái niệm; hai hàm cùng nhận `id` cũng không chứng minh chúng dùng chung một policy.

Trong chương **Tình huống và thực hành** của học phần Code Smell, bài này hướng dẫn cách nhận diện nhóm tham số lặp lại, xác minh quan hệ giữa dữ liệu, chọn mức mô hình hóa vừa đủ và chuyển đổi an toàn. Bài học kết nối Data Clumps với Duplicate Code, Long Method, Feature Envy và Shotgun Surgery: một nhóm dữ liệu được mô hình hóa đúng có thể gom validation và semantics vào một nơi, nhưng abstraction sai có thể tạo coupling mới.

Sau bài học, bạn có thể:

- Phát hiện Data Clumps qua chữ ký hàm, field, constructor và call sites.
- Phân biệt nhóm dữ liệu có ý nghĩa với các tham số chỉ tình cờ cùng xuất hiện.
- Chọn giữa parameter object, value object, domain entity hoặc giữ tham số riêng.
- Đặt tên, visibility, mutability và validation cho nhóm dữ liệu.
- Refactor theo từng bước mà không thay đổi thứ tự tham số hoặc behavior ngoài dự kiến.
- Viết tests cho invariant, boundary cases và backward compatibility.
- Nhận ra khi object mới chỉ là túi dữ liệu hoặc abstraction dùng chung quá rộng.

## 1. Data Clumps là gì?

**Data Clumps** là một nhóm giá trị thường xuyên xuất hiện cùng nhau trong nhiều nơi của hệ thống, nhưng vẫn được truyền hoặc lưu như những biến rời rạc. Các giá trị thường có quan hệ nghiệp vụ hoặc cùng tạo thành một đơn vị dữ liệu.

Ví dụ:

```ts
function calculateShipping(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): number {
  // ...
}

function validateDeliveryAddress(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string[] {
  // ...
}

function formatAddress(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string {
  // ...
}
```

Bốn tham số lặp lại ở ba hàm. Nếu cả bốn cùng mô tả một địa chỉ giao hàng, có thể chúng nên trở thành một khái niệm có tên như `DeliveryAddress`.

### 1.1. Vì sao nhóm tham số rời rạc gây khó khăn?

- **Call site khó đọc:** bốn chuỗi liên tiếp không cho biết thứ tự hoặc ý nghĩa nếu tên biến ở caller không rõ.
- **Truyền nhầm giá trị:** `city` và `postalCode` đều là string nên compiler không phát hiện khi đổi chỗ.
- **Validation bị lặp:** mỗi hàm tự kiểm tra field rỗng, format mã bưu chính hoặc country code.
- **Thay đổi lan rộng:** thêm một field như `region` có thể buộc sửa nhiều chữ ký và caller.
- **Semantics bị phân tán:** mỗi nơi có thể diễn giải địa chỉ, khoảng thời gian hoặc thông tin tiền tệ hơi khác nhau.
- **Khó kiểm thử theo khái niệm:** không có một điểm rõ ràng để test invariant của cả nhóm dữ liệu.

### 1.2. Data Clumps không chỉ xuất hiện trong parameter list

Nhóm dữ liệu có thể xuất hiện ở:

- Các tham số của nhiều function/method.
- Các field của nhiều class.
- Các biến local được truyền cùng nhau qua nhiều tầng.
- Các cột trong record/database row luôn được đọc và cập nhật như một đơn vị.
- Các phần tử trong event payload hoặc API request.

Tín hiệu đáng chú ý là nhóm field thường được **tạo, truyền, validate, lưu hoặc thay đổi cùng nhau**.

## 2. Nhận diện bằng bằng chứng, không chỉ bằng số lượng tham số

Một function có tám tham số không tự động có Data Clumps. Một nhóm ba tham số lặp lại trong nhiều use case có thể đáng chú ý hơn. Hãy khảo sát:

1. Những tham số nào xuất hiện cùng nhau ở nhiều chữ ký?
2. Chúng có cùng một khái niệm trong ngôn ngữ nghiệp vụ không?
3. Chúng có được tạo và validate cùng nhau không?
4. Chúng có thường được truyền như một đơn vị qua nhiều layer không?
5. Khi một field thay đổi, các field còn lại có liên quan không?
6. Chúng có invariant hoặc quy tắc chuyển đổi chung không?

### 2.1. Dấu hiệu mạnh

| Dấu hiệu | Ví dụ | Vì sao đáng khảo sát |
| --- | --- | --- |
| Cùng xuất hiện trong nhiều chữ ký | `startDate`, `endDate`, `timezone` ở 5 hàm | Có thể là một khoảng thời gian có ngữ nghĩa |
| Cùng được validate | `amount` và `currency` phải hợp lệ cùng nhau | Có thể là Money |
| Cùng được tạo từ một input | Các field địa chỉ lấy từ cùng một form | Có thể là Address |
| Cùng đi qua nhiều layer | Controller → service → repository luôn truyền 4 field | Có thể thiếu một object có tên |
| Cùng thay đổi trong PR | Thêm `countryCode` khiến 6 call sites sửa | Có thể có change coupling |
| Có invariant chung | `startAt` phải trước `endAt` | Có thể là DateRange |

### 2.2. Dấu hiệu yếu hoặc gây hiểu nhầm

- Nhiều tham số cùng kiểu nhưng không cùng ý nghĩa.
- Các field xuất hiện cùng nhau chỉ vì một hàm quá rộng.
- Hai nhóm dữ liệu cùng tên nhưng thuộc bounded context khác nhau.
- Một nhóm field chỉ xuất hiện ở một call site và không có invariant.
- Một object chỉ được tạo để giảm số lượng tham số nhưng không có semantics.

Số lần xuất hiện là một bằng chứng, không phải kết luận. Hãy kiểm tra code và caller để hiểu nhóm dữ liệu có thực sự cùng owner hay không.

## 3. Phân biệt parameter object, value object và entity

Ba cách mô hình hóa có mục tiêu khác nhau.

| Loại | Mục đích | Identity | Ví dụ |
| --- | --- | --- | --- |
| **Parameter Object** | Gom một nhóm tham số thường đi cùng nhau để làm chữ ký dễ đọc | Thường không cần identity riêng | `SearchCriteria` |
| **Value Object** | Biểu diễn một giá trị domain có semantics, equality theo giá trị và invariant | Không có identity riêng | `Money`, `DateRange`, `PostalAddress` |
| **Entity** | Biểu diễn đối tượng có identity và lifecycle riêng | Có identity ổn định | `Customer`, `Order` |

Một parameter object có thể tiến hóa thành value object nếu nhóm dữ liệu có quy tắc và hành vi riêng. Nhưng không cần biến mọi parameter object thành domain object đầy đủ.

### 3.1. Khi nào chỉ cần Parameter Object?

Ví dụ một truy vấn báo cáo nhận nhiều bộ lọc:

```ts
type ReportFilters = {
  fromDate?: string;
  toDate?: string;
  status?: "draft" | "posted" | "void";
  ownerId?: string;
  includeArchived?: boolean;
};

function searchReports(filters: ReportFilters): Report[] {
  // ...
  return [];
}
```

Nếu object chủ yếu giúp nhóm input và chưa có invariant phức tạp, parameter object là đủ. Không cần thêm factory, repository hoặc domain service chỉ để bao quanh một object đơn giản.

### 3.2. Khi nào Value Object phù hợp?

Nếu nhóm dữ liệu có quy tắc luôn phải đúng, hãy đặt invariant gần dữ liệu:

- `Money` không trộn amount và currency tùy tiện.
- `DateRange` bảo đảm ngày bắt đầu không sau ngày kết thúc.
- `EmailAddress` chuẩn hóa và kiểm tra format theo contract.
- `PostalAddress` có semantics country-specific.

Value object nên thường bất biến: tạo instance hợp lệ rồi không sửa từng field theo cách có thể phá invariant.

### 3.3. Khi nào cần Entity?

Nếu dữ liệu có identity, lịch sử, lifecycle hoặc cần theo dõi thay đổi qua thời gian, entity có thể phù hợp. Ví dụ `DeliveryAddress` được lưu như địa chỉ mặc định của customer và có ID riêng; đó là một entity trong context quản lý địa chỉ. Nhưng địa chỉ snapshot trên một đơn hàng có thể là value object bất biến để giữ đúng dữ liệu tại thời điểm đặt đơn.

## 4. Tình huống xuyên suốt: địa chỉ giao hàng

Giả sử một hệ thống bán hàng có các hàm nhận bốn field địa chỉ. Cùng một địa chỉ được dùng để kiểm tra khả năng giao hàng, tính phí và in nhãn.

### 4.1. Trước refactor

```ts
type DeliveryQuote = {
  feeMinor: number;
  estimatedDays: number;
};

function validateAddress(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string[] {
  const errors: string[] = [];
  if (!street.trim()) errors.push("STREET_REQUIRED");
  if (!city.trim()) errors.push("CITY_REQUIRED");
  if (!postalCode.trim()) errors.push("POSTAL_CODE_REQUIRED");
  if (!/^[A-Z]{2}$/.test(countryCode)) {
    errors.push("INVALID_COUNTRY_CODE");
  }
  return errors;
}

function quoteDelivery(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): DeliveryQuote {
  const errors = validateAddress(
    street, city, postalCode, countryCode
  );
  if (errors.length > 0) throw new Error(errors.join(","));

  return {
    feeMinor: countryCode === "VN" ? 30_000 : 80_000,
    estimatedDays: countryCode === "VN" ? 2 : 7,
  };
}

function printLabel(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string {
  return [street, city, postalCode, countryCode].join(", ");
}
```

Ở đây nhóm tham số xuất hiện lặp lại và cùng biểu diễn địa chỉ giao hàng. Nhưng trước khi refactor, cần kiểm tra một câu hỏi: quy tắc validation có giống nhau ở mọi country không? Ví dụ mã bưu chính có thể optional ở một số quốc gia hoặc có format khác nhau. Nếu có quy tắc riêng, object nên sở hữu country code và dùng policy phù hợp, thay vì đặt một regex toàn cầu.

### 4.2. Call site trước refactor

```ts
const quote = quoteDelivery(
  form.street,
  form.city,
  form.postalCode,
  form.countryCode
);
```

Người đọc phải nhớ thứ tự bốn string. Nếu truyền nhầm city và postal code, TypeScript vẫn compile.

## 5. Refactor bằng Extract Parameter Object

Bước đầu tạo một kiểu có tên, sau đó chuyển chữ ký hàm và caller. Khi chưa cần invariant phức tạp, có thể dùng type/interface:

```ts
type DeliveryAddressInput = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

function validateAddress(
  address: DeliveryAddressInput
): string[] {
  const errors: string[] = [];
  if (!address.street.trim()) errors.push("STREET_REQUIRED");
  if (!address.city.trim()) errors.push("CITY_REQUIRED");
  if (!address.postalCode.trim()) {
    errors.push("POSTAL_CODE_REQUIRED");
  }
  if (!/^[A-Z]{2}$/.test(address.countryCode)) {
    errors.push("INVALID_COUNTRY_CODE");
  }
  return errors;
}

function quoteDelivery(
  address: DeliveryAddressInput
): DeliveryQuote {
  const errors = validateAddress(address);
  if (errors.length > 0) throw new Error(errors.join(","));

  return {
    feeMinor: address.countryCode === "VN" ? 30_000 : 80_000,
    estimatedDays: address.countryCode === "VN" ? 2 : 7,
  };
}

function printLabel(address: DeliveryAddressInput): string {
  return [
    address.street,
    address.city,
    address.postalCode,
    address.countryCode,
  ].join(", ");
}
```

Call site trở nên rõ hơn:

```ts
const address: DeliveryAddressInput = {
  street: form.street,
  city: form.city,
  postalCode: form.postalCode,
  countryCode: form.countryCode,
};

const quote = quoteDelivery(address);
```

Compiler giúp bảo vệ field names và cấu trúc object. Tuy nhiên, một object literal vẫn có thể chứa dữ liệu không hợp lệ. TypeScript type không tự validate dữ liệu đến từ HTTP, JSON hoặc database.

## 6. Nâng Parameter Object thành Value Object khi có invariant

Nếu địa chỉ có quy tắc tạo hợp lệ và được dùng như một khái niệm domain, có thể đóng constructor và chỉ tạo qua factory:

```ts
type AddressInput = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

type AddressError =
  | "STREET_REQUIRED"
  | "CITY_REQUIRED"
  | "POSTAL_CODE_REQUIRED"
  | "INVALID_COUNTRY_CODE";

class DeliveryAddress {
  private constructor(
    readonly street: string,
    readonly city: string,
    readonly postalCode: string,
    readonly countryCode: string
  ) {}

  static create(input: AddressInput):
    | { ok: true; value: DeliveryAddress }
    | { ok: false; errors: AddressError[] } {
    const errors: AddressError[] = [];

    if (!input.street.trim()) errors.push("STREET_REQUIRED");
    if (!input.city.trim()) errors.push("CITY_REQUIRED");
    if (!input.postalCode.trim()) {
      errors.push("POSTAL_CODE_REQUIRED");
    }
    if (!/^[A-Z]{2}$/.test(input.countryCode)) {
      errors.push("INVALID_COUNTRY_CODE");
    }

    if (errors.length > 0) return { ok: false, errors };

    return {
      ok: true,
      value: new DeliveryAddress(
        input.street.trim(),
        input.city.trim(),
        input.postalCode.trim(),
        input.countryCode,
      ),
    };
  }
}
```

Ví dụ này thể hiện factory trả về kết quả có lỗi rõ ràng thay vì tạo object không hợp lệ. Trong hệ thống thực tế, validation địa chỉ phụ thuộc country và dịch vụ giao hàng; không nên coi regex hai ký tự là toàn bộ quy tắc địa chỉ quốc tế. Có thể dùng country-specific policy hoặc validation adapter.

### 6.1. Invariant nên thuộc đúng owner

Đặt quy tắc gần object khi:

- Mọi consumer phải tuân theo cùng invariant.
- Quy tắc không phụ thuộc một use case cụ thể.
- Object có thể đảm bảo trạng thái hợp lệ sau khi tạo.
- Việc thay đổi quy tắc cần một owner rõ.

Giữ validation ở application layer khi:

- Quy tắc chỉ áp dụng cho một workflow.
- Kết quả phụ thuộc quyền, feature flag hoặc dữ liệu bên ngoài.
- Cần trả lỗi theo giao thức/API cụ thể.
- Validation cần I/O hoặc gọi provider.

Không đưa HTTP status, database lookup hoặc gửi notification vào Value Object. Object giá trị nên tập trung vào semantics của dữ liệu.

### 6.2. Bất biến và mutability

Nếu object được dùng ở nhiều nơi, mutable fields có thể bị thay đổi sau validation:

```ts
type MutableAddress = {
  street: string;
  city: string;
};

const address: MutableAddress = {
  street: "1 Main Road",
  city: "Hanoi",
};

validateAddress(address);
address.city = "";
// Object đã được validate nhưng hiện không còn hợp lệ.
```

Dùng `readonly`, immutable value object hoặc tạo object mới khi cần thay đổi giúp giữ invariant. Nếu cần cập nhật một phần địa chỉ, có thể dùng method trả về instance mới sau khi validate.

## 7. Không gom các tham số chỉ vì cùng kiểu

Một lỗi refactor thường gặp là gom tất cả chuỗi hoặc số thành một object chung. Điều này giảm số tham số nhưng làm mất ý nghĩa domain.

Ví dụ hai hàm:

```ts
function loadCustomer(customerId: string): Customer {
  // ...
  throw new Error("example");
}

function loadOrder(orderId: string): Order {
  // ...
  throw new Error("example");
}
```

Không nên tạo một object `Identifier` duy nhất chỉ vì cả hai là string nếu customer ID và order ID có semantics, validation, format hoặc owner khác nhau.

### 7.1. Dùng branded types khi cần phân biệt primitive

TypeScript có thể phân biệt các primitive bằng brand:

```ts
type CustomerId = string & { readonly __brand: "CustomerId" };
type OrderId = string & { readonly __brand: "OrderId" };

function loadCustomer(id: CustomerId): Customer {
  // ...
  throw new Error("example");
}

function loadOrder(id: OrderId): Order {
  // ...
  throw new Error("example");
}
```

Brand giúp ngăn truyền nhầm hai ID cùng primitive ở compile time khi chúng được tạo qua factory/validation đúng. Nó không tự xác thực dữ liệu runtime và không nên được ép kiểu tùy tiện tại mọi call site.

### 7.2. Các nhóm có cùng field nhưng khác nghĩa

Ví dụ:

- `BillingAddress` và `ShippingAddress` có thể khác validation, privacy và thời điểm snapshot.
- `CreatedAt` và `ExpiresAt` đều là timestamp nhưng có semantics khác.
- `NetAmount` và `TaxableAmount` đều là tiền nhưng có ý nghĩa khác.
- `SourceAccount` và `DestinationAccount` cùng có account ID nhưng có quy tắc quyền khác nhau.

Nếu hai nhóm dữ liệu thuộc hai context khác nhau, hãy cân nhắc type riêng. Đừng ép dùng một abstraction toàn cục chỉ để giảm số dòng.

## 8. Nhóm tham số khác: Money và DateRange

### 8.1. Money: amount luôn đi cùng currency

Nếu nhiều hàm nhận `amount` và `currency` riêng, có thể mô hình hóa:

```ts
type CurrencyCode = "VND" | "USD" | "EUR";

class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode
  ) {}

  static of(
    minorUnits: bigint,
    currency: CurrencyCode
  ): Money {
    return new Money(minorUnits, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("CURRENCY_MISMATCH");
    }
    return Money.of(
      this.minorUnits + other.minorUnits,
      this.currency
    );
  }
}
```

Ở đây `Money` bảo vệ invariant cộng tiền cùng currency. Một hệ thống cần thêm scale, rounding, exchange rate và currency metadata theo contract. Ví dụ dùng `bigint` để minh họa số nguyên minor units; cách serialize bigint qua JSON cần được xử lý riêng.

### 8.2. DateRange: start và end có quan hệ

```ts
class DateRange {
  private constructor(
    readonly start: Date,
    readonly endExclusive: Date
  ) {}

  static create(start: Date, endExclusive: Date): DateRange {
    if (
      Number.isNaN(start.getTime()) ||
      Number.isNaN(endExclusive.getTime())
    ) {
      throw new Error("INVALID_DATE");
    }
    if (start.getTime() >= endExclusive.getTime()) {
      throw new Error("INVALID_DATE_RANGE");
    }
    return new DateRange(
      new Date(start.getTime()),
      new Date(endExclusive.getTime())
    );
  }

  contains(value: Date): boolean {
    const time = value.getTime();
    return time >= this.start.getTime() &&
      time < this.endExclusive.getTime();
  }
}
```

Dùng khoảng nửa mở `[start, end)` giúp các khoảng liền kề không chồng lấn ở boundary. Nhưng đây là lựa chọn semantics cần được thống nhất; nếu hệ thống dùng end-inclusive hoặc local date thay vì instant, phải mô hình hóa đúng yêu cầu.

### 8.3. Không gộp dữ liệu không có invariant

Một function nhận `page`, `pageSize` và `sortDirection` có thể dùng `PaginationOptions` nếu chúng cùng mô tả cách phân trang. Nhưng `customerId`, `pageSize` và `locale` không tự nhiên tạo thành một object chỉ vì thường được truyền cùng trong một endpoint. Hãy xem liệu chúng có một tên domain hoặc owner chung không.

## 9. Chọn tên và ranh giới của Parameter Object

Tên object nên phản ánh **khái niệm mà caller đang thao tác**, không chỉ mô tả rằng nó chứa tham số.

| Tên yếu | Tên có nghĩa hơn | Khi nào phù hợp |
| --- | --- | --- |
| `Params` | `DeliveryAddress` | Các field cùng mô tả địa chỉ giao hàng |
| `Data` | `DateRange` | Start/end có invariant khoảng thời gian |
| `Options` | `ReportFilters` | Các field là bộ lọc truy vấn |
| `CommonInfo` | `Money` | Amount/currency tạo thành giá trị tiền |
| `Request` | `CreateOrderCommand` | Input biểu diễn một ý định nghiệp vụ |

### 9.1. Không tạo object “God Parameters”

Một object chứa 25 field từ nhiều nhóm khác nhau chỉ để giảm số tham số sẽ chuyển vấn đề từ function sang object. Dấu hiệu:

- Nhiều field chỉ được dùng ở một số method không liên quan.
- Nhiều field optional và có tổ hợp trạng thái khó hiểu.
- Object có một nhóm field cho shipping, nhóm khác cho payment, nhóm khác cho report.
- Caller phải truyền object khổng lồ dù chỉ cần hai field.

Hãy chia theo concept và use case có ý nghĩa. Một command object có thể có nhiều field nếu chúng cùng tạo thành một ý định nghiệp vụ; nhưng nó không nên trở thành túi dữ liệu dùng cho mọi API.

### 9.2. Chọn optional hay required có chủ đích

Nếu field luôn cần cho một invariant, nên required. Nếu field optional vì workflow có thể không cần, dùng optional với semantics rõ. Tránh biến mọi field thành optional để dễ tái sử dụng, vì điều đó làm trạng thái hợp lệ khó xác định.

Ví dụ `DateRange` không nên cho phép `start` hoặc `end` undefined nếu khái niệm bắt buộc có cả hai. `ReportFilters` có thể cho phép `fromDate` thiếu vì truy vấn không nhất thiết giới hạn ngày bắt đầu.

## 10. Refactor an toàn theo từng bước

Khi nhóm tham số đã xuất hiện ở nhiều call sites, thay toàn bộ chữ ký cùng lúc có thể tạo một diff lớn. Một quy trình nhỏ và có thể kiểm tra:

1. **Tìm các chữ ký:** tìm những method có nhóm field lặp lại; ghi lại caller và nơi tạo dữ liệu.
2. **Xác minh semantics:** xác định các field có cùng khái niệm, invariant và owner không.
3. **Chọn tên và phạm vi:** quyết định parameter object chỉ dùng trong một module hay là public contract.
4. **Tạo type/object mới:** khai báo required/optional fields và mutability rõ ràng.
5. **Viết tests baseline:** ghi nhận output, lỗi, validation và side effects của các hàm hiện tại.
6. **Chuyển một function:** tạo overload/wrapper tạm nếu cần tương thích, rồi chuyển implementation sang object mới.
7. **Chuyển caller theo nhóm:** ưu tiên caller nội bộ trước, sau đó public API hoặc consumer ngoài.
8. **Gỡ tham số cũ:** chỉ xóa wrapper khi không còn consumer hoặc version cũ cần hỗ trợ.
9. **Thêm invariant/validation:** đưa quy tắc chung vào object nếu semantics đã được xác nhận.
10. **Rà soát tên và ownership:** đảm bảo object không trở thành túi dữ liệu dùng cho nhiều context.
11. **Chạy tests và static checks:** kiểm tra call sites, serialization, contract và boundary cases.
12. **Ghi nhận trade-off:** cập nhật API migration, compatibility và lý do giữ các nhóm tương tự nhưng khác nghĩa.

### 10.1. Tìm call sites trước khi đổi chữ ký

Tìm kiếm theo tên method và tham số giúp phát hiện callers chưa nhìn thấy trong file định nghĩa. Với dynamic dispatch, reflection, serialization hoặc plugin, tìm kiếm văn bản có thể chưa đủ; cần xem runtime registration và integration tests.

### 10.2. Chuyển một method trước

Không cần chuyển mọi method cùng lúc. Hãy chọn một method có boundary rõ và caller nội bộ, chuyển sang object mới, chạy tests, rồi mới mở rộng. Nếu nhóm dữ liệu không đúng như giả thuyết, có thể dừng sau một thay đổi nhỏ.

### 10.3. Giữ wrapper tạm thời khi cần tương thích

Nếu public API chưa thể đổi ngay, có thể giữ wrapper:

```ts
function quoteDeliveryWithAddress(
  address: DeliveryAddressInput
): DeliveryQuote {
  // Implementation mới.
  return {
    feeMinor: address.countryCode === "VN" ? 30_000 : 80_000,
    estimatedDays: address.countryCode === "VN" ? 2 : 7,
  };
}

/** @deprecated Use quoteDeliveryWithAddress. */
function quoteDeliveryLegacy(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): DeliveryQuote {
  return quoteDeliveryWithAddress({
    street,
    city,
    postalCode,
    countryCode,
  });
}
```

Wrapper giúp giữ API cũ trong một giai đoạn. Cần ghi thời hạn/điều kiện gỡ bỏ; nếu không, wrapper trở thành một nhánh compatibility tồn tại vô hạn. Với thư viện public, cân nhắc versioning và deprecation policy.

## 11. Validation, normalization và serialization

Parameter object thường là điểm thuận tiện để đặt validation, nhưng phải phân biệt ba công việc:

- **Validation:** dữ liệu có thỏa điều kiện không?
- **Normalization:** biểu diễn có được chuẩn hóa không, ví dụ trim hoặc uppercase?
- **Serialization:** chuyển object sang JSON, database row hoặc message contract ra sao?

Ba việc này có thể nằm ở các layer khác nhau. Không tự động đặt mọi logic vào constructor.

### 11.1. Kiểm tra dữ liệu ở boundary

Dữ liệu từ HTTP/JSON là dữ liệu runtime không đáng tin. Một TypeScript interface chỉ hỗ trợ compile time; nó không bảo đảm request thực tế có field đúng kiểu.

Ví dụ:

```ts
type AddressDto = {
  street?: unknown;
  city?: unknown;
  postalCode?: unknown;
  countryCode?: unknown;
};

function parseAddressDto(dto: AddressDto): AddressInput {
  if (
    typeof dto.street !== "string" ||
    typeof dto.city !== "string" ||
    typeof dto.postalCode !== "string" ||
    typeof dto.countryCode !== "string"
  ) {
    throw new Error("INVALID_ADDRESS_PAYLOAD");
  }

  return {
    street: dto.street,
    city: dto.city,
    postalCode: dto.postalCode,
    countryCode: dto.countryCode,
  };
}
```

Đây là parser tối giản để minh họa. Hệ thống thực tế có thể dùng schema validator để thu thập nhiều lỗi cùng lúc, nhưng cần giữ ranh giới giữa DTO bên ngoài và domain value object bên trong.

### 11.2. Không normalize âm thầm khi semantics chưa rõ

Trim khoảng trắng hoặc uppercase country code có vẻ vô hại, nhưng có thể thay đổi dữ liệu cần giữ nguyên. Ví dụ mã định danh hoặc địa chỉ có thể cần lưu raw input để audit. Hãy xác định:

- Raw input có cần giữ lại không?
- Normalized value có phải canonical form không?
- So sánh có phân biệt hoa/thường không?
- Locale có ảnh hưởng normalization không?
- API response trả raw hay normalized value?

### 11.3. DTO và domain object không nhất thiết giống nhau

Một API DTO có thể có field optional để phục vụ patch request. Domain object có thể yêu cầu invariant đầy đủ. Không nên dùng một type cho cả create, update, persistence và domain chỉ vì các field trùng nhau.

Ví dụ:

```ts
type UpdateAddressRequest = {
  street?: string;
  city?: string;
  postalCode?: string;
};

type CompleteAddress = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;
```

Patch request mô tả **những field muốn thay đổi**; CompleteAddress mô tả một địa chỉ hoàn chỉnh. Cùng một khái niệm nghiệp vụ nhưng khác semantics của dữ liệu đầu vào.

### 11.4. Serialization và versioning

Khi parameter object trở thành public API hoặc event payload:

- Field rename có thể phá consumer.
- Thêm required field có thể phá client cũ.
- Thay primitive thành nested object có thể thay đổi JSON shape.
- Value object có thể cần custom serializer/deserializer.
- Persistence mapping có thể cần migration hoặc dual-read.

Hãy coi shape bên ngoài là contract. Có thể giữ DTO cũ và map sang object nội bộ mới để refactor domain mà không đổi giao thức cùng lúc.

## 12. Kiểm thử cho nhóm dữ liệu và quá trình refactor

Test nên bảo vệ semantics của object, các method dùng object và contract ở boundary.

### 12.1. Test invariant của Value Object

```ts
import { describe, expect, it } from "vitest";

describe("DeliveryAddress", () => {
  it("tạo địa chỉ hợp lệ sau khi normalize", () => {
    const result = DeliveryAddress.create({
      street: "  1 Main Road ",
      city: " Hanoi ",
      postalCode: "100000",
      countryCode: "VN",
    });

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value.street).toBe("1 Main Road");
      expect(result.value.city).toBe("Hanoi");
    }
  });

  it("trả lỗi khi thiếu field bắt buộc", () => {
    const result = DeliveryAddress.create({
      street: " ",
      city: "",
      postalCode: "",
      countryCode: "Vietnam",
    });

    expect(result).toEqual({
      ok: false,
      errors: [
        "STREET_REQUIRED",
        "CITY_REQUIRED",
        "POSTAL_CODE_REQUIRED",
        "INVALID_COUNTRY_CODE",
      ],
    });
  });
});
```

Test này phù hợp với ví dụ validation đã chọn. Nếu policy thay đổi theo country, hãy thêm tests theo từng policy; không khẳng định một rule chung khi chưa có contract.

### 12.2. Characterization tests trước và sau

Với các method đang được refactor, giữ expected behavior:

```ts
it("quote delivery giữ kết quả cho địa chỉ Việt Nam", () => {
  const address: DeliveryAddressInput = {
    street: "1 Main Road",
    city: "Hanoi",
    postalCode: "100000",
    countryCode: "VN",
  };

  expect(quoteDelivery(address)).toEqual({
    feeMinor: 30_000,
    estimatedDays: 2,
  });
});
```

Nếu logic cũ có warning, lỗi hoặc side effect, ghi nhận chúng riêng. Đừng chỉ test happy path nếu refactor có thể thay đổi validation order hoặc output contract.

### 12.3. Test chống truyền nhầm dữ liệu

Branded types có thể giúp compiler ngăn truyền nhầm ID. Với parameter object, test có thể xác nhận mapping từ DTO/form không đảo field. Ví dụ một test parser cần assert `city` không bị map sang `postalCode`.

### 12.4. Contract tests cho API/event

Nếu object mới thay đổi shape của request hoặc event:

- Test serialized payload.
- Test consumer cũ với payload mới nếu phải tương thích.
- Test default của field mới.
- Test unknown fields hoặc version handling theo contract.
- Test round-trip nếu persistence serializer có ý nghĩa.

### 12.5. Không khóa implementation details

Không cần test object có bao nhiêu method, dùng class hay interface, hoặc được tạo qua factory nào nếu đó không phải contract. Test invariant và behavior quan sát được để việc refactor tiếp theo vẫn linh hoạt.

## 13. Đánh giá trade-off: abstraction có thật sự giúp ích?

Parameter Object giảm số lượng tham số rời rạc nhưng có thể tạo chi phí mới. Hãy cân nhắc:

| Lợi ích | Chi phí có thể phát sinh |
| --- | --- |
| Call site có tên field rõ | Phải tạo object ở caller |
| Gom validation/invariant | Constructor/factory phức tạp hơn |
| Giảm sửa chữ ký nhiều hàm | Public API/serialization có thể phải version |
| Tập trung semantics | Object có thể trở thành god object |
| Dễ test nhóm dữ liệu | Test có thể khóa nhầm normalization hoặc implementation |
| Thể hiện domain concept | Tạo abstraction quá sớm khi semantics chưa ổn định |

### 13.1. Khi nên giữ các tham số riêng?

- Nhóm chỉ xuất hiện một lần và không có invariant chung.
- Các giá trị cùng kiểu nhưng khác nghĩa hoặc khác owner.
- Hàm có ít tham số, tên call site rõ và không có change coupling.
- Object mới sẽ chỉ là wrapper một lần, không cải thiện semantics.

### 13.2. Khi nên Extract Parameter Object?

- Cùng một nhóm xuất hiện ở nhiều chữ ký.
- Caller luôn tạo/truyền nhóm như một đơn vị.
- Thêm/bớt field thường làm nhiều caller sửa cùng lúc.
- Một tên khái niệm giúp người đọc hiểu input tốt hơn.

### 13.3. Khi nên tạo Value Object?

- Nhóm dữ liệu có invariant hoặc phép toán domain.
- Equality theo giá trị có ý nghĩa.
- Cần đảm bảo object luôn ở trạng thái hợp lệ.
- Có nhiều consumer cần cùng semantics.

### 13.4. Khi không nên tạo một abstraction dùng chung?

- Hai bounded context có semantics khác nhau.
- Một object sẽ phải biết quá nhiều policy.
- Thay đổi một field ở context này gây ảnh hưởng context kia.
- Abstraction chung cần nhiều optional fields hoặc flag để phân biệt workflow.

Trong trường hợp đó, hai type riêng có thể trùng một vài field nhưng giữ ranh giới tốt hơn.

## 14. Những sai lầm thường gặp khi xử lý Data Clumps

### 14.1. Gom tham số chỉ để giảm số lượng

Tạo object không có nghĩa nghiệp vụ làm call site dễ hiểu hơn. Nếu object chỉ chứa hai biến không liên quan, nhóm tham số vẫn chưa được mô hình hóa đúng.

### 14.2. Tạo một object quá rộng cho mọi use case

Object có nhiều field optional và flag thường che giấu nhiều concept khác nhau. Tách theo workflow hoặc domain concept có thể rõ hơn một `CommonParams` khổng lồ.

### 14.3. Gộp hai bounded context chỉ vì field giống nhau

Shipping address và billing address có thể khác policy, privacy, lifecycle và snapshot timing. Chỉ dùng chung type khi semantics thực sự giống nhau.

### 14.4. Đưa mọi validation vào constructor

Validation phụ thuộc provider, quyền truy cập hoặc workflow không thuộc trách nhiệm của value object. Giữ invariant nội tại ở object; giữ I/O và application policy ở layer phù hợp.

### 14.5. Tin rằng TypeScript type đã xác thực JSON

Type/interface không kiểm tra dữ liệu runtime. Parse/validate ở boundary trước khi tạo domain object.

### 14.6. Biến parameter object thành mutable shared state

Nếu nhiều service cùng sửa object, invariant có thể bị phá và kết quả phụ thuộc thứ tự gọi. Ưu tiên immutable object hoặc copy khi thay đổi.

### 14.7. Đổi public API shape mà không có migration

Thay bốn tham số thành một object có thể phá client, event consumer và SDK. Giữ wrapper hoặc version contract theo chính sách compatibility.

### 14.8. Lạm dụng Value Object

Không cần tạo class cho mọi nhóm field. Nếu type đơn giản, không có invariant và không có hành vi riêng, interface có thể đủ.

### 14.9. Đặt tên chung chung

`Data`, `Params`, `Info` không giúp người đọc hiểu ý nghĩa. Tên nên chỉ ra concept và context như `DeliveryAddress`, `ReportFilters` hoặc `DateRange`.

### 14.10. Chuyển chữ ký mà không rà call sites

Dynamic dispatch, reflection, plugin và serialized payload có thể không được compiler tìm ra. Rà cả caller nội bộ lẫn contract bên ngoài.

### 14.11. Không test thứ tự hoặc mapping field

Object có tên field nhưng mapper vẫn có thể gán nhầm. Test DTO-to-domain mapping và boundary cases, đặc biệt khi các field có cùng primitive type.

### 14.12. Tạo abstraction chung quá sớm

Hai nhóm dữ liệu có thể giống hôm nay nhưng khác hướng tiến hóa. Xác minh owner và change history trước khi đặt chúng vào shared module.

## 15. Bài tập tình huống: chọn cách mô hình hóa nhóm tham số

### Tình huống A — nhóm địa chỉ lặp ở ba hàm

Ba hàm `validateAddress`, `quoteDelivery` và `printLabel` đều nhận street, city, postalCode, countryCode. Các field lấy từ cùng form và được truyền cùng nhau.

**Hỏi:** Có đủ bằng chứng để Extract Parameter Object không?

Gợi ý: có dấu hiệu mạnh về một concept. Xác minh semantics country-specific và ownership; tạo `DeliveryAddressInput` trước, rồi nâng thành Value Object nếu invariant dùng chung thực sự tồn tại.

### Tình huống B — hai ID cùng kiểu string

`loadCustomer(customerId)` và `loadOrder(orderId)` đều nhận string, nhưng ID có format và owner khác nhau.

**Hỏi:** Có nên gom thành `Identifier`?

Gợi ý: không chỉ vì cùng primitive. Có thể dùng branded types hoặc type riêng để compiler giúp ngăn truyền nhầm. Mỗi ID vẫn có validation và owner riêng.

### Tình huống C — khoảng thời gian có timezone

Năm hàm nhận `startDate`, `endDate`, `timezone`. Một số hàm xử lý lịch địa phương; số khác xử lý instant UTC.

**Hỏi:** Có nên tạo một `DateRange` dùng chung?

Gợi ý: cần xác định semantics. Local calendar range và instant interval không nhất thiết là cùng type. Có thể cần `LocalDateRange` và `InstantRange`, hoặc thêm timezone policy rõ ràng.

### Tình huống D — amount và currency

Các hàm thanh toán nhận amount number và currency string. Có nơi làm tròn theo currency, có nơi chỉ hiển thị.

**Hỏi:** Khi nào nên tạo Money?

Gợi ý: nếu chúng cùng biểu diễn một giá trị tiền và có invariant/operations như cộng, so sánh, rounding thì Money phù hợp. Cần xác định minor unit, scale và exchange rate semantics. Đừng chỉ bọc hai field mà không bảo vệ quy tắc.

### Tình huống E — bộ lọc báo cáo

Một API nhận fromDate, toDate, status, ownerId và includeArchived. Các field đều optional; từng bộ lọc độc lập.

**Hỏi:** Parameter Object hay Value Object?

Gợi ý: `ReportFilters` là parameter object phù hợp để gom query input. Nếu fromDate/toDate có invariant riêng, có thể dùng `DateRange` cho cặp đó; không cần biến toàn bộ filters thành Value Object.

### Tình huống F — shipping và billing address

Hai object có cùng street, city, postalCode, countryCode. Shipping cần kiểm tra vùng giao hàng; billing cần giữ dữ liệu hóa đơn tại thời điểm thanh toán.

**Hỏi:** Có nên dùng chung `Address`?

Gợi ý: có thể chia sẻ một số value type nhỏ nếu semantics giống, nhưng hai aggregate/context có lifecycle và policy khác nhau. Không để thay đổi shipping validation làm thay đổi billing snapshot.

### Tình huống G — một object chứa 25 field

Team tạo `RequestContext` gồm user, tenant, locale, pagination, address, payment, report filters và feature flags rồi truyền vào hầu hết service.

**Hỏi:** Object này có giải quyết Data Clumps không?

Gợi ý: có thể chỉ chuyển coupling từ function sang một god object. Tách theo concept và use case; truyền đúng dependency cần thiết thay vì mọi service nhận toàn bộ context.

### Tình huống H — patch request và domain object

API update address cho phép chỉ gửi city hoặc postalCode. Domain address yêu cầu đủ street, city, postalCode và countryCode.

**Hỏi:** Có dùng cùng một type không?

Gợi ý: không nên. DTO patch biểu diễn field thay đổi; domain object biểu diễn trạng thái hoàn chỉnh hợp lệ. Map patch vào state hiện tại, validate kết quả rồi tạo object mới.

### Tình huống I — thay chữ ký của public SDK

Một SDK public có hàm nhận bốn tham số. Team muốn chuyển sang object nhưng nhiều client đang dùng version cũ.

**Hỏi:** Làm sao migration an toàn?

Gợi ý: thêm API mới nhận object, giữ wrapper cũ và đánh dấu deprecated. Theo dõi adoption, công bố thời điểm gỡ bỏ theo versioning policy, test cả hai đường trong giai đoạn chuyển tiếp.

### Tình huống J — cùng field nhưng khác timing

Order lưu địa chỉ giao hàng tại thời điểm đặt. Customer profile lưu địa chỉ mặc định hiện tại. Cả hai có cùng bốn field.

**Hỏi:** Có nên cùng tham chiếu một mutable address object?

Gợi ý: thường không. Order cần snapshot bất biến để giữ lịch sử; profile là state có thể cập nhật. Có thể dùng chung value semantics khi tạo snapshot nhưng lifecycle và ownership khác nhau.

### Tình huống K — Data Clumps do Long Method

Một method nhận userId, tenantId, locale, startDate, endDate, status, page và pageSize. Nhìn kỹ thấy các tham số thuộc identity/context, date range và pagination.

**Hỏi:** Gom tất cả thành một `SearchParams` có hợp lý không?

Gợi ý: có thể chia thành các nhóm có nghĩa như `TenantContext`, `DateRange`, `PaginationOptions` và filter cụ thể. Chỉ nhóm nào được truyền cùng và có semantics rõ mới nên gom.

### Tình huống L — Duplicate Code giữa hai context

Hai module cùng có hàm normalize phone number. Một module phục vụ đăng nhập; module kia phục vụ hiển thị danh bạ và hỗ trợ extension nội bộ.

**Hỏi:** Có nên Extract Shared PhoneNumber?

Gợi ý: xác minh format, validation, normalization và security semantics. Nếu một context cần canonical E.164 còn context kia giữ raw extension, có thể cần type/adapter riêng. Chỉ chia sẻ phần semantics thật sự chung.

## 16. Checklist review: nhóm tham số đã được mô hình hóa đúng chưa?

### A. Bằng chứng Data Clumps

- Nhóm field có xuất hiện cùng nhau ở nhiều method/caller không?
- Chúng có được tạo, validate, truyền hoặc thay đổi như một đơn vị không?
- Có cùng tên khái niệm trong ngôn ngữ nghiệp vụ không?
- Có invariant hoặc quy tắc chuyển đổi chung không?
- Đã xem lịch sử PR và caller để xác minh change coupling chưa?

### B. Ranh giới và semantics

- Object đại diện đúng một concept và một owner không?
- Có phân biệt các context có field giống nhau nhưng semantics khác không?
- Parameter Object, Value Object hay Entity là mức phù hợp?
- Optional/required fields có thể hiện trạng thái hợp lệ rõ ràng không?
- Tên object có nói rõ ý nghĩa thay vì chỉ là Params/Data không?

### C. Validation và mutability

- Dữ liệu runtime được parse/validate ở boundary chưa?
- Invariant nội tại được giữ gần value object chưa?
- Validation cần I/O hoặc phụ thuộc use case có ở application layer phù hợp không?
- Object có bị sửa sau khi validate không?
- Normalization có làm mất raw data cần cho audit không?

### D. Migration và test

- Tất cả call sites, reflection, plugin và public consumers đã được rà chưa?
- Có baseline/characterization tests cho behavior cũ không?
- Tests bảo vệ mapping field, invariant và boundary cases không?
- API/event/database serialization có compatibility hoặc migration plan không?
- Wrapper deprecated có owner và điều kiện gỡ bỏ không?

### E. Đánh đổi

- Object mới có giảm duplication/change coupling thật không?
- Có tạo god object hoặc abstraction dùng chung quá rộng không?
- Các field có thực sự cần xuất hiện cùng nhau ở mọi consumer không?
- Có thể giữ một số tham số riêng mà vẫn rõ nghĩa hơn không?
- Refactor đã được chia thành bước nhỏ có thể review và rollback chưa?

**Điểm cần nhớ:** Data Clumps là tín hiệu cho thấy một nhóm dữ liệu có thể đang thiếu tên, invariant hoặc owner. Hãy xác minh các field có cùng semantics và tiến hóa cùng nhau trước khi gom. Parameter Object làm chữ ký rõ hơn; Value Object bảo vệ quy tắc của một giá trị; Entity quản lý identity và lifecycle. Chọn mức mô hình hóa vừa đủ, chuyển đổi theo từng bước và bảo vệ mapping/contract bằng test. Mục tiêu là giúp caller hiểu đúng dữ liệu và giảm thay đổi lan rộng, không phải giảm số tham số bằng mọi giá.
