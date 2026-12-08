# Nhận diện mã không còn sử dụng (Dead Code)

## Mục tiêu bài học

Trong chương **Mã chết và dư thừa**, **Dead Code** là dấu hiệu cho thấy có đoạn chương trình **không còn tham gia vào những hành vi cần được hệ thống thực hiện**. Nó có thể là câu lệnh không bao giờ chạy tới, hàm không còn bên gọi, nhánh tính năng bị thay thế, hoặc đoạn mã chỉ tồn tại như di sản của một phiên bản cũ.

Tuy nhiên, kết luận “không dùng nữa” khó hơn việc thấy IDE hiển thị **0 references**. Một endpoint có thể được gọi từ ứng dụng khác; một handler có thể được nạp bằng chuỗi tên lúc chạy; một job chỉ chạy cuối tháng; một đoạn mã nằm sau feature flag có thể chỉ hoạt động trong một môi trường. Xóa nhầm những phần này có thể gây sự cố, dù build và unit test vẫn xanh.

Bài học nằm trong định hướng nhận diện các **code smell** như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để đánh giá trách nhiệm và khả năng bảo trì. Thay vì xóa mã máy móc, ta sử dụng **ngữ cảnh, bằng chứng từ code và runtime, hợp đồng, test và chỉ số** để kết luận có thể gỡ bỏ an toàn hay chưa.

Sau bài học, bạn có thể:

- Phân biệt **unreachable code**, **unused code**, **dead store**, **obsolete code** và **redundant code**.
- Phân tích **đường đi tới mã (reachability)** từ các điểm vào thực tế, không chỉ từ lời gọi tĩnh.
- Tìm các dấu hiệu chưa đủ kết luận, nhất là cơ chế **reflection, dynamic loading, dependency injection, route, event, cron và feature flag**.
- Xây dựng hồ sơ bằng chứng và đánh giá rủi ro trước khi xóa mã nghi không còn sử dụng.
- Dùng characterization, regression, contract và integration test để xác minh vùng ảnh hưởng.
- Chọn giữa **Delete Dead Code**, tách phiên bản/đường cũ, trì hoãn gỡ bỏ hoặc tiếp tục theo dõi bằng chứng.

## 1. Dead Code là gì, và vì sao phải định nghĩa chính xác?

Trong thực tế review, cụm từ “dead code” thường được dùng cho vài tình huống khác nhau. Để chẩn đoán đúng, cần phân biệt:

| Loại | Diễn giải | Ví dụ | Mức chắc chắn ban đầu |
| --- | --- | --- | --- |
| **Unreachable code** | Không tồn tại đường điều khiển hợp lệ đi tới câu lệnh, theo các giả định đã biết | Lệnh nằm ngay sau `return` vô điều kiện | Thường dễ chứng minh cục bộ |
| **Unused declaration** | Hàm, biến, lớp hoặc export chưa tìm thấy nơi tham chiếu | Một hàm private không có lời gọi tĩnh | **Chưa** chắc không có sử dụng động |
| **Dead store / dead assignment** | Gán giá trị nhưng giá trị đó không bao giờ được đọc trước khi bị ghi đè hoặc kết thúc vòng đời | Gán `subtotal = 10` rồi gán `subtotal = 20` trước khi đọc | Cần xét setter/side effect và luồng điều khiển |
| **Obsolete code** | Mã của quy tắc hoặc tính năng cũ không còn thuộc yêu cầu hiện hành | Nhánh hỗ trợ chương trình khuyến mãi đã ngừng | Cần xác nhận sản phẩm, thời điểm và dữ liệu lịch sử |
| **Redundant code** | Mã thực thi nhưng không bổ sung kết quả có ý nghĩa theo hợp đồng | Một phép kiểm tra lặp lại, đã được bảo đảm trước đó | Không đồng nghĩa unreachable; xóa có thể đổi lỗi/thứ tự |
| **Dormant/rarely executed code** | Mã hiếm khi chạy hoặc đang tạm tắt nhưng vẫn có mục đích | Handler phục hồi sự cố, chiến dịch theo mùa, migration | **Không mặc định** là dead code |

**Dead Code không đồng nghĩa với code ít chạy hoặc code không được test.** Một nhánh xử lý thảm họa không chạy trong 180 ngày có thể cực kỳ quan trọng; ngược lại, một lệnh không thể thực thi sau `return` có thể xóa mà không cần đo lưu lượng.

### Câu hỏi cốt lõi

> Trong những cấu hình và tình huống hệ thống **có nghĩa vụ hỗ trợ**, có còn đường hợp lệ nào dẫn tới mã này hoặc có thành phần nào phụ thuộc vào hợp đồng của nó không?

Câu hỏi trên có hai phần:

1. **Khả năng đi tới lúc chạy:** từ một entry point được hỗ trợ, mã có thể được thực thi không?
2. **Khả năng bị phụ thuộc:** dù không chạy trong hệ thống đang quan sát, có client, plugin, công cụ build, migration hay contract nào vẫn sử dụng nó không?

Để xóa an toàn, cần xét cả hai, không chỉ đếm số lần IDE tìm được lời gọi.

## 2. Ví dụ nhận diện rõ ràng: câu lệnh không thể chạy tới

Xem một hàm TypeScript:

```ts
function normalizeScore(score: number): number {
  if (!Number.isFinite(score)) {
    throw new Error("INVALID_SCORE");
  }

  return Math.max(0, Math.min(100, score));

  // Không có đường đi nào tới đây.
  console.log("Normalized score", score);
}
```

Ở đây `console.log` nằm **sau `return` vô điều kiện** trong cùng khối. Với luồng điều khiển này, câu lệnh không thể chạy tới. Đây là ứng viên **unreachable code** tương đối chắc chắn, vì bằng chứng nằm ngay trong cấu trúc điều khiển.

Tương tự:

```ts
function classifyStatus(status: "ACTIVE" | "LOCKED") {
  if (status === "ACTIVE") {
    return "CAN_LOGIN";
  }

  if (status === "LOCKED") {
    return "DENIED";
  }

  // Với đúng union type đã khai báo và dữ liệu được kiểm hợp lệ,
  // nhánh này không xảy ra.
  return "UNKNOWN";
}
```

Tuy nhiên, ví dụ thứ hai **chỉ chắc chắn dưới những giả định**: dữ liệu runtime thực sự chỉ thuộc hai giá trị, không bị ép kiểu bằng `as` hoặc nhận payload JSON chưa kiểm tra. Nếu có thể nhận một giá trị lạ từ API, nhánh `UNKNOWN` vẫn có thể được chạy. TypeScript chỉ kiểm kiểu tại thời điểm biên dịch; nó không tự xác thực mọi dữ liệu ngoài vào runtime.

**Bài học:** Một bằng chứng tĩnh có điều kiện. Luôn nêu điều kiện khiến đoạn mã thực sự bất khả đạt, thay vì xóa fallback vì “type nói không có trường hợp khác”.

## 3. Unused code: không thấy tham chiếu chưa đủ để xóa

Ví dụ:

```ts
function calculateLegacyFeeVnd(amountVnd: number): number {
  return Math.round(amountVnd * 0.05);
}
```

Nếu tìm kiếm trong một module không thấy lời gọi, có thể hàm đã lỗi thời. Nhưng nếu nó được export, một client trong package khác có thể đang dùng. Nếu class chứa hàm được nạp qua tên trong registry hoặc một hệ thống plugin, tìm kiếm tĩnh còn dễ bỏ sót.

So sánh hai tình huống:

| Tình huống | “Find References” thấy gì? | Điều cần xác minh |
| --- | --- | --- |
| Hàm private không export, không bị lấy địa chỉ như callback, không có cơ chế phản chiếu | Có thể 0 references | Build có bundling đặc biệt không, hàm có được gọi gián tiếp không? |
| Hàm export từ package công khai | Có thể 0 references **trong repo hiện tại** | Có client ngoài repo, plugin, script, version cũ đang dùng không? |
| Method được framework đăng ký qua decorator hoặc tên chuỗi | Có thể không thấy caller thông thường | Cấu hình route/handler, metadata, runtime registry |
| Handler chỉ dùng trong bài kiểm thử tương thích hoặc migration | Có thể hiếm references | Đường migration hay quy trình khôi phục còn được hỗ trợ không? |

**Giữ rõ sự khác biệt giữa “không thấy reference” và “không tồn tại người dùng”.** Tìm kiếm là một nguồn bằng chứng, không phải một phép chứng minh tuyệt đối cho hệ thống phân tán.

## 4. Mô hình reachability: đi từ entry point nào?

Một chương trình không chỉ có hàm `main()`. Các điểm vào có thể gồm:

- HTTP route, RPC endpoint, WebSocket handler.
- CLI command, batch tool, job scheduler hoặc cron.
- Consumer của event, message queue, webhook.
- Hook của framework, dependency injection, plugin hoặc service loader.
- Bài kiểm thử hoặc migration sử dụng những thành phần còn có hợp đồng hỗ trợ.
- API export được ứng dụng khác, extension hoặc đối tác sử dụng.

Khi phân tích reachability, có thể lập đồ thị:

```mermaid
flowchart TD
    R["Các entry point được hỗ trợ"] --> A["HTTP API"]
    R --> B["Scheduled job"]
    R --> C["Event consumer"]
    R --> D["External package / plugin"]
    A --> E["Enrollment application service"]
    B --> E
    C --> F["Legacy event handler"]
    D --> G["Dynamically loaded handler"]
    E --> H["Fee policy hiện hành"]
    E -. "không thấy lời gọi tĩnh" .-> I["Legacy fee policy?"]
    F --> I
```

Đường nét đứt trong sơ đồ là **một giả thuyết cần kiểm chứng**, không có nghĩa chắc chắn một phương thức đang hoặc không đang được gọi. Mục tiêu là lập danh sách đường đi có thể tồn tại, rồi xác nhận bằng mã, cấu hình, registry, hợp đồng và quan sát runtime khi thích hợp.

### Cách đọc đồ thị

- Một nút không có đường từ `main` vẫn có thể được gọi từ **job hoặc event**.
- Một handler chưa thấy gọi trong code nội bộ có thể được framework kích hoạt bằng **metadata/decorator**.
- Một API không có client trong repo chưa chắc vô dụng nếu nó là **public contract**.
- Một nhánh bị feature flag tắt tại một môi trường vẫn có thể mở ở môi trường khác hoặc trong quy trình khôi phục.
- Mã dành cho migration cũ có thể không chạy thường xuyên nhưng vẫn phục vụ **đường nâng cấp từ các phiên bản được hỗ trợ**.

Nên phân biệt **entry point của build hiện tại**, **entry point của hệ thống đang chạy** và **entry point trong toàn bộ phạm vi sản phẩm được hỗ trợ**.

## 5. Ví dụ xuyên suốt: mã cũ trong hệ thống ghi danh khóa học

Giả sử hệ thống ghi danh đã chuyển từ phí cố định sang một chính sách mới. Một service vẫn chứa đoạn sau:

```ts
type Enrollment = {
  id: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  tuitionVnd: number;
};

async function confirmEnrollment(enrollmentId: string) {
  const enrollment = await enrollmentRepo.get(enrollmentId);
  if (!enrollment) {
    throw new Error("ENROLLMENT_NOT_FOUND");
  }

  const statusAtLoad = enrollment.status;

  if (statusAtLoad === "CONFIRMED") {
    return { status: "CONFIRMED" as const };
  }

  const payableVnd = newTuitionPolicy.calculate(enrollment.tuitionVnd);

  // Trước đây dùng cách tính phí cũ, hiện không được tham chiếu.
  const oldPayableVnd = Math.round(enrollment.tuitionVnd * 0.95);

  if (statusAtLoad === "CONFIRMED") {
    // Nhánh này không thể chạy: phía trên đã return nếu CONFIRMED.
    await auditLog.write("Enrollment already confirmed");
  }

  await paymentGateway.charge({
    enrollmentId,
    amountVnd: payableVnd
  });

  await enrollmentRepo.markConfirmed(enrollmentId);

  return { status: "CONFIRMED" as const };
}
```

Đoạn mã dùng TypeScript rút gọn để minh họa. Nó **chưa mô tả đầy đủ** idempotency, transaction, retry, xử lý timeout hay việc kiểm soát hai yêu cầu xác nhận đồng thời. Những điều ấy cần xem riêng nếu refactoring chạm đến luồng thanh toán.

### 5.1. Phân loại từng điểm nghi ngờ

| Vị trí | Dấu hiệu | Nhận định ban đầu |
| --- | --- | --- |
| `oldPayableVnd` | Tính giá trị nhưng không được đọc | Ứng viên **unused local / dead calculation** |
| `if (statusAtLoad === "CONFIRMED")` thứ hai | Kiểm tra một trạng thái đã được loại trừ bởi `return` trước đó | Ứng viên **unreachable branch** |
| `newTuitionPolicy.calculate(...)` | Đang tính số tiền dùng để thu | **Đang hoạt động**, không xóa vì có bản tính cũ bên cạnh |
| `paymentGateway.charge(...)` | Thực hiện side effect | **Không thể** kết luận dead chỉ vì giá trị trả về không được dùng |
| `enrollmentRepo.markConfirmed(...)` | Thay trạng thái lâu dài | **Không thể** coi dư thừa chỉ vì kết quả trả về không được đọc |

Chú ý: `oldPayableVnd` là phép tính số học thuần túy trong minh họa, nên xóa biểu thức không làm mất side effect. Nhưng nếu thay bằng:

```ts
const oldPayableVnd = await legacyBillingService.fetchFee(enrollment.id);
```

thì dù biến `oldPayableVnd` không được đọc, **lời gọi** có thể có I/O, logging, cache update hoặc hiệu ứng khác. “Unused result” **không đồng nghĩa** “unused operation”. Phải xác minh tính thuần túy trước khi xóa lời gọi.

### 5.2. Bước refactoring nhỏ có thể chứng minh

Sau khi xác nhận nhánh lặp thực sự bất khả đạt trong phạm vi biến `statusAtLoad` và phép tính cũ không có hiệu ứng, ta có thể loại bỏ hai đoạn không dùng. Phần còn lại vẫn giữ thứ tự:

```ts
async function confirmEnrollment(enrollmentId: string) {
  const enrollment = await enrollmentRepo.get(enrollmentId);
  if (!enrollment) {
    throw new Error("ENROLLMENT_NOT_FOUND");
  }

  const statusAtLoad = enrollment.status;

  if (statusAtLoad === "CONFIRMED") {
    return { status: "CONFIRMED" as const };
  }

  const payableVnd = newTuitionPolicy.calculate(enrollment.tuitionVnd);

  await paymentGateway.charge({
    enrollmentId,
    amountVnd: payableVnd
  });

  await enrollmentRepo.markConfirmed(enrollmentId);

  return { status: "CONFIRMED" as const };
}
```

Lợi ích của bước này: hàm không còn một phép tính gây nhiễu và một nhánh không thể chạy, nên người đọc dễ thấy đường thành công hơn. Nhưng **chưa nên suy ra luồng thanh toán đã an toàn**; các bất biến về retry và đồng thời vẫn phải được kiểm chứng theo yêu cầu thực tế.

### 5.3. Không vội xóa mọi thứ có chữ “legacy”

Giả sử hệ thống có chức năng đối soát hóa đơn được tạo trước thời điểm áp dụng chính sách mới. Một `legacyFeePolicy` có thể còn cần để tái dựng hoặc kiểm tra các giao dịch cũ. Khi đó:

- Hàm tính phí cũ trong luồng ghi danh mới có thể là dead code.
- Policy phiên bản cũ trong hệ thống đối soát có thể **đang được sử dụng hợp lệ**.
- Một job xử lý giao dịch tồn đọng có thể cần đúng version cũ, dù không chạy hằng ngày.

Cùng một thuật toán không nhất thiết có cùng **vòng đời và hợp đồng**. Xác định phạm vi trước khi xóa.

## 6. Những trường hợp thường tạo “false positive”

### 6.1. Reflection, decorator, dependency injection và plugin

Một framework có thể khám phá route hoặc command bằng metadata, không gọi method trực tiếp từ code ứng dụng. Một công cụ plugin có thể nạp lớp theo cấu hình:

```ts
// Minh họa ý tưởng, không phải một API framework cụ thể.
const processorName = jobConfig.processorName;
const processor = await processorRegistry.resolve(processorName);
await processor.run(jobConfig.payload);
```

Method `run()` của một implementation có thể không xuất hiện trong call graph tĩnh dưới tên lớp cụ thể. Nếu chỉ tìm `LegacyProcessor.run` sẽ dễ kết luận sai. Cần đọc **registry, cấu hình deployment, metadata và danh sách job được hỗ trợ**.

### 6.2. Feature flag và build configuration

```ts
if (featureFlags.enableLegacyEnrollmentFlow) {
  return runLegacyEnrollment(request);
}

return runNewEnrollment(request);
```

Nếu flag hiện `false` trên môi trường phát triển, điều đó không chứng minh nhánh legacy đã chết ở production, staging, tenant khác hoặc trong cơ chế rollback. Cần xác nhận:

- Giá trị và **nguồn cấu hình** ở các môi trường liên quan.
- Có tenant/cohort/phiên bản client nào vẫn được gán nhánh cũ không.
- Flag dùng để thử nghiệm, rollout, khôi phục hay vận hành đặc biệt.
- Chính sách gỡ flag: ai quyết định, dựa trên bằng chứng nào và khi nào hết cần rollback.

Nếu một biến được khai báo `const false` ở **mọi build được hỗ trợ**, chứng cứ tĩnh mạnh hơn; nhưng vẫn cần kiểm tra không có biến thể build khác.

### 6.3. Public API, thư viện và consumer ngoài repository

Một export có thể không có reference trong chính repository chứa thư viện, vì người dùng nằm **bên ngoài**. Xóa nó có thể gây breaking change cho package hoặc SDK.

Cần tìm contract, tài liệu công khai, lịch sử version, deprecation policy và thông tin consumer. Khi không đủ bằng chứng, ưu tiên **đánh dấu nghi vấn** thay vì khẳng định an toàn để xóa.

### 6.4. Scheduled jobs, migration và quy trình khẩn cấp

Mã chạy vào ngày cuối quý, khi cần phục hồi dữ liệu hoặc trong migration từ bản cũ có thể không xuất hiện trong trace ngắn hạn. Cần kiểm tra lịch chạy, runbook và phạm vi phiên bản còn được hỗ trợ trước khi gỡ bỏ.

### 6.5. Tree-shaking và import có side effect

Trong JavaScript/TypeScript, một module có thể được import để **đăng ký handler hoặc chạy mã khởi tạo**:

```ts
// Import chỉ để kích hoạt phần đăng ký trong module.
import "./register-payment-handlers";
```

Việc không thấy binding được dùng **không có nghĩa import vô dụng**. Tùy bundler và metadata `sideEffects`, tree-shaking có thể giữ hoặc loại module. Phải hiểu cơ chế build và contract khởi tạo trước khi xóa import này.

## 7. Thu thập bằng chứng nhận diện: tĩnh, động và nghiệp vụ

Một quy trình chẩn đoán tốt dùng **nhiều nguồn độc lập** và ghi rõ giới hạn từng nguồn.

| Nguồn bằng chứng | Phát hiện tốt | Không đủ để khẳng định |
| --- | --- | --- |
| **Compiler/linter** (unused local, unreachable) | Biến chưa đọc, import dư, đoạn sau `return`, một số nhánh không thể chạy | Không thấy người dùng động, hợp đồng public hoặc môi trường khác |
| **Find References / call graph** | Caller trực tiếp, import, phụ thuộc nội bộ | Consumer ngoài repo, reflection, lookup qua chuỗi |
| **Build artifact / bundle analysis** | Code có được đưa vào artifact của một cấu hình hay không | Code được đóng gói không đồng nghĩa sẽ chạy; build khác có thể khác |
| **Test coverage** | Nhánh nào được bộ test hiện có thực thi | 0% coverage không chứng minh dead; test thiếu vẫn có thể bỏ sót chức năng thật |
| **Runtime tracing / logs** | Bằng chứng **đã từng chạy**, tần suất và nguồn gọi | Không quan sát thấy không có nghĩa không bao giờ chạy |
| **Cấu hình deployment/feature flag** | Nhánh nào có thể bật theo môi trường/cohort | Không luôn chứng minh các cấu hình tương lai hoặc rollback đã hết hiệu lực |
| **Lịch sử thay đổi và bug report** | Tính năng đã bị thay thế, nơi từng gây lỗi hoặc giữ tương thích | Commit cũ có thể thiếu ngữ cảnh nghiệp vụ mới |
| **Product owner / hợp đồng tích hợp / runbook** | Đường nghiệp vụ được hỗ trợ, trách nhiệm vận hành, chính sách deprecation | Cần đối chiếu với thực tế triển khai và version |

**Bằng chứng dương mạnh hơn sự vắng mặt trong một cửa sổ quan sát.** Nếu trace cho thấy một handler đã chạy tuần trước, kết luận “không dùng” sai. Nếu trace không thấy chạy trong một tuần, kết luận vẫn chưa chắc đúng.

### Phân biệt ba trạng thái bằng chứng

- **Đã chứng minh bất khả đạt trong phạm vi xác định:** ví dụ câu lệnh sau `return` vô điều kiện, hoặc điều kiện mâu thuẫn đã được xác minh trong cùng luồng điều khiển.
- **Chưa tìm thấy người dùng trong phạm vi đã kiểm tra:** ví dụ 0 references và không có trace ở một môi trường; trạng thái vẫn là **chưa xác minh toàn diện**.
- **Đã xác nhận ngừng hỗ trợ:** nghiệp vụ, chủ sở hữu hệ thống và hợp đồng đều nói đường cũ đã hết vòng đời; có căn cứ để lập kế hoạch gỡ.

Không nên gộp ba trạng thái này thành một nhãn chung “dead”.

## 8. Đặt ranh giới phạm vi trước khi kết luận

Cùng một hàm có thể chết ở bản phát hành mới, nhưng vẫn có ý nghĩa trong một công cụ phục hồi cũ hoặc khi chạy test migration. Vì thế, câu kết luận nên có **phạm vi**:

> “Trong build production phiên bản X, với tập feature flag và entry point được hỗ trợ đã xác nhận, không có đường hợp lệ nào đến hàm Y.”

Câu này chặt chẽ hơn:

> “Hàm Y không còn được dùng nữa.”

Một **sổ bằng chứng ngắn** giúp review:

| Trường | Ví dụ cách ghi |
| --- | --- |
| **Ứng viên** | `legacyEnrollmentValidator` |
| **Lý do nghi ngờ** | Không có caller tĩnh trong package hiện tại |
| **Phạm vi đã kiểm tra** | HTTP routes, job registry, event handlers của release đang hỗ trợ |
| **Ngoại lệ cần kiểm tra** | Plugin đối tác, CLI migration, feature flag rollback |
| **Bằng chứng** | Kết quả phân tích tĩnh; cấu hình/version; xác nhận từ owner; test/trace |
| **Rủi ro nếu xóa nhầm** | Lỗi đăng ký qua một kênh hoặc phiên bản cũ |
| **Trạng thái** | `OPEN`, `VERIFIED_UNUSED`, `IN_USE` hoặc `DEFERRED` |
| **Điều kiện gỡ** | Hoàn tất kiểm tra consumer, contract và rollback theo quy trình |

Tránh ghi `VERIFIED_UNUSED` chỉ vì một công cụ báo “unused”. **Điều kiện xác minh phải phù hợp mức rủi ro**.

## 9. Đánh giá rủi ro nếu xóa nhầm mã

Không phải mọi đoạn nghi dead đều có cùng hậu quả. Việc xóa một biến cục bộ không được đọc khác rất xa việc xóa một endpoint hoặc một handler hoàn tiền.

| Nhóm rủi ro | Ví dụ | Cách xử lý nên ưu tiên |
| --- | --- | --- |
| **Thấp, phạm vi cục bộ** | Biểu thức thuần túy không được sử dụng, unreachable statement sau return | Kiểm chứng điều khiển, xóa nhỏ và chạy test liên quan |
| **Trung bình, phạm vi module** | Private helper không có caller nhưng chịu ảnh hưởng của DI hoặc callback | Tìm reference động, xem registry và test đường tích hợp |
| **Cao, hợp đồng hệ thống** | Export công khai, route, event consumer, job định kỳ | Xác nhận owner/consumer, tương thích, kế hoạch deprecation |
| **Rất cao, vận hành đặc biệt** | Recovery, migration, xử lý dữ liệu lịch sử, thanh toán | Rà soát runbook, dữ liệu, rollback và yêu cầu kiểm toán trước khi gỡ |

Có thể đánh giá bằng bốn chiều: **khả năng kết luận sai**, **hậu quả khi sai**, **khả năng phát hiện sớm** và **khả năng khôi phục**. Đây là một khung định tính, không phải công thức điểm số tuyệt đối.

Ví dụ: xóa API cũ có lưu lượng bằng 0 trong 30 ngày vẫn có thể có rủi ro cao nếu một đối tác chỉ gọi API đó mỗi quý.

## 10. Test trước khi xóa: cần chứng minh điều gì?

Test là một nguồn bằng chứng, nhưng **không thay thế phân tích reachability và hợp đồng**. Với một thay đổi chỉ loại mã dead, tiêu chí mong muốn thường là **hành vi quan sát được của các đường được hỗ trợ không thay đổi**.

| Mục tiêu | Phép kiểm tra |
| --- | --- |
| Không đổi hành vi của hàm chứa đoạn bị xóa | Unit/characterization test cho đường thành công và lỗi |
| Không phá caller, callback hoặc DI | Integration test tại entry point liên quan |
| Không phá API/event/schema | Contract test và đối chiếu client được hỗ trợ |
| Không xóa nhánh rollout hợp lệ | Kiểm tra cấu hình feature flag và các biến thể build được hỗ trợ |
| Không phá migration/recovery | Test hoặc diễn tập quy trình nâng cấp/khôi phục tương ứng |
| Không đổi side effect | Test thứ tự I/O, dữ liệu được lưu, message phát ra, retry và lỗi |
| Không bỏ chức năng hiếm | Chạy test kịch bản đặc biệt và xác minh runbook/owner |

### Ví dụ test giữ luồng ghi danh

```ts
// Pseudocode minh họa: không gọi thanh toán thật trong unit test.
test("học viên đã xác nhận không bị thu tiền lần nữa", async () => {
  enrollmentRepo.get.mockResolvedValue({
    id: "E-42",
    status: "CONFIRMED",
    tuitionVnd: 100_000
  });

  const result = await confirmEnrollment("E-42");

  expect(result.status).toBe("CONFIRMED");
  expect(paymentGateway.charge).not.toHaveBeenCalled();
  expect(enrollmentRepo.markConfirmed).not.toHaveBeenCalled();
});

test("đăng ký chưa xác nhận đi qua chính sách hiện hành", async () => {
  enrollmentRepo.get.mockResolvedValue({
    id: "E-43",
    status: "PENDING",
    tuitionVnd: 100_000
  });
  newTuitionPolicy.calculate.mockReturnValue(90_000);

  await confirmEnrollment("E-43");

  expect(paymentGateway.charge).toHaveBeenCalledWith({
    enrollmentId: "E-43",
    amountVnd: 90_000
  });
});
```

Đây là **test giả định với mock**, chưa chứng minh hệ thống thanh toán có idempotency hoặc xử lý tốt khi gateway timeout. Nếu thay đổi chạm đến transaction, concurrent requests hoặc retry, cần test tích hợp phù hợp.

### Vì sao không được dùng coverage làm “bằng chứng xóa”

Một hàm có **0% line coverage** có thể chỉ ra khoảng trống kiểm thử. Nó không tự chứng minh hàm không được production gọi. Ngược lại, một hàm được test đầy đủ vẫn có thể đã ngừng dùng trong sản phẩm thật.

Cần đặt coverage cạnh **call graph, runtime entry points, hợp đồng và vòng đời tính năng**.

## 11. Phân biệt xóa mã chết với thay đổi hành vi

Một số hành động giống “dọn mã” nhưng thực chất đổi hợp đồng:

- Loại bỏ một `catch` mà trước đây chuyển lỗi thành response cụ thể.
- Xóa một điều kiện “thừa” nhưng nó quyết định **thứ tự mã lỗi** khi có nhiều đầu vào không hợp lệ.
- Xóa một lời gọi kết quả không dùng nhưng thực hiện **ghi log, thống kê hoặc I/O**.
- Xóa branch “legacy” dù chưa hết giai đoạn tương thích client.
- Xóa fallback cho dữ liệu ngoài vì tin union type được khai báo ở TypeScript.
- Xóa script migration vì “không còn dùng” nhưng đường nâng cấp phiên bản cũ vẫn được hỗ trợ.
- Xóa một import side-effect dùng để đăng ký handler.

Với các trường hợp này, hãy **phân loại lại**: đang xóa dead code, sửa bug, thay đổi API, dừng hỗ trợ tính năng hay thay đổi quy trình vận hành? Mỗi loại cần bằng chứng và tiêu chí nghiệm thu riêng.

Một **refactoring thuần túy** không được âm thầm thay quy tắc nghiệp vụ. Nếu bỏ mã đồng nghĩa xóa một chức năng đang được hỗ trợ, hãy xem đó là **thay đổi sản phẩm** có chủ đích, không phải chỉ xử lý code smell.

## 12. Chọn kỹ thuật xử lý theo độ chắc chắn

| Dấu hiệu đã xác nhận | Cách xử lý có thể phù hợp | Điều kiện trước khi thực hiện |
| --- | --- | --- |
| Câu lệnh sau `return` vô điều kiện | **Delete Dead Code** | Không có đường điều khiển tới và không đổi cú pháp/side effect ở phần còn lại |
| Local thuần túy tính rồi bỏ | **Remove Unused Variable/Calculation** | Giá trị và phép tính không có side effect; không liên quan observability |
| Hàm private không có người dùng | Xóa hàm và test không còn cần thiết | Đã kiểm các lời gọi động, metadata, codegen và các entry point liên quan |
| Code sau một feature flag đã ngừng hỗ trợ | **Remove Flag and Old Branch** | Owner xác nhận hết rollback/cohort, các môi trường thống nhất, test rollout đạt |
| Export hoặc endpoint cũ | **Deprecate/Version/Remove** theo quy trình | Consumer, tương thích và kế hoạch gỡ đã được xác nhận |
| Logic cũ chỉ phục vụ dữ liệu lịch sử | **Giữ policy version hoặc snapshot** nếu còn hợp đồng | Không xóa vì tên `legacy`; kiểm tra dữ liệu và nghĩa vụ đối soát |
| Hai đoạn thực thi cùng kết quả | **Chưa chắc là dead code**; có thể là Duplicate Code | Xác minh cả hai đường có caller và cùng nghĩa trước khi gộp |

Không cố gộp “xóa code dư” với “sửa kiến trúc lớn”. Bước nhỏ có bằng chứng thường dễ kiểm tra và đảo ngược hơn.

## 13. Quy trình an toàn để nhận diện và xử lý

```mermaid
flowchart TD
    A["Phát hiện ứng viên Dead Code"] --> B["Phân loại: unreachable / unused / obsolete / redundant"]
    B --> C["Xác định phạm vi sản phẩm và entry point được hỗ trợ"]
    C --> D["Kiểm tra caller tĩnh, registry động, config, consumer"]
    D --> E{"Có bằng chứng đường sử dụng hợp lệ?"}
    E -- "Có" --> F["Giữ mã hoặc xác định kế hoạch thay thế"]
    E -- "Chưa rõ" --> G["Ghi điều chưa biết; hỏi owner; test/quan sát thêm"]
    G --> D
    E -- "Không, đủ căn cứ" --> H["Bảo vệ hành vi và hợp đồng bằng test phù hợp"]
    H --> I["Xóa phần tối thiểu"]
    I --> J["Readback / diff / test / review tác động"]
    J --> K["Ghi quyết định và giới hạn bằng chứng"]
```

Quy trình triển khai trong một pull request:

1. **Nêu ứng viên và lý do:** “Nhánh thứ hai kiểm tra cùng trạng thái sau return” tốt hơn “code cũ thừa”.
2. **Phân loại bằng chứng:** unreachable cục bộ, unused reference hay tính năng hết vòng đời? Đừng gom các trường hợp.
3. **Khoanh phạm vi hỗ trợ:** môi trường, tenant, version API, build, plugin, job, migration và consumer ngoài repo khi liên quan.
4. **Tìm đường sử dụng:** IDE references, linter, import, route, event, registry, config và quyền truy cập public.
5. **Đối chiếu tài liệu/owner:** mã cũ có còn được hỗ trợ, có dùng để rollback hoặc đối soát không?
6. **Chọn phép kiểm tra:** từ unit test cho local tới contract/integration và quy trình recovery cho mã hệ thống.
7. **Xóa trong phạm vi nhỏ nhất:** tránh trộn xóa với sửa bug, đổi thiết kế dữ liệu hoặc đổi transaction.
8. **Kiểm tra diff và chạy test phù hợp:** xác nhận không đổi kết quả, mã lỗi, side effect, schema và đường runtime được hỗ trợ.
9. **Ghi căn cứ:** tại sao đủ kết luận không dùng, những cấu hình nào đã được kiểm, rủi ro còn lại.
10. **Theo dõi sau triển khai khi có yêu cầu:** với các thay đổi liên quan route/handler, dùng quan sát và kế hoạch rollback theo quy trình vận hành.

### Checklist ngắn trước khi xóa

- [ ] Đã phân biệt **unreachable** với **chưa tìm thấy reference**.
- [ ] Đã rà entry point ngoài lời gọi tĩnh: API, event, job, plugin, CLI, migration.
- [ ] Đã kiểm các biến thể build, environment, tenant và feature flag liên quan.
- [ ] Đã xác nhận không có client hoặc hợp đồng còn được hỗ trợ bị phá.
- [ ] Đã đánh giá side effect, exception, trạng thái và thứ tự thực thi.
- [ ] Có test hoặc bằng chứng phù hợp mức độ rủi ro.
- [ ] Thay đổi được mô tả là xóa mã chết, hay chủ đích dừng hỗ trợ nếu đúng bản chất.

## 14. Đo lường giá trị của việc dọn Dead Code

Số dòng xóa được **không** trực tiếp bằng chất lượng thiết kế. Khi mã không còn sử dụng bị loại an toàn, lợi ích có thể nằm ở:

- Ít nhánh khiến người đọc nhầm **đường chính sách còn hiệu lực**.
- Ít điểm phải tìm và cập nhật khi sửa tính năng.
- Giảm bề mặt kiểm tra bảo mật/bug cho đoạn code không cần hỗ trợ.
- Giảm cấu hình hoặc sự phức tạp của feature flag đã hết vòng đời.
- Giảm nhầm lẫn trong test và tài liệu về những hành vi còn được cam kết.

Có thể quan sát thêm:

| Chỉ số hoặc tín hiệu | Cách dùng | Cần thận trọng |
| --- | --- | --- |
| Số tham chiếu tĩnh | Định vị ứng viên | Không bao trùm sử dụng động và ngoài repo |
| Tần suất thực thi từ trace | Thấy đường dùng thực tế | Không chạy trong thời gian quan sát chưa chứng minh không cần |
| Số build/flag còn chứa mã | Xem phạm vi hỗ trợ | Cấu hình có thể khác nhau theo tenant/version |
| Số policy và đường xử lý cùng tồn tại | Đánh giá rủi ro nhầm quy tắc cũ/mới | Một số policy cũ cần cho dữ liệu lịch sử |
| Thời gian review/tìm hiểu đường xử lý | Đánh giá khả năng bảo trì sau dọn | Bị ảnh hưởng nhiều yếu tố khác, khó quy trực tiếp |
| Lỗi hồi quy quanh vùng code | Xem tính an toàn của thay đổi | Không có lỗi quan sát được chưa chứng minh an toàn tuyệt đối |

**Không nên đặt mục tiêu “giảm 20% dòng code”** nếu điều đó khuyến khích xóa thành phần chưa xác minh. Mục tiêu phải là **giảm trách nhiệm và nhánh gây nhiễu mà không phá cam kết hệ thống**.

## 15. Mối liên hệ với các code smell khác

Dead Code thường xuất hiện cùng các smell khác và đôi khi bị nhầm lẫn:

- **Long Method:** một hàm có nhánh unreachable và giá trị không dùng, khiến người đọc phải theo dõi đường đi giả. Loại bỏ những nhánh đã được chứng minh có thể làm luồng chính rõ hơn; đừng xóa nhánh lỗi hiếm.
- **Large Class:** lớp giữ nhiều method của tính năng đã bỏ, khiến trách nhiệm và API phình to. Kiểm tra caller động và dữ liệu lưu trước khi gỡ cả nhóm.
- **Duplicate Code:** hai implementation có thể đều đang dùng; không thể gọi một bản “dead” chỉ vì có bản mới tương tự. Phải phân biệt bản thay thế thực sự với policy lịch sử.
- **Feature Envy:** method trông như thao tác nhiều dữ liệu của lớp khác; chuyển method trước khi xác nhận nó còn được dùng có thể là refactoring thừa. Nhưng đừng coi một method đáng nghi vô dụng chỉ vì khó hiểu.
- **Shotgun Surgery:** một branch đã bỏ vẫn xuất hiện ở nhiều tầng, làm chính sách mới phải sửa rải rác. Gỡ bỏ có thể giảm vùng ảnh hưởng, nhưng phải xác minh tất cả đường sử dụng.
- **Comments Masking Problems:** comment “legacy – không đụng vào” có thể đã lỗi thời, nhưng cũng có thể bảo vệ một hợp đồng tương thích khó thấy. Hãy kiểm tra căn cứ, không xóa theo nhãn.

Một bài học xuyên suốt: **độ dài, tên “legacy” và việc không thấy caller là các tín hiệu điều tra; bằng chứng về hợp đồng và reachability mới quyết định có thể xóa hay không**.

## 16. Bài tập thực hành

Xét một hệ thống giao dịch khóa học với mã sau:

```ts
type CoursePayment = {
  id: string;
  status: "NEW" | "PAID" | "FAILED";
  amountVnd: number;
};

async function processCoursePayment(payment: CoursePayment) {
  if (payment.status === "PAID") {
    return { accepted: true };
  }

  const amountVnd = payment.amountVnd;
  const oldFee = Math.round(amountVnd * 0.02);

  if (payment.status === "PAID") {
    return { accepted: true };
  }

  await gateway.charge(payment.id, amountVnd);
  await paymentRepo.markPaid(payment.id);
  return { accepted: true };
}
```

Ở một package khác có:

```ts
export async function runOldPaymentReconciliation(
  paymentId: string
): Promise<void> {
  // Có thể được lịch đối soát hoặc công cụ khôi phục gọi động.
  await reconciliationService.reconcile(paymentId);
}
```

Và trong service chính:

```ts
if (featureFlags.useLegacyPaymentHandler) {
  await runLegacyPaymentHandler(command);
} else {
  await runNewPaymentHandler(command);
}
```

Hãy thực hiện:

1. **Phân loại ứng viên:** `oldFee`, lần kiểm tra `status === "PAID"` thứ hai, `runOldPaymentReconciliation` và nhánh legacy flag là loại nào?
2. **Chỉ ra bằng chứng mạnh nhất** cho hai ứng viên cục bộ và giới hạn của bằng chứng ấy.
3. **Nêu ít nhất bốn nơi phải kiểm tra** trước khi kết luận hàm đối soát cũ hoặc nhánh flag không dùng nữa.
4. **Giải thích vì sao** `paymentRepo.markPaid` không phải dead code dù giá trị trả về không được sử dụng.
5. **Đề xuất test** cho đường payment đã `PAID` và payment mới.
6. **Nêu rủi ro** nếu xóa nhánh flag trong khi một tenant còn bật nó.
7. **Viết một câu kết luận có phạm vi** cho `runOldPaymentReconciliation`, thay vì nói chung “không dùng nữa”.

### Gợi ý đối chiếu

- `oldFee` là ứng viên phép tính thuần túy có kết quả không dùng, nếu đúng đoạn minh họa và không có side effect.
- Kiểm tra `status === "PAID"` lần thứ hai là nhánh bất khả đạt đối với **giá trị `payment.status` trong đoạn minh họa**, miễn không có code xen giữa thay đổi giá trị đó. Trong hệ thống thật, nếu state mutable hoặc có getter động, cần kiểm tra thêm trước khi kết luận.
- Hàm `runOldPaymentReconciliation` có `export` và tên nói tới đối soát; 0 caller tĩnh trong package chưa đủ. Cần xem job scheduler, CLI recovery, config/registry, consumer ngoài repo, runbook và hợp đồng hỗ trợ dữ liệu cũ.
- Nhánh feature flag là **mã đang chờ xác minh vòng đời**, không tự động là dead code. Phải kiểm giá trị flag của các môi trường, tenant và kế hoạch rollback.
- `paymentRepo.markPaid` có side effect quan trọng dù lời gọi trả về `void` hoặc kết quả không dùng.
- Test tối thiểu: payment đã `PAID` không bị charge; payment mới đi qua gateway và ghi trạng thái theo hợp đồng đã xác nhận. Nếu cùng payment được xử lý đồng thời hoặc retry sau timeout, cần test ở tầng tích hợp phù hợp.
- Một kết luận tốt có dạng: “Trong các bản phát hành và cấu hình X/Y đã kiểm tra, chưa thấy entry point nào dùng hàm đối soát cũ; còn phải xác nhận runbook và consumer bên ngoài trước khi gỡ.” Đây là **tình trạng kiến thức**, không phải chứng minh tuyệt đối.

## 17. Ghi nhớ

**Nhận diện Dead Code là bài toán chứng minh điều gì không còn cần thực hiện trong phạm vi hệ thống được hỗ trợ.** Những câu lệnh cục bộ bất khả đạt có thể dễ kết luận; các hàm export, route, job, plugin, migration và nhánh feature flag cần bằng chứng rộng hơn.

Trước khi xóa, hãy hỏi ba câu:

1. **Có đường hợp lệ nào còn thực thi hoặc phụ thuộc vào mã này không?**
2. **Những hành vi, side effect hoặc hợp đồng nào có thể đổi nếu xóa?**
3. **Bằng chứng và phép kiểm tra nào đủ để bảo vệ quyết định gỡ trong đúng phạm vi?**

Gỡ bỏ mã thật sự không còn cần thiết giúp giảm nhiễu và chi phí bảo trì. Nhưng **mã hiếm chạy không phải mã chết**, và việc xóa nhầm một đường phục hồi hoặc hợp đồng tương thích có thể nguy hiểm hơn nhiều so với giữ tạm một nhánh đã đánh dấu cần xác minh.
