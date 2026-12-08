# Phân biệt dữ liệu tùy chọn hợp lệ với trạng thái chỉ phục vụ một thao tác

## Mục tiêu bài học

Trong chương **Trường tạm thời (Temporary Field)**, một code smell xuất hiện khi một đối tượng giữ các trường **chỉ có ý nghĩa trong một đoạn ngắn của quá trình xử lý**, chẳng hạn biến trung gian của phép tính, nhưng lại để chúng tồn tại trong trạng thái của đối tượng. Phần lớn thời gian các trường đó rỗng, chưa được khởi tạo hoặc chứa kết quả của lần gọi trước. Người đọc phải hiểu thêm “khi nào trường này được dùng” và “ai đã gán nó” trước khi tin vào kết quả của một method.

Tuy nhiên, **không phải trường nào có thể `null` hoặc `undefined` cũng là Temporary Field**. Một số dữ liệu chỉ xuất hiện sau khi nghiệp vụ bước sang một trạng thái nhất định: mã vận đơn sau khi giao cho đơn vị vận chuyển, thời điểm xác nhận sau khi ghi danh thành công, hoặc lý do hủy chỉ khi đơn bị hủy. Những trường đó có thể là thành phần hợp lệ của **mô hình trạng thái theo vòng đời**.

Bài học này tập trung vào khả năng **phân biệt dữ liệu tùy chọn hợp lệ với trạng thái chỉ phục vụ một thao tác**, trong bối cảnh học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery. Đích đến là phát hiện rủi ro về quyền sở hữu trạng thái, kiểm chứng bằng luồng gọi, test và chỉ số, rồi chọn refactoring phù hợp thay vì máy móc xóa mọi trường nullable.

Sau bài học, bạn có thể:

- Phân biệt **optional business state**, **intermediate computation state**, **cache có chủ đích** và **state của quy trình đang diễn ra**.
- Tìm những trường chỉ được ghi/đọc trong một thao tác, bị để lại sau khi thao tác kết thúc hoặc phụ thuộc thứ tự gọi method.
- Giải thích vì sao Temporary Field có thể tạo **invariant mơ hồ, state không hợp lệ, lỗi tái sử dụng instance và lỗi xen kẽ bất đồng bộ**.
- Chọn giữa **biến cục bộ**, **Extract Function**, **Introduce Parameter Object**, **Extract Class/Method Object**, state machine hay giữ nguyên field vì lý do nghiệp vụ.
- Viết test cho trạng thái trước/sau thao tác, lặp lời gọi, lỗi giữa chừng, đồng thời và tương thích persistence/serialization.
- Đưa ra quyết định bằng **bằng chứng về lifecycle và ownership**, không chỉ dựa vào số trường hoặc tỷ lệ `null`.

## 1. Temporary Field là gì?

Hãy hình dung một lớp tính báo giá có ba field:

```ts
class QuoteCalculator {
  private workingBaseFeeVnd: number | null = null;
  private workingDiscountVnd: number | null = null;
  private workingTotalVnd: number | null = null;

  // Các method tính toán sẽ gán ba trường này khi cần.
}
```

Tên `working...` gợi ý ba giá trị chỉ tồn tại trong **một lần tính báo giá**. Nếu instance còn tồn tại sau lần tính ấy, chúng vẫn giữ giá trị cũ trừ khi được đặt lại. Nếu một lần tính khác bắt đầu, các field được ghi đè. Nếu một method được gọi trước khi tính, giá trị có thể là `null`.

Đây là **ứng viên Temporary Field** khi các điều kiện sau cùng đúng:

1. Field **không phải trạng thái nghiệp vụ lâu dài** mà đối tượng cần sở hữu.
2. Giá trị chỉ cần trong **một phép toán hoặc workflow ngắn**.
3. Bên ngoài phép toán ấy, field thường không có ý nghĩa hoặc không nên được đọc.
4. Các method phải ngầm dựa vào **thứ tự khởi tạo, tính toán và dọn dẹp**.
5. Việc giữ nó trên object làm tăng sự phụ thuộc và khả năng tạo trạng thái sai.

Không phải tất cả dấu hiệu đều bắt buộc xuất hiện. Ví dụ, một field chỉ được set trong constructor rồi dùng qua nhiều method có thể rất hợp lý nếu instance **đại diện chính phép tính đó**, thay vì một service tồn tại lâu.

### Phân biệt với các loại dữ liệu gần giống

| Loại dữ liệu | Ví dụ | Vai trò | Kết luận sơ bộ |
| --- | --- | --- | --- |
| **Temporary Field đáng nghi** | `workingDiscountVnd` chỉ dùng khi `calculateQuote()` chạy | Biến trung gian của một thao tác | Cân nhắc biến cục bộ hoặc context theo lời gọi |
| **Optional business field** | `trackingNumber` chưa có trước khi gửi hàng | Dữ liệu thuộc vòng đời đơn giao hàng | Có thể hợp lệ |
| **Conditional domain state** | `confirmedAtUtcMs` chỉ xuất hiện sau khi xác nhận | Bất biến theo trạng thái nghiệp vụ | Có thể hợp lệ, cần bảo vệ transition |
| **Cache được quản lý** | `cachedRates` kèm version/TTL | Tối ưu tính toán hoặc I/O | Có thể hợp lệ nếu có ownership/invalidation |
| **State của đối tượng chuyên xử lý một lần** | `Tokenizer.position` trong một lần phân tích | Trạng thái của chính phiên xử lý | Có thể hợp lệ nếu lifecycle rõ |
| **Giá trị được tính khi cần** | `totalVnd` từ các item hiện có | Dữ liệu dẫn xuất | Có thể dùng getter/pure function nếu phù hợp |

**Tiêu chí then chốt:** Giá trị đó có **là một phần ý nghĩa và vòng đời của object** không, hay chỉ là **bộ nhớ tạm của một method** được đặt lên object vì tiện triển khai?

## 2. Vì sao trường nullable không mặc định là code smell?

Một đơn giao hàng có thể tồn tại trước khi nhận mã vận đơn:

```ts
type Delivery = Readonly<{
  id: string;
  status: "CREATED" | "SHIPPED";
  trackingNumber: string | null;
}>;
```

Trong trạng thái `CREATED`, `trackingNumber = null` là điều bình thường. Sau khi đơn được bàn giao, mã vận đơn có thể xuất hiện và cần được lưu, hiển thị, truy vấn hoặc dùng để tra cứu.

**Trường này không phải biến trung gian của một hàm**, mà là một dữ kiện có ý nghĩa trong vòng đời giao hàng. Vấn đề thật sự cần phân tích là **bất biến giữa `status` và `trackingNumber`**.

Ví dụ, nếu nghiệp vụ yêu cầu:

- `CREATED`: chưa có tracking number.
- `SHIPPED`: phải có tracking number không rỗng.

Có thể biểu diễn bằng **discriminated union**:

```ts
type DeliveryState =
  | Readonly<{
      status: "CREATED";
      trackingNumber: null;
    }>
  | Readonly<{
      status: "SHIPPED";
      trackingNumber: string;
      shippedAtUtcMs: number;
    }>;
```

Điều này giúp TypeScript biểu diễn hai trạng thái hợp lệ. Nhưng **kiểu tĩnh không thay thế runtime validation** cho dữ liệu đến từ database, JSON hoặc hệ thống khác; hơn nữa, `string` vẫn cho phép chuỗi rỗng nếu không có bước kiểm tra thích hợp.

### Ba câu hỏi đánh giá optional field

1. **Thiếu giá trị có ý nghĩa nghiệp vụ không?** Ví dụ đơn chưa gửi thì chưa có tracking.
2. **Giá trị có được dùng ngoài một thao tác không?** Ví dụ được lưu vào DB, xuất API và dùng để truy vết.
3. **Có ranh giới trạng thái nào xác định khi phải có giá trị không?** Ví dụ chuyển sang `SHIPPED` bắt buộc có tracking hợp lệ.

Nếu câu trả lời cho thấy field gắn với **lifecycle nghiệp vụ**, chưa có lý do gọi nó là Temporary Field chỉ vì nó nullable.

## 3. Ma trận chẩn đoán: “Tạm thời” ở nghĩa nào?

Trong code review, từ “tạm thời” có thể nói về **ít nhất ba loại thời gian**:

| Loại | Ví dụ | Tính hợp lệ phụ thuộc vào |
| --- | --- | --- |
| **Tạm trong một phép tính** | Subtotal, discount, fee tính trong `previewQuote()` | Có thật sự cần tồn tại sau method không? |
| **Tạm trong một workflow có nhiều bước** | Upload chưa hoàn tất, transaction đang xử lý | Workflow có được mô hình hóa là một thực thể/operation riêng với trạng thái hợp lệ không? |
| **Tùy chọn trong vòng đời nghiệp vụ** | `approvedAt`, `cancelledReason` | Trạng thái hiện tại và quy tắc chuyển trạng thái có rõ không? |

Không nên trộn ba loại này. Một workflow lâu dài có thể phải lưu tiến độ để khôi phục sau lỗi hoặc restart. Nếu xóa field vì “nó chỉ dùng trong lúc xử lý”, hệ thống có thể mất khả năng resume, retry hoặc audit.

Một tín hiệu tốt hơn là hỏi: **“Giá trị đang tồn tại bao lâu, ai dùng nó, và nếu object được gọi lại hoặc mất nguồn dữ liệu ban đầu thì nó còn ý nghĩa gì?”**

## 4. Ví dụ xuyên suốt: báo giá khóa học giữ state tạm trên service

Giả sử nền tảng học trực tuyến có một service tạo bản xem trước học phí:

- Khóa học có học phí gốc tính bằng VND nguyên.
- Học viên `PREMIUM` được giảm **10%** trong ví dụ.
- Học viên `STANDARD` không được giảm.
- Phần giảm được làm tròn bằng `Math.round` theo chính sách giả định.
- Service phải ghi nhận việc người dùng yêu cầu xem trước báo giá bằng một thao tác bất đồng bộ.

Các quy tắc trên chỉ để minh họa code smell; chúng **không phải chính sách học phí chuẩn**. Đầu vào được giả định đã kiểm tra ở biên.

### 4.1. Thiết kế có trường tạm

```ts
type MembershipTier = "STANDARD" | "PREMIUM";

type QuoteInput = Readonly<{
  courseFeeVnd: number;
  membershipTier: MembershipTier;
}>;

type Quote = Readonly<{
  baseFeeVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

interface QuoteAudit {
  recordRequest(courseFeeVnd: number): Promise<void>;
}

class CourseQuoteService {
  private workingBaseFeeVnd: number | null = null;
  private workingDiscountVnd: number | null = null;

  constructor(private readonly audit: QuoteAudit) {}

  async preview(input: QuoteInput): Promise<Quote> {
    this.workingBaseFeeVnd = input.courseFeeVnd;
    this.workingDiscountVnd =
      input.membershipTier === "PREMIUM"
        ? Math.round(input.courseFeeVnd * 0.10)
        : 0;

    await this.audit.recordRequest(input.courseFeeVnd);

    if (
      this.workingBaseFeeVnd === null
      || this.workingDiscountVnd === null
    ) {
      throw new Error("QUOTE_NOT_READY");
    }

    return {
      baseFeeVnd: this.workingBaseFeeVnd,
      discountVnd: this.workingDiscountVnd,
      totalVnd:
        this.workingBaseFeeVnd - this.workingDiscountVnd
    };
  }
}
```

Giả sử `CourseQuoteService` được đăng ký như **singleton** hoặc một instance được tái sử dụng giữa nhiều lời gọi. Vậy:

- Hai field `working...` là trạng thái **chung của instance**, không còn riêng cho `preview()`.
- Sau khi preview thành công, chúng vẫn giữ giá trị lần cuối.
- Nếu `recordRequest()` lỗi, object vẫn giữ state vừa ghi dở.
- Khi hai request cùng gọi `preview()` và xen kẽ tại `await`, lần gọi sau có thể ghi đè dữ liệu của lần trước.
- Các kiểm tra `null` đang giải quyết trạng thái phát sinh do **cách tổ chức code**, chứ không phải trạng thái nghiệp vụ có tên.

Điểm đáng chú ý: nếu service được tạo **mới cho mỗi lần preview**, khả năng các request làm hỏng nhau giảm đi, nhưng hai field vẫn có thể là một dạng trạng thái trung gian không cần thiết. **Scope và lifecycle quyết định mức độ rủi ro.**

### 4.2. Lịch xen kẽ gây lỗi

Giả sử A yêu cầu báo giá 100.000 VND, hạng PREMIUM; B yêu cầu 200.000 VND, hạng STANDARD.

| Thời điểm | Request A | Request B | Field của service |
| --- | --- | --- | --- |
| t1 | Ghi base = 100.000, discount = 10.000 | — | A |
| t2 | Chờ `audit.recordRequest` | — | A |
| t3 | — | Ghi base = 200.000, discount = 0 | B |
| t4 | — | Chờ audit | B |
| t5 | Audit A xong, đọc field chung | Vẫn chờ | **B** |
| t6 | A nhận quote sai: 200.000 VND | — | B |

Vì JavaScript thực thi async có thể **xen kẽ qua `await`**, không cần hai luồng CPU sửa cùng một biến đồng thời mới xuất hiện lỗi. Những giá trị trên object bị thay đổi trong khi một lời gọi đang tạm dừng.

```mermaid
sequenceDiagram
    participant A as Preview A (PREMIUM)
    participant S as Shared CourseQuoteService
    participant B as Preview B (STANDARD)
    A->>S: Ghi 100.000 / 10.000
    A-->>A: await audit(A)
    B->>S: Ghi 200.000 / 0
    B-->>B: await audit(B)
    A->>S: Đọc working fields
    S-->>A: 200.000 / 0 (sai)
```

**Lỗi cốt lõi không phải field nullable.** Lỗi là **bộ nhớ tạm của từng phép tính nằm trên đối tượng dùng chung**.

## 5. Cách sửa nhỏ nhất: dùng biến cục bộ theo lời gọi

Nếu giá trị chỉ tồn tại để tạo quote trong một lần `preview`, không cần lưu vào instance:

```ts
class CourseQuoteService {
  constructor(private readonly audit: QuoteAudit) {}

  async preview(input: QuoteInput): Promise<Quote> {
    const baseFeeVnd = input.courseFeeVnd;
    const discountVnd =
      input.membershipTier === "PREMIUM"
        ? Math.round(baseFeeVnd * 0.10)
        : 0;

    await this.audit.recordRequest(baseFeeVnd);

    return {
      baseFeeVnd,
      discountVnd,
      totalVnd: baseFeeVnd - discountVnd
    };
  }
}
```

Ở đây, `baseFeeVnd` và `discountVnd` là **biến cục bộ của từng lần gọi**. Khi request B bắt đầu, nó không thể ghi đè hai biến cục bộ của request A. Chúng vẫn tồn tại qua `await` trong phạm vi lời gọi đang xử lý, nhưng không bị chia sẻ qua field của singleton.

### So sánh trước/sau

| Tiêu chí | Field tạm trên service | Biến cục bộ |
| --- | --- | --- |
| Phạm vi dữ liệu | Sống cùng instance | Sống cùng lời gọi |
| Bị lần gọi khác ghi đè | Có thể xảy ra | Không qua các biến này |
| Có trạng thái “chưa tính” trên object | Có | Không |
| Có cần reset `null` giữa các lần gọi | Có thể | Không |
| Dữ liệu tính trung gian bị lộ cho các method khác | Có thể | Không |
| Khả năng test phép tính riêng | Cần qua service, trừ khi tách hàm | Có thể tách hàm thuần túy |
| Lưu ý còn lại | Concurrency, state cũ, lỗi một phần | Vẫn phải xét đầu vào mutable và side effect thực tế |

Bản sửa giữ nguyên thứ tự **tính phí trước → ghi audit → trả quote** theo ví dụ. Nhưng nếu hệ thống hiện có một method khác đọc `workingDiscountVnd` như một phần của hợp đồng, việc xóa field sẽ ảnh hưởng method ấy. **Trước khi xóa, phải tìm tất cả readers/writers và xác nhận trách nhiệm thực tế.**

## 6. Có thể tách thêm hàm thuần túy nếu logic lớn

Khi phép tính tăng độ phức tạp, **Extract Function** có thể giúp đặt tên quy tắc mà vẫn không cần trường tạm.

```ts
function calculateCourseQuote(input: QuoteInput): Quote {
  const baseFeeVnd = input.courseFeeVnd;
  const discountVnd =
    input.membershipTier === "PREMIUM"
      ? Math.round(baseFeeVnd * 0.10)
      : 0;

  return {
    baseFeeVnd,
    discountVnd,
    totalVnd: baseFeeVnd - discountVnd
  };
}

class CourseQuoteService {
  constructor(private readonly audit: QuoteAudit) {}

  async preview(input: QuoteInput): Promise<Quote> {
    const quote = calculateCourseQuote(input);
    await this.audit.recordRequest(input.courseFeeVnd);
    return quote;
  }
}
```

Hàm `calculateCourseQuote` không biết audit, DB hay instance; nó nhận đúng dữ liệu và trả kết quả. Nếu đơn vị tiền, rounding, ngày hiệu lực hoặc version chính sách phức tạp hơn, hãy biểu diễn chúng trong hợp đồng input/policy phù hợp.

**Không nhất thiết tách hàm chỉ vì có hai biến local.** Khi logic rất nhỏ, `preview` dùng local trực tiếp có thể rõ ràng hơn. `Extract Function` hữu ích khi một phần có trách nhiệm riêng, được dùng lại hợp lệ hoặc cần test chuyên biệt.

### Ranh giới refactoring và thay đổi nghiệp vụ

Nếu mã cũ chấp nhận `courseFeeVnd = -1`, bổ sung validation từ chối số âm là **thay đổi hành vi**, dù validation mới là điều đúng về nghiệp vụ. Hãy khóa hành vi hiện tại, xác nhận yêu cầu rồi tách quyết định sửa validation khỏi thao tác đổi chỗ lưu dữ liệu.

## 7. Test điều kiện chạy xen kẽ và lặp lời gọi

Một test chạy một request sẽ khó phát hiện lỗi trường tạm. Cần tạo **hai lời gọi cùng dùng một service** và chủ động điều khiển lúc audit hoàn tất.

### 7.1. Test mô phỏng xen kẽ

```ts
// Pseudocode phong cách Jest/Vitest.
function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>(r => {
    resolve = r;
  });
  return { promise, resolve };
}

test("hai preview không ghi đè dữ liệu của nhau", async () => {
  const auditA = deferred();
  const auditB = deferred();
  let calls = 0;

  const audit: QuoteAudit = {
    recordRequest() {
      calls++;
      return calls === 1 ? auditA.promise : auditB.promise;
    }
  };
  const service = new CourseQuoteService(audit);

  const resultA = service.preview({
    courseFeeVnd: 100_000,
    membershipTier: "PREMIUM"
  });
  const resultB = service.preview({
    courseFeeVnd: 200_000,
    membershipTier: "STANDARD"
  });

  auditA.resolve();
  const quoteA = await resultA;
  auditB.resolve();
  const quoteB = await resultB;

  expect(quoteA).toEqual({
    baseFeeVnd: 100_000,
    discountVnd: 10_000,
    totalVnd: 90_000
  });
  expect(quoteB).toEqual({
    baseFeeVnd: 200_000,
    discountVnd: 0,
    totalVnd: 200_000
  });
});
```

Test này được viết cho **phiên bản service nhận state cục bộ** ở mục 5. Nếu chạy với phiên bản giữ field tạm ở mục 4, request A có thể trả quote của B và test thất bại. Không gọi các dịch vụ audit hoặc thanh toán thật trong unit test này; chúng đã được thay bằng fake có thể điều khiển.

Test còn cần những tình huống khác nếu contract yêu cầu:

- Preview hai lần **tuần tự** với input khác nhau, đảm bảo không còn giá trị cũ.
- B hoàn thành audit **trước** A, rồi đảo thứ tự.
- Audit A **từ chối Promise**; preview B vẫn tính đúng, không bị state còn sót từ A.
- Các input ở ranh giới rounding và giá trị lớn hợp lệ.
- Nếu service được đăng ký singleton, test đúng scope đó thay vì luôn tạo instance mới trong mỗi lời gọi.
- Nếu các component khác phụ thuộc vào quote, kiểm tra **hợp đồng trả kết quả** và đường tích hợp.

### 7.2. Không đánh giá chỉ bằng test pass

Nếu test trước refactoring luôn dựng một instance mới cho mỗi request, nó có thể **che mất rủi ro** mà runtime thực gặp. Khi viết test, hãy mô phỏng đúng lifecycle của đối tượng trong hệ thống: singleton, per-request, per-session hay per-operation.

## 8. Cần xem cả nơi đọc/ghi field và thời điểm tồn tại

Một ma trận đơn giản giúp phân tích ứng viên Temporary Field:

| Field ứng viên | Ghi ở đâu? | Đọc ở đâu? | Có ý nghĩa sau thao tác? | Giả thuyết |
| --- | --- | --- | --- | --- |
| `workingBaseFeeVnd` | `preview()` | `preview()` sau `await` | Không | Biến cục bộ |
| `workingDiscountVnd` | `preview()` | `preview()` sau `await` | Không | Biến cục bộ |
| `quoteStatus` | Nhiều bước của một job có thể resume | API theo dõi tiến độ | Có | Trạng thái workflow hợp lệ |
| `confirmedAtUtcMs` | Khi ghi danh được xác nhận | Báo cáo, API, audit | Có | Dữ liệu vòng đời |
| `cachedPolicyVersion` | Khi tải policy | Nhiều lần tính theo version | Có thể | Cache có chủ đích nếu quy tắc rõ |
| `lastErrorMessage` | Khi xử lý lỗi | Giao diện trạng thái hay chỉ log? | Chưa rõ | Cần xác minh |

Dùng **Find References**, tìm assignments, getter, serialization, ORM mapping, các method gọi lẫn nhau và event handler. Phân biệt:

- Field được đọc **ngay trong cùng method**.
- Field được đọc **sau khi method khác đã chạy**, có tiền điều kiện ngầm.
- Field được đọc **ở request khác hoặc trong thời gian dài**, tức đã thành state chung.
- Field được đưa vào **JSON, DB, event** hay không. Nếu có, chưa chắc nó chỉ là biến tạm nội bộ.

Một field có thể được đọc trong nhiều method và vẫn là Temporary Field nếu các method đó chỉ là **những bước triển khai cùng một phép toán**. Ngược lại, field chỉ được đọc một method cũng có thể là dữ liệu nghiệp vụ hợp lệ nếu giá trị đó cần được lưu và tra cứu về sau.

## 9. Dấu hiệu “phải gọi method A trước method B”

Một code smell liên quan Temporary Field là **temporal coupling**: method B chỉ chạy đúng nếu method A đã thiết lập một nhóm field trung gian.

```ts
class EnrollmentFeeBuilder {
  private currentSubtotalVnd: number | null = null;

  prepare(subtotalVnd: number): void {
    this.currentSubtotalVnd = subtotalVnd;
  }

  result(): number {
    if (this.currentSubtotalVnd === null) {
      throw new Error("MUST_PREPARE_FIRST");
    }
    return this.currentSubtotalVnd;
  }
}
```

API `prepare()` → `result()` bắt caller nhớ thứ tự. Nếu đây chỉ là một phép tính đơn giản, một hàm `calculate(subtotalVnd)` trả kết quả trực tiếp có thể dễ hiểu và khó gọi sai hơn.

Nhưng không nên tự coi mọi **stateful builder** là sai. Một builder dành cho tạo tài liệu phức tạp, một parser cần nhớ vị trí đang đọc hoặc một upload session dài hạn có thể có các pha riêng thật sự. Vấn đề là **lifecycle có được thiết kế như một khái niệm có chủ đích** và được test hay không.

### Trạng thái nghiệp vụ có pha rõ ràng

```ts
type UploadState =
  | Readonly<{ kind: "CREATED"; uploadedBytes: 0 }>
  | Readonly<{ kind: "UPLOADING"; uploadedBytes: number }>
  | Readonly<{
      kind: "COMPLETED";
      uploadedBytes: number;
      completedAtUtcMs: number;
    }>;
```

Đây là một mô hình trạng thái của **quá trình upload**, không phải một bộ nhớ tạm vô nghĩa. Tuy nhiên, kiểu union chưa kiểm runtime những bất biến như `uploadedBytes >= 0`; cần validation và cơ chế thay đổi trạng thái phù hợp.

**Đừng đánh đồng “giá trị chỉ tồn tại trong một giai đoạn” với “field tạm phải xóa”.** Nếu giai đoạn ấy là một phần hợp đồng của object, state có thể hoàn toàn hợp lệ.

## 10. Khi nên dùng Extract Class hoặc Method Object

Trong một thuật toán dài có nhiều biến trung gian, việc truyền mười biến qua các helper đôi khi làm code khó đọc:

```ts
function calculateQuote(input: QuoteInput): Quote {
  const baseFeeVnd = input.courseFeeVnd;
  const discountVnd = /* ... */;
  const totalVnd = /* ... */;
  // Có thể còn nhiều bước khác.
  return { baseFeeVnd, discountVnd, totalVnd };
}
```

Nếu cần tách thành các bước có ý nghĩa, có thể tạo một **đối tượng chỉ tồn tại trong phạm vi một lần tính**:

```ts
class QuoteCalculation {
  constructor(private readonly input: QuoteInput) {}

  calculate(): Quote {
    const baseFeeVnd = this.input.courseFeeVnd;
    const discountVnd =
      this.input.membershipTier === "PREMIUM"
        ? Math.round(baseFeeVnd * 0.10)
        : 0;

    return {
      baseFeeVnd,
      discountVnd,
      totalVnd: baseFeeVnd - discountVnd
    };
  }
}

function calculateQuote(input: QuoteInput): Quote {
  return new QuoteCalculation(input).calculate();
}
```

Đối tượng `QuoteCalculation` được tạo **mới cho từng lời gọi** và không phải singleton. Trong ví dụ đơn giản này, nó chưa đem lại lợi ích rõ so với hàm thuần túy; chỉ nên cân nhắc khi có nhiều bước, dữ liệu trung gian có ý nghĩa hoặc cần chia thuật toán thành các method nội bộ.

### Chọn hình thức phù hợp

| Tình huống | Hướng xử lý thường hợp lý | Điều cần cân nhắc |
| --- | --- | --- |
| 2–3 giá trị chỉ dùng trong một method | **Biến cục bộ** | Không tạo class chỉ để chứa tạm |
| Nhiều method tính toán chung nhưng theo một lời gọi | **Hàm thuần túy + parameter object** | Tham số có nghĩa, tránh God Context |
| Thuật toán nhiều bước, dữ liệu trung gian có lifecycle đúng một lần tính | **Method Object / Extract Class per operation** | Không tái sử dụng instance giữa các request nếu không an toàn |
| Dữ liệu dẫn xuất từ field khác và ít tốn chi phí | **Replace Temp with Query** hoặc getter thuần | Không lặp I/O hoặc phép tính nặng không cần |
| Giá trị là kết quả đã được chốt cần lưu | **Persisted domain state/snapshot** | Không tính lại bằng policy hiện tại nếu dữ liệu lịch sử cần giữ |
| Giá trị là cache đắt tiền cần dùng lại | **Cache có owner/invalidation** | TTL, version, scope, concurrency |
| Giá trị chỉ có trong một trạng thái nghiệp vụ | **Optional/union state hợp lệ** | Validation, transition, persistence |

Không có một kỹ thuật bắt buộc cho mọi Temporary Field. **Tìm vòng đời phù hợp của dữ liệu trước khi chọn hình thức code.**

## 11. Tránh “sửa” Temporary Field bằng cách tạo Global Data

Một phản ứng sai là chuyển field tạm thành biến module để mọi method có thể truy cập:

```ts
let currentQuoteDiscountVnd = 0;

function setDiscount(value: number): void {
  currentQuoteDiscountVnd = value;
}

function readDiscount(): number {
  return currentQuoteDiscountVnd;
}
```

Điều này **mở rộng phạm vi chia sẻ**, khiến rủi ro còn lớn hơn: state có thể bị ghi từ nhiều nơi và không thuộc một yêu cầu cụ thể. Nó liên quan trực tiếp đến smell **Global Data**.

Tương tự, thay field bằng singleton `QuoteContextService` có `setCurrentQuote(...)` không tự giải quyết vấn đề nếu mọi request vẫn cập nhật cùng một “current” state.

Nguyên tắc: **thu hẹp lifetime và ownership về đúng phép toán**, thay vì chỉ thay nơi chứa dữ liệu.

## 12. Cẩn thận với cache, memoization và lazy initialization

Một field chỉ được gán khi gọi method lần đầu có thể là **cache được thiết kế hợp lệ**, không phải Temporary Field vô nghĩa:

```ts
class CourseCatalog {
  private cachedCourseIds: readonly string[] | null = null;

  constructor(private readonly sourceIds: readonly string[]) {}

  getCourseIds(): readonly string[] {
    if (this.cachedCourseIds === null) {
      this.cachedCourseIds = [...this.sourceIds].sort();
    }
    return this.cachedCourseIds;
  }
}
```

Ở đây `cachedCourseIds` có mục tiêu **tránh tính lại phép sắp xếp**, sống cùng object và được nhiều lần gọi sử dụng. Không thể chỉ vì nó khởi đầu `null` mà kết luận là Temporary Field.

Tuy nhiên, phải kiểm tra:

- `sourceIds` có thể bị thay đổi từ bên ngoài sau constructor không? `readonly string[]` là ràng buộc kiểu, chưa bảo đảm không mutate runtime.
- Nếu nguồn dữ liệu đổi, cache có được invalidated hoặc versioned không?
- Caller có thể nhận mảng cache rồi mutate nó qua một tham chiếu không an toàn không?
- Chi phí lưu cache có đáng so với tính lại không?
- Có nhiều request/tenant chia sẻ cùng instance và quyền truy cập khác nhau không?

**Cache có ý nghĩa và chính sách invalidation khác với biến trung gian bị bỏ quên.** Nhưng cache thiếu ownership hoặc stale-data handling cũng có thể tạo lỗi khác.

## 13. Tác động tới constructor, setter và trạng thái hợp lệ

Một thiết kế đáng nghi có constructor luôn tạo object với những field chưa dùng:

```ts
class EnrollmentAnalyzer {
  private currentDiscountVnd: number | null = null;
  private currentTaxVnd: number | null = null;
  private currentTotalVnd: number | null = null;

  constructor(readonly enrollmentId: string) {}
}
```

Để hiểu đối tượng, người đọc phải biết:

- Trước khi chạy phép tính, ba field phải bằng `null`?
- Sau khi chạy, cả ba có luôn được gán không?
- Lỗi giữa chừng có để lại **một số field đã gán và số khác chưa gán** không?
- Có cần reset khi gọi lần hai không?
- Setter nào khiến chúng khác nhau?
- Có đoạn serializer/ORM nào vô tình lưu các trạng thái tạm ấy?

Nếu thực tế `EnrollmentAnalyzer` chỉ là một **dịch vụ tính toán**, phần lớn state ấy không thuộc object; có thể chuyển về local hoặc một context per-operation. Nhưng nếu đối tượng là **bản nháp phân tích đang được lưu để người dùng tiếp tục**, cần xem liệu các giá trị là dữ liệu thật của một quy trình có trạng thái hay không.

### Cách ghi bất biến rõ ràng

| Thiết kế | Bất biến cần bảo vệ |
| --- | --- |
| Service stateless | Không giữ state của lời gọi trước |
| Entity ghi danh | Trạng thái và timestamp/tiền đã xác nhận nhất quán |
| Workflow dài hạn | Chỉ chuyển giữa các giai đoạn hợp lệ; có thể resume |
| Cache | Cache khớp version và bị vô hiệu hóa đúng lúc |
| Method Object per-operation | Mỗi instance gắn đúng một phép tính và không bị chia sẻ ngoài dự kiến |

Không phải mọi trạng thái nullable đều cần thay bằng nhiều subclass. Một **discriminated union** hoặc operation có tên rõ đôi khi đủ; đôi khi một object nullable với validation và test rõ ràng lại phù hợp với ORM hiện có.

## 14. Phân biệt “chỉ dùng một số thời điểm” với “chỉ phục vụ một thao tác”

Hai field có thể cùng `null` trong 90% thời gian nhưng khác bản chất:

| Field | Lúc không có giá trị | Lúc có giá trị | Vai trò sau đó |
| --- | --- | --- | --- |
| `confirmedAtUtcMs` | Ghi danh chưa xác nhận | Khi xác nhận | Được lưu và tra cứu lâu dài |
| `cancellationReason` | Chưa hủy | Khi hủy | Dữ kiện audit và giải quyết tranh chấp |
| `workingDiscountVnd` | Trước khi preview | Khi đang tính | Không cần sau khi trả kết quả |
| `currentCsvRow` | Giữa các lần export | Khi tạo một dòng | Không cần ngoài thao tác export |
| `uploadProgress` | Trước khi bắt đầu upload | Khi job đang chạy | Cần theo dõi/resume đến khi hoàn tất |
| `cachedQuote` | Trước lần tính đầu | Khi có cache | Có thể được dùng lại nếu không stale |

**Tỷ lệ null không nói lên mục đích.** Ngay cả field rất ít khi có giá trị vẫn có thể là thành phần quan trọng của miền nghiệp vụ. Điều cần hỏi là **ai cần nó, lúc nào, và nó có được bảo toàn như một dữ kiện hay không**.

## 15. Kiểm chứng bằng lịch sử thay đổi và chỉ số

Những phép đo hữu ích giúp ưu tiên đọc kỹ:

| Chỉ số/tín hiệu | Có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Field chỉ được đọc/ghi trong một method | Giá trị trung gian có thể chuyển local | Field có thể được expose qua API hoặc ORM |
| Field thường là `null` | Có lifecycle hoặc khởi tạo theo điều kiện | Optional business field vẫn có thể hợp lệ |
| Nhiều method phải kiểm `field !== null` | Có tiền điều kiện ngầm hoặc phase coupling | Đôi khi là kiểm tra hợp lệ của nghiệp vụ |
| Lỗi xảy ra khi gọi method theo thứ tự khác | Temporal coupling | Có thể là workflow được thiết kế có trạng thái |
| Một instance được tái sử dụng giữa request | Nguy cơ state bị xen kẽ | Per-operation instance khác singleton |
| Test cần reset field giữa ca kiểm thử | State cũ có thể rò rỉ | Cache có lifecycle riêng cũng có thể cần reset |
| Tính năng sửa nhiều nơi vì thêm field trung gian | Trách nhiệm có thể bị phân tán | Có thể là thay đổi hợp đồng lớn hợp lệ |
| Lịch sử bug về sai dữ liệu giữa hai request | Bằng chứng mạnh về state sai scope | Cần xác nhận nguyên nhân gốc, không đoán |

Không có ngưỡng “field null trên 80% thời gian thì xóa”. **Một field lưu dữ kiện quan trọng trong 1% giao dịch khác với một biến tạm chỉ dùng trong một hàm.**

### Sổ bằng chứng nhỏ cho review

```text
Field: workingDiscountVnd
Vai trò quan sát: kết quả trung gian khi tính preview
Nơi ghi: CourseQuoteService.preview
Nơi đọc: CourseQuoteService.preview sau await
Phạm vi instance: singleton (cần xác minh registration)
Persistence/API: không được phép xuất theo hợp đồng
Lỗi quan sát: request A nhận dữ liệu do request B ghi
Bất biến cần giữ: từng preview dùng input riêng; audit vẫn được gọi
Phương án: chuyển thành biến local hoặc hàm thuần túy
Test: xen kẽ 2 request, gọi lại, audit thất bại, rounding
Điều chưa biết: caller nào khác đang đọc field / policy version
```

Đây là **mẫu ghi nhận**, không phải kết quả của một cuộc kiểm tra repository cụ thể.

## 16. Liên hệ với các code smell khác

| Code smell | Mối liên hệ với Temporary Field | Điều cần kiểm chứng |
| --- | --- | --- |
| **Long Method** | Nhiều biến tạm có thể được nâng lên field để chia method quá dài | Có thể trích hàm với tham số/đầu ra rõ hơn không? |
| **Large Class** | Lớp mang nhiều nhóm state tạm của các nghiệp vụ không liên quan | Mỗi nhóm có lifecycle và owner riêng không? |
| **Long Parameter List / Data Clumps** | Chuyển một nhóm biến trung gian qua nhiều helper có thể tạo tham số dài | Parameter object theo operation có phù hợp hơn không? |
| **Feature Envy** | Helper đọc nhiều field tạm của một object khác | Ai sở hữu phép tính, có nên đưa về hàm thuần? |
| **Duplicate Code** | Logic khởi tạo/reset field tạm bị lặp ở nhiều nhánh | Có cùng contract hoặc đang khác ngữ nghĩa? |
| **Shotgun Surgery** | Thêm một bước tính khiến phải cập nhật constructor, reset, getter, serializer | Có thể giữ dữ liệu trung gian cục bộ hơn không? |
| **Global Data** | Đẩy temporary field sang singleton hoặc module state | Phạm vi chia sẻ có bị mở rộng sai không? |
| **Data Class** | Một class chỉ chứa các field tạm để các method ngoài thao tác | Có đang thiếu đúng owner hoặc tạo một “bag of data” vô nghĩa? |

Không nên chuyển mọi temporary field thành method của entity để “có behavior”. Nếu phép tính thuộc application/policy riêng, ép vào entity có thể tạo **Feature Envy hoặc Large Class** mới. Chọn ranh giới theo trách nhiệm, không theo việc biến nằm ở đâu.

## 17. Những cách xử lý sai thường gặp

### 17.1. Reset field trong `finally` rồi coi như đã sửa

```ts
async preview(input: QuoteInput): Promise<Quote> {
  this.workingBaseFeeVnd = input.courseFeeVnd;

  try {
    await this.audit.recordRequest(input.courseFeeVnd);
    // ... đọc state trên this ...
  } finally {
    this.workingBaseFeeVnd = null;
  }
}
```

`finally` giúp giảm state tồn đọng sau một lời gọi, nhưng **không ngăn hai lời gọi async xen kẽ ghi đè field trước khi được đọc**. Thậm chí lời gọi A có thể reset field trong khi B đang cần nó. Nếu state thuộc từng request, **truyền/localize state** mới là hướng phù hợp hơn.

### 17.2. Thay field bằng biến global

Biến module `let currentQuote` vẫn chia sẻ dữ liệu, thậm chí mở rộng phạm vi ảnh hưởng. Đây không phải cách loại bỏ coupling.

### 17.3. Đưa mọi biến local vào một `Context` khổng lồ

Một `CalculationContext` chứa input, database, logger, user, tenant, kết quả tạm và các feature flag có thể làm dependency bị ẩn. Nếu tạo object theo thao tác, hãy giới hạn đúng các dữ liệu và bất biến nó sở hữu.

### 17.4. Xóa field tùy chọn hợp lệ

Xóa `confirmedAtUtcMs` chỉ vì nó `null` khi `PENDING` sẽ làm mất dữ kiện cần báo cáo và truy vết sau khi xác nhận. Cần cải thiện state modeling, không xóa nghĩa vụ nghiệp vụ.

### 17.5. Tính lại mọi dữ liệu dẫn xuất khi cần

`Replace Temp with Query` có thể đơn giản hóa trạng thái, nhưng nếu query gọi DB, mạng hoặc phép tính tốn kém, việc gọi lại liên tục có thể thay đổi hiệu năng, thời điểm đọc hoặc kết quả. Phân biệt **dữ liệu tạm vô ích** với **cache/snapshot có chủ đích**.

### 17.6. Xóa state workflow chỉ vì “chỉ dùng khi đang chạy”

Một tiến trình upload, đơn xử lý thanh toán hoặc migration cần có thể **khôi phục sau lỗi**. Những field tiến độ hoặc checkpoint là một phần vòng đời, không phải Temporary Field theo nghĩa xấu.

## 18. Quy trình thực hành chẩn đoán Temporary Field

```mermaid
flowchart TD
    A["Phát hiện field chỉ dùng ở vài thời điểm"] --> B["Liệt kê nơi ghi, nơi đọc, persistence và lifecycle"]
    B --> C{"Field có ý nghĩa nghiệp vụ ngoài một phép toán?"}
    C -- "Có" --> D["Bảo vệ trạng thái, transition hoặc cache contract"]
    C -- "Chưa rõ" --> E["Kiểm caller, ORM, job, owner, lịch sử thay đổi"]
    E --> B
    C -- "Không" --> F["Xác định scope/lifetime của thao tác"]
    F --> G{"Có nhiều lời gọi cùng dùng một instance?"}
    G -- "Có" --> H["Ưu tiên local state / per-operation context"]
    G -- "Không" --> I["Cân nhắc local, Extract Function hoặc Method Object"]
    H --> J["Test liên lời gọi, lỗi, concurrency và hợp đồng"]
    I --> J
    D --> J
    J --> K["Refactor nhỏ và đo lại khả năng bảo trì"]
```

Một quy trình có thể dùng trong pull request:

1. **Nêu vấn đề quan sát.** Ví dụ “lần preview A có thể nhận discount của B”, không chỉ “field nhiều null”.
2. **Xác định nơi đọc/ghi.** Tìm tất cả direct và indirect references, getter, setter, serialization, mapping và helper.
3. **Xác định lifecycle.** Field thuộc phép toán, request, instance, workflow dài hạn hay dữ kiện nghiệp vụ sau xác nhận?
4. **Kiểm quyền sở hữu.** Có thành phần khác dựa vào field để hoàn thành một hợp đồng hay không?
5. **Xác định điều kiện hợp lệ.** Khi nào field có thể null? Trạng thái nào bắt buộc có giá trị?
6. **Đánh giá reentrancy/concurrency.** Object có singleton, callback, async hoặc dùng chung theo tenant không?
7. **Chọn cách sửa nhỏ nhất.** Local variable, pure function, parameter object, method object hoặc giữ optional state.
8. **Khóa hành vi bằng test.** Test chuyển trạng thái, xen kẽ request, lặp lời gọi, lỗi một phần và hợp đồng tích hợp tùy phạm vi.
9. **Thay đổi một trách nhiệm trước.** Không cùng lúc đổi chính sách học phí, schema persistence và vòng đời service.
10. **Đối chiếu sau sửa.** State không còn ẩn? Caller không cần nhớ thứ tự vô nghĩa? Cache/optional data quan trọng vẫn được bảo vệ?

### Checklist trước khi quyết định xóa field

- [ ] Đã chứng minh field **không chứa dữ liệu nghiệp vụ cần lưu**.
- [ ] Đã kiểm tất cả readers/writers, kể cả reflection/ORM/serializer khi có liên quan.
- [ ] Đã kiểm singleton/per-request/per-operation lifecycle.
- [ ] Đã xét thất bại giữa chừng, gọi lặp và concurrent calls.
- [ ] Đã phân biệt cache với kết quả trung gian chỉ phục vụ một lần tính.
- [ ] Đã xác nhận test và contract bảo vệ hành vi cần giữ.
- [ ] Đã ghi rõ các điều chưa biết thay vì giả định không có consumer khác.

## 19. Bài tập: trường tùy chọn hay trường tạm?

Cho ba kiểu trong một nền tảng học trực tuyến:

```ts
type Enrollment = {
  id: string;
  status: "PENDING" | "CONFIRMED";
  confirmedAtUtcMs: number | null;
  paidAmountVnd: number | null;
};

class CertificateExporter {
  private currentRow: string[] | null = null;

  async export(studentIds: readonly string[]): Promise<string> {
    this.currentRow = ["studentId", "certificate"];
    await Promise.resolve();

    for (const id of studentIds) {
      this.currentRow.push(id);
    }
    return this.currentRow.join(",");
  }
}

class CourseCatalog {
  private cachedCourseCount: number | null = null;

  constructor(private readonly courses: readonly string[]) {}

  getCourseCount(): number {
    if (this.cachedCourseCount === null) {
      this.cachedCourseCount = this.courses.length;
    }
    return this.cachedCourseCount;
  }
}
```

Mã được cố ý rút gọn để phân tích thiết kế, không mô tả định dạng CSV hợp lệ cho chứng chỉ. Riêng `CertificateExporter` sẽ lỗi nếu hai lần export cùng instance xen kẽ vì dùng một `currentRow` chung; dữ liệu rút gọn không có escaping và không phải implementation production.

### Câu hỏi

1. `confirmedAtUtcMs` và `paidAmountVnd` có phải Temporary Field chỉ vì chúng null khi `PENDING` không? Hãy nêu bất biến cần bảo vệ.
2. `currentRow` có ý nghĩa sau khi `export()` kết thúc không? Trong trường hợp export lỗi, trạng thái nào còn lại?
3. Nếu `CertificateExporter` là singleton, hai lời gọi cùng chạy có thể ảnh hưởng nhau như thế nào?
4. Hãy viết phiên bản `export()` dùng biến cục bộ. Kết quả cần giữ cùng hành vi đã xác nhận.
5. `cachedCourseCount` có phải smell không? Nếu nguồn `courses` có thể thay đổi, cache phải xử lý điều gì?
6. `ReadonlyArray` trong TypeScript có bảo đảm mảng không bị thay đổi ở runtime không?
7. Nếu cần xuất một file lớn theo nhiều bước và resume sau lỗi, dữ liệu tiến độ nên nằm ở đâu?
8. Thiết kế ba test phân biệt lỗi do Temporary Field với dữ liệu tùy chọn hợp lệ.
9. Nêu một trường hợp bạn sẽ giữ một object riêng cho mỗi lần export thay vì chỉ một hàm local.
10. Chọn một phương án **không nên thực hiện** và giải thích rủi ro.

### Gợi ý đối chiếu

- `confirmedAtUtcMs` và `paidAmountVnd` là dữ liệu có ý nghĩa **theo trạng thái nghiệp vụ**. Nếu `CONFIRMED` đòi hỏi cả hai có giá trị, có thể bảo vệ transition bằng method hoặc discriminated union cùng runtime validation. Không xóa chỉ vì chúng có `null` ở trạng thái `PENDING`.
- `currentRow` chỉ phục vụ **một lần export** và không cần sống cùng singleton. Trong trường hợp ví dụ, nên tạo `const row = [...]` trong `export()`. Field cũ có thể giữ dữ liệu xuất trước đó hoặc dữ liệu dở dang khi Promise thất bại.
- Hai lời gọi `export` có thể cùng ghi một mảng hoặc thay tham chiếu `currentRow` của nhau, tạo kết quả sai. Test cần điều khiển xen kẽ tại điểm `await` hoặc dùng fake làm chậm bước xử lý thật.
- `cachedCourseCount` có thể là cache hợp lệ nếu số khóa học ổn định. Nhưng nếu `courses` bị mutate từ bên ngoài hoặc thay theo version, cần invalidation hoặc bỏ cache khi phép `length` quá rẻ để cần tối ưu.
- `readonly string[]` là ràng buộc kiểu, không tự đóng băng object runtime.
- Xuất file dài cần resume là **workflow có lifecycle thật**; có thể dùng `ExportJob` có checkpoint hoặc state được lưu bền vững, không phải biến `currentRow` trên service dùng chung.
- Test nên gồm: state `PENDING/CONFIRMED` hợp lệ; hai export xen kẽ không trộn dữ liệu; cache invalidation khi nguồn thay đổi (nếu đó là hợp đồng đã xác nhận).
- Không nên “chữa” bằng một `globalCurrentRow` hoặc `finally` reset field mà không giải quyết việc chia sẻ trong lúc xử lý.

## 20. Ghi nhớ

**Temporary Field là vấn đề khi một object giữ dữ liệu chỉ cần trong một phép toán, khiến giá trị có ý nghĩa phụ thuộc vào thời điểm, thứ tự method hoặc lời gọi khác.** Rủi ro tăng khi object được tái sử dụng, có `await`, có nhiều caller hoặc gặp lỗi giữa chừng.

Ngược lại, một trường **tùy chọn theo vòng đời nghiệp vụ**, một **cache có quy tắc**, hay **checkpoint của workflow thực sự** không phải Temporary Field chỉ vì nó đôi khi rỗng.

Trước khi sửa, hãy tự hỏi:

1. **Giá trị thuộc quyền sở hữu của object hay chỉ là biến trung gian của một lần thao tác?**
2. **Khi nào giá trị được tạo, đọc, ghi đè và còn cần sau lời gọi?**
3. **Điều gì xảy ra khi object bị gọi lại, hai lời gọi xen kẽ hoặc một bước thất bại?**
4. **Dữ liệu cần được lưu để bảo vệ bất biến/lịch sử hay có thể tính cục bộ mà không mất hành vi?**

Cách xử lý tốt thường là **đưa biến trung gian về đúng phạm vi nhỏ nhất**, bảo vệ trạng thái nghiệp vụ bằng invariant/transition và giữ cache/workflow state khi có yêu cầu rõ. Đánh giá thành công bằng test, mức phụ thuộc và khả năng bảo trì, **không bằng số field nullable đã xóa**.
