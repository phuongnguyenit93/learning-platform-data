# Sử dụng mệnh đề chặn sớm để giảm độ lồng khi phù hợp

Một phương thức dài thường có nhiều tầng điều kiện: kiểm tra đối tượng có tồn tại, trạng thái có hợp lệ, người dùng có quyền, dữ liệu có thỏa ràng buộc, rồi mới thực hiện công việc chính. Mỗi tầng **if** đẩy phần xử lý quan trọng vào sâu hơn, khiến người đọc phải ghi nhớ nhiều điều kiện để hiểu vì sao một dòng được chạy.

**Mệnh đề chặn sớm (guard clause)** là điều kiện đặt gần đầu một phạm vi xử lý để loại bỏ trường hợp không được phép hoặc không cần tiếp tục. Với hàm, cách kết thúc phổ biến là **early return** (trả về sớm); tùy hợp đồng, có thể dùng **throw**, **continue** hoặc **break** ở phạm vi thích hợp. Kỹ thuật này thường làm phẳng mã và đưa **luồng chính** về gần lề trái.

Tuy nhiên, ít tầng lồng hơn không tự động đồng nghĩa đúng hơn, dễ bảo trì hơn hoặc ít trách nhiệm hơn. Guard clause là một công cụ cho trường hợp phù hợp, không phải mệnh lệnh thay tất cả cấu trúc điều kiện. Trong chương **Hàm quá dài** của module Code Smell, ta sẽ dùng ngữ cảnh, test và chỉ số để kiểm chứng hiệu quả trước khi quyết định refactor, liên hệ cả Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích guard clause và early return, phân biệt với các nhánh hợp lệ ngang vai, ngoại lệ và điều khiển vòng lặp.
2. Chuyển một chuỗi điều kiện lồng thành các guard mà vẫn giữ **kết quả, ưu tiên lỗi và hành vi quan sát được**.
3. Xử lý những rủi ro liên quan tác dụng phụ, giao dịch, dọn dẹp tài nguyên và dữ liệu có giá trị đặc biệt.
4. Nhận ra khi nào dùng guard clause là phù hợp và khi nào nên giữ phân nhánh, tổng hợp lỗi hoặc tách trách nhiệm.
5. Kiểm chứng bằng ma trận trường hợp, test biên và chỉ số về độ lồng, tính dễ đọc, chi phí bảo trì.

## 1. Mệnh đề chặn sớm thay đổi cách đọc luồng điều khiển

Một mẫu điều kiện lồng thường đặt toàn bộ công việc chính trong nhánh thành công:

~~~typescript
function normalizeEmail(email: string | null): string | null {
  if (email !== null) {
    return email.trim().toLowerCase();
  } else {
    return null;
  }
}
~~~

Một guard đặt trường hợp không có dữ liệu lên đầu:

~~~typescript
function normalizeEmail(email: string | null): string | null {
  if (email === null) {
    return null;
  }

  return email.trim().toLowerCase();
}
~~~

Hai phiên bản tương đương trong miền đầu vào đã khai báo. Ở phiên bản sau, sau guard người đọc biết **email chắc chắn không phải null**; bước chuẩn hóa được đọc trực tiếp, không phải nằm trong một nhánh điều kiện.

Mô hình tổng quát:

~~~text
Bắt đầu
  ├── Thiếu dữ liệu bắt buộc?  → dừng với kết quả phù hợp
  ├── Không đủ quyền?         → dừng với kết quả phù hợp
  ├── Trạng thái không hợp lệ? → dừng với kết quả phù hợp
  └── Các điều kiện đã thỏa   → thực hiện luồng chính
~~~

Giá trị chính của guard clause là **loại bỏ trường hợp không nên tiếp tục ngay tại nơi phát hiện**, còn đường đi chính trở nên rõ ràng. Mỗi guard có thể xem như một điều kiện tiên quyết cần được chứng minh trước bước tiếp theo.

### Guard clause khác phân nhánh bình thường ở đâu?

Nếu hai nhánh đều là cách xử lý hợp lệ, không nhất thiết có một nhánh là trường hợp "bị chặn":

~~~typescript
function deliveryLabel(isDomestic: boolean): string {
  if (isDomestic) {
    return "Giao nội địa";
  }

  return "Giao quốc tế";
}
~~~

Ở đây, **giao nội địa** và **giao quốc tế** là hai lựa chọn ngang vai. Đoạn mã vốn đã rõ, không cần cố biến một trường hợp thành lỗi hoặc tiền điều kiện.

Guard clause hữu ích hơn khi có **một luồng chính nổi bật**, còn những nhánh khác là tiền điều kiện không thỏa, trường hợp rỗng hoặc yêu cầu không áp dụng.

## 2. Ví dụ: hoàn tiền với nhiều điều kiện tiên quyết

Giả sử hệ thống có quy tắc hoàn tiền:

- Khoản thanh toán phải tồn tại và ở trạng thái **PAID**.
- Thời điểm xét hoàn không được trước lúc thanh toán và không được quá **30 × 24 giờ** sau khi thanh toán; đúng thời hạn cuối vẫn hợp lệ.
- Số tiền yêu cầu phải là **số nguyên an toàn**, lớn hơn 0 và không vượt số tiền còn có thể hoàn.
- Nếu nhiều điều kiện cùng sai, mã lý do được ưu tiên theo thứ tự **không tồn tại → trạng thái → thời hạn → số tiền**.

Các quy tắc trên được đặt ra để minh họa; với hệ thống thật phải đối chiếu chính sách nghiệp vụ và ý nghĩa ngày/giờ. Trong ví dụ, thời gian biểu diễn bằng mili giây, tiền bằng đơn vị cent.

~~~typescript
type Payment = {
  id: string;
  status: "PAID" | "VOID";
  paidAtMs: number;
  remainingRefundableCents: number;
};

type RefundReason =
  | "NOT_FOUND"
  | "NOT_PAID"
  | "OUT_OF_WINDOW"
  | "INVALID_AMOUNT";

type RefundDecision =
  | { allowed: true }
  | { allowed: false; reason: RefundReason };

const REFUND_WINDOW_MS = 30 * 24 * 60 * 60 * 1000;
~~~

### 2.1. Trước refactor: luồng thành công bị lồng sâu

~~~typescript
function evaluateRefundNested(
  payment: Payment | null,
  requestedCents: number,
  nowMs: number
): RefundDecision {
  if (payment !== null) {
    if (payment.status === "PAID") {
      const elapsedMs = nowMs - payment.paidAtMs;

      if (elapsedMs >= 0 && elapsedMs <= REFUND_WINDOW_MS) {
        if (
          Number.isSafeInteger(requestedCents) &&
          requestedCents > 0 &&
          requestedCents <= payment.remainingRefundableCents
        ) {
          return { allowed: true };
        } else {
          return { allowed: false, reason: "INVALID_AMOUNT" };
        }
      } else {
        return { allowed: false, reason: "OUT_OF_WINDOW" };
      }
    } else {
      return { allowed: false, reason: "NOT_PAID" };
    }
  } else {
    return { allowed: false, reason: "NOT_FOUND" };
  }
}
~~~

Hàm này chưa chắc sai. Vấn đề về **hình dạng** là luồng thành công phải vượt qua bốn điều kiện và các nhánh **else** cách xa điều kiện đối ứng. Khi review, người đọc phải theo dõi đường đi giữa nhiều tầng để xác định kết quả.

Đây chưa phải bằng chứng cần Extract Class hay chuyển phương thức sang đối tượng khác. Trước mắt, ta chỉ thử giải quyết **độ lồng**.

### 2.2. Sau refactor: mỗi trường hợp không hợp lệ có lối ra riêng

~~~typescript
function evaluateRefund(
  payment: Payment | null,
  requestedCents: number,
  nowMs: number
): RefundDecision {
  if (payment === null) {
    return { allowed: false, reason: "NOT_FOUND" };
  }

  if (payment.status !== "PAID") {
    return { allowed: false, reason: "NOT_PAID" };
  }

  const elapsedMs = nowMs - payment.paidAtMs;
  if (elapsedMs < 0 || elapsedMs > REFUND_WINDOW_MS) {
    return { allowed: false, reason: "OUT_OF_WINDOW" };
  }

  if (
    !Number.isSafeInteger(requestedCents) ||
    requestedCents <= 0 ||
    requestedCents > payment.remainingRefundableCents
  ) {
    return { allowed: false, reason: "INVALID_AMOUNT" };
  }

  return { allowed: true };
}
~~~

Sau mỗi điều kiện chặn, ta có thêm một bảo đảm: khoản thanh toán tồn tại; trạng thái là PAID; thời hạn hợp lệ; số tiền hợp lệ. **Lối đi cuối cùng** không nằm trong một khối if lớn. Người đọc chỉ cần đi từ trên xuống dưới.

| Trước | Sau | Lợi ích khi đọc |
| --- | --- | --- |
| Bốn tầng điều kiện bao phần thành công. | Các guard đứng cùng một mức lề. | Ít phải giữ nhiều điều kiện trong đầu. |
| Các nhánh lỗi nằm trong nhiều else. | Mỗi điều kiện lỗi đứng cạnh mã lỗi. | Dễ kiểm tra quan hệ nguyên nhân–kết quả. |
| Đường thành công khó nhận diện. | Đường thành công là phần còn lại sau mọi guard. | Dễ thấy mục tiêu của hàm. |
| Số điều kiện nghiệp vụ cố định. | Vẫn từng ấy điều kiện nghiệp vụ. | Cải thiện cách đọc, chưa chắc giảm độ phức tạp chu trình. |

**Lưu ý:** Hàm minh họa chỉ **đánh giá điều kiện**. Nó chưa gọi cổng thanh toán, thay đổi dữ liệu hay thực hiện hoàn tiền. Trong luồng thực thi thật, quyết định có thể cần được đánh giá lại theo dữ liệu mới nhất, với bảo đảm giao dịch và idempotency thích hợp.

## 3. Quy tắc quan trọng nhất: giữ nguyên hành vi quan sát được

Biến đổi if/else thành guard clause không chỉ là xóa **else**. Trước khi sửa phải hiểu hợp đồng trả về, thứ tự kiểm tra, trường hợp biên và các tác dụng phụ.

### 3.1. Giữ thứ tự ưu tiên lỗi

Một payment ở trạng thái VOID có thể đồng thời đã quá hạn và có số tiền yêu cầu âm. Hàm gốc trả **NOT_PAID** vì kiểm tra trạng thái trước. Nếu chuyển guard số tiền lên đầu, hàm mới có thể trả **INVALID_AMOUNT**.

Cả hai đều từ chối, nhưng **mã lý do khác nhau** có thể làm thay đổi thông báo giao diện, hợp đồng API hoặc logic retry của caller. Nếu ưu tiên phản hồi là một phần của hợp đồng, đổi thứ tự là **thay đổi hành vi**, không còn là refactoring thuần túy.

### 3.2. Phủ định điều kiện phải đúng cho mọi đầu vào hợp lệ

Quy tắc De Morgan giúp đổi chiều biểu thức:

~~~text
!(A && B)  tương đương  !A || !B
!(A || B)  tương đương  !A && !B
~~~

Nhưng không nên thay cả biểu thức xác thực bằng một phần rút gọn thiếu điều kiện. Ví dụ:

~~~typescript
// Kiểm tra được phép đi tiếp:
Number.isSafeInteger(amount) && amount > 0 && amount <= remaining

// Guard phủ định tương ứng:
!Number.isSafeInteger(amount) || amount <= 0 || amount > remaining
~~~

Nếu chỉ viết **amount <= 0 || amount > remaining**, giá trị **NaN** có thể lọt qua guard trong JavaScript do các phép so sánh với NaN đều false. Điều kiện nguyên an toàn trong biểu thức gốc vì thế phải được giữ lại.

Tương tự, khi dùng boolean có tác dụng phụ, cần chú ý thứ tự đánh giá với **&&** và **||**. Một phép đảo logic có vẻ đúng về toán học nhưng vô tình đổi thứ tự gọi hàm có thể làm thay đổi hệ thống.

### 3.3. Phân biệt null, undefined và các giá trị rỗng

~~~typescript
// Chỉ chặn null:
if (payment === null) {
  return notFound;
}

// Chặn cả null lẫn undefined:
if (payment == null) {
  return notFound;
}
~~~

Hai cách có ý nghĩa khác nhau tùy hợp đồng đầu vào. Cũng vậy, **if (!quantity)** sẽ chặn quantity bằng 0, nhưng số 0 có thể hợp lệ ở một ngữ cảnh. Một guard tốt **diễn đạt điều kiện nghiệp vụ chính xác**, không chỉ tận dụng cách ép kiểu cho ngắn.

### 3.4. Giữ cơ chế phản hồi

Nếu hàm đang trả về một union **RefundDecision**, đừng tự đổi guard thành **throw new Error(...)** chỉ vì thấy ngắn hơn. Ném ngoại lệ khác trả về kết quả lỗi: caller có thể xử lý theo cách khác và hợp đồng có thể bị phá vỡ.

Guard clause mô tả **vị trí loại trừ luồng**, không ép dùng một cơ chế báo lỗi duy nhất.

## 4. Các trường hợp dùng guard clause thường phù hợp

| Hoàn cảnh | Ví dụ | Vì sao thường phù hợp? |
| --- | --- | --- |
| Không có đối tượng cần thiết. | Nếu không tìm thấy đơn, trả NOT_FOUND. | Không cần bọc phần xử lý đơn trong một if lớn. |
| Không đủ quyền thực hiện. | Nếu actor không có quyền hủy, trả FORBIDDEN. | Chặn trước khi thao tác nhạy cảm diễn ra. |
| Trạng thái không cho phép. | Nếu đơn không ở DRAFT, trả CONFLICT. | Luồng thành công chỉ áp dụng cho trạng thái hợp lệ. |
| Đầu vào vi phạm quy tắc. | Nếu số tiền không hợp lệ, trả INVALID_AMOUNT. | Loại bỏ trường hợp không thể xử lý an toàn. |
| Danh sách rỗng và thật sự không có việc làm. | Nếu không có mục, trả danh sách rỗng. | Tránh tăng một tầng lồng cho toàn bộ vòng lặp. |
| Chính sách không áp dụng. | Nếu không đủ điều kiện ưu đãi, trả unchanged. | Tập trung vào phần xử lý ưu đãi khi nó áp dụng. |

Cần xem từ **"thật sự"** trong trường hợp rỗng: nếu hàm còn phải ghi audit, xác nhận một bước giao dịch hoặc phát sự kiện kể cả khi danh sách rỗng, guard trả về trước những thao tác đó sẽ làm sai hành vi.

### 4.1. Khi xử lý vòng lặp, dùng đúng phạm vi dừng

~~~typescript
for (const row of rows) {
  if (!row.approved) {
    continue; // Chỉ bỏ qua dòng này.
  }

  if (row.amountCents <= 0) {
    continue;
  }

  appendApprovedRow(report, row);
}
~~~

**continue** kết thúc lần lặp hiện tại rồi xét phần tử tiếp theo. **break** kết thúc toàn bộ vòng lặp. **return** kết thúc hàm đang chạy. Dùng **return** thay cho **continue** có thể khiến những phần tử hợp lệ phía sau không được xử lý.

Với pipeline dữ liệu thuần túy, **filter** có thể thể hiện ý định rõ hơn. Nhưng khi cần giữ thứ tự thao tác, báo lỗi theo phần tử hoặc tích lũy nhiều kết quả, vòng lặp cùng continue vẫn hợp lý.

## 5. Khi nào không nên dùng chặn sớm?

### 5.1. Nhiều nhánh đều hợp lệ và ngang vai

Một hàm gán nhãn cho trạng thái có thể dùng **switch** dễ đọc hơn nhiều guard. Ví dụ:

~~~typescript
type OrderStatus = "DRAFT" | "CONFIRMED" | "SHIPPED";

function orderStatusLabel(status: OrderStatus): string {
  switch (status) {
    case "DRAFT":
      return "Nháp";
    case "CONFIRMED":
      return "Đã xác nhận";
    case "SHIPPED":
      return "Đang vận chuyển";
  }
}
~~~

Ba trạng thái là ba kết quả hợp lệ, không phải ba lỗi cần bị loại trừ trước một luồng chính. Khi trạng thái nhiều và có hành vi khác nhau, **switch**, bảng chuyển trạng thái hoặc strategy có thể bộc lộ cấu trúc tốt hơn một chuỗi return.

### 5.2. Cần thu thập tất cả lỗi thay vì dừng ở lỗi đầu tiên

Một biểu mẫu yêu cầu hiển thị **toàn bộ lỗi xác thực**, không chỉ lỗi đầu tiên. Nếu thay việc tích lũy lỗi bằng các guard trả về ngay, hợp đồng sẽ đổi từ **collect-all** thành **fail-fast**:

~~~typescript
type ValidationIssue = { field: string; message: string };

function validateProfile(input: {
  name: string;
  email: string;
}): ValidationIssue[] {
  const issues: ValidationIssue[] = [];

  if (input.name.trim() === "") {
    issues.push({ field: "name", message: "Bắt buộc nhập tên" });
  }

  if (!input.email.includes("@")) {
    issues.push({ field: "email", message: "Email không hợp lệ" });
  }

  return issues;
}
~~~

Kiểm tra email ở đây chỉ là ví dụ đơn giản, không phải phép xác thực email hoàn chỉnh. Điểm quan trọng là **hai lỗi đều có thể được trả về**, nên không dùng early return sau lỗi đầu tiên.

### 5.3. Quá nhiều guard cũng là một Long Method

Một hàm có 18 guard nối tiếp, mỗi guard triển khai một quy tắc độc lập, có thể phẳng nhưng vẫn khó hiểu. Hãy xem chúng có chung trách nhiệm không, có thể tách **hàm đánh giá chính sách** hoặc kết quả có cấu trúc không. Mục tiêu không phải là đổi tất cả if thành return mà là **làm rõ trách nhiệm và luồng chính**.

Nếu tách, hãy dùng tên nghiệp vụ như **isEligibleForCancellation**, **validateRefundAmount** hoặc **evaluateShippingBenefit** thay cho helper mơ hồ như **check1**, **processStep2**.

## 6. Tác dụng phụ: bẫy thường gặp khi dùng early return

Tác dụng phụ bao gồm cập nhật đối tượng, ghi cơ sở dữ liệu, ghi audit, gọi mạng, gửi thông báo, thay đổi trạng thái và đóng tài nguyên. Việc đưa guard lên trước có thể **bỏ qua một tác vụ phải xảy ra**.

### 6.1. Ghi audit có cần xảy ra cả khi bị từ chối?

~~~typescript
function attemptCancellation(
  order: Order,
  actor: Actor,
  audit: AuditPort
): CancellationDecision {
  audit.recordAttempt(actor.id, order.id);

  if (!canCancel(actor, order)) {
    return { allowed: false, reason: "FORBIDDEN" };
  }

  return { allowed: true };
}
~~~

Các kiểu và hàm chưa khai báo trong ví dụ là hợp đồng giả định của luồng nghiệp vụ. Nếu hệ thống phải ghi **mọi yêu cầu hủy**, kể cả bị từ chối, đưa guard lên trước **audit.recordAttempt** sẽ làm mất dữ liệu kiểm toán.

Ngược lại, nếu không được ghi thông tin khi người gọi chưa được xác thực, cần kiểm tra quyền trước một số tác vụ. **Thứ tự chính xác phụ thuộc vào hợp đồng và chính sách bảo mật**, không phụ thuộc vào quy tắc thẩm mỹ.

### 6.2. Early return vẫn phải dọn dẹp tài nguyên

Trong JavaScript/TypeScript, **finally** có thể bảo đảm cleanup khi thoát khỏi **try**, kể cả bằng return hoặc throw:

~~~typescript
async function loadExport(
  storage: StoragePort,
  exportId: string
): Promise<ExportResult> {
  const handle = await storage.open(exportId);

  try {
    if (!(await handle.isReadable())) {
      return { ok: false, reason: "NOT_READABLE" };
    }

    const bytes = await handle.readAll();
    return { ok: true, bytes };
  } finally {
    await handle.close();
  }
}
~~~

**StoragePort** và **ExportResult** là kiểu minh họa, không đại diện cho một chương trình độc lập. Khi thao tác bất đồng bộ sử dụng tài nguyên, cần đợi thao tác hoàn thành trong phạm vi tài nguyên còn hiệu lực. Không đặt **return** trong finally vì có thể ghi đè giá trị trả về hoặc ngoại lệ từ try.

Với giao dịch, cần giữ đúng điều kiện commit/rollback, thứ tự gọi và idempotency. Một bản refactor chỉ có lề trái đẹp hơn nhưng thay đổi hành vi trong nhánh lỗi là không an toàn.

### 6.3. Guard không được đi trước dữ liệu nó cần

Giả sử việc kiểm tra một ngưỡng phí phải sử dụng số lượng tồn kho **sau khi** đã giữ hàng. Chuyển guard lên trước thao tác giữ hàng sẽ dùng dữ liệu cũ, làm thay đổi kết quả. Một guard chỉ được đưa lên sớm khi các thông tin cần thiết đã có và nó không phụ thuộc vào tác dụng phụ còn chưa xảy ra.

## 7. Chú ý phân biệt bảo vệ đầu vào, quyết định nghiệp vụ và thực thi

Có thể hình dung một use case qua ba vai trò:

1. **Điều kiện đầu vào và quyền:** request có hợp lệ? đã xác thực và được phép thực hiện?
2. **Quyết định nghiệp vụ:** trạng thái, thời hạn và số tiền có thỏa chính sách?
3. **Thực thi tác vụ:** gọi dịch vụ, thay đổi trạng thái, lưu dữ liệu và phát sự kiện.

~~~mermaid
flowchart TD
  A["Nhận yêu cầu"] --> B{"Dữ liệu và quyền hợp lệ?"}
  B -->|Không| X["Trả lỗi thích hợp"]
  B -->|Có| C{"Chính sách nghiệp vụ cho phép?"}
  C -->|Không| Y["Trả quyết định từ chối"]
  C -->|Có| D["Thực hiện nghiệp vụ"]
  D --> E["Ghi nhận kết quả và xử lý lỗi"]
~~~

Guard clauses có thể xuất hiện ở các tầng khác nhau, nhưng phải tôn trọng **quyền sở hữu quy tắc**. Một guard trong UI không thay thế kiểm tra ở máy chủ; kiểm tra khả dụng ở API khi xem trước cũng không thay thế đánh giá lại tại thời điểm thao tác tài chính được thực hiện.

Với Long Method chỉ trộn điều kiện và thực thi, **Extract Function** có thể đưa phần đánh giá thành hàm thuần. Nếu nhiều luồng cùng sao chép điều kiện, cần điều tra **Duplicate Code** hoặc **Shotgun Surgery** và cân nhắc một chính sách có nguồn sở hữu rõ ràng. Nếu hàm phải đọc rất nhiều dữ liệu của đối tượng khác, cần xem có **Feature Envy** hay chỉ là bộ điều phối đúng trách nhiệm. Guard clause không tự giải quyết các câu hỏi này.

## 8. Quy trình refactoring từng bước, có thể review

### Bước 1 — Xác định luồng chính

Đọc cả phương thức, làm rõ công việc mà nó được tạo ra để thực hiện. Tìm các nhánh chỉ có nhiệm vụ **chặn** luồng ấy. Không mặc định nhánh ít dòng là trường hợp lỗi; đôi khi một nhánh ngắn lại là ca sử dụng chính.

### Bước 2 — Liệt kê mọi trường hợp được phép và bị từ chối

Ví dụ với hoàn tiền:

| Điều kiện đầu vào | Kết quả phải giữ |
| --- | --- |
| Không tìm thấy payment | NOT_FOUND |
| Payment VOID, dù có thêm lỗi khác | NOT_PAID |
| PAID nhưng thời gian trước paidAt | OUT_OF_WINDOW |
| PAID, quá hạn một mili giây | OUT_OF_WINDOW |
| PAID, đúng mốc 30 × 24 giờ, tiền hợp lệ | Cho phép |
| PAID, trong hạn, tiền bằng 0 hoặc âm | INVALID_AMOUNT |
| PAID, trong hạn, tiền không phải số nguyên an toàn | INVALID_AMOUNT |
| PAID, trong hạn, tiền vượt số còn hoàn được | INVALID_AMOUNT |
| PAID, trong hạn, tiền hợp lệ | Cho phép |

Bảng này vừa là **đặc tả kiểm chứng**, vừa giúp tránh thay đổi âm thầm ưu tiên lỗi khi dời guard.

### Bước 3 — Xác nhận test trước khi chỉnh sửa

Viết test cho thành công, thất bại và biên. Nếu có dữ liệu bên ngoài, kiểm tra xử lý null, undefined, số đặc biệt, thời gian và đơn vị theo hợp đồng. Khi mã cũ thiếu đặc tả, **characterization test** có thể ghi lại hành vi hiện có; nếu đó là bug, cần sửa đúng đặc tả và phân tách thay đổi hành vi ra khỏi refactoring.

### Bước 4 — Đổi từ điều kiện ngoài cùng vào trong

Đối với một nhánh if/else:

- Phủ định điều kiện được phép tiếp tục thành **điều kiện chặn**.
- Giữ nguyên kết quả hoặc ngoại lệ của nhánh bị loại.
- Đưa phần còn lại ra một mức lề và bỏ else đã trở nên thừa.
- Chạy test liên quan rồi tiếp tục đến tầng kế tiếp.

Không di chuyển guard vượt qua một thao tác mà guard phụ thuộc. Chỉ đổi thứ tự lỗi khi có lý do nghiệp vụ rõ ràng.

### Bước 5 — Xem phần còn lại sau khi đã làm phẳng

Nếu luồng thành công trở nên ngắn, đọc rõ và trách nhiệm thống nhất, có thể dừng. Nếu phần còn lại vẫn dài vì trộn nhiều chính sách độc lập, dùng thêm **Extract Function**, **Move Method** hoặc **Extract Class** khi có bằng chứng về ranh giới trách nhiệm sai.

### Bước 6 — Đọc lại dưới góc nhìn caller

Người gọi có còn nhận cùng mã lỗi, dữ liệu và ngoại lệ? Có đường đi nào bỏ qua audit, cleanup, ghi nhận giao dịch? Các ca bị chặn có thực sự không được tiếp tục? Nếu hành vi công khai bị đổi, cần ghi đó là thay đổi có chủ đích và kiểm thử riêng.

## 9. Ví dụ kiểm thử bảng quyết định

Dạng test dưới đây theo phong cách Jest/Vitest; giả sử các kiểu và **evaluateRefund** đã được khai báo như phần trước. Đây là ví dụ về cách thiết kế ca kiểm thử, không phải tệp test chạy độc lập:

~~~typescript
const paid: Payment = {
  id: "pay-1",
  status: "PAID",
  paidAtMs: 1_000_000,
  remainingRefundableCents: 10_000
};

const atDeadline = paid.paidAtMs + REFUND_WINDOW_MS;

const cases: Array<{
  name: string;
  payment: Payment | null;
  requestedCents: number;
  nowMs: number;
  expected: RefundDecision;
}> = [
  {
    name: "payment không tồn tại",
    payment: null,
    requestedCents: 100,
    nowMs: atDeadline,
    expected: { allowed: false, reason: "NOT_FOUND" }
  },
  {
    name: "VOID được ưu tiên trước lỗi số tiền và thời hạn",
    payment: { ...paid, status: "VOID" },
    requestedCents: -1,
    nowMs: atDeadline + 1,
    expected: { allowed: false, reason: "NOT_PAID" }
  },
  {
    name: "đúng mốc cuối của thời hạn",
    payment: paid,
    requestedCents: 100,
    nowMs: atDeadline,
    expected: { allowed: true }
  },
  {
    name: "quá hạn một mili giây",
    payment: paid,
    requestedCents: 100,
    nowMs: atDeadline + 1,
    expected: { allowed: false, reason: "OUT_OF_WINDOW" }
  },
  {
    name: "số tiền NaN bị từ chối",
    payment: paid,
    requestedCents: Number.NaN,
    nowMs: atDeadline,
    expected: { allowed: false, reason: "INVALID_AMOUNT" }
  }
];

for (const testCase of cases) {
  it(testCase.name, () => {
    expect(
      evaluateRefund(
        testCase.payment,
        testCase.requestedCents,
        testCase.nowMs
      )
    ).toEqual(testCase.expected);
  });
}
~~~

Test nên bổ sung trường hợp **trước paidAt**, số tiền 0, vượt mức còn lại và không nguyên. Nếu hàm thật có tác dụng phụ, còn phải kiểm tra nhánh bị chặn **không gọi thao tác không được phép**, trong khi log, cleanup hoặc thông báo bắt buộc vẫn được thực hiện.

Tìm những thay đổi nhỏ mà test nên phát hiện: đổi **>** thành **>=**, xóa điều kiện thời điểm âm, hoặc đổi thứ tự guard. Đây là cách suy nghĩ theo **phản ví dụ**, giúp test bảo vệ ý nghĩa nghiệp vụ thay vì chỉ tăng số lượng test.

## 10. Đo hiệu quả: giảm độ lồng chưa chắc giảm mọi độ phức tạp

| Thước đo | Tác động có thể thấy | Giới hạn |
| --- | --- | --- |
| **Độ sâu lồng tối đa** | Giảm đáng kể khi bóc các nhánh if thành guard. | Ít lồng không bảo đảm đúng thiết kế. |
| **Khoảng cách điều kiện–lỗi** | Thường ngắn hơn, dễ review cặp điều kiện và kết quả. | Mã lý do có thể vẫn sai với đặc tả. |
| **Cyclomatic complexity** | Có thể giữ nguyên vì số quyết định không đổi. | Không nên nói đã giảm số đường kiểm thử chỉ vì bớt else. |
| **Số dòng** | Có thể tăng hoặc giảm. | Không phải thước đo trực tiếp của độ dễ hiểu. |
| **Thời gian hiểu luồng chính** | Có thể giảm khi các tiền điều kiện rõ ràng. | Nên đối chiếu qua review và ca sửa thực tế. |
| **Số điểm phải sửa khi đổi quy tắc** | Guard clause thường không tự làm giảm. | Nếu một quy tắc bị nhân bản, cần xét quyền sở hữu thay vì chỉ làm phẳng. |
| **Lỗi hồi quy** | Test rõ từng guard có thể hỗ trợ phát hiện. | Test xanh chỉ chứng minh những trường hợp đã được kiểm tra. |

Một hàm từ mức lồng 5 xuống 1 thường dễ đọc hơn, nhưng nếu thay quy tắc vẫn buộc sửa ba nơi, vấn đề bảo trì có thể còn nằm ở Duplicate Code hoặc Shotgun Surgery. Guard clause giải quyết **một dạng độ khó đọc**, không phải mọi nguyên nhân của Long Method.

## 11. Các lỗi áp dụng guard clause cần tránh

### 11.1. Trả về sớm khi còn phải ghi audit

Nếu mọi nỗ lực hủy đơn đều phải được ghi lại, guard trước thao tác audit sẽ gây thiếu bản ghi. **Cách xử lý:** xác định các tác dụng phụ bắt buộc cho từng đường đi, giữ đúng thứ tự hoặc tách thành phạm vi xử lý đảm bảo ghi nhận.

### 11.2. Trả về sớm khi còn giữ tài nguyên

Nếu đã mở kết nối, tệp hoặc transaction, early return có thể bỏ qua lệnh đóng. **Cách xử lý:** dùng quản lý tài nguyên, try/finally hoặc cấu trúc bảo đảm cleanup và rollback phù hợp.

### 11.3. Trả về sớm khi cần thu thập đủ lỗi

Biểu mẫu hoặc bộ phân tích cần danh sách tất cả lỗi không nên dừng ở lỗi đầu tiên. **Cách xử lý:** tiếp tục thu thập kết quả; chỉ fail-fast khi hợp đồng thật sự yêu cầu.

### 11.4. Đặt guard theo cảm giác thay vì thứ tự nghiệp vụ

Đổi thứ tự có thể thay mã lỗi ưu tiên hoặc lộ thông tin nhạy cảm. **Cách xử lý:** dùng bảng quyết định, đặc tả quyền và test cho các trường hợp cùng lúc có nhiều lỗi.

### 11.5. Đưa guard lên quá sớm

Nếu điều kiện cần dữ liệu được tạo sau một bước xử lý, chuyển nó lên đầu làm thay đổi ý nghĩa. **Cách xử lý:** truy vết dữ liệu và side effect trước khi dời mã.

### 11.6. Dùng nhiều guard để che trách nhiệm bị trộn

Một phương thức vẫn có thể chứa tính giá, thay đổi kho, gọi thanh toán và gửi email sau hàng chục guard. **Cách xử lý:** xác định lý do thay đổi và chủ sở hữu chính sách; cân nhắc Extract Class/Move Method khi có bằng chứng, không coi việc làm phẳng là kết thúc mọi refactoring.

## 12. Bài tập tự đánh giá

### Tình huống A — Đưa điều kiện ra đầu hàm

~~~typescript
function totalPrice(unitPriceCents: number, quantity: number): number | null {
  if (Number.isSafeInteger(unitPriceCents) && unitPriceCents >= 0) {
    if (Number.isSafeInteger(quantity) && quantity > 0) {
      return unitPriceCents * quantity;
    } else {
      return null;
    }
  } else {
    return null;
  }
}
~~~

**Yêu cầu:** viết lại bằng guard clause và giữ hợp đồng hiện có.

**Hướng giải:**

~~~typescript
function totalPrice(unitPriceCents: number, quantity: number): number | null {
  if (!Number.isSafeInteger(unitPriceCents) || unitPriceCents < 0) {
    return null;
  }

  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    return null;
  }

  return unitPriceCents * quantity;
}
~~~

**Phân tích:** Hai hàm tương đương trên miền đầu vào xét trong ví dụ. Tích của hai số nguyên an toàn vẫn có thể vượt giới hạn số nguyên an toàn; đây là **hạn chế đã tồn tại ở hàm ban đầu**. Nếu sản phẩm yêu cầu kết quả luôn chính xác, phải có quy tắc kiểm tra tích hoặc kiểu tiền phù hợp, nhưng đó là vấn đề cần giải quyết có chủ đích ngoài thao tác làm phẳng.

### Tình huống B — Mã lỗi thay đổi

Một hàm kiểm tra trạng thái đơn hàng trước số tiền. Người sửa đặt guard số tiền lên đầu vì đoạn đó ngắn hơn. Request có trạng thái sai và số tiền âm bắt đầu nhận lỗi khác.

**Hướng phân tích:** Nếu mã lỗi là hợp đồng, đây là thay đổi hành vi. Cần khôi phục thứ tự cũ hoặc được nghiệp vụ chấp thuận đổi ưu tiên, rồi thêm test cho tình huống hai lỗi cùng xảy ra.

### Tình huống C — Return hay continue?

Một job duyệt 100 đơn, xử lý những đơn đủ điều kiện. Đơn thứ năm không hợp lệ. Người sửa dùng **return** để chặn.

**Hướng phân tích:** Return kết thúc **toàn bộ hàm**, khiến 95 đơn phía sau không được xem xét. Nếu chỉ bỏ qua một đơn và tiếp tục xử lý các đơn khác, cần dùng **continue**. Phải xác nhận hợp đồng báo lỗi của job trước khi quyết định.

### Tình huống D — Có cần thay switch thành nhiều guard?

Một hàm biến trạng thái DRAFT, CONFIRMED, SHIPPED thành chuỗi hiển thị. Các trạng thái đều hợp lệ và ngang vai nhau.

**Hướng phân tích:** Không có lý do bắt buộc. **switch** có thể mô tả cấu trúc rõ hơn, nhất là khi cần bảo đảm bao phủ mọi trạng thái. Guard clause phù hợp hơn khi có một luồng chính và các trường hợp loại trừ.

### Tình huống E — Guard có chữa được mọi Long Method?

Một phương thức 200 dòng đã được đổi thành 14 guard đứng đầu, nhưng sau đó vẫn tự tính thuế, cập nhật kho, gọi thanh toán và gửi email. Độ sâu lồng giảm mạnh.

**Hướng phân tích:** Chưa đủ để kết luận vấn đề bảo trì đã được giải quyết. Cần xác định trách nhiệm của từng nhóm, tần suất và nguyên nhân thay đổi; nếu nhiều chính sách khác nhau đang bị trộn, cân nhắc thêm các kỹ thuật tách trách nhiệm với test bảo vệ.

## 13. Checklist trước khi đề xuất refactor

Trước khi gửi pull request chuyển điều kiện lồng thành early return, kiểm tra các câu hỏi sau:

- **Ý nghĩa:** các guard có thực sự là điều kiện không được phép tiếp tục?
- **Hành vi:** kết quả, ngoại lệ, mã lỗi và ưu tiên khi nhiều điều kiện sai có được giữ nguyên?
- **Dữ liệu:** có xử lý đúng null, undefined, NaN, số 0, thời hạn và giá trị biên theo hợp đồng?
- **Tác dụng phụ:** audit, gửi thông báo, ghi dữ liệu, tài nguyên và giao dịch có còn được xử lý đúng?
- **Kiểm thử:** đã bao phủ trường hợp thành công, thất bại và những trường hợp biên quan trọng?
- **Thiết kế:** làm phẳng có giải quyết đúng vấn đề không, hay còn sự phân tán trách nhiệm?
- **Đánh giá:** mã có dễ đọc hơn đối với người bảo trì, kể cả khi số dòng hoặc độ phức tạp chu trình không giảm?

Một mô tả PR có thể ghi: “Chuyển các điều kiện không tìm thấy, sai trạng thái, quá hạn và sai số tiền thành guard clauses trong **evaluateRefund**, giữ nguyên thứ tự mã lỗi, bổ sung test ở mốc thời hạn và khi nhiều điều kiện cùng sai.” Mô tả này giúp reviewer hiểu **mục tiêu** và **bằng chứng**, thay vì chỉ nghe “dọn sạch Long Method”.

## Kết luận

Mệnh đề chặn sớm phù hợp khi có **một luồng chính dễ xác định** và các **điều kiện loại trừ có thể kết thúc an toàn**. Nó giúp giảm độ lồng, đưa lỗi gần nơi phát hiện và làm sáng tỏ những tiền điều kiện đã thỏa. Tuy nhiên, refactoring phải giữ đúng thứ tự kiểm tra, kết quả, tác dụng phụ và dọn dẹp tài nguyên. Giảm độ lồng không nhất thiết giảm cyclomatic complexity hoặc giải quyết những code smell bắt nguồn từ trách nhiệm bị phân tán. Hãy đo hiệu quả bằng ngữ cảnh, test và khả năng bảo trì thực tế; dùng Extract Function, Move Method hoặc Extract Class khi có bằng chứng rằng vấn đề sâu hơn nằm ở ranh giới trách nhiệm.
