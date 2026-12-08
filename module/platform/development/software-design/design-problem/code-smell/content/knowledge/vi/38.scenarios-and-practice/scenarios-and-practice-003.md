# Thiết kế kiểu giá trị cho dữ liệu có quy tắc hợp lệ riêng

> **Chương:** Tình huống và thực hành  
> **Trọng tâm:** Email, mã khóa học, phần trăm, tiền tệ và khoảng thời gian thường được biểu diễn bằng string, number hoặc nhiều tham số rời rạc. Cách biểu diễn này cho phép giá trị không hợp lệ đi sâu vào hệ thống và khiến mỗi caller tự kiểm tra theo một cách. Bài học hướng dẫn tạo **value object** để gom dữ liệu với invariant và hành vi thuộc về khái niệm đó; phân biệt validation ở boundary với invariant domain; thiết kế factory, equality và immutability; đồng thời refactor an toàn từ primitive.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận ra primitive obsession khi primitive đại diện cho khái niệm domain có quy tắc riêng.
2. Xác định invariant và giới hạn hợp lệ trước khi tạo kiểu mới.
3. Thiết kế value object bất biến với constructor/factory có kiểm tra hợp lệ.
4. Phân biệt equality theo giá trị với identity của entity.
5. Đặt parsing/normalization ở đúng boundary và ngăn dữ liệu không tin cậy tạo object sai.
6. Refactor caller từ primitive sang value object mà giữ API, persistence và serialization contract cần thiết.
7. Viết test cho valid/invalid values, equality, boundary conditions và behavior nghiệp vụ.

## 1. Khi primitive không còn diễn tả đủ ý nghĩa

String chỉ nói dữ liệu là chuỗi. Nó không nói chuỗi đó là email, course code, currency code hay token có format riêng. Number không cho biết đó là phần trăm, số tiền, số phút hay số lần retry.

~~~typescript
function enrollLearner(
  learnerId: string,
  courseId: string,
  email: string
): Promise<void> {
  // ...
}
~~~

Compiler không thể ngăn truyền nhầm courseId vào learnerId. Function cũng không thể giả định email đã được validate. Mỗi caller có thể trim, lowercase hoặc kiểm tra format theo cách khác nhau.

Một cách phân biệt kiểu ở compile time:

~~~typescript
type LearnerId = string & { readonly __brand: "LearnerId" };
type CourseId = string & { readonly __brand: "CourseId" };
~~~

Brand type giúp compiler phân biệt primitive đã được tạo qua constructor hợp lệ, nhưng alias không kiểm tra runtime. Value object đầy đủ thường gồm dữ liệu được bảo vệ, cách tạo hợp lệ, equality và hành vi có ý nghĩa.

**Value object** được định nghĩa bởi giá trị và thuộc tính của nó, không có identity riêng tồn tại xuyên thời gian. Hai Percentage có cùng giá trị hợp lệ được xem là bằng nhau.

## 2. Khi nào nên tạo value object?

Không phải mọi string hoặc number đều cần class riêng. Tạo value object khi khái niệm có một hoặc nhiều đặc điểm:

- Có invariant cần đúng ở mọi nơi sử dụng.
- Có normalization thống nhất, ví dụ trim hoặc canonical form.
- Có phép so sánh, tính toán hoặc hành vi riêng.
- Dễ bị nhầm với primitive khác cùng kiểu.
- Nhiều caller lặp lại validation hoặc xử lý cùng khái niệm.
- Lỗi biểu diễn có thể gây hậu quả nghiệp vụ đáng kể.

| Primitive hiện tại | Khái niệm | Quy tắc có thể thuộc value object |
| --- | --- | --- |
| number | Percentage | Từ 0 đến 100, quy tắc rounding rõ. |
| string | CourseCode | Format, casing, độ dài, ký tự cho phép. |
| string | EmailAddress | Trim, format và canonicalization theo policy. |
| number | PositiveDuration | Đơn vị và giới hạn dương. |
| number + string | Money | Amount và currency, phép cộng cùng currency. |
| Date + Date | DateRange | Start không sau end, semantics inclusive/exclusive. |
| string | LearnerId | Không rỗng, format/namespace đúng. |

Không cần tạo object cho mọi biến đếm nội bộ hoặc giá trị chỉ dùng một lần, không có invariant và không tạo nhầm lẫn. Abstraction không có quy tắc hoặc behavior có thể chỉ làm tăng indirection.

## 3. Bắt đầu từ invariant, không bắt đầu từ class

Trước khi viết EmailAddress, trả lời:

1. Giá trị hợp lệ là gì?
2. Có normalization nào được phép không?
3. Có giá trị đặc biệt như unknown/empty không?
4. Equality dựa trên representation hay canonical value?
5. Có phép toán nào cần bảo vệ invariant?
6. Ai sở hữu policy và policy có thay đổi theo tenant/locale không?

Ví dụ với Percentage:

- Giá trị lưu dưới dạng số phần trăm, không phải ratio từ 0 đến 1.
- Miền hợp lệ là 0–100.
- Không tự động làm tròn khi tạo value; rounding thuộc policy tính toán hoặc hiển thị.
- Hai giá trị bằng nhau khi numeric value bằng nhau theo precision đã chọn.

Nếu chưa thống nhất đơn vị hoặc rounding, việc tạo class chỉ đóng gói sự mơ hồ.

## 4. Value object bất biến

Immutability giúp invariant đã kiểm tra không bị phá sau khi object được tạo.

~~~typescript
export class Percentage {
  private constructor(private readonly amount: number) {}

  static create(amount: number): Percentage {
    if (!Number.isFinite(amount) || amount < 0 || amount > 100) {
      throw new RangeError("Percentage must be between 0 and 100");
    }
    return new Percentage(amount);
  }

  value(): number {
    return this.amount;
  }

  equals(other: Percentage): boolean {
    return this.amount === other.amount;
  }
}
~~~

Constructor private buộc caller đi qua factory. Readonly ngăn thay đổi field sau khi tạo. Number.isFinite loại NaN và infinities; chỉ kiểm tra nhỏ hơn 0/lớn hơn 100 không đủ vì NaN không thỏa hai phép so sánh đó.

### 4.1. Vì sao không public setter?

Nếu caller có thể setValue(150), object rời khỏi trạng thái hợp lệ sau constructor. Với value object, thay đổi giá trị thường tạo instance mới:

~~~typescript
const current = Percentage.create(72);
const next = Percentage.create(75);
~~~

Hai object có lifecycle độc lập và không chia sẻ mutable state.

## 5. Factory và cách biểu diễn lỗi tạo value

Có hai lựa chọn thường gặp:

- Throw exception khi input không hợp lệ.
- Trả về Result/discriminated union nếu validation failure là expected outcome cần caller xử lý tường minh.

### 5.1. Factory dùng exception

~~~typescript
class CourseCode {
  private constructor(readonly value: string) {}

  static create(raw: string): CourseCode {
    const normalized = raw.trim().toUpperCase();
    if (!/^[A-Z]{2,5}-[0-9]{3,6}$/.test(normalized)) {
      throw new Error("Invalid course code");
    }
    return new CourseCode(normalized);
  }
}
~~~

Factory chuẩn hóa một lần và object chỉ chứa canonical representation. Cách này phù hợp khi caller đã có contract exception hoặc lỗi sẽ được map tại boundary.

### 5.2. Factory trả Result

~~~typescript
type Result<T, E> =
  | { ok: true; value: T }
  | { ok: false; error: E };

type CourseCodeError = {
  kind: "INVALID_COURSE_CODE";
  input: string;
};

class CourseCode {
  private constructor(readonly value: string) {}

  static create(raw: string): Result<CourseCode, CourseCodeError> {
    const normalized = raw.trim().toUpperCase();
    if (!/^[A-Z]{2,5}-[0-9]{3,6}$/.test(normalized)) {
      return {
        ok: false,
        error: { kind: "INVALID_COURSE_CODE", input: raw }
      };
    }
    return { ok: true, value: new CourseCode(normalized) };
  }
}
~~~

Result hữu ích khi form hoặc use case cần hiển thị lỗi field mà không dùng exception cho luồng bình thường. Không đưa raw input nhạy cảm vào logs/telemetry chỉ vì error object giữ nó.

## 6. Validation ở boundary và invariant bên trong domain

Input từ HTTP, message queue, file import, database cũ hoặc CLI đều là dữ liệu không tin cậy cho đến khi được parse.

Quy trình thường dùng:

1. Parse cấu trúc transport (JSON shape, field presence, primitive type).
2. Chuyển primitive thành value object qua factory.
3. Map lỗi tạo value thành response/validation result phù hợp.
4. Truyền value object đã hợp lệ vào domain operation.

~~~typescript
type EnrollRequestDto = {
  courseCode: string;
};

async function handleEnroll(dto: EnrollRequestDto) {
  const result = CourseCode.create(dto.courseCode);
  if (!result.ok) {
    return {
      status: 400,
      body: { code: "INVALID_COURSE_CODE" }
    };
  }
  return enrollmentService.enroll(result.value);
}
~~~

Không chỉ validate ở controller rồi để domain nhận string tự do. Internal callers, jobs và tests có thể bỏ qua controller. Domain API nên yêu cầu kiểu hợp lệ hoặc tự tạo value qua factory.

### 6.1. Validation không phải tất cả đều thuộc value object

- **Value invariant:** Percentage không vượt 100.
- **Entity/business invariant:** learner chỉ được enroll khi course đang mở và còn chỗ.
- **Contextual rule:** email có được phép dùng cho tenant này hay không.
- **Transport validation:** JSON field có đúng kiểu string không.

EmailAddress có thể hợp lệ về format nhưng chưa chắc được phép dùng trong tenant hoặc đã được xác minh ownership. Không nhét mọi business rule vào value object.

## 7. Equality theo giá trị

Value object không cần identity. Equality nên dựa trên các thuộc tính tạo nên ý nghĩa của value.

~~~typescript
class DateRange {
  private constructor(
    private readonly startMs: number,
    private readonly endExclusiveMs: number
  ) {}

  static create(start: Date, endExclusive: Date): DateRange {
    const startMs = start.getTime();
    const endMs = endExclusive.getTime();
    if (
      !Number.isFinite(startMs) ||
      !Number.isFinite(endMs) ||
      startMs >= endMs
    ) {
      throw new RangeError("Invalid date range");
    }
    return new DateRange(startMs, endMs);
  }

  contains(value: Date): boolean {
    const time = value.getTime();
    return time >= this.startMs && time < this.endExclusiveMs;
  }

  equals(other: DateRange): boolean {
    return this.startMs === other.startMs &&
      this.endExclusiveMs === other.endExclusiveMs;
  }
}
~~~

Ví dụ dùng khoảng nửa mở [start, endExclusive), thuận tiện cho các khoảng liền nhau không chồng lấn. Đây là domain choice; hệ thống khác có thể cần inclusive end hoặc date-only semantics. Lưu timestamp primitive giúp tránh lộ Date mutable reference.

## 8. Value object nhiều thuộc tính: Money

Không biểu diễn tiền bằng một number không có currency. 100 có thể là 100 VND hoặc 100 USD; cộng hai số mà bỏ currency có thể tạo kết quả sai.

~~~typescript
type CurrencyCode = "VND" | "USD" | "EUR";

class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode
  ) {}

  static create(minorUnits: bigint, currency: CurrencyCode): Money {
    return new Money(minorUnits, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Cannot add different currencies");
    }
    return Money.create(
      this.minorUnits + other.minorUnits,
      this.currency
    );
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }
}
~~~

Ví dụ dùng minor units để tránh floating-point rounding trong phép toán tiền. Cách biểu diễn phụ thuộc currency exponent và domain; VND thường không dùng cùng số chữ số thập phân như USD. Nếu cần exchange rate, đó là domain operation riêng có nguồn tỷ giá, thời điểm và rounding policy.

Không giả định mọi currency đều có hai chữ số thập phân. Định nghĩa currency metadata theo chuẩn và policy được hệ thống hỗ trợ.

## 9. Value object cho khoảng và đơn vị

Primitive number thường thiếu đơn vị. Duration 30 có thể là giây, phút hoặc ngày.

~~~typescript
class DurationMinutes {
  private constructor(readonly value: number) {}

  static create(value: number): DurationMinutes {
    if (!Number.isInteger(value) || value < 0) {
      throw new RangeError("Duration must be a non-negative integer");
    }
    return new DurationMinutes(value);
  }

  toSeconds(): number {
    return this.value * 60;
  }
}
~~~

Tên kiểu làm đơn vị hiển thị ngay trong API. Khi hệ thống có nhiều đơn vị, tránh implicit conversion và đặt operation conversion rõ ràng.

## 10. Value object và entity khác nhau thế nào?

| Tiêu chí | Value object | Entity |
| --- | --- | --- |
| Identity | Không có identity riêng. | Có identity ổn định. |
| Equality | So sánh giá trị/thuộc tính. | Thường so sánh identity. |
| Thay đổi | Thay bằng instance mới. | Có lifecycle và state thay đổi. |
| Ví dụ | Money, Percentage, DateRange, EmailAddress. | Learner, Course, Enrollment. |
| Vai trò | Diễn tả một giá trị có invariant. | Có danh tính và hành vi qua thời gian. |

CourseCode có thể là value object, trong khi Course là entity. Course có thể đổi title nhưng vẫn là cùng course; hai CourseCode giống nhau có thể biểu diễn cùng một code value mà không phải cùng entity.

## 11. Primitive obsession và refactoring an toàn

Giả sử nhiều function nhận startDate và endDate kiểu Date; một số caller đảo thứ tự, một số cho phép khoảng rỗng, số khác không.

Đừng thay toàn bộ chữ ký cùng lúc nếu có nhiều consumer.

### 11.1. Refactor theo bước

1. Ghi lại format, timezone và inclusive/exclusive semantics hiện tại.
2. Thêm characterization tests cho các caller và boundary cases.
3. Tạo DateRange factory với invariant đã thống nhất.
4. Chuyển một use case/caller sang value object.
5. Giữ adapter chuyển từ primitive cũ sang value mới trong giai đoạn tương thích.
6. Tìm caller còn truyền primitive và migrate từng nhóm.
7. Xóa API cũ khi không còn consumer và contract migration hoàn tất.

### 11.2. Không làm thay đổi semantics vô tình

Nếu code cũ coi end date là inclusive và value object mới dùng end-exclusive, số kết quả sẽ thay đổi. Refactor cần giữ behavior trước hoặc phê duyệt thay đổi nghiệp vụ riêng.

## 12. Serialization và persistence boundary

Value object thường được serialize thành primitive hoặc DTO. Không serialize implementation detail như prototype/class name trừ khi contract yêu cầu.

~~~typescript
type MoneyDto = {
  minorUnits: string;
  currency: CurrencyCode;
};

function toDto(money: Money): MoneyDto {
  return {
    minorUnits: money.minorUnits.toString(),
    currency: money.currency
  };
}

function fromDto(dto: MoneyDto): Money {
  if (!/^-?\d+$/.test(dto.minorUnits)) {
    throw new Error("Invalid minorUnits");
  }
  return Money.create(BigInt(dto.minorUnits), dto.currency);
}
~~~

BigInt không serialize trực tiếp bằng JSON.stringify; dùng string hoặc representation theo API contract. Khi đọc từ database, tái tạo value object qua factory để kiểm tra invariant, nhất là dữ liệu cũ có thể không hợp lệ.

### 12.1. Không tin dữ liệu chỉ vì nó đến từ database

Schema cũ, manual SQL, migration bug hoặc data import có thể tạo giá trị sai. Persistence adapter nên xử lý parse failure có context, log an toàn và quyết định quarantine/repair theo policy; đừng lặng lẽ ép giá trị về default.

## 13. Testing value object

Test nên xác minh invariant và semantics, không chỉ test rằng constructor chạy.

~~~typescript
describe("Percentage", () => {
  it.each([0, 25, 72.5, 100])("accepts %s", value => {
    expect(Percentage.create(value).value()).toBe(value);
  });

  it.each([-1, 100.01, NaN, Infinity, -Infinity])(
    "rejects %s",
    value => {
      expect(() => Percentage.create(value)).toThrow(RangeError);
    }
  );

  it("compares by value", () => {
    const first = Percentage.create(75);
    const second = Percentage.create(75);
    expect(first).not.toBe(second);
    expect(first.equals(second)).toBe(true);
  });
});
~~~

### 13.1. Test boundary và normalization

Với CourseCode, test lowercase/whitespace được canonicalize như policy, format sai bị từ chối và serialization round-trip giữ cùng value.

### 13.2. Test phép toán

Với Money, test cộng cùng currency, từ chối khác currency, số âm nếu policy không cho phép, overflow/range nếu representation có giới hạn, và rounding/exchange policy ở domain service tương ứng.

### 13.3. Property-based tests khi có ích

Với range/percentage, property-based test có thể sinh nhiều input để xác minh invariant như 0 <= value <= 100, range chứa start và không chứa endExclusive. Dùng khi không gian input lớn hoặc edge cases dễ bị bỏ sót; không bắt buộc cho mọi kiểu nhỏ.

## 14. Những sai lầm khi thiết kế value object

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Tạo class chỉ bọc một string không có rule. | Tăng indirection nhưng không tăng safety. | Chỉ tạo khi có semantics/invariant. |
| Public constructor/setter. | Caller tạo hoặc làm object thành invalid. | Private constructor, factory, immutable state. |
| Validate ở UI duy nhất. | Job/API khác có thể bỏ qua. | Parse tại boundary và domain type an toàn. |
| Nhét business context vào value. | Value object phụ thuộc service/repository. | Giữ invariant nội tại; contextual policy ở domain service/entity. |
| Equality theo object reference. | Hai value bằng nhau bị xem khác. | Implement equality theo semantic fields. |
| Dùng float cho tiền mà không policy. | Rounding sai. | Minor units/decimal type và currency rules. |
| Bỏ đơn vị khỏi number. | Nhầm phút/giây/percent. | Type name và conversion rõ. |
| Deserialize thẳng vào class. | Bỏ qua constructor invariant. | Parse DTO rồi gọi factory. |
| Canonicalize tùy tiện. | Thay đổi identity/semantics. | Chỉ normalize theo domain policy. |
| Đổi end-inclusive thành end-exclusive khi refactor. | Boundary behavior đổi. | Characterization tests và migration decision. |

## 15. Tình huống thực hành

### A — Course code

Nhiều caller tự uppercase và kiểm tra pattern course code. Tạo CourseCode nếu format là invariant chung; factory chuẩn hóa và domain operation nhận kiểu này.

### B — Email address

Một form trim email, một job không trim. Xác định canonicalization policy trước. Không tự lowercase local-part nếu domain/email policy của hệ thống không quy định điều đó.

### C — Percentage

Dashboard nhận giá trị 130 do một consumer tính sai. Percentage có thể chặn giá trị ngoài miền tại boundary tạo object; cần quyết định rõ rounding và dữ liệu legacy.

### D — Money

Hai service cộng amount nhưng một service dùng USD, một service dùng VND. Value object Money giữ currency cùng amount và từ chối phép cộng không tương thích.

### E — Date range

Một report dùng end-exclusive, một export dùng end-inclusive. Đừng ép chung một type trước khi thống nhất semantics; có thể tạo hai operation rõ hoặc chuyển đổi tại boundary.

### F — Duration

API nhận timeout 30 nhưng không rõ giây hay mili giây. Tạo type/unit rõ và adapter chuyển đổi sang primitive theo SDK.

### G — Learner ID và Course ID

Hai ID cùng là string nên dễ truyền nhầm. Branded/value types giúp compiler phát hiện mismatch; factory xác minh format ở boundary.

### H — Empty string

Một CourseCode rỗng được dùng để biểu diễn “chưa gán”. Xem đó có phải trạng thái domain hợp lệ không; có thể cần Option<CourseCode> thay vì value invalid.

### I — Locale

Một số format email/name phụ thuộc locale hoặc tenant. Không nhét policy thay đổi theo context vào global value object; truyền policy/context tới domain service.

### J — Currency precision

Team giả định mọi currency có hai decimal places. Định nghĩa currency metadata và rounding policy theo currency được hỗ trợ; không dùng float mặc định.

### K — Database legacy

Database có percentage 105 từ dữ liệu cũ. Khi hydrate, factory thất bại. Cần quarantine/repair/migration và telemetry; không âm thầm clamp về 100 nếu chưa có quyết định domain.

### L — API backward compatibility

SDK cũ gửi string course code. Adapter parse sang CourseCode; response có thể tiếp tục trả string để giữ contract trong giai đoạn migration.

### M — Equality

Hai Money instance cùng minor units và currency nhưng khác reference. Equality theo value trả true; object identity không liên quan.

### N — Mutable Date

Caller sửa Date sau khi tạo DateRange và làm invariant đổi. Lưu timestamp primitive hoặc defensive copy và không expose mutable reference.

### O — Identifier normalization

Trim/lowercase identifier có thể làm hai ID khác nhau trở thành một. Chỉ canonicalize khi domain contract xác nhận normalization đó an toàn.

### P — Value object không có behavior

Team tạo class LearnerName chỉ bọc string nhưng không có invariant, operation hoặc type-safety cần thiết. Cân nhắc giữ primitive cho đến khi có semantics thật.

### Q — Domain rule contextual

Email đúng format nhưng bị cấm với tenant cụ thể. Format thuộc EmailAddress; tenant permission thuộc domain policy/service.

### R — Refactor theo từng consumer

Một API có 12 callers. Chuyển một nhóm qua value object và dùng adapter cho nhóm cũ; theo dõi usage trước khi xóa primitive API.

## 16. Bài tập tự kiểm tra

### Bài 1 — Primitive hay value object?

Một retryCount chỉ là số local tăng trong vòng lặp. **Gợi ý:** Nếu không có invariant/domain semantics dùng chung, primitive có thể đủ.

### Bài 2 — ID cùng kiểu

Function nhận learnerId và courseId, cả hai đều string. **Gợi ý:** Branded/value types giúp tránh truyền nhầm; runtime factory vẫn cần xác minh input.

### Bài 3 — Percentage

Một API chấp nhận NaN vì chỉ kiểm tra nhỏ hơn 0 và lớn hơn 100. **Gợi ý:** Kiểm tra Number.isFinite và miền hợp lệ.

### Bài 4 — Equality

Hai Money instance cùng amount/currency nhưng === trả false. **Gợi ý:** Identity khác equality; implement equals theo semantic fields.

### Bài 5 — Money addition

Cộng 100 USD với 100 VND. **Gợi ý:** Từ chối nếu không có conversion operation với exchange rate/time/policy rõ.

### Bài 6 — DateRange

End date của hệ thống cũ inclusive, type mới end-exclusive. **Gợi ý:** Đây là behavior change; characterization tests và migration contract trước khi đổi.

### Bài 7 — Email normalization

Team muốn lowercase toàn bộ email. **Gợi ý:** Không tự giả định local-part normalization; xác định policy và canonical identity.

### Bài 8 — Empty value

String rỗng có nghĩa chưa có CourseCode. **Gợi ý:** Dùng optional/Option hoặc explicit state thay vì tạo CourseCode invalid.

### Bài 9 — Database hydration

Legacy row chứa percentage 140. **Gợi ý:** Parse thất bại cần quarantine/repair hoặc policy migration; không âm thầm clamp.

### Bài 10 — Validation ở controller

Job gọi domain service trực tiếp và bỏ qua controller validation. **Gợi ý:** Domain API phải yêu cầu value hợp lệ hoặc factory ở boundary của job.

### Bài 11 — Mutable Date

Caller thay đổi object Date sau khi đưa vào DateRange. **Gợi ý:** Defensive copy và không expose mutable reference.

### Bài 12 — Class chỉ bọc primitive

UserLabel chỉ chứa string, không rule hoặc behavior. **Gợi ý:** Chưa chắc cần value object; đánh giá type safety/semantics thật.

### Bài 13 — Currency precision

Hệ thống dùng amount * 100 cho mọi currency. **Gợi ý:** Currency exponent khác nhau; dùng metadata và monetary policy rõ.

### Bài 14 — Result hay exception

Form cần trả lỗi course code theo field. **Gợi ý:** Result/discriminated union có thể làm expected validation branch rõ; map thành field error ở boundary.

### Bài 15 — Contextual email rule

Email hợp lệ về format nhưng tenant không cho phép. **Gợi ý:** Không thuộc invariant nội tại của EmailAddress; kiểm tra ở domain policy.

### Bài 16 — Serialization

JSON stringify trực tiếp object chứa bigint. **Gợi ý:** BigInt không serialize trực tiếp; dùng string/DTO theo contract và parse lại qua factory.

### Bài 17 — Brand type

Developer cast raw as CourseId mà không factory. **Gợi ý:** Brand compile-time không bảo vệ runtime nếu bị bypass; giới hạn constructor/cast và dùng parsing boundary.

### Bài 18 — Migration nhiều caller

12 consumer cùng dùng primitive API. **Gợi ý:** Chuyển từng nhóm, adapter tương thích, theo dõi usage và xóa API cũ sau khi xác minh không còn caller.

## 17. Mẫu review value object

~~~text
Domain concept:
Primitive representation today:
Invariant / valid range:
Normalization policy:
Unit / currency / timezone:
Equality semantics:
Operations owned by the value:
Contextual rules kept outside:
Construction boundary:
Invalid-input representation:
Serialization / persistence mapping:
Existing callers:
Compatibility / migration plan:
Tests for valid, invalid and boundary values:
~~~

### 17.1. Checklist trước khi duyệt

- [ ] Đây là khái niệm domain có invariant/semantics thật?
- [ ] Quy tắc hợp lệ và đơn vị đã được định nghĩa?
- [ ] Constructor/factory ngăn tạo trạng thái invalid?
- [ ] State bất biến và không lộ mutable reference?
- [ ] Equality dựa trên semantic fields?
- [ ] Contextual business rules được đặt đúng nơi?
- [ ] Parse/serialization/persistence đều đi qua boundary có kiểm tra?
- [ ] Error mapping không làm mất caller contract?
- [ ] Tests cover valid, invalid, boundary, equality và operations?
- [ ] Migration không vô tình đổi format/rounding/timezone semantics?

## 18. Ghi nhớ

- **Value object gắn dữ liệu với ý nghĩa và invariant.** Nó giúp caller không phải nhớ cùng một bộ validation ở nhiều nơi.
- **Không tạo class cho mọi primitive.** Chỉ tạo khi có domain semantics, type safety, normalization hoặc behavior có giá trị.
- **Factory là cổng tạo giá trị hợp lệ.** Constructor/setter công khai có thể cho phép trạng thái invalid.
- **Immutability bảo vệ invariant sau khi tạo.** Cẩn thận với object mutable như Date và collection.
- **Equality theo giá trị, entity theo identity.** Hai value object có cùng semantic fields có thể bằng nhau dù là hai instance.
- **Validation phải ở đúng tầng.** Parse transport ở boundary, giữ invariant nội tại trong value, contextual policy ở domain service/entity.
- **Đơn vị và currency là một phần của semantics.** Không cộng số tiền khác currency hoặc trộn phút/giây mà không conversion rõ.
- **Serialization không được bỏ qua factory.** Dữ liệu từ API/database vẫn có thể sai hoặc cũ.
- **Refactor từng bước và giữ contract.** Adapter giúp chuyển consumer dần; test bảo vệ rounding, timezone, normalization và error behavior.

Trước khi thay một string hoặc number bằng value object, hãy hỏi: **“Khái niệm này có invariant nào phải luôn đúng?”, “Ai sở hữu quy tắc và equality?”, “Dữ liệu đi vào từ boundary nào và caller cũ được migrate ra sao?”**. Một value object tốt làm cho trạng thái hợp lệ trở nên dễ biểu diễn và trạng thái không hợp lệ khó tạo ra, đồng thời giữ semantics nhất quán cho toàn mô-đun.
