# Chạy kiểm thử phù hợp sau từng nhóm thay đổi có ý nghĩa

Refactoring thay đổi cấu trúc code trong khi giữ nguyên hành vi mà người dùng và hệ thống đang dựa vào. Vì vậy, mỗi nhóm thay đổi có ý nghĩa cần được kiểm tra trước khi tiếp tục nhóm kế tiếp. Nếu gom nhiều thao tác rồi mới chạy test, khi một test thất bại ta sẽ khó biết thay đổi nào làm sai behavior, làm hỏng contract hay chỉ bộc lộ một lỗi đã tồn tại.

Quy trình hiệu quả bắt đầu bằng việc hiểu behavior hiện tại, chọn test có khả năng phát hiện rủi ro của thay đổi, thực hiện một lát refactor đủ nhỏ, rồi chạy lại đúng các kiểm tra liên quan. Khi lát thay đổi chạm nhiều module, persistence hoặc public API, phạm vi kiểm thử phải mở rộng tương ứng. Mục tiêu là nhận phản hồi đủ nhanh để sửa lỗi khi nguyên nhân còn rõ, đồng thời vẫn có bằng chứng ở cấp tích hợp trước khi hoàn tất.

Bài học thuộc chương **Quy trình tái cấu trúc** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng dẫn nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. Bài này trình bày cách **chạy kiểm thử phù hợp sau từng nhóm thay đổi có ý nghĩa**, từ characterization test ban đầu đến regression suite và xác minh sau tích hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao refactoring cần được kiểm tra thường xuyên trong suốt quá trình thay đổi.
- Xác định một nhóm thay đổi có ý nghĩa dựa trên behavior, invariant, side effect hoặc boundary.
- Ghi nhận baseline test trước khi bắt đầu và phân biệt lỗi có sẵn với lỗi do thay đổi mới.
- Chọn unit, component, contract, integration, end-to-end và regression tests theo phạm vi rủi ro.
- Viết characterization tests khi behavior hiện tại chưa được mô tả đầy đủ.
- Tổ chức vòng lặp refactor nhỏ: thay đổi, kiểm tra, đọc kết quả, rồi mới tiếp tục.
- Đánh giá assertion có kiểm tra behavior thực hay chỉ khóa vào cấu trúc implementation.
- Xử lý test thất bại, flaky test, test timeout và khác biệt môi trường có phương pháp.
- Kiểm tra các ranh giới dữ liệu, API, event, transaction và concurrency khi refactor chạm chúng.
- Dùng CI, coverage, mutation testing và test duration như bằng chứng hỗ trợ.
- Xác định điều kiện dừng, rollback và hoàn tất cho một đợt refactoring.
- Tránh chạy toàn bộ suite sau mọi chỉnh sửa nhỏ hoặc chỉ chạy một unit test khi thay đổi ảnh hưởng toàn hệ thống.

## 2. Vì sao phải kiểm thử sau từng nhóm thay đổi?

Một đợt refactoring có thể gồm nhiều thao tác: Extract Function, Move Method, Extract Class, đổi tên, thay dependency, tạo adapter, thay đổi module API và chuyển caller. Mỗi thao tác có thể hợp lý khi đứng riêng nhưng tổ hợp của chúng vẫn có thể làm thay đổi behavior.

Nếu thực hiện 15 thay đổi rồi mới chạy test, một lỗi có thể đến từ:

- Một điều kiện bị đảo khi tách method.
- Thứ tự side effect bị thay đổi.
- Một default value không còn được áp dụng.
- Một consumer không còn nhận field như trước.
- Một transaction bị chia thành hai phần.
- Một exception bị đổi thành kết quả thành công.
- Một timezone hoặc rounding rule bị mất.
- Một test fixture không phản ánh dữ liệu thật.

Chạy kiểm tra sau từng nhóm thay đổi giúp thu hẹp phạm vi tìm nguyên nhân. Nhưng “sau từng nhóm” không có nghĩa là chạy toàn bộ test suite sau mỗi lần đổi tên biến. Cần định nghĩa nhóm theo **đơn vị behavior hoặc rủi ro có thể xác minh**.

### 2.1. Vòng lặp cơ bản

~~~mermaid
flowchart TD
    A[Hiểu behavior và rủi ro hiện tại] --> B[Chọn nhóm thay đổi có ý nghĩa]
    B --> C[Thực hiện một lát refactor nhỏ]
    C --> D[Chạy kiểm tra phù hợp]
    D --> E{Kết quả đạt?}
    E -->|Có| F[Đọc diff và ghi nhận bằng chứng]
    F --> B
    E -->|Không| G[Phân loại và tái hiện lỗi]
    G --> H[Sửa nguyên nhân hoặc khôi phục lát thay đổi]
    H --> D
    F --> I[Chạy kiểm tra tích hợp / regression ở mốc phù hợp]
~~~

Vòng lặp này bảo đảm mỗi lát thay đổi có một điểm kiểm tra. Khi thất bại, dừng mở rộng phạm vi cho đến khi hiểu được nguyên nhân.

### 2.2. Lợi ích thực tế

- Lỗi được phát hiện gần thời điểm phát sinh.
- Diff nhỏ hơn nên dễ review và rollback.
- Người sửa giữ được mô hình tinh thần về thay đổi vừa thực hiện.
- Test failures có ít nguyên nhân cạnh tranh hơn.
- Có thể xác định test nào bảo vệ invariant hoặc contract.
- Giảm nguy cơ nhiều thay đổi sai bù trừ cho nhau khiến suite tình cờ xanh.
- Tạo bằng chứng cho reviewer về behavior được giữ nguyên.

## 3. Thế nào là một nhóm thay đổi có ý nghĩa?

Một nhóm thay đổi có ý nghĩa là một tập chỉnh sửa đủ nhỏ để hiểu, nhưng đủ hoàn chỉnh để xác minh một behavior hoặc một ranh giới. Nó thường tương ứng với một trong các mục tiêu:

- Tách một phép tính thuần khỏi method đang làm nhiều việc.
- Chuyển một method về class sở hữu dữ liệu/invariant.
- Thay một bản copy bằng policy dùng chung.
- Đưa một dependency ẩn vào constructor hoặc port.
- Thay một caller dùng API nội bộ bằng public contract.
- Giữ nguyên thứ tự transaction khi tách repository.
- Chuyển một consumer sang DTO/event mới.
- Thay đổi một conditional bằng state transition tường minh.

### 3.1. Nhóm quá nhỏ

Những thay đổi như đổi tên biến cục bộ, sắp xếp import hoặc sửa typo thường không cần chạy toàn bộ test suite ngay lập tức. Có thể dựa vào formatter, linter, type check hoặc test tập trung ở mốc phù hợp.

### 3.2. Nhóm quá lớn

Một commit vừa đổi schema, đổi API, chuyển 6 caller, thay transaction và xóa adapter cũ rất khó chẩn đoán nếu suite đỏ. Hãy chia theo từng boundary hoặc consumer, mỗi phần có thể được kiểm tra độc lập.

### 3.3. Tiêu chí xác định ranh giới nhóm

Trước khi bắt đầu, trả lời:

1. Behavior hoặc invariant nào đang được giữ nguyên?
2. Những file/module nào dự kiến thay đổi?
3. Side effect nào có thể đổi thứ tự hoặc nội dung?
4. Test nào có thể phát hiện lỗi của nhóm này?
5. Điều kiện nào cho phép chuyển sang nhóm tiếp theo?
6. Nếu thất bại, có thể rollback riêng nhóm này không?

Nếu không thể trả lời câu hỏi đầu tiên, có thể chưa hiểu đủ phạm vi refactor.

## 4. Ghi baseline trước khi refactor

Baseline là bằng chứng về trạng thái code và test trước khi thay đổi. Nó giúp so sánh kết quả sau mỗi lát refactor.

Ghi lại:

- Các test liên quan đang pass hay fail.
- Test nào đang bị skip hoặc flaky.
- Thời gian chạy của nhóm test quan trọng.
- Type check, lint và build hiện tại.
- Các warning đã tồn tại.
- Hành vi API, event hoặc file output cần giữ.
- Các defect đã biết.
- Các metric quan trọng nếu refactor nhằm giảm pain cụ thể.

### 4.1. Không giả định baseline luôn xanh

Một codebase legacy có thể đã có test fail trước khi bạn bắt đầu. Nếu không ghi nhận, bạn có thể nhận lỗi cũ là regression mới hoặc bỏ qua lỗi vừa phát sinh vì nghĩ nó đã có sẵn.

Hãy ghi:

| Kiểm tra | Baseline | Cách xử lý |
| --- | --- | --- |
| Unit test A | Pass | Phải tiếp tục pass |
| Integration test B | Fail từ trước | Ghi issue, không quy cho refactor nếu chưa có bằng chứng |
| Linter | 3 warning cũ | Theo dõi xem thay đổi có thêm warning mới không |
| Type check | Pass | Phải tiếp tục pass |
| Flaky test C | Không ổn định | Tách khỏi kết luận pass/fail cho đến khi điều tra |
| Build | Pass | Kiểm tra lại ở mốc tích hợp |

### 4.2. Lưu dấu vết baseline

Có thể ghi commit SHA, lệnh đã chạy, thời gian, môi trường, test report và lỗi đã biết trong PR description hoặc task notes. Không cần tạo một tài liệu dài cho mọi refactor nhỏ; chỉ cần đủ để reviewer biết kết quả nào là mới.

## 5. Chọn đúng loại test cho thay đổi

Không có một lệnh test duy nhất phù hợp với mọi thay đổi. Hãy chọn test theo behavior và boundary bị tác động.

| Loại test | Kiểm tra điều gì? | Ví dụ |
| --- | --- | --- |
| **Unit test** | Quy tắc nhỏ, function/class cô lập | Rounding, guard clause, state transition |
| **Component test** | Một thành phần cùng các dependency được kiểm soát | Application service với fake repository |
| **Contract test** | Hai phía tuân thủ public contract | Consumer và provider API/event |
| **Integration test** | Các thành phần thật kết hợp đúng | Repository với database, adapter với broker |
| **End-to-end test** | Workflow quan trọng xuyên hệ thống | Tạo đơn đến xác nhận thanh toán |
| **Regression test** | Bug đã sửa không tái xuất | Test cho incident cụ thể |
| **Architecture test** | Quy tắc dependency/ownership | Không import module internal |
| **Static checks** | Kiểu, format, lint, cấu trúc | TypeScript compiler, linter |

### 5.1. Unit test không đủ khi đổi persistence

Nếu refactor chỉ chuyển một phép tính thuần, unit test có thể đủ cho lát đó. Nhưng nếu đổi câu SQL, transaction hoặc mapping, unit test với fake không chứng minh database thật có cùng semantics. Cần integration test cho adapter.

### 5.2. End-to-end test không thay thế test tập trung

E2E có thể xác nhận workflow chính, nhưng khi fail, nguyên nhân có thể nằm ở nhiều service, network, dữ liệu hoặc UI. Unit/contract/integration tests giúp định vị lỗi nhanh hơn.

### 5.3. Architecture test có vai trò riêng

Nếu nhóm thay đổi đưa public API mới hoặc di chuyển module, cần kiểm tra dependency rules, import boundaries và cycle. Unit test xanh không chứng minh consumer không còn import internal type.

## 6. Lập bản đồ thay đổi với phạm vi kiểm thử

Trước mỗi nhóm, nối thay đổi với các test tương ứng:

| Nhóm thay đổi | Test tối thiểu | Test mở rộng khi cần |
| --- | --- | --- |
| Extract Function thuần | Unit test function và caller | Type check, regression của caller |
| Move Method | Unit test behavior trước/sau | Test các consumer |
| Extract Class | Unit tests cho trách nhiệm mới | Component tests |
| Loại Duplicate Code | Test policy dùng chung | Regression của mọi consumer |
| Đổi API public | Unit/component của provider | Contract và integration tests |
| Đổi SQL/repository | Unit tests use case với fake | Database integration/transaction tests |
| Đổi event schema | Event mapping tests | Contract, replay/compatibility tests |
| Đổi dependency direction | Unit tests liên quan | Architecture tests/build graph |
| Đổi thứ tự side effect | Test order/result/failure | Integration/outbox tests |
| Đổi concurrency handling | Unit tests cho conflict result | Integration test với database thực |

Bản đồ này không phải checklist cứng. Một nhóm có thể cần nhiều loại test hoặc ít hơn tùy mức độ ảnh hưởng. Mục tiêu là nêu rõ **vì sao test đó có thể phát hiện lỗi của thay đổi**.

## 7. Characterization tests trước khi thay đổi code legacy

Khi behavior hiện tại chưa có tài liệu hoặc test đáng tin, hãy ghi nhận behavior bằng characterization tests. Test mô tả điều hệ thống đang làm ở một số input quan trọng, kể cả khi behavior có vẻ kỳ lạ.

Ví dụ một hàm tính phí:

~~~typescript
function calculateFee(amount: number, customerType: string): number {
  if (customerType === "VIP") {
    return Math.round(amount * 0.015);
  }

  return Math.ceil(amount * 0.025);
}
~~~

Test ghi lại behavior:

~~~typescript
describe("calculateFee legacy behavior", () => {
  it.each([
    [1000, "VIP", 15],
    [1001, "VIP", 15],
    [1000, "STANDARD", 25],
    [1001, "STANDARD", 26]
  ])("preserves the current fee result", (amount, type, expected) => {
    expect(calculateFee(amount, type)).toBe(expected);
  });
});
~~~

Ví dụ chỉ minh họa cách ghi nhận output; quy tắc làm tròn thực tế phải được xác nhận với owner nghiệp vụ.

### 7.1. Characterization test khác với test yêu cầu mới

Characterization test mô tả behavior hiện tại. Test yêu cầu mô tả behavior mong muốn. Nếu behavior hiện tại có bug, không nên sửa kỳ vọng trong cùng một bước mà không ghi rõ đó là bug fix.

Có thể chia:

1. Ghi nhận behavior hiện tại.
2. Xác định behavior sai và có bằng chứng.
3. Viết test mới cho behavior mong muốn.
4. Thay đổi logic để đáp ứng test mới.
5. Giữ các characterization tests còn đúng.

### 7.2. Chọn input có giá trị

Ưu tiên:

- Boundary values.
- Nhánh điều kiện quan trọng.
- Dữ liệu thiếu hoặc null.
- Trạng thái hiếm nhưng hợp lệ.
- Error/exception.
- Side effect và thứ tự.
- Một số dữ liệu production đã ẩn danh hoặc fixture đã xác nhận.

Không cần chụp mọi input có thể có. Chọn các trường hợp giúp hiểu contract và rủi ro.

## 8. Vòng lặp refactor nhỏ

Một vòng lặp thực tế:

### Bước 1 — Chọn một mục tiêu có thể xác minh

Ví dụ: tách phép tính discount khỏi CheckoutService nhưng giữ nguyên output.

### Bước 2 — Đọc caller và test

Xác định input, output, side effect, nullability, exception và các consumer.

### Bước 3 — Viết hoặc xác nhận test bảo vệ behavior

Nếu test hiện tại đủ, không viết lại cho đủ số lượng. Nếu thiếu boundary case, bổ sung trước khi đổi code.

### Bước 4 — Thực hiện một nhóm thay đổi nhỏ

Extract Function, Move Method hoặc thêm adapter. Tránh thay đổi semantics trong bước refactor nếu mục tiêu là bảo toàn behavior.

### Bước 5 — Chạy test phù hợp

Chạy unit/component tests trực tiếp liên quan, type check hoặc lint nếu thay đổi ảnh hưởng type/style. Nếu thay đổi boundary, thêm contract/architecture tests.

### Bước 6 — Đọc kết quả và diff

Xác minh test đã chạy đúng file/target, không bị skip hoặc chỉ pass do filter sai. Đọc diff để phát hiện thay đổi ngoài ý định.

### Bước 7 — Ghi nhận và tiếp tục

Nếu đạt, ghi lại test đã chạy và chuyển sang nhóm tiếp theo. Nếu không đạt, dừng và xử lý trước khi mở rộng phạm vi.

### 8.1. Không cần chạy mọi test sau mọi chỉnh sửa nhỏ

Ví dụ đổi tên một biến cục bộ có thể chỉ cần type check hoặc test mục tiêu ở mốc commit. Nhưng sau khi thay đổi public method signature, state transition hoặc repository contract, cần chạy tất cả test bị ảnh hưởng.

Tần suất chạy test nên cân bằng giữa tốc độ feedback và phạm vi rủi ro. Không tiết kiệm bằng cách bỏ kiểm tra cần thiết; cũng không làm feedback chậm đến mức developer trì hoãn chạy test.

## 9. Ví dụ xuyên suốt: refactor tính discount

Một CheckoutService ban đầu:

~~~typescript
class CheckoutService {
  calculateDiscount(
    customer: Customer,
    cart: Cart
  ): number {
    if (customer.type === "VIP") {
      if (cart.total >= 2_000_000) {
        return Math.floor(cart.total * 0.10);
      }
      return Math.floor(cart.total * 0.05);
    }

    if (customer.type === "MEMBER" && cart.total >= 1_000_000) {
      return Math.floor(cart.total * 0.03);
    }

    return 0;
  }
}
~~~

Mục tiêu là tách policy ra để CheckoutService điều phối checkout, còn discount policy sở hữu quy tắc giảm giá.

### 9.1. Nhóm 0 — Baseline

- Chạy unit tests hiện có.
- Ghi nhận các test fail từ trước.
- Xác nhận các case VIP, MEMBER và customer thường.
- Ghi lại rounding và boundary values.
- Đọc caller để biết discount có được tính trước hay sau tax/shipping.

Không refactor trước khi hiểu semantics của total và rounding.

### 9.2. Nhóm 1 — Characterization tests

Viết test cho:

- VIP dưới ngưỡng.
- VIP đúng ngưỡng.
- VIP trên ngưỡng.
- MEMBER dưới ngưỡng.
- MEMBER đúng ngưỡng.
- Customer thường.
- Cart total bằng 0.
- Cart total âm nếu domain có thể nhận dữ liệu này.

Chạy test và xác nhận chúng pass với code hiện tại. Nếu test phát hiện behavior bất ngờ, ghi nhận và hỏi owner trước khi đổi rule.

### 9.3. Nhóm 2 — Extract Function cho phép tính

Tách từng nhánh thành function thuần nhưng giữ cùng công thức. Chạy các unit tests cho function mới và characterization tests của CheckoutService.

Nếu output khác, dừng và tìm nguyên nhân; không tiếp tục chuyển class khi phép tính chưa được xác minh.

### 9.4. Nhóm 3 — Extract Class hoặc Move Method

Tạo DiscountPolicy và chuyển logic vào đó. Chạy:

- Unit tests cho DiscountPolicy.
- Regression tests của CheckoutService.
- Type check.
- Test các caller khác nếu có.

Xác nhận constructor/wiring không thay đổi behavior hoặc lifecycle.

### 9.5. Nhóm 4 — Chuyển consumer

Nếu invoice hoặc promotion preview cũng dùng discount, chuyển từng consumer sang policy. Sau mỗi consumer, chạy test riêng và các regression liên quan.

Không xóa bản copy cũ cho đến khi đã xác minh mọi consumer dùng policy mới và không có behavior khác biệt có chủ đích.

### 9.6. Nhóm 5 — Xóa code cũ và kiểm tra toàn phạm vi

Sau khi tất cả consumer chuyển:

- Xóa implementation trùng.
- Tìm import/caller còn sót.
- Chạy toàn bộ unit/component tests liên quan.
- Chạy contract/integration tests nếu policy là API dùng chung.
- Kiểm tra build, type check, lint và CI.
- Review diff để bảo đảm chỉ thay đổi dự kiến.

Đây là một đợt refactor hoàn chỉnh vì mỗi nhóm có mục tiêu và bằng chứng riêng.

## 10. Test sau khi đổi thứ tự side effect

Một refactor có thể vô tình đổi thứ tự:

Trước:

1. Kiểm tra điều kiện.
2. Ghi trạng thái đơn.
3. Commit transaction.
4. Phát event qua outbox.

Sau refactor:

1. Gửi event trực tiếp.
2. Ghi trạng thái đơn.
3. Commit transaction.

Hai cách có behavior khác nhau khi database lỗi sau bước gửi event.

Test cần kiểm tra:

- Event không được công bố như đã hoàn tất nếu transaction chưa commit.
- Outbox record được ghi cùng transaction nếu đó là contract.
- Retry không phát event trùng.
- Lỗi notifier không làm trạng thái domain quay lại sai.
- Consumer xử lý event duplicate an toàn nếu delivery at-least-once.

Không chỉ assert method được gọi; cần kiểm tra trạng thái và side effect có ý nghĩa.

## 11. Test sau khi đổi persistence hoặc query

Khi chuyển repository, test cần xác minh semantics:

- Null/not found.
- Sorting và pagination.
- Filtering.
- Timezone/timestamp mapping.
- Decimal/rounding nếu lưu tiền.
- Transaction boundaries.
- Unique constraints.
- Optimistic locking.
- Isolation/concurrency.
- Migration và rollback.

Unit test với fake có thể kiểm tra use case phản ứng với repository result. Integration test phải xác minh SQL adapter thật đáp ứng contract.

### 11.1. Fake không chứng minh database thật

Một in-memory fake có thể cho phép update hai lần hoặc trả thứ tự insertion ổn định. Database có thể có unique constraint, isolation và ordering khác. Đừng kết luận persistence refactor an toàn chỉ từ fake test.

### 11.2. Kiểm thử migration

Nếu thay đổi schema hoặc mapping:

1. Chạy migration trên schema đại diện.
2. Kiểm tra dữ liệu cũ.
3. Xác minh default/null handling.
4. Kiểm tra rollback hoặc forward recovery.
5. Chạy repository integration tests.
6. Xác nhận các consumer cũ được hỗ trợ trong thời gian chuyển tiếp.

Migration data có thể không đảo ngược hoàn toàn. Khi đó cần backup, dry-run, verification và kế hoạch phục hồi rõ.

## 12. Test sau khi đổi public API hoặc module boundary

Khi đổi public method, DTO, event hoặc module exports:

- Unit tests của provider.
- Consumer tests.
- Contract tests.
- Architecture tests.
- Compatibility tests cho version cũ.
- Integration tests nếu serialization/network/database bị ảnh hưởng.

Ví dụ đổi một result từ boolean sang discriminated union:

~~~typescript
type CancelResult =
  | { ok: true; state: "CANCELLED" }
  | { ok: false; reason: "NOT_FOUND" | "NOT_CANCELLABLE" };
~~~

Consumer cần được cập nhật để xử lý mọi variant. Test nên xác minh mapping và behavior khi nhận từng kết quả, không chỉ compile.

### 12.1. Exhaustive checking

TypeScript có thể giúp compiler phát hiện variant chưa xử lý:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unhandled result: " + String(value));
}

function messageFor(result: CancelResult): string {
  if (result.ok) return "Cancellation accepted";

  switch (result.reason) {
    case "NOT_FOUND":
      return "Order not found";
    case "NOT_CANCELLABLE":
      return "Order cannot be cancelled";
    default:
      return assertNever(result);
  }
}
~~~

Type check là một phần của bằng chứng, nhưng không thay contract/integration tests cho serialization và consumer runtime.

## 13. Phân tầng kiểm thử để feedback đủ nhanh

Một cách tổ chức phổ biến là chạy kiểm tra nhanh thường xuyên, kiểm tra rộng ở các mốc thích hợp:

| Thời điểm | Kiểm tra gợi ý | Mục tiêu |
| --- | --- | --- |
| Sau thay đổi nhỏ có logic | Unit tests liên quan | Phản hồi nhanh về behavior |
| Sau nhóm thay đổi trong component | Component tests + type check | Xác minh phối hợp trong module |
| Sau đổi public contract | Contract tests + consumer tests | Bảo vệ compatibility |
| Sau đổi persistence/integration | Integration tests | Xác minh adapter/hạ tầng |
| Trước merge | Full relevant suite + lint/build | Phát hiện regression rộng |
| Trước release | E2E/critical path + migration/operational checks | Xác minh workflow và triển khai |
| Sau deploy | Smoke/health checks và telemetry | Phát hiện vấn đề trong môi trường thật |

Đây không phải một thứ bậc tuyệt đối. Một dự án có thể dùng testing pyramid, testing trophy hoặc cấu trúc khác. Điều quan trọng là có test đủ nhanh cho logic và test đủ thực tế cho boundary.

### 13.1. Chạy theo dependency graph

Nếu module A phụ thuộc B, thay đổi B có thể ảnh hưởng consumer của A. Dùng build/test graph của dự án để chạy đúng phạm vi phụ thuộc. Không chỉ chạy test trong folder vừa sửa nếu public API được dùng rộng hơn.

### 13.2. Test suite nên có feedback time hợp lý

Unit tests thường nên chạy nhanh và ổn định. Integration/E2E có thể chậm hơn, nên chạy theo trigger hoặc ở mốc phù hợp. Nếu mọi test đều chậm, developer sẽ trì hoãn kiểm tra và feedback loop mất tác dụng.

## 14. Xử lý khi test thất bại

Khi một test đỏ sau nhóm thay đổi:

### Bước 1 — Dừng mở rộng refactor

Không thêm nhóm thay đổi mới khi chưa hiểu failure. Điều này giữ phạm vi lỗi nhỏ.

### Bước 2 — Xác minh test thực sự chạy

Kiểm tra test filter, skip, timeout, environment, fixture và output. Một lệnh có exit code 0 nhưng không chạy test mục tiêu không phải bằng chứng hợp lệ.

### Bước 3 — Tái hiện

Chạy riêng test thất bại, sau đó chạy nhóm test gần nhất. Nếu lỗi chỉ xảy ra khi chạy cả suite, điều tra shared state, order dependency hoặc concurrency.

### Bước 4 — Phân loại failure

| Loại failure | Câu hỏi |
| --- | --- |
| Behavior regression | Output/state/side effect có đổi ngoài ý muốn? |
| Contract break | Consumer/provider không còn cùng hiểu input/result? |
| Test expectation cũ | Test khóa vào implementation thay vì behavior? |
| Baseline failure | Lỗi đã có trước refactor? |
| Flaky/environment | Có phụ thuộc thời gian, network, timezone hoặc thứ tự? |
| Build/type failure | Signature, import hoặc type contract bị đổi? |
| Infrastructure failure | Database, service hoặc runner có vấn đề? |

### Bước 5 — Sửa nguyên nhân nhỏ nhất

Nếu refactor làm đổi behavior ngoài ý muốn, khôi phục behavior trước rồi tiếp tục. Nếu test cũ sai vì contract đã được thay đổi có chủ đích, cập nhật test sau khi có bằng chứng và xác nhận yêu cầu.

### Bước 6 — Chạy lại test liên quan và mở rộng

Sau khi sửa, chạy test thất bại, nhóm test liên quan và regression suite rộng hơn ở mốc phù hợp. Không chỉ chạy lại đúng test một lần rồi bỏ qua các consumer khác.

### 14.1. Không xóa hoặc skip test để làm CI xanh

Nếu test fail, cần hiểu lý do. Xóa test hoặc thêm skip mà không có kế hoạch thay thế làm mất bằng chứng bảo vệ behavior. Nếu test không còn phù hợp, thay bằng test contract mới và giải thích trong review.

### 14.2. Không sửa expected output theo implementation mới một cách máy móc

Nếu output đổi, xác định đó là bug hay behavior change được yêu cầu. Refactoring bảo toàn behavior không nên tự thay đổi kết quả chỉ để test pass.

## 15. Flaky tests và test không ổn định

Flaky test có thể pass hoặc fail mà không có thay đổi code liên quan. Nguyên nhân thường gặp:

- Thời gian hệ thống hoặc timezone.
- Random không được seed/điều khiển.
- Shared mutable state.
- Test chạy song song tranh chấp resource.
- Network/service không ổn định.
- Eventual consistency.
- Sleep dựa trên thời gian thật.
- Cleanup không hoàn tất.
- Test phụ thuộc thứ tự.

### 15.1. Không coi retry test là cách sửa flaky test

Chạy lại cho đến khi xanh chỉ che giấu tính không ổn định. Ghi nhận flaky, tái hiện và tìm dependency. Nếu tạm thời quarantine test, cần owner và điều kiện gỡ quarantine.

### 15.2. Kiểm soát thời gian và random

Inject Clock/RandomSource hoặc dùng fake timers/seed rõ. Test ngày giờ cần timezone explicit. Test concurrency cần synchronization thay vì sleep ngẫu nhiên.

### 15.3. Test môi trường thật ở đúng tầng

Không mock network trong mọi test nếu cần xác minh TLS, serialization, timeout hoặc provider mapping. Giữ unit tests deterministic và có integration tests kiểm tra adapter/hạ tầng trong môi trường kiểm soát.

## 16. Assertion cần kiểm tra behavior, không chỉ execution

Test yếu:

~~~typescript
it("calls the policy", () => {
  const policy = { calculate: jest.fn().mockReturnValue(100) };
  const service = new CheckoutService(policy);

  service.checkout(orderFixture());

  expect(policy.calculate).toHaveBeenCalled();
});
~~~

Test này chứng minh method được gọi, nhưng chưa chứng minh số tiền, trạng thái hoặc side effect đúng.

Test mạnh hơn có thể kiểm tra:

- Discount được tính đúng với input đã xác định.
- Tổng tiền được lưu đúng.
- Order chuyển state hợp lệ.
- Payment provider không được gọi khi validation thất bại.
- Event được ghi sau khi commit.
- Error/result phù hợp khi policy từ chối.

### 16.1. Khi interaction assertion là cần thiết

Có những contract chính là tương tác: không gọi provider khi bị từ chối, gửi đúng idempotency key, hoặc chỉ gửi notification sau transition thành công. Khi đó mock/spy có giá trị. Nhưng nên assert điều consumer quan tâm, không assert số lần gọi helper nội bộ không thuộc contract.

### 16.2. Test không nên phản ánh cấu trúc private

Nếu Extract Function làm test fail vì tên helper đổi, có thể test đang phụ thuộc implementation. Test public behavior hoặc contract của component thay vì private method, trừ khi helper là đơn vị logic có contract riêng.

## 17. Kiểm thử khi refactor các smell thường gặp

| Smell | Nhóm thay đổi | Test phù hợp |
| --- | --- | --- |
| **Long Method** | Extract Function, Decompose Conditional | Unit tests cho nhánh/boundary và caller regression |
| **Large Class** | Extract Class, Move Method | Tests của trách nhiệm cũ/mới và consumer |
| **Duplicate Code** | Tạo policy chung, chuyển consumer | Policy unit tests và regression cho mọi bản copy |
| **Feature Envy** | Move Method về owner phù hợp | Behavior tests của object/caller và invariant |
| **Shotgun Surgery** | Module API, contract, dependency change | Contract, architecture và integration tests |
| **Divergent Change** | Tách trách nhiệm theo trục thay đổi | Unit tests theo từng policy và regression |
| **Primitive Obsession** | Value object, enum/union | Parser, validation, serialization và compatibility |
| **Data Class** | Đưa behavior về object sở hữu invariant | State transition và invariant tests |
| **Repeated Conditionals** | Policy/state machine | Transition table và branch tests |
| **Hidden Dependency** | Inject clock/repository/gateway | Unit với fake và integration cho adapter |

### 17.1. Long Method

Sau khi Extract Function, kiểm tra từng function mới và caller. Đảm bảo thứ tự kiểm tra, exception và side effect không đổi. Nếu method mới có nhiều nhánh, test boundary của từng nhánh.

### 17.2. Large Class

Sau Extract Class, test các trách nhiệm mới và integration qua public API. Đảm bảo constructor wiring, transaction và lifecycle không thay đổi. Không chỉ test class mới mà bỏ quên caller cũ.

### 17.3. Duplicate Code

Sau khi gom logic, chạy test cho tất cả consumer từng có bản copy. Các bản copy có thể đã khác nhau có chủ đích; phải xác minh semantics trước khi thay bằng một policy chung.

### 17.4. Feature Envy

Sau Move Method, kiểm tra invariant của object sở hữu dữ liệu, quyền truy cập và side effect. Không di chuyển method chỉ vì nó đọc nhiều field; test cần xác nhận behavior và ownership đúng.

### 17.5. Shotgun Surgery

Sau khi tạo boundary mới, chạy contract/architecture tests và test consumer. Kiểm tra thay đổi nội bộ có còn buộc consumer không liên quan sửa hay không.

## 18. Coverage, mutation testing và test quality

Coverage có thể cho biết code nào chưa được chạy, nhưng không cho biết assertion có đủ mạnh.

Một method có 100% line coverage vẫn có thể không test:

- Giá trị output.
- State transition sai.
- Exception/error semantics.
- Side effect bị gọi nhầm.
- Thứ tự event/commit.
- Concurrency conflict.

### 18.1. Branch coverage

Hữu ích khi refactor conditional, nhưng đạt branch coverage không bảo đảm mọi tổ hợp input hợp lệ đã được xác minh. Một số tổ hợp cần domain tests hoặc property-based tests.

### 18.2. Mutation testing

Mutation testing cố ý tạo thay đổi nhỏ như đảo điều kiện hoặc thay toán tử, rồi xem test có phát hiện không. Nếu mutation sống sót, assertion có thể thiếu hoặc case chưa được bao phủ. Mutation score cũng không phải thước đo hoàn hảo; xem mutation nào có ý nghĩa với behavior.

### 18.3. Property-based testing

Khi có invariant tổng quát, có thể sinh nhiều input và kiểm tra tính chất:

- Tổng phân bổ không âm.
- State transition bị từ chối không mutate state.
- Một command idempotent không tạo side effect trùng.
- Mapping encode/decode giữ semantics.
- Sort/filter tuân theo thứ tự và điều kiện contract.

Dùng property-based test khi nó tăng bằng chứng; không cần thêm framework chỉ để tăng số lượng test.

## 19. Test data, fixtures và database state

Refactor có thể thay đổi cách tạo object, default value hoặc mapping. Fixture phải phản ánh các trường hợp cần kiểm tra.

- Tạo dữ liệu mới cho mỗi test khi có mutable state.
- Dùng factory/builder với default hợp lệ.
- Ghi rõ field quan trọng trong test case.
- Không dùng production data chứa thông tin nhạy cảm.
- Dùng transaction/cleanup hoặc schema riêng cho integration tests.
- Không giả định thứ tự query nếu contract không cam kết.
- Kiểm tra dữ liệu cũ và dữ liệu mới nếu schema/migration thay đổi.

### 19.1. Test fixture không được che invariant

Nếu builder tự động điền paymentId, paidAt và completedAt cho mọi order, test có thể vô tình tạo state mâu thuẫn. Factory cần tạo từng trạng thái hợp lệ hoặc cho phép test chỉ rõ state cần kiểm tra.

### 19.2. Seed dữ liệu phải ổn định

Dùng ID, timestamp và dữ liệu cố định để kết quả dễ tái hiện. Randomized tests cần seed được ghi lại khi fail để có thể tái chạy.

## 20. CI và kiểm tra trước khi merge

CI giúp chạy cùng một bộ kiểm tra trong môi trường lặp lại. Một pipeline có thể gồm:

1. Format/lint.
2. Type check/compile.
3. Unit/component tests.
4. Contract/architecture tests.
5. Integration tests.
6. Build/package.
7. E2E critical paths.
8. Migration/compatibility checks nếu thay đổi schema/API.
9. Security/static analysis theo chính sách dự án.

Không phải mọi pull request cần chạy tất cả bước theo cùng cách. Có thể dùng dependency graph và risk-based triggers, nhưng kiểm tra cần thiết cho public contract hoặc persistence không nên bị bỏ qua chỉ vì file sửa nhỏ.

### 20.1. CI xanh không thay review

CI không biết mục tiêu refactor nếu test không kiểm tra behavior. Reviewer cần xem diff, test intent, side effect, API compatibility và bằng chứng đã chạy đúng target.

### 20.2. Test bị skip hoặc không được discover

Một pipeline xanh nhưng không chạy test mục tiêu không phải PASS. Kiểm tra số test được discover, filter, skip count, exit code và artifact report.

### 20.3. Chạy test song song

Parallelization giảm thời gian nhưng có thể bộc lộ shared state hoặc resource collision. Test cần isolation, unique schema/temp path và cleanup. Nếu chỉ pass khi chạy tuần tự, điều tra nguyên nhân thay vì mặc định giảm concurrency vĩnh viễn.

## 21. Điều kiện dừng và hoàn tất một nhóm refactor

Một nhóm thay đổi có thể được coi là hoàn tất khi:

- Mục tiêu behavior/invariant đã được xác định.
- Test liên quan chạy thực sự và pass.
- Test thất bại đã được phân loại và xử lý.
- Diff không chứa thay đổi ngoài phạm vi.
- API/contract và side effect được giữ đúng.
- Static checks/build phù hợp đều pass.
- Có ghi nhận các test đã chạy và các lỗi baseline còn tồn tại.
- Reviewer có thể hiểu lý do thay đổi và bằng chứng.
- Không còn consumer cũ phụ thuộc implementation đã thay thế nếu mục tiêu là xóa coupling đó.

### 21.1. Khi nào cần rollback?

Rollback nhóm thay đổi nếu:

- Không thể khôi phục behavior trong phạm vi nhỏ.
- Một invariant quan trọng bị phá và chưa có cách sửa an toàn.
- Migration/API compatibility chưa được bảo đảm.
- Test cho thấy side effect hoặc dữ liệu có thể bị ghi sai.
- Phạm vi thay đổi vượt ngoài điều có thể review/kiểm chứng.

Rollback là công cụ giữ thay đổi nhỏ và an toàn, không phải thất bại cá nhân.

### 21.2. Khi nào có thể cập nhật test?

Chỉ cập nhật kỳ vọng khi có thay đổi behavior được yêu cầu hoặc test cũ đã chứng minh là sai. Ghi rõ lý do và bổ sung test cho contract mới. Không đổi expected value chỉ vì implementation mới trả kết quả khác.

## 22. Ví dụ chiến lược kiểm thử theo rủi ro

Một thay đổi chỉ rename private helper có thể cần type check và test tập trung ở mốc phù hợp. Một thay đổi tách tax policy dùng chung cần unit tests, regression cho các consumer và contract tests nếu policy được công bố. Một thay đổi repository transaction cần integration test database. Một thay đổi event schema cần compatibility/replay tests. Một thay đổi xử lý payment cần test failure, idempotency, concurrency và critical E2E.

Hãy phân biệt **kích thước diff** với **phạm vi tác động**. Một diff 3 dòng thay đổi điều kiện authorization có thể có rủi ro cao hơn 100 dòng đổi tên và tách helper thuần.

## 23. Những sai lầm thường gặp

### Sai lầm 1 — Chỉ chạy test cuối cùng

Nhiều thay đổi tích lũy khiến khó định vị regression. Chạy test sau từng nhóm có ý nghĩa.

### Sai lầm 2 — Chạy toàn bộ suite sau mỗi thay đổi nhỏ

Feedback chậm làm người sửa trì hoãn kiểm tra. Chạy test tập trung trước, mở rộng theo phạm vi và mốc tích hợp.

### Sai lầm 3 — Chỉ chạy unit tests khi đổi database

Fake không xác minh SQL, transaction hoặc isolation. Bổ sung integration tests.

### Sai lầm 4 — Chỉ chạy E2E

E2E chậm và khó định vị lỗi. Giữ unit/component/contract tests cho feedback gần logic.

### Sai lầm 5 — Không ghi baseline

Test fail cũ bị nhầm là regression mới hoặc lỗi mới bị bỏ qua. Ghi trạng thái ban đầu.

### Sai lầm 6 — Gộp refactor và bug fix mà không phân biệt

Không biết behavior nào được giữ và behavior nào cố ý đổi. Tách mục tiêu hoặc ghi rõ test mới.

### Sai lầm 7 — Sửa expected output để test xanh

Có thể vô tình hợp thức hóa bug. Xác minh yêu cầu và semantics trước khi đổi expectation.

### Sai lầm 8 — Mock mọi thứ

Test chỉ kiểm tra lời gọi, không kiểm tra behavior. Dùng fake hoặc test state/output khi phù hợp.

### Sai lầm 9 — Test private method

Refactor implementation làm test hỏng dù behavior không đổi. Ưu tiên public behavior/contract.

### Sai lầm 10 — Retry flaky test đến khi pass

Không xử lý nguyên nhân. Tái hiện, cô lập dependency và ghi owner.

### Sai lầm 11 — Bỏ qua test skip

Pipeline có thể xanh mà không chạy test quan trọng. Kiểm tra discovery và report.

### Sai lầm 12 — Không kiểm tra side effect order

Gửi event trước commit hoặc gửi notification cho transition thất bại có thể gây lỗi. Test trạng thái và tương tác theo contract.

### Sai lầm 13 — Chỉ nhìn coverage

Coverage cao không bảo đảm assertion mạnh. Dùng boundary tests, mutation evidence và review.

### Sai lầm 14 — Fake database được coi như database thật

Fake không mô phỏng đầy đủ isolation, constraint hoặc query ordering. Bổ sung integration tests.

### Sai lầm 15 — Không test consumer sau đổi API

Provider xanh nhưng consumer runtime có thể lỗi. Chạy contract/consumer tests và compatibility checks.

### Sai lầm 16 — Chia nhóm thay đổi theo số file

Một nhóm 1 file có thể đổi public contract; nhóm 5 file có thể chỉ là một rename. Chia theo behavior và risk.

### Sai lầm 17 — Không dừng khi test đỏ

Tiếp tục refactor làm phạm vi lỗi lớn hơn. Dừng, tái hiện, phân loại và xử lý trước.

## 24. Bài tập thực hành

### Bài A — Extract Function

Bạn tách phép tính discount ra pure function, chỉ đổi một file.

**Gợi ý:** Chạy unit tests cho function và regression tests của caller, tập trung boundary/rounding. Không cần E2E nếu không có boundary thay đổi.

### Bài B — Extract Class

Bạn tách InvoiceRenderer khỏi OrderService, constructor wiring thay đổi.

**Gợi ý:** Chạy tests của renderer, OrderService và các consumer tạo invoice; type check/build. Nếu format/output là contract, so sánh snapshot/golden files.

### Bài C — Thay Duplicate Code

Ba module dùng chung một tax policy mới.

**Gợi ý:** Test policy và regression của cả ba consumer; kiểm tra từng consumer có semantics khác biệt có chủ đích không.

### Bài D — Đổi repository

Bạn chuyển từ ORM repository sang SQL adapter.

**Gợi ý:** Unit tests use case với fake chưa đủ. Chạy contract suite và database integration tests cho filtering, transaction, null, ordering và concurrency.

### Bài E — Đổi event schema

Event OrderCancelled đổi field status thành orderState.

**Gợi ý:** Test serializer/deserializer, consumer contract, event version và replay dữ liệu cũ. Không chỉ chạy producer unit test.

### Bài F — Test đỏ sau refactor

Một test hoàn tiền fail sau khi Move Method.

**Gợi ý:** Chạy riêng test, so baseline, đọc caller và side effect. Xác định lỗi logic hay test khóa implementation trước khi đổi code.

### Bài G — Test flaky

Test timeout chỉ fail khi chạy cả suite.

**Gợi ý:** Kiểm tra fake timer/global clock, shared DB rows, cleanup và parallel resource. Không thêm retry làm giải pháp cuối.

### Bài H — Thay đổi authorization ba dòng

Một điều kiện tenant được chuyển sang helper.

**Gợi ý:** Diff nhỏ nhưng impact cao. Test allowed/denied tenant, resource not found và integration security boundary.

### Bài I — Xóa private helper

Một helper private được inline vào caller.

**Gợi ý:** Test behavior public và type/lint phù hợp. Không cần test riêng helper đã bị xóa.

### Bài J — Refactor transaction

Bạn tách một method lưu order và phát event thành hai adapter.

**Gợi ý:** Kiểm tra transaction, outbox, failure giữa các bước, retry và duplicate delivery. Fake unit tests không chứng minh atomicity.

### Bài K — Migration schema

Bạn đổi decimal column và mapper.

**Gợi ý:** Kiểm tra dữ liệu cũ, precision/rounding, migration forward/rollback hoặc recovery, repository integration và consumer compatibility.

### Bài L — Một test baseline fail

Integration test đã fail trước khi bạn bắt đầu.

**Gợi ý:** Ghi baseline và tái hiện. Không quy lỗi đó cho refactor nếu không có bằng chứng; cũng không bỏ qua regression mới trong cùng test.

### Bài M — Test pass nhưng không discover case

Lệnh CI pass nhưng report cho thấy test suite có 0 tests do filter sai.

**Gợi ý:** PASS không hợp lệ. Kiểm tra test discovery, filter, exit code và report rồi chạy đúng target.

### Bài N — Nhóm thay đổi quá lớn

Một PR vừa đổi module API, schema, 5 consumer và transaction.

**Gợi ý:** Chia theo boundary/consumer, mỗi lát có contract/integration test phù hợp và rollback độc lập. Không chia chỉ theo số file.

## 25. Checklist chạy test sau từng nhóm thay đổi

- [ ] Tôi đã xác định behavior/invariant được giữ hoặc thay đổi.
- [ ] Tôi đã đọc caller và test hiện có trước khi sửa.
- [ ] Baseline test/build/lint và lỗi đã biết được ghi nhận.
- [ ] Nhóm thay đổi đủ nhỏ để hiểu và có thể rollback.
- [ ] Mỗi nhóm có test phù hợp với behavior và boundary bị tác động.
- [ ] Unit tests kiểm tra logic thuần và boundary cases.
- [ ] Component/consumer tests kiểm tra phối hợp trong module.
- [ ] Contract/architecture tests chạy khi public API hoặc dependency boundary đổi.
- [ ] Integration tests chạy khi persistence, transaction, network hoặc broker semantics đổi.
- [ ] Regression tests bảo vệ bug đã biết.
- [ ] Test được discover và thực sự chạy; không bị skip/filter sai.
- [ ] Assertion kiểm tra output, state và side effect có ý nghĩa.
- [ ] Test failure được tái hiện và phân loại trước khi tiếp tục.
- [ ] Flaky test có điều tra/owner, không chỉ retry đến khi pass.
- [ ] Test fixture ổn định, không rò mutable state hoặc phụ thuộc timezone ngầm.
- [ ] Diff được đọc sau khi test pass để phát hiện thay đổi ngoài ý định.
- [ ] Full relevant suite, build và static checks pass ở mốc tích hợp.
- [ ] API/schema/event compatibility được kiểm tra khi có thay đổi.
- [ ] Có rollback/migration plan phù hợp với rủi ro.
- [ ] Kết quả và lệnh test được ghi lại để reviewer xác minh.

## 26. Kết luận

**Chạy kiểm thử phù hợp sau từng nhóm thay đổi có ý nghĩa giúp refactoring giữ được behavior và phát hiện regression khi nguyên nhân còn dễ tìm.** Hãy xác định invariant, ghi baseline, chọn test theo phạm vi tác động và thực hiện từng lát đủ nhỏ để có thể kiểm tra độc lập. Unit tests cho logic, contract tests cho API, integration tests cho persistence/adapter và E2E cho workflow quan trọng bổ sung bằng chứng ở các tầng khác nhau.

Khi test đỏ, dừng mở rộng thay đổi, tái hiện, phân biệt lỗi baseline với regression và sửa nguyên nhân trước khi tiếp tục. Khi test xanh, vẫn đọc diff và xác nhận test thực sự được chạy. Thành công không nằm ở việc chạy nhiều test nhất, mà ở **bằng chứng phù hợp cho mỗi thay đổi, feedback đủ nhanh và behavior được bảo vệ qua từng bước refactor**.
