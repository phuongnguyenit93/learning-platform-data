# Tránh loại bỏ kế thừa chỉ vì một lớp con không sử dụng mọi phương thức

## Mục tiêu bài học

Trong chương **Kế thừa không phù hợp (Inappropriate Inheritance)**, một dấu hiệu đáng điều tra là lớp con kế thừa một tập hành vi nhưng **không thể hoặc không nên thực hiện một phần hợp đồng của lớp cha**. Chẳng hạn, một lớp đại diện cho khóa học trực tiếp kế thừa method `downloadRecording()` dù loại khóa ấy không hỗ trợ bản ghi, rồi phải ném `NOT_SUPPORTED` khi được gọi. Nếu caller đã được hứa rằng mọi `Course` đều tải được bản ghi, thiết kế có thể vi phạm nguyên tắc thay thế.

Nhưng điều ngược lại **không đúng**: một lớp con **không gọi**, **không override**, hoặc **hiếm khi sử dụng** một phương thức thừa hưởng **không tự động chứng minh kế thừa sai**. Lớp con có thể kế thừa hành vi hoàn toàn hợp lệ cho những client khác sử dụng. Xóa quan hệ kế thừa chỉ vì nhìn thấy “method không dùng trong lớp con” có thể tạo code trùng, phá hợp đồng, làm tăng số tầng chuyển tiếp hoặc gây **Shotgun Surgery**.

Bài học này tập trung chính xác vào yêu cầu **“Tránh loại bỏ kế thừa chỉ vì một lớp con không sử dụng mọi phương thức”**, trong bối cảnh học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery. Chúng ta sẽ kiểm tra **ý nghĩa kiểu, khả năng thay thế, tiền/hậu điều kiện, caller thật, test và lịch sử thay đổi** trước khi chọn refactoring. Đích đến là quyết định dựa trên bằng chứng, không phải dựa trên phần trăm method được lớp con gọi.

Sau bài học, bạn có thể:

- Phân biệt **method thừa hưởng nhưng không được lớp con gọi**, **method không được override**, **method không có caller**, và **method không thể đáp ứng hợp đồng**.
- Giải thích nguyên tắc **Liskov Substitution Principle (LSP)** qua hành vi của caller, không chỉ qua cú pháp `extends`.
- Xác định khi nào base class vẫn có trách nhiệm hợp lệ dù một số lớp con không cần thay đổi hành vi mặc định.
- Nhận diện các tín hiệu nghiêm trọng hơn: `throw NOT_SUPPORTED`, tăng tiền điều kiện, làm yếu hậu điều kiện, vi phạm bất biến hoặc đổi tác dụng phụ.
- Chọn giữa **giữ kế thừa**, **tách capability interface**, **Push Down Method**, **Replace Inheritance with Delegation/Composition**, hoặc **thiết kế lại hệ phân loại**.
- Viết **contract test** chạy trên mọi subtype và test riêng cho năng lực tùy chọn, kể cả đường lỗi, điều kiện biên và tính tương thích.
- Lập một quyết định thiết kế có **bằng chứng, chi phí chuyển đổi và giới hạn chưa xác minh**.

## 1. Ngộ nhận phổ biến: “Không gọi phương thức cha thì kế thừa thừa”

Ví dụ một lớp cha cung cấp hai hành vi:

```ts
abstract class LearningResource {
  constructor(readonly title: string) {}

  displayTitle(): string {
    return this.title.trim();
  }

  abstract canOpenAt(nowUtcMs: number): boolean;
}

class RecordedLesson extends LearningResource {
  constructor(
    title: string,
    private readonly expiresAtUtcMs: number
  ) {
    super(title);
  }

  canOpenAt(nowUtcMs: number): boolean {
    return nowUtcMs < this.expiresAtUtcMs;
  }
}
```

Trong source code của `RecordedLesson`, không có lời gọi `this.displayTitle()` và cũng không có `override displayTitle()`. Vậy có nên bỏ `extends LearningResource` không?

**Không thể kết luận như vậy.** Một caller hợp lệ vẫn dùng:

```ts
function renderLearningResource(resource: LearningResource) {
  return {
    title: resource.displayTitle(),
    available: resource.canOpenAt(1_800_000_000_000)
  };
}
```

`RecordedLesson` vẫn cung cấp hai hành vi của hợp đồng: `displayTitle()` được kế thừa, `canOpenAt()` được triển khai riêng. Việc **lớp con không gọi** một method thừa hưởng **không liên quan trực tiếp** đến chuyện method đó có hữu ích cho client hay không.

### Phân biệt bốn câu rất khác nhau

| Quan sát | Nghĩa chính xác | Có đủ kết luận kế thừa sai? |
| --- | --- | --- |
| Lớp con không gọi `displayTitle()` | Implementation lớp con không dùng trực tiếp method | **Không** |
| Lớp con không override `displayTitle()` | Nó dùng implementation được kế thừa | **Không**; đây thường là mục đích kế thừa |
| Không tìm thấy caller trong repository | Có thể method chưa được dùng trong phạm vi tìm kiếm | **Chưa**; còn public API, reflection, plugin hoặc caller ngoài repo |
| Lớp con ném `NOT_SUPPORTED` khi client gọi method được base hứa hỗ trợ | Nó không đáp ứng năng lực mà kiểu cha công bố | **Tín hiệu mạnh** cần kiểm LSP và hợp đồng |

**Một subtype không có nghĩa vụ tự gọi tất cả method của superclass.** Nghĩa vụ quan trọng là **đáp ứng những điều client có quyền kỳ vọng khi làm việc qua kiểu cha**.

## 2. Kế thừa có hai mặt cần đánh giá riêng

Một quan hệ kế thừa có thể phục vụ:

1. **Tái sử dụng implementation**: lớp con dùng lại dữ liệu, thuật toán, kiểm tra hoặc template method của lớp cha.
2. **Thay thế theo hợp đồng kiểu**: một giá trị lớp con có thể được truyền vào nơi nhận lớp cha mà caller vẫn dùng đúng ý nghĩa được hứa.

Hai mục tiêu này có liên quan nhưng không đồng nhất.

Nếu chỉ để tái sử dụng một hàm nhỏ mà subtype không mang ý nghĩa của base class, composition hoặc hàm thuần có thể rõ hơn. Ngược lại, nếu hệ thống thật có **một khái niệm nghiệp vụ chung** với hợp đồng ổn định, giữ kế thừa có thể hợp lý **dù lớp con không sửa lại nhiều method**.

### Câu hỏi quan trọng trước tiên

- **Lớp con có thực sự là một biến thể của khái niệm lớp cha không?**
- **Mọi thao tác mà kiểu cha công bố có ý nghĩa đối với lớp con không?**
- **Implementation mặc định có giữ bất biến được hứa không?**
- **Caller đang sử dụng lớp con thông qua lớp cha như thế nào?**
- **Những phần khác biệt có đủ lý do cần override hoặc tách capability không?**

Đánh giá **hợp đồng hành vi** trước khi nhìn vào tỷ lệ code được dùng lại.

## 3. LSP nhìn từ phía người gọi

Nguyên tắc **Liskov Substitution Principle** có thể diễn đạt thực dụng:

> Nếu một caller làm việc đúng khi nhận đối tượng theo hợp đồng của lớp cha, việc thay bằng đối tượng lớp con phải tiếp tục đúng mà không buộc caller hiểu những ngoại lệ riêng của lớp con.

Điều này không yêu cầu mọi subtype tạo ra **kết quả giống hệt**; chúng được phép khác ở hành vi mà hợp đồng công bố là điểm biến thể. Ví dụ, các loại khóa học có thời điểm truy cập khác nhau. Nhưng các cam kết **chung** phải được bảo vệ.

### Những câu hỏi kiểm LSP

| Thành phần hợp đồng | Ví dụ ở khóa học | Tín hiệu vi phạm |
| --- | --- | --- |
| **Tiền điều kiện** | `decideAccess(context)` nhận thời điểm hợp lệ và trạng thái ghi danh đáng tin | Một subtype đột ngột đòi thêm một tham số bí mật hoặc trạng thái mà base không yêu cầu |
| **Hậu điều kiện** | Luôn trả `AccessDecision` hợp lệ | Subtype trả `null` hoặc code lỗi không nằm trong hợp đồng |
| **Bất biến** | ID khóa học ổn định, summary không chứa dữ liệu sai | Subtype thay ID sau khi khởi tạo |
| **Lỗi/exception** | Lỗi domain có ý nghĩa được mô tả | Subtype ném `NOT_SUPPORTED` cho một operation mà base hứa dùng được |
| **Tác dụng phụ** | `getSummary()` là phép đọc | Subtype âm thầm ghi DB hoặc trừ tiền |
| **Thứ tự/thời gian** | Quy tắc ranh giới thời gian đã được chốt | Subtype diễn giải giây thay cho mili giây |
| **Quyền truy cập** | Mọi loại tôn trọng ghi danh xác nhận | Một subtype bỏ qua điều kiện chung |
| **Tính thay thế** | Caller gọi API mà không cần `instanceof` | Caller phải phân nhánh mọi subtype trước mỗi lời gọi |

Không cần tạo class chỉ để làm đẹp sơ đồ. **Nếu hành vi có thể được thay thế**, đó mới là bằng chứng có ý nghĩa cho quan hệ kiểu.

## 4. Trục đánh giá: không sử dụng, không hỗ trợ, hay không cần sở hữu?

Ba tình huống rất dễ bị gộp nhầm:

### Tình huống A — Method được kế thừa hợp lệ nhưng lớp con không tự gọi

`RecordedLesson` không gọi `displayTitle()`, song catalog, API và UI có thể sử dụng. Không có vấn đề chỉ từ sự vắng mặt của lời gọi nội bộ.

### Tình huống B — Một subtype thực sự **không có năng lực** được lớp cha hứa

Ví dụ base `DownloadableCourse` công bố tải recording, nhưng một workshop không có recording buộc phải ném lỗi cho mọi lần gọi. Đây là dấu hiệu cần **thiết kế lại taxonomy/capability**, không phải xóa kế thừa chỉ vì method “ít dùng”.

### Tình huống C — Method được kế thừa nhưng không phù hợp trách nhiệm của base

Một `CourseOffering` có method `sendMarketingEmail()` chỉ vì class đầu tiên cần marketing, sau đó hàng chục subtype thừa hưởng nhưng không có liên quan. Ngay cả khi method **có thể chạy**, nó có thể phản ánh **đặt nhầm trách nhiệm** và cần xem xét Move Method hoặc tách service.

Bảng quyết định:

| Quan sát | Điều cần kiểm | Phương án có thể hợp lý |
| --- | --- | --- |
| Không gọi method cha trong code lớp con | Consumer có dùng qua base không? Method có nghĩa chung không? | **Giữ kế thừa** |
| Method cha mặc định đủ đúng | Cùng hợp đồng, invariant, kết quả không? | Giữ implementation chung, không override |
| Subtype luôn ném `UNSUPPORTED` | Base có hứa năng lực đó cho mọi subtype không? | Tách capability/sửa hierarchy |
| Method vốn thuộc subsystem khác | Ownership và lý do thay đổi của method? | Move Method/Extract Service |
| Subtype chỉ muốn một helper nhỏ | Có quan hệ “is-a” và hợp đồng không? | Composition/hàm thuần |
| Method public không có caller nội bộ | Có plugin/API ngoài repo hay gọi động không? | Chỉ xóa sau kiểm tương thích |
| Hai subtype phải sửa cùng phần code | Shared behavior có hợp đồng ổn định không? | Giữ shared implementation nếu thực sự chung |

## 5. Ví dụ xuyên suốt: các hình thức khóa học

Một nền tảng học trực tuyến có các loại khóa học:

- **RECORDED**: học qua nội dung ghi hình, quyền truy cập hết hạn tại một mốc thời gian.
- **LIVE**: tham gia trong một cửa sổ thời gian từ lúc bắt đầu đến lúc kết thúc.
- **MENTORED**: cần được người hướng dẫn phê duyệt mới mở quyền truy cập.

Những điều **chung**:

1. Mọi loại có ID, tiêu đề và loại hình thức giảng dạy.
2. Mọi loại có thể cung cấp một **summary công khai** nhất quán.
3. Mọi loại trả **một quyết định truy cập** theo một kiểu kết quả chung.
4. Học viên chưa xác nhận ghi danh **không được truy cập**.
5. Thời gian trong ví dụ dùng **mili giây UTC**, đầu vào đã được kiểm tra.
6. Quyết định về quyền phải dùng **dữ liệu đáng tin từ server**; code dưới đây không thay thế authorization production.

Những phần **khác nhau** là quy tắc thời gian và phê duyệt. Đây là ví dụ học thuật, không phải chính sách sản phẩm thật.

### 5.1. Hợp đồng kiểu dữ liệu

```ts
type DeliveryKind = "RECORDED" | "LIVE" | "MENTORED";

type CourseInfo = Readonly<{
  id: string;
  title: string;
  kind: DeliveryKind;
}>;

type AccessContext = Readonly<{
  enrollmentConfirmed: boolean;
  nowUtcMs: number;
}>;

type AccessDecision =
  | Readonly<{ allowed: true }>
  | Readonly<{
      allowed: false;
      reason:
        | "NOT_ENROLLED"
        | "EXPIRED"
        | "NOT_STARTED"
        | "ENDED"
        | "MENTOR_APPROVAL_REQUIRED";
    }>;
```

Đối với bài học, `CourseInfo` là dữ liệu công khai, còn `AccessDecision` buộc **kết quả từ chối có reason**. Nếu dữ liệu đến từ JSON hoặc DB, phải kiểm validation ở runtime: TypeScript không tự bảo đảm giá trị thực phù hợp union.

### 5.2. Lớp cha có trách nhiệm rõ

```ts
abstract class CourseOffering {
  protected constructor(private readonly info: CourseInfo) {}

  // Hành vi chung: mọi khóa học đều có thể tóm tắt.
  getSummary(): CourseInfo {
    return { ...this.info };
  }

  // Điểm biến thể hợp pháp: cách quyết định quyền khác nhau.
  abstract decideAccess(
    context: AccessContext
  ): AccessDecision;
}
```

`getSummary()` được cài một lần. Các lớp con **không cần gọi** và **không cần override** method này; client vẫn sử dụng qua `CourseOffering`. Đây chính là trường hợp **không nên loại bỏ kế thừa chỉ vì lớp con không dùng mọi method**.

### 5.3. Khóa học RECORDED

```ts
class RecordedCourse extends CourseOffering {
  constructor(
    info: CourseInfo,
    private readonly expiresAtUtcMs: number
  ) {
    super(info);
  }

  decideAccess(
    context: AccessContext
  ): AccessDecision {
    if (!context.enrollmentConfirmed) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    return context.nowUtcMs < this.expiresAtUtcMs
      ? { allowed: true }
      : { allowed: false, reason: "EXPIRED" };
  }
}
```

### 5.4. Khóa học LIVE

```ts
class LiveCourse extends CourseOffering {
  constructor(
    info: CourseInfo,
    private readonly startsAtUtcMs: number,
    private readonly endsAtUtcMs: number
  ) {
    super(info);
  }

  decideAccess(
    context: AccessContext
  ): AccessDecision {
    if (!context.enrollmentConfirmed) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }
    if (context.nowUtcMs < this.startsAtUtcMs) {
      return { allowed: false, reason: "NOT_STARTED" };
    }

    return context.nowUtcMs < this.endsAtUtcMs
      ? { allowed: true }
      : { allowed: false, reason: "ENDED" };
  }
}
```

### 5.5. Khóa học MENTORED

```ts
class MentoredCourse extends CourseOffering {
  constructor(
    info: CourseInfo,
    private readonly mentorApproved: boolean
  ) {
    super(info);
  }

  decideAccess(
    context: AccessContext
  ): AccessDecision {
    if (!context.enrollmentConfirmed) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    return this.mentorApproved
      ? { allowed: true }
      : {
          allowed: false,
          reason: "MENTOR_APPROVAL_REQUIRED"
        };
  }
}
```

Các lớp con **đều không gọi `getSummary()`**, nhưng **đều đáp ứng hợp đồng**. Lớp cha cung cấp hành vi chung thực; mỗi lớp con cung cấp điểm khác biệt có ý nghĩa.

Lưu ý: code ví dụ giả định `info.kind` khớp lớp con, timestamp hợp lệ và phê duyệt mentor là snapshot đã xác thực. Khi áp dụng thật, constructor/factory hoặc runtime validation phải bảo vệ các điều kiện này. Không nên biến refactoring cấu trúc thành thay đổi chính sách truy cập chưa được duyệt.

## 6. Client chứng minh giá trị của phương thức được kế thừa

Một function xử lý danh sách khóa học **không cần phân biệt class cụ thể**:

```ts
function buildCatalogCard(
  course: CourseOffering,
  context: AccessContext
) {
  const summary = course.getSummary();
  const access = course.decideAccess(context);

  return {
    courseId: summary.id,
    title: summary.title,
    deliveryKind: summary.kind,
    accessible: access.allowed
  };
}
```

Method `getSummary()` được **client của kiểu cha** gọi. Lớp con không hề nhắc tới nó trong source code, nhưng hành vi kế thừa mang lại khả năng dùng chung.

### Thử gọi với các subtype

```ts
const context: AccessContext = {
  enrollmentConfirmed: true,
  nowUtcMs: 1_800_000_000_000
};

const courses: CourseOffering[] = [
  new RecordedCourse(
    { id: "C-REC", title: "Algorithms", kind: "RECORDED" },
    context.nowUtcMs + 86_400_000
  ),
  new LiveCourse(
    { id: "C-LIVE", title: "System Design", kind: "LIVE" },
    context.nowUtcMs - 60_000,
    context.nowUtcMs + 60_000
  ),
  new MentoredCourse(
    { id: "C-MENTOR", title: "Mentoring", kind: "MENTORED" },
    true
  )
];

const cards = courses.map(
  course => buildCatalogCard(course, context)
);
```

**Không có nhánh `if (course instanceof RecordedCourse)` để gọi `getSummary()`.** Đó là bằng chứng rằng các subtype đang được dùng qua hợp đồng chung.

Nếu bỏ `extends CourseOffering` chỉ vì một số method “không được gọi từ lớp con”, ta có thể phải:

- Sao chép `getSummary()` vào từng class.
- Định nghĩa lại interface và tạo adapter cho từng loại.
- Thay factory/list/consumer đang nhận `CourseOffering`.
- Sửa contract test và có thể phá public API.

Những thay đổi đó chỉ hợp lý khi có **vấn đề hợp đồng khác**, không phải vì công cụ báo method không được lớp con gọi trực tiếp.

## 7. Một mối quan tâm còn tồn tại: logic chung bị lặp

Trong cả ba `decideAccess()`, ta lặp điều kiện:

```ts
if (!context.enrollmentConfirmed) {
  return { allowed: false, reason: "NOT_ENROLLED" };
}
```

Có thể cân nhắc:

- Giữ lặp nếu số biến thể ít và guard dễ thấy, nhưng test đảm bảo thống nhất.
- Tạo helper thuần túy cho guard chung.
- Đặt guard ở **một ranh giới được cưỡng chế** trước khi gọi policy theo loại.
- Dùng Template Method nếu thực sự có thuật toán chung ổn định và không tạo subclass phức tạp.

**Đừng vì một đoạn lặp mà vội chuyển toàn bộ rule thành class cha.** Nếu bỏ guard khỏi các implementation nhưng một caller vẫn gọi `decideAccess()` trực tiếp, có thể vô tình cho phép truy cập sai.

Đối với quyết định liên quan quyền, cần rõ **ai là điểm kiểm bắt buộc**. Có thể giữ guard trong base method final theo thiết kế ngôn ngữ hỗ trợ, hoặc đặt một API công khai không bị override tự do. TypeScript không có `final` method theo nghĩa cưỡng chế tuyệt đối tại runtime; bất biến kiểu và test vẫn cần thiết.

## 8. Một vi phạm thật: lớp cha hứa điều subclass không thể làm

Bây giờ thay đổi ví dụ. Giả sử lớp cha được khai báo:

```ts
abstract class DownloadableCourse {
  abstract getSummary(): CourseInfo;
  abstract decideAccess(context: AccessContext): AccessDecision;

  // Lớp cha đang hứa: mọi DownloadableCourse đều có
  // manifest bản ghi cho client tải về.
  abstract getRecordingManifest(): readonly string[];
}
```

Nhưng lớp học trực tiếp **không bao giờ có bản ghi** theo chính sách đã được xác nhận:

```ts
class WorkshopOnlyCourse extends DownloadableCourse {
  getSummary(): CourseInfo {
    return {
      id: "C-WS",
      title: "Live Workshop",
      kind: "LIVE"
    };
  }

  decideAccess(context: AccessContext): AccessDecision {
    return context.enrollmentConfirmed
      ? { allowed: true }
      : { allowed: false, reason: "NOT_ENROLLED" };
  }

  getRecordingManifest(): readonly string[] {
    throw new Error("NOT_SUPPORTED");
  }
}
```

Tại đây vấn đề không phải **WorkshopOnlyCourse không gọi method của cha**. Vấn đề là **caller có quyền gọi `getRecordingManifest()` trên mọi `DownloadableCourse` nhưng subtype từ chối năng lực ấy**.

### Caller bị phá hợp đồng

```ts
function showRecordingCount(course: DownloadableCourse): number {
  return course.getRecordingManifest().length;
}
```

Hàm này là caller hợp lệ nếu contract base thật sự bảo đảm có thể lấy manifest (mảng rỗng có thể có ý nghĩa “chưa có bản ghi”, nhưng vẫn là **một kết quả hợp lệ**, khác với “năng lực không hỗ trợ”).

`WorkshopOnlyCourse` ném `NOT_SUPPORTED` vô điều kiện, nên không thể thay thế `DownloadableCourse` theo lời hứa đó.

### Có phải mọi `NOT_SUPPORTED` đều vi phạm LSP?

Cần kiểm hợp đồng. Nếu base **đã công bố** `getRecordingManifest()` có thể báo `UNSUPPORTED` theo một capability check bắt buộc, caller có thể biết không phải mọi subtype hỗ trợ. Khi đó vấn đề có thể nằm ở **thiết kế API khó dùng** hơn là một vi phạm bất ngờ của hợp đồng đã định nghĩa.

Tuy nhiên, một method được đặt ở base nhưng đa số subtype chỉ ném `UNSUPPORTED` vẫn là dấu hiệu đáng xem lại: có thể năng lực thực sự chỉ áp dụng cho **một nhóm con**.

## 9. Phân biệt “không có dữ liệu” với “không hỗ trợ năng lực”

Một lỗi phân tích phổ biến là đồng nhất:

- **Không có bản ghi hiện tại**: `getRecordingManifest()` trả `[]` nhưng capability vẫn tồn tại, có thể sẽ có bản ghi sau.
- **Không hỗ trợ recording**: khóa học không có loại tài nguyên đó trong hợp đồng.
- **Không được phép xem recording**: có capability nhưng viewer không có quyền.
- **Nguồn dữ liệu recording bị lỗi**: capability có nhưng hệ thống không tải được dữ liệu.

Bốn tình huống có cách xử lý khác nhau. Không nên sửa `NOT_SUPPORTED` thành `[]` chỉ để “làm cho subtype thay thế được” nếu việc trả mảng rỗng **che đi khác biệt nghiệp vụ**.

| Tình huống | Có nên coi là cùng contract? | Hướng xử lý |
| --- | --- | --- |
| Có recording nhưng danh sách đang rỗng | Có, nếu contract trả danh sách | Trả `[]` |
| Loại khóa học không thể có recording | Có thể **không** cùng capability | Tách interface/kiểu năng lực |
| Người xem chưa được cấp quyền | Hợp đồng authorization riêng | Báo lỗi hoặc kết quả từ chối đúng nghĩa |
| Server recording timeout | Lỗi hạ tầng | Không trả `[]` giả như “không có” |

**Một chữ ký giống nhau không tự tạo nên khả năng thay thế.**

## 10. Kỹ thuật đúng khi năng lực chỉ có ở một số lớp: tách capability

Thay vì bắt mọi khóa học có `getRecordingManifest()`, có thể định nghĩa một năng lực riêng:

```ts
interface RecordingCatalog {
  listRecordingIds(): readonly string[];
}

function renderRecordingList(
  catalog: RecordingCatalog
): readonly string[] {
  return catalog.listRecordingIds();
}
```

Một lớp **có recording** triển khai năng lực đó; lớp khác không cần triển khai.

```ts
class RecordedMaterial implements RecordingCatalog {
  constructor(
    private readonly recordingIds: readonly string[]
  ) {}

  listRecordingIds(): readonly string[] {
    return [...this.recordingIds];
  }
}

class LiveWorkshopWithoutRecording {
  constructor(readonly sessionId: string) {}
  // Không khai báo RecordingCatalog khi không có năng lực.
}
```

Đây là ví dụ **tách capability độc lập**, không phải mã thay thế trực tiếp toàn bộ `CourseOffering` ở phần 5. Trong thiết kế thực, một đối tượng có thể vừa là `CourseOffering` vừa thực hiện `RecordingCatalog` nếu đúng nhu cầu và hợp đồng; cũng có thể dùng composition, ví dụ `CourseOffering` tham chiếu một `RecordingCatalog` được cấp khi hỗ trợ.

### Vì sao interface nhỏ có ích?

- Caller cần recording **phụ thuộc trực tiếp năng lực recording**, không phụ thuộc “mọi loại course”.
- Implementation không có recording không cần ném `NOT_SUPPORTED`.
- Test của capability có thể tập trung đúng các implementation cam kết hỗ trợ.
- Khi thêm phương thức liên quan recording, không buộc mọi subtype course thay đổi.

**Đừng tách mọi method thành một interface riêng theo phản xạ.** Nếu `getSummary()` thực sự chung cho mọi course, không có lý do xóa nó khỏi base. Sự tách năng lực cần được biện minh bởi **khả năng hỗ trợ và ranh giới thay đổi**, không phải số method được override.

## 11. Khi nào dùng composition thay inheritance?

Composition phù hợp hơn khi một class chỉ muốn **dùng lại thuật toán** của class khác nhưng **không phải một subtype của nó**.

Ví dụ không tốt:

```ts
class EmailNotifier {
  sendEmail(message: string): void {
    // Gửi email qua adapter, lược bớt.
  }
}

class CourseReportGenerator extends EmailNotifier {
  generateReport(): string {
    return "report";
  }
}
```

`CourseReportGenerator` không phải là **một email notifier** chỉ vì đôi khi cần gửi báo cáo. Nếu client nhận `EmailNotifier` mà truyền vào `CourseReportGenerator`, phân loại kiểu trở nên sai ý nghĩa. Đây là ứng viên **Replace Inheritance with Delegation/Composition**.

```ts
interface EmailPort {
  sendEmail(message: string): Promise<void>;
}

class CourseReportGenerator {
  constructor(private readonly email: EmailPort) {}

  generateReport(): string {
    return "report";
  }

  async emailReport(recipientMessage: string): Promise<void> {
    await this.email.sendEmail(recipientMessage);
  }
}
```

Điểm khác biệt: `CourseReportGenerator` **sử dụng** email, không cần **là** một email adapter. Đơn vị phụ trách email giữ ownership của I/O và lỗi tương ứng.

### Không áp dụng cho mọi subtype

`RecordedCourse` là một loại `CourseOffering` theo hợp đồng của ví dụ trước. Thay nó bằng một object chứa một `CourseOffering` chỉ vì nó không gọi `getSummary()` có thể làm code vòng vèo hơn mà không cải thiện thiết kế.

## 12. Một base class có nhiều method không nhất thiết xấu

Có thể base class cung cấp:

- ID và danh tính ổn định.
- Hợp đồng summary có ý nghĩa chung.
- Kiểm tra đầu vào dùng chung.
- Các phép toán đọc thuần túy phổ quát.
- Một Template Method bảo vệ trình tự bắt buộc.
- Các protected helper phục vụ một thuật toán chung thực sự.

Nếu phần lớn subtype **không override** những method này, đôi khi đó là **tín hiệu tốt**: implementation chung đang được tái sử dụng đúng cách.

### Ví dụ: Template Method có giá trị

```ts
abstract class ContentExporter {
  export(content: string): string {
    const normalized = content.trim();

    if (normalized.length === 0) {
      throw new Error("EMPTY_CONTENT");
    }

    return this.serialize(normalized);
  }

  protected abstract serialize(content: string): string;
}

class PlainTextExporter extends ContentExporter {
  protected serialize(content: string): string {
    return content;
  }
}

class UppercaseExporter extends ContentExporter {
  protected serialize(content: string): string {
    return content.toUpperCase();
  }
}
```

`PlainTextExporter` không tự gọi `export()`, song client vẫn gọi `export()` trên mọi exporter. Base bảo vệ **quy tắc không nhận nội dung rỗng**, các subclass chỉ định nghĩa bước biến đổi.

Kế thừa ở đây có ý nghĩa nếu **mỗi exporter thực sự đáp ứng hợp đồng chung**. Nếu một exporter cần chấp nhận chuỗi rỗng theo chính sách riêng, phải xem lại hợp đồng; không chỉ ghi đè `export()` và bỏ guard mà không thông báo.

## 13. Protected hook không override có thể hợp lệ

Một framework đôi khi có hook mặc định:

```ts
abstract class ImportJob {
  async run(): Promise<void> {
    await this.beforeRun();
    await this.execute();
    await this.afterRun();
  }

  protected async beforeRun(): Promise<void> {
    // Hook tùy chọn, mặc định không cần làm gì.
  }

  protected abstract execute(): Promise<void>;

  protected async afterRun(): Promise<void> {
    // Hook tùy chọn, mặc định không cần làm gì.
  }
}
```

Một subclass chỉ triển khai `execute()`, không override `beforeRun` hoặc `afterRun`, có thể **hoàn toàn đúng** nếu hợp đồng bảo đảm các hook là tùy chọn.

Nhưng nếu hầu hết subclass phải override `afterRun` để tránh mất dữ liệu, default no-op có thể che một bước bắt buộc. Lúc đó cần **sửa contract** (ví dụ abstract hook) hoặc chuyển workflow bắt buộc ra một nơi thống nhất.

**Số hook không được override là tín hiệu để hỏi về giá trị extension point**, không phải lý do tự động xóa inheritance.

## 14. Khi nào method không dùng là code smell ở chính lớp cha?

Hãy giả sử base `CourseOffering` dần có:

```ts
abstract class OverloadedCourseBase {
  abstract getSummary(): CourseInfo;

  sendMarketingEmail(): void {
    // Chiến dịch marketing.
  }

  syncPaymentGateway(): void {
    // Đồng bộ thanh toán.
  }

  exportAttendanceCsv(): string {
    return "";
  }

  updateSearchIndex(): void {
    // Lập chỉ mục.
  }
}
```

Vấn đề không còn là một subtype không sử dụng những method này, mà là **base class có quá nhiều lý do thay đổi**: marketing, thanh toán, báo cáo và tìm kiếm.

Dấu hiệu liên quan:

- **Large Class:** quá nhiều trách nhiệm trong một loại cơ sở.
- **Divergent Change:** đổi chính sách marketing và đổi payment đều khiến sửa cùng class.
- **Inappropriate Inheritance:** mọi subtype bị công bố những năng lực không nhất thiết thuộc loại ấy.
- **Feature Envy/Inappropriate Intimacy:** base phải biết chi tiết service khác.
- **Shotgun Surgery:** mỗi thay đổi constructor/base API kéo theo sửa nhiều subclass.

Đáp án có thể là **Extract Class/Service**, **Push Down Method** hoặc **tách interface năng lực**. Đừng suy ngược rằng cần xóa toàn bộ kế thừa nếu phần chung `getSummary()` vẫn hợp lý.

## 15. Phân biệt Push Down Method với Remove Inheritance

**Push Down Method** phù hợp khi một method **chỉ có ý nghĩa với một vài lớp con**.

Ví dụ một base `CourseOffering` có `exportAttendanceCsv()`, nhưng chỉ các khóa LIVE cần xuất điểm danh. Nếu contract chung **không hứa** mọi course xuất được điểm danh, có thể di chuyển method xuống `LiveCourse` hoặc một `AttendanceExporter`.

### Điều kiện trước khi chuyển

1. Method có phải public API của base đang được client khác sử dụng không?
2. Các subtype còn lại có bao giờ hỗ trợ nó theo ngữ cảnh khác không?
3. Nếu chuyển xuống lớp con, ai cần biết loại cụ thể để gọi method?
4. Có một **capability interface** hợp lý cho caller thay vì dùng `instanceof` ở mọi nơi không?
5. Method có thật sự thuộc class con hay thuộc một **service báo cáo**?
6. Việc chuyển làm thay đổi lỗi, dữ liệu lịch sử, serialization hoặc framework reflection không?

Nếu `exportAttendanceCsv` đang phục vụ nhiều subtype theo một hợp đồng thật, chuyển xuống một subtype chỉ vì repo hiện ít gọi có thể phá hành vi. **Push Down không phải giải pháp cho mọi unused method.**

## 16. Khi nào giữ inheritance và tách thêm capability?

Một cấu trúc có thể tồn tại đồng thời:

```ts
interface CourseCatalogItem {
  getSummary(): CourseInfo;
}

interface AccessDecider {
  decideAccess(context: AccessContext): AccessDecision;
}

interface AttendanceReportProvider {
  exportAttendance(): string;
}
```

Tùy mức độ phức tạp, một class có thể:

- **Kế thừa `CourseOffering`** để dùng implementation summary và định danh.
- **Triển khai `AttendanceReportProvider`** nếu thực sự có năng lực điểm danh.
- **Phụ thuộc `AccessDecider`** được inject hoặc dùng strategy nếu chính sách truy cập có vòng đời/version độc lập.

Không nhất thiết chuyển sang **nhiều lớp con cho mọi tổ hợp**. Kế thừa cho điểm chung, composition/capability cho biến thể trực giao thường rõ hơn hierarchy bùng nổ.

### Bẫy “nhiều interface = luôn tốt”

Nếu ba interface trên chỉ chứa một method mỗi cái, nhưng hệ thống chỉ có một loại course đơn giản và không có consumer tách biệt, việc tạo thêm nhiều lớp trừu tượng có thể thành **Premature Generalization**. Hãy xem ai sử dụng, ai sở hữu và thay đổi độc lập đến mức nào.

## 17. Inheritance và discriminated union: hai mô hình không phải đối thủ tuyệt đối

Trong TypeScript, một mô hình kiểu dữ liệu cũng có thể dùng **discriminated union**:

```ts
type CourseSpec =
  | Readonly<{
      kind: "RECORDED";
      id: string;
      title: string;
      expiresAtUtcMs: number;
    }>
  | Readonly<{
      kind: "LIVE";
      id: string;
      title: string;
      startsAtUtcMs: number;
      endsAtUtcMs: number;
    }>
  | Readonly<{
      kind: "MENTORED";
      id: string;
      title: string;
      mentorApproved: boolean;
    }>;
```

Một hàm `getSummary(spec)` có thể dùng các field chung, một hàm `decideAccess(spec, context)` có `switch` exhaustive theo `kind`. Đây là lựa chọn hợp lý nếu:

- Tập loại **đóng và được biết trước**.
- Logic tương đối nhỏ.
- Người dùng muốn **dữ liệu bất biến + hàm thuần túy**.
- Khi thêm **một operation mới** cho tất cả loại, việc thêm một hàm mới dễ hơn sửa nhiều class.

Kế thừa/Strategy có thể hợp lý nếu:

- Từng loại có logic khác nhau rõ và được sở hữu độc lập.
- Có **client dùng hợp đồng chung** ổn định.
- Việc thêm **loại mới** là hướng mở rộng chính.
- Base có hành vi chung đáng giữ, hoặc có template invariant cần bảo vệ.

**Đừng thay hierarchy đang hợp lệ bằng union chỉ vì subclass không dùng mọi method.** Cần xem hướng thay đổi thực và chi phí migration.

## 18. “is-a” là câu hỏi nghiệp vụ, không phải quan hệ tên gọi

Các câu “A là B” dễ đánh lừa:

- “Một `RecordedCourse` là một `CourseOffering`”: có thể đúng nếu cùng hợp đồng khóa học.
- “Một `PaymentReport` là một `PaymentGateway`”: không đúng chỉ vì nó dùng gateway.
- “Một `AdminUser` là một `User`”: cần kiểm khác biệt về quyền, danh tính và lifecycle.
- “Một `ReadOnlyRepository` là một `Repository`”: nếu base hứa `save/delete`, read-only subtype không đáp ứng.
- “Một `Square` là một `Rectangle`”: cần xem hợp đồng setter chiều rộng/chiều cao; trong mô hình mutable, việc buộc hai cạnh bằng nhau có thể vi phạm kỳ vọng của caller.

**Tên subtype không đủ bằng chứng.** Phải kiểm **những thao tác mà caller được phép thực hiện**.

### Ví dụ hình chữ nhật

```ts
interface MutableRectangle {
  setWidth(width: number): void;
  setHeight(height: number): void;
  getArea(): number;
}
```

Nếu caller được hứa có thể đặt `width = 2`, `height = 5` độc lập và kỳ vọng diện tích là `10`, một `Square` buộc hai cạnh luôn bằng nhau sẽ không thể thay thế dù về hình học “hình vuông là hình chữ nhật”.

Lỗi là **hợp đồng về mutation**, không phải Square không dùng một method nào đó. Nếu chỉ là các **hình bất biến có diện tích**, hai loại có thể cùng đáp ứng một interface `Shape.area()` hợp lệ.

## 19. Những rủi ro không thấy qua số lượng method

| Rủi ro | Biểu hiện | Cần kiểm tra |
| --- | --- | --- |
| **Không thay thế được** | Subtype ném `UNSUPPORTED` | Hợp đồng base, khả năng của subtype |
| **Tiền điều kiện mạnh hơn** | Base cho mọi số hợp lệ, subtype chỉ nhận một vùng hẹp chưa được công bố | Test đầu vào biên |
| **Hậu điều kiện yếu hơn** | Base hứa snapshot hoàn chỉnh, subtype trả thiếu trường | Contract test theo subtype |
| **Tác dụng phụ bất ngờ** | Method đọc ở subtype tự ghi DB | Boundary read/write, event |
| **Bất biến bị phá** | Subtype thay ID hoặc trạng thái không cho phép | State transition, persistence |
| **Khác thời gian/đơn vị** | Một subtype dùng seconds, một subtype dùng ms | Type/validation/test biên |
| **Lộ dữ liệu** | Subtype bỏ qua tenant/authorization | Security/integration test |
| **Coupling vào protected internals** | Subclass sửa nhiều protected field | Ownership, Encapsulate Field |
| **Fragile Base Class** | Sửa implementation cha khiến con thay hành vi ngoài ý muốn | Regression tests, template hooks |
| **Constructor gọi virtual method** | Hook con chạy trước khi subclass khởi tạo xong | Thứ tự khởi tạo và invariants |

**Nhiều vấn đề nghiêm trọng xuất hiện dù lớp con có override và “sử dụng” tất cả method của lớp cha.** Vì vậy, tần suất sử dụng chỉ là dấu hiệu phụ.

## 20. Một bẫy kỹ thuật: constructor gọi method có thể bị override

Trong JavaScript/TypeScript, method virtual có thể được dispatch khi constructor lớp cha đang chạy. Lúc đó field riêng của lớp con **chưa chắc đã được khởi tạo**.

```ts
abstract class BaseReport {
  constructor() {
    // Nguy hiểm: có thể gọi implementation của subclass
    // trước khi subclass hoàn tất khởi tạo.
    this.initializeReport();
  }

  protected abstract initializeReport(): void;
}

class CourseReport extends BaseReport {
  private readonly rows: string[] = [];

  protected initializeReport(): void {
    // rows có thể chưa được khởi tạo khi base constructor gọi.
    this.rows.push("header");
  }
}
```

Đây không phải vấn đề “method chưa dùng” mà là **hợp đồng vòng đời của kế thừa**. Có thể tránh bằng:

- Không gọi overridable hook từ constructor base.
- Dùng factory hoặc phương thức khởi tạo rõ ràng **sau** khi tạo object.
- Giữ phần khởi tạo chung trong constructor base bằng dữ liệu base sở hữu.
- Test trạng thái khởi tạo và đường lỗi.

Một hierarchy có vẻ gọn nhưng phụ thuộc vào những hook chạy sai thời điểm có thể không an toàn. **Bảo toàn lifecycle quan trọng hơn giảm số override.**

## 21. Framework inheritance: method chưa dùng vẫn có thể là hợp đồng

Nhiều framework cung cấp lớp cơ sở với lifecycle hooks hoặc API mở rộng:

- Controller base có method cho logging, validation, exception mapping.
- Test fixture có setup/teardown hooks.
- UI component base có render, cleanup, focus management.
- ORM entity base có identity hoặc lifecycle callbacks.
- Plugin base có API version và extension points.

Một subclass có thể chỉ cần override **một số hook**. Những method còn lại vẫn là một phần hợp đồng framework, được framework gọi hoặc được client dùng qua kiểu cha.

### Khi nào mới đáng điều tra?

- Subclass phải **override để ném `NOT_SUPPORTED`** ở một lifecycle stage đáng lẽ bắt buộc.
- Một hook gây side effect ngầm không phù hợp với mọi subtype.
- Base class công khai quá nhiều protected state khiến các subclass phụ thuộc nội bộ.
- Việc nâng cấp framework phá nhiều subclass vì contract base không ổn định.
- Base class buộc mọi plugin thực hiện năng lực không liên quan.

**Không được xóa extends chỉ vì source của subclass không chứa lời gọi trực tiếp tới lifecycle method.** Framework có thể gọi nó bằng reflection hoặc dispatch gián tiếp. Cần xem public/plugin contract và tài liệu thực tế.

## 22. Tìm bằng chứng: ai thực sự sử dụng hợp đồng cha?

Một quy trình kiểm tra tốt cần tìm:

1. **Call site theo base type:** các function nhận `CourseOffering`, collection `CourseOffering[]`, factory trả `CourseOffering`.
2. **Dynamic dispatch:** method gọi qua biến có type cha, interface hoặc framework.
3. **Public API:** class được export cho SDK, plugin hoặc consumer ngoài repo.
4. **Reflection/serialization:** mapping theo tên class hoặc method.
5. **Protected hooks:** base/framework gọi subclass hook gián tiếp.
6. **Quy tắc thay thế:** caller có cần kiểm `instanceof` trước những method cha không?
7. **Lịch sử thay đổi:** những lần đổi base có làm subtype sửa vì đúng hợp đồng hay chỉ vì implementation rò?
8. **Test hiện có:** test kết quả theo contract hay test mock method nội bộ?

### Không tìm thấy caller có nghĩa gì?

“Không tìm thấy caller trong phần code được phép xem” chỉ nói rằng **chưa có bằng chứng sử dụng ở phạm vi tìm kiếm đó**. Nó không chứng minh method vô dụng toàn hệ thống.

Nếu định xóa một method được export, cần xem versioning/deprecation và consumer ngoài repo. Nếu không có quyền truy cập những nguồn ấy, **ghi điều chưa xác minh**, không tự tuyên bố không ai sử dụng.

## 23. Một ma trận quyết định về kế thừa

| Kiểm tra | Kế thừa có thể giữ | Nên cân nhắc thay đổi |
| --- | --- | --- |
| **Khái niệm kiểu** | Subtype thật sự là biến thể của base | Chỉ dùng base để lấy helper |
| **Hợp đồng public** | Mọi operation có nghĩa với subtype | Một số operation luôn ném `UNSUPPORTED` |
| **Method không override** | Implementation cha đáp ứng hợp đồng | Implementation cha làm sai quy tắc riêng |
| **Method không gọi từ subclass** | Client khác dùng qua base | Không có người sử dụng *và* method không thuộc trách nhiệm base |
| **Bất biến** | Base/subtype cùng bảo vệ đúng | Subtype phá state hoặc tăng tiền điều kiện |
| **Lý do thay đổi** | Hành vi chung đổi cùng nhau | Base trộn nhiều nghiệp vụ độc lập |
| **Mức coupling** | Subtype phụ thuộc contract ổn định | Subtype sửa protected internals của base |
| **Test** | Contract tests đều đạt | Caller phải phân nhánh subtype |
| **Tương thích** | Public contract đang được dùng | Năng lực cần tái phân loại có kế hoạch migration |
| **Chi phí thiết kế** | Reuse rõ, ít indirection | Composition đơn giản hơn, ít kế thừa giả |

**Không nên tính điểm bằng số ô.** Một vi phạm nghiêm trọng về an ninh hoặc bất biến có thể quan trọng hơn nhiều dấu hiệu về phong cách.

## 24. Những kỹ thuật refactoring: chọn theo nguyên nhân

| Vấn đề xác nhận | Kỹ thuật có thể chọn | Cảnh báo |
| --- | --- | --- |
| Không có vấn đề hợp đồng; subclass chỉ không dùng method | **Giữ kế thừa** | Tránh refactor vô ích |
| Một method chỉ phù hợp vài subtype | **Push Down Method / Split Capability** | Không phá public contract |
| Subclass chỉ dùng helper nhưng không phải base về nghĩa | **Replace Inheritance with Delegation/Composition** | Đánh giá chi phí wrapper và lifecycle |
| Base có nhiều trách nhiệm | **Extract Class/Service** | Không tách phần cùng bất biến một cách máy móc |
| Subtype cần đổi thuật toán nhưng cùng contract | **Override/Strategy/Template Method** | Cần test hành vi và thứ tự |
| Một số method chỉ forwarding | **Remove Middle Man** khi vô giá trị | Facade hợp đồng có thể hợp lệ |
| Subtype vi phạm tiền/hậu điều kiện | **Sửa contract hoặc chia hierarchy** | Không che lỗi bằng fallback giả |
| Nhiều protected fields bị subclass sửa | **Encapsulate Field / Move Method** | Giữ invariant ở đúng owner |
| Tập variant nhỏ, hành vi đơn giản | **Discriminated union + pure function** | Không bắt buộc thay hierarchy hiện có |
| Hierarchy có nhiều trục độc lập | **Composition/capability** | Tránh class explosion và registry thừa |

Một refactoring tốt có thể **giữ lại một phần quan hệ kế thừa** và chỉ loại bỏ những năng lực sai chỗ. Không phải chọn “hoặc giữ toàn bộ, hoặc xóa toàn bộ”.

## 25. Test hợp đồng chung: bằng chứng tốt hơn số method được dùng

### 25.1. Kiểm tra hành vi chung

Với mô hình `CourseOffering`, mọi subtype phải cung cấp một summary nhất quán:

```ts
// Pseudocode theo phong cách Jest/Vitest.
function courseSummaryContract(
  createCourse: () => CourseOffering,
  expectedKind: DeliveryKind
) {
  test("summary luôn là dữ liệu hợp lệ", () => {
    const course = createCourse();
    const summary = course.getSummary();

    expect(summary.id.length).toBeGreaterThan(0);
    expect(summary.title.length).toBeGreaterThan(0);
    expect(summary.kind).toBe(expectedKind);
  });

  test("mỗi lần đọc trả cùng giá trị summary", () => {
    const course = createCourse();

    expect(course.getSummary()).toEqual(course.getSummary());
  });
}
```

Các test trên cần được áp dụng cho **mọi subtype được support**, không chỉ loại đầu tiên được thêm vào code. Nếu hợp đồng đòi summary không thay đổi theo thời gian, cần bổ sung test về snapshot/mutation ở runtime.

### 25.2. Kiểm tra tiền điều kiện chung

```ts
const notEnrolled: AccessContext = {
  enrollmentConfirmed: false,
  nowUtcMs: 1_800_000_000_000
};

for (const course of courses) {
  expect(course.decideAccess(notEnrolled)).toEqual({
    allowed: false,
    reason: "NOT_ENROLLED"
  });
}
```

Điểm cần chứng minh: **mọi subtype tôn trọng cùng một điều kiện**. Đây là chỗ test phát hiện khác biệt nguy hiểm mà bộ đếm method không thể cho thấy.

### 25.3. Kiểm riêng từng biến thể

| Subtype | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| RECORDED | `now = expiresAt - 1` | Cho phép |
| RECORDED | `now = expiresAt` | Từ chối `EXPIRED` |
| LIVE | `now = startsAt - 1` | `NOT_STARTED` |
| LIVE | `now = startsAt` | Cho phép |
| LIVE | `now = endsAt - 1` | Cho phép |
| LIVE | `now = endsAt` | `ENDED` |
| MENTORED | Chưa được duyệt | `MENTOR_APPROVAL_REQUIRED` |
| MENTORED | Đã được duyệt | Cho phép |
| Mọi loại | Chưa ghi danh | `NOT_ENROLLED` ưu tiên hơn điều kiện riêng |

Đây là các ca theo quy tắc **minh họa của bài**. Bất kỳ thay đổi nào về điều kiện biên phải được nghiệp vụ xác nhận trước khi sửa test.

## 26. Test khả năng thay thế và năng lực tùy chọn

### 26.1. Một caller qua base type

```ts
test("catalog dùng mọi subtype qua cùng base type", () => {
  const now = 1_800_000_000_000;
  const context: AccessContext = {
    enrollmentConfirmed: true,
    nowUtcMs: now
  };

  const input: CourseOffering[] = [
    new RecordedCourse(
      { id: "R", title: "Recorded", kind: "RECORDED" },
      now + 1_000
    ),
    new LiveCourse(
      { id: "L", title: "Live", kind: "LIVE" },
      now,
      now + 1_000
    ),
    new MentoredCourse(
      { id: "M", title: "Mentored", kind: "MENTORED" },
      true
    )
  ];

  const cards = input.map(
    course => buildCatalogCard(course, context)
  );

  expect(cards.map(card => card.courseId)).toEqual([
    "R", "L", "M"
  ]);
  expect(cards.every(card => card.accessible)).toBe(true);
});
```

Test này chứng minh **sự thay thế theo các hành vi được sử dụng** ở client minh họa, không chứng minh mọi đặc tính khác của hệ thống. Cần thêm test contract trên những operation còn lại nếu base có nhiều method hơn.

### 26.2. Contract test cho recording chỉ chạy trên năng lực recording

```ts
function recordingCatalogContract(
  createCatalog: () => RecordingCatalog
) {
  test("trả danh sách ID có thể đọc theo hợp đồng", () => {
    const catalog = createCatalog();
    const ids = catalog.listRecordingIds();

    expect(Array.isArray(ids)).toBe(true);
  });
}
```

**Không ép `LiveWorkshopWithoutRecording` chạy bộ test này** nếu nó chưa bao giờ cam kết hỗ trợ recording. Ngược lại, một class đã tuyên bố `implements RecordingCatalog` phải đáp ứng đúng contract chứ không ném `NOT_SUPPORTED` vô điều kiện.

### 26.3. Test những trường hợp không chỉ là method

- Constructor/khởi tạo các subtype ở cả trạng thái hợp lệ và không hợp lệ.
- Lỗi hạ tầng có được giữ riêng với “không hỗ trợ năng lực” không.
- Tính bất biến của summary và state theo hợp đồng.
- API/serializer/reflection có còn nhận diện lớp đúng sau refactoring không.
- Framework lifecycle hook có được gọi đúng thứ tự không.
- Quyền truy cập và tenant isolation có bị bỏ qua ở subtype mới không.
- Public client dùng base type có còn compile và chạy đúng không.
- Khi có dữ liệu lịch sử, subtype có đọc/ghi đúng schema và version không.

**Test code vừa đủ để chứng minh hợp đồng**, không chỉ đếm method public hay số dòng được dùng lại.

## 27. Co-change và chỉ số: tín hiệu, không phải phán quyết

Các chỉ số có thể hỗ trợ review:

| Tín hiệu | Điều có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Tỷ lệ inherited method không override | Base đang cung cấp behavior chung | Thường **không phải lỗi** |
| Tỷ lệ inherited method không gọi trong subclass | Implementation của subclass ít phụ thuộc base method | Không đo usage qua client/framework |
| Số method subtype ném `NOT_SUPPORTED` | Có năng lực sai taxonomy | Cần đọc contract và lý do ngoại lệ |
| Số lần caller phải `instanceof` subtype | Hợp đồng base có thể thiếu phù hợp | Có thể là lựa chọn dispatch có chủ đích |
| Số protected fields bị subclass thao tác | Coupling với nội bộ base | Framework có thể có protected API hợp lệ |
| Số lý do base thay đổi | Nguy cơ Large Class/Divergent Change | Cần xem trách nhiệm thật |
| Co-change giữa base và subclasses | Hợp đồng hoặc implementation đang lan truyền | Format/migration làm nhiễu |
| Số test/hotfix do subtype không thay thế được | Rủi ro nghiệp vụ thực | Cần xác minh nguyên nhân gốc |
| Số file sửa khi thêm subtype mới | Mức độ mở rộng và coupling | Một số switch exhaustive phải đổi có chủ đích |
| Depth của hierarchy | Nguy cơ logic bị phân tán qua nhiều lớp | Độ sâu không tự chứng minh lỗi |

**Không đặt ngưỡng** kiểu “subclass dùng dưới 50% method thì xóa `extends`”. Một subtype có thể thừa hưởng 20 method đúng hợp đồng và tự triển khai 1 điểm biến thể; đó là thiết kế tốt nếu behavior rõ và consumer thật sử dụng.

## 28. Chi phí bỏ inheritance có thể lớn hơn lợi ích

Nếu không có vi phạm hợp đồng, thay một hierarchy bằng nhiều class độc lập có thể gây:

- **Duplicate Code:** sao chép validation, summary, identity và các operation chung.
- **Shotgun Surgery:** một thay đổi hợp đồng phải sửa nhiều implementation không còn chung base.
- **Large Class hoặc Middle Man:** xuất hiện wrapper/delegation dài để tái tạo method đã kế thừa.
- **Bùng nổ factory:** thêm registry, adapter, type guard chỉ để thay khả năng dispatch trước đây.
- **Breaking API:** caller đang dùng `CourseOffering`, plugin hoặc framework không còn tương thích.
- **Thay đổi lifecycle:** khởi tạo object, serialization và hooks có hành vi khác.
- **Phân tán bất biến:** guard chung bị sao chép rồi lệch giữa các biến thể.

Đây không có nghĩa kế thừa luôn tốt. Nó nhấn mạnh **chi phí migration phải được đối chiếu với vấn đề thực cần giải quyết**. Không nên đổi kiến trúc lớn chỉ vì công cụ phát hiện “unused inherited member”.

## 29. Khi thật sự cần bỏ kế thừa, chuyển đổi ra sao?

Một lộ trình có kiểm soát:

1. **Viết hợp đồng hiện có** của lớp cha: method, tham số, lỗi, kết quả, side effect và vòng đời.
2. **Xác minh consumer**: code gọi qua base, API public, plugin, ORM, reflection và framework.
3. **Tách vấn đề**: subclass không dùng method khác với subclass không thể thực hiện method.
4. **Ghi trách nhiệm mục tiêu**: những behavior nào vẫn chung, capability nào chỉ ở một số subtype?
5. **Thêm contract tests** trước khi thay đổi quan hệ kiểu.
6. **Tạo interface/port hoặc composition phù hợp** mà không đổi tất cả API cùng lúc.
7. **Đưa từng caller sang contract mới**; giữ adapter tương thích nếu cần.
8. **Di chuyển method/field** theo ownership, không sao chép logic bừa bãi.
9. **Kiểm serialization, persistence, lifecycle, side effect và security** trong môi trường tương ứng.
10. **Loại bỏ inheritance** chỉ khi có bằng chứng không còn consumer hợp lệ phụ thuộc quan hệ cũ.
11. **Đánh giá lại**: ít ngoại lệ, giảm coupling, không tăng duplicate code hoặc indirection quá mức.
12. **Ghi rõ breaking change** và quy trình version/deprecation nếu cần.

Một refactoring từ inheritance sang composition có thể tạo một shim:

```ts
class CourseFacade {
  constructor(
    private readonly info: CourseInfo,
    private readonly access: {
      decideAccess(
        context: AccessContext
      ): AccessDecision;
    }
  ) {}

  getSummary(): CourseInfo {
    return { ...this.info };
  }

  decideAccess(context: AccessContext): AccessDecision {
    return this.access.decideAccess(context);
  }
}
```

**Đây chỉ là một dạng minh họa**. Nếu wrapper tồn tại chỉ để chuyển tiếp và không phục vụ compatibility/capability/ownership, ta có thể tạo **Middle Man** mới. Không nên coi mọi lần xóa `extends` đều buộc tạo facade.

## 30. Tình huống biên: subclass không dùng method vì không cần gọi, nhưng client vẫn cần

Một `ReadonlyCourseCard` có thể lấy dữ liệu từ `CourseOffering.getSummary()`. Lớp con `LiveCourse` không cần gọi `getSummary()` để đánh giá quyền, nhưng phần **catalog** vẫn cần summary.

Nếu refactoring bỏ method khỏi base:

```ts
// Trước: một contract chung cho catalog.
function renderCatalog(course: CourseOffering) {
  return course.getSummary();
}
```

sau đó caller phải phân nhánh:

```ts
// Ví dụ anti-pattern: caller phải biết từng loại.
function renderCatalogAfterBadChange(course: unknown) {
  if (course instanceof RecordedCourse) {
    return course.getSummary();
  }
  if (course instanceof LiveCourse) {
    return course.getSummary();
  }
  // Còn những loại khác?
  throw new Error("UNKNOWN_COURSE_TYPE");
}
```

Việc bỏ kế thừa đã **tăng kiến thức về subtype ở client**. Có thể dễ sửa bằng một interface chung `SummarizableCourse`, nhưng nếu base ban đầu đã đáp ứng tốt hợp đồng này thì thay đổi đó chưa mang lại lợi ích rõ.

**Kế thừa không dùng trực tiếp trong lớp con vẫn có thể là thành phần quan trọng của kiến trúc.**

## 31. Khi nào mới nên thay inherited method bằng method riêng?

Nếu lớp cha có method `calculateFee()` với công thức mặc định, nhưng một subtype thay hoàn toàn chính sách:

- Nếu base contract công bố “trả phí đã tính theo chính sách của từng khóa”, override có thể là điểm đa hình hợp lệ.
- Nếu base contract công bố “phí cố định theo số buổi”, subtype trả phí theo doanh thu và tạo side effect, cần xem hợp đồng có bị thay đổi ngoài dự kiến.
- Nếu mỗi loại có policy version/nguồn riêng, có thể dùng **FeePolicy** được inject thay vì kế thừa nhiều lớp cho mỗi tổ hợp.
- Nếu một loại **không có học phí**, có thể trả **0 theo hợp đồng** nếu đó thực sự là giá trị hợp lệ; không tự ném `NOT_SUPPORTED` trừ khi hợp đồng đã nói rõ.

**Không override chỉ để đánh dấu method là “được dùng”**:

```ts
class RedundantLiveCourse extends LiveCourse {
  // Ví dụ minh họa: override chỉ để gọi lại cha không thêm ý nghĩa.
  override getSummary(): CourseInfo {
    return super.getSummary();
  }
}
```

Đoạn override này không giải quyết code smell; nó chỉ tăng điểm phải sửa khi method cha thay đổi và có thể tạo nhiễu khi đọc code. Chỉ override khi có **khác biệt hành vi hợp lệ hoặc extension point có ý nghĩa**.

## 32. Checklist trước khi quyết định

- [ ] Đã xác định **method không được gọi từ subclass** hay **method không thể đáp ứng hợp đồng**?
- [ ] Đã viết **hợp đồng kiểu cha** dưới góc nhìn của caller?
- [ ] Đã kiểm tất cả subtype hiện tại và các trường hợp biên?
- [ ] Đã tìm nơi dùng qua base type, interface, factory và framework?
- [ ] Đã xem public API/consumer ngoài repository khi có liên quan?
- [ ] Đã kiểm tiền điều kiện, hậu điều kiện, invariant, lỗi, side effect và dữ liệu lịch sử?
- [ ] Đã phân biệt năng lực tùy chọn với tình huống dữ liệu hiện thời rỗng?
- [ ] Đã xem lý do thay đổi của method ở base có thuộc trách nhiệm chung không?
- [ ] Đã cân nhắc giữ kế thừa như một phương án hợp lệ?
- [ ] Đã đánh giá composition, capability interface hoặc Push Down Method **chỉ khi có nguyên nhân**?
- [ ] Đã lập test chung cho behavior được hứa và test riêng cho capability tùy chọn?
- [ ] Đã ghi rủi ro compatibility, serialization, lifecycle và framework?
- [ ] Đã xác nhận phương án mới không làm tăng Duplicate Code, Middle Man hoặc Shotgun Surgery?
- [ ] Đã ghi những điều chưa xác minh, không kết luận từ tỷ lệ method?

## 33. Quy trình ra quyết định dựa trên hợp đồng

```mermaid
flowchart TD
    A["Thấy subclass không gọi nhiều method của base"] --> B["Phân biệt unused, unoverridden, unsupported"]
    B --> C["Đọc hợp đồng base theo caller và domain"]
    C --> D{"Subtype đáp ứng mọi hành vi base đã hứa?"}
    D -- "Có" --> E["Kế thừa có giá trị và đúng trách nhiệm?"]
    E -- "Có" --> F["Giữ kế thừa; không refactor vì tỷ lệ method"]
    E -- "Không" --> G["Xem lại ownership, composition hoặc Move Method"]
    D -- "Không" --> H["Xác định capability/bất biến bị vi phạm"]
    H --> I["Tách capability, sửa hierarchy hoặc adapter"]
    G --> J["Contract tests + migration có kiểm soát"]
    I --> J
    F --> K["Ghi quyết định và bằng chứng"]
    J --> K
```

### Mẫu ghi chú trong pull request

```text
Hierarchy đang xem:
  Base: [...]
  Subtype: [...]

Quan sát:
  [Method không gọi / không override / không có caller / NOT_SUPPORTED]

Hợp đồng base:
  [Precondition, postcondition, lỗi, invariant, side effect]

Cách subtype đáp ứng:
  [Thực hiện đúng / sai điều kiện / chỉ hỗ trợ một phần]

Consumer:
  [Base typed call sites, plugin, framework, public API]

Đánh giá trách nhiệm:
  [Method chung thật hay năng lực chỉ của một số subtype?]

Quyết định:
  [Giữ extends / Push Down / split capability / composition]

Phương án không chọn và lý do:
  [...]

Test:
  [Shared contract, variant boundaries, integration, compatibility]

Rủi ro:
  [Breaking change, data lifecycle, exception, security, schema]

Điều chưa xác minh:
  [...]
```

## 34. Bài tập thực hành: thư viện nội dung học tập

Một hệ thống có ba loại tài nguyên:

- `TextLesson`: văn bản.
- `VideoLesson`: video có thể có phụ đề.
- `LiveExercise`: bài tập đồng bộ, không có file video tải xuống theo chính sách giả định.

Thiết kế hiện tại:

```ts
abstract class LearningItem {
  constructor(readonly id: string, readonly title: string) {}

  getDisplayName(): string {
    return this.title;
  }

  abstract getEstimatedMinutes(): number;

  abstract downloadVideo(): Promise<Uint8Array>;
}

class TextLesson extends LearningItem {
  getEstimatedMinutes(): number {
    return 8;
  }

  async downloadVideo(): Promise<Uint8Array> {
    throw new Error("NOT_SUPPORTED");
  }
}

class VideoLesson extends LearningItem {
  getEstimatedMinutes(): number {
    return 20;
  }

  async downloadVideo(): Promise<Uint8Array> {
    return new Uint8Array();
  }
}

class LiveExercise extends LearningItem {
  getEstimatedMinutes(): number {
    return 45;
  }

  async downloadVideo(): Promise<Uint8Array> {
    throw new Error("NOT_SUPPORTED");
  }
}
```

Giả định `downloadVideo()` hứa **một nội dung video có thể tải** khi được gọi thành công. Trong ví dụ `VideoLesson` trả `Uint8Array` rỗng chỉ để minh họa type; trong hệ thống thật, có thể cần streaming, quyền truy cập, lỗi mạng và kiểm soát phiên bản tài nguyên.

### Câu hỏi

1. `TextLesson` không gọi `getDisplayName()` từ bên trong class. Đây có tự động là Inappropriate Inheritance không?
2. Method nào ở base thể hiện **năng lực không phù hợp với tất cả subtype**?
3. `TextLesson.downloadVideo()` ném `NOT_SUPPORTED` có phải vấn đề cú pháp hay vấn đề hợp đồng?
4. Nếu một client chỉ cần `getDisplayName` và `getEstimatedMinutes`, có thể dùng mọi subtype an toàn không?
5. Hãy thiết kế **một interface chung** cho thông tin học tập và **một interface riêng** cho năng lực download video.
6. Có cần xóa hoàn toàn quan hệ kế thừa `LearningItem` không? Nêu điều kiện.
7. Nếu `LiveExercise` sau này có video ghi lại, có nên thêm capability cho loại này không? Cần kiểm những điều gì?
8. Nếu `TextLesson` có một liên kết video minh họa nhưng không có video bài giảng, việc triển khai `downloadVideo()` có cùng nghĩa không?
9. Viết bộ contract test cho tên hiển thị và thời lượng; viết bộ test riêng cho download capability.
10. Nếu API cũ cho phép mọi `LearningItem` gọi `downloadVideo()`, migration có thể gây breaking change như thế nào?
11. Nếu bỏ kế thừa khiến `getDisplayName()` bị copy vào ba class, có cải thiện thiết kế thật không?
12. Một subtype ném lỗi khi `getEstimatedMinutes()` vì “không thể ước lượng” có phù hợp contract không? Cần mô tả lại kết quả ra sao?
13. Nêu một dấu hiệu liên quan **Large Class** có thể xảy ra nếu mọi chức năng (payment, notification, attendance, reporting) được thêm vào `LearningItem`.
14. Viết quyết định có điều kiện: giữ, tách hoặc bỏ kế thừa dựa trên **ngữ nghĩa và khả năng thay thế**.

### Gợi ý đối chiếu

- Không gọi `getDisplayName()` **không phải lý do bỏ kế thừa**. Nó là hành vi chung hợp lệ để caller sử dụng.
- `downloadVideo()` là năng lực **không áp dụng** cho `TextLesson` và `LiveExercise` theo giả định. Đây là ứng viên tách capability.
- `getEstimatedMinutes()` có thể thuộc contract chung nếu mọi loại có khái niệm thời lượng ước tính; nếu không, cần làm rõ liệu trả nullable/unknown có ý nghĩa hay dùng operation khác.
- Có thể giữ `LearningItem` cho **ID, tiêu đề và thời lượng**, đồng thời tạo `DownloadableVideo` cho những tài nguyên có quyền tải thực sự.
- Khi một loại mới hỗ trợ video, nó có thể triển khai capability, không cần tạo hierarchy sâu theo mọi tổ hợp.
- Không coi chuỗi video minh họa bất kỳ là tương đương “video bài giảng” khi hợp đồng phân biệt hai loại tài nguyên.
- Việc thay public API phải xem consumer và chính sách deprecation/version.
- Test chung nên xác nhận ID/tiêu đề/thời lượng hợp lệ trên mọi subtype; test download chỉ áp dụng subtype **cam kết** hỗ trợ, kèm lỗi quyền và dữ liệu khi có yêu cầu.
- Phương án hợp lý có thể là **giữ phần kế thừa đúng** và **di chuyển riêng download capability**, không xóa mọi `extends`.
- Nếu không có bằng chứng nào cho thấy inheritance đang gây lỗi hay chi phí bảo trì, giữ nguyên và ghi nhận điều cần theo dõi cũng là một quyết định hợp lệ.

## 35. Một ví dụ quyết định ngược lại: vẫn nên giữ kế thừa

Giả sử ta nhận báo cáo:

> “`LiveCourse` không gọi `getSummary()` của `CourseOffering`; hãy bỏ extends để làm code gọn.”

Sau khi kiểm:

- `getSummary()` **được catalog và API sử dụng** qua `CourseOffering`.
- Mọi subtype đều trả summary với ý nghĩa thống nhất.
- `decideAccess` có quy tắc riêng nhưng cùng kiểu kết quả.
- Contract tests chạy trên ba subtype đều đạt.
- Không có `UNSUPPORTED` trong những hành vi base hứa.
- Kế thừa không gây vòng phụ thuộc hoặc rò protected state theo phần code được kiểm.
- Một phương án composition thử nghiệm tạo nhiều method forwarding nhưng không giảm rủi ro.

Quyết định có cơ sở là **giữ kế thừa**, vì:

1. Nó thể hiện một khái niệm chung có nghĩa.
2. Nó cung cấp implementation chung mà client thực sự dùng.
3. Nó tạo một hợp đồng cho những biến thể thay thế được nhau.
4. Việc xóa không xử lý vấn đề nào đã chứng minh, mà tăng chi phí thay đổi.

**Không refactor cũng có thể là kết quả đúng của một cuộc chẩn đoán code smell.**

## 36. Ghi nhớ

**Không nên loại bỏ kế thừa chỉ vì một lớp con không sử dụng mọi phương thức của lớp cha.** Một method thừa hưởng có thể không bao giờ xuất hiện trong implementation lớp con nhưng vẫn được **consumer, framework hoặc contract chung** sử dụng hợp lệ.

Cần phân biệt rõ:

- **Không gọi hoặc không override method:** chưa phải code smell.
- **Không có caller được tìm thấy:** cần xác minh phạm vi tìm kiếm và tương thích.
- **Không thể đáp ứng method mà base hứa hỗ trợ:** dấu hiệu mạnh về thiết kế subtype/capability.
- **Method không thuộc trách nhiệm chung của base:** cần xem Push Down, Extract Service hoặc tách interface.
- **Subclass chỉ muốn tái sử dụng helper, không mang nghĩa của base:** cân nhắc composition.

Trước khi đổi hierarchy, hãy hỏi:

1. **Subtype có thể thay thế base trong các hành vi mà client được hứa không?**
2. **Phần chung có thực sự thuộc cùng khái niệm và được dùng qua hợp đồng chung không?**
3. **Có bất biến, lỗi, precondition/postcondition hoặc tác dụng phụ bị vi phạm không?**
4. **Việc bỏ kế thừa giải quyết một vấn đề đã xác minh hay chỉ thay cách tổ chức code?**
5. **Test, consumer và lịch sử thay đổi có ủng hộ quyết định không?**

Đích đến không phải là **lớp con phải dùng 100% method**, hay **mọi quan hệ `extends` đều phải bị loại bỏ**. Đích đến là **những subtype đáp ứng hợp đồng có nghĩa, những năng lực tùy chọn được đặt đúng ranh giới và những refactoring được chọn theo bằng chứng về tính đúng đắn, trách nhiệm và khả năng bảo trì**.
