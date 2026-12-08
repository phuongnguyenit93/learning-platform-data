# Viết kiểm thử đặc trưng hóa để ghi nhận hành vi hiện tại của mã cũ

**Characterization test** (kiểm thử đặc trưng hóa) là kiểm thử được viết để **ghi nhận hành vi mà hệ thống đang thực sự thể hiện** trước khi thay đổi cấu trúc hoặc thay thế một phần mã cũ. Nó giúp người refactor hiểu đầu vào, đầu ra, lỗi, side effect và các trường hợp biên mà tài liệu có thể không mô tả đầy đủ.

Với mã cũ, đặc biệt khi có ít test hoặc tài liệu đã lỗi thời, ta thường chưa biết chính xác mọi hành vi. Characterization tests tạo một **đường cơ sở có thể chạy lại**: cùng một đầu vào và điều kiện kiểm soát thì hệ thống phải cho cùng kết quả đã quan sát. Khi refactor, ta chạy lại bộ test để phát hiện thay đổi ngoài dự kiến.

Điều quan trọng là **ghi nhận không đồng nghĩa phê duyệt**. Một test có thể ghi lại hành vi lỗi, bất tiện hoặc không còn phù hợp. Ta cần phân loại kết quả nào phải giữ vì là hợp đồng đang được sử dụng, kết quả nào là bug cần sửa có chủ đích, và kết quả nào chỉ là chi tiết nội bộ không cần khóa lại. Nếu biến mọi hành vi hiện tại thành đặc tả vĩnh viễn, test sẽ ngăn cả những cải tiến đúng.

Trong chương **Kiểm thử và chẩn đoán** thuộc học phần Code Smell, bài này tập trung vào việc dùng test để hiểu và kiểm chứng refactoring. Chủ đề liên hệ với Long Method, Large Class, Duplicate Code, Feature Envy và các thay đổi phân tán: trước khi di chuyển method, tách class hoặc hợp nhất logic, cần biết **hành vi bên ngoài nào đang được consumer dựa vào**.

Sau bài học, bạn có thể:

- Phân biệt characterization test với specification test và regression test.
- Xác định ranh giới quan sát: giá trị trả về, lỗi, side effect, thứ tự gọi và dữ liệu được ghi.
- Tạo test từ ví dụ thực tế, boundary cases và kết quả đang chạy của mã cũ.
- Kiểm soát clock, random, locale, thứ tự dữ liệu và phụ thuộc ngoài để giảm flaky tests.
- Dùng fake, spy, golden master và differential testing đúng phạm vi.
- Chuyển test theo trách nhiệm sau refactor mà không vô tình khóa implementation details.
- Ghi rõ hành vi nào cần giữ, hành vi nào là bug đã biết và hành vi nào cần quyết định riêng.

## 1. Vì sao phải ghi nhận hành vi trước khi refactor?

Một class cũ có thể có hàng trăm dòng, nhiều nhánh và ít tài liệu. Người bảo trì muốn Extract Method, tách policy hoặc thay repository. Nếu chỉ đọc code rồi viết lại theo cách mình nghĩ là đúng, có thể vô tình đổi:

- Quy tắc tính toán và cách làm tròn.
- Thứ tự validation và loại lỗi trả về.
- Giá trị mặc định khi thiếu dữ liệu.
- Thứ tự gọi dịch vụ bên ngoài.
- Số lần ghi dữ liệu, gửi email hoặc phát event.
- Quy tắc sắp xếp, encoding, timezone hoặc format.
- Cách xử lý dữ liệu cũ, null, chuỗi rỗng và trạng thái không phổ biến.

Những điều này có thể không xuất hiện trong happy path. Một thay đổi trông như “chỉ tách method” vẫn có thể làm consumer thấy kết quả khác.

### Một ví dụ ngắn

Giả sử hàm cũ nhận mã giảm giá. Tài liệu nói mã không hợp lệ sẽ bị từ chối, nhưng implementation thực tế chỉ thêm cảnh báo và tiếp tục tính giá không giảm. Nếu refactor chuyển sang ném exception, hành vi thay đổi.

Ta cần trả lời ba câu hỏi trước:

1. **Đã quan sát điều gì?** Với mã lạ, hàm trả quote không giảm và có warning.
2. **Ai đang dựa vào hành vi đó?** Có thể frontend hiển thị cảnh báo; một batch import vẫn cần xử lý đơn.
3. **Có nên giữ không?** Đây là quyết định sản phẩm/API riêng. Test đầu tiên ghi nhận hiện trạng; test sau có thể mô tả thay đổi được phê duyệt.

Characterization test giúp ta nhìn thấy thay đổi. Nó không thay người sở hữu nghiệp vụ quyết định thay đổi ấy là tốt hay xấu.

## 2. Phân biệt ba loại test thường bị nhầm

| Loại test | Câu hỏi chính | Kỳ vọng đến từ đâu? | Thời điểm thường dùng |
| --- | --- | --- | --- |
| **Characterization test** | Mã cũ hiện đang làm gì với input này? | Kết quả quan sát được từ implementation hiện tại | Trước và trong refactor |
| **Specification/acceptance test** | Hệ thống nên làm gì theo yêu cầu? | Đặc tả, luật nghiệp vụ, quyết định được phê duyệt | Khi định nghĩa hoặc thay đổi behavior |
| **Regression test** | Một lỗi đã sửa có tái xuất hiện không? | Bug report và kết quả đúng sau khi sửa | Sau khi phát hiện/fix bug |

Ba loại có thể dùng chung framework và hình thức assertion. Sự khác nhau nằm ở **nguồn gốc của kỳ vọng**.

Ví dụ mã cũ tính thuế theo cách làm tròn xuống:

- Characterization test: ghi nhận kết quả hiện tại là 100.
- Specification test: đặc tả mới yêu cầu làm tròn half-up, kết quả là 101.
- Regression test: sau khi sửa, xác nhận trường hợp từng lỗi không quay lại.

Không nên đổi characterization test thành expected value mới mà không ghi rõ lý do. Nếu vừa refactor vừa thay chính sách, hãy tách hai mục tiêu hoặc ít nhất tách commit/test case để biết thay đổi nào làm kết quả đổi.

## 3. Bắt đầu từ hành vi quan sát được, không từ cấu trúc private

Trước khi viết test, xác định **ranh giới mà consumer có thể quan sát**:

- Public function/method hoặc API endpoint.
- Dữ liệu trả về hoặc trạng thái được lưu.
- Error type/code/message mà caller thực sự dùng.
- Các lệnh gửi ra email, queue, payment provider hoặc repository.
- Sự kiện phát ra và payload của sự kiện.
- Thứ tự side effect nếu thứ tự đó có ý nghĩa.

Không cần khóa mọi chi tiết:

- Method private tên gì.
- Một vòng lặp dùng `for` hay `map`.
- Một class có bao nhiêu helper.
- Thứ tự gọi hai hàm thuần nếu kết quả không quan sát được và không có contract về thứ tự.
- Một biến local có tên gì.

Nếu test kiểm tra `private calculateTax()` trực tiếp, test có thể cản trở Move Method hoặc Extract Class dù public behavior không đổi. Thường nên test qua public API của module hoặc một boundary ổn định. Có ngoại lệ khi một thuật toán phức tạp được công bố như API riêng, nhưng khi đó nó không còn là chi tiết private.

### Ma trận quan sát

| Bề mặt | Điều cần ghi nhận | Ví dụ |
| --- | --- | --- |
| Return value | Giá trị, shape, nullability, thứ tự | Quote có subtotal, tax, total |
| Error | Loại, code, điều kiện ném | `INVALID_QUANTITY` |
| State | Dữ liệu trước/sau | Reservation được giải phóng khi tạo đơn lỗi |
| Interaction | Được gọi bao nhiêu lần, với gì | Email gửi đúng recipient |
| Ordering | Thứ tự có ý nghĩa | Reserve trước khi create order |
| Serialization | Format, encoding, timezone | CSV dùng LF hay CRLF |
| Timing | Deadline hoặc thời điểm được định nghĩa | Hết hạn tại đúng mốc hay sau mốc |

Chỉ assert những điều consumer cần hoặc hành vi có ảnh hưởng thực. Assertion càng sâu vào implementation, chi phí refactor test càng cao.

## 4. Ví dụ xuyên suốt: ghi nhận hành vi của bộ tính báo giá cũ

Ta dùng một hàm tính báo giá đơn hàng để minh họa. Mã cũ có chính sách giảm giá, phí giao hàng và thuế. Đây là **quy ước giả định của bài**, không phải hướng dẫn kế toán hoặc thuế thực tế.

### 4.1. Hợp đồng quan sát

Đầu vào:

- Một hoặc nhiều dòng hàng; mỗi dòng có SKU, số lượng và đơn giá nguyên.
- Mã khuyến mãi tùy chọn.

Quy tắc hiện tại được ghi nhận:

1. Mỗi dòng cần SKU không rỗng, số lượng là số nguyên dương, đơn giá là số nguyên không âm.
2. Tổng tiền hàng là tổng `quantity * unitPriceMinor`.
3. Mã `SAVE10` được áp dụng khi subtotal từ 2.000 đơn vị tiền nhỏ nhất trở lên; giảm 10%, làm tròn xuống và tối đa 500.
4. Mã khác `SAVE10` hoặc null không giảm giá; mã lạ thêm warning `UNKNOWN_COUPON` thay vì ném lỗi.
5. Phí giao hàng là 0 nếu subtotal sau giảm giá từ 5.000 trở lên; ngược lại là 300.
6. Thuế 8% tính trên subtotal sau giảm giá cộng phí giao hàng; làm tròn half-up đến đơn vị nguyên.
7. Tổng phải trả bằng taxable amount cộng thuế.
8. Các số tiền dùng **minor units** để tránh số thực dấu phẩy động; ví dụ không gắn với một currency cụ thể.

### 4.2. Kiểu dữ liệu

```ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type QuoteInput = Readonly<{
  lines: ReadonlyArray<CartLine>;
  couponCode: string | null;
}>;

type LegacyQuote = Readonly<{
  subtotalMinor: number;
  discountMinor: number;
  shippingMinor: number;
  taxableMinor: number;
  taxMinor: number;
  totalMinor: number;
  warnings: ReadonlyArray<string>;
}>;
```

### 4.3. Implementation cũ cần đặc trưng hóa

```ts
function legacyQuote(input: QuoteInput): LegacyQuote {
  if (input.lines.length === 0) {
    throw new Error("EMPTY_CART");
  }

  let subtotalMinor = 0;
  for (const line of input.lines) {
    if (!line.sku.trim()) throw new Error("EMPTY_SKU");
    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }
    if (
      !Number.isSafeInteger(line.unitPriceMinor) ||
      line.unitPriceMinor < 0
    ) {
      throw new Error("INVALID_UNIT_PRICE");
    }
    const lineTotal = line.quantity * line.unitPriceMinor;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("LINE_TOTAL_OVERFLOW");
    }
    subtotalMinor += lineTotal;
    if (!Number.isSafeInteger(subtotalMinor)) {
      throw new Error("SUBTOTAL_OVERFLOW");
    }
  }

  const normalizedCoupon = input.couponCode?.trim().toUpperCase() ?? null;
  const warnings: string[] = [];
  let discountMinor = 0;

  if (normalizedCoupon === "SAVE10" && subtotalMinor >= 2_000) {
    discountMinor = Math.min(
      Math.floor(subtotalMinor * 10 / 100),
      500
    );
  } else if (normalizedCoupon !== null && normalizedCoupon !== "SAVE10") {
    warnings.push("UNKNOWN_COUPON");
  }

  const afterDiscount = subtotalMinor - discountMinor;
  const shippingMinor = afterDiscount >= 5_000 ? 0 : 300;
  const taxableMinor = afterDiscount + shippingMinor;
  const taxProduct = taxableMinor * 8;
  if (!Number.isSafeInteger(taxProduct + 50)) {
    throw new Error("TAX_OVERFLOW");
  }
  const taxMinor = Math.floor((taxProduct + 50) / 100);
  const totalMinor = taxableMinor + taxMinor;

  if (!Number.isSafeInteger(totalMinor)) {
    throw new Error("TOTAL_OVERFLOW");
  }

  return {
    subtotalMinor,
    discountMinor,
    shippingMinor,
    taxableMinor,
    taxMinor,
    totalMinor,
    warnings,
  };
}
```

Mục tiêu của test ban đầu là **ghi nhận chính xác hàm này đang trả gì**, không khẳng định mọi quy tắc trên là chính sách tốt nhất. Nếu phát hiện lỗi làm tròn hoặc warning khó hiểu, hãy ghi chú và xin quyết định thay đổi riêng.

## 5. Viết characterization tests từ ví dụ thực tế

Ta bắt đầu với một ca đơn giản đã quan sát được, rồi mở rộng sang các boundary cases. Expected values cần được tính độc lập từ hợp đồng đã xác nhận; không nên gọi lại implementation để tạo expected vì như vậy test có thể lặp đúng bug của code cũ.

### 5.1. Một ca đại diện có đủ các thành phần

```ts
import { describe, expect, it } from "vitest";

describe("legacyQuote characterization", () => {
  it("ghi nhận quote với coupon, shipping và tax", () => {
    const actual = legacyQuote({
      lines: [
        { sku: "A-1", quantity: 1, unitPriceMinor: 3_000 },
        { sku: "B-2", quantity: 1, unitPriceMinor: 3_000 },
      ],
      couponCode: "SAVE10",
    });

    expect(actual).toEqual({
      subtotalMinor: 6_000,
      discountMinor: 500,
      shippingMinor: 0,
      taxableMinor: 5_500,
      taxMinor: 440,
      totalMinor: 5_940,
      warnings: [],
    });
  });
});
```

Ca này xác nhận cap giảm giá 500, sau giảm còn 5.500 nên miễn phí giao hàng, thuế 8% là 440 và tổng là 5.940. Một assertion `totalMinor === 5940` đơn lẻ ít hữu ích hơn khi cần biết thành phần nào thay đổi; object assertion giúp chẩn đoán sai lệch nhanh hơn.

### 5.2. Ghi nhận mã lạ không ném lỗi

```ts
it("mã lạ tạo warning và vẫn trả quote", () => {
  const actual = legacyQuote({
    lines: [{ sku: "A-1", quantity: 1, unitPriceMinor: 1_000 }],
    couponCode: "SPRING",
  });

  expect(actual).toEqual({
    subtotalMinor: 1_000,
    discountMinor: 0,
    shippingMinor: 300,
    taxableMinor: 1_300,
    taxMinor: 104,
    totalMinor: 1_404,
    warnings: ["UNKNOWN_COUPON"],
  });
});
```

Nếu tài liệu sản phẩm nói mã lạ phải bị từ chối, test này cho thấy implementation đang khác đặc tả. Đừng âm thầm sửa expected thành exception rồi gọi đó là characterization; hãy tạo một specification test cho behavior mới sau khi quyết định được phê duyệt.

### 5.3. Boundary cases quanh ngưỡng giảm giá

```ts
describe("legacyQuote: coupon threshold", () => {
  it("ngay dưới ngưỡng 2.000 thì chưa giảm", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 1_999 }],
      couponCode: "SAVE10",
    })).toMatchObject({
      subtotalMinor: 1_999,
      discountMinor: 0,
      shippingMinor: 300,
      taxableMinor: 2_299,
      taxMinor: 184,
      totalMinor: 2_483,
    });
  });

  it("đúng ngưỡng 2.000 thì giảm", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 2_000 }],
      couponCode: "SAVE10",
    })).toMatchObject({
      subtotalMinor: 2_000,
      discountMinor: 200,
      shippingMinor: 300,
      taxableMinor: 2_100,
      taxMinor: 168,
      totalMinor: 2_268,
    });
  });

  it("chuẩn hóa khoảng trắng và chữ hoa của coupon", () => {
    const result = legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 2_000 }],
      couponCode: " save10 ",
    });
    expect(result.discountMinor).toBe(200);
    expect(result.warnings).toEqual([]);
  });
});
```

### 5.4. Boundary cases quanh ngưỡng miễn phí giao hàng

```ts
describe("legacyQuote: shipping threshold", () => {
  it("subtotal sau giảm ngay dưới 5.000 vẫn tính phí giao", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 4_999 }],
      couponCode: null,
    })).toMatchObject({
      subtotalMinor: 4_999,
      shippingMinor: 300,
      taxableMinor: 5_299,
      taxMinor: 424,
      totalMinor: 5_723,
    });
  });

  it("đúng 5.000 thì miễn phí giao hàng", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 5_000 }],
      couponCode: null,
    })).toMatchObject({
      subtotalMinor: 5_000,
      shippingMinor: 0,
      taxableMinor: 5_000,
      taxMinor: 400,
      totalMinor: 5_400,
    });
  });

  it("ngưỡng giao hàng xét sau giảm giá", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 5_000 }],
      couponCode: "SAVE10",
    })).toMatchObject({
      subtotalMinor: 5_000,
      discountMinor: 500,
      shippingMinor: 300,
      taxableMinor: 4_800,
      taxMinor: 384,
      totalMinor: 5_184,
    });
  });
});
```

Ca cuối đặc biệt hữu ích: nếu refactor vô tình xét miễn phí giao hàng **trước** khi trừ giảm giá, kết quả sẽ đổi. Test đã ghi nhận thứ tự tính hiện tại, ngay cả khi sản phẩm sau này muốn đổi thứ tự đó.

### 5.5. Validation và thứ tự lỗi

```ts
describe("legacyQuote: validation behavior", () => {
  it("từ chối giỏ hàng rỗng", () => {
    expect(() => legacyQuote({
      lines: [],
      couponCode: null,
    })).toThrow("EMPTY_CART");
  });

  it("từ chối SKU rỗng", () => {
    expect(() => legacyQuote({
      lines: [{ sku: " ", quantity: 1, unitPriceMinor: 100 }],
      couponCode: null,
    })).toThrow("EMPTY_SKU");
  });

  it.each([0, -1, 1.5, NaN, Infinity])(
    "từ chối quantity không hợp lệ: %s",
    (quantity) => {
      expect(() => legacyQuote({
        lines: [{ sku: "A", quantity, unitPriceMinor: 100 }],
        couponCode: null,
      })).toThrow("INVALID_QUANTITY");
    }
  );

  it.each([-1, 1.5, NaN, Infinity])(
    "từ chối unit price không hợp lệ: %s",
    (unitPriceMinor) => {
      expect(() => legacyQuote({
        lines: [{ sku: "A", quantity: 1, unitPriceMinor }],
        couponCode: null,
      })).toThrow("INVALID_UNIT_PRICE");
    }
  );

  it("kiểm tra SKU trước quantity trong cùng một dòng", () => {
    expect(() => legacyQuote({
      lines: [{ sku: " ", quantity: 0, unitPriceMinor: 100 }],
      couponCode: null,
    })).toThrow("EMPTY_SKU");
  });
});
```

Test cuối khóa **thứ tự validation** vì caller có thể dựa vào error code đầu tiên để hiển thị lỗi. Chỉ nên giữ thứ tự nếu nó quan sát được và có ý nghĩa; nếu API không cam kết error precedence, có thể kiểm tra từng lỗi độc lập thay vì khóa chi tiết thứ tự.

### 5.6. Nhiều dòng và tính cộng dồn

```ts
it("cộng các line trước khi tính coupon", () => {
  const result = legacyQuote({
    lines: [
      { sku: "A", quantity: 1, unitPriceMinor: 1_000 },
      { sku: "B", quantity: 1, unitPriceMinor: 1_000 },
    ],
    couponCode: "SAVE10",
  });

  expect(result.subtotalMinor).toBe(2_000);
  expect(result.discountMinor).toBe(200);
});
```

Nếu từng dòng được xét coupon riêng, kết quả có thể khác. Test này xác nhận chính sách hiện tại áp dụng ngưỡng trên **subtotal của toàn giỏ**.

## 6. Thu thập hành vi khi tài liệu không đầy đủ

Không phải lúc nào cũng biết expected value trước. Có thể cần chạy mã cũ với input đại diện để **quan sát output thật**, rồi biến kết quả thành test có chủ đích.

### 6.1. Quy trình quan sát

1. Chọn một boundary có thể gọi ổn định, như public method, CLI command hoặc API trong môi trường test.
2. Tạo input nhỏ, dễ giải thích; bắt đầu với một happy path và thay đổi từng yếu tố.
3. Chạy implementation cũ với dependency được kiểm soát.
4. Ghi lại output, error, state và side effect quan sát được.
5. Đối chiếu với tài liệu, issue và người sở hữu nghiệp vụ.
6. Phân loại kết quả: **hợp đồng cần giữ**, **bug đã biết**, **hành vi chưa rõ cần hỏi**, hoặc **chi tiết nội bộ không cần khóa**.
7. Viết test với expected value cụ thể, giải thích lý do giữ hành vi và nguồn bằng chứng.

### 6.2. Không tự sinh expected bằng chính implementation

Đoạn sau không phải một characterization assertion có giá trị:

```ts
const expected = legacyQuote(input);
expect(legacyQuote(input)).toEqual(expected);
```

Hai vế gọi cùng code nên một bug sẽ xuất hiện ở cả hai. Cần ghi expected sau khi quan sát và kiểm chứng, ví dụ:

```ts
expect(legacyQuote(input)).toMatchObject({
  discountMinor: 500,
  shippingMinor: 0,
  totalMinor: 5_940,
});
```

Nếu output phức tạp, có thể lưu fixture/golden file đã được review. Đừng chụp snapshot tự động rồi coi mọi thứ trong snapshot là hợp đồng.

### 6.3. Dùng dữ liệu thực tế một cách có kiểm soát

Production data có thể giúp phát hiện case hiếm, nhưng không nên sao chép nguyên dữ liệu khách hàng vào repository test. Hãy:

- Ẩn danh hoặc tổng hợp dữ liệu theo chính sách bảo vệ dữ liệu.
- Giữ những thuộc tính ảnh hưởng kết quả như ranh giới số, trạng thái và nullability.
- Loại bỏ token, email, địa chỉ, số thẻ và dữ liệu định danh không cần thiết.
- Ghi nguồn và ngày tạo fixture nếu dữ liệu có thể thay đổi theo thời gian.
- Không dùng một bản ghi thật duy nhất để đại diện cho toàn bộ hành vi.

## 7. Ghi nhận side effects bằng fake và spy

Với code có I/O, return value chưa đủ. Một hàm có thể trả đúng kết quả nhưng gửi email hai lần, ghi dữ liệu trước validation hoặc không giải phóng reservation khi lỗi.

### 7.1. Phân biệt fake, stub và spy

| Test double | Vai trò | Ví dụ |
| --- | --- | --- |
| **Stub** | Trả kết quả định trước | Repository luôn trả Order có ID `order-1` |
| **Fake** | Implementation đơn giản có thể chạy trong test | In-memory repository |
| **Spy** | Ghi nhận lời gọi và đối số | Ghi lại số lần gửi email |
| **Mock** | Đặt expectation về interaction | Yêu cầu `release()` phải được gọi khi create thất bại |

Tên gọi giữa framework có thể khác nhau. Điều quan trọng là test double giúp **quan sát hợp đồng** mà không kéo dependency thật vào test.

### 7.2. Ghi nhận thứ tự tương tác

Ví dụ một use case cũ cần giữ hàng, tạo đơn và chỉ gửi email sau khi tạo thành công:

```ts
type LegacyCollaborators = Readonly<{
  reserve(sku: string, quantity: number): Promise<string>;
  createOrder(reservationId: string): Promise<string>;
  release(reservationId: string): Promise<void>;
  sendConfirmation(orderId: string): Promise<void>;
}>;

async function legacyPlaceOrder(
  sku: string,
  quantity: number,
  collaborators: LegacyCollaborators
): Promise<string> {
  const reservationId = await collaborators.reserve(sku, quantity);
  let orderId: string;
  try {
    orderId = await collaborators.createOrder(reservationId);
  } catch (error) {
    await collaborators.release(reservationId);
    throw error;
  }
  await collaborators.sendConfirmation(orderId);
  return orderId;
}
```

Characterization test có thể ghi lại thứ tự lời gọi:

```ts
it("ghi nhận thứ tự reserve, create và notify", async () => {
  const calls: string[] = [];
  const collaborators: LegacyCollaborators = {
    async reserve(sku, quantity) {
      calls.push("reserve:" + sku + ":" + quantity);
      return "reservation-1";
    },
    async createOrder(reservationId) {
      calls.push("create:" + reservationId);
      return "order-1";
    },
    async release(id) {
      calls.push("release:" + id);
    },
    async sendConfirmation(orderId) {
      calls.push("notify:" + orderId);
    },
  };

  await expect(legacyPlaceOrder("SKU-1", 2, collaborators))
    .resolves.toBe("order-1");
  expect(calls).toEqual([
    "reserve:SKU-1:2",
    "create:reservation-1",
    "notify:order-1",
  ]);
});
```

Và ghi nhận đường lỗi:

```ts
it("giải phóng reservation nếu tạo đơn thất bại", async () => {
  const calls: string[] = [];
  const failure = new Error("ORDER_CREATE_FAILED");
  const collaborators: LegacyCollaborators = {
    async reserve() {
      calls.push("reserve");
      return "reservation-1";
    },
    async createOrder() {
      calls.push("create");
      throw failure;
    },
    async release(id) {
      calls.push("release:" + id);
    },
    async sendConfirmation() {
      calls.push("notify");
    },
  };

  await expect(legacyPlaceOrder("SKU-1", 1, collaborators))
    .rejects.toBe(failure);
  expect(calls).toEqual([
    "reserve",
    "create",
    "release:reservation-1",
  ]);
});
```

```ts
it("không giải phóng reservation nếu chỉ gửi email thất bại sau khi đã tạo đơn", async () => {
  const calls: string[] = [];
  const failure = new Error("EMAIL_UNAVAILABLE");
  const collaborators: LegacyCollaborators = {
    async reserve() {
      calls.push("reserve");
      return "reservation-1";
    },
    async createOrder() {
      calls.push("create");
      return "order-1";
    },
    async release(id) {
      calls.push("release:" + id);
    },
    async sendConfirmation() {
      calls.push("notify");
      throw failure;
    },
  };

  await expect(legacyPlaceOrder("SKU-1", 1, collaborators))
    .rejects.toBe(failure);
  expect(calls).toEqual(["reserve", "create", "notify"]);
});
```

Các test này khóa **interaction có ý nghĩa**. Không cần assert mọi lời gọi private helper; nếu một refactor đổi cách tổ chức nội bộ mà thứ tự side effect bên ngoài vẫn đúng, test nên tiếp tục xanh.

Ví dụ cố ý tách lỗi tạo đơn khỏi lỗi gửi email: sau khi đơn đã được tạo, lỗi thông báo không có nghĩa reservation cần bị giải phóng. Trong hệ thống thật, lỗi gửi email thường được retry qua queue/outbox hoặc hiển thị trạng thái thông báo; contract cần được xác nhận riêng. Ví dụ chưa quy định cách retry hay xử lý khi chính thao tác giải phóng reservation thất bại.

## 8. Kiểm soát clock, random, locale và thứ tự dữ liệu

Một test có thể thất bại dù code không đổi nếu kết quả phụ thuộc vào môi trường. Characterization tests cần phân biệt **behavior của hệ thống** với **nhiễu từ môi trường chạy**.

### 8.1. Clock và timezone

Nếu mã cũ gọi `Date.now()` để tính hạn hoặc tạo ngày hóa đơn, test không nên phụ thuộc vào thời điểm thật:

```ts
import { afterEach, vi } from "vitest";

function legacyExpiryDate(durationMs: number): Date {
  return new Date(Date.now() + durationMs);
}

afterEach(() => {
  vi.useRealTimers();
});

it("ghi nhận hạn xử lý theo thời điểm cố định", () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-01-15T10:00:00.000Z"));

  const result = legacyExpiryDate(60 * 60_000);

  expect(result.toISOString()).toBe("2026-01-15T11:00:00.000Z");
});
```

Với code có timezone địa phương, cần ghi rõ timezone, locale và DST boundary. Không so sánh chuỗi ngày không có timezone như thể chúng luôn có nghĩa UTC.

### 8.2. Randomness và ID

Nếu code cũ sinh mã ngẫu nhiên, có thể inject generator nếu đã có seam phù hợp, hoặc seed random trong test harness. Đừng assert một UUID ngẫu nhiên cố định nếu implementation không cho phép kiểm soát nó.

```ts
type IdGenerator = { next(): string };

const fixedIds: IdGenerator = {
  next: () => "order-test-001",
};
```

Khi chưa thể inject, chỉ normalize phần thực sự không ổn định trong output, đồng thời vẫn assert định dạng, uniqueness và quan hệ giữa các ID. Không xóa cả field khỏi snapshot nếu consumer dựa vào field ấy.

### 8.3. Locale, timezone và định dạng

Các hàm `toLocaleString`, sort theo collation hoặc format ngày có thể cho kết quả khác theo OS/runtime. Cách kiểm soát:

- Chọn locale rõ ràng thay vì dựa vào default machine.
- Chọn timezone rõ ràng nếu contract yêu cầu một timezone.
- Dùng fixture có ngày ở sát ranh giới ngày/tháng/năm và DST nếu liên quan.
- Không khóa format phụ thuộc OS nếu đó không phải public contract.
- Nếu định dạng là hợp đồng xuất file, kiểm tra encoding, delimiter, line endings và thứ tự cột.

### 8.4. Thứ tự collection

Một query không có `ORDER BY` có thể trả dữ liệu theo thứ tự không ổn định. Nếu thứ tự có ý nghĩa với consumer, code cần định nghĩa order và test nó. Nếu không, test có thể so sánh như tập hợp sau khi chuẩn hóa; không nên vô tình biến thứ tự tình cờ của database thành contract.

**Không normalize quá tay:** nếu thứ tự dòng invoice hoặc ưu tiên xử lý là hành vi có ý nghĩa, sort output trong test sẽ che một regression.

## 9. Golden master và snapshot tests

Với output dài như CSV, JSON, HTML hoặc report text, ghi từng field bằng assertion có thể tốn công. **Golden master** là fixture đã review dùng làm mẫu so sánh output của hệ thống cũ.

### 9.1. Khi golden master hữu ích

- Output có cấu trúc hoặc format dài.
- Không dễ viết một expected object ngắn nhưng output cần được bảo toàn.
- Refactor thay đổi cách dựng output nhưng hợp đồng serialization phải giữ.
- Có fixture đại diện cho các case quan trọng, được lưu và review trong version control.

Ví dụ:

```ts
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

it("giữ nguyên CSV export đã được phê duyệt", () => {
  const input = loadRepresentativeExportFixture();
  const actual = legacyCsvExport(input);
  const expected = readFileSync(
    resolve("test/golden/orders-basic.csv"),
    "utf8"
  );

  expect(actual).toBe(expected);
});
```

Đoạn này là ví dụ cách so sánh; `loadRepresentativeExportFixture` phải tạo dữ liệu kiểm thử an toàn và ổn định. Golden file cần được đọc như **một hợp đồng đã review**, không phải file được tự động ghi đè mỗi khi test fail.

### 9.2. Rủi ro của snapshot quá lớn

- Một thay đổi nhỏ làm snapshot hàng nghìn dòng khó review.
- Snapshot chứa timestamp, random ID hoặc dữ liệu nhạy cảm.
- Developer chấp nhận update snapshot mà không hiểu nguyên nhân.
- Snapshot che việc một trường quan trọng đổi vì người review không đọc diff.
- Một golden file duy nhất không bao phủ các boundary cases.

Hãy chia fixture theo kịch bản, giữ output đủ nhỏ để review, và thêm assertion có ý nghĩa cho các field quan trọng. Snapshot phù hợp với **serialization contract**, không thay thế unit tests cho logic.

### 9.3. Chỉ normalize những trường được xác định là không ổn định

Nếu export có `generatedAt`, có thể freeze clock thay vì xóa timestamp khỏi output. Nếu có ID ngẫu nhiên, có thể inject ID generator. Chỉ khi không thể kiểm soát nguồn sinh, mới normalize đúng field ấy. Ghi rõ vì sao field không thuộc contract; không dùng regex rộng để xóa mọi chuỗi trông giống ngày hoặc ID.

## 10. So sánh implementation cũ và mới

Sau khi có characterization suite, ta có thể refactor từng bước và chạy cùng input qua hai implementation.

### 10.1. Differential testing cho hàm thuần

```ts
type QuoteCalculator = (input: QuoteInput) => LegacyQuote;

function compareQuoteImplementations(
  inputs: ReadonlyArray<QuoteInput>,
  legacy: QuoteCalculator,
  refactored: QuoteCalculator
): void {
  for (const input of inputs) {
    expect(refactored(input)).toEqual(legacy(input));
  }
}
```

Ý tưởng là chạy một tập fixture đã chọn qua cả hai phiên bản để tìm sai lệch. Tuy nhiên, **không dùng kết quả cũ làm oracle duy nhất**: nếu cả hai implementation cùng sai, differential test vẫn xanh. Giữ các expected values đã được xác nhận độc lập cho những hành vi quan trọng.

### 10.2. Dùng property-based tests để mở rộng miền input

Với hàm thuần, property-based testing có thể sinh nhiều input hợp lệ/không hợp lệ. Ví dụ, với mọi quote hợp lệ:

- Tất cả thành phần tiền là số nguyên không âm.
- `totalMinor === taxableMinor + taxMinor`.
- `taxableMinor === subtotalMinor + shippingMinor - discountMinor`.
- `discountMinor <= subtotalMinor`.

Đây là **invariants theo hợp đồng**. Chỉ dùng property phù hợp với semantics; đừng tự đặt giả định rằng tổng luôn tăng theo quantity nếu có cap, threshold hoặc promotion.

```ts
import fc from "fast-check";

it("các thành phần quote luôn nhất quán", () => {
  fc.assert(
    fc.property(
      fc.integer({ min: 1, max: 20 }),
      fc.integer({ min: 0, max: 10_000 }),
      (quantity, unitPriceMinor) => {
        const quote = legacyQuote({
          lines: [{
            sku: "SKU",
            quantity,
            unitPriceMinor,
          }],
          couponCode: null,
        });

        expect(quote.totalMinor).toBe(
          quote.taxableMinor + quote.taxMinor
        );
        expect(quote.taxableMinor).toBe(
          quote.subtotalMinor -
          quote.discountMinor +
          quote.shippingMinor
        );
      }
    )
  );
});
```

Property tests bổ sung coverage input, không thay characterization fixtures đã được con người chọn để ghi nhận các case quan trọng. Khi tìm được counterexample, hãy lưu nó thành test cụ thể để lỗi có thể tái hiện dễ dàng.

### 10.3. Khi hai phiên bản không thể chạy trong cùng process

Với legacy executable, database cũ hoặc service bên ngoài, có thể chạy cùng một bộ input ở hai môi trường cô lập rồi so sánh output đã chuẩn hóa. Cần:

- Cố định version/config của cả hai.
- Dùng dữ liệu fixture an toàn, không gửi lệnh ghi thật vào production.
- Cô lập side effects hoặc chạy trên sandbox.
- So sánh semantic fields, không chỉ byte-for-byte nếu serialization có khác biệt được chấp thuận.
- Lưu mismatch để người sở hữu quyết định đó là bug, thay đổi chủ đích hay nhiễu.

Không chạy shadow requests vào production nếu endpoint có thể tạo đơn, trừ khi có cơ chế an toàn, idempotent và được phê duyệt rõ.

## 11. Khi mã cũ khó kiểm thử: tạo seam nhỏ và an toàn

Legacy code thường gọi thẳng `Date.now()`, đọc biến global, tạo database connection hoặc gửi HTTP trong cùng một method. Khi đó, việc gọi hàm trong test có thể gây side effect thật hoặc không tái hiện được điều kiện.

**Test seam** là một điểm mà test có thể thay thế hoặc điều khiển dependency. Có thể tạo seam dần dần mà không phải viết lại toàn bộ hệ thống trước khi có test.

### 11.1. Bọc phụ thuộc môi trường bằng adapter mỏng

Nếu code gọi system clock trực tiếp, có thể thêm một hàm nhỏ:

```ts
function systemNowMs(): number {
  return Date.now();
}

function expiryAt(nowMs: number, durationMs: number): number {
  return nowMs + durationMs;
}
```

Test có thể gọi `expiryAt` với thời gian cố định, còn integration test xác nhận adapter `systemNowMs` dùng đúng system clock. Không cần mock toàn bộ `Date` nếu chỉ một giá trị thời gian là dependency.

### 11.2. Wrap Method trước khi tách logic

Nếu method cũ vừa đọc global config vừa tính kết quả, có thể giữ public signature rồi chuyển dependency vào một hàm nội bộ có tham số:

```ts
// Trước: method gắn chặt vào global configuration.
function legacyShippingCost(subtotalMinor: number): number {
  return subtotalMinor >= globalConfig.freeShippingThreshold
    ? 0
    : globalConfig.defaultShippingMinor;
}

// Bước đệm: giữ wrapper, thêm seam có thể điều khiển.
function shippingCostWithConfig(
  subtotalMinor: number,
  config: Readonly<{
    freeShippingThreshold: number;
    defaultShippingMinor: number;
  }>
): number {
  return subtotalMinor >= config.freeShippingThreshold
    ? 0
    : config.defaultShippingMinor;
}

function legacyShippingCostAfterSeam(
  subtotalMinor: number
): number {
  return shippingCostWithConfig(subtotalMinor, globalConfig);
}
```

Ta có thể characterization-test wrapper với cấu hình hiện tại, rồi test hàm thuần với config fixture. Khi consumer đã chuyển, có thể thay global config bằng dependency injection theo lộ trình.

### 11.3. Không mock quá sâu

Nếu một test cần mock private helper, repository internals, clock, logger, mapper và mọi method trong class để chạy được, có thể boundary test chưa đúng hoặc class đang có quá nhiều trách nhiệm. Hãy thử:

- Test qua public entrypoint với một fake collaborator ở ranh giới.
- Tách phép tính thuần khỏi I/O.
- Dùng in-memory fake cho persistence đơn giản.
- Dùng sandbox/container thật cho contract cần kiểm tra với database hoặc broker.

Không thay mọi dependency thật bằng mock; nếu mock quá nhiều, test chỉ xác nhận **các mock được gọi như test đã dàn dựng**, không chứng minh integration thực tế.

### 11.4. Thay đổi tối thiểu để tạo seam

Với hệ thống rủi ro cao, bước đầu chỉ nên:

1. Bọc một dependency khó kiểm soát.
2. Chạy test characterization trên boundary hiện có.
3. Xác nhận wrapper không đổi behavior.
4. Mở rộng test sang các case quan trọng.
5. Sau đó mới Move Method/Extract Class.

Nếu một seam đòi thay đổi hàng chục caller, đó có thể là một refactor riêng cần kế hoạch. Đừng gộp nó với việc ghi nhận mọi behavior trong cùng một bước lớn.

## 12. Quyết định giữ, sửa hay bỏ một hành vi được phát hiện

Characterization suite thường làm lộ những điều không có trong tài liệu. Cần một cách phân loại để không biến mọi quan sát thành yêu cầu vĩnh viễn.

| Phân loại | Ý nghĩa | Cách xử lý test |
| --- | --- | --- |
| **Hợp đồng cần giữ** | Consumer hiện tại dựa vào hành vi hoặc API đã cam kết | Giữ characterization test qua refactor |
| **Bug đã biết** | Hành vi hiện tại sai so với yêu cầu được phê duyệt | Ghi nhận riêng; sau fix thêm regression/spec test |
| **Hành vi chưa rõ** | Không biết là chủ ý hay lỗi | Tạo test ghi nhận, đánh dấu cần quyết định; không âm thầm thay |
| **Chi tiết nội bộ** | Không quan sát được hoặc không có contract | Không khóa bằng test chỉ để bảo vệ implementation |
| **Hành vi không an toàn** | Có thể gây mất dữ liệu, lộ dữ liệu hoặc side effect nguy hiểm | Không tái tạo trên production; xác nhận trong sandbox và xử lý theo quyết định có thẩm quyền |

### 12.1. Ví dụ với mã coupon lạ

Test cho thấy `SPRING` tạo warning `UNKNOWN_COUPON` và vẫn trả quote. Có ba khả năng:

- Đây là behavior tương thích mà batch client đang dùng: giữ test trong refactor.
- Đây là bug so với yêu cầu sản phẩm: ghi issue, viết specification test cho hành vi mới, rồi sửa riêng.
- Chưa ai biết: hỏi owner và kiểm tra consumer trước khi chọn.

Không đổi expected chỉ vì implementation mới dễ viết hơn khi ném exception.

### 12.2. Bug có thể được ghi nhận mà không khóa lại

Nếu test phát hiện bug nguy hiểm, không nhất thiết phải tạo một characterization test bắt mọi version tương lai tiếp tục có bug. Có thể:

- Ghi nhận output hiện tại trong một test tạm thời hoặc fixture chẩn đoán.
- Viết test đặc tả hành vi đúng theo quyết định đã được phê duyệt.
- Sửa bug và giữ regression test cho kết quả đúng.
- Ghi rõ test cũ bị thay vì nó mô tả behavior không mong muốn.

Mục tiêu là **biết điều gì đã đổi và vì sao**, không phải bảo tồn lỗi mãi mãi.

### 12.3. Không suy đoán từ một lần chạy

Một output có thể do dữ liệu, cache, clock, feature flag hoặc môi trường cụ thể. Trước khi coi nó là behavior:

- Chạy lại với cùng input trong điều kiện kiểm soát.
- Thay một biến đầu vào để hiểu ranh giới.
- Kiểm tra có state hoặc cache tồn tại từ lần chạy trước không.
- So sánh với các phiên bản/config được hỗ trợ.
- Hỏi người sở hữu nghiệp vụ khi ý nghĩa không rõ.

## 13. Quy trình dùng characterization tests trong một lần refactor

Một chu trình thực dụng:

1. **Chọn boundary:** xác định public API hoặc use case có mùi mã cần sửa.
2. **Khảo sát caller:** tìm ai gọi, họ dùng return value, lỗi hoặc side effect nào.
3. **Liệt kê hành vi:** happy path, boundary, validation, lỗi dependency, state transition và output format.
4. **Chạy mã cũ:** quan sát các case chưa rõ bằng fixture và dependency được kiểm soát.
5. **Phân loại hành vi:** giữ, bug đã biết, chưa rõ hoặc chi tiết nội bộ.
6. **Viết test:** expected độc lập, rõ tên, ít phụ thuộc implementation.
7. **Chạy baseline:** xác nhận test pass trên code cũ và ghi lại môi trường/config liên quan.
8. **Refactor từng bước nhỏ:** Extract Function/Class, Move Method hoặc thay dependency mà không đổi behavior ngoài dự kiến.
9. **Chạy lại test:** khi fail, phân loại regression, thay đổi chủ đích hoặc test đang khóa nhầm implementation.
10. **Thêm test đặc tả mới nếu cần:** thay đổi nghiệp vụ được phê duyệt phải có expected mới riêng.
11. **Kiểm tra integration:** xác nhận DB, queue, provider, transaction và runtime wiring phù hợp.
12. **Dọn test:** xóa duplicate assertion, test tạm và fixture không còn dùng; giữ contract tests có giá trị.

### Nhịp làm việc: test → thay đổi nhỏ → test

```mermaid
flowchart TD
  A["Chọn public boundary"] --> B["Quan sát hành vi hiện tại"]
  B --> C["Viết characterization tests"]
  C --> D{"Baseline pass?"}
  D -- "Không" --> E["Kiểm tra fixture, môi trường và expected"]
  E --> C
  D -- "Có" --> F["Refactor một bước nhỏ"]
  F --> G["Chạy lại test suite"]
  G --> H{"Có sai khác?"}
  H -- "Không" --> F
  H -- "Có" --> I["Phân loại regression / bug / thay đổi chủ đích"]
  I --> J["Sửa code hoặc cập nhật spec có phê duyệt"]
  J --> G
```

Sơ đồ minh họa vòng lặp; khi refactor hoàn tất, cần chạy thêm test phù hợp ở cấp integration/contract và review diff. Không dùng việc update snapshot hàng loạt để làm vòng lặp “xanh” mà không hiểu thay đổi.

## 14. Những sai lầm thường gặp

### 14.1. Gọi mọi test ghi nhận hiện trạng là đặc tả đúng

Characterization test nói implementation đang làm gì. Nó không chứng minh implementation đúng nghiệp vụ. Luôn phân loại bug và behavior chưa rõ.

### 14.2. Assert toàn bộ object không cần thiết

Nếu consumer chỉ dùng `totalMinor`, assert cả internal cache key hoặc metadata debug có thể làm refactor khó. Assert đầy đủ khi toàn bộ shape là public contract; nếu không, tập trung vào field có ý nghĩa.

### 14.3. Chỉ test happy path

Ngưỡng coupon, miễn phí giao hàng, rounding, null, invalid input và lỗi provider thường là nơi behavior bất ngờ. Thêm boundary cases dựa trên code và yêu cầu.

### 14.4. Dùng code cũ tạo expected

So sánh function với chính nó không bảo vệ gì. Expected phải độc lập hoặc được review từ output quan sát.

### 14.5. Khóa private method và số lần gọi helper

Test implementation details làm Extract Method/Move Method thất bại dù behavior đúng. Chỉ assert interactions khi chúng là side effect/contract có ý nghĩa.

### 14.6. Mock mọi thứ

Một test với hàng chục mock có thể chỉ xác nhận kịch bản do chính test tạo ra. Dùng fake/in-memory implementation khi phù hợp và integration tests cho adapter quan trọng.

### 14.7. Không cố định nondeterminism

Clock, random, locale, timezone, thứ tự database và network có thể làm test flaky. Cố định hoặc kiểm soát đúng nguồn, không xóa assertion có ý nghĩa.

### 14.8. Chấp nhận snapshot mà không review

Snapshot diff lớn có thể chứa regression. Review output, chia fixture nhỏ và yêu cầu lý do rõ khi update.

### 14.9. Dùng dữ liệu production chưa ẩn danh

Fixture có thể mang PII, credential hoặc dữ liệu nhạy cảm. Tạo data synthetic hoặc sanitize trước khi đưa vào repository.

### 14.10. Chạy characterization test có side effect thật

Test gửi email thật, tạo đơn thật hoặc gọi payment provider có thể gây hậu quả. Dùng sandbox, fake hoặc test account có kiểm soát; không replay lệnh ghi vào production.

### 14.11. Gộp refactor và thay đổi behavior

Khi expected đổi cùng lúc với cấu trúc, không biết test fail do regression hay requirement. Tách bước hoặc tách nhóm test/commit và ghi rõ lý do.

### 14.12. Giữ mã cũ chỉ vì characterization test đang pass

Test là công cụ bảo vệ behavior cần thiết, không phải lệnh cấm thay đổi. Nếu business owner phê duyệt behavior mới, cập nhật specification/regression tests và loại bỏ expectation cũ có chủ đích.

## 15. Bài tập tình huống: quyết định điều gì cần đặc trưng hóa

### Tình huống A — tài liệu và code không khớp

Tài liệu nói coupon lạ phải bị từ chối. Mã cũ trả quote không giảm và thêm warning `UNKNOWN_COUPON`. Một batch importer vẫn nhập đơn thành công.

**Hỏi:** Characterization test đầu tiên nên mong đợi điều gì?

Gợi ý: ghi nhận output quan sát được: quote không giảm và warning. Ghi chú đây là khác biệt so với tài liệu, tìm owner và consumer để quyết định có giữ hay sửa. Không tự đổi test thành exception chỉ vì tài liệu viết như vậy.

### Tình huống B — đổi cách làm tròn khi refactor

Hàm cũ làm tròn thuế xuống; yêu cầu mới đã được phê duyệt là half-up. Nhóm đồng thời tách TaxPolicy khỏi OrderService.

**Hỏi:** Làm sao phân biệt regression do refactor và thay đổi nghiệp vụ?

Gợi ý: characterization test ghi kết quả cũ; specification test ghi kết quả mới. Tách thay đổi cấu trúc và thay đổi policy theo commit/test group nếu có thể. Regression test bảo vệ case làm tròn sau khi sửa.

### Tình huống C — snapshot có timestamp

CSV export chứa `generatedAt` và snapshot thất bại ở mỗi lần chạy.

**Hỏi:** Có nên xóa field timestamp khỏi snapshot?

Gợi ý: trước hết xác định timestamp có phải contract không. Nếu cần giữ, freeze clock và so sánh giá trị xác định. Chỉ normalize field nếu đã xác nhận nó không thuộc hợp đồng; không xóa toàn bộ thông tin thời gian.

### Tình huống D — output có thứ tự không ổn định

Test so sánh danh sách đơn từ database. Test lúc pass, lúc fail vì thứ tự row thay đổi; query không có `ORDER BY`.

**Hỏi:** Nên sort kết quả trong test hay sửa query?

Gợi ý: nếu thứ tự là hợp đồng, định nghĩa sort trong query/code và test thứ tự. Nếu consumer không cần order, so sánh như tập hợp sau khi chuẩn hóa. Đừng để test tự chọn một semantics mà sản phẩm chưa có.

### Tình huống E — một hàm private có 40 nhánh

Nhóm muốn viết test trực tiếp cho `private calculateTax()` vì public API khó gọi.

**Hỏi:** Cách tiếp cận nào nên thử trước?

Gợi ý: xác định public boundary và caller, dùng fixture hoặc fake để gọi qua public API. Nếu thuật toán có giá trị độc lập và cần contract riêng, có thể Extract Function/Policy rồi test API mới; tránh khóa tên private method trước khi tách.

### Tình huống F — gửi email hai lần sau refactor

Return value của use case vẫn giống, nhưng email provider nhận hai lời gọi thay vì một.

**Hỏi:** Test nào phát hiện được?

Gợi ý: spy/fake ghi nhận số lần và payload gửi. Side effect là behavior quan sát được nếu consumer hoặc người nhận bị ảnh hưởng; chỉ assert return value là chưa đủ.

### Tình huống G — lỗi gửi email sau khi đơn đã commit

Mã cũ tạo đơn thành công, sau đó email provider lỗi. Test cũ chỉ kiểm tra exception, không xác nhận order state.

**Hỏi:** Cần ghi nhận thêm gì?

Gợi ý: kiểm tra đơn đã tồn tại hay chưa, reservation có bị giải phóng sai không, email có retry hay không và error được báo cho caller thế nào. Đừng suy ra rollback chỉ vì method ném lỗi.

### Tình huống H — test dùng dữ liệu khách hàng thật

Một fixture CSV được lấy trực tiếp từ production, có email, địa chỉ và access token. Nó tái hiện một bug hiếm.

**Hỏi:** Làm sao giữ khả năng tái hiện mà không lưu dữ liệu nhạy cảm?

Gợi ý: tạo dữ liệu synthetic hoặc sanitize; giữ các thuộc tính cấu trúc gây bug như độ dài, ký tự Unicode, null, ranh giới số và trạng thái. Xóa token/PII không liên quan và ghi nguồn fixture.

### Tình huống I — differential test xanh nhưng kết quả sai

Implementation mới và cũ cùng trả sai tổng thuế vì cả hai dùng cùng một helper bị lỗi.

**Hỏi:** Vì sao differential test không phát hiện?

Gợi ý: hai implementation không độc lập ở logic đó; cả hai cùng chia sẻ bug. Cần expected value từ đặc tả/đối chiếu độc lập và test boundary. Differential testing là công cụ tìm sai khác, không phải oracle tuyệt đối.

### Tình huống J — refactor làm private helper biến mất

Test fail vì không còn gọi `calculateDiscountInternal`, dù public quote và side effect không đổi.

**Hỏi:** Test có đang khóa implementation detail không?

Gợi ý: có thể. Xem assertion có cần thiết với consumer hay contract không. Nếu chỉ kiểm tra private call, chuyển sang public boundary hoặc policy contract mới có ý nghĩa.

### Tình huống K — code cũ có bug nguy hiểm

Hàm cũ cho phép số lượng âm và tạo tổng âm. Team đã quyết định đây là bug và yêu cầu từ chối input.

**Hỏi:** Có nên giữ characterization test mong đợi tổng âm?

Gợi ý: lưu lại phát hiện trong issue/fixture chẩn đoán nếu cần, nhưng test dài hạn nên mô tả behavior đã được phê duyệt: từ chối input và không có side effect. Thêm regression test cho bug; không biến lỗi thành contract.

### Tình huống L — test phải dựng toàn bộ ứng dụng

Muốn test một phép tính giảm giá, nhóm phải khởi tạo HTTP server, database, queue và email client.

**Hỏi:** Điều này nói gì về boundary?

Gợi ý: có thể phép tính đang gắn quá chặt với orchestration hoặc test chưa chọn đúng boundary. Tìm cách gọi qua public API với fake ở ranh giới, rồi tách phép tính thuần nếu hợp lý. Không bỏ integration test toàn ứng dụng; chỉ không dùng nó cho mọi phép tính nhỏ.

## 16. Checklist review: characterization suite đã đủ tin cậy chưa?

### A. Phạm vi hành vi

- Đã chọn đúng public boundary/use case và khảo sát caller chưa?
- Expected đến từ output đã quan sát, contract được xác nhận hay đặc tả mới?
- Có happy path, boundary cases, invalid input, lỗi dependency và dữ liệu legacy chưa?
- Có ghi nhận return value, error, state, side effect và ordering có ý nghĩa không?
- Có tránh test trực tiếp private method hoặc local implementation details không?

### B. Chất lượng expected values

- Expected có được tính/kiểm tra độc lập, thay vì gọi lại implementation không?
- Hành vi hiện tại đã được phân loại thành cần giữ, bug, chưa rõ hoặc chi tiết nội bộ chưa?
- Các behavior lỗi có được đánh dấu để không vô tình biến thành contract vĩnh viễn không?
- Boundary values như ngưỡng, rounding, null, empty và overflow có test cụ thể không?
- Golden files/snapshots có nhỏ, review được và không chứa dữ liệu nhạy cảm không?

### C. Độ ổn định và side effects

- Clock, random, locale, timezone, thứ tự database và feature flags có được kiểm soát không?
- Test dùng fake/stub/spy đúng chỗ, không mock quá sâu không?
- Email/payment/queue/database có chạy trong sandbox hoặc fake thay vì production không?
- Số lần gọi, payload và thứ tự side effect có được assert khi chúng là contract không?
- Lỗi bù trừ/retry có được ghi nhận đúng semantics không?

### D. Sử dụng trong refactor

- Baseline test đã pass trên code cũ và môi trường/config được ghi lại chưa?
- Refactor được thực hiện từng bước nhỏ và test chạy lại sau mỗi bước không?
- Khi test fail, nhóm phân biệt regression, bug đã biết, thay đổi chủ đích và test quá chặt chưa?
- Differential test có expected độc lập bổ trợ không?
- Specification/regression tests mới được thêm khi behavior thay đổi có phê duyệt không?
- Test được di chuyển theo trách nhiệm mới, không bị xóa chỉ vì class cũ biến mất không?

**Điểm cần nhớ:** Characterization tests ghi lại **hành vi hiện tại có thể quan sát được** để người bảo trì thay đổi cấu trúc với rủi ro thấp hơn. Chúng không chứng minh mã cũ đúng và không buộc mọi bug phải tồn tại mãi. Hãy chọn boundary có ý nghĩa, ghi nhận expected độc lập, kiểm soát môi trường và side effects, rồi phân loại từng sai khác trước khi quyết định sửa. Một bộ test tốt giúp refactor tự tin vì nó bảo vệ đúng **hợp đồng cần giữ**, chứ không đóng băng mọi chi tiết của implementation.
