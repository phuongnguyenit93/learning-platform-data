# Giữ trùng lặp có chủ đích khi hai phần có hướng thay đổi độc lập

Hai đoạn mã có cùng biểu thức, cùng cấu trúc vòng lặp hay cùng kết quả **chưa chắc thuộc cùng một quy tắc nghiệp vụ**. Việc trích xuất chúng thành một hàm dùng chung có thể giúp giảm số dòng ở thời điểm hiện tại, nhưng cũng có thể khiến hai chức năng vốn độc lập phải chỉnh sửa và triển khai cùng nhau khi yêu cầu tương lai thay đổi.

Bài học thuộc chương **Mã trùng lặp** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Nội dung tập trung vào một quyết định thiết kế dễ bị làm máy móc: **khi nào nên chủ động giữ hai phần mã giống nhau** vì chúng có trách nhiệm, ý nghĩa và hướng thay đổi độc lập. Ta sẽ dùng ngữ cảnh, test, lịch sử thay đổi và chỉ số để phân biệt **Duplicate Code thật sự gây rủi ro** với **sự giống nhau tình cờ hoặc nhất thời**; đồng thời xem mối liên hệ với **Long Method, Large Class, Feature Envy và Shotgun Surgery**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **trùng cấu trúc/cú pháp** với **trùng tri thức hoặc quy tắc nghiệp vụ**.
- Giải thích vì sao hai phép tính giống nhau hôm nay có thể **thay đổi độc lập** vào ngày mai.
- Thu thập bằng chứng về chủ sở hữu nghiệp vụ, lý do thay đổi, vòng đời dữ liệu và lịch sử PR trước khi gộp mã.
- Xác định những trường hợp nên **giữ trùng lặp có chủ đích**, những trường hợp nên **Extract Function**, **Extract Class** hoặc chia sẻ một policy.
- Nhận diện dấu hiệu **abstraction sai**: nhiều cờ boolean, nhánh theo loại nghiệp vụ, tham số không dùng và caller phải hiểu các trường hợp không thuộc trách nhiệm của mình.
- Viết test để bảo vệ **sự độc lập của hai hành vi**, bên cạnh test kiểm tra quy tắc thực sự phải nhất quán.
- Đưa ra quyết định refactoring nhỏ, có thể giải thích trong review và có điều kiện xem xét lại khi bằng chứng thay đổi.

## 2. Hai loại giống nhau rất khác nhau

Khi nhìn thấy hai đoạn code gần như giống hệt, cần tách hai câu hỏi:

1. **Code có giống nhau không?** Đây là câu hỏi về cấu trúc: toán tử, điều kiện, tên biến, lời gọi, nhánh và vòng lặp.
2. **Hai nơi có đang biểu diễn cùng một tri thức cần duy trì nhất quán không?** Đây là câu hỏi về ngữ nghĩa và trách nhiệm.

Bảng dưới cho thấy sự khác biệt:

| Tình huống | Nhìn từ mã | Nhìn từ nghiệp vụ | Quyết định cần điều tra |
| --- | --- | --- | --- |
| Báo giá và chốt đơn mới cùng tính phí giao hàng theo một chính sách hiện hành | Hai biểu thức giống nhau | **Một** quy tắc phí cần nhất quán | Ứng viên tốt để dùng chung policy |
| Hoàn tiền đơn trả hàng và cấp tín dụng thuê bao | Hai phép trừ và chặn âm giống nhau | **Hai** chính sách do hai quy trình quản lý | Có thể giữ riêng |
| Tính thuế hóa đơn hiện tại và tái lập thuế hóa đơn lịch sử | Công thức tạm thời giống nhau | Quy định theo **thời điểm hiệu lực** khác nhau | Cần versioning/snapshot; không gộp máy móc |
| Hai service cùng validate mã bưu chính theo một chuẩn hiện hành | Cùng điều kiện kiểm tra | Có thể cùng chuẩn dữ liệu | Xác minh cùng quốc gia, chuẩn và hợp đồng trước khi chia sẻ |
| Hai màn hình có layout CSS giống nhau | Nhiều thuộc tính trùng | Hai luồng trải nghiệm có thể phát triển khác | Không mặc định tạo một component với hàng loạt cờ |

**Nguyên tắc:** Chỉ nên chia sẻ implementation khi thực sự có **trách nhiệm chung và lý do thay đổi chung**, hoặc khi một abstraction ổn định mang lại lợi ích rõ ràng mà không ép hai bên phụ thuộc không cần thiết.

Điều này không phủ nhận nguyên tắc **DRY (Don't Repeat Yourself)**. DRY được hiểu hữu ích nhất là tránh duy trì **cùng một tri thức/quyết định** ở nhiều nơi. DRY không có nghĩa mọi đoạn mã giống nhau về chữ đều phải có một chủ sở hữu duy nhất.

## 3. Tình huống xuyên suốt: hai phép trừ bằng nhau nhưng khác nghiệp vụ

Giả sử hệ thống thương mại có hai chức năng:

- **Hoàn tiền trả hàng:** tính số tiền trả lại cho khách khi hoàn một đơn, trừ phần phí giao hàng không được hoàn theo chính sách trả hàng.
- **Tín dụng thuê bao:** tính giá trị còn có thể chuyển thành credit khi khách chấm dứt dịch vụ, trừ khoản phí không được cấp credit theo hợp đồng thuê bao.

Ở phiên bản hiện tại của ví dụ, cả hai đều tính “lấy một số tiền trừ một khoản không được hoàn/cấp, rồi chặn tối thiểu ở 0”. Các số tiền dùng đơn vị **VND nguyên**, đã được kiểm tra hợp lệ tại ranh giới.

~~~typescript
type ReturnRefundInput = Readonly<{
  paidVnd: number;
  nonRefundableDeliveryFeeVnd: number;
}>;

function calculateReturnRefundVnd(input: ReturnRefundInput): number {
  return Math.max(
    0,
    input.paidVnd - input.nonRefundableDeliveryFeeVnd
  );
}

type SubscriptionCreditInput = Readonly<{
  unusedPrepaidValueVnd: number;
  nonCreditEligibleFeeVnd: number;
}>;

function calculateSubscriptionCreditVnd(
  input: SubscriptionCreditInput
): number {
  return Math.max(
    0,
    input.unusedPrepaidValueVnd - input.nonCreditEligibleFeeVnd
  );
}
~~~

Ở cùng bộ số giả định:

~~~typescript
const returnRefund = calculateReturnRefundVnd({
  paidVnd: 200_000,
  nonRefundableDeliveryFeeVnd: 20_000,
});

const subscriptionCredit = calculateSubscriptionCreditVnd({
  unusedPrepaidValueVnd: 200_000,
  nonCreditEligibleFeeVnd: 20_000,
});

// Cả hai đều bằng 180_000 VND trong phiên bản hiện tại.
~~~

Kết quả giống nhau **không đồng nghĩa hai hàm tính cùng một thứ**. Số tiền trả lại tài khoản khách và tín dụng để dùng trong tương lai có ý nghĩa, ranh giới và nghĩa vụ khác nhau. Tên dữ liệu đầu vào khác nhau cũng phản ánh điều đó: `paidVnd` không nhất thiết đồng nghĩa với `unusedPrepaidValueVnd`.

### 3.1. Hai tác nhân, hai lý do thay đổi

Bây giờ nhóm nhận hai loại ticket:

| Nhóm phụ trách / yêu cầu | Chính sách hoàn hàng | Chính sách thuê bao |
| --- | --- | --- |
| Vận hành bán lẻ: “Hàng lỗi được hoàn cả phí giao hàng” | **Phải đổi** | Không đổi |
| Kinh doanh thuê bao: “Gói ưu đãi mới có loại phí không quy thành credit” | Không đổi | **Phải đổi** |
| CSKH: “Hiển thị lý do từng khoản bị khấu trừ trên phiếu hoàn hàng” | Có thể đổi kết quả/chi tiết hoàn tiền | Không đổi |
| Pháp chế: “Hợp đồng thuê bao thay đổi hiệu lực từ kỳ gia hạn tiếp theo” | Không đổi | Có thể cần định phiên bản theo kỳ |

Khi quy định hoàn hàng đổi, biểu thức của hàm hoàn tiền có thể thay đổi nhưng chính sách thuê bao vẫn nguyên vẹn. Khi hợp đồng thuê bao đổi, điều ngược lại xảy ra. Đó là bằng chứng hai phần **có hướng thay đổi độc lập**.

### 3.2. Hai dòng phát triển độc lập

~~~mermaid
flowchart TB
    A["Ban đầu: hai biểu thức tính giống nhau"]
    A --> R["ReturnRefundPolicy"]
    A --> S["SubscriptionCreditPolicy"]
    R --> R2["Ticket: hàng lỗi được hoàn phí giao"]
    S --> S2["Ticket: quy định credit theo gói thuê bao"]
    R2 --> R3["Chỉ kiểm tra/chỉnh luồng hoàn hàng"]
    S2 --> S3["Chỉ kiểm tra/chỉnh luồng thuê bao"]
~~~

Sơ đồ nói về **nguyên nhân thay đổi**, không phải khuyến nghị mỗi nghiệp vụ phải có microservice riêng. Hai policy hoàn toàn có thể nằm trong cùng ứng dụng mà vẫn được bảo vệ bằng hai hợp đồng độc lập.

## 4. Thấy mã giống nhau và gộp vội sẽ tạo vấn đề gì?

Một phản ứng thường gặp là tạo hàm chung:

~~~typescript
function calculateAdjustedAmountVnd(
  grossVnd: number,
  deductionVnd: number
): number {
  return Math.max(0, grossVnd - deductionVnd);
}
~~~

Rồi gọi từ cả hai nghiệp vụ:

~~~typescript
const refund = calculateAdjustedAmountVnd(
  paidVnd,
  nonRefundableDeliveryFeeVnd
);

const credit = calculateAdjustedAmountVnd(
  unusedPrepaidValueVnd,
  nonCreditEligibleFeeVnd
);
~~~

Hàm này không sai về số học; với hai tham số đúng, nó tính phép trừ không âm. Nhưng **tên chung không còn nói được ý nghĩa nghiệp vụ**, và quan trọng hơn, việc gộp hai hàm chính sách làm người bảo trì dễ tưởng rằng **mọi thay đổi quy tắc** nên được đặt vào đây.

Hãy xem tình huống tiếp theo.

### 4.1. Yêu cầu mới chỉ dành cho hoàn hàng

Với hàng bị lỗi, chính sách mới trong ví dụ cho phép **không khấu trừ phí giao hàng**. Một phiên bản độc lập có thể viết:

~~~typescript
type ReturnReason = "DEFECTIVE" | "CHANGE_OF_MIND";

type ReturnRefundInputV2 = ReturnRefundInput & Readonly<{
  reason: ReturnReason;
}>;

function calculateReturnRefundVndV2(
  input: ReturnRefundInputV2
): number {
  const deliveryDeductionVnd =
    input.reason === "DEFECTIVE"
      ? 0
      : input.nonRefundableDeliveryFeeVnd;

  return Math.max(0, input.paidVnd - deliveryDeductionVnd);
}
~~~

Trong khi đó, `calculateSubscriptionCreditVnd` **không đổi**. Với `paidVnd = 200_000` và `nonRefundableDeliveryFeeVnd = 20_000`:

- Trả hàng do đổi ý: hoàn 180.000đ.
- Trả hàng do hàng lỗi: hoàn 200.000đ.
- Tín dụng thuê bao với đầu vào 200.000đ và phí không đủ điều kiện 20.000đ: credit vẫn 180.000đ.

Đây là thay đổi minh họa, không phải quy định hoàn hàng áp dụng chung ngoài đời.

### 4.2. Hàm chung bắt đầu chứa cờ nghiệp vụ không liên quan

Nếu mọi quy tắc đều bị đẩy vào hàm chung, code dễ thành:

~~~typescript
type AdjustmentOptions = Readonly<{
  kind: "RETURN_REFUND" | "SUBSCRIPTION_CREDIT";
  reason?: ReturnReason;
}>;

function calculateAdjustedAmountVnd(
  grossVnd: number,
  deductionVnd: number,
  options: AdjustmentOptions
): number {
  if (
    options.kind === "RETURN_REFUND" &&
    options.reason === "DEFECTIVE"
  ) {
    return grossVnd;
  }
  return Math.max(0, grossVnd - deductionVnd);
}
~~~

Hàm này hiện vẫn cho kết quả theo hai chính sách giản lược. Nhưng nó có nhiều dấu hiệu cần xem xét:

- Người tính **subscription credit** phải biết đối số `kind` liên quan cả chính sách hoàn hàng, dù loại `reason` không thuộc domain thuê bao.
- `reason?` được phép thiếu kể cả khi tính hoàn hàng, khiến chữ ký chưa biểu diễn rõ điều kiện hợp lệ.
- Mỗi yêu cầu của một nghiệp vụ có thể đưa thêm cờ hoặc nhánh vào chính hàm dùng chung.
- Test của hai chính sách bị buộc hiểu cùng bộ option; việc sửa một nhánh tạo rủi ro ảnh hưởng nhánh kia.

Khi nhánh cho thuê bao xuất hiện thêm theo gói, thời điểm hiệu lực hoặc cách ghi nhận credit, hàm chung có nguy cơ trở thành nơi chứa nhiều quy tắc **thay đổi độc lập**. Việc gộp mã lúc đầu chỉ tiết kiệm vài dòng nhưng đã tạo **coupling về lý do thay đổi**.

**Bản chất vấn đề** không phải mọi hàm chung đều xấu. Vấn đề là đặt **hai quyết định nghiệp vụ khác nhau** vào cùng một đơn vị thay đổi chỉ vì hình dạng hiện tại giống nhau.

## 5. Khi nào giữ trùng lặp là quyết định có chủ đích?

Để giữ riêng hai phần giống nhau một cách có trách nhiệm, hãy tìm bằng chứng ở nhiều chiều.

| Chiều kiểm chứng | Dấu hiệu nên giữ riêng | Dấu hiệu nghiêng về chia sẻ |
| --- | --- | --- |
| **Ý nghĩa nghiệp vụ** | “Refund” và “credit” có nghĩa, trạng thái, ngoại lệ khác | Cả hai đều phải tính **một phí giao hàng hiện hành** |
| **Người sở hữu chính sách** | Các bộ phận có quyền quyết định quy tắc riêng | Một chính sách do cùng nhóm sở hữu |
| **Lý do thay đổi** | Ticket của A không đòi sửa B, và ngược lại | Mỗi lần thay rule hợp lệ đều cần sửa đồng bộ A/B |
| **Thời điểm hiệu lực** | Chính sách lịch sử và hiện tại khác nhau có chủ đích | Cùng hiệu lực, cùng version, cùng điều kiện áp dụng |
| **Dữ liệu và bất biến** | Cùng kiểu số nhưng khác nghĩa đầu vào và kết quả | Cùng giá trị, cùng invariant, cùng contract |
| **Test hành vi** | Mỗi bộ test có trường hợp biên riêng, kết quả có thể lệch đúng | Test yêu cầu kết quả hai luồng phải nhất quán |
| **Xu hướng tương lai có cơ sở** | Roadmap/ticket có thay đổi độc lập cụ thể | Hợp đồng ổn định và cùng quy tắc được duy trì chung |

Tốt nhất là **dựa trên bằng chứng đã có**, chẳng hạn quy định nghiệp vụ, ticket đã phê duyệt, API contract hoặc lịch sử thay đổi. Nếu chưa có dữ liệu lịch sử, hãy ghi giả thuyết và mức chắc chắn; đừng bịa ra roadmap để biện hộ cho trùng lặp.

### 5.1. Dữ liệu đầu vào cùng dạng không tự có cùng ý nghĩa

Trong ví dụ, cả hai đều là hai số nguyên VND. Nhưng:

- `paidVnd` là tổng tiền khách đã trả trong đơn thuộc chính sách trả hàng.
- `unusedPrepaidValueVnd` là giá trị trả trước chưa sử dụng trong thuê bao.
- `nonRefundableDeliveryFeeVnd` có thể phụ thuộc lý do trả hàng.
- `nonCreditEligibleFeeVnd` có thể phụ thuộc hợp đồng, kỳ gia hạn hoặc gói thuê bao.

Tên trường và nguồn dữ liệu cho thấy **có hai tri thức nghiệp vụ**. Thay một tên thành `gross` và tên còn lại thành `deduction` làm mất thông tin, dù giúp dùng chung một hàm.

### 5.2. Hai quy tắc có thể tình cờ trùng ở một giai đoạn

Khi thay một chính sách, hai đoạn có thể bắt đầu khác nhau. Nếu trước đó đã gộp quá sớm, nhóm phải thêm nhánh tách chúng trở lại. Nếu để độc lập ngay từ đầu, mỗi nhóm chỉnh đúng nơi sở hữu. Điều này thường được nhắc đến trong kinh nghiệm thiết kế là **tránh abstraction sai** khi chưa hiểu điều nào thật sự chung.

Tuy nhiên, giữ riêng không có nghĩa vĩnh viễn không được gộp. Sau nhiều lần phát triển, nếu bằng chứng chứng tỏ chúng giờ đã **cùng một chính sách** và phải thay đổi nhất quán, có thể cân nhắc tái cấu trúc.

## 6. Khi nào việc giữ trùng lặp lại gây hại?

Không nên dùng “có thể đổi độc lập” như lý do tùy tiện để sao chép mọi thứ. Xem ví dụ hệ thống đặt hàng có:

- `QuoteService` tính phí giao hàng khi khách xem trước giỏ hàng.
- `CheckoutService` tính phí giao hàng khi khách xác nhận mua.
- Cả hai phải áp dụng **cùng phiên bản chính sách phí** cho **cùng dữ liệu đầu vào** trong khoảng báo giá còn hiệu lực.

Nếu hai service giữ hai biểu thức phí tương tự:

~~~typescript
// QuoteService
const quoteFeeVnd =
  tier === "GOLD" && deliveryType === "STANDARD" &&
  afterDiscountVnd >= 500_000
    ? 0
    : baseShippingFeeVnd;

// CheckoutService
const checkoutFeeVnd =
  tier === "GOLD" && deliveryType === "STANDARD" &&
  afterDiscountVnd >= 500_000
    ? 0
    : baseShippingFeeVnd;
~~~

Giả sử đây chính xác là **một** quy tắc tính phí đơn mới. Khi quy tắc đổi, sửa sót một nơi sẽ khiến khách thấy phí khác với phí được chốt. Đây là dấu hiệu **Duplicate Code có hại**, vì cùng một tri thức được lưu nhiều bản sao.

Một chính sách thuần có thể là:

~~~typescript
type ShippingFeeInput = Readonly<{
  tier: "REGULAR" | "GOLD";
  deliveryType: "STANDARD" | "EXPRESS";
  afterDiscountVnd: number;
  baseShippingFeeVnd: number;
}>;

function calculateCurrentShippingFeeVnd(
  input: ShippingFeeInput
): number {
  const freeStandardShipping =
    input.tier === "GOLD" &&
    input.deliveryType === "STANDARD" &&
    input.afterDiscountVnd >= 500_000;

  return freeStandardShipping
    ? 0
    : input.baseShippingFeeVnd;
}
~~~

Cả hai luồng đơn mới gọi cùng policy để giảm nguy cơ lệch quy tắc. Tuy nhiên, giá báo trước và lúc chốt vẫn có thể khác nếu **đầu vào/thời điểm** khác nhau; phải xác định hợp đồng hiệu lực báo giá và snapshot đơn. Dùng cùng hàm không tự đảm bảo hai phép gọi ở hai thời điểm cho cùng kết quả.

### 6.1. Câu hỏi quyết định

> Nếu thay quy tắc ở A mà **cố ý không thay B**, đó là hành vi đúng hay lỗi?

- Nếu hành vi đúng và được chứng minh bởi yêu cầu: giữ riêng là lựa chọn đáng cân nhắc.
- Nếu đó là lỗi vì A/B phải nhất quán: trùng quy tắc là ứng viên để hợp nhất.
- Nếu chưa biết: thu thập yêu cầu và test trước khi refactor.

## 7. Phân biệt trùng công thức với trùng tri thức

Có ít nhất ba cấp độ để đánh giá:

| Cấp độ | Ví dụ | Có nhất thiết gộp? |
| --- | --- | --- |
| **Cùng cú pháp/toán học** | Hai nơi đều `Math.max(0, x - y)` | Không; phép toán chung không chứng minh chính sách chung |
| **Cùng thuật toán kỹ thuật ổn định** | Hai nơi xử lý một chuẩn mã hóa hoặc kiểm tra checksum giống nhau | Có thể trích xuất utility nếu hợp đồng thực sự thống nhất và ổn định |
| **Cùng quy tắc nghiệp vụ** | Preview và checkout cùng tính phí giao hàng hiện hành | Thường nên chia sẻ nguồn quyết định để tránh lệch |
| **Cùng kết quả hiện tại, khác hiệu lực** | Báo cáo lịch sử và báo cáo hiện hành tạm ra cùng số | Không gộp nếu định nghĩa/phiên bản có thể khác một cách hợp lệ |

Phần **trùng tri thức** đáng chú ý nhất: nếu một quyết định phải được duy trì nhất quán ở nhiều bản sao, mỗi lần đổi phải tìm tất cả vị trí để sửa. Đó là nguồn rủi ro và chi phí bảo trì.

Ngược lại, nếu hai chính sách chỉ vô tình dùng cùng biểu thức, việc gộp biến hai quyết định độc lập thành **một điểm sửa bắt buộc**.

### 7.1. Được chia sẻ phần hạ tầng ổn định mà vẫn giữ policy riêng

Giữ chính sách hoàn hàng và thuê bao độc lập không cấm chia sẻ một abstraction ổn định như:

- `Money` kiểm soát currency và đơn vị nhỏ nhất.
- Hàm chuyển đổi JSON sang số nguyên VND hợp lệ tại adapter.
- Phần lưu trữ, logging, tracing hoặc cơ chế transaction theo hợp đồng.
- Một hàm toán học thuần thực sự có giá trị tái sử dụng và tên trung lập.

Ví dụ, có thể chia sẻ `Money.subtract` (một phép toán tiền cùng currency) trong khi hai policy **vẫn quyết định khoản nào được trừ và khi nào**. Điều cần tránh là đặt quy tắc `DEFECTIVE` của hoàn hàng vào utility mà thuê bao cũng phải sử dụng.

Không nên vội tạo helper chỉ cho một dòng `Math.max`: nếu helper không truyền đạt một ý niệm ổn định hơn phép toán gốc, thêm tầng gián tiếp có thể làm đọc mã khó hơn.

## 8. Sai lầm thường gặp: một hàm chung ngày càng nhiều flag

Một dạng **wrong abstraction** là hàm chung được mở rộng dần:

~~~typescript
type CalculationKind = "RETURN" | "SUBSCRIPTION";

type CalculationOptions = Readonly<{
  kind: CalculationKind;
  includeDelivery?: boolean;
  allowCreditBonus?: boolean;
  useLegacyRules?: boolean;
}>;

function calculateAmount(
  amountVnd: number,
  deductionVnd: number,
  options: CalculationOptions
): number {
  // Hàng loạt nhánh theo kind và cờ xuất hiện qua từng ticket.
  // Implementation lược bỏ vì cần quy tắc thật của từng nghiệp vụ.
  throw new Error("Illustrative only");
}
~~~

Những dấu hiệu cần kiểm tra:

1. **Cờ chỉ có ý nghĩa với một loại caller.** Ví dụ `allowCreditBonus` không thuộc luồng hoàn hàng.
2. **Tổ hợp tùy chọn không hợp lệ.** Có thể truyền `kind = "RETURN"` nhưng `useLegacyRules` với nghĩa khác dành cho thuê bao.
3. **Mọi ticket đều thêm nhánh**, khiến một lớp/hàm phải thay vì các lý do độc lập.
4. **Test bị nhân theo tổ hợp option**, nhiều trường hợp vô nghĩa và khó đảm bảo đủ.
5. **Tên quá tổng quát** (`process`, `calculateAmount`) làm mất từ vựng domain.
6. **Caller phải biết quy tắc nội bộ của loại nghiệp vụ khác** để thiết lập cờ chính xác.

Trong một số bài toán, một **chiến lược chung có biến thể rõ hợp đồng** là phù hợp, đặc biệt khi biến thể được cấu hình theo một mô hình chính sách thống nhất. Nhưng trước khi dùng pattern, cần chứng minh các trường hợp là **biến thể của cùng một trách nhiệm**, không phải hai trách nhiệm độc lập bị ép vào chung class.

## 9. Chẩn đoán qua lịch sử thay đổi và người sở hữu

Đừng đoán từ commit count đơn thuần. Hãy lấy một nhóm ticket gần đây cho hai vùng code và xác định **vì sao** chúng được sửa.

### 9.1. Ma trận thay đổi minh họa

Giả sử có lịch sử yêu cầu đã xác nhận:

| Yêu cầu | `ReturnRefundPolicy` | `SubscriptionCreditPolicy` | Kết luận sơ bộ |
| --- | --- | --- | --- |
| Hoàn thêm phí ship cho hàng lỗi | Sửa | Không sửa | Hai bên có quy tắc riêng |
| Thuê bao đổi chính sách credit theo kỳ | Không sửa | Sửa | Thay đổi độc lập |
| Đổi cách tính thuế khi hoàn trả hàng | Sửa | Không sửa | Không nên áp cho thuê bao |
| Sửa lỗi parser dữ liệu tiền chung | Kiểm tra / dùng chung adapter | Kiểm tra / dùng chung adapter | Có thể chia sẻ hạ tầng chung |
| Đổi chuẩn audit của toàn công ty | Kiểm tra | Kiểm tra | Hai bên cùng chịu ràng buộc ngoài, chưa chắc nên gộp policy |

**Sửa** là thay logic; **kiểm tra** là chạy test hoặc review mức ảnh hưởng. Hai phần cùng cần kiểm tra khi một utility đổi không đồng nghĩa chúng phải cùng sở hữu một policy.

### 9.2. Dùng Git history có suy xét

Một quy trình điều tra:

1. Nhóm những commit/PR theo **ticket nghiệp vụ** thay vì chỉ dựa vào ngày commit.
2. Xem vùng mã và loại quyết định được sửa ở mỗi ticket.
3. Ghi nhận khi một chính sách đổi mà chính sách khác **cố ý giữ nguyên**.
4. Phân biệt thay đổi logic với rename, format, chuyển thư mục, sửa test hoặc cập nhật tool.
5. Nếu hai phần đổi cùng lúc, xác định có phải **cùng quy tắc** hay chỉ vì PR gom nhiều việc.
6. Đối chiếu thiết kế hiện tại với người sở hữu nghiệp vụ; lịch sử cũ có thể không còn phản ánh yêu cầu mới.

**Change coupling** (những file thường thay đổi cùng nhau) giúp khoanh vùng, nhưng không tự chứng minh một abstraction phải được chia sẻ. Cần biết **nguyên nhân của từng thay đổi**.

### 9.3. Khi chưa có dữ liệu lịch sử

Với tính năng mới, có thể chưa có commit nào chứng minh hai hướng thay đổi. Hãy dùng yêu cầu, hợp đồng, quyền sở hữu và tình huống phản ví dụ:

- Có một yêu cầu hợp lệ khiến A đổi mà B phải giữ nguyên không?
- Có chu kỳ hiệu lực/phiên bản dữ liệu khác nhau không?
- Hai kết quả có cần nhất quán trên cùng một đầu vào theo một chính sách không?
- Ai có thẩm quyền quyết định từng quy tắc?

Khi thông tin còn thiếu, hãy ghi **mức tin cậy thấp** và đừng kết luận chắc chắn phải gộp hoặc phải tách.

## 10. Lập phiếu chẩn đoán Duplicate Code

Đối với cặp hàm hoàn hàng và thuê bao:

| Trường | Kết quả mẫu |
| --- | --- |
| Hai đoạn giống nhau | `Math.max(0, amount - deduction)` |
| Bằng chứng cú pháp | Cùng toán tử trừ, cùng chặn âm |
| Hành vi hiện tại | Với đầu vào số giống nhau, đều cho cùng kết quả |
| Quy tắc A | Hoàn lại tiền của đơn trả hàng theo điều kiện hoàn hàng |
| Quy tắc B | Cấp credit thuê bao theo hợp đồng và kỳ áp dụng |
| Nguồn thay đổi A | Chính sách đổi trả, lý do hoàn |
| Nguồn thay đổi B | Điều khoản thuê bao, chương trình giữ chân |
| Bằng chứng phân kỳ | Có ticket hàng lỗi được hoàn phí giao, thuê bao không đổi |
| Quyết định | Giữ hai policy độc lập; có thể chia sẻ Money/hạ tầng ổn định |
| Kiểm chứng | Test độc lập và review khi một bên đổi |
| Điều kiện xem lại | Hợp đồng chứng minh hai policy thực sự hợp nhất trong tương lai |

Phiếu này hữu ích khi review vì trình bày rõ **vì sao giữ code trùng**, tránh người sau nhìn thấy giống nhau rồi gộp lại mà không biết ngữ cảnh.

## 11. Kiểm thử sự độc lập của hai chính sách

Một sai lầm là viết test với kỳ vọng “hai phép tính phải luôn bằng nhau” chỉ vì chúng hiện giống nhau. Điều đó biến sự giống nhau tình cờ thành **hợp đồng sai**.

### 11.1. Test trước khi chính sách phân kỳ

~~~typescript
describe("return refund policy v1", () => {
  it("deducts non-refundable delivery fee", () => {
    expect(calculateReturnRefundVnd({
      paidVnd: 200_000,
      nonRefundableDeliveryFeeVnd: 20_000,
    })).toBe(180_000);
  });

  it("never returns a negative refund", () => {
    expect(calculateReturnRefundVnd({
      paidVnd: 10_000,
      nonRefundableDeliveryFeeVnd: 20_000,
    })).toBe(0);
  });
});

describe("subscription credit policy v1", () => {
  it("deducts non-credit-eligible fees", () => {
    expect(calculateSubscriptionCreditVnd({
      unusedPrepaidValueVnd: 200_000,
      nonCreditEligibleFeeVnd: 20_000,
    })).toBe(180_000);
  });

  it("never returns negative credit", () => {
    expect(calculateSubscriptionCreditVnd({
      unusedPrepaidValueVnd: 10_000,
      nonCreditEligibleFeeVnd: 20_000,
    })).toBe(0);
  });
});
~~~

Hai bộ test tách biệt có thể trông giống nhau, nhưng chúng diễn đạt **hai hợp đồng khác nhau**. Việc giữ hai bộ assertion độc lập là hữu ích khi yêu cầu sau này thay đổi.

### 11.2. Test sau khi chỉ chính sách hoàn hàng đổi

~~~typescript
describe("return refund policy v2", () => {
  it("refunds delivery fee for a defective item", () => {
    expect(calculateReturnRefundVndV2({
      paidVnd: 200_000,
      nonRefundableDeliveryFeeVnd: 20_000,
      reason: "DEFECTIVE",
    })).toBe(200_000);
  });

  it("still deducts delivery fee for change of mind", () => {
    expect(calculateReturnRefundVndV2({
      paidVnd: 200_000,
      nonRefundableDeliveryFeeVnd: 20_000,
      reason: "CHANGE_OF_MIND",
    })).toBe(180_000);
  });
});

describe("subscription credit unchanged", () => {
  it("does not apply return-refund exceptions", () => {
    expect(calculateSubscriptionCreditVnd({
      unusedPrepaidValueVnd: 200_000,
      nonCreditEligibleFeeVnd: 20_000,
    })).toBe(180_000);
  });
});
~~~

Đây là bằng chứng cụ thể rằng **hai hàm được phép cho các kết quả khác nhau với cùng cặp số** khi ngữ nghĩa yêu cầu khác nhau.

### 11.3. Test ở tầng use case

Unit test policy chưa đủ để bảo đảm:

- Hoàn tiền thực sự được chuyển tới kênh thanh toán đúng.
- Credit thuê bao không bị hiểu nhầm là tiền mặt có thể hoàn.
- Dữ liệu lịch sử vẫn dùng phiên bản chính sách hợp lệ tại thời điểm giao dịch.
- Điều kiện chấp nhận trả hàng, tính hợp lệ gói và quyền khách hàng được kiểm tra đúng.
- Retry/idempotency không tạo hoàn tiền hoặc credit trùng.
- Ledger hoặc báo cáo phản ánh hai loại giao dịch theo cách kế toán đã thỏa thuận.

Các điều này thuộc test tích hợp, hợp đồng hoặc use case. **Bài học về giữ trùng lặp không thay thế phân tích đúng sai của chính sách tài chính.**

## 12. Test cho trường hợp thực sự nên hợp nhất

Ở ví dụ báo giá/checkout, điều cần bảo vệ lại là **tính nhất quán**:

~~~typescript
describe("current shipping policy", () => {
  const input: ShippingFeeInput = {
    tier: "GOLD",
    deliveryType: "STANDARD",
    afterDiscountVnd: 500_000,
    baseShippingFeeVnd: 25_000,
  };

  it("makes standard shipping free at the threshold", () => {
    expect(calculateCurrentShippingFeeVnd(input)).toBe(0);
  });

  it("charges express shipping under the same input facts", () => {
    expect(calculateCurrentShippingFeeVnd({
      ...input,
      deliveryType: "EXPRESS",
    })).toBe(25_000);
  });
});
~~~

Ở tầng tích hợp, có thể kiểm tra `preview` và `checkout` dùng **cùng cách tính** khi đầu vào và phiên bản chính sách không đổi. Nếu hai luồng phải giữ đồng nhất, test đó có ý nghĩa. Nếu là refund và credit, test đòi hai kết quả bằng nhau sẽ tạo ràng buộc sai.

## 13. Dấu hiệu cần “xóa” abstraction đã gộp sai

Đôi khi nhóm đã tạo `calculateAdjustedAmountVnd` và mọi quy tắc đang nằm ở đó. Tách trở lại có thể cần thiết khi:

- Các nhánh `kind` ngày càng nhiều và phần lớn option chỉ dùng ở một nghiệp vụ.
- Những thay đổi của hoàn hàng gây lỗi test thuê bao hoặc ngược lại.
- Cả hai nhóm phải đợi nhau review vì đụng một abstraction chung.
- Tên và chữ ký hàm không mô tả được quy tắc mà chỉ diễn đạt phép toán.
- Caller phải truyền các giá trị giả, `null` hoặc cờ vô nghĩa để đi qua hàm chung.
- Việc thêm tình huống mới không làm phong phú **một** domain model, mà thêm trách nhiệm khác.

### Cách tách an toàn

1. **Chụp lại hành vi hiện hành** của từng nghiệp vụ bằng test, đặc biệt các tổ hợp option đang được dùng thực.
2. **Xác định đầu vào, đầu ra, side effect và phiên bản** của từng hợp đồng; không xem các kết quả trùng hiện tại là một hợp đồng.
3. **Tạo policy riêng** với tên đúng domain và chuyển caller về đúng nơi.
4. **Chạy test tích hợp** để phát hiện sự khác biệt trong rounding, validation, mapping hoặc data snapshot.
5. **Xóa nhánh/hàm chung không còn người gọi** khi đã chứng minh không cần thiết; không để hai nguồn quy tắc cạnh tranh.
6. **Giữ lại helper thật sự chung** nếu nó có hợp đồng độc lập và dùng chung giúp giảm rủi ro, ví dụ thao tác `Money` cùng currency.

Việc tách code chỉ để tránh abstraction sai nên cố gắng **giữ nguyên hành vi**. Nếu cùng lúc đổi chính sách hoàn tiền, hãy mô tả thay đổi hành vi riêng và có test theo yêu cầu mới.

## 14. Trường hợp lịch sử: giống công thức nhưng khác thời điểm hiệu lực

Một ví dụ phổ biến khác là **chính sách hiện tại** và **dữ liệu lịch sử**.

Giả sử phí vận chuyển năm trước và năm nay hiện đều được tính là 25.000đ. Một hàm `calculateCurrentShippingFeeVnd` dùng cho đơn mới; một hàm tái tạo chứng từ năm trước có thể đang cho cùng số tiền.

Gộp cả hai để đơn cũ luôn được tính lại bằng chính sách hiện tại có thể làm đổi giá trị chứng từ khi quy tắc mới thay đổi.

Những câu hỏi bắt buộc:

- Đơn cũ lưu **phí đã chốt** hay chỉ lưu các thông số để tính lại?
- Có mã phiên bản chính sách / ngày hiệu lực không?
- Việc tái tạo báo cáo yêu cầu **giữ nguyên nghĩa lịch sử** hay tính theo chính sách hiện tại?
- Khi hoàn tiền một đơn cũ, phải dựa vào quy tắc tại ngày mua hay ngày hoàn?
- Phần dữ liệu nào có thể dùng chung mà không làm sai thời điểm áp dụng?

Một thiết kế có thể lưu snapshot phí đã chốt, hoặc chọn policy theo version/hiệu lực. Không nhất thiết phải nhân bản mọi dòng code theo từng năm; nhưng cũng không được biến việc gộp mã thành **đổi ngầm nghĩa dữ liệu lịch sử**.

### Cùng số tiền chưa phải cùng hợp đồng

| Đường chạy | Kết quả hiện tại | Lời hứa nghiệp vụ |
| --- | ---: | --- |
| Đơn mới năm nay | 25.000đ | Tính theo chính sách đang hiệu lực |
| Đơn đã thanh toán năm trước | 25.000đ | Giữ đúng số tiền đã chốt |
| Báo cáo điều chỉnh | 25.000đ | Tùy quy định đối soát và ngày hiệu lực |

Ba dòng có cùng số hôm nay nhưng không mặc định nên được tính bởi một hàm mới nhất duy nhất.

## 15. Giữ trùng lặp ở mức nào là hợp lý?

Giữ hai **quy tắc nghiệp vụ** riêng không nhất thiết là nhân bản cả tầng hạ tầng, giao tiếp mạng, validation định dạng và thuật toán chung.

~~~mermaid
flowchart TB
    A["Money / Parsing / Logging<br/>Hợp đồng kỹ thuật ổn định"]
    A --> R["ReturnRefundPolicy<br/>Quy tắc hoàn hàng"]
    A --> S["SubscriptionCreditPolicy<br/>Quy tắc thuê bao"]
    R --> RR["Return refund use case"]
    S --> SS["Subscription credit use case"]
~~~

Có thể duy trì:

- **Trùng cú pháp nhỏ có chủ đích** ở nơi biểu diễn hai quyết định khác nhau.
- **Chia sẻ công cụ/kiểu dữ liệu ổn định** khi thực sự có cùng contract kỹ thuật.
- **Không chia sẻ điều kiện nghiệp vụ khác nghĩa**, kể cả hiện tại chúng viết cùng một phép toán.

Một chỉ báo hữu ích: nếu các hàm riêng chỉ có hai hoặc ba dòng toán học nhưng tên đúng domain, việc giữ riêng đôi khi giúp đọc mã hơn một abstraction trung lập với nhiều tham số. Nếu logic chung phức tạp, đã được dùng nhất quán và có lịch sử thay đổi chung, chi phí nhân bản có thể vượt lợi ích; cần đánh giá lại theo bằng chứng.

## 16. Đánh giá chi phí của hai lựa chọn

| Tiêu chí | Giữ hai policy độc lập | Gộp vào một policy chung |
| --- | --- | --- |
| Đọc ngữ nghĩa | Tên và điều kiện riêng cho từng domain | Có thể cần biết `kind`/options để hiểu |
| Sửa một nghiệp vụ | Tập trung đúng nơi sở hữu | Có nguy cơ thêm nhánh ảnh hưởng cả hai |
| Sửa quy tắc thực sự chung | Có thể phải sửa hai chỗ nếu đã phân loại sai | Một nguồn quyết định, dễ giữ nhất quán |
| Test | Hai bộ test mô tả hai hợp đồng | Có thể cần test nhiều biến thể và tổ hợp |
| Coupling về thay đổi | Ít hơn khi chính sách độc lập | Có thể tăng nếu gộp quy tắc khác nhau |
| Số dòng | Có trùng lặp nhìn thấy | Có thể ít dòng ban đầu |
| Phát triển tương lai | Mỗi hướng đổi riêng theo nghiệp vụ | Tốt khi hai hướng thật sự đồng bộ |

Không có lựa chọn tối ưu dựa trên số dòng. Chất lượng thể hiện ở **mức độ đúng của ranh giới trách nhiệm, chi phí sửa ticket và khả năng bảo vệ hành vi**.

### 16.1. Dùng chỉ số như tín hiệu, không như phán quyết

Những số đo có thể hỗ trợ:

- **Tần suất thay đổi riêng lẻ:** số ticket thay A nhưng không thay B, hoặc ngược lại.
- **Change coupling theo nguyên nhân:** khi quy tắc cùng thay, có phải cùng yêu cầu hay chỉ cùng commit?
- **Bug do bỏ sót đồng bộ:** xảy ra ở những phần thực sự phải nhất quán?
- **Số option/nhánh theo domain:** hàm chung có đang phải phục vụ nhiều lý do thay đổi?
- **Số caller và test liên quan:** abstraction có bề mặt ảnh hưởng quá rộng so với vai trò của nó?
- **Chi phí review và kiểm thử hồi quy:** sửa A có thường kéo theo test không liên quan ở B?

Chỉ số clone detection hoặc phần trăm mã trùng có thể giúp phát hiện ứng viên cần đọc, nhưng **không cho biết hai đoạn có cùng tri thức hay không**. Một công cụ tự động không thể thay việc xác minh quy tắc nghiệp vụ.

## 17. Những sai lầm chẩn đoán thường gặp

### Sai lầm 1: “Trùng ba dòng thì phải tạo helper”

Một helper chỉ mang tên `calculateAmount` có thể làm mất ngữ nghĩa. Hãy hỏi hai dòng đó có biểu diễn cùng **quyết định** hay chỉ cùng toán học.

### Sai lầm 2: “Hai đoạn trùng nên chắc chắn sẽ luôn đổi cùng nhau”

Đây là giả định chưa được chứng minh. Đối chiếu với người sở hữu quy tắc, thời điểm hiệu lực và các ticket độc lập hợp lệ.

### Sai lầm 3: “Có thể đổi độc lập nên cứ copy-paste toàn bộ”

Giữ trùng lặp có chủ đích **không cho phép** nhân bản cả client, parsing, tính tiền và retry. Chỉ giữ độc lập ở **ranh giới tri thức** khác nhau; phần kỹ thuật ổn định có thể chia sẻ.

### Sai lầm 4: Trích xuất rồi thêm vô số cờ để giữ một hàm chung

`includeDelivery`, `creditBonus`, `useLegacy` và `kind` có thể tạo các tổ hợp vô nghĩa. Nếu nhánh chỉ phục vụ các domain độc lập, nên xem lại abstraction.

### Sai lầm 5: Gộp quy tắc hiện tại với cách diễn giải dữ liệu lịch sử

Hành vi quá khứ có thể cần snapshot hoặc policy theo phiên bản. Một phép tính trùng hôm nay không đủ để bảo đảm tính đúng của báo cáo lịch sử ngày mai.

### Sai lầm 6: Cho rằng test hai policy phải bằng nhau

Test như vậy tạo coupling giả và cản trở thay đổi hợp lệ. Hãy test hợp đồng của từng policy; chỉ kiểm tra bằng nhau nếu nghiệp vụ yêu cầu kết quả nhất quán.

### Sai lầm 7: Chỉ nhìn số file sửa để kết luận Shotgun Surgery

Nhiều file cập nhật do rename hoặc test không tự là smell. Hãy tìm một quy tắc chung phải được sửa ở nhiều nơi **vì không có nguồn quyết định tập trung**.

### Sai lầm 8: Gộp hai policy để “giảm Large Class” nhưng tạo God Function

Một hàm chung lớn chứa nhiều domain branch chỉ chuyển vấn đề trách nhiệm từ lớp này sang lớp khác. Quyết định refactoring phải dựa trên lý do thay đổi và hợp đồng thật.

## 18. Liên hệ với các code smell khác

| Dấu hiệu | Quan hệ với quyết định giữ trùng lặp |
| --- | --- |
| **Duplicate Code** | Cần phân biệt bản sao **cùng tri thức** với sự giống nhau có chủ đích của hai domain |
| **Long Method** | Trích một hàm chung chỉ để rút ngắn method có thể làm mất trách nhiệm; cần chẩn đoán các bước độc lập |
| **Large Class** | Gộp nhiều policy vào cùng một lớp có thể tạo nhiều lý do thay đổi; việc giữ policy riêng có thể rõ hơn |
| **Feature Envy** | Hàm chung phải đọc sâu dữ liệu của cả hai domain để chọn nhánh có thể đang đặt sai nơi sở hữu |
| **Shotgun Surgery** | Khi một **chính sách chung thật** bị copy ở nhiều điểm, thay đổi phải sửa rải rác và dễ bỏ sót |

Ví dụ, nếu sửa quy tắc phí giao hàng hiện tại buộc sửa `QuoteService`, `CheckoutService` và worker đặt đơn, đó có thể là **Duplicate Code gây Shotgun Surgery**. Nhưng nếu đổi quy tắc trả hàng mà phần credit thuê bao vẫn đứng yên đúng hợp đồng, việc giữ hai policy riêng có thể giúp tránh chính loại phân tán trách nhiệm mà nhóm đang muốn loại bỏ.

## 19. Quy trình quyết định khi review một cặp đoạn mã giống nhau

Thay vì tự động “Extract Method”, có thể đi theo chuỗi sau:

~~~mermaid
flowchart TD
    A["Phát hiện hai đoạn mã giống nhau"] --> B["Xác định đầu vào, đầu ra và hợp đồng"]
    B --> C{"Cùng tri thức/quy tắc nghiệp vụ?"}
    C -->|Chưa rõ| D["Đọc caller, ticket, test và chủ sở hữu"]
    D --> C
    C -->|Có| E{"Có cùng hiệu lực và phải đổi đồng bộ?"}
    E -->|Có| F["Cân nhắc nguồn policy/helper dùng chung"]
    E -->|Không| G["Giữ riêng hoặc version/snapshot rõ ràng"]
    C -->|Không| G
    F --> H["Test tính nhất quán và hồi quy"]
    G --> I["Test từng hợp đồng độc lập"]
    H --> J["Review phạm vi thay đổi và chi phí"]
    I --> J
~~~

Trong thực tế, vòng “chưa rõ” không nên chạy vô hạn. Nếu thiếu thông tin sau khi khảo sát hợp lý, hãy ghi câu hỏi chưa được trả lời và chọn thay đổi **ít rủi ro** trong phạm vi ticket hiện tại; không tạo abstraction lớn trên giả định chưa có bằng chứng.

### Checklist dành cho reviewer

- [ ] Hai phần thật sự giải quyết **cùng một nhu cầu** hay chỉ giống chữ/công thức?
- [ ] Có thể chỉ ra một **lý do thay đổi A** mà B hợp lệ vẫn giữ nguyên không?
- [ ] Các điều kiện đầu vào, hiệu lực theo thời gian và trạng thái dữ liệu có tương đương không?
- [ ] Người sở hữu nghiệp vụ của A/B có cùng quyền quyết định quy tắc không?
- [ ] Có bằng chứng từ ticket, test hoặc lịch sử thay đổi; mức chắc chắn là bao nhiêu?
- [ ] Gộp mã có tạo tham số `kind`, flag hoặc nhánh chỉ dành cho một caller không?
- [ ] Giữ riêng có tạo rủi ro bỏ sót ở nơi **thực sự phải đồng bộ** không?
- [ ] Có thể chia sẻ kiểu dữ liệu/utility ổn định mà vẫn giữ hai policy độc lập không?
- [ ] Test bảo vệ **quy tắc riêng** hay vô tình bắt hai kết quả phải luôn bằng nhau?
- [ ] Sau quyết định, người sửa ticket tiếp theo có tìm được **đúng nơi sở hữu** không?

## 20. Bài tập tự đánh giá

### Tình huống A — Hai hàm trùng phép toán

`calculateReturnRefundVnd` và `calculateSubscriptionCreditVnd` đều trả `Math.max(0, gross - deduction)`. Bộ phận bán lẻ vừa thông báo hàng lỗi sẽ hoàn toàn bộ phí vận chuyển; chính sách thuê bao không thay đổi.

**Câu hỏi:** Có nên gộp hai hàm vì cùng công thức không?

**Gợi ý:** Không có lý do chắc chắn để gộp policy. Hai lý do thay đổi độc lập đã có bằng chứng. Có thể giữ hai hàm riêng với tên domain, và chia sẻ công cụ `Money` ổn định khi phù hợp.

### Tình huống B — Hai nơi bắt buộc phải thống nhất

Trang xem trước đơn và trang chốt đơn đều tính phí giao hàng theo cùng chương trình ưu đãi cho đơn mới. Ticket đổi ngưỡng miễn phí khiến một nơi tính phí 0đ, nơi kia 25.000đ.

**Gợi ý:** Đây là **cùng quy tắc** bị sao chép và tạo lỗi không nhất quán. Trích xuất một policy hiện hành có thể giảm rủi ro; test phải xác minh hai luồng dùng cùng nghĩa và dữ liệu đầu vào.

### Tình huống C — Cùng công thức nhưng khác kỳ lịch sử

Hai báo cáo dùng cùng phép tính thuế. Một báo cáo tái lập hóa đơn năm cũ, một báo cáo lập hóa đơn theo chính sách hiện tại.

**Gợi ý:** Kiểm tra policy version, ngày hiệu lực và snapshot trước khi gộp. Nếu dùng hàm hiện hành để tái tính chứng từ lịch sử có thể sai, cần giữ ngữ nghĩa phiên bản rõ ràng.

### Tình huống D — Trích xuất thành một hàm rất nhiều cờ

Sau ba ticket, `calculateAdjustedAmountVnd` có tám tham số tùy chọn và nhánh cho hoàn hàng, credit thuê bao, voucher và hoàn phí vận chuyển.

**Gợi ý:** Đây là dấu hiệu abstraction có thể đang chứa nhiều trách nhiệm. Xác định nhánh và caller theo domain, ghi test hiện tại, rồi cân nhắc tách policy. Giữ utility kỹ thuật chung thực sự cần thiết.

### Tình huống E — Hai file luôn đổi cùng commit

`ReturnRefundPolicy` và `SubscriptionCreditPolicy` thường được sửa cùng ngày trong các đợt phát hành. Nhóm kết luận phải gộp.

**Gợi ý:** Chưa đủ bằng chứng. Cần xem **lý do** từng chỉnh sửa: cùng chuẩn hạ tầng, cùng đợt format hay cùng một chính sách? Cùng commit không tự là cùng trách nhiệm.

### Tình huống F — Mức trùng lặp 30%

Công cụ clone detection báo một module có 30% mã trùng, gồm nhiều policy doanh thu của từng quốc gia có quy định riêng.

**Gợi ý:** Chỉ số giúp chọn vùng cần đọc. Kiểm tra luật, hiệu lực, cách tính và quyền sở hữu từng quốc gia. Có thể chia sẻ thao tác toán học/định dạng ổn định, nhưng không tự gom chính sách khác nhau chỉ để giảm tỷ lệ trùng.

### Tình huống G — Code trùng nhưng vừa có bug vừa có refactoring

Một bản tính phí ở preview đã sai còn bản checkout đúng. Nhóm muốn gộp cả hai ngay.

**Gợi ý:** Đầu tiên xác nhận **hành vi mong muốn chung** và test bảo vệ; sửa bug có tiêu chí chấp nhận rõ. Sau đó trích xuất policy dùng chung có kiểm chứng. Không gộp hai hành vi khác nhau mà chưa hiểu cái nào đúng.

## 21. Tổng kết

**Giữ trùng lặp có chủ đích là một quyết định về ranh giới trách nhiệm, không phải sự cho phép bỏ qua chất lượng mã.** Khi hai phần giống nhau chỉ vì chúng dùng cùng phép toán nhưng thuộc hai chính sách có **hướng thay đổi độc lập**, gộp chúng có thể tạo phụ thuộc không cần thiết, nhánh theo loại nghiệp vụ và rủi ro tác động chéo.

Ngược lại, nếu hai phần phải biểu diễn **cùng một tri thức** và thay đổi đồng bộ, duy trì nhiều bản sao dễ gây lỗi và có thể cần nguồn policy chung. Hãy giải thích quyết định bằng **ngữ nghĩa, người sở hữu, hiệu lực, caller, test và lịch sử thay đổi**. Bằng chứng đó quan trọng hơn số dòng giảm được sau refactoring.
