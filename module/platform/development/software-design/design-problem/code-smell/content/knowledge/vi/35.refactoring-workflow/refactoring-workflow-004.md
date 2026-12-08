# Thực hiện bước nhỏ và giữ mã ở trạng thái có thể kiểm chứng

Một nhóm cần tách logic tính giá khỏi OrderService. Phương án ban đầu là tạo một pull request lớn: đổi tên class, chuyển method, thay repository, sửa API và cập nhật nhiều test cùng lúc. Khi test thất bại, nhóm không biết lỗi đến từ thay đổi nghiệp vụ, mapping dữ liệu hay thứ tự side effect. Review và rollback cũng khó vì nhiều loại thay đổi đã trộn vào một diff.

Một quy trình refactoring an toàn chia công việc thành **những bước nhỏ có mục tiêu rõ**, sau mỗi bước giữ hệ thống ở trạng thái có thể build, test và review. Mỗi bước tạo ra một thay đổi có thể hiểu được: trước hết bảo vệ behavior, sau đó tạo seam, di chuyển code, chuyển caller và cuối cùng loại bỏ đường cũ khi không còn sử dụng.

Bài học thuộc chương **Quy trình tái cấu trúc** của module Code Smell. Ta sẽ thực hành cách lập lát refactoring, xác định invariant cần giữ, dùng test và Git checkpoint, đọc diff, xử lý failure và rollback, cũng như phân biệt refactoring thuần với behavior change. Mục tiêu là để mỗi bước có thể được kiểm chứng độc lập và có đường quay lại rõ ràng.

**Bước nhỏ không có nghĩa là tạo thật nhiều commit vụn hoặc method một dòng.** Một bước tốt có một ý định thiết kế, phạm vi review hợp lý và trạng thái có thể xác minh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định behavior và invariant cần giữ trước khi thay đổi cấu trúc.
2. Chia một refactoring lớn thành các lát nhỏ theo dependency và boundary.
3. Dùng characterization tests, unit tests và integration tests để bảo vệ behavior.
4. Giữ code ở trạng thái build/test được sau mỗi bước có ý nghĩa.
5. Đọc diff và phát hiện thay đổi ngoài ý định.
6. Dùng Git checkpoint, revert và rollback có kiểm soát.
7. Phân biệt refactoring với bug fix, feature change và migration.
8. Quyết định tiếp tục, dừng, sửa hoặc quay lại khi một bước không đạt kiểm chứng.

## 1. Định nghĩa một bước refactoring có thể kiểm chứng

Một bước refactoring nên có bốn phần:

- **Ý định:** cấu trúc nào cần thay đổi và vì sao?
- **Phạm vi:** class, method, module và caller nào bị tác động?
- **Behavior cần giữ:** output, invariant, lỗi và side effect nào không được đổi?
- **Bằng chứng:** test, build, diff hoặc kiểm tra dependency nào xác nhận kết quả?

Ví dụ:

> Ý định: tách mapping của Payment SDK khỏi PlaceOrder.
>
> Phạm vi: thêm PaymentPort và LegacyPaymentAdapter, chuyển một đường gọi hiện có.
>
> Behavior cần giữ: cùng account, amount, idempotency key; decline vẫn không tạo receipt thành công.
>
> Bằng chứng: adapter contract tests, use case tests và diff chỉ chứa boundary thanh toán.

Định nghĩa này giúp reviewer hiểu vì sao bước đó tồn tại và cách đánh giá nó.

### 1.1. Một bước không nhất thiết bằng một commit

Có thể một bước cần vài commit để review dễ hơn, hoặc một commit chứa một thay đổi cấu trúc nhỏ nhưng hoàn chỉnh. Điều quan trọng là trạng thái sau bước có thể hiểu, kiểm chứng và tích hợp.

Tránh chia nhỏ đến mức mỗi commit không build được hoặc để code ở trạng thái nửa chuyển đổi kéo dài.

### 1.2. Một bước nên có tiêu chí hoàn thành

Ví dụ:

- code compile;
- test liên quan pass;
- public behavior không đổi;
- dependency direction đúng;
- không còn caller sử dụng đường cũ trong phạm vi đã chuyển;
- diff không chứa formatting hoặc sửa unrelated files.

Không phải mọi bước cần chạy toàn bộ test suite; chọn kiểm tra tương xứng với rủi ro và dependency bị tác động.

## 2. Bắt đầu bằng behavior cần bảo vệ

Trước khi di chuyển code, xác định hệ thống đang cam kết điều gì.

Với một use case đặt hàng, có thể cần giữ:

1. Input hợp lệ tạo đúng tổng tiền.
2. Discount không vượt subtotal.
3. Payment decline không đánh dấu đơn đã thanh toán.
4. Repository chỉ lưu trạng thái phù hợp với kết quả thanh toán.
5. Notification được gửi theo điều kiện đã quy định.
6. Retry không tạo charge lặp theo idempotency contract hiện có.

Không tự suy diễn behavior từ code nếu yêu cầu nghiệp vụ hoặc API contract có tài liệu khác. Nếu phát hiện bug hiện tại, ghi nhận riêng thay vì âm thầm sửa trong refactoring.

### 2.1. Characterization test

Khi code legacy thiếu test, characterization test ghi nhận behavior hiện tại cho các trường hợp quan trọng. Test này giúp phân biệt thay đổi cấu trúc với thay đổi behavior.

~~~typescript
it("keeps the current total for a valid order", () => {
  const result = pricing.calculate({
    subtotal: 1000,
    taxRate: 0.1,
    discount: 50
  });

  expect(result.total).toBe(1050);
});
~~~

Expected phải được xác minh từ contract hoặc behavior được chấp nhận. Không sao chép kết quả từ implementation mà không kiểm tra, vì test có thể đóng băng bug.

### 2.2. Bao phủ đường lỗi quan trọng

Happy path không đủ nếu use case có side effect. Thêm ca cho invalid input, payment decline, timeout, persistence failure và notification failure khi các tình huống đó thuộc phạm vi thay đổi.

Không cần test mọi tổ hợp giả định. Chọn ca có thể làm thay đổi trạng thái hoặc gây hậu quả đáng kể.

### 2.3. Xác định invariant

Invariant là điều phải luôn đúng ở một boundary. Ví dụ:

- total không âm;
- discount không vượt subtotal;
- trạng thái Paid chỉ được ghi sau xác nhận thanh toán;
- NonBlankName không chứa chuỗi chỉ có whitespace.

Ghi invariant trước khi đổi cấu trúc để reviewer biết điều gì phải được bảo toàn.

## 3. Chia refactoring thành các lát theo dependency

Giả sử OrderService vừa tính giá, vừa gọi payment SDK, ghi SQL và gửi email. Không cần chuyển tất cả trong một lần.

~~~mermaid
flowchart TD
  A["Ghi nhận behavior và tests"] --> B["Tách policy pricing"]
  B --> C["Tạo PaymentPort và adapter"]
  C --> D["Chuyển caller sang port"]
  D --> E["Tách repository boundary"]
  E --> F["Tách notification nếu có owner riêng"]
  F --> G["Xóa đường cũ sau khi không còn caller"]
  G --> H["Đánh giá lại dependency và metrics"]
~~~

Đây là trình tự minh họa. Thứ tự thực tế phụ thuộc dependency, risk và cách ứng dụng được khởi tạo.

### 3.1. Chọn lát có boundary rõ

Một lát tốt thường làm một trong các việc:

- tạo contract mới mà chưa đổi caller;
- chuyển một caller sang contract mới;
- di chuyển một nhóm behavior cùng owner;
- thay một dependency cụ thể;
- xóa một đường cũ đã được chứng minh không còn dùng.

Không gom thay đổi policy, database schema và public API vào một lát nếu chúng có thể được xử lý riêng.

### 3.2. Ưu tiên thay đổi có thể đảo ngược

Thêm adapter hoặc wrapper tương thích thường dễ rollback hơn việc xóa API cũ ngay lập tức. Chuyển một caller mỗi lần cũng giúp xác định lỗi nhanh hơn chuyển hàng chục caller cùng lúc.

Wrapper tạm thời cần có kế hoạch loại bỏ. Nếu giữ cả hai đường mãi mãi, hệ thống có thể phát sinh hai contract cần bảo trì.

## 4. Ví dụ trước refactoring: nhiều trách nhiệm trong một service

Giả định OrderService dùng pricing function và SDK trực tiếp:

~~~typescript
interface PaymentSdk {
  charge(input: {
    account_ref: string;
    amount: number;
    request_key: string;
  }): Promise<{
    status: "accepted" | "declined";
    reference?: string;
  }>;
}

interface SqlClient {
  execute(sql: string, params: unknown[]): Promise<void>;
}

class OrderService {
  constructor(
    private readonly paymentSdk: PaymentSdk,
    private readonly sql: SqlClient
  ) {}

  async place(order: {
    id: string;
    accountRef: string;
    subtotal: number;
    discount: number;
  }, requestKey: string): Promise<void> {
    const total = order.subtotal - order.discount;

    const payment = await this.paymentSdk.charge({
      account_ref: order.accountRef,
      amount: total,
      request_key: requestKey
    });

    if (payment.status !== "accepted" || !payment.reference) {
      throw new Error("PAYMENT_NOT_ACCEPTED");
    }

    await this.sql.execute(
      "INSERT INTO orders (id, total, payment_ref) VALUES (?, ?, ?)",
      [order.id, total, payment.reference]
    );
  }
}
~~~

Ví dụ đơn giản hóa pricing và persistence. Hệ thống thực cần xác định currency/rounding, validation, transaction, idempotency và failure handling. Không lấy snippet làm thiết kế production hoàn chỉnh.

## 5. Lát 1: bảo vệ behavior trước khi di chuyển code

Viết test cho payment request, decline, response thiếu reference và persistence:

~~~typescript
it("does not persist an order when payment is declined", async () => {
  const events: string[] = [];

  const paymentSdk: PaymentSdk = {
    charge: async () => ({ status: "declined" })
  };

  const sql: SqlClient = {
    execute: async () => {
      events.push("persist");
    }
  };

  const service = new OrderService(paymentSdk, sql);

  await expect(service.place({
    id: "O-1",
    accountRef: "A-1",
    subtotal: 100,
    discount: 0
  }, "REQ-1")).rejects.toThrow("PAYMENT_NOT_ACCEPTED");

  expect(events).toEqual([]);
});
~~~

Test bảo vệ side effect: decline không được ghi đơn như payment thành công. Nếu contract hiện tại cho phép lưu đơn Pending, expected phải phản ánh đúng trạng thái đó.

**Checkpoint 1:** test behavior quan trọng đã chạy trên implementation cũ và expected đã được xác minh.

## 6. Lát 2: tạo port và adapter mà chưa đổi workflow

Tạo hợp đồng theo ngôn ngữ ứng dụng:

~~~typescript
type ChargeRequest = {
  accountRef: string;
  amount: number;
  idempotencyKey: string;
};

type ChargeReceipt = {
  reference: string;
};

interface PaymentPort {
  charge(request: ChargeRequest): Promise<ChargeReceipt>;
}
~~~

Adapter dịch contract nội bộ sang SDK:

~~~typescript
class LegacyPaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: PaymentSdk) {}

  async charge(request: ChargeRequest): Promise<ChargeReceipt> {
    const response = await this.sdk.charge({
      account_ref: request.accountRef,
      amount: request.amount,
      request_key: request.idempotencyKey
    });

    if (
      response.status !== "accepted" ||
      typeof response.reference !== "string" ||
      response.reference.trim() === ""
    ) {
      throw new Error("PAYMENT_NOT_ACCEPTED");
    }

    return { reference: response.reference };
  }
}
~~~

Ở lát này, thêm adapter và test mapping. Chưa cần thay mọi caller. Điều đó tạo boundary có thể kiểm tra độc lập.

~~~typescript
it("maps the application request to the SDK contract", async () => {
  const received: unknown[] = [];

  const sdk: PaymentSdk = {
    charge: async input => {
      received.push(input);
      return { status: "accepted", reference: "PAY-1" };
    }
  };

  const adapter = new LegacyPaymentAdapter(sdk);

  await expect(adapter.charge({
    accountRef: "A-1",
    amount: 100,
    idempotencyKey: "REQ-1"
  })).resolves.toEqual({ reference: "PAY-1" });

  expect(received).toEqual([{
    account_ref: "A-1",
    amount: 100,
    request_key: "REQ-1"
  }]);
});
~~~

**Checkpoint 2:** adapter contract tests pass; decline và response thiếu reference được kiểm tra.

## 7. Lát 3: chuyển một caller sang port

Đổi constructor của use case để nhận PaymentPort. Giữ workflow và dữ liệu persistence như trước:

~~~typescript
class OrderServiceAfter {
  constructor(
    private readonly payment: PaymentPort,
    private readonly sql: SqlClient
  ) {}

  async place(order: {
    id: string;
    accountRef: string;
    subtotal: number;
    discount: number;
  }, requestKey: string): Promise<void> {
    const total = order.subtotal - order.discount;

    const receipt = await this.payment.charge({
      accountRef: order.accountRef,
      amount: total,
      idempotencyKey: requestKey
    });

    await this.sql.execute(
      "INSERT INTO orders (id, total, payment_ref) VALUES (?, ?, ?)",
      [order.id, total, receipt.reference]
    );
  }
}
~~~

Composition root tạo adapter:

~~~typescript
const paymentPort = new LegacyPaymentAdapter(paymentSdk);
const orderService = new OrderServiceAfter(paymentPort, sqlClient);
~~~

Caller không biết account_ref, request_key hay response status. Adapter sở hữu mapping đó.

**Checkpoint 3:** use case tests pass với fake PaymentPort; adapter tests pass với SDK fake; integration tests cần thiết vẫn chạy với môi trường provider phù hợp.

## 8. Lát tiếp theo: tách repository nếu có bằng chứng

Nếu SQL đang rò vào use case và schema thay đổi độc lập, có thể tạo:

~~~typescript
interface OrderRepository {
  save(order: {
    id: string;
    total: number;
    paymentReference: string;
  }): Promise<void>;
}
~~~

Sau đó chuyển SQL mapping vào SqlOrderRepository. Không cần tạo repository abstraction chỉ để đổi tên một lời gọi nếu không có boundary hoặc lợi ích testability rõ.

Tách repository là một lát riêng vì nó có contract và failure mode riêng. Test mapping bằng database integration test nếu cần xác minh schema, transaction và constraint.

## 9. Giữ trạng thái build/test được

| Kiểm tra | Mục đích |
| --- | --- |
| Format/lint | Phát hiện lỗi cú pháp/style theo dự án |
| Type check/compile | Phát hiện contract và kiểu không tương thích |
| Unit tests | Bảo vệ policy và logic nhỏ |
| Contract tests | Bảo vệ port/adapter |
| Integration tests | Bảo vệ database/provider wiring |
| Targeted regression tests | Bảo vệ luồng chịu tác động |
| Full suite | Xác nhận phạm vi rộng trước merge/release |
| Static analysis | Kiểm tra dependency và metric sau thay đổi |

Không phải lát nào cũng cần full suite, nhưng trước khi tích hợp hoặc phát hành cần chạy bộ kiểm tra theo chính sách dự án.

Tránh trạng thái nửa chuyển đổi kéo dài: một số caller dùng port, caller khác gọi SDK trực tiếp, hai đường có mapping khác nhau và test chỉ cover đường mới. Nếu migration cần nhiều PR, ghi rõ caller đã chuyển, caller còn lại, owner và tiêu chí xóa đường cũ.

Build xanh chứng minh compile và checks đã chạy pass theo cấu hình; nó không tự chứng minh mọi behavior đúng. Đọc test result, diff, contract và side effect liên quan.

## 10. Dùng Git checkpoint và diff để giữ khả năng quay lại

Trước một lát refactoring:

1. Xác nhận working tree và các thay đổi đang có.
2. Không ghi đè hoặc xóa công việc chưa thuộc phạm vi.
3. Tạo commit/checkpoint theo quy trình nhóm nếu phù hợp.
4. Thực hiện một thay đổi có phạm vi rõ.
5. Xem git diff và kiểm tra file ngoài ý định.
6. Chạy test tương ứng.
7. Commit khi bước có ý nghĩa và trạng thái phù hợp tiêu chí nhóm.

Các lệnh minh họa:

~~~bash
git status --short
git diff --stat
git diff --check
git diff
git add path/to/changed-files
git commit -m "Extract payment adapter"
~~~

Các lệnh này là ví dụ; cần theo branch, staging và commit policy của repository. Không chạy git reset --hard, git clean hoặc lệnh phá hủy working tree để xử lý refactor thất bại.

### 10.1. Revert khác reset

- git revert tạo commit mới đảo một commit đã ghi nhận, phù hợp với lịch sử chia sẻ.
- git reset di chuyển HEAD và có thể thay đổi staging/working tree; chỉ dùng khi hiểu rõ phạm vi và chính sách nhóm.
- git restore có thể bỏ thay đổi file; không dùng trên phần việc của người khác.
- Stash không thay thế việc hiểu trạng thái working tree và có thể làm khó theo dõi nguồn thay đổi.

Chọn thao tác theo trạng thái Git và quy trình cộng tác. Không dùng lệnh mạnh để làm sạch khi chưa xác định file nào thuộc mình.

### 10.2. Rollback code không tự rollback dữ liệu

Nếu refactor có migration schema hoặc thay đổi side effect, revert source code có thể không khôi phục dữ liệu. Cần migration tương thích ngược, backup/restore plan hoặc forward-fix theo chiến lược đã xác nhận.

## 11. Khi một checkpoint thất bại

~~~mermaid
flowchart TD
  A["Một bước không pass"] --> B["Phân loại failure"]
  B --> C{"Behavior contract bị phá?"}
  C -->|Có| D["Sửa regression hoặc revert lát thay đổi"]
  C -->|Không| E{"Test khóa implementation?"}
  E -->|Có| F["Viết lại test theo contract"]
  E -->|Không| G["Kiểm tra môi trường, fixture, tool và dependency"]
  D --> H["Chạy lại test và review diff"]
  F --> H
  G --> H
  H --> I{"Đã pass và hiểu nguyên nhân?"}
  I -->|Có| J["Tiếp tục lát kế tiếp"]
  I -->|Không| K["Dừng, thu hẹp phạm vi hoặc rollback"]
~~~

Phân loại failure:

- **Behavior regression:** output, invariant, error hoặc side effect đổi ngoài ý muốn.
- **Test brittle:** assertion khóa private method hoặc cấu trúc nội bộ.
- **Contract mismatch:** adapter và caller không cùng hiểu request/response.
- **Environment failure:** database, service test hoặc cấu hình không sẵn sàng.
- **Flaky test:** timing, randomness hoặc shared state làm kết quả không ổn định.
- **Build/config failure:** import, type, package hoặc generated artifact sai.

Chỉ cập nhật expected khi contract thực sự đổi và thay đổi đó được chấp thuận. Không gọi regression là test brittle chỉ vì nó cản refactor.

Dừng lát hiện tại khi chưa hiểu nguyên nhân failure, diff chứa thay đổi ngoài phạm vi, không có cách xác minh behavior quan trọng, migration không tương thích, side effect có thể đã xảy ra nhưng trạng thái không rõ hoặc rollback không an toàn.

## 12. Phân biệt refactoring với behavior change

| Loại thay đổi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Refactoring | Di chuyển mapping SDK vào adapter, giữ request/response contract | Test cũ tiếp tục bảo vệ behavior |
| Bug fix | Không lưu đơn khi payment decline | Test mới mô tả behavior đúng |
| Feature change | Thêm phương thức thanh toán mới | Contract và acceptance criteria mới |
| Migration | Đổi schema hoặc format persisted data | Migration/compatibility tests |
| Operational change | Thêm retry hoặc timeout policy | Test retry, idempotency và failure windows |

Nếu cần kết hợp, tách commit hoặc phần review khi có thể. Ghi rõ behavior nào được giữ và behavior nào thay đổi.

Characterization test ghi nhận hiện trạng nhưng không biến mọi hiện trạng thành behavior đúng. Khi phát hiện bug, xác nhận expected với yêu cầu và tạo test cho bug fix riêng; không đóng băng bug bằng characterization test.

## 13. Quản lý side effect và failure window

Ví dụ:

1. Payment provider đã charge thành công.
2. Database save thất bại.
3. Use case trả lỗi.
4. Caller retry và có nguy cơ charge lần nữa.

Tách adapter không tự giải quyết consistency. Cần hiểu idempotency contract, trạng thái giao dịch, reconciliation, compensation hoặc outbox nếu hệ thống yêu cầu.

Tương tự, nếu đơn đã lưu nhưng email gửi thất bại, retry toàn bộ use case có thể lặp payment hoặc insert. Tách workflow thông báo có thể là thay đổi kiến trúc riêng, cần đặc tả và test riêng.

Không tuyên bố transaction an toàn chỉ vì đã tách port/repository.

## 14. Review từng lát thay đổi

Reviewer nên có thể trả lời:

- Bước này giải quyết nguyên nhân nào?
- Behavior nào phải giữ?
- Có thay đổi public contract không?
- Caller nào đã chuyển và caller nào chưa?
- Dependency direction có tốt hơn?
- Test nào bảo vệ output, lỗi và side effect?
- Có file hoặc formatting unrelated trong diff?
- Có migration hoặc rollback risk?
- Bước tiếp theo phụ thuộc vào điều gì?

Tránh trộn rename, formatter toàn repo, thay line endings và logic move trong cùng diff nếu có thể. Dùng rename detection, chia commit hoặc tách PR để reviewer xác nhận phần di chuyển và phần logic riêng.

Nếu phát hiện smell khác trong lúc làm, ghi issue hoặc tạo lát riêng. Thay đổi unrelated làm tăng blast radius và khiến việc xác định nguyên nhân failure khó hơn.

## 15. Checklist trước khi chuyển sang lát tiếp theo

- Ý định và phạm vi bước đã rõ chưa?
- Behavior/invariant cần giữ đã được xác định?
- Test expected có nguồn độc lập và đáng tin?
- Diff chỉ chứa thay đổi liên quan?
- Code compile và checks phù hợp pass?
- Test failure đã được phân loại và hiểu?
- Public API và consumer compatibility có được xem xét?
- Side effect/failure window có được bảo vệ?
- Có trạng thái Git/checkpoint phù hợp?
- Rollback có an toàn với code và dữ liệu?
- Có thể review bước này độc lập?
- Bước tiếp theo có dependency rõ và không cần chồng thay đổi chưa xác minh?

## 16. Bài tập tình huống

### Bài A — Một PR thay đổi 30 file

Team tách pricing, đổi payment SDK, migration schema và sửa email template trong một PR. Nhiều test thất bại nhưng khó xác định nguyên nhân.

**Hướng phân tích:** Chia theo boundary và contract. Bảo vệ behavior trước, tách pricing/payment/persistence thành lát riêng, migration có compatibility plan.

### Bài B — Extract Method làm test vỡ

Test gọi private calculateTax. Sau khi chuyển logic thành hàm thuần ở module pricing, test không tìm thấy method.

**Hướng phân tích:** Nếu contract là tổng tiền/thuế, kiểm tra output và edge cases qua public policy. Không giữ private API chỉ để test tiếp tục truy cập.

### Bài C — Test pass nhưng payment bị lặp

Unit tests chỉ assert tổng tiền. Refactor vô tình gọi PaymentPort hai lần.

**Hướng phân tích:** Đây là side effect regression. Thêm interaction assertion tại PaymentPort cho số lần charge theo contract, đồng thời test idempotency/retry behavior.

### Bài D — Build xanh nhưng migration không tương thích

Code mới compile, nhưng phiên bản ứng dụng cũ không đọc được schema sau migration.

**Hướng phân tích:** Build không kiểm tra compatibility. Tách migration step, xác định deploy order, expand/contract strategy và test đọc/ghi giữa các phiên bản.

### Bài E — Rollback sau khi đã gửi email

Refactor gửi notification sớm hơn. Sau đó code được revert nhưng email đã gửi.

**Hướng phân tích:** Rollback source không đảo side effect. Đặc tả timing, idempotency và compensation; test thứ tự event/notification.

### Bài F — Working tree có thay đổi của người khác

Trong lúc refactor, phát hiện file test đã được sửa bởi contributor khác.

**Hướng phân tích:** Không reset hoặc overwrite. Giữ thay đổi đó và phối hợp qua quy trình review; thu hẹp patch vào phần được giao.

### Bài G — Một lát không thể build độc lập

Team thêm interface nhưng chưa chuyển implementation, khiến mọi caller không compile trong nhiều commit.

**Hướng phân tích:** Chọn bước tạo adapter/wrapper tương thích để giữ trạng thái tích hợp được, hoặc dùng branch/PR sequencing phù hợp. Tránh để trạng thái không build tồn tại lâu.

### Bài H — Characterization test ghi nhận bug cũ

Test cho thấy payment decline vẫn lưu đơn ở trạng thái Paid. Nhóm định giữ expected cũ vì mục tiêu là refactor.

**Hướng phân tích:** Phân biệt behavior hiện tại với behavior đúng theo contract. Tạo bug fix được chấp thuận và test expected riêng; không đóng băng bug bằng characterization test.

### Bài I — Refactor làm complexity method giảm

Method 100 dòng được chia thành mười helper nhưng không thay đổi ownership, dependency hoặc testability.

**Hướng phân tích:** Xem lại ý nghĩa từng helper. Nếu chỉ chuyển code và tăng indirection, lát refactor chưa cải thiện thiết kế. Đánh giá tổng module, không chỉ metric của method gốc.

### Bài J — Phát hiện smell ngoài phạm vi

Trong lúc tách PaymentAdapter, reviewer thấy một API trả empty string mơ hồ.

**Hướng phân tích:** Ghi issue riêng trừ khi nó là prerequisite trực tiếp. Không mở rộng lát hiện tại khiến contract payment và API lookup trộn vào nhau.

## Kết luận

Refactoring an toàn được thực hiện bằng các bước có ý định, phạm vi, behavior cần giữ và bằng chứng kiểm chứng rõ. Test trước khi di chuyển code, tạo boundary, chuyển caller từng phần, đọc diff và giữ trạng thái build/test được giúp giảm blast radius và tìm lỗi gần với nguyên nhân.

Hãy dùng checkpoint và Git để quản lý khả năng quay lại, nhưng nhớ rằng revert code không tự đảo migration hay side effect bên ngoài. Khi test thất bại, phân loại regression, brittle assertion, contract mismatch và lỗi môi trường trước khi quyết định sửa, dừng hay rollback.

**Một bước refactoring tốt đủ nhỏ để review, đủ hoàn chỉnh để kiểm chứng và đủ an toàn để tiếp tục hoặc quay lại mà không làm mất kiểm soát behavior.**
