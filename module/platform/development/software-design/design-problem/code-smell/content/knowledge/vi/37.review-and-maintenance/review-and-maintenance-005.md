# Phân biệt vấn đề cần sửa trong thay đổi hiện tại với việc theo dõi sau

> **Chương:** Rà soát và duy trì  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Trong code review, reviewer có thể phát hiện nhiều vấn đề cùng lúc: một nhánh xử lý sai boundary, test còn thiếu, method dài, tên biến chưa rõ, dependency cũ hoặc một đoạn code có thể refactor tốt hơn. Nếu yêu cầu sửa tất cả trước khi merge, một thay đổi nhỏ có thể biến thành dự án cleanup lớn. Nếu bỏ qua mọi thứ ngoài diff, lỗi nghiêm trọng có thể đi vào production.

Kỹ năng quan trọng là **phân biệt rủi ro phải giải quyết trong thay đổi hiện tại với vấn đề có thể ghi nhận để xử lý hoặc theo dõi sau**. Quyết định cần dựa trên tác động, bằng chứng, phạm vi và khả năng kiểm soát rủi ro. Không dùng “đây là code smell” làm lý do duy nhất để chặn PR; cũng không dùng “nợ cũ” để miễn trách nhiệm cho lỗi mà thay đổi mới vừa tạo ra.

Nguyên tắc thực tế:

- Nếu thay đổi hiện tại tạo ra hoặc làm tăng lỗi có ảnh hưởng đáng kể đến correctness, security, dữ liệu, contract, khả năng deploy hoặc rollback, hãy yêu cầu xử lý trước khi merge hoặc rollout.
- Nếu vấn đề đã tồn tại, không bị làm xấu thêm, không tạo rủi ro cấp thiết cho release này và có thể quản lý rõ, hãy ghi nhận thành follow-up với owner, phạm vi, trigger và thời điểm xem lại.
- Nếu rủi ro chưa chắc chắn nhưng có thể quan sát sau rollout, chỉ chuyển sang monitoring khi có metric, alert, ngưỡng dừng và người chịu trách nhiệm.
- Nếu chỉ là sở thích hoặc cải thiện nhỏ không có lợi ích rõ, đừng biến nó thành yêu cầu bắt buộc.

Bài học này hướng dẫn cách review thay đổi có code smell mà vẫn giữ nhịp phát triển: phân loại vấn đề, xác định mức độ nghiêm trọng, phân biệt lỗi mới với nợ có sẵn, viết comment có thể hành động, tạo follow-up đủ thông tin và thiết lập điều kiện theo dõi sau release.

Sau bài học, bạn có thể:

- Phân biệt blocker, yêu cầu sửa không chặn, câu hỏi, đề xuất và nit trong review.
- Xác định vấn đề được tạo ra, làm nặng thêm hay chỉ được phát hiện trong PR.
- Đánh giá correctness, security, data integrity, API compatibility, testability và operational risk.
- Quyết định vấn đề nào phải sửa trước merge, trước release hoặc có thể theo dõi sau rollout.
- Không biến code smell hoặc sở thích style thành blocker nếu chưa có tác động cụ thể.
- Không đẩy lỗi nghiêm trọng sang backlog chỉ vì nó nằm trong module cũ.
- Viết review comment nêu vị trí, bằng chứng, tác động và hành động cần thiết.
- Tạo follow-up item có owner, acceptance criteria và trigger.
- Thiết lập metric, alert, rollback condition và thời gian quan sát cho rủi ro được theo dõi.
- Giữ phạm vi refactoring nhỏ và bảo vệ behavior bằng test.

## 1. Review là quyết định về rủi ro của thay đổi

Một PR không được đánh giá trong chân không. Reviewer cần hiểu diff, contract liên quan và bối cảnh triển khai. Tuy nhiên, không phải mọi vấn đề trong khu vực được chạm tới đều phải giải quyết ngay.

Hãy tách ba câu hỏi:

1. **Vấn đề có thật không?** Có thể tái hiện, chỉ ra contract bị vi phạm hoặc chứng minh bằng code, test hay log?
2. **Vấn đề có liên quan đến thay đổi này không?** PR tạo ra, làm tăng, làm lộ hay chỉ tình cờ đi ngang qua?
3. **Rủi ro có thể chấp nhận ở giai đoạn tiếp theo không?** Có mitigation, monitoring, owner và kế hoạch xử lý đủ rõ không?

Một comment tốt trả lời được cả ba ở mức phù hợp.

### 1.1. Bốn quan hệ giữa vấn đề và diff

| Quan hệ | Ý nghĩa | Hướng xử lý thường gặp |
| --- | --- | --- |
| **Introduced** | Diff tạo ra vấn đề mới | Sửa trong PR nếu ảnh hưởng đáng kể |
| **Worsened** | Diff làm vấn đề cũ nghiêm trọng hơn | Sửa phần tăng thêm hoặc giảm rủi ro trước merge |
| **Exposed** | Diff làm lộ vấn đề tồn tại trước đó | Đánh giá mức độ; có thể cần sửa ngay nếu release hiện tại phụ thuộc vào nó |
| **Unrelated** | Vấn đề không bị tác động bởi diff | Ghi follow-up hoặc để ngoài PR |

Đừng tự động kết luận rằng vấn đề cũ có thể trì hoãn. Nếu PR mới bắt đầu gọi một hàm cũ có lỗ hổng authorization, lỗi có thể đã tồn tại nhưng thay đổi này làm lộ nó trên một luồng mới. Về mặt rủi ro release, vấn đề đã trở nên liên quan và cần được xử lý.

### 1.2. Phạm vi review không đồng nghĩa với phạm vi refactor

Reviewer có thể đọc code xung quanh để hiểu contract và phát hiện rủi ro. Điều đó không có nghĩa phải refactor mọi code xung quanh.

Ví dụ, PR thêm một nhánh mới vào `OrderService` dài 250 dòng. Reviewer cần hiểu các nhánh cũ để kiểm tra thứ tự transaction, nhưng có thể chỉ yêu cầu tách policy mới nếu nó làm behavior không thể kiểm chứng. Việc chia toàn bộ class thành nhiều service có thể là follow-up riêng.

## 2. Phân loại kết quả review

Dùng từ ngữ nhất quán giúp tác giả hiểu điều gì đang ngăn merge và điều gì chỉ là đề xuất.

| Loại | Ý nghĩa | Có chặn merge? | Cách phản hồi |
| --- | --- | --- | --- |
| **Blocker / Must fix** | Có rủi ro không chấp nhận được nếu merge hoặc release | Có | Sửa và chứng minh bằng test/kiểm tra |
| **Follow-up / Non-blocking** | Vấn đề có thật nhưng có thể quản lý riêng | Không, nếu điều kiện đã nêu được đáp ứng | Tạo task có owner/trigger |
| **Question** | Cần thông tin để xác nhận contract hoặc ý định | Chưa kết luận | Tác giả giải thích hoặc bổ sung bằng chứng |
| **Suggestion** | Một hướng cải thiện có thể tốt hơn | Không mặc định | Tác giả cân nhắc |
| **Nit** | Chi tiết nhỏ, tác động thấp | Không | Có thể sửa nếu thuận tiện |

Tên label trong mỗi team có thể khác. Điều quan trọng là **đừng dùng một comment mơ hồ khiến tác giả không biết có thể merge hay không**.

### 2.1. Blocker không có nghĩa reviewer không thích code

Một blocker cần gắn với hậu quả cụ thể, chẳng hạn:

- Dữ liệu bị ghi sai, mất hoặc không thể phục hồi.
- Authorization hoặc tenant isolation bị bỏ qua.
- Một nhánh mới vi phạm business contract.
- API/event breaking change không có compatibility plan.
- Migration có thể làm phiên bản đang chạy không tương thích.
- Transaction hoặc idempotency sai gây side effect trùng.
- Test quan trọng thất bại hoặc không thể xác minh behavior mới.
- Rollback path không còn an toàn với thay đổi có rủi ro cao.

Một Long Method, Large Class hoặc Duplicate Code tự thân chưa phải blocker. Nó trở thành blocker khi gây ra hoặc che giấu rủi ro cụ thể mà thay đổi hiện tại đưa vào hệ thống.

### 2.2. Follow-up không phải nơi cất vấn đề nguy hiểm

Không nên viết “tạo ticket sau” cho một lỗi có thể làm lộ dữ liệu, ghi sai tiền hoặc phá migration ngay khi release. Nếu cần mitigation tạm thời, phải xác định rõ mitigation đó có bảo vệ được release hay không.

Follow-up phù hợp khi:

- Vấn đề không được tạo ra hoặc làm nặng thêm bởi PR.
- Rủi ro hiện tại thấp hoặc đã có guardrail đáng tin cậy.
- Có thể cô lập phạm vi và người sở hữu.
- Việc sửa ngay sẽ mở rộng diff hoặc tăng rủi ro nhiều hơn lợi ích.
- Có trigger cụ thể để xử lý trước khi tình huống nguy hiểm xảy ra.

### 2.3. Question là cách giữ review chính xác

Nếu chưa biết một nhánh có thể nhận `null` hay không, hãy hỏi contract thay vì khẳng định lỗi. Nếu không rõ một field có consumer ngoài repository, yêu cầu owner xác nhận. Review không cần giả vờ chắc chắn khi thiếu bằng chứng.

## 3. Khung quyết định: sửa bây giờ hay theo dõi sau?

Có thể đánh giá theo sáu chiều. Không nhất thiết chấm điểm số; mục tiêu là làm rõ lý do.

| Chiều đánh giá | Câu hỏi |
| --- | --- |
| **Impact** | Nếu vấn đề xảy ra, ảnh hưởng đến người dùng, dữ liệu, tiền, bảo mật hay availability ở mức nào? |
| **Likelihood** | Điều kiện gây lỗi có thể xảy ra trong luồng thực tế không? |
| **Diff relationship** | PR tạo ra, làm nặng thêm hay chỉ phát hiện vấn đề? |
| **Detectability** | Test, alert hoặc reconciliation có phát hiện trước khi hậu quả lan rộng không? |
| **Reversibility** | Có thể rollback hoặc phục hồi dữ liệu an toàn không? |
| **Mitigation** | Có guardrail đáng tin cậy trong thời gian chờ không? |

### 3.1. Mức độ tác động

- **Critical:** có thể gây mất dữ liệu không phục hồi, lộ dữ liệu, truy cập trái phép, giao dịch tiền sai hoặc outage nghiêm trọng.
- **High:** làm hỏng luồng nghiệp vụ quan trọng, tạo lỗi lan rộng, phá compatibility hoặc khiến rollback không an toàn.
- **Medium:** ảnh hưởng một luồng/nhóm người dùng có giới hạn, có workaround hoặc có thể phát hiện và phục hồi.
- **Low:** chủ yếu ảnh hưởng khả năng đọc, maintainability hoặc trải nghiệm phát triển mà chưa có hậu quả vận hành rõ.

Các nhãn này là ví dụ. Team cần thống nhất định nghĩa theo hệ thống, không coi chúng là thang đo phổ quát.

### 3.2. Tác động cao nhưng xác suất thấp

Một lỗi authorization hiếm gặp vẫn có thể là blocker vì hậu quả rất lớn và khó đảo ngược. Ngược lại, một formatting issue xảy ra ở mọi lần đọc code không nhất thiết cần chặn PR.

Đánh giá không chỉ bằng xác suất. Cần cân nhắc hậu quả, khả năng phát hiện, phạm vi ảnh hưởng và khả năng phục hồi.

### 3.3. Có thể rollback không có nghĩa có thể merge lỗi

Rollback code không khôi phục được dữ liệu đã bị xóa hoặc side effect đã gửi ra bên ngoài. Nếu thay đổi có data migration, payment, email, event hoặc webhook, phải xem xét tính đảo ngược của **toàn bộ tác động**, không chỉ binary.

### 3.4. Test xanh không chứng minh mọi rủi ro đã được loại bỏ

Test có thể bỏ sót input, concurrency, production configuration hoặc consumer bên ngoài. Test xanh là bằng chứng tốt trong phạm vi đã kiểm tra, không phải chứng minh tuyệt đối.

## 4. Những vấn đề thường phải sửa trong thay đổi hiện tại

### 4.1. Behavior mới vi phạm contract

Nếu PR thêm logic hủy đơn nhưng cho phép hủy sau deadline, đó là lỗi của thay đổi hiện tại. Không nên tạo follow-up để sửa sau release.

```ts
type Order = Readonly<{
  status: "PENDING" | "PAID" | "CANCELLED";
  cancellationDeadlineMs: number;
}>;

// Bug trong PR: điều kiện biên cho phép hủy tại đúng deadline.
function canCancel(order: Order, nowMs: number): boolean {
  return order.status === "PENDING"
    && nowMs <= order.cancellationDeadlineMs;
}
```

Nếu contract quy định hết hạn khi `nowMs >= deadline`, code phải dùng điều kiện tương ứng và test đúng mốc:

```ts
function canCancel(order: Order, nowMs: number): boolean {
  return order.status === "PENDING"
    && nowMs < order.cancellationDeadlineMs;
}
```

```ts
it("rejects cancellation at the exact deadline", () => {
  const deadline = 2_000_000;

  expect(canCancel({
    status: "PENDING",
    cancellationDeadlineMs: deadline
  }, deadline)).toBe(false);
});
```

Reviewer có thể yêu cầu test boundary cùng với sửa logic. Đây là behavior mới, tác động trực tiếp đến contract.

### 4.2. Authorization hoặc tenant isolation bị thiếu

Một query mới chỉ lọc theo `orderId` nhưng không lọc theo tenant có thể trả dữ liệu của tenant khác. Nếu PR tạo đường truy cập này, cần chặn:

```ts
// Không đủ nếu orderId không được bảo đảm globally authorized.
const order = await repository.findById(orderId);
```

Một hướng đúng hơn là đưa tenant scope vào contract của repository và kiểm tra authorization ở boundary thích hợp:

```ts
const order = await repository.findByIdForTenant({
  orderId,
  tenantId: authenticatedTenant.id
});
```

Cần xác minh cách hệ thống bảo vệ tenant ở database/service layer; ví dụ trên không thay thế security review hoặc row-level security nếu kiến trúc yêu cầu.

### 4.3. Migration không tương thích với phiên bản đang chạy

Nếu PR xóa cột cũ ngay khi code mới bắt đầu đọc cột mới, worker cũ có thể lỗi trong rolling deployment. Đây là blocker khi phiên bản cũ còn có thể chạy. Yêu cầu expand-and-contract hoặc chứng minh rollout atomic và consumer inventory đầy đủ.

### 4.4. Side effect có thể xảy ra hai lần

Một nhánh retry mới gửi payment capture hoặc phát event hai lần do thiếu idempotency. Nếu side effect có hậu quả thực, cần xử lý trong PR hoặc có mitigation bảo đảm trước rollout.

### 4.5. Test không bảo vệ behavior mới

Không phải mọi thay đổi đều cần một số lượng test cố định. Nhưng nếu PR thêm policy boundary, transaction, authorization hoặc migration mà không có test/kiểm tra tương ứng, reviewer có thể yêu cầu safety net trước merge.

### 4.6. Error handling làm mất thông tin hoặc che lỗi

Một catch block mới nuốt exception và trả success giả có thể khiến caller tiếp tục như thể thao tác thành công. Nếu behavior mới che mất failure quan trọng, cần sửa trước khi merge.

### 4.7. API/event contract bị phá

Xóa field, đổi enum hoặc đổi semantics của event mà không versioning/compatibility plan có thể làm consumer cũ hỏng. Đây là vấn đề của thay đổi hiện tại ngay cả khi consumer nằm ở repository khác.

## 5. Những vấn đề có thể ghi follow-up

### 5.1. Code smell cũ, không bị làm nặng thêm

Một class có nhiều trách nhiệm có thể đã tồn tại lâu. Nếu PR chỉ thêm một field mapping độc lập và không làm coupling tăng, có thể ghi nhận Large Class thành follow-up thay vì yêu cầu tách class ngay.

Tuy nhiên, nếu thay đổi mới thêm một trách nhiệm khác vào class và làm một bug phát sinh, phần gây rủi ro mới phải được xử lý.

### 5.2. Naming chưa tối ưu nhưng không gây hiểu sai

Tên `data` có thể chưa rõ, nhưng nếu phạm vi nhỏ và contract vẫn dễ hiểu, reviewer có thể đề xuất đổi tên non-blocking. Nếu tên làm caller dùng nhầm đơn vị hoặc timezone, đó là vấn đề correctness và cần xử lý.

### 5.3. Refactor rộng không liên quan đến mục tiêu PR

PR sửa một bug trong `OrderRepository`; reviewer nhận thấy toàn bộ repository có thể tách thành nhiều adapter. Nếu bug đã được sửa an toàn và việc tách không cần thiết cho contract mới, hãy tạo follow-up riêng.

### 5.4. Nợ kỹ thuật đã có mitigation

Một endpoint cũ vẫn được hỗ trợ qua adapter và có deprecation date. Có thể theo dõi usage và chuyển consumer dần. Không cần chặn một thay đổi additive nếu nó không làm tăng rủi ro và kế hoạch migration có owner.

### 5.5. Tối ưu hiệu năng chưa có bằng chứng

Một method có thể tối ưu bằng cache hoặc cấu trúc dữ liệu khác, nhưng chưa có profile cho thấy nó là bottleneck. Đề xuất đo trước, không yêu cầu tối ưu theo trực giác. Nếu PR mới tạo ra query N+1 hoặc regression đã đo được, đó là vấn đề khác và có thể phải sửa ngay.

### 5.6. Test helper có thể được cải thiện

Một test fixture lặp vài dòng nhưng mỗi test vẫn dễ đọc có thể giữ nguyên. Nếu helper sẽ giúp nhiều test cùng dùng một invariant và không che scenario, tạo follow-up hoặc cải thiện trong PR nếu phạm vi nhỏ.

## 6. Vấn đề phát hiện trong code cũ nhưng có thể trở thành blocker

“Đã tồn tại trước PR” không tự động có nghĩa “để sau”. Hãy đánh giá **mối liên hệ với release và đường đi mới**.

### 6.1. PR thêm caller mới vào code có bug cũ

Một method cũ thiếu tenant check nhưng chưa được public. PR mới thêm route gọi method đó từ request bên ngoài. Vấn đề cũ vừa trở thành rủi ro mới. Cần chặn hoặc thêm guard trước khi mở đường truy cập.

### 6.2. PR thay đổi input domain

Một hàm cũ chỉ nhận integer dương; PR mới cho phép decimal hoặc `null`. Các giả định cũ không còn đúng. Cần kiểm tra lại mọi branch được ảnh hưởng.

### 6.3. PR chuyển traffic sang path cũ chưa được kiểm thử

Một implementation legacy có thể được giữ vì chưa dùng. Nếu PR bật feature flag chuyển traffic sang đó, behavior của legacy path trở thành một phần của thay đổi. Cần test hoặc giới hạn rollout có kiểm soát.

### 6.4. PR làm mất khả năng phát hiện lỗi

Một metric cũ được xóa hoặc một log lỗi bị hạ xuống debug trong lúc rollout migration. Dù logic không trực tiếp sai, thay đổi làm giảm khả năng phát hiện và phục hồi. Đánh giá liệu release còn đủ observability không.

## 7. Quyết định theo giai đoạn: merge, release và theo dõi

Không phải mọi điều kiện phải hoàn thành cùng một thời điểm. Phân biệt các mốc giúp không chặn merge vì một việc vận hành có thể thực hiện trước release, đồng thời không đưa rủi ro vào production.

| Mốc | Điều kiện thường phải đạt |
| --- | --- |
| **Before merge** | Code đúng contract, test phù hợp, không có blocker bảo mật/dữ liệu/compatibility, diff review được |
| **Before deploy** | Migration và config sẵn sàng, compatibility được kiểm tra, rollback/stop condition rõ |
| **Before enabling traffic** | Backfill/verification xong, canary/flag/monitoring sẵn sàng |
| **During rollout** | Theo dõi lỗi, fallback, business metrics và consumer version |
| **Before contract/drop** | Không còn consumer cũ, parity/backup đã xác nhận, rollback implications được chấp nhận |
| **After release** | Follow-up được giao owner, trigger và review date |

Một PR có thể merge sau khi code và tests an toàn, nhưng deploy bị giữ cho tới khi migration hoàn tất. Ngược lại, nếu pipeline tự động deploy ngay khi merge, điều kiện release phải được bảo đảm trước merge hoặc qua gate tương ứng.

### 7.1. Không dùng “sẽ theo dõi” nếu không có cách theo dõi

Một rủi ro chỉ có thể chuyển sang monitoring khi xác định:

- Metric/log/trace nào sẽ phát hiện.
- Ai xem và phản ứng.
- Ngưỡng nào cần pause/rollback.
- Khoảng thời gian cần quan sát.
- Cách xác định affected users/records.
- Hành động khi alert xảy ra.

Nếu không có các yếu tố này, “theo dõi sau” chỉ là hy vọng.

## 8. Cách viết review comment có thể hành động

Một comment hữu ích thường có bốn phần:

1. **Observation:** vị trí/hành vi cụ thể.
2. **Impact:** điều gì có thể xảy ra.
3. **Evidence/contract:** test, input, log hoặc quy tắc hỗ trợ nhận định.
4. **Request:** sửa gì hoặc cần xác nhận điều gì.

### 8.1. Comment blocker tốt

> **Blocking:** Điều kiện này cho phép hủy đơn tại đúng thời điểm hết hạn. Contract của cancellation policy quy định `now >= deadline` là hết hạn. Hãy đổi boundary và thêm test tại đúng deadline trước khi merge.

Comment này có vị trí, contract, hậu quả và hành động rõ.

### 8.2. Comment follow-up tốt

> **Follow-up:** `OrderService` đang chứa cả mapping persistence và policy hủy đơn. PR này chỉ thêm mapping mới nên chưa cần tách toàn class. Tạo task chuyển policy ra domain service trước lần thay đổi cancellation tiếp theo; owner: Order team.

Follow-up có vấn đề, phạm vi, lý do trì hoãn, trigger và owner.

### 8.3. Comment monitoring tốt

> **Monitor before enabling the new reader:** Trong rollout, ghi metric số lần fallback từ `cancellation_deadline_ms` sang field cũ theo app version. Chỉ bật 100% khi mismatch bằng 0 và không còn writer cũ trong khoảng quan sát đã thống nhất. Order on-call chịu trách nhiệm pause rollout nếu mismatch xuất hiện.

Monitoring nêu metric, gate, owner và hành động.

### 8.4. Comment chưa đủ rõ

- “Code này xấu.”
- “Nên clean up.”
- “Có thể dùng pattern tốt hơn.”
- “TODO sau.”
- “Cần test thêm.”
- “Không thích cách đặt tên này.”

Hãy chuyển thành câu mô tả tác động. Ví dụ “cần test thêm” nên nói test nào, boundary nào và rủi ro nào chưa được kiểm tra.

### 8.5. Phân biệt câu hỏi với yêu cầu

Nếu chưa rõ `cancellationDeadlineMs` có thể là `null` hay không:

> **Question:** `cancellationDeadlineMs` có thể là `null` cho đơn không có hạn hủy không? Nếu có, caller mới cần giữ semantics đó; hiện tại mapper đang chuyển `null` thành `0`.

Nếu contract xác nhận `null` hợp lệ, comment trở thành blocker với yêu cầu cụ thể. Nếu không, tác giả có thể giải thích invariant và bổ sung validation.

## 9. Theo dõi code smell mà không làm backlog thành bãi chứa

Một follow-up tốt phải đủ thông tin để một người khác hiểu vì sao cần làm sau.

### 9.1. Trường thông tin tối thiểu

| Trường | Nội dung |
| --- | --- |
| Title | Vấn đề cụ thể, không chỉ tên smell |
| Location | Module/file/flow liên quan |
| Evidence | PR, test, incident, metric hoặc caller |
| Impact | Rủi ro/chi phí nếu giữ nguyên |
| Scope | Phần cần sửa và phần không cần sửa |
| Owner | Team hoặc người chịu trách nhiệm |
| Trigger | Feature, incident, threshold hoặc dependency change |
| Acceptance | Bằng chứng cho thấy đã giải quyết |
| Review date | Ngày xem lại nếu chưa có trigger rõ |

### 9.2. Ví dụ follow-up tốt

**Tiêu đề:** Tách cancellation policy khỏi OrderService trước khi thêm rule theo khu vực.

- **Location:** Order domain, API và expiration worker.
- **Evidence:** Cùng policy đang được gọi qua hai adapter; PR hiện tại không làm thay đổi policy.
- **Impact:** Khi thêm rule theo khu vực, hai caller có nguy cơ diverge.
- **Scope:** Tách policy thuần và chuyển hai caller; giữ HTTP mapping trong API.
- **Owner:** Order team.
- **Trigger:** Feature cancellation-by-region được đưa vào sprint.
- **Acceptance:** Một policy quyết định eligibility; API và worker dùng cùng contract; boundary tests pass.
- **Review date:** Trước khi bắt đầu feature trigger.

### 9.3. Ví dụ follow-up yếu

> “Refactor OrderService vì Large Class.”

Không biết trách nhiệm nào đang trộn, vấn đề gây hậu quả gì, ai làm và khi nào cần. Mục này dễ bị quên hoặc biến thành refactor vô hạn.

### 9.4. Gộp follow-up trùng nhau

Nếu nhiều PR tạo cùng một task, hãy liên kết với một backlog item thay vì tạo nhiều ticket. Ghi thêm caller/incident mới vào evidence. Không dùng follow-up để thay thế việc sửa bug mới phát sinh.

## 10. Monitoring sau release: điều kiện để chấp nhận rủi ro tạm thời

Monitoring phù hợp khi behavior có thể được quan sát và rollback/mitigate được. Nó không thay thế correctness test hoặc security control.

### 10.1. Ví dụ theo dõi migration

Một PR thêm cột mới và compatibility reader. Có thể merge sau khi code/test an toàn, nhưng chỉ bật reader mới khi:
- Backfill hoàn tất.
- Query mismatch trả 0.
- Old writer đã drain.
- Metric fallback có dashboard.
- On-call biết cách pause.
- Rollback path còn hoạt động.

### 10.2. Ví dụ theo dõi hiệu năng

Một query mới có thể tăng latency nhẹ. Nếu có benchmark đại diện và canary:
- Ghi p50/p95/p99 baseline.
- Theo dõi query count và DB load.
- Xác định ngưỡng rollback trước rollout.
- Theo dõi theo endpoint/tenant, không chỉ toàn hệ thống.
- Có người phản ứng nếu vượt ngưỡng.

Nếu query có thể gây lock toàn bảng hoặc timeout nghiêm trọng, không nên merge với hy vọng production sẽ cho biết.

### 10.3. Ví dụ theo dõi consumer API cũ

Khi thêm field mới nhưng vẫn giữ field cũ, có thể ghi usage theo client version. Chỉ xóa field cũ sau deprecation window, xác nhận partner/mobile consumer và kiểm tra các job định kỳ.

### 10.4. Monitoring có thời hạn

Một metric fallback không nên bị theo dõi mãi mà không có quyết định. Ghi:
- Ngày bắt đầu.
- Cửa sổ quan sát.
- Điều kiện hoàn tất.
- Điều kiện rollback.
- Owner.
- Quyết định cuối: contract, extend với lý do, hoặc xử lý consumer còn lại.

## 11. Áp dụng với các code smell thường gặp

### 11.1. Long Method

**Sửa ngay khi:**
- Nhánh mới làm thay đổi thứ tự transaction/authorization.
- Method khiến behavior mới không thể test và đang che một lỗi.
- Thêm branch tạo side effect không kiểm soát.
- Một đoạn mới cần được tách để khóa contract hoặc rollback an toàn.

**Theo dõi sau khi:**
- Method dài đã tồn tại, PR không làm nó khó hiểu hơn.
- Behavior ổn định, có test và không có feature sắp chạm.
- Tách method ngay sẽ tạo diff rộng không cần thiết.

### 11.2. Large Class

**Sửa ngay khi:**
- PR thêm trách nhiệm mới làm thay đổi một class và class không còn bảo vệ invariant.
- Một thay đổi persistence vô tình tác động policy hoặc side effect.
- Ownership không rõ dẫn đến ghi dữ liệu sai.

**Theo dõi sau khi:**
- Class lớn nhưng PR chỉ sửa một adapter cô lập.
- Tách class không cần thiết cho mục tiêu hiện tại và có thể làm API graph phức tạp hơn.

### 11.3. Duplicate Code

**Sửa ngay khi:**
- PR tạo thêm bản sao của một policy nhạy cảm.
- Hai bản sao vừa bị thay đổi nhưng cho kết quả khác nhau.
- Một bản sao mới bỏ sót validation hoặc security check.

**Theo dõi sau khi:**
- Clone cũ nằm ở hai bounded context có contract riêng.
- Đoạn lặp là boilerplate/generated code được quản lý ở nguồn.
- Gộp sẽ tạo coupling sai và chưa có nhu cầu chia sẻ.

### 11.4. Feature Envy

**Sửa ngay khi:**
- Logic mới truy cập dữ liệu của object khác và bỏ qua invariant/authorization mà object owner phải bảo vệ.
- Caller tự tính lại policy và có thể tạo trạng thái không hợp lệ.

**Theo dõi sau khi:**
- Một method dùng nhiều field của object khác nhưng đó là read-only projection có chủ đích.
- Chuyển method sẽ làm dependency ngược hoặc phá boundary module.

### 11.5. Shotgun Surgery

**Sửa ngay khi:**
- PR thay đổi một policy nhưng bỏ sót một caller đang hoạt động.
- Migration cần cập nhật nhiều writer/reader nhưng chỉ chuyển một phần không có compatibility.
- Một change set cho thấy một rule mới bị sao chép ở nhiều nơi.

**Theo dõi sau khi:**
- Nhiều module cùng thay đổi vì một API version bump đã được quản lý.
- Chưa có bằng chứng rằng các thay đổi đó cùng một lý do nghiệp vụ.
- Có thể ghi debt item để tập trung owner/contract ở lần feature tiếp theo.

## 12. Ví dụ review hoàn chỉnh: PR thêm cancellation deadline mới

Giả sử PR:
- Thêm `cancellationDeadlineMs` vào domain model.
- Thêm cột database mới.
- Cập nhật API response.
- Giữ lại `cancelUntilMs` cho client cũ.
- Thêm một worker mới đọc cột mới.
- Chưa xóa cột cũ.

Reviewer phát hiện các vấn đề sau:

| Phát hiện | Quan hệ với PR | Tác động | Quyết định |
| --- | --- | --- | --- |
| Backfill chưa chạy nhưng worker mới đọc cột mới trực tiếp | Introduced | Worker bỏ qua deadline của row cũ | Blocker trước khi bật worker |
| API response mới giữ field cũ và thêm field mới từ cùng domain value | Đúng mục tiêu | Tương thích | Chấp nhận |
| `OrderService` là Large Class từ trước | Unrelated | Chi phí bảo trì tương lai | Follow-up |
| Một test thiếu case đúng tại deadline | Liên quan behavior mới | Không khóa boundary | Must fix trước merge |
| Dashboard chưa có metric fallback | Thiếu điều kiện rollout | Không biết còn dùng path cũ | Trước khi enable reader |
| Tên biến `d` chưa rõ | Diff local | Tác động thấp | Suggestion/nit |
| Partner integration chưa xác nhận đã chuyển | External consumer | Có thể cần field cũ lâu hơn | Không drop field; follow-up xác nhận owner |

### 12.1. Comment review mẫu

**Blocker — dữ liệu:**

> Worker mới đang đọc `cancellation_deadline_ms`, nhưng PR chưa bảo đảm row hiện có được backfill và writer cũ chưa bị drain. Worker có thể nhận `NULL` cho đơn đang có deadline. Hãy giữ reader tương thích hoặc chặn worker mới cho tới khi backfill/parity đạt điều kiện đã nêu.

**Must fix — behavior:**

> Thêm test ở đúng mốc deadline. Policy hiện tại từ chối khi `now >= deadline`; test mới chỉ kiểm tra trước deadline nên chưa bảo vệ boundary.

**Follow-up — cấu trúc:**

> `OrderService` vẫn chứa mapping và orchestration từ trước PR. Thay đổi hiện tại không làm tăng trách nhiệm đó; tạo task tách persistence mapper trước feature tiếp theo cần thay schema.

**Monitor before rollout:**

> Trước khi chuyển 100% reader, thêm metric fallback/mismatch theo worker version và đặt điều kiện pause. Không cần chặn merge nếu rollout gate đảm bảo worker mới chưa nhận traffic trước khi dữ liệu đạt parity.

**Question — consumer ngoài:**

> Partner webhook có còn đọc `cancelUntilMs` không? Vui lòng xác nhận owner và deprecation window trước khi lên kế hoạch contract field cũ.

### 12.2. Kết quả review

PR có thể được merge khi:
- Reader mới không thể chạy trên dữ liệu chưa migrate.
- Behavior boundary có test.
- API contract additive vẫn tương thích.
- Điều kiện deploy/rollout được ghi rõ.
- Các follow-up có owner và trigger.

Cột cũ vẫn tồn tại sau merge. Việc xóa nó là một bước contract riêng, chỉ thực hiện sau khi consumer cũ đã chuyển.

## 13. Các lỗi thường gặp trong review và duy trì

### 13.1. Chặn PR vì mọi code smell

Yêu cầu refactor toàn bộ module làm tăng diff, review effort và regression risk. Chỉ chặn khi smell gắn với rủi ro của thay đổi hiện tại.

### 13.2. Bỏ qua vấn đề vì “đây là code cũ”

Nếu PR mở rộng đường truy cập hoặc làm bug cũ ảnh hưởng người dùng mới, vấn đề đã liên quan đến release. Đánh giá theo tác động, không chỉ lịch sử.

### 13.3. Comment không nói mức độ

“Please fix” có thể khiến tác giả không biết đó là blocker hay suggestion. Dùng nhãn nhất quán và nói rõ merge/deploy condition.

### 13.4. Follow-up không có owner

Một task không có owner, trigger hoặc acceptance criteria thường không được xử lý. Ghi đủ thông tin và liên kết với PR.

### 13.5. Chuyển sang monitoring mà không có alert

Nếu không ai xem metric, không có ngưỡng dừng hoặc không có rollback, monitoring chỉ là lời hứa. Thiết lập runbook trước rollout.

### 13.6. Yêu cầu test không liên quan

Không yêu cầu tăng coverage toàn module khi chỉ một branch thay đổi. Chỉ ra behavior, boundary hoặc failure path cần được khóa.

### 13.7. Refactor lẫn behavior change

Một PR vừa đổi policy, vừa đổi schema, vừa đổi tên và tách class làm khó xác định regression. Tách các chiều thay đổi hoặc trình bày rõ test/rollout cho từng phần.

### 13.8. Đóng review dựa trên cảm giác

“Nhìn có vẻ ổn” không đủ cho migration hoặc payment. Dùng test, query verification, contract matrix và rollout evidence tương ứng với rủi ro.

### 13.9. Không quay lại follow-up

Follow-up phải được xem lại khi trigger xảy ra. Nếu feature trigger đã bắt đầu nhưng task vẫn chưa được lên kế hoạch, cần đánh giá lại rủi ro thay vì để ticket nằm mãi.

## 14. Checklist review trước khi quyết định

### 14.1. Vấn đề và diff

- [ ] Xác định issue được tạo ra, làm nặng thêm, làm lộ hay không liên quan.
- [ ] Đọc caller và contract liên quan.
- [ ] Xác định behavior, data và side effects bị ảnh hưởng.
- [ ] Phân biệt lỗi thực tế với preference hoặc smell chưa gây hậu quả.

### 14.2. Tác động và khả năng phục hồi

- [ ] Correctness và boundary cases.
- [ ] Security, authorization và tenant isolation.
- [ ] Data integrity, migration và rollback.
- [ ] API/event compatibility.
- [ ] Concurrency, idempotency và retry.
- [ ] Performance và operational behavior.
- [ ] Khả năng phát hiện lỗi trước khi hậu quả lan rộng.

### 14.3. Test và rollout

- [ ] Test mới khóa behavior quan trọng.
- [ ] Có test failure path và side effect khi cần.
- [ ] Có compatibility matrix nếu nhiều version cùng chạy.
- [ ] Có migration verification và stop condition.
- [ ] Monitoring có metric, owner, threshold và rollback action.
- [ ] Follow-up có owner, trigger và acceptance criteria.

### 14.4. Phạm vi và giao tiếp

- [ ] Diff nhỏ nhất đủ giải quyết rủi ro.
- [ ] Không gộp cleanup không liên quan.
- [ ] Comment nêu observation, impact, evidence và request.
- [ ] Ghi rõ blocker hay non-blocking.
- [ ] Vấn đề bị trì hoãn đã được ghi nhận đúng nơi.
- [ ] Người chịu trách nhiệm hiểu điều kiện trước merge/deploy/contract.

## 15. Workflow review từ phát hiện đến quyết định

```mermaid
flowchart TD
    A["Phát hiện vấn đề trong diff hoặc code xung quanh"] --> B["Xác minh bằng contract, caller, test hoặc dữ liệu"]
    B --> C["Xác định introduced / worsened / exposed / unrelated"]
    C --> D["Đánh giá impact, likelihood, detectability, reversibility"]
    D --> E{"Rủi ro có thể chấp nhận ở mốc tiếp theo?"}
    E -- "Không" --> F["Block: yêu cầu sửa/mitigate và test"]
    E -- "Có, nhưng cần điều kiện" --> G["Follow-up hoặc monitoring có owner/trigger"]
    E -- "Không có lợi ích đáng kể" --> H["Suggestion/nit hoặc không yêu cầu"]
    F --> I["Xác minh lại behavior và rollout condition"]
    G --> J["Tạo task/metric/alert và thời điểm xem lại"]
    I --> K["Review lại diff và quyết định merge/deploy"]
    J --> L["Theo dõi, xử lý trigger, đóng hoặc nâng mức ưu tiên"]
```

### Bước 1 — Xác minh issue

Đọc đủ function, caller và contract. Tái hiện bằng test hoặc chỉ ra input/transition gây lỗi. Nếu chưa chắc, đặt câu hỏi.

### Bước 2 — Xác định quan hệ với diff

Ghi issue là introduced, worsened, exposed hay unrelated. Nếu issue cũ ảnh hưởng đường đi mới, đánh giá như rủi ro của release hiện tại.

### Bước 3 — Đánh giá hậu quả

Xem impact, likelihood, detectability, reversibility và mitigation. Với security/data loss, dùng ngưỡng nghiêm ngặt hơn.

### Bước 4 — Chọn mốc xử lý

- Before merge nếu code mới không an toàn.
- Before deploy nếu cần migration/config/rollback.
- Before traffic enable nếu cần backfill/canary/monitoring.
- Follow-up nếu rủi ro có thể chấp nhận và có owner/trigger.
- Không yêu cầu nếu chỉ là preference không tạo lợi ích rõ.

### Bước 5 — Viết comment cụ thể

Nêu vị trí, contract, tác động và hành động. Tránh bắt tác giả đoán reviewer muốn gì.

### Bước 6 — Giữ phạm vi sửa hợp lý

Sửa nguyên nhân của rủi ro. Nếu cần refactor rộng, tách thành bước độc lập hoặc follow-up có acceptance criteria.

### Bước 7 — Xác minh sau sửa

Đọc lại diff, chạy test phù hợp, kiểm tra migration/compatibility và xem comment đã được giải quyết bằng bằng chứng chưa.

### Bước 8 — Thiết lập follow-up/monitoring

Giao owner, trigger, review date, metric và stop condition. Theo dõi đến khi quyết định được đóng.

## 16. Bài tập vận dụng

### Bài tập A — Long Method cũ

PR sửa một lỗi typo trong một method 200 dòng. Reviewer muốn tách toàn bộ method thành sáu class. Nên quyết định thế nào?

*Gợi ý:* Nếu typo không liên quan đến cấu trúc và behavior có thể test, không tự động mở rộng scope. Ghi follow-up nếu method thực sự gây chi phí thay đổi có bằng chứng.

### Bài tập B — Duplicate Code mới trong policy

PR thêm bản sao của logic kiểm tra quyền truy cập ở một endpoint mới. Endpoint cũ và mới có thể lệch policy. Có nên để follow-up?

*Gợi ý:* Nếu đây là cùng policy bảo mật và bản sao mới có thể diverge, yêu cầu dùng một guard/owner chung hoặc chứng minh contract riêng trước merge.

### Bài tập C — Nợ cũ trở thành đường truy cập mới

Một hàm cũ không kiểm tra tenant, trước đây chỉ được gọi nội bộ. PR thêm route public gọi hàm đó. Issue là old debt hay blocker?

*Gợi ý:* Nó đã được đưa vào đường đi mới. Yêu cầu authorization guard và test isolation trước khi mở route.

### Bài tập D — Naming chưa rõ

Một biến tên `d` được dùng trong một phép tính nội bộ ngắn. Không có bug hoặc nhầm đơn vị. Có nên block?

*Gợi ý:* Không. Có thể suggestion/nit nếu đổi tên giúp hiểu; tránh chặn merge vì sở thích.

### Bài tập E — Migration chưa có parity metric

PR thêm cột mới và backfill, nhưng không có cách xác nhận mismatch. Có thể merge không?

*Gợi ý:* Phụ thuộc deploy gate. Nếu migration có thể chạy nhưng reader mới chưa bật, có thể merge code additive; trước khi enable traffic phải có verification và stop condition. Nếu merge tự động deploy/bật reader, điều kiện phải đạt trước merge.

### Bài tập F — Test thiếu failure path

PR thêm dual-write hai cột trong một transaction nhưng chỉ test success. Database transaction đảm bảo rollback cả hai khi lỗi giữa chừng. Cần test gì?

*Gợi ý:* Test lỗi ở statement thứ hai và xác nhận transaction không để lại trạng thái lệch; kiểm tra error propagation và retry semantics.

### Bài tập G — Performance chưa đo

Reviewer nghĩ một vòng lặp mới có thể chậm nhưng không có benchmark và input thực tế nhỏ. Nên yêu cầu tối ưu ngay?

*Gợi ý:* Đề xuất đo hoặc ghi follow-up nếu không có evidence regression. Nếu benchmark/production metric cho thấy latency vượt SLO, đánh giá lại như blocker/release risk.

### Bài tập H — Partner chưa chuyển API

PR thêm field mới và giữ field cũ. Partner chưa xác nhận lịch chuyển. Có thể merge?

*Gợi ý:* Có thể merge additive contract nếu field cũ vẫn hoạt động. Không xóa field cũ; ghi owner, deprecation window và cách đo usage/confirm partner trước contract.

### Bài tập I — Monitoring không có owner

Tác giả đề nghị “deploy rồi xem log” cho một thay đổi có thể ảnh hưởng worker. Điều gì còn thiếu?

*Gợi ý:* Metric cụ thể, dashboard/alert, owner/on-call, threshold, thời gian quan sát và hành động pause/rollback. Nếu chưa có, không bật traffic dựa trên monitoring mơ hồ.

### Bài tập J — Smell gắn với lỗi mới

Một Large Class cũ chứa cả persistence và policy. PR thêm một branch mới nhưng branch đó bỏ qua transaction boundary và ghi trạng thái nửa chừng. Cần làm gì?

*Gợi ý:* Sửa transaction/behavior nguy hiểm trong PR. Có thể tách phần policy cần thiết để kiểm thử; refactor toàn class có thể follow-up.

### Bài tập K — Bug cũ nhưng release sắp tới

Reviewer phát hiện một lỗi cũ trong luồng được release hiện tại bật cho tất cả tenant. PR không tạo lỗi nhưng làm rollout rộng hơn. Có thể ghi follow-up?

*Gợi ý:* Đánh giá lại exposure. Nếu release mở rộng tác động đáng kể, cần fix hoặc mitigation trước khi bật traffic; lịch sử cũ không miễn rủi ro hiện tại.

### Bài tập L — Comment mơ hồ

Reviewer viết “please add more tests”. Tác giả hỏi cần test gì. Làm sao viết lại?

*Gợi ý:* Nêu behavior/contract, boundary hoặc failure path cụ thể và hậu quả nếu không được test. Ví dụ: đúng tại deadline, retry sau partial failure hoặc tenant khác.

### Phiếu quyết định review

```text
PR/change:                    Mục tiêu và phạm vi
Issue:                        Vị trí, behavior hoặc smell
Relation to diff:             Introduced / worsened / exposed / unrelated
Evidence:                     Test, contract, caller, log, query, history
Impact:                       Correctness, security, data, API, operations
Likelihood/exposure:          Điều kiện và phạm vi xảy ra
Detectability:                Test, metric, alert, reconciliation
Reversibility:                Rollback, restore, compensation
Decision:                     Block / before deploy / monitor / follow-up / nit
Required action:               Thay đổi cụ thể hoặc câu hỏi cần xác nhận
Acceptance:                    Test hoặc bằng chứng hoàn tất
Owner:                         Team/người chịu trách nhiệm
Trigger/review date:            Feature, incident, threshold hoặc ngày
Monitoring:                    Metric, threshold, on-call, rollback action
Merge condition:                Điều kiện rõ để tiếp tục
Release condition:              Điều kiện trước khi bật traffic
```

## Ghi nhớ

**Sửa trong thay đổi hiện tại khi diff tạo ra hoặc làm tăng rủi ro không thể chấp nhận; theo dõi sau khi vấn đề có thể được quản lý bằng owner, trigger và guardrail rõ ràng.** Xác định issue là introduced, worsened, exposed hay unrelated; đánh giá tác động, khả năng xảy ra, detectability, reversibility và mitigation. Correctness, security, data integrity, compatibility và rollback không được đẩy sang backlog chỉ vì code nằm trong module cũ. Ngược lại, Long Method, Large Class, Duplicate Code hoặc naming chưa tối ưu không tự động là blocker nếu chưa có tác động liên quan. Viết comment có observation, impact, evidence và request; tạo follow-up có owner/acceptance; chỉ dùng monitoring khi có metric, threshold, thời gian quan sát và hành động phản ứng. Review tốt giữ được **thay đổi hiện tại an toàn, phạm vi sửa vừa đủ và vấn đề còn lại có người chịu trách nhiệm đến khi được giải quyết**.
