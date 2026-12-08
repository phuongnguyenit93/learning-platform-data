# Ưu tiên dấu hiệu theo tác động tới công việc đang thực hiện

Trong một sprint, nhóm đang triển khai chức năng hoàn tiền. Khi lần theo luồng xử lý, lập trình viên phát hiện một method dài hơn 150 dòng, một quy tắc kiểm tra điều kiện hoàn tiền được sao chép ở ba nơi, một service vừa truy vấn dữ liệu vừa gọi cổng thanh toán, và bộ test phải dựng cả ứng dụng chỉ để kiểm tra một nhánh nhỏ. Tất cả đều đáng xem xét, nhưng nhóm không thể refactor toàn bộ cùng lúc mà vẫn giữ tiến độ và kiểm soát rủi ro.

Điều cần quyết định là **dấu hiệu nào đang ảnh hưởng trực tiếp tới công việc hiện tại và cần được xử lý trước**. Một Long Method đang chặn việc thêm nhánh hoàn tiền có thể cần tách ngay. Một Large Class ở module báo cáo ít thay đổi có thể chờ. Một Duplicate Code trong quy tắc tính số tiền hoàn có thể cần ưu tiên cao nếu hai bản sao đã cho kết quả khác nhau. Một smell chưa gây ảnh hưởng có thể chỉ cần ghi nhận và theo dõi.

Bài học này thuộc chương **Ưu tiên và nợ kỹ thuật** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Trọng tâm bài này là **xếp thứ tự xử lý dựa trên tác động tới công việc đang thực hiện, chi phí trì hoãn và bằng chứng**, không dựa vào tên smell hoặc một chỉ số đơn lẻ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt việc nhận diện code smell với quyết định ưu tiên xử lý smell.
2. Đánh giá một dấu hiệu theo tác động tới tính năng, lỗi người dùng, khả năng kiểm thử, tốc độ thay đổi và rủi ro triển khai.
3. Dùng ngữ cảnh công việc đang làm để xác định smell nào đang cản trở luồng thay đổi.
4. Ước lượng chi phí trì hoãn và “lãi” mà nợ kỹ thuật tiếp tục tạo ra.
5. Cân nhắc mức độ chắc chắn của bằng chứng, phạm vi ảnh hưởng và chi phí refactor.
6. Chọn giữa xử lý ngay, giảm thiểu rủi ro tạm thời, lên lịch hoặc theo dõi.
7. Giới hạn phạm vi refactoring để tránh biến một thay đổi nhỏ thành đợt dọn dẹp không kiểm soát.
8. Trình bày quyết định ưu tiên bằng dữ kiện, tác động và điều kiện xem xét lại.

## 2. Code smell là tín hiệu, không phải thứ hạng ưu tiên

Code smell gợi ý rằng cấu trúc code có thể làm tăng chi phí thay đổi hoặc nguy cơ lỗi. Nó không tự nói:

- Người dùng đang bị ảnh hưởng hay chưa.
- Tính năng hiện tại có bị chặn hay không.
- Một lỗi có khả năng xảy ra trong luồng đang sửa hay chỉ là giả thuyết.
- Việc refactor có thể làm thay đổi hành vi không mong muốn hay không.
- Có đáng ngắt công việc hiện tại để sửa ngay hay không.

Một Long Method ở đường xử lý thanh toán có thể nguy hiểm hơn một Large Class trong công cụ nội bộ ít thay đổi. Nhưng nếu method dài đã được bao phủ tốt, không liên quan tới tính năng đang làm và refactor có nguy cơ lớn, việc trì hoãn có thể hợp lý.

### 2.1. Bốn câu hỏi trước khi xếp ưu tiên

1. **Có tác động gì?** Người dùng, dữ liệu, độ tin cậy, bảo mật, vận hành hoặc tốc độ phát triển bị ảnh hưởng thế nào?
2. **Tác động xuất hiện ở đâu?** Nó có nằm trên luồng công việc hiện tại, luồng thường dùng hay chỉ ở một nhánh hiếm?
3. **Có bằng chứng gì?** Test, lỗi production, lịch sử sửa đổi, chênh lệch kết quả hoặc số liệu nào xác nhận?
4. **Làm gì với nó lúc này?** Sửa ngay, khoanh vùng, lên lịch hay theo dõi?

### 2.2. Không xếp hạng theo tên smell

Không có quy tắc rằng:

- Long Method luôn phải xử lý trước Large Class.
- Duplicate Code luôn nghiêm trọng hơn Feature Envy.
- Shotgun Surgery luôn cần refactor ngay.
- Một class có nhiều dòng nhất phải được ưu tiên cao nhất.

Một Duplicate Code nhỏ nhưng nằm trong công thức tính hoàn tiền có thể tạo sai lệch tiền thật. Một method rất dài nhưng chỉ dùng để xuất báo cáo một lần mỗi quý có thể ít khẩn cấp hơn. **Ngữ cảnh và hậu quả mới quyết định thứ tự.**

## 3. Xác định công việc đang thực hiện

Ưu tiên phải gắn với một mục tiêu cụ thể, chẳng hạn:

- Thêm luồng hoàn tiền một phần.
- Sửa lỗi không thể hủy đơn đã thanh toán.
- Thay nhà cung cấp vận chuyển.
- Cải thiện thời gian phản hồi trang lịch sử giao dịch.
- Nâng phiên bản framework hoặc database.

Với mỗi mục tiêu, ghi rõ:

| Câu hỏi | Ví dụ trong chức năng hoàn tiền |
| --- | --- |
| Hành vi nào sắp thay đổi? | Tính số tiền được hoàn |
| Module nào sẽ sửa? | RefundService, BillingAdapter |
| Quy tắc nào có thể bị ảnh hưởng? | Số tiền đã capture, phí không hoàn, refund trước đó |
| Test nào đang bảo vệ? | Unit test refund policy, integration test payment provider |
| Ranh giới nào đang cản trở? | RefundService chứa cả validation, truy vấn và gọi provider |
| Điều gì có thể xảy ra nếu không xử lý? | Bản sao công thức không đồng nhất hoặc lỗi khó định vị |

Nếu không biết công việc hiện tại thay đổi hành vi nào, rất dễ ưu tiên một smell chỉ vì nó dễ nhìn thấy hoặc dễ refactor.

## 4. Một khung đánh giá có thể dùng trong review

Đánh giá mỗi dấu hiệu theo sáu chiều. Không cần biến tất cả thành một điểm số chính xác; mục tiêu là làm rõ lý do và so sánh các ứng viên.

| Chiều đánh giá | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Tác động** | Nếu lỗi xảy ra, hậu quả là gì? | Sai tiền, mất dữ liệu, gián đoạn, trải nghiệm kém |
| **Mức phơi nhiễm** | Bao nhiêu người dùng/luồng bị ảnh hưởng và thường xuyên đến đâu? | Traffic, tần suất use case, số tenant |
| **Liên quan công việc** | Smell có nằm trên đường code đang thay đổi không? | Diff dự kiến, call graph, test liên quan |
| **Chi phí trì hoãn** | Mỗi lần tiếp tục trì hoãn làm phát sinh bao nhiêu công sức/rủi ro? | Rework, conflict, bug, thời gian review |
| **Độ tin cậy bằng chứng** | Ta biết chắc vấn đề tồn tại đến đâu? | Test fail, incident, history, metric, chỉ là nghi ngờ |
| **Chi phí và rủi ro sửa** | Refactor cần bao nhiêu phạm vi và có thể gây regression gì? | Số consumer, migration, test coverage, rollback |

### 4.1. Tác động không chỉ là số lỗi

Một smell có thể ảnh hưởng tới:

- **Tính đúng:** tính sai tiền, sai trạng thái hoặc sai quyền.
- **Tính sẵn sàng:** làm một luồng thường dùng dễ lỗi khi dependency thay đổi.
- **Bảo mật và riêng tư:** dữ liệu nhạy cảm bị đọc hoặc ghi qua ranh giới không phù hợp.
- **Khả năng kiểm chứng:** test không thể xác minh một invariant quan trọng.
- **Tốc độ thay đổi:** mỗi yêu cầu mới buộc sửa nhiều module hoặc nhiều bản sao.
- **Khả năng vận hành:** lỗi khó quan sát, khó khôi phục hoặc khó xác định owner.

Không nên coi tất cả tác động có cùng mức độ. Sai lệch thanh toán hoặc mất dữ liệu thường nghiêm trọng hơn một test chậm vài giây; nhưng test chậm kéo dài có thể tích lũy thành chi phí đáng kể nếu nó cản mọi lần phản hồi của nhóm.

### 4.2. Mức phơi nhiễm giúp phân biệt rủi ro

Một lỗi có thể rất nghiêm trọng nhưng chỉ ảnh hưởng một thao tác hiếm và có kiểm soát. Một lỗi ít nghiêm trọng hơn có thể xảy ra trên mọi request. Hãy xem cả hậu quả và khả năng người dùng gặp phải, không dùng một trong hai chiều riêng lẻ.

### 4.3. Liên quan công việc hiện tại có thể làm thay đổi thứ tự

Một smell có tác động trung bình nhưng nằm đúng đoạn code nhóm đang sửa có thể được xử lý với chi phí thấp ngay lúc này. Cùng smell đó ở module khác, không liên quan tới công việc, có thể cần một đợt thay đổi riêng và kiểm thử rộng hơn.

## 5. Phân loại hành động: xử lý ngay, giảm thiểu, lên lịch, theo dõi

Thay vì chỉ gắn nhãn P1/P2, hãy chọn một hành động có ý nghĩa:

| Hành động | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| **Xử lý ngay** | Đang gây lỗi nghiêm trọng, chặn công việc hoặc làm tăng rủi ro không chấp nhận được | Hai nhánh tính refund cho kết quả khác nhau |
| **Giảm thiểu tạm thời** | Rủi ro cần được kiểm soát ngay nhưng refactor đầy đủ chưa an toàn hoặc quá rộng | Thêm characterization test, khóa một đường ghi sai |
| **Lên lịch** | Có tác động lặp lại và bằng chứng đủ rõ, nhưng chưa chặn mục tiêu hiện tại | Tách Large Class thường xuyên đổi theo hai nhóm policy |
| **Theo dõi** | Tác động thấp, bằng chứng yếu hoặc chưa xuất hiện trong luồng thay đổi | Một helper dài nhưng ít thay đổi, có test ổn định |

### 5.1. Xử lý ngay không đồng nghĩa refactor lớn

Nếu một bản sao quy tắc hoàn tiền gây sai lệch, bước đầu có thể:

1. Xác nhận đúng policy bằng test.
2. Sửa đường tính đang tạo sai kết quả.
3. Thêm assertion để ngăn hai nhánh lệch nhau.
4. Ghi nhận phần hợp nhất module để lên lịch nếu cần.

Đôi khi việc nhỏ nhất giảm rủi ro nhanh hơn một đợt kiến trúc lớn.

### 5.2. Giảm thiểu không phải che vấn đề

Một workaround chỉ có giá trị khi có:

- Người chịu trách nhiệm.
- Phạm vi áp dụng.
- Điều kiện hết hạn hoặc xem xét lại.
- Test/metric chứng minh nó đang kiểm soát rủi ro.
- Kế hoạch loại bỏ nếu workaround không còn cần thiết.

Không để feature flag hoặc duplicate guard tạm thời trở thành giải pháp vĩnh viễn mà không ai biết.

## 6. Nợ kỹ thuật và “lãi” của việc trì hoãn

Nợ kỹ thuật là chi phí tương lai phát sinh từ lựa chọn thiết kế hoặc triển khai làm tăng công sức thay đổi, rủi ro hoặc vận hành. Một code smell có thể là một phần của nợ kỹ thuật, nhưng không phải mọi smell đều tạo ra khoản nợ đáng ưu tiên.

Có thể hình dung:

- **Principal (gốc nợ):** công sức cần để cải thiện cấu trúc hoặc loại bỏ workaround.
- **Interest (lãi):** phần công sức/rủi ro phải trả mỗi lần tiếp tục phát triển trên cấu trúc đó.

Ví dụ một quy tắc eligibility bị sao chép ở ba module. Gốc nợ là công sức gom quy tắc và chuyển consumer. Lãi nợ là mỗi lần đổi điều kiện phải cập nhật ba nơi, viết thêm test, review khác biệt và xử lý lỗi do một nơi bị quên.

### 6.1. Nợ có lãi cao

- Một thay đổi nhỏ thường xuyên đụng nhiều module.
- Các bản sao đã bắt đầu cho kết quả khác nhau.
- Test không thể cô lập quy tắc nên sửa một chỗ phải chạy suite rất rộng.
- Lỗi production lặp lại do cùng một ranh giới không rõ.
- Mỗi release cần phối hợp nhiều nhóm chỉ để thay đổi một policy.

### 6.2. Nợ có lãi thấp hoặc chưa được chứng minh

- Code cũ nhưng ổn định và ít thay đổi.
- Một method dài nhưng có một trách nhiệm rõ và test tốt.
- Một abstraction không đẹp nhưng chưa gây chi phí thay đổi quan sát được.
- Một module ít được dùng, không nằm trên roadmap và có đường thay thế an toàn.

Không nên dùng “cũ” hoặc “khó nhìn” làm đại diện cho lãi nợ. Hãy tìm chi phí đã trả trong công việc thực tế.

## 7. Ví dụ: chọn smell nào khi đang triển khai hoàn tiền

Nhóm đang thêm hoàn tiền một phần. Trong lúc khám phá, phát hiện bốn vấn đề:

| Dấu hiệu | Quan sát ban đầu |
| --- | --- |
| **Long Method** trong RefundService | Method vừa kiểm tra quyền, tính số tiền, gọi provider, cập nhật trạng thái và phát event |
| **Duplicate Code** | Công thức số tiền có thể hoàn xuất hiện trong RefundService và AdminRefundController |
| **Feature Envy** | RefundService đọc sâu payment attempts để tự suy ra trạng thái thanh toán |
| **Test setup friction** | Unit test cho phép tính phải dựng cả database và provider fake |

Không nên xử lý cả bốn bằng một đợt refactor lớn. Hãy hỏi từng vấn đề ảnh hưởng tới tính năng đang làm ra sao.

### 7.1. Duplicate Code có thể là ưu tiên đầu tiên

Nếu hai bản sao tính số tiền hoàn khác nhau, rủi ro trực tiếp là hoàn vượt số tiền đã thu hoặc từ chối một khoản hợp lệ. Nó ảnh hưởng đến tiền thật và nằm đúng luồng đang thay đổi. Có thể cần xác minh policy rồi gom vào một domain function trước khi thêm hoàn tiền một phần.

### 7.2. Long Method có thể được xử lý trong phạm vi use case

Nếu method đang trộn validation, tính toán và I/O khiến nhóm không thể thêm nhánh partial refund an toàn, hãy tách policy thuần và các bước điều phối vừa đủ. Không cần chuyển toàn bộ RefundService sang kiến trúc mới.

### 7.3. Feature Envy cần xác minh ownership

RefundService đọc sâu PaymentAttempt để suy ra tổng tiền đã capture. Có thể quy tắc thuộc Payment aggregate, hoặc Billing công bố một query model. Nếu không có bằng chứng rõ, hãy tìm owner và test invariant trước khi Move Method.

### 7.4. Test setup friction có thể là đòn bẩy

Tách phép tính refund thuần giúp viết test nhanh cho nhiều tổ hợp amount/currency/previous refunds. Nó có thể hỗ trợ cả hai việc trên, nhưng chỉ ưu tiên nếu test hiện tại đang cản khả năng xác minh policy.

### 7.5. Ví dụ: sửa bản sao quan trọng với phạm vi nhỏ

Hai caller dưới đây đang tính số tiền có thể hoàn theo hai cách khác nhau:

~~~ts
type PaymentSnapshot = Readonly<{
  capturedCents: number;
  refundedCents: number;
  nonRefundableFeeCents: number;
}>;

function refundFromCustomerApi(payment: PaymentSnapshot): number {
  return Math.max(0, payment.capturedCents - payment.refundedCents);
}

function refundFromAdminTool(payment: PaymentSnapshot): number {
  return Math.max(
    0,
    payment.capturedCents -
      payment.refundedCents -
      payment.nonRefundableFeeCents
  );
}
~~~

Nếu cả hai endpoint phải tuân theo cùng một chính sách, đây là bản sao đã lệch và có thể gây hoàn vượt mức. Sau khi owner nghiệp vụ xác nhận phí không hoàn phải được trừ ở cả hai luồng, có thể gom phần tính toán:

~~~ts
type RefundableAmountInput = Readonly<{
  capturedCents: number;
  refundedCents: number;
  nonRefundableFeeCents: number;
}>;

function calculateRefundableCents(input: RefundableAmountInput): number {
  const values = [
    input.capturedCents,
    input.refundedCents,
    input.nonRefundableFeeCents
  ];
  if (values.some(value => !Number.isSafeInteger(value) || value < 0)) {
    throw new Error("INVALID_REFUND_AMOUNT_INPUT");
  }
  if (input.refundedCents > input.capturedCents) {
    throw new Error("REFUNDED_EXCEEDS_CAPTURED");
  }
  return Math.max(
    0,
    input.capturedCents -
      input.refundedCents -
      input.nonRefundableFeeCents
  );
}
~~~

Test nhỏ bảo vệ chính sách:

~~~ts
import assert from "node:assert/strict";

assert.equal(
  calculateRefundableCents({
    capturedCents: 10_000,
    refundedCents: 2_000,
    nonRefundableFeeCents: 500
  }),
  7_500
);
assert.throws(
  () => calculateRefundableCents({
    capturedCents: 10_000,
    refundedCents: 11_000,
    nonRefundableFeeCents: 0
  }),
  /REFUNDED_EXCEEDS_CAPTURED/
);
~~~

Đây là ví dụ về **phạm vi refactor nhỏ có tác động cao**: sửa một policy dùng chung, thêm test biên và chuyển hai caller. Nếu hai luồng thực sự có chính sách phí khác nhau, không được ép chúng dùng cùng hàm; khi đó cần đặt tên và kiểm thử riêng cho từng policy.

## 8. Ma trận ưu tiên minh họa

Bảng sau dùng đánh giá định tính cho ví dụ hoàn tiền:

| Ứng viên | Tác động | Liên quan công việc | Bằng chứng | Chi phí sửa | Hành động |
| --- | --- | --- | --- | --- | --- |
| Duplicate Code ở refund amount | Cao: có nguy cơ sai tiền | Trực tiếp | Hai nhánh có logic lệch | Thấp–vừa | Xử lý ngay |
| Long Method trong RefundService | Vừa–cao: khó thêm nhánh và test | Trực tiếp | Method nhiều trách nhiệm, test khó | Vừa | Tách phần cần cho use case |
| Feature Envy với PaymentAttempt | Chưa rõ owner | Trực tiếp | Thấy đọc sâu nhưng chưa xác nhận invariant | Vừa–cao | Điều tra, rồi quyết định |
| Test setup friction | Vừa: phản hồi chậm | Trực tiếp | Fixture dựng nhiều dependency không dùng | Thấp–vừa | Tách pure policy nếu hỗ trợ test |

Ma trận này không phải quy tắc cố định. Nếu Feature Envy đang làm lộ dữ liệu thanh toán nhạy cảm, tác động có thể tăng mạnh. Nếu Duplicate Code thực chất là hai policy có version khác nhau, việc gom lại có thể gây sai hành vi. **Cập nhật thứ tự khi có bằng chứng mới.**

## 9. Một cách chấm điểm nhẹ khi cần so sánh nhiều ứng viên

Với backlog lớn, nhóm có thể dùng thang thấp/vừa/cao cho bốn chiều:

1. **Impact:** hậu quả nếu vấn đề gây lỗi.
2. **Exposure:** tần suất hoặc phạm vi luồng bị ảnh hưởng.
3. **Change pressure:** mức độ công việc hiện tại và roadmap chạm vào vùng code.
4. **Confidence:** mức chắc chắn của bằng chứng.

Sau đó đặt cạnh **cost/risk to fix** để quyết định hành động. Không nhất thiết nhân các điểm thành một con số. Nếu tổ chức cần công thức, có thể dùng một score nội bộ để sắp xếp sơ bộ, nhưng phải giữ phần giải thích và review bằng con người.

### 9.1. Ví dụ bảng đánh giá

| Vấn đề | Impact | Exposure | Change pressure | Confidence | Fix cost/risk |
| --- | --- | --- | --- | --- | --- |
| Refund duplicate calculation | Cao | Vừa | Cao | Cao | Thấp |
| Reporting Large Class | Thấp | Thấp | Thấp | Vừa | Cao |
| Payment state Feature Envy | Cao | Vừa | Cao | Thấp–vừa | Vừa–cao |
| Search test setup chậm | Thấp–vừa | Cao với developer | Vừa | Cao | Vừa |

Refund duplicate calculation nổi bật vì tác động cao, liên quan trực tiếp, bằng chứng rõ và chi phí sửa thấp. Feature Envy có tác động tiềm năng cao nhưng cần xác minh owner trước khi thay cấu trúc. Test setup có thể được cải thiện nếu nó cản tốc độ feedback của nhóm; reporting class chưa có lý do để ngắt công việc hiện tại.

### 9.2. Tránh độ chính xác giả

Một bảng ghi 8.4/10 không có nghĩa rủi ro được đo chính xác hơn bảng cao/vừa/thấp. Nếu điểm số đến từ ý kiến chủ quan, hãy ghi rõ giả định và độ tin cậy. Mục tiêu là giúp thảo luận minh bạch, không tạo một con số có vẻ khoa học để thay thế phán đoán.

## 10. Chi phí trì hoãn và cost of delay

Cost of delay là tác động của việc chờ xử lý một vấn đề hoặc chờ hoàn thành một thay đổi. Với code smell, nó có thể bao gồm:

- Mỗi lần thêm điều kiện mới phải sửa nhiều nơi.
- Review kéo dài vì reviewer phải so sánh các bản sao.
- Test mất nhiều thời gian nên feedback chậm.
- Lỗi hồi quy có xác suất cao hơn.
- Release phải phối hợp nhiều module hoặc nhóm.
- Một workaround làm tăng chi phí vận hành hoặc hỗ trợ.

### 10.1. Hỏi “nếu đợi thêm một sprint thì điều gì xảy ra?”

Nếu câu trả lời là “không có công việc nào chạm vào vùng này, rủi ro không đổi và chưa có người dùng bị ảnh hưởng”, có thể theo dõi. Nếu câu trả lời là “tính năng hoàn tiền sắp mở rộng, ba nhánh sẽ phải sửa cùng công thức và test hiện tại không thể phát hiện sai lệch”, chi phí trì hoãn tăng.

### 10.2. Roadmap làm thay đổi giá trị của refactor

Một abstraction tổng quát có thể chưa đáng xây khi chỉ có một implementation. Nhưng nếu roadmap xác nhận sắp thêm nhiều provider, một seam nhỏ để thay adapter có thể giảm chi phí lặp lại. Ngược lại, không xây plugin framework cho một khả năng “có thể cần trong tương lai” nếu chưa có bằng chứng.

### 10.3. Không nhầm cost of delay với áp lực deadline

Deadline quan trọng nhưng không phải bằng chứng duy nhất. Một refactor lớn sát ngày release có thể tăng rủi ro. Đôi khi hành động tốt hơn là thêm test/guard để giảm thiểu, giao tính năng đúng hạn, rồi lên lịch refactor sau release.

## 11. Chi phí và rủi ro của việc sửa

Một smell tác động cao vẫn có thể cần chia nhỏ nếu refactor có phạm vi lớn:

- Nhiều consumer phụ thuộc public API.
- Thiếu characterization test.
- Schema hoặc dữ liệu lịch sử cần migration.
- Có nhiều side effect và transaction.
- Module được deploy độc lập.
- Một thay đổi có thể ảnh hưởng tương thích ngược.

### 11.1. Chọn thay đổi nhỏ có thể đảo ngược

Ví dụ khi hai công thức refund đang lệch:

1. Viết test mô tả các trường hợp hợp lệ.
2. Chọn policy chính thức cùng owner nghiệp vụ.
3. Tạo function tính refund thuần.
4. Chuyển một caller trước.
5. Chạy test và so sánh kết quả.
6. Chuyển caller còn lại rồi xóa bản sao.

Mỗi bước có thể review và rollback dễ hơn một đợt thay đổi nhiều module cùng lúc.

### 11.2. Refactor có thể làm tăng rủi ro ngắn hạn

Extract Class, đổi public interface hoặc chuyển transaction boundary có thể làm thay đổi behavior nếu không có test. Đừng đánh giá refactor chỉ theo lợi ích dài hạn; hãy tính cả rủi ro trong release hiện tại và khả năng quan sát khi triển khai.

## 12. Khi nào sửa ngay trong cùng PR?

Có thể xử lý smell trong cùng PR nếu:

- Nó nằm trực tiếp trên đường code đang thay đổi.
- Phạm vi nhỏ và có thể mô tả bằng một mục tiêu rõ.
- Test hiện có đủ hoặc có thể bổ sung characterization test nhanh.
- Refactor làm logic mới dễ hiểu và giảm nguy cơ lỗi.
- Không tạo thay đổi API/schema ngoài phạm vi.

Ví dụ: khi thêm hoàn tiền một phần, tách hàm calculateRefundableAmount vì công thức đó đang bị sao chép ngay trong hai nhánh của tính năng.

### 12.1. Không đưa cleanup không liên quan vào cùng PR

Nếu cùng lúc đổi naming toàn module, di chuyển package, thay framework test và refactor mọi service, reviewer khó phân biệt thay đổi hành vi nào gắn với tính năng. Tách thành PR nhỏ hoặc ghi backlog nếu cleanup không cần thiết để hoàn thành mục tiêu hiện tại.

### 12.2. Giữ PR theo một câu chuyện thay đổi

Một PR có thể chứa refactor hỗ trợ feature, nhưng reviewer cần hiểu:

- Vấn đề nào cản feature?
- Refactor nào tạo seam cần thiết?
- Test nào chứng minh behavior trước/sau?
- Phần nào là thay đổi nghiệp vụ và phần nào chỉ thay cấu trúc?

## 13. Khi nào giảm thiểu trước rồi lên lịch refactor?

Chọn containment nếu rủi ro hiện tại cần được chặn nhưng refactor đầy đủ chưa đủ an toàn:

- Thêm regression test cho một đường lỗi.
- Thêm guard hoặc validation ở boundary.
- Tắt một nhánh có rủi ro bằng feature flag.
- Chuyển tạm một caller sang implementation đúng.
- Thêm logging/metric để phát hiện sai lệch.
- Giới hạn quyền ghi vào bảng hoặc endpoint.

Containment phải có owner và thời điểm review. Nếu không, workaround sẽ trở thành một phần của nợ kỹ thuật mới.

### 13.1. Ví dụ

RefundService có Long Method và thiếu test. Release hoàn tiền sắp tới. Thay vì tách cả module ngay:

1. Thêm test cho số tiền tối đa có thể hoàn.
2. Thêm kiểm tra idempotency key ở boundary.
3. Tạm giới hạn refund một phần theo policy đã được xác nhận.
4. Ghi nhận refactor tách provider interaction khỏi calculation trong backlog có owner.

Đây là cách kiểm soát rủi ro trong khi bảo toàn mục tiêu release, không phải lý do bỏ quên refactor.

## 14. Khi nào lên lịch riêng?

Một smell nên có backlog item riêng khi:

- Có bằng chứng tác động lặp lại nhưng không chặn công việc hiện tại.
- Phạm vi refactor cần nhiều consumer hoặc phối hợp nhiều nhóm.
- Cần test/migration riêng.
- Lợi ích dài hạn rõ nhưng không đủ lý do để chen vào PR hiện tại.
- Có thời điểm roadmap cụ thể khiến việc sửa trở nên hiệu quả hơn.

Backlog item tốt không chỉ ghi “refactor Large Class”. Nó nên mô tả:

- Vùng code và owner.
- Hành vi hoặc thay đổi đang bị ảnh hưởng.
- Bằng chứng và ví dụ cụ thể.
- Rủi ro nếu tiếp tục trì hoãn.
- Kết quả mong muốn có thể kiểm tra.
- Điều kiện để đóng item.

## 15. Khi nào chỉ theo dõi?

Theo dõi là một quyết định có chủ đích khi:

- Tác động thấp hoặc chưa thấy.
- Bằng chứng chỉ là cảm nhận từ một lần đọc.
- Module ít thay đổi và có test phù hợp.
- Chi phí refactor lớn hơn lợi ích có thể quan sát.
- Có kế hoạch thay thế module trong thời gian gần.

Ghi lại điều kiện làm thay đổi quyết định, ví dụ:

- Nếu module xuất hiện trong ba feature tiếp theo.
- Nếu có lỗi production liên quan đến bản sao logic.
- Nếu thời gian chạy test vượt ngưỡng nhóm đã thống nhất.
- Nếu một thay đổi schema buộc nhiều consumer sửa.

Không cần tạo ticket cho mọi code smell. Một danh sách dài các smell không có tác động và không có điều kiện xem xét lại có thể trở thành backlog nhiễu.

## 16. Bảo vệ WIP và giới hạn refactoring

WIP (work in progress) là công việc nhóm đang thực hiện nhưng chưa hoàn tất. Nếu mỗi lần phát hiện smell đều mở thêm một đợt refactor, nhóm có thể:

- Chuyển ngữ cảnh liên tục.
- Có nhiều PR dở dang.
- Tăng conflict và thời gian review.
- Làm chậm feature đang có giá trị.
- Không hoàn tất được thay đổi nào.

### 16.1. Một giới hạn thực tế

Trước khi mở rộng phạm vi, hãy hỏi:

1. Refactor này có cần để hoàn thành task hiện tại không?
2. Có thể xử lý bằng một thay đổi nhỏ hơn không?
3. Nếu tách PR, feature có thể tiếp tục an toàn không?
4. Có test/rollback đủ để kiểm soát rủi ro không?
5. Nhóm có WIP capacity cho công việc bổ sung không?

### 16.2. Boy scout rule có giới hạn

Cải thiện nhỏ vùng code đang chạm là hữu ích nếu thay đổi dễ hiểu, có test và không mở rộng rủi ro. “Để code tốt hơn khi rời đi” không có nghĩa phải refactor toàn bộ module trong mọi PR.

## 17. Đo lường tác động và hiệu quả sau refactor

Đừng chỉ đếm số class được tách hoặc số dòng giảm. Hãy đo thứ mà refactor muốn cải thiện.

| Chỉ số | Khi nào hữu ích | Cẩn trọng |
| --- | --- | --- |
| Số module phải sửa cho một policy change | Shotgun Surgery | Không tính file test/generated như logic cùng trách nhiệm |
| Số lần sửa lặp cùng quy tắc | Duplicate Code | Xác nhận các bản sao cùng semantics |
| Thời gian từ sửa đến test feedback | Testability | Phân biệt unit suite và integration suite |
| Thời gian review/merge | Change friction | Còn phụ thuộc kích thước PR và reviewer |
| Tần suất regression ở vùng code | Rủi ro hành vi | Cần phân loại nguyên nhân |
| Số lỗi/incident theo use case | Tác động người dùng | Không quy tất cả lỗi cho một smell |
| Fan-in/fan-out của module | Dependency breadth | Nhiều consumer không tự động là xấu |
| Thời gian xử lý một yêu cầu tương tự | Chi phí thay đổi | So sánh các thay đổi có phạm vi tương đương |
| Flaky rate và test setup time | Độ tin cậy feedback | Đừng chỉ tối ưu tốc độ mà giảm assertion |
| Tỷ lệ workaround còn tồn tại quá hạn | Nợ kỹ thuật tích lũy | Cần owner và review date |

### 17.1. Đo trước và sau cùng một loại công việc

Nếu trước refactor nhóm mất hai ngày để thêm một policy vì phải sửa ba module, sau refactor hãy theo dõi một thay đổi tương đương. Không so sánh một feature lớn trước refactor với một bugfix nhỏ sau refactor rồi kết luận cấu trúc mới nhanh hơn.

### 17.2. Metric không tự chứng minh nguyên nhân

Thời gian build tăng có thể do dependency mới, CI runner hoặc cache, không nhất thiết do Large Class. Regression có thể do requirement chưa rõ chứ không phải Duplicate Code. Kết hợp metric với review code, lịch sử thay đổi và test.

## 18. Liên hệ với các code smell phổ biến

| Smell | Khi nào ưu tiên tăng? | Khi nào có thể trì hoãn? |
| --- | --- | --- |
| **Long Method** | Method nằm trên luồng đang thay đổi, nhánh lỗi khó kiểm tra, bug thường xuyên | Method ổn định, trách nhiệm thống nhất, test tốt và ít được chạm |
| **Large Class** | Class có nhiều lý do thay đổi, constructor kéo nhiều dependency vào feature hiện tại | Class ít thay đổi hoặc đang được thay thế |
| **Duplicate Code** | Bản sao đã lệch, quy tắc tiền/quyền/thuế quan trọng, thay đổi hiện tại chạm nhiều bản sao | Các đoạn giống cú pháp nhưng semantics/version khác |
| **Feature Envy** | Module đọc sâu dữ liệu owner và tự quyết định invariant | Chưa xác định owner hoặc logic có chủ đích nằm ở application boundary |
| **Shotgun Surgery** | Một policy change buộc sửa nhiều nơi, dễ bỏ sót consumer | Các thay đổi nhiều file là cập nhật public contract hợp lý |
| **Data Class** | Nhiều consumer tự thao tác dữ liệu và làm sai invariant | DTO chỉ truyền dữ liệu qua boundary đúng mục đích |
| **Inappropriate Intimacy** | Module truy cập field/state nội bộ gây lỗi hoặc migration lan rộng | Shared contract nhỏ, ổn định và được kiểm soát |

## 19. Một quy trình ưu tiên trong refinement hoặc review

1. **Nêu mục tiêu công việc:** feature, bug hoặc thay đổi vận hành đang làm.
2. **Ghi các smell quan sát được:** vị trí, hành vi và consumer liên quan.
3. **Tách sự kiện khỏi suy đoán:** test fail, incident, diff history là bằng chứng; “class trông xấu” là giả thuyết.
4. **Ước lượng tác động và phơi nhiễm:** hậu quả và số luồng/người dùng có thể gặp.
5. **Đánh giá change pressure:** công việc hiện tại có chạm trực tiếp vùng code không?
6. **Ước lượng lãi nợ:** mỗi lần thay đổi phải trả thêm bao nhiêu công sức hoặc rủi ro?
7. **Xem chi phí refactor:** phạm vi, consumer, migration, test và rollback.
8. **Chọn hành động:** xử lý ngay, containment, schedule hoặc monitor.
9. **Giới hạn phạm vi:** chỉ làm phần hỗ trợ mục tiêu và kiểm soát rủi ro.
10. **Đặt điều kiện xem lại:** owner, thời điểm hoặc tín hiệu làm thay đổi ưu tiên.
11. **Đo kết quả:** kiểm tra behavior, test feedback, số điểm sửa và lỗi phát sinh.

## 20. Bài tập tình huống và gợi ý lời giải

### Bài 1. Một method dài trên đường thanh toán

Method PaymentService có 180 dòng và đang được sửa để thêm xác thực 3-D Secure. Test hiện không thể kiểm tra riêng nhánh xác thực.

**Gợi ý:** Ưu tiên điều tra cao vì method nằm trực tiếp trên luồng thanh toán và đang thay đổi. Viết characterization test cho behavior hiện tại, tách policy/adapter vừa đủ để test nhánh xác thực. Không cần refactor mọi method khác của PaymentService trong cùng PR.

### Bài 2. Large Class ít được dùng

ReportArchiveService có 900 dòng, nhưng chỉ chạy một lần mỗi tháng và dự kiến bị thay thế trong quý tới.

**Gợi ý:** Chưa có lý do sửa ngay chỉ vì số dòng lớn. Kiểm tra rủi ro hiện tại, lỗi và chi phí vận hành. Nếu module sắp bị loại bỏ, refactor lớn có thể không thu hồi được chi phí.

### Bài 3. Duplicate Code làm sai số tiền

Hai module tính số tiền hoàn; một nơi trừ phí, nơi kia không trừ. Ticket hiện tại thêm hoàn tiền một phần.

**Gợi ý:** Ưu tiên cao. Xác định policy chính thức với owner, viết test cho các trường hợp phí/refund trước đó, gom quy tắc có cùng semantics và chuyển từng caller.

### Bài 4. Feature Envy chưa rõ owner

RefundService đọc nhiều field của PaymentAttempt để quyết định có thể hoàn hay không. Chưa có tài liệu xác định Billing hay Orders sở hữu điều kiện này.

**Gợi ý:** Không Move Method ngay. Điều tra invariant và owner, xem lịch sử thay đổi và caller. Có thể tạo query contract trong lúc xác minh, nhưng không chuyển trách nhiệm chỉ dựa vào số field được đọc.

### Bài 5. Test chậm nhưng feature sắp release

Một unit test phải boot database container, mất 40 giây, nhưng release còn một ngày.

**Gợi ý:** Nếu test đang chặn feedback cho thay đổi hiện tại, có thể tách pure policy hoặc component test nhỏ trong phạm vi an toàn. Không thay toàn bộ test tích hợp bằng fake nếu cần chứng minh transaction. Lên lịch tối ưu suite sau release nếu rủi ro hiện tại chấp nhận được.

### Bài 6. Một PR sửa nhiều file

Thêm field currency vào API cần cập nhật DTO, mapper, client type, contract test và docs.

**Gợi ý:** Không gọi Shotgun Surgery chỉ vì nhiều file. Đây có thể là thay đổi contract hợp lý. Ưu tiên kiểm tra versioning và consumer compatibility.

### Bài 7. Workaround có thời hạn

Nhóm phát hiện một nhánh export có thể gửi duplicate event. Release cần ra hôm nay; refactor outbox consumer cần nhiều module.

**Gợi ý:** Containment có thể là thêm idempotency guard và metric, kèm test duplicate delivery. Ghi backlog refactor consumer với owner và ngày xem lại; không coi guard tạm là hoàn tất nợ.

### Bài 8. Một smell có bằng chứng yếu

Một developer cho rằng CustomerService là Large Class vì có 30 method, nhưng lịch sử cho thấy các method thay đổi cùng nhau và test ổn định.

**Gợi ý:** Chưa đủ bằng chứng. Xem xét lý do thay đổi, cohesion và dependency. Có thể class lớn về số method nhưng chưa có nhiều trách nhiệm độc lập.

### Bài 9. Nợ kỹ thuật có lãi cao

Một quy tắc quyền truy cập được sao chép ở năm endpoint. Mỗi lần thay policy, nhóm phải sửa nhiều nơi và đã có một lần bỏ sót.

**Gợi ý:** Ưu tiên cao vì rủi ro quyền và chi phí lặp. Xác định policy owner, tạo một điểm kiểm tra có contract, test các endpoint và chuyển từng consumer. Kiểm tra authorization tại server, không chỉ ẩn UI.

### Bài 10. Backlog có 40 smell

Nhóm có danh sách 40 code smell từ static analysis và muốn sửa theo thứ tự số dòng.

**Gợi ý:** Phân loại theo use case, impact, exposure, change pressure, bằng chứng và fix risk. Static analysis giúp tìm ứng viên, không tự xếp thứ tự. Chọn một số vấn đề có tác động thật, còn lại theo dõi hoặc gộp thành initiative có mục tiêu.

## 21. Checklist quyết định ưu tiên

Trước khi đưa một refactor vào công việc hiện tại, hãy hỏi:

1. Smell này có ảnh hưởng trực tiếp tới behavior đang thay đổi không?
2. Hậu quả nếu không sửa là gì: sai dữ liệu, lỗi người dùng, rủi ro bảo mật hay chỉ tăng công sức?
3. Luồng bị ảnh hưởng thường xuyên đến đâu và có bao nhiêu consumer?
4. Có bằng chứng từ test, incident, lịch sử PR, metric hoặc bản sao logic không?
5. Mỗi lần trì hoãn tạo thêm chi phí hoặc rủi ro nào?
6. Refactor nhỏ nhất có thể giảm rủi ro là gì?
7. Chi phí và rủi ro regression có tương xứng với lợi ích không?
8. Có thể containment trước và schedule phần cấu trúc sau không?
9. Nếu trì hoãn, owner và điều kiện xem xét lại đã rõ chưa?
10. Kết quả sau refactor sẽ được đo bằng behavior hoặc chỉ số nào?

## 22. Tổng kết

Không phải mọi code smell đều cần xử lý ngay. Ưu tiên phụ thuộc vào **tác động, mức phơi nhiễm, liên quan tới công việc hiện tại, chi phí trì hoãn, độ tin cậy bằng chứng và rủi ro khi sửa**. Một Duplicate Code trong công thức hoàn tiền có thể cần xử lý trước một Large Class ít thay đổi; một Long Method đang chặn tính năng mới có thể cần tách vừa đủ, trong khi một smell chưa có tác động có thể được theo dõi.

Hãy xem nợ kỹ thuật như một khoản chi phí có gốc và lãi: phần gốc là công sức refactor, phần lãi là chi phí/rủi ro phải trả mỗi lần tiếp tục thay đổi. Chọn hành động phù hợp — xử lý ngay, giảm thiểu, lên lịch hoặc theo dõi — và giới hạn phạm vi theo mục tiêu. Không dùng số dòng, tên smell hay điểm số giả chính xác để thay thế bằng chứng.

Một quyết định ưu tiên tốt giải thích được **vì sao vấn đề này cần xử lý lúc này, rủi ro nào sẽ giảm, phần nào được giữ ngoài phạm vi và điều kiện nào khiến nhóm xem xét lại**. Cách làm đó giúp cải thiện khả năng bảo trì mà vẫn bảo vệ tiến độ và độ an toàn của công việc đang thực hiện.
