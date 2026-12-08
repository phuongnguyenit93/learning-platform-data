# Đưa trách nhiệm về đối tượng phù hợp hoặc giảm một chiều phân cấp

Trong một hệ thống bán hàng, mỗi khi thêm **một loại giảm giá** mới, nhóm phát triển phải tạo đồng thời một lớp `DiscountRule` và một lớp `DiscountCalculator` tương ứng. `PercentageDiscount` đi với `PercentageDiscountCalculator`, `FixedDiscount` đi với `FixedDiscountCalculator`. Sau vài lần mở rộng, người bảo trì nhận thấy mỗi thay đổi ở một phân cấp đều kéo theo thay đổi ở phân cấp còn lại. Hai hệ thống lớp dường như **phải tiến hóa song hành**.

Đó là dấu hiệu của **Parallel Inheritance Hierarchies** (*phân cấp kế thừa song song*). Đây không chỉ là việc có nhiều class hoặc dùng `extends`; vấn đề là **một trách nhiệm bị chia thành hai hệ phân cấp liên kết từng cặp**, khiến thêm một biến thể buộc phải sửa hoặc thêm nhiều loại ở các nơi khác nhau.

Bài thuộc chương **Phân cấp song song** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Phạm vi module là học nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro trách nhiệm và bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring, thay vì sửa máy móc.

Trọng tâm của bài:

> **Khi hai phân cấp luôn phải có lớp tương ứng, hãy kiểm tra trách nhiệm nào thực sự thuộc về đối tượng đang giữ dữ liệu, và liệu có thể bỏ một chiều phân cấp bằng cách chuyển hành vi, dùng interface nhỏ hoặc composition. Nhưng nếu hai chiều là những biến thể nghiệp vụ độc lập, đừng ép chúng nhập làm một.**

Ta sẽ chẩn đoán dựa trên **lý do thay đổi**, minh họa code TypeScript trước–sau, kiểm chứng bằng **Vitest** theo hợp đồng của caller, so sánh `Move Method` với composition/strategy và nhận diện các rủi ro khi đơn giản hóa quá mức.

## 1. Parallel Inheritance Hierarchies là gì?

Một biểu hiện điển hình:

~~~text
DiscountRule                  DiscountCalculator
├── PercentageDiscount       ├── PercentageDiscountCalculator
├── FixedDiscount            ├── FixedDiscountCalculator
└── TieredDiscount           └── TieredDiscountCalculator
           │                             │
           └── mỗi loại phải ghép đúng ──┘
~~~

Nếu mỗi lần thêm `TieredDiscount` đều phải thêm `TieredDiscountCalculator`, sửa registry, sửa factory và viết thêm nhánh chọn cặp, **mối quan hệ giữa hai hệ phân cấp** có thể là nguồn chi phí thay đổi.

Tín hiệu chính không phải "có hai abstract class", mà là:

1. Có **đối ứng gần như một-một** giữa các loại của hai phân cấp.
2. Một loại ở hệ A yêu cầu một loại tương ứng ở hệ B để hoạt động.
3. Thêm biến thể cần **co-change**: chỉnh sửa nhiều lớp, factory hoặc switch.
4. Các caller biết quá nhiều về việc **ghép đúng cặp loại**.
5. Phép biến đổi thuộc cùng một trách nhiệm nhưng bị phân tán qua hai cây lớp.

### 1.1. Mối quan hệ với code smell khác

| Code smell liên quan | Cách xuất hiện trong phân cấp song song |
| --- | --- |
| **Shotgun Surgery** | Thêm một loại giảm giá phải cập nhật rule, calculator, registry, factory và caller |
| **Feature Envy** | Calculator dành cho một rule liên tục đọc nhiều trường bên trong đúng rule đó |
| **Duplicate Code** | Nhiều calculator lặp validation, cách làm tròn, tra thuộc tính hoặc cập nhật tổng |
| **Long Method** | Factory có một `switch` lớn ghép hàng chục cặp subclass |
| **Large Class** | Để né nhiều cây lớp, nhóm dồn mọi nhánh vào một `DiscountManager` quá lớn |
| **Inappropriate Intimacy** | Calculator phải biết `protected` field hoặc biểu diễn nội bộ của rule |
| **Inappropriate Inheritance** | Lớp con bị ép có method không hỗ trợ để phù hợp hệ phân cấp chung |
| **Speculative Generality** | Hai cây lớp được dựng từ trước dù mới có một biến thể thực sự |

Không nên sửa một smell bằng cách tạo smell khác. Xóa mọi subclass rồi chuyển tất cả vào một `switch` dài có thể giảm số class nhưng **không đưa trách nhiệm về đúng nơi**.

### 1.2. Phân biệt với hai phân cấp độc lập hợp lệ

Một hệ thống có thể có `Invoice` với `RetailInvoice` và `WholesaleInvoice`, đồng thời có `StorageAdapter` với `SqlStorageAdapter` và `MemoryStorageAdapter`. Nếu **mọi loại invoice** đều lưu được qua **mọi storage adapter** theo cùng hợp đồng, và thêm invoice không bắt buộc tạo storage adapter mới, đây là **hai chiều độc lập**, không phải hai phân cấp song song có mùi thiết kế.

Hơn nữa, một hệ thống plugin có các cặp class do **hợp đồng bên ngoài** quy định cũng chưa chắc là smell có thể loại bỏ ngay. Cần đo **chi phí thay đổi và coupling thực tế**, không suy từ sơ đồ class đơn thuần.

## 2. Trước khi sửa: phân biệt sự song song bắt buộc với sự trùng hợp

Hãy lập bảng ghép cặp để nhìn thấy các phụ thuộc:

| Loại nghiệp vụ | Lớp biểu diễn dữ liệu | Lớp tính toán/hiển thị đi kèm | Có bắt buộc thêm cùng lúc không? |
| --- | --- | --- | --- |
| Giảm theo tỷ lệ | `PercentageDiscount` | `PercentageDiscountCalculator` | Có |
| Giảm cố định | `FixedDiscount` | `FixedDiscountCalculator` | Có |
| Giảm bậc thang dự kiến | `TieredDiscount` | `TieredDiscountCalculator` | Có, nếu theo thiết kế cũ |
| Thêm một adapter database | Không thay đổi rule | `SqlDiscountRepository` | Không, thuộc chiều lưu trữ |

Câu hỏi quan trọng là **vì sao hai loại phải đi thành cặp**.

### 2.1. Dữ kiện cần thu thập

- **Owner của quy tắc:** ai phê duyệt cách tính, làm tròn, giới hạn tiền và điều kiện áp dụng?
- **Nguồn dữ liệu:** method bên B có chủ yếu đọc dữ liệu của một lớp bên A không?
- **Tính độc lập của biến thể:** có trường hợp một calculator dùng cho nhiều rule, hoặc một rule được nhiều calculator xử lý hợp lệ không?
- **Lịch sử PR:** thêm subtype có thường bắt buộc tạo subtype ở cây kia không?
- **Nơi ghép cặp:** caller, factory hay registry có `instanceof`, string key hoặc cast về loại cụ thể không?
- **Hợp đồng bên ngoài:** ORM, serializer, plugin, SDK hoặc public API có phụ thuộc class identity/module path không?
- **Test:** có thể xác minh hành vi của rule một cách độc lập với factory không?
- **Hiệu năng:** nếu thay kế thừa bằng delegation/composition, chi phí trong hot path có đáng kể không?

Một tệp có tên `FooProcessor` đứng cạnh `Foo` chưa đủ chứng minh nên `Move Method`. Processor có thể là nơi **điều phối I/O**, nơi áp dụng một **policy có phiên bản độc lập**, hoặc một **adapter** của hệ thống ngoài.

### 2.2. Kiểm tra hai chiều thay đổi

Đặt hai câu hỏi cho cùng một thiết kế:

**Thêm một loại rule:** cần thêm những file nào? Nếu phải tạo một calculator rỗng rồi cập nhật registry, nhiều khả năng hai cây lớp bị buộc cùng thay đổi.

**Đổi thuật toán tính theo chính sách nhưng không đổi loại rule:** cần chỉnh nơi nào? Nếu quy tắc tính phí thuộc chính rule, việc nó nằm trong calculator riêng có thể tạo thêm một nơi phải tìm. Ngược lại, nếu thuật toán còn phụ thuộc **hệ thống định giá ngoài**, để nó trong một policy riêng có thể đúng.

Đây là cách phân biệt **một trách nhiệm bị chia đôi** với **hai trách nhiệm hợp lệ phải phối hợp**.

## 3. Ví dụ xuyên suốt: hai phân cấp cho cùng phép tính giảm giá

Giả sử ứng dụng bán hàng tính **một loại giảm giá cho một báo giá**. Trong bài, chính sách minh họa được xác định rõ:

- Đơn vị tiền là **cent** của một loại tiền đã được chốt; không xét tỷ giá.
- `subtotalCents` là số nguyên trong khoảng **0 đến 1.000.000.000**.
- Giảm theo phần trăm nhận **basis points** từ 0 đến 10.000, với 10.000 tương đương 100%.
- Phần tiền giảm từ tỷ lệ được **làm tròn xuống cent**.
- Giảm cố định không vượt quá subtotal, nên tiền phải trả không âm.
- Mã rule phải là chuỗi không rỗng.
- Không có I/O, side effect hoặc phép kết hợp nhiều khuyến mại trong ví dụ.

Giới hạn subtotal ở đây giúp `subtotalCents × basisPoints` nằm trong **dải số nguyên an toàn** của JavaScript: tối đa \(10^9 \times 10^4 = 10^{13}\). Với tiền lớn hơn, nhiều tiền tệ hoặc kế toán phức tạp, nên xem xét `bigint`, decimal chính xác hoặc value object `Money` phù hợp thay vì dựa vào `number` tùy ý.

### 3.1. Trước: phân cấp rule giữ dữ liệu

~~~ts
// discount-before.ts
export type PriceQuote = Readonly<{
  ruleCode: string;
  subtotalCents: number;
  discountCents: number;
  payableCents: number;
}>;

const MAX_CENTS = 1_000_000_000;

function assertCents(value: number, label: string): void {
  if (
    !Number.isSafeInteger(value) ||
    value < 0 ||
    value > MAX_CENTS
  ) {
    throw new Error("Invalid " + label);
  }
}

export abstract class DiscountRule {
  protected constructor(readonly code: string) {
    if (!code.trim()) throw new Error("Rule code required");
  }
}

export class PercentageDiscount extends DiscountRule {
  constructor(
    code: string,
    readonly basisPoints: number
  ) {
    super(code);
    if (
      !Number.isSafeInteger(basisPoints) ||
      basisPoints < 0 ||
      basisPoints > 10_000
    ) {
      throw new Error("Invalid basis points");
    }
  }
}

export class FixedDiscount extends DiscountRule {
  constructor(
    code: string,
    readonly amountCents: number
  ) {
    super(code);
    assertCents(amountCents, "fixed discount");
  }
}

export interface DiscountCalculator {
  supports(rule: DiscountRule): boolean;
  discountFor(
    rule: DiscountRule,
    subtotalCents: number
  ): number;
}
~~~

Đến đây, `PercentageDiscount` và `FixedDiscount` chỉ giữ dữ liệu; các phép tính tương ứng được đặt ở một **hệ phân cấp thứ hai**.

### 3.2. Trước: phân cấp calculator phụ thuộc loại rule

~~~ts
// discount-calculators-before.ts
import {
  type DiscountCalculator,
  type DiscountRule,
  PercentageDiscount,
  FixedDiscount,
} from "./discount-before";

export class PercentageDiscountCalculator
  implements DiscountCalculator {
  supports(rule: DiscountRule): boolean {
    return rule instanceof PercentageDiscount;
  }

  discountFor(
    rule: DiscountRule,
    subtotalCents: number
  ): number {
    if (!(rule instanceof PercentageDiscount)) {
      throw new Error("Wrong calculator for rule");
    }
    return Math.floor(
      subtotalCents * rule.basisPoints / 10_000
    );
  }
}

export class FixedDiscountCalculator
  implements DiscountCalculator {
  supports(rule: DiscountRule): boolean {
    return rule instanceof FixedDiscount;
  }

  discountFor(
    rule: DiscountRule,
    subtotalCents: number
  ): number {
    if (!(rule instanceof FixedDiscount)) {
      throw new Error("Wrong calculator for rule");
    }
    return Math.min(subtotalCents, rule.amountCents);
  }
}
~~~

Mỗi calculator biết chính xác **một subtype** và đọc field riêng của subtype ấy. Bên gọi không thể chọn bừa calculator: đưa `FixedDiscount` vào `PercentageDiscountCalculator` sẽ ném lỗi, dù cả hai đều triển khai `DiscountCalculator`.

### 3.3. Trước: còn một nơi chọn đúng cặp

~~~ts
// checkout-before.ts
import {
  type DiscountRule,
  type DiscountCalculator,
  type PriceQuote,
} from "./discount-before";
import {
  PercentageDiscountCalculator,
  FixedDiscountCalculator,
} from "./discount-calculators-before";

const MAX_CENTS = 1_000_000_000;

export const defaultCalculators: readonly DiscountCalculator[] = [
  new PercentageDiscountCalculator(),
  new FixedDiscountCalculator(),
];

export function quoteBefore(
  subtotalCents: number,
  rule: DiscountRule,
  calculators: readonly DiscountCalculator[] = defaultCalculators
): PriceQuote {
  if (
    !Number.isSafeInteger(subtotalCents) ||
    subtotalCents < 0 ||
    subtotalCents > MAX_CENTS
  ) {
    throw new Error("Invalid subtotal");
  }

  const matches = calculators.filter((c) => c.supports(rule));
  if (matches.length !== 1) {
    throw new Error("Expected one calculator for rule");
  }

  const discountCents =
    matches[0].discountFor(rule, subtotalCents);
  if (
    !Number.isSafeInteger(discountCents) ||
    discountCents < 0 ||
    discountCents > subtotalCents
  ) {
    throw new Error("Invalid discount result");
  }

  return {
    ruleCode: rule.code,
    subtotalCents,
    discountCents,
    payableCents: subtotalCents - discountCents,
  };
}
~~~

Đối với hai loại giảm giá, hệ thống đã có:

1. Lớp biểu diễn `PercentageDiscount` / `FixedDiscount`;
2. Lớp tính `PercentageDiscountCalculator` / `FixedDiscountCalculator`;
3. Nơi đăng ký danh sách calculator;
4. Phép tìm đúng một calculator cho mỗi rule;
5. Logic từ chối khi ghép sai hoặc đăng ký thiếu.

Thêm `TieredDiscount` sẽ buộc phải thêm `TieredDiscountCalculator` và cập nhật registry, mặc dù trách nhiệm của cả hai là **xác định số cent giảm cho một rule cụ thể**. Đây là một tình huống có cơ sở để cân nhắc **chuyển hành vi về rule**.

### 3.4. Sơ đồ phụ thuộc trước

~~~mermaid
flowchart LR
    Q["Checkout.quoteBefore"] --> R["DiscountRule"]
    Q --> F["Registry / chọn calculator"]
    R --> P["PercentageDiscount"]
    R --> D["FixedDiscount"]
    F --> PC["PercentageDiscountCalculator"]
    F --> FC["FixedDiscountCalculator"]
    PC -. "biết loại và field" .-> P
    FC -. "biết loại và field" .-> D
~~~

Những đường nét đứt biểu thị **tri thức về subtype**, không chỉ lời gọi runtime. Đó là phần coupling cần đánh giá.

## 4. Chẩn đoán trách nhiệm: có nên Move Method không?

Một hướng giải quyết là **Move Method**: mỗi rule tính giá trị giảm của chính nó. Nhưng trước khi làm, cần kiểm tra xem phép tính thực sự là **hành vi nội tại của rule** hay một chính sách độc lập.

### 4.1. Dấu hiệu phù hợp để đưa hành vi về đối tượng rule

- Phép tính chỉ dùng trạng thái bất biến của chính rule và subtotal được truyền vào.
- Công thức là một phần định nghĩa **loại giảm giá**: phần trăm, cố định, bậc thang.
- Thay loại giảm giá thường cũng là thay công thức đặc trưng của loại đó.
- Không cần gọi repository, SDK, network hoặc đọc biến global trong phép tính.
- Mọi nơi dùng rule có cùng ngữ nghĩa `discountFor(subtotalCents)`.
- Việc thêm loại mới có thể được thực hiện bằng **một class cung cấp đúng hợp đồng** mà không phải sửa registry phân loại.

### 4.2. Dấu hiệu không nên chuyển toàn bộ hành vi vào rule

| Tình huống | Vì sao có thể nên giữ policy/service riêng? |
| --- | --- |
| Giá giảm phụ thuộc hợp đồng với đối tác ngoài | Rule không nên import SDK hoặc I/O |
| Tính phí thay đổi theo phiên bản chính sách không thuộc rule | Có thể cần policy snapshot hoặc strategy có vòng đời riêng |
| Một rule có **nhiều thuật toán định giá** theo thị trường | Rule không nên chứa hết các nhánh của mọi thị trường |
| Phép tính phải đọc tồn kho, lịch sử mua hoặc quyền tenant | Application service có thể chuẩn bị dữ kiện đáng tin cho domain policy |
| Rule chỉ là DTO lưu trữ/serialization | Có thể giữ DTO thụ động và đưa hành vi vào domain object/value object khác |
| Các calculator có thể áp dụng độc lập cho **mọi rule** | Chúng là một chiều biến thiên riêng, không phải calculator song song một-một |

Một ví dụ dễ nhầm: `ReceiptHtmlRenderer` đọc nhiều field của `Invoice`, nhưng renderer có trách nhiệm presentation và locale; không nhất thiết nên đưa HTML/CSS vào `Invoice` chỉ để khỏi có renderer tương ứng. Hãy quan sát **lý do thay đổi và ranh giới kiến trúc**, không áp dụng Move Method theo tên class.

### 4.3. Câu hỏi thay đổi nhỏ

Hãy giả sử thêm **giảm theo bậc** nhưng không đổi checkout hay chuẩn ghi số tiền. Nếu kiến trúc mới cho phép:

1. Thêm `TieredDiscount` có phép tính và validation;
2. Đăng ký dữ liệu rule ở boundary nếu dữ liệu từ JSON cần nhận diện loại;
3. Chạy cùng bộ contract tests;

thì phần xử lý tính tiền đã **không còn buộc thêm một cây calculator tương ứng**. Lưu ý việc deserialize subtype mới từ JSON vẫn có thể cần cập nhật ở ranh giới. Không nên hứa "thêm subtype là không sửa bất kỳ file nào" nếu có serializer, API schema hoặc UI phải nhận biết loại mới.

## 5. Sau: chuyển phép tính nội tại về từng rule

Một hướng refactoring phù hợp với ví dụ là để `DiscountPolicy` diễn tả **hành vi tính số cent giảm**, đồng thời checkout chỉ phối hợp dữ liệu đầu vào và kiểm tra hậu điều kiện.

### 5.1. Code TypeScript của rule sau khi chuyển trách nhiệm

~~~ts
// discount-after.ts
export type PriceQuote = Readonly<{
  ruleCode: string;
  subtotalCents: number;
  discountCents: number;
  payableCents: number;
}>;

const MAX_CENTS = 1_000_000_000;

function assertCents(value: number, label: string): void {
  if (
    !Number.isSafeInteger(value) ||
    value < 0 ||
    value > MAX_CENTS
  ) {
    throw new Error("Invalid " + label);
  }
}

export interface DiscountPolicy {
  readonly code: string;
  discountFor(subtotalCents: number): number;
}

export class PercentageDiscountPolicy implements DiscountPolicy {
  constructor(
    readonly code: string,
    readonly basisPoints: number
  ) {
    if (!code.trim()) throw new Error("Rule code required");
    if (
      !Number.isSafeInteger(basisPoints) ||
      basisPoints < 0 ||
      basisPoints > 10_000
    ) {
      throw new Error("Invalid basis points");
    }
  }

  discountFor(subtotalCents: number): number {
    // Caller quoteAfter kiểm tra subtotal hợp lệ.
    return Math.floor(
      subtotalCents * this.basisPoints / 10_000
    );
  }
}

export class FixedDiscountPolicy implements DiscountPolicy {
  constructor(
    readonly code: string,
    readonly amountCents: number
  ) {
    if (!code.trim()) throw new Error("Rule code required");
    assertCents(amountCents, "fixed discount");
  }

  discountFor(subtotalCents: number): number {
    return Math.min(subtotalCents, this.amountCents);
  }
}

export function quoteAfter(
  subtotalCents: number,
  policy: DiscountPolicy
): PriceQuote {
  assertCents(subtotalCents, "subtotal");

  const discountCents = policy.discountFor(subtotalCents);
  if (
    !Number.isSafeInteger(discountCents) ||
    discountCents < 0 ||
    discountCents > subtotalCents
  ) {
    throw new Error("Invalid discount result");
  }

  return {
    ruleCode: policy.code,
    subtotalCents,
    discountCents,
    payableCents: subtotalCents - discountCents,
  };
}
~~~

Điểm khác biệt:

- `PercentageDiscountPolicy` sở hữu **basis points và công thức tính theo tỷ lệ**.
- `FixedDiscountPolicy` sở hữu **số tiền cố định và phép giới hạn theo subtotal**.
- `quoteAfter` không cần `instanceof`, `supports` hay danh sách calculator song song.
- Một rule mới chỉ cần triển khai **hợp đồng nhỏ** `DiscountPolicy`; các caller định giá thông thường không phải biết subtype.
- Hậu điều kiện dùng chung `0 ≤ discount ≤ subtotal` vẫn được kiểm tra ở checkout.

**Lựa chọn trách nhiệm có chủ đích:** từng policy biết cách tính số tiền giảm của chính nó; checkout biết số tiền phải trả và bảo vệ giới hạn tổng. Nếu công thức bị phụ thuộc I/O hoặc dữ liệu khách hàng bên ngoài, cần xem lại boundary thay vì tăng tham số cho `discountFor` vô hạn.

### 5.2. Tại sao interface nhỏ hơn abstract class chung?

Ở ví dụ sau, `DiscountPolicy` là hợp đồng của **caller**: tính số tiền giảm theo subtotal và có mã rule. Không cần ép các policy kế thừa một class cha chỉ để chia sẻ constructor hoặc property.

Nhưng cũng không có quy tắc "interface luôn tốt hơn abstract class". Nếu có một invariant dùng chung và implementation chia sẻ có giá trị, abstract class có thể phù hợp. Vấn đề ở ví dụ không phải kế thừa tự thân, mà là **hai phân cấp phải ghép cặp** để hoàn thành một trách nhiệm.

### 5.3. Sơ đồ sau khi giảm một chiều phân cấp

~~~mermaid
flowchart TD
    Q["Checkout.quoteAfter"] --> I["DiscountPolicy"]
    I --> P["PercentageDiscountPolicy"]
    I --> F["FixedDiscountPolicy"]
    P --> A["Tự tính giảm theo basis points"]
    F --> B["Tự giới hạn giảm cố định"]
~~~

Không còn cây `DiscountCalculator` đi kèm từng policy. Caller làm việc với một **năng lực tính giảm giá** có nghĩa, không cần tự lựa chọn "ai tính thay ai".

### 5.4. Những điểm còn cần giữ ngoài ví dụ

Trong sản phẩm thật, một rule có thể có hiệu lực theo tenant, campaign, thời điểm, số lượt sử dụng hoặc nhóm khách. Không được mang những trạng thái đó vào singleton policy dưới dạng field mutable theo request. Có thể xây **snapshot đầu vào** đã xác thực, `DiscountContext` nhỏ hoặc policy có phiên bản. Đừng xóa một chiều phân cấp bằng cách tạo **global state** hoặc `GenericContext` quá rộng.

## 6. Kiểm chứng hành vi trước–sau: không chỉ nhìn sơ đồ class

Một refactoring chỉ thành công nếu **không thay đổi kết quả được cam kết** trong những trường hợp nó được công bố là bảo toàn hành vi. Với chính sách minh họa, các ca kiểm tra quan trọng gồm:

| Trường hợp | Subtotal | Rule | Giảm | Cần trả |
| --- | ---: | --- | ---: | ---: |
| Giảm 15% trên 10.000 cent | 10.000 | 1.500 basis points | 1.500 | 8.500 |
| Quy tắc làm tròn xuống | 10.001 | 1.500 basis points | 1.500 | 8.501 |
| Giảm cố định nhỏ hơn subtotal | 10.000 | 2.000 cent | 2.000 | 8.000 |
| Giảm cố định vượt subtotal | 5.000 | 9.000 cent | 5.000 | 0 |
| Subtotal rỗng | 0 | Giảm 15% | 0 | 0 |
| Giảm 100% | 4.999 | 10.000 basis points | 4.999 | 0 |

Đây là **kỳ vọng độc lập từ chính sách**, không phải kết quả được copy từ một trong hai implementation.

### 6.1. Vitest: kiểm tra đầu ra và sự tương đương của hai phương án

~~~ts
// discounts.contract.test.ts
import { describe, expect, it } from "vitest";
import {
  type DiscountRule,
  PercentageDiscount,
  FixedDiscount,
} from "./discount-before";
import { quoteBefore } from "./checkout-before";
import {
  type DiscountPolicy,
  PercentageDiscountPolicy,
  FixedDiscountPolicy,
  quoteAfter,
} from "./discount-after";

type Case = Readonly<{
  title: string;
  subtotalCents: number;
  before: DiscountRule;
  after: DiscountPolicy;
  discountCents: number;
  payableCents: number;
}>;

const cases: readonly Case[] = [
  {
    title: "15% trên 10.000 cent",
    subtotalCents: 10_000,
    before: new PercentageDiscount("p15", 1_500),
    after: new PercentageDiscountPolicy("p15", 1_500),
    discountCents: 1_500,
    payableCents: 8_500,
  },
  {
    title: "15% trên 10.001 cent làm tròn xuống",
    subtotalCents: 10_001,
    before: new PercentageDiscount("p15", 1_500),
    after: new PercentageDiscountPolicy("p15", 1_500),
    discountCents: 1_500,
    payableCents: 8_501,
  },
  {
    title: "giảm cố định trong giới hạn",
    subtotalCents: 10_000,
    before: new FixedDiscount("f2k", 2_000),
    after: new FixedDiscountPolicy("f2k", 2_000),
    discountCents: 2_000,
    payableCents: 8_000,
  },
  {
    title: "giảm cố định lớn hơn subtotal",
    subtotalCents: 5_000,
    before: new FixedDiscount("f9k", 9_000),
    after: new FixedDiscountPolicy("f9k", 9_000),
    discountCents: 5_000,
    payableCents: 0,
  },
  {
    title: "subtotal bằng không",
    subtotalCents: 0,
    before: new PercentageDiscount("p15", 1_500),
    after: new PercentageDiscountPolicy("p15", 1_500),
    discountCents: 0,
    payableCents: 0,
  },
  {
    title: "giảm đủ 100%",
    subtotalCents: 4_999,
    before: new PercentageDiscount("p100", 10_000),
    after: new PercentageDiscountPolicy("p100", 10_000),
    discountCents: 4_999,
    payableCents: 0,
  },
];

describe("thay đổi phân cấp không đổi chính sách giá", () => {
  for (const sample of cases) {
    it(sample.title, () => {
      const expected = {
        ruleCode: sample.after.code,
        subtotalCents: sample.subtotalCents,
        discountCents: sample.discountCents,
        payableCents: sample.payableCents,
      };

      expect(
        quoteBefore(sample.subtotalCents, sample.before)
      ).toEqual(expected);

      expect(
        quoteAfter(sample.subtotalCents, sample.after)
      ).toEqual(expected);
    });
  }

  it("bảo vệ subtotal không hợp lệ", () => {
    const policy = new FixedDiscountPolicy("f1", 100);
    expect(() => quoteAfter(-1, policy))
      .toThrow("Invalid subtotal");
    expect(() => quoteAfter(Number.NaN, policy))
      .toThrow("Invalid subtotal");
    expect(() => quoteAfter(1_000_000_001, policy))
      .toThrow("Invalid subtotal");
  });
});
~~~

Đây là **mẫu kiểm thử minh họa**, không phải báo cáo test đã chạy trên môi trường production. Khi tích hợp, phải dùng đúng phiên bản TypeScript/Vitest và kiểm tra hợp đồng thực tế của module.

Các phép so sánh `before`–`after` hữu ích để bảo toàn hành vi, nhưng **nếu bản cũ có bug, hai bản cùng trả sai vẫn có thể pass**. Bởi vậy test cũng kiểm tra những con số được xác nhận từ quy tắc, chứ không chỉ so hai chương trình với nhau.

### 6.2. Test khả năng thêm subtype mà không sửa checkout

~~~ts
// extensibility.test.ts
import { expect, it } from "vitest";
import {
  type DiscountPolicy,
  quoteAfter,
} from "./discount-after";

// Rule mới: giảm 20% nhưng tối đa 1.200 cent.
class CappedPercentageDiscount implements DiscountPolicy {
  readonly code = "capped20";

  discountFor(subtotalCents: number): number {
    const percentage = Math.floor(
      subtotalCents * 2_000 / 10_000
    );
    return Math.min(percentage, 1_200);
  }
}

it("checkout không cần biết subtype mới", () => {
  const result = quoteAfter(
    20_000,
    new CappedPercentageDiscount()
  );

  expect(result).toEqual({
    ruleCode: "capped20",
    subtotalCents: 20_000,
    discountCents: 1_200,
    payableCents: 18_800,
  });
});
~~~

Test cho thấy **đường tính giá tổng quát** không cần sửa khi thêm một rule có cùng hợp đồng. Tuy nhiên, trong hệ thống thật, **deserialize** mã `"capped20"` từ API, persist loại mới, định nghĩa UI hoặc cấu hình campaign vẫn có thể đòi thay đổi ở boundary liên quan. Chỉ nên tuyên bố **đã giảm co-change của hai cây tính toán**, không hứa không còn bất kỳ thay đổi hệ thống nào.

### 6.3. Shared contract tests cho mọi policy

Một rule mới phải giữ hậu điều kiện chung:

~~~ts
// discount-invariants.test.ts
import { describe, expect, it } from "vitest";
import {
  type DiscountPolicy,
  PercentageDiscountPolicy,
  FixedDiscountPolicy,
  quoteAfter,
} from "./discount-after";

const policies: readonly DiscountPolicy[] = [
  new PercentageDiscountPolicy("p15", 1_500),
  new PercentageDiscountPolicy("p100", 10_000),
  new FixedDiscountPolicy("f300", 300),
];

describe("mọi DiscountPolicy đều giữ bất biến chung", () => {
  for (const policy of policies) {
    it(policy.code, () => {
      for (const subtotalCents of [
        0, 1, 299, 300, 10_000, 1_000_000_000,
      ]) {
        const result = quoteAfter(subtotalCents, policy);
        expect(result.discountCents)
          .toBeGreaterThanOrEqual(0);
        expect(result.discountCents)
          .toBeLessThanOrEqual(subtotalCents);
        expect(result.payableCents).toBe(
          subtotalCents - result.discountCents
        );
      }
    });
  }
});
~~~

Bộ test chung không đủ chứng minh **công thức riêng của từng rule đúng**; vẫn cần test đặc tả tỷ lệ, giới hạn, làm tròn và hiệu lực của từng loại. Nếu `discountFor` có side effect, cần kiểm chứng cả số lần gọi, thứ tự và dữ liệu bị thay đổi; ở ví dụ này phép tính được giả định là thuần.

## 7. Kiểm chứng LSP: giảm phân cấp không được làm yếu hợp đồng

Khi di chuyển phương thức từ calculator sang policy, cần giữ **khả năng thay thế theo kỳ vọng của bên gọi**, không chỉ giữ chữ ký `discountFor(subtotalCents)`.

| Điều consumer được kỳ vọng | Bản sau phải giữ | Ví dụ vi phạm |
| --- | --- | --- |
| Subtotal hợp lệ được xử lý | Mọi policy nhận miền subtotal đã công bố | Một policy chỉ chấp nhận đơn trên 10.000 cent mà không khai báo |
| Giảm không vượt subtotal | `0 ≤ discount ≤ subtotal` | Rule trả số âm hoặc giảm quá tổng |
| Cùng input và policy snapshot cho kết quả ổn định | Không phụ thuộc state mutable không rõ | Policy đọc `globalCurrentCampaign` bị request khác đổi |
| Công thức không có I/O trong ví dụ | Không tự ghi đơn hoặc phát event | `discountFor()` bất ngờ gọi thanh toán |
| Làm tròn nhất quán | Giảm tỷ lệ làm tròn xuống cent | Rule mới làm tròn nửa lên không được công bố |
| Lỗi validation rõ | Input sai không âm thầm trả 0 | Converter sai đơn vị được nuốt lỗi |

Nếu sau khi `Move Method`, một policy bắt đầu đọc **đồng hồ hệ thống, bảng giá mutable, dữ liệu tenant khác hoặc cache toàn cục**, việc bỏ cây calculator có thể làm code ngắn hơn nhưng **mang lỗi sở hữu trạng thái và bảo đảm thời gian** mới.

### 7.1. Không trộn rule configuration với runtime context

Một `PercentageDiscountPolicy` có thể giữ **basis points và version của chính sách** ở trạng thái bất biến. Nhưng `currentCustomerId` hoặc `requestTenant` là dữ liệu theo lời gọi: không nên setter lên một instance được chia sẻ.

Nếu policy cần tier hoặc ngày áp dụng, có thể:

- Nhận một `PricingContext` nhỏ, đã validate, có ý nghĩa;
- Hoặc chọn một **policy snapshot** phù hợp ở application boundary rồi gọi hàm thuần;
- Hoặc giữ việc chọn policy ở một service riêng.

Không nhất thiết thay toàn bộ bằng `DiscountRule.calculate(order, customer, inventory, database, flags, config)` rồi kết luận đã giải quyết mọi smell.

### 7.2. Một quy tắc "không hỗ trợ" có nghĩa gì?

Nếu một rule chỉ áp dụng trong campaign VIP, đó thường là **điều kiện áp dụng của rule**, không nhất thiết là lý do làm cho mọi lần `discountFor` tùy tiện ném lỗi. Có thể tách:

1. **Eligibility:** đơn hàng đủ điều kiện dùng rule hay không?
2. **Calculation:** nếu đủ điều kiện, số tiền giảm là bao nhiêu?

Nếu toàn bộ policy đều có eligibility, có thể định nghĩa một hợp đồng với trạng thái `not_applicable` hoặc kiểm tra trước. Không ép mọi rule trả `0` để diễn tả "không đủ điều kiện" nếu `0` còn là mức giảm hợp lệ.

## 8. Khi không nên đưa hành vi vào entity: giảm **chiều phân cấp khác**

Ví dụ giảm giá phù hợp với `Move Method` vì công thức thuộc chính rule. Nhưng có tình huống **hai cây lớp song song** mà phương thức đang nằm ở đúng tầng bên ngoài.

### 8.1. Ví dụ: các loại chứng từ và các renderer

Giả sử:

~~~text
Document                       HtmlRenderer
├── SalesDocument              ├── SalesDocumentHtmlRenderer
└── RefundDocument             └── RefundDocumentHtmlRenderer
~~~

Mỗi khi thêm một loại chứng từ, nhóm phải thêm renderer tương ứng. Có thể nghi ngờ Parallel Inheritance Hierarchies, nhưng không nên vội đặt `renderHtml()` vào `SalesDocument` và `RefundDocument`: **HTML, escaping, locale và CSS** thuộc presentation, không nhất thiết thuộc domain entity.

Một hướng khác là định nghĩa **phép chiếu dữ kiện trình bày** có nghĩa và dùng **một renderer chung** khi hai loại có cùng layout:

~~~ts
// document-summary.ts
type DocumentSummary = Readonly<{
  documentId: string;
  title: string;
  signedAmountCents: number;
  kind: "sale" | "refund";
}>;

interface DocumentSummarySource {
  summary(): DocumentSummary;
}

function renderSummaryText(
  summary: DocumentSummary
): string {
  const label = summary.kind === "refund"
    ? "Refund"
    : "Sale";
  return (
    label + " " + summary.documentId +
    ": " + summary.signedAmountCents + " cents"
  );
}
~~~

Đoạn này **chỉ minh họa hợp đồng summary**, không phải HTML renderer production. Với HTML thực, cần escape nội dung, bảo vệ khỏi injection và xử lý locale đúng. Ý tưởng là:

- Domain giữ **số tiền, loại chứng từ và bất biến giao dịch**.
- Adapter/summary source chuyển dữ liệu theo hợp đồng trình bày, không nhất thiết nằm trực tiếp trên entity.
- Presentation **chịu trách nhiệm render**, thay vì tạo một renderer subclass cho từng chứng từ nếu khác biệt chỉ là dữ kiện.

Nếu `RefundDocument` có bố cục khác hẳn, quy định pháp lý riêng hoặc phiên bản khác, **một renderer cho tất cả** có thể tạo `switch` khổng lồ. Khi đó giữ strategy/renderer riêng có thể đúng; đánh giá dựa trên **semantics và sự độc lập của lý do thay đổi**.

### 8.2. Chuyển dữ liệu hay chuyển phương thức?

| Câu hỏi | Chuyển method vào đối tượng | Giữ method ở service, chuyển dữ liệu phù hợp |
| --- | --- | --- |
| Công thức bảo vệ bất biến nội tại của subtype? | Thường có cơ sở | Cũng có thể dùng domain policy khi cần |
| Code phụ thuộc UI, HTML, framework hoặc network? | Thường không nên | Giữ presenter/adapter đúng tầng |
| Dữ liệu có thể được đưa thành snapshot có nghĩa? | Có thể | Rất phù hợp để tránh đọc sâu entity |
| Mỗi subtype có thuật toán riêng thật sự? | Có thể dùng polymorphism | Có thể dùng strategy/capability riêng |
| Một thay đổi format buộc sửa domain? | Dấu hiệu coupling sai | Presentation có thể đổi độc lập |

Không nên chỉ đo số class giảm được. Cần xác định liệu sau thay đổi **một lý do nghiệp vụ** có còn gây sửa nhiều nơi không.

## 9. Khi hai chiều thật sự độc lập: dùng composition thay vì lớp ghép cặp

Một dạng khác là sự kết hợp giữa **định dạng báo cáo** và **đích lưu báo cáo**:

~~~text
Trước (ghép từng cặp có thể gây bùng nổ):
  CsvToLocalExporter     CsvToCloudExporter
  PdfToLocalExporter     PdfToCloudExporter
  ...
~~~

Ở đây **định dạng** và **đích lưu** là hai lý do thay đổi độc lập: thêm format mới không nên buộc tạo một exporter cho mọi destination. Có thể giữ hai abstraction riêng và dùng **composition** thay vì tạo một lớp kết hợp cho từng cặp.

### 9.1. Hợp đồng TypeScript theo hai năng lực

~~~ts
// report-export.ts
export type ReportRow = Readonly<{
  sku: string;
  quantity: number;
}>;

export type RenderedReport = Readonly<{
  bytes: Uint8Array;
  contentType: "text/csv" | "application/pdf";
  extension: "csv" | "pdf";
}>;

export interface ReportRenderer {
  render(rows: readonly ReportRow[]): RenderedReport;
}

export interface ReportSink {
  store(
    key: string,
    report: RenderedReport
  ): Promise<void>;
}

export async function exportReport(
  rows: readonly ReportRow[],
  key: string,
  renderer: ReportRenderer,
  sink: ReportSink
): Promise<void> {
  const report = renderer.render(rows);
  await sink.store(key, report);
}
~~~

`CsvRenderer` và `PdfRenderer` triển khai `ReportRenderer`; `LocalSink` và `CloudSink` triển khai `ReportSink`. Mọi phép kết hợp **được phép theo hợp đồng** không cần một class `CsvToLocalExporter` riêng.

### 9.2. Sơ đồ composition

~~~mermaid
flowchart LR
    U["Export use case"] --> R["ReportRenderer"]
    U --> S["ReportSink"]
    R --> CSV["CsvRenderer"]
    R --> PDF["PdfRenderer"]
    S --> LOCAL["LocalSink"]
    S --> CLOUD["CloudSink"]
~~~

Ở đây **không nên xóa một trong hai chiều biến thiên** vì chúng thật sự độc lập; điều nên xóa là **các class theo từng tổ hợp** và việc thêm tổ hợp ở khắp nơi. Điều này khác với ví dụ giảm giá, nơi hai cây lớp ban đầu chia nhau **cùng một trách nhiệm**.

### 9.3. Giới hạn của phép kết hợp

Composition không có nghĩa mọi renderer dùng được với mọi sink **trong mọi điều kiện**:

- Một sink có thể có giới hạn kích thước hoặc chỉ chấp nhận MIME cụ thể.
- Định dạng PDF/CSV có thể cần cấu hình, font, bảo mật khác nhau.
- `Uint8Array` là dữ liệu mutable ở runtime; `Readonly<RenderedReport>` không tự làm bất biến các byte bên trong.
- `store` là I/O, cần định nghĩa lỗi, retry, idempotency và phân quyền theo destination.
- Nếu sink không chấp nhận một định dạng, cần biểu diễn **capability** hoặc validation ở boundary, không trả thành công giả.

Nếu một tổ hợp không hợp lệ, xử lý nó **có tên và tại ranh giới đúng**. Đừng giấu constraint bằng `if (renderer instanceof PdfRenderer)` rải rác khắp application.

## 10. Chọn phương án: Move Method, một renderer chung hay composition?

| Cấu trúc hiện tại | Nguồn phát sinh song song | Hướng ưu tiên cân nhắc |
| --- | --- | --- |
| Rule subtype + calculator subtype, một-một | Phép tính nội tại của mỗi rule bị chuyển sang cây khác | **Move Method**, giữ một hợp đồng rule nhỏ |
| Domain subtype + presenter subtype chỉ khác dữ liệu | Cùng layout, mỗi presenter tự lấy field và định dạng giống nhau | **Projection/parameter object**, một presenter chung nếu đúng semantics |
| Domain subtype + presenter subtype có layout độc lập thật | Khác biệt presentation có lý do thay đổi riêng | **Strategy/renderer riêng**, không ép render vào entity |
| Format subtype × storage subtype | Hai chiều độc lập nhưng bị ghép thành class theo tổ hợp | **Composition** qua `Renderer` và `Sink` |
| Subtype + repository subtype cùng tên | Persistence có thể bị gắn với từng loại không cần thiết | Xem **generic repository/mapper theo contract** và schema thực |
| Subtype + adapter riêng do SDK ngoài bắt buộc | Boundary tích hợp có quy tắc mapping khác biệt | Có thể giữ **adapter** mỏng nhưng có giá trị |
| Base class lớn, nhiều subclass ném `NotSupported` | Hợp đồng cha ôm nhiều năng lực khác nhau | **Interface Segregation**, tránh Inappropriate Inheritance |

### 10.1. Không phải hai cây có cùng số phần tử là hai cây song song có smell

Nếu nhóm có ba loại sản phẩm và đúng ba chiến lược giao hàng, số lượng "3 và 3" chỉ là trùng hợp thống kê. Chỉ nên đánh giá Parallel Inheritance Hierarchies khi có **ràng buộc tiến hóa và ghép cặp**: cứ thêm một loại ở cây này là phải thêm loại tương ứng ở cây kia, và các thay đổi thường phát sinh cùng một lý do.

### 10.2. Đừng thay cây lớp bằng một factory khổng lồ

~~~ts
// Anti-pattern: dồn công thức của mọi rule vào một nơi.
function discountWithTypeSwitch(
  rule: { kind: string; value: number },
  subtotalCents: number
): number {
  if (rule.kind === "percentage") {
    return Math.floor(
      subtotalCents * rule.value / 10_000
    );
  }
  if (rule.kind === "fixed") {
    return Math.min(subtotalCents, rule.value);
  }
  throw new Error("Unknown discount type");
}
~~~

Một switch nhỏ trong **boundary chuyển JSON sang domain policy** có thể hợp lý. Nhưng khi toàn bộ logic nghiệp vụ nằm trong một switch ngày càng dài và xuất hiện ở nhiều caller, ta chỉ **chuyển vị trí phân cấp song song** thành Repeated Conditionals/Long Method.

Với một tập biến thể nhỏ, ổn định và không có nhiều điểm mở rộng, một **discriminated union + switch exhaustive** đôi khi đơn giản hơn cả hệ class. Hãy đánh giá quy mô và lý do thay đổi thật trước khi chọn polymorphism hoặc union.

## 11. Migration: giảm phân cấp mà không phá public API

Đoạn `quoteBefore` nhận `subtotalCents`, `rule` và tùy chọn `calculators`. Đoạn `quoteAfter` chỉ nhận `subtotalCents` và `policy`. **Hai chữ ký khác nhau**; nếu `quoteBefore` là public API, thay trực tiếp không phải refactoring bảo toàn contract.

### 11.1. Phân loại người sử dụng

| Consumer | Đang phụ thuộc vào gì? | Hướng di chuyển |
| --- | --- | --- |
| Checkout nội bộ | Kết quả `PriceQuote` | Đổi sang `DiscountPolicy`, test kết quả |
| Job xử lý campaign | Object `PercentageDiscount` / `FixedDiscount` cũ | Adapter hoặc hydrate policy mới có version |
| Plugin tùy biến calculator | `DiscountCalculator` và registry công khai | **Không được bỏ qua**; cần hợp đồng tương thích hoặc migration riêng |
| API JSON | Mã loại, field và schema rule | Decoder/serializer hỗ trợ loại mới theo phiên bản |
| Báo cáo/audit | Mã rule, kết quả đã chốt | Giữ snapshot giá đã chốt; không tính lại lịch sử tùy ý |

Nếu hệ thống cho phép plugin cung cấp **calculator riêng cho cùng loại rule**, hai chiều có thể thực sự biểu diễn **hai chính sách biến thiên độc lập**. Việc bỏ tham số `calculators` sẽ làm mất một extension point; cần xác minh trước, không tuyên bố Move Method luôn bảo toàn behavior.

### 11.2. Chuyển từng bước có kiểm soát

1. Xác nhận các loại rule và phép tính nào **thực sự đi cặp một-một**.
2. Viết **characterization tests** cho kết quả, lỗi, làm tròn, thứ tự, snapshot và giá đã chốt.
3. Thêm `DiscountPolicy` cùng implementation mới, chưa xóa lớp cũ.
4. Chuyển các caller nội bộ **không có calculator tùy biến** qua hợp đồng mới.
5. Với public caller/plugin, giữ **entry tương thích** hoặc cung cấp adapter, cùng lộ trình deprecation.
6. Chuyển serialization/DI/registry ở boundary có test độc lập.
7. Chỉ bỏ calculator hierarchy cũ khi xác nhận **không còn nơi dùng hợp lệ**, và loại bỏ theo quy tắc versioning.

Không nên triển khai một adapter tương thích kiểu:

~~~ts
// Sai nếu calculator cũ có thể là extension point tùy biến:
function brokenCompatibility(
  subtotalCents: number,
  oldRule: unknown,
  oldCalculators: readonly unknown[]
): number {
  void oldCalculators; // bỏ qua tùy biến mà caller từng dùng!
  // Tự chọn một rule mới rồi trả phí có thể làm đổi hành vi.
  return subtotalCents;
}
~~~

Một lớp tương thích chỉ có giá trị khi **thực sự giữ hợp đồng cũ**. Nếu chưa thể chuyển được plugin custom, giữ đường tính cũ cho nhóm consumer đó hoặc công bố thay đổi breaking có kế hoạch. Không âm thầm bỏ qua tham số từng ảnh hưởng kết quả.

### 11.3. Phân biệt refactoring với thay đổi chính sách

Nếu trước đây giảm tỷ lệ dùng `Math.floor`, sau refactor chuyển sang `Math.round`, **số tiền thay đổi** ở những subtotal không chia hết. Đó là thay đổi nghiệp vụ, không phải chỉ dời method. Tương tự, thay đổi thứ tự áp dụng nhiều giảm giá, đổi scope campaign, đổi currency hoặc đổi thời điểm đọc tier phải được tách và review rõ.

## 12. Các bẫy khi "giảm một chiều phân cấp"

### 12.1. Đưa quá nhiều trách nhiệm vào domain object

Thêm `calculateDiscount`, `renderHtml`, `sendEmail`, `saveToDatabase`, `generatePdf` vào một rule chỉ để xóa các lớp bên ngoài sẽ tạo **Large Class** và coupling sai tầng. Chỉ chuyển hành vi phù hợp **bất biến và lý do thay đổi** của object.

### 12.2. Trộn hai policy độc lập chỉ vì cùng dữ liệu

Hai mức giảm có thể cùng 10% hôm nay nhưng do hai đội sở hữu và thay đổi độc lập. Dùng một shared constant hay base class chỉ để tránh một phép nhân trùng có thể tạo **coupling giả**. Chia sẻ hàm toán học đúng nghĩa nếu cần; giữ policy/config theo owner.

### 12.3. Chuyển subtype thành `GenericRule` với nhiều cờ

~~~ts
type GenericRule = {
  isPercentage: boolean;
  isFixed: boolean;
  rate?: number;
  amount?: number;
  cap?: number;
};
~~~

Kiểu này cho phép nhiều trạng thái không hợp lệ: vừa phần trăm vừa cố định, thiếu cả rate lẫn amount, cap không được định nghĩa khi nào có hiệu lực. Nếu chọn dữ liệu thay vì class, dùng **discriminated union** và validation có nghĩa, không tạo "túi cờ" khó kiểm chứng.

### 12.4. Di chuyển method nhưng giữ registry theo subtype cũ

Nếu `PercentageDiscountPolicy` đã tính được giảm giá, nhưng checkout vẫn có `if (rule instanceof PercentageDiscountPolicy)` để gọi một service cùng tên, ta chưa loại bỏ coupling vào cặp subtype. Cần xem đúng **đường gọi của consumer**, không chỉ sơ đồ class được vẽ lại.

### 12.5. Bỏ qua tính tương thích serialization và identity

ORM discriminator, JSON `kind`, event schema, cache key hoặc plugin registry có thể phụ thuộc tên class và cách khởi tạo. TypeScript compile thành công không bảo đảm dữ liệu lưu cũ được hydrate đúng. Với dữ liệu lịch sử, kiểm tra migration theo version và quyết định có **tái tính** hay dùng **số tiền đã chốt**.

### 12.6. Bỏ các boundary bảo mật/transaction khi gom lớp

Một calculator service có thể vô tình là nơi duy nhất thực thi quyền truy cập, audit hoặc transaction. Nếu move method vào rule và xóa service, phải đảm bảo **chính sách đó được chuyển đến boundary đúng** hoặc giữ nguyên nơi chịu trách nhiệm. Không chuyển authorization vào UI chỉ vì UI cũng tính/hiển thị giảm giá.

### 12.7. Thêm tầng delegation vô nghĩa thay vì giảm phân cấp

Nếu mỗi `PercentageDiscountCalculator` chỉ gọi `PercentageDiscount.discountFor`, còn caller vẫn phải chọn calculator đúng cặp, hai hệ phân cấp vẫn tồn tại, chỉ thêm một **Middle Man**. Một compatibility adapter tạm thời có thể hợp lý, nhưng cần có kế hoạch kết thúc và consumer rõ.

### 12.8. Giảm số class nhưng tăng chi phí runtime không được đo

Composition đôi khi thêm cấp phát hoặc dynamic dispatch, còn `Map`/registry khác có chi phí tìm kiếm. Với hầu hết use case, chi phí này thường nhỏ so với I/O, nhưng **không nên khẳng định không tốn gì**. Nếu là hot path có hàng triệu phép tính, benchmark trên dữ liệu đại diện và kiểm tra GC, latency, memory.

## 13. Quy trình quyết định từ triệu chứng đến kỹ thuật

~~~mermaid
flowchart TD
    A["Hai hệ phân cấp có lớp đi thành cặp"] --> B["Lập bảng ghép cặp, consumer và co-change"]
    B --> C{"Hai chiều là một trách nhiệm hay độc lập?"}
    C -- "Một trách nhiệm bị chia đôi" --> D["Xác định owner của hành vi"]
    D --> E{"Hành vi thuần thuộc invariant của subtype?"}
    E -- "Có" --> F["Move Method vào rule/value object"]
    E -- "Không" --> G["Giữ policy/adapter đúng ranh giới; đưa dữ liệu phù hợp"]
    C -- "Hai chiều độc lập" --> H["Composition/Strategy, bỏ class theo từng tổ hợp"]
    F --> I["Viết contract tests và ca biên"]
    G --> I
    H --> I
    I --> J["Kiểm tra public API, registry, DI, serialization"]
    J --> K{"Hành vi và lý do thay đổi tốt hơn?"}
    K -- "Có" --> L["Chuyển caller dần, bỏ tầng dư sau migration"]
    K -- "Không" --> M["Điều chỉnh abstraction hoặc giữ phân cấp hợp lệ"]
~~~

**Bước 1 — Vẽ bản đồ các cặp.** Chọn một ca thay đổi cụ thể: "thêm giảm giá bậc thang". Ghi class mới phải tạo, registry/caller phải sửa và lý do từng thay đổi.

**Bước 2 — Xác định owner của hành vi.** Calculator có đọc đúng những field của rule không? Có I/O, policy version hoặc side effect khiến logic cần một service riêng không?

**Bước 3 — Kiểm tra hai chiều độc lập hay không.** Nếu mỗi subtype có **một calculator bắt buộc**, cân nhắc Move Method. Nếu mỗi renderer có thể kết hợp với mỗi storage target, cân nhắc composition.

**Bước 4 — Chọn hợp đồng nhỏ theo consumer.** Đừng áp một interface "mọi thứ" chỉ để xóa subclass. Điều consumer cần có thể là `DiscountPolicy.discountFor()`, `ReportRenderer.render()` hoặc `ReportSink.store()`.

**Bước 5 — Viết test trước.** Khóa các ngưỡng, làm tròn, trạng thái rỗng, lỗi, kết quả đã chốt, thứ tự và side effect. Shared tests quan trọng khi nhiều implementation phải giữ cùng một hợp đồng.

**Bước 6 — Refactor theo từng lát.** Chuyển một cặp trước, giữ entry cũ nếu cần, so sánh đường đi và kết quả. Tránh di chuyển đồng thời UI, persistence và domain khi không cần.

**Bước 7 — Kiểm tra kiến trúc sau sửa.** Khi thêm rule mới, có còn phải thêm calculator tương ứng? Khi đổi format báo cáo, có còn phải tạo exporter cho từng destination? Có phát sinh God Class, type switch hoặc Middle Man không?

**Bước 8 — Chỉ kết luận dựa trên bằng chứng.** Số file phải sửa, test cần cập nhật, lỗi thiếu registry và chi phí đọc là những dấu hiệu cụ thể. Không đánh giá chỉ theo số class giảm được.

## 14. Chỉ số và bằng chứng đánh giá thực dụng

| Bằng chứng/chỉ số | Câu hỏi nó giúp trả lời | Giới hạn |
| --- | --- | --- |
| **Số cặp class một-một** | Hai phân cấp có đang ghép theo subtype không? | Cùng số lượng chưa chứng minh phụ thuộc |
| **Co-change trong PR** | Thêm/sửa subtype có luôn buộc sửa loại tương ứng? | Có trường hợp thay đổi đồng thời hợp lệ |
| **Số registry/factory phải cập nhật** | Mở rộng có cần sửa nhiều điểm điều phối không? | Serialization ở boundary vẫn có thể cần registry |
| **Số `instanceof`/cast tại consumer** | Caller có biết quá nhiều về subtype không? | Type guard trên union công khai đôi khi hợp lý |
| **Số method chỉ forward đến cặp tương ứng** | Có thêm Middle Man sau refactor không? | Compatibility adapter tạm có thể có giá trị |
| **Số file sửa khi thêm một subtype** | Thay đổi một lý do có lan rộng không? | Thêm tính năng mới có thể cần UI/test/docs hợp lệ |
| **Số lần lỗi do thiếu đăng ký cặp** | Registry có phải nguồn sự cố? | Cần phân tích nguyên nhân, không chỉ đếm lỗi |
| **Mức cô lập của test** | Có test được công thức rule mà không dựng toàn bộ factory không? | Integration test vẫn cần cho DI/runtime |
| **Kết quả contract tests** | Có giữ các bất biến giá, làm tròn, lỗi không? | Coverage cao không chứng minh kỳ vọng nghiệp vụ đúng |
| **Số tham số/context mới** | Move Method có biến thành God Method không? | Một context nghiệp vụ nhỏ có thể phù hợp |
| **Phụ thuộc từ domain sang SDK/UI** | Hành vi có được đặt sai tầng sau di chuyển không? | Một adapter phù hợp có thể phụ thuộc SDK |
| **Latency/memory hot path** | Có chi phí xử lý thực sự đáng kể không? | Không đo được khả năng hiểu và bảo trì |

### 14.1. Ví dụ trước–sau một thay đổi

| Mục tiêu | Trước | Sau Move Method |
| --- | --- | --- |
| Thêm rule giảm giá mới | Rule + calculator + registry | Rule/Policy mới + mapping ở boundary khi cần |
| Chọn calculator đúng cặp | `supports`, `instanceof` | Caller gọi `policy.discountFor` |
| Nơi chứa công thức tỷ lệ | Class calculator bên ngoài | Policy sở hữu basis points |
| Bảo vệ tiền phải trả không âm | `quoteBefore` | `quoteAfter` |
| Test ca biên và làm tròn | Cần có | **Vẫn cần có** |
| Phân quyền/transaction của hệ thống | Chưa thể hiện trong ví dụ | **Chưa được tự động giải quyết** |
| Plugin tùy biến calculator cũ | Có thể tồn tại | Cần migration riêng nếu có |

Đây là **đánh giá trên ví dụ thiết kế**, không phải kết quả benchmark hay số liệu từ codebase đang triển khai. Khi áp dụng thật, phải kiểm chứng mức thay đổi qua các caller hiện có.

## 15. Các tình huống thực hành

### Tình huống A — Rule và calculator luôn đi thành cặp

Hệ thống có `PercentRule`/`PercentCalculator`, `FixedRule`/`FixedCalculator` và `TierRule`/`TierCalculator`. Các calculator chỉ dùng field của đúng rule tương ứng, không có I/O. Thêm loại mới phải sửa registry.

**Câu hỏi:** có nên bỏ một chiều phân cấp?

**Gợi ý:** có cơ sở để chuyển phép tính về rule hoặc value object/strategy có tên. Viết test ngưỡng, làm tròn, tiền không âm và contract mở rộng. Kiểm tra public API/plugin trước khi xóa calculator cũ.

### Tình huống B — Invoice và HTML renderer

`RetailInvoice` đi với `RetailInvoiceHtmlRenderer`, `WholesaleInvoice` đi với `WholesaleInvoiceHtmlRenderer`. Các renderer có phần HTML giống nhau nhưng khác biệt dữ kiện đầu vào; domain không được import UI framework.

**Gợi ý:** không nên chuyển HTML vào invoice chỉ để giảm cây renderer. Có thể tạo read model/projection và một renderer chung nếu bố cục thật sự giống. Nếu bố cục hoặc quy định pháp lý khác nhau, giữ strategy trình bày riêng.

### Tình huống C — CSV/PDF và lưu local/cloud

Mỗi tổ hợp định dạng–đích lưu có một class: `CsvLocalExporter`, `CsvCloudExporter`, `PdfLocalExporter`, `PdfCloudExporter`.

**Gợi ý:** hai chiều độc lập; dùng `ReportRenderer` và `ReportSink`, ghép bằng composition. Kiểm tra capability và định dạng đầu ra. Không tạo một class cho từng tích Descartes của các biến thể.

### Tình huống D — Hai cây lớp bắt buộc bởi plugin public

Một SDK bên ngoài yêu cầu mỗi `PluginCommand` phải đi với một `PluginCommandHandler`, và các đối tác đã export nhiều cặp class. Team muốn Move Method thẳng vào command.

**Gợi ý:** trước hết kiểm tra hợp đồng plugin, cách load qua reflection, version và consumer. Có thể giữ adapter ở boundary rồi chuyển implementation nội bộ. Không phá SDK public chỉ vì sơ đồ class có vẻ lặp.

### Tình huống E — Một rule cần dữ liệu từ database

`LoyaltyDiscountCalculator` phải đọc lịch sử mua hàng và policy version trước khi tính. Developer đề nghị đưa toàn bộ repository vào `LoyaltyDiscount` để xóa calculator.

**Gợi ý:** không đưa I/O và dependency hạ tầng vào value object chỉ để Move Method. Application service có thể tải snapshot đủ tin cậy rồi gọi domain policy thuần; hoặc giữ domain service với trách nhiệm rõ.

### Tình huống F — Sau refactor vẫn có registry cặp class

Các rule đã có `discountFor()`, nhưng checkout vẫn duyệt `CalculatorRegistry` để tìm một calculator cùng tên rồi calculator gọi lại `rule.discountFor()`.

**Gợi ý:** tầng registry có thể thành Middle Man nếu không còn giá trị. Kiểm tra compatibility/DI; sau migration có thể bỏ để caller dùng hợp đồng rule trực tiếp.

### Tình huống G — Subclass mới làm tròn tiền khác

Rule cũ giảm 15% và làm tròn xuống cent. Rule mới cùng mức nhưng làm tròn nửa lên vì developer dùng `Math.round`, khiến một số báo giá đổi một cent.

**Gợi ý:** đó có thể là thay đổi chính sách, không phải refactoring thuần. Xác nhận quy tắc làm tròn theo từng loại và test 10.001 cent, ngưỡng và các tổng có phần lẻ.

### Tình huống H — Một class trung tâm nhận 30 cờ

Team xóa cả hai cây rồi tạo `DiscountManager.calculate({isPercent, isFixed, isTiered, requiresVip, ...})`. Mỗi lần thêm biến thể phải sửa switch trong manager.

**Gợi ý:** đã đổi từ Parallel Inheritance Hierarchies sang Long Method/Large Class. Chọn abstraction theo capability và lý do thay đổi. Với vài biến thể đơn giản có thể dùng discriminated union + switch exhaustive, nhưng tránh cờ mơ hồ và nhánh rải rác.

### Tình huống I — Storage adapter độc lập với loại document

Có `RetailDocument`, `WholesaleDocument` và `SqlRepository`, `InMemoryRepository`. Mọi repository đều lưu được cả hai loại document theo contract chung, thêm loại document không phải tạo repository mới.

**Gợi ý:** không có bằng chứng về hai phân cấp song song một-một. Giữ hai chiều độc lập và kiểm chứng thực tế qua các thay đổi, không xóa class chỉ vì có nhiều phân cấp.

### Tình huống J — Một số loại báo cáo không hỗ trợ PDF

Team tạo `PdfRenderer` chung cho mọi report, nhưng báo cáo nhạy cảm chỉ được lưu ở kho nội bộ và không được xuất PDF. Runtime ném `NotSupported` khi ghép sai.

**Gợi ý:** composition vẫn cần capability/ràng buộc có thẩm quyền. Có thể giới hạn tổ hợp qua type, factory hoặc validation trước khi tạo tác vụ, thay vì giả vờ mọi định dạng/đích đều thay thế được.

### Tình huống K — Dữ liệu lịch sử và việc đổi type

Các bản ghi campaign cũ lưu tên class `FixedDiscountCalculator`; sau refactor chỉ còn `FixedDiscountPolicy`. Job chạy lại báo cáo năm trước không đọc được dữ liệu.

**Gợi ý:** cần migration/adapter theo version hoặc mapping dữ liệu cũ, và xác nhận có cần **tái hiện số tiền đã chốt** hay không. Không cho rằng đổi thiết kế class là thay đổi storage vô hại.

## 16. Checklist review trước khi giảm một chiều phân cấp

- [ ] Đã xác định **cặp subclass thực sự phải đi cùng**, thay vì chỉ đếm cây lớp.
- [ ] Đã xem lịch sử PR và nơi thay đổi dây chuyền khi thêm một loại mới.
- [ ] Đã phân biệt **một trách nhiệm bị chia đôi** với **hai chiều biến thiên độc lập**.
- [ ] Đã xác định **bất biến và dữ liệu** nào thuộc về chính subtype.
- [ ] Đã kiểm tra method có I/O, serialization, UI, transaction hoặc phụ thuộc policy ngoài không.
- [ ] Đã cân nhắc **Move Method** chỉ khi hành vi thật sự thuộc object/value object đó.
- [ ] Đã cân nhắc **projection hoặc service** khi hành vi thuộc presentation/integration.
- [ ] Đã cân nhắc **composition** khi có nhiều tổ hợp của hai chiều độc lập.
- [ ] Đã chọn contract nhỏ phù hợp consumer; không tạo interface chứa nhiều năng lực không hỗ trợ.
- [ ] Đã test kỳ vọng nghiệp vụ độc lập: ngưỡng, làm tròn, tiền không âm, trạng thái và lỗi.
- [ ] Đã test mở rộng bằng subtype mới mà không phải sửa luồng xử lý chung.
- [ ] Đã giữ hoặc có kế hoạch thay thế public API, DI, plugin, serializer và dữ liệu lưu cũ.
- [ ] Đã phân biệt bug fix/thay đổi chính sách với refactoring bảo toàn behavior.
- [ ] Đã kiểm tra không tạo **God Class, Middle Man, Repeated Conditionals** hoặc global mutable state sau khi đổi.
- [ ] Đã xem quyền truy cập, phiên bản chính sách, snapshot lịch sử và transactional boundary.
- [ ] Đã đánh giá **số nơi sửa thực tế**, độ rõ của test và rủi ro vận hành, không chỉ số class giảm.

### Ghi nhớ

**Parallel Inheritance Hierarchies đáng chú ý khi hai hệ phân cấp tiến hóa theo cặp và buộc consumer, factory hoặc registry phải biết cách ghép chúng.** Nếu hai cây đang chia đôi cùng một hành vi thuần, có thể **đưa phương thức về đối tượng sở hữu dữ liệu và quy tắc** để bỏ cây phụ trợ. Nếu chúng đại diện cho **hai chiều độc lập**, hãy dùng **composition** để ghép những năng lực tương thích thay vì tạo class cho từng tổ hợp. Nếu phần xử lý thuộc presentation, persistence hoặc SDK, giữ nó ở đúng boundary và cân nhắc **projection/adapter** thay vì đẩy vào domain. Luôn xác minh bằng **contract tests, lịch sử co-change và phạm vi thay đổi thực tế**: refactoring tốt làm giảm tri thức phải đồng bộ mà **không làm mờ khác biệt nghiệp vụ hoặc phá hợp đồng của bên sử dụng**.
