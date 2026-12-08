# Giữ các hợp đồng ngoài phạm vi trong khi hợp nhất trách nhiệm

Một quy tắc tính phí hủy đơn hàng có thể xuất hiện ở trang khách hàng, công cụ hỗ trợ và bộ tích hợp đối tác. Mỗi nơi có một tên hàm, một DTO và một cách trả kết quả khác nhau, nhưng đều tự tính cùng một chính sách. Khi doanh nghiệp đổi ngưỡng phí, nhóm phải sửa nhiều module; chỉ cần bỏ sót một bản sao, khách hàng có thể nhận số tiền hoàn khác nhau tùy kênh. Đây là dấu hiệu điển hình của **Shotgun Surgery** (*thay đổi phân tán*): một thay đổi nghiệp vụ nhỏ buộc người phát triển phải tìm và sửa nhiều vị trí.

Refactoring phù hợp có thể là **hợp nhất quyền sở hữu quy tắc vào một thành phần chuyên trách**, trong khi giữ các hợp đồng ở biên hệ thống nguyên vẹn. Trang khách hàng vẫn có thể trả **cancellationFeeVnd**, công cụ hỗ trợ vẫn dùng **fee**, còn đối tác vẫn nhận **feeVnd**. Chúng không cần có cùng hình dạng JSON nếu mỗi hình dạng đã là hợp đồng riêng với consumer của nó.

Điểm quan trọng là tách hai việc: **hợp nhất trách nhiệm nội bộ** và **thay đổi hợp đồng bên ngoài**. Một chính sách chỉ nên có một nguồn sự thật khi các use case thật sự dùng cùng ý nghĩa nghiệp vụ. Việc giữ API cũ, tên trường, mã lỗi và quy tắc validation giúp giới hạn phạm vi thay đổi; nó không có nghĩa mọi lớp bên trong phải giữ nguyên cách tổ chức cũ.

Bài thuộc chương **Thay đổi phân tán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery** bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp. Trọng tâm ở đây là tìm đúng chủ sở hữu của một quy tắc và bảo vệ những hợp đồng không thuộc phạm vi thay đổi.

## 1. Shotgun Surgery là gì?

**Shotgun Surgery** xuất hiện khi một thay đổi về một khái niệm hoặc chính sách buộc người phát triển phải chỉnh sửa nhiều lớp, module hoặc điểm gọi rải rác. Các thay đổi thường nhỏ và giống nhau, nhưng chúng phải được thực hiện đồng bộ để giữ hành vi nhất quán.

~~~text
Yêu cầu nghiệp vụ:
"Tăng phí hủy đơn trong vòng 24 giờ trước khi giao"

       +-----------------------------+
       | Cancellation fee policy     |
       +-----------------------------+
           /          |          \
          v           v           v
   Customer API   Support Tool   Partner API
     formula       formula        formula
          |           |           |
          +-----------+-----------+
              cùng một rule
~~~

Nếu công thức được sao chép ở ba nơi, một thay đổi phải chạm cả ba. Khi mỗi nơi có test riêng nhưng không có test chứng minh cùng chính sách, các test có thể đều xanh trong khi kết quả giữa các kênh đã lệch nhau.

### Dấu hiệu cần điều tra

- Một thay đổi chính sách luôn yêu cầu sửa nhiều service hoặc controller ở các module khác nhau.
- Cùng công thức, điều kiện hoặc bảng ngưỡng xuất hiện trong nhiều nơi với tên biến khác nhau.
- Pull request thường có nhiều đoạn sửa “cùng một dòng logic” nhưng người review khó chứng minh chúng tương đương.
- Một kênh được cập nhật quy tắc mới trong khi kênh khác vẫn áp dụng chính sách cũ.
- Test của từng module chỉ kiểm tra kết quả riêng, không có contract test so sánh hành vi chung.
- Người phát triển phải tìm kiếm toàn repository để nhớ hết nơi đang sở hữu một quy tắc.
- Một bug fix chỉ giải quyết được một kênh vì không biết các bản sao khác tồn tại.

**Số file thay đổi nhiều không tự chứng minh Shotgun Surgery.** Một tính năng xuyên tầng có thể hợp lý khi cần cập nhật UI, API, persistence, telemetry và migration. Smell đáng ngại hơn khi **một chính sách đáng lẽ có một chủ sở hữu lại bị nhân bản ở nhiều nơi**.

## 2. Phân biệt thay đổi phân tán với thay đổi xuyên tầng hợp lệ

| Tình huống | Có thể là Shotgun Surgery khi | Có thể là thay đổi hợp lệ khi |
| --- | --- | --- |
| Đổi phí hủy đơn | Nhiều service tự tính cùng một công thức | Nhiều adapter chỉ chuyển đổi request/response quanh một policy chung |
| Đổi tên trường JSON | Nhiều DTO tự ánh xạ một khái niệm theo cách không thống nhất | Các API version khác nhau cần giữ schema riêng |
| Đổi quyền truy cập | Nhiều controller tự viết cùng một rule authorization | Mỗi boundary cần policy riêng theo tenant hoặc vai trò |
| Thêm trạng thái đơn | Mọi service có switch riêng sao chép cùng transition | Mỗi context có state machine khác nhau thật sự |
| Đổi format hiển thị | Nhiều module tự tính lại dữ liệu trước khi render | UI, export và đối tác có hợp đồng trình bày riêng |
| Thay đổi validation | Cùng quy tắc dữ liệu bị lặp và lệch | Mỗi boundary cần thông báo lỗi hoặc chuẩn hóa riêng trước khi gọi domain |

Hãy phân biệt **quy tắc nghiệp vụ** với **cách một consumer nhìn thấy quy tắc ấy**. Một policy có thể được dùng chung nhưng API ngoài vẫn cần những DTO, tên field, HTTP status hoặc mã lỗi khác nhau.

### Bốn câu hỏi để xác minh

1. **Cùng ý nghĩa không?** Các đoạn code có thực hiện cùng chính sách trong cùng bounded context hay chỉ giống cú pháp?
2. **Cùng lý do thay đổi không?** Khi chính sách đổi, có một chủ sở hữu nghiệp vụ duy nhất chịu trách nhiệm không?
3. **Khác biệt nằm ở đâu?** DTO, authorization, transport, error mapping hoặc persistence có phải khác biệt có chủ đích ở boundary không?
4. **Có thể thay một implementation bằng implementation khác không?** Nếu không, hãy xác định hợp đồng nào khác trước khi hợp nhất.

Không gom code chỉ vì hai biểu thức hiện tại giống nhau. Hai chính sách có thể tình cờ có cùng ngưỡng hôm nay nhưng thuộc hai chủ sở hữu và có lộ trình thay đổi độc lập.

## 3. Tìm nguồn gốc: quy tắc bị nhân bản hay trách nhiệm bị đặt sai chỗ?

Một hệ thống có thể có nhiều điểm gọi nhưng chỉ một nơi thực thi chính sách:

~~~text
Customer API ----\
Support Tool -----+----> CancellationFeePolicy
Partner API ------/              |
                                 v
                          fee calculation
~~~

Đó không phải Shotgun Surgery nếu các adapter chỉ chuyển đổi dữ liệu và giữ hợp đồng riêng. Ngược lại, nếu mỗi adapter tự kiểm tra thời gian, tính tỷ lệ và làm tròn, thì **cùng một quyết định nghiệp vụ đang có nhiều nguồn sự thật**.

| Thành phần | Trách nhiệm nên xem xét | Không nên tự sở hữu |
| --- | --- | --- |
| **Customer API** | Xác thực request theo contract khách hàng; trả DTO khách hàng | Công thức phí dùng chung |
| **Support Tool** | Giữ cách nhập liệu, lỗi và response của công cụ hỗ trợ | Một bản sao chính sách hủy đơn |
| **Partner API** | Ánh xạ tên trường và lỗi theo giao thức đối tác | Một công thức phí riêng chỉ vì DTO khác |
| **CancellationFeePolicy** | Quy tắc tính phí được xác nhận dùng chung | HTTP, JSON, authentication hoặc persistence |
| **Order Repository** | Lấy snapshot đơn hàng theo hợp đồng dữ liệu | Quyết định tỷ lệ phí |
| **Application Service** | Điều phối load, gọi policy và tạo kết quả use case | Tự sao chép quy tắc tính phí |

**Hợp nhất trách nhiệm không có nghĩa tạo một service làm tất cả.** Nếu đưa HTTP, mapping DTO, quyền truy cập, DB và công thức vào **CancellationManager** khổng lồ, ta chỉ chuyển Shotgun Surgery thành **Large Class**.

## 4. Xác định phạm vi hợp đồng phải giữ

Trước khi sửa code, hãy ghi lại những gì consumer bên ngoài có thể quan sát. Ví dụ trong bài này, ba kênh có hợp đồng khác nhau:

| Consumer | Method/operation | Request fields | Response fields |
| --- | --- | --- | --- |
| Khách hàng | **CustomerCancellationApi.quote** | **orderId, amountPaidVnd, hoursUntilDispatch** | **orderId, cancellationFeeVnd, refundVnd** |
| Hỗ trợ | **SupportDeskCancellationService.preview** | **id, paidAmount, hoursToDispatch** | **id, fee, refundAmount** |
| Đối tác | **PartnerCancellationAdapter.quote** | **reference, amount, dispatchHours** | **reference, feeVnd, refundableVnd** |

Tên và hình dạng khác nhau là **một phần của hợp đồng giả định**. Nếu đối tác đã tích hợp với **reference/refundableVnd**, đổi thành **orderId/refundVnd** có thể phá consumer dù phép tính đúng.

### Contract inventory cần ghi

- Tên route, method, class, function và package được công bố.
- Tên property, kiểu dữ liệu, đơn vị, optional/null và cấu trúc lồng nhau.
- Giá trị trả về, quy tắc làm tròn và cách serialize.
- HTTP status hoặc mã lỗi, exception type/message và thứ tự validation.
- Authorization, tenant scope, nguồn dữ liệu và mức độ mới của snapshot.
- Side effect: DB write, audit, event, retry, idempotency và transaction.
- Hành vi đồng bộ/bất đồng bộ, timeout, cancellation và thứ tự callback.
- Các consumer ngoài repository: SDK, plugin, ứng dụng mobile, job cũ và đối tác.

**Không đổi những mục ngoài phạm vi chỉ để làm API đồng dạng.** Nếu phát hiện một hợp đồng ngoài đang sai, hãy ghi thành thay đổi riêng với migration và test tương ứng.

## 5. Ví dụ xuyên suốt: một chính sách phí hủy, ba hợp đồng khác nhau

Ta dùng TypeScript và một chính sách phí hủy đơn hàng đơn giản để minh họa. Các ngưỡng dưới đây là **đặc tả giả định phục vụ bài học**, không đại diện cho chính sách thực tế của một công ty.

### 5.1. Quy tắc nghiệp vụ đã xác minh

1. **amountPaidVnd** phải là số nguyên an toàn không âm. Nếu sai, ném **RangeError("INVALID_AMOUNT")**.
2. **hoursUntilDispatch** phải là số hữu hạn không âm; cho phép số giờ thập phân. Nếu sai, ném **RangeError("INVALID_HOURS")**.
3. Nếu còn **48 giờ trở lên** trước khi giao, phí hủy bằng **0%**.
4. Nếu còn từ **24 giờ đến dưới 48 giờ**, phí bằng **5%** số tiền đã thanh toán, làm tròn lên đến VND nguyên.
5. Nếu còn **dưới 24 giờ**, phí bằng **10%**, cũng làm tròn lên.
6. Số tiền hoàn lại bằng **amountPaidVnd - feeVnd**. Với tỷ lệ tối đa 10%, phí không vượt số tiền đã thanh toán.
7. Mọi kênh trong ví dụ đã được chủ sở hữu nghiệp vụ xác nhận dùng **cùng một chính sách** và cùng thứ tự validation của amount rồi hours.
8. Mỗi kênh vẫn giữ validation riêng cho định danh request và hợp đồng response riêng.
9. Không thay đổi request, không I/O, không ghi DB, không phát event; ví dụ chỉ tính quote trong bộ nhớ.
10. Các class/method public của ba kênh là API đã được sử dụng; refactoring phải giữ tên, chữ ký, field trả về và lỗi đã công bố.

Để tránh sai số làm tròn do số thực, ví dụ dùng **basis points** và **BigInt** cho phép nhân số nguyên. Tỷ lệ 5% là 500/10.000; 10% là 1.000/10.000.

### 5.2. Trước: cùng công thức xuất hiện ở ba nơi

Các kiểu và ba API dưới đây là một module minh họa trước refactoring:

~~~ts
export type CustomerQuoteInput = Readonly<{
  orderId: string;
  amountPaidVnd: number;
  hoursUntilDispatch: number;
}>;

export type SupportPreviewInput = Readonly<{
  id: string;
  paidAmount: number;
  hoursToDispatch: number;
}>;

export type PartnerQuoteInput = Readonly<{
  reference: string;
  amount: number;
  dispatchHours: number;
}>;

export class CustomerCancellationApi {
  quote(input: CustomerQuoteInput) {
    if (input.orderId.length === 0) {
      throw new RangeError("INVALID_ORDER_ID");
    }
    if (!Number.isSafeInteger(input.amountPaidVnd) ||
        input.amountPaidVnd < 0) {
      throw new RangeError("INVALID_AMOUNT");
    }
    if (!Number.isFinite(input.hoursUntilDispatch) ||
        input.hoursUntilDispatch < 0) {
      throw new RangeError("INVALID_HOURS");
    }

    const rateBps = input.hoursUntilDispatch >= 48
      ? 0
      : input.hoursUntilDispatch >= 24 ? 500 : 1_000;
    const feeVnd = Number(
      (BigInt(input.amountPaidVnd) * BigInt(rateBps) + 9_999n)
      / 10_000n
    );

    return {
      orderId: input.orderId,
      cancellationFeeVnd: feeVnd,
      refundVnd: input.amountPaidVnd - feeVnd,
    };
  }
}

export class SupportDeskCancellationService {
  preview(input: SupportPreviewInput) {
    if (input.id.length === 0) {
      throw new Error("SUPPORT_ORDER_ID_REQUIRED");
    }
    if (!Number.isSafeInteger(input.paidAmount) ||
        input.paidAmount < 0) {
      throw new RangeError("INVALID_AMOUNT");
    }
    if (!Number.isFinite(input.hoursToDispatch) ||
        input.hoursToDispatch < 0) {
      throw new RangeError("INVALID_HOURS");
    }

    const rateBps = input.hoursToDispatch >= 48
      ? 0
      : input.hoursToDispatch >= 24 ? 500 : 1_000;
    const fee = Number(
      (BigInt(input.paidAmount) * BigInt(rateBps) + 9_999n)
      / 10_000n
    );

    return {
      id: input.id,
      fee,
      refundAmount: input.paidAmount - fee,
    };
  }
}

export class PartnerCancellationAdapter {
  quote(input: PartnerQuoteInput) {
    if (input.reference.length === 0) {
      throw new TypeError("PARTNER_REFERENCE_REQUIRED");
    }
    if (!Number.isSafeInteger(input.amount) || input.amount < 0) {
      throw new RangeError("INVALID_AMOUNT");
    }
    if (!Number.isFinite(input.dispatchHours) ||
        input.dispatchHours < 0) {
      throw new RangeError("INVALID_HOURS");
    }

    const rateBps = input.dispatchHours >= 48
      ? 0
      : input.dispatchHours >= 24 ? 500 : 1_000;
    const feeVnd = Number(
      (BigInt(input.amount) * BigInt(rateBps) + 9_999n)
      / 10_000n
    );

    return {
      reference: input.reference,
      feeVnd,
      refundableVnd: input.amount - feeVnd,
    };
  }
}
~~~

Mỗi class làm đúng hai nhóm việc:

- Kiểm tra định danh thuộc **hợp đồng của kênh**: **INVALID_ORDER_ID**, **SUPPORT_ORDER_ID_REQUIRED** hoặc **PARTNER_REFERENCE_REQUIRED**.
- Lặp lại cùng validation amount/hours và cùng công thức tính phí.

Phần đầu là **khác biệt có chủ đích ở boundary**. Phần sau là **một chính sách chung bị nhân bản**. Nếu gom cả hai nhóm vào một hàm duy nhất với một lỗi ID chung và một DTO chung, ta sẽ làm mất contract của các consumer.

### 5.3. Chứng minh trùng lặp bằng cách so sánh ngữ nghĩa

Ba công thức cùng có:

~~~text
rateBps =
  0      nếu hours >= 48
  500    nếu 24 <= hours < 48
  1000   nếu hours < 24

feeVnd = ceil(amountPaidVnd * rateBps / 10000)
refund = amountPaidVnd - feeVnd
~~~

Chúng dùng tên field khác nhau nhưng cùng đơn vị và cùng điều kiện. Chủ sở hữu nghiệp vụ đã xác nhận một chính sách. Đây là bằng chứng đủ để xem phần tính phí là **một trách nhiệm nên có một nguồn sự thật**.

Nếu một đối tác có điều khoản hợp đồng riêng, chẳng hạn không thu phí khi hủy trước 12 giờ, thì không được ép policy đó vào công thức chung mà không có quyết định nghiệp vụ. Có thể dùng một policy khác được đặt tên rõ hoặc một cấu hình có owner và test riêng.

## 6. Sau refactoring: hợp nhất policy, giữ nguyên ba API ngoài

Ta đưa phép tính chung vào một hàm thuần nội bộ **calculateCancellationFeeVnd**. Mỗi facade vẫn kiểm tra định danh theo contract cũ, ánh xạ tên field của mình vào input chuẩn, gọi policy và tạo response đúng hình dạng cũ.

### 6.1. Module sau refactoring

~~~ts
export type CustomerQuoteInput = Readonly<{
  orderId: string;
  amountPaidVnd: number;
  hoursUntilDispatch: number;
}>;

export type SupportPreviewInput = Readonly<{
  id: string;
  paidAmount: number;
  hoursToDispatch: number;
}>;

export type PartnerQuoteInput = Readonly<{
  reference: string;
  amount: number;
  dispatchHours: number;
}>;

type CancellationFeeInput = Readonly<{
  amountPaidVnd: number;
  hoursUntilDispatch: number;
}>;

export function calculateCancellationFeeVnd(
  input: CancellationFeeInput
): number {
  if (!Number.isSafeInteger(input.amountPaidVnd) ||
      input.amountPaidVnd < 0) {
    throw new RangeError("INVALID_AMOUNT");
  }
  if (!Number.isFinite(input.hoursUntilDispatch) ||
      input.hoursUntilDispatch < 0) {
    throw new RangeError("INVALID_HOURS");
  }

  const rateBps = input.hoursUntilDispatch >= 48
    ? 0
    : input.hoursUntilDispatch >= 24 ? 500 : 1_000;

  return Number(
    (BigInt(input.amountPaidVnd) * BigInt(rateBps) + 9_999n)
    / 10_000n
  );
}

export class CustomerCancellationApi {
  quote(input: CustomerQuoteInput) {
    if (input.orderId.length === 0) {
      throw new RangeError("INVALID_ORDER_ID");
    }

    const feeVnd = calculateCancellationFeeVnd({
      amountPaidVnd: input.amountPaidVnd,
      hoursUntilDispatch: input.hoursUntilDispatch,
    });

    return {
      orderId: input.orderId,
      cancellationFeeVnd: feeVnd,
      refundVnd: input.amountPaidVnd - feeVnd,
    };
  }
}

export class SupportDeskCancellationService {
  preview(input: SupportPreviewInput) {
    if (input.id.length === 0) {
      throw new Error("SUPPORT_ORDER_ID_REQUIRED");
    }

    const fee = calculateCancellationFeeVnd({
      amountPaidVnd: input.paidAmount,
      hoursUntilDispatch: input.hoursToDispatch,
    });

    return {
      id: input.id,
      fee,
      refundAmount: input.paidAmount - fee,
    };
  }
}

export class PartnerCancellationAdapter {
  quote(input: PartnerQuoteInput) {
    if (input.reference.length === 0) {
      throw new TypeError("PARTNER_REFERENCE_REQUIRED");
    }

    const feeVnd = calculateCancellationFeeVnd({
      amountPaidVnd: input.amount,
      hoursUntilDispatch: input.dispatchHours,
    });

    return {
      reference: input.reference,
      feeVnd,
      refundableVnd: input.amount - feeVnd,
    };
  }
}
~~~

**Điều được hợp nhất:** validation và công thức của chính sách phí hủy nằm trong một hàm có tên và input chuẩn. Khi ngưỡng phí thay đổi, chủ sở hữu sửa một nơi và test policy một nơi.

**Điều vẫn nằm ở boundary:** mỗi facade giữ tên method, kiểu request, tên field response, lỗi định danh và cách ánh xạ. Caller không cần biết hàm policy nội bộ tên gì, cũng không bị buộc chuyển sang một DTO thống nhất.

**Điều không được làm:** biến **calculateCancellationFeeVnd** thành một API công khai mới chỉ để mọi module gọi trực tiếp và bỏ qua facade. Nếu public hóa policy, cần định nghĩa versioning, quyền truy cập và contract riêng. Để test policy riêng, module nội bộ có thể export hàm cho các file cùng package sử dụng nhưng không re-export nó từ public package entrypoint. Cách đóng gói cụ thể phụ thuộc cấu trúc package của dự án. Ví dụ dùng BigInt nên runtime và cấu hình TypeScript cần hỗ trợ ES2020 trở lên.

### 6.2. Sơ đồ trách nhiệm sau refactoring

~~~text
CustomerCancellationApi.quote(input)
          |
          | giữ request/response customer
          v
   calculateCancellationFeeVnd(input chuẩn)
          ^
          | giữ request/response support
SupportDeskCancellationService.preview(input)

PartnerCancellationAdapter.quote(input)
          |
          +----> cùng policy chuẩn

Mỗi facade giữ hợp đồng riêng; chính sách có một owner.
~~~

Trong code thật, các facade có thể nằm ở package khác nhau và policy nằm trong module domain/application mà cả ba được phép phụ thuộc. Khi đó cần xác định dependency direction, không để domain import ngược controller hoặc adapter. Sơ đồ trên biểu diễn quan hệ logic; không yêu cầu đặt tất cả class vào một file.

## 7. Test để chứng minh vừa hợp nhất vừa giữ contract

Không chỉ test policy chung. Cần ít nhất ba lớp kiểm thử:

1. **Policy tests:** ngưỡng 48/24 giờ, cách làm tròn, validation và đầu vào biên.
2. **Adapter contract tests:** tên field, method, mã lỗi và cấu trúc trả về của từng consumer vẫn giữ.
3. **Characterization tests trước/sau:** các đầu vào đại diện cho kết quả cũ; nếu policy cũ có behavior sai đã được phê duyệt sửa, tách nó khỏi refactoring tương thích.

### 7.1. Test cho policy chuẩn

~~~ts
import { describe, expect, it } from "vitest";
import { calculateCancellationFeeVnd } from "./cancellation-fee-policy";

describe("cancellation fee policy", () => {
  it("không thu phí khi còn đúng 48 giờ", () => {
    expect(calculateCancellationFeeVnd({
      amountPaidVnd: 10_001,
      hoursUntilDispatch: 48,
    })).toBe(0);
  });

  it("dùng mức 5 phần trăm tại đúng 24 giờ", () => {
    expect(calculateCancellationFeeVnd({
      amountPaidVnd: 10_001,
      hoursUntilDispatch: 24,
    })).toBe(501);
  });

  it("dùng mức 10 phần trăm ngay dưới 24 giờ", () => {
    expect(calculateCancellationFeeVnd({
      amountPaidVnd: 10_001,
      hoursUntilDispatch: 23.5,
    })).toBe(1_001);
  });

  it("làm tròn lên theo VND nguyên", () => {
    expect(calculateCancellationFeeVnd({
      amountPaidVnd: 1,
      hoursUntilDispatch: 23,
    })).toBe(1);
  });

  it("từ chối amount âm, thập phân hoặc không an toàn", () => {
    for (const amount of [-1, 1.5, Number.NaN, Infinity]) {
      expect(() => calculateCancellationFeeVnd({
        amountPaidVnd: amount,
        hoursUntilDispatch: 30,
      })).toThrow(new RangeError("INVALID_AMOUNT"));
    }
  });

  it("từ chối giờ âm hoặc không hữu hạn", () => {
    for (const hours of [-1, Number.NaN, Infinity]) {
      expect(() => calculateCancellationFeeVnd({
        amountPaidVnd: 10_000,
        hoursUntilDispatch: hours,
      })).toThrow(new RangeError("INVALID_HOURS"));
    }
  });
});
~~~

Trong một dự án thực, test policy có thể import hàm từ **module nội bộ** như ví dụ, trong khi package entrypoint không công bố hàm đó cho consumer. Nếu kiến trúc không cho phép import trực tiếp, hãy test qua public facades thay vì mở rộng public API chỉ để test.

### 7.2. Test contract của ba facade

~~~ts
import { describe, expect, it } from "vitest";
import {
  CustomerCancellationApi,
  SupportDeskCancellationService,
  PartnerCancellationAdapter,
} from "./cancellation-apis";

describe("external cancellation contracts", () => {
  it("giữ response của Customer API", () => {
    const api = new CustomerCancellationApi();

    expect(api.quote({
      orderId: "ORD-1",
      amountPaidVnd: 10_001,
      hoursUntilDispatch: 24,
    })).toStrictEqual({
      orderId: "ORD-1",
      cancellationFeeVnd: 501,
      refundVnd: 9_500,
    });
  });

  it("giữ response của Support Tool", () => {
    const service = new SupportDeskCancellationService();

    expect(service.preview({
      id: "ORD-1",
      paidAmount: 10_001,
      hoursToDispatch: 23.5,
    })).toStrictEqual({
      id: "ORD-1",
      fee: 1_001,
      refundAmount: 9_000,
    });
  });

  it("giữ response của Partner API", () => {
    const adapter = new PartnerCancellationAdapter();

    expect(adapter.quote({
      reference: "EXT-1",
      amount: 10_001,
      dispatchHours: 48,
    })).toStrictEqual({
      reference: "EXT-1",
      feeVnd: 0,
      refundableVnd: 10_001,
    });
  });

  it("giữ lỗi định danh riêng của từng boundary", () => {
    const customer = new CustomerCancellationApi();
    const support = new SupportDeskCancellationService();
    const partner = new PartnerCancellationAdapter();

    expect(() => customer.quote({
      orderId: "",
      amountPaidVnd: -1,
      hoursUntilDispatch: -1,
    })).toThrow(new RangeError("INVALID_ORDER_ID"));

    expect(() => support.preview({
      id: "",
      paidAmount: -1,
      hoursToDispatch: -1,
    })).toThrow(new Error("SUPPORT_ORDER_ID_REQUIRED"));

    expect(() => partner.quote({
      reference: "",
      amount: -1,
      dispatchHours: -1,
    })).toThrow(new TypeError("PARTNER_REFERENCE_REQUIRED"));
  });

  it("giữ lỗi validation chung sau khi định danh hợp lệ", () => {
    const customer = new CustomerCancellationApi();

    expect(() => customer.quote({
      orderId: "ORD-2",
      amountPaidVnd: -1,
      hoursUntilDispatch: 30,
    })).toThrow(new RangeError("INVALID_AMOUNT"));

    expect(() => customer.quote({
      orderId: "ORD-2",
      amountPaidVnd: 10_000,
      hoursUntilDispatch: -1,
    })).toThrow(new RangeError("INVALID_HOURS"));
  });
});
~~~

**Các test contract không buộc ba response có cùng tên field.** Chúng kiểm tra mỗi consumer vẫn nhận đúng hợp đồng của mình trong khi policy chung trả cùng kết quả nghiệp vụ. Đó là ranh giới quan trọng của bài.

### 7.3. So sánh kết quả trước/sau

Với số tiền **10.001 VND**:

| Thời gian còn lại | Phí | Hoàn lại |
| ---: | ---: | ---: |
| 48 giờ | 0 VND | 10.001 VND |
| 24 giờ | 501 VND | 9.500 VND |
| 23,5 giờ | 1.001 VND | 9.000 VND |

Trước refactoring, ba hàm phải cho cùng bảng này. Sau refactoring, policy chung là nguồn tạo ra kết quả đó; ba facade chỉ ánh xạ sang response tương ứng. Nếu một kênh cần bảng khác vì hợp đồng thật, không đưa nó vào policy chung mà không có quyết định rõ.

**Các ví dụ test trong bài chưa được chạy trên repository.** Chúng minh họa loại bằng chứng cần thiết. Khi triển khai thực tế, cần chạy test suite, type-check và contract/integration test theo môi trường dự án.

## 8. Hợp đồng ngoài phạm vi có thể gồm nhiều thứ hơn DTO

Giữ field response là cần nhưng chưa đủ. Một facade bên ngoài có thể đang cam kết:

| Hợp đồng | Ví dụ cần giữ |
| --- | --- |
| **HTTP route/method** | **POST /orders/{id}/cancellation-quote** không tự đổi thành route khác |
| **Status code** | **400**, **404**, **409** được trả theo quy tắc hiện tại |
| **Error body** | **code**, **message**, **traceId** giữ schema và ý nghĩa |
| **Request fields** | **paidAmount** vẫn là VND nguyên, không đổi thành decimal string |
| **Response fields** | **refundAmount** không đổi thành **refundVnd** |
| **Auth scope** | Đối tác chỉ xem được đơn của mình |
| **Idempotency** | Quote là thao tác đọc, không vô tình tạo cancellation request |
| **Thời gian** | Đồng bộ/bất đồng bộ, timeout và cancellation giữ behavior |
| **Side effect** | Không phát event hoặc ghi DB trong thao tác preview nếu trước đó không có |
| **Versioning** | Consumer cũ tiếp tục dùng được trong thời gian cam kết |

Nếu các adapter ở bài thật sự là HTTP controller, chúng có thể gọi application service chung nhưng tiếp tục giữ route, status và DTO cũ. Bài ví dụ chỉ mô hình hóa method/DTO để tập trung vào trách nhiệm; không giả định một framework web cụ thể.

### 8.1. Không để domain policy biết về HTTP

~~~text
Customer HTTP Controller ----\
Support Application Service ---+--> CancellationFeePolicy
Partner Protocol Adapter -----/

CancellationFeePolicy không import:
- HTTP request/response
- framework controller
- partner SDK
- persistence entity
~~~

Hướng phụ thuộc nên đi từ boundary vào use case/policy theo kiến trúc dự án. Nếu **CancellationFeePolicy** bắt đầu trả **HttpStatusCode** hoặc biết **PartnerReferenceDto**, trách nhiệm lại bị trộn.

## 9. Xử lý khác biệt hợp lệ tại adapter

Adapter không phải code thừa khi nó chuyển một hợp đồng ngoài thành input nội bộ:

~~~ts
// Ví dụ ánh xạ trường của partner sang input policy.
const policyInput = {
  amountPaidVnd: partnerRequest.amount,
  hoursUntilDispatch: partnerRequest.dispatchHours,
};
~~~

Đây là **mapping ở biên**. Nó nên rõ ràng, có test và không tự chứa bản sao công thức. Một adapter có thể còn chuyển đổi:

- Mã định danh đối tác thành order ID nội bộ.
- Đơn vị tiền hoặc thời gian theo contract.
- Error code nội bộ thành error code đối tác.
- Null/undefined hoặc enum ngoài thành representation nội bộ.
- Thứ tự xử lý, retry và idempotency được giao thức yêu cầu.

**Không chuyển đổi đơn vị bằng cách đoán.** Nếu partner dùng cents hoặc phút, phải có hợp đồng xác nhận và phép chuyển đổi rõ. Ví dụ ở bài giả định cả ba amount đều là VND và hours đều là giờ.

### 9.1. Đừng xóa mapping chỉ để ba DTO giống nhau

Nếu cả ba API đang dùng tên khác nhau có lý do lịch sử, đổi hết thành **amountPaidVnd** có thể tạo migration tốn kém cho ít lợi ích. Giữ tên ngoài và ánh xạ về **CancellationFeeInput** là cách tách **từ vựng boundary** khỏi **từ vựng policy**.

## 10. Phân biệt một nguồn sự thật với một service trung tâm khổng lồ

Hợp nhất trách nhiệm thường bị hiểu sai thành tạo một **UniversalService**:

~~~ts
class CancellationManager {
  validateCustomerRequest() {}
  validatePartnerRequest() {}
  validateSupportRequest() {}
  parseHttpHeaders() {}
  loadOrderFromDatabase() {}
  calculateFee() {}
  writeAudit() {}
  publishEvent() {}
  formatPartnerResponse() {}
  formatCustomerResponse() {}
  retryPaymentProvider() {}
}
~~~

Lớp này có quá nhiều lý do thay đổi. Nó gom cả **boundary, orchestration, policy, persistence, side effect và formatting**. Đó có thể là **Large Class**, **God Object** hoặc một điểm coupling mới.

Hãy đặt một nguồn sự thật ở đúng cấp độ:

- **Domain policy** cho công thức phí thuần.
- **Application service** cho điều phối load dữ liệu và gọi policy.
- **Adapter/controller** cho giao thức và hợp đồng ngoài.
- **Repository** cho persistence.
- **Event/audit component** cho side effect nếu use case yêu cầu.

Không phải dự án nào cũng cần đủ năm lớp. Một module nhỏ có thể dùng một hàm policy và ba facade. Tổ chức theo **lý do thay đổi thực tế**, không theo số tầng lý thuyết.

## 11. Khi nào không nên hợp nhất quy tắc?

Trước khi gộp hai đoạn logic, hãy kiểm tra các khác biệt sau:

| Khác biệt | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Chính sách theo hợp đồng** | Đối tác A không thu phí trong 12 giờ, khách hàng nội bộ theo ngưỡng 24 giờ | Policy riêng có tên hoặc tham số cấu hình có owner |
| **Khác bounded context** | Hủy đơn bán hàng và hủy đặt chỗ vận chuyển | Giữ policy riêng nếu ý nghĩa, rủi ro và người quyết định khác |
| **Khác đơn vị** | Phí VND so với USD cent | Chuẩn hóa đơn vị tại boundary hoặc dùng Money value object |
| **Khác nguồn dữ liệu** | Thời gian đến giao dự kiến so với thời gian giao cam kết | Xác minh semantics và nguồn sự thật |
| **Khác thời điểm** | Quote tại thời điểm yêu cầu so với phí cuối cùng lúc commit | Tách preview khỏi quyết định thực thi |
| **Khác side effect** | Một use case chỉ preview, use case khác thực sự cancel và hoàn tiền | Dùng chung policy tính toán nếu phù hợp, giữ orchestration riêng |
| **Khác rounding** | Hợp đồng kế toán làm tròn theo từng dòng, đối tác làm tròn tổng | Không ép chung nếu quy tắc thực sự khác |

**Giống công thức hiện tại chưa đủ.** Hãy tìm nguồn yêu cầu và lịch sử thay đổi. Nếu các bên có quyền thay đổi chính sách độc lập, một helper dùng chung có thể tạo coupling mới: thay đổi phục vụ một bên lại phá bên khác.

### 11.1. Khi cần tham số hóa policy

~~~ts
type CancellationRule = Readonly<{
  freeHours: number;
  reducedFeeHours: number;
  reducedRateBps: number;
  fullRateBps: number;
}>;
~~~

Nhưng cấu hình chỉ hợp lý nếu các giá trị thật sự là **tham số của cùng một chính sách** và có owner, validation, versioning rõ. Nếu mỗi partner có một workflow riêng, cấu hình khổng lồ với nhiều cờ có thể biến policy thành một hệ thống if/else khó hiểu.

## 12. Characterization tests và contract tests bảo vệ điều gì?

Khi refactor code cũ, đôi khi tài liệu không đủ để mô tả behavior. **Characterization test** ghi lại những gì hệ thống đang làm trên các đầu vào đại diện. **Contract test** ghi lại những gì một consumer có quyền dựa vào ở boundary.

| Loại test | Mục đích | Ví dụ trong bài |
| --- | --- | --- |
| **Characterization** | Ghi lại output và lỗi trước khi di chuyển logic | Ba facade với 48h, 24h, 23,5h |
| **Policy unit test** | Bảo vệ quy tắc duy nhất sau khi hợp nhất | 0%, 5%, 10%, ceil, input invalid |
| **Adapter contract** | Giữ shape và lỗi của từng consumer | **cancellationFeeVnd** vs **fee** vs **feeVnd** |
| **Integration** | Kiểm tra wiring giữa controller/use case/policy | Mỗi endpoint gọi đúng policy và giữ HTTP response |
| **Compatibility** | Bảo vệ consumer cũ trong giai đoạn chuyển đổi | SDK hoặc partner fixture theo version |
| **Regression** | Ngăn bug từng xảy ra quay lại | Kênh hỗ trợ không bị lệch ngưỡng phí |

Test không nên buộc nội bộ phải có đúng một class hoặc một tên private function. Hãy ưu tiên **public behavior và boundary**. Nếu test trực tiếp private policy khiến code phải export hàm chỉ để test, có thể đặt test ở cấp module hoặc thông qua public facades.

### 12.1. Kiểm thử lỗi theo thứ tự

Trong ví dụ, mỗi facade xác thực ID trước, rồi policy xác thực amount, sau đó hours. Vì thế request có cả ID rỗng và amount âm phải nhận lỗi ID của kênh. Nếu đưa validation ID vào policy chung, error mapping có thể đổi. Test cần ghi rõ:

- ID sai và amount sai cùng lúc: lỗi ID của boundary.
- ID hợp lệ, amount sai và hours sai: lỗi amount.
- ID và amount hợp lệ, hours sai: lỗi hours.

Thứ tự lỗi có thể là một phần hợp đồng quan sát được, nhất là API công khai. Không thay thứ tự chỉ vì gom validation vào một hàm chung tiện hơn.

## 13. Migration: hợp nhất bên trong mà không buộc consumer đổi cùng lúc

Một quy trình an toàn có thể chia thành các giai đoạn:

1. **Đo baseline:** ghi kết quả và lỗi của ba facade trên cùng tập input đại diện.
2. **Tạo policy chung nội bộ:** giữ nguyên ba class và method public, chỉ chuyển phần công thức sang policy.
3. **Chuyển từng facade:** mỗi lần một adapter, chạy contract test của chính nó.
4. **So sánh các kênh:** cùng input nghiệp vụ phải tạo cùng fee/refund theo chính sách đã xác nhận.
5. **Triển khai theo ranh giới:** nếu các module phát hành độc lập, xác định dependency version và thứ tự rollout.
6. **Quan sát:** theo dõi lỗi mapping, chênh lệch kết quả, traffic dùng API cũ và lỗi ngoài dự kiến.
7. **Giữ API cũ:** không đổi tên field hoặc route chỉ vì policy bên trong đã được hợp nhất.
8. **Lập migration riêng nếu cần:** đổi DTO hoặc loại bỏ method public phải có version/deprecation và thời gian hỗ trợ.

~~~text
Trước:
Customer formula ----\
Support formula ------+---- nhiều nguồn chính sách
Partner formula -----/

Giai đoạn 1:
Customer facade ------\
Support facade --------+----> Shared policy
Partner facade -------/
       (contracts giữ nguyên)

Giai đoạn 2, nếu được phê duyệt:
Consumer cũ -> adapter/version cũ --\
                                    +--> Shared use case/policy
Consumer mới -> contract mới ------/
~~~

Không nhất thiết phải có “giai đoạn 2”. Nếu các API ngoài đã ổn định và không có lý do thay đổi, **giữ chúng vô thời hạn** cũng là lựa chọn hợp lý.

## 14. Chỉ số và bằng chứng để đánh giá Shotgun Surgery

Không dùng cảm giác “nhiều file quá” làm tiêu chí duy nhất. Thu thập bằng chứng:

| Chỉ số/bằng chứng | Câu hỏi trả lời | Giới hạn |
| --- | --- | --- |
| Số bản sao của công thức hoặc điều kiện | Một policy có bao nhiêu nguồn thực thi? | Tương tự cú pháp chưa chắc cùng nghĩa |
| Số module phải sửa khi đổi một policy | Mức phân tán trách nhiệm | Tính năng xuyên tầng hợp lệ cũng sửa nhiều module |
| Số lần các bản sao lệch kết quả | Có lỗi đồng bộ chính sách không? | Cần log/input có thể so sánh |
| Số commit lặp cùng logic | Có cùng một thay đổi được làm nhiều lần? | Có thể là sửa nhiều implementation theo chủ đích |
| Số lỗi bị bỏ sót ở một kênh | Hậu quả thực tế của nguồn sự thật phân tán | Phụ thuộc khả năng phát hiện và báo lỗi |
| Số adapter chỉ ánh xạ field | Boundary có được giữ rõ ràng không? | Adapter không phải code thừa nếu bảo vệ contract |
| Số nơi tự validation cùng một policy | Quy tắc có bị nhân bản không? | Validation định danh của từng API có thể khác hợp lệ |
| Độ khó test thay đổi policy | Có thể test policy độc lập không? | Một số policy phụ thuộc dữ liệu/hệ thống ngoài |
| Thời gian review và số vòng sửa | Refactor có làm thay đổi dễ hiểu hơn không? | Cần so sánh thay đổi tương đương |
| Tỷ lệ lỗi sau rollout | Contract có bị phá ở boundary không? | Không có lỗi được báo không chứng minh không có consumer bị ảnh hưởng |

Một mục tiêu thực tế là **một nguồn thực thi cho mỗi chính sách đã xác minh**, không phải một class duy nhất cho toàn bộ module.

## 15. Điều tra codebase có hệ thống

### 15.1. Tìm các bản sao bằng từ vựng nghiệp vụ

Trong dự án thật, bắt đầu bằng tìm kiếm tên rule, field, hằng số và thông báo lỗi. Ví dụ lệnh minh họa:

~~~bash
rg -n "cancellationFee|refundAmount|hoursUntilDispatch" src
rg -n "INVALID_AMOUNT|INVALID_HOURS|QUOTA_EXCEEDED" src
rg -n "0\\.05|0\\.1|500|1000" src
~~~

Kết quả tìm kiếm chỉ là danh sách ứng viên. Hằng số 0.05 có thể dùng cho nhiều chính sách khác nhau; ngược lại, cùng công thức có thể được viết bằng nhiều tên/hình thức. Cần đọc caller, input mapping, test và nguồn yêu cầu.

### 15.2. Dựng ma trận owner và contract

| Vị trí | Đang sở hữu gì? | Khác biệt có chủ đích? | Có nên hợp nhất? |
| --- | --- | --- | --- |
| Customer API | Field request/response, lỗi ID khách hàng | Có | Giữ facade |
| Support Service | Field và lỗi của công cụ hỗ trợ | Có | Giữ facade |
| Partner Adapter | Từ vựng và lỗi giao thức đối tác | Có | Giữ adapter |
| Công thức phí | Ngưỡng, tỷ lệ, làm tròn | Không, theo giả định | Hợp nhất |
| Phép tính refund | Amount trừ fee | Chưa có khác biệt trong ví dụ | Có thể dùng chung nếu được xác minh |
| Load order | Nguồn dữ liệu, authorization, tenant | Có thể khác theo kênh | Không tự gom vào policy thuần |

### 15.3. Đọc lịch sử thay đổi

Một tín hiệu mạnh là lịch sử commit cho thấy mỗi lần thay ngưỡng phí, các nhóm sửa ba đoạn code gần giống nhau; đôi khi một commit bị bỏ sót và có hotfix sau đó. Hãy xem diff, issue và bug report để xác nhận **cùng một nguyên nhân thay đổi**. Không suy luận từ việc ba file được sửa cùng commit nếu chúng chỉ là wiring ở boundary.

## 16. Những kỹ thuật refactoring có thể phù hợp

| Kỹ thuật | Khi dùng | Điều cần bảo vệ |
| --- | --- | --- |
| **Extract Function** | Một phép tính thuần lặp lại cùng ngữ nghĩa | Input, lỗi, thứ tự validation và làm tròn |
| **Move Method** | Một quy tắc thuộc owner khác rõ ràng | Không chuyển nhầm I/O/transport vào domain |
| **Extract Class** | Policy có nhiều dữ liệu/quy tắc và vòng đời riêng | Không tạo Large Class hoặc tầng abstraction thừa |
| **Introduce Parameter Object** | Nhiều tham số liên quan, cùng kiểu dễ đảo | Không đổi default, null hoặc đơn vị |
| **Replace Conditional with Polymorphism/Strategy** | Các policy thực sự thay thế được nhau | Hợp đồng chung và tập tổ hợp hợp lệ |
| **Facade/Adapter** | Cần giữ contract ngoài trong khi nội bộ đổi | Error mapping, response shape và version |
| **Encapsulate Field** | Nhiều nơi tự sửa dữ liệu thuộc một owner | Quyền ghi và invariant |
| **Pull Up Method** | Nhiều subclass cùng một hành vi theo contract | Không kéo lên base những policy khác nghĩa |
| **Replace Inheritance with Delegation** | Quan hệ kế thừa sai, chỉ dùng để tái sử dụng | Subtype identity và extension API |

**Đừng chọn kỹ thuật trước khi xác định trách nhiệm.** Nếu một quy tắc chỉ cần một hàm thuần, Extract Function có thể đủ. Nếu policy có state hoặc collaborator, Extract Class hợp lý hơn. Nếu các policy khác nhau có cùng contract, Strategy có thể giúp. Adapter giữ contract ở biên khi cần.

## 17. Các sai lầm thường gặp

**Đồng nhất mọi DTO.** Đổi **cancellationFeeVnd**, **fee** và **feeVnd** thành một tên chung có thể phá API đã phát hành mà không giúp giảm bản sao công thức.

**Hợp nhất mọi validation.** **orderId**, **id** và **reference** có thể có quy tắc khác nhau. Chỉ đưa validation chung vào policy nếu các hợp đồng thật sự giống nhau.

**Tạo một UniversalManager.** Một class làm HTTP, DB, authorization, policy, mapping và event sẽ có quá nhiều lý do thay đổi.

**Gộp hai chính sách chỉ vì công thức giống hôm nay.** Nếu chủ sở hữu, thời điểm áp dụng hoặc nguồn dữ liệu khác nhau, abstraction chung có thể tạo coupling sai.

**Đổi mã lỗi khi chuyển validation.** Caller có thể phân biệt lỗi ID, amount, giờ hoặc không đủ điều kiện; giữ mapping theo boundary.

**Đổi thứ tự validation.** Request có nhiều lỗi có thể nhận một lỗi khác sau refactor; ghi test cho thứ tự nếu nó thuộc contract.

**Chuyển policy ra public API mà chưa có versioning.** Consumer mới có thể phụ thuộc vào hàm nội bộ, làm khó việc đổi policy sau này.

**Xóa adapter vì trông như boilerplate.** Adapter có thể bảo vệ contract ngoài và là nơi chuyển đổi có chủ đích.

**Test policy nhưng bỏ test adapter.** Công thức đúng không chứng minh JSON, field và error code của từng consumer còn nguyên.

**Chỉ test từng facade riêng mà không so cùng policy.** Cả ba test có thể xanh nhưng ba công thức khác nhau; cần test chung ngưỡng hoặc policy duy nhất.

**Gộp sửa nghiệp vụ vào refactor.** Thay ngưỡng, rounding hoặc thời điểm chốt phí là thay đổi chính sách, cần yêu cầu và test riêng.

**Đánh giá thành công bằng số file giảm.** Mục tiêu là một owner cho quy tắc, boundary rõ và consumer tương thích; adapter có thể vẫn tồn tại.

## 18. Tình huống luyện tập

### Tình huống A — Cùng một quy tắc ở ba kênh

Trang khách hàng, công cụ hỗ trợ và API đối tác cùng tính phí hủy 5% trong khoảng thời gian giống nhau. Mỗi nơi dùng tên field khác nhưng cùng amount VND, cùng giờ tới dispatch và cùng cách làm tròn.

**Câu hỏi:** Phần nào nên hợp nhất và phần nào nên giữ?

**Gợi ý:** Hợp nhất policy tính phí và test ngưỡng; giữ adapter, request/response và lỗi riêng nếu đó là contract ngoài đã cam kết.

### Tình huống B — Hai chính sách chỉ giống công thức

Đơn hàng nội bộ miễn phí khi hủy trước 24 giờ, còn đối tác có hợp đồng miễn phí trước 12 giờ. Hiện tại cả hai cùng tính 10% ở dưới 12 giờ.

**Câu hỏi:** Có nên dùng một policy chung với ngưỡng cố định không?

**Gợi ý:** Không nếu hai chủ sở hữu có thể thay đổi độc lập. Có thể tạo policy riêng hoặc cấu hình có owner rõ; không giả định giống công thức hiện tại nghĩa là cùng chính sách.

### Tình huống C — DTO ngoài khác nhau

Customer API trả **refundVnd**; Partner API trả **refundableVnd**. Nhóm muốn đổi cả hai về **refundVnd** khi refactor.

**Câu hỏi:** Việc đổi tên có cần thiết để hợp nhất policy không?

**Gợi ý:** Không. Policy nội bộ có thể trả một giá trị chuẩn; adapter ánh xạ sang field từng contract. Đổi tên response là migration API riêng.

### Tình huống D — Một lớp quá nhiều trách nhiệm

Sau refactor, **CancellationManager** có 18 method cho load order, validate ba loại request, tính phí, ghi audit, gọi payment provider và format response.

**Câu hỏi:** Shotgun Surgery đã được giải quyết chưa?

**Gợi ý:** Có thể chỉ chuyển thành Large Class. Tách policy thuần, orchestration, repository và adapter theo lý do thay đổi thực tế; không cần tạo tầng cho từng method nhỏ.

### Tình huống E — Error mapping khác nhau

Customer API cần **INVALID_ORDER_ID**, Support Tool cần **SUPPORT_ORDER_ID_REQUIRED**, Partner API cần **PARTNER_REFERENCE_REQUIRED**. Một helper chung ném cùng **INVALID_ID**.

**Câu hỏi:** Có thể giữ contract ngoài không?

**Gợi ý:** Boundary phải tiếp tục kiểm tra/mapping lỗi riêng trước khi gọi policy chung. Không đưa validation định danh vào helper policy nếu đó không phải cùng contract.

### Tình huống F — Một bản sao bị bỏ sót

Nhóm thay ngưỡng phí trong Customer API và Support Tool nhưng Partner API vẫn dùng ngưỡng cũ. Không có lỗi runtime, chỉ có khách hàng đối tác nhận số tiền hoàn khác.

**Câu hỏi:** Bằng chứng nào xác nhận Shotgun Surgery và test nào cần thêm?

**Gợi ý:** So sánh cùng input qua các kênh, đọc lịch sử commit và quy tắc nghiệp vụ. Sau hợp nhất, test policy ngưỡng một nơi và contract test từng adapter để xác minh mapping/response.

### Tình huống G — Quote và thực thi hủy

Một API chỉ tính phí preview; API khác thực hiện hủy, ghi DB và phát event. Cả hai cần cùng công thức.

**Câu hỏi:** Có thể gom toàn bộ hai use case vào một service không?

**Gợi ý:** Có thể chia sẻ policy tính phí nhưng giữ orchestration riêng. Preview không nên vô tình ghi dữ liệu hoặc phát event; thực thi cần transaction/idempotency và error contract riêng.

### Tình huống H — API cũ đã được phát hành

SDK đối tác dùng **PartnerCancellationAdapter.quote** với field **reference**. Nhóm đã tạo policy mới và muốn xóa adapter để mọi nơi gọi **calculateCancellationFeeVnd**.

**Câu hỏi:** Điều gì cần làm trước khi xóa?

**Gợi ý:** Kiểm tra consumer, version, error mapping và schema; giữ adapter trong giai đoạn hỗ trợ, có deprecation/migration riêng nếu cần. Việc policy đã được hợp nhất không chứng minh public adapter hết giá trị.

## 19. Checklist trước khi hợp nhất trách nhiệm

1. **Thay đổi cụ thể:** Một yêu cầu nghiệp vụ phải sửa những vị trí nào? Có bản sao quy tắc hay chỉ nhiều boundary hợp lệ?
2. **Ngữ nghĩa:** Các đoạn logic có cùng chính sách, đơn vị, ngưỡng, rounding và thời điểm áp dụng không?
3. **Owner:** Ai có quyền quyết định quy tắc? Có một chủ sở hữu thực sự hay nhiều bounded context độc lập?
4. **Boundary:** API, route, DTO, field, status, error, authorization và version nào nằm ngoài phạm vi?
5. **Validation:** Quy tắc chung nào có thể tập trung? Validation định danh/transport nào phải giữ riêng?
6. **Side effect:** Policy có thuần không? DB, event, audit, retry và transaction thuộc tầng nào?
7. **Thiết kế:** Một hàm thuần, domain policy, service hay Strategy nào là nhỏ nhất đáp ứng nhu cầu?
8. **Hợp đồng:** Public method, request/response, null, lỗi và thứ tự validation có giữ nguyên?
9. **Test:** Có characterization, policy unit test, adapter contract và integration test cần thiết?
10. **Migration:** Consumer ngoài repository, SDK, partner và job cũ đã được kiểm kê chưa?
11. **Đánh đổi:** Có tạo Large Class, God Object, Premature Generalization hoặc phụ thuộc vòng mới không?
12. **Bằng chứng sau sửa:** Một thay đổi chính sách tương đương còn cần sửa bao nhiêu nơi? Các adapter có còn giữ đúng hợp đồng?

## Ghi nhớ

- **Shotgun Surgery là dấu hiệu một thay đổi về một chính sách buộc phải sửa nhiều bản sao rải rác**, thường vì trách nhiệm chưa có một chủ sở hữu rõ.
- **Hợp nhất trách nhiệm nội bộ không đòi hỏi hợp nhất các hợp đồng bên ngoài**: giữ tên method, DTO, field, lỗi, route và version theo consumer đã cam kết.
- **Một policy chuẩn có thể được gọi qua nhiều facade/adapter**, mỗi boundary ánh xạ request/response và validation riêng mà không sao chép công thức.
- **Chỉ hợp nhất khi ngữ nghĩa, đơn vị, thời điểm, quyền và lý do thay đổi thật sự tương thích**; giống cú pháp hôm nay chưa đủ chứng minh cùng chính sách.
- **Dùng characterization tests, policy tests, contract tests và bằng chứng thay đổi** để kiểm chứng kết quả; tránh chuyển Shotgun Surgery thành Large Class hoặc một abstraction quá rộng.
