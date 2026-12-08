# Kết hợp mức độ khó hiểu, tần suất thay đổi và hậu quả sai sót

Không phải mọi đoạn code có dấu hiệu xấu đều đáng refactor ngay. Một method dài trong công cụ nội bộ ít dùng có thể gây ít rủi ro hơn một đoạn tính phí ngắn nhưng được gọi hàng nghìn lần mỗi ngày và có thể tính sai số tiền. Ngược lại, một class rất dễ hiểu nhưng nằm trong luồng thanh toán quan trọng vẫn cần kiểm soát chặt.

Muốn ưu tiên đúng, hãy xem xét đồng thời ba chiều:

1. **Mức độ khó hiểu:** đội ngũ mất bao nhiêu công sức để hiểu hành vi, điều kiện và tác động của code?
2. **Tần suất thay đổi:** vùng code đó thường xuyên bị sửa vì yêu cầu thật đến mức nào?
3. **Hậu quả sai sót:** nếu code lỗi, ai bị ảnh hưởng, thiệt hại lớn đến đâu và có thể khôi phục không?

Ba chiều này chuyển cuộc thảo luận từ “file này trông xấu” sang **rủi ro và chi phí thay đổi có bằng chứng**. Điểm số hỗ trợ so sánh, nhưng không thay thế hiểu biết nghiệp vụ, đánh giá mức nghiêm trọng và quyết định kỹ thuật.

Bài học thuộc chương **Ưu tiên và nợ kỹ thuật** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng dẫn nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. Bài này giúp quyết định **nên xử lý smell nào trước, vì sao và cần bằng chứng gì**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao số dòng, độ phức tạp hoặc tuổi code không đủ để quyết định ưu tiên refactoring.
- Đánh giá mức độ khó hiểu bằng dấu hiệu có thể quan sát, thay vì cảm giác.
- Ước lượng tần suất thay đổi từ ticket, pull request, commit và change coupling.
- Đánh giá hậu quả sai sót theo phạm vi ảnh hưởng, thiệt hại, khả năng phát hiện và phục hồi.
- Phân biệt rủi ro nghiệp vụ với chi phí bảo trì và chi phí trì hoãn.
- Dùng thang điểm có định nghĩa, ma trận ưu tiên và ngưỡng xử lý khẩn cấp.
- Nhận diện khi điểm tổng hợp che giấu rủi ro nghiêm trọng.
- Ước lượng effort, độ bất định và chi phí cơ hội trước khi lập kế hoạch.
- Liên kết smell cụ thể với bằng chứng và kỹ thuật refactoring tương ứng.
- Theo dõi hiệu quả sau thay đổi bằng defect rate, change lead time, regression và test feedback.
- Quản lý nợ kỹ thuật có chủ đích, owner, lý do và điều kiện trả nợ rõ ràng.

## 2. Vì sao cần kết hợp cả ba chiều?

Hãy xem ba tình huống:

- Một hàm 150 dòng trong công cụ nội bộ ít thay đổi, dễ kiểm thử và nếu lỗi thì người vận hành có thể chạy lại.
- Một hàm 12 dòng tính tổng tiền thanh toán, được sửa liên tục do chính sách giá và có thể gây thu thiếu hoặc thu thừa.
- Một class lớn xử lý báo cáo năm, ít thay đổi nhưng có logic lưu trữ dữ liệu lịch sử không thể tái tạo.

Nếu chỉ xếp theo kích thước, hàm 150 dòng sẽ được ưu tiên. Nếu chỉ xếp theo churn, hàm tính tiền có thể đứng đầu. Nếu chỉ nhìn hậu quả, báo cáo lịch sử có thể đứng đầu. Kết hợp ba chiều giúp giải thích **điểm đau khi thay đổi, mức phơi nhiễm và hậu quả**.

### 2.1. Ba chiều trả lời ba câu hỏi khác nhau

| Chiều đánh giá | Câu hỏi | Bằng chứng gợi ý |
| --- | --- | --- |
| Khó hiểu (C) | Mất bao lâu để hiểu đúng và sửa an toàn? | Branches, hidden invariants, reviewer questions, onboarding time |
| Tần suất thay đổi (F) | Bao nhiêu lần vùng code thực sự thay đổi vì yêu cầu? | Tickets, PRs, commits đã phân loại, change coupling |
| Hậu quả sai sót (I) | Điều gì xảy ra nếu hành vi sai? | Customer impact, money/data loss, security, outage, compliance |

Không chiều nào thay thế chiều còn lại. Một đoạn code khó hiểu nhưng không bao giờ được gọi có thể là vấn đề ưu tiên thấp. Một đoạn code thay đổi liên tục nhưng rất dễ hiểu có thể cần test tốt hơn là refactor cấu trúc. Một đoạn code ít thay đổi nhưng có hậu quả nghiêm trọng vẫn cần kiểm soát.

### 2.2. Không đồng nhất code smell với mức ưu tiên

Code smell là **tín hiệu về cấu trúc có thể gây khó khăn**. Ưu tiên là quyết định phân bổ thời gian dựa trên tác động. Có smell không tự động đồng nghĩa phải sửa ngay; chưa thấy smell cũng không có nghĩa code không có rủi ro.

## 3. Đánh giá mức độ khó hiểu

Khó hiểu không chỉ là “nhiều dòng” hoặc “nhiều if”. Hãy xem một kỹ sư có thể trả lời nhanh và chính xác các câu hỏi sau hay không:

- Method này nhận input gì và trả output gì?
- Điều kiện nào làm hành vi thay đổi?
- Những invariant nào phải luôn đúng?
- Nó đọc hoặc ghi dữ liệu nào?
- Side effect nào xảy ra và theo thứ tự nào?
- Ai gọi nó, và ai phụ thuộc vào kết quả?
- Nếu thay đổi một quy tắc, test nào cần cập nhật?
- Có trạng thái hoặc trường hợp biên nào không được thể hiện rõ?

### 3.1. Dấu hiệu quan sát được

| Dấu hiệu | Tác động có thể có |
| --- | --- |
| Nhiều nhánh lồng nhau, nhiều mức trừu tượng | Khó theo dõi đường đi và điều kiện |
| Tên biến/method mơ hồ | Người đọc phải suy luận ý nghĩa |
| Nhiều boolean hoặc string flag | Caller dễ truyền nhầm mode |
| Nhiều trạng thái có thể mâu thuẫn | Khó biết tổ hợp nào hợp lệ |
| Dependency ẩn qua global hoặc singleton | Khó xác định nguồn dữ liệu và side effect |
| Nhiều class cùng chứa một policy | Khó biết nơi nào là nguồn có thẩm quyền |
| Test setup quá lớn | Contract hoặc trách nhiệm có thể quá rộng |
| Sửa nhỏ cần đọc nhiều module | Ownership hoặc boundary có thể không rõ |
| Reviewer thường hỏi lại cùng một quy tắc | Quy tắc chưa được diễn đạt rõ trong code/test |
| Bug cũ tái xuất hiện sau mỗi thay đổi | Invariant hoặc regression test có thể thiếu |

### 3.2. Thang khó hiểu từ 1 đến 5

| Điểm C | Mô tả | Ví dụ quan sát |
| ---: | --- | --- |
| **1 — Rõ** | Tên và cấu trúc thể hiện ý định; ít ngữ cảnh cần nhớ | Pure function nhỏ, input/output rõ |
| **2 — Khá rõ** | Có một vài điều kiện nhưng dễ lần theo | Một policy nhỏ, test tập trung |
| **3 — Trung bình** | Cần đọc caller hoặc nhiều test để hiểu đầy đủ | Một số nhánh và dependency cần tra cứu |
| **4 — Khó** | Nhiều invariant/side effect phân tán; thay đổi dễ bỏ sót | Nhiều flag, nhiều module cùng định nghĩa policy |
| **5 — Rất khó** | Ngay cả owner cũng khó dự đoán hành vi hoặc tác động | State mâu thuẫn, dependency ẩn, test không cô lập được |

Đây là thang tham khảo để đội ngũ thống nhất cách nói. Một điểm C không nên chỉ do một người tự chấm mà không có ví dụ cụ thể.

### 3.3. Dùng thời gian hiểu và sửa làm bằng chứng

Có thể ghi lại:

- Thời gian từ lúc nhận ticket đến khi người sửa giải thích được luồng chính.
- Số lần phải hỏi owner hoặc tìm tài liệu ngoài code.
- Số file/module phải đọc trước khi tìm được quy tắc.
- Số vòng review do hiểu sai behavior.
- Số lần thay đổi bị rollback hoặc phải sửa tiếp vì bỏ sót nhánh.

Các số này cần ngữ cảnh. Một ticket phức tạp có thể cần nhiều thời gian dù code dễ hiểu; không quy mọi thời gian điều tra cho code smell.

### 3.4. Không dùng cyclomatic complexity như điểm khó hiểu duy nhất

Cyclomatic complexity đếm số đường đi độc lập trong control flow theo một cách đo cụ thể. Nó có ích để tìm method cần test nhánh, nhưng không đo chất lượng tên, ý nghĩa nghiệp vụ, dependency ẩn, change coupling, khả năng hiểu của người mới hoặc hậu quả khi lỗi.

Một method có nhiều nhánh nhưng mỗi nhánh đặt tên rõ, test đầy đủ và cùng một policy có thể dễ hiểu hơn method ngắn có nhiều side effect ngầm.

## 4. Đánh giá tần suất thay đổi

Tần suất thay đổi cần được đo trên **lý do thay đổi**, không chỉ đếm commit.

Một file có 30 commit trong tháng có thể vì:

- Một feature lớn được chia thành nhiều commit nhỏ.
- Rename hoặc formatting.
- Generated code được cập nhật.
- Một policy nghiệp vụ thay đổi liên tục.
- Bug lặp lại vì behavior khó hiểu.
- Nhiều nhóm phải sửa cùng file cho những mục tiêu khác nhau.

Chỉ những thay đổi thật sự liên quan đến policy và trách nhiệm mới giúp hiểu change pressure. Raw commit count có thể gây hiểu lầm.

### 4.1. Nguồn bằng chứng

- Ticket/issue đã hoàn thành.
- Pull request và phần review discussion.
- Commit history và diff thực tế.
- Hotfix, rollback và incident.
- Change coupling: những file thường cùng đổi trong một ticket.
- Số consumer và owner phải phối hợp.
- Lịch release và yêu cầu thay đổi dự kiến.

### 4.2. Phân loại nguyên nhân

| Nhóm thay đổi | Ví dụ | Ý nghĩa khi chấm F |
| --- | --- | --- |
| Policy nghiệp vụ | Thuế suất, điều kiện hoàn tiền | Thay đổi thực sự ở domain rule |
| Workflow | Thứ tự xác nhận, hoàn tất, hủy | Có thể là trục thay đổi riêng |
| Integration | Provider đổi API, timeout behavior | Adapter có change pressure |
| Data/schema | Thêm cột, migration, mapping | Persistence boundary thay đổi |
| Presentation | Đổi mẫu PDF, locale, text | Renderer/template thay đổi |
| Refactor-only | Rename, tách method, format | Không nhất thiết là yêu cầu nghiệp vụ |
| Generated/vendor | Tạo lại file hoặc cập nhật dependency | Không phản ánh trực tiếp change pressure của logic |

### 4.3. Thang tần suất từ 1 đến 5

Chọn một cửa sổ quan sát phù hợp với chu kỳ sản phẩm, ví dụ 6 hoặc 12 tháng. Dùng cùng cửa sổ khi so sánh các ứng viên.

| Điểm F | Mô tả tương đối | Ví dụ |
| ---: | --- | --- |
| **1 — Hiếm** | Gần như không có thay đổi có ý nghĩa trong cửa sổ | Một thay đổi nhỏ trong năm |
| **2 — Thỉnh thoảng** | Thay đổi theo một số đợt hoặc release | Vài lần trong năm |
| **3 — Đều đặn** | Có thay đổi theo tháng hoặc mỗi chu kỳ tính năng | Nhiều ticket trong quý |
| **4 — Thường xuyên** | Hầu như mỗi sprint hoặc mỗi tuần có thay đổi | Nhiều PR liên quan |
| **5 — Liên tục** | Thay đổi gần như mỗi tuần/ngày và nhiều lý do | Hotspot nghiệp vụ có churn cao |

Đây là ví dụ định tính, không phải ngưỡng chuẩn cho mọi tổ chức. Một đội có release hàng ngày và một đội release theo quý không nên dùng cùng ngưỡng commit.

### 4.4. Chuẩn hóa trước khi so sánh

- Dùng cùng khoảng thời gian quan sát.
- Loại commit generated, vendor và formatting nếu không phản ánh logic.
- Phân loại thay đổi theo ticket/reason.
- Tính theo số lần thay đổi có ý nghĩa, không chỉ số commit.
- Ghi nhận số tuần/module thực sự hoạt động nếu dự án mới hoặc có thời gian đóng băng.
- Tách số lần đổi một file khỏi số lần một policy bị thay đổi trên nhiều file.

### 4.5. Change coupling có thể quan trọng hơn churn đơn lẻ

Nếu mỗi lần đổi policy thuế đều phải sửa CheckoutService, InvoiceRenderer và ReportExporter, đây có thể là dấu hiệu Duplicate Code hoặc Shotgun Surgery. Nếu một class thường đổi vì thuế, PDF và email, có thể là Divergent Change.

Một module có churn cao nhưng chỉ điều phối một workflow ổn định có thể vẫn hợp lý. Cần đọc diff và ticket để biết thay đổi có cùng một trách nhiệm hay không.

## 5. Đánh giá hậu quả sai sót

Hậu quả là câu hỏi: **nếu behavior sai, ai bị ảnh hưởng và điều gì không thể dễ dàng phục hồi?**

Đừng chỉ hỏi “bug này có thường xảy ra không?”. Hãy đánh giá cả thiệt hại khi xảy ra.

### 5.1. Các loại hậu quả

- **Tài chính:** thu thiếu, thu thừa, hoàn tiền sai, mất doanh thu.
- **Dữ liệu:** mất, trùng, hỏng hoặc ghi đè dữ liệu không thể tái tạo.
- **Bảo mật/quyền riêng tư:** lộ dữ liệu, truy cập sai tenant, bỏ qua authorization.
- **Vận hành:** downtime, queue backlog, không thể xử lý đơn.
- **Khách hàng:** giao sai, thông báo sai, trải nghiệm không thể khôi phục.
- **Pháp lý/tuân thủ:** vi phạm thời hạn lưu trữ, audit hoặc quy định.
- **An toàn:** lỗi có thể gây nguy hiểm trong lĩnh vực có tác động vật lý.

### 5.2. Thang hậu quả từ 1 đến 5

| Điểm I | Mô tả | Ví dụ |
| ---: | --- | --- |
| **1 — Rất thấp** | Tác động nội bộ, dễ sửa, không mất dữ liệu | Lệch nhãn trên trang quản trị |
| **2 — Thấp** | Một nhóm nhỏ bị ảnh hưởng, có workaround dễ | Báo cáo phụ hiển thị chậm |
| **3 — Trung bình** | Một nhóm khách hàng hoặc workflow bị gián đoạn | Một số đơn cần xử lý thủ công |
| **4 — Cao** | Thiệt hại tài chính/dữ liệu đáng kể hoặc outage rộng | Tính tiền sai cho nhiều đơn |
| **5 — Nghiêm trọng** | Rủi ro bảo mật, an toàn, pháp lý hoặc mất dữ liệu khó phục hồi | Lộ dữ liệu nhạy cảm hoặc phá hủy dữ liệu nguồn |

Điểm I phản ánh **mức thiệt hại nếu sai**, không phải xác suất lỗi. Xác suất và mức phơi nhiễm cần được xem xét riêng khi cần đánh giá rủi ro tổng thể.

### 5.3. Đánh giá khả năng phát hiện và phục hồi

Hai lỗi có hậu quả tương tự có thể khác nhau đáng kể:

- Một lỗi được phát hiện trong test trước deploy.
- Một lỗi chỉ phát hiện sau khi khách bị tính phí.
- Một lỗi có thể rollback dễ.
- Một lỗi ghi đè dữ liệu không có backup hoặc audit trail.

Hãy ghi riêng khả năng phát hiện trước khi ảnh hưởng người dùng, phạm vi ảnh hưởng (blast radius), khả năng rollback/compensation, khả năng khôi phục dữ liệu, thời gian phát hiện và khôi phục, cùng audit/log phục vụ điều tra. Không nhất thiết nhồi tất cả vào một điểm; cột riêng giúp quyết định rõ hơn.

## 6. Chấm điểm hỗ trợ ưu tiên

Một cách đơn giản để so sánh ứng viên là chấm ba chiều từ 1 đến 5:

\[
\text{Priority Signal} = C \times F \times I
\]

Trong đó C là mức khó hiểu, F là tần suất thay đổi có ý nghĩa và I là hậu quả sai sót.

Điểm nằm trong khoảng 1 đến 125. Đây là **tín hiệu sắp xếp tương đối**, không phải xác suất lỗi, tiền thiệt hại hoặc cam kết rằng điểm 100 nguy hiểm gấp đôi điểm 50.

### 6.1. Ví dụ so sánh

| Ứng viên | C | F | I | C × F × I |
| --- | ---: | ---: | ---: | ---: |
| TaxCalculator | 4 | 5 | 5 | **100** |
| OrderCancellation | 3 | 4 | 5 | **60** |
| AdminCsvExport | 5 | 1 | 2 | **10** |
| NotificationTemplate | 2 | 4 | 2 | **16** |
| HistoricalLedgerImport | 3 | 1 | 5 | **15** |

TaxCalculator có điểm cao vì khó hiểu, thay đổi liên tục và sai sót có hậu quả lớn. AdminCsvExport rất khó hiểu nhưng hiếm thay đổi và hậu quả thấp. HistoricalLedgerImport ít thay đổi nhưng có hậu quả cao nếu hỏng dữ liệu lịch sử; không nên bỏ qua chỉ vì điểm tích nhỏ.

### 6.2. Giới hạn của phép nhân

Phép nhân có thể làm điểm của một chiều thấp kéo tổng điểm xuống. Điều đó hữu ích khi tìm hotspot có cả ba vấn đề, nhưng có thể che giấu rủi ro nghiêm trọng:

- Một luồng hiếm chạy nhưng có thể làm lộ dữ liệu.
- Một migration chỉ chạy một lần nhưng có thể phá hủy dữ liệu.
- Một bộ tính tiền ít đổi nhưng sai sót gây thiệt hại lớn.
- Một logic an toàn/tuân thủ không được phép sai dù tần suất thay đổi thấp.

Vì vậy, **không dùng điểm tổng hợp để hạ thấp rủi ro nghiêm trọng**.

### 6.3. Dùng ngưỡng xử lý trước khi xếp hạng

Thiết lập điều kiện bắt buộc theo chính sách tổ chức, ví dụ:

- Có lỗ hổng bảo mật hoặc authorization bypass đã xác nhận: xử lý theo quy trình security.
- Có mất/hỏng dữ liệu không thể phục hồi: ưu tiên mitigation và kiểm soát dữ liệu ngay.
- Có sai số tiền hoặc vi phạm tuân thủ đang xảy ra: ưu tiên giảm thiệt hại trước refactor dài hạn.
- Có incident lặp lại trên critical path: bổ sung guardrail/test và owner trước khi nhận thêm feature rủi ro.

Ngưỡng này là quy tắc quản trị, không phải một con số C × F × I.

Ví dụ mã hóa tín hiệu để tránh mỗi người tính một kiểu:

~~~typescript
type RefactoringEvidence = Readonly<{
  comprehensibility: number;
  changeFrequency: number;
  failureImpact: number;
  criticalRisk: boolean;
}>;

type Priority =
  | Readonly<{ kind: "URGENT_REVIEW" }>
  | Readonly<{ kind: "RANKED"; score: number }>;

function priorityOf(evidence: RefactoringEvidence): Priority {
  const scores = [
    evidence.comprehensibility,
    evidence.changeFrequency,
    evidence.failureImpact
  ];

  if (scores.some(score => !Number.isInteger(score) || score < 1 || score > 5)) {
    throw new Error("Scores must be integers from 1 to 5");
  }

  if (evidence.criticalRisk) {
    return { kind: "URGENT_REVIEW" };
  }

  return {
    kind: "RANKED",
    score: evidence.comprehensibility *
      evidence.changeFrequency *
      evidence.failureImpact
  };
}
~~~

Đây chỉ là helper minh họa cách tách ngưỡng khẩn cấp khỏi điểm xếp hạng. Trong hệ thống thật, criticalRisk phải dựa trên tiêu chí đã được owner/security/risk function thống nhất, không phải boolean tùy ý do người chấm tự bật.

## 7. Ma trận ưu tiên ba chiều

Dùng ma trận để diễn giải kết quả, không chỉ nhìn tổng điểm:

| Khó hiểu | Tần suất thay đổi | Hậu quả | Hướng hành động |
| --- | --- | --- | --- |
| Cao | Cao | Cao | Ưu tiên refactor có kế hoạch và test bảo vệ trước thay đổi tiếp theo |
| Cao | Cao | Thấp | Tập trung giảm thời gian hiểu/sửa; chọn refactor nhỏ |
| Cao | Thấp | Cao | Tạo characterization tests, kiểm soát và tài liệu trước; cân nhắc refactor khi có thay đổi |
| Thấp | Cao | Cao | Xác minh test/guardrail, API và concurrency; không refactor cấu trúc nếu chưa có bằng chứng |
| Thấp | Cao | Thấp | Giữ code dễ hiểu, tự động hóa test; tránh overengineering |
| Cao | Thấp | Thấp | Backlog hoặc xử lý khi có dịp thay đổi |
| Thấp | Thấp | Cao | Giữ kiểm soát rủi ro, kiểm tra định kỳ và bảo vệ đường ít dùng |
| Thấp | Thấp | Thấp | Không cần ưu tiên refactor |

Một điểm quan trọng: **hậu quả cao có thể yêu cầu kiểm soát ngay dù chưa cần refactor**. Ví dụ, bổ sung validation, authorization, backup, audit hoặc alert có thể giảm rủi ro nhanh hơn một đợt tái cấu trúc.

~~~mermaid
flowchart TD
    A[Thu thập ticket, diff, test và incident] --> B[Chấm C: mức khó hiểu]
    B --> C[Chấm F: tần suất thay đổi]
    C --> D[Chấm I: hậu quả sai sót]
    D --> E{Có rủi ro nghiêm trọng?}
    E -->|Có| F[Mitigation / xử lý khẩn cấp]
    E -->|Không| G[Tính tín hiệu C x F x I]
    G --> H[Ước lượng effort và uncertainty]
    H --> I[Chọn refactor nhỏ theo nguyên nhân]
    F --> J[Đo lại và cập nhật backlog]
    I --> J
~~~

## 8. Thêm effort, độ bất định và chi phí cơ hội

Điểm rủi ro giúp xếp thứ tự điều tra, nhưng chưa nói công việc nào phù hợp với capacity hiện tại.

Hãy ước lượng riêng:

- **Effort:** thời gian và kỹ năng cần để thực hiện refactor/test/migration.
- **Uncertainty:** mức độ chưa hiểu behavior hoặc dependency.
- **Opportunity cost:** feature hoặc bug fix nào bị trì hoãn.
- **Coordination cost:** số owner/team cần phối hợp.
- **Migration risk:** khả năng phá API, dữ liệu, event hoặc compatibility.

Không nên đơn giản chia điểm rủi ro cho số ngày rồi chọn tỷ lệ cao nhất. Một thay đổi nhỏ nhưng ngăn lỗi nghiêm trọng có thể đáng làm trước; một refactor lớn cần được chia thành các bước an toàn.

### 8.1. Chia công việc thành lát nhỏ

Thay vì “refactor toàn bộ Billing”, tách:

1. Thêm test cho rounding và boundary.
2. Đưa calculation vào một policy có contract.
3. Chuyển một caller.
4. So sánh kết quả cũ/mới trên dữ liệu fixture.
5. Chuyển các caller còn lại.
6. Xóa logic cũ sau khi xác minh.

Mỗi lát cần có kết quả quan sát được và cách rollback phù hợp.

### 8.2. Ưu tiên mitigation khi chưa hiểu đủ

Nếu hậu quả cao nhưng code quá khó hiểu, refactor lớn ngay có thể tăng rủi ro. Trước tiên có thể thêm logging/audit an toàn, validation hoặc invariant check, backup/snapshot, giới hạn quyền hoặc phạm vi tác động, alert/manual review, hoặc tạm dừng một loại thay đổi nguy hiểm trong lúc điều tra.

Sau đó xây characterization tests và refactor từng phần. Mitigation không thay thế việc xử lý nguyên nhân, nhưng có thể giảm thiệt hại trong thời gian chờ.

## 9. Case study: ưu tiên refactor luồng tính thuế

Một hệ thống bán hàng có các dấu hiệu:

- TaxCalculator có nhiều nhánh theo quốc gia, loại hàng và thời điểm áp dụng.
- Logic làm tròn được copy trong invoice, checkout và batch import.
- Các thay đổi chính sách thuế xuất hiện gần như mỗi sprint.
- Một incident gần đây làm sai số tiền trên một nhóm đơn.
- Test hiện tại chỉ kiểm tra một vài happy path.

### 9.1. Bằng chứng ban đầu

| Chiều | Bằng chứng | Điểm |
| --- | --- | ---: |
| Khó hiểu | Điều kiện và rounding nằm ở nhiều module; reviewer phải tra tài liệu chính sách | 4 |
| Tần suất | Nhiều ticket chính sách trong cửa sổ quan sát | 5 |
| Hậu quả | Tính sai tiền ảnh hưởng khách hàng và đối soát | 5 |

Tín hiệu ưu tiên là 100/125. Điểm cao phù hợp với bằng chứng nhưng quyết định còn cần kiểm tra phạm vi dữ liệu, policy owner, lịch sử incident và test.

### 9.2. Hướng xử lý

- Xác định nơi sở hữu policy và phiên bản hiệu lực.
- Tạo characterization tests từ các case đã được xác nhận.
- Tạo bộ test rounding, boundary, exemption và jurisdiction.
- Đưa calculation vào một policy có input/output rõ.
- Chuyển từng consumer sang policy.
- Bỏ các bản copy sau khi so sánh kết quả.
- Thêm test bảo vệ contract invoice/checkout/import.
- Theo dõi sai lệch và regression sau deploy.

Không bắt đầu bằng việc chuyển toàn bộ hệ thống sang microservice hoặc viết lại pricing engine nếu chưa có lý do.

### 9.3. Đo kết quả sau refactor

Trước và sau, theo dõi số nơi chứa cùng một công thức, số file/module phải sửa khi policy đổi, thời gian từ ticket đến PR sẵn sàng review, số test rounding/boundary có assertion rõ, số regression liên quan tính thuế và khả năng truy vết policy version cho một đơn lịch sử.

Mục tiêu không chỉ là giảm số dòng hoặc số class. Mục tiêu là giảm rủi ro và chi phí thay đổi có thể quan sát.

## 10. Case study: class khó hiểu nhưng ít thay đổi

Một module import dữ liệu lịch sử có code rất khó đọc, nhưng:

- Chỉ chạy khi migrate một lần mỗi năm.
- Không có yêu cầu thay đổi nghiệp vụ thường xuyên.
- Nếu sai, dữ liệu lịch sử có thể mất hoặc bị ghi đè.
- Không có test snapshot hoặc dry-run đáng tin.

C có thể là 4, F là 1, I là 5. Điểm nhân là 20.

Điểm thấp hơn TaxCalculator không có nghĩa có thể bỏ qua. Hậu quả dữ liệu nghiêm trọng yêu cầu backup và xác minh restore, dry-run trên bản sao dữ liệu, kiểm tra số lượng/checksum/mapping, characterization tests cho parser/mapping, transaction hoặc checkpoint để resume an toàn, và audit kết quả trước khi ghi vào dữ liệu chính.

Có thể refactor parser thành các bước thuần và adapter đọc/ghi, nhưng không cần đại tu mọi module. **Hậu quả cao quyết định mức kiểm soát; tần suất thấp ảnh hưởng cách lên lịch refactor.**

## 11. Case study: thay đổi thường xuyên nhưng dễ hiểu

Một notification template thay đổi mỗi tuần vì chiến dịch marketing:

- Tên và cấu trúc rõ.
- Có preview và snapshot test.
- Lỗi chỉ ảnh hưởng nội dung thông báo, không thay đổi trạng thái đơn.
- Có fallback và khả năng gửi lại.

C thấp, F cao, I thấp. Không nên refactor thành một template engine lớn chỉ vì churn cao. Có thể cải thiện preview workflow, validation template, snapshot test có review, version/rollback template hoặc tách nội dung khỏi code nếu người không phải developer cần chỉnh.

Đôi khi giải pháp tốt nhất là cải thiện công cụ chỉnh sửa hoặc quy trình, không phải refactor code.

## 12. Liên hệ với từng code smell

| Smell | Bằng chứng cần tìm | Câu hỏi ưu tiên |
| --- | --- | --- |
| **Long Method** | Nhánh/side effect, thời gian hiểu, bug ở branch | Method có nằm trên đường thay đổi thường xuyên hoặc critical path không? |
| **Large Class** | Nhiều lý do thay đổi, nhiều owner | Những nhóm method nào thay đổi độc lập? |
| **Duplicate Code** | Cùng policy xuất hiện nhiều nơi, change coupling | Một thay đổi có phải sửa nhiều bản copy không? |
| **Feature Envy** | Method dùng sâu dữ liệu object khác | Hành vi có nằm sai nơi sở hữu invariant không? |
| **Shotgun Surgery** | Một ticket chạm nhiều module | Contract/ownership nào đang làm thay đổi lan rộng? |
| **Divergent Change** | Một class đổi vì nhiều loại lý do | Có nhiều trục thay đổi độc lập không? |
| **Primitive Obsession** | String/number/boolean che giấu domain concept | Kiểu dữ liệu có làm caller truyền sai không? |
| **Dead Code** | Code không còn consumer nhưng vẫn gây nhầm lẫn | Có bằng chứng an toàn để xóa không? |
| **Data Class** | Consumer tự thao tác dữ liệu và invariant | Hành vi có nên được đặt gần dữ liệu sở hữu nó? |

Không phải smell nào cũng cần cùng một kỹ thuật. Ưu tiên cao không có nghĩa phải chọn refactor lớn nhất.

### 12.1. Chọn kỹ thuật theo nguyên nhân

| Nguyên nhân đã xác minh | Kỹ thuật có thể cân nhắc |
| --- | --- |
| Một method trộn các bước có mức trừu tượng khác nhau | Extract Function |
| Class có hai nhóm trách nhiệm thay đổi độc lập | Extract Class |
| Method dùng dữ liệu/hành vi của object khác | Move Method |
| Logic policy bị copy | Extract/Share Policy có owner rõ |
| Điều kiện lặp theo state/type | Decompose Conditional hoặc Replace Conditional with Polymorphism |
| Boolean flag che nhiều mode | Introduce Parameter Object hoặc tách command |
| Dependency ẩn làm test không kiểm soát được | Inject Clock/Repository/Gateway |
| Một thay đổi lan qua nhiều module | Làm rõ module API/ownership và dependency direction |

Kỹ thuật chỉ hợp lý nếu giải quyết nguyên nhân và giữ behavior/contract cần bảo toàn.

## 13. Nợ kỹ thuật: principal và interest

Có thể hình dung nợ kỹ thuật gồm:

- **Principal:** chi phí cần bỏ ra để sửa cấu trúc hiện tại.
- **Interest:** chi phí tăng thêm mỗi lần phải làm việc trên cấu trúc đó.

Interest có thể biểu hiện qua mỗi feature cần sửa nhiều file hơn, review kéo dài vì thiếu ngữ cảnh, regression xảy ra thường xuyên, test setup phức tạp/flaky, một nhóm phải chờ nhóm khác, bug fix tốn nhiều thời gian điều tra hoặc việc thêm behavior mới bị trì hoãn.

Một đoạn code cũ không tự động là nợ kỹ thuật. Nếu nó ổn định, có test và dễ sửa, chi phí duy trì có thể thấp. Nợ xuất hiện khi **cấu trúc hiện tại tạo ra chi phí hoặc rủi ro lặp lại so với phương án khả thi**.

### 13.1. Nợ có chủ đích và nợ vô tình

| Loại | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Nợ có chủ đích | Tạm dùng adapter đơn giản để kịp tích hợp pilot | Ghi lý do, owner, điều kiện trả nợ |
| Nợ vô tình | Logic copy dần qua nhiều module | Phân loại nguyên nhân và tạo kế hoạch giảm coupling |
| Nợ do thay đổi bối cảnh | Kiến trúc từng phù hợp nhưng scale/ownership đã đổi | Đánh giá lại theo nhu cầu hiện tại |
| Nợ do thiếu hiểu biết | Một policy chưa được mô hình hóa rõ | Làm rõ domain, tests và contract trước khi chọn refactor |

Không cần trả mọi khoản nợ ngay. Nhưng nợ có chủ đích cần được ghi lại, có người chịu trách nhiệm và có điều kiện xem xét lại.

### 13.2. Ước lượng interest bằng lịch sử

Có thể so sánh thời gian trung bình để thực hiện thay đổi tương tự, số file/module bị chạm, số vòng review, số bug phát sinh sau thay đổi, số lần rollback/hotfix và chi phí hỗ trợ/vận hành.

Không quy mọi chậm trễ cho code. Chờ quyết định sản phẩm, môi trường test hoặc dependency ngoài cũng có thể là nguyên nhân.

## 14. Risk-based prioritization khác với chỉ chọn việc dễ

Một refactor nhỏ, dễ hoàn thành có thể mang lại tiến bộ nhanh. Nhưng nếu chỉ chọn việc dễ, team có thể liên tục dọn code ít quan trọng trong khi rủi ro lớn vẫn tồn tại.

Hãy xem cả mức độ nghiêm trọng của rủi ro, mức phơi nhiễm của code path, change pressure, khả năng giảm rủi ro trong thời gian ngắn, effort và dependency, cửa sổ release/incident đang mở, cùng chi phí trì hoãn.

### 14.1. Phân biệt risk reduction với maintainability improvement

- **Risk reduction:** giảm xác suất hoặc hậu quả lỗi, ví dụ thêm atomic update cho payment.
- **Maintainability improvement:** giảm thời gian hiểu/sửa, ví dụ Extract Class cho service nhiều trách nhiệm.
- **Delivery improvement:** giảm coordination và review time, ví dụ làm rõ module API.
- **Operational improvement:** giảm thời gian phát hiện/khôi phục, ví dụ audit/alert.

Một thay đổi có thể cải thiện nhiều mục tiêu, nhưng cần nêu mục tiêu chính để đo kết quả.

### 14.2. Ưu tiên theo cửa sổ thay đổi

Nếu một module sắp có feature mới, refactor seam liên quan trước hoặc cùng lúc có thể giảm chi phí. Nếu module không có kế hoạch thay đổi và rủi ro thấp, có thể hoãn.

Không nên refactor toàn module chỉ vì sắp chạm một method. Chọn lát nhỏ cần thiết cho thay đổi sắp tới.

## 15. Cách tổ chức backlog nợ kỹ thuật

Một item tốt nên chứa:

| Trường | Nội dung |
| --- | --- |
| Vị trí | Module/class/method hoặc dependency boundary |
| Smell/tín hiệu | Long Method, Duplicate Code, change coupling... |
| Bằng chứng | Ticket, diff, test, incident, metric |
| C | Điểm khó hiểu và lý do |
| F | Tần suất thay đổi và cửa sổ quan sát |
| I | Hậu quả sai sót và phạm vi |
| Guardrail | Kiểm soát cần có trước khi refactor |
| Đề xuất | Kỹ thuật refactoring hoặc mitigation |
| Effort/uncertainty | Ước lượng và điều chưa rõ |
| Owner | Người/nhóm chịu trách nhiệm |
| Trigger | Khi nào phải xem xét lại |
| Done criteria | Bằng chứng cho thấy vấn đề giảm |

Tránh item kiểu “clean up old code” hoặc “refactor service”. Nó không có bằng chứng, outcome hoặc owner.

### 15.1. Điều kiện hoàn thành

Một backlog item không nên kết thúc chỉ vì PR merge. Xác định tiêu chí như test mới bảo vệ behavior cụ thể, policy copy đã được loại bỏ, dependency ẩn đã được thay bằng seam, số module phải sửa cho cùng thay đổi đã giảm, API/contract vẫn tương thích, defect/regression không tăng và owner chấp nhận behavior/vận hành.

### 15.2. Không dùng điểm số làm KPI cá nhân

Điểm C/F/I là công cụ thảo luận nhóm, không dùng để đánh giá hiệu suất developer. Nếu biến thành KPI, mọi người có động lực chấm điểm cao hoặc tạo task refactor dễ lấy điểm.

## 16. Quy trình ưu tiên thực tế

### Bước 1 — Thu thập ứng viên từ bằng chứng

Dùng code review, incident, ticket, flaky tests, change coupling và static analysis để lập danh sách. Không chỉ lấy file dài nhất.

### Bước 2 — Xác định phạm vi và owner

Ghi rõ method/class/module và ai sở hữu policy. Đọc caller và test để tránh đánh giá nhầm.

### Bước 3 — Chấm C, F, I có ví dụ

Mỗi điểm phải có một câu giải thích và ít nhất một nguồn bằng chứng. Nếu chưa biết, đánh dấu confidence thấp thay vì tự điền số chắc chắn.

### Bước 4 — Kiểm tra hard-stop risk

Security, data loss, safety, financial integrity hoặc incident đang diễn ra cần xử lý theo ngưỡng riêng, không để phép nhân làm giảm ưu tiên.

### Bước 5 — Xem effort và uncertainty

Nếu rủi ro cao nhưng behavior chưa hiểu, bắt đầu bằng tests, observability và mitigation. Chia refactor thành lát nhỏ.

### Bước 6 — Chọn kỹ thuật theo nguyên nhân

Không chọn Extract Class chỉ vì class dài. Xác định smell, ownership và thay đổi nào đang gây pain.

### Bước 7 — Đặt done criteria và baseline

Đo thời gian thay đổi, số consumer, test coverage có assertion, regression và incident trước khi sửa.

### Bước 8 — Refactor có bảo vệ behavior

Dùng characterization tests, contract tests, migration/version compatibility và rollback plan phù hợp với mức rủi ro.

### Bước 9 — Đo lại sau deploy

So sánh baseline với kết quả. Nếu không giảm pain hoặc tạo thêm coupling, điều chỉnh thiết kế.

### Bước 10 — Cập nhật backlog và giả định

Đóng item khi đạt tiêu chí; ghi nhận rủi ro mới, nợ phát sinh có chủ đích và thời điểm xem xét lại.

## 17. Ví dụ bảng backlog đã ưu tiên

| Item | C | F | I | Tín hiệu | Effort | Hướng xử lý |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Tax calculation copies | 4 | 5 | 5 | 100 | Trung bình | Policy owner + tests + chuyển consumer |
| Order cancellation | 3 | 4 | 5 | 60 | Trung bình | Transition tests, atomic state change |
| Historical import | 3 | 1 | 5 | 15 | Cao | Backup, dry-run, checksum, parser tests |
| Admin CSV export | 5 | 1 | 2 | 10 | Trung bình | Backlog; refactor khi có thay đổi |
| Notification template | 2 | 4 | 2 | 16 | Thấp | Preview/validation, không cần engine lớn |

Bảng không tự quyết định thứ tự cuối cùng. Historical import có điểm 15 nhưng rủi ro dữ liệu cao; cần guardrail trước lần chạy tiếp theo. Notification template có tần suất cao nhưng dễ hiểu và hậu quả thấp; cải thiện workflow có thể đủ.

## 18. Theo dõi hiệu quả sau refactoring

Trước khi bắt đầu, ghi baseline phù hợp. Sau thay đổi, đo cùng cách:

| Kết quả | Chỉ số có thể theo dõi |
| --- | --- |
| Dễ hiểu hơn | Thời gian điều tra và review, số lần cần hỏi owner |
| Dễ thay đổi hơn | Lead time của ticket cùng loại, số module bị chạm |
| Ít lỗi hơn | Regression, rollback, defect liên quan |
| Test tốt hơn | Boundary cases, flakiness, thời gian feedback |
| Coupling thấp hơn | Change coupling, internal imports, duplicate policy |
| Vận hành tốt hơn | MTTR, phát hiện sớm, audit/reconciliation |
| Nợ ít hơn | Interest quan sát được qua thời gian và coordination |

### 18.1. Không tuyên bố thành công chỉ vì giảm LOC

Refactor có thể tăng số dòng vì tạo type/contract rõ hơn nhưng giảm số lỗi và thời gian thay đổi. LOC, số class và số interface không phải outcome độc lập.

### 18.2. Chờ đủ dữ liệu

Nếu module chỉ có một thay đổi sau refactor, chưa thể kết luận lead time đã cải thiện bền vững. Kết hợp test evidence, review feedback và các lần thay đổi tiếp theo.

### 18.3. Đo tác dụng phụ

Refactor có thể làm tăng số network calls, số abstraction hoặc latency. Theo dõi cả performance, deployment risk và operational complexity để không chuyển nợ từ nơi này sang nơi khác.

## 19. Những sai lầm khi ưu tiên

### Sai lầm 1 — Chọn file dài nhất

Kích thước không nói đủ về tần suất và hậu quả. Dùng bằng chứng ba chiều.

### Sai lầm 2 — Chọn file churn cao nhất

Generated code, formatting hoặc một feature lớn có thể làm churn cao. Phân loại lý do.

### Sai lầm 3 — Chỉ chọn lỗi đã xảy ra

Một vùng ít lỗi trong quá khứ vẫn có thể có hậu quả nghiêm trọng và thiếu khả năng phát hiện. Đánh giá impact và exposure.

### Sai lầm 4 — Dùng điểm nhân làm quyết định tuyệt đối

Điểm thấp có thể che một rủi ro bảo mật hoặc mất dữ liệu. Có hard-stop threshold.

### Sai lầm 5 — Chấm điểm không có bằng chứng

Điểm chỉ phản ánh cảm giác cá nhân. Gắn mỗi điểm với ticket, diff, test hoặc incident.

### Sai lầm 6 — Đếm mọi commit như một thay đổi nghiệp vụ

Formatting và generated files làm sai lệch F. Phân loại diff.

### Sai lầm 7 — Nhầm độ phức tạp với độ khó hiểu

Nhiều nhánh không luôn khó đọc; ít dòng không luôn dễ hiểu. Đọc semantics và dependency.

### Sai lầm 8 — Ưu tiên refactor lớn vì điểm cao

Rủi ro cao không đồng nghĩa rewrite lớn. Tạo guardrail và lát nhỏ trước.

### Sai lầm 9 — Bỏ qua effort và uncertainty

Estimate quá lạc quan có thể làm chậm feature quan trọng. Ghi unknowns và chia việc.

### Sai lầm 10 — Trả nợ theo cảm hứng

Nợ kỹ thuật cần owner, trigger và done criteria. Không có mục tiêu thì backlog dễ bị bỏ quên.

### Sai lầm 11 — Đặt mục tiêu giảm LOC hoặc tăng số test

Chỉ số đầu ra dễ bị thao túng. Đo behavior, lead time, defect và change coupling.

### Sai lầm 12 — Refactor không có characterization tests

Không biết behavior nào cần bảo toàn. Ghi lại contract trước khi thay cấu trúc.

### Sai lầm 13 — Không xem xét thay đổi sắp tới

Một refactor có thể không cần nếu module sắp bị thay thế; nhưng nếu feature mới sắp chạm vùng rủi ro, seam nhỏ có thể đáng làm trước.

### Sai lầm 14 — Đánh giá hậu quả chỉ theo số khách hàng

Một lỗi ảnh hưởng một khách nhưng làm lộ dữ liệu nhạy cảm vẫn nghiêm trọng. Xem loại thiệt hại, quyền riêng tư và khả năng phục hồi.

### Sai lầm 15 — Không cập nhật điểm sau khi bối cảnh đổi

Một module từng ít đổi có thể trở thành hotspot sau chiến lược sản phẩm mới. Đánh giá lại theo chu kỳ, không đóng băng điểm vĩnh viễn.

## 20. Bài tập thực hành

### Bài A — Chọn giữa hai smell

TaxCalculator có C=4, F=5, I=5. AdminCsvExport có C=5, F=1, I=2.

**Gợi ý:** Tín hiệu TaxCalculator cao hơn; ưu tiên policy/test trước. CSV export có thể vào backlog trừ khi có thay đổi hoặc impact mới.

### Bài B — Code ít đổi nhưng impact cao

Một migration script chỉ chạy mỗi năm nhưng có thể ghi đè lịch sử giao dịch.

**Gợi ý:** F thấp không hạ mức kiểm soát. Backup, dry-run, checksum và restore test có thể cần trước refactor cấu trúc.

### Bài C — Churn cao do formatting

Một file có 40 commit trong tháng, phần lớn là formatter và generated code.

**Gợi ý:** Không chấm F=5 chỉ từ commit count. Phân loại diff và ticket để tính thay đổi có ý nghĩa.

### Bài D — Long Method ở critical path

Một method dài xử lý thanh toán, có nhiều branch và incident.

**Gợi ý:** Đánh giá C/F/I, bổ sung characterization/contract tests và tách policy/side effect theo trách nhiệm. Không chỉ Extract Function nếu ownership còn lẫn.

### Bài E — Large Class nhưng ổn định

Một class 900 dòng trong hệ thống cũ, ít đổi, test đầy đủ và owner hiểu rõ.

**Gợi ý:** Kích thước là tín hiệu điều tra. Nếu C/F/I thấp, có thể chưa cần refactor; giữ test và xem xét khi có thay đổi.

### Bài F — Duplicate Code ở ba nơi

Cùng công thức tính phí được copy trong checkout, invoice và report; mỗi thay đổi cần sửa cả ba.

**Gợi ý:** F và change coupling cao. Xác định semantics/version, tạo policy có owner và chuyển consumer.

### Bài G — Feature Envy nhưng impact thấp

Một formatter đọc nhiều field của DTO nhưng chỉ tạo label nội bộ, không thay đổi thường xuyên.

**Gợi ý:** Có thể cải thiện khi chạm tới; không nhất thiết ưu tiên cao nếu không gây pain hoặc risk.

### Bài H — Shotgun Surgery gây trễ release

Mỗi thay đổi trạng thái đơn phải sửa sáu module và chạy nhiều vòng review.

**Gợi ý:** C/F cao. Xác định owner transition, public contract và duplicate conditionals; đo số module bị chạm sau refactor.

### Bài I — Rủi ro bảo mật có điểm tổng thấp

Một code path khó hiểu vừa phải, hiếm đổi, nhưng có thể bỏ qua tenant authorization.

**Gợi ý:** Hard-stop security review/mitigation. Không để C×F×I thấp làm hoãn xử lý.

### Bài J — Refactor lớn hay mitigation nhỏ

Một import job khó hiểu có nguy cơ mất dữ liệu; rewrite cần sáu tuần, backup/dry-run có thể làm trong một ngày.

**Gợi ý:** Giảm rủi ro ngay bằng backup, dry-run và verification; tiếp tục characterization/refactor từng bước sau đó.

### Bài K — Tần suất thay đổi dự kiến tăng

Một module hiện ít đổi nhưng roadmap cho thấy sẽ có ba feature phụ thuộc trong quý tới.

**Gợi ý:** Ghi cả lịch sử và change pressure dự kiến. Chuẩn bị seam/test ở đúng phần sẽ thay đổi, không refactor toàn module.

### Bài L — Điểm cao nhưng effort không rõ

Một service có C=5, F=4, I=4 nhưng chưa ai hiểu dependency ngoài.

**Gợi ý:** Đầu tiên time-box discovery, trace caller, characterization tests và observability. Không commit rewrite estimate khi uncertainty còn cao.

### Bài M — Nợ kỹ thuật có chủ đích

Team tạm giữ duplicate adapter để release pilot, có owner và ngày xem xét sau pilot.

**Gợi ý:** Đây là nợ có chủ đích nếu được ghi rõ lý do, risk, trigger và done criteria. Đến trigger phải đánh giá lại.

### Bài N — Đo hiệu quả refactor

Sau Extract Class, số dòng tăng 15%, số file thay đổi giảm từ 8 xuống 3, test regression giảm và review nhanh hơn.

**Gợi ý:** Đây có thể là cải thiện dù LOC tăng. Kiểm tra đủ nhiều thay đổi và đảm bảo không tạo chi phí khác như dependency graph phức tạp.

## 21. Checklist quyết định ưu tiên

- [ ] Tôi xác định đúng method/class/module và caller liên quan.
- [ ] Tôi có bằng chứng cụ thể cho mức độ khó hiểu.
- [ ] Tôi đã xem ticket, PR, diff và change history trong cùng cửa sổ quan sát.
- [ ] Tôi loại generated/format-only changes khỏi tần suất nghiệp vụ.
- [ ] Tôi đánh giá hậu quả sai sót theo tài chính, dữ liệu, security, vận hành, khách hàng và tuân thủ.
- [ ] Tôi ghi riêng exposure, blast radius, detectability và recoverability khi cần.
- [ ] Tôi không dùng LOC hoặc cyclomatic complexity làm điểm duy nhất.
- [ ] Mỗi điểm C/F/I có giải thích và confidence.
- [ ] Rủi ro nghiêm trọng có hard-stop path độc lập với điểm tổng.
- [ ] Tôi xem effort, uncertainty, coordination và opportunity cost riêng.
- [ ] Tôi chọn kỹ thuật theo nguyên nhân đã xác minh.
- [ ] Tôi có characterization/contract tests phù hợp trước refactor.
- [ ] Tôi chia công việc thành lát nhỏ và có rollback/migration plan.
- [ ] Tôi ghi owner, trigger và done criteria cho nợ kỹ thuật.
- [ ] Tôi đo baseline và kết quả sau thay đổi bằng behavior/lead time/defect/coupling.
- [ ] Tôi không dùng điểm số làm KPI cá nhân.
- [ ] Tôi cập nhật ưu tiên khi roadmap, incident hoặc ownership thay đổi.
- [ ] Tôi có thể giải thích tại sao item này cần làm trước item khác bằng bằng chứng.

## 22. Kết luận

**Ưu tiên refactoring cần kết hợp mức độ khó hiểu, tần suất thay đổi và hậu quả sai sót.** Khó hiểu cho biết chi phí hiểu và sửa; tần suất cho biết code thường xuyên chịu change pressure; hậu quả cho biết mức thiệt hại nếu behavior sai. Lịch sử ticket/PR, caller, test, incident và dữ liệu vận hành giúp biến ba chiều này thành đánh giá có căn cứ.

Có thể dùng C × F × I để so sánh tương đối, nhưng phải kiểm tra riêng các rủi ro nghiêm trọng như bảo mật, mất dữ liệu, tài chính và an toàn. Sau đó cân nhắc effort, uncertainty và chi phí cơ hội; chọn mitigation hoặc refactoring nhỏ theo nguyên nhân. Thành công được đo bằng **ít lỗi hơn, ít thay đổi lan rộng hơn, thời gian hiểu/sửa ngắn hơn và khả năng bảo vệ behavior tốt hơn**, không phải chỉ bằng số dòng code đã xóa.
