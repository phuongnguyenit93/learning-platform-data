# Xóa tham số hoặc nhánh thừa mà không đổi hợp đồng ngoài phạm vi

Một tham số không được đọc trong thân hàm có thể là dấu hiệu của mã dư thừa. Một nhánh có điều kiện không bao giờ đúng có thể là mã chết. Tuy nhiên, việc **xóa chúng khỏi code** không phải lúc nào cũng an toàn: chữ ký hàm có thể là API công khai, một tham số tưởng như vô dụng có thể được framework nhận diện qua vị trí hoặc số lượng đối số, và một điều kiện có hai nhánh trả cùng kết quả vẫn có thể ghi log, kiểm tra quyền hoặc phát sự kiện.

Bài học thuộc chương **Mã chết và dư thừa** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới nhận diện các code smell như **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy** và **Shotgun Surgery**, dùng ngữ cảnh, test và chỉ số để tìm rủi ro bảo trì, rồi chọn refactoring thay vì sửa máy móc. Trọng tâm của bài này là:

> **Loại bỏ tham số hoặc nhánh không mang giá trị trong phần triển khai mà vẫn giữ nguyên những gì các thành phần bên ngoài phạm vi refactoring đang dựa vào.**

Để làm được, phải phân biệt **dấu hiệu thừa trong mã**, **hành vi quan sát được**, **ranh giới sở hữu** và **hợp đồng cần bảo toàn**. Số dòng giảm không đủ chứng minh thay đổi là an toàn.

## 1. Phân biệt mã chết, mã dư thừa và cấu trúc còn mang hợp đồng

**Dead code (mã chết)** thường chỉ mã không thể được thực thi hoặc không còn được dùng trong những điều kiện vận hành được xác định. **Redundant code (mã dư thừa)** là phần có thể bỏ mà không thay đổi một thuộc tính/hành vi quan trọng *theo hợp đồng đã chọn*. Hai khái niệm có liên hệ nhưng không đồng nhất.

| Hiện tượng | Ví dụ | Điều cần chứng minh |
| --- | --- | --- |
| **Câu lệnh không thể tới** | Mã nằm sau `return` vô điều kiện trong cùng khối | Không có đường chạy hợp lệ nào tới câu lệnh đó |
| **Nhánh bất khả thi** | `if (false)` với điều kiện cố định và không có tác dụng phụ | Điều kiện thực sự bất biến trên mọi cấu hình/phiên bản liên quan |
| **Tham số nội bộ không được dùng** | `calculate(lines, tier, oldMode)` chỉ đọc hai tham số đầu | Không có cơ chế phản chiếu, decorator, overload hay contract dựa vào chữ ký nội bộ |
| **Tham số có giá trị dẫn xuất** | Truyền đồng thời `lines` và `subtotal` dù tổng luôn phải bằng phép cộng dòng hàng | Tính lại không đổi đơn vị, phiên bản chính sách, làm tròn, hiệu năng hay nguồn chân lý |
| **Hai nhánh trông giống nhau** | Cả `if` và `else` đều `return 0` | Việc đánh giá điều kiện và các biểu thức liên quan không có tác dụng phụ cần giữ |
| **Phương thức chuyển tiếp** | Một helper chỉ gọi helper khác với cùng đối số | Helper không giữ API, callback, quan sát, quyền truy cập hoặc ranh giới kiến trúc riêng |
| **Đường tương thích cũ** | `legacyMode` không còn đổi kết quả ở runtime hiện tại | Không còn consumer, giao thức, dữ liệu cũ hay cấu hình triển khai phụ thuộc đường này |

Một tham số **không được tham chiếu** không có nghĩa là được phép xóa khỏi hàm xuất bản. Một nhánh **không có lượt chạy trong telemetry** cũng không chứng minh nó không thể chạy: có thể chỉ xuất hiện khi khôi phục sự cố, nhập dữ liệu cũ, bật feature flag hoặc gọi từ một consumer hiếm.

### 1.1. "Không dùng" có ít nhất ba nghĩa

1. **Không dùng trong thân hàm:** có thể nhìn thấy qua phân tích tĩnh. Đây là ứng viên, chưa phải kết luận.
2. **Không cần cho quyết định của use case:** cần hiểu nguồn dữ liệu, bất biến và chính sách; một giá trị có thể bị bỏ quên do bug, chứ không phải thừa.
3. **Không thuộc hợp đồng cần giữ:** phải biết ai gọi, cách gọi, thời điểm gọi và yêu cầu tương thích. Đây là điều kiện quan trọng trước khi đổi chữ ký.

Ví dụ, `currency` không được đọc trong hàm tính giá có thể là dấu hiệu cần **bổ sung kiểm tra tiền tệ** thay vì bỏ tham số. Một `requestId` không dùng trực tiếp trong công thức nhưng được yêu cầu để gắn trace ở ranh giới khác cũng có thể cần được giữ.

## 2. Xác định "hợp đồng ngoài phạm vi" trước khi sửa

**Phạm vi refactoring** có thể là một hàm nội bộ, một module, một tính năng hoặc một package. **Bên ngoài phạm vi** là những consumer và hệ thống không được tự ý thay đổi cùng trong đợt sửa này.

Hợp đồng không chỉ gồm tên hàm và kiểu trả về:

| Mặt hợp đồng | Ví dụ phải kiểm tra | Rủi ro khi xóa tham số hoặc nhánh |
| --- | --- | --- |
| **Chữ ký API** | Tên hàm, thứ tự/kiểu/số lượng đối số, tham số tùy chọn và mặc định | Caller cũ không biên dịch hoặc truyền sai vị trí |
| **Hành vi và lỗi** | Giá trị trả về, `throw`, nhánh `null`, thông báo lỗi, trường hợp biên | Caller xử lý lỗi hoặc kết quả khác |
| **Tác dụng phụ** | Ghi DB, log/audit, queue, cache, gọi mạng, số lần/thứ tự gọi | Mất ghi nhận, đổi trạng thái hoặc thứ tự giao dịch |
| **Tương thích runtime** | JavaScript `function.length`, `arguments`, reflection, annotation/decorator | Framework hoặc consumer nhận diện hàm theo chữ ký |
| **Kế thừa/giao diện** | Override, phương thức được gọi đa hình, interface contract | Implementation không còn đáp ứng hợp đồng kỳ vọng |
| **Giao thức và serialization** | JSON field, RPC schema, webhook, event, URL/query parameter | Client bên ngoài hoặc dữ liệu cũ không tương thích |
| **Tương thích triển khai** | Phiên bản thư viện, plugin, cấu hình theo môi trường, feature flag | Một hệ thống chưa nâng cấp bị hỏng |
| **Phi chức năng** | Giới hạn latency, memory, idempotency, phân quyền, quan sát | Đổi đặc tính được consumer/vận hành dựa vào |

Ở một ngôn ngữ hỗ trợ binary interface, còn phải xét **ABI**, linkage và tương thích nhị phân. Trong TypeScript/JavaScript, cần đặc biệt chú ý **API tại runtime**, decorator/metadata, callback convention và code gọi không qua trình kiểm tra kiểu.

### 2.1. Phạm vi thay đổi càng hẹp, nghĩa vụ tương thích càng rõ

Nếu chỉ sửa một **hàm private** với mọi caller nằm trong cùng module, có thể thay chữ ký và cập nhật tất cả caller như một refactoring nội bộ. Nhưng nếu hàm được `export` từ package, được gọi qua reflection hoặc là endpoint được client khác sử dụng, ta phải xem chữ ký đó là **đường biên hợp đồng**.

Không nên kết luận một hàm là private chỉ vì tìm kiếm tĩnh thấy một nơi gọi: consumer có thể nằm ở package khác, plugin, dữ liệu cấu hình hoặc runtime JavaScript không được phân tích cùng.

### 2.2. Tham số không dùng vẫn có thể là một phần giao thức

Ví dụ:

~~~ts
// Hàm được truyền cho một framework hoặc runtime.
function errorHandler(
  error: Error,
  request: RequestLike,
  response: ResponseLike,
  _next: NextLike
): void {
  response.sendError(error.message);
}
~~~

Một số framework nhận diện loại callback dựa trên **số lượng tham số khai báo**. Chẳng hạn middleware xử lý lỗi trong Express 4 có dạng bốn đối số `(err, req, res, next)`, dù `next` không được sử dụng trong thân. Việc xóa `_next` có thể khiến framework không còn coi đây là error handler đúng quy ước.

Các kiểu `RequestLike`, `ResponseLike`, `NextLike` chỉ minh họa cho chữ ký; cần dùng đúng interface của framework thực tế. Không nên dùng quy tắc "xóa tất cả parameter có dấu gạch dưới" đối với callback được đăng ký với thư viện ngoài.

## 3. Ví dụ trước refactoring: một tham số nội bộ thừa, một nhánh không thể chạy

Giả sử một ứng dụng có API tạo **báo giá hiện hành**. Chính sách được xác nhận:

- Khách `vip` được giảm 10% trên tổng dòng hàng;
- Khách `standard` không giảm;
- Tiền tính bằng cent, đơn giá và số lượng là số nguyên không âm; tổng nằm trong miền số an toàn của JavaScript;
- Phép làm tròn thực hiện trên số tiền phải trả sau khi cộng tổng.

API `quotePayableCents(lines, tier, legacyChannel)` được dùng từ nhiều consumer cũ. `legacyChannel` từng tồn tại vì trước kia giá hiển thị khác giữa kênh `web` và `store`. Chính sách mới đã thống nhất giá, nhưng **chưa có quyết định bỏ tham số khỏi API công khai**.

### 3.1. Cấu trúc ban đầu

~~~ts
// quote.ts — trước refactoring
export type Tier = "standard" | "vip";
export type LegacyChannel = "web" | "store";

export type QuoteLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

function calculateInternalPayableCents(
  lines: readonly QuoteLine[],
  tier: Tier,
  _legacyChannel: LegacyChannel
): number {
  const subtotalCents = lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );

  const legacyPricingEnabled = false;
  if (legacyPricingEnabled) {
    // Nhánh này bất khả thi vì cờ là hằng cục bộ false.
    return Math.round(
      subtotalCents * (tier === "vip" ? 0.85 : 1)
    );
  }

  const discountBps = tier === "vip" ? 1_000 : 0;
  return Math.round(
    subtotalCents * (10_000 - discountBps) / 10_000
  );
}

// Chữ ký này vẫn đang được các consumer bên ngoài sử dụng.
export function quotePayableCents(
  lines: readonly QuoteLine[],
  tier: Tier,
  legacyChannel: LegacyChannel
): number {
  return calculateInternalPayableCents(
    lines,
    tier,
    legacyChannel
  );
}
~~~

Có hai ứng viên rõ:

1. **`_legacyChannel`** không được đọc trong `calculateInternalPayableCents`. Cả hai kênh có cùng chính sách trong phiên bản này.
2. **Nhánh `if (legacyPricingEnabled)`** không thể chạy vì cờ được gán trực tiếp `false` và không bị thay đổi; nhánh không chứa tác dụng phụ nào được thực thi.

Nhưng **tham số `legacyChannel` của hàm public không phải ứng viên xóa trong cùng phạm vi**. Dù triển khai hiện không dùng giá trị ấy, consumer cũ vẫn có thể gọi ba đối số; chưa có quyết định tương thích cho phép đổi API.

### 3.2. Mô tả mục tiêu refactoring bằng một câu

> "Đơn giản hóa triển khai tính báo giá nội bộ: loại bỏ tham số kênh không dùng và nhánh chính sách cũ bất khả thi, nhưng giữ nguyên chữ ký public, công thức hiện hành, đầu ra, lỗi và các quan sát mà consumer đã cam kết sử dụng."

Câu này ngăn việc mở rộng nhiệm vụ thành thay chính sách giảm giá, loại bỏ API cũ hay đổi nguồn dữ liệu.

## 4. Sau refactoring: gọn nội bộ, ổn định bên ngoài

Một phương án có phạm vi kiểm soát được:

~~~ts
// quote.ts — sau refactoring
export type Tier = "standard" | "vip";
export type LegacyChannel = "web" | "store";

export type QuoteLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

function calculateInternalPayableCents(
  lines: readonly QuoteLine[],
  tier: Tier
): number {
  const subtotalCents = lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  const discountBps = tier === "vip" ? 1_000 : 0;
  return Math.round(
    subtotalCents * (10_000 - discountBps) / 10_000
  );
}

// Giữ ba tham số cho các consumer của API hiện hành.
export function quotePayableCents(
  lines: readonly QuoteLine[],
  tier: Tier,
  _legacyChannel: LegacyChannel
): number {
  return calculateInternalPayableCents(lines, tier);
}
~~~

Điều đã đổi:

- Hàm **nội bộ** chỉ còn hai tham số thật sự dùng.
- Nhánh dùng biến `legacyPricingEnabled` cố định `false` bị loại bỏ.
- Không cần truyền `legacyChannel` đi qua các tầng nội bộ để rồi không dùng.

Điều được giữ nguyên:

- Hàm public `quotePayableCents` vẫn có **ba tham số bắt buộc**, cùng thứ tự và kiểu trong ví dụ.
- Công thức giảm giá, đơn vị cent, vị trí làm tròn và kết quả ở các nhánh hiện hành không đổi.
- Hai giá trị `web` và `store` tiếp tục được chấp nhận về mặt hợp đồng.
- Mã không tự ý thay quy tắc nghiệp vụ hoặc thêm xác thực đầu vào chưa tồn tại trước đó.

Đặt tiền tố `_legacyChannel` có thể giúp báo hiệu tham số cố ý không dùng và phù hợp với một số quy tắc lint/TypeScript. **Tiền tố không làm tham số biến mất khỏi runtime**, cũng không tự bảo đảm tương thích. Cần kiểm tra cấu hình linter hiện hành; không nên lạm dụng `_unused` để che một lỗi thật.

### 4.1. Vì sao không xóa tham số thứ ba của API public ngay?

Nếu đổi:

~~~ts
// Rủi ro nếu consumer chưa được di chuyển:
export function quotePayableCents(
  lines: readonly QuoteLine[],
  tier: Tier
): number {
  // ...
  return 0; // Chỉ minh họa chữ ký, không phải triển khai.
}
~~~

thì các caller TypeScript đang gọi `quotePayableCents(lines, tier, "web")` có thể bị lỗi kiểm tra kiểu vì đưa thừa đối số. Caller JavaScript dù vẫn có thể truyền thêm đối số, cũng có thể sử dụng `quotePayableCents.length` hoặc cơ chế reflection để đọc số tham số khai báo. Ví dụ placeholder `return 0` ở trên **không phải phương án refactor**, chỉ thể hiện chữ ký dễ gây lỗi tương thích.

Trong JavaScript, `function.length` là số tham số được tính theo quy tắc runtime (chủ yếu các tham số khai báo trước tham số đầu tiên có giá trị mặc định, không gồm phần còn lại `...args`). Trong ví dụ có ba tham số thông thường không mặc định, giữ nguyên chúng cũng giữ `length === 3` ở runtime phù hợp. Không phải mọi API đều cam kết `length`; chỉ thêm test riêng cho nó khi thực sự là phần hợp đồng.

Một chi tiết khác: **các biểu thức đối số được đánh giá ở caller trước khi vào hàm**. Việc hàm không đọc tham số thứ ba không có nghĩa loại bỏ đối số ở điểm gọi luôn vô hại:

~~~ts
const result = quotePayableCents(
  lines,
  "vip",
  chooseChannelAndRecordMetric()
);
~~~

Nếu `chooseChannelAndRecordMetric()` có tác dụng phụ, tự xóa biểu thức thứ ba ở caller sẽ bỏ mất tác dụng phụ đó. Với refactoring này, **chưa sửa caller bên ngoài**. Khi di chuyển API về hai tham số trong một giai đoạn khác, phải xem xét các side effect như vậy.

## 5. Kiểm chứng hợp đồng bằng characterization tests

Trước khi sửa, nên khóa **hành vi hiện có** và liệt kê những consumer cần bảo vệ. Với ví dụ `quote.ts` sau refactor, các test sau cũng áp dụng cho phiên bản trước:

~~~ts
import { describe, expect, it } from "vitest";
import { quotePayableCents } from "./quote";

describe("hợp đồng quotePayableCents", () => {
  it("khách standard trả toàn bộ tổng tiền", () => {
    expect(
      quotePayableCents(
        [{ unitPriceCents: 5_000, quantity: 2 }],
        "standard",
        "web"
      )
    ).toBe(10_000);
  });

  it("VIP giảm 10%, hai kênh cho cùng kết quả", () => {
    const lines = [
      { unitPriceCents: 2_000, quantity: 2 },
      { unitPriceCents: 1_000, quantity: 1 },
    ] as const;

    expect(quotePayableCents(lines, "vip", "web")).toBe(4_500);
    expect(quotePayableCents(lines, "vip", "store")).toBe(4_500);
  });

  it("cách làm tròn và giỏ rỗng không đổi", () => {
    expect(
      quotePayableCents(
        [{ unitPriceCents: 105, quantity: 1 }],
        "vip",
        "web"
      )
    ).toBe(95);
    expect(quotePayableCents([], "vip", "store")).toBe(0);
  });

  it("giữ số tham số khai báo nếu hợp đồng có ràng buộc arity", () => {
    expect(quotePayableCents.length).toBe(3);
  });
});
~~~

**Lưu ý về test cuối:** chỉ cần duy trì phép kiểm tra `length` khi có consumer/framework dùng arity như một phần hợp đồng. Nếu không, không nên biến chi tiết triển khai thành yêu cầu bắt buộc mới.

### 5.1. Test hiện tại khác test đúng nghiệp vụ

**Characterization tests** ghi nhận điều code đang làm. Chúng giúp phát hiện hồi quy khi đổi cấu trúc. Nhưng nếu code đang sai chính sách, test có thể "bảo vệ" bug đó. Vì vậy cần so sánh với **đặc tả đã xác nhận** trước khi đổi công thức hoặc loại bỏ một trường hợp.

Với hệ thống tiền tệ thật, cần test thêm phạm vi số nguyên, dữ liệu sai ở boundary, mã loại tiền, các tình huống hoàn tiền và phiên bản chính sách. Test unit không thay thế contract/integration tests nếu API đi qua network hoặc serialization.

### 5.2. Đừng chỉ đo coverage

Một nhánh không được thực thi trong bộ test không chứng minh đó là dead code. Có thể thiếu test hoặc nhánh chỉ dùng ở lỗi hiếm. Ngược lại, nhánh có test vẫn có thể đã **thực sự lỗi thời** vì test không còn đại diện cho một chức năng được hỗ trợ. Coverage là bằng chứng hỗ trợ, không phải bằng chứng duy nhất.

## 6. Xóa tham số an toàn: bốn tình huống khác nhau

### 6.1. Tham số chỉ dùng nội bộ và tất cả caller được kiểm soát

~~~ts
function normalizeEmail(raw: string, _legacyFlag: boolean): string {
  return raw.trim().toLowerCase();
}

function normalizeCustomerEmail(raw: string): string {
  return normalizeEmail(raw, false);
}
~~~

Nếu `normalizeEmail` là hàm private chỉ có một số caller được kiểm soát, không có reflection hay cơ chế đặc biệt, có thể đổi thành:

~~~ts
function normalizeEmail(raw: string): string {
  return raw.trim().toLowerCase();
}

function normalizeCustomerEmail(raw: string): string {
  return normalizeEmail(raw);
}
~~~

Cần xác nhận thật sự không có cách gọi ngoài phạm vi. Với API công khai, phải giữ wrapper cũ hoặc lên kế hoạch thay đổi tương thích.

### 6.2. Tham số có vẻ thừa nhưng là giá trị dẫn xuất

~~~ts
function createSummary(
  lines: readonly { cents: number; quantity: number }[],
  subtotalCents: number
): Summary {
  // ...
}
~~~

`subtotalCents` có thể được tính từ `lines`. Nhưng trước khi xóa, phải trả lời:

- `subtotalCents` có phải số tiền đã chốt trong hóa đơn lịch sử không?
- Có áp dụng giảm giá, thuế, tỷ giá hoặc quy tắc làm tròn tại thời điểm khác không?
- Tổng có được cache để tránh tính toán tốn kém không?
- Caller có quyền truyền **giá đã được cổng thanh toán xác nhận** không?

Nếu không có bằng chứng, việc xóa `subtotalCents` có thể là **thay đổi hành vi**, không còn là refactoring thuần túy.

### 6.3. Tham số callback, interface hoặc override

~~~ts
interface EventHandler {
  handle(event: DomainEvent, context: HandlerContext): void;
}

class AuditHandler implements EventHandler {
  handle(event: DomainEvent, _context: HandlerContext): void {
    audit(event);
  }
}
~~~

Ở đây `context` là một phần hợp đồng `EventHandler`, dù implementation hiện không dùng. Trong một số trường hợp TypeScript có thể cho phép implementation khai báo ít tham số hơn, nhưng **khả năng gán kiểu không đồng nghĩa mọi caller/runtime framework chấp nhận thay đổi chữ ký**. Đừng dùng việc compiler không báo lỗi làm bằng chứng duy nhất để đổi phương thức của một interface có consumer khác.

Các kiểu và hàm `DomainEvent`, `HandlerContext`, `audit` được dùng để minh họa; cần xác định hợp đồng thực của hệ thống trước khi thay đổi.

### 6.4. Tham số public đã không dùng nhưng chưa thể loại bỏ

Một chiến lược thường an toàn hơn là **giữ API facade** và loại bỏ tham số khỏi các tầng nội bộ. Khi có kế hoạch thay phiên bản:

1. Công bố API mới có chữ ký ngắn và ngữ nghĩa rõ.
2. Giữ API cũ như adapter trong giai đoạn tương thích.
3. Cập nhật consumer có kiểm soát, kiểm tra runtime và test.
4. Nếu hệ thống có cơ chế đo usage, theo dõi những caller còn dùng API cũ.
5. Chỉ loại bỏ API cũ khi chính sách phiên bản và điều kiện deprecation cho phép.

Không thể coi bước cuối là một phần mặc định của refactoring nội bộ. Nó là quyết định quản lý **vòng đời hợp đồng**.

## 7. Xóa nhánh an toàn: vì sao "cùng kết quả" vẫn có thể khác hành vi?

### 7.1. Nhánh không thể chạy vì điều kiện bất biến

~~~ts
function currentFeeCents(amountCents: number): number {
  const useOldPolicy = false;
  if (useOldPolicy) {
    return Math.round(amountCents * 0.04);
  }
  return Math.round(amountCents * 0.05);
}
~~~

Nếu `useOldPolicy` thật sự là một giá trị cục bộ cố định và không có cơ chế thay thế, nhánh dùng 4% không thể chạy. Có thể xóa nhánh sau khi xác nhận nó không thuộc API phiên bản khác, mã sinh hay bản build riêng:

~~~ts
function currentFeeCents(amountCents: number): number {
  return Math.round(amountCents * 0.05);
}
~~~

Tuy nhiên, với `process.env.USE_OLD_POLICY`, remote config, cờ A/B hoặc cờ được thay tại build, ta **không được suy ra bất biến** chỉ từ cấu hình của máy phát triển. Điều kiện phải được kiểm tra trên tất cả môi trường và phiên bản đang hỗ trợ.

### 7.2. Hai nhánh cùng giá trị trả về nhưng điều kiện có tác dụng phụ

~~~ts
function shouldProceed(orderId: string): boolean {
  if (auditAndCheckOrder(orderId)) {
    return true;
  }
  return true;
}
~~~

Tối giản thành `return true` có thể **bỏ mất** lời gọi `auditAndCheckOrder` (ghi audit, đo metric hoặc kiểm tra quyền). Chỉ vì cả hai nhánh trả cùng một giá trị không có nghĩa điều kiện là dư thừa.

Nếu đã xác nhận mọi lời gọi của `auditAndCheckOrder` chỉ có tác dụng ghi audit và cần giữ, có thể tổ chức lại để **giữ đúng lời gọi**:

~~~ts
function shouldProceed(orderId: string): boolean {
  auditAndCheckOrder(orderId);
  return true;
}
~~~

Việc có nên trả `true` bất kể kết quả kiểm tra quyền hay không là một câu hỏi **bảo mật/nghiệp vụ** riêng, không được suy ra từ mục tiêu xóa duplication. Cũng cần lưu ý ngoại lệ có thể ném ra từ lời gọi; bản thứ hai ở trên vẫn ném ngoại lệ nếu `auditAndCheckOrder` ném.

### 7.3. Đổi thứ tự đánh giá có thể đổi ngoại lệ và hành vi

~~~ts
if (isEnabled && readExternalPolicy()) {
  executeNewPolicy();
}
~~~

Nếu xóa `isEnabled` vì "luôn đúng", `readExternalPolicy()` có thể được gọi **thường xuyên hơn** trong những triển khai mà cờ không thực sự luôn đúng. Tương tự, đổi `a && b` thành `b && a` có thể làm khác thứ tự side effect hoặc lỗi.

Trong JavaScript, getters và proxy cũng có thể mang tác dụng phụ. Việc đọc thuộc tính hay gọi hàm trong điều kiện **không mặc nhiên là phép toán thuần**.

### 7.4. Nhánh fallback có thể cần thiết dù không có lượt sử dụng gần đây

Một nhánh xử lý dữ liệu v1, retry khi network timeout hoặc phục hồi từ cache có thể không chạy trong telemetry thời gian ngắn. Trước khi xóa, phải có bằng chứng:

- Consumer, bản ghi hoặc phiên bản cũ đã được di chuyển/loại bỏ;
- Điều kiện cũ không thể xảy ra trong các môi trường còn hỗ trợ;
- Có test mô phỏng lỗi và kế hoạch khôi phục phù hợp;
- Hợp đồng vận hành đã cho phép bỏ fallback.

**Không có lượt chạy** khác với **không thể chạy**.

## 8. Phân biệt xóa mã với sửa bug hoặc đổi chính sách

Giả sử một hàm có nhánh:

~~~ts
function shippingFeeCents(
  subtotalCents: number,
  expedited: boolean
): number {
  if (expedited && subtotalCents > 10_000) {
    return 1_500;
  }
  return 500;
}
~~~

Một developer nghĩ "phí giao nhanh luôn là 1.500, vậy nhánh kiểm tra tổng tiền thừa". Nhưng nếu điều kiện cũ cố ý chỉ áp dụng phí giao nhanh từ ngưỡng, xóa `subtotalCents > 10_000` là **thay đổi nghiệp vụ**.

Phân loại thay đổi:

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Refactoring bảo toàn hành vi** | Có giữ nguyên đầu ra, ngoại lệ, tác dụng phụ và hợp đồng cho miền đã cam kết không? | Xóa cờ cục bộ luôn `false`, bỏ tham số private không dùng |
| **Bug fix** | Có sửa hành vi hiện tại để khớp đặc tả đúng không? | Sửa nhánh giao hàng đã áp sai mức phí |
| **Đổi nghiệp vụ** | Có chủ động thay quy tắc theo yêu cầu mới không? | Bỏ phí giao nhanh cho một nhóm khách |
| **Thay đổi API** | Có đổi điều mà consumer phải truyền hoặc có thể quan sát không? | Xóa tham số thứ ba khỏi hàm public |
| **Dọn mã sinh hoặc tương thích** | Có tác động đến nguồn sinh, dữ liệu cũ hoặc phiên bản khác không? | Xóa adapter v1 sau khi di chuyển consumer |

Có thể thực hiện nhiều loại thay đổi trong một kế hoạch lớn, nhưng nên **tách commit/test và làm rõ loại thay đổi** để dễ review, rollback và xác định nguyên nhân nếu có hồi quy.

## 9. Quy trình chẩn đoán trước khi xóa

~~~mermaid
flowchart TD
    A["Thấy tham số hoặc nhánh có vẻ thừa"] --> B["Xác định phạm vi và hợp đồng cần giữ"]
    B --> C["Tìm mọi caller, callback, cấu hình và môi trường liên quan"]
    C --> D["Kiểm tra dùng dữ liệu, đường chạy, ngoại lệ và side effect"]
    D --> E{"Có bằng chứng chắc chắn không còn tác dụng trong phạm vi?"}
    E -- "Không" --> F["Giữ nguyên, làm rõ yêu cầu và bổ sung test"]
    E -- "Có" --> G{"Bộ phận này thuộc API hoặc giao thức ngoài phạm vi?"}
    G -- "Có" --> H["Giữ facade/hợp đồng; tối giản implementation bên trong"]
    G -- "Không" --> I["Chỉnh chữ ký/nhánh nội bộ và cập nhật caller được kiểm soát"]
    H --> J["Test hành vi, contract và tương thích"]
    I --> J
    J --> K{"Không đổi hành vi cam kết, giảm chi phí bảo trì?"}
    K -- "Có" --> L["Hoàn tất và ghi quyết định"]
    K -- "Không" --> M["Điều chỉnh hoặc hoàn tác; xử lý đổi hành vi riêng"]
~~~

### Bước 1 — Phát biểu một giả thuyết kiểm chứng được

Ví dụ tốt:

> "`legacyChannel` không được đọc trong phần tính giá, hai kênh dùng chung policy từ phiên bản X. Tôi muốn bỏ đối số khỏi helper private nhưng giữ API public ba tham số cho đến khi các consumer hoàn tất migration."

Ví dụ chưa đủ:

> "Linter báo unused nên xóa."

### Bước 2 — Liệt kê bề mặt hợp đồng

Kiểm tra chữ ký API, import/export, override, callback, DI container, route, RPC, serialization, reflection, dữ liệu cũ, feature flag và environment. Đặc biệt hỏi **consumer nào nằm ngoài phạm vi sửa hiện tại**.

### Bước 3 — Xác nhận thực sự "thừa"

Với tham số: tìm mọi chỗ đọc, truyền tiếp, serialize, log, validate và dùng trong decorator hoặc metadata. Với nhánh: kiểm tra điều kiện, hằng số, nguồn cấu hình, tính có thể tới, thứ tự và side effect. Dùng test, lịch sử PR và người sở hữu nghiệp vụ nếu cần.

### Bước 4 — Bảo vệ hành vi quan sát được

Thêm characterization tests trước khi sửa. Kiểm tra đầu vào bình thường, ca biên, ngoại lệ, tác dụng phụ và thứ tự gọi. Với public API, thêm contract tests hoặc kiểm tra tương thích theo ngôn ngữ/client liên quan. Với đường nóng hiệu năng, benchmark trên tải đại diện nếu việc xóa/thay đổi có thể tác động.

### Bước 5 — Refactor theo phạm vi nhỏ nhất

Ưu tiên xóa **ở tầng nội bộ** mà mình kiểm soát, giữ wrapper public nếu cần. Xóa nhánh bất khả thi sau khi chứng minh điều kiện không có tác dụng và không còn cấu hình thực nào cần nhánh đó. Không nhân cơ hội đổi tên công khai, sửa policy hoặc chuẩn hóa lỗi trong cùng thay đổi.

### Bước 6 — Đối chiếu trước/sau

Test toàn bộ consumer có liên quan; so sánh output, lỗi, log/audit, DB writes, thông điệp gửi và thứ tự quan sát. Kiểm tra các import, serialization schema, public declarations và giao diện sinh ra nếu có. Review lại liệu số file và điểm sửa thực sự giảm, hay chỉ chuyển gánh nặng sang một wrapper khác.

## 10. Công cụ và chỉ số: hỗ trợ tìm ứng viên, không tự chứng minh an toàn

| Công cụ/chỉ số | Có thể hỗ trợ | Không chứng minh được |
| --- | --- | --- |
| **Unused parameter/variable warnings** | Chỉ ra biến và tham số không được đọc tĩnh | Không biết hợp đồng callback, reflection, external consumer |
| **Dead-code / unreachable-code analysis** | Phát hiện nhánh bất khả thi trong mô hình phân tích | Không nắm mọi cấu hình build, feature flag và code tải động |
| **Call hierarchy / reference search** | Tìm caller và điểm truyền đối số | Có thể bỏ sót reflection, JS động, plugin hoặc package khác |
| **Coverage** | Cho biết nhánh nào chạy trong tập test | Không chứng minh nhánh không thể chạy ở production |
| **Logs, tracing, usage telemetry** | Xem đường chạy và consumer đã quan sát | Không chứng minh không tồn tại lượt gọi hiếm hoặc môi trường khác |
| **Code churn / PR history** | Xác định lúc tham số/nhánh trở nên lỗi thời và ai còn duy trì | Commit message không thay thế hợp đồng chính thức |
| **Contract/integration tests** | Xác minh API, giao thức và tác dụng phụ | Coverage chưa chắc đầy đủ mọi consumer và phiên bản |
| **Benchmark/profiler** | Kiểm tra ảnh hưởng lên thời gian, CPU, bộ nhớ | Không đo được mức rõ ràng về trách nhiệm và khả năng bảo trì |

Một nhánh **không được thực thi trong bộ test hiện tại** chỉ cho thấy thiếu bằng chứng hoạt động, không phải bằng chứng an toàn để xóa. Tương tự, build thành công sau khi xóa một tham số không bảo đảm ứng dụng JavaScript bên ngoài, API qua mạng hay plugin vẫn chạy.

## 11. Khi nào không nên xóa ngay?

### 11.1. Không chắc tham số có phải một phần của hợp đồng framework

Các callback xử lý lỗi, hook, serializer, event handler, decorator và phương thức override có thể dùng chữ ký để nhận diện hoặc cung cấp dữ liệu. Giữ tham số và ghi rõ lý do; chỉ giảm nó khi đã kiểm chứng với framework và những consumer thực tế.

### 11.2. Nhánh được điều khiển bởi feature flag hoặc rollout

Một cờ `false` trên môi trường local có thể là `true` ở staging, tenant khác hoặc phiên bản chưa nâng cấp. Cần xác nhận trạng thái trên tất cả nơi triển khai và kế hoạch rollback. Không xóa chỉ vì tài khoản hiện tại chưa kích hoạt.

### 11.3. Đường xử lý lỗi chỉ dùng khi sự cố hiếm

Fallback khi database không phản hồi, idempotency check, code khôi phục dữ liệu hoặc đường bù trừ giao dịch có thể không có traffic trong thời gian đo. Chúng có thể cực kỳ quan trọng vào ngày xảy ra sự cố.

### 11.4. Một giá trị là snapshot lịch sử hoặc quyết định đã chốt

Số tiền hóa đơn đã thanh toán, tỷ giá áp dụng, chính sách thuế theo phiên bản hoặc địa chỉ giao hàng đã chốt không nên được xóa khỏi hợp đồng chỉ vì hiện tại có thể "tính lại". Thời điểm và nguồn chân lý quyết định ý nghĩa.

### 11.5. Mã sinh hoặc hợp đồng phải giữ để tương thích

File được sinh tự động từ schema có thể chứa tham số chưa dùng ở một implementation nhưng cần cho generator hoặc giao thức. Hãy sửa nguồn sinh nếu có lý do, không chỉnh output có nguy cơ bị ghi đè. API v1 và v2 có thể cần giữ các nhánh riêng cho đến khi hết vòng đời tương thích.

## 12. Liên hệ với các code smell trong thiết kế

| Smell | Vì sao tham số/nhánh thừa có thể liên quan? | Refactoring cần suy xét |
| --- | --- | --- |
| **Long Method** | Nhiều nhánh lỗi thời và điều kiện lồng làm người đọc khó thấy luồng hiện hành | Xóa nhánh thật sự không tới; sau đó cân nhắc Extract Function |
| **Large Class** | Lớp giữ nhiều trạng thái và cờ vì các trách nhiệm từng được gom chung | Xác định chủ sở hữu trước khi loại bỏ trường, tham số hay Extract Class |
| **Duplicate Code** | Hai đường cũ/mới cùng thực hiện một chính sách sau khi rollout kết thúc | Chỉ gộp khi cùng ngữ nghĩa và không còn hợp đồng phiên bản độc lập |
| **Feature Envy** | Hàm nhận nhiều trường dữ liệu từ đối tượng khác, một số không dùng | Cân nhắc Move Method hoặc parameter object, tránh giấu phụ thuộc |
| **Shotgun Surgery** | Một chữ ký thừa được truyền qua nhiều tầng, mỗi lần đổi phải sửa hàng loạt caller | Dừng việc truyền tiếp bên trong, giữ adapter ở boundary nếu cần |
| **Dead/Redundant Code** | Tham số, nhánh, phương thức hoặc fallback không còn giá trị | Chứng minh không ảnh hưởng contract, lỗi và side effect trước khi xóa |

**Xóa thứ thừa có thể giảm chi phí bảo trì, nhưng cũng có thể làm lộ ranh giới sai.** Nếu nhiều lớp phải chuyển tiếp `legacyChannel` chỉ vì một API công khai, hướng giải quyết có thể là giữ tham số tại facade và không đẩy nó sâu vào core. Nếu hầu hết tham số được lấy từ một đối tượng miền nghiệp vụ, có thể cần **Preserve Whole Object** hoặc chuyển trách nhiệm về đúng chủ sở hữu; không chỉ xóa từng tham số theo cảnh báo.

## 13. Bài tập tình huống

### Tình huống A — Tham số `unused` ở callback

Một handler của framework có chữ ký bốn đối số. Tham số cuối không được đọc; linter đề nghị xóa.

**Câu hỏi:** chỉ vì không dùng có được xóa không?

**Gợi ý:** chưa. Xác định framework có dùng arity hoặc chữ ký để nhận diện handler không; kiểm tra runtime contract và test tích hợp. Nếu tham số phải giữ, đổi tên thành `_next` nếu phù hợp quy ước và cấu hình lint, không làm mất vị trí của nó.

### Tình huống B — Nhánh `if (featureFlag)` không chạy ba tháng

Team thấy một nhánh không có lượt chạy trong telemetry, định xóa để giảm code.

**Gợi ý:** kiểm tra phạm vi telemetry, tenant, vùng, bản build, cờ rollout, điều kiện rollback và phiên bản consumer. Không có lượt chạy **không đủ** để chứng minh nhánh bất khả thi. Nếu đã có quyết định kết thúc rollout, viết test hợp đồng và xóa có kiểm soát.

### Tình huống C — Hàm nhận `lines` và `chargedCents`

Một developer muốn xóa `chargedCents` vì có thể tính tổng từ `lines`. Hàm được dùng để hiển thị hóa đơn phát hành năm trước.

**Gợi ý:** `chargedCents` có thể là snapshot authoritative. Tính lại bằng quy tắc hiện hành sẽ làm sai lịch sử. Trước khi loại bỏ, phân biệt API tính báo giá với API xem giao dịch đã chốt; nếu cần, tạo hai hợp đồng riêng.

### Tình huống D — Hai nhánh cùng `return true`

~~~ts
if (securityAuditAndCheck(user)) {
  return true;
}
return true;
~~~

**Gợi ý:** không được xóa biểu thức điều kiện chỉ vì cùng trả `true`; nó có thể ghi audit, kiểm tra quyền hoặc ném ngoại lệ. Phân tích chính sách bảo mật trước: nếu phải từ chối quyền thì code hiện tại có thể đang có bug, cần một thay đổi riêng với test, không phải chỉ dọn duplication.

### Tình huống E — API v1 có tham số không còn dùng

Thư viện công khai hỗ trợ `createReport(input, legacyFormat)`, nhưng implementation hiện trả cùng một định dạng cho mọi giá trị. Một package khác vẫn compile với chữ ký hai tham số; có cả consumer JavaScript.

**Gợi ý:** giữ wrapper hai tham số và trích phép tạo báo cáo thực sự về helper ít đối số hơn. Muốn bỏ `legacyFormat`, cần đánh giá chính sách phiên bản, consumer JavaScript, hợp đồng runtime và kế hoạch di chuyển.

### Tình huống F — Xóa nhánh sau `return`

~~~ts
function computeStatus(): string {
  return "ready";
  // console.log("status checked");
}
~~~

**Gợi ý:** đây là một comment, không phải câu lệnh chạy; có thể bỏ nếu không chứa tri thức cần giữ. Nếu có câu lệnh thực sự nằm sau `return` vô điều kiện, nó là ứng viên mã không thể tới theo cấu trúc hiện tại. Tuy nhiên vẫn cần xem lịch sử, ý nghĩa code bị bỏ quên và test trước khi quyết định chỉ xóa hay phải khôi phục một hành vi bị mất.

## 14. Checklist trước khi xóa tham số hoặc nhánh

- [ ] Đã nêu rõ **phạm vi refactoring** và consumer nào nằm ngoài phạm vi.
- [ ] Đã phân biệt tham số **không được đọc**, dữ liệu **dẫn xuất** và tham số **thuộc hợp đồng**.
- [ ] Đã kiểm tra callback convention, reflection, decorators, interface, override và runtime arity nếu liên quan.
- [ ] Đã xem mọi nguồn cấu hình, feature flag, phiên bản và môi trường trước khi gọi một nhánh là bất khả thi.
- [ ] Đã xác minh biểu thức điều kiện, lời gọi và initializer có **tác dụng phụ, lỗi hoặc thứ tự quan sát** cần giữ không.
- [ ] Đã kiểm tra snapshot lịch sử, dữ liệu cũ, mã sinh và hợp đồng giao thức.
- [ ] Đã có characterization tests cho đầu ra, ngoại lệ, tác dụng phụ và các trường hợp biên.
- [ ] Đã dùng contract/integration tests khi sửa gần API, persistence, SDK hoặc framework.
- [ ] Đã chọn phương án nhỏ nhất: xóa nội bộ, giữ facade public hoặc lên kế hoạch thay phiên bản riêng.
- [ ] Đã tách **refactoring bảo toàn hành vi** khỏi bug fix và thay đổi nghiệp vụ.
- [ ] Đã xác minh sau sửa code rõ hơn và phạm vi thay đổi nhỏ hơn, thay vì chỉ giảm số dòng.

### Ghi nhớ

**Mã trông không được dùng chưa chắc được phép xóa; và một nhánh cùng kết quả chưa chắc cùng hành vi.** Khi loại bỏ tham số hoặc nhánh thừa, hãy chứng minh nó không còn tác dụng trong phạm vi được kiểm soát, xác định hợp đồng mà consumer bên ngoài đang dựa vào, bảo vệ bằng test rồi refactor từng bước. Một giải pháp thường hiệu quả là **giữ chữ ký tại ranh giới tương thích nhưng làm gọn triển khai bên trong**. Mục tiêu là giảm nợ kỹ thuật mà không tạo ra thay đổi ngầm đối với API, hành vi hay quy tắc vận hành.
