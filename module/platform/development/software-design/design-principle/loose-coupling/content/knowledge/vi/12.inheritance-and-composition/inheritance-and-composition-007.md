# Tách chính sách biến đổi khỏi cơ chế dùng chung

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Kế thừa và kết hợp**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào cách giữ một cơ chế thực thi ổn định, đồng thời đưa các quy tắc thường xuyên thay đổi thành chính sách có thể thay thế qua composition và delegation.

## 1. Phân biệt cơ chế và chính sách

Trong một quy trình phần mềm, có những bước tương đối ổn định và có những quyết định thay đổi theo sản phẩm, khách hàng, môi trường hoặc quy định nghiệp vụ.

- **Cơ chế (mechanism)** là cách một công việc được tổ chức và thực thi: thứ tự các bước, điều phối, quản lý tài nguyên, chuyển kết quả và xử lý vòng đời.
- **Chính sách (policy)** là quy tắc quyết định một hành động hoặc kết quả cụ thể: điều kiện nào được chấp nhận, chọn phương án nào, giới hạn bao nhiêu, tính toán ra sao hoặc khi nào cần thử lại.

Ví dụ, một cơ chế gửi yêu cầu đến dịch vụ bên ngoài có thể luôn thực hiện chuỗi: gửi yêu cầu, nhận kết quả hoặc lỗi, hỏi chính sách xem có nên thử lại, chờ khoảng thời gian được chỉ định rồi gửi tiếp. Cơ chế điều khiển vòng lặp và thời điểm gọi; chính sách quyết định lỗi nào có thể thử lại và cần chờ bao lâu.

Nếu đưa tất cả quy tắc vào một lớp lớn, mỗi thay đổi chính sách có thể buộc sửa và kiểm thử lại toàn bộ cơ chế. Nếu tạo một lớp con riêng cho mọi biến thể, hệ thống có thể phát triển một cây kế thừa khó quản lý. Tách chính sách khỏi cơ chế giúp giữ phần ổn định ở một nơi và thay thế phần biến đổi qua một hợp đồng rõ ràng.

## 2. Nhận diện phần ổn định và phần thường biến đổi

Trước khi thiết kế abstraction, hãy phân tích quy trình theo hai câu hỏi:

1. Những bước nào phải diễn ra trong mọi biến thể để bảo đảm quy trình đúng?
2. Những quyết định nào có thể thay đổi mà không làm thay đổi cấu trúc chính của quy trình?

Với một cơ chế thử lại thao tác mạng, phần ổn định có thể gồm:

- Thực hiện thao tác và nhận kết quả hoặc lỗi.
- Đếm số lần thử.
- Yêu cầu chính sách đưa ra quyết định.
- Chờ trước lần thử tiếp theo.
- Trả kết quả khi thành công hoặc ném lỗi khi dừng.

Các quyết định có thể thay đổi gồm:

- Có thử lại loại lỗi này không?
- Số lần thử tối đa là bao nhiêu?
- Khoảng chờ cố định hay tăng dần?
- Có thêm jitter để phân tán tải không?
- Có giới hạn tổng thời gian của cả quy trình không?

Không phải mọi cấu hình đều cần trở thành policy object. Một giá trị đơn giản như timeout có thể chỉ là tham số cấu hình. Hãy tách chính sách khi nó có logic, có thể có nhiều biến thể, có ý nghĩa độc lập hoặc cần được kiểm thử/thay thế riêng.

## 3. Vì sao không nên trộn policy vào mechanism?

Khi cơ chế biết quá nhiều quy tắc biến đổi, nó có thể xuất hiện các nhánh điều kiện theo loại khách hàng, môi trường hoặc nhà cung cấp:

```ts
async function sendWithRetry(request: Request): Promise<Response> {
  let attempt = 0;

  while (true) {
    try {
      return await send(request);
    } catch (error) {
      attempt += 1;

      if (isProduction && isTimeout(error) && attempt < 4) {
        await sleep(attempt * 500);
        continue;
      }

      if (isInternalCustomer && isRateLimit(error) && attempt < 7) {
        await sleep(1000);
        continue;
      }

      throw error;
    }
  }
}
```

Ví dụ này làm cơ chế phải biết môi trường, phân loại lỗi, nhóm khách hàng, số lần thử và công thức chờ. Khi thêm chính sách cho một nhà cung cấp hoặc một loại lỗi, vòng lặp chung tiếp tục phình to.

Các hệ quả thường gặp:

- **Nhiều lý do thay đổi trong một lớp:** sửa quy tắc retry, quy trình gửi hoặc cấu hình môi trường đều chạm cùng một nơi.
- **Nhánh điều kiện tăng nhanh:** các tổ hợp biến thể khó đọc và khó kiểm thử đầy đủ.
- **Phụ thuộc vào chi tiết:** cơ chế biết loại lỗi, loại khách hàng hoặc SDK cụ thể.
- **Khó thay thế:** muốn đổi chính sách phải sửa hoặc kế thừa lại cơ chế.
- **Khó kiểm thử riêng:** không thể xác nhận chính sách mà không dựng toàn bộ quy trình.

Tách policy giúp cơ chế chỉ biết một hợp đồng quyết định. Nó không cần biết chính sách được cài đặt bằng bảng cấu hình, thuật toán hay quy tắc riêng của từng khách hàng.

## 4. Dùng composition và delegation để lắp ghép hành vi

**Composition** là tạo một đối tượng từ các cộng tác viên khác. **Delegation** là giao một phần trách nhiệm hoặc quyết định cho cộng tác viên đó thực hiện.

Thay vì kế thừa một lớp cơ chế rồi override các phương thức để thay đổi quy tắc, ta có thể truyền một policy object vào cơ chế:

```mermaid
flowchart TD
    A[Application] --> M[Shared mechanism]
    M --> P[Policy interface]
    M --> S[Delay / execution port]
    P --> P1[Policy A]
    P --> P2[Policy B]
    S --> S1[Production scheduler]
    S --> S2[Test scheduler]
```

Cơ chế gọi phương thức của policy tại điểm cần quyết định. Policy không cần điều khiển toàn bộ vòng đời cơ chế. Ranh giới này tạo ra quan hệ cộng tác một chiều, giúp thay đổi một policy mà không sửa các policy khác hoặc phần điều phối chung.

Composition phù hợp khi một đối tượng cần phối hợp nhiều khả năng có thể thay thế độc lập. Delegation phù hợp khi đối tượng muốn giao một quyết định hoặc thao tác chuyên biệt cho một cộng tác viên có trách nhiệm rõ.

## 5. Thiết kế hợp đồng cho policy

Một policy interface nên thể hiện câu hỏi mà cơ chế cần được trả lời. Không nên đưa toàn bộ trạng thái nội bộ của cơ chế vào policy hoặc yêu cầu policy điều khiển những bước không thuộc trách nhiệm của nó.

Với retry, cơ chế cần biết sau một lần thất bại có nên thử lại và nếu có thì chờ bao lâu:

```ts
type RetryContext = {
  failedAttempt: number;
  error: unknown;
};

type RetryDecision =
  | { retry: false }
  | { retry: true; delayMs: number };

interface RetryPolicy {
  decide(context: RetryContext): RetryDecision;
}

class TransientNetworkError extends Error {}
class RateLimitedError extends Error {}
class ValidationError extends Error {}
```

Hợp đồng này có một số đặc điểm:

- `failedAttempt` bắt đầu từ `1`, nghĩa là lần thực hiện đầu tiên đã thất bại.
- `retry: false` yêu cầu cơ chế dừng và trả lại lỗi hiện tại.
- `retry: true` cung cấp khoảng chờ trước lần thử tiếp theo.
- Policy quyết định theo lỗi và số lần đã thử; cơ chế chịu trách nhiệm thực thi quyết định.

Hợp đồng nên ghi rõ `delayMs` phải là số hữu hạn, không âm và được tính bằng millisecond. Cơ chế vẫn cần kiểm tra dữ liệu do policy trả về vì implementation có thể có lỗi hoặc cấu hình sai.

## 6. Xây dựng cơ chế dùng chung

Cơ chế retry dưới đây không biết lỗi nào là tạm thời, số lần thử tối đa hay công thức backoff. Nó chỉ thực hiện thao tác, hỏi policy, chờ và thử lại theo hợp đồng.

```ts
interface Sleeper {
  sleep(milliseconds: number): Promise<void>;
}

class TimerSleeper implements Sleeper {
  sleep(milliseconds: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, milliseconds));
  }
}

class RetryingExecutor {
  constructor(
    private readonly policy: RetryPolicy,
    private readonly sleeper: Sleeper,
  ) {}

  async execute<T>(operation: (attempt: number) => Promise<T>): Promise<T> {
    let attempt = 1;

    while (true) {
      try {
        return await operation(attempt);
      } catch (error) {
        const decision = this.policy.decide({
          failedAttempt: attempt,
          error,
        });

        if (!decision.retry) {
          throw error;
        }

        if (!Number.isFinite(decision.delayMs) || decision.delayMs < 0) {
          throw new Error("INVALID_RETRY_DELAY");
        }

        await this.sleeper.sleep(decision.delayMs);
        attempt += 1;
      }
    }
  }
}
```

`RetryingExecutor` giữ một quy trình duy nhất cho mọi policy. Nó không phụ thuộc vào `ExponentialBackoffPolicy` hoặc `NoRetryPolicy` cụ thể. `Sleeper` cũng là abstraction để production có thể chờ thật, còn test có thể ghi nhận khoảng chờ mà không làm test chậm.

Trong hệ thống thực tế, cơ chế có thể cần thêm cancellation, deadline tổng, giới hạn tài nguyên và telemetry. Những khả năng đó nên được bổ sung như trách nhiệm cơ chế có chủ đích; không nên để policy tự tạo vòng lặp hoặc tự gọi lại thao tác.

## 7. Tạo các policy có thể thay thế

### 7.1. Không thử lại

Policy đơn giản nhất luôn yêu cầu dừng:

```ts
class NoRetryPolicy implements RetryPolicy {
  decide(_context: RetryContext): RetryDecision {
    return { retry: false };
  }
}
```

Policy này hữu ích cho thao tác không an toàn khi lặp, hoặc khi một use case muốn để tầng khác quyết định việc thử lại.

### 7.2. Thử lại với khoảng chờ cố định

```ts
interface RetryableErrorClassifier {
  isRetryable(error: unknown): boolean;
}

class FixedDelayRetryPolicy implements RetryPolicy {
  constructor(
    private readonly maxAttempts: number,
    private readonly delayMs: number,
    private readonly classifier: RetryableErrorClassifier,
  ) {
    if (!Number.isInteger(maxAttempts) || maxAttempts < 1) {
      throw new Error("INVALID_MAX_ATTEMPTS");
    }
    if (!Number.isFinite(delayMs) || delayMs < 0) {
      throw new Error("INVALID_DELAY");
    }
  }

  decide(context: RetryContext): RetryDecision {
    if (
      context.failedAttempt >= this.maxAttempts ||
      !this.classifier.isRetryable(context.error)
    ) {
      return { retry: false };
    }

    return { retry: true, delayMs: this.delayMs };
  }
}
```

`maxAttempts` tính cả lần thực hiện đầu tiên. Ví dụ `maxAttempts = 3` nghĩa là tối đa ba lần thực hiện, tức tối đa hai lần thử lại sau lần đầu. Quy ước này cần được ghi rõ để tránh hiểu nhầm giữa số lần thử và số lần retry.

### 7.3. Exponential backoff

Khi dịch vụ từ xa quá tải, nhiều client cùng retry sau một khoảng cố định có thể tạo thêm một đợt tải đồng thời. Exponential backoff tăng dần thời gian chờ và giới hạn mức tối đa:

```ts
class ExponentialBackoffPolicy implements RetryPolicy {
  constructor(
    private readonly maxAttempts: number,
    private readonly baseDelayMs: number,
    private readonly maxDelayMs: number,
    private readonly classifier: RetryableErrorClassifier,
  ) {
    if (!Number.isInteger(maxAttempts) || maxAttempts < 1) {
      throw new Error("INVALID_MAX_ATTEMPTS");
    }
    if (
      !Number.isFinite(baseDelayMs) ||
      !Number.isFinite(maxDelayMs) ||
      baseDelayMs < 0 ||
      maxDelayMs < baseDelayMs
    ) {
      throw new Error("INVALID_BACKOFF_LIMITS");
    }
  }

  decide(context: RetryContext): RetryDecision {
    if (
      context.failedAttempt >= this.maxAttempts ||
      !this.classifier.isRetryable(context.error)
    ) {
      return { retry: false };
    }

    const exponent = Math.min(context.failedAttempt - 1, 30);
    const delayMs = Math.min(
      this.maxDelayMs,
      this.baseDelayMs * 2 ** exponent,
    );

    return { retry: true, delayMs };
  }
}
```

Với `baseDelayMs = 200` và `maxDelayMs = 2000`, các lần thất bại có thể tạo khoảng chờ 200 ms, 400 ms, 800 ms rồi 1600 ms; sau đó bị giới hạn ở 2000 ms nếu còn được phép thử. Công thức và giới hạn là một phần policy, không phải trách nhiệm của vòng lặp thực thi.

Trong môi trường nhiều client, có thể thêm jitter để tránh các client retry cùng thời điểm. Khi đó nên inject một `RandomSource` vào policy để test có thể kiểm soát giá trị ngẫu nhiên. Không nên gọi random toàn cục trong test nếu kết quả ảnh hưởng trực tiếp đến hành vi cần xác minh.

## 8. Phân loại lỗi cũng là một chính sách

Quyết định retry thường phụ thuộc vào loại lỗi. Lỗi timeout hoặc rate limit có thể tạm thời; lỗi xác thực, dữ liệu sai hoặc tài nguyên không tồn tại thường không thể khắc phục bằng cách gửi lại cùng yêu cầu.

Ta có thể tách việc phân loại lỗi thành một abstraction nhỏ:

```ts
class NetworkRetryableErrorClassifier implements RetryableErrorClassifier {
  isRetryable(error: unknown): boolean {
    return (
      error instanceof TransientNetworkError ||
      error instanceof RateLimitedError
    );
  }
}
```

Policy backoff sử dụng classifier mà không cần biết chi tiết của HTTP client hoặc SDK. Nếu nhà cung cấp thay đổi cách biểu diễn lỗi, adapter chuyển đổi lỗi hạ tầng thành kiểu lỗi ứng dụng đã công bố. Điều đó giữ phần policy ổn định trước thay đổi của SDK.

Không nên retry mọi lỗi theo mặc định. Việc retry lỗi validation hoặc authorization không làm request hợp lệ hơn và có thể tạo tải không cần thiết. Nếu API trả `Retry-After`, adapter có thể chuyển giá trị đó thành thông tin trong lỗi/hợp đồng để policy cân nhắc, theo quy tắc đã thống nhất.

## 9. Lắp ghép policy bằng dependency injection

Các policy được cung cấp từ composition root. Use case hoặc cơ chế chỉ nhận abstraction:

```ts
const classifier = new NetworkRetryableErrorClassifier();

const retryPolicy = new ExponentialBackoffPolicy(
  4,     // tối đa bốn lần thực hiện
  200,   // khoảng chờ ban đầu
  2000,  // giới hạn khoảng chờ
  classifier,
);

const executor = new RetryingExecutor(retryPolicy, new TimerSleeper());
```

Trong một use case khác, composition root có thể chọn `NoRetryPolicy` hoặc `FixedDelayRetryPolicy` mà không sửa `RetryingExecutor`. Nếu lựa chọn phụ thuộc vào loại thao tác hoặc tenant, một factory ở application layer có thể chọn policy phù hợp. Không nên đưa logic phân loại tenant vào cơ chế retry chung.

Dependency injection làm rõ policy nào đang được dùng và cho phép thay đổi cấu hình theo môi trường. Tuy nhiên, DI container không tự thiết kế được ranh giới tốt; interface vẫn phải phản ánh đúng trách nhiệm của policy.

## 10. Kiểm thử cơ chế và policy độc lập

Khi tách hai phần, ta có thể kiểm thử từng trách nhiệm với phạm vi nhỏ.

### 10.1. Fake sleeper để không phải chờ thật

```ts
class RecordingSleeper implements Sleeper {
  readonly delays: number[] = [];

  async sleep(milliseconds: number): Promise<void> {
    this.delays.push(milliseconds);
  }
}
```

Fake này giữ hành vi quan sát được mà cơ chế cần: `sleep` hoàn tất bất đồng bộ và ghi nhận thời gian chờ. Nó không chờ thời gian thực, do đó test chạy nhanh và xác định.

### 10.2. Kiểm thử cơ chế với policy đã định trước

```ts
import { strict as assert } from "node:assert";

class AlwaysRetryTwicePolicy implements RetryPolicy {
  decide(context: RetryContext): RetryDecision {
    return context.failedAttempt < 3
      ? { retry: true, delayMs: 10 }
      : { retry: false };
  }
}

const sleeper = new RecordingSleeper();
const executor = new RetryingExecutor(new AlwaysRetryTwicePolicy(), sleeper);
let calls = 0;

const result = await executor.execute(async () => {
  calls += 1;
  if (calls < 3) {
    throw new TransientNetworkError("temporary failure");
  }
  return "ok";
});

assert.equal(result, "ok");
assert.equal(calls, 3);
assert.deepEqual(sleeper.delays, [10, 10]);
```

Test này xác nhận cơ chế gọi lại thao tác đúng số lần, chờ theo quyết định và trả kết quả thành công. Policy dùng trong test cố ý đơn giản để tập trung vào vòng lặp cơ chế.

### 10.3. Kiểm thử policy riêng

Policy exponential backoff có thể được kiểm tra bằng các input/output cụ thể:

| Lần thất bại | Lỗi retryable? | Quyết định mong đợi |
| --- | --- | --- |
| 1 | Có | Retry sau 200 ms |
| 2 | Có | Retry sau 400 ms |
| 3 | Có | Retry sau 800 ms |
| 4 | Có | Dừng nếu `maxAttempts = 4` |
| 1 | Không | Dừng ngay |

Những test này không cần tạo executor hoặc sleeper. Chúng chỉ xác nhận thuật toán và giới hạn của policy.

### 10.4. Kiểm thử hợp đồng

Nếu có nhiều implementation của `RetryPolicy`, có thể kiểm tra các điều kiện chung: quyết định luôn có dạng hợp lệ; `delayMs` hữu hạn và không âm khi retry; số lần thử không vượt giới hạn đã công bố; lỗi không retry không được yêu cầu chờ. Contract test giúp các policy thay thế được an toàn trong cùng cơ chế.

## 11. So sánh composition với kế thừa

Có thể tách policy bằng kế thừa thông qua một lớp cơ sở có phương thức hook:

```ts
abstract class BaseRetryExecutor {
  async execute<T>(operation: () => Promise<T>): Promise<T> {
    let attempt = 1;

    while (true) {
      try {
        return await operation();
      } catch (error) {
        const decision = this.retryDecision(error, attempt);
        if (!decision.retry) throw error;
        await this.wait(decision.delayMs);
        attempt += 1;
      }
    }
  }

  protected abstract retryDecision(
    error: unknown,
    attempt: number,
  ): RetryDecision;

  protected abstract wait(milliseconds: number): Promise<void>;
}
```

Subclass có thể override `retryDecision`, nhưng nó cũng kế thừa toàn bộ vòng đời và các protected hook. Khi cần kết hợp nhiều chiều biến đổi, số subclass có thể tăng nhanh: policy lỗi, backoff, logging, telemetry hoặc giới hạn tenant có thể tạo ra nhiều tổ hợp.

Với composition, `RetryingExecutor` nhận một `RetryPolicy` và một `Sleeper`. Các khả năng có thể thay thế độc lập mà không cần tạo subclass cho từng tổ hợp.

| Tiêu chí | Kế thừa và override | Composition và delegation |
| --- | --- | --- |
| Quan hệ | Subclass kế thừa cơ chế và thay đổi hook | Cơ chế giữ collaborator policy |
| Kết hợp nhiều biến thể | Có thể sinh nhiều subclass/tổ hợp | Có thể lắp ghép các policy và collaborator |
| Phạm vi thay đổi | Thay đổi ở base class có thể ảnh hưởng mọi subclass | Thay đổi policy thường giới hạn trong implementation đó |
| Thay policy lúc runtime | Thường cần chọn subclass khi tạo object | Có thể inject policy khác hoặc thay qua factory có kiểm soát |
| Phù hợp khi | Có quan hệ subtype rõ và điểm mở rộng ổn định | Hành vi là một chiều biến đổi độc lập, cần thay thế |

Kế thừa vẫn hữu ích khi subtype thực sự là một dạng của base type và cần giữ bất biến chung. Composition phù hợp khi muốn thay đổi một chính sách mà không thay đổi danh tính hoặc vòng đời của cơ chế.

## 12. Một ví dụ khác: cơ chế tính phí và chính sách giá

Trong một hệ thống vận chuyển, cơ chế tạo báo giá có thể luôn thực hiện các bước:

1. Xác thực yêu cầu và đơn vị đo.
2. Lấy dữ liệu kiện hàng.
3. Gọi chính sách giá để tính phí cơ bản.
4. Áp dụng các khoản phụ phí được công bố.
5. Trả báo giá kèm thời hạn và điều kiện.

Chính sách giá có thể thay đổi theo vùng, loại dịch vụ, trọng lượng, hợp đồng khách hàng hoặc chương trình khuyến mại. Cơ chế không nên chứa một chuỗi `if/else` cho mọi hãng vận chuyển.

```ts
type Shipment = {
  weightGrams: number;
  destinationZone: string;
};

type ShippingQuote = {
  amountMinor: number;
  currency: string;
};

interface ShippingPricingPolicy {
  quote(shipment: Shipment): ShippingQuote;
}

class ShippingQuoteService {
  constructor(private readonly pricing: ShippingPricingPolicy) {}

  quote(shipment: Shipment): ShippingQuote {
    if (shipment.weightGrams <= 0) {
      throw new Error("INVALID_WEIGHT");
    }
    if (!shipment.destinationZone) {
      throw new Error("MISSING_DESTINATION_ZONE");
    }

    return this.pricing.quote(shipment);
  }
}
```

`ShippingQuoteService` giữ bước xác thực và điều phối chung. `ShippingPricingPolicy` quyết định công thức giá. Một policy theo vùng có thể dùng bảng giá; policy theo hợp đồng có thể áp dụng mức giá riêng. Các policy phải tuân theo hợp đồng về đơn vị tiền, cách làm tròn và phạm vi dữ liệu đầu vào.

Không nên tách một policy chỉ vì một biểu thức có thể viết thành interface. Nếu chỉ có một công thức ổn định và không có nhu cầu thay thế, abstraction có thể làm thiết kế phức tạp không cần thiết.

## 13. Xác định ranh giới giữa policy và mechanism

Một ranh giới tốt cần trả lời rõ phần nào thuộc về ai:

| Trách nhiệm | Mechanism | Policy |
| --- | --- | --- |
| Điều phối | Gọi thao tác, xử lý vòng lặp và chuyển kết quả | Không tự điều khiển toàn bộ quy trình |
| Quyết định biến đổi | Gọi hợp đồng tại điểm cần quyết định | Chọn hành động hoặc giá trị theo quy tắc |
| Tài nguyên | Quản lý scheduler, cancellation hoặc transaction theo thiết kế | Không tự tạo tài nguyên hạ tầng nếu không thuộc trách nhiệm |
| Lỗi | Chuyển lỗi cuối cùng theo hợp đồng và bảo đảm dừng đúng lúc | Phân loại lỗi hoặc quyết định có tiếp tục không |
| Cấu hình | Nhận collaborator đã được cấu hình | Giữ tham số riêng của thuật toán nếu cần |
| Kiểm thử | Kiểm tra trình tự và việc áp dụng quyết định | Kiểm tra quy tắc quyết định độc lập |

Tránh hai cực đoan:

- Cơ chế quá thông minh, biết mọi chính sách và chứa nhiều nhánh đặc thù.
- Cơ chế quá mỏng, chỉ chuyển tiếp lời gọi và không còn sở hữu bất kỳ quy trình ổn định nào.

Nếu policy cần điều khiển nhiều bước hoặc gọi ngược cơ chế, có thể hợp đồng đang đặt sai trách nhiệm. Policy nên trả về quyết định hoặc thực hiện một hành vi có phạm vi rõ; mechanism tiếp tục sở hữu trình tự và vòng đời.

## 14. Những điều cần lưu ý khi thay đổi policy

Tách policy giúp thay thế dễ hơn, nhưng không có nghĩa mọi policy đều tương thích với mọi cơ chế.

- **Ngữ nghĩa đầu vào:** policy cần hiểu chính xác đơn vị, trạng thái và ý nghĩa của context.
- **Ngữ nghĩa kết quả:** cơ chế phải biết cách xử lý mọi quyết định policy có thể trả về.
- **Giới hạn:** delay, số lần thử, giá tiền hoặc tỷ lệ phải có miền hợp lệ.
- **Tính xác định:** policy dùng random, clock hoặc dữ liệu ngoài cần dependency rõ để kiểm thử.
- **Hiệu năng:** policy có thể được gọi thường xuyên; không nên thực hiện I/O đắt tiền nếu hợp đồng không nói rõ.
- **Bảo mật và tenant isolation:** policy theo khách hàng phải nhận context đã xác thực, không tin dữ liệu tùy ý từ caller.
- **Tương thích:** thay đổi interface cần được quản lý như thay đổi hợp đồng giữa cơ chế và implementation.

Với retry, cần đặc biệt thận trọng: không phải thao tác nào cũng an toàn khi thực hiện nhiều lần. Nếu một request có thể tạo thanh toán, gửi email hoặc tạo đơn hàng, cần idempotency key hoặc cơ chế đối soát trước khi retry. Policy quyết định khi nào thử lại; cơ chế và use case phải bảo đảm thao tác có semantics lặp an toàn.

Ngoài số lần thử, nên có deadline tổng hoặc retry budget để giới hạn thời gian và tải. Policy có thể đề xuất delay, nhưng mechanism vẫn cần từ chối một lần chờ vượt deadline hoặc ngân sách được phép.

## 15. Các dấu hiệu thiết kế cần xem lại

Hãy xem xét tách policy khỏi mechanism khi gặp các dấu hiệu:

- Một lớp chứa nhiều nhánh theo khách hàng, môi trường, nhà cung cấp hoặc loại nghiệp vụ.
- Các quy tắc thay đổi thường xuyên trong khi trình tự thực thi gần như không đổi.
- Mỗi biến thể yêu cầu tạo một subclass chỉ để override một vài phương thức.
- Thay đổi thuật toán buộc sửa một lớp điều phối lớn.
- Test cho một quy tắc phải khởi tạo database, network client hoặc toàn bộ workflow.
- Một lớp cơ chế cần import nhiều kiểu lỗi hoặc model nội bộ của các module khác nhau.
- Các biến thể không thể kết hợp độc lập và số tổ hợp subclass tăng nhanh.

Những dấu hiệu này là gợi ý để điều tra, không phải yêu cầu phải tạo interface mới. Trước khi tách, hãy xác nhận có ít nhất một chiều biến đổi thực sự và xác định được hợp đồng ổn định giữa policy với mechanism.

## 16. Quy trình refactor theo hướng composition

Khi một cơ chế đang chứa nhiều quy tắc biến đổi, có thể tiến hành theo các bước:

1. **Ghi lại hành vi hiện tại:** liệt kê các nhánh, điều kiện, cấu hình và kết quả của từng biến thể.
2. **Tách trình tự ổn định:** xác định phần điều phối phải giữ nguyên trong mọi trường hợp.
3. **Nhóm các quyết định biến đổi:** phân loại theo một trách nhiệm, ví dụ phân loại lỗi, tính giá, lựa chọn định dạng hoặc quyền truy cập.
4. **Thiết kế policy contract:** dùng kiểu đầu vào và kết quả thể hiện đúng câu hỏi mà cơ chế cần hỏi.
5. **Tạo implementation mặc định:** chuyển quy tắc hiện tại vào một policy cụ thể để giữ hành vi cũ.
6. **Inject policy:** truyền policy vào constructor hoặc factory tại composition root.
7. **Kiểm thử riêng:** test policy với các trường hợp biên; test mechanism với fake policy để xác nhận điều phối.
8. **Thêm implementation mới:** chỉ tạo khi có nhu cầu biến thể thực tế và kiểm tra tính tương thích với hợp đồng.
9. **Loại bỏ nhánh cũ:** xóa logic trùng lặp trong mechanism sau khi test xác nhận hành vi.
10. **Quan sát sau triển khai:** theo dõi lỗi, thời gian, quyết định policy và các biến thể được sử dụng.

Refactor từng bước nhỏ giúp so sánh kết quả trước và sau. Nếu chính sách hiện tại chưa được mô tả rõ, hãy viết test đặc trưng hóa (characterization test) trước khi di chuyển logic.

## 17. Những anti-pattern thường gặp

**Tách interface cho mọi tham số:** một interface không có biến thể thực tế hoặc không đại diện cho trách nhiệm riêng có thể chỉ tạo thêm lớp chuyển tiếp. Chỉ tách khi có ranh giới có ý nghĩa.

**Để policy biết toàn bộ mechanism:** truyền cả executor, logger, repository và trạng thái nội bộ vào policy làm nó phụ thuộc ngược vào cơ chế. Chỉ truyền context tối thiểu cần cho quyết định.

**Để policy tự thực hiện vòng lặp:** nếu policy vừa quyết định vừa gọi lại operation, trách nhiệm retry bị phân tán và khó kiểm soát giới hạn. Cơ chế nên giữ quyền điều phối.

**Đưa logic chọn policy vào cơ chế:** cơ chế lại chứa `if (tenant == ...)` hoặc `switch (provider)` để chọn implementation, khiến phụ thuộc biến đổi quay trở lại. Chuyển lựa chọn đó về composition root hoặc factory có trách nhiệm.

**Dùng kế thừa cho mọi biến thể:** subclass có thể khóa vào protected hook và trạng thái base class. Khi các chiều biến đổi độc lập, composition thường giúp lắp ghép rõ hơn.

**Tách policy nhưng không định nghĩa semantics:** nếu không quy định đơn vị, lỗi, giới hạn và thời điểm áp dụng, các implementation có thể trả kết quả khác nhau mà mechanism không xử lý đúng.

**Retry thao tác không idempotent:** thử lại một lệnh tạo tác dụng phụ có thể tạo giao dịch hoặc thông báo trùng. Phải xác định retry safety trước khi dùng policy retry.

**Không kiểm thử implementation thay thế:** policy mới có thể trả quyết định ngoài miền hợp lệ. Dùng contract test và validation ở ranh giới để bảo vệ mechanism.

## 18. Checklist tự đánh giá

Trước khi hoàn tất thiết kế, hãy xác nhận:

- [ ] Đã xác định phần quy trình ổn định và phần quy tắc thường biến đổi.
- [ ] Mechanism sở hữu trình tự, vòng đời và giới hạn thực thi.
- [ ] Policy chỉ chịu trách nhiệm cho một nhóm quyết định có ý nghĩa.
- [ ] Hợp đồng policy thể hiện rõ đầu vào, kết quả, đơn vị, lỗi và giới hạn.
- [ ] Mechanism phụ thuộc abstraction thay vì implementation cụ thể.
- [ ] Policy được cung cấp qua composition root hoặc dependency injection.
- [ ] Có thể thay policy mà không sửa logic điều phối chung.
- [ ] Các policy được kiểm thử độc lập với các trường hợp bình thường và biên.
- [ ] Mechanism được kiểm thử bằng fake/stub để xác nhận cách áp dụng quyết định.
- [ ] Contract test xác nhận các implementation tuân thủ cùng semantics.
- [ ] Những đặc tính hạ tầng được kiểm thử ở tầng integration phù hợp.
- [ ] Không có retry hoặc hành vi lặp tác dụng phụ nếu thiếu idempotency/bảo vệ tương ứng.
- [ ] Không tạo abstraction hoặc subclass chỉ để phục vụ một biến thể chưa có nhu cầu thực tế.

## 19. Kết luận

Tách chính sách biến đổi khỏi cơ chế dùng chung giúp một quy trình ổn định tiếp tục thực hiện trách nhiệm của nó trong khi các quyết định có thể thay đổi được cung cấp qua hợp đồng riêng. Composition và delegation cho phép lắp ghép policy phù hợp mà không buộc cơ chế biết chi tiết của từng biến thể.

Thiết kế này hỗ trợ Dependency Inversion, kiểm thử độc lập và giảm tác động dây chuyền khi quy tắc thay đổi. Hiệu quả phụ thuộc vào việc phân chia đúng trách nhiệm: mechanism giữ trình tự và giới hạn thực thi; policy quyết định theo quy tắc đã công bố; composition root chọn implementation; contract tests bảo vệ khả năng thay thế.
