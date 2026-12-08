# Đưa nhận diện code smell vào rà soát theo mục tiêu thay đổi

Một pull request bổ sung quy tắc miễn phí vận chuyển cho khách hàng thành viên. Code mới chạy đúng với test hiện có, nhưng reviewer nhận ra điều kiện đủ tiêu chuẩn đang được sao chép từ một module khác. Trong cùng diff, một service lớn được thêm thêm ba nhánh và một method mới truy cập nhiều field của object bên ngoài. Nếu reviewer chỉ kiểm tra yêu cầu mới, những rủi ro bảo trì có thể tiếp tục tăng. Nếu yêu cầu refactor toàn bộ service trong pull request, phạm vi lại có thể phình to và khó review.

Rà soát code smell hiệu quả cần gắn với **mục tiêu thay đổi, hành vi được bảo vệ và bằng chứng trong ngữ cảnh**. Reviewer tìm dấu hiệu về trách nhiệm, coupling, duplication và độ khó kiểm thử; sau đó xác định dấu hiệu nào thực sự liên quan đến diff, có rủi ro gì, và cần xử lý ngay hay ghi nhận thành công việc bảo trì riêng.

Một code smell là tín hiệu về cấu trúc có thể gây khó khăn khi hiểu hoặc thay đổi code. Nó không tự động chứng minh có bug, cũng không có nghĩa mọi lần xuất hiện đều cần refactor. Một đoạn code lặp có thể là hai quy tắc nghiệp vụ khác nhau; một class lớn có thể chứa nhiều hành vi liên quan; một method dài có thể đang diễn đạt một quy trình tuyến tính dễ đọc. Cần xác minh bằng ngữ nghĩa, caller, owner, test, lịch sử thay đổi và rủi ro thực tế.

Bài thuộc chương **Rà soát và duy trì** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module học nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp. Bài này tập trung vào cách đưa nhận diện smell vào review thường ngày mà vẫn giữ review đúng mục tiêu, có thể hành động và hỗ trợ bảo trì lâu dài.

## 1. Review theo mục tiêu thay đổi

Trước khi đọc code, reviewer cần hiểu thay đổi đang cố đạt điều gì:

- Vấn đề hoặc yêu cầu nghiệp vụ nào đang được xử lý?
- Hành vi nào phải thay đổi?
- Hành vi nào phải được giữ nguyên?
- Module hoặc capability nào sở hữu quy tắc?
- Consumer, API, event hoặc dữ liệu nào có thể bị ảnh hưởng?
- Test và bằng chứng nào xác nhận thay đổi đúng?

Một change brief ngắn giúp review có điểm tựa:

| Thành phần | Ví dụ |
| --- | --- |
| **Mục tiêu** | Thêm chính sách miễn phí vận chuyển cho thành viên GOLD |
| **Behavior mới** | Đơn đạt ngưỡng và khách đủ điều kiện được miễn phí |
| **Behavior phải giữ** | Phí của tier khác, phí theo quốc gia, error contract |
| **Owner** | Module Shipping Policy |
| **Consumer** | Checkout API, Support Tool, Order Preview |
| **Bằng chứng** | Test tại ngưỡng, test tier, contract test của consumer |
| **Rủi ro cần xem** | Công thức bị sao chép, điều kiện lồng nhau, truy cập dữ liệu khách hàng từ module khác |

Review theo mục tiêu không có nghĩa bỏ qua vấn đề khác. Nó giúp reviewer phân biệt:

1. Regression do thay đổi hiện tại.
2. Smell mới được đưa vào hoặc làm nặng thêm bởi diff.
3. Smell cũ có liên quan trực tiếp đến vùng đang sửa.
4. Smell cũ nằm ngoài phạm vi, có thể ghi nhận riêng.

**Ưu tiên xử lý trong diff những vấn đề làm thay đổi sai behavior, phá contract hoặc tăng rủi ro đáng kể.** Một smell không liên quan có thể được ghi thành follow-up nếu nó đáng quan tâm, thay vì biến mọi pull request thành một đợt tái cấu trúc toàn hệ thống.

## 2. Smell là giả thuyết cần kiểm chứng

Khi nhận ra một dấu hiệu, hãy chuyển nó thành câu hỏi có thể kiểm tra:

| Dấu hiệu ban đầu | Câu hỏi xác minh |
| --- | --- |
| Method dài | Có nhiều quyết định hoặc trách nhiệm độc lập? Có thể đặt tên cho một bước nghiệp vụ? |
| Class lớn | Các method có phục vụ nhiều capability hoặc nhiều lý do thay đổi khác nhau? |
| Code lặp | Hai đoạn có cùng semantics, invariant, đơn vị và owner? |
| Feature Envy | Method có dùng dữ liệu/hành vi của object khác nhiều hơn object sở hữu nó? |
| Shotgun Surgery | Một thay đổi cùng một quy tắc có buộc sửa nhiều nơi vì policy bị phân tán? |
| Nhiều nhánh lồng nhau | Người đọc có phải giữ nhiều tầng điều kiện? Có bảng quyết định hoặc guard clause phù hợp? |
| Phụ thuộc ngầm | Method có đọc global state, clock, config hoặc I/O mà contract không thể hiện? |

Không kết luận chỉ từ một chỉ số như số dòng, số method, số import hoặc Cyclomatic Complexity. Metric giúp tìm vùng đáng xem; ngữ cảnh mới giúp xác định smell và hậu quả.

### 2.1. Ba lớp bằng chứng

**Bằng chứng cấu trúc**

- Call graph, import graph, data access và dependency direction.
- Số nơi chứa cùng một policy.
- Những field mà method đọc từ object khác.
- Số trách nhiệm và lý do thay đổi trong class.

**Bằng chứng hành vi**

- Test cho thấy cùng một quy tắc được thực thi ở nhiều nơi.
- Một thay đổi phải cập nhật nhiều caller hoặc dễ bỏ sót một nhánh.
- Một lỗi xuất hiện ở một kênh do policy không đồng bộ.
- Test khó cô lập vì dependency hoặc state ẩn.

**Bằng chứng lịch sử và tổ chức**

- Commit cho thấy cùng một yêu cầu thường sửa nhiều module.
- Review phải nhờ nhiều owner vì trách nhiệm không rõ.
- Bug và hotfix lặp lại ở cùng vùng code.
- Một nhóm không có quyền quyết định policy hoặc dữ liệu.

Một dấu hiệu mạnh thường có nhiều loại bằng chứng hỗ trợ. Nếu chỉ có một dấu hiệu cấu trúc, hãy diễn đạt như giả thuyết và hỏi thêm.

## 3. Những điều cần xem trong diff

Khi review một thay đổi, đọc cả phần mới, phần bị xóa và ngữ cảnh xung quanh:

1. Điều kiện mới có sao chép logic đang có ở nơi khác không?
2. Một method có thêm nhiều bước không cùng một lý do thay đổi?
3. Một class có nhận thêm trách nhiệm từ module khác?
4. Method có bắt đầu đọc nhiều dữ liệu nội bộ của object khác không?
5. Một thay đổi policy có buộc sửa nhiều file hoặc nhiều module không?
6. Test mới có bảo vệ behavior, hay chỉ xác nhận method được gọi?
7. Dependency và side effect có được đưa qua boundary rõ ràng không?
8. Diff có thay đổi contract hoặc behavior ngoài mục tiêu không?

### 3.1. Xem code mới và code lân cận

Một đoạn code mới có thể trông hợp lý nếu chỉ đọc riêng, nhưng trở thành duplication khi đối chiếu với policy đã có. Ngược lại, hai đoạn có cú pháp giống nhau có thể có nghĩa khác khi xem caller và domain.

Ví dụ, hai nơi đều kiểm tra:

~~~ts
if (customer.active && customer.tier === "GOLD") {
  // ...
}
~~~

Điều kiện giống nhau chưa đủ để kết luận nên tạo một hàm dùng chung. Một nơi có thể kiểm tra quyền truy cập vào chương trình thành viên; nơi khác có thể quyết định mức phí. Hãy xác minh chúng có cùng định nghĩa về active, tier, thời điểm hiệu lực và owner không.

### 3.2. Xem thay đổi có làm tăng coupling không

Một method mới có thể gọi repository của nhiều module hoặc đọc entity nội bộ. Điều đó có thể làm một thay đổi nhỏ kéo theo nhiều module trong tương lai. Kiểm tra:

- Import từ package public hay thư mục internal?
- Caller gọi hành vi qua API hay tự đọc/ghi dữ liệu owner?
- Dependency có tạo vòng không?
- Module mới có biết chi tiết persistence hoặc framework của module khác?
- Có thể diễn đạt nhu cầu qua command/query nhỏ hơn không?

## 4. Đưa từng smell vào review theo câu hỏi cụ thể

### 4.1. Long Method

**Dấu hiệu:** method dài, nhiều nhánh, nhiều biến trung gian, nhiều mức trừu tượng hoặc nhiều side effect.

**Câu hỏi review:**

- Method đang làm một quy trình có tên rõ hay nhiều công việc độc lập?
- Có một nhóm dòng tạo thành bước nghiệp vụ có thể đặt tên?
- Có phần tính toán thuần bị trộn với I/O hoặc orchestration?
- Có nhiều biến chỉ được dùng trong một giai đoạn?
- Thứ tự xử lý có phải behavior cần giữ?

**Kỹ thuật có thể phù hợp:** Extract Function, guard clause, Introduce Parameter Object, tách functional core khỏi imperative shell.

**Không nên yêu cầu tách chỉ vì số dòng vượt một ngưỡng.** Một method tuyến tính, có tên bước rõ và ít nhánh có thể dễ đọc hơn nhiều helper một dòng.

### 4.2. Large Class

**Dấu hiệu:** class có nhiều field và method, nhiều nhóm trách nhiệm, nhiều lý do thay đổi hoặc nhiều collaborator không liên quan.

**Câu hỏi review:**

- Các method có cùng phục vụ một capability?
- Có nhóm field chỉ được dùng bởi một nhóm method?
- Có nhiều owner hoặc nhóm consumer khác nhau?
- Class có giữ cả policy, persistence, formatting và orchestration?
- Một thay đổi nhỏ có buộc hiểu nhiều vùng không liên quan?

**Kỹ thuật có thể phù hợp:** Extract Class, Move Method, Extract Module, tách policy hoặc adapter theo owner.

**Không dùng số method làm kết luận.** Một class có nhiều method cohesive và một owner rõ có thể phù hợp; một class nhỏ vẫn có thể là God Object nếu nó điều phối mọi thứ.

### 4.3. Duplicate Code

**Dấu hiệu:** cùng công thức, điều kiện hoặc đoạn xử lý được duy trì ở nhiều nơi.

**Câu hỏi review:**

- Các đoạn có cùng semantics, input domain và đơn vị không?
- Rounding, null handling, validation và error có giống nhau?
- Chúng thuộc cùng owner và cùng lý do thay đổi?
- Lịch sử commit có cho thấy một rule thường được sửa ở nhiều nơi?
- Nếu một bản được cập nhật, các bản còn lại có dễ bị bỏ sót?

**Kỹ thuật có thể phù hợp:** Extract Function, Move Method, Extract Module, tạo policy có owner rõ hoặc dùng shared abstraction khi semantics thực sự giống nhau.

**Không hợp nhất code chỉ vì trông giống nhau.** Hai context có thể dùng cùng công thức hiện tại nhưng có chính sách thay đổi khác nhau. Khi đó, abstraction chung sẽ tạo coupling sai.

### 4.4. Feature Envy

**Dấu hiệu:** method nằm trong một class nhưng phần lớn quyết định dựa trên dữ liệu và hành vi của object khác.

**Câu hỏi review:**

- Method truy cập nhiều field của object nào?
- Những field đó cùng biểu diễn một quyết định thuộc object kia?
- Method đang lặp lại invariant mà owner nên bảo vệ?
- Có thể gọi một hành vi có tên qua API của object owner?
- Việc chuyển method có làm tăng coupling hoặc phá boundary không?

**Kỹ thuật có thể phù hợp:** Move Method, Extract Function về đúng owner, hoặc tạo query/policy API nếu quyết định thuộc module khác.

**Không chuyển method chỉ vì nó đọc nhiều field.** Application service có thể hợp lệ khi điều phối dữ liệu từ nhiều module; điều quan trọng là nó không tự chiếm quyền sở hữu invariant của chúng.

### 4.5. Shotgun Surgery

**Dấu hiệu:** một thay đổi cùng một quy tắc buộc sửa nhiều module hoặc nhiều bản sao logic.

**Câu hỏi review:**

- Những file sửa có cùng phản ánh một policy không?
- Có bản sao nào được cập nhật và bản sao nào bị bỏ sót?
- Vì sao một thay đổi cần nhiều owner?
- Có shared abstraction đúng semantics hay boundary đang sai?
- Số file thay đổi có phải do các tầng khác nhau của một feature hợp lệ?

**Kỹ thuật có thể phù hợp:** Move Method, Extract Module, tạo policy owner, encapsulate data hoặc làm rõ module boundary.

**Không kết luận Shotgun Surgery chỉ từ diff nhiều file.** Một tính năng mới có thể cần cập nhật API, database, UI, test và monitoring vì mỗi phần có trách nhiệm riêng. Smell xuất hiện khi cùng một quyết định bị phân tán hoặc thay đổi phải chạm nhiều nơi do coupling không cần thiết.

## 5. Bảng tổng hợp để reviewer chọn hướng điều tra

| Smell | Tín hiệu đáng chú ý | Rủi ro thường gặp | Bằng chứng hữu ích |
| --- | --- | --- | --- |
| Long Method | Nhiều bước, nhánh, mức trừu tượng | Khó hiểu và khó kiểm tra từng quy tắc | Decision map, branch tests, side effects |
| Large Class | Nhiều nhóm field/method không cohesive | Nhiều lý do thay đổi và owner mờ | Change history, field usage, dependency graph |
| Duplicate Code | Cùng policy có nhiều implementation | Các bản sao lệch nhau | Semantic comparison, commits, bug history |
| Feature Envy | Method phụ thuộc sâu vào object khác | Invariant bị đặt sai owner | Field access, domain rules, caller |
| Shotgun Surgery | Một rule đổi ở nhiều nơi | Bỏ sót consumer, review và release tốn kém | Change history, call graph, owner map |

Bảng này giúp chọn câu hỏi tiếp theo, không thay thế việc đọc code. Một smell có thể xuất hiện cùng smell khác: Large Class có thể chứa Long Method; Duplicate Code có thể dẫn tới Shotgun Surgery; Feature Envy có thể là dấu hiệu boundary không rõ.

## 6. Ví dụ review: thêm chính sách miễn phí vận chuyển

Giả sử pull request thêm quy tắc miễn phí vận chuyển cho khách hàng GOLD khi đơn đạt ngưỡng. Diff thêm một điều kiện vào CheckoutService:

~~~ts
function calculateCheckoutShippingFee(
  order: Order,
  customer: Customer,
  destination: Destination
): number {
  if (customer.active && customer.tier === "GOLD" &&
      order.totalVnd >= 1_000_000) {
    return 0;
  }

  return ShippingPolicy.calculate(
    order.itemCount,
    customer.tier,
    destination.country
  );
}
~~~

Đoạn code có thể đúng với yêu cầu trước mắt. Tuy nhiên, reviewer phát hiện Support Tool có cùng điều kiện miễn phí nhưng dùng ngưỡng khác; Order Preview gọi một hàm khác và chưa kiểm tra customer.active.

### 6.1. Review theo mục tiêu

Đầu tiên xác nhận:

- Yêu cầu mới áp dụng cho checkout hay mọi kênh?
- Ngưỡng được tính trên tổng trước hay sau giảm giá?
- GOLD có cần active tại thời điểm đặt hàng không?
- Support và Order Preview có dùng cùng policy không?
- Ai sở hữu membership eligibility và ai sở hữu shipping fee?

Không nên tự kết luận ba kênh phải có cùng policy chỉ vì tên rule giống nhau. Cần hỏi owner và kiểm tra yêu cầu sản phẩm.

### 6.2. Phân loại phát hiện

| Phát hiện | Phân loại | Hành động |
| --- | --- | --- |
| Điều kiện mới chỉ được thêm vào CheckoutService | Có thể là duplication hoặc scope chỉ áp dụng checkout | Xác minh policy và consumer |
| Support dùng ngưỡng khác | Có thể là policy riêng hoặc bug lệch | Hỏi owner; không tự hợp nhất |
| Order Preview không kiểm tra active | Khác biệt behavior cần xác minh | Bổ sung test/đặc tả sau khi xác nhận |
| CheckoutService đọc nhiều field Customer | Có thể là Feature Envy | Xác minh owner của eligibility |
| Method đang có nhiều bước tính phí và ghi log | Có thể là Long Method | Xem có bước nghiệp vụ độc lập cần đặt tên |

### 6.3. Một hướng refactor nếu owner xác nhận cùng policy

Nếu owner xác nhận eligibility và shipping fee có cùng semantics ở cả ba consumer, có thể đưa quyết định vào policy:

~~~ts
type ShippingEligibilityInput = Readonly<{
  active: boolean;
  tier: "GOLD" | "SILVER" | "STANDARD";
  totalVnd: number;
}>;

function qualifiesForFreeShipping(
  input: ShippingEligibilityInput
): boolean {
  return input.active &&
    input.tier === "GOLD" &&
    input.totalVnd >= 1_000_000;
}
~~~

Mỗi adapter gọi policy và giữ response contract của riêng nó. Test cần xác nhận boundary tại 999.999 và 1.000.000 VND, active/inactive, từng tier và cách tính totalVnd. Đây là một hướng minh họa; nếu eligibility thuộc Membership context và shipping fee thuộc Shipping context, cần API/contract phù hợp thay vì gom hai owner vào một hàm chung.

## 7. Phân biệt feedback bắt buộc với đề xuất cải thiện

Không phải mọi nhận xét review đều có cùng mức độ. Có thể phân loại:

| Loại feedback | Khi dùng | Ví dụ |
| --- | --- | --- |
| **Correctness/blocker** | Có lỗi hoặc nguy cơ nghiêm trọng | Bỏ tenant check, sai công thức tiền |
| **Behavior/contract regression** | Diff làm đổi behavior ngoài mục tiêu | Đổi error code trong refactor giữ contract |
| **Maintainability concern** | Smell mới làm tăng rủi ro đáng kể | Sao chép policy đang được nhiều kênh dùng |
| **Question** | Thiếu ngữ cảnh để kết luận | Hai đoạn giống nhau nhưng chưa rõ semantics |
| **Suggestion** | Cải thiện có ích nhưng không cần chặn merge | Đặt tên helper rõ hơn |
| **Follow-up debt** | Vấn đề có thật nhưng ngoài phạm vi hợp lý | Tách một class cũ chưa liên quan trực tiếp |

Một comment maintainability có thể là must-fix nếu nó làm thay đổi hiện tại dễ gây lỗi nghiêm trọng hoặc phá owner boundary. Nhưng reviewer cần giải thích tác động, không dùng tên smell như nhãn phán xét.

### 7.1. Viết comment có thể hành động

Một nhận xét tốt gồm:

1. **Vị trí:** file/hunk hoặc method cụ thể.
2. **Quan sát:** điều gì đang xảy ra.
3. **Ngữ cảnh:** rule, owner, caller hoặc behavior liên quan.
4. **Rủi ro:** điều gì có thể sai hoặc khó thay đổi.
5. **Yêu cầu:** câu hỏi, test hoặc thay đổi cần thiết.

Ví dụ comment chưa đủ:

~~~text
This is duplicate code. Please refactor.
~~~

Comment cụ thể hơn:

~~~text
Điều kiện miễn phí vận chuyển này đang được thêm ở CheckoutService,
trong khi Support Tool cũng có điều kiện cho cùng chương trình GOLD.
Mình chưa xác minh hai nơi có cùng ngưỡng và cách tính total hay không.
Bạn có thể xác nhận owner/policy và thêm test cho các boundary không?
Nếu semantics giống nhau, nên dùng một policy có owner để tránh hai
kênh lệch nhau khi quy tắc thay đổi.
~~~

Comment thứ hai nêu bằng chứng, thừa nhận điều chưa biết và yêu cầu bước xác minh. Nó không ép tác giả tạo abstraction trước khi semantics được xác nhận.

## 8. Khi nào nên yêu cầu refactor trong cùng pull request?

Có thể yêu cầu xử lý ngay khi:

- Smell được tạo mới và làm tăng đáng kể rủi ro của chính thay đổi.
- Diff sửa cùng một policy nhưng để lại một bản sao có thể gây lệch behavior.
- Thay đổi làm lộ private data hoặc phá module ownership.
- Một method/class mới gom trách nhiệm không liên quan và khiến behavior khó test.
- Regression hoặc side effect ngoài mục tiêu đã được xác minh.
- Có một refactor nhỏ, độc lập, cần thiết để bảo vệ behavior mới.

Nên cân nhắc follow-up khi:

- Smell đã tồn tại nhưng không liên quan đến thay đổi hiện tại.
- Refactor cần thay nhiều boundary hoặc consumer ngoài scope.
- Semantics chưa rõ và cần quyết định nghiệp vụ.
- Thiếu test nền khiến một thay đổi lớn chưa thể kiểm soát.
- Việc sửa ngay có nguy cơ mở rộng diff và làm mất khả năng review.

**Không dùng “boy scout rule” như lý do để mở rộng vô hạn.** Cải thiện code khi đi qua một vùng là hữu ích nếu thay đổi nhỏ, an toàn và liên quan; phần lớn công việc bảo trì cần được ghi nhận và ưu tiên riêng.

## 9. Dùng test để xác minh smell và refactor

Test không xác nhận trực tiếp một smell. Test giúp chứng minh hành vi, phát hiện các implementation đang lệch nhau và tạo độ an toàn cho refactor.

### 9.1. Characterization tests

Khi code legacy chưa có đặc tả đầy đủ, characterization test ghi lại behavior hiện tại:

- Input đại diện và kết quả hiện tại.
- Error code và điều kiện lỗi.
- Thứ tự side effect nếu là một phần contract.
- Boundary values, rounding và null handling.
- Khác biệt giữa các adapter hoặc consumer.

Không biến mọi behavior hiện tại thành behavior đúng. Nếu test ghi lại một bug đã biết, đánh dấu rõ để quyết định sửa riêng hay trong scope có chấp thuận.

### 9.2. Contract tests

Khi nhiều adapter gọi chung policy, contract tests xác nhận mỗi consumer vẫn nhận đúng:

- Field, type, default và nullability.
- Status/error code.
- Event name và payload.
- Quyền truy cập, tenant scope và side effect.
- Thời điểm và thứ tự hành vi khi được cam kết.

Contract tests đặc biệt quan trọng khi refactor đổi module boundary hoặc chuyển logic ra khỏi adapter.

### 9.3. Test không thay thế việc xác minh semantics

Nếu ba adapter có ba ngưỡng khác nhau, test xanh cho từng adapter không chứng minh nên hợp nhất chúng. Trước khi tạo shared policy, cần xác nhận các khác biệt là lỗi, quy tắc riêng hay do dữ liệu đầu vào khác nhau.

## 10. Kết hợp metric với review

Static analysis và coverage có thể giúp chọn vùng code cần xem:

| Tín hiệu | Có thể gợi ý | Reviewer nên làm gì |
| --- | --- | --- |
| Cyclomatic Complexity tăng mạnh | Thêm decision points | Xem nhánh mới, test và rule nghiệp vụ |
| Cognitive Complexity cao | Nesting/flow khó theo dõi | Đọc caller, cân nhắc guard clause hoặc tách policy |
| Class có nhiều method/field | Có thể có nhiều trách nhiệm | Nhóm method theo capability và lý do thay đổi |
| Code duplication tăng | Có thêm đoạn giống nhau | So sánh semantics và owner trước khi hợp nhất |
| Branch coverage giảm | Một số nhánh chưa được thực thi | Xem nhánh nào quan trọng và test gap |
| Change frequency cao | Vùng code thường xuyên thay đổi | Kết hợp bug history và consumer để tìm hotspot |
| Nhiều file cùng sửa một rule | Có thể là Shotgun Surgery | Phân tích change history và dependency |

Không dùng metric để tự động chặn review nếu chưa có quy ước và baseline. Một parser có nhiều nhánh loại trừ nhau có thể hợp lý; một hàm CC thấp nhưng có global state vẫn khó kiểm thử.

### 10.1. So sánh trước và sau

Nếu refactor nhằm giảm duplication hoặc complexity, ghi baseline:

- Số nơi chứa policy.
- Số caller/consumer.
- Số branch và test bảo vệ.
- Số dependency xuyên module.
- Tần suất thay đổi và bug liên quan.
- Effort review cho thay đổi tương tự.

Sau refactor, đo cùng phạm vi và công cụ. Nếu chỉ số giảm nhưng code khó hiểu hơn hoặc test yếu đi, refactor chưa đạt mục tiêu.

## 11. Review theo rủi ro và thứ tự ưu tiên

Khi thời gian review có hạn, xem trước những thay đổi có hậu quả cao:

1. Authorization, tenant isolation và dữ liệu nhạy cảm.
2. Tiền, đơn vị, rounding, trạng thái giao dịch và invariant.
3. Persistence, migration, event, retry và idempotency.
4. Public API, DTO, error và consumer contract.
5. Dependency direction, module ownership và side effect.
6. Smell mới trong vùng code thay đổi.
7. Naming, formatting và các đề xuất cải thiện nhỏ.

Thứ tự này giúp phát hiện sớm rủi ro nghiêm trọng. Nó không có nghĩa readability không quan trọng; nó giúp phân bổ thời gian review theo impact và blast radius.

## 12. Ghi nhận debt mà không làm mất dấu

Một follow-up có ích cần đủ thông tin để người khác xử lý sau:

| Trường | Nội dung cần ghi |
| --- | --- |
| **Vị trí** | Module, file, symbol hoặc workflow |
| **Smell/giả thuyết** | Long Method, Feature Envy, duplication... |
| **Bằng chứng** | Caller, diff, commit, bug, test hoặc metric |
| **Impact** | Hậu quả nếu tiếp tục giữ nguyên |
| **Owner** | Nhóm/capability chịu trách nhiệm |
| **Đề xuất** | Kỹ thuật hoặc câu hỏi cần khám phá |
| **Effort/confidence** | Khoảng estimate và điều chưa rõ |
| **Điều kiện xem lại** | Khi có feature, bug hoặc thay đổi liên quan |

Ví dụ follow-up:

~~~text
Title: Xác minh duplication của eligibility GOLD giữa Checkout và Support

Evidence:
- Hai adapter có điều kiện active + tier GOLD.
- Ngưỡng totalVnd đang khác nhau.
- Chưa có đặc tả xác nhận hai kênh cùng policy.

Next step:
- Hỏi owner Membership và Shipping.
- So sánh thời điểm áp dụng, ngưỡng và cách tính total.
- Nếu cùng semantics, tạo policy owner và contract tests.

Revisit:
- Trước khi thêm chương trình thành viên tiếp theo.
~~~

Không ghi smell như một phán quyết nếu chưa có bằng chứng. Ghi “cần xác minh” tốt hơn tạo một backlog item yêu cầu trích xuất abstraction mà chưa hiểu domain.

## 13. Tổ chức review để duy trì chất lượng lâu dài

Một quy trình review tốt có thể duy trì theo các thói quen:

- **Change brief:** mọi thay đổi đủ lớn nêu mục tiêu, behavior và contract cần giữ.
- **Ownership:** reviewer phù hợp với capability và dữ liệu bị tác động.
- **Risk-based review:** ưu tiên vùng có impact, blast radius và change frequency cao.
- **Smell questions:** dùng câu hỏi theo smell, không dùng checklist như luật cứng.
- **Test evidence:** tác giả ghi test đã chạy, test được thêm và test chưa chạy.
- **Follow-up debt:** vấn đề ngoài scope có owner, evidence và điều kiện xem lại.
- **Trend review:** định kỳ xem hotspot, bug lặp, duplication và thời gian thay đổi.
- **Learning loop:** cập nhật quy ước khi một loại issue lặp lại, thay vì chỉ nhắc reviewer cá nhân.

### 13.1. Definition of Done cho một refactor nhỏ

Một thay đổi refactor có thể được xem là sẵn sàng review khi:

1. Mục tiêu và behavior phải giữ được mô tả rõ.
2. Diff có lý do; không có thay đổi ngoài scope chưa được giải thích.
3. Test bảo vệ behavior và contract liên quan.
4. Dependency/owner sau refactor rõ hơn hoặc ít nhất không xấu đi.
5. Không còn đường code cũ hoặc bản sao ngoài dự kiến.
6. Test và kiểm tra phù hợp đã chạy; kết quả được báo cáo trung thực.
7. Rủi ro rollout và migration được nêu nếu có.
8. Follow-up ngoài scope được ghi lại có owner.

Đây là gợi ý để nhóm điều chỉnh theo repository và mức rủi ro, không phải checklist bắt buộc cho mọi thay đổi nhỏ.

## 14. Sai lầm thường gặp khi review code smell

**Dùng tên smell thay cho giải thích.** Comment “Large Class” không nói class đang trộn trách nhiệm nào hoặc tác động gì.

**Đòi refactor mọi code cũ được chạm tới.** Điều đó làm scope tăng và khiến thay đổi chính khó review.

**Coi mọi duplication là cùng semantics.** Hai context có thể có cùng công thức hôm nay nhưng owner và roadmap khác nhau.

**Chỉ đếm số dòng hoặc số method.** Kích thước không cho biết cohesion, coupling hoặc impact.

**Bắt buộc dùng một pattern.** Strategy, State hoặc Extract Class chỉ phù hợp khi giải quyết đúng nguyên nhân.

**Dùng coverage làm bằng chứng duy nhất.** Coverage không chứng minh assertion đúng, semantics đồng nhất hoặc contract được giữ.

**Bỏ qua code smell vì test xanh.** Test có thể không bao phủ change amplification, ownership hoặc khó khăn của thay đổi tương lai.

**Tách helper máy móc.** Quá nhiều helper không có tên nghiệp vụ có thể làm người đọc phải nhảy ngữ cảnh.

**Đưa mọi feedback thành blocker.** Phải phân biệt regression, risk đáng kể, câu hỏi và suggestion.

**Ghi debt không có owner hoặc evidence.** Backlog nhanh chóng trở thành danh sách nhãn không thể hành động.

**Không xem lại follow-up.** Debt đã ghi nhưng không có điều kiện revisit sẽ bị quên hoặc tích tụ.

## 15. Tình huống luyện tập

### Tình huống A — Method dài được mở rộng

Một method xử lý checkout dài 180 dòng. Pull request thêm bước kiểm tra coupon, cập nhật inventory và phát event.

**Câu hỏi:** Có nên yêu cầu tách method ngay?

**Gợi ý:** Kiểm tra method có nhiều trách nhiệm và side effect không; xem thứ tự xử lý có được bảo vệ bằng test. Nếu bước coupon là policy riêng, Extract Function/Policy có thể phù hợp. Không đặt ngưỡng dòng làm tiêu chí duy nhất.

### Tình huống B — Class có nhiều field

Một CustomerService có 25 field và nhiều method, nhưng tất cả phục vụ quản lý hồ sơ khách hàng và một owner duy nhất.

**Câu hỏi:** Số field đủ để kết luận Large Class?

**Gợi ý:** Không. Nhóm method theo trách nhiệm, caller và lý do thay đổi. Nếu class cohesive và có API rõ, có thể giữ nguyên.

### Tình huống C — Code giống nhau nhưng policy khác

Checkout và Support đều kiểm tra GOLD, nhưng một bên áp dụng theo thời điểm đặt hàng, bên kia theo thời điểm xử lý yêu cầu.

**Câu hỏi:** Có nên tạo một hàm shared eligibility?

**Gợi ý:** Không trước khi semantics được thống nhất. Hai context dùng cùng thuật ngữ nhưng có thể có rule và lifecycle khác nhau.

### Tình huống D — Feature Envy ở application service

Một use case đọc nhiều field từ Order, Payment và Customer để điều phối quy trình hủy.

**Câu hỏi:** Có phải chuyển toàn bộ method sang Order?

**Gợi ý:** Không tự động. Application service có thể điều phối nhiều owner. Xác định quyết định nào thuộc từng module; chuyển invariant về owner và giữ workflow ở application layer.

### Tình huống E — Nhiều file đổi trong một feature

Pull request cập nhật route, DTO, migration, UI, test và monitoring cho một tính năng.

**Câu hỏi:** Có phải Shotgun Surgery?

**Gợi ý:** Không đủ căn cứ. Đây có thể là các tầng cần thiết của một feature. Tìm xem cùng một policy có bị sao chép hay một thay đổi nhỏ buộc sửa nhiều implementation cùng trách nhiệm.

### Tình huống F — Smell cũ nằm ngoài scope

Reviewer thấy một service legacy có nhiều code smell nhưng pull request chỉ sửa lỗi hiển thị ở một adapter.

**Câu hỏi:** Nên yêu cầu refactor toàn service?

**Gợi ý:** Chỉ khi smell ảnh hưởng trực tiếp đến fix hoặc tạo rủi ro cần giải quyết ngay. Nếu không, ghi follow-up với evidence, owner và điều kiện xem lại.

### Tình huống G — Test xanh nhưng contract đổi

Một refactor đổi tên response field; unit tests được cập nhật và đều pass, nhưng chưa có contract test.

**Câu hỏi:** Reviewer cần yêu cầu gì?

**Gợi ý:** Xác minh consumer contract và mục tiêu. Nếu API phải giữ nguyên, khôi phục field cũ và thêm contract test. Nếu cần đổi, phải có versioning và migration.

### Tình huống H — Metric tăng sau khi thêm rule

Cyclomatic Complexity của một policy tăng từ 4 lên 9 vì thêm ba loại khách hàng.

**Câu hỏi:** Có phải tự động refactor bằng Strategy?

**Gợi ý:** Đọc rule, xem các nhánh là dữ liệu hay hành vi khác nhau, test từng loại và xem lịch sử thay đổi. Decision table có thể đủ; Strategy chỉ hợp lý khi từng loại có thuật toán/hành vi riêng.

## 16. Checklist đưa nhận diện smell vào review

1. **Mục tiêu:** Yêu cầu và behavior cần giữ đã rõ chưa?
2. **Phạm vi:** Smell có được tạo mới hoặc làm nặng thêm bởi diff không?
3. **Ngữ cảnh:** Caller, owner, capability và bounded context đã được xác minh?
4. **Long Method:** Có nhiều trách nhiệm, mức trừu tượng hoặc side effect trộn lẫn?
5. **Large Class:** Các nhóm method/field có cohesion và cùng lý do thay đổi?
6. **Duplicate Code:** Semantics, invariant, đơn vị, rounding và owner có thật sự giống?
7. **Feature Envy:** Method có chiếm quyết định hoặc invariant của object/module khác?
8. **Shotgun Surgery:** Một rule có bị phân tán khiến cùng thay đổi phải sửa nhiều nơi?
9. **Evidence:** Có call graph, tests, metric, history hoặc bug hỗ trợ nhận định?
10. **Behavior:** Output, error, ordering, data và side effect có được giữ?
11. **Tests:** Test có assert behavior và contract, không chỉ tăng coverage?
12. **Refactoring:** Kỹ thuật đề xuất giải quyết nguyên nhân hay chỉ làm metric đẹp?
13. **Review scope:** Cần sửa trong PR, hỏi thêm, hay tạo follow-up?
14. **Feedback:** Comment có vị trí, quan sát, tác động và bước tiếp theo rõ?
15. **Maintenance:** Debt có owner, evidence và điều kiện revisit?

## Ghi nhớ

- **Nhận diện smell trong review bắt đầu từ mục tiêu thay đổi và ngữ cảnh**, không từ việc áp checklist hoặc ngưỡng số học một cách máy móc.
- **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery là giả thuyết cấu trúc** cần xác minh bằng semantics, caller, owner, test và lịch sử.
- **Ưu tiên xử lý regression và smell làm tăng rủi ro trực tiếp trong diff**; ghi vấn đề ngoài scope thành follow-up có evidence và owner.
- **Review comment cần nêu vị trí, quan sát, tác động và bước xác minh**, không chỉ gắn nhãn smell hoặc áp đặt pattern.
- **Duy trì chất lượng qua test, ownership, hotspot và feedback loop** để các thay đổi sau dễ hiểu, dễ kiểm chứng và ít tạo nợ kỹ thuật hơn.
