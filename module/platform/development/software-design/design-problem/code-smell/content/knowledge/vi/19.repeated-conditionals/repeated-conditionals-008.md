# Xử lý cờ điều khiển hành vi và tổ hợp điều kiện khó kiểm thử

Một hệ thống bán hàng có ba cách nhận hàng: **nhận tại cửa hàng**, **giao tiêu chuẩn** và **giao nhanh**. Ban đầu, một hàm nhận hai cờ **isPickup** và **isExpress**. Sau đó, bộ phận báo giá, tạo lệnh điều phối, hiển thị địa điểm và gửi thông báo đều tự kiểm tra hai cờ ấy. Khi xuất hiện tổ hợp **isPickup = true** và **isExpress = true**, mỗi nơi có thể chọn một nhánh khác nhau: có nơi ưu tiên nhận tại cửa hàng, có nơi cộng phụ phí giao nhanh, có nơi yêu cầu địa chỉ giao hàng.

Tình huống này là ứng viên của **Repeated Conditionals (điều kiện lặp lại)**: cùng một quyết định hoặc phân loại nghiệp vụ được diễn đạt bằng nhiều chuỗi điều kiện ở nhiều vị trí. Khi điều kiện phải được sửa đồng bộ, rủi ro của **Duplicate Code** và **Shotgun Surgery** tăng lên. Nếu đầu vào còn có nhiều **cờ điều khiển hành vi**, số tổ hợp có thể tăng nhanh, trong khi không phải tổ hợp nào cũng có ý nghĩa.

Nhưng **không phải mọi boolean, câu lệnh if hoặc switch đều là code smell**. Một tùy chọn **muốn nhận SMS hay không** có thể thực sự độc lập với cách giao hàng. Một feature flag dành cho rollout có thể cần tồn tại tạm thời. Một phép kiểm tra bảo mật ở điểm nhập dữ liệu không nên bị bỏ chỉ để giảm số if. Bài học thuộc chương **Điều kiện lặp lại** tập trung vào cách phát hiện điều kiện khó kiểm thử, phân loại trục biến thiên, loại bỏ trạng thái vô nghĩa và chọn refactoring đúng phạm vi, dựa trên **đặc tả, test và ảnh hưởng bảo trì**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cờ thể hiện dữ kiện** với **cờ chọn hành vi**, cờ rollout và các điều kiện có chủ sở hữu khác nhau.
2. Phân tích vì sao nhiều boolean dễ tạo **tổ hợp không hợp lệ**, đặc biệt khi các cờ thực chất là những lựa chọn loại trừ nhau.
3. Lập **bảng quyết định** và **ma trận kiểm thử** theo các biến thể có nghĩa, trường hợp lỗi và giá trị biên.
4. Áp dụng **Replace Parameter with Explicit Methods**, **discriminated union**, **policy table**, **Extract Function** hoặc **Strategy/Polymorphism** khi có bằng chứng phù hợp.
5. Giữ nguyên hành vi của các tổ hợp hợp lệ khi refactor, đồng thời tách những thay đổi chính sách hoặc sửa lỗi đã được chấp thuận.
6. Nhận biết khi nào nên giữ điều kiện tường minh thay vì tạo abstraction quá phức tạp.

## 1. Repeated Conditionals là dấu hiệu gì?

Một câu điều kiện là công cụ lập trình bình thường. **Smell** xuất hiện khi **cùng một quyết định nghiệp vụ** được đưa ra lặp lại ở nhiều nơi, thường dựa vào cùng một nhóm giá trị nhưng có nguy cơ hiểu hoặc thay đổi quy tắc không nhất quán.

Ví dụ:

~~~typescript
function deliveryFee(isPickup: boolean, isExpress: boolean): number {
  if (isPickup) return 0;
  if (isExpress) return 30_000;
  return 12_000;
}

function dispatchRoute(isPickup: boolean, isExpress: boolean): string {
  if (isPickup) return "STORE_PICKUP";
  if (isExpress) return "EXPRESS_COURIER";
  return "STANDARD_COURIER";
}

function deliveryMessage(isPickup: boolean, isExpress: boolean): string {
  if (isPickup) return "Nhận hàng tại cửa hàng";
  if (isExpress) return "Giao nhanh đến địa chỉ";
  return "Giao tiêu chuẩn đến địa chỉ";
}
~~~

Cả ba hàm liên tục quyết định một đơn hàng thuộc **loại nhận hàng nào**. Khi thêm phương thức **nhận tại tủ hàng**, ba nơi có thể phải sửa. Khi thứ tự ưu tiên của cờ thay đổi, chúng có thể hiểu khác nhau.

Tuy nhiên, ba hàm có **trách nhiệm đầu ra khác nhau**: phí, lệnh điều phối và nội dung hiển thị. Không nên hợp nhất mọi thứ vào một “siêu hàm” chỉ vì chúng cùng nhìn vào mode. Điều cần tìm là **khái niệm phân loại chung** và **quy tắc nào thực sự phải thay đổi cùng nhau**.

### 1.1. Các biểu hiện nên điều tra

| Biểu hiện | Giả thuyết | Điều phải kiểm chứng |
| --- | --- | --- |
| Cùng nhóm if/else xuất hiện tại nhiều service. | Cùng quyết định bị nhân bản. | Những nhánh ấy có đúng cùng ngữ nghĩa nghiệp vụ không? |
| Các hàm nhận 3–5 boolean để chọn cách thực thi. | API cho phép nhiều tổ hợp không có nghĩa. | Những trục nào loại trừ nhau, những trục nào độc lập? |
| Một nhánh “mặc định” tiếp nhận cả giá trị lạ. | Có thể che input không hợp lệ. | Hợp đồng có cho phép fallback hay phải từ chối? |
| Sửa một loại đơn cần thay nhiều switch. | Có thể có Shotgun Surgery. | Các sửa đổi có thật sự phải đồng bộ hay thuộc policy khác nhau? |
| Test chỉ kiểm tra nhánh mặc định. | Nhiều hành vi và tổ hợp chưa được bảo vệ. | Có test cho nhánh đặc thù, biên và lỗi không? |
| Cờ được truyền bằng giá trị true/false không có tên ở call site. | Khó hiểu ý định lời gọi. | Cờ đó chọn một hành vi hay mô tả dữ kiện hợp lệ? |
| Một method dùng cờ để thực hiện tác dụng phụ hoàn toàn khác. | Có thể cần hai use case hoặc strategy. | Có chung giao dịch, hợp đồng và lý do thay đổi không? |

### 1.2. Điều kiện lặp không tự động đòi polymorphism

**Replace Conditional with Polymorphism** là một kỹ thuật có ích khi có nhiều loại với hành vi khác nhau và các biến thể thực sự có trách nhiệm riêng. Nhưng nếu chỉ có ba lựa chọn đơn giản và cố định, **discriminated union + một hàm quyết định có tên** có thể dễ đọc và ít lớp hơn.

Mục tiêu không phải “không còn switch”, mà là **mỗi quy tắc có một chủ sở hữu rõ, tổ hợp không hợp lệ bị chặn và mỗi biến thể được kiểm thử đúng nghĩa**.

## 2. Phân loại cờ trước khi quyết định xóa

Chữ **boolean** chỉ là kiểu dữ liệu. Ý nghĩa của nó phụ thuộc vào hợp đồng.

### 2.1. Cờ chọn hành vi

~~~typescript
function deliverOrder(orderId: string, isPickup: boolean): void {
  if (isPickup) {
    // Bàn giao tại cửa hàng.
  } else {
    // Gửi đơn cho đơn vị giao tận nhà.
  }
}
~~~

**isPickup** chọn một trong hai luồng có trách nhiệm khác nhau. Nếu sau này có nhiều cách nhận hàng, các boolean loại trừ nhau có thể trở thành biểu diễn kém phù hợp. Một loại có tên **FulfillmentMode** hoặc hai phương thức **schedulePickup / scheduleHomeDelivery** thường diễn đạt ý định tốt hơn.

### 2.2. Cờ mô tả một dữ kiện thực sự

~~~typescript
type ProductAvailability = Readonly<{
  sku: string;
  isDiscontinued: boolean;
}>;
~~~

Nếu sản phẩm thực sự có thuộc tính “đã ngừng kinh doanh hay chưa”, boolean có thể là dữ kiện miền rõ ràng. Không cần đổi mọi boolean thành class hoặc enum chỉ vì lo code smell.

Nhưng khi một boolean như **isDiscontinued** phải được suy từ nhiều trạng thái khác và có thể mâu thuẫn với **status**, nên xem có dữ liệu trùng lặp cần đồng bộ hay không.

### 2.3. Tùy chọn độc lập với hành vi chính

**notifyBySms** có thể là lựa chọn người dùng, độc lập với việc nhận tại cửa hàng hay giao tận nhà. Nếu cho phép cả ba phương thức nhận hàng với hai trạng thái thông báo, đây là **hai trục biến thiên thật**, không nên ép tất cả thành sáu tên loại đơn chỉ để không dùng boolean.

Nếu **notifyBySms = true** đòi hỏi một số điện thoại hợp lệ, hãy bảo vệ phụ thuộc đó tại ranh giới hoặc mô hình thông báo riêng. Không nhất thiết nhét thông tin SMS vào loại hình giao hàng.

### 2.4. Feature flag dành cho triển khai

**useNewPricingEngine** có thể tạm chọn phiên bản báo giá cũ/mới trong rollout. Nó khác với thuộc tính nghiệp vụ của đơn hàng; cần owner, cách đo tác động, điều kiện rollback và kế hoạch loại bỏ cờ sau rollout.

Không nên biến một feature flag tạm thời thành một loại trạng thái miền vĩnh viễn. Ngược lại, không nên xóa cờ trước khi nghĩa vụ rollback hoặc các deployment được hỗ trợ đã kết thúc.

### 2.5. Cờ kỹ thuật của API hoặc bitmask

Một số thư viện dùng bitmask, quyền truy cập hoặc các option cấu hình thật sự trực giao. Nếu hợp đồng đã được công bố, việc đổi chúng sang union chỉ vì muốn “ít boolean” có thể làm API khó dùng và phá tương thích. Cần kiểm tra đặc tả và quyền sở hữu trước.

## 3. Vấn đề tổ hợp: hai cờ có thể mô tả ba trạng thái

Với hai boolean **isPickup** và **isExpress**, có tối đa:

\[
2^2 = 4
\]

tổ hợp ở mức giá trị kiểu. Nhưng nghiệp vụ ví dụ chỉ có **ba loại nhận hàng hợp lệ**.

| isPickup | isExpress | Ý nghĩa | Hợp lệ? |
| --- | --- | --- | --- |
| false | false | Giao tiêu chuẩn tới nhà | Có |
| false | true | Giao nhanh tới nhà | Có |
| true | false | Nhận tại cửa hàng | Có |
| true | true | Vừa nhận tại cửa hàng, vừa giao nhanh | **Không** theo đặc tả bài |

Trong mã cũ, câu điều kiện **if (isPickup)** thường được xét trước và trả về nhánh nhận tại cửa hàng. Điều này khiến **true/true bị chấp nhận ngầm**, nhưng không chứng minh tổ hợp ấy có nghĩa. Một nơi khác có thể xét **isExpress** trước, dẫn tới phí giao nhanh cho đơn nhận tại cửa hàng.

Nếu thêm cờ **notifyBySms** độc lập, có **2³ = 8** tổ hợp về mặt boolean, nhưng chỉ có **3 × 2 = 6** tổ hợp hợp lệ về mode và lựa chọn thông báo. Điều kiện có điện thoại khi bật SMS còn bổ sung **bất biến dữ liệu**, không phải một loại giao hàng thứ tư.

### 3.1. Khi có nhiều cờ, số tổ hợp tăng nhanh

Với n cờ nhị phân độc lập về mặt cú pháp, số cấu hình tối đa là:

\[
C(n) = 2^n
\]

| Số cờ n | Số tổ hợp lý thuyết |
| ---: | ---: |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |

**Số tổ hợp lý thuyết không đồng nghĩa số trường hợp test luôn phải bằng 2^n.** Có thể tồn tại điều kiện phụ thuộc làm nhiều tổ hợp không hợp lệ, hoặc các trục thật sự độc lập và có quy tắc riêng. Bước đầu tiên là xác định **không gian trạng thái hợp lệ**, không phải sinh test ngẫu nhiên cho tất cả chuỗi true/false.

### 3.2. Cờ loại trừ nhau và cờ trực giao cần được đối xử khác nhau

Một lỗi thiết kế phổ biến là dùng nhiều boolean để diễn tả **một lựa chọn duy nhất**. Thí dụ **isPickup/isExpress** không phải hai thuộc tính độc lập: express chỉ có nghĩa khi giao tận nhà.

Ngược lại, **notifyBySms** là một tùy chọn riêng. Gộp nó vào **DeliveryMode** thành **HOME_EXPRESS_WITH_SMS**, **HOME_EXPRESS_NO_SMS** và bốn loại khác dễ tạo “type explosion” khi thêm các tùy chọn độc lập.

**Quy tắc gợi ý:** đặt các lựa chọn **loại trừ nhau** trong một kiểu phân biệt có tên; giữ các **trục độc lập** ở đúng thành phần sở hữu, với điều kiện ràng buộc cần thiết.

## 4. Ví dụ trước refactoring: ba nơi tự giải thích cùng hai cờ

Giả sử hệ thống lưu các dữ liệu sau:

~~~typescript
type LegacyFulfillmentOptions = Readonly<{
  isPickup: boolean;
  isExpress: boolean;
  address?: string;
  storeId?: string;
}>;

type DispatchKind =
  | "STORE_PICKUP"
  | "STANDARD_COURIER"
  | "EXPRESS_COURIER";
~~~

Ở giai đoạn đầu, các hàm dưới đây được xây riêng tại ba phần của ứng dụng:

~~~typescript
function feeBefore(options: LegacyFulfillmentOptions): number {
  if (options.isPickup) return 0;
  if (options.isExpress) return 30_000;
  return 12_000;
}

function dispatchBefore(
  options: LegacyFulfillmentOptions
): DispatchKind {
  if (options.isPickup) return "STORE_PICKUP";
  if (options.isExpress) return "EXPRESS_COURIER";
  return "STANDARD_COURIER";
}

function destinationBefore(
  options: LegacyFulfillmentOptions
): string {
  if (options.isPickup) {
    return "STORE:" + String(options.storeId);
  }

  return "ADDRESS:" + String(options.address);
}
~~~

Các mức phí là **giả định minh họa**: nhận tại cửa hàng 0 VND, giao tiêu chuẩn 12.000 VND và giao nhanh 30.000 VND. Các mã điều phối là định danh kỹ thuật trong bài, không phải tiêu chuẩn vận hành ngoài đời.

### 4.1. Ba vấn đề tách biệt

**Vấn đề A — Cùng phân loại bị lặp lại.** Bộ phận tính phí và điều phối cùng kiểm tra **isPickup/isExpress**. Nếu thay ý nghĩa mode, phải kiểm tra mọi nơi.

**Vấn đề B — Tổ hợp sai không bị chặn.** **isPickup = true, isExpress = true** sẽ bị hiểu như PICKUP vì điều kiện đầu tiên thắng. Nhưng điều đó là một quy ước tình cờ của code, không phải hợp đồng được diễn đạt tường minh.

**Vấn đề C — Dữ liệu bắt buộc phụ thuộc mode.** Một yêu cầu giao tận nhà có thể thiếu **address**, tạo chuỗi **ADDRESS:undefined**; yêu cầu pickup có thể thiếu **storeId**. TypeScript thấy các trường tùy chọn nên không thể ngăn lỗi nghiệp vụ ấy.

Ba vấn đề có thể có giải pháp liên quan nhưng không giống hệt. Chỉ gộp ba hàm thành một **CommonHelper** không tự tạo ra ranh giới hợp lệ.

### 4.2. Câu hỏi cần hỏi người sở hữu nghiệp vụ

- **Pickup + express** có thật sự bị cấm, hay express với pickup mang một ý nghĩa được tài liệu hóa?
- Địa chỉ giao hàng có bắt buộc ở cả STANDARD và EXPRESS không?
- Mã cửa hàng có phải dữ liệu bắt buộc khi pickup không?
- Phí 0/12.000/30.000 có do cùng một chính sách báo giá sở hữu không?
- Dispatch kind có thay đổi cùng với mức phí, hay do nhóm vận hành giao hàng quản lý độc lập?
- Các caller có dựa vào hành vi fallback của tổ hợp sai hoặc trường thiếu không?

Không nên suy từ tên cờ để trả lời thay cho yêu cầu. Trong phần còn lại của ví dụ, ta giả định đã xác nhận **chỉ có ba mode nêu trong bảng** và các trường phụ thuộc mode là bắt buộc.

## 5. Bước đầu: đặt tên cho những trạng thái thực sự hợp lệ

Trong TypeScript, **discriminated union** cho phép diễn đạt các loại nhận hàng mà không cần hai cờ luôn được đọc cùng nhau.

~~~typescript
type DeliverySpeed = "STANDARD" | "EXPRESS";

type PickupFulfillment = Readonly<{
  kind: "PICKUP";
  storeId: string;
}>;

type HomeFulfillment = Readonly<{
  kind: "HOME";
  speed: DeliverySpeed;
  address: string;
}>;

type Fulfillment =
  | PickupFulfillment
  | HomeFulfillment;
~~~

Giờ mỗi kiểu có **bộ trường bắt buộc riêng**:

- **PICKUP** luôn có **storeId**, không cần địa chỉ giao tận nhà hoặc tốc độ giao hàng.
- **HOME** luôn có **address** và **speed** nhận một trong hai giá trị được xác nhận.
- Không thể biểu diễn **pickup + express** như một tổ hợp hai cờ trong API kiểu miền này.

Mô hình mới còn có một lợi ích đọc mã: **mode.kind** cho biết phương thức nhận hàng, còn **mode.speed** chỉ có ý nghĩa trong nhánh HOME.

### 5.1. Factory xác thực dữ liệu và thể hiện ý định

~~~typescript
function requireNonBlank(value: unknown, field: string): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("INVALID_" + field);
  }

  return value;
}

function createPickup(storeId: string): PickupFulfillment {
  return Object.freeze({
    kind: "PICKUP" as const,
    storeId: requireNonBlank(storeId, "STORE_ID")
  });
}

function createHome(
  address: string,
  speed: DeliverySpeed
): HomeFulfillment {
  const verifiedAddress = requireNonBlank(
    address,
    "ADDRESS"
  );

  if (speed !== "STANDARD" && speed !== "EXPRESS") {
    throw new Error("INVALID_DELIVERY_SPEED");
  }

  return Object.freeze({
    kind: "HOME" as const,
    address: verifiedAddress,
    speed
  });
}
~~~

**Readonly** và **as const** giúp TypeScript giữ kiểu tĩnh; **Object.freeze** bảo vệ các object đơn giản này ở runtime vì chúng chỉ chứa giá trị nguyên thủy. Nhưng factory không tự biến dữ liệu JSON chưa kiểm chứng thành hợp lệ. Một parser từ **unknown** vẫn cần ở ranh giới.

### 5.2. Tên gọi của constructor làm ý định rõ hơn hai boolean

~~~typescript
const pickup = createPickup("STORE-1");
const standard = createHome("12 Phố A", "STANDARD");
const express = createHome("12 Phố A", "EXPRESS");
~~~

So với:

~~~typescript
const pickupLegacy = {
  isPickup: true,
  isExpress: false,
  storeId: "STORE-1"
};

const expressLegacy = {
  isPickup: false,
  isExpress: true,
  address: "12 Phố A"
};
~~~

Phiên bản có tên trực tiếp mô tả **loại hợp lệ**, còn phiên bản cũ yêu cầu người đọc hiểu quan hệ của hai cờ và trường tùy chọn.

**Lưu ý:** một union không ngăn mọi lối tạo object sai trong JavaScript, dữ liệu nhập từ API hoặc ép kiểu không an toàn. Nó là công cụ **mô tả và kiểm tra kiểu**, không phải lớp bảo mật ở runtime.

## 6. Gom đúng quyết định chung thành chính sách có tên

Sau khi diễn đạt mode hợp lệ, ta có thể đưa **phí và kiểu điều phối** của ba mode vào một nơi được kiểm soát.

~~~typescript
type FulfillmentPlan = Readonly<{
  feeVnd: number;
  dispatchKind: DispatchKind;
  destination: string;
}>;

type HomePolicy = Readonly<{
  feeVnd: number;
  dispatchKind:
    | "STANDARD_COURIER"
    | "EXPRESS_COURIER";
}>;

const HOME_POLICIES: Readonly<Record<DeliverySpeed, HomePolicy>> =
  Object.freeze({
    STANDARD: Object.freeze({
      feeVnd: 12_000,
      dispatchKind: "STANDARD_COURIER" as const
    }),
    EXPRESS: Object.freeze({
      feeVnd: 30_000,
      dispatchKind: "EXPRESS_COURIER" as const
    })
  });

function planFor(mode: Fulfillment): FulfillmentPlan {
  switch (mode.kind) {
    case "PICKUP":
      return {
        feeVnd: 0,
        dispatchKind: "STORE_PICKUP",
        destination: "STORE:" + mode.storeId
      };

    case "HOME": {
      const policy = HOME_POLICIES[mode.speed];

      return {
        feeVnd: policy.feeVnd,
        dispatchKind: policy.dispatchKind,
        destination: "ADDRESS:" + mode.address
      };
    }
  }
}
~~~

**planFor** trả về một **kế hoạch thuần**, không gọi database hay gửi lệnh giao hàng. Nó thực hiện một lần phân loại **PICKUP/HOME**, rồi tra chính sách HOME theo tốc độ.

### 6.1. Phép kiểm tra lặp lại đã thay đổi thế nào?

Trước đó ba nơi tự suy ra mode từ các cờ. Sau đó, các nơi tiêu thụ có thể đọc kết quả đã được tính:

~~~typescript
const plan = planFor(
  createHome("12 Phố A", "EXPRESS")
);

console.log(plan.feeVnd);       // 30000
console.log(plan.dispatchKind); // EXPRESS_COURIER
console.log(plan.destination);  // ADDRESS:12 Phố A
~~~

Nếu phần báo giá và phần điều phối thật sự thuộc **một hợp đồng lựa chọn gói giao hàng thống nhất**, kế hoạch này giúp chúng không lệch nhau. Nếu về sau **biểu phí** và **quy tắc điều phối** được quản lý độc lập, có thể tách chúng thành hai policy rõ trách nhiệm và cùng nhận **Fulfillment**. Không phải mọi nơi có switch theo **kind** đều bắt buộc hợp nhất vào một hàm.

### 6.2. Dùng switch có phải vẫn là Repeated Conditionals?

Không. Một **switch** tại ranh giới chọn chính sách có thể là cách rõ ràng và hợp lý. Smell không yêu cầu loại bỏ từ khóa **switch**; nó cảnh báo khi **cùng một quyết định** phải được tái hiện độc lập tại nhiều nơi và các bản triển khai dễ lệch.

Trong thiết kế trên, việc chọn ba mode được thể hiện tại **planFor**, còn kiểu dữ liệu chặn các tổ hợp vô nghĩa. Một switch nhỏ có tên rõ, đủ nhánh và dễ test có thể tốt hơn hệ kế thừa nhiều class được tạo sớm.

### 6.3. Đảm bảo bao phủ khi có mode mới

Nếu nhiều nhánh, có thể dùng helper kiểm tra toàn bộ union:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unexpected fulfillment mode: " + String(value));
}

function modeName(mode: Fulfillment): string {
  switch (mode.kind) {
    case "PICKUP":
      return "Nhận tại cửa hàng";

    case "HOME":
      return mode.speed === "EXPRESS"
        ? "Giao nhanh"
        : "Giao tiêu chuẩn";

    default:
      return assertNever(mode);
  }
}
~~~

Khi bổ sung một loại **LOCKER** vào Fulfillment nhưng không xử lý trong switch, trình biên dịch TypeScript có thể báo lỗi ở **assertNever**, với điều kiện kiểu union và typecheck được áp dụng đúng. Không nên đặt **default: return "OTHER"** nếu hợp đồng yêu cầu mọi loại đều được xử lý có chủ đích.

Ở **planFor** cũng có thể thêm **assertNever** để kiểm tra exhaustive tương tự; ví dụ hiện tại dựa vào union của hai loại và đường trả kết quả trong các nhánh đã liệt kê.

## 7. Bảo vệ đầu vào tại ranh giới: không dùng ép kiểu để qua validation

Việc chuyển sang union làm API nội bộ rõ hơn, nhưng request JSON vẫn là dữ liệu không đáng tin. Cần phân biệt **kiểm tra kiểu tĩnh** và **xác thực runtime**.

### 7.1. Parser cho cấu trúc mới

Giả sử API nội bộ mới yêu cầu payload đúng một trong hai dạng:

~~~json
{"kind":"PICKUP","storeId":"STORE-1"}
~~~

hoặc:

~~~json
{"kind":"HOME","speed":"EXPRESS","address":"12 Phố A"}
~~~

Ví dụ parser:

~~~typescript
function parseFulfillment(raw: unknown): Fulfillment {
  if (
    typeof raw !== "object" ||
    raw === null ||
    Array.isArray(raw)
  ) {
    throw new Error("INVALID_FULFILLMENT");
  }

  const value = raw as Record<string, unknown>;

  if (value.kind === "PICKUP") {
    if ("speed" in value || "address" in value) {
      throw new Error("INVALID_PICKUP_FIELDS");
    }

    return createPickup(
      requireNonBlank(value.storeId, "STORE_ID")
    );
  }

  if (value.kind === "HOME") {
    if ("storeId" in value) {
      throw new Error("INVALID_HOME_FIELDS");
    }

    const speed = value.speed;
    if (speed !== "STANDARD" && speed !== "EXPRESS") {
      throw new Error("INVALID_DELIVERY_SPEED");
    }

    return createHome(
      requireNonBlank(value.address, "ADDRESS"),
      speed
    );
  }

  throw new Error("UNKNOWN_FULFILLMENT_KIND");
}
~~~

Trong hợp đồng **minh họa**, các trường thuộc loại còn lại bị từ chối để tránh tổ hợp mâu thuẫn. Một API công khai có thể có chính sách chấp nhận trường mở rộng hoặc phiên bản cũ; nếu vậy, parser phải theo đúng **hợp đồng tương thích** đó, không tự biến một refactoring thành breaking change.

Parser trên cũng chưa tự chứng minh **storeId là cửa hàng tồn tại** hoặc **address là địa chỉ giao được**; đó là các ràng buộc theo nghiệp vụ cần dịch vụ có thẩm quyền hoặc policy riêng xác nhận.

### 7.2. Dữ liệu từ API cũ và lộ trình tương thích

Nhiều caller có thể vẫn gửi cặp cờ. Một adapter chỉ xử lý **ba tổ hợp đã xác nhận hợp lệ**:

~~~typescript
function fromLegacy(
  input: LegacyFulfillmentOptions
): Fulfillment {
  if (
    typeof input.isPickup !== "boolean" ||
    typeof input.isExpress !== "boolean"
  ) {
    throw new Error("INVALID_LEGACY_FLAGS");
  }

  if (input.isPickup && input.isExpress) {
    throw new Error("CONFLICTING_FULFILLMENT_FLAGS");
  }

  if (input.isPickup) {
    return createPickup(input.storeId ?? "");
  }

  return createHome(
    input.address ?? "",
    input.isExpress ? "EXPRESS" : "STANDARD"
  );
}
~~~

**Điểm quan trọng về tương thích:** mã cũ **đã ngầm cho phép** tổ hợp true/true và có thể trả **STORE:undefined** nếu thiếu trường. Adapter mới **từ chối** các tổ hợp ấy. Đó là **thay đổi hành vi ở đầu vào sai**, không được gọi là refactoring thuần túy nếu hợp đồng trước đó cho phép chúng.

Khi chỉ được yêu cầu **refactoring giữ nguyên hành vi**, có thể tạm giữ một **compatibility adapter** diễn giải true/true theo thứ tự ưu tiên cũ, ghi telemetry để xác minh mức sử dụng, rồi xử lý việc từ chối tổ hợp sai trong thay đổi nghiệp vụ riêng đã được chấp thuận. Cần kiểm tra cả các client ngoài repository trước khi đổi validation.

### 7.3. Dữ liệu hợp lệ không thể được chứng minh chỉ nhờ type assertion

~~~typescript
// Cách này không xác thực runtime:
const unsafe = JSON.parse('{"kind":"HOME","speed":"EXPRESS"}')
  as Fulfillment;

// Thiếu address, nhưng câu ép kiểu không tự phát hiện.
~~~

Dùng **parseFulfillment** hoặc cơ chế schema validation được kiểm thử để bảo vệ đường vào. Nếu người dùng có thể tạo trạng thái tùy ý, một union đẹp không đủ ngăn lỗi.

## 8. Đưa lựa chọn SMS về đúng trục độc lập

Giả sử yêu cầu còn có **notifyBySms**. Cờ này không mô tả loại giao hàng; nó là lựa chọn liên lạc của khách.

~~~typescript
type FulfillmentRequest = Readonly<{
  fulfillment: Fulfillment;
  notifyBySms: boolean;
  phone?: string;
}>;
~~~

Giả định của ví dụ:

- Cả ba mode đều có thể chọn nhận hoặc không nhận SMS.
- Nếu **notifyBySms = true**, **phone** phải là chuỗi không trắng.
- Nếu **notifyBySms = false**, không gửi SMS; ví dụ không yêu cầu xóa phone nếu có.
- SMS được gửi **sau khi** việc xếp lịch hoàn tất.
- Lỗi gửi SMS **không mặc nhiên hủy** lịch đã xếp; chính sách retry hoặc thông báo thất bại phải được xác định ở use case.

### 8.1. Xác thực phụ thuộc của tùy chọn SMS

~~~typescript
function phoneForNotification(
  notifyBySms: boolean,
  phone: unknown
): string | null {
  if (!notifyBySms) return null;

  return requireNonBlank(phone, "PHONE");
}
~~~

Boolean vẫn phù hợp vì chỉ có một lựa chọn độc lập và quy tắc đi kèm được bảo vệ. Nếu thông báo về sau có nhiều kênh, mẫu **{kind:"NONE"} | {kind:"SMS";phone:string} | {kind:"EMAIL";email:string}** có thể hợp lý hơn.

Không nên gộp SMS thành **PICKUP_SMS**, **PICKUP_NO_SMS**, **HOME_STANDARD_SMS**… vì làm trộn hai lý do thay đổi khác nhau: logistics và liên lạc.

### 8.2. Phần điều phối I/O tách khỏi kế hoạch thuần

~~~typescript
type Dispatcher = {
  schedule: (
    kind: DispatchKind,
    destination: string
  ) => Promise<string>;
};

type Notifier = {
  sendSms: (phone: string, message: string) => Promise<void>;
};

async function submitFulfillment(
  request: FulfillmentRequest,
  dispatcher: Dispatcher,
  notifier: Notifier
): Promise<string> {
  // Xác thực trước tác dụng phụ đầu tiên.
  const phone = phoneForNotification(
    request.notifyBySms,
    request.phone
  );

  const plan = planFor(request.fulfillment);

  const scheduleId = await dispatcher.schedule(
    plan.dispatchKind,
    plan.destination
  );

  if (phone !== null) {
    await notifier.sendSms(
      phone,
      "Lịch nhận hàng: " + scheduleId
    );
  }

  return scheduleId;
}
~~~

Hàm **submitFulfillment** có I/O và thuộc tầng điều phối, còn **planFor** chỉ tính quyết định. Nếu **sendSms** thất bại sau khi **schedule** đã thành công, hàm có thể reject dù lịch đã được tạo. Đây không phải lỗi do boolean; nó là bài toán **side effect và idempotency**. Ứng dụng thật cần định nghĩa xử lý trường hợp ấy bằng retry có kiểm soát, outbox hoặc chính sách trạng thái phù hợp.

**Điều kiện độc lập vẫn được dùng ở điểm đúng trách nhiệm.** Không cần cố xóa **if (phone !== null)**; đây là quyết định có một nơi sở hữu và đã được xác thực.

## 9. Ma trận test: kiểm thử theo các trạng thái có nghĩa

Muốn chứng minh refactoring an toàn, trước tiên phải liệt kê **hành vi đúng của từng mode**, thay vì chỉ kiểm tra “các hàm mới chạy được”.

### 9.1. Bảng expected độc lập theo đặc tả

| ID | Mode hợp lệ | Phí VND | Dispatch kind | Destination | Ý nghĩa |
| --- | --- | ---: | --- | --- | --- |
| P | PICKUP, storeId=STORE-1 | 0 | STORE_PICKUP | STORE:STORE-1 | Nhận tại cửa hàng |
| S | HOME, STANDARD, address=12 Phố A | 12.000 | STANDARD_COURIER | ADDRESS:12 Phố A | Giao tiêu chuẩn |
| E | HOME, EXPRESS, address=12 Phố A | 30.000 | EXPRESS_COURIER | ADDRESS:12 Phố A | Giao nhanh |

Các expected trong bảng được tính theo **đặc tả minh họa**, không phải gọi lại **planFor** để tự sinh kết quả mong đợi. Nhờ vậy, test có thể phát hiện nếu người sửa vô tình đổi mức phí hoặc nhầm loại điều phối.

### 9.2. Test cả phiên bản cũ và mới trên input hợp lệ

~~~typescript
type Fixture = Readonly<{
  name: string;
  old: LegacyFulfillmentOptions;
  expected: FulfillmentPlan;
}>;

const fixtures: ReadonlyArray<Fixture> = [
  {
    name: "pickup",
    old: {
      isPickup: true,
      isExpress: false,
      storeId: "STORE-1"
    },
    expected: {
      feeVnd: 0,
      dispatchKind: "STORE_PICKUP",
      destination: "STORE:STORE-1"
    }
  },
  {
    name: "standard home delivery",
    old: {
      isPickup: false,
      isExpress: false,
      address: "12 Phố A"
    },
    expected: {
      feeVnd: 12_000,
      dispatchKind: "STANDARD_COURIER",
      destination: "ADDRESS:12 Phố A"
    }
  },
  {
    name: "express home delivery",
    old: {
      isPickup: false,
      isExpress: true,
      address: "12 Phố A"
    },
    expected: {
      feeVnd: 30_000,
      dispatchKind: "EXPRESS_COURIER",
      destination: "ADDRESS:12 Phố A"
    }
  }
];

for (const fixture of fixtures) {
  it("keeps behavior for " + fixture.name, () => {
    const next = planFor(fromLegacy(fixture.old));

    // Test theo bảng đặc tả độc lập.
    expect(next).toEqual(fixture.expected);

    // Differential test chỉ so các tổ hợp hợp lệ.
    expect(next.feeVnd).toBe(feeBefore(fixture.old));
    expect(next.dispatchKind).toBe(
      dispatchBefore(fixture.old)
    );
    expect(next.destination).toBe(
      destinationBefore(fixture.old)
    );
  });
}
~~~

Đây là test theo phong cách Jest/Vitest. Tập fixtures bảo vệ **ba loại nhận hàng**, bao gồm cả những giá trị đầu ra được phép khác nhau.

**Không yêu cầu ba mode có cùng mức phí.** Mục tiêu là mỗi biến thể giữ đúng hợp đồng riêng và phần phân loại chung không bị diễn giải khác nhau.

### 9.3. Test các tổ hợp không hợp lệ riêng biệt

~~~typescript
describe("fulfillment validation", () => {
  it("rejects contradictory legacy flags", () => {
    expect(() => fromLegacy({
      isPickup: true,
      isExpress: true,
      storeId: "STORE-1"
    })).toThrow("CONFLICTING_FULFILLMENT_FLAGS");
  });

  it("requires a store for pickup", () => {
    expect(() => createPickup(" "))
      .toThrow("INVALID_STORE_ID");
  });

  it("requires an address for home delivery", () => {
    expect(() => createHome("", "STANDARD"))
      .toThrow("INVALID_ADDRESS");
  });

  it("rejects invalid runtime delivery speed", () => {
    expect(() => parseFulfillment({
      kind: "HOME",
      speed: "SAME_DAY",
      address: "12 Phố A"
    })).toThrow("INVALID_DELIVERY_SPEED");
  });

  it("rejects mixed fields for pickup", () => {
    expect(() => parseFulfillment({
      kind: "PICKUP",
      storeId: "STORE-1",
      speed: "EXPRESS"
    })).toThrow("INVALID_PICKUP_FIELDS");
  });
});
~~~

Các test này giả định **đã có quyết định nghiệp vụ** từ chối những input nói trên. Nếu hợp đồng cũ đang hỗ trợ fallback, cần kế hoạch tương thích thay vì đưa những test thay đổi hành vi vào cùng PR refactoring thuần.

### 9.4. Kiểm thử trục thông báo mà không nhân đôi toàn bộ mã

Với ba mode và hai lựa chọn SMS, có **6 trường hợp nghiệp vụ hợp lệ**. Nhưng không nhất thiết viết sáu test dài sao chép. Có thể:

- Test **planFor** một lần cho mỗi mode.
- Test **phoneForNotification** với bật/tắt và số điện thoại thiếu.
- Test **submitFulfillment** cho trình tự schedule → SMS và trường hợp không gửi.
- Có thêm một số test tích hợp đại diện ở cả pickup và home nếu hệ thống thực sự có phụ thuộc giữa các trục.

Với những quyết định **thật sự độc lập**, chia test theo quyền sở hữu giúp giảm tổ hợp trùng lặp. Nếu có tương tác giữa hai trục, phải bổ sung test cho tương tác ấy.

## 10. Kiểm thử side effect và thứ tự điều phối

Repeated Conditionals không chỉ làm sai giá trị trả về. Nếu từng nhánh thực hiện tác dụng phụ khác nhau, refactor có thể đổi **thứ tự, số lần gọi hoặc đối tượng được gửi lệnh**.

Một test có thể dùng fake đơn giản:

~~~typescript
it("schedules before sending a requested SMS", async () => {
  const events: string[] = [];

  const dispatcher: Dispatcher = {
    schedule: async (kind, destination) => {
      events.push("schedule:" + kind + ":" + destination);
      return "SCHEDULE-1";
    }
  };

  const notifier: Notifier = {
    sendSms: async (phone, message) => {
      events.push("sms:" + phone + ":" + message);
    }
  };

  const result = await submitFulfillment({
    fulfillment: createPickup("STORE-1"),
    notifyBySms: true,
    phone: "0900000000"
  }, dispatcher, notifier);

  expect(result).toBe("SCHEDULE-1");
  expect(events).toEqual([
    "schedule:STORE_PICKUP:STORE:STORE-1",
    "sms:0900000000:Lịch nhận hàng: SCHEDULE-1"
  ]);
});
~~~

Trong ví dụ, chuỗi số điện thoại là dữ liệu giả lập, không phải ví dụ về chuẩn kiểm tra số điện thoại đầy đủ. Ở hệ thống thật, cần xác thực định dạng theo hợp đồng và bảo vệ dữ liệu cá nhân trong log/test.

### 10.1. Trường hợp không bật SMS

~~~typescript
it("does not notify when SMS is not requested", async () => {
  const calls: string[] = [];

  const dispatcher: Dispatcher = {
    schedule: async () => {
      calls.push("schedule");
      return "SCHEDULE-2";
    }
  };

  const notifier: Notifier = {
    sendSms: async () => {
      calls.push("sms");
    }
  };

  await submitFulfillment({
    fulfillment: createHome("12 Phố A", "STANDARD"),
    notifyBySms: false
  }, dispatcher, notifier);

  expect(calls).toEqual(["schedule"]);
});
~~~

Test này kiểm tra **một tác dụng phụ có ý nghĩa**: nếu khách không yêu cầu SMS, không gọi notifier. Không cần mock mọi helper nội bộ hay cố khóa số lần gọi từng hàm thuần nếu đó không phải hợp đồng.

### 10.2. Validation phải chạy trước side effect

~~~typescript
it("rejects an invalid SMS request before scheduling", async () => {
  const calls: string[] = [];

  const dispatcher: Dispatcher = {
    schedule: async () => {
      calls.push("schedule");
      return "SCHEDULE-3";
    }
  };

  const notifier: Notifier = {
    sendSms: async () => {
      calls.push("sms");
    }
  };

  await expect(submitFulfillment({
    fulfillment: createPickup("STORE-1"),
    notifyBySms: true
  }, dispatcher, notifier)).rejects.toThrow("INVALID_PHONE");

  expect(calls).toEqual([]);
});
~~~

Nếu refactor khiến **schedule** được gọi rồi mới kiểm tra phone, test sẽ phát hiện thay đổi thứ tự. Khi ứng dụng có thanh toán, trừ tồn kho hoặc phát sự kiện, kiểm thử bên ngoài cần sâu hơn: **transaction, idempotency, retry và lỗi từng phần** không được bảo vệ chỉ bằng unit test một function.

## 11. Các kỹ thuật refactoring nên chọn theo nguyên nhân

### 11.1. Replace Parameter with Explicit Methods

Một boolean chọn hai hành vi khác trách nhiệm có thể khiến lời gọi mơ hồ:

~~~typescript
function sendDocument(
  documentId: string,
  printHardCopy: boolean
): void {
  if (printHardCopy) {
    // In bản giấy.
  } else {
    // Gửi bản điện tử.
  }
}

sendDocument("DOC-1", true);
~~~

Lời gọi **true** không bộc lộ ý định. Nếu hai use case có chủ sở hữu rõ và không cần chọn động từ caller, có thể đặt hai phương thức:

~~~typescript
function printDocument(documentId: string): void {
  // In bản giấy.
}

function sendDigitalDocument(documentId: string): void {
  // Gửi bản điện tử.
}
~~~

Khi cần chọn động dựa vào một giá trị người dùng cung cấp, vẫn có thể có hàm điều phối nhận **deliveryKind** có tên hoặc một strategy. Không nên loại bỏ lựa chọn động chỉ để không truyền boolean.

### 11.2. Discriminated Union và Replace Type Code with State/Strategy

Khi một nhóm cờ mô tả những **trạng thái loại trừ nhau**, union giúp compiler biết trường nào tồn tại ở từng loại. Với hành vi theo từng loại, một **switch tập trung** có thể đủ.

Khi số loại lớn, mỗi loại có nhiều thuật toán riêng và thường được mở rộng bởi các nhóm khác nhau, **Strategy** hoặc polymorphism có thể phù hợp hơn. Nhưng với ba mode cố định, việc dựng hệ plugin động chỉ để loại vài if có thể là **Premature Generalization**.

### 11.3. Extract Function / Consolidate Conditional Expression

Nếu nhiều nơi lặp đúng một **predicate nghiệp vụ**:

~~~typescript
function requiresManualReview(
  totalVnd: number,
  isNewCustomer: boolean
): boolean {
  return totalVnd >= 5_000_000 && isNewCustomer;
}
~~~

Việc đặt tên giúp caller không nhân bản biểu thức. Nhưng chỉ trích xuất nếu các nơi thực sự cùng chính sách. Một quy tắc review rủi ro và một quy tắc ưu đãi marketing có thể tình cờ cùng ngưỡng 5 triệu nhưng thay đổi độc lập; gộp nhầm tạo coupling.

### 11.4. Policy table hoặc lookup có tên

Khi hành vi chủ yếu là **ánh xạ từ loại sang dữ liệu cấu hình**, bảng **HOME_POLICIES** ở phần trước thường dễ đọc hơn nhiều nhánh if. Test cần bảo vệ từng giá trị trong bảng và việc thiếu khóa.

Không nên tự biến bảng cấu hình thành **nguồn luật duy nhất** nếu những loại khác nhau cần quy trình I/O, điều kiện bảo mật hoặc trạng thái phức tạp; ở đó một policy object/strategy có thể diễn đạt tốt hơn.

### 11.5. Guard Clause cho điều kiện không hợp lệ

Những điều kiện **từ chối đầu vào** nên được thực thi trước khi vào luồng chính:

~~~typescript
function requirePositiveQuantity(quantity: number): void {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new RangeError("INVALID_QUANTITY");
  }
}
~~~

Guard clause giúp giảm độ lồng và làm rõ tiền điều kiện, nhưng không tự chữa **cùng một quyết định phân loại được copy ở nhiều nơi**. Hãy phân biệt guard kiểm tra dữ liệu với những nhánh chọn hành vi.

## 12. Khi những điều kiện giống nhau vẫn cần nằm ở các nơi khác nhau

Không phải mọi câu **switch(mode.kind)** cần được đưa vào một function duy nhất. Ví dụ:

- Presenter có trách nhiệm **định dạng nhãn** theo ngôn ngữ.
- Policy báo giá có trách nhiệm **định giá**.
- Dispatcher có trách nhiệm **gọi đơn vị vận chuyển**.
- API mapper có trách nhiệm **chuyển đổi JSON**.
- Authorization policy quyết định **quyền** của người dùng.

Các thành phần này có **lý do thay đổi khác nhau**. Nếu một switch dùng để chọn câu tiếng Việt và switch khác để tính phí, việc chúng cùng nhìn một mode không đủ để kết luận cần gộp.

### 12.1. Dấu hiệu “cùng quyết định” đáng tập trung

Nếu mỗi nơi tự định nghĩa **isExpress = !isPickup && expressFlag**, đó là phân loại có chung chủ sở hữu. Chuyển sang kiểu mode có tên giúp mỗi nơi không tự suy ra từ hai cờ.

Sau khi có **Fulfillment**, những policy riêng có thể tự xử lý mode theo trách nhiệm. Như vậy một mức độ lặp về cú pháp switch có thể vẫn tồn tại, nhưng **tri thức về tổ hợp hợp lệ và nghĩa của các cờ không còn rải rác**.

### 12.2. Tránh một lớp CommonDecisionEngine khổng lồ

Nếu để một lớp duy nhất quyết định giá, phân quyền, SMS, hiển thị UI, tạo vận đơn và quản lý DB, ta có thể đổi **Repeated Conditionals** thành **Large Class** và vi phạm hướng phụ thuộc. Refactoring tốt làm rõ ranh giới, không chỉ chuyển tất cả if vào một chỗ.

### 12.3. Một boolean đơn lẻ vẫn có thể dễ hiểu

~~~typescript
type ExportOptions = Readonly<{
  includeHeaders: boolean;
}>;
~~~

Trong một API xuất CSV, **includeHeaders** có thể là cờ trực giao có ý nghĩa rõ. Không bắt buộc tạo hai class **ExportWithHeaders/ExportWithoutHeaders** nếu không có thêm bất biến, quy tắc hoặc biến thể phức tạp.

## 13. Test nhiều tổ hợp: chọn ca kiểm thử thế nào?

Không có một chiến thuật phù hợp cho mọi chương trình. Cần biết mục tiêu là **độ đúng của một predicate**, **tương tác giữa các trục**, **đường lỗi** hay **tác dụng phụ**.

### 13.1. Bảng quyết định trước, test sau

Với ví dụ giao hàng, ma trận gồm ba mode:

- PICKUP.
- HOME/STANDARD.
- HOME/EXPRESS.

Với SMS độc lập:

- Không nhận SMS.
- Nhận SMS với số điện thoại hợp lệ.

Tập tổ hợp hợp lệ là **3 × 2 = 6**. Nhưng không phải mọi test đều cần dựng lại toàn bộ checkout. Có thể chạy **unit test policy** cho ba mode, **unit test notification** cho hai trạng thái, rồi **test tích hợp** ở một số kết hợp quan trọng nhằm phát hiện lỗi liên kết.

Nếu sản phẩm thật có quy tắc **không được gửi SMS cho pickup**, hai trục không còn hoàn toàn độc lập. Khi đó phải bổ sung ràng buộc và test đúng tổ hợp bị cấm, thay vì giả định chúng luôn trực giao.

### 13.2. Kiểm thử biên của điều kiện

Đối với các điều kiện như **totalVnd >= threshold**, cần kiểm tra ngay dưới ngưỡng, đúng ngưỡng và ngay trên ngưỡng. Với thời điểm **nowMs < expiresAtMs**, cần thử trước hạn, đúng hạn và sau hạn.

Đổi điều kiện từ **<** sang **<=** có thể là thay đổi nghiệp vụ. Khi refactor các predicate trùng lặp, **test biên** thường phát hiện lỗi mà test dữ liệu thông thường bỏ sót.

### 13.3. Kiểm thử theo điều kiện/quyết định

Một hàm có điều kiện:

~~~typescript
function shouldReview(
  amountVnd: number,
  isNewCustomer: boolean,
  isRiskCountry: boolean
): boolean {
  return (
    amountVnd >= 5_000_000 && isNewCustomer
  ) || isRiskCountry;
}
~~~

Muốn test tốt, không chỉ chạy đủ các dòng của hàm. Cần những trường hợp chứng minh mỗi thành phần điều kiện có thể ảnh hưởng quyết định khi những yếu tố khác được giữ thích hợp.

Ví dụ:

| amountVnd >= 5 triệu | isNewCustomer | isRiskCountry | shouldReview |
| --- | --- | --- | --- |
| false | true | false | false |
| true | true | false | true |
| true | false | false | false |
| false | false | true | true |

Bảng này là **một tập ví dụ phân biệt**: ngưỡng, khách mới và quốc gia rủi ro đều có trường hợp làm thay đổi quyết định. Với hệ thống có yêu cầu tuân thủ cao, có thể áp dụng tiêu chí như **MC/DC** và công cụ kiểm thử tương ứng; không nên tự tuyên bố đã đạt MC/DC chỉ vì có bốn test trong bảng minh họa.

### 13.4. Pairwise testing không thay thế test nghiệp vụ trọng yếu

Khi có nhiều trục cấu hình thật sự độc lập, **pairwise testing** cố gắng đảm bảo mỗi cặp giá trị xuất hiện trong ít nhất một ca test. Nó có thể giảm số test so với toàn bộ tích Descartes.

Nhưng pairwise **không đảm bảo** phát hiện lỗi chỉ xảy ra khi **ba hoặc nhiều điều kiện tương tác**. Nếu nghiệp vụ có quy tắc ba chiều như **VIP + EXPRESS + quốc gia bị hạn chế**, phải có test trực tiếp cho trường hợp ấy. Pairwise cũng không thay thế test đầu vào không hợp lệ hoặc test biên.

### 13.5. Property-based và mutation testing

Với predicate thuần, có thể sinh nhiều input hợp lệ để kiểm tra bất biến, chẳng hạn:

- Phí cho PICKUP theo ví dụ luôn bằng 0.
- HOME/EXPRESS luôn dùng **EXPRESS_COURIER**.
- Không có kết quả plan thiếu **destination**.
- Mọi Fulfillment tạo qua factory đều có loại và dữ liệu bắt buộc hợp lệ.

Nhưng phải bảo đảm các **thuộc tính test** đã được xác nhận theo đặc tả. Mutation testing có thể giúp phát hiện bộ test không bắt được đổi **==** thành **!=** hoặc **<** thành **<=**, song chỉ số mutation không tự chứng minh kiến trúc đúng.

## 14. Refactoring giữ hành vi và sửa bug phải được tách rõ

Giả sử mã cũ xử lý **isPickup=true, isExpress=true** như pickup. Có hai mục tiêu khác nhau:

**Mục tiêu A — Đổi cấu trúc, không đổi hành vi.** Mọi input đã được hỗ trợ phải tạo cùng kết quả, cùng lỗi và tác dụng phụ. Khi input sai trước đây vẫn được chấp nhận, không thể âm thầm đổi sang ném lỗi và gọi đó là refactoring thuần.

**Mục tiêu B — Thực thi yêu cầu nghiệp vụ mới hoặc sửa bug.** Nếu product owner xác nhận cặp true/true phải bị từ chối, hãy bổ sung test theo đặc tả và ghi rõ hành vi thay đổi. Có thể triển khai sau bước refactor hoặc trong một thay đổi riêng có kế hoạch tương thích.

### 14.1. Characterization test cho mã cũ

Nếu không có đặc tả rõ, ghi lại những hành vi hiện hữu, bao gồm **thứ tự ưu tiên điều kiện**, message lỗi và các side effect. Nhưng không tự mặc định chúng đều là đúng nghiệp vụ. Một bug cũ được mô tả bằng characterization test vẫn có thể cần sửa.

### 14.2. Differential test chỉ so trong cùng biến thể

So **feeBefore(legacy)** với **planFor(fromLegacy(legacy)).feeVnd** trên ba input hợp lệ. Đừng yêu cầu **PICKUP** bằng **EXPRESS**, hoặc dùng một mode mới làm expected cho mode khác.

### 14.3. Nếu có public API, cần kế hoạch migration

Một payload JSON cũ có **isPickup/isExpress** có thể vẫn được nhiều client gửi. Việc đổi chữ ký API là thay đổi hợp đồng, dù code nội bộ đã dùng union.

Có thể giữ adapter ở biên, công bố định dạng mới, đo mức sử dụng cũ, thông báo deprecation, rồi loại bỏ khi an toàn. Không nên truyền các cờ legacy sâu vào domain sau khi đã chuyển mô hình nội bộ.

## 15. Khi nào nên dùng Strategy hoặc Polymorphism?

Với nhiều loại công việc độc lập, polymorphism có thể giảm chuỗi switch trải rộng.

Ví dụ, một interface **FulfillmentHandler** với các implementation **PickupHandler** và **HomeDeliveryHandler** có thể hữu ích nếu mỗi loại có quy trình phức tạp, I/O riêng và được quản lý bởi thành phần có vòng đời độc lập.

Tuy nhiên, không nên tạo Strategy chỉ vì có hai phép tính số đơn giản:

~~~typescript
type QuotePolicy = (
  fulfillment: Fulfillment
) => number;
~~~

Một hàm thuần như **planFor** đã giải quyết được yêu cầu minh họa, và việc thêm hàng loạt class có thể làm code khó tìm hơn.

### 15.1. Dấu hiệu polymorphism có khả năng đem lại giá trị

- Nhiều biến thể **đã có** và mỗi biến thể chứa thuật toán đáng kể.
- Các thay đổi của biến thể diễn ra độc lập, các nơi khác chỉ cần hợp đồng chung.
- Có nhu cầu chọn implementation tại runtime qua một ranh giới thực.
- Việc thêm biến thể đang gây thay đổi lan rộng trong cùng một nhóm switch.
- Có test hợp đồng chung và test riêng cho từng implementation.

### 15.2. Dấu hiệu chưa cần polymorphism

- Chỉ vài mode cố định, mỗi mode là một giá trị cấu hình.
- Một switch rõ tên và một policy table là đủ.
- Chưa có consumer cho cơ chế plugin động.
- Các implementation chủ yếu chỉ chuyển tiếp một dòng.
- Tạo thêm nhiều lớp khiến reviewer phải đi qua nhiều file mà không bảo vệ ranh giới nào.

**Kỹ thuật refactoring được chọn theo nguyên nhân và quy mô biến thiên**, không theo số lần xuất hiện của từ khóa if.

## 16. Điều kiện lặp lại trong bảo mật và validation cần thận trọng

Nếu một service kiểm tra **quyền truy cập** và tầng API cũng kiểm tra **định dạng đầu vào**, hai điều kiện có thể cùng đọc **userRole** nhưng phục vụ mục đích khác nhau.

- **Validation:** đầu vào có đúng cấu trúc và trong miền hợp lệ không?
- **Authorization:** caller có quyền thực hiện hành động ở trạng thái này không?
- **Business eligibility:** hành động có được phép theo quy tắc nghiệp vụ không?
- **Presentation:** giao diện nên hiển thị thông điệp nào?

Không nên hợp nhất bốn trách nhiệm vào một helper tên **canProceed** trả boolean không rõ ngữ nghĩa. Một thay đổi giao diện không được vô tình thay đổi authorization, và validation ở client không được thay thế kiểm tra quyền ở server.

Các predicate có thể được đặt tên cụ thể:

~~~typescript
function canCustomerRequestExpress(
  hasExpressSubscription: boolean,
  destinationSupported: boolean
): boolean {
  return hasExpressSubscription && destinationSupported;
}
~~~

Nhưng nếu việc quyết định quyền dựa vào dữ liệu bảo mật bên ngoài, API vẫn phải xác thực ở hệ thống có thẩm quyền. Không nên coi boolean từ client là bằng chứng quyền truy cập.

## 17. Các sai lầm thường gặp khi xử lý tổ hợp cờ

### 17.1. Chỉ đổi hai boolean thành một object chứa hai boolean

~~~typescript
type Options = {
  isPickup: boolean;
  isExpress: boolean;
};
~~~

Đây có thể cải thiện tên tham số, nhưng vẫn cho phép **true/true**. Nếu hai cờ đang mã hóa một lựa chọn loại trừ nhau, một union hoặc enum hợp lệ sẽ thể hiện ràng buộc tốt hơn.

### 17.2. Thêm một cờ nữa để xử lý ngoại lệ

~~~typescript
function planDelivery(
  isPickup: boolean,
  isExpress: boolean,
  forceStandard: boolean
): void {
  // Nhiều tổ hợp mâu thuẫn và thứ tự ưu tiên khó hiểu.
}
~~~

Cờ thứ ba có thể làm số tổ hợp từ bốn lên tám, trong khi nghiệp vụ vẫn chỉ có vài mode có tên. Hãy hỏi liệu **forceStandard** là một loại hợp lệ, một override tạm thời hay một chính sách thuộc nơi khác.

### 17.3. Dùng nhánh mặc định che mã chưa biết

~~~typescript
function feeForKind(kind: string): number {
  if (kind === "PICKUP") return 0;
  if (kind === "EXPRESS") return 30_000;
  return 12_000;
}
~~~

Giá trị **"SAME_DAY"** hoặc lỗi chính tả có thể âm thầm nhận phí STANDARD. Nếu hợp đồng không cho phép fallback, cần parser/từ chối rõ. Nếu fallback là yêu cầu thật, hãy ghi tên và test nó như chính sách, không để nó là tác dụng phụ của nhánh else.

### 17.4. Xóa hết switch bằng một class khổng lồ

Một **FulfillmentEverythingService** vừa định giá, phân quyền, gửi SMS, truy vấn kho và render UI có thể biến Repeated Conditionals thành Large Class. Tách theo **lý do thay đổi**, không chỉ theo loại cờ.

### 17.5. Chuyển cờ độc lập thành mọi tổ hợp tên lớp

Nếu mode, SMS, hóa đơn điện tử và mã giảm giá thật sự là các trục độc lập, tạo một class cho mỗi tổ hợp sẽ tăng số loại rất nhanh. Chỉ tạo các loại tổ hợp khi chúng có **ngữ nghĩa và bất biến riêng đã được xác nhận**.

### 17.6. Nhầm loại trừ nhau với trực giao

**isPickup** và **isExpress** là hai cách mã hóa chưa tốt của một khái niệm trong ví dụ. Nhưng **notifyBySms** có thể độc lập. Không nên gom tất cả cờ vào một enum duy nhất mà không phân tích quan hệ.

### 17.7. Tin rằng code mới type-safe thì không cần test runtime

TypeScript không tự xác thực JSON, database hoặc dữ liệu nhận từ JavaScript. **parseFulfillment** và contract test ở ranh giới vẫn cần thiết.

### 17.8. So test trước–sau trên input sai rồi bỏ qua thay đổi hành vi

Khi chuyển sang union, input true/true có thể bị từ chối thay vì được xử lý như pickup. Hãy ghi rõ sự thay đổi ấy, xác nhận với chủ sở hữu và quản lý tương thích, không tuyên bố refactor giữ hành vi tuyệt đối.

### 17.9. Chỉ test số nhánh, không test giá trị đặc thù

Coverage có thể cao dù hệ thống tính phí giao nhanh như phí tiêu chuẩn. Cần **expected độc lập** của từng biến thể, không chỉ assert hàm đã được gọi.

### 17.10. Loại bỏ rollout flag trước khi hết thời hạn

Một feature flag không xuất hiện trong vài ngày vẫn có thể phục vụ rollback, tenant cũ hoặc môi trường khác. Cần xác nhận vòng đời và trách nhiệm vận hành trước khi xóa.

## 18. Đánh giá kết quả bằng chỉ số và bằng chứng

| Chỉ số/tín hiệu | Trước refactoring có thể quan sát | Sau refactoring mong đợi | Giới hạn |
| --- | --- | --- | --- |
| **Số nơi tự suy mode từ cùng cờ** | Giá, dispatch và UI đều lặp if. | Mode có tên và các policy sử dụng nó. | Một số switch theo mode ở các trách nhiệm riêng vẫn hợp lệ. |
| **Tổ hợp không hợp lệ có thể đi vào domain** | Pickup + express hoặc thiếu địa chỉ. | Parser/factory từ chối theo hợp đồng. | Phải có kế hoạch tương thích nếu hợp đồng cũ đã chấp nhận. |
| **Số cờ chọn hành vi trong chữ ký** | Nhiều boolean khó đọc. | Các lựa chọn loại trừ nhau thành loại có tên. | Boolean trực giao vẫn có thể đúng. |
| **Số test phân biệt biến thể** | Chỉ test STANDARD. | Có expected cho PICKUP/STANDARD/EXPRESS. | Số lượng test không thay thế chất lượng expected. |
| **Số điểm sửa khi thêm một mode** | Phải sửa chuỗi if rải rác. | Ranh giới/chiến lược rõ, compiler hỗ trợ tìm nhánh thiếu. | Thêm mode thật có thể cần thay đổi nhiều tầng chính đáng. |
| **Khả năng tái hiện lỗi tổ hợp** | Lỗi chỉ xuất hiện với vài cờ hiếm gặp. | Bảng trạng thái hợp lệ và test tương tác. | Pairwise không đảm bảo mọi tương tác nhiều chiều. |
| **Độ kết dính và phụ thuộc** | Một helper chung ôm nhiều quyết định. | Giá, logistics và notification có chủ sở hữu. | Tăng số abstraction quá mức có thể làm khó đọc hơn. |
| **Tần suất sự cố do cờ mâu thuẫn** | Có log các request sai hoặc sai phí. | Lỗi được phát hiện ở biên và có telemetry. | Không có lỗi ghi nhận chưa chứng minh mô hình tối ưu. |

**Chỉ số mạnh nhất** thường liên quan tới thay đổi: khi quy tắc mode thay đổi, hệ thống có một nơi làm rõ ý nghĩa và các consumer không phải tự đoán từ nhiều boolean; khi lựa chọn SMS thay đổi, biểu phí không bị kéo theo.

## 19. Quy trình refactoring từng bước

### Bước 1 — Khoanh vùng các điều kiện lặp lại

Tìm những vị trí cùng đọc **isPickup/isExpress** hoặc cùng xử lý một type code. Đừng chỉ đếm if; ghi rõ **quyết định mà mỗi điều kiện đưa ra** và vị trí sử dụng.

### Bước 2 — Lập bảng trục biến thiên và hợp đồng

Liệt kê mọi cờ, phân loại **loại trừ nhau**, **phụ thuộc nhau**, **thật sự độc lập** hoặc **rollout tạm thời**. Ghi các tổ hợp hợp lệ, bất hợp lệ và các trường bắt buộc theo từng loại.

### Bước 3 — Xác nhận hành vi hiện tại với chủ sở hữu

Đối chiếu tài liệu, test, log, những lỗi đã xảy ra và các caller ngoài repository. Nếu tổ hợp true/true đã được xử lý mặc định, cần xác định đó là chính sách hay bug. Ghi mức độ tương thích cần giữ.

### Bước 4 — Viết lưới an toàn

Tạo bảng expected độc lập cho từng biến thể hợp lệ. Có test biên, input thiếu, cờ mâu thuẫn, lỗi và các side effect quan trọng. Với mã kế thừa, characterization test giúp ghi nhận hành vi thực tế trước khi sửa cấu trúc.

### Bước 5 — Đặt tên cho khái niệm và ranh giới đúng

Với ví dụ này, dùng **Fulfillment** có PICKUP/HOME và speed chỉ ở HOME. Giữ SMS thuộc lựa chọn liên lạc. Nếu chính sách đơn giản, dùng factory và plan function; chưa cần dựng plugin framework.

### Bước 6 — Đưa phép phân loại chung về nơi sở hữu

Dần thay những nơi tự suy mode từ hai cờ bằng **Fulfillment** hoặc **FulfillmentPlan**. Chỉ gộp các quyết định có cùng lý do thay đổi; giữ pricing và notification riêng nếu trách nhiệm khác nhau.

### Bước 7 — Thêm adapter tương thích tại biên nếu cần

API/DB cũ có thể còn cặp boolean. Dịch chúng sang domain model qua một adapter, giữ quy tắc lỗi và migration rõ. Không để dữ liệu runtime đi vào domain qua ép kiểu không kiểm chứng.

### Bước 8 — Kiểm thử từng bước và đánh giá tác dụng phụ

So đầu ra của input hợp lệ trước–sau; chạy các test lỗi có yêu cầu. Kiểm tra schedule, SMS, audit, transaction và idempotency ở tầng thích hợp. Nếu thay hành vi của input sai, ghi riêng thay đổi đó.

### Bước 9 — Đo kết quả bảo trì

Một developer có thể biết mode hợp lệ chỉ từ kiểu dữ liệu không? Một thay đổi phí giao nhanh có làm đổi pickup không? Khi thêm mode, compiler và test có chỉ ra những vị trí cần bổ sung không? Số caller tự viết biểu thức cờ có giảm không?

### Bước 10 — Dừng đúng mức

Nếu ba mode và một policy table đủ rõ, không cần viết hierarchy lớn chỉ để xóa hết switch. Chọn thiết kế nhỏ nhất làm được **hợp đồng đúng, kiểm thử được và trách nhiệm dễ thay đổi**.

## 20. Bài tập tự đánh giá

### Bài A — Hai cờ mô tả ba mode

Một chức năng dùng **isPickup** và **isExpress**. Đặc tả chỉ cho phép PICKUP, HOME_STANDARD và HOME_EXPRESS.

**Hướng phân tích:** Có bốn tổ hợp boolean nhưng chỉ ba trạng thái có nghĩa. Cần mô hình hóa mode bằng enum/union và xác thực dữ liệu bắt buộc theo từng loại, thay vì để thứ tự if âm thầm chọn nhánh true/true.

### Bài B — Một boolean trực giao

Mọi đơn giao hàng đều có thể bật hoặc tắt **notifyBySms**. Không có ràng buộc đặc biệt giữa mode và SMS, nhưng gửi SMS đòi số điện thoại.

**Hướng phân tích:** Không cần nhân thành sáu mode logistics. Giữ trục thông báo riêng, kiểm tra phone khi bật, và test quy tắc gửi thông báo trong use case. Boolean không tự là smell.

### Bài C — Một switch ở ba module

Pricing tính tiền theo mode; UI tạo nhãn; authorization quyết định người dùng có quyền yêu cầu express không. Reviewer muốn dồn tất cả vào một **FulfillmentPolicyManager**.

**Hướng phân tích:** Cần phân biệt quy tắc phân loại chung với chính sách có lý do thay đổi khác. Dùng mode có tên để tránh tự suy từ cờ, nhưng không bắt buộc gộp giá, UI và authorization vào một lớp.

### Bài D — Tổ hợp 2^5

Một API nhận năm boolean, nhưng ba boolean là lựa chọn loại trừ nhau về phương thức thanh toán, một boolean là yêu cầu hóa đơn, một boolean là cờ rollout.

**Hướng phân tích:** Không nên chỉ lên kế hoạch 32 test. Phân loại trục: phương thức thanh toán thành một loại có tên, hóa đơn độc lập, rollout có vòng đời riêng. Sau đó lập bảng các trạng thái hợp lệ, test tương tác quan trọng và kiểm tra biên/đầu vào sai.

### Bài E — Pairwise test vẫn bỏ lọt lỗi

Một bug chỉ xảy ra khi **khách GOLD + giao EXPRESS + vùng hạn chế**. Bộ pairwise không kích hoạt đủ cả ba điều kiện trong cùng một test.

**Hướng phân tích:** Pairwise bảo đảm các cặp, không bảo đảm mọi tương tác ba chiều. Cần test trực tiếp quy tắc ba trục này, cùng test từng điều kiện và lỗi phù hợp.

### Bài F — Refactoring làm thay đổi hợp đồng lỗi

Mã cũ nhận **isPickup=true/isExpress=true** rồi xử lý như pickup. Adapter mới từ chối với **CONFLICTING_FULFILLMENT_FLAGS**.

**Hướng phân tích:** Đây là thay đổi hành vi. Cần phân loại là sửa bug/chính sách đã được chấp thuận, kiểm tra client cũ và lộ trình tương thích. Không tuyên bố refactor giữ nguyên mọi input.

### Bài G — Giá bị tính sai sau khi thêm mode

Nhóm thêm giao tới tủ hàng **LOCKER** và sửa dispatch, nhưng quên cập nhật biểu phí; nhánh else của pricing trả 12.000 VND.

**Hướng phân tích:** Có nguy cơ điều kiện lặp lại và fallback không rõ nghĩa. Kiểu mode có tên, exhaustive handling và test expected của LOCKER sẽ hỗ trợ phát hiện chỗ thiếu. Chính sách giá của mode mới phải được xác nhận, không tự chọn giá mặc định.

### Bài H — Một cờ trong hàm xuất tài liệu

Hàm exportCsv nhận **includeHeaders: boolean**, chỉ thay việc thêm hàng tiêu đề; không có nhiều cách xuất khác, test đầy đủ.

**Hướng phân tích:** Boolean có tên rõ và thể hiện lựa chọn đơn giản có thể được giữ. Không cần hai strategy hoặc class chỉ để loại một if.

### Bài I — Feature flag gần như không dùng

Feature flag **newPricingEnabled** đang bật ở hầu hết request, nhưng một số deployment còn dùng nhánh cũ để rollback.

**Hướng phân tích:** Không được xóa dựa trên một tuần telemetry. Cần xác nhận phạm vi hỗ trợ, điều kiện rollback, owner và mốc gỡ cờ. Khi hết nghĩa vụ, xóa cờ và test nhánh cũ có kiểm soát.

### Bài J — Side effect đổi thứ tự

Trước refactor, validation số điện thoại chạy trước khi lập lịch giao. Sau refactor, dispatcher đã tạo lịch mới phát hiện SMS thiếu phone.

**Hướng phân tích:** Đây là thay đổi hành vi có thể gây lịch thừa. Test phải kiểm tra lỗi thiếu phone không gọi dispatcher. Trong hệ thống thật còn cần idempotency và xử lý lỗi sau khi đã tạo lịch.

### Bài K — Tạo Strategy cho hai phép tính nhỏ

Hai mode chỉ khác mức phí cố định 12.000/30.000 VND. Nhóm đề xuất interface, factory, registry và hai chục cấu hình plugin.

**Hướng phân tích:** Có thể là tổng quát hóa sớm. Một policy table có tên và unit test đủ rõ. Chỉ chuyển sang Strategy khi có biến thể, vòng đời hoặc nhu cầu thay implementation thực sự.

## 21. Checklist cho code review

Trước khi khẳng định một nhóm cờ hoặc các điều kiện lặp lại cần refactor, hãy kiểm tra:

- **Ngữ nghĩa:** mỗi cờ là dữ kiện, lựa chọn hành vi, tùy chọn độc lập hay feature flag?
- **Tổ hợp:** những cờ nào loại trừ nhau; có bao nhiêu cấu hình hợp lệ và sai?
- **Quyền sở hữu:** các nơi lặp điều kiện có thật sự đưa ra cùng một quyết định không?
- **Bất biến:** trường nào bắt buộc cho từng mode; có được xác thực tại biên không?
- **Cách biểu diễn:** enum/union/factory hoặc tên phương thức có giúp loại trạng thái vô nghĩa không?
- **Test:** có expected độc lập cho từng mode, test biên, input sai và tổ hợp tương tác không?
- **Hồi quy:** đã so trước–sau cho các input hợp lệ và ghi rõ những hành vi đổi có chủ đích chưa?
- **Tác dụng phụ:** dispatch, thông báo, audit, transaction và thứ tự kiểm tra có được bảo vệ không?
- **Tương thích:** client/DB cũ có cần adapter, deprecation hoặc thay đổi schema không?
- **Độ phức tạp mới:** có tạo siêu hàm, class lớn hoặc plugin framework chưa có nhu cầu không?
- **Khả năng thay đổi:** khi thêm mode hoặc sửa một policy, điểm sửa và test có rõ ràng hơn không?

Một nhận xét pull request tốt có thể viết:

> **Dấu hiệu:** ba service lặp kiểm tra isPickup/isExpress; kiểu cũ cho phép true/true và thiếu address/storeId.  
> **Bằng chứng:** đặc tả chỉ có PICKUP, HOME_STANDARD và HOME_EXPRESS; các nhánh có khả năng cho kết quả khác nhau nếu đổi thứ tự.  
> **Đề xuất:** mô hình hóa Fulfillment bằng union có phân biệt; parser/factory xác thực trường theo mode; dùng planFor cho quyết định phí và điều phối chung.  
> **Ranh giới giữ nguyên:** notifyBySms là lựa chọn liên lạc độc lập, không tạo thêm các loại logistics.  
> **Kiểm chứng:** test ba mode với expected độc lập, test cờ mâu thuẫn, dữ liệu thiếu, kết quả schedule/SMS và hợp đồng API.  
> **Tương thích:** nếu từ chối input previously accepted, tách thành thay đổi nghiệp vụ được chấp thuận, có lộ trình chuyển đổi.  
> **Mục tiêu:** bỏ suy luận lặp từ hai cờ và làm trạng thái sai khó tạo, không cố xóa mọi câu if.

## Kết luận

Repeated Conditionals trở thành rủi ro bảo trì khi **cùng một quyết định phải được viết lại nhiều lần** và nhiều cờ điều khiển tạo ra các trạng thái không rõ nghĩa. Cách xử lý bắt đầu từ **phân loại trục biến thiên**: cờ nào là dữ kiện, cờ nào chọn một hành vi, cờ nào độc lập và cờ nào chỉ phục vụ rollout. Các lựa chọn loại trừ nhau thường nên có **kiểu trạng thái với tên rõ**, còn những tùy chọn thật sự trực giao có thể tiếp tục dùng boolean hoặc một mô hình riêng phù hợp.

Sau khi xác định hợp đồng, hãy kiểm thử **từng biến thể hợp lệ**, **tổ hợp bị cấm**, **giá trị biên**, **tương tác quan trọng** và **tác dụng phụ**. Dùng union, hàm có tên, bảng chính sách hoặc Strategy theo mức độ phức tạp thực tế; không chuyển mọi switch vào một class khổng lồ và không thay đổi hành vi của dữ liệu legacy một cách âm thầm.

**Mục tiêu refactoring không phải làm biến mất mọi điều kiện, mà là để các điều kiện có ý nghĩa, không gian trạng thái được kiểm soát, quy tắc có đúng chủ sở hữu và những thay đổi tương lai được kiểm chứng bằng test thay vì phỏng đoán.**
