# Kiểm chứng số lượng biến thể và tính đầy đủ của các cặp kết hợp

## Mục tiêu bài học

Trong chương **Phân cấp song song (Parallel Inheritance Hierarchies)**, một dấu hiệu thiết kế thường gặp là khi thêm một lớp con vào hệ phân cấp thứ nhất, nhóm phát triển gần như luôn phải thêm một lớp con tương ứng vào hệ phân cấp thứ hai. Hai cây kế thừa có thể có số lượng lớp con giống nhau, tên gọi đối xứng và được ghép với nhau theo quy ước. Nếu một nhánh được thêm ở bên này nhưng quên nhánh bên kia, ứng dụng có thể lỗi khi chạy, chọn nhầm hành vi hoặc phải sửa nhiều factory và caller.

Tuy nhiên, **đếm số lớp con bằng nhau chưa chứng minh hai hệ phân cấp đầy đủ hoặc đúng**. Hai cây có thể có ba lớp con mỗi bên nhưng ghép sai cặp. Ngược lại, số lượng khác nhau có thể hoàn toàn hợp lệ nếu một loại hỗ trợ nhiều capability, một capability dùng chung cho nhiều loại, hoặc một số tổ hợp không được nghiệp vụ cho phép.

Bài học **“Kiểm chứng số lượng biến thể và tính đầy đủ của các cặp kết hợp”** hướng dẫn cách biến nghi vấn thành một phép kiểm có thể review: xác định các chiều biến thể, lập tập cặp hợp lệ, so sánh cặp yêu cầu với cặp đã triển khai, tìm cặp thiếu/cặp thừa và kiểm thử mọi đường chọn implementation. Đây là một kỹ năng trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, nơi người học nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring.

Sau bài học, bạn có thể:

- Nhận ra hai hệ phân cấp có quan hệ song song khi một biến thể ở cây này đòi hỏi một biến thể tương ứng ở cây kia.
- Phân biệt mô hình **ghép một-một** với mô hình có **nhiều chiều biến thể** và tập tổ hợp hợp lệ.
- Tính số lượng biến thể, số cặp lý thuyết và số cặp được hỗ trợ mà không nhầm chúng với số lớp cần tạo.
- Kiểm chứng **độ bao phủ, tính duy nhất, cặp bị thiếu, cặp không hợp lệ và mapping sai**.
- Phân biệt **không hỗ trợ theo nghiệp vụ** với **chưa triển khai do bỏ sót**.
- Dùng discriminated union, registry, factory, composition hoặc capability để giảm phụ thuộc giữa các cây kế thừa.
- Thiết kế contract test, test ma trận kết hợp, test dữ liệu runtime và test khi thêm biến thể mới.
- Đưa ra quyết định refactoring dựa trên bằng chứng, không tự động tạo mọi tổ hợp hoặc ép số lượng hai cây bằng nhau.

## 1. Parallel Inheritance Hierarchies là gì?

**Parallel Inheritance Hierarchies** xuất hiện khi hai hệ phân cấp lớp có quan hệ tương ứng chặt chẽ: mỗi khi thêm một subclass ở hệ thứ nhất, ta phải thêm một subclass ở hệ thứ hai để hoàn tất cùng một biến thể nghiệp vụ.

Ví dụ một nền tảng học trực tuyến có:

- Hệ phân cấp **Course**: `RecordedCourse`, `LiveCourse`, `MentoredCourse`.
- Hệ phân cấp **AccessRule**: `RecordedAccessRule`, `LiveAccessRule`, `MentoredAccessRule`.

Mỗi loại khóa học cần một quy tắc truy cập phù hợp. Nếu factory phải tự ghép đúng hai loại, việc thêm `CohortCourse` có thể buộc nhóm thêm `CohortAccessRule`, cập nhật factory, cập nhật đăng ký và cập nhật test.

Một quan hệ như vậy không mặc định sai. Hai hierarchy có thể phản ánh **hai trách nhiệm thực sự độc lập**. Smell xuất hiện khi chúng bị buộc phải thay đổi cùng nhau chỉ để giữ một mapping ngầm, hoặc caller phải biết quá nhiều về cấu trúc của cả hai.

### Dấu hiệu ban đầu

- Số subclass ở hai cây thường tăng cùng nhau.
- Tên lớp có cặp tương ứng theo một quy ước: `PdfInvoice` và `InvoicePdfRenderer`, `LiveCourse` và `LiveAccessRule`.
- Factory có nhiều nhánh chọn một class ở cây A rồi chọn class tương ứng ở cây B.
- Thêm một biến thể thường phải sửa ít nhất hai file hierarchy cùng nhiều registration.
- Có các cặp class đúng tên nhưng không được kiểm tra rằng chúng thật sự tương thích.
- Caller phải tự ghép hai đối tượng theo convention hoặc theo chuỗi `if/switch`.
- Một cặp thiếu chỉ được phát hiện khi người dùng đi vào đúng đường chạy.

**Dấu hiệu quan trọng là phụ thuộc thay đổi và mapping**, không chỉ là hai cây có số lớp con tương tự.

## 2. Phân biệt ba bài toán về số lượng

Khi nhìn thấy hai hệ phân cấp, trước hết phải xác định chúng thuộc mô hình nào.

| Mô hình | Quan hệ giữa hai phía | Câu hỏi cần kiểm |
| --- | --- | --- |
| **Một-một** | Mỗi biến thể A có đúng một đối tác B | Mỗi A có đúng một B và mapping có đúng không? |
| **Một-nhiều / nhiều-một** | Một A có thể dùng nhiều B, hoặc nhiều A dùng chung một B | Những cặp nào được phép, có thiếu capability không? |
| **Nhiều chiều** | Có các trục độc lập như loại tài liệu × định dạng × kênh | Tập tổ hợp hợp lệ là gì và từng tổ hợp có được xử lý không? |

Không thể dùng một công thức đếm duy nhất cho cả ba mô hình.

### Ví dụ một-một

Mỗi loại khóa học có đúng một policy mặc định:

- `RECORDED` ↔ `RecordedAccessRule`
- `LIVE` ↔ `LiveAccessRule`
- `MENTORED` ↔ `MentoredAccessRule`

Nếu có ba loại khóa học, hợp đồng yêu cầu đúng ba policy tương ứng.

### Ví dụ nhiều chiều

Một báo cáo có thể được xuất theo định dạng:

- Loại báo cáo: `INVOICE`, `ATTENDANCE`, `CERTIFICATE`.
- Định dạng: `PDF`, `CSV`, `HTML`.

Về lý thuyết có `3 × 3 = 9` cặp. Nhưng sản phẩm có thể chỉ hỗ trợ sáu cặp; ba cặp còn lại phải được đánh dấu rõ là không hỗ trợ. Không cần tạo chín lớp chỉ để làm cho tích Descartes đầy đủ.

## 3. Kiểm tra mô hình một-một: số lượng bằng nhau vẫn chưa đủ

Giả sử:

```text
Course variants:
  RECORDED
  LIVE
  MENTORED

AccessRule variants:
  RECORDED
  LIVE
  MENTORED
```

Ta có:

\[
|CourseKinds| = 3,\qquad |AccessRuleKinds| = 3
\]

Điều đó chỉ chứng minh **hai tập có cùng số phần tử**. Nó không chứng minh mapping đúng.

Ví dụ mapping lỗi:

| Course kind | Policy được chọn | Đúng theo hợp đồng? |
| --- | --- | --- |
| RECORDED | `RecordedAccessRule` | Có |
| LIVE | `MentoredAccessRule` | Không |
| MENTORED | `LiveAccessRule` | Không |

Cả hai cây vẫn có ba biến thể. Nếu test chỉ kiểm số lớp hoặc tên lớp, lỗi ghép cặp có thể không bị phát hiện.

### Điều kiện đầy đủ của mapping một-một

Gọi:

- `A` là tập biến thể ở hierarchy thứ nhất.
- `B` là tập biến thể ở hierarchy thứ hai.
- `f: A → B` là quy tắc chọn đối tác.

Nếu hợp đồng yêu cầu **mỗi A có đúng một B**:

1. **Total:** mọi phần tử A đều có mapping.
2. **Single-valued:** một A không bị ghép với hai B khi chỉ được phép một.
3. **Correct:** mapping trỏ tới đúng B theo ý nghĩa nghiệp vụ.
4. **Unique partner:** nếu hợp đồng yêu cầu một-một, hai A khác nhau không vô tình dùng chung một B.
5. **No orphan:** nếu mọi B đều phải có một A tương ứng, không có B bị bỏ rơi.

Với hai tập hữu hạn, `|A| = |B|` là điều kiện cần cho một song ánh, nhưng **không đủ** để chứng minh một song ánh đúng. Cần kiểm cả mapping và ý nghĩa của từng cặp.

## 4. Ví dụ xuyên suốt: Course và AccessRule

Ta sử dụng quy tắc minh họa:

- Khóa học ghi hình được mở trước hạn hết quyền.
- Khóa học trực tiếp được mở trong cửa sổ thời gian đã định.
- Khóa học có hướng dẫn cần phê duyệt.
- Mọi loại đều yêu cầu ghi danh đã xác nhận.
- Mỗi loại khóa học có đúng một policy mặc định trong mô hình hiện tại.

Đây là ví dụ để học cách kiểm cặp. Chính sách truy cập thực tế cần được xác nhận với domain, quyền của người dùng và nguồn dữ liệu có thẩm quyền.

### 4.1. Hai tập biến thể

```ts
type CourseKind = "RECORDED" | "LIVE" | "MENTORED";

type AccessRuleKind = "RECORDED" | "LIVE" | "MENTORED";

type CourseSpec =
  | Readonly<{
      kind: "RECORDED";
      courseId: string;
      expiresAtUtcMs: number;
    }>
  | Readonly<{
      kind: "LIVE";
      courseId: string;
      startsAtUtcMs: number;
      endsAtUtcMs: number;
    }>
  | Readonly<{
      kind: "MENTORED";
      courseId: string;
      mentorApproved: boolean;
    }>;
```

Các loại dùng cùng tên discriminator để dễ đối chiếu, nhưng tên giống nhau **không phải bằng chứng mapping đúng**. Phải có contract xác nhận `RECORDED` thực sự dùng `RecordedAccessRule`.

### 4.2. Hợp đồng policy

```ts
type AccessContext = Readonly<{
  enrollmentConfirmed: boolean;
  nowUtcMs: number;
}>;

type AccessDecision =
  | Readonly<{ allowed: true }>
  | Readonly<{
      allowed: false;
      reason:
        | "NOT_ENROLLED"
        | "EXPIRED"
        | "NOT_STARTED"
        | "ENDED"
        | "MENTOR_APPROVAL_REQUIRED";
    }>;

interface CourseAccessRule {
  readonly kind: AccessRuleKind;
  decide(
    course: CourseSpec,
    context: AccessContext
  ): AccessDecision;
}
```

Interface trên chỉ minh họa hợp đồng chung. Trong một triển khai thực, mỗi policy nên nhận kiểu dữ liệu hẹp đúng biến thể của nó, hoặc được tạo từ dữ liệu đã được kiểm tra, tránh phải ép kiểu tùy tiện trong mọi implementation.

### 4.3. Mapping dự kiến

| Course kind | AccessRule kind | Quy tắc |
| --- | --- | --- |
| RECORDED | RECORDED | Kiểm hạn truy cập |
| LIVE | LIVE | Kiểm cửa sổ thời gian |
| MENTORED | MENTORED | Kiểm phê duyệt |

Đây là **bảng hợp đồng**. Từ bảng này, ta có thể sinh test hoặc review factory. Nếu thêm `COHORT`, bảng phải được cập nhật theo quyết định nghiệp vụ trước khi sửa code.

## 5. Đếm số biến thể và cặp kết hợp

Đối với mô hình một-một:

\[
N_A = |A|,\qquad N_B = |B|
\]

Số cặp được kỳ vọng nếu mỗi A cần đúng một B là:

\[
N_{expected} = |A|
\]

Nếu hệ thống đã đăng ký được `N_implemented` cặp, số cặp thiếu là:

\[
N_{missing} = N_{expected} - N_{implemented}
\]

Công thức đếm này chỉ có ý nghĩa khi **mỗi cặp là duy nhất và đã được xác minh đúng**. Nếu một biến thể được đăng ký hai lần, tổng số registration có thể bằng số biến thể dù vẫn thiếu một cặp khác.

### Ví dụ đếm sai dù tổng bằng nhau

| Course | Policy registration |
| --- | --- |
| RECORDED | Recorded |
| LIVE | Live |
| LIVE | Mentored |

Có ba registration, ba course kinds, ba policy kinds, nhưng:

- `MENTORED` không có policy.
- `LIVE` bị đăng ký hai lần.
- Policy `Mentored` đang được gắn sai loại.

**Phải kiểm tập khóa duy nhất và mapping theo từng khóa**, không chỉ kiểm tổng số dòng.

### Chỉ số nên tách riêng

- `variant_count_A`: số loại duy nhất ở hierarchy A.
- `variant_count_B`: số loại duy nhất ở hierarchy B.
- `expected_pair_count`: số cặp hợp lệ theo contract.
- `registered_pair_count`: số cặp được khai báo.
- `missing_pair_count`: số cặp cần có nhưng chưa được khai báo.
- `unexpected_pair_count`: số cặp được khai báo nhưng không nằm trong contract.
- `duplicate_registration_count`: số khóa/cặp bị đăng ký trùng.
- `invalid_pair_count`: số cặp có mặt nhưng không tương thích về hành vi.

Đừng gộp tất cả thành một “coverage %” rồi bỏ qua nguyên nhân.

## 6. Phân biệt mô hình một-một với tích Descartes

Nếu có hai chiều độc lập A và B, tổng số cặp **có thể hình thành về mặt cấu trúc** là:

\[
N_{cartesian} = |A| \times |B|
\]

Nhưng số cặp **được hỗ trợ theo nghiệp vụ** là:

\[
N_{supported} = |R|
\]

trong đó:

\[
R \subseteq A \times B
\]

Tập `R` là quan hệ các cặp hợp lệ đã được xác nhận. Thông thường:

\[
|R| \leq |A| \times |B|
\]

Không được giả định mọi cặp lý thuyết đều cần implementation.

### Ví dụ loại báo cáo × định dạng

- Report kind: `INVOICE`, `ATTENDANCE`, `CERTIFICATE`.
- Format: `PDF`, `CSV`, `HTML`.

Tích Descartes có chín cặp:

```text
INVOICE      × PDF
INVOICE      × CSV
INVOICE      × HTML
ATTENDANCE   × PDF
ATTENDANCE   × CSV
ATTENDANCE   × HTML
CERTIFICATE  × PDF
CERTIFICATE  × CSV
CERTIFICATE  × HTML
```

Giả sử hợp đồng hỗ trợ:

```text
INVOICE:      PDF, HTML
ATTENDANCE:   PDF, CSV
CERTIFICATE:  PDF, HTML
```

Khi đó:

\[
|A|=3,\quad |B|=3,\quad |A \times B|=9,\quad |R|=6
\]

Ba cặp còn lại là **không hỗ trợ theo hợp đồng**, không phải ba implementation bị quên:

- `INVOICE × CSV`
- `ATTENDANCE × HTML`
- `CERTIFICATE × CSV`

Nếu code không có cách biểu diễn rõ các cặp không hỗ trợ, caller có thể vô tình chọn fallback sai.

## 7. Ma trận là công cụ kiểm chứng trực quan

Dùng ma trận để đối chiếu từng cặp:

| Report kind \\ Format | PDF | CSV | HTML |
| --- | --- | --- | --- |
| INVOICE | Supported | Unsupported | Supported |
| ATTENDANCE | Supported | Supported | Unsupported |
| CERTIFICATE | Supported | Unsupported | Supported |

Ma trận giúp reviewer nhìn thấy:

- Cặp nào đã được hỗ trợ.
- Cặp nào bị cấm có chủ đích.
- Cặp nào chưa có quyết định.
- Một định dạng có bị hỗ trợ quá rộng so với chính sách không.
- Một loại báo cáo có bị bỏ quên trong một adapter hay không.

**Không dùng màu sắc thay cho contract.** Trong code, test và tài liệu phải phân biệt `SUPPORTED`, `UNSUPPORTED` và `NOT_YET_DECIDED` bằng trạng thái có nghĩa. `NOT_YET_DECIDED` là khoảng trống cần giải quyết trước khi phát hành tính năng liên quan.

## 8. Ba trạng thái của một cặp: hỗ trợ, không hỗ trợ, chưa xác định

Một cặp không có trong registry có thể có ba ý nghĩa khác nhau:

1. **UNSUPPORTED:** sản phẩm xác nhận tổ hợp này không hợp lệ.
2. **NOT_IMPLEMENTED:** tổ hợp hợp lệ nhưng implementation chưa được xây dựng.
3. **NOT_DECIDED:** chưa có quyết định nghiệp vụ; không được tự coi là hỗ trợ hay không hỗ trợ.

Không nên dùng một `default` chung cho cả ba.

| Trạng thái | Có nên phát hành? | Cách xử lý |
| --- | --- | --- |
| SUPPORTED | Có, nếu test và điều kiện khác đạt | Chọn implementation cụ thể |
| UNSUPPORTED | Có thể phát hành hệ thống, nhưng từ chối đúng cặp | Trả lỗi/capability rõ ràng |
| NOT_IMPLEMENTED | Không cho đi qua đường xử lý thành công | Báo thiếu implementation và chặn phát hành tính năng |
| NOT_DECIDED | Chưa đủ cơ sở để tạo hành vi | Yêu cầu xác nhận contract |

Một fallback như “không tìm thấy PDF renderer thì dùng HTML renderer” có thể tạo ra **sai nội dung hoặc sai định dạng**, dù không ném lỗi. Khi cặp không hợp lệ, thất bại rõ ràng thường an toàn hơn fallback đoán.

## 9. Kiểm tra tính đầy đủ bằng tập cặp

Đặt:

- `R_expected`: tập cặp được contract cho phép.
- `R_implemented`: tập cặp registry/factory đang cung cấp.

Khi đó:

\[
Missing = R_{expected} \setminus R_{implemented}
\]

\[
Unexpected = R_{implemented} \setminus R_{expected}
\]

Và:

\[
Complete \iff Missing = \varnothing
\]

Nếu hệ thống yêu cầu **không có registration thừa**, điều kiện đầy đủ là:

\[
R_{expected} = R_{implemented}
\]

Nếu registry có thể chứa implementation dùng chung, cần kiểm theo **quan hệ hỗ trợ**, không nhất thiết mỗi cặp phải có một class riêng.

### Ví dụ

```ts
type ReportKind = "INVOICE" | "ATTENDANCE" | "CERTIFICATE";
type ExportFormat = "PDF" | "CSV" | "HTML";

type PairKey = `${ReportKind}:${ExportFormat}`;

const expectedPairs: readonly PairKey[] = [
  "INVOICE:PDF",
  "INVOICE:HTML",
  "ATTENDANCE:PDF",
  "ATTENDANCE:CSV",
  "CERTIFICATE:PDF",
  "CERTIFICATE:HTML"
];

const implementedPairs: readonly PairKey[] = [
  "INVOICE:PDF",
  "INVOICE:HTML",
  "ATTENDANCE:PDF",
  "CERTIFICATE:PDF",
  "CERTIFICATE:HTML"
];

const missingPairs = expectedPairs.filter(
  pair => !implementedPairs.includes(pair)
);

// missingPairs = ["ATTENDANCE:CSV"]
```

Ví dụ cho thấy chỉ một cặp thiếu có thể làm chức năng bị lỗi ở một đường chạy hẹp. Tổng số registration không thể chỉ ra cặp nào đang thiếu.

## 10. Kiểm tra cặp thừa và cặp sai

Cặp thừa cũng cần được review:

```ts
const unexpectedPairs = implementedPairs.filter(
  pair => !expectedPairs.includes(pair)
);
```

Nếu `INVOICE:CSV` đã được đăng ký nhưng contract nói không hỗ trợ, có thể xảy ra:

- Feature được mở ngoài ý định sản phẩm.
- Caller nhận file có cấu trúc không được kiểm duyệt.
- Dữ liệu nhạy cảm bị xuất qua format chưa có chính sách.
- Test fixture và tài liệu mô tả khác implementation.

Một cặp **có registration nhưng sai loại** còn nguy hiểm hơn cặp thiếu: hệ thống vẫn trả kết quả có vẻ hợp lệ nhưng dùng hành vi sai.

Ví dụ `ATTENDANCE:PDF` được gắn nhầm `InvoicePdfExporter`. Kiểm tra “có key `ATTENDANCE:PDF`” không đủ; cần contract test xác nhận output phản ánh dữ liệu điểm danh, không phải hóa đơn.

## 11. Một-một: kiểm tra mapping có đầy đủ và duy nhất

Với quan hệ một-một giữa `CourseKind` và `AccessRuleKind`, có thể khai báo mapping tường minh:

```ts
const accessRuleForCourse = {
  RECORDED: "RECORDED",
  LIVE: "LIVE",
  MENTORED: "MENTORED"
} as const satisfies Record<CourseKind, AccessRuleKind>;
```

Điều này giúp compiler kiểm tra **mọi CourseKind đã có một giá trị mapping**. Nhưng nó không đảm bảo:

- Giá trị mapping có đúng ý nghĩa nghiệp vụ.
- Các giá trị bên phải là duy nhất.
- Implementation tương ứng đã được đăng ký.
- Runtime data không chứa một kind lạ.
- Policy thực thi đúng contract.

Có thể kiểm tính duy nhất khi hợp đồng yêu cầu song ánh:

```ts
function assertOneToOneMapping(
  mapping: Readonly<Record<CourseKind, AccessRuleKind>>
): void {
  const values = Object.values(mapping);
  const uniqueValues = new Set(values);

  if (uniqueValues.size !== values.length) {
    throw new Error("DUPLICATE_ACCESS_RULE_MAPPING");
  }
}
```

Đây chỉ kiểm **tính duy nhất của giá trị**, không kiểm correctness. Một mapping `RECORDED → LIVE` vẫn có thể duy nhất nhưng sai. Vì vậy cần bảng mapping mong đợi và test theo từng biến thể.

## 12. Registry có thể kiểm completeness tốt hơn nhiều cặp if/else

Một factory phân tán:

```ts
function createRule(course: CourseSpec): CourseAccessRule {
  if (course.kind === "RECORDED") {
    return new RecordedAccessRule();
  }

  // ... nhiều nhánh và fallback ...
  throw new Error("UNKNOWN_COURSE");
}
```

Nếu còn một factory khác để chọn serializer, notifier và validator, mỗi nơi có thể quên loại mới. Một registry có key rõ có thể giúp thấy toàn bộ mapping ở một nơi.

```ts
interface AccessRuleFactory {
  create(course: CourseSpec): CourseAccessRule;
}

const accessRuleFactories: Record<
  CourseKind,
  AccessRuleFactory
> = {
  RECORDED: {
    create: course => {
      if (course.kind !== "RECORDED") {
        throw new Error("COURSE_KIND_MISMATCH");
      }
      return new RecordedAccessRule(course.expiresAtUtcMs);
    }
  },
  LIVE: {
    create: course => {
      if (course.kind !== "LIVE") {
        throw new Error("COURSE_KIND_MISMATCH");
      }
      return new LiveAccessRule(
        course.startsAtUtcMs,
        course.endsAtUtcMs
      );
    }
  },
  MENTORED: {
    create: course => {
      if (course.kind !== "MENTORED") {
        throw new Error("COURSE_KIND_MISMATCH");
      }
      return new MentoredAccessRule(course.mentorApproved);
    }
  }
};

function createAccessRule(
  course: CourseSpec
): CourseAccessRule {
  return accessRuleFactories[course.kind].create(course);
}
```

Các lớp `RecordedAccessRule`, `LiveAccessRule` và `MentoredAccessRule` là implementation được giả định sẽ tuân thủ `CourseAccessRule`. Ví dụ tập trung vào registry và kiểm tra biến thể; cần triển khai và test các class thực tế trong hệ thống.

### Vì sao registry có ích?

- Key theo loại biến thể được tập trung.
- Thêm `COHORT` làm thiếu key và có thể bị TypeScript báo lỗi.
- Không phải lặp một chuỗi `if/else` ở mọi caller.
- Test có thể duyệt toàn bộ `CourseKind`.
- Có thể kiểm mapping sai loại bằng runtime guard.

### Registry không phải lúc nào cũng tốt

Nếu chỉ có hai loại ổn định và factory rất nhỏ, một `switch` exhaustive có thể dễ đọc hơn. Registry động với plugin loading, reflection hoặc cấu hình phức tạp có thể tạo thêm lỗi đăng ký. **Dùng cơ chế đơn giản nhất vẫn cho phép kiểm completeness.**

## 13. Tránh fallback âm thầm khi thiếu cặp

Không nên viết:

```ts
function createAccessRule(course: CourseSpec): CourseAccessRule {
  return accessRuleFactories[course.kind]
    ?.create(course) ?? new RecordedAccessRule(0);
}
```

Fallback sang policy mặc định có thể:

- Cho phép truy cập sai.
- Từ chối hợp lệ vì áp dụng nhầm expiry.
- Che việc `COHORT` chưa được triển khai.
- Làm test chỉ pass với biến thể đã biết.
- Khiến log và hỗ trợ vận hành khó xác định nguyên nhân.

Khi thiếu mapping, hãy báo **loại không được hỗ trợ hoặc cấu hình không đầy đủ** bằng lỗi có ý nghĩa. Với quyền truy cập, không tự chọn policy permissive.

```ts
function requireFactory(
  kind: CourseKind
): AccessRuleFactory {
  const factory = accessRuleFactories[kind];

  if (!factory) {
    throw new Error("ACCESS_RULE_NOT_REGISTERED");
  }

  return factory;
}
```

Với TypeScript và `Record` đầy đủ, nhánh thiếu key có thể đã bị compiler ngăn trong build. Runtime guard vẫn hữu ích khi registry được lắp từ cấu hình, plugin hoặc dữ liệu ngoài kiểu tĩnh.

## 14. Nhiều chiều: ma trận không đồng nghĩa với hierarchy bùng nổ

Với report kind × format, cách triển khai ngây thơ có thể tạo lớp cho từng cặp:

- `InvoicePdfExporter`
- `InvoiceHtmlExporter`
- `AttendancePdfExporter`
- `AttendanceCsvExporter`
- `CertificatePdfExporter`
- `CertificateHtmlExporter`

Nếu sau này thêm ba loại report và hai format, số cặp có thể tăng nhanh. Không phải mọi cặp đều cần một subclass riêng.

Có thể tách hai trách nhiệm:

- `Report` cung cấp dữ liệu theo loại.
- `FormatRenderer` biết cách render dữ liệu phù hợp ra PDF, CSV hoặc HTML.
- Một **compatibility registry** xác định cặp nào hợp lệ và chọn renderer.
- Một **adapter** chuyển dữ liệu report sang model mà renderer hỗ trợ.

### Ví dụ mô hình composition

```ts
type Report = Readonly<{
  kind: ReportKind;
  rows: readonly Readonly<Record<string, string | number>>[];
}>;

interface FormatRenderer {
  readonly format: ExportFormat;
  render(report: Report): Uint8Array;
}

type ReportFormatSupport = Readonly<
  Record<ReportKind, readonly ExportFormat[]>
>;

const supportedFormats: ReportFormatSupport = {
  INVOICE: ["PDF", "HTML"],
  ATTENDANCE: ["PDF", "CSV"],
  CERTIFICATE: ["PDF", "HTML"]
};
```

`FormatRenderer` chỉ mô tả khả năng render theo format. Registry nói **report kind nào được dùng format nào**. Cần thêm validation nội dung/field theo report kind trước khi render; không phải mọi `Report` đều có schema giống nhau chỉ vì cùng type rút gọn.

### Chọn renderer và kiểm compatibility

```ts
function assertSupportedPair(
  kind: ReportKind,
  format: ExportFormat
): void {
  if (!supportedFormats[kind].includes(format)) {
    throw new Error("REPORT_FORMAT_NOT_SUPPORTED");
  }
}
```

Đây là **một phép kiểm contract**, không thay thế authorization, validation hay kiểm tra dữ liệu report.

## 15. Khi số cặp tăng, chọn chiến lược kiểm thử phù hợp

Với `a` loại report và `b` format, số tổ hợp lý thuyết là `a × b`. Nếu còn thêm tenant plan, locale và version, số cặp có thể tăng thành:

\[
N = |ReportKind| \times |Format| \times |Plan| \times |Locale| \times |Version|
\]

Không nên mặc định tạo test cho mọi tổ hợp không hợp lệ. Trước hết phải xác định **miền tổ hợp được phép**.

### Các cấp kiểm thử

| Cấp | Mục tiêu | Khi phù hợp |
| --- | --- | --- |
| **Exhaustive supported-pair test** | Test mọi cặp hợp lệ | Số cặp ít/vừa, hoặc mỗi cặp có rủi ro cao |
| **Unsupported-pair test** | Xác nhận cặp bị cấm bị từ chối đúng | Cần bảo vệ ranh giới nghiệp vụ/security |
| **Pairwise testing** | Bao phủ mọi cặp giá trị giữa các chiều trong không gian lớn | Nhiều chiều độc lập, số tổ hợp quá lớn |
| **Boundary/value tests** | Kiểm biên của dữ liệu bên trong mỗi cặp | Thời gian, tiền, kích thước, version |
| **Property-based tests** | Kiểm bất biến trên nhiều dữ liệu sinh | Có quy tắc tổng quát rõ |
| **Integration/contract tests** | Xác minh adapter, persistence, renderer thật | Cần kiểm behavior của dependency |

**Pairwise testing không chứng minh mọi tổ hợp hoạt động đúng.** Nếu có cặp cụ thể liên quan thanh toán, phân quyền, dữ liệu nhạy cảm hoặc điều kiện đặc biệt, phải test trực tiếp các cặp đó. Pairwise chỉ là kỹ thuật giảm số ca trong không gian lớn khi rủi ro tương tác được hiểu rõ.

## 16. Contract test cho tất cả biến thể một-một

Một bộ test chung nên chạy trên mọi policy:

```ts
type RuleFixture = Readonly<{
  kind: CourseKind;
  create: () => CourseAccessRule;
  course: CourseSpec;
}>;

const ruleFixtures: readonly RuleFixture[] = [
  {
    kind: "RECORDED",
    create: () => new RecordedAccessRule(2_000),
    course: {
      kind: "RECORDED",
      courseId: "C-R",
      expiresAtUtcMs: 2_000
    }
  },
  {
    kind: "LIVE",
    create: () => new LiveAccessRule(1_000, 2_000),
    course: {
      kind: "LIVE",
      courseId: "C-L",
      startsAtUtcMs: 1_000,
      endsAtUtcMs: 2_000
    }
  },
  {
    kind: "MENTORED",
    create: () => new MentoredAccessRule(true),
    course: {
      kind: "MENTORED",
      courseId: "C-M",
      mentorApproved: true
    }
  }
];
```

Các class policy là fixture minh họa. Trong repository thực, mỗi fixture phải dùng implementation thật và input đã được kiểm tra.

```ts
for (const fixture of ruleFixtures) {
  test(`${fixture.kind} implements shared access contract`, () => {
    const rule = fixture.create();

    expect(rule.kind).toBe(fixture.kind);

    const denied = rule.decide(fixture.course, {
      enrollmentConfirmed: false,
      nowUtcMs: 1_500
    });

    expect(denied).toEqual({
      allowed: false,
      reason: "NOT_ENROLLED"
    });
  });
}
```

Bộ test chung chỉ kiểm một bất biến chung. Cần thêm test riêng cho từng policy để bảo vệ **quy tắc biến thể** và các điểm biên. Không dùng fixture chỉ kiểm `kind` để kết luận hành vi đã đúng.

## 17. Test completeness và duplicate registration

Một test có thể đối chiếu tập cặp dự kiến với tập cặp đã đăng ký:

```ts
const expectedCourseRulePairs = new Set([
  "RECORDED:RECORDED",
  "LIVE:LIVE",
  "MENTORED:MENTORED"
]);

const registeredCourseRulePairs = new Set(
  ruleFixtures.map(fixture => `${fixture.kind}:${fixture.create().kind}`)
);

test("mọi course kind có đúng rule kind theo contract", () => {
  expect(registeredCourseRulePairs).toEqual(
    expectedCourseRulePairs
  );
});
```

Vì `Set` tự loại trùng, nếu cần phát hiện duplicate registration thì phải kiểm **danh sách trước khi chuyển thành Set**:

```ts
function findDuplicates(values: readonly string[]): string[] {
  const seen = new Set<string>();
  const duplicates = new Set<string>();

  for (const value of values) {
    if (seen.has(value)) {
      duplicates.add(value);
    } else {
      seen.add(value);
    }
  }

  return [...duplicates];
}
```

Trong một factory map thông thường, key object không thể có hai property cùng tên sau khi parse JavaScript object literal — giá trị sau có thể ghi đè giá trị trước. Nếu registry được tạo từ array plugin hoặc config, **duplicate key phải được kiểm tra trước khi dựng Map/object** để không mất dấu.

## 18. Kiểm tra dữ liệu runtime và phiên bản

TypeScript giúp kiểm tra compile-time, nhưng dữ liệu có thể đến từ:

- Database cũ.
- JSON API.
- Message queue.
- Plugin.
- Cấu hình triển khai.
- Dữ liệu import từ đối tác.

Một `kind` mới như `COHORT` có thể xuất hiện **trước khi service đã cập nhật registry**. Nếu ép kiểu:

```ts
const course = JSON.parse(payload) as CourseSpec;
```

thì TypeScript không kiểm tra runtime. Dữ liệu không hợp lệ có thể đi vào factory và chọn nhầm nhánh.

### Cách xử lý

- Validate schema trước khi tạo domain object.
- Xử lý discriminator chưa biết bằng lỗi rõ ràng.
- Không mặc định unknown kind thành `RECORDED` hoặc loại cũ.
- Có chính sách version cho payload/schema.
- Nếu hệ thống hỗ trợ rolling deployment, xác định service phiên bản cũ xử lý record loại mới thế nào.
- Test dữ liệu cũ và mới trong thời gian migration.
- Ghi metric/log có phân loại để phát hiện registration hoặc kind chưa hỗ trợ.

**Một cặp thiếu do deploy lệch version là rủi ro runtime**, không chỉ là lỗi compiler.

## 19. Đừng dùng tên lớp làm contract duy nhất

Một convention như:

```text
RecordedCourse ↔ RecordedAccessRule
LiveCourse     ↔ LiveAccessRule
MentoredCourse ↔ MentoredAccessRule
```

giúp con người đọc, nhưng rename class hoặc package có thể làm mapping động hỏng nếu code dựa vào chuỗi tên.

Tránh tự ghép tên:

```ts
const ruleName = course.constructor.name.replace("Course", "AccessRule");
```

Cách này dễ vỡ khi minify, đổi tên, namespace, plugin hoặc class trùng tên. Hãy dùng **discriminator ổn định hoặc registry được kiểm kiểu**. Tên class có thể thay đổi vì refactoring mà không làm đổi domain kind.

## 20. Parallel hierarchy và Shotgun Surgery

Nếu thêm `COHORT` phải sửa:

- `Course` hierarchy.
- `AccessRule` hierarchy.
- `CourseFactory`.
- `AccessRuleFactory`.
- `CourseRegistry`.
- API mapping.
- Notification policy.
- Các test tương ứng.

thì thay đổi một biến thể đã lan ra nhiều nơi. Đây có thể là biểu hiện **Shotgun Surgery**.

Tuy nhiên, không phải mọi thay đổi nhiều file đều là smell. Thêm một loại mới có thể cần cập nhật **schema, serializer, policy, UI và test** vì các boundary thực sự khác nhau. Cần xác định:

- Những nơi sửa vì **hợp đồng thật**.
- Những nơi sửa chỉ vì **mapping ngầm giữa hai cây**.
- Những nơi có thể được compiler/registry/test phát hiện tự động.
- Những nơi cần thay đổi cùng nhau vì invariant chung.

Mục tiêu refactoring không phải giảm số file bằng mọi giá. Mục tiêu là **làm quan hệ biến thể rõ và giảm khả năng bỏ sót**.

## 21. Khi nào nên giữ hai hierarchy song song?

Giữ có thể hợp lý khi:

- Hai cây biểu diễn **hai khái niệm độc lập** và mỗi bên có trách nhiệm rõ.
- Quan hệ cặp là một phần của contract domain, không chỉ do naming convention.
- Mapping được tập trung và kiểm tra đầy đủ.
- Thêm một biến thể phải cập nhật hai bên vì cả hai thật sự cần logic riêng.
- Test bảo vệ mọi cặp được hỗ trợ và mọi cặp bị cấm quan trọng.
- Chi phí composition/registry mới sẽ lớn hơn lợi ích thực tế.

Ví dụ `Course` và `AccessRule` có thể là hai hierarchy riêng nếu một course có thể được cấu hình với một policy độc lập, có version và được tái sử dụng theo tenant. Việc tồn tại hai cây không tự nó là vấn đề.

## 22. Khi nào nên thay bằng composition?

Composition phù hợp khi hai lớp chỉ bị ghép cặp để tái sử dụng hoặc chọn một hành vi, nhưng không cần có quan hệ kế thừa song song.

Ví dụ thay:

```ts
class RecordedCourse extends CourseBase {}
class RecordedAccessRule extends AccessRuleBase {}
```

bằng:

```ts
type Course = Readonly<{
  kind: CourseKind;
  courseId: string;
  accessRule: CourseAccessRule;
}>;
```

hoặc một use case nhận hai thành phần:

```ts
function decideCourseAccess(
  course: CourseSpec,
  rule: CourseAccessRule,
  context: AccessContext
): AccessDecision {
  if (rule.kind !== course.kind) {
    throw new Error("COURSE_RULE_MISMATCH");
  }

  return rule.decide(course, context);
}
```

Cách này làm quan hệ ghép cặp **tường minh tại composition boundary**. Tuy nhiên, nếu mọi caller tự ghép cặp, mapping lại bị phân tán. Hãy tập trung việc tạo tổ hợp tại factory/container có trách nhiệm và test đầy đủ.

## 23. Khi nào dùng một registry thay cho cây thứ hai?

Nếu hierarchy thứ hai chỉ tồn tại để ánh xạ một loại sang một policy, có thể dùng:

- Một hierarchy domain cho các loại course.
- Một registry `CourseKind → AccessPolicyFactory`.
- Các policy độc lập theo capability.
- Contract test kiểm mọi kind.

Điều này loại bỏ một lớp kế thừa chỉ dùng để lặp discriminator, nhưng **không bắt buộc** nếu các policy thật sự có trạng thái/lifecycle riêng hoặc cần mở rộng qua plugin.

Đừng thay một hierarchy bằng một object cấu hình khổng lồ nếu mỗi policy có thuật toán, dependency và lifecycle phức tạp. **Chọn cấu trúc theo trách nhiệm và cách thay đổi**, không theo số dòng.

## 24. Cảnh báo về cặp hợp lệ nhưng hành vi không tương thích

Một registry có đủ mọi key vẫn có thể sai:

```ts
const pairs = {
  "INVOICE:PDF": new AttendancePdfExporter(),
  "ATTENDANCE:CSV": new AttendanceCsvExporter()
};
```

Cặp `INVOICE:PDF` có mặt nhưng gắn exporter sai. Cần kiểm tra **behavior của implementation**, không chỉ sự tồn tại của key.

Một số cách:

- Contract test cho từng cặp.
- Golden/snapshot test cho format đầu ra khi phù hợp.
- Schema validation cho output.
- Test dữ liệu mẫu có giá trị phân biệt giữa các loại.
- Test quyền và trường dữ liệu được phép xuất.
- Kiểm mapping key với class/handler thực tế trong registry.

Snapshot test không thay thế kiểm tra ngữ nghĩa. Một snapshot có thể được cập nhật để hợp thức hóa output sai nếu reviewer không hiểu contract.

## 25. Đánh giá số biến thể theo thời gian

Số lượng variant hiện tại là ảnh chụp tại một thời điểm. Cần xem thêm **xu hướng thay đổi**:

- Bao nhiêu biến thể mới được thêm trong các release gần đây?
- Một biến thể mới có luôn kéo theo một subclass ở cây kia?
- Có biến thể nào dùng chung implementation không?
- Có cặp nào bị loại bỏ hoặc ngừng hỗ trợ?
- Có version cũ còn phải được giữ tương thích?
- Một hierarchy tăng nhanh hơn hierarchy còn lại vì domain đang mở rộng khác hướng?

Không dùng một tỷ lệ như “hai cây phải có số subclass bằng nhau qua mọi release”. Hợp đồng có thể thay đổi từ một-một sang một-nhiều. Khi điều đó xảy ra, **mô hình dữ liệu và phép kiểm cần được cập nhật**, không ép hệ thống về quy tắc cũ.

### Ví dụ xu hướng

| Phiên bản | Course kinds | Access policies | Quan hệ |
| --- | ---: | ---: | --- |
| V1 | 2 | 2 | Một-một |
| V2 | 3 | 3 | Một-một |
| V3 | 4 | 3 | Một policy dùng chung cho hai kind |
| V4 | 4 | 5 | Một kind có policy mặc định và policy theo version |

Số lượng khác nhau ở V3/V4 có thể hợp lệ. Cần thay contract từ “một-một” sang mapping có cardinality phù hợp, không coi đó là lỗi tự động.

## 26. Chỉ số và bằng chứng để review

| Chỉ số/tín hiệu | Câu hỏi nó giúp trả lời | Giới hạn |
| --- | --- | --- |
| Số biến thể duy nhất mỗi hierarchy | Mỗi cây đang có bao nhiêu loại? | Không chứng minh mapping |
| Số cặp kỳ vọng | Domain yêu cầu bao nhiêu cặp? | Phải có contract đáng tin |
| Số cặp thiếu | Có tổ hợp được hỗ trợ nhưng chưa triển khai? | Chỉ đúng khi expected set đầy đủ |
| Số cặp thừa | Có tổ hợp ngoài chính sách? | Có thể là feature flag/version |
| Duplicate registrations | Một key có nhiều implementation? | Cần kiểm trước khi Map ghi đè |
| Số caller có `instanceof`/switch | Caller biết bao nhiêu chi tiết subtype? | Có thể là dispatch hợp lệ |
| Số factory phải sửa khi thêm variant | Mức độ lan truyền mapping | Một số boundary phải cập nhật có chủ đích |
| Số lỗi “unsupported pair” ở runtime | Cặp bị bỏ sót hoặc client gửi tổ hợp sai | Phải phân biệt client invalid với code thiếu |
| Co-change giữa hai hierarchy | Hai cây có phụ thuộc thay đổi? | Commit format/migration gây nhiễu |
| Số test theo cặp | Coverage của các đường kết hợp | Số lượng test không nói chất lượng assertion |
| Tỷ lệ cặp được contract test | Mức kiểm tra hợp đồng | Không thay integration/security test |
| Thời gian thêm một variant | Chi phí mở rộng thực tế | Phụ thuộc độ phức tạp nghiệp vụ |

**Không có ngưỡng số học phổ quát** để kết luận Parallel Inheritance Hierarchies. Một cặp hierarchy nhỏ, mapping rõ và test tốt có thể chấp nhận được. Một registry có 100% key nhưng mapping sai vẫn là thiết kế nguy hiểm.

## 27. Refactoring từng bước

1. **Ghi rõ hai trục hoặc hai hierarchy.** Liệt kê variant theo discriminator ổn định, không chỉ tên class.
2. **Xác định cardinality.** Mỗi A có đúng một B, nhiều B hay không cần B?
3. **Lập contract pair set.** Liệt kê cặp hợp lệ, không hỗ trợ và chưa quyết định.
4. **Kiểm hiện trạng.** Tạo danh sách pair từ registry/factory/code hiện tại.
5. **So sánh tập.** Tính `missing`, `unexpected`, duplicate và mapping sai.
6. **Tìm caller.** Xác định nơi tự ghép cặp hoặc phân nhánh theo subtype.
7. **Viết contract test trước khi đổi cấu trúc.** Kiểm cả cặp hợp lệ và các cặp bị từ chối quan trọng.
8. **Chọn giải pháp.** Giữ hierarchy, dùng composition, registry, capability hoặc mapping table.
9. **Chuyển factory trước caller.** Có một điểm tạo tổ hợp đáng tin, tránh để mỗi caller tự ghép.
10. **Xử lý unknown kind và version.** Không dùng fallback đoán.
11. **Chạy test và kiểm persistence/API.** Đặc biệt dữ liệu cũ, rolling deployment và plugin.
12. **Đánh giá sau refactor.** Thêm biến thể mới có còn cần sửa nhiều nơi không? Cặp thiếu có bị phát hiện sớm không? Có tạo registry/abstraction quá phức tạp không?

### Mẫu ghi chú trong pull request

```text
Hai chiều/hierarchy:
  A: [...]
  B: [...]

Cardinality:
  [one-to-one / one-to-many / multi-axis]

Variant sets:
  A = [...]
  B = [...]

Expected pairs:
  [...]

Implemented pairs:
  [...]

Validation:
  missing = [...]
  unexpected = [...]
  duplicates = [...]
  behavior mismatches = [...]

Unsupported pairs:
  [explicitly documented]

Chosen design:
  [keep hierarchy / composition / registry / capability]

Tests:
  [all supported pairs / important unsupported pairs /
   runtime unknown kind / integration / version compatibility]

Evidence and limitations:
  [...]
```

## 28. Bài tập thực hành: loại báo cáo và định dạng xuất

Một nền tảng học trực tuyến xuất ba loại báo cáo:

- `INVOICE`: báo cáo hóa đơn.
- `ATTENDANCE`: báo cáo điểm danh.
- `CERTIFICATE`: báo cáo chứng nhận.

Ba định dạng:

- `PDF`
- `CSV`
- `HTML`

Hợp đồng sản phẩm giả định:

| Report | PDF | CSV | HTML |
| --- | --- | --- | --- |
| INVOICE | Hỗ trợ | Không hỗ trợ | Hỗ trợ |
| ATTENDANCE | Hỗ trợ | Hỗ trợ | Không hỗ trợ |
| CERTIFICATE | Hỗ trợ | Không hỗ trợ | Hỗ trợ |

Code registry hiện tại:

```ts
type ReportKind = "INVOICE" | "ATTENDANCE" | "CERTIFICATE";
type ExportFormat = "PDF" | "CSV" | "HTML";

const exporters = {
  "INVOICE:PDF": "InvoicePdfExporter",
  "INVOICE:HTML": "InvoiceHtmlExporter",
  "ATTENDANCE:PDF": "AttendancePdfExporter",
  "CERTIFICATE:PDF": "CertificatePdfExporter",
  "CERTIFICATE:HTML": "CertificateHtmlExporter"
} as const;
```

### Câu hỏi

1. Tính số biến thể mỗi chiều và kích thước tích Descartes.
2. Tính số cặp được hỗ trợ theo contract.
3. Registry hiện thiếu cặp nào?
4. Những cặp nào phải được đánh dấu `UNSUPPORTED`, và vì sao không được fallback sang PDF?
5. Nếu thêm `XML`, số cặp lý thuyết tăng bao nhiêu? Có phải mọi report đều phải hỗ trợ XML không?
6. Nếu `ATTENDANCE:PDF` được đăng ký nhầm `InvoicePdfExporter`, phép kiểm key có phát hiện không?
7. Viết hàm tính `missingPairs` và `unexpectedPairs` từ hai tập expected/implemented.
8. Thiết kế contract test để xác nhận nội dung PDF điểm danh thật sự là điểm danh.
9. Nếu mỗi report có policy riêng về trường dữ liệu được phép xuất, policy đó nên nằm ở đâu?
10. Nếu một report có thể xuất PDF theo hai phiên bản schema, đây là biến thể mới của format, của report hay một trục version riêng?
11. Nêu một lý do hợp lệ để giữ hai hierarchy song song và một lý do nên chuyển sang composition.
12. Đề xuất cách xử lý khi client gửi `CERTIFICATE:CSV` dù cặp này không được hỗ trợ.

### Gợi ý đối chiếu

- Có **3 loại report**, **3 format**, nên tích Descartes có **9 cặp**.
- Contract hỗ trợ **6 cặp**.
- Registry hiện thiếu `ATTENDANCE:CSV`.
- `INVOICE:CSV`, `ATTENDANCE:HTML`, `CERTIFICATE:CSV` là **không hỗ trợ có chủ đích** theo bảng.
- Thêm `XML` làm không gian lý thuyết tăng từ `3 × 3 = 9` lên `3 × 4 = 12`, tức thêm **3 cặp lý thuyết**. Số cặp supported chỉ tăng nếu sản phẩm quyết định hỗ trợ.
- Key `ATTENDANCE:PDF` có thể tồn tại dù trỏ nhầm class; cần test hành vi và output.
- Không fallback `CERTIFICATE:CSV` sang PDF vì client yêu cầu format khác; cần trả lỗi unsupported rõ.
- Quyền dữ liệu được xuất có thể thuộc report policy/use case; renderer chỉ nên chịu trách nhiệm định dạng output nếu đó là ranh giới đã chọn.
- Version schema có thể là một trục độc lập nếu có lifecycle/compatibility riêng; không nhân subclass cho mọi tổ hợp nếu registry/policy đủ rõ.
- Quyết định thiết kế phải giải thích trách nhiệm, caller và chi phí thay đổi, không chỉ đếm class.

## 29. Ghi nhớ

**Kiểm chứng số lượng biến thể và tính đầy đủ của các cặp kết hợp là kiểm tra một quan hệ, không phải phép đếm lớp đơn giản.**

Với hai hierarchy ghép một-một, cần xác minh **mọi biến thể có đúng đối tác, không trùng, không sai mapping và không có orphan ngoài contract**. Với nhiều chiều, hãy tính tích Descartes để hiểu không gian lý thuyết, rồi xác định tập `R` gồm **những cặp thực sự được hỗ trợ**. Các cặp không hỗ trợ phải được biểu diễn rõ, còn cặp chưa quyết định hoặc chưa triển khai không được che bằng fallback.

Trước khi kết luận một Parallel Inheritance Hierarchies là smell, hãy hỏi:

1. **Hai cây có thật sự phải phát triển song song vì cùng một trách nhiệm, hay chúng là hai khái niệm độc lập?**
2. **Cardinality một-một, một-nhiều hay nhiều chiều đã được xác nhận chưa?**
3. **Tập cặp kỳ vọng và tập cặp implementation có khớp nhau không?**
4. **Có cặp thiếu, cặp thừa, registration trùng hoặc mapping sai không?**
5. **Test có kiểm hành vi của từng cặp và các tổ hợp không hỗ trợ quan trọng không?**
6. **Registry/composition có giảm phụ thuộc mà không tạo abstraction hoặc cấu hình phức tạp quá mức không?**

Đích đến không phải làm cho hai cây luôn có cùng số lớp con hoặc triển khai mọi tổ hợp có thể tưởng tượng. Đích đến là **quan hệ giữa các biến thể được khai báo tường minh, kiểm chứng được và thay đổi có kiểm soát**, để một loại mới không âm thầm tạo ra cặp thiếu, ghép nhầm hành vi hoặc lan truyền sửa đổi ngoài ý muốn.
