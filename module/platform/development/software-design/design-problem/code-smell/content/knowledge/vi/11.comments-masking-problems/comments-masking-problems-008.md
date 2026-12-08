# Đánh giá bình luận sau tái cấu trúc thay vì xóa theo quy tắc máy móc

> **Chương:** Bình luận che vấn đề  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery và các code smell khác bằng ngữ cảnh, test, chỉ số trước khi chọn refactoring.

Một bình luận (comment) có thể giúp người sau hiểu **vì sao** hệ thống phải làm một việc lạ; nó cũng có thể đang che giấu tên hàm mơ hồ, phương thức quá dài, điều kiện khó đọc hoặc những quy tắc bị sao chép. Sau khi **Rename Method**, **Extract Method**, **Move Method** hay **Extract Class**, một số comment trở nên thừa, một số phải chuyển theo chính sách, và một số có nguy cơ trở thành sai sự thật.

Vì vậy, mục tiêu không phải là “code sạch thì không có comment”, cũng không phải “giữ tất cả comment để an toàn”. Mục tiêu là **đánh giá lại từng bình luận sau tái cấu trúc**, đối chiếu với hành vi, lý do nghiệp vụ và những ràng buộc kỹ thuật thực tế. Chỉ xóa khi thông tin đã được thể hiện rõ ở nơi khác hoặc không còn giá trị; giữ hoặc cập nhật khi nó chứa tri thức quan trọng chưa được biểu đạt.

Sau bài học, bạn có thể:

- Phân biệt comment chỉ nhắc lại code, comment có thể thay bằng tên/kiểu/test và comment giải thích quyết định cần lưu giữ.
- Nhận diện mối liên hệ giữa comment “chia đoạn” và các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery.
- Áp dụng quyết định **giữ – sửa – chuyển – biến thành mã/test – xóa** cho từng bình luận sau refactor.
- Kiểm chứng hành vi trước/sau bằng characterization test, test ngưỡng, lỗi và tác dụng phụ.
- Giữ được những giải thích về chính sách lịch sử, trình tự thực thi, tương thích API, workaround, an toàn hoặc thuật toán khó.
- Review một PR refactoring mà không xóa nhầm tri thức hoặc để lại comment lỗi thời.

## 1. “Bình luận che vấn đề” là gì?

Một comment có thể là **triệu chứng của code khó hiểu** khi người viết phải giải thích dài dòng những việc lẽ ra tên gọi và cấu trúc đã phải thể hiện.

```ts
// Kiểm tra đơn hàng.
if (!order.id || order.lines.length === 0 || order.totalCents < 0) {
  throw new Error("Invalid order");
}
```

Comment `// Kiểm tra đơn hàng` chỉ nhắc lại khối `if`. Nếu đây là một đoạn lặp trong nhiều nơi hoặc nằm giữa một Long Method, tên rõ hơn có thể làm công việc của nó:

```ts
function ensureOrderCanBeSubmitted(order: Order): void {
  if (!order.id || order.lines.length === 0 || order.totalCents < 0) {
    throw new Error("Invalid order");
  }
}
```

Sau refactor, caller chỉ cần gọi `ensureOrderCanBeSubmitted(order)`; comment “kiểm tra đơn hàng” trở nên thừa. Nhưng nếu nghiệp vụ có ngoại lệ không hiển nhiên — chẳng hạn “đơn bằng 0 vẫn hợp lệ do thanh toán bằng điểm” — thông tin đó phải được thể hiện bằng logic, test hoặc comment lý do, chứ không được xóa vì mục tiêu giảm số comment.

**Không phải mọi comment đều là smell.** Comment về lý do một ngưỡng thời gian, bất biến của thuật toán, hợp đồng phiên bản cũ, hạn chế bảo mật hay ràng buộc transaction có thể là một phần quan trọng của khả năng bảo trì. Vấn đề cần xử lý là **sự lệch nhau giữa comment, tên gọi, cấu trúc và sự thật nghiệp vụ**.

## 2. Phân loại comment trước khi đưa ra quyết định

| Loại | Ví dụ | Hướng xem xét |
| --- | --- | --- |
| **Mô tả cú pháp** | `// tăng biến đếm` trên `count++` | Thường xóa khi code đã rõ |
| **Chia vùng Long Method** | `// validate`, `// calculate`, `// save` | Cân nhắc Extract Method, rồi đánh giá lại comment |
| **Tên gọi/ý định không rõ** | `// gửi mail xác nhận` trên `process(a, b)` | Rename Method, tách trách nhiệm nếu cần |
| **Lý do chính sách** | “Đơn lập trước mốc X phải giữ giá cũ khi báo lại” | Giữ hoặc cập nhật gần nơi sở hữu quy tắc |
| **Ràng buộc thứ tự** | “Consumer đọc dữ liệu đã commit, nên phát event sau commit” | Giữ nếu đúng, thêm test/contract phù hợp |
| **Workaround được xác minh** | Lý do tránh hành vi của dependency ở phiên bản cụ thể | Giữ phạm vi, điều kiện bỏ và nguồn thật nếu có |
| **Thuật toán khó** | Bất biến vòng lặp, chứng minh biên, tối ưu hiệu năng | Giữ/làm rõ khi tên hàm chưa diễn đạt đủ |
| **Hợp đồng API** | Đơn vị cents, ý nghĩa `null`, lỗi, phiên bản | Cập nhật tại API/tài liệu hợp đồng |
| **TODO/FIXME** | Việc chưa hoàn thành, lý do, điều kiện xử lý | Xác minh còn hiệu lực và chuyển đúng nơi |
| **Comment lỗi thời** | Nói “chỉ đọc” nhưng hàm đã ghi DB | Sửa hoặc xóa sau khi tìm sự thật |
| **Code bị vô hiệu hóa** | Nhiều dòng cũ được `//` để giữ lại | Thường xóa nếu chỉ để nhớ lịch sử; cân nhắc test/tài liệu migration |
| **Directive/license/generated marker** | Lint directive, giấy phép, chỉ dẫn code generation | Không xóa máy móc; kiểm tra yêu cầu của công cụ/pháp lý |

Một quy tắc thực dụng là **để code nói rõ nó làm gì; để comment bổ sung điều khó suy ra từ code**. Đây không phải luật tuyệt đối: giải thích cách triển khai có thể cần thiết với thuật toán, ràng buộc concurrency hay hệ thống phức tạp.

### Hai cực đoan cần tránh

**Giữ tất cả comment:** tên hàm và hành vi đổi, bình luận không đổi, dẫn tới “tài liệu ngay trong code” sai sự thật. Người đọc có thể tin một bình luận cũ hơn là kết quả của chương trình.

**Xóa tất cả comment:** làm mất nguyên nhân của workaround, mốc lịch sử, lý do lựa chọn thứ tự commit, cảnh báo an toàn hay điều kiện bỏ tương thích. Những tri thức đó đôi khi không được lưu ở nguồn nào khác.

## 3. Bình luận có thể che những code smell nào?

| Quan sát | Giả thuyết thiết kế | Kỹ thuật ứng viên | Phải kiểm chứng |
| --- | --- | --- | --- |
| Hàm có nhiều `// bước 1`, `// bước 2`, `// bước 3` | **Long Method** | Extract Method, đặt tên theo ý định | Thứ tự gọi, `await`, lỗi và trạng thái có giữ nguyên? |
| Class có vùng `// billing`, `// email`, `// report` | **Large Class / Divergent Change** | Extract Class, Move Method | Các cụm có lý do thay đổi độc lập? |
| Cùng comment mô tả một công thức ở nhiều nơi | **Duplicate Code** | Gom policy/hàm chung | Các bản sao có cùng ngữ nghĩa, điều kiện biên không? |
| Comment giải thích cách đọc sâu cấu trúc đối tượng khác | **Feature Envy** | Move Method hoặc domain service phù hợp | Ai sở hữu dữ liệu, hành vi và bất biến? |
| “Sửa quy tắc này nhớ sửa thêm ba file khác” | **Shotgun Surgery** | Tập trung quyết định, tạo hợp đồng | Có một quy tắc chung hay nhiều hợp đồng riêng? |
| “Đây là magic number cho client cũ” | Ý định bị che | Hằng số có tên + lý do tương thích | Quy tắc có còn áp dụng và được test? |

Không nên chẩn đoán Large Class chỉ bằng số comment hay xóa comment để giảm “mùi”. Comment là **gợi ý nơi cần đọc**, còn bằng chứng là ngữ cảnh, test, phụ thuộc, lịch sử thay đổi và chi phí sửa mã thực tế.

## 4. Câu hỏi đánh giá từng comment **sau** refactoring

Với mỗi comment gần đoạn mã vừa thay đổi, hỏi:

1. **Đúng không?** Nó còn mô tả chính xác điều kiện, kiểu dữ liệu, ngoại lệ và thứ tự thực thi?
2. **Có trùng với code mới không?** Tên hàm, type, guard clause hoặc một test có thể đã truyền đạt hết nội dung.
3. **Có bổ sung lý do không hiển nhiên không?** Vì sao tồn tại mốc, ngoại lệ, workaround, thứ tự hay giới hạn?
4. **Còn đúng chủ sở hữu không?** Quy tắc đã chuyển sang class mới, vậy comment nằm ở đâu để người sửa chính sách nhìn thấy?
5. **Có nguồn kiểm chứng không?** Hợp đồng nghiệp vụ, tài liệu, test, issue/PR có thật hoặc người phụ trách?
6. **Có thể chuyển thành test hoặc kiểu dữ liệu không?** Ví dụ ranh giới `start < end`, trạng thái hợp lệ hay đơn vị tiền.
7. **Có nguy cơ gây hại không?** Một lời giải thích lỗi thời có khiến người đọc sửa sai?
8. **Sửa comment có vô tình đổi hợp đồng không?** Nếu code và comment mâu thuẫn, cần xác minh trước khi quyết định.

### Ma trận hành động

| Đánh giá | Hành động | Ví dụ |
| --- | --- | --- |
| Chỉ nhắc lại tên hàm đã rõ | **Xóa** | `// cộng phí vùng xa` trên `remoteSurchargeCents()` |
| Lý do còn đúng nhưng cách viết cũ sai | **Sửa** | Làm rõ điều kiện ngưỡng thời gian |
| Quy tắc chuyển sang nơi khác | **Chuyển** | Mang comment về chính sách sang `LegacyPricingPolicy` |
| Điều kiện khó hiểu có thể đặt tên | **Biến thành mã/test** | `// đủ điều kiện` → `isEligibleForBenefit()` |
| Workaround hay hợp đồng vẫn cần | **Giữ và làm rõ** | Mô tả nguyên nhân, phạm vi, điều kiện loại bỏ |
| TODO đã xong hoặc thông tin không còn đúng | **Xác minh rồi xóa/đóng** | TODO trỏ tới đoạn mã đã được thay và có test |
| Comment là directive hoặc tài liệu bắt buộc | **Giữ/cập nhật đúng quy định** | API docs, license, tool directive |

Một comment có thể cần **vừa chuyển vừa sửa**, hoặc vừa biến thành test vừa giữ một câu lý do nghiệp vụ. Không có quy tắc một-nhãn-cho-mọi-trường-hợp.

## 5. Ví dụ xuyên suốt: comment theo bước che một hàm tính giá

Giả sử ứng dụng báo phí giao hàng dựa trên khối lượng tính bằng **gram**, dịch vụ `STANDARD`/`EXPRESS` và vùng `LOCAL`/`REMOTE`. Trong **hợp đồng giả định của bài học**, đơn đặt **trước 00:00 UTC ngày 01/01/2025** được giữ khoản điều chỉnh **-100 cents** khi tính lại báo giá sau này. Đơn đặt đúng mốc hoặc sau mốc không được điều chỉnh.

Đây là chính sách ví dụ để học cách bảo tồn **lý do nghiệp vụ**; không phải quy tắc thực tế của một hãng vận chuyển. Số tiền là số nguyên cents của một tiền tệ đã xác định. Ví dụ chưa giải quyết vấn đề đa tiền tệ, thuế hay khối lượng tối đa.

### 5.1. Trước refactoring: mỗi khối đều có comment mô tả

```ts
type ShippingMode = "STANDARD" | "EXPRESS";
type ShippingZone = "LOCAL" | "REMOTE";

type QuoteInput = {
  weightGrams: number;
  mode: ShippingMode;
  zone: ShippingZone;
  bookedAtEpochMs: number;
};

const LEGACY_CUTOFF_UTC_MS =
  Date.parse("2025-01-01T00:00:00.000Z");

function quoteShippingFeeCents(input: QuoteInput): number {
  // Kiểm tra trọng lượng.
  if (!Number.isSafeInteger(input.weightGrams)
      || input.weightGrams <= 0) {
    throw new Error("Invalid weight");
  }

  // Tính số block kg.
  const billableKg = Math.ceil(input.weightGrams / 1000);

  // Xác định phí cơ bản và phí theo block.
  let totalCents = input.mode === "EXPRESS" ? 5000 : 2000;
  totalCents += billableKg *
    (input.mode === "EXPRESS" ? 700 : 300);

  // Cộng phụ phí vùng xa.
  if (input.zone === "REMOTE") {
    totalCents += 1000;
  }

  // Giảm tiền cho đơn cũ.
  if (input.bookedAtEpochMs < LEGACY_CUTOFF_UTC_MS) {
    totalCents -= 100;
  }

  // Trả kết quả.
  return totalCents;
}
```

Comment `// Kiểm tra trọng lượng`, `// Cộng phụ phí vùng xa` và `// Trả kết quả` chỉ kể lại các thao tác. Chúng đóng vai trò **tiêu đề tạm** trong một hàm gồm nhiều trách nhiệm nhỏ. Sau khi trích hàm có tên rõ, các comment ấy thường không còn giá trị.

Ngược lại, `// Giảm tiền cho đơn cũ` **chưa đủ**: nó không cho biết vì sao một mốc lịch sử còn ảnh hưởng tới báo giá hiện tại. Người sau có thể “dọn code cũ” và xóa điều kiện `bookedAtEpochMs < LEGACY_CUTOFF_UTC_MS`, làm giá của đơn lịch sử thay đổi.

### 5.2. Khóa hợp đồng và điều kiện biên trước khi sửa

| Quy tắc | Hành vi cần giữ |
| --- | --- |
| Khối lượng | Số nguyên an toàn lớn hơn 0; sai thì throw `Invalid weight` |
| Block tính cước | `Math.ceil(weightGrams / 1000)`; 1001 gram tính 2 block |
| Standard | 2000 cents cơ bản + 300 cents mỗi block |
| Express | 5000 cents cơ bản + 700 cents mỗi block |
| Vùng REMOTE | Cộng 1000 cents |
| Đặt trước cutoff UTC | Trừ 100 cents, kể cả khi tính lại giá sau mốc |
| Đặt đúng/sau cutoff | Không trừ |
| Output | Số cents; không I/O trong ví dụ |

Điểm cần xác nhận với miền nghiệp vụ là **thời điểm lập đơn** (không phải lúc tạo báo giá) quyết định điều chỉnh lịch sử. Không bịa ra một mã issue hoặc dẫn “quy định pháp lý” nếu chưa có nguồn thực tế.

### 5.3. Sau refactoring: tên mã thể hiện “cái gì”, comment giữ “vì sao”

Đoạn tiếp theo là **phiên bản thay thế** cho `quoteShippingFeeCents` ở trên. Không khai báo cả hai phiên bản cùng tên trong một file:

```ts
const SHIPPING_RATES = {
  STANDARD: { baseCents: 2000, perStartedKgCents: 300 },
  EXPRESS: { baseCents: 5000, perStartedKgCents: 700 }
} as const;

function ensureValidWeight(weightGrams: number): void {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid weight");
  }
}

function startedKilograms(weightGrams: number): number {
  return Math.ceil(weightGrams / 1000);
}

function remoteSurchargeCents(zone: ShippingZone): number {
  return zone === "REMOTE" ? 1000 : 0;
}

function historicalAdjustmentCents(bookedAtEpochMs: number): number {
  // Hợp đồng minh họa: đơn đặt trước mốc UTC vẫn được giữ
  // điều chỉnh -100 cents khi báo giá lại. Đừng dùng ngày hiện tại:
  // điều kiện áp dụng theo lúc lập đơn, không phải lúc báo giá.
  return bookedAtEpochMs < LEGACY_CUTOFF_UTC_MS ? -100 : 0;
}

function quoteShippingFeeCents(input: QuoteInput): number {
  ensureValidWeight(input.weightGrams);
  const rate = SHIPPING_RATES[input.mode];
  const billableKg = startedKilograms(input.weightGrams);

  return rate.baseCents
    + billableKg * rate.perStartedKgCents
    + remoteSurchargeCents(input.zone)
    + historicalAdjustmentCents(input.bookedAtEpochMs);
}
```

**Đánh giá comment sau khi tách:**

- **Xóa** các comment chỉ mô tả kiểm tra, làm tròn, phụ phí và trả giá trị; tên hàm, hằng số và biểu thức đã rõ.
- **Sửa** comment “giảm tiền cho đơn cũ” thành giải thích đúng *vì sao phải duy trì khoản điều chỉnh* và *thời điểm nào quyết định áp dụng*.
- **Chuyển** comment có lý do lịch sử vào ngay `historicalAdjustmentCents()` — nơi sở hữu logic đó sau refactor.
- **Giữ nguyên hành vi**: `<` không thành `<=`; không đổi hằng số, quy tắc làm tròn, giá, lỗi hoặc số lần tính.

Ở một hệ thống thực, comment tốt còn có thể trỏ đến **tài liệu chính sách hoặc quyết định đã được xác minh**, nếu tồn tại. Không cần mọi comment phải có một đường link; quan trọng là thông tin chính xác và được giữ cập nhật.

## 6. Characterization test giúp chứng minh hành vi vẫn đúng

Comment không thể thay cho test, nhất là khi một điều kiện biên đã được chuyển sang hàm mới. Ví dụ dùng **Vitest** và các kiểu/hàm ở trên. Chạy cùng bộ test trên **một phiên bản implementation trước hoặc sau** tại một thời điểm:

```ts
import { describe, expect, it } from "vitest";

const cutoff = Date.parse("2025-01-01T00:00:00.000Z");

describe("quoteShippingFeeCents", () => {
  it("giữ cách làm tròn block Standard", () => {
    const quote: QuoteInput = {
      weightGrams: 1000,
      mode: "STANDARD",
      zone: "LOCAL",
      bookedAtEpochMs: cutoff
    };

    expect(quoteShippingFeeCents(quote)).toBe(2300);
    expect(quoteShippingFeeCents({
      ...quote,
      weightGrams: 1001
    })).toBe(2600);
  });

  it("giữ phụ phí vùng xa Express", () => {
    expect(quoteShippingFeeCents({
      weightGrams: 1001,
      mode: "EXPRESS",
      zone: "REMOTE",
      bookedAtEpochMs: cutoff
    })).toBe(7400);
  });

  it("phân biệt đúng mốc UTC và ngay trước mốc", () => {
    const quote: QuoteInput = {
      weightGrams: 1000,
      mode: "STANDARD",
      zone: "LOCAL",
      bookedAtEpochMs: cutoff
    };

    expect(quoteShippingFeeCents({
      ...quote,
      bookedAtEpochMs: cutoff - 1
    })).toBe(2200);
    expect(quoteShippingFeeCents(quote)).toBe(2300);
  });

  it.each([0, -1, 1.5, Number.NaN, Number.POSITIVE_INFINITY])(
    "từ chối trọng lượng không hợp lệ %s",
    (weightGrams) => {
      expect(() => quoteShippingFeeCents({
        weightGrams,
        mode: "STANDARD",
        zone: "LOCAL",
        bookedAtEpochMs: cutoff
      })).toThrow("Invalid weight");
    }
  );
});
```

Test `cutoff - 1` và `cutoff` bảo vệ toán tử **`<`**. Nếu xóa comment mà không bảo vệ ngưỡng, người khác có thể tưởng “đơn cũ” gồm cả đơn ở đúng thời điểm cutoff. Comment giải thích **lý do quy tắc tồn tại**; test bảo vệ **hành vi quy tắc phải có**. Chúng bổ sung cho nhau.

Bộ test này không kiểm tra mọi rủi ro của hệ thống tiền thật, như số quá lớn làm mất độ chính xác, dữ liệu multi-currency hoặc persistence. Nếu phát hiện vấn đề đó, hãy xác nhận yêu cầu và xử lý trong thay đổi có chủ đích, không coi phần phát triển thêm là refactoring giữ nguyên hành vi.

## 7. Những comment về “vì sao” rất đáng giữ

### 7.1. Thứ tự tác dụng phụ và transaction

```ts
async function finalizeOrder(
  orderId: string,
  repository: OrderRepository,
  events: EventPublisher
): Promise<void> {
  await repository.markPaid(orderId);

  // Consumer đọc đơn sau khi nhận event, nên phải bảo đảm
  // trạng thái đã được commit và có thể đọc trước khi phát event.
  await events.publishOrderPaid(orderId);
}
```

Đoạn ví dụ này chỉ đúng như comment nếu `markPaid()` thực sự resolve **sau khi dữ liệu được commit và đọc thấy** theo hợp đồng repository. `await` tự nó **không bảo đảm tính nguyên tử giữa DB và message broker**. Nếu yêu cầu hệ thống là chống mất event sau khi commit nhưng trước khi publish, cần đánh giá transactional outbox hoặc giải pháp tương đương.

Đây là comment nêu **lý do về thứ tự**, không chỉ kể lại code. Nếu Extract Method và chuyển publish sang một lớp khác, phải xem comment nên chuyển theo quy tắc hay được bổ sung vào tài liệu contract. Một fake test có thể kiểm tra trace `markPaid → publish`, còn tính đúng transaction cần integration/contract test phù hợp.

### 7.2. Workaround có phạm vi và điều kiện bỏ

Một workaround được ghi chú tốt nên trả lời:

- Sự cố nào đã **được xác nhận** và xảy ra trong hoàn cảnh nào?
- Vì sao implementation hiện tại phải khác cách làm thông thường?
- Khi nào workaround còn bắt buộc, ai sở hữu quyết định?
- Điều kiện nào cho phép bỏ, test nào phải chạy để xác nhận?
- Có tài liệu, issue hoặc PR **thật** để truy vết không?

Comment `// hack, don't touch` không chứa các thông tin đó. Nhưng thiếu comment tốt không đồng nghĩa code workaround có thể xóa an toàn. Khi chưa biết nguyên nhân, phải điều tra trước.

### 7.3. Hợp đồng API, đơn vị và giá trị đặc biệt

Một `number` trong TypeScript không nói rõ đó là cents, kilograms, seconds hay milliseconds. Tài liệu API ngắn giải thích **đơn vị, ý nghĩa thời điểm, ngoại lệ và đặc điểm nullability** có thể giúp caller tránh lỗi.

Ví dụ, docstring đặt ở API thực tế có thể nói:

```ts
/**
 * Báo phí vận chuyển tính theo cents.
 * bookedAtEpochMs là thời điểm đặt đơn, không phải thời điểm báo lại giá.
 * Ném Error("Invalid weight") nếu trọng lượng không hợp lệ.
 */
```

Docstring trên chỉ minh họa nội dung; nó phải được đặt ngay trước khai báo API thực tế chứ không đứng lẻ trong mã sản phẩm. Nếu tên và kiểu đã biểu đạt một phần, tài liệu chỉ cần giữ phần **hợp đồng chưa rõ**.

### 7.4. Bất biến của thuật toán và lựa chọn tối ưu

Một thuật toán tìm kiếm hoặc đồng bộ có thể cần bình luận về invariant của vòng lặp, tính đúng đắn của một phép so sánh ít trực quan hoặc lựa chọn độ phức tạp. Bình luận “`// binary search`” trên hàm `binarySearch` thường thừa; nhưng “các phần tử trước `left` luôn đã được xử lý” có thể quan trọng để không vô tình phá thuật toán.

### 7.5. Ràng buộc bảo mật và dữ liệu nhạy cảm

Nếu hệ thống có chính sách không ghi token, email đầy đủ hoặc thông tin thanh toán vào log, comment giải thích **nguyên nhân và phạm vi** có thể cần giữ. Tốt hơn nữa, mã nên dùng logger có hợp đồng an toàn và test để tránh lộ dữ liệu. Tên `safeLog` **không phải bằng chứng** chính sách đã được đáp ứng.

## 8. Xử lý TODO, FIXME, comment-out và directive

### TODO/FIXME

Một TODO có ích nêu rõ hành động, điều kiện hoàn thành và nguồn truy vết nếu có. Ví dụ:

```ts
// TODO: Bỏ nhánh đọc trường old_amount chỉ sau khi các consumer
// dùng schema cũ được nâng cấp và contract test xác nhận tương thích.
```

Sau khi chuyển logic sang module mới, hãy xem TODO phải chuyển theo **nơi sở hữu nhánh tương thích** hay đã được giải quyết. Không tự tạo mã issue hoặc tuyên bố vấn đề đã đóng khi chưa có bằng chứng.

### Comment-out code

```ts
// let total = calculateOldTotal(lines);
// total -= discount;
const total = calculateOrderTotal(lines);
```

Nếu hai dòng cũ chỉ để nhớ phiên bản trước, thông thường version control đã lưu lịch sử; hãy xác minh rồi xóa. Nếu mã cũ chứa một hợp đồng cần so sánh hoặc thuật toán chưa được bảo vệ, có thể chuyển thành test/tài liệu migration thay vì giữ một đoạn không chạy.

### Directive, license và mã sinh tự động

Các dòng như `/* eslint-disable ... */`, header giấy phép, annotation cho công cụ tạo mã hoặc comment bắt buộc của framework có thể ảnh hưởng build, quyền sử dụng hoặc runtime. Không xóa theo quy tắc “comment nào cũng nên gọn”. Khi cần sửa mã sinh tự động, ưu tiên sửa **nguồn phát sinh** theo quy trình của dự án.

## 9. Comment sau Move Method và Extract Class nên nằm ở đâu?

Giả sử chính sách điều chỉnh giá được chuyển từ `CheckoutService` sang `HistoricalPricePolicy`:

```text
Trước:
  CheckoutService
    // Đơn lịch sử được điều chỉnh theo hợp đồng cũ.
    logic tính giá + gửi email

Sau:
  CheckoutService
    gọi HistoricalPricePolicy.adjust(...)

  HistoricalPricePolicy
    // Lý do tồn tại điều chỉnh lịch sử được giữ ở đây.
    logic điều chỉnh giá
```

Nguyên tắc:

1. Comment giải thích **quy tắc** nên ở nơi quy tắc được sở hữu và thay đổi.
2. Comment mô tả **hợp đồng của caller** có thể vẫn cần ở API công khai.
3. Tránh sao chép nguyên comment sang mọi caller, vì thông tin nhiều bản sao dễ lệch.
4. Sau khi trích hàm, kiểm tra comment còn nhắc đúng tên, đơn vị, vùng xử lý lỗi, transaction.
5. Nếu có đoạn comment bảo “sửa file A phải sửa file B”, cân nhắc đây là tín hiệu Shotgun Surgery: có thể tập trung một quy tắc hay test hợp đồng tốt hơn không?

Chuyển comment không phải mục tiêu độc lập. Mục tiêu là **tri thức có đúng chủ sở hữu và người sửa có tìm thấy không**.

## 10. Quy trình đánh giá bình luận sau refactoring

```mermaid
flowchart TD
    A["Chọn mục tiêu refactoring"] --> B["Đọc code và kiểm kê comment"]
    B --> C["Xác nhận hành vi, lý do và hợp đồng"]
    C --> D["Bổ sung test baseline khi cần"]
    D --> E["Refactor nhỏ: rename, extract, move"]
    E --> F["Đọc lại từng comment theo code mới"]
    F --> G{"Comment còn chính xác?"}
    G -- "Không" --> H["Sửa / chuyển / xóa có lý do"]
    G -- "Có" --> I{"Có bổ sung tri thức?"}
    I -- "Không" --> H
    I -- "Có" --> J["Giữ hoặc làm rõ ở nơi sở hữu"]
    H --> K["Đối chiếu test, lỗi và hành vi"]
    J --> K
    K --> L{"Không mất tri thức quan trọng?"}
    L -- "Chưa" --> M["Xem lại comment và ranh giới"]
    M --> F
    L -- "Có" --> N["Hoàn tất review"]
```

### Bước 1 — Xác định thay đổi thực sự cần làm

Ví dụ: “Tách các bước tính giá thành hàm có tên để dễ đọc và tránh comment chỉ chia khối”. Không đặt mục tiêu “xóa càng nhiều comment càng tốt”. Đọc code xung quanh, caller, test, thời điểm lấy dữ liệu và các phần có side effect.

### Bước 2 — Phân loại comment hiện tại và đánh dấu tri thức phải giữ

Ghi những comment chỉ kể lại việc làm, những comment nói về lý do nghiệp vụ, workaround, API, bảo mật, tài liệu bắt buộc. Nếu comment mô tả hành vi nhưng không có test, cân nhắc characterization test hoặc xác minh hợp đồng trước.

### Bước 3 — Refactor từng bước nhỏ

Đặt tên, tách hàm thuần, chuyển phương thức về nơi sở hữu trách nhiệm. Tránh đồng thời thay mốc lịch sử, quy tắc tính, thứ tự `await`, kiểu lỗi, default hay ranh giới giao dịch. Nếu phát hiện bug, ghi thành thay đổi nghiệp vụ có chủ đích và test riêng.

### Bước 4 — Đọc lại comment **sau** khi thấy code mới

Đến lúc này mới quyết định comment nào thừa. Một comment `// validate` có thể từng là cột mốc đọc Long Method nhưng trở nên dư thừa sau khi có `ensureValidWeight()`. Một comment về “lý do tương thích” không mất giá trị chỉ vì hàm ngắn hơn.

### Bước 5 — Kiểm thử và review phần tri thức bị xóa

Chạy test kết quả, lỗi, điều kiện biên, trace tác dụng phụ và hợp đồng tích hợp nếu liên quan. Reviewer nên hỏi **“tri thức nào biến mất trong diff, và giờ nó nằm ở đâu?”**. Nếu không có câu trả lời đáng tin, cần bổ sung comment/test/tài liệu hoặc xác minh thêm.

### Bước 6 — Ghi chú quyết định quan trọng

Nếu comment ghi lại một ngoại lệ lịch sử, policy hoặc workaround khó nhận ra, cần xác định ai phụ trách, điều kiện bỏ và tài liệu hỗ trợ. Không yêu cầu mỗi comment phải có một ADR hay issue; chọn mức ghi chú tương xứng với rủi ro.

## 11. Chỉ số hữu ích nhưng không phải thước đo chất lượng trực tiếp

| Tín hiệu | Có thể phát hiện | Không chứng minh |
| --- | --- | --- |
| Nhiều comment chia phần trong một method | Ứng viên Long Method | Method chắc chắn cần chia |
| Comment trùng lặp ở nhiều lớp | Tri thức/quy tắc bị sao chép | Hai nơi có đúng cùng ngữ nghĩa |
| Comment chứa `hack`, `don't touch` | Workaround cần kiểm chứng | Workaround nên xóa ngay |
| Comment nhắc symbol đã được đổi tên | Nguy cơ lỗi thời | Mọi comment liên quan đều không còn giá trị |
| Commit liên tục sửa code nhưng không sửa comment | Có thể có comment bị bỏ quên | Bình luận đã sai, vì lý do có thể không đổi |
| Lỗi production do hiểu sai comment | Chi phí bảo trì có thật | Chỉ xóa comment sẽ sửa được nguyên nhân |
| Test ngưỡng/quy tắc đặc biệt | Khả năng bảo vệ điều kiện khó | Mọi lý do nghiệp vụ đã được giải thích đầy đủ |

**Không dùng số comment bị xóa làm KPI.** Xóa 20 lời kể lại cú pháp và giữ 2 giải thích đúng về hợp đồng có thể tốt hơn xóa sạch 22. Ngược lại, một hàm có nhiều comment chính xác về thuật toán không tự động là thiết kế kém.

## 12. Các tình huống cần đặc biệt thận trọng

| Tình huống | Cách đánh giá |
| --- | --- |
| Comment giải thích thuật toán khó, có invariant được kiểm chứng | Giữ/làm rõ, thêm test cho ranh giới |
| Comment nhắc API đối tác cũ có giới hạn riêng | Xác minh hợp đồng ngoài, chuyển cùng adapter khi refactor |
| Comment “TODO: thêm idempotency trước khi bật retry” | Không xóa nếu rủi ro còn đó; chuyển đúng nơi và theo dõi |
| Comment `// add one` trên `count += 1` | Xóa nếu không còn ý nghĩa đặc biệt |
| Comment và code mâu thuẫn | Tìm sự thật qua hợp đồng, test và người sở hữu; không mặc định bên nào đúng |
| Comment license/tool directive | Tuân thủ quy trình của công cụ và pháp lý, không xóa tự động |
| Comment sau Extract Class nằm ở lớp cũ | Di chuyển tới nơi sở hữu quy tắc hoặc tài liệu API thích hợp |

## 13. Bài tập vận dụng

### Bài tập 1 — Bình luận kể lại cú pháp

```ts
// Kiểm tra số lượng.
if (quantity <= 0) throw new Error("Invalid quantity");
// Tính thành tiền.
const totalCents = quantity * unitPriceCents;
// Trả kết quả.
return totalCents;
```

Sau khi trích `calculateLineTotalCents()`, bạn giữ bình luận nào? Nếu nghiệp vụ yêu cầu `quantity` là số nguyên an toàn, cần làm gì?

*Gợi ý:* Các bình luận chỉ kể lại cú pháp thường có thể xóa. Bảo đảm quy tắc số nguyên là yêu cầu đã được xác nhận, rồi thêm validation và test trong thay đổi phù hợp; comment không thay thế điều kiện đúng.

### Bài tập 2 — Comment lịch sử không đủ rõ

```ts
// Từ trước vẫn trừ 100, đừng sửa.
if (bookedAtMs < cutoffMs) totalCents -= 100;
```

Hãy viết bình luận mới giải thích **vì sao dùng thời điểm lập đơn**, và đề xuất test phân biệt trước mốc với đúng mốc.

*Gợi ý:* Nếu chính sách thực tế xác nhận “đơn đặt trước mốc vẫn được hưởng điều chỉnh khi báo lại”, nói rõ điều đó. Test `cutoffMs - 1` và `cutoffMs` bảo vệ toán tử `<`. Không tự gán một căn cứ pháp lý hoặc issue giả.

### Bài tập 3 — Comment mâu thuẫn với code

```ts
// Chỉ gửi thông báo sau khi lưu đơn thành công.
await notifier.send(orderId);
await repository.save(orderId);
```

Có thể chỉ sửa comment thành “gửi trước khi lưu” rồi kết thúc review không?

*Gợi ý:* Không. Cần xác minh hợp đồng về thứ tự thực thi, hành vi khi lưu thất bại và transaction. Đổi thứ tự là thay đổi hành vi, không chỉ là dọn comment.

### Bài tập 4 — TODO sau Move Method

`CustomerService` có `// TODO: không ghi email đầy đủ trong log marketing`. Sau Move Method, toàn bộ logging nằm trong `MarketingNotifier`. Bạn sẽ xử lý TODO thế nào?

*Gợi ý:* Xác minh chính sách bảo mật và hành vi logger. Nếu rủi ro còn, chuyển hoặc cập nhật TODO ở nơi sở hữu logging, theo dõi công việc và test không lộ dữ liệu. Không xóa chỉ vì code đã chuyển lớp.

### Bài tập 5 — Large Class chia bởi bình luận

Một lớp có các vùng `// pricing`, `// reporting`, `// notification` và `// persistence`. Người sửa muốn xóa bốn comment để “dọn mã”. Bạn sẽ đánh giá gì trước?

*Gợi ý:* Những vùng có thể báo trách nhiệm bị trộn. Lập bản đồ phương thức–trường–lý do thay đổi; chỉ Extract Class khi bằng chứng đủ rõ. Chuyển lý do và tài liệu cùng quy tắc; comment phân đoạn thừa mới được xóa.

### Mẫu ghi nhận trong review PR

```text
Đơn vị:              quoteShippingFeeCents
Mục tiêu:             Tách phép tính, đặt tên cho quyết định
Comment cũ:          validate / calculate / remote / old order / return
Comment có thể xóa:  Các lời kể lại cú pháp đã có tên hàm
Comment giữ và sửa:  Hợp đồng điều chỉnh giá cho đơn đặt trước mốc
Comment chuyển:      Lý do lịch sử vào historicalAdjustmentCents
Bằng chứng:          Tài liệu nghiệp vụ thật, caller, test, lịch sử PR
Hành vi phải giữ:     Giá, làm tròn, lỗi, mốc UTC và phụ phí
Test:                 Khối lượng biên, Standard/Express, cutoff-1/cutoff
Rủi ro:               Comment lỗi thời, mất lý do, đổi quy tắc không chủ ý
Quyết định:           Mã rõ hơn, không mất tri thức và không đổi hành vi
```

## Ghi nhớ

**Đánh giá bình luận sau tái cấu trúc, không xóa theo quy tắc máy móc.** Nếu comment chỉ kể lại thao tác, hãy cân nhắc đặt tên, tách hàm hoặc cải thiện cấu trúc rồi bỏ lời giải thích thừa. Nếu comment lưu giữ **lý do nghiệp vụ, bất biến, ngoại lệ, giới hạn kỹ thuật, hợp đồng hoặc cảnh báo tác dụng phụ**, hãy kiểm chứng, cập nhật và đặt nó gần nơi sở hữu quyết định. Dựa vào **ngữ cảnh, test, lịch sử thay đổi và chỉ số** để phân biệt tri thức quý với thông tin lỗi thời. Đích đến là **mã tự giải thích công việc của nó, comment bổ sung điều không hiển nhiên và không có tri thức quan trọng nào bị đánh mất**.
