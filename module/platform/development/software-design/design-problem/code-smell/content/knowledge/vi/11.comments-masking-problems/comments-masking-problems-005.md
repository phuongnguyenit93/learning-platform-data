# Chuyển mô tả quy tắc thành cấu trúc dữ liệu hoặc kiểm thử khi phù hợp

## Mục tiêu bài học

Trong chương **Bình luận che vấn đề**, một dấu hiệu đáng chú ý là comment giải thích rất dài **code đang phải làm gì**, nhưng chính code lại không thể hiện rõ quy tắc, thứ tự ưu tiên hoặc các trường hợp biên. Comment có thể đang giúp người đọc hiểu tạm thời một đoạn mã khó bảo trì; đồng thời, vì không được thực thi, comment có thể dần **lệch khỏi hành vi thật** sau các lần sửa.

Bài học tập trung vào kỹ năng **chuyển mô tả quy tắc thành cấu trúc dữ liệu hoặc kiểm thử khi phù hợp**. Ví dụ, thay một dãy điều kiện khó theo dõi bằng **bảng quyết định** có ý nghĩa, đưa trạng thái hợp lệ vào **kiểu dữ liệu**, và dùng **test** để khóa ranh giới nghiệp vụ. Đó là một hướng chẩn đoán trong việc nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**: cần kiểm tra ngữ cảnh, hành vi, chỉ số và bằng chứng trước khi chọn refactoring, không máy móc xóa comment hay trích xuất tất cả điều kiện.

Sau bài học, bạn có thể:

- Phân biệt comment ghi **lý do, bối cảnh và ràng buộc bên ngoài** với comment đang **kể lại logic có thể diễn đạt bằng code/test**.
- Xác định những quy tắc được giấu trong comment: ngưỡng, thứ tự ưu tiên, trạng thái, ngoại lệ và mốc hiệu lực.
- Chọn hình thức biểu diễn phù hợp: hàm đặt tên rõ, bảng quyết định, enum/union, value object, policy, state machine hoặc test.
- Viết test cho **trường hợp biên, thứ tự ưu tiên, tình huống lỗi và hợp đồng tích hợp** trước khi refactoring.
- Giữ lại các comment thật sự có giá trị, đặc biệt là phần **tại sao** và nguồn quyết định nghiệp vụ.
- Đánh giá lợi ích cùng chi phí của việc biến một mô tả bằng lời thành abstraction, tránh tạo hệ thống cấu hình phức tạp không cần thiết.

## 1. Comment che vấn đề là gì?

Xem đoạn mã:

```ts
// Chỉ thu phí nếu là học viên tự hủy.
// Nếu hủy trước giờ học từ 48 giờ trở lên thì miễn phí.
// Nếu còn 24 đến dưới 48 giờ thì thu 10%.
// Nếu còn dưới 24 giờ thì thu 30%.
// Nếu bên cung cấp hủy khóa học thì không thu phí.
function cancellationFee(
  paidAmountVnd: number,
  hoursBeforeStart: number,
  canceledByProvider: boolean
): number {
  if (canceledByProvider) return 0;
  if (hoursBeforeStart >= 48) return 0;
  if (hoursBeforeStart >= 24) {
    return Math.round(paidAmountVnd * 0.10);
  }
  return Math.round(paidAmountVnd * 0.30);
}
```

Comment trên không vô ích: nó giúp người mới hiểu chính sách. Nhưng gần như **toàn bộ quy tắc nằm trong lời văn**, còn code là một chuỗi hằng số và nhánh điều kiện. Khi mốc 48 giờ đổi thành 72 giờ, lập trình viên có thể sửa code nhưng quên comment, hoặc sửa comment mà không sửa hết các đường thực thi có cùng chính sách.

**Điều đáng điều tra không phải sự tồn tại của comment, mà là độ rõ ràng và khả năng kiểm chứng của quy tắc trong chương trình.**

Một comment có thể che khuất vấn đề khi:

- Nó phải **diễn giải lại** một đoạn code dài hoặc khó đặt tên.
- Nó liệt kê những trường hợp nghiệp vụ nhưng **không có test tương ứng**.
- Nó mô tả “được phép/không được phép” trong khi code dùng cờ boolean và magic numbers khó kiểm tra.
- Nó ghi một thứ tự ưu tiên hoặc ngoại lệ **không hiện rõ trong cấu trúc điều kiện**.
- Nó khẳng định hành vi “luôn đúng” mà không có cơ chế bảo vệ bất biến.
- Nó đã **không còn khớp** với triển khai sau các lần sửa.

Ngược lại, một comment nói rằng “chính sách này theo hợp đồng phiên bản 2026-11, do nhóm nghiệp vụ duyệt” có thể rất cần thiết, bởi code và test **không tự giải thích được tại sao tổ chức chọn ngưỡng ấy**.

## 2. Phân loại comment trước khi quyết định xử lý

Không nên áp dụng khẩu hiệu “code tốt không cần comment” như một quy tắc tuyệt đối. Comment có các vai trò khác nhau.

| Loại comment | Ví dụ | Hướng xử lý phù hợp |
| --- | --- | --- |
| **Kể lại cú pháp** | “Tăng `count` lên 1” trước `count++` | Thường có thể bỏ nếu không bổ sung ý nghĩa |
| **Mô tả quy tắc** | “GOLD được miễn phí nếu đơn từ 100.000 VND” | Kiểm tra có nên thể hiện bằng tên, policy, bảng quyết định và test |
| **Giải thích lý do** | “Giữ định dạng cũ do đối tác vẫn đọc schema V1” | Thường cần giữ, bổ sung nguồn/phiên bản nếu có |
| **Ràng buộc ngoài code** | “Số tiền đã xuất hóa đơn không được tự tính lại” | Giữ bối cảnh, đồng thời bảo vệ bằng test/hợp đồng |
| **Cảnh báo kỹ thuật** | “Không đổi thứ tự vì gateway có retry bất đồng bộ” | Không xóa vội; xác minh và đưa bất biến vào thiết kế/test khi có thể |
| **TODO giả định** | “TODO: có lẽ cần xử lý đơn hủy đồng thời” | Chuyển thành câu hỏi và việc kiểm chứng có chủ sở hữu, không coi là kiến thức chắc chắn |
| **Tài liệu API** | Ý nghĩa đầu vào, lỗi, đơn vị tiền, khả năng tương thích | Nên giữ ở nơi client cần biết, đối chiếu với test và kiểu dữ liệu |

Một comment tốt thường giải thích **điều không thể suy ra chỉ bằng cách đọc code**, chẳng hạn lý do lịch sử, ưu tiên chính sách, giới hạn từ hệ thống ngoài hoặc quyết định thiết kế có đánh đổi.

Một comment đáng xem lại thường chỉ cố nói thay cho **tên biến mơ hồ**, **magic number** hoặc **điều kiện khó hiểu**.

## 3. Chọn cách biểu diễn theo bản chất quy tắc

Không phải mọi câu chữ trong comment đều nên biến thành bảng hay class. Hãy hỏi: **quy tắc được mô tả thuộc loại nào?**

| Quy tắc trong comment | Cách biểu diễn có thể thích hợp | Điều cần xác minh |
| --- | --- | --- |
| Một điều kiện đơn giản | Hàm predicate có tên, ví dụ `isEligibleForFreeShipping` | Ngữ nghĩa, nguồn dữ liệu, side effect |
| Nhiều khoảng ngưỡng | Bảng quyết định hoặc dữ liệu policy | Biên bao gồm/loại trừ, thứ tự ưu tiên |
| Nhiều trạng thái và chuyển tiếp | Enum/union hoặc state machine | Chuyển tiếp hợp lệ, trạng thái đồng thời |
| Một bộ giá trị phải hợp lệ cùng nhau | Value object hoặc type có bất biến | Validation, thời điểm tạo, lỗi |
| Nhiều biến thể theo phân khúc/version | Policy object hoặc strategy | Biến thể nào thật sự thay đổi độc lập |
| Hành vi bắt buộc giữ qua refactoring | Characterization/contract test | Hợp đồng hiện tại có đúng nghiệp vụ không |
| Tại sao một quy tắc tồn tại | Comment ngắn kèm nguồn, ADR hoặc tài liệu nghiệp vụ | Nguồn còn hiệu lực, người có thẩm quyền |
| Tương tác với DB, event, gateway | Integration test và hợp đồng I/O | Retry, transaction, đồng thời, lỗi một phần |

**Test mô tả kết quả có thể quan sát**; **cấu trúc dữ liệu mô tả các lựa chọn và ràng buộc**; **comment giải thích bối cảnh/ý định khó mã hóa**. Ba hình thức thường **bổ sung** cho nhau, không loại trừ nhau.

## 4. Đọc lại ví dụ: biến comment thành câu hỏi kiểm chứng

Trước khi sửa hàm tính phí hủy, hãy ghi lại hợp đồng dự kiến và điều chưa biết. Với ví dụ này, ta giả định:

- Phí tính theo **số tiền đã thanh toán, tính bằng VND nguyên**.
- Hủy do **bên cung cấp khóa học**: phí bằng 0, bất kể thời điểm.
- Hủy do **học viên**: trước giờ học từ 48 giờ trở lên → 0%; từ 24 đến dưới 48 giờ → 10%; từ 0 đến dưới 24 giờ → 30%.
- `hoursBeforeStart` không âm và hữu hạn. **Hủy sau giờ bắt đầu không thuộc phạm vi hàm này**.
- `paidAmountVnd` là số nguyên an toàn, không âm; miền minh họa giới hạn tối đa 1 tỷ VND.
- Tỷ lệ áp dụng theo cách làm tròn `Math.round` đã được nghiệp vụ xác nhận.

Các giả định trên cần được điều chỉnh theo hệ thống thật; bản thân comment chưa đủ để chứng minh chúng đúng.

### Các câu hỏi chưa được trả lời trong code ban đầu

1. Hủy **đúng mốc 24 giờ** thuộc mức 10% hay 30%? Code dùng `>= 24`, nên hiện tại thuộc mức 10%.
2. Hủy **đúng mốc 48 giờ** có miễn phí không? Code dùng `>= 48`, nên hiện tại có.
3. `hoursBeforeStart < 0` có nghĩa hủy sau khi buổi học bắt đầu, hay dữ liệu sai? Code hiện tại sẽ thu 30% nhưng chưa có xác nhận nghiệp vụ.
4. “Đã thanh toán” là tổng tiền đã thu, giá khóa học trước ưu đãi hay phần tiền còn được hoàn? Cần hợp đồng xác định.
5. Có nhiều nơi tính cùng chính sách: API, job, nhân viên hỗ trợ, xử lý hoàn tiền hay không?
6. Chính sách có thay đổi theo **ngày đăng ký** hoặc **ngày hủy** không? Có phải bảo toàn hóa đơn lịch sử?
7. Nếu hai yêu cầu hủy đến đồng thời, bộ tính phí có liên quan một bất biến chống xử lý trùng hay không?

Những câu hỏi về **trạng thái, version, đồng thời và thanh toán** không được giải quyết bằng việc thay `if` thành array. Hãy giới hạn refactoring vào những phần có đủ bằng chứng và nêu rõ các điểm chặn thay đổi nghiệp vụ.

## 5. Bước 1: tách quyết định thuần túy và mô tả đầu vào rõ nghĩa

Nếu yêu cầu nghiệp vụ thực sự giống phần mô tả trên, ta có thể đặt tên cho đầu vào và loại nguyên nhân hủy.

```ts
type CancellationCause = "STUDENT" | "PROVIDER";

type CancellationFeeInput = Readonly<{
  paidAmountVnd: number;
  hoursBeforeStart: number;
  cause: CancellationCause;
}>;

type CancellationTier = Readonly<{
  minHoursBeforeStart: number;
  rateBasisPoints: number;
}>;
```

Lợi ích ban đầu:

- `CancellationCause` diễn đạt trực tiếp hai loại nguyên nhân; call site không phải nhớ ý nghĩa của `true` hay `false`.
- `paidAmountVnd` mang đơn vị tiền trong tên.
- `minHoursBeforeStart` thể hiện ngưỡng **bao gồm** trong khoảng (giá trị `>=`).
- `rateBasisPoints` thể hiện tỷ lệ bằng **basis point**, ví dụ 1.000 basis points = 10%; giảm nhầm lẫn giữa 0,10 và 10.
- `CancellationTier` cho thấy một cặp **ngưỡng + tỷ lệ** là một đơn vị quyết định.

Đổi từ boolean sang union và object có thể ảnh hưởng caller. Trong một refactoring thuần túy, hãy xác nhận tất cả call site và giữ cách ánh xạ từ hợp đồng cũ. Nếu dữ liệu bên ngoài có thể gửi giá trị không hợp lệ, TypeScript **không thay thế validation runtime**.

## 6. Bước 2: biểu diễn bảng quyết định thành dữ liệu

Khi có nhiều ngưỡng rõ ràng và cùng một cách tính, **bảng quyết định** có thể giúp tách *dữ liệu của chính sách* khỏi *cơ chế lựa chọn*.

### 6.1. Bảng nghiệp vụ

| Nguyên nhân hủy | Số giờ trước khi bắt đầu | Phí |
| --- | --- | --- |
| Bên cung cấp | Bất kỳ giá trị hợp lệ nào | 0% |
| Học viên | `hoursBeforeStart >= 48` | 0% |
| Học viên | `24 <= hoursBeforeStart < 48` | 10% |
| Học viên | `0 <= hoursBeforeStart < 24` | 30% |

**Thứ tự ưu tiên quan trọng:** nhánh “bên cung cấp” ghi đè mức phí theo thời gian. Bảng phải nói rõ điều đó để người đọc không suy diễn một chính sách tổng quát cho mọi nguyên nhân.

### 6.2. Cấu trúc policy

```ts
type CancellationCause = "STUDENT" | "PROVIDER";

type CancellationFeeInput = Readonly<{
  paidAmountVnd: number;
  hoursBeforeStart: number;
  cause: CancellationCause;
}>;

type CancellationTier = Readonly<{
  minHoursBeforeStart: number;
  rateBasisPoints: number;
}>;

// Danh sách xếp theo ngưỡng giảm dần.
// Quy tắc hủy của bên cung cấp được xử lý riêng.
const STUDENT_CANCELLATION_TIERS: readonly CancellationTier[] = [
  { minHoursBeforeStart: 48, rateBasisPoints: 0 },
  { minHoursBeforeStart: 24, rateBasisPoints: 1_000 },
  { minHoursBeforeStart: 0, rateBasisPoints: 3_000 }
];

function calculateCancellationFeeVnd(
  input: CancellationFeeInput
): number {
  if (
    !Number.isSafeInteger(input.paidAmountVnd)
    || input.paidAmountVnd < 0
    || input.paidAmountVnd > 1_000_000_000
  ) {
    throw new Error("INVALID_PAID_AMOUNT");
  }

  if (
    !Number.isFinite(input.hoursBeforeStart)
    || input.hoursBeforeStart < 0
  ) {
    throw new Error("INVALID_CANCELLATION_TIME");
  }

  if (input.cause !== "STUDENT" && input.cause !== "PROVIDER") {
    throw new Error("INVALID_CANCELLATION_CAUSE");
  }

  if (input.cause === "PROVIDER") {
    return 0;
  }

  const tier = STUDENT_CANCELLATION_TIERS.find(
    item => input.hoursBeforeStart >= item.minHoursBeforeStart
  );
  if (!tier) {
    throw new Error("INVALID_CANCELLATION_POLICY");
  }

  return Math.round(
    input.paidAmountVnd * tier.rateBasisPoints / 10_000
  );
}
```

Đây là **minh họa cách tách dữ liệu của quy tắc**, không phải cấu hình sản phẩm đã kiểm định. Giới hạn số tiền và validation có thể **khác hành vi cũ** nếu hệ thống trước đây chấp nhận đầu vào không hợp lệ. Khi refactoring chỉ nhằm làm code rõ hơn, cần **tách việc bổ sung validation thành thay đổi có chủ đích** với hợp đồng và test riêng; không âm thầm đưa vào cùng commit chỉ vì “trông đúng hơn”.

### 6.3. Điều làm bảng dữ liệu trở nên hữu ích

- Các ngưỡng và tỷ lệ có thể đọc như **chính sách**, thay vì phải suy ra từ chuỗi `if`.
- Một trường mới có thể được thêm bằng một **hàng** nếu nó theo cùng cơ chế lựa chọn.
- Có thể kiểm tra **tính đầy đủ**, **không chồng lấn sai** và **thứ tự ngưỡng**.
- Các test có thể xuất phát trực tiếp từ các hàng của bảng.

Tuy nhiên, bảng không tự bảo vệ hợp đồng. Nếu đổi thứ tự thành `24 → 48 → 0` rồi chọn phần tử đầu tiên, mức 48 giờ sẽ bị bắt tại ngưỡng 24 và tính sai 10%. **Cần kiểm thử hoặc validation cho chính bảng quyết định.**

### 6.4. Khi không nên thay mọi điều kiện bằng dữ liệu

Nếu mỗi nhánh có **side effect khác nhau**, cần giao dịch riêng hoặc điều kiện phức tạp không thể diễn đạt rõ bằng một cấu trúc thống nhất, việc đưa toàn bộ sang một bảng generic có thể làm code khó hiểu hơn.

Ví dụ, “nếu charge bị timeout thì đối soát qua gateway, nếu DB lỗi thì retry hoặc bù trừ” không phải một danh sách mức phí đơn giản. Ở đó, ta có thể cần workflow rõ ràng và integration test thay vì bảng tùy biến với callback ẩn.

## 7. Bước 3: chuyển các lời hứa trong comment thành test

Comment “đúng 48 giờ miễn phí” là một **mô tả ý định**. Test có thể kiểm chứng rằng code đang thực hiện điều ấy.

### 7.1. Bộ ca biên

Với `paidAmountVnd = 100_000`, các kết quả ví dụ:

| Nguyên nhân | `hoursBeforeStart` | Kết quả dự kiến |
| --- | ---: | ---: |
| STUDENT | 49 | 0 VND |
| STUDENT | **48** | 0 VND |
| STUDENT | 47,99 | 10.000 VND |
| STUDENT | **24** | 10.000 VND |
| STUDENT | 23,99 | 30.000 VND |
| STUDENT | 0 | 30.000 VND |
| PROVIDER | 0 | 0 VND |
| PROVIDER | 24 | 0 VND |
| PROVIDER | 48 | 0 VND |

Chọn **đúng ngưỡng**, **ngay dưới ngưỡng** và **ngay trên ngưỡng** giúp phát hiện lỗi `>`/`>=` hoặc thứ tự ưu tiên. Việc dùng 47,99 giờ trong bảng là số giờ thập phân minh họa, không hàm ý hệ thống thật đo thời gian bằng số thực thay vì timestamp.

### 7.2. Test ví dụ theo phong cách Jest/Vitest

```ts
// Mã minh họa; thêm import/test runner theo dự án.
const caseTable = [
  { hours: 49, cause: "STUDENT", expected: 0 },
  { hours: 48, cause: "STUDENT", expected: 0 },
  { hours: 47.99, cause: "STUDENT", expected: 10_000 },
  { hours: 24, cause: "STUDENT", expected: 10_000 },
  { hours: 23.99, cause: "STUDENT", expected: 30_000 },
  { hours: 0, cause: "STUDENT", expected: 30_000 },
  { hours: 0, cause: "PROVIDER", expected: 0 },
  { hours: 24, cause: "PROVIDER", expected: 0 }
] as const;

for (const entry of caseTable) {
  const actual = calculateCancellationFeeVnd({
    paidAmountVnd: 100_000,
    hoursBeforeStart: entry.hours,
    cause: entry.cause
  });
  expect(actual).toBe(entry.expected);
}
```

Test này diễn đạt **kỳ vọng nghiệp vụ có thể review**. Nó không nhất thiết thay thế bảng chính sách trong tài liệu: một bảng dùng để cấu hình/kiểm tra quy tắc; bảng ca test dùng để phát hiện code thực thi sai.

### 7.3. Test đầu vào không hợp lệ

```ts
expect(() => calculateCancellationFeeVnd({
  paidAmountVnd: -1,
  hoursBeforeStart: 30,
  cause: "STUDENT"
})).toThrow("INVALID_PAID_AMOUNT");

expect(() => calculateCancellationFeeVnd({
  paidAmountVnd: 100_000,
  hoursBeforeStart: -0.1,
  cause: "STUDENT"
})).toThrow("INVALID_CANCELLATION_TIME");
```

Đừng coi các lỗi này là yêu cầu chuẩn nếu chưa chốt hợp đồng. Các test về validation chỉ hợp lệ khi **việc từ chối đầu vào đó là hành vi mong muốn**, không phải tự suy từ ví dụ.

### 7.4. Test tính chất và test tính đầy đủ của bảng

Ngoài vài ví dụ cụ thể, có thể kiểm tra tính chất:

- Với cùng khoản đã thanh toán và nguyên nhân STUDENT, khi thời gian trước buổi học **tăng** qua các mức, phí **không tăng** theo bảng ví dụ.
- Phí luôn từ **0 đến số tiền đã thanh toán** với đầu vào hợp lệ.
- Mọi giá trị `hoursBeforeStart >= 0` đều khớp ít nhất một tier.
- Các ngưỡng trong bảng được sắp **giảm dần**, không trùng; tier cuối bắt đầu từ 0.
- Các tỷ lệ tính theo basis point là số nguyên từ 0 đến 10.000.

Ví dụ kiểm tra cấu trúc policy:

```ts
function validateStudentTiers(
  tiers: readonly CancellationTier[]
): void {
  if (tiers.length === 0) {
    throw new Error("EMPTY_POLICY");
  }

  for (let i = 0; i < tiers.length; i++) {
    const tier = tiers[i];
    if (
      !Number.isFinite(tier.minHoursBeforeStart)
      || tier.minHoursBeforeStart < 0
      || !Number.isInteger(tier.rateBasisPoints)
      || tier.rateBasisPoints < 0
      || tier.rateBasisPoints > 10_000
    ) {
      throw new Error("INVALID_POLICY_TIER");
    }
    if (
      i > 0
      && tiers[i - 1].minHoursBeforeStart
         <= tier.minHoursBeforeStart
    ) {
      throw new Error("INVALID_POLICY_ORDER");
    }
  }

  if (tiers[tiers.length - 1].minHoursBeforeStart !== 0) {
    throw new Error("INCOMPLETE_POLICY");
  }
}
```

Cơ chế này có thể chạy khi khởi tạo policy hoặc trong bộ test tùy cách hệ thống quản lý cấu hình. Nó không thể tự biết tỷ lệ 10% hay 30% là **đúng yêu cầu**; chỉ biết dữ liệu có cấu trúc hợp lệ theo những bất biến đã lập trình.

## 8. Bình luận nào vẫn nên giữ sau khi đã có bảng và test?

Sau khi biểu diễn quy tắc bằng code/test, không nhất thiết xóa mọi comment.

Một comment có giá trị có thể viết:

```ts
// Chính sách học viên hủy khóa học: phiên bản V1.
// Nguồn: tài liệu nghiệp vụ đã được duyệt (ghi mã/tài liệu thật ở dự án).
// Không dùng chính sách hiện tại để tự tính lại khoản phí đã chốt trước đây.
const STUDENT_CANCELLATION_TIERS: readonly CancellationTier[] = [
  { minHoursBeforeStart: 48, rateBasisPoints: 0 },
  { minHoursBeforeStart: 24, rateBasisPoints: 1_000 },
  { minHoursBeforeStart: 0, rateBasisPoints: 3_000 }
];
```

Vì đây là ví dụ hư cấu, dòng “nguồn” chỉ hướng dẫn **nơi đặt đường dẫn thực tế**, không giả vờ có một tài liệu đã được kiểm chứng.

Comment này bổ sung điều **không tự suy ra từ ba hàng dữ liệu**: vì sao dùng chính sách, ai phê duyệt, và giới hạn áp dụng cho dữ liệu lịch sử. Nếu dự án có ADR, issue hoặc tài liệu hợp đồng, hãy dùng liên kết hoặc mã phiên bản có thể kiểm tra được.

### Khi comment là lựa chọn tốt hơn một abstraction

- Quy tắc chỉ có một ngoại lệ nhỏ, khó diễn đạt bằng cấu trúc mới nhưng dễ giải thích bằng một câu.
- Lý do tồn tại của đoạn code đến từ **bug lịch sử, ràng buộc tương thích hoặc giới hạn API bên ngoài**.
- Tạo framework dữ liệu hóa sẽ làm tăng **số lớp, cấu hình và nhánh động** mà không giảm khó khăn thực tế.
- Một điều chưa biết quan trọng đang chờ xác nhận: cần ghi **giả thuyết và điều kiện kiểm chứng**, không cố “cài đặt” suy đoán ấy thành policy.

**Comment “tại sao” không thể được thay thế hoàn toàn bằng test “chạy ra cái gì”.** Nên ưu tiên cả hai khi hợp đồng nghiệp vụ có tác động đáng kể.

## 9. Chọn nơi đặt quy tắc: trong hàm, value object hay policy?

Một quy tắc rõ ràng chưa chắc cần class. Có thể chọn các cấp độ biểu diễn:

| Mức | Giải pháp | Khi nào có ích | Rủi ro |
| --- | --- | --- | --- |
| **Tên rõ cho điều kiện** | `isProviderCancellation(cause)` | Quy tắc rất nhỏ, cố định | Đặt quá nhiều hàm một dòng gây khó lần dấu |
| **Hàm thuần túy** | `calculateCancellationFeeVnd(input)` | Tính toán với hợp đồng đơn giản | Khó quản lý nhiều phiên bản nếu mở rộng |
| **Bảng quyết định** | Mảng tier và hàm chọn tier | Nhiều ngưỡng theo cùng công thức | Sai thứ tự hoặc cấu hình có thể gây lỗi |
| **Value object** | `CancellationWindow`, `Money` | Có bất biến cần dùng nhất quán ở nhiều nơi | Tăng mô hình không cần thiết nếu dữ liệu đơn giản |
| **Policy object/strategy** | `CancellationFeePolicy` theo version | Có biến thể chính sách rõ ràng và cần thay thế an toàn | Dễ overengineering nếu chỉ một chính sách ổn định |
| **State machine/workflow** | Trạng thái hủy, hoàn tiền, thông báo | Nhiều bước và chuyển trạng thái/side effect | Không phù hợp chỉ để tính vài tỷ lệ |

Đừng nhầm **bảng tính phí thuần túy** với **quy trình hủy và hoàn tiền**. Một hàm được đặt tên đẹp vẫn có thể bị gọi hai lần khi retry, ghi sai trạng thái hoặc gửi message trùng nếu hệ thống thiếu idempotency. Các vấn đề này cần phân tích workflow và test tích hợp tương ứng.

## 10. Không để cấu trúc dữ liệu tạo ra một “ngôn ngữ cấu hình” quá lớn

Một phản ứng thái quá là chuyển mọi `if` thành cấu hình tổng quát:

```ts
const rules = [
  {
    predicate: "cause == STUDENT && hours < 24",
    expression: "paidAmount * 0.30",
    priority: 90
  }
];
```

Ví dụ này chỉ minh họa **mô hình cấu hình nguy cơ cao**, không phải cú pháp được khuyến khích thực thi. Nếu phải viết bộ phân tích biểu thức, xử lý lỗi cú pháp, kiểu dữ liệu, precedence, sandbox và chính sách truy cập, chi phí bảo trì có thể **lớn hơn chuỗi điều kiện ban đầu**.

Ưu tiên biểu diễn **đúng loại biến thể đang cần**: với các ngưỡng phí, một bảng `minHoursBeforeStart` – `rateBasisPoints` đã đủ; với các quy tắc rất khác nhau, có thể giữ các hàm chuyên biệt có test.

Một thiết kế tốt cho một dự án có nhiều chiến dịch thay đổi thường xuyên không nhất thiết phù hợp với một module chỉ có ba ngưỡng cố định.

## 11. Hợp đồng lịch sử và phiên bản chính sách: phần comment không được che lấp

Nếu mức phí hủy thay đổi theo thời gian, không nên âm thầm thay mảng V1 bằng giá trị mới rồi tính lại mọi giao dịch cũ. Cần xác định **thời điểm quyết định chính sách**:

- Là thời điểm đặt khóa học?
- Thời điểm học viên gửi yêu cầu hủy?
- Ngày bắt đầu lớp?
- Thời điểm đơn được thanh toán hay khi bên cung cấp xác nhận?

Những câu hỏi này phải có câu trả lời từ nghiệp vụ. Sau đó có thể dùng một trong các cách sau, tùy thiết kế hệ thống:

1. Lưu **policy version** đã áp dụng cùng giao dịch.
2. Lưu **số phí đã chốt** để đối soát, không tự tính lại bằng phiên bản hiện tại.
3. Tách `CancellationPolicyV1` và `CancellationPolicyV2` nếu thuật toán thay đổi thực chất.
4. Dùng bảng với **ngày hiệu lực** nếu quy tắc lựa chọn version rõ và ổn định.

Ví dụ phát biểu hợp đồng:

```text
Mỗi khoản phí hủy phải ghi nhận:
- định danh yêu cầu hủy,
- số tiền làm cơ sở,
- version chính sách đã áp dụng,
- phí cuối cùng được chốt,
- thời điểm quyết định chính sách (theo hợp đồng nghiệp vụ).
```

Đây là **gợi ý về dữ liệu cần đánh giá**, không phải schema bắt buộc. Nếu schema đã có, không nên thêm field hoặc đổi payload trong một refactoring nhằm cải thiện comment mà chưa có kế hoạch tương thích.

## 12. Liên hệ với các code smell khác

**Comments Masking Problems** thường giao nhau với nhiều dấu hiệu:

| Smell liên quan | Comment có thể đang che gì? | Cách kiểm chứng |
| --- | --- | --- |
| **Long Method** | Những đoạn “bước 1”, “bước 2”, “xử lý ngoại lệ” trong một hàm dài | Tách quy trình và thuật toán; bảo vệ thứ tự hiệu ứng phụ |
| **Large Class** | Comment phân chia các vùng “pricing”, “notification”, “persistence” trong một lớp | Xác minh trách nhiệm, nhóm field-method và lý do thay đổi |
| **Duplicate Code** | Cùng mô tả một quy tắc ở hai nơi, nhưng code đã lệch | So hợp đồng và test liên đường, tránh gom chính sách khác nghĩa |
| **Feature Envy** | Comment giải thích nhiều trường của đối tượng khác để quyết định | Xem quyền sở hữu dữ liệu và bất biến trước khi Move Method |
| **Shotgun Surgery** | Comment nhắc “khi đổi ngưỡng, nhớ sửa 4 nơi khác” | Lập bản đồ nơi áp dụng; cân nhắc một policy chung hoặc contract test |
| **Long Parameter List/Data Clumps** | Comment diễn giải từng cặp giá trị đi cùng nhau | Tạo parameter object/value object có tên khi có cùng ý nghĩa |

Ví dụ một comment ghi “đừng quên cập nhật cả job A và API B” là **bằng chứng về rủi ro thay đổi rải rác**, không phải giải pháp lâu dài. Nhưng nếu hai nơi khác nhau vì contract version, ta không được ép gộp chỉ để xóa lời cảnh báo; cần ghi rõ phần nào cùng đổi, phần nào độc lập.

## 13. Chọn phép kiểm chứng đúng mức: không chỉ unit test

| Mục tiêu | Loại bằng chứng/test |
| --- | --- |
| Biểu thức phí theo từng tier | **Unit test** theo bảng ca biên |
| Chính sách có thứ tự và mức hợp lệ | **Policy validation test** |
| Không thay hành vi khi trích xuất | **Characterization test** trước/sau, đối chiếu yêu cầu đúng |
| API hủy trả lỗi và số phí như hợp đồng | **Contract/API test** |
| Nơi khác cùng dùng quy tắc | **Differential test** khi cùng chính sách; test khác biệt có chủ đích nếu không cùng |
| Hủy lặp/retry/đồng thời không thu hoặc hoàn sai | **Integration/concurrency test** ở tầng xử lý side effect |
| Chính sách V1 không bị tính lại thành V2 | **Regression test dữ liệu lịch sử/phiên bản** |
| Comment trỏ đúng căn cứ nghiệp vụ | **Code review và xác minh tài liệu**, không phải chỉ test tự động |

**Test coverage chỉ là một chỉ số hỗ trợ**. Một hàm 100% line coverage vẫn có thể thiếu test đúng 24 và 48 giờ, hoặc test số phí nhưng không test tiền thực sự ghi nhận ở cổng thanh toán.

### Dấu hiệu cải thiện thực tế

- Reviewer có thể nhìn thấy **quy tắc và thứ tự ưu tiên** mà không phải giải mã một chuỗi điều kiện dài.
- Một thay đổi mốc/ngưỡng khiến **test đúng điểm biên** bị ảnh hưởng, thay vì tạo sai khác âm thầm.
- Comment còn lại tập trung vào **nguồn, lý do, giới hạn và đánh đổi**, không lặp lại từng lệnh.
- Khi thêm một tier hợp lệ, vị trí sửa và nơi cập nhật test được **xác định rõ ràng**.
- Các caller hoặc consumer không đổi lỗi, tiền, trạng thái hay payload ngoài ý định.
- Số thành phần trừu tượng mới **tương xứng với độ phức tạp nghiệp vụ thật**.

Không kết luận refactoring thành công chỉ bằng **giảm số dòng comment** hoặc thêm một class `RuleEngine`.

## 14. Quy trình xử lý một comment dài trong code review

```mermaid
flowchart TD
    A["Thấy comment mô tả quy tắc"] --> B["Xác định đây là 'tại sao' hay 'code làm gì'"]
    B --> C["Viết rõ quy tắc, thứ tự ưu tiên, ngoại lệ"]
    C --> D["Xác minh với hợp đồng nghiệp vụ và hành vi hiện tại"]
    D --> E{"Quy tắc đã rõ và có thể kiểm chứng?"}
    E -- "Chưa" --> F["Ghi giả thuyết, nguồn cần hỏi, giới hạn phạm vi"]
    F --> D
    E -- "Rồi" --> G["Chọn tên hàm, bảng dữ liệu, kiểu hoặc giữ comment"]
    G --> H["Bổ sung test biên và test hợp đồng"]
    H --> I["Refactor từng bước, giữ hành vi phù hợp"]
    I --> J["Giữ comment giải thích lý do và đối chiếu kết quả"]
```

Có thể làm theo trình tự thực tế:

1. **Đọc comment và code cạnh nhau.** Chỉ rõ câu nào trong comment được thực thi ở dòng nào; tìm câu không có bằng chứng.
2. **Phân loại câu chữ.** Cái gì là điều kiện, ngưỡng, state, ngoại lệ; cái gì là lý do hoặc hạn chế bên ngoài?
3. **Xác định hợp đồng.** Comment, code và tài liệu nghiệp vụ có thể mâu thuẫn. Không tự chọn một nguồn là đúng khi chưa xác minh.
4. **Ghi bảng trường hợp.** Nêu các tổ hợp đầu vào, thứ tự ưu tiên và các điểm biên.
5. **Khóa hành vi cần giữ.** Tạo characterization/contract test, phân biệt hành vi cũ với hành vi nghiệp vụ mong muốn.
6. **Chọn abstraction nhỏ nhất.** Một predicate có tên, bảng tier, type union hoặc một policy; không tạo framework nếu không có nhu cầu.
7. **Thay đổi phần thuần túy trước.** Tách tính toán khỏi side effect để test dễ; không tự đổi transaction, retry hoặc thông báo.
8. **Chạy test và so khác biệt.** Lỗi, tiền, time boundary và các bên gọi phải phù hợp mục tiêu thay đổi.
9. **Biên tập comment.** Xóa lời kể lại cú pháp thừa; giữ nguồn và lý do thiết kế quan trọng, cập nhật mã phiên bản.
10. **Ghi rủi ro còn mở.** Nếu chưa rõ chính sách lịch sử hay consumer ngoài module, không đánh dấu đã xác minh.

### Mẫu ghi chú cho pull request

```text
Vấn đề quan sát:
  Comment mô tả nhiều ngưỡng, code dùng magic numbers và nhánh khó đọc.

Quy tắc được xác nhận:
  [Nguồn, phiên bản, mốc hiệu lực, người chịu trách nhiệm]

Biểu diễn chọn:
  [Predicate / bảng quyết định / state machine / type / giữ comment]

Thay đổi hành vi có chủ đích:
  [Không có, nếu chỉ refactor; hoặc mô tả rõ nếu có]

Test bảo vệ:
  [Các điểm biên, thứ tự ưu tiên, lỗi, caller/consumer]

Comment vẫn giữ:
  [Lý do, tài liệu nguồn, hạn chế tích hợp]

Điều chưa biết:
  [Phạm vi, bằng chứng cần thu, người theo dõi]
```

## 15. Bài tập thực hành

Một hệ thống bán khóa học có đoạn mã sau:

```ts
// Quy tắc voucher:
// - Nếu là mã WELCOME và khách mua lần đầu, giảm 20%.
// - Nếu là mã STUDENT, giảm 10%.
// - Nếu đơn dưới 100.000 thì không có ưu đãi.
// - Tổng tiền sau giảm không được âm.
// - Không cộng dồn voucher.
function discount(
  subtotalVnd: number,
  voucher: string,
  isFirstPurchase: boolean
): number {
  if (subtotalVnd < 100_000) return 0;
  if (voucher === "WELCOME" && isFirstPurchase) {
    return Math.round(subtotalVnd * 0.2);
  }
  if (voucher === "STUDENT") {
    return Math.round(subtotalVnd * 0.1);
  }
  return 0;
}
```

Hãy thực hiện:

1. **Phân loại comment:** câu nào là quy tắc có thể thể hiện bằng code/test; câu nào cần làm rõ nghĩa?
2. **Tìm chỗ comment chưa được bảo vệ:** “tổng tiền sau giảm không âm” có được kiểm tra đối với đầu vào âm, NaN hoặc số vượt miền hợp lệ không?
3. **Lập bảng quyết định:** theo `subtotalVnd`, loại voucher và `isFirstPurchase`. Chỉ rõ **ngưỡng đúng 100.000 VND**.
4. **Đề xuất tên hàm, kiểu dữ liệu và bảng chính sách** nếu số voucher có thể tăng. Nếu sản phẩm chỉ có hai voucher cố định, vì sao một hàm thuần túy với tên rõ có thể đủ?
5. **Viết ít nhất năm ca test:** dưới ngưỡng, đúng ngưỡng, WELCOME lần đầu, WELCOME không phải lần đầu, STUDENT và input không hợp lệ (nếu hợp đồng xác nhận phải từ chối).
6. **Chỉ ra comment nên giữ:** ví dụ lý do không cộng dồn, mốc hiệu lực và nguồn chính sách, nếu được nghiệp vụ xác nhận.
7. **Nêu một trường hợp không nên sửa trong cùng refactoring:** nếu yêu cầu bổ sung coupon chồng nhiều tầng là nghiệp vụ mới, cần phân biệt với thay đổi cấu trúc.

### Gợi ý đối chiếu

- Với subtotal **99.999 VND**, voucher nào cũng giảm **0** theo code hiện tại.
- Với subtotal **100.000 VND**, WELCOME + mua lần đầu giảm **20.000 VND**; STUDENT giảm **10.000 VND**.
- WELCOME nhưng **không** mua lần đầu trả **0** theo code hiện tại; không được tự diễn giải thành mức STUDENT.
- Không cộng dồn được thể hiện một phần bằng việc chọn **một nhánh**; nhưng code chưa nhận nhiều voucher nên câu mô tả có thể rộng hơn hành vi thực tế. Cần xác nhận hợp đồng đầu vào.
- Câu “tổng tiền sau giảm không được âm” có thể cần một test/bất biến rõ ràng. Thay đổi cách xử lý input sai hoặc clamp discount là **thay đổi hành vi**, không tự đưa vào khi đang refactor.
- Nếu voucher sẽ mở rộng, một policy theo loại voucher có thể giúp quản lý mức giảm và điều kiện; nhưng phải giữ rõ **thứ tự ưu tiên, mức tối thiểu và cách làm tròn**.
- Một comment nêu nguồn/ý định “chính sách chỉ áp dụng cho đơn mới kể từ ngày X” vẫn có ích; cần test version hoặc thời điểm áp dụng ở đúng tầng.

## 16. Ghi nhớ

**Comment không phải kẻ thù của code sạch.** Vấn đề nảy sinh khi comment phải gánh phần lớn **quy tắc hành vi**, trong khi tên, cấu trúc dữ liệu và kiểm thử không giúp người đọc xác minh quy tắc ấy. Comment càng dài và càng gần với lời kể lại các dòng lệnh, nguy cơ trở nên lỗi thời càng cần được xem xét.

Khi nhận diện **Comments Masking Problems**, hãy hỏi: **“Phần nào của mô tả có thể trở thành một hợp đồng có tên, dữ liệu có cấu trúc hoặc phép thử có kết quả đạt/không đạt? Phần nào là lý do cần giữ bằng lời?”**

Hướng xử lý tốt thường là **giữ nguồn và lý do trong comment, biểu diễn quy tắc bằng cấu trúc phù hợp, rồi bảo vệ hành vi bằng test**. Chỉ refactor khi điều đó giúp mã dễ hiểu, giảm rủi ro thay đổi và không làm mất hợp đồng hoặc tạo độ phức tạp mới không cần thiết.
