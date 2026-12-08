# Đánh giá thư viện dùng chung đang trở thành điểm kết nối quá lớn

Một nền tảng ban đầu có thư viện `@platform/shared` để tránh lặp code. Thư viện chứa kiểu `UserId`, hàm định dạng ngày, kiểm tra quyền, tính giá gia hạn, tạo nội dung hóa đơn, gửi event và một số helper truy vấn dữ liệu. Sáu module cùng import nó: Identity, Billing, Subscription, Support, Analytics và Notification.

Sau một thời gian, một thay đổi nhỏ trong Billing buộc nhóm phải phát hành phiên bản `shared` mới. Identity phải sửa import, Support phải thay mock, Analytics phải cập nhật kiểu event và Notification phải nâng dependency dù không dùng tính năng Billing. Một lỗi trong helper ngày tháng cũng có thể ảnh hưởng đến các luồng không liên quan. Thư viện đã trở thành **điểm kết nối quá lớn**: nhiều module phụ thuộc vào cùng một nơi, trong khi các chức năng bên trong không thực sự thuộc một trách nhiệm thống nhất.

Đây là rủi ro ở **ranh giới mô-đun**. Một thư viện dùng chung không xấu chỉ vì có nhiều consumer. Vấn đề xuất hiện khi nó trở thành nơi tập trung các quy tắc nghiệp vụ và kiểu dữ liệu thuộc nhiều owner khác nhau, khiến thay đổi ở một miền lan sang những miền khác. Khi ấy, shared library có thể khuếch đại **Shotgun Surgery, Inappropriate Intimacy, Duplicate Code, Inconsistent Interfaces** và làm giảm khả năng triển khai độc lập.

Bài thuộc chương **Ranh giới mô-đun** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, phát hiện rủi ro về trách nhiệm và khả năng bảo trì, rồi kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi refactor. Bài này tập trung vào **cách đánh giá thư viện dùng chung đang trở thành điểm kết nối quá lớn**, xác định phần nào nên giữ, phần nào cần trả về đúng module sở hữu và cách chuyển đổi mà không tạo một hệ thống phụ thuộc mới.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao shared library có nhiều consumer chưa đủ để kết luận nó là điểm kết nối quá lớn.
2. Phân biệt **nền tảng kỹ thuật ổn định**, **shared kernel có chủ đích** và **common bucket** chứa các quy tắc không cùng owner.
3. Đọc dependency graph, fan-in, co-change, API surface, release coupling và change amplification để đánh giá rủi ro.
4. Xác định module nào sở hữu một kiểu dữ liệu, policy hoặc hành vi; tránh đặt mọi thứ vào package `shared`.
5. Thiết kế dependency direction bằng port/interface, adapter và module-owned API.
6. Refactor từng phần với compatibility layer, contract tests và migration plan.
7. Đánh giá kết quả bằng một yêu cầu thay đổi mới, kiểm tra blast radius, vòng phụ thuộc và mức độ độc lập của module.

## 1. Shared library có vai trò gì?

Một **shared library** là package hoặc module cung cấp năng lực được nhiều module sử dụng. Nó có thể chứa:

- Primitive kỹ thuật ổn định: logging API, tracing context, clock abstraction, serialization helper.
- Kiểu dữ liệu nền có semantics rõ: identifier, result type, money representation nếu các miền thực sự thống nhất cách hiểu.
- Hợp đồng tích hợp được nhiều module cùng tuân thủ.
- Một shared kernel có chủ đích, nơi các team đồng sở hữu một phần mô hình miền ổn định.

Một thư viện dùng chung có thể **giảm duplication** và tạo một contract nhất quán. Nó chỉ trở thành vấn đề khi các consumer phụ thuộc vào những phần không liên quan nhau, hoặc package thay đổi theo nhu cầu của một module nhưng lại kéo theo các module khác.

### 1.1. Ba dạng thư viện cần phân biệt

| Dạng | Nội dung | Tín hiệu thiết kế |
| --- | --- | --- |
| **Platform library** | Logging, tracing, clock interface, serialization cơ bản | Có năng lực kỹ thuật rõ, contract ổn định, không chứa policy nghiệp vụ tùy tiện |
| **Shared kernel** | Một phần mô hình miền được nhiều context đồng sở hữu | Có owner, quy tắc thay đổi và test tương thích rõ |
| **Common bucket / kitchen sink** | User, billing, tax, notification, report, helper và nhiều policy khác nhau | Khó xác định owner; một thay đổi thường kéo nhiều consumer không liên quan |

Không nên gọi mọi package tên `shared` là kitchen sink. Một package `@platform/observability` có thể được nhiều module dùng và vẫn cohesive. Ngược lại, package `@common/domain` chỉ có vài file nhưng gom các model có owner khác nhau vẫn có thể là điểm kết nối nguy hiểm.

### 1.2. Nhiều consumer không tự động là vấn đề

Một thư viện có 30 consumer nhưng API rất ổn định, có một owner, contract rõ và không buộc consumer triển khai chi tiết nội bộ có thể là nền tảng tốt. Một thư viện chỉ có ba consumer nhưng cả ba phải nâng version, sửa code và deploy cùng lúc mỗi khi một module thay đổi cũng có thể tạo coupling cao.

Hãy đánh giá **mức độ liên quan giữa các consumer và lý do thay đổi**, không chỉ đếm số import.

## 2. Dấu hiệu thư viện dùng chung đã thành điểm kết nối quá lớn

Các dấu hiệu đáng điều tra:

| Dấu hiệu | Vì sao đáng lo? | Câu hỏi cần kiểm chứng |
| --- | --- | --- |
| Package có nhiều nhóm nghiệp vụ không liên quan | Không có một lý do thay đổi thống nhất | Ai sở hữu từng nhóm API? |
| Thay đổi một module buộc consumer không liên quan nâng version | Release coupling và blast radius lớn | Consumer có dùng phần thay đổi không? |
| Nhiều module import sâu vào folder nội bộ | Contract công khai không rõ | Có thể chỉ dùng public API không? |
| Module A sửa type để đáp ứng module B | Một miền điều khiển model của miền khác | Type thuộc bounded context nào? |
| Nhiều helper cùng tên nhưng semantics khác | Abstraction chung có thể sai | Có thật cùng hậu điều kiện không? |
| Package chứa nhiều nhánh theo consumer | Policy bị dồn vào điểm trung tâm | Tại sao module phải biết caller cụ thể? |
| Thay đổi nhỏ có nhiều PR/commit phối hợp | Co-change và Shotgun Surgery | Có dependency thật hay chỉ quy trình release? |
| Version bump kéo theo deploy đồng loạt | Module không còn độc lập ở runtime/release | Có cần đồng bộ thật theo contract không? |
| Circular dependencies giữa shared và module | Ranh giới phụ thuộc bị đảo | Ai nên sở hữu interface? |
| Không ai chịu trách nhiệm API tổng thể | Ownership mơ hồ | Ai duyệt breaking change và deprecation? |

Một dấu hiệu đơn lẻ chưa đủ. Ví dụ package có nhiều loại helper có thể là vấn đề về cách tổ chức thư mục, nhưng không nhất thiết là coupling runtime. Ngược lại, một type dùng chung có thể gây rủi ro lớn nếu **mọi module buộc thay đổi theo từng thay đổi nội bộ của type đó**.

## 3. Ví dụ trước refactor: một package gom mọi thứ

Giả sử repository có cấu trúc:

~~~text
packages/
  shared/
    src/
      user/
        User.ts
        permission.ts
      billing/
        TaxPolicy.ts
        calculateRenewal.ts
        Invoice.ts
      subscription/
        SubscriptionStatus.ts
      notification/
        sendNotification.ts
      analytics/
        AnalyticsEvent.ts
      date/
        formatDate.ts
      index.ts
  identity/
  billing/
  subscription/
  support/
  analytics/
  notification/
~~~

Tên thư mục có vẻ ngăn nắp, nhưng cấu trúc vật lý chưa nói lên **ai sở hữu model và policy**. Package `shared` đang chứa cả:

- Quy tắc quyền của Identity.
- Chính sách thuế và gia hạn của Billing/Subscription.
- Hợp đồng event của Analytics.
- Cách gửi thông báo của Notification.
- Kiểu dữ liệu mà Support dùng để hiển thị.

Đó là nhiều lý do thay đổi. Một module có thể vô tình import API nội bộ của module khác thông qua shared, làm ranh giới nghiệp vụ biến mất.

### 3.1. Public barrel làm mọi thứ có vẻ là một contract

~~~typescript
// packages/shared/src/index.ts
export * from "./user/User";
export * from "./user/permission";
export * from "./billing/TaxPolicy";
export * from "./billing/calculateRenewal";
export * from "./billing/Invoice";
export * from "./subscription/SubscriptionStatus";
export * from "./notification/sendNotification";
export * from "./analytics/AnalyticsEvent";
export * from "./date/formatDate";
~~~

Barrel export tiện lợi, nhưng nó cũng có thể làm **mọi thứ trở thành public API** dù chưa được thiết kế để consumer bên ngoài phụ thuộc. Một khi module import các export này, việc đổi tên hoặc di chuyển file có thể thành breaking change ngoài dự kiến.

### 3.2. Consumer import theo nhu cầu của mình

~~~typescript
// billing/src/InvoiceService.ts
import {
  TaxPolicy,
  Invoice,
  User,
  hasPermission,
  formatDate
} from "@platform/shared";

// support/src/TicketPresenter.ts
import {
  User,
  SubscriptionStatus,
  formatDate,
  calculateRenewal
} from "@platform/shared";

// notification/src/WelcomeJob.ts
import {
  User,
  sendNotification,
  AnalyticsEvent
} from "@platform/shared";
~~~

Ví dụ minh họa một kiểu phụ thuộc cần điều tra, không khẳng định mọi import đều sai. Nếu Support chỉ cần tên hiển thị của user nhưng import toàn bộ domain User và policy gia hạn, module có thể đang phụ thuộc quá sâu. Nếu Notification cần gửi message nhưng phải import event type do Analytics sở hữu, cần xem **event contract thuộc producer hay consumer nào** và ai chịu trách nhiệm version.

## 4. Đánh giá bằng dependency graph

Một dependency graph biểu diễn module nào phụ thuộc module nào. Nếu mọi module đều hướng vào một shared package, package ấy có **fan-in cao**. Fan-in cao có thể là đặc điểm bình thường của một nền tảng ổn định; cần kết hợp thêm **fan-out, change coupling, API volatility và ownership**.

~~~mermaid
flowchart TD
  ID["Identity"] --> SH["@platform/shared"]
  BI["Billing"] --> SH
  SU["Subscription"] --> SH
  SP["Support"] --> SH
  AN["Analytics"] --> SH
  NO["Notification"] --> SH
  SH --> U["User + Permission"]
  SH --> T["Tax + Renewal"]
  SH --> E["Events + Analytics"]
  SH --> M["Messaging"]
  SH --> D["Date helpers"]
~~~

Package trung tâm không chỉ cung cấp primitive; nó còn gom nhiều domain policy. Khi một module muốn thay đổi một phần, các consumer khác có thể bị ảnh hưởng qua version/API.

### 4.1. Đọc fan-in và fan-out đúng cách

- **Fan-in**: số module phụ thuộc vào một module/package.
- **Fan-out**: số dependency mà một module/package tự phụ thuộc.
- **Transitive reach**: số module có thể bị ảnh hưởng gián tiếp qua chuỗi phụ thuộc.
- **Change coupling**: mức độ các module thường cùng thay đổi trong cùng một yêu cầu.

Fan-in cao chỉ cho biết **nhiều nơi dùng**. Fan-out cao có thể cho thấy shared package tự kéo nhiều hệ thống khác vào. Transitive reach lớn có thể làm một thay đổi nhỏ lan xa. Change coupling giúp kiểm tra liệu các module có thực sự phải thay đổi cùng nhau hay chỉ cùng dùng một API ổn định.

### 4.2. Ma trận phụ thuộc ví dụ

| Consumer | User/Permission | Tax/Renewal | Notification | Analytics Event | Date helper |
| --- | --- | --- | --- | --- | --- |
| Identity | Có | Không | Không | Có | Có |
| Billing | Có | Có | Không | Có | Có |
| Subscription | Có | Có | Có | Có | Có |
| Support | Có | Không | Không | Có | Có |
| Analytics | Có | Không | Không | Có | Có |
| Notification | Có | Không | Có | Có | Có |

Ma trận này là **dữ liệu giả định để minh họa cách lập bản đồ**. Nó cho thấy các consumer có thể dùng những phần khác nhau, nhưng tất cả vẫn bị ràng buộc vào cùng package version. Một package có public API tách module con và versioning độc lập có thể giảm một phần coupling; một package phát hành nguyên khối thì consumer có thể bị kéo theo cả khi không dùng phần thay đổi.

## 5. Phân biệt hub kỹ thuật với hub nghiệp vụ

Một thư viện kỹ thuật trung tâm có thể hợp lý:

~~~text
@platform/
  logging/
  tracing/
  clock/
  serialization/
  observability-contracts/
~~~

Những package này cần contract rõ và tránh phụ thuộc ngược vào domain. Một package nghiệp vụ tập trung quá nhiều:

~~~text
@platform/shared/
  user-permission/
  tax-rules/
  subscription-renewal/
  invoice-policy/
  support-ticket/
  notification-workflow/
  analytics-domain-event/
~~~

thường là tín hiệu cần xem lại ownership. Không phải mọi model nghiệp vụ đều không thể chia sẻ; một **shared kernel** có thể đúng khi các bounded context thực sự đồng sở hữu một phần mô hình và chấp nhận cùng quy trình thay đổi.

### 5.1. Tiêu chí một shared library khỏe mạnh

Một package dùng chung thường có:

1. **Cohesion**: các export phục vụ một năng lực hoặc một contract có ý nghĩa.
2. **Owner rõ**: biết ai duyệt API, version, deprecation và security fixes.
3. **Semantics ổn định**: consumer có thể dựa vào hậu điều kiện, không phải đọc implementation nội bộ.
4. **Dependency direction đúng**: package không import ngược consumer để xử lý policy riêng của consumer.
5. **API surface có chủ đích**: public exports được kiểm soát, internal path không bị sử dụng tùy tiện.
6. **Versioning và compatibility**: breaking change có kế hoạch và thời gian chuyển đổi.
7. **Test độc lập**: package có thể kiểm tra mà không cần boot toàn bộ hệ thống.
8. **Release cadence hợp lý**: thay đổi của một consumer không ép consumer khác nâng cấp vô cớ.

### 5.2. Shared kernel cần governance

Nếu Identity và Billing thực sự chia sẻ một khái niệm như `TenantId` hoặc `Money`, hãy ghi rõ:

- Khái niệm đó có cùng ý nghĩa trong cả hai bounded context không?
- Ai sở hữu định nghĩa và validation?
- Có thay đổi nào được xem là breaking?
- Các team có cùng chịu trách nhiệm nâng version và test không?
- Nếu một context cần semantics khác, có thể chuyển đổi tại boundary không?

Shared kernel không phải “nơi bỏ model dùng chung”. Nó là **một thỏa thuận cộng tác có chi phí và quy tắc rõ**. Nếu không có owner chung, package có thể trở thành điểm tranh chấp.

## 6. Đo lường thay vì chỉ cảm nhận

Không có ngưỡng số consumer hoặc số file phổ quát để kết luận shared library đã quá lớn. Có thể thu thập một bộ tín hiệu:

| Chỉ số | Cách đo | Câu hỏi |
| --- | --- | --- |
| Fan-in | Số module import package | Có nhiều consumer không? |
| Fan-out | Số dependency package cần | Package có kéo nhiều hệ thống vào không? |
| Public API surface | Số export public và mức thay đổi | Có quá nhiều contract không liên quan không? |
| Co-change | Số PR/commit các module cùng thay đổi theo yêu cầu | Các module có phải đổi cùng nhau không? |
| Change amplification | Số nơi phải sửa logic cho một rule | Quy tắc có bị lặp không? |
| Release coupling | Số consumer phải nâng version/deploy cùng đợt | API có ổn định và độc lập không? |
| Transitive reach | Số module ở downstream dependency graph | Một lỗi có thể lan đến đâu? |
| Cycle count | Số vòng phụ thuộc giữa package | Boundary có bị đảo không? |
| Ownership ambiguity | Số export không có owner rõ | Ai chịu trách nhiệm thay đổi? |
| Consumer-specific branches | Số nhánh theo caller/module trong shared | Shared package có biết quá nhiều consumer không? |

### 6.1. Đọc co-change cẩn thận

Nếu một PR thay đổi đồng thời `@platform/shared`, Billing và Subscription, có thể có ba nguyên nhân:

- Shared package chứa một policy mà cả hai module cùng dùng; đây có thể là thay đổi hợp lệ.
- Shared package thay API nội bộ không ổn định, khiến consumer phải sửa dù không đổi nghiệp vụ.
- PR gom nhiều công việc không liên quan; co-change trong Git không chứng minh coupling kiến trúc.

Hãy phân loại **lý do co-change**, không đếm commit đơn thuần. Một lịch sử thay đổi có issue/PR rõ và một bảng consumer thường có giá trị hơn metric tự động không có ngữ cảnh.

### 6.2. Ví dụ ma trận co-change

| Yêu cầu | Shared | Identity | Billing | Support | Notification |
| --- | --- | --- | --- | --- | --- |
| Đổi rule quyền user | Sửa | Sửa | Sửa | Sửa | Có thể sửa |
| Đổi rounding thuế | Sửa | Không | Sửa | Không | Không |
| Đổi template email | Sửa | Không | Không | Không | Sửa |
| Thêm event analytics | Sửa | Có thể sửa | Có thể sửa | Có thể sửa | Có thể sửa |

Nếu mọi thay đổi đều chạm shared, package có thể đang là **điểm điều phối cho nhiều owner**. Nhưng nếu một thay đổi về quyền thật sự ảnh hưởng mọi consumer của authorization contract, điều đó có thể là đúng. Cần phân biệt **consumer bị ảnh hưởng bởi contract** với **consumer bị ảnh hưởng do package chứa nhiều thứ khác nhau**.

## 7. Ví dụ thay đổi: sửa chính sách gia hạn

Giả sử yêu cầu là: **“Khi thuê bao ở trạng thái tạm dừng, không tự động tính phí kỳ gia hạn tiếp theo; lịch sử thanh toán cũ vẫn giữ nguyên.”**

Trong package shared cũ, có hàm:

~~~typescript
// packages/shared/src/billing/calculateRenewal.ts
export type Subscription = Readonly<{
  id: string;
  status: "ACTIVE" | "PAUSED" | "CANCELLED";
  monthlyFeeVnd: number;
}>;

export function calculateRenewal(
  subscription: Subscription
): number {
  return subscription.monthlyFeeVnd;
}
~~~

Identity, Support, Analytics và Notification không cần biết cách tính gia hạn, nhưng package shared lại export hàm này. Sau đó các consumer có thể bắt đầu gọi trực tiếp vì nó “đã có sẵn”.

Một cách sửa hời hợt là thêm điều kiện:

~~~typescript
export function calculateRenewal(
  subscription: Subscription
): number {
  if (subscription.status === "PAUSED") return 0;
  return subscription.monthlyFeeVnd;
}
~~~

Điều này có thể làm các consumer dùng cùng một phép tính, nhưng nó đặt **policy gia hạn** trong package chung đang có nhiều trách nhiệm. Nó còn đánh đồng **không thu kỳ này** với **kỳ có số tiền 0**, trong khi hệ thống có thể cần trạng thái “skipped/paused” và lý do.

### 7.1. Đưa policy về module sở hữu

Billing/Subscription (tùy ranh giới domain đã xác định) nên sở hữu quy tắc gia hạn. Một port/contract nhỏ cho use case có thể là:

~~~typescript
type RenewalDecision =
  | Readonly<{ kind: "CHARGE"; amountVnd: number }>
  | Readonly<{ kind: "SKIP"; reason: "PAUSED" | "CANCELLED" }>;

interface RenewalPolicy {
  decide(subscription: Subscription): RenewalDecision;
}

class DefaultRenewalPolicy implements RenewalPolicy {
  decide(subscription: Subscription): RenewalDecision {
    if (subscription.status === "PAUSED") {
      return { kind: "SKIP", reason: "PAUSED" };
    }
    if (subscription.status === "CANCELLED") {
      return { kind: "SKIP", reason: "CANCELLED" };
    }
    return {
      kind: "CHARGE",
      amountVnd: subscription.monthlyFeeVnd
    };
  }
}
~~~

Ví dụ trên giả định trạng thái `ACTIVE` được tính phí và `PAUSED/CANCELLED` được skip. Quy tắc thực tế có thể khác, chẳng hạn hủy có hiệu lực cuối kỳ, pause theo ngày hoặc thu phí một phần; phải được domain owner xác nhận. **Điểm chính là Billing/Subscription sở hữu semantics**, còn package shared không tự quyết định.

### 7.2. Consumer chỉ nhận kết quả có ý nghĩa

~~~typescript
class RenewalJob {
  constructor(private readonly policy: RenewalPolicy) {}

  async run(subscription: Subscription): Promise<void> {
    const decision = this.policy.decide(subscription);
    if (decision.kind === "SKIP") {
      // Ghi nhận skipped theo use-case contract nếu cần.
      return;
    }
    // Gọi payment flow với amountVnd đã được quyết định.
  }
}
~~~

Job điều phối, policy quyết định. Identity không cần import `RenewalPolicy`; Support có thể chỉ đọc trạng thái subscription qua một query contract ổn định. Đây là cách giảm **phụ thuộc nghiệp vụ chéo**.

## 8. Phân rã shared library theo owner và capability

Không nhất thiết chia package theo từng file. Hãy bắt đầu bằng **nhóm trách nhiệm có owner và lifecycle riêng**:

~~~text
packages/
  platform-observability/
    logging/
    tracing/
  platform-clock/
    Clock.ts
  platform-money/
    Money.ts
    Currency.ts
  identity/
    domain/
      UserId.ts
      PermissionPolicy.ts
    application/
      AuthorizationPort.ts
  billing/
    domain/
      TaxPolicy.ts
      Invoice.ts
    application/
      PricingCalculator.ts
      RenewalPolicy.ts
  notification/
    application/
      NotificationPort.ts
    infrastructure/
      EmailAdapter.ts
  analytics/
    contracts/
      AnalyticsEvent.ts
~~~

Đây là một ví dụ về cách đặt tên, không phải yêu cầu mọi hệ thống phải dùng đúng số package này. Một modular monolith có thể dùng **module/folder boundary** trong một deployable; không cần tách microservice chỉ để giải quyết shared library.

### 8.1. Đặt type về đúng nơi sở hữu

Một type thuộc Identity không nên nằm ở shared chỉ vì Billing cũng cần kiểm tra user. Billing có thể:

- Phụ thuộc vào **public contract** do Identity công bố, nếu semantics thật sự thuộc Identity.
- Định nghĩa **port mà Billing cần** và có adapter chuyển từ Identity model sang Billing model.
- Lưu một snapshot/reference tối thiểu theo contract, thay vì import toàn bộ User aggregate.

Chọn hướng dựa trên **dependency direction và quyền sở hữu**, không theo sự tiện lợi của import.

### 8.2. Khi nào giữ primitive trong platform package?

Các kiểu như `Result<T, E>`, `Clock` hoặc `Money` có thể được dùng chung nếu semantics được thống nhất. Nhưng ngay cả `Money` cũng cần cẩn thận:

- Có currency code và quy tắc rounding nào?
- Có cho phép số âm không?
- Amount lưu ở major unit hay minor unit?
- Các miền có cùng cách tính thuế, discount và fee không?

Có thể chia sẻ **representation của tiền** nhưng giữ **tax policy, pricing policy và billing rules** trong module nghiệp vụ. Không để một primitive package trở thành nơi chứa mọi hàm xử lý tiền.

## 9. Dependency direction: consumer phụ thuộc contract, không phụ thuộc nội bộ

Một ranh giới module rõ thường có:

- **Public API** nhỏ, có version và documentation.
- **Internal implementation** không được consumer import trực tiếp.
- Dependency hướng về contract ổn định hoặc port được định nghĩa ở nơi phù hợp.
- Adapter chuyển đổi model giữa các bounded context.

~~~mermaid
flowchart LR
  subgraph BILLING["Billing module"]
    BC["Billing use case"]
    BP["Billing-owned port"]
    BA["Billing adapter"]
    BC --> BP
    BA --> BP
  end
  subgraph IDENTITY["Identity module"]
    IA["Identity public contract"]
    II["Identity implementation"]
    IA --> II
  end
  BA --> IA
~~~

Sơ đồ thể hiện Billing dùng một adapter để kết nối với contract Identity; chi tiết Identity không chảy vào Billing domain. Tùy kiến trúc, port có thể nằm ở consumer (hexagonal) hoặc provider có public API ổn định. Điều quan trọng là **không tạo vòng phụ thuộc** và không để shared package chứa logic của cả hai.

### 9.1. Shared không được import ngược consumer

Một dấu hiệu cần điều tra:

~~~typescript
// packages/shared/src/permission.ts
import { BillingAccount } from "../../billing/src/BillingAccount";

export function canUseFeature(account: BillingAccount): boolean {
  return account.plan === "PRO";
}
~~~

Package shared giờ biết model nội bộ Billing. Nếu Billing lại import shared, có thể tạo **cycle** hoặc ép build order phức tạp. Một policy chỉ phục vụ Billing nên thuộc Billing; nếu Identity cần một quyết định, hãy công bố contract phù hợp thay vì import ngược.

### 9.2. Không đặt interface ở shared chỉ để né vòng phụ thuộc

Một cách chữa cycle bằng cách chuyển mọi interface vào `shared/contracts` có thể chỉ **dời vòng phụ thuộc về mặt vật lý**. Hãy hỏi:

- Ai là consumer của interface?
- Ai định nghĩa hành vi mà caller cần?
- Ai chịu trách nhiệm thay đổi contract?
- Provider có thể implement contract mà không biết chi tiết consumer không?

Trong Ports and Adapters, interface thường được đặt gần **use case cần nó**; một public provider API có thể được provider sở hữu. Không có quy tắc mọi interface phải nằm ở package trung tâm.

## 10. API surface và release coupling

Một shared package trở thành hub khi **API surface rộng và thay đổi không kiểm soát**:

- Barrel export toàn bộ internal files.
- Consumer phụ thuộc vào kiểu concrete thay vì contract.
- Chưa có deprecation policy.
- Một breaking change cho một nhóm kéo tất cả consumer nâng version.
- Chưa phân loại package theo capability hoặc release cadence.

### 10.1. Kiểm soát public exports

Thay vì:

~~~typescript
// Public barrel quá rộng
export * from "./identity/internal/PermissionCache";
export * from "./billing/internal/TaxRuleRepository";
export * from "./notification/internal/EmailTemplateCompiler";
export * from "./analytics/internal/SegmentQuery";
~~~

hãy công bố contract có chủ đích trong từng module:

~~~typescript
// billing/src/public-api.ts
export type { InvoiceSummary } from "./contracts/InvoiceSummary";
export type { BillingAccountReference } from "./contracts/BillingAccountReference";
~~~

Ví dụ public API chỉ export query contract ổn định; không phơi `TaxRuleRepository` hoặc cache implementation. Tên file `public-api.ts` không tự bảo vệ import path. Build/linter/package exports cần **chặn deep import** vào internal folder.

### 10.2. Versioning và compatibility

Một thay đổi ở shared package có thể là:

| Loại thay đổi | Cách xử lý gợi ý |
| --- | --- |
| Thêm optional field có default an toàn | Kiểm tra semantics và consumer parsing |
| Thêm export mới, không đổi contract cũ | Minor version nếu theo SemVer |
| Đổi tên/xóa public method | Deprecation, migration và major version |
| Đổi hậu điều kiện mà không đổi chữ ký | Có thể là breaking change về behavior |
| Đổi type nhưng wire format không đổi | Kiểm tra compile-time consumer và runtime serialization |
| Đổi event schema | Version contract/event, consumer compatibility |

**SemVer không tự đảm bảo tương thích hành vi.** Một method vẫn có cùng chữ ký nhưng trả dữ liệu stale hoặc đổi cách làm tròn có thể phá consumer. Contract test và release note vẫn cần thiết.

### 10.3. Release độc lập không có nghĩa bỏ qua tương thích

Tách package để release riêng chỉ hữu ích nếu contract có thể version hóa và consumer biết cách xử lý. Nếu Billing phát hành breaking API mà Notification đang gọi trực tiếp, tách package không tự làm Notification an toàn. Cần **compatibility window, deprecation và consumer tests**.

## 11. Đánh giá change blast radius

**Blast radius** là phạm vi module, dữ liệu, runtime hoặc consumer có thể bị ảnh hưởng bởi một thay đổi. Shared hub có thể khiến phạm vi này lớn hơn dự kiến.

### 11.1. Một mô hình đánh giá định tính

Với mỗi thay đổi, ghi:

| Thành phần | Mức ảnh hưởng cần xem |
| --- | --- |
| Direct consumers | Module import trực tiếp API thay đổi |
| Transitive consumers | Module phụ thuộc qua package khác |
| Runtime contracts | JSON/event/API/DB schema |
| Release pipeline | Package phải publish, consumer phải bump |
| Operational behavior | Latency, retry, cache, permission, data retention |
| Ownership | Team chịu trách nhiệm review, rollback và incident |

Không cần gộp các yếu tố thành một điểm số duy nhất. Một package có 20 consumer nhưng thay đổi chỉ thêm một export không ảnh hưởng consumer cũ có blast radius thấp; một thay đổi hậu điều kiện của `hasPermission()` có thể tác động bảo mật trên mọi luồng.

### 11.2. Ví dụ blast radius

| Thay đổi | Direct consumers | Rủi ro chính |
| --- | --- | --- |
| Đổi helper format ngày nội bộ chưa public | Có thể không có | Build hoặc internal test |
| Đổi semantics `User.isActive` | Identity, Billing, Support, Notification | Quyền và trạng thái nghiệp vụ |
| Đổi TaxPolicy trong shared | Billing, Subscription và có thể Support/Analytics | Sai giá hoặc báo cáo nếu import policy trực tiếp |
| Đổi schema AnalyticsEvent | Producers và consumers của event | Mất event, parse lỗi, replay không tương thích |
| Nâng logging API tương thích | Nhiều module | Chi phí version/build, thường thấp hơn rủi ro domain |

Hãy phân biệt **blast radius kỹ thuật** (phải rebuild/publish) với **blast radius hành vi** (kết quả nghiệp vụ có thể đổi). Hai thứ có thể không trùng nhau.

## 12. Kiểm thử ranh giới module

Sau khi phân rã, test cần bảo vệ **contract và hướng phụ thuộc**.

### 12.1. Unit test cho policy ở đúng module

~~~typescript
type SubscriptionStatus = "ACTIVE" | "PAUSED" | "CANCELLED";

type Subscription = Readonly<{
  id: string;
  status: SubscriptionStatus;
  monthlyFeeVnd: number;
}>;

type RenewalDecision =
  | Readonly<{ kind: "CHARGE"; amountVnd: number }>
  | Readonly<{ kind: "SKIP"; reason: "PAUSED" | "CANCELLED" }>;

function decideRenewal(subscription: Subscription): RenewalDecision {
  if (subscription.status === "PAUSED") {
    return { kind: "SKIP", reason: "PAUSED" };
  }
  if (subscription.status === "CANCELLED") {
    return { kind: "SKIP", reason: "CANCELLED" };
  }
  if (
    !Number.isSafeInteger(subscription.monthlyFeeVnd) ||
    subscription.monthlyFeeVnd < 0
  ) {
    throw new Error("Invalid monthly fee");
  }
  return {
    kind: "CHARGE",
    amountVnd: subscription.monthlyFeeVnd
  };
}
~~~

Hàm trên là policy minh họa của module sở hữu thuê bao. Test của policy nên nằm cùng module, không cần đặt trong shared chỉ vì nhiều luồng có thể gọi. Trong production, cần xác định **CANCELLED** có skip kỳ hiện tại hay không và fee zero có hợp lệ hay không.

### 12.2. Contract test cho public API

Giả sử Billing công bố một query contract:

~~~typescript
type InvoiceSummary = Readonly<{
  invoiceId: string;
  totalVnd: number;
  currency: "VND";
}>;

interface InvoiceSummaryReader {
  findSummary(invoiceId: string): Promise<InvoiceSummary | null>;
}
~~~

Contract test cần xác minh:

- ID không tồn tại trả đúng trạng thái not-found đã cam kết.
- Amount, currency và field naming giữ nguyên schema.
- Consumer không cần import concrete repository hoặc ORM entity.
- Error mapping và quyền truy cập không bị mất khi đổi adapter.

Consumer test có thể kiểm tra response qua adapter thực hoặc mock contract; không nên chỉ mock mọi method theo đúng implementation nội bộ rồi kết luận boundary an toàn.

### 12.3. Architecture fitness function: chặn import sai

Có thể dùng ESLint, dependency-cruiser, Nx boundaries hoặc một script kiểm tra dependency để đảm bảo:

- `identity/domain` không import `billing/infrastructure`.
- `billing/domain` không import package `shared` chứa notification workflow.
- Consumer chỉ import public entrypoint của module khác.
- Không có cycle giữa các domain module.
- Platform package không phụ thuộc ngược vào application module.

Ví dụ quy tắc minh họa:

~~~text
Allowed:
  billing/application -> billing/domain
  billing/infrastructure -> billing/application
  billing/infrastructure -> identity/public-api
  billing/domain -> platform/money

Forbidden:
  billing/domain -> notification/infrastructure
  identity/domain -> billing/domain
  platform/shared -> billing/domain
  support -> billing/internal/*
~~~

Đây là **quy tắc phụ thuộc minh họa**, cần điều chỉnh theo kiến trúc thật. Không thể áp một hướng duy nhất cho mọi layer nếu hệ thống dùng modular monolith, plugin hoặc event-driven integration; mục tiêu là **các dependency được chủ đích và không tạo vòng**.

### 12.4. Test không chỉ kiểm tra “không import”

Một module có thể không import trực tiếp Billing nhưng vẫn gọi endpoint hoặc đọc event contract bị thay đổi. Bên cạnh static architecture test, cần:

- Contract tests cho API/event.
- Integration tests qua module boundary.
- Migration tests cho schema/data.
- Compatibility tests cho version được hỗ trợ.
- Failure tests cho timeout, retry, duplicate event và authorization.

## 13. Refactor theo từng bước: từ common bucket về module sở hữu

Không nên di chuyển toàn bộ package trong một PR lớn. Một lộ trình an toàn:

1. **Lập inventory**: export, consumer, dependency graph, owner và mức độ thay đổi.
2. **Phân loại API**: platform primitive, shared kernel, domain policy, adapter, internal helper.
3. **Chọn một nhóm có rủi ro cao**: ví dụ TaxPolicy đang được nhiều module import trực tiếp.
4. **Xác định owner mới**: module Billing sở hữu policy, hoặc một context được phê duyệt sở hữu hợp đồng.
5. **Tạo API/port mới** trong module đích với semantics rõ.
6. **Viết contract tests** cho behavior hiện tại và compatibility.
7. **Tạo adapter/facade tạm** nếu consumer ngoài chưa thể chuyển ngay.
8. **Chuyển từng consumer**; loại bỏ import sâu và nhánh xử lý theo loại package.
9. **Chặn dependency cũ** bằng lint/build rule khi migration đủ an toàn.
10. **Deprecate và loại bỏ export cũ** sau thời gian chuyển đổi.
11. **Đo lại blast radius/co-change** bằng một yêu cầu mới.

### 13.1. Expand–migrate–contract

~~~mermaid
flowchart LR
  A["Expand: thêm module-owned contract"] --> B["Migrate: chuyển consumer từng nhóm"]
  B --> C["Observe: contract, telemetry, lỗi"]
  C --> D["Contract: deprecate API cũ"]
  D --> E["Remove: bỏ export và dependency cũ"]
~~~

Trong giai đoạn chuyển tiếp, hai API có thể cùng tồn tại. Điều này có chi phí; hãy đặt **thời hạn, owner và tiêu chí xóa** để adapter tạm không trở thành một shared hub mới.

### 13.2. Ví dụ compatibility facade

~~~typescript
// API cũ được giữ tạm cho consumer chưa migrate.
/** @deprecated Use the Billing module's RenewalPolicy contract. */
export function calculateRenewal(
  subscription: LegacySubscription
): number {
  const decision = billingRenewalPolicy.decide(
    mapLegacySubscription(subscription)
  );
  return decision.kind === "CHARGE"
    ? decision.amountVnd
    : 0;
}
~~~

Đoạn này chỉ an toàn nếu API cũ **đã cam kết trả number và 0 có nghĩa tương thích với caller**. Nếu trước đây 0 bị hiểu là miễn phí, trong khi mới cần trạng thái SKIP, facade có thể giữ lỗi semantics. Khi đó cần **version API hoặc migrate caller trước**, không được tiếp tục che khác biệt bằng một số 0.

### 13.3. Di chuyển type không đồng nghĩa di chuyển dữ liệu

Nếu `Invoice` được chuyển từ shared vào Billing, DB schema hoặc serialized event có thể vẫn dùng tên cũ. Hãy tách:

- Di chuyển source type và import.
- Thay đổi JSON/event/database schema.
- Migration dữ liệu persisted.
- Version compatibility cho consumer ngoài.

Không đổi schema chỉ vì file TypeScript đã được chuyển. Ngược lại, không giả định schema không đổi nếu type rename đã ảnh hưởng serializer.

## 14. Khi nào nên giữ shared library?

Không phải mục tiêu là xóa hết package dùng chung. Có những trường hợp giữ lại là lựa chọn tốt.

### 14.1. Primitive kỹ thuật có semantics ổn định

Ví dụ:

- `Clock` interface cho test và time source.
- Logging/tracing contract.
- `Result<T, E>` hoặc kiểu lỗi cơ bản nếu toàn hệ thống thống nhất.
- Serialization primitive không mang domain policy.

Chúng nên có API nhỏ, không phụ thuộc module nghiệp vụ, và có owner/version rõ.

### 14.2. Shared kernel được đồng sở hữu

Nếu hai bounded context thực sự chia sẻ một khái niệm và chấp nhận thay đổi cùng nhau, shared kernel có thể giảm duplication. Cần:

- Danh sách model nằm trong shared kernel.
- Quy trình review liên team.
- Test tương thích giữa context.
- Versioning/deprecation rõ.
- Cơ chế giải quyết bất đồng về semantics.

Nếu một team liên tục phải thêm field để phục vụ context khác, hãy xem xét **ACL/adapter hoặc local model** thay vì để shared kernel phình ra.

### 14.3. Contract công khai của plugin/platform

Một platform có thể cần public interface để plugin implement. Giữ package chung khi nó là **extension contract ổn định**. Không đưa logic riêng của một plugin vào core contract; dùng capability riêng hoặc extension point có version.

### 14.4. Tránh duplicate code bằng cách chia sẻ đúng mức

Nếu hai module có cùng thuật toán thuần và cùng semantics, có thể:

- Đưa helper vào package kỹ thuật nhỏ, có test và owner.
- Giữ implementation riêng nếu owner có thể thay đổi độc lập và duplication chưa gây rủi ro.
- Dùng contract tests để đảm bảo hai implementation giữ cùng behavior mà không buộc chung dependency.

**DRY không có nghĩa mọi đoạn code giống nhau phải nằm trong cùng package.** Hai đoạn trùng nhau hôm nay có thể thuộc hai policy khác nhau và thay đổi theo hai lý do khác nhau.

## 15. Những bẫy khi tách shared library

### Bẫy A — Chuyển toàn bộ shared thành hàng chục package nhỏ

Chia mỗi file thành một package có thể tạo version, build và dependency overhead. Nhóm theo **capability, cohesion và owner**, không theo số lượng file.

### Bẫy B — Tạo một shared library mới có tên khác

Chuyển `@platform/shared` thành `@common/core` nhưng vẫn chứa TaxPolicy, Notification và UserPermission không giải quyết ownership. Tên mới không làm ranh giới mới.

### Bẫy C — Copy code sang từng module mà không kiểm tra semantics

Copy helper có thể tạo Duplicate Code. Trước khi chia sẻ, xác minh **quy tắc thật sự giống nhau**; nếu khác, tách policy và test theo domain.

### Bẫy D — Tách package nhưng giữ vòng phụ thuộc

Module Billing import Identity; Identity lại import Billing qua một contract khác. Đổi tên package không phá cycle. Hãy định nghĩa public contract và dependency direction rõ.

### Bẫy E — Đưa mọi interface vào contracts package

Một package contracts trung tâm có thể thành hub thứ hai nếu mọi module phải xin sửa ở đó. Interface nên thuộc **consumer cần nó hoặc provider công bố nó**, tùy kiến trúc và ownership.

### Bẫy F — Dùng một DTO cho mọi bounded context

DTO API, domain entity, persistence model và analytics projection có vòng đời khác nhau. Dùng chung một `User` hoặc `Invoice` có thể khiến thay đổi ở một context lan sang các context khác. Dùng adapter/mapping khi cần.

### Bẫy G — Tạo breaking change không có migration

Xóa export hoặc đổi hậu điều kiện làm plugin/consumer lỗi. Dùng deprecation, version, compatibility adapter và consumer tests.

### Bẫy H — Shared package biết consumer cụ thể

Những nhánh như `if (caller === "SUPPORT")` trong shared thường là dấu hiệu policy của consumer đã rò vào hub. Đưa quyết định về owner hoặc thiết kế capability rõ.

### Bẫy I — Chuyển mọi logic về module sở hữu nhưng quên transaction

Billing có thể cần cập nhật invoice và phát event. Khi tách Notification/Analytics ra, đừng giả định một transaction database có thể rollback event đã gửi. Cân nhắc outbox, idempotency và reconciliation.

### Bẫy J — Chia sẻ primitive nhưng không thống nhất semantics

Hai module cùng dùng `Money` nhưng một bên lưu minor unit, bên kia lưu major unit; hoặc một bên cho số âm để biểu diễn refund, bên kia không. Cùng tên type không đảm bảo tương thích.

### Bẫy K — Dựa vào số consumer để cấm sử dụng

Một package nền tảng có nhiều consumer là bình thường. Hãy dùng co-change, volatility, ownership và blast radius để xác định rủi ro.

### Bẫy L — Chỉ chạy unit test

Unit test package có thể xanh trong khi consumer import deep path, API schema hoặc event version bị phá. Cần contract/integration tests ở boundary.

### Bẫy M — Tách microservice để giải quyết một package

Module boundary không đồng nghĩa deployment boundary. Một modular monolith có thể có ranh giới package tốt mà không cần network, distributed transaction hay vận hành thêm service.

### Bẫy N — Giữ adapter tạm vô thời hạn

Compatibility facade có thể cần thiết, nhưng phải có owner, deprecation date, usage metric và tiêu chí xóa. Nếu không, nó trở thành API legacy vĩnh viễn.

## 16. Liên hệ với các code smell khác

| Smell | Cách shared hub làm nó xuất hiện | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Shotgun Surgery** | Một policy trong shared thay đổi làm nhiều module sửa | Có một quyết định bị lặp hoặc API quá volatile không? |
| **Duplicate Code** | Nhiều consumer copy helper vì shared contract không phù hợp | Logic có cùng semantics và owner không? |
| **Feature Envy** | Shared helper đọc sâu model của một module | Hành vi có thuộc module đó không? |
| **Large Class** | Một package/class gom nhiều capability và policy | Có nhiều lý do thay đổi, owner và release cadence không? |
| **Long Method** | Shared service có nhiều nhánh theo consumer | Có nên tách use case/policy theo trách nhiệm không? |
| **Middle Man** | Wrapper shared chỉ forward API của module khác | Nó có bảo vệ compatibility hoặc boundary thật không? |
| **Inappropriate Intimacy** | Consumer import internal types của shared và domain khác | Có thể dùng public contract nhỏ hơn không? |
| **Inconsistent Interfaces** | Shared type gom hành vi có semantics khác | Consumer có thể thay implementation mà không kiểm tra loại không? |
| **Parallel Inheritance Hierarchies** | Mỗi domain type kéo theo lớp đồng hành trong shared | Các trục thay đổi có bị ghép cứng không? |
| **Global Data** | Shared singleton chứa tenant/user/current policy mutable | State có bị chia sẻ sai giữa request không? |
| **Speculative Generality** | Common package chứa abstraction cho nhu cầu tương lai chưa có | Có consumer/hành vi thực chứng minh giá trị không? |

Không phải mọi vấn đề shared library đều là code smell ở mức class. Một package có thể là **architectural smell** do dependency direction hoặc ownership, ngay cả khi từng hàm đều ngắn và test xanh.

## 17. Bài tập đánh giá shared library

Với mỗi tình huống, hãy xác định **(1) consumer và dependency, (2) owner của rule, (3) bằng chứng hub quá lớn hay không, (4) phần nên giữ/tách, (5) test cần có**.

### Tình huống A — Shared có Money, Clock và TaxPolicy

Hai mươi module import package có `Money`, `Clock` và `TaxPolicy`. Money/Clock ổn định; TaxPolicy thay đổi theo Billing mỗi tháng, kéo mọi module nâng version.

**Gợi ý:** Không xóa toàn bộ shared. Giữ primitive ổn định nếu semantics chung; đưa TaxPolicy về Billing hoặc public contract phù hợp. Đo co-change và version bump trước/sau.

### Tình huống B — Notification helper được dùng bởi mọi module

Shared có `sendNotification(user, template, channel)` với nhánh `if` theo từng consumer và logic retry khác nhau.

**Gợi ý:** Xác định Notification có sở hữu năng lực gửi hay không. Consumer nên gọi NotificationPort/public API; policy retry, template và channel thuộc Notification. Test idempotency, error mapping và contract.

### Tình huống C — User type dùng chung giữa Identity và Support

Support chỉ cần `userId`, `displayName`, `status`, nhưng import toàn bộ User aggregate có password metadata và permission policy.

**Gợi ý:** Công bố query/read model tối thiểu hoặc adapter chuyển Identity contract thành Support model. Không chia sẻ toàn bộ aggregate nếu consumer không cần.

### Tình huống D — Analytics event được nhiều module phát

Mọi module import một `AnalyticsEvent` chung. Event schema có version và owner; producer/consumer contract test đã có.

**Gợi ý:** Đây có thể là contract chung hợp lệ. Giữ schema/version rõ, tránh để Analytics package chứa domain policy của producer.

### Tình huống E — Shared package chỉ có ba consumer nhưng release luôn đồng bộ

Mỗi lần đổi `calculateRenewal()`, ba consumer phải nâng version và deploy cùng lúc dù hai consumer chỉ dùng `formatDate()`.

**Gợi ý:** Đây là release coupling có ý nghĩa. Tách package/capability theo lifecycle hoặc public API; không dùng số consumer thấp để bỏ qua rủi ro.

### Tình huống F — Logging package có 40 consumer

Package chỉ cung cấp logging/tracing interface ổn định, không chứa domain type và có compatibility policy.

**Gợi ý:** Fan-in cao có thể đúng. Theo dõi breaking behavior và performance, nhưng không cần phân rã chỉ để giảm số import.

### Tình huống G — Shared imports Billing để kiểm tra quyền

Shared permission helper nhận `BillingAccount` concrete; Billing lại import shared.

**Gợi ý:** Có nguy cơ circular dependency và sai owner. Đưa policy về Billing nếu là rule Billing; nếu Identity sở hữu authorization, công bố contract và dùng adapter/reference nhỏ.

### Tình huống H — Tách shared thành 15 package nhưng vẫn cùng version

Các package mới phụ thuộc lẫn nhau và một thay đổi nhỏ vẫn yêu cầu publish tất cả.

**Gợi ý:** Chia vật lý chưa tạo độc lập. Kiểm tra package graph, release pipeline, API coupling và dependency direction; hợp nhất lại các package có cùng owner nếu cần.

### Tình huống I — Shared Money có semantics khác nhau

Billing dùng VND nguyên; Analytics dùng decimal để tính trung bình; Support chỉ hiển thị chuỗi tiền.

**Gợi ý:** Có thể chia sẻ currency/formatting contract hoặc value object nếu thống nhất; không ép một representation duy nhất vào mọi use case. Adapter/query model có thể phù hợp.

### Tình huống J — Một module cần sửa contract chung

Billing cần thêm `taxPolicyVersion` vào invoice public API; Support không dùng field nhưng consumer SDK vẫn phải rebuild.

**Gợi ý:** Đây là API coupling có thể hợp lệ nếu invoice contract do Billing sở hữu, nhưng cần xem package release granularity. Tách Billing API khỏi common package nếu một module thay đổi liên tục kéo consumer không liên quan.

### Tình huống K — Cùng code, khác owner

Identity và Subscription đều có helper kiểm tra trạng thái active với code giống nhau nhưng semantics khác: user active và subscription active.

**Gợi ý:** Không gộp chỉ vì code giống. Kiểm tra định nghĩa, lifecycle và hậu điều kiện; duplication có thể có chủ đích để giữ domain independence.

### Tình huống L — Shared kernel có hai team đồng sở hữu

Hai context dùng cùng `TenantId` và cùng contract validation; có review chung, versioning và contract tests.

**Gợi ý:** Shared kernel có thể hợp lệ. Theo dõi governance và thay đổi semantics; nếu một context cần biến thể riêng, map tại boundary thay vì mở rộng shared vô hạn.

## 18. Mẫu đánh giá trước/sau refactor

~~~text
Package nghi vấn:
- @platform/shared

Consumer:
- Identity
- Billing
- Subscription
- Support
- Analytics
- Notification

Nhóm export:
- Platform primitive:
- Shared kernel:
- Domain policy:
- Adapter/integration:
- Internal helper:

Bằng chứng hiện tại:
- Fan-in:
- Fan-out:
- Co-change:
- Release coupling:
- Public API surface:
- Circular dependency:
- Consumer-specific branches:
- Owner của từng export:

Yêu cầu thay đổi dùng để kiểm chứng:
- Mô tả:
- Rule owner:
- Consumer bị ảnh hưởng hợp lệ:
- Điểm sửa logic dự kiến:
- Contract/migration/test cần cập nhật:

Quyết định:
- Giữ:
- Di chuyển:
- Tách public contract:
- Deprecate:

Kết quả sau refactor:
- Consumer đã migrate:
- Import nội bộ còn lại:
- Số điểm ra quyết định:
- Co-change/release coupling:
- Test/fitness function:
- Rủi ro còn lại:
~~~

Mẫu này giúp review có thể kiểm chứng. Nếu không đo được co-change hoặc không có lịch sử PR đủ dài, ghi **chưa có dữ liệu** thay vì tự điền con số.

## 19. Quy trình áp dụng trong dự án thật

1. **Chọn package nghi vấn** dựa trên nhiều dấu hiệu, không chỉ tên `shared` hoặc số consumer.
2. **Đọc public API và dependency graph**; xác định direct/transitive consumers và deep imports.
3. **Lập inventory từng export**: capability, semantics, owner, volatility, release cadence.
4. **Phân tích change history**: thay đổi nào buộc consumer không liên quan nâng version hoặc sửa logic?
5. **Phân biệt platform primitive, shared kernel và domain policy**; không gộp chúng thành một nhóm.
6. **Chọn một yêu cầu thay đổi thực** để dự đoán blast radius và điểm ra quyết định.
7. **Thiết kế boundary đích**: module-owned contract, port, adapter, public API và version.
8. **Viết contract/architecture tests** trước khi chuyển consumer.
9. **Migrate từng nhóm consumer** theo expand–migrate–contract, giữ compatibility khi cần.
10. **Chặn deep import/cycle** bằng tooling hoặc build rules phù hợp.
11. **Đo lại** fan-in/fan-out, co-change, release coupling, số logic owner và incident.
12. **Đánh giá bằng một yêu cầu khác** để tránh thiết kế chỉ tối ưu cho case đầu tiên.

Không cần tách package nếu ranh giới chưa rõ hoặc chi phí chuyển đổi vượt lợi ích. Có thể bắt đầu bằng **public API nhỏ hơn, owner rõ hơn và cấm import internal path**, sau đó di chuyển domain policy theo từng bước.

## 20. Checklist cuối bài

- [ ] Tôi đã xác định shared library cung cấp **một capability cohesive** hay gom nhiều domain policy?
- [ ] Mỗi export có **owner và lý do tồn tại** rõ không?
- [ ] Fan-in cao có đi kèm co-change, release coupling hoặc blast radius cao không?
- [ ] Consumer có import deep path hoặc concrete model nội bộ của module khác không?
- [ ] Shared package có import ngược consumer hoặc tạo circular dependency không?
- [ ] Public API có được kiểm soát, version hóa và có deprecation policy không?
- [ ] Các type dùng chung có **cùng semantics**, không chỉ cùng tên hoặc shape không?
- [ ] Domain policy đã được đặt ở module sở hữu, hay đang nằm trong `common` vì tiện import?
- [ ] Có consumer-specific branches hoặc flags trong shared không?
- [ ] Shared kernel có governance và owner chung thực sự không?
- [ ] Có thể giữ primitive ổn định mà tách domain policy biến động không?
- [ ] Port/adapter có bảo vệ dependency direction và không lộ implementation không?
- [ ] Contract tests, consumer tests và architecture fitness functions có bảo vệ boundary không?
- [ ] Migration có expand–migrate–contract, compatibility window và tiêu chí xóa API cũ không?
- [ ] Transaction, event, retry và idempotency có được thiết kế đúng khi tách module không?
- [ ] Một yêu cầu thay đổi mới có cho thấy **ít quyết định bị lặp và ít consumer không liên quan bị kéo theo** không?
- [ ] Thiết kế sau refactor có tránh tạo thêm một common hub khác hoặc quá nhiều package nhỏ không?

**Điều cần nhớ:** Một shared library tốt không phải thư viện có ít consumer; nó là thư viện có **một trách nhiệm, contract và owner rõ**, dù nhiều module cùng dùng. Khi nó chứa nhiều domain policy, có co-change và release coupling lớn, trở thành nơi consumer import nội bộ của nhau, hãy xem lại ranh giới. Giữ primitive và shared kernel có chủ đích; trả policy về module sở hữu; dùng port, adapter và public contract để kết nối. Kiểm chứng bằng **dependency graph, lịch sử thay đổi, test và một yêu cầu mới**. Mục tiêu là giảm blast radius và số quyết định bị phân tán, đồng thời giữ đúng semantics, compatibility và khả năng triển khai của từng module.
