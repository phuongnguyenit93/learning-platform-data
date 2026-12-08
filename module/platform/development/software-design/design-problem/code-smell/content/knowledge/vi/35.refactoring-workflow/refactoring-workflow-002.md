# Thiết lập kiểm thử và đường cơ sở trước khi sửa

## Mục tiêu bài học

Refactoring thay đổi cấu trúc bên trong để mã dễ hiểu, dễ kiểm thử và dễ thay đổi hơn, trong khi **hành vi đã được cam kết với caller vẫn được giữ nguyên**. Nếu bắt đầu sửa khi chưa biết hệ thống đang hoạt động ra sao, nhóm có thể vô tình đổi quy tắc nghiệp vụ, bỏ mất một nhánh lỗi hoặc làm hỏng một tích hợp mà test hiện tại chưa bao phủ.

Bài học **“Thiết lập kiểm thử và đường cơ sở trước khi sửa”** hướng dẫn cách tạo một mốc có thể kiểm chứng trước khi thay đổi code. Mốc này gồm hợp đồng hành vi, test hiện có, characterization test cho những luồng chưa được bảo vệ, dữ liệu kiểm thử tái lập được và các chỉ số kỹ thuật cần theo dõi. Sau refactoring, nhóm chạy lại cùng bộ kiểm tra và so sánh với mốc ban đầu để biết điều gì đã giữ nguyên, điều gì đã cải thiện và sai khác nào cần được giải thích.

Nội dung thuộc module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì. Khi đã xác định một vùng mã có dấu hiệu cần refactor, việc thiết lập đường cơ sở giúp kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn kỹ thuật thay đổi.

Sau bài học, bạn có thể:

- Xác định phạm vi refactor, caller, boundary và hành vi phải được bảo toàn.
- Phân biệt refactoring bảo toàn hành vi với bug fix hoặc thay đổi yêu cầu nghiệp vụ.
- Đọc trạng thái test hiện tại và ghi nhận lỗi đã tồn tại trước khi sửa.
- Viết characterization test từ hành vi quan sát được khi tài liệu hoặc test còn thiếu.
- Chọn unit, integration, contract, end-to-end và smoke test theo rủi ro của vùng mã.
- Chuẩn bị fixture đại diện, dữ liệu biên và điều kiện chạy tái lập được.
- Ghi nhận đường cơ sở về kết quả test, coverage, complexity, coupling, churn hoặc hiệu năng khi phù hợp.
- Nhận biết flaky test, test phụ thuộc môi trường và giới hạn của coverage.
- So sánh trước/sau bằng cùng lệnh, cùng dữ liệu và cùng điều kiện.
- Đưa ra quyết định dừng, thu hẹp hoặc tiếp tục refactor dựa trên bằng chứng.

## 1. Vì sao cần đường cơ sở trước khi sửa?

Một thay đổi cấu trúc có thể tác động tới nhiều lớp:

- Kết quả nghiệp vụ trả về cho caller.
- Thứ tự gọi dependency và side effect.
- Dữ liệu được ghi hoặc phát ra.
- Xử lý lỗi, timeout, retry và cancellation.
- Hợp đồng API hoặc message.
- Hiệu năng, tài nguyên và thời gian phản hồi.
- Khả năng build, khởi tạo và kiểm thử.

Nếu không có mốc trước khi sửa, một test đỏ sau refactor có thể do lỗi cũ, do môi trường, do dữ liệu không ổn định hoặc do chính thay đổi vừa thực hiện. Tương tự, test xanh không chứng minh hành vi đã được giữ nếu test không bao phủ đường đi quan trọng.

**Đường cơ sở (baseline)** là tập bằng chứng được ghi nhận trước khi thay đổi, đủ để so sánh một cách có ý nghĩa sau thay đổi. Nó không nhất thiết là một con số duy nhất hoặc một bản báo cáo lớn. Với một refactor nhỏ, baseline có thể chỉ gồm:

- Commit hoặc trạng thái working tree làm mốc.
- Lệnh test đã chạy và kết quả.
- Các test đang thất bại từ trước.
- Một vài characterization test bảo vệ hành vi quan trọng.
- Fixture/dữ liệu đầu vào đại diện.
- Một chỉ số cấu trúc cần cải thiện, chẳng hạn số nhánh hoặc số dependency của class.

Với refactor rủi ro cao, baseline có thể bao gồm thêm contract test, integration test, snapshot output, trace, hiệu năng và thống kê lỗi.

### Không phải mọi refactor đều cần cùng một mức kiểm tra

| Phạm vi thay đổi | Bằng chứng tối thiểu thường hữu ích |
| --- | --- |
| Đổi tên method hoặc Extract Method nội bộ | Test liên quan, compile/type check, hành vi đầu vào/đầu ra |
| Tách một class có nhiều trách nhiệm | Unit test theo trách nhiệm, caller test, dependency/build check |
| Di chuyển logic qua module | Contract/integration test, architecture rule, test consumer |
| Thay cách truy cập database hoặc cache | Integration test, fixture, transaction/error behavior |
| Thay luồng async hoặc event | Contract test, retry/idempotency, integration và observability |
| Refactor vùng nhạy hiệu năng | Test chức năng, workload đại diện, baseline latency/resource |

Bảng là hướng dẫn chọn mức bảo vệ, không phải checklist bắt buộc cho mọi dự án. Hãy dựa trên phạm vi ảnh hưởng và hậu quả nếu hành vi thay đổi.

## 2. Xác định đây là refactoring hay thay đổi hành vi

Trước khi viết test, ghi rõ mục tiêu:

- **Refactoring:** thay đổi cấu trúc nhưng giữ hành vi được công bố.
- **Bug fix:** sửa hành vi đang sai so với yêu cầu.
- **Feature/change request:** bổ sung hoặc thay đổi hành vi có chủ đích.
- **Migration:** chuyển dữ liệu, API hoặc cấu trúc vận hành theo một hợp đồng chuyển tiếp.

Các loại công việc có thể cùng xuất hiện trong một pull request, nhưng cần phân biệt. Nếu vừa refactor vừa sửa bug, test phải cho biết phần nào là hành vi cũ cần giữ và phần nào là hành vi mới được mong đợi.

Ví dụ: một method tính phí đang áp dụng sai quy tắc làm tròn. Nếu mục tiêu là refactor, test baseline cần ghi lại hành vi hiện tại đã được chấp nhận theo contract. Nếu mục tiêu đồng thời sửa lỗi làm tròn, phải nêu rõ các input mà output sẽ thay đổi và vì sao đó là thay đổi có chủ đích.

### Bảng hợp đồng trước khi sửa

| Câu hỏi | Nội dung cần ghi |
| --- | --- |
| Ai gọi vùng mã này? | Controller, job, service, event handler, public API |
| Input hợp lệ là gì? | Kiểu dữ liệu, giới hạn, trạng thái và quyền |
| Output được cam kết là gì? | Giá trị, schema, thứ tự, trạng thái |
| Side effect nào xảy ra? | Ghi DB, publish event, gửi email, gọi gateway |
| Lỗi được biểu diễn ra sao? | Exception, error code, Result, HTTP status |
| Tính nhất quán nào được yêu cầu? | Atomic, eventual consistency, retry |
| Điều gì phải giữ nguyên? | Invariant và hành vi observable |
| Điều gì được phép đổi? | Cấu trúc nội bộ, tên, module ownership |

Một refactor chỉ được xem là bảo toàn hành vi khi các quan sát quan trọng từ bên ngoài vẫn đáp ứng contract đã thống nhất. Không cần giữ nguyên thứ tự gọi private helper hoặc cấu trúc object nội bộ nếu caller không phụ thuộc vào chúng.

## 3. Chọn phạm vi và lập bản đồ caller

Đừng bắt đầu từ một file đơn lẻ nếu method đó được dùng qua nhiều boundary. Trước khi sửa, xác định:

1. Entry point của hành vi: API, command, UI action, job, event hoặc CLI.
2. Caller trực tiếp và gián tiếp.
3. Dependency mà vùng mã gọi tới.
4. Dữ liệu đi qua boundary.
5. Side effect và nơi lưu state.
6. Các test hiện có cho từng caller.
7. Consumer bên ngoài repository nếu API/package được công bố.

Ví dụ một `EnrollmentManager.confirm()` có thể được gọi từ:

```text
HTTP Controller ─────┐
Admin Job ───────────┼──► EnrollmentManager.confirm()
Payment Event ───────┘
                         │
                         ├──► EnrollmentRepository
                         ├──► PaymentGateway
                         └──► EventPublisher
```

Nếu chỉ test đường HTTP, job và event handler có thể bị bỏ sót. Nếu refactor chuyển method sang một application service mới, cần xác minh cả ba caller vẫn gọi đúng use case và xử lý kết quả như trước.

### Phạm vi vừa đủ

Một phạm vi quá rộng khiến khó biết test nào bảo vệ thay đổi nào. Một phạm vi quá hẹp có thể bỏ qua caller hoặc side effect bên ngoài. Hãy chọn một hành vi có thể mô tả bằng một câu, rồi mở rộng phạm vi chỉ khi dependency graph hoặc caller cho thấy cần thiết.

## 4. Kiểm tra trạng thái repository trước khi chạy test

Ghi nhận trạng thái làm việc trước khi bắt đầu:

- Branch và commit hiện tại.
- Working tree có thay đổi chưa commit hay không.
- Các file liên quan đã có chỉnh sửa từ trước không.
- Lệnh test/build nào là chuẩn của dự án.
- Test có cần service hoặc biến môi trường riêng không.

Nếu có thay đổi chưa commit, không xóa hoặc reset chúng để tạo baseline. Phân biệt rõ thay đổi có sẵn với thay đổi do refactor đang thực hiện.

Ví dụ các lệnh Git thường dùng:

```bash
git status --short
git branch --show-current
git rev-parse HEAD
git diff -- path/to/target
```

Các lệnh chỉ minh họa; dùng cú pháp và công cụ phù hợp với repository. Ghi lại commit SHA hoặc snapshot làm mốc để người khác có thể tái lập việc so sánh.

### Không thay đổi code sản phẩm trước khi biết trạng thái test ban đầu

Nếu vừa sửa code vừa chạy test lần đầu, rất khó phân biệt lỗi có sẵn và lỗi do refactor. Hãy chạy các kiểm tra liên quan trên trạng thái ban đầu trước, lưu kết quả, rồi mới bắt đầu thay đổi.

Nếu test suite quá lớn, bắt đầu bằng nhóm test liên quan và các kiểm tra build/type/lint thiết yếu. Ghi rõ phần nào chưa chạy, không gọi một baseline giới hạn là “toàn bộ test đều xanh”.

## 5. Lập danh sách test hiện có

Phân loại test theo loại hành vi mà chúng bảo vệ:

| Loại test | Phạm vi | Khi hữu ích |
| --- | --- | --- |
| Unit test | Hàm/class hoặc policy cô lập | Quy tắc tính toán, validation, state transition |
| Integration test | Nhiều thành phần cùng hoạt động | Repository, transaction, adapter, queue |
| Contract test | Hợp đồng giữa consumer và provider | API, event, plugin, service boundary |
| End-to-end test | Luồng sản phẩm qua nhiều layer | Use case quan trọng từ entry point đến kết quả |
| Smoke test | Khả năng khởi động và thực hiện thao tác tối thiểu | Build/deploy, config, dependency runtime |
| Architecture test | Quy tắc phụ thuộc và boundary | Module direction, layer, package cycle |

Không cần chạy mọi loại test cho mọi refactor. Chọn test dựa trên rủi ro và caller đã lập bản đồ.

### Tạo ma trận bảo vệ hành vi

| Hành vi | Unit | Integration | Contract/E2E | Khoảng trống |
| --- | --- | --- | --- | --- |
| Xác nhận ghi danh hợp lệ | Có | Có | Có | Không |
| Từ chối khi thiếu prerequisite | Có | Chưa | Chưa | Consumer mapping |
| Gateway timeout | Chưa | Có | Chưa | Retry behavior |
| Event giao trùng | Chưa | Có | Chưa | Idempotency |
| Caller admin job | Chưa | Chưa | Có | Quyền và audit |

Ma trận không phải báo cáo coverage theo dòng. Nó mô tả những hành vi mà nhóm cần bảo vệ và test đang nằm ở tầng nào.

## 6. Chạy test trước khi sửa và ghi kết quả

Chạy theo thứ tự phù hợp với dự án, thường từ kiểm tra nhanh tới kiểm tra rộng:

1. Type check hoặc compile.
2. Unit test liên quan.
3. Integration test liên quan.
4. Contract/architecture test.
5. End-to-end hoặc smoke test nếu phạm vi cần.
6. Toàn bộ suite khi khả thi.

Ghi lại:

- Lệnh chính xác.
- Runtime/tool version nếu ảnh hưởng.
- Exit code.
- Số test pass/fail/skip.
- Thời gian chạy.
- Test nào fail và thông báo chính.
- Service, container hoặc biến môi trường cần thiết.
- Có retry test hay không.

Ví dụ một bảng baseline:

| Kiểm tra | Lệnh | Kết quả trước sửa | Ghi chú |
| --- | --- | --- | --- |
| Type check | `npm run typecheck` | PASS | Không có lỗi |
| Unit test | `npm test -- enrollment` | 42 pass, 1 fail | Fail có từ trước: timezone fixture |
| Integration | `npm run test:integration -- enrollment` | PASS | Dùng test database |
| Architecture | `npm run test:architecture` | PASS | Boundary hiện tại hợp lệ |
| E2E | `npm run test:e2e -- enrollment` | Chưa chạy | Thiếu môi trường staging |

Các con số là ví dụ. Không tự điền số liệu giả vào báo cáo thực tế; ghi đúng kết quả đã quan sát.

### Nếu baseline đã có test fail

Không tự động xem mọi test đỏ sau refactor là lỗi mới. Trước tiên:

- Chạy lại test thất bại để xác định có ổn định không.
- Đọc lịch sử hoặc issue liên quan nếu có trong phạm vi được phép.
- Xác định test fail do behavior, fixture, môi trường hay flaky timing.
- Ghi lại failure trước sửa.
- Nếu failure liên quan trực tiếp vùng refactor, cân nhắc cô lập nguyên nhân trước khi tiếp tục.
- Nếu không thể sửa ngay, tạo bằng chứng đủ để phân biệt lỗi cũ và lỗi mới.

Nếu test cũ đang fail đúng ở behavior mà refactor có thể tác động, không nên giả định nó không quan trọng. Hãy thu hẹp thay đổi hoặc thêm một kiểm tra đáng tin cậy trước khi tiếp tục.

## 7. Characterization test: ghi lại hành vi đang tồn tại

Khi vùng mã thiếu tài liệu hoặc test, **characterization test** giúp ghi nhận hành vi quan sát được trước khi thay đổi cấu trúc. Test này đặc biệt hữu ích với legacy code, nơi không dễ xác định contract chỉ từ tên method.

Quy trình:

1. Chọn một caller hoặc entry point thực tế.
2. Cung cấp input đại diện.
3. Ghi nhận output và side effect quan sát được.
4. Xác định phần nào là hành vi được yêu cầu, phần nào có thể là bug.
5. Viết test mô tả hành vi đã xác minh.
6. Chạy test trên code hiện tại để chắc rằng nó phản ánh baseline.
7. Sau refactor, chạy lại test để kiểm tra contract.

Ví dụ một hàm tính phí:

```ts
type PriceInput = {
  baseAmount: number;
  discountPercent: number;
};

function calculateTotal(input: PriceInput): number {
  const discount =
    input.baseAmount * input.discountPercent / 100;

  return Math.round(input.baseAmount - discount);
}
```

Characterization test có thể ghi lại output cho các trường hợp đại diện:

```ts
describe("calculateTotal baseline", () => {
  test("applies a percentage discount", () => {
    expect(
      calculateTotal({
        baseAmount: 100_000,
        discountPercent: 10
      })
    ).toBe(90_000);
  });

  test("rounds a fractional result using the current rule", () => {
    expect(
      calculateTotal({
        baseAmount: 101,
        discountPercent: 10
      })
    ).toBe(91);
  });
});
```

Ví dụ dùng số nguyên đơn giản để minh họa. Trong hệ thống tiền tệ thật, cần xác định đơn vị tiền, quy tắc làm tròn, số chữ số thập phân, overflow và cách dùng decimal type. Không lấy ví dụ này làm chính sách tính tiền mặc định.

### Test ghi nhận hành vi không có nghĩa là đóng băng mọi bug

Nếu characterization test phát hiện hành vi sai đã được xác nhận là bug, đừng biến bug thành contract vĩnh viễn. Ghi lại:

- Hành vi hiện tại.
- Hành vi mong muốn.
- Bằng chứng yêu cầu hoặc quyết định của owner.
- Test nào sẽ thay đổi vì bug fix có chủ đích.

Nếu vừa refactor vừa sửa bug, chia thay đổi hoặc ít nhất tách test/commit logic để reviewer thấy rõ phần nào bảo toàn và phần nào đổi hành vi.

## 8. Chọn test theo rủi ro và boundary

Một test hữu ích kiểm tra điều caller quan sát, không khóa chặt chi tiết implementation.

### Unit test

Dùng cho quy tắc nhỏ và trạng thái domain:

- Giá trị biên.
- Invariant.
- Chuyển trạng thái.
- Validation.
- Quy tắc lựa chọn policy.

Unit test nên chạy nhanh, dữ liệu rõ và ít phụ thuộc thời gian/mạng.

### Integration test

Dùng khi hành vi phụ thuộc tương tác thật:

- Query và lưu repository.
- Transaction/rollback.
- Mapping ORM.
- Serialization.
- Adapter gọi service hoặc queue.
- Retry và idempotency.

Nếu refactor chuyển một method qua module mới nhưng vẫn dùng cùng repository, integration test giúp xác nhận wiring và persistence không đổi.

### Contract test

Dùng để xác nhận provider và consumer thống nhất về:

- Request/response schema.
- Error code và status.
- Event name, version và payload.
- Nullability và optional field.
- Idempotency, ordering hoặc retry contract nếu có.

Contract test đặc biệt quan trọng khi refactor thay interface hoặc chuyển logic qua port/adapter.

### End-to-end test

Chọn một số luồng quan trọng để kiểm tra từ entry point tới kết quả observable. E2E thường chậm và nhạy môi trường; không dùng nó thay toàn bộ unit/integration test.

### Architecture test

Dùng để bảo vệ quy tắc cấu trúc:

- Domain không phụ thuộc infrastructure.
- Module không import implementation của module khác.
- Không xuất hiện dependency cycle bị cấm.
- Adapter chỉ phụ thuộc contract được phép.
- Composition root là nơi lắp ráp implementation.

Architecture test không chứng minh nghiệp vụ đúng, nhưng bảo vệ boundary mà refactor muốn cải thiện.

## 9. Chuẩn bị test data và fixture đại diện

Một baseline đáng tin cần dữ liệu có thể tái lập. Chọn fixture đại diện cho các nhánh quan trọng, không chỉ một happy path.

Ví dụ với ghi danh:

| Nhóm dữ liệu | Trường hợp |
| --- | --- |
| Thành công | Học viên đủ điều kiện, khóa còn chỗ |
| Boundary | Khóa vừa đạt giới hạn chỗ |
| Trạng thái | Pending, confirmed, cancelled |
| Quyền | Chủ sở hữu, admin, tenant khác |
| Dữ liệu thiếu | Không có prerequisite hoặc payment reference |
| Dữ liệu biên | Số tiền bằng 0, số lượng tối đa |
| Dependency failure | Repository timeout, gateway unavailable |
| Retry | Request gửi lại cùng idempotency key |
| Concurrency | Hai request cùng cập nhật một ghi danh |

Không phải tất cả trường hợp đều cần trong một unit test. Chia chúng theo boundary và loại test phù hợp.

### Fixture phải rõ và độc lập

- Dùng factory/builder để tạo dữ liệu hợp lệ.
- Đặt tên fixture theo trạng thái và mục đích.
- Mỗi test tự chuẩn bị dữ liệu cần thiết.
- Không phụ thuộc thứ tự chạy test.
- Dọn dữ liệu sau test nếu dùng database.
- Tránh dùng ID hoặc timestamp ngẫu nhiên nếu không cố định seed.
- Không chia sẻ mutable fixture giữa các test song song.

Nếu test dùng một bộ dữ liệu chung, hãy chắc rằng test không làm thay đổi dữ liệu khiến test khác phụ thuộc vào thứ tự.

## 10. Kiểm soát thời gian, randomness và môi trường

Một số test có thể thay đổi kết quả giữa các lần chạy do:

- Date.now() hoặc timezone.
- Random ID/UUID.
- Thứ tự phần tử không được bảo đảm.
- Locale và định dạng số.
- Biến môi trường.
- Network latency.
- Dữ liệu bên ngoài thay đổi.
- Clock skew giữa service.
- Concurrency và scheduling.

Trước khi ghi baseline, xác định yếu tố nào ảnh hưởng tới kết quả.

### Tiêm clock thay vì đọc thời gian trực tiếp

```ts
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

class EnrollmentExpiryPolicy {
  constructor(private readonly clock: Clock) {}

  isExpired(expiresAt: Date): boolean {
    return this.clock.now().getTime() >= expiresAt.getTime();
  }
}
```

Test có thể dùng fixed clock:

```ts
const fixedClock: Clock = {
  now: () => new Date("2026-01-15T00:00:00.000Z")
};
```

Cách này giúp baseline tái lập và refactor có thể thay cấu trúc mà không thay thời điểm quan sát.

### Cố định randomness khi phù hợp

Nếu logic cần random, tiêm random source hoặc seed trong test. Không làm production randomness kém an toàn chỉ để test dễ hơn. Chỉ cố định nguồn randomness ở test boundary.

### Ghi môi trường cần thiết

- Runtime và compiler version.
- Timezone/locale.
- Database engine/schema version.
- Feature flags.
- Biến môi trường bắt buộc (không ghi secret).
- Service phụ thuộc và phiên bản mock/container.
- Cấu hình concurrency/worker.
- Seed dữ liệu.

Không lưu secret hoặc dữ liệu cá nhân nhạy cảm trong baseline artifact.

## 11. Test external dependency và side effect

Một refactor có thể giữ nguyên output nhưng thay đổi side effect. Ví dụ:

- Email gửi hai lần.
- Event publish trước khi transaction commit.
- Gateway bị gọi lại khi retry.
- Audit log bị thiếu.
- Cache invalidation không còn xảy ra.
- Thứ tự cập nhật database thay đổi.

Hãy liệt kê side effect và xác định cách kiểm tra.

| Side effect | Bằng chứng kiểm thử |
| --- | --- |
| Ghi database | Integration test kiểm state cuối và transaction |
| Publish event | Contract test kiểm schema; integration test kiểm thời điểm/độ lặp |
| Gửi email | Fake adapter kiểm số lần và payload; contract test với provider |
| Gọi payment gateway | Fake/contract kiểm amount, currency, idempotency key |
| Ghi audit log | Test kiểm event/audit record cần thiết |
| Invalidate cache | Test kiểm key hoặc kết quả đọc sau mutation |

Không kiểm implementation detail như “method private X được gọi đúng ba lần” nếu đó không phải contract. Kiểm side effect observable và những đảm bảo vận hành cần thiết.

### External service cần test double đúng mức

- **Stub:** trả kết quả cố định để kiểm logic caller.
- **Fake:** implementation đơn giản có hành vi gần thật.
- **Mock/spy:** kiểm lời gọi khi số lần hoặc thứ tự là một phần contract.
- **Contract test:** kiểm hai phía thực sự thống nhất schema/protocol.
- **Sandbox/integration:** kiểm adapter với dịch vụ thật trong môi trường được kiểm soát.

Không mock mọi thứ đến mức test chỉ xác nhận code gọi đúng mock mà không kiểm hành vi có ý nghĩa.

## 12. Ghi nhận đường cơ sở về cấu trúc và chất lượng

Ngoài test, có thể ghi một số chỉ số để so sánh sau refactor:

| Chỉ số | Baseline có thể ghi | Lưu ý |
| --- | --- | --- |
| Cyclomatic complexity | Complexity của method/class mục tiêu | Cùng tool và config |
| Method length | Số dòng hoặc statement | Không phải thước đo chất lượng độc lập |
| Class size | LOC, số method/field | Cần xét cohesion |
| Dependency count | Số collaborator/import trực tiếp | Phân biệt type/runtime |
| Fan-in/fan-out | Số caller và dependency | Phạm vi graph phải giống nhau |
| Duplication | Số block trùng theo công cụ | Kiểm tra semantics trước khi xóa |
| Test coverage | Line/branch coverage vùng mục tiêu | Coverage không chứng minh assertion tốt |
| Build/test duration | Thời gian trong môi trường cố định | Biến động máy/CI cần được ghi |
| Latency/resource | p50/p95, memory, CPU nếu liên quan | Dùng workload và môi trường tương đương |
| Defect/rework | Bug hoặc lần sửa lại liên quan | Cần cửa sổ và phân loại rõ |

Không cần thu thập mọi chỉ số. Chọn chỉ số gắn với lý do refactor. Nếu mục tiêu là giảm Shotgun Surgery, số dòng không phải bằng chứng chính; hãy theo dõi số file/package phải sửa cho một loại thay đổi tương tự.

### Chọn metric theo smell

| Code smell | Bằng chứng trước sửa có thể hữu ích |
| --- | --- |
| Long Method | Complexity, số nhánh, test theo outcome, các lý do thay đổi |
| Large Class | Số trách nhiệm/capability, cohesion, collaborator, nhóm method |
| Duplicate Code | Vị trí block trùng, semantics, test chung, lịch sử bug fix song song |
| Feature Envy | Field/method của object khác được truy cập, call graph, co-change |
| Shotgun Surgery | Số file/package cùng sửa cho một loại thay đổi, lịch sử co-change |

Chỉ số phải hỗ trợ câu hỏi chẩn đoán. Đừng chọn metric chỉ vì công cụ có thể xuất ra.

## 13. Coverage không đồng nghĩa với bảo vệ hành vi

Line coverage cho biết dòng nào đã được thực thi. Branch coverage cho biết nhánh nào được đi qua theo cách công cụ đo. Cả hai đều không đảm bảo test đã xác nhận kết quả đúng.

Ví dụ:

```ts
test("calls the method", () => {
  calculateDiscount(100, 10);
});
```

Test có thể tăng line coverage nhưng không assertion kết quả. Nếu refactor đổi output từ 90 thành 95, test vẫn xanh.

Một test có giá trị hơn:

```ts
test("applies ten percent discount", () => {
  expect(calculateDiscount(100, 10)).toBe(90);
});
```

Khi thiết lập baseline:

- Ghi coverage theo loại (line, branch, function) nếu dùng.
- Xem assertion và dữ liệu test.
- Xác định các nhánh quan trọng chưa được test.
- Không chạy theo mục tiêu phần trăm bằng test vô nghĩa.
- Kiểm tra test có thất bại khi hành vi bị đổi sai không.

Có thể dùng mutation testing cho vùng rủi ro cao để xem test có phát hiện thay đổi logic nhỏ hay không. Đây là công cụ bổ sung, không phải yêu cầu cho mọi refactor.

## 14. Snapshot và golden master

Snapshot hoặc golden master hữu ích khi output phức tạp, khó viết assertion thủ công:

- JSON response lớn.
- Nội dung email/PDF.
- Serialization.
- Báo cáo.
- Kết quả tính toán nhiều trường.

Baseline cần lưu output chuẩn và điều kiện tạo ra nó. Nhưng snapshot có thể che lỗi nếu cập nhật tự động mà không review diff.

Trước khi chấp nhận snapshot:

1. Xác nhận dữ liệu đầu vào đại diện.
2. Loại bỏ timestamp/ID không ổn định nếu không thuộc contract.
3. Kiểm tra output có chứa secret hoặc dữ liệu nhạy cảm không.
4. Review snapshot như một thay đổi hợp đồng.
5. Chỉ cập nhật snapshot khi sai khác là có chủ đích và được giải thích.

Đừng snapshot toàn bộ object nội bộ nếu caller chỉ quan sát một phần. Điều đó sẽ khóa implementation detail và làm refactor khó khăn hơn.

## 15. Baseline hiệu năng khi hiệu năng là một phần rủi ro

Không phải refactor nào cũng cần benchmark. Nhưng nếu thay đổi:

- Cấu trúc truy vấn hoặc số lần truy cập database.
- Thuật toán tìm kiếm/sắp xếp.
- Caching hoặc batching.
- Serialization/large object allocation.
- Concurrency, queue hoặc event processing.
- Đường chạy có yêu cầu latency rõ.

thì nên có baseline hiệu năng.

### Chọn phép đo có ý nghĩa

- p50 và p95 latency thay vì chỉ một lần chạy.
- Throughput dưới tải đại diện.
- CPU/memory khi workload ổn định.
- Số query hoặc round-trip.
- Queue lag hoặc thời gian xử lý batch.
- Error/timeout rate.

### Giữ điều kiện so sánh tương đương

- Cùng dataset hoặc dữ liệu có phân bố tương đương.
- Cùng hardware/container limits.
- Cùng phiên bản runtime và cấu hình.
- Warm-up giống nhau.
- Số lần chạy đủ để hiểu biến động.
- Tách thời gian khởi động khỏi thời gian xử lý nếu phù hợp.
- Không so local laptop với CI runner như thể cùng môi trường.

Một lần benchmark nhanh không đủ kết luận hiệu năng tăng/giảm. Ghi phương pháp và biến động, không chỉ con số đẹp nhất.

## 16. Phân biệt test fail, flaky test và môi trường lỗi

### Test fail ổn định

Cùng input và môi trường, test liên tục cho cùng một failure. Đây có thể là regression hoặc bug đã tồn tại.

### Flaky test

Test có lúc pass, lúc fail mà không có thay đổi code tương ứng. Nguyên nhân thường gặp:

- Race condition.
- Timeout quá ngắn.
- Dùng shared state.
- Phụ thuộc thứ tự.
- Clock/random không được kiểm soát.
- Network/service không ổn định.

### Environment failure

Test không thực sự chạy được do thiếu database, credential, service, port hoặc config. Đây không phải test assertion fail.

Ghi rõ ba loại này trong baseline. Nếu một test flaky, chạy lặp có kiểm soát để ước lượng độ ổn định và tìm nguyên nhân. Không xóa test hoặc tăng timeout vô điều kiện chỉ để làm CI xanh.

## 17. Lưu baseline để có thể tái lập

Một baseline hữu ích cần đủ thông tin để người khác chạy lại:

```text
Baseline ID:
  [...]

Commit / branch:
  [...]

Phạm vi refactor:
  [...]

Runtime / toolchain:
  [...]

Test commands:
  [...]

Kết quả:
  Unit:
  Integration:
  Contract:
  E2E:
  Architecture:

Known failures:
  [...]

Fixture / seed:
  [...]

Environment:
  [không ghi secret]

Metrics:
  Complexity:
  Coverage:
  Dependency count:
  Performance (nếu cần):

Behavior contracts:
  [...]

Artifacts:
  [CI run, snapshot, benchmark report]

Giới hạn:
  [...]
```

Lưu baseline ở nơi nhóm có thể truy cập và review, ví dụ CI artifact, pull request description hoặc tài liệu kỹ thuật của task. Nếu tạo file mới trong repository, hãy tuân theo quy ước dự án và phạm vi thay đổi đã được duyệt; bài học này không yêu cầu thêm một loại file baseline riêng cho mọi task.

## 18. So sánh sau refactor bằng cùng phương pháp

Sau khi refactor:

1. Chạy cùng lệnh test.
2. Dùng cùng fixture và seed.
3. Dùng cùng tool/config cho static metrics.
4. Dùng cùng workload và môi trường cho benchmark.
5. So sánh kết quả với baseline.
6. Phân loại mọi khác biệt.
7. Điều tra test mới fail hoặc behavior mới xuất hiện.
8. Ghi metric cải thiện và metric có thể xấu đi.
9. Chạy test bổ sung cho boundary mới.
10. Đảm bảo không có nhánh quan trọng bị bỏ sót.

Bảng so sánh:

| Kiểm tra | Trước sửa | Sau sửa | Kết luận |
| --- | --- | --- | --- |
| Unit test | 42 pass, 1 known fail | 43 pass, 1 known fail | Không có regression mới |
| Integration | 12 pass | 12 pass | Hành vi tích hợp được giữ |
| Branch coverage | 71% | 78% | Tăng; cần review assertion |
| Complexity method mục tiêu | 18 | 7 | Giảm theo cùng công cụ |
| Dependency count | 8 | 4 | Giảm collaborator trực tiếp |
| p95 latency | 120 ms | 123 ms | Sai khác nhỏ; cần xem độ biến động |

Các con số chỉ là ví dụ minh họa. Trong báo cáo thật, ghi kết quả đã chạy và giới hạn so sánh. Không tuyên bố “không có regression” nếu một phần test quan trọng chưa chạy.

## 19. Ví dụ thực hành: refactor một Long Method

Giả sử `calculateInvoice()` vừa kiểm tra input, tính discount, tính tax, format mô tả và lưu invoice. Mục tiêu là tách trách nhiệm nhưng giữ cùng output và side effect.

### Trước khi sửa

```ts
type InvoiceInput = {
  subtotal: number;
  discountPercent: number;
  taxPercent: number;
};

type Invoice = {
  subtotal: number;
  discount: number;
  tax: number;
  total: number;
  description: string;
};

async function calculateInvoice(
  input: InvoiceInput,
  repository: InvoiceRepository
): Promise<Invoice> {
  if (input.subtotal < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }

  if (input.discountPercent < 0 || input.discountPercent > 100) {
    throw new Error("INVALID_DISCOUNT");
  }

  if (input.taxPercent < 0 || input.taxPercent > 100) {
    throw new Error("INVALID_TAX");
  }

  const discount =
    Math.round(input.subtotal * input.discountPercent) / 100;

  const taxable = input.subtotal - discount;
  const tax = Math.round(taxable * input.taxPercent) / 100;
  const total = taxable + tax;

  const invoice: Invoice = {
    subtotal: input.subtotal,
    discount,
    tax,
    total,
    description: "Invoice total: " + total
  };

  await repository.save(invoice);
  return invoice;
}
```

Method có nhiều nhóm trách nhiệm. Trước khi tách, hãy ghi baseline:

- Input hợp lệ và không hợp lệ.
- Quy tắc rounding hiện tại.
- Output fields và description.
- Số lần repository.save được gọi.
- Lỗi validation và thứ tự ưu tiên lỗi.
- Test hiện có và khoảng trống.
- Complexity/LOC của method nếu đó là metric cần giảm.

### Characterization test trước khi refactor

```ts
test("calculates and persists an invoice using the current rules", async () => {
  const saved: Invoice[] = [];
  const repository: InvoiceRepository = {
    save: async invoice => {
      saved.push(invoice);
    }
  };

  const result = await calculateInvoice(
    {
      subtotal: 1_000,
      discountPercent: 10,
      taxPercent: 10
    },
    repository
  );

  expect(result).toEqual({
    subtotal: 1_000,
    discount: 100,
    tax: 90,
    total: 990,
    description: "Invoice total: 990"
  });

  expect(saved).toEqual([result]);
});
```

Test này kiểm cả output và side effect lưu dữ liệu. Cần bổ sung test cho validation, giá trị biên và rounding trước khi tách nếu những hành vi đó thuộc phạm vi.

### Sau khi refactor

```ts
function validateInvoiceInput(input: InvoiceInput): void {
  if (input.subtotal < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }

  if (input.discountPercent < 0 || input.discountPercent > 100) {
    throw new Error("INVALID_DISCOUNT");
  }

  if (input.taxPercent < 0 || input.taxPercent > 100) {
    throw new Error("INVALID_TAX");
  }
}

function calculateAmounts(input: InvoiceInput) {
  const discount =
    Math.round(input.subtotal * input.discountPercent) / 100;

  const taxable = input.subtotal - discount;
  const tax = Math.round(taxable * input.taxPercent) / 100;

  return {
    discount,
    tax,
    total: taxable + tax
  };
}

function buildInvoice(
  input: InvoiceInput,
  amounts: ReturnType<typeof calculateAmounts>
): Invoice {
  return {
    subtotal: input.subtotal,
    ...amounts,
    description: "Invoice total: " + amounts.total
  };
}

async function calculateInvoice(
  input: InvoiceInput,
  repository: InvoiceRepository
): Promise<Invoice> {
  validateInvoiceInput(input);
  const amounts = calculateAmounts(input);
  const invoice = buildInvoice(input, amounts);
  await repository.save(invoice);
  return invoice;
}
```

Characterization test cũ phải tiếp tục pass. Test riêng cho validation và calculation có thể được bổ sung để bảo vệ từng trách nhiệm. Việc tách method không tự chứng minh thiết kế tốt hơn; hãy xem các function mới có cohesion rõ, có abstraction thừa hoặc phụ thuộc không cần thiết không.

### Một điểm cần thận trọng về thứ tự lỗi

Nếu input có cả subtotal âm và discount vượt giới hạn, implementation trước trả INVALID_SUBTOTAL vì kiểm tra subtotal đầu tiên. Refactor đổi thứ tự validation có thể làm error code quan sát được thay đổi. Nếu caller phụ thuộc thứ tự này, đó là hành vi cần giữ hoặc phải được thay đổi có chủ đích và ghi rõ.

## 20. Kiểm tra các hành vi thường bị bỏ sót

Trước khi refactor, đặc biệt xem các trường hợp sau nếu liên quan:

- Null/undefined/empty input.
- Giá trị biên và overflow.
- Trạng thái domain không hợp lệ.
- Quyền truy cập và tenant boundary.
- Thứ tự validation và error code.
- Retry, idempotency và duplicate request.
- Transaction rollback và partial failure.
- Concurrency/race condition.
- Timezone, locale, rounding và clock.
- Event ordering và delivery lặp.
- Cache invalidation.
- Logging/audit/metrics.
- Cancellation và timeout.
- Serialization/schema compatibility.

Không cần thêm test cho mọi trường hợp trong mọi method. Hãy chọn những trường hợp mà contract hoặc rủi ro của refactor có liên quan.

## 21. Khi nào cần thêm test trước khi refactor?

Thêm test trước nếu:

- Không có test cho hành vi chính.
- Có nhiều caller dùng cùng method theo cách khác nhau.
- Code có side effect khó quan sát.
- Refactor thay boundary hoặc ownership.
- Có bug lặp lại ở vùng mã.
- Một số nhánh chỉ xảy ra với dữ liệu biên.
- Team không thống nhất về hành vi hiện tại.
- Test hiện tại chỉ kiểm implementation detail.
- Một thay đổi nhỏ có thể ảnh hưởng dữ liệu hoặc API công khai.

Không viết test chỉ để đạt một phần trăm coverage. Viết test để khóa một hành vi quan trọng và phát hiện một thay đổi sai có thể xảy ra.

### Test hiện tại đã đủ chưa?

Hãy thử hỏi:

- Nếu đổi output sai một giá trị, test có fail không?
- Nếu bỏ một side effect, test có fail không?
- Nếu đảo thứ tự hai bước có ý nghĩa, test có fail không?
- Nếu một lỗi kỹ thuật bị biến thành not found, test có fail không?
- Nếu event được gửi hai lần, test có phát hiện không?
- Nếu caller mới bỏ qua một outcome, compiler/test có phát hiện không?

Nếu câu trả lời đều là không, baseline chưa bảo vệ đủ hành vi cần thiết.

## 22. Khi baseline không thể hoàn chỉnh

Một số hệ thống legacy thiếu test, thiếu dữ liệu lịch sử hoặc phụ thuộc dịch vụ không thể dựng local. Khi đó không nên giả vờ có một baseline đầy đủ.

Có thể tiến hành theo từng lớp:

1. Ghi nhận rõ phần test đã chạy và chưa chạy.
2. Thêm characterization test cho luồng quan trọng có thể tái lập.
3. Dùng contract test hoặc sandbox cho dependency bên ngoài nếu có.
4. Thu thập log/trace đã được phép sử dụng để hiểu behavior.
5. Chọn một phạm vi refactor nhỏ hơn.
6. Tạo rollback point hoặc commit nhỏ để dễ xác định regression.
7. Theo dõi rollout nếu thay đổi được triển khai theo giai đoạn.
8. Ghi lại rủi ro chưa được kiểm chứng.

Nếu không có test bảo vệ hành vi trọng yếu và không thể dựng một cách quan sát thay thế, hãy cân nhắc dừng hoặc thu hẹp refactor. Đừng dựa vào việc “đọc code thấy có vẻ giống nhau” để khẳng định an toàn.

## 23. Checklist trước khi bắt đầu sửa

```text
[ ] Mục tiêu refactor và hành vi cần giữ đã được mô tả.
[ ] Phạm vi class/module và caller đã được xác định.
[ ] Branch, commit và working tree ban đầu đã được ghi nhận.
[ ] Các test liên quan đã được liệt kê.
[ ] Test baseline đã chạy; pass/fail/skip được ghi đúng.
[ ] Failure có sẵn và flaky test đã được phân loại.
[ ] Khoảng trống test quan trọng đã được xác định.
[ ] Characterization test đã bảo vệ behavior chưa có test.
[ ] Fixture và dữ liệu biên có thể tái lập.
[ ] Side effect và external contract đã được liệt kê.
[ ] Metric trước sửa được chọn theo mục tiêu.
[ ] Môi trường và lệnh chạy được ghi lại.
[ ] Rủi ro chưa thể kiểm chứng đã được ghi rõ.
```

Không cần mọi mục đều áp dụng. Nếu bỏ qua một mục có liên quan, ghi lý do và rủi ro.

## 24. Checklist sau khi sửa và cách ra quyết định

Sau refactor, kiểm tra:

```text
[ ] Cùng test command đã được chạy lại.
[ ] Characterization test vẫn pass.
[ ] Unit/integration/contract test liên quan pass.
[ ] Known failures vẫn được phân biệt với regression mới.
[ ] Side effect, error mapping và transaction được giữ.
[ ] Caller và consumer vẫn dùng contract đúng.
[ ] Architecture rule được kiểm tra lại.
[ ] Metric được đo bằng cùng tool/config.
[ ] Performance được so bằng cùng workload nếu có liên quan.
[ ] Diff không chứa thay đổi ngoài phạm vi.
[ ] Sai khác có chủ đích được giải thích và có test.
[ ] Test mới không khóa implementation detail không cần thiết.
```

### Quyết định dựa trên kết quả

| Kết quả | Hành động |
| --- | --- |
| Test liên quan xanh, behavior giữ nguyên, cấu trúc cải thiện | Tiếp tục review refactor |
| Có regression mới | Dừng mở rộng; xác định nguyên nhân và sửa |
| Chỉ test môi trường fail | Khôi phục điều kiện hoặc ghi giới hạn; không gán nhầm là regression |
| Flaky test làm kết quả không ổn định | Điều tra độ ổn định trước khi kết luận |
| Baseline đã fail trong vùng mục tiêu | Cô lập lỗi cũ và bổ sung bằng chứng |
| Metric không cải thiện hoặc abstraction phình thêm | Xem lại giả thuyết và lựa chọn kỹ thuật |
| Hành vi cần đổi theo yêu cầu mới | Tách rõ thay đổi behavior và test mới |

## 25. Mẫu báo cáo baseline trong pull request

```text
Mục tiêu:
  [...]

Phạm vi:
  [module, class, method, callers]

Hành vi cần giữ:
  [...]

Commit/branch baseline:
  [...]

Môi trường:
  [runtime, toolchain, config không chứa secret]

Test commands:
  [...]

Kết quả trước sửa:
  Unit:
  Integration:
  Contract:
  E2E:
  Architecture:

Known failures / flaky:
  [...]

Characterization tests:
  [...]

Fixture / test data:
  [...]

Side effects và contracts:
  [...]

Metrics trước sửa:
  [...]

Phần chưa được kiểm chứng:
  [...]

Kết quả sau refactor:
  [...]

Sai khác có chủ đích:
  [...]

Kết luận:
  [giữ nguyên / tiếp tục / thu hẹp / dừng]
```

Mẫu này giúp reviewer biết baseline được tạo như thế nào và giới hạn của kết luận. Không ghi secret, token, dữ liệu cá nhân hoặc output nhạy cảm vào pull request.

## 26. Bài tập thực hành: tách logic xác nhận ghi danh

Một service cũ vừa kiểm tra điều kiện, thu phí, cập nhật trạng thái và phát event:

```ts
async function confirmEnrollment(
  enrollmentId: string
): Promise<void> {
  const enrollment = await repository.findById(enrollmentId);

  if (!enrollment) {
    throw new Error("ENROLLMENT_NOT_FOUND");
  }

  if (enrollment.status !== "PENDING") {
    throw new Error("INVALID_ENROLLMENT_STATE");
  }

  if (!enrollment.prerequisitesCompleted) {
    throw new Error("PREREQUISITE_MISSING");
  }

  await paymentGateway.capture({
    enrollmentId,
    amount: enrollment.amount
  });

  enrollment.status = "CONFIRMED";
  await repository.save(enrollment);

  await eventPublisher.publish({
    type: "EnrollmentConfirmed",
    enrollmentId
  });
}
```

Giả sử nhóm muốn tách policy validation, payment orchestration, state transition và event publishing thành các thành phần riêng. Trước khi sửa, hãy thiết lập baseline.

### Câu hỏi

1. Xác định các caller có thể tồn tại và cách tìm chúng.
2. Liệt kê behavior observable phải giữ: kết quả, error code, thứ tự side effect và event.
3. Test nào nên chạy trước: unit, integration, contract hay E2E? Giải thích phạm vi.
4. Viết characterization test cho not found, trạng thái không hợp lệ và prerequisite chưa hoàn thành.
5. Làm thế nào kiểm tra payment capture chỉ được gọi khi validation pass?
6. Làm thế nào xác nhận event chỉ được publish sau khi trạng thái được lưu thành công?
7. Nếu payment thành công nhưng repository save thất bại, cần ghi baseline hoặc quyết định contract nào?
8. Test cần làm gì với retry để tránh capture hai lần?
9. Metric nào hữu ích nếu mục tiêu là giảm trách nhiệm của service và số collaborator?
10. Nếu baseline integration test đang fail do database container không khởi động, bạn ghi nhận thế nào?
11. Sau refactor, cùng test nào cần chạy lại và thêm architecture test nào có thể hữu ích?
12. Nêu một hành vi không nên đóng băng nếu đã được xác nhận là bug và yêu cầu sửa riêng.

### Gợi ý đối chiếu

- Caller có thể là controller, admin job, event handler hoặc command; cần tìm call site và public API.
- Contract gồm not found, invalid state, missing prerequisite, payment request, state update và event payload/order.
- Unit test bảo vệ policy và state transition; integration test bảo vệ repository/payment adapter/event wiring; contract test bảo vệ schema của gateway/event; E2E kiểm một luồng sản phẩm quan trọng.
- Fake gateway có thể ghi lại số lần capture và command; fake publisher có thể ghi event.
- Event phải không được phát nếu save thất bại, nếu đó là contract đã thống nhất.
- Payment thành công nhưng save thất bại là partial failure; cần xem idempotency, retry, outbox/saga hoặc reconciliation. Không tự giả định rollback payment.
- Baseline nên ghi failure môi trường riêng, không gọi đó là assertion fail.
- Metric có thể gồm complexity, số collaborator trực tiếp, cohesion/nhóm trách nhiệm, test coverage theo behavior và số file phải sửa cho một thay đổi tương tự.
- Nếu có bug đã xác nhận, ghi expected behavior mới và tách test/commit thay đổi đó khỏi phần refactor bảo toàn hành vi.

## 27. Ghi nhớ

**Thiết lập đường cơ sở trước khi sửa giúp biết hệ thống đang làm gì, điều gì phải được giữ và cách nhận ra regression sau refactor.** Một baseline tốt không phải là thật nhiều metric; nó là tập bằng chứng phù hợp với rủi ro của thay đổi.

Trước khi bắt đầu, hãy hỏi:

1. **Hành vi nào là contract cần giữ và hành vi nào là bug/change có chủ đích?**
2. **Ai gọi vùng mã này và side effect nào cần được bảo vệ?**
3. **Test hiện tại đã bao phủ những outcome nào, còn khoảng trống nào?**
4. **Test baseline có ổn định và tái lập được không?**
5. **Metric nào gắn trực tiếp với mục tiêu refactor?**
6. **Sau sửa, ta sẽ chạy lại cùng phương pháp nào để so sánh?**

Hãy bắt đầu từ hành vi và boundary, tạo test bảo vệ những điều quan trọng, ghi rõ kết quả ban đầu và giới hạn của chúng. Sau đó mới thay đổi cấu trúc từng bước. **Refactoring đáng tin cậy là refactoring có thể giải thích bằng bằng chứng rằng hành vi được giữ và cấu trúc thực sự tốt hơn.**
