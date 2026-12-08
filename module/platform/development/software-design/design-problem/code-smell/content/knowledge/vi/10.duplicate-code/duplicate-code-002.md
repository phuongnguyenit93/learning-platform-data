# Phân biệt cùng một quy tắc bị sao chép với hai quy tắc tình cờ giống nhau

Hai hàm đều có câu lệnh `return amountVnd >= 500_000`. Một hàm kiểm tra điều kiện **miễn phí vận chuyển** của cửa hàng, hàm còn lại kiểm tra **ngưỡng phải xin duyệt** của bộ phận mua sắm. Chúng trùng cú pháp và cùng dùng số `500_000`, nhưng chưa chắc nên dùng chung một hàm. Ngược lại, hai nơi tính phí giao hàng dùng vòng lặp và câu lệnh điều kiện khác nhau vẫn có thể đang duy trì **chính một chính sách vận chuyển**. Khi chính sách đó đổi, chỉ cập nhật một nơi sẽ tạo sai khác hành vi.

Đây là vấn đề cốt lõi khi chẩn đoán **Duplicate Code**: phải phân biệt **trùng cấu trúc code** với **trùng tri thức nghiệp vụ**. Bài thuộc chương **Mã trùng lặp** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn khả năng nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng **ngữ cảnh, test và chỉ số**, rồi chọn refactoring phù hợp. Trọng tâm bài này là biết **khi nào gom logic để có một nguồn sự thật**, và **khi nào nên giữ hai quy tắc độc lập** dù chúng đang có cùng công thức.

Sau bài này, bạn có thể:

1. Nêu khác biệt giữa *copy-paste logic*, *hai phép tính giống nhau* và *một quy tắc nghiệp vụ được triển khai ở nhiều nơi*.
2. Dùng **nguồn sở hữu quy tắc, lý do thay đổi, phạm vi áp dụng, thời điểm hiệu lực và ngoại lệ** để đánh giá hai đoạn code.
3. Phân tích ví dụ nơi gom code là đúng và ví dụ nơi gom code tạo coupling sai.
4. Viết **test hợp đồng** bảo vệ ý nghĩa quy tắc, không chỉ test hai hàm trả giống nhau hôm nay.
5. Chọn kỹ thuật Extract Function, Move Method hoặc đóng gói policy khi có bằng chứng, đồng thời kiểm soát hành vi và ranh giới hệ thống.

## 1. Ba điều khác nhau thường bị gọi chung là “trùng code”

| Hiện tượng | Quan sát | Có nên gom? |
| --- | --- | --- |
| **Trùng văn bản hoặc cấu trúc** | Hai đoạn có cùng dòng lệnh, toán tử, vòng lặp hoặc AST gần giống | Chưa đủ căn cứ; phải xem ý nghĩa và quyền sở hữu |
| **Trùng thuật toán kỹ thuật** | Hai nơi cùng sắp xếp, duyệt mảng, chuyển chuỗi hoặc tính tổng | Có thể tận dụng thư viện/hàm chung nếu hợp đồng thật sự chung, nhưng không phải lúc nào cũng cần |
| **Trùng tri thức nghiệp vụ** | Cùng một quy tắc về giá, hạn mức, thuế hoặc phân quyền được viết lại ở nhiều nơi | Là ứng viên mạnh để đặt quy tắc vào một chủ sở hữu chung, sau khi xác minh phạm vi và version |

**Duplicate Code** là code smell khi sự lặp lại khiến việc hiểu, thay đổi hoặc giữ nhất quán hành vi tốn công và dễ bỏ sót. Smell chỉ ra **nguy cơ bảo trì**; nó chưa chứng minh có bug hiện tại.

Ví dụ:

~~~typescript
const subtotalVnd = lines.reduce(
  (sum, line) => sum + line.unitPriceVnd * line.quantity,
  0
);
~~~

Biểu thức này xuất hiện nhiều lần chưa tự chứng minh những nơi đó phải có **cùng chính sách giá cuối cùng**. Một nơi có thể tính giá báo trước, nơi khác tính giá sau thuế hoặc theo snapshot tại thời điểm đặt hàng. Để chẩn đoán, phải hỏi phép cộng trên đại diện cho **cùng tri thức và cùng hợp đồng** hay chỉ sử dụng một kỹ thuật tính toán giống nhau.

### 1.1. Một quy tắc có thể được viết bằng cú pháp khác nhau

~~~typescript
// Luồng A: biểu thức điều kiện.
function rateA(isGold: boolean, subtotalVnd: number): number {
  return isGold ? Math.round(subtotalVnd * 0.9) : subtotalVnd;
}

// Luồng B: nhánh if, nhưng cùng công thức hiện tại.
function rateB(isGold: boolean, subtotalVnd: number): number {
  let result = subtotalVnd;
  if (isGold) {
    result = Math.round(subtotalVnd - subtotalVnd * 0.1);
  }
  return result;
}
~~~

Hai hàm trông khác nhau và có thể khác về cách làm tròn trong một số trường hợp số thực do thứ tự phép toán. **Không thể khẳng định tương đương chỉ vì cùng ghi “10%”.** Nếu cả hai được định nghĩa là triển khai *một chính sách GOLD*, phải xác minh công thức chuẩn và trường hợp biên, rồi chọn một cách triển khai thống nhất. Nếu chúng thuộc **hai chính sách được chủ sở hữu khác nhau quản lý**, cần giữ ranh giới đó dù hiện cùng giá trị.

## 2. Câu hỏi cốt lõi: ai sở hữu quy tắc và vì sao nó thay đổi?

Để phân biệt hai trường hợp, hãy thử trả lời:

> **Nếu một quy tắc thay đổi vào ngày mai, người sở hữu nghiệp vụ có mong tất cả đoạn code đang xem thay đổi cùng lúc, theo cùng đặc tả không?**

Đây là phép thử về **lý do thay đổi**, không phải lệnh phải thay mọi file ngay khi sửa một con số. Nó giúp tìm một **nguồn sự thật (single source of truth)** khi nhiều nơi đang triển khai cùng tri thức.

| Câu hỏi | Gợi ý “cùng một quy tắc bị sao chép” | Gợi ý “hai quy tắc tình cờ giống nhau” |
| --- | --- | --- |
| **Nguồn đặc tả** | Cùng một điều khoản hoặc quyết định nghiệp vụ | Hai tài liệu/chính sách được phê duyệt riêng |
| **Người sở hữu** | Cùng chủ sản phẩm/nhóm quản lý chính sách | Khác chủ sở hữu hoặc bounded context |
| **Điều kiện áp dụng** | Cùng đầu vào, phạm vi, thời điểm và ngoại lệ | Điều kiện ngầm, phiên bản hoặc ngoại lệ khác nhau |
| **Lý do thay đổi** | Thay quy tắc X phải cập nhật tất cả luồng | Quy tắc A có thể đổi mà B giữ nguyên |
| **Test hợp đồng** | Cùng expected behavior cho cùng snapshot dữ liệu | Bộ test độc lập với mục tiêu và ví dụ riêng |
| **Lịch sử sửa đổi** | Nhiều PR cùng chỉnh hai nơi vì một yêu cầu; từng bỏ sót gây lỗi | Thay đổi độc lập hoặc chỉ cùng sửa do đợt dọn code |
| **Ngữ nghĩa tên gọi** | Đều là `shippingFeePolicy` của cùng dịch vụ | Một nơi là ưu đãi vận chuyển, nơi khác là kiểm duyệt chi tiêu |

Không một dòng nào trong bảng là bằng chứng tuyệt đối. Một nhóm có thể chưa chia chính sách thành tài liệu; hai module có thể cùng chủ sở hữu nhưng vẫn cần version khác nhau. Cần kết hợp **đặc tả, cuộc trao đổi với domain expert, test, lịch sử và ranh giới kiến trúc**.

## 3. Ví dụ A — Cùng một quy tắc bị sao chép

Giả sử một nền tảng bán hàng có **một chính sách phí giao hàng** cho cả báo giá tức thời và checkout trong **cùng kỳ hiệu lực**:

- Vùng `LOCAL`: phí giao hàng **0 VND**.
- Vùng `REMOTE`: phí giao hàng **50.000 VND**.
- Hai luồng `preview` và `checkout` đều phải dùng cùng quy tắc đó khi xử lý cùng phiên bản giá.

### 3.1. Hiện trạng: hai bản triển khai của cùng chính sách

~~~typescript
type DeliveryZone = "LOCAL" | "REMOTE";

function previewDeliveryFeeVnd(zone: DeliveryZone): number {
  if (zone === "REMOTE") {
    return 50_000;
  }
  return 0;
}

function checkoutDeliveryFeeVnd(zone: DeliveryZone): number {
  const feeVnd = zone === "REMOTE" ? 50_000 : 0;
  return feeVnd;
}
~~~

Cách viết khác nhau đôi chút nhưng cả hai đều mã hóa **một bảng phí**. Nếu ngày mai phí `REMOTE` tăng thành **65.000 VND**, nhóm phải nhớ sửa cả hai nơi. Giả sử chỉ `preview` được cập nhật, người mua thấy phí 65.000 VND trước khi đặt nhưng checkout lại tính 50.000 VND.

Vấn đề chính không phải hai hàm cùng có ba dòng. Vấn đề là **một quyết định nghiệp vụ được lưu ở hai vị trí độc lập**, khiến chúng có thể **phân kỳ**.

### 3.2. Có đủ bằng chứng để gom logic chưa?

Chỉ nên kết luận sau khi xác nhận:

1. Hai luồng dùng **cùng loại phí**, không phải preview “ước tính” và checkout “phí chốt” với quy tắc khác.
2. Chính sách `LOCAL/REMOTE` và thời điểm hiệu lực được **cùng một chủ sở hữu** quản lý.
3. Cả hai đều xử lý **cùng snapshot/version** của biểu phí ở tình huống cần kết quả tương đương.
4. Không có ưu đãi, cam kết giá hoặc ngoại lệ riêng cần áp dụng ở một luồng.

Khi các điều kiện trên đúng, việc trích một hàm chung là hợp lý.

### 3.3. Sau refactoring: đặt chính sách vào một nơi có tên rõ

~~~typescript
function calculateDeliveryFeeVnd(zone: DeliveryZone): number {
  return zone === "REMOTE" ? 50_000 : 0;
}

function previewDeliveryFeeVnd(zone: DeliveryZone): number {
  return calculateDeliveryFeeVnd(zone);
}

function checkoutDeliveryFeeVnd(zone: DeliveryZone): number {
  return calculateDeliveryFeeVnd(zone);
}
~~~

Hai hàm wrapper được giữ nếu hệ thống đang có caller sử dụng tên cũ; nếu chúng chỉ là hàm nội bộ và không thêm hợp đồng nào, có thể cho caller dùng trực tiếp `calculateDeliveryFeeVnd`. Không cần giữ wrapper chỉ để tồn tại thêm một tầng gọi.

Thay đổi chính là **chỉ còn một vị trí triển khai bảng phí**. Tên `calculateDeliveryFeeVnd` diễn đạt đúng **ý nghĩa**, tốt hơn `commonUtil()` hoặc `getFee2()`.

### 3.4. Chú ý phiên bản giá và thời điểm chốt đơn

Ngay cả khi cùng một chính sách, `preview` vào thứ Hai và `checkout` vào thứ Ba **không nhất thiết phải cho cùng số tiền** nếu giá đổi giữa hai thời điểm. Cần phân biệt:

- **Cùng quy tắc, cùng phiên bản**: nên cho cùng kết quả với cùng input.
- **Cùng quy tắc, khác phiên bản hiệu lực**: có thể cho kết quả khác hợp lệ.
- **Hai quy tắc độc lập**: có thể tình cờ giống nhau ở một thời điểm nhưng không có nghĩa vụ đồng bộ.

Nếu sản phẩm **cam kết giữ giá đã báo**, checkout phải dùng snapshot/quote được định danh và xác minh hiệu lực; không thể chỉ gọi lại helper theo giá mới rồi kỳ vọng tự bảo toàn cam kết. Có thể đặt phiên bản trong một đối tượng policy:

~~~typescript
type DeliveryFeePolicy = Readonly<{
  version: string;
  remoteFeeVnd: number;
}>;

function deliveryFeeAt(
  zone: DeliveryZone,
  policy: DeliveryFeePolicy
): number {
  return zone === "REMOTE" ? policy.remoteFeeVnd : 0;
}

const policy2026: DeliveryFeePolicy = {
  version: "shipping-2026-12",
  remoteFeeVnd: 50_000
};

const quotedFeeVnd = deliveryFeeAt("REMOTE", policy2026);
// 50_000
~~~

Đây là ví dụ tổ chức quy tắc, **không phải cơ chế ký hoặc xác minh quote**. Trong sản phẩm thật, `version` phải được quản lý bởi nguồn có thẩm quyền và gắn với hợp đồng báo giá. Việc tham số hóa chính sách chỉ có lợi nếu hệ thống thực sự cần các phiên bản khác nhau; không bắt buộc thêm object cho một mức phí tĩnh và ổn định.

## 4. Ví dụ B — Hai quy tắc tình cờ cùng công thức

Một hệ thống có hai bộ phận độc lập:

- **Khuyến mãi:** khách có **tiền hàng từ 500.000 VND** được miễn phí giao hàng.
- **Mua sắm nội bộ:** một yêu cầu mua vật tư có **tổng giá trị từ 500.000 VND** phải được quản lý phê duyệt.

Ở thời điểm hiện tại, cả hai đều kiểm tra `>= 500_000`.

~~~typescript
function qualifiesForFreeShipping(
  cartSubtotalVnd: number
): boolean {
  return cartSubtotalVnd >= 500_000;
}

function requiresPurchaseApproval(
  purchaseAmountVnd: number
): boolean {
  return purchaseAmountVnd >= 500_000;
}
~~~

Hai hàm giống đến mức công cụ tìm clone có thể đánh dấu. Nhưng **miễn phí giao hàng** và **phê duyệt mua sắm** có những người sở hữu, mục tiêu, đối tượng áp dụng và lịch thay đổi khác nhau.

### 4.1. Refactor hấp tấp có thể tạo coupling sai

~~~typescript
// Tên chung che khuất hai chính sách độc lập.
function meetsImportantAmount(amountVnd: number): boolean {
  return amountVnd >= 500_000;
}

function qualifiesForFreeShippingBad(amountVnd: number): boolean {
  return meetsImportantAmount(amountVnd);
}

function requiresPurchaseApprovalBad(amountVnd: number): boolean {
  return meetsImportantAmount(amountVnd);
}
~~~

Giả sử bộ phận marketing đổi ngưỡng miễn phí giao hàng lên **600.000 VND**, nhưng quy định mua sắm vẫn yêu cầu duyệt từ **500.000 VND**. Nếu người sửa thay `500_000` trong `meetsImportantAmount` bằng `600_000`, vô tình làm **sai quy trình phê duyệt**.

Việc gom một hằng số hay hàm có thể khiến hai chính sách **chia sẻ vòng đời thay đổi không đúng**. Đó là abstraction sai, dù làm giảm số đoạn code trùng nhau.

### 4.2. Giữ quyền sở hữu của hai chính sách

~~~typescript
const FREE_SHIPPING_SUBTOTAL_THRESHOLD_VND = 600_000;
const PURCHASE_APPROVAL_THRESHOLD_VND = 500_000;

function qualifiesForFreeShipping(
  cartSubtotalVnd: number
): boolean {
  return cartSubtotalVnd >=
    FREE_SHIPPING_SUBTOTAL_THRESHOLD_VND;
}

function requiresPurchaseApproval(
  purchaseAmountVnd: number
): boolean {
  return purchaseAmountVnd >=
    PURCHASE_APPROVAL_THRESHOLD_VND;
}
~~~

Hai biểu thức `>=` vẫn giống nhau, nhưng mỗi hàm diễn đạt **một chính sách riêng**. Trong hệ thống lớn, mỗi chính sách có thể nằm trong module và bộ test riêng. Việc giữ lại vài dòng code trùng nhau là lựa chọn có căn cứ khi nó bảo vệ **khả năng thay đổi độc lập**.

### 4.3. Phép thử “ngày mai nếu một bên đổi”

| Sự kiện giả định | Miễn phí giao hàng | Duyệt mua sắm | Có nên tự động thay đổi cùng? |
| --- | --- | --- | --- |
| Marketing tăng ngưỡng lên 600.000 VND | Đổi | Giữ 500.000 VND | **Không** |
| Bộ phận mua sắm tăng ngưỡng lên 800.000 VND | Giữ 600.000 VND | Đổi | **Không** |
| Đổi cách biểu diễn tiền nội bộ từ number sang `MoneyVnd` | Có thể cần cập nhật kiểu | Có thể cần cập nhật kiểu | Có thể cùng thay **hạ tầng**, không đồng nghĩa dùng cùng chính sách |

Điều cuối rất quan trọng: hai đoạn code cùng sửa trong một PR về **kiểu tiền**, formatter hoặc API **không chứng minh** chúng thuộc cùng quy tắc nghiệp vụ. Phải phân biệt *thay đổi kỹ thuật chung* với *thay đổi quyết định nghiệp vụ*.

## 5. “Cùng quy tắc” là cùng hợp đồng, không chỉ cùng công thức

Trong thực tế, hai đoạn code có thể dùng cùng từ “giảm giá” nhưng khác:

| Chiều so sánh | Các khả năng khác nhau | Vì sao ảnh hưởng quyết định gom code? |
| --- | --- | --- |
| **Cơ sở tính** | Tiền hàng, tiền sau thuế, tiền gồm vận chuyển | Cùng phép nhân 0,9 có thể cho giá trị sai khi áp vào đại lượng khác |
| **Thời điểm** | Báo giá, đặt đơn, xuất hóa đơn, hoàn tiền | Chính sách có thể đổi giữa các thời điểm |
| **Phiên bản** | Bảng giá hiện hành, snapshot đã cam kết | Cần bảo toàn lịch sử và khả năng tái hiện |
| **Đơn vị** | VND nguyên, USD minor units, phần trăm | Kiểu `number` che khuất khác biệt về tiền và rounding |
| **Đối tượng** | Thành viên GOLD, khách mới, nhân viên nội bộ | Cùng ngưỡng hiện tại nhưng điều kiện đủ tư cách khác |
| **Ngoại lệ** | Coupon, vùng cấm vận chuyển, chương trình đặc biệt | Một helper quá chung có thể nuốt mất ngoại lệ |
| **Người quản lý** | Marketing, tài chính, pháp chế, vận hành | Mỗi bên có quyền và nhịp thay đổi khác nhau |

Một phát hiện Duplicate Code tốt nên nói được **tri thức nào đang lặp lại**, chứ không chỉ “có 12 dòng giống nhau”.

### 5.1. Một ví dụ cùng cấu trúc nhưng khác khái niệm

~~~typescript
function trialExpiresSoon(daysUntilEnd: number): boolean {
  return daysUntilEnd <= 7;
}

function paymentIsOverdueByAtMostAWeek(
  overdueDays: number
): boolean {
  return overdueDays <= 7;
}
~~~

Hai hàm dùng `<= 7`, nhưng một bên nói về **ngày còn lại trước khi thử nghiệm kết thúc**, bên kia về **số ngày quá hạn thanh toán**. Nếu `overdueDays` có thể âm, hàm thứ hai còn có thể cần thêm điều kiện `>= 0` để phản ánh đúng ý định. Cần làm rõ định nghĩa dữ liệu và yêu cầu từng luồng, thay vì trích `isWithinSevenDays` ngay.

Ví dụ cho thấy **tên hàm giống phép tính** cũng chưa đủ bảo đảm hợp đồng đúng. Khi phát hiện điều kiện sai, đó là **lỗi chức năng** riêng với smell về cấu trúc.

### 5.2. Trường hợp cùng quy tắc nhưng code không giống nhau

~~~typescript
type BasketLine = { unitPriceVnd: number; quantity: number };

function previewSubtotalVnd(lines: BasketLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

function checkoutSubtotalVnd(lines: BasketLine[]): number {
  let sumVnd = 0;
  for (const line of lines) {
    sumVnd += line.quantity * line.unitPriceVnd;
  }
  return sumVnd;
}
~~~

Nếu đặc tả xác nhận hai luồng cùng tính **subtotal của một giỏ theo cùng snapshot đơn giá**, đây là ứng viên trùng tri thức dù cấu trúc vòng lặp khác nhau. Nếu preview có giá ước tính hoặc checkout phải lấy đơn giá đã khóa theo hợp đồng, việc chia sẻ một hàm nhận `BasketLine[]` có thể vẫn đúng **cho phép tính tổng**, nhưng phần **chọn nguồn dữ liệu giá** phải giữ ranh giới riêng.

Một hàm chung thường nên nén **quy tắc thật sự chung**, không gom cả các bước trước/sau khác biệt vào một chuỗi `if (isCheckout)` phức tạp.

## 6. Cách kiểm chứng thay vì chỉ nhìn kết quả từ công cụ tìm clone

Công cụ có thể đo mức tương đồng văn bản, token hoặc cấu trúc AST. Nó hữu ích để **tìm các ứng viên cần review**; việc hai khối giống nhau 80–100% không tự chứng minh chúng cùng chính sách. Cũng không phải mọi bản sao tri thức đều có token giống nhau.

### 6.1. Quy trình phân tích một cặp đoạn mã

1. **Mô tả hành vi riêng của từng đoạn.** Ghi đầu vào, đầu ra, side effect, điều kiện biên, dữ liệu được đọc và đơn vị đo.
2. **Truy nguồn đặc tả.** Tìm user story, business rule, API contract hoặc người chịu trách nhiệm chính sách; tránh suy diễn từ tên hàm.
3. **So sánh ngữ nghĩa.** Có cùng mục đích, cùng đối tượng áp dụng, cùng phiên bản, cùng ngoại lệ và cách làm tròn không?
4. **Thử một yêu cầu thay đổi giả định.** Nếu một bên đổi, bên kia có bắt buộc đổi theo cùng đặc tả không?
5. **Tra lịch sử có chọn lọc.** Đọc PR/commit cho vài lần đổi **cùng loại nghiệp vụ**; ghi trường hợp sửa đồng bộ hoặc bỏ sót.
6. **Đối chiếu test.** Hai đoạn có cùng bộ ví dụ hợp đồng, hay chỉ trùng một vài input “đẹp”?
7. **Kết luận với mức độ chắc chắn.** Cùng quy tắc, khác quy tắc hoặc chưa đủ thông tin; chọn phạm vi refactoring tương ứng.

### 6.2. Mẫu ghi bằng chứng ngắn

~~~text
Vị trí A: quote/previewDeliveryFeeVnd
Vị trí B: order/checkoutDeliveryFeeVnd

Quan sát:
- Cả hai: LOCAL = 0; REMOTE = 50.000 VND
- Hai cách viết khác nhau nhưng biểu thị cùng bảng phí hiện tại

Giả thuyết:
- Cùng một chính sách phí giao cho kỳ hiệu lực hiện hành

Cần xác minh:
- Cùng chủ sở hữu quy tắc và phạm vi áp dụng?
- Quote có khóa giá hay có thể tính lại ở checkout?
- Có ngoại lệ riêng theo kênh, khu vực, thời điểm không?

Quyết định sau xác minh:
- Nếu cùng chính sách và snapshot: dùng chung policy/helper
- Nếu hợp đồng độc lập: giữ tách biệt và đặt tên làm rõ
~~~

Mẫu này giúp reviewer hoặc người nhận issue biết **vì sao** hai nơi có thể được gom, thay vì chỉ nhận yêu cầu “DRY hai hàm”.

## 7. Sử dụng lịch sử thay đổi và chỉ số đúng mục đích

Khi codebase lớn, không ai có thể đọc từng cặp đoạn mã. Số liệu có thể giúp ưu tiên điều tra:

| Nguồn | Giúp nhận ra | Giới hạn |
| --- | --- | --- |
| **Clone detector** | Vùng code giống văn bản, token, AST hoặc cấu trúc | Có false positive; không tìm hết trùng tri thức diễn đạt khác |
| **Tỷ lệ trùng lặp** | Module nào có lượng bản sao nhiều bất thường | Tỷ lệ cao không bằng rủi ro cao; code sinh tự động có thể chiếm tỷ lệ lớn |
| **Co-change trong commit/PR** | Hai vùng thường sửa cùng loại thay đổi | Commit có thể trộn format, refactor hoặc đổi API không liên quan nghiệp vụ |
| **Lỗi do bỏ sót một bản sao** | Bằng chứng mạnh về chi phí duy trì cùng quy tắc | Không thấy lỗi lịch sử không có nghĩa rủi ro bằng không |
| **Tần suất thay chính sách** | Có đáng đầu tư tập trung hóa không | Quy tắc ít đổi vẫn có thể quan trọng nếu sai gây hậu quả lớn |
| **Số call site / fan-in** | Mức ảnh hưởng nếu thay một helper chung | Tập trung sai có thể làm nhiều luồng phụ thuộc một thay đổi |
| **Test và contract fixture** | Bảo vệ các trường hợp giống/khác được yêu cầu | Test xanh không chứng minh ý định hai quy tắc giống nhau |

Ví dụ, hai hàm được sửa trong cùng ba PR vì lần lượt đổi mức phí giao hàng **có thể** củng cố nhận định cùng một chính sách. Nhưng nếu ba PR đó đều là nâng TypeScript, chạy formatter và đổi tên biến, dữ kiện co-change **không đủ giá trị về ngữ nghĩa**.

Nếu cần báo cáo, nên diễn đạt: “Đã xác nhận hai luồng sử dụng cùng bảng phí và đã có một lỗi do cập nhật thiếu” thay vì “độ trùng lặp 87% nên bắt buộc refactor”.

## 8. Khi gom logic: chọn đúng mức trừu tượng

Có nhiều cách giảm việc duy trì trùng một quy tắc:

| Tình huống | Hướng cân nhắc | Cần tránh |
| --- | --- | --- |
| Cùng phép tính thuần, cùng hợp đồng | **Extract Function** với tên theo quy tắc | `commonCalculation()` không nói ý định |
| Cùng chính sách nhiều tham số, có version hoặc cấu hình | **Extract Class/Policy** hoặc value object cho cấu hình | Một `Options` chứa mọi thứ của nhiều miền |
| Logic ở sai đối tượng | **Move Method** sau khi xác nhận nơi sở hữu hành vi | Chuyển logic sang nơi chỉ có nhiều field được đọc |
| Nhiều nơi dùng một mức cấu hình chung có vòng đời riêng | Nguồn cấu hình chính sách được quản lý rõ, có cách phân phối/caching phù hợp | Đọc global mutable state tùy tiện hoặc thay đổi phiên bản giữa giao dịch |
| Cùng giao thức kỹ thuật, khác chính sách | Chia sẻ thư viện **kỹ thuật** ở mức thật sự ổn định; giữ chính sách riêng | Tạo một `BusinessRulesUtil` thống trị nhiều bounded context |

**DRY (Don't Repeat Yourself)** thường được hiểu sâu hơn là *đừng duy trì cùng một tri thức ở nhiều nguồn không đồng bộ*. **Chỉ gom dòng code giống nhau** có thể tạo ra một abstraction chứa nhiều nhánh điều kiện kiểu `if (useCase === "purchaseApproval")`, dẫn đến **coupling** và khó thay đổi hơn.

### 8.1. Đừng đưa sự khác biệt nghiệp vụ thành cờ boolean trong helper chung

~~~typescript
// Một abstraction "tổng hợp" đáng nghi:
function meetsThreshold(
  amountVnd: number,
  isMarketingRule: boolean
): boolean {
  const threshold = isMarketingRule ? 600_000 : 500_000;
  return amountVnd >= threshold;
}
~~~

Hàm này biết **hai chính sách độc lập** nhưng đặt chúng dưới một boolean khó hiểu. Khi mỗi chính sách có ngoại lệ riêng, helper sẽ ngày càng nhiều nhánh và trở thành điểm thay đổi chung không cần thiết.

Ngược lại, một toán tử so sánh chung `amount >= threshold` không nhất thiết là xấu; nó chỉ quá đơn giản để cần abstraction riêng. Có thể giữ `qualifiesForFreeShipping` và `requiresPurchaseApproval` mỗi nơi tự diễn đạt điều kiện, hoặc đưa từng chính sách về module chủ sở hữu.

### 8.2. Chia sẻ “cơ chế” nhưng giữ tách biệt “chính sách”

Ví dụ hai nhóm đều cần đọc `MoneyVnd` từ JSON. Việc dùng chung parser **kiểm tra số nguyên VND an toàn** có thể hợp lý, trong khi các ngưỡng nghiệp vụ của marketing và mua sắm vẫn tách. Hãy phân biệt:

- **Cơ chế kỹ thuật:** parse tiền, xử lý kết nối database, chuẩn hóa định dạng theo một giao thức.
- **Quy tắc miền:** điều kiện giảm giá, hạn mức phê duyệt, điểm thành viên, mức phụ phí.

Một cơ chế có thể dùng chung cho các miền nếu hợp đồng kỹ thuật giống nhau. Điều đó **không biến hai quyết định nghiệp vụ** thành một chính sách.

## 9. Viết test để bảo vệ cả sự giống nhau lẫn khác nhau

### 9.1. Test cho một chính sách đã được tập trung

Ví dụ dưới đây dùng Vitest và `calculateDeliveryFeeVnd` ở mục 3. Hai luồng dùng helper đó theo cùng phiên bản policy.

~~~typescript
import { describe, expect, it } from "vitest";

describe("shipping fee policy", () => {
  it("LOCAL không mất phí", () => {
    expect(calculateDeliveryFeeVnd("LOCAL")).toBe(0);
  });

  it("REMOTE có phí 50.000 VND", () => {
    expect(calculateDeliveryFeeVnd("REMOTE")).toBe(50_000);
  });

  it("preview và checkout dùng cùng phí ở cùng phiên bản", () => {
    expect(previewDeliveryFeeVnd("REMOTE")).toBe(50_000);
    expect(checkoutDeliveryFeeVnd("REMOTE")).toBe(50_000);
  });
});
~~~

Điểm quan trọng: expected value `50_000` là **dữ kiện hợp đồng**, không phải giá trị lấy bằng cách gọi lại chính helper đang được test. Nếu chỉ viết:

~~~typescript
expect(previewDeliveryFeeVnd("REMOTE"))
  .toBe(checkoutDeliveryFeeVnd("REMOTE"));
~~~

thì test vẫn xanh khi **cả hai đều sai giống nhau**, ví dụ cùng trả 65.000 VND trong khi hợp đồng kỳ hiện tại yêu cầu 50.000 VND. Cần kiểm tra **tính đúng của quy tắc**, sau đó mới kiểm tra **sự thống nhất giữa các luồng**.

Khi phí lấy từ policy theo version, test nên cố định **version/snapshot** hoặc dữ liệu cấu hình; tránh dựa trên mức phí “hiện tại” thay đổi ngầm ngoài test.

### 9.2. Test khẳng định hai chính sách độc lập

Với hai hàm ở mục 4 sau khi marketing đã đổi ngưỡng:

~~~typescript
import { expect, it } from "vitest";

it("miễn phí giao từ 600.000 VND", () => {
  expect(qualifiesForFreeShipping(599_999)).toBe(false);
  expect(qualifiesForFreeShipping(600_000)).toBe(true);
});

it("mua sắm vẫn cần duyệt từ 500.000 VND", () => {
  expect(requiresPurchaseApproval(499_999)).toBe(false);
  expect(requiresPurchaseApproval(500_000)).toBe(true);
});

it("tại 550.000 VND, hai chính sách được phép khác nhau", () => {
  expect(qualifiesForFreeShipping(550_000)).toBe(false);
  expect(requiresPurchaseApproval(550_000)).toBe(true);
});
~~~

Test cuối không phải yêu cầu cố làm hai hàm khác nhau; nó chứng minh **sự độc lập đã được đặc tả**. Khi ngưỡng một bên thay đổi, các test bên kia bảo vệ việc không đổi theo ngoài ý muốn.

### 9.3. Test hồi quy trước khi trích xuất logic

Khi chuẩn bị gom quy tắc, hãy kiểm tra:

1. **Giá trị biên:** đúng ngưỡng, ngay dưới và ngay trên.
2. **Đơn vị và làm tròn:** VND, phần trăm, thuế, phí giao có tính trước hay sau ưu đãi.
3. **Dữ liệu rỗng/không hợp lệ:** đầu vào phải được chặn ở đâu theo hợp đồng.
4. **Phiên bản và thời điểm:** giá báo trước, giá đã cam kết và chính sách mới có được dùng ở cùng bước không.
5. **Side effect:** phần chung mới có gọi IO, cập nhật state hoặc ném exception khác không.
6. **Mọi caller:** cập nhật hết nơi dùng, kể cả job nền, event consumer và code nằm ngoài module hiện tại.

**Refactoring** phải giữ hành vi mong đợi. Nếu phát hiện hai bản sao đang **phân kỳ và một bản sai**, cần xác định bản nào đúng theo đặc tả; không chọn bản “có vẻ sạch hơn” rồi bắt cả hai dùng nó mà thiếu test.

## 10. Quan hệ với Shotgun Surgery và những smell khác

Một quy tắc bị sao chép ở nhiều nơi có thể làm lần thay đổi nhỏ phải sửa nhiều file. Khi điều đó thực sự xảy ra thường xuyên và dễ bỏ sót, ta có thể gặp cả **Duplicate Code** lẫn **Shotgun Surgery**.

| Smell | Có thể xuất hiện cùng Duplicate Code như thế nào? | Cách xác minh riêng |
| --- | --- | --- |
| **Long Method** | Mỗi luồng vừa tính giá vừa làm IO, khiến công thức chung nằm sâu trong hàm dài | Xem trách nhiệm và mức trừu tượng bên trong từng hàm |
| **Large Class** | Một lớp tự triển khai nhiều quy tắc vốn thuộc các module khác nhau | Kiểm tra toàn lớp và những lý do thay đổi độc lập |
| **Feature Envy** | Helper chiết khấu thao tác quá nhiều dữ liệu của một domain object khác | Xác định nơi sở hữu hành vi/không chỉ đếm field |
| **Duplicate Code** | Một quyết định nghiệp vụ được triển khai ở hai hoặc nhiều nơi | Đối chiếu contract, policy owner, version và lịch sử |
| **Shotgun Surgery** | Một thay đổi chính sách phải cập nhật nhiều vùng độc lập, có nguy cơ bỏ sót | Theo dõi các PR tương tự và số điểm phải sửa thật |

Không nên suy ra Shotgun Surgery chỉ vì code trùng ở hai nơi: có thể chúng chưa bao giờ cần đổi cùng nhau hoặc nằm trong hai bounded context độc lập. Cũng không nên coi mọi thay đổi chạm nhiều file là smell; cập nhật test, tài liệu và client khi thay một API có thể là hệ quả chính đáng.

Ngược lại, **Shotgun Surgery có thể xuất hiện mà không có code clone**: cùng một quy tắc được thể hiện khác nhau trong tính giá, cấu hình và một stored procedure, khiến mỗi thay đổi phải sửa nhiều hệ thống. Tư duy chẩn đoán phải nhìn **tri thức thay đổi ở đâu**, không chỉ tìm đoạn text giống nhau.

## 11. Khi nào nên chấp nhận trùng lặp có chủ đích?

Có những tình huống giữ logic riêng là quyết định thiết kế hợp lý:

- **Hai bounded context độc lập** có khái niệm và vòng đời riêng, dù cùng công thức hôm nay.
- **Hai luật khác nguồn thẩm quyền**, chẳng hạn quy định pháp chế và chiến dịch marketing, có thể đổi độc lập.
- **Code sinh tự động** từ cùng schema hoặc compiler, không phải nơi cần refactor bằng tay; sửa ở nguồn sinh.
- **Ví dụ/test độc lập** có vài dòng setup giống nhau nhưng mỗi fixture diễn đạt một mục tiêu khác.
- **Các dịch vụ triển khai độc lập** có cơ chế trao đổi hợp đồng/version riêng; việc dùng một thư viện chung có thể gây coupling release không cần thiết.

Điều đó không có nghĩa “copy-paste thoải mái”. Cần ghi rõ **vì sao sự độc lập là mong muốn**, test hợp đồng riêng và tránh để giống nhau tình cờ khiến người sau tưởng phải đồng bộ mọi thay đổi. Nếu phát hiện hai bản code có *chính một quy tắc* và cần đồng bộ liên tục, tìm điểm sở hữu chung vẫn là hướng mạnh.

### 11.1. Đừng dùng quy tắc “lặp ba lần mới tách” một cách máy móc

Một quy tắc quan trọng có thể cần nguồn sự thật chung ngay từ **lần sao chép thứ hai** nếu sai khác gây tác động lớn. Ngược lại, ba phép so sánh `>= 500_000` ở ba miền khác nhau chưa phải lý do gom thành một helper. “Rule of three” chỉ là lời nhắc tránh trừu tượng hóa quá sớm, **không thay thế việc kiểm chứng ý định**.

### 11.2. Chi phí abstraction cũng cần được tính

Một policy chung được nhiều service gọi có thể:

- Tạo một điểm thay đổi trung tâm dễ quản trị.
- Giảm lỗi bỏ sót nơi cập nhật.
- Nhưng cũng có thể ép các miền phải deploy cùng phiên bản hoặc thêm một dependency khó quản lý.

Đánh giá theo **mức độ độc lập thật sự**, tính nhất quán cần thiết và cơ chế phân phối/version của hệ thống. Trong monolith, một module policy dùng chung có thể đơn giản. Trong hệ thống phân tán, có thể cần publish policy version, chia sẻ dữ liệu cấu hình hoặc duy trì hợp đồng đồng bộ, chứ không nhất thiết đưa mọi service vào một thư viện code chung.

## 12. Bài luyện phân loại: trùng quy tắc hay giống nhau tình cờ?

Đọc mỗi tình huống, xác định **bằng chứng hiện có**, **điều cần xác minh** và **hướng xử lý**.

### Tình huống A — Hai kênh checkout

Ứng dụng web và mobile cùng cho GOLD giảm 10% tiền hàng. Hai codebase tự tính tiền; khi ưu đãi đổi, nhóm sản phẩm luôn yêu cầu cả hai cập nhật cùng ngày. Đã từng có lỗi mobile tính 10% trong khi web tính 8%.

**Gợi ý:** Có bằng chứng mạnh về **một quy tắc bị triển khai nhiều nơi**, còn cơ chế chia sẻ phải xét kiến trúc và contract của từng client. Có thể đưa tính giá về backend policy có version, hoặc một nguồn chính sách quản lý tập trung; test hợp đồng trên web/mobile. Không chỉ phát hành helper mới rồi giả định mọi phiên bản client tự đồng bộ.

### Tình huống B — Hai ngưỡng 500.000 VND

Marketing dùng 500.000 VND để miễn phí giao; finance dùng 500.000 VND để phê duyệt chi phí. Không có yêu cầu phải thay chúng cùng nhau.

**Gợi ý:** **Hai quy tắc độc lập**, trùng giá trị và toán tử. Giữ tên và chính sách riêng; test tách biệt. Có thể chia sẻ kiểu tiền hoặc cơ chế validation khi phù hợp.

### Tình huống C — Cùng phép nhân 10% trong hoàn tiền và giảm giá

`calculateDiscount` và `calculateRefundFee` đều nhân 0,1. Một cái giảm giá trước thuế, một cái thu phí xử lý hoàn tiền sau giao hàng. Hai chính sách do nhóm khác nhau sở hữu.

**Gợi ý:** Trùng phép tính, **không phải cùng một quy tắc**. Không tạo `applyTenPercent()` chung chỉ vì có 0,1. Kiểm tra thêm cơ sở tính, rounding và điều kiện áp dụng cho từng luồng.

### Tình huống D — Hai công thức subtotal không giống cú pháp

Luồng preview dùng `reduce`, checkout dùng `for`; yêu cầu khẳng định cả hai phải tính cùng subtotal trên cùng snapshot đơn giá. Một lần sửa xử lý số lượng âm chỉ cập nhật preview.

**Gợi ý:** Ứng viên **Duplicate Code về tri thức nghiệp vụ** dù cấu trúc khác. Viết test theo đặc tả xác thực số lượng, subtotal và trường hợp biên trước khi trích hàm chung. Nếu số lượng âm vốn không hợp lệ, cần xác định nơi validate đầu vào; không đưa bug cũ vào helper chung.

### Tình huống E — Hai bộ tính ngày “trễ 7 ngày”

Một hàm tính ngày thông báo trước khi dùng thử hết hạn; một hàm xác định khoản thanh toán quá hạn trong bảy ngày. Cả hai đều dùng số 7 và thư viện ngày giống nhau.

**Gợi ý:** Chưa đủ căn cứ để gom **chính sách**. Xác minh định nghĩa ngày, timezone, inclusive/exclusive boundary và ai sở hữu từng quy tắc. Có thể chia sẻ **thư viện xử lý ngày chuẩn**, nhưng giữ hai phép quyết định nghiệp vụ riêng.

### Tình huống F — Hai module dùng cùng cấu hình thuế

Xuất hóa đơn và kế toán đều cần cùng biểu thuế theo quốc gia và **thời điểm phát sinh giao dịch**. Hiện mỗi module lưu một bản biểu thuế; đã có lỗi do cập nhật một bản muộn.

**Gợi ý:** Có bằng chứng về **cùng dữ liệu/quy tắc có version**; nên tìm chủ sở hữu policy và cách phân phối theo thời điểm hiệu lực, thêm contract test. Không đơn giản thay mọi lần tính thuế cũ bằng biểu thuế mới nhất, vì hóa đơn lịch sử cần dùng biểu thuế tại thời điểm phù hợp.

### Tình huống G — Clone detector báo 92% giống

Hai class DTO ở hai giao thức khác nhau có 92% dòng giống nhau; một class phải giữ `snake_case` theo API V1, class kia dùng `camelCase` cho event V2. Chưa có lần sửa nghiệp vụ nào buộc hai DTO thay cùng nhau.

**Gợi ý:** Mức tương đồng code **không đủ** để kết luận một chính sách bị sao chép. Hai contract có vòng đời khác nhau; việc gom DTO vào một kiểu chung có thể làm các version phụ thuộc không cần thiết. Xác minh source schema và consumer trước khi đề xuất hợp nhất.

## 13. Mẫu quyết định refactoring cho review hoặc issue

Khi tạo issue, mô tả vấn đề bằng **quy tắc** và **rủi ro thay đổi**:

~~~text
Tiêu đề: Hai luồng báo giá và checkout triển khai cùng biểu phí REMOTE

Nguồn nghiệp vụ:
- Chính sách giao hàng chung do nhóm vận hành quản lý
- LOCAL = 0 VND, REMOTE = 50.000 VND ở kỳ hiệu lực hiện hành

Phát hiện:
- previewDeliveryFeeVnd() và checkoutDeliveryFeeVnd()
- Hai nơi giữ cùng bảng phí nhưng khác cách viết
- Lịch sử có lần phí thay đổi mà chỉ một nơi được sửa

Cần xác minh trước khi gộp:
- Quote có khóa phiên bản giá hay phải tính theo phí hiện hành?
- Hai luồng có ưu đãi/ngoại lệ riêng không?

Phương án:
- Đặt quy tắc tính phí vào policy/helper có chủ sở hữu rõ
- Giữ wrapper nếu API/caller cũ cần tương thích
- Test mức phí và sự thống nhất ở cùng snapshot

Tiêu chí hoàn thành:
- Không còn hai nguồn độc lập triển khai cùng bảng phí
- Test biên, version và call site liên quan đạt
- Hành vi, lỗi và side effect của luồng checkout giữ đúng hợp đồng
~~~

Với trường hợp giống nhau tình cờ, issue có thể ghi ngược lại: “`qualifiesForFreeShipping` và `requiresPurchaseApproval` đang có cùng ngưỡng nhưng thuộc hai chính sách độc lập; **không trích helper chung**. Giữ test và ngưỡng ở từng module.” Đây cũng là một kết luận kỹ thuật có giá trị, vì nó ngăn abstraction sai trong những lần dọn code sau.

## 14. Checklist trước khi gom hai đoạn code

- [ ] Đã xác định **tri thức nghiệp vụ** hoặc cơ chế kỹ thuật nào đang được lặp lại, thay vì chỉ so sánh cú pháp?
- [ ] Hai nơi có **cùng mục đích, đầu vào, đầu ra, đơn vị, rounding và ngoại lệ** không?
- [ ] Hai nơi có cùng **người sở hữu chính sách, phạm vi áp dụng và thời điểm hiệu lực** không?
- [ ] Nếu quy tắc A đổi ngày mai, có **bắt buộc** quy tắc B đổi theo cùng yêu cầu không?
- [ ] Đã xem lịch sử thay đổi theo **chủ đề nghiệp vụ**, tách khỏi commit format/migration/chore?
- [ ] Đã xác minh tình huống preview/checkout có **snapshot giá hoặc policy version** khác nhau không?
- [ ] Test có dùng **expected value từ đặc tả**, tránh chỉ đối chiếu hai hàm với nhau?
- [ ] Nếu gom code, helper/policy mới có tên và ranh giới **thuộc đúng chủ sở hữu tri thức** không?
- [ ] Có tạo coupling mới, nhánh điều kiện theo use case hoặc dependency triển khai không cần thiết không?
- [ ] Nếu giữ tách biệt, đã có **lý do, tên và test độc lập** giúp người sau hiểu vì sao không nên gom chưa?
- [ ] Khi refactor, các call site, hành vi, xử lý lỗi, rounding và side effect vẫn đúng hợp đồng?

**Điều cần nhớ:** Hai đoạn mã cùng chữ **không nhất thiết là một Duplicate Code cần chữa**, và hai đoạn mã khác cú pháp **vẫn có thể sao chép cùng tri thức nghiệp vụ**. Hãy đi từ **ý định, nguồn sở hữu, lý do thay đổi, thời điểm hiệu lực và test hợp đồng** để xác định có một hay hai quy tắc. Nếu chỉ có **một nguồn sự thật nghiệp vụ**, gom logic phù hợp sẽ giảm nguy cơ phân kỳ. Nếu hai chính sách **độc lập về ý nghĩa và vòng đời**, giữ chúng riêng thường an toàn hơn việc tạo một abstraction chung chỉ để giảm số dòng trùng lặp.
