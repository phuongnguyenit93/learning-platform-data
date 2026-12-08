# Phân biệt dữ liệu vắng mặt hợp lệ với lỗi bị che bằng giá trị mặc định

Một API tạo đơn hàng cho phép khách hàng gửi mã giảm giá. Nếu khách hàng **không gửi mã**, hệ thống có thể hiểu đó là không áp dụng ưu đãi và tiếp tục với mức giảm bằng không. Nhưng nếu khách hàng gửi một mã không tồn tại, mã đã hết hạn hoặc dịch vụ kiểm tra mã đang mất kết nối, hệ thống không nên âm thầm coi cả ba trường hợp là “không có mã”. Đó là những kết quả khác nhau và có thể cần cách xử lý khác nhau.

Một ví dụ khác nằm ở cấu hình retry. Nếu cấu hình không khai báo số lần thử lại, ứng dụng có thể dùng giá trị mặc định là 3. Nếu người vận hành chủ động đặt 0 để tắt retry, ứng dụng phải giữ đúng giá trị 0. Nếu cấu hình chứa chuỗi abc hoặc số âm, dùng mặc định sẽ che lỗi cấu hình và khiến hệ thống chạy khác điều người vận hành yêu cầu.

Đây là vấn đề về **dữ liệu vắng mặt, giá trị mặc định và luồng xử lý lỗi**. Dữ liệu không tồn tại có thể là một kết quả hợp lệ; lỗi là việc hệ thống không thể thực hiện một thao tác hoặc xác minh một điều kiện. Khi dùng toán tử mặc định, optional chaining hoặc catch quá rộng, code có thể biến lỗi thành một giá trị có vẻ hợp lệ. Kết quả là ứng dụng tiếp tục với dữ liệu sai, bỏ qua cảnh báo hoặc tạo quyết định nghiệp vụ không đúng.

Bài học này thuộc chương **API và luồng xử lý** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp. Trọng tâm bài này là **mô hình hóa rõ trạng thái vắng mặt, không hợp lệ và thất bại; chọn mặc định theo hợp đồng; và giữ cho luồng điều khiển không che mất lỗi**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt một giá trị không được cung cấp, giá trị null, chuỗi rỗng, số 0, false, dữ liệu không hợp lệ và lỗi khi đọc dữ liệu.
2. Chọn toán tử mặc định phù hợp, hiểu khác biệt giữa OR, nullish coalescing và kiểm tra property presence.
3. Xác định khi nào dữ liệu vắng mặt là kết quả nghiệp vụ bình thường và khi nào là vi phạm hợp đồng.
4. Biểu diễn kết quả bằng Option/Maybe, Result hoặc discriminated union để phân biệt not found với failure.
5. Tránh catch lỗi rồi trả null, mảng rỗng, số 0 hoặc giá trị mặc định mà không có chính sách rõ.
6. Thiết kế API request/response, PATCH semantics, cấu hình và repository contract với ngữ nghĩa absent/null/invalid rõ ràng.
7. Viết unit test, contract test và integration test cho dữ liệu thiếu, dữ liệu sai và dependency failure.
8. Đánh giá ảnh hưởng đến logging, metrics, retry, HTTP status và khả năng vận hành khi một lỗi bị biến thành dữ liệu hợp lệ giả.

## 2. Bốn trạng thái thường bị gộp nhầm

Khi một field hoặc một kết quả không có giá trị, hãy phân biệt ít nhất bốn tình huống:

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Absent** | Caller không cung cấp field hoặc không yêu cầu giá trị | Không gửi couponCode |
| **Present but empty/null** | Caller có gửi field nhưng giá trị rỗng hoặc null theo hợp đồng | couponCode là chuỗi rỗng; displayName là null |
| **Not found** | Đã thực hiện truy vấn thành công nhưng không có bản ghi phù hợp | Không tìm thấy đơn hàng theo ID |
| **Failure** | Không thể hoàn tất thao tác hoặc xác minh kết quả | Database timeout, JSON hỏng, quyền truy cập bị từ chối |

Không phải API nào cũng cần cả bốn trạng thái. Một field có thể quy định null và absent giống nhau. Nhưng **sự tương đương phải là quyết định của hợp đồng**, không phải giả định do code dùng toán tử tiện lợi.

### 2.1. Absent không phải luôn là lỗi

Một field optional có thể vắng mặt vì:

- Người dùng không chọn tùy chọn.
- Cấu hình có default đã được công bố.
- Một query không yêu cầu filter đó.
- Một kết quả có thể không tồn tại theo nghiệp vụ.
- Một PATCH request chỉ muốn cập nhật một phần field.

Trong những trường hợp này, vắng mặt có ý nghĩa rõ và code nên biểu diễn nó như một trạng thái bình thường.

### 2.2. Absent cũng có thể vi phạm hợp đồng

Nếu endpoint yêu cầu orderId, thiếu orderId là lỗi đầu vào. Nếu một service cần currency để tính tiền mà request không có currency, không thể tự đoán VND chỉ vì phần lớn đơn hàng trước đây dùng VND. Một field bắt buộc phải được kiểm tra tại ranh giới nhận dữ liệu.

### 2.3. Not found không đồng nghĩa lỗi hạ tầng

Repository có thể truy vấn thành công và không tìm thấy đơn hàng. Đó là một kết quả có thể ánh xạ thành 404 hoặc một kết quả nghiệp vụ khác. Nếu database mất kết nối, hệ thống không biết đơn hàng có tồn tại hay không; trả null sẽ đánh mất thông tin quan trọng.

## 3. Toán tử mặc định có thể che điều gì?

### 3.1. OR dùng mọi giá trị falsy

~~~ts
const retryLimit = config.retryLimit || 3;
~~~

Toán tử OR chọn vế phải khi vế trái là falsy. Những giá trị như 0, false, chuỗi rỗng, NaN, null và undefined đều có thể khiến default được dùng.

Nếu retryLimit bằng 0 có nghĩa là **tắt retry**, đoạn code trên biến ý định đó thành 3 lần retry. Đây không phải lỗi cú pháp; đó là lỗi ngữ nghĩa do dùng default sai điều kiện.

### 3.2. Nullish coalescing chỉ default khi null hoặc undefined

~~~ts
const retryLimit = config.retryLimit ?? 3;
~~~

Đoạn này giữ lại số 0, false và chuỗi rỗng. Nó phù hợp hơn nếu hợp đồng nói rằng chỉ **không có giá trị** hoặc **null** mới dùng default. Nhưng nếu null có nghĩa “người dùng yêu cầu xóa cấu hình” hoặc “giá trị không hợp lệ”, nullish coalescing vẫn có thể che sự khác biệt ấy.

### 3.3. Default không thay thế validation

~~~ts
const timeoutMs = config.timeoutMs ?? 3_000;
~~~

Nếu timeoutMs là chuỗi "fast", toán tử vẫn trả về chuỗi đó. Nếu kiểu runtime không đáng tin, cần parse và validate trước khi sử dụng. Một default hợp lệ không biến dữ liệu sai kiểu thành dữ liệu đúng.

### 3.4. So sánh các cách xử lý

| Biểu thức | Dùng default khi | Có thể che điều gì? |
| --- | --- | --- |
| value OR fallback | Bất kỳ falsy value | 0, false, chuỗi rỗng, NaN |
| value nullish-coalesce fallback | null hoặc undefined | Không phân biệt null với absent |
| value optional-chain | Đối tượng trước đó null/undefined | Có thể che object bắt buộc đang bị thiếu |
| value truthy check | Giá trị không truthy | Có thể coi 0 hoặc false là vắng mặt |
| explicit property check | Field có được cung cấp không | Giữ được khác biệt absent và present |
| schema/parser validation | Giá trị có đúng hợp đồng không | Không che lỗi nếu parser trả error rõ |

## 4. Tình huống cấu hình retry: mặc định có điều kiện

Giả sử ứng dụng có cấu hình:

- Không khai báo retryLimit: dùng mặc định 3.
- retryLimit = 0: không thử lại.
- retryLimit từ 1 đến 5: số lần thử lại được phép.
- null, chuỗi, số âm hoặc số lớn hơn 5: cấu hình không hợp lệ.

### 4.1. Phiên bản lỗi: falsy bị coi là absent

~~~ts
type RawRetryConfig = {
  retryLimit?: number | null;
};

function retryCountBefore(config: RawRetryConfig): number {
  return config.retryLimit || 3;
}

console.log(retryCountBefore({}));                 // 3
console.log(retryCountBefore({ retryLimit: 0 }));  // 3: sai ý định
console.log(retryCountBefore({ retryLimit: 2 }));  // 2
~~~

Với retryLimit bằng 0, code đã ghi đè ý định rõ ràng của người vận hành. Nếu hệ thống đang gửi request thanh toán, việc retry thêm có thể tạo side effect hoặc tăng tải ngoài mong muốn.

### 4.2. Dùng nullish coalescing vẫn chưa đủ

~~~ts
function retryCountStillAmbiguous(config: RawRetryConfig): number {
  return config.retryLimit ?? 3;
}

console.log(retryCountStillAmbiguous({}));                  // 3
console.log(retryCountStillAmbiguous({ retryLimit: 0 }));   // 0
console.log(retryCountStillAmbiguous({ retryLimit: null }));// 3
~~~

Đoạn này giữ số 0 nhưng gộp **null** với **absent**. Nếu hợp đồng cho phép null nghĩa là “xóa override và dùng default”, điều đó đúng. Nếu null là lỗi cấu hình, nó vẫn che lỗi. Phải định nghĩa semantics trước khi chọn toán tử.

## 5. Parse cấu hình từ unknown và trả lỗi tường minh

Khai báo TypeScript không xác thực file JSON, biến môi trường hay secret store. Hãy coi dữ liệu ngoài là **unknown** rồi chuyển thành cấu hình đã kiểm tra.

### 5.1. Mô hình Result

~~~ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type RetryConfigError =
  | "INVALID_CONFIG_OBJECT"
  | "INVALID_RETRY_LIMIT";

type RetryConfig = Readonly<{
  retryLimit: number;
}>;

const DEFAULT_RETRY_LIMIT = 3;

function parseRetryConfig(raw: unknown): Result<RetryConfig, RetryConfigError> {
  if (
    typeof raw !== "object" ||
    raw === null ||
    Array.isArray(raw)
  ) {
    return { ok: false, error: "INVALID_CONFIG_OBJECT" };
  }

  const config = raw as Record<string, unknown>;
  const hasRetryLimit = Object.prototype.hasOwnProperty.call(
    config,
    "retryLimit"
  );

  if (!hasRetryLimit) {
    return {
      ok: true,
      value: { retryLimit: DEFAULT_RETRY_LIMIT }
    };
  }

  const value = config.retryLimit;
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < 0 ||
    value > 5
  ) {
    return { ok: false, error: "INVALID_RETRY_LIMIT" };
  }

  return { ok: true, value: { retryLimit: value } };
}
~~~

Parser chỉ dùng default khi property thật sự không được cung cấp. Nếu field có mặt với null, string, số âm hoặc số ngoài miền, parser trả lỗi. Giá trị 0 được giữ nguyên.

### 5.2. Vì sao dùng hasOwnProperty?

Kiểm tra property presence khác với đọc giá trị:

- Property không tồn tại: cấu hình không chỉ định retryLimit.
- Property tồn tại với undefined: có thể là kết quả của code gọi nội bộ, nhưng JSON không biểu diễn undefined.
- Property tồn tại với null: caller đã cung cấp null.
- Property tồn tại với 0: caller chỉ định tắt retry.

Với JSON thông thường, absent và undefined thường không phân biệt ở wire format; nhưng trong object JavaScript, chúng có thể khác. Parser phải quyết định rõ điều gì được chấp nhận.

### 5.3. Dùng parser ở composition root

~~~ts
const parsed = parseRetryConfig(JSON.parse('{"retryLimit":0}'));

if (!parsed.ok) {
  throw new Error("APPLICATION_CONFIGURATION_INVALID: " + parsed.error);
}

const retryLimit = parsed.value.retryLimit;
~~~

Trong ứng dụng thực, JSON.parse cũng có thể ném SyntaxError. Cần bắt lỗi cú pháp tại biên nạp cấu hình và báo đúng file/setting bị lỗi, không đổi cấu hình hỏng thành object rỗng. Đoạn code minh họa phần validation sau khi JSON đã parse thành công.

## 6. Dữ liệu không có và lỗi truy vấn: Result<Option<T>, E>

Một repository tìm Order theo ID có ít nhất ba kết quả:

1. **Found:** truy vấn thành công và có Order.
2. **Not found:** truy vấn thành công nhưng không có Order.
3. **Failed:** truy vấn không thể hoàn tất, ví dụ timeout hoặc database unavailable.

Nếu repository chỉ trả Order hoặc null rồi catch mọi lỗi thành null, consumer không thể phân biệt not found với failed.

### 6.1. Hợp đồng rõ ràng

~~~ts
type Order = Readonly<{
  id: string;
  totalCents: number;
}>;

type RepositoryError =
  | "DATABASE_UNAVAILABLE"
  | "QUERY_FAILED";

interface OrderRepository {
  findById(id: string): Promise<Result<Order | null, RepositoryError>>;
}
~~~

Ở đây:

- Result error biểu diễn việc truy vấn thất bại.
- Result success với null biểu diễn truy vấn thành công nhưng không tìm thấy.
- Result success với Order biểu diễn tìm thấy.

Đây là dạng **Result<Option<Order>, RepositoryError>**. Trong TypeScript, null là cách biểu diễn Option đơn giản; hệ thống lớn có thể dùng discriminated union để làm trạng thái rõ hơn.

### 6.2. Không catch rồi trả null

~~~ts
async function findOrderBad(
  repository: OrderRepository,
  id: string
): Promise<Order | null> {
  try {
    const result = await repository.findById(id);
    if (!result.ok) return null;
    return result.value;
  } catch {
    return null;
  }
}
~~~

Đoạn code trên gộp database unavailable, query failed và not found thành một kết quả null. Controller có thể trả 404 dù database thực tế đang ngừng hoạt động. Monitoring cũng mất tín hiệu lỗi.

### 6.3. Luồng xử lý giữ nguyên khác biệt

~~~ts
async function getOrder(
  repository: OrderRepository,
  id: string
): Promise<Order> {
  const result = await repository.findById(id);

  if (!result.ok) {
    throw new Error("ORDER_LOOKUP_FAILED: " + result.error);
  }

  if (result.value === null) {
    throw new Error("ORDER_NOT_FOUND");
  }

  return result.value;
}
~~~

Trong hệ thống dùng Result xuyên suốt, hàm có thể trả Result thay vì throw. Điều quan trọng là không gộp failure với not found. Lớp HTTP sẽ ánh xạ hai trường hợp theo hợp đồng API.

## 7. Biểu diễn ba trạng thái bằng discriminated union

Khi null không đủ diễn đạt, dùng kiểu kết quả có tên:

~~~ts
type LookupResult<T> =
  | Readonly<{ kind: "found"; value: T }>
  | Readonly<{ kind: "not_found" }>
  | Readonly<{ kind: "failed"; reason: "unavailable" | "query_error" }>;

async function lookupOrder(
  repository: OrderRepository,
  id: string
): Promise<LookupResult<Order>> {
  const result = await repository.findById(id);
  if (!result.ok) {
    return {
      kind: "failed",
      reason: result.error === "DATABASE_UNAVAILABLE"
        ? "unavailable"
        : "query_error"
    };
  }
  if (result.value === null) return { kind: "not_found" };
  return { kind: "found", value: result.value };
}
~~~

Consumer buộc phải xét từng nhánh:

~~~ts
function describeLookup(result: LookupResult<Order>): string {
  switch (result.kind) {
    case "found":
      return "Tìm thấy đơn " + result.value.id;
    case "not_found":
      return "Không có đơn phù hợp";
    case "failed":
      return "Không thể tra cứu: " + result.reason;
    default:
      return assertNever(result);
  }
}

function assertNever(value: never): never {
  throw new Error("UNHANDLED_LOOKUP_RESULT");
}
~~~

Exhaustive switch giúp compiler nhắc khi một trạng thái mới được thêm. Nó cũng làm luồng điều khiển dễ đọc: không có giá trị chỉ là một nhánh; lỗi được xử lý riêng.

## 8. Mã giảm giá: không gửi mã khác với mã không hợp lệ

Trong ví dụ đơn hàng:

- Không gửi couponCode: khách không yêu cầu giảm giá; discount bằng 0 là hợp lệ.
- Gửi chuỗi rỗng: có thể là lỗi đầu vào nếu field đã được gửi.
- Gửi mã không tồn tại: trả lỗi nghiệp vụ rõ.
- Gửi mã hết hạn: trả lỗi theo chính sách.
- Dịch vụ kiểm tra coupon không hoạt động: đây là lỗi phụ thuộc, không phải discount bằng 0.

### 8.1. Hợp đồng kết quả tra cứu

~~~ts
type Coupon = Readonly<{
  code: string;
  discountCents: number;
  active: boolean;
}>;

type CouponError =
  | "COUPON_SERVICE_UNAVAILABLE"
  | "COUPON_QUERY_FAILED";

interface CouponRepository {
  findByCode(code: string): Promise<Result<Coupon | null, CouponError>>;
}

type DiscountResult =
  | Readonly<{ kind: "no_coupon"; discountCents: 0 }>
  | Readonly<{ kind: "applied"; discountCents: number }>
  | Readonly<{ kind: "rejected"; reason: "empty_code" | "unknown" | "expired" }>
  | Readonly<{ kind: "failed"; reason: CouponError }>;
~~~

### 8.2. Tính giảm giá không nuốt lỗi

~~~ts
async function resolveDiscount(
  code: string | undefined,
  coupons: CouponRepository
): Promise<DiscountResult> {
  if (code === undefined) {
    return { kind: "no_coupon", discountCents: 0 };
  }

  const normalized = code.trim();
  if (normalized.length === 0) {
    return { kind: "rejected", reason: "empty_code" };
  }

  const lookup = await coupons.findByCode(normalized);
  if (!lookup.ok) {
    return { kind: "failed", reason: lookup.error };
  }
  if (lookup.value === null) {
    return { kind: "rejected", reason: "unknown" };
  }
  if (!lookup.value.active) {
    return { kind: "rejected", reason: "expired" };
  }

  return {
    kind: "applied",
    discountCents: lookup.value.discountCents
  };
}
~~~

Nếu sản phẩm muốn coi chuỗi rỗng giống absent, điều đó có thể được quy định rõ trong API parser. Ví dụ này cố ý phân biệt vì field đã được gửi nhưng không có mã hợp lệ. Không có một quy tắc đúng cho mọi sản phẩm; **đúng là tuân theo contract và giữ được thông tin cần thiết**.

### 8.3. Caller phải xử lý failed riêng

~~~ts
function discountAmount(result: DiscountResult): number {
  switch (result.kind) {
    case "no_coupon":
      return 0;
    case "applied":
      return result.discountCents;
    case "rejected":
      throw new Error("COUPON_REJECTED: " + result.reason);
    case "failed":
      throw new Error("COUPON_LOOKUP_FAILED: " + result.reason);
    default:
      return assertNever(result);
  }
}
~~~

Không nên đổi nhánh failed thành 0 chỉ để checkout vẫn tiếp tục. Nếu nghiệp vụ có chế độ cho phép đặt hàng không áp dụng coupon khi dịch vụ ưu đãi lỗi, đó là một **degradation policy** cần được công bố, đo lường và test riêng.

## 9. PATCH API: absent, null và value có thể mang ba nghĩa

Một endpoint cập nhật hồ sơ có field displayName. Hợp đồng có thể quy định:

- Field absent: giữ nguyên tên hiện tại.
- Field null: xóa tên hiển thị.
- Field là string không rỗng: cập nhật tên.
- Field là chuỗi rỗng hoặc sai kiểu: từ chối.

### 9.1. Dùng một object partial nhưng kiểm tra property presence

~~~ts
type Profile = {
  displayName: string | null;
};

type PatchProfileInput = {
  displayName?: string | null;
};

function applyProfilePatch(
  current: Profile,
  patch: PatchProfileInput
): Profile {
  if (!Object.prototype.hasOwnProperty.call(patch, "displayName")) {
    return current;
  }

  if (patch.displayName === null) {
    return { ...current, displayName: null };
  }

  if (
    typeof patch.displayName !== "string" ||
    patch.displayName.trim().length === 0
  ) {
    throw new Error("INVALID_DISPLAY_NAME");
  }

  return { ...current, displayName: patch.displayName.trim() };
}
~~~

Nếu chỉ viết displayName = patch.displayName ?? current.displayName, yêu cầu xóa tên bằng null sẽ bị hiểu thành giữ nguyên. Đây là lỗi semantics thường gặp trong PATCH.

### 9.2. JSON không có undefined

Trong JSON, field bị bỏ qua thường không xuất hiện; JSON không có literal undefined. Nhưng code JavaScript có thể tạo object với property tồn tại và value undefined. Parser API nên quyết định có chấp nhận trường hợp đó hay không, thay vì vô tình coi nó là absent.

### 9.3. PATCH không phải lúc nào cũng có nghĩa null là xóa

Một số API quy định null và absent tương đương, một số dùng null để xóa, một số không cho null. Hãy mô tả trong OpenAPI/JSON Schema và contract test. Không suy nghĩa PATCH chỉ từ tên method hoặc từ kiểu optional của TypeScript.

## 10. Giá trị mặc định trong API: khi nào hợp lệ?

Default có thể là một phần của contract, không phải cách che lỗi. Ví dụ endpoint tìm kiếm có pageSize optional:

- Absent: dùng 20.
- 0: không hợp lệ vì pageSize phải từ 1 đến 100.
- 101: không hợp lệ.
- "many": sai kiểu.
- null: theo contract, có thể từ chối.

### 10.1. Parser query parameter

~~~ts
type PageSizeError = "INVALID_PAGE_SIZE";

function parsePageSize(raw: string | null): Result<number, PageSizeError> {
  if (raw === null) {
    return { ok: true, value: 20 };
  }

  if (!/^\d+$/.test(raw)) {
    return { ok: false, error: "INVALID_PAGE_SIZE" };
  }

  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 1 || value > 100) {
    return { ok: false, error: "INVALID_PAGE_SIZE" };
  }

  return { ok: true, value };
}
~~~

Trong ví dụ này null biểu diễn query parameter không được cung cấp. Nếu framework phân biệt parameter absent và parameter có chuỗi rỗng, cần giữ khác biệt trước khi gọi parser. Một giá trị default hợp lệ nên được ghi trong API docs và có test.

### 10.2. Default nên có nguồn gốc rõ

Một giá trị mặc định nên có:

- Ý nghĩa nghiệp vụ hoặc kỹ thuật rõ.
- Phạm vi áp dụng.
- Lý do chọn giá trị.
- Version hoặc cách thay đổi nếu có.
- Khả năng quan sát khi default được dùng nếu việc đó quan trọng.

Ví dụ pageSize mặc định 20 có thể hợp lý vì giới hạn tải. Nhưng default currency, tenant, permission hoặc trạng thái thanh toán thường có thể tạo quyết định sai nếu tự suy đoán.

## 11. Optional chaining: tiện lợi nhưng có thể che thiếu dependency

### 11.1. Trường hợp hợp lệ

~~~ts
const middleName = customer.profile?.middleName ?? null;
~~~

Nếu profile là thông tin tùy chọn theo domain, optional chaining có thể biểu diễn việc không có middle name. Đọc giá trị null là bình thường.

### 11.2. Trường hợp đáng nghi

~~~ts
const taxRate = configuration?.tax?.rate ?? 0;
~~~

Nếu tax configuration là bắt buộc để tính hóa đơn, cấu hình thiếu không nên tự động thành thuế 0. Đoạn code có thể che lỗi nạp cấu hình hoặc dependency injection. Người dùng nhận hóa đơn sai nhưng hệ thống không báo lỗi.

### 11.3. Kiểm tra dependency bắt buộc tại boundary

~~~ts
type TaxConfiguration = Readonly<{
  rateBasisPoints: number;
}>;

function requireTaxConfiguration(
  config: TaxConfiguration | null | undefined
): TaxConfiguration {
  if (!config) {
    throw new Error("TAX_CONFIGURATION_MISSING");
  }
  if (
    !Number.isInteger(config.rateBasisPoints) ||
    config.rateBasisPoints < 0
  ) {
    throw new Error("TAX_CONFIGURATION_INVALID");
  }
  return config;
}
~~~

Nếu thuế thực sự có thể bằng 0, kiểm tra truthy trên rateBasisPoints là sai. Cần kiểm tra kiểu và miền giá trị, không kiểm tra giá trị có truthy hay không.

## 12. Catch và fallback: xử lý lỗi theo loại, không theo tiện lợi

### 12.1. Catch mọi lỗi rồi trả mảng rỗng

~~~ts
async function loadProductsBad(): Promise<Product[]> {
  try {
    return await productRepository.list();
  } catch {
    return [];
  }
}
~~~

Nếu database timeout, người dùng thấy “không có sản phẩm”. Dashboard có thể báo doanh số bằng không, hoặc quy trình đặt hàng hiểu kho trống. Mảng rỗng là một kết quả hợp lệ; dùng nó để che lỗi làm dữ liệu vận hành sai.

### 12.2. Phân biệt kết quả rỗng với dependency failure

~~~ts
type Product = Readonly<{ id: string; name: string }>;
type ProductListError = "DATABASE_UNAVAILABLE" | "QUERY_FAILED";

interface ProductRepository {
  list(): Promise<Result<Product[], ProductListError>>;
}

async function loadProducts(
  repository: ProductRepository
): Promise<Result<Product[], ProductListError>> {
  return repository.list();
}
~~~

Danh sách rỗng với ok=true là truy vấn thành công nhưng không có sản phẩm. Result error cho biết không thể truy vấn. Controller có thể trả 200 với [] trong trường hợp đầu và 503/500 theo chính sách trong trường hợp sau.

### 12.3. Chỉ fallback khi đã định nghĩa điều kiện

Một dịch vụ gợi ý sản phẩm có thể dùng cache nếu recommendation service tạm thời lỗi. Đây là fallback có thể hợp lý nếu:

- Cache được phép cũ tối đa một khoảng thời gian.
- Dữ liệu fallback không quyết định giá, quyền hoặc trạng thái giao dịch.
- Có metrics cho số lần fallback và tuổi dữ liệu.
- Lỗi vẫn được ghi nhận để vận hành điều tra.
- Nếu cache cũng lỗi, luồng có kết quả lỗi rõ.

Fallback tốt là **một chính sách resilience có giới hạn**, không phải catch mọi lỗi rồi trả một giá trị giả như không có gì xảy ra.

## 13. HTTP status và lỗi nghiệp vụ

Một API nên ánh xạ các trạng thái theo contract:

| Tình huống | Ví dụ phản hồi có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Field bắt buộc absent | 400 Bad Request hoặc 422 | Chọn theo chuẩn API |
| Field sai kiểu/miền | 400 hoặc 422 | Trả mã lỗi ổn định, không lộ nội bộ |
| Resource không tồn tại | 404 | Chỉ khi truy vấn thành công và không tìm thấy |
| Conflict với trạng thái hiện tại | 409 | Ví dụ version cũ hoặc chuyển trạng thái không hợp lệ |
| Dependency unavailable | 503 | Có thể retry theo Retry-After nếu phù hợp |
| Lỗi không dự kiến | 500 | Log correlation ID, không trả stack trace |
| Optional field absent | Thường tiếp tục theo contract | Dùng default chỉ khi đã công bố |

HTTP status phụ thuộc thiết kế API và chính sách bảo mật. Ví dụ một hệ thống có thể trả 404 để không tiết lộ resource tồn tại khi người dùng không có quyền. Nhưng **bên trong hệ thống vẫn nên phân biệt authorization failure với database failure**, dù response ngoài có thể cố ý đồng nhất một số trường hợp.

### 13.1. Đừng biến mọi lỗi thành 200 với payload rỗng

Response kiểu { data: null, error: null } hoặc { items: [], success: true } cho mọi tình huống làm client không biết request có thành công hay không. Nếu API dùng envelope, hãy định nghĩa rõ các trường trạng thái, mã lỗi, retryability và data.

### 13.2. Error code ổn định hơn message tự do

Consumer nên dựa vào mã lỗi có hợp đồng như ORDER_NOT_FOUND hoặc INVALID_PAGE_SIZE, không parse chuỗi mô tả. Message có thể thay đổi ngôn ngữ hoặc chi tiết mà không làm vỡ logic client.

## 14. Retry và fallback không giống nhau

Khi một dependency thất bại, hệ thống có thể retry, fallback hoặc trả lỗi. Ba lựa chọn có ý nghĩa khác nhau:

- **Retry:** thử lại cùng thao tác theo chính sách giới hạn.
- **Fallback:** dùng một nguồn/kết quả thay thế đã được chấp thuận.
- **Fail:** báo thao tác không thể hoàn tất.

### 14.1. Retry chỉ phù hợp với lỗi có thể thử lại

Timeout hoặc lỗi tạm thời có thể retry. Input invalid, permission denied hoặc resource not found thường không nên retry tự động. Retry một lệnh ghi cần idempotency hoặc request key để tránh thực hiện side effect nhiều lần.

### 14.2. Default retry limit không được che config sai

Nếu retryLimit vắng mặt, default 3 có thể hợp lý. Nếu người vận hành đặt 0, phải tắt retry. Nếu đặt -1 hoặc "unlimited", parser phải từ chối trừ khi contract hỗ trợ rõ. Không nên đổi giá trị sai thành 3 rồi để hệ thống chạy ngoài ý muốn.

### 14.3. Fallback phải có provenance

Nếu một response dùng dữ liệu cache thay vì nguồn chính, có thể cần metadata như:

~~~ts
type DataSource<T> =
  | Readonly<{ kind: "primary"; value: T }>
  | Readonly<{ kind: "cache"; value: T; ageSeconds: number }>;
~~~

Consumer hoặc telemetry có thể biết dữ liệu đến từ đâu và cũ bao lâu. Không phải response công khai nào cũng cần expose metadata này, nhưng hệ thống vận hành nên có cách quan sát.

## 15. Test phân biệt absent, invalid và failed

### 15.1. Test parser retry

~~~ts
import assert from "node:assert/strict";

assert.deepEqual(parseRetryConfig({}), {
  ok: true,
  value: { retryLimit: 3 }
});
assert.deepEqual(parseRetryConfig({ retryLimit: 0 }), {
  ok: true,
  value: { retryLimit: 0 }
});
assert.deepEqual(parseRetryConfig({ retryLimit: 2 }), {
  ok: true,
  value: { retryLimit: 2 }
});
assert.deepEqual(parseRetryConfig({ retryLimit: null }), {
  ok: false,
  error: "INVALID_RETRY_LIMIT"
});
assert.deepEqual(parseRetryConfig({ retryLimit: "3" }), {
  ok: false,
  error: "INVALID_RETRY_LIMIT"
});
assert.deepEqual(parseRetryConfig({ retryLimit: -1 }), {
  ok: false,
  error: "INVALID_RETRY_LIMIT"
});
~~~

Test chứng minh default chỉ áp dụng khi field absent; 0 vẫn là giá trị được cung cấp và null/sai kiểu bị từ chối.

### 15.2. Test repository not found và unavailable

~~~ts
const missingOrderRepository: OrderRepository = {
  async findById() {
    return { ok: true, value: null };
  }
};

const unavailableOrderRepository: OrderRepository = {
  async findById() {
    return { ok: false, error: "DATABASE_UNAVAILABLE" };
  }
};

const notFound = await lookupOrder(missingOrderRepository, "ORD-X");
const failed = await lookupOrder(unavailableOrderRepository, "ORD-X");

assert.deepEqual(notFound, { kind: "not_found" });
assert.deepEqual(failed, {
  kind: "failed",
  reason: "unavailable"
});
~~~

Hai trường hợp có cùng kết quả “không có Order để trả về” ở bề mặt, nhưng khác nguyên nhân. Test cần giữ sự khác biệt để controller, metrics và retry policy xử lý đúng.

### 15.3. Test PATCH semantics

~~~ts
const profile: Profile = { displayName: "Minh" };

assert.deepEqual(applyProfilePatch(profile, {}), {
  displayName: "Minh"
});
assert.deepEqual(applyProfilePatch(profile, { displayName: null }), {
  displayName: null
});
assert.deepEqual(
  applyProfilePatch(profile, { displayName: "  Lan  " }),
  { displayName: "Lan" }
);
assert.throws(
  () => applyProfilePatch(profile, { displayName: "" }),
  /INVALID_DISPLAY_NAME/
);
~~~

Test này làm rõ absent nghĩa là giữ nguyên, null nghĩa là xóa, string hợp lệ nghĩa là cập nhật và string rỗng bị từ chối.

### 15.4. Test fallback có giới hạn

Nếu recommendation service được phép fallback cache, test nên bao gồm:

- Primary success: cache không được dùng.
- Primary unavailable và cache còn trong TTL: dùng cache, phát metric fallback.
- Cache quá cũ: không dùng.
- Primary trả invalid input hoặc permission denied: không coi là outage để fallback.
- Primary và cache đều lỗi: trả lỗi có thể quan sát.

### 15.5. Property-based test cho miền giá trị

Với parser số hoặc money, có thể sinh nhiều input để kiểm tra:

- Giá trị hợp lệ luôn nằm trong miền.
- Số âm, NaN, Infinity và sai kiểu luôn bị từ chối.
- 0 không bị biến thành default nếu 0 có nghĩa hợp lệ.
- Parser không thay đổi dữ liệu gốc ngoài ý muốn.

Không cần property-based testing cho mọi field; dùng khi miền đầu vào rộng và các invariant có thể phát biểu rõ.

## 16. Quan sát lỗi và vận hành

Khi fallback che lỗi, hệ thống thường có dấu hiệu vận hành sai:

- Số đơn hàng không tìm thấy tăng đột ngột đúng lúc database timeout.
- Báo cáo doanh thu giảm về 0 nhưng không có lỗi truy vấn.
- Tỷ lệ retry tăng dù cấu hình đặt 0.
- Cache fallback được dùng thường xuyên nhưng dashboard chỉ báo request thành công.
- Một dependency lỗi nhưng API vẫn trả 200 với dữ liệu rỗng.

### 16.1. Log nguyên nhân, không log dữ liệu nhạy cảm

Log nên có:

- Error code ổn định.
- Module và operation.
- Correlation/request ID.
- Dependency name hoặc category.
- Có dùng default/fallback không và policy/version nào.
- Retry count và outcome.

Không log token, secret, toàn bộ payment payload hoặc thông tin cá nhân không cần thiết. Error context nên đủ để điều tra nhưng tuân thủ phân loại dữ liệu.

### 16.2. Metrics hữu ích

| Metric | Phát hiện |
| --- | --- |
| config_default_applied_total | Default đang được dùng thường xuyên hay đột ngột tăng |
| config_validation_failed_total | Cấu hình sai bị phát hiện |
| repository_not_found_total | Resource thật sự không tồn tại |
| repository_failure_total | Query/dependency thất bại |
| fallback_used_total | Hệ thống đang degrade |
| fallback_age_seconds | Dữ liệu thay thế cũ đến mức nào |
| retry_attempts_total | Tần suất retry theo dependency/error |
| api_invalid_input_total | Client gửi dữ liệu sai |

Không gộp not_found và repository_failure vào một metric tổng rồi coi chúng là cùng một trạng thái. Sự khác biệt giúp phân biệt vấn đề dữ liệu, hành vi người dùng và độ tin cậy hạ tầng.

## 17. Refactoring theo từng bước

1. **Tìm điểm gộp trạng thái:** rà soát OR, nullish coalescing, optional chaining, catch trả null/0/[] và fallback mặc định.
2. **Đọc contract:** xác định field absent, null, empty, invalid và not found có nghĩa gì.
3. **Viết test đặc trưng:** khóa hành vi hợp lệ hiện tại và tạo test cho lỗi đang bị che.
4. **Định nghĩa kiểu kết quả:** dùng Option/Result/discriminated union khi nhiều trạng thái cần được phân biệt.
5. **Đưa validation về boundary:** parse unknown thành kiểu nội bộ đã xác thực; không ép kiểu dữ liệu ngoài.
6. **Tách fallback policy:** chỉ fallback cho lỗi được phép và trong giới hạn freshness/consistency đã công bố.
7. **Cập nhật caller:** xử lý từng nhánh rõ ràng; không để consumer tự coi failed là not found.
8. **Bổ sung telemetry:** log/metric riêng cho default, invalid, not found, failure và fallback.
9. **Xóa catch/fallback cũ:** sau khi tất cả caller dùng hợp đồng mới và test đạt.
10. **Kiểm tra compatibility:** API response, schema, client và retry behavior có thay đổi ngoài dự kiến không.

## 18. Các lỗi thiết kế thường gặp

**Dùng OR cho mọi default.** Điều này làm mất giá trị 0, false hoặc chuỗi rỗng có nghĩa hợp lệ. Chọn toán tử theo contract.

**Cho rằng null và absent luôn giống nhau.** Chúng chỉ tương đương nếu API quy định như vậy. PATCH thường cần phân biệt rõ.

**Catch mọi exception rồi trả null.** Consumer không thể phân biệt not found với dependency failure. Hãy trả Result hoặc để lỗi đi đến error boundary.

**Trả mảng rỗng khi query lỗi.** Người dùng có thể hiểu rằng không có dữ liệu, trong khi hệ thống chưa đọc được dữ liệu.

**Dùng default để che cấu hình sai.** Default chỉ dành cho field optional không được cung cấp, trừ khi contract quy định rõ cách xử lý khác.

**Dùng optional chaining cho dependency bắt buộc.** Nếu tax configuration hoặc authorization context bị thiếu, nên fail rõ thay vì âm thầm bỏ qua.

**Retry mọi lỗi.** Invalid input và permission failure không được chữa bằng retry. Lệnh ghi cần idempotency khi retry.

**Fallback sang dữ liệu cũ không giới hạn.** Cache có thể sai nghiệp vụ nếu vượt freshness window. Đặt giới hạn và quan sát.

**Đổi mọi kết quả thành HTTP 200.** Client mất khả năng phân biệt thành công, không tìm thấy và thất bại.

**Thêm nhiều trạng thái mà không có owner.** Result type quá phức tạp cũng có thể làm API khó dùng. Chỉ mô hình hóa những khác biệt có ý nghĩa với caller.

## 19. Liên hệ với các code smell của học phần

| Code smell | Liên hệ với default và control flow | Hướng kiểm tra |
| --- | --- | --- |
| **Long Method** | Một method vừa parse, default, catch, retry và trả response | Tách parsing, domain decision và error mapping theo trách nhiệm |
| **Large Class** | Một service vừa quản lý cấu hình, query, fallback và HTTP response | Xác định owner cho validation, repository, resilience và presentation |
| **Duplicate Code** | Nhiều caller tự viết default/catch khác nhau | Có một parser hoặc policy chung với semantics rõ không? |
| **Feature Envy** | Consumer tự đọc nhiều field để suy ra trạng thái nội bộ của owner | Owner có thể công bố một kết quả có nghĩa hơn không? |
| **Shotgun Surgery** | Đổi semantics null/default buộc sửa nhiều caller | Hợp đồng có được tập trung và version hóa không? |

Các smell này có thể cùng xuất hiện. Ví dụ một Long Method có nhiều catch fallback, một Large Class chứa các policy default khác nhau, hoặc Duplicate Code khiến các module xử lý null không nhất quán. Refactoring cần giữ rõ semantics, không chỉ trích xuất method để làm ngắn code.

## 20. Bài tập tình huống và gợi ý lời giải

### Bài 1. Retry limit bằng 0

Một cấu hình có retryLimit optional, default là 3. Người vận hành đặt 0 để tắt retry, nhưng code dùng retryLimit OR 3.

**Gợi ý:** Đây là lỗi dùng truthiness. Dùng parser phân biệt absent và 0; xác định null có được chấp nhận không; test cả absent, 0, 1, null, chuỗi và số ngoài miền.

### Bài 2. Không tìm thấy hay database lỗi?

Repository catch timeout và trả null. API trả 404.

**Gợi ý:** Không thể kết luận resource không tồn tại nếu query thất bại. Biểu diễn Result<Option<Order>, RepositoryError>; ánh xạ not found và dependency unavailable riêng, thường là 404 và 503 theo contract.

### Bài 3. PATCH xóa tên

API profile dùng displayName optional. Client gửi null nhưng server dùng nullish coalescing với tên cũ.

**Gợi ý:** Nếu null có nghĩa xóa, cần kiểm tra property presence trước rồi xử lý null riêng. Ghi rõ semantics trong schema và test.

### Bài 4. Coupon service timeout

Khách gửi coupon hợp lệ về cú pháp, nhưng coupon service timeout. Checkout áp discount bằng 0 và vẫn tạo đơn.

**Gợi ý:** Timeout là failure, không phải coupon không tồn tại hoặc không gửi coupon. Quyết định có cho phép tiếp tục không là degradation policy cần được nghiệp vụ chấp thuận, có log/metric, giới hạn và test.

### Bài 5. Empty array sau lỗi

Dashboard hiển thị không có sản phẩm vì repository catch mọi lỗi rồi trả [].

**Gợi ý:** Danh sách rỗng là success hợp lệ; database unavailable là failure. Dùng Result<Product[], Error>, hiển thị trạng thái lỗi và không ghi nhận dữ liệu bằng không.

### Bài 6. Tax rate bị thiếu

Hóa đơn dùng tax.rate optional chaining và default 0. Cấu hình thuế bị thiếu do deploy sai nhưng hóa đơn vẫn phát hành.

**Gợi ý:** Nếu tax config bắt buộc, fail fast tại startup hoặc boundary; phân biệt cấu hình hợp lệ với rate bằng 0. Không dùng optional chaining để che dependency bắt buộc.

### Bài 7. Cache fallback

Recommendation service tạm thời lỗi. Cache chứa dữ liệu 30 giây trước, chính sách cho phép tối đa 5 phút.

**Gợi ý:** Fallback có thể hợp lệ nếu dữ liệu chưa vượt TTL, không quyết định giao dịch/giá/quyền, có metric và provenance. Cache quá cũ hoặc cũng lỗi thì trả trạng thái lỗi rõ.

### Bài 8. Hai loại lỗi cùng response ngoài

API không muốn tiết lộ một orderId có tồn tại hay không khi actor không có quyền. Database unavailable cũng không nên bị trả thành 404.

**Gợi ý:** Có thể cố ý đồng nhất not found và forbidden ở public response để chống enumeration, nhưng vẫn phân biệt chúng nội bộ. Database unavailable là lỗi khác và cần response/telemetry theo contract.

## 21. Checklist review API và luồng xử lý

Trước khi dùng default hoặc fallback, hãy hỏi:

1. Field có thể absent hợp lệ không?
2. Null, empty, 0 và false có ý nghĩa riêng không?
3. Default được áp dụng khi absent, null hay cả hai? Hợp đồng có nói rõ không?
4. Giá trị ngoài miền hoặc sai kiểu được từ chối ở đâu?
5. Resource not found có được phân biệt với query failure không?
6. Catch có đang nuốt exception và trả dữ liệu giả hợp lệ không?
7. Fallback có giới hạn thời gian, phạm vi và loại lỗi không?
8. Retry có idempotency và giới hạn số lần không?
9. HTTP status/error code có phản ánh đúng kết quả nội bộ không?
10. Metrics có phân biệt default, invalid, not found, failed và fallback không?
11. Consumer có phải tự suy diễn trạng thái từ field nội bộ không?
12. Test có bao phủ các trạng thái absent, null, empty, invalid và dependency failure không?

## 22. Tổng kết

Dữ liệu vắng mặt có thể là kết quả hợp lệ, nhưng không đồng nghĩa với dữ liệu sai hoặc thao tác thất bại. Một field optional không được cung cấp có thể dùng default đã công bố; giá trị 0 hoặc false vẫn có thể là ý định hợp lệ; null có thể mang nghĩa xóa hoặc không áp dụng; not found khác với database unavailable.

Hãy mô hình hóa những khác biệt có ý nghĩa bằng **Option/Maybe, Result hoặc discriminated union**, parse dữ liệu ngoài từ unknown, và để error boundary ánh xạ lỗi theo hợp đồng. Dùng OR, nullish coalescing, optional chaining, retry và fallback chỉ khi semantics đã rõ. Đặc biệt, không catch lỗi rồi trả null, 0 hoặc mảng rỗng nếu những giá trị đó khiến caller tin rằng thao tác đã thành công.

Một luồng xử lý dễ bảo trì giúp người đọc biết **điều gì không được cung cấp, điều gì không tồn tại, điều gì không hợp lệ và điều gì đã thất bại**. Khi các trạng thái này được biểu diễn rõ, test và telemetry có thể bảo vệ chúng; hệ thống không phải tiếp tục chạy bằng một giá trị mặc định che mất nguyên nhân thật.
