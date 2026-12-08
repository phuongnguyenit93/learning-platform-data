# Tránh tạo nhiều lớp nhỏ chỉ để giảm số dòng

> **Chương:** Lớp quá lớn (Large Class)  
> **Trọng tâm:** Đánh giá kích thước lớp cùng với trách nhiệm, mức gắn kết, bất biến và chi phí sửa đổi. Tách lớp khi đã xác định được ranh giới có ý nghĩa; tránh biến một lớp lớn thành hàng loạt lớp nhỏ phải phối hợp chặt chẽ chỉ để cải thiện chỉ số số dòng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **Large Class là dấu hiệu cần điều tra**, không phải quy tắc “lớp vượt N dòng thì sai”.
2. Phân biệt một lớp lớn nhưng **gắn kết quanh cùng khái niệm và bất biến** với một lớp gom nhiều trách nhiệm có lý do thay đổi độc lập.
3. Nhận diện tác hại của việc **tách lớp cơ học**: nhiều lớp trung gian, phụ thuộc vòng, rò rỉ trạng thái, tăng số điểm cần sửa và test phụ thuộc quá nhiều mock.
4. Kiểm chứng nhu cầu **Extract Class**, **Move Method** hoặc tách dịch vụ bằng quan hệ giữa dữ liệu và hành vi, lịch sử thay đổi, test và các chỉ số phù hợp.
5. Đề xuất refactoring vừa đủ, giữ nguyên hành vi, làm rõ người sở hữu quy tắc và đo lại chi phí của một thay đổi thực tế.

## 1. Lớp lớn không đồng nghĩa với lớp có quá nhiều trách nhiệm

Trong lập trình hướng đối tượng, **Large Class** thường chỉ lớp có nhiều phương thức, nhiều thuộc tính, nhiều nhánh xử lý, nhiều phụ thuộc hoặc dung lượng mã cao. Đây là một **code smell**: nó gợi ý khả năng lớp đang ôm quá nhiều việc và khó thay đổi. Tuy nhiên, việc **đếm dòng** chưa cho biết công việc ấy có thực sự thuộc nhiều trách nhiệm khác nhau hay không.

Giả sử một lớp mô tả **đơn hàng** có các phương thức thêm sản phẩm, bớt sản phẩm, kiểm tra trạng thái, xác nhận đơn, tính tổng và ngăn sửa đơn đã chốt. Nó có thể dài vì phải bảo vệ nhiều **bất biến của cùng một đối tượng miền**. Việc tách từng phương thức thành một lớp riêng có thể khiến bất biến bị phân tán và việc hiểu một lần xác nhận đơn đòi mở nhiều file.

Ngược lại, một lớp **OrderManager** vừa xử lý giá bán, gọi cổng thanh toán, ghi cơ sở dữ liệu, xuất PDF hóa đơn và tạo email quảng cáo có nhiều **lý do thay đổi độc lập**. Dù mỗi phương thức khá ngắn, lớp này vẫn có nguy cơ cần tách trách nhiệm.

Điểm cần phân biệt:

| Quan sát | Có thể là gì? | Cần xác minh |
| --- | --- | --- |
| Lớp 600 dòng với nhiều phương thức cùng thao tác trên trạng thái đơn hàng. | Một khái niệm miền có nhiều quy tắc và bất biến. | Các phương thức có thay đổi cùng một chính sách/vòng đời không? |
| Lớp 180 dòng nhưng vừa định dạng email vừa quyết định hạn mức tín dụng. | Trộn trách nhiệm dù lớp chưa “rất dài”. | Hai nhóm logic có chủ sở hữu và lý do thay đổi khác nhau không? |
| Lớp có hàng chục lời gọi đến thành phần khác. | Một use case điều phối nhiều bước hoặc một trung tâm phụ thuộc quá mức. | Nó chỉ phối hợp hay đang tự quyết định chính sách của các thành phần khác? |
| Lớp nhiều thuộc tính nhưng các phương thức dùng chung một số ít trường khác nhau. | Có thể có nhiều cụm trách nhiệm tách được. | Các cụm có bất biến, chu kỳ thay đổi và quyền sở hữu dữ liệu riêng không? |
| Lớp gồm các phương thức sinh tự động từ lược đồ. | Đặc thù mã được tạo. | Có nên thay đổi công cụ sinh hoặc schema, thay vì sửa thủ công từng lớp? |

**Không có ngưỡng LOC, số thuộc tính hoặc số method duy nhất áp dụng cho mọi dự án.** Mục tiêu của thiết kế là giảm rủi ro khi hiểu, kiểm thử và thay đổi, không phải đạt mục tiêu thẩm mỹ “mỗi class tối đa 100 dòng”.

## 2. Trách nhiệm là lý do thay đổi, không phải số lượng phương thức

Một cách thực dụng để suy luận về **Single Responsibility Principle (SRP)** là hỏi: **“Thành phần này cần thay đổi khi những quyết định của ai hoặc những loại yêu cầu nào thay đổi?”**

Một lớp có thể có mười phương thức nhưng chỉ chịu trách nhiệm duy trì vòng đời hợp lệ của **Enrollment**. Trái lại, lớp có ba phương thức vẫn có thể trộn thay đổi từ người phụ trách nghiệp vụ, nhóm giao diện và nhóm tích hợp thanh toán.

### 2.1. Phân biệt “nhiều thao tác” với “nhiều trách nhiệm”

Một số thao tác có thể cùng thuộc một trách nhiệm:

- **addLessonProgress**, **completeLesson**, **isCompleted**: cùng liên quan đến trạng thái hoàn thành của một lần ghi danh.
- **reserveItem**, **releaseItem**, **availableQuantity**: có thể cùng bảo vệ bất biến tồn kho.
- **applyDebit**, **applyCredit**, **balance**: có thể cùng thuộc một sổ cái hoặc tài khoản, tùy mô hình nghiệp vụ.

Nhưng các thao tác sau dễ có lý do thay đổi khác nhau:

- Tính **chính sách hoàn thành khóa học** khi quy định học tập thay đổi.
- **Lưu Enrollment** khi công nghệ lưu trữ hoặc transaction thay đổi.
- **Gửi email hoàn thành** khi template, ngôn ngữ hoặc dịch vụ gửi thay đổi.
- **Xuất báo cáo** khi định dạng và yêu cầu phân tích thay đổi.

Kết luận **không nên suy ra chỉ từ tên phương thức**. Ví dụ, “tính trạng thái hoàn thành” có thể thuộc chính Enrollment hoặc một chính sách chương trình học độc lập, phụ thuộc quy tắc thực tế.

### 2.2. Bất biến cần có nơi bảo vệ nhất quán

**Bất biến (invariant)** là điều luôn phải đúng tại các trạng thái hợp lệ của đối tượng. Ví dụ trong hệ thống học trực tuyến:

1. Không thể đánh dấu hoàn thành một bài không thuộc khóa đã ghi danh.
2. Một bài chỉ được tính một lần vào tiến độ, dù yêu cầu hoàn thành gửi lặp.
3. Không được tiếp tục thay đổi tiến độ nếu ghi danh đã hủy.
4. Trạng thái **COMPLETED** chỉ được đặt khi đủ các bài bắt buộc.

Những quy tắc có quan hệ chặt. Nếu chia mỗi bước thành một lớp sở hữu mảnh trạng thái khác nhau mà không có nơi kiểm soát chung, hệ thống có thể xuất hiện trạng thái **COMPLETED** dù còn thiếu bài, hoặc tiến độ tăng hai lần khi retry.

**Gắn kết cao (high cohesion)** không có nghĩa là “mọi method phải đọc mọi field”. Nó có nghĩa các hành vi cùng góp phần duy trì một ý nghĩa/trách nhiệm thống nhất và việc nhóm chúng giúp hiểu, giữ các bất biến và thay đổi chính xác hơn.

## 3. Tác dụng ngược khi tách lớp chỉ để giảm LOC

Giả sử một lớp **Enrollment** bị cảnh báo vì có 20 phương thức. Để mỗi lớp còn dưới 50 dòng, một nhóm tạo:

~~~text
Enrollment
  ├─ AddCompletedLesson
  ├─ RemoveCompletedLesson
  ├─ ValidateLesson
  ├─ ValidateEnrollmentStatus
  ├─ ComputeProgressPercent
  ├─ DetermineCompletionStatus
  ├─ CompleteEnrollment
  ├─ CancelEnrollment
  └─ EnrollmentStateMutator
~~~

Sơ đồ này **không tự động sai**: trong kiến trúc dùng command handler, mỗi handler có thể là một use case riêng với transaction, quyền truy cập và dependency cụ thể. Nhưng nếu các lớp trên chỉ gọi nhau hoặc cùng sửa trường trạng thái nội bộ của **Enrollment**, rất có thể nhóm đã **di chuyển sự phức tạp sang nhiều file**, thay vì giải quyết một nguyên nhân thiết kế.

### 3.1. Những chi phí dễ phát sinh

| Hiện tượng sau khi tách | Hậu quả thực tế |
| --- | --- |
| **Nhiều lớp chuyển tiếp** chỉ chứa một lời gọi sang lớp khác. | Đọc một quy tắc phải mở nhiều file mà không nhận thêm thông tin có ích. |
| **Trạng thái bị phơi bày** để các helper bên ngoài sửa. | Mất đóng gói; bất biến khó được bảo vệ tại một điểm. |
| **Phụ thuộc chéo hoặc vòng** giữa các lớp. | Khó khởi tạo, test và tách module; một thay đổi nhỏ lan qua nhiều lớp. |
| **Nhiều constructor parameter** hoặc dependency injection cho thao tác đơn giản. | Tăng chi phí cấu hình, mock và tìm hiểu vòng đời đối tượng. |
| **Một hành vi bị chia thành nhiều quyết định độc lập.** | Đổi quy tắc hoàn thành phải sửa nhiều nơi, dễ xuất hiện Shotgun Surgery. |
| **Tăng số loại/abstraction nhưng chưa có biến thể thật.** | Khó điều hướng, khó tìm nơi xử lý; YAGNI bị bỏ qua. |
| **Đóng gói biến thành get/set công khai hàng loạt.** | Một lớp “data bag” và nhiều lớp thao tác bên ngoài có thể tạo Feature Envy hoặc vi phạm bất biến. |

Đừng lấy **số class tăng** làm thước đo chất lượng. Một class quá lớn có thể cần tách, nhưng mười class nhỏ **không mặc nhiên** tốt hơn hai class có ranh giới rõ.

### 3.2. Một lớp chỉ có một method có luôn là sai?

**Không.** Một lớp nhỏ là hợp lý nếu nó có trách nhiệm, hợp đồng hoặc vòng đời độc lập:

- **Use-case handler** dùng để đặt ranh giới giao dịch, phân quyền và điều phối một thao tác.
- **Strategy** thể hiện một biến thể nghiệp vụ thực sự cần thay thế.
- **Adapter** cô lập một dịch vụ bên ngoài, giao thức hoặc API khó kiểm thử.
- **Validator** có chính sách riêng được tái sử dụng và quản lý độc lập.
- **Command object** hoặc **job** có cấu hình, lịch chạy, retry hoặc trạng thái riêng.

Một class nhỏ chỉ đáng lo khi tồn tại chủ yếu để “làm cho lớp kia ngắn đi”, không bổ sung ranh giới có ý nghĩa hoặc làm chi phí hiểu mã cao hơn.

## 4. Ví dụ: một lớp Enrollment dài nhưng gắn kết

Giả sử nền tảng học tập cần quản lý một lần ghi danh (**Enrollment**) với trạng thái, danh sách bài bắt buộc và tiến độ hoàn thành. Các quy tắc sau là **giả định của ví dụ**, không phải đặc tả cho mọi hệ thống:

- Ghi danh có một danh sách bài bắt buộc, danh sách không rỗng và không chứa mã trùng.
- Học viên được ghi nhận hoàn thành một bài nếu bài đó thuộc danh sách.
- Đánh dấu lại cùng bài không làm tăng tiến độ (idempotent tại cấp đối tượng).
- Khi đủ bài bắt buộc, trạng thái chuyển từ **ACTIVE** sang **COMPLETED**.
- Không cập nhật tiến độ sau khi **COMPLETED** hoặc **CANCELLED**.
- Có thể hủy một ghi danh **ACTIVE**, nhưng không hủy một ghi danh đã hoàn thành.

Những yêu cầu này liên quan đến **cùng trạng thái và cùng vòng đời**.

### 4.1. Giữ hành vi bảo vệ bất biến cùng nhau

Ví dụ TypeScript tự chứa sau có nhiều phương thức, nhưng mỗi phương thức đều phục vụ tính nhất quán của Enrollment:

~~~typescript
type EnrollmentStatus = "ACTIVE" | "COMPLETED" | "CANCELLED";

class Enrollment {
  private readonly requiredLessons: Set<string>;
  private readonly completedLessons = new Set<string>();
  private status: EnrollmentStatus = "ACTIVE";

  constructor(
    readonly id: string,
    readonly courseId: string,
    requiredLessonIds: readonly string[]
  ) {
    if (requiredLessonIds.length === 0) {
      throw new Error("Course must have required lessons");
    }

    this.requiredLessons = new Set(requiredLessonIds);
    if (this.requiredLessons.size !== requiredLessonIds.length) {
      throw new Error("Duplicate required lesson");
    }
  }

  completeLesson(lessonId: string): void {
    this.ensureActive();

    if (!this.requiredLessons.has(lessonId)) {
      throw new Error("Lesson not part of this enrollment");
    }

    this.completedLessons.add(lessonId);

    if (this.completedLessons.size === this.requiredLessons.size) {
      this.status = "COMPLETED";
    }
  }

  cancel(): void {
    this.ensureActive();
    this.status = "CANCELLED";
  }

  progressPercent(): number {
    return Math.floor(
      this.completedLessons.size * 100 / this.requiredLessons.size
    );
  }

  getStatus(): EnrollmentStatus {
    return this.status;
  }

  hasCompleted(lessonId: string): boolean {
    return this.completedLessons.has(lessonId);
  }

  private ensureActive(): void {
    if (this.status !== "ACTIVE") {
      throw new Error("Enrollment is not active");
    }
  }
}
~~~

Điểm đáng chú ý:

1. **requiredLessons**, **completedLessons** và **status** được giữ **private**; bên ngoài không thể tự đặt trạng thái **COMPLETED** mà bỏ qua kiểm tra.
2. **completeLesson** và **cancel** đều đi qua quy tắc **ensureActive**; giữ cùng bất biến tại một nơi.
3. **Set** ngăn một bài được tính hai lần; người gọi không cần tự phối hợp nhiều helper để giữ tiến độ.
4. **progressPercent** là phép suy ra từ cùng trạng thái; không cần lưu thêm một trường mutable dễ lệch với danh sách đã hoàn thành.
5. Các phương thức có thể dài thêm khi hệ thống có quy tắc học tập cụ thể, nhưng **trách nhiệm vẫn có thể là duy trì tiến độ và vòng đời của một Enrollment**.

Đây không phải thiết kế bất biến cho mọi ứng dụng. Khi một khóa có bài tự chọn, bài bắt buộc theo phiên bản chương trình, điểm tối thiểu hoặc chính sách hoàn thành do người quản trị cấu hình, ta cần xem lại **ai sở hữu quy tắc** và dữ liệu nào được chốt tại thời điểm ghi danh.

### 4.2. Tách vụn cơ học làm mất ranh giới bảo vệ trạng thái

Ví dụ thiết kế sau **cố ý minh họa rủi ro**:

~~~typescript
type MutableEnrollmentData = {
  status: EnrollmentStatus;
  required: Set<string>;
  completed: Set<string>;
};

class AddCompletedLesson {
  run(data: MutableEnrollmentData, lessonId: string): void {
    data.completed.add(lessonId);
  }
}

class MarkEnrollmentCompleted {
  run(data: MutableEnrollmentData): void {
    data.status = "COMPLETED";
  }
}
~~~

Hai lớp nhỏ và dễ đọc, nhưng các phương thức của chúng **không kiểm tra** bài có thuộc khóa, ghi danh có đang ACTIVE hay mọi bài đã hoàn thành chưa. Người gọi có thể gọi **MarkEnrollmentCompleted** trước **AddCompletedLesson**, hoặc thêm bài không hợp lệ. Nếu các validator ở những lớp khác, mọi caller phải nhớ gọi đúng thứ tự, và bất biến khó bảo vệ đồng nhất.

Vấn đề không nằm ở việc **class ít dòng**, mà nằm ở **quyền sở hữu bất biến bị phân tán**. Những thao tác này nên được điều phối thông qua một ranh giới đáng tin cậy; trong ví dụ, **Enrollment.completeLesson** là một nơi phù hợp.

Nếu dự án dùng command handler riêng cho từng use case, handler vẫn có thể tồn tại; nó nên **gọi hành vi công khai đã bảo vệ bất biến** của Enrollment, thay vì trực tiếp sửa dữ liệu nội bộ.

~~~typescript
class CompleteLessonHandler {
  run(enrollment: Enrollment, lessonId: string): void {
    enrollment.completeLesson(lessonId);
  }
}
~~~

Handler trên không làm sai dữ liệu. Tuy vậy, nếu chỉ có một lời gọi như vậy và không có transaction, authorization, logging hay mục đích kiến trúc khác, phải hỏi **lớp này mang thêm giá trị gì**. Giữ hoặc bỏ handler tùy bối cảnh, không dựa trên nguyên tắc “mỗi action một class”.

## 5. Khi lớp thật sự đang gánh nhiều trách nhiệm

Giữ Enrollment gắn kết **không đồng nghĩa** cho phép nó chứa mọi thứ liên quan đến ghi danh. Giả sử phiên bản mở rộng có các nhóm thao tác:

~~~text
EnrollmentManager
  - completeLesson()
  - cancelEnrollment()
  - calculateProgress()
  - loadEnrollmentFromSql()
  - saveEnrollmentToSql()
  - renderCompletionEmailHtml()
  - sendCompletionEmail()
  - exportMonthlyEnrollmentCsv()
~~~

Có thể tìm ra nhiều **lý do thay đổi**:

| Nhóm hành vi | Lý do thay đổi điển hình | Nơi sở hữu có thể phù hợp |
| --- | --- | --- |
| Quy tắc hoàn thành, hủy, tiến độ. | Chính sách đào tạo và vòng đời ghi danh thay đổi. | **Enrollment** hoặc **CompletionPolicy** nếu chính sách có vòng đời độc lập. |
| Tải/lưu SQL. | Schema, ORM, transaction hoặc cách lưu dữ liệu thay đổi. | **EnrollmentRepository** và adapter lưu trữ. |
| Soạn/gửi email. | Template, đa ngôn ngữ, cấu hình nhà cung cấp email thay đổi. | Thành phần thông báo hoặc adapter gửi email. |
| Xuất CSV theo tháng. | Yêu cầu báo cáo và định dạng xuất thay đổi. | Thành phần báo cáo/xuất dữ liệu. |
| Thực hiện trọn use case. | Thứ tự load → cập nhật → save → thông báo. | **Application service** hoặc handler điều phối phù hợp. |

Bảng này là **giả thuyết thiết kế**; phải đọc caller, dữ liệu và yêu cầu thực tế trước khi trích xuất. Ví dụ, **CompletionPolicy** riêng chỉ có ích khi quy tắc hoàn thành thật sự biến thiên hoặc có hợp đồng riêng; nếu quy tắc cố định và gắn với Enrollment, đưa vào một class khác có thể làm khó hiểu hơn.

### 5.1. Một đường tách hợp lý: miền giữ bất biến, ứng dụng điều phối I/O

Giữ **Enrollment** như phần 4, đưa thao tác tải/lưu và phát thông báo ra khỏi đối tượng miền:

~~~typescript
interface EnrollmentRepository {
  findById(id: string): Promise<Enrollment>;
  save(enrollment: Enrollment): Promise<void>;
}

interface CompletionNotifier {
  notifyCompletion(enrollmentId: string): Promise<void>;
}

class EnrollmentApplicationService {
  constructor(
    private readonly repository: EnrollmentRepository,
    private readonly notifier: CompletionNotifier
  ) {}

  async completeLesson(
    enrollmentId: string,
    lessonId: string
  ): Promise<void> {
    const enrollment = await this.repository.findById(enrollmentId);
    const previousStatus = enrollment.getStatus();

    enrollment.completeLesson(lessonId);
    await this.repository.save(enrollment);

    if (
      previousStatus !== "COMPLETED" &&
      enrollment.getStatus() === "COMPLETED"
    ) {
      await this.notifier.notifyCompletion(enrollment.id);
    }
  }
}
~~~

Trong ví dụ này:

- **Enrollment** quyết định bài nào hợp lệ và khi nào hoàn tất; ứng dụng **không tính lại** điều kiện hoàn thành.
- **EnrollmentRepository** mang trách nhiệm lưu trữ; **CompletionNotifier** mang trách nhiệm gửi thông báo.
- **EnrollmentApplicationService** điều phối một use case và thứ tự I/O, không sở hữu các quy tắc tiến độ.
- Số lớp tăng **có lý do rõ**: miền, lưu trữ, thông báo và điều phối thực sự thay đổi vì những yêu cầu khác nhau.

Đoạn mã là minh họa ranh giới trách nhiệm, **chưa giải quyết toàn bộ điều kiện chạy đồng thời**. Trong hệ thống thật, hai tiến trình có thể tải cùng phiên bản Enrollment và ghi đè tiến độ của nhau; cần kiểm soát phiên bản, transaction hoặc cơ chế phù hợp. Việc lưu thành công nhưng gửi thông báo thất bại có thể cần retry/outbox; việc ứng dụng xử lý lặp cần chống gửi email trùng nếu đó là ràng buộc. **Tách lớp không tự giải quyết tính nhất quán và độ tin cậy.**

### 5.2. Không có quy tắc “mỗi phương thức một service”

Chuyển **progressPercent**, **hasCompleted**, **getStatus** thành ba service riêng thường làm người dùng API phải giữ thêm ba đối tượng mà không cải thiện việc bảo vệ trạng thái. Ngược lại, **CompletionNotifier** có trách nhiệm độc lập vì thay nhà cung cấp email không nên đòi sửa **Enrollment.completeLesson**.

Hãy xét **mức liên hệ giữa hành vi và dữ liệu**:

~~~mermaid
flowchart LR
  A["Enrollment\nTrạng thái và bất biến"] -->|thay đổi trạng thái| B["EnrollmentApplicationService\nĐiều phối use case"]
  B -->|save| C["EnrollmentRepository\nLưu trữ"]
  B -->|notify| D["CompletionNotifier\nThông báo"]
~~~

Các mũi tên trong sơ đồ chỉ **vai trò giao tiếp và trình tự khái niệm**, không biểu diễn hướng dependency code chính xác: trong mã mẫu, application service **gọi** Enrollment và các cổng I/O. Phần điều phối phụ thuộc vào hành vi của miền và hợp đồng tích hợp, còn lớp miền không phụ thuộc vào trình gửi email hay SQL.

## 6. Tìm ranh giới tách lớp bằng chứng cứ, không bằng đếm dòng

Trước khi **Extract Class**, hãy điều tra theo bốn câu hỏi:

1. **Ai sở hữu trạng thái và bất biến?** Những phương thức nào phải hoạt động cùng nhau để dữ liệu luôn hợp lệ?
2. **Phần nào thay đổi cùng nhau?** Nhóm hành vi nào bị tác động bởi cùng một quyết định, và nhóm nào thường thay đổi độc lập?
3. **Phụ thuộc hiện tại có hợp lý không?** Lớp có đang biết chi tiết web, DB, email hoặc nhiều module không thuộc trách nhiệm của nó?
4. **Nếu tách, người gọi phải biết thêm điều gì?** API và các quy tắc phối hợp có trở nên đơn giản hơn hay tăng số bước phải tự ghi nhớ?

### 6.1. Dựng ma trận phương thức – dữ liệu

Một công cụ thủ công hữu ích là đánh dấu phương thức nào sử dụng nhóm thuộc tính nào:

| Phương thức trong EnrollmentManager | Trạng thái tiến độ | Dữ liệu SQL/ORM | Template email | Cấu hình báo cáo |
| --- | :---: | :---: | :---: | :---: |
| **completeLesson** | ✓ |  |  |  |
| **cancelEnrollment** | ✓ |  |  |  |
| **progressPercent** | ✓ |  |  |  |
| **loadEnrollmentFromSql** | ✓ | ✓ |  |  |
| **saveEnrollmentToSql** | ✓ | ✓ |  |  |
| **renderCompletionEmailHtml** | ✓ |  | ✓ |  |
| **exportMonthlyEnrollmentCsv** |  | ✓ |  | ✓ |

Bảng gợi ý những cụm liên quan đến **trạng thái miền**, **lưu trữ**, **thông báo** và **báo cáo**. Nhưng cột có dấu ✓ không tự động thành một class. Cần kiểm tra:

- Một phương thức chỉ **đọc** tiến độ để trình bày hay đang **quyết định** chính sách tiến độ?
- SQL là chi tiết triển khai được ẩn tốt hay đã lan vào entity?
- Cụm phương thức có **hợp đồng và vòng đời độc lập** không?
- Sau khi tách, các lớp có phải trao đổi lại hàng loạt trường private qua getter/setter không?

Nếu một nhóm phương thức chia sẻ cùng bất biến và dữ liệu sâu bên trong, việc giữ chúng gần nhau thường giảm rủi ro hơn là phân tán.

### 6.2. Dựng ma trận “lý do thay đổi”

Thử dùng ba yêu cầu đại diện:

| Yêu cầu | Quy tắc tiến độ | Lưu trữ | Thông báo | Báo cáo |
| --- | :---: | :---: | :---: | :---: |
| Thêm điều kiện đủ điểm mới được hoàn thành. | Thay đổi | Có thể thay đổi schema nếu cần | Có thể đổi nội dung | Có thể đổi cột báo cáo |
| Chuyển nhà cung cấp email. | Không | Không | Thay đổi | Không |
| Đổi định dạng báo cáo từ CSV sang XLSX. | Không | Có thể điều chỉnh truy vấn | Không | Thay đổi |

Yêu cầu thứ nhất có thể làm **nhiều nhóm** cùng sửa vì nhiều sản phẩm đầu ra hợp lệ phải phản ánh quy tắc mới. Điều đó **không tự chứng minh Shotgun Surgery**. Phải phân biệt nơi **định nghĩa lại quyết định tiến độ** với nơi chỉ chuyển đổi hoặc hiển thị kết quả.

Yêu cầu thứ hai là bằng chứng mạnh rằng code gửi email nên độc lập với bất biến của Enrollment: việc đổi SMTP/provider không liên quan tới điều kiện hoàn thành bài.

### 6.3. Bằng chứng nào cần ưu tiên?

| Nguồn | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Git/PR history** | Nhìn nhóm method/file thay đổi vì cùng yêu cầu, lý do và lỗi phát sinh. | Co-change từ rename, format hoặc phát hành có thể tạo tín hiệu giả. |
| **Test hiện có** | Xem ranh giới hành vi, bất biến nào được bảo vệ và thao tác nào cần dựng nhiều phụ thuộc. | Coverage cao không đảm bảo assertion đủ hoặc đặc tả đúng. |
| **Call graph / dependency graph** | Xem ai gọi ai, lớp nào biết quá nhiều chi tiết ngoại vi và hướng phụ thuộc. | Gọi động/dependency injection có thể không xuất hiện đầy đủ trong biểu đồ tĩnh. |
| **Ma trận phương thức – field** | Nhìn các cụm hành vi dùng chung dữ liệu và phần có ít tương tác. | Cùng truy cập field không chứng minh cùng trách nhiệm; chỉ gọi getter cũng được tính truy cập. |
| **Bug report / incident** | Tìm sai lệch do bất biến bị phân tán hoặc thay đổi một nơi gây lỗi nơi khác. | Một incident đơn lẻ chưa phản ánh xu hướng lâu dài. |
| **Trao đổi với người hiểu domain** | Xác minh đâu là quyết định nghiệp vụ, ai có quyền đổi và chính sách có biến thể không. | Cần đối chiếu với mã chạy, test, hợp đồng và tài liệu. |
| **Số liệu churn, coupling, cohesion** | Tìm lớp đáng ưu tiên điều tra và theo dõi thay đổi theo thời gian. | Không có một ngưỡng áp dụng chung cho mọi dự án hoặc kiến trúc. |

**Lưu ý:** Không nên tự động suy rằng hai method “đổi cùng commit” là một trách nhiệm. Một pull request lớn có thể cập nhật nhiều thành phần vì một tính năng mới. Hãy đọc **nguyên nhân**, không chỉ thống kê số lần.

## 7. Dùng chỉ số đúng mục đích

Các công cụ phân tích tĩnh có thể báo cáo **LOC**, **số phương thức**, **weighted methods per class (WMC)**, **lack of cohesion of methods (LCOM)**, **coupling between objects (CBO)** hoặc **response for a class (RFC)**. Chúng giúp tìm nơi cần đọc kỹ, nhưng không thay thế mô hình trách nhiệm.

| Chỉ số | Có thể gợi ý | Không thể kết luận một mình |
| --- | --- | --- |
| **LOC / số method** | Lớp có bề mặt mã lớn, cần dành thời gian xem. | Lớp chứa nhiều trách nhiệm hoặc phải tách ngay. |
| **WMC** | Tổng mức phức tạp của các method theo cách tính công cụ, giúp ưu tiên vùng khó. | Độ phức tạp đó là lỗi thiết kế thay vì yêu cầu nghiệp vụ. |
| **LCOM / cohesion proxy** | Method sử dụng các field rất khác nhau có thể gợi ý cụm trách nhiệm. | Một giá trị LCOM cụ thể đủ để quyết định tách; các biến thể công thức LCOM cho kết quả khác nhau. |
| **CBO / fan-out** | Lớp biết nhiều loại phụ thuộc, có nguy cơ khó test hoặc thay đổi. | Tầng điều phối có fan-out cao nhất thiết là sai. |
| **RFC** | Một thông điệp gửi cho đối tượng có thể kích hoạt nhiều thao tác, gợi ý bề mặt hành vi lớn. | Nhiều method được gọi luôn tương đương thiếu gắn kết. |
| **Churn và co-change** | Những nơi đổi nhiều hoặc thường phải phối hợp khi sửa. | Lịch sử thay đổi luôn phản ánh đúng ranh giới thiết kế. |
| **Số class và số tầng gọi sau refactor** | Phát hiện nguy cơ chia vụn, chuyển qua nhiều file và tăng chi phí điều hướng. | Càng ít class càng tốt, bất kể kiến trúc. |

Nếu sau khi tách, LOC của class gốc giảm 70% nhưng **LCOM**, phụ thuộc vòng, số mock trong test và số điểm phải sửa cho một chính sách tăng, chưa chắc thiết kế đã tốt hơn.

Nên ghi thêm những thước đo **gắn với công việc thực tế**: một yêu cầu thay đổi cần sửa những nơi ra quyết định nào, có bao nhiêu lần chuyển file để theo dấu một quy tắc, cần bao nhiêu bộ test, có bao nhiêu thay đổi bị bỏ sót ở các PR trước. Các con số này phải được đọc cùng bối cảnh nghiệp vụ, không dùng như bảng xếp hạng máy móc.

## 8. Cân bằng Extract Class, Move Method và giữ nguyên

Đừng ánh xạ cố định “Large Class → Extract Class”. Hãy xem **nguyên nhân được bằng chứng ủng hộ**:

| Tình huống | Lựa chọn đáng cân nhắc | Tránh |
| --- | --- | --- |
| Lớp có nhiều method cùng bảo vệ một vòng đời và bất biến. | **Giữ chung**, cải thiện tên, gom private helper có ý nghĩa, tăng test biên. | Tạo một class cho từng thao tác và cho chúng sửa trạng thái trực tiếp. |
| Một lớp vừa duy trì quy tắc miền vừa lưu SQL và gửi email. | Tách **hành vi miền**, **repository** và **notification port/adapter** theo trách nhiệm đã xác nhận. | Chuyển bất biến sang service bên ngoài làm entity chỉ còn getter/setter. |
| Có nhiều nhóm field/method rất ít tương tác và thay đổi độc lập. | **Extract Class**, chuyển dữ liệu và hành vi liên quan đi cùng nhau. | Chỉ chuyển method, để dữ liệu ở lớp cũ và tạo loạt getter công khai. |
| Một method dùng chủ yếu dữ liệu của đối tượng khác và quyết định quy tắc của nó. | **Move Method** đến chủ sở hữu đúng, hoặc domain service phù hợp. | Chuyển cả điều phối I/O vào entity chỉ vì có Feature Envy. |
| Các biến thể chính sách đang chạy thật sự khác nhau. | Policy/Strategy hoặc module theo biến thể nếu dễ kiểm thử và mở rộng. | Registry/factory nhiều tầng cho biến thể tương lai chưa xác nhận. |
| Class dài vì thuật toán hoặc mã sinh tự động thống nhất. | Giữ cấu trúc thích hợp, tăng khả năng đọc/kiểm chứng hoặc sửa generator. | Tách rời các bước thuật toán chặt chẽ chỉ vì ngưỡng LOC. |
| Một thay đổi chính sách buộc sửa nhiều lớp nhỏ đang tự quyết định cùng điều kiện. | Gom **quyết định** về nguồn duy nhất, để nơi khác tiêu thụ kết quả. | Gom toàn bộ thao tác trình bày và I/O thành một God Class mới. |

### 8.1. Extract Class đúng nghĩa phải di chuyển trách nhiệm

Một refactor chỉ **di chuyển code** chưa chắc đã tách trách nhiệm. Ví dụ:

~~~typescript
class Enrollment {
  private readonly helper = new ProgressHelper(this);

  getProgress(): number {
    return this.helper.compute();
  }

  // Rất nhiều getter để ProgressHelper tự lấy trạng thái bên trong...
}
~~~

Nếu **ProgressHelper** phải gọi một loạt getter của Enrollment, còn Enrollment vẫn phải biết quá nhiều về việc helper hoạt động, ta đã tạo một tầng gián tiếp mà **quyền sở hữu dữ liệu không thay đổi**. Kỹ thuật **Extract Class** có ý nghĩa khi phần dữ liệu và hành vi thật sự tạo thành một khái niệm riêng có hợp đồng rõ, có thể thay đổi tương đối độc lập.

Trong một số hệ thống, **ProgressPolicy** có thể là khái niệm riêng vì điều kiện hoàn thành phụ thuộc khóa, chương trình, ngày hiệu lực và chứng chỉ. Khi đó cần mô hình hóa cả **nguồn dữ liệu và các biến thể** của policy, không đơn thuần đặt cùng phép chia phần trăm vào class mới.

### 8.2. Đừng cắt rời các thao tác bắt buộc nguyên tử

Giả sử một trạng thái tồn kho cần **kiểm tra số lượng và trừ số lượng** như một thao tác nhất quán. Nếu tách thành hai service được gọi tự do:

~~~text
InventoryCheckService.hasEnough(sku, qty)
InventoryUpdateService.subtract(sku, qty)
~~~

hai request có thể cùng thấy “đủ hàng” rồi cùng trừ; thao tác kiểm tra và cập nhật không còn được bảo đảm nguyên tử. Thay đổi cấu trúc không thay thế transaction, optimistic locking hoặc cơ chế điều phối nhất quán phù hợp.

Một ranh giới tốt cần bảo vệ **bất biến trên tất cả đường thực thi**, kể cả lỗi và đồng thời. Không được gọi việc xóa check hoặc phá tính nguyên tử là “làm đơn giản class”.

## 9. Quy trình refactoring không chạy theo số dòng

### Bước 1 — Chọn một thay đổi cụ thể đang khó

Ví dụ: “Thay quy tắc học viên hoàn thành khóa khi đạt 80% bài bắt buộc”, hoặc “Đổi nhà cung cấp gửi email hoàn thành”. Hai yêu cầu này tác động đến **hai loại trách nhiệm khác nhau**; chúng giúp xem ranh giới hiện tại có phù hợp không.

### Bước 2 — Đọc phương thức và caller trước khi chia nhóm

Ghi những phương thức public nào được caller sử dụng; nơi nào đang đọc/ghi trạng thái; đâu là tác dụng phụ; những phần nào đòi thứ tự thực thi. Cần biết **API hiện tại được dùng thế nào** để không chuyển method rồi vô tình thay đổi hành vi hoặc phá hợp đồng.

### Bước 3 — Lập bản đồ bất biến và lý do thay đổi

Nhóm method theo **trách nhiệm thực**, dữ liệu/bất biến và sự kiện khiến chúng thay đổi. Tìm nhóm có thể tách mà vẫn có contract rõ. Hãy đặt một giả thuyết đối lập: **“Nếu giữ chung, điều gì thật sự khó?”**.

### Bước 4 — Bảo vệ hành vi hiện có

Nếu thiếu đặc tả, viết **characterization tests** cho những ca quan sát được; nếu yêu cầu đã xác nhận, viết test cho bất biến và điều kiện biên. Với Enrollment minh họa, các ca quan trọng gồm:

- Bài thuộc khóa và bài không thuộc khóa.
- Gọi hoàn thành lặp khi còn ACTIVE.
- Chuyển sang COMPLETED khi vừa đủ số bài.
- Không đánh dấu tiếp sau COMPLETED/CANCELLED.
- Không hủy ghi danh đã COMPLETED.
- Tiến độ không thể vượt 100% do bài trùng.

### Bước 5 — Thực hiện bước nhỏ nhất xử lý nguyên nhân

Nếu lỗi chỉ là tên và luồng đọc khó, **Rename/Extract Method** có thể đủ. Nếu có cụm trách nhiệm rõ, dùng **Extract Class/Move Method** và di chuyển dữ liệu cùng hành vi. Nếu một thao tác chỉ đơn thuần gọi một phương thức của entity, xem handler có thật sự cần thiết trong kiến trúc hay không.

### Bước 6 — Kiểm tra kết quả bằng cùng kịch bản thay đổi

Thử lại hai yêu cầu ở bước 1. Sau refactor, thay chính sách tiến độ có cần sửa email provider không? Đổi nhà cung cấp email có làm thay đổi bất biến Enrollment không? Người đọc cần mở bao nhiêu file để hiểu điều kiện hoàn thành? Các test về trạng thái và tính nhất quán còn xanh không?

Refactoring thành công khi **chi phí sửa những thay đổi có thật giảm** và các bất biến vẫn được bảo vệ; class gốc ngắn hơn chỉ là một hệ quả có thể có.

## 10. Kiểm thử trước và sau khi tách lớp

Với ví dụ Enrollment ở mục 4, những test sau cho thấy trách nhiệm và bất biến có thể được kiểm tra trực tiếp trên entity:

~~~typescript
// Ví dụ dùng Jest hoặc Vitest.
describe("Enrollment invariant", () => {
  it("moves to completed only when all required lessons are done", () => {
    const enrollment = new Enrollment(
      "enr-1", "course-1", ["lesson-a", "lesson-b"]
    );

    enrollment.completeLesson("lesson-a");
    expect(enrollment.getStatus()).toBe("ACTIVE");
    expect(enrollment.progressPercent()).toBe(50);

    enrollment.completeLesson("lesson-a"); // Thao tác lặp
    expect(enrollment.progressPercent()).toBe(50);

    enrollment.completeLesson("lesson-b");
    expect(enrollment.getStatus()).toBe("COMPLETED");
    expect(enrollment.progressPercent()).toBe(100);
  });

  it("rejects lessons outside the enrollment", () => {
    const enrollment = new Enrollment(
      "enr-2", "course-1", ["lesson-a"]
    );
    expect(() => enrollment.completeLesson("other"))
      .toThrow("Lesson not part of this enrollment");
    expect(enrollment.progressPercent()).toBe(0);
  });

  it("does not permit changes after cancellation", () => {
    const enrollment = new Enrollment(
      "enr-3", "course-1", ["lesson-a"]
    );
    enrollment.cancel();

    expect(enrollment.getStatus()).toBe("CANCELLED");
    expect(() => enrollment.completeLesson("lesson-a"))
      .toThrow("Enrollment is not active");
  });

  it("does not permit cancelling a completed enrollment", () => {
    const enrollment = new Enrollment(
      "enr-4", "course-1", ["lesson-a"]
    );
    enrollment.completeLesson("lesson-a");

    expect(() => enrollment.cancel())
      .toThrow("Enrollment is not active");
  });
});
~~~

Trong triển khai thật, test trên cần được bổ sung cho hành vi reload từ repository, xử lý cạnh tranh ghi và thông báo nếu những yêu cầu đó tồn tại. Các unit test minh họa **bất biến cục bộ**, không chứng minh an toàn phân tán hoặc độ tin cậy của email.

### 10.1. Dấu hiệu cảnh báo sau khi refactor test

- Một test hành vi đơn giản trước đây chỉ cần một entity, nay cần tạo **8 mock** vì chính sách được chia vào nhiều helper có phụ thuộc chéo.
- Việc kiểm tra hoàn tất phải biết gọi **validate → update progress → update status** đúng thứ tự; bỏ một bước khiến trạng thái sai.
- Test của một module bị hỏng vì thay một interface không liên quan đến trách nhiệm của nó.
- Cùng một chính sách được khẳng định bằng nhiều test nhưng thực thi lại nằm rải rác ở nhiều lớp.

Những tín hiệu này không đủ kết luận một mình. Một use-case test tích hợp có thể cần nhiều thành phần đúng theo kiến trúc. Hãy phân biệt **mock do ranh giới I/O thực sự** với **mock do những lớp chuyển tiếp không mang quyết định**.

## 11. Tình huống ra quyết định trong code review

### Tình huống A — Entity có 500 dòng, một vòng đời nhất quán

**Quan sát:** **Invoice** có nhiều phương thức cập nhật dòng hóa đơn, điều chỉnh thuế, xác nhận và hủy. Chúng sử dụng cùng trạng thái và luôn phải bảo vệ một bộ bất biến kế toán. Các yêu cầu liên quan thường khiến nhiều method thay đổi cùng nhau.

**Giả thuyết:** lớp lớn do nghiệp vụ có nhiều quy tắc hợp lệ, không nhất thiết do trộn trách nhiệm. Có thể cải thiện cách đặt tên, tổ chức private helper và test. Việc tách thành **TaxSetter**, **InvoiceStatusSetter**, **InvoiceLineSetter** chỉ vì LOC có nguy cơ làm mất đóng gói. Nếu chính sách thuế có owner và vòng đời độc lập, **TaxPolicy** riêng mới cần được cân nhắc.

### Tình huống B — God Class chưa tới 300 dòng

**Quan sát:** **CustomerProfileManager** có các method: cập nhật thông tin, kiểm tra hạn mức mua trả góp, tạo HTML email và gọi hệ thống SMS. Lịch sử thay đổi cho thấy chỉnh template thường gây conflict với chỉnh quy tắc hạn mức.

**Giả thuyết:** class đang ôm nhiều trách nhiệm dù không quá dài. Có cơ sở tách chính sách hạn mức khỏi adapter thông báo; giữ phần quản lý hồ sơ và bất biến ở nơi phù hợp. Không cần tạo class riêng cho từng trường dữ liệu cá nhân.

### Tình huống C — “Mỗi thao tác một service” sau refactor

**Quan sát:** **CourseProgressService** bị chia thành **ProgressGetService**, **ProgressIncrementService**, **ProgressValidateService** và **ProgressStatusUpdateService**. Để hoàn thành một bài, caller phải gọi cả ba service ghi theo thứ tự.

**Rủi ro:** caller mới có thể bỏ qua validate hoặc cập nhật status, dẫn đến tiến độ 100% nhưng trạng thái vẫn ACTIVE. Nên đặt một thao tác **completeLesson** làm ranh giới bảo vệ bất biến. Các lớp use case chỉ nên điều phối hoặc gọi contract đó, không tự lặp lại chính sách.

### Tình huống D — Class nhỏ phục vụ kiến trúc có căn cứ

**Quan sát:** dự án có một **ProcessRefundHandler** khoảng 30 dòng. Nó mở transaction, tải đơn, yêu cầu entity áp quy tắc hoàn tiền, lưu, gửi sự kiện và kiểm soát quyền; mỗi bước có contract rõ.

**Đánh giá:** nhỏ nhưng **có trách nhiệm điều phối độc lập**, giúp test use case và giữ ranh giới giao dịch. Không cần gộp handler vào entity chỉ vì muốn giảm số class. Số dòng không đánh giá được giá trị của lớp.

### Tình huống E — Tách theo nhóm method nhưng bỏ quên dữ liệu

**Quan sát:** tách toàn bộ phương thức định giá khỏi **Order** thành **PricingHelper**, nhưng PricingHelper cần 20 getter từ Order và tính lại tổng tiền ở nhiều bước.

**Rủi ro:** trách nhiệm dữ liệu và hành vi bị kéo xa nhau; phát sinh **Feature Envy** và đường phụ thuộc phức tạp. Cần xác minh liệu **PriceQuote** hoặc **PricingPolicy** có phải khái niệm miền độc lập, có input/output rõ hay hành vi nên ở lại Order. Chỉ tách khi tìm ra ranh giới có ý nghĩa.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tách một lớp 700 dòng

Lớp **Schedule** có 700 dòng do xử lý lịch học, khung giờ, trùng lịch và lịch lặp. Mọi phương thức đều tham gia giữ bất biến không trùng buổi; test đầy đủ, nhóm sửa theo một đặc tả lịch học.

**Câu hỏi:** Có nên bắt đầu bằng cách chia mỗi method thành một class dưới 50 dòng không?

**Gợi ý:** Chưa có bằng chứng. Trước hết hãy tìm những khái niệm độc lập thật như **RecurrenceRule** hoặc **TimeSlot** nếu chúng mang hành vi/bất biến riêng. Nếu không, giữ một lớp gắn kết, cải thiện tên, bố cục, private helper và test. Phạm vi trách nhiệm quan trọng hơn số dòng.

### Bài 2 — Lớp vừa tính giá vừa gửi email

**OrderManager** có 220 dòng, gồm **calculateTotal**, **applyCoupon**, **renderEmail** và **sendEmail**. Những thay đổi giao diện email thường không liên quan đến chính sách giá.

**Câu hỏi:** Vì sao có cơ sở tách dù lớp không cực lớn?

**Gợi ý:** Chính sách giá và cơ chế thông báo có hai lý do thay đổi khác nhau. Một module sở hữu giá và adapter thông báo có hợp đồng rõ có thể giảm coupling. Không nhất thiết phải tạo class cho từng phép cộng trong **calculateTotal**.

### Bài 3 — Ba service ngắn làm lộ dữ liệu

Sau khi tách **Enrollment**, các service ngoài cần gọi **setStatus**, **setCompletedCount**, **setRequiredCount**. Lần retry yêu cầu làm **completedCount** vượt quá **requiredCount**.

**Câu hỏi:** Thiết kế đã mất điều gì, và nên xem lại kỹ thuật nào?

**Gợi ý:** Bất biến bị rò rỉ khỏi một ranh giới kiểm soát. Hãy đưa hành vi hoàn thành vào entity/aggregate hoặc một nơi sở hữu trạng thái nhất quán; giới hạn setter, cung cấp API mang ý nghĩa miền, test lần gọi lặp và cạnh tranh ghi.

### Bài 4 — Khi nào lớp nhỏ hợp lý?

Một handler **SendCertificateEmail** chỉ 25 dòng, xử lý riêng retry, chọn ngôn ngữ thông báo và gọi dịch vụ gửi email. Một PR muốn nhập nó vào **Enrollment** vì “quá ít dòng”.

**Câu hỏi:** Bạn có chấp nhận không?

**Gợi ý:** Không nên chỉ dựa vào kích thước. Gửi email có phụ thuộc và vòng đời vận hành riêng. Có thể giữ handler/adapter độc lập để đổi provider hoặc retry mà không ảnh hưởng quy tắc Enrollment; kiểm tra tên, contract và trách nhiệm thực tế.

### Bài 5 — Chỉ số trước/sau rất đẹp

Sau refactor, lớp ban đầu từ 900 xuống 150 dòng; tổng số class tăng từ 3 lên 25. Một thay đổi nhỏ cần sửa 9 class, số mock trong test tăng gấp ba, thường xuyên có vòng phụ thuộc.

**Câu hỏi:** Phải kết luận thế nào?

**Gợi ý:** Giảm LOC của một class không đủ chứng minh thành công. Các dấu hiệu còn lại gợi ý chia vụn và phụ thuộc tăng; cần đo cùng kịch bản thay đổi, bản đồ trách nhiệm, chủ sở hữu bất biến và luồng gọi. Có thể cần gộp lại một số lớp dựa trên trách nhiệm chung hoặc loại bỏ lớp chuyển tiếp.

### Bài 6 — Nhiều file thay đổi không luôn là Shotgun Surgery

Thay quy tắc hoàn thành khóa học khiến sửa policy, báo cáo, một màn hình và tài liệu. Một người đề xuất gom tất cả vào **CompletionGodService** để “mỗi yêu cầu chỉ sửa một file”.

**Câu hỏi:** Cách đếm file này thiếu điều gì?

**Gợi ý:** Mỗi file có thể cần thay đổi hợp lệ vì hiển thị, mô tả hoặc lưu dữ liệu khác nhau. Vấn đề chỉ xuất hiện nếu **cùng một quyết định nghiệp vụ bị định nghĩa lại nhiều lần**. Nên có một nguồn chính sách đúng, còn các kênh tiêu thụ kết quả và trình bày theo trách nhiệm của mình.

## 13. Mẫu ghi chú chẩn đoán Large Class

Trong code review, có thể sử dụng bảng ngắn sau trước khi đề xuất **Extract Class**:

| Trường | Ghi nhận cần có |
| --- | --- |
| **Triệu chứng** | Lớp nào lớn? Bao nhiêu method/field/phụ thuộc? Khó bảo trì ở đâu? |
| **Kịch bản thay đổi** | Yêu cầu cụ thể nào làm sửa lớp khó hoặc dễ gây lỗi? |
| **Bất biến và dữ liệu chung** | Những phương thức nào cùng phải giữ trạng thái hợp lệ? |
| **Nhóm trách nhiệm** | Mỗi nhóm có một lý do thay đổi, nguồn quyết định và chủ sở hữu nào? |
| **Bằng chứng** | Test, PR cũ, lịch sử bug, coupling/cohesion và call graph chỉ ra điều gì? |
| **Giả thuyết thay thế** | Lớp có thể dài vì một bài toán thống nhất hoặc thuật toán chặt chẽ không? |
| **Phương án** | Giữ nguyên, cải thiện method, tách dữ liệu + hành vi, hay tách I/O? |
| **Chi phí của phương án** | Bao nhiêu dependency, class, factory, getter, mock và lượt chuyển file được thêm? |
| **Bảo vệ hành vi** | Những test nào giữ bất biến, thứ tự I/O, lỗi và đồng thời quan trọng? |
| **Tiêu chí thành công** | Một yêu cầu cùng loại dễ sửa hơn; chính sách có nguồn rõ; không phát sinh vòng phụ thuộc hoặc trạng thái không hợp lệ. |

## Ghi nhớ

- **Large Class** là dấu hiệu cần đánh giá, không phải giới hạn số dòng bắt buộc. Một lớp lớn nhưng gắn kết có thể tốt hơn nhiều lớp nhỏ phụ thuộc lẫn nhau.
- **SRP nói về lý do thay đổi và quyền sở hữu trách nhiệm**, không phải yêu cầu một phương thức hoặc một thao tác cho mỗi class.
- **Giữ dữ liệu và hành vi bảo vệ cùng bất biến gần nhau** giúp chống sai lệch trạng thái; tách lớp chỉ để giảm LOC có thể phá ranh giới này.
- **Extract Class có giá trị khi tìm được khái niệm, dữ liệu và hợp đồng độc lập**. Tách phần điều phối/I/O khi chúng có lý do thay đổi khác với miền, nhưng không tách mọi helper thành class.
- **Chỉ số, lịch sử thay đổi, test và ngữ cảnh** hỗ trợ chẩn đoán. Đánh giá refactoring bằng chi phí sửa một yêu cầu thực tế và việc bảo toàn hành vi, không chỉ bằng class ngắn hơn.

Khi thấy một lớp dài, hãy hỏi: **“Những phương thức nào phải cùng tồn tại để bảo vệ một điều đúng của bài toán, và những phương thức nào nằm ở đây chỉ vì tiện?”**. Trả lời được câu này sẽ giúp chọn ranh giới đủ rõ, tránh cả một lớp ôm mọi việc lẫn sự chia vụn không cần thiết.
