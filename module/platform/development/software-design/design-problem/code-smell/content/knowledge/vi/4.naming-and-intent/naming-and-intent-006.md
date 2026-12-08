# Thay tên gọi khi tên cũ không còn phù hợp trách nhiệm hiện tại

Một cái tên từng đúng có thể trở nên sai sau vài lần thay đổi yêu cầu. Hàm `validateOrder` ban đầu chỉ kiểm tra đơn hàng, nhưng về sau còn giữ tồn kho, ghi trạng thái và gửi thông báo. Lớp `DiscountCalculator` ban đầu tính giảm giá, nhưng nay chịu trách nhiệm trả về toàn bộ báo giá. Tên cũ vẫn tồn tại vì các lần sửa trước chỉ tập trung vào việc làm tính năng chạy được.

Khi tên và trách nhiệm không còn khớp nhau, người đọc mã hình thành một kỳ vọng sai. Họ có thể bỏ qua tác động phụ, tìm chức năng ở nhầm nơi, gọi nhầm API hoặc thiết kế test thiếu trường hợp. Trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, bài này thuộc chương **Tên gọi và ý định**. Ta học cách nhận ra sự lệch nghĩa giữa tên gọi và hành vi, kiểm chứng bằng ngữ cảnh, test và lịch sử thay đổi, rồi quyết định **đổi tên, điều chỉnh ranh giới trách nhiệm hay giữ nguyên**.

Tên tốt là một phần của thiết kế: nó truyền đạt trách nhiệm, hợp đồng và những điều người gọi có thể kỳ vọng. Tuy nhiên, đổi tên không tự giải quyết được **Long Method, Large Class, Duplicate Code, Feature Envy hay Shotgun Surgery**. Cần xác định đúng vấn đề trước khi chọn refactoring.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận ra những dấu hiệu cho thấy tên hàm, lớp, biến, kiểu dữ liệu hoặc API đã lỗi thời so với trách nhiệm thực tế.
- Diễn giải hợp đồng hiện tại của một thành phần bằng **đầu vào, kết quả, tác động phụ, lỗi và bất biến nghiệp vụ**.
- Phân biệt **tên sai nhưng trách nhiệm vẫn rõ** với **trách nhiệm đã phình to hoặc trộn lẫn**.
- Chọn tên thể hiện đúng ý định, phân biệt hành động truy vấn, tính toán và thay đổi trạng thái.
- Thực hiện `Rename Variable`, `Rename Function`, `Rename Class` hoặc `Extract Function/Class` có kiểm soát, tránh thay đổi hành vi ngoài ý muốn.
- Đánh giá phạm vi ảnh hưởng tới caller, test, API công khai, dữ liệu lưu trữ, event và tài liệu.
- Dùng bằng chứng từ mã, test và lịch sử thay đổi để quyết định có nên đổi tên ngay hay cần làm rõ yêu cầu trước.

## 2. Vì sao tên có thể từng đúng nhưng nay gây hiểu nhầm?

Trong phát triển phần mềm, trách nhiệm của một thành phần thay đổi theo thời gian. Ví dụ:

| Giai đoạn | Hành vi thực tế | Tên được đặt | Nhận xét |
| --- | --- | --- | --- |
| Ban đầu | Chỉ kiểm tra mã khuyến mãi còn hạn | `validateCoupon` | Tên phản ánh thao tác kiểm tra |
| Sau một yêu cầu mới | Kiểm tra thời hạn và số lần dùng | `validateCoupon` | Vẫn có thể phù hợp nếu không thay đổi dữ liệu |
| Sau yêu cầu khác | Kiểm tra, đánh dấu đã sử dụng và ghi log nghiệp vụ | `validateCoupon` | “validate” không báo trước tác động phụ |
| Sau nhiều lần mở rộng | Kiểm tra, giữ lượt sử dụng, ghi nhận giao dịch và phát sự kiện | `validateCoupon` | Có nguy cơ cả **tên sai** lẫn **trách nhiệm lẫn lộn** |

Vấn đề đáng quan tâm không chỉ là từ ngữ kém đẹp. Người gọi có thể viết:

~~~typescript
if (await couponService.validateCoupon(code, customerId)) {
  // Chỉ muốn biết mã hợp lệ để hiện nút "Áp dụng"
}
~~~

Nếu lời gọi đã tiêu thụ mã, một thao tác đọc trạng thái trên UI có thể làm thay đổi dữ liệu thật. Tên gọi tạo ra *kỳ vọng hàm chỉ kiểm tra* trong khi hành vi đang là *thực thi một nghiệp vụ có tác động phụ*.

Một số nguyên nhân phổ biến làm tên lỗi thời:

1. **Mở rộng phạm vi nghiệp vụ:** từ tính giảm giá riêng lẻ sang tính toàn bộ giá thanh toán.
2. **Thay đổi loại kết quả:** từ trả về số sang trả về báo giá có phí, thời gian dự kiến và điều kiện áp dụng.
3. **Thêm tác động phụ:** từ “check” sang ghi dữ liệu, trừ tiền, gửi email hoặc phát sự kiện.
4. **Di chuyển trách nhiệm:** logic không còn thuộc lớp/đối tượng được tên gọi gợi ý.
5. **Thay đổi ngôn ngữ miền nghiệp vụ:** khái niệm “đơn nháp” được phân biệt với “đơn đã chốt”, nhưng tên cũ vẫn dùng chung.
6. **Thay đổi hợp đồng tích hợp:** một trường từng gọi `status` nay là trạng thái của đối tác, khác trạng thái nghiệp vụ của hệ thống.

Không phải mọi thay đổi đều buộc đổi tên. Nếu hành vi mới vẫn nằm trong ý nghĩa tên hiện tại, tên vẫn có thể dùng tốt. Mục tiêu là **độ đúng của kỳ vọng**, không phải đổi tên sau mỗi ticket.

## 3. Chẩn đoán bằng lời hứa của tên gọi

Hãy coi tên là một lời hứa với người đọc. Đặt năm câu hỏi cho thành phần đang nghi ngờ:

| Khía cạnh | Câu hỏi kiểm chứng | Ví dụ kỳ vọng từ tên |
| --- | --- | --- |
| **Đầu vào** | Tên có nói đúng đối tượng và phạm vi đang xử lý? | `calculateOrderTotal` cần dữ liệu giá của đơn |
| **Đầu ra** | Kết quả thật sự là gì, đơn vị nào, trong giai đoạn nào? | `shippingFeeVnd` là tiền phí bằng VND |
| **Tác động phụ** | Hàm có thay trạng thái, gọi bên ngoài hoặc phát sự kiện không? | `getCoupon` thường được kỳ vọng là truy vấn |
| **Điều kiện/lỗi** | Có thể không có kết quả, trả về lỗi hay ném exception? | `findOrder` có thể trả về `undefined` |
| **Chủ thể chịu trách nhiệm** | Tên có đặt hành vi đúng nơi sở hữu nghiệp vụ? | Chính sách giá không nhất thiết thuộc `Customer` |

Khi tên gọi tạo kỳ vọng sai ở **một** trong các khía cạnh quan trọng, phải xem lại. Đặc biệt, động từ như `get`, `find`, `calculate`, `reserve`, `commit`, `cancel` mang ý nghĩa khác nhau về tác động phụ và tính chắc chắn.

### 3.1. Dùng câu “Thành phần này chịu trách nhiệm…”

Hãy viết một câu hoàn chỉnh, không dùng tên hiện tại:

> “Phương thức này nhận giỏ hàng, áp dụng chính sách giảm giá và phí vận chuyển hiện hành, rồi trả về tổng tiền khách cần xác nhận; nó không lưu đơn.”

Tiếp theo so câu đó với tên `calculateDiscount`. Lệch nghĩa rõ ràng: phương thức không chỉ tính giảm giá. Tên sát nghĩa hơn có thể là `calculateCheckoutTotal` hoặc `calculatePayableTotalVnd`, tùy hợp đồng chính xác.

Đừng chọn tên theo những gì bạn **muốn** hàm làm trong tương lai. Hãy xác nhận nó **đang** làm gì và nghiệp vụ **muốn giữ lại** điều gì.

### 3.2. Phân biệt tên không rõ với trách nhiệm chưa rõ

Một tên mơ hồ như `process` chưa chắc chứng tỏ hàm có nhiều trách nhiệm; có thể chỉ cần đọc hợp đồng rồi đặt tên cụ thể hơn.

Ngược lại, một tên rất dài như `validateReserveChargeAndNotifyOrder` mô tả nhiều hành động nhưng vẫn có thể che giấu một thiết kế kém gắn kết. Đổi tên thành tên dài hơn chưa giải quyết việc nhiều trách nhiệm bị ép vào cùng một nơi.

Tiêu chí là **các lý do thay đổi**: nếu yêu cầu thanh toán, tồn kho và thông báo đều bắt buộc sửa một phương thức vì logic bị trộn, nên xem xét tách trách nhiệm trước hoặc cùng với đổi tên.

## 4. Ví dụ 1: Tên hàm cũ chỉ còn nói một phần trách nhiệm

Giả sử một ứng dụng thương mại điện tử trước đây chỉ tính tổng tiền hàng sau giảm giá. Tên `calculateDiscount` được giữ lại, trong khi hiện tại hàm đã cộng thêm phí giao hàng và thuế. Để tập trung vào chủ đề đặt tên, giả sử các số tiền đã được chuẩn hóa theo VND và hàm là phép tính thuần.

~~~typescript
type CheckoutAmounts = {
  itemsSubtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
};

// Tên gây hiểu nhầm: trả về tổng phải trả, không phải số tiền giảm giá.
function calculateDiscount(input: CheckoutAmounts): number {
  return Math.max(
    0,
    input.itemsSubtotalVnd -
      input.discountVnd +
      input.shippingFeeVnd +
      input.taxVnd
  );
}
~~~

Một caller mới có thể nhầm kết quả này là mức giảm giá và hiển thị sai. Phép tính hiện tại minh họa công thức nghiệp vụ giả định; trong hệ thống thật, cách áp thuế, phí và giới hạn giảm giá phải được xác nhận theo chính sách cụ thể.

Nếu đã kiểm chứng rằng trách nhiệm của hàm là **tính số tiền phải trả**, chỉ cần đổi tên:

~~~typescript
function calculatePayableTotalVnd(input: CheckoutAmounts): number {
  return Math.max(
    0,
    input.itemsSubtotalVnd -
      input.discountVnd +
      input.shippingFeeVnd +
      input.taxVnd
  );
}
~~~

Sau đó cập nhật các lời gọi còn dùng tên cũ:

~~~typescript
const payableTotalVnd = calculatePayableTotalVnd({
  itemsSubtotalVnd: 500_000,
  discountVnd: 50_000,
  shippingFeeVnd: 25_000,
  taxVnd: 0,
});
// payableTotalVnd === 475_000
~~~

Điều được cải thiện là **khả năng dự đoán ý nghĩa kết quả**. Trong một refactoring đổi tên thuần túy, thân hàm, input, output và side effect phải giữ nguyên. Nếu phát hiện công thức hiện tại sai quy tắc nghiệp vụ, đó là **thay đổi hành vi riêng**, cần test và mô tả rõ ràng.

### 4.1. Khi nào không nên chỉ đổi tên?

Nếu thực tế `calculateDiscount` vừa truy cập database, cập nhật mã khuyến mãi đã dùng, lưu đơn và gửi email, đặt tên `calculatePayableTotalVnd` vẫn sai vì che giấu side effect. Cần nhận diện các trách nhiệm và quyết định nơi chia tách hợp lý.

Sơ đồ quyết định:

~~~mermaid
flowchart TD
    A["Tên có khớp hành vi hiện tại?"] -->|Có| B["Giữ tên; kiểm tra vấn đề khác"]
    A -->|Không| C{"Trách nhiệm có rõ và nhất quán?"}
    C -->|Có| D["Đổi tên dựa trên hợp đồng đã xác minh"]
    C -->|Chưa| E["Lần theo caller, side effect và yêu cầu"]
    E --> F{"Có nhiều lý do độc lập để thay đổi?"}
    F -->|Có| G["Tách trách nhiệm, rồi đặt tên cho từng phần"]
    F -->|Không| D
    D --> H["Kiểm chứng caller, test và hợp đồng ngoài"]
    G --> H
~~~

Tách trách nhiệm **không có nghĩa** phải chia mọi hàm dài. Có những hàm điều phối nhiều bước của **một use case** và nên giữ nhiệm vụ điều phối, với tên đúng như `placeOrder` hay `completeCheckout`.

## 5. Ví dụ 2: Tên “validate” che giấu thay đổi trạng thái

Xét một đoạn mã giả định:

~~~typescript
class CouponService {
  async validateCoupon(
    code: string,
    customerId: string
  ): Promise<boolean> {
    const coupon = await this.repository.findByCode(code);

    if (!coupon || coupon.usedBy.includes(customerId)) {
      return false;
    }

    await this.repository.markUsed(code, customerId);
    await this.events.publish({
      type: "CouponRedeemed",
      code,
      customerId,
    });

    return true;
  }
}
~~~

Ở đây, `validateCoupon` **không phải chỉ xác thực**. Nó còn ghi nhận việc đổi mã và phát sự kiện. Đây là một dấu hiệu đáng điều tra vì người đọc có thể gọi hàm nhiều lần với mục đích “kiểm tra”, gây tiêu thụ mã ngoài dự kiến.

Có hai hướng, phải lựa chọn theo yêu cầu nghiệp vụ:

**Hướng A – một hành động nghiệp vụ duy nhất:** Nếu hợp đồng yêu cầu thao tác nguyên tử “thử đổi mã và ghi nhận kết quả”, tên như `tryRedeemCoupon` diễn đạt chính xác hơn `validateCoupon`. Việc đổi tên phải đi kèm xác nhận khả năng gọi lại, giao dịch, tính idempotent và ngữ nghĩa khi thất bại.

**Hướng B – người dùng cần cả kiểm tra lẫn đổi mã:** Tách hàm truy vấn trạng thái khỏi hành động thay đổi trạng thái:

~~~typescript
interface CouponService {
  checkCouponEligibility(
    code: string,
    customerId: string
  ): Promise<CouponEligibility>;

  redeemCoupon(
    code: string,
    customerId: string,
    requestId: string
  ): Promise<CouponRedemption>;
}
~~~

Ở hướng B, `checkCouponEligibility` không tiêu thụ mã. `redeemCoupon` mới thực hiện việc đổi mã; nó phải kiểm tra lại điều kiện trong bước ghi nhận để tránh lỗi đua khi hai yêu cầu cùng dùng mã. Ví dụ chữ ký chỉ thể hiện ranh giới, không tự bảo đảm giao dịch hay idempotency.

**Kết luận chẩn đoán:** tên cũ là một triệu chứng. Nếu trách nhiệm thật sự cần tách thành đọc và ghi, chỉ `Rename Function` sẽ không đủ để bảo vệ hành vi.

## 6. Chọn tên theo hành vi và ý định

Tên nên đủ cụ thể để người đọc biết **thứ đang được xử lý, kết quả hoặc hành động, phạm vi nghiệp vụ và đơn vị khi cần**.

| Tên dễ hiểu nhầm | Vấn đề | Tên gợi ý sau khi xác minh |
| --- | --- | --- |
| `getPrice` | Lấy giá niêm yết, giá sau giảm hay tổng phải trả? | `getListedPriceVnd` / `calculatePayableTotalVnd` |
| `checkOrder` | Kiểm tra gì, có lưu dữ liệu hay không? | `validateOrderInput` / `confirmOrder` |
| `save` | Lưu bản nháp, cập nhật trạng thái hay ghi sự kiện? | `saveDraftOrder` / `markOrderPaid` |
| `calculateDiscount` | Kết quả thực tế là tổng tiền | `calculatePayableTotalVnd` |
| `userInfo` | Hồ sơ người dùng, thông tin định danh hay quyền truy cập? | `customerProfile` / `identityClaims` |
| `processPayment` | Có tạo yêu cầu, thu tiền hay hoàn tiền? | `authorizePayment` / `capturePayment` / `refundPayment` |
| `isValid` | Hợp lệ theo quy tắc nào? | `isShippingAddressSupported` |
| `status` | Trạng thái đơn hay mã trạng thái đối tác? | `orderStatus` / `carrierStatusCode` |

Các tên bên phải là **ứng viên dựa trên từng cách hiểu**, không phải bộ tên cần áp dụng đồng loạt. Chẳng hạn, `capturePayment` có ý nghĩa riêng với cổng thanh toán và không thể dùng thay `authorizePayment` nếu hai giai đoạn khác nhau.

### 6.1. Động từ cho hàm có thể có tác động phụ

- `find...`: tìm kiếm, có thể không có kết quả.
- `get...`: truy xuất giá trị; cần làm rõ khả năng lỗi hoặc truy cập mạng nếu ảnh hưởng người gọi.
- `calculate...` / `derive...`: tính từ dữ liệu đầu vào, thường gợi ý không tạo side effect nghiệp vụ.
- `validate...` / `check...`: kiểm tra điều kiện; nên biểu diễn rõ quy tắc.
- `create...` / `reserve...` / `commit...` / `redeem...` / `cancel...`: hành động đổi trạng thái hoặc tạo tài nguyên.
- `publish...` / `send...`: phát sự kiện hoặc giao tiếp với hệ thống ngoài.

Không có quy tắc ngôn ngữ buộc mọi dự án dùng động từ đúng một cách. Quan trọng là **quy ước nhất quán** và những lời hứa quan trọng như “đọc” so với “ghi” được phản ánh rõ.

### 6.2. Danh từ cho lớp, kiểu và biến

Tên lớp nên mô tả trách nhiệm lâu dài: `ShippingQuoteCalculator` để tính báo giá vận chuyển; `ShippingLabelPublisher` để phát hành nhãn vận chuyển. Một lớp tên `CommonManager` hoặc `Util` thường không giúp hiểu lý do thay đổi, nhưng không được tự kết luận đó là Large Class chỉ từ tên.

Tên biến phải phản ánh **giá trị đang chứa**, không phản ánh lịch sử triển khai. Nếu biến `discount` nay chứa **số tiền phải trả** thì hãy đổi thành `payableTotalVnd` sau khi xác minh nguồn dữ liệu và tác dụng của từng caller.

### 6.3. Tên hàm và từ vựng miền nghiệp vụ

Cùng một từ “đơn hàng” có thể có nhiều trạng thái: giỏ hàng, báo giá, đơn nháp, đơn đã chốt, đơn đã thanh toán. Trong nghiệp vụ, `quoteOrder`, `placeOrder`, `confirmOrder` và `capturePayment` có thể là các hành động khác nhau. Khi chọn tên, thống nhất với thuật ngữ mà product, QA và vận hành đang dùng.

Tránh “tên đúng ở góc nhìn kỹ thuật nhưng sai ở domain”. Chẳng hạn `updateRecord` nói được thao tác database nhưng không nói ý nghĩa nghiệp vụ bằng `confirmOrder`.

## 7. Nhận diện dấu hiệu tên lỗi thời từ luồng sử dụng

Đừng chỉ quét toàn bộ repository để tìm tên “xấu”. Hãy bắt đầu từ yêu cầu và đường chạy cụ thể.

Giả sử ticket có nội dung:

> Màn hình xem trước thanh toán phải hiển thị tổng khách cần trả sau khuyến mãi, phí vận chuyển và thuế. Hệ thống đang gọi `calculateDiscount` và hiển thị kết quả dưới nhãn “Tiền giảm giá”.

Đọc từ bên ngoài vào trong:

~~~mermaid
flowchart LR
    UI["Checkout UI"] --> API["Preview API"]
    API --> PR["PricingService.calculateDiscount"]
    PR --> R["Giá trị thực: payable total"]
    R --> UI
~~~

Từ luồng này có hai giả thuyết độc lập:

1. **Tên hàm làm caller hiểu sai kết quả.** Bằng chứng: thân hàm trả về tổng phải trả nhưng tên chứa `Discount`.
2. **Nhãn UI dùng sai giá trị.** Bằng chứng: trường hiển thị “Tiền giảm giá” nhưng nhận tổng phải trả. Đây là lỗi ghép dữ liệu hoặc mô hình trình bày, **đổi tên hàm một mình không sửa được**.

Cần kiểm tra các caller khác trước khi refactor. Nếu caller thứ hai đang dựa vào hành vi cũ bằng một cách ngầm, thay đổi tên có thể bộc lộ thêm vấn đề trong contract.

### Phiếu ghi bằng chứng

| Trường | Nội dung ví dụ |
| --- | --- |
| Thành phần | `PricingService.calculateDiscount` |
| Trách nhiệm được tên gợi ý | Tính mức giảm giá |
| Hành vi quan sát | Trả về tổng phải trả đã cộng phí và thuế |
| Phạm vi sử dụng | Preview API, xác nhận đơn, báo cáo nội bộ |
| Rủi ro | Caller hiểu sai giá trị; test và tài liệu diễn giải khác nhau |
| Nguồn kiểm chứng | Thân hàm, caller, assertion test, yêu cầu sản phẩm |
| Hướng xử lý | Đặt tên theo payable total; sửa phép gán/nhãn sai riêng |
| Điểm cần hỏi thêm | Tổng đã gồm những loại thuế nào? Là giá chốt hay giá dự kiến? |

Điểm mạnh của phiếu là **tách điều đã thấy khỏi điều cần xác minh**.

## 8. Liên hệ giữa tên lệch nghĩa và các code smell

Tên gọi sai có thể che lấp một vấn đề thiết kế sâu hơn. Hãy kiểm chứng thay vì áp cùng một cách sửa cho mọi trường hợp.

| Code smell | Tên lệch nghĩa xuất hiện thế nào? | Cần làm gì trước khi chọn refactoring? |
| --- | --- | --- |
| **Long Method** | `validateOrder` vừa kiểm tra, tính giá, gọi thanh toán và phát sự kiện | Xác định phần điều phối hợp lệ và phần quyết định nên tách; đặt tên rõ cho từng phần |
| **Large Class** | `CustomerManager` quản lý hồ sơ, giảm giá, vận chuyển và thông báo | Xem các lý do thay đổi có độc lập không; `Extract Class` khi có ranh giới trách nhiệm thực |
| **Duplicate Code** | Hai hàm `calculateCurrentPrice` và `calculateLegacyPrice` có logic giống nhau | Xác minh chính sách có thực sự giống và có cùng thời điểm hiệu lực không |
| **Feature Envy** | `OrderFormatter` đọc sâu dữ liệu `Customer` rồi tự quyết định xếp hạng khách | Xem quy tắc thuộc nơi nào; cân nhắc `Move Function` hoặc một policy rõ ràng |
| **Shotgun Surgery** | Một thuật ngữ đổi làm nhiều nơi phải chỉnh điều kiện cùng nghĩa | Tìm quyết định nghiệp vụ trùng lặp, phân biệt đổi tên hàng loạt với thay đổi logic thật |

**Lưu ý:** Một `Rename Symbol` làm nhiều file thay đổi vì cập nhật tham chiếu **không tự chứng minh Shotgun Surgery**. Dấu hiệu cần quan tâm là **một thay đổi khái niệm nhỏ buộc sửa nhiều chỗ triển khai độc lập** vì quy tắc hoặc trách nhiệm phân tán.

### Đổi tên có làm “hết” code smell không?

- Với **Misleading Name**, đổi tên đúng có thể xử lý trực tiếp vấn đề hiểu sai.
- Với **Long Method/Large Class**, tên mới có thể giúp mô tả hiện trạng nhưng không tự cải thiện cấu trúc.
- Với **Duplicate Code**, tên rõ giúp thấy các quy tắc khác biệt; việc gộp code cần bằng chứng cùng ngữ nghĩa.
- Với **Feature Envy**, đổi tên lớp không chuyển trách nhiệm tới nơi thích hợp.
- Với **Shotgun Surgery**, đổi tên đơn thuần không gom các quyết định đang nằm rải rác.

Chọn refactoring sau khi đã xác minh **nguyên nhân và tác động bảo trì**.

## 9. Quy trình đổi tên an toàn trong mã nội bộ

Khi hợp đồng đã rõ và chỉ cần đổi tên, có thể theo quy trình sau:

1. **Chụp lại trách nhiệm hiện tại:** ghi ngắn gọn input, output, side effect, precondition và failure mode.
2. **Xác minh các caller:** tìm mọi vị trí sử dụng, bao gồm test, dependency injection, reflection, serialization và cấu hình nếu có.
3. **Chọn tên mới theo ý định:** ưu tiên từ vựng domain đang được thống nhất; tránh đưa chi tiết triển khai nhất thời vào public name.
4. **Đặt test bảo vệ hành vi hiện tại:** dùng regression test, test ở boundary và case phản ánh lỗi dễ xảy ra.
5. **Thực hiện rename bằng công cụ hiểu ngôn ngữ:** IDE/LSP `Rename Symbol` thường cập nhật đúng các tham chiếu tĩnh hơn tìm-thay chuỗi.
6. **Kiểm tra điểm nằm ngoài phân tích tĩnh:** string key, JSON field, reflection, SQL raw, cấu hình, template, tài liệu, event name.
7. **Chạy kiểm tra phù hợp:** compile/typecheck, unit test, integration test tại các boundary có liên quan; xem diff để loại trừ sửa nhầm.
8. **Review sự thay đổi về ý nghĩa:** ghi rõ “chỉ đổi tên” nếu đúng; nếu phát hiện cần thay logic, tách thành thay đổi có test và lý do riêng.

Trong bối cảnh dự án TypeScript, ví dụ đổi tên biến/hàm nội bộ:

~~~diff
- const discount = calculateDiscount(input);
- return { total: discount };
+ const payableTotalVnd = calculatePayableTotalVnd(input);
+ return { total: payableTotalVnd };
~~~

Giả sử kết quả `total` của API hiện tại vẫn được giữ nguyên để không đổi contract ngoài. Đây là **rename nội bộ**, trong khi việc đặt tên trường JSON của API là một quyết định khác về tương thích.

### Vì sao không tìm-thay toàn bộ từ “discount”?

Từ `discount` có thể xuất hiện ở nơi **thực sự biểu diễn giảm giá**. Thay tất cả có thể biến `discountVnd` (đúng nghĩa) thành `payableTotalVnd` (sai nghĩa), làm hỏng định dạng, nhãn và lời gọi. Cần thay **symbol có trách nhiệm đã đổi**, không thay mọi chuỗi trùng chữ.

## 10. Đổi tên public API, dữ liệu và event: không chỉ là refactoring nội bộ

Tên trong mã nguồn nội bộ khác với tên đã trở thành **hợp đồng của bên sử dụng**. Trong nhiều trường hợp, một rename có thể là breaking change dù phép tính không đổi.

| Thành phần được đổi tên | Người dùng hợp đồng | Rủi ro |
| --- | --- | --- |
| Hàm `private` trong một lớp | Code trong phạm vi lớp | Thường thấp nếu tham chiếu tĩnh được cập nhật đầy đủ |
| Exported function của một package | Các package/app khác | Có thể không compile nếu đổi tên mà không có alias |
| Endpoint HTTP hoặc query parameter | Frontend, mobile, đối tác | Caller cũ nhận lỗi hoặc bỏ qua tham số |
| Trường JSON | Consumer, cache, report | Deserialize hoặc mapping lệch nghĩa |
| Cột database | ORM, truy vấn raw, job, BI | Job cũ thất bại, migration/rollout cần phối hợp |
| Tên event/topic | Producer, consumer, routing | Consumer không nhận event hoặc hiểu sai schema |
| Metric/log field | Dashboard, alert, truy vấn vận hành | Mất biểu đồ/cảnh báo hoặc đứt quan sát |

### 10.1. Mẫu chuyển đổi tương thích cho thư viện nội bộ

Giả sử có nhiều package đang dùng `calculateDiscount`. Nếu không thể đổi toàn bộ caller cùng lúc, có thể giữ alias tạm trong giai đoạn chuyển đổi:

~~~typescript
export function calculatePayableTotalVnd(
  input: CheckoutAmounts
): number {
  return Math.max(
    0,
    input.itemsSubtotalVnd -
      input.discountVnd +
      input.shippingFeeVnd +
      input.taxVnd
  );
}

/**
 * @deprecated Use calculatePayableTotalVnd.
 * Tên cũ không phản ánh ý nghĩa kết quả.
 */
export function calculateDiscount(
  input: CheckoutAmounts
): number {
  return calculatePayableTotalVnd(input);
}
~~~

Ở ví dụ này, alias giữ nguyên chữ ký và hành vi cũ. **Chỉ dùng khi hành vi cũ vốn đã là tính tổng phải trả.** Nếu caller nào đó cần **số tiền giảm giá thật**, alias sẽ tiếp tục trả kết quả không phù hợp; cần sửa caller theo nhu cầu, không chỉ đổi tên.

Alias tạm thời giảm rủi ro deploy, nhưng phải có kế hoạch cập nhật caller và xóa tên cũ đúng chính sách versioning của hệ thống. Không để hai tên sống mãi khiến người dùng hoang mang.

### 10.2. Mẫu thay đổi trường JSON qua giai đoạn chuyển tiếp

Giả sử contract hiện tại xuất field `total` nhưng muốn dùng `payableTotalVnd` chính xác hơn. Trong quá trình chuyển tiếp **nếu yêu cầu tương thích cho phép**, có thể xuất cả hai:

~~~json
{
  "total": 475000,
  "payableTotalVnd": 475000
}
~~~

Các bước cần quyết định với chủ hợp đồng:

- Client cũ còn đọc `total` không, và trong bao lâu?
- Có thể thêm field mới mà không làm hỏng bộ kiểm tra schema nghiêm ngặt không?
- Bản ghi lịch sử, báo cáo và mobile app đã phát hành có dùng field cũ không?
- Có dùng phiên bản API hoặc cách phát hành `expand → migrate → contract` không?
- Khi bỏ field cũ, cần thông báo và đo tiến độ chuyển đổi bằng gì?

Không nên xuất hai field với **ngữ nghĩa khác nhau** chỉ để giữ tên. Nếu `total` trong API cũ vốn nghĩa là *tổng chưa có phí*, thì sao chép giá trị *tổng phải trả* vào field đó là đổi hợp đồng, không phải rename.

### 10.3. Đổi tên cột database và event

Đổi cột `discount_amount` thành `payable_total_vnd` cần xác minh nội dung cột thực tế ở **mọi bản ghi**, kể cả bản ghi cũ. Nếu dữ liệu lịch sử lưu số tiền giảm thật, việc chỉ đổi tên cột khiến toàn bộ lịch sử bị diễn giải sai. Có thể cần thêm cột mới và migrate dữ liệu theo quy tắc có kiểm chứng.

Với tên event như `OrderValidated` nhưng thực chất đã **thanh toán hoàn tất**, đổi thành `OrderPaid` chỉ hợp lý nếu event được phát **sau khi thanh toán thành công**. Nếu có consumer đang hiểu `OrderValidated` chỉ là điều kiện hợp lệ trước thanh toán, không thể tự xem hai event tương đương.

**Quy tắc:** Rename trong code có thể không đổi hành vi; rename của dữ liệu và giao thức còn liên quan đến **ý nghĩa xuyên phiên bản**.

## 11. Test cần chứng minh điều gì khi rename?

Test cho một refactoring đổi tên nên chứng minh **hành vi không đổi**; test cho sửa lỗi nghiệp vụ phải xác nhận **hành vi mong muốn mới**. Trộn hai mục tiêu sẽ khó tìm nguyên nhân khi test thất bại.

### 11.1. Unit test cho trách nhiệm tính toán

Với ví dụ tính tổng phải trả:

~~~typescript
describe("calculatePayableTotalVnd", () => {
  it.each([
    [
      "không giảm giá và không phí",
      { itemsSubtotalVnd: 100_000, discountVnd: 0,
        shippingFeeVnd: 0, taxVnd: 0 },
      100_000,
    ],
    [
      "có giảm giá và phí vận chuyển",
      { itemsSubtotalVnd: 500_000, discountVnd: 50_000,
        shippingFeeVnd: 25_000, taxVnd: 0 },
      475_000,
    ],
    [
      "giảm giá lớn hơn giá trị đơn trong công thức ví dụ",
      { itemsSubtotalVnd: 100_000, discountVnd: 200_000,
        shippingFeeVnd: 0, taxVnd: 0 },
      0,
    ],
  ] as const)("%s", (_label, input, expected) => {
    expect(calculatePayableTotalVnd(input)).toBe(expected);
  });
});
~~~

Ba case này minh họa rằng **rename không đổi kết quả của công thức đã có**. Hệ thống thực còn cần xác nhận tính hợp lệ của input, xử lý tiền tệ và chính sách thuế; không nên coi công thức ví dụ là đặc tả kế toán chung.

### 11.2. Contract test cho nơi bên ngoài nhìn thấy tên

- Với exported function: kiểm tra package public có alias/chữ ký đã hứa trong giai đoạn chuyển đổi.
- Với API: test response JSON gồm đúng các trường, ý nghĩa và cách chuyển đổi phiên bản.
- Với database: migration test xác nhận bản ghi trước và sau có cùng ý nghĩa nghiệp vụ.
- Với event: consumer contract test xác nhận producer/consumer hiểu cùng tên và schema.
- Với UI: test màn hình xác nhận nhãn “Tổng thanh toán” gắn với `payableTotalVnd`, không nhầm thành “Tiền giảm giá”.

Trong trường hợp chỉ sửa tên hàm `private`, có thể đủ với compile/typecheck và test hiện có; không cần viết một test vô nghĩa chỉ để assert tên. Đặt test nơi chúng bảo vệ **hợp đồng hoặc hành vi có nguy cơ thay đổi**.

### 11.3. Kiểm tra phạm vi đổi tên trong diff

Sau thao tác rename, hỏi:

| Câu hỏi | Vì sao cần hỏi |
| --- | --- |
| Có dòng logic nào vô tình thay đổi ngoài tên không? | Đảm bảo đây thật sự là refactoring thuần túy |
| Những test thay tên có còn assert cùng ý nghĩa không? | Tránh “test xanh” nhưng tên assertion đã sai |
| Có string key, reflection, DI token hoặc config còn tên cũ không? | Tool rename tĩnh có thể không phát hiện |
| Có caller cần dữ liệu khác với tên mới mô tả không? | Phát hiện lệch nghĩa đã tồn tại trước rename |
| Có consumer ngoài repository đang dùng contract không? | Tránh đánh giá thiếu phạm vi ảnh hưởng |
| Có đường rollback hoặc thời gian chuyển tiếp rõ không? | Cần khi đổi API, event, schema đã triển khai |

Một diff thay đổi rất nhiều file vì cập nhật tham chiếu có thể hợp lý. Hãy đánh giá **rủi ro thay đổi hợp đồng và logic**, không chỉ số dòng của diff.

## 12. Dùng chỉ số và lịch sử thay đổi để ưu tiên

Chỉ số không thay thế việc hiểu trách nhiệm, nhưng giúp quyết định thành phần nào đáng đọc kỹ:

| Tín hiệu | Câu hỏi đặt ra | Giới hạn |
| --- | --- | --- |
| Số lượng caller | Bao nhiêu nơi phụ thuộc vào tên/hợp đồng này? | Nhiều caller có thể là một abstraction tốt |
| Tần suất thay đổi | Tên vẫn như cũ nhưng thân hàm đã đổi qua bao nhiêu lần? | Churn cao không chứng minh tên sai |
| Change coupling | Những file nào thường phải đổi chung khi trách nhiệm này mở rộng? | Commit gộp nhiều việc dễ tạo tín hiệu giả |
| Độ dài/độ phức tạp | Hàm có chứa nhiều quyết định khó diễn đạt bằng một tên không? | Hàm điều phối dài vẫn có thể có một trách nhiệm |
| Số side effect và dependency | Tên có che giấu thao tác ghi hay network không? | Side effect có thể là bản chất hợp lệ của action |
| Lỗi do hiểu nhầm | Bug xuất phát từ việc caller dùng sai kết quả/hành động? | Cần đối chiếu ticket, test và mã thực tế |

Ví dụ, nếu `validateCoupon` bị sửa trong các ticket “tiêu thụ mã”, “ghi sự kiện” và “thống kê sử dụng”, đó là tín hiệu nên xem lại trách nhiệm và tên. Tuy nhiên cần kiểm tra code path thực tế, vì cùng một hàm được chạm tới nhiều lần không tự chứng minh thiết kế sai.

## 13. Những bẫy thường gặp

### Bẫy 1: “Tên dài hơn chắc chắn rõ hơn”

`calculateDiscountAndShippingAndTaxAndTotal` liệt kê thao tác nhưng không biểu thị đâu là **trách nhiệm chính**. Nếu hàm chỉ trả tổng phải trả, `calculatePayableTotalVnd` có thể rõ hơn. Nếu hàm làm nhiều quyết định độc lập, cần cân nhắc tách, không đặt tên dài vô hạn.

### Bẫy 2: Đổi tên mà không đọc người gọi

`getUserStatus` có thể trả về trạng thái tài khoản ở một nơi và trạng thái phiên đăng nhập ở nơi khác. Đổi thành `getAccountStatus` mà không đọc caller có thể làm hợp đồng khó hiểu hơn hoặc bỏ sót một chức năng khác.

### Bẫy 3: Đổi tên để che giấu tác động phụ

Đổi `validateCoupon` thành `processCoupon` vẫn không nói được có tiêu thụ mã, ghi thanh toán hay chỉ kiểm tra. Khi side effect quan trọng, tên hành động phải có ý nghĩa cụ thể; có thể cần tách read/write.

### Bẫy 4: Nhầm sửa tên với sửa nghiệp vụ

Nếu `calculateDiscount` tính tổng sai, rename thành `calculatePayableTotalVnd` không khiến phép tính đúng. Cần test và thay logic theo tiêu chí chấp nhận riêng. Tách hai thay đổi giúp review dễ kiểm soát.

### Bẫy 5: Dùng cùng tên cho những quy tắc khác thời điểm

`calculateOrderTotal` cho đơn mới và `calculateOrderTotal` cho đơn lịch sử có thể khác chính sách thuế/giảm giá. Hãy diễn đạt thời điểm hiệu lực và bất biến dữ liệu. Đừng gộp code vì tên giống nhau nếu trách nhiệm khác nhau.

### Bẫy 6: Đổi tên public contract không có kế hoạch

Một public enum `PAID` có thể được ghi trong database hoặc event. Đổi tên ở mã mà không migrate dữ liệu và kiểm tra consumer có thể gây lỗi âm thầm. Cần phân biệt **symbol nội bộ** và **giá trị serialized**.

### Bẫy 7: Đổi tên theo sở thích cá nhân

Thay `customer` thành `client` chỉ vì nghe chuyên nghiệp hơn, trong khi toàn bộ domain dùng “customer”, làm tăng chi phí đọc hiểu. Nên thống nhất với từ vựng nghiệp vụ và thực tế team dùng; không thay tên hàng loạt thiếu lý do.

## 14. Bài tập thực hành

### Bài tập A: Rename hay Extract?

~~~typescript
async function validateOrder(order: Order) {
  ensureItemsAvailable(order);
  await inventory.reserve(order);
  await payment.capture(order);
  await notifications.sendOrderConfirmed(order);
}
~~~

**Câu hỏi:** Đổi tên thành `confirmOrder` đã đủ chưa?

**Gợi ý:** Tên mới có thể thể hiện hành động hơn `validateOrder`, nhưng vẫn cần xem đây có phải một use case điều phối rõ ràng không, các thao tác có đảm bảo transaction/compensation không và logic ở mỗi bước nằm đúng nơi không. Không kết luận phải tách chỉ dựa vào bốn dòng hoặc số dependency; cần kiểm chứng thứ tự và tác động phụ.

### Bài tập B: Giữ đúng nghĩa trường dữ liệu

Cột `discount_amount` được một job mới dùng để ghi **tổng tiền khách phải trả**, trong khi dữ liệu cũ vẫn ghi số tiền giảm thực.

**Câu hỏi:** Có nên rename cột thành `payable_total_vnd`?

**Gợi ý:** Không rename trực tiếp. Cột đang trộn **hai loại dữ liệu có ý nghĩa khác nhau**. Cần làm rõ quy tắc theo phiên bản dữ liệu, sửa nguồn ghi, cân nhắc cột mới và migration có kiểm chứng. Đổi tên đơn thuần không biến dữ liệu cũ thành đúng nghĩa.

### Bài tập C: Khi tên cũ vẫn còn phù hợp

`calculateShippingFee` trước đây chỉ áp phí cố định, nay áp bảng giá theo khối lượng và khu vực nhưng vẫn chỉ trả phí giao hàng.

**Câu hỏi:** Có bắt buộc đổi tên vì thuật toán phức tạp hơn không?

**Gợi ý:** Không. Nếu hợp đồng vẫn là tính phí giao hàng và các caller hiểu đúng, tên cũ vẫn phản ánh trách nhiệm. Có thể cần test cho quy tắc mới hoặc tách logic phức tạp, nhưng chưa có bằng chứng nên đổi tên.

### Bài tập D: Hiểu sai động từ

`getCouponEligibility` hiện làm dấu coupon là “đã dùng”. UI gọi phương thức khi render nút “Áp dụng”.

**Câu hỏi:** Đâu là rủi ro và cách bắt đầu điều tra?

**Gợi ý:** Người gọi tin rằng đây là thao tác đọc. Kiểm tra effect khi render, số lần gọi, retry, transaction và nhu cầu kiểm tra trước khi đổi mã. Cần hợp đồng read-only cho bước xem trước hoặc rename thành hành động đổi mã nếu đó là nghiệp vụ thực; có thể phải tách trách nhiệm.

### Bài tập E: Refactoring tác động nhiều file

IDE đổi tên `calculateDiscount` thành `calculatePayableTotalVnd` và sửa 47 tham chiếu, trong đó có nhiều test. Một reviewer kết luận đây là Shotgun Surgery.

**Câu hỏi:** Kết luận này đã đủ bằng chứng chưa?

**Gợi ý:** Chưa. Một rename symbol được công cụ cập nhật đồng bộ có thể hợp lý. Shotgun Surgery đáng nghi khi **một quyết định nghiệp vụ nhỏ** phải chỉnh ở nhiều logic triển khai độc lập. Phân biệt sửa tham chiếu của rename với thay đổi quy tắc phân tán.

## 15. Checklist trước khi kết luận cần đổi tên

- [ ] Tôi có thể giải thích **trách nhiệm hiện tại** mà không dựa vào tên cũ.
- [ ] Tôi xác nhận đầu vào, đầu ra, side effect, lỗi và bất biến liên quan.
- [ ] Tôi đã đọc ít nhất các caller thuộc luồng nghiệp vụ đang thay đổi.
- [ ] Tôi phân biệt **tên sai** với **trách nhiệm bị trộn hoặc thay đổi sai**.
- [ ] Tôi chọn tên mới theo thuật ngữ domain và kỳ vọng thực tế của người gọi.
- [ ] Tôi xác nhận tên mới diễn đạt đúng thao tác đọc, tính toán hay ghi.
- [ ] Tôi không dùng rename để che giấu một bug hoặc thay đổi hành vi.
- [ ] Tôi biết tên đang là symbol nội bộ hay hợp đồng API/database/event bên ngoài.
- [ ] Tôi đã đánh giá tác động tới test, serialization, cấu hình và consumer khác phiên bản.
- [ ] Tôi đã kiểm tra diff và chạy các test phù hợp với phạm vi.
- [ ] Tôi có lý do cụ thể nếu chọn **giữ nguyên tên**.

**Ghi nhớ:** Tên tốt phải nói đúng về trách nhiệm **hôm nay**, đồng thời đủ ổn định để không phải thay theo chi tiết triển khai nhất thời. Khi tên cũ không còn phù hợp, hãy chẩn đoán xem vấn đề nằm ở cách diễn đạt hay ở chính ranh giới trách nhiệm. Đổi tên có kiểm chứng làm mã dễ đọc và giảm hiểu nhầm; khi vấn đề sâu hơn, cần refactoring cấu trúc và test bảo vệ hành vi thay vì chỉ thay chữ.
