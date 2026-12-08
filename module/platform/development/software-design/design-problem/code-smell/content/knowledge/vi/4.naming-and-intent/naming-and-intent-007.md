# Đánh giá trường hợp phải đọc chú thích mới hiểu được tên

Một tên gọi tốt giúp người đọc nhận ra **vai trò và ý định** của mã ngay tại nơi sử dụng. Nếu thấy `ok(x, t)` mà phải mở phần khai báo và đọc chú thích “`ok` nghĩa là yêu cầu hoàn tiền được duyệt tự động”, tên đã không truyền tải nhiệm vụ của nó. Đây là một tín hiệu đáng xem xét trong chương **Tên gọi và ý định** của học phần Code Smell.

Tuy nhiên, **chú thích không phải code smell tự thân**. Chú thích giải thích *vì sao* một quyết định được đưa ra, giới hạn tương thích, hay quy tắc xuất phát từ đâu có thể rất quan trọng. Vấn đề của bài này là **chú thích đang phải gánh công việc lẽ ra tên hoặc cấu trúc mã nên đảm nhiệm**. Cần đọc cả ngữ cảnh, kiểm thử và lịch sử thay đổi trước khi chọn cách sửa, thay vì xóa mọi chú thích hoặc đặt tên thật dài một cách máy móc.

Sau bài học, người đọc có thể nhận diện những tình huống tên mơ hồ, phân biệt chú thích cần giữ với chú thích che giấu tên kém, thực hiện Rename Variable/Method hoặc Extract Function phù hợp, và chứng minh việc đổi tên không làm đổi hành vi.

## 1. Khi nào “phải đọc chú thích mới hiểu được tên” thực sự đáng lo?

Xét ba dòng mã:

```ts
if (ok(request, now)) {
  sendToAutomaticApproval(request);
}
```

Người đọc chưa biết `ok` kiểm tra dữ liệu hợp lệ, quyền truy cập, trạng thái thanh toán, điều kiện hoàn tiền, hay một tổ hợp tất cả. Để hiểu câu lệnh, họ phải nhảy sang nơi định nghĩa:

```ts
// ok: yêu cầu hoàn tiền đủ điều kiện duyệt tự động theo chính sách hiện hành.
function ok(request: RefundRequest, now: number): boolean {
  // ...
}
```

Chú thích này không sai, nhưng đang **dịch tên `ok` sang ý nghĩa thật**. Nếu hàm xuất hiện tại 30 điểm gọi, mỗi người đọc có thể phải tra lại, hoặc đoán nhầm “ok” chỉ có nghĩa là dữ liệu hợp lệ. Khi hàm thay đổi, người sửa còn phải kiểm tra chú thích có cập nhật kịp không.

Để đánh giá, đặt các câu hỏi:

1. **Ở điểm gọi, không nhìn chú thích thì có đoán đúng tác dụng và phạm vi không?** `isEligibleForAutomaticRefundApproval` diễn đạt rõ hơn `ok`.
2. **Chú thích đang kể lại *mã làm gì*, giải thích *tên viết tắt nghĩa là gì*, hay nêu *vì sao phải làm như vậy*?** Hai loại đầu thường gợi ý cần cải thiện tên hoặc cấu trúc. Loại cuối có thể phải giữ.
3. **Tên có làm người đọc suy ra phạm vi rộng hơn điều thực hiện không?** `isValidRefund` nghe như xác nhận toàn bộ yêu cầu, trong khi mã có thể chỉ xét điều kiện duyệt tự động.
4. **Việc hiểu nhầm có ảnh hưởng bảo trì không?** Xem mức sử dụng, số caller, tần suất sửa chính sách, lỗi đã xảy ra và chi phí kiểm thử.

Trong phạm vi rất nhỏ, `i` là tên hợp lý cho chỉ số vòng lặp quen thuộc; `x` và `y` có thể đúng trong công thức toán đã công bố. Không phải mọi tên ngắn đều có mùi mã. Điều quan trọng là **người đọc có đủ ngữ cảnh để hiểu chính xác và ổn định hay không**.

## 2. Ví dụ trước refactoring: chú thích “phiên dịch” tên

Giả sử hệ thống hỗ trợ yêu cầu hoàn tiền có các trạng thái `new`, `approved`, `paid` và `rejected`. Chính sách **của ví dụ** cho phép duyệt tự động nếu tất cả điều kiện sau đúng:

- Yêu cầu đang ở trạng thái `new`.
- Số tiền lớn hơn 0 VND và không vượt quá **1.000.000 VND**.
- Thời điểm đánh giá không trước thời điểm tạo yêu cầu.
- Tuổi của yêu cầu không quá **7 × 24 giờ** (168 giờ) tính từ thời điểm tạo, **bao gồm chính xác mốc giới hạn**.

Thời điểm được biểu diễn bằng số mili-giây kể từ Unix epoch để thử nghiệm không phụ thuộc đồng hồ hệ thống. Việc tính 168 giờ và tính theo ngày lịch là hai quy tắc khác nhau; không tự ý đổi trong khi chỉ đổi tên.

Đây là kiểu mã dễ gặp khi phát triển gấp:

```ts
type RefundStatus = "new" | "approved" | "paid" | "rejected";

type RefundRequest = {
  status: RefundStatus;
  amountVnd: number;
  createdAtMs: number;
};

function ok(x: RefundRequest, t: number): boolean {
  // ok: kiểm tra yêu cầu có đủ điều kiện duyệt hoàn tiền tự động.
  // d là số mili-giây từ khi gửi yêu cầu đến lúc xét duyệt.
  const d = t - x.createdAtMs;

  // m là mức trần tiền cho duyệt tự động, tính bằng VND.
  const m = 1_000_000;
  // w là cửa sổ xét duyệt 7 ngày, tính theo mili-giây.
  const w = 7 * 24 * 60 * 60 * 1000;

  // Kiểm tra trạng thái, số tiền và thời hạn.
  return (
    x.status === "new" &&
    x.amountVnd > 0 &&
    x.amountVnd <= m &&
    d >= 0 &&
    d <= w
  );
}

if (ok(request, nowMs)) {
  sendToAutomaticApproval(request);
}
```

Ở đoạn gọi cuối, chỉ có `ok`. Các chú thích phải giải nghĩa cả `ok`, `d`, `m`, `w`. Điều đó tạo thêm công việc đọc, vì câu chuyện nghiệp vụ đã có trong chú thích nhưng bị ẩn khỏi tên. Bản thân công thức điều kiện có thể đang đúng; mục tiêu đầu tiên là **làm rõ ý định mà không đổi kết quả**.

| Tên trong mã cũ | Chú thích phải bổ sung điều gì? | Nguy cơ |
| --- | --- | --- |
| `ok` | “Đủ điều kiện duyệt hoàn tiền tự động” | Caller tưởng là xác thực chung |
| `x` | Yêu cầu hoàn tiền | Dễ lẫn với dữ liệu khác |
| `t` | Thời điểm xét duyệt, đơn vị ms | Dùng sai đơn vị hoặc nhầm thời điểm tạo |
| `d` | Tuổi của yêu cầu theo ms | Không thấy ý nghĩa của dấu âm khi thời điểm xét duyệt ở quá khứ |
| `m`, `w` | Giới hạn tiền và thời hạn xét duyệt | Khó nhận biết chính sách khi đọc biểu thức so sánh |

Một nhận xét “đổi tên là xong” vẫn còn thiếu: ta cần xác minh chính xác logic và tác động đến caller trước khi thực hiện.

## 3. Sau refactoring: để tên và cấu trúc mã truyền đạt ý định

Một cách cải thiện là đổi tên hàm, tham số và hằng số; đồng thời đặt tên cho các điều kiện có nghĩa nghiệp vụ. Ví dụ tiếp tục dùng `RefundRequest` và `RefundStatus` đã khai báo ở trên:

```ts
const AUTOMATIC_APPROVAL_LIMIT_VND = 1_000_000;
const AUTOMATIC_APPROVAL_WINDOW_MS = 7 * 24 * 60 * 60 * 1000;

function isEligibleForAutomaticRefundApproval(
  refundRequest: RefundRequest,
  evaluatedAtMs: number
): boolean {
  const requestAgeMs = evaluatedAtMs - refundRequest.createdAtMs;

  const hasNewStatus = refundRequest.status === "new";
  const isWithinAmountLimit =
    refundRequest.amountVnd > 0 &&
    refundRequest.amountVnd <= AUTOMATIC_APPROVAL_LIMIT_VND;
  const isWithinApprovalWindow =
    requestAgeMs >= 0 &&
    requestAgeMs <= AUTOMATIC_APPROVAL_WINDOW_MS;

  return hasNewStatus && isWithinAmountLimit && isWithinApprovalWindow;
}

if (isEligibleForAutomaticRefundApproval(request, nowMs)) {
  sendToAutomaticApproval(request);
}
```

Ở điểm gọi, người đọc có thể biết hàm trả lời câu hỏi gì. Trong thân hàm, ba điều kiện được đặt tên để nhận ra ý định. Các hậu tố `VND` và `Ms` cho thấy **đơn vị**; tên `evaluatedAtMs` phân biệt với `createdAtMs`. Những cái tên này không đòi hỏi người đọc mở một chú thích chỉ để tra nghĩa.

Tên rõ ràng không cần dài nhất có thể. Nếu hàm nằm trong `AutomaticRefundApprovalPolicy`, tên `isEligible(request, evaluatedAtMs)` đã có thể đủ rõ vì tên lớp cung cấp ngữ cảnh. Tránh lặp cụm từ ở mọi tầng chỉ để chứng minh “tên có nghĩa”.

**Giữ nguyên hành vi** trong ví dụ này nghĩa là:

| Điều kiện | Trước | Sau |
| --- | --- | --- |
| `status === "new"` | Có | Giữ nguyên |
| `amountVnd > 0` | Có | Giữ nguyên |
| `amountVnd <= 1_000_000` | Có | Giữ nguyên |
| `evaluatedAtMs - createdAtMs >= 0` | Có | Giữ nguyên |
| `evaluatedAtMs - createdAtMs <= 7 × 24 giờ` | Có, nhận cả giá trị biên | Giữ nguyên |
| Kết quả | `boolean` | `boolean` |

Nếu bỏ điều kiện `requestAgeMs >= 0` vì nghĩ thời gian âm “không thể xảy ra”, hoặc đổi `<=` thành `<`, đó là thay đổi hành vi. Nếu yêu cầu thật sự cần loại bỏ hoàn tiền ở ngày thứ bảy, phải có thay đổi nghiệp vụ và test tương ứng, không gộp lẫn vào việc đổi tên.

Đổi từ `ok` sang tên rõ nghĩa cần xử lý tất cả các caller và có thể là thay đổi API nếu hàm được export cho module khác. IDE rename hoặc công cụ ngôn ngữ có thể cập nhật symbol và references; nhưng string-based lookup, cấu hình, mã JavaScript gọi từ ngoài, hoặc contract công khai có thể không được cập nhật tự động. Trong trường hợp API không thể đổi ngay, có thể cân nhắc wrapper hoặc kế hoạch chuyển đổi có kiểm soát.

## 4. Không xóa mọi chú thích: phân biệt “điều gì” với “vì sao”

Chú thích thường cần thiết nhất khi cung cấp **thông tin không thể suy ra chỉ từ mã**. Bảng sau là cách phân loại thực dụng, không phải quy tắc cứng:

| Ví dụ chú thích | Đang làm nhiệm vụ gì? | Hướng xử lý |
| --- | --- | --- |
| `// d là tuổi yêu cầu theo mili-giây` | Dịch tên ngắn sang ý nghĩa | Đổi `d` thành `requestAgeMs`; xem xét bỏ chú thích thừa |
| `// nếu yêu cầu đủ điều kiện thì trả true` ngay trước `return` | Đọc lại cú pháp, chưa nêu tiêu chí | Đặt tên predicate và các điều kiện có nghĩa |
| `// gọi lại API vì nhà cung cấp đôi khi trả 429` | Nêu nguyên nhân của cơ chế retry | Có thể giữ, kiểm chứng theo hợp đồng nhà cung cấp |
| `// áp dụng cửa sổ 168 giờ vì chính sách tính từ thời điểm gửi, không theo ngày lịch` | Giải thích lựa chọn không hiển nhiên | Giữ nếu là quyết định nghiệp vụ đã xác nhận |
| `// TODO: thay đổi sau khi chuyển xong khách hàng từ API v1` | Ràng buộc chuyển đổi theo thời gian | Giữ có chủ đích, kèm điều kiện hoàn tất và theo dõi |
| `// status: paid nghĩa là đã thu tiền` | Chỉ giải nghĩa tên/giá trị vốn đã rõ | Thường không cần; chỉ giữ nếu có sắc thái nghiệp vụ chưa biểu lộ |

Ví dụ một chú thích có thể còn hữu ích sau khi đổi tên:

```ts
const AUTOMATIC_APPROVAL_WINDOW_MS = 7 * 24 * 60 * 60 * 1000;

// Quy tắc sản phẩm của ví dụ giới hạn đúng 168 giờ kể từ lúc tạo;
// không lấy "7 ngày" theo mốc 00:00 của múi giờ người xét duyệt.
const isWithinApprovalWindow =
  requestAgeMs >= 0 &&
  requestAgeMs <= AUTOMATIC_APPROVAL_WINDOW_MS;
```

Tên `AUTOMATIC_APPROVAL_WINDOW_MS` cho biết giá trị và mục đích; chú thích cho biết **vì sao không dùng ngày lịch**. Hai phần bổ sung cho nhau. Trong mã thực tế, một policy ID, tài liệu nghiệp vụ hoặc quyết định kiến trúc có nguồn kiểm chứng sẽ hữu ích hơn một lời khẳng định không rõ xuất xứ. Chú thích cũng có thể giải thích cách xử lý khác thường do quy định pháp lý, API bên thứ ba, hiệu năng đã đo hoặc khuyết điểm tương thích đã được xác nhận.

**Đừng mặc định chú thích là sự thật hơn mã, hoặc mã là sự thật hơn chú thích.** Khi có mâu thuẫn, cần kiểm tra test, hợp đồng sản phẩm, dữ liệu thực tế và lịch sử thay đổi. Chú thích cũ có thể đã sai; mã chạy được cũng có thể đang sai nghiệp vụ.

## 5. Những biến thể thường gặp của mùi mã này

### 5.1. Tên quá rộng khiến chú thích phải thu hẹp phạm vi

```ts
// valid nghĩa là được hoàn tiền tự động, không phải mọi hình thức hoàn tiền.
const valid = ok(refundRequest, evaluatedAtMs);
```

`valid` gợi ý điều kiện hợp lệ chung; kết quả thực tế chỉ là điều kiện **tự động phê duyệt**. Tên như `eligibleForAutomaticApproval` giúp caller không suy luận nhầm rằng mọi yêu cầu trả `false` đều không được hoàn tiền bằng cách nào khác.

Tên đúng là một phần của thiết kế API: khi phạm vi tên lệch phạm vi hành vi, lỗi rất dễ xảy ra dù hàm đã được chú thích.

### 5.2. Boolean argument chỉ hiểu được khi xem chú thích

```ts
// true nghĩa là bỏ các đơn đã bị hủy.
const result = buildOrderReport(orders, true);
```

Tại điểm gọi, `true` không nói lên ý định. Khi API cho phép, có thể thay tham số Boolean mơ hồ bằng object tùy chọn:

```ts
const result = buildOrderReport(orders, {
  excludeCancelledOrders: true,
});
```

Nếu `buildOrderReport` thuộc API dùng chung, thay chữ ký hàm đòi hỏi cập nhật caller và test. Đôi khi hai phương thức có tên rõ ràng hoặc một enum cũng phù hợp; không có quy tắc bắt buộc luôn dùng options object.

### 5.3. Tên bỏ qua đơn vị đo và mốc thời gian

```ts
// time là timestamp tính bằng giây, hạn là số mili-giây.
function expiresAt(time: number, deadline: number): boolean {
  return time * 1000 >= deadline;
}
```

Chú thích mới giúp người đọc hiểu rằng `time` và `deadline` khác đơn vị. Cách đặt tên rõ ràng hơn:

```ts
function hasReachedDeadline(
  currentTimeSeconds: number,
  deadlineEpochMs: number
): boolean {
  return currentTimeSeconds * 1000 >= deadlineEpochMs;
}
```

Khi có nhiều loại đơn vị, cân nhắc kiểu riêng hoặc thư viện time/units để tránh truyền nhầm số. Đổi tên đơn thuần làm lỗi dễ thấy hơn nhưng không tạo bảo đảm kiểu ở runtime.

### 5.4. Biến viết tắt hoặc “magic number” cần chú thích dịch nghĩa

```ts
// n = số lần thử lại tối đa.
const n = 3;
// s = số mili-giây giữa hai lần thử.
const s = 500;
```

Có thể dùng `MAX_RETRY_ATTEMPTS` và `RETRY_INTERVAL_MS`. Nhưng **đặt tên cho một hằng số không tự giải thích lý do chọn giá trị 3 hoặc 500**. Nếu các giới hạn đến từ SLA, quota hay chính sách đã xác nhận, tài liệu hoặc chú thích nêu nguồn quyết định vẫn có giá trị.

### 5.5. Chú thích đang che giấu một khối lệnh làm quá nhiều việc

```ts
function processRequest(input: RequestData) {
  // validate
  // calculate
  // persist
  // notify
  // ... rất nhiều câu lệnh xen kẽ ...
}
```

Các khối chú thích “validate/calculate/persist/notify” đôi khi là dấu hiệu các trách nhiệm đã có tên nhưng chưa được thể hiện bằng ranh giới mã. Có thể cân nhắc Extract Function như `validateRequest` hoặc `calculateQuote` để phần điều phối dễ đọc. Trước khi tách, hãy xem thứ tự tác dụng phụ, biến dùng chung, xử lý lỗi và giao dịch; không nên chỉ đổi một khối chú thích thành phương thức để giảm độ dài.

Khi phương thức còn liên quan tích hợp ngoài, vấn đề có thể mở rộng từ tên mơ hồ sang **Long Method** hoặc **Large Class**. Khi nhiều caller tự sao chép cách diễn giải một tên thiếu chính xác, có thể xuất hiện **Duplicate Code** hoặc **Shotgun Surgery**. Các liên hệ này là giả thuyết cần kiểm chứng từ lịch sử sửa đổi và test, không phải kết luận tự động từ tên xấu.

### 5.6. Tên thuật ngữ miền nghiệp vụ và thuật ngữ kỹ thuật

Một nhóm nghiệp vụ có thể gọi một trạng thái là “đơn đã đối soát”, còn nhà cung cấp API dùng mã `SETTLED`. Nếu đổi mọi tên thành từ dài tự nghĩ ra mà không theo ngôn ngữ chung của nhóm, code vẫn khó hiểu. Tên nên bám khái niệm miền nghiệp vụ đã được xác nhận và nhất quán trong phạm vi mô-đun; chú thích hoặc tài liệu liên kết giúp giải thích ánh xạ giữa thuật ngữ ngoài và thuật ngữ trong.

Ví dụ, một adapter có thể đọc `providerStatus === "SETTLED"` và chuyển thành `reconciliationState === "matched"` theo quy tắc đã có. Hai khái niệm không nhất thiết đồng nghĩa trong mọi hệ thống; chỉ ánh xạ khi yêu cầu nghiệp vụ xác nhận.

## 6. Kiểm chứng: dễ đọc hơn nhưng vẫn trả về kết quả cũ

Đổi tên theo ý định thường ít rủi ro về thuật toán nếu sử dụng **symbol rename** thuần túy. Nhưng khi đồng thời Extract Function, đổi điều kiện, tách hằng số hay thay chữ ký hàm, cần kiểm thử hành vi. Những ca sau dùng Vitest; giả định `ok` là bản trước và `isEligibleForAutomaticRefundApproval` là bản sau được khai báo cùng với kiểu `RefundRequest` ở các đoạn trên.

```ts
import { describe, expect, it } from "vitest";

const createdAtMs = Date.UTC(2026, 0, 1, 0, 0, 0);
const sevenDaysMs = 7 * 24 * 60 * 60 * 1000;

function refundRequest(
  overrides: Partial<RefundRequest> = {}
): RefundRequest {
  return {
    status: "new",
    amountVnd: 500_000,
    createdAtMs,
    ...overrides,
  };
}

const cases = [
  {
    name: "vừa tạo, tiền hợp lệ",
    request: refundRequest(),
    evaluatedAtMs: createdAtMs,
    expected: true,
  },
  {
    name: "đúng 168 giờ, vẫn đủ điều kiện",
    request: refundRequest(),
    evaluatedAtMs: createdAtMs + sevenDaysMs,
    expected: true,
  },
  {
    name: "quá 168 giờ một mili-giây",
    request: refundRequest(),
    evaluatedAtMs: createdAtMs + sevenDaysMs + 1,
    expected: false,
  },
  {
    name: "thời điểm đánh giá trước khi tạo",
    request: refundRequest(),
    evaluatedAtMs: createdAtMs - 1,
    expected: false,
  },
  {
    name: "số tiền đúng mức trần",
    request: refundRequest({ amountVnd: 1_000_000 }),
    evaluatedAtMs: createdAtMs,
    expected: true,
  },
  {
    name: "số tiền vượt trần",
    request: refundRequest({ amountVnd: 1_000_001 }),
    evaluatedAtMs: createdAtMs,
    expected: false,
  },
  {
    name: "số tiền bằng không",
    request: refundRequest({ amountVnd: 0 }),
    evaluatedAtMs: createdAtMs,
    expected: false,
  },
  {
    name: "đã thanh toán",
    request: refundRequest({ status: "paid" }),
    evaluatedAtMs: createdAtMs,
    expected: false,
  },
];

describe("đổi tên không làm đổi điều kiện duyệt tự động", () => {
  for (const testCase of cases) {
    it(testCase.name, () => {
      expect(ok(testCase.request, testCase.evaluatedAtMs))
        .toBe(testCase.expected);

      expect(
        isEligibleForAutomaticRefundApproval(
          testCase.request,
          testCase.evaluatedAtMs
        )
      ).toBe(testCase.expected);
    });
  }
});
```

Các ca thử so sánh **hai phiên bản với một tập kịch bản có kết quả kỳ vọng cụ thể**, đặc biệt chú ý ranh giới `<=`, số tiền và dấu âm của hiệu thời gian. Chúng hỗ trợ kiểm chứng, nhưng không chứng minh tương đương với mọi dữ liệu, ví dụ `NaN`, giá trị vượt miền số nguyên an toàn hay payload bất thường từ hệ thống ngoài. Nếu mục đích công việc là *chỉ đổi tên*, không nên lén thêm xác thực mới vào hàm hiện có; nếu phải tăng tính an toàn đầu vào, đó là thay đổi hành vi cần thỏa thuận và test riêng.

Ở hệ thống thật, ngoài unit test hãy kiểm tra **toàn bộ điểm sử dụng** sau khi đổi tên, đặc biệt import/export, hợp đồng API, code sinh tự động, cấu hình và các lối gọi động. Nếu đổi tên một field serialize ra JSON hay tên event, đây còn có thể là thay đổi giao tiếp với client, không phải rename nội bộ.

## 7. Quy trình đánh giá và refactoring có kiểm chứng

Một code review có thể diễn ra theo các bước:

1. **Đọc tên tại điểm sử dụng.** Che tạm phần thân và chú thích của hàm để xem tên có trả lời được “đối tượng nào, điều kiện gì, kết quả/hành động nào?” hay không. Không chỉ đánh giá tên trong file khai báo.
2. **Xác minh ngữ nghĩa thật.** Đọc code, test, tài liệu nghiệp vụ và caller. Ghi lại các giới hạn dễ bị hiểu sai, như “đủ điều kiện tự động duyệt” khác với “yêu cầu hợp lệ nói chung”.
3. **Phân loại chú thích.** Phần nào chỉ giải mã tên? Phần nào giải thích lý do, dữ liệu ngoại lệ, hợp đồng hoặc bối cảnh lịch sử? Giữ thông tin không có nơi khác thể hiện chính xác.
4. **Chọn phạm vi đổi tên.** Với biến cục bộ, đổi tên thường đơn giản. Với hàm export, method được override, property giao tiếp ngoài hoặc thuật ngữ công khai, cần xét người sử dụng và tương thích.
5. **Đổi tên bằng công cụ hiểu symbol nếu có.** Ưu tiên Rename Variable/Method; chỉ tách điều kiện thành predicate hoặc Extract Function nếu cấu trúc hiện tại gây khó hiểu thật sự. Tránh đổi thuật toán trong cùng thao tác.
6. **Kiểm chứng hành vi.** Chạy các kiểm thử hiện có và ca biên liên quan khi được phép; đối chiếu nhánh, lỗi, giá trị trả về và tác dụng phụ. Thực hiện rà soát các caller và API bên ngoài.
7. **Xem lại chú thích.** Bỏ chú thích chỉ lặp lại tên sau khi tên đã rõ, cập nhật phần mô tả sự thật đã đổi, giữ nguyên phần giải thích *vì sao* được xác nhận và có giá trị lâu dài.
8. **Đánh giá tác dụng bảo trì.** Người không viết đoạn mã có hiểu điểm gọi mà không phải nhảy file không? Số lần diễn giải cùng một thuật ngữ trong các module có giảm không? Việc thay một quy tắc có cần sửa nhiều nơi không?

Không cần tạo một quy trình nặng nề cho mọi lần đổi `tmp` thành `totalVnd`. Các bước trên là câu hỏi kiểm tra, nên áp dụng ở mức tương xứng với phạm vi và rủi ro.

### Dùng chỉ số mà không áp đặt ngưỡng máy móc

Một vài dấu hiệu định lượng có thể hữu ích khi ưu tiên khu vực mã cần xem xét:

| Tín hiệu quan sát được | Cách diễn giải có ích | Giới hạn |
| --- | --- | --- |
| Cùng một comment “`x nghĩa là...`” xuất hiện ở nhiều nơi | Khái niệm chưa có tên thống nhất | Có thể là do nhiều ngữ cảnh khác nhau |
| Hàm có nhiều tham số ngắn và nhiều boolean | Điểm gọi có thể khó đọc | Trong API toán học, tên ngắn có thể là quy ước |
| Nhiều caller phải mở định nghĩa để hiểu predicate | Chi phí đọc và review tăng | Khó đo trực tiếp, cần phỏng vấn hoặc quan sát |
| Lỗi phát sinh do nhầm ý nghĩa của `isValid` hoặc đơn vị | Bằng chứng mạnh rằng tên đang dẫn sai hành vi | Phải xác minh nguyên nhân, không quy hết cho cách đặt tên |
| Quy tắc thay đổi kéo theo sửa comment ở nhiều module | Tri thức bị phân tán | Có thể do hệ thống có nhiều biến thể nghiệp vụ hợp lệ |

Các metric như độ dài tên, số chữ trong chú thích, số lần nhảy file, cyclomatic complexity hay coverage **không thể tự mình kết luận một tên tốt hoặc xấu**. Tên cần đúng ngữ cảnh; mức giảm chi phí hiểu và sửa đổi mới là điều đáng tìm.

## 8. Bài tập nhận diện qua review

Thử xem các tình huống và phân loại trước khi đọc gợi ý.

**Tình huống A — chú thích giải nghĩa tên**

```ts
// c: số người dùng đã xác thực trong tháng.
const c = verifiedUsers.filter(
  (user) => user.lastLoginMonth === currentMonth
).length;
```

Nên đổi `c` thành `verifiedUsersActiveThisMonthCount` hoặc tên ngắn hơn đủ rõ trong scope. Cần kiểm tra lại thuật ngữ “đã xác thực” với “đăng nhập trong tháng”: nếu danh sách `verifiedUsers` đảm bảo đã xác thực, tên kết quả chỉ nên tuyên bố điều thực sự được tính, chẳng hạn `verifiedUsersWhoLoggedInThisMonthCount`. Việc đổi tên không sửa được hiểu nhầm thuật ngữ nghiệp vụ nếu chưa xác minh điều kiện filter.

**Tình huống B — chú thích giải thích nguyên nhân tương thích**

```ts
// API cũ chỉ nhận số giây; dữ liệu nội bộ dùng mili-giây.
const legacyTimestampSeconds = Math.floor(createdAtMs / 1000);
```

Tên đã thể hiện đơn vị, còn chú thích cho biết **vì sao có phép chuyển đổi**. Có thể giữ chú thích nếu ràng buộc API cũ là có thật; nếu API đã thay đổi thì cần xác minh và loại bỏ quy tắc đã lỗi thời.

**Tình huống C — chú thích và mã mâu thuẫn**

```ts
// Phí xử lý chỉ thu khi số tiền dưới 100000 VND.
const hasProcessingFee = amountVnd <= 100_000;
```

Chú thích nói “dưới” nhưng mã dùng `<=`. Trước khi đổi toán tử hoặc sửa comment, phải xác nhận đặc tả, test ở đúng `100_000` và dữ liệu vận hành. Không được tự đoán rằng phần nào đúng.

**Tình huống D — tên ngắn nhưng đủ ngữ cảnh**

```ts
const points = [3, 5, 8];
for (let i = 0; i < points.length; i++) {
  renderPoint(points[i]);
}
```

`i` là chỉ số vòng lặp trong scope ngắn, phạm vi rõ và không cần chú thích. Đổi thành `currentPointIndexInArray` có thể làm mã ồn hơn mà không thêm ý nghĩa.

**Tình huống E — đặt tên chỉ để “trông rõ hơn” nhưng làm sai nghĩa**

Một hàm `isEligibleForAutomaticRefundApproval` bị đổi thành `isRefundAllowed` vì tên ngắn hơn. Người dùng hàm mới có thể suy ra rằng `false` nghĩa là không được hoàn tiền dưới bất kỳ hình thức nào. Đây là **suy giảm độ chính xác của tên**, dù độ dài giảm.

## 9. Checklist ngắn trước khi duyệt thay đổi

- Khi chỉ nhìn **điểm gọi**, tên có nói đủ đối tượng, hành động hoặc điều kiện không?
- Tên có quá chung, gây hiểu nhầm phạm vi, hoặc thiếu đơn vị/mốc thời gian quan trọng không?
- Chú thích đang giải mã tên và đọc lại cú pháp, hay đang giữ lý do/quyết định không thể suy ra từ code?
- Tên mới có đúng với logic thực tế và ngôn ngữ nghiệp vụ của nhóm không?
- Việc đổi tên có ảnh hưởng public API, persisted field, serialization, event hoặc cách gọi động không?
- Nếu có sửa cấu trúc, đã giữ nguyên nhánh điều kiện, giá trị biên, lỗi và tác dụng phụ theo test chưa?
- Chỉ số hoặc bằng chứng lỗi/thay đổi nào cho thấy cải thiện tên sẽ giảm chi phí bảo trì?

**Điều cần nhớ:** Khi phải đọc chú thích mới hiểu tên, hãy xem đó là dấu hiệu để kiểm tra **ý định chưa được truyền qua API hoặc cấu trúc mã**. Đặt tên chính xác và nhất quán giúp người đọc hiểu hành vi ở điểm sử dụng; chú thích nên giữ phần bối cảnh và *lý do* cần thiết. Refactoring chỉ hoàn chỉnh khi vừa cải thiện khả năng hiểu, vừa bảo toàn hành vi đã thống nhất và không đưa ra kết luận code smell chỉ từ vài quy tắc đặt tên máy móc.
