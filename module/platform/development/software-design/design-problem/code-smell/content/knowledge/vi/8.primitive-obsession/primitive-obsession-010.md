# Tránh tạo kiểu bao khi không có ngữ nghĩa hoặc quy tắc cần bảo vệ

Khi thấy mã sử dụng nhiều **string**, **number** hoặc **boolean**, người phát triển có thể nghi ngờ **Primitive Obsession**: dựa quá nhiều vào kiểu nguyên thủy để biểu diễn khái niệm nghiệp vụ, khiến quy tắc kiểm tra bị lặp, dữ liệu dễ bị truyền nhầm và ý nghĩa của giá trị không rõ ràng. Một giải pháp thường được gợi ý là tạo **Value Object**, kiểu có tên riêng hoặc lớp bao (*wrapper*) cho từng giá trị.

Nhưng nếu mỗi số nguyên được bọc thành một lớp với đúng một trường **value** và một getter, hệ thống có thể nhiều lớp hơn mà không rõ trách nhiệm hơn. Tên kiểu mới chưa chắc bổ sung một quy tắc, ngăn được lỗi hay giúp bảo trì. **Không nên chữa Primitive Obsession bằng việc tạo wrapper máy móc.** Cần xác định có ngữ nghĩa, bất biến, phép toán hoặc một ranh giới cần bảo vệ hay không trước khi quyết định tạo abstraction.

Bài học thuộc chương **Ám ảnh kiểu nguyên thủy** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là dùng ngữ cảnh, test và các dấu hiệu bảo trì để phân biệt kiểu bao có giá trị với kiểu bao chỉ làm mã dài hơn. Cách đánh giá này liên quan đến những mùi mã khác như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**: việc thêm một kiểu mới phải giải quyết vấn đề đã được xác minh, thay vì chỉ làm đẹp số lượng hoặc hình thức mã.

## 1. Primitive Obsession là dấu hiệu gì?

**Primitive Obsession** xuất hiện khi một khái niệm nghiệp vụ quan trọng chỉ được thể hiện bằng giá trị nguyên thủy, trong khi những quy tắc đi kèm nó lại bị phân tán ở nhiều vị trí. Ví dụ:

- Một số tiền chỉ là **number**, không cho biết đơn vị, loại tiền, cách làm tròn hoặc mức giá trị hợp lệ.
- Một khoảng ngày là hai **string** riêng, các caller tự so sánh và tự xử lý múi giờ.
- Mã đơn hàng và mã khách hàng đều là **string**, dễ đảo vị trí khi gọi những hàm có nhiều tham số cùng kiểu.
- Tỷ lệ chiết khấu ở nơi này là **0.1**, nơi khác là **10**, dù cả hai cùng biểu thị 10%.
- Trạng thái đơn hàng là những chuỗi tùy ý, dẫn đến lỗi chính tả và điều kiện xử lý không nhất quán.

Những biểu hiện này **có thể** cho thấy thiếu ngôn ngữ miền nghiệp vụ, thiếu bất biến được bảo vệ tại một nơi hoặc cùng một phép kiểm tra bị lặp lại. Tuy nhiên, dùng một **number** trong hàm cộng hai số, một **boolean** cho câu hỏi đúng/sai hoặc một **string** cho văn bản tự do hoàn toàn có thể phù hợp.

| Quan sát | Giả thuyết cần kiểm chứng | Ví dụ bằng chứng |
| --- | --- | --- |
| Nhiều vị trí cùng kiểm tra số tiền không âm | Có quy tắc tiền tệ chung đang bị sao chép | Cùng điều kiện kiểm tra và mã lỗi trong nhiều luồng; lỗi do một nơi bỏ sót |
| Nhiều phương thức nhận hai mã định danh dạng chuỗi | Có nguy cơ đảo mã của hai thực thể khác nhau | Lỗi hoặc test cho việc nhầm **customerId** với **orderId** |
| Mọi phép tính chỉ đọc một con số đơn giản | Việc tạo lớp bao có thể không đem thêm ý nghĩa | Không có quy tắc riêng, không có trường hợp sử dụng kiểu mới như một khái niệm |
| Một lớp mới chỉ cung cấp **getValue()** | Abstraction có thể chỉ thêm bước mở gói | Caller thường xuyên phải gọi getter để tiếp tục phép toán nguyên thủy |

Số lượng **number/string/boolean** trong repository không phải tiêu chí đủ để kết luận có code smell. Điều quan trọng là **trách nhiệm nào liên quan đến các giá trị đó, rủi ro thực tế là gì và abstraction mới sẽ cải thiện điều gì**.

## 2. Kiểu bao là gì? Nó có thể làm được và không làm được gì?

Kiểu bao (*wrapper type*) giữ một giá trị hoặc một nhóm giá trị bên trong một giao diện có tên riêng. Có nhiều mức độ:

- **Type alias:** đặt tên mới cho kiểu đã có, hỗ trợ đọc mã hoặc tài liệu nhưng không nhất thiết tạo phân biệt kiểu khi biên dịch.
- **Branded/opaque type:** tạo phân biệt kiểu ở tầng type-check nhằm tránh trộn những giá trị cùng cấu trúc.
- **Value Object:** biểu diễn một khái niệm qua giá trị, thường có bất biến và phép toán có ý nghĩa, ưu tiên bất biến và so sánh theo giá trị.
- **Domain Entity:** có danh tính và vòng đời nghiệp vụ; nó khác Value Object dù có thể chứa các giá trị nguyên thủy.

Không phải cứ dùng từ **class** là tạo được một Value Object đúng nghĩa. Ví dụ một lớp chỉ lưu số:

~~~ts
class LineCount {
  constructor(public readonly value: number) {}
}

function printLineCount(count: LineCount): string {
  return String(count.value);
}
~~~

Nếu **LineCount** chỉ được tạo một lần để in ra đúng một chỗ, không có quy tắc miền, không cần phân biệt với các giá trị khác và caller phải liên tục gói/mở số, nó có thể là chi phí trừu tượng hóa không cần thiết. **readonly** của TypeScript còn chỉ ràng buộc ở thời điểm kiểm tra kiểu, không tự đóng băng đối tượng tại runtime.

Trong trường hợp này:

~~~ts
function printLineCount(count: number): string {
  return String(count);
}
~~~

có thể rõ ràng và phù hợp hơn. Tuy vậy, nếu hệ thống quy định số dòng phải ở khoảng hợp lệ, có các phép tính chuyên biệt hoặc thường nhầm số dòng với số trang, một kiểu có tên riêng có thể trở nên đáng giá. **Đánh giá dựa trên ngữ nghĩa, không kết luận chỉ từ tên kiểu.**

## 3. Bốn lý do thực sự có thể biện minh cho kiểu bao

### 3.1. Có một khái niệm nghiệp vụ riêng cần thể hiện

Một số tiền bằng **100.000 VND** không hoàn toàn tương đương với **100.000 USD**. Đối với logic cần bảo vệ tiền tệ, kiểu **Money** có thể chứa số tiền và đơn vị, từ chối cộng các loại tiền khác nhau hoặc yêu cầu quy tắc chuyển đổi rõ ràng.

Ngược lại, trong một helper chỉ cộng số lượng phần tử của mảng, không cần tạo **CountOfElements** nếu không có ngữ nghĩa bổ sung nào mà caller phải hiểu.

### 3.2. Có bất biến hoặc điều kiện tạo giá trị hợp lệ

**DateRange** có thể bảo vệ **start ≤ end**; **DiscountPercent** có thể bảo vệ tỷ lệ nguyên từ **0 đến 100**; **PositiveQuantity** có thể bảo vệ số lượng nguyên dương. Nếu cùng điều kiện bị lặp ở nhiều điểm, tập trung kiểm tra vào một nơi có thể giảm lỗi và tránh **Duplicate Code**.

Tuy nhiên, việc thêm kiểm tra mới có thể **thay đổi hành vi** của chương trình. Trước khi chuyển validation vào kiểu bao, cần xác nhận các tiền điều kiện hiện hành và cách lỗi được báo cho caller.

### 3.3. Có các phép toán thuộc về chính giá trị đó

Một kiểu **Money** có thể định nghĩa phép cộng, so sánh và làm tròn có xét loại tiền; **DateRange** có thể định nghĩa việc kiểm tra giao nhau; **Dimensions** có thể tính thể tích theo đơn vị nhất quán.

Khi logic này được sử dụng cùng nhau ở nhiều nơi, đặt nó gần dữ liệu có thể cải thiện cohesion. Nếu một class chỉ có getter và tất cả phép toán vẫn bị lặp bên ngoài, lợi ích của kiểu bao cần được xem xét lại.

### 3.4. Cần ngăn nhầm các giá trị có cùng kiểu lưu trữ

**OrderId** và **CustomerId** có thể đều là chuỗi nhưng thuộc hai miền danh tính khác nhau. Một kiểu được phân biệt bởi type system có thể giúp compiler bắt lỗi truyền nhầm, dù không nhất thiết cần tạo một object lúc chạy.

Đây là trường hợp quan trọng: **một kiểu mới có thể có giá trị vì phân biệt ngữ nghĩa tại thời điểm biên dịch, kể cả khi chưa có phép kiểm tra dữ liệu phức tạp**. Vì vậy, tiêu đề bài học không có nghĩa “chỉ tạo wrapper nếu có validation”; câu hỏi đúng là kiểu mới có **ý nghĩa và lợi ích bảo vệ cụ thể** hay không.

## 4. Mẫu phản ví dụ: bọc mọi số thành class

Xét một luồng phân trang:

~~~ts
class PageNumber {
  constructor(public readonly value: number) {}
}

class PageSize {
  constructor(public readonly value: number) {}
}

function slicePage<T>(
  items: readonly T[],
  page: PageNumber,
  size: PageSize
): T[] {
  const start = page.value * size.value;
  return items.slice(start, start + size.value);
}
~~~

Đoạn mã này chưa chứng minh **PageNumber** và **PageSize** là sai. Nếu chúng là kiểu thống nhất trong toàn hệ thống với quy tắc rõ (ví dụ trang bắt đầu từ 0, kích thước từ 1 đến 100), chúng có thể hữu ích. Nhưng nếu đây chỉ là một helper nội bộ nhỏ, hai lớp không kiểm tra bất biến, không có phép toán riêng, và việc gọi trở thành **new PageNumber(2), new PageSize(20)**, ta đã thêm loại đối tượng mà chưa chứng minh lợi ích.

Một lựa chọn đơn giản hơn trong phạm vi nhỏ:

~~~ts
function slicePage<T>(
  items: readonly T[],
  pageIndex: number,
  pageSize: number
): T[] {
  const start = pageIndex * pageSize;
  return items.slice(start, start + pageSize);
}
~~~

Tên **pageIndex** nói rõ ý định trang bắt đầu từ chỉ số 0 tốt hơn một tên **page** mơ hồ. Nếu API đã có validation tại biên và helper chỉ nhận giá trị hợp lệ, thêm wrapper trong mọi tầng có thể tạo công việc chuyển đổi dư thừa. Nếu có nhiều caller trực tiếp truyền dữ liệu ngoài chưa kiểm tra, cần điều tra lại trước khi chọn giữ primitive.

Vấn đề cốt lõi là **lỗi nào muốn ngăn, quy tắc nào muốn tập trung và trách nhiệm nào muốn làm rõ**. Không được đánh giá chất lượng chỉ bằng số lượng lớp “được domain hóa”.

## 5. Ví dụ chính: DiscountPercent có bất biến và phép toán rõ ràng

Giả sử một hệ thống nhận giá tiền nguyên theo VND và tỷ lệ giảm giá theo **điểm phần trăm nguyên từ 0 đến 100**. Ở nhiều nơi, người phát triển đã từng nhầm **10** với **0.1** và lặp lại kiểm tra tỷ lệ. Đây là một trường hợp có cơ sở để cân nhắc kiểu **DiscountPercent**: tên giúp phân biệt thang đo, factory tập trung bất biến, còn phép tính giảm giá có thể đặt trong cùng một khái niệm.

### 5.1. Hợp đồng hiện tại cần bảo toàn

Hàm **payableAfterDiscount(priceVnd, discountPercent)** được giả định có hợp đồng:

1. **priceVnd** là số nguyên an toàn không âm trong phạm vi chương trình hỗ trợ.
2. **discountPercent** là số nguyên từ **0** đến **100**, biểu thị *điểm phần trăm*, không phải tỷ lệ từ 0 đến 1.
3. Nếu giá không hợp lệ, hàm ném **RangeError("INVALID_PRICE")**; nếu tỷ lệ không hợp lệ, ném **RangeError("INVALID_DISCOUNT")**. Giá được kiểm tra **trước** tỷ lệ.
4. Kết quả là **Math.round(priceVnd * (100 - discountPercent) / 100)**, làm tròn một lần ở cuối.
5. Hàm không ghi trạng thái, không gọi I/O và không thay đổi đối số.

Các quy tắc này là **hợp đồng minh họa**, không phải quy định chung của mọi nền tảng bán hàng. Việc dùng **number** ở đây giúp tập trung vào cấu trúc; hệ thống tài chính thực cần đánh giá độ chính xác, giới hạn số và quy tắc làm tròn chuyên biệt.

### 5.2. Trước refactoring: primitive với quy tắc đặt trong hàm

~~~ts
export function payableAfterDiscount(
  priceVnd: number,
  discountPercent: number
): number {
  if (!Number.isSafeInteger(priceVnd) || priceVnd < 0) {
    throw new RangeError("INVALID_PRICE");
  }
  if (
    !Number.isInteger(discountPercent) ||
    discountPercent < 0 ||
    discountPercent > 100
  ) {
    throw new RangeError("INVALID_DISCOUNT");
  }
  return Math.round(
    priceVnd * (100 - discountPercent) / 100
  );
}
~~~

Nếu đây chỉ là **một hàm nhỏ** và validation không bị lặp ở đâu, tạo lớp mới có thể chưa có lợi. Trong ví dụ, ta giả định tỷ lệ được dùng tại nhiều quy tắc và việc bảo vệ thang đo là một nhu cầu đã được xác nhận.

### 5.3. Sau refactoring: đưa bất biến và phép tính vào kiểu có tên

~~~ts
class DiscountPercent {
  #points: number;

  private constructor(points: number) {
    this.#points = points;
  }

  static from(points: number): DiscountPercent {
    if (
      !Number.isInteger(points) ||
      points < 0 ||
      points > 100
    ) {
      throw new RangeError("INVALID_DISCOUNT");
    }
    return new DiscountPercent(points);
  }

  applyTo(priceVnd: number): number {
    return Math.round(priceVnd * (100 - this.#points) / 100);
  }
}

// API public hiện có không đổi.
export function payableAfterDiscount(
  priceVnd: number,
  discountPercent: number
): number {
  if (!Number.isSafeInteger(priceVnd) || priceVnd < 0) {
    throw new RangeError("INVALID_PRICE");
  }
  return DiscountPercent.from(discountPercent).applyTo(priceVnd);
}
~~~

Phương thức **from** bảo đảm tỷ lệ trong miền **0..100**. Trường **#points** là trường private ở runtime JavaScript, giảm khả năng caller bên ngoài sửa trực tiếp giá trị hợp lệ sau khi tạo. Phép toán **applyTo** nói rõ nhiệm vụ của kiểu. Lớp này chỉ là chi tiết nội bộ của ví dụ; nếu xuất kiểu cho các consumer mới, việc dùng nó cần được thiết kế như một API có hợp đồng riêng.

Bản sau vẫn:

- Kiểm tra giá trước tỷ lệ, giữ loại lỗi và thông điệp lỗi như ban đầu.
- Giữ nguyên chữ ký public gồm hai **number**; caller không phải tự tạo object mới.
- Giữ nguyên công thức, thứ tự toán hạng và việc làm tròn một lần cuối cùng.
- Không làm thay đổi ngưỡng, dữ liệu hoặc tác dụng phụ.

**Lợi ích có điều kiện:** nếu nhiều phép toán khác của miền nghiệp vụ cùng dùng tỷ lệ này, việc đưa chúng về **DiscountPercent** có thể giảm logic phân tán. Nếu kiểu chỉ được dùng ở một nơi và mọi phép toán đều đơn giản, chi phí tạo class, chuyển đổi và kiểm tra bổ sung có thể lớn hơn giá trị mang lại.

### 5.4. Test tại hợp đồng public và các trường hợp biên

Dùng Vitest để chạy cùng một bộ test cho phiên bản trước và sau:

~~~ts
import { describe, expect, it } from "vitest";
import { payableAfterDiscount } from "./discount";

describe("payableAfterDiscount", () => {
  it("giữ nguyên kết quả với 0% và 100%", () => {
    expect(payableAfterDiscount(500_000, 0)).toBe(500_000);
    expect(payableAfterDiscount(500_000, 100)).toBe(0);
  });

  it("áp dụng điểm phần trăm và làm tròn ở cuối", () => {
    expect(payableAfterDiscount(199_995, 10)).toBe(179_996);
    expect(payableAfterDiscount(1, 50)).toBe(1);
  });

  it("từ chối tỷ lệ ngoài miền và tỷ lệ không nguyên", () => {
    expect(() => payableAfterDiscount(1_000, -1))
      .toThrow(new RangeError("INVALID_DISCOUNT"));
    expect(() => payableAfterDiscount(1_000, 101))
      .toThrow(new RangeError("INVALID_DISCOUNT"));
    expect(() => payableAfterDiscount(1_000, 0.1))
      .toThrow(new RangeError("INVALID_DISCOUNT"));
  });

  it("giữ thứ tự ưu tiên kiểm tra giá trước tỷ lệ", () => {
    expect(() => payableAfterDiscount(-1, 101))
      .toThrow(new RangeError("INVALID_PRICE"));
  });

  it("từ chối giá không phải số nguyên an toàn", () => {
    expect(() => payableAfterDiscount(Number.NaN, 10))
      .toThrow(new RangeError("INVALID_PRICE"));
    expect(() => payableAfterDiscount(Number.MAX_SAFE_INTEGER + 1, 10))
      .toThrow(new RangeError("INVALID_PRICE"));
  });
});
~~~

Một phép kiểm thử chỉ so sánh hai phiên bản với nhau chưa đủ: nếu cả hai dùng chung công thức sai, chúng vẫn có thể cho kết quả giống nhau. Các kỳ vọng **179.996**, **500.000** và mã lỗi ở test trên dựa vào hợp đồng độc lập đã ghi nhận. Khi làm việc với code legacy, cần thêm characterization test cho những hành vi thực tế quan trọng và tách bug fix ra khỏi refactoring.

## 6. Nếu chỉ cần an toàn kiểu ở compile time, có cần class không?

**Không phải lúc nào cũng cần.** Trường hợp mã đơn hàng và mã khách hàng cùng là chuỗi có thể tận dụng *branded types* của TypeScript để ngăn truyền nhầm mà không tạo object ở runtime:

~~~ts
declare const orderIdBrand: unique symbol;
declare const customerIdBrand: unique symbol;

type OrderId = string & {
  readonly [orderIdBrand]: true;
};

type CustomerId = string & {
  readonly [customerIdBrand]: true;
};

function findOrder(orderId: OrderId): void {
  // Tra cứu đơn hàng theo mã đã chuẩn hóa
}

function parseOrderId(raw: string): OrderId {
  if (!raw.startsWith("ORD-")) {
    throw new Error("INVALID_ORDER_ID");
  }
  return raw as OrderId;
}

const orderId = parseOrderId("ORD-123");
findOrder(orderId);
~~~

Ở ví dụ này, **OrderId** và **CustomerId** có cấu trúc khác nhau khi type-check, nhưng giá trị lúc chạy vẫn là chuỗi. TypeScript có thể phát hiện một **CustomerId** được truyền vào nơi cần **OrderId** khi dữ liệu được khai báo đúng kiểu. Tuy nhiên:

- Branded type chỉ bảo vệ tại **thời điểm biên dịch**, không tự thực hiện kiểm tra runtime.
- Ép kiểu **as OrderId**, dữ liệu **any**, JavaScript gọi trực tiếp hoặc dữ liệu chưa parse vẫn có thể vượt qua kiểm tra kiểu.
- Hàm **parseOrderId** mới kiểm tra một quy tắc minh họa đơn giản; hệ thống thật cần dùng định dạng và nguồn tin cậy đã được thống nhất.
- Không nhất thiết phải brand mọi chuỗi. Chọn những miền giá trị có nguy cơ bị nhầm và có tác động đáng kể.

Nếu giá trị cần hành vi chuyên biệt, trạng thái bất biến được bảo vệ ở runtime hoặc tương tác phức tạp, một Value Object thực sự có thể hợp lý hơn brand. Ngược lại, brand có thể làm rõ ngữ nghĩa với chi phí runtime bằng không khi hệ sinh thái type-check của dự án hỗ trợ nó.

## 7. Các lựa chọn giữa primitive và Value Object

Trước khi tạo wrapper, hãy so sánh những mức can thiệp sau:

| Phương án | Khi nên cân nhắc | Giới hạn |
| --- | --- | --- |
| **Giữ primitive, đổi tên rõ hơn** | Giá trị có nghĩa đơn giản, ít rủi ro, ví dụ **timeoutMs** thay **timeout** | Compiler vẫn có thể cho truyền nhầm nhiều **number** cùng vai trò |
| **Type alias** | Muốn thể hiện ý định trong chữ ký hoặc tài liệu | Với TypeScript, alias của **number** vẫn tương thích với **number**, không tự thêm ràng buộc |
| **Union/enum** | Tập giá trị hợp lệ hữu hạn: **"PENDING" \| "PAID" \| "CANCELED"** | Không thay thế bất biến phức tạp hoặc chuyển trạng thái nghiệp vụ |
| **Branded/opaque type** | Có các miền giá trị cùng kiểu lưu trữ nhưng cần phân biệt lúc biên dịch | Không tự validate ở runtime; có chi phí chuyển đổi/typing |
| **Hàm kiểm tra/constructor tại biên** | Cần xác minh đầu vào một lần trước khi đi sâu | Nếu truyền raw value đi nhiều nơi, người đọc vẫn có thể không biết đã được kiểm tra hay chưa |
| **Value Object** | Có bất biến, phép toán và ngữ nghĩa chung, được sử dụng như một khái niệm | Có thêm object, API và chi phí mapping; cần thiết kế equality/serialization |
| **Không thêm kiểu mới** | Chưa có bằng chứng về rủi ro hoặc lợi ích abstraction | Nên ghi nhận lý do và xem xét lại khi yêu cầu thay đổi |

Một tên như **PriceVnd** đôi khi đã giải quyết vấn đề thiếu đơn vị; không nhất thiết phải tạo lớp **PriceVnd** chứa một trường. Nếu sau này hệ thống cần phép cộng tiền theo loại tiền, chống âm và quy tắc rounding thống nhất, ta có thể tiến tới Value Object.

### Phân biệt Value Object và một “túi dữ liệu”

Một kiểu nhiều trường chỉ vì chúng thường đi cùng nhau không chắc là Value Object có ý nghĩa. Ví dụ **RequestContext** chứa logger, database, request ID, pricing policy và locale có thể là context phục vụ một tác vụ, nhưng không phải một giá trị miền bất biến cần được so sánh theo giá trị. Đừng dùng từ “Value Object” để hợp thức hóa bất kỳ object nào.

## 8. Giá phải trả của wrapper không có ý nghĩa

Một wrapper chỉ có getter có thể mang theo các chi phí cụ thể:

1. **Tăng số chỗ phải chuyển đổi:** caller gói một **number**, helper mở gói, mapper đóng gói lại khi tạo JSON. Việc tìm hiểu một luồng dữ liệu trở nên dài hơn.
2. **Tăng coupling:** nhiều module phải import kiểu mới dù chỉ cần một giá trị đơn giản; thay đổi tên/constructor của wrapper làm lan rộng đến nhiều tầng.
3. **Dễ nhầm lẫn equality:** hai object mới được tạo từ cùng giá trị không mặc định bằng nhau theo toán tử **===** của JavaScript.
4. **Rủi ro serialization:** một **number** trên API có thể vô tình thành object có trường **value** nếu gửi trực tiếp wrapper.
5. **Khó tương tác framework:** ORM, serializer, form, schema hoặc thư viện toán học có thể cần adapter thay vì nhận giá trị nguyên thủy.
6. **Che giấu trách nhiệm:** một lớp lớn có thể trông “domain driven” hơn khi có nhiều wrapper, nhưng các phép kiểm tra và quy tắc vẫn phân tán ở ngoài.

Ví dụ JavaScript:

~~~ts
class CountBox {
  constructor(readonly value: number) {}
}

const a = new CountBox(5);
const b = new CountBox(5);

console.log(a === b); // false: hai object khác tham chiếu
console.log(a.value === b.value); // true: cùng giá trị nguyên thủy
~~~

Nếu miền nghiệp vụ cần **value equality**, Value Object phải cung cấp hoặc sử dụng cơ chế so sánh phù hợp, đồng thời xác định bình đẳng theo những trường nào. Không nên giả định việc bọc **number** bằng class tự động đem lại ngữ nghĩa so sánh theo giá trị.

### Hợp đồng serialization có thể thay đổi dù phép tính không đổi

Giả sử trước khi tách kiểu, DTO xuất ra:

~~~json
{
  "orderId": "ORD-10",
  "amountVnd": 150000
}
~~~

Nếu gán một object **MoneyVnd** trực tiếp vào **amountVnd**, JSON có thể đổi thành dạng object hoặc mất trường mong đợi tùy cơ chế serialize. Kết quả có thể làm client hỏng dù phần tính tiền không đổi. Khi cần dùng Value Object nội bộ, hãy ánh xạ rõ tại biên:

~~~ts
type InvoiceDto = {
  orderId: string;
  amountVnd: number;
};

type MoneyVnd = Readonly<{ value: number }>;

function toDto(
  invoice: { orderId: string; amount: MoneyVnd }
): InvoiceDto {
  return {
    orderId: invoice.orderId,
    amountVnd: invoice.amount.value,
  };
}
~~~

Ở đây **MoneyVnd** chỉ là kiểu dữ liệu minh họa cho việc mapping, chưa phải Value Object đầy đủ. Điều cần giữ là **khóa và giá trị JSON mà bên gọi đang dựa vào**. Quyết định chuyển DTO công khai sang dạng khác phải được quản lý như thay đổi hợp đồng.

## 9. Chẩn đoán bằng ngữ cảnh, test và chỉ số

Để quyết định một primitive có cần abstraction, nên bắt đầu bằng một giả thuyết cụ thể:

> Dữ liệu tỷ lệ giảm giá được truyền dưới dạng **number** ở nhiều nơi đang gây lỗi về thang đo và quy tắc kiểm tra. Nếu đúng, lịch sử lỗi, test và cách dùng sẽ chỉ ra những chỗ nhầm **0.1** với **10** hoặc những điều kiện kiểm tra không đồng nhất. Nếu các phép tính đơn giản, dùng một lần và được xác nhận không có rủi ro tương tự, việc tạo lớp bao có thể chưa hợp lý.

Một bảng chẩn đoán:

| Câu hỏi | Bằng chứng cần xem | Ảnh hưởng đến quyết định |
| --- | --- | --- |
| Giá trị có khái niệm miền riêng không? | Tài liệu yêu cầu, tên trong nghiệp vụ, cách các nhóm nói về giá trị | Có thể dùng kiểu có tên nếu làm rõ hợp đồng |
| Có bất biến lặp lại không? | Validation tại API, service, domain, test và các lần sửa lỗi | Nếu có, nên cân nhắc tập trung bất biến |
| Có phép toán chuyên biệt không? | Các hàm tính toán, so sánh, đổi đơn vị, làm tròn | Value Object có thể giữ dữ liệu và hành vi cùng nhau |
| Có hay truyền nhầm cùng kiểu không? | Lịch sử bug, reviewer comment, các chữ ký nhiều tham số cùng kiểu | Branded type hoặc value type có thể ngăn lớp lỗi này |
| Bao nhiêu caller cần tạo/mở wrapper? | Sơ đồ luồng dữ liệu, số mapper, import và mock test | Chi phí lớn mà ít lợi ích là dấu hiệu nên giữ primitive |
| Hợp đồng công khai có thay đổi không? | API schema, DB, event, serialization và consumer | Cần adapter/migration, không tự đổi wire format |
| Có cách đơn giản hơn không? | Rename, type alias, enum, validation helper, function nhỏ | Ưu tiên giải pháp đáp ứng rủi ro đã xác minh |

Những chỉ số hỗ trợ có thể gồm **số nơi lặp cùng validation**, **lỗi nhầm đơn vị/kiểu**, **số chỗ cần sửa khi quy tắc đổi**, **thời gian hiểu lời gọi**, **coupling tăng sau khi thêm kiểu** và **số adapter chỉ dùng để gói/mở dữ liệu**. Các số đo phải đi cùng ngữ cảnh; ít dòng code hơn hoặc nhiều lớp hơn không tự chứng minh thiết kế tốt hơn.

### Khi nào chưa cần refactor?

Nếu một giá trị chỉ truyền trong một hàm nhỏ, có tên rõ, không có quy tắc riêng, không bị nhầm với giá trị khác và không tạo chi phí thay đổi đáng kể, **giữ primitive là quyết định có căn cứ**. Ghi lại điều kiện xem xét lại, chẳng hạn khi xuất hiện quy tắc xác thực dùng chung hoặc thêm consumer phải phân biệt miền giá trị.

## 10. Bảo toàn hành vi khi thay primitive bằng Value Object

Một refactoring thành công cần giữ nguyên những gì caller đang được cam kết:

- **Miền đầu vào và validation:** không âm thầm thắt chặt, nới lỏng hoặc đổi thứ tự kiểm tra lỗi.
- **Kết quả tính toán:** đơn vị, ngưỡng, độ chính xác, thứ tự phép tính và cách làm tròn.
- **Chữ ký/API:** caller ngoài repository có thể còn phụ thuộc kiểu và cách gọi cũ.
- **Dữ liệu và serialization:** JSON, event, cột DB hoặc thông tin được lưu không tự đổi dạng.
- **Tác dụng phụ và vòng đời:** tạo object mới có thể ảnh hưởng identity, cache, observer hoặc dependency injection nếu hệ thống dựa vào chúng.
- **Hiệu năng được cam kết:** nhiều object bổ sung có thể ảnh hưởng đường xử lý quan trọng; cần đo thực tế nếu có giới hạn hiệu năng.

Một trình tự thực hành:

~~~text
Nhận diện primitive nghi ngờ gây lỗi
                 |
                 v
Nêu khái niệm + bất biến hoặc rủi ro
                 |
                 v
Xác minh caller, yêu cầu, test và lịch sử
                 |
          +------+------+
          |             |
     Chưa có lợi ích   Có bằng chứng
          |             |
    Giữ primitive       v
                 Chọn mức trừu tượng hóa
                 (tên, alias, brand, VO)
                          |
                          v
                  Ghi test hợp đồng
                          |
                          v
                  Refactor một bước nhỏ
                          |
                          v
                  So sánh trước/sau
~~~

Nếu giá trị mới cần kiểm tra chặt hơn hoặc yêu cầu nghiệp vụ thay đổi, hãy xử lý **thay đổi validation** thành một bước riêng có đặc tả và test mới. Khi chuyển đổi API công khai, có thể giữ adapter với chữ ký cũ trong thời gian chuyển tiếp.

## 11. Primitive Obsession liên quan gì đến các code smell khác?

| Code smell | Mối liên hệ có thể xảy ra | Tránh giải pháp máy móc |
| --- | --- | --- |
| **Long Method** | Một hàm liên tục kiểm tra, đổi đơn vị và tính toán trên primitive | Tạo wrapper chỉ có getter trong khi hàm vẫn chứa nhiều trách nhiệm |
| **Large Class** | Lớp tập trung nhiều quy tắc xử lý tiền, ngày giờ, mã định danh | Sinh hàng chục lớp chỉ để giảm số trường nguyên thủy mà không phân chia trách nhiệm |
| **Duplicate Code** | Quy tắc kiểm tra tỷ lệ, đơn vị hoặc định dạng được sao chép | Trích xuất validation chung nếu các trường hợp thật sự cùng một hợp đồng |
| **Feature Envy** | Phương thức đọc liên tiếp các thuộc tính của một giá trị miền ở nơi khác | Chuyển logic sang kiểu dữ liệu mà không xem xét chủ sở hữu quy tắc và coupling |
| **Shotgun Surgery** | Đổi một ngưỡng hợp lệ phải sửa nhiều validator và caller | Thay tất cả primitive bằng một GodValueObject dùng chung cho nhiều khái niệm khác nhau |

Value Object có thể giảm một số code smell, nhưng cũng có thể tạo smell mới nếu được thiết kế sai. Chẳng hạn, nhiều module không liên quan cùng phụ thuộc một lớp **CommonValue** chứa tùy chọn cho mọi miền sẽ làm thay đổi nhỏ lan rộng. Đó là dấu hiệu trách nhiệm chưa được xác định đúng.

## 12. Tình huống luyện tập

### Tình huống A — Mã khách hàng và mã đơn hàng

Hai hàm nhận **customerId: string** và **orderId: string**; hệ thống từng có lỗi đảo hai tham số, nhưng không có hành vi đặc biệt ngoài lưu và tra cứu mã.

**Câu hỏi:** Có cần tạo hai class chứa một trường **value** không?

**Gợi ý:** Rủi ro truyền nhầm là thật, nên cần khả năng phân biệt kiểu. Với TypeScript, branded types và hàm parse ở biên có thể giải quyết mà không tạo object lúc chạy. Một class chỉ có getter chưa chắc mang thêm lợi ích; hãy xem nhu cầu validation, serialization, framework và khả năng tương thích API.

### Tình huống B — Khoảng ngày báo cáo

Các caller nhiều lần truyền **startDate** sau **endDate**, mỗi service tự kiểm tra quan hệ và trả lỗi khác nhau.

**Câu hỏi:** Một kiểu **DateRange** có thể giúp gì?

**Gợi ý:** Có khái niệm miền và bất biến rõ ràng. Một factory có thể kiểm tra thứ tự ngày, các phương thức như **contains()** hoặc **overlaps()** có thể thuộc chính giá trị. Tuy nhiên, cần xác định ngày là instant hay ngày theo lịch, múi giờ, điều kiện biên bao gồm/loại trừ, loại lỗi và cách serialize trước khi đổi hợp đồng.

### Tình huống C — Số lần retry

Một helper nội bộ nhận **retryCount: number** và chỉ ghi thông tin này vào log. Mọi caller đã kiểm tra dữ liệu tại biên; không có quy tắc miền hoặc lỗi từng phát sinh.

**Câu hỏi:** Có nên tạo **RetryCount** class với getter và constructor?

**Gợi ý:** Chưa thấy lợi ích đủ rõ. Giữ **number** với tên cụ thể có thể đơn giản hơn. Nếu sau này hệ thống quy định dải giá trị, cách tính backoff hoặc cần phân biệt **maxAttempts** với số lần đã thử, hãy đánh giá lại abstraction dựa trên bằng chứng mới.

### Tình huống D — Tiền trong hệ thống đa tiền tệ

Đội phát triển dùng **number** cho số tiền, mỗi service tự giả định đơn vị. Một số luồng đã cộng số tiền VND với giá trị USD sau khi thiếu bước đổi tiền.

**Câu hỏi:** Đây có phải nơi phù hợp cho **Money** Value Object?

**Gợi ý:** Có một rủi ro nghiệp vụ rõ ràng. Kiểu tiền có thể lưu amount và currency, giới hạn phép cộng cùng đơn vị và buộc chuyển đổi rõ ràng. Phải chọn biểu diễn số phù hợp, quy tắc làm tròn và xử lý tỷ giá. Không nên chỉ tạo **class Money { value: number }** rồi tiếp tục cộng tùy ý.

### Tình huống E — API đang trả number

API công khai trả **amountVnd: number**; nhóm muốn đổi field thành một object **MoneyVnd** khi bổ sung kiểu miền nội bộ.

**Câu hỏi:** Tại sao có nguy cơ vi phạm hợp đồng? Có cách giữ tương thích không?

**Gợi ý:** Consumer có thể đang cộng, so sánh hoặc hiển thị trực tiếp giá trị number. Nếu JSON đổi thành object, client cũ có thể hỏng. Nên dùng mapping tại biên để tiếp tục phát **amountVnd: number**, hoặc quản lý thay đổi schema có chủ đích với phiên bản/migration khi thật sự cần.

## 13. Checklist trước khi tạo kiểu bao

1. **Ý nghĩa:** Tôi có thể giải thích kiểu mới đại diện cho một khái niệm gì mà một tên biến chưa diễn đạt được không?
2. **Bằng chứng:** Đang có lỗi, validation lặp, nhầm miền giá trị hoặc khó bảo trì nào cần giải quyết?
3. **Bất biến:** Có quy tắc hợp lệ đủ quan trọng để bảo vệ tại một nơi? Kiểu mới có thay đổi cách xử lý lỗi đã cam kết không?
4. **Hành vi:** Có phép toán có ý nghĩa thuộc về giá trị, hay kiểu mới chỉ thêm getter/setter?
5. **Lợi ích type system:** Chỉ cần phân biệt miền ở compile time thì type alias/brand/union có đủ không?
6. **Phạm vi:** Có bao nhiêu caller, mapper, serializer và framework phải thích nghi với wrapper?
7. **Hợp đồng:** Chữ ký công khai, JSON, event, DB, kết quả, lỗi và độ chính xác có được bảo toàn không?
8. **Lợi ích sau sửa:** Có giảm lỗi hoặc rủi ro thay đổi thật không, hay chỉ tăng số lớp và giảm số primitive?
9. **Giải pháp thay thế:** Đổi tên, tách hàm, centralize validation, enum hoặc giữ nguyên có đáp ứng vấn đề với ít chi phí hơn không?

## Ghi nhớ

- **Primitive Obsession là dấu hiệu cần điều tra**, không có nghĩa mọi **string**, **number**, **boolean** đều cần một lớp bao.
- **Kiểu bao có giá trị khi bảo vệ ngữ nghĩa, bất biến, phép toán hoặc phân biệt miền dữ liệu.** Một wrapper chỉ chứa **value** chưa chắc cải thiện thiết kế.
- **Chọn mức trừu tượng hóa tương xứng**: tên rõ, alias, union, branded type, hàm kiểm tra hoặc Value Object tùy rủi ro và nhu cầu thật.
- **Giữ nguyên hợp đồng khi refactoring**: đặc biệt là validation, thứ tự lỗi, tính toán, serialization và API của caller đang dùng.
- **Dựa vào ngữ cảnh, test và chỉ số bảo trì** để quyết định tạo kiểu mới hay giữ primitive. Tránh chữa code smell bằng một kiểu trừu tượng hóa gây coupling và công việc chuyển đổi không cần thiết.
