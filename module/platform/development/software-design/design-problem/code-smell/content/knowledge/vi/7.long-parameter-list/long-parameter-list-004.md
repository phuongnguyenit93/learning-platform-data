# Phân biệt dữ liệu đầu vào cần thiết với trạng thái có thể suy ra

Một hàm nhận nhiều tham số thường buộc người gọi phải nhớ thứ tự, ý nghĩa và mối quan hệ giữa các giá trị. Đây là tín hiệu của **Long Parameter List**. Nhưng không phải cách giải quyết nào cũng là gom tất cả tham số vào một object: đôi khi hàm đang nhận đồng thời **dữ liệu gốc** và những **giá trị có thể tính từ dữ liệu ấy**, khiến người gọi phải duy trì nhiều phiên bản của cùng một sự thật.

Bài học thuộc chương **Danh sách tham số dài** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu module là nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, dùng ngữ cảnh, test và chỉ số để tìm rủi ro về trách nhiệm và khả năng bảo trì, rồi chọn kỹ thuật refactoring phù hợp. Riêng với danh sách tham số dài, câu hỏi quan trọng nhất trong bài này là:

> **Giá trị nào người gọi thực sự phải cung cấp vì nó độc lập và có ý nghĩa nghiệp vụ; giá trị nào hàm có thể suy ra một cách đáng tin cậy từ thông tin đã có?**

Câu trả lời đòi hỏi xác định nguồn chân lý, thời điểm áp dụng quy tắc, phạm vi trách nhiệm và chi phí tính toán. Một giá trị *có vẻ* suy ra được đôi khi vẫn phải được truyền rõ ràng vì nó đại diện cho một quyết định đã chốt trong quá khứ.

## 1. Long Parameter List báo hiệu điều gì?

Xét một lời gọi:

~~~ts
createQuote(
  "q-24",
  items,
  "vip",
  true,
  10_000,
  1_000,
  1_299,
  10_299
);
~~~

Người đọc khó biết hai số \`1_000\` và \`1_299\` đại diện cho điều gì, hoặc tại sao cần đưa cả tổng trước giảm giá, giảm giá và số tiền cuối cùng. Người gọi có thể vô tình đảo vị trí hai số cùng kiểu \`number\` mà TypeScript vẫn chấp nhận.

Danh sách tham số dài có thể dẫn tới:

- **Khó đọc ở điểm gọi:** phải mở định nghĩa hàm mới hiểu từng giá trị.
- **Khó bảo đảm tính nhất quán:** nhiều tham số mô tả cùng một thực thể nhưng có thể mâu thuẫn nhau.
- **Khó mở rộng:** thêm một tham số có thể buộc sửa nhiều caller và test.
- **Khó phân định trách nhiệm:** caller phải biết quá nhiều bước tính toán nội bộ của callee.
- **Dễ có các kiểu dữ liệu yếu:** nhiều \`string\`, \`number\`, \`boolean\` liền nhau mà không diễn đạt ý nghĩa.

Tuy nhiên, **số tham số không phải tiêu chuẩn tuyệt đối**. Một hàm toán học nhận sáu đại lượng độc lập, có tên và hợp đồng rõ, có thể hoàn toàn phù hợp. Ngược lại, hàm chỉ nhận hai tham số kiểu \`any\` và \`options: Record<string, unknown>\` có thể khó hiểu hơn nhiều.

| Dấu hiệu quan sát | Giả thuyết cần kiểm tra | Hướng giải quyết có thể phù hợp |
| --- | --- | --- |
| Nhiều giá trị cùng mô tả một đơn hàng | Hàm đang truyền cả dữ liệu gốc lẫn kết quả tính từ nó | Tính giá trị dẫn xuất tại nơi sở hữu quy tắc, sau khi kiểm chứng ngữ nghĩa |
| Nhiều tham số thường được lấy từ cùng một đối tượng | Caller đang tháo rời một cấu trúc tự nhiên | **Preserve Whole Object** khi phù hợp ranh giới phụ thuộc |
| Một nhóm tham số luôn đi cùng và có ý nghĩa chung | Thiếu khái niệm miền nghiệp vụ rõ ràng | **Introduce Parameter Object** có tên và bất biến phù hợp |
| Nhiều cờ boolean và mã chế độ | Hàm chứa nhiều hành vi khác nhau hoặc hợp đồng mơ hồ | Làm rõ intent bằng kiểu, tách trường hợp sử dụng hoặc chiến lược thực sự cần thiết |
| Hàm phải truy vấn nhiều dịch vụ chỉ vì giảm số tham số | Phụ thuộc bị che giấu | Giữ phụ thuộc rõ qua injection hoặc dữ liệu snapshot |

## 2. Ba nhóm dữ liệu cần phân biệt

### 2.1. Dữ liệu đầu vào độc lập và cần thiết

Đây là những giá trị **không thể được xác định duy nhất từ các đầu vào còn lại** theo hợp đồng hiện tại. Người gọi hoặc một ranh giới được chỉ định phải cung cấp chúng.

Ví dụ khi tạo báo giá hiện hành:

- Danh sách sản phẩm, đơn giá và số lượng của giỏ hàng.
- Hạng thành viên đã được xác nhận cho lần báo giá.
- Lựa chọn giao nhanh của khách hàng.
- Định danh báo giá do hệ thống cấp.
- Loại tiền hoặc vùng chính sách nếu ứng dụng hỗ trợ nhiều loại và không thể suy ra từ dữ liệu giỏ hàng.

Những giá trị này có thể được **gom thành object có nghĩa**, nhưng vẫn là đầu vào thực sự. Gom \`tier\` vào \`QuoteRequest\` không khiến \`tier\` biến thành giá trị có thể tính được.

### 2.2. Trạng thái hoặc giá trị dẫn xuất

Đây là dữ liệu có thể xác định bằng một quy tắc đã biết từ thông tin đang có:

- \`itemCount = sum(quantity)\` từ các dòng hàng;
- \`subtotalCents = sum(unitPriceCents * quantity)\`;
- \`discountCents\` từ tổng trước giảm giá và chính sách giảm đã xác định;
- \`expeditedFeeCents\` từ lựa chọn giao nhanh **nếu phí cố định và không phụ thuộc dữ kiện khác**;
- \`payableCents = subtotalCents - discountCents + expeditedFeeCents\`.

Nếu hàm đã nhận đủ dữ liệu và **sở hữu đúng quy tắc**, truyền thêm tất cả các giá trị tính toán này có thể tạo **nhiều nguồn chân lý**: người gọi có thể gửi \`subtotalCents = 10_000\` nhưng \`payableCents = 8_000\` dù chính sách chỉ giảm 10%.

Giá trị dẫn xuất không nhất thiết luôn rẻ để tính. Nó có thể được **cache**, lưu trong một object snapshot hoặc tính ở tầng khác vì hiệu năng. Khi đó, hợp đồng phải nói rõ giá trị nào là authoritative và cách tránh trạng thái cũ.

### 2.3. Giá trị đã chốt theo thời điểm và bối cảnh

Một khoản giảm giá trên **hóa đơn đã phát hành** khác với khoản giảm giá trong **báo giá hiện hành**. Hóa đơn phải phản ánh chính sách đã áp dụng khi giao dịch, dù chính sách hôm nay đã thay đổi.

Ví dụ:

- Số tiền đã thanh toán không nên tính lại bằng chính sách giảm giá hiện tại.
- Tỷ giá đã khóa lúc đặt hàng có thể phải lưu dù hôm nay tra được tỷ giá mới.
- Thuế suất hoặc mã khuyến mại theo phiên bản chính sách có thể phải lưu phục vụ kiểm toán.
- Địa chỉ giao hàng đã chốt không nên tự thay bằng địa chỉ hồ sơ khách hàng hiện tại.

Những dữ liệu này **có thể đã từng được tính ra**, nhưng với hợp đồng lịch sử chúng trở thành **dữ kiện độc lập của bản ghi đã chốt**. Không nên loại bỏ chúng khỏi API chỉ vì có thể chạy lại một công thức tương tự.

| Loại giá trị | Ví dụ | Có nên truyền? | Điều phải kiểm chứng |
| --- | --- | --- | --- |
| Dữ liệu gốc | Giỏ hàng, lựa chọn giao nhanh | Thường cần ở ranh giới báo giá | Có đúng là lựa chọn của người dùng và thuộc thời điểm hiện tại không? |
| Dẫn xuất thuần, rẻ | Tổng số lượng từ các dòng hàng | Thường nên tính trong nơi sở hữu | Có cùng cách định nghĩa "số lượng" ở mọi caller không? |
| Dẫn xuất từ quy tắc chính sách | Mức giảm tiền cho khách VIP | Có thể tính nếu đã có **đúng phiên bản chính sách** | Chính sách lấy từ đâu và có ổn định trong một lần tính không? |
| Dẫn xuất từ dịch vụ bên ngoài | Phí giao hàng phụ thuộc báo giá hãng vận chuyển | Có thể cần truyền một **shipping quote** đã lấy trước | Thời hạn hiệu lực, nhà cung cấp, tiền tệ và điều kiện báo giá là gì? |
| Snapshot lịch sử | Số tiền hóa đơn đã phát hành | Thường phải lưu/truyền để bảo toàn lịch sử | Có cam kết bất biến, quyền kiểm toán và chính sách hoàn tiền không? |
| Cache tính toán | Tổng giỏ hàng đã lưu để tối ưu | Tùy hợp đồng nhất quán và hiệu năng | Ai cập nhật cache, khi nào invalidation, có kiểm tra freshness không? |

## 3. Nguồn chân lý: tiêu chí để loại bỏ tham số thừa

Giả sử \`total\` và \`lines\` được truyền cùng nhau. Cần xác định **nguồn chân lý**:

1. Nếu \`lines\` là dữ liệu đầu vào và tổng phải luôn bằng tổng các dòng, \`total\` là dẫn xuất.
2. Nếu \`total\` là số tiền cuối cùng đã chốt từ cổng thanh toán, còn \`lines\` dùng để hiển thị, \`total\` có thể là dữ liệu authoritative của giao dịch.
3. Nếu \`total\` là kết quả tính đắt đỏ được cache, việc tính lại có thể gây chi phí lớn; phải quy định cách cache được cập nhật.
4. Nếu \`total\` đến từ hệ thống bên ngoài, có thể cần tin vào giá trị đã xác thực thay vì tự áp dụng một quy tắc khác.

**Một giá trị có thể suy ra về mặt toán học chưa chắc có thể suy ra về mặt hợp đồng.** Để loại bỏ tham số, cần đồng thời chứng minh:

- Các đầu vào còn lại **đủ thông tin**;
- Quy tắc tính toán **được xác định đúng phiên bản và thời điểm**;
- Thành phần nhận dữ liệu là **nơi phù hợp để sở hữu phép tính**;
- Việc tính lại **không làm thay đổi hành vi quan sát được** và không gây chi phí quá mức.

Nếu một điều kiện chưa rõ, đừng vội xóa tham số.

## 4. Ví dụ xuyên suốt: hàm tạo báo giá nhận quá nhiều giá trị

Giả sử một ứng dụng chỉ có một loại tiền tệ, lưu tiền bằng đơn vị nhỏ nhất (cent), và dùng quy tắc báo giá hiện hành:

- Khách \`vip\` giảm 10% phần tổng hàng; khách \`standard\` không giảm.
- Giao nhanh cộng thêm 1.299 cent.
- Phần giảm giá được làm tròn đến cent gần nhất theo \`Math.round\`.
- Các dòng hàng đã qua kiểm tra, đơn giá và số lượng là số nguyên không âm; phép tính luôn nằm trong giới hạn số nguyên an toàn của JavaScript.

Đây là ví dụ có chủ đích để làm rõ phân loại tham số, **không phải đặc tả đầy đủ của một hệ thống thanh toán thật**.

### 4.1. Trước: dữ liệu gốc và dữ liệu dẫn xuất bị trộn lẫn

~~~ts
type Tier = "standard" | "vip";
type QuoteLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

type Quote = {
  quoteId: string;
  tier: Tier;
  expedited: boolean;
  itemCount: number;
  subtotalCents: number;
  discountCents: number;
  expeditedFeeCents: number;
  payableCents: number;
};

function assembleQuote(
  quoteId: string,
  lines: readonly QuoteLine[],
  tier: Tier,
  expedited: boolean,
  subtotalCents: number,
  discountCents: number,
  expeditedFeeCents: number,
  payableCents: number
): Quote {
  return {
    quoteId,
    tier,
    expedited,
    itemCount: lines.reduce(
      (count, line) => count + line.quantity, 0
    ),
    subtotalCents,
    discountCents,
    expeditedFeeCents,
    payableCents,
  };
}
~~~

Hàm đang nhận **tám tham số**, trong đó một số có thể được tính từ các tham số khác. Chữ ký không nói rõ giá trị nào thuộc về người gọi và giá trị nào phải nhất quán với nhau. Người gọi có thể vô tình truyền \`payableCents\` không khớp với \`subtotalCents - discountCents + expeditedFeeCents\`; hàm vẫn chấp nhận.

Phân loại các tham số trong **bối cảnh báo giá hiện hành**:

| Tham số | Phân loại | Vì sao |
| --- | --- | --- |
| \`quoteId\` | Đầu vào độc lập | Định danh báo giá được cấp bên ngoài phép tính |
| \`lines\` | Đầu vào độc lập | Danh sách giá và số lượng được chọn |
| \`tier\` | Đầu vào độc lập trong ví dụ | Hạng thành viên đã được xác nhận; không tự suy ra từ giỏ hàng |
| \`expedited\` | Đầu vào độc lập | Quyết định về hình thức giao hàng |
| \`subtotalCents\` | Dẫn xuất | Tổng thành tiền từng dòng |
| \`discountCents\` | Dẫn xuất nếu chính sách đã biết | Tính từ tổng và hạng thành viên |
| \`expeditedFeeCents\` | Dẫn xuất trong ví dụ phí cố định | Tính từ lựa chọn \`expedited\` |
| \`payableCents\` | Dẫn xuất | Bằng tổng hàng trừ giảm giá cộng phí |

Trong sản phẩm thật, \`tier\` có thể phụ thuộc tài khoản tại thời điểm xác nhận, còn phí giao hàng có thể do dịch vụ bên thứ ba báo giá. **Không thay \`tier\` hay \`expeditedFeeCents\` bằng phép suy diễn khác khi chưa rõ hợp đồng**.

### 4.2. Bước refactoring thứ nhất: nhóm tham số mà **chưa đổi nghĩa**

Nếu cần giảm nguy cơ đảo thứ tự tham số trong quá trình chuyển đổi, trước tiên dùng **Introduce Parameter Object**:

~~~ts
type QuoteAssemblyInput = {
  quoteId: string;
  lines: readonly QuoteLine[];
  tier: Tier;
  expedited: boolean;
  subtotalCents: number;
  discountCents: number;
  expeditedFeeCents: number;
  payableCents: number;
};

function assembleQuote(input: QuoteAssemblyInput): Quote {
  return {
    quoteId: input.quoteId,
    tier: input.tier,
    expedited: input.expedited,
    itemCount: input.lines.reduce(
      (count, line) => count + line.quantity, 0
    ),
    subtotalCents: input.subtotalCents,
    discountCents: input.discountCents,
    expeditedFeeCents: input.expeditedFeeCents,
    payableCents: input.payableCents,
  };
}
~~~

Ở bước này, **kết quả vẫn lấy từ đúng các tham số như trước**. Thứ tự gọi bớt nguy hiểm và tên trường rõ hơn, nhưng vấn đề **nhiều nguồn chân lý vẫn còn nguyên**: \`input.payableCents\` có thể mâu thuẫn với các trường khác.

Vì vậy, **đổi tám tham số thành một object không đồng nghĩa đã loại bỏ Long Parameter List ở cấp thiết kế**. Chúng ta mới cải thiện cách biểu diễn API. Đây là bước thích hợp để chuyển dần các caller hoặc bảo toàn hợp đồng cũ khi chưa thể xác nhận quy tắc tính giá.

### 4.3. Bước thứ hai: loại bỏ những tham số thực sự suy ra được

Sau khi **xác nhận nghiệp vụ** rằng cả bốn giá trị tiền đều được tính từ \`lines\`, \`tier\`, \`expedited\` theo chính sách hiện hành, có thể chuyển trách nhiệm tính toán về nơi tạo báo giá.

~~~ts
export type Tier = "standard" | "vip";

export type QuoteLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

export type QuoteRequest = Readonly<{
  quoteId: string;
  lines: readonly QuoteLine[];
  tier: Tier;
  expedited: boolean;
}>;

export type Quote = {
  quoteId: string;
  tier: Tier;
  expedited: boolean;
  itemCount: number;
  subtotalCents: number;
  discountCents: number;
  expeditedFeeCents: number;
  payableCents: number;
};

const VIP_DISCOUNT_BPS = 1_000;
const EXPEDITED_FEE_CENTS = 1_299;
const BASIS_POINTS_PER_WHOLE = 10_000;

export function createCurrentQuote(input: QuoteRequest): Quote {
  let itemCount = 0;
  let subtotalCents = 0;

  for (const line of input.lines) {
    itemCount += line.quantity;
    subtotalCents += line.unitPriceCents * line.quantity;
  }

  const discountBps = input.tier === "vip"
    ? VIP_DISCOUNT_BPS
    : 0;
  const discountCents = Math.round(
    subtotalCents * discountBps / BASIS_POINTS_PER_WHOLE
  );
  const expeditedFeeCents = input.expedited
    ? EXPEDITED_FEE_CENTS
    : 0;
  const payableCents =
    subtotalCents - discountCents + expeditedFeeCents;

  return {
    quoteId: input.quoteId,
    tier: input.tier,
    expedited: input.expedited,
    itemCount,
    subtotalCents,
    discountCents,
    expeditedFeeCents,
    payableCents,
  };
}
~~~

Lời gọi sau khi thay đổi:

~~~ts
const quote = createCurrentQuote({
  quoteId: "q-24",
  lines: [{ unitPriceCents: 5_000, quantity: 2 }],
  tier: "vip",
  expedited: true,
});
// subtotalCents = 10_000
// discountCents = 1_000
// expeditedFeeCents = 1_299
// payableCents = 10_299
~~~

**Bước hai cần được xem là một thay đổi hợp đồng cần kiểm chứng kỹ**, vì trước đây caller có thể truyền số tiền tự tính hoặc giá trị đã chốt. Nếu người gọi đang gửi kết quả từ một quy tắc khác, hàm mới có thể thay đổi hành vi. Chỉ kết luận đây là refactoring bảo toàn hành vi khi đã chứng minh các caller hợp lệ luôn tính đúng cùng một chính sách và cùng quy tắc làm tròn. Nếu phát hiện trường hợp khác, hãy giữ hoặc tách hợp đồng riêng cho chúng.

### 4.4. Lợi ích thực sự của bước hai

- Caller không phải biết tỷ lệ VIP hoặc công thức phí để tạo báo giá.
- Hạn chế trường hợp truyền số tiền mâu thuẫn giữa các tham số.
- Chính sách giá có một nơi sở hữu rõ ràng để thay đổi.
- Test phép tính tập trung vào đầu vào nghiệp vụ thay vì tổ hợp giá trị dẫn xuất không nhất quán.
- Khi tỷ lệ VIP thay đổi, các caller không cần sửa công thức tính riêng.

Lợi ích không đơn giản là "hàm giờ chỉ có một tham số". Bên trong \`QuoteRequest\` vẫn có **bốn thông tin gốc**, và cả bốn đều cần thiết trong bối cảnh này. Thiết kế tốt là **có đúng các đầu vào cần thiết**.

## 5. Kiểm chứng bằng test và các bất biến

Test tốt cần phân biệt:

1. **Hành vi trước khi refactor:** hàm cũ nhận những giá trị nào, đầu ra như thế nào, có chấp nhận sự không nhất quán không?
2. **Hợp đồng đã xác nhận:** báo giá hiện hành luôn được tính theo quy tắc nào, làm tròn ra sao, có phụ thuộc thời điểm không?
3. **Hành vi sau thay đổi:** dữ liệu dẫn xuất có nhất quán và đạt đủ các trường hợp biên không?

Với phiên bản \`createCurrentQuote\` trong \`quote.ts\`, ví dụ Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import { createCurrentQuote } from "./quote";

describe("bao gia hien hanh", () => {
  it("tinh VIP va giao nhanh tu du lieu dau vao", () => {
    const quote = createCurrentQuote({
      quoteId: "q-24",
      lines: [{ unitPriceCents: 5_000, quantity: 2 }],
      tier: "vip",
      expedited: true,
    });
    expect(quote).toEqual({
      quoteId: "q-24",
      tier: "vip",
      expedited: true,
      itemCount: 2,
      subtotalCents: 10_000,
      discountCents: 1_000,
      expeditedFeeCents: 1_299,
      payableCents: 10_299,
    });
  });

  it("khong giam gia cho khach standard", () => {
    const quote = createCurrentQuote({
      quoteId: "q-25",
      lines: [{ unitPriceCents: 2_500, quantity: 2 }],
      tier: "standard",
      expedited: false,
    });
    expect(quote.subtotalCents).toBe(5_000);
    expect(quote.discountCents).toBe(0);
    expect(quote.expeditedFeeCents).toBe(0);
    expect(quote.payableCents).toBe(5_000);
  });

  it("lam tron phan giam gia den cent", () => {
    const quote = createCurrentQuote({
      quoteId: "q-26",
      lines: [{ unitPriceCents: 105, quantity: 1 }],
      tier: "vip",
      expedited: false,
    });
    expect(quote.discountCents).toBe(11);
    expect(quote.payableCents).toBe(94);
  });

  it("gio hang rong cho tong bang 0", () => {
    const quote = createCurrentQuote({
      quoteId: "q-27",
      lines: [],
      tier: "standard",
      expedited: false,
    });
    expect(quote.itemCount).toBe(0);
    expect(quote.subtotalCents).toBe(0);
    expect(quote.payableCents).toBe(0);
  });
});
~~~

Trong hệ thống thật, cần bổ sung kiểm tra dữ liệu không hợp lệ ở ranh giới, độ chính xác tiền tệ, số lượng quá lớn, loại tiền, áp dụng khuyến mại kết hợp, hoàn tiền và tích hợp với hệ thống lưu trữ/thanh toán. Test ở trên chỉ mô tả hợp đồng *minh họa* đã nêu.

### 5.1. Bất biến cần giữ

Với chính sách báo giá đã xác định:

~~~text
itemCount = tổng quantity của từng dòng
subtotalCents = tổng (unitPriceCents × quantity)
discountCents = round(subtotalCents × discountBps / 10_000)
expeditedFeeCents = expedited ? 1_299 : 0
payableCents = subtotalCents - discountCents + expeditedFeeCents
~~~

Những bất biến này làm lộ được sự khác nhau giữa **truyền thông tin gốc** và **truyền nhiều bản sao của một phép tính**. Nếu thiết kế thật dùng phép làm tròn ở từng dòng hàng thay vì trên tổng, phải dùng đúng quy tắc đó; thay đổi vị trí làm tròn là thay đổi ngữ nghĩa, dù công thức trông tương đương.

### 5.2. Test mối quan hệ, không chỉ một ví dụ cụ thể

Ngoài các giá trị kỳ vọng, có thể kiểm tra thuộc tính:

~~~ts
const request = {
  quoteId: "q-property",
  lines: [
    { unitPriceCents: 125, quantity: 2 },
    { unitPriceCents: 340, quantity: 1 },
  ],
  tier: "vip",
  expedited: false,
} as const;

const result = createCurrentQuote(request);
const recomputed =
  result.subtotalCents -
  result.discountCents +
  result.expeditedFeeCents;
expect(result.payableCents).toBe(recomputed);
~~~

Đoạn kiểm tra này chứng minh sự nhất quán của các trường trong kết quả, nhưng **chưa chứng minh** công thức giảm giá đúng nghiệp vụ: nếu cả \`discountCents\` và \`payableCents\` cùng tính sai theo một quy tắc, thuộc tính vẫn đạt. Vì vậy, cần cả test kỳ vọng độc lập, ca biên và review chính sách.

## 6. Các tình huống không được tự suy ra

### 6.1. Hóa đơn lịch sử phải lưu snapshot

Không nên thay API đọc hóa đơn bằng lời gọi \`createCurrentQuote\` dựa trên dòng hàng cũ:

~~~ts
type IssuedInvoice = Readonly<{
  invoiceId: string;
  issuedAt: string;
  currency: string;
  chargedCents: number;
  appliedDiscountCents: number;
  pricingPolicyVersion: string;
}>;

function showIssuedAmount(invoice: IssuedInvoice): string {
  return invoice.currency + " " + invoice.chargedCents;
}
~~~

\`chargedCents\` và \`appliedDiscountCents\` ở đây là các giá trị **đã chốt theo thời điểm phát hành**. Chúng được lưu phục vụ hiển thị, đối soát hoặc kiểm toán. Không có nghĩa có thể dùng phép tính theo \`pricingPolicyVersion\` để tái hiện **mọi** kết quả cũ: còn có dữ liệu đầu vào, phí bên ngoài, cách làm tròn và ngoại lệ cần lưu giữ. Ví dụ \`showIssuedAmount\` chỉ minh họa việc đọc snapshot, chưa làm định dạng tiền tệ theo chuẩn ngôn ngữ/vùng.

### 6.2. Tính từ trạng thái toàn cục có thể tạo phụ thuộc ẩn

Ví dụ đáng ngờ:

~~~ts
function calculatePrice(lines: readonly QuoteLine[]): number {
  const tier = CurrentSession.user.tier;
  const rate = GlobalSettings.discountRate;
  // ... tính giá từ tier và rate
  return 0; // placeholder minh họa, không phải triển khai
}
~~~

Hàm trông chỉ có một tham số nhưng phụ thuộc **phiên đăng nhập** và **cấu hình toàn cục**. Test phải dựng môi trường; kết quả có thể đổi theo thời điểm; người gọi không thấy đầu vào nào thực sự quyết định giá.

Thiết kế tốt hơn thường truyền **bối cảnh cần thiết** hoặc inject một thành phần cung cấp chính sách có hợp đồng rõ:

~~~ts
type PricePolicy = Readonly<{
  version: string;
  discountBps: number;
}>;

type PriceRequest = Readonly<{
  lines: readonly QuoteLine[];
  policy: PricePolicy;
}>;

function calculateDiscountCents(input: PriceRequest): number {
  const subtotal = input.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  return Math.round(
    subtotal * input.policy.discountBps / 10_000
  );
}
~~~

Ở đây, thêm \`policy\` làm đầu vào **rõ ràng hơn**. Không nên cố xóa tham số bằng cách thay nó bằng phép truy cập biến toàn cục. Nếu policy được lấy từ kho cấu hình hoặc dịch vụ, có thể lấy **một snapshot đã xác thực ở ranh giới use case** rồi truyền vào phần tính toán thuần.

### 6.3. Giá trị dẫn xuất có thể đắt hoặc cần nhất quán theo giao dịch

Một danh sách hàng nghìn phần tử có thể có tổng được cache; một phí vận chuyển có thể là kết quả gọi dịch vụ ngoài; một dự báo rủi ro có thể cần thuật toán đắt. Tính lại trong mọi hàm chỉ để giảm tham số có thể làm chậm hệ thống hoặc tạo ra kết quả khác trong cùng giao dịch.

Các lựa chọn hợp lý gồm:

- Truyền một **value object/snapshot** có ý nghĩa và trạng thái hiệu lực rõ.
- Tính một lần ở tầng sở hữu và truyền kết quả qua những bước cần dùng.
- Cache với chiến lược invalidation và quy tắc nhất quán được xác định.
- Đo thời gian/CPU/bộ nhớ trước khi quyết định tính lại trong hot path.

Việc truyền một giá trị tính sẵn **không tự động là smell**; vấn đề là liệu nó có được định nghĩa rõ là đầu vào độc lập, một snapshot hợp lệ hay bản sao khó đồng bộ.

## 7. Chọn kỹ thuật refactoring theo nguyên nhân

| Kỹ thuật | Khi nào phù hợp | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **Introduce Parameter Object** | Có nhóm tham số cùng diễn đạt một khái niệm như \`PricePolicy\`, \`DateRange\` hoặc \`QuoteRequest\` | Chỉ giấu danh sách dài trong một object, có thể hình thành "god object" |
| **Preserve Whole Object** | Caller đang tách nhiều thuộc tính của một object có sẵn để truyền xuống | Làm callee phụ thuộc vào model lớn hoặc tầng hạ tầng không cần thiết |
| **Replace Parameter with Query** | Callee có thể lấy giá trị từ trạng thái đã sở hữu và việc tra cứu rẻ, ổn định, không tạo phụ thuộc ẩn | Query có tác dụng phụ, thay đổi theo thời gian hoặc tạo lỗi N+1 |
| **Extract Function / Move Method** | Nhiều tham số xuất hiện vì logic đang đặt sai trách nhiệm | Chuyển phương thức có thể làm đổi quyền truy cập, thứ tự I/O hoặc tạo vòng phụ thuộc |
| **Separate Query from Modifier** | Hàm vừa tính vừa thay đổi trạng thái, khiến người gọi phải truyền cờ và trạng thái bổ sung | Cần giữ hợp đồng về tác dụng phụ và thời điểm áp dụng |
| **Thay boolean bằng intent/type rõ** | Nhiều cờ bật/tắt các chế độ độc lập, người gọi không hiểu \`true, false\` | Không tạo enum/strategy phức tạp khi chỉ có một biến thể thực |
| **Giữ dữ liệu snapshot trong hợp đồng** | Kết quả đã chốt, dữ liệu bên ngoài hoặc cache có chính sách hiệu lực | Không suy lại bằng chính sách hiện hành hoặc bỏ qua nguồn chân lý |

Trong một số trường hợp, truyền object với vài trường tường minh là đủ. Không phải cứ thấy Long Parameter List thì phải tạo builder, factory, interface hoặc class kế thừa.

### 7.1. Chọn giữa Preserve Whole Object và object đầu vào riêng

Giả sử cần địa chỉ giao:

~~~ts
type CustomerProfile = {
  id: string;
  fullName: string;
  email: string;
  defaultAddress: {
    city: string;
    postalCode: string;
  };
  loyaltyTier: "standard" | "vip";
};

function calculateDeliveryZone(
  city: string,
  postalCode: string
): string {
  return city + ":" + postalCode;
}
~~~

Một lựa chọn là nhận cả \`CustomerProfile\`, nhưng như vậy hàm tính vùng giao hàng phải biết cấu trúc profile, mặc dù chỉ cần địa chỉ. Với một ranh giới ổn định, nhận \`DeliveryAddress\` nhỏ và có nghĩa thường tốt hơn:

~~~ts
type DeliveryAddress = Readonly<{
  city: string;
  postalCode: string;
}>;

function calculateDeliveryZone(
  address: DeliveryAddress
): string {
  return address.city + ":" + address.postalCode;
}
~~~

\`Preserve Whole Object\` có ý nghĩa khi **bản thân toàn bộ object là khái niệm phù hợp** cho trách nhiệm hiện tại, không phải khi chỉ muốn giảm số tham số trên chữ ký. Tránh để tầng miền nghiệp vụ phụ thuộc cả \`HttpRequest\`, \`ORMEntity\` hoặc \`UserSession\` chỉ để lấy hai trường.

### 7.2. Đổi nhiều boolean thành intent rõ

Lời gọi \`sendNotice(user, true, false, true)\` khó đọc vì các cờ không mô tả mục đích. Có thể cân nhắc kiểu:

~~~ts
type NoticeRequest = Readonly<{
  recipientId: string;
  channel: "email" | "sms";
  urgency: "normal" | "urgent";
  includeAttachment: boolean;
}>;

function sendNotice(input: NoticeRequest): Promise<void> {
  // Logic gửi thật thuộc implementation tương ứng.
  return Promise.resolve();
}
~~~

Đây chỉ là cách mô tả đầu vào, **chưa chứng minh** cả ba lựa chọn đều thuộc một trách nhiệm. Nếu các cờ tạo ra những quy trình nghiệp vụ khác hẳn nhau, tách use case có thể tốt hơn một hàm chung với hàng loạt nhánh.

## 8. Quy trình quyết định: giá trị nào cần truyền?

~~~mermaid
flowchart TD
    A["Danh sách tham số dài"] --> B["Đặt tên và phân loại từng giá trị"]
    B --> C{"Có thể xác định duy nhất từ dữ liệu đã có?"}
    C -- "Không" --> D["Giữ làm đầu vào độc lập hoặc nhóm theo miền nghiệp vụ"]
    C -- "Có vẻ có" --> E["Kiểm tra nguồn chân lý và phiên bản chính sách"]
    E --> F{"Là snapshot lịch sử hoặc kết quả ngoại bộ đã chốt?"}
    F -- "Có" --> G["Giữ snapshot với hợp đồng hiệu lực rõ"]
    F -- "Không" --> H{"Callee có sở hữu quy tắc và tính toán an toàn, hợp lý?"}
    H -- "Không" --> I["Đặt phép tính ở đúng tầng hoặc truyền value object rõ"]
    H -- "Có" --> J["Bổ sung test, chuyển phép tính về một nguồn chân lý"]
    D --> K["Đánh giá API, coupling và chi phí sử dụng"]
    G --> K
    I --> K
    J --> K
    K --> L["Kiểm tra caller, hành vi và hiệu năng sau refactor"]
~~~

Có thể dùng sáu bước thực hành:

**Bước 1 — Vẽ sơ đồ dữ liệu.** Với từng tham số, ghi nó đến từ đâu: nhập người dùng, kho dữ liệu, policy, một phép tính khác, cache hoặc dịch vụ ngoài. Chỉ rõ **ai sở hữu và ai chịu trách nhiệm xác thực**.

**Bước 2 — Phân loại theo hợp đồng.** Đặt nhãn "độc lập", "dẫn xuất", "snapshot đã chốt", "bối cảnh chính sách" hoặc "cache". Ghi rõ thời điểm dữ liệu có hiệu lực và loại tiền/đơn vị đo nếu liên quan.

**Bước 3 — Đọc caller và các trường hợp không nhất quán.** Các caller có tự tính \`total\` theo nhiều công thức không? Có caller gửi giá trị bất thường mà hệ thống cố ý chấp nhận không? Có bản ghi cũ buộc giữ không?

**Bước 4 — Bổ sung test và xác định bất biến.** Test kết quả, làm tròn, lỗi, dữ liệu lịch sử, tác dụng phụ. Với API công khai, xem xét test tương thích và kế hoạch di chuyển.

**Bước 5 — Thay đổi nhỏ theo trách nhiệm.** Có thể đổi danh sách positional thành object trước; sau đó đưa phép tính thực sự chung về nơi sở hữu, loại bỏ các giá trị dẫn xuất không còn cần thiết. Không trộn với việc đổi chính sách.

**Bước 6 — Đánh giá kết quả từ góc nhìn caller.** Các lời gọi có rõ hơn, ít khả năng tạo dữ liệu mâu thuẫn hơn, dễ test hơn và ít phải sửa dây chuyền hơn không? Có xuất hiện truy vấn ẩn, cache stale hoặc tính toán lặp tốn kém không?

## 9. Dấu hiệu Long Parameter List liên quan đến code smell khác

| Dấu hiệu đi kèm | Liên hệ thiết kế | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Long Method** | Hàm nhận nhiều trạng thái trung gian của các bước đang trộn trong một quy trình | Có thể chia quy trình thành các phép tính có mục đích rõ không? |
| **Large Class** | Một lớp truyền hàng loạt trường cho nhiều phương thức vì đang ôm nhiều vai trò | Những trường nào thực sự thuộc cùng bất biến và trách nhiệm? |
| **Duplicate Code** | Nhiều caller tự tính lại \`total\`, \`discount\` trước khi gọi hàm | Quy tắc có thực sự chung về ngữ nghĩa và nên có một nguồn chân lý không? |
| **Feature Envy** | Caller phải đọc 10 thuộc tính của một đối tượng rồi chuyển cho hàm khác | Hành vi có nên đặt gần dữ liệu nó sở hữu, hay chỉ cần một value object? |
| **Shotgun Surgery** | Thêm một trường vào API khiến phải sửa hàng chục caller | API có lộ quá nhiều chi tiết nội bộ hoặc thiếu ranh giới phù hợp không? |

Không nên xem "giảm số tham số" là mục tiêu độc lập. Nếu chuyển toàn bộ tham số vào một object \`context\` dùng chung cho mọi tính năng, vấn đề về trách nhiệm có thể chuyển thành **Large Class/God Object**. Nếu để hàm tự đọc nhiều thuộc tính từ đối tượng của tầng khác, có thể tăng **Feature Envy**. Nếu thay signature bắt buộc sửa mọi consumer cùng lúc, có thể phát sinh **Shotgun Surgery**.

## 10. Đánh giá bằng ngữ cảnh, test và chỉ số

Các công cụ có thể cảnh báo khi số tham số vượt ngưỡng, nhưng ngưỡng này là heuristic. Hãy kết hợp:

| Bằng chứng | Giúp đánh giá | Giới hạn |
| --- | --- | --- |
| **Số tham số, kiểu và thứ tự** | Các lời gọi có khó đọc, dễ hoán đổi giá trị hoặc thêm trường không? | Không phân biệt được tham số độc lập hợp lệ với tham số thừa |
| **Số caller và mức lan truyền khi đổi API** | Việc thêm tham số tạo bao nhiêu điểm sửa, rủi ro tương thích ra sao? | Nhiều caller không đồng nghĩa API thiết kế sai nếu hợp đồng ổn định |
| **Nguồn gốc và quan hệ dữ liệu** | Có các trường luôn được tính từ cùng nguồn gốc không? | Cần hiểu policy, snapshot lịch sử và đồng bộ thời gian |
| **Lịch sử lỗi/PR** | Đã từng truyền sai thứ tự, gửi tổng không khớp, tính sai ở một caller không? | Một vài lỗi có thể do yêu cầu thay đổi, không chỉ chữ ký hàm |
| **Characterization/contract tests** | Thay đổi signature và nguồn tính có giữ hành vi đã cam kết không? | Test cũ có thể đang mô tả hành vi lỗi; cần xác nhận nghiệp vụ |
| **Profiler, benchmark, telemetry** | Loại bỏ cache hoặc tính lại có làm chậm hot path không? | Một lần đo không đủ; cần tải đại diện và môi trường tương đương |

Một thay đổi có giá trị nếu **người gọi cần biết ít chi tiết hơn**, dữ liệu ít mâu thuẫn hơn và trách nhiệm tính toán rõ hơn. Tên object đẹp hay số tham số giảm không đủ chứng minh điều đó.

## 11. Tình huống luyện tập

### Tình huống A — Mã hóa ảnh với sáu tham số độc lập

Một hàm \`encodeImage(pixels, width, height, colorSpace, quality, outputFormat)\` có sáu tham số. \`width\` và \`height\` có thể suy ra nếu \`pixels\` là một đối tượng ảnh đầy đủ, nhưng nếu \`pixels\` chỉ là một byte buffer thì không thể xác định kích thước ảnh một cách đáng tin cậy.

**Hướng phân tích:** xác định \`pixels\` là raw bytes hay một đối tượng có metadata; các lựa chọn \`quality\` và \`outputFormat\` là đầu vào độc lập. Có thể tạo \`ImageFrame\` hoặc \`EncodingOptions\` để diễn đạt hợp đồng rõ hơn, nhưng không loại bỏ \`width\`/\`height\` khi chưa có đủ thông tin.

### Tình huống B — Hàm gửi email nhận cả \`userId\` và \`email\`

Một hàm nhận \`sendReminder(userId, email, locale, message)\`. Có người đề nghị xóa \`email\` và tự truy vấn email hiện tại từ \`userId\`.

**Hướng phân tích:** cần biết người nhận là địa chỉ **hiện tại** trong hồ sơ hay địa chỉ đã chốt theo một lần đăng ký/đơn hàng. Nếu là snapshot của giao dịch, tự truy vấn có thể gửi sai nơi; nếu là địa chỉ hiện tại, có thể nên để ứng dụng lấy một lần tại ranh giới và truyền đến dịch vụ gửi. Truy vấn ẩn có thể thêm phụ thuộc I/O và gây N+1.

### Tình huống C — Hàm tính phí nhận \`price\`, \`taxRate\`, \`taxAmount\` và \`total\`

Người đọc thấy \`taxAmount = price * taxRate\` và muốn xóa hai giá trị cuối. Nhưng \`taxRate\` được tra theo vùng và thời điểm, còn \`total\` trên hóa đơn cũ đã chốt từ nhiều năm trước.

**Hướng phân tích:** tách **API tính báo giá hiện tại** khỏi **API hiển thị hóa đơn lịch sử**. Với báo giá, có thể tính \`taxAmount\` và \`total\` từ chính sách đã xác định, tuân thủ quy tắc làm tròn. Với hóa đơn lịch sử, phải dùng snapshot hoặc phiên bản chính sách tương ứng. Không ép hai trường hợp qua một chữ ký chung chỉ vì công thức giống.

### Tình huống D — Tám boolean trong một hàm xử lý tài khoản

\`updateAccount(id, true, false, true, false, false, true, false, true)\` chứa các cờ bật/tắt hành vi gửi thông báo, khóa phiên, đổi quyền và xóa dữ liệu.

**Hướng phân tích:** object có tên trường là cải thiện đọc hiểu ban đầu; tuy nhiên các hành vi có thể là **những use case khác nhau**, có quyền truy cập và bất biến riêng. Xác định trách nhiệm trước khi quyết định gom vào một \`AccountOptions\` chung.

### Tình huống E — Kết quả tính sẵn giúp tối ưu tải lớn

Hàm xử lý dữ liệu nhận \`records\` và \`precomputedIndex\`. \`precomputedIndex\` có thể tính từ \`records\`, nhưng việc dựng lại mất nhiều giây và index được sử dụng lặp trong cùng một job.

**Hướng phân tích:** giữ một \`IndexedRecords\` hoặc snapshot có quan hệ nhất quán giữa dữ liệu và index có thể tốt hơn việc tính lại mỗi lần. Cần kiểm tra cách index invalidation khi \`records\` thay đổi, đo độ trễ và tránh tạo dữ liệu stale.

## 12. Checklist khi review danh sách tham số dài

- [ ] Đã chỉ rõ **mục đích duy nhất** của hàm và quyền sở hữu quy tắc.
- [ ] Đã phân loại từng tham số: đầu vào độc lập, dẫn xuất, snapshot, policy hoặc cache.
- [ ] Đã xác định **nguồn chân lý** và thời điểm áp dụng cho các giá trị tiền, thuế, tỷ giá hoặc trạng thái.
- [ ] Đã kiểm tra có tham số nào được xác định duy nhất từ dữ liệu đã có hay không.
- [ ] Đã hỏi việc tính lại có rẻ, xác định và không tạo phụ thuộc ẩn không.
- [ ] Đã đọc caller và xem có trường hợp truyền các giá trị mâu thuẫn hoặc phiên bản khác nhau không.
- [ ] Đã cân nhắc giữa parameter object nhỏ, preserve whole object, query tại nơi sở hữu và tách use case.
- [ ] Đã bảo vệ hợp đồng bằng test hành vi, ca biên, contract test và benchmark nếu liên quan.
- [ ] Đã tránh chuyển danh sách dài thành một \`context\` khổng lồ hoặc giấu dữ liệu ở biến toàn cục.
- [ ] Đã kiểm chứng việc refactor làm caller rõ hơn và giảm chi phí thay đổi thực tế.

### Ghi nhớ

**Đầu vào cần thiết là những dữ kiện hoặc quyết định mà hàm không thể tự xác định đúng từ hợp đồng đã có; trạng thái dẫn xuất là kết quả có thể tính nhất quán tại nơi sở hữu quy tắc.** Khi gặp Long Parameter List, hãy tìm nguồn chân lý và các bất biến trước khi gom hay xóa tham số. Đặc biệt phân biệt báo giá hiện hành với snapshot lịch sử, dữ liệu gốc với cache, và đầu vào tường minh với phụ thuộc ẩn. Chỉ refactor khi có căn cứ từ ngữ cảnh, test và tác động lên khả năng bảo trì.
