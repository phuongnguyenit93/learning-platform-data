# Gom dữ liệu và hành vi của cùng một quy tắc về nơi phù hợp

> **Chương:** Thay đổi phân tán (Shotgun Surgery)  
> **Trọng tâm:** Khi điều chỉnh **một quy tắc nghiệp vụ** lại buộc sửa nhiều class, service, màn hình hoặc job ở những vị trí không cùng chịu trách nhiệm, hệ thống có thể đang mắc **Shotgun Surgery**. Bài học hướng dẫn truy ra **nguồn quyết định**, gom **dữ liệu cần thiết và hành vi cùng thay đổi** về ranh giới phù hợp, giữ các consumer sử dụng **kết quả/hợp đồng ổn định**, đồng thời không gom mọi thứ vào God Object hay xóa những khác biệt nghiệp vụ thực sự cần thiết. Thực hành qua quy tắc hủy đặt chỗ học và xác định mức hoàn tiền.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **Shotgun Surgery**: một thay đổi có một lý do nghiệp vụ nhưng kéo theo nhiều chỉnh sửa nhỏ rải rác; phân biệt nó với **Divergent Change** và với việc nhiều tầng cần thay đổi hợp lý khi đổi hợp đồng hệ thống.
2. Tìm dữ liệu và logic thuộc **cùng một quy tắc** qua PR lịch sử, call graph, tìm biểu thức tương đương, test, cấu hình và lỗi thực tế; không kết luận chỉ bằng số file đổi.
3. Lập **bản đồ nơi quy tắc đang được quyết định** và **nơi chỉ sử dụng kết quả**, bao gồm backend, frontend, email, batch job, API, database và external consumer.
4. Chọn owner cho quy tắc dựa trên bất biến, input, vòng đời, ranh giới triển khai, sự thay đổi cùng nhau: **domain entity, domain policy, application service, adapter, projection, config** hoặc hàm thuần ở module phù hợp.
5. Áp dụng **Move Method**, **Extract Function/Class**, **Encapsulate Field/Collection**, **Introduce Parameter Object**, **Replace Magic Number with Named Constant**, **Extract Policy**, **Change Function Declaration** hoặc **Adapter** với mục tiêu giảm phụ thuộc, không refactor máy móc.
6. Bảo toàn kết quả theo test, ranh giới thời gian, lỗi, thứ tự tác dụng phụ, idempotency, authorization và tính tương thích trong khi di chuyển từng consumer.

## 1. Shotgun Surgery là gì?

Hãy tưởng tượng có một thay đổi chính sách:

> “Học viên được **hoàn lại toàn bộ phí** khi hủy đặt chỗ **muộn nhất 24 giờ trước khi buổi học bắt đầu**; từ sau mốc đó đến trước lúc bắt đầu, vẫn có thể hủy nhưng không được hoàn tiền.”

Developer cần sửa:

- Một điều kiện ở API xử lý hủy.
- Một điều kiện gần giống ở API xem trước mức hoàn.
- Một câu trả lời ở bot hỗ trợ.
- Một template email hiển thị nhãn “được hoàn tiền”.
- Một worker đồng bộ dữ liệu hoàn tiền.
- Một test đã copy trực tiếp số **24** ở một package khác.

Vấn đề không phải **thay sáu file** là tự động sai. Vấn đề là **cùng một luật về thời điểm và mức hoàn tiền bị hiểu, tính và quyết định lại tại nhiều nơi**. Khi chuyển từ 24 giờ sang 48 giờ, có thể sửa thiếu một nơi, dẫn đến UI hứa được hoàn nhưng API từ chối hoặc job tạo khoản tiền sai.

Đó là dạng điển hình của **Shotgun Surgery**: một lý do thay đổi khiến developer phải “bắn” nhiều chỉnh sửa nhỏ vào các vị trí phân tán để giữ một quy tắc nhất quán.

### 1.1. Khái niệm cần phân biệt

| Hiện tượng | Trọng tâm | Ví dụ | Hàm ý |
| --- | --- | --- | --- |
| **Shotgun Surgery** | Một lý do thay đổi rải tới nhiều nơi sở hữu logic. | Đổi mốc hoàn tiền phải sửa controller, presenter, worker, bot và email. | Tìm **nguồn quyết định chung** và giảm nơi tái tính luật. |
| **Divergent Change** | Một thành phần phải đổi vì **nhiều lý do không liên quan**. | BookingService phải sửa khi đổi email, gateway, calendar, điểm thưởng. | Tách những trách nhiệm khác lý do thay đổi. |
| **Duplicate Code** | Nhiều đoạn có cú pháp/logic trùng hoặc gần giống. | Các nơi đều so sánh chênh lệch thời gian với 24 giờ. | Có thể góp phần tạo Shotgun Surgery, nhưng giống code chưa đủ chứng minh cùng luật. |
| **Feature Envy** | Một method dùng dữ liệu của đối tượng khác nhiều hơn dữ liệu của mình. | Controller đọc các field của Booking để tự quyết định mức hoàn. | Có thể chuyển quyết định về Booking hoặc policy đúng owner. |
| **Inappropriate Intimacy** | Thành phần biết quá nhiều internal state của thành phần khác. | Email template truy cập booking.internal.refundPolicyVersion. | Công bố DTO/kết quả cần dùng thay vì representation. |
| **Large Class** | Quá nhiều trách nhiệm bị gom vào một nơi. | Đẩy hoàn tiền, email, thanh toán, booking, analytics vào một RefundManager. | Đừng chữa phân tán bằng **God Object**. |

Shotgun Surgery chủ yếu nói về **phân bố tác động của một thay đổi**. Divergent Change chủ yếu nói về **số lý do thay đổi trong một nơi**. Hai smell có thể cùng xuất hiện và tạo vòng lặp refactor sai nếu chỉ gom hoặc tách theo số lượng file.

### 1.2. Tại sao “nhiều file trong một PR” chưa đủ?

Một thay đổi quy tắc có thể cần sửa **chính sách miền**, **test**, **API contract**, **migration**, **tài liệu** và **UI copy**. Đây có thể là sự thay đổi **có chủ đích ở những tầng có trách nhiệm khác nhau**, không phải bốn nơi cùng triển khai lại thuật toán.

Ngược lại, chỉ hai file nhưng chứa hai công thức hoàn tiền độc lập, thường xuyên bị sửa lệch, cũng là tín hiệu có giá trị.

Hãy hỏi: **Những nơi nào đang quyết định lại cùng một luật, và những nơi nào chỉ cần phản ánh kết quả theo vai trò riêng?**

## 2. Nhận diện “cùng một quy tắc” bằng nghĩa, không chỉ bằng văn bản

Hai đoạn code giống nhau về cú pháp không nhất thiết cùng một nguồn tri thức; hai đoạn khác cú pháp vẫn có thể là cùng một chính sách bị nhân bản.

~~~typescript
// Service A: diễn đạt bằng chênh lệch milliseconds.
const fullRefund = startsAtEpochMs - nowEpochMs >= 86_400_000;

// Service B: diễn đạt bằng thời điểm cắt.
const fullRefund = nowEpochMs <= startsAtEpochMs - 24 * 60 * 60 * 1000;
~~~

Nếu chúng cùng thực hiện **quy tắc hoàn toàn bộ phí của cùng một loại booking**, thay mốc chính sách phải sửa cả hai. Search chuỗi **86_400_000** không tự tìm được biểu thức thứ hai.

### 2.1. Tương đương về luật cần các chứng cứ nào?

| Dấu hiệu | Câu hỏi xác minh | Ví dụ |
| --- | --- | --- |
| **Cùng thuật ngữ nghiệp vụ** | Hai nơi có nói về cùng một việc hoàn tiền không? | Full cancellation refund trong booking học trực tiếp. |
| **Cùng tập input** | Có cùng status, thời gian, số tiền, loại đặt chỗ không? | Booking CONFIRMED, startsAtUtc, paidAmountVnd. |
| **Cùng ranh giới** | Điều kiện đúng/sai tại đúng thời điểm và giá trị không? | Đúng 24 giờ trước giờ bắt đầu vẫn được hoàn. |
| **Cùng người sở hữu chính sách** | Một Product Owner / domain rule duy nhất quyết định không? | Quy định hủy đặt chỗ học trong cùng sản phẩm. |
| **Cùng lý do thay đổi** | Khi chính sách đổi, hai nơi có cần đổi đồng thời không? | PR thay 24 giờ thành 48 giờ. |
| **Cùng kỳ vọng về lỗi/ngoại lệ** | Trạng thái CANCELLED, giờ học đã bắt đầu được xử lý giống không? | Không cho hủy một booking đã hủy. |

Chỉ khi có cơ sở đây là **một quyết định chung** mới nên tìm **một owner**. Nếu khóa học trực tiếp và khóa học theo yêu cầu có điều kiện hủy khác nhau có chủ đích, gom vào một công thức ẩn bằng cờ boolean có thể làm mất quy tắc riêng.

### 2.2. Công thức giống nhau nhưng lý do thay đổi khác

~~~typescript
const notificationExpiryMs = 24 * 60 * 60 * 1000;
const freeCancellationWindowMs = 24 * 60 * 60 * 1000;
~~~

Hai con số đều 24 giờ nhưng có thể do **hai chính sách độc lập**. Khi hạn hủy đổi thành 48 giờ, thông báo hết hạn vẫn giữ 24 giờ. Việc đưa cả hai vào một **DAY_MS_POLICY** để “DRY” tạo **coupling giả**.

**DRY nói về một nguồn tri thức**, không chỉ một chuỗi ký tự. Thử hỏi: **Cùng một quyết định từ cùng một chủ sở hữu có khiến các nơi phải đổi cùng nhau không?**

## 3. Bản đồ dữ liệu, hành vi và người tiêu thụ

Trước refactor, có thể vẽ một bảng cho quy tắc hoàn tiền:

| Thành phần | Dữ liệu đang biết | Hành vi đang tự quyết định | Vai trò nên được cân nhắc |
| --- | --- | --- | --- |
| **CancellationPreviewEndpoint** | status, thời điểm bắt đầu, số tiền, now. | Tính hoàn toàn bộ hay không. | Trả kết quả từ policy, không tạo luật riêng. |
| **CancelBookingHandler** | Cùng dữ liệu booking. | Lặp kiểm tra thời gian, mức hoàn, đổi status. | Điều phối command miền và lưu/ghi nhận ý định hoàn tiền. |
| **EmailPresenter** | Mốc 24 giờ, tiền, trạng thái. | Tự suy ra câu “hoàn toàn bộ phí”. | Hiển thị từ decision/receipt theo hợp đồng. |
| **Frontend** | start time và clock trình duyệt. | Tự quyết định quyền hủy. | Chỉ hiển thị server preview; server vẫn kiểm tra lại khi thực thi. |
| **RefundWorker** | Booking status, amount, điều kiện chính sách. | Có thể tái tính quyền hoàn. | Thực thi một refund request đã được quyết định và lưu bền vững. |
| **CancellationPolicy** | Thông tin cần thiết để quyết định. | **Một nguồn** cho điều kiện hủy và số tiền hoàn. | Quy tắc miền thuần được kiểm thử riêng. |
| **Booking** | Trạng thái, thời điểm, giá đã trả. | Bảo vệ chuyển trạng thái hủy. | Aggregate/entity giữ bất biến, không gọi payment SDK. |

Ở mỗi dòng, xác định **bên nào cần dữ liệu nguyên thủy để tính**, **bên nào cần một quyết định**, **bên nào cần làm tác vụ I/O**. Không ép chúng vào cùng class chỉ vì cùng tham gia use case hủy.

### 3.1. Data ownership và rule ownership khác nhau

- **Booking** có thể sở hữu **status, startsAtEpochMs, paidAmountVnd**.
- **CancellationPolicy** có thể sở hữu **khoảng thời gian 24 giờ và điều kiện hoàn tiền**.
- **Payment integration** sở hữu **cách gửi refund request, kiểm tra provider response, retry, idempotency**.
- **Email/Frontend** sở hữu **cách trình bày**, không sở hữu **quyền được hoàn**.

Lưu ý: việc policy nhận **BookingCancellationSnapshot** không làm nó biết đến ORM field hoặc cấu trúc controller; đây là **input có nghĩa, được công bố tại ranh giới miền**.

### 3.2. Không luôn cần class Policy

Nếu luật rất nhỏ, chỉ có một version và không phụ thuộc cấu hình, một hàm thuần **decideCancellation(snapshot, nowEpochMs)** ở module có owner rõ có thể đủ. Tạo class có thể có ích để thay implementation hoặc inject policy vào entity, nhưng **interface không phải điều kiện để tránh Shotgun Surgery**.

Tiêu chí là **số nguồn quyết định độc lập giảm**, không phải số class tăng.

## 4. Bài toán xuyên suốt: hủy đặt chỗ học và mức hoàn tiền

Để kiểm chứng được, ta chốt **một hợp đồng minh họa**:

1. Booking có **id**, **status**, **startsAtEpochMs** và **paidAmountVnd**.
2. Trạng thái gồm **CONFIRMED** và **CANCELLED**. Bài không mô hình hóa PENDING, ATTENDED, REFUNDED hay chuyển buổi.
3. Chỉ booking **CONFIRMED** mới được hủy; booking đã **CANCELLED** bị từ chối với reason **NOT_CONFIRMED**.
4. Nếu thời điểm ra quyết định **nowEpochMs >= startsAtEpochMs**, không được hủy, reason **ALREADY_STARTED**.
5. Nếu còn **ít nhất đúng 24 giờ** trước lúc bắt đầu, được hủy và **refundVnd = paidAmountVnd**. Tại đúng mốc cutoff, vẫn được hoàn toàn bộ.
6. Nếu còn **dưới 24 giờ nhưng buổi học chưa bắt đầu**, vẫn được hủy nhưng **refundVnd = 0**.
7. **CANCELLED** chỉ mô tả tình trạng đặt chỗ. **Đã hoàn tiền thực sự** là một trạng thái của luồng payment/refund khác, không tự đồng nhất với việc đổi status.
8. Hàm quyết định không gọi database, payment provider, gửi email, đọc giờ hệ thống hay sửa input.
9. Đầu vào đã được kiểm chứng: **epoch milliseconds UTC** là số nguyên hữu hạn trong phạm vi hợp lệ; paidAmountVnd là số nguyên không âm, trong giới hạn chính xác của JavaScript; ID hợp lệ; đồng hồ máy chủ có nguồn đáng tin theo yêu cầu hệ thống.

Đây là **chính sách giả định để học kỹ thuật refactoring**. Sản phẩm thực tế có thể có khoản phí cố định, giảm giá, hoàn một phần, đơn vị tiền tệ khác, lớp học nhiều buổi, holiday hoặc chính sách theo ngày đặt. Những yêu cầu đó phải được xác nhận riêng.

### 4.1. Kiểu dữ liệu cơ sở và quyết định

~~~typescript
type BookingStatus = "CONFIRMED" | "CANCELLED";

type BookingCancellationSnapshot = Readonly<{
  id: string;
  status: BookingStatus;
  startsAtEpochMs: number;
  paidAmountVnd: number;
}>;

type CancellationRejectionReason =
  | "NOT_CONFIRMED"
  | "ALREADY_STARTED";

type CancellationDecision =
  | Readonly<{
      kind: "REJECTED";
      reason: CancellationRejectionReason;
    }>
  | Readonly<{
      kind: "ALLOWED";
      refundKind: "FULL" | "NONE";
      refundVnd: number;
    }>;

type CancellationReceipt = Readonly<{
  bookingId: string;
  status: "CANCELLED";
  refundKind: "FULL" | "NONE";
  refundVnd: number;
}>;

const FULL_REFUND_CUTOFF_MS = 24 * 60 * 60 * 1000;
~~~

**CancellationDecision** là kết quả nghiệp vụ có cấu trúc; nó không nói provider đã chuyển tiền. **CancellationReceipt** xác nhận một chuyển trạng thái trong mô hình minh họa, cũng không phải biên lai từ nhà cung cấp thanh toán.

### 4.2. Trước refactoring: dữ liệu và điều kiện bị nhân bản

~~~typescript
type BookingRecordBefore = {
  id: string;
  status: BookingStatus;
  startsAtEpochMs: number;
  paidAmountVnd: number;
};

function cancellationPreviewBefore(
  booking: BookingRecordBefore,
  nowEpochMs: number
): CancellationDecision {
  if (booking.status !== "CONFIRMED") {
    return { kind: "REJECTED", reason: "NOT_CONFIRMED" };
  }
  if (nowEpochMs >= booking.startsAtEpochMs) {
    return { kind: "REJECTED", reason: "ALREADY_STARTED" };
  }
  // Một bản copy của quy tắc 24 giờ.
  const fullRefund =
    booking.startsAtEpochMs - nowEpochMs >= 24 * 60 * 60 * 1000;
  return {
    kind: "ALLOWED",
    refundKind: fullRefund ? "FULL" : "NONE",
    refundVnd: fullRefund ? booking.paidAmountVnd : 0
  };
}

function cancelBookingBefore(
  booking: BookingRecordBefore,
  nowEpochMs: number
): CancellationReceipt {
  if (booking.status !== "CONFIRMED") {
    throw new Error("NOT_CONFIRMED");
  }
  if (nowEpochMs >= booking.startsAtEpochMs) {
    throw new Error("ALREADY_STARTED");
  }

  // Thêm một bản copy của cùng một ranh giới.
  const refundable =
    nowEpochMs <= booking.startsAtEpochMs - 86_400_000;
  const refundVnd = refundable ? booking.paidAmountVnd : 0;
  booking.status = "CANCELLED";

  return {
    bookingId: booking.id,
    status: "CANCELLED",
    refundKind: refundable ? "FULL" : "NONE",
    refundVnd
  };
}

function refundMessageBefore(
  booking: BookingRecordBefore,
  nowEpochMs: number
): string {
  // Một quy tắc nữa bị lặp trong presenter.
  const refundable =
    booking.status === "CONFIRMED"
    && nowEpochMs < booking.startsAtEpochMs
    && booking.startsAtEpochMs - nowEpochMs >= 86_400_000;
  return refundable
    ? "Nếu hủy bây giờ: hoàn toàn bộ phí."
    : "Không nằm trong điều kiện hoàn toàn bộ phí.";
}
~~~

**Lưu ý:** Các hàm trên được đặt cạnh nhau để nhìn vấn đề; trong codebase thật chúng có thể sống ở những package/service khác nhau. Chúng dùng **hai cách viết công thức** nhưng thực hiện cùng một quyết định theo hợp đồng ở mục 4.

### 4.3. Thay đổi một số nhưng phải sửa ba đường quyết định

Giả sử product đổi mốc **24 giờ thành 48 giờ**:

| Vị trí | Sửa gì nếu chưa có owner chung? | Nguy cơ |
| --- | --- | --- |
| **cancellationPreviewBefore** | Đổi 24 × 60 × 60 × 1000. | UI preview thay nhưng cancel action vẫn cũ. |
| **cancelBookingBefore** | Đổi 86_400_000 thành 172_800_000. | Có thể chấp nhận khác với thông báo. |
| **refundMessageBefore** | Đổi điều kiện đọc 86_400_000. | Email/banner hứa mức hoàn không đúng. |
| **Test từng caller** | Cập nhật expected cutoff. | Test có thể che việc các nơi chưa cùng luật. |

Đây là **Shotgun Surgery** nếu cả ba nơi chỉ đang phản ánh **cùng một quy định**. Rủi ro thực không chỉ là nhiều dòng sửa, mà là **những nơi quyết định sai lệch trong khoảng thời gian triển khai hoặc sau một PR thiếu sót**.

### 4.4. Sơ đồ trước khi gom quy tắc

~~~mermaid
flowchart TD
  R["Một thay đổi: cutoff 24h -> 48h"] --> A["Preview API tự tính"]
  R --> B["Cancel handler tự tính"]
  R --> C["Message presenter tự tính"]
  A --> X["Decision A"]
  B --> Y["Decision B"]
  C --> Z["Decision C"]
  X --> E["Nguy cơ lệch luật"]
  Y --> E
  Z --> E
~~~

## 5. Chọn owner: quy tắc ở Policy, chuyển trạng thái ở Booking

Để không tạo thêm một **BookingManager** chứa mọi trách nhiệm, ta phân chia:

- **CancellationPolicy** sở hữu đúng **điều kiện được hủy và mức hoàn tiền**.
- **Booking** sở hữu **dữ liệu chốt của booking** và bảo vệ **trạng thái CONFIRMED → CANCELLED**.
- **Application service** cung cấp **nowEpochMs**, load/save, authorization, concurrency và tạo thông điệp/outbox theo quy trình.
- **Refund processor** gửi yêu cầu hoàn tiền đến gateway bằng **ý định đã được quyết định và ghi lại**, không tự áp chính sách 24 giờ.
- **UI/Email** trình bày **decision/receipt**, không tái tính bằng đồng hồ hoặc công thức riêng.

### 5.1. Policy thuần với một nguồn logic

~~~typescript
class StandardCancellationPolicy {
  evaluate(
    booking: BookingCancellationSnapshot,
    nowEpochMs: number
  ): CancellationDecision {
    if (booking.status !== "CONFIRMED") {
      return { kind: "REJECTED", reason: "NOT_CONFIRMED" };
    }
    if (nowEpochMs >= booking.startsAtEpochMs) {
      return { kind: "REJECTED", reason: "ALREADY_STARTED" };
    }

    const fullRefund =
      booking.startsAtEpochMs - nowEpochMs
      >= FULL_REFUND_CUTOFF_MS;

    return {
      kind: "ALLOWED",
      refundKind: fullRefund ? "FULL" : "NONE",
      refundVnd: fullRefund ? booking.paidAmountVnd : 0
    };
  }
}
~~~

**Tác dụng của bước này:**

1. Ngưỡng 24 giờ chỉ còn **một nguồn quyết định** của policy.
2. Trường hợp đã hủy, đã bắt đầu và ranh giới đúng cutoff được quyết định cùng một nơi.
3. Policy nhận **snapshot theo hợp đồng**, không đi vào ORM/database, API request hay cây object của presenter.
4. Hàm thuần không đọc Date.now(), giúp cùng input/time cho cùng kết quả và dễ test.

Một hằng **FULL_REFUND_CUTOFF_MS** thôi chưa chắc giải quyết Shotgun Surgery. Nếu preview và command vẫn mỗi nơi có các nhánh khác nhau, chúng có thể lệch ở **status, ranh giới bằng/khác, số tiền hoặc lỗi** dù cùng tham chiếu một hằng số. Cần gom **hành vi quyết định**, không chỉ gom con số.

### 5.2. Booking dùng cùng quyết định để bảo vệ trạng thái

~~~typescript
class CancellationRejectedError extends Error {
  constructor(
    readonly reason: CancellationRejectionReason
  ) {
    super(reason);
    this.name = "CancellationRejectedError";
  }
}

class Booking {
  private status: BookingStatus;

  constructor(
    readonly id: string,
    private readonly startsAtEpochMs: number,
    private readonly paidAmountVnd: number,
    initialStatus: BookingStatus = "CONFIRMED"
  ) {
    this.status = initialStatus;
  }

  snapshotForCancellation(): BookingCancellationSnapshot {
    return {
      id: this.id,
      status: this.status,
      startsAtEpochMs: this.startsAtEpochMs,
      paidAmountVnd: this.paidAmountVnd
    };
  }

  previewCancellation(
    nowEpochMs: number,
    policy: StandardCancellationPolicy
  ): CancellationDecision {
    return policy.evaluate(
      this.snapshotForCancellation(),
      nowEpochMs
    );
  }

  cancel(
    nowEpochMs: number,
    policy: StandardCancellationPolicy
  ): CancellationReceipt {
    // Command đánh giá lại trên trạng thái hiện tại của instance.
    const decision = this.previewCancellation(
      nowEpochMs, policy
    );
    if (decision.kind === "REJECTED") {
      throw new CancellationRejectedError(decision.reason);
    }

    this.status = "CANCELLED";
    return {
      bookingId: this.id,
      status: "CANCELLED",
      refundKind: decision.refundKind,
      refundVnd: decision.refundVnd
    };
  }

  currentStatus(): BookingStatus {
    return this.status;
  }
}
~~~

Ở đây **Booking** không biết công thức cutoff 24 giờ. Nó biết rằng việc chuyển **CONFIRMED → CANCELLED** phải nhận một **CancellationDecision ALLOWED** được tính trên snapshot hiện hành.

**Giới hạn quan trọng:** bảo vệ instance trong RAM không đồng nghĩa với bảo vệ hai request chạy song song đọc cùng booking từ database. Transaction, optimistic concurrency, idempotency và outbox cần có ở ranh giới lưu trữ/tích hợp thực tế. Không kết luận refactor là an toàn vận hành chỉ vì constructor đã dùng field private.

### 5.3. Preview và command dùng đúng một luật

~~~typescript
function cancellationPreviewAfter(
  booking: Booking,
  nowEpochMs: number,
  policy: StandardCancellationPolicy
): CancellationDecision {
  return booking.previewCancellation(nowEpochMs, policy);
}

function cancelBookingAfter(
  booking: Booking,
  nowEpochMs: number,
  policy: StandardCancellationPolicy
): CancellationReceipt {
  return booking.cancel(nowEpochMs, policy);
}

function refundMessageAfter(
  decision: CancellationDecision
): string {
  if (decision.kind === "REJECTED") {
    return "Đặt chỗ hiện không thể hủy.";
  }
  return decision.refundKind === "FULL"
    ? "Nếu hủy bây giờ: hoàn toàn bộ phí."
    : "Nếu hủy bây giờ: không hoàn tiền.";
}
~~~

**Message presenter** không còn cần startsAt, status, số tiền, cutoff hoặc thời điểm hiện tại để **tái quyết định**. Nó cần **kết quả** và trách nhiệm của nó là **chọn câu chữ đúng nghĩa**, sau đó localization theo tầng presentation.

### 5.4. Sơ đồ sau khi gom quy tắc

~~~mermaid
flowchart TD
  A["Preview API"] --> P["StandardCancellationPolicy.evaluate"]
  B["Booking.cancel"] --> P
  P --> D["CancellationDecision"]
  D --> C["Presenter / Email / UI"]
  B --> E["CancellationReceipt / intent"]
  E --> F["Application: persist + outbox"]
  F --> G["Refund worker / payment provider"]
~~~

Không phải mọi thành phần phải chuyển vào cùng source file. **Một nơi quyết định** có thể được sử dụng qua module boundary hoặc API. **Thành phần thực hiện side effect** vẫn giữ trách nhiệm và các hợp đồng riêng.

## 6. Gom **dữ liệu và hành vi** là gì, không phải gì?

Chỉ chuyển các hàm vào **CancellationPolicy** mà vẫn để những thành phần khác tự đọc **Booking.internal.status**, **Booking.startsAtEpochMs** và tự áp discount/refund có thể không giảm nhiều coupling.

Một thiết kế có ý nghĩa:

- Tạo **BookingCancellationSnapshot** với các input **cần thiết và có semantics rõ**.
- Gom những điều kiện của **cùng quyết định** trong **evaluate**.
- Giữ **Booking.cancel** làm owner chuyển trạng thái, dùng decision hiện hành.
- Cung cấp **CancellationDecision/Receipt** làm hợp đồng ra cho caller.
- Không ép presenter tự xây dựng lại nội dung luật từ những field có thể thay đổi.

### 6.1. Gom theo lý do thay đổi chứ không theo tên lớp

Một số phần **cùng tham gia use case** nhưng **không có cùng lý do thay đổi**:

| Thành phần | Lý do thay đổi riêng | Có nên gom vào CancellationPolicy? |
| --- | --- | --- |
| Điều kiện 24h trước giờ học | Chính sách hủy/hoàn tiền. | **Có** nếu policy sở hữu. |
| Ánh xạ reason thành thông báo tiếng Việt | Nội dung UX, bản địa hóa. | **Không**; presenter/localization. |
| HTTP status cho lỗi **ALREADY_STARTED** | API contract. | **Không**; API adapter. |
| Gọi refund API của provider | Tích hợp và retry/idempotency. | **Không**; payment boundary. |
| Lưu Booking với version | Storage/concurrency. | **Không**; repository/transaction. |
| Chính sách hoàn tiền theo gói hội viên | Có thể thuộc cùng quy tắc hoặc policy phối hợp khác. | **Cần xác nhận owner và phiên bản**. |
| Template email/HTML | Presentation. | **Không**; chỉ dùng decision/receipt. |

### 6.2. Đưa dữ liệu đến gần luật, không tạo “context bao mọi thứ”

Một API yếu:

~~~typescript
function decideCancellationBad(
  appContext: {
    booking: unknown;
    currentUser: unknown;
    logger: unknown;
    paymentGateway: unknown;
    configuration: unknown;
    database: unknown;
  }
): unknown {
  // Không rõ policy thực sự cần dữ liệu gì.
  throw new Error("Illustrative anti-example");
}
~~~

Đây là **phản ví dụ**: object context khổng lồ che dependency. Với quy tắc minh họa, **BookingCancellationSnapshot + nowEpochMs** là đủ; policy không cần logger, database hoặc payment SDK.

### 6.3. Không chuyển toàn bộ use case vào một God Object

Một **CancellationManager** có method như **evaluate, cancel, refund, save, sendEmail, formatDate, audit, generateInvoice, retryPayment** có thể che bớt số import ở caller nhưng tạo **Large Class/Divergent Change**. Hệ thống vẫn khó bảo trì vì manager có rất nhiều lý do thay đổi.

Thiết kế tốt không phải **“gom tất cả liên quan đến hủy”**, mà là **“gom đúng một quy tắc; kết nối các trách nhiệm khác qua hợp đồng rõ”**.

## 7. Bảo vệ những ranh giới dễ lệch: thời gian, tiền và trạng thái

### 7.1. Mốc đúng 24 giờ có ý nghĩa

Hợp đồng ví dụ dùng:

~~~typescript
const eligible =
  startsAtEpochMs - nowEpochMs >= FULL_REFUND_CUTOFF_MS;
~~~

Tại **now = startsAt - 24 giờ**, eligible là **true**. Nếu một nơi vô tình dùng dấu **>** thay vì **>=**, giá trị biên sẽ sai. Đây là kiểu sai lệch Shotgun Surgery dễ bỏ sót khi công thức được copy nhiều lần.

### 7.2. Milliseconds UTC khác “24 giờ theo lịch địa phương”

Sự chênh **86.400.000 milliseconds** mô tả **24 giờ thực**. Nó không tự đồng nghĩa **“đến cuối ngày trước buổi học theo múi giờ của cơ sở”** hoặc **“một ngày làm việc”**. Nếu yêu cầu mới là deadline theo lịch và múi giờ, phải đổi loại dữ liệu và policy, kiểm tra timezone/DST ở những nơi áp dụng.

Không “sửa Shotgun Surgery” bằng cách chỉ thay một literal sang constant mà vẫn dùng sai định nghĩa thời gian.

### 7.3. Một đồng hồ khi ra quyết định

Tránh để:

~~~typescript
const preview = policy.evaluate(snapshot, Date.now());
// Nhiều thao tác và lời gọi I/O diễn ra...
const result = policy.evaluate(snapshot, Date.now());
~~~

rồi mặc định preview và command phải có cùng kết quả. **Thời gian tiến lên**, nhất là sát cutoff. Preview là thông tin tại **thời điểm xem**, không phải bảo đảm chính sách được khóa cho một thao tác sau đó.

Command phải **đánh giá lại trong ngữ cảnh lưu trạng thái phù hợp**. Nếu nghiệp vụ cần bảo đảm báo giá/mức hoàn tại thời điểm preview, phải có **reservation/quote token có thời hạn và version** được thiết kế riêng.

### 7.4. Số tiền không thể mặc định là number trong mọi sản phẩm

Ví dụ dùng **paidAmountVnd** là số nguyên VND an toàn. Với tiền có phần thập phân, nhiều currency, phí hoàn một phần hoặc các quy tắc rounding, cần **Money value object/decimal** và chính sách rõ. Không đổi kiểu number → BigInt/decimal như một phần ngẫu nhiên của refactor nhỏ, vì JSON serialization, API và test sẽ thay đổi.

### 7.5. Trạng thái **CANCELLED** không đồng nghĩa đã hoàn tiền

**CancellationReceipt.refundVnd = paidAmountVnd** trong ví dụ chỉ là **ý định cần hoàn**. Một gateway có thể chưa thực hiện, thất bại, trả pending hoặc xử lý lại. Không để frontend/email ghi “đã nhận tiền hoàn” chỉ từ receipt này; cần trạng thái giao dịch hoàn tiền độc lập theo hợp đồng.

## 8. Regression test: cùng một chính sách, nhiều đường tiêu thụ

Việc chuyển logic vào policy không tự chứng minh rằng hành vi đúng. Cần các test từ **yêu cầu nghiệp vụ độc lập**, nhất là mốc biên và những tình huống cũ dễ lệch.

### 8.1. Bảng ca kiểm thử theo hợp đồng

Giả sử buổi học bắt đầu lúc **12:00 UTC ngày 10/01/2027**:

| Trạng thái | Thời điểm quyết định | Kỳ vọng |
| --- | --- | --- |
| CONFIRMED | **Hơn 24 giờ trước** | ALLOWED, FULL, trả toàn bộ số tiền. |
| CONFIRMED | **Đúng 24 giờ trước** | ALLOWED, FULL. |
| CONFIRMED | **24 giờ trước trừ 1 ms** (gần giờ học hơn) | ALLOWED, NONE, 0 VND. |
| CONFIRMED | **1 ms trước khi bắt đầu** | ALLOWED, NONE, 0 VND. |
| CONFIRMED | **Đúng giờ bắt đầu** | REJECTED, ALREADY_STARTED. |
| CONFIRMED | **Sau giờ bắt đầu** | REJECTED, ALREADY_STARTED. |
| CANCELLED | **Trước giờ bắt đầu** | REJECTED, NOT_CONFIRMED. |
| CANCELLED | **Sau giờ bắt đầu** | REJECTED, NOT_CONFIRMED theo thứ tự kiểm tra trong bài. |

Đặc biệt, trường hợp **CANCELLED sau giờ bắt đầu** trả **NOT_CONFIRMED** vì policy ưu tiên kiểm tra status. Đây là một phần của ví dụ, không phải thứ tự reason phổ quát. Đổi thứ tự if có thể đổi API error dù quyết định cuối đều bị từ chối.

### 8.2. Test quy tắc thuần

~~~typescript
// Jest/Vitest. Các kiểu/class được định nghĩa trong bài.
describe("StandardCancellationPolicy", () => {
  const policy = new StandardCancellationPolicy();
  const startsAt = Date.UTC(2027, 0, 10, 12, 0, 0);
  const fullWindow = 24 * 60 * 60 * 1000;

  function snapshot(
    status: BookingStatus = "CONFIRMED"
  ): BookingCancellationSnapshot {
    return {
      id: "booking-1",
      status,
      startsAtEpochMs: startsAt,
      paidAmountVnd: 300_000
    };
  }

  it.each([
    ["more than 24 hours", startsAt - fullWindow - 1],
    ["exactly 24 hours", startsAt - fullWindow]
  ])("grants a full refund: %s", (_label, now) => {
    expect(policy.evaluate(snapshot(), now)).toEqual({
      kind: "ALLOWED",
      refundKind: "FULL",
      refundVnd: 300_000
    });
  });

  it.each([
    ["just inside the cutoff", startsAt - fullWindow + 1],
    ["one millisecond before start", startsAt - 1]
  ])("allows cancellation without refund: %s", (_label, now) => {
    expect(policy.evaluate(snapshot(), now)).toEqual({
      kind: "ALLOWED",
      refundKind: "NONE",
      refundVnd: 0
    });
  });

  it.each([
    ["at start", startsAt],
    ["after start", startsAt + 1]
  ])("rejects after start: %s", (_label, now) => {
    expect(policy.evaluate(snapshot(), now)).toEqual({
      kind: "REJECTED",
      reason: "ALREADY_STARTED"
    });
  });

  it("rejects an already cancelled booking", () => {
    expect(policy.evaluate(
      snapshot("CANCELLED"), startsAt - fullWindow - 1
    )).toEqual({
      kind: "REJECTED",
      reason: "NOT_CONFIRMED"
    });
  });
});
~~~

**Điểm đáng chú ý:** test tự xác nhận cutoff **24h** bằng số liệu từ đặc tả, không chỉ gọi một constant từ production code rồi chấp nhận kết quả cùng bị thay đổi. Khi yêu cầu đổi thành 48h, expected tests phải đổi **có chủ đích** theo yêu cầu.

### 8.3. Regression test trước và sau đối với preview

~~~typescript
describe("cancellation preview refactoring", () => {
  const startsAt = Date.UTC(2027, 0, 10, 12, 0, 0);
  const cutoff = startsAt - 24 * 60 * 60 * 1000;
  const policy = new StandardCancellationPolicy();

  it("preserves the full-refund boundary", () => {
    const before: BookingRecordBefore = {
      id: "b-1",
      status: "CONFIRMED",
      startsAtEpochMs: startsAt,
      paidAmountVnd: 300_000
    };
    const after = new Booking(
      "b-1", startsAt, 300_000
    );

    const expected: CancellationDecision = {
      kind: "ALLOWED",
      refundKind: "FULL",
      refundVnd: 300_000
    };

    expect(cancellationPreviewBefore(before, cutoff))
      .toEqual(expected);
    expect(cancellationPreviewAfter(after, cutoff, policy))
      .toEqual(expected);
  });

  it("preserves the late-cancellation decision", () => {
    const before: BookingRecordBefore = {
      id: "b-2",
      status: "CONFIRMED",
      startsAtEpochMs: startsAt,
      paidAmountVnd: 300_000
    };
    const after = new Booking("b-2", startsAt, 300_000);

    const expected: CancellationDecision = {
      kind: "ALLOWED",
      refundKind: "NONE",
      refundVnd: 0
    };

    expect(cancellationPreviewBefore(before, cutoff + 1))
      .toEqual(expected);
    expect(cancellationPreviewAfter(after, cutoff + 1, policy))
      .toEqual(expected);
  });
});
~~~

Không chỉ so **before == after**: nếu cả hai cùng có lỗi ranh giới, phép so sẽ không bắt được. Các test ở mục 8.2 và những expected literal bổ sung là nguồn kiểm chứng từ hợp đồng.

### 8.4. Test chuyển trạng thái đúng một lần

~~~typescript
describe("Booking cancellation command", () => {
  const policy = new StandardCancellationPolicy();
  const startsAt = Date.UTC(2027, 0, 10, 12, 0, 0);
  const now = startsAt - 24 * 60 * 60 * 1000;

  it("transitions a confirmed booking to cancelled", () => {
    const booking = new Booking("b-3", startsAt, 300_000);

    expect(booking.cancel(now, policy)).toEqual({
      bookingId: "b-3",
      status: "CANCELLED",
      refundKind: "FULL",
      refundVnd: 300_000
    });
    expect(booking.currentStatus()).toBe("CANCELLED");
  });

  it("does not allow the same instance to be cancelled twice", () => {
    const booking = new Booking("b-4", startsAt, 300_000);
    booking.cancel(now, policy);

    expect(() => booking.cancel(now, policy)).toThrow(
      CancellationRejectedError
    );
    expect(booking.currentStatus()).toBe("CANCELLED");
  });

  it("does not change state when cancellation is rejected", () => {
    const booking = new Booking("b-5", startsAt, 300_000);

    expect(() => booking.cancel(startsAt, policy)).toThrow(
      CancellationRejectedError
    );
    expect(booking.currentStatus()).toBe("CONFIRMED");
  });
});
~~~

Đây là **unit test trên một instance**. Hai request tải hai instance riêng từ cùng hàng DB rồi cùng gọi **cancel** vẫn có thể đều thành công trong RAM. Test concurrency/transaction là trách nhiệm của ranh giới lưu trữ.

### 8.5. Test presenter không còn sở hữu công thức

~~~typescript
describe("refund message presenter", () => {
  it("renders a full-refund decision", () => {
    expect(refundMessageAfter({
      kind: "ALLOWED",
      refundKind: "FULL",
      refundVnd: 300_000
    })).toBe("Nếu hủy bây giờ: hoàn toàn bộ phí.");
  });

  it("renders a non-refundable cancellation", () => {
    expect(refundMessageAfter({
      kind: "ALLOWED",
      refundKind: "NONE",
      refundVnd: 0
    })).toBe("Nếu hủy bây giờ: không hoàn tiền.");
  });

  it("does not suggest cancellation after rejection", () => {
    expect(refundMessageAfter({
      kind: "REJECTED",
      reason: "ALREADY_STARTED"
    })).toBe("Đặt chỗ hiện không thể hủy.");
  });
});
~~~

Ở ví dụ, **câu chữ presenter mới không nhất thiết trùng từng ký tự với bản cũ** (bản cũ gom nhiều trường hợp vào một thông điệp). Đây là thay đổi presentation có chủ đích cần review riêng; **kết quả nghiệp vụ/tiền/permission** mới là phần phải được bảo toàn cho refactoring chính.

## 9. Biến thể quan trọng: đóng gói quy tắc nhưng vẫn giữ side effect đúng tầng

Một phản ứng cực đoan với Shotgun Surgery là đưa luôn thanh toán và email vào policy:

~~~typescript
class HugeCancellationManager {
  async cancelEverything(_bookingId: string): Promise<void> {
    // Lấy DB, kiểm tra cutoff, đổi status, gọi payment provider,
    // gửi email, cập nhật dashboard, xử lý retry...
  }
}
~~~

Vấn đề: class này sẽ phải đổi khi **policy**, **SDK**, **email template**, **storage**, **monitoring** hoặc **quyền** đổi. Ta đã chuyển từ **Shotgun Surgery** sang **Divergent Change/Large Class**.

### 9.1. Application service điều phối; policy không cần I/O

Một dạng hợp đồng ứng dụng có thể là:

~~~typescript
type RefundIntent = Readonly<{
  bookingId: string;
  amountVnd: number;
  currency: "VND";
  policyId: "STANDARD-CANCELLATION-24H";
  idempotencyKey: string;
}>;

interface BookingCancellationTransaction {
  // Ý nghĩa mong muốn của contract:
  // load/lock hoặc kiểm soát version, chạy operation,
  // persist Booking và enqueue RefundIntent atomically.
  cancelAndRecord(
    bookingId: string,
    operation: (
      booking: Booking
    ) => Readonly<{
      receipt: CancellationReceipt;
      refundIntent: RefundIntent | null;
    }>
  ): Promise<CancellationReceipt>;
}

class CancelBookingUseCase {
  constructor(
    private readonly transactions: BookingCancellationTransaction,
    private readonly policy: StandardCancellationPolicy
  ) {}

  execute(
    bookingId: string,
    nowEpochMs: number,
    commandId: string
  ): Promise<CancellationReceipt> {
    return this.transactions.cancelAndRecord(
      bookingId,
      booking => {
        const receipt = booking.cancel(nowEpochMs, this.policy);
        const intent = receipt.refundVnd > 0
          ? {
              bookingId,
              amountVnd: receipt.refundVnd,
              currency: "VND" as const,
              policyId: "STANDARD-CANCELLATION-24H" as const,
              idempotencyKey: commandId
            }
          : null;

        return {
          receipt,
          refundIntent: intent
        };
      }
    );
  }
}
~~~

Đây là **hợp đồng triển khai minh họa**, không phải transaction framework đầy đủ:

- **cancelAndRecord** chỉ thật sự atomic nếu implementation thực hiện load, khóa/optimistic version check, ghi trạng thái và outbox trong cùng transaction hoặc cơ chế nhất quán được xác nhận.
- **commandId** phải được thiết kế ổn định khi retry cùng command và được lưu/kiểm tra; tên **idempotencyKey** không tự chống double processing.
- Một command hủy với **refundVnd = 0** vẫn cần lưu trạng thái và ghi audit theo yêu cầu. Trong ví dụ, chỉ không tạo yêu cầu hoàn tiền.
- Việc gọi payment gateway **trước** khi trạng thái và outbox bền vững có thể gây giao dịch hoàn tiền không khớp nếu lưu DB thất bại.
- Nếu gọi callback trong transaction nhiều lần do retry, callback phải **chỉ tính toán/mutate trạng thái cục bộ**, không được gửi email/gọi gateway trực tiếp.
- Error handling, access control, tenancy, request validation và transaction isolation còn phải triển khai ở tầng tương ứng.

### 9.2. Worker thực thi ý định đã ghi, không tái tính luật 24 giờ

~~~typescript
interface RefundGateway {
  requestRefund(input: Readonly<{
    amountVnd: number;
    currency: "VND";
    idempotencyKey: string;
  }>): Promise<Readonly<{
    providerRequestId: string;
    state: "ACCEPTED" | "PENDING";
  }>>;
}

async function processRefundIntent(
  intent: RefundIntent,
  gateway: RefundGateway
): Promise<void> {
  await gateway.requestRefund({
    amountVnd: intent.amountVnd,
    currency: intent.currency,
    idempotencyKey: intent.idempotencyKey
  });

  // Một triển khai thật phải lưu trạng thái/kết quả xử lý
  // và acknowledgment của worker theo contract của queue/outbox.
}
~~~

**RefundWorker không gọi** policy để xem bây giờ booking còn đủ 24 giờ không. Quyết định hoàn đã được tạo ở **thời điểm hủy được chấp nhận**; chờ queue vài phút không được làm thay đổi số tiền hoàn.

**Nhận ACCEPTED/PENDING** từ provider không có nghĩa tiền đã hoàn thành. Cần một trạng thái giao dịch và cơ chế đồng bộ/đối soát, retry, reconciliation thích hợp cho thực tế.

### 9.3. Bản đồ quyền quyết định sau cải tiến

| Điều gì cần biết? | Ai biết? | Ai không cần biết? |
| --- | --- | --- |
| Cutoff 24h và điều kiện FULL/NONE | StandardCancellationPolicy | Email, frontend, gateway, worker. |
| Status CONFIRMED/CANCELLED và chuyển trạng thái | Booking | Payment gateway, UI formatter. |
| Thời điểm yêu cầu được xử lý | Application/request boundary | Policy không tự gọi Date.now(). |
| Ngữ nghĩa amount/currency của ý định hoàn | RefundIntent contract | UI không tự tạo payment request. |
| Idempotency/retry của provider | Payment boundary + outbox | Booking entity không cần import SDK. |
| Câu chữ và locale | Presenter | Policy không cần dịch thông báo. |
| Version, transaction và khóa dữ liệu | Repository/unit of work | Policy thuần không quản DB. |

## 10. Không nhân bản chính sách ở frontend và backend

Một lỗi phổ biến là chỉ gom hai hàm backend, nhưng vẫn để client tính:

~~~typescript
// Mã client phản ví dụ.
const canGetFullRefund =
  booking.startsAtEpochMs - Date.now() >= 24 * 60 * 60 * 1000;
~~~

Điều này vẫn tạo **hai nguồn quyết định**:

1. Server có clock, chính sách, version và thông tin đã xác minh.
2. Browser có clock thiết bị có thể lệch, bản dữ liệu cũ và một công thức copy.

Khi thay cutoff, UI và server có thể deploy không cùng lúc. Đây là một dạng Shotgun Surgery **vượt ranh giới build/deployment**.

### 10.1. Frontend nhận DTO quyết định của server

~~~typescript
type CancellationPreviewDto = Readonly<{
  bookingId: string;
  evaluatedAtEpochMs: number;
  decision: CancellationDecision;
  policyId: string;
}>;
~~~

Client có thể hiển thị **nút Hủy**, mức hoàn dự kiến và nội dung cảnh báo từ **decision**, mà không cần chép cutoff. Thời điểm server đánh giá và **policyId** giúp giải thích kết quả khi policy thay đổi.

**Quan trọng:** preview chỉ là ảnh chụp quyết định; đến lúc gửi command, server phải kiểm tra lại. Khi gần cutoff, UI nên chỉ rõ kết quả có thể thay đổi theo thời gian.

### 10.2. Khi cần phản hồi tức thời ngoại tuyến

Với ứng dụng offline hoặc UX cần phản hồi tức thì, client có thể có **dự đoán** cục bộ. Nhưng phải:

- Ghi rõ đó là **ước tính**, không phải kết quả được bảo đảm.
- Xác định **version policy** và dữ liệu đồng bộ mới nhất.
- Để backend **quyết định cuối cùng** và trả reason có thể hiển thị.
- Thiết kế luồng khi dự đoán khác kết quả server.

Không coi việc chia sẻ source TypeScript giữa client và server là đủ an toàn nếu **clock, quyền, thông tin thanh toán hoặc version** còn khác nhau.

### 10.3. Email dùng kết quả tại thời điểm sự kiện

Email gửi chậm sau khi booking đã CANCELLED. Nếu email service **tính lại** policy tại thời điểm gửi, nó có thể thấy booking đã CANCELLED rồi cho rằng “không được hoàn”, dù trước đó receipt hợp lệ với FULL.

Email nên nhận **cancellation receipt/refund intent/status** bền vững theo contract. Không dùng thời gian hiện tại để “đoán lại” quyết định đã chốt.

## 11. Cấu hình và hằng số: gom đúng phạm vi

Một hằng thống nhất như:

~~~typescript
const FULL_REFUND_CUTOFF_MS = 24 * 60 * 60 * 1000;
~~~

có giá trị vì loại bỏ **magic number** trong cùng policy. Nhưng Shotgun Surgery thường đến từ **logic và dữ liệu** bị phân tán, không chỉ một constant.

### 11.1. Tình huống dùng config có version

Giả sử hai campus có chính sách khác nhau hoặc quy định đổi theo ngày hiệu lực. Có thể định nghĩa input policy:

~~~typescript
type CancellationPolicyConfig = Readonly<{
  policyId: string;
  fullRefundWindowMs: number;
  effectiveFromEpochMs: number;
}>;
~~~

Điều cần kiểm chứng:

- **Chính sách nào áp dụng cho booking nào?** Theo lúc tạo booking, lúc đặt chỗ, lúc hủy hay địa điểm?
- **Cấu hình có thể đổi trong lúc request đang xử lý không?**
- **Booking lịch sử** có cần lưu policyId đã áp dụng không?
- **Frontend/worker** có cần version policy để hiển thị và giải thích giao dịch không?
- Cấu hình nhập từ ngoài có được xác thực và review theo quyền không?

Không chỉ thay constant bằng **config.get("refundWindow")** ở mười caller: như vậy quyết định vẫn phân tán, chỉ chung vị trí lấy dữ liệu.

### 11.2. Cẩn thận khi đổi chính sách cho dữ liệu cũ

Nếu đặt chỗ được tạo dưới quy định 24h, sau đó đổi thành 48h, người dùng được áp dụng quy định nào? Đây là **quyết định sản phẩm/pháp lý** cần được xác nhận. Lựa chọn có thể là:

- Chính sách tại lúc đặt chỗ.
- Chính sách tại lúc thực hiện hủy.
- Chính sách theo khóa học/campus/loại vé.
- Thời gian chuyển tiếp có ngoại lệ.

Không tự đoán “cấu hình mới áp dụng cho tất cả” chỉ vì dễ triển khai. Một owner cho policy giúp điểm quyết định rõ nhưng **không tự giải bài toán versioning**.

### 11.3. Không gom mọi số 24 giờ vào một biến

**Thời gian gửi reminder trước buổi học**, **thời gian hết hạn voucher** và **mốc hoàn phí** có thể cùng là 24h nhưng **khác nguồn thay đổi**. Dùng một constant chung vì trùng số có thể tạo Shotgun Surgery mới khi từng chính sách thay đổi độc lập.

Đặt tên theo **ý nghĩa nghiệp vụ**, không theo giá trị.

## 12. Khi dữ liệu và hành vi nên ở Entity, Policy hay Module Function?

| Tình huống | Owner có thể phù hợp | Ví dụ | Cảnh báo |
| --- | --- | --- | --- |
| Quy tắc bảo vệ trạng thái nội bộ của một aggregate. | **Domain entity/aggregate**. | Booking không hủy lần hai. | Không kéo HTTP/DB/payment SDK vào entity. |
| Quy tắc thuần dựa vào nhiều input và thay đổi theo chính sách. | **Domain policy / hàm module**. | Cutoff và refundVnd. | Tránh policy đọc global context ẩn. |
| Quy tắc cần dữ liệu từ nhiều hệ thống. | **Application service điều phối + policy nhận snapshot**. | Tính eligibility từ booking và membership đã xác minh. | Không để policy tự gọi dịch vụ ngoài nếu muốn giữ tính thuần. |
| Biểu diễn/format cho một consumer. | **Presenter/DTO/projection**. | Câu chữ FULL/NONE theo locale. | Không đặt luật hoàn tiền trong UI. |
| Quy tắc ánh xạ dữ liệu từ vendor. | **Adapter**. | Provider response → RefundResult. | Không để mã lỗi SDK lan khắp domain. |
| Luật nhiều phiên bản theo tenant/ngày hiệu lực. | **Policy + versioned configuration**. | 24h tại campus A, 48h tại campus B. | Cần chốt version cho booking và giao dịch. |
| Luật bị copy ở batch/report nhưng không điều khiển giao dịch. | **Read model từ kết quả chính thức** hoặc projection. | Dashboard hiển thị mức refund đã chốt. | Tránh tính lại từ dữ liệu không đồng bộ. |

### 12.1. Không có đáp án “đưa hết về entity”

Nếu tất cả quy tắc hủy chỉ phụ thuộc trạng thái Booking, một method **Booking.canCancel(...)** có thể là owner hợp lý. Nếu quy tắc có nhiều version theo chương trình/hợp đồng, policy riêng có thể giúp tách lý do thay đổi.

Đánh giá theo **cùng thay đổi**, **nguồn dữ liệu**, **test** và **boundary thật**, không theo một khẩu hiệu thiết kế.

### 12.2. Không có đáp án “đưa hết về service”

Nếu Booking chỉ có public **status** và service tùy ý gán trạng thái, luật chuyển trạng thái có thể vẫn bị phân tán. **CancellationPolicy** và **Booking.cancel** phối hợp: một nơi quyết định **đủ điều kiện**, một nơi giữ **bất biến của aggregate**.

### 12.3. Không nhân đôi “nguồn sự thật” qua cache hoặc DB view

Để tối ưu báo cáo, ta có thể lưu cột **refundEligible** đã tính hoặc materialized view. Nhưng nếu cột đó được tính từ cutoff cũ và không có chính sách refresh/version, hệ thống lại có hai nguồn sự thật lệch nhau.

Phải định nghĩa **đó là snapshot kết quả tại thời điểm nào**, có được cập nhật không, ai tạo và consumer đọc nó với ý nghĩa gì. Dữ liệu suy ra có thể lưu được, nhưng phải có owner và consistency contract.

## 13. Các kỹ thuật refactoring và lựa chọn tối thiểu

| Biểu hiện đã có bằng chứng | Kỹ thuật đáng cân nhắc | Lợi ích | Rủi ro nếu áp máy móc |
| --- | --- | --- | --- |
| Cùng công thức/điều kiện được dùng ở nhiều chỗ. | **Extract Function**, sau đó **Move Method/Extract Policy** về đúng owner. | Một nguồn quyết định và test tập trung. | Gộp hai chính sách khác nhau vì trùng cú pháp. |
| Nhiều class tự đọc sâu dữ liệu Booking để quyết định. | **Encapsulate Field**, **Move Method** hoặc **policy input DTO**. | Giảm coupling vào representation. | Tạo getter chuỗi dài/Middle Man. |
| Các field luôn cùng tham gia một quyết định. | **Introduce Parameter Object / Value Object**. | Làm rõ input, invariant và unit. | Tạo context bag gồm cả DB/logger/token. |
| Một change buộc sửa nhiều subclass vì luật đặt ở sai hierarchy. | **Move Method**, **Replace Inheritance with Delegation** hoặc capability interface. | Luật và kiểu thay đổi độc lập hơn. | Base class/phân cấp phức tạp mới. |
| Rule constant rải ở nhiều nơi. | **Replace Magic Number with Named Constant** gắn với owner. | Tránh sai literal. | Các nhánh vẫn tính khác dù chung constant. |
| Nhiều bộ chuyển JSON/provider lặp cùng mapping. | **Adapter** tại biên. | Cô lập schema và lỗi của bên ngoài. | Adapter che mất meaning của error/status. |
| Nhiều caller phải chọn policy implementation. | **Strategy/Factory nhỏ** khi có biến thể thật. | Chọn đúng policy theo contract/version. | Plugin registry/speculative generality không cần. |
| Service lớn có nhiều lý do thay đổi. | **Extract Class/Function** theo trách nhiệm. | Tránh Divergent Change và Large Class. | Chia vụn thành nhiều class không có owner. |
| Frontend/backend cùng tự tính quyết định. | **API decision DTO** và server ownership. | Ít nguồn logic và giảm sai lệch deploy. | UI phải xử lý stale preview, latency và offline fallback. |
| Worker tái tính rule sau khi event đã phát. | **Event/receipt lưu decision**. | Không đổi kết quả theo thời gian chờ. | Schema event/version chưa được quản lý. |

### 13.1. Tiêu chuẩn chọn “Move Method” thay vì tạo Policy

Nếu một method ngoài chủ yếu dùng **private state của Booking** để giữ invariant chuyển trạng thái, **Move Method** vào Booking có thể đúng. Nếu nó cần **cấu hình chính sách có vòng đời riêng**, cách viết policy thuần nhận snapshot có thể phù hợp hơn.

**Không chia theo số dòng.** Một policy 20 dòng có owner rõ có giá trị hơn một helper 5 dòng được import vào nhiều chỗ nhưng mỗi nơi vẫn quyết định luật khác.

### 13.2. Tiêu chuẩn chọn Value Object

Nếu nhiều luật dùng **Money + currency**, giá và đơn vị có bất biến, Money có thể giảm Primitive Obsession. Nếu chỉ có **paidAmountVnd** số nguyên hợp lệ trong một bài học, không cần tạo 10 class chỉ để tránh number.

Giữ input **ít nhưng có nghĩa**; không biến mỗi tham số thành một interface nếu không có ràng buộc thật.

## 14. Kiểm chứng Shotgun Surgery từ thay đổi thực tế

Một developer có thể đọc code và thấy nhiều biểu thức giống nhau, nhưng **Shotgun Surgery là vấn đề của thay đổi**. Nên tìm bằng chứng từ yêu cầu và lịch sử sửa:

### 14.1. Truy một yêu cầu qua các commit/PR

Giả sử có một PR đổi điều kiện hoàn tiền từ **24h** thành **48h**. Lập bảng:

| File/nhóm code trong PR | Tại sao đổi? | Có thực hiện luật riêng không? |
| --- | --- | --- |
| CancellationPolicy | Chủ sở hữu thay đổi điều kiện hủy. | **Có, nơi quyết định chính thức**. |
| PolicyTests | Bảo vệ expected boundary theo yêu cầu mới. | **Không**, test xác nhận luật. |
| Email translation | Đổi câu chữ thông báo từ “24h” sang “48h”. | **Không**, presentation có thể phải cập nhật có chủ đích. |
| API adapter | Trả thêm field **policyId** trong contract. | **Không**, thay schema có chủ đích. |
| CancellationController | Tự đổi điều kiện cutoff trong một if. | **Có**, đây là bản copy đáng điều tra. |
| RefundJob | Tự đổi công thức tính refundVnd. | **Có**, nếu job chỉ đang thực thi quyết định đã chốt. |
| DB migration | Thêm cột lưu policyVersion. | **Không**, thay schema phục vụ lịch sử hợp lệ. |

Khi đã tách được **đoạn tái quyết định** khỏi **đoạn thích nghi với hợp đồng**, việc refactor mới nhắm đúng nguyên nhân.

### 14.2. Co-change là gợi ý, không phải phán quyết

Các công cụ lịch sử Git có thể cho thấy **A, B, C thường xuất hiện trong cùng PR**. Nhưng co-change có thể do:

- Một PR lớn chứa nhiều tính năng.
- Release hoặc dependency upgrade.
- Rename, format code hoặc cập nhật lint.
- Test luôn thay cùng production code đúng quy trình.
- Một thay đổi API buộc update adapter khác nhau có chủ đích.

Vì thế, **co-change không tự chứng minh Shotgun Surgery**. Cần đọc **lý do thay đổi** và những dòng thật sự mang cùng quy tắc.

### 14.3. Kết hợp tìm kiếm tĩnh và quan sát runtime

Search nên mở rộng theo **ngữ nghĩa**, không chỉ một literal:

- Các biểu thức **startsAt - now**, **now <= cutoff**, **isRefundable**.
- Tên domain như **fullRefund**, **cancellationWindow**, **refundAmount**.
- Các enum/status và reason **CONFIRMED/CANCELLED/ALREADY_STARTED**.
- Các config key liên quan deadline, tiền và thời điểm.
- Những DTO hoặc event mang quyết định này.
- Các handler nhận callback, job, scheduled tasks và plugin.

Runtime tracing hoặc log có thể cho thấy **đường nào thực sự được dùng**, nhưng không nhìn thấy toàn bộ caller hiếm, đường lỗi hoặc consumer ngoài repo. Đánh dấu **đã kiểm**, **chưa kiểm**, **không áp dụng**, tránh khẳng định “đã tìm đủ” không có bằng chứng.

## 15. Chỉ số đo trước và sau refactor

| Chỉ số/bằng chứng | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Số nơi trực tiếp quyết định cùng một luật** | Mục tiêu giảm từ nhiều nguồn xuống một owner. | Một policy có nhiều implementation versioned có thể là đúng yêu cầu. |
| **Số nơi phải sửa khi đổi cutoff** | So sánh tác động của thay đổi giả định 24h → 48h. | Test, docs, schema có thể vẫn cần cập nhật hợp lệ. |
| **Số nhánh điều kiện cùng semantics** | Tìm logic bị copy ở controller, job, UI. | Hai nhánh giống cú pháp có thể thuộc chính sách khác. |
| **Độ lan của field internal qua modules** | Đo coupling vào Booking.status/start/amount. | DTO read-only có mục đích không tự là smell. |
| **Co-change/churn theo PR** | Gợi ý nơi cùng thay vì một lý do. | PR lớn, format hoặc release gây nhiễu. |
| **Số lỗi lệch giữa preview và command** | Bằng chứng thực tế của hậu quả phân tán. | Một bug không tự chứng minh giải pháp tối ưu. |
| **Contract test failures** | Bắt sai lệch cutoff, trạng thái và amount. | Coverage cao không chứng minh đúng quy định. |
| **Fan-out/import graph** | Quan sát dependency của use case và policy. | Ít import hơn không chắc ít coupling hơn nếu dùng global context. |
| **Tần suất thay đổi theo owner** | Phân biệt luật hủy với email, gateway, DB. | Hai lý do đổi cùng lúc trong một đợt phát hành. |
| **Latency/query count sau refactor** | Đảm bảo API/policy không vô ý thêm nhiều I/O. | Mốc performance phải đặt theo workload thật. |
| **Mức độ nhất quán theo policyVersion** | Hỗ trợ trace giao dịch lịch sử và rollout nhiều phiên bản. | Một version string không thay thế audit/transaction. |

### 15.1. Không đặt ngưỡng máy móc

Không có tiêu chuẩn **“hơn năm file là Shotgun Surgery”** hoặc **“một policy phải có dưới 100 dòng”**. Một quyết định an toàn quan trọng được copy ở hai nơi có thể đáng ưu tiên cao; một thay đổi DB schema đúng quy trình có thể sửa 20 file mà không có smell.

### 15.2. Đánh giá bằng câu hỏi thực

Hãy giả lập thay đổi **24h → 48h**, sau đó xem:

1. Có đúng **một nguồn** quyết định eligibility/refundAmount cần sửa?
2. Những consumer khác có chỉ sử dụng **decision/receipt** không?
3. Các test boundary fail vì **expected business rule** thay đổi, thay vì bốn công thức bị sửa riêng?
4. Nếu deploy từng service ở thời điểm khác nhau, policyVersion và API contract có giữ kết quả nhất quán không?
5. Có còn đoạn logic 24h ẩn trong batch, email hoặc client không?

Đây là những tiêu chí có ích hơn số lượng folder hoặc LOC.

## 16. Khi **không nên** gom mọi đoạn code trông giống nhau

### 16.1. Hai luật giống số nhưng khác chủ sở hữu

Booking phải hủy trước **24h** để được hoàn; reminder được gửi trước **24h**. Hai mốc có thể cùng giá trị hôm nay nhưng thay bởi hai nhóm sản phẩm khác nhau. Một constant chung gây coupling vô ích.

### 16.2. Hai loại booking có quy định khác nhau

Buổi học trực tiếp có cancellation window 24h; buổi học theo yêu cầu không có giờ bắt đầu cụ thể. Việc ép cả hai dùng một **CancellationPolicy** với hàng loạt cờ **isLive, isRecorded, isEnterprise, allowOverride** có thể là **Large Class/Flag Arguments**.

Cần xác nhận một policy có **những biến thể có tên** hay phải có các policy chuyên trách theo loại booking, dùng chung một input/result contract khi có use case thay thế thật.

### 16.3. Cùng nghiệp vụ nhưng dữ liệu ở hai thời điểm khác nhau

**Preview** đọc trạng thái hiện tại, **đơn đã hủy** lưu quyết định tại thời điểm chốt, **refund worker** xử lý về sau. Ba nơi không nên **tính lại cùng biểu thức** trên **now** của mình. Gom luật không có nghĩa cả ba chỗ phải gọi evaluate vào ba thời điểm khác nhau; phải quyết định kết quả nào là **snapshot lịch sử**, kết quả nào là **dự đoán hiện tại**.

### 16.4. Mỗi bounded context có nguồn luật riêng

Một hệ thống thanh toán có quy định **hoàn tiền từ ngân hàng** khác với điều kiện **miễn phí hủy của nền tảng học tập**. Chúng cùng dùng chữ “refund” nhưng không nhất thiết là một quyết định.

Không tạo một **UniversalRefundPolicy** biết mọi nhà cung cấp, sản phẩm, ngân hàng, hiệp định và locale. Dùng contract giao tiếp rõ: booking tạo **refund intent** theo chính sách của nó; payment service xử lý điều kiện tích hợp của provider.

### 16.5. UI và server cần cùng dữ liệu nhưng không cùng trách nhiệm

Frontend cần hiển thị số tiền hoàn và lý do, nhưng **không nên sở hữu quyết định cuối**. Việc API trả decision DTO có thể đúng dù frontend phải cập nhật **layout/translation** khi yêu cầu đổi.

### 16.6. Một báo cáo lịch sử không cần tính lại policy

Dashboard cần “đã hoàn bao nhiêu” có thể đọc **giao dịch refund đã được xác nhận**. Không nên tính lại từ booking.startDate và luật hủy hiện tại, vì chính sách và trạng thái thanh toán đã thay đổi.

**Một nguồn sự thật** không luôn là một function được gọi ở mọi thời điểm; đôi khi là **kết quả của quyết định đã được lưu theo version**.

## 17. Quy trình refactoring có kiểm chứng, theo bước nhỏ

### Bước 1 — Phát biểu triệu chứng và hậu quả

Viết cụ thể: “Cùng một rule 24h được tính tại preview, command và message presenter; khi đổi cutoff, dễ sửa thiếu khiến UI và backend trả khác nhau.” Kèm PR/bug/call sites, không chỉ nói “nhiều dòng duplicate”.

### Bước 2 — Khoanh vùng **một** quy tắc

Xác nhận điều kiện, trạng thái, tiền, ranh giới thời gian, policy owner, consumer, phiên bản áp dụng và ví dụ đầu vào. Không gom nhầm reminder, hoàn phí, phạt vắng mặt vì cùng số 24.

### Bước 3 — Lập bản đồ các nguồn quyết định

Chia thành:

- **Decider:** những nơi tự tính eligibility/refundVnd.
- **Consumer:** những nơi hiển thị hoặc thực thi một quyết định.
- **Owner của dữ liệu:** nơi giữ status/amount/start.
- **Boundary:** API, DB, payment, queue, UI, báo cáo, external SDK.

Ghi các đường không thể search tĩnh như DI, plugin, generated code, SQL, config, event và external client.

### Bước 4 — Viết expected behavior độc lập

Tạo bảng boundary như mục 8, xác nhận chính sách **đúng cutoff**, trạng thái đã hủy, giờ bắt đầu và số tiền. Đặc biệt phân biệt **quy tắc đúng** với **behavior cũ bị lỗi**.

### Bước 5 — Extract Function thuần trước

Tách **evaluate(snapshot, nowEpochMs)** vào module có owner rõ, có test riêng. Không tự chuyển HTTP, queue hoặc database trong cùng một PR. Nếu có thể, giữ chữ ký input/output nhỏ để dễ sử dụng lại.

### Bước 6 — Di chuyển một caller ít rủi ro

Chuyển preview dùng policy, xác nhận expected output và contract. Nếu có cần giữ đường cũ tạm thời, dùng adapter gọi logic mới, tránh hai thuật toán độc lập.

### Bước 7 — Di chuyển đường command và bảo vệ state

Booking.cancel dùng cùng policy và tự giữ chuyển trạng thái; application kiểm soát quyền, transaction/version, ghi intent. Test trường hợp reject không làm đổi state.

### Bước 8 — Đổi consumer còn lại sang **kết quả**

Email, frontend và job không tự tính cutoff nữa. Preview nhận decision DTO; email nhận receipt; worker nhận RefundIntent đã chốt. Với UI offline, ghi rõ dự đoán và cơ chế server quyết định cuối.

### Bước 9 — Xóa công thức trùng khi đã xác minh consumer

Search lại theo nhiều cách diễn đạt của cutoff và tên chính sách. Khi đã xác định consumer được hỗ trợ chuyển hết, xóa logic cũ. Nếu là public API, cần deprecation/compatibility kế hoạch riêng; không xóa dựa trên **Find Usages = 0** trong repo.

### Bước 10 — Rà phiên bản, concurrency và tác dụng phụ

Xác nhận chính sách cho booking lịch sử, transaction/outbox, commandId/idempotency, quyền, clock, UI stale preview, retry và thông báo. Một policy thuần không giải quyết tự động các vấn đề này.

### Bước 11 — Đo kết quả của một thay đổi giả định

Thử mô tả PR đổi cutoff thành 48h: production code quyết định thay đổi ở đâu, test nào phải chỉnh, nơi nào cần cập nhật câu chữ? Nếu phải sửa lại ba nhánh business rule, nguyên nhân Shotgun Surgery còn đó.

### Bước 12 — Dừng đúng lúc

Không tiếp tục gom thêm email, storage, analytics vào policy chỉ vì cùng tên “cancellation”. Refactoring thành công khi **lý do thay đổi có owner rõ và consumer ít biết chi tiết**, không khi toàn hệ thống chỉ còn một class.

## 18. Những cách “chữa” Shotgun Surgery có thể gây smell mới

### 18.1. Chỉ đưa literal vào một constants file

~~~typescript
const CANCELLATION_HOURS = 24;
~~~

Nếu controller, job và UI vẫn tự kiểm tra status, cutoff và tính tiền bằng những nhánh khác nhau, **đã giảm một magic number**, nhưng **chưa gom quyết định**. Cần test cho các nhánh và chuyển về một owner thực.

### 18.2. Tạo một SharedUtils chứa mọi quy tắc

~~~typescript
class SharedUtils {
  // validateUser, calculateRefund, formatEmail,
  // queryBooking, computeShipping, exportCsv...
}
~~~

Class/module này có quá nhiều lý do thay đổi, có thể tạo **Divergent Change** và dependency chéo. Nên đặt **CancellationPolicy** theo chủ sở hữu nghiệp vụ và boundary, không theo ý tưởng “code chung đặt hết vào utils”.

### 18.3. Dùng global mutable config

~~~typescript
GlobalSettings.refundWindowHours = 48;
~~~

Nếu nhiều request/tenant dùng policy khác nhau, mutable singleton có thể làm các quyết định phụ thuộc thời điểm và thứ tự test, sinh lỗi concurrency. Cấu hình cần được chọn/đóng gói theo **scope và version**, không chỉ chuyển literal ra global.

### 18.4. Copy policy để “tránh call chéo service”

Nhóm UI/service copy hàm evaluate sang nhiều repository để không có network call. Nếu không có cơ chế version/deployment/contract và ownership rõ, các bản copy lại tạo Shotgun Surgery.

Giải pháp có thể là **API của service sở hữu quyết định**, **shared package versioned với quy trình triển khai** hoặc **event lưu decision** tùy ranh giới thực. Shared code chỉ tốt khi ngăn được **logic divergence** chứ không chỉ cùng tên import.

### 18.5. Ép mọi caller gọi policy tại thời điểm xử lý

RefundWorker nhận bookingId, đọc **Date.now()** và gọi policy 24h sau khi booking đã hủy. Lúc này policy sẽ trả REJECTED vì status=CANCELLED hoặc không còn kịp cutoff.

Đúng hơn là worker thực thi **RefundIntent** đã được ghi bền vững khi quyết định hủy được chốt. **Không tái đánh giá một sự kiện lịch sử theo trạng thái hiện tại**.

### 18.6. Cho Policy sở hữu gateway và repository

Policy thuần bị thay bằng một method **cancelAndRefundAndEmail**. Số nơi tính luật giảm nhưng class có quá nhiều dependency và side effect, test khó và retry phức tạp. Giữ domain decision riêng với orchestration và integrations.

### 18.7. Gộp cả các chính sách có vòng đời khác nhau

Miễn phí hủy và miễn phí giao hàng cùng nhìn vào **amountVnd** nhưng không cùng người sở hữu. Gộp vì số liệu giống nhau tạo liên kết giả; sau này một rule đổi sẽ ảnh hưởng không cần thiết đến rule khác.

### 18.8. Dùng comment làm “nguồn sự thật”

Một tài liệu nói “đổi chính sách phải sửa năm chỗ” có thể giúp tránh bỏ sót ngắn hạn, nhưng **không xóa coupling**. Tự động hóa test integration có ích, song cần tiếp tục giảm những nơi tự quyết định rule khi phù hợp.

### 18.9. Đổi mọi method thành một **process(context)**

Một method nhận context khổng lồ có thể che việc rule cần dữ liệu gì. Khi thêm field mới, caller vẫn phải biết cách tạo context, validation và lifecycle. Hãy dùng **snapshot/input có nghĩa**, nhỏ và ổn định.

## 19. Tình huống đối chiếu trong các hệ thống khác

### Tình huống A — Miễn phí vận chuyển

**Quan sát:** Checkout, invoice, mobile client và email đều tự kiểm tra **total >= 500.000** để quyết định miễn phí giao.

**Chẩn đoán:** Nếu đây là cùng một shipping policy, thay threshold có thể lan khắp các nơi. Cho một policy quyết định kết quả và các consumer nhận shipping quote/decision. Không để frontend tự coi estimate là cam kết thực thi.

### Tình huống B — Chính sách khóa tài khoản

**Quan sát:** API login, web admin và background job đều tự kiểm tra số lần nhập sai và thời gian khóa.

**Chẩn đoán:** Có thể là Shotgun Surgery và rủi ro bảo mật nếu lockout rule được copy. Cần owner của chính sách auth, dữ liệu chính xác và transaction/atomic counters. **Đừng** gom logic bảo mật vào UI.

### Tình huống C — Quy tắc xuất hóa đơn

**Quan sát:** VAT rate được tính trong Order, InvoiceBuilder, export CSV và báo cáo.

**Chẩn đoán:** Phân biệt **VAT đã được chốt của hóa đơn lịch sử** với **VAT hiện hành để báo giá**. Policy tính thuế có thể có version; invoice/report dùng số đã chốt thay vì tái tính với luật hôm nay.

### Tình huống D — Mã trạng thái được dùng ở nhiều tầng

**Quan sát:** Controller, worker và UI cùng switch **PAYMENT_PENDING/PAID/FAILED**, mỗi nơi quyết định khác.

**Chẩn đoán:** Không phải mọi switch đều trùng luật. UI có thể chọn màu, worker chọn retry, domain giữ transition. Gom những **transition invariants**, không gom logic presentation/queue chỉ vì cùng enum.

### Tình huống E — Cùng literal 24h nhưng chính sách khác

**Quan sát:** Reminder và cancellation có cùng khoảng thời gian 24h.

**Chẩn đoán:** Nếu thay riêng, không gom một constant chung. Trùng giá trị không đủ; cần chứng minh cùng quyết định và owner.

### Tình huống F — Rule bị chép sang mobile

**Quan sát:** Server áp cutoff 48h sau release, ứng dụng mobile cũ vẫn tính 24h.

**Chẩn đoán:** Phân tán logic qua các ứng dụng deploy độc lập. Dùng API preview/decision và backend enforcement; client cũ cần compatibility/hiển thị stale state có chủ đích.

### Tình huống G — Bảng giá theo tenant

**Quan sát:** Mỗi tenant có chính sách riêng, đội ngũ copy service rồi sửa hằng số.

**Chẩn đoán:** Có thể dùng versioned policy/config được chọn theo tenant tại boundary; tránh global mutable setting. Không tạo registry/pattern trước khi có biến thể thật được xác nhận.

### Tình huống H — Worker chạy sau giờ bắt đầu

**Quan sát:** Booking hủy đúng cutoff, refund worker chạy hai ngày sau và trả “không đủ thời gian hoàn”.

**Chẩn đoán:** Worker đã tính lại luật trên thời điểm sai. Cần refund intent/receipt đã chốt, policyId và idempotency.

### Tình huống I — Hai công thức gần giống ở hai loại lớp học

**Quan sát:** Lớp trực tiếp yêu cầu 24h, lớp thực hành yêu cầu 72h, nhưng cả hai đều so sánh startsAt với now.

**Chẩn đoán:** Có thể dùng contract chung với policy variant theo loại booking, hoặc giữ hai policy riêng nếu vòng đời thay đổi độc lập. Không gom vào một magic enum/flag chain chỉ để giảm code.

### Tình huống J — Dùng một base class cho mọi chính sách

**Quan sát:** PolicyBase có calculateRefund, calculateTax, calculateShipping và validateKyc; các subclass chỉ dùng một phần và throw ở phần khác.

**Chẩn đoán:** Dấu hiệu Speculative Generality và Refused Bequest. Tách capability theo trách nhiệm; một domain policy không phải kho chứa mọi quy tắc.

### Tình huống K — Unit test chỉ so trước/sau

**Quan sát:** Test xác nhận function cũ và mới cùng trả kết quả nhưng cả hai dùng dấu **>** sai ở cutoff.

**Chẩn đoán:** Test chỉ chứng minh hai implementation giống nhau. Cần expected boundary độc lập theo quy định, đặc biệt tại đúng 24h.

### Tình huống L — Chỉ gom config

**Quan sát:** Mọi nơi dùng CANCELLATION_WINDOW_MS chung, nhưng preview không kiểm tra status, command lại kiểm tra, email dùng giờ địa phương.

**Chẩn đoán:** Một literal không đủ; cần gom **entire decision semantics** và kiểm tra ranh giới.

### Tình huống M — Service mất kết nối

**Quan sát:** UI không gọi preview server được, nên tự khẳng định người dùng chắc chắn được hoàn.

**Chẩn đoán:** Nếu offline estimate cần thiết, phải thể hiện **chưa được xác nhận**, có policy version và xử lý khi server trả khác; không dùng dự đoán để ghi thanh toán.

### Tình huống N — Một PR sửa 20 file nhưng không có smell

**Quan sát:** Đổi schema API có version, cần sửa model generated, tests, docs, SDK và migration.

**Chẩn đoán:** Nhiều file là hậu quả hợp đồng đã thay đổi hợp lệ. Không có bằng chứng nhiều nơi **tự quyết định** cùng một luật. Tập trung kiểm tra tính tương thích thay vì gọi Shotgun Surgery tự động.

### Tình huống O — Cùng một rule bị đổi bởi hai team

**Quan sát:** Team Booking quản cutoff, team Payment quản “refund eligibility” riêng, mỗi team dùng một giá trị.

**Chẩn đoán:** Cần xác lập owner miền và contract qua bounded context. Booking xác định **ý định hoàn** theo booking policy, Payment xác định khả năng/tiến trình xử lý với provider, không để hai team lén đưa cùng cutoff vào hai service.

### Tình huống P — Test chung nhưng source luật vẫn nhân đôi

**Quan sát:** Một bộ integration test gọi preview và command so kết quả, nhưng code vẫn có hai nhánh policy độc lập.

**Chẩn đoán:** Test giảm rủi ro nhưng không giảm coupling thay đổi. Có thể tiến tới một owner decision rồi vẫn giữ integration tests để bảo vệ đường đi.

### Tình huống Q — Một phương thức tổng hợp quá nhiều

**Quan sát:** CancelBookingManager chứa đầy đủ rule, gửi refund, render email, cập nhật BI.

**Chẩn đoán:** Có thể không còn nhiều nơi tính cutoff, nhưng tạo Divergent Change và Large Class. Tách decision/transition/orchestration/presentation theo lý do thay đổi.

### Tình huống R — Policy version không được lưu

**Quan sát:** Sau thay cutoff, audit một booking cũ không giải thích được vì sao được hoàn.

**Chẩn đoán:** Owner chung giúp giảm bản copy, nhưng **lưu quyết định và version tại thời điểm xử lý** mới hỗ trợ giải thích dữ liệu lịch sử. Xác định chính sách version trước khi migration.

## 20. Bài tập tự kiểm tra

### Bài 1 — Nhận diện thay đổi phân tán

Trong một PR đổi thời gian hủy miễn phí từ 24h sang 48h, developer phải sửa ba service khác nhau, mỗi service tự tính điều kiện hoàn tiền.

**Câu hỏi:** Đây có thể là code smell nào, và dấu hiệu nào mạnh hơn số file đổi?

**Gợi ý đáp án:** Ứng viên **Shotgun Surgery** vì **một luật nghiệp vụ có nhiều nguồn tự quyết định**. Bằng chứng mạnh là ba service thực hiện cùng điều kiện/amount và phải đổi đồng thời; không phải số file tự nó.

### Bài 2 — Phân biệt với Divergent Change

Một **BookingManager** phải sửa khi đổi luật hủy, template email, payment SDK, database transaction và analytics schema.

**Câu hỏi:** Có phải cùng vấn đề với Shotgun Surgery?

**Gợi ý đáp án:** Có thể là **Divergent Change/Large Class** vì một class có nhiều lý do thay đổi. Nếu luật hủy còn bị copy nhiều nơi, đồng thời có Shotgun Surgery. Tách trách nhiệm nhưng giữ một owner cho quyết định nghiệp vụ.

### Bài 3 — Tương đương ngữ nghĩa

~~~typescript
const a = start - now >= 86_400_000;
const b = now <= start - 24 * 60 * 60 * 1000;
~~~

**Câu hỏi:** Có phải cùng quy tắc không?

**Gợi ý đáp án:** Hai biểu thức tương đương số học với những input timestamp hợp lệ trong ví dụ, nhưng phải xác minh chúng phục vụ **cùng luật và cùng miền input**. Nếu một nơi xét reminder, nơi kia xét refund, không gom chỉ vì công thức giống.

### Bài 4 — Kiểm tra ranh giới

Buổi học bắt đầu 12:00 UTC. Học viên yêu cầu hủy đúng 12:00 UTC của ngày trước.

**Câu hỏi:** Theo hợp đồng 24h của bài, kết quả là gì?

**Gợi ý đáp án:** **ALLOWED, FULL**, nếu status CONFIRMED, vì còn đúng 24 giờ và điều kiện là **>=**. Test với **>** sẽ làm sai ranh giới.

### Bài 5 — Hủy muộn nhưng chưa bắt đầu

Học viên hủy 23 giờ 59 phút trước buổi học, booking CONFIRMED.

**Câu hỏi:** Có được hủy và được hoàn tiền không?

**Gợi ý đáp án:** Theo hợp đồng minh họa: **được hủy nhưng không hoàn tiền**; decision **ALLOWED, NONE, refundVnd=0**. Không suy ra chính sách thực tế của sản phẩm.

### Bài 6 — Tại đúng giờ bắt đầu

Booking vẫn CONFIRMED nhưng **nowEpochMs === startsAtEpochMs**.

**Câu hỏi:** Policy trả gì?

**Gợi ý đáp án:** **REJECTED, ALREADY_STARTED** vì điều kiện không cho hủy dùng **now >= startsAt**. Test chính xác dấu bằng ở ranh giới.

### Bài 7 — Cùng constant nhưng khác điều kiện

Preview và command cùng import **FULL_REFUND_CUTOFF_MS**; preview bỏ qua status, command kiểm tra status, email kiểm tra thêm ngày lịch địa phương.

**Câu hỏi:** Đã chữa được Shotgun Surgery chưa?

**Gợi ý đáp án:** Chưa. Chỉ gom literal, còn **ngữ nghĩa quyết định** phân tán. Cần policy trả decision chung; consumer chỉ dùng kết quả phù hợp.

### Bài 8 — Đặt owner cho trạng thái

CancellationPolicy trả **ALLOWED/FULL**, controller tự gán **booking.status = "CANCELLED"**.

**Câu hỏi:** Cần xem lại quyền sở hữu gì?

**Gợi ý đáp án:** Booking/domain operation có thể nên bảo vệ transition và invariant; policy sở hữu điều kiện hoàn tiền. Controller/application điều phối, không tự sửa representation của aggregate.

### Bài 9 — RefundWorker tính lại

Booking hủy đúng cutoff và có receipt FULL, nhưng worker chạy sau hai ngày, gọi policy với Date.now() nên nhận REJECTED.

**Câu hỏi:** Có nên sửa policy để cho worker tính lại không?

**Gợi ý đáp án:** Không. Worker nên xử lý **RefundIntent đã chốt và lưu bền vững**, không đánh giá một quyết định lịch sử ở thời điểm khác. Cần idempotency, reconciliation và trạng thái refund riêng.

### Bài 10 — Preview và command lệch ở cutoff

UI lấy preview lúc 11:59:59.999 còn đủ 24h; người dùng nhấn Hủy sau đó hai giây.

**Câu hỏi:** API có bắt buộc hoàn đầy đủ theo preview không?

**Gợi ý đáp án:** Không theo hợp đồng bài: command đánh giá lại tại thời điểm thực thi. Nếu sản phẩm cần khóa mức hoàn theo preview, phải có quote/token/version và thời hạn riêng.

### Bài 11 — Tách các lý do thay đổi

Một developer muốn đưa **formatEmail**, **requestRefund**, **saveBooking** vào CancellationPolicy để không còn nhiều file liên quan hủy.

**Câu hỏi:** Vì sao có thể gây hại?

**Gợi ý đáp án:** Các hành vi có lý do thay đổi riêng, tạo **God Object/Divergent Change**, thêm I/O và khó test. Chỉ gom quyết định miền; application/provider/presenter có hợp đồng riêng.

### Bài 12 — Chỉ số nào có ý nghĩa?

Trước refactor, muốn đổi cutoff phải sửa ba nơi quyết định. Sau refactor, sửa một policy và ba bộ test, một file translation.

**Câu hỏi:** Số file còn lớn có chứng minh thất bại không?

**Gợi ý đáp án:** Không. **Nguồn quyết định** chỉ còn một; test và translation thay có chủ đích. Đo logic bị lặp, lỗi lệch, blast radius thực và ranh giới dependency, không chỉ tổng file.

### Bài 13 — Hai chính sách cùng 24 giờ

Reminder trước buổi học 24h và miễn phí hủy trước 24h.

**Câu hỏi:** Có nên dùng chung một hằng **ONE_DAY_FOR_ALL_POLICIES**?

**Gợi ý đáp án:** Không nếu hai chính sách khác owner và lý do thay đổi. Trùng số không chứng minh cùng tri thức.

### Bài 14 — Dữ liệu lịch sử

Booking hủy ngày 1 dưới policy 24h; ngày 10 policy đổi 48h. Báo cáo ngày 11 tính lại eligibility của booking cũ từ policy mới.

**Câu hỏi:** Hệ quả và cách phòng?

**Gợi ý đáp án:** Báo cáo có thể giải thích sai quyết định lịch sử. Lưu **receipt/refund intent và policyId/version** tại lúc quyết định; báo cáo dùng dữ liệu đã chốt, không tự suy từ chính sách mới.

### Bài 15 — Tenant-specific policy

Campus A hủy miễn phí trước 24h; Campus B trước 48h.

**Câu hỏi:** Có nên copy service per-campus hay dùng mutable global?

**Gợi ý đáp án:** Cả hai có rủi ro. Có thể dùng **config/versioned policy theo campus** được chọn rõ scope; policy nhận input/context được xác thực. Đảm bảo booking nào áp dụng policy nào, không để các request ghi đè global.

### Bài 16 — Một khoản tiền nhiều loại currency

Một yêu cầu mới cho booking trả bằng USD và VND; logic cũ dùng **paidAmountVnd: number**.

**Câu hỏi:** Chỉ chuyển sang shared policy có đủ?

**Gợi ý đáp án:** Không. Cần xác nhận tiền tệ, quy tắc rounding, amount type và contract payment. Đây là **thay đổi miền** cần test riêng; không tự trộn vào structural refactor nếu chưa được yêu cầu.

### Bài 17 — Chênh giờ địa phương

Backend xét **24 giờ thực** theo epoch milliseconds, frontend xét **hết ngày hôm trước** ở giờ Việt Nam.

**Câu hỏi:** Vì sao không chỉ thay hằng số?

**Gợi ý đáp án:** Đây là **hai định nghĩa thời gian khác nhau**, không phải hai giá trị constant khác nhau. Chốt contract cùng chính sách, timezone và boundary; frontend dùng quyết định server.

### Bài 18 — Một PR đổi 20 file

PR sửa API response schema có version, SDK, docs, generated models, test và migration, nhưng chỉ một nơi tính refund.

**Câu hỏi:** Có đủ bằng chứng Shotgun Surgery không?

**Gợi ý đáp án:** Chưa. Nhiều tầng thay đổi vì một contract công khai có thể hợp lệ. Cần chứng minh có **nhiều nguồn tự thực thi cùng luật**.

### Bài 19 — Cùng rule trong hai repository

Mobile và backend cùng chứa hàm tính hủy đã copy; cả hai triển khai độc lập và không được release cùng lúc.

**Câu hỏi:** Những lựa chọn kiến trúc nào cần cân nhắc?

**Gợi ý đáp án:** Backend làm **source of truth** và trả decision DTO; nếu offline preview cần, dùng ước tính có version, thông báo sai lệch và server xác nhận cuối. Shared package có version không tự giải quyết clock và quyền.

### Bài 20 — “Một nơi tính” nhưng lỗi concurrency

Hai request cùng tải Booking CONFIRMED, cả hai gọi cùng policy, cả hai ghi refund intent.

**Câu hỏi:** Refactor đã đủ an toàn chưa?

**Gợi ý đáp án:** Chưa. Cần transaction hoặc optimistic locking, idempotency key ổn định, outbox và kiểm chứng trên backend thật. Một owner cho rule không tự đảm bảo chỉ thực thi một lần.

## 21. Mẫu chẩn đoán dùng trong code review

| Mục cần ghi | Câu hỏi và bằng chứng cụ thể |
| --- | --- |
| **Quy tắc đang xét** | Một câu mô tả duy nhất, có status/input/time/amount và ranh giới. |
| **Lý do thay đổi** | Chính sách nào đổi? Ai xác nhận? Có PR/incident minh chứng không? |
| **Nơi thực hiện quyết định** | Những hàm/controller/job/SQL/client nào tự tính cùng luật? |
| **Nơi chỉ dùng kết quả** | UI, email, report, worker nào chỉ cần decision/receipt? |
| **Dữ liệu và ownership** | Booking sở hữu field gì; policy sở hữu rule gì; integration sở hữu I/O gì? |
| **Trùng ngữ nghĩa hay trùng cú pháp?** | Có cùng pre/postcondition, policy owner, version và lý do đổi không? |
| **Biên thời gian** | Dùng epoch ms, timezone, >= hay >, now nguồn nào, cutoff nào? |
| **Tiền và trạng thái** | Amount/currency, rounding, CONFIRMED/CANCELLED, refund pending hay completed? |
| **Lựa chọn owner** | Entity, policy, module function, adapter, read projection hay versioned config? Vì sao? |
| **Kỹ thuật** | Extract Function/Move Method/Policy/Parameter Object/Adapter/Encapsulate Field? |
| **Không gom gì?** | Format UI, refund provider, persistence, authorization, analytics có lý do đổi khác? |
| **Caller cần migrate** | Backend, mobile, email, async jobs, public APIs, plugins, generated code và legacy clients. |
| **Expected test** | Đúng cutoff, sát cutoff, không cho hủy khi started/cancelled, amount/status. |
| **Rủi ro runtime** | Clock, stale preview, concurrency, idempotency, retry, outbox, partial failure. |
| **Tương thích/phiên bản** | Booking lịch sử dùng policy nào? Event/DTO/API có version không? |
| **Đo sau refactor** | Còn bao nhiêu nơi quyết định cùng luật; change impact và test còn lệch không? |

### 21.1. Checklist trước khi duyệt PR

- [ ] Đã diễn đạt **một quy tắc cụ thể** bằng trường hợp đầu vào/đầu ra, không chỉ nói “xóa duplicate”?
- [ ] Đã chứng minh các bản copy thuộc **cùng lý do thay đổi**, không chỉ cùng literal?
- [ ] Đã tìm những cách viết khác cú pháp của cùng điều kiện?
- [ ] Có **owner quyết định chính thức** và input/output theo contract rõ?
- [ ] Consumer cần hiển thị/thực thi không **tái tính lại** luật ở thời điểm khác?
- [ ] **Booking** vẫn tự bảo vệ chuyển trạng thái; policy không sửa dữ liệu nội bộ tùy tiện?
- [ ] UI/Email không làm việc thay backend ở quyết định tiền và quyền?
- [ ] RefundWorker dùng **intent đã chốt**, không tính lại với Date.now()?
- [ ] Test bao gồm **đúng cutoff**, sớm hơn, muộn hơn, already started và already cancelled?
- [ ] Test có **expected result độc lập**, không chỉ so code cũ với code mới?
- [ ] Đã giữ lỗi, time zone, amount/currency và status theo đặc tả?
- [ ] Đã phân biệt **decision/intent** với refund **đã hoàn thành**?
- [ ] Storage/transaction/outbox/idempotency đã được rà đúng phạm vi?
- [ ] Đã kiểm API/version, plugin, generated code và consumer ngoài repository?
- [ ] Không tạo **God Object**, global mutable context hay abstraction dự phòng không cần thiết?
- [ ] Có thể mô tả PR giả định đổi 24h → 48h mà không phải sửa nhiều nơi **tự tính** luật?

## 22. Ghi nhớ

- **Shotgun Surgery** là triệu chứng **một lý do thay đổi phải sửa nhiều nơi thực hiện cùng một quyết định**. Không có ngưỡng cứng về số file, dòng code hay import.
- **Gom dữ liệu và hành vi theo cùng một quy tắc** nghĩa là xác định chủ sở hữu, input có nghĩa, một phép quyết định được kiểm thử và contract ra rõ; không chỉ chuyển magic number vào một file constants.
- **Phân biệt quyết định với thực thi:** Policy xác định **được hủy và mức hoàn**, Booking giữ **trạng thái**, application/repository xử lý **transaction**, worker/payment thực thi **refund intent**, UI/email chỉ **trình bày kết quả**.
- **Đừng tính lại quyết định lịch sử** bằng trạng thái và đồng hồ hiện tại. Lưu receipt/intent, version policy và trạng thái thanh toán khi cần.
- **Giữ khác biệt có chủ đích:** reminder 24h không tự là cùng luật với hủy 24h; các loại booking, campus, tenant và quy định theo thời gian có thể cần policy variants.
- **Không chữa Shotgun Surgery bằng God Object.** Gom một nguồn tri thức nhưng giữ các trách nhiệm I/O, presentation và hạ tầng riêng để tránh Divergent Change/Large Class.
- **Test ranh giới có giá trị hơn chỉ số.** Đúng cutoff, sát cutoff, now >= startsAt, status CANCELLED và refundVnd phải có expected behavior độc lập từ yêu cầu.
- **Một policy chung không tự bảo đảm an toàn vận hành.** Clock, quyền, transaction, optimistic concurrency, idempotency và outbox cần thiết kế phù hợp.
- **Refactor theo chứng cứ:** dùng PR/co-change, call sites, bug lịch sử, test và phạm vi consumer để giảm nơi quyết định mà không làm hỏng hợp đồng hoặc tính đúng.

Khi một yêu cầu nhỏ buộc sửa nhiều file, đừng vội “gom hết vào một service”. Hãy hỏi: **“Những đoạn nào đang tái quyết định chính xác cùng một luật?”, “Dữ liệu và bất biến đó thuộc về ai?”, “Những nơi còn lại thực sự cần tự tính hay chỉ cần kết quả đã được chốt?”**. Câu trả lời dựa trên ngữ cảnh và test sẽ giúp giảm Shotgun Surgery mà vẫn giữ kiến trúc dễ hiểu, dễ thay đổi và an toàn trước các tác dụng phụ.
