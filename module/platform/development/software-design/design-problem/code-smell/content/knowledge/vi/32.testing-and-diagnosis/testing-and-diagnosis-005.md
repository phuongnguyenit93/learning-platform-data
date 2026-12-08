# Nhận diện mô phỏng quá nhiều cộng tác viên như dấu hiệu cần xem lại trách nhiệm

Một bài test cho `LoyaltyDiscountService` phải tạo tám mock: customer repository, purchase history, campaign reader, feature flag, clock, audit writer, email sender và logger. Để kiểm tra một phép tính giảm giá, test còn phải cấu hình hàng chục lời gọi `mockResolvedValue`, xác nhận đúng thứ tự gọi từng collaborator và dựng một object customer rất lớn. Khi đổi cách tính giảm giá, test thất bại vì một lời gọi logger đổi vị trí, dù kết quả nghiệp vụ không đổi.

Đó có thể là dấu hiệu **mã production đang gánh quá nhiều trách nhiệm hoặc phụ thuộc quá sâu vào collaborator**. Tuy nhiên, số mock cao không tự động chứng minh thiết kế xấu. Một application service thực sự điều phối nhiều hệ thống bên ngoài có thể cần nhiều test doubles. Điều cần chẩn đoán là **vì sao test phải mô phỏng nhiều thứ, test đang xác minh hành vi nào và các collaborator có thực sự thuộc trách nhiệm của đối tượng đang kiểm thử không**.

Bài học thuộc chương **Kiểm thử và chẩn đoán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; rèn cách kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp.

Trọng tâm của bài:

> **Một test có quá nhiều mock là tín hiệu để điều tra cấu trúc cộng tác, không phải công thức buộc phải giảm số mock. Hãy xem test đang phải biết quá nhiều chi tiết nội bộ hay production object đang điều phối những trách nhiệm không cùng lý do thay đổi.**

Ta sẽ phân biệt mock hợp lý với over-mocking, đọc test setup như một bản đồ phụ thuộc, refactor ví dụ tính giảm giá loyalty theo hướng tách policy thuần khỏi việc lấy dữ liệu, và chọn đúng loại kiểm thử: unit, contract, integration hoặc end-to-end.

## 1. Vì sao test phải mô phỏng cộng tác viên?

Một object thường không tự làm mọi việc. Nó cộng tác với repository, clock, gateway, event publisher, logger hoặc policy khác. Khi viết test, ta có thể thay các collaborator bằng **test doubles** để kiểm soát đầu vào, kết quả và lỗi.

Ví dụ một use case đặt hàng có thể cần:

- Đọc đơn;
- Kiểm tra tồn kho;
- Lấy báo giá thuế;
- Authorize thanh toán;
- Lưu trạng thái;
- Ghi outbox.

Test application workflow có thể cần fake repository, stub tax policy, mock payment port và fake transaction. Đây là những phụ thuộc có ý nghĩa với use case.

Nhưng nếu một class có nhiệm vụ **tính một mức giảm giá thuần** lại cần mock email sender, logger, audit writer và payment gateway, hãy hỏi vì sao một phép tính phải biết những hệ thống đó.

### 1.1. Test doubles là gì?

Test double là một đối tượng thay thế collaborator thật trong test. Các loại thường gặp:

| Loại | Mục đích | Ví dụ |
| --- | --- | --- |
| **Dummy** | Có mặt để lấp tham số nhưng không được dùng | Một context không liên quan đến nhánh đang test |
| **Stub** | Cung cấp câu trả lời đã định trước | Reader trả về customer tier Gold |
| **Fake** | Implementation đơn giản nhưng có hành vi thực | Repository dùng Map trong bộ nhớ |
| **Spy** | Ghi nhận cách được gọi để kiểm tra sau | Spy xác nhận command gọi gateway một lần |
| **Mock** | Định nghĩa kỳ vọng tương tác và thất bại nếu kỳ vọng không được đáp ứng | Payment port phải nhận đúng amount và idempotency key |

Các framework như Vitest có thể tạo mock/spy, nhưng **một hàm `vi.fn()` không tự nói test đang dùng kỹ thuật nào**. Vai trò phụ thuộc cách ta cấu hình và khẳng định hành vi.

### 1.2. Vì sao dùng test double?

- Tách test khỏi network, thời gian, database và provider không ổn định;
- Tạo các trường hợp lỗi hiếm hoặc khó tái hiện;
- Kiểm tra một boundary có nhận đúng dữ liệu không;
- Làm test nhanh và lặp lại được;
- Kiểm tra workflow có thực hiện hành động quan trọng đúng số lần không.

### 1.3. Khi nào test double trở thành vấn đề?

Một test có thể đang mô phỏng quá nhiều khi:

- Phải mock nhiều collaborator chỉ để kiểm tra một phép tính hoặc quyết định đơn giản;
- Phải dựng object graph sâu theo cấu trúc nội bộ của production class;
- Test xác nhận thứ tự gọi các helper thay vì kết quả mà consumer quan tâm;
- Thay implementation nội bộ làm test hỏng dù hành vi công khai không đổi;
- Một test cần biết quá nhiều tên method, field, callback và thứ tự phối hợp;
- Các mock trả về object lớn, rồi test phải mock tiếp repository nằm bên trong object đó;
- Test phải lặp cùng một setup dài ở nhiều file.

Đây là **tín hiệu chẩn đoán**, không phải ngưỡng định lượng. Một test có sáu mock có thể rất hợp lý; một test chỉ có hai mock vẫn có thể coupling quá chặt nếu chúng mô phỏng mọi chi tiết nội bộ.

## 2. Test đang nói gì về cấu trúc production code?

Test là một consumer của API production. Nếu test phải biết mọi collaborator mà class sử dụng, nó đang phơi bày một phần **đồ thị phụ thuộc** của class đó.

### 2.1. Đọc phần Arrange như bản đồ trách nhiệm

Ví dụ:

~~~ts
const customerRepo = { findById: vi.fn() };
const historyRepo = { listByCustomer: vi.fn() };
const campaignRepo = { getCurrent: vi.fn() };
const flags = { isEnabled: vi.fn() };
const clock = { now: vi.fn() };
const audit = { record: vi.fn() };
const email = { send: vi.fn() };
const logger = { info: vi.fn() };

const service = new LoyaltyDiscountService(
  customerRepo,
  historyRepo,
  campaignRepo,
  flags,
  clock,
  audit,
  email,
  logger
);
~~~

Đoạn setup cho thấy test phải biết class cần tám dependency. Câu hỏi tiếp theo không phải "làm sao giảm tám xuống còn ba?" mà là:

- Phép tính loyalty có cần email không?
- Một query tính quote có cần ghi audit nghiệp vụ không?
- Logger có phải một phần của contract mà test cần xác minh?
- Clock cần cho policy, hay chỉ để lấy dữ liệu campaign?
- Customer và history có thể được đọc thành một context nhất quán không?
- Những dependency nào là thật sự cần thiết để điều phối use case?

### 2.2. Constructor dài là bằng chứng, không phải kết luận

Một constructor có nhiều dependency có thể chỉ ra:

- Class có nhiều trách nhiệm;
- Một use case điều phối hợp lý nhiều port;
- Interface quá rộng hoặc một dependency đang đóng vai trò façade;
- Dependency injection đã đăng ký quá nhiều implementation;
- Một workflow phức tạp cần được biểu diễn rõ hơn.

Không có quy tắc "hơn năm dependency là sai". Hãy xem **mỗi dependency đại diện cho lý do thay đổi nào**, và liệu class có cohesion quanh một use case hay không.

### 2.3. Test hỏng vì refactor có phải vấn đề?

Test cần hỏng khi **hành vi quan trọng thay đổi**. Test không nên hỏng chỉ vì:

- Một private helper được tách thành function;
- Thứ tự gọi logger thay đổi nhưng log không phải contract;
- Một repository được thay bằng query projection tương đương;
- Một implementation đổi từ class sang function thuần;
- Cấu trúc nội bộ không còn giống fixture cũ.

Nếu test xác minh từng method call của implementation, nó có thể khóa cấu trúc code thay vì bảo vệ hành vi. Nhưng kiểm tra interaction vẫn cần thiết khi tương tác là hành vi quan trọng, ví dụ **không capture payment hai lần** hoặc **ghi event sau commit**.

## 3. Phân biệt over-mocking với kiểm tra interaction có chủ đích

| Tình huống | Mock nhiều có thể hợp lý? | Vì sao |
| --- | --- | --- |
| Application service điều phối payment, inventory, repository và outbox | Có | Các boundary có side effect cần được kiểm soát |
| Pure function tính giảm giá | Thường không | Đầu vào có thể truyền trực tiếp, không cần collaborator |
| Adapter chuyển request sang SDK | Có thể | Cần kiểm tra mapping và lỗi ở boundary |
| Domain entity bảo vệ invariant | Thường không | Dùng object thật và test state/result |
| Saga điều phối nhiều dịch vụ từ xa | Có | Cần kiểm tra thứ tự, retry, compensation và trạng thái |
| Getter tính một giá trị từ field | Không nên cần | Nhiều mock gợi ý logic đã bị đặt sai nơi |
| Test controller xác minh HTTP response | Có thể | Có thể thay application handler bằng stub để cô lập boundary |
| Test integration repository + database | Thường không mock repository đang cần kiểm tra | Cần database/test container thật hoặc adapter tương đương |

### 3.1. Interaction là contract khi nào?

Ví dụ payment:

~~~ts
expect(payment.authorize).toHaveBeenCalledTimes(1);
expect(payment.authorize).toHaveBeenCalledWith({
  orderId: "order-1",
  amount: { amountMinor: 150_000, currency: "VND" },
  idempotencyKey: "request-1",
});
~~~

Đây có thể là kiểm tra quan trọng: application phải gửi đúng số tiền và idempotency key, và không authorize lặp trong một lần xử lý.

Ngược lại:

~~~ts
expect(logger.info).toHaveBeenCalledBefore(audit.record);
expect(formatter.normalize).toHaveBeenCalledTimes(1);
expect(internalMapper.mapLine).toHaveBeenCalledWith(expect.anything());
~~~

Những assertion này chỉ có giá trị nếu thứ tự hoặc số lần gọi là một phần contract. Nếu không, chúng có thể làm test phụ thuộc implementation mà consumer không quan tâm.

### 3.2. State-based test và interaction-based test

- **State/result-based test:** kiểm tra trạng thái hoặc kết quả cuối cùng.
- **Interaction-based test:** kiểm tra một collaborator được gọi với dữ liệu/số lần/thứ tự cụ thể.

Hai cách không loại trừ nhau. Hãy ưu tiên state/result cho logic miền; dùng interaction khi side effect hoặc giao thức giữa boundary là điều cần bảo vệ.

## 4. Ví dụ trước refactoring: LoyaltyDiscountService làm quá nhiều việc

Giả sử chương trình loyalty có quy tắc:

- Khách hàng thuộc tier `gold`;
- Có ít nhất 5 đơn đã hoàn tất;
- Campaign đang trong khoảng thời gian hiệu lực;
- Subtotal tối thiểu 100.000 VND;
- Mức giảm là 5% subtotal, làm tròn xuống VND;
- Mức giảm tối đa là 20.000 VND.

Đây là quy tắc minh họa, không phải quy định của một hệ thống thương mại cụ thể.

### 4.1. Nhiều collaborator bị trộn trong một service

~~~ts
// loyalty-before.ts
export type Customer = Readonly<{
  id: string;
  tier: "basic" | "silver" | "gold";
}>;

export type Campaign = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
  minimumSubtotalVnd: number;
  discountBasisPoints: number;
  maximumDiscountVnd: number;
}>;

export interface CustomerRepository {
  findById(id: string): Promise<Customer | undefined>;
}

export interface PurchaseHistoryRepository {
  completedOrderCount(customerId: string): Promise<number>;
}

export interface CampaignRepository {
  currentCampaign(): Promise<Campaign | undefined>;
}

export interface FeatureFlags {
  enabled(name: string): Promise<boolean>;
}

export interface Clock {
  nowMs(): number;
}

export interface AuditWriter {
  record(entry: {
    customerId: string;
    discountVnd: number;
  }): Promise<void>;
}

export interface EmailSender {
  send(message: {
    customerId: string;
    discountVnd: number;
  }): Promise<void>;
}

export interface AppLogger {
  info(message: string): void;
}

export class LoyaltyDiscountService {
  constructor(
    private readonly customers: CustomerRepository,
    private readonly history: PurchaseHistoryRepository,
    private readonly campaigns: CampaignRepository,
    private readonly flags: FeatureFlags,
    private readonly clock: Clock,
    private readonly audit: AuditWriter,
    private readonly email: EmailSender,
    private readonly logger: AppLogger
  ) {}

  async calculate(
    customerId: string,
    subtotalVnd: number
  ): Promise<number> {
    const enabled = await this.flags.enabled("loyalty-discount");
    if (!enabled) return 0;

    const customer = await this.customers.findById(customerId);
    if (!customer || customer.tier !== "gold") return 0;

    const completedOrders =
      await this.history.completedOrderCount(customerId);
    if (completedOrders < 5) return 0;

    const campaign = await this.campaigns.currentCampaign();
    if (!campaign) return 0;

    const now = this.clock.nowMs();
    if (now < campaign.startsAtMs || now >= campaign.endsAtMs) {
      return 0;
    }
    if (subtotalVnd < campaign.minimumSubtotalVnd) return 0;

    const calculated = Math.floor(
      subtotalVnd * campaign.discountBasisPoints / 10_000
    );
    const discountVnd = Math.min(
      calculated,
      campaign.maximumDiscountVnd
    );

    await this.audit.record({ customerId, discountVnd });
    this.logger.info("Loyalty discount calculated");
    await this.email.send({ customerId, discountVnd });

    return discountVnd;
  }
}
~~~

Class này vừa:

- Lấy customer và lịch sử mua;
- Lấy campaign và feature flag;
- Đọc clock;
- Thực hiện phép tính giảm giá;
- Ghi audit;
- Ghi log;
- Gửi email.

Tên `calculate` khiến caller nghĩ đây là phép tính, nhưng method còn gửi email và ghi audit. Test phải mock tám dependency dù **quy tắc giảm giá** chỉ cần một context và một thời điểm.

### 4.2. Test cũ cần nhiều mock

~~~ts
// loyalty-before.test.ts
import { expect, it, vi } from "vitest";
import {
  LoyaltyDiscountService,
  type CustomerRepository,
  type PurchaseHistoryRepository,
  type CampaignRepository,
  type FeatureFlags,
  type Clock,
  type AuditWriter,
  type EmailSender,
  type AppLogger,
} from "./loyalty-before";

it("tính giảm giá và gọi các collaborator phụ", async () => {
  const customers: CustomerRepository = {
    findById: vi.fn(async () => ({
      id: "customer-1",
      tier: "gold" as const,
    })),
  };
  const history: PurchaseHistoryRepository = {
    completedOrderCount: vi.fn(async () => 8),
  };
  const campaigns: CampaignRepository = {
    currentCampaign: vi.fn(async () => ({
      startsAtMs: 1_000,
      endsAtMs: 5_000,
      minimumSubtotalVnd: 100_000,
      discountBasisPoints: 500,
      maximumDiscountVnd: 20_000,
    })),
  };
  const flags: FeatureFlags = {
    enabled: vi.fn(async () => true),
  };
  const clock: Clock = { nowMs: () => 2_000 };
  const audit: AuditWriter = {
    record: vi.fn(async () => {}),
  };
  const email: EmailSender = {
    send: vi.fn(async () => {}),
  };
  const logger: AppLogger = { info: vi.fn() };

  const service = new LoyaltyDiscountService(
    customers,
    history,
    campaigns,
    flags,
    clock,
    audit,
    email,
    logger
  );

  await expect(service.calculate("customer-1", 200_000))
    .resolves.toBe(10_000);

  expect(audit.record).toHaveBeenCalledWith({
    customerId: "customer-1",
    discountVnd: 10_000,
  });
  expect(email.send).toHaveBeenCalledOnce();
  expect(logger.info).toHaveBeenCalledOnce();
});
~~~

Test này xác minh một kết quả và ba side effect. Nếu chỉ muốn kiểm tra **công thức**, setup tám collaborator là quá nhiều. Nếu use case thật sự phải gửi email và audit ngay trong cùng workflow, test interaction có thể hợp lý; nhưng tên `calculate` và trách nhiệm của class đang khiến ý định khó hiểu.

### 4.3. Test có thể đang bảo vệ sai điều gì?

Nếu test thất bại khi logger đổi message, trong khi discount vẫn đúng, có thể test đang gắn vào chi tiết không quan trọng. Nếu test không phát hiện email gửi hai lần hoặc audit thiếu, lại có thể thiếu assertion về một side effect quan trọng.

Hãy chia câu hỏi:

- Quy tắc có tính đúng số tiền không?
- Use case có lấy đúng facts và thời điểm không?
- Command áp dụng giảm giá có ghi trạng thái đúng không?
- Notification có được gửi theo chính sách sau commit không?

Không nên bắt một test duy nhất chứng minh tất cả các điều này.

## 5. Chẩn đoán: cộng tác viên nào thuộc trách nhiệm nào?

Hãy phân loại dependency theo vai trò:

| Collaborator | Vai trò | Có thuộc phép tính thuần không? |
| --- | --- | --- |
| Customer repository | Lấy tier/identity | Không; chỉ cung cấp dữ liệu |
| Purchase history reader | Lấy số đơn hoàn tất | Không; chỉ cung cấp dữ liệu |
| Campaign reader | Lấy rule và thời gian hiệu lực | Không; chỉ cung cấp dữ liệu |
| Feature flag reader | Quyết định feature có bật | Không; policy/use case cần xử lý |
| Clock | Cung cấp thời điểm | Không; cần truyền thời điểm rõ |
| Audit writer | Ghi dấu vết | Không; side effect |
| Email sender | Gửi thông báo | Không; side effect |
| Logger | Telemetry | Không; concern kỹ thuật |

Phép tính giảm giá cần:

- Tier của customer;
- Số đơn hoàn tất;
- Subtotal;
- Campaign snapshot;
- Thời điểm đánh giá.

Nó **không cần biết** cách đọc repository, gửi email, ghi audit hay logger hoạt động thế nào.

### 5.1. Tách dữ liệu đầu vào khỏi cách lấy dữ liệu

Một policy thuần có thể nhận một object:

~~~ts
type LoyaltyDiscountInput = Readonly<{
  tier: "basic" | "silver" | "gold";
  completedOrderCount: number;
  subtotalVnd: number;
  asOfMs: number;
  campaign: Campaign;
}>;
~~~

Object này là **snapshot facts** đã được lấy và xác thực. Policy không cần truy cập repository hoặc đồng hồ. Điều này làm test công thức đơn giản và deterministic.

### 5.2. Side effect cần một use case khác

Nếu áp dụng discount thực sự làm thay đổi order, đó là command có tên và có thể phát event. Gửi email thường nên là handler riêng nhận event sau khi transaction commit. Audit có thể nằm trong command/workflow theo chính sách. Không nên đặt các side effect đó trong một hàm tên `calculate`.

### 5.3. Feature flag có thể thuộc boundary của application

Feature flag không nhất thiết là một domain rule. Use case có thể kiểm tra flag trước khi gọi policy, hoặc policy nhận một capability/decision đã được xác định. Tránh để pure policy tự gọi remote flag service.

## 6. Sau refactoring: tách policy thuần và query use case

Ta giữ logic tính giảm giá trong một function thuần, còn một query use case lấy facts thành một context rồi gọi policy. Việc đọc dữ liệu được biểu diễn bằng một port có ý nghĩa: **đọc context đủ cho quyết định loyalty**.

### 6.1. Kiểu dữ liệu và policy

~~~ts
// loyalty-policy.ts
export type LoyaltyTier = "basic" | "silver" | "gold";

export type LoyaltyCampaign = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
  minimumSubtotalVnd: number;
  discountBasisPoints: number;
  maximumDiscountVnd: number;
}>;

export type LoyaltyDiscountInput = Readonly<{
  tier: LoyaltyTier;
  completedOrderCount: number;
  subtotalVnd: number;
  asOfMs: number;
  campaign: LoyaltyCampaign;
}>;

export type LoyaltyDiscountDecision = Readonly<{
  eligible: boolean;
  discountVnd: number;
  reason:
    | "eligible"
    | "wrong-tier"
    | "insufficient-history"
    | "campaign-not-active"
    | "below-minimum";
}>;

function assertNonNegativeSafeInteger(
  value: number,
  label: string
): void {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("Invalid " + label);
  }
}

export function calculateLoyaltyDiscount(
  input: LoyaltyDiscountInput
): LoyaltyDiscountDecision {
  assertNonNegativeSafeInteger(input.completedOrderCount, "completedOrderCount");
  assertNonNegativeSafeInteger(input.subtotalVnd, "subtotalVnd");
  if (!Number.isFinite(input.asOfMs)) {
    throw new Error("Invalid asOfMs");
  }
  assertNonNegativeSafeInteger(
    input.campaign.minimumSubtotalVnd,
    "minimumSubtotalVnd"
  );
  assertNonNegativeSafeInteger(
    input.campaign.maximumDiscountVnd,
    "maximumDiscountVnd"
  );
  if (
    !Number.isSafeInteger(input.campaign.discountBasisPoints) ||
    input.campaign.discountBasisPoints < 0 ||
    input.campaign.discountBasisPoints > 10_000
  ) {
    throw new Error("Invalid discountBasisPoints");
  }
  if (
    !Number.isFinite(input.campaign.startsAtMs) ||
    !Number.isFinite(input.campaign.endsAtMs) ||
    input.campaign.endsAtMs <= input.campaign.startsAtMs
  ) {
    throw new Error("Invalid campaign interval");
  }

  if (input.tier !== "gold") {
    return {
      eligible: false,
      discountVnd: 0,
      reason: "wrong-tier",
    };
  }
  if (input.completedOrderCount < 5) {
    return {
      eligible: false,
      discountVnd: 0,
      reason: "insufficient-history",
    };
  }
  if (
    input.asOfMs < input.campaign.startsAtMs ||
    input.asOfMs >= input.campaign.endsAtMs
  ) {
    return {
      eligible: false,
      discountVnd: 0,
      reason: "campaign-not-active",
    };
  }
  if (input.subtotalVnd < input.campaign.minimumSubtotalVnd) {
    return {
      eligible: false,
      discountVnd: 0,
      reason: "below-minimum",
    };
  }

  const calculated = Math.floor(
    input.subtotalVnd *
    input.campaign.discountBasisPoints / 10_000
  );
  const discountVnd = Math.min(
    calculated,
    input.campaign.maximumDiscountVnd
  );

  return {
    eligible: true,
    discountVnd,
    reason: "eligible",
  };
}
~~~

Function này không có collaborator. Với cùng input, nó trả cùng kết quả; thời điểm được truyền vào rõ ràng. Nó không đọc database, không gửi email và không ghi log.

Trong hệ thống có giới hạn tiền rất lớn, cần kiểm tra thêm overflow an toàn của phép nhân `subtotalVnd * discountBasisPoints`; có thể dùng `bigint` hoặc decimal money type. Ví dụ dùng các giá trị VND nhỏ và số nguyên an toàn để tập trung vào cấu trúc trách nhiệm.

### 6.2. Port đọc context

~~~ts
// loyalty-context-reader.ts
import {
  type LoyaltyDiscountInput,
} from "./loyalty-policy";

export interface LoyaltyContextReader {
  load(
    customerId: string,
    subtotalVnd: number
  ): Promise<Omit<LoyaltyDiscountInput, "asOfMs"> | undefined>;
}
~~~

Port này không phải một façade được tạo chỉ để che tám mock. Nó có **một hợp đồng đọc cụ thể**: tải snapshot dữ liệu đủ cho quyết định loyalty. Implementation có thể dùng một query join, một projection hoặc một read model. Nếu bên trong nó chỉ gọi tám service và ghép kết quả, các dependency thật vẫn tồn tại và cần được đánh giá; không nên giả vờ rằng chúng biến mất.

### 6.3. Query use case

~~~ts
// get-loyalty-quote.ts
import {
  calculateLoyaltyDiscount,
  type LoyaltyDiscountDecision,
} from "./loyalty-policy";
import {
  type LoyaltyContextReader,
} from "./loyalty-context-reader";

export type LoyaltyQuoteResult =
  | { kind: "customer_not_found" }
  | {
      kind: "quote";
      decision: LoyaltyDiscountDecision;
    };

export class GetLoyaltyQuote {
  constructor(
    private readonly contexts: LoyaltyContextReader
  ) {}

  async execute(
    customerId: string,
    subtotalVnd: number,
    asOfMs: number
  ): Promise<LoyaltyQuoteResult> {
    const context = await this.contexts.load(
      customerId,
      subtotalVnd
    );
    if (!context) return { kind: "customer_not_found" };

    return {
      kind: "quote",
      decision: calculateLoyaltyDiscount({
        ...context,
        asOfMs,
      }),
    };
  }
}
~~~

Query use case có một collaborator có ý nghĩa và gọi policy thuần. Nó không gửi email, ghi audit hay sửa đơn. Nếu cần audit việc **đọc quote** theo yêu cầu bảo mật, có thể thêm audit boundary có chủ đích; không nên mặc định đưa email/logger vào policy.

### 6.4. Ai thực hiện side effect sau khi áp dụng?

Một command như `ApplyLoyaltyDiscount` có thể:

1. Kiểm tra order vẫn ở trạng thái có thể áp dụng;
2. Lấy quote/version phù hợp;
3. Ghi discount vào order;
4. Ghi event `LoyaltyDiscountApplied` cùng transaction/outbox;
5. Trả kết quả command.

Notification handler nhận event sau commit và gửi email theo retry/idempotency policy. Audit được ghi theo quy tắc bảo mật/nghiệp vụ. **Không cần đưa các side effect đó trở lại hàm tính toán** để giảm số class.

## 7. Kiểm thử sau refactoring: mock ở đúng boundary

Sau khi tách, ta có ba nhóm test khác nhau:

1. Test policy thuần: **không cần mock**.
2. Test query use case: một reader stub/fake.
3. Test command/notification nếu có: mock những port có side effect mà workflow sở hữu.

Các đoạn **Vitest** dưới đây là ví dụ hướng dẫn, chưa được thực thi trên codebase này. Khi áp dụng, cần dùng đúng phiên bản thư viện, implementation và fixtures của dự án.

### 7.1. Unit test policy không có mock

~~~ts
// loyalty-policy.test.ts
import { describe, expect, it } from "vitest";
import {
  calculateLoyaltyDiscount,
  type LoyaltyDiscountInput,
} from "./loyalty-policy";

const campaign = {
  startsAtMs: 1_000,
  endsAtMs: 5_000,
  minimumSubtotalVnd: 100_000,
  discountBasisPoints: 500,
  maximumDiscountVnd: 20_000,
};

function input(
  overrides: Partial<LoyaltyDiscountInput> = {}
): LoyaltyDiscountInput {
  return {
    tier: "gold",
    completedOrderCount: 8,
    subtotalVnd: 200_000,
    asOfMs: 2_000,
    campaign,
    ...overrides,
  };
}

describe("calculateLoyaltyDiscount", () => {
  it("tính 5% khi khách Gold đủ điều kiện", () => {
    expect(calculateLoyaltyDiscount(input())).toEqual({
      eligible: true,
      discountVnd: 10_000,
      reason: "eligible",
    });
  });

  it("giới hạn mức giảm tối đa", () => {
    expect(calculateLoyaltyDiscount(
      input({ subtotalVnd: 1_000_000 })
    ).discountVnd).toBe(20_000);
  });

  it("từ chối khách không thuộc tier Gold", () => {
    expect(calculateLoyaltyDiscount(
      input({ tier: "silver" })
    )).toMatchObject({
      eligible: false,
      discountVnd: 0,
      reason: "wrong-tier",
    });
  });

  it("từ chối lịch sử mua chưa đủ", () => {
    expect(calculateLoyaltyDiscount(
      input({ completedOrderCount: 4 })
    ).reason).toBe("insufficient-history");
  });

  it("không áp dụng trước thời gian campaign", () => {
    expect(calculateLoyaltyDiscount(
      input({ asOfMs: 999 })
    ).reason).toBe("campaign-not-active");
  });

  it("không áp dụng tại thời điểm kết thúc", () => {
    expect(calculateLoyaltyDiscount(
      input({ asOfMs: 5_000 })
    ).reason).toBe("campaign-not-active");
  });

  it("kiểm tra ngưỡng tối thiểu", () => {
    expect(calculateLoyaltyDiscount(
      input({ subtotalVnd: 99_999 })
    ).reason).toBe("below-minimum");
  });

  it("từ chối basis points ngoài miền hợp lệ", () => {
    expect(() => calculateLoyaltyDiscount(input({
      campaign: { ...campaign, discountBasisPoints: 10_001 },
    }))).toThrow("Invalid discountBasisPoints");
  });
});
~~~

Test policy không cần mock customer repository, email, logger hay audit. Nó chỉ kiểm tra **quy tắc** qua input và output.

### 7.2. Test query use case với một reader stub

~~~ts
// get-loyalty-quote.test.ts
import { expect, it, vi } from "vitest";
import {
  GetLoyaltyQuote,
} from "./get-loyalty-quote";
import {
  type LoyaltyContextReader,
} from "./loyalty-context-reader";

it("đọc context rồi trả quote theo thời điểm được truyền", async () => {
  const load = vi.fn(async () => ({
    tier: "gold" as const,
    completedOrderCount: 8,
    subtotalVnd: 200_000,
    campaign: {
      startsAtMs: 1_000,
      endsAtMs: 5_000,
      minimumSubtotalVnd: 100_000,
      discountBasisPoints: 500,
      maximumDiscountVnd: 20_000,
    },
  }));
  const reader: LoyaltyContextReader = { load };
  const query = new GetLoyaltyQuote(reader);

  await expect(query.execute("customer-1", 200_000, 2_000))
    .resolves.toEqual({
      kind: "quote",
      decision: {
        eligible: true,
        discountVnd: 10_000,
        reason: "eligible",
      },
    });

  expect(load).toHaveBeenCalledWith("customer-1", 200_000);
  expect(load).toHaveBeenCalledOnce();
});
~~~

Test này không cần mock nội bộ cách reader đọc database. Contract test riêng cho reader sẽ bảo vệ mapping và snapshot. Một mock ở đây đủ vì query use case chỉ cần một boundary.

### 7.3. Test not found

~~~ts
import { expect, it } from "vitest";
import {
  GetLoyaltyQuote,
} from "./get-loyalty-quote";
import {
  type LoyaltyContextReader,
} from "./loyalty-context-reader";

it("trả not found khi không có loyalty context", async () => {
  const reader: LoyaltyContextReader = {
    async load() { return undefined; },
  };
  const query = new GetLoyaltyQuote(reader);

  await expect(query.execute("missing", 200_000, 2_000))
    .resolves.toEqual({ kind: "customer_not_found" });
});
~~~

### 7.4. Test contract cho reader thật

Một implementation `LoyaltyContextReader` cần đảm bảo:

- Customer không tồn tại được biểu diễn đúng;
- Tier và completed order count lấy từ nguồn có thẩm quyền;
- Campaign snapshot có start/end/version phù hợp;
- Subtotal không bị đổi đơn vị;
- Dữ liệu thuộc đúng customer/tenant;
- Query không tiêu thụ campaign hoặc ghi trạng thái đơn;
- Một lần load tạo context nhất quán theo contract.

Contract test nên chạy với implementation repository/adapter thật hoặc test database phù hợp. Nếu context được tạo từ nhiều bảng có thể thay đổi đồng thời, cần xác định transaction/isolation hoặc version semantics.

## 8. Test doubles nào phù hợp ở từng tầng?

| Tầng đang test | Test double gợi ý | Lý do |
| --- | --- | --- |
| Pure policy/function | Không dùng double | Truyền input thật, kiểm tra output |
| Domain entity/value object | Object thật | Bảo vệ invariant thực |
| Query handler | Stub hoặc fake reader | Kiểm soát projection trả về |
| Application command | Mock payment/outbox khi interaction là contract; fake repository nếu cần state | Kiểm tra workflow và side effect |
| Repository adapter | Database test container/fake storage tùy contract | Cần kiểm tra mapping và transaction |
| SDK adapter | Mock SDK client hoặc provider sandbox | Kiểm tra mapping, lỗi và retry |
| HTTP controller | Stub use case | Tập trung status code, schema và authorization |
| End-to-end | Hệ thống tích hợp thật ở mức cần thiết | Kiểm tra wiring và hành vi xuyên boundary |

### 8.1. Fake có thể tốt hơn mock cho stateful behavior

Nếu cần kiểm tra trạng thái order sau nhiều command, một fake repository dùng Map có thể dễ hiểu hơn mock hàng chục lời gọi `find`, `save`, `updateStatus`. Fake lưu state và cho test quan sát kết quả cuối.

Nhưng fake phải giữ semantics quan trọng của contract. Một fake không mô phỏng transaction, concurrency hoặc unique constraint thì không thể thay integration test database cho các thuộc tính đó.

### 8.2. Stub cho dữ liệu, mock cho side effect quan trọng

Một nguyên tắc thực dụng:

- Dùng **stub** khi chỉ cần cấp dữ liệu để test đi qua nhánh;
- Dùng **mock/spy** khi số lần, dữ liệu hoặc thứ tự tương tác là contract;
- Dùng **fake** khi cần trạng thái có thể thay đổi qua nhiều bước;
- Dùng implementation thật khi điều cần kiểm chứng chính là implementation ấy.

Không cần xác minh mọi lời gọi `get`, `map`, `format` và `log`.

## 9. Khi nhiều mock vẫn hoàn toàn hợp lý

Một application service có thể là **orchestrator** thật. Ví dụ command `PlaceOrder` điều phối:

- Payment authorization;
- Inventory reservation;
- Order repository;
- Outbox;
- Idempotency store.

Test của nó có thể cần năm doubles để xác minh:

1. Không authorize nếu inventory không thể reserve theo quy trình;
2. Gửi đúng amount và idempotency key;
3. Lưu state và outbox theo transaction;
4. Compensation khi bước sau thất bại;
5. Retry không tạo tác động trùng.

Đây là những tương tác thuộc chính use case. Việc giảm mock bằng cách tạo `EverythingGateway` chứa năm dependency bên trong rồi mock một gateway duy nhất **không làm kiến trúc đơn giản hơn**.

### 9.1. Đừng gom dependency chỉ để test nhìn ngắn

~~~ts
interface EverythingGateway {
  loadCustomer(id: string): Promise<Customer>;
  getHistory(id: string): Promise<number>;
  getCampaign(): Promise<Campaign>;
  isEnabled(flag: string): Promise<boolean>;
  recordAudit(entry: unknown): Promise<void>;
  sendEmail(message: unknown): Promise<void>;
  log(message: string): void;
}
~~~

Nếu interface này chỉ bọc bảy collaborator khác nhau, nó là **façade che giấu dependency**, không phải abstraction có cohesion. Test giảm từ bảy mock xuống một nhưng vẫn phải setup mọi method và vẫn chịu các lý do thay đổi tương tự.

Một façade có giá trị khi nó cung cấp **một capability có nghĩa** hoặc một read projection có consistency semantics rõ. Đừng tạo façade chỉ để giảm con số trong constructor/test.

### 9.2. Test saga cần kiểm tra interaction

Với workflow phân tán, thứ tự và compensation có thể là contract. Ví dụ:

~~~text
reserve inventory
  → authorize payment
  → persist confirmation + outbox

Nếu authorize decline:
  → release inventory

Nếu persist thất bại sau authorize:
  → giữ operation pending để reconciliation hoặc void authorization
~~~

Một test saga cần kiểm tra các nhánh đó và có thể cần nhiều mock. Vấn đề không phải số lượng, mà là **các dependency có phản ánh các boundary thật và test có xác minh hành vi có ý nghĩa không**.

## 10. Dấu hiệu over-mocking trong nội dung test

### 10.1. Test phải mock sâu object graph

~~~ts
const order = {
  customer: {
    profile: {
      membership: {
        tier: "gold",
        campaign: {
          policy: {
            discountRate: 0.05,
          },
        },
      },
    },
  },
};
~~~

Nếu test phải dựng object graph sâu chỉ để gọi `service.calculate(order)`, class có thể đang phụ thuộc vào **cấu trúc nội bộ của nhiều object** thay vì contract nhỏ. Có thể cần projection hoặc value object có ý nghĩa.

### 10.2. Mock trả về mock

Một mock customer trả về mock profile; profile trả về mock campaign; campaign trả về mock policy. Test phải điều khiển mọi tầng lồng nhau. Điều này thường cho thấy API không có một boundary rõ cho dữ liệu mà use case cần.

### 10.3. Assertion vào private helper

Test kiểm tra `calculateBase`, `normalizeTier`, `loadCampaignInternal` hoặc method private thông qua spy. Nếu helper thay đổi mà output vẫn đúng, test không nên thất bại chỉ vì helper bị xóa.

Hãy test qua API công khai của module, trừ khi có một function thuần được export như một contract có ý nghĩa riêng.

### 10.4. Test chỉ xác minh thứ tự implementation

~~~ts
expect(customerRepo.findById).toHaveBeenCalledBefore(historyRepo.get);
expect(historyRepo.get).toHaveBeenCalledBefore(campaignRepo.get);
expect(logger.info).toHaveBeenCalledBefore(audit.record);
~~~

Thứ tự có thể quan trọng nếu nó bảo vệ consistency, security hoặc tránh side effect trước validation. Nhưng nếu chỉ là thứ tự code hiện tại, test sẽ rất brittle.

### 10.5. Setup dài hơn hành vi cần kiểm tra

Nếu test có 70 dòng setup và một assertion `expect(result.discount).toBe(10000)`, có thể đang test sai tầng. Hãy đưa phép tính về policy thuần và test use case riêng.

### 10.6. Test helper tái sử dụng quá thông minh

Một factory test nhận 20 tham số tùy chọn, tự tạo nhiều mock và có logic rẽ nhánh theo test name có thể khó hiểu hơn việc khai báo fixture tường minh. Dùng builder khi nó giảm lặp nhưng vẫn để test nói rõ **trạng thái quan trọng**.

## 11. Những nguyên nhân khác khiến test cần nhiều mock

Không phải lúc nào production code cũng có quá nhiều trách nhiệm. Một test có thể đang chọn sai cấp độ hoặc thiếu fixture.

| Nguyên nhân | Dấu hiệu | Cách điều tra |
| --- | --- | --- |
| Test unit cho workflow integration | Mock mọi boundary ngoài | Có thể thêm integration test thay cho mock sâu |
| API thiếu projection | Dựng object graph lớn | Tạo read model/DTO đúng nhu cầu |
| Không có test data builder | Lặp setup dài | Tạo builder đơn giản, có default rõ |
| Test xác minh chi tiết private | Mock helper nội bộ | Kiểm tra output/contract công khai |
| Collaborator khó tạo | Phải mock class phức tạp | Xem constructor và ownership của collaborator |
| External SDK khó kiểm soát | Mock sâu SDK types | Tạo adapter port nhỏ và test mapping riêng |
| Dependency injection phức tạp | Test phải dựng container lớn | Dựng composition root riêng cho integration test |
| Code có nhiều nhánh thời gian | Mock Date/global timer | Inject Clock hoặc truyền thời điểm |
| Logic nằm trong controller | Test cần mock repo, gateway, formatter | Tách application/domain logic theo trách nhiệm |
| Một use case điều phối thực sự phức tạp | Nhiều port có ý nghĩa | Giữ orchestration và test các boundary quan trọng |

## 12. Refactoring đúng nguyên nhân

| Nguyên nhân được xác nhận | Kỹ thuật cân nhắc | Điều cần giữ |
| --- | --- | --- |
| Logic tính toán thuần nằm trong class có nhiều dependency | **Extract Function / Extract Method** | Test công thức bằng input/output |
| Quy tắc miền bị đặt trong application service | **Move Method** vào domain policy/value object | Invariant và ownership |
| Class điều phối cả query và side effect | **Separate Query from Modifier / CQS** | Query không ghi domain; command có tên rõ |
| Nhiều caller phải mock sâu object graph | **Introduce Parameter Object / Projection** | Snapshot có semantics và version |
| Constructor chứa dependency của nhiều trách nhiệm | **Extract Class / Split Service** | Boundary theo lý do thay đổi |
| Một test mock nhiều SDK types | **Introduce Port + Adapter** | Không để SDK type rò qua consumer |
| Test cần state qua nhiều bước | **Use Fake / In-memory implementation** | Fake phải tôn trọng contract cần test |
| Orchestrator có nhiều hệ thống ngoài | **Giữ application workflow, test interaction quan trọng** | Idempotency, compensation, ordering |
| Test lặp setup dài | **Test Data Builder** | Builder đơn giản, không che dữ kiện quan trọng |
| Mock quá nhiều chi tiết nội bộ | **Test qua public behavior/contract** | Không mất assertion về side effect thật |

### 12.1. Không refactor chỉ để giảm mock

Nếu một use case thực sự cần gọi ba provider độc lập, tách thành ba class rồi thêm một façade không làm coupling biến mất. Hãy giữ orchestration nếu đó là trách nhiệm, nhưng làm rõ port và test đúng contract.

### 12.2. Không chuyển mọi logic vào domain object

Email, database, SDK và HTTP không thuộc mọi entity. Move Method chỉ phù hợp khi hành vi gắn với dữ liệu/invariant của object. Pure policy có thể là function/module riêng; application service điều phối; adapter thực hiện I/O.

### 12.3. Không mock domain object

Nếu muốn kiểm tra invariant của `Order`, hãy tạo `Order` thật và gọi method thật. Mock domain entity có thể khiến test xác minh hành vi do mock định nghĩa, không phải behavior thật của domain.

## 13. Đo mức độ phụ thuộc và độ dễ bảo trì của test

Không có ngưỡng mock count chuẩn cho mọi codebase. Có thể theo dõi một số tín hiệu:

| Bằng chứng/chỉ số | Điều cần quan sát | Giới hạn |
| --- | --- | --- |
| **Số collaborator được mock trong test** | Test có phải mô phỏng nhiều boundary không? | Nhiều mock có thể hợp lý cho orchestrator |
| **Số dependency trong constructor** | Class có nhiều lý do thay đổi không? | Không có ngưỡng cứng |
| **Số tầng object graph được dựng** | Consumer có phụ thuộc cấu trúc nội bộ? | Domain graph có thể cần fixture thật |
| **Tỷ lệ assertion vào interaction** | Test đang kiểm tra hành vi hay implementation? | Interaction có thể là contract quan trọng |
| **Số test hỏng khi private refactor** | Test có coupling vào chi tiết nội bộ? | Refactor public contract phải làm test đổi |
| **Độ dài Arrange so với Act/Assert** | Setup có áp đảo hành vi không? | Test integration cần setup nhiều resource |
| **Số helper/builder trong test** | Có lặp fixture hoặc abstraction test quá mức? | Helper tốt có thể làm test rõ hơn |
| **Tỷ lệ test dùng implementation thật** | Có đủ contract/integration coverage? | Không cần thay mọi mock bằng DB thật |
| **Số collaborator chỉ dùng để log/format** | Class có gánh concern kỹ thuật không? | Logger có thể là dependency hợp lệ |
| **Số lý do thay đổi của class** | Constructor có phản ánh nhiều owner? | Orchestrator có thể phối hợp nhiều boundary |
| **Mutation score/defect detection** | Test có bắt lỗi logic quan trọng không? | Không thay thế review semantics |
| **Thời gian sửa test sau refactor** | Test có bền trước thay đổi nội bộ không? | Cần xem phạm vi thay đổi có đúng contract |

### 13.1. Dùng test failure làm bằng chứng

Khi một refactor nội bộ làm 30 test hỏng, phân loại từng lỗi:

- Hành vi public đổi thật;
- Mock expectation phụ thuộc thứ tự private;
- Fixture không còn phù hợp;
- Contract type đổi;
- Integration wiring sai;
- Test đang dùng fake không phản ánh implementation.

Không xóa assertion hàng loạt để làm CI xanh. Cần giữ những assertion bảo vệ business behavior, side effect và boundary.

### 13.2. Quan sát lịch sử thay đổi

Nếu mỗi lần thay rule giảm giá đều phải sửa:

- Policy implementation;
- Sáu mock setup;
- Ba test helper;
- Test email;
- Test logger;

hãy xem những test nào đang gắn vào logic tính toán và những test nào thực sự bảo vệ notification/audit. Test nên tập trung theo trách nhiệm để thay đổi policy không làm hỏng test không liên quan.

## 14. Quy trình chẩn đoán từ test tới production design

~~~mermaid
flowchart TD
    A["Test cần nhiều mocks hoặc setup dài"] --> B["Liệt kê từng collaborator và assertion"]
    B --> C["Phân loại: dữ liệu, logic, I/O, telemetry, side effect"]
    C --> D{"Các collaborator có thuộc cùng use case?"}
    D -- "Có" --> E["Kiểm tra interaction có phải contract"]
    E --> F{"Test đang xác minh behavior hay implementation?"}
    F -- "Behavior" --> G["Giữ mock/fake phù hợp"]
    F -- "Implementation" --> H["Chuyển sang public behavior/contract test"]
    D -- "Không" --> I["Tách policy, query, command hoặc adapter"]
    I --> J["Viết unit tests cho logic thuần"]
    J --> K["Viết workflow/contract/integration tests cho boundary"]
    G --> L["Quan sát độ bền của test sau refactor"]
    H --> L
    K --> L
~~~

### Bước 1 — Đọc test trước, không vội sửa class

Xem Arrange, Act, Assert. Ghi lại mock nào cung cấp dữ liệu, mock nào xác minh side effect, mock nào chỉ được dựng vì implementation gọi nó.

### Bước 2 — Lần ngược tới trách nhiệm production

Đọc method công khai, constructor, call graph và caller. Xác định dependency nào là dữ liệu đầu vào, dependency nào thực hiện I/O, dependency nào sở hữu policy.

### Bước 3 — Phân biệt collaborator thiết yếu với chi tiết nội bộ

Payment gateway trong workflow thanh toán có thể thiết yếu. Logger trong phép tính giảm giá thường không cần thiết. Repository đọc facts có thể cần cho query use case, nhưng không cần cho pure calculation.

### Bước 4 — Chọn đúng cấp độ test

- Logic thuần: unit test không mock;
- Consumer qua port: stub/fake/mock có chủ đích;
- Adapter: contract/integration test;
- Wiring và workflow xuyên boundary: integration hoặc end-to-end.

### Bước 5 — Refactor theo ownership

Tách pure policy khỏi I/O; đưa invariant về domain object; tách query/command; tạo DTO/projection nhỏ; giữ orchestrator nếu đó là trách nhiệm thực.

### Bước 6 — Viết lại test theo behavior

Test kết quả, state transition, lỗi, side effect quan trọng và idempotency. Không assert logger/helper/private call trừ khi chúng là contract.

### Bước 7 — Xác minh test doubles vẫn trung thực

Fake phải giữ semantics cần thiết; mock phải phản ánh port; contract tests phải chạy trên implementation thật. Không coi unit tests xanh là bằng chứng transaction hoặc concurrency đã đúng.

## 15. Những sai lầm thường gặp khi giảm mock

### 15.1. Gộp tất cả dependency vào một context object

~~~ts
type Dependencies = {
  customerRepo: CustomerRepository;
  historyRepo: PurchaseHistoryRepository;
  campaignRepo: CampaignRepository;
  flags: FeatureFlags;
  clock: Clock;
  audit: AuditWriter;
  email: EmailSender;
  logger: AppLogger;
};
~~~

Constructor giờ chỉ nhận một tham số `dependencies`, nhưng class vẫn phụ thuộc tám collaborator. **Số tham số giảm, coupling không giảm**. Một parameter object hợp lý khi nó mô tả một khái niệm hoặc snapshot; không dùng nó để giấu dependency graph.

### 15.2. Tạo façade chỉ để mock một object

Một `LoyaltyFacade` chỉ forward tới tám service làm test ngắn hơn nhưng thêm một lớp điều phối không có ownership riêng. Nếu façade tạo một projection nhất quán hoặc cung cấp một capability có ý nghĩa, nó có giá trị. Nếu chỉ gói dependency, nó là Middle Man.

### 15.3. Mock mọi thứ kể cả value object

Mock `Money`, `OrderId`, `LoyaltyDecision` hoặc domain entity làm test khó đọc và bỏ qua invariant. Dùng value object thật, constructor thật và dữ liệu nhỏ.

### 15.4. Thay mock bằng database thật cho mọi unit test

Đây là phản ứng ngược. Nếu phép tính giảm giá thuần có thể test bằng input/output, khởi động database chỉ làm test chậm và khó điều tra. Chỉ dùng database thật khi điều cần xác minh là mapping, transaction, query hoặc consistency.

### 15.5. Xóa assertion interaction quan trọng

Nếu test payment bỏ assertion số lần gọi `authorize`, có thể bỏ lọt charge trùng. Nếu test outbox bỏ assertion event được ghi cùng transaction, có thể mất bảo đảm workflow. Hãy bỏ assertion implementation-only, không bỏ contract.

### 15.6. Dùng mock implementation thay cho contract test

Mock `OrderRepository` trả đúng dữ liệu không chứng minh SQL adapter map enum hoặc transaction đúng. Cần contract/integration tests cho adapter.

### 15.7. Pure function nhưng vẫn đọc global state

~~~ts
function calculateDiscount(subtotalVnd: number): number {
  return subtotalVnd * globalCampaign.discountRate;
}
~~~

Hàm trông thuần nhưng kết quả phụ thuộc global mutable state. Test phải mock hoặc thay global campaign. Truyền campaign snapshot vào input để function thực sự deterministic.

### 15.8. Test builder che mất dữ kiện quan trọng

~~~ts
const customer = customerBuilder().eligible().build();
~~~

Test không cho biết vì sao customer đủ điều kiện. Builder có thể hữu ích, nhưng nên có API tường minh:

~~~ts
const customer = customerBuilder()
  .withTier("gold")
  .withCompletedOrders(8)
  .build();
~~~

Các điều kiện quyết định kết quả phải nhìn thấy được trong test.

### 15.9. Tạo một policy class chỉ để tránh function

Nếu policy không có state, không có lifecycle và chỉ là phép tính thuần, một function/module có thể đơn giản hơn. Không cần `LoyaltyPolicyFactory`, `ILoyaltyPolicyProvider` và DI registration nếu không có nhu cầu thay thế.

## 16. Khi nào nên giữ nhiều collaborator và nhiều mock?

Giữ chúng khi:

- Class thực sự là application orchestrator của một use case;
- Các collaborator là boundary độc lập và có side effect cần kiểm soát;
- Test xác minh ordering, idempotency, compensation hoặc transaction behavior;
- Việc tách thêm sẽ tạo nhiều lớp forward không có trách nhiệm;
- Hợp đồng của workflow cần bảo vệ cách phối hợp các hệ thống ngoài.

Ví dụ một `RefundOrder` có thể cần:

1. Order repository để kiểm tra trạng thái;
2. Payment port để refund;
3. Inventory policy để xử lý hàng trả;
4. Transaction/outbox để ghi trạng thái và event.

Test command này có thể cần bốn doubles. Đó không phải over-mocking nếu mỗi dependency đại diện cho một boundary có ý nghĩa và test kiểm tra kết quả/interaction quan trọng.

### 16.1. Dấu hiệu orchestrator đang biến thành God Object

Ngay cả một orchestrator cũng cần xem lại nếu:

- Nó tự tính mọi quy tắc miền;
- Nó biết schema/provider-specific details;
- Nó xử lý quá nhiều use case không liên quan;
- Một thay đổi ở tax, payment, receipt và email đều sửa cùng class;
- Constructor tăng dần với dependency của nhiều workflow khác nhau;
- Test của một nhánh phải dựng toàn bộ hệ thống.

Tách policy hoặc workflow con khi có ownership rõ; đừng tách chỉ vì mock count.

## 17. Kết hợp các cấp độ test

| Cấp độ | Điều cần chứng minh | Doubles thường dùng |
| --- | --- | --- |
| Unit policy | Công thức, invariant, edge cases | Không cần mock |
| Unit entity | State transition và invariant | Object thật |
| Application unit | Điều phối qua port | Stub/mock/fake |
| Contract test | Implementation giữ contract | Contract suite chạy trên adapter |
| Integration | Database, transaction, outbox, SDK mapping | Một số service giả hoặc test container |
| End-to-end | Hành vi từ API/UI tới hệ thống | Ít mock hơn ở boundary chính |

Không cần mọi project triển khai đủ sáu cấp. Chọn theo rủi ro và chi phí. Nhưng **đừng cố chứng minh transaction bằng unit test với fake transaction chỉ gọi callback**; fake không mô phỏng rollback.

### 17.1. Test pyramid và feedback

Unit tests thuần thường nhanh và nhiều; integration tests ít hơn nhưng xác minh boundary thật; end-to-end tests ít hơn nữa vì tốn thời gian và dễ phụ thuộc môi trường. Tỷ lệ cụ thể tùy hệ thống.

Một suite toàn mock có thể nhanh nhưng không phát hiện mapping DB sai. Một suite toàn E2E có thể bao phủ luồng nhưng khó xác định nguyên nhân và chậm. Cân bằng để **logic được test đơn giản ở unit level, boundary được test ở contract/integration level**.

### 17.2. Test contract theo consumer

Nếu nhiều implementation của `LoyaltyContextReader` cùng phải trả context:

- Customer tier đúng;
- Completed order count đúng;
- Campaign interval/version nhất quán;
- Subtotal không đổi đơn vị;
- Customer/tenant scope đúng;
- Không thực hiện command side effect.

Chạy cùng contract suite trên từng implementation. Một mock không chứng minh những điều đó.

## 18. Tình huống thực hành

### Tình huống A — Test công thức phải mock email và logger

`calculateDiscount` gửi email và log sau khi tính. Test muốn xác minh 5% giảm giá nhưng cần mock bốn repository và hai notifier.

**Gợi ý:** tách policy thuần nhận context; notification/audit chuyển sang command/event handler. Test công thức không cần mock; test notification riêng.

### Tình huống B — Test saga có sáu mock

Workflow đặt hàng điều phối inventory, payment, repository, outbox, clock và idempotency store. Test kiểm tra compensation và retry.

**Gợi ý:** sáu mock có thể hợp lý vì chúng đại diện boundary thật. Giữ test interaction quan trọng; bổ sung integration test cho transaction/outbox.

### Tình huống C — Mock trả về object graph sâu

Test mock customer, profile, membership, campaign và policy nested để tính một discount.

**Gợi ý:** xác định dữ kiện tối thiểu cần cho policy, tạo input snapshot có nghĩa. Nếu reader tạo projection, test contract reader riêng.

### Tình huống D — Một mock façade chứa tám dependency

Test chỉ mock `LoyaltyFacade`, nhưng façade forward mọi lời gọi đến tám service.

**Gợi ý:** số mock giảm nhưng coupling không giảm. Kiểm tra façade có một capability/read model thực sự hay chỉ che giấu dependency graph.

### Tình huống E — Test hỏng vì logger đổi message

Business result đúng nhưng test fail vì `logger.info("discount calculated")` đổi thành `logger.debug(...)`.

**Gợi ý:** nếu log message không phải contract, bỏ assertion đó hoặc test telemetry ở tầng phù hợp. Không cần mock logger trong test policy.

### Tình huống F — Test payment cần xác minh authorize một lần

Một retry có thể tạo payment authorization trùng. Test kiểm tra idempotency key và số lần gửi request.

**Gợi ý:** interaction là contract quan trọng. Giữ mock assertion và thêm contract/integration tests cho provider idempotency.

### Tình huống G — Repository fake không giữ transaction

Unit test fake lưu state trực tiếp nên pass, nhưng production transaction rollback sai.

**Gợi ý:** fake chỉ hỗ trợ test logic/workflow tuần tự. Cần integration tests với database/transaction thật cho rollback, lock và isolation.

### Tình huống H — Test có ít mock nhưng production class vẫn lớn

Một `PricingManager` chỉ nhận một `PricingFacade`, nhưng facade chứa 12 service và mọi policy.

**Gợi ý:** ít mock không chứng minh coupling thấp. Lần theo dependency graph và ownership qua façade; xem có God Object hoặc Middle Man không.

### Tình huống I — Query lấy campaign rồi ghi trạng thái đã dùng

`getCampaignEligibility` vừa trả kết quả vừa đánh dấu coupon đã redeemed. Test phải mock repository, audit và notification.

**Gợi ý:** tách query eligibility khỏi command redeem. Test query không gọi writer; test command kiểm tra atomicity/idempotency.

### Tình huống J — Pure policy cần thời gian

Policy dùng `Date.now()` để kiểm tra campaign active; test phải mock global timer.

**Gợi ý:** truyền `asOfMs` hoặc Clock ở application boundary. Pure policy nhận thời điểm rõ, dễ test biên start/end.

### Tình huống K — Một test xác minh private helper

Test spy `normalizeTier` phải gọi đúng một lần dù kết quả quote đúng.

**Gợi ý:** nếu helper không phải contract, test output policy. Nếu normalize có contract riêng, tách thành function/module có ý nghĩa và test độc lập.

## 19. Checklist chẩn đoán test có quá nhiều mock

- [ ] Đã ghi lại từng collaborator và lý do test cần nó.
- [ ] Đã phân loại collaborator thành dữ liệu, policy, I/O, side effect hoặc telemetry.
- [ ] Đã xác định test đang kiểm tra public behavior hay private implementation.
- [ ] Đã kiểm tra constructor có dependency thuộc nhiều lý do thay đổi không.
- [ ] Đã xem test có phải dựng object graph sâu hoặc mock trả về mock không.
- [ ] Đã cân nhắc pure function/value object cho logic không cần I/O.
- [ ] Đã tách query khỏi command nếu một phép đọc che side effect.
- [ ] Đã dùng DTO/projection nhỏ thay vì truyền aggregate lớn khi phù hợp.
- [ ] Đã dùng stub cho dữ liệu, fake cho stateful behavior và mock cho interaction là contract.
- [ ] Đã giữ assertion quan trọng về payment, event, idempotency và transaction.
- [ ] Đã bỏ assertion vào logger/private helper nếu chúng không phải contract.
- [ ] Đã tránh gộp dependency vào façade/context chỉ để giảm số tham số hoặc mock.
- [ ] Đã xác minh fake có mô phỏng đủ semantics cho mục tiêu test.
- [ ] Đã có contract/integration tests cho adapter, database và external provider cần thiết.
- [ ] Đã không dùng unit test giả transaction để kết luận rollback/concurrency đúng.
- [ ] Đã đo độ bền của test qua thay đổi implementation thực tế.

### Ghi nhớ

**Nhiều mock là tín hiệu để xem lại cộng tác và trách nhiệm, không phải bằng chứng tự động rằng class sai.** Nếu test một phép tính phải mock repository, clock, feature flag, audit, email và logger, hãy kiểm tra xem logic thuần có đang bị trộn với việc lấy dữ liệu và side effect không. Tách policy thành function nhận context rõ ràng; giữ application use case để đọc facts; chuyển notification/audit sang workflow hoặc boundary có chủ đích. Nhưng với một orchestrator thật sự điều phối payment, inventory và outbox, nhiều test doubles có thể là cần thiết vì interaction chính là contract. **Giảm coupling bằng cách đặt đúng trách nhiệm và test đúng cấp độ, không bằng cách che dependency trong một façade hay xóa những assertion bảo vệ hành vi quan trọng.**
