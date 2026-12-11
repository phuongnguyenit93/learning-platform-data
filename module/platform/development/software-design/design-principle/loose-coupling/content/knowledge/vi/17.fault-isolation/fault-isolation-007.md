# Thiết kế fallback với giới hạn dữ liệu và hành vi rõ ràng

Fallback là phương án thay thế được dùng khi một phụ thuộc hoặc một khả năng không thể đáp ứng đúng thời hạn hoặc điều kiện hoạt động bình thường. Ví dụ, khi dịch vụ gợi ý sản phẩm bị gián đoạn, trang sản phẩm có thể hiển thị danh sách phổ biến đã được chuẩn bị trước. Khi dịch vụ đọc hồ sơ chậm, ứng dụng có thể dùng bản cache còn nằm trong giới hạn tuổi dữ liệu cho phép.

Fallback giúp hệ thống tiếp tục cung cấp một phần giá trị khi có sự cố, nhưng cũng tạo ra rủi ro: dữ liệu cũ có thể bị hiểu là dữ liệu mới, một thao tác chưa thực hiện có thể bị báo thành công, hoặc phương án dự phòng có thể làm lộ dữ liệu vượt phạm vi người dùng được phép xem.

Vì vậy, fallback cần có hợp đồng rõ về **dữ liệu nào được phép dùng, cũ tối đa bao lâu, hành vi nào được phép tiếp tục, giới hạn tài nguyên và cách biểu diễn trạng thái suy giảm**. Trong thiết kế liên kết lỏng, chính sách fallback nên được đặt tại ranh giới của capability hoặc application workflow, để client hiểu kết quả và adapter không tự ý thay đổi ý nghĩa nghiệp vụ.

## 1. Fallback là gì và khi nào nên dùng?

### 1.1. Fallback là một chính sách thay thế có điều kiện

Một fallback được kích hoạt khi điều kiện đã xác định xảy ra, chẳng hạn:

- Dịch vụ phụ thuộc timeout hoặc không thể kết nối.
- Provider trả lỗi tạm thời thuộc nhóm được phép chuyển sang nguồn khác.
- Cache chính không truy cập được nhưng bản sao dự phòng còn hợp lệ.
- Một capability tùy chọn bị tắt trong cấu hình.
- Một nguồn dữ liệu không đáp ứng deadline của request.

Fallback có thể dùng dữ liệu thay thế, implementation khác hoặc hành vi suy giảm. Nó phải được thiết kế trước và có điều kiện kích hoạt cụ thể.

Ví dụ, trang danh mục có thể ưu tiên dữ liệu trực tiếp từ Catalog API, sau đó dùng cache gần đây nếu API không phản hồi. Nếu cache quá cũ, trang có thể hiển thị trạng thái tạm thời không khả dụng thay vì dùng dữ liệu vô thời hạn.

### 1.2. Phân biệt fallback với retry

Retry thử lại cùng một thao tác với cùng dependency. Fallback chuyển sang một nguồn dữ liệu hoặc hành vi thay thế.

| Cơ chế | Mục đích | Ví dụ |
|---|---|---|
| Retry | Khắc phục lỗi tạm thời bằng cách thử lại | Gọi lại Catalog API sau một khoảng backoff |
| Fallback | Cung cấp phương án thay thế khi đường chính không đáp ứng | Dùng cache hợp lệ khi API vẫn lỗi |
| Circuit breaker | Ngừng tạm gọi dependency đang lỗi liên tục | Tạm bỏ qua Payment Provider đang mở circuit |
| Cache | Giữ dữ liệu để tái sử dụng | Lưu bản đọc sản phẩm gần nhất |
| Degraded mode | Giới hạn chức năng của ứng dụng | Hiển thị sản phẩm nhưng tạm ẩn gợi ý cá nhân hóa |

Retry và fallback có thể kết hợp, nhưng cần giới hạn tổng thời gian. Không nên retry nhiều lần rồi mới gọi fallback nếu deadline của request đã hết.

### 1.3. Không phải lỗi nào cũng nên kích hoạt fallback

Fallback chỉ phù hợp với những lỗi mà phương án thay thế vẫn giữ được ý nghĩa và quyền hạn của thao tác.

Không nên dùng fallback để che giấu:

- Request sai định dạng hoặc thiếu dữ liệu bắt buộc.
- Người dùng không có quyền truy cập.
- Quy tắc nghiệp vụ từ chối thao tác.
- Dữ liệu vi phạm bất biến.
- Lỗi lập trình hoặc lỗi mapping không được hiểu rõ.
- Cấu hình bảo mật không hợp lệ.

Ví dụ, nếu người dùng không có quyền đọc hồ sơ, không được dùng cache chung hoặc dữ liệu mặc định để trả về một hồ sơ khác. Nếu Payment Provider từ chối thanh toán, không thể chuyển sang kết quả "đã thanh toán" chỉ vì provider đang gặp lỗi.

### 1.4. Fallback cần giữ đúng cam kết nghiệp vụ

Một phương án dự phòng chỉ hợp lệ khi nó không làm sai lời hứa với người dùng hoặc hệ thống khác.

- Dữ liệu sản phẩm có thể chấp nhận cũ vài phút trong một trang khám phá.
- Số dư tài khoản hoặc trạng thái quyền truy cập thường cần dữ liệu có độ mới cao hơn nhiều.
- Danh sách gợi ý có thể bỏ qua nếu dịch vụ gợi ý không hoạt động.
- Giữ hàng hoặc ghi nhận thanh toán không thể thay bằng một kết quả giả định thành công.

Hãy đánh giá fallback theo từng capability và từng use case, không áp dụng một chính sách chung cho toàn bộ ứng dụng.

## 2. Định nghĩa hợp đồng fallback

### 2.1. Biểu diễn nguồn và trạng thái dữ liệu

Client cần biết dữ liệu đến từ nguồn nào và có bị suy giảm độ mới hay không. Không nên trả cùng một kiểu kết quả không có metadata cho dữ liệu trực tiếp và dữ liệu fallback nếu người dùng hoặc nghiệp vụ cần phân biệt.

Một kiểu kết quả có thể dùng discriminated union:

~~~ts
type DataSource =
  | "PRIMARY"
  | "CACHE"
  | "REPLICA"
  | "STATIC_DEFAULT";

type DataFreshness = {
  source: DataSource;
  fetchedAt: string;
  asOf: string;
  stale: boolean;
};

type DataResult<T> =
  | {
      kind: "AVAILABLE";
      value: T;
      freshness: DataFreshness;
    }
  | {
      kind: "UNAVAILABLE";
      reason: "NO_VALID_FALLBACK" | "DEPENDENCY_UNAVAILABLE";
      retryAfterSeconds?: number;
    };
~~~

fetchedAt biểu diễn thời điểm hệ thống lấy hoặc tạo bản dữ liệu; asOf biểu diễn thời điểm dữ liệu phản ánh. Hai thời điểm này có thể khác nhau, nhất là khi cache được làm mới từ một nguồn có độ trễ.

Nếu dữ liệu được dùng cho quyết định nghiệp vụ, metadata độ mới có thể cần được lưu cùng kết quả để caller áp dụng chính sách phù hợp.

### 2.2. Hợp đồng cần nói rõ giới hạn

Một fallback policy nên xác định ít nhất:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Trigger | Lỗi hoặc trạng thái nào kích hoạt fallback? |
| Data source | Nguồn thay thế nào được phép dùng? |
| Maximum age | Dữ liệu cũ tối đa bao lâu? |
| Scope | Dữ liệu thuộc tenant, người dùng hoặc vùng nào? |
| Completeness | Có thể trả một phần dữ liệu không? |
| Behavior | Chức năng nào tiếp tục, chức năng nào bị tắt? |
| Side effects | Có thao tác ghi nào bị trì hoãn hoặc bỏ qua không? |
| Deadline | Tổng thời gian thử chính và fallback là bao lâu? |
| Resource bounds | Giới hạn kích thước, số bản ghi, concurrency ra sao? |
| Recovery | Khi dependency hồi phục, dữ liệu và trạng thái được đồng bộ thế nào? |

Không để adapter tự quyết định các giới hạn này theo mặc định không được ghi nhận. Caller phải biết kết quả có thể cũ, thiếu hoặc tạm thời không khả dụng.

### 2.3. Dùng kết quả rõ ràng thay vì giá trị giả

Một cách dễ gây lỗi là trả về một object mặc định có vẻ giống dữ liệu thật:

~~~ts
async function getAccountBalance(accountId: string): Promise<number> {
  try {
    return await primary.getBalance(accountId);
  } catch {
    return 0;
  }
}
~~~

Số 0 có thể bị hiểu là số dư thực. Người dùng hoặc quy trình có thể đưa ra quyết định sai.

Thay vào đó, biểu diễn trạng thái không có dữ liệu hợp lệ:

~~~ts
type BalanceResult =
  | { kind: "AVAILABLE"; amountMinorUnits: number; asOf: string }
  | { kind: "UNAVAILABLE"; reason: "BALANCE_SOURCE_UNAVAILABLE" };

type DependencyErrorKind =
  | "TIMEOUT"
  | "UNAVAILABLE"
  | "RATE_LIMITED"
  | "UNAUTHORIZED"
  | "INVALID_REQUEST";

class DependencyError extends Error {
  constructor(
    readonly kind: DependencyErrorKind,
    message: string,
  ) {
    super(message);
  }
}

function isFallbackEligible(error: unknown): boolean {
  if (!(error instanceof DependencyError)) {
    return false;
  }

  return ["TIMEOUT", "UNAVAILABLE", "RATE_LIMITED"].includes(error.kind);
}

interface BalanceSource {
  getBalance(accountId: string): Promise<number>;
}

async function getAccountBalance(
  accountId: string,
  primary: BalanceSource,
): Promise<BalanceResult> {
  try {
    return {
      kind: "AVAILABLE",
      amountMinorUnits: await primary.getBalance(accountId),
      asOf: new Date().toISOString(),
    };
  } catch (error) {
    if (!isFallbackEligible(error)) {
      throw error;
    }

    return {
      kind: "UNAVAILABLE",
      reason: "BALANCE_SOURCE_UNAVAILABLE",
    };
  }
}
~~~

Ví dụ này không dùng fallback số dư cũ. Nếu sản phẩm cho phép hiển thị số dư cache trong một số trường hợp, cần thêm trạng thái STALE cùng thời điểm dữ liệu và giới hạn tuổi; không biến dữ liệu cũ thành số dư hiện tại.

## 3. Đặt giới hạn tuổi dữ liệu

### 3.1. Mỗi loại dữ liệu có ngưỡng stale khác nhau

Không có một TTL phù hợp cho mọi dữ liệu. Tuổi dữ liệu chấp nhận được phụ thuộc vào tác động nếu thông tin đã thay đổi.

Ví dụ minh họa:

| Loại dữ liệu | Chính sách có thể phù hợp | Rủi ro nếu quá cũ |
|---|---|---|
| Ảnh hoặc nội dung tĩnh | Có thể dùng cache lâu hơn | Nội dung chưa cập nhật |
| Danh mục sản phẩm | Vài phút tùy nghiệp vụ | Giá hoặc tình trạng hàng có thể sai |
| Gợi ý sản phẩm | Có thể dùng snapshot gần đây | Gợi ý kém phù hợp |
| Hồ sơ tài khoản | Ngưỡng ngắn và tùy trường dữ liệu | Hiển thị sai thông tin |
| Số dư, hạn mức, quyền truy cập | Thường không dùng stale để quyết định | Quyết định tài chính hoặc bảo mật sai |
| Trạng thái thanh toán | Cần xác minh từ nguồn có thẩm quyền | Ghi nhận thanh toán sai |

Các ngưỡng trong bảng chỉ là ví dụ định hướng. Product owner và domain owner phải xác định freshness requirement theo cam kết thực tế.

### 3.2. Dùng maxStaleAge thay vì chỉ kiểm tra cache có tồn tại

Cache có dữ liệu không đồng nghĩa dữ liệu đó còn hợp lệ. Hãy so sánh thời điểm dữ liệu phản ánh với thời điểm hiện tại:

~~~ts
type CachedValue<T> = {
  value: T;
  asOf: number;
  schemaVersion: number;
};

function isWithinStaleLimit<T>(
  cached: CachedValue<T>,
  now: number,
  maxStaleAgeMs: number,
): boolean {
  if (maxStaleAgeMs < 0) {
    return false;
  }

  const age = now - cached.asOf;

  return (
    age >= 0 &&
    age <= maxStaleAgeMs
  );
}
~~~

Kiểm tra age >= 0 giúp phát hiện timestamp nằm trong tương lai do clock skew hoặc dữ liệu lỗi. Với hệ thống phân tán, cần xác định nguồn thời gian và cách xử lý clock skew phù hợp.

### 3.3. Giới hạn dữ liệu bằng version và schema

Dữ liệu cũ có thể không chỉ cũ về thời gian mà còn không tương thích về cấu trúc.

Trước khi dùng cache hoặc replica làm fallback, cần xác nhận:

- Schema version được hỗ trợ.
- Các trường bắt buộc có mặt.
- Kiểu dữ liệu và đơn vị đo phù hợp.
- Trạng thái dữ liệu không bị đánh dấu invalid hoặc incomplete.
- Mapping không làm mất ý nghĩa quan trọng.
- Dữ liệu đã được kiểm tra nguồn và tính toàn vẹn.

Không dùng snapshot có schema cũ nếu trường mới quyết định một quy tắc nghiệp vụ quan trọng.

### 3.4. Không kéo dài TTL mỗi lần fallback

Nếu mỗi lần đọc stale lại cập nhật thời điểm cache như thể dữ liệu vừa được làm mới, dữ liệu có thể trở thành stale vô thời hạn.

Phân biệt:

- fetchedAt: thời điểm lấy dữ liệu từ nguồn.
- asOf: thời điểm dữ liệu phản ánh.
- lastAccessedAt: thời điểm cache được đọc gần nhất.

Chỉ cập nhật fetchedAt/asOf khi có dữ liệu mới từ nguồn có thẩm quyền hoặc một quy trình đồng bộ hợp lệ. Không dùng lastAccessedAt làm bằng chứng freshness.

## 4. Giới hạn phạm vi và tính toàn vẹn dữ liệu

### 4.1. Không dùng dữ liệu fallback vượt phạm vi truy cập

Fallback cache phải giữ nguyên ranh giới bảo mật:

- Tenant A không được nhận cache của tenant B.
- Người dùng không được nhận dữ liệu cá nhân của người khác.
- Dữ liệu theo vùng hoặc đơn vị pháp lý phải giữ đúng partition.
- Quyền truy cập phải được kiểm tra trước khi trả dữ liệu, kể cả khi nguồn chính lỗi.
- Dữ liệu đã bị thu hồi hoặc xóa theo yêu cầu không được phục hồi từ cache cũ.

Cache key cần chứa các chiều phân vùng phù hợp, ví dụ tenant ID, resource ID, locale hoặc permission scope nếu chúng làm thay đổi nội dung được phép trả về.

Không dùng fallback như một lối tắt để bỏ qua authorization. Nếu không thể xác minh quyền, hành vi an toàn thường là từ chối hoặc trả unavailable.

### 4.2. Giới hạn độ đầy đủ của dữ liệu

Một fallback có thể trả dữ liệu một phần nếu client hiểu rõ phần nào thiếu.

Ví dụ, trang sản phẩm có thể hiển thị mô tả và ảnh cache nhưng bỏ giá hoặc tồn kho khi không thể xác minh. Không nên hiển thị giá hoặc tồn kho cũ như thể còn hiệu lực.

~~~ts
type ProductPageData = {
  id: string;
  name: string;
  description?: string;
  imageUrl?: string;
};

type ProductAvailability =
  | { kind: "CURRENT"; priceMinorUnits: number; inStock: boolean }
  | { kind: "NOT_VERIFIED" };

type ProductPageResult = {
  product: ProductPageData;
  availability: ProductAvailability;
  source: "PRIMARY" | "CACHE";
  asOf: string;
};
~~~

Client có thể tiếp tục hiển thị nội dung mô tả, đồng thời thể hiện rằng giá và tồn kho chưa được xác minh. Điều này giữ ranh giới giữa thông tin có thể stale và thông tin bắt buộc phải mới.

### 4.3. Giới hạn số lượng và kích thước

Fallback không nên trả toàn bộ cache chỉ vì nguồn chính lỗi. Cần giới hạn:

- Số bản ghi tối đa.
- Kích thước payload tối đa.
- Số trang hoặc phạm vi truy vấn.
- Số kết quả theo tenant hoặc user.
- Bộ nhớ dùng cho cache.
- Thời gian đọc và giải mã snapshot.

Nếu endpoint chính trả 20 kết quả, fallback có thể trả tối đa 20 kết quả hợp lệ, không mở rộng thành hàng nghìn kết quả chỉ vì cache có sẵn.

### 4.4. Giữ nguồn gốc và thời điểm dữ liệu

Khi dữ liệu fallback được trả về, cần có metadata để caller, log hoặc giao diện biết nguồn và độ mới. Có thể dùng source, asOf, stale hoặc một freshness level.

Không nên hiển thị metadata kỹ thuật không cần thiết cho người dùng cuối, nhưng hệ thống phải giữ được thông tin này để đưa ra quyết định và điều tra.

## 5. Giới hạn hành vi khi fallback

### 5.1. Xác định capability nào còn hoạt động

Một chế độ suy giảm nên nói rõ những hành vi còn được phép:

| Capability | Khi nguồn chính lỗi | Hành vi fallback |
|---|---|---|
| Xem nội dung sản phẩm | Có thể tiếp tục | Dùng mô tả/ảnh cache trong giới hạn |
| Xem giá hiện tại | Tùy yêu cầu freshness | Hiển thị chưa xác minh hoặc unavailable |
| Tìm gợi ý cá nhân hóa | Có thể bỏ qua | Hiển thị danh sách phổ biến đã chuẩn bị |
| Đặt hàng | Không thể giả định thành công | Chỉ tiếp tục nếu các bước bắt buộc vẫn được xác minh |
| Thanh toán | Không thể giả lập thành công | Chờ xác minh, retry an toàn hoặc báo chưa hoàn tất |
| Gửi email hỗ trợ | Có thể trì hoãn | Đưa vào queue bền vững nếu được phép |

Fallback không nên âm thầm thay đổi hành vi từ "thực hiện thao tác" sang "bỏ qua thao tác". Nếu một bước bị bỏ qua, kết quả phải thể hiện rõ điều đó.

### 5.2. Không giả lập thành công cho side effect

Các thao tác ghi như thanh toán, giữ hàng, chuyển tiền, cấp quyền hoặc xác nhận giao dịch cần nguồn có thẩm quyền.

Không dùng các fallback sau:

- Trả paymentStatus = PAID khi provider timeout.
- Trả reservationId giả khi inventory chưa giữ hàng.
- Cấp quyền mặc định khi authorization service lỗi.
- Ghi nhận email đã gửi khi chỉ mới xếp vào queue.
- Trả thành công cho một thao tác ghi mà không có bằng chứng đã commit hoặc được chấp nhận bền vững.

Có thể trả trạng thái PENDING, ACCEPTED_FOR_PROCESSING hoặc UNKNOWN nếu hợp đồng định nghĩa rõ. Đây là trạng thái khác với COMPLETED.

### 5.3. Queue là fallback cho công việc có thể trì hoãn

Một tác vụ có thể được xếp hàng thay vì thực hiện ngay nếu:

- Hành động được phép hoàn tất bất đồng bộ.
- Queue lưu message bền vững.
- Có idempotency key hoặc cơ chế chống xử lý trùng.
- Có trạng thái để người gọi tra cứu.
- Có deadline, retry policy và dead-letter handling.

Ví dụ, email xác nhận có thể trả QUEUED sau khi message được ghi bền vững vào queue. Nó không nên trả SENT cho đến khi provider xác nhận gửi theo semantics của tích hợp.

### 5.4. Fail open và fail closed

- **Fail open:** tiếp tục với hành vi thay thế khi dependency không hoạt động.
- **Fail closed:** từ chối hoặc dừng hành vi khi không thể xác minh điều kiện cần thiết.

Ví dụ, một bảng gợi ý có thể fail open bằng danh sách phổ biến. Kiểm tra quyền truy cập nên fail closed nếu không thể xác minh quyền. Một hệ thống kiểm soát rủi ro có thể không cho phép giao dịch khi dịch vụ xác minh không sẵn sàng.

Không chọn fail open chỉ để tăng availability. Quyết định cần dựa trên tác động bảo mật, tài chính, dữ liệu và cam kết nghiệp vụ.

## 6. Thiết kế các loại fallback phổ biến

### 6.1. Stale cache fallback

Dùng bản cache gần nhất khi nguồn chính lỗi, nhưng chỉ khi dữ liệu còn trong max stale age và vẫn hợp lệ.

~~~ts
type Product = {
  id: string;
  name: string;
  description: string;
};

type ProductSnapshot = {
  value: Product;
  asOf: number;
  schemaVersion: number;
};

interface ProductSource {
  get(productId: string): Promise<ProductSnapshot>;
}

interface ProductCache {
  get(productId: string): Promise<ProductSnapshot | null>;
}

type ProductRead =
  | { kind: "CURRENT"; value: Product; asOf: number }
  | { kind: "STALE"; value: Product; asOf: number; ageMs: number }
  | { kind: "UNAVAILABLE" };

async function getProduct(
  productId: string,
  source: ProductSource,
  cache: ProductCache,
  now: number,
  maxStaleAgeMs: number,
): Promise<ProductRead> {
  if (!Number.isFinite(maxStaleAgeMs) || maxStaleAgeMs < 0) {
    throw new Error("maxStaleAgeMs must be a finite non-negative value");
  }

  try {
    const current = await source.get(productId);

    if (current.schemaVersion !== 1) {
      throw new Error("Unsupported primary product schema");
    }

    return {
      kind: "CURRENT",
      value: current.value,
      asOf: current.asOf,
    };
  } catch (error) {
    if (!isFallbackEligible(error)) {
      throw error;
    }

    let cached: ProductSnapshot | null;

    try {
      cached = await cache.get(productId);
    } catch (cacheError) {
      if (isFallbackEligible(cacheError)) {
        return { kind: "UNAVAILABLE" };
      }

      throw cacheError;
    }

    if (!cached || cached.schemaVersion !== 1) {
      return { kind: "UNAVAILABLE" };
    }

    const ageMs = now - cached.asOf;

    if (ageMs < 0 || ageMs > maxStaleAgeMs) {
      return { kind: "UNAVAILABLE" };
    }

    return {
      kind: "STALE",
      value: cached.value,
      asOf: cached.asOf,
      ageMs,
    };
  }
}
~~~

Ví dụ tập trung vào freshness và version. Production code còn cần phân biệt lỗi nào cho phép dùng cache, xác minh tenant/authorization, timeout, giới hạn payload và bảo đảm cache không bị lỗi theo cùng một nguyên nhân với nguồn chính.

### 6.2. Static default fallback

Một số dữ liệu ít thay đổi có thể có default được quản lý theo version, ví dụ nội dung trợ giúp hoặc danh sách lựa chọn không mang tính cá nhân.

Static default cần:

- Được duyệt và version hóa.
- Không chứa dữ liệu riêng tư hoặc thông tin đã hết hiệu lực.
- Có phạm vi áp dụng rõ.
- Có thời điểm hết hạn hoặc quy trình cập nhật.
- Được thể hiện là default nếu người dùng cần biết.

Không dùng một default chung cho dữ liệu cá nhân, quyền hạn, số dư hoặc trạng thái giao dịch.

### 6.3. Alternate provider fallback

Có thể chuyển sang provider thứ hai nếu cả hai đáp ứng cùng một hợp đồng và chính sách cho phép thay thế.

Trước khi dùng, cần kiểm tra:

- Provider dự phòng có cùng semantics không?
- Có khác nhau về giá, hạn mức, dữ liệu hoặc SLA không?
- Credential và quyền sử dụng đã được cấu hình chưa?
- Việc chuyển provider có thể tạo side effect trùng không?
- Có yêu cầu idempotency hoặc tra cứu kết quả trước khi chuyển không?

Không chuyển sang provider khác sau timeout của một thao tác ghi nếu chưa biết provider đầu đã thực hiện hay chưa. Cần idempotency chung hoặc cơ chế đối soát để tránh tạo hai giao dịch.

### 6.4. Partial response fallback

Một API tổng hợp có thể trả phần dữ liệu còn hợp lệ và đánh dấu phần thiếu:

~~~ts
type DashboardResult = {
  profile: {
    name: string;
    source: "PRIMARY" | "CACHE";
    asOf: string;
  };
  recommendations:
    | { kind: "AVAILABLE"; items: string[] }
    | { kind: "UNAVAILABLE"; reason: "SERVICE_DOWN" };
};
~~~

Client có thể hiển thị hồ sơ và ẩn vùng gợi ý. Hợp đồng không nên biến vùng gợi ý thiếu thành danh sách rỗng nếu danh sách rỗng mang ý nghĩa "không có gợi ý phù hợp"; hai trạng thái khác nhau.

### 6.5. Deferred execution fallback

Khi công việc được phép xử lý sau, hệ thống có thể ghi command vào queue bền vững và trả một trạng thái chờ.

Cần phân biệt:

- QUEUED: đã được queue chấp nhận bền vững.
- PROCESSING: worker đang xử lý.
- COMPLETED: công việc đã hoàn tất.
- FAILED: công việc thất bại theo chính sách.
- UNKNOWN: không xác định được kết quả, cần đối soát.

Queue không phải fallback hợp lệ nếu việc trì hoãn làm vi phạm deadline hoặc bất biến nghiệp vụ.

## 7. Kết hợp fallback với timeout, retry và circuit breaker

### 7.1. Tổng deadline phải bao gồm cả đường chính và fallback

Nếu request có deadline 2 giây, không nên dành 2 giây gọi nguồn chính rồi tiếp tục chờ cache hoặc provider dự phòng. Hãy chia ngân sách thời gian:

- Timeout của nguồn chính.
- Số lần retry tối đa và backoff.
- Thời gian đọc fallback.
- Thời gian xử lý và serialize response.
- Phần dự phòng cho network và runtime overhead.

Deadline tổng phải được truyền xuống các dependency để tránh mỗi lớp tự chờ hết timeout riêng.

### 7.2. Circuit breaker tránh gọi nguồn chính đang lỗi liên tục

Circuit breaker thường có các trạng thái:

- **Closed:** request được gửi đến dependency; theo dõi lỗi.
- **Open:** tạm chặn request đến dependency sau khi vượt ngưỡng lỗi.
- **Half-open:** cho phép một số probe để kiểm tra phục hồi.

Khi circuit open, hệ thống có thể đi thẳng đến fallback thay vì tiếp tục tạo tải cho dependency đang lỗi. Circuit breaker không tự tạo fallback; nó chỉ quyết định có gọi đường chính hay không.

### 7.3. Bulkhead giới hạn tác động dây chuyền

Bulkhead giới hạn concurrency hoặc tài nguyên dành cho từng dependency. Nếu provider gợi ý bị chậm, nó không nên chiếm hết worker hoặc connection pool của chức năng đọc hồ sơ.

Fallback cũng cần giới hạn riêng. Một cache fallback không được mở ra số lượng truy vấn không kiểm soát hoặc làm cạn database dự phòng.

### 7.4. Tránh fallback chain không giới hạn

Một chuỗi như Primary A → Provider B → Cache C → Static D có thể kéo dài thời gian, tăng chi phí và làm khó hiểu nguồn dữ liệu cuối cùng.

Nếu cần nhiều tầng, hãy quy định:

- Thứ tự ưu tiên cố định.
- Điều kiện chuyển tầng.
- Deadline riêng cho mỗi tầng.
- Giới hạn số tầng.
- Nguồn và freshness metadata cuối cùng.
- Lỗi nào khiến dừng thay vì tiếp tục fallback.

Không để mỗi adapter tự gọi fallback tiếp theo mà không có giới hạn tổng thể.

## 8. Kiểm soát hành vi khi phục hồi

### 8.1. Chuyển từ fallback về nguồn chính

Khi dependency phục hồi, cần xác định:

- Có cần refresh cache ngay không?
- Dữ liệu fallback đã được dùng để ra quyết định nào?
- Có tác vụ đang chờ cần phát lại không?
- Có cần đối soát trạng thái giữa nguồn chính và nguồn thay thế không?
- Có thể bỏ stale response ngay hay cần chuyển dần?

Không phải fallback nào cũng cần ghi dữ liệu ngược về nguồn chính. Nếu fallback chỉ là cache đọc, thường chỉ cần refresh cache. Nếu fallback đã xếp command vào queue, worker cần xử lý và cập nhật trạng thái.

### 8.2. Không ghi dữ liệu stale đè lên dữ liệu mới

Một request đọc cache cũ rồi ghi lại có thể làm mất thay đổi mới nếu không kiểm tra version. Khi đồng bộ hoặc cập nhật từ fallback, hãy dùng version, ETag, timestamp có thẩm quyền hoặc optimistic concurrency.

Đối với dữ liệu ghi, cần có quy tắc nguồn nào là source of truth. Không coi bản cache hoặc replica là nơi có quyền ghi chỉ vì nguồn chính tạm thời không truy cập được.

### 8.3. Có điều kiện kết thúc degraded mode

Một hệ thống có thể giữ fallback quá lâu nếu không có quy trình thoát. Hãy xác định:

- Điều kiện circuit đóng lại.
- Khi nào cache được xem là stale quá hạn.
- Khi nào ngừng chấp nhận command đang queue.
- Khi nào chuyển sang manual review.
- Ai có quyền bật/tắt fallback thủ công.
- Cách ghi nhận thay đổi cấu hình và audit.

Fallback là chế độ có giới hạn, không phải trạng thái vận hành bình thường kéo dài vô thời hạn.

## 9. Kiểm thử fallback

### 9.1. Kiểm thử trigger và giới hạn tuổi dữ liệu

Các trường hợp nên kiểm tra:

- Nguồn chính thành công thì không dùng fallback.
- Nguồn chính timeout thì fallback được kích hoạt.
- Cache nằm trong max stale age thì có thể trả về theo hợp đồng.
- Cache quá cũ thì trả unavailable.
- Timestamp tương lai hoặc schema không hỗ trợ bị từ chối.
- Cache không đúng tenant hoặc permission scope không được trả.

### 9.2. Kiểm thử hành vi và side effect

- Payment timeout không được biến thành PAID.
- Queue accept không được hiển thị là email đã SENT.
- Recommendation unavailable không được hiểu là không có sản phẩm phù hợp.
- Partial response phải đánh dấu vùng dữ liệu thiếu.
- Fallback không được gọi lặp side effect của nguồn chính khi kết quả nguồn chính chưa rõ.
- Authorization lỗi phải fail closed theo chính sách.

### 9.3. Kiểm thử deadline và tải

- Tổng thời gian primary + retry + fallback không vượt deadline.
- Circuit open không gọi primary liên tục.
- Bulkhead giới hạn số request đồng thời.
- Fallback không tạo tải lớn hơn nguồn chính.
- Nhiều request cùng lúc không gây cache stampede.
- Fallback chain dừng ở số tầng đã quy định.

### 9.4. Kiểm thử phục hồi

- Nguồn chính phục hồi thì cache được refresh đúng cách.
- Dữ liệu stale không ghi đè version mới.
- Command đã queue được xử lý idempotent.
- Retry không tạo side effect trùng.
- Degraded mode kết thúc khi điều kiện phục hồi đạt yêu cầu.
- Trạng thái UNKNOWN được đối soát thay vì tự chuyển thành thành công.

## 10. Quan sát và vận hành fallback

Mỗi lần fallback nên có thể truy vết bằng metadata phù hợp:

- Dependency hoặc capability bị lỗi.
- Fallback source được chọn.
- Trigger/error code.
- Data age và schema version.
- Tenant hoặc partition ID ở dạng an toàn.
- Deadline còn lại.
- Circuit state.
- Số lần retry.
- Trạng thái kết quả và correlation ID.

Các metrics hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Fallback activation rate | Tỷ lệ request phải dùng fallback |
| Stale data age | Tuổi dữ liệu được trả về |
| Fallback success rate | Tỷ lệ fallback cung cấp kết quả hợp lệ |
| Fallback unavailable rate | Tỷ lệ không có phương án hợp lệ |
| Circuit open duration | Thời gian dependency bị ngắt khỏi đường chính |
| Deferred work backlog | Công việc đang chờ xử lý |
| Recovery time | Thời gian trở lại trạng thái bình thường |

Không ghi payload nhạy cảm hoặc secret vào log. Cần cảnh báo khi fallback được dùng quá lâu, stale age tăng, backlog vượt SLA hoặc tỷ lệ unavailable ảnh hưởng đến cam kết dịch vụ.

## 11. Quy trình thiết kế fallback

Khi thêm fallback cho một dependency, hãy thực hiện theo trình tự:

1. **Xác định capability:** client đang cần hành vi hoặc dữ liệu nào?
2. **Xác định mức độ quan trọng:** thao tác có thể suy giảm, trì hoãn hay phải fail closed?
3. **Phân loại lỗi kích hoạt:** timeout, lỗi tạm thời, circuit open hay capability disabled.
4. **Chọn nguồn hoặc hành vi thay thế:** cache, replica, provider khác, static default, partial response, queue hoặc unavailable.
5. **Định nghĩa giới hạn dữ liệu:** max age, schema version, tenant scope, completeness và payload size.
6. **Định nghĩa giới hạn hành vi:** side effect nào được phép, capability nào bị tắt, trạng thái nào trả về.
7. **Đặt deadline và resource budget:** giới hạn retry, fallback latency, concurrency và số tầng.
8. **Định nghĩa recovery:** refresh, reconcile, replay hoặc kết thúc degraded mode.
9. **Bổ sung observability:** source, freshness, trigger, trạng thái và metrics.
10. **Kiểm thử:** lỗi chính, stale data, authorization, timeout, duplicate, recovery và tải đồng thời.

Nếu không thể xác định một fallback an toàn, trả unavailable hoặc lỗi có phân loại là lựa chọn đúng. Không bắt buộc mọi dependency đều phải có fallback.

## 12. Những lỗi thiết kế thường gặp

### 12.1. Dùng dữ liệu stale không có giới hạn

Cache tồn tại lâu không có nghĩa còn hợp lệ. Luôn có max stale age và kiểm tra schema, scope, timestamp.

### 12.2. Dùng default giả cho dữ liệu có ý nghĩa nghiệp vụ

Số dư 0, tồn kho 0 hoặc trạng thái PAID giả có thể dẫn đến quyết định sai. Dùng trạng thái unavailable hoặc pending rõ ràng.

### 12.3. Bỏ qua authorization khi dùng cache

Cache không làm mất yêu cầu phân quyền. Phải giữ tenant, user, scope và quy tắc thu hồi dữ liệu.

### 12.4. Retry và fallback kéo dài quá deadline

Tổng thời gian cần nằm trong ngân sách của request. Không để từng tầng tự chờ hết timeout.

### 12.5. Fallback lồng nhau không có giới hạn

Nhiều tầng thay thế có thể làm hệ thống khó truy vết và tăng tải. Giới hạn số tầng, thứ tự và deadline.

### 12.6. Xem queue là hoàn tất

Message đã được ghi vào queue mới chỉ là QUEUED. Chỉ chuyển sang COMPLETED khi consumer hoàn thành theo hợp đồng.

### 12.7. Không đối soát kết quả không xác định

Timeout sau khi gửi có thể xảy ra sau khi side effect đã hoàn tất. Dùng idempotency hoặc tra cứu trạng thái trước khi thử lại.

### 12.8. Không có kế hoạch thoát degraded mode

Fallback có thể trở thành đường chạy thường trực và dữ liệu ngày càng cũ. Theo dõi freshness, điều kiện phục hồi và quyền điều khiển chế độ.

## 13. Checklist đánh giá fallback

- [ ] Trigger kích hoạt fallback có được định nghĩa rõ không?
- [ ] Có phân biệt lỗi tạm thời, lỗi nghiệp vụ, lỗi quyền và lỗi cấu hình không?
- [ ] Dữ liệu fallback có nguồn, thời điểm asOf và schema version không?
- [ ] Có max stale age theo từng loại dữ liệu không?
- [ ] Có giữ tenant, user, permission scope và quy tắc xóa dữ liệu không?
- [ ] Có giới hạn số lượng, kích thước và phạm vi dữ liệu không?
- [ ] Client có biết dữ liệu là CURRENT, STALE, PARTIAL hay UNAVAILABLE không?
- [ ] Fallback có tránh giả lập thành công cho side effect không?
- [ ] Queue có trạng thái QUEUED riêng với SENT hoặc COMPLETED không?
- [ ] Fail open/fail closed có được chọn theo rủi ro nghiệp vụ và bảo mật không?
- [ ] Tổng retry và fallback có nằm trong deadline không?
- [ ] Circuit breaker và bulkhead có giới hạn tác động dây chuyền không?
- [ ] Có chính sách phục hồi, refresh, reconcile và kết thúc degraded mode không?
- [ ] Có test cho stale, scope, timeout, duplicate, deadline và recovery không?
- [ ] Có metrics và cảnh báo cho fallback activation, stale age và backlog không?

**Kết luận:** Fallback chỉ đáng tin cậy khi dữ liệu và hành vi thay thế có giới hạn rõ. Xác định lỗi nào được phép kích hoạt, dữ liệu được dùng cũ tối đa bao lâu, thuộc phạm vi nào, còn thiếu phần nào và những side effect nào không được giả lập. Kết hợp deadline, retry có giới hạn, circuit breaker, idempotency và quy trình phục hồi để fallback không tạo ra sự cố mới. Khi không có phương án thay thế an toàn, trả unavailable hoặc trạng thái chưa xác định rõ ràng sẽ bảo vệ ý nghĩa nghiệp vụ tốt hơn một kết quả thành công giả.

