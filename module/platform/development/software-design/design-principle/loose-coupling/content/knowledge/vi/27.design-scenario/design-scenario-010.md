# Tái cấu trúc thư viện dùng chung khiến nhiều nhóm phải phát hành đồng thời

Một thư viện dùng chung ban đầu giúp các nhóm tránh sao chép code và thống nhất cách trao đổi dữ liệu. Nhưng khi package đó chứa nhiều loại model, utility và implementation không cùng vòng đời, một thay đổi nhỏ có thể buộc nhiều nhóm nâng version, sửa code và phát hành đồng thời. Các service vẫn có pipeline riêng, nhưng quyền tự chủ phát hành chỉ tồn tại trên sơ đồ.

Tình huống này xảy ra tại một nền tảng thương mại điện tử. Checkout, Billing, Fulfillment và Analytics cùng phụ thuộc vào package `company-common`. Package chứa Order, Customer, Money, database entity, HTTP client, event DTO và các helper. Mỗi lần một nhóm thay đổi một phần, những nhóm khác phải kiểm tra ảnh hưởng vì package được phát hành như một đơn vị và public API đã trở thành hợp đồng chung không có owner rõ.

Bài học này đặt người học vào vai trò kiến trúc sư cùng các nhóm xác định nguyên nhân release coupling, chọn ranh giới package phù hợp, thiết kế migration không làm gián đoạn consumer và đánh giá chi phí của việc tách. Trọng tâm là quyết định dựa trên dependency graph, ownership và thay đổi thực tế; không phải chia package càng nhỏ càng tốt.

## 1. Tình huống: một thư viện, nhiều nhóm phát hành cùng nhau

### 1.1. Bối cảnh tổ chức và hệ thống

Nền tảng có bốn nhóm sản phẩm và một nhóm nền tảng:

| Nhóm | Thành phần sở hữu | Nhu cầu chính |
|---|---|---|
| Checkout | Checkout API và Order Application | Tạo đơn, tính số tiền phải trả, phát lệnh thanh toán |
| Billing | Billing Service | Ghi nhận khoản phải thu, đối soát và hoàn tiền |
| Fulfillment | Fulfillment Service | Giữ hàng, đóng gói và giao hàng |
| Analytics | Reporting Pipeline | Nhận sự kiện, tổng hợp doanh thu và vận hành báo cáo |
| Platform | Common packages và CI tooling | Duy trì thư viện nền tảng và pipeline |

Mỗi nhóm triển khai service riêng. Tuy nhiên, các nhóm đều import `@company/common`, hiện được build và publish như một package duy nhất. Package này có một version và một release owner thuộc Platform.

### 1.2. Cấu trúc thư viện hiện tại

~~~text
packages/
  company-common/
    src/
      domain/
        Order.ts
        Customer.ts
        Money.ts
      persistence/
        BaseEntity.ts
        OrderEntity.ts
      api/
        CheckoutRequest.ts
        BillingResponse.ts
      events/
        OrderConfirmed.ts
      infrastructure/
        HttpClient.ts
        RetryPolicy.ts
      utilities/
        DateFormat.ts
        StringHelper.ts
    package.json
    index.ts

services/
  checkout/
  billing/
  fulfillment/
  analytics/
~~~

Một package đang chứa ít nhất năm loại trách nhiệm:

- Khái niệm domain được nhiều thành phần sử dụng.
- Entity và chi tiết mapping persistence.
- DTO phục vụ API cụ thể.
- Event schema được producer/consumer trao đổi.
- HTTP utility và policy hạ tầng.

Các thành phần này có consumer, owner, rủi ro và nhịp thay đổi khác nhau. Việc phát hành chung khiến thay đổi của một nhóm tác động tới lịch phát hành của các nhóm còn lại.

### 1.3. Dependency graph hiện tại

~~~mermaid
flowchart TD
    CHECKOUT[Checkout Team] --> COMMON[company-common]
    BILLING[Billing Team] --> COMMON
    FULFILLMENT[Fulfillment Team] --> COMMON
    ANALYTICS[Analytics Team] --> COMMON
    PLATFORM[Platform Team] --> COMMON
    COMMON --> ORM[ORM / Persistence]
    COMMON --> HTTP[HTTP Client]
    COMMON --> EVENT[Event DTOs]
    COMMON --> DOMAIN[Shared Domain Models]
~~~

Sơ đồ cho thấy mọi nhóm cùng phụ thuộc vào một đơn vị phát hành. Một thay đổi trong `OrderEntity` có thể kéo theo version mới của Checkout dù Checkout chỉ cần `Money`; một thay đổi HTTP retry có thể buộc Analytics nâng package dù Analytics chỉ dùng `OrderConfirmed`.

### 1.4. Triệu chứng đã quan sát

Trong ba tháng gần đây, các nhóm ghi nhận:

- Checkout thường phải chờ Billing nâng `company-common` trước khi phát hành.
- Fulfillment giữ một nhánh tương thích riêng vì `Order` được thêm field bắt buộc.
- Analytics chỉ dùng event DTO nhưng phải cài cả ORM và HTTP dependency.
- Platform phải điều phối release của package dù thay đổi chỉ phục vụ một nhóm.
- Rollback package mới không đơn giản vì một consumer đã dùng schema mới.
- Pull request cho package thường có nhiều reviewer không cùng sở hữu capability.

Đây là dấu hiệu release coupling, nhưng chưa đủ để kết luận cách chia package cụ thể. Cần thu thập bằng chứng về consumer, dependency và semantics trước khi chọn phương án.

## 2. Sự kiện kích hoạt: một thay đổi nhỏ tạo ra release lớn

### 2.1. Yêu cầu thay đổi

Billing cần hỗ trợ tiền tệ có số chữ số thập phân khác nhau và quy tắc làm tròn theo thị trường. Hiện `Money` trong `company-common` giả định mọi currency dùng hai chữ số thập phân:

~~~ts
export class Money {
  constructor(
    readonly minorUnits: number,
    readonly currency: string,
  ) {}

  toMajorUnits(): number {
    return this.minorUnits / 100;
  }
}
~~~

Billing cần bổ sung currency metadata và rounding policy. Nhóm đề xuất thêm tham số vào constructor:

~~~ts
new Money(amount, currency, decimalPlaces, roundingMode);
~~~

Thay đổi này tác động đến các consumer đang gọi constructor cũ, các mapper persistence, API serializer và test fixture. Một số nhóm muốn đổi model ngay; nhóm khác cần giữ compatibility trong khi dữ liệu cũ được chuyển đổi.

### 2.2. Lịch phát hành bị ảnh hưởng

| Nhóm | Việc phải làm theo đề xuất ban đầu | Hệ quả |
|---|---|---|
| Billing | Sửa Money và logic làm tròn | Chờ package version mới |
| Checkout | Sửa constructor, tính tổng và test | Phải phát hành cùng đợt |
| Fulfillment | Sửa mapping Order và test | Chờ kiểm tra compatibility |
| Analytics | Cập nhật event parser | Dù không dùng rounding policy |
| Platform | Build, publish và thông báo version | Điều phối release chung |

Nếu tất cả nhóm phải sửa vì họ dùng cùng một implementation Money và semantics thật sự thay đổi, một phần phối hợp là hợp lý. Nhưng nếu Analytics bị ảnh hưởng chỉ vì event DTO và Money được phát hành trong cùng package, đó là coupling do packaging.

### 2.3. Xác định vấn đề trước khi thiết kế lại

Hãy phân loại nguyên nhân:

1. **Semantic coupling:** nhiều consumer thực sự cần cùng một quy tắc và phải thống nhất cách diễn giải.
2. **API coupling:** consumer phụ thuộc vào public API hoặc constructor đã thay đổi.
3. **Package/release coupling:** các capability không liên quan bị phát hành như một đơn vị.
4. **Implementation coupling:** consumer phụ thuộc vào entity, ORM hoặc helper nội bộ.
5. **Data coupling:** nhiều service cùng đọc/ghi một schema hoặc representation.
6. **Coordination coupling:** quy trình tổ chức yêu cầu mọi nhóm review và deploy cùng lúc dù kỹ thuật không bắt buộc.

Tách package có thể giải quyết package/release coupling, nhưng không tự giải quyết semantic coupling hoặc data ownership.

## 3. Thu thập bằng chứng trước khi tái cấu trúc

### 3.1. Lập bản đồ consumer theo capability

Không chỉ tìm import của package chung; cần xác định từng consumer dùng symbol nào và dùng với mục đích gì.

| Symbol trong package | Checkout | Billing | Fulfillment | Analytics |
|---|---|---|---|---|
| Money | Dùng để tính giá | Dùng để ghi nhận và làm tròn | Không dùng | Dùng để tổng hợp |
| Order | Dùng domain/application model | Dùng order reference | Dùng thông tin fulfillment | Không dùng |
| OrderEntity | Không dùng | Không dùng | Không dùng | Không dùng |
| OrderConfirmed | Có thể publish | Có thể consume | Consume | Consume |
| HttpClient | Không dùng trực tiếp | Không dùng trực tiếp | Không dùng trực tiếp | Không dùng trực tiếp |
| DateFormat | Dùng | Dùng | Dùng | Dùng |

Bảng này là ví dụ ban đầu. Khi khảo sát repository, hãy xác minh cả import trực tiếp, transitive dependency, reflection, generated client và runtime usage.

### 3.2. Phân biệt dependency trực tiếp và bắc cầu

Một nhóm có thể import một symbol từ package nhưng không cần toàn bộ implementation của package. Kiểm tra:

- Consumer import những public export nào.
- Manifest có khai báo dependency nào.
- Dependency nào chỉ bị kéo vào bắc cầu.
- Code nào chỉ dùng trong test.
- Có runtime dependency nào được load dù consumer không gọi không.
- Có package con hoặc subpath export nào đã tồn tại nhưng chưa được sử dụng không.

Không kết luận consumer bị coupling vào ORM chỉ vì ORM xuất hiện trong lockfile. Cần biết ORM có bắt buộc trong build/runtime artifact và có làm tăng rủi ro hoặc chi phí không.

### 3.3. Đo release coupling

Thu thập lịch sử phát hành:

| Bằng chứng | Cách ghi nhận |
|---|---|
| Số consumer nâng version theo một release | Đếm consumer thực sự phải cập nhật |
| Số service deploy trong cùng cửa sổ | Phân biệt bắt buộc và chỉ thuận tiện |
| Breaking change | Ghi contract/API/schema bị phá |
| Thời gian chờ nhóm khác | Person-hours và elapsed time tách riêng |
| Rollback coordination | Có thể rollback riêng từng consumer không |
| Consumer chưa nâng cấp | Phiên bản cũ còn được hỗ trợ trong bao lâu |

Một package release có nhiều consumer nâng version không tự chứng minh coupling xấu. Có thể một contract chung thay đổi có chủ đích. Hãy xem consumer nào cần capability thay đổi và consumer nào bị kéo theo chỉ vì package boundary quá rộng.

### 3.4. Xác định owner cho từng khái niệm

Đặt câu hỏi:

- Ai quyết định semantics của Money?
- Ai sở hữu vòng đời Order?
- Ai công bố event OrderConfirmed?
- Ai sở hữu persistence entity?
- Ai chịu trách nhiệm HTTP retry policy?
- Nhóm nào có quyền deprecate và xóa API?

Nếu một symbol không có owner rõ, tách package có thể chỉ phân tán sự mơ hồ sang nhiều nơi. Cần xác định ownership trước hoặc cùng lúc với việc tách.

## 4. Chọn ranh giới đích

### 4.1. Nhóm theo capability và vòng đời

Một cấu trúc đích có thể là:

~~~text
packages/
  money/
    src/
      Money.ts
      Currency.ts
      RoundingPolicy.ts
  order-contracts/
    src/
      OrderReference.ts
      OrderConfirmed.ts
  checkout-domain/
    src/
      Order.ts
  billing-domain/
    src/
      Invoice.ts
  persistence-adapters/
    src/
      OrderEntity.ts
      OrderMapper.ts
  http-platform/
    src/
      HttpTransport.ts
      RetryPolicy.ts

services/
  checkout/
  billing/
  fulfillment/
  analytics/
~~~

Không phải mọi folder đều cần là package độc lập. Có thể dùng package boundary cho capability có owner, API và release lifecycle riêng; các helper nội bộ vẫn có thể ở trong module ứng dụng.

### 4.2. Đưa domain contract về nơi có ownership phù hợp

Money có thể là shared value object nếu các consumer thực sự dùng cùng semantics và có cơ chế quản lý thay đổi. Nhưng Order aggregate thuộc về bounded context sở hữu vòng đời Order. Các context khác có thể cần OrderReference hoặc OrderSummary riêng.

Ví dụ:

~~~ts
// money package
export type CurrencyCode = string;

export interface CurrencyDefinition {
  code: CurrencyCode;
  minorUnitDigits: number;
}

export interface RoundingPolicy {
  round(value: number, currency: CurrencyDefinition): number;
}

export class Money {
  constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode,
  ) {}
}
~~~

Trong thực tế, cần quyết định rõ Money lưu major/minor units, precision và arithmetic semantics. Không chia sẻ một class Money nếu mỗi bounded context có cách làm tròn hoặc định nghĩa số tiền khác nhau.

### 4.3. Tách event contract khỏi domain implementation

OrderConfirmed là thông điệp được consumer nhận. Nó không cần import Order aggregate hoặc ORM entity:

~~~ts
export type OrderConfirmedV1 = Readonly<{
  eventId: string;
  orderId: string;
  customerId: string;
  totalMinorUnits: string;
  currency: string;
  occurredAt: string;
}>;
~~~

Dùng string cho số nguyên lớn và timestamp có định dạng rõ có thể giúp contract ổn định qua nhiều ngôn ngữ/runtime. Cần xác định đơn vị tiền, timezone, schema version và semantics của event.

Producer sở hữu việc phát event đúng thời điểm; consumer chỉ phụ thuộc vào schema công khai và xử lý idempotent.

### 4.4. Giữ persistence entity trong adapter của owner

`OrderEntity` và ORM mapping không nên nằm trong package mà mọi consumer phải import. Persistence adapter thuộc service sở hữu dữ liệu.

Nếu Fulfillment cần thông tin đơn, nó dùng API hoặc event contract do Order owner công bố. Nó không cần import entity hoặc truy cập trực tiếp bảng của Order.

### 4.5. Giữ HTTP implementation ở infrastructure

`HttpClient` và retry policy tổng quát chỉ nên dùng chung nếu có capability platform thực sự gắn kết và owner rõ. Các policy liên quan nghiệp vụ như retry payment authorization hoặc retry đọc catalog có thể khác nhau; không gom chúng vào một retry helper dùng chung với semantics mơ hồ.

## 5. Quyết định kiến trúc: các phương án và trade-off

### 5.1. Phương án A — Giữ package, chia public subpath

Ví dụ:

~~~ts
import { Money } from "@company/common/money";
import { OrderConfirmedV1 } from "@company/common/order-contracts";
~~~

**Ưu điểm:**

- Ít thay đổi manifest và pipeline.
- Có thể cô lập import path.
- Phù hợp như bước chuyển tiếp.
- Dễ duy trì một repository.

**Hạn chế:**

- Nếu vẫn phát hành cùng một package version, release coupling còn tồn tại.
- Dependency graph package có thể vẫn chứa ORM/HTTP.
- Ownership có thể vẫn chung.
- Một breaking change có thể tiếp tục buộc mọi consumer nâng version.

Chọn phương án này khi mục tiêu trước mắt là làm rõ API và giảm import không cần thiết, trong khi chưa cần independent release.

### 5.2. Phương án B — Tách package theo capability

Ví dụ `@company/money`, `@company/order-contracts`, `@company/http-platform`.

**Ưu điểm:**

- Version và release có thể độc lập.
- Consumer chỉ khai báo package cần dùng.
- Ownership và dependency graph rõ hơn.
- Dependency bắc cầu không liên quan có thể được loại bỏ.

**Hạn chế:**

- Tăng số manifest, pipeline, version và package governance.
- Có thể tạo dependency graph quá phân mảnh.
- Cần migration và compatibility exports.
- Nếu semantics vẫn chung và thay đổi đồng thời, coordination vẫn cần thiết.

Chọn khi capability có owner, consumer và lifecycle khác nhau đủ rõ để có lợi ích phát hành độc lập.

### 5.3. Phương án C — Modular monolith cho phần thay đổi cùng nhau

Một số module có thể ở cùng một deployable nếu chúng thường thay đổi cùng nhau và chưa cần scale/deploy độc lập. Giữ module boundary rõ trong một ứng dụng có thể đơn giản hơn tạo thêm service/package.

Chọn khi:

- Ranh giới nghiệp vụ chưa ổn định.
- Cùng một team sở hữu toàn bộ capability.
- Các module cần transaction hoặc workflow nội bộ chặt.
- Chi phí vận hành nhiều service không có lợi ích tương xứng.

Modular monolith không có nghĩa quay lại shared dumping ground. Vẫn cần public API và dependency rule giữa module.

### 5.4. Bảng quyết định

| Tiêu chí | A: Subpath | B: Package theo capability | C: Modular monolith |
|---|---|---|---|
| Release độc lập | Thấp nếu vẫn một package | Cao nếu pipeline/version độc lập | Không độc lập ở deploy level |
| Ownership | Có thể cải thiện một phần | Rõ nếu gán owner | Rõ ở module boundary |
| Build/pipeline complexity | Thấp | Cao hơn | Thường thấp hơn |
| Dependency isolation | Tùy cấu hình package | Tốt nếu manifest tách đúng | Dựa vào module rules |
| Phù hợp khi | Bước chuyển tiếp | Lifecycle khác nhau rõ | Capability thường thay đổi cùng nhau |

Không có phương án mặc định tốt nhất. Quyết định phải dựa trên chi phí coordination hiện tại, nhu cầu deploy, ownership và khả năng quản lý package.

## 6. Kế hoạch migration không làm gián đoạn consumer

### 6.1. Nguyên tắc

- Không xóa public API trước khi biết consumer đang dùng.
- Không yêu cầu tất cả nhóm đổi import cùng một ngày nếu có thể chuyển dần.
- Không để package mới phụ thuộc ngược vào package cũ theo cách kéo nguyên monolith.
- Giữ semantics ổn định trong quá trình chuyển.
- Mỗi bước có kiểm thử và cách rollback.
- Có owner cho từng package mới và compatibility window.

### 6.2. Giai đoạn 1 — Lập bản đồ và đóng băng API mới

1. Thu thập import, package manifest và runtime usage.
2. Gán owner cho Money, Order contracts, event schemas, persistence và HTTP utilities.
3. Xác định consumer hiện tại và phiên bản được hỗ trợ.
4. Tạm dừng thêm capability không liên quan vào `company-common`.
5. Công bố kế hoạch migration và chính sách deprecation.

Đầu ra: dependency map, owner map và danh sách API sẽ được chuyển.

### 6.3. Giai đoạn 2 — Tạo package mới và compatibility facade

Tạo package mới cho capability đã xác định. Trong giai đoạn chuyển, package cũ có thể re-export API mới:

~~~ts
// @company/common/src/money/index.ts
export {
  Money,
  type CurrencyDefinition,
  type CurrencyCode,
} from "@company/money";
~~~

Compatibility facade giúp consumer cũ tiếp tục build trong khi nhóm chuyển import. Cần lưu ý facade không nên kéo lại dependency implementation cũ hoặc làm package mới phụ thuộc vào common theo chiều ngược.

### 6.4. Giai đoạn 3 — Migrate từng consumer

Ví dụ thứ tự:

1. Billing chuyển sang `@company/money` và bổ sung test precision/rounding.
2. Checkout chuyển sang `@company/money`, xác minh total và payment amount.
3. Fulfillment chuyển sang OrderReference/OrderConfirmed contract, bỏ import OrderEntity.
4. Analytics chuyển sang event contract và kiểm tra parser.
5. Các consumer còn lại được chuyển theo usage đã đo.

Thứ tự không nhất thiết cố định. Chọn consumer có rủi ro thấp và owner sẵn sàng; giữ khả năng chạy song song version cũ/mới trong thời gian cần thiết.

### 6.5. Giai đoạn 4 — Deprecate và quan sát

- Đánh dấu API cũ deprecated.
- Ghi version dự kiến loại bỏ.
- Theo dõi package usage và build telemetry.
- Chạy consumer contract tests.
- Xác nhận không còn runtime import hoặc dynamic loading.
- Thông báo trước khi xóa.

Không dựa chỉ vào code search nếu có plugin hoặc reflection. Kiểm tra artifact và telemetry khi hệ thống có các dạng usage động.

### 6.6. Giai đoạn 5 — Contract và xóa phần cũ

Chỉ xóa export cũ khi:

- Consumer được hỗ trợ đã migrate.
- Compatibility window đã kết thúc.
- Contract verification pass.
- Build và deploy đã xác nhận.
- Có rollback plan hoặc release tương thích.
- Owner của package và consumer đồng ý.

Sau khi xóa, đo lại dependency graph và kiểm tra package cũ không còn là dependency bắc cầu của consumer.

## 7. Versioning và compatibility

### 7.1. Chọn mô hình version phù hợp

Package theo capability có thể dùng semantic versioning:

- Patch: sửa lỗi không phá contract.
- Minor: thêm API tương thích.
- Major: thay đổi breaking có migration path.

Không tăng major chỉ vì code nội bộ đổi nếu public contract không đổi. Ngược lại, đổi semantics hoặc đơn vị dữ liệu có thể là breaking change dù kiểu dữ liệu không đổi.

### 7.2. Expand-and-contract cho contract chung

Với schema event hoặc API:

1. Expand producer để hỗ trợ field mới mà vẫn giữ field cũ.
2. Cập nhật consumer để đọc field mới.
3. Theo dõi consumer cũ và dữ liệu còn dùng field cũ.
4. Chuyển producer sang chỉ ghi field mới khi an toàn.
5. Xóa field cũ sau compatibility window.

Nếu field mới thay đổi semantics, không chỉ thêm optional field rồi giả định tương thích. Cần version hoặc một contract mới.

### 7.3. Consumer-driven contract

Mỗi consumer công bố tương tác cần thiết. Provider kiểm tra implementation của mình đáp ứng các contract còn được hỗ trợ.

Contract test nên xác minh:

- Field bắt buộc/optional.
- Đơn vị và precision.
- Enum/status semantics.
- Error response.
- Serialization.
- Compatibility giữa các version.
- Event ordering/idempotency nếu có.

Contract test không thay thế integration test cho database hoặc broker thật; chúng bổ sung bằng chứng ở ranh giới producer-consumer.

### 7.4. Tránh version coupling giả tạo

Nếu mọi package mới vẫn bị publish với cùng một version train và consumer phải nâng tất cả, việc tách package có thể chưa giảm release coupling. Có thể giữ chung version khi đó là quyết định có chủ đích, nhưng không nên quảng bá independent release nếu pipeline không hỗ trợ nó.

## 8. CI/CD và quy trình phát hành sau tách

### 8.1. Build theo dependency graph

Pipeline nên build/test package bị ảnh hưởng cùng các consumer phụ thuộc cần thiết. Tránh build toàn bộ monorepo cho mọi thay đổi nếu graph cho phép xác định phạm vi đáng tin cậy.

Tuy nhiên, build selective phải có kiểm soát: thay đổi ở shared contract cần chạy consumer contract test và compatibility check liên quan.

### 8.2. Publish độc lập nhưng có kiểm soát

Mỗi package có thể có:

- Owner và CODEOWNERS.
- Version/changelog.
- Public API review.
- Build và test riêng.
- Dependency policy.
- Security/license scan.
- Release notes.
- Deprecation policy.

Độc lập phát hành không có nghĩa không cần thông báo consumer. Nó có nghĩa consumer không bị buộc nâng package không liên quan.

### 8.3. Release train cho thay đổi có chủ đích

Một số thay đổi cần phối hợp thật, ví dụ chuyển đổi event semantics hoặc migration dữ liệu. Có thể dùng release train có thời hạn, compatibility window và thứ tự rollout rõ.

Không nên duy trì release train cho mọi patch của shared library. Chỉ phối hợp khi contract hoặc workflow thật sự đòi hỏi.

## 9. Chi phí, rủi ro và tiêu chí thành công

### 9.1. Chi phí cần tính

| Nhóm chi phí | Ví dụ |
|---|---|
| Thiết kế | Phân tích capability, owner và dependency graph |
| Migration | Tạo package, chuyển import, mapper và compatibility facade |
| Test | Unit, contract, integration và build matrix |
| CI/CD | Pipeline, versioning, artifact publishing |
| Governance | CODEOWNERS, review, changelog, deprecation |
| Vận hành | Theo dõi version, dependency và rollback |
| Coordination | Thông báo, review và hỗ trợ consumer |

Tách package có thể làm chi phí ban đầu tăng. Cần so sánh với chi phí release coordination, thời gian chờ và rủi ro thay đổi hiện tại.

### 9.2. Chỉ số theo dõi

- Số consumer phải nâng version cho một thay đổi không liên quan.
- Tỷ lệ release cần nhiều nhóm deploy đồng thời.
- Thời gian từ merge đến phát hành của từng capability.
- Số breaking change và consumer bị ảnh hưởng.
- Số dependency bắc cầu không được sử dụng.
- Số package có owner và compatibility policy rõ.
- Thời gian migrate consumer.
- Số lỗi do schema/API incompatibility.
- Khả năng rollback một consumer hoặc package riêng.

Không đặt mục tiêu “mọi service phát hành hoàn toàn độc lập”. Một số contract chung cần quản trị và phối hợp. Đo xem phối hợp nào là bắt buộc bởi nghiệp vụ và phối hợp nào chỉ do packaging.

### 9.3. Tiêu chí thành công

Migration có tiến triển khi:

- Mỗi capability có owner rõ.
- Consumer chỉ phụ thuộc package cần thiết.
- Persistence entity và vendor implementation không bị export cho mọi consumer.
- Thay đổi riêng của Billing không kéo Analytics nâng package không liên quan.
- Contract chung có versioning và test.
- Package mới không tạo dependency cycle.
- Release pipeline có thể phát hành capability độc lập khi phù hợp.
- Chi phí phối hợp và thời gian chờ giảm mà độ tin cậy không giảm.

## 10. Tình huống quyết định và câu hỏi thảo luận

### 10.1. Quyết định 1: Money có nên là package dùng chung?

Billing, Checkout và Analytics đều cần số tiền. Nhưng Billing có rounding policy theo currency, Checkout cần số tiền phải thu, Analytics cần tổng hợp theo snapshot.

Hãy xác định:

- Các nhóm có cùng semantics Money không?
- Ai sở hữu precision và rounding policy?
- Analytics có cần domain Money hay chỉ cần event field?
- Có thể tách Money value object khỏi report DTO không?
- Thay đổi nào cần consumer cùng nâng cấp?

Một lựa chọn có thể là package Money nhỏ chứa arithmetic semantics ổn định, trong khi event/report DTO thuộc các contract riêng. Nếu rounding policy khác nhau theo bounded context, không ép tất cả dùng chung một policy.

### 10.2. Quyết định 2: Order có nên nằm trong common?

Order aggregate sở hữu vòng đời đơn hàng. Fulfillment và Billing cần một phần dữ liệu Order.

Hãy xác định:

- Consumer có cần toàn bộ aggregate không?
- Có thể dùng OrderReference, OrderConfirmed event hoặc OrderSummary không?
- Ai sở hữu schema và trạng thái Order?
- Consumer có đang đọc database entity không?
- Field nào là snapshot tại thời điểm xác nhận?

Thông thường, chia sẻ aggregate mutable qua package chung tạo coupling cao. Consumer nên dùng contract phù hợp với capability của mình.

### 10.3. Quyết định 3: Có nên tách HTTP utility?

Platform có HttpClient và RetryPolicy được nhiều nhóm dùng.

Hãy hỏi:

- HTTP transport có cùng semantics và cấu hình không?
- Retry policy có phù hợp với mọi operation không?
- Payment authorization có idempotency khác GET request không?
- Ai sở hữu timeout, tracing và credential handling?
- Có thể chia transport core với policy theo capability không?

Một transport abstraction dùng chung có thể hợp lý; một retry policy chung áp dụng cho mọi nghiệp vụ có thể nguy hiểm nếu không xét idempotency và failure semantics.

### 10.4. Quyết định 4: Khi nào chấp nhận release đồng thời?

Một thay đổi OrderConfirmed V1 sang V2 có thể cần producer và consumer chuyển đổi. Hãy xác định:

- Đây là breaking semantic change hay chỉ thêm field?
- Có thể hỗ trợ V1 và V2 song song không?
- Consumer nào thực sự dùng field thay đổi?
- Có thể rollout producer trước consumer không?
- Khi nào contract cũ được xóa?
- Ai chịu trách nhiệm theo dõi migration?

Phát hành đồng thời có thể hợp lý trong một lần migration được quản lý. Nó trở thành dấu hiệu distributed monolith khi là điều kiện thường xuyên cho thay đổi nhỏ và không có compatibility strategy.

## 11. Deliverables của bài thực hành

Hoàn thành scenario bằng một đề xuất ngắn có các phần:

1. **Current-state map:** dependency graph, consumer và owner của từng capability.
2. **Release evidence:** ba ví dụ thay đổi gần đây buộc nhiều nhóm phát hành đồng thời.
3. **Problem classification:** semantic, API, package, implementation, data và coordination coupling.
4. **Target boundaries:** package/module đề xuất, public API và owner.
5. **Decision record:** chọn subpath, package split hoặc modular monolith; giải thích phương án không chọn.
6. **Migration plan:** các giai đoạn expand, migrate, deprecate và contract.
7. **Compatibility plan:** versioning, consumer contract và rollback.
8. **CI/CD plan:** test/build/publish theo dependency graph.
9. **Cost and risk:** chi phí ban đầu, lợi ích dự kiến và rủi ro còn lại.
10. **Success metrics:** cách đo release coupling trước/sau.

Không cần thực hiện migration thật trong bài tập nếu chưa được giao quyền trên repository. Mục tiêu là đưa ra một thiết kế và kế hoạch có thể review, với giả định và bằng chứng được ghi rõ.

## 12. Rubric đánh giá đề xuất

| Tiêu chí | Điểm tối đa | Bằng chứng |
|---|---:|---|
| Chẩn đoán đúng nguyên nhân release coupling | 15 | Phân biệt semantic, package, data và coordination coupling |
| Dependency map và consumer inventory | 15 | Có symbol usage, owner và dependency trực tiếp/bắc cầu |
| Ranh giới đích và ownership | 20 | Package theo capability, contract rõ, không lộ implementation |
| Migration và compatibility | 20 | Expand/migrate/deprecate/contract, version và rollback |
| CI/CD và kiểm thử | 15 | Contract, integration, build matrix và publish |
| Cost, risk và metrics | 10 | Có chi phí đầu tư, trade-off và tiêu chí đo |
| Quyết định có căn cứ | 5 | Giải thích cả phương án được chọn và không chọn |
| **Tổng** | **100** |  |

## 13. Những sai lầm cần tránh

### 13.1. Tách mỗi class thành một package

Điều này tạo manifest, version và release overhead. Hãy nhóm theo capability và ownership.

### 13.2. Đổi tên Common nhưng giữ nguyên cấu trúc

Chia folder hoặc đổi `company-common` thành `platform-shared` không giảm coupling nếu tất cả vẫn cùng version, dependency và release.

### 13.3. Tách package nhưng consumer vẫn import implementation

Nếu Fulfillment vẫn import OrderEntity từ package persistence mới, ownership chưa được khôi phục. Hãy công bố contract hoặc read model.

### 13.4. Để package mới phụ thuộc ngược vào package cũ

Nếu `@company/money` import `@company/common` để lấy một helper, consumer có thể tiếp tục kéo monolith cũ vào. Chuyển helper thuần về package phù hợp hoặc để adapter thực hiện mapping.

### 13.5. Ép dùng chung model vì field giống nhau

Hai DTO có field giống nhau nhưng semantics khác nhau không nhất thiết phải là một contract. Tránh một model khổng lồ với nhiều field optional và flag theo consumer.

### 13.6. Tạo package độc lập nhưng không có owner

Nhiều package nhỏ mà không có người chịu trách nhiệm version, deprecation và support chỉ làm chi phí quản trị tăng.

### 13.7. Hứa independent release nhưng pipeline vẫn đồng bộ

Nếu mọi package vẫn phát hành cùng version và tất cả consumer phải nâng cùng lúc, cần xem lại release design. Độc lập phải được hỗ trợ bởi manifest, pipeline và compatibility policy.

### 13.8. Xóa compatibility export trước khi consumer chuyển

Dùng usage evidence và deprecation window. Không suy ra mọi consumer đã migrate chỉ vì repository chính không còn import path cũ.

## 14. Checklist review cuối

- [ ] Đã xác định consumer và symbol thực tế được dùng trong common package chưa?
- [ ] Đã phân biệt direct dependency và transitive dependency chưa?
- [ ] Đã xác định owner cho domain concept, event, DTO và implementation chưa?
- [ ] Package đích được nhóm theo capability và lifecycle thay vì chỉ theo kỹ thuật chưa?
- [ ] Persistence entity và vendor SDK đã được giữ trong adapter phù hợp chưa?
- [ ] Consumer chỉ phụ thuộc contract cần thiết chưa?
- [ ] Có compatibility facade và migration plan nếu cần không?
- [ ] Versioning/deprecation policy có rõ không?
- [ ] Consumer-driven contract và provider verification có được chạy không?
- [ ] CI có kiểm tra dependency direction và cycle không?
- [ ] Release pipeline có thể phát hành capability độc lập khi phù hợp không?
- [ ] Rollback và schema migration có kế hoạch không?
- [ ] Có đo release coordination trước/sau không?
- [ ] Chi phí quản trị package mới có được cân nhắc không?
- [ ] Có giữ modular monolith nếu đó là lựa chọn đơn giản và phù hợp hơn không?

**Kết luận:** Một thư viện dùng chung trở thành nguồn release coupling khi các capability có ownership và vòng đời khác nhau bị buộc phát hành như một đơn vị. Hãy bắt đầu bằng consumer inventory, dependency graph và lịch sử release; xác định phần nào thật sự là contract chung, phần nào là implementation hoặc model riêng của một bounded context. Sau đó chọn package boundary theo capability, migration theo giai đoạn, compatibility test và pipeline phù hợp. Mục tiêu là để một nhóm thay đổi capability của mình mà không kéo các nhóm không liên quan vào cùng một đợt phát hành, trong khi những thay đổi contract thật sự vẫn được phối hợp có chủ đích.

