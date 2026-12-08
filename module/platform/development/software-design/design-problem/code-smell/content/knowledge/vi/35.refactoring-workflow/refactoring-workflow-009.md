# Hoàn tác hoặc điều chỉnh hướng khi bằng chứng không ủng hộ giả thuyết

Một nhóm refactor module tính phí giao hàng với giả thuyết: “Gom toàn bộ quy tắc shipping vào một ShippingPolicy sẽ giảm số nơi phải sửa và giúp thêm vùng giao hàng nhanh hơn.” Sau khi triển khai, test unit của policy đều xanh, nhưng hai thay đổi thực tế tiếp theo lại cần sửa nhiều adapter, thêm mapping ở từng caller và điều chỉnh fixture phức tạp. Một số review cho thấy policy mới đang sở hữu cả lựa chọn carrier lẫn cách trình bày phí trên hóa đơn, dù các quyết định này có owner khác nhau.

Nhóm có thể tiếp tục thêm abstraction để làm thiết kế mới hoạt động, nhưng bằng chứng hiện tại không ủng hộ giả thuyết ban đầu. Việc cần làm là dừng mở rộng, xác định giả thuyết nào sai, rồi chọn một hướng có thể kiểm chứng: sửa lỗi triển khai, thu hẹp phạm vi policy, chuyển một phần trách nhiệm về đúng owner, tắt rollout hoặc hoàn tác refactor.

Bài **“Hoàn tác hoặc điều chỉnh hướng khi bằng chứng không ủng hộ giả thuyết”** thuộc chương **Quy trình tái cấu trúc** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; sau đó kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn kỹ thuật refactoring phù hợp.

**Sau bài học**, người học có thể viết giả thuyết refactoring có thể kiểm chứng; phân biệt giả thuyết sai, lỗi triển khai và bằng chứng chưa đủ; đặt điều kiện dừng trước khi thay đổi; lựa chọn giữa forward-fix, pivot, disable và revert; bảo toàn dữ liệu, thay đổi của người khác và contract đang được sử dụng; rồi ghi lại kết quả để điều chỉnh quyết định tiếp theo.

## 1. Refactoring là một giả thuyết, không phải lời hứa

Khi bắt đầu refactor, nhóm thường có một nhận định về nguyên nhân của chi phí bảo trì:

- “Cùng một quy tắc đang được triển khai ở nhiều nơi.”
- “Một class thay đổi vì nhiều lý do độc lập.”
- “Một method quá dài khiến người sửa bỏ sót nhánh.”
- “Một module phụ thuộc vào dữ liệu của object khác nhiều hơn dữ liệu của chính nó.”
- “Một chuỗi gọi làm caller phải hiểu cấu trúc nội bộ.”

Nhận định này là **giả thuyết về nguyên nhân**. Refactoring là một can thiệp nhằm thay đổi cấu trúc để giảm chi phí hoặc rủi ro được dự đoán.

Một giả thuyết tốt phải nối được ba phần:

1. **Vấn đề quan sát được:** công việc thay đổi đang tốn kém hoặc có lỗi gì?
2. **Nguyên nhân được cho là:** cấu trúc nào tạo ra chi phí đó?
3. **Kết quả dự kiến:** sau refactor, bằng chứng nào sẽ thay đổi?

Ví dụ:

> Vì ba luồng checkout tự tính ngưỡng miễn phí giao hàng, thay đổi ngưỡng thường phải sửa nhiều nơi và có nguy cơ không đồng nhất. Nếu đưa quyết định về một ShippingPolicy có contract nhỏ, một thay đổi ngưỡng sẽ chỉ cần cập nhật policy và test của nó; các consumer sẽ dùng cùng kết quả. Ta sẽ kiểm chứng bằng các yêu cầu thay đổi shipping tiếp theo, số decision site, change surface, rework và regression.

Giả thuyết này có thể bị bác bỏ. Có thể ba luồng thực ra áp dụng ba điều khoản khác nhau; có thể policy chung cần biết quá nhiều context; hoặc chi phí chính nằm ở integration contract chứ không nằm ở duplicate rule.

**Mục tiêu không phải chứng minh quyết định refactor ban đầu là đúng. Mục tiêu là tìm cấu trúc phù hợp với bằng chứng hiện có.**

## 2. Viết tiêu chí thành công trước khi sửa

Nếu chỉ đánh giá sau khi hoàn tất, nhóm dễ chọn tiêu chí thuận tiện với kết quả đã có. Hãy ghi tiêu chí trước refactor hoặc trước mỗi giai đoạn can thiệp.

Một bản ghi giả thuyết có thể gồm:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| Problem statement | Công việc thực tế nào đang tốn thời gian hoặc gây lỗi? |
| Current evidence | Ticket, PR, test, incident hoặc review nào cho thấy vấn đề? |
| Root-cause hypothesis | Cấu trúc nào được cho là nguyên nhân? |
| Proposed change | Sẽ di chuyển, tách hoặc gom trách nhiệm nào? |
| Expected outcome | Hành vi thay đổi của công việc bảo trì được dự đoán ra sao? |
| Measures | Sẽ đo thời gian, change surface, rework, regression hay chỉ số nào? |
| Guardrails | Hành vi, API, dữ liệu và performance nào phải được giữ? |
| Stop conditions | Bằng chứng nào khiến nhóm dừng hoặc đổi hướng? |
| Rollback/pivot plan | Có thể tắt, revert hoặc chuyển sang thiết kế nhỏ hơn như thế nào? |

### Ví dụ tiêu chí

- Một rule chỉ có một owner chịu trách nhiệm quyết định.
- Caller không tự tính lại rule.
- Thay đổi threshold không phải sửa nhiều implementation.
- Test xác nhận các boundary cases và các consumer quan trọng.
- Không tăng regression hoặc incident liên quan.
- Active effort của các change tương đương giảm sau một số quan sát đủ phù hợp.

Không cần đặt mục tiêu “mọi metric đều phải giảm”. Một refactor có thể tăng số test hoặc số dòng code vì bổ sung contract rõ hơn, nhưng vẫn giảm rủi ro. Chỉ số phải phản ánh mục tiêu của thay đổi.

## 3. Phân biệt ba tình huống trước khi quyết định

Khi kết quả không như mong đợi, đừng lập tức kết luận toàn bộ hướng refactor sai. Trước hết phân loại vấn đề.

| Tình huống | Dấu hiệu | Hành động đầu tiên |
| --- | --- | --- |
| **Lỗi triển khai** | Ý tưởng và ranh giới có vẻ phù hợp, nhưng code sai, thiếu test hoặc wiring sai. | Sửa implementation trong phạm vi nhỏ, chạy lại test. |
| **Giả thuyết/ranh giới sai** | Nhiều yêu cầu thực tế cho thấy abstraction không khớp owner hoặc workflow. | Thu hẹp, chuyển trách nhiệm hoặc chọn thiết kế khác. |
| **Bằng chứng chưa đủ** | Mẫu quá ít, yêu cầu không tương đương, dữ liệu thiếu hoặc có yếu tố gây nhiễu. | Giữ thay đổi ở phạm vi an toàn, thu thêm bằng chứng hoặc chạy pilot. |

### Ví dụ

- Policy đúng owner nhưng một caller vẫn dùng công thức cũ: có thể là lỗi migration/implementation.
- Mỗi vùng giao hàng có điều khoản hợp đồng và owner riêng, không có một rule chung: giả thuyết “một policy cho tất cả” có thể sai.
- Mới có một ticket sau refactor: chưa đủ dữ liệu để kết luận thời gian bảo trì đã giảm.

**Không dùng “chưa thấy cải thiện” như bằng chứng chắc chắn rằng refactor thất bại**, và cũng không dùng test xanh để khẳng định giả thuyết đúng. Test xanh chỉ cho biết các hành vi đã được kiểm tra đang đạt.

## 4. Dùng bằng chứng nào để quyết định?

Bằng chứng nên đến từ nhiều nguồn có thể đối chiếu:

### 4.1. Hành vi và test

- Characterization tests có còn xác nhận hành vi trước refactor không?
- Contract tests có xác nhận các caller dùng cùng policy không?
- Có test nào phải mock quá nhiều collaborator sau khi tách?
- Regression xuất hiện ở luồng nào, do rule sai hay do tích hợp sai?
- Test thất bại có chỉ ra defect cụ thể hay chỉ phản ánh thay đổi contract hợp lệ?

### 4.2. Công việc thay đổi thật

- Một yêu cầu cùng loại phải sửa bao nhiêu module?
- Kỹ sư mất bao nhiêu thời gian để tìm đúng owner?
- Review có phải yêu cầu thêm abstraction hoặc giải thích nhiều hơn?
- Có follow-up fixes vì bỏ sót caller hoặc sai giả định?
- Thay đổi tiếp theo có sử dụng được cấu trúc mới hay phải đi vòng qua cấu trúc cũ?

### 4.3. Lịch sử và quan hệ thay đổi

- Các file mới có luôn thay đổi cùng nhau không?
- Một policy mới có kéo theo sửa ở các domain không liên quan?
- Có nhiều commit sửa lại cùng một ranh giới ngay sau refactor?
- Các nhóm owner có đồng ý rằng module mới thuộc trách nhiệm của họ?

### 4.4. Quan sát định tính

- Người thực hiện có tìm thấy điểm sửa nhanh hơn không?
- Reviewer có giải thích được tại sao thay đổi an toàn không?
- Kỹ sư mới có hiểu contract mà không cần người viết refactor hướng dẫn không?
- Có một abstraction mới chỉ làm forwarding mà không bảo vệ quyết định nào không?

Không một nguồn đơn lẻ nào đủ. Ghép test, code review, lịch sử PR, incident và công việc thay đổi thực tế để xác định nguyên nhân.

## 5. Đặt điều kiện dừng và ngưỡng quyết định

Điều kiện dừng giúp nhóm tránh sunk-cost fallacy: tiếp tục đầu tư chỉ vì đã bỏ nhiều công vào thiết kế mới.

Một điều kiện dừng không nhất thiết là con số tuyệt đối. Có thể là tín hiệu cụ thể:

- Policy mới cần phụ thuộc vào dữ liệu của ba domain không liên quan.
- Caller phải truyền nhiều cờ để điều khiển nhánh nội bộ.
- Một thay đổi đơn giản cần sửa nhiều wrapper/adapter hơn trước.
- Test policy không thể chạy độc lập vì phải dựng database, payment hoặc notification.
- Một invariant bị sở hữu ở cả aggregate và service.
- Regression cho thấy refactor đã làm thay đổi behavior ngoài phạm vi dự kiến.
- Hai yêu cầu thực tế liên tiếp cho thấy các rule được cho là chung thực ra có owner/contract khác nhau.

### Ma trận quyết định

| Bằng chứng | Hướng phù hợp |
| --- | --- |
| Ranh giới hợp lý, code có defect cục bộ | **Forward-fix**: sửa lỗi triển khai. |
| Ranh giới quá rộng nhưng một phần vẫn có giá trị | **Pivot**: thu hẹp scope hoặc chuyển owner. |
| Chưa đủ quan sát, thay đổi vẫn an toàn và có thể giới hạn | **Hold/pilot**: dừng mở rộng, thu thêm dữ liệu. |
| Rollout gây regression và có đường quay lại an toàn | **Disable/rollback**: tắt hoặc revert phần thay đổi. |
| Contract/data đã thay đổi, revert sẽ gây mất dữ liệu hoặc không tương thích | **Forward recovery**: sửa theo hướng tiến, migration/compensation có kiểm soát. |

Không dùng một ngưỡng như “sau hai PR phải giảm 20%” cho mọi hệ thống. Chọn ngưỡng dựa trên tần suất change, mức rủi ro và chi phí quan sát.

## 6. Phân biệt revert, rollback, disable và pivot

Các từ này thường được dùng thay nhau nhưng có ý nghĩa khác:

| Hành động | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| **Revert commit** | Tạo commit mới đảo ngược một thay đổi đã ghi vào lịch sử. | Thay đổi đã merge/chia sẻ và cần đảo code. |
| **Rollback deployment** | Triển khai lại phiên bản ứng dụng trước. | Bản release mới gây sự cố và phiên bản trước còn tương thích với dữ liệu hiện tại. |
| **Disable feature/flag** | Tắt một hành vi mới qua cấu hình/flag. | Có flag và đường code cũ còn hoạt động an toàn. |
| **Pivot/refine** | Giữ phần có giá trị, thay đổi giả thuyết hoặc ranh giới. | Bằng chứng chỉ ra một phần thiết kế sai hoặc quá rộng. |
| **Forward-fix** | Sửa tiếp theo hướng hiện tại hoặc tạo migration tiến lên. | Không thể quay lại an toàn hoặc lỗi là cục bộ. |

Revert source code không tự động rollback database migration, message đã phát, payment đã charge hoặc dữ liệu đã được chuyển đổi. Trước khi chọn hành động, lập bản đồ những gì đã thay đổi ngoài code.

## 7. Khi nào nên revert code?

Revert thường phù hợp khi:

- Thay đổi mới gây regression đáng kể.
- Có thể xác định commit/phạm vi thay đổi rõ.
- Phiên bản trước vẫn tương thích với schema, data và contract hiện tại.
- Chưa phát sinh side effect không thể đảo ngược.
- Test hoặc monitoring cho thấy đường quay lại khôi phục hành vi mong đợi.
- Revert không xóa công việc độc lập của người khác.

### Ví dụ Git

Với commit đã chia sẻ trên branch chung, dùng một commit revert:

~~~bash
# Xem commit và phạm vi thay đổi trước khi đảo.
git show --stat --oneline <commit-sha>

# Tạo commit mới đảo thay đổi đã merge.
git revert <commit-sha>

# Chạy các kiểm tra phù hợp rồi review diff.
git diff --check
git status --short
~~~

Với merge commit, cần xác định mainline parent đúng trước khi revert; không sao chép lệnh với parent mặc định khi chưa hiểu graph.

~~~bash
# Xem các parent của merge commit.
git show --no-patch --pretty=raw <merge-sha>

# Chỉ thực hiện sau khi xác định parent phù hợp.
git revert -m 1 <merge-sha>
~~~

Không dùng reset/force-push để xóa lịch sử đã chia sẻ như cách rollback mặc định. Revert tạo dấu vết kiểm toán và cho phép nhóm hiểu thay đổi đã bị đảo vì lý do gì.

## 8. Khi revert không an toàn

Có những thay đổi không thể đảo đơn giản:

- Database migration đã xóa hoặc biến đổi dữ liệu.
- Event mới đã được consumer xử lý.
- API/event contract mới đã được client sử dụng.
- Payment/refund đã thực hiện ở hệ thống bên ngoài.
- File đã gửi đến người dùng hoặc email đã phát.
- Background job đã thay đổi trạng thái dữ liệu.
- Một phần rollout đã được nhiều tenant sử dụng với cấu hình khác nhau.

Trong trường hợp này, “revert code” có thể khiến phiên bản cũ không đọc được dữ liệu mới hoặc thực hiện side effect lặp. Cần xem xét:

- **Expand/contract migration:** thêm cấu trúc tương thích, chuyển consumer, rồi mới loại bỏ cấu trúc cũ.
- **Compensating action:** tạo hành động nghiệp vụ bù trừ, không giả định có thể xóa tác động đã xảy ra.
- **Forward-fix:** sửa code mới để xử lý dữ liệu hiện tại.
- **Compatibility adapter:** duy trì contract cũ trong thời gian chuyển đổi.
- **Reconciliation:** đối chiếu trạng thái trong hệ thống nội bộ với provider/consumer.

Nếu không có đường quay lại an toàn, đừng gọi hành động là rollback. Ghi rõ đây là forward recovery và kiểm thử migration/compensation.

## 9. Pivot không có nghĩa vứt bỏ toàn bộ refactor

Nhiều lần bằng chứng bác bỏ một phần giả thuyết, không phải toàn bộ. Hãy tìm **phần nào tạo giá trị và phần nào tạo chi phí**.

Ví dụ ShippingPolicy mới:
- Tập trung đúng ngưỡng miễn phí và phí theo vùng.
- Nhưng lại chứa logic chọn carrier, format dòng phí trên hóa đơn và mapping địa chỉ.
- Test policy phải dựng adapter và invoice renderer.
- Thay đổi carrier khiến policy shipping phải sửa dù ngưỡng/biểu phí không đổi.

Một pivot hợp lý có thể:
1. Giữ phần tính phí thuần và versioned tariff.
2. Chuyển lựa chọn carrier về fulfillment policy/service.
3. Chuyển format hóa đơn về presentation/invoice module.
4. Giữ application service điều phối các bước.
5. Viết lại contract tests để xác nhận mỗi owner.

Đây là **thu hẹp ranh giới**, không phải quay lại cấu trúc cũ nguyên trạng.

### Các dạng pivot thường gặp

- **Narrow scope:** chỉ refactor một policy hoặc một use case.
- **Move ownership:** chuyển behavior đến module sở hữu dữ liệu/invariant.
- **Replace abstraction:** bỏ generic framework, dùng module/function cụ thể.
- **Split by lifecycle:** tách query, command, background process hoặc adapter.
- **Preserve old contract:** thêm adapter tạm thời cho consumer chưa thể chuyển.
- **Change sequence:** trước hết thêm characterization tests, sau đó di chuyển behavior từng bước.

## 10. Ví dụ trước/sau: policy quá rộng

Thiết kế ban đầu sau refactor:

~~~ts
type ShippingQuoteInput = Readonly<{
  address: Address;
  order: Order;
  invoiceLocale: string;
}>;

class ShippingPolicy {
  quote(input: ShippingQuoteInput): ShippingQuote {
    const zone = resolveZone(input.address);
    const fee = calculateFee(input.order, zone);
    const carrier = chooseCarrier(input.address, input.order);
    const invoiceLine = formatInvoiceFee(fee, input.invoiceLocale);

    return { fee, carrier, invoiceLine };
  }
}
~~~

Class này vừa quyết định phí, vừa chọn carrier, vừa trình bày hóa đơn. Một change threshold kéo theo test locale và carrier dù hai phần không liên quan.

Sau pivot:

~~~ts
type ShippingInput = Readonly<{
  zone: DeliveryZone;
  amountAfterDiscountVnd: number;
}>;

type ShippingQuote = Readonly<{
  feeVnd: number;
  tariffVersion: string;
}>;

function quoteShipping(
  input: ShippingInput,
  tariff: ShippingTariff
): ShippingQuote {
  const feeVnd =
    input.amountAfterDiscountVnd >= tariff.freeThresholdVnd
      ? 0
      : tariff.feeByZone[input.zone];

  return {
    feeVnd,
    tariffVersion: tariff.version,
  };
}

function chooseCarrier(
  address: Address,
  parcel: ParcelFacts,
  carrierPolicy: CarrierPolicy
): Carrier {
  return carrierPolicy.choose(address, parcel);
}

function formatInvoiceShippingLine(
  quote: ShippingQuote,
  locale: string
): string {
  return invoiceFormatter.shippingLine(quote.feeVnd, locale);
}
~~~

Ví dụ giả định rằng các type/dependency đã được định nghĩa trong module tương ứng. Pivot tách **quyết định phí**, **quyết định carrier** và **trình bày hóa đơn**. Nếu thực tế ba quyết định có cùng owner và thay đổi cùng nhau, có thể giữ chúng gần nhau; không áp dụng sơ đồ này máy móc.

## 11. Giữ hành vi và công việc đang có khi đổi hướng

Khi quyết định revert hoặc pivot, cần bảo vệ những gì đã đúng:

- Test characterization thể hiện behavior trước khi refactor.
- Bugfix độc lập đã được đưa vào trong cùng khoảng thời gian.
- Thay đổi của người khác trên branch chung.
- Migration hoặc contract mà consumer đã sử dụng.
- Dữ liệu production và side effect bên ngoài.
- Observability, dashboard hoặc alert mới có giá trị.
- Tài liệu và quyết định đã giúp hiểu domain.

Không revert cả một chuỗi commit nếu chỉ một phần gây lỗi. Xem từng commit và dependency giữa chúng; có thể cần revert theo thứ tự ngược, cherry-pick lại bugfix hoặc tách patch độc lập.

### Bản đồ thay đổi

| Thành phần | Câu hỏi trước khi revert |
| --- | --- |
| Source code | Commit nào thuộc refactor, commit nào chứa bugfix độc lập? |
| Database | Migration có reversible và dữ liệu có được bảo toàn không? |
| API/event | Consumer nào đã phụ thuộc contract mới? |
| Queue/job | Có job đang chạy hoặc message đã phát không? |
| External provider | Có payment/refund/email/side effect đã xảy ra không? |
| Config/feature flag | Có thể disable an toàn cho mọi tenant không? |
| Test | Test nào mô tả behavior cũ và test nào bảo vệ bugfix mới? |

## 12. Chia nhỏ thay đổi để dễ hoàn tác

Refactor lớn trong một commit khiến việc xác định phần gây regression khó hơn. Chia theo bước có thể review và revert độc lập:

1. Thêm characterization tests.
2. Tạo policy/module mới nhưng chưa chuyển caller.
3. Chuyển một caller và xác minh contract.
4. Chuyển các caller còn lại từng bước.
5. Xóa implementation cũ khi không còn consumer.
6. Theo dõi thay đổi thực tế sau merge.

Mỗi bước nên giữ code chạy được và test có ý nghĩa. Không tạo commit trung gian chứa hai implementation cùng hoạt động nhưng không có cơ chế xác định owner.

### Feature flag và rollout

Nếu thay đổi có thể được bật/tắt, flag giúp giới hạn blast radius. Nhưng flag không thay thế khả năng tương thích:

- Đường code cũ và mới phải cùng hiểu schema/data trong giai đoạn rollout.
- Flag phải được chọn ở boundary, không rải boolean xuyên domain.
- Cần xác định tenant/traffic nào đang dùng phiên bản nào.
- Có ngày hoặc điều kiện xóa flag để tránh giữ hai đường code mãi mãi.
- Không bật đồng thời hai đường tạo side effect không idempotent.

## 13. Dùng test để quyết định sửa, pivot hay revert

Test là một phần của bằng chứng, nhưng cần hiểu **test đang chứng minh điều gì**.

| Kết quả test | Diễn giải có thể | Hướng |
| --- | --- | --- |
| Characterization test thất bại sau refactor | Behavior cũ có thể bị thay đổi ngoài ý muốn. | Sửa hoặc revert phần làm thay đổi behavior. |
| Unit tests mới xanh nhưng integration test fail | Policy riêng đúng, nhưng contract giữa các module sai. | Điều tra wiring/ownership; có thể pivot boundary. |
| Test cần quá nhiều mock/dependency | Abstraction có thể gắn với nhiều trách nhiệm. | Xem lại cohesion và dependency. |
| Test flaky do timing | Có thể là vấn đề concurrency/test harness. | Điều tra trước khi kết luận design sai. |
| Không có test cho hành vi rủi ro | Bằng chứng không đủ. | Thêm characterization/contract test trước khi mở rộng. |
| Test cũ fail vì contract đã được thay đổi có chủ đích | Test có thể cần cập nhật theo quyết định được duyệt. | Xác minh acceptance criteria và compatibility trước khi sửa test. |

### Ví dụ test bảo vệ behavior khi pivot

~~~ts
import { expect, it } from "vitest";

it("miễn phí giao hàng tại đúng ngưỡng sau giảm giá", () => {
  const tariff: ShippingTariff = {
    version: "tariff-v2",
    freeThresholdVnd: 600_000,
    feeByZone: {
      city: 25_000,
      remote: 45_000,
    },
  };

  expect(quoteShipping({
    zone: "remote",
    amountAfterDiscountVnd: 600_000,
  }, tariff)).toEqual({
    feeVnd: 0,
    tariffVersion: "tariff-v2",
  });

  expect(quoteShipping({
    zone: "remote",
    amountAfterDiscountVnd: 599_999,
  }, tariff)).toEqual({
    feeVnd: 45_000,
    tariffVersion: "tariff-v2",
  });
});
~~~

Test này bảo vệ boundary của shipping quote. Nó không chứng minh lựa chọn carrier hoặc invoice rendering đúng; các contract đó cần test ở owner tương ứng.

## 14. Đánh giá metric sau khi bằng chứng phản đối giả thuyết

Khi kết quả không như dự đoán, hãy xem các chỉ số cụ thể:

- **Time to change:** có giảm sau các thay đổi tương đương không?
- **Active effort:** thời gian tìm hiểu và sửa có tăng vì phải lần theo abstraction?
- **Change surface:** có ít module phải sửa hơn hay policy mới kéo thêm consumer?
- **Verification surface:** test có bỏ sót consumer hoặc trở nên quá nặng?
- **Rework:** có nhiều follow-up fix do ranh giới mới?
- **Regression/incident:** có lỗi do thay đổi ownership hoặc side effect?
- **Review rounds:** reviewer có phải yêu cầu giải thích/thay đổi thiết kế lặp lại?
- **Co-change:** các module được tách có vẫn luôn thay đổi cùng nhau không?

Không xem một metric đơn lẻ như phán quyết. Ví dụ, số module sửa tăng vì một API contract thực sự thay đổi có thể hợp lý; số module sửa giảm nhưng regression tăng lại là dấu hiệu xấu.

### So sánh các thay đổi tương đương

- Cùng loại change.
- Cùng mức độ phức tạp.
- Cùng cửa sổ quan sát.
- Ghi rõ sample size.
- Phân biệt elapsed, active và waiting time.
- Giữ outlier và giải thích.
- Ghi nhận thay đổi reviewer, tooling, CI hoặc team.

Nếu mới có một yêu cầu sau refactor, hãy gọi kết quả là **tín hiệu ban đầu**, không phải kết luận chắc chắn.

## 15. Ví dụ quyết định từ bằng chứng

Giả sử nhóm muốn giảm Duplicate Code bằng một PricingRulesService dùng chung cho discount, shipping và tax. Sau hai change tương đương, nhóm ghi nhận:

| Bằng chứng | Kết quả quan sát |
| --- | --- |
| Số implementation của shipping threshold | Giảm từ 3 xuống 1. |
| Change surface khi thêm zone | Giảm từ 3 module xuống 2. |
| Active effort | Tăng từ 6 lên 9 giờ. |
| Review rounds | Tăng từ 1 lên 3. |
| Test setup | Cần mock campaign, tax config và carrier provider dù chỉ sửa shipping. |
| Follow-up | Một PR tách lại carrier selection sau review. |
| Regression | Không có trong cửa sổ quan sát. |

### Cách diễn giải

Có bằng chứng ủng hộ một phần giả thuyết: ngưỡng shipping đã có một owner thay vì ba implementation. Nhưng việc gom discount, shipping và tax vào một service làm test/review nặng hơn. Không có regression không có nghĩa thiết kế đã tối ưu; active effort và test setup đang chỉ ra chi phí mới.

### Quyết định hợp lý

- Giữ việc tập trung shipping threshold.
- Pivot để tách discount và tax nếu chúng có owner/lý do thay đổi riêng.
- Di chuyển carrier selection khỏi pricing policy.
- Không revert toàn bộ vì phần shipping đã chứng minh có giá trị.
- Theo dõi thêm các thay đổi shipping và pricing để xác nhận chi phí sau pivot.

Đây là ví dụ giả định. Quyết định thật phải dựa trên code, contract và dữ liệu của dự án.

## 16. Ghi lại quyết định để tránh lặp lại cùng một giả thuyết sai

Một decision record ngắn giúp nhóm hiểu tại sao hướng cũ bị dừng:

~~~yaml
decision_id: REF-024
capability: order-pricing
hypothesis:
  statement: "Một PricingRulesService sẽ giảm số nơi phải sửa khi thay đổi rule giá."
  expected_signal:
    - "Một owner cho mỗi policy"
    - "Change surface giảm"
    - "Test policy chạy độc lập"
observations:
  comparable_changes: 2
  active_effort_hours:
    before_median: 6
    after_median: 9
  review_rounds:
    before_median: 1
    after_median: 3
  regression_count: 0
  qualitative:
    - "Shipping test phải mock tax và carrier"
    - "Carrier selection có owner riêng"
decision:
  action: pivot
  keep:
    - "Shared shipping threshold policy"
  change:
    - "Move carrier selection to fulfillment"
    - "Separate discount and tax ownership"
  reason: "Hypothesis partly supported; shared service boundary too broad"
follow_up:
  - "Re-run comparable change measurements"
  - "Review policy contract tests"
~~~

Đây là ví dụ format, không phải kết quả đo thật. Không cần viết decision record dài; quan trọng là lưu giả thuyết, bằng chứng, quyết định và điều kiện xem xét lại.

## 17. Khi nào nên dừng đầu tư hoàn toàn?

Không phải mọi smell đều đáng refactor ngay. Có thể dừng hoặc hoãn khi:

- Capability hiếm thay đổi và không có rủi ro đáng kể.
- Chi phí refactor lớn hơn lợi ích bảo trì dự kiến.
- Không có test hoặc kiến thức domain đủ để thay đổi an toàn.
- Một migration lớn sắp diễn ra khiến ranh giới hiện tại sớm bị thay thế.
- Bằng chứng cho thấy vấn đề chính nằm ở quy trình review, thiếu ownership hoặc môi trường CI chứ không nằm ở code structure.
- Thiết kế mới không giảm được chi phí sau nhiều change tương đương.
- Nhóm không thể xác định một cách đo có ý nghĩa trong thời gian hợp lý.

Dừng không có nghĩa bỏ qua rủi ro. Ghi lại lý do, tác động, dấu hiệu cần xem xét lại và cách giảm rủi ro hiện tại, ví dụ thêm test, tài liệu hoặc guardrail nhỏ.

### Chi phí cơ hội

Thời gian dành cho refactor là thời gian không dành cho feature, reliability hoặc nợ kỹ thuật khác. Nếu một thay đổi không còn giải quyết bottleneck thực tế, hãy chuyển công sức sang vấn đề có tác động lớn hơn.

## 18. Bài tập thực hành: refactor Long Method nhưng bằng chứng không ủng hộ hướng tách

Một method xác nhận đơn dài khoảng 180 dòng. Nhóm cho rằng đây là Long Method và tách thành tám helper nhỏ. Sau đó:
- Caller phải truyền cùng một object context qua nhiều helper.
- Test từng helper khó hiểu nếu không biết thứ tự gọi.
- Một bug vẫn xảy ra vì helper thứ ba giả định helper thứ hai đã normalize dữ liệu.
- Review yêu cầu nhóm giải thích luồng điều khiển qua tám method.
- Không có thay đổi nghiệp vụ nào trở nên nhanh hơn trong hai ticket tiếp theo.

### Câu hỏi

1. Những quan sát nào cho thấy refactor chưa đạt mục tiêu?
2. Đây có phải bằng chứng rằng method dài ban đầu tốt hơn không?
3. Có thể đây là lỗi triển khai, boundary sai hay test chưa đủ?
4. Nhóm nên kiểm tra lại invariant và thứ tự xử lý nào?
5. Có thể gom một số helper thành một bước có ý nghĩa hơn không?
6. Khi nào nên revert các helper mới và quay lại cấu trúc cũ?
7. Khi nào nên giữ các bước có giá trị nhưng đổi API/context object?
8. Bằng chứng nào cần thu thập ở ticket tiếp theo?

### Gợi ý phân tích

Không nên kết luận chỉ từ số helper. Hãy vẽ lại workflow:
- Parse và validate command.
- Tính giá.
- Kiểm tra inventory.
- Reserve.
- Charge.
- Persist.
- Publish event.

Nếu các bước thuộc một use case nhưng có precondition/side effect rõ, có thể giữ các hàm theo **bước nghiệp vụ** và một orchestrator dễ đọc. Nếu tám helper chỉ chia theo số dòng và chia sẻ implicit state, hãy gom lại hoặc chuyển context thành input/output tường minh.

Có thể revert phần tách helper nếu nó làm mất tính rõ ràng mà không có lợi ích; nhưng giữ characterization tests và bugfix độc lập. Sau đó thử một refactor nhỏ hơn, đo lại công việc thay đổi tiếp theo.

## 19. Checklist trước khi revert hoặc đổi hướng

1. **Giả thuyết ban đầu là gì?** Vấn đề, nguyên nhân và kết quả dự kiến có được viết rõ?
2. **Bằng chứng nào đang ủng hộ hoặc phản đối?** Có PR, test, incident và change thực tế?
3. **Đã phân biệt lỗi triển khai với giả thuyết sai chưa?** Có defect cục bộ có thể sửa?
4. **Mẫu quan sát có đủ không?** Các change có tương đương và cùng cửa sổ đo?
5. **Có yếu tố gây nhiễu không?** Team, scope, CI, reviewer, dependency hoặc policy thay đổi?
6. **Điều kiện dừng đã được thỏa mãn chưa?** Có nhiều tín hiệu độc lập hay chỉ một số đo?
7. **Phần nào của refactor vẫn có giá trị?** Có thể giữ policy/test/bugfix và bỏ phần abstraction quá rộng?
8. **Revert có an toàn với data/schema không?** Có migration, event, consumer hoặc dữ liệu production?
9. **Có side effect bên ngoài không thể đảo?** Payment, email, webhook hoặc job đã thực hiện?
10. **Có thay đổi của người khác trong cùng commit/branch không?** Đã tách phần độc lập trước khi revert?
11. **Feature flag/rollback có tương thích không?** Cả đường cũ và mới có hiểu schema hiện tại?
12. **Nếu không thể revert, forward recovery là gì?** Có migration, compensation, adapter hoặc reconciliation?
13. **Test nào bảo vệ hành vi sau khi đổi hướng?** Characterization, contract, integration và regression?
14. **Metric nào sẽ được theo dõi tiếp?** Change surface, active effort, rework, failure rate?
15. **Quyết định đã được ghi lại chưa?** Lưu bằng chứng, lý do, phần giữ lại và điều kiện xem xét lại?
16. **Có thể dừng đầu tư không?** Lợi ích dự kiến có lớn hơn chi phí và cơ hội bị bỏ lỡ?

**Kết luận:** Refactoring là một giả thuyết về cách giảm chi phí và rủi ro thay đổi. Khi test, lịch sử, review hoặc công việc thực tế không ủng hộ giả thuyết, hãy phân biệt lỗi triển khai với ranh giới sai và dữ liệu chưa đủ. Sửa tiếp khi defect còn cục bộ; pivot khi chỉ một phần thiết kế có giá trị; disable hoặc revert khi regression có đường quay lại an toàn; dùng forward recovery khi dữ liệu, contract hay side effect không thể đảo. Giữ bugfix và công việc độc lập, bảo vệ behavior bằng test, ghi lại lý do và đo lại các change tương đương. **Dừng hoặc đổi hướng đúng lúc là một phần của quy trình refactoring có trách nhiệm, không phải thất bại của người đề xuất ban đầu.**
