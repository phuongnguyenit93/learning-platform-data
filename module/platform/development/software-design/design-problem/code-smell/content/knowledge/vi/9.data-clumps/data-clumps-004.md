# Xác định bất biến và vòng đời chung của nhóm dữ liệu

**Data Clumps** (cụm dữ liệu) là dấu hiệu nhiều giá trị thường xuất hiện cùng nhau trong tham số hàm, thuộc tính lớp, cấu trúc trả về hoặc các luồng truyền dữ liệu. Chỉ thấy ba tham số cùng kiểu xuất hiện nhiều lần chưa đủ để kết luận có *code smell*. Câu hỏi quan trọng hơn là: **các giá trị này có cùng tạo nên một khái niệm, cần bảo vệ bất biến chung và cùng được tạo, thay đổi, sử dụng trong một vòng đời hay không?**

Trong chương **Cụm dữ liệu** của học phần Code Smell, ta sẽ học cách trả lời câu hỏi ấy từ mã, test và ngữ cảnh nghiệp vụ. Khi cụm thực sự có ý nghĩa, việc gom đúng ranh giới có thể giảm sự lặp lại, tránh dữ liệu không nhất quán và làm giảm nguy cơ *Shotgun Surgery*. Khi các giá trị chỉ tình cờ đi cạnh nhau, ép chúng vào một lớp lại có thể tạo ra coupling mới. Tương tự Long Method, Large Class, Duplicate Code hoặc Feature Envy, Data Clumps là **tín hiệu cần điều tra**, không phải mệnh lệnh refactor tự động.

Bài này tập trung vào ba năng lực: nhận diện **bất biến của nhóm**, phân biệt **vòng đời giá trị** với **vòng đời thực thể sở hữu**, và chọn một refactoring có bằng chứng giữ nguyên hành vi.

## 1. Bất biến chung và vòng đời chung nghĩa là gì?

Giả sử mã xử lý chiến dịch khuyến mãi liên tục truyền ba giá trị:

```ts
minAmountMinor: number
maxAmountMinor: number
currency: string
```

Ba trường mô tả **khoảng giá trị đơn hàng được phép tham gia chiến dịch**, tính bằng đơn vị tiền nhỏ nhất. Các câu hỏi không thể trả lời khi nhìn riêng một trường:

- `minAmountMinor` có được vượt `maxAmountMinor` không?
- Nếu `currency` là USD thì hai số tiền phải hiểu theo cent hay theo USD?
- Nếu yêu cầu đổi khoảng từ 100–200 sang 300–500, có được cập nhật từng biên trong hai thời điểm khác nhau không?
- Khi chiến dịch đã phát hành, ai có quyền thay khoảng điều kiện?

**Bất biến chung** là điều kiện đúng đối với *tổ hợp* các thành phần, chẳng hạn `0 <= minAmountMinor <= maxAmountMinor`, cả hai số là số nguyên an toàn và thuộc **cùng một loại tiền**. Chỉ kiểm tra từng `number` là không đủ, vì min và max có thể đều hợp lệ riêng lẻ nhưng thứ tự của chúng lại vô nghĩa.

**Vòng đời chung** cần xem ở ít nhất hai mức:

1. **Vòng đời của giá trị nhóm**: một khoảng được tạo ra khi có đủ min, max và currency; một lần thay khoảng hợp lệ tạo ra **một khoảng mới**; không có giai đoạn một nửa thuộc khoảng cũ và một nửa thuộc khoảng mới.
2. **Vòng đời của chủ thể sở hữu**: chiến dịch được tạo ở trạng thái `draft`, có thể thay khoảng khi còn nháp, rồi chuyển sang `published` và không cho sửa khoảng nữa. Khoảng giá trị tồn tại **bên trong** chiến dịch; nó không tự quyết định chiến dịch đã phát hành chưa.

Đừng nhầm hai mức: `min`, `max` và `currency` có vòng đời chung như **một giá trị**; `campaign.status` có vòng đời riêng như **trạng thái của thực thể**. Gom cả `status` vào `AmountRange` chỉ vì các field cùng nằm trong một bảng là chia trách nhiệm sai.

| Điều quan sát | Bất biến chung? | Vòng đời chung? | Nhận định ban đầu |
| --- | --- | --- | --- |
| Mức tối thiểu, tối đa và currency của một khoảng giá | Có: thứ tự biên, đơn vị, miền giá trị | Có: thay toàn bộ khoảng cùng lúc | Ứng viên tốt cho value object |
| Tên khách hàng và `lastLoginAt` trong báo cáo | Chưa có quy tắc kết hợp rõ | Tên và lần đăng nhập thay đổi độc lập | Chưa đủ bằng chứng gom thành domain object |
| Tọa độ vĩ độ và kinh độ của một vị trí | Có thể cần kiểm tra miền giá trị và cặp tọa độ | Thường tạo/đổi vị trí cùng nhau | Có thể là `GeoPoint` nếu được dùng rộng rãi |
| `customerId` và `orderId` trong log | Không nhất thiết có invariant của cặp | Các ID tồn tại độc lập | Cùng xuất hiện không tự tạo một cụm nghiệp vụ |

## 2. Đặt hợp đồng nghiệp vụ trước khi đổi cấu trúc

Ví dụ xuyên suốt dùng TypeScript. Để tập trung vào việc nhận diện và tách Data Clumps, chiến dịch có hợp đồng cố ý đơn giản:

1. Chỉ hỗ trợ hai mã tiền tệ `VND` và `USD`. Số tiền là **số nguyên không âm theo đơn vị tiền nhỏ nhất** (VND theo đồng, USD theo cent), trong miền số nguyên an toàn của JavaScript.
2. Khoảng chấp nhận **cả hai biên**: `minAmountMinor <= orderValueMinor <= maxAmountMinor`; trường hợp min bằng max được phép.
3. Một đơn hàng với currency hợp lệ nhưng **khác currency của khoảng** trả về `false` khi kiểm tra điều kiện, không tự quy đổi tiền.
4. Chiến dịch bắt đầu ở `draft`. Chỉ khi `draft` mới được đổi khoảng; gọi `publish()` chuyển sang `published`. Không cho publish lại hoặc sửa sau publish.
5. Thao tác tạo/đổi khoảng với dữ liệu không hợp lệ phải ném lỗi trước khi ghi trạng thái; một lần thay đổi thất bại để nguyên khoảng cũ.

Đây là **giả định của ví dụ**, không phải quy tắc áp dụng cho mọi chiến dịch. Hệ thống thật có thể cho sửa khi phát hành, lưu phiên bản, có biên trên không giới hạn, hoặc yêu cầu giới hạn tiền phụ thuộc từng quốc gia. Những lựa chọn đó phải được xác nhận bằng yêu cầu nghiệp vụ và test.

Các kiểu cùng hàm validation dùng cho minh họa trước/sau:

```ts
type Currency = "VND" | "USD";
type CampaignStatus = "draft" | "published";

type RangeSnapshot = Readonly<{
  minAmountMinor: number;
  maxAmountMinor: number;
  currency: Currency;
}>;

function parseCurrency(raw: string): Currency {
  if (raw !== "VND" && raw !== "USD") {
    throw new Error("UNSUPPORTED_CURRENCY");
  }
  return raw;
}

function requireMinorUnits(value: number): void {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("INVALID_AMOUNT");
  }
}

function validateRange(
  minAmountMinor: number,
  maxAmountMinor: number,
  rawCurrency: string
): Currency {
  const currency = parseCurrency(rawCurrency);
  requireMinorUnits(minAmountMinor);
  requireMinorUnits(maxAmountMinor);
  if (minAmountMinor > maxAmountMinor) {
    throw new Error("MIN_EXCEEDS_MAX");
  }
  return currency;
}
```

Hàm `validateRange` hỗ trợ giới thiệu kỹ thuật trong hai phiên bản. Trong mã đang chạy thực, **trước khi refactor có thể chưa có hàm này**: kiểm tra thường bị chép ở nhiều nơi. Khi đó, đưa các kiểm tra về một chỗ phải đi kèm test để tránh làm thay đổi thứ tự lỗi hoặc bỏ sót biến thể nghiệp vụ hợp lệ.

## 3. Trước refactoring: ba trường đi cùng nhau qua nhiều API

```ts
class CampaignBefore {
  private status: CampaignStatus = "draft";
  private minAmountMinor: number;
  private maxAmountMinor: number;
  private currency: Currency;

  constructor(
    readonly id: string,
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ) {
    const currency = validateRange(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
    this.minAmountMinor = minAmountMinor;
    this.maxAmountMinor = maxAmountMinor;
    this.currency = currency;
  }

  configureRange(
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ): void {
    this.requireDraft();
    const currency = validateRange(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
    this.minAmountMinor = minAmountMinor;
    this.maxAmountMinor = maxAmountMinor;
    this.currency = currency;
  }

  matchesOrderValue(
    orderValueMinor: number,
    rawCurrency: string
  ): boolean {
    const currency = parseCurrency(rawCurrency);
    requireMinorUnits(orderValueMinor);
    return (
      currency === this.currency &&
      orderValueMinor >= this.minAmountMinor &&
      orderValueMinor <= this.maxAmountMinor
    );
  }

  getRangeSnapshot(): RangeSnapshot {
    return {
      minAmountMinor: this.minAmountMinor,
      maxAmountMinor: this.maxAmountMinor,
      currency: this.currency,
    };
  }

  getStatus(): CampaignStatus {
    return this.status;
  }

  publish(): void {
    this.requireDraft();
    this.status = "published";
  }

  private requireDraft(): void {
    if (this.status !== "draft") {
      throw new Error("CAMPAIGN_NOT_DRAFT");
    }
  }
}

function formatRangeLabelBefore(
  minAmountMinor: number,
  maxAmountMinor: number,
  currency: string
): string {
  validateRange(minAmountMinor, maxAmountMinor, currency);
  return `${minAmountMinor}–${maxAmountMinor} ${currency}`;
}
```

Ngay cả khi lớp cũ đã kiểm tra đầy đủ, ba field và quy tắc của chúng vẫn xuất hiện ở constructor, `configureRange`, `getRangeSnapshot` và hàm định dạng. Nếu thêm một use case “mức đơn hàng nằm trong khoảng”, các caller có thể truyền ba đối số riêng, quên currency hoặc đảo thứ tự hai biên (cùng là `number`). Đây là **rủi ro về API và sự lan truyền hiểu biết** chứ chưa chắc là một bug đã xảy ra.

Hãy phân biệt vấn đề quan sát được với hệ quả suy đoán:

| Dấu hiệu | Bằng chứng trong ví dụ | Rủi ro cần kiểm chứng ở dự án thật |
| --- | --- | --- |
| Các giá trị luôn đi thành bộ | Ba tham số cùng lặp ở constructor, setter và formatter | Có điểm gọi nào bỏ một giá trị hoặc đảo tham số không? |
| Có quy tắc về cả nhóm | `validateRange` cần min và max cùng lúc | Có code nào sửa từng field, tạo khoảng tạm thời vô nghĩa không? |
| Dữ liệu được dùng như một ý niệm | `getRangeSnapshot` trả toàn bộ ba field | Consumer có đang nhân bản logic kiểm tra không? |
| Biên thay đổi phụ thuộc trạng thái | `requireDraft()` nằm trong `CampaignBefore` | Ai phải quyết định khi nào được thay khoảng? |

Đối tượng `RangeSnapshot` hiện chỉ là **hình dạng dữ liệu ở ranh giới trả về**; nó không có constructor bảo vệ invariant, nên một caller vẫn có thể tự tạo snapshot không hợp lệ. Có một object literal chưa có nghĩa là đã đóng gói được cả quy tắc.

## 4. Sau refactoring: một giá trị sở hữu invariant của cả cụm

Một hướng phù hợp là **Introduce Parameter Object** kết hợp **Replace Primitive with Object**: tạo `AmountRange` chứa min, max, currency cùng các quy tắc bảo vệ. Ta dùng một *immutable value object*: sau khi tạo hợp lệ, không thể thay riêng min, max hoặc currency của instance đó.

```ts
class AmountRange {
  private constructor(
    readonly minAmountMinor: number,
    readonly maxAmountMinor: number,
    readonly currency: Currency
  ) {
    Object.freeze(this);
  }

  static create(
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ): AmountRange {
    const currency = validateRange(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
    return new AmountRange(
      minAmountMinor, maxAmountMinor, currency
    );
  }

  includes(
    orderValueMinor: number,
    rawCurrency: string
  ): boolean {
    const currency = parseCurrency(rawCurrency);
    requireMinorUnits(orderValueMinor);

    return (
      currency === this.currency &&
      orderValueMinor >= this.minAmountMinor &&
      orderValueMinor <= this.maxAmountMinor
    );
  }

  snapshot(): RangeSnapshot {
    return {
      minAmountMinor: this.minAmountMinor,
      maxAmountMinor: this.maxAmountMinor,
      currency: this.currency,
    };
  }
}
```

`AmountRange.create` không cho tạo một khoảng có min vượt max hoặc một currency chưa hỗ trợ. `includes` biết ngay đơn vị của khoảng và từ chối số tiền không hợp lệ. Người dùng không phải mang từng field qua nhiều hàm và tự nhớ cách kiểm tra chung nữa.

`Object.freeze(this)` chặn phép gán lại ba field primitive ở runtime JavaScript trong điều kiện thông thường; `readonly` giúp TypeScript phát hiện thao tác ghi ở compile time. Nếu sau này đối tượng có các mảng, object lồng nhau hoặc date có thể biến đổi, cần xem lại sao chép/bất biến sâu; `Object.freeze` chỉ đóng băng trực tiếp đối tượng.

### Lớp cũ vẫn giữ chính sách vòng đời

```ts
class CampaignAfter {
  private status: CampaignStatus = "draft";
  private range: AmountRange;

  constructor(
    readonly id: string,
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ) {
    this.range = AmountRange.create(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
  }

  configureRange(
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ): void {
    this.requireDraft();
    const replacement = AmountRange.create(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
    // Thay cả nhóm chỉ khi đối tượng mới được tạo thành công.
    this.range = replacement;
  }

  matchesOrderValue(
    orderValueMinor: number,
    rawCurrency: string
  ): boolean {
    return this.range.includes(orderValueMinor, rawCurrency);
  }

  getRangeSnapshot(): RangeSnapshot {
    return this.range.snapshot();
  }

  getStatus(): CampaignStatus {
    return this.status;
  }

  publish(): void {
    this.requireDraft();
    this.status = "published";
  }

  private requireDraft(): void {
    if (this.status !== "draft") {
      throw new Error("CAMPAIGN_NOT_DRAFT");
    }
  }
}

function formatRangeLabelAfter(range: AmountRange): string {
  return `${range.minAmountMinor}–${range.maxAmountMinor} ${range.currency}`;
}
```

Ở lớp `CampaignAfter`, **API công khai cũ vẫn nhận các tham số primitive**, để caller không phải thay đổi đồng loạt. Tuy vậy, ở bên trong, ba field được thay bằng đúng một tham chiếu `AmountRange`. Khi chuyển đổi có kiểm soát đến các caller khác, có thể thiết kế API nhận `AmountRange` trực tiếp nếu có giá trị thực và nếu hợp đồng cho phép.

Với hàm định dạng, so sánh:

```ts
const labelBefore = formatRangeLabelBefore(100_000, 500_000, "VND");

const allowedRange = AmountRange.create(100_000, 500_000, "VND");
const labelAfter = formatRangeLabelAfter(allowedRange);

console.log(labelBefore); // "100000–500000 VND"
console.log(labelAfter);  // "100000–500000 VND"
```

Đây là nơi quan hệ cộng tác trở nên rõ ràng: `CampaignAfter` sở hữu và thay **toàn bộ** `AmountRange`; `AmountRange` sở hữu kiểm tra nội tại; formatter chỉ đọc một giá trị đã hợp lệ. Không có tham chiếu ngược từ `AmountRange` về chiến dịch.

### Cấu trúc phụ thuộc sau thay đổi

```mermaid
classDiagram
    class CampaignAfter {
      -status: CampaignStatus
      -range: AmountRange
      +configureRange(min,max,currency)
      +matchesOrderValue(value,currency)
      +publish()
      +getRangeSnapshot()
    }
    class AmountRange {
      +minAmountMinor: number
      +maxAmountMinor: number
      +currency: Currency
      +create(min,max,currency)
      +includes(value,currency)
      +snapshot()
    }
    CampaignAfter "1" *-- "1" AmountRange : owns current value
```

Composition trong sơ đồ biểu diễn **quyền sở hữu giá trị hiện hành** ở mức mô hình. Một `AmountRange` bất biến cũng có thể được chia sẻ an toàn như một giá trị trong những ngữ cảnh khác; sơ đồ không yêu cầu mỗi giá trị có ID, bảng cơ sở dữ liệu hay vòng đời độc lập.

## 5. Đọc “vòng đời chung” bằng trạng thái và thời điểm thay đổi

Lập một bảng chuyển trạng thái giúp tránh suy luận sai rằng cứ nhóm dữ liệu được tạo cùng nhau là cần một entity độc lập:

| Sự kiện | `Campaign` | `AmountRange` | Điều cần bảo vệ |
| --- | --- | --- | --- |
| Tạo chiến dịch | `draft` | Tạo một khoảng hợp lệ | Không để tồn tại min lớn hơn max |
| Thay chính sách khi còn nháp | Vẫn `draft` | Tạo khoảng mới rồi thay tham chiếu | Không phơi bày trạng thái giữa hai lần sửa |
| Nhập khoảng không hợp lệ | Vẫn `draft` | Giữ nguyên khoảng cũ | Không cập nhật một nửa |
| Publish | Chuyển sang `published` | Giữ nguyên giá trị khoảng | Không làm mất cấu hình đã công bố |
| Yêu cầu sửa sau publish | Giữ `published` | Không đổi | Lỗi `CAMPAIGN_NOT_DRAFT` |
| Xóa/thu hồi chiến dịch trong hệ thống thực | Theo chính sách sản phẩm | Giá trị đi theo chủ sở hữu hoặc bản ghi lịch sử | Không tự suy ra cần xóa mọi dữ liệu audit |

Một chuỗi sự kiện ví dụ:

```text
Campaign draft
  └─ AmountRange(100000, 500000, VND)
            │
      configureRange(200000, 600000, VND)
            ▼
Campaign draft
  └─ AmountRange(200000, 600000, VND)
            │
          publish()
            ▼
Campaign published
  └─ AmountRange(200000, 600000, VND) (giữ nguyên)
```

Hãy đặt thêm câu hỏi về **thời gian sử dụng dữ liệu**, không chỉ thời gian tạo: khi `currency` đổi thì hai biên có còn cùng nghĩa không? Nếu chiến dịch được phiên bản hóa, khoảng ở phiên bản cũ có cần giữ cho đơn đã áp dụng chính sách không? Nếu một range được dùng chung bởi nhiều chiến dịch, liệu thay một chiến dịch có được phép thay đối tượng chung không? Những câu trả lời đó quyết định value object nên bất biến, có cần snapshot lịch sử, hoặc có thật sự cần một entity riêng có ID.

### Bất biến nhóm khác quy tắc của thực thể sở hữu

**Invariant của `AmountRange`:** min và max hợp lệ, cùng currency, min không vượt max. Điều kiện này đúng ở mọi nơi tạo một `AmountRange`.

**Quy tắc của `Campaign`:** chỉ thay khoảng khi `draft`. Quy tắc này cần biết `status` của chiến dịch, nên nằm trong `Campaign`. Nếu cho `AmountRange` biết trạng thái campaign, value object phải phụ thuộc ngược vào owner; phạm vi trách nhiệm bị kéo rộng không cần thiết.

Nếu có một ràng buộc như “mức tối đa của chiến dịch không vượt hạn mức ngân sách toàn tổ chức”, cần xác định ai sở hữu ngân sách, thời điểm kiểm tra và liệu điều kiện có cần transaction. Không nên nhét quy tắc liên nhiều entity vào `AmountRange` chỉ vì nó đọc `maxAmountMinor`.

## 6. Characterization test: bảo vệ kết quả và vòng đời

Với mã cũ chưa có test, *characterization tests* ghi lại các hành vi đang có. Ta chạy **cùng một bộ ca** cho `CampaignBefore` và `CampaignAfter`, với kết quả kỳ vọng xác định theo quy tắc ví dụ. Các đoạn kiểm thử TypeScript dưới đây dùng Vitest; chúng có thể đặt cùng các khai báo trước đó hoặc import từ module phù hợp.

```ts
import { describe, expect, it } from "vitest";

for (const Campaign of [CampaignBefore, CampaignAfter]) {
  describe(Campaign.name, () => {
    it("chấp nhận chính xác hai biên và từ chối ngoài khoảng", () => {
      const campaign = new Campaign(
        "campaign-1", 100, 500, "VND"
      );

      expect(campaign.matchesOrderValue(100, "VND")).toBe(true);
      expect(campaign.matchesOrderValue(500, "VND")).toBe(true);
      expect(campaign.matchesOrderValue(99, "VND")).toBe(false);
      expect(campaign.matchesOrderValue(501, "VND")).toBe(false);
      expect(campaign.matchesOrderValue(250, "USD")).toBe(false);
    });

    it("cho phép khoảng một điểm và số tiền bằng 0", () => {
      const campaign = new Campaign(
        "campaign-2", 0, 0, "USD"
      );
      expect(campaign.matchesOrderValue(0, "USD")).toBe(true);
      expect(campaign.matchesOrderValue(1, "USD")).toBe(false);
    });

    it("từ chối khoảng sai từ lúc tạo", () => {
      expect(() => new Campaign("x", 501, 500, "VND"))
        .toThrow("MIN_EXCEEDS_MAX");
      expect(() => new Campaign("x", -1, 500, "VND"))
        .toThrow("INVALID_AMOUNT");
      expect(() => new Campaign("x", 0, 500, "EUR"))
        .toThrow("UNSUPPORTED_CURRENCY");
    });

    it("lỗi cập nhật không làm thay đổi khoảng hiện tại", () => {
      const campaign = new Campaign(
        "campaign-3", 100, 500, "VND"
      );
      const initial = campaign.getRangeSnapshot();

      expect(() => campaign.configureRange(600, 500, "VND"))
        .toThrow("MIN_EXCEEDS_MAX");
      expect(campaign.getRangeSnapshot()).toEqual(initial);

      campaign.configureRange(200, 600, "USD");
      expect(campaign.getRangeSnapshot()).toEqual({
        minAmountMinor: 200,
        maxAmountMinor: 600,
        currency: "USD",
      });
      expect(campaign.matchesOrderValue(400, "USD")).toBe(true);
      expect(campaign.matchesOrderValue(400, "VND")).toBe(false);
    });

    it("khóa khả năng thay khoảng sau khi publish", () => {
      const campaign = new Campaign(
        "campaign-4", 100, 500, "VND"
      );
      campaign.publish();
      const snapshot = campaign.getRangeSnapshot();

      expect(campaign.getStatus()).toBe("published");
      expect(() => campaign.configureRange(0, 999, "VND"))
        .toThrow("CAMPAIGN_NOT_DRAFT");
      expect(() => campaign.publish())
        .toThrow("CAMPAIGN_NOT_DRAFT");
      expect(campaign.getRangeSnapshot()).toEqual(snapshot);
    });

    it("không chấp nhận đơn hàng có số tiền hoặc currency sai", () => {
      const campaign = new Campaign(
        "campaign-5", 100, 500, "VND"
      );
      expect(() => campaign.matchesOrderValue(-1, "VND"))
        .toThrow("INVALID_AMOUNT");
      expect(() => campaign.matchesOrderValue(300, "EUR"))
        .toThrow("UNSUPPORTED_CURRENCY");
    });
  });
}

describe("AmountRange như giá trị độc lập", () => {
  it("không thể thay một nửa khoảng qua snapshot", () => {
    const range = AmountRange.create(100, 500, "VND");
    const snapshot = range.snapshot();
    (snapshot as { minAmountMinor: number }).minAmountMinor = 900;

    expect(range.minAmountMinor).toBe(100);
    expect(range.maxAmountMinor).toBe(500);
    expect(Object.isFrozen(range)).toBe(true);
  });

  it("formatter giữ nhãn dữ liệu như cũ", () => {
    expect(formatRangeLabelBefore(100, 500, "USD"))
      .toBe("100–500 USD");
    expect(
      formatRangeLabelAfter(AmountRange.create(100, 500, "USD"))
    ).toBe("100–500 USD");
  });
});
```

Test “lỗi cập nhật không làm thay đổi khoảng hiện tại” đặc biệt quan trọng: lỗi liên quan cả min và max, nên việc thay từng field rồi mới kiểm tra có thể gây trạng thái trung gian không hợp lệ. Cả bản trước và sau ở đây đều đã kiểm tra trước khi ghi; bản sau giúp **biểu diễn chính sách đó trực tiếp bằng một giá trị được thay nguyên khối**.

Các ca thử chưa chứng minh hai cách tổ chức tương đương với mọi payload JavaScript, thao tác concurrent hoặc tích hợp database. Trong hệ thống thật, nên thử thêm dữ liệu lịch sử, API public, serialization, các đường lỗi và cách đồng bộ cập nhật. Không tự thay đổi xử lý số, điều kiện biên hay lỗi công khai chỉ vì một phiên bản thiết kế trông sạch hơn.

## 7. Đánh giá xem một nhóm có thật sự cùng vòng đời

Không phải mọi field đi cùng nhau đều có một lifecycle. Hãy xem các dấu hiệu:

| Câu hỏi | Nếu câu trả lời là “có” | Nếu câu trả lời là “không” |
| --- | --- | --- |
| Các field có tạo ra một khái niệm có thể đặt tên chính xác? | Xem xét `AmountRange`, `DateInterval`, `GeoPoint` | Có thể chỉ là tập tham số phục vụ một báo cáo |
| Tính hợp lệ của field này phụ thuộc field khác? | Đặt invariant của cặp/nhóm ở một nơi | Có thể dùng các value type riêng |
| Có cần thay nhiều field như **một thao tác**? | Ưu tiên factory và replacement nguyên khối | Tránh bắt buộc cập nhật các phần độc lập |
| Cùng nhóm có xuất hiện tại nhiều API vì cùng một ý niệm? | Parameter object có thể giảm lặp và đảo tham số | Đừng gom chỉ vì các field vô tình liền nhau |
| Tập field có chung owner và quy tắc về lúc được sửa? | Owner điều phối vòng đời; object con giữ invariant nội bộ | Cân nhắc ranh giới chủ thể khác |
| Nhóm có ID, quyền truy cập, repository và vòng đời độc lập? | Có thể là entity/aggregate riêng | Value object hoặc DTO thường đủ |

Ví dụ **không nên gom vội**: một API trả `customerName`, `lastLoginAt` và `loyaltyPoints`. Chúng đi cùng trong response nhưng có thể được tạo, cập nhật và sở hữu bởi các use case khác nhau. Nếu nhóm chỉ phục vụ trình bày, `CustomerSummaryDto` có thể phù hợp, song điều đó không chứng minh ba field cần một domain object chung với invariant.

Ví dụ **nên cân nhắc gom**: một hệ thống truyền `startEpochMs`, `endEpochMs` và `timezone` qua nhiều API lập lịch. Nếu quy tắc yêu cầu khoảng đúng thứ tự, timezone hợp lệ và các tác vụ luôn cập nhật **cùng một lịch**, đó là ứng viên cho một `ScheduleWindow`. Nhưng cần xác định rõ timestamp có theo UTC hay theo giờ địa phương, cách xử lý DST và liệu timezone thực sự ảnh hưởng tính toán. Nếu không, value object có thể chứa quy tắc sai.

Một nhóm có thể có **cùng bất biến nhưng không cùng chủ sở hữu**. Chẳng hạn `Money` dùng trong đơn hàng, hoàn tiền và hóa đơn: các instance cùng tuân thủ currency và đơn vị, nhưng mỗi nghiệp vụ giữ vòng đời riêng. Ta tái sử dụng *định nghĩa giá trị*, không gắn mọi `Money` vào một entity chung.

### Data Clumps và Primitive Obsession khác gì?

Hai mùi mã có thể đi cùng:

- **Primitive Obsession:** giá trị đơn lẻ mang ý nghĩa sâu (như số tiền có currency, đơn vị và cách làm tròn) nhưng chỉ được biểu diễn bằng primitive.
- **Data Clumps:** một **nhóm giá trị** có xu hướng đi cùng nhau và có thể có quy tắc/vòng đời kết hợp (như min–max–currency).

Tạo `AmountRange` giải quyết việc tập hợp ba field; bên trong vẫn dùng số nguyên primitive là hợp lý nếu hợp đồng hiện tại đơn giản. Nếu có nhiều loại tiền, nhiều phép cộng/trừ, tỷ giá và quy tắc làm tròn, một value object `Money` riêng có thể cần thiết. Không mặc định phải xây cả hai lớp khi chưa có nhu cầu.

## 8. Những cách “gom cụm” làm thiết kế tệ hơn

**Gom cho đủ số lượng:** Tạo `CampaignEverything` chứa min/max/currency, trạng thái, người duyệt, email tác giả và bộ đếm view chỉ vì các trường có mặt trong cùng một bảng. Object mới thiếu cố kết, và các nhóm khác nhau sẽ sửa chung một class.

**Đóng gói bằng getter/setter tự do:** Một lớp `AmountRange` cho phép `setMin` và `setMax` độc lập nhưng chỉ kiểm tra mỗi giá trị không âm vẫn có thể tồn tại với `min > max`. Có class mới không đồng nghĩa đã bảo vệ invariant.

**Chuyển bất biến sang mọi caller:** Nếu formatter, controller và repository đều phải gọi `validateRange` một cách thủ công, chỉ một đường quên kiểm tra có thể đưa dữ liệu sai vào hệ thống. Nên có ranh giới tạo giá trị đáng tin cậy.

**Hai nguồn sự thật:** `Campaign` giữ cả ba field cũ và thêm `AmountRange` mới. Một thao tác cập nhật chỉ thay một bên khiến `getRangeSnapshot` và `matchesOrderValue` mâu thuẫn.

**Lẫn vòng đời:** Cho `AmountRange` tự biết chiến dịch đang `published`, rồi dùng object ấy trong campaign khác sẽ kéo trạng thái của từng thực thể vào khái niệm giá trị dùng chung.

**Không kiểm tra quá trình khôi phục:** Khi đọc database, tự ép kiểu thành `AmountRange` hoặc tạo một object bằng cách bỏ qua factory có thể làm dữ liệu không hợp lệ lọt vào. Cần ranh giới parse/rehydrate có kiểm chứng, kể cả dữ liệu lịch sử.

**Chọn object bất biến nhưng sửa nhiều object riêng lẻ:** Nếu chính sách thực tế yêu cầu đồng thời đổi khoảng và ngân sách, việc thay riêng `AmountRange` trước khi cập nhật ngân sách vẫn có thể tạo mất nhất quán **ở cấp chiến dịch**. Atomic replacement của một value object không tự giải quyết mọi transaction liên nhiều đối tượng.

## 9. Quy trình refactoring có kiểm chứng

Một quy trình vừa đủ thực dụng khi gặp Data Clumps trong codebase:

1. **Tìm chỗ xuất hiện và cách sử dụng nhóm.** Đọc các caller, constructor, setter, DTO và test. Xác định có cùng một ý niệm nghiệp vụ hay chỉ là các cột vô tình ở cạnh nhau.
2. **Ghi invariant của cả nhóm.** Nêu rõ điều kiện liên trường, kiểu/đơn vị, trường hợp rỗng, thứ tự lỗi và giá trị biên. Phân biệt điều kiện cần đúng với mỗi giá trị khỏi điều kiện chỉ đúng trong một use case.
3. **Vẽ vòng đời theo sự kiện.** Nhóm được tạo khi nào, ai sửa, có phải sửa nguyên khối, có lưu phiên bản lịch sử, dùng chung giữa nhiều owner hay không?
4. **Chọn ranh giới sở hữu.** Value object giữ invariant nội tại; entity hoặc application service quyết định ai có quyền và khi nào được thay. Nếu nhóm có ID và vòng đời riêng, cân nhắc entity độc lập.
5. **Bảo vệ hành vi cũ bằng test.** Kiểm tra tạo hợp lệ, min bằng max, biên được bao gồm, currency khác nhau, cập nhật thất bại, xuất snapshot và đổi trạng thái. Ghi lại dữ liệu cũ nếu chưa có tài liệu.
6. **Tạo nhóm có kiểm chứng.** Thêm factory/constructor bảo vệ invariant; thử một số điểm gọi nội bộ bằng parameter object hoặc value object. Không đổi public API hàng loạt nếu chưa cần.
7. **Di chuyển logic và xóa đường cũ đã thay thế.** Chuyển việc kiểm tra và hành vi chung vào object; chỉ giữ một nguồn dữ liệu. Đừng để ba field raw song song với object mới.
8. **Kiểm tra ranh giới tích hợp.** Với JSON, SQL và SDK, chuẩn hóa/validate dữ liệu khi đi vào; chuyển sang biểu diễn bên ngoài khi đi ra. Bảo vệ khả năng khôi phục dữ liệu và tương thích caller.
9. **Đánh giá chi phí thực tế.** Nhóm mới có giảm số tham số dễ đảo, số chỗ kiểm tra lặp và phạm vi sửa khi yêu cầu đổi không? Có tạo thêm chuyển đổi khó hiểu, cache trùng hoặc phụ thuộc vòng không?

### Một lưu ý về dữ liệu đã lưu và cập nhật đồng thời

Giả sử cơ sở dữ liệu vẫn có ba cột `min_amount_minor`, `max_amount_minor` và `currency`. Extract Value Object **không bắt buộc thay schema**; repository có thể đọc ba cột, gọi `AmountRange.create` và ghi ngược ba cột từ snapshot. Tuy nhiên, nếu dữ liệu cũ có hàng `min > max`, factory sẽ từ chối. Cần xác nhận chính sách sửa, cách báo lỗi hoặc chuyển đổi dữ liệu, rồi viết kiểm thử tương ứng; không tự ý xóa hoặc sửa số liệu lịch sử.

Đồng thời, hai tác vụ đều có thể đọc chiến dịch `draft` và cùng thay khoảng. Mỗi `AmountRange` riêng lẻ vẫn hợp lệ nhưng lần ghi sau có thể ghi đè lần trước. Nếu hậu quả quan trọng, dùng version check, transaction hoặc cơ chế đồng bộ phù hợp. **Bất biến trong bộ nhớ** và **tính nhất quán giữa nhiều yêu cầu** là hai cấp bảo vệ khác nhau.

## 10. Bài tập tự đánh giá

**Tình huống A — cặp giá trị luôn đi cùng.** Một dự án có `latitude` và `longitude` trong 12 chữ ký hàm. Một số hàm dùng độ, một số dùng radian. Bạn nên làm gì trước khi tạo `GeoPoint`?

Gợi ý: thống nhất ngữ nghĩa/đơn vị, kiểm tra miền vĩ/kinh độ và ranh giới chuyển đổi. Viết test với vị trí cụ thể; nếu nhóm thực sự được truyền và thay như một vị trí, value object có tên rõ về đơn vị sẽ hữu ích. Chỉ gom hai số mà không giải quyết đơn vị có thể giữ nguyên lỗi.

**Tình huống B — không có invariant liên trường.** `firstName`, `lastName`, `lastLoginAt` liên tục xuất hiện cùng nhau trong kết quả tìm kiếm người dùng. Có cần `PersonLifecycle` chứa cả ba không?

Gợi ý: chưa đủ bằng chứng. Có thể dùng DTO trình bày cho API, nhưng thời điểm đăng nhập có vòng đời độc lập với tên. Đặt tên nhóm theo use case và không nhầm một response shape với domain value object.

**Tình huống C — cập nhật một nửa.** Một hệ thống có `setMinimum(300)` và `setMaximum(500)`. Khoảng cũ là 100–200. Hệ thống từ chối `setMinimum(300)` vì khoảng tạm thời là 300–200. Làm sao cho phép người dùng đổi sang 300–500?

Gợi ý: cung cấp thao tác `replaceRange(300, 500, currency)` xác thực toàn bộ tổ hợp rồi commit cùng lúc. Nếu người dùng được chỉnh bản nháp từng field trên UI, coi các trường chưa hoàn tất là dữ liệu nhập tạm thời, không phát hành domain object bất hợp lệ.

**Tình huống D — cùng giá trị, hai vòng đời.** Hai chiến dịch dùng cùng mẫu khoảng 100–500 VND. Một chiến dịch vừa đổi khoảng sang 200–600, chiến dịch kia giữ nguyên. `AmountRange` nên có ID chung để update cho cả hai không?

Gợi ý: nếu chỉ là giá trị, mỗi campaign có thể giữ một instance bất biến hoặc chia sẻ instance an toàn rồi **thay tham chiếu riêng** khi sửa. Nếu nghiệp vụ cố ý cho nhiều chiến dịch cùng tham chiếu đến một chính sách có ID để cập nhật đồng loạt, đó là entity/policy riêng cần quyền và vòng đời rõ.

**Tình huống E — dữ liệu lịch sử.** Khi deploy phiên bản mới, nhiều bản ghi có `maxAmountMinor = null` vì hệ thống cũ hiểu là không giới hạn. Factory trong bài yêu cầu max là số nguyên. Bạn xử lý thế nào?

Gợi ý: trước tiên xác nhận ý nghĩa `null`. Có thể mô hình hóa `upperBound` tùy chọn trong một kiểu mới hoặc thực hiện migration có kiểm thử. Đừng thay `null` bằng 0 hoặc `Number.MAX_SAFE_INTEGER` nếu chưa chứng minh tương đương trong mọi trường hợp nghiệp vụ.

**Tình huống F — giá trị không âm nhưng currency khác.** Một đơn USD 300 cent được so với khoảng 100–500 VND. Có được coi là đủ điều kiện vì 300 nằm giữa hai biên không?

Gợi ý: không. Đơn vị là một phần của invariant nhóm và việc đối chiếu. Chính sách ví dụ trả `false` khi currency khác; nếu muốn quy đổi, phải xác định tỷ giá, thời điểm và làm tròn như một tính năng riêng, không ẩn trong một getter.

## 11. Checklist xác định bất biến và vòng đời chung

- Nhóm có **một tên nghiệp vụ rõ ràng** và có xuất hiện như một ý niệm thống nhất ở nhiều nơi không?
- Có **invariant liên trường** cần bảo vệ, như thứ tự biên, đơn vị chung, hoặc trạng thái đi kèm dữ liệu không?
- Nếu bỏ một phần tử, nhóm còn mang đúng ý nghĩa không? Nếu tách riêng, những giá trị nào có thể mất tính nhất quán?
- Mọi field có được **tạo/thay/loại bỏ cùng nhau**, hay đang có những phần có vòng đời độc lập?
- Chủ thể nào **sở hữu dữ liệu**, và chủ thể nào quyết định **thời điểm hoặc quyền thay đổi**?
- Có cần thay cả nhóm atomically, giữ snapshot, hay quản lý phiên bản để bảo vệ dữ liệu lịch sử?
- Kết quả lỗi và các giá trị biên đã được kiểm thử trước/sau chưa?
- Value object, parameter object, DTO hoặc entity riêng có đáp ứng đúng nhu cầu với chi phí thấp nhất không?
- Số caller, kiểm tra lặp, lỗi do thiếu field, số module bị ảnh hưởng mỗi lần sửa có giảm theo bằng chứng thực tế không?

**Điểm cần nhớ:** Khi nhận diện Data Clumps, hãy đi xa hơn việc thấy “các field thường đứng cạnh nhau”. Hỏi **chúng phải đúng cùng nhau như thế nào** và **chúng được tạo, thay đổi và sử dụng trong vòng đời nào**. Đưa invariant chung vào một ranh giới có tên rõ, giữ quy tắc vòng đời ở đúng chủ thể sở hữu, rồi kiểm chứng cả hành vi thành công lẫn thất bại. Đó là cách chọn refactoring theo trách nhiệm và khả năng bảo trì thay vì gom dữ liệu máy móc.
