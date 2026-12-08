# Đánh giá khi thêm phương thức chuyển tiếp tạo ra Middle Man

## Mục tiêu bài học

Trong chương **Chuỗi lời gọi (Message Chains)**, một dấu hiệu thiết kế thường gặp là đoạn mã phải đi qua nhiều đối tượng để lấy một giá trị hoặc yêu cầu một hành vi:

```ts
const nextStartUtcMs = enrollment
  .getCourse()
  .getSchedule()
  .findNextSession(nowUtcMs)
  ?.startsAtUtcMs;
```

Một cách refactoring quen thuộc là **Hide Delegate**: tạo phương thức trên đối tượng gần caller để che bớt chuỗi điều hướng. Nhưng nếu cứ thêm một phương thức chuyển tiếp cho mỗi getter ở đầu bên kia, đối tượng đó có thể trở thành **Middle Man** — lớp trung gian gần như chỉ gọi tiếp sang đối tượng khác, không mang trách nhiệm rõ ràng.

Bài học **“Đánh giá khi thêm phương thức chuyển tiếp tạo ra Middle Man”** giúp bạn lựa chọn điểm cân bằng: **không để client biết quá nhiều cấu trúc nội bộ**, nhưng cũng **không dựng hàng loạt phương thức ủy quyền không có giá trị**. Trong chương trình học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, ta sử dụng ngữ cảnh, test, bằng chứng thay đổi và chỉ số để quyết định refactoring phù hợp thay vì áp dụng quy tắc hình thức.

Sau bài học, bạn có thể:

- Giải thích **Message Chains**, **Hide Delegate**, **Middle Man** và sự khác nhau giữa *đi qua cấu trúc* với *gọi một hành vi có nghĩa*.
- Nhận biết khi nào chuỗi lời gọi gây phụ thuộc vào cấu trúc nội bộ, và khi nào việc điều hướng dữ liệu là hợp lệ.
- Phân biệt **phương thức chuyển tiếp có bảo vệ hợp đồng** với **phương thức chỉ sao chép signature và trả lại kết quả**.
- Đánh giá **quyền sở hữu dữ liệu, số caller, lịch sử co-change, các trường hợp optional và chi phí sửa đổi** trước khi thêm delegate.
- Chọn giữa **Hide Delegate có chủ đích**, **Remove Middle Man**, **Move Method**, **Extract Function**, **projection/DTO**, **query service** hoặc **giữ nguyên đường truy cập**.
- Thiết kế bài kiểm thử bảo vệ thứ tự, lỗi, quyền truy cập, thời điểm và sự nhất quán khi giảm các chuỗi getter.
- Tránh “chữa” một smell bằng cách tạo **Large Class, Feature Envy, Shotgun Surgery hoặc Premature Generalization** mới.

## 1. Message Chains là gì?

**Message Chain** xảy ra khi một caller liên tiếp yêu cầu đối tượng A cung cấp B, dùng B để lấy C, rồi tiếp tục dùng C để tìm D trước khi làm được việc của mình.

Ví dụ ở nền tảng quản lý khóa học:

```ts
const session = enrollment
  .getCourse()
  .getSchedule()
  .findNextSession(nowUtcMs);

const startsAtUtcMs = session?.startsAtUtcMs ?? null;
```

Để hiểu một dòng code, người đọc phải biết:

1. `Enrollment` liên kết với `Course` như thế nào.
2. `Course` giữ `Schedule` ở đâu.
3. `Schedule` tìm phiên học tiếp theo theo tiêu chí nào.
4. `Session` chứa thời điểm nào và có thể không tồn tại hay không.

Nếu đổi cấu trúc `Course → Schedule → Session` thành `Course → CalendarService → Session`, nhiều caller có thể phải sửa dù hợp đồng “xem giờ học sắp tới” **không thay đổi**.

**Dấu hiệu đáng chú ý là caller phụ thuộc vào đường đi nội bộ**, chứ không chỉ dấu chấm `.` xuất hiện nhiều lần.

### Có phải chuỗi dài nào cũng là smell?

Không. Ví dụ:

```ts
const provinceCode = shippingAddress.province.code;
```

Nếu `shippingAddress` là **DTO bất biến có schema công khai ổn định**, việc đọc cấu trúc lồng nhau có thể đúng mục đích. Ngược lại, một domain service đi sâu vào object khác rồi sửa tập dữ liệu nội bộ của nó có thể đáng ngại dù chỉ có hai bước.

Một số câu hỏi chẩn đoán:

- Các đối tượng ở giữa là **đối tượng miền nghiệp vụ với quyền sở hữu riêng** hay chỉ là **cấu trúc dữ liệu theo schema**?
- Caller cần **giá trị ở đích** hay đang cố thực hiện **một hành vi nghiệp vụ**?
- Nếu một lớp trung gian đổi cách lưu dữ liệu nhưng **hành vi bên ngoài giữ nguyên**, caller có phải sửa không?
- Caller có tự đưa ra quyết định đáng lẽ thuộc đối tượng ở cuối chuỗi không?
- Có lặp cùng đường điều hướng ở nhiều nơi không?

## 2. Hide Delegate giải quyết điều gì?

**Hide Delegate** là cách đưa lời gọi đến một đối tượng trung gian vào một API dễ hiểu hơn trên đối tượng gần caller.

Từ:

```ts
const city = order.getCustomer()
  .getShippingProfile()
  .getAddress()
  .getCity();
```

đến:

```ts
const city = order.getShippingCity();
```

Ở mặt tích cực, caller không còn biết `Customer → ShippingProfile → Address`. Nếu cấu trúc phía trong đổi, có thể chỉ cần cập nhật implementation của `getShippingCity`.

Nhưng từ ví dụ trên **chưa thể khẳng định** phương thức mới là thiết kế tốt. Phải hỏi:

- `Order` có thật sự **sở hữu khái niệm “shipping city”** không?
- Thành phố giao hàng phải là **snapshot địa chỉ lúc đặt đơn** hay địa chỉ hiện tại của customer? Việc chuyển lời gọi có che một sai khác nghiệp vụ không?
- Có nhiều caller dùng kết quả này hay chỉ một mapper?
- Thêm một method có giảm được thay đổi lan truyền không, hay chỉ tăng số nơi phải xem?
- Mỗi lần cần thêm một field hiển thị, ta lại thêm một getter vào `Order`?

**Hide Delegate là một kỹ thuật**, không phải nguyên tắc phải áp dụng cho mọi chuỗi.

## 3. Middle Man là gì?

**Middle Man** xuất hiện khi một lớp hoặc object dành phần lớn công việc để **chuyển tiếp lời gọi** sang object khác mà không tạo ra giá trị rõ về hợp đồng, chính sách hoặc trách nhiệm.

Ví dụ:

```ts
class Enrollment {
  constructor(private readonly course: Course) {}

  getNextSessionStart(nowUtcMs: number): number | null {
    return this.course.getNextSessionStart(nowUtcMs);
  }

  getNextSessionEnd(nowUtcMs: number): number | null {
    return this.course.getNextSessionEnd(nowUtcMs);
  }

  getNextSessionRoom(nowUtcMs: number): string | null {
    return this.course.getNextSessionRoom(nowUtcMs);
  }

  getNextSessionId(nowUtcMs: number): string | null {
    return this.course.getNextSessionId(nowUtcMs);
  }
}
```

Các method chỉ thay **đường dẫn để gọi**. Nếu `Enrollment` không sở hữu lịch học, không có quy tắc riêng cho enrollment và các method đều chuyển tiếp sang `Course`, class bắt đầu đóng vai trò một **bộ điều hướng giả**.

Tuy vậy, một facade hoặc adapter cũng có thể chuyển tiếp nhiều lời gọi mà vẫn **rất có giá trị**, vì nó bảo vệ API ổn định, chuyển đổi giao thức, chuẩn hóa lỗi, kiểm quyền, hoặc tạo ranh giới giữa các module. Vì thế:

> **Không dùng tỷ lệ một dòng `return delegate...` làm bằng chứng duy nhất để xóa một Middle Man.**

Hãy xác định **vai trò hợp đồng** của lớp đó.

### Các kiểu “chuyển tiếp” khác nhau

| Loại method | Ví dụ | Nhận định |
| --- | --- | --- |
| Chuyển tiếp kỹ thuật thuần túy | `getTitle() { return delegate.getTitle(); }` | Ứng viên Middle Man nếu không có lý do hợp đồng |
| Cổng API ổn định | `getAccountBalance()` che nhiều phiên bản adapter | Có thể hợp lệ |
| Bảo vệ quyền | `getAuthorizedSessionInfo(viewer)` kiểm quyền trước khi trả | Có trách nhiệm thật; phải test |
| Chuyển đổi ngôn ngữ dữ liệu | `toDomainError(vendorError)` | Adapter hợp lệ nếu ranh giới rõ |
| Hành vi nghiệp vụ | `canEnrollAt(now)` kiểm chính sách đúng owner | Không chỉ là chuyển tiếp |
| DTO projection | `getUpcomingSessionCard()` trả snapshot phục vụ use case | Có thể phù hợp nếu thuộc đúng tầng |
| “God facade” | 40 getter cho mọi field của mọi object | Đáng điều tra vì phình API và làm mờ ownership |

## 4. Hai smell có thể kéo nhau thành vòng luẩn quẩn

Một chu kỳ refactoring dễ gặp:

1. Caller có chuỗi `a.getB().getC().getD()`.
2. Ta thêm `a.getD()` để che đường đi.
3. Nhu cầu khác cần `getE()`, `getF()`, `getG()`.
4. Đối tượng A chứa ngày càng nhiều method chỉ gọi tiếp.
5. Ta thấy **Middle Man** và xóa các method chuyển tiếp.
6. Caller lại phải đi qua chuỗi ban đầu và tiếp tục biết cấu trúc B/C/D.

Cách thoát không phải luân phiên áp dụng **Hide Delegate** và **Remove Middle Man**. Cần xác định:

- **Người tiêu thụ thật sự cần hành vi gì?**
- **Dữ liệu/giải thuật thuộc trách nhiệm của đối tượng nào?**
- **Ở ranh giới nào caller nên phụ thuộc vào một contract ổn định?**
- **Nên trả nhiều field riêng lẻ hay một kết quả có nghĩa cho use case?**

Nếu nhu cầu là **“hiển thị buổi học sắp tới”**, một kết quả `UpcomingSessionSummary` thường có ý nghĩa hơn bốn getter chuyển tiếp riêng biệt.

## 5. Ví dụ xuyên suốt: xem buổi học LIVE sắp tới

Giả sử ứng dụng học trực tuyến có các khái niệm:

- `Enrollment`: ghi danh của học viên, gồm ID, khóa học, người học và trạng thái.
- `CourseOffering`: khóa học được mở.
- `SessionSchedule`: tập phiên học trực tiếp của khóa.
- `LiveSession`: một buổi học, có mã, thời điểm bắt đầu/kết thúc, tên phòng hiển thị.

Quy tắc **minh họa**:

1. Một buổi được coi là **sắp tới** nếu `startsAtUtcMs >= nowUtcMs`.
2. Nếu có nhiều buổi sắp tới, chọn buổi có **thời điểm bắt đầu sớm nhất**; nếu cùng giờ, giữ thứ tự dữ liệu gốc.
3. Chỉ học viên có ghi danh **CONFIRMED** và đúng `learnerId` mới được xem thẻ lịch trong use case này.
4. Buổi học trả về cần `sessionId`, `startsAtUtcMs`, `endsAtUtcMs` và `roomLabel`.
5. Khi không có buổi sắp tới, trả `null`.
6. `nowUtcMs` được chụp **một lần cho use case**, không gọi `Date.now()` riêng cho mỗi field.
7. Thông tin phòng ví dụ chỉ là **nhãn hiển thị**, không phải URL vào phòng hoặc token truy cập.

Các quy tắc này dùng để học cách đặt ranh giới trách nhiệm; hệ thống thật cần xác nhận lịch, timezone, lớp đang diễn ra, quyền truy cập tài nguyên, phiên bản dữ liệu và cơ chế đổi lịch.

### 5.1. Domain data có nghĩa

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type LiveSession = Readonly<{
  id: string;
  startsAtUtcMs: number;
  endsAtUtcMs: number;
  roomLabel: string;
}>;

type UpcomingSessionSummary = Readonly<{
  sessionId: string;
  startsAtUtcMs: number;
  endsAtUtcMs: number;
  roomLabel: string;
}>;
```

`LiveSession` là dữ liệu đầu vào để quản lý lịch; `UpcomingSessionSummary` là **projection của một use case**. Chúng giống nhau nhưng không nhất thiết phải đồng nhất vòng đời và hợp đồng. Nếu domain bổ sung ghi chú nội bộ, token họp trực tuyến hoặc dữ liệu dành cho giảng viên, projection có thể **chủ động không công bố** các field đó.

### 5.2. Chuỗi ban đầu

```ts
// Phiên bản trước refactoring, rút gọn cho minh họa.
const next = enrollment
  .getCourse()
  .getSchedule()
  .findNextSession(nowUtcMs);

if (next) {
  return {
    sessionId: next.id,
    startsAtUtcMs: next.startsAtUtcMs,
    endsAtUtcMs: next.endsAtUtcMs,
    roomLabel: next.roomLabel
  };
}
return null;
```

Điểm đáng lo không chỉ là bốn dấu chấm. Nếu controller, mobile API, notification builder và trang dashboard **đều** phải tự tìm `Course → Schedule → LiveSession`, chúng sẽ cùng phụ thuộc vào cấu trúc nội bộ.

Ngoài ra, nếu controller tự kiểm quyền bằng nhiều field của `Enrollment`, một nơi khác có thể quên kiểm và vô tình lộ lịch. Đây là **rủi ro trách nhiệm và bảo mật** cần điều tra, không phải lý do để đưa toàn bộ authorization vào `Enrollment.getRoomLabel()`.

## 6. Refactoring quá tay: thêm getter trên Enrollment cho từng field

Một giải pháp bề ngoài là:

```ts
class Enrollment {
  constructor(private readonly course: CourseOffering) {}

  getNextSessionId(nowUtcMs: number): string | null {
    return this.course
      .getSchedule()
      .findNextSession(nowUtcMs)?.id ?? null;
  }

  getNextSessionStart(nowUtcMs: number): number | null {
    return this.course
      .getSchedule()
      .findNextSession(nowUtcMs)?.startsAtUtcMs ?? null;
  }

  getNextSessionEnd(nowUtcMs: number): number | null {
    return this.course
      .getSchedule()
      .findNextSession(nowUtcMs)?.endsAtUtcMs ?? null;
  }

  getNextSessionRoomLabel(nowUtcMs: number): string | null {
    return this.course
      .getSchedule()
      .findNextSession(nowUtcMs)?.roomLabel ?? null;
  }
}
```

Đây là **minh họa phiên bản có vấn đề**, không phải phần class chuẩn để dùng cùng các code block phía sau.

### Điều gì đã cải thiện?

- Caller không cần biết `CourseOffering` hay `SessionSchedule`.
- Thay đổi cấu trúc lịch có thể được che bởi `Enrollment`.

### Điều gì trở nên tệ hơn?

- `Enrollment` mang **bốn method không thuộc rõ vòng đời ghi danh**.
- Mỗi method lại chạy `findNextSession`, có thể quét lịch **bốn lần**.
- Nếu lịch là nguồn mutable hoặc được cập nhật giữa các lần gọi, bốn field có thể đến từ **khác buổi học**.
- Nếu cần thêm một field như địa điểm, liên kết tài liệu hoặc giảng viên, `Enrollment` lại phình thêm getter.
- Test của `Enrollment` bị ràng buộc vào logic lịch, có thể trở thành **Feature Envy** và **Large Class**.
- Khi đổi cách tìm lịch, phải kiểm hàng loạt method chuyển tiếp và caller của chúng.

**Một refactoring giảm Message Chain nhưng làm tăng Middle Man có thể là đánh đổi xấu.**

## 7. Nhận diện Middle Man bằng bản đồ trách nhiệm

Hãy lập bảng những gì mỗi lớp **có quyền sở hữu**:

| Thành phần | Trách nhiệm có nghĩa | Không nên tự nhận thêm |
| --- | --- | --- |
| `Enrollment` | Người học đã ghi danh khóa nào, trạng thái và vòng đời ghi danh | Biết cấu trúc mọi trường trong lịch, định dạng thẻ UI |
| `CourseOffering` | Khóa học đang mở và thông tin học vụ ổn định | Quyền xem của một người dùng cụ thể nếu không có ngữ cảnh |
| `SessionSchedule` | Tìm các phiên học theo tiêu chí về thời gian/lịch | Kiểm quyền người dùng hoặc định dạng HTTP response |
| `LiveSession` | Dữ liệu và bất biến của một buổi học | Gọi database/authorization bên ngoài |
| `EnrollmentSessionQuery` (use case) | Xác minh ghi danh/người xem, lấy projection phù hợp | Nắm chi tiết lưu Set/array của schedule |
| `UpcomingSessionSummary` | Dữ liệu đầu ra theo hợp đồng | Gửi email, ghi DB hoặc tự xác thực client |

Một lần nữa, đây là **một phân tích khả thi**, không phải bộ lớp bắt buộc. Ứng dụng nhỏ có thể dùng các hàm và record thay vì class. Điều quan trọng là **đừng bắt Enrollment làm nhiệm vụ chỉ vì nó là object gần controller nhất**.

## 8. Phương án có ý nghĩa: để lịch sở hữu cách tìm buổi học

Một `SessionSchedule` có thể giấu cách lưu trữ và thuật toán tìm buổi tiếp theo.

```ts
class SessionSchedule {
  private readonly sessions: readonly LiveSession[];

  constructor(sessions: readonly LiveSession[]) {
    // Snapshot các record chỉ gồm primitive để tránh caller
    // đổi phần tử gốc ngay sau constructor.
    this.sessions = sessions.map(session => ({ ...session }));
  }

  findNextSession(nowUtcMs: number): LiveSession | null {
    let next: LiveSession | null = null;

    for (const session of this.sessions) {
      if (session.startsAtUtcMs < nowUtcMs) {
        continue;
      }

      if (
        next === null ||
        session.startsAtUtcMs < next.startsAtUtcMs
      ) {
        next = session;
      }
    }

    // Trả snapshot, không công bố tham chiếu mutable nội bộ.
    return next === null ? null : { ...next };
  }
}
```

Thuật toán minh họa duyệt `O(n)` phiên học và chọn buổi có thời điểm bắt đầu nhỏ nhất không trước `nowUtcMs`. Khi hai buổi có cùng thời điểm, điều kiện `<` giữ buổi xuất hiện trước.

**Giới hạn:** phiên bản trên giả định dữ liệu đã được kiểm tra ở biên; `startsAtUtcMs`, `endsAtUtcMs` phải hữu hạn, đúng đơn vị và `startsAtUtcMs < endsAtUtcMs`. Nếu domain cho phép sửa lịch sau khi tạo `SessionSchedule`, cần cơ chế cập nhật/version thay vì coi snapshot constructor là lịch luôn hiện hành.

### Câu hỏi về trách nhiệm

Ở tầng gọi, ta có cần `getSchedule().getSessions().filter(...).sort(...)[0]` không? Thường là không. `SessionSchedule.findNextSession(now)` **sở hữu một hành vi có nghĩa**, nên che thuật toán phía trong là hợp lý.

Điều đó không đồng nghĩa `Enrollment` cần chuyển tiếp mọi thuộc tính của kết quả.

## 9. Một API theo ý nghĩa tại CourseOffering

Nếu `CourseOffering` **sở hữu lịch buổi học** và caller cần một dữ liệu được chiếu ra theo hợp đồng, có thể đặt một operation:

```ts
class CourseOffering {
  constructor(
    readonly id: string,
    private readonly schedule: SessionSchedule
  ) {}

  nextUpcomingSession(
    nowUtcMs: number
  ): UpcomingSessionSummary | null {
    const session = this.schedule.findNextSession(nowUtcMs);

    if (session === null) {
      return null;
    }

    return {
      sessionId: session.id,
      startsAtUtcMs: session.startsAtUtcMs,
      endsAtUtcMs: session.endsAtUtcMs,
      roomLabel: session.roomLabel
    };
  }
}
```

Đây cũng là một hình thức **ủy quyền** từ `CourseOffering` sang `SessionSchedule`. Nhưng nó không tự động là Middle Man:

- Tên `nextUpcomingSession` biểu diễn **một khả năng của khóa học**, không phải đường đi kỹ thuật.
- Hợp đồng trả **một kết quả có nghĩa, chụp trong một lần tìm**, thay vì bốn getter.
- `CourseOffering` che chi tiết về lịch và định dạng projection đơn giản.
- Caller không biết `SessionSchedule` là mảng, DB cursor, calendar service hay cấu trúc nào.

Tuy nhiên, nếu `CourseOffering` có hàng chục phương thức chỉ chuyển tiếp cho mọi tính năng lịch và không có trách nhiệm thật với chúng, hãy đánh giá lại. Có thể lúc ấy **query service trực tiếp trên lịch** là ranh giới tốt hơn. **Một operation có tên tốt không miễn trừ việc xem xét ownership và chi phí.**

## 10. Bỏ lớp chuyển tiếp không cần thiết ở Enrollment

Thay vì để `Enrollment` giữ tham chiếu tới toàn bộ object `CourseOffering` và cung cấp hàng loạt `getNextSession...`, một thiết kế có thể lưu **định danh khóa học** và trạng thái ghi danh.

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type EnrollmentRecord = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
}>;
```

Nếu hệ thống thật yêu cầu quan hệ object giữa Enrollment và Course vì aggregate/lifecycle, không nhất thiết phải bỏ nó. Điểm chính là **caller của chức năng xem lịch không cần phụ thuộc vào đường điều hướng qua Enrollment**.

Một query/use-case function có thể điều phối:

```ts
function getUpcomingSessionForEnrollment(
  enrollment: EnrollmentRecord,
  course: CourseOffering,
  viewerLearnerId: string,
  nowUtcMs: number
): UpcomingSessionSummary | null {
  if (enrollment.learnerId !== viewerLearnerId) {
    throw new Error("ENROLLMENT_ACCESS_DENIED");
  }

  if (enrollment.courseId !== course.id) {
    throw new Error("COURSE_MISMATCH");
  }

  if (enrollment.status !== "CONFIRMED") {
    return null;
  }

  return course.nextUpcomingSession(nowUtcMs);
}
```

### Vì sao ranh giới này rõ hơn?

- `EnrollmentRecord` không phải “cửa ngõ” đi qua mọi đối tượng liên quan.
- `CourseOffering` và `SessionSchedule` sở hữu logic tìm buổi học.
- Use case sở hữu **điều kiện cho phép hiển thị** dựa trên trạng thái và danh tính.
- Caller nhận một `UpcomingSessionSummary` thống nhất hoặc `null`.
- Nếu cấu trúc lịch thay đổi nhưng contract projection giữ nguyên, use case và API không nhất thiết đổi.

**Lưu ý bảo mật:** `viewerLearnerId` trong ví dụ phải được lấy từ **ngữ cảnh xác thực do server tin cậy**, không tin một chuỗi ID bất kỳ do client gửi. Một hệ thống thực còn cần xác minh tenant, quyền khóa học, thời điểm và trạng thái từ nguồn có thẩm quyền. Hàm ví dụ không phải một hệ thống phân quyền đầy đủ.

### Một điểm quan trọng về phiên bản dữ liệu

`CourseOffering` ở đây là object chứa snapshot lịch tại thời điểm xây dựng. Nếu lịch thay đổi trong database, một instance giữ lâu có thể đã cũ. Không nên coi việc giấu chuỗi getter tự giải quyết vấn đề **stale data**. Query service cần chọn thời điểm đọc và nguồn dữ liệu phù hợp hợp đồng.

## 11. So sánh ba cách tổ chức

| Phương án | Caller biết gì? | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| **Đi theo Message Chain** | `Enrollment → Course → Schedule → Session` | Trực tiếp, ít wrapper, đôi khi rất phù hợp với DTO/schema | Coupling với cấu trúc, dễ lặp đường đi và kiểm tra ở nhiều nơi |
| **Thêm nhiều getter vào Enrollment** | Chỉ biết `Enrollment.getX()` | Che đường đi, dễ gọi | Enrollment thành **Middle Man**, phình API, truy vấn lặp, lẫn trách nhiệm |
| **Operation có nghĩa + use case/query** | Gọi hành vi trả projection theo hợp đồng | Ownership và điểm kiểm quyền rõ, giảm thay đổi lan truyền | Thêm ranh giới phải được biện minh; không nên thành framework phức tạp |

Không có phương án thắng mọi tình huống. Nếu chỉ có **một nơi đọc DTO lồng nhau** và schema là hợp đồng công khai, giữ nguyên Message Chain có thể đúng. Nếu có nhiều caller và quy tắc truy cập quan trọng, một **operation có tên + projection** đáng cân nhắc hơn.

## 12. Khi nào Hide Delegate là lựa chọn tốt?

**Hide Delegate** có ích nếu việc che đi một object:

1. Loại bỏ phụ thuộc của nhiều caller vào một **cấu trúc nội bộ thường thay đổi**.
2. Bảo vệ **bất biến/hợp đồng có tên** thuộc đối tượng nhận method.
3. Gom một **quyết định nghiệp vụ** vốn bị lặp ở nhiều nơi.
4. Giảm nguy cơ caller tự điều hướng và **sửa state** của đối tượng được ẩn.
5. Trả về **kết quả theo ý nghĩa**, không chỉ sao chép toàn bộ API bên trong.
6. Là ranh giới có owner, test và chính sách tương thích rõ ràng.

Ví dụ tốt hơn bốn getter rời rạc:

```ts
const sessionCard = course.nextUpcomingSession(nowUtcMs);
```

Đây là **một hành vi**: trả snapshot của một buổi sắp tới theo quy tắc. Caller không cần biết buổi ấy được tìm từ array hay repository.

### Bảo vệ bất biến thay vì chỉ trả getter

Ví dụ với đơn hàng:

```ts
// Điều hướng và sửa dữ liệu nội bộ: đáng ngại.
order.getPayment().getLedger().entries.push(rawEntry);
```

Một operation như `order.recordVerifiedPayment(paymentEvidence)` có thể bảo vệ bất biến tốt hơn nếu **Order thực sự sở hữu** quyết định đó. Nhưng nếu việc ghi ledger thuộc một hệ thống tài chính độc lập, đưa nó vào Order có thể tạo sai boundary. Hãy xem **ai có quyền thay đổi** chứ không chỉ vị trí chấm cuối.

## 13. Khi nào Remove Middle Man phù hợp?

**Remove Middle Man** có thể phù hợp khi:

- Phần lớn method của một lớp chỉ gọi sang delegate với cùng tham số/kết quả.
- Lớp không bảo vệ quyền, bất biến, phiên bản, chuyển đổi giao thức hoặc API ổn định.
- Caller **được phép và nên** biết về đối tượng ở phía sau.
- Thêm một khả năng mới luôn đòi hỏi sửa wrapper, nhưng bản thân wrapper không cung cấp giá trị.
- Việc bỏ wrapper không tạo ra một Message Chain nội bộ nguy hiểm mới.

Ví dụ:

```ts
// Trước: wrapper không có chức năng khác.
class CalendarFacade {
  constructor(private readonly schedule: SessionSchedule) {}

  findNext(nowUtcMs: number): LiveSession | null {
    return this.schedule.findNextSession(nowUtcMs);
  }
}
```

Nếu `CalendarFacade` chỉ tồn tại để sao chép `findNextSession` và tất cả consumer **đều thuộc cùng tầng lịch**, có thể cân nhắc cho họ dùng `SessionSchedule` trực tiếp.

Nhưng nếu `CalendarFacade` là một **public API ổn định**, hợp đồng giữa các nhóm, hoặc cổng chuyển đổi phiên bản lịch, việc xóa có thể gây breaking change và làm lộ chi tiết cần ẩn.

**Remove Middle Man không có nghĩa lật ngược mọi Hide Delegate**. Nó đòi hỏi đánh giá **ai được biết ai** sau khi xóa.

## 14. Đếm forwarding method chưa đủ để quyết định

Một chỉ số hay dùng là tỷ lệ method chỉ làm:

```ts
method(args) {
  return this.delegate.method(args);
}
```

Nếu tỷ lệ cao, có thể điều tra Middle Man. Nhưng một lớp proxy, adapter hoặc facade có thể **cố ý có rất nhiều method ủy quyền** để bảo vệ những mục tiêu khác: API ổn định, retry, telemetry, boundary giữa service hoặc quyền truy cập.

Đặt mỗi method trong một bảng:

| Phương thức | Gọi tiếp thuần túy? | Giá trị hợp đồng | Người sử dụng | Quyết định |
| --- | --- | --- | --- | --- |
| `Enrollment.getNextSessionStart` | Có | Không rõ ngoài việc che đường đi | Controller | Nghi dư |
| `Enrollment.getNextSessionEnd` | Có | Không rõ; dễ lặp tìm buổi | Dashboard | Nghi dư |
| `CourseOffering.nextUpcomingSession` | Có delegate + projection | Một buổi sắp tới theo hợp đồng | Query/UI | Có thể giữ |
| `AuthorizedScheduleGateway.read` | Có thể delegate | Bảo vệ phân quyền/nguồn dữ liệu | API | Cần kiểm contract |
| `VendorCalendarAdapter.fetch` | Có thể delegate | Che vendor SDK, chuẩn hóa lỗi | Application | Có thể giữ |
| `DTO.getTitle` | Có thể là getter | Theo schema/serialization | Mapper | Không tự coi là smell |

**Chú ý:** “giá trị hợp đồng” phải có **bằng chứng**. Không nên chỉ đổi tên `getX` thành `resolveX` rồi tuyên bố đã tạo hành vi có ý nghĩa.

## 15. “Law of Demeter” không phải lệnh cấm dấu chấm

Nguyên tắc thường được tóm tắt là **chỉ trao đổi với những người quen trực tiếp**, tránh để một object phụ thuộc quá sâu vào mạng lưới object của object khác.

Nhưng áp dụng máy móc có thể gây **method forwarding explosion**:

```ts
a.getB().getC().getD().getValue();
```

được “sửa” thành:

```ts
a.getValue();
```

rồi lại phải thêm hàng chục `a.getOtherValue()`.

### Cách hiểu hữu ích hơn

- Domain object nên tránh **biết cấu trúc nội bộ thường thay đổi** của các domain object khác.
- API nên công bố **hành vi hoặc dữ liệu mà caller thực sự có quyền sử dụng**.
- DTO/read model có schema rõ có thể được duyệt theo cấu trúc mà không phá encapsulation của domain.
- Mapper hoặc adapter có thể **chủ động phụ thuộc cấu trúc payload** vì đó là trách nhiệm tích hợp.
- Sự phụ thuộc nên phù hợp **quyền sở hữu và lý do thay đổi**, không phải tối thiểu hóa số dấu `.`.

Ví dụ:

```ts
const total = apiResponse.items
  .filter(item => item.active)
  .map(item => item.amountVnd)
  .reduce((sum, amount) => sum + amount, 0);
```

Dù có nhiều lời gọi nối tiếp, đây là **pipeline trên dữ liệu** — không nhất thiết là Message Chain qua các đối tượng có trách nhiệm riêng. Khái niệm **fluent API** và các phép biến đổi collection cần được phân biệt với điều hướng domain sâu.

## 16. Không biến projection thành “God DTO”

Một cách chống Message Chain là tạo một DTO khổng lồ chứa mọi dữ liệu có thể cần:

```ts
type EverythingEnrollmentView = {
  student: unknown;
  course: unknown;
  schedule: unknown;
  sessions: unknown;
  payment: unknown;
  attendance: unknown;
  certificate: unknown;
};
```

Điều này có thể chỉ **chuyển sự phụ thuộc** sang một object lớn, mở rộng dữ liệu bị lộ và làm nhiều use case phụ thuộc chung một schema.

Cách tốt hơn là **purpose-specific projection**:

```ts
type UpcomingSessionCard = Readonly<{
  sessionId: string;
  startsAtUtcMs: number;
  endsAtUtcMs: number;
  roomLabel: string;
}>;
```

Nếu use case cần thêm một trường hiển thị thật, có thể cập nhật projection và test **của chính use case**. Không biến nó thành nơi chứa cả payment token, enrollment private notes và metadata nội bộ.

**Giảm Message Chains không đồng nghĩa trả toàn bộ object cuối chuỗi.** Có khi việc trả **ít dữ liệu hơn** mới làm ranh giới rõ hơn.

## 17. Khi nào Move Method phù hợp hơn Hide Delegate?

Nếu một đoạn code ở A liên tục đọc dữ liệu của B để ra quyết định **thuộc trách nhiệm của B**, **Move Method** có thể đúng hơn thêm getter.

Ví dụ:

```ts
function isSessionUpcoming(
  schedule: SessionSchedule,
  nowUtcMs: number
): boolean {
  return schedule.findNextSession(nowUtcMs) !== null;
}
```

Nếu `SessionSchedule` sở hữu quy tắc “buổi sắp tới”, một operation:

```ts
class ScheduleWithQuery {
  constructor(private readonly schedule: SessionSchedule) {}

  hasUpcoming(nowUtcMs: number): boolean {
    return this.schedule.findNextSession(nowUtcMs) !== null;
  }
}
```

có thể hữu ích **nếu đây là API ứng dụng rõ nghĩa**, nhưng nếu `ScheduleWithQuery` chỉ bọc một lời gọi và không có vai trò riêng, nó lại có thể trở thành Middle Man. Cần cân nhắc **đặt `hasUpcoming` trực tiếp tại `SessionSchedule`** nếu hợp đồng hợp lý, hoặc giữ hàm thuần túy nếu đó chỉ là một query nhỏ.

### Không chuyển mọi logic vào object cuối chuỗi

Nếu một chức năng cần so lịch, quyền ghi danh, trạng thái thanh toán và tenant, nó **không thuộc riêng `SessionSchedule`**. Ép tất cả vào schedule sẽ gây **Feature Envy** theo chiều ngược, hoặc Large Class. Một application query/domain service có input rõ có thể phù hợp hơn.

Câu hỏi quyết định là: **quy tắc được sở hữu bởi đối tượng nào**, không phải **đối tượng nào gần dữ liệu nhất trên chuỗi**.

## 18. Kiểm thử: bảo vệ hợp đồng và quyết định nghiệp vụ

Trước refactoring, cần ghi rõ hệ thống **phải trả gì**.

### 18.1. Ma trận hành vi cho thẻ buổi học

| Ghi danh | Danh tính người xem | Buổi học | Kết quả mong muốn |
| --- | --- | --- | --- |
| CONFIRMED | Đúng học viên | Một buổi sắp tới | Trả summary đúng |
| CONFIRMED | Đúng học viên | Không có buổi sắp tới | `null` |
| PENDING | Đúng học viên | Có buổi sắp tới | `null` theo ví dụ |
| CANCELLED | Đúng học viên | Có buổi sắp tới | `null` |
| CONFIRMED | **Sai học viên** | Có buổi sắp tới | Lỗi `ENROLLMENT_ACCESS_DENIED` |
| CONFIRMED | Đúng học viên | Course ID không khớp | Lỗi `COURSE_MISMATCH` |
| CONFIRMED | Đúng học viên | Hai buổi khác giờ | Chọn thời điểm sớm nhất ≥ now |
| CONFIRMED | Đúng học viên | Hai buổi bằng giờ | Chọn buổi xuất hiện đầu tiên |
| CONFIRMED | Đúng học viên | Buổi bắt đầu đúng lúc now | Được tính là sắp tới |
| CONFIRMED | Đúng học viên | Buổi bắt đầu trước now | Không được chọn |

**Thứ tự kiểm tra cũng là một phần hành vi có thể quan sát.** Trong implementation minh họa, kiểm người xem trước, rồi ID khóa học, rồi trạng thái. Nếu đổi thứ tự lỗi có thể đổi. Hãy xác minh hợp đồng API và yêu cầu bảo mật trước khi kết luận những lỗi này được phép lộ cho client.

### 18.2. Unit test cho tìm phiên học

```ts
// Pseudocode theo phong cách Jest/Vitest.
test("chọn buổi sắp tới sớm nhất, không sửa đầu vào", () => {
  const sessions: LiveSession[] = [
    {
      id: "S-20",
      startsAtUtcMs: 2_000,
      endsAtUtcMs: 2_500,
      roomLabel: "Room B"
    },
    {
      id: "S-10",
      startsAtUtcMs: 1_000,
      endsAtUtcMs: 1_500,
      roomLabel: "Room A"
    },
    {
      id: "S-5",
      startsAtUtcMs: 500,
      endsAtUtcMs: 900,
      roomLabel: "Past"
    }
  ];

  const schedule = new SessionSchedule(sessions);
  const result = schedule.findNextSession(1_000);

  expect(result?.id).toBe("S-10");
  expect(sessions[0].id).toBe("S-20");
});

test("khi không còn buổi sắp tới thì trả null", () => {
  const schedule = new SessionSchedule([
    {
      id: "S-1",
      startsAtUtcMs: 100,
      endsAtUtcMs: 200,
      roomLabel: "Room A"
    }
  ]);

  expect(schedule.findNextSession(201)).toBeNull();
});
```

Test đầu tiên bảo vệ lựa chọn buổi sớm nhất bất kể thứ tự đầu vào; kiểm tra dữ liệu đầu vào không bị sắp xếp lại. Với hợp đồng mạnh hơn về không mutation, có thể chụp toàn bộ input và so sau khi gọi.

### 18.3. Test use case thay vì bốn getter

```ts
test("chỉ ghi danh xác nhận của đúng học viên xem được thẻ", () => {
  const schedule = new SessionSchedule([
    {
      id: "S-1",
      startsAtUtcMs: 1_200,
      endsAtUtcMs: 1_800,
      roomLabel: "Main room"
    }
  ]);
  const course = new CourseOffering("C-1", schedule);

  const confirmed: EnrollmentRecord = {
    id: "E-1",
    learnerId: "L-1",
    courseId: "C-1",
    status: "CONFIRMED"
  };

  expect(
    getUpcomingSessionForEnrollment(
      confirmed,
      course,
      "L-1",
      1_000
    )
  ).toEqual({
    sessionId: "S-1",
    startsAtUtcMs: 1_200,
    endsAtUtcMs: 1_800,
    roomLabel: "Main room"
  });

  expect(() =>
    getUpcomingSessionForEnrollment(
      confirmed,
      course,
      "L-2",
      1_000
    )
  ).toThrow("ENROLLMENT_ACCESS_DENIED");
});
```

### 18.4. Test tính nhất quán của projection

Một lợi ích của trả **một snapshot** là các field `sessionId`, `startsAtUtcMs`, `endsAtUtcMs` và `roomLabel` cùng mô tả **một buổi**. Với nhiều getter riêng, caller có thể quên truyền cùng `nowUtcMs` hoặc lịch có thể đổi giữa các lần đọc.

Test nên bảo vệ:

- Tất cả field thuộc **cùng session ID**.
- Một lần tính dùng **một giá trị now** đã xác định.
- Trường hợp đổi lịch được phản ánh **theo hợp đồng snapshot/version**.
- Dữ liệu đầu ra không vô tình chứa **thông tin nhạy cảm**.
- Trong API thật, nguồn người xem và trạng thái ghi danh được xác minh từ server.

Unit test không tự chứng minh phân quyền production. Nếu query đọc DB hoặc cache, cần test tích hợp với **nguồn dữ liệu, lifecycle và tenancy** thật.

## 19. Test cấu trúc không thay cho test hành vi

Một anti-pattern trong refactoring là viết test kiểu:

```ts
expect(enrollment.getNextSessionStart(now)).toBe(
  course.getNextSessionStart(now)
);
```

Nó chỉ chứng minh wrapper trả về kết quả của delegate — đúng bản chất **Middle Man** — nhưng không cho thấy:

- Có chọn đúng buổi sắp tới không?
- Có xử lý ghi danh không được phép không?
- Kết quả có nhất quán giữa các field không?
- Khi đổi cấu trúc lịch, caller có thực sự ít phải sửa hơn không?

Test tốt nên mô tả **hợp đồng sử dụng**, không chỉ sao chép implementation. Với một adapter công khai, có thể cần cả contract test rằng wrapper vẫn bảo vệ schema/lỗi/version, dù nó chủ yếu chuyển tiếp.

## 20. Tác động của phiên bản và client ngoài repository

Không nên xóa ngay các method chuyển tiếp nếu chúng là **public API**:

```ts
enrollment.getNextSessionStart(nowUtcMs);
```

Có thể một thư viện, plugin hoặc client ngoài repository vẫn dùng chúng. Xóa method sẽ là **breaking change** dù bên trong repo không tìm thấy references.

Một lộ trình an toàn:

1. Xác định method **internal hay public**; có hợp đồng/version không.
2. Tìm các caller tĩnh, adapter, consumer ngoài repo và cơ chế gọi động khi liên quan.
3. Thêm API mới theo **use case có nghĩa**, với test và schema rõ.
4. Chuyển caller thuộc quyền kiểm soát sang API mới.
5. Nếu cần, giữ phương thức cũ như **compatibility shim** có thời hạn.
6. Định nghĩa deprecation/version và mốc gỡ theo quy trình.
7. Chỉ bỏ shim khi bằng chứng về consumer và hợp đồng cho phép.

Một phương thức chuyển tiếp đang phục vụ **tương thích ngược** có thể là Middle Man về hình thức nhưng **hợp lệ trong một giai đoạn có chủ đích**. Vấn đề cần theo dõi là shim có **owner, mốc hết vòng đời và test**, hay tồn tại mãi không ai hiểu lý do.

## 21. Khi lặp nhiều getter làm thay đổi hiệu năng và tính nhất quán

Giả sử `findNextSession(now)` quét `n` phiên học trong mảng.

Với bốn getter:

```ts
const id = enrollment.getNextSessionId(now);
const start = enrollment.getNextSessionStart(now);
const end = enrollment.getNextSessionEnd(now);
const room = enrollment.getNextSessionRoomLabel(now);
```

Nếu mỗi getter tự gọi `findNextSession`, ta thực hiện **bốn lượt tìm `O(n)`**, tổng vẫn là `O(n)` về tiệm cận nhưng với chi phí lặp lớn hơn. Nếu kết quả còn cần I/O, số lượt truy vấn có thể tăng đáng kể.

Một operation:

```ts
const summary = course.nextUpcomingSession(now);
```

chỉ tìm một lần trong ví dụ. Nhưng **giảm số lượt tìm không tự động đủ biện minh để tạo class mới**: có thể dùng một hàm thuần túy hoặc lưu kết quả vào biến local ngay tại caller nếu đó là phạm vi hợp lý.

### Chi phí cấp phát cũng phải được đo đúng

Một projection mới tạo object đầu ra. Việc cấp phát đó có thể **chính đáng** vì giúp che dữ liệu nội bộ và trả một snapshot. Nếu tạo hàng triệu projection trong hot path, hãy đo memory/GC và cân nhắc phương án phù hợp. Không trả tham chiếu mutable nội bộ chỉ để tránh một object allocation khi nó vi phạm ownership.

**Cân bằng đúng là tính đúng đắn + hợp đồng + bảo trì + hiệu năng dựa trên đo đạc**, không phải tối thiểu hóa số phương thức hoặc số object tuyệt đối.

## 22. Những chỉ số và bằng chứng nên thu thập

| Tín hiệu | Có thể gợi ý | Cần thận trọng |
| --- | --- | --- |
| **Chiều sâu chuỗi gọi** | Caller biết nhiều tầng đối tượng | Fluent API/DTO/schema có thể hợp lệ |
| **Số caller dùng cùng đường đi** | Cấu trúc nội bộ có bị lộ rộng không | Cần xem mỗi caller có cùng mục đích không |
| **Tỷ lệ method chỉ chuyển tiếp** | Ứng viên Middle Man | Adapter/facade hợp lệ cũng có tỷ lệ cao |
| **Số lần sửa wrapper khi delegate đổi** | Change amplification qua một tầng | Public API có thể đòi hỏi sửa contract thực |
| **Số file cùng sửa khi cấu trúc nội bộ đổi** | Coupling không mong muốn | Commit format/migration gây nhiễu |
| **Test phụ thuộc cấu trúc private** | Test coupling cao | Test mapper/adapter có thể đúng mục đích |
| **Số trường được tiết lộ** | Projection có quá rộng không | Hợp đồng client có thể cần một số trường |
| **Số lời gọi lặp/queries** | Chi phí từ getter chuyển tiếp riêng lẻ | Cần đo với data và runtime thực tế |
| **Số lần sai quyền/nhầm buổi** | Rủi ro phân tán logic ở caller | Phải điều tra root cause, không quy đoán |
| **Số layer có cùng quyết định** | Trách nhiệm có thể rải rác | Một số kiểm tra phải lặp ở các trust boundary |

### Mẫu hồ sơ cho một cặp caller/delegate

```text
Đường truy cập:
  Enrollment -> CourseOffering -> SessionSchedule -> LiveSession

Nhu cầu thật:
  Trả thẻ buổi học sắp tới cho học viên có quyền.

Bằng chứng Message Chain:
  [số caller, nơi dùng, thay đổi cấu trúc đã khiến ai phải sửa]

Dấu hiệu Middle Man sau khi Hide Delegate:
  [các getter chỉ return delegate, owner và lợi ích thực]

Ranh giới đề xuất:
  Schedule sở hữu thuật toán tìm; CourseOffering cung cấp
  projection có nghĩa; use case xác minh ghi danh và người xem.

Rủi ro:
  [API public, authorization, dữ liệu stale, lỗi thời điểm,
   hợp đồng trả null, chi phí truy vấn, schema]

Test:
  [behavior, boundary, contract, integration, consistency]

Điều chưa biết:
  [caller ngoài repo, tenant, việc đổi lịch ở runtime, version]
```

Mục tiêu của hồ sơ là **giải thích nguyên nhân và đánh đổi**. Không đặt ngưỡng tuyệt đối như “hơn ba dấu chấm là sai” hoặc “trên 50% forwarding method thì phải xóa class”.

## 23. Liên hệ với các code smell khác

| Smell | Điểm giao với Message Chains/Middle Man | Cách điều tra |
| --- | --- | --- |
| **Feature Envy** | Caller đọc sâu field bên khác để tự quyết định | Hành vi thuộc object nào hay một policy độc lập? |
| **Inappropriate Intimacy** | Hai lớp cùng biết nhiều chi tiết nội bộ của nhau | Có quyền sửa state và bất biến bị phân tán không? |
| **Shotgun Surgery** | Đổi cấu trúc lịch khiến nhiều caller/wrapper phải sửa | API có thể ổn định theo use case không? |
| **Large Class** | Thêm mọi getter chuyển tiếp vào một entity | Entity có đang nhận quá nhiều trách nhiệm? |
| **Long Method** | Chuỗi điều hướng, kiểm null và chuyển đổi lặp | Tách ý nghĩa hoặc projection có giúp đọc dễ hơn? |
| **Duplicate Code** | Nhiều nơi cùng đi một đường và cùng kiểm điều kiện | Có cùng quy tắc hay chỉ giống đường truy cập? |
| **Data Class** | Getter công khai đưa quá nhiều state nội bộ ra ngoài | Có cần hành vi có nghĩa hoặc snapshot hẹp hơn không? |
| **Premature Generalization** | Tạo facade, interface, registry chỉ để che một chuỗi đơn giản | Có consumer và biến thể thật sự biện minh không? |
| **Temporary Field** | Wrapper giữ “current session” của lần gọi trước | Dữ liệu nên là local/snapshot theo use case không? |
| **Global Data** | Cache/global “current course/session” để tránh truyền context | Có gây rò ngữ cảnh giữa request không? |

Việc chữa một smell có thể **tạo smell khác** nếu không xác định đúng trách nhiệm và lifetime.

## 24. Các sai lầm thường gặp

### 24.1. Mỗi dấu chấm thêm một getter

Chuyển `a.getB().getC().getD()` thành `a.getD()` mà không hỏi “D có thuộc trách nhiệm của A không?” có thể tạo Middle Man. Hãy ưu tiên **operation theo use case**.

### 24.2. Xóa mọi method forwarding

Một method forwarding có thể bảo vệ API version, phân quyền, chuyển đổi dữ liệu hoặc ngăn lộ vendor SDK. Cần xác minh **vai trò hợp đồng** trước khi Remove Middle Man.

### 24.3. Đưa tất cả logic sang đối tượng gần caller

`Enrollment` không nên tự trở thành service tính giá, lịch học, điểm danh, báo cáo và thanh toán chỉ để controller không cần điều hướng. Đây là con đường tạo **Large Class**.

### 24.4. Chuyển mọi thứ thành một facade chung

Một `LearningPlatformFacade` với 200 method có thể che hết chuỗi nhưng lại che cả ownership và khiến nhiều nhóm phụ thuộc vào một API quá rộng. Nên chia theo **năng lực được hỗ trợ** nếu ranh giới đó thực sự có ích.

### 24.5. Trả object bên trong để “đỡ viết getter”

`getInternalSchedule(): SessionSchedule` có thể làm caller điều khiển state lịch không được phép. Nếu cần đọc, hãy xác định mức dữ liệu cần công bố và có cần **snapshot/projection** hay không.

### 24.6. Che kiểm quyền vào một getter mơ hồ

`getRoomLabel()` không thể thay thế authentication và authorization của API. Nếu dữ liệu nhạy cảm, kiểm ở **trust boundary có thẩm quyền**, tránh để client có thể gọi đường khác và bỏ qua guard.

### 24.7. Tạo projection nhưng bỏ qua dữ liệu lịch sử và thời điểm

Nếu `getNextSessionId(now)` và `getNextSessionStart(now)` vốn được gọi tại hai thời điểm khác nhau theo hợp đồng, gộp thành một snapshot có thể là **thay đổi hành vi**. Cần xác nhận semantics và các caller trước khi gộp.

### 24.8. Xem mọi DTO lồng nhau là Message Chain cần sửa

Mapper ở tầng API **có nhiệm vụ biết schema**. Đừng thêm business method vào từng DTO chỉ để giảm độ dài đường truy cập thuộc hợp đồng dữ liệu.

## 25. Quy trình quyết định: Hide Delegate, Remove Middle Man hay giữ nguyên?

```mermaid
flowchart TD
    A["Phát hiện chuỗi getter hoặc lớp chuyển tiếp"] --> B["Xác định caller, kết quả mong muốn và owner"]
    B --> C{"Đây là schema/DTO công khai có chủ đích?"}
    C -- "Có" --> D["Có thể giữ điều hướng; bảo vệ schema bằng test"]
    C -- "Không hoặc chưa rõ" --> E["Đánh giá rò chi tiết và thay đổi lan truyền"]
    E --> F{"Có hành vi/hợp đồng có nghĩa để ẩn không?"}
    F -- "Có" --> G["Hide Delegate / Move Method / projection theo use case"]
    F -- "Không" --> H{"Lớp chuyển tiếp có giá trị khác?"}
    H -- "Có" --> I["Giữ facade/adapter, kiểm contract"]
    H -- "Không" --> J["Cân nhắc Remove Middle Man"]
    D --> K["Khóa hành vi và tương thích"]
    G --> K
    I --> K
    J --> K
    K --> L["Refactor nhỏ; test quyền, lỗi, snapshot, performance"]
```

### Checklist thực hành

1. **Vẽ đúng chuỗi truy cập**: A → B → C → D; ghi ai sở hữu từng bước.
2. **Mô tả use case bằng lời**: “xem buổi học sắp tới”, không phải “lấy field D”.
3. **Xác định loại dữ liệu**: domain object, DTO, ORM model, adapter, public API hay fluent pipeline?
4. **Tìm tất cả caller và đường dùng**: API, job, UI, integration, code gọi động khi liên quan.
5. **Xác định thay đổi nào đang lan truyền**: cấu trúc nội bộ, schema công khai hay quy tắc nghiệp vụ thật?
6. **Kiểm vai trò của forwarding method**: che cấu trúc, bảo vệ hợp đồng, hay chỉ nhân đôi API?
7. **Chọn ranh giới nhỏ nhất**: local variable, operation theo ý nghĩa, Move Method, projection, query service hoặc giữ nguyên.
8. **Lập ma trận hành vi**: null, lỗi, thứ tự, quyền, phiên bản, dữ liệu stale, side effect và thời điểm.
9. **Chạy test và so tác động**: test kết quả, contract và integration; không chỉ test wrapper gọi delegate.
10. **Đánh giá lại trách nhiệm**: còn chuỗi lộ nội bộ không? Có tạo Middle Man/Feature Envy/Large Class mới không?

**Không nên đổi cùng lúc toàn bộ mô hình domain, API public và persistence chỉ để giảm chuỗi getter**. Một bước nhỏ với bằng chứng và test phù hợp thường dễ review hơn.

## 26. Bài tập thực hành: thông tin liên hệ của giảng viên

Giả sử hệ thống quản lý khóa học có các lớp:

```ts
class InstructorProfile {
  constructor(
    public readonly displayName: string,
    public readonly email: string,
    public readonly phone: string
  ) {}
}

class Instructor {
  constructor(private readonly profile: InstructorProfile) {}

  getProfile(): InstructorProfile {
    return this.profile;
  }
}

class Course {
  constructor(private readonly instructor: Instructor) {}

  getInstructor(): Instructor {
    return this.instructor;
  }

  getInstructorName(): string {
    return this.instructor.getProfile().displayName;
  }

  getInstructorEmail(): string {
    return this.instructor.getProfile().email;
  }

  getInstructorPhone(): string {
    return this.instructor.getProfile().phone;
  }
}

class Enrollment {
  constructor(private readonly course: Course) {}

  getInstructorName(): string {
    return this.course.getInstructorName();
  }

  getInstructorEmail(): string {
    return this.course.getInstructorEmail();
  }

  getInstructorPhone(): string {
    return this.course.getInstructorPhone();
  }
}
```

Giao diện học viên cần **hiển thị tên giảng viên**. Email và số điện thoại chỉ được công bố theo **chính sách liên hệ và quyền truy cập** do sản phẩm xác nhận; không mặc định mọi học viên được thấy.

### Câu hỏi

1. Vẽ Message Chain ban đầu nếu controller muốn lấy `displayName` từ `Enrollment`.
2. Chỉ ra các phương thức **forwarding** trong `Course` và `Enrollment`. Có thể coi phương thức nào là Middle Man? Vì sao chưa đủ kết luận chỉ từ code?
3. Nếu giao diện chỉ cần tên, có hợp lý khi thêm cả `getInstructorEmail` và `getInstructorPhone` vào Enrollment không?
4. Phân biệt **dữ liệu công khai** và **dữ liệu nhạy cảm/điều kiện**; query service nên kiểm gì trước khi công bố?
5. Đề xuất một `InstructorDisplaySummary` chỉ gồm dữ liệu thật sự cần cho use case.
6. Nếu `Course` sở hữu quan hệ với giảng viên, operation nào theo ý nghĩa có thể hợp lý ở Course, thay vì nhiều getter rời?
7. Khi đổi `InstructorProfile` thành dữ liệu lấy từ một dịch vụ khác, caller nào nên thay và caller nào nên giữ nguyên hợp đồng?
8. Nếu `Enrollment.getInstructorName` là API công khai cho plugin ngoài repository, cần làm gì trước khi xóa?
9. Đề xuất **test** bảo vệ tên hiển thị, thiếu giảng viên, quyền xem thông tin liên hệ và schema JSON.
10. Nêu một tình huống **giữ nguyên Message Chain** vì đối tượng đang đọc là DTO theo schema ổn định, không phải domain entity.
11. Nêu một trường hợp dùng **Remove Middle Man** làm lộ nội bộ nguy hiểm trở lại.
12. Viết kết luận có điều kiện: nên giữ, bỏ hay chuyển từng method nào và cần xác minh điều gì?

### Gợi ý đối chiếu

- Chuỗi ban đầu có thể là `enrollment.getCourse().getInstructor().getProfile().displayName`.
- Các getter tên/email/điện thoại trong `Enrollment` chỉ chuyển tiếp sang `Course`; nếu không có vai trò hợp đồng, chúng là **ứng viên Middle Man**.
- `getInstructorEmail` và `getInstructorPhone` không nên tự động được thêm vì có khả năng làm **lộ dữ liệu** ngoài nhu cầu giao diện.
- Một projection tên giảng viên có thể phù hợp. Nếu use case được phép công bố liên hệ, cần một **operation riêng có quyền và mục đích rõ**, không phải mọi getter công khai.
- Nếu `Course` cung cấp summary theo hợp đồng, nó có thể che cấu trúc `Instructor/Profile`; nhưng nếu `Course` chỉ sao chép toàn bộ API profile, cần đánh giá Middle Man.
- Việc bỏ một wrapper đang là public API cần **kiểm tra consumer, deprecation và versioning**.
- Một mapper chuyển JSON theo schema được công bố có thể cần truy cập các trường lồng nhau; điều đó **không mặc định là smell**.
- Test phải bảo vệ **đúng dữ liệu được phép trả**, trường hợp không có giảng viên và sự ổn định của contract.
- Không chọn phương án bằng số dấu chấm hay tổng số getter. **Nhu cầu, quyền sở hữu và tính ổn định của ranh giới** mới quyết định.

## 27. Ghi nhớ

**Message Chains** trở thành vấn đề khi caller phải hiểu và phụ thuộc vào cấu trúc nội bộ của nhiều đối tượng, dẫn đến thay đổi lan truyền và trách nhiệm bị phân tán.

**Hide Delegate** có thể giảm coupling nếu đưa ra **một hành vi hoặc projection có nghĩa tại đúng ranh giới**. Nhưng nếu áp dụng cho từng field, nó có thể tạo **Middle Man**: một lớp đầy các method chỉ chuyển tiếp, làm API phình ra và che mờ quyền sở hữu.

Trước khi thêm hoặc xóa một phương thức chuyển tiếp, hãy hỏi:

1. **Caller thật sự cần hành vi nào, hay chỉ đang tìm một field?**
2. **Dữ liệu/logic thuộc quyền sở hữu của ai và điều gì cần được giấu?**
3. **Method mới có hợp đồng có ý nghĩa, bảo vệ quyền, biến đổi dữ liệu hoặc giảm thay đổi lan truyền không?**
4. **Nếu xóa Middle Man, có làm caller phụ thuộc trực tiếp vào cấu trúc nội bộ hoặc phá public API không?**
5. **Có test và bằng chứng về rủi ro bảo trì, dữ liệu nhất quán và hiệu năng không?**

Đích đến không phải “không còn chuỗi dấu chấm”, cũng không phải “không còn phương thức forwarding”. Đích đến là **hành vi đặt đúng chủ sở hữu, API theo ý nghĩa của use case, dữ liệu được công bố vừa đủ và các thay đổi nội bộ ít làm ảnh hưởng consumer hơn**.
