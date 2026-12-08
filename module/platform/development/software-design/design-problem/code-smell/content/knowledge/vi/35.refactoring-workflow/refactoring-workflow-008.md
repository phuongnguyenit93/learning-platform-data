# Rà soát khác biệt để phát hiện thay đổi ngoài mục tiêu

Một nhóm refactor cách tính phí hủy đơn. Mục tiêu là gom công thức đang bị sao chép vào một policy nội bộ, giữ nguyên các API hiện có và không đổi kết quả nghiệp vụ. Sau khi sửa, test đều xanh. Tuy nhiên, khi xem pull request, reviewer phát hiện response của một endpoint đã đổi tên field, một event có tên khác và quy tắc làm tròn tiền đã chuyển từ làm tròn lên sang làm tròn xuống.

Các thay đổi này có thể nằm trong cùng một diff và không nhất thiết làm test hiện tại thất bại. Chúng vẫn nằm ngoài mục tiêu refactor đã thống nhất. **Rà soát khác biệt (diff review)** là quá trình đọc và đối chiếu từng thay đổi với mục tiêu, hợp đồng và rủi ro để phát hiện những tác động không được dự định.

Diff review không chỉ là xem danh sách file hoặc xác nhận test xanh. Người review cần hiểu tại sao mỗi thay đổi tồn tại, hành vi nào phải được giữ, hợp đồng nào được phép đổi, và bằng chứng nào cho thấy thay đổi nằm trong phạm vi. Những thay đổi ngoài mục tiêu có thể là lỗi, side effect của công cụ, thay đổi cần thiết nhưng chưa được thống nhất, hoặc chỉnh sửa hợp lệ cần được tách thành một công việc riêng.

Bài thuộc chương **Quy trình tái cấu trúc** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module học nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. Bài này tập trung vào việc rà soát diff để xác nhận refactor giữ đúng mục tiêu, giới hạn phạm vi và không âm thầm thay đổi hành vi.

## 1. Diff review trả lời câu hỏi nào?

Khi xem một diff, reviewer cần trả lời:

1. Thay đổi này giải quyết vấn đề nào đã được nêu?
2. Mỗi file/hunk thay đổi có lý do liên quan trực tiếp tới mục tiêu không?
3. Hành vi nào phải giữ nguyên? Có hành vi nào được phép thay đổi?
4. API, event, dữ liệu, lỗi, thứ tự side effect hoặc quyền truy cập có bị đổi không?
5. Những thay đổi phụ trợ có cần thiết và đã được giải thích chưa?
6. Có thay đổi nào không liên quan, khó kiểm tra hoặc không thể rollback an toàn?
7. Test có xác minh đúng hợp đồng và các trường hợp quan trọng không?

Một diff nhỏ vẫn có thể chứa thay đổi nguy hiểm, chẳng hạn đổi một điều kiện phân quyền. Một diff lớn có thể hợp lý nếu nó thêm characterization tests, chuyển nhiều caller và cập nhật tài liệu cần thiết. **Số dòng thay đổi là tín hiệu để điều tra, không phải tiêu chí kết luận.**

### 1.1. Diff là bằng chứng về thay đổi, không phải đặc tả

Diff cho biết nội dung trước và sau khác nhau ở đâu. Nó không tự nói:

- Thay đổi có được yêu cầu hay không.
- Caller nào phụ thuộc vào behavior cũ.
- Hợp đồng nào đã được công bố.
- Test nào đang thiếu.
- Một file sinh tự động có cần được commit hay không.
- Một thay đổi là chủ đích hay vô tình.

Vì vậy, hãy bắt đầu từ mục tiêu và acceptance criteria, sau đó dùng diff để xác minh. Đừng suy ngược mục tiêu chỉ từ những gì tác giả đã sửa.

## 2. Xác định phạm vi trước khi đọc diff

Trước khi review, viết một **change brief** ngắn:

| Nội dung | Ví dụ |
| --- | --- |
| **Vấn đề** | Công thức phí hủy được sao chép trong ba adapter |
| **Mục tiêu** | Có một policy nội bộ làm nguồn tính phí duy nhất |
| **Behavior phải giữ** | Công thức, đơn vị VND, rounding, validation và thứ tự lỗi |
| **Contract phải giữ** | Route, request/response DTO, error code và event schema |
| **Phạm vi dự kiến** | Policy, ba adapter, unit/contract tests |
| **Ngoài phạm vi** | Thay đổi mức phí, đổi API, đổi schema hoặc đổi quy trình refund |
| **Bằng chứng hoàn tất** | Test behavior, contract tests, diff đã giải thích và review được |

Change brief giúp phân biệt một chỉnh sửa cần thiết để refactor với một cải tiến mới được thêm vào cùng lúc. Nếu phát hiện cần đổi contract hoặc behavior, hãy ghi rõ đó là một mục tiêu bổ sung và có quyết định tương ứng.

### 2.1. Mô tả phạm vi theo hành vi, không chỉ tên file

Nói “chỉ sửa ba file” có thể bỏ sót generated file, migration hoặc test cần thiết. Tốt hơn là mô tả:

- Policy tính phí được di chuyển về một owner.
- Các adapter chuyển sang gọi policy đó.
- Caller bên ngoài vẫn nhận cùng response và error contract.
- Không đổi persistence, event hoặc thứ tự side effect.

Tên file là danh sách kiểm tra hữu ích, nhưng **hành vi và hợp đồng mới là ranh giới thật của refactor**.

## 3. Đọc diff theo nhiều lớp

Một cách review có hệ thống là đi từ phạm vi rộng tới chi tiết:

~~~text
Mục tiêu và acceptance criteria
             |
             v
Danh sách file và loại thay đổi
             |
             v
Phân nhóm theo trách nhiệm
             |
             v
Đọc từng hunk và luồng gọi
             |
             v
Đối chiếu behavior / contract / data
             |
             v
Kiểm tra test và bằng chứng
             |
             v
Kết luận: đúng phạm vi, cần giải thích,
          tách riêng hoặc sửa lại
~~~

**Lớp 1 — Phạm vi:** file nào thêm, sửa, xóa, đổi tên hoặc sinh tự động?

**Lớp 2 — Trách nhiệm:** thay đổi thuộc policy, adapter, persistence, API, test hay tooling?

**Lớp 3 — Hành vi:** điều kiện, giá trị trả về, lỗi, thứ tự xử lý và side effect nào thay đổi?

**Lớp 4 — Hợp đồng:** consumer nhìn thấy khác biệt nào qua HTTP, event, SDK, CLI hoặc dữ liệu lưu?

**Lớp 5 — Bằng chứng:** test, log, schema, call graph hoặc owner review nào xác nhận thay đổi đúng?

Đọc theo lớp giúp không bị cuốn vào từng dòng code mà quên câu hỏi quan trọng nhất: thay đổi có còn phục vụ mục tiêu đã thống nhất không?

## 4. Bắt đầu bằng Git status và danh sách file

Các lệnh sau minh họa cho một repository Git:

~~~bash
git status --short --untracked-files=all
git diff --name-status
git diff --stat
git diff --numstat
git diff --check
~~~

Ý nghĩa:

- **status:** cho thấy file modified, added, deleted, renamed, untracked và trạng thái staged/unstaged.
- **name-status:** cho biết loại thay đổi theo file.
- **stat:** tóm tắt số file và số dòng thêm/xóa.
- **numstat:** số dòng thêm/xóa theo từng file, hữu ích để tìm file tăng bất thường.
- **check:** phát hiện một số lỗi whitespace như trailing spaces hoặc conflict marker theo khả năng của Git.

### 4.1. Phải xem cả staged, unstaged và untracked

Git diff mặc định thường hiển thị thay đổi chưa stage. Thay đổi đã stage cần xem riêng:

~~~bash
git diff --cached --name-status
git diff --cached --stat
git diff --cached
~~~

File untracked không xuất hiện trong nội dung diff thông thường. Hãy dùng status để phát hiện và mở đọc các file mới thuộc phạm vi review. Nếu chỉ xem Git diff mà bỏ qua staged hoặc untracked, reviewer có thể bỏ sót một phần thay đổi.

### 4.2. Không giả định mọi thay đổi đều do task hiện tại

Working tree có thể chứa chỉnh sửa của người dùng hoặc công việc khác. Hãy đối chiếu với trạng thái ban đầu và phạm vi task. **Không xóa, reset hoặc ghi đè thay đổi chưa rõ chủ sở hữu** chỉ vì chúng không nằm trong dự kiến của diff hiện tại. Hỏi tác giả hoặc chủ sở hữu trước khi kết luận cách xử lý.

## 5. Phân nhóm file để tìm thay đổi ngoài mục tiêu

| Nhóm file | Lý do thường hợp lệ | Câu hỏi cần hỏi |
| --- | --- | --- |
| Production code | Di chuyển policy, đổi caller, thêm adapter | Có thay đổi behavior ngoài mục tiêu không? |
| Unit tests | Bảo vệ policy và các nhánh | Test có assert kết quả hay chỉ mock tương tác? |
| Contract/integration tests | Bảo vệ API và side effect | Có kiểm tra đúng consumer contract không? |
| Documentation | Cập nhật cách dùng hoặc decision record | Nội dung có phản ánh implementation thật không? |
| Configuration | Wiring dependency, lint hoặc test setup | Có thay đổi runtime behavior không? |
| Lockfile | Dependency thay đổi có chủ đích | Package nào đổi và vì sao? |
| Migration/schema | Thay đổi dữ liệu được yêu cầu | Có thật sự nằm trong scope và có rollback/forward plan? |
| Generated code | Sinh từ schema hoặc generator | Nguồn và phiên bản generator có đổi không? |
| Snapshot/fixture | Kết quả quan sát thay đổi | Có thay đổi hợp lệ hay chỉ cập nhật snapshot để làm test xanh? |
| Build output | Artifact được repository yêu cầu lưu | Có cần commit theo quy ước dự án không? |

Không có nhóm file nào tự động là đúng hoặc sai. Điều quan trọng là **mỗi thay đổi có nguồn gốc và lý do có thể kiểm tra**.

## 6. Nhận diện các dấu hiệu ngoài mục tiêu

Những dấu hiệu cần dừng lại và hỏi thêm:

- Một file không liên quan tới capability đang refactor bị sửa.
- API response, error code hoặc event name đổi dù change brief yêu cầu giữ nguyên.
- Công thức, rounding, đơn vị tiền hoặc thứ tự validation đổi.
- Có thêm dependency production mà không giải thích.
- Có migration hoặc thay đổi config không được nêu trong kế hoạch.
- Nhiều file được format lại toàn bộ khiến logic diff khó đọc.
- Snapshot được cập nhật hàng loạt mà không có giải thích behavior.
- Test bị xóa, bỏ assertion hoặc nới điều kiện chỉ để pass.
- Có catch block mới nuốt exception hoặc thay lỗi cụ thể bằng lỗi chung.
- Có quyền truy cập, tenant filter hoặc authorization check bị bỏ.
- Side effect được chuyển vị trí, đổi thứ tự hoặc phát nhiều lần.
- Có code dead, TODO hoặc abstraction mới không phục vụ mục tiêu.

Một dấu hiệu không phải bằng chứng kết luận. Ví dụ, lockfile có thể đổi vì dependency test cần thiết; nhưng phải xem dependency đó có thực sự cần và có tác động runtime hay không.

## 7. Ví dụ: refactor policy phí hủy

Giả sử hệ thống có ba adapter:

- Customer API trả field **cancellationFeeVnd**.
- Support API trả field **fee**.
- Partner API trả field **feeVnd**.

Các adapter cùng dùng quy tắc: phí hủy được tính theo số giờ trước khi giao. Quy tắc hiện tại được xác nhận là:

| Thời gian còn lại | Phí hủy |
| --- | ---: |
| Từ 48 giờ trở lên | 0% |
| Từ 24 đến dưới 48 giờ | 5% |
| Dưới 24 giờ | 10% |

Tiền được làm tròn **lên** tới VND nguyên. Các adapter có DTO khác nhau nhưng cùng semantics của phí. Mục tiêu là chuyển công thức vào một policy nội bộ, giữ nguyên DTO, error code, event và persistence.

Ví dụ giả định số tiền đầu vào là số nguyên VND không âm và nằm trong miền số nguyên an toàn của JavaScript; rate basis points nằm trong khoảng từ 0 đến 10.000. Đoạn code dùng BigInt nên runtime và cấu hình TypeScript cần hỗ trợ ES2020 trở lên.

### 7.1. Trước refactor

~~~ts
type CancellationInput = Readonly<{
  paidAmountVnd: number;
  hoursBeforeDispatch: number;
}>;

function calculateFeeInCustomerApi(
  input: CancellationInput
): number {
  const rateBps = input.hoursBeforeDispatch >= 48
    ? 0
    : input.hoursBeforeDispatch >= 24 ? 500 : 1_000;

  return Number(
    (BigInt(input.paidAmountVnd) * BigInt(rateBps) + 9_999n)
    / 10_000n
  );
}
~~~

Support và Partner có công thức tương đương nhưng nằm trong các adapter khác. Bài toán là một dạng **Duplicate Code**: cùng một quyết định nghiệp vụ có nhiều nguồn thực thi.

### 7.2. Sau refactor đúng mục tiêu

~~~ts
export function calculateCancellationFeeVnd(
  input: CancellationInput
): number {
  const rateBps = input.hoursBeforeDispatch >= 48
    ? 0
    : input.hoursBeforeDispatch >= 24 ? 500 : 1_000;

  const fee = (
    BigInt(input.paidAmountVnd) * BigInt(rateBps) + 9_999n
  ) / 10_000n;

  return Number(fee);
}
~~~

Các adapter gọi policy mới rồi ánh xạ kết quả sang DTO riêng:

~~~ts
const feeVnd = calculateCancellationFeeVnd(input);

return {
  orderId: order.id,
  cancellationFeeVnd: feeVnd,
};
~~~

Adapter Support có thể tiếp tục trả **fee**, Partner tiếp tục trả **feeVnd**. Policy nội bộ có một nguồn thực thi; consumer contract vẫn được bảo toàn.

## 8. Đọc hunk để phát hiện thay đổi hành vi

Giả sử diff có các thay đổi sau:

~~~diff
- const feeVnd = Math.ceil(amountVnd * rateBps / 10_000);
+ const feeVnd = Math.floor(amountVnd * rateBps / 10_000);
~~~

Đây là thay đổi rounding, không chỉ là di chuyển code. Với số tiền không chia hết, kết quả có thể giảm một VND. Nếu mục tiêu là behavior-preserving refactor, thay đổi này nằm ngoài mục tiêu và phải được sửa hoặc tách thành yêu cầu nghiệp vụ riêng.

Một hunk khác:

~~~diff
- return { orderId, cancellationFeeVnd: feeVnd };
+ return { orderId, feeVnd };
~~~

Tên field response đã đổi. Dù test nội bộ có thể cập nhật theo tên mới, consumer cũ có thể bị phá. Đây là contract change và cần có quyết định versioning/migration rõ ràng.

Một hunk khác:

~~~diff
- await repository.save(cancellation);
- await eventBus.publish(cancellationCompleted);
+ await eventBus.publish(cancellationCompleted);
+ await repository.save(cancellation);
~~~

Thứ tự side effect đã đổi. Nếu publish thành công nhưng save thất bại, consumer có thể nhận sự kiện về một cancellation chưa được lưu. Đây là thay đổi semantics vận hành, cần được phân tích ngay cả khi output cuối của hàm giống nhau.

## 9. So sánh trước và sau theo behavior matrix

Thay vì chỉ hỏi “test có xanh không?”, hãy lập bảng các behavior cần giữ:

| Behavior | Trước refactor | Sau refactor cần xác nhận |
| --- | --- | --- |
| Ngưỡng 48 giờ | Phí 0% | Vẫn 0% tại đúng 48 giờ |
| Ngưỡng 24 giờ | Phí 5% | Vẫn 5% tại đúng 24 giờ |
| Dưới 24 giờ | Phí 10% | Vẫn 10% |
| Rounding | Làm tròn lên VND | Không đổi |
| Input amount | VND nguyên không âm | Validation không đổi |
| Customer response | **cancellationFeeVnd** | Field và kiểu dữ liệu không đổi |
| Support response | **fee** | Field và kiểu dữ liệu không đổi |
| Partner response | **feeVnd** | Field và kiểu dữ liệu không đổi |
| Error contract | Các error code đã công bố | Không đổi nếu không có mục tiêu khác |
| Event | Tên, payload, thời điểm phát | Không đổi |
| Persistence | Lưu trạng thái trước khi publish theo flow hiện tại | Không đổi thứ tự/transaction semantics |

Behavior matrix chuyển mục tiêu trừu tượng thành các câu hỏi có thể kiểm tra. Nó đặc biệt hữu ích khi refactor nhiều adapter, vì mỗi adapter có thể có hợp đồng khác nhau dù dùng chung policy.

## 10. Đối chiếu thay đổi với hợp đồng

Hợp đồng không chỉ là kiểu TypeScript. Hãy kiểm tra các lớp sau:

| Hợp đồng | Ví dụ | Dấu hiệu ngoài mục tiêu |
| --- | --- | --- |
| HTTP route | Method, path, status | Route hoặc status code đổi |
| Request DTO | Field, optional/null, default | Field bị xóa hoặc đổi semantics |
| Response DTO | Tên, kiểu, format | Field rename hoặc đổi đơn vị |
| Error contract | Error code, type, mapping | Lỗi cụ thể thành lỗi chung |
| Event | Name, schema, version | Đổi tên hoặc bỏ field |
| Database | Column, constraint, index | Migration không được dự kiến |
| Authorization | Tenant, actor, permission | Bỏ check hoặc đổi scope |
| Timing/order | Thứ tự ghi, publish, callback | Side effect xảy ra sớm/muộn |
| Idempotency | Key và hành vi retry | Retry tạo tác dụng phụ lặp |
| CLI/file export | Flag, column, format | Consumer script bị phá |

Nếu hợp đồng phải thay đổi, hãy phân loại đó là **contract change**. Đừng để nó lọt qua dưới tên “refactor nội bộ”.

## 11. Kiểm tra test diff, không chỉ test result

Test có thể bị thay đổi theo nhiều cách:

- Test mới bổ sung behavior chưa được bảo vệ.
- Assertion cũ được chuyển sang helper nhưng vẫn kiểm tra cùng điều.
- Fixture thay đổi vì cấu trúc domain được refactor.
- Snapshot thay đổi vì output được chủ động thay.
- Assertion bị xóa hoặc nới lỏng.
- Test bị skip hoặc timeout tăng để né failure.
- Mock được cấu hình để trả đúng kết quả mong muốn mà không kiểm tra implementation.

### 11.1. Dấu hiệu test bị làm yếu

~~~diff
- expect(result.cancellationFeeVnd).toBe(5000);
+ expect(result).toBeDefined();
~~~

Assertion mới không bảo vệ giá trị phí. Test có thể xanh ngay cả khi policy trả sai số tiền.

~~~diff
- expect(publish).toHaveBeenCalledTimes(1);
+ // event assertion removed
~~~

Nếu event là một phần contract, bỏ assertion làm giảm mức bảo vệ. Có thể thay bằng integration/contract test phù hợp, nhưng cần chỉ ra test mới ở đâu.

### 11.2. Kiểm tra test có phản ánh quy tắc không

- Có case đúng tại ngưỡng và sát hai phía không?
- Có case tiền lẻ/rounding không?
- Có case lỗi và input không hợp lệ không?
- Có kiểm tra DTO từng adapter không?
- Có kiểm tra event và thứ tự side effect không?
- Có kiểm tra retry/idempotency nếu flow yêu cầu không?
- Có test nào bị xóa mà không có thay thế tương đương?

Test xanh chỉ có ý nghĩa khi assertion còn đủ mạnh và test đúng contract.

## 12. Tách thay đổi ngoài mục tiêu thành công việc riêng

Trong diff review, một thay đổi ngoài mục tiêu có thể là cải tiến tốt. Ví dụ, tác giả phát hiện API Partner dùng tên field không nhất quán và muốn chuẩn hóa. Đây có thể là việc hợp lý, nhưng không nên trộn vào refactor giữ behavior nếu chưa có consumer migration.

Phân loại:

| Loại phát hiện | Hành động |
| --- | --- |
| Lỗi do refactor vô tình làm đổi behavior | Sửa trong cùng thay đổi |
| Chỉnh sửa không liên quan, không cần thiết | Loại khỏi diff theo thỏa thuận với owner |
| Cải tiến hợp lệ nhưng ngoài mục tiêu | Tách PR/task riêng |
| Thay đổi contract cần thiết để đạt mục tiêu | Cập nhật scope, versioning và acceptance criteria |
| Generated file thay đổi do nguồn đã đổi | Xác minh generator và nguồn, giữ artifact nếu quy trình yêu cầu |
| Thay đổi không rõ nguồn gốc | Dừng kết luận, hỏi tác giả/owner |

Không tự động revert mọi file ngoài danh sách ban đầu. Một test, adapter hoặc tài liệu có thể là phần cần thiết để bảo vệ refactor. Hãy yêu cầu **lý do và liên kết với mục tiêu**.

## 13. Phân biệt thay đổi hỗ trợ hợp lệ với scope creep

Một số thay đổi phụ trợ thường cần thiết:

- Thêm test cho behavior trước khi chuyển code.
- Thêm test double hoặc dependency wiring.
- Cập nhật import/export sau khi move function.
- Cập nhật documentation mô tả module boundary mới.
- Cập nhật generated client nếu schema nguồn đã thay đổi theo scope.
- Thêm architecture test để chặn import vào private module.

Một số thay đổi thường cần tách:

- Đổi tên API công khai không cần cho việc di chuyển policy.
- Thay mức phí hoặc quy tắc rounding.
- Đổi database schema để “tiện tay” trong lúc refactor.
- Nâng framework hoặc thay package lớn không liên quan.
- Format toàn repository khi chỉ một module cần sửa.
- Xóa behavior cũ chưa có quyết định từ owner.

**Tiêu chí:** nếu bỏ thay đổi đó, refactor có còn đạt mục tiêu và giữ hợp đồng không? Nếu có, thay đổi đó có thể là scope creep. Nếu không, giải thích dependency và kiểm tra rủi ro của nó.

## 14. Công cụ Git hữu ích khi review

### 14.1. Xem thay đổi theo file và hunk

~~~bash
git diff --name-status
git diff --stat
git diff --unified=40
git diff --word-diff
git diff -- path/to/file.ts
~~~

- **unified=40** hiển thị nhiều ngữ cảnh quanh hunk để thấy điều kiện và caller lân cận.
- **word-diff** giúp nhận ra đổi tên field, literal hoặc biểu thức ngắn.
- Giới hạn theo path giúp tập trung, nhưng sau đó vẫn cần kiểm tra toàn bộ danh sách file.

### 14.2. So sánh staged và unstaged

~~~bash
git diff
git diff --cached
git status --short --untracked-files=all
~~~

Đọc cả hai trạng thái để biết chính xác nội dung sẽ được commit và các chỉnh sửa còn lại. Nếu có file untracked, mở file để review; nó không xuất hiện trong diff cho đến khi được stage.

### 14.3. So sánh với base đúng

Khi review branch, xác định base commit mà branch được tạo từ hoặc commit đích của pull request. Ví dụ:

~~~bash
git diff BASE...HEAD --stat
git diff BASE...HEAD
~~~

Thay BASE bằng commit hoặc ref thực tế của nhánh đích. Dấu ba chấm so sánh merge base với HEAD; cách so sánh khác có thể cho phạm vi khác. Không dùng một ref giả định nếu repository chưa xác định base.

### 14.4. Các cờ cần dùng thận trọng

- **ignore-all-space** có thể giúp đọc logic khi có format-only diff, nhưng không dùng nó làm review cuối vì whitespace có thể quan trọng trong YAML, Python, shell hoặc text format.
- **find-renames** giúp nhận diện file move/rename, nhưng vẫn phải đọc nội dung đã đổi.
- **binary** hữu ích khi cần tạo patch có binary, không làm binary diff dễ hiểu hơn.
- **check** kiểm tra một số lỗi whitespace; nó không xác nhận behavior.

## 15. Đọc thay đổi generated file, lockfile và snapshot

Các file sinh tự động có thể rất lớn. Không nên bỏ qua hoàn toàn chỉ vì khó đọc:

1. Xác định file nguồn và lệnh/generator tạo artifact.
2. Kiểm tra phiên bản generator và dependency liên quan.
3. Xem thay đổi ở source schema/config trước.
4. Xác nhận artifact tương ứng với source và có cần commit theo quy ước repository.
5. Kiểm tra có file generated ngoài module bị thay đổi không.
6. Với lockfile, xem package nào được thêm/xóa/nâng cấp và dependency đó có liên quan.
7. Với snapshot, xác minh output mới bằng behavior/contract, không chỉ chấp nhận snapshot update.

Một generated file đổi mà source không đổi có thể do version tool, môi trường hoặc file bị sửa tay. Cần tìm nguyên nhân trước khi chấp nhận.

## 16. Quy trình review từng bước

1. **Đọc mục tiêu và acceptance criteria.** Ghi behavior cần giữ và behavior được phép đổi.
2. **Chụp trạng thái phạm vi.** Xem status, staged, unstaged và untracked.
3. **Đọc danh sách file.** Nhóm theo production, tests, contracts, config, generated artifacts và docs.
4. **Đọc diff tổng thể.** Tìm file hoặc hunk bất ngờ trước khi đi sâu.
5. **Lần theo luồng gọi.** Kiểm tra caller, owner, adapter và consumer bị ảnh hưởng.
6. **Đối chiếu behavior matrix.** Kiểm tra boundary, error, rounding, ordering, state và side effect.
7. **Đối chiếu contract.** API, event, schema, CLI và authorization.
8. **Review test diff.** Tìm assertion mới, assertion bị xóa, snapshot và test bị skip.
9. **Kiểm tra file phụ trợ.** Lockfile, migration, generated code, config và formatting.
10. **Chạy hoặc đọc bằng chứng kiểm thử phù hợp.** Phân biệt test đã chạy, test được thêm và test chưa được chạy.
11. **Phân loại phát hiện.** Lỗi cần sửa, thay đổi ngoài mục tiêu, cải tiến tách riêng hoặc thay đổi được giải thích.
12. **Đưa ra nhận xét có vị trí và tác động.** Chỉ rõ hunk, behavior bị ảnh hưởng và cách xác minh.

### 16.1. Review theo thứ tự rủi ro

Nếu diff lớn, ưu tiên đọc:

- Authentication, authorization và tenant isolation.
- Tiền, rounding, currency và trạng thái giao dịch.
- Database write, migration và event publishing.
- Error handling, retry và idempotency.
- Public API và consumer contract.
- Các nhánh nghiệp vụ và thay đổi test.

Sau đó xem phần formatting, rename, docs và generated files. Thứ tự này giúp phát hiện sớm thay đổi có hậu quả lớn.

## 17. Viết nhận xét review có thể hành động

Một nhận xét hữu ích gồm:

1. **Vị trí:** file và đoạn/hunk cụ thể.
2. **Quan sát:** dòng code đã thay đổi điều gì.
3. **Tác động:** behavior hoặc contract nào có thể bị phá.
4. **Liên hệ mục tiêu:** vì sao nó ngoài mục tiêu hoặc cần thêm quyết định.
5. **Yêu cầu:** sửa, bổ sung test, giải thích hoặc tách thay đổi.

Ví dụ:

~~~text
Trong adapter Partner, response field feeVnd đã bị đổi thành
cancellationFeeVnd. Change brief yêu cầu giữ nguyên contract Partner.
Consumer hiện tại có thể không đọc được response mới. Vui lòng giữ
field feeVnd trong adapter hoặc tách việc version hóa contract thành
một thay đổi riêng có consumer migration và contract test.
~~~

Tránh nhận xét chung như “diff này có vẻ quá rộng” mà không chỉ ra file, behavior hoặc bằng chứng. Cũng tránh áp đặt giải pháp nếu có nhiều cách bảo vệ cùng một contract; nêu yêu cầu và để tác giả chọn cách phù hợp.

### 17.1. Phân loại mức độ

| Mức | Khi dùng | Ví dụ |
| --- | --- | --- |
| **Blocker** | Có nguy cơ nghiêm trọng hoặc phá contract chính | Bỏ tenant authorization, làm sai tiền |
| **Must fix** | Thay đổi ngoài scope hoặc regression đã xác minh | Đổi response field trong refactor giữ API |
| **Should fix** | Thiếu bằng chứng/test cho behavior quan trọng | Không test ngưỡng rounding |
| **Question** | Chưa đủ thông tin để kết luận | File config thay đổi chưa có lý do |
| **Suggestion** | Cải thiện không bắt buộc, có thể tách riêng | Đổi tên helper cho rõ hơn |

Quy ước mức độ cần nhất quán trong nhóm. Đừng dùng Blocker cho mọi ý kiến phong cách.

## 18. Tình huống luyện tập

### Tình huống A — Rounding thay đổi

Mục tiêu là di chuyển công thức phí sang một policy. Diff đổi Math.ceil thành Math.floor; tất cả test hiện có vẫn xanh.

**Câu hỏi:** Đây có phải thay đổi ngoài mục tiêu?

**Gợi ý:** Có, nếu rounding cũ là behavior đã xác nhận và scope yêu cầu giữ nguyên. Bổ sung test cho số tiền không chia hết; giữ rounding cũ hoặc mở yêu cầu nghiệp vụ riêng.

### Tình huống B — DTO bị đổi tên

Một adapter đổi field response từ fee sang feeVnd vì tên mới nhất quán hơn.

**Câu hỏi:** Có thể chấp nhận vì type nội bộ vẫn compile?

**Gợi ý:** Không thể suy ra từ compile. Consumer ngoài có thể phụ thuộc JSON field. Giữ contract cũ hoặc version hóa có kế hoạch migration và contract tests.

### Tình huống C — Lockfile thay đổi

Một refactor policy thêm test helper, nhưng lockfile nâng cấp một package production và nhiều dependency bắc cầu.

**Câu hỏi:** Cần kiểm tra gì?

**Gợi ý:** Xem dependency nào đổi, vì sao, package helper có thực sự cần không, version có ảnh hưởng runtime và có thể dùng dependency hiện tại không. Không revert mù quáng nếu package thay đổi là prerequisite hợp lệ.

### Tình huống D — Snapshot bị cập nhật hàng loạt

Sau refactor, 40 snapshot đổi vì thứ tự field JSON và một số error message.

**Câu hỏi:** Có thể cập nhật tất cả snapshot để làm test xanh?

**Gợi ý:** Phân biệt thứ tự serialization không quan trọng với error message/contract có ý nghĩa. Đọc diff snapshot, kiểm tra API contract và chỉ cập nhật phần thay đổi đã được chấp thuận.

### Tình huống E — Test bị xóa

Một test cũ bị xóa vì nó test private helper; không có test mới tương đương.

**Câu hỏi:** Có nhất thiết phải giữ test private helper?

**Gợi ý:** Không nhất thiết. Nhưng behavior mà test bảo vệ phải được kiểm tra ở policy/public boundary mới. Yêu cầu chỉ ra test thay thế và case được bảo vệ.

### Tình huống F — Generated client thay đổi

Một file generated client đổi hàng trăm dòng, trong khi schema nguồn không đổi.

**Câu hỏi:** Cần điều tra gì?

**Gợi ý:** Kiểm tra phiên bản generator, cấu hình, môi trường và nguồn schema. Nếu chỉ do version tool, xác định có nằm trong scope không; không chấp nhận artifact không giải thích.

### Tình huống G — Event publish chuyển lên trước save

Refactor đổi thứ tự publish event và lưu cancellation record. Test chỉ assert hàm trả status CANCELLED.

**Câu hỏi:** Thiếu bằng chứng nào?

**Gợi ý:** Cần kiểm tra persistence/event ordering, failure path và outbox/transaction contract. Output cuối không chứng minh side effect an toàn.

### Tình huống H — File ngoài module bị format

Một formatter chạy ở root làm thay đổi 80 file không liên quan.

**Câu hỏi:** Có nên để nguyên vì formatting không đổi behavior?

**Gợi ý:** Đánh giá quy ước repo và khả năng review. Nếu formatting không cần cho mục tiêu và che khuất logic diff, đề nghị tách thành commit/PR riêng hoặc hoàn nguyên phần ngoài scope sau khi xác minh quyền sở hữu.

## 19. Checklist rà soát thay đổi ngoài mục tiêu

1. **Mục tiêu:** Có change brief và acceptance criteria rõ không?
2. **Behavior:** Hành vi nào phải giữ? Hành vi nào được phép thay đổi?
3. **File inventory:** Đã xem modified, added, deleted, renamed, staged, unstaged và untracked chưa?
4. **Hunk rationale:** Mỗi thay đổi có lý do liên quan trực tiếp tới mục tiêu không?
5. **Callers:** Đã lần theo caller, consumer, job và integration bên ngoài chưa?
6. **Contracts:** Route, DTO, event, error, schema, CLI và authorization có đổi không?
7. **Data:** Đơn vị, rounding, nullability, default, migration và persistence có đổi không?
8. **Side effects:** Thứ tự save/publish, retry, idempotency và transaction có giữ nguyên không?
9. **Tests:** Có test mới đúng behavior? Assertion nào bị xóa, nới lỏng hoặc skip?
10. **Artifacts:** Lockfile, generated code, snapshot, config và build output có nguồn gốc rõ không?
11. **Scope creep:** Có cải tiến nào nên tách thành task riêng?
12. **Evidence:** Test nào đã chạy, test nào chỉ được thêm, test nào còn thiếu?
13. **Review comments:** Nhận xét có vị trí, tác động và yêu cầu cụ thể không?
14. **Ownership:** Có chỉnh sửa nào chưa rõ chủ sở hữu cần xác minh trước khi thay đổi?
15. **Final diff:** Sau khi xử lý feedback, đã review lại diff cuối cùng và working tree chưa?

## Ghi nhớ

- **Diff review phải bắt đầu từ mục tiêu và hợp đồng cần giữ**, không chỉ từ danh sách file hoặc số dòng.
- **Một thay đổi ngoài mục tiêu có thể làm sai rounding, error, DTO, event, authorization, thứ tự side effect hoặc dữ liệu**, dù test hiện tại vẫn xanh.
- **Xem staged, unstaged và untracked**, phân nhóm file và lần theo consumer; không xóa chỉnh sửa chưa rõ chủ sở hữu.
- **Phân loại phát hiện** thành lỗi cần sửa, contract change cần quyết định, cải tiến nên tách riêng hoặc thay đổi phụ trợ có lý do.
- **Đối chiếu behavior matrix, test diff và bằng chứng vận hành** để xác nhận refactor giữ đúng hành vi và không âm thầm mở rộng phạm vi.
