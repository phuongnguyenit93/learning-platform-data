# Phân biệt sửa nhiều lớp do trách nhiệm phân tán với phối hợp hợp lý

**Shotgun Surgery** (thay đổi phân tán) là một code smell xuất hiện khi **một thay đổi nhỏ về cùng một quy tắc hoặc trách nhiệm** lại buộc lập trình viên sửa nhiều lớp, module hoặc phương thức nằm rải rác. Vấn đề không nằm ở việc một pull request (PR) thay đổi nhiều tệp, mà ở chỗ **một tri thức đáng lẽ có chủ sở hữu rõ ràng đã bị sao chép hoặc phân phối sai ranh giới**. Một nơi bị bỏ sót có thể tiếp tục thực hiện chính sách cũ.

Ngược lại, một tính năng hoàn chỉnh có thể **hợp lý** khi cần sửa API, application service, domain, persistence, màn hình và test cùng lúc. Các thành phần đó có **trách nhiệm khác nhau**: nhận yêu cầu, kiểm tra quyền, tính quyết định nghiệp vụ, cam kết dữ liệu, rồi hiển thị kết quả. Việc chúng cùng tham gia một tính năng không tự làm chúng trở thành Shotgun Surgery.

Trong chương **Thay đổi phân tán** thuộc học phần Code Smell, chúng ta sẽ xét **lý do thay đổi**, **bằng chứng từ nơi sửa mã**, **test**, và **ranh giới trách nhiệm** trước khi chọn Move Method, Extract Class, Extract Function, domain policy hoặc composition. Chủ đề liên hệ với Duplicate Code, Feature Envy, Long Method và Large Class: một quyết định nghiệp vụ nằm sai chỗ có thể tạo chuỗi sửa đổi lan rộng, nhưng gom tất cả vào một “God Class” để giảm số file lại tạo mùi mã mới.

Sau bài học, bạn có thể:

- Phân biệt **thay đổi một quy tắc ở nhiều nơi** với **thay đổi nhiều trách nhiệm hợp lệ của một use case**.
- Lập bản đồ **lý do thay đổi → module sở hữu → caller cần phối hợp** và tìm tri thức bị nhân bản.
- Dùng ví dụ TypeScript trước/sau để tập trung hóa chính sách tự hủy đơn mà không biến domain policy thành controller, repository hay UI.
- Bảo vệ kết quả, điều kiện biên, quyền kiểm tra cuối cùng và concurrency bằng characterization tests.
- Đọc lịch sử thay đổi, số nơi sửa, lỗi bị bỏ sót và độ lan truyền phụ thuộc như **tín hiệu**, không dùng số file trong PR làm phán quyết máy móc.

## 1. Shotgun Surgery không đồng nghĩa “một PR sửa nhiều file”

Giả sử sản phẩm quy định: người mua được **tự hủy đơn** khi đơn còn ở trạng thái `placed`, bộ phận fulfillment chưa khóa xử lý và thời gian từ lúc tạo đơn chưa quá 30 phút.

Sau này, sản phẩm tăng thời hạn tự hủy từ **30 phút lên 45 phút**. Ta tìm thấy ba vị trí:

```ts
// Ở phần trả thông tin chi tiết đơn:
const showCancelButton =
  order.status === "placed" &&
  !order.fulfillmentLocked &&
  nowMs - order.createdAtMs <= 30 * 60_000;

// Ở màn hình hỗ trợ khách hàng:
const canGuideSelfCancel =
  order.status === "placed" &&
  !order.fulfillmentLocked &&
  nowMs - order.createdAtMs <= 30 * 60_000;

// Ở application service thực hiện lệnh hủy:
const canExecuteSelfCancel =
  order.status === "placed" &&
  !order.fulfillmentLocked &&
  nowMs - order.createdAtMs <= 30 * 60_000;
```

Đây là **ứng viên mạnh** của Shotgun Surgery: cả ba nơi đang sao chép *một phép quyết định duy nhất*. Nếu chỉ sửa điều kiện của command mà quên response cho UI, nút hủy có thể bị ẩn dù server đã cho phép. Nếu chỉ sửa UI, màn hình có thể báo hủy được trong khi server từ chối. Việc tạo ba hàm mang tên đẹp không tự giải quyết nếu cả ba tiếp tục chứa ba bản chính sách.

Trái lại, nếu thay đổi yêu cầu thành “khi hủy thành công, phát một sự kiện để hoàn tồn kho”, việc phải sửa luồng điều phối, mô hình sự kiện, adapter tồn kho và test tích hợp có thể **hoàn toàn hợp lý**. Mỗi phần thực hiện một nhiệm vụ khác nhau; chúng không nhất thiết sao chép cùng quyết định hủy được hay không.

| Quan sát trong thay đổi | Câu hỏi quan trọng | Nhận định thận trọng |
| --- | --- | --- |
| Cùng mốc 30 phút xuất hiện ở ba service | Có cùng chính sách tự hủy không? | Ứng viên Shotgun Surgery/tri thức phân tán |
| API, application, domain và DB cùng được chỉnh | Có phải mỗi tầng đang thực hiện một trách nhiệm riêng? | Có thể là phối hợp hợp lý |
| Ba lớp đều sửa cùng `if` theo trạng thái đơn | Có bản sao của cùng một bất biến không? | Có thể cần chủ thể quy tắc chung |
| Một thay đổi schema đòi sửa mapper và migration | Đó có phải ranh giới biểu diễn dữ liệu khác nhau? | Không kết luận bằng số file |
| Một loại hủy dành cho khách, một loại dành cho vận hành | Hai nghiệp vụ có cùng hợp đồng và quyền không? | Không vội gộp chỉ vì cùng đọc `order.status` |
| Một PR thay nhiều test | Test đang bảo vệ các hợp đồng khác nhau hay sao chép implementation? | Nhiều test không tự là code smell |

**Từ khóa phân biệt:** một *lý do thay đổi* bị trải qua nhiều nơi là nguy cơ; nhiều *trách nhiệm khác nhau* cùng tham gia một thay đổi hoàn chỉnh là cách hệ thống vận hành.

## 2. Vì sao sửa nhiều lớp có thể vừa đúng vừa sai?

Một use case thường đi qua các ranh giới:

```text
UI
  -> API controller / request parser
    -> Application service (điều phối)
      -> Domain policy / aggregate (quy tắc)
      -> Repository (lưu + kiểm tra phiên bản)
      -> Outbox / event / integration (tác dụng phụ)
  <- Response / projection (thông tin cho người dùng)
```

Không lớp nào nên “làm tất cả” chỉ để giảm số điểm phải sửa. Chẳng hạn:

- **API/controller**: nhận mã đơn, kiểm tra shape của request, xác thực người dùng, chuyển lỗi có nghĩa thành mã HTTP.
- **Application service**: nạp đơn, lấy thời điểm kiểm tra từ clock có thẩm quyền, yêu cầu chính sách quyết định, phối hợp lưu có kiểm soát cạnh tranh.
- **Domain policy hoặc entity**: sở hữu điều kiện trạng thái, khóa fulfillment và thời hạn tự hủy.
- **Repository**: bảo đảm thay đổi bền vững, so sánh version/revision và phát hiện xung đột.
- **Projection/UI**: cho biết người dùng có thể yêu cầu tự hủy không; hiển thị kết quả server trả về.
- **Integration**: thông báo hoặc hoàn tài nguyên sau khi chuyển trạng thái thành công theo giao thức có độ tin cậy phù hợp.

Khi thời hạn từ 30 phút đổi thành 45 phút, **quy tắc** nên có một chủ sở hữu, còn API/UI có thể chỉ cần **hiển thị một quyết định đã được cung cấp**. Nhưng nếu nghiệp vụ mới yêu cầu thêm sự kiện hoàn tồn kho, chỉnh thêm adapter tồn kho là trách nhiệm mới, không nhất thiết là quy tắc bị phân tán.

### Cùng số file, khác bản chất

| Tình huống | Vị trí sửa | Đánh giá |
| --- | --- | --- |
| Đổi 30 phút thành 45 phút | Ba bản sao `if` ở controller, hỗ trợ và command | Tri thức bị lặp; nguy cơ Shotgun Surgery |
| Đổi 30 phút thành 45 phút | Một policy và các test/hiển thị tương ứng | Quy tắc tập trung; các nơi khác phối hợp |
| Thêm lý do từ chối hủy mới | Policy, API mapping, chuỗi dịch ở UI | Có thể hợp lý: quyết định, giao thức và trình bày có trách nhiệm riêng |
| Thay cấu trúc lưu đơn | Migration, repository, mapper, integration tests | Thay đổi qua ranh giới dữ liệu; không tự là smell |

Từ đó rút ra **hai chỉ số khác nhau**: (1) **số nơi cùng biết một chính sách**, và (2) **số tầng hợp lệ cần phối hợp để hoàn thành use case**. Trộn hai chỉ số sẽ khiến ta “chữa” Shotgun Surgery bằng cách dồn mọi thứ vào một lớp duy nhất.

## 3. Hợp đồng ví dụ: người mua tự hủy đơn trong 30 phút

Để giữ kết quả so sánh rõ ràng, ví dụ dùng các quy ước **riêng của bài**:

1. Mã đơn `id` không rỗng sau `trim()`. `revision` và các thời điểm theo **mili-giây** là số nguyên an toàn không âm.
2. `status` thuộc `"placed" | "packed" | "shipped" | "cancelled"`. Chỉ `placed` mới đủ điều kiện **tự hủy**.
3. `fulfillmentLocked === true` nghĩa là fulfillment đã khóa xử lý, nên từ chối tự hủy, kể cả khi status còn `placed`.
4. Người mua được tự hủy **đến hết đúng mốc 30 phút**, tức `0 <= nowMs - createdAtMs <= 30 * 60_000`. Sau mốc này dù 1 ms cũng bị từ chối.
5. Nếu thời điểm hoặc revision không hợp lệ, code ném lỗi rõ ràng thay vì coi dữ liệu sai là đơn hết hạn. `nowMs` sớm hơn `createdAtMs` được xem là input thời gian không hợp lệ.
6. Quyết định tự hủy có cấu trúc: được phép hoặc bị từ chối với lý do `STATUS_NOT_PLACED`, `FULFILLMENT_LOCKED` hay `WINDOW_EXPIRED`.
7. Lệnh hủy phải **kiểm tra lại tại server**. UI và công cụ hỗ trợ chỉ hiển thị một snapshot quyết định, không có quyền cam kết đơn đã hủy.
8. Khi đã được phép, repository chỉ cập nhật nếu `revision` còn đúng; một cập nhật cạnh tranh làm lệnh hủy báo conflict thay vì ghi đè lặng lẽ.

Đây **không** phải toàn bộ hợp đồng hoàn tiền, hậu cần hay pháp lý. Lệnh “hủy đơn” trong sản phẩm thật có thể phải xử lý đã thanh toán, hoàn tồn kho, shipment, notification và idempotency; các trách nhiệm ấy được phân tích riêng để không trộn với việc nhận diện chính sách phân tán.

### Các kiểu dữ liệu dùng xuyên suốt

```ts
type OrderStatus = "placed" | "packed" | "shipped" | "cancelled";
type CancellationReason =
  | "STATUS_NOT_PLACED"
  | "FULFILLMENT_LOCKED"
  | "WINDOW_EXPIRED";

type OrderSnapshot = Readonly<{
  id: string;
  status: OrderStatus;
  createdAtMs: number;
  fulfillmentLocked: boolean;
  revision: number;
}>;

type CancellationDecision =
  | Readonly<{ allowed: true; reason: null }>
  | Readonly<{ allowed: false; reason: CancellationReason }>;

const SELF_CANCEL_WINDOW_MS = 30 * 60_000;

function requireValidCancellationContext(
  order: OrderSnapshot,
  nowMs: number
): void {
  if (order.id.trim().length === 0) {
    throw new Error("EMPTY_ORDER_ID");
  }
  if (!Number.isSafeInteger(order.revision) || order.revision < 0) {
    throw new Error("INVALID_REVISION");
  }
  if (!Number.isSafeInteger(order.createdAtMs) ||
      order.createdAtMs < 0 ||
      !Number.isSafeInteger(nowMs) ||
      nowMs < order.createdAtMs) {
    throw new Error("INVALID_TIME");
  }
}

class CancellationRejected extends Error {
  constructor(readonly reason: CancellationReason) {
    super("CANCEL_NOT_ALLOWED:" + reason);
    this.name = "CancellationRejected";
  }
}
```

`OrderSnapshot` là dữ liệu đã được kiểm tra kiểu ở ranh giới nội bộ; nếu đến từ JSON, database cũ hoặc message không tin cậy, cần parser runtime xác thực shape, enum và những quan hệ dữ liệu phù hợp. `Readonly` của TypeScript không tự kiểm tra runtime, và cũng không thay thế version check khi nhiều request dùng các snapshot khác nhau.

## 4. Trước refactoring: ba vị trí lặp cùng một quyết định

Trong ví dụ, ba module độc lập đã tự viết lại phép kiểm tra. Để thấy rõ mùi mã, ta đặt chúng cạnh nhau; ở dự án thật chúng có thể nằm trong ba thư mục khác nhau.

### 4.1. Projection cho trang chi tiết đơn

```ts
function orderDetailsSelfCancelBefore(
  order: OrderSnapshot,
  nowMs: number
): CancellationDecision {
  requireValidCancellationContext(order, nowMs);

  if (order.status !== "placed") {
    return { allowed: false, reason: "STATUS_NOT_PLACED" };
  }
  if (order.fulfillmentLocked) {
    return { allowed: false, reason: "FULFILLMENT_LOCKED" };
  }
  if (nowMs - order.createdAtMs > 30 * 60_000) {
    return { allowed: false, reason: "WINDOW_EXPIRED" };
  }
  return { allowed: true, reason: null };
}
```

### 4.2. Công cụ hỗ trợ khách hàng

```ts
function supportSelfCancelPreviewBefore(
  order: OrderSnapshot,
  nowMs: number
): CancellationDecision {
  requireValidCancellationContext(order, nowMs);

  if (order.status !== "placed") {
    return { allowed: false, reason: "STATUS_NOT_PLACED" };
  }
  if (order.fulfillmentLocked) {
    return { allowed: false, reason: "FULFILLMENT_LOCKED" };
  }
  if (nowMs - order.createdAtMs > 30 * 60_000) {
    return { allowed: false, reason: "WINDOW_EXPIRED" };
  }
  return { allowed: true, reason: null };
}
```

### 4.3. Lệnh thực thi hủy ở application service

```ts
interface CancellationRepository {
  load(orderId: string): OrderSnapshot;
  cancelIfRevision(
    orderId: string,
    expectedRevision: number
  ): OrderSnapshot;
}

class CancelOrderBefore {
  constructor(private readonly repository: CancellationRepository) {}

  cancel(orderId: string, nowMs: number): OrderSnapshot {
    const order = this.repository.load(orderId);
    requireValidCancellationContext(order, nowMs);

    if (order.status !== "placed") {
      throw new CancellationRejected("STATUS_NOT_PLACED");
    }
    if (order.fulfillmentLocked) {
      throw new CancellationRejected("FULFILLMENT_LOCKED");
    }
    if (nowMs - order.createdAtMs > 30 * 60_000) {
      throw new CancellationRejected("WINDOW_EXPIRED");
    }

    return this.repository.cancelIfRevision(orderId, order.revision);
  }
}
```

**Chẩn đoán:** Lớp chi tiết đơn, công cụ hỗ trợ và lệnh hủy đang **cùng quyết định** điều kiện tự hủy. Chúng có đầu ra/side effect khác nhau, nhưng cùng chứa điều kiện `placed && !fulfillmentLocked && elapsed <= window`. Nếu một quy tắc đổi, ba nơi đều phải nhớ cập nhật. Đó chính là lý do thay đổi bị phân tán.

Đồng thời, chúng **không nên bị gộp nguyên thành một class**: projection là truy vấn cho UI, support preview là truy vấn cho nhân viên, còn command cần ghi DB có kiểm tra cạnh tranh. Cái cần tập trung là **phép quyết định**, không phải mọi workflow đang sử dụng nó.

### 4.4. Sự lệch quy tắc dễ xuất hiện thế nào?

Giả sử đội sản phẩm mở cửa sổ hủy đến 45 phút, nhưng chỉ một lập trình viên sửa `CancelOrderBefore`:

```ts
// Minh họa một thay đổi không nhất quán, KHÔNG phải mã đích.
const canCancelOnServer =
  nowMs - order.createdAtMs <= 45 * 60_000;

const showButtonOnUi =
  nowMs - order.createdAtMs <= 30 * 60_000;
```

Ở phút thứ 40, server có thể nhận lệnh hợp lệ nhưng UI vẫn ẩn nút; người dùng tưởng không thể hủy. Ngược lại, nếu UI được mở rộng trước server, nó hiển thị thao tác nhưng server từ chối. Cả hai là hậu quả của **hai nguồn sự thật** về cùng một rule.

Lưu ý rằng đoạn minh họa chỉ so sánh điều kiện thời gian để làm rõ sự lệch; điều kiện trạng thái và khóa fulfillment vẫn phải được kiểm tra. Ta không coi sự lặp tên biến là bằng chứng đủ: cần xác nhận những caller đó thực sự có **cùng quyền, cùng thời điểm và cùng định nghĩa tự hủy**.

## 5. Xác nhận ba nhánh có thật sự cùng một lý do thay đổi

Trước khi hợp nhất, hãy kiểm chứng **ngữ nghĩa**, không chỉ những dòng trông giống nhau.

| Câu hỏi kiểm tra | Trong ví dụ | Nếu câu trả lời khác |
| --- | --- | --- |
| Cả ba có đang xét **người mua tự hủy** không? | Có | Hủy cưỡng chế bởi quản trị có thể có chính sách khác |
| Cả ba dùng cùng trạng thái đơn? | `placed` | Một luồng hoàn tiền sau khi đã giao không phải tự hủy |
| Cùng mốc thời gian? | 30 phút từ `createdAtMs` | Mốc nhận thanh toán/đóng gói có thể khác |
| Cùng ý nghĩa khóa fulfillment? | `fulfillmentLocked` | Khóa kho/tạm giữ gian lận có thể cần logic khác |
| Kết quả giống nhau hay khác nhau? | Cùng quyết định, khác cách sử dụng | Khác tác dụng phụ là trách nhiệm từng tầng |
| Ai có quyền cuối cùng để hủy? | Server command với kiểm tra lại | UI chỉ biểu thị khả năng ở một snapshot |

Lịch sử issue có thể cho biết ba đường này **đã từng bị sửa cùng một bug** hay không. Ví dụ các lần sửa “cho phép hủy ở phút 30”, “không cho hủy sau khi kho khóa” và “cập nhật mã lý do từ chối” lặp lại trên cùng ba module là bằng chứng về nguyên nhân chung. Nhưng **một commit thay nhiều module không đủ** để kết luận: PR có thể chứa cả test và migration hoặc thay API theo yêu cầu.

### Khi bề ngoài giống nhau nhưng không nên gộp

Giả sử bộ phận hỗ trợ có thao tác **hủy cưỡng chế** sau khi đơn đã đóng gói, cần quyền riêng, ghi lý do và quy trình hoàn tiền. Cả hai màn hình đều đọc `order.status` và `createdAtMs`, nhưng **điều kiện, thẩm quyền và hậu quả** có thể khác. Gộp thành một `canCancel()` quá chung, thêm hàng chục boolean `isAdmin`, `force`, `ignoreDeadline` là dấu hiệu chính sách đã bị hợp nhất sai.

Có thể giữ `SelfCancellationPolicy` cho người mua và một `OperationalCancellationPolicy` riêng cho vận hành, với quy tắc rõ và test riêng. Việc hai policy cùng dùng một phép kiểm tra dữ liệu hợp lệ có thể cho phép chia sẻ **helper validation**, không đòi hợp nhất quyết định nghiệp vụ.

## 6. Sau refactoring: một nơi sở hữu chính sách tự hủy

Ta chuyển logic quyết định thuần vào `SelfCancellationPolicy`. Nó không biết HTTP, màn hình, repository, tài khoản đang đăng nhập hay cổng thanh toán. Những phần này vẫn thuộc các ranh giới khác.

```ts
class SelfCancellationPolicy {
  decide(
    order: OrderSnapshot,
    nowMs: number
  ): CancellationDecision {
    requireValidCancellationContext(order, nowMs);

    if (order.status !== "placed") {
      return { allowed: false, reason: "STATUS_NOT_PLACED" };
    }
    if (order.fulfillmentLocked) {
      return { allowed: false, reason: "FULFILLMENT_LOCKED" };
    }
    if (nowMs - order.createdAtMs > SELF_CANCEL_WINDOW_MS) {
      return { allowed: false, reason: "WINDOW_EXPIRED" };
    }
    return { allowed: true, reason: null };
  }
}
```

Ba consumer khác nhau giờ **dùng chung quyết định**, nhưng vẫn có trách nhiệm riêng:

```ts
class OrderDetailsProjectionAfter {
  constructor(private readonly policy: SelfCancellationPolicy) {}

  cancellationAvailability(
    order: OrderSnapshot,
    nowMs: number
  ): CancellationDecision {
    return this.policy.decide(order, nowMs);
  }
}

class CustomerSupportPreviewAfter {
  constructor(private readonly policy: SelfCancellationPolicy) {}

  selfServiceCancellation(
    order: OrderSnapshot,
    nowMs: number
  ): CancellationDecision {
    return this.policy.decide(order, nowMs);
  }
}

class CancelOrderAfter {
  constructor(
    private readonly repository: CancellationRepository,
    private readonly policy: SelfCancellationPolicy
  ) {}

  cancel(orderId: string, nowMs: number): OrderSnapshot {
    const order = this.repository.load(orderId);
    const decision = this.policy.decide(order, nowMs);
    if (!decision.allowed) {
      throw new CancellationRejected(decision.reason);
    }
    return this.repository.cancelIfRevision(orderId, order.revision);
  }
}
```

**Điều đã được tập trung:** ba nhánh `status`, `fulfillmentLocked` và cửa sổ 30 phút giờ chỉ nằm trong `SelfCancellationPolicy.decide`. Nếu chính sách đổi thành 45 phút với **cùng ý nghĩa nghiệp vụ**, một điểm có trách nhiệm về mốc thời gian được cập nhật, cùng test của policy và các tác động công khai có liên quan.

**Điều vẫn phân tán đúng chỗ:** lớp projection tạo dữ liệu hiển thị, công cụ hỗ trợ thể hiện lời tư vấn, command service điều phối ghi DB. Không nên chuyển `repository.cancelIfRevision` vào policy chỉ để “gộp hết vào một file”.

Từ góc nhìn kiến trúc, đây là **tập trung tri thức, không tập trung mọi trách nhiệm**. Nếu một lớp projection thực tế chỉ forward một method mà không thêm nhu cầu hiển thị hay API riêng, có thể bỏ lớp trung gian ấy trong triển khai; bài giữ nó để minh họa các consumer khác nhau có thể dùng cùng hợp đồng.

### Một sơ đồ phân biệt “một quy tắc” và “nhiều vai trò”

```mermaid
flowchart TB
    subgraph Before["Trước: cùng một rule bị sao chép"]
      B1["Order details: status/lock/30 phút"]
      B2["Support preview: status/lock/30 phút"]
      B3["Cancel command: status/lock/30 phút"]
    end
    subgraph After["Sau: các vai trò riêng, một policy"]
      A1["OrderDetailsProjection"]
      A2["CustomerSupportPreview"]
      A3["CancelOrderAfter"]
      P["SelfCancellationPolicy.decide"]
      R["CancellationRepository"]
      A1 --> P
      A2 --> P
      A3 --> P
      A3 --> R
    end
```

### Vì sao không chỉ thêm một hằng số dùng chung?

Nếu ba module cùng import `SELF_CANCEL_WINDOW_MS`, việc đổi mốc 30 thành 45 phút sẽ cần sửa ít nơi hơn, nhưng mỗi nơi vẫn **tự kiểm tra trạng thái, khóa fulfillment và thứ tự ưu tiên lý do từ chối**. Khi quy tắc mới thêm “không được tự hủy sau khi đã phát hành vận đơn”, các bản sao vẫn có nguy cơ lệch nhau.

Tập trung **quyết định hoàn chỉnh** ở đúng owner thường có giá trị hơn chỉ tập trung một con số. Tuy nhiên, nếu thực sự chỉ có một tham số cấu hình nhỏ và các nơi còn lại có hợp đồng khác nhau, không cần tạo một hierarchy policy quá phức tạp.

## 7. Repository và concurrency: phối hợp hợp lý không thay thế domain policy

Sau khi policy cho phép, command vẫn phải lưu trạng thái. Một lời gọi xem trước trên UI là kết quả **tại một thời điểm**; nó không có quyền giữ cho đơn luôn đủ điều kiện khi người dùng nhấn nút sau đó. Tương tự, giữa hai bước `load` và `cancelIfRevision`, một tác vụ kho có thể khóa đơn hoặc tăng revision.

Đây là lý do cần một repository có **compare-and-swap theo revision** hoặc cơ chế transaction/conditional update tương đương trong hệ thống thật.

### 7.1. Repository trong bộ nhớ cho ví dụ và test

```ts
class InMemoryCancellationRepository implements CancellationRepository {
  private readonly orders = new Map<string, OrderSnapshot>();

  constructor(initialOrders: ReadonlyArray<OrderSnapshot>) {
    for (const order of initialOrders) {
      this.orders.set(order.id, { ...order });
    }
  }

  load(orderId: string): OrderSnapshot {
    const order = this.orders.get(orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");
    return { ...order };
  }

  cancelIfRevision(
    orderId: string,
    expectedRevision: number
  ): OrderSnapshot {
    const current = this.orders.get(orderId);
    if (!current) throw new Error("ORDER_NOT_FOUND");
    if (
      current.revision !== expectedRevision ||
      current.status !== "placed" ||
      current.fulfillmentLocked
    ) {
      throw new Error("VERSION_CONFLICT");
    }
    if (current.revision === Number.MAX_SAFE_INTEGER) {
      throw new Error("REVISION_OVERFLOW");
    }

    const updated: OrderSnapshot = {
      ...current,
      status: "cancelled",
      revision: current.revision + 1,
    };
    this.orders.set(orderId, updated);
    return { ...updated };
  }
}
```

Trong repository thử nghiệm, `cancelIfRevision` kiểm tra đúng revision và trạng thái ở thời điểm ghi. Nếu request khác vừa thay đổi đơn kèm tăng revision, code trả `VERSION_CONFLICT` thay vì ghi đè. Điều này bảo vệ **lưu trữ**, không lặp lại quyết định **được tự hủy trong 30 phút**.

Trong SQL thực tế, có thể dùng conditional update tương tự:

```sql
UPDATE orders
SET status = 'cancelled', revision = revision + 1
WHERE id = :order_id
  AND revision = :expected_revision
  AND status = 'placed'
  AND fulfillment_locked = FALSE;
-- Phải xác nhận số dòng cập nhật: 0 nghĩa là không được commit.
```

Ví dụ SQL **không có điều kiện thời hạn ở DB**. Theo hợp đồng của bài, eligibility được đánh giá theo `nowMs` có thẩm quyền lúc command xử lý, và version check bảo vệ state không bị thay đổi giữa đọc và ghi. Nếu nghiệp vụ yêu cầu **chỉ được commit khi đồng hồ DB vẫn chưa qua hạn**, cần thêm điều kiện thời gian vào bước atomic update và làm rõ clock/transaction semantics. Hai cách định nghĩa thời điểm có thể cho kết quả khác ở sát ranh giới 30 phút; không được tự coi chúng tương đương.

### 7.2. Tại sao không đặt điều kiện 30 phút trong repository một lần nữa?

Nếu repository cũng hardcode `30 * 60_000` để “bảo vệ chắc hơn”, ta lại có **hai nguồn sự thật** về thời hạn: policy và SQL. Trong hệ thống yêu cầu bảo vệ deadline ở điểm commit, có thể thiết kế policy sinh **điều kiện/giá trị deadline** hoặc dùng một hợp đồng chung được tham số hóa ở repository, thay vì copy công thức. Việc đưa điều kiện nào vào DB phải được kiểm chứng theo isolation, clock và tính nguyên tử thực tế.

Ngược lại, repository kiểm tra `expectedRevision`, `status = placed` và `fulfillmentLocked = false` không có nghĩa nó “cướp” quy tắc domain. Các điều kiện này có thể là **hàng rào an toàn của bước ghi** để không hủy đơn đã đổi trạng thái. Chúng phục vụ trách nhiệm nhất quán dữ liệu, khác với nơi quyết định lý do nghiệp vụ trả cho người dùng.

### 7.3. Clock thuộc application boundary

Ví dụ `CancelOrderAfter.cancel(orderId, nowMs)` nhận thời gian trực tiếp **để dễ test**. Trong ứng dụng thật, không nên coi `nowMs` do browser gửi là nguồn thời gian có thẩm quyền. Application service nên lấy thời gian từ clock do hệ thống tin cậy cung cấp, rồi dùng nhất quán cho một lần quyết định.

```ts
interface Clock {
  nowMs(): number;
}

class CancelOrderUseCase {
  constructor(
    private readonly command: CancelOrderAfter,
    private readonly clock: Clock
  ) {}

  cancel(orderId: string): OrderSnapshot {
    return this.command.cancel(orderId, this.clock.nowMs());
  }
}
```

Chức năng này chỉ điều phối **nguồn thời gian** và command, không lặp lại chính sách. Nếu `CancelOrderUseCase` chỉ tồn tại để chuyển tiếp mà không có nhu cầu injection/clock API riêng trong sản phẩm, có thể gộp việc lấy clock vào application service; không cần giữ một *Middle Man* mới.

## 8. Frontend, API và support: phối hợp qua hợp đồng thay vì sao chép rule

Sau khi tập trung rule tại server, frontend không cần tự viết lại `now - createdAt <= 30 phút` để quyết định **có được hủy thật hay không**. Response chi tiết đơn có thể cung cấp một snapshot:

```ts
type CancellationAvailabilityResponse = Readonly<{
  canSelfCancel: boolean;
  reason: CancellationReason | null;
  evaluatedAtMs: number;
}>;

function toCancellationAvailabilityResponse(
  decision: CancellationDecision,
  evaluatedAtMs: number
): CancellationAvailabilityResponse {
  return {
    canSelfCancel: decision.allowed,
    reason: decision.reason,
    evaluatedAtMs,
  };
}
```

UI có thể hiển thị nút dựa trên `canSelfCancel` và giải thích bằng `reason`, còn công cụ hỗ trợ có thể hiển thị lời nhắc tương ứng. Hai màn hình vẫn có **quy tắc hiển thị** khác nhau, nhưng không sở hữu lại thời hạn hoặc điều kiện domain.

**Cần phân biệt snapshot và quyết định cuối:** response được tính ở `evaluatedAtMs`. Khi người dùng nhấn “Hủy” sau đó, thời gian có thể đã hết hoặc fulfillment vừa khóa. Server vẫn phải nạp state mới và chạy policy trước khi ghi. UI có thể hết hạn thông tin, nhưng **không được điều khiển quyền hủy cuối cùng**.

Một API thực tế cần bảo vệ quyền theo người dùng: chỉ chủ đơn hoặc actor có quyền được gọi route tự hủy. Quy tắc “ai được phép yêu cầu” thuộc authorization boundary, không đồng nghĩa “đơn hiện đủ điều kiện theo trạng thái/thời gian”. Đừng thêm `isAdmin` vào `SelfCancellationPolicy` để lẫn hai trách nhiệm.

### Thêm lý do từ chối mới có thể vẫn sửa nhiều tầng — và không phải smell

Nếu domain thêm reason `PAYMENT_REVERSAL_PENDING`, cần:

1. Bổ sung điều kiện mới ở policy/domain owner.
2. Mở rộng kiểu/giao thức response hoặc mapping error.
3. Thêm bản dịch, icon/trạng thái hiển thị phù hợp ở UI.
4. Bổ sung test cho quyết định, API contract và trình bày.

Đây là **những biểu diễn và trách nhiệm khác nhau của một use case**. Dấu hiệu Shotgun Surgery chỉ xuất hiện nếu **cùng phép kiểm tra `paymentReversalPending`** bị viết lại trong từng tầng thay vì domain quyết định và các tầng khác sử dụng reason.

Vì vậy, câu hỏi không phải “PR có sửa mấy file?” mà là “**điều kiện nghiệp vụ nằm ở bao nhiêu nơi** và **mỗi nơi có lý do chính đáng để thay đổi không?**”.

## 9. Phối hợp hợp lý: thay đổi một use case có thể đi qua nhiều lớp

Giả sử sản phẩm bổ sung yêu cầu **khi hủy thành công, cần giải phóng hàng đã giữ và gửi email thông báo**. Những việc sau không đồng nghĩa sao chép cùng chính sách:

| Thành phần | Thay đổi hợp lý | Vì sao không tự là Shotgun Surgery |
| --- | --- | --- |
| `SelfCancellationPolicy` | Giữ nguyên hoặc điều chỉnh điều kiện tự hủy nếu nghiệp vụ yêu cầu | Chịu trách nhiệm tính hợp lệ, không gửi email |
| `CancelOrderAfter`/application | Phối hợp lệnh hủy, bước commit và lịch phát sự kiện | Điều phối workflow và tác dụng phụ |
| `CancellationRepository` | Lưu trạng thái mới và revision an toàn | Chịu trách nhiệm dữ liệu bền vững |
| `OrderCancelled` event schema | Chứa ID, thời điểm, version phù hợp với consumer | Là hợp đồng truyền sự kiện |
| Inventory consumer | Giải phóng reservation theo sự kiện đã cam kết | Chịu trách nhiệm tồn kho |
| Notification consumer | Thông báo kết quả đến người mua | Chịu trách nhiệm kênh thông báo |
| API/UI | Hiển thị trạng thái “đã hủy” và thông tin phù hợp | Giao tiếp kết quả với người dùng |

**Các quyết định này khác nhau.** `SelfCancellationPolicy` không cần biết email template; notification consumer không nên tự kiểm tra lại điều kiện “còn trong 30 phút” để quyết định có công nhận sự kiện `OrderCancelled` hay không. Nó chỉ xử lý một sự kiện đã được domain/application phát ra theo hợp đồng tin cậy.

Một luồng khái niệm:

```mermaid
sequenceDiagram
    actor U as Người mua
    participant API as API / Auth
    participant APP as Cancel Application
    participant P as SelfCancellationPolicy
    participant DB as Repository / DB
    participant OB as Outbox / Event
    participant INV as Inventory Consumer
    participant MSG as Notification Consumer
    U->>API: Yêu cầu hủy đơn
    API->>APP: Actor hợp lệ + orderId
    APP->>DB: Nạp snapshot/revision
    DB-->>APP: Đơn hiện tại
    APP->>P: decide(order, now)
    P-->>APP: Decision
    alt Không đủ điều kiện
        APP-->>API: Lý do từ chối
    else Đủ điều kiện
        APP->>DB: Conditional update/commit
        DB-->>APP: Kết quả commit
        APP-->>API: Đã hủy hoặc conflict
        Note over DB,OB: Sự kiện đáng tin cậy gắn với commit theo thiết kế thực tế
        OB-->>INV: OrderCancelled
        OB-->>MSG: OrderCancelled
    end
```

Sơ đồ **không khẳng định** mọi hệ thống có sẵn transactional outbox hay đảm bảo thứ tự sự kiện. Đó là một cơ chế thường cần cân nhắc nếu muốn tránh “DB cập nhật thành công nhưng message bị mất”. Ngoài ra còn phải xử lý idempotency và retry của consumer. Trong một hệ thống rất nhỏ, có thể chọn workflow đơn giản hơn tùy yêu cầu độ tin cậy.

### Những phép kiểm chứng giúp tránh gộp sai trách nhiệm

- **Domain policy** có cần import SDK gửi email hoặc truy cập DB không? Nếu có, nên xem lại ranh giới.
- **Notification** có cần đọc điều kiện thời hạn tự hủy để xử lý một event hủy đã cam kết không? Nếu có, có thể đang lặp quy tắc hoặc hiểu sai giao thức.
- **Repository** có phải nhận diện tất cả lý do từ chối và viết text cho UI không? Nếu có, dữ liệu bền vững và trình bày có thể bị trộn.
- **Frontend** có đang tự khẳng định đơn đã bị hủy trước khi có phản hồi ghi thành công không? Nếu có, có thể là bug UX/consistency cần test, không đơn thuần Shotgun Surgery.

Các ranh giới hợp lệ làm số lớp tăng nhưng **giảm lý do thay đổi trên mỗi lớp** và ngăn một thay đổi trong UI kéo theo chỉnh công thức nghiệp vụ.

## 10. Ai nên sở hữu quy tắc: entity, policy hay một hàm thuần?

Với ví dụ, `SelfCancellationPolicy` là nơi duy nhất quyết định điều kiện tự hủy. Nhưng **tên lớp không bắt buộc**; các lựa chọn khác có thể đúng tùy mô hình:

### 10.1. Method của aggregate khi quy tắc nội tại hoàn toàn thuộc đơn

Nếu `Order` là aggregate giàu hành vi và nắm toàn bộ status, lock và thời điểm tạo, một method như `order.selfCancellationDecision(nowMs)` có thể là nơi thích hợp. Bởi vì quyết định dựa trên **bất biến của chính Order**, method đó giúp caller không phải đọc field rồi tự tính.

Khi đó phải bảo đảm command ở tầng ứng dụng không **tự dựng lại** điều kiện ấy. Aggregate hoặc entity có thể kiểm tra chuyển trạng thái, còn repository bảo vệ ghi bền vững với concurrency.

### 10.2. Domain policy khi điều kiện thay đổi độc lập hoặc dùng nhiều ngữ cảnh

`SelfCancellationPolicy` phù hợp nếu thời hạn, quyền tự hủy theo kênh hoặc ngoại lệ thuộc một chính sách cần test/phiên bản riêng, hoặc được nhiều use case sử dụng như ở bài. Lớp policy nên **thuần**, nhận những dữ liệu cần thiết, trả quyết định có nghĩa và không gọi I/O.

Nếu policy hiện chỉ có một predicate ngắn, một hàm module `decideSelfCancellation(order, nowMs)` cũng có thể đủ. Không cần tạo interface, factory, strategy và subclass cho mỗi `OrderStatus` chỉ để xóa một `if`.

### 10.3. Application service khi đó là phối hợp, không phải quy tắc nội tại

Ứng dụng có thể chịu trách nhiệm xác thực actor, lấy clock, nạp đơn, gọi policy, commit và phát sự kiện. Nhưng để application tự biết chi tiết “`placed`, không khóa, chưa quá 30 phút” ở nhiều method khác nhau thì lại có nguy cơ Shotgun Surgery.

Nếu một application service **duy nhất** chứa logic rất đơn giản và không có consumer khác, tách policy riêng có thể chưa đáng. Chỉ khi thấy nhu cầu cùng quy tắc ở nhiều nơi, giá trị bảo trì hoặc test của việc tách mới rõ hơn. Không nên tạo abstraction chỉ vì mọi predicate đều “phải là class domain”.

### 10.4. Không trộn chính sách của actor khác nhau

| Use case | Ai yêu cầu? | Điều kiện/nguồn quyết định | Có nên gộp vào một boolean `canCancel`? |
| --- | --- | --- | --- |
| Người mua tự hủy | Chủ đơn đã xác thực | Trạng thái, khóa fulfillment, thời hạn | Có owner riêng: `SelfCancellationPolicy` |
| Nhân viên cưỡng chế hủy | Người có quyền vận hành | Quyền, lý do, trạng thái, hậu quả tồn kho/hoàn tiền | Không gộp máy móc |
| Hệ thống tự đóng đơn hết hạn | Job nền | Hạn thanh toán, trạng thái, version | Là policy khác |
| Nhà vận chuyển báo giao thất bại | Provider adapter + application | Giao thức vận chuyển và state transition | Không xem là “tự hủy” |

Hai use case có thể cùng kiểm tra `order.status` nhưng **không đồng nghĩa cùng chính sách**. Gộp chúng thành một hàm nhận các cờ `skipWindow`, `ignoreLock`, `forceAdmin` có thể gây lỗi quyền rất khó phát hiện. Chia theo **lý do thay đổi** chứ không theo việc câu lệnh `if` trông giống.

## 11. Characterization tests: trước và sau phải thống nhất quyết định

Trước khi xóa ba bản điều kiện, hãy ghi **hợp đồng kết quả** cho các ranh giới. Ví dụ Vitest dưới chạy cùng bộ ca cho ba truy vấn trước refactor và hai projection sau refactor, với các kỳ vọng độc lập từ đặc tả:

```ts
import { describe, expect, it } from "vitest";

const CREATED_AT_MS = 1_000_000;
const AT_DEADLINE_MS = CREATED_AT_MS + 30 * 60_000;

const eligible: OrderSnapshot = {
  id: "order-21",
  status: "placed",
  createdAtMs: CREATED_AT_MS,
  fulfillmentLocked: false,
  revision: 4,
};

const policy = new SelfCancellationPolicy();
const details = new OrderDetailsProjectionAfter(policy);
const support = new CustomerSupportPreviewAfter(policy);

type EligibilityVariant = Readonly<{
  name: string;
  decide(order: OrderSnapshot, nowMs: number): CancellationDecision;
}>;

const eligibilityVariants: EligibilityVariant[] = [
  { name: "trước: trang đơn", decide: orderDetailsSelfCancelBefore },
  { name: "trước: support", decide: supportSelfCancelPreviewBefore },
  { name: "sau: domain policy", decide: (order, t) => policy.decide(order, t) },
  {
    name: "sau: projection",
    decide: (order, t) => details.cancellationAvailability(order, t),
  },
  {
    name: "sau: support",
    decide: (order, t) => support.selfServiceCancellation(order, t),
  },
];

const cases: Array<{
  name: string;
  order: OrderSnapshot;
  nowMs: number;
  expected: CancellationDecision;
}> = [
  {
    name: "từ lúc vừa tạo đơn",
    order: eligible,
    nowMs: CREATED_AT_MS,
    expected: { allowed: true, reason: null },
  },
  {
    name: "đúng phút 30 vẫn được tự hủy",
    order: eligible,
    nowMs: AT_DEADLINE_MS,
    expected: { allowed: true, reason: null },
  },
  {
    name: "trễ một mili-giây",
    order: eligible,
    nowMs: AT_DEADLINE_MS + 1,
    expected: { allowed: false, reason: "WINDOW_EXPIRED" },
  },
  {
    name: "đã đóng gói",
    order: { ...eligible, status: "packed" },
    nowMs: CREATED_AT_MS + 1,
    expected: { allowed: false, reason: "STATUS_NOT_PLACED" },
  },
  {
    name: "đã giao",
    order: { ...eligible, status: "shipped" },
    nowMs: CREATED_AT_MS + 1,
    expected: { allowed: false, reason: "STATUS_NOT_PLACED" },
  },
  {
    name: "đã hủy",
    order: { ...eligible, status: "cancelled" },
    nowMs: CREATED_AT_MS + 1,
    expected: { allowed: false, reason: "STATUS_NOT_PLACED" },
  },
  {
    name: "fulfillment khóa ngay sau tạo",
    order: { ...eligible, fulfillmentLocked: true },
    nowMs: CREATED_AT_MS + 1,
    expected: { allowed: false, reason: "FULFILLMENT_LOCKED" },
  },
  {
    name: "trạng thái được ưu tiên trước khóa",
    order: {
      ...eligible,
      status: "packed",
      fulfillmentLocked: true,
    },
    nowMs: AT_DEADLINE_MS + 1,
    expected: { allowed: false, reason: "STATUS_NOT_PLACED" },
  },
];

for (const variant of eligibilityVariants) {
  describe(variant.name, () => {
    for (const testCase of cases) {
      it(testCase.name, () => {
        expect(
          variant.decide(testCase.order, testCase.nowMs)
        ).toEqual(testCase.expected);
      });
    }

    it("từ chối đồng hồ sớm hơn thời điểm tạo", () => {
      expect(() => variant.decide(eligible, CREATED_AT_MS - 1))
        .toThrow("INVALID_TIME");
    });

    it("từ chối thời gian không hợp lệ", () => {
      for (const nowMs of [-1, 1.5, NaN, Infinity]) {
        expect(() => variant.decide(eligible, nowMs))
          .toThrow("INVALID_TIME");
      }
    });

    it("từ chối revision không hợp lệ", () => {
      expect(() => variant.decide(
        { ...eligible, revision: -1 },
        CREATED_AT_MS
      )).toThrow("INVALID_REVISION");
    });
  });
}
```

Các kỳ vọng đã ghi rõ **mốc chính xác**: đúng 30 phút được, cộng một mili-giây thì hết hạn. Điều này tránh một refactoring vô tình đổi từ `<=` sang `<` mà chỉ test ca thường vẫn xanh.

### Bộ test chứng minh đúng phạm vi nào?

- **Chứng minh tại cấp hàm:** ba consumer trước/sau cho cùng quyết định và lý do với những snapshot đã nêu.
- **Chưa chứng minh tại cấp hệ thống:** request được xác thực đúng, revision được bảo vệ khi nhiều process xử lý, UI không cache sai, repository lưu đúng hay event được gửi tin cậy.
- **Chưa chứng minh nhu cầu refactor:** các test cho thấy hành vi có thể được bảo toàn; bằng chứng **chính sách bị phân tán** còn đến từ việc ba hàm trước cùng sở hữu logic và lịch sử sửa đổi.

Nếu sau này chính sách đổi thành 45 phút, test sẽ cần cập nhật đặc tả mới. Tránh dùng việc “chạy test cũ phải xanh” để cản trở một thay đổi nghiệp vụ có chủ đích. Hãy tách **refactor giữ hành vi hiện tại** và **thay đổi thời hạn hủy** thành những bước có thể kiểm chứng riêng.

## 12. Kiểm thử command và repository: việc cần sửa ở nhiều tầng không phải lỗi

Policy thuần chỉ trả quyết định, trong khi command cần hủy đúng đơn và ghi đúng phiên bản. Vì vậy cần test command riêng, không cho rằng **đã có test policy thì không cần test ứng dụng/repository**.

### 12.1. Contract test chung cho hai command

```ts
type CommandVariant = Readonly<{
  name: string;
  create(repository: CancellationRepository): {
    cancel(orderId: string, nowMs: number): OrderSnapshot;
  };
}>;

const commandVariants: CommandVariant[] = [
  {
    name: "trước: điều kiện ở command",
    create: (repo) => new CancelOrderBefore(repo),
  },
  {
    name: "sau: command dùng domain policy",
    create: (repo) => new CancelOrderAfter(repo, new SelfCancellationPolicy()),
  },
];

for (const variant of commandVariants) {
  describe(variant.name, () => {
    it("hủy thành công và tăng revision đúng một lần", () => {
      const repo = new InMemoryCancellationRepository([eligible]);
      const result = variant.create(repo).cancel(
        eligible.id,
        AT_DEADLINE_MS
      );

      expect(result).toEqual({
        ...eligible,
        status: "cancelled",
        revision: 5,
      });
      expect(repo.load(eligible.id)).toEqual(result);
    });

    it("đã hết thời hạn thì không thay đổi trạng thái", () => {
      const repo = new InMemoryCancellationRepository([eligible]);
      expect(() => variant.create(repo).cancel(
        eligible.id,
        AT_DEADLINE_MS + 1
      )).toThrow("CANCEL_NOT_ALLOWED:WINDOW_EXPIRED");

      expect(repo.load(eligible.id)).toEqual(eligible);
    });

    it("bị khóa fulfillment thì không ghi", () => {
      const locked = { ...eligible, fulfillmentLocked: true };
      const repo = new InMemoryCancellationRepository([locked]);
      expect(() => variant.create(repo).cancel(
        locked.id,
        CREATED_AT_MS + 1
      )).toThrow("CANCEL_NOT_ALLOWED:FULFILLMENT_LOCKED");
      expect(repo.load(locked.id)).toEqual(locked);
    });

    it("đã đóng gói thì không được hủy", () => {
      const packed: OrderSnapshot = { ...eligible, status: "packed" };
      const repo = new InMemoryCancellationRepository([packed]);
      expect(() => variant.create(repo).cancel(
        packed.id,
        CREATED_AT_MS + 1
      )).toThrow("CANCEL_NOT_ALLOWED:STATUS_NOT_PLACED");
      expect(repo.load(packed.id)).toEqual(packed);
    });

    it("không hủy lại một đơn đã hủy thành công", () => {
      const repo = new InMemoryCancellationRepository([eligible]);
      const service = variant.create(repo);
      service.cancel(eligible.id, CREATED_AT_MS + 1);
      expect(() => service.cancel(
        eligible.id,
        CREATED_AT_MS + 2
      )).toThrow("CANCEL_NOT_ALLOWED:STATUS_NOT_PLACED");
      expect(repo.load(eligible.id).revision).toBe(5);
    });

    it("mã đơn không tồn tại báo lỗi rõ ràng", () => {
      const repo = new InMemoryCancellationRepository([]);
      expect(() => variant.create(repo).cancel(
        "missing",
        CREATED_AT_MS
      )).toThrow("ORDER_NOT_FOUND");
    });
  });
}
```

Các ca này bảo vệ điều quan trọng mà test predicate thuần không kiểm tra: **không ghi trạng thái khi bị từ chối**, tăng revision một lần khi thành công, và không thực hiện lệnh hủy thứ hai trên đơn đã hủy trong cùng repository.

### 12.2. UI được phép hiển thị thông tin cũ, server không được tin thông tin cũ

```ts
it("UI có thể hiển thị 'được hủy' rồi command đến sau hạn", () => {
  const repo = new InMemoryCancellationRepository([eligible]);
  const policy = new SelfCancellationPolicy();
  const projection = new OrderDetailsProjectionAfter(policy);

  expect(projection.cancellationAvailability(
    repo.load(eligible.id),
    CREATED_AT_MS + 10 * 60_000
  )).toEqual({ allowed: true, reason: null });

  const service = new CancelOrderAfter(repo, policy);
  expect(() => service.cancel(
    eligible.id,
    AT_DEADLINE_MS + 1
  )).toThrow("CANCEL_NOT_ALLOWED:WINDOW_EXPIRED");

  expect(repo.load(eligible.id).status).toBe("placed");
});
```

Kết quả ở màn hình và kết quả command **không cần giống nhau qua mọi thời điểm**: chúng là hai phép đánh giá tại hai snapshot thời gian khác nhau. Điều cần giống nhau là **cùng chính sách** được dùng ở mỗi thời điểm. Đây là ví dụ quan trọng để không biến yêu cầu “tránh Shotgun Surgery” thành “cấm hai tầng trả kết quả khác nhau trong mọi hoàn cảnh”.

### 12.3. Kiểm chứng version conflict khi có cập nhật xen vào

```ts
it("không ghi đè một lần hủy khác đã tăng revision", () => {
  const underlying = new InMemoryCancellationRepository([eligible]);

  const racingRepository: CancellationRepository = {
    load(orderId) {
      const stale = underlying.load(orderId);
      // Mô phỏng actor khác commit sau khi request hiện tại đã đọc.
      underlying.cancelIfRevision(orderId, stale.revision);
      return stale;
    },
    cancelIfRevision(orderId, expectedRevision) {
      return underlying.cancelIfRevision(orderId, expectedRevision);
    },
  };

  const service = new CancelOrderAfter(
    racingRepository,
    new SelfCancellationPolicy()
  );

  expect(() => service.cancel(
    eligible.id,
    CREATED_AT_MS + 1
  )).toThrow("VERSION_CONFLICT");
  expect(underlying.load(eligible.id)).toMatchObject({
    status: "cancelled",
    revision: 5,
  });
});
```

Ở đây repository giả lập một actor khác commit giữa `load` và `cancelIfRevision`. Policy vẫn cho phép theo snapshot cũ, nhưng **bước ghi** phát hiện version không còn đúng. Đây không phải lý do viết lại toàn bộ policy trong repository. Một hệ thống database thật cần kiểm chứng tính nguyên tử của conditional update, isolation level và các đường ghi khác có tăng revision nhất quán không.

### 12.4. Phân biệt test domain, test integration và test quyền

| Loại test | Câu hỏi được trả lời | Không chứng minh được |
| --- | --- | --- |
| Unit test policy | Đúng trạng thái, khóa, thời hạn, lý do? | DB có commit nguyên tử không? |
| Unit test command bằng fake repo | Command từ chối/ghi đúng luồng? | Nhiều process dùng DB thật có race không? |
| Integration test repository | `UPDATE WHERE revision = ...` có bảo vệ xung đột thật? | Actor có được quyền yêu cầu hủy? |
| API/authorization test | Chủ đơn/nhân viên được phép gọi đúng route? | Quyết định domain có đúng mọi mốc thời gian? |
| Contract test UI | Client hiển thị response lý do đúng? | Tại lúc nhấn nút đơn vẫn đủ điều kiện? |
| End-to-end/outbox test | Ghi trạng thái và event đáng tin trong cấu hình thực tế? | Mọi sự cố mạng và provider hiếm đã được xử lý? |

Việc **cần nhiều loại test** là phối hợp hợp lý. Không xóa test ở nhiều tầng chỉ để một quy tắc được “kiểm tra một lần”; test ở mỗi tầng đang bảo vệ **hợp đồng riêng**.

## 13. Đo sự phân tán bằng bằng chứng, không bằng số file

Để đánh giá Shotgun Surgery ở một codebase đang phát triển, có thể lập **change-impact matrix**: mỗi hàng là một *lý do thay đổi*, mỗi cột là trách nhiệm hoặc module bị ảnh hưởng. Chỉ ghi khi có bằng chứng từ issue, PR, incident hoặc yêu cầu sản phẩm.

### Ma trận thay đổi minh họa

| Lý do thay đổi | Policy | Projection/UI | Command | Repository | Integration | Nhận định |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| Đổi 30 phút thành 45 phút khi rule bị copy | Ba bản điều kiện ở ba tầng | Sửa điều kiện | Sửa điều kiện | — | — | Một quyết định bị lặp |
| Đổi 30 phút thành 45 phút sau refactor | Sửa một nơi | Dùng kết quả, chỉ đổi text nếu cần | Dùng policy | — | — | Tập trung rule |
| Thêm cột `revision` và CAS cho mọi cập nhật | Không nhất thiết | — | Truyền version | Migration + conditional update | Test concurrency | Các tầng có trách nhiệm khác |
| Thêm event `OrderCancelled` đáng tin | Không nhất thiết | Hiển thị trạng thái | Điều phối commit | Outbox/transaction | Consumer tồn kho/email | Phối hợp use case hợp lệ |
| Hỗ trợ admin forced-cancel | Policy riêng | Màn hình quyền admin | Command riêng/branch rõ | Conditional update | Audit/hoàn tiền | Chính sách actor khác nhau |

Bảng là **ví dụ phân tích**, không phải số đo thực của một repository cụ thể. Từ ma trận, ta muốn giảm **số nơi định nghĩa một chính sách**, không tìm cách làm mọi hàng chỉ có một cột được sửa.

### Những tín hiệu có thể ưu tiên khảo sát

1. **Change dispersion:** cùng lý do nhỏ xuất hiện trong nhiều commit và nhiều module; một rule phải sửa ở các lớp không có trách nhiệm sở hữu nó.
2. **Semantic duplication:** những predicate/công thức giống nhau về *ý nghĩa* xuất hiện nhiều nơi, dù cách viết khác nhau.
3. **Bỏ sót case:** lỗi “UI cho phép nhưng server không”, “support dùng ngưỡng cũ”, “batch worker không xử lý trạng thái mới”.
4. **Coupling khó giải thích:** đổi trường nội bộ của Order phải sửa nhiều caller chỉ vì họ đọc sâu cấu trúc.
5. **Độ khó test:** muốn test một rule phải khởi tạo nhiều adapter, DB và HTTP controller vì nó không có hàm quyết định độc lập.
6. **Owner mờ:** không ai biết ai phê duyệt thay đổi điều kiện; nhiều team mỗi bên giữ một bản cùng chính sách.

Những tín hiệu **không đủ** để kết luận riêng lẻ:

- PR chạm nhiều file hoặc có nhiều unit tests.
- Một thay đổi API phải sửa request DTO, schema và client.
- Nhiều tầng cùng xử lý một event nhưng mỗi tầng có hợp đồng khác nhau.
- Một enum mới khiến compiler báo thiếu case ở nhiều nơi — có thể là bảo vệ exhaustive **đúng chủ đích**.
- Một migration làm thay đổi nhiều query/mapper vì cấu trúc dữ liệu thật sự thay đổi.

### Phân biệt với các code smell liên quan

| Code smell | Điểm cần chú ý | Quan hệ với bài này |
| --- | --- | --- |
| **Shotgun Surgery** | Một lý do thay đổi, nhiều nơi sửa | Quy tắc tự hủy bị copy vào ba module |
| **Divergent Change** | Một lớp phải đổi vì nhiều lý do khác nhau | “God Checkout Service” vừa tính tiền, gửi mail, quản lý kho |
| **Duplicate Code** | Cùng logic/cú pháp lặp | Một nguyên nhân thường gây Shotgun Surgery |
| **Feature Envy** | Method tự làm việc dựa trên dữ liệu của object khác | Có thể khiến cùng bất biến của Order bị viết ở nhiều nơi |
| **Large Class** | Một lớp gánh quá nhiều trách nhiệm | Rủi ro khi chữa Shotgun Surgery bằng cách gom mọi workflow vào một lớp |
| **Message Chains** | Caller biết quá nhiều về đường truy cập | Đổi cấu trúc dữ liệu có thể gây sửa phân tán |

**Tương quan không phải đồng nhất.** Một đoạn logic được nhân bản có thể chưa từng thay đổi, nên chưa có bằng chứng chi phí Shotgun Surgery thực tế; một policy thay đổi thường xuyên có thể tạo sửa phân tán dù các bản sao khác cú pháp. Cần đọc ngữ cảnh nghiệp vụ và lịch sử thay đổi.

### Thí nghiệm nhỏ để kiểm chứng giả thuyết

Giả sử yêu cầu tăng hạn hủy lên 45 phút. **Trước khi sửa**, hãy mô phỏng một thay đổi trên giấy hoặc trong một nhánh thử nghiệm đã được cho phép: cần cập nhật những method nào về **điều kiện**, không tính test/translation/API wiring? Nếu có nhiều nơi cùng phải đổi cùng predicate, giả thuyết Shotgun Surgery mạnh hơn.

Sau refactoring, lập lại bài kiểm tra: thay đổi thời hạn ở **một owner của chính sách**, rồi chạy unit/contract tests. Nếu UI cần đổi nội dung hiển thị vì sản phẩm muốn ghi “45 phút”, đó là thay đổi **ngôn ngữ trình bày** riêng; không làm hỏng kết luận rằng **quy tắc phê duyệt** đã tập trung.

## 14. Quy trình refactoring theo bằng chứng

Một quy trình có thể dùng khi review một PR có nhiều file hoặc khi sửa bug do chính sách lệch:

1. **Chốt yêu cầu nguyên tử.** Viết một câu về *lý do thay đổi*, ví dụ “người mua được tự hủy đến hết 30 phút” hoặc “tăng lên 45 phút”. Phân biệt với thay đổi API/UX/DB đi kèm.
2. **Tìm các bản thực thi cùng tri thức.** Tìm theo constant, enum, predicate, test tên tương tự, log/issue và đường gọi. Bao gồm batch/worker, support tool, mobile/web client và SQL khi có bằng chứng, nhưng không mặc định mọi `if status` cùng nghĩa.
3. **Vẽ ranh giới trách nhiệm.** Ai sở hữu quyết định, ai chỉ trình bày, ai kiểm tra quyền, ai ghi DB, ai phát sự kiện? Phát hiện nơi đang *định nghĩa lại* quyết định, không chỉ *sử dụng* quyết định.
4. **Kiểm chứng ngữ nghĩa giống nhau.** Các actor, mốc thời gian, trạng thái và mục đích có giống nhau không? Tránh hợp nhất self-cancel với forced-cancel vì cùng từ “cancel”.
5. **Viết characterization tests.** Bảo vệ ngưỡng, trạng thái, lock, thứ tự reason, lỗi dữ liệu và state sau lỗi. Đánh dấu rõ test nào phản ánh hành vi cũ, test nào phản ánh đặc tả mong muốn.
6. **Chọn owner nhỏ nhất đủ trách nhiệm.** Entity method, policy thuần hoặc function có tên rõ; không tạo hierarchy/manager nếu không cần. Chỉ chuyển phần quyết định bị phân tán.
7. **Chuyển consumer từng bước.** Projection, support, command cùng dùng API quyết định; đừng để công thức cũ và mới hoạt động song song lâu dài. Xác định compatibility layer nếu có client bên ngoài.
8. **Bảo vệ command/repository riêng.** Đặt kiểm tra quyền, clock, version/transaction và các side effect tại các ranh giới chịu trách nhiệm. Đừng xóa CAS chỉ vì domain policy đã kiểm tra trạng thái.
9. **Kiểm tra integration và phản hồi.** API trả reason, frontend hiển thị quyết định theo snapshot; lỗi cạnh tranh được báo có nghĩa, event/outbox không mất khi commit thành công theo thiết kế hệ thống.
10. **Đo tác động sau sửa.** Một quy tắc thay đổi có còn nhiều bản sao không? Số bug do bỏ sót module giảm không? Mỗi lớp có lý do thay đổi rõ hơn không? Có thêm Large Class, Middle Man hoặc coupling không cần thiết không?

### Quy tắc “không sửa máy móc”

Không phải cứ thấy hai điều kiện giống nhau là Extract Function chung. Có thể chúng cùng cú pháp **nhưng khác actor/quyền**. Không phải cứ thấy một PR sửa mười file là Shotgun Surgery. Có thể đó là **một use case mới có đủ test, API và persistence**. Ngược lại, một PR chỉ sửa **một file** vẫn có thể để lại nhiều bản rule cũ chưa được cập nhật trong các module khác.

**Mục tiêu cuối:** người bảo trì biết **ở đâu để đổi một quyết định**, và vẫn biết **những tầng nào phải tham gia để thực thi quyết định an toàn**.

## 15. Những cách “giảm số file” dễ làm tình hình xấu hơn

### 15.1. Gom toàn bộ use case vào một lớp lớn

Một `OrderCancellationManager` chứa HTTP parsing, quyền truy cập, điều kiện 30 phút, SQL, gửi email và gọi nhà vận chuyển có thể làm một yêu cầu chỉ sửa “một class”. Nhưng class này lại đổi vì **quá nhiều lý do khác nhau** và khó unit test nếu không dựng mọi dependency. Đó là nguy cơ Large Class/Divergent Change, không phải cách chữa Shotgun Surgery bền vững.

Thay vì gom mọi việc, hãy đưa **đúng một quyết định tự hủy** về owner của nó, còn application và integration làm phần việc của mình.

### 15.2. Chỉ dùng một constant chung mà sao chép mọi logic còn lại

Một `CANCEL_WINDOW_MINUTES` dùng chung giải quyết việc sửa con số, nhưng không giải quyết ba nơi cùng tự kiểm tra `status` và `fulfillmentLocked`. Khi chính sách thay đổi về trạng thái hoặc lý do từ chối, các bản sao vẫn có thể lệch. Một API quyết định hoàn chỉnh giúp giới hạn nơi thay đổi **tri thức nghiệp vụ**, không chỉ dữ liệu cấu hình.

### 15.3. Tạo base class cho UI, support và command

Ba consumer có thể cần **cùng một quyết định**, nhưng không cùng vai trò runtime: một cái trả dữ liệu hiển thị, một cái tư vấn, một cái ghi state. Cho cả ba kế thừa `AbstractCancellationHandler` chỉ để dùng chung `canCancel` có thể tạo hierarchy sai vai trò và buộc service biết lifecycle của projection. Composition với policy/hàm thuần thường rõ hơn.

### 15.4. Dùng chung chính sách của actor khác nhau

`canCancel(order, isAdmin, ignoreWindow, ignoreLock)` với nhiều cờ có thể cho phép caller đi qua một lối tắt nguy hiểm. **Tự hủy** và **cưỡng chế hủy** nên có contract và thẩm quyền rõ; có thể tái sử dụng helper thuần nhưng không hợp nhất chỉ vì các điều kiện đọc cùng field.

### 15.5. Dùng một API “có thể hủy” làm bảo đảm vĩnh viễn

UI nhận `canSelfCancel: true` lúc 10:00, nhưng 10:31 đơn đã hết hạn. Nếu command tin boolean client gửi mà không nạp lại state và chạy policy, có thể hủy sai. Một **snapshot trình bày** không phải quyền phê duyệt kéo dài đến vô hạn.

### 15.6. Xóa kiểm tra version vì đã tập trung domain logic

Một policy thuần quyết định trên snapshot; nó không ngăn một worker khác thay state giữa đọc và ghi. Bỏ điều kiện `WHERE revision = ...` chỉ vì `SelfCancellationPolicy` đã kiểm tra trạng thái sẽ làm tăng nguy cơ **lost update**. Cần giữ CAS/transaction ở repository dù điều kiện domain đã được tập trung.

### 15.7. Sao chép nguyên predicate từ TypeScript sang frontend

Browser có thể cần giao diện phản hồi nhanh, nhưng việc coi bản sao logic frontend là nguồn sự thật sẽ gây lệch khi deploy khác phiên bản hoặc clock khác nhau. Ưu tiên response quyết định từ server và xác minh lại khi command. Nếu một hệ thống offline **buộc** dùng chung package logic, vẫn phải xử lý version, đồng hồ, authority và kiểm tra lại server; “chia sẻ source” không biến browser thành nơi cấp quyền.

### 15.8. Đưa toàn bộ điều kiện vào SQL, không còn API domain

Một câu `UPDATE ... WHERE status='placed' AND ...` có thể bảo vệ atomic write tốt, nhưng nếu projection/support muốn biết lý do từ chối phải sao chép công thức trong code khác, chính sách lại bị rải rác. Có thể cần thiết kế policy/command cùng một contract và chia trách nhiệm giữa giải thích quyết định ở domain với **hàng rào atomically enforced** ở DB.

### 15.9. Giữ cả policy mới và bản sao cũ “đề phòng”

Khi thêm `SelfCancellationPolicy`, nếu controller vẫn tính lại điều kiện để “chắc chắn”, số nguồn sự thật không giảm. Chỉ giữ kiểm tra tại tầng khác khi nó có **mục đích khác thật** (authorization, data integrity, CAS, schema validation), với tên và contract riêng.

### 15.10. Dùng một service trung gian chỉ chuyển tiếp

Nếu mọi caller đi qua `CancellationService.canSelfCancel` rồi method ấy chỉ gọi `SelfCancellationPolicy.decide`, lớp trung gian có thể có ích khi giữ API tương thích hoặc lắp dependency; nhưng nếu không sở hữu hợp đồng nào, nó có thể trở thành **Middle Man**. Không cần tạo thêm tầng chỉ để giữ ảo giác “một nơi gọi chung”.

### 15.11. Tập trung quy tắc nhưng làm lộ chi tiết nội bộ Order

Nếu policy yêu cầu controller truyền `order.getFulfillment().getWarehouse().getLockFlag()`, các caller vẫn phải hiểu cây dữ liệu để gọi một method. Có thể cân nhắc một snapshot hoặc API domain rõ nghĩa cung cấp các dữ kiện cần thiết. Giảm Shotgun Surgery không nên tạo **Message Chains** hoặc Feature Envy ở nơi khác.

### 15.12. Gộp thay đổi nghiệp vụ vào refactor rồi không phân biệt test

Nếu cùng PR vừa chuyển logic về policy, vừa đổi 30 thành 45 phút, vừa cho phép trạng thái `packed` được hủy, một test thất bại khó xác định do chuyển cấu trúc hay chính sách mới. Có thể làm từng commit hoặc ít nhất phân tách nhóm test rõ ràng: **bảo toàn hành vi hiện tại** và **yêu cầu mới đã được phê duyệt**.

### 15.13. Chẩn đoán chỉ bằng “files changed” trong Git

Một PR 15 file gồm migration, code, type, test và tài liệu có thể rất có trách nhiệm. Một PR chỉ một file chứa nhiều bản sao điều kiện vẫn có thể đáng điều tra. Hãy xem **bao nhiêu định nghĩa của một quyết định bị sửa**, không dùng ngưỡng cứng như “trên năm file là smell”.

### 15.14. Giữ event consumer phải tự quyết định lại hủy được không

Một consumer nhận `OrderCancelled` đã cam kết mà lại chạy lại `canSelfCancel` với **thời gian hiện tại** có thể từ chối xử lý tồn kho vì thời hạn 30 phút đã qua. Event consumer đang thực hiện tác dụng phụ của sự kiện quá khứ, không phải phê duyệt một yêu cầu hủy mới. Cần hợp đồng event, idempotency và thời điểm nghiệp vụ rõ ràng.

### 15.15. Biến “một policy” thành kho chứa mọi kiểu hủy

Một class `CancellationPolicy` với hàng chục nhánh cho đơn, shipment, subscription, user account và nhiều actor có thể trở thành nơi đổi vì quá nhiều lý do. Tập trung **đúng phạm vi chính sách** chứ không theo từ vựng trùng nhau (“cancel”). Khi các khái niệm có owner khác nhau, phải giữ module riêng.

## 16. Bài tập tình huống: tìm dấu hiệu thật và tránh sửa máy móc

### Tình huống A — ba bản điều kiện giống nhau

Controller trả nút tự hủy, support console và command service đều viết `status === "placed" && elapsed <= 30 minutes`. Sản phẩm muốn tăng thời gian lên 45 phút.

**Hỏi:** Đây có phải Shotgun Surgery không và điều gì nên tập trung?

Gợi ý: là ứng viên mạnh vì cùng **quyết định tự hủy** bị nhân bản. Tập trung toàn bộ policy trạng thái/khóa/thời gian tại một owner, rồi để các consumer dùng kết quả. Không gộp UI, quyền và repository vào cùng class.

### Tình huống B — thêm một bước hoàn tồn kho

Khi hủy thành công, hệ thống phải phát event, giải phóng inventory reservation, gửi email và cập nhật lịch sử đơn. PR sửa command, outbox, inventory worker, notification worker và test.

**Hỏi:** Số lớp sửa có tự chứng minh Shotgun Surgery không?

Gợi ý: không. Đây có thể là **phối hợp một use case qua những trách nhiệm khác nhau**. Cần kiểm tra có nơi nào sao chép lại điều kiện đủ hủy hay không; còn việc worker xử lý event và idempotency là nhiệm vụ riêng.

### Tình huống C — policy tự hủy và forced-cancel

Support có quyền cưỡng chế hủy đơn đã đóng gói, nhưng self-service chỉ cho hủy đơn `placed`. Một người đề xuất dùng `canCancel(order, true)` để bỏ điều kiện thời hạn cho admin.

**Hỏi:** Vì sao cách gộp có thể nguy hiểm?

Gợi ý: quyền actor và hậu quả nghiệp vụ khác nhau. Tạo policy/command riêng có hợp đồng thẩm quyền rõ; chỉ chia sẻ helper thực sự chung, không dùng boolean để âm thầm bỏ kiểm tra bảo mật.

### Tình huống D — UI hiển thị được hủy nhưng command từ chối

UI nhận snapshot `canSelfCancel=true` ở phút 29. Người dùng nhấn nút ở phút 31; server trả `WINDOW_EXPIRED`.

**Hỏi:** Hai kết quả khác nhau có chứng minh quy tắc bị phân tán không?

Gợi ý: không. Chúng được đánh giá ở **hai thời điểm khác nhau**. Nếu cả hai dựa trên một chính sách và command kiểm tra lại, đây là hành vi có thể đúng. UI cần hiển thị lời giải thích và làm mới trạng thái, không tự phê duyệt thay server.

### Tình huống E — hai request cùng đọc revision 5

Hai request nạp `placed, revision=5` và đều thấy `canSelfCancel=true`. Request A hủy thành công, tăng revision lên 6. Request B tiếp tục ghi.

**Hỏi:** Có thể xóa CAS vì policy chỉ có một nơi không?

Gợi ý: không. Policy kiểm tra **tính hợp lệ của snapshot**, repository phải chặn ghi **dựa trên bản đã lỗi thời**. Conditional update hoặc cơ chế concurrency tương đương là trách nhiệm độc lập, không phải duplication của domain predicate.

### Tình huống F — một enum mới gây lỗi compile ở nhiều nơi

Thêm trạng thái `"return-requested"` khiến một số `switch` exhaustiveness ở state machine, serializer và UI báo lỗi compile.

**Hỏi:** Đây chắc chắn là Shotgun Surgery?

Gợi ý: không. Có thể compiler đang giúp xác nhận **những hợp đồng khác nhau** đều nhận biết trạng thái mới. Hãy xem các vị trí đang *quyết định cùng một điều* hay đang biểu diễn state qua nhiều ranh giới. Exhaustive checks có thể là cơ chế an toàn đáng giữ.

### Tình huống G — màn hình báo giá và hóa đơn đều tự tính thuế

Trang checkout và service tạo hóa đơn lịch sử đều tính thuế bằng cùng tỷ lệ, nhưng hóa đơn phải giữ **mức thuế đã áp dụng lúc phát hành**, còn checkout cần tỷ lệ hiện tại.

**Hỏi:** Có nên dùng một `taxRateNow()` cho cả hai?

Gợi ý: không mặc định. Chúng có thể cùng cú pháp nhưng **khác thời điểm và nguồn sự thật**. Một pricing policy hiện tại và dữ liệu thuế snapshot cho hóa đơn lịch sử có thể phù hợp hơn. Tập trung sai có thể làm hóa đơn cũ tự đổi khi tỷ lệ hiện hành đổi.

### Tình huống H — thay schema database

Một thay đổi thêm trường `fulfillmentLocked` yêu cầu migration, mapper repository, API DTO, projection và test. Một reviewer kết luận “quá nhiều file, phải gom hết vào OrderService”.

**Hỏi:** Lập luận ấy thiếu gì?

Gợi ý: cần phân biệt **các biểu diễn của dữ liệu** và các trách nhiệm hợp lệ. Migration bảo vệ dữ liệu bền vững, mapper chuyển schema, policy quyết định từ lock; không cần cùng một class. Có thể là thay đổi nhiều file đúng đắn.

### Tình huống I — mốc thời gian được chia sẻ nhưng predicate vẫn rải rác

Ba module dùng chung constant `SELF_CANCEL_WINDOW_MS` nhưng mỗi module kiểm tra `status`, `fulfillmentLocked` và tính reason khác nhau. Sau khi thêm một trạng thái fulfillment mới, một module quên cập nhật.

**Hỏi:** Vì sao chỉ Extract Constant chưa đủ?

Gợi ý: vì tri thức **quyết định** vẫn nằm ở ba nơi. Nên tập trung predicate/decision và để consumer chỉ định dạng hoặc thực thi kết quả. Một constant chỉ giải quyết một phần Duplicate Code, không nhất thiết giải quyết Shotgun Surgery.

### Tình huống J — một policy class quá lớn

`GlobalPolicyManager` được thêm để tránh sửa nhiều file, nhưng chứa cả điều kiện hủy đơn, rút tiền, cấp tài khoản và kiểm tra giao hàng.

**Hỏi:** Smell nào có thể xuất hiện?

Gợi ý: một lớp có nhiều lý do thay đổi (**Divergent Change/Large Class**) và nguy cơ coupling giữa miền không liên quan. Chia policy theo bounded context/use case, không theo mục tiêu hình thức “mọi policy ở một file”.

### Tình huống K — worker nhận event nhưng tính lại eligibility

Worker tồn kho nhận `OrderCancelled` sau 40 phút kể từ khi đơn được tạo. Nó chạy `canSelfCancel(nowMs)` và bỏ qua event vì quá hạn.

**Hỏi:** Đây có thể là lỗi ranh giới nào?

Gợi ý: worker đang **phê duyệt lại một command đã cam kết** thay vì xử lý event. Cần xác thực event đến từ nguồn tin cậy, idempotency, version và trạng thái inventory, không dùng thời hạn tự hủy tại thời điểm worker chạy. Nếu cần xác minh trạng thái đơn hiện tại, đó là consistency check riêng.

### Tình huống L — nhiều file sửa nhưng không có bản rule trùng

Chức năng hủy yêu cầu thêm lý do từ chối mới; domain bổ sung `PAYMENT_REVERSAL_PENDING`, API ánh xạ mã lỗi, frontend dịch nội dung, QA thêm test và tài liệu cập nhật.

**Hỏi:** Nên đánh giá thành công bằng số file giảm hay điều gì khác?

Gợi ý: xác minh **một nơi quyết định reason**, API/UI chỉ ánh xạ/hiển thị, và behavior/end-to-end tests nhất quán. Số file là hệ quả của các hợp đồng cần phối hợp, không phải chỉ số duy nhất về chất lượng.

## 17. Checklist review: thay đổi phân tán hay phối hợp hợp lý?

### A. Trước khi kết luận có Shotgun Surgery

- Có xác định rõ **một lý do thay đổi cụ thể** thay vì chỉ nhìn PR nhiều file không?
- Có những bản sao của cùng predicate/công thức/quy tắc ở các module khác nhau không?
- Các bản sao có cùng actor, cùng thời điểm, cùng quyền, cùng bất biến và cùng ý nghĩa không?
- Có bằng chứng từ bug, issue, PR hoặc lịch sử thay đổi cho thấy phải sửa các bản sao cùng nhau không?
- Các file được sửa có thực hiện **những trách nhiệm khác nhau** trong cùng use case không?

### B. Xác định owner và ranh giới

- Ai sở hữu quyết định nghiệp vụ; ai chỉ cần kết quả để hiển thị hoặc tư vấn?
- Có thể chuyển logic sang entity, policy hay function thuần mà không kéo I/O/HTTP/DB vào domain không?
- Việc gom logic có vô tình gộp chính sách actor khác nhau, như self-cancel và forced-cancel không?
- API/DTO, repository, integration worker và UI có giữ đúng trách nhiệm riêng không?
- Có làm xuất hiện God Class, Middle Man, Message Chains hoặc abstraction vô ích mới không?

### C. Giữ hành vi và tính nhất quán

- Unit tests đã bao phủ trạng thái, khóa, mốc đúng 30 phút, quá hạn 1 ms, lý do từ chối và dữ liệu sai chưa?
- Command có **kiểm tra lại** khi nhận yêu cầu, không tin quyết định trên UI đã cũ không?
- Repository có bảo vệ revision/transaction và phát hiện ghi cạnh tranh không?
- Clock có nguồn thẩm quyền và ngữ nghĩa thời điểm kiểm tra/commit rõ ràng không?
- Quyền người dùng, idempotency, outbox và event consumer đã được giao đúng tầng chưa?
- Test có phân biệt một refactoring giữ nguyên hành vi với thay đổi chính sách mới không?

### D. Đánh giá sau refactoring

- Khi thời hạn hủy đổi, chỉ **một owner** cần sửa quy tắc quyết định không?
- Các consumer còn phải hiểu điều kiện chi tiết hay chỉ sử dụng kết quả có tên và lý do rõ?
- Việc thêm behavior ở UI/integration có còn được thực hiện ở đúng tầng không?
- Số lỗi do một module dùng chính sách cũ có giảm; test có dễ viết/đọc hơn không?
- Tiêu chí thành công có dựa trên **tri thức được tập trung và trách nhiệm được phân định**, thay vì chỉ số file/LOC giảm không?

**Điểm cần nhớ:** Shotgun Surgery không phải “sửa nhiều lớp là sai”. Nó là tình huống **một quyết định nghiệp vụ hoặc lý do thay đổi bị phân tán** khiến mỗi lần sửa phải đụng tới những nơi không nên sở hữu quyết định ấy. Một tính năng có thể cần rất nhiều thành phần hợp tác một cách đúng đắn: domain quyết định, application điều phối, repository cam kết dữ liệu, integration thực hiện tác dụng phụ, UI trình bày. Hãy tập trung **tri thức bị lặp**, nhưng giữ **trách nhiệm hợp lý ở ranh giới phù hợp**, và chứng minh thiết kế bằng ngữ cảnh, test và bằng chứng thay đổi.
