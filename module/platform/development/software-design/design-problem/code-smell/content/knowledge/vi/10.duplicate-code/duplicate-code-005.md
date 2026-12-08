# Tách hàm hoặc thành phần dùng chung khi trách nhiệm thực sự thống nhất

Hai đoạn mã giống nhau không nhất thiết phải dùng chung một hàm. Một ứng dụng có thể tính **chiết khấu hội viên** và **phí xử lý hoàn tiền** bằng cùng công thức 5% hôm nay, nhưng hai quy tắc có chủ sở hữu, lý do thay đổi và điều kiện áp dụng khác nhau. Gộp chúng vào một hàm nghiệp vụ có thể khiến việc sửa một chính sách ảnh hưởng nhầm chính sách còn lại. Ngược lại, nếu web và mobile cùng gọi đúng **một chính sách tính giá checkout**, việc sao chép công thức ra hai nơi khiến quy tắc dễ lệch mỗi lần cập nhật.

Trong chương **Mã trùng lặp** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, chúng ta học cách quyết định **khi nào tách hàm hoặc thành phần dùng chung** dựa trên *trách nhiệm thống nhất*, không chỉ dựa vào số dòng giống nhau. Phương pháp này thuộc tư duy nhận diện code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, *Shotgun Surgery*: tìm dấu hiệu, kiểm tra ngữ cảnh và test, rồi refactor có kiểm chứng thay vì áp dụng máy móc.

**Mục tiêu:** sau bài học, người học có thể phân biệt trùng lặp cú pháp với trùng lặp kiến thức nghiệp vụ, tìm bằng chứng hai đoạn mã phải thay đổi cùng nhau, chọn ranh giới dùng chung hợp lý, bảo vệ hợp đồng trước/sau bằng test và biết khi nào cố ý giữ hai implementation riêng.

## 1. Đừng nhầm “giống mã” với “cùng trách nhiệm”

**Duplicate Code** là dấu hiệu khi cùng logic hoặc kiến thức được thể hiện nhiều lần, có nguy cơ sửa không đồng bộ. Nhưng **sự trùng lặp có hại nhất thường là trùng lặp một quy tắc cần được duy trì thống nhất**, không nhất thiết là những đoạn có ký tự giống hệt nhau.

Có thể phân biệt ba mức:

| Mức trùng lặp | Ví dụ | Có nên gộp ngay? |
| --- | --- | --- |
| **Cú pháp** | Hai hàm cùng viết `Math.floor(amountVnd * 0.05)` | **Chưa đủ cơ sở**: có thể thuộc hai chính sách độc lập. |
| **Thuật toán** | Hai nơi lặp các bước cộng tiền, giảm giá, làm tròn | **Cần điều tra**: có cùng điều kiện, thứ tự, trường hợp biên và hợp đồng không? |
| **Kiến thức nghiệp vụ** | Checkout web và mobile đều thực hiện **cùng một chính sách giá của cùng cửa hàng** | **Ứng viên mạnh** để có một nguồn tính toán chung, sau khi xác nhận và kiểm thử. |

Kỹ thuật **Extract Function** đưa một đoạn mã có ý nghĩa vào hàm riêng. **Extract Class/Component** có thể tạo một thành phần sở hữu nhóm quy tắc, dữ liệu hoặc phụ thuộc chung. Cả hai chỉ có giá trị khi **ranh giới mới có trách nhiệm rõ ràng**; chuyển các dòng giống nhau sang một file `utils` không tự động làm hệ thống dễ bảo trì.

### Phép thử “cùng lý do thay đổi”

Khi hai khối code có vẻ trùng nhau, hãy hỏi:

1. **Nếu một quy tắc đổi, cả hai khối có bắt buộc đổi cùng lúc không?** Nếu đúng vì chúng thực thi cùng chính sách, có cơ sở dùng chung.
2. **Nếu chỉ một khối đổi, đó là bug hay là một yêu cầu hợp lệ?** Nếu yêu cầu hợp lệ, hai trách nhiệm có thể cần tách biệt.
3. **Ai sở hữu và phê duyệt quy tắc?** Một nhóm nghiệp vụ hay hai nhóm có vòng đời khác nhau?
4. **Chúng có cùng hợp đồng ở trường hợp biên?** Đơn rỗng, số tiền âm, cách làm tròn, lỗi, side effect, giao dịch, thời điểm áp dụng.
5. **Chúng có thể được đặt một tên chung mà không phải dùng nhiều cờ `isWeb`, `isRefund`, `specialCase` không?** Nếu khó, ranh giới dùng chung có thể chưa đúng.

Đây là các **câu hỏi kiểm chứng**, không phải quy tắc tuyệt đối. Đôi khi một thuật toán chung có thể được dùng bởi hai nghiệp vụ độc lập mà không trói quy tắc của chúng, nhưng cần tách rõ **cơ chế ổn định** khỏi **chính sách có quyền thay đổi riêng**.

## 2. Chẩn đoán Duplicate Code bằng ngữ cảnh

Một công cụ phát hiện các khối giống nhau chỉ cho biết **nơi nên đọc**. Trước khi sửa, hãy lập một bảng đối chiếu:

| Khía cạnh cần so sánh | Điều cần xác nhận | Bằng chứng phù hợp |
| --- | --- | --- |
| **Ý định** | Hai đoạn có cùng kết quả nghiệp vụ mong muốn? | Tên use case, mô tả quy tắc, người sở hữu chính sách. |
| **Đầu vào và đầu ra** | Dữ liệu, đơn vị, trường hợp thiếu, cấu trúc kết quả có tương đương? | Chữ ký, caller, contract tests. |
| **Thuật toán** | Thứ tự phép tính, làm tròn, điều kiện biên có giống? | Đọc code và test theo bảng trường hợp. |
| **Tác dụng phụ** | Có ghi database, gửi sự kiện, giữ hàng, thay đổi object hoặc log không? | Call graph, integration tests, trace. |
| **Xử lý lỗi** | Cùng loại ngoại lệ, retry, rollback hay giá trị mặc định? | Test lỗi, quy tắc giao dịch. |
| **Vòng đời thay đổi** | Hai nơi có cần tiến hóa cùng nhịp không? | Bug history, pull request, quyết định nghiệp vụ. |
| **Phụ thuộc** | Có cùng owner, runtime, giới hạn triển khai và phiên bản? | Kiến trúc, caller, lịch phát hành. |

Ví dụ hai hàm đều tính tổng tiền nhưng một dùng số nguyên **VND**, một dùng số nguyên **cent USD**: phép cộng có thể giống hệt, nhưng không được dùng một hợp đồng mơ hồ về đơn vị. Ví dụ hai nơi đều làm tròn xuống: cần xem một bên tính chiết khấu, bên kia tính thuế; việc gộp quy tắc làm tròn vào một chính sách chung có thể gây thay đổi ngoài ý muốn khi luật thuế đổi.

### Tìm “trùng kiến thức” dù code không giống nhau

Một quy tắc có thể được viết theo nhiều cách:

```ts
const freeForWeb = amountAfterDiscountVnd >= 500_000;

const mobileShippingFeeVnd =
  amountAfterDiscountVnd < 500_000 ? 30_000 : 0;
```

Hai biểu thức khác mặt chữ nhưng cùng thể hiện **ngưỡng miễn phí giao hàng 500.000đ**. Nếu hai kênh cùng tuân thủ một chính sách, đây có thể là sự lặp lại kiến thức quan trọng hơn nhiều dòng code định dạng giống nhau. Khi tìm smell, nên xem **quy tắc và caller**, không chỉ những đoạn mà công cụ clone detection đánh dấu.

## 3. Ví dụ xuyên suốt: web và mobile cùng tính một giá checkout

Giả sử backend của một cửa hàng cung cấp giá checkout cho hai giao diện **web** và **mobile**. Chủ sản phẩm xác nhận rằng **cả hai kênh bắt buộc dùng cùng một chính sách giá**, chỉ khác cách trình bày kết quả.

Quy tắc hiện hành trong ví dụ:

1. Tổng tiền hàng bằng tổng `unitPriceVnd × quantity`, theo **đồng Việt Nam**.
2. Hội viên `gold` giảm 5% trên tổng tiền hàng, làm tròn xuống đến đồng.
3. Mã giảm giá trừ `couponPercent` phần trăm trên số tiền **sau giảm hội viên**, tiếp tục làm tròn xuống.
4. Nếu số tiền sau giảm giá từ **500.000đ trở lên** thì phí giao hàng 0đ, nếu thấp hơn thì **30.000đ**.
5. Đầu vào hợp lệ đã được kiểm tra ở boundary: tiền và số lượng là số nguyên không âm trong miền an toàn; `couponPercent` từ 0 đến 100.

Hãy nhìn **hai implementation riêng đang giống nhau vì cùng trách nhiệm**, không phải vì chúng tình cờ cùng dùng số 5%.

### 3.1. Trước refactoring: hai nơi giữ bản sao quy tắc

```ts
type CustomerTier = "regular" | "gold";

type CartItem = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

type Cart = Readonly<{
  items: readonly CartItem[];
  tier: CustomerTier;
  couponPercent: number;
}>;

type WebQuote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

type MobileQuote = Readonly<{
  totalVnd: number;
  displayText: string;
}>;

function quoteWeb(cart: Cart): WebQuote {
  const subtotalVnd = cart.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity, 0
  );
  const tierDiscountVnd =
    cart.tier === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd =
    Math.floor(afterTierVnd * cart.couponPercent / 100);
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;
  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;
  const totalVnd = afterDiscountVnd + shippingFeeVnd;

  return {
    subtotalVnd,
    discountVnd: tierDiscountVnd + couponDiscountVnd,
    shippingFeeVnd,
    totalVnd,
  };
}

function quoteMobile(cart: Cart): MobileQuote {
  const subtotalVnd = cart.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity, 0
  );
  const tierDiscountVnd =
    cart.tier === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd =
    Math.floor(afterTierVnd * cart.couponPercent / 100);
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;
  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;
  const totalVnd = afterDiscountVnd + shippingFeeVnd;

  return {
    totalVnd,
    displayText: String(totalVnd) + " VND",
  };
}
```

Hai hàm đều thực hiện cùng các phép tính `subtotal → tierDiscount → couponDiscount → shippingFee → total`. Phần **khác biệt có chủ đích** nằm ở cách xuất dữ liệu: web trả breakdown phục vụ giao diện, mobile trả số tiền và nhãn văn bản.

Nếu cửa hàng đổi ngưỡng miễn phí giao hàng từ 500.000đ, lập trình viên phải nhớ sửa cả hai nơi. Một kênh bị bỏ sót sẽ có giá thanh toán khác nhau dù người dùng đặt cùng giỏ hàng — một rủi ro **Shotgun Surgery** do cùng chính sách bị sao chép.

**Điểm chẩn đoán quan trọng:** trước khi gom, chúng ta đã xác nhận hai kênh **dùng đúng một chính sách giá**. Nếu mobile thực sự là marketplace có cách giảm giá hoặc thuế riêng, hai bản sao nhìn giống nhau có thể **không** thuộc cùng một trách nhiệm.

### 3.2. Chọn ranh giới chung: phép tính giá, không phải toàn bộ giao diện

Ranh giới hợp lý là một hàm **`calculateCheckoutPricing`** nhận `Cart` và trả số liệu giá:

```ts
type CheckoutPricing = Readonly<{
  subtotalVnd: number;
  tierDiscountVnd: number;
  couponDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

function calculateCheckoutPricing(cart: Cart): CheckoutPricing {
  const subtotalVnd = cart.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity, 0
  );
  const tierDiscountVnd =
    cart.tier === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd =
    Math.floor(afterTierVnd * cart.couponPercent / 100);
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;
  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;

  return {
    subtotalVnd,
    tierDiscountVnd,
    couponDiscountVnd,
    shippingFeeVnd,
    totalVnd: afterDiscountVnd + shippingFeeVnd,
  };
}

function quoteWeb(cart: Cart): WebQuote {
  const pricing = calculateCheckoutPricing(cart);
  return {
    subtotalVnd: pricing.subtotalVnd,
    discountVnd:
      pricing.tierDiscountVnd + pricing.couponDiscountVnd,
    shippingFeeVnd: pricing.shippingFeeVnd,
    totalVnd: pricing.totalVnd,
  };
}

function quoteMobile(cart: Cart): MobileQuote {
  const pricing = calculateCheckoutPricing(cart);
  return {
    totalVnd: pricing.totalVnd,
    displayText: String(pricing.totalVnd) + " VND",
  };
}
```

Ở đoạn sau, các type `CustomerTier`, `CartItem`, `Cart`, `WebQuote` và `MobileQuote` **giữ nguyên định nghĩa ở đoạn trước**; chỉ thêm `CheckoutPricing` cùng hàm mới và thay phần tính trùng.

Tách tại đây mang lại ba lợi ích có thể giải thích:

- **Một nguồn thực hiện chính sách giá.** Khi quy tắc đổi, chỉ sửa ở thành phần sở hữu giá và chạy test cả hai kênh.
- **Phân biệt trách nhiệm.** `calculateCheckoutPricing` tính số liệu; `quoteWeb` và `quoteMobile` chỉ chuyển thành hình dạng được caller cần.
- **Giữ khác biệt hợp lệ.** Chúng ta không buộc hai giao diện dùng một kiểu output, cũng không chuyển logic hiển thị vào phần tính giá.

Tên `calculateCheckoutPricing` mô tả một năng lực chung có thật. Không cần đặt `calculateCommonValues`, `sharedUtility` hoặc `helper1`: những tên đó giấu ý định và khó xác định ai chịu trách nhiệm bảo trì.

### 3.3. Kiểm tra phép tính trước/sau bằng dữ liệu biên

Ví dụ một giỏ gồm hai dòng hàng tổng **600.000đ**, hội viên `gold` và coupon **10%**:

- Giảm hội viên: `600.000 × 5% = 30.000đ`.
- Còn sau hội viên: `570.000đ`.
- Giảm coupon: `570.000 × 10% = 57.000đ`.
- Còn sau giảm giá: `513.000đ`.
- Phí giao hàng: `0đ` vì đạt ngưỡng.
- **Tổng thanh toán: 513.000đ**.

Test TypeScript với Vitest (giả định `quoteWeb` và `quoteMobile` được export từ module `checkout`):

```ts
import { expect, it } from "vitest";
import { quoteWeb, quoteMobile } from "./checkout";

const cart: Cart = {
  items: [
    { unitPriceVnd: 200_000, quantity: 2 },
    { unitPriceVnd: 100_000, quantity: 2 },
  ],
  tier: "gold",
  couponPercent: 10,
};

it("web giữ breakdown của cùng chính sách giá", () => {
  expect(quoteWeb(cart)).toEqual({
    subtotalVnd: 600_000,
    discountVnd: 87_000,
    shippingFeeVnd: 0,
    totalVnd: 513_000,
  });
});

it("mobile giữ nguyên kết quả và nhãn hiển thị", () => {
  expect(quoteMobile(cart)).toEqual({
    totalVnd: 513_000,
    displayText: "513000 VND",
  });
});

it("hai kênh cùng giữ điều kiện ở hai phía ngưỡng", () => {
  for (const [subtotalVnd, totalVnd] of [
    [499_999, 529_999],
    [500_000, 500_000],
  ]) {
    const input: Cart = {
      items: [{ unitPriceVnd: subtotalVnd, quantity: 1 }],
      tier: "regular",
      couponPercent: 0,
    };
    expect(quoteWeb(input).totalVnd).toBe(totalVnd);
    expect(quoteMobile(input).totalVnd).toBe(totalVnd);
  }
});
```

Những test này đồng thời bảo vệ **kết quả trả về ở mỗi kênh** và **sự thống nhất nghiệp vụ**. Ngoài chúng, nên có test cho đơn rỗng, phần trăm coupon 0/100, tiền nhỏ cần làm tròn, dữ liệu được validation tại boundary, trường hợp lỗi và integration test nếu có tác dụng phụ.

**Đừng sửa chính sách trong khi tách.** Ví dụ, giỏ rỗng hiện vẫn bị cộng 30.000đ theo hàm cũ. Nếu nghiệp vụ cho rằng phải là 0đ, đây là một *bug fix* hoặc *requirement change* cần đặc tả và test riêng, không tự sửa trong PR chỉ nhằm Extract Function.

### 3.4. Trình tự refactor nhỏ, dễ review

1. **Xác minh cùng chính sách.** Ghi bằng một câu: “Web và mobile phải trả cùng số tiền cho cùng giỏ hàng”.
2. **Viết/bổ sung test cho hai caller.** Bảo vệ output riêng, trường hợp biên, thứ tự giảm giá và cách làm tròn.
3. **Trích xuất nguyên vẹn phép tính ở một nơi.** Đặt tên thể hiện trách nhiệm, không đồng thời sửa ngưỡng hoặc điều kiện.
4. **Cho caller còn lại dùng hàm chung.** Giữ transformation về hình dạng output ở từng caller.
5. **Chạy test và đọc diff.** So giá trị trước/sau, xác nhận không phát sinh I/O hoặc thay đổi thứ tự xử lý.
6. **Đánh giá ranh giới và dừng.** Nếu hết trùng chính sách, không cần tiếp tục gom formatter hoặc handler chỉ vì chúng cùng thuộc checkout.

Trong codebase thật, các bước có thể nằm trong cùng một PR nếu thay đổi nhỏ và dễ xác minh; điều quan trọng là **phân biệt được mục đích và bằng chứng của từng bước**.

## 4. Khi nào nên tách hàm, khi nào cần thành phần dùng chung?

Chia sẻ một **hàm thuần** thường phù hợp nếu logic có đầu vào/đầu ra rõ, không cần vòng đời hoặc dependency phức tạp. **Thành phần** (module, class hoặc service) hợp lý hơn khi một nhóm quy tắc gắn với dữ liệu, hợp đồng và nguồn phụ thuộc riêng.

| Điều quan sát được | Hướng refactoring có thể thử | Tiêu chí kiểm chứng |
| --- | --- | --- |
| Hai đoạn cùng phép tính, cùng ý nghĩa và không có side effect | **Extract Function** | Cùng kết quả, lỗi và trường hợp biên. |
| Nhiều hàm cùng thuộc một chính sách giá với vài quy tắc ổn định | **Extract Class/Module**, ví dụ `CheckoutPricing` | Owner rõ, nhóm hàm kết dính; không tạo god service. |
| Hai nơi đều kiểm tra một bất biến của value object | Đặt validation/hành vi tại **value object** hoặc factory | Một quy tắc chung, không bỏ qua runtime validation. |
| Hai luồng có cùng khung xử lý nhưng một số bước có chủ đích khác nhau | **Composition/Strategy** nếu biến thiên đã được xác nhận | Biến thiên rõ, không cần nhiều cờ mơ hồ. |
| Cùng business policy nhưng khác giao thức web/mobile | Chia sẻ **domain logic**, giữ **adapter** riêng | Hợp đồng từng kênh và tương thích bên ngoài được giữ. |
| Giống cú pháp nhưng khác người sở hữu chính sách | **Giữ tách biệt**, có thể chia sẻ primitive thuật toán ổn định nếu thật cần | Các chính sách vẫn có thể thay đổi độc lập. |

Một thành phần chung tốt có **tên theo trách nhiệm**, API nhỏ, test độc lập và quy tắc sở hữu rõ ràng. Nếu chỉ có hai đoạn tổng `a + b`, viết `SharedMathHelpers.add` có thể tạo indirection vô ích. Ngược lại, nhiều nơi lặp một quy tắc thuế có hàng chục trường hợp biên thì một thành phần `TaxPolicy` có thể là đầu tư hợp lý.

### Dấu hiệu thành phần chung bị chọn sai ranh giới

- Tên rất chung: `CommonService`, `GenericProcessor`, `GlobalUtil`.
- Mọi thay đổi đều phải thêm cờ `isWeb`, `isRefund`, `skipValidation`, `specialMode`.
- Thành phần nhận một `context` khổng lồ chỉ để xử lý một bước nhỏ.
- Caller cần chạm vào state nội bộ hoặc liên tục ép kiểu để dùng lại.
- Hai nhóm không thể sửa chính sách riêng mà không lo ảnh hưởng nhau.
- Test cho một use case thường làm hỏng use case không liên quan.

Những dấu hiệu này gợi ý **abstraction sai trục biến thiên**, không chỉ đơn thuần là thiếu một tham số.

## 5. Trường hợp phải giữ hai implementation: trùng công thức nhưng khác chính sách

Giả sử công ty tính **điểm thưởng hội viên** và **phí xử lý hoàn tiền**, hôm nay cả hai đều là 5%:

```ts
function loyaltyBonusVnd(purchaseVnd: number): number {
  // Quy tắc từ chương trình hội viên.
  return Math.floor(purchaseVnd * 0.05);
}

function refundHandlingFeeVnd(refundVnd: number): number {
  // Quy tắc từ chính sách hoàn tiền.
  return Math.floor(refundVnd * 0.05);
}
```

Hai phép tính trùng cú pháp nhưng có thể **thay đổi vì những sự kiện khác nhau**:

- Marketing đổi điểm thưởng từ 5% xuống 3% trong kỳ khuyến mại.
- Bộ phận hoàn tiền vẫn giữ phí 5%, hoặc thay bằng mức phí cố định.
- Quy tắc làm tròn, hạn mức tối đa, điều kiện miễn phí có thể khác nhau theo từng chính sách.

Nếu trích xuất thành:

```ts
function sharedFivePercent(amountVnd: number): number {
  return Math.floor(amountVnd * 0.05);
}
```

rồi ép cả hai chính sách phụ thuộc vào `sharedFivePercent`, việc sửa một chính sách dễ ảnh hưởng chính sách khác. Tên hàm chung còn không mô tả được **ai sở hữu tỷ lệ 5%** và vì sao nó áp dụng.

**Giữ hai dòng giống nhau ở đây có thể là lựa chọn đúng.** Nếu sau này có bằng chứng cả hai luôn tuân thủ cùng một chính sách, ta có thể xét lại. Cũng có thể dùng một **hàm toán học** như `percentageOf(amount, rate)` mà mỗi chính sách truyền rate riêng, nhưng hãy cân nhắc: một phép nhân đơn giản không nhất thiết đáng tạo abstraction, và sự tồn tại của helper không làm hai chính sách thành một.

### Quy tắc “cùng thay đổi” không phải tiêu chí duy nhất

Lịch sử Git có thể cho thấy hai file được sửa cùng commit vì một đợt nâng cấp kỹ thuật hoặc đổi tên, **không có nghĩa chúng cùng chính sách**. Ngược lại, một chính sách chung có thể chưa từng phải đổi nên không có dữ liệu cùng thay đổi. Hãy kết hợp **mục tiêu nghiệp vụ, owner, đầu vào/đầu ra, hành vi biên, test và lịch sử thay đổi**, tránh ra quyết định từ một chỉ số duy nhất.

## 6. Xử lý biến thiên hợp lệ khi logic gần giống

Đôi khi hai luồng có quy trình giống phần lớn, nhưng một số khác biệt là **yêu cầu thật**, ví dụ:

- Cùng kiểm tra địa chỉ, nhưng mỗi thị trường có chính sách mã bưu chính riêng.
- Cùng tạo hóa đơn, nhưng hóa đơn bán hàng và hóa đơn điều chỉnh cần các trường khác nhau.
- Cùng tính giá, nhưng hai merchant có bộ ngưỡng miễn phí giao hàng khác nhau.

Không nên sao chép toàn bộ quy trình nếu **phần cơ chế ổn định thực sự chung**; nhưng cũng không nên gộp bằng chuỗi `if (type === ...)` trải dài khắp helper.

### Tách cơ chế ổn định khỏi chính sách

Ví dụ nếu một phép tính giảm giá theo tỷ lệ được nhiều chính sách chủ động sử dụng với **cùng quy ước làm tròn**, có thể biểu diễn cơ chế:

```ts
function calculatePercentDiscountVnd(
  amountVnd: number,
  ratePercent: number
): number {
  return Math.floor(amountVnd * ratePercent / 100);
}

function loyaltyDiscountVnd(purchaseVnd: number): number {
  const loyaltyRatePercent = 5; // Thuộc chính sách hội viên.
  return calculatePercentDiscountVnd(
    purchaseVnd, loyaltyRatePercent
  );
}

function refundFeeVnd(refundVnd: number): number {
  const refundFeeRatePercent = 5; // Thuộc chính sách hoàn tiền.
  return calculatePercentDiscountVnd(
    refundVnd, refundFeeRatePercent
  );
}
```

Trong ví dụ này, **tỷ lệ** ở từng nơi vẫn có chủ sở hữu riêng; chỉ phép toán được chia sẻ. Cách này chỉ hợp lý nếu cả hai nơi thật sự chấp thuận **cùng công thức, cách làm tròn và miền đầu vào**. Nếu một nơi làm tròn gần nhất hoặc áp dụng trần phí, việc gọi chung hàm này có thể không còn đúng.

Khi sự khác biệt gồm nhiều bước hoặc phải chọn hành vi theo loại sản phẩm, một `PricingPolicy` hoặc strategy có hợp đồng rõ có thể phù hợp hơn. **Không thiết kế cả framework strategy chỉ để loại bỏ hai phép nhân**; hãy dựa trên số lượng biến thể, độ ổn định và chi phí thay đổi đã quan sát được.

### Đừng để boolean flags làm hỏng API dùng chung

Ví dụ đáng nghi:

```ts
function calculateSharedTotal(
  cart: Cart,
  isMobile: boolean,
  isRefund: boolean,
  skipShipping: boolean,
  useNewRule: boolean
): number {
  // Các nhánh nghiệp vụ bị trộn vào một "hàm chung".
  return 0;
}
```

Đoạn trên là **minh họa API bất lợi**, không phải implementation được khuyên dùng. Bốn cờ có thể tạo nhiều tổ hợp khó hiểu và không hợp lệ. Cách tốt hơn thường là **giữ adapter theo kênh**, đặt chính sách ở nơi sở hữu nó, và chỉ chia sẻ phần thật sự có hợp đồng chung.

## 7. Rủi ro khi trích xuất mã có tác dụng phụ

Extract Function có vẻ an toàn khi chỉ di chuyển câu lệnh. Nhưng nếu hai đoạn trùng có **side effect**, việc gom chúng có thể đổi số lần thực thi, thứ tự hoặc thời điểm xảy ra tác động.

Ví dụ hai luồng đều:

```ts
await inventory.reserve(cartId, items);
await orders.save(order);
await events.publish("order.created", order.id);
```

Không thể tự động kết luận nên gộp thành `createOrderEverywhere`. Cần xác nhận:

1. **Cùng đơn vị giao dịch không?** Một luồng có transaction database còn luồng kia không?
2. **Cùng chính sách retry và idempotency không?** Gọi lại có tạo đơn, giữ hàng hoặc gửi sự kiện trùng?
3. **Cùng thứ tự và thời điểm phát sự kiện không?** Nếu `publish` chỉ xảy ra sau commit ở một luồng, gom sai có thể phát sự kiện cho đơn chưa được lưu.
4. **Cùng xử lý thất bại một phần không?** Nếu lưu đơn lỗi sau khi giữ hàng, có bù trừ hoặc rollback?
5. **Cùng quyền truy cập và chủ sở hữu không?** Việc tách “helper chung” có vượt ranh giới bảo mật, tenant hoặc deployment?

Khi side effect khác nhau, hướng cải thiện thường là **tách phép tính/kiểm tra thuần trước**, giữ orchestration hoặc transaction theo ngữ cảnh tương ứng. Nếu thật sự cùng một use case và cùng giao dịch, mới xem xét một application service sở hữu luồng.

**Cẩn thận với thời điểm đọc:** thay một biến tạm đã đọc `now = clock.now()` bằng nhiều lời gọi `clock.now()` trong helper chung có thể tạo các thời điểm khác nhau. Tương tự, đọc lại database khi tạo hàm chung có thể làm dữ liệu quan sát được đổi. Trùng code cần được loại bỏ **mà không vô tình đổi hợp đồng quan sát được**.

## 8. Chọn ranh giới chia sẻ: trong module, giữa service hay thư viện?

“Dùng chung” không nhất thiết nghĩa là **một thư viện toàn công ty**. Phạm vi càng rộng, yêu cầu tương thích và chi phí điều phối càng cao.

| Phạm vi dùng chung | Khi phù hợp | Chi phí/rủi ro cần xem |
| --- | --- | --- |
| **Hàm private trong một file/class** | Hai nhánh trong một trách nhiệm gần nhau. | Thường dễ refactor và test; tránh quá nhiều helper một dòng. |
| **Module domain trong cùng ứng dụng** | Nhiều caller cùng tuân thủ một chính sách nghiệp vụ. | Cần owner, test, API và quản lý phụ thuộc rõ. |
| **Package dùng chung cho nhiều ứng dụng** | Có một hợp đồng ổn định, consumer thật và kế hoạch versioning. | Nâng phiên bản, tương thích ngược, quy trình phát hành. |
| **Service trung tâm** | Quy tắc cần được quản lý/triển khai tập trung vì yêu cầu hệ thống. | Độ trễ mạng, availability, giao dịch phân tán, coupling runtime. |

Nếu web và mobile đều là client gọi backend checkout, cách đơn giản nhất có thể là **tính giá tại backend** và trả kết quả cho hai client, không đưa quy tắc tính giá ra hai thư viện frontend. Nhưng quyết định ấy phụ thuộc kiến trúc, yêu cầu offline, độ trễ, hợp đồng API và khả năng đồng bộ phiên bản; đây là một **quyết định kiến trúc khác** so với việc tách một hàm thuần trong ví dụ.

**Nguyên tắc thực dụng:** đặt logic chung ở **ranh giới nhỏ nhất sở hữu đúng trách nhiệm và phục vụ các caller hiện có**. Không mở rộng phạm vi chia sẻ chỉ vì dự đoán sẽ có thêm consumer trong tương lai.

## 9. Đo lợi ích và chi phí của việc loại bỏ trùng lặp

Các chỉ số giúp đặt câu hỏi chứ không đưa ra quyết định thay con người:

| Tín hiệu | Cách sử dụng có ích | Giới hạn |
| --- | --- | --- |
| **Số bản sao** | Xác định độ phủ của một quy tắc, nơi cần xem xét. | Nhiều bản sao có thể là các chính sách độc lập. |
| **Số file sửa khi một chính sách đổi** | Tìm *Shotgun Surgery* và chi phí thay đổi. | Một commit có thể thay nhiều file vì lý do khác. |
| **Tần suất cùng thay đổi** | Phát hiện code liên tục tiến hóa cùng nhau. | Không chứng minh chúng có cùng owner/ý nghĩa. |
| **Lỗi do khác biệt giữa các bản sao** | Bằng chứng mạnh rằng quy tắc chung bị thực thi không nhất quán. | Cần kiểm tra liệu khác biệt có chủ đích. |
| **Số nhánh/cờ trong helper mới** | Phát hiện abstraction dùng chung đang bị ép nhận quá nhiều trường hợp. | Không có ngưỡng nhánh tự động đúng cho mọi bài toán. |
| **Mức độc lập của test và caller** | Đánh giá ranh giới mới giúp bảo trì hay chỉ thêm phụ thuộc. | Test dễ viết hơn chưa chắc giảm lỗi nghiệp vụ nếu ranh giới sai. |

Một thay đổi thành công có thể làm **giảm số điểm sửa khi chính sách đổi** mà vẫn giữ các điểm mở rộng hợp lệ. Nếu “xóa trùng lặp” khiến hai nhóm phải phối hợp mỗi lần sửa độc lập, chi phí coupling mới có thể **lớn hơn** lợi ích.

## 10. Quy trình chẩn đoán và refactoring

```mermaid
flowchart TD
    A["Phát hiện hai đoạn có vẻ trùng"] --> B["So ý định, owner và hợp đồng"]
    B --> C{"Cùng lý do thay đổi?"}
    C -- "Không" --> D["Giữ riêng; ghi rõ sự khác biệt"]
    C -- "Chưa rõ" --> E["Đọc caller, test, lịch sử bug"]
    E --> B
    C -- "Có" --> F["Tạo test bảo vệ từng caller"]
    F --> G["Chọn ranh giới chung nhỏ nhất"]
    G --> H["Extract Function hoặc Component"]
    H --> I["Chạy test, so diff và side effect"]
    I --> J{"Hợp đồng được giữ?"}
    J -- "Không" --> K["Sửa trong phạm vi bước hoặc hoàn tác"]
    K --> F
    J -- "Có" --> L["Đánh giá coupling, dừng khi đủ"]
```

Áp dụng cụ thể:

1. **Chọn một cặp đoạn mã và nêu giả thuyết.** Ví dụ: “Hai kênh đều phải dùng cùng chính sách giá; bản sao tạo nguy cơ lệch ngưỡng”.
2. **So sánh hành vi, không chỉ cú pháp.** Xác định input/output, điều kiện biên, làm tròn, lỗi, tác dụng phụ và ownership.
3. **Thu thập bằng chứng.** Đọc các caller, test và lịch sử lỗi; xác nhận ai có quyền thay đổi quy tắc.
4. **Viết test cho từng hợp đồng hiện có.** Nếu code cũ có bug so với đặc tả, phân tách test characterization và test acceptance của bug fix.
5. **Chọn mức chia sẻ tối thiểu.** Hàm thuần nếu chỉ có phép tính; module/component nếu nhóm quy tắc có owner và vòng đời.
6. **Trích xuất một bước có thể review.** Giữ nguyên công thức, thứ tự, side effect, cách báo lỗi; sửa caller đã xác định.
7. **Chạy test, xem diff và kiểm tra ranh giới ngoài.** Với API công khai, xem tương thích client; với side effect, kiểm tra transaction và retry.
8. **Đánh giá xem trách nhiệm đã rõ hơn chưa.** Nếu helper mới có quá nhiều biến thể hoặc consumer bị ràng buộc không cần thiết, cân nhắc sửa ranh giới thay vì tiếp tục gộp.
9. **Dừng khi đạt mục tiêu.** Không cần xóa tất cả dòng giống nhau trong cùng một đợt, đặc biệt ở các chính sách độc lập.

## 11. Sai lầm thường gặp

**Gộp vì copy/paste giống nhau.** Hai công thức giống nhau nhưng phục vụ refund và loyalty không mặc nhiên chung một quy tắc. Hãy hỏi lý do thay đổi.

**Tạo `CommonUtils` cho mọi thứ.** Thành phần không có trách nhiệm rõ dễ thành nơi tích tụ logic, buộc các caller không liên quan phụ thuộc nhau.

**Đưa khác biệt hợp lệ vào nhiều cờ boolean.** Nếu helper cần `isMobile`, `isSpecialCase`, `skipTax` và `useOldRule`, có thể đang cố gộp những trách nhiệm không thống nhất.

**Gom cả phần hiển thị và nghiệp vụ.** Web, mobile và xuất hóa đơn có thể dùng cùng số liệu nhưng cần định dạng, localization, đơn vị và hình dạng output khác nhau.

**Đổi giá trị khi di chuyển code.** Chuyển `>=` thành `>`, thay `Math.floor` bằng `Math.round` hoặc áp dụng coupon trên subtotal thay vì số tiền sau hội viên là **đổi hành vi**, không phải Extract Function thuần túy.

**Không kiểm tra lỗi và side effect.** Hai đoạn có kết quả trả về giống nhưng khác rollback, thứ tự event hoặc retry có thể không thể dùng chung một orchestration.

**Mở rộng helper để dùng cho consumer giả định.** Thêm quá nhiều tham số/cấu hình “phòng khi cần” có thể làm API khó hiểu hơn hai bản sao nhỏ đang rõ ràng.

**Bỏ qua versioning của thư viện chung.** Gộp vào package liên ứng dụng không làm các consumer tự nâng phiên bản; chính sách vẫn có thể lệch nếu không có cơ chế cập nhật.

**Cho rằng mọi trùng lặp là phí bảo trì.** Một ít duplication giữa các bounded context độc lập có thể giảm coupling và cho phép mỗi context phát triển đúng nhu cầu của nó.

## 12. Bài tập thực hành: chính sách giao hàng ở hai luồng

Một hệ thống có hai đoạn:

```ts
function shippingForCheckout(amountAfterDiscountVnd: number): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}

function shippingForSubscription(amountAfterDiscountVnd: number): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}
```

**Tình huống A:** Chủ sản phẩm xác nhận checkout một lần và subscription luôn phải dùng **cùng một chính sách phí giao hàng**. Khi đổi ngưỡng, cả hai bắt buộc cùng áp dụng ngay.

**Tình huống B:** Nhóm subscription có chính sách riêng, đang lên kế hoạch miễn phí vận chuyển cho mọi đơn gia hạn từ tháng tới. Hai công thức giống nhau chỉ vì ngẫu nhiên chưa có khác biệt.

Hãy trả lời:

1. Ở mỗi tình huống, đây là trùng cú pháp, trùng thuật toán hay trùng kiến thức nghiệp vụ cần một nguồn duy nhất?
2. Hướng refactoring nhỏ nhất là gì? Nên dùng một hàm chung, một `ShippingPolicy` có version, hay giữ hai hàm riêng?
3. Nếu một bên xét ngưỡng **trước giảm giá**, bên kia xét **sau giảm giá**, có thể dùng ngay một hàm nhận `amountVnd` mà không kiểm tra thêm không?
4. Cần test ở những giá trị và trường hợp nào để phát hiện thay đổi ngưỡng, phép so sánh và phí?
5. Nếu phí giao hàng được ghi vào database trong lúc tạo vận đơn, phần **tính phí** và phần **ghi dữ liệu** có nên gộp thành một hàm chỉ vì hai luồng thực hiện cùng các bước không?

### Hướng giải tham khảo

**Tình huống A:** Cùng một quy tắc được xác nhận, nên ứng viên mạnh là hàm tính phí chung:

```ts
function shippingFeeVnd(
  amountAfterDiscountVnd: number
): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}

function shippingForCheckout(amountAfterDiscountVnd: number): number {
  return shippingFeeVnd(amountAfterDiscountVnd);
}

function shippingForSubscription(amountAfterDiscountVnd: number): number {
  return shippingFeeVnd(amountAfterDiscountVnd);
}
```

Nếu hai wrapper không còn có ý nghĩa riêng và đều nội bộ, có thể dần chuyển caller gọi thẳng hàm chung. Nếu wrapper là API công khai, giữ chúng như adapter giúp bảo toàn tương thích. Không cần class chỉ vì có một điều kiện ngưỡng.

**Tình huống B:** Giữ hai hàm thuộc hai chính sách độc lập. Nếu sau này cả hai thực sự cần dùng một **cơ chế** tính phí có đầu vào policy rõ, hãy đánh giá chia sẻ cơ chế nhưng không ép dùng cùng ngưỡng. Đừng gộp chỉ vì có cùng hai số `500_000` và `30_000` trong thời điểm hiện tại.

**Câu 3:** Không thể xem hai đầu vào `amountVnd` là tương đương nếu một bên là **subtotal trước giảm giá** và bên kia là **afterDiscount**. Phải làm rõ ý nghĩa đầu vào ở tên, kiểu hoặc contract; nếu thật sự khác chính sách, không được gọi là một trách nhiệm thống nhất.

**Câu 4:** Theo hợp đồng hiện tại của ví dụ, kiểm tra ít nhất các giá trị **0**, **499.999**, **500.000**, **500.001**, và đơn có giảm giá làm số tiền vượt qua ngưỡng theo hai hướng. Kết quả mong đợi cho ba giá trị cuối lần lượt là **30.000đ**, **0đ**, **0đ**. Nếu đổi ngưỡng vì yêu cầu mới, test acceptance phải phản ánh quyết định có hiệu lực; nếu chỉ refactor, giữ nguyên kỳ vọng hiện hành.

**Câu 5:** Có thể chia sẻ **hàm thuần tính phí** vì nó không ghi trạng thái. Việc ghi vận đơn cần kiểm tra owner, transaction, thứ tự sự kiện và idempotency riêng. Chỉ gom toàn bộ orchestration nếu **hợp đồng của cả hai luồng thật sự thống nhất**, chứ không vì một vài lời gọi database giống nhau.

## 13. Checklist review trước khi tách mã dùng chung

1. **Hai đoạn thật sự thực hiện cùng trách nhiệm?** Hay chỉ giống về công thức/tên lệnh?
2. **Có cùng lý do thay đổi và cùng owner nghiệp vụ không?** Nếu một bên đổi độc lập, việc chia sẻ sẽ gây coupling gì?
3. **Đầu vào/đầu ra có cùng đơn vị, cách làm tròn và các biên không?** Giá trị thiếu, lỗi và ngoại lệ có tương đương?
4. **Có side effect hoặc trạng thái dùng chung không?** Thứ tự I/O, transaction, retry và idempotency cần được bảo toàn?
5. **Có test trước khi trích xuất không?** Test bao phủ từng caller và những khác biệt hợp lệ chưa?
6. **Tên của hàm/thành phần chung có mô tả một trách nhiệm duy nhất không?** Hay chỉ là `common`, `shared`, `utils`?
7. **Phần khác nhau có được giữ ở đúng nơi không?** Adapter, format, policy và triển khai tích hợp có cần tách riêng?
8. **API mới có đơn giản hơn tổng chi phí cũ không?** Có sinh nhiều cờ, object khổng lồ hoặc dependency vòng không?
9. **Phạm vi chia sẻ có hợp lý không?** Private helper, domain module, package hay service có đúng owner và consumer thật không?
10. **Đã so diff và hợp đồng trước/sau chưa?** Nếu phát hiện bug hoặc yêu cầu mới, đã tách mục tiêu và test khỏi refactoring chưa?
11. **Đã biết khi nào dừng chưa?** Không ép xóa mọi dòng giống nhau nếu chúng là những quyết định độc lập có chủ đích.

**Ghi nhớ:** Mã giống nhau là **tín hiệu để điều tra**, không phải lệnh bắt buộc “đưa vào hàm chung”. Hãy chỉ chia sẻ khi có **một trách nhiệm và một nguồn sự thật cần duy trì thống nhất**. Trích xuất đúng ranh giới giúp giảm sai lệch giữa bản sao; trích xuất sai ranh giới lại tạo phụ thuộc giữa những nghiệp vụ đáng lẽ phải thay đổi độc lập. Quyết định tốt được bảo vệ bằng **ngữ cảnh, hợp đồng, test và bằng chứng về chi phí thay đổi**, không phải số dòng đã xóa.
