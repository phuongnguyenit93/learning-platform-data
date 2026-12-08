# Rà soát lại dấu hiệu sau khi yêu cầu hoặc cấu trúc hệ thống thay đổi

## Mục tiêu bài học

Code smell không phải nhãn cố định gắn vĩnh viễn lên một class hoặc module. Một thiết kế có thể hợp lý với yêu cầu hôm nay nhưng trở nên khó bảo trì sau khi sản phẩm mở rộng, dữ liệu tăng, boundary thay đổi hoặc một dependency được thay thế. Ngược lại, một vùng mã từng có dấu hiệu smell có thể đã được cải thiện sau refactoring, khiến checklist cũ không còn phản ánh đúng rủi ro hiện tại.

Bài học **“Rà soát lại dấu hiệu sau khi yêu cầu hoặc cấu trúc hệ thống thay đổi”** hướng dẫn cách duy trì việc chẩn đoán code smell trong suốt vòng đời sản phẩm. Thay vì chỉ review khi phát hiện một method dài hoặc class lớn, nhóm xác định những thay đổi nào có thể làm thay đổi trách nhiệm, dependency, luồng dữ liệu và lý do thay đổi; sau đó xem lại các giả thuyết smell bằng bằng chứng mới.

Nội dung thuộc module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì. Việc rà soát định kỳ và theo sự kiện giúp nhóm nhận ra smell mới, kiểm tra smell cũ còn tồn tại hay không, và chọn kỹ thuật refactoring phù hợp với bối cảnh hiện tại.

Sau bài học, bạn có thể:

- Giải thích vì sao smell thay đổi theo yêu cầu, quy mô, dependency và cấu trúc hệ thống.
- Nhận biết trigger cần review lại một vùng mã.
- Phân biệt thay đổi nghiệp vụ, thay đổi kiến trúc, thay đổi vận hành và thay đổi tổ chức.
- Đọc diff, issue, caller, dependency graph, test và telemetry để xác minh dấu hiệu mới.
- Đánh giá lại Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery sau mỗi thay đổi lớn.
- Phát hiện smell mới do abstraction, module boundary hoặc data ownership thay đổi.
- Nhận biết dấu hiệu đã hết hiệu lực và đóng một finding có bằng chứng.
- Ưu tiên review theo tác động, xác suất và phạm vi bị ảnh hưởng.
- Thiết lập lịch review phù hợp với nhịp phát hành và rủi ro.
- Ghi quyết định, owner, điều kiện xem lại và bằng chứng để lần review sau có thể tiếp tục.

## 1. Code smell có thể thay đổi theo thời gian

Một code smell mô tả một mẫu cấu trúc có thể làm tăng chi phí thay đổi hoặc che giấu trách nhiệm. Nó không tự động là bug, cũng không phải kết luận vĩnh viễn.

Ví dụ, một service ban đầu chỉ xử lý một luồng ghi danh. Khi sản phẩm bổ sung thanh toán, chứng nhận, hoàn tiền, báo cáo và thông báo, service có thể dần trở thành Large Class. Các method mới được thêm theo từng yêu cầu, khiến một số method dài và nhiều caller cùng phải sửa. Điều này có thể làm xuất hiện đồng thời Long Method và Shotgun Surgery.

Một lần refactor có thể tách các capability thành module riêng. Sau thay đổi đó:

- Class cũ nhỏ hơn và có ít lý do thay đổi hơn.
- Một số logic trùng lặp được đưa về policy dùng chung.
- Một method chuyển về đúng nơi sở hữu dữ liệu.
- Nhưng module mới có thể tạo thêm dependency vòng hoặc một facade mới trở thành hotspot.
- Một abstraction dùng chung có thể trở nên quá rộng khi yêu cầu mới xuất hiện.

Do đó, review cần trả lời câu hỏi **“thiết kế hiện tại có còn phù hợp với yêu cầu và cấu trúc hiện tại không?”** thay vì chỉ hỏi “finding lần trước đã được sửa chưa?”.

### Ba trạng thái của một finding

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Còn hiệu lực | Bằng chứng hiện tại vẫn cho thấy rủi ro | Giữ finding, cập nhật phạm vi và mức ưu tiên |
| Đã thay đổi | Smell đã giảm, biến đổi hoặc chuyển sang vùng khác | Đọc lại cấu trúc mới, đóng hoặc tạo finding mới |
| Chưa đủ bằng chứng | Tín hiệu chưa xác nhận được nguyên nhân | Ghi điều chưa biết và cách kiểm chứng tiếp |

Không giữ một finding mở vô thời hạn chỉ vì nó từng đúng. Cũng không đóng finding chỉ vì tên class hoặc số dòng đã thay đổi.

## 2. Những thay đổi nào là trigger để review?

Không cần đợi đến đợt “dọn code” mới xem lại thiết kế. Một số thay đổi tạo ra bằng chứng mới hoặc làm giả định cũ mất hiệu lực.

### Thay đổi yêu cầu nghiệp vụ

- Thêm một trạng thái hoặc quy tắc nghiệp vụ.
- Thêm một nhóm người dùng hoặc tenant.
- Thêm workflow mới vào service hiện có.
- Thay đổi điều kiện eligibility hoặc policy.
- Thêm kênh sử dụng cùng use case, như API, job và event consumer.
- Thay đổi cách tính phí, quyền truy cập hoặc lifecycle dữ liệu.

Những thay đổi này có thể làm một method dài hơn, một class nhận thêm trách nhiệm hoặc cùng một rule phải được cập nhật ở nhiều nơi.

### Thay đổi kiến trúc

- Tách hoặc gộp module.
- Chuyển từ monolith sang service boundary.
- Thay đổi hướng dependency.
- Đưa logic từ controller vào application service hoặc domain model.
- Thay repository, event bus hoặc adapter.
- Thêm cache, queue hoặc read model.
- Thay transaction boundary.

Những thay đổi này có thể làm Feature Envy xuất hiện ở nơi mới, thay đổi ownership hoặc tạo coupling giữa module.

### Thay đổi dữ liệu và quy mô

- Số lượng bản ghi tăng mạnh.
- Một aggregate có thêm nhiều field hoặc trạng thái.
- Query pattern thay đổi.
- Dữ liệu được chia tenant hoặc phân vùng.
- Có thêm loại dữ liệu cần serialize/validate.
- Tần suất cập nhật và concurrency thay đổi.

Một method từng đủ ngắn có thể trở thành Long Method khi thêm nhiều nhánh dữ liệu. Một class từng có cohesion tốt có thể trở thành Large Class khi thêm nhiều capability.

### Thay đổi dependency và nền tảng

- Nâng phiên bản framework/runtime.
- Thay SDK hoặc thư viện.
- API bên ngoài đổi schema hoặc error contract.
- Thay database hoặc message broker.
- Bỏ một dependency cũ.
- Thêm một service hoặc adapter mới.
- Thay cách authentication/authorization.

Một dependency mới có thể khiến nhiều module cùng phải hiểu một loại chi tiết, hoặc tạo một lớp wrapper có trách nhiệm quá rộng.

### Thay đổi tổ chức và vận hành

- Một nhóm mới sở hữu capability.
- Ownership giữa package được chuyển giao.
- Một service được nhiều team thay đổi độc lập.
- Sự cố lặp lại ở một vùng mã.
- Thời gian review hoặc lead time tăng.
- Một release phải sửa nhiều package cho cùng loại yêu cầu.
- Có nhiều hotfix tại cùng một boundary.

Thay đổi tổ chức không tự chứng minh smell, nhưng có thể làm lộ ranh giới trách nhiệm chưa rõ.

## 3. Phân biệt trigger với kết luận

Một trigger chỉ cho biết cần đặt câu hỏi. Nó chưa phải bằng chứng đủ để refactor.

Ví dụ: thêm trạng thái WAITING là trigger để xem các switch và mapping liên quan. Nó chưa chứng minh Duplicate Code hoặc Shotgun Surgery. Có thể mỗi module xử lý trạng thái theo một trách nhiệm khác nhau và việc cập nhật đồng thời là hợp lý.

Tương tự:

- File tăng 100 dòng là trigger để đọc diff, không tự động là Large Class.
- Hai file cùng thay đổi là trigger để xem co-change, không chứng minh Feature Envy.
- Một method có 60 dòng là trigger để xem cohesion và nhánh, không tự động là Long Method.
- Một class có nhiều collaborator là trigger để kiểm tra boundary, không tự động là thiết kế sai.
- Một module có nhiều import là trigger để kiểm tra dependency direction, không tự động là coupling có hại.

**Review tốt biến tín hiệu thành giả thuyết có thể kiểm chứng, rồi mới đưa ra quyết định.**

## 4. Xây dựng bản đồ ảnh hưởng sau thay đổi

Khi một yêu cầu hoặc cấu trúc thay đổi, hãy xác định phạm vi có thể bị ảnh hưởng trước khi kết luận smell.

Một bản đồ ảnh hưởng có thể gồm:

1. Requirement hoặc decision đã thay đổi.
2. Use case và entry point liên quan.
3. Domain concept, state và invariant liên quan.
4. Module/class/method được sửa.
5. Caller trực tiếp và gián tiếp.
6. Dependency được gọi hoặc được thêm.
7. Dữ liệu đi qua boundary.
8. Side effect: database, event, cache, notification, external API.
9. Test và contract bảo vệ hành vi.
10. Telemetry hoặc incident liên quan.

Ví dụ, thêm tenant-specific eligibility:

~~~mermaid
flowchart TD
    R["Yêu cầu: eligibility theo tenant"] --> U["Use case ghi danh"]
    U --> C["EnrollmentController"]
    U --> S["EnrollmentService"]
    S --> P["EligibilityPolicy"]
    P --> T["TenantPolicy"]
    S --> DB["EnrollmentRepository"]
    S --> E["Event Publisher"]
    P --> TEST["Policy tests"]
    T --> CONTRACT["Tenant contract"]
~~~

Bản đồ giúp xem policy thuộc module nào, caller nào cần kết quả và thay đổi có buộc nhiều nơi hiểu cùng một rule hay không.

### Đừng chỉ dùng danh sách file trong diff

Một file không xuất hiện trong diff vẫn có thể bị ảnh hưởng nếu contract của nó thay đổi hoặc caller hiểu sai output. Ngược lại, file xuất hiện trong diff có thể chỉ được format hoặc đổi tên.

Đọc cả nội dung thay đổi và quan hệ sử dụng.

## 5. Rà soát lại giả thuyết Long Method

Long Method có thể xuất hiện dần khi yêu cầu mới thêm nhánh, validation, mapping hoặc side effect vào một method có sẵn.

Sau thay đổi yêu cầu, xem:

- Method có thêm nhiều nhánh theo loại người dùng hoặc trạng thái không?
- Các đoạn mới có phục vụ những lý do nghiệp vụ khác nhau không?
- Có nhiều bước I/O xen giữa computation thuần không?
- Có cùng một đoạn xử lý được lặp ở nhiều branch không?
- Một thay đổi nhỏ ở policy có làm method phải sửa nhiều nơi không?
- Test phải dựng quá nhiều dependency chỉ để kiểm một quy tắc không?

### Ví dụ

Ban đầu:

~~~ts
function calculateFee(enrollment: Enrollment): number {
  return enrollment.baseFee;
}
~~~

Sau khi thêm nhiều chính sách:

~~~ts
function calculateFee(enrollment: Enrollment): number {
  let fee = enrollment.baseFee;

  if (enrollment.tenantId === "T-1") {
    fee *= 0.9;
  }

  if (enrollment.learnerType === "SCHOLARSHIP") {
    fee = 0;
  }

  if (enrollment.course.isPremium) {
    fee += 25;
  }

  if (enrollment.region === "REMOTE") {
    fee += 10;
  }

  if (enrollment.paymentMethod === "INSTALLMENT") {
    fee += calculateInstallmentCharge(fee);
  }

  return Math.round(fee);
}
~~~

Method chưa nhất thiết quá dài, nhưng các điều kiện có thể thuộc tenant policy, scholarship policy, course pricing, regional fee và payment policy. Cần xem các rule có cùng invariant và thứ tự áp dụng hay không.

### Cách kiểm chứng

1. Nhóm các đoạn theo quyết định nghiệp vụ.
2. Kiểm tra dữ liệu và collaborator mỗi đoạn sử dụng.
3. Đọc lịch sử yêu cầu để biết vì sao từng nhánh được thêm.
4. Xem test có thể kiểm từng policy riêng không.
5. Xác định thứ tự rule có ý nghĩa không.
6. Nếu có cohesion riêng, cân nhắc Extract Method hoặc Extract Policy.
7. Chạy test để xác nhận thứ tự và kết quả tính phí không đổi ngoài thay đổi đã duyệt.

Không tách method chỉ để giảm số dòng. Nếu các nhánh cùng thực hiện một thuật toán với một invariant, một method dài hơn nhưng mạch lạc có thể dễ hiểu hơn nhiều helper nhỏ.

## 6. Rà soát lại giả thuyết Large Class

Large Class thường hình thành khi một class nhận thêm capability qua nhiều yêu cầu. Một lần thêm method chưa đủ kết luận; cần xem số lý do thay đổi và cohesion.

Trigger review:

- Nhiều nhóm feature khác nhau cùng sửa class.
- Thêm nhiều field chỉ phục vụ một vài method.
- Các method tạo nhóm collaborator khác nhau.
- Một class vừa điều phối workflow vừa chứa policy, mapping và persistence.
- Nhiều team cùng thay đổi class theo các roadmap riêng.
- Test class cần nhiều fixture không liên quan nhau.

### Ví dụ thay đổi trách nhiệm

Một class ban đầu quản lý ghi danh. Sau đó nó có thêm:

- Eligibility và prerequisite.
- Payment capture và refund.
- Certificate generation.
- Notification.
- Reporting projection.
- Tenant configuration.

Review cần hỏi liệu đây là một aggregate/application coordinator có chủ đích hay nhiều capability bị gom vào một class.

### Cách kiểm chứng

- Lập bảng method, field và nhóm nghiệp vụ sử dụng chúng.
- Xem nhóm method nào thay đổi vì cùng một loại yêu cầu.
- Xác định invariant và dữ liệu thuộc về capability nào.
- Đếm dependency theo nhóm method, không chỉ tổng số dependency.
- Xem test có thể tạo object tối thiểu cho từng trách nhiệm không.
- Kiểm tra caller có cần toàn bộ public API của class không.

Nếu các nhóm có dữ liệu và lifecycle riêng, cân nhắc Extract Class hoặc module theo capability. Nếu class là facade mỏng có trách nhiệm điều phối rõ, số method lớn có thể không phải vấn đề.

## 7. Rà soát lại Duplicate Code khi rule thay đổi

Một yêu cầu mới có thể làm lộ các bản sao logic vốn trước đây không gây chú ý.

Ví dụ, một rule eligibility ban đầu chỉ được dùng trong controller. Sau khi thêm admin job và event consumer, nhóm copy rule sang hai nơi. Khi điều kiện thay đổi, ba implementation phải sửa cùng lúc.

### Dấu hiệu mới

- Một bug fix phải áp dụng ở nhiều file.
- Một field hoặc trạng thái mới được thêm vào nhiều mapper/switch.
- Các test ở nhiều module có cùng setup và assertion.
- Một quy tắc được cập nhật bằng cùng một diff ở nhiều nơi.
- Các implementation bắt đầu lệch nhau sau vài lần thay đổi.

### Kiểm chứng semantics

Hai đoạn giống nhau về cú pháp chưa chắc có cùng ý nghĩa. Trước khi hợp nhất, so sánh:

- Điều kiện đầu vào.
- Thứ tự xử lý.
- Invariant.
- Quyền và tenant scope.
- Error behavior.
- Lifecycle và nguồn dữ liệu.
- Tần suất thay đổi.
- Consumer và owner.

Nếu semantics giống nhau và có một owner hợp lý, cân nhắc Extract Function, Policy hoặc Module. Nếu rule đã khác nhau theo domain, giữ riêng và đặt tên rõ để tránh hợp nhất sai.

## 8. Rà soát lại Feature Envy sau khi ownership thay đổi

Feature Envy có thể xuất hiện khi method nằm ở nơi không sở hữu dữ liệu hoặc behavior mà nó sử dụng nhiều nhất.

Một lần thay đổi cấu trúc có thể làm ownership dịch chuyển:

- Model được chuyển sang package khác.
- Một field được thay bằng value object.
- Policy được đưa vào service mới.
- Một aggregate được tách.
- Một module bắt đầu sở hữu invariant trước đây do application service kiểm tra.

Sau các thay đổi này, method cũ có thể tiếp tục gọi nhiều getter hoặc truy cập dữ liệu từ module mới.

### Ví dụ

~~~ts
class EnrollmentSummary {
  calculateDiscount(learner: Learner): number {
    if (learner.membership.level === "GOLD") {
      return learner.membership.discountPercent;
    }

    if (learner.completedCourses.length >= 10) {
      return 15;
    }

    return 0;
  }
}
~~~

Nếu discount policy thuộc learner membership hoặc domain eligibility, method này có thể đang đặt sai chỗ. Nhưng nếu EnrollmentSummary chỉ tạo view model từ nhiều aggregate, điều phối ở đây có thể hợp lý.

### Cách kiểm chứng

- Xác định ai sở hữu invariant.
- Xem method đọc bao nhiêu dữ liệu từ object khác.
- Kiểm tra object đó có behavior phù hợp để thực hiện quyết định không.
- Xem có tạo dependency ngược hoặc I/O không cần thiết nếu Move Method.
- Đảm bảo application orchestration không bị ép vào entity.
- Kiểm tra transaction và aggregate boundary.

Move Method phù hợp khi behavior thuộc về object đích và không làm sai dependency direction.

## 9. Rà soát lại Shotgun Surgery sau khi thêm capability

Shotgun Surgery xảy ra khi một thay đổi nghiệp vụ đơn lẻ buộc phải sửa nhiều vị trí phân tán. Sau khi thêm capability hoặc consumer mới, hãy xem một loại thay đổi có phải đi qua quá nhiều file hay không.

Ví dụ, thêm trạng thái WAITING buộc sửa:

~~~text
EnrollmentStatus
EnrollmentService
EnrollmentController
PaymentAdapter
NotificationHandler
CertificateService
EnrollmentReport
AdminJob
~~~

Đây có thể là một thay đổi hợp lý vì các boundary cần phản ứng khác nhau. Nó trở thành rủi ro khi cùng một rule hoặc mapping bị lặp ở nhiều nơi, hoặc không có owner rõ cho state transition.

### Cách kiểm chứng

1. Chọn một thay đổi nghiệp vụ cụ thể.
2. Liệt kê file/module thực sự cần đổi.
3. Nhóm theo trách nhiệm và boundary.
4. Xác định phần nào là adapter, phần nào chứa policy.
5. So sánh với các thay đổi tương tự trước đây.
6. Xem có một rule phải được sửa lặp ở nhiều module không.
7. Kiểm tra contract/event có thể giảm sự hiểu biết nội bộ giữa module không.

Không đặt mục tiêu giảm số file bằng mọi giá. Một thay đổi xuyên tầng đôi khi cần nhiều file; mục tiêu là mỗi file thay đổi vì trách nhiệm rõ ràng và không lặp policy.

## 10. Smell có thể chuyển vị trí sau refactoring

Sau khi sửa một smell, rủi ro có thể biến đổi:

- Long Method được tách thành nhiều helper, nhưng class vẫn có quá nhiều trách nhiệm.
- Large Class được chia thành nhiều class nhỏ, nhưng chúng gọi qua lại quá nhiều và tạo Inappropriate Intimacy.
- Duplicate Code được gom vào một utility, nhưng utility trở thành Large Class hoặc abstraction quá rộng.
- Feature Envy được Move Method, nhưng method mới làm domain object phụ thuộc repository.
- Shotgun Surgery giảm ở một nhóm file, nhưng thay vào đó mọi thay đổi phải sửa một facade trung tâm.
- Một dependency cycle được phá, nhưng API mới làm lộ implementation detail của module.

Do đó, review sau refactor cần đánh giá cả **smell ban đầu** và **rủi ro mới được tạo ra**.

### Ví dụ chuyển vị trí

| Trước refactor | Thay đổi | Rủi ro cần review lại |
| --- | --- | --- |
| Long Method | Extract nhiều helper | Helper fragmentation, cohesion |
| Large Class | Tách thành nhiều service | Coupling, call chain, ownership |
| Duplicate Code | Tạo shared utility | Abstraction quá rộng, change coupling |
| Feature Envy | Move Method | Dependency direction, I/O trong domain |
| Shotgun Surgery | Thêm event hoặc facade | Contract drift, central coordinator hotspot |

## 11. Đánh giá lại giả định kiến trúc

Một smell đôi khi chỉ xuất hiện vì giả định cũ không còn đúng.

Ví dụ:

- Trước đây một tenant duy nhất, giờ có nhiều tenant.
- Trước đây một payment provider, giờ có nhiều provider.
- Trước đây xử lý đồng bộ, giờ dùng event.
- Trước đây một team sở hữu toàn bộ module, giờ nhiều team cùng phát triển.
- Trước đây dữ liệu nhỏ, giờ có hàng triệu bản ghi.
- Trước đây API chỉ dùng nội bộ, giờ có consumer bên ngoài.

Khi giả định thay đổi, xem lại:

- Ai sở hữu dữ liệu?
- Ai sở hữu rule?
- Boundary nào là ổn định?
- Consumer nào phụ thuộc contract?
- Có cần versioning không?
- Có thay đổi transaction/consistency không?
- Module nào có lý do thay đổi độc lập?
- Những phần nào phải cùng deploy?

Đừng cố bảo vệ một cấu trúc chỉ vì nó từng phù hợp. Nhưng cũng đừng thiết kế lại toàn bộ hệ thống chỉ vì một yêu cầu mới; hãy xác định giả định nào thật sự bị phá vỡ.

## 12. Dùng evidence mới thay vì lặp lại nhận xét cũ

Một review có giá trị cần chỉ ra bằng chứng hiện tại:

| Nguồn | Câu hỏi cần trả lời |
| --- | --- |
| Requirement/issue | Vì sao hành vi hoặc phạm vi thay đổi? |
| Diff/commit | Logic nào được thêm, xóa hoặc chuyển? |
| Caller/call graph | Ai đang sử dụng behavior mới? |
| Dependency graph | Hướng phụ thuộc có thay đổi không? |
| Git history | Cùng loại thay đổi có lặp lại ở nhiều nơi? |
| Tests | Outcome nào được bảo vệ hoặc còn thiếu? |
| Static analysis | Complexity, duplication, coupling hiện tại ra sao? |
| Runtime telemetry | Error, latency, retry hoặc query có đổi? |
| Incident/defect | Có lỗi lặp lại cùng vùng hoặc boundary? |
| Domain owner | Rule và ownership có đúng ngữ nghĩa không? |

Không cần thu thập tất cả nguồn cho mỗi finding. Chọn bằng chứng trực tiếp liên quan tới giả thuyết.

### Phân biệt quan sát và suy luận

Ví dụ ghi nhận tốt:

- Quan sát: ba issue gần nhất về eligibility đều sửa cùng điều kiện ở EnrollmentService và EnrollmentJob.
- Suy luận: rule có thể đang được triển khai ở hai nơi.
- Bằng chứng cần thêm: so sánh diff, test và owner của policy.
- Quyết định tạm thời: chưa hợp nhất cho đến khi xác nhận semantics giống nhau.

Cách ghi này giúp reviewer khác có thể phản biện hoặc bổ sung dữ liệu mà không tranh luận dựa trên cảm giác.

## 13. Tạo ma trận rủi ro sau thay đổi

Không phải smell nào cũng cần xử lý ngay. Ưu tiên dựa trên tác động và bằng chứng.

Một cách sàng lọc đơn giản:

\[
RiskPriority = Impact \times Likelihood \times Exposure
\]

Trong đó:

- **Impact:** hậu quả nếu smell gây lỗi hoặc làm thay đổi khó khăn.
- **Likelihood:** khả năng rủi ro xuất hiện dựa trên lịch sử và cấu trúc.
- **Exposure:** mức độ code được gọi, số consumer hoặc tần suất thay đổi.

Đây là mô hình định hướng thảo luận, không phải xác suất thống kê chính xác. Có thể dùng thang 1–5 cho mỗi yếu tố nếu nhóm cần xếp thứ tự, nhưng phải định nghĩa thang nhất quán.

Ví dụ:

| Finding | Impact | Likelihood | Exposure | Ưu tiên tương đối |
| --- | ---: | ---: | ---: | --- |
| Long Method trong admin report ít dùng | 2 | 3 | 1 | Thấp |
| Duplicate eligibility rule trong API và job | 4 | 4 | 4 | Cao |
| Large Class ở core enrollment workflow | 5 | 3 | 5 | Cao |
| Feature Envy trong helper chỉ dùng nội bộ | 2 | 2 | 1 | Thấp |

Không dùng điểm số để tự động ra quyết định. Một rủi ro bảo mật hoặc mất dữ liệu có thể cần ưu tiên cao dù tần suất sử dụng thấp.

## 14. Phân biệt finding cũ với smell mới

Mỗi finding nên có định danh hoặc mô tả đủ ổn định để so sánh qua nhiều vòng review.

Ghi:

- Finding được phát hiện khi nào.
- Vùng mã và behavior liên quan.
- Bằng chứng ban đầu.
- Giả thuyết smell.
- Owner hoặc nhóm chịu trách nhiệm.
- Hành động đã thực hiện.
- Bằng chứng sau refactor.
- Điều kiện để xem lại.

Khi code thay đổi:

- Nếu cùng nguyên nhân và cùng vùng, cập nhật finding cũ.
- Nếu nguyên nhân khác hoặc trách nhiệm khác, tạo finding mới.
- Nếu smell đã hết, đóng finding và ghi bằng chứng.
- Nếu không còn khả năng xác minh, chuyển trạng thái sang chưa đủ bằng chứng hoặc deferred, không đánh dấu resolved.

Tránh tạo nhiều finding trùng nhau cho cùng một nguyên nhân. Đồng thời, đừng gộp các smell khác bản chất chỉ vì cùng nằm trong một class.

## 15. Review ngay trong pull request

Pull request là thời điểm tốt để nhận ra một thay đổi có làm phát sinh hoặc làm nặng smell không.

Reviewer có thể hỏi:

### Về trách nhiệm

- Class/method mới có một lý do thay đổi rõ không?
- Có logic thuộc domain khác được thêm vào đây không?
- Caller phải biết quá nhiều chi tiết nội bộ không?
- Dependency mới có đúng hướng không?

### Về sự lặp lại

- Rule mới đã tồn tại ở nơi khác chưa?
- Hai đoạn code có cùng semantics không?
- Một thay đổi tương lai có phải sửa nhiều bản sao không?

### Về thay đổi lan truyền

- Một feature nhỏ có chạm nhiều package không?
- Các file thay đổi có cùng owner hoặc cùng invariant không?
- Có thể đặt policy tại một boundary ổn định không?

### Về test và vận hành

- Test có bảo vệ nhánh mới và behavior cũ không?
- Có thay đổi error handling hoặc side effect không?
- Telemetry có đủ để phát hiện regression?
- Có ảnh hưởng tới performance hoặc concurrency không?

Không biến checklist thành yêu cầu mọi pull request phải trả lời hàng chục câu. Chọn câu hỏi theo loại thay đổi và rủi ro thực tế.

## 16. Review sau khi requirement thay đổi

Khi requirement thay đổi, đọc lại các finding liên quan theo quy trình:

1. Tóm tắt requirement mới và requirement cũ bị thay thế.
2. Xác định invariant được giữ, thêm hoặc bỏ.
3. Tìm các use case và module liên quan.
4. Xem diff và caller mới.
5. Kiểm tra rule có bị copy sang consumer mới không.
6. Đánh giá class/method có thêm trách nhiệm không.
7. Kiểm tra test có phản ánh semantics mới không.
8. Cập nhật finding, priority và owner.
9. Chọn refactor, theo dõi hoặc giữ nguyên có lý do.
10. Ghi điều kiện cần review lại trong tương lai.

Ví dụ thêm tenant-specific pricing có thể làm pricing rule bị copy vào API, background job và report. Cần xác định một policy owner và các adapter cần gọi policy đó, thay vì chỉ tìm mọi file có chữ pricing.

## 17. Review sau khi architecture thay đổi

Sau khi tách module, thêm service hoặc thay dependency direction, kiểm tra:

- Boundary mới có được thể hiện trong package/import graph không?
- Có dependency vòng mới không?
- Có shared utility trở thành nơi chứa nhiều policy không?
- Có API nội bộ bị lộ ra ngoài module không?
- Có nhiều adapter cùng mapping một contract không?
- Có thêm call chain hoặc remote round-trip không?
- Có test architecture/contract bảo vệ boundary không?
- Ownership dữ liệu và error mapping có rõ không?

Một refactor kiến trúc có thể làm smell cũ biến mất nhưng tạo rủi ro ở module boundary. Review cần xem toàn bộ đường phụ thuộc và consumer, không chỉ file được di chuyển.

## 18. Review sau khi thay dependency hoặc framework

Dependency upgrade có thể làm thay đổi:

- API và type.
- Error semantics.
- Default timeout/retry.
- Serialization.
- Threading/concurrency.
- Lazy/eager loading.
- Resource lifecycle.
- Logging và telemetry.
- Performance profile.

Sau nâng cấp, không mặc định finding cũ vẫn đúng. Ví dụ một wrapper từng cần thiết vì SDK thiếu tính năng có thể trở thành Middle Man khi SDK mới cung cấp API phù hợp. Ngược lại, một abstraction từng đủ tốt có thể trở nên quá mỏng khi dependency mới đổi semantics.

Đọc migration guide, diff và contract test trong phạm vi dự án; xác minh hành vi runtime bằng test/telemetry.

## 19. Review khi dữ liệu hoặc tải tăng

Một cấu trúc có thể ổn ở quy mô nhỏ nhưng lộ vấn đề khi lượng dữ liệu tăng.

Trigger:

- Dataset tăng nhiều lần.
- Một query bắt đầu chạm giới hạn.
- Batch duration tăng.
- Queue lag kéo dài.
- p95/p99 tăng.
- Memory peak hoặc GC tăng.
- Nhiều tenant cùng truy cập.
- Số caller đồng thời tăng.

Các smell có thể liên quan:

- Long Method chứa nhiều vòng lặp hoặc nhánh xử lý dữ liệu.
- Large Class sở hữu nhiều collection/cache.
- Duplicate Code khiến mỗi consumer truy vấn riêng.
- Feature Envy làm method đọc dữ liệu ngoài aggregate lặp lại.
- Shotgun Surgery khiến một thay đổi schema phải cập nhật nhiều mapper.

Dùng profiler, query trace và workload đại diện để xác nhận. Không kết luận smell chỉ từ latency tăng; nguyên nhân có thể nằm ở database, network, capacity hoặc cấu hình.

## 20. Review sau incident hoặc bug lặp lại

Incident là trigger mạnh để xem lại thiết kế, nhưng không phải mọi incident đều do code smell.

Sau incident:

1. Xác định timeline và behavior gây tác động.
2. Tìm entry point và dependency liên quan.
3. Đọc code và test tại thời điểm xảy ra.
4. Xem lỗi có lặp ở nhiều caller/module không.
5. Kiểm tra một thay đổi nhỏ có phải cập nhật nhiều nơi không.
6. Xác định root cause: bug logic, contract, data, config, capacity hay ownership.
7. Chỉ ghi smell khi có bằng chứng về cấu trúc gây tăng rủi ro.
8. Đề xuất test/observability để phát hiện sớm lần sau.

Ví dụ một payment timeout có thể do nhà cung cấp ngoài bị gián đoạn. Nếu service bắt mọi exception rồi trả false, đó có thể là dấu hiệu contract mơ hồ và error handling bị trộn. Nhưng incident timeout đơn lẻ không tự chứng minh Large Class hay Shotgun Surgery.

## 21. Review sau khi ownership hoặc team thay đổi

Khi team ownership thay đổi, một boundary từng vận hành tốt có thể trở nên khó bảo trì.

Cần xem:

- Ai chịu trách nhiệm cho policy?
- Ai review thay đổi public contract?
- Consumer nào cần thông báo khi schema đổi?
- Có module nào phải biết implementation detail của team khác?
- Có shared code được nhiều team sửa nhưng không có owner?
- Có code duplication phát sinh vì team không biết implementation chung?
- Có một class trở thành điểm giao nhau của nhiều roadmap?

Mục tiêu không phải tối ưu code theo sơ đồ tổ chức hiện tại một cách máy móc. Hãy xem boundary có phản ánh ownership của capability và mức độ phối hợp thực tế không.

## 22. Xác định khi nào đóng finding

Một finding có thể đóng khi bằng chứng hiện tại cho thấy nguyên nhân đã được giải quyết hoặc không còn là rủi ro trong phạm vi đã thống nhất.

Ví dụ:

- Long Method: các bước đã được tách theo trách nhiệm, test giữ behavior, method còn lại điều phối rõ.
- Large Class: capability có ownership riêng, caller dùng API rõ, class cũ không còn gom các lý do thay đổi độc lập.
- Duplicate Code: rule chung có một owner, consumer dùng cùng contract, test xác nhận semantics.
- Feature Envy: behavior đã chuyển tới nơi sở hữu invariant hoặc có lý do rõ để giữ ở application service.
- Shotgun Surgery: một thay đổi cùng loại không còn phải sửa lặp policy ở nhiều nơi; các adapter còn lại có vai trò rõ.

Không đóng chỉ vì:

- File đã đổi tên.
- LOC giảm.
- Finding được chuyển sang backlog khác.
- Một test mới pass nhưng không kiểm hành vi liên quan.
- Không ai còn nhắc đến finding.
- Người tạo finding rời nhóm.

Ghi bằng chứng sau thay đổi và giới hạn còn lại.

## 23. Khi nào giữ nguyên và chấp nhận smell?

Không phải smell nào cũng đáng refactor ngay. Có thể giữ nguyên khi:

- Vùng mã ít thay đổi và ít được sử dụng.
- Rủi ro thấp so với chi phí refactor.
- Hai đoạn code giống nhau nhưng có semantics khác.
- Một facade lớn là boundary có chủ đích và test bảo vệ tốt.
- Method dài nhưng thuật toán tuyến tính, cohesive và dễ kiểm tra.
- Việc tách module sẽ tạo thêm network boundary hoặc operational cost không đáng.
- Đang có thay đổi lớn hơn sắp thay thế vùng mã.

Một quyết định giữ nguyên cần ghi:

- Finding và bằng chứng.
- Tác động hiện tại.
- Vì sao chưa refactor.
- Rủi ro được chấp nhận.
- Trigger sẽ làm nhóm xem lại.
- Người hoặc nhóm sở hữu quyết định.

Chấp nhận có điều kiện giúp tránh biến backlog thành danh sách smell không có ưu tiên.

## 24. Thiết lập nhịp review phù hợp

Có thể kết hợp review theo sự kiện và review định kỳ.

| Nhịp | Phạm vi | Mục tiêu |
| --- | --- | --- |
| Mỗi pull request | Code bị tác động | Không tạo smell mới hoặc làm rủi ro cũ nặng hơn |
| Sau requirement lớn | Capability liên quan | Kiểm tra trách nhiệm và rule mới |
| Sau architecture change | Module boundary/dependency | Kiểm tra ownership và coupling |
| Sau incident lặp lại | Vùng lỗi và caller | Tìm nguyên nhân cấu trúc nếu có |
| Theo quý hoặc release lớn | Hotspot/finding đang mở | Xem lại mức ưu tiên và bằng chứng |
| Khi thay owner/team | Boundary liên nhóm | Kiểm tra contract và trách nhiệm |

Đây là nhịp gợi ý. Nhóm nhỏ có thể review trong planning hoặc release review; hệ thống có rủi ro cao có thể cần trigger tự động từ dependency upgrade hoặc incident.

Không cần review toàn repository theo lịch cứng nếu không có câu hỏi cụ thể. Chọn hotspot, capability quan trọng và findings có tác động cao.

## 25. Theo dõi drift mà không biến metric thành mục tiêu

Một số tín hiệu có thể giúp nhận biết thiết kế đang drift:

- Change frequency và churn tăng ở cùng class.
- Co-change mở rộng sang nhiều package.
- Số caller hoặc collaborator tăng.
- Complexity và branch count tăng.
- Test phải mock nhiều dependency hơn.
- Số lỗi mapping hoặc trạng thái không xử lý tăng.
- Số file phải sửa cho cùng loại requirement tăng.
- p95/query count tăng sau khi thay cấu trúc.
- Số team cùng sửa một module tăng.

Các tín hiệu này cần được diễn giải cùng bối cảnh. Không đặt quota kiểu “mỗi class tối đa 5 method” hoặc “mỗi feature chỉ được sửa 3 file” nếu không có cơ sở domain.

Metric hữu ích khi nó giúp đặt câu hỏi, so sánh xu hướng và tìm vùng cần review. Metric trở thành phản tác dụng khi nhóm tối ưu con số thay vì giảm chi phí thay đổi.

## 26. Mẫu ghi nhận review sau thay đổi

~~~text
Review ID:
  [...]

Trigger:
  [requirement / architecture / dependency / data scale / incident / ownership]

Thay đổi:
  [...]

Giả định cũ:
  [...]

Giả định mới:
  [...]

Phạm vi:
  [capability, module, class, caller]

Evidence:
  [diff, issue, call graph, tests, telemetry, incidents]

Findings được xem lại:
  [...]

Smell còn hiệu lực:
  [...]

Smell mới hoặc đã chuyển vị trí:
  [...]

Finding đã đóng:
  [bằng chứng sau thay đổi]

Rủi ro chấp nhận:
  [...]

Quyết định:
  [refactor / monitor / defer / keep]

Owner:
  [...]

Trigger review tiếp theo:
  [...]

Giới hạn/chưa xác minh:
  [...]
~~~

Ghi ngắn gọn nhưng đủ để reviewer sau hiểu vì sao nhóm đã giữ, sửa hoặc đóng finding.

## 27. Quy trình review sau mỗi thay đổi lớn

~~~mermaid
flowchart TD
    A["Requirement hoặc cấu trúc thay đổi"] --> B["Xác định trigger và giả định bị ảnh hưởng"]
    B --> C["Lập bản đồ caller, module, data và dependency"]
    C --> D["Thu thập diff, tests, history và telemetry"]
    D --> E["Đánh giá lại smell cũ và tìm smell mới"]
    E --> F{"Có bằng chứng đủ mạnh?"}
    F -- "Chưa" --> G["Ghi khoảng trống và trigger kiểm chứng"]
    F -- "Có" --> H{"Rủi ro có đáng xử lý ngay?"}
    H -- "Không" --> I["Chấp nhận có điều kiện và đặt lịch xem lại"]
    H -- "Có" --> J["Chọn refactoring nhỏ và test bảo vệ"]
    J --> K["Đo lại và cập nhật finding"]
    G --> L["Lưu review record"]
    I --> L
    K --> L
~~~

Các bước thực hiện:

1. Ghi rõ trigger và requirement/architecture decision mới.
2. Xác định giả định cũ nào không còn đúng.
3. Lập bản đồ vùng mã, caller và dependency.
4. Thu thập bằng chứng mới từ diff, issue, test, history và telemetry.
5. Đọc lại finding cũ, không giả định chúng còn hiệu lực.
6. Tìm dấu hiệu mới ở vùng vừa thay đổi và các consumer.
7. Phân biệt symptom, root cause và false positive.
8. Xếp ưu tiên theo tác động và exposure.
9. Chọn refactor, monitor, defer hoặc keep.
10. Ghi owner, test và điều kiện xem lại.
11. Sau thay đổi, cập nhật trạng thái finding bằng bằng chứng.

## 28. Bài tập thực hành: review sau khi thêm tenant và event consumer

Một hệ thống ghi danh ban đầu chỉ có một tenant và một HTTP controller. Sau hai release, hệ thống bổ sung:

- Tenant-specific eligibility.
- Admin job xác nhận ghi danh hàng loạt.
- Event consumer nhận kết quả thanh toán.
- Notification và certificate được xử lý bất đồng bộ.
- Report service đọc trạng thái từ read model.

Nhóm nhận thấy các dấu hiệu:

| Quan sát | Câu hỏi ban đầu |
| --- | --- |
| EnrollmentManager có thêm nhiều method | Large Class hay facade điều phối? |
| Eligibility rule xuất hiện ở controller và job | Duplicate Code hay policy adapter? |
| Một số method đọc nhiều field từ TenantPolicy | Feature Envy hay application orchestration? |
| Thêm status phải sửa 6 module | Shotgun Surgery hay các boundary cần phản ứng riêng? |
| confirmEnrollment có nhiều nhánh | Long Method hay workflow có các bước rõ? |

### Câu hỏi

1. Những thay đổi nào là trigger để review lại findings cũ?
2. Giả định “một tenant, một caller, xử lý đồng bộ” đã bị thay thế như thế nào?
3. Bạn sẽ lập bản đồ caller, module, event và data ownership ra sao?
4. Bằng chứng nào giúp phân biệt Large Class với facade điều phối có chủ đích?
5. Cách so sánh eligibility rule giữa controller và job để xác nhận Duplicate Code?
6. Điều gì cần kiểm tra trước khi Move Method ra khỏi EnrollmentManager để xử lý Feature Envy?
7. Sáu module cùng sửa status có đủ chứng minh Shotgun Surgery không? Nêu thêm bằng chứng cần tìm.
8. Event consumer có thể tạo smell mới nào về contract hoặc mapping?
9. Finding cũ nào có thể đóng sau thay đổi? Điều kiện đóng là gì?
10. Nếu chưa đủ bằng chứng về ownership, nên ghi finding ở trạng thái nào và đặt trigger review tiếp theo ra sao?
11. Chọn một refactor nhỏ, nêu test bảo vệ behavior và metric theo dõi.
12. Viết một review record ngắn gồm trigger, evidence, decision, owner và điều kiện xem lại.

### Gợi ý đối chiếu

- Trigger gồm tenant mới, caller mới, async event, read model và ownership thay đổi.
- Giả định cũ không còn đủ: nhiều tenant có policy khác nhau; nhiều entry point gọi cùng use case; một số side effect không còn đồng bộ.
- Bản đồ cần có controller, job, payment consumer, policy, repository, event schema, notification, certificate và report.
- Facade có thể điều phối nhiều capability nhưng không nên sở hữu nhiều policy không liên quan.
- Duplicate Code cần so semantics, điều kiện, error handling và test; tên method giống nhau chưa đủ.
- Move Method cần xác định invariant và dependency direction; tránh để entity gọi repository hoặc remote API.
- Sáu module có thể là các adapter hợp lệ; Shotgun Surgery mạnh hơn khi cùng một rule bị sao chép và phải sửa lặp.
- Event consumer có thể tạo Duplicate Code trong mapping hoặc Inconsistent Interfaces nếu contract không thống nhất.
- Finding chỉ đóng khi behavior đã có owner, test bảo vệ và bằng chứng sau thay đổi.
- Khi chưa rõ ownership, giữ trạng thái chưa đủ bằng chứng và đặt trigger sau khi domain owner xác nhận.
- Refactor nhỏ có thể tạo một EligibilityPolicy dùng chung với contract test cho controller/job; theo dõi số nơi triển khai rule và số file phải sửa cho lần đổi policy tiếp theo.

## 29. Những lỗi review thường gặp

### 29.1. Dùng checklist như luật cứng

Checklist hỗ trợ đặt câu hỏi, không thay thế hiểu biết domain. Không kết luận smell chỉ vì một ngưỡng LOC hoặc số method bị vượt.

### 29.2. Chỉ review file trong diff

Caller hoặc consumer không đổi code vẫn có thể bị ảnh hưởng bởi contract. Theo dõi boundary và usage.

### 29.3. Giữ finding cũ mà không kiểm tra lại

Finding có thể đã hết hiệu lực hoặc chuyển vị trí. Đọc code hiện tại và bằng chứng mới.

### 29.4. Đóng finding chỉ vì refactor đã merge

Merge không chứng minh rủi ro đã giảm. Cần test, cấu trúc và behavior sau thay đổi.

### 29.5. Tách class để làm đẹp số liệu

Nhiều class nhỏ có thể tăng coupling, indirection và coordination cost. Kiểm tra ownership và cohesion.

### 29.6. Gộp mọi logic tương tự

Hai rule có thể giống cú pháp nhưng khác policy. So sánh semantics trước khi tạo abstraction.

### 29.7. Đổ lỗi cho cá nhân hoặc team

Smell là tín hiệu về cấu trúc và điều kiện phát triển. Review tập trung vào nguyên nhân hệ thống, contract và ownership.

### 29.8. Không đặt điều kiện xem lại

Finding deferred không có trigger dễ bị quên. Ghi rõ thay đổi nào sẽ làm nhóm xem lại.

## 30. Ghi nhớ

**Rà soát code smell là hoạt động duy trì thiết kế theo sự thay đổi của sản phẩm, không phải một lần dọn dẹp rồi kết thúc.** Yêu cầu, kiến trúc, dữ liệu, dependency, ownership và tải vận hành có thể làm smell xuất hiện, biến mất hoặc chuyển sang vùng khác.

Trước mỗi thay đổi lớn, hãy hỏi:

1. **Giả định nào của thiết kế cũ vừa thay đổi?**
2. **Caller, data ownership và dependency boundary nào bị ảnh hưởng?**
3. **Finding cũ còn được bằng chứng hiện tại xác nhận không?**
4. **Thay đổi mới có tạo Long Method, Large Class, Duplicate Code, Feature Envy hoặc Shotgun Surgery ở nơi khác không?**
5. **Ta đã phân biệt symptom với root cause và false positive chưa?**
6. **Rủi ro đủ lớn để refactor ngay hay nên theo dõi có điều kiện?**
7. **Ai sở hữu quyết định và sự kiện nào sẽ kích hoạt lần review tiếp theo?**

Một review tốt để lại quyết định có thể kiểm tra lại: bằng chứng nào đã được dùng, smell nào còn hiệu lực, điều gì đã được cải thiện, rủi ro nào được chấp nhận và khi nào cần xem lại. **Thiết kế bền vững được duy trì bằng những lần đánh giá đúng lúc, có ngữ cảnh và có bằng chứng.**
